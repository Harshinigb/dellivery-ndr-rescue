OPENING_MESSAGES = {

    "en": {
        "CUSTOMER_NOT_REACHABLE":
            "Hello! This is Dellivery. We couldn't reach you for delivery. Would you like to schedule another attempt?",

        "ADDRESS_ISSUE":
            "Hello! We couldn't deliver your order due to an address issue. Please share your house number, address, landmark, city and pincode.",

        "CUSTOMER_REFUSED":
            "Hello! We understand your delivery was refused. Would you like another attempt, or do you no longer want the order?",

        "FUTURE_DELIVERY_REQUESTED":
            "Hello! Which day and preferred delivery slot would be convenient for you?",

        "COD_NOT_READY":
            "Hello! Would you prefer to switch to prepaid payment or schedule another delivery attempt?"
    },

    "hinglish": {
        "CUSTOMER_NOT_REACHABLE":
            "Namaste! Hum Dellivery se hain. Delivery ke waqt aapse contact nahi ho paya. Kya hum dobara delivery schedule karein?",

        "ADDRESS_ISSUE":
            "Aapke address mein problem aayi hai. Kripya house number, address, landmark, city aur pincode bhejiye.",

        "CUSTOMER_REFUSED":
            "Kya aap order dobara receive karna chahenge ya aapko order nahi chahiye?",

        "FUTURE_DELIVERY_REQUESTED":
            "Aap kis din aur kis time slot mein delivery lena chahenge?",

        "COD_NOT_READY":
            "Kya aap prepaid payment karna chahenge ya delivery dobara schedule karein?"
    },

    "hi": {
        "CUSTOMER_NOT_REACHABLE":
            "नमस्ते! हम Dellivery से हैं। डिलीवरी के समय आपसे संपर्क नहीं हो पाया। क्या आप दोबारा डिलीवरी चाहेंगे?",

        "ADDRESS_ISSUE":
            "आपके पते में समस्या है। कृपया मकान नंबर, पता, लैंडमार्क, शहर और पिनकोड बताएं।",

        "CUSTOMER_REFUSED":
            "क्या आप दोबारा डिलीवरी चाहेंगे या अब आपको यह ऑर्डर नहीं चाहिए?",

        "FUTURE_DELIVERY_REQUESTED":
            "आप किस दिन और किस समय डिलीवरी लेना चाहेंगे?",

        "COD_NOT_READY":
            "क्या आप ऑनलाइन भुगतान करना चाहेंगे या किसी अन्य दिन डिलीवरी लेना चाहेंगे?"
    },

    "ta": {
        "CUSTOMER_NOT_REACHABLE":
            "வணக்கம்! நாங்கள் Dellivery நிறுவனத்திலிருந்து தொடர்பு கொள்கிறோம். உங்களை தொடர்பு கொள்ள முடியவில்லை. மீண்டும் டெலிவரி செய்யலாமா?",

        "ADDRESS_ISSUE":
            "உங்கள் முகவரியில் சிக்கல் உள்ளது. வீட்டு எண், முகவரி, அடையாள இடம், நகரம் மற்றும் பின்கோடை வழங்கவும்.",

        "CUSTOMER_REFUSED":
            "மீண்டும் டெலிவரி செய்ய வேண்டுமா அல்லது இந்த ஆர்டர் வேண்டாமா?",

        "FUTURE_DELIVERY_REQUESTED":
            "எந்த நாள் மற்றும் நேரத்தில் டெலிவரி வேண்டும்?",

        "COD_NOT_READY":
            "ஆன்லைனில் பணம் செலுத்த விரும்புகிறீர்களா அல்லது மீண்டும் டெலிவரி செய்ய வேண்டுமா?"
    }
}


STOP_MESSAGES = {
    "en": "Reply STOP to opt out.",
    "hinglish": "Messages band karne ke liye STOP likhein.",
    "hi": "संदेश बंद करने के लिए STOP लिखें।",
    "ta": "செய்திகளை நிறுத்த STOP என அனுப்பவும்."
}


def get_opening_message(reason_code, language="en"):

    if language not in OPENING_MESSAGES:
        language = "en"

    message = OPENING_MESSAGES[language].get(
        reason_code,
        OPENING_MESSAGES[language]["CUSTOMER_NOT_REACHABLE"]
    )

    return message + "\n\n" + STOP_MESSAGES[language]


def get_preferred_language(ndr):

    language = (ndr.get("customer") or {}).get("preferred_language")

    if language in OPENING_MESSAGES:
        return language

    return "en"