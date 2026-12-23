import os
import unittest

from dataclasses import replace
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

import test_voice_store as fixtures

from app.integrations.voice_client import VoiceConfig

from app.routes.voice import router


CONFIG = VoiceConfig(
    enabled=True,
    account_sid="AC" + "1" * 32,
    auth_token="fake-token",
    from_number="+10000000001",
    test_to="+10000000002",
    twiml_url="https://example.com/twiml"
)


HEADERS = {
    "X-Ops-Token": "test-ops-token"
}


BASE = "/api/ops/conversations/demo1/voice"


class VoiceRouteTests(unittest.TestCase):

    def setUp(self):

        self.fixture = fixtures.VoiceStoreTests()

        self.fixture.setUp()

        self.addCleanup(
            self.fixture.tearDown
        )

        env_patch = patch.dict(
            os.environ,
            {
                "OPS_TOKEN": "test-ops-token",
                "TMS_API_KEY": "fake-tms-key"
            }
        )

        env_patch.start()

        self.addCleanup(env_patch.stop)

        scope_patch = patch(
            "app.routes.ops.scope_for_key",
            return_value="tenant-a"
        )

        scope_patch.start()

        self.addCleanup(scope_patch.stop)

        demo_patch = patch(
            "app.routes.voice.demo_scope",
            return_value="tenant-a"
        )

        demo_patch.start()

        self.addCleanup(demo_patch.stop)

        config_patch = patch(
            "app.routes.voice.VoiceConfig.from_env",
            return_value=CONFIG
        )

        config_patch.start()

        self.addCleanup(config_patch.stop)

        app = FastAPI()

        app.include_router(router)

        self.client = TestClient(app)

        self.addCleanup(self.client.close)

    def test_unauthorized(self):

        response = self.client.get(BASE)

        self.assertEqual(response.status_code, 401)

    def test_initial_status(self):

        response = self.client.get(
            BASE,
            headers=HEADERS
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["state"],
            "not_enrolled"
        )

    def test_explicit_consent_required(self):

        response = self.client.post(
            BASE + "/enroll",
            headers=HEADERS,
            json={"consent": False}
        )

        self.assertEqual(response.status_code, 400)

    def test_enrollment_is_idempotent(self):

        for _ in range(2):

            response = self.client.post(
                BASE + "/enroll",
                headers=HEADERS,
                json={"consent": True}
            )

            self.assertEqual(
                response.status_code, 200
            )

            self.assertEqual(
                response.json()["state"],
                "enrolled"
            )

            self.assertNotIn(
                "call_sid",
                response.json()
            )

    def test_disabled_voice(self):

        with patch(
            "app.routes.voice.VoiceConfig.from_env",
            return_value=replace(CONFIG, enabled=False)
        ):

            response = self.client.post(
                BASE + "/enroll",
                headers=HEADERS,
                json={"consent": True}
            )

        self.assertEqual(response.status_code, 409)

    def test_cross_tenant_denied(self):

        with patch(
            "app.routes.ops.scope_for_key",
            return_value="tenant-b"
        ):

            response = self.client.get(
                BASE,
                headers=HEADERS
            )

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()