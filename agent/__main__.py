"""Work the claims queue: uv run -m agent, or one claim: uv run -m agent CLM-1001"""

import sys
import uuid

from agent.main import backend, run


def waiting_claims() -> list[str]:
    """Return the ids of the waiting claims, in queue order."""
    with backend() as client:
        claims = client.get("/api/claims").json()
    return [c["claim_id"] for c in claims if c["status"] == "waiting"]


def work(claim_id: str) -> None:
    """Run the agent on one claim and print the outcome."""
    print(f"{claim_id}: working")
    run(claim_id, f"{claim_id}-{uuid.uuid4().hex[:8]}")
    with backend() as client:
        claim = client.get(f"/api/claims/{claim_id}").json()
    decision = claim["decision"]
    if decision is None:
        print(f"{claim_id}: {claim['status']}, no decision recorded")
        return
    print(
        f"{claim_id}: {decision['decision']} ${decision['payout']:,.2f}, "
        f"{claim['status']} ({decision['policy_section']})\n  {decision['reasons']}"
    )


def main(claim_ids: list[str]) -> None:
    """Work the claims given, or every waiting claim in queue order."""
    for claim_id in claim_ids or waiting_claims():
        work(claim_id)


if __name__ == "__main__":
    main(sys.argv[1:])
