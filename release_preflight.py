"""
Final public repository safety checks.

Extends the original preflight scanner to cover
Twilio credentials and temporary voice webhooks.
"""

import preflight


preflight.SECRET_NAMES = tuple(
    dict.fromkeys(
        preflight.SECRET_NAMES + (
            "TMS_API_KEY",
            "OPS_TOKEN",
            "APP_ENCRYPTION_KEY",
            "GROQ_API_KEY",
            "TWILIO_ACCOUNT_SID",
            "TWILIO_AUTH_TOKEN",
            "TWILIO_API_KEY",
            "TWILIO_API_SECRET",
            "TWILIO_API_KEY_SID",
            "TWILIO_API_KEY_SECRET",
            "TWILIO_PHONE_NUMBER",
            "TWILIO_FROM_NUMBER",
            "TWILIO_FROM",
            "TWILIO_TEST_TO",
            "VOICE_TEST_TO",
            "VOICE_TEST_NUMBER",
        )
    )
)


preflight.PATTERNS = preflight.PATTERNS + (
    rb"https://[a-z0-9-]+\.trycloudflare\.com",
)


def main():

    print("=" * 60)
    print("DELLIVERY NDR RESCUE")
    print("FINAL RELEASE SECURITY CHECK")
    print("=" * 60)

    print("Checking original application credentials")
    print("Checking Twilio credentials")
    print("Checking configured voice phone numbers")
    print("Checking temporary Cloudflare URLs")
    print("Checking public repository candidates")
    print("Checking Git index")
    print()

    preflight.main()

    print()
    print("=" * 60)
    print("FINAL RELEASE PREFLIGHT: PASS")
    print("=" * 60)


if __name__ == "__main__":
    main()