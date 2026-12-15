# NirmanAI agent guidelines

pstack skills live in `.agents/skills/` (pinned by `skills-lock.json`; `.claude/skills` links there for Claude Code). Read `.agents/skills/poteto-mode/SKILL.md` before non-trivial changes.

## Layout
- `backend/schemas.py` is the single source of truth for data shapes. `frontend/src/types.ts` mirrors it. Change both together.
- `backend/engine/` is pure: no network, no SQLite, no LLM SDK imports. LLM calls arrive as an injected callable from `backend/llm.py`.
- `backend/connectors/` and `backend/parsers/` are the only places that talk to outside services. Validate their data there.
- Deterministic scoring and eligibility rules live in `backend/engine/ranker.py`. Never hand them to an LLM.

## Rules
- Run tests with `.venv/bin/python -m pytest -q -W error` from the repo root.
- Every API key is optional. With no keys set, the app must still run end to end on bundled sample data and heuristic fallbacks, and must label that output honestly.
- Proposal text may only claim facts found in the saved company profile. Anything else becomes `[NEEDS HUMAN INPUT: ...]`.
- Quotes cited from an RFP must be checked against the parsed text; unverified quotes are marked `verified=false`.
- Fix a bug by first adding a test that fails.
- Do not report work as done until it has run against the real server.
