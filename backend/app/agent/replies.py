LANGUAGE_INDEX = {
    "en": 0,
    "hinglish": 1,
    "hi": 2,
    "ta": 3
}


SLOT_NAMES = {
    "morning": ["morning", "subah", "सुबह", "காலை"],
    "afternoon": ["afternoon", "dopahar", "दोपहर", "மதியம்"],
    "evening": ["evening", "shaam", "शाम", "மாலை"]
}


REPLIES = {

    "ask_schedule": [
        "Please tell me your preferred delivery date and slot: morning, afternoon or evening.",
        "Delivery ka din aur slot batayein: subah, dopahar ya shaam.",
        "कृपया डिलीवरी का दिन और समय बताएं: सुबह, दोपहर या शाम।",
        "டெலிவரி நாள் மற்றும் நேரத்தை தெரிவிக்கவும்: காலை, மதியம் அல்லது மாலை."
    ],

    "invalid_schedule": [
        "Please choose an available slot from today through the next three days, excluding Sunday.",
        "Aaj se agle 3 din tak ka valid slot chunein. Sunday available nahi hai.",
        "आज से अगले तीन दिनों में समय चुनें। रविवार उपलब्ध नहीं है।",
        "இன்று முதல் அடுத்த மூன்று நாட்களுக்குள் நேரத்தை தேர்ந்தெடுக்கவும். ஞாயிறு கிடையாது."
    ],

    "ask_address": [
        "Please provide your complete address, house number, landmark, city and pincode.",
        "Poora address, house number, landmark, city aur pincode bhejiye.",
        "कृपया पूरा पता, मकान नंबर, लैंडमार्क, शहर और पिनकोड बताएं।",
        "முழு முகவரி, வீட்டு எண், அடையாள இடம், நகரம் மற்றும் பின்கோடு வழங்கவும்."
    ],

    "invalid_pincode": [
        "The pincode is invalid. Please enter a valid six-digit pincode.",
        "Pincode galat hai. Kripya sahi 6-digit pincode bhejiye.",
        "पिनकोड गलत है। कृपया सही छह अंकों का पिनकोड बताएं।",
        "பின்கோடு தவறாக உள்ளது. சரியான ஆறு இலக்க பின்கோடை வழங்கவும்."
    ],

    "unserviceable_pincode": [
        "This pincode is not serviceable. Please verify and provide the correct pincode.",
        "Is pincode par delivery available nahi hai. Kripya sahi pincode batayein.",
        "इस पिनकोड पर डिलीवरी उपलब्ध नहीं है। कृपया सही पिनकोड बताएं।",
        "இந்த பின்கோடில் டெலிவரி சேவை இல்லை. சரியான பின்கோடை வழங்கவும்."
    ],

    "confirm_schedule": [
        "Please confirm delivery on {date}, {slot}. Is this correct?",
        "{date} ko {slot} delivery chahiye. Kya yeh sahi hai?",
        "कृपया पुष्टि करें: {date}, {slot} डिलीवरी। क्या यह सही है?",
        "{date} அன்று {slot} டெலிவரி செய்யலாமா? உறுதி செய்யவும்."
    ],

    "confirm_address": [
        "Please confirm your corrected address: {line1}, near {landmark}, {city}, {pincode}. Is this correct?",
        "Naya address: {line1}, {landmark} ke paas, {city}, {pincode}. Kya yeh sahi hai?",
        "नया पता: {line1}, {landmark} के पास, {city}, {pincode}। क्या यह सही है?",
        "புதிய முகவரி: {line1}, {landmark} அருகில், {city}, {pincode}. சரியா?"
    ],

    "confirm_prepaid": [
        "Please confirm that you want to switch this order to prepaid payment.",
        "Kya aap confirm karte hain ki order ko prepaid mein change karna hai?",
        "क्या आप इस ऑर्डर को प्रीपेड में बदलने की पुष्टि करते हैं?",
        "இந்த ஆர்டரை முன்பணம் செலுத்தும் முறைக்கு மாற்ற உறுதி செய்யவும்."
    ],

    "confirm_rto": [
        "Please confirm that you no longer want this order and wish to return it to the seller.",
        "Kya aap confirm karte hain ki order nahi chahiye aur seller ko return karna hai?",
        "क्या आप पुष्टि करते हैं कि आपको ऑर्डर नहीं चाहिए और इसे विक्रेता को वापस करना है?",
        "இந்த ஆர்டர் வேண்டாம் என்றும் விற்பனையாளருக்கு திருப்பி அனுப்பவும் உறுதி செய்கிறீர்களா?"
    ],

    "close_politely": [
        "We apologize for the inconvenience. We will close this conversation. If you need further assistance, please contact Dellivery support through your usual order support channel. Thank you.",
        "Asuvidha ke liye maaf kijiye. Hum conversation yahin band karte hain. Agar aapko aur madad chahiye, apne order ke usual support channel se Dellivery support ko contact karein.",
        "असुविधा के लिए क्षमा करें। हम यह बातचीत समाप्त कर रहे हैं। अधिक सहायता के लिए अपने ऑर्डर के सामान्य सहायता माध्यम से Dellivery सहायता टीम से संपर्क करें। धन्यवाद।",
        "சிரமத்திற்கு மன்னிக்கவும். இந்த உரையாடலை முடிக்கிறோம். மேலும் உதவி தேவைப்பட்டால், உங்கள் ஆர்டருக்கான வழக்கமான உதவி சேனல் மூலம் Dellivery உதவிக் குழுவைத் தொடர்பு கொள்ளுங்கள். நன்றி."
    ],

    "no_promise": [
        "I'm sorry, we cannot offer refunds, discounts or free delivery. I can help you reschedule delivery or request a return of the order. Which would you prefer?",
        "Maaf kijiye, hum refund, discount ya free delivery ka vaada nahi kar sakte. Hum dobara delivery schedule karne ya order return ka request dene mein madad kar sakte hain. Aap kya chahenge?",
        "क्षमा करें, हम रिफंड, छूट या मुफ्त डिलीवरी का वादा नहीं कर सकते। हम दोबारा डिलीवरी की व्यवस्था करने या ऑर्डर वापस करने का अनुरोध करने में मदद कर सकते हैं। आप क्या चाहेंगे?",
        "மன்னிக்கவும், பணத்தைத் திருப்பித் தருதல், தள்ளுபடி அல்லது இலவச டெலிவரி வழங்க முடியாது. மீண்டும் டெலிவரி செய்ய அல்லது ஆர்டரை திருப்பி அனுப்பக் கோர உதவ முடியும். எதை விரும்புகிறீர்கள்?"
    ],

    "redirect": [
        "I can help you with your shipment and delivery. How can I assist with your order?",
        "Main aapke shipment aur delivery mein madad kar sakta hoon.",
        "मैं आपके ऑर्डर और डिलीवरी में सहायता कर सकता हूँ।",
        "உங்கள் ஆர்டர் மற்றும் டெலிவரி தொடர்பாக உதவ முடியும்."
    ],

    "clarify": [
        "Could you please clarify whether you want to reschedule, correct your address, pay online or refuse the order?",
        "Kripya batayein: reschedule, address change, online payment ya order nahi chahiye?",
        "कृपया बताएं: नई डिलीवरी, पता सुधार, ऑनलाइन भुगतान या ऑर्डर वापस करना?",
        "மீண்டும் டெலிவரி, முகவரி மாற்றம், ஆன்லைன் பணம் அல்லது ஆர்டர் வேண்டாமா?"
    ],

    "processing": [
        "Your request is being processed. Please wait.",
        "Aapki request process ho rahi hai. Kripya intezar karein.",
        "आपका अनुरोध संसाधित किया जा रहा है। कृपया प्रतीक्षा करें।",
        "உங்கள் கோரிக்கை செயல்படுத்தப்படுகிறது. காத்திருக்கவும்."
    ],

    "success_reattempt": [
        "Your delivery has been rescheduled to {date}, {slot}. Thank you!",
        "Aapki delivery {date} ko {slot} reschedule ho gayi hai. Dhanyavaad!",
        "आपकी डिलीवरी {date}, {slot} के लिए निर्धारित कर दी गई है। धन्यवाद!",
        "உங்கள் டெலிவரி {date} அன்று {slot} மாற்றப்பட்டுள்ளது. நன்றி!"
    ],

    "success_address": [
        "Your corrected delivery address has been updated successfully.",
        "Aapka naya delivery address update ho gaya hai.",
        "आपका डिलीवरी पता सफलतापूर्वक अपडेट हो गया है।",
        "உங்கள் புதிய டெலிவரி முகவரி வெற்றிகரமாக புதுப்பிக்கப்பட்டுள்ளது."
    ],

    "success_prepaid": [
        "Your order has been switched to prepaid payment. Please follow the payment instructions from Dellivery.",
        "Aapka order prepaid mein change ho gaya hai. Dellivery ke payment instructions follow karein.",
        "आपका ऑर्डर प्रीपेड में बदल दिया गया है। कृपया भुगतान निर्देशों का पालन करें।",
        "உங்கள் ஆர்டர் முன்பணம் செலுத்தும் முறைக்கு மாற்றப்பட்டுள்ளது. பணம் செலுத்தும் வழிமுறைகளைப் பின்பற்றவும்."
    ],

    "success_rto": [
        "Your return request has been confirmed. Thank you.",
        "Aapki return request confirm ho gayi hai. Dhanyavaad.",
        "आपका वापसी अनुरोध पुष्टि हो गया है। धन्यवाद।",
        "உங்கள் திருப்பி அனுப்பும் கோரிக்கை உறுதிசெய்யப்பட்டது. நன்றி."
    ],

    "success_opt_out": [
        "Your opt-out is confirmed. We will not send further automated messages about this shipment.",
        "Aapka opt-out confirm ho gaya hai. Is shipment ke baare mein ab aur automated messages nahi bheje jayenge.",
        "आपका संदेश बंद करने का अनुरोध स्वीकार कर लिया गया है। इस शिपमेंट के बारे में अब और स्वचालित संदेश नहीं भेजे जाएंगे।",
        "செய்திகளை நிறுத்தும் உங்கள் கோரிக்கை உறுதி செய்யப்பட்டது. இந்த ஷிப்மென்ட் குறித்து இனி தானியங்கி செய்திகள் அனுப்பப்படாது."
    ],

    "write_uncertain": [
        "We are verifying your request. Please do not submit it again.",
        "Hum aapki request verify kar rahe hain. Dobara bhejne ki zarurat nahi hai.",
        "हम आपके अनुरोध की पुष्टि कर रहे हैं। इसे दोबारा भेजने की आवश्यकता नहीं है।",
        "உங்கள் கோரிக்கை சரிபார்க்கப்படுகிறது. மீண்டும் அனுப்ப வேண்டாம்."
    ],

    "write_failed": [
        "We could not complete your request. Our support team will review it.",
        "Aapki request complete nahi ho payi. Support team ise review karegi.",
        "आपका अनुरोध पूरा नहीं हो सका। हमारी सहायता टीम इसकी समीक्षा करेगी।",
        "உங்கள் கோரிக்கையை முடிக்க முடியவில்லை. உதவிக் குழு இதை சரிபார்க்கும்."
    ],

    "reminder": [
        "Hello! Just a gentle reminder. Would you like help resolving your failed delivery?",
        "Namaste! Ek reminder: kya aapko delivery resolve karne mein madad chahiye?",
        "नमस्ते! क्या आपको अपनी डिलीवरी की समस्या हल करने में सहायता चाहिए?",
        "வணக்கம்! உங்கள் டெலிவரி சிக்கலை சரிசெய்ய உதவி வேண்டுமா?"
    ]
}


def render_reply(
    reply_key,
    language="en",
    state=None,
    data=None
):

    if reply_key is None:
        return None

    index = LANGUAGE_INDEX.get(language, 0)

    state = state or {}

    values = dict(
        (state.get("pending_action") or {}).get("payload", {})
    )

    values.update(data or {})

    if values.get("slot") in SLOT_NAMES:

        values["slot"] = SLOT_NAMES[
            values["slot"]
        ][index]

    template = REPLIES[reply_key][index]

    return template.format(**values)