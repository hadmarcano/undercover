"""The UnderCover backend."""

import json
import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from backend import db

INSTRUCTIONS = Path(__file__).parent / "instructions.md"
POLICY_WORDING = db.DATA / "policy_wording.md"

Status = Literal["waiting", "in_progress", "awaiting_sign_off", "decided"]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    db.init()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)


def get_db() -> Iterator[sqlite3.Connection]:
    conn = db.connect()
    try:
        yield conn
    finally:
        conn.close()


DB = Annotated[sqlite3.Connection, Depends(get_db)]


class Item(BaseModel):
    description: str
    category: str
    amount: float


class Document(BaseModel):
    name: str
    type: str
    content: str


class Decision(BaseModel):
    decision: Literal["approve", "decline", "refer"]
    payout: float
    reasons: str
    policy_section: str
    decided_at: str


class Payment(BaseModel):
    amount: float
    paid_at: str


class SignOff(BaseModel):
    handler_id: str
    name: str
    signed_off_at: str


class ClaimSummary(BaseModel):
    claim_id: str
    customer_name: str
    claim_type: str
    summary: str
    amount_claimed: float
    submitted_on: str
    status: Status
    decision: str | None
    payout: float | None


class Claim(BaseModel):
    claim_id: str
    policy_id: str
    customer_id: str
    claim_type: str
    submitted_on: str
    incident_date: str
    incident_location: str
    summary: str
    story: str
    items: list[Item]
    amount_claimed: float
    documents: list[Document]
    status: Status
    decision: Decision | None
    payment: Payment | None
    sign_off: SignOff | None


class Markdown(BaseModel):
    content: str


def not_found(what: str) -> HTTPException:
    return HTTPException(status_code=404, detail=f"No {what} found.")


def claim_row(conn: sqlite3.Connection, claim_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM claims WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    if row is None:
        raise not_found(f"claim {claim_id}")
    return row


def to_claim(conn: sqlite3.Connection, row: sqlite3.Row) -> Claim:
    data = json.loads(row["data"])
    decision = payment = sign_off = None
    if row["decision"]:
        decision = Decision(
            decision=row["decision"],
            payout=row["payout"],
            reasons=row["reasons"],
            policy_section=row["policy_section"],
            decided_at=row["decided_at"],
        )
    if row["paid_at"]:
        payment = Payment(amount=row["paid_amount"], paid_at=row["paid_at"])
    if row["signed_off_by"]:
        handler = db.record(conn, "handler", row["signed_off_by"])
        sign_off = SignOff(
            handler_id=handler["handler_id"],
            name=handler["name"],
            signed_off_at=row["signed_off_at"],
        )
    return Claim(
        **data
        | {
            "status": row["status"],
            "decision": decision,
            "payment": payment,
            "sign_off": sign_off,
        }
    )


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims(conn: DB) -> list[ClaimSummary]:
    """List the claims queue in order, with each claim's status and decision."""
    names = {c["customer_id"]: c["name"] for c in db.records_of(conn, "customer")}
    rows = conn.execute("SELECT * FROM claims ORDER BY position").fetchall()
    summaries = []
    for row in rows:
        data = json.loads(row["data"])
        summaries.append(
            ClaimSummary(
                claim_id=row["claim_id"],
                customer_name=names[data["customer_id"]],
                claim_type=data["claim_type"],
                summary=data["summary"],
                amount_claimed=data["amount_claimed"],
                submitted_on=data["submitted_on"],
                status=row["status"],
                decision=row["decision"],
                payout=row["payout"],
            )
        )
    return summaries


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str, conn: DB) -> Claim:
    """Get one claim in full, with its decision, payment and sign-off."""
    return to_claim(conn, claim_row(conn, claim_id))


@app.get("/api/policies/{policy_id}", operation_id="get_policy")
def get_policy(policy_id: str, conn: DB) -> dict[str, Any]:
    """Get a policy with its plan's limits and the terms of its add-ons."""
    policy = db.record(conn, "policy", policy_id)
    if policy is None:
        raise not_found(f"policy {policy_id}")
    return policy | {
        "plan_terms": db.record(conn, "plan", policy["plan"]),
        "add_on_terms": [db.record(conn, "add_on", a) for a in policy["add_ons"]],
        "deductible_applies_to": db.record(conn, "rules", "deductible_applies_to"),
    }


@app.get("/api/customers/{customer_id}", operation_id="get_customer")
def get_customer(customer_id: str, conn: DB) -> dict[str, Any]:
    """Get a customer with their claim history."""
    customer = db.record(conn, "customer", customer_id)
    if customer is None:
        raise not_found(f"customer {customer_id}")
    return customer


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers(conn: DB) -> list[dict[str, Any]]:
    """List the claims handlers who can sign off payouts."""
    return db.records_of(conn, "handler")


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> Markdown:
    """Get the policy wording as Markdown."""
    return Markdown(content=POLICY_WORDING.read_text(encoding="utf-8"))


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> Markdown:
    """Get the UnderCover Agent's instructions as Markdown."""
    return Markdown(content=INSTRUCTIONS.read_text(encoding="utf-8"))
