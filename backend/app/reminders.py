import asyncio
import json

from datetime import datetime, timezone

from app.database import get_connection
from app.conversation_service import CONVERSATION_LOCKS
from app.brand_config import get_policy, brand_reply


async def process_reminders(
    reminder_seconds=900,
    escalation_seconds=900
):

    reminders_sent = 0
    escalated = 0

    with get_connection() as conn:

        candidates = conn.execute("""
            SELECT id FROM conversations
            WHERE status = 'awaiting_reply'
              AND mode = 'agent'
        """).fetchall()

    for candidate in candidates:

        conversation_id = candidate["id"]

        lock = CONVERSATION_LOCKS.setdefault(
            conversation_id,
            asyncio.Lock()
        )

        async with lock:

            with get_connection() as conn:

                conversation = conn.execute("""
                    SELECT * FROM conversations
                    WHERE id = ?
                      AND status = 'awaiting_reply'
                      AND mode = 'agent'
                """, (conversation_id,)).fetchone()

                if not conversation:
                    continue

                state = json.loads(
                    conversation["state_json"]
                )

                if state.get("opted_out"):
                    continue

                customer_reply = conn.execute("""
                    SELECT 1 FROM messages
                    WHERE conversation_id = ?
                      AND sender = 'customer'
                    LIMIT 1
                """, (conversation_id,)).fetchone()

                if customer_reply:
                    continue

                updated_at = datetime.fromisoformat(
                    conversation["updated_at"]
                )

                if updated_at.tzinfo is None:

                    updated_at = updated_at.replace(
                        tzinfo=timezone.utc
                    )

                elapsed = (
                    datetime.now(timezone.utc) - updated_at
                ).total_seconds()

                if not conversation["reminder_sent"]:

                    if elapsed < reminder_seconds:
                        continue

                    policy = get_policy(
                        conversation["tenant_scope"],
                        state.get("brand")
                    )

                    message = brand_reply(
                        "reminder",
                        conversation["language"],
                        policy=policy
                    )

                    conn.execute("""
                        INSERT INTO messages
                            (conversation_id, sender, redacted_text)
                        VALUES (?, 'agent', ?)
                    """, (conversation_id, message))

                    conn.execute("""
                        UPDATE conversations
                        SET reminder_sent = 1,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                    """, (conversation_id,))

                    event_type = "reminder_sent"

                    reminders_sent += 1

                else:

                    if elapsed < escalation_seconds:
                        continue

                    state["stage"] = "review_pending"
                    state["review_reason"] = "no_reply"

                    conn.execute("""
                        UPDATE conversations
                        SET status = 'review_pending',
                            mode = 'agent',
                            state_json = ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                    """, (
                        json.dumps(state, ensure_ascii=False),
                        conversation_id
                    ))

                    event_type = "escalated_no_reply"

                    escalated += 1

                conn.execute("""
                    INSERT INTO timeline
                        (tenant_scope, awb, event_type)
                    VALUES (?, ?, ?)
                """, (
                    conversation["tenant_scope"],
                    conversation["awb"],
                    event_type
                ))

    return {
        "reminders_sent": reminders_sent,
        "escalated": escalated
    }