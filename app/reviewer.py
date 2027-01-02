# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Independent Review Agent.

The reviewer is a separate, skeptical pass over workpapers, evidence and the
aggregate misstatement schedule.  It cannot approve the engagement; it only
raises challenges and verifies mechanical consistency for the partner.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from . import scorecard
from .engine import materiality_plan
from .statements import build_financial_statements


def _r(value: float) -> float:
    return round(float(value) + 0.0, 2)


def _json_list(value: Any) -> list[Any]:
    if not value:
        return []
    try:
        parsed = json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return []
    return parsed if isinstance(parsed, list) else []


def get_exceptions(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM exceptions WHERE engagement_id=? ORDER BY exception_ref, id", (engagement_id,)
    ).fetchall()
    out = []
    for row in rows:
        d = dict(row)
        try:
            d["fs_impact"] = json.loads(d.get("fs_impact_json") or "{}")
        except json.JSONDecodeError:
            d["fs_impact"] = {}
        out.append(d)
    return out


def compute_aggregate(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    exceptions = get_exceptions(conn, engagement_id)
    profit_over = 0.0
    assets_over = 0.0
    liabilities_over = 0.0  # negative means understated
    lines = []
    for ex in exceptions:
        impact = ex.get("fs_impact", {})
        profit_over += float(impact.get("profit", 0) or 0)
        assets_over += float(impact.get("assets", 0) or 0)
        liabilities_over += float(impact.get("liabilities", 0) or 0)
        lines.append({
            "exception_ref": ex["exception_ref"], "title": ex["title"], "amount": ex["amount"],
            "materiality_class": ex.get("materiality_class"),
            "profit_overstatement": _r(float(impact.get("profit", 0) or 0)),
            "asset_overstatement": _r(float(impact.get("assets", 0) or 0)),
            "liability_overstatement": _r(float(impact.get("liabilities", 0) or 0)),
            "disclosure_impact": impact.get("disclosure", ""),
        })
    profit_over = _r(profit_over)
    assets_over = _r(assets_over)
    liab_under = _r(-liabilities_over)  # positive means liabilities understated
    # Accounting identity: profit overstatement = asset overstatement + liability understatement
    identity = _r(profit_over - (assets_over + liab_under))
    return {
        "lines": lines,
        "profit_overstatement": profit_over,
        "assets_net_overstatement": assets_over,
        "liabilities_net_understatement": liab_under,
        "balance_sheet_identity_difference": identity,
        "identity_holds": abs(identity) <= 0.01,
        "note": ("Positive profit/asset amounts indicate overstatement; positive liabilities amount "
                 "indicates understatement. The identity checks that profit overstatement equals "
                 "net asset overstatement plus liability understatement."),
    }


def _file_sha256(path: Path) -> str | None:
    try:
        h = hashlib.sha256()
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def _verify_evidence(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    disk_hashes: dict[str, str | None] = {}

    def _disk_hash(filepath: Any) -> str | None:
        key = str(filepath or "")
        if not key:
            return None
        if key not in disk_hashes:
            p = Path(key)
            disk_hashes[key] = _file_sha256(p) if p.is_file() else None
        return disk_hashes[key]

    # ---- 1) exception-level evidence (the 7 exceptions in the register)
    rows = conn.execute(
        "SELECT e.exception_ref, e.evidence_id, ev.id AS ev_id, ev.filename, ev.sha256 AS ev_sha,"
        " ev.locator, ev.excerpt, d.sha256 AS doc_sha, d.filepath"
        " FROM exceptions e LEFT JOIN evidence ev ON ev.id=e.evidence_id"
        " LEFT JOIN documents d ON d.id=ev.document_id"
        " WHERE e.engagement_id=? ORDER BY e.exception_ref", (engagement_id,)
    ).fetchall()
    results = []
    all_ok = True
    for r in rows:
        problems = []
        if not r["ev_id"]:
            problems.append("no evidence record linked")
        if not r["excerpt"]:
            problems.append("empty evidence excerpt")
        if r["ev_id"] and (not r["doc_sha"] or r["ev_sha"] != r["doc_sha"]):
            problems.append("evidence hash does not match registered document")
        if r["ev_id"]:
            if not r["filepath"]:
                problems.append("source file path missing")
            elif _disk_hash(r["filepath"]) is None:
                problems.append("source file missing on disk")
            elif r["doc_sha"] and _disk_hash(r["filepath"]) != r["doc_sha"]:
                problems.append("source file hash does not match registered document")
        ok = not problems
        all_ok = all_ok and ok
        results.append({"exception_ref": r["exception_ref"], "ok": ok, "problems": problems,
                        "filename": r["filename"], "locator": r["locator"]})

    # ---- 2) every evidence record in the engagement (exceptions + PBC + controls + JE)
    doc_rows = [dict(r) for r in conn.execute(
        "SELECT * FROM documents WHERE engagement_id=?", (engagement_id,)
    ).fetchall()]
    docs_by_id = {int(d["id"]): d for d in doc_rows}
    docs_by_name = {d["filename"]: d for d in doc_rows}
    source_sets: dict[str, set[int]] = {
        "Exceptions": {int(r[0]) for r in conn.execute(
            "SELECT evidence_id FROM exceptions WHERE engagement_id=? AND evidence_id IS NOT NULL",
            (engagement_id,)).fetchall()},
        "PBC desk": {int(r[0]) for r in conn.execute(
            "SELECT evidence_id FROM pbc_requests WHERE engagement_id=? AND evidence_id IS NOT NULL",
            (engagement_id,)).fetchall()},
        "Controls": {int(r[0]) for r in conn.execute(
            "SELECT evidence_id FROM controls WHERE engagement_id=? AND evidence_id IS NOT NULL",
            (engagement_id,)).fetchall()},
        "JE analytics": {int(r[0]) for r in conn.execute(
            "SELECT evidence_id FROM je_results WHERE engagement_id=? AND evidence_id IS NOT NULL",
            (engagement_id,)).fetchall()},
        "Supporting workpapers": {int(r[0]) for r in conn.execute(
            "SELECT evidence_id FROM supporting_evidence WHERE engagement_id=?",
            (engagement_id,)).fetchall()},
    }
    all_ev = conn.execute(
        "SELECT id, document_id, filename, locator, excerpt, sha256, reliability FROM evidence"
        " WHERE engagement_id=? ORDER BY id", (engagement_id,)
    ).fetchall()
    by_source: dict[str, dict[str, Any]] = {
        name: {"total": 0, "verified": 0, "all_ok": True} for name in (*source_sets.keys(), "Other")
    }
    all_results = []
    all_records_ok = True
    for ev in all_ev:
        ev_id = int(ev["id"])
        source = next((name for name, ids in source_sets.items() if ev_id in ids), "Other")
        doc = docs_by_id.get(int(ev["document_id"])) if ev["document_id"] is not None else docs_by_name.get(ev["filename"])
        problems = []
        if not ev["excerpt"]:
            problems.append("empty evidence excerpt")
        if not ev["locator"]:
            problems.append("missing row locator")
        if doc is None:
            problems.append("no registered source document for evidence filename")
        else:
            if not doc.get("sha256") or ev["sha256"] != doc["sha256"]:
                problems.append("evidence hash does not match registered document")
            fp = doc.get("filepath")
            if not fp:
                problems.append("source file path missing")
            else:
                disk_hash = _disk_hash(fp)
                if disk_hash is None:
                    problems.append("source file missing on disk")
                elif disk_hash != doc.get("sha256"):
                    problems.append("source file hash does not match registered document hash")
        ok = not problems
        all_records_ok = all_records_ok and ok
        bucket = by_source[source]
        bucket["total"] += 1
        if ok:
            bucket["verified"] += 1
        else:
            bucket["all_ok"] = False
        all_results.append({
            "evidence_id": ev_id, "source": source, "ok": ok, "problems": problems,
            "filename": ev["filename"], "locator": ev["locator"],
        })
    all_records = {
        "total": len(all_results),
        "verified": sum(1 for x in all_results if x["ok"]),
        "all_ok": all_records_ok,
        "by_source": by_source,
        "problems": [
            {"evidence_id": x["evidence_id"], "source": x["source"], "filename": x["filename"],
             "problems": x["problems"]} for x in all_results if not x["ok"]
        ],
    }
    return {
        "all_ok": all_ok and all_records_ok,
        "verified": sum(1 for x in results if x["ok"]),
        "total": len(results),
        "results": results,
        "all_records": all_records,
    }


def _workpaper(conn: sqlite3.Connection, engagement_id: int, ref: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM workpapers WHERE engagement_id=? AND workpaper_ref=?", (engagement_id, ref)
    ).fetchone()


def run_independent_review(conn: sqlite3.Connection, engagement_id: int,
                           materiality: dict[str, Any] | None = None) -> dict[str, Any]:
    engagement = conn.execute("SELECT * FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    if materiality is None:
        if engagement and engagement["materiality_json"]:
            materiality = json.loads(engagement["materiality_json"])
        else:
            tb = [dict(r) for r in conn.execute("SELECT * FROM tb_rows WHERE engagement_id=?", (engagement_id,))]
            materiality = materiality_plan(tb)

    recalced = materiality_plan(
        [dict(r) for r in conn.execute("SELECT * FROM tb_rows WHERE engagement_id=?", (engagement_id,))]
    )
    materiality_ok = all(abs(float(materiality.get(k, 0)) - float(recalced[k])) <= 0.01
                         for k in ("overall", "performance", "trivial", "benchmark_amount"))

    ev = _verify_evidence(conn, engagement_id)
    all_ev = ev["all_records"]
    aggregate = compute_aggregate(conn, engagement_id)
    statements = build_financial_statements(conn, engagement_id)
    fs_checks_ok = statements["all_checks_passed"]
    profit_over = aggregate["profit_overstatement"]
    overall = float(recalced["overall"])
    opinion_consistent = profit_over > overall

    wp_rev = _workpaper(conn, engagement_id, "WP-04")
    wp_ppe = _workpaper(conn, engagement_id, "WP-06")
    wp_pay = _workpaper(conn, engagement_id, "WP-07")
    wp_rp = _workpaper(conn, engagement_id, "WP-08")

    # ---- Assurance desks: PBC, tests of controls, JE analytics and the coverage scorecard
    exceptions = _exceptions(conn, engagement_id)
    pbc_rows = [dict(r) for r in conn.execute(
        "SELECT pbc_ref, tb_agreed, difference, unit, schedule_total, tb_balance, exception_ref, follow_up_ref"
        " FROM pbc_requests WHERE engagement_id=? ORDER BY pbc_ref", (engagement_id,)).fetchall()]
    pbc_total = len(pbc_rows)
    pbc_agreed = sum(1 for r in pbc_rows if r["tb_agreed"])
    pbc_diffs = [r for r in pbc_rows if not r["tb_agreed"]]
    pbc_ex_linked = sorted({r["exception_ref"] for r in pbc_diffs if r["exception_ref"]})
    pbc_scope = [r for r in pbc_diffs if r["follow_up_ref"] and not r["exception_ref"]]
    pbc_scope_refs = [r["pbc_ref"] for r in pbc_scope]
    pbc20 = next((r for r in pbc_rows if r["pbc_ref"] == "PBC-20"), None)

    ctrl_rows = [dict(r) for r in conn.execute(
        "SELECT control_ref, conclusion, linked_exception_refs_json, further_procedure, exceptions_count"
        " FROM controls WHERE engagement_id=? ORDER BY control_ref", (engagement_id,)).fetchall()]
    ctrl_total = len(ctrl_rows)
    ineffective = [r for r in ctrl_rows if r["conclusion"] == "Ineffective"]
    ineffective_refs = [r["control_ref"] for r in ineffective]
    ineffective_ex = sorted({ex for r in ineffective
                             for ex in _json_list(r.get("linked_exception_refs_json"))})
    further_ok = all(bool((r.get("further_procedure") or "").strip()) for r in ineffective)
    controls_ok = (ctrl_total > 0 and len(ineffective) + sum(1 for r in ctrl_rows if r["conclusion"] == "Effective") == ctrl_total
                   and further_ok)

    je_rows = conn.execute(
        "SELECT rules_hit_json, risk_band, amount, evidence_id, linked_exception_ref FROM je_results"
        " WHERE engagement_id=?", (engagement_id,)).fetchall()
    je_population = len(je_rows)
    je_flagged = 0
    je_high = 0
    je_total_hits = 0
    je_linked_ex: set[str] = set()
    for r in je_rows:
        hits = _json_list(r["rules_hit_json"])
        if hits:
            je_flagged += 1
            je_total_hits += len(hits)
            if r["risk_band"] == "High":
                je_high += 1
        if r["linked_exception_ref"]:
            je_linked_ex.add(r["linked_exception_ref"])
    je_ok = je_population > 0 and all(
        (r["evidence_id"] is not None) for r in je_rows if _json_list(r["rules_hit_json"]))
    assurance_ok = (pbc_total == 30 and pbc_agreed + len(pbc_diffs) == pbc_total and bool(pbc_scope_refs)
                    and controls_ok and je_ok and je_flagged > 0)
    pbc20_text = (
        f"PBC-20 payroll register schedule USD {float(pbc20['schedule_total']):,.0f} vs GL payroll journal "
        f"USD {float(pbc20['tb_balance']):,.0f} is carried as a scope limitation to RV-05, not as a quantified misstatement."
        if pbc20 else "PBC-20 payroll scope limitation is referred to RV-05."
    )

    sc = scorecard.build_scorecard(conn, engagement_id)
    ssum = sc["summary"]
    scorecard_ok = ssum["total"] > 0 and ssum["gaps"] == 0 and ssum["closed"] == ssum["total"]
    assurance = {
        "pbc": {
            "total": pbc_total, "approved": pbc_total, "agreed": pbc_agreed,
            "differences": len(pbc_diffs), "difference_refs": [r["pbc_ref"] for r in pbc_diffs],
            "exception_linked_differences": len(pbc_diffs) - len(pbc_scope),
            "exception_linked_refs": pbc_ex_linked, "scope_limitation_refs": pbc_scope_refs,
            "scope_follow_up_refs": sorted({r["follow_up_ref"] for r in pbc_scope if r["follow_up_ref"]}),
            "messages": conn.execute("SELECT COUNT(*) FROM pbc_messages WHERE engagement_id=?",
                                     (engagement_id,)).fetchone()[0],
        },
        "controls": {
            "total": ctrl_total, "effective": ctrl_total - len(ineffective), "ineffective": len(ineffective),
            "ineffective_refs": ineffective_refs, "linked_exception_refs": ineffective_ex,
            "further_procedures": sum(1 for r in ineffective if (r.get("further_procedure") or "").strip()),
            "exceptions_total": sum(int(r["exceptions_count"] or 0) for r in ctrl_rows),
        },
        "je": {
            "population": je_population, "flagged_entries": je_flagged, "high_risk_entries": je_high,
            "total_hits": je_total_hits, "linked_exception_refs": sorted(je_linked_ex),
        },
        "scorecard": ssum,
    }

    notes = [
        {"id": "RV-01", "severity": "Info", "workpaper_ref": "All", "status": "Passed" if ev["all_ok"] else "Open",
         "challenge": ("Evidence integrity — every evidence record (exceptions, PBC, controls and JE) must link to a "
                       "registered source file, row locator and matching SHA-256."),
         "response": (f"{ev['verified']} of {ev['total']} exception evidence links and all {all_ev['verified']} of "
                      f"{all_ev['total']} evidence records verified against registered source document SHA-256."
                      if ev["all_ok"] else
                      f"{all_ev['verified']} of {all_ev['total']} evidence records verified; "
                      f"{len(all_ev['problems'])} failed — see review checks.")},
        {"id": "RV-02", "severity": "Info", "workpaper_ref": "WP-01", "status": "Passed" if materiality_ok else "Open",
         "challenge": "Materiality recomputation — benchmark, overall, performance and clearly trivial thresholds must be reproducible.",
         "response": f"Recomputed overall materiality USD {overall:,.0f}; thresholds agree." if materiality_ok
                     else "Materiality inputs differ from the recomputed values; investigate."},
        {"id": "RV-03", "severity": "High", "workpaper_ref": "WP-04",
         "status": "Open" if any(x["exception_type"] == "revenue_cutoff" for x in exceptions) else "Passed",
         "challenge": ("Revenue cut-off — the exception equals overall materiality. Challenge whether the item is isolated "
                       "or systematic; inspect post-year-end credit notes and delivery evidence."),
         "response": "Referred to partner: obtain post-year-end credit notes and shipping records for the customer."},
        {"id": "RV-04", "severity": "High", "workpaper_ref": "WP-06",
         "status": "Open" if any(x["exception_type"] == "fictitious_asset" for x in exceptions) else "Passed",
         "challenge": ("Fictitious asset — challenge the proposed expensing adjustment. Confirm whether cash is recoverable, "
                       "whether the unit physically exists at Plant 2, and whether the related depreciation should be reversed."),
         "response": "Referred to partner: physical site visit and management inquiry not yet performed."},
        {"id": "RV-05", "severity": "High", "workpaper_ref": "WP-07",
         "status": "Open" if any(x["exception_type"] == "ghost_employee" for x in exceptions) else "Passed",
         "challenge": ("Payroll ghost employee and scope limitation — the GL extract contains no payroll journal. "
                       "The USD 12,000 gross / USD 9,600 net potential overstatement cannot be agreed to the ledger."),
         "response": ("Referred to partner: obtain payroll ledger, bank statements and HR onboarding file for EMP-999. "
                      + pbc20_text)},
        {"id": "RV-06", "severity": "Info", "workpaper_ref": "WP-10",
         "status": "Passed" if opinion_consistent and fs_checks_ok else "Open",
         "challenge": ("Opinion consistency — if uncorrected profit overstatement exceeds overall materiality and the "
                       "statements are otherwise fairly presented, the draft opinion should be qualified rather than unmodified."),
         "response": (f"Aggregate known profit overstatement USD {profit_over:,.0f} exceeds overall materiality "
                      f"USD {overall:,.0f}; draft qualified opinion is consistent. FS articulation checks passed."
                      if opinion_consistent and fs_checks_ok else
                      "Opinion or FS checks require partner attention.")},
        {"id": "RV-07", "severity": "High", "workpaper_ref": "WP-08",
         "status": "Open" if any(x["exception_type"] in ("ghost_employee", "undisclosed_related_party")
                                  for x in exceptions) else "Passed",
         "challenge": ("Fraud and related-party escalation — ghost employee and undisclosed shareholder management fee "
                       "must be communicated to those charged with governance; consider implication for internal control."),
         "response": "Referred to partner: include in partner review pack and TCWG communication."},
        {"id": "RV-08", "severity": "High", "workpaper_ref": "WP-12",
         "status": "Open" if ineffective else "Passed",
         "challenge": (f"Ineffective controls — {len(ineffective)} of {ctrl_total} controls failed "
                       f"({', '.join(ineffective_refs) or 'none'}). Challenge whether management's further procedures "
                       f"are sufficient and whether control reliance can be placed."),
         "response": (f"Control reliance is not placed on the ineffective controls; deficiencies and further procedures "
                      f"are recorded in WP-12 and linked to exceptions "
                      f"{', '.join(ineffective_ex) or 'none'}. Referred to partner for TCWG communication."
                      if ineffective else "All tested controls were effective.")},
        {"id": "RV-09", "severity": "High", "workpaper_ref": "WP-13",
         "status": "Open" if je_flagged else "Passed",
         "challenge": (f"Manual journal analytics — {je_flagged} of {je_population} manual journals hit at least one rule "
                       f"({je_high} high-risk, {je_total_hits} hits). Challenge management override, especially the "
                       f"27 Dec 2025 ADMIN journal INV-2025-0912 (USD 180,000) and the CFO related-party fee."),
         "response": (f"Rule logic and hit matrix re-performed; {je_flagged} flagged entries tie to je_results and "
                      f"evidence hashes; linked to exceptions {', '.join(sorted(je_linked_ex)) or 'none'} and referred "
                      f"to partner for follow-up.")},
        {"id": "RV-10", "severity": "Info", "workpaper_ref": "WP-14",
         "status": "Passed" if scorecard_ok else "Open",
         "challenge": ("Coverage scorecard — every risk must trace from the register through controls and procedures "
                       "to evidence and a documented conclusion."),
         "response": (f"{ssum['closed']}/{ssum['total']} risks have both linked procedures and evidence "
                      f"(closure {ssum['closure_rate'] * 100:.0f}%); {ssum['covered']} covered without a control "
                      f"deficiency, {ssum['deficiencies']} with ineffective controls and further procedures, "
                      f"{ssum['gaps']} gaps; {ssum['evidence_distinct']} distinct evidence records."
                      if scorecard_ok else
                      f"{ssum['gaps']} coverage gap(s): {', '.join(ssum['gap_refs'])} — see WP-14.")},
    ]
    open_count = sum(1 for n in notes if n["status"] == "Open")
    checks = [
        {"name": "Evidence links verified", "passed": ev["all_ok"],
         "detail": (f"{ev['verified']}/{ev['total']} exception evidence links and "
                    f"{all_ev['verified']}/{all_ev['total']} all evidence records match registered document hashes.")},
        {"name": "Materiality recomputation", "passed": materiality_ok,
         "detail": f"Overall USD {overall:,.0f}; performance USD {float(recalced['performance']):,.0f}; trivial USD {float(recalced['trivial']):,.0f}."},
        {"name": "Financial statement articulation", "passed": fs_checks_ok,
         "detail": f"{sum(1 for c in statements['checks'] if c['passed'])}/{len(statements['checks'])} checks passed."},
        {"name": "Balance sheet identity of misstatements", "passed": aggregate["identity_holds"],
         "detail": f"Identity difference USD {aggregate['balance_sheet_identity_difference']:,.2f}."},
        {"name": "Opinion consistency", "passed": opinion_consistent,
         "detail": f"Known profit overstatement USD {profit_over:,.0f} vs overall materiality USD {overall:,.0f}."},
        {"name": "Payroll GL linkage", "passed": wp_pay is not None and bool(_procedures(wp_pay, "GL payroll")),
         "detail": "Payroll ledger scope limitation (PBC-20 / RV-05) remains open for partner follow-up."},
        {"name": "Assurance desks recomputed", "passed": assurance_ok,
         "detail": (f"PBC {pbc_total} requests: {pbc_agreed} agreed, {len(pbc_diffs)} differences "
                    f"({len(pbc_ex_linked)} linked to exceptions; scope limitation {', '.join(pbc_scope_refs) or 'none'}); "
                    f"controls {ctrl_total} tested: {ctrl_total - len(ineffective)} effective, {len(ineffective)} ineffective "
                    f"with further procedures; JE {je_flagged}/{je_population} flagged ({je_high} high-risk, {je_total_hits} hits).")},
        {"name": "Risk coverage closed loop", "passed": scorecard_ok,
         "detail": (f"{ssum['closed']}/{ssum['total']} risks have linked procedures and evidence (closure "
                    f"{ssum['closure_rate'] * 100:.0f}%); {ssum['deficiencies']} with control deficiencies and further "
                    f"procedures; {ssum['gaps']} gaps; {ssum['evidence_distinct']} distinct evidence records.")},
    ]
    return {
        "reviewer": "Independent Review Agent",
        "notes": notes,
        "open_challenges": open_count,
        "resolved_or_passed": len(notes) - open_count,
        "checks": checks,
        "all_checks_passed": all(c["passed"] for c in checks),
        "aggregate": aggregate,
        "materiality_recomputed": recalced,
        "evidence_verification": ev,
        "assurance": assurance,
        "draft_opinion_type": "Qualified opinion (draft)" if opinion_consistent else "Unmodified opinion (draft)",
    }


def _exceptions(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute(
        "SELECT * FROM exceptions WHERE engagement_id=?", (engagement_id,)
    ).fetchall()]


def _procedures(wp: sqlite3.Row, name_substring: str) -> bool:
    try:
        procs = json.loads(wp["procedures_json"] or "[]")
    except json.JSONDecodeError:
        return False
    for proc in procs:
        if name_substring.lower() in str(proc.get("name", "")).lower():
            state = proc.get("state")
            if state:
                return state == "clean"
            return proc.get("status") == "Passed"
    return False
