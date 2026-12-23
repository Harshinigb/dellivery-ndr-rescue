import unittest
import httpx

from dataclasses import replace
from urllib.parse import parse_qs

from app.integrations.voice_client import (
    VoiceClient,
    VoiceConfig
)


CONFIG = VoiceConfig(
    enabled=True,
    account_sid="AC" + "1" * 32,
    auth_token="fake-test-token",
    from_number="+10000000001",
    test_to="+10000000002",
    twiml_url="https://example.com/twiml"
)

CALL_SID = "CA" + "2" * 32


class VoiceTests(unittest.IsolatedAsyncioTestCase):

    async def test_disabled(self):

        def handler(request):
            self.fail("Network call should not occur")

        client = VoiceClient(
            replace(CONFIG, enabled=False),
            httpx.MockTransport(handler)
        )

        result = await client.start_call()

        self.assertEqual(result["state"], "disabled")

    async def test_configuration_error(self):

        def handler(request):
            self.fail("Network call should not occur")

        client = VoiceClient(
            replace(CONFIG, auth_token=""),
            httpx.MockTransport(handler)
        )

        result = await client.start_call()

        self.assertEqual(
            result["state"],
            "configuration_error"
        )

    async def test_successful_call(self):

        def handler(request):

            self.assertEqual(request.method, "POST")

            fields = parse_qs(
                request.content.decode()
            )

            self.assertEqual(
                fields["To"][0],
                CONFIG.test_to
            )

            self.assertEqual(
                fields["Url"][0],
                CONFIG.twiml_url
            )

            return httpx.Response(
                201,
                json={
                    "sid": CALL_SID,
                    "status": "queued"
                }
            )

        client = VoiceClient(
            CONFIG,
            httpx.MockTransport(handler)
        )

        result = await client.start_call()

        self.assertEqual(result["state"], "accepted")

        self.assertEqual(
            result["provider_status"],
            "queued"
        )

    async def test_rejected_call(self):

        def handler(request):

            return httpx.Response(
                400,
                json={"code": 12345}
            )

        client = VoiceClient(
            CONFIG,
            httpx.MockTransport(handler)
        )

        result = await client.start_call()

        self.assertEqual(result["state"], "rejected")

    async def test_lost_response_not_retried(self):

        attempts = 0

        def handler(request):

            nonlocal attempts

            attempts += 1

            raise httpx.ReadTimeout(
                "Simulated lost response",
                request=request
            )

        client = VoiceClient(
            CONFIG,
            httpx.MockTransport(handler)
        )

        result = await client.start_call()

        self.assertEqual(result["state"], "uncertain")

        self.assertEqual(attempts, 1)

    async def test_provider_failure(self):

        def handler(request):

            return httpx.Response(500)

        client = VoiceClient(
            CONFIG,
            httpx.MockTransport(handler)
        )

        result = await client.start_call()

        self.assertEqual(result["state"], "uncertain")

    async def test_check_call_status(self):

        def handler(request):

            self.assertEqual(request.method, "GET")

            return httpx.Response(
                200,
                json={"status": "completed"}
            )

        client = VoiceClient(
            CONFIG,
            httpx.MockTransport(handler)
        )

        result = await client.get_call_status(
            CALL_SID
        )

        self.assertEqual(result["state"], "checked")

        self.assertEqual(
            result["provider_status"],
            "completed"
        )


if __name__ == "__main__":
    unittest.main()