import json
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from app import database

from app.voice_store import (
    init_voice_store,
    enroll_voice_demo,
    claim_voice_attempt,
    finish_voice_attempt,
    get_voice_attempt,
    list_voice_candidates,
    update_voice_status
)


TAG = "a" * 64
SID = "CA" + "1" * 32


class VoiceStoreTests(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()
        self.old_path = database.DB_PATH

        database.DB_PATH = (
            Path(self.temp.name) / "test.sqlite3"
        )

        database.init_db()
        init_voice_store()

        with database.get_connection() as conn:

            conn.execute("""
                CREATE TABLE demo_requests (
                    tenant_scope TEXT,
                    conversation_id TEXT,
                    awb TEXT,
                    status TEXT
                )
            """)

            conn.execute("""
                INSERT INTO shipments
                    (tenant_scope, awb, ndr_id)
                VALUES ('tenant-a', 'DEMO1', 'NDR1')
            """)

            conn.execute("""
                INSERT INTO conversations
                    (id, tenant_scope, awb, ndr_id,
                     status, mode, state_json, reminder_sent)
                VALUES (
                    'demo1', 'tenant-a', 'DEMO1', 'NDR1',
                    'review_pending', 'agent', ?, 1
                )
            """, (json.dumps({
                "stage": "review_pending",
                "review_reason": "no_reply"
            }),))

            conn.execute("""
                INSERT INTO demo_requests
                VALUES ('tenant-a', 'demo1', 'DEMO1', 'ready')
            """)

    def tearDown(self):

        database.DB_PATH = self.old_path
        self.temp.cleanup()

    def enroll(self):

        return enroll_voice_demo(
            "tenant-a", "demo1", TAG
        )

    def claim(self):

        return claim_voice_attempt(
            "tenant-a", "demo1", TAG
        )

    def test_explicit_enrollment(self):

        self.assertFalse(self.claim())
        self.assertTrue(self.enroll())
        self.assertFalse(self.enroll())

    def test_no_duplicate_call_after_restart(self):

        self.assertTrue(self.enroll())
        self.assertTrue(self.claim())

        init_voice_store()

        self.assertFalse(self.claim())

        self.assertEqual(
            get_voice_attempt(
                "tenant-a", "demo1"
            )["state"],
            "claimed"
        )

    def test_no_voice_call_before_reminder(self):

        self.assertTrue(self.enroll())

        with database.get_connection() as conn:

            conn.execute("""
                UPDATE conversations
                SET reminder_sent = 0
                WHERE id = 'demo1'
            """)

        self.assertFalse(self.claim())

    def test_customer_reply_blocks_call(self):

        self.assertTrue(self.enroll())

        with database.get_connection() as conn:

            conn.execute("""
                INSERT INTO messages
                    (conversation_id, sender, redacted_text)
                VALUES ('demo1', 'customer', 'Hello')
            """)

        self.assertFalse(self.claim())

    def test_takeover_blocks_call(self):

        self.assertTrue(self.enroll())

        with database.get_connection() as conn:

            conn.execute("""
                UPDATE conversations
                SET mode = 'human'
                WHERE id = 'demo1'
            """)

        self.assertFalse(self.claim())

    def test_stop_blocks_call(self):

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

        self.assertFalse(self.claim())

    def test_tenant_and_target_isolation(self):

        self.assertFalse(
            enroll_voice_demo("tenant-b", "demo1", TAG)
        )

        self.assertTrue(self.enroll())

        self.assertFalse(
            claim_voice_attempt(
                "tenant-a", "demo1", "b" * 64
            )
        )

        self.assertEqual(
            len(list_voice_candidates(TAG)), 1
        )

    def test_non_demo_blocked(self):

        with database.get_connection() as conn:

            conn.execute("DELETE FROM demo_requests")

        self.assertFalse(self.enroll())

    def test_uncertain_call_not_repeated(self):

        self.assertTrue(self.enroll())
        self.assertTrue(self.claim())

        self.assertTrue(
            finish_voice_attempt(
                "tenant-a", "demo1",
                {"state": "uncertain"}
            )
        )

        self.assertFalse(self.claim())

    def test_successful_call_status_and_timeline(self):

        self.assertTrue(self.enroll())
        self.assertTrue(self.claim())

        self.assertTrue(
            finish_voice_attempt(
                "tenant-a", "demo1",
                {
                    "state": "accepted",
                    "call_sid": SID,
                    "provider_status": "queued"
                }
            )
        )

        self.assertTrue(
            update_voice_status(
                "tenant-a", "demo1", "completed"
            )
        )

        self.assertFalse(
            update_voice_status(
                "tenant-a", "demo1", "completed"
            )
        )

        self.assertFalse(self.claim())

        with database.get_connection() as conn:

            events = conn.execute("""
                SELECT COUNT(*) FROM timeline
                WHERE awb = 'DEMO1'
            """).fetchone()[0]

        self.assertEqual(events, 4)