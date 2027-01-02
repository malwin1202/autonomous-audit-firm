# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Manual journal entry (JE) analytics.

The whole manual journal population is derived deterministically from the GL
extract (source = "Manual journal") and every entry is evaluated against ten
rule-based risk indicators.  No rule alters a number; hit entries are linked
to a row-level evidence record (file, row, excerpt, SHA-256) so the partner
can drill from a hit matrix cell to the underlying journal line.
"""
from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from datetime import date, datetime
from typing import Any

from . import db

FINANCE_USERS = {"CFO", "FIN_CONTROLLER", "J. Chen", "M. Patel", "R. Alvarez", "T. Okafor", "L. Nguyen"}
ADMIN_USERS = {"ADMIN", "SYS_ADMIN", "SUPERUSER"}
ROUND_LARGE_THRESHOLD = 50_000
LARGE_THRESHOLD = 100_000
NIGHT_START = "20:00:00"
NIGHT_END = "06:00:00"
LATE_POSTING_DAYS = 3
RARE_COMBO_MAX = 2

RULES: list[dict[str, Any]] = [
    {"code": "R01", "name": "Weekend posting",
     "description": "Journal date or posting date falls on a Saturday or Sunday."},
    {"code": "R02", "name": "After-hours posting",
     "description": "Posted at or after 20:00, or before 06:00."},
    {"code": "R03", "name": "Round large amount",
     "description": "Amount is at least 50,000 and an exact multiple of 10,000."},
    {"code": "R04", "name": "Duplicate journal",
     "description": "Two or more manual journals share the same amount, account pair and description."},
    {"code": "R05", "name": "Unusual user",
     "description": "Posted by a non-finance business user rather than the finance team."},
    {"code": "R06", "name": "Backdated posting",
     "description": "Posted to the ledger 3 or more days after the journal date."},
    {"code": "R07", "name": "Suspense clearing",
     "description": "Description or reference mentions suspense."},
    {"code": "R08", "name": "Large amount",
     "description": "Amount is 100,000 or more."},
    {"code": "R09", "name": "Rare account combination",
     "description": "The debit/credit account pair occurs 2 or fewer times in the manual journal population."},
    {"code": "R10", "name": "Admin privilege",
     "description": "Posted by an administrator account (ADMIN, SYS_ADMIN or SUPERUSER)."},
]
RULE_BY_CODE = {r["code"]: r for r in RULES}


def _r(value: float) -> float:
    return round(float(value) + 0.0, 2)


def _combo(dr: str, cr: str) -> tuple[str, str]:
    return tuple(sorted((dr, cr)))  # type: ignore[return-value]


def _manual_entries(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT row_no, entry_no, date, account_code, account_name, description, reference, debit, credit,"
        " posted_by, posted_at, source FROM gl_entries WHERE engagement_id=? AND source='Manual journal'"
        " ORDER BY row_no", (engagement_id,),
    ).fetchall()
    grouped: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        grouped.setdefault(row["entry_no"], []).append(row)
    entries: list[dict[str, Any]] = []
    for entry_no, lines in grouped.items():
        debits = [ln for ln in lines if float(ln["debit"] or 0) > 0]
        credits = [ln for ln in lines if float(ln["credit"] or 0) > 0]
        first = lines[0]
        amount = _r(sum(float(ln["debit"] or 0) for ln in lines))
        debit_account = debits[0]["account_code"] if debits else ""
        credit_account = credits[0]["account_code"] if credits else ""
        entries.append({
            "entry_no": entry_no, "journal_date": first["date"], "posted_at": first["posted_at"],
            "posted_by": first["posted_by"], "reference": first["reference"],
            "description": first["description"], "debit_account": debit_account,
            "credit_account": credit_account, "amount": amount,
            "debit_name": debits[0]["account_name"] if debits else "",
            "credit_name": credits[0]["account_name"] if credits else "",
            "evidence_line": debits[0] if debits else first,
            "line_count": len(lines),
        })
    entries.sort(key=lambda e: (e["journal_date"], e["entry_no"]))
    return entries


def _evaluate(entries: list[dict[str, Any]]) -> None:
    combo_counts = Counter(_combo(e["debit_account"], e["credit_account"]) for e in entries)
    dup_counts = Counter(
        (_r(e["amount"]), _combo(e["debit_account"], e["credit_account"]), e["description"].strip().lower())
        for e in entries
    )
    night_start = datetime.strptime(NIGHT_START, "%H:%M:%S").time()
    night_end = datetime.strptime(NIGHT_END, "%H:%M:%S").time()
    for e in entries:
        hits: list[str] = []
        journal_day = date.fromisoformat(str(e["journal_date"]))
        posted_dt = datetime.fromisoformat(str(e["posted_at"]))
        posted_day = posted_dt.date()
        amount = float(e["amount"])
        user = str(e["posted_by"] or "")
        description = str(e["description"] or "")
        reference = str(e["reference"] or "")
        if journal_day.weekday() >= 5 or posted_day.weekday() >= 5:
            hits.append("R01")
        if posted_dt.time() >= night_start or posted_dt.time() < night_end:
            hits.append("R02")
        if amount >= ROUND_LARGE_THRESHOLD and amount % 10_000 == 0:
            hits.append("R03")
        dup_key = (_r(amount), _combo(e["debit_account"], e["credit_account"]), description.strip().lower())
        if dup_counts[dup_key] >= 2:
            hits.append("R04")
        if user not in FINANCE_USERS and user not in ADMIN_USERS:
            hits.append("R05")
        if (posted_day - journal_day).days >= LATE_POSTING_DAYS:
            hits.append("R06")
        if "suspense" in description.lower() or "suspense" in reference.lower():
            hits.append("R07")
        if amount >= LARGE_THRESHOLD:
            hits.append("R08")
        if combo_counts[_combo(e["debit_account"], e["credit_account"])] <= RARE_COMBO_MAX:
            hits.append("R09")
        if user in ADMIN_USERS:
            hits.append("R10")
        e["rules_hit"] = hits
        e["hit_count"] = len(hits)
        if not hits:
            e["risk_band"] = "Low"
        elif len(hits) >= 3 or any(code in ("R05", "R07", "R10") for code in hits):
            e["risk_band"] = "High"
        else:
            e["risk_band"] = "Medium"


def _clear_previous(conn: sqlite3.Connection, engagement_id: int) -> None:
    ids = [int(r["evidence_id"]) for r in conn.execute(
        "SELECT evidence_id FROM je_results WHERE engagement_id=? AND evidence_id IS NOT NULL", (engagement_id,)
    ).fetchall()]
    if ids:
        marks = ",".join("?" for _ in ids)
        conn.execute(f"DELETE FROM evidence WHERE id IN ({marks})", ids)
    conn.execute("DELETE FROM je_results WHERE engagement_id=?", (engagement_id,))


def run_je_analysis(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    _clear_previous(conn, engagement_id)
    entries = _manual_entries(conn, engagement_id)
    _evaluate(entries)

    doc = conn.execute(
        "SELECT sha256 FROM documents WHERE engagement_id=? AND filename='gl_entries.csv'", (engagement_id,)
    ).fetchone()
    doc_sha = doc["sha256"] if doc else ""
    exception_refs = {
        r["exception_type"]: r["exception_ref"]
        for r in conn.execute("SELECT exception_type, exception_ref FROM exceptions WHERE engagement_id=?",
                              (engagement_id,)).fetchall()
    }
    rule_counts: Counter[str] = Counter()
    ts = db.now_iso()
    for e in entries:
        for code in e["rules_hit"]:
            rule_counts[code] += 1
        linked = ""
        if e["reference"] == "INV-2025-0912":
            linked = exception_refs.get("revenue_cutoff", "")
        elif e["reference"] == "OPEX-RP-001":
            linked = exception_refs.get("undisclosed_related_party", "")
        evidence_id: int | None = None
        if e["hit_count"] > 0:
            line = e["evidence_line"]
            row_no = int(line["row_no"])
            locator = f"gl_entries.csv · row {row_no} · {e['entry_no']}"
            excerpt = (
                f"entry_no={e['entry_no']} | date={e['journal_date']} | posted_at={e['posted_at']} | "
                f"posted_by={e['posted_by']} | reference={e['reference']} | debit={e['debit_account']} "
                f"{e['amount']:,.0f} | credit={e['credit_account']} {e['amount']:,.0f}"
            )
            cur = conn.execute(
                "INSERT INTO evidence(engagement_id, document_id, filename, locator, excerpt, reliability,"
                " sha256, created_at) VALUES(?,?,?,?,?,?,?,?)",
                (engagement_id, None, "gl_entries.csv", locator, excerpt,
                 "Rule-based JE analytics on GL extract (synthetic dataset)", doc_sha, ts),
            )
            evidence_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO je_results(engagement_id, entry_no, manual_ref, journal_date, posted_at, posted_by,"
            " reference, description, debit_account, credit_account, amount, rules_hit_json, hit_count,"
            " risk_band, linked_exception_ref, evidence_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (engagement_id, e["entry_no"], "", e["journal_date"], e["posted_at"], e["posted_by"],
             e["reference"], e["description"], e["debit_account"], e["credit_account"], e["amount"],
             json.dumps(e["rules_hit"]), e["hit_count"], e["risk_band"], linked, evidence_id),
        )
    # manual_id (MJ-2025-nnn) from the manual journal listing, matched on entry_no.
    for row in conn.execute(
        "SELECT data_json FROM dataset_rows WHERE engagement_id=? AND dataset='manual_journals'",
        (engagement_id,),
    ).fetchall():
        try:
            data = json.loads(row["data_json"])
        except (json.JSONDecodeError, TypeError):
            continue
        conn.execute(
            "UPDATE je_results SET manual_ref=? WHERE engagement_id=? AND entry_no=?",
            (str(data.get("manual_id", "")), engagement_id, str(data.get("entry_no", ""))),
        )
    conn.commit()
    flagged = [e for e in entries if e["hit_count"] > 0]
    total_value = _r(sum(float(e["amount"]) for e in entries))
    flagged_value = _r(sum(float(e["amount"]) for e in flagged))
    high = sum(1 for e in flagged if e["risk_band"] == "High")
    medium = sum(1 for e in flagged if e["risk_band"] == "Medium")
    summary = {
        "population": len(entries), "total_value": total_value, "flagged_entries": len(flagged),
        "flagged_value": flagged_value, "total_hits": sum(rule_counts.values()),
        "high_risk_entries": high, "medium_risk_entries": medium,
        "rule_counts": {r["code"]: int(rule_counts.get(r["code"], 0)) for r in RULES},
        "top_entry": (max(flagged, key=lambda e: (e["hit_count"], e["amount"]))["entry_no"] if flagged else None),
    }
    db.append_audit_log(conn, engagement_id, "Journal Entry Testing Agent", "je.completed", {
        "population": len(entries), "flagged_entries": len(flagged), "total_hits": summary["total_hits"],
        "high_risk_entries": high, "rules": len(RULES),
        "note": "Rule-based analytics over the complete manual journal population; hits link to evidence hashes.",
    })
    return summary
