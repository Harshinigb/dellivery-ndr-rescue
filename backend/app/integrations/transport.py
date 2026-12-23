"""Contract-independent HTTP reliability layer for the TMS adapter.

Does not invent endpoint paths, authentication headers or idempotency support.
The contract-specific adapter must supply those after inspecting the sandbox.
"""
import asyncio
import random
import time
from collections import deque
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx


class TMSRequestError(Exception):
    """Safe to display internally: excludes response bodies and credentials."""


class AmbiguousWriteError(TMSRequestError):
    """A write may have succeeded. Reconcile before sending another write."""


class RollingRateLimiter:
    """Limit request starts to N per rolling window within one process."""

    def __init__(self, limit=30, window_seconds=60, clock=time.monotonic,
                 sleep=asyncio.sleep):
        if limit < 1 or window_seconds <= 0:
            raise ValueError("Invalid rate limit")
        self.limit = limit
        self.window_seconds = window_seconds
        self.clock = clock
        self.sleep = sleep
        self.timestamps = deque()
        self.lock = asyncio.Lock()

    async def acquire(self):
        while True:
            async with self.lock:
                now = self.clock()
                while self.timestamps and now - self.timestamps[0] >= self.window_seconds:
                    self.timestamps.popleft()
                if len(self.timestamps) < self.limit:
                    self.timestamps.append(now)
                    return
                wait_seconds = self.window_seconds - (now - self.timestamps[0])
            # Do not hold the lock while waiting.
            await self.sleep(max(wait_seconds, 0.001))


# All production TMS adapters in this single backend process share this limiter.
shared_limiter = RollingRateLimiter()


def retry_after_seconds(header):
    """Retry-After may be a number of seconds or an HTTP date."""
    if not header:
        return 0.0
    try:
        return max(0.0, float(header))
    except ValueError:
        try:
            target = parsedate_to_datetime(header)
            if target.tzinfo is None:
                target = target.replace(tzinfo=timezone.utc)
            return max(0.0, (target - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return 0.0


class TMSTransport:
    """Retries safe reads; retries writes only when the adapter proves replay safety."""

    RETRYABLE = {408, 429, 500, 502, 503, 504}

    def __init__(self, client: httpx.AsyncClient, limiter=None, max_attempts=4,
                 sleep=asyncio.sleep, jitter=random.uniform):
        if max_attempts < 1:
            raise ValueError("max_attempts must be positive")
        self.client = client
        self.limiter = limiter or shared_limiter
        self.max_attempts = max_attempts
        self.sleep = sleep
        self.jitter = jitter

    async def request(self, method, path, *, replay_safe=False, **kwargs):
        method = method.upper()
        safe_read = method in {"GET", "HEAD"}
        attempts = self.max_attempts if safe_read or replay_safe else 1

        for attempt in range(attempts):
            await self.limiter.acquire()
            response = None

            try:
                response = await self.client.request(method, path, **kwargs)
            except httpx.TransportError:
                if attempt + 1 == attempts:
                    if not safe_read:
                        raise AmbiguousWriteError(
                            "Write outcome unknown; reconcile before retrying."
                        ) from None
                    raise TMSRequestError("TMS connection failed.") from None
            else:
                if response.is_success:
                    return response
                if response.status_code not in self.RETRYABLE:
                    raise TMSRequestError(f"TMS rejected request: HTTP {response.status_code}")
                if attempt + 1 == attempts:
                    if not safe_read:
                        raise AmbiguousWriteError(
                            "Write outcome unknown; reconcile before retrying."
                        )
                    raise TMSRequestError(
                        f"TMS unavailable after retries: HTTP {response.status_code}"
                    )

            retry_after = retry_after_seconds(
                response.headers.get("Retry-After") if response is not None else None
            )
            backoff = min(30.0, 2 ** attempt) + self.jitter(0.0, 0.5)
            await self.sleep(max(backoff, retry_after))


async def collect_pages(fetch_page, *, max_pages=10_000):
    """Reusable pagination. Adapter supplies fetch_page(cursor) -> (items, next_cursor)."""
    cursor = None
    seen = set()
    result = []
    for _ in range(max_pages):
        items, next_cursor = await fetch_page(cursor)
        result.extend(items)
        if next_cursor is None:
            return result
        if next_cursor in seen:
            raise TMSRequestError("TMS returned a repeated pagination cursor.")
        seen.add(next_cursor)
        cursor = next_cursor
    raise TMSRequestError("Pagination exceeded the configured maximum.")
