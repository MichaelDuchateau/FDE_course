"""Loads the business data into the database."""

import json
import sqlite3
from pathlib import Path
from typing import Any

from backend import db

DATA = Path(__file__).parents[1] / "data"


def read(data: Path, name: str) -> Any:
    """Return the contents of one of the business data files."""
    return json.loads((data / name).read_text(encoding="utf-8"))


def reset(data: Path = DATA) -> None:
    """Rebuild the database from the business data."""
    with db.transaction() as connection:
        for table, columns in db.TABLES.items():
            connection.execute(f"DROP TABLE IF EXISTS {table}")
            connection.execute(f"CREATE TABLE {table} ({columns})")
        load(connection, data)


def load(connection: sqlite3.Connection, data: Path) -> None:
    """Load each record, keeping the claims in queue order."""
    connection.execute(
        "INSERT INTO company VALUES (?)",
        (read(data, "company.json")["payout_approval_limit"],),
    )
    connection.executemany(
        "INSERT INTO claims (claim_id, policy_id, customer_id, record) "
        "VALUES (?, ?, ?, ?)",
        [
            (claim["claim_id"], claim["policy_id"], claim["customer_id"], dump(claim))
            for claim in read(data, "claims.json")
        ],
    )
    plans = read(data, "plans.json")
    connection.executemany(
        "INSERT INTO policies VALUES (?, ?)",
        [(row["policy_id"], dump(row)) for row in read(data, "policies.json")],
    )
    connection.executemany(
        "INSERT INTO customers VALUES (?, ?)",
        [(row["customer_id"], dump(row)) for row in read(data, "customers.json")],
    )
    connection.executemany(
        "INSERT INTO plans VALUES (?, ?)",
        [(row["plan"], dump(row)) for row in plans["plans"]],
    )
    connection.executemany(
        "INSERT INTO add_ons VALUES (?, ?)",
        [(row["add_on"], dump(row)) for row in plans["add_ons"]],
    )
    connection.executemany(
        "INSERT INTO handlers VALUES (?, ?)",
        [(row["handler_id"], dump(row)) for row in read(data, "handlers.json")],
    )


def dump(record: dict[str, Any]) -> str:
    """Return a record as JSON text."""
    return json.dumps(record, ensure_ascii=False)


def seed_if_new() -> None:
    """Load the business data unless the database already has it."""
    with db.connect() as connection:
        tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE name = 'claims'"
        ).fetchall()
    if not tables:
        reset()


if __name__ == "__main__":
    reset()
    print("The database is back to the starting queue.")
