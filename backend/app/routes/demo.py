"""Authenticated sandbox demo creation."""

import os
import re

from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from pydantic import BaseModel, UUID4

from app.config import settings

from app.conversation_service import (
    begin_conversation,
    create_tms_client
)

from app.database import get_connection

from app.integrations.transport import (
    AmbiguousWriteError,
    TMSRequestError
)

from app.routes.ops import require_ops


router = APIRouter(
    prefix="/api/ops",
    tags=["Demo"]
)


SANDBOX_URLS = {
    "https://d2fx6o52qv8n2b.cloudfront.net",
    "https://d1koyi9gmfyw6w.cloudfront.net"
}


class DemoRequest(BaseModel):

    request_id: UUID4

    reason_code: Literal[
        "CUSTOMER_NOT_REACHABLE",
        "ADDRESS_ISSUE",
        "COD_NOT_READY",
        "CUSTOMER_REFUSED",
        "FUTURE_DELIVERY_REQUESTED"
    ]

    language: Literal[
        "en",
        "hi",
        "hinglish",
        "ta"
    ]


def reserve_request(scope, request):

    request_id = str(request.request_id)

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS demo_requests (

                tenant_scope TEXT NOT NULL,

                request_id TEXT NOT NULL,

                reason_code TEXT NOT NULL,

                language TEXT NOT NULL,

                status TEXT NOT NULL,

                awb TEXT,

                conversation_id TEXT,

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                PRIMARY KEY (
                    tenant_scope,
                    request_id
                )
            )
        """)

        conn.execute("BEGIN IMMEDIATE")

        row = conn.execute("""
            SELECT *
            FROM demo_requests

            WHERE tenant_scope = ?
                AND request_id = ?
        """, (
            scope,
            request_id
        )).fetchone()

        if row:

            if (
                row["reason_code"] != request.reason_code
                or row["language"] != request.language
            ):

                raise HTTPException(
                    409,
                    "Request ID already used for another demo"
                )

            return dict(row), False

        recent = conn.execute("""
            SELECT COUNT(*)
            FROM demo_requests

            WHERE tenant_scope = ?

            AND created_at >=
                datetime('now', '-1 hour')
        """, (scope,)).fetchone()[0]

        if recent >= 10:

            raise HTTPException(
                429,
                "Demo limit reached: 10 new cases per hour"
            )

        conn.execute("""
            INSERT INTO demo_requests (
                tenant_scope,
                request_id,
                reason_code,
                language,
                status
            )

            VALUES (?, ?, ?, ?, 'creating')
        """, (
            scope,
            request_id,
            request.reason_code,
            request.language
        ))

        return {
            "status": "creating",
            "awb": None
        }, True


def record_demo(
    scope,
    request_id,
    status,
    awb=None,
    conversation_id=None
):

    with get_connection() as conn:

        conn.execute("""
            UPDATE demo_requests

            SET status = ?,

                awb = COALESCE(?, awb),

                conversation_id =
                    COALESCE(?, conversation_id)

            WHERE tenant_scope = ?
                AND request_id = ?
        """, (
            status,
            awb,
            conversation_id,
            scope,
            request_id
        ))


def demo_result(awb, conversation_id):

    return {
        "awb": awb,

        "conversation_id": conversation_id,

        "chat_path":
            f"/#/chat/{conversation_id}",

        "status": "ready"
    }


@router.post("/demo")
async def create_demo(
    request: DemoRequest,
    scope: str = Depends(require_ops)
):

    if os.getenv(
        "DEMO_ENABLED", "false"
    ).lower() != "true":

        raise HTTPException(
            404,
            "Demo creation is disabled"
        )

    if settings.tms_base_url not in SANDBOX_URLS:

        raise HTTPException(
            403,
            "Demo creation is restricted to the TMS sandbox"
        )

    api_key = os.environ["TMS_API_KEY"]

    request_id = str(request.request_id)

    row, is_new = reserve_request(
        scope,
        request
    )

    if row["status"] == "ready":

        return demo_result(
            row["awb"],
            row["conversation_id"]
        )

    if (
        not is_new
        and row["status"] != "created"
    ):

        raise HTTPException(
            409,
            "Previous creation is pending, failed or uncertain. "
            "Check the shipment queue before starting a new demo."
        )

    awb = row["awb"]

    if is_new:

        try:

            async with create_tms_client(api_key) as tms:

                response = await tms.transport.request(

                    "POST",

                    "/v1/sandbox/ndr",

                    json={
                        "reason_code":
                            request.reason_code,

                        "language":
                            request.language,

                        "customer_name":
                            "Demo Customer"
                    },

                    replay_safe=False
                )

                awb = response.json()["awb"]

                if (
                    not isinstance(awb, str)

                    or not re.fullmatch(
                        r"[A-Za-z0-9_-]{1,100}",
                        awb
                    )
                ):

                    raise ValueError(
                        "Unexpected AWB"
                    )

        except TMSRequestError as exc:

            status = (
                "uncertain"

                if isinstance(
                    exc,
                    AmbiguousWriteError
                )

                else "failed"
            )

            record_demo(
                scope,
                request_id,
                status
            )

            raise HTTPException(
                502,
                "Sandbox creation did not return a confirmed "
                "shipment. Check the queue before creating "
                "another demo."
            ) from None

        except (
            ValueError,
            KeyError,
            TypeError
        ):

            record_demo(
                scope,
                request_id,
                "uncertain"
            )

            raise HTTPException(
                502,
                "Sandbox creation response could not be "
                "verified. Check the queue before creating "
                "another demo."
            ) from None

        # Save the AWB before starting the conversation.

        record_demo(
            scope,
            request_id,
            "created",
            awb=awb
        )

    try:

        result = await begin_conversation(
            awb,
            api_key
        )

        conversation_id = result["conversation_id"]

        if (
            not isinstance(conversation_id, str)

            or not re.fullmatch(
                r"[a-f0-9]{32}",
                conversation_id
            )
        ):

            raise ValueError(
                "Unexpected conversation ID"
            )

    except (
        TMSRequestError,
        ValueError,
        KeyError,
        TypeError
    ):

        raise HTTPException(
            502,
            "Shipment created, but conversation startup failed. "
            "Retry using the same request ID."
        ) from None

    record_demo(
        scope,
        request_id,
        "ready",
        awb=awb,
        conversation_id=conversation_id
    )

    return demo_result(
        awb,
        conversation_id
    )