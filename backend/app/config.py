"""Local configuration. Secrets must never be committed or returned via an API."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


class Settings:
    tms_base_url = os.getenv(
        "TMS_BASE_URL", "https://d1koyi9gmfyw6w.cloudfront.net"
    ).rstrip("/")
    eval_enabled = os.getenv("EVAL_ENABLED", "false").lower() == "true"


settings = Settings()
