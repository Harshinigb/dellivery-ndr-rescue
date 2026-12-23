import argparse
import json
import os
import sqlite3

from collections import Counter
from datetime import datetime

from app.config import settings
from app import database
from app.repository import scope_for_key


EXPECTED_EVENTS = Counter({
    "conversation_started": 1,
    "customer_contacted": 1,
    "reminder_sent": 1,
    "escalated_no_reply": 1
})


def find_candidates(conn, scope):

    rows = conn.execute("""
        SELECT *
        FROM conversations
        WHERE tenant_scope = ?
          AND status = 'human_review'
          AND mode = 'human'
    """, (scope,)).fetchall()

    candidates = []

    for row in rows:

        if not row["reminder_sent"]:
            continue

        state = json.loads(row["state_json"])

        if (
            state.get("stage") != "human_review"
            or state.get("opted_out")
            or state.get("pending_action")
            or state.get("operation_id")
            or state.get("completed_action")
        ):

            continue

        # Only migrate shipments with one conversation.

        count = conn.execute("""
            SELECT COUNT(*)
            FROM conversations
            WHERE tenant_scope = ?
              AND awb = ?
        """, (
            scope,
            row["awb"]
        )).fetchone()[0]

        if count != 1:

            continue

        messages = conn.execute("""
            SELECT sender
            FROM messages
            WHERE conversation_id = ?
            ORDER BY id
        """, (
            row["id"],
        )).fetchall()

        # Exactly two agent messages must exist:
        # opening message and one reminder.

        senders = [
            message["sender"]
            for message in messages
        ]

        if senders != ["agent", "agent"]:

            continue

        # Never migrate a conversation with
        # an existing TMS operation.

        operation = conn.execute("""
            SELECT 1
            FROM operations
            WHERE conversation_id = ?
            LIMIT 1
        """, (
            row["id"],
        )).fetchone()

        if operation:

            continue

        events = conn.execute("""
            SELECT event_type
            FROM timeline
            WHERE tenant_scope = ?
              AND awb = ?
        """, (
            scope,
            row["awb"]
        )).fetchall()

        actual_events = Counter(
            event["event_type"]
            for event in events
        )

        # Protect conversations with additional
        # human activity or other workflow events.

        if actual_events != EXPECTED_EVENTS:

            continue

        candidates.append((row, state))

    return len(rows), candidates


def create_backup():

    backup_dir = (
        database.DB_PATH.parents[2]
        / "dellivery-review-migration-backups"
    )

    backup_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    stamp = datetime.now().strftime(
        "%Y%m%d-%H%M%S-%f"
    )

    destination = (
        backup_dir
        / f"rescue-before-review-migration-{stamp}.sqlite3"
    )

    with database.get_connection() as source:

        target = sqlite3.connect(destination)

        try:

            source.backup(target)

        finally:

            target.close()

    return destination


def migrate(conn, scope, expected_count):

    total, candidates = find_candidates(
        conn,
        scope
    )

    if len(candidates) != expected_count:

        raise RuntimeError(
            f"Candidate count changed to {len(candidates)}. "
            "Run dry-run again."
        )

    for row, state in candidates:

        state["stage"] = "review_pending"

        state["review_reason"] = "no_reply"

        changed = conn.execute("""
            UPDATE conversations
            SET status = 'review_pending',
                mode = 'agent',
                state_json = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
              AND tenant_scope = ?
              AND status = 'human_review'
              AND mode = 'human'
        """, (
            json.dumps(state, ensure_ascii=False),
            row["id"],
            scope
        ))

        if changed.rowcount != 1:

            raise RuntimeError(
                "Conversation changed during migration"
            )

        conn.execute("""
            INSERT INTO timeline (
                tenant_scope,
                awb,
                event_type,
                details_json
            )
            VALUES (?, ?, ?, ?)
        """, (
            scope,
            row["awb"],
            "legacy_review_migrated",
            json.dumps({
                "conversation_id": row["id"]
            })
        ))

    return (
        len(candidates),
        total - len(candidates)
    )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--apply",
        action="store_true"
    )

    parser.add_argument(
        "--expected-count",
        type=int
    )

    args = parser.parse_args()

    if args.apply and args.expected_count is None:

        parser.error(
            "--apply requires --expected-count "
            "from a fresh dry-run"
        )

    key = os.getenv("TMS_API_KEY")

    if not key:

        raise SystemExit(
            "TMS_API_KEY is not configured."
        )

    if not database.DB_PATH.is_file():

        raise SystemExit(
            "Project database not found."
        )

    scope = scope_for_key(key)

    with database.get_connection() as conn:

        total, candidates = find_candidates(
            conn,
            scope
        )

    print(
        "Legacy human-review conversations:",
        total
    )

    print(
        "Eligible untouched no-reply conversations:",
        len(candidates)
    )

    print(
        "Protected or ambiguous conversations:",
        total - len(candidates)
    )

    if not args.apply:

        print(
            "DRY RUN: No records changed. "
            "No live TMS requests."
        )

        return

    if len(candidates) != args.expected_count:

        raise SystemExit(
            "Candidate count changed. Run dry-run again."
        )

    if not candidates:

        print("Nothing to migrate.")

        return

    backup = create_backup()

    print(
        "Private database backup:",
        backup
    )

    with database.get_connection() as conn:

        conn.execute("BEGIN IMMEDIATE")

        migrated, protected = migrate(
            conn,
            scope,
            args.expected_count
        )

    print(
        "Migrated to awaiting review:",
        migrated
    )

    print(
        "Protected human-review records:",
        protected
    )

    print(
        "Migration complete. "
        "No TMS requests or customer messages sent."
    )


if __name__ == "__main__":

    main()