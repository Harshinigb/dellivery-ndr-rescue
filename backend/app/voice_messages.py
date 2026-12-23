from urllib.parse import (
    urlsplit,
    urlunsplit,
    parse_qsl,
    urlencode
)

from xml.etree.ElementTree import (
    Element,
    SubElement,
    tostring
)

from fastapi import APIRouter, Response


VOICE_MESSAGES = {

    "en": {
        "voice": "Polly.Joanna",
        "locale": "en-US",
        "text": (
            "Hello! This is Dellivery NDR Rescue. "
            "We were unable to complete your delivery. "
            "Please respond to your delivery chat "
            "to arrange another delivery attempt. "
            "Thank you."
        )
    },

    "hi": {
        "voice": "Google.hi-IN-Standard-A",
        "locale": "hi-IN",
        "text": (
            "नमस्ते। हम डेलिवरी की ओर से बोल रहे हैं। "
            "आपके ऑर्डर की डिलीवरी पूरी नहीं हो पाई। "
            "कृपया दोबारा डिलीवरी के लिए चैट में जवाब दें। "
            "धन्यवाद।"
        )
    },

    "hinglish": {
        "voice": "Google.hi-IN-Standard-A",
        "locale": "hi-IN",
        "text": (
            "हेलो। यह डेलिवरी सपोर्ट का कॉल है। "
            "आपकी डिलीवरी कम्प्लीट नहीं हो पाई। "
            "प्लीज डिलीवरी चैट में रिप्लाई करें "
            "ताकि हम अगली डिलीवरी अरेंज कर सकें। "
            "थैंक यू।"
        )
    },

    "ta": {
        "voice": "Google.ta-IN-Standard-C",
        "locale": "ta-IN",
        "text": (
            "வணக்கம். இது டெல்லிவரி வாடிக்கையாளர் சேவை. "
            "உங்கள் பொருளை விநியோகம் செய்ய முடியவில்லை. "
            "மீண்டும் விநியோகம் செய்ய, "
            "தயவுசெய்து உரையாடலில் பதிலளிக்கவும். "
            "நன்றி."
        )
    }
}


def normalize_language(language):

    language = str(
        language or "en"
    ).strip().lower()

    if language in VOICE_MESSAGES:
        return language

    return "en"


def render_twiml(language="en"):

    language = normalize_language(language)

    template = VOICE_MESSAGES[language]

    root = Element("Response")

    say = SubElement(
        root,
        "Say",
        {
            "voice": template["voice"],
            "language": template["locale"]
        }
    )

    say.text = template["text"]

    SubElement(root, "Hangup")

    return tostring(
        root,
        encoding="utf-8",
        xml_declaration=True
    )


def voice_url_for_language(base_url, language):

    language = normalize_language(language)

    parsed = urlsplit(base_url)

    parameters = [
        (key, value)
        for key, value in parse_qsl(
            parsed.query,
            keep_blank_values=True
        )
        if key != "language"
    ]

    parameters.append(
        ("language", language)
    )

    return urlunsplit((
        parsed.scheme,
        parsed.netloc,
        parsed.path,
        urlencode(parameters),
        ""
    ))


router = APIRouter(
    tags=["Voice Webhook"]
)


@router.api_route(
    "/api/voice/twiml",
    methods=["GET", "POST"]
)
def voice_webhook(language: str = "en"):

    return Response(
        content=render_twiml(language),
        media_type="application/xml"
    )