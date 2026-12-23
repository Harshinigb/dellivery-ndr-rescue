import sqlite3
from pathlib import Path
from contextlib import contextmanager


DB_PATH = Path(__file__).resolve().parents[2] / "data" / "rescue.sqlite3"


@contextmanager
def get_connection():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")

    try:
        yield conn
        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def init_db():

    with get_connection() as conn:

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS shipments (
                tenant_scope TEXT NOT NULL,
                awb TEXT NOT NULL,
                ndr_id TEXT NOT NULL,
                brand TEXT,
                reason_code TEXT,
                language TEXT,
                status TEXT DEFAULT 'open',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (tenant_scope, awb)
            );

            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                tenant_scope TEXT NOT NULL,
                awb TEXT NOT NULL,
                ndr_id TEXT NOT NULL,
                language TEXT,
                status TEXT DEFAULT 'awaiting_reply',
                mode TEXT DEFAULT 'agent',
                state_json TEXT DEFAULT '{}',
                reminder_sent INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                resolved_at TEXT,
                UNIQUE (tenant_scope, ndr_id),
                FOREIGN KEY (tenant_scope, awb)
                    REFERENCES shipments (tenant_scope, awb)
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                sender TEXT NOT NULL,
                redacted_text TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations (id)
            );

            CREATE TABLE IF NOT EXISTS operations (
                operation_id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL,
                action TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations (id)
            );

            CREATE TABLE IF NOT EXISTS timeline (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_scope TEXT NOT NULL,
                awb TEXT NOT NULL,
                event_type TEXT NOT NULL,
                details_json TEXT DEFAULT '{}',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (tenant_scope, awb)
                    REFERENCES shipments (tenant_scope, awb)
            );

            CREATE TABLE IF NOT EXISTS brand_configs (
                tenant_scope TEXT NOT NULL,
                brand TEXT NOT NULL,
                config_json TEXT NOT NULL,
                PRIMARY KEY (tenant_scope, brand)
            );

            CREATE INDEX IF NOT EXISTS idx_messages_conversation
                ON messages (conversation_id);

            CREATE INDEX IF NOT EXISTS idx_timeline_shipment
                ON timeline (tenant_scope, awb);
        """)

        conn.execute("PRAGMA journal_mode = WAL")