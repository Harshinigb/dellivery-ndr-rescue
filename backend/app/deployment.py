"""
Production application entry point.

Serves the existing FastAPI application together
with the compiled React frontend.
"""

import re

from pathlib import Path
from urllib.parse import urlparse

from fastapi.staticfiles import StaticFiles

from app.main import app
from app.integrations.voice_client import VoiceConfig


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]

FRONTEND_DIST = (
    PROJECT_ROOT / "frontend" / "dist"
)


if not (FRONTEND_DIST / "index.html").is_file():

    raise RuntimeError(
        "Frontend production build not found. "
        "Run npm install and npm run build "
        "inside the frontend directory."
    )


app.mount(
    "/",
    StaticFiles(
        directory=str(FRONTEND_DIST),
        html=True
    ),
    name="frontend"
)


def log_voice_configuration():
    """
    Validate voice configuration without exposing
    credentials, phone numbers or webhook URLs.
    """

    config = VoiceConfig.from_env()

    try:
        parsed = urlparse(config.twiml_url)

        valid_webhook = (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and not parsed.username
            and not parsed.password
        )

    except ValueError:
        valid_webhook = False

    checks = {
        "enabled": config.enabled,

        "account_sid_valid": bool(
            re.fullmatch(
                r"AC[0-9a-fA-F]{32}",
                config.account_sid
            )
        ),

        "auth_token_present": bool(
            config.auth_token
        ),

        "from_number_valid": bool(
            re.fullmatch(
                r"\+[1-9]\d{7,14}",
                config.from_number
            )
        ),

        "test_number_valid": bool(
            re.fullmatch(
                r"\+[1-9]\d{7,14}",
                config.test_to
            )
        ),

        "webhook_valid": valid_webhook
    }

    print(
        "VOICE_CONFIG_CHECK:",
        checks,
        flush=True
    )


log_voice_configuration()