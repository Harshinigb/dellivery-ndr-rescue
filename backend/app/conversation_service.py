import asyncio
import json

from app.database import init_db, get_connection

from app.repository import (
    start_conversation,
    get_conversation,
    get_messages,
    save_message,
    scope_for_key
)

from app.conversation_store import (
    init_credential_store,
    save_tms_credential,
    load_tms_credential,
    save_conversation_state,
    load_conversation_state
)

from app.integrations.tms_client import TMSClient

from app.integrations.transport import (
    TMSTransport,
    RollingRateLimiter,
    TMSRequestError
)

from app.agent.messages import (
    get_opening_message,
    get_preferred_language
)

from app.agent.conversation import plan_message
from app.agent.llm_fallback import classify_fallback
from app.brand_config import (
    get_policy, select_language, brand_opening,
    brand_reply, enforce_policy, is_allowed
)
from app.agent.business_rules import validate_reattempt
from app.agent.safety import is_stop, mask_pii, safe_prompt_text
from app.agent.intent import detect_intent

from app.action_executor import execute_confirmed_action


START_LOCKS = {}
CONVERSATION_LOCKS = {}
TENANT_LIMITERS = {}


SUCCESS_REPLIES = {
    "reattempt": "success_reattempt",
    "address": "success_address",
    "payment-mode": "success_prepaid",
    "rto": "success_rto",
    "opt-out": "success_opt_out"
}


SHIPMENT_STATUSES = {
    "reattempt": "reattempt_scheduled",
    "address": "address_updated",
    "payment-mode": "prepaid_requested",
    "rto": "rto_confirmed",
    "opt-out": "opted_out"
}


def initialize_service():

    init_db()
    init_credential_store()


def create_tms_client(api_key):

    scope = scope_for_key(api_key)

    limiter = TENANT_LIMITERS.setdefault(
        scope,
        RollingRateLimiter()
    )

    tms = TMSClient(api_key)

    tms.transport = TMSTransport(
        tms.client,
        limiter=limiter
    )

    return tms


