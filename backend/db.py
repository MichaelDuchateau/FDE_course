"""The SQLite database that holds the claims records."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

TABLES = {
    "company": "payout_approval_limit REAL NOT NULL",
    "claims": """
        position INTEGER PRIMARY KEY,
        claim_id TEXT NOT NULL UNIQUE,
        policy_id TEXT NOT NULL,
        customer_id TEXT NOT NULL,
        record TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'waiting',
        thread_id TEXT""",
    "policies": "policy_id TEXT PRIMARY KEY, record TEXT NOT NULL",
    "customers": "customer_id TEXT PRIMARY KEY, record TEXT NOT NULL",
    "plans": "plan TEXT PRIMARY KEY, record TEXT NOT NULL",
    "add_ons": "add_on TEXT PRIMARY KEY, record TEXT NOT NULL",
    "handlers": "handler_id TEXT PRIMARY KEY, record TEXT NOT NULL",
    "steps": """
        step_id INTEGER PRIMARY KEY,
        claim_id TEXT NOT NULL,
        thread_id TEXT NOT NULL,
        kind TEXT NOT NULL,
        name TEXT NOT NULL,
        detail TEXT NOT NULL,
        created_at TEXT NOT NULL""",
    "decisions": """
        claim_id TEXT PRIMARY KEY,
        decision TEXT NOT NULL,
        payout REAL NOT NULL,
        reason TEXT NOT NULL,
        policy_section INTEGER NOT NULL,
        decided_at TEXT NOT NULL""",
    "sign_offs": """
        claim_id TEXT PRIMARY KEY,
        handler_id TEXT NOT NULL,
        signed_off_at TEXT NOT NULL""",
    "payments": """
        claim_id TEXT PRIMARY KEY,
        amount REAL NOT NULL,
        paid_at TEXT NOT NULL""",
}


def path() -> Path:
    """Return the database file, which UNDERCOVER_DB can override."""
    default = Path(__file__).parent / "undercover.db"
    return Path(os.getenv("UNDERCOVER_DB", default))


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Open the database for reading."""
    connection = sqlite3.connect(path())
    connection.row_factory = sqlite3.Row
    try:
        yield connection
    finally:
        connection.close()


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """Open the database for writing, and undo everything if there is an error."""
    with connect() as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        yield connection
