import json
import unittest

from unittest.mock import patch

import httpx

from app.agent.llm_fallback import (
    classify_fallback,
    sanitize_for_llm
)


class FallbackTests(unittest.IsolatedAsyncioTestCase):

    def test_pii_allowlist(self):

        result = sanitize_for_llm(

            "Harshini says could I settle the bill electronically? "
            "Contact harshini@example.com 9876543210"
        )

        self.assertIn(
            "settle the bill electronically",
            result
        )

        for secret in (
            "harshini",
            "example.com",
            "9876543210"
        ):

            self.assertNotIn(
                secret,
                result
            )

        self.assertEqual(
            sanitize_for_llm(
                "Flat 12, Green Street, 560038"
            ),
            ""
        )

        self.assertEqual(
            sanitize_for_llm(
                "Bengaluru new address",
                address_context=True
            ),
            ""
        )


    async def test_disabled(self):

        with patch.dict(
            "os.environ",
            {"LLM_ENABLED": "false"}
        ):

            result = await classify_fallback(
                "Could I settle the bill electronically?"
            )

        self.assertEqual(
            result.status,
            "disabled"
        )


    async def test_classification_and_payload(self):

        def handler(request):

            body = json.loads(request.content)

            text = body["messages"][1]["content"]

            self.assertNotIn(
                "harshini",
                text
            )

            self.assertNotIn(
                "9876543210",
                text
            )

            allowed = (
                body["response_format"]
                ["json_schema"]
                ["schema"]
                ["properties"]
                ["intent"]
                ["enum"]
            )

            self.assertNotIn(
                "confirm",
                allowed
            )

            return httpx.Response(
                200,
                json={

                    "choices": [{
                        "message": {
                            "content": '{"intent":"prepaid"}'
                        }
                    }],

                    "usage": {
                        "prompt_tokens": 80,
                        "completion_tokens": 12
                    }
                }
            )

        with patch.dict(
            "os.environ",
            {
                "LLM_ENABLED": "true",
                "GROQ_API_KEY": "offline-test-key"
            }
        ):

            result = await classify_fallback(

                "Harshini could I settle the bill electronically "
                "9876543210",

                transport=httpx.MockTransport(handler)
            )

        self.assertEqual(
            result.intent,
            "prepaid"
        )

        self.assertEqual(
            result.prompt_tokens,
            80
        )


    async def test_forbidden_model_output(self):

        def handler(request):

            return httpx.Response(
                200,
                json={

                    "choices": [{
                        "message": {
                            "content": '{"intent":"confirm"}'
                        }
                    }]
                }
            )

        with patch.dict(
            "os.environ",
            {
                "LLM_ENABLED": "true",
                "GROQ_API_KEY": "offline-test-key"
            }
        ):

            result = await classify_fallback(

                "Could I settle the bill electronically?",

                transport=httpx.MockTransport(handler)
            )

        self.assertEqual(
            result.status,
            "unavailable"
        )

        self.assertEqual(
            result.intent,
            "unknown"
        )


    async def test_provider_failure(self):

        def handler(request):

            return httpx.Response(429)

        with patch.dict(
            "os.environ",
            {
                "LLM_ENABLED": "true",
                "GROQ_API_KEY": "offline-test-key"
            }
        ):

            result = await classify_fallback(

                "Could I settle the bill electronically?",

                transport=httpx.MockTransport(handler)
            )

        self.assertEqual(
            result.status,
            "unavailable"
        )

        self.assertEqual(
            result.intent,
            "unknown"
        )


if __name__ == "__main__":

    unittest.main()