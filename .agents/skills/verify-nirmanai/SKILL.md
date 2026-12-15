---
name: verify-nirmanai
description: "Verify NirmanAI v1 end to end: build the React UI, serve it from one FastAPI process on an isolated port with a throwaway database and no API keys, and drive the full About Us → Discover & Rank → Pick & Propose flow in headless Chromium, keeping screenshots and downloads as evidence. Use before reporting UI, API, or deployment work complete."
---

# Verify NirmanAI

Runs the same thing the Docker image runs (FastAPI serving `/api/*` plus `frontend/dist`) and drives it like a user. Never reuse a server already running on `:8000` or `:5173`.

## Run

From the repo root:

```bash
.agents/skills/verify-nirmanai/scripts/run_verify.sh
```

The script:

1. Builds the UI with `npm ci && npm run build` in `frontend/`.
2. Starts `uvicorn backend.main:app` on `NIRMAN_PORT` (default `8765`) with a fresh `NIRMANAI_DB` and every API key unset, so the run uses bundled sample data, the local PDF parser, and template drafting.
3. Runs `scripts/verify_flow.py` in headless Chromium. It fails on any assertion, any uncaught page error, or any failed `/api` response it did not expect.
4. Stops the server and prints the evidence folder (`/tmp/nirmanai-verify-<timestamp>/`): `server.log`, a screenshot per step, the downloaded `.md` and `.docx`, and `result.txt`.

Needs Python Playwright in `.venv` (`pip install -r backend/requirements-dev.txt`, then `.venv/bin/python -m playwright install chromium`).

## What a pass means

The flow covers: switching company profiles reorders results; editing and saving a profile; filters and auto-fill; the Source Ranking & Yield bar; the Fit Breakdown panel; picking a bid; extracting criteria from the bundled sample RFP and from an uploaded PDF; unchecking a section; generating a draft; editing a section; and exporting `.md` and `.docx`.

It does not cover live SAM.gov, HigherGov, Reducto, or LLM calls, or the Docker image build itself. Report those as unverified unless you ran them separately.
