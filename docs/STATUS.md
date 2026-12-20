# Status

The claims pilot is built, to `docs/PLAN.md`.

## Built

- `backend/`: FastAPI on SQLite. The database `backend/undercover.db` is created and seeded from `data/` on first start, and never reads `data/evals/`. It serves the claims queue, claims, policies with their plan terms, customers with their claim history, handlers, the policy wording and the agent's instructions (`backend/instructions.md`). It records the agent's steps and decisions and pays approved claims. It refuses to pay a payout over $1,000 until a handler signs off, whatever the agent does.
- `agent/`: the UnderCover Agent, LangChain's `create_agent` on OpenRouter (`openai/gpt-6-luna` with low reasoning effort, or `MODEL_NAME`). `run(claim_id, thread_id)` starts the claim, loads its instructions from the backend, reads the claim, policy, customer history and policy wording, records a decision with its reasons and policy section, and pays approvals of $1,000 or less. Each tool call, result and reply is recorded as a step on the claim. It reaches everything through the backend's API.
- `dashboard/`: React, Vite and TypeScript in the UnderCover brand, light and dark.
  - `#/`: the queue, with each claim's status, decision and payout, and counts by status. It refreshes every three seconds.
  - `#/claims/CLM-1001`: a claim in full: story, items, documents, policy, the decision with its reasons and policy section, payment, and the agent's activity, which updates every two seconds while the claim is being worked. A claim awaiting sign-off has a sign-off control, where a handler picks their name and releases the payment.
  - `#/instructions`: the agent's instructions, read only.
- `e2e/`: Playwright tests of the queue, a claim, a decided claim with its steps, sign-off and the instructions. They run their own backend on port 8001, on a fresh database `e2e/e2e.db`, and their own dashboard on port 5174.

A claim's status is `waiting`, `in_progress`, `awaiting_sign_off` or `decided`.

## How to run it

- `npm run dev`: the backend on port 8000 and the dashboard on http://localhost:5173
- `npm run queue:run` (or `uv run -m agent`): work every waiting claim in queue order (the backend must be running)
- `uv run -m agent CLM-1001`: work one claim
- `npm run queue:reset` (or `uv run -m backend.reset`): clear every decision, payment and step, and rebuild the database from `data/`, which puts every claim back in the queue
- `npm run check`: every check

## Known limits

- A claim the agent has started can't be run again until the database is reset.
- The agent works from the policy wording alone, without the claims manual, as the spec asks. Claims that need the manual's rules are likely to be decided differently from the handlers.
