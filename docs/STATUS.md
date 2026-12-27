# Status

The pilot is being built from `docs/PLAN.md`. Done so far: Phase 1.

- `backend/`: the claims records in SQLite, loaded from `data/`, and the read API
- `agent/`: a skeleton
- `dashboard/`: a skeleton
- `e2e/`: one test of the dashboard

## Commands

- `npm run dev`: start the backend and the dashboard
- `uv run -m backend.seed`: reset the database to the starting queue
- `npm run check`: run every check

The database is `backend/undercover.db`, or the path in `UNDERCOVER_DB`.
