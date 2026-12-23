import json
import os

from cryptography.fernet import Fernet, InvalidToken

from app.config import settings
from app.database import get_connection
from app.repository import scope_for_key, get_conversation


def init_credential_store():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS tenant_credentials (
                tenant_scope TEXT PRIMARY KEY,
                encrypted_api_key BLOB NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)


def get_cipher():

    key = os.getenv("APP_ENCRYPTION_KEY")

    if not key:
        raise ValueError("Application encryption key is missing")

    return Fernet(key.encode())


def save_tms_credential(api_key):

    tenant_scope = scope_for_key(api_key)

    encrypted_key = get_cipher().encrypt(
        api_key.encode()
    )

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO tenant_credentials
                (tenant_scope, encrypted_api_key)
            VALUES (?, ?)
            ON CONFLICT (tenant_scope)
            DO UPDATE SET
                encrypted_api_key = excluded.encrypted_api_key
        """, (
            tenant_scope,
            encrypted_key
        ))

    return tenant_scope


def load_tms_credential(tenant_scope):

    with get_connection() as conn:

        row = conn.execute("""
            SELECT encrypted_api_key
            FROM tenant_credentials
            WHERE tenant_scope = ?
        """, (tenant_scope,)).fetchone()

    if not row:
        raise ValueError("TMS credential not found")

    try:

        api_key = get_cipher().decrypt(
            row["encrypted_api_key"]
        ).decode()

    except InvalidToken:

        raise ValueError(
            "Unable to decrypt TMS credential"
        ) from None

    if scope_for_key(api_key) != tenant_scope:
        raise ValueError("Invalid tenant credential")

    return api_key


def save_conversation_state(conversation_id, state, status=None):

    status = status or state.get(
        "stage", "awaiting_reply"
    )

    language = state.get("language", "en")

    with get_connection() as conn:

        result = conn.execute("""
            UPDATE conversations
            SET state_json = ?,
                status = ?,
                language = ?,
                updated_at = CURRENT_TIMESTAMP,
                resolved_at = CASE
                    WHEN ? IN ('resolved', 'closed', 'opted_out')
                    THEN COALESCE(resolved_at, CURRENT_TIMESTAMP)
                    ELSE NULL
                END
            WHERE id = ?
        """, (
            json.dumps(state, ensure_ascii=False),
            status,
            language,
            status,
            conversation_id
        ))

        if result.rowcount != 1:
            raise ValueError("Conversation not found")


def load_conversation_state(conversation_id):

    conversation = get_conversation(conversation_id)

    if not conversation:
        raise ValueError("Conversation not found")

    return json.loads(conversation["state_json"])