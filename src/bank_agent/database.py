import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from bank_agent.privacy import hide_private

DB_PATH = Path(os.environ.get("BANK_DB", "data/bank.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cards (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    type TEXT NOT NULL,
    last4 TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active'
);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    session_id TEXT NOT NULL,
    category TEXT NOT NULL,
    summary TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    started_at TEXT NOT NULL,
    summary TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions (id),
    role TEXT NOT NULL,
    text TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

CUSTOMERS = [(1, "Sam Tremblay"), (2, "Priya Nair"), (3, "Leo Martin")]
CARDS = [
    (1, 1, "debit", "4821"),
    (2, 2, "debit", "7730"),
    (3, 2, "credit", "1159"),
    (4, 3, "credit", "9042"),
]


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


def setup() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect()) as db, db:
        db.executescript(SCHEMA)
        db.executemany("INSERT OR IGNORE INTO customers VALUES (?, ?)", CUSTOMERS)
        db.executemany(
            "INSERT OR IGNORE INTO cards (id, customer_id, type, last4) VALUES (?, ?, ?, ?)",
            CARDS,
        )


def get_cards(customer_id: int) -> list[dict]:
    with closing(connect()) as db:
        rows = db.execute(
            "SELECT type, last4, status FROM cards WHERE customer_id = ?",
            (customer_id,),
        )
        return [dict(row) for row in rows]


def create_ticket(customer_id: int, session_id: str, category: str, summary: str) -> int:
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with closing(connect()) as db, db:
        cursor = db.execute(
            "INSERT INTO tickets (customer_id, session_id, category, summary, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (customer_id, session_id, category, hide_private(summary), created_at),
        )
        return cursor.lastrowid


def freeze_card(customer_id: int, last4: str) -> bool:
    with closing(connect()) as db, db:
        cursor = db.execute(
            "UPDATE cards SET status = 'frozen' WHERE customer_id = ? AND last4 = ?",
            (customer_id, last4),
        )
        return cursor.rowcount == 1

def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def start_session(customer_id: int, session_id: str) -> None:
    with closing(connect()) as db, db:
        db.execute(
            "INSERT INTO sessions (id, customer_id, started_at) VALUES (?, ?, ?)",
            (session_id, customer_id, now()),
        )


def get_session(session_id: str) -> dict | None:
    """The session's owner and summary. A summary means the chat has ended."""
    with closing(connect()) as db:
        row = db.execute(
            "SELECT id, customer_id, summary FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        return dict(row) if row else None


def save_message(session_id: str, role: str, text: str) -> None:
    with closing(connect()) as db, db:
        db.execute(
            "INSERT INTO messages (session_id, role, text, created_at) VALUES (?, ?, ?, ?)",
            (session_id, role, hide_private(text), now()),
        )


def get_messages(session_id: str) -> list[dict]:
    with closing(connect()) as db:
        rows = db.execute(
            "SELECT role, text FROM messages WHERE session_id = ? ORDER BY id",
            (session_id,),
        )
        return [dict(row) for row in rows]


def save_summary(session_id: str, summary: str) -> None:
    with closing(connect()) as db, db:
        db.execute(
            "UPDATE sessions SET summary = ? WHERE id = ?",
            (hide_private(summary), session_id),
        )


def get_last_summary(customer_id: int) -> str | None:
    with closing(connect()) as db:
        row = db.execute(
            "SELECT summary From sessions WHERE customer_id=? AND summary IS NOT NULL ORDER BY started_at DESC LIMIT 1",
            (customer_id,),
        ).fetchone()
        return row["summary"] if row else None