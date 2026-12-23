import unittest
import httpx

from xml.etree.ElementTree import fromstring

from urllib.parse import (
    parse_qs,
    urlsplit
)

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.voice_messages import (
    VOICE_MESSAGES,
    normalize_language,
    render_twiml,
    voice_url_for_language,
    router
)

from app.integrations.voice_client import (
    VoiceClient,
    VoiceConfig
)


class VoiceMessageTests(unittest.TestCase):

    def test_all_languages(self):

        for language in (
            "en", "hi", "hinglish", "ta"
        ):

            with self.subTest(language=language):

                root = fromstring(
                    render_twiml(language)
                )

                say = root.find("Say")

                self.assertEqual(
                    root.tag,
                    "Response"
                )

                self.assertEqual(
                    say.attrib["language"],
                    VOICE_MESSAGES[language]["locale"]
                )

                self.assertTrue(say.text)

                self.assertIsNotNone(
                    root.find("Hangup")
                )

    def test_unknown_language_fallback(self):

        self.assertEqual(
            normalize_language("unknown"),
            "en"
        )

    def test_hindi_script(self):

        root = fromstring(
            render_twiml("hi")
        )

        self.assertRegex(
            root.find("Say").text,
            r"[\u0900-\u097F]"
        )

    def test_tamil_script(self):

        root = fromstring(
            render_twiml("ta")
        )

        self.assertRegex(
            root.find("Say").text,
            r"[\u0B80-\u0BFF]"
        )

    def test_language_url(self):

        url = voice_url_for_language(
            "https://example.com/twiml?language=en&demo=1",
            "ta"
        )

        query = parse_qs(
            urlsplit(url).query
        )

        self.assertEqual(
            query["language"],
            ["ta"]
        )

        self.assertEqual(
            query["demo"],
            ["1"]
        )

    def test_public_webhook(self):

        app = FastAPI()
        app.include_router(router)

        with TestClient(app) as client:

            response = client.post(
                "/api/voice/twiml?language=ta",
                data={"From": "PRIVATE_TEST_DATA"}
            )

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            "PRIVATE_TEST_DATA",
            response.text
        )

        root = fromstring(response.content)

        self.assertEqual(
            root.find("Say").attrib["language"],
            "ta-IN"
        )


class VoiceLanguageClientTests(
    unittest.IsolatedAsyncioTestCase
):

    async def test_call_uses_selected_language(self):

        config = VoiceConfig(
            enabled=True,
            account_sid="AC" + "1" * 32,
            auth_token="fake-token",
            from_number="+10000000001",
            test_to="+10000000002",
            twiml_url="https://example.com/twiml"
        )

        def handler(request):

            fields = parse_qs(
                request.content.decode()
            )

            query = parse_qs(
                urlsplit(fields["Url"][0]).query
            )

            self.assertEqual(
                query["language"],
                ["hi"]
            )

            return httpx.Response(
                201,
                json={
                    "sid": "CA" + "2" * 32,
                    "status": "queued"
                }
            )

        client = VoiceClient(
            config,
            httpx.MockTransport(handler)
        )

        result = await client.start_call(
            language="hi"
        )

        self.assertEqual(
            result["state"],
            "accepted"
        )


if __name__ == "__main__":
    unittest.main()