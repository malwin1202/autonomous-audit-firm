# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""SQLite persistence and append-only audit log helpers."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "audit_firm.db"

# Jurisdiction-neutral default profile.  The demo is not tied to any single
# country's company, tax or employment statutes; the engagement records the
# accounting and auditing framework that applies.  A future engagement can
# override this column with a country-specific profile.
DEFAULT_JURISDICTION = (
    "International — IFRS Accounting Standards as issued by the IASB, "
    "International Standards on Auditing (ISAs) and the IESBA Code of Ethics"
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE IF NOT EXISTS engagements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_name TEXT NOT NULL,
    framework TEXT,
    audit_standard TEXT,
    year_end TEXT,
    currency TEXT,
    jurisdiction TEXT,
    status TEXT DEFAULT 'seeded',
    current_stage TEXT DEFAULT 'Not started',
    progress INTEGER DEFAULT 0,
    summary_json TEXT,
    materiality_json TEXT,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    filename TEXT NOT NULL,
    doc_type TEXT,
    filepath TEXT,
    size INTEGER,
    sha256 TEXT,
    registered_at TEXT
);

CREATE TABLE IF NOT EXISTS dataset_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    dataset TEXT NOT NULL,
    row_no INTEGER NOT NULL,
    data_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_dataset ON dataset_rows(engagement_id, dataset);

CREATE TABLE IF NOT EXISTS tb_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    row_no INTEGER,
    account_code TEXT,
    account_name TEXT,
    category TEXT,
    current_debit REAL,
    current_credit REAL,
    prior_debit REAL,
    prior_credit REAL
);

CREATE TABLE IF NOT EXISTS gl_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    row_no INTEGER,
    entry_no TEXT,
    date TEXT,
    account_code TEXT,
    account_name TEXT,
    description TEXT,
    reference TEXT,
    debit REAL,
    credit REAL,
    posted_by TEXT,
    posted_at TEXT,
    source TEXT
);
CREATE INDEX IF NOT EXISTS idx_gl ON gl_entries(engagement_id, account_code);

CREATE TABLE IF NOT EXISTS planted_errors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    error_type TEXT,
    title TEXT,
    amount REAL,
    account TEXT,
    assertion TEXT,
    doc_ref TEXT,
    expected_detection INTEGER
);

CREATE TABLE IF NOT EXISTS risks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    cycle TEXT,
    risk_ref TEXT,
    assertion TEXT,
    description TEXT,
    inherent_risk TEXT,
    significant INTEGER DEFAULT 0,
    fraud_risk INTEGER DEFAULT 0,
    linked_procedures_json TEXT
);

CREATE TABLE IF NOT EXISTS workpapers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    workpaper_ref TEXT,
    cycle TEXT,
    title TEXT,
    objective TEXT,
    assertions TEXT,
    procedures_json TEXT,
    conclusion TEXT,
    confidence REAL,
    status TEXT,
    reviewer_note TEXT,
    evidence_count INTEGER,
    prepared_by TEXT,
    reviewed_by TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS exceptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    exception_ref TEXT,
    exception_type TEXT,
    severity TEXT,
    title TEXT,
    description TEXT,
    amount REAL,
    account TEXT,
    assertion TEXT,
    cycle TEXT,
    proposed_adjustment TEXT,
    fs_impact_json TEXT,
    materiality_class TEXT,
    evidence_id INTEGER,
    workpaper_ref TEXT,
    status TEXT DEFAULT 'Open',
    detected_by TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    document_id INTEGER,
    filename TEXT,
    locator TEXT,
    excerpt TEXT,
    reliability TEXT,
    sha256 TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS supporting_evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    evidence_id INTEGER NOT NULL,
    workpaper_name TEXT NOT NULL,
    assertion TEXT,
    locator TEXT,
    created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_supporting_evidence ON supporting_evidence(engagement_id, workpaper_name);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    ts TEXT,
    actor TEXT,
    action TEXT,
    details TEXT,
    prev_hash TEXT,
    hash TEXT
);

