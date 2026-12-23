"""Reconcile interrupted STOP requests without customer messages."""

import asyncio
import json

from app import conversation_service as service

from app.action_executor import (
    execute_confirmed_action,
    record_outcome
)

from app.conversation_store import (
    load_tms_credential,
    save_conversation_state
)

from app.database import get_connection

from app.integrations.transport import TMSRequestError

from app.operation_store import prepare_operation

from app.repository import get_conversation


async def recover_opt_out_locked(conversation, state):

    """Caller must hold the existing conversation lock."""

    pending = state.get("pending_action") or {}

    if (
        not state.get("opted_out")
        or pending.get("type") != "opt-out"
    ):

        return "skipped"

    confirmation_id = pending.get(
        "confirmation_id"
    )

    if (
        not confirmation_id
        or pending.get("payload") != {}
    ):

        return "needs_review"

    cid = conversation["id"]

    operation, _ = prepare_operation(
        cid,
        confirmation_id,
        "opt-out",
        {}
    )

    operation_id = operation["operation_id"]

    state["operation_id"] = operation_id

    if operation["status"] == "failed":

        state["stage"] = "human_review"

        save_conversation_state(
            cid,
            state,
            "human_review"
        )

        return "needs_review"

    if operation["status"] != "succeeded":

        state["stage"] = "executing"

        save_conversation_state(
            cid,
            state,
            "uncertain"
        )

        try:

            api_key = load_tms_credential(
                conversation["tenant_scope"]
            )

            async with service.create_tms_client(
                api_key
            ) as tms:

                shipment = await tms.get_shipment(
                    conversation["awb"]
                )

                if shipment.get("opted_out") is True:

                    record_outcome(
                        operation_id,
                        "succeeded"
                    )

                    status = "succeeded"

                elif shipment.get("opted_out") is False:

                    result = await execute_confirmed_action(
                        tms,
                        cid,
                        confirmation_id,
                        "opt-out",
                        {}
                    )

                    status = result["status"]

                else:

                    return "deferred"

        except (
            TMSRequestError,
            ValueError,
            AttributeError
        ):

            return "deferred"

        if status == "failed":

            state["stage"] = "human_review"

            save_conversation_state(
                cid,
                state,
                "human_review"
            )

            return "needs_review"

        if status != "succeeded":

            return "deferred"

    state["stage"] = "closed"

    state["completed_action"] = "opt-out"

    state.pop("pending_action", None)

    state.pop("fields", None)

    state.pop("intent", None)

    # Finalize local state and timeline atomically.

    with get_connection() as conn:

        conn.execute("""
            UPDATE conversations

            SET state_json = ?,

                status = 'opted_out',

                updated_at = CURRENT_TIMESTAMP,

                resolved_at = COALESCE(
                    resolved_at,
                    CURRENT_TIMESTAMP
                )

            WHERE id = ?
        """, (
            json.dumps(
                state,
                ensure_ascii=False
            ),
            cid
        ))

        conn.execute("""
            UPDATE shipments

            SET status = 'opted_out'

            WHERE tenant_scope = ?

                AND awb = ?
        """, (
            conversation["tenant_scope"],
            conversation["awb"]
        ))

        conn.execute("""
            INSERT INTO timeline (
                tenant_scope,
                awb,
                event_type,
                details_json
            )

            VALUES (
                ?,
                ?,
                'opt_out_recovered',
                ?
            )
        """, (
            conversation["tenant_scope"],
            conversation["awb"],
            json.dumps({
                "operation_id": operation_id
            })
        ))

    # Never send an additional message after STOP.

    return "confirmed"


async def process_opt_out_recovery(limit=5):

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT c.id

            FROM conversations c

            LEFT JOIN operations o

                ON o.operation_id = json_extract(
                    c.state_json,
                    '$.operation_id'
                )

                AND o.action = 'opt-out'

            WHERE json_extract(
                c.state_json,
                '$.opted_out'
            ) = 1

            AND json_extract(
                c.state_json,
                '$.pending_action.type'
            ) = 'opt-out'

            AND (
                o.status IS NULL
                OR o.status != 'failed'
            )

            ORDER BY c.updated_at, c.id

            LIMIT ?
        """, (
            max(1, min(limit, 20)),
        )).fetchall()

    counts = {
        "confirmed": 0,
        "deferred": 0,
        "needs_review": 0,
        "skipped": 0
    }

    for row in rows:

        cid = row["id"]

        lock = service.CONVERSATION_LOCKS.setdefault(
            cid,
            asyncio.Lock()
        )

        async with lock:

            conversation = get_conversation(cid)

            if not conversation:

                continue

            state = json.loads(
                conversation["state_json"]
            )

            outcome = await recover_opt_out_locked(
                conversation,
                state
            )

            counts[outcome] += 1

    return counts