import asyncio
import json
import os
import tempfile

from pathlib import Path
from unittest.mock import patch

import run_outcome_eval as harness

import httpx
from fastapi import FastAPI

from app import database
from app import conversation_service as service
from app import reminders

from app.agent import business_rules, extractors

from app.repository import (
    get_conversation,
    get_messages
)

from app.routes.eval import router as eval_router
from app.routes.ops_actions import router as ops_router
from app.routes.chat import router as chat_router


async def main():

    mock = harness.OfflineTMS()
    token = "offline-review-token"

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
    ), patch.dict(os.environ, {
        "OPS_TOKEN": token,
        "TMS_API_KEY": harness.FAKE_KEY
    }):

        service.initialize_service()

        app = FastAPI()

        app.include_router(eval_router)
        app.include_router(ops_router)
        app.include_router(chat_router)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test"
        ) as client:


            async def queued(name):

                awb = mock.seed({
                    "conversation_id": name,
                    "reason_code": "CUSTOMER_NOT_REACHABLE",
                    "brand": "Test Brand",
                    "language": "en",
                    "city": "Bengaluru"
                })

                response = await client.post(
                    "/api/eval/conversations",
                    json={
                        "awb": awb,
                        "tms_api_key": harness.FAKE_KEY
                    }
                )

                assert response.status_code == 200

                cid = response.json()["conversation_id"]

                # Simulate elapsed time without waiting.

                for _ in range(3):

                    harness.age_conversation(cid)

                    await reminders.process_reminders()

                conv = get_conversation(cid)

                state = json.loads(conv["state_json"])

                events = [
                    kind
                    for kind, _ in harness.timeline(conv)
                ]

                assert conv["status"] == "review_pending"

                assert conv["mode"] == "agent"

                assert state["review_reason"] == "no_reply"

                assert events.count("reminder_sent") == 1

                assert events.count("escalated_no_reply") == 1

                assert len(get_messages(cid)) == 2

                assert not mock.writes(awb)

                return awb, cid


            async def send(cid, text):

                response = await client.post(
                    f"/api/chat/conversations/{cid}/messages",
                    json={"text": text}
                )

                assert response.status_code == 200, response.text

                return response.json()["messages"]


            # Test 1: No reply goes into review queue.

            awb, cid = await queued("late-reply")

            print("PASS: one reminder and visible review queue")


            # Test 2: Empty message must not resume agent.

            assert await send(cid, "   ") == []

            assert get_conversation(cid)["status"] == "review_pending"

            print("PASS: empty message does not remove review status")


            # Test 3: Customer replies late.

            response = await send(
                cid,
                "Please deliver tomorrow morning"
            )

            assert response

            assert "confirm" in response[0]["text"].lower()

            assert (
                get_conversation(cid)["status"]
                == "awaiting_confirmation"
            )

            assert not mock.writes(awb)

            await send(cid, "yes")

            assert (
                mock.shipments[awb]["status"]
                == "REATTEMPT_SCHEDULED"
            )

            assert len(mock.writes(awb)) == 1

            assert get_conversation(cid)["status"] == "resolved"

            assert await send(cid, "yes") == []

            assert len(mock.writes(awb)) == 1

            events = [
                kind
                for kind, _ in harness.timeline(
                    get_conversation(cid)
                )
            ]

            assert events.count("late_reply_recovered") == 1

            print(
                "PASS: late reply rescued without a human or duplicate write"
            )


            # Test 4: Explicit human takeover.

            awb, cid = await queued("human-takeover")

            response = await client.post(
                f"/api/ops/conversations/{cid}/takeover",
                headers={"X-Ops-Token": token}
            )

            assert response.status_code == 200

            assert get_conversation(cid)["mode"] == "human"

            assert await send(
                cid,
                "Please deliver tomorrow morning"
            ) == []

            assert not mock.writes(awb)

            print(
                "PASS: actual human takeover keeps the agent paused"
            )


            # Test 5: STOP during human takeover.

            await send(cid, "STOP")

            assert mock.shipments[awb]["opted_out"]

            assert await send(cid, "hello") == []

            print(
                "PASS: STOP remains effective during human takeover"
            )


            # Test 6: STOP while awaiting review.

            awb, cid = await queued("queue-stop")

            await send(cid, "STOP")

            assert mock.shipments[awb]["opted_out"]

            assert await send(
                cid,
                "please deliver tomorrow"
            ) == []

            assert len(mock.writes(awb)) == 1

            print("PASS: STOP works from the review queue")


    print(
        "All review queue tests passed. No live TMS calls."
    )


if __name__ == "__main__":

    asyncio.run(main())