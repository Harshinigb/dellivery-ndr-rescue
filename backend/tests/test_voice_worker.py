import asyncio
import json
import unittest

from dataclasses import replace
from unittest.mock import patch

import test_voice_store as fixtures

from app import database

from app.conversation_service import CONVERSATION_LOCKS

from app.integrations.voice_client import VoiceConfig

from app.voice_store import (
    target_tag,
    enroll_voice_demo,
    get_voice_attempt
)

from app.voice_worker import process_voice_calls


CONFIG = VoiceConfig(
    enabled=True,
    account_sid="AC" + "1" * 32,
    auth_token="fake-test-token",
    from_number="+10000000001",
    test_to="+10000000002",
    twiml_url="https://example.com/twiml"
)

SID = "CA" + "3" * 32


class FakeVoiceClient:

    def __init__(self, config=CONFIG):

        self.config = config
        self.call_count = 0
        self.status_count = 0

        self.result = {
            "state": "accepted",
            "call_sid": SID,
            "provider_status": "queued"
        }

    async def start_call(self, language=None):

        self.call_count += 1

        await asyncio.sleep(0)

        return self.result

    async def get_call_status(self, call_sid):

        self.status_count += 1

        return {
            "state": "checked",
            "provider_status": "completed"
        }


class VoiceWorkerTests(
    unittest.IsolatedAsyncioTestCase
):

    def setUp(self):

        self.fixture = fixtures.VoiceStoreTests()

        self.fixture.setUp()

        self.addCleanup(
            self.fixture.tearDown
        )

        CONVERSATION_LOCKS.pop("demo1", None)

        self.addCleanup(
            CONVERSATION_LOCKS.pop,
            "demo1",
            None
        )

        self.scope_patch = patch(
            "app.voice_worker.demo_scope",
            return_value="tenant-a"
        )

        self.scope_patch.start()

        self.addCleanup(
            self.scope_patch.stop
        )

        self.client = FakeVoiceClient()

    def enroll(self):

        return enroll_voice_demo(
            "tenant-a",
            "demo1",
            target_tag(CONFIG)
        )

    async def test_disabled_worker(self):

        self.assertTrue(self.enroll())

        client = FakeVoiceClient(
            replace(CONFIG, enabled=False)
        )

        result = await process_voice_calls(client)

        self.assertFalse(result["enabled"])

        self.assertEqual(client.call_count, 0)

    async def test_unenrolled_conversation(self):

        await process_voice_calls(self.client)

        self.assertEqual(
            self.client.call_count, 0
        )

    async def test_automatic_call_and_status(self):

        self.assertTrue(self.enroll())

        result = await process_voice_calls(
            self.client
        )

        self.assertEqual(result["attempted"], 1)

        self.assertEqual(result["accepted"], 1)

        self.assertEqual(result["status_updates"], 1)

        attempt = get_voice_attempt(
            "tenant-a",
            "demo1"
        )

        self.assertEqual(
            attempt["provider_status"],
            "completed"
        )

        await process_voice_calls(self.client)

        self.assertEqual(
            self.client.call_count, 1
        )

    async def test_customer_reply_prevents_call(self):

        self.assertTrue(self.enroll())

        with database.get_connection() as conn:

            conn.execute("""
                INSERT INTO messages
                    (conversation_id, sender, redacted_text)
                VALUES ('demo1', 'customer', 'Hello')
            """)

        await process_voice_calls(self.client)

        self.assertEqual(
            self.client.call_count, 0
        )

    async def test_stop_prevents_call(self):

        self.assertTrue(self.enroll())

        with database.get_connection() as conn:

            conn.execute("""
                UPDATE conversations
                SET state_json = ?
                WHERE id = 'demo1'
            """, (json.dumps({
                "review_reason": "no_reply",
                "opted_out": True
            }),))

        await process_voice_calls(self.client)

        self.assertEqual(
            self.client.call_count, 0
        )

    async def test_human_takeover_prevents_call(self):

        self.assertTrue(self.enroll())

        with database.get_connection() as conn:

            conn.execute("""
                UPDATE conversations
                SET mode = 'human'
                WHERE id = 'demo1'
            """)

        await process_voice_calls(self.client)

        self.assertEqual(
            self.client.call_count, 0
        )

    async def test_uncertain_call_not_retried(self):

        self.assertTrue(self.enroll())

        self.client.result = {
            "state": "uncertain"
        }

        first = await process_voice_calls(
            self.client
        )

        self.assertEqual(first["uncertain"], 1)

        await process_voice_calls(self.client)

        self.assertEqual(
            self.client.call_count, 1
        )

    async def test_concurrent_workers_no_duplicate(self):

        self.assertTrue(self.enroll())

        await asyncio.gather(
            process_voice_calls(self.client),
            process_voice_calls(self.client)
        )

        self.assertEqual(
            self.client.call_count, 1
        )

    async def test_sandbox_restriction(self):

        self.assertTrue(self.enroll())

        with patch(
            "app.voice_worker.demo_scope",
            return_value=None
        ):

            result = await process_voice_calls(
                self.client
            )

        self.assertTrue(
            result["demo_restricted"]
        )

        self.assertEqual(
            self.client.call_count, 0
        )


if __name__ == "__main__":
    unittest.main()