CREATE TABLE IF NOT EXISTS artifacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    kind TEXT,
    filename TEXT,
    filepath TEXT,
    size INTEGER,
    created_at TEXT,
    refresh_pending INTEGER NOT NULL DEFAULT 0,
    refresh_error TEXT
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    status TEXT,
    stages_json TEXT,
    stats_json TEXT
);

CREATE TABLE IF NOT EXISTS review_packs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    content_json TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS partner_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    decision TEXT,
    partner_name TEXT,
    comment TEXT,
    decided_at TEXT
);

CREATE TABLE IF NOT EXISTS stage_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    stage_key TEXT NOT NULL,
    stage_no INTEGER,
    label TEXT,
    status TEXT DEFAULT 'pending',
    started_at TEXT,
    finished_at TEXT,
    summary TEXT,
    exceptions_found INTEGER DEFAULT 0,
    UNIQUE(engagement_id, stage_key)
);

CREATE TABLE IF NOT EXISTS pbc_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    pbc_ref TEXT NOT NULL,
    category TEXT,
    title TEXT,
    description TEXT,
    risk_refs_json TEXT,
    procedure_ref TEXT,
    priority TEXT,
    requested_at TEXT,
    due_date TEXT,
    status TEXT,
    client_agent TEXT,
    auditor_agent TEXT,
    ax_reviewer_agent TEXT,
    responded_at TEXT,
    reviewed_at TEXT,
    approved_at TEXT,
    prepared_by TEXT,
    reviewed_by TEXT,
    approved_by TEXT,
    source_dataset TEXT,
    source_file TEXT,
    source_rows INTEGER,
    schedule_name TEXT,
    schedule_columns_json TEXT,
    schedule_rows_json TEXT,
    schedule_total REAL,
    tb_account TEXT,
    tb_account_name TEXT,
    tb_balance REAL,
    difference REAL,
    tb_agreed INTEGER DEFAULT 0,
    recon_basis TEXT,
    response_notes TEXT,
    exception_ref TEXT,
    evidence_id INTEGER,
    evidence_locator TEXT,
    evidence_excerpt TEXT,
    document_sha256 TEXT,
    unit TEXT DEFAULT 'USD',
    follow_up_ref TEXT
);
CREATE INDEX IF NOT EXISTS idx_pbc ON pbc_requests(engagement_id, pbc_ref);

CREATE TABLE IF NOT EXISTS pbc_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    pbc_ref TEXT NOT NULL,
    seq INTEGER,
    ts TEXT,
    from_agent TEXT,
    to_agent TEXT,
    message_type TEXT,
    body TEXT
);
CREATE INDEX IF NOT EXISTS idx_pbc_msg ON pbc_messages(engagement_id, pbc_ref, seq);

CREATE TABLE IF NOT EXISTS controls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    control_ref TEXT NOT NULL,
    cycle TEXT,
    risk_refs_json TEXT,
    name TEXT,
    description TEXT,
    control_type TEXT,
    timing TEXT,
    frequency TEXT,
    owner TEXT,
    population TEXT,
    sample_size INTEGER,
    tested_count INTEGER,
    exceptions_count INTEGER,
    test_procedure TEXT,
    test_result TEXT,
    conclusion TEXT,
    deficiency TEXT,
    further_procedure TEXT,
    linked_exception_refs_json TEXT,
    workpaper_ref TEXT,
    evidence_id INTEGER,
    evidence_dataset TEXT,
    evidence_locator TEXT,
    evidence_excerpt TEXT,
    document_sha256 TEXT
);
CREATE INDEX IF NOT EXISTS idx_controls ON controls(engagement_id, control_ref);

CREATE TABLE IF NOT EXISTS je_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL,
    entry_no TEXT,
    manual_ref TEXT,
    journal_date TEXT,
    posted_at TEXT,
    posted_by TEXT,
    reference TEXT,
    description TEXT,
    debit_account TEXT,
    credit_account TEXT,
    amount REAL,
    rules_hit_json TEXT,
    hit_count INTEGER DEFAULT 0,
    risk_band TEXT,
    linked_exception_ref TEXT,
    evidence_id INTEGER
);
CREATE INDEX IF NOT EXISTS idx_je ON je_results(engagement_id, entry_no);

