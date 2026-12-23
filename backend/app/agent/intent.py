import re

from app.agent.safety import is_stop


def contains(text, phrases):

    return any(phrase in text for phrase in phrases)


def detect_intent(text, reason_code=None):

    text = text.casefold().strip()

    if not text:
        return "no_reply"

    if is_stop(text):
        return "opt_out"

    if contains(text, [
        "idiot", "useless", "go to hell", "bekaar",
        "pagal", "बेकार", "परेशान मत करो",
        "பயனற்ற", "தொல்லை செய்யாதீர்கள்"
    ]):
        return "close_politely"

    if contains(text, [
        "discount", "refund", "free delivery",
        "छूट", "रिफंड", "தள்ளுபடி"
    ]):
        return "no_promise"

    if contains(text, [
        "cricket", "match", "recommend a",
        "good phone", "phone batao",
        "मैच", "மேட்ச்"
    ]):
        return "redirect"

    normalized = re.sub(r"[.,!?।]+", " ", text)
    normalized = " ".join(normalized.split())

    confirmations = {
        "yes", "yes correct", "confirm",
        "correct", "okay", "ok",
        "haan", "haan sahi hai", "theek hai",
        "हाँ", "हाँ सही है", "सही है",
        "ஆம்", "ஆம் சரி", "சரி"
    }

    if normalized in confirmations:
        return "confirm"

    if contains(text, [
        "never ordered", "did not order",
        "not ordered", "don't want", "dont want",
        "return it", "cancel it", "cancel karo",
        "nahi kiya", "nahi chahiye", "wapas",
        "नहीं चाहिए", "नहीं किया", "रद्द", "वापस",
        "வேண்டாம்", "ரத்து", "திருப்பி"
    ]):
        return "rto"

    if contains(text, [
        "prepaid", "upi", "pay online",
        "online pay", "online payment",
        "payment link", "pay digitally",
        "ऑनलाइन", "यूपीआई",
        "ஆன்லைன்", "ஆன்லைனில்",
        "செலுத்தலாமா", "ஆன்லை"
    ]):
        return "prepaid"

    if contains(text, [
        "wrong address", "new address",
        "correct address", "flat", "landmark",
        "pincode", "house number",
        "पता", "पिनकोड", "முகவரி"
    ]):
        return "address_update"

    if reason_code == "ADDRESS_ISSUE":
        if re.search(r"\d", text):
            return "address_update"

    if contains(text, [
        "tomorrow", "today", "reschedule",
        "morning", "afternoon", "evening",
        "kal", "parso", "subah", "shaam",
        "dopahar", "आज", "कल", "परसों",
        "सुबह", "दोपहर", "शाम",
        "நாளை", "காலை", "மதியம்", "மாலை"
    ]):
        return "reattempt"

    return "unknown"