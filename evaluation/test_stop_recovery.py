"""Offline STOP recovery tests. No live TMS calls."""

import asyncio
import json

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

import run_outcome_eval as harness

from app import (
    database,
    conversation_service as service,
    reminders
)

from app.opt_out_recovery import (
    process_opt_out_recovery
)

from app.repository import (
    get_conversation,
    get_messages
)


class FaultTMS(harness.OfflineTMS):

    fault = None

    def handle(self, request):

        is_stop = (
            request.method == "POST"
            and request.url.path.endswith("/opt-out")
        )

        if (
            is_stop
            and self.fault in {
                "before",
                "rejected"
            }
        ):

            self.attempts.append((
                request.url.path.split("/")[-2],

                "opt-out",

                request.headers.get(
                    "Idempotency-Key"
                )
            ))

            return httpx.Response(
                500
                if self.fault == "before"
                else 422
            )

        response = super().handle(request)

        if is_stop and self.fault == "after":

            return httpx.Response(500)

        return response


async def main():

    mock = FaultTMS(
        lose_write_response=False
    )

    with TemporaryDirectory() as temp, patch.object(
        database,
        "DB_PATH",
        Path(temp) / "stop-test.sqlite3"
    ), patch.object(
        service,
        "create_tms_client",
        mock.create_client
    ):

        service.initialize_service()

        async def start(name):

            awb = mock.seed({
                "conversation_id": name,

                "reason_code":
                    "CUSTOMER_NOT_REACHABLE",

                "brand": "Test Brand",

                "language": "en",

                "city": "Bengaluru"
            })

            response = await service.begin_conversation(
                awb,
                harness.FAKE_KEY
            )

            return (
                awb,
                response["conversation_id"]
            )

        # Test 1: Remote write succeeded,
        # but every response was lost.

        awb, cid = await start("after")

        mock.fault = "after"

        await service.handle_customer_message(
            cid,
            "STOP"
        )

        assert mock.shipments[awb]["opted_out"] is True

        assert (
            get_conversation(cid)["status"]
            == "uncertain"
        )

        writes_before = len(mock.writes(awb))

        attempts_before = len(mock.attempts)

        messages_before = len(get_messages(cid))

        mock.fault = None

        reply = await service.handle_customer_message(
            cid,
            "STOP"
        )

        assert reply["messages"] == []

        assert (
            len(get_messages(cid))
            == messages_before
        )

        assert (
            len(mock.attempts)
            == attempts_before
        )

        assert (
            len(mock.writes(awb))
            == writes_before
            == 1
        )

        assert (
            get_conversation(cid)["status"]
            == "opted_out"
        )

        print(
            "PASS: lost STOP response reconciled "
            "without new write"
        )

        # Test 2: Remote write was never applied.
        # Recovery uses the original operation ID.

        awb, cid = await start("before")

        mock.fault = "before"

        await service.handle_customer_message(
            cid,
            "STOP"
        )

        assert mock.shipments[awb]["opted_out"] is False

        messages_before = len(get_messages(cid))

        reply = await service.handle_customer_message(
            cid,
            "please deliver tomorrow morning"
        )

        assert not reply["messages"]

        assert (
            len(get_messages(cid))
            == messages_before
        )

        await reminders.process_reminders(
            0,
            0
        )

        assert (
            len(get_messages(cid))
            == messages_before
        )

        mock.fault = None

        recovered = await process_opt_out_recovery()

        assert recovered["confirmed"] == 1

        assert mock.shipments[awb]["opted_out"] is True

        assert len(mock.writes(awb)) == 1

        keys = {
            key

            for shipment, action, key
            in mock.attempts

            if shipment == awb

            and action == "opt-out"
        }

        assert len(keys) == 1

        assert None not in keys

        assert (
            len(get_messages(cid))
            == messages_before
        )

        assert (
            get_conversation(cid)["status"]
            == "opted_out"
        )

        assert (
            await process_opt_out_recovery()
        )["confirmed"] == 0

        print(
            "PASS: uncommitted STOP retried "
            "using original key"
        )

        print(
            "PASS: no dialogue or reminder "
            "after local opt-out"
        )

        # Test 3: Definitive rejection requires
        # review rather than unlimited retries.

        awb, cid = await start("rejected")

        mock.fault = "rejected"

        await service.handle_customer_message(
            cid,
            "STOP"
        )

        attempts_before = len(mock.attempts)

        assert (
            get_conversation(cid)["status"]
            == "human_review"
        )

        await service.handle_customer_message(
            cid,
            "STOP"
        )

        await process_opt_out_recovery()

        assert (
            len(mock.attempts)
            == attempts_before
        )

        state = json.loads(
            get_conversation(cid)["state_json"]
        )

        assert state["opted_out"] is True

        print(
            "PASS: permanent write rejection "
            "is not blindly retried"
        )


if __name__ == "__main__":

    asyncio.run(main())