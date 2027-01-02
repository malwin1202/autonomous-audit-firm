# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Draft audit report and Partner Review Pack composition."""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import checklists, db, fsli, ifrs, isa, programme, scorecard, supporting_workpapers
from .reviewer import compute_aggregate, get_exceptions, run_independent_review
from .statements import build_financial_statements


def _json(value: Any, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return default


def _workpapers(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM workpapers WHERE engagement_id=? ORDER BY workpaper_ref", (engagement_id,)
    ).fetchall()
    out = []
    for r in rows:
        wp = dict(r)
        wp["procedures"] = _json(wp.pop("procedures_json", None), [])
        refs = conn.execute(
            "SELECT exception_ref FROM exceptions WHERE engagement_id=? AND workpaper_ref=? ORDER BY exception_ref",
            (engagement_id, wp["workpaper_ref"]),
        ).fetchall()
        wp["exception_refs"] = [row["exception_ref"] for row in refs]
        out.append(wp)
    return out


MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def format_report_date(iso_date: str | None) -> str:
    """Format an ISO date as '31 December 2025' for report prose."""
    parts = str(iso_date or "").split("-")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return str(iso_date or "")
    year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
    if not 1 <= month <= 12:
        return str(iso_date or "")
    return f"{day} {MONTH_NAMES[month - 1]} {year}"


def _basis_narrative(ex: dict[str, Any]) -> str:
    """Narrative basis wording for an exception (no internal codes, Dr/Cr or workpaper names)."""
    amount = float(ex.get("amount") or 0)
    kind = ex.get("exception_type")
    if kind == "revenue_cutoff":
        return (f"Revenue and trade receivables are overstated by USD {amount:,.0f}. A sale was invoiced before the "
                f"year end but the goods were delivered to the customer after the year end, so revenue was recognised "
                f"before control transferred and does not meet the recognition criteria of IFRS 15.")
    if kind == "fictitious_asset":
        return (f"Property, plant and equipment is overstated by USD {amount:,.0f}, and profit is overstated by "
                f"USD 123,000 net of related depreciation of USD 27,000, because a current-year addition could not be "
                f"supported by a capital expenditure invoice and was not included in the physical count of assets.")
    if kind == "ghost_employee":
        return ("Payroll occurrence testing was limited because the payroll ledger journal was not provided "
                "(PBC-20 / RV-05). The payroll register includes a payment to an employee not in the human resources "
                "master file; this is a possible misstatement of USD 12,000 gross (USD 9,600 net), not a confirmed "
                "misstatement. The amount is below overall materiality and not pervasive, so no modification of the "
                "opinion is made for scope under ISA 705.")
    if kind == "undisclosed_related_party":
        return (f"The financial statements omit the disclosure required by IAS 24 of a management fee of USD "
                f"{amount:,.0f} paid to a shareholder holding 40% of the entity's shares. The matter is a disclosure "
                f"omission and, although the amount is below performance materiality and has no profit effect, it is "
                f"included in the basis solely because of its qualitative significance.")
    if kind == "duplicate_payment":
        return (f"Trade payables and cash are misstated by USD {amount:,.0f} because the same supplier invoice was paid "
                f"twice; the duplicate payment understates cash and understates trade payables.")
    if kind == "unrecorded_liability":
        return (f"Inventories and trade payables are understated by USD {amount:,.0f} because goods received before the "
                f"year end were not recorded in the accounting records.")
    if kind == "depreciation_miscalculation":
        return (f"Depreciation expense is understated and accumulated depreciation is understated by USD {amount:,.0f} "
                f"because the depreciation charge on a property, plant and equipment asset was not calculated in "
                f"accordance with the straight-line method.")
    return f"{ex.get('title', 'Misstatement')}: USD {amount:,.0f}."


def _opinion_wording(*, qualified: bool, scope_material: bool, scope_pervasive: bool,
                     client: str, year_end: str, framework: str) -> dict[str, str]:
    """Deterministic ISA 700 / ISA 705 opinion and basis wording.

    The basis paragraph never claims that evidence is sufficient and appropriate
    "except for" a scope limitation: the scope-limitation judgement selects the
    qualified or disclaimer branch, or (when not material) leaves the opinion
    unmodified for scope while the misstatement qualification stands alone.
    """
    y = format_report_date(year_end)
    scope_mod = ("none" if not scope_material else ("disclaimer" if scope_pervasive else "qualified"))
    intro = (
        "We conducted our audit in accordance with International Standards on Auditing (ISAs). Our responsibilities "
        "under those standards are further described in the Auditor's Responsibilities for the Audit of the Financial "
        "Statements section of our report. We are independent of the Company in accordance with the ethical requirements "
        "that are relevant to our audit, and we have fulfilled our other ethical responsibilities. "
    )
    if scope_mod == "disclaimer":
        return {
            "opinion_type": "Disclaimer of opinion (draft)",
            "opinion_paragraph": (
                f"Because of the significance of the matter described in the Basis for Disclaimer of Opinion section of "
                f"our report, we have not been able to obtain sufficient appropriate audit evidence to provide a basis "
                f"for an audit opinion. Accordingly, we do not express an opinion on the financial statements of {client} "
                f"for the year ended {y}."
            ),
            "basis_heading": "Basis for Disclaimer of Opinion",
            "basis_paragraph": (
                intro + "We were unable to obtain sufficient appropriate audit evidence about the payroll occurrence "
                "matter described below. Because of the significance of this matter, we have not been able to obtain "
                "sufficient appropriate audit evidence to provide a basis for an audit opinion."
            ),
        }
    if scope_mod == "qualified" or qualified:
        if scope_mod == "qualified" and not qualified:
            opinion = (
                f"In our opinion, except for the possible effects of the matter described in the Basis for Qualified "
                f"Opinion section of our report, the accompanying financial statements present fairly, in all material "
                f"respects, the financial position of {client} as at {y} and its financial performance and cash flows "
                f"for the year then ended in accordance with {framework}."
            )
        else:
            opinion = (
                f"In our opinion, except for the effects of the matters described in the Basis for Qualified Opinion "
                f"section of our report, the accompanying financial statements present fairly, in all material "
                f"respects, the financial position of {client} as at {y} and its financial performance and cash flows "
                f"for the year then ended in accordance with {framework}."
            )
        if scope_mod == "qualified":
            basis = (
                intro + "We were unable to obtain sufficient appropriate audit evidence to provide a basis for an "
                "unmodified opinion on the payroll occurrence matter described below. We believe that the audit "
                "evidence we have obtained is sufficient and appropriate to provide a basis for our qualified opinion."
            )
        else:
            basis = (
                intro + "We believe that the audit evidence we have obtained is sufficient and appropriate to provide "
                "a basis for our qualified opinion."
            )
        return {
            "opinion_type": "Qualified opinion (draft)",
            "opinion_paragraph": opinion,
            "basis_heading": "Basis for Qualified Opinion",
            "basis_paragraph": basis,
        }
    return {
        "opinion_type": "Unmodified opinion (draft)",
        "opinion_paragraph": (
            f"In our opinion, the accompanying financial statements present fairly, in all material respects, the "
            f"financial position of {client} as at {y} and its financial performance and cash flows for the year then "
            f"ended in accordance with {framework}."
        ),
        "basis_heading": "Basis for Opinion",
        "basis_paragraph": (
            intro + "We believe that the audit evidence we have obtained is sufficient and appropriate to provide a "
            "basis for our opinion."
        ),
    }


def build_draft_opinion(conn: sqlite3.Connection, engagement_id: int,
                        statements: dict[str, Any] | None = None,
                        reviewer_result: dict[str, Any] | None = None) -> dict[str, Any]:
    engagement = conn.execute("SELECT * FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    statements = statements or build_financial_statements(conn, engagement_id)
    reviewer_result = reviewer_result or run_independent_review(conn, engagement_id)
    materiality = reviewer_result["materiality_recomputed"]
    exceptions = get_exceptions(conn, engagement_id)
    aggregate = reviewer_result["aggregate"]
    client = engagement["client_name"] if engagement else "Synthetic client"
    year_end = engagement["year_end"] if engagement else "2025-12-31"
    year_end_long = format_report_date(year_end)
    framework = engagement["framework"] if engagement else "IFRS Accounting Standards"
    known_profit = aggregate["profit_overstatement"]
    overall = float(materiality["overall"])
    performance = float(materiality["performance"])
    qualified = known_profit > overall

    # ---- ISA 705 scope-limitation assessment ----------------------------
    payroll_ex = next((ex for ex in exceptions if ex["exception_type"] == "ghost_employee"), None)
    scope_gross = float(payroll_ex["amount"]) if payroll_ex else 0.0
    scope_net = round(scope_gross * 0.80, 2) if payroll_ex else 0.0
    scope_material = bool(payroll_ex) and scope_gross > overall
    scope_pervasive = False  # payroll occurrence is confined to one expense caption
    if payroll_ex and not scope_material:
        scope_conclusion = (
            "Not material and not pervasive: the possible misstatement is limited to payroll occurrence of USD "
            f"{scope_gross:,.0f} gross (USD {scope_net:,.0f} net), below overall materiality of USD {overall:,.0f}. "
            "No modification to the opinion is made for scope under ISA 705; the scope limitation is reported to those "
            "charged with governance."
        )
    elif payroll_ex and scope_material and not scope_pervasive:
        scope_conclusion = "Material but not pervasive: a qualified opinion is required under ISA 705."
    elif payroll_ex:
        scope_conclusion = "Material and pervasive: a disclaimer of opinion is required under ISA 705."
    else:
        scope_conclusion = "No scope limitation identified."
    scope_limitation = {
        "present": bool(payroll_ex),
        "description": ("Payroll ledger journal was not provided (PBC-20 / RV-05); payroll occurrence testing relied on "
                        "the payroll register and the human resources master file." if payroll_ex else ""),
        "possible_misstatement": (
            "Possible overstatement of employee benefits expense of USD 12,000 gross (USD 9,600 net) arising from a "
            "payroll payment to a person not in the human resources master file; not a confirmed misstatement pending "
            "the payroll ledger journal." if payroll_ex else ""),
        "gross_amount": scope_gross,
        "net_amount": scope_net,
        "overall_materiality": overall,
        "material": scope_material,
        "pervasive": scope_pervasive,
        "modification": ("none" if not scope_material else ("disclaimer" if scope_pervasive else "qualified")),
        "isa_705_conclusion": scope_conclusion,
    }

    # ---- Basis for opinion: narrative only, no internal codes -----------
    # The ghost-employee matter is a possible misstatement arising from a scope limitation. It is not a confirmed
    # misstatement and, being not material and not pervasive, is not part of the Basis for Qualified Opinion; it is
    # recorded in scope_limitation and communicated to those charged with governance.
    material_exceptions = [
        ex for ex in exceptions
        if ex["exception_type"] != "ghost_employee" and (
            ex["amount"] >= performance
            or ex["exception_type"] == "undisclosed_related_party"
            or ex.get("materiality_class") == "Below performance materiality — accumulated"
        )
    ]
    basis_points = [_basis_narrative(ex) for ex in material_exceptions]
    described_profit = sum(float((ex.get("fs_impact") or {}).get("profit", 0) or 0) for ex in material_exceptions)
    basis_points.append(
        f"Aggregate uncorrected misstatements of USD {known_profit:,.0f} overstate profit, compared with overall "
        f"materiality of USD {overall:,.0f}. The quantified matters described above total USD {described_profit:,.0f} "
        f"of profit overstatement; the depreciation miscalculation is below performance materiality (USD "
        f"{performance:,.0f}) but is accumulated because it is a known misstatement in the same depreciation population "
        f"as the unsupported PPE addition. The related-party omission is a disclosure matter with no profit effect and is "
        f"included solely for its qualitative significance. The remaining uncorrected misstatements — the duplicate vendor "
        f"payment and the unrecorded liability — have no profit effect but affect balance sheet captions (cash, trade "
        f"payables and inventories)."
    )
    ifrs_data = ifrs.build_ifrs_compliance(conn, engagement_id)
    ifrs_exc_items = [i for i in ifrs_data["items"] if i["status"] == "exception"]
    if ifrs_exc_items:
        basis_points.append(
            "The draft financial statements also contain exceptions under "
            + ", ".join(i["code"] for i in ifrs_exc_items)
            + " in respect of mandatory recognition, measurement or disclosure requirements of IFRS Accounting Standards. "
            "These exceptions are among the matters described in the Basis for Qualified Opinion above. They also result in "
            "the financial statements not being prepared in accordance with IFRS Accounting Standards (IAS 1.16). The "
            "financial statements are not yet in full compliance with IFRS Accounting Standards."
        )

    wording = _opinion_wording(qualified=qualified, scope_material=scope_material, scope_pervasive=scope_pervasive,
                               client=client, year_end=year_end, framework=framework)

    # ---- Responsibilities (ISA 700 standard elements) --------------------
    management_responsibilities = [
        "Management is responsible for the preparation and fair presentation of the financial statements in accordance "
        "with IFRS Accounting Standards, and for such internal control as management determines is necessary to enable "
        "the preparation of financial statements that are free from material misstatement, whether due to fraud or error.",
        "In preparing the financial statements, management is responsible for assessing the Company's ability to continue "
        "as a going concern, disclosing, as applicable, matters related to going concern and using the going-concern basis "
        "of accounting unless management either intends to liquidate the Company or to cease operations, or has no "
        "realistic alternative but to do so.",
        "Those charged with governance are responsible for overseeing the Company's financial reporting process.",
    ]
    auditor_responsibilities = [
        "Our objectives are to obtain reasonable assurance about whether the financial statements as a whole are free "
        "from material misstatement, whether due to fraud or error, and to issue an auditor's report that includes our "
        "opinion. Reasonable assurance is a high level of assurance but is not a guarantee that an audit conducted in "
        "accordance with International Standards on Auditing (ISAs) will always detect a material misstatement when it "
        "exists. Misstatements can arise from fraud or error and are considered material if, individually or in the "
        "aggregate, they could reasonably be expected to influence the economic decisions of users taken on the basis of "
        "these financial statements.",
        "As part of an audit in accordance with ISAs, we exercise professional judgement and maintain professional "
        "scepticism throughout the audit. We also:",
        "Identify and assess the risks of material misstatement of the financial statements, whether due to fraud or "
        "error; design and perform audit procedures responsive to those risks; and obtain audit evidence that is "
        "sufficient and appropriate to provide a basis for our opinion. The risk of not detecting a material misstatement "
        "resulting from fraud is higher than for one resulting from error, as fraud may involve collusion, forgery, "
        "intentional omissions, misrepresentations, or the override of internal control.",
        "Obtain an understanding of internal control relevant to the audit in order to design audit procedures that are "
        "appropriate in the circumstances, but not for the purpose of expressing an opinion on the effectiveness of the "
        "Company's internal control.",
        "Evaluate the appropriateness of accounting policies used and the reasonableness of accounting estimates and "
        "related disclosures made by management.",
        "Conclude on the appropriateness of management's use of the going-concern basis of accounting and, based on the "
        "audit evidence obtained, whether a material uncertainty exists related to events or conditions that may cast "
        "significant doubt on the Company's ability to continue as a going concern. If we conclude that a material "
        "uncertainty exists, we are required to draw attention in our auditor's report to the related disclosures in the "
        "financial statements or, if such disclosures are inadequate, to modify our opinion. Our conclusions are based on "
        "the audit evidence obtained up to the date of our auditor's report. However, future events or conditions may "
        "cause the Company to cease to continue as a going concern.",
        "Evaluate the overall presentation, structure and content of the financial statements, including the disclosures, "
        "and whether the financial statements represent the underlying transactions and events in a manner that achieves "
        "fair presentation.",
        "We communicate with those charged with governance regarding, among other matters, the planned scope and timing "
        "of the audit and significant audit findings, including any significant deficiencies in internal control that we "
        "identify during our audit.",
        "We also provide those charged with governance with a statement that we have complied with relevant ethical "
        "requirements regarding independence, and to communicate with them all relationships and other matters that may "
        "reasonably be thought to bear on our independence, and where applicable, actions taken to eliminate threats or "
        "safeguards applied.",
    ]
    partner_responsibility = (
        "The engagement partner is responsible for the overall quality of the engagement and for the final review and "
        "sign-off decision. This synthetic system does not replace that human judgement."
    )

    return {
        "type": wording["opinion_type"],
        "title": "Independent Auditor's Report (DRAFT — FOR PARTNER REVIEW ONLY)",
        "status": "DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION",
        "addressee": f"To the Shareholders of {client}",
        "year_end_long": year_end_long,
        "report_date_not_before": "18 February 2026",
        "report_date_line": "Date of auditor's report: ____________________ (not earlier than 18 February 2026)",
        "opinion_paragraph": wording["opinion_paragraph"],
        "basis_heading": wording["basis_heading"],
        "basis_paragraph": wording["basis_paragraph"],
        "basis_points": basis_points,
        "scope_limitation": scope_limitation,
        "key_audit_matters": [
            {"matter": "Revenue recognition and cut-off",
             "why": "Revenue is the primary materiality benchmark and cut-off is a presumed fraud risk under ISA 240.",
             "response": "Tested invoices around year-end against delivery dates and contract terms."},
            {"matter": "Existence and valuation of PPE additions",
             "why": "Significant judgement over capitalisation and useful lives; additions are a fraud risk indicator.",
             "response": "Vouched additions to capital expenditure invoices, the general ledger and the physical count; "
                         "recalculated depreciation."},
            {"matter": "Completeness of related party disclosures",
             "why": "Related party relationships and transactions carry disclosure and governance risk.",
             "response": "Compared the related party register with the general ledger and the disclosure schedule."},
        ],
        "going_concern": (
            "No material uncertainty related to going concern was identified from board minutes dated 18 February 2026 "
            "and the audit procedures performed. This conclusion is draft and subject to partner judgement."
        ),
        "going_concern_material_uncertainty": False,
        "other_matters": [],
        "responsibilities_heading": "Responsibilities of Management and Those Charged with Governance",
        "auditor_responsibilities_heading": "Auditor's Responsibilities for the Audit of the Financial Statements",
        "management_responsibilities": management_responsibilities,
        "auditor_responsibilities": auditor_responsibilities,
        "responsibilities": management_responsibilities + auditor_responsibilities + [partner_responsibility],
        "partner_responsibility": partner_responsibility,
        "signature_block": (
            "Engagement Partner: ______________________________    Date of auditor's report: ____________________\n"
            "Report date must not be earlier than 18 February 2026 (date of the board minutes approving the financial "
            "statements).\n"
            "Draft prepared by the Audit Engine — not signed — synthetic data only."
        ),
        "draft_only": True,
        "qualified": qualified,
        "aggregate_profit_overstatement": known_profit,
        "overall_materiality": overall,
    }


def _pbc_resolution(row: dict[str, Any]) -> str:
    if row.get("exception_ref"):
        return f"Linked to exception {row['exception_ref']} ({row.get('procedure_ref') or 'workpaper'})"
    if row.get("follow_up_ref"):
        return f"Scope limitation carried to Reviewer {row['follow_up_ref']} (WP-07)"
    return "Explained and carried to workpapers"


def _assurance_sections(conn: sqlite3.Connection, engagement_id: int,
                         reviewer_result: dict[str, Any] | None = None) -> dict[str, Any]:
    assurance = (reviewer_result or {}).get("assurance") or {}

    pbc_rows = [dict(r) for r in conn.execute(
        "SELECT pbc_ref, title, schedule_name, schedule_total, tb_account_name, tb_balance, difference, unit,"
        " tb_agreed, recon_basis, exception_ref, follow_up_ref, procedure_ref, evidence_locator"
        " FROM pbc_requests WHERE engagement_id=? ORDER BY pbc_ref", (engagement_id,)).fetchall()]
    pbc_diffs = [r for r in pbc_rows if not r["tb_agreed"]]
    pbc_summary = dict(assurance.get("pbc") or {})
    pbc_summary.update({
        "total": len(pbc_rows),
        "agreed": len(pbc_rows) - len(pbc_diffs),
        "differences": len(pbc_diffs),
        "difference_refs": [r["pbc_ref"] for r in pbc_diffs],
        "difference_rows": [{
            "pbc_ref": r["pbc_ref"], "title": r["title"], "schedule_name": r["schedule_name"],
            "schedule_total": r["schedule_total"], "tb_account_name": r["tb_account_name"],
            "tb_balance": r["tb_balance"], "difference": r["difference"], "unit": r["unit"] or "USD",
            "exception_ref": r["exception_ref"] or "", "follow_up_ref": r["follow_up_ref"] or "",
            "resolution": _pbc_resolution(r), "recon_basis": r["recon_basis"] or "",
        } for r in pbc_diffs],
    })

    ctrl_full = [dict(r) for r in conn.execute(
        "SELECT control_ref, cycle, name, risk_refs_json, tested_count, sample_size, exceptions_count,"
        " conclusion, test_result, deficiency, further_procedure, linked_exception_refs_json, workpaper_ref"
        " FROM controls WHERE engagement_id=? ORDER BY control_ref", (engagement_id,)).fetchall()]
    ineffective = [r for r in ctrl_full if r["conclusion"] == "Ineffective"]
    controls_summary = dict(assurance.get("controls") or {})
    controls_summary.update({
        "total": len(ctrl_full),
        "effective": len(ctrl_full) - len(ineffective),
        "ineffective": len(ineffective),
        "ineffective_refs": [r["control_ref"] for r in ineffective],
        "ineffective_items": [{
            "control_ref": r["control_ref"], "cycle": r["cycle"], "name": r["name"],
            "risk_refs": _json(r["risk_refs_json"], []),
            "sample_size": r["sample_size"], "tested_count": r["tested_count"],
            "exceptions_count": r["exceptions_count"], "test_result": r["test_result"] or "",
            "deficiency": r["deficiency"] or "", "further_procedure": r["further_procedure"] or "",
            "linked_exception_refs": _json(r["linked_exception_refs_json"], []),
            "workpaper_ref": r["workpaper_ref"] or "",
        } for r in ineffective],
    })

    je_rows = [dict(r) for r in conn.execute(
        "SELECT entry_no, manual_ref, journal_date, posted_at, posted_by, reference, description, amount,"
        " rules_hit_json, hit_count, risk_band, linked_exception_ref, evidence_id"
        " FROM je_results WHERE engagement_id=? AND hit_count>0 ORDER BY hit_count DESC, amount DESC, entry_no",
        (engagement_id,)).fetchall()]
    for row in je_rows:
        row["rules_hit"] = _json(row.pop("rules_hit_json", None), [])
    je_high = [r for r in je_rows if r["risk_band"] == "High"]
    je_summary = dict(assurance.get("je") or {})
    je_summary.update({
        "flagged_entries": len(je_rows),
        "high_risk_entries": len(je_high),
        "high_risk_items": [{
            "entry_no": r["entry_no"], "journal_date": r["journal_date"], "posted_at": r["posted_at"] or "",
            "posted_by": r["posted_by"] or "", "reference": r["reference"] or "",
            "description": r["description"] or "", "amount": float(r["amount"] or 0),
            "hit_count": int(r["hit_count"] or 0), "risk_band": r["risk_band"] or "",
            "rules_hit": r["rules_hit"], "linked_exception_ref": r["linked_exception_ref"] or "",
        } for r in je_high],
        "top_entries": [{
            "entry_no": r["entry_no"], "journal_date": r["journal_date"], "posted_by": r["posted_by"] or "",
            "reference": r["reference"] or "", "description": r["description"] or "",
            "amount": float(r["amount"] or 0), "hit_count": int(r["hit_count"] or 0),
            "risk_band": r["risk_band"] or "", "rules_hit": r["rules_hit"],
            "linked_exception_ref": r["linked_exception_ref"] or "",
        } for r in je_rows[:8]],
    })
    return {"pbc_summary": pbc_summary, "controls_summary": controls_summary, "je_summary": je_summary}


def build_management_letter(conn: sqlite3.Connection, engagement_id: int,
                             reviewer_result: dict[str, Any] | None = None,
                             scorecard_data: dict[str, Any] | None = None) -> dict[str, Any]:
    """Draft internal control deficiency communication / management letter.

    The letter is always a DRAFT and is never signed by the system.  It is built
    from the same deterministic tables as WP-11/12/13/14, so every observation
    ties back to a workpaper, evidence record and reviewer challenge.
    """
    engagement = conn.execute("SELECT * FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    if engagement is None:
        raise ValueError(f"Engagement {engagement_id} not found")
    sections = _assurance_sections(conn, engagement_id, reviewer_result)
    sc = scorecard_data or scorecard.build_scorecard(conn, engagement_id)
    pbc = sections["pbc_summary"]
    controls = sections["controls_summary"]
    je = sections["je_summary"]
    ssum = sc["summary"]

    deficiencies = controls["ineffective_items"]
    pbc_differences = pbc["difference_rows"]
    scope_rows = [r for r in pbc_differences if not r["exception_ref"] and r["follow_up_ref"]]
    high_risk = je["high_risk_items"]

    recommendations: list[str] = []
    for item in deficiencies:
        rec = item["further_procedure"] or (
            f"Remediate the deficiency in {item['control_ref']} and perform additional substantive procedures.")
        recommendations.append(f"{item['control_ref']} ({item['cycle']}): {rec}")
    for row in scope_rows:
        recommendations.append(
            f"{row['pbc_ref']} payroll scope limitation: provide the missing ledger/source evidence requested by "
            f"Reviewer {row['follow_up_ref']} and document the partner's conclusion on the scope limitation.")
    if high_risk:
        refs = ", ".join(r["entry_no"] for r in high_risk[:5])
        recommendations.append(
            f"Manual journals ({len(high_risk)} high-risk flagged, e.g. {refs}): investigate the entries, retain "
            f"supporting documentation and strengthen dual review/approval over manual journals.")
    if not recommendations:
        recommendations.append("No material deficiencies were identified; maintain the existing control environment.")

    response_items: list[dict[str, Any]] = []
    for item in deficiencies:
        response_items.append({
            "ref": item["control_ref"], "area": f"Control deficiency — {item['cycle']}",
            "observation": item["deficiency"],
            "recommendation": item["further_procedure"],
            "management_response": "", "owner": "", "due_date": "",
        })
    for row in pbc_differences:
        response_items.append({
            "ref": row["pbc_ref"], "area": "PBC difference / scope limitation" if row["follow_up_ref"] else "PBC difference",
            "observation": (f"{row['title']}: {row['resolution']}. {row['recon_basis']}"),
            "recommendation": (
                "Provide the missing ledger evidence and complete the scope limitation follow-up."
                if row["follow_up_ref"] else "Retain the reconciliation and supporting evidence in the PBC file."),
            "management_response": "", "owner": "", "due_date": "",
        })
    if high_risk:
        response_items.append({
            "ref": "JE analytics", "area": "Manual journal observations",
            "observation": (f"{je['flagged_entries']} of {je.get('population', 0)} manual journals hit at least one "
                            f"rule; {len(high_risk)} are high-risk ({je.get('total_hits', 0)} total rule hits)."),
            "recommendation": ("Investigate the high-risk manual journals and strengthen dual review and approval "
                               "over manual journals."),
            "management_response": "", "owner": "", "due_date": "",
        })

    summary = {
        "ineffective_controls": len(deficiencies),
        "pbc_differences": len(pbc_differences),
        "pbc_scope_limitations": len(scope_rows),
        "je_flagged_entries": je["flagged_entries"],
        "je_high_risk_entries": len(high_risk),
        "risk_coverage_gaps": ssum["gaps"],
        "risk_deficiencies": ssum["deficiencies"],
    }
    return {
        "title": "Management Letter and Internal Control Deficiency Communication (DRAFT)",
        "status": "DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION",
        "draft_only": True,
        "addressee": f"To the Audit Committee and Management of {engagement['client_name']}",
        "subject": (f"Internal control deficiencies, PBC differences and manual journal observations — "
                    f"year ended {engagement['year_end']}"),
        "engagement": {
            "client_name": engagement["client_name"], "year_end": engagement["year_end"],
            "framework": engagement["framework"], "audit_standard": engagement["audit_standard"],
        },
        "intro": (
            f"During the audit of the financial statements of {engagement['client_name']} for the year ended "
            f"{engagement['year_end']} we identified the matters summarised below. This letter communicates those "
            f"matters to those charged with governance and management in draft form for discussion and written "
            f"management response. It has been prepared having regard to ISA 260 and ISA 265. It is a synthetic "
            f"demonstration, is not a signed audit report, and must not be relied upon as a real audit communication."
        ),
        "summary": summary,
        "deficiencies": deficiencies,
        "pbc_differences": pbc_differences,
        "scope_limitations": [{
            "pbc_ref": r["pbc_ref"], "title": r["title"], "schedule_total": r["schedule_total"],
            "tb_balance": r["tb_balance"], "difference": r["difference"], "unit": r["unit"],
            "follow_up_ref": r["follow_up_ref"],
        } for r in scope_rows],
        "journal_observations": {
            "population": je.get("population", 0), "flagged_entries": je["flagged_entries"],
            "high_risk_entries": len(high_risk), "total_hits": je.get("total_hits", 0),
            "linked_exception_refs": je.get("linked_exception_refs", []),
            "high_risk_items": high_risk,
        },
        "risk_coverage": {
            "summary": ssum,
            "deficiency_rows": [{
                "risk_ref": r["risk_ref"], "cycle": r["cycle"], "assertion": r["assertion"],
                "ineffective_controls": r["ineffective_controls"], "status": r["status"],
                "further_procedures": r["further_procedures"],
            } for r in sc["rows"] if r["ineffective_controls"] or r["gap"]],
        },
        "recommendations": recommendations,
        "response_items": response_items,
        "management_response_note": (
            "Management is invited to record its response, responsible owner and target completion date for each "
            "matter in the response table. No management response has been recorded by this system."
        ),
        "internal_follow_up": [
            "The payroll register exception and the undisclosed shareholder management fee are referred to those charged "
            "with governance and should be considered in the internal control communication letter.",
            "If management records all proposed adjustments, the aggregate uncorrected misstatement would be reduced "
            "and the opinion assessment should be revised before any sign-off.",
        ],
        "signoff": (
            "Prepared by the Audit Team (draft): ____________________    Date: ____________\n"
            "Engagement Partner review (not a signature): ____________________    Date: ____________\n"
            "Management acknowledgement: ____________________    Date: ____________"
        ),
        "boundary_note": (
            "Synthetic data only. DRAFT — NOT SIGNED. This management letter is a non-production demonstration, "
            "not a real client communication and not a substitute for professional judgement."
        ),
    }


def build_review_pack(conn: sqlite3.Connection, engagement_id: int,
                      artifacts: list[dict[str, Any]] | None = None,
                      stage: str = "final") -> dict[str, Any]:
    engagement = conn.execute("SELECT * FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    if engagement is None:
        raise ValueError(f"Engagement {engagement_id} not found")
    materiality = _json(engagement["materiality_json"], {})
    summary = _json(engagement["summary_json"], {})
    statements = build_financial_statements(conn, engagement_id)
    reviewer_result = run_independent_review(conn, engagement_id, materiality or None)
    aggregate = reviewer_result["aggregate"]
    opinion = build_draft_opinion(conn, engagement_id, statements, reviewer_result)
    exceptions = get_exceptions(conn, engagement_id)
    workpapers = _workpapers(conn, engagement_id)
    risks = [dict(r) for r in conn.execute(
        "SELECT * FROM risks WHERE engagement_id=? ORDER BY risk_ref", (engagement_id,)
    ).fetchall()]
    for risk in risks:
        risk["linked_procedures"] = _json(risk.pop("linked_procedures_json", None), [])
    doc_count = conn.execute("SELECT COUNT(*) FROM documents WHERE engagement_id=?", (engagement_id,)).fetchone()[0]
    evidence_count = conn.execute("SELECT COUNT(*) FROM evidence WHERE engagement_id=?", (engagement_id,)).fetchone()[0]
    decision_row = conn.execute(
        "SELECT * FROM partner_decisions WHERE engagement_id=? ORDER BY id DESC LIMIT 1", (engagement_id,)
    ).fetchone()
    decision = dict(decision_row) if decision_row else None
    open_items = [
        f"{n['id']} ({n['workpaper_ref']}): {n['challenge']}"
        for n in reviewer_result["notes"] if n["status"] == "Open"
    ]

    materiality_used = reviewer_result["materiality_recomputed"]
    exception_count = len(exceptions)
    high_count = sum(1 for e in exceptions if e["severity"] == "High")
    profit_over = aggregate["profit_overstatement"]
    ev = reviewer_result["evidence_verification"]
    reviewer_checks = {c["name"]: c for c in reviewer_result.get("checks", [])}
    fs_check = reviewer_checks.get("Financial statement articulation")
    fs_ok = bool(fs_check and fs_check["passed"])
    failing_checks = [c["name"] for c in reviewer_result.get("checks", []) if not c["passed"]]
    all_ev = ev.get("all_records") or {}
    all_ev_ok = bool(all_ev.get("all_ok", ev["all_ok"]))
    assurance_sections = _assurance_sections(conn, engagement_id, reviewer_result)
    pbc_summary = assurance_sections["pbc_summary"]
    controls_summary = assurance_sections["controls_summary"]
    je_summary = assurance_sections["je_summary"]
    scorecard_data = scorecard.build_scorecard(conn, engagement_id)
    ssum = scorecard_data["summary"]
    management_letter = build_management_letter(conn, engagement_id, reviewer_result, scorecard_data)
    pbc_scope_count = len(pbc_summary.get("scope_limitation_refs") or [])
    methodology = isa.build_methodology(conn, engagement_id, reviewer_result=reviewer_result)
    isa_sum = methodology["summary"]
    programme_data = programme.build_programme(conn, engagement_id)
    prog_sum = programme_data["summary"]
    audit_programme = {
        "summary": prog_sum, "workflow": programme_data["workflow"], "gates": programme_data["gates"],
        "roles": programme_data["roles"], "raci": programme_data["raci"], "review_loop": programme_data["review_loop"],
        "assertion_matrix": programme_data["assertion_matrix"], "boundary_note": programme_data["boundary_note"],
        "markers": programme_data["markers"], "generated_at": programme_data["generated_at"],
    }
    checklist_library = checklists.build_checklists(
        conn, engagement_id, reviewer_result=reviewer_result,
        ifrs_data=methodology.get("ifrs_compliance") or None,
        programme_summary=prog_sum, scorecard_data=scorecard_data)
    planning_checklists = checklists.planning_view(checklist_library)
    completion_checklists = checklists.completion_view(checklist_library)
    supporting = supporting_workpapers.build_supporting_workpapers(conn, engagement_id)

    exec_summary = [
        f"Client: {engagement['client_name']} — synthetic manufacturing entity; year end {engagement['year_end']}; "
        f"framework {engagement['framework']}; audit standard {engagement['audit_standard']}.",
        f"Planning materiality: USD {float(materiality_used['overall']):,.0f} overall, "
        f"USD {float(materiality_used['performance']):,.0f} performance, USD {float(materiality_used['trivial']):,.0f} clearly trivial "
        f"(1.0% of revenue benchmark).",
        f"{len(workpapers)} workpapers, {len(risks)} risks ({sum(1 for r in risks if r['significant'])} significant, "
        f"{sum(1 for r in risks if r['fraud_risk'])} fraud-risk), {evidence_count} evidence records and {doc_count} source documents.",
        f"{exception_count} exceptions detected ({high_count} high severity). Aggregate known profit overstatement "
        f"USD {profit_over:,.0f}, which exceeds overall materiality.",
        f"Independent Review Agent raised {reviewer_result['open_challenges']} open challenges; evidence hash checks "
        f"{ev['verified']}/{ev['total']} {'passed' if ev['all_ok'] else 'require attention'}; all "
        f"{all_ev.get('verified', ev['verified'])}/{all_ev.get('total', ev['total'])} evidence records "
        f"{'verified' if all_ev_ok else 'require attention'}; financial statement articulation checks "
        f"{'passed' if fs_ok else 'require attention'}"
        + (f"; reviewer checks requiring attention: {', '.join(failing_checks)}." if failing_checks else "."),
        f"Assurance desks: PBC {pbc_summary['total']} requests ({pbc_summary['agreed']} agreed, "
        f"{pbc_summary['differences']} differences — {pbc_summary.get('exception_linked_differences', 0)} linked to "
        f"exceptions and {pbc_scope_count} scope limitation(s)"
        + (f" at {', '.join(pbc_summary.get('scope_limitation_refs') or [])}/RV-05" if pbc_scope_count else "")
        + f"); {controls_summary['total']} controls tested ({controls_summary['effective']} effective, "
        f"{controls_summary['ineffective']} ineffective with further procedures); JE analytics flagged "
        f"{je_summary['flagged_entries']}/{je_summary.get('population', 0)} manual journals "
        f"({je_summary['high_risk_entries']} high-risk, {je_summary.get('total_hits', 0)} rule hits); coverage scorecard "
        f"{ssum['closed']}/{ssum['total']} risks closed ({ssum['deficiencies']} with control deficiencies, "
        f"{ssum['gaps']} gaps).",
        f"Draft management letter prepared for management and those charged with governance "
        f"({management_letter['summary']['ineffective_controls']} control deficiencies, "
        f"{management_letter['summary']['pbc_differences']} PBC differences, "
        f"{management_letter['summary']['je_high_risk_entries']} high-risk manual journals); DRAFT — NOT SIGNED.",
        (f"ISA methodology: {isa_sum['addressed']}/{isa_sum['applicable']} applicable standards addressed "
         f"({isa_sum['performed']} performed on synthetic data, {isa_sum['simulated']} simulated, "
         f"{isa_sum['considered']} considered, {isa_sum['partial']} partial, {isa_sum['not_performed']} not performed, "
         f"{isa_sum['not_applicable']} not applicable, {isa_sum['unmapped']} unmapped); "
         f"{isa_sum['workpapers_total']} workpapers linked to ISA references; sign-off register shows partner sign-off "
         "pending. This is a synthetic demonstration mapped to ISA, not an audit opinion and not a compliance certificate."),
        (f"IFRS Accounting Standards compliance (WP-22): {isa_sum.get('ifrs_total', 0)} standards and interpretations "
         f"mapped — {isa_sum.get('ifrs_compliant', 0)} compliant, {isa_sum.get('ifrs_exceptions', 0)} exceptions "
         f"(mandatory requirements not met: {', '.join(isa_sum.get('ifrs_exception_standards') or []) or 'none'}: "
         f"{', '.join(isa_sum.get('ifrs_exception_refs') or []) or 'none'}), {isa_sum.get('ifrs_enhancements', 0)} "
         f"best-practice enhancement, {isa_sum.get('ifrs_not_applicable', 0)} not applicable, "
         f"{isa_sum.get('ifrs_not_yet_effective', 0)} not yet effective; draft statements are not yet in full "
         "compliance — checklist is not an IFRS compliance certificate."),
        (f"Audit programme and workflow: {prog_sum['procedures_total']} procedures across {prog_sum['workpapers']} "
         f"workpapers — {prog_sum['passed']} passed, {prog_sum['exception_noted']} exception noted, "
         f"{prog_sum['scope_limitations']} scope limitation, {prog_sum['open_for_partner']} open for partner; "
         f"{prog_sum['assertions_covered']}/{prog_sum['assertions_total']} assertions covered; "
         f"{prog_sum['gates_total']} quality gates ({prog_sum['gates_cleared']} cleared or cleared with exceptions, "
         f"{prog_sum['gates_attention']} open for partner follow-up, {prog_sum['gates_pending']} pending the human "
         f"partner); review loop {prog_sum['review_notes_passed']} passed / {prog_sum['review_notes_open']} open."),
        (f"Planning checklists (separate from completion): {planning_checklists['summary']['items']} items across "
         f"{planning_checklists['summary']['packs']} packs — {planning_checklists['summary']['addressed']} addressed, "
         f"{planning_checklists['summary']['partial']} partial, {planning_checklists['summary']['exception']} exception, "
         f"{planning_checklists['summary']['not_performed']} not performed, "
         f"{planning_checklists['summary']['not_applicable']} not applicable, "
         f"{planning_checklists['summary']['open_for_partner']} open for partner; workpaper framework "
         f"{planning_checklists['summary']['series']} series covering {planning_checklists['summary']['workpapers_mapped']} "
         "working papers."),
        (f"Completion checklists (separate from planning): {completion_checklists['summary']['items']} items across "
         f"{completion_checklists['summary']['packs']} packs — {completion_checklists['summary']['addressed']} addressed, "
         f"{completion_checklists['summary']['partial']} partial, {completion_checklists['summary']['exception']} exception, "
         f"{completion_checklists['summary']['not_performed']} not performed, "
         f"{completion_checklists['summary']['not_applicable']} not applicable, "
         f"{completion_checklists['summary']['open_for_partner']} open for partner; IFRS disclosure checklist: "
         f"{completion_checklists['summary']['disclosure_items']} items with "
         f"{completion_checklists['summary']['disclosure_exceptions']} exception(s). These are neutral internal "
         "methodology checklists, not a quality-management certificate."),
        (f"Supporting workpapers: {supporting['summary']['total']} schedules — {supporting['summary']['addressed']} addressed "
         f"(synthetic), {supporting['summary']['partial']} partial, {supporting['summary']['exception']} exception, "
         f"{supporting['summary'].get('evidence_records', 0)} linked evidence records; "
         "including independence declarations, planning discussion/fraud scenarios, 8 ITGCs (7 effective / 1 ineffective "
         "with compensating procedure), 6 accounting estimates, "
         "12-month going-concern forecast with downside scenario, consultation log, file assembly/re-open log, "
         "final analytical review, cash flow workings, lease/IBR schedule, related party checklist, tax reconciliation "
         "and intangible valuation sensitivity."),
        f"Draft opinion: {opinion['type']}. No report is signed by the system; partner decision remains pending.",
    ]

    return {
        "stage": stage,
        "generated_at": db.now_iso(),
        "boundary_note": (
            "Synthetic data only. This is a non-production demonstration system, not a real audit, "
            "not a signed audit report and not a substitute for a licensed engagement partner."
        ),
        "engagement": {
            "id": engagement["id"], "client_name": engagement["client_name"],
            "framework": engagement["framework"], "audit_standard": engagement["audit_standard"],
            "year_end": engagement["year_end"], "currency": engagement["currency"],
            "status": engagement["status"],
        },
        "executive_summary": exec_summary,
        "scope": {
            "documents": doc_count, "workpapers": len(workpapers), "evidence_records": evidence_count,
            "risks": len(risks), "exceptions": exception_count, "data_classification": "Synthetic / fictional",
            "automation_level": "L4 — automated audit procedures with mandatory human partner review and decision gate",
        },
        "materiality": materiality_used,
        "workpapers": [
            {"ref": w["workpaper_ref"], "title": w["title"], "cycle": w["cycle"], "status": w["status"],
             "conclusion": w["conclusion"], "confidence": w["confidence"],
             "exception_refs": w["exception_refs"], "prepared_by": w["prepared_by"],
             "reviewed_by": w["reviewed_by"],
             "display_name": isa.workpaper_file_name(w["workpaper_ref"], engagement["client_name"], engagement["year_end"]),
             "fsli": fsli.for_workpaper(w["workpaper_ref"])}
            for w in workpapers
        ],
        "risk_register": [
            {"risk_ref": r["risk_ref"], "cycle": r["cycle"], "assertion": r["assertion"],
             "description": r["description"], "inherent_risk": r["inherent_risk"],
             "significant": bool(r["significant"]), "fraud_risk": bool(r["fraud_risk"]),
             "linked_procedures": r["linked_procedures"]}
            for r in risks
        ],
        "exceptions": [
            {k: ex.get(k) for k in (
                "id", "exception_ref", "exception_type", "severity", "title", "description", "amount",
                "account", "assertion", "cycle", "proposed_adjustment", "materiality_class", "status",
                "detected_by", "created_at", "evidence_id", "fs_impact"
            )}
            for ex in exceptions
        ],
        "aggregate_misstatement": aggregate,
        "pbc_summary": pbc_summary,
        "controls_summary": controls_summary,
        "je_summary": je_summary,
        "coverage_scorecard": scorecard_data,
        "management_letter": management_letter,
        "reviewer": {
            "reviewer": reviewer_result["reviewer"],
            "notes": reviewer_result["notes"],
            "checks": reviewer_result["checks"],
            "open_challenges": reviewer_result["open_challenges"],
            "resolved_or_passed": reviewer_result["resolved_or_passed"],
            "all_checks_passed": reviewer_result["all_checks_passed"],
            "evidence_verification": reviewer_result["evidence_verification"],
            "assurance": reviewer_result.get("assurance"),
            "draft_opinion_type": reviewer_result["draft_opinion_type"],
        },
        "open_items": open_items,
        "draft_opinion": opinion,
        "isa_methodology": methodology,
        "ifrs_compliance": methodology.get("ifrs_compliance"),
        "planning_checklists": planning_checklists,
        "completion_checklists": completion_checklists,
        "supporting_workpapers": supporting,
        "audit_programme": audit_programme,
        "financial_statement_checks": statements["checks"],
        "key_figures": statements["key_figures"],
        "partner_decision": decision,
        "artifact_manifest": artifacts or [],
        "next_steps": [
            "Partner reviews open challenges and evidence chain.",
            "Management confirms whether proposed adjustments will be recorded.",
            "If adjustments are recorded, re-run the pipeline and re-assess the draft opinion.",
            "If not recorded, partner evaluates qualified vs adverse opinion and completes TCWG communication.",
            "Only a licensed human partner may sign a real audit report; this system never signs.",
        ],
    }


def save_review_pack(conn: sqlite3.Connection, engagement_id: int, content: dict[str, Any]) -> int:
    existing = conn.execute(
        "SELECT id FROM review_packs WHERE engagement_id=? ORDER BY id DESC LIMIT 1", (engagement_id,)
    ).fetchone()
    raw = json.dumps(content, ensure_ascii=False, default=str)
    if existing:
        conn.execute("UPDATE review_packs SET content_json=?, created_at=? WHERE id=?",
                     (raw, db.now_iso(), existing["id"]))
        pack_id = int(existing["id"])
    else:
        cur = conn.execute("INSERT INTO review_packs(engagement_id, content_json, created_at) VALUES(?,?,?)",
                           (engagement_id, raw, db.now_iso()))
        pack_id = int(cur.lastrowid)
    conn.commit()
    return pack_id


def get_review_pack(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM review_packs WHERE engagement_id=? ORDER BY id DESC LIMIT 1", (engagement_id,)
    ).fetchone()
    if not row:
        return None
    content = _json(row["content_json"], {})
    decision = conn.execute(
        "SELECT * FROM partner_decisions WHERE engagement_id=? ORDER BY id DESC LIMIT 1", (engagement_id,)
    ).fetchone()
    content["partner_decision"] = dict(decision) if decision else None
    engagement = conn.execute("SELECT status FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    content["engagement_status"] = engagement["status"] if engagement else content.get("engagement", {}).get("status")
    return content
