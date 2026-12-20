"""The UnderCover database: SQLite, seeded from the business data in data/."""

import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

DATA = Path(__file__).parent.parent / "data"
DEFAULT_PATH = Path(__file__).parent / "undercover.db"

SCHEMA = """
DROP TABLE IF EXISTS records;
DROP TABLE IF EXISTS claims;
DROP TABLE IF EXISTS steps;
CREATE TABLE records (kind TEXT, id TEXT, data TEXT, PRIMARY KEY (kind, id));
CREATE TABLE claims (
    claim_id TEXT PRIMARY KEY,
    position INTEGER,
    data TEXT,
    status TEXT,
    decision TEXT,
    payout REAL,
    reasons TEXT,
    policy_section TEXT,
    decided_at TEXT,
    paid_amount REAL,
    paid_at TEXT,
    signed_off_by TEXT,
    signed_off_at TEXT
);
CREATE TABLE steps (
    step_id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT,
    kind TEXT,
    content TEXT,
    created_at TEXT
);
"""


def path() -> Path:
    """Return the database path, from DATABASE_PATH if set."""
    return Path(os.getenv("DATABASE_PATH", str(DEFAULT_PATH)))


def connect() -> sqlite3.Connection:
    """Open a connection that returns rows by column name."""
    conn = sqlite3.connect(path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def load(name: str) -> Any:
    """Load one JSON file from data/."""
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def seed(conn: sqlite3.Connection) -> int:
    """Rebuild every table from data/ and return the number of claims loaded."""
    conn.executescript(SCHEMA)
    plans = load("plans.json")
    records: list[tuple[str, str, Any]] = [
        ("company", "company", load("company.json")),
        ("rules", "deductible_applies_to", plans["deductible_applies_to"]),
    ]
    records += [("plan", p["plan"], p) for p in plans["plans"]]
    records += [("add_on", a["add_on"], a) for a in plans["add_ons"]]
    records += [("policy", p["policy_id"], p) for p in load("policies.json")]
    records += [("customer", c["customer_id"], c) for c in load("customers.json")]
    records += [("handler", h["handler_id"], h) for h in load("handlers.json")]
    conn.executemany(
        "INSERT INTO records VALUES (?, ?, ?)",
        [(kind, id_, json.dumps(data)) for kind, id_, data in records],
    )
    claims = load("claims.json")
    conn.executemany(
        "INSERT INTO claims (claim_id, position, data, status) VALUES (?, ?, ?, ?)",
        [(c["claim_id"], i, json.dumps(c), "waiting") for i, c in enumerate(claims)],
    )
    conn.commit()
    return len(claims)


def reset() -> int:
    """Rebuild the database from data/."""
    with closing(connect()) as conn:
        return seed(conn)


def init() -> None:
    """Create and seed the database if it has no claims table yet."""
    with closing(connect()) as conn:
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'claims'"
        ).fetchone()
        if not exists:
            seed(conn)


def record(conn: sqlite3.Connection, kind: str, id_: str) -> Any:
    """Return one record's data, or None if there is no such record."""
    row = conn.execute(
        "SELECT data FROM records WHERE kind = ? AND id = ?", (kind, id_)
    ).fetchone()
    return json.loads(row["data"]) if row else None


def records_of(conn: sqlite3.Connection, kind: str) -> list[Any]:
    """Return every record of one kind."""
    rows = conn.execute(
        "SELECT data FROM records WHERE kind = ? ORDER BY id", (kind,)
    ).fetchall()
    return [json.loads(row["data"]) for row in rows]
