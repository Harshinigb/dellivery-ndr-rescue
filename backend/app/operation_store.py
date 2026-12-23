import hashlib
import json

from app.database import get_connection


def prepare_operation(conversation_id, confirmation_id, action, payload):

    identity = json.dumps([
        conversation_id,
        confirmation_id,
        action
    ])

    operation_id = hashlib.sha256(
        identity.encode()
    ).hexdigest()

    payload_json = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False
    )

    with get_connection() as conn:

        result = conn.execute("""
            INSERT INTO operations
                (operation_id, conversation_id, action, payload_json)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (operation_id) DO NOTHING
        """, (
            operation_id,
            conversation_id,
            action,
            payload_json
        ))

        created = result.rowcount == 1

        row = conn.execute("""
            SELECT * FROM operations
            WHERE operation_id = ?
        """, (operation_id,)).fetchone()

        if row["payload_json"] != payload_json:
            raise ValueError("Operation ID reused with different payload")

        return dict(row), created


def get_operation(operation_id):

    with get_connection() as conn:

        row = conn.execute("""
            SELECT * FROM operations
            WHERE operation_id = ?
        """, (operation_id,)).fetchone()

        return dict(row) if row else None


def update_operation_status(operation_id, status):

    allowed_statuses = {
        "pending",
        "succeeded",
        "failed",
        "uncertain"
    }

    if status not in allowed_statuses:
        raise ValueError("Invalid operation status")

    with get_connection() as conn:

        conn.execute("""
            UPDATE operations
            SET status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE operation_id = ?
              AND status != 'succeeded'
        """, (status, operation_id))