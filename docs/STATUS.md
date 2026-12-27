# Status

The pilot is being built from `docs/PLAN.md`. Done so far: Phases 1 to 5.

- `backend/`: the claims records in SQLite, loaded from `data/`, and the API that reads and changes them. It blocks a payment over $1,000 until a handler signs off. The agent's instructions are in `backend/instructions.md`
- `agent/`: the UnderCover Agent, which works a claim with six tools and sends each step to the backend
- `dashboard/`: the queue, each claim in full with the agent's steps as they happen, sign-off and payment, and the agent's instructions, at http://localhost:5173
- `e2e/`: Playwright tests, with their own ports and a temporary database

## Commands

- `npm run dev`: start the backend and the dashboard
- `uv run -m agent`: work every waiting claim in queue order
- `uv run -m agent CLM-1001`: work one claim
- `uv run -m backend.seed`: reset the database to the starting queue
- `npm run check`: run every check

The agent needs the backend running and `OPENROUTER_API_KEY` in `.env`. It uses GPT-6 Luna, or the model in `MODEL_NAME`.

The database is `backend/undercover.db`, or the path in `UNDERCOVER_DB`. If you force the agent to quit in the middle of a claim, the claim can stay in progress. Release it with `release_claim` at http://localhost:8000/docs.
