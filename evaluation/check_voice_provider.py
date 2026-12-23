import re
import httpx

from pathlib import Path
from dotenv import dotenv_values


def main():

    root = Path(__file__).resolve().parents[1]

    config = dotenv_values(root / ".env")

    sid = config.get("TWILIO_ACCOUNT_SID") or ""
    token = config.get("TWILIO_AUTH_TOKEN") or ""
    from_number = config.get("TWILIO_FROM_NUMBER") or ""
    to_number = config.get("VOICE_TEST_TO") or ""
    twiml_url = config.get("VOICE_TWIML_URL") or ""

    if not all([
        sid, token, from_number,
        to_number, twiml_url
    ]):
        raise SystemExit("Missing Twilio configuration")

    if not re.fullmatch(r"AC[0-9a-fA-F]{32}", sid):
        raise SystemExit("Invalid Account SID")

    for number in (from_number, to_number):

        if not re.fullmatch(r"\+[1-9]\d{7,14}", number):
            raise SystemExit("Invalid phone number format")

    if not twiml_url.startswith("https://"):
        raise SystemExit("TwiML URL must use HTTPS")

    print("Twilio configuration loaded successfully")

    try:

        webhook = httpx.post(
            twiml_url,
            timeout=15
        )

        webhook.raise_for_status()

        if "<Response>" not in webhook.text:
            raise SystemExit("Invalid TwiML webhook response")

        print("TwiML webhook verified")

    except httpx.HTTPError:

        raise SystemExit(
            "TwiML webhook unavailable. "
            "Check Python and Cloudflare terminals."
        )

    confirmation = input(
        "Type CALL to place one test call: "
    )

    if confirmation.strip() != "CALL":
        raise SystemExit("Call cancelled")

    url = (
        "https://api.twilio.com/2010-04-01/"
        f"Accounts/{sid}/Calls.json"
    )

    try:

        response = httpx.post(
            url,
            auth=(sid, token),
            data={
                "To": to_number,
                "From": from_number,
                "Url": twiml_url
            },
            timeout=30
        )

    except httpx.RequestError:

        raise SystemExit(
            "Call result uncertain. "
            "Check Twilio logs before retrying."
        )

    print("HTTP status:", response.status_code)

    if response.status_code != 201:

        try:

            error = response.json()

            message = str(error.get("message", ""))

            for value in (
                sid, token, from_number,
                to_number, twiml_url
            ):

                if value:
                    message = message.replace(
                        value,
                        "[REDACTED]"
                    )

            print("Twilio error code:", error.get("code"))
            print("Error message:", message)

        except ValueError:

            print("Could not decode error response")

        raise SystemExit("Voice API request unsuccessful")

    result = response.json()

    print("Voice API connection successful")
    print("Call request accepted:", bool(result.get("sid")))
    print("Call status:", result.get("status"))
    print("Check your phone for the incoming call.")


if __name__ == "__main__":
    main()