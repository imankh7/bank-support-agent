import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path("data/bank.db")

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
            (customer_id, session_id, category, summary, created_at),
        )
        return cursor.lastrowid


def freeze_card(customer_id: int, last4: str) -> bool:
    with closing(connect()) as db, db:
        cursor = db.execute(
            "UPDATE cards SET status = 'frozen' WHERE customer_id = ? AND last4 = ?",
            (customer_id, last4),
        )
        return cursor.rowcount == 1