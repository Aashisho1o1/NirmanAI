import json
import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from backend.parsers.base import ParsedDocument
from backend.presets import PRESETS
from backend.schemas import CompanyProfile, ProposalDraft

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "nirmanai.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (id TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS api_cache (key TEXT PRIMARY KEY, body TEXT NOT NULL, fetched_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS proposals (id TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS rfp_docs (opportunity_id TEXT PRIMARY KEY, body TEXT NOT NULL);
"""


def db_path() -> Path:
    return Path(os.environ.get("NIRMANAI_DB", DEFAULT_PATH))


@contextmanager
def connect():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init() -> None:
    """Idempotent: creates tables and seeds presets only where missing."""
    with connect() as c:
        c.executescript(SCHEMA)
        for p in PRESETS:
            c.execute("INSERT OR IGNORE INTO profiles VALUES (?, ?)", (p.id, p.model_dump_json()))
        c.execute("INSERT OR IGNORE INTO settings VALUES ('active_profile_id', ?)", (PRESETS[0].id,))


def list_profiles() -> list[CompanyProfile]:
    with connect() as c:
        rows = c.execute("SELECT body FROM profiles ORDER BY id").fetchall()
    return [CompanyProfile.model_validate_json(r[0]) for r in rows]


def get_profile(profile_id: str) -> CompanyProfile | None:
    with connect() as c:
        row = c.execute("SELECT body FROM profiles WHERE id = ?", (profile_id,)).fetchone()
    return CompanyProfile.model_validate_json(row[0]) if row else None


def save_profile(profile: CompanyProfile) -> CompanyProfile:
    saved = profile.model_copy(update={"updated_at": datetime.now(timezone.utc)})
    with connect() as c:
        c.execute("INSERT OR REPLACE INTO profiles VALUES (?, ?)", (saved.id, saved.model_dump_json()))
    return saved


def active_profile() -> CompanyProfile:
    with connect() as c:
        pid = c.execute("SELECT value FROM settings WHERE key = 'active_profile_id'").fetchone()[0]
    return get_profile(pid)


def set_active_profile(profile_id: str) -> CompanyProfile | None:
    profile = get_profile(profile_id)
    if profile:
        with connect() as c:
            c.execute("INSERT OR REPLACE INTO settings VALUES ('active_profile_id', ?)", (profile_id,))
    return profile


def cache_get(key: str, ttl_seconds: float) -> object | None:
    with connect() as c:
        row = c.execute("SELECT body, fetched_at FROM api_cache WHERE key = ?", (key,)).fetchone()
    if row and time.time() - row[1] < ttl_seconds:
        return json.loads(row[0])
    return None


def cache_put(key: str, body: object) -> None:
    with connect() as c:
        c.execute("INSERT OR REPLACE INTO api_cache VALUES (?, ?, ?)", (key, json.dumps(body), time.time()))


def save_rfp_doc(opportunity_id: str, doc: ParsedDocument) -> None:
    with connect() as c:
        c.execute("INSERT OR REPLACE INTO rfp_docs VALUES (?, ?)", (opportunity_id, doc.model_dump_json()))


def get_rfp_doc(opportunity_id: str) -> ParsedDocument | None:
    with connect() as c:
        row = c.execute("SELECT body FROM rfp_docs WHERE opportunity_id = ?", (opportunity_id,)).fetchone()
    return ParsedDocument.model_validate_json(row[0]) if row else None


def save_draft(draft: ProposalDraft) -> ProposalDraft:
    with connect() as c:
        c.execute("INSERT OR REPLACE INTO proposals VALUES (?, ?)", (draft.id, draft.model_dump_json()))
    return draft


def get_draft(draft_id: str) -> ProposalDraft | None:
    with connect() as c:
        row = c.execute("SELECT body FROM proposals WHERE id = ?", (draft_id,)).fetchone()
    return ProposalDraft.model_validate_json(row[0]) if row else None
