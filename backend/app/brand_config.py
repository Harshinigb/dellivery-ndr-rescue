from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator
)

from app.database import get_connection
from app.agent.messages import (
    get_opening_message,
    STOP_MESSAGES
)
from app.agent.replies import render_reply


ACTIONS = (
    "reattempt",
    "address",
    "payment-mode",
    "rto"
)

LANGUAGES = (
    "en",
    "hinglish",
    "hi",
    "ta"
)


class BrandPolicy(BaseModel):

    model_config = ConfigDict(extra="forbid")

    tone: Literal[
        "neutral", "warm", "formal"
    ] = "neutral"

    allowed_actions: list[
        Literal[
            "reattempt",
            "address",
            "payment-mode",
            "rto"
        ]
    ] = Field(
        default_factory=lambda: list(ACTIONS)
    )

    languages: list[
        Literal["en", "hinglish", "hi", "ta"]
    ] = Field(
        default_factory=lambda: list(LANGUAGES),
        min_length=1
    )

    @field_validator(
        "allowed_actions",
        "languages"
    )
    @classmethod
    def unique_values(cls, values):

        if len(values) != len(set(values)):
            raise ValueError("Duplicate values")

        return values


def get_policy(scope, brand):

    with get_connection() as conn:

        row = conn.execute(
            """
            SELECT config_json
            FROM brand_configs
            WHERE tenant_scope = ?
              AND brand = ?
            """,
            (scope, brand)
        ).fetchone()

    if row:
        return BrandPolicy.model_validate_json(
            row["config_json"]
        )

    return BrandPolicy()


def save_policy(scope, brand, policy):

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO brand_configs
                (tenant_scope, brand, config_json)
            VALUES (?, ?, ?)

            ON CONFLICT (tenant_scope, brand)
            DO UPDATE SET
                config_json = excluded.config_json
        """, (
            scope,
            brand,
            policy.model_dump_json()
        ))


def list_brands(scope):

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT brand FROM shipments
            WHERE tenant_scope = ?
              AND brand IS NOT NULL

            UNION

            SELECT brand FROM brand_configs
            WHERE tenant_scope = ?

            ORDER BY brand
        """, (scope, scope)).fetchall()

    return [
        {
            "brand": row["brand"],
            **get_policy(
                scope,
                row["brand"]
            ).model_dump()
        }
        for row in rows
    ]


def select_language(policy, language):

    if language in policy.languages:
        return language

    return policy.languages[0]


def is_allowed(policy, action):

    return (
        action == "opt-out"
        or action in policy.allowed_actions
    )


COPY = {

    "en": (
        "We are following up on your unsuccessful delivery.",
        "This option is not available for this order.",
        "We cannot offer refunds, discounts or free delivery.",
        "Available options: ",
        "Please contact your usual order support channel.",
        [
            "reschedule delivery",
            "correct address",
            "request prepaid payment",
            "request return"
        ],
        "We're here to help. ",
        "Dear customer, "
    ),

    "hinglish": (
        "Hum aapki failed delivery ke baare mein baat kar rahe hain.",
        "Yeh option is order ke liye available nahi hai.",
        "Hum refund, discount ya free delivery ka vaada nahi kar sakte.",
        "Available options: ",
        "Kripya apne usual order support channel se contact karein.",
        [
            "delivery reschedule",
            "address update",
            "prepaid payment",
            "return request"
        ],
        "Hum aapki madad ke liye hain. ",
        "Priya grahak, "
    ),

    "hi": (
        "हम आपकी असफल डिलीवरी के संबंध में संपर्क कर रहे हैं।",
        "इस ऑर्डर के लिए यह विकल्प उपलब्ध नहीं है।",
        "हम रिफंड, छूट या मुफ्त डिलीवरी का वादा नहीं कर सकते।",
        "उपलब्ध विकल्प: ",
        "कृपया अपने सामान्य ऑर्डर सहायता माध्यम से संपर्क करें।",
        [
            "दोबारा डिलीवरी",
            "पता सुधार",
            "प्रीपेड भुगतान",
            "वापसी अनुरोध"
        ],
        "हम आपकी मदद के लिए हैं। ",
        "प्रिय ग्राहक, "
    ),

    "ta": (
        "தவறிய டெலிவரி குறித்து தொடர்பு கொள்கிறோம்.",
        "இந்த ஆர்டருக்கு இந்த விருப்பம் கிடைக்காது.",
        "பணத்தைத் திருப்பித் தருதல், தள்ளுபடி அல்லது இலவச டெலிவரிக்கு உத்தரவாதம் அளிக்க முடியாது.",
        "கிடைக்கும் விருப்பங்கள்: ",
        "உங்கள் வழக்கமான ஆர்டர் உதவி சேனலை தொடர்பு கொள்ளவும்.",
        [
            "மீண்டும் டெலிவரி",
            "முகவரி மாற்றம்",
            "முன்பணம்",
            "திருப்பி அனுப்புதல்"
        ],
        "உங்களுக்கு உதவ நாங்கள் இருக்கிறோம். ",
        "அன்பார்ந்த வாடிக்கையாளரே, "
    )
}


def style(text, policy, language):

    if not text:
        return text

    if policy.tone == "warm":
        return COPY[language][6] + text

    if policy.tone == "formal":
        return COPY[language][7] + text

    return text


def options(policy, language):

    words = COPY[language]

    choices = [
        name
        for action, name in zip(
            ACTIONS,
            words[5]
        )
        if action in policy.allowed_actions
    ]

    if choices:
        return words[3] + ", ".join(choices) + "."

    return words[4]


def brand_opening(reason, language, policy):

    language = select_language(
        policy,
        language
    )

    if set(policy.allowed_actions) == set(ACTIONS):

        text = get_opening_message(
            reason,
            language
        )

    else:

        text = (
            COPY[language][0]
            + " "
            + options(policy, language)
        )

        text += "\n\n" + STOP_MESSAGES[language]

    return style(text, policy, language)


def brand_reply(
    key,
    language,
    state=None,
    data=None,
    *,
    policy
):

    language = select_language(
        policy,
        language
    )

    if key == "policy_blocked":

        text = (
            COPY[language][1]
            + " "
            + options(policy, language)
        )

    elif (
        key in {"clarify", "no_promise"}
        and set(policy.allowed_actions) != set(ACTIONS)
    ):

        text = options(policy, language)

        if key == "no_promise":

            text = COPY[language][2] + " " + text

    else:

        text = render_reply(
            key,
            language,
            state,
            data
        )

    if key in {
        "success_opt_out",
        "close_politely"
    }:

        return text

    return style(text, policy, language)


REPLY_ACTIONS = {
    "ask_schedule": "reattempt",
    "invalid_schedule": "reattempt",
    "confirm_schedule": "reattempt",
    "ask_address": "address",
    "invalid_pincode": "address",
    "unserviceable_pincode": "address",
    "confirm_address": "address",
    "confirm_prepaid": "payment-mode",
    "confirm_rto": "rto"
}


def enforce_policy(plan, previous, policy):

    state = plan["state"]

    state["language"] = select_language(
        policy,
        state.get("language", "en")
    )

    action = (
        (plan.get("action") or {}).get("type")
        or REPLY_ACTIONS.get(plan["reply_key"])
    )

    if not action or is_allowed(policy, action):

        return plan, None

    if previous.get("stage") == "executing":

        previous = dict(previous)

        previous["language"] = state["language"]

        return {
            "state": previous,
            "action": None,
            "reply_key": "write_uncertain",
            "outcome": None
        }, action

    state["stage"] = "collecting"

    for key in (
        "pending_action",
        "fields",
        "intent"
    ):

        state.pop(key, None)

    return {
        "state": state,
        "action": None,
        "reply_key": "policy_blocked",
        "outcome": None
    }, action