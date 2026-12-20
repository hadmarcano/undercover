# Status

The claims pilot is being built to `docs/PLAN.md`.

## Built

- `backend/`: FastAPI on SQLite. The database `backend/undercover.db` is created and seeded from `data/` on first start. It serves the claims queue, claims, policies with their plan terms, customers with their claim history, handlers, the policy wording and the agent's instructions (`backend/instructions.md`). It records the agent's steps and decisions, pays approved claims and holds any payout over $1,000 until a handler signs off
- `agent/`: still the hello-world skeleton
- `dashboard/`: still the hello-world skeleton
- `e2e/`: one test of the skeleton page

## How to run it

- `npm run dev`: the backend on port 8000 and the dashboard on port 5173
- `uv run -m backend.reset`: rebuild the database from `data/`
- `npm run check`: every check
