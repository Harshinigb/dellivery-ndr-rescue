"""Local extraction of dates, delivery slots and address fields.

No network or LLM calls, and no customer information is logged here.
Validation, serviceability, confirmation and TMS writes belong to the
conversation orchestrator and business-rule layer.
"""

import re
from datetime import timedelta
from unicodedata import normalize

from app.agent.business_rules import today_ist


def extract_schedule(text, current_date=None):
    text = normalize("NFC", text).casefold().strip()
    current_date = current_date or today_ist()

    delivery_date = None
    slot = None

    explicit_date = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)

    if explicit_date:
        delivery_date = explicit_date.group()
    else:
        # Match the longer relative-date expressions first.
        date_keywords = [
            (2, ["day after tomorrow", "parso", "parson",
                 "परसों", "परसो", "நாளை மறுநாள்"]),
            (1, ["tomorrow", "kal", "कल", "நாளை", "naalaiku", "naalai"]),
            (0, ["today", "aaj", "आज", "இன்று", "innikku"]),
        ]

        for offset, keywords in date_keywords:
            if any(word in text for word in keywords):
                delivery_date = (
                    current_date + timedelta(days=offset)
                ).isoformat()
                break

    slot_keywords = {
        "morning": ["morning", "subah", "सुबह", "காலை"],
        "afternoon": ["afternoon", "dopahar", "दोपहर", "மதியம்"],
        "evening": ["evening", "shaam", "sham", "शाम", "மாலை"],
    }

    for slot_name, keywords in slot_keywords.items():
        if any(word in text for word in keywords):
            slot = slot_name
            break

    return {"date": delivery_date, "slot": slot}


# Explicit labels are recognized even when all fields are on one line.
_LABELS = {
    "full address": "line1",
    "correct address": "line1",
    "corrected address": "line1",
    "new address": "line1",
    "street address": "line1",
    "address": "line1",
    "line1": "line1",
    "line 1": "line1",
    "पता": "line1",
    "முகவரி": "line1",
    "landmark": "landmark",
    "लैंडमार्क": "landmark",
    "அடையாளம்": "landmark",
    "city": "city",
    "शहर": "city",
    "நகரம்": "city",
    "pincode": "pincode",
    "pin code": "pincode",
    "postal code": "pincode",
    "pin": "pincode",
    "पिनकोड": "pincode",
    "पिन कोड": "pincode",
    "பின்கோடு": "pincode",
}
_LABEL_RE = re.compile(
    r"(?<!\w)(" + "|".join(
        re.escape(label)
        for label in sorted(_LABELS, key=len, reverse=True)
    ) + r")\s*:\s*",
    re.IGNORECASE,
)

_PIN_LABEL_RE = re.compile(
    r"(?<!\w)(?:pincode|pin\s+code|postal\s+code|pin|पिनकोड|पिन\s+कोड|பின்கோடு)"
    r"\s*(?:is\s+)?[:=\-]?\s*([0-9]+)(?![0-9])",
    re.IGNORECASE,
)
_BARE_PIN_RE = re.compile(r"(?<![0-9])[0-9]{5,7}(?![0-9])")

# Recognize standalone city segments in unlabelled comma-separated addresses.
# Any city is supported when the customer writes "City: <city>".
# This is not a pincode-to-city or serviceability database.
_CITY_NAMES = {
    name.casefold(): name for name in (
        "Bengaluru", "Bangalore", "Mumbai", "Bombay", "Delhi",
        "New Delhi", "Chennai", "Coimbatore", "Hyderabad", "Pune",
        "Lucknow", "Patna", "Jaipur", "Mysuru", "Mysore", "Kolkata",
        "Ahmedabad", "Surat", "Nagpur", "Indore", "Bhopal",
        "Chandigarh", "Kochi", "Thiruvananthapuram", "Madurai",
        "Noida", "Greater Noida", "Gurugram", "Gurgaon", "Faridabad",
        "Ghaziabad", "Visakhapatnam", "Vijayawada", "Kanpur",
        "Varanasi", "Ranchi", "Bhubaneswar", "Guwahati", "Mangaluru",
        "Mangalore", "Hubballi", "Dharwad", "Belagavi", "Tiptur",
        "Shivamogga", "Tumakuru", "Salem", "Tiruchirappalli",
        "Tiruppur", "Agra", "Nashik", "Vadodara", "Rajkot",
        "Jodhpur", "Udaipur", "Raipur", "Dehradun", "Jammu",
    )
}

