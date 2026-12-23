from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, SecretStr

from app.conversation_service import (
    begin_conversation,
    handle_customer_message
)

from app.integrations.transport import TMSRequestError


router = APIRouter(
    prefix="/api/eval",
    tags=["Evaluation"]
)


class StartConversationRequest(BaseModel):

    awb: str = Field(min_length=1, max_length=100)

    tms_api_key: SecretStr


class CustomerMessageRequest(BaseModel):

    text: str = Field(min_length=1, max_length=5000)


@router.post("/conversations")
async def start_eval_conversation(
    request: StartConversationRequest
):

    try:

        return await begin_conversation(
            request.awb,
            request.tms_api_key.get_secret_value()
        )

    except TMSRequestError:

        raise HTTPException(
            status_code=502,
            detail="TMS request could not be completed"
        ) from None

    except ValueError:

        raise HTTPException(
            status_code=404,
            detail="Shipment or conversation unavailable"
        ) from None


@router.post("/conversations/{conversation_id}/messages")
async def send_eval_message(
    conversation_id: str,
    request: CustomerMessageRequest
):

    try:

        return await handle_customer_message(
            conversation_id,
            request.text
        )

    except TMSRequestError:

        raise HTTPException(
            status_code=502,
            detail="TMS request could not be completed"
        ) from None

    except ValueError:

        raise HTTPException(
            status_code=404,
            detail="Conversation unavailable"
        ) from None