import asyncio
from app.brand_config import (
    get_policy,
    select_language,
    brand_opening
)

from app.conversation_service import (
    create_tms_client,
    START_LOCKS,
    record_event
)

from app.repository import (
    scope_for_key,
    start_conversation,
    get_messages,
    save_message
)

from app.conversation_store import (
    save_tms_credential,
    load_conversation_state,
    save_conversation_state
)

from app.agent.messages import (
    get_opening_message,
    get_preferred_language
)


async def ingest_ndr(ndr, tenant_scope):

    awb = ndr["awb"]

    lock = START_LOCKS.setdefault(
        (tenant_scope, awb),
        asyncio.Lock()
    )

    async with lock:

        policy = get_policy(
            tenant_scope, ndr.get("brand")
        )

        language = select_language(
            policy, get_preferred_language(ndr)
        )

        conversation, created = start_conversation(
            tenant_scope,
            ndr,
            language
        )

        conversation_id = conversation["id"]

        state = load_conversation_state(conversation_id)

        if state.get("opted_out") or ndr.get("opted_out"):
            return False

        if state.get("stage") == "closed":
            return False

        if not created and get_messages(conversation_id):
            return False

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

        opening = brand_opening(
            ndr["reason_code"], language, policy
        )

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
            "customer_contacted",
            {"channel": "web_chat"}
        )

        return True


async def poll_ndrs(api_key, max_pages=None):

    tenant_scope = scope_for_key(api_key)

    page = 1
    pages_fetched = 0
    records_fetched = 0
    conversations_created = 0

    visited_pages = set()

    async with create_tms_client(api_key) as tms:

        while page is not None:

            if page in visited_pages:
                raise ValueError(
                    "Repeated pagination cursor"
                )

            visited_pages.add(page)

            result = await tms.get_ndr_page(
                page=page,
                status="open"
            )

            if pages_fetched == 0:
                save_tms_credential(api_key)

            pages_fetched += 1

            records = result["data"]

            records_fetched += len(records)

            for ndr in records:

                created = await ingest_ndr(
                    ndr,
                    tenant_scope
                )

                if created:
                    conversations_created += 1

            page = result.get("next_page")

            if max_pages and pages_fetched >= max_pages:
                break

    return {
        "pages_fetched": pages_fetched,
        "records_fetched": records_fetched,
        "conversations_created": conversations_created
    }