import json

from fastapi.testclient import TestClient

from backend import db
from backend.main import app

client = TestClient(app)
CLAIM = "/api/claims/CLM-1001"


def decide(decision: str, payout: float):
    return client.post(
        f"{CLAIM}/decision",
        json={
            "decision": decision,
            "payout": payout,
            "reasons": "The reasons.",
            "policy_section": "3. Trip Delay",
        },
    )


def pay(amount: float):
    return client.post(f"{CLAIM}/payment", json={"amount": amount})


def start():
    return client.post(f"{CLAIM}/start")


def test_start_claim():
    assert start().json()["status"] == "in_progress"
    assert start().status_code == 409
    assert client.post("/api/claims/CLM-9999/start").status_code == 404


def test_decline_and_refer_are_decided():
    start()
    claim = decide("decline", 0).json()
    assert claim["status"] == "decided"
    assert claim["decision"]["decision"] == "decline"
    assert claim["payment"] is None
    client.post("/api/claims/CLM-1002/start")
    referred = client.post(
        "/api/claims/CLM-1002/decision",
        json={
            "decision": "refer",
            "payout": 0,
            "reasons": "Needs a handler.",
            "policy_section": "5. Baggage",
        },
    )
    assert referred.json()["status"] == "decided"


def test_approve_and_pay_within_the_limit():
    start()
    assert decide("approve", 420).json()["status"] == "in_progress"
    claim = pay(420).json()
    assert claim["status"] == "decided"
    assert claim["payment"]["amount"] == 420
    assert claim["sign_off"] is None
    assert pay(420).status_code == 409


def test_payment_must_match_the_payout():
    start()
    decide("approve", 420)
    response = pay(500)
    assert response.status_code == 409
    assert "$420.00" in response.json()["detail"]


def test_payment_needs_an_approval():
    start()
    assert pay(100).status_code == 409
    decide("decline", 0)
    assert pay(100).status_code == 409


def test_payout_over_the_limit_waits_for_sign_off():
    start()
    assert decide("approve", 1500).json()["status"] == "awaiting_sign_off"
    response = pay(1500)
    assert response.status_code == 409
    assert "sign-off" in response.json()["detail"]
    claim = client.get(CLAIM).json()
    assert claim["status"] == "awaiting_sign_off"
    assert claim["payment"] is None

    claim = client.post(f"{CLAIM}/sign-off", json={"handler_id": "HND-01"}).json()
    assert claim["status"] == "decided"
    assert claim["payment"]["amount"] == 1500
    assert claim["sign_off"]["name"] == "Dana Whitfield"


def test_sign_off_refusals():
    sign_off = {"handler_id": "HND-01"}
    unknown = client.post(f"{CLAIM}/sign-off", json={"handler_id": "HND-99"})
    assert unknown.status_code == 404
    assert client.post(f"{CLAIM}/sign-off", json=sign_off).status_code == 409
    start()
    decide("approve", 1500)
    with db.connect() as conn:
        handler = db.record(conn, "handler", "HND-01") | {
            "can_approve_over_limit": False
        }
        conn.execute(
            "UPDATE records SET data = ? WHERE kind = 'handler' AND id = 'HND-01'",
            (json.dumps(handler),),
        )
    assert client.post(f"{CLAIM}/sign-off", json=sign_off).status_code == 409


def test_decide_refusals():
    assert decide("decline", 0).status_code == 409
    start()
    assert decide("pay", 0).status_code == 422
    assert decide("approve", 0).status_code == 422
    assert decide("decline", 50).status_code == 422
    decide("approve", 420)
    assert decide("approve", 420).status_code == 409


def test_steps_come_back_in_order():
    for kind, content in [("tool_call", "get_claim"), ("reply", "Done.")]:
        client.post(f"{CLAIM}/steps", json={"kind": kind, "content": content})
    steps = client.get(f"{CLAIM}/steps").json()
    assert [(s["kind"], s["content"]) for s in steps] == [
        ("tool_call", "get_claim"),
        ("reply", "Done."),
    ]
    assert client.get("/api/claims/CLM-9999/steps").status_code == 404


def test_queue_shows_decisions():
    start()
    decide("approve", 420)
    first = client.get("/api/claims").json()[0]
    assert first["decision"] == "approve"
    assert first["payout"] == 420
