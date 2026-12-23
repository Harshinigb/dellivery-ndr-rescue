import hashlib
import json
import uuid

from app.database import get_connection


def scope_for_key(api_key):
    return hashlib.sha256(api_key.encode()).hexdigest()


def start_conversation(tenant_scope, ndr, language="en"):

    awb = ndr["awb"]
    ndr_id = ndr["ndr_id"]

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO shipments
                (tenant_scope, awb, ndr_id, brand, reason_code, language)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (tenant_scope, awb)
            DO UPDATE SET
                ndr_id = excluded.ndr_id,
                brand = excluded.brand,
                reason_code = excluded.reason_code,
                language = excluded.language
        """, (
            tenant_scope,
            awb,
            ndr_id,
            ndr.get("brand"),
            ndr.get("reason_code"),
            language
        ))

        conversation_id = uuid.uuid4().hex

        result = conn.execute("""
            INSERT INTO conversations
                (id, tenant_scope, awb, ndr_id, language)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (tenant_scope, ndr_id)
            DO NOTHING
        """, (
            conversation_id,
            tenant_scope,
            awb,
            ndr_id,
            language
        ))

        created = result.rowcount == 1

        if created:
            conn.execute("""
                INSERT INTO timeline
                    (tenant_scope, awb, event_type, details_json)
                VALUES (?, ?, ?, ?)
            """, (
                tenant_scope,
                awb,
                "conversation_started",
                json.dumps({"conversation_id": conversation_id})
            ))

        row = conn.execute("""
            SELECT * FROM conversations
            WHERE tenant_scope = ? AND ndr_id = ?
        """, (tenant_scope, ndr_id)).fetchone()

        return dict(row), created


def get_conversation(conversation_id):

    with get_connection() as conn:

        row = conn.execute("""
            SELECT * FROM conversations WHERE id = ?
        """, (conversation_id,)).fetchone()

        return dict(row) if row else None


def save_message(conversation_id, sender, redacted_text):

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO messages
                (conversation_id, sender, redacted_text)
            VALUES (?, ?, ?)
        """, (conversation_id, sender, redacted_text))

        conn.execute("""
            UPDATE conversations
            SET updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (conversation_id,))


def get_messages(conversation_id):

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM messages
            WHERE conversation_id = ?
            ORDER BY id
        """, (conversation_id,)).fetchall()

        return [dict(row) for row in rows]