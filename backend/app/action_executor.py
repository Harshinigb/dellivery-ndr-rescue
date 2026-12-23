import json

from app.database import get_connection
from app.repository import get_conversation, scope_for_key
from app.operation_store import prepare_operation
from app.integrations.transport import (
    AmbiguousWriteError,
    TMSRequestError
)


def record_outcome(operation_id, status):

    with get_connection() as conn:

        result = conn.execute("""
            UPDATE operations
            SET status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE operation_id = ?
              AND status != 'succeeded'
              AND status != ?
        """, (status, operation_id, status))

        row = conn.execute("""
            SELECT o.*, c.awb, c.tenant_scope
            FROM operations o
            JOIN conversations c ON o.conversation_id = c.id
            WHERE o.operation_id = ?
        """, (operation_id,)).fetchone()

        if result.rowcount == 1:
            conn.execute("""
                INSERT INTO timeline
                    (tenant_scope, awb, event_type, details_json)
                VALUES (?, ?, ?, ?)
            """, (
                row["tenant_scope"],
                row["awb"],
                "operation_" + status,
                json.dumps({
                    "operation_id": operation_id,
                    "action": row["action"]
                })
            ))

        return {
            "operation_id": operation_id,
            "status": row["status"]
        }


async def execute_confirmed_action(
    tms, conversation_id, confirmation_id, action, payload
):

    conversation = get_conversation(conversation_id)

    if not conversation:
        raise ValueError("Conversation not found")

    if conversation["tenant_scope"] != scope_for_key(tms.api_key):
        raise ValueError("Tenant mismatch")

    allowed_actions = {
        "reattempt",
        "address",
        "payment-mode",
        "rto",
        "opt-out"
    }

    if action not in allowed_actions:
        raise ValueError("Unsupported action")

    operation, created = prepare_operation(
        conversation_id,
        confirmation_id,
        action,
        payload
    )

    operation_id = operation["operation_id"]

    if operation["status"] in {"succeeded", "failed"}:
        return {
            "operation_id": operation_id,
            "status": operation["status"]
        }

    try:

        await tms._write(
            conversation["awb"],
            action,
            payload,
            operation_id
        )

    except AmbiguousWriteError:

        return record_outcome(operation_id, "uncertain")

    except TMSRequestError:

        return record_outcome(operation_id, "failed")

    except ValueError:

        return record_outcome(operation_id, "uncertain")

    return record_outcome(operation_id, "succeeded")