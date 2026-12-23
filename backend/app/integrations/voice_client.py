import os
import re
import httpx

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse
from dotenv import load_dotenv
from app.voice_messages import voice_url_for_language


CALL_STATUSES = {
    "queued",
    "initiated",
    "ringing",
    "in-progress",
    "completed",
    "busy",
    "failed",
    "no-answer",
    "canceled"
}


@dataclass(frozen=True, repr=False)
class VoiceConfig:

    enabled: bool
    account_sid: str
    auth_token: str
    from_number: str
    test_to: str
    twiml_url: str

    @classmethod
    def from_env(cls):

        root = Path(__file__).resolve().parents[3]

        load_dotenv(root / ".env")

        return cls(
            enabled=os.getenv(
                "VOICE_ENABLED", "false"
            ).lower() == "true",

            account_sid=os.getenv(
                "TWILIO_ACCOUNT_SID", ""
            ),

            auth_token=os.getenv(
                "TWILIO_AUTH_TOKEN", ""
            ),

            from_number=os.getenv(
                "TWILIO_FROM_NUMBER", ""
            ),

            test_to=os.getenv(
                "VOICE_TEST_TO", ""
            ),

            twiml_url=os.getenv(
                "VOICE_TWIML_URL", ""
            )
        )

    def is_configured(self):

        if not re.fullmatch(
            r"AC[0-9a-fA-F]{32}", self.account_sid
        ):
            return False

        if not self.auth_token:
            return False

        for number in (
            self.from_number,
            self.test_to
        ):

            if not re.fullmatch(
                r"\+[1-9]\d{7,14}", number
            ):
                return False

        parsed = urlparse(self.twiml_url)

        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and not parsed.username
            and not parsed.password
        )


class VoiceClient:

    def __init__(self, config=None, transport=None):

        self.config = config or VoiceConfig.from_env()
        self.transport = transport

    def calls_url(self):

        return (
            "https://api.twilio.com/2010-04-01/"
            f"Accounts/{self.config.account_sid}/Calls"
        )

    @staticmethod
    def response_data(response):

        try:

            data = response.json()

            if isinstance(data, dict):
                return data

        except ValueError:
            pass

        return {}

    @staticmethod
    def safe_status(data):

        status = data.get("status")

        if status in CALL_STATUSES:
            return status

        return "unknown"

    async def start_call(self, language=None):

        if not self.config.enabled:

            return {"state": "disabled"}

        if not self.config.is_configured():

            return {"state": "configuration_error"}

        try:

            async with httpx.AsyncClient(
                auth=(
                    self.config.account_sid,
                    self.config.auth_token
                ),
                timeout=30,
                transport=self.transport,
                follow_redirects=False
            ) as client:

                response = await client.post(
                    self.calls_url() + ".json",
                    data={
                        "To": self.config.test_to,
                        "From": self.config.from_number,
                        "Url": (
                        self.config.twiml_url
                        if language is None
                        else voice_url_for_language(
                            self.config.twiml_url,
                            language
                        )
                    )
                    }
                )

        except httpx.RequestError:

            # The provider may have accepted the call
            # before the response was lost.
            return {"state": "uncertain"}

        data = self.response_data(response)

        if response.status_code == 201:

            call_sid = data.get("sid", "")

            if not isinstance(call_sid, str):
                return {"state": "uncertain"}

            if not re.fullmatch(
                r"CA[0-9a-fA-F]{32}", call_sid
            ):
                return {"state": "uncertain"}

            return {
                "state": "accepted",
                "call_sid": call_sid,
                "provider_status": self.safe_status(data)
            }

        error_code = data.get("code")

        if not isinstance(error_code, int):
            error_code = None

        if (
            response.status_code >= 500
            or response.status_code == 408
            or response.status_code < 400
        ):

            return {
                "state": "uncertain",
                "http_status": response.status_code
            }

        return {
            "state": "rejected",
            "http_status": response.status_code,
            "error_code": error_code
        }

    async def get_call_status(self, call_sid):

        if not self.config.enabled:

            return {"state": "disabled"}

        if not self.config.is_configured():

            return {"state": "configuration_error"}

        if not re.fullmatch(
            r"CA[0-9a-fA-F]{32}", call_sid
        ):

            return {"state": "invalid_call_sid"}

        try:

            async with httpx.AsyncClient(
                auth=(
                    self.config.account_sid,
                    self.config.auth_token
                ),
                timeout=15,
                transport=self.transport,
                follow_redirects=False
            ) as client:

                response = await client.get(
                    f"{self.calls_url()}/{call_sid}.json"
                )

        except httpx.RequestError:

            return {"state": "unavailable"}

        if response.status_code != 200:

            return {
                "state": "unavailable",
                "http_status": response.status_code
            }

        data = self.response_data(response)

        return {
            "state": "checked",
            "provider_status": self.safe_status(data)
        }