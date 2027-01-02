# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Read models used by the web API, CLI and MCP server."""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import checklists, db, fsli, ifrs, isa, programme, reporting, reviewer, sampling_tools, scorecard, supporting_workpapers
from .statements import build_financial_statements


def _json(value: Any, default: Any) -> Any:
    if value is None or value == "":
        return default
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return default


def _artifact_url(aid: int) -> str:
    return f"/api/artifacts/{aid}/download"


def list_engagements(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, client_name, framework, audit_standard, year_end, currency, status, current_stage,"
        " progress, created_at, updated_at FROM engagements ORDER BY id DESC"
    ).fetchall()
    return [dict(r) for r in rows]


def get_engagement(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["summary"] = _json(d.pop("summary_json", None), {})
    d["materiality"] = _json(d.pop("materiality_json", None), None)
    return d


def get_stages(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT stage_key, stage_no, label, status, started_at, finished_at, summary, exceptions_found"
        " FROM stage_runs WHERE engagement_id=? ORDER BY stage_no", (engagement_id,)
    ).fetchall()
    return [dict(r) for r in rows]


def get_documents(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, filename, doc_type, size, sha256, registered_at FROM documents WHERE engagement_id=?"
        " ORDER BY filename", (engagement_id,)
    ).fetchall()
    return [dict(r) for r in rows]


def get_workpapers(conn: sqlite3.Connection, engagement_id: int, include_procedures: bool = True) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM workpapers WHERE engagement_id=? ORDER BY workpaper_ref", (engagement_id,)
    ).fetchall()
    out = []
    for row in rows:
        wp = dict(row)
        if include_procedures:
            wp["procedures"] = _json(wp.pop("procedures_json", None), [])
        else:
            wp.pop("procedures_json", None)
            wp["procedure_count"] = len(_json(row["procedures_json"], []))
        refs = conn.execute(
            "SELECT exception_ref FROM exceptions WHERE engagement_id=? AND workpaper_ref=? ORDER BY exception_ref",
            (engagement_id, wp["workpaper_ref"]),
        ).fetchall()
        wp["exception_refs"] = [r["exception_ref"] for r in refs]
        out.append(wp)
    isa.attach_workpaper_metadata(conn, engagement_id, out)
    for wp in out:
        # Each FSLI workpaper carries a lead schedule, analytical review essay and disclosure review.
        wp["fsli"] = fsli.for_workpaper(wp.get("workpaper_ref", ""))
        if wp["fsli"]:
            extra = set()
            for row in wp["fsli"].get("lead", []):
                for adj in row.get("adjustments", []):
                    ex_ref = fsli.LABEL_TO_EX.get(adj.get("ref", ""))
                    if ex_ref:
                        extra.add(ex_ref)
            wp["exception_refs"] = sorted(set(wp.get("exception_refs") or []) | extra)
    return out


def get_workpaper(conn: sqlite3.Connection, engagement_id: int, wp_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id FROM workpapers WHERE engagement_id=? AND id=?", (engagement_id, wp_id)
    ).fetchone()
    if not row:
        return None
    for wp in get_workpapers(conn, engagement_id, True):
        if wp["id"] == row["id"]:
            return wp
    return None