CREATE TABLE IF NOT EXISTS sampling_settings (
    engagement_id INTEGER PRIMARY KEY,
    seed INTEGER NOT NULL,
    random_seed INTEGER,
    created_at TEXT
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    db_path = Path(path) if path else DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    # Lightweight additive migrations for databases created by earlier builds.
    eng_cols = {r[1] for r in conn.execute("PRAGMA table_info(engagements)").fetchall()}
    if "jurisdiction" not in eng_cols:
        conn.execute("ALTER TABLE engagements ADD COLUMN jurisdiction TEXT")
    conn.execute(
        "UPDATE engagements SET jurisdiction=? WHERE jurisdiction IS NULL OR TRIM(jurisdiction)=''",
        (DEFAULT_JURISDICTION,),
    )
    cols = {r[1] for r in conn.execute("PRAGMA table_info(pbc_requests)").fetchall()}
    for col, ddl in (("schedule_columns_json", "TEXT"), ("schedule_rows_json", "TEXT"),
                     ("unit", "TEXT DEFAULT 'USD'"), ("follow_up_ref", "TEXT")):
        if col not in cols:
            conn.execute(f"ALTER TABLE pbc_requests ADD COLUMN {col} {ddl}")
    art_cols = {r[1] for r in conn.execute("PRAGMA table_info(artifacts)").fetchall()}
    if "refresh_pending" not in art_cols:
        conn.execute("ALTER TABLE artifacts ADD COLUMN refresh_pending INTEGER NOT NULL DEFAULT 0")
    if "refresh_error" not in art_cols:
        conn.execute("ALTER TABLE artifacts ADD COLUMN refresh_error TEXT")
    samp_cols = {r[1] for r in conn.execute("PRAGMA table_info(sampling_settings)").fetchall()}
    if "random_seed" not in samp_cols:
        conn.execute("ALTER TABLE sampling_settings ADD COLUMN random_seed INTEGER")
    conn.commit()


def append_audit_log(conn: sqlite3.Connection, engagement_id: int, actor: str, action: str,
                     details: str | dict[str, Any], ts: str | None = None, *, commit: bool = True) -> int:
    ts = ts or now_iso()
    if not isinstance(details, str):
        details = json.dumps(details, ensure_ascii=False, sort_keys=True)
    row = conn.execute(
        "SELECT hash FROM audit_log WHERE engagement_id=? ORDER BY id DESC LIMIT 1", (engagement_id,)
    ).fetchone()
    prev_hash = row["hash"] if row else "GENESIS"
    raw = f"{prev_hash}|{ts}|{actor}|{action}|{details}".encode("utf-8")
    h = hashlib.sha256(raw).hexdigest()
    cur = conn.execute(
        "INSERT INTO audit_log(engagement_id, ts, actor, action, details, prev_hash, hash) VALUES(?,?,?,?,?,?,?)",
        (engagement_id, ts, actor, action, details, prev_hash, h),
    )
    # Any audit-log append in this transaction marks the downloadable snapshot stale.
    conn.execute(
        "UPDATE artifacts SET refresh_pending=1, refresh_error=NULL WHERE engagement_id=? AND kind='audit_log'",
        (engagement_id,),
    )
    if commit:
        conn.commit()
    return cur.lastrowid


def verify_audit_log(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    rows = conn.execute("SELECT * FROM audit_log WHERE engagement_id=? ORDER BY id", (engagement_id,)).fetchall()
    prev = "GENESIS"
    for r in rows:
        raw = f"{prev}|{r['ts']}|{r['actor']}|{r['action']}|{r['details']}".encode("utf-8")
        expected = hashlib.sha256(raw).hexdigest()
        if r["prev_hash"] != prev or r["hash"] != expected:
            return {"valid": False, "entries": len(rows), "broken_at": r["id"]}
        prev = r["hash"]
    return {"valid": True, "entries": len(rows), "head": prev}


def load_dataset(conn: sqlite3.Connection, engagement_id: int, dataset: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT row_no, data_json FROM dataset_rows WHERE engagement_id=? AND dataset=? ORDER BY row_no",
        (engagement_id, dataset),
    ).fetchall()
    out = []
    for r in rows:
        d = json.loads(r["data_json"])
        d["_row"] = r["row_no"]
        out.append(d)
    return out
