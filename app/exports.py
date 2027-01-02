# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Generate real downloadable deliverables: XLSX, DOCX, PDF, CSV and JSON."""
from __future__ import annotations

import csv
import io
import json
import os
import re
import shutil
import sqlite3
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from . import checklists, db, docgen, fsli, isa, pdfwriter, programme, scorecard, supporting_workpapers, xlsx
from .ingest import ARTIFACTS_DIR
from .reviewer import get_exceptions
from .statements import build_financial_statements


def artifact_dir(engagement_id: int) -> Path:
    return ARTIFACTS_DIR / f"engagement_{engagement_id}"


def _r(value: float) -> str:
    return f"{float(value):,.0f}"


# ---- display sanitizer: never show internal WP-xx / EX-xx codes in deliverables ----------
_JE_LABEL = {
    "EX-01": "CJE-01", "EX-02": "RJE-01", "EX-03": "RJE-02", "EX-04": "CJE-02",
    "EX-05": "CJE-03", "EX-06": "CJE-04", "EX-07": "CJE-05",
}
_WP_TOKEN = re.compile(r"\bWP-(\d{2})(?:\.\d+)?\b")
_EX_TOKEN = re.compile(r"\bEX-(\d{2})\b")


def _engagement_display_map(conn: sqlite3.Connection, engagement_id: int) -> dict[str, str]:
    eng = conn.execute("SELECT client_name, year_end FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    if not eng:
        return {}
    refs = [r["workpaper_ref"] for r in conn.execute(
        "SELECT workpaper_ref FROM workpapers WHERE engagement_id=?", (engagement_id,)
    ).fetchall()]
    return {ref: isa.workpaper_file_name(ref, eng["client_name"], eng["year_end"]) for ref in refs}


def _sanitize_text(value: str, name_map: dict[str, str]) -> str:
    value = _WP_TOKEN.sub(lambda m: name_map.get("WP-" + m.group(1), m.group(0)), value)
    value = _EX_TOKEN.sub(lambda m: _JE_LABEL.get("EX-" + m.group(1), m.group(0)), value)
    return value


def _sanitize_value(value: Any, name_map: dict[str, str]) -> Any:
    if isinstance(value, str):
        return _sanitize_text(value, name_map)
    if isinstance(value, list):
        return [_sanitize_value(v, name_map) for v in value]
    if isinstance(value, tuple):
        return tuple(_sanitize_value(v, name_map) for v in value)
    if isinstance(value, dict):
        return {k: _sanitize_value(v, name_map) for k, v in value.items()}
    return value


def _sanitize_sheets(sheets: list[tuple[str, list[list[Any]]]],
                     name_map: dict[str, str]) -> list[tuple[str, list[list[Any]]]]:
    return [(name, [_sanitize_value(row, name_map) for row in rows]) for name, rows in sheets]


def _sanitize_zip_xml(path: Path, name_map: dict[str, str]) -> None:
    with zipfile.ZipFile(path, "r") as zin:
        items = [(info, zin.read(info.filename)) for info in zin.infolist()]
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for info, data in items:
            if info.filename.endswith(".xml") and (info.filename.startswith("word/") or info.filename.startswith("xl/")):
                data = _sanitize_text(data.decode("utf-8"), name_map).encode("utf-8")
            zout.writestr(info, data)
    path.write_bytes(out.getvalue())


def _workpapers(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    out = []
    for row in conn.execute(
        "SELECT * FROM workpapers WHERE engagement_id=? ORDER BY workpaper_ref", (engagement_id,)
    ).fetchall():
        wp = dict(row)
        try:
            wp["procedures"] = json.loads(wp.pop("procedures_json", "[]") or "[]")
        except json.JSONDecodeError:
            wp["procedures"] = []
        refs = conn.execute(
            "SELECT exception_ref FROM exceptions WHERE engagement_id=? AND workpaper_ref=? ORDER BY exception_ref",
            (engagement_id, wp["workpaper_ref"]),
        ).fetchall()
        wp["exception_refs"] = [x["exception_ref"] for x in refs]
        out.append(wp)
    return out


def _risks(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    risks = [dict(r) for r in conn.execute(
        "SELECT * FROM risks WHERE engagement_id=? ORDER BY risk_ref", (engagement_id,)
    ).fetchall()]
    for risk in risks:
        try:
            risk["linked_procedures"] = json.loads(risk.pop("linked_procedures_json", "[]") or "[]")
        except json.JSONDecodeError:
            risk["linked_procedures"] = []
    return risks


def _log_rows(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute(
        "SELECT * FROM audit_log WHERE engagement_id=? ORDER BY id", (engagement_id,)
    ).fetchall()]


def _evidence_rows(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT ev.*, e.exception_ref FROM evidence ev LEFT JOIN exceptions e ON e.evidence_id=ev.id"
        " WHERE ev.engagement_id=? ORDER BY ev.id", (engagement_id,)
    ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Workbooks
# ---------------------------------------------------------------------------
def _workpaper_sheets(conn: sqlite3.Connection, engagement_id: int, pack: dict[str, Any],
                      statements: dict[str, Any]) -> list[tuple[str, list[list[Any]]]]:
    workpapers = _workpapers(conn, engagement_id)
    exceptions = get_exceptions(conn, engagement_id)
    evidence = _evidence_rows(conn, engagement_id)
    risks = _risks(conn, engagement_id)
    logs = _log_rows(conn, engagement_id)
    mat = pack.get("materiality") or {}
    en = pack.get("engagement") or {}
    kf = statements.get("key_figures") or {}
    agg = (pack.get("aggregate_misstatement") or {})
    decision = pack.get("partner_decision") or {}

    summary_rows: list[list[Any]] = [
        ["Item", "Value"],
        ["Client", en.get("client_name", "")],
        ["Year end", en.get("year_end", "")],
        ["Framework", en.get("framework", "")],
        ["Audit standard", en.get("audit_standard", "")],
        ["Data classification", pack.get("scope", {}).get("data_classification", "")],
        ["Boundary note", pack.get("boundary_note", "")],
        ["Overall materiality (USD)", mat.get("overall", 0)],
        ["Performance materiality (USD)", mat.get("performance", 0)],
        ["Clearly trivial threshold (USD)", mat.get("trivial", 0)],
        ["Revenue (USD)", kf.get("revenue", 0)],
        ["Profit for the year (USD)", kf.get("profit_for_year", 0)],
        ["Total assets (USD)", kf.get("total_assets", 0)],
        ["Exceptions", len(exceptions)],
        ["Aggregate known profit overstatement (USD)", agg.get("profit_overstatement", 0)],
        ["Draft opinion", (pack.get("draft_opinion") or {}).get("type", "")],
        ["Partner decision", decision.get("decision", "Pending")],
    ]

    eng = conn.execute("SELECT client_name, year_end FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    wp_disp = {w["workpaper_ref"]: isa.workpaper_file_name(w["workpaper_ref"], eng["client_name"], eng["year_end"])
               for w in workpapers}
    wp_rows = [["Workpaper file", "Cycle", "Status", "Confidence", "Exception refs",
                "Evidence count", "Prepared by", "Reviewed by", "Conclusion"]]
    for w in workpapers:
        wp_rows.append([wp_disp.get(w["workpaper_ref"], w["title"]), w["cycle"],
                        w["status"], w["confidence"], ", ".join(w["exception_refs"]), w["evidence_count"],
                        w["prepared_by"], w["reviewed_by"] or "", w["conclusion"]])

    proc_rows = [["Workpaper file", "Step", "Phase", "Procedure performed", "Assertion",
                  "Work performed and result", "Evidence", "Outcome"]]
    for w in workpapers:
        for idx, p in enumerate(w["procedures"], start=1):
            outcome = p.get("status") or p.get("state") or "Unclassified"
            proc_rows.append([
                wp_disp.get(w["workpaper_ref"], w["title"]), idx, p.get("phase") or "Detailed work", p.get("name", ""),
                p.get("assertion", ""), p.get("result", ""),
                "; ".join(p.get("evidence") or []), outcome,
            ])

    # FSLI workpapers: lead schedule, analytical review, disclosure and presentation.
    def _disp(ref: str) -> str:
        return wp_disp.get(ref, ref)

    lead_rows: list[list[Any]] = [["Workpaper file", "FSLI", "Statement type", "Statement", "Line item", "Caption",
                                   "Balance", "Unaudited (USD)", "Debit (USD)", "Credit (USD)", "Audited (USD)",
                                   "Prior year (USD)", "Variance (USD)", "Variance %", "Audit adjustments detail",
                                   "Basis"]]
    essay_rows: list[list[Any]] = [["Workpaper file", "FSLI", "Statement type", "Section", "Analytical review narrative"]]
    analytical_rows: list[list[Any]] = [["Workpaper file", "FSLI", "Analytical procedure", "Expectation",
                                         "Actual (audited)", "Variance", "Threshold", "Conclusion"]]
    disclosure_rows: list[list[Any]] = [["Workpaper file", "FSLI", "IFRS disclosure / presentation requirement", "Status"]]
    for ref, item in fsli.FSLI.items():
        name = _disp(ref)
        for row in item.get("lead", []):
            adj_text = "; ".join(
                f"{a['ref']} {a['side']} {a['amount']:,.0f}" + (f" ({a['memo']})" if a.get("memo") else "")
                for a in row.get("adjustments", [])
            ) or "—"
            lead_rows.append([
                name, item["fsli"], item.get("statement_type", ""), item.get("statement", ""), row["item"],
                row.get("caption", ""), row.get("balance", ""), row["unaudited"], row["debit_total"],
                row["credit_total"], row["audited"],
                row["prior"] if row.get("prior") is not None else "",
                row["variance"] if row.get("variance") is not None else "",
                (f"{row['variance_pct'] * 100:+.1f}%" if row.get("variance_pct") is not None else ""),
                adj_text, item.get("basis", ""),
            ])
        for para in item.get("narratives", []):
            essay_rows.append([name, item["fsli"], item.get("statement_type", ""), para.get("heading", ""),
                               para.get("text", "")])
        for a in item.get("analytics", []):
            analytical_rows.append([name, item["fsli"], a["test"], a["expectation"], a["actual"], a["variance"],
                                    a["threshold"], a["conclusion"]])
        for d in item.get("disclosure", []):
            disclosure_rows.append([name, item["fsli"], d["requirement"], d["status"]])

    exc_rows = [["Ref", "Type", "Severity", "Title", "Cycle", "Assertion", "Amount (USD)",
                 "Materiality class", "Profit overstatement (USD)", "Asset overstatement (USD)",
                 "Liability understatement (USD)", "Disclosure impact", "Proposed adjustment",
                 "Evidence ID", "Workpaper", "Status", "Detected by"]]
    for ex in exceptions:
        impact = ex.get("fs_impact") or {}
        exc_rows.append([
            ex["exception_ref"], ex["exception_type"], ex["severity"], ex["title"], ex["cycle"],
            ex["assertion"], ex["amount"], ex.get("materiality_class", ""),
            impact.get("profit", 0), impact.get("assets", 0), -float(impact.get("liabilities", 0) or 0),
            impact.get("disclosure", ""), ex["proposed_adjustment"], ex["evidence_id"],
            ex.get("workpaper_ref", ""), ex["status"], ex["detected_by"],
        ])

    ev_rows = [["Evidence ID", "Exception ref", "Filename", "Locator", "Excerpt", "Reliability", "SHA-256", "Created at"]]
    for ev in evidence:
        ev_rows.append([ev["id"], ev.get("exception_ref", ""), ev["filename"], ev["locator"],
                        ev["excerpt"], ev["reliability"], ev["sha256"], ev["created_at"]])

    risk_rows = [["Risk", "Cycle", "Assertion", "Description", "Inherent risk", "Significant", "Fraud risk", "Linked procedures"]]
    for r in risks:
        risk_rows.append([r["risk_ref"], r["cycle"], r["assertion"], r["description"], r["inherent_risk"],
                          "Yes" if r["significant"] else "No", "Yes" if r["fraud_risk"] else "No",
                          ", ".join(r["linked_procedures"])])

    log_rows = [["ID", "Timestamp", "Actor", "Action", "Details", "Prev hash", "Hash"]]
    for row in logs:
        log_rows.append([row["id"], row["ts"], row["actor"], row["action"], row["details"],
                         row["prev_hash"], row["hash"]])

    review_rows = [["Section", "Detail"]]
    for item in pack.get("executive_summary", []):
        review_rows.append(["Executive summary", item])
    for note in (pack.get("reviewer") or {}).get("notes", []):
        review_rows.append([f"Reviewer {note['id']} [{note['status']}]",
                            f"{note['challenge']} Response: {note['response']}"])
    for item in pack.get("open_items", []):
        review_rows.append(["Open item", item])
    for line in (pack.get("draft_opinion") or {}).get("basis_points", []):
        review_rows.append(["Basis for opinion", line])
    if decision:
        review_rows.append(["Partner decision", f"{decision.get('decision', '').upper()} by {decision.get('partner_name', '')}: "
                                                 f"{decision.get('comment', '')}"])
    else:
        review_rows.append(["Partner decision", "Pending"])

    return [
        ("Summary", summary_rows),
        ("Workpapers", wp_rows),
        ("FSLI Lead Schedules", lead_rows),
        ("Analytical Review Essays", essay_rows),
        ("Analytical Review", analytical_rows),
        ("Disclosure & Presentation", disclosure_rows),
        ("Procedures", proc_rows),
        ("Exceptions", exc_rows),
        ("Evidence", ev_rows),
        ("Risk Register", risk_rows),
        ("Audit Log", log_rows),
        ("Reviewer & Partner", review_rows),
    ]


def _statement_sheets(statements: dict[str, Any]) -> list[tuple[str, list[list[Any]]]]:
    sfp = statements["statement_of_financial_position"]

    def sfp_rows():
        rows: list[list[Any]] = [["Line item", "2025", "2024"]]

        def add(item: dict[str, Any]) -> None:
            rows.append([item["label"], item["current"], item.get("prior")])

        add({"label": "ASSETS", "current": None, "prior": None})
        add({"label": "Non-current assets", "current": None, "prior": None})
        for x in sfp["assets"]["non_current"]:
            add(x)
        add({"label": "Current assets", "current": None, "prior": None})
        for x in sfp["assets"]["current"]:
            add(x)
        add(sfp["assets"]["total"])
        rows.append(["", None, None])
        rows.append(["EQUITY AND LIABILITIES", None, None])
        rows.append(["Equity", None, None])
        for x in sfp["equity"]:
            add(x)
        rows.append(["Liabilities", None, None])
        rows.append(["Non-current liabilities", None, None])
        for x in sfp["liabilities"]["non_current"]:
            add(x)
        rows.append(["Current liabilities", None, None])
        for x in sfp["liabilities"]["current"]:
            add(x)
        add(sfp["liabilities"]["total"])
        add(sfp["total_equity_and_liabilities"])
        return rows

    pl_rows = [["Line item", "2025", "2024"]]
    for item in statements["profit_or_loss"]:
        pl_rows.append([item["label"], item["current"], item.get("prior")])

    cf = statements["cash_flows"]
    cf_rows = [["Line item", "2025", "2024"]]
    for section in ("operating", "investing", "financing"):
        for item in cf[section]:
            cf_rows.append([item["label"], item["current"], item.get("prior")])
    for key in ("net_change", "opening_cash", "closing_cash"):
        cf_rows.append([cf[key]["label"], cf[key]["current"], cf[key].get("prior")])

    cie = statements["changes_in_equity"]
    cie_rows = [["Movement", *cie["columns"]]]
    for period in cie.get("periods") or [{"label": "", "rows": cie["rows"]}]:
        if period.get("label"):
            cie_rows.append([period["label"], "", "", ""])
        for row in period["rows"]:
            cie_rows.append([row["label"], *row["values"]])

    note_rows = [["Note", "Title", "Body"]]
    for n in statements["notes"]:
        note_rows.append([n["note"], n["title"], n["body"]])

    check_rows = [["Check", "Passed", "Detail"]]
    for c in statements["checks"]:
        check_rows.append([c["name"], "Yes" if c["passed"] else "No", c["detail"]])

    kf = statements["key_figures"]
    kf_rows = [["Measure", "USD"], *[[k.replace("_", " ").title(), v] for k, v in kf.items()]]

    cover_rows = [
        ["DRAFT — SYNTHETIC DEMONSTRATION — NOT FOR DISTRIBUTION"],
        ["Workbook", "Financial_Statements.xlsx — management draft financial statements"],
        ["Entity", statements.get("entity", "")],
        ["Framework", statements.get("framework", "")],
        ["Year end", statements.get("year_end", "")],
        ["Currency", statements.get("currency", "")],
        ["Status", "Draft financial statements prepared by management. Amounts do not reflect any proposed audit adjustments."],
        ["Separation of audit findings", "Audit findings, exceptions and note-specific annotations are presented separately in Audit_Annotations.xlsx and Workpapers.xlsx; they are not part of the management notes."],
        ["Boundary", "Synthetic demonstration; not a real audit opinion and not for distribution."],
    ]

    return [
        ("Read Me", cover_rows),
        ("Statement of Financial Position", sfp_rows()),
        ("Profit or Loss", pl_rows),
        ("Cash Flows", cf_rows),
        ("Changes in Equity", cie_rows),
        ("Notes", note_rows),
        ("Articulation Checks", check_rows),
        ("Key Figures", kf_rows),
    ]


def _audit_annotations_sheets(statements: dict[str, Any], pack: dict[str, Any]) -> list[tuple[str, list[list[Any]]]]:
    """Separate workbook containing the auditor's findings that are deliberately kept out of the
    management draft statements (which must stay in management's own voice)."""
    en = pack.get("engagement") or {}
    exceptions = pack.get("exceptions") or []
    annotations = statements.get("audit_annotations") or []
    summary = [
        ["DRAFT — SYNTHETIC DEMONSTRATION — AUDITOR'S FINDINGS"],
        ["Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate."],
        ["Workbook", "Audit_Annotations.xlsx — audit findings kept separate from the management draft financial statements"],
        ["Client", en.get("client_name", "")],
        ["Year end", en.get("year_end", "")],
        ["Framework", en.get("framework", "")],
        ["Exceptions", len(exceptions)],
        ["Aggregate profit overstatement (USD)", (pack.get("aggregate_misstatement") or {}).get("profit_overstatement", 0)],
        ["Draft opinion", (pack.get("draft_opinion") or {}).get("type", "")],
        ["Status", "DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION"],
    ]
    exc_rows = [["Ref", "Type", "Severity", "Title", "Account", "Assertion", "Amount (USD)", "Materiality class",
                 "Profit overstatement (USD)", "Asset overstatement (USD)", "Liability understatement (USD)",
                 "Disclosure impact", "Proposed adjustment", "Workpaper", "Status"]]
    for ex in exceptions:
        impact = ex.get("fs_impact") or {}
        exc_rows.append([
            ex["exception_ref"], ex["exception_type"], ex["severity"], ex["title"], ex.get("account", ""),
            ex["assertion"], ex["amount"], ex.get("materiality_class", ""),
            impact.get("profit", 0), impact.get("assets", 0), -float(impact.get("liabilities", 0) or 0),
            impact.get("disclosure", ""), ex["proposed_adjustment"], ex.get("workpaper_ref", ""), ex["status"],
        ])
    ann_rows = [["Note", "Note title", "Audit annotation", "Exception ref", "Workpaper", "Finding type"]]
    for a in annotations:
        ann_rows.append([
            a["note"], a["title"], a["annotation"], a.get("exception_ref", "") or "—",
            a.get("workpaper", ""), "Audit finding — not part of the management draft",
        ])
    return [("Summary", summary), ("Unadjusted Misstatements", exc_rows), ("Note Annotations", ann_rows)]


def _load_json(value: Any, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return default


def _pbc_sheets(conn: sqlite3.Connection, engagement_id: int) -> list[tuple[str, list[list[Any]]]]:
    requests = [dict(r) for r in conn.execute(
        "SELECT * FROM pbc_requests WHERE engagement_id=? ORDER BY pbc_ref", (engagement_id,)
    ).fetchall()]
    messages = [dict(r) for r in conn.execute(
        "SELECT * FROM pbc_messages WHERE engagement_id=? ORDER BY pbc_ref, seq", (engagement_id,)
    ).fetchall()]
    agreed = sum(1 for r in requests if r["tb_agreed"])
    differences = [r for r in requests if not r["tb_agreed"]]
    linked_differences = [r for r in differences if r.get("exception_ref")]
    scope_differences = [r for r in differences if r.get("follow_up_ref") and not r.get("exception_ref")]
    summary = [
        ["Measure", "Value"],
        ["PBC requests", len(requests)],
        ["Approved (dual-review)", sum(1 for r in requests if r["status"] == "Approved")],
        ["Agreed to TB / GL reference", agreed],
        ["Differences from TB / GL reference", len(differences)],
        ["Differences linked to exceptions", len(linked_differences)],
        ["Scope limitations carried to Reviewer (PBC-20 -> RV-05)", len(scope_differences)],
        ["Unit-aware quantities", "USD defaults; PBC-21 is measured in employees (13 vs 12 records)"],
        ["PBC discussion messages retained", len(messages)],
        ["Data classification", "Synthetic / non-production"],
    ]
    req_rows: list[list[Any]] = [[
        "PBC Ref", "Category", "Title", "Priority", "Status", "Risk refs", "Procedure", "Source file",
        "Source rows", "Schedule", "Schedule total", "Unit", "TB / GL reference", "Reference balance", "Difference",
        "Agrees", "Reconciliation basis", "Response notes", "Linked exception", "Follow-up ref",
        "Client agent", "Auditor agent", "PBC desk reviewer", "Prepared by", "Reviewed by", "Approved by",
        "Requested at", "Due date", "Responded at", "Reviewed at", "Approved at", "Evidence locator",
        "Evidence excerpt", "Document SHA-256",
    ]]
    detail_rows: list[list[Any]] = [["PBC Ref", "Schedule", "Row", "Line / values"]]
    for r in requests:
        if r["tb_agreed"]:
            agree_label = "Yes"
        elif r.get("exception_ref"):
            agree_label = "No — difference explained (linked exception)"
        elif r.get("follow_up_ref"):
            agree_label = f"No — scope limitation to {r['follow_up_ref']}"
        else:
            agree_label = "No — difference explained"
        req_rows.append([
            r["pbc_ref"], r["category"], r["title"], r["priority"], r["status"],
            ", ".join(_load_json(r["risk_refs_json"], [])), r["procedure_ref"], r["source_file"],
            r["source_rows"], r["schedule_name"], r["schedule_total"], r.get("unit") or "USD",
            r["tb_account_name"] or r["tb_account"], r["tb_balance"], r["difference"], agree_label,
            r["recon_basis"], r["response_notes"], r["exception_ref"] or "", r.get("follow_up_ref") or "",
            r["client_agent"], r["auditor_agent"], r["ax_reviewer_agent"], r["prepared_by"], r["reviewed_by"],
            r["approved_by"], r["requested_at"], r["due_date"], r["responded_at"], r["reviewed_at"],
            r["approved_at"], r["evidence_locator"], r["evidence_excerpt"], r["document_sha256"],
        ])
        cols = _load_json(r["schedule_columns_json"], [])
        for i, row in enumerate(_load_json(r["schedule_rows_json"], []), 1):
            parts = []
            for j, val in enumerate(row):
                label = cols[j] if j < len(cols) else f"Col {j + 1}"
                parts.append(f"{label}: {val}")
            detail_rows.append([r["pbc_ref"], r["schedule_name"], i, "; ".join(parts)])
    msg_rows: list[list[Any]] = [["PBC Ref", "Seq", "Timestamp", "From agent", "To agent", "Type", "Message"]]
    for m in messages:
        msg_rows.append([m["pbc_ref"], m["seq"], m["ts"], m["from_agent"], m["to_agent"], m["message_type"], m["body"]])
    diff_rows: list[list[Any]] = [["PBC Ref", "Title", "Schedule", "Schedule total", "Unit", "Reference balance",
                                   "Difference", "Link to exception", "Follow-up ref", "Reconciliation basis",
                                   "Response notes", "Evidence locator", "SHA-256"]]
    for r in requests:
        if not r["tb_agreed"]:
            diff_rows.append([r["pbc_ref"], r["title"], r["schedule_name"], r["schedule_total"],
                              r.get("unit") or "USD", r["tb_balance"], r["difference"], r["exception_ref"] or "",
                              r.get("follow_up_ref") or "", r["recon_basis"], r["response_notes"],
                              r["evidence_locator"], r["document_sha256"]])
    return [
        ("Summary", summary),
        ("PBC Requests", req_rows),
        ("Difference Follow-up", diff_rows),
        ("Schedule Detail", detail_rows),
        ("PBC Discussion", msg_rows),
    ]


def _control_sheets(conn: sqlite3.Connection, engagement_id: int) -> list[tuple[str, list[list[Any]]]]:
    controls = [dict(r) for r in conn.execute(
        "SELECT * FROM controls WHERE engagement_id=? ORDER BY control_ref", (engagement_id,)
    ).fetchall()]
    ineffective = [c for c in controls if c["conclusion"] == "Ineffective"]
    summary = [
        ["Measure", "Value"],
        ["Controls tested", len(controls)],
        ["Effective", len(controls) - len(ineffective)],
        ["Ineffective", len(ineffective)],
        ["Ineffective controls", ", ".join(c["control_ref"] for c in ineffective)],
        ["Exceptions noted across controls", sum(int(c["exceptions_count"] or 0) for c in controls)],
        ["Controls with further procedures", sum(1 for c in ineffective if c["further_procedure"])],
        ["Manual", sum(1 for c in controls if c["control_type"] == "Manual")],
        ["Automated", sum(1 for c in controls if c["control_type"] == "Automated")],
        ["IT-dependent", sum(1 for c in controls if c["control_type"] == "IT-dependent")],
        ["Data classification", "Synthetic / non-production"],
    ]
    ctrl_rows: list[list[Any]] = [[
        "Control", "Cycle", "Risks", "Name", "Description", "Type", "Timing", "Frequency", "Owner", "Population",
        "Sample size", "Tested", "Exceptions", "Test procedure", "Test result", "Conclusion", "Deficiency",
        "Further procedure", "Linked exceptions", "Workpaper", "Evidence locator", "Evidence excerpt", "SHA-256",
    ]]
    risk_rows: list[list[Any]] = [["Risk", "Control", "Control name", "Conclusion", "Exceptions", "Linked exceptions",
                                   "Further procedure"]]
    for c in controls:
        risk_refs = _load_json(c["risk_refs_json"], [])
        linked = _load_json(c["linked_exception_refs_json"], [])
        ctrl_rows.append([
            c["control_ref"], c["cycle"], ", ".join(risk_refs), c["name"], c["description"], c["control_type"],
            c["timing"], c["frequency"], c["owner"], c["population"], c["sample_size"], c["tested_count"],
            c["exceptions_count"], c["test_procedure"], c["test_result"], c["conclusion"], c["deficiency"],
            c["further_procedure"], ", ".join(linked), c["workpaper_ref"], c["evidence_locator"],
            c["evidence_excerpt"], c["document_sha256"],
        ])
        for rr in risk_refs:
            risk_rows.append([rr, c["control_ref"], c["name"], c["conclusion"], c["exceptions_count"],
                              ", ".join(linked), c["further_procedure"]])
    ineff_rows: list[list[Any]] = [[
        "Control", "Cycle", "Name", "Risks", "Exceptions", "Test result", "Deficiency", "Further procedure",
        "Linked exceptions", "Workpaper", "Evidence locator", "SHA-256",
    ]]
    for c in ineffective:
        ineff_rows.append([
            c["control_ref"], c["cycle"], c["name"], ", ".join(_load_json(c["risk_refs_json"], [])),
            c["exceptions_count"], c["test_result"], c["deficiency"], c["further_procedure"],
            ", ".join(_load_json(c["linked_exception_refs_json"], [])), c["workpaper_ref"], c["evidence_locator"],
            c["document_sha256"],
        ])
    return [
        ("Summary", summary),
        ("Controls", ctrl_rows),
        ("Ineffective & Further Procedures", ineff_rows),
        ("Risk Linkage", risk_rows),
    ]


def _je_sheets(conn: sqlite3.Connection, engagement_id: int) -> list[tuple[str, list[list[Any]]]]:
    from .jetest import RULES

    results = [dict(r) for r in conn.execute(
        "SELECT j.*, ev.locator AS ev_locator, ev.excerpt AS ev_excerpt, ev.sha256 AS ev_sha256,"
        " ev.filename AS ev_filename FROM je_results j LEFT JOIN evidence ev ON ev.id=j.evidence_id"
        " WHERE j.engagement_id=? ORDER BY j.journal_date, j.entry_no", (engagement_id,)
    ).fetchall()]
    rule_counts = {r["code"]: 0 for r in RULES}
    flagged = []
    for r in results:
        hits = _load_json(r["rules_hit_json"], [])
        r["hits"] = hits
        for h in hits:
            rule_counts[h] = rule_counts.get(h, 0) + 1
        if hits:
            flagged.append(r)
    summary = [
        ["Measure", "Value"],
        ["Manual journal population", len(results)],
        ["Total value of manual journals (USD)", round(sum(float(r["amount"] or 0) for r in results), 2)],
        ["Flagged entries (>= 1 rule)", len(flagged)],
        ["Flagged value (USD)", round(sum(float(r["amount"] or 0) for r in flagged), 2)],
        ["Total rule hits", sum(rule_counts.values())],
        ["High-risk entries", sum(1 for r in flagged if r["risk_band"] == "High")],
        ["Medium-risk entries", sum(1 for r in flagged if r["risk_band"] == "Medium")],
        ["Rules applied", len(RULES)],
        ["Population scope", "GL entries with source = 'Manual journal'"],
        ["Data classification", "Synthetic / non-production"],
    ]
    rule_rows: list[list[Any]] = [["Code", "Rule", "Description", "Hits"]]
    for rule in RULES:
        rule_rows.append([rule["code"], rule["name"], rule["description"], rule_counts.get(rule["code"], 0)])
    pop_rows: list[list[Any]] = [[
        "Entry", "Manual ref", "Journal date", "Posted at", "Posted by", "Reference", "Description",
        "Debit account", "Credit account", "Amount (USD)", "Rules hit", "Hit count", "Risk band",
        "Linked exception", "Evidence locator", "Document SHA-256",
    ]]
    matrix_rows: list[list[Any]] = [[
        "Entry", "Manual ref", "Journal date", "Posted by", "Reference", "Amount (USD)", "Hit count", "Risk band",
        "Linked exception", *[r["code"] for r in RULES], "Evidence locator",
    ]]
    evidence_rows: list[list[Any]] = [[
        "Entry", "Manual ref", "Reference", "Amount (USD)", "Posted by", "Rules hit", "Linked exception",
        "Evidence locator", "Evidence excerpt", "SHA-256",
    ]]
    for r in results:
        hits = r["hits"]
        pop_rows.append([
            r["entry_no"], r["manual_ref"], r["journal_date"], r["posted_at"], r["posted_by"], r["reference"],
            r["description"], r["debit_account"], r["credit_account"], r["amount"], ", ".join(hits),
            r["hit_count"], r["risk_band"], r["linked_exception_ref"] or "", r["ev_locator"] or "",
            r["ev_sha256"] or "",
        ])
        if hits:
            matrix_rows.append([
                r["entry_no"], r["manual_ref"], r["journal_date"], r["posted_by"], r["reference"], r["amount"],
                r["hit_count"], r["risk_band"], r["linked_exception_ref"] or "",
                *["X" if rule["code"] in hits else "" for rule in RULES], r["ev_locator"] or "",
            ])
            evidence_rows.append([
                r["entry_no"], r["manual_ref"], r["reference"], r["amount"], r["posted_by"], ", ".join(hits),
                r["linked_exception_ref"] or "", r["ev_locator"] or "", r["ev_excerpt"] or "", r["ev_sha256"] or "",
            ])
    flagged.sort(key=lambda x: (-int(x["hit_count"] or 0), -float(x["amount"] or 0), x["entry_no"]))
    matrix_rows[1:] = sorted(matrix_rows[1:], key=lambda row: (-int(row[6]), -float(row[5]), row[0]))
    return [
        ("Summary", summary),
        ("Rule Definitions", rule_rows),
        ("JE Population", pop_rows),
        ("Hit Matrix", matrix_rows),
        ("Evidence Drill-down", evidence_rows),
    ]


def _scorecard_sheets(conn: sqlite3.Connection, engagement_id: int) -> list[tuple[str, list[list[Any]]]]:
    sc = scorecard.build_scorecard(conn, engagement_id)
    ssum = sc["summary"]
    summary = [
        ["Measure", "Value"],
        ["Workpaper", sc["workpaper_ref"]],
        ["Risks in register", ssum["total"]],
        ["Risks with linked procedures", ssum["with_procedures"]],
        ["Risks with evidence", ssum["with_evidence"]],
        ["Risks with procedures AND evidence (closed loop)", ssum["closed"]],
        ["Closure rate", f"{ssum['closure_rate'] * 100:.0f}%"],
        ["Covered without control deficiency", ssum["covered"]],
        ["Risks with ineffective controls / further procedures", ssum["deficiencies"]],
        ["Ineffective-control risks", ", ".join(ssum["deficiency_refs"]) or "none"],
        ["Coverage gaps", ssum["gaps"]],
        ["Gap risks", ", ".join(ssum["gap_refs"]) or "none"],
        ["Clean coverage rate", f"{ssum['clean_coverage_rate'] * 100:.0f}%"],
        ["Distinct evidence records", ssum["evidence_distinct"]],
        ["Evidence links across risks", ssum["evidence_total"]],
        ["Data classification", "Synthetic / non-production"],
    ]
    risk_rows: list[list[Any]] = [[
        "Risk", "Cycle", "Assertion", "Risk description", "Inherent risk", "Significant", "Fraud risk",
        "Linked procedures", "Procedure count", "Controls", "Effective controls", "Ineffective controls",
        "PBC links", "Exceptions", "Evidence count", "Evidence breakdown", "Status", "Gap", "Further procedures",
    ]]
    evidence_rows: list[list[Any]] = [["Risk", "Evidence ID", "Evidence sources"]]
    deficiency_rows: list[list[Any]] = [[
        "Risk", "Cycle", "Assertion", "Status", "Ineffective controls", "Further procedures",
        "PBC follow-ups", "Exceptions", "Evidence count",
    ]]
    for row in sc["rows"]:
        pbc_links = [
            f"{p['pbc_ref']}" + (f" -> {p['exception_ref']}" if p["exception_ref"] else
                                  (f" -> {p['follow_up_ref']}" if p["follow_up_ref"] else ""))
            for p in row["pbc_links"]
        ]
        risk_rows.append([
            row["risk_ref"], row["cycle"], row["assertion"], row["description"], row["inherent_risk"],
            "Yes" if row["significant"] else "No", "Yes" if row["fraud_risk"] else "No",
            ", ".join(row["linked_procedures"]) or "none", row["procedures_total"],
            ", ".join(c["control_ref"] for c in row["controls"]) or "none",
            ", ".join(row["effective_controls"]) or "none", ", ".join(row["ineffective_controls"]) or "none",
            "; ".join(pbc_links) or "none", ", ".join(row["exception_refs"]) or "none",
            row["evidence_count"],
            "; ".join(f"{k}: {v}" for k, v in sorted(row["evidence_breakdown"].items())) or "none",
            row["status"], "Yes" if row["gap"] else "No", " | ".join(row["further_procedures"]) or "",
        ])
        for ev in row["evidence_refs"]:
            evidence_rows.append([row["risk_ref"], ev["evidence_id"], ", ".join(ev["sources"])])
        if row["ineffective_controls"] or row["gap"]:
            deficiency_rows.append([
                row["risk_ref"], row["cycle"], row["assertion"], row["status"],
                ", ".join(row["ineffective_controls"]) or "none", " | ".join(row["further_procedures"]) or "none",
                "; ".join(pbc_links) or "none", ", ".join(row["exception_refs"]) or "none", row["evidence_count"],
            ])
    return [
        ("Summary", summary),
        ("Risk Coverage", risk_rows),
        ("Deficiencies & Gaps", deficiency_rows),
        ("Evidence Links", evidence_rows),
    ]


# ---------------------------------------------------------------------------
# PDF blocks
# ---------------------------------------------------------------------------
def _pack_pdf_blocks(pack: dict[str, Any]) -> list[tuple[str, Any]]:
    b: list[tuple[str, Any]] = []
    en = pack["engagement"]
    b.append(("title", "Partner Review Pack"))
    b.append(("subtitle", f"{en['client_name']} — year ended {en['year_end']} — {en['framework']} / {en['audit_standard']}"))
    b.append(("small", pack["boundary_note"]))
    b.append(("spacer", 4))
    b.append(("h1", "1. Executive Summary"))
    for item in pack["executive_summary"]:
        b.append(("bullet", item))
    op = pack["draft_opinion"]
    b.append(("h1", "2. Draft Opinion"))
    b.append(("h2", f"{op['type']} — DRAFT, NOT SIGNED"))
    b.append(("p", op["opinion_paragraph"]))
    b.append(("h2", op["basis_heading"]))
    b.append(("p", op["basis_paragraph"]))
    for point in op["basis_points"]:
        b.append(("bullet", point))
    b.append(("h2", "Key Audit Matters"))
    for kam in op["key_audit_matters"]:
        b.append(("p", f"{kam['matter']}: {kam['why']} Response: {kam['response']}"))
    b.append(("p", "Going concern: " + op["going_concern"]))
    b.append(("h1", "3. Scope and Basis"))
    sc = pack["scope"]
    b.append(("p", f"{sc['automation_level']}. Data classification: {sc['data_classification']}. "
                    f"{sc['documents']} source documents; {sc['workpapers']} workpapers; {sc['evidence_records']} evidence "
                    f"records; {sc['risks']} risks; {sc['exceptions']} exceptions."))
    mat = pack["materiality"]
    b.append(("h1", "4. Materiality"))
    b.append(("p", f"Overall materiality: USD {mat['overall']:,.0f} ({mat['benchmark_rate'] * 100:.1f}% of "
                    f"{mat['benchmark_name'].lower()} USD {mat['benchmark_amount']:,.0f})."))
    b.append(("p", f"Performance materiality: USD {mat['performance']:,.0f}; clearly trivial threshold: "
                    f"USD {mat['trivial']:,.0f}."))
    b.append(("p", mat["basis"]))
    kf = pack["key_figures"]
    b.append(("h1", "5. Key Financial Figures"))
    b.append(("p", f"Revenue USD {_r(kf['revenue'])}; gross profit USD {_r(kf['gross_profit'])}; operating profit "
                    f"USD {_r(kf['operating_profit'])}; profit for the year USD {_r(kf['profit_for_year'])}; total assets "
                    f"USD {_r(kf['total_assets'])}; total equity USD {_r(kf['total_equity'])}; cash USD {_r(kf['cash'])}."))
    b.append(("h1", "6. Workpapers"))
    for w in pack["workpapers"]:
        b.append(("bullet", f"{w['ref']} — {w['title']} [{w['status']}; confidence {w['confidence'] * 100:.0f}%]: "
                             f"{w['conclusion']}"))
    b.append(("h1", "7. Risk Register"))
    for r in pack["risk_register"]:
        b.append(("bullet", (f"{r['risk_ref']} — {r['cycle']} / {r['assertion']} ({r['inherent_risk']} inherent"
                              f"{', significant' if r['significant'] else ''}{', fraud risk' if r['fraud_risk'] else ''}): "
                              f"{r['description']} Linked workpapers: {', '.join(r['linked_procedures'])}.")))
    b.append(("h1", "8. Exceptions and Proposed Adjustments"))
    for ex in pack["exceptions"]:
        b.append(("h2", f"{ex['exception_ref']} — {ex['title']} (USD {ex['amount']:,.0f}; {ex['materiality_class']})"))
        b.append(("p", ex["description"]))
        b.append(("p", "Proposed adjustment: " + ex["proposed_adjustment"]))
    b.append(("h1", "9. Aggregate Misstatement Schedule"))
    agg = pack["aggregate_misstatement"]
    for line in agg["lines"]:
        b.append(("p", f"{line['exception_ref']}: profit overstatement USD {line['profit_overstatement']:,.0f}; "
                        f"asset overstatement USD {line['asset_overstatement']:,.0f}; liability understatement "
                        f"USD {-line['liability_overstatement']:,.0f}; disclosure impact: "
                        f"{line['disclosure_impact'] or 'none'}."))
    b.append(("p", f"Aggregate known profit overstatement USD {agg['profit_overstatement']:,.0f}; net asset overstatement "
                    f"USD {agg['assets_net_overstatement']:,.0f}; liabilities understated USD "
                    f"{agg['liabilities_net_understatement']:,.0f}; balance sheet identity difference USD "
                    f"{agg['balance_sheet_identity_difference']:,.2f}."))

    b.append(("h1", "10. Assurance Desks — PBC, Controls and Manual Journals"))
    pbc = pack.get("pbc_summary") or {}
    b.append(("p", (f"PBC desk: {pbc.get('total', 0)} requests approved; {pbc.get('agreed', 0)} agree to the TB/GL "
                    f"reference; {pbc.get('differences', 0)} differences — {pbc.get('exception_linked_differences', 0)} "
                    f"linked to exceptions and {len(pbc.get('scope_limitation_refs') or [])} scope limitation(s) "
                    f"({', '.join(pbc.get('scope_limitation_refs') or []) or 'none'}) carried to Reviewer RV-05 / WP-07. "
                    f"{pbc.get('messages', 0)} agent messages retained.")))
    for row in pbc.get("difference_rows") or []:
        sched = (f"USD {float(row['schedule_total']):,.0f}" if row["unit"] == "USD"
                 else f"{float(row['schedule_total']):,.0f} {row['unit']}")
        refbal = (f"USD {float(row['tb_balance']):,.0f}" if row["unit"] == "USD"
                  else f"{float(row['tb_balance']):,.0f} {row['unit']}")
        diff = (f"USD {float(row['difference']):,.0f}" if row["unit"] == "USD"
                else f"{float(row['difference']):,.0f} {row['unit']}")
        b.append(("bullet", (f"{row['pbc_ref']} — {row['title']}: schedule {sched} vs reference {refbal}; "
                              f"difference {diff}; {row['resolution']}.")))
    controls = pack.get("controls_summary") or {}
    b.append(("p", (f"Tests of controls: {controls.get('total', 0)} controls tested ({controls.get('effective', 0)} effective, "
                    f"{controls.get('ineffective', 0)} ineffective: {', '.join(controls.get('ineffective_refs') or []) or 'none'}); "
                    f"further procedures recorded for {controls.get('further_procedures', 0)} ineffective control(s); "
                    f"{controls.get('exceptions_total', 0)} control exceptions noted.")))
    for c in controls.get("ineffective_items") or []:
        b.append(("bullet", (f"{c['control_ref']} ({c['cycle']}) — {c['deficiency']} Further procedure: "
                              f"{c['further_procedure']}")))
    je = pack.get("je_summary") or {}
    b.append(("p", (f"Manual journal analytics: {je.get('flagged_entries', 0)} of {je.get('population', 0)} manual "
                    f"journals flagged ({je.get('total_hits', 0)} rule hits; {je.get('high_risk_entries', 0)} high-risk, "
                    f"{je.get('medium_risk_entries', 0)} medium-risk); linked to exceptions "
                    f"{', '.join(je.get('linked_exception_refs') or []) or 'none'}.")))
    for r in je.get("high_risk_items") or []:
        b.append(("bullet", (f"{r['entry_no']} — {r['journal_date']} {r['posted_by']} ref {r['reference']} "
                              f"USD {r['amount']:,.0f}; {r['hit_count']} rules ({', '.join(r['rules_hit'])}); "
                              f"exception {r['linked_exception_ref'] or 'none'}.")))

    b.append(("h1", "11. Coverage Scorecard"))
    sc = pack.get("coverage_scorecard") or {}
    ssum = sc.get("summary") or {}
    b.append(("p", (f"Risk-to-evidence closed loop: {ssum.get('closed', 0)}/{ssum.get('total', 0)} risks have both linked "
                    f"procedures and evidence (closure {ssum.get('closure_rate', 0) * 100:.0f}%); "
                    f"{ssum.get('covered', 0)} covered without a control deficiency; {ssum.get('deficiencies', 0)} with "
                    f"ineffective controls and further procedures ({', '.join(ssum.get('deficiency_refs') or []) or 'none'}); "
                    f"{ssum.get('gaps', 0)} coverage gap(s); {ssum.get('evidence_distinct', 0)} distinct evidence records.")))
    for r in sc.get("rows") or []:
        b.append(("bullet", (f"{r['risk_ref']} ({r['cycle']} / {r['assertion']}): controls "
                              f"{', '.join(c['control_ref'] for c in r['controls']) or 'none'} -> workpapers "
                              f"{', '.join(r['linked_procedures']) or 'none'} -> evidence {r['evidence_count']} -> "
                              f"{r['status']}.")))

    b.append(("h1", "12. Independent Review Agent Challenges"))
    rv = pack["reviewer"]
    b.append(("p", f"{rv['open_challenges']} open challenge(s); {rv['resolved_or_passed']} passed or resolved."))
    for n in rv["notes"]:
        b.append(("p", f"{n['id']} [{n['status']}] ({n['workpaper_ref']}) {n['challenge']} Response: {n['response']}"))
    for c in rv.get("checks", []):
        b.append(("bullet", f"Check — {c['name']}: {'PASS' if c['passed'] else 'OPEN'} — {c['detail']}"))

    b.append(("h1", "13. Management Letter (DRAFT — NOT SIGNED)"))
    ml = pack.get("management_letter") or {}
    b.append(("h2", ml.get("status", "DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION")))
    b.append(("p", ml.get("addressee", "")))
    b.append(("p", ml.get("subject", "")))
    b.append(("p", ml.get("intro", "")))
    b.append(("p", ("Summary: " + ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in (ml.get("summary") or {}).items())
                    + ".")))
    for rec in ml.get("recommendations") or []:
        b.append(("bullet", rec))

    b.append(("h1", "14. Open Items and Next Steps"))
    for item in pack["open_items"]:
        b.append(("bullet", item))
    for step in pack["next_steps"]:
        b.append(("bullet", step))
    b.append(("h1", "15. Partner Decision"))
    decision = pack.get("partner_decision")
    if decision:
        b.append(("p", f"Decision recorded: {decision['decision'].upper()} by {decision.get('partner_name', 'Engagement Partner')} "
                        f"at {decision.get('decided_at', '')}. Comment: {decision.get('comment', '') or 'none'}."))
    else:
        b.append(("p", "PENDING — no partner decision has been recorded. This draft is unsigned."))
    b.append(("h1", "16. Artifact Manifest"))
    artifacts = pack.get("artifact_manifest") or []
    if artifacts:
        for a in artifacts:
            b.append(("bullet", f"{a['kind']} — {a['filename']} ({a['size']} bytes)"))
    else:
        b.append(("p", "Artifacts are generated in the final stage."))
    method = pack.get("isa_methodology") or {}
    if method:
        ms = method.get("summary") or {}
        b.append(("h1", "17. ISA and IFRS Methodology Snapshot"))
        b.append(("p", "Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate."))
        b.append(("p", (f"ISA: {ms.get('addressed', 0)}/{ms.get('applicable', 0)} applicable standards mapped/addressed "
                        f"(incl. simulated, partial & considered); executed rate — performed only "
                        f"{float(ms.get('executed_rate', 0)) * 100:.1f}% ({ms.get('performed', 0)}/{ms.get('applicable', 0)}) "
                        f"({ms.get('performed', 0)} performed on synthetic data, {ms.get('simulated', 0)} simulated, "
                        f"{ms.get('considered', 0)} considered, {ms.get('partial', 0)} partial, "
                        f"{ms.get('not_performed', 0)} not performed, {ms.get('not_applicable', 0)} not applicable, "
                        f"{ms.get('unmapped', 0)} unmapped); {ms.get('workpapers_total', 0)} workpapers in the index; "
                        f"completion checklist {ms.get('completion_done', 0)}/{ms.get('completion_total', 0)}; partner "
                        f"sign-off pending.")))
        b.append(("p", (f"IFRS Accounting Standards and IFRIC/SIC interpretations (WP-22): {ms.get('ifrs_total', 0)} mapped — "
                        f"{ms.get('ifrs_compliant', 0)} compliant, {ms.get('ifrs_exceptions', 0)} primary exceptions (mandatory "
                        f"requirements not met: {', '.join(ms.get('ifrs_exception_standards') or []) or 'none'}: "
                        f"{', '.join(ms.get('ifrs_exception_refs') or []) or 'none'}), {ms.get('ifrs_consequential', 0)} "
                        f"consequential IAS 1.16 presentation non-compliance ({', '.join(ms.get('ifrs_consequential_standards') or []) or 'none'}), "
                        f"{ms.get('ifrs_enhancements', 0)} enhancement, {ms.get('ifrs_not_applicable', 0)} not applicable, "
                        f"{ms.get('ifrs_not_yet_effective', 0)} not yet effective, {ms.get('ifrs_unmapped', 0)} unmapped. "
                        + str(ms.get("ifrs_conclusion", "")))))
        b.append(("small", "The ISA and IFRS maps are demonstration checklists, not compliance certificates and not an "
                           "audit opinion; the draft statements carry exceptions and the system never signs a report."))
        prog = pack.get("audit_programme") or {}
        if prog:
            ps = prog.get("summary") or {}
            b.append(("p", (f"Audit programme and workflow: {ps.get('procedures_total', 0)} procedures across "
                            f"{ps.get('workpapers', 0)} workpapers — {ps.get('passed', 0)} passed, "
                            f"{ps.get('exception_noted', 0)} exception noted, {ps.get('scope_limitations', 0)} scope "
                            f"limitation, {ps.get('open_for_partner', 0)} open for partner; "
                            f"{ps.get('assertions_covered', 0)}/{ps.get('assertions_total', 0)} assertions covered; "
                            f"{ps.get('gates_total', 0)} quality gates ({ps.get('gates_cleared', 0)} cleared or cleared "
                            f"with exceptions, {ps.get('gates_attention', 0)} open for partner follow-up, "
                            f"{ps.get('gates_pending', 0)} pending the human partner). See Audit_Programme.xlsx.")))
    b.append(("small", "Synthetic demonstration only. Not a real audit report and not for distribution."))
    return b


def _management_letter_pdf_blocks(letter: dict[str, Any]) -> list[tuple[str, Any]]:
    en = letter["engagement"]
    b: list[tuple[str, Any]] = [
        ("title", letter["title"]),
        ("subtitle", f"{en['client_name']} — year ended {en['year_end']}"),
        ("p", letter["status"]),
        ("p", letter["addressee"]),
        ("p", "Subject: " + letter["subject"]),
        ("small", letter["boundary_note"]),
        ("p", letter["intro"]),
        ("h1", "1. Executive Summary"),
    ]
    summary = letter["summary"]
    for line in (
        f"Ineffective controls: {summary['ineffective_controls']}.",
        f"PBC differences: {summary['pbc_differences']} ({summary['pbc_scope_limitations']} scope limitation(s)).",
        f"Manual journals flagged: {summary['je_flagged_entries']} ({summary['je_high_risk_entries']} high-risk).",
        f"Coverage gaps: {summary['risk_coverage_gaps']}; risks with ineffective controls: {summary['risk_deficiencies']}.",
    ):
        b.append(("bullet", line))
    b.append(("h1", "2. Internal Control Deficiencies"))
    for c in letter["deficiencies"]:
        b.append(("h2", f"{c['control_ref']} — {c['cycle']} ({', '.join(c['risk_refs'])})"))
        b.append(("p", f"Deficiency: {c['deficiency']}"))
        b.append(("p", f"Further procedure: {c['further_procedure']} Reference: {c['workpaper_ref']}."))
    if not letter["deficiencies"]:
        b.append(("p", "No ineffective controls were identified."))
    b.append(("h1", "3. PBC Differences and Scope Limitations"))
    for r in letter["pbc_differences"]:
        unit = r["unit"]
        fmt = (lambda v: f"USD {float(v):,.0f}") if unit == "USD" else (lambda v: f"{float(v):,.0f} {unit}")
        b.append(("p", (f"{r['pbc_ref']} — {r['title']}: schedule {fmt(r['schedule_total'])} vs reference "
                        f"{fmt(r['tb_balance'])}; difference {fmt(r['difference'])}; {r['resolution']}.")))
    for item in letter.get("scope_limitations", []):
        unit = item["unit"]
        fmt = (lambda v: f"USD {float(v):,.0f}") if unit == "USD" else (lambda v: f"{float(v):,.0f} {unit}")
        b.append(("p", (f"Scope limitation {item['pbc_ref']}: {fmt(item['schedule_total'])} vs {fmt(item['tb_balance'])}; "
                        f"carried to Reviewer {item['follow_up_ref']} / WP-07; not a quantified misstatement.")))
    b.append(("h1", "4. Manual Journal Observations"))
    jo = letter["journal_observations"]
    b.append(("p", (f"{jo['flagged_entries']} of {jo['population']} manual journals flagged ({jo['total_hits']} rule hits; "
                    f"{jo['high_risk_entries']} high-risk); linked exceptions: {', '.join(jo['linked_exception_refs']) or 'none'}.")))
    for r in jo["high_risk_items"]:
        b.append(("bullet", (f"{r['entry_no']} — {r['journal_date']} {r['posted_by']} ref {r['reference']} "
                              f"USD {r['amount']:,.0f}; {r['hit_count']} rules ({', '.join(r['rules_hit'])}); "
                              f"exception {r['linked_exception_ref'] or 'none'}.")))
    b.append(("h1", "5. Risk Coverage Summary"))
    rc = letter["risk_coverage"]["summary"]
    b.append(("p", (f"{rc['closed']}/{rc['total']} risks have linked procedures and evidence (closure "
                    f"{rc['closure_rate'] * 100:.0f}%); {rc['deficiencies']} with ineffective controls and further "
                    f"procedures; {rc['gaps']} coverage gap(s); {rc['evidence_distinct']} distinct evidence records.")))
    b.append(("h1", "6. Recommendations"))
    for rec in letter["recommendations"]:
        b.append(("bullet", rec))
    b.append(("p", letter.get("management_response_note", "")))
    b.append(("h1", "7. Management Response Schedule"))
    for r in letter["response_items"]:
        b.append(("h2", f"{r['ref']} — {r['area']}"))
        b.append(("p", f"Observation: {r['observation']}"))
        b.append(("p", f"Recommendation: {r['recommendation']}"))
        b.append(("p", "Management response: ________________________________    Owner: ____________    Due: __________"))
    if letter.get("internal_follow_up"):
        b.append(("h1", "Internal Follow-up for the Engagement Team (DRAFT)"))
        for item in letter["internal_follow_up"]:
            b.append(("bullet", item))
    b.append(("h1", "8. Draft Sign-off (Not Signed)"))
    for line in letter["signoff"].split("\n"):
        b.append(("p", line))
    b.append(("small", letter["boundary_note"]))
    return b


def _report_pdf_blocks(pack: dict[str, Any]) -> list[tuple[str, Any]]:
    op = pack["draft_opinion"]
    en = pack.get("engagement") or {}
    year_label = op.get("year_end_long") or en.get("year_end", "")
    b: list[tuple[str, Any]] = [
        ("title", "Independent Auditor's Report"),
        ("subtitle", f"{en.get('client_name', '')} — year ended {year_label}"),
        ("subtitle", "DRAFT — FOR PARTNER REVIEW ONLY"),
        ("p", op["status"]),
        ("p", op["addressee"]),
        ("h1", "Opinion"),
        ("p", op["opinion_paragraph"]),
        ("h1", op["basis_heading"]),
        ("p", op["basis_paragraph"]),
    ]
    for point in op["basis_points"]:
        b.append(("bullet", point))
    b.append(("h1", "Key Audit Matters"))
    b.append(("p", "Key audit matters are those matters that, in our professional judgement, were of most significance in our "
                    "audit of the financial statements of the current period. These matters were addressed in the context of "
                    "our audit of the financial statements as a whole, and in forming our opinion thereon, and we do not "
                    "provide a separate opinion on these matters."))
    for kam in op["key_audit_matters"]:
        b.append(("h2", kam["matter"]))
        b.append(("p", f"Why it was significant: {kam['why']}"))
        b.append(("p", f"How it was addressed: {kam['response']}"))
    if op.get("going_concern_material_uncertainty"):
        b.append(("h1", "Material Uncertainty Related to Going Concern"))
        b.append(("p", op["going_concern"]))
    b.append(("h1", op.get("responsibilities_heading", "Responsibilities of Management and Those Charged with Governance")))
    for item in op.get("management_responsibilities", []):
        b.append(("bullet", item))
    b.append(("h1", op.get("auditor_responsibilities_heading", "Auditor's Responsibilities for the Audit of the Financial Statements")))
    for item in op.get("auditor_responsibilities", []):
        b.append(("bullet", item))
    if op.get("partner_responsibility"):
        b.append(("p", op["partner_responsibility"]))
    if op.get("other_matters"):
        b.append(("h1", "Other Matters"))
        for item in op["other_matters"]:
            b.append(("bullet", item))
    b.append(("h1", "Signature"))
    for line in op["signature_block"].split("\n"):
        b.append(("p", line))
    b.append(("small", "SYNTHETIC DEMONSTRATION — This document was generated by the Autonomous Audit Firm reference system. "
                        "It is not a signed audit report, has not been issued to any client and must not be relied upon."))
    return b


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
def _register(conn: sqlite3.Connection, engagement_id: int, kind: str, filename: str, path: Path) -> dict[str, Any]:
    ts = db.now_iso()
    cur = conn.execute(
        "INSERT INTO artifacts(engagement_id, kind, filename, filepath, size, created_at) VALUES(?,?,?,?,?,?)",
        (engagement_id, kind, filename, str(path), path.stat().st_size, ts),
    )
    artifact_id = int(cur.lastrowid)
    return {"id": artifact_id, "kind": kind, "filename": filename, "size": path.stat().st_size,
            "created_at": ts, "download_url": f"/api/artifacts/{artifact_id}/download"}


def _atomic_write_text(path: Path, text: str) -> None:
    """Write text to a same-directory temp file and atomically replace target."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _audit_log_payload(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    payload = {"engagement_id": engagement_id, "verification": db.verify_audit_log(conn, engagement_id),
               "entries": _log_rows(conn, engagement_id)}
    return _sanitize_value(payload, _engagement_display_map(conn, engagement_id))


def mark_audit_log_pending(conn: sqlite3.Connection, engagement_id: int, error: str | None = None, *,
                           commit: bool = True) -> None:
    """DB-only state: the downloadable Audit_Log.json needs to be refreshed."""
    conn.execute(
        "UPDATE artifacts SET refresh_pending=1, refresh_error=? WHERE engagement_id=? AND kind='audit_log'",
        (error[:500] if error else None, engagement_id),
    )
    if commit:
        conn.commit()


def refresh_audit_log_artifact(conn: sqlite3.Connection, engagement_id: int, *, commit: bool = True) -> None:
    """Rewrite Audit_Log.json atomically from the committed DB hash chain.

    The database is the single source of truth. On a write failure the DB pending
    flag/error is retained (refresh_pending=1, refresh_error=...) and the old file
    is left untouched (never partially overwritten); downloads/retries will retry
    the refresh and refuse to serve a pending snapshot if refresh still fails.
    """
    row = conn.execute(
        "SELECT id, filepath FROM artifacts WHERE engagement_id=? AND kind='audit_log' ORDER BY id DESC LIMIT 1",
        (engagement_id,),
    ).fetchone()
    if not row:
        return
    path = Path(row["filepath"])
    try:
        payload = _audit_log_payload(conn, engagement_id)
        _atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2))
        conn.execute(
            "UPDATE artifacts SET size=?, refresh_pending=0, refresh_error=NULL WHERE id=?",
            (path.stat().st_size, row["id"]),
        )
        if commit:
            conn.commit()
    except Exception as exc:
        try:
            conn.rollback()
        except Exception:
            pass
        try:
            mark_audit_log_pending(conn, engagement_id, str(exc), commit=True)
        except Exception:
            pass
        raise


def generate_artifacts(conn: sqlite3.Connection, engagement_id: int,
                       pack: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    if pack is None:
        from .reporting import build_review_pack
        pack = build_review_pack(conn, engagement_id, artifacts=[], stage="final")
    statements = build_financial_statements(conn, engagement_id)
    out_dir = artifact_dir(engagement_id)
    name_map = _engagement_display_map(conn, engagement_id)
    # Clean previous artifact folder and records so reruns do not accumulate stale files.
    if out_dir.exists():
        shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    conn.execute("DELETE FROM artifacts WHERE engagement_id=?", (engagement_id,))
    conn.commit()

    manifest: list[dict[str, Any]] = []

    # DOCX files
    review_docx = out_dir / "Partner_Review_Pack.docx"
    docgen.build_review_pack_docx(review_docx, pack, statements)
    _sanitize_zip_xml(review_docx, name_map)
    manifest.append(_register(conn, engagement_id, "partner_review_pack", review_docx.name, review_docx))

    report_docx = out_dir / "Audit_Report_Draft.docx"
    docgen.build_report_docx(report_docx, pack)
    _sanitize_zip_xml(report_docx, name_map)
    manifest.append(_register(conn, engagement_id, "draft_audit_report", report_docx.name, report_docx))

    management_letter = pack.get("management_letter") or {}
    ml_docx = out_dir / "Management_Letter_Draft.docx"
    docgen.build_management_letter_docx(ml_docx, management_letter)
    _sanitize_zip_xml(ml_docx, name_map)
    manifest.append(_register(conn, engagement_id, "management_letter", ml_docx.name, ml_docx))

    methodology = pack.get("isa_methodology") or isa.build_methodology(conn, engagement_id)

    strategy_docx = out_dir / "Audit_Strategy_Memorandum.docx"
    docgen.build_strategy_docx(strategy_docx, pack)
    _sanitize_zip_xml(strategy_docx, name_map)
    manifest.append(_register(conn, engagement_id, "audit_strategy_memorandum", strategy_docx.name, strategy_docx))

    completion_docx = out_dir / "Completion_Memorandum.docx"
    docgen.build_completion_docx(completion_docx, pack)
    _sanitize_zip_xml(completion_docx, name_map)
    manifest.append(_register(conn, engagement_id, "completion_memorandum", completion_docx.name, completion_docx))

    # PDF files
    review_pdf = out_dir / "Partner_Review_Pack.pdf"
    pdfwriter.write_pdf(review_pdf, _sanitize_value(_pack_pdf_blocks(pack), name_map),
                        footer="Partner Review Pack — Synthetic demonstration")
    manifest.append(_register(conn, engagement_id, "partner_review_pack", review_pdf.name, review_pdf))

    report_pdf = out_dir / "Audit_Report_Draft.pdf"
    pdfwriter.write_pdf(report_pdf, _sanitize_value(_report_pdf_blocks(pack), name_map),
                        footer="Draft Audit Report — Not signed — Synthetic demonstration")
    manifest.append(_register(conn, engagement_id, "draft_audit_report", report_pdf.name, report_pdf))

    ml_pdf = out_dir / "Management_Letter_Draft.pdf"
    pdfwriter.write_pdf(ml_pdf, _sanitize_value(_management_letter_pdf_blocks(management_letter), name_map),
                        footer="Management Letter — DRAFT — Not signed — Synthetic demonstration")
    manifest.append(_register(conn, engagement_id, "management_letter", ml_pdf.name, ml_pdf))

    # XLSX files
    wp_xlsx = out_dir / "Workpapers.xlsx"
    xlsx.write_xlsx(wp_xlsx, _sanitize_sheets(_workpaper_sheets(conn, engagement_id, pack, statements), name_map))
    manifest.append(_register(conn, engagement_id, "workpapers_workbook", wp_xlsx.name, wp_xlsx))

    fs_xlsx = out_dir / "Financial_Statements.xlsx"
    xlsx.write_xlsx(fs_xlsx, _sanitize_sheets(_statement_sheets(statements), name_map))
    manifest.append(_register(conn, engagement_id, "financial_statements_workbook", fs_xlsx.name, fs_xlsx))

    ann_xlsx = out_dir / "Audit_Annotations.xlsx"
    xlsx.write_xlsx(ann_xlsx, _sanitize_sheets(_audit_annotations_sheets(statements, pack), name_map))
    manifest.append(_register(conn, engagement_id, "audit_annotations_workbook", ann_xlsx.name, ann_xlsx))

    pbc_xlsx = out_dir / "PBC_Ledger.xlsx"
    xlsx.write_xlsx(pbc_xlsx, _sanitize_sheets(_pbc_sheets(conn, engagement_id), name_map))
    manifest.append(_register(conn, engagement_id, "pbc_ledger_workbook", pbc_xlsx.name, pbc_xlsx))

    controls_xlsx = out_dir / "Control_Testing.xlsx"
    xlsx.write_xlsx(controls_xlsx, _sanitize_sheets(_control_sheets(conn, engagement_id), name_map))
    manifest.append(_register(conn, engagement_id, "control_testing_workbook", controls_xlsx.name, controls_xlsx))

    je_xlsx = out_dir / "Journal_Entry_Analysis.xlsx"
    xlsx.write_xlsx(je_xlsx, _sanitize_sheets(_je_sheets(conn, engagement_id), name_map))
    manifest.append(_register(conn, engagement_id, "journal_entry_analysis_workbook", je_xlsx.name, je_xlsx))

    scorecard_xlsx = out_dir / "Coverage_Scorecard.xlsx"
    xlsx.write_xlsx(scorecard_xlsx, _sanitize_sheets(_scorecard_sheets(conn, engagement_id), name_map))
    manifest.append(_register(conn, engagement_id, "coverage_scorecard_workbook", scorecard_xlsx.name, scorecard_xlsx))

    isa_xlsx = out_dir / "ISA_Compliance_Matrix.xlsx"
    xlsx.write_xlsx(isa_xlsx, _sanitize_sheets(_isa_methodology_sheets(methodology), name_map))
    manifest.append(_register(conn, engagement_id, "isa_compliance_matrix_workbook", isa_xlsx.name, isa_xlsx))

    plan_xlsx = out_dir / "Audit_Plan_Matrix.xlsx"
    xlsx.write_xlsx(plan_xlsx, _sanitize_sheets(_audit_plan_sheets(methodology), name_map))
    manifest.append(_register(conn, engagement_id, "audit_plan_matrix_workbook", plan_xlsx.name, plan_xlsx))

    ifrs_data = methodology.get("ifrs_compliance") or {}
    if not ifrs_data:
        from . import ifrs as ifrs_mod
        ifrs_data = ifrs_mod.build_ifrs_compliance(conn, engagement_id)
    ifrs_xlsx = out_dir / "IFRS_Compliance_Checklist.xlsx"
    xlsx.write_xlsx(ifrs_xlsx, _sanitize_sheets(_ifrs_compliance_sheets(ifrs_data), name_map))
    manifest.append(_register(conn, engagement_id, "ifrs_compliance_checklist_workbook", ifrs_xlsx.name, ifrs_xlsx))

    # Planning and completion are deliberately separate models and separate workbooks.
    planning_data = pack.get("planning_checklists")
    completion_data = pack.get("completion_checklists")
    if not (planning_data and completion_data):
        library = checklists.build_checklists(conn, engagement_id)
        planning_data = planning_data or checklists.planning_view(library)
        completion_data = completion_data or checklists.completion_view(library)

    if "sampling_tools" not in planning_data:
        from . import sampling_tools as _sampling_tools
        planning_data = dict(planning_data)
        planning_data["sampling_tools"] = _sampling_tools.build_sampling_report(conn, engagement_id)
    plan_xlsx = out_dir / "Planning_Checklists.xlsx"
    xlsx.write_xlsx(plan_xlsx, _sanitize_sheets(_planning_checklist_sheets(planning_data), name_map))
    manifest.append(_register(conn, engagement_id, "planning_checklists_workbook", plan_xlsx.name, plan_xlsx))

    comp_xlsx = out_dir / "Completion_Checklists.xlsx"
    xlsx.write_xlsx(comp_xlsx, _sanitize_sheets(_completion_checklist_sheets(completion_data), name_map))
    manifest.append(_register(conn, engagement_id, "completion_checklists_workbook", comp_xlsx.name, comp_xlsx))

    qm_xlsx = out_dir / "Quality_Management_Compliance.xlsx"
    xlsx.write_xlsx(qm_xlsx, _sanitize_sheets(_quality_management_sheets(completion_data), name_map))
    manifest.append(_register(conn, engagement_id, "quality_management_compliance_workbook", qm_xlsx.name, qm_xlsx))

    disc_xlsx = out_dir / "IFRS_Disclosure_Checklist.xlsx"
    xlsx.write_xlsx(disc_xlsx, _sanitize_sheets(_ifrs_disclosure_sheets(completion_data), name_map))
    manifest.append(_register(conn, engagement_id, "ifrs_disclosure_checklist_workbook", disc_xlsx.name, disc_xlsx))

    supporting_data = pack.get("supporting_workpapers") or supporting_workpapers.build_supporting_workpapers(conn, engagement_id)
    sup_xlsx = out_dir / "Supporting_Workpapers.xlsx"
    xlsx.write_xlsx(sup_xlsx, _sanitize_sheets(_supporting_workpapers_sheets(supporting_data), name_map))
    manifest.append(_register(conn, engagement_id, "supporting_workpapers_workbook", sup_xlsx.name, sup_xlsx))

    programme_data = programme.build_programme(conn, engagement_id)
    prog_xlsx = out_dir / "Audit_Programme.xlsx"
    xlsx.write_xlsx(prog_xlsx, _sanitize_sheets(_programme_sheets(programme_data, isa.build_workpaper_index(conn, engagement_id)), name_map))
    manifest.append(_register(conn, engagement_id, "audit_programme_workbook", prog_xlsx.name, prog_xlsx))

    # Exceptions CSV
    exceptions = get_exceptions(conn, engagement_id)
    csv_path = out_dir / "Exceptions_Register.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["adjustment_ref", "exception_type", "severity", "title", "cycle", "assertion", "amount",
                         "materiality_class", "profit_overstatement", "asset_overstatement",
                         "liability_understatement", "disclosure_impact", "proposed_adjustment", "evidence_id",
                         "workpaper_ref", "status", "detected_by"])
        for ex in exceptions:
            impact = ex.get("fs_impact") or {}
            row = [ex["exception_ref"], ex["exception_type"], ex["severity"], ex["title"], ex["cycle"],
                   ex["assertion"], ex["amount"], ex.get("materiality_class", ""),
                   impact.get("profit", 0), impact.get("assets", 0),
                   -float(impact.get("liabilities", 0) or 0), impact.get("disclosure", ""),
                   ex["proposed_adjustment"], ex["evidence_id"], ex.get("workpaper_ref", ""),
                   ex["status"], ex["detected_by"]]
            writer.writerow([_sanitize_value(v, name_map) for v in row])
    manifest.append(_register(conn, engagement_id, "exceptions_register", csv_path.name, csv_path))

    # Audit log JSON (atomic write; DB record is the source of truth)
    log_path = out_dir / "Audit_Log.json"
    log_payload = _audit_log_payload(conn, engagement_id)
    _atomic_write_text(log_path, json.dumps(log_payload, ensure_ascii=False, indent=2))
    manifest.append(_register(conn, engagement_id, "audit_log", log_path.name, log_path))

    conn.commit()
    return manifest


def _isa_methodology_sheets(m: dict[str, Any]) -> list[tuple[str, list[list[Any]]]]:
    s = m.get("summary") or {}
    en = m.get("engagement") or {}
    summary = [
        ["Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate."],
        ["Measure", "Value"],
        ["Client", en.get("client_name", "")],
        ["Year end", en.get("year_end", "")],
        ["Framework", m.get("framework", "")],
        ["Jurisdiction profile", en.get("jurisdiction", "")],
        ["Audit standard", m.get("standard", "")],
        ["Data classification", m.get("data_classification", "")],
        ["Standards in methodology map", s.get("total", 0)],
        ["Mapped", s.get("mapped", 0)],
        ["Unmapped (applicable standards)", s.get("unmapped", 0)],
        ["Applicable standards", s.get("applicable", 0)],
        ["Execution — performed (synthetic data)", s.get("performed", 0)],
        ["Execution — simulated (synthetic data)", s.get("simulated", 0)],
        ["Execution — considered", s.get("considered", 0)],
        ["Execution — partial (limitation documented)", s.get("partial", 0)],
        ["Execution — not performed", s.get("not_performed", 0)],
        ["Execution — not applicable", s.get("not_applicable", 0)],
        ["Addressed (incl. simulated, partial & considered)", f"{s.get('addressed', 0)}/{s.get('applicable', 0)} ({float(s.get('addressed_rate', 0)) * 100:.0f}%)"],
        ["Executed rate — performed only (applicable standards)", f"{float(s.get('executed_rate', 0)) * 100:.1f}% ({s.get('performed', 0)}/{s.get('applicable', 0)})"],
        ["Workpapers", s.get("workpapers_total", 0)],
        ["Workpapers reviewed", s.get("workpapers_reviewed", 0)],
        ["Phases complete", f"{s.get('phases_complete', 0)}/{s.get('phases_total', 0)}"],
        ["Completion checklist", f"{s.get('completion_done', 0)}/{s.get('completion_total', 0)}"],
        ["Open review points for partner", s.get("open_review_points", 0)],
        ["IFRS standards and interpretations mapped (WP-22)", s.get("ifrs_total", 0)],
        ["IFRS compliant", s.get("ifrs_compliant", 0)],
        ["IFRS exception — mandatory requirement not met (primary)", s.get("ifrs_exceptions", 0)],
        ["IFRS consequential — IAS 1.16 presentation non-compliance (not a separate primary exception)", s.get("ifrs_consequential", 0)],
        ["IFRS enhancement — best-practice improvement", s.get("ifrs_enhancements", 0)],
        ["IFRS not applicable / not yet effective", f"{s.get('ifrs_not_applicable', 0)} / {s.get('ifrs_not_yet_effective', 0)}"],
        ["IFRS exception standards (primary)", ", ".join(s.get("ifrs_exception_standards") or []) or "none"],
        ["IFRS consequential standards", ", ".join(s.get("ifrs_consequential_standards") or []) or "none"],
        ["IFRS conclusion", s.get("ifrs_conclusion", "")],
        ["Partner sign-off", "Pending — human partner decision at L4 gate; system never signs"],
        ["Boundary", "Synthetic demonstration only — not an audit opinion, not a compliance certificate and not a real audit"],
    ]
    name_map = {w["ref"]: (w.get("display_name") or w["title"]) for w in m.get("workpaper_index", [])}
    isa_rows: list[list[Any]] = [["ISA", "Standard", "Phase", "Mapping", "Execution", "Execution label", "Key requirements",
                                  "How addressed in this engagement", "Workpapers", "Procedures", "Evidence links",
                                  "Honest limitation"]]
    for i in (m.get("isa_compliance") or {}).get("items", []):
        isa_rows.append([i["code"], i["title"], i["phase_label"], i["mapping_label"],
                         i["execution"], i["status_label"],
                         "; ".join(i["requirements"]), i["performed"],
                         "; ".join(name_map.get(w, w) for w in i["workpapers"]) or "—",
                         i["procedures"], i["evidence_links"], i["limitation"]])
    index_rows: list[list[Any]] = [["Workpaper file", "Phase", "ISA references",
                                   "IFRS references", "ISA requirements addressed", "Status",
                                   "Prepared by", "Prepared at", "Reviewed by", "Reviewed at", "Review status",
                                   "Partner sign-off", "Procedures", "Evidence"]]
    for w in m.get("workpaper_index", []):
        index_rows.append([w.get("display_name") or w["title"], w["phase_label"], ", ".join(w["isa_refs"]),
                           ", ".join(w.get("ifrs_refs") or []), " | ".join(w.get("isa_requirements") or []), w["status"],
                           w["prepared_by"], w["prepared_at"] or "", w["reviewed_by"] or "", w["reviewed_at"] or "",
                           w["review_status"], w["partner_signoff"], w["procedure_count"], w["evidence_count"]])
    signoff_rows: list[list[Any]] = [["Workpaper file", "Phase", "Prepared by", "Prepared at",
                                     "Reviewed by", "Reviewed at", "Review status", "Partner sign-off"]]
    for r in m.get("signoff_register", []):
        signoff_rows.append([r.get("display_name") or r["title"], r["phase_label"], r["prepared_by"],
                             r["prepared_at"] or "", r["reviewed_by"] or "", r["reviewed_at"] or "",
                             r["review_status"], r["partner_signoff"]])
    phase_rows: list[list[Any]] = [["Phase", "Objective", "Status", "Workpapers", "Procedures", "ISA references"]]
    for ph in m.get("phases", []):
        phase_rows.append([ph["label"], ph["objective"], ph["status"], ", ".join(ph["workpapers"]) or "—",
                           ph["procedures"], ", ".join(ph["isa_codes"])])
    return [("Summary", summary), ("ISA Map", isa_rows), ("Workpaper Index", index_rows),
            ("Sign-Off Register", signoff_rows), ("Phases", phase_rows)]


def _ifrs_compliance_sheets(ifrs_data: dict[str, Any]) -> list[tuple[str, list[list[Any]]]]:
    s = ifrs_data.get("summary") or {}
    summary = [
        ["Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate."],
        ["Measure", "Value"],
        ["Standard", ifrs_data.get("standard", "IFRS Accounting Standards")],
        ["Framework", ifrs_data.get("framework", "")],
        ["Workpaper", ifrs_data.get("workpaper_ref", "WP-22")],
        ["Data classification", ifrs_data.get("data_classification", "Synthetic / non-production")],
        ["Standards and interpretations mapped", s.get("total", 0)],
        ["Compliant", s.get("compliant", 0)],
        ["Exception — mandatory requirement not met (primary)", s.get("exceptions", 0)],
        ["Consequential — IAS 1.16 presentation non-compliance (not a separate primary exception)", s.get("consequential", 0)],
        ["Enhancement — best-practice improvement", s.get("enhancements", 0)],
        ["Not applicable", s.get("not_applicable", 0)],
        ["Not yet effective", s.get("not_yet_effective", 0)],
        ["In scope", s.get("in_scope", 0)],
        ["Unmapped (in-scope standards)", s.get("unmapped", 0)],
        ["Other gaps (no adjustment quantified)", s.get("disclosure_gap_count", 0)],
        ["Primary exception standards", ", ".join(s.get("exception_standards") or []) or "none"],
        ["Consequential standards", ", ".join(s.get("consequential_standards") or []) or "none"],
        ["Exception references (adjustment + disclosure-only)", ", ".join(s.get("exception_refs") or []) or "none"],
        ["Enhancement standards", ", ".join(s.get("enhancement_standards") or []) or "none"],
        ["Compliant standards", ", ".join(s.get("compliant_standards") or []) or "none"],
        ["Conclusion", s.get("conclusion", "")],
        ["Effect on opinion", s.get("opinion_impact", "")],
        ["Boundary", ifrs_data.get("boundary_note", "")],
    ]
    std_rows: list[list[Any]] = [["IFRS", "Standard", "Category", "Status", "Effective date",
                                  "Primary statements / notes", "Key requirements",
                                  "How addressed in the draft statements", "Adjustment refs (CJE/RJE)",
                                  "Disclosure-only refs", "Other gaps (no adjustment quantified)",
                                  "Workpapers", "Conclusion", "Honest limitation"]]
    for i in ifrs_data.get("items", []):
        std_rows.append([i["code"], i["title"], i["category"], i["status_label"], i.get("effective_date", ""),
                         "; ".join(i.get("statement_labels") or []), "; ".join(i.get("requirements") or []),
                         i.get("performed", ""), ", ".join(i.get("adjustment_refs") or []) or "—",
                         ", ".join(i.get("disclosure_refs") or []) or "—",
                         "; ".join(i.get("disclosure_gaps") or []) or "—",
                         ", ".join(i.get("workpapers") or []) or "—", i.get("conclusion", ""),
                         i.get("limitation", "")])
    stmt_rows: list[list[Any]] = [["Primary statement / note area", "Focus", "Standards mapped", "Standards",
                                    "Exceptions", "Exception standards", "Consequential", "Enhancement standards", "Conclusion"]]
    for st in ifrs_data.get("statement_map", []):
        stmt_rows.append([st["statement"], st["focus"], st.get("standards_count", 0),
                          ", ".join(st.get("standards") or []), ", ".join(st.get("exceptions") or []) or "—",
                          ", ".join(st.get("exception_standards") or []) or "—",
                          ", ".join(st.get("consequential") or []) or "—",
                          ", ".join(st.get("enhancement") or []) or "—", st.get("conclusion", "")])
    exc_rows: list[list[Any]] = [["IFRS", "Standard", "Status", "Exception refs", "Conclusion", "Limitation"]]
    for i in ifrs_data.get("exception_items", []):
        exc_rows.append([i["code"], i["title"], i["status_label"], ", ".join(i.get("exception_refs") or []) or "—",
                         i.get("conclusion", ""), i.get("limitation", "")])
    missing_rows: list[list[Any]] = [["IFRS", "Standard", "Status", "Effective date", "Rationale / limitation", "Workpapers"]]
    for i in ifrs_data.get("items", []):
        if i["status"] in ("not_applicable", "not_yet_effective"):
            missing_rows.append([i["code"], i["title"], i["status_label"], i.get("effective_date", ""),
                                 i.get("performed", ""), ", ".join(i.get("workpapers") or []) or "—"])
    return [("Summary", summary), ("IFRS Compliance", std_rows), ("Statement Map", stmt_rows),
            ("Exceptions & Enhancements", exc_rows), ("Scoped Out", missing_rows)]


def _checklist_item_rows(data: dict[str, Any]) -> list[list[Any]]:
    rows: list[list[Any]] = [["Pack", "Pack title", "Item ID", "Checklist item", "Guidance",
                              "ISA references", "IFRS references", "Workpapers", "Status", "Basis / result"]]
    for pack in data.get("packs", []):
        for it in pack.get("items", []):
            rows.append([
                pack["key"], pack["title"], it["id"], it["title"], it["guidance"],
                "; ".join(it.get("isa") or []), "; ".join(it.get("ifrs") or []),
                ", ".join(it.get("workpapers") or []) or "—", it["status_label"], it["basis"],
            ])
    return rows


def _strength_rows(data: dict[str, Any]) -> list[list[Any]]:
    rows: list[list[Any]] = [["Safeguard ID", "Deterministic safeguard", "How it strengthens the file", "Evidence"]]
    for st in data.get("strengthening", []):
        rows.append([st["id"], st["title"], st["detail"], st["evidence"]])
    return rows


def _boundary_rows(data: dict[str, Any]) -> list[list[Any]]:
    return [
        ["Boundary and design notes"],
        [data.get("boundary_note", "")],
        ["Planning and completion are separate first-class models: planning is not bundled with completion."],
        ["This workbook contains neutral methodology notes written for the synthetic demonstration."],
        ["Status legend: Addressed (synthetic) / Partial — limitation noted / Exception noted / Not performed — gap / Not applicable / Open for partner."],
    ]


def _summary_rows(data: dict[str, Any], label: str, extra: list[list[Any]] | None = None) -> list[list[Any]]:
    s = data.get("summary") or {}
    en = data.get("engagement") or {}
    rows: list[list[Any]] = [
        ["Synthetic demonstration only — internal methodology checklists; not a quality management certificate, not an audit opinion and not a compliance certificate."],
        ["Scope", label],
        ["Measure", "Value"],
        ["Client", en.get("client_name", "")],
        ["Year end", en.get("year_end", "")],
        ["Framework", en.get("framework", "")],
        ["Jurisdiction profile", en.get("jurisdiction", "")],
        ["Checklist packs", s.get("packs", 0)],
        ["Checklist items", s.get("items", 0)],
        ["Addressed (synthetic)", s.get("addressed", 0)],
        ["Partial — limitation noted", s.get("partial", 0)],
        ["Exception noted", s.get("exception", 0)],
        ["Not performed — gap", s.get("not_performed", 0)],
        ["Not applicable", s.get("not_applicable", 0)],
        ["Open for partner", s.get("open_for_partner", 0)],
        ["Gaps open (partial / exception / not performed / open for partner)", s.get("gaps_open", 0)],
    ]
    rows.extend(extra or [])
    rows.append(["Boundary", data.get("boundary_note", "")])
    return rows


def _planning_checklist_sheets(data: dict[str, Any]) -> list[tuple[str, list[list[Any]]]]:
    s = data.get("summary") or {}
    summary = _summary_rows(data, "Planning checklists — separate from completion", [
        ["Workpapers mapped to functional series", s.get("workpapers_mapped", 0)],
        ["Workpapers unmapped", s.get("workpapers_unmapped", 0)],
        ["Functional series", s.get("series", 0)],
        ["Scope note", data.get("scope_note", "")],
    ])
    framework_rows: list[list[Any]] = [["Series", "Title", "Description", "Workpapers", "Count"]]
    for ser in (data.get("framework") or {}).get("series", []):
        framework_rows.append([ser["key"], ser["title"], ser["description"],
                               ", ".join(w["ref"] for w in ser["workpapers"]), ser["count"]])
    sheets: list[tuple[str, list[list[Any]]]] = [
        ("Summary", summary), ("Planning Checklists", _checklist_item_rows(data)),
        ("Workpaper Framework", framework_rows), ("Strengthening", _strength_rows(data)),
    ]
    st = data.get("sampling_tools") or {}
    mus = st.get("mus") or {}
    if mus:
        srows: list[list[Any]] = [
            ["Sampling tools — MUS and random selection using the engagement's system-generated seed (persisted); pure Python implementation; selection only, not an audit opinion."],
            ["Measure", "Value"],
            ["Method", (st.get("methodology") or {}).get("title", "Monetary-unit sampling (systematic, two strata)")],
            ["Population", st.get("population", {}).get("dataset", "")],
            ["Population items", str(mus.get("population_count", 0))],
            ["Population book value (USD)", f"{float(mus.get('population_book_value', 0)):,.2f}"],
            ["Requested sample size", str(mus.get("sample_size_requested", 0))],
            ["System-generated random start (seed)", str(mus.get("seed", ""))],
            ["Selection interval (USD)", f"{float(mus.get('interval', 0)):,.2f}"],
            ["First monetary unit (USD)", f"{float(mus.get('first_monetary_unit', 0)):,.2f}"],
            ["100% stratum items", str(mus.get("certainty_count", 0))],
            ["Sampled stratum items", str(mus.get("sampled_count", 0))],
            ["Total selected items", str(mus.get("selected_count", 0))],
            ["Selected book value (USD)", f"{float(mus.get('selected_book_value', 0)):,.2f}"],
            ["Value coverage %", f"{float(mus.get('coverage_pct', 0)):.2f}%"],
            ["Random selection (seeded SHA-256 ranking)", f"{st.get('random_selection', {}).get('selected_count', 0)} of {st.get('random_selection', {}).get('population_count', 0)} items, seed {st.get('random_selection', {}).get('seed', '')}"],
            [],
            ["Stratum", "Item", "Reference", "Description", "Posted by", "Amount (USD)", "Selection basis"],
        ]
        for it in (mus.get("certainty_stratum") or []) + (mus.get("sampled_stratum") or []):
            basis = it.get("selection", "")
            if it.get("cumulative_monetary_units"):
                basis += f"; cumulative {it.get('cumulative_monetary_units'):,.2f} vs target {it.get('target_at_selection'):,.2f}"
            srows.append([it.get("stratum", ""), it.get("id", ""), it.get("reference", ""), it.get("description", ""),
                          it.get("posted_by", ""), f"{float(it.get('amount', 0)):,.2f}", basis])
        srows.append([])
        srows.append(["Methodology steps"])
        for i, step in enumerate((st.get("methodology") or {}).get("steps") or [], start=1):
            srows.append([i, step])
        srows.append([])
        srows.append(["Randomly selected items (same seed)"])
        srows.append(["Rank", "Item", "Amount (USD)", "Ranking hash"])
        for it in (st.get("random_selection") or {}).get("selected") or []:
            srows.append([str(it.get("selection_rank", "")), it.get("id", ""), f"{float(it.get('amount', 0)):,.2f}", it.get("ranking_hash", "")])
        attr = st.get("attribute_sampling") or {}
        if attr:
            srows.append([])
            srows.append(["Attribute sampling plans (binomial)", attr.get("note", "")])
            srows.append(["Confidence", "Tolerable deviation", "Expected deviations", "Sample size", "Basis"])
            for pl in attr.get("plans") or []:
                srows.append([f"{float(pl.get('confidence', 0)) * 100:.0f}%",
                              f"{float(pl.get('tolerable_deviation', 0)) * 100:.0f}%",
                              str(pl.get("expected_deviations", 0)), str(pl.get("sample_size", 0)), pl.get("basis", "")])
        sheets.append(("Sampling Tools", srows))
    sheets.append(("Boundary", _boundary_rows(data)))
    return sheets


def _completion_checklist_sheets(data: dict[str, Any]) -> list[tuple[str, list[list[Any]]]]:
    s = data.get("summary") or {}
    summary = _summary_rows(data, "Completion checklists — separate from planning", [
        ["IFRS disclosure checklist items", s.get("disclosure_items", 0)],
        ["IFRS disclosure checklist exceptions", s.get("disclosure_exceptions", 0)],
        ["IFRS disclosure checklist partial", s.get("disclosure_partial", 0)],
        ["IFRS disclosure checklist not applicable", s.get("disclosure_not_applicable", 0)],
        ["Related workbook", "IFRS_Disclosure_Checklist.xlsx; Quality_Management_Compliance.xlsx"],
        ["Scope note", data.get("scope_note", "")],
    ])
    return [("Summary", summary), ("Completion Checklists", _checklist_item_rows(data)),
            ("Strengthening", _strength_rows(data)), ("Boundary", _boundary_rows(data))]


def _quality_management_sheets(data: dict[str, Any]) -> list[tuple[str, list[list[Any]]]]:
    s = data.get("summary") or {}
    en = data.get("engagement") or {}
    qpack = next((p for p in data.get("packs", []) if p["key"] == "quality"), None) or {"items": []}
    epack = next((p for p in data.get("packs", []) if p["key"] == "eqcr"), None) or {"items": []}
    summary = [
        ["Synthetic demonstration only — internal quality-management mapping; not a quality management certificate and not a compliance certification."],
        ["Measure", "Value"],
        ["Client", en.get("client_name", "")],
        ["Framework", en.get("framework", "")],
        ["Quality management checklist items", len(qpack.get("items", []))],
        ["EQCR checklist items", len(epack.get("items", []))],
        ["Completion checklist items overall", s.get("items", 0)],
        ["Checklist gaps (partial / not performed / open for partner / exception)",
         (s.get("partial", 0) + s.get("not_performed", 0) + s.get("open_for_partner", 0) + s.get("exception", 0))],
        ["Firm-wide manual simulated", "No — single-engagement demonstration; human partner and firm procedures remain outside the system."],
        ["Boundary", data.get("boundary_note", "")],
    ]
    qrows: list[list[Any]] = [["Item ID", "Quality management component", "Guidance", "ISA / ISQM references",
                                "Workpapers", "Status", "Basis / result"]]
    for it in qpack.get("items", []):
        qrows.append([it["id"], it["title"], it["guidance"], "; ".join(it.get("isa") or []),
                      ", ".join(it.get("workpapers") or []) or "—", it["status_label"], it["basis"]])
    erows: list[list[Any]] = [["Item ID", "EQCR checklist item", "Guidance", "ISA / ISQM references",
                                "Workpapers", "Status", "Basis / result"]]
    for it in epack.get("items", []):
        erows.append([it["id"], it["title"], it["guidance"], "; ".join(it.get("isa") or []),
                      ", ".join(it.get("workpapers") or []) or "—", it["status_label"], it["basis"]])
    srows: list[list[Any]] = [["Safeguard ID", "Deterministic safeguard", "How it strengthens the file", "Evidence"]]
    for st in data.get("strengthening", []):
        srows.append([st["id"], st["title"], st["detail"], st["evidence"]])
    return [("Summary", summary), ("Quality Management", qrows), ("EQCR", erows), ("Strengthening", srows)]


def _ifrs_disclosure_sheets(data: dict[str, Any]) -> list[tuple[str, list[list[Any]]]]:
    dc = data.get("disclosure_checklist") or {}
    s = dc.get("summary") or {}
    ov = data.get("ifrs_overview") or {}
    summary = [
        ["Synthetic demonstration only — internal IFRS disclosure checklist; not an audit opinion and not an IFRS compliance certificate."],
        ["Measure", "Value"],
        ["Disclosure checklist items", len(dc.get("items", []))],
        ["Addressed (synthetic)", s.get("addressed", 0)],
        ["Partial — limitation noted", s.get("partial", 0)],
        ["Exception noted", s.get("exception", 0)],
        ["Not performed — gap", s.get("not_performed", 0)],
        ["Not applicable", s.get("not_applicable", 0)],
        ["Open for partner", s.get("open_for_partner", 0)],
        ["Status legend", "Exception = mandatory disclosure missing or measurement gap; Partial = limitation in the note; add refs to the IFRS Compliance Checklist."],
        ["Related IFRS checklist", (f"IFRS_Compliance_Checklist.xlsx ({ov.get('total', 0)} standards and interpretations; "
                                     f"{ov.get('compliant', 0)} compliant / {ov.get('primary_exception', 0)} primary exception / "
                                     f"{ov.get('consequential', 0)} consequential IAS 1.16 / {ov.get('enhancement', 0)} enhancement / "
                                     f"{ov.get('not_applicable', 0)} N/A / {ov.get('not_yet_effective', 0)} not yet effective).")],
        ["IFRS checklist disclosure / unquantified gaps", ov.get('disclosure_gap_count', 0)],
        ["Boundary", data.get("boundary_note", "")],
    ]
    rows: list[list[Any]] = [["Item ID", "Statement / note area", "Disclosure requirement", "Note reference",
                               "IFRS reference", "Status", "Basis / result"]]
    for it in dc.get("items", []):
        rows.append([it["id"], it["area"], it["requirement"], it["note"], it["ifrs"], it["status_label"], it["basis"]])
    gaps: list[list[Any]] = [["Item ID", "Area", "IFRS reference", "Status", "Gap / exception"]]
    for it in dc.get("items", []):
        if it["status"] in ("exception", "partial", "not_performed", "open_for_partner"):
            gaps.append([it["id"], it["area"], it["ifrs"], it["status_label"], it["basis"]])
    return [("Summary", summary), ("Disclosure Checklist", rows), ("Exceptions & Gaps", gaps)]


def _supporting_workpapers_sheets(data: dict[str, Any]) -> list[tuple[str, list[list[Any]]]]:
    s = data.get("summary") or {}
    en = data.get("engagement") or {}
    summary_rows: list[list[Any]] = [
        ["Synthetic demonstration supporting workpapers — auditor-prepared schedules closing planning and completion gaps; not real audit evidence, not an audit opinion, not a quality-management certificate."],
        ["Client", en.get("client_name", "")], ["Year end", en.get("year_end", "")],
        ["Framework", en.get("framework", "")], ["Jurisdiction profile", en.get("jurisdiction", "")],
        ["Total supporting workpapers", s.get("total", 0)], ["Addressed (synthetic)", s.get("addressed", 0)],
        ["Partial — limitation noted", s.get("partial", 0)], ["Exception noted", s.get("exception", 0)],
        ["Supporting evidence records linked", s.get("evidence_records", 0)],
        ["Supporting workpapers with linked evidence", s.get("evidence_linked_workpapers", 0)],
        ["Boundary", data.get("boundary_note", "")],
        [], ["Workpaper file (standard file naming)", "Title", "Phase", "Status", "Linked workpapers", "Evidence refs", "Conclusion"],
    ]
    for w in data.get("workpapers", []):
        summary_rows.append([w["workpaper"], w["title"], w["phase"], w["status"],
                             ", ".join(w.get("linked_workpapers") or []), w.get("evidence_count", 0), w["conclusion"]])
    sheets: list[tuple[str, list[list[Any]]]] = [("Summary", summary_rows)]
    short_names = {
        "Independence, conflicts and non-audit services": "Independence & non-audit",
        "Planning discussion and fraud scenarios": "Planning & fraud scenarios",
        "ITGC": "ITGC",
        "Accounting estimates": "Accounting estimates",
        "Going Concern": "Going Concern",
        "Consultation and differences of opinion": "Consultation & differences",
        "File assembly and retention": "File assembly & retention",
        "Final analytical review": "Final analytical review",
        "Cash flow workings": "Cash flow workings",
        "Lease liabilities and IBR": "Lease liabilities & IBR",
        "Related party checklist": "Related party checklist",
        "Tax reconciliation and compliance": "Tax reconciliation",
        "Intangible valuation and ownership": "Intangible valuation",
        "External confirmations": "External confirmations",
        "Prepayments and operating expense support": "Prepayments & expense support",
        "Materiality and risk assessment": "Materiality & risk assessment",
    }
    for w in data.get("workpapers", []):
        rows: list[list[Any]] = [
            [w["workpaper"]],
            ["Phase", w["phase"], "Status", w["status"]],
            ["Linked workpapers", ", ".join(w.get("linked_workpapers") or [])],
            ["Summary", w["summary"]],
        ]
        if w.get("finding"):
            rows.append(["Finding", w["finding"]])
        rows.append([])
        for tbl in w.get("tables", []):
            rows.append([tbl["title"]])
            rows.append(list(tbl["columns"]))
            for r in tbl.get("rows", []):
                rows.append(list(r))
            rows.append([])
        if w.get("evidence"):
            rows.append(["Evidence chain (synthetic source records)"])
            rows.append(["Evidence ID", "Source document", "Locator", "Excerpt", "SHA-256", "Assertion"])
            for ev in w["evidence"]:
                rows.append([ev.get("evidence_id"), ev.get("filename"), ev.get("locator"), ev.get("excerpt"),
                             ev.get("sha256", ""), ev.get("assertion", "")])
            rows.append([])
        rows.append(["Prepared by", w.get("prepared_by", "")])
        rows.append(["Reviewed by", w.get("reviewed_by", "")])
        rows.append(["Prepared at", w.get("prepared_at", "")])
        rows.append(["Reviewed at", w.get("reviewed_at") or ""])
        rows.append(["Conclusion", w["conclusion"]])
        rows.append(["Boundary", w.get("boundary", "")])
        sheets.append((short_names.get(w.get("name", ""), (w.get("name", "") or w.get("workpaper", ""))[:31]), rows))
    sheets.append(("Boundary", _boundary_rows(data)))
    return sheets


def _programme_sheets(prog: dict[str, Any], wp_index: list[dict[str, Any]] | None = None) -> list[tuple[str, list[list[Any]]]]:
    s = prog.get("summary") or {}
    en = prog.get("engagement") or {}
    summary: list[list[Any]] = [
        ["Measure", "Value"],
        ["Client", en.get("client_name", "")],
        ["Year end", en.get("year_end", "")],
        ["Standard", prog.get("standard", "")],
        ["Workpapers with procedures", s.get("workpapers_with_procedures", 0)],
        ["Procedures", s.get("procedures_total", 0)],
        ["Passed", s.get("passed", 0)],
        ["Exception noted", s.get("exception_noted", 0)],
        ["Scope limitation", s.get("scope_limitations", 0)],
        ["Open for partner", s.get("open_for_partner", 0)],
        ["Assertions covered", f"{s.get('assertions_covered', 0)}/{s.get('assertions_total', 0)}"],
        ["Risks covered", f"{s.get('risks_covered', 0)}/{s.get('risks_total', 0)}"],
        ["Workflow stages", s.get("workflow_stages", 0)],
        ["Stages completed", s.get("stages_completed", 0)],
        ["Quality gates", s.get("gates_total", 0)],
        ["Gates cleared / cleared with exceptions", s.get("gates_cleared", 0)],
        ["Gates open for partner follow-up", s.get("gates_attention", 0)],
        ["Gates pending human partner", s.get("gates_pending", 0)],
        ["Review notes passed / open", f"{s.get('review_notes_passed', 0)} / {s.get('review_notes_open', 0)}"],
        ["Reviewer checks passed", f"{s.get('review_checks_passed', 0)}/{s.get('review_checks_total', 0)}"],
        ["RACI activities", s.get("raci_activities", 0)],
        ["Boundary", prog.get("boundary_note", "")],
    ]
    overview: list[list[Any]] = [["Procedure type", "Count"]]
    overview += [[t["type"], t["count"]] for t in s.get("types", [])]
    overview += [["", ""], ["Outcome", "Count"]]
    overview += [[o["label"], o["count"]] for o in s.get("outcomes", [])]
    overview += [["", ""], ["Phase", "Procedures", "Exception noted", "Workpapers"]]
    wp_name_map = {w["ref"]: (w.get("display_name") or w["title"]) for w in (wp_index or [])}
    overview += [[p["phase"], p["procedures"], p["exceptions"],
                  ", ".join(wp_name_map.get(x, x) for x in p["workpapers"])] for p in s.get("phases", [])]

    proc_rows: list[list[Any]] = [["Procedure ref", "Workpaper", "Phase", "Procedure", "Type", "Assertions",
                                   "Risks", "ISA", "Purpose", "Population", "Selection", "Result", "Outcome",
                                   "Evidence", "Conclusion"]]
    for p in prog.get("procedures", []):
        proc_rows.append([
            p.get("display_ref") or p["ref"], p.get("wp_display") or wp_name_map.get(p["wp"], p["wp"]),
            p["phase"], p["title"], p["type"],
            "; ".join(p["assertions"]), ", ".join(p["risks"]), ", ".join(p["isa"]), p["purpose"],
            p["population"], p["selection"], p["result"], p["outcome_label"], "; ".join(p["evidence"]),
            p["conclusion"],
        ])

    assertion_rows: list[list[Any]] = [["Assertion", "Procedures", "Risks", "Risk refs", "Exceptions",
                                        "Exception refs", "Coverage", "Key procedures"]]
    for a in prog.get("assertion_matrix", []):
        assertion_rows.append([
            a["assertion"], a["procedures"], a["risks"], ", ".join(a["risk_refs"]), a["exceptions"],
            ", ".join(a["exception_refs"]) or "—", a["coverage"], ", ".join(a["key_procedures"]),
        ])

    wf_rows: list[list[Any]] = [["No", "Stage", "Phase", "Objective", "Owner", "Reviewer", "Status", "Gate", "ISA",
                                 "Workpapers", "Procedures", "Inputs", "Outputs"]]
    for w in prog.get("workflow", []):
        wf_rows.append([
            w["no"], w["label"], w["phase"], w["objective"], w["owner"], w["reviewer"], w["status"],
            w["gate"] or "—", ", ".join(w["isa"]), ", ".join(w["wp"]) or "—", w["procedures"],
            "; ".join(w["inputs"]), "; ".join(w["outputs"]),
        ])

    gate_rows: list[list[Any]] = [["Gate", "No", "Label", "After stage", "Owner", "Criteria", "Status", "Evidence"]]
    for g in prog.get("gates", []):
        gate_rows.append([g["key"], g["no"], g["label"], g["after_stage"], g["owner"], "; ".join(g["criteria"]),
                          g["status"], "; ".join(g["evidence"])])

    raci_rows: list[list[Any]] = [["Activity", "Engagement Partner", "Audit Manager Agent", "Fieldwork Agent",
                                   "Financial Reporting Agent", "Independent Review Agent (EQCR)", "System"]]
    for r in prog.get("raci", []):
        raci_rows.append([r["activity"], r["partner"], r["manager"], r["senior"], r["specialist"], r["reviewer"],
                          r["system"]])

    role_rows: list[list[Any]] = [["Role", "Type", "Responsibility", "Scope"]]
    for r in prog.get("roles", []):
        role_rows.append([r["role"], r["type"], r["responsibility"], "; ".join(r["scope"])])

    loop_rows: list[list[Any]] = [["Step", "Stage", "Description", "Output"]]
    for r in prog.get("review_loop", []):
        loop_rows.append([r["step"], r["stage"], r["description"], r["output"]])

    isa_rows: list[list[Any]] = [["Workpaper file", "Phase", "ISA references",
                                  "ISA requirements addressed", "Compliance status"]]
    for w in (wp_index or []):
        isa_rows.append([w.get("display_name", ""), w.get("phase_label", ""),
                         ", ".join(w.get("isa_refs") or []), " | ".join(w.get("isa_requirements") or []),
                         w.get("isa_compliance", "")])
    return [("Summary", summary), ("Programme Overview", overview), ("Audit Programme", proc_rows),
            ("Assertion Coverage", assertion_rows), ("Workflow", wf_rows), ("Quality Gates", gate_rows),
            ("RACI", raci_rows), ("Roles", role_rows), ("Review Loop", loop_rows),
            ("ISA Compliance by WP", isa_rows)]


def _audit_plan_sheets(m: dict[str, Any]) -> list[tuple[str, list[list[Any]]]]:
    name_map = {w["ref"]: (w.get("display_name") or w["title"]) for w in m.get("workpaper_index", [])}
    matrix: list[list[Any]] = [["Risk", "Cycle", "Assertion", "Inherent risk", "Significant", "Fraud risk", "Controls",
                                "Effective controls", "Ineffective controls", "Planned response", "Workpapers",
                                "Evidence links", "Exceptions", "Coverage status"]]
    procedure_rows: list[list[Any]] = [["Risk", "Workpaper file", "Workpaper title", "Status", "Procedures"]]
    for r in m.get("plan_matrix", []):
        matrix.append([r["risk_ref"], r["cycle"], r["assertion"], r["inherent_risk"], r["significant"], r["fraud_risk"],
                       "; ".join(f"{c['control_ref']} ({c['conclusion']})" for c in r.get("controls", [])),
                       ", ".join(r.get("effective_controls", [])) or "—", ", ".join(r.get("ineffective_controls", [])) or "—",
                       r["planned_response"], "; ".join(name_map.get(w["ref"], w["ref"]) for w in r.get("workpapers", [])),
                       r.get("evidence_count", 0), ", ".join(e.get("exception_ref", "") for e in r.get("exceptions", [])),
                       r.get("status", "")])
        for w in r.get("workpapers", []):
            procedure_rows.append([r["risk_ref"], name_map.get(w["ref"], w["ref"]), w["title"], w["status"],
                                   w.get("procedure_count", 0)])
    sampling_rows: list[list[Any]] = [["Population", "Selection", "Sample", "Exceptions", "Result"]]
    for g in (m.get("sampling") or {}).get("groups", []):
        sampling_rows.append([g["label"] + " — " + g["population"], g["selection"], g["sample"], g["exceptions"], g["result"]])
    completion_rows: list[list[Any]] = [["Completion item", "Done", "Detail"]]
    for i in (m.get("completion") or {}).get("items", []):
        completion_rows.append([i["label"], bool(i["done"]), i["detail"]])
    boundary = [["Note", m.get("boundary_note", "")],
                ["Sampling principle", (m.get("sampling") or {}).get("principle", "")],
                ["Sign-off statement", (m.get("completion") or {}).get("signoff_statement", "")]]
    return [("Risk Response Matrix", matrix), ("Procedures by Risk", procedure_rows),
            ("Sampling & Testing", sampling_rows), ("Completion Checklist", completion_rows), ("Boundaries", boundary)]
