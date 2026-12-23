import asyncio
import os

from app.config import settings
from app.database import get_connection
from app.repository import scope_for_key, get_conversation
from app.conversation_service import CONVERSATION_LOCKS

from app.integrations.voice_client import VoiceClient

from app.voice_store import (
    target_tag,
    list_voice_candidates,
    claim_voice_attempt,
    finish_voice_attempt,
    get_voice_attempt,
    update_voice_status
)


SANDBOX_URLS = {
    "https://d2fx6o52qv8n2b.cloudfront.net",
    "https://d1koyi9gmfyw6w.cloudfront.net"
}


def demo_scope():

    if os.getenv(
        "DEMO_ENABLED", "false"
    ).lower() != "true":

        return None

    if settings.tms_base_url not in SANDBOX_URLS:

        return None

    api_key = os.getenv("TMS_API_KEY")

    if not api_key:
        return None

    return scope_for_key(api_key)


def list_active_calls(scope, tag):

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT conversation_id, call_sid
            FROM voice_attempts
            WHERE tenant_scope = ?
              AND target_tag = ?
              AND state = 'accepted'
              AND call_sid IS NOT NULL
              AND COALESCE(provider_status, '') NOT IN (
                  'completed',
                  'busy',
                  'failed',
                  'no-answer',
                  'canceled'
              )
            ORDER BY updated_at
            LIMIT 10
        """, (scope, tag)).fetchall()

        return [dict(row) for row in rows]


async def process_voice_calls(client=None):

    client = client or VoiceClient()

    config = client.config

    summary = {
        "enabled": config.enabled,
        "attempted": 0,
        "accepted": 0,
        "rejected": 0,
        "uncertain": 0,
        "status_updates": 0
    }

    if not config.enabled:

        return summary

    if not config.is_configured():

        summary["configuration_error"] = True

        return summary

    scope = demo_scope()

    if not scope:

        summary["demo_restricted"] = True

        return summary

    tag = target_tag(config)

    candidates = list_voice_candidates(tag)

    for candidate in candidates:

        if candidate["tenant_scope"] != scope:
            continue

        conversation_id = candidate["conversation_id"]

        lock = CONVERSATION_LOCKS.setdefault(
            conversation_id,
            asyncio.Lock()
        )

        async with lock:

            claimed = claim_voice_attempt(
                scope,
                conversation_id,
                tag
            )

            if not claimed:
                continue

            summary["attempted"] += 1

            try:

                conversation = get_conversation(conversation_id) or {}
                language = conversation.get('language') or 'en'
                result = await client.start_call(language=language)

            except asyncio.CancelledError:

                finish_voice_attempt(
                    scope,
                    conversation_id,
                    {"state": "uncertain"}
                )

                raise

            except Exception:

                result = {
                    "state": "uncertain"
                }

            finish_voice_attempt(
                scope,
                conversation_id,
                result
            )

            attempt = get_voice_attempt(
                scope,
                conversation_id
            )

            if attempt:

                state = attempt["state"]

                if state in {
                    "accepted",
                    "rejected",
                    "uncertain"
                }:

                    summary[state] += 1

    active_calls = list_active_calls(
        scope,
        tag
    )

    for call in active_calls:

        try:

            result = await client.get_call_status(
                call["call_sid"]
            )

        except Exception:

            continue

        if result.get("state") != "checked":
            continue

        updated = update_voice_status(
            scope,
            call["conversation_id"],
            result.get("provider_status")
        )

        if updated:

            summary["status_updates"] += 1

    return summary