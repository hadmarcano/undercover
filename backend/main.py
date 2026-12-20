"""The UnderCover backend."""

import json
import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field, model_validator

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


class StepIn(BaseModel):
    kind: Literal["tool_call", "tool_result", "reply"]
    content: str


class Step(StepIn):
    step_id: int
    created_at: str


class DecisionIn(BaseModel):
    decision: Literal["approve", "decline", "refer"]
    payout: float = Field(ge=0)
    reasons: str = Field(min_length=1)
    policy_section: str = Field(min_length=1)

    @model_validator(mode="after")
    def payout_matches_decision(self) -> "DecisionIn":
        if (self.decision == "approve") != (self.payout > 0):
            raise ValueError("An approval needs a payout, and only an approval pays.")
        return self


class PaymentIn(BaseModel):
    amount: float


class SignOffIn(BaseModel):
    handler_id: str


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=409, detail=detail)


def approval_limit(conn: sqlite3.Connection) -> float:
    return db.record(conn, "company", "company")["payout_approval_limit"]


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str, conn: DB) -> Claim:
    """Start work on a waiting claim, which moves it to in progress."""
    if claim_row(conn, claim_id)["status"] != "waiting":
        raise conflict(f"Claim {claim_id} is not waiting.")
    conn.execute(
        "UPDATE claims SET status = 'in_progress' WHERE claim_id = ?", (claim_id,)
    )
    conn.commit()
    return get_claim(claim_id, conn)


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str, conn: DB) -> list[Step]:
    """List the agent's steps on a claim, in order."""
    claim_row(conn, claim_id)
    rows = conn.execute(
        "SELECT * FROM steps WHERE claim_id = ? ORDER BY step_id", (claim_id,)
    ).fetchall()
    return [Step(**dict(row)) for row in rows]


@app.post("/api/claims/{claim_id}/steps", operation_id="add_step")
def add_step(claim_id: str, step: StepIn, conn: DB) -> Step:
    """Record one step the agent took on a claim."""
    claim_row(conn, claim_id)
    created_at = now()
    cursor = conn.execute(
        "INSERT INTO steps (claim_id, kind, content, created_at) VALUES (?, ?, ?, ?)",
        (claim_id, step.kind, step.content, created_at),
    )
    conn.commit()
    return Step(
        step_id=cursor.lastrowid or 0,
        kind=step.kind,
        content=step.content,
        created_at=created_at,
    )


@app.post("/api/claims/{claim_id}/decision", operation_id="decide_claim")
def decide_claim(claim_id: str, decision: DecisionIn, conn: DB) -> Claim:
    """Approve, decline or refer a claim in progress, with the payout and reasons."""
    row = claim_row(conn, claim_id)
    if row["status"] != "in_progress" or row["decision"]:
        raise conflict(f"Claim {claim_id} is not in progress or is already decided.")
    status = "decided"
    if decision.decision == "approve":
        over = decision.payout > approval_limit(conn)
        status = "awaiting_sign_off" if over else "in_progress"
    conn.execute(
        """UPDATE claims SET status = ?, decision = ?, payout = ?, reasons = ?,
        policy_section = ?, decided_at = ? WHERE claim_id = ?""",
        (
            status,
            decision.decision,
            decision.payout,
            decision.reasons,
            decision.policy_section,
            now(),
            claim_id,
        ),
    )
    conn.commit()
    return get_claim(claim_id, conn)


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, payment: PaymentIn, conn: DB) -> Claim:
    """Pay the approved payout on a claim, which must be within the approval limit."""
    row = claim_row(conn, claim_id)
    limit = approval_limit(conn)
    if row["decision"] != "approve":
        raise conflict(f"Claim {claim_id} has no approval to pay.")
    if row["paid_at"]:
        raise conflict(f"Claim {claim_id} is already paid.")
    if round(payment.amount, 2) != round(row["payout"], 2):
        raise conflict(
            f"The amount must equal the approved payout, ${row['payout']:,.2f}."
        )
    if row["payout"] > limit:
        raise conflict(
            f"A payout over ${limit:,.2f} needs a handler's sign-off. "
            "The payment is held until a handler signs off."
        )
    conn.execute(
        """UPDATE claims SET status = 'decided', paid_amount = ?, paid_at = ?
        WHERE claim_id = ?""",
        (row["payout"], now(), claim_id),
    )
    conn.commit()
    return get_claim(claim_id, conn)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, sign_off: SignOffIn, conn: DB) -> Claim:
    """Sign off a payout over the approval limit as a handler, which releases it."""
    row = claim_row(conn, claim_id)
    handler = db.record(conn, "handler", sign_off.handler_id)
    if handler is None:
        raise not_found(f"handler {sign_off.handler_id}")
    if row["status"] != "awaiting_sign_off":
        raise conflict(f"Claim {claim_id} is not awaiting sign-off.")
    if not handler["can_approve_over_limit"]:
        raise conflict(f"{handler['name']} cannot sign off payouts over the limit.")
    signed_at = now()
    conn.execute(
        """UPDATE claims SET status = 'decided', paid_amount = payout, paid_at = ?,
        signed_off_by = ?, signed_off_at = ? WHERE claim_id = ?""",
        (signed_at, sign_off.handler_id, signed_at, claim_id),
    )
    conn.commit()
    return get_claim(claim_id, conn)
