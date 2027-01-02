# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""DOCX generation for the Partner Review Pack and draft audit report."""
from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

NAVY = RGBColor(0x12, 0x1E, 0x36)
GOLD = RGBColor(0xB4, 0x7D, 0x0A)
MUTED = RGBColor(0x55, 0x60, 0x75)


_CJK_FONT_RE = re.compile(r'[\u2e80-\u9fff\uf900-\ufaff\uac00-\ud7af\u3040-\u30ff]')


def _strip_east_asian_fonts(name: str, xml: str) -> str:
    """Remove CJK font names from the python-docx default template parts.

    All deliverables are English-only.  The default python-docx template ships
    East-Asian font-table entries (e.g. MS Mincho, SimSun) which are not visible
    content but would leave CJK characters inside the DOCX package.
    """
    if name == "word/fontTable.xml":
        return re.sub(
            r'<w:font\b[^>]*>.*?</w:font>',
            lambda m: "" if _CJK_FONT_RE.search(m.group(0)) else m.group(0),
            xml, flags=re.S,
        )
    if name == "word/theme/theme1.xml":
        return re.sub(
            r'<a:font\b[^>]*/>',
            lambda m: "" if _CJK_FONT_RE.search(m.group(0)) else m.group(0),
            xml,
        )
    return xml