def get_exceptions(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    exceptions = reviewer.get_exceptions(conn, engagement_id)
    out = []
    for ex in exceptions:
        ev = conn.execute(
            "SELECT id, filename, locator, excerpt, reliability, sha256, created_at FROM evidence WHERE id=?",
            (ex["evidence_id"],),
        ).fetchone()
        ex["evidence"] = dict(ev) if ev else None
        out.append(ex)
    return out


def get_evidence(conn: sqlite3.Connection, engagement_id: int, evidence_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT ev.*, d.filename AS document_filename, d.doc_type, d.filepath, d.size AS document_size"
        " FROM evidence ev LEFT JOIN documents d ON d.id=ev.document_id"
        " WHERE ev.id=? AND ev.engagement_id=?", (evidence_id, engagement_id)
    ).fetchone()
    if not row:
        return None
    d = dict(row)
    ex = conn.execute(
        "SELECT exception_ref, title, workpaper_ref, cycle, assertion, amount, proposed_adjustment, materiality_class"
        " FROM exceptions WHERE evidence_id=?", (evidence_id,)
    ).fetchone()
    d["exception"] = dict(ex) if ex else None
    return d


def get_risks(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM risks WHERE engagement_id=? ORDER BY risk_ref", (engagement_id,)
    ).fetchall()
    control_rows = conn.execute(
        "SELECT control_ref, risk_refs_json, name, conclusion, exceptions_count, linked_exception_refs_json,"
        " further_procedure, deficiency, workpaper_ref FROM controls WHERE engagement_id=? ORDER BY control_ref",
        (engagement_id,),
    ).fetchall()
    controls_by_risk: dict[str, list[dict[str, Any]]] = {}
    for c in control_rows:
        for risk_ref in _json(c["risk_refs_json"], []):
            controls_by_risk.setdefault(str(risk_ref), []).append({
                "control_ref": c["control_ref"], "name": c["name"], "conclusion": c["conclusion"],
                "exceptions_count": int(c["exceptions_count"] or 0),
                "linked_exception_refs": _json(c["linked_exception_refs_json"], []),
                "further_procedure": c["further_procedure"] or "",
                "deficiency": c["deficiency"] or "", "workpaper_ref": c["workpaper_ref"],
            })
    out = []
    for row in rows:
        d = dict(row)
        d["linked_procedures"] = _json(d.pop("linked_procedures_json", None), [])
        d["significant"] = bool(d["significant"])
        d["fraud_risk"] = bool(d["fraud_risk"])
        linked = controls_by_risk.get(d["risk_ref"], [])
        d["controls"] = linked
        d["ineffective_controls"] = [c["control_ref"] for c in linked if c["conclusion"] == "Ineffective"]
        d["further_procedures"] = [c["further_procedure"] for c in linked
                                   if c["conclusion"] == "Ineffective" and c["further_procedure"]]
        out.append(d)
    return out


def _pbc_summary(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    row = conn.execute(
        "SELECT COUNT(*) AS total, SUM(CASE WHEN status='Approved' THEN 1 ELSE 0 END) AS approved,"
        " SUM(CASE WHEN tb_agreed=1 THEN 1 ELSE 0 END) AS agreed,"
        " SUM(CASE WHEN tb_agreed=0 THEN 1 ELSE 0 END) AS differences,"
        " SUM(CASE WHEN tb_agreed=0 AND exception_ref IS NOT NULL AND exception_ref<>'' THEN 1 ELSE 0 END)"
        "   AS exception_linked,"
        " SUM(CASE WHEN tb_agreed=0 AND (exception_ref IS NULL OR exception_ref='')"
        "     AND follow_up_ref IS NOT NULL AND follow_up_ref<>'' THEN 1 ELSE 0 END) AS scope_limitations"
        " FROM pbc_requests WHERE engagement_id=?", (engagement_id,)
    ).fetchone()
    messages = conn.execute("SELECT COUNT(*) FROM pbc_messages WHERE engagement_id=?", (engagement_id,)).fetchone()[0]
    diff_rows = conn.execute(
        "SELECT pbc_ref, exception_ref, follow_up_ref FROM pbc_requests"
        " WHERE engagement_id=? AND tb_agreed=0 ORDER BY pbc_ref", (engagement_id,)
    ).fetchall()
    diff_refs = [r["pbc_ref"] for r in diff_rows]
    linked_exceptions = sorted({r["exception_ref"] for r in conn.execute(
        "SELECT DISTINCT exception_ref FROM pbc_requests WHERE engagement_id=?"
        " AND exception_ref IS NOT NULL AND exception_ref<>''", (engagement_id,)
    ).fetchall()})
    scope_refs = [r["pbc_ref"] for r in diff_rows if r["follow_up_ref"] and not r["exception_ref"]]
    return {
        "total": int(row["total"] or 0), "approved": int(row["approved"] or 0),
        "agreed": int(row["agreed"] or 0), "differences": int(row["differences"] or 0),
        "difference_refs": diff_refs,
        "exception_linked_differences": int(row["exception_linked"] or 0),
        "scope_limitations": int(row["scope_limitations"] or 0),
        "scope_limitation_refs": scope_refs,
        "linked_exceptions": linked_exceptions,
        "messages": int(messages),
    }


def get_pbc(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT * FROM pbc_requests WHERE engagement_id=? ORDER BY pbc_ref", (engagement_id,)
    ).fetchall()
    messages: dict[str, list[dict[str, Any]]] = {}
    for m in conn.execute(
        "SELECT pbc_ref, seq, ts, from_agent, to_agent, message_type, body FROM pbc_messages"
        " WHERE engagement_id=? ORDER BY pbc_ref, seq", (engagement_id,)
    ).fetchall():
        messages.setdefault(m["pbc_ref"], []).append(dict(m))
    exceptions = {
        r["exception_ref"]: {"exception_ref": r["exception_ref"], "title": r["title"], "amount": r["amount"],
                             "materiality_class": r["materiality_class"], "status": r["status"]}
        for r in conn.execute(
            "SELECT exception_ref, title, amount, materiality_class, status FROM exceptions WHERE engagement_id=?",
            (engagement_id,),
        ).fetchall()
    }
    requests_out = []
    for r in rows:
        d = dict(r)
        d["risk_refs"] = _json(d.pop("risk_refs_json", None), [])
        d["schedule_columns"] = _json(d.pop("schedule_columns_json", None), [])
        d["schedule_rows"] = _json(d.pop("schedule_rows_json", None), [])
        d["tb_agreed"] = bool(d.get("tb_agreed"))
        d["messages"] = messages.get(d["pbc_ref"], [])
        d["exception"] = exceptions.get(d.get("exception_ref") or "")
        requests_out.append(d)
    return {"engagement_id": engagement_id, "summary": _pbc_summary(conn, engagement_id), "requests": requests_out}


def _controls_summary(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    rows = [dict(r) for r in conn.execute(
        "SELECT control_ref, cycle, control_type, conclusion, exceptions_count, linked_exception_refs_json,"
        " further_procedure FROM controls WHERE engagement_id=? ORDER BY control_ref", (engagement_id,)
    ).fetchall()]
    ineffective = [r for r in rows if r["conclusion"] == "Ineffective"]
    return {
        "total": len(rows), "effective": len(rows) - len(ineffective), "ineffective": len(ineffective),
        "ineffective_refs": [r["control_ref"] for r in ineffective],
        "exceptions_total": sum(int(r["exceptions_count"] or 0) for r in rows),
        "cycles": sorted({r["cycle"] for r in rows if r["cycle"]}),
        "further_procedures": sum(1 for r in ineffective if r["further_procedure"]),
        "by_type": {t: sum(1 for r in rows if r["control_type"] == t) for t in ("Manual", "Automated", "IT-dependent")},
    }


def get_controls(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT * FROM controls WHERE engagement_id=? ORDER BY control_ref", (engagement_id,)
    ).fetchall()
    exceptions = {
        r["exception_ref"]: {"exception_ref": r["exception_ref"], "title": r["title"], "amount": r["amount"],
                             "materiality_class": r["materiality_class"], "severity": r["severity"]}
        for r in conn.execute(
            "SELECT exception_ref, title, amount, materiality_class, severity FROM exceptions WHERE engagement_id=?",
            (engagement_id,),
        ).fetchall()
    }
    controls_out = []
    for r in rows:
        d = dict(r)
        d["risk_refs"] = _json(d.pop("risk_refs_json", None), [])
        d["linked_exception_refs"] = _json(d.pop("linked_exception_refs_json", None), [])
        d["linked_exceptions"] = [exceptions[x] for x in d["linked_exception_refs"] if x in exceptions]
        controls_out.append(d)
    return {"engagement_id": engagement_id, "summary": _controls_summary(conn, engagement_id),
            "controls": controls_out}


def _je_summary(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT amount, rules_hit_json, risk_band FROM je_results WHERE engagement_id=?", (engagement_id,)
    ).fetchall()
    from .jetest import RULES

    rule_counts = {r["code"]: 0 for r in RULES}
    flagged = 0
    flagged_value = 0.0
    total_value = 0.0
    high = 0
    medium = 0
    for r in rows:
        total_value += float(r["amount"] or 0)
        try:
            hits = json.loads(r["rules_hit_json"] or "[]")
        except (json.JSONDecodeError, TypeError):
            hits = []
        for code in hits:
            rule_counts[code] = rule_counts.get(code, 0) + 1
        if hits:
            flagged += 1
            flagged_value += float(r["amount"] or 0)
            if r["risk_band"] == "High":
                high += 1
            elif r["risk_band"] == "Medium":
                medium += 1
    return {
        "population": len(rows), "total_value": round(total_value, 2), "flagged_entries": flagged,
        "flagged_value": round(flagged_value, 2), "total_hits": sum(rule_counts.values()),
        "high_risk_entries": high, "medium_risk_entries": medium, "rule_counts": rule_counts,
        "rules": len(RULES),
    }


def get_scorecard(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    return scorecard.build_scorecard(conn, engagement_id)


def get_je_analysis(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    from .jetest import RULES

    rows = conn.execute(
        "SELECT j.*, ev.filename AS ev_filename, ev.locator AS ev_locator, ev.excerpt AS ev_excerpt,"
        " ev.sha256 AS ev_sha256, ev.reliability AS ev_reliability, ex.title AS exception_title,"
        " ex.amount AS exception_amount, ex.materiality_class AS exception_materiality"
        " FROM je_results j LEFT JOIN evidence ev ON ev.id=j.evidence_id"
        " LEFT JOIN exceptions ex ON ex.exception_ref=j.linked_exception_ref"
        " WHERE j.engagement_id=? ORDER BY j.journal_date, j.entry_no", (engagement_id,)
    ).fetchall()
    entries = []
    for r in rows:
        d = dict(r)
        d["rules_hit"] = _json(d.pop("rules_hit_json", None), [])
        d["hit_count"] = int(d["hit_count"] or 0)
        evidence = None
        if d.get("evidence_id"):
            evidence = {"id": d["evidence_id"], "filename": d.pop("ev_filename", None),
                        "locator": d.pop("ev_locator", None), "excerpt": d.pop("ev_excerpt", None),
                        "sha256": d.pop("ev_sha256", None), "reliability": d.pop("ev_reliability", None)}
        else:
            for k in ("ev_filename", "ev_locator", "ev_excerpt", "ev_sha256", "ev_reliability"):
                d.pop(k, None)
        exception = None
        if d.get("linked_exception_ref"):
            exception = {"exception_ref": d["linked_exception_ref"], "title": d.pop("exception_title", None),
                         "amount": d.pop("exception_amount", None),
                         "materiality_class": d.pop("exception_materiality", None)}
        else:
            for k in ("exception_title", "exception_amount", "exception_materiality"):
                d.pop(k, None)
        d["evidence"] = evidence
        d["exception"] = exception
        entries.append(d)
    flagged_entries = [e for e in entries if e["hit_count"] > 0]
    flagged_entries.sort(key=lambda e: (-e["hit_count"], -float(e["amount"]), e["entry_no"]))
    return {"engagement_id": engagement_id, "summary": _je_summary(conn, engagement_id),
            "rules": RULES, "entries": entries, "flagged_entries": flagged_entries}


def get_artifacts(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, kind, filename, size, created_at FROM artifacts WHERE engagement_id=? ORDER BY id",
        (engagement_id,),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["download_url"] = _artifact_url(d["id"])
        out.append(d)
    return out


def get_artifact_path(conn: sqlite3.Connection, artifact_id: int) -> tuple[dict[str, Any] | None, str | None]:
    row = conn.execute("SELECT * FROM artifacts WHERE id=?", (artifact_id,)).fetchone()
    if not row:
        return None, None
    return dict(row), row["filepath"]


def get_audit_log(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    entries = [dict(r) for r in conn.execute(
        "SELECT * FROM audit_log WHERE engagement_id=? ORDER BY id", (engagement_id,)
    ).fetchall()]
    return {"verification": db.verify_audit_log(conn, engagement_id), "entries": entries}


def get_planted_evaluation(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    planted = [dict(r) for r in conn.execute(
        "SELECT * FROM planted_errors WHERE engagement_id=? ORDER BY id", (engagement_id,)
    ).fetchall()]
    exceptions = reviewer.get_exceptions(conn, engagement_id)
    by_type: dict[str, list[dict[str, Any]]] = {}
    for ex in exceptions:
        by_type.setdefault(ex["exception_type"], []).append(ex)
    planted_types = {p["error_type"] for p in planted}
    rows = []
    detected_count = 0
    for p in planted:
        matches = by_type.get(p["error_type"], [])
        detected = bool(matches)
        if detected and p["expected_detection"]:
            detected_count += 1
        rows.append({
            "error_type": p["error_type"], "title": p["title"], "amount": p["amount"],
            "expected_detection": bool(p["expected_detection"]), "detected": detected,
            "exception_refs": [m["exception_ref"] for m in matches],
            "matched": matches[0]["title"] if matches else None,
        })
    expected_total = sum(1 for p in planted if p["expected_detection"])
    false_positives = [
        {"exception_ref": ex["exception_ref"], "exception_type": ex["exception_type"], "title": ex["title"]}
        for ex in exceptions if ex["exception_type"] not in planted_types
    ]
    missed = [r for r in rows if r["expected_detection"] and not r["detected"]]
    return {
        "planted_total": len(planted), "expected_total": expected_total, "detected_expected": detected_count,
        "missed": missed, "false_positives": false_positives, "rows": rows,
        "recall": round(detected_count / expected_total, 4) if expected_total else 1.0,
        "all_detected": detected_count == expected_total and not false_positives,
    }


def get_overview(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    engagement = get_engagement(conn, engagement_id)
    if not engagement:
        return None
    stages = get_stages(conn, engagement_id)
    workpapers = get_workpapers(conn, engagement_id, include_procedures=False)
    exceptions = get_exceptions(conn, engagement_id)
    risks = get_risks(conn, engagement_id)
    artifacts = get_artifacts(conn, engagement_id)
    log = get_audit_log(conn, engagement_id)
    pack = reporting.get_review_pack(conn, engagement_id)
    aggregate = reviewer.compute_aggregate(conn, engagement_id)
    evaluation = get_planted_evaluation(conn, engagement_id)
    statements = build_financial_statements(conn, engagement_id) if any(
        s["stage_key"] == "statements" and s["status"] in ("completed", "completed_with_exceptions") for s in stages
    ) else None
    documents = get_documents(conn, engagement_id)
    completed = sum(1 for s in stages if s["status"] in ("completed", "completed_with_exceptions"))
    pbc_sum = _pbc_summary(conn, engagement_id)
    ctrl_sum = _controls_summary(conn, engagement_id)
    je_sum = _je_summary(conn, engagement_id)
    scorecard_data = scorecard.build_scorecard(conn, engagement_id)
    sc_sum = scorecard_data["summary"]
    ar_confs = conn.execute(
        "SELECT COUNT(*) FROM dataset_rows WHERE engagement_id=? AND dataset='ar_confirmations'", (engagement_id,)
    ).fetchone()[0]
    ar_conf_exceptions = 0
    for r in conn.execute(
        "SELECT data_json FROM dataset_rows WHERE engagement_id=? AND dataset='ar_confirmations' ORDER BY row_no",
        (engagement_id,),
    ).fetchall():
        data = _json(r["data_json"], {})
        if "exception" in str(data.get("response_status", "")).lower():
            ar_conf_exceptions += 1
    stats = {
        "stages_total": len(stages), "stages_completed": completed,
        "documents": len(documents), "workpapers": len(workpapers), "exceptions": len(exceptions),
        "high": sum(1 for e in exceptions if e["severity"] == "High"),
        "medium": sum(1 for e in exceptions if e["severity"] == "Medium"),
        "low": sum(1 for e in exceptions if e["severity"] == "Low"),
        "evidence": conn.execute("SELECT COUNT(*) FROM evidence WHERE engagement_id=?", (engagement_id,)).fetchone()[0],
        "risks": len(risks), "significant_risks": sum(1 for r in risks if r["significant"]),
        "fraud_risks": sum(1 for r in risks if r["fraud_risk"]),
        "artifacts": len(artifacts), "log_entries": len(log["entries"]),
        "log_valid": bool(log["verification"].get("valid")),
        "planted_expected": evaluation["expected_total"], "planted_detected": evaluation["detected_expected"],
        "pbc_total": pbc_sum["total"], "pbc_approved": pbc_sum["approved"],
        "pbc_agreed": pbc_sum["agreed"], "pbc_differences": pbc_sum["differences"],
        "pbc_exception_linked_differences": pbc_sum["exception_linked_differences"],
        "pbc_scope_limitations": pbc_sum["scope_limitations"],
        "pbc_messages": pbc_sum["messages"],
        "controls_total": ctrl_sum["total"], "controls_effective": ctrl_sum["effective"],
        "controls_ineffective": ctrl_sum["ineffective"],
        "manual_journals": je_sum["population"], "je_flagged": je_sum["flagged_entries"],
        "je_hits": je_sum["total_hits"], "je_high_risk": je_sum["high_risk_entries"],
        "scorecard_total": sc_sum["total"], "scorecard_closed": sc_sum["closed"],
        "scorecard_covered": sc_sum["covered"], "scorecard_deficiencies": sc_sum["deficiencies"],
        "scorecard_gaps": sc_sum["gaps"], "scorecard_closure_rate": sc_sum["closure_rate"],
        "scorecard_evidence_distinct": sc_sum["evidence_distinct"],
        "ar_confirmations": int(ar_confs), "ar_confirmation_exceptions": ar_conf_exceptions,
    }
    isa_summary = isa.summary_for_overview(conn, engagement_id)
    programme_summary = programme.summary_for_overview(conn, engagement_id)
    ifrs_summary = {k[len("ifrs_"):]: v for k, v in isa_summary.items() if k.startswith("ifrs_")}
    stats.update({
        "isa_total": isa_summary["total"], "isa_mapped": isa_summary["mapped"],
        "isa_unmapped": isa_summary["unmapped"], "isa_applicable": isa_summary["applicable"],
        "isa_performed": isa_summary["performed"], "isa_simulated": isa_summary["simulated"],
        "isa_considered": isa_summary["considered"], "isa_partial": isa_summary["partial"],
        "isa_not_performed": isa_summary["not_performed"],
        "isa_not_applicable": isa_summary["not_applicable"],
        "isa_addressed": isa_summary["addressed"], "isa_addressed_rate": isa_summary["addressed_rate"],
        "isa_executed_rate": isa_summary.get("executed_rate", 0.0),
        "ifrs_total": ifrs_summary.get("total", 0), "ifrs_compliant": ifrs_summary.get("compliant", 0),
        "ifrs_enhancements": ifrs_summary.get("enhancements", 0),
        "ifrs_exceptions": ifrs_summary.get("exceptions", 0),
        "ifrs_consequential": ifrs_summary.get("consequential", 0),
        "ifrs_consequential_standards": ifrs_summary.get("consequential_standards", []),
        "ifrs_not_applicable": ifrs_summary.get("not_applicable", 0),
        "ifrs_not_yet_effective": ifrs_summary.get("not_yet_effective", 0),
        "ifrs_in_scope": ifrs_summary.get("in_scope", 0), "ifrs_unmapped": ifrs_summary.get("unmapped", 0),
        "ifrs_conclusion": ifrs_summary.get("conclusion", ""),
        "workpapers_reviewed": isa_summary["workpapers_reviewed"] if "workpapers_reviewed" in isa_summary else sum(1 for w in workpapers if w.get("reviewed_by")),
        **programme_summary,
        "checklist_items": checklists.static_summary()["items"],
        "checklist_gaps": checklists.static_summary()["gaps"],
        "checklist_disclosure_items": checklists.static_summary()["disclosure_items"],
        "planning_checklist_items": checklists.static_summary()["planning_items"],
        "planning_checklist_gaps": checklists.static_summary()["planning_gaps"],
        "completion_checklist_items": checklists.static_summary()["completion_items"],
        "completion_checklist_gaps": checklists.static_summary()["completion_gaps"],
        "supporting_workpapers_total": 16,
    })
    return {
        "engagement": engagement,
        "stages": stages,
        "stats": stats,
        "workpapers": workpapers,
        "exceptions": exceptions,
        "risks": risks,
        "documents": documents,
        "artifacts": artifacts,
        "aggregate": aggregate,
        "planted_evaluation": evaluation,
        "assurance": {"pbc": pbc_sum, "controls": ctrl_sum, "je": je_sum, "scorecard": sc_sum},
        "isa": isa_summary,
        "ifrs": ifrs_summary,
        "programme": programme_summary,
        "audit_log_verification": log["verification"],
        "evidence_verification": (pack.get("reviewer") or {}).get("evidence_verification") if pack else None,
        "reviewer_checks": (pack.get("reviewer") or {}).get("checks", []) if pack else [],
        "review_pack": _pack_summary(pack),
        "reviewer_notes": pack["reviewer"]["notes"] if pack else [],
        "key_figures": statements["key_figures"] if statements else None,
        "fs_checks_passed": statements["all_checks_passed"] if statements else None,
        "fs_checks_count": len(statements["checks"]) if statements else 0,
        "release": {
            "system": "Autonomous Audit Firm — Partner Command Center",
            "version": "2.8.10", "data_classification": "Synthetic / non-production",
            "framework": "IFRS Accounting Standards", "audit_standard": "International Standards on Auditing (ISA)",
            "human_gate": "Partner decision required; system never signs a report",
        },
    }


def _pack_summary(pack: dict[str, Any] | None) -> dict[str, Any] | None:
    if not pack:
        return None
    return {
        "stage": pack.get("stage"), "generated_at": pack.get("generated_at"),
        "draft_opinion": pack.get("draft_opinion"), "aggregate_misstatement": pack.get("aggregate_misstatement"),
        "reviewer_open_challenges": pack.get("reviewer", {}).get("open_challenges"),
        "partner_decision": pack.get("partner_decision"),
        "executive_summary": pack.get("executive_summary"),
        "open_items": pack.get("open_items"),
    }


def get_statements(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    if not conn.execute("SELECT 1 FROM engagements WHERE id=?", (engagement_id,)).fetchone():
        return None
    return build_financial_statements(conn, engagement_id)


def get_full_review_pack(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    return reporting.get_review_pack(conn, engagement_id)


def get_supporting_workpapers(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    """Supporting workpapers closing planning and completion gaps (independence, ITGC, estimates, going concern, etc.)."""
    return supporting_workpapers.build_supporting_workpapers(conn, engagement_id)


def get_sampling_tools(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    """Deterministic MUS and random-selection tools applied to the manual journal population."""
    return sampling_tools.build_sampling_report(conn, engagement_id)


def get_planning_checklists(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    """Planning checklists only — planning and completion are separate first-class models."""
    if conn.execute("SELECT 1 FROM engagements WHERE id=?", (engagement_id,)).fetchone() is None:
        return None
    view = checklists.planning_view(checklists.build_checklists(conn, engagement_id))
    view["sampling_tools"] = get_sampling_tools(conn, engagement_id)
    return view


def get_completion_checklists(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    """Completion, EQCR, quality-management and IFRS disclosure checklists — separate from planning."""
    if conn.execute("SELECT 1 FROM engagements WHERE id=?", (engagement_id,)).fetchone() is None:
        return None
    return checklists.completion_view(checklists.build_checklists(conn, engagement_id))


def get_methodology(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    if not conn.execute("SELECT 1 FROM engagements WHERE id=?", (engagement_id,)).fetchone():
        return None
    return isa.build_methodology(conn, engagement_id)


def get_ifrs(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    if not conn.execute("SELECT 1 FROM engagements WHERE id=?", (engagement_id,)).fetchone():
        return None
    return ifrs.build_ifrs_compliance(conn, engagement_id)


def get_programme(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    if not conn.execute("SELECT 1 FROM engagements WHERE id=?", (engagement_id,)).fetchone():
        return None
    return programme.build_programme(conn, engagement_id)
