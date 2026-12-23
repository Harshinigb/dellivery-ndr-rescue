import asyncio
import os
import tempfile

from pathlib import Path
from unittest.mock import patch

import run_outcome_eval as harness
import httpx

from fastapi import FastAPI

from app import (
    database,
    conversation_service as service,
    polling,
    reminders
)

from app.agent import (
    business_rules,
    extractors
)

from app.brand_config import (
    BrandPolicy,
    get_policy
)

from app.repository import (
    scope_for_key,
    get_messages
)

from app.routes.eval import router as eval_router

from app.routes.ops import router as ops_router


BRAND = "Test Brand"

KEY = harness.FAKE_KEY

HEADERS = {
    "X-Ops-Token": "brand-test-token"
}

CONFIG = {
    "tone": "warm",

    "allowed_actions": ["reattempt"],

    "languages": ["en"]
}


async def main():

    mock = harness.OfflineTMS()

    with tempfile.TemporaryDirectory() as temp, patch.object(
        database,
        "DB_PATH",
        Path(temp) / "test.sqlite3"

    ), patch.object(
        service,
        "create_tms_client",
        mock.create_client

    ), patch.object(
        business_rules,
        "today_ist",
        lambda: harness.ANCHOR

    ), patch.object(
        extractors,
        "today_ist",
        lambda: harness.ANCHOR

    ), patch.dict(
        os.environ,
        {
            "OPS_TOKEN": HEADERS["X-Ops-Token"],
            "TMS_API_KEY": KEY
        }
    ):

        service.initialize_service()

        app = FastAPI()

        app.include_router(eval_router)

        app.include_router(ops_router)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),

            base_url="http://test"
        ) as client:

            scope = scope_for_key(KEY)

            route = "/api/ops/brand-configs/Test%20Brand"

            response = await client.put(
                route,
                json=CONFIG
            )

            assert response.status_code == 401

            response = await client.put(
                route,
                json=CONFIG,
                headers=HEADERS
            )

            assert response.status_code == 200

            response = await client.get(
                route,
                headers=HEADERS
            )

            assert response.json()["languages"] == ["en"]

            response = await client.get(
                "/api/ops/brand-configs",
                headers=HEADERS
            )

            assert (
                response.json()["data"][0]["brand"]
                == BRAND
            )

            invalid = dict(
                CONFIG,
                languages=[]
            )

            response = await client.put(
                route,
                json=invalid,
                headers=HEADERS
            )

            assert response.status_code == 422

            assert (
                get_policy("other-tenant", BRAND)
                == BrandPolicy()
            )

            assert (
                get_policy(scope, "Other Brand")
                == BrandPolicy()
            )

            print(
                "PASS: authentication, validation "
                "and tenant isolation"
            )

            def seed(
                name,
                brand=BRAND,
                language="hi"
            ):

                return mock.seed({
                    "conversation_id": name,

                    "reason_code": "COD_NOT_READY",

                    "brand": brand,

                    "language": language,

                    "city": "Bengaluru"
                })

            async def start(awb):

                result = await client.post(

                    "/api/eval/conversations",

                    json={
                        "awb": awb,
                        "tms_api_key": KEY
                    }
                )

                assert (
                    result.status_code == 200
                ), result.text

                return result.json()

            async def send(cid, message):

                result = await client.post(

                    f"/api/eval/conversations/{cid}/messages",

                    json={
                        "text": message
                    }
                )

                assert (
                    result.status_code == 200
                ), result.text

                return result.json()["messages"]

            awb = seed("restricted")

            started = await start(awb)

            cid = started["conversation_id"]

            opening = started["messages"][0]["text"]

            assert "We're here to help." in opening

            assert "prepaid" not in opening.lower()

            assert "STOP" in opening

            replies = await send(
                cid,
                "I want to pay online"
            )

            assert (
                "not available"
                in replies[0]["text"]
            )

            assert not mock.attempts

            print(
                "PASS: permitted language, tone "
                "and blocked prepaid"
            )

            replies = await send(
                cid,
                "Please deliver tomorrow morning"
            )

            assert (
                "confirm"
                in replies[0]["text"].lower()
            )

            assert not mock.attempts

            response = await client.put(

                route,

                json=dict(
                    CONFIG,
                    allowed_actions=[]
                ),

                headers=HEADERS
            )

            assert response.status_code == 200

            replies = await send(
                cid,
                "yes"
            )

            assert (
                "not available"
                in replies[0]["text"]
            )

            assert not mock.attempts

            print(
                "PASS: policy revocation before "
                "confirmation causes zero writes"
            )

            await send(
                cid,
                "STOP"
            )

            assert mock.shipments[awb]["opted_out"]

            assert await send(cid, "hello") == []

            assert len(mock.applied) == 1

            print(
                "PASS: STOP works even when "
                "all optional actions are disabled"
            )

            response = await client.put(

                route,

                json=CONFIG,

                headers=HEADERS
            )

            assert response.status_code == 200

            awb = seed("polling")

            assert await polling.ingest_ndr(
                mock.ndrs[awb],
                scope
            )

            with database.get_connection() as conn:

                row = conn.execute("""
                    SELECT id, language

                    FROM conversations

                    WHERE awb = ?
                """, (awb,)).fetchone()

            assert row["language"] == "en"

            assert (
                "We're here to help."

                in get_messages(
                    row["id"]
                )[0]["redacted_text"]
            )

            await reminders.process_reminders(

                reminder_seconds=0,

                escalation_seconds=900
            )

            assert (
                "We're here to help."

                in get_messages(
                    row["id"]
                )[-1]["redacted_text"]
            )

            print(
                "PASS: polling and reminders "
                "use brand policy"
            )

            awb = seed(
                "allowed",
                "Other Brand",
                "en"
            )

            cid = (
                await start(awb)
            )["conversation_id"]

            await send(
                cid,
                "I want to pay online"
            )

            await send(
                cid,
                "yes"
            )

            assert (
                mock.shipments[awb]["payment_mode"]
                == "PREPAID_PENDING"
            )

            print(
                "PASS: other brands retain default behavior"
            )

    print(
        "All brand policy tests passed. No live TMS calls."
    )


if __name__ == "__main__":

    asyncio.run(main())