def record_event(conversation, event_type, details=None):

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO timeline
                (tenant_scope, awb, event_type, details_json)
            VALUES (?, ?, ?, ?)
        """, (
            conversation["tenant_scope"],
            conversation["awb"],
            event_type,
            json.dumps(details or {})
        ))


def update_shipment_status(conversation, status):

    with get_connection() as conn:

        conn.execute("""
            UPDATE shipments
            SET status = ?
            WHERE tenant_scope = ? AND awb = ?
        """, (
            status,
            conversation["tenant_scope"],
            conversation["awb"]
        ))


def message_response(text=None):

    return {
        "messages": [{"text": text}] if text else []
    }


def send_agent_reply(conversation, reply_key, state, data=None):

    if reply_key is None:

        return message_response()

    policy = get_policy(
        conversation["tenant_scope"],
        state.get("brand")
    )

    text = brand_reply(
        reply_key,
        state.get("language", "en"),
        state,
        data,
        policy=policy
    )

    stored_text = (
        mask_pii(text, address_context=True)
        if reply_key == "confirm_address"
        else text
    )

    save_message(
        conversation["id"],
        "agent",
        stored_text
    )

    record_event(
        conversation,
        "agent_message_sent",
        {"reply_key": reply_key}
    )

    return message_response(text)


async def begin_conversation(awb, api_key):

    scope = scope_for_key(api_key)

    lock = START_LOCKS.setdefault(
        (scope, awb),
        asyncio.Lock()
    )

    async with lock:

        async with create_tms_client(api_key) as tms:

            response = await tms.transport.request(
                "GET",
                "/v1/ndr",
                params={"awb": awb}
            )

            records = response.json()["data"]

            ndr = next(
                (item for item in records if item["awb"] == awb),
                None
            )

            if ndr is None:

                raise ValueError("NDR shipment not found")

            shipment = await tms.get_shipment(awb)

        save_tms_credential(api_key)

        policy = get_policy(scope, ndr.get("brand"))
        language = select_language(
            policy, get_preferred_language(ndr)
        )

        conversation, created = start_conversation(
            scope,
            ndr,
            language
        )

        conversation_id = conversation["id"]

        state = load_conversation_state(conversation_id)

        if not state:

            state = {
                "stage": "awaiting_reply",
                "language": language,
                "reason_code": ndr["reason_code"],
                "brand": ndr.get("brand"),
                "city": (
                    ndr.get("address") or {}
                ).get("city", "")
            }

        if shipment.get("opted_out") or state.get("opted_out"):

            state["opted_out"] = True
            state["stage"] = "closed"

            save_conversation_state(
                conversation_id,
                state,
                "opted_out"
            )

            return {
                "conversation_id": conversation_id,
                "messages": []
            }

        if state.get("stage") == "closed":

            return {
                "conversation_id": conversation_id,
                "messages": []
            }

        opening = brand_opening(
            ndr["reason_code"], language, policy
        )

        history = get_messages(conversation_id)

        if created or not history:

            save_conversation_state(
                conversation_id,
                state,
                "awaiting_reply"
            )

            save_message(
                conversation_id,
                "agent",
                opening
            )

            record_event(
                conversation,
                "customer_contacted"
            )

            messages = [{"text": opening}]

        elif state.get("stage") == "awaiting_reply":

            # Idempotent start response without storing
            # or sending another opening message.
            messages = [{"text": opening}]

        else:

            messages = []

        return {
            "conversation_id": conversation_id,
            "messages": messages
        }


async def check_address_serviceability(tms, payload):

    result = await tms.check_pincode(
        payload["pincode"]
    )

    return (
        result.get("valid") is True
        and result.get("serviceable") is True
    )


async def handle_customer_message(conversation_id, text):

    lock = CONVERSATION_LOCKS.setdefault(
        conversation_id,
        asyncio.Lock()
    )

    async with lock:

        conversation = get_conversation(conversation_id)

        if not conversation:

            raise ValueError("Conversation not found")

        state = load_conversation_state(conversation_id)

        stop_requested = is_stop(text)

        if state.get("opted_out"):

            if stop_requested:
                from app.opt_out_recovery import recover_opt_out_locked

                await recover_opt_out_locked(conversation, state)

            return message_response()

        if state.get("stage") == "closed" and not stop_requested:

            return message_response()

        reason_code = state.get("reason_code")

        intent = detect_intent(text, reason_code)

        if intent == "no_reply":
            return message_response()

        address_context = (
            intent == "address_update"
            or state.get("intent") == "address_update"
        )

        if address_context and not stop_requested:

            stored_text = mask_pii(
                text,
                address_context=True
            )

        else:

            stored_text = safe_prompt_text(text)

        save_message(
            conversation_id,
            "customer",
            stored_text
        )

        record_event(
            conversation,
            "customer_message_received"
        )

        if not stop_requested:

            if conversation["mode"] == "human":

                return message_response()

            if state.get("stage") == "human_review":

                return message_response()

            if state.get("stage") == "review_pending":

                if (
                    conversation["status"] != "review_pending"
                    or state.get("review_reason") != "no_reply"
                    or state.get("pending_action")
                ):

                    return message_response()

                state["stage"] = "collecting"

                state.pop("review_reason", None)

                # Remove from the review queue and
                # record recovery in the same transaction.

                with get_connection() as conn:

                    conn.execute("""
                        UPDATE conversations
                        SET status = 'collecting',
                            state_json = ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = ? AND mode = 'agent'
                    """, (
                        json.dumps(state, ensure_ascii=False),
                        conversation_id
                    ))

                    conn.execute("""
                        INSERT INTO timeline
                            (tenant_scope, awb, event_type, details_json)
                        VALUES (?, ?, ?, ?)
                    """, (
                        conversation["tenant_scope"],
                        conversation["awb"],
                        "late_reply_recovered",
                        json.dumps({
                            "conversation_id": conversation_id
                        })
                    ))

        if stop_requested:

            state.pop("review_reason", None)

            state["stage"] = "collecting"

        previous_state = state

        policy = get_policy(
            conversation["tenant_scope"],
            state.get("brand")
        )

        plan = plan_message(
            state,
            text,
            reason_code,
            state.get("language", "en"),
            state.get("city", "")
        )

        # Use the LLM only if the deterministic agent
        # needs clarification.
        #
        # Never consult the LLM for confirmation,
        # human takeover or STOP.

        llm_calls = int(state.get("llm_calls", 0))

        if (
            intent == "unknown"
            and plan["reply_key"] == "clarify"
            and plan["action"] is None
            and state.get("stage") in {
                "awaiting_reply",
                "collecting"
            }
            and not state.get("pending_action")
            and not address_context
            and reason_code != "ADDRESS_ISSUE"
            and llm_calls < 2
        ):

            classification = await classify_fallback(text)

            if classification.status in {
                "classified",
                "unknown",
                "unavailable"
            }:

                llm_calls += 1

                record_event(
                    conversation,
                    "llm_fallback",
                    {
                        "status": classification.status,
                        "intent": classification.intent,
                        "prompt_tokens": classification.prompt_tokens,
                        "completion_tokens": classification.completion_tokens
                    }
                )

            if classification.status == "classified":

                suggested = plan_message(
                    state,
                    text,
                    reason_code,
                    state.get("language", "en"),
                    state.get("city", ""),
                    intent_hint=classification.intent
                )

                # No model-assisted turn may authorize a TMS write.

                if suggested["action"] is None:

                    plan = suggested

            plan["state"]["llm_calls"] = llm_calls

        # Reload brand policy after the model request
        # in case the operations team changed it.

        policy = get_policy(
            conversation["tenant_scope"],
            state.get("brand")
        )

        plan, blocked = enforce_policy(
            plan, previous_state, policy
        )

        if blocked:

            record_event(
                conversation,
                "brand_action_blocked",
                {"action": blocked}
            )

        state = plan["state"]

        reply_key = plan["reply_key"]

        action = plan["action"]

        # Persist state before any external write.
        save_conversation_state(
            conversation_id,
            state,
            conversation["status"]
            if blocked and previous_state.get("stage") == "executing"
            else None
        )

        if reply_key == "confirm_address" or action:

            api_key = load_tms_credential(
                conversation["tenant_scope"]
            )

            async with create_tms_client(api_key) as tms:

                pending = action or state.get(
                    "pending_action", {}
                )

                action_type = pending.get("type")

                payload = pending.get("payload", {})

                if action_type == "address":

                    try:

                        serviceable = await check_address_serviceability(
                            tms,
                            payload
                        )

                    except TMSRequestError:

                        state["stage"] = "human_review"

                        save_conversation_state(
                            conversation_id,
                            state,
                            "human_review"
                        )

                        return send_agent_reply(
                            conversation,
                            "write_failed",
                            state
                        )

                    if not serviceable:

                        state["stage"] = "collecting"

                        state.get("fields", {}).pop(
                            "pincode", None
                        )

                        state.pop("pending_action", None)

                        save_conversation_state(
                            conversation_id,
                            state
                        )

                        return send_agent_reply(
                            conversation,
                            "unserviceable_pincode",
                            state
                        )

                if action:

                    if action_type == "reattempt":

                        try:

                            validate_reattempt(
                                payload["date"],
                                payload["slot"]
                            )

                        except ValueError:

                            state["stage"] = "collecting"

                            state.pop("pending_action", None)

                            save_conversation_state(
                                conversation_id,
                                state
                            )

                            return send_agent_reply(
                                conversation,
                                "invalid_schedule",
                                state
                            )

                    latest = get_policy(
                        conversation["tenant_scope"],
                        state.get("brand")
                    )

                    if not is_allowed(latest, action_type):

                        rejected, blocked = enforce_policy(
                            plan, previous_state, latest
                        )

                        state = rejected["state"]

                        record_event(
                            conversation,
                            "brand_action_blocked",
                            {"action": blocked}
                        )

                        save_conversation_state(
                            conversation_id,
                            state,
                            conversation["status"]
                            if previous_state.get("stage") == "executing"
                            else None
                        )

                        return send_agent_reply(
                            conversation,
                            rejected["reply_key"],
                            state
                        )

                    execution = await execute_confirmed_action(
                        tms,
                        conversation_id,
                        action["confirmation_id"],
                        action_type,
                        payload
                    )

                    state["operation_id"] = execution["operation_id"]

                    status = execution["status"]

                    if status == "succeeded":

                        state["stage"] = "closed"

                        state["completed_action"] = action_type

                        state.pop("pending_action", None)
                        state.pop("fields", None)

                        final_status = (
                            "opted_out"
                            if action_type == "opt-out"
                            else "resolved"
                        )

                        save_conversation_state(
                            conversation_id,
                            state,
                            final_status
                        )

                        update_shipment_status(
                            conversation,
                            SHIPMENT_STATUSES[action_type]
                        )

                        return send_agent_reply(
                            conversation,
                            SUCCESS_REPLIES.get(action_type),
                            state,
                            payload
                        )

                    if status == "uncertain":

                        state["stage"] = "executing"

                        save_conversation_state(
                            conversation_id,
                            state,
                            "uncertain"
                        )

                        if action_type == "opt-out":

                            return message_response()

                        return send_agent_reply(
                            conversation,
                            "write_uncertain",
                            state
                        )

                    state["stage"] = "human_review"

                    save_conversation_state(
                        conversation_id,
                        state,
                        "human_review"
                    )

                    if action_type == "opt-out":

                        return message_response()

                    return send_agent_reply(
                        conversation,
                        "write_failed",
                        state
                    )

        return send_agent_reply(
            conversation,
            reply_key,
            state
        )