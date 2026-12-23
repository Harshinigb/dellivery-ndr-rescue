import hashlib
import hmac
import json
import re

from app.database import get_connection


ACTIVE_STATUSES = {
    "queued", "initiated", "ringing", "in-progress"
}

FINAL_STATUSES = {
    "completed", "busy", "failed", "no-answer", "canceled"
}

PROVIDER_STATUSES = ACTIVE_STATUSES | FINAL_STATUSES


def target_tag(config):

    return hmac.new(
        config.auth_token.encode(),
        config.test_to.encode(),
        hashlib.sha256
    ).hexdigest()


def init_voice_store():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS voice_attempts (
                conversation_id TEXT PRIMARY KEY,
                tenant_scope TEXT NOT NULL,
                target_tag TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'enrolled',
                call_sid TEXT,
                provider_status TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                claimed_at TEXT,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations (id)
            )
        """)


def eligible_demo(conn, scope, conversation_id, after_reminder=False):

    demo_table = conn.execute("""
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'demo_requests'
    """).fetchone()

    if not demo_table:
        return None

    row = conn.execute("""
        SELECT c.* FROM conversations c
        JOIN demo_requests d
          ON d.tenant_scope = c.tenant_scope
         AND d.conversation_id = c.id
         AND d.awb = c.awb
        WHERE c.id = ?
          AND c.tenant_scope = ?
          AND d.status = 'ready'
          AND c.mode = 'agent'
    """, (conversation_id, scope)).fetchone()

    if not row:
        return None

    try:
        state = json.loads(row["state_json"])

    except (ValueError, TypeError):
        return None

    if not isinstance(state, dict) or state.get("opted_out"):
        return None

    if after_reminder:

        if (
            row["status"] != "review_pending"
            or not row["reminder_sent"]
            or state.get("review_reason") != "no_reply"
        ):
            return None

    elif row["status"] not in {
        "awaiting_reply", "review_pending"
    }:

        return None

    reply = conn.execute("""
        SELECT 1 FROM messages
        WHERE conversation_id = ?
          AND sender = 'customer'
        LIMIT 1
    """, (conversation_id,)).fetchone()

    if reply:
        return None

    return row


def write_voice_event(conn, conversation_id, event_type, details):

    conn.execute("""
        INSERT INTO timeline
            (tenant_scope, awb, event_type, details_json)
        SELECT tenant_scope, awb, ?, ?
        FROM conversations
        WHERE id = ?
    """, (
        event_type,
        json.dumps(details),
        conversation_id
    ))


def enroll_voice_demo(scope, conversation_id, tag):

    if not re.fullmatch(r"[a-f0-9]{64}", tag):
        return False

    init_voice_store()

    with get_connection() as conn:

        conn.execute("BEGIN IMMEDIATE")

        row = eligible_demo(
            conn, scope, conversation_id
        )

        if not row:
            return False

        result = conn.execute("""
            INSERT OR IGNORE INTO voice_attempts
                (conversation_id, tenant_scope, target_tag)
            VALUES (?, ?, ?)
        """, (conversation_id, scope, tag))

        if result.rowcount != 1:
            return False

        write_voice_event(
            conn, conversation_id, "voice_enrolled",
            {"test_recipient_only": True}
        )

        return True


def list_voice_candidates(tag):

    init_voice_store()

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT v.conversation_id, v.tenant_scope
            FROM voice_attempts v
            JOIN conversations c
              ON c.id = v.conversation_id
            WHERE v.state = 'enrolled'
              AND v.target_tag = ?
              AND c.status = 'review_pending'
              AND c.mode = 'agent'
              AND c.reminder_sent = 1
            ORDER BY v.created_at, v.conversation_id
        """, (tag,)).fetchall()

        return [dict(row) for row in rows]


def claim_voice_attempt(scope, conversation_id, tag):

    init_voice_store()

    with get_connection() as conn:

        conn.execute("BEGIN IMMEDIATE")

        row = eligible_demo(
            conn, scope, conversation_id,
            after_reminder=True
        )

        if not row:
            return False

        recent = conn.execute("""
            SELECT COUNT(*) FROM voice_attempts
            WHERE claimed_at >= datetime('now', '-1 hour')
        """).fetchone()[0]

        if recent >= 5:
            return False

        result = conn.execute("""
            UPDATE voice_attempts
            SET state = 'claimed',
                claimed_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE conversation_id = ?
              AND tenant_scope = ?
              AND target_tag = ?
              AND state = 'enrolled'
        """, (conversation_id, scope, tag))

        if result.rowcount != 1:
            return False

        write_voice_event(
            conn, conversation_id,
            "voice_attempt_claimed",
            {"state": "claimed"}
        )

        return True


def finish_voice_attempt(scope, conversation_id, result):

    state = result.get("state")
    call_sid = result.get("call_sid")
    provider_status = result.get("provider_status")

    if state == "accepted":

        if not (
            isinstance(call_sid, str)
            and re.fullmatch(r"CA[0-9a-fA-F]{32}", call_sid)
        ):
            state = "uncertain"

    elif state in {
        "rejected", "configuration_error", "disabled"
    }:

        state = "rejected"

    else:

        state = "uncertain"

    if state != "accepted":
        call_sid = None
        provider_status = None

    elif provider_status not in PROVIDER_STATUSES:
        provider_status = "unknown"

    with get_connection() as conn:

        conn.execute("BEGIN IMMEDIATE")

        updated = conn.execute("""
            UPDATE voice_attempts
            SET state = ?,
                call_sid = ?,
                provider_status = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE conversation_id = ?
              AND tenant_scope = ?
              AND state = 'claimed'
        """, (
            state, call_sid, provider_status,
            conversation_id, scope
        ))

        if updated.rowcount != 1:
            return False

        write_voice_event(
            conn, conversation_id, "voice_attempt_result",
            {"state": state, "provider_status": provider_status}
        )

        return True


def get_voice_attempt(scope, conversation_id):

    init_voice_store()

    with get_connection() as conn:

        row = conn.execute("""
            SELECT conversation_id, tenant_scope,
                   state, call_sid, provider_status,
                   created_at, claimed_at, updated_at
            FROM voice_attempts
            WHERE conversation_id = ?
              AND tenant_scope = ?
        """, (conversation_id, scope)).fetchone()

        return dict(row) if row else None


def update_voice_status(scope, conversation_id, new_status):

    if new_status not in PROVIDER_STATUSES:
        return False

    with get_connection() as conn:

        conn.execute("BEGIN IMMEDIATE")

        row = conn.execute("""
            SELECT provider_status FROM voice_attempts
            WHERE conversation_id = ?
              AND tenant_scope = ?
              AND state = 'accepted'
        """, (conversation_id, scope)).fetchone()

        if (
            not row
            or row["provider_status"] == new_status
            or row["provider_status"] in FINAL_STATUSES
        ):
            return False

        conn.execute("""
            UPDATE voice_attempts
            SET provider_status = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE conversation_id = ?
              AND tenant_scope = ?
        """, (new_status, conversation_id, scope))

        write_voice_event(
            conn, conversation_id, "voice_status_updated",
            {"provider_status": new_status}
        )

        return True