def _save_doc(doc: Document, path: Path) -> None:
    """Save a DOCX and strip East-Asian template font entries (English-only output)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    try:
        with zipfile.ZipFile(path) as zin:
            items = [(info, zin.read(info.filename)) for info in zin.infolist()]
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zout:
            for info, data in items:
                if info.filename in ("word/fontTable.xml", "word/theme/theme1.xml"):
                    text = data.decode("utf-8")
                    data = _strip_east_asian_fonts(info.filename, text).encode("utf-8")
                zout.writestr(info.filename, data)
    except Exception:
        # Font-table cleanup must never fail document generation.
        pass


def _r(value: float) -> str:
    return f"{float(value):,.0f}"


def _money(value: float) -> str:
    return f"USD {float(value):,.0f}"


def _qty(value: Any, unit: str = "USD") -> str:
    if unit == "USD":
        return _money(value)
    if unit == "employees":
        n = float(value)
        return f"{n:,.0f} {'employee' if abs(n - 1.0) < 0.01 else 'employees'}"
    return f"{float(value):,.0f} {unit}"


def _shade(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def _base_document(title: str, subtitle: str = "") -> Document:
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Inches(0.65)
    sec.bottom_margin = Inches(0.65)
    sec.left_margin = Inches(0.7)
    sec.right_margin = Inches(0.7)
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(9.5)
    normal.paragraph_format.space_after = Pt(4)
    for name, size, color in (("Heading 1", 15, NAVY), ("Heading 2", 12, NAVY), ("Heading 3", 10.5, GOLD)):
        try:
            st = styles[name]
            st.font.name = "Calibri"
            st.font.size = Pt(size)
            st.font.bold = True
            st.font.color.rgb = color
        except KeyError:
            pass
    p = doc.add_paragraph()
    run = p.add_run(title)
    run.bold = True
    run.font.size = Pt(19)
    run.font.color.rgb = NAVY
    p.paragraph_format.space_after = Pt(2)
    if subtitle:
        p2 = doc.add_paragraph()
        r2 = p2.add_run(subtitle)
        r2.font.size = Pt(10)
        r2.font.color.rgb = GOLD
        r2.bold = True
        p2.paragraph_format.space_after = Pt(6)
    return doc


def _para(doc: Document, text: str, *, size: float = 9.5, bold: bool = False,
          italic: bool = False, color: RGBColor | None = None, align: Any = None) -> Any:
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color:
        run.font.color.rgb = color
    if align is not None:
        p.alignment = align
    return p


def _bullet(doc: Document, text: str, size: float = 9.3) -> None:
    p = doc.add_paragraph(style="List Bullet")
    run = p.add_run(text)
    run.font.size = Pt(size)
    p.paragraph_format.space_after = Pt(2)


def _add_table(doc: Document, headers: list[str], rows: list[list[Any]], *, font_size: float = 7.6,
               widths: list[float] | None = None, header_fill: str = "14213D") -> Any:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.autofit = widths is None
    hdr = table.rows[0].cells
    for i, header in enumerate(headers):
        hdr[i].text = ""
        para = hdr[i].paragraphs[0]
        run = para.add_run(str(header))
        run.bold = True
        run.font.size = Pt(font_size)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        _shade(hdr[i], header_fill)
        if widths:
            hdr[i].width = Inches(widths[i])
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            text = "" if value is None else str(value)
            cells[i].text = ""
            para = cells[i].paragraphs[0]
            para.paragraph_format.space_after = Pt(0)
            run = para.add_run(text)
            run.font.size = Pt(font_size)
            if widths and i < len(widths):
                cells[i].width = Inches(widths[i])
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def _review_pack_docx(path: Path, pack: dict[str, Any], statements: dict[str, Any]) -> None:
    doc = _base_document("Partner Review Pack", "Autonomous Audit Firm — Partner Command Center")
    _para(doc, pack["boundary_note"], size=8.5, italic=True, color=MUTED)
    _para(doc, f"Client: {pack['engagement']['client_name']}   |   Year end: {pack['engagement']['year_end']}   |   "
               f"Framework: {pack['engagement']['framework']}   |   Generated: {pack['generated_at']}",
          size=8.5, color=MUTED)
    _para(doc, f"Engagement status at pack generation: {pack['engagement']['status']}", size=8.5, bold=True)

    doc.add_heading("1. Executive Summary", level=1)
    for item in pack["executive_summary"]:
        _bullet(doc, item)

    doc.add_heading("2. Draft Opinion", level=1)
    op = pack["draft_opinion"]
    _para(doc, f"{op['type']} — DRAFT, NOT SIGNED", size=11, bold=True, color=NAVY)
    _para(doc, op["opinion_paragraph"])
    doc.add_heading(op["basis_heading"], level=2)
    _para(doc, op["basis_paragraph"])
    for point in op["basis_points"]:
        _bullet(doc, point)
    _para(doc, "Key Audit Matters", size=10, bold=True, color=NAVY)
    _add_table(doc, ["Matter", "Why significant", "Audit response"],
               [[k["matter"], k["why"], k["response"]] for k in op["key_audit_matters"]],
               widths=[1.4, 2.6, 3.0])
    _para(doc, "Going concern: " + op["going_concern"], size=8.8)
    scope = op.get("scope_limitation") or {}
    if scope.get("present"):
        _para(doc, "Scope limitation assessment (ISA 705): " + scope.get("isa_705_conclusion", ""), size=8.8)

    doc.add_heading("3. Scope and Basis", level=1)
    scope = pack["scope"]
    _add_table(doc, ["Item", "Detail"], [
        ["Client", pack["engagement"]["client_name"]],
        ["Framework / standards", f"{pack['engagement']['framework']} / {pack['engagement']['audit_standard']}"],
        ["Data classification", scope["data_classification"]],
        ["Automation level", scope["automation_level"]],
        ["Source documents", f"{scope['documents']} registered files, SHA-256 hashed on intake"],
        ["Workpapers", f"{scope['workpapers']} workpapers, {scope['evidence_records']} evidence records"],
        ["Risks", f"{scope['risks']} risks assessed"],
        ["Exceptions", f"{scope['exceptions']} exceptions detected"],
    ], widths=[1.7, 5.3], font_size=8.2)

    doc.add_heading("4. Materiality", level=1)
    mat = pack["materiality"]
    _add_table(doc, ["Threshold", "Basis", "Amount"], [
        ["Overall materiality", f"{mat['benchmark_rate'] * 100:.1f}% of {mat['benchmark_name'].lower()} "
                                f"({_money(mat['benchmark_amount'])})", _money(mat["overall"])],
        ["Performance materiality", f"{mat['performance_rate'] * 100:.0f}% of overall materiality", _money(mat["performance"])],
        ["Clearly trivial threshold", f"{mat['trivial_rate'] * 100:.0f}% of overall materiality", _money(mat["trivial"])],
    ], widths=[1.7, 3.5, 1.8], font_size=8.2)
    _para(doc, mat["basis"], size=8.5, italic=True, color=MUTED)

    doc.add_heading("5. Key Financial Figures (Draft Financial Statements)", level=1)
    kf = pack["key_figures"]
    _add_table(doc, ["Measure", "USD"], [
        ["Revenue", _r(kf["revenue"])], ["Gross profit", _r(kf["gross_profit"])],
        ["Operating profit", _r(kf["operating_profit"])], ["Profit before tax", _r(kf["profit_before_tax"])],
        ["Profit for the year", _r(kf["profit_for_year"])], ["Total assets", _r(kf["total_assets"])],
        ["Total equity", _r(kf["total_equity"])], ["Cash and cash equivalents", _r(kf["cash"])],
        ["Net cash from operating activities", _r(kf["net_cash_operating"])],
    ], widths=[3.5, 3.5], font_size=8.2)

    doc.add_heading("6. Workpapers", level=1)
    _add_table(doc, ["Workpaper file", "Cycle", "Status", "Conf.", "Evidence", "Conclusion"], [
        [w.get("display_name") or w["title"], w["cycle"], w["status"], f"{w['confidence'] * 100:.0f}%",
         w["exception_refs"] and ", ".join(w["exception_refs"]) or "—", w["conclusion"]]
        for w in pack["workpapers"]
    ], widths=[2.05, 0.85, 0.95, 0.4, 0.6, 1.75], font_size=6.9)

    doc.add_heading("7. Risk Register", level=1)
    _add_table(doc, ["Ref", "Cycle", "Assertion", "Risk description", "Inherent", "Sig.", "Fraud", "WP"], [
        [r["risk_ref"], r["cycle"], r["assertion"], r["description"], r["inherent_risk"],
         "Yes" if r["significant"] else "No", "Yes" if r["fraud_risk"] else "No", ", ".join(r["linked_procedures"])]
        for r in pack["risk_register"]
    ], widths=[0.35, 0.95, 0.85, 2.35, 0.7, 0.35, 0.45, 0.5], font_size=7.0)

    doc.add_heading("8. Exceptions and Proposed Adjustments", level=1)
    _add_table(doc, ["Ref", "Title", "Amount USD", "Materiality class", "Assertion", "Proposed adjustment"], [
        [e["exception_ref"], e["title"], _r(e["amount"]), e["materiality_class"], e["assertion"], e["proposed_adjustment"]]
        for e in pack["exceptions"]
    ], widths=[0.4, 1.2, 0.55, 0.95, 0.85, 2.4], font_size=7.0)

    doc.add_heading("9. Aggregate Misstatement Schedule", level=1)
    agg = pack["aggregate_misstatement"]
    _add_table(doc, ["Exception", "Amount USD", "Profit overstatement", "Asset overstatement",
                     "Liability understatement", "Disclosure impact"], [
        [line["exception_ref"], _r(line["amount"]), _r(line["profit_overstatement"]),
         _r(line["asset_overstatement"]), _r(-line["liability_overstatement"]), line["disclosure_impact"] or "—"]
        for line in agg["lines"]
    ], widths=[0.6, 0.7, 0.8, 0.75, 0.85, 1.8], font_size=7.1)
    _para(doc, (f"Aggregate known profit overstatement: USD {agg['profit_overstatement']:,.0f}. "
                f"Net asset overstatement: USD {agg['assets_net_overstatement']:,.0f}. "
                f"Liabilities understated: USD {agg['liabilities_net_understatement']:,.0f}. "
                f"Balance sheet identity difference: USD {agg['balance_sheet_identity_difference']:,.2f} "
                f"({'holds' if agg['identity_holds'] else 'DOES NOT HOLD'})."), size=8.8, bold=True)

    doc.add_heading("10. Assurance Desks — PBC, Controls and Manual Journals", level=1)
    pbc = pack.get("pbc_summary") or {}
    _para(doc, (f"PBC desk: {pbc.get('total', 0)} requests approved; {pbc.get('agreed', 0)} agree to the TB/GL "
                f"reference; {pbc.get('differences', 0)} differences — {pbc.get('exception_linked_differences', 0)} "
                f"linked to exceptions and {len(pbc.get('scope_limitation_refs') or [])} scope limitation(s) "
                f"({', '.join(pbc.get('scope_limitation_refs') or []) or 'none'}) carried to Reviewer RV-05 and the payroll workpaper. "
                f"{pbc.get('messages', 0)} agent messages retained."), size=8.7, bold=True)
    if pbc.get("difference_rows"):
        _add_table(doc, ["PBC", "Title", "Schedule", "Reference", "Difference", "Resolution"], [
            [r["pbc_ref"], r["title"], _qty(r["schedule_total"], r["unit"]),
             _qty(r["tb_balance"], r["unit"]),
             ("—" if r["unit"] != "USD" else _qty(r["difference"], r["unit"])),
             r["resolution"]]
            for r in pbc["difference_rows"]
        ], widths=[0.45, 1.35, 0.85, 0.85, 0.75, 2.35], font_size=6.9)
    controls = pack.get("controls_summary") or {}
    _para(doc, (f"Tests of controls: {controls.get('total', 0)} controls tested ({controls.get('effective', 0)} effective, "
                f"{controls.get('ineffective', 0)} ineffective: {', '.join(controls.get('ineffective_refs') or []) or 'none'}); "
                f"further procedures recorded for {controls.get('further_procedures', 0)} ineffective control(s); "
                f"{controls.get('exceptions_total', 0)} control exceptions noted."), size=8.7, bold=True)
    if controls.get("ineffective_items"):
        _add_table(doc, ["Control", "Cycle", "Risk", "Deficiency", "Further procedure", "Exceptions"], [
            [c["control_ref"], c["cycle"], ", ".join(c["risk_refs"]), c["deficiency"], c["further_procedure"],
             ", ".join(c["linked_exception_refs"]) or "—"]
            for c in controls["ineffective_items"]
        ], widths=[0.5, 0.9, 0.45, 2.15, 2.15, 0.55], font_size=6.9)
    je = pack.get("je_summary") or {}
    _para(doc, (f"Manual journal analytics: {je.get('flagged_entries', 0)} of {je.get('population', 0)} manual "
                f"journals flagged ({je.get('total_hits', 0)} rule hits; {je.get('high_risk_entries', 0)} high-risk, "
                f"{je.get('medium_risk_entries', 0)} medium-risk); linked to exceptions "
                f"{', '.join(je.get('linked_exception_refs') or []) or 'none'}."), size=8.7, bold=True)
    if je.get("high_risk_items"):
        _add_table(doc, ["Entry", "Date", "Posted by", "Reference", "Amount USD", "Hits", "Rules", "Exception"], [
            [r["entry_no"], r["journal_date"], r["posted_by"], r["reference"], _r(r["amount"]),
             r["hit_count"], ", ".join(r["rules_hit"]), r["linked_exception_ref"] or "—"]
            for r in je["high_risk_items"]
        ], widths=[0.65, 0.65, 0.55, 0.75, 0.7, 0.35, 1.5, 0.55], font_size=6.9)

    doc.add_heading("11. Coverage Scorecard", level=1)
    sc = pack.get("coverage_scorecard") or {}
    ssum = sc.get("summary") or {}
    _para(doc, (f"Risk-to-evidence closed loop: {ssum.get('closed', 0)}/{ssum.get('total', 0)} risks have both linked "
                f"procedures and evidence (closure {ssum.get('closure_rate', 0) * 100:.0f}%); "
                f"{ssum.get('covered', 0)} covered without a control deficiency; {ssum.get('deficiencies', 0)} with "
                f"ineffective controls and further procedures ({', '.join(ssum.get('deficiency_refs') or []) or 'none'}); "
                f"{ssum.get('gaps', 0)} coverage gap(s); {ssum.get('evidence_distinct', 0)} distinct evidence records "
                f"support the risk register."), size=8.7, bold=True)
    if sc.get("rows"):
        _add_table(doc, ["Risk", "Cycle / assertion", "Controls", "WPs", "Evidence", "Exceptions", "Status"], [
            [r["risk_ref"], f"{r['cycle']} / {r['assertion']}",
             ", ".join(c["control_ref"] for c in r["controls"]) or "—",
             ", ".join(r["linked_procedures"]) or "—", r["evidence_count"],
             ", ".join(r["exception_refs"]) or "—", r["status"]]
            for r in sc["rows"]
        ], widths=[0.4, 1.25, 0.95, 0.95, 0.5, 0.85, 1.5], font_size=6.9)

    doc.add_heading("12. Independent Review Agent Challenges", level=1)
    rv = pack["reviewer"]
    _para(doc, f"{rv['open_challenges']} open challenge(s); {rv['resolved_or_passed']} passed or resolved.", size=8.8, bold=True)
    _add_table(doc, ["ID", "WP", "Status", "Challenge", "Reviewer response"], [
        [n["id"], n["workpaper_ref"], n["status"], n["challenge"], n["response"]] for n in rv["notes"]
    ], widths=[0.45, 0.55, 0.55, 2.7, 2.1], font_size=7.1)
    _add_table(doc, ["Review check", "Result", "Detail"], [
        [c["name"], "Passed" if c["passed"] else "Open", c["detail"]] for c in rv["checks"]
    ], widths=[1.6, 0.55, 4.65], font_size=7.0)

    doc.add_heading("13. Management Letter (DRAFT — NOT SIGNED)", level=1)
    ml = pack.get("management_letter") or {}
    _para(doc, ml.get("status", "DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION"), size=8.8, bold=True, color=GOLD)
    _para(doc, ml.get("addressee", ""), size=8.6, bold=True)
    _para(doc, ml.get("subject", ""), size=8.4, italic=True, color=MUTED)
    _para(doc, ml.get("intro", ""), size=8.4)
    _para(doc, ("Summary: " + ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in (ml.get("summary") or {}).items())
                + "."), size=8.2, bold=True)
    if ml.get("recommendations"):
        _para(doc, "Recommendations", size=9, bold=True, color=NAVY)
        for rec in ml["recommendations"]:
            _bullet(doc, rec, size=8.2)
    if ml.get("response_items"):
        _para(doc, "Management response schedule (blank — to be completed by management)", size=9, bold=True, color=NAVY)
        _add_table(doc, ["Ref", "Area", "Observation", "Recommendation", "Management response", "Owner", "Due"], [
            [r["ref"], r["area"], r["observation"], r["recommendation"], "", "", ""] for r in ml["response_items"]
        ], widths=[0.45, 0.75, 1.5, 1.5, 1.25, 0.6, 0.55], font_size=6.7)
    _para(doc, "The complete draft management letter is available as Management_Letter_Draft.docx / .pdf. "
               "It is a draft, is not signed and requires partner and management follow-up.", size=8, italic=True, color=MUTED)

    doc.add_heading("14. Open Items and Next Steps", level=1)
    if pack["open_items"]:
        for item in pack["open_items"]:
            _bullet(doc, item)
    for step in pack["next_steps"]:
        _bullet(doc, step)

    doc.add_heading("15. Partner Decision", level=1)
    decision = pack.get("partner_decision")
    if decision:
        _para(doc, f"Decision recorded: {decision['decision'].upper()} by {decision.get('partner_name', 'Engagement Partner')} "
                   f"at {decision.get('decided_at', '')}.", bold=True)
        if decision.get("comment"):
            _para(doc, f"Partner comment: {decision['comment']}")
    else:
        _para(doc, "PENDING — no partner decision has been recorded. The report remains a draft and unsigned.", bold=True)
    _para(doc, "This pack is a synthetic demonstration and does not constitute a real audit sign-off.", size=8, italic=True, color=MUTED)

    doc.add_heading("16. Artifact Manifest", level=1)
    artifacts = pack.get("artifact_manifest") or []
    if artifacts:
        _add_table(doc, ["Kind", "Filename", "Size (bytes)"],
                   [[a["kind"], a["filename"], a["size"]] for a in artifacts], widths=[1.6, 3.6, 1.0], font_size=7.6)
    else:
        _para(doc, "Artifacts are generated in the final stage.", size=8.5, italic=True)

    _isa_sections_docx(doc, pack.get("isa_methodology") or {})
    _programme_section_docx(doc, pack.get("audit_programme") or {})
    _fsli_section_docx(doc, pack.get("workpapers") or [])
    _planning_checklists_section_docx(doc, pack.get("planning_checklists") or {})
    _completion_checklists_section_docx(doc, pack.get("completion_checklists") or {})
    _supporting_workpapers_section_docx(doc, pack.get("supporting_workpapers") or {})

    path.parent.mkdir(parents=True, exist_ok=True)
    _save_doc(doc, path)


def _programme_section_docx(doc: Document, prog: dict[str, Any]) -> None:
    """Section 20 of the Partner Review Pack: audit programme, workflow and quality gates."""
    if not prog:
        return
    s = prog.get("summary") or {}
    doc.add_heading("20. Audit Programme, Workflow and Quality Gates", level=1)
    _para(doc, (
        f"Procedures: {s.get('procedures_total', 0)} across {s.get('workpapers_with_procedures', 0)} workpapers — "
        f"{s.get('passed', 0)} passed, {s.get('exception_noted', 0)} exception noted, "
        f"{s.get('scope_limitations', 0)} scope limitation, {s.get('open_for_partner', 0)} open for partner. "
        f"Assertions covered {s.get('assertions_covered', 0)}/{s.get('assertions_total', 0)}; risks covered "
        f"{s.get('risks_covered', 0)}/{s.get('risks_total', 0)}. Workflow: {s.get('workflow_stages', 0)} stages, "
        f"{s.get('gates_total', 0)} quality gates ({s.get('gates_cleared', 0)} cleared or cleared with exceptions, "
        f"{s.get('gates_attention', 0)} open for partner follow-up, {s.get('gates_pending', 0)} pending the human "
        f"partner). Review loop: {s.get('review_notes_passed', 0)} passed / {s.get('review_notes_open', 0)} open."),
        size=8.6, bold=True)
    _para(doc, "Workflow stages", size=9.2, bold=True, color=NAVY)
    _add_table(doc, ["#", "Stage", "Owner", "Status", "Gate", "Workpapers", "Procedures"],
               [[w["no"], w["label"], w["owner"], w["status"], w["gate"] or "—", ", ".join(w["wp"]) or "—", w["procedures"]]
                for w in prog.get("workflow", [])],
               widths=[0.25, 1.25, 1.25, 0.85, 0.35, 1.75, 0.55], font_size=6.4)
    _para(doc, "Quality gates", size=9.2, bold=True, color=NAVY)
    _add_table(doc, ["Gate", "Label", "Owner", "Status", "Criteria"],
               [[g["key"], g["label"], g["owner"], g["status"], "; ".join(g["criteria"])] for g in prog.get("gates", [])],
               widths=[0.4, 1.3, 1.05, 1.05, 2.6], font_size=6.4)
    _para(doc, "Roles and review loop", size=9.2, bold=True, color=NAVY)
    _add_table(doc, ["Role", "Type", "Responsibility"],
               [[r["role"], r["type"], r["responsibility"]] for r in prog.get("roles", [])],
               widths=[1.15, 0.95, 4.3], font_size=6.4)
    _add_table(doc, ["Step", "Stage", "Output"],
               [[r["step"], r["stage"], r["output"]] for r in prog.get("review_loop", [])],
               widths=[0.35, 1.05, 5.0], font_size=6.4)
    _para(doc, str(prog.get("boundary_note", "")), size=7.8, italic=True, color=MUTED)


def _fsli_section_docx(doc: Document, workpapers: list[dict[str, Any]]) -> None:
    """Section 21: FSLI lead schedules, analytical review and disclosure review."""
    fsli_wps = [w for w in workpapers if w.get("fsli")]
    if not fsli_wps:
        return
    doc.add_heading("21. FSLI Workpapers — Lead Schedules, Analytical Review and Disclosure", level=1)
    _para(doc, ("Each financial statement line item (FSLI) has its own workpaper; profit or loss items and statement of "
                "financial position items are never combined. FSLI workpapers follow the order: lead schedule (unaudited, "
                "audit adjustments split into debit and credit, audited, prior year, variance), long-form analytical "
                "review narrative and procedures, disclosure and presentation, then detailed work performed. Audit "
                "adjustments are proposed CJE (client journal entry, persuaded by the auditor) or RJE (reclassification, "
                "statement of financial position to statement of financial position, no effect on retained earnings); the "
                "draft statements do not yet reflect them. Debit-balance lines (Dr): audited = unaudited + debit - credit. "
                "Credit-balance lines (Cr): audited = unaudited + credit - debit."),
          size=8.4, bold=True)
    for w in fsli_wps:
        f = w["fsli"]
        _para(doc, f"{w.get('display_name') or w.get('title', '')} — {f.get('statement_type', '')} FSLI: {f['fsli']}",
              size=9.2, bold=True, color=NAVY)
        _para(doc, f.get("basis", ""), size=7.8, italic=True, color=MUTED)
        lead_rows = []
        memo_parts = []
        for r in f.get("lead", []):
            for a in r.get("adjustments", []):
                memo_parts.append(f"{r['item']}: {a['ref']} {a['side']} {a['amount']:,.0f}"
                                  + (f" — {a['memo']}" if a.get("memo") else ""))
            lead_rows.append([
                r["item"], r.get("balance", ""), _r(r["unaudited"]), _r(r["debit_total"]), _r(r["credit_total"]),
                _r(r["audited"]),
                _r(r["prior"]) if r.get("prior") is not None else "—",
                (f"{r['variance']:+,.0f}" if r.get("variance") is not None else "—"),
                (f"{r['variance_pct'] * 100:+.1f}%" if r.get("variance_pct") is not None else "—"),
            ])
        _add_table(doc, ["Line item", "Dr/Cr", "Unaudited", "Debit", "Credit", "Audited", "Prior year", "Variance", "Var %"],
                   lead_rows, widths=[1.25, 0.32, 0.72, 0.62, 0.62, 0.72, 0.72, 0.65, 0.45], font_size=6.4)
        if memo_parts:
            _para(doc, "Adjustment detail: " + "; ".join(memo_parts) + ".", size=7.4, color=MUTED)
        _para(doc, "Analytical review", size=8.4, bold=True, color=NAVY)
        for para in f.get("narratives", []):
            _para(doc, para.get("heading", ""), size=8.0, bold=True, color=NAVY)
            _para(doc, para.get("text", ""), size=8.0)
        _para(doc, "Analytical procedures summary", size=8.0, bold=True, color=MUTED)
        _add_table(doc, ["Procedure", "Expectation", "Actual (audited)", "Variance", "Threshold", "Conclusion"],
                   [[a["test"], a["expectation"], a["actual"], a["variance"], a["threshold"], a["conclusion"]]
                    for a in f.get("analytics", [])],
                   widths=[0.95, 1.15, 1.45, 0.7, 0.7, 1.15], font_size=6.4)
        _para(doc, "Disclosure and presentation", size=8.4, bold=True, color=NAVY)
        _add_table(doc, ["IFRS disclosure / presentation requirement", "Status"],
                   [[d["requirement"], d["status"]] for d in f.get("disclosure", [])],
                   widths=[4.5, 1.6], font_size=6.6)


def _checklist_pack_table_docx(doc: Document, packs: list[dict[str, Any]]) -> None:
    rows = []
    for pack in packs:
        ps = pack.get("summary") or {}
        rows.append([pack.get("title", ""), pack.get("phase", ""), ps.get("items", 0), ps.get("addressed", 0),
                     ps.get("partial", 0), ps.get("exception", 0), ps.get("not_performed", 0),
                     ps.get("not_applicable", 0), ps.get("open_for_partner", 0)])
    _add_table(doc, ["Pack", "Phase", "Items", "Addressed", "Partial", "Exception", "Not performed", "N/A",
                     "Open for partner"], rows, widths=[1.45, 1.05, 0.4, 0.52, 0.45, 0.55, 0.62, 0.38, 0.62], font_size=6.8)


def _planning_checklists_section_docx(doc: Document, pc: dict[str, Any]) -> None:
    """Section 22 of the Partner Review Pack: planning checklists (separate from completion)."""
    if not pc:
        return
    s = pc.get("summary") or {}
    doc.add_heading("22. Planning Checklists", level=1)
    _para(doc, pc.get("boundary_note", ""), size=8.4, bold=True, color=GOLD)
    _para(doc, (f"Planning is a separate first-class model, not bundled with completion. {s.get('packs', 0)} planning "
                f"packs, {s.get('items', 0)} checklist items: {s.get('addressed', 0)} addressed (synthetic), "
                f"{s.get('partial', 0)} partial, {s.get('exception', 0)} exception, {s.get('not_performed', 0)} not "
                f"performed, {s.get('not_applicable', 0)} not applicable, {s.get('open_for_partner', 0)} open for "
                f"partner. Workpaper framework: {s.get('series', 0)} neutral functional series covering "
                f"{s.get('workpapers_mapped', 0)} working papers ({s.get('workpapers_unmapped', 0)} unmapped)."),
          size=8.6, bold=True)
    _checklist_pack_table_docx(doc, pc.get("packs", []))
    _para(doc, "The Planning_Checklists.xlsx workbook carries the item-level detail, the workpaper framework and the "
               "strengthening register. Items marked not performed are manual-only steps surfaced honestly as gaps "
               "rather than implied by a blank form.", size=7.8, italic=True, color=MUTED)


def _completion_checklists_section_docx(doc: Document, cc: dict[str, Any]) -> None:
    """Section 23 of the Partner Review Pack: completion, EQCR, quality management and disclosure checklists."""
    if not cc:
        return
    s = cc.get("summary") or {}
    doc.add_heading("23. Completion and Quality Management Checklists", level=1)
    _para(doc, cc.get("boundary_note", ""), size=8.4, bold=True, color=GOLD)
    _para(doc, (f"Completion is a separate first-class model, not bundled with planning. {s.get('packs', 0)} completion "
                f"packs, {s.get('items', 0)} checklist items: {s.get('addressed', 0)} addressed (synthetic), "
                f"{s.get('partial', 0)} partial, {s.get('exception', 0)} exception, {s.get('not_performed', 0)} not "
                f"performed, {s.get('not_applicable', 0)} not applicable, {s.get('open_for_partner', 0)} open for "
                f"partner. IFRS disclosure checklist: {s.get('disclosure_items', 0)} note-by-note items with "
                f"{s.get('disclosure_exceptions', 0)} exception(s)."), size=8.6, bold=True)
    _checklist_pack_table_docx(doc, cc.get("packs", []))
    _para(doc, "Deterministic safeguards beyond a static working-paper pack", size=8.8, bold=True, color=NAVY)
    for st in cc.get("strengthening", []):
        _para(doc, f"{st.get('id', '')} — {st.get('title', '')}: {st.get('detail', '')} Evidence: {st.get('evidence', '')}",
              size=7.8)
    _para(doc, "The Completion_Checklists.xlsx, IFRS_Disclosure_Checklist.xlsx and Quality_Management_Compliance.xlsx "
               "workbooks carry the item-level detail. Completion checklists include the EQCR and ISQM 1 quality "
               "management packs; these are internal methodology tools, not a quality-management certificate.",
          size=7.8, italic=True, color=MUTED)


def _supporting_workpapers_section_docx(doc: Document, sw: dict[str, Any]) -> None:
    """Section 24 of the Partner Review Pack: supporting workpapers."""
    if not sw:
        return
    s = sw.get("summary") or {}
    doc.add_heading("24. Supporting Workpapers — Planning and Completion Schedules", level=1)
    _para(doc, sw.get("boundary_note", ""), size=8.4, bold=True, color=GOLD)
    _para(doc, (f"{s.get('total', 0)} supporting workpapers: {s.get('addressed', 0)} addressed (synthetic), "
                f"{s.get('partial', 0)} partial, {s.get('exception', 0)} exception; {s.get('evidence_records', 0)} "
                f"supporting evidence records linked in the evidence chain ({s.get('evidence_linked_workpapers', 0)} of "
                f"{s.get('total', 0)} schedules). They close specific planning and "
                "completion gaps: independence and non-audit declaration, planning discussion and fraud scenarios, "
                "IT general controls (8 ITGCs, 7 effective / 1 ineffective with compensating procedure), accounting "
                "estimates register (6 estimates), going-concern forecast and sensitivity, "
                "consultation log, file assembly and re-open log, final analytical review, cash flow workings, lease/IBR "
                "schedule, related party checklist, tax reconciliation and intangible valuation sensitivity."), size=8.6, bold=True)
    rows = [[w["workpaper"], w["phase"], w["status"], w.get("evidence_count", 0), w["conclusion"]]
            for w in sw.get("workpapers", [])]
    _add_table(doc, ["Supporting workpaper (standard file naming)", "Phase", "Status", "Evidence refs", "Conclusion"],
               rows, widths=[1.7, 0.55, 0.7, 0.55, 2.4], font_size=6.4)
    for w in sw.get("workpapers", []):
        if w["status"] != "Addressed (synthetic)":
            _para(doc, f"{w['workpaper']}: {w['summary']} Conclusion: {w['conclusion']}", size=7.6,
                  color=MUTED)


def _isa_sections_docx(doc: Document, m: dict[str, Any]) -> None:
    """Sections 17, 18 and 19 of the Partner Review Pack: ISA map, sign-off register, file index and IFRS checklist."""
    if not m:
        return
    s = m.get("summary") or {}
    comp = m.get("isa_compliance") or {}
    doc.add_heading("17. ISA Methodology and Compliance Map", level=1)
    _para(doc, "Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate.",
          size=8.8, bold=True, color=GOLD)
    _para(doc, (f"Standard: {m.get('standard', 'ISA')} · Framework: {m.get('framework', 'IFRS')}. "
                f"{s.get('addressed', 0)}/{s.get('applicable', 0)} applicable standards addressed "
                f"({s.get('performed', 0)} performed on synthetic data, {s.get('simulated', 0)} simulated, "
                f"{s.get('considered', 0)} considered, {s.get('partial', 0)} partial, "
                f"{s.get('not_performed', 0)} not performed, {s.get('not_applicable', 0)} not applicable, "
                f"{s.get('unmapped', 0)} unmapped). {s.get('workpapers_total', 0)} workpapers carry ISA references. "
                "Mapping and execution are reported separately; execution states honestly what was done on the synthetic "
                "engagement."), size=8.6, bold=True)
    rows = [[i["code"], i["title"], i["phase_label"], i["mapping_label"], i["status_label"],
             ", ".join(i["workpapers"]) or "—", i["limitation"]] for i in comp.get("items", [])]
    _add_table(doc, ["ISA", "Standard", "Phase", "Mapping", "Execution", "Workpapers", "Honest limitation"], rows,
               widths=[0.5, 1.3, 0.75, 0.85, 0.75, 0.8, 1.75], font_size=6.2)
    _para(doc, m.get("boundary_note", ""), size=7.8, italic=True, color=MUTED)

    doc.add_heading("18. Completion, Sign-off and Audit File Index", level=1)
    completion = m.get("completion") or {}
    _para(doc, (f"Completion checklist: {completion.get('items_done', 0)}/{completion.get('items_total', 0)} items complete; "
                f"{completion.get('open_review_point_count', 0)} review points remain open for the partner. "
                "No partner signature is recorded by the system."), size=8.6, bold=True)
    _add_table(doc, ["Completion item", "Done", "Detail"],
               [[i["label"], "Yes" if i["done"] else "Open", i["detail"]] for i in completion.get("items", [])],
               widths=[1.7, 0.45, 4.0], font_size=7.0)
    _para(doc, "Sign-off register", size=9.2, bold=True, color=NAVY)
    _add_table(doc, ["Workpaper file", "Prepared by", "Reviewed by", "Review status", "Partner sign-off"],
               [[r.get("display_name") or r["title"], r["prepared_by"], r["reviewed_by"] or "—", r["review_status"],
                 r["partner_signoff"]] for r in m.get("signoff_register", [])],
               widths=[2.1, 1.05, 0.85, 0.95, 1.45], font_size=6.3)
    _para(doc, "Workpaper index and ISA references", size=9.2, bold=True, color=NAVY)
    _add_table(doc, ["Workpaper file", "ISA references", "ISA requirements addressed", "Procedures", "Evidence"],
               [[w.get("display_name") or w["title"], ", ".join(w["isa_refs"]), "; ".join(w.get("isa_requirements") or []),
                 w["procedure_count"], w["evidence_count"]] for w in m.get("workpaper_index", [])],
               widths=[1.8, 0.95, 1.7, 0.4, 0.4], font_size=6.2)
    _para(doc, "System never signs an audit report. The sign-off register records roles only; the engagement partner decision "
               "is captured exclusively at the L4 human gate.", size=7.8, italic=True, color=MUTED)

    ifrs_data = m.get("ifrs_compliance") or {}
    ifrs_s = ifrs_data.get("summary") or {}
    if ifrs_data:
        doc.add_heading("19. IFRS Accounting Standards Compliance Checklist", level=1)
        _para(doc, "Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate.",
              size=8.8, bold=True, color=GOLD)
        _para(doc, (
            f"IFRS Accounting Standards and IFRIC/SIC interpretations mapped: {ifrs_s.get('total', 0)} — "
            f"{ifrs_s.get('compliant', 0)} compliant, {ifrs_s.get('exceptions', 0)} primary exceptions "
            f"(mandatory requirements not met: {', '.join(ifrs_s.get('exception_standards') or []) or 'none'}: "
            f"{', '.join(ifrs_s.get('exception_refs') or []) or 'none'}), {ifrs_s.get('consequential', 0)} "
            f"consequential IAS 1.16 presentation non-compliance (not a separate primary exception), "
            f"{ifrs_s.get('enhancements', 0)} enhancement ({', '.join(ifrs_s.get('enhancement_standards') or []) or 'none'}), "
            f"{ifrs_s.get('disclosure_gap_count', 0)} disclosure gap(s) with no adjustment, "
            f"{ifrs_s.get('not_applicable', 0)} not applicable, "
            f"{ifrs_s.get('not_yet_effective', 0)} not yet effective; {ifrs_s.get('unmapped', 0)} unmapped. "
            + str(ifrs_s.get("conclusion", ""))),
            size=8.6, bold=True)
        in_scope = [i for i in ifrs_data.get("items", []) if i["status"] not in ("not_applicable", "not_yet_effective")]
        _add_table(doc, ["IFRS", "Standard", "Status", "Effective date", "Adjustment refs", "Disclosure-only refs",
                         "Other gaps (no adjustment quantified)", "Workpapers", "Conclusion"],
                   [[i["code"], i["title"], i["status_label"], i.get("effective_date", ""),
                     ", ".join(i.get("adjustment_refs") or []) or "—",
                     ", ".join(i.get("disclosure_refs") or []) or "—",
                     "; ".join(i.get("disclosure_gaps") or []) or "—",
                     ", ".join(i["workpapers"]) or "—", i["conclusion"]] for i in in_scope],
                   widths=[0.45, 1.0, 0.95, 0.5, 0.5, 0.45, 1.05, 0.55, 1.25], font_size=5.8)
        map_rows = [[s["statement"], str(s.get("standards_count", 0)), s["conclusion"]]
                    for s in ifrs_data.get("statement_map", [])]
        _para(doc, "Statement-by-statement conclusion", size=9.2, bold=True, color=NAVY)
        _add_table(doc, ["Primary statement / note area", "Standards", "Conclusion"], map_rows,
                   widths=[1.9, 0.6, 3.65], font_size=6.8)
        _para(doc, ifrs_data.get("boundary_note", ""), size=7.8, italic=True, color=MUTED)


def _build_strategy_docx(path: Path, pack: dict[str, Any]) -> None:
    """Audit Strategy and Audit Plan Memorandum (ISA 300 / 315 / 320 / 330)."""
    m = pack.get("isa_methodology") or {}
    s = m.get("summary") or {}
    en = pack["engagement"]
    mat = pack.get("materiality") or {}
    doc = _base_document("Audit Strategy and Audit Plan Memorandum",
                         "ISA 300 · ISA 315 · ISA 320 · ISA 330")
    _para(doc, pack.get("boundary_note", ""), size=8.2, italic=True, color=MUTED)
    _para(doc, f"Client: {en['client_name']}   |   Year end: {en['year_end']}   |   Framework: {en['framework']}   |   "
               f"Generated: {pack.get('generated_at', '')}", size=8.4, color=MUTED)
    doc.add_heading("1. Purpose and Scope", level=1)
    _para(doc, "This memorandum records the overall audit strategy, materiality, risk assessment, planned responses and "
               "sampling approach for the synthetic engagement. It is prepared for partner review and is not signed by the system.")
    doc.add_heading("2. Engagement Characteristics and Terms", level=1)
    _add_table(doc, ["Item", "Detail"], [
        ["Entity", f"{en['client_name']} — single-entity precision manufacturer (synthetic)"],
        ["Reporting framework", f"{en['framework']} Accounting Standards"],
        ["Audit standard", "International Standards on Auditing (ISA) and ISQM 1/2"],
        ["Year end / currency", f"{en['year_end']} / {en['currency']}"],
        ["Engagement terms", "Recorded in the client acceptance, independence and engagement terms workpaper: IFRS, ISA, synthetic data only, L4 human partner decision gate"],
        ["Independence", "Confirmed by design (synthetic) — no human independence declaration captured"],
        ["Source documents", f"{pack.get('scope', {}).get('documents', 0)} synthetic files, SHA-256 hashed on intake"],
    ], widths=[1.45, 4.7], font_size=7.8)
    doc.add_heading("3. Materiality", level=1)
    _para(doc, (f"Overall materiality USD {float(mat.get('overall', 0)):,.0f} ({float(mat.get('benchmark_rate', 0)) * 100:.1f}% of "
                f"{mat.get('benchmark_name', 'revenue')} USD {float(mat.get('benchmark_amount', 0)):,.0f}); performance materiality "
                f"USD {float(mat.get('performance', 0)):,.0f} ({float(mat.get('performance_rate', 0)) * 100:.0f}%); clearly trivial "
                f"USD {float(mat.get('trivial', 0)):,.0f}."), size=8.8, bold=True)
    _para(doc, mat.get("basis", ""), size=8.2, color=MUTED)
    doc.add_heading("4. Risk Assessment and Planned Responses", level=1)
    _add_table(doc, ["Risk", "Cycle / assertion", "Risk level", "Controls", "Workpapers", "Evidence", "Response status"],
               [[r["risk_ref"], f"{r['cycle']} / {r['assertion']}",
                 f"{r['inherent_risk']}{' · Significant' if r['significant'] else ''}{' · Fraud' if r['fraud_risk'] else ''}",
                 ", ".join(c["control_ref"] + " (" + c["conclusion"][0] + ")" for c in r.get("controls", [])) or "—",
                 ", ".join(w["ref"] for w in r.get("workpapers", [])), r.get("evidence_count", 0), r.get("status", "")]
                for r in m.get("plan_matrix", [])],
               widths=[0.4, 1.25, 0.95, 0.9, 0.85, 0.45, 1.35], font_size=6.4)
    doc.add_heading("5. Sampling and Testing Strategy", level=1)
    sampling = m.get("sampling") or {}
    _add_table(doc, ["Population", "Selection", "Sample", "Result"],
               [[g["label"] + " — " + g["population"], g["selection"], g["sample"], g["result"]]
                for g in sampling.get("groups", [])], widths=[1.55, 1.75, 0.9, 1.95], font_size=6.8)
    _para(doc, sampling.get("principle", ""), size=7.9, italic=True, color=MUTED)
    doc.add_heading("6. Strategy, Supervision and Sign-off", level=1)
    phases = m.get("phases") or []
    _add_table(doc, ["Phase", "Objective", "Workpapers", "Status"],
               [[p["label"], p["objective"], ", ".join(p["workpapers"]) or "—", p["status"]] for p in phases],
               widths=[1.2, 2.6, 1.45, 0.9], font_size=7.1)
    _para(doc, (f"ISA coverage: {s.get('addressed', 0)}/{s.get('applicable', 0)} applicable standards addressed "
                f"({s.get('performed', 0)} performed on synthetic data, {s.get('simulated', 0)} simulated, "
                f"{s.get('considered', 0)} considered, {s.get('partial', 0)} partial, "
                f"{s.get('unmapped', 0)} unmapped). "
                "Preparer and reviewer roles are recorded in the sign-off register; partner sign-off remains pending at the L4 gate."),
          size=8.3, bold=True)
    _para(doc, pack.get("boundary_note", ""), size=7.8, italic=True, color=MUTED)
    path.parent.mkdir(parents=True, exist_ok=True)
    _save_doc(doc, path)


def _build_completion_docx(path: Path, pack: dict[str, Any]) -> None:
    """Audit Completion Memorandum (ISA 450 / 560 / 570 / 580 / 220)."""
    m = pack.get("isa_methodology") or {}
    completion = m.get("completion") or {}
    en = pack["engagement"]
    agg = pack.get("aggregate_misstatement") or {}
    wp_names = {w["ref"]: (w.get("display_name") or w["title"]) for w in m.get("workpaper_index", [])}
    doc = _base_document("Audit Completion Memorandum",
                         "ISA 450 · ISA 560 · ISA 570 · ISA 580 · ISA 220")
    _para(doc, pack.get("boundary_note", ""), size=8.2, italic=True, color=MUTED)
    _para(doc, f"Client: {en['client_name']}   |   Year end: {en['year_end']}   |   Draft opinion: "
               f"{pack.get('draft_opinion', {}).get('type', 'draft')}", size=8.4, color=MUTED)
    doc.add_heading("1. Completion Summary", level=1)
    _para(doc, (f"{completion.get('items_done', 0)}/{completion.get('items_total', 0)} completion items are complete. "
                f"{completion.get('open_review_point_count', 0)} review points remain open for the human partner. "
                "The draft report is NOT SIGNED and the system never issues an opinion."), size=9, bold=True)
    _add_table(doc, ["Completion item", "Status", "Detail"],
               [[i["label"], "Complete" if i["done"] else "Open", i["detail"]] for i in completion.get("items", [])],
               widths=[1.75, 0.6, 3.8], font_size=7.2)
    doc.add_heading("2. Going Concern and Subsequent Events", level=1)
    _bullet(doc, "Going concern (ISA 570): profit USD 1,258,275, net assets USD 7,158,275 and cash USD 2,335,000; board minutes "
                 "and management inquiry confirm no material uncertainty. No cash-flow forecast or sensitivity analysis simulated.")
    _bullet(doc, "Subsequent events (ISA 560): board minutes dated 18 February 2026 reviewed; no adjusting or non-adjusting events "
                 "identified; post-year-end delivery exception EX-01 USD 180,000 is a year-end cut-off misstatement in the revenue and trade receivables workpaper.")
    _bullet(doc, "Written representations (ISA 580): management representation letter on file (synthetic) covering IFRS compliance, "
                 "related-party completeness and subsequent events.")
    _bullet(doc, "Litigation and laws (ISA 501 / 250): inquiry of management and TCWG identified no litigation, claims or "
                 "non-compliance within the scope of the jurisdiction profile; no legal specialist used — partial coverage only.")
    doc.add_heading("3. Uncorrected Misstatements (ISA 450)", level=1)
    _para(doc, (f"Aggregate known profit overstatement USD {float(agg.get('profit_overstatement', 0)):,.0f}; net assets "
                f"overstatement USD {float(agg.get('assets_net_overstatement', 0)):,.0f}; liabilities understated USD "
                f"{float(agg.get('liabilities_net_understatement', 0)):,.0f}; accounting identity holds: "
                f"{bool(agg.get('identity_holds'))}. Misstatements remain uncorrected; no adjustment has been posted."),
          size=8.7, bold=True)
    _add_table(doc, ["Exception", "Title", "Severity", "Amount (USD)", "Materiality class", "Workpaper"],
               [[e.get("exception_ref"), e.get("title"), e.get("severity"), e.get("amount"),
                 e.get("materiality_class", ""), wp_names.get(e.get("workpaper_ref", ""), "")]
                for e in pack.get("exceptions", [])],
               widths=[0.55, 2.1, 0.55, 0.75, 1.25, 0.55], font_size=6.8)
    doc.add_heading("4. Sign-off Register (Signatures Pending)", level=1)
    _add_table(doc, ["Workpaper file", "Prepared by", "Reviewed by", "Review status", "Partner sign-off"],
               [[r.get("display_name") or r["title"], r["prepared_by"], r["reviewed_by"] or "—", r["review_status"],
                 r["partner_signoff"]] for r in m.get("signoff_register", [])],
               widths=[1.75, 1.1, 0.85, 1.0, 1.45], font_size=6.3)
    _para(doc, "Partner sign-off line: ____________________________   Date: ____________   (intentionally blank — human partner only)",
          size=8.6, bold=True)
    doc.add_heading("5. Open Review Points Escalated to the Partner", level=1)
    for item in completion.get("open_review_points", []):
        _bullet(doc, f"{item['id']} ({wp_names.get(item.get('workpaper_ref', ''), item.get('workpaper_ref', ''))}): {item.get('challenge', '')}")
    _para(doc, completion.get("signoff_statement", ""), size=8, italic=True, color=MUTED)
    _para(doc, pack.get("boundary_note", ""), size=7.8, italic=True, color=MUTED)
    path.parent.mkdir(parents=True, exist_ok=True)
    _save_doc(doc, path)


def _draft_report_docx(path: Path, pack: dict[str, Any]) -> None:
    op = pack["draft_opinion"]
    en = pack["engagement"]
    year_label = op.get("year_end_long") or en["year_end"]
    doc = _base_document(op["title"], f"{en['client_name']} — year ended {year_label}")
    _para(doc, op["status"], size=9, bold=True, color=GOLD)
    _para(doc, op["addressee"])
    doc.add_heading("Opinion", level=1)
    _para(doc, op["opinion_paragraph"])
    doc.add_heading(op["basis_heading"], level=1)
    _para(doc, op["basis_paragraph"])
    for point in op["basis_points"]:
        _bullet(doc, point)
    doc.add_heading("Key Audit Matters", level=1)
    _para(doc, "Key audit matters are those matters that, in our professional judgement, were of most significance in our audit "
               "of the financial statements of the current period. These matters were addressed in the context of our audit of "
               "the financial statements as a whole, and in forming our opinion thereon, and we do not provide a separate opinion "
               "on these matters.", size=9)
    _add_table(doc, ["Matter", "Why it was significant", "How it was addressed"],
               [[k["matter"], k["why"], k["response"]] for k in op["key_audit_matters"]],
               widths=[1.4, 2.7, 2.9], font_size=8)
    if op.get("going_concern_material_uncertainty"):
        doc.add_heading("Material Uncertainty Related to Going Concern", level=1)
        _para(doc, op["going_concern"])
    doc.add_heading(op.get("responsibilities_heading", "Responsibilities of Management and Those Charged with Governance"), level=1)
    for item in op.get("management_responsibilities", []):
        _bullet(doc, item)
    doc.add_heading(op.get("auditor_responsibilities_heading", "Auditor's Responsibilities for the Audit of the Financial Statements"), level=1)
    for item in op.get("auditor_responsibilities", []):
        _bullet(doc, item)
    if op.get("partner_responsibility"):
        _para(doc, op["partner_responsibility"], size=9)
    if op.get("other_matters"):
        doc.add_heading("Other Matters", level=1)
        for item in op["other_matters"]:
            _bullet(doc, item)
    doc.add_heading("Signature", level=1)
    for line in op["signature_block"].split("\n"):
        _para(doc, line, bold=("Engagement Partner" in line))
    _para(doc, "SYNTHETIC DEMONSTRATION — This document was generated by the Autonomous Audit Firm reference system. "
               "It is not a signed audit report, has not been issued to any client and must not be relied upon.",
          size=8, italic=True, color=MUTED)
    path.parent.mkdir(parents=True, exist_ok=True)
    _save_doc(doc, path)


def _management_letter_docx(path: Path, letter: dict[str, Any]) -> None:
    en = letter["engagement"]
    doc = _base_document(letter["title"], f"{en['client_name']} — year ended {en['year_end']}")
    _para(doc, letter["status"], size=9, bold=True, color=GOLD)
    _para(doc, letter["addressee"], bold=True)
    _para(doc, "Subject: " + letter["subject"], size=8.8, italic=True, color=MUTED)
    _para(doc, letter["intro"])
    summary = letter["summary"]
    doc.add_heading("1. Executive Summary", level=1)
    for line in (
        f"Ineffective controls: {summary['ineffective_controls']} (see section 2).",
        f"PBC differences: {summary['pbc_differences']} ({summary['pbc_scope_limitations']} scope limitation(s) — see section 3).",
        f"Manual journals flagged by analytics: {summary['je_flagged_entries']} "
        f"({summary['je_high_risk_entries']} high-risk — see section 4).",
        f"Coverage scorecard: {summary['risk_deficiencies']} risk(s) affected by ineffective controls; "
        f"{summary['risk_coverage_gaps']} coverage gap(s) — see section 5.",
    ):
        _bullet(doc, line, size=8.8)

    doc.add_heading("2. Internal Control Deficiencies", level=1)
    if letter["deficiencies"]:
        _add_table(doc, ["Control", "Cycle", "Risk", "Deficiency", "Further procedure", "Workpaper"], [
            [c["control_ref"], c["cycle"], ", ".join(c["risk_refs"]), c["deficiency"], c["further_procedure"],
             c["workpaper_ref"]]
            for c in letter["deficiencies"]
        ], widths=[0.55, 0.85, 0.45, 2.15, 2.15, 0.6], font_size=7.1)
    else:
        _para(doc, "No ineffective controls were identified in the tests performed.", size=8.8, italic=True)

    doc.add_heading("3. PBC Differences and Scope Limitations", level=1)
    if letter["pbc_differences"]:
        _add_table(doc, ["PBC", "Title", "Schedule", "Reference", "Difference", "Resolution"], [
            [r["pbc_ref"], r["title"], _qty(r["schedule_total"], r["unit"]),
             _qty(r["tb_balance"], r["unit"]), _qty(r["difference"], r["unit"]), r["resolution"]]
            for r in letter["pbc_differences"]
        ], widths=[0.45, 1.35, 0.85, 0.85, 0.75, 2.35], font_size=7.1)
    for item in letter.get("scope_limitations", []):
        _para(doc, (f"Scope limitation {item['pbc_ref']} — {item['title']}: schedule "
                    f"{_qty(item['schedule_total'], item['unit'])} vs GL reference "
                    f"{_qty(item['tb_balance'], item['unit'])}; difference {_qty(item['difference'], item['unit'])}. "
                    f"Carried to Reviewer challenge {item['follow_up_ref']} and the payroll workpaper. This is not a quantified "
                    f"misstatement in the aggregate misstatement schedule."), size=8.4, bold=True)

    doc.add_heading("4. Manual Journal Observations", level=1)
    jo = letter["journal_observations"]
    _para(doc, (f"{jo['flagged_entries']} of {jo['population']} manual journals were flagged by the rule-based "
                f"analytics ({jo['total_hits']} rule hits; {jo['high_risk_entries']} high-risk). Linked exceptions: "
                f"{', '.join(jo['linked_exception_refs']) or 'none'}."), size=8.8, bold=True)
    if jo["high_risk_items"]:
        _add_table(doc, ["Entry", "Date", "Posted by", "Reference", "Amount USD", "Hits", "Rules", "Exception"], [
            [r["entry_no"], r["journal_date"], r["posted_by"], r["reference"], _r(r["amount"]),
             r["hit_count"], ", ".join(r["rules_hit"]), r["linked_exception_ref"] or "—"]
            for r in jo["high_risk_items"]
        ], widths=[0.65, 0.65, 0.55, 0.75, 0.7, 0.35, 1.5, 0.55], font_size=7.0)

    doc.add_heading("5. Risk Coverage Summary", level=1)
    rc = letter["risk_coverage"]["summary"]
    _para(doc, (f"{rc['closed']}/{rc['total']} risks have both linked procedures and evidence (closure "
                f"{rc['closure_rate'] * 100:.0f}%); {rc['covered']} covered without a control deficiency; "
                f"{rc['deficiencies']} with ineffective controls and further procedures; {rc['gaps']} coverage gap(s). "
                f"{rc['evidence_distinct']} distinct evidence records support the risk register."), size=8.8, bold=True)
    rc_rows = letter["risk_coverage"]["deficiency_rows"]
    if rc_rows:
        _add_table(doc, ["Risk", "Cycle / assertion", "Ineffective controls", "Further procedures", "Status"], [
            [r["risk_ref"], f"{r['cycle']} / {r['assertion']}", ", ".join(r["ineffective_controls"]),
             " ".join(r["further_procedures"]), r["status"]] for r in rc_rows
        ], widths=[0.45, 1.35, 0.95, 2.9, 1.35], font_size=7.1)

    doc.add_heading("6. Recommendations", level=1)
    for rec in letter["recommendations"]:
        _bullet(doc, rec, size=8.6)
    if letter.get("management_response_note"):
        _para(doc, letter["management_response_note"], size=8.2, italic=True, color=MUTED)

    doc.add_heading("7. Management Response Schedule", level=1)
    _add_table(doc, ["Ref", "Area", "Observation", "Recommendation", "Management response", "Owner", "Due"], [
        [r["ref"], r["area"], r["observation"], r["recommendation"], r["management_response"], r["owner"], r["due_date"]]
        for r in letter["response_items"]
    ], widths=[0.45, 0.75, 1.5, 1.5, 1.25, 0.6, 0.55], font_size=6.9)
    _para(doc, "Management response entries are intentionally blank in this draft.", size=8, italic=True, color=MUTED)

    if letter.get("internal_follow_up"):
        doc.add_heading("Internal Follow-up for the Engagement Team (DRAFT)", level=1)
        for item in letter["internal_follow_up"]:
            _bullet(doc, item)
    doc.add_heading("8. Draft Sign-off (Not Signed)", level=1)
    for line in letter["signoff"].split("\n"):
        _para(doc, line, size=8.8, bold=line.startswith("Engagement Partner"))
    _para(doc, letter["boundary_note"], size=8, italic=True, color=MUTED)
    path.parent.mkdir(parents=True, exist_ok=True)
    _save_doc(doc, path)


def build_management_letter_docx(path: Path, letter: dict[str, Any]) -> None:
    _management_letter_docx(path, letter)


def build_review_pack_docx(path: Path, pack: dict[str, Any], statements: dict[str, Any]) -> None:
    _review_pack_docx(path, pack, statements)


def build_report_docx(path: Path, pack: dict[str, Any]) -> None:
    _draft_report_docx(path, pack)


def build_strategy_docx(path: Path, pack: dict[str, Any]) -> None:
    """Audit Strategy and Audit Plan Memorandum (ISA 300 / 315 / 320 / 330)."""
    _build_strategy_docx(path, pack)


def build_completion_docx(path: Path, pack: dict[str, Any]) -> None:
    """Audit Completion Memorandum (ISA 450 / 560 / 570 / 580 / 220)."""
    _build_completion_docx(path, pack)