_PREFIX_RE = re.compile(
    r"^(?:(?:the\s+)?address\s+is\s+wrong\s*[.!,:;]*\s*"
    r"(?:it\s+is\s+)?"
    r"|(?:my\s+)?(?:corrected?\s+|correct\s+|new\s+|updated\s+|full\s+)?"
    r"address\s+(?:is\s+|should\s+be\s+)"
    r"|(?:my\s+)?address\s*:\s*"
    r"|it\s+is\s+"
    r"|address\s+galat\s+hai\s*[.!,:;]*\s*"
    r"|ghar\s+ka\s+number\s+missing\s+tha\s*[.!,:;]*\s*"
    r"|पता\s+गलत\s+है\s*[।.!,:;]*\s*"
    r"|முகவரி\s+தவறு\s*[.!,:;]*\s*)",
    re.IGNORECASE,
)

_LANDMARK_START_RE = re.compile(
    r"^(?:near(?:by)?|landmark|के\s+पास|அருகில்)\s*[:\-]?\s+",
    re.IGNORECASE,
)
_LANDMARK_END_RE = re.compile(
    r"\s+(?:ke\s+paas|के\s+पास|அருகில்)\s*$",
    re.IGNORECASE,
)
_INLINE_LANDMARK_RE = re.compile(
    r"\s+(?:near|landmark)\s*[:\-]?\s+",
    re.IGNORECASE,
)
_HOUSE_START_RE = re.compile(
    r"^(?:(?:flat|house|plot|unit|door|room|apartment|no\.?)\b"
    r"|[A-Za-z]+[-/]\s*[0-9]|[0-9]+)",
    re.IGNORECASE,
)
_HOUSE_INSIDE_RE = re.compile(
    r"\b(?:flat|house|plot|unit|door|room|apartment|no\.?)\s*"
    r"(?:no\.?\s*)?[-#:]*\s*[A-Za-z]*[-/]?[0-9]",
    re.IGNORECASE,
)


def _clean(value):
    return re.sub(r"\s+", " ", value).strip(" ,.;:।\n\t")


def _address_prefix(value):
    value = _clean(value)
    # Multiple introductory phrases may occur in the same message.
    for _ in range(3):
        updated = _clean(_PREFIX_RE.sub("", value, count=1))
        if updated == value:
            break
        value = updated
    return value


def _looks_like_address(value):
    # A standalone pincode or a bare number is not a full street address.
    return bool(
        value
        and re.search(r"[0-9]", value)
        and re.search(r"[^\W\d_]", value)
        and (_HOUSE_START_RE.search(value) or _HOUSE_INSIDE_RE.search(value))
    )


def extract_address(text):
    """Return only the address fields explicitly found in this message.

    A partial pincode correction returns just {"pincode": "..."}.
    An invalid labelled pincode is preserved so business rules can reject it.
    The caller may merge partial updates with existing conversation state.
    """
    text = normalize("NFC", text).strip()
    fields = {}

    # Read structured fields first, including an explicitly supplied city.
    matches = list(_LABEL_RE.finditer(text))
    if matches:
        body = text[:matches[0].start()]
        for index, match in enumerate(matches):
            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            key = _LABELS[match.group(1).casefold()]
            value = _clean(text[match.end():end])
            if not value:
                continue
            if key == "line1":
                body = value
            elif key == "pincode":
                number = re.match(r"[0-9]+", value)
                if number:
                    fields["pincode"] = number.group()
            else:
                fields[key] = value
    else:
        body = text

    # Find a labelled or unlabelled pincode in the remaining free text.
    # Do not silently turn an invalid length into a valid one.
    explicit_pins = list(_PIN_LABEL_RE.finditer(body))
    if explicit_pins:
        match = explicit_pins[-1]
        fields["pincode"] = match.group(1)
        body = body[:match.start()] + " " + body[match.end():]
    elif "pincode" not in fields:
        pins = list(_BARE_PIN_RE.finditer(body))
        if pins:
            match = pins[-1]
            fields["pincode"] = match.group()
            body = body[:match.start()] + " " + body[match.end():]

    body = _address_prefix(body)
    parts = [_clean(part) for part in re.split(r"[,;\n]+", body)]
    parts = [part for part in parts if part]

    address_parts = []
    for part in parts:
        city_match = _CITY_NAMES.get(part.casefold())
        if city_match:
            if "city" not in fields:
                fields["city"] = city_match
            continue

        # Landmark markers can precede or follow the landmark name.
        if _LANDMARK_START_RE.search(part) or _LANDMARK_END_RE.search(part):
            landmark = _LANDMARK_START_RE.sub("", part)
            landmark = _clean(_LANDMARK_END_RE.sub("", landmark))
            if landmark and "landmark" not in fields:
                fields["landmark"] = landmark
            continue

        # Also support a landmark attached to a street without a comma.
        inline = _INLINE_LANDMARK_RE.search(part)
        if inline:
            street = _clean(part[:inline.start()])
            landmark = _clean(part[inline.end():])
            if street:
                address_parts.append(street)
            if landmark and "landmark" not in fields:
                fields["landmark"] = landmark
            continue

        address_parts.append(part)

    line1 = _clean(", ".join(address_parts))
    if _looks_like_address(line1):
        fields["line1"] = line1

    return fields
