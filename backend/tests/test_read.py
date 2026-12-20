import runpy
from pathlib import Path

from fastapi.testclient import TestClient

from backend import db
from backend.main import app

client = TestClient(app)
ROOT = Path(__file__).parent.parent.parent


def test_seeding_loads_the_queue():
    assert db.reset() == 25


def test_init_seeds_only_once(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "fresh.db"))
    db.init()
    with db.connect() as conn:
        conn.execute("UPDATE claims SET status = 'decided'")
    db.init()
    with TestClient(app) as started:
        assert started.get("/api/claims").json()[0]["status"] == "decided"


def test_reset_command(capsys):
    runpy.run_module("backend.reset", run_name="__main__")
    assert "Loaded 25 claims" in capsys.readouterr().out


def test_list_claims():
    claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert claims[0]["claim_id"] == "CLM-1001"
    assert claims[0]["customer_name"] == "Maya Patel"
    assert {c["status"] for c in claims} == {"waiting"}
    assert [c["claim_id"] for c in claims] == sorted(c["claim_id"] for c in claims)


def test_get_claim():
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "waiting"
    assert len(claim["items"]) == 3
    assert len(claim["documents"]) == 4
    assert claim["decision"] is None
    assert claim["payment"] is None
    assert claim["sign_off"] is None


def test_missing_claim():
    assert client.get("/api/claims/CLM-9999").status_code == 404


def test_get_policy():
    policy = client.get("/api/policies/POL-2001").json()
    assert policy["plan"] == "premium"
    assert policy["plan_terms"]["deductible"] == 50.0
    assert policy["add_on_terms"] == []
    assert policy["deductible_applies_to"] == ["baggage", "emergency_medical"]
    assert client.get("/api/policies/POL-0000").status_code == 404


def test_get_customer():
    customer = client.get("/api/customers/CUS-3001").json()
    assert customer["name"] == "Maya Patel"
    assert len(customer["previous_claims"]) == 1
    assert client.get("/api/customers/CUS-0000").status_code == 404


def test_list_handlers():
    names = [h["name"] for h in client.get("/api/handlers").json()]
    assert names == ["Dana Whitfield", "Marcus Oyelaran", "Priya Raman"]


def test_policy_wording_and_instructions():
    wording = client.get("/api/policy-wording").json()["content"]
    assert wording.startswith("# UnderCover Travel Insurance: Policy Wording")
    assert "UnderCover Agent" in client.get("/api/instructions").json()["content"]


def test_every_operation_is_documented_with_no_optional_inputs():
    for methods in app.openapi()["paths"].values():
        for operation in methods.values():
            assert operation["operationId"]
            assert operation["description"]
            assert "\n" not in operation["description"]
            for parameter in operation.get("parameters", []):
                assert parameter["required"]


def test_nothing_reads_the_answer_key():
    answer_key = "data/" + "evals"
    for folder in ("backend", "agent"):
        for file in (ROOT / folder).rglob("*.py"):
            if "tests" not in file.parts:
                text = file.read_text(encoding="utf-8")
                assert answer_key not in text
                assert '"evals"' not in text
