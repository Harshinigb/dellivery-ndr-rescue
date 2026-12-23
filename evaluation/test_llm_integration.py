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

from app.agent import business_rules, extractors

from app.agent.llm_fallback import classify_fallback

from app.brand_config import (
    BrandPolicy,
    save_policy
)

from app.repository import (
    get_conversation,
    scope_for_key
)

from app.routes.eval import router as eval_router
from app.routes.ops_actions import router as ops_router


async def main():

    mock = harness.OfflineTMS()

    model = {
        "intent": "prepaid",
        "status": 200
    }

    calls = []


    def llm_handler(request):

        body = json.loads(request.content)

        sanitized = body["messages"][1]["content"]

        assert "9876543210" not in sanitized

        assert "privateperson" not in sanitized

        calls.append(sanitized)

        if model["status"] != 200:

            return httpx.Response(
                model["status"]
            )

        return httpx.Response(
            200,
            json={

                "choices": [{

                    "message": {

                        "content": json.dumps({
                            "intent": model["intent"]
                        })
                    }
                }],

                "usage": {
                    "prompt_tokens": 100,
                    "completion_tokens": 10
                }
            }
        )


    async def mocked_classifier(text):

        return await classify_fallback(

            text,

            transport=httpx.MockTransport(
                llm_handler
            )
        )


    with tempfile.TemporaryDirectory() as temp, patch.object(
        database,
        "DB_PATH",
        Path(temp) / "test.sqlite3"
    ), patch.object(
        service,
        "create_tms_client",
        mock.create_client
    ), patch.object(
        service,
        "classify_fallback",
        mocked_classifier
    ), patch.object(
        business_rules,
        "today_ist",
        lambda: harness.ANCHOR
    ), patch.object(
        extractors,
        "today_ist",
        lambda: harness.ANCHOR
    ), patch.dict(os.environ, {
        "LLM_ENABLED": "true",
        "GROQ_API_KEY": "offline-test-key",
        "TMS_API_KEY": harness.FAKE_KEY,
        "OPS_TOKEN": "offline-ops-token"
    }):

        service.initialize_service()

        app = FastAPI()

        app.include_router(eval_router)

        app.include_router(ops_router)


        async with httpx.AsyncClient(

            transport=httpx.ASGITransport(app=app),

            base_url="http://test"

        ) as client:


            async def start(
                name,
                brand="Test Brand"
            ):

                awb = mock.seed({

                    "conversation_id": name,

                    "reason_code": "COD_NOT_READY",

                    "brand": brand,

                    "language": "en",

                    "city": "Bengaluru"
                })

                result = await client.post(

                    "/api/eval/conversations",

                    json={
                        "awb": awb,
                        "tms_api_key": harness.FAKE_KEY
                    }
                )

                assert result.status_code == 200

                return (
                    awb,
                    result.json()["conversation_id"]
                )


            async def send(cid, text):

                result = await client.post(

                    f"/api/eval/conversations/{cid}/messages",

                    json={"text": text}
                )

                assert result.status_code == 200, result.text

                return result.json()["messages"]


            # Test 1: Known messages bypass the LLM.

            awb, cid = await start("known")

            await send(
                cid,
                "Please deliver tomorrow morning"
            )

            await send(cid, "yes")

            assert not calls

            assert len(mock.writes(awb)) == 1

            print("PASS: known intent bypasses LLM")


            # Test 2: Unfamiliar message uses LLM,
            # but still requires confirmation.

            awb, cid = await start("unknown")

            replies = await send(

                cid,

                "Privateperson 9876543210 "
                "could I settle the bill electronically?"
            )

            assert "confirm" in replies[0]["text"].lower()

            assert not mock.writes(awb)

            assert len(calls) == 1


            # Ambiguous confirmation must not cause a write.

            await send(
                cid,
                "that works for me"
            )

            assert not mock.writes(awb)

            assert len(calls) == 1


            # Explicit confirmation is required.

            await send(cid, "yes")

            assert (
                mock.shipments[awb]["payment_mode"]
                == "PREPAID_PENDING"
            )

            assert len(mock.writes(awb)) == 1

            assert await send(cid, "yes") == []

            assert len(mock.writes(awb)) == 1

            assert len(calls) == 1

            print(
                "PASS: LLM proposal requires confirmation "
                "and writes exactly once"
            )


            # Test 3: Token usage is recorded in timeline.

            events = harness.timeline(
                get_conversation(cid)
            )

            fallback_events = [

                data

                for name, data in events

                if name == "llm_fallback"
            ]

            assert len(fallback_events) == 1

            assert (
                fallback_events[0]["prompt_tokens"]
                == 100
            )

            print(
                "PASS: sanitized model request "
                "and token usage timeline"
            )


            # Test 4: Brand policy overrides LLM suggestion.

            scope = scope_for_key(
                harness.FAKE_KEY
            )

            save_policy(

                scope,

                "Restricted Brand",

                BrandPolicy(
                    allowed_actions=["reattempt"]
                )
            )

            awb, cid = await start(

                "restricted",

                "Restricted Brand"
            )

            replies = await send(

                cid,

                "Could I settle the bill electronically?"
            )

            assert "not available" in replies[0]["text"]

            await send(cid, "yes")

            assert not mock.writes(awb)

            print(
                "PASS: brand policy blocks LLM suggestion"
            )


            # Test 5: Model failure and request budget.

            awb, cid = await start(
                "provider-error"
            )

            model["status"] = 429

            before = len(calls)

            for _ in range(3):

                replies = await send(

                    cid,

                    "Could I settle the bill electronically?"
                )

                assert replies

            assert len(calls) == before + 2

            assert not mock.writes(awb)

            state = json.loads(
                get_conversation(cid)["state_json"]
            )

            assert state["llm_calls"] == 2

            print(
                "PASS: provider failure is non-destructive "
                "and budget is enforced"
            )


            # Test 6: Forbidden model response cannot write.

            model["status"] = 200

            model["intent"] = "confirm"

            awb, cid = await start("forbidden")

            await send(

                cid,

                "Could I settle the bill electronically?"
            )

            assert not mock.writes(awb)

            print(
                "PASS: forbidden model output "
                "cannot authorize write"
            )


            # Test 7: Human takeover and STOP bypass LLM.

            model["intent"] = "prepaid"

            awb, cid = await start("human")

            response = await client.post(

                f"/api/ops/conversations/{cid}/takeover",

                headers={
                    "X-Ops-Token": "offline-ops-token"
                }
            )

            assert response.status_code == 200

            before = len(calls)

            assert await send(

                cid,

                "Could I settle the bill electronically?"

            ) == []

            await send(cid, "STOP")

            assert mock.shipments[awb]["opted_out"]

            assert len(calls) == before

            print(
                "PASS: human takeover and STOP bypass the model"
            )


    print(
        "All LLM integration tests passed. "
        "No live model or TMS requests."
    )


if __name__ == "__main__":

    asyncio.run(main())