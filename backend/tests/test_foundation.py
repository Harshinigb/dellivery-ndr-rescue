"""Run with: python -m unittest discover -s tests -v (from backend/)."""
import unittest

import httpx
from fastapi.testclient import TestClient

from app.main import app
from app.integrations.transport import (
    AmbiguousWriteError, RollingRateLimiter, TMSTransport, TMSRequestError,
    collect_pages,
)


class HealthTests(unittest.TestCase):
    def test_health_endpoint(self):
        response = TestClient(app).get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertFalse(response.json()["tms_adapter_configured"])


class FakeTime:
    def __init__(self):
        self.now = 0.0
        self.waits = []

    def clock(self):
        return self.now

    async def sleep(self, seconds):
        self.waits.append(seconds)
        self.now += seconds


class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_31st_request_waits_for_rolling_window(self):
        fake = FakeTime()
        limiter = RollingRateLimiter(clock=fake.clock, sleep=fake.sleep)
        for _ in range(30):
            await limiter.acquire()
        self.assertEqual(fake.now, 0)
        await limiter.acquire()
        self.assertEqual(fake.now, 60)

    async def test_retries_and_honors_retry_after(self):
        fake = FakeTime()
        statuses = iter([500, 429, 200])

        def server(request):
            status = next(statuses)
            return httpx.Response(status, headers={"Retry-After": "7"} if status == 429 else {})

        async with httpx.AsyncClient(
            base_url="https://test.invalid", transport=httpx.MockTransport(server)
        ) as client:
            tms = TMSTransport(
                client, sleep=fake.sleep, jitter=lambda a, b: 0,
                limiter=RollingRateLimiter(clock=fake.clock, sleep=fake.sleep),
            )
            result = await tms.request("GET", "/example")
            self.assertEqual(result.status_code, 200)
            self.assertEqual(fake.waits, [1, 7])

    async def test_ambiguous_write_is_not_blindly_retried(self):
        calls = []

        def server(request):
            calls.append(request.method)
            # The server could have written state before this timeout.
            raise httpx.ReadTimeout("lost response", request=request)

        async with httpx.AsyncClient(
            base_url="https://test.invalid", transport=httpx.MockTransport(server)
        ) as client:
            with self.assertRaises(AmbiguousWriteError):
                await TMSTransport(client, limiter=RollingRateLimiter()).request(
                    "POST", "/example", json={"action": "reschedule"}
                )
        self.assertEqual(calls, ["POST"])

    async def test_replay_safe_write_reuses_same_key(self):
        fake = FakeTime()
        keys = []

        def server(request):
            keys.append(request.headers["Idempotency-Key"])
            if len(keys) == 1:
                raise httpx.ReadTimeout("lost response", request=request)
            return httpx.Response(200)

        async with httpx.AsyncClient(
            base_url="https://test.invalid", transport=httpx.MockTransport(server)
        ) as client:
            tms = TMSTransport(client, limiter=RollingRateLimiter(),
                               sleep=fake.sleep, jitter=lambda a, b: 0)
            response = await tms.request(
                "POST", "/example", replay_safe=True,
                headers={"Idempotency-Key": "same-operation"},
                json={"action": "reschedule"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(keys, ["same-operation", "same-operation"])

    async def test_pagination_retrieves_all_pages(self):
        async def page(cursor):
            return ([1, 2], "p2") if cursor is None else ([3], None)

        self.assertEqual(await collect_pages(page), [1, 2, 3])

    async def test_pagination_rejects_repeated_cursor(self):
        async def page(cursor):
            return ([1], "repeat")

        with self.assertRaises(TMSRequestError):
            await collect_pages(page)
