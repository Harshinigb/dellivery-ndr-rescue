import asyncio

from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from pydantic import BaseModel, StrictBool

from app.routes.ops import require_ops

from app.repository import get_conversation
from app.database import get_connection

from app.conversation_service import CONVERSATION_LOCKS

from app.integrations.voice_client import VoiceConfig

from app.voice_worker import demo_scope

from app.voice_store import (
    eligible_demo,
    target_tag,
    enroll_voice_demo,
    get_voice_attempt
)


router = APIRouter(
    prefix="/api/ops",
    tags=["Voice Operations"]
)


class VoiceEnrollmentRequest(BaseModel):

    consent: StrictBool


def public_voice_status(attempt):

    if not attempt:

        return {
            "state": "not_enrolled",
            "provider_status": None
        }

    return {
        "state": attempt["state"],
        "provider_status": attempt["provider_status"],
        "created_at": attempt["created_at"],
        "claimed_at": attempt["claimed_at"],
        "updated_at": attempt["updated_at"]
    }


@router.get("/conversations/{conversation_id}/voice")
async def get_voice_status(
    conversation_id: str,
    scope: str = Depends(require_ops)
):

    conversation = get_conversation(conversation_id)

    if (
        not conversation
        or conversation["tenant_scope"] != scope
    ):

        raise HTTPException(
            404,
            "Conversation not found"
        )

    attempt = get_voice_attempt(
        scope,
        conversation_id
    )

    status = public_voice_status(attempt)

    config = VoiceConfig.from_env()

    if not config.enabled:
        availability = "disabled"

    elif not config.is_configured():
        availability = "not_configured"

    elif demo_scope() != scope:
        availability = "restricted"

    else:
        availability = "enabled"

    status["availability"] = availability
    status["can_enroll"] = False

    if availability == "enabled" and attempt is None:

        with get_connection() as conn:

            status["can_enroll"] = (
                eligible_demo(
                    conn, scope, conversation_id
                ) is not None
            )

    return status


@router.post("/conversations/{conversation_id}/voice/enroll")
async def authorize_voice(
    conversation_id: str,
    request: VoiceEnrollmentRequest,
    scope: str = Depends(require_ops)
):

    if not request.consent:

        raise HTTPException(
            400,
            "Explicit test-call consent is required"
        )

    config = VoiceConfig.from_env()

    if not config.enabled:

        raise HTTPException(
            409,
            "Voice calling is disabled"
        )

    if not config.is_configured():

        raise HTTPException(
            503,
            "Voice provider is not configured"
        )

    if demo_scope() != scope:

        raise HTTPException(
            403,
            "Voice is restricted to authorized sandbox demos"
        )

    lock = CONVERSATION_LOCKS.setdefault(
        conversation_id,
        asyncio.Lock()
    )

    async with lock:

        conversation = get_conversation(
            conversation_id
        )

        if (
            not conversation
            or conversation["tenant_scope"] != scope
        ):

            raise HTTPException(
                404,
                "Conversation not found"
            )

        existing = get_voice_attempt(
            scope,
            conversation_id
        )

        if existing:

            return public_voice_status(existing)

        enrolled = enroll_voice_demo(
            scope,
            conversation_id,
            target_tag(config)
        )

        if not enrolled:

            raise HTTPException(
                409,
                "Conversation is not eligible for voice calling"
            )

        attempt = get_voice_attempt(
            scope,
            conversation_id
        )

        return public_voice_status(attempt)