# Status

The claims pilot is being built to `docs/PLAN.md`.

## Built

- `backend/`: FastAPI on SQLite. The database `backend/undercover.db` is created and seeded from `data/` on first start. It serves the claims queue, claims, policies with their plan terms, customers with their claim history, handlers, the policy wording and the agent's instructions (`backend/instructions.md`). It records the agent's steps and decisions, pays approved claims and holds any payout over $1,000 until a handler signs off
- `agent/`: the UnderCover Agent, LangChain's `create_agent` on OpenRouter. `run(claim_id, thread_id)` starts the claim, loads its instructions from the backend, reads the claim, policy, customer history and policy wording, records a decision and pays approved claims of $1,000 or less. Each tool call, result and reply is recorded as a step on the claim. It reaches everything through the backend's API
- `dashboard/`: React, Vite and TypeScript in the UnderCover brand, light and dark. The queue (`#/`) lists every claim with its status, decision and payout, with counts by status. A claim's page (`#/claims/CLM-1001`) shows the story, items, documents, decision with reasons and policy section, payment, policy and the agent's activity, which updates every two seconds while the claim is being worked. A claim awaiting sign-off has a sign-off control, where a handler picks their name and releases the payment. The queue refreshes every three seconds. `#/instructions` shows the agent's instructions, read only
- `e2e/`: one test of the queue page

## How to run it

- `npm run dev`: the backend on port 8000 and the dashboard on port 5173
- `uv run -m agent`: work every waiting claim in queue order (the backend must be running)
- `uv run -m agent CLM-1001`: work one claim
- `uv run -m backend.reset`: rebuild the database from `data/`
- `npm run check`: every check
