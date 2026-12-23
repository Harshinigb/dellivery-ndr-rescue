import json
import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.repository import (
    get_conversation,
    get_messages
)

from app.conversation_service import handle_customer_message
from app.integrations.transport import TMSRequestError


router = APIRouter(
    prefix="/api/chat",
    tags=["Customer Chat"]
)


class ChatMessageRequest(BaseModel):

    text: str = Field(min_length=1, max_length=5000)


def customer_snapshot(conversation_id):

    if not re.fullmatch(
        r"[a-f0-9]{32}",
        conversation_id
    ):

        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    conversation = get_conversation(conversation_id)

    if not conversation:

        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    state = json.loads(
        conversation["state_json"]
    )

    messages = get_messages(conversation_id)

    return {
        "conversation_id": conversation_id,
        "awb": conversation["awb"],
        "status": conversation["status"],
        "language": conversation["language"],
        "mode": conversation["mode"],
        "opted_out": bool(state.get("opted_out")),

        "messages": [
            {
                "id": message["id"],
                "sender": message["sender"],
                "text": message["redacted_text"],
                "created_at": message["created_at"]
            }
            for message in messages
        ]
    }


@router.get("/conversations/{conversation_id}")
def get_customer_chat(conversation_id: str):

    return customer_snapshot(conversation_id)


@router.post("/conversations/{conversation_id}/messages")
async def send_customer_message(
    conversation_id: str,
    request: ChatMessageRequest
):

    customer_snapshot(conversation_id)

    try:

        response = await handle_customer_message(
            conversation_id,
            request.text
        )

    except TMSRequestError:

        raise HTTPException(
            status_code=502,
            detail="Delivery service temporarily unavailable"
        ) from None

    except ValueError:

        raise HTTPException(
            status_code=400,
            detail="Unable to process the message"
        ) from None

    return {
        "messages": response["messages"],
        "conversation": customer_snapshot(
            conversation_id
        )
    }