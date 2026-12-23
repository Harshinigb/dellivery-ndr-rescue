from copy import deepcopy
from uuid import uuid4

from app.agent.safety import detect_language
from app.agent.intent import detect_intent
from app.agent.extractors import extract_schedule, extract_address
from app.agent.business_rules import (
    validate_reattempt,
    validate_address,
    validate_pincode
)


def plan_message(
    state, text, reason_code,
    language="en", city="", current_date=None, intent_hint=None
):

    state = deepcopy(state or {})

    stage = state.get("stage", "collecting")

    language = detect_language(
        text,
        state.get("language", language)
    )

    state["language"] = language

    def result(reply_key=None, action=None, outcome=None):

        return {
            "state": state,
            "reply_key": reply_key,
            "action": action,
            "outcome": outcome
        }

    def prepare_action(action_type, payload, reply_key):

        previous = state.get("pending_action")

        if (previous
                and previous["type"] == action_type
                and previous["payload"] == payload):

            confirmation_id = previous["confirmation_id"]

        else:

            confirmation_id = uuid4().hex

        state["pending_action"] = {
            "type": action_type,
            "payload": payload,
            "confirmation_id": confirmation_id
        }

        state["stage"] = "awaiting_confirmation"

        return result(reply_key)

    if stage == "closed" or state.get("opted_out"):
        return result()

    intent = detect_intent(text, reason_code)

    # An LLM may suggest only a non-authorizing intent.
    # It cannot confirm, opt out, close, or execute an action.

    if (
        intent == "unknown"
        and stage in {"awaiting_reply", "collecting"}
        and not state.get("pending_action")
        and intent_hint in {
            "reattempt",
            "address_update",
            "prepaid",
            "rto",
            "no_promise",
            "redirect"
        }
    ):

        intent = intent_hint

    # STOP does not require confirmation.
    if intent == "opt_out":

        state["opted_out"] = True
        state["stage"] = "executing"

        action = {
            "type": "opt-out",
            "payload": {},
            "confirmation_id": uuid4().hex
        }

        state["pending_action"] = action

        return result(
            action=action,
            outcome="opt_out"
        )

    if stage == "executing":

        if intent == "confirm":
            return result(action=state.get("pending_action"))

        return result("processing")

    if intent == "close_politely":

        state["stage"] = "closed"
        state.pop("pending_action", None)

        return result(
            "close_politely",
            outcome="close_politely"
        )

    if intent in {"no_promise", "redirect", "no_reply"}:

        return result(
            None if intent == "no_reply" else intent,
            outcome=intent
        )

    # Execute only after an explicit confirmation.
    if intent == "confirm" and stage == "awaiting_confirmation":

        state["stage"] = "executing"

        return result(
            action=state.get("pending_action")
        )

    # Reject a pending proposal without cancelling the shipment.
    if stage == "awaiting_confirmation":

        if text.strip().casefold() in {
            "no", "nahi", "नहीं", "இல்லை"
        }:

            state["stage"] = "collecting"
            state.pop("pending_action", None)

            return result("clarify")

    # Continue collecting previous information.
    if intent in {"unknown", "confirm"}:

        intent = state.get("intent", intent)

    if intent == "reattempt":

        fields = state.get("fields", {}) if (
            state.get("intent") == intent
        ) else {}

        extracted = extract_schedule(text, current_date)

        fields.update({
            key: value
            for key, value in extracted.items()
            if value is not None
        })

        state["intent"] = intent
        state["fields"] = fields
        state["stage"] = "collecting"
        state.pop("pending_action", None)

        if not fields.get("date") or not fields.get("slot"):
            return result("ask_schedule")

        try:

            payload = validate_reattempt(
                fields["date"],
                fields["slot"],
                current_date
            )

        except ValueError:

            return result("invalid_schedule")

        payload["note"] = "Customer confirmed in chat"

        return prepare_action(
            "reattempt",
            payload,
            "confirm_schedule"
        )

    if intent == "address_update":

        fields = state.get("fields", {}) if (
            state.get("intent") == intent
        ) else {}

        fields.update(extract_address(text))

        if city and not fields.get("city"):
            fields["city"] = city

        state["intent"] = intent
        state["fields"] = fields
        state["stage"] = "collecting"
        state.pop("pending_action", None)

        if fields.get("pincode") and not validate_pincode(
            fields["pincode"]
        ):
            return result("invalid_pincode")

        required = [
            "line1", "landmark", "city", "pincode"
        ]

        if not all(fields.get(key) for key in required):
            return result("ask_address")

        try:

            payload = validate_address(
                fields["line1"],
                fields["landmark"],
                fields["city"],
                fields["pincode"]
            )

        except ValueError:

            return result("ask_address")

        return prepare_action(
            "address",
            payload,
            "confirm_address"
        )

    if intent == "prepaid":

        state["intent"] = intent

        return prepare_action(
            "payment-mode",
            {"mode": "prepaid"},
            "confirm_prepaid"
        )

    if intent == "rto":

        state["intent"] = intent

        return prepare_action(
            "rto",
            {"reason": "Customer refused or did not order"},
            "confirm_rto"
        )

    return result("clarify")