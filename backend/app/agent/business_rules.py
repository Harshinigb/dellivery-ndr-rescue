import re
from datetime import datetime, date, timezone, timedelta


SUPPORTED_LANGUAGES = {"en", "hi", "hinglish", "ta"}

VALID_SLOTS = {
    "morning",
    "afternoon",
    "evening"
}


def today_ist():

    ist = timezone(timedelta(hours=5, minutes=30))
    return datetime.now(ist).date()


def validate_reattempt(delivery_date, slot, current_date=None):

    current_date = current_date or today_ist()

    try:
        selected_date = date.fromisoformat(delivery_date)
    except (ValueError, TypeError):
        raise ValueError("Invalid delivery date")

    difference = (selected_date - current_date).days

    if difference < 0 or difference > 3:
        raise ValueError("Delivery must be within the next 3 days")

    if selected_date.weekday() == 6:
        raise ValueError("Sunday delivery is unavailable")

    if slot not in VALID_SLOTS:
        raise ValueError("Invalid delivery slot")

    return {
        "date": selected_date.isoformat(),
        "slot": slot
    }


def validate_pincode(pincode):

    return bool(
        re.fullmatch(r"[1-9][0-9]{5}", str(pincode).strip())
    )


def validate_address(line1, landmark, city, pincode):

    if not isinstance(line1, str) or not line1.strip():
        raise ValueError("Address is required")

    if not re.search(r"\d", line1):
        raise ValueError("House or flat number is required")

    if not isinstance(landmark, str) or not landmark.strip():
        raise ValueError("Landmark is required")

    if not isinstance(city, str) or not city.strip():
        raise ValueError("City is required")

    if not validate_pincode(pincode):
        raise ValueError("Invalid six-digit pincode")

    return {
        "line1": line1.strip(),
        "landmark": landmark.strip(),
        "city": city.strip(),
        "pincode": str(pincode).strip()
    }