import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.database import get_connection
from app.routes.ops import require_ops
from app.conversation_service import CONVERSATION_LOCKS
from app.agent.safety import mask_pii
from app.agent.intent import detect_intent


router = APIRouter(
    prefix="/api/ops",
    tags=["Human Operations"]
)


class HumanMessageRequest(BaseModel):

    text: str = Field(min_length=1, max_length=5000)


def load_active_conversation(conn, conversation_id, scope):

    row = conn.execute("""
        SELECT * FROM conversations
        WHERE id = ? AND tenant_scope = ?
    """, (
        conversation_id,
        scope
    )).fetchone()

    if not row:

        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    state = json.loads(row["state_json"])

    if state.get("opted_out") or row["status"] in {
        "resolved", "closed", "opted_out"
    }:

        raise HTTPException(
            status_code=409,
            detail="Conversation is closed"
        )

    return row, state


def add_event(conn, conversation, event_type):

    conn.execute("""
        INSERT INTO timeline
            (tenant_scope, awb, event_type)
        VALUES (?, ?, ?)
    """, (
        conversation["tenant_scope"],
        conversation["awb"],
        event_type
    ))


@router.post("/conversations/{conversation_id}/takeover")
async def human_takeover(
    conversation_id: str,
    scope: str = Depends(require_ops)
):

    lock = CONVERSATION_LOCKS.setdefault(
        conversation_id,
        asyncio.Lock()
    )

    async with lock:

        with get_connection() as conn:

            conversation, state = load_active_conversation(
                conn, conversation_id, scope
            )

            if conversation["mode"] == "human":

                return {"mode": "human"}

            status = conversation["status"]

            if status not in {"executing", "uncertain"}:

                status = "human_review"

                state["stage"] = "human_review"
                state.pop("review_reason", None)

                state.pop("pending_action", None)

            conn.execute("""
                UPDATE conversations
                SET mode = 'human',
                    status = ?,
                    state_json = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (
                status,
                json.dumps(state, ensure_ascii=False),
                conversation_id
            ))

            add_event(
                conn,
                conversation,
                "human_takeover"
            )

    return {"mode": "human"}


@router.post("/conversations/{conversation_id}/resume")
async def resume_agent(
    conversation_id: str,
    scope: str = Depends(require_ops)
):

    lock = CONVERSATION_LOCKS.setdefault(
        conversation_id,
        asyncio.Lock()
    )

    async with lock:

        with get_connection() as conn:

            conversation, state = load_active_conversation(
                conn, conversation_id, scope
            )

            if conversation["status"] in {
                "executing", "uncertain"
            }:

                raise HTTPException(
                    status_code=409,
                    detail="Pending operation requires review"
                )

            if conversation["mode"] == "agent":

                return {"mode": "agent"}

            state["stage"] = "collecting"

            state.pop("pending_action", None)
            state.pop("intent", None)
            state.pop("fields", None)

            conn.execute("""
                UPDATE conversations
                SET mode = 'agent',
                    status = 'collecting',
                    state_json = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (
                json.dumps(state, ensure_ascii=False),
                conversation_id
            ))

            add_event(
                conn,
                conversation,
                "agent_resumed"
            )

    return {"mode": "agent"}


@router.post("/conversations/{conversation_id}/messages")
async def send_human_message(
    conversation_id: str,
    request: HumanMessageRequest,
    scope: str = Depends(require_ops)
):

    text = request.text.strip()

    if not text:

        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty"
        )

    if detect_intent(text) == "no_promise":

        raise HTTPException(
            status_code=400,
            detail="Refund and discount messages require review"
        )

    lock = CONVERSATION_LOCKS.setdefault(
        conversation_id,
        asyncio.Lock()
    )

    async with lock:

        with get_connection() as conn:

            conversation, state = load_active_conversation(
                conn, conversation_id, scope
            )

            if conversation["mode"] != "human":

                raise HTTPException(
                    status_code=409,
                    detail="Take over the conversation first"
                )

            safe_text = mask_pii(text)

            conn.execute("""
                INSERT INTO messages
                    (conversation_id, sender, redacted_text)
                VALUES (?, 'human', ?)
            """, (
                conversation_id,
                safe_text
            ))

            conn.execute("""
                UPDATE conversations
                SET updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (conversation_id,))

            add_event(
                conn,
                conversation,
                "human_message_sent"
            )

    return {
        "messages": [{"text": safe_text}]
    }