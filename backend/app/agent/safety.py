import re


def detect_language(text, fallback="en"):

    text = text.lower()

    if re.search(r"[\u0B80-\u0BFF]", text):
        return "ta"

    if re.search(r"[\u0900-\u097F]", text):
        return "hi"

    words = set(re.findall(r"[a-z]+", text))

    tamil_words = {
        "naalaiku", "venum", "vendam",
        "illa", "seri", "veetla", "innikku"
    }

    hinglish_words = {
        "haan", "nahi", "kal", "parso", "chahiye",
        "karo", "kar", "shaam", "subah",
        "theek", "mera", "ghar", "paise", "bhai"
    }

    english_words = {
        "please", "tomorrow", "deliver", "delivery",
        "address", "order", "payment", "reschedule"
    }

    if words & tamil_words:
        return "ta"

    if words & hinglish_words:
        return "hinglish"

    if words & english_words:
        return "en"

    return fallback


def is_stop(text):

    text = text.strip().lower()

    if re.fullmatch(r"stop[.! ]*", text):
        return True

    phrases = [
        "stop messaging",
        "stop sending",
        "stop contacting",
        "stop bhejna",
        "unsubscribe",
        "do not contact",
        "don't contact"
    ]

    return any(phrase in text for phrase in phrases)


def mask_pii(text, known_values=(), address_context=False):

    if address_context:
        return "[ADDRESS REDACTED]"

    result = text

    for value in known_values:

        if isinstance(value, str) and value.strip():

            result = re.sub(
                re.escape(value),
                "[REDACTED]",
                result,
                flags=re.IGNORECASE
            )

    result = re.sub(
        r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}",
        "[EMAIL]",
        result
    )

    result = re.sub(
        r"(?<!\w)(?:\+?[0-9][\s().-]*){10,15}(?!\w)",
        "[PHONE]",
        result
    )

    if re.search(
        r"\b(flat|house|road|street|landmark|lane|apartment|nagar|gali|pincode)\b",
        result,
        re.IGNORECASE
    ):
        return "[ADDRESS RELATED MESSAGE REDACTED]"

    result = re.sub(
        r"(?<!\d)\d{6}(?!\d)",
        "[PINCODE]",
        result
    )

    return result


SAFE_WORDS = set("""
    yes no please deliver delivery today tomorrow evening
    morning afternoon reschedule cancel order refuse
    refused prepaid payment cash cod discount refund
    stop confirm wrong address landmark pincode
    not ordered want dont don't available unavailable
    hello thanks help human agent later
    haan nahi kal parso subah shaam dopahar
    chahiye nahi karo kar do theek paise
    naalaiku venum vendam illa seri
    हाँ नहीं कल परसों सुबह दोपहर शाम डिलीवरी
    ऑर्डर भुगतान बंद पता चाहिए
    ஆம் இல்லை நாளை காலை மதியம் மாலை வேண்டாம்
    பணம் முகவரி
""".split())


def safe_prompt_text(text, known_values=(), address_context=False):

    masked = mask_pii(
        text,
        known_values,
        address_context
    )

    tokens = re.split(r"[\s,.!?;:]+", masked.lower())

    safe_tokens = [
        token for token in tokens
        if token in SAFE_WORDS
    ]

    return " ".join(safe_tokens) or "[UNCLASSIFIED INPUT]"