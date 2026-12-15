# NirmanAI

Company profile → ranked procurement opportunities (SAM.gov, HigherGov) → pick a bid → criteria extracted from its RFP → grounded draft proposal with a compliance table, exported to Markdown or .docx.

## Run locally

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt
.venv/bin/uvicorn backend.main:app --port 8000      # API
cd frontend && npm ci && npm run dev                # UI on :5173, proxies /api to :8000
```

Tests: `.venv/bin/python -m pytest -q -W error`. Browser check: `.agents/skills/verify-nirmanai/scripts/run_verify.sh`.

## Keys (all optional)

See `backend/.env.example`. With no keys set, the app runs on bundled **sample data** (synthetic records and synthetic sample RFPs, labelled as such in the UI), the local PDF parser, rule-based criteria extraction, and template drafting.

## Deploy

The root `Dockerfile` builds the UI and serves it and `/api/*` from one uvicorn process on `$PORT`. Health check: `GET /api/health`. SQLite lives at `/app/data/nirmanai.db`; mount a volume there to keep profiles and drafts across redeploys. There is no login: everyone using one deployment shares the same profiles and drafts.
