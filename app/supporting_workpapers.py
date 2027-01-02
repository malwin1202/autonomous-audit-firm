# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Supporting workpapers that close specific planning and completion gaps.

These are auditor-prepared supporting schedules for the synthetic
engagement.  They do not change the 43 main workpapers or the 179 programme
procedures; they add traceable work on independence, planning discussion and
fraud scenarios, time budget, IT general controls, accounting estimates,
going concern, consultation, file assembly, final analytical review, cash
flow workings, leases, related parties, tax and intangible valuation.

All wording is neutral English. Everything is synthetic and no report is
ever signed by the system.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from . import audit_wording, db, isa, statements


def _sw(name: str, heading: str, title: str, phase: str, status: str,
        linked: list[str], summary: str, tables: list[dict[str, Any]], conclusion: str,
        finding: str = "") -> dict[str, Any]:
    d = {
        "name": name, "heading": heading, "title": title, "phase": phase, "status": status,
        "linked_workpapers": linked, "summary": summary, "tables": tables,
        "conclusion": audit_wording.polish_supporting_conclusion(name, conclusion, status),
        "prepared_by": "Synthetic preparer role - engagement team (no real individual)",
        "reviewed_by": "Pending - human partner review (L4 gate); the system never signs",
        "prepared_at": "2026-04-24", "reviewed_at": None,
        "boundary": "Synthetic demonstration supporting workpaper; not a real audit record; never signed by the system.",
    }
    if finding:
        d["finding"] = finding
    return d


def _t(title: str, columns: list[str], rows: list[list[Any]]) -> dict[str, Any]:
    return {"title": title, "columns": columns, "rows": rows}


# ---------------------------------------------------------------------------
# Supporting-workpaper evidence: every assertion stated as obtained/inspected
# is linked to a synthetic source document, a row locator, an excerpt and the
# document SHA-256.  Evidence records are written to the same evidence table as
# the exception, PBC, control and journal evidence.
# ---------------------------------------------------------------------------
def _ev(wp: str, assertion: str, filename: str, locator: str, excerpt: str) -> dict[str, str]:
    return {"wp": wp, "assertion": assertion, "filename": filename, "locator": locator, "excerpt": excerpt}


SUPPORTING_EVIDENCE: list[dict[str, str]] = [
    # Independence, conflicts and non-audit services
    _ev("Independence, conflicts and non-audit services", "Engagement Partner independence declaration",
        "independence_declarations.csv", "row 1 (Engagement Partner)",
        "Annual independence and ethics declaration; financial interests: None; conflict check: No conflicts identified; result: Passed"),
    _ev("Independence, conflicts and non-audit services", "Audit Manager independence declaration",
        "independence_declarations.csv", "row 2 (Audit Manager)",
        "Engagement independence declaration; financial interests: None; conflict check: No conflicts identified; result: Passed"),
    _ev("Independence, conflicts and non-audit services", "No non-audit services provided",
        "non_audit_services_register.csv", "row 1",
        "Audit and audit-related services only; audit only; no self-review, advocacy or management threat; no non-audit services provided"),
    _ev("Independence, conflicts and non-audit services", "Audit fee USD 85,000",
        "fee_schedule.csv", "row 1 (Audit fee)",
        "Audit fee - statutory audit of the financial statements: USD 85,000; included in operating expenses"),
    _ev("Independence, conflicts and non-audit services", "No non-audit, contingent or overdue fees",
        "fee_schedule.csv", "rows 2-4",
        "Non-audit services USD 0; contingent or success fees USD 0; overdue fees at year-end USD 0"),
    # Planning discussion and fraud scenarios
    _ev("Planning discussion and fraud scenarios", "Fraud scenarios and planned responses",
        "fraud_planning_memo.txt", "Fraud scenarios considered",
        "Four fraud scenarios (revenue cut-off, unsupported capex, ghost employee, management override) mapped to planned responses; desk-based synthetic record, not a live interview"),
    # ITGC
    _ev("ITGC", "ITGC-02 leaver access ineffective",
        "itgc_test_sheet.csv", "row ITGC-02",
        "Leaver access removed within 24 hours: Ineffective - leaver account active 14 days after termination (Sep 2025); 4 journals reviewed with no misstatement"),
    _ev("ITGC", "7 of 8 ITGCs effective",
        "itgc_test_sheet.csv", "rows ITGC-01 to ITGC-08",
        "8 ITGCs tested across access, change, operations and segregation of duties: 7 Effective; ITGC-02 Ineffective"),
    # Accounting estimates
    _ev("Accounting estimates", "Depreciation recalculation FA-2021-003 (CJE-03)",
        "fixed_asset_register.csv", "row FA-2021-003",
        "Office fit-out: recorded depreciation USD 86,400 vs recalculated USD 90,000 - USD 3,600 under-recorded (CJE-03)"),
    _ev("Accounting estimates", "Inventory count and NRV",
        "inventory_count_nrv.csv", "Total row",
        "Carrying amount USD 2,100,000; NRV above cost for raw materials, work in progress and finished goods; agrees to TB 1200"),
    _ev("Accounting estimates", "Deferred tax temporary-difference schedule",
        "deferred_tax_schedule.csv", "Total row",
        "Temporary differences USD 1,000,000 x 20% = USD 200,000; agrees to TB 2500"),
    _ev("Accounting estimates", "Lease term and discount rate",
        "lease_agreement.txt", "Payments",
        "Non-cancellable term ends 31 December 2037; annual principal instalments of USD 50,000 plus interest at 5.4% on the outstanding liability; 12 instalments remain at 31 December 2025"),
    _ev("Accounting estimates", "Intangible impairment headroom",
        "management_expert_valuation_report.txt", "Section 2 / Section 3",
        "Recoverable amount USD 13.8 million vs carrying amount USD 12.4 million; discount rate 11.0%; indefinite useful life asserted"),
    # Going concern
    _ev("Going Concern", "Subsequent management accounts January-February 2026",
        "subsequent_management_accounts.txt", "Summary table",
        "Cash at bank USD 2,390,000 (Jan 2026) and USD 2,445,000 (Feb 2026); revenue and margins in line with budget; no covenant breach"),
    _ev("Going Concern", "Board minutes 18 February 2026",
        "board_minutes.txt", "Board minutes - 18 February 2026",
        "No material subsequent events, litigation or going-concern uncertainties identified"),
    _ev("Going Concern", "12-month forecast base and downside",
        "going_concern_forecast.csv", "Closing cash / Net cash movement",
        "Base case closing cash USD 2,255,000; downside closing cash USD 1,925,000; both positive"),
    # Consultation and differences of opinion
    _ev("Consultation and differences of opinion", "Consultation CONS-01 revenue cut-off",
        "consultation_log.csv", "row CONS-01",
        "Revenue not recognised in 2025; CJE-01 USD 180,000; carried to Basis for Qualified Opinion"),
    _ev("Consultation and differences of opinion", "Difference DIFF-02 payroll scope limitation",
        "consultation_log.csv", "row DIFF-02",
        "Payroll ledger scope limitation (PBC-20 / EX-06) referred to partner; documented as a scope limitation, not material and not pervasive"),
    # File assembly and retention
    _ev("File assembly and retention", "File assembly and retention log",
        "file_assembly_log.txt", "File assembly log",
        "43 main workpapers and 16 supporting workpapers indexed; 26 deliverables; audit log hash chain valid; final lock pending human partner sign-off"),
    # Final analytical review
    _ev("Final analytical review", "Revenue agrees to trial balance",
        "trial_balance.csv", "account 4000 Revenue",
        "Revenue USD 18,000,000; prior-year revenue USD 16,800,000 per prior_year_pl.csv"),
    _ev("Final analytical review", "Operating expenses agree to trial balance",
        "trial_balance.csv", "account 6000 Operating expenses",
        "Operating expenses USD 4,200,000; audited USD 4,350,000 after CJE-02 debit USD 150,000 only"),
    _ev("Final analytical review", "Prior-year comparatives",
        "prior_year_pl.csv", "Finance costs / Income tax expense",
        "Finance costs USD 180,000; income tax expense USD 320,000; revenue USD 16,800,000"),
    # Cash flow workings
    _ev("Cash flow workings", "Cash at bank per trial balance",
        "trial_balance.csv", "account 1000 Cash and cash equivalents",
        "Cash and cash equivalents USD 2,335,000 (2024: USD 2,300,000)"),
    _ev("Cash flow workings", "Cash movements in the general ledger",
        "gl_entries.csv", "account 1000",
        "Cash movements include customer receipts, vendor payments, interest, tax and the USD 50,000 lease principal repayment"),
    _ev("Cash flow workings", "Bank statement closing balance",
        "bank_statement.csv", "last row 2025-12-31",
        "Closing bank statement balance USD 2,285,000; reconciles to GL cash USD 2,335,000 after deposit in transit USD 80,000 and outstanding cheque USD 30,000"),
    # Lease liabilities and IBR
    _ev("Lease liabilities and IBR", "Lease term and interest rate",
        "lease_agreement.txt", "Non-cancellable term / Payments",
        "Non-cancellable term ends 31 December 2037; annual principal instalments of USD 50,000 plus interest at 5.4% on the outstanding liability; 12 instalments remain"),
    _ev("Lease liabilities and IBR", "Lease roll-forward includes interest unwinding",
        "lease_schedule.csv", "row 2025",
        "Opening USD 650,000 + interest USD 35,100 - interest paid USD 35,100 - principal paid USD 50,000 = closing USD 600,000"),
    _ev("Lease liabilities and IBR", "Lease principal payment agrees to the bank statement",
        "bank_statement.csv", "row LEASE-PAY-01",
        "20 December 2025 lease liability payment USD 50,000"),
    # Related party checklist
    _ev("Related party checklist", "Aurora management fee in register",
        "related_parties.csv", "row Aurora Holdings Ltd",
        "Aurora Holdings Ltd (40% shareholder): management fee USD 60,000"),
    _ev("Related party checklist", "Draft Note 14 omits the Aurora fee",
        "related_party_disclosures.csv", "row Key management personnel",
        "Only KMP compensation USD 420,000 disclosed; no disclosure for Aurora Holdings Ltd USD 60,000 (CJE-05 disclosure-only)"),
    _ev("Related party checklist", "Aurora confirmation",
        "related_party_confirmations.csv", "row Aurora Holdings Ltd",
        "Confirms management fee USD 60,000 for 2025; no other balances"),
    _ev("Related party checklist", "KMP confirmation",
        "related_party_confirmations.csv", "row Key management personnel",
        "Confirms compensation USD 420,000; no loans, guarantees or other interests"),
    # Tax reconciliation and compliance
    _ev("Tax reconciliation and compliance", "2025 tax return",
        "tax_return_2025.txt", "Taxable profit",
        "Taxable profit USD 1,750,000; tax at 20% USD 350,000; filed within the filing deadline"),
    _ev("Tax reconciliation and compliance", "Notice of assessment",
        "notice_of_assessment_2025.txt", "Tax assessed",
        "Taxable profit assessed USD 1,750,000; tax assessed USD 350,000; no additional tax, penalty or interest"),
    _ev("Tax reconciliation and compliance", "Deferred tax schedule",
        "deferred_tax_schedule.csv", "Total row",
        "Temporary differences USD 1,000,000 x 20% = USD 200,000; agrees to TB 2500"),
    _ev("Tax reconciliation and compliance", "Audited effective tax rate",
        "trial_balance.csv", "account 8000 Income tax expense",
        "Income tax expense USD 350,000; with audited profit before tax USD 1,301,675 the effective tax rate is 26.9% (draft PBT USD 1,608,275: 21.8%); current tax unchanged per tax computation"),
    # Intangible valuation and ownership
    _ev("Intangible valuation and ownership", "Asset purchase agreement and legal title",
        "asset_purchase_agreement.txt", "Consideration / Legal title",
        "Consideration USD 500,000; legal title transferred on 1 January 2024; indefinite useful life asserted by management"),
    _ev("Intangible valuation and ownership", "Management expert valuation report",
        "management_expert_valuation_report.txt", "Section 2 / Section 3",
        "Value in use: recoverable amount USD 13.8 million vs carrying amount USD 12.4 million; discount rate 11.0%; no sensitivity analysis presented; indefinite useful life and no amortisation"),
    # External confirmations
    _ev("External confirmations", "Supplier confirmations",
        "supplier_confirmations.csv", "Total row",
        "Five largest suppliers USD 1,310,000 (70.8% of AP ledger): 4 replies agree; 1 no reply - supplier statement and post-year-end payments agree"),
    _ev("External confirmations", "Bank confirmation",
        "bank_confirmation.csv", "row 1",
        "Synthetic Bank Ltd account 100-2025-888: balance USD 2,285,000 at 31 December 2025; no overdraft or guarantee"),
    _ev("External confirmations", "Lender confirmation",
        "lender_confirmation.txt", "Principal / Interest",
        "Term loan principal USD 1,500,000; floating rate, effective 7.66% for 2025 (12 x USD 9,575 = USD 114,900); repayment USD 300,000 on 2 January 2025; no covenant breach"),
    _ev("External confirmations", "Accounts receivable confirmations",
        "ar_confirmations.csv", "row CONF-AR-2025-01",
        "Vega Automotive Ltd: balance per books USD 1,012,000 vs confirmation USD 832,000; difference USD 180,000 (INV-2025-0912; CJE-01)"),
    # Prepayments and operating expense support
    _ev("Prepayments and operating expense support", "Prepayment invoices",
        "prepayment_invoices.csv", "Total row",
        "Prepaid insurance USD 180,000 and prepaid software USD 120,000; total USD 300,000 covering 2026; agrees to TB 1300"),
    _ev("Prepayments and operating expense support", "Audit fee invoice",
        "audit_fee_invoice.txt", "Audit fee / Non-audit services",
        "Audit fee USD 85,000; non-audit services USD 0; no contingent or overdue fees"),
    _ev("Prepayments and operating expense support", "Operating expense accruals in the general ledger",
        "gl_entries.csv", "OPEX-ACC-2025 monthly accruals",
        "12 monthly operating expense accruals of USD 350,000 = USD 4,200,000 (TB account 6000)"),
    # Materiality and risk assessment
    _ev("Materiality and risk assessment", "Revenue benchmark per trial balance",
        "trial_balance.csv", "account 4000 Revenue",
        "Revenue USD 18,000,000; overall materiality USD 180,000 at 1.0%; performance materiality USD 135,000; clearly trivial USD 9,000"),
    _ev("Materiality and risk assessment", "Risk register (11 risks)",
        "risk_register.csv", "rows R-01 to R-11",
        "11 risks recorded: 7 significant, 5 fraud-related; risk matrix agrees to the register"),
]


def ensure_supporting_evidence(conn: sqlite3.Connection, engagement_id: int) -> int:
    """Create the supporting-workpaper evidence records once per engagement.

    Idempotent: if the engagement already has supporting evidence rows nothing
    is inserted.  Records are only created where the synthetic source document
    has been registered for the engagement.
    """
    existing = conn.execute(
        "SELECT COUNT(*) FROM supporting_evidence WHERE engagement_id=?", (engagement_id,)
    ).fetchone()[0]
    if existing:
        return 0
    created = 0
    for item in SUPPORTING_EVIDENCE:
        doc = conn.execute(
            "SELECT id, sha256 FROM documents WHERE engagement_id=? AND filename=?",
            (engagement_id, item["filename"]),
        ).fetchone()
        if doc is None:
            continue
        cur = conn.execute(
            "INSERT INTO evidence(engagement_id, document_id, filename, locator, excerpt, reliability, sha256, created_at)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (engagement_id, doc["id"], item["filename"], item["locator"], item["excerpt"],
             "Supporting workpaper evidence (synthetic source document)", doc["sha256"], db.now_iso()),
        )
        ev_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO supporting_evidence(engagement_id, evidence_id, workpaper_name, assertion, locator, created_at)"
            " VALUES(?,?,?,?,?,?)",
            (engagement_id, ev_id, item["wp"], item["assertion"], item["locator"], db.now_iso()),
        )
        created += 1
    return created


def _supporting_evidence_rows(conn: sqlite3.Connection, engagement_id: int) -> dict[str, list[dict[str, Any]]]:
    rows = conn.execute(
        "SELECT se.workpaper_name, se.assertion, se.evidence_id, ev.filename, ev.locator, ev.excerpt, ev.sha256"
        " FROM supporting_evidence se JOIN evidence ev ON ev.id = se.evidence_id"
        " WHERE se.engagement_id=? ORDER BY se.id", (engagement_id,),
    ).fetchall()
    out: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        out.setdefault(r["workpaper_name"], []).append({
            "evidence_id": int(r["evidence_id"]), "assertion": r["assertion"], "filename": r["filename"],
            "locator": r["locator"], "excerpt": r["excerpt"], "sha256": r["sha256"],
        })
    return out


def build_supporting_workpapers(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    eng = conn.execute("SELECT * FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    if eng is None:
        return None
    st = statements.build_financial_statements(conn, engagement_id)
    cf = st.get("cash_flows", {})
    kf = st.get("key_figures", {})
    cf_rows = []
    for section in ("operating", "investing", "financing"):
        for line in cf.get(section, []):
            cf_rows.append([section.title(), line.get("label", ""), float(line.get("current", 0)),
                            float(line.get("prior", 0)), line.get("kind", "")])
    for key in ("net_change", "opening_cash", "closing_cash"):
        line = cf.get(key, {})
        cf_rows.append(["Summary", line.get("label", ""), float(line.get("current", 0)),
                        float(line.get("prior", 0)), line.get("kind", "")])

    pl = {row["label"]: row for row in st["profit_or_loss"]}
    draft_revenue = float(pl["Revenue"]["current"])
    prior_revenue = float(pl["Revenue"]["prior"])
    draft_pbt = float(pl["Profit before tax"]["current"])
    prior_pbt = float(pl["Profit before tax"]["prior"])
    draft_tax = abs(float(pl["Income tax expense"]["current"]))
    prior_tax = abs(float(pl["Income tax expense"]["prior"]))
    audited_revenue = round(draft_revenue - 180_000.0, 2)
    audited_pbt = round(draft_pbt - 306_600.0, 2)
    audited_profit = round(audited_pbt - draft_tax, 2)
    etr_draft = draft_tax / draft_pbt
    etr_audited = draft_tax / audited_pbt
    etr_prior = prior_tax / prior_pbt
    rev_growth_aud = audited_revenue / prior_revenue - 1.0
    tax_taxable = draft_tax / 0.20
    ld = st.get("lease_disclosure") or {}
    lm = ld.get("maturity_2025") or {}

    wps: list[dict[str, Any]] = [
        _sw("Independence, conflicts and non-audit services", "Independence, conflicts and non-audit services declaration", "Independence, conflicts and non-audit services declaration", "Planning",
            "Addressed (synthetic)", ["WP-15"],
            "Synthetic role-based independence declarations (no real individuals), conflict-check record and partner rotation/cooling-off status for the engagement partner, manager and team roles; non-audit services register confirms no non-audit services.",
            [
                _t("Declarations (synthetic)", ["Synthetic role", "Declaration", "Financial interests", "Conflict check", "Result"], [
                    ["Engagement Partner (synthetic role)", "Annual independence and ethics declaration", "None", "No conflicts identified", "Passed"],
                    ["Audit Manager (synthetic role)", "Engagement independence declaration", "None", "No conflicts identified", "Passed"],
                    ["Audit Senior 1-3 (synthetic roles)", "Engagement team confirmation", "None", "No conflicts identified", "Passed"],
                ]),
                _t("Non-audit services register", ["Service", "Provided?", "Threat assessment", "Conclusion"], [
                    ["Audit and audit-related services only", "Audit only", "No self-review, advocacy or management threat", "No non-audit services — A-05 not applicable"],
                ]),
                _t("Fee schedule", ["Fee category", "Amount (USD)", "Conclusion"], [
                    ["Audit fee — statutory audit of the financial statements", 85000, "Included in operating expenses; no separate note disclosure required for a non-listed entity"],
                    ["Non-audit services", 0, "None provided — independence not threatened"],
                    ["Contingent or success fees", 0, "None"],
                    ["Overdue fees at year-end", 0, "None outstanding"],
                ]),
                _t("Partner rotation and cooling-off (synthetic)", ["Role", "Rotation / cooling-off status", "Result"], [
                    ["Engagement Partner (synthetic role)", "Synthetic role only; no real individual or rotation clock tracked",
                     "Limitation — partner rotation and cooling-off monitoring remain a manual firm procedure"],
                    ["Audit Manager (synthetic role)", "Not a signing partner; rotation declaration not applicable",
                     "N/A — rationale recorded: manager rotation is a firm policy matter outside this synthetic file"],
                ]),
            ],
            "Synthetic role-based declarations are complete for the engagement team; no financial interests, relationships or non-audit services were identified. The declarations are synthetic source records (independence_declarations.csv, fee_schedule.csv, non_audit_services_register.csv); external registry and background screening remains a manual firm procedure (A-02 not performed). Partner rotation and cooling-off monitoring are not simulated and remain manual firm procedures.",
            "No independence exception identified on the synthetic declarations."),
        _sw("Planning discussion and fraud scenarios", "Planning discussion and fraud scenario memorandum", "Planning discussion and fraud scenario memorandum", "Planning",
            "Addressed (synthetic)", ["WP-16", "WP-17", "WP-04", "WP-06", "WP-07"],
            "Desk-based engagement planning discussion and fraud scenario record covering revenue recognition, management override, unsupported capital expenditure and ghost employees; each scenario is mapped to a planned response and actual result.",
            [
                _t("Fraud scenarios and responses", ["Scenario", "Red flag / indicator", "Planned response", "Result"], [
                    ["Revenue cut-off", "Manual revenue journal around year-end posted by ADMIN", "Cut-off and contract testing; JE rules R01/R02", "Exception found — INV-2025-0912 USD 180,000; CJE-01"],
                    ["Unsupported capital expenditure", "Asset addition without capex invoice or count record", "Vouch additions to invoices and physical count; depreciation recomputation", "Exception found — FA-2025-004 USD 150,000; CJE-02"],
                    ["Ghost employee", "Payroll record without HR master link or supporting bank account", "Match payroll to HR master and bank account; recalculate pay", "Possible misstatement — EMP-999 USD 12,000 (EX-06, pending payroll ledger)"],
                    ["Management override", "Unusual manual journals at year-end or unusual users", "Full-population JE analytics with 10 rules", "96 journals analysed; 31 flagged; 9 high-risk; exception above captured"],
                ]),
                _t("Discussion participants (roles)", ["Role", "Contribution"], [
                    ["Engagement Partner", "Fraud risk focus and challenge of management estimates"],
                    ["Audit Manager", "Significant risks, materiality and supervision plan"],
                    ["Team / Agents", "Cycle-level fraud indicators and data analytics"],
                ]),
                _t("Entity-level controls assessment", ["Component", "Assessment", "Result"], [
                    ["Control environment", "Board and Audit Committee oversight; CFO and Financial Controller review; code of conduct inquiry; role-based access in the finance system",
                     "No exception noted; desk-based assessment only"],
                    ["Risk assessment", "Board-approved budget; risk register with 11 risks; fraud scenarios documented in this workpaper",
                     "Basis for WP-16 strategy and WP-17 risk assessment"],
                    ["Information system and communication", "Synthetic ERP; GL and manual journal extract; monthly close and reporting calendar",
                     "Responsive analytics in WP-13; ITGC assessment in the ITGC supporting workpaper"],
                    ["Control activities", "C-01 to C-20 tested in WP-12; authorisation limits, reconciliations and segregation of duties considered",
                     "5 controls ineffective; further procedures recorded in WP-12"],
                    ["Monitoring", "Internal audit report IA-01 to IA-03 and Audit Committee reporting reviewed in WP-25",
                     "Internal audit used as corroborating evidence only"],
                ]),
            ],
            "Fraud scenarios were discussed and mapped to responses; all three main scenarios were corroborated by subsequent testing. Discussion is desk-based synthetic evidence, not a live interview (R-07 remains partial). Entity-level controls were assessed at a summary level and linked to WP-12, WP-13, WP-17 and WP-25.",
            "Three fraud scenarios resulted in identified exceptions or possible misstatement; responses documented."),
        _sw("ITGC", "IT general controls test workpaper", "IT general controls test workpaper", "Planning",
            "Exception noted", ["WP-12", "WP-23", "WP-13"],
            "Eight general IT controls tested across access management, change management, IT operations and segregation of duties: 7 effective, 1 ineffective (leaver access removal).",
            [
                _t("ITGC test results", ["Control", "Domain", "Test performed", "Result"], [
                    ["ITGC-01", "Access", "New user access approved before grant — sample of 5", "Effective"],
                    ["ITGC-02", "Access", "Leaver access removed within 24 hours — 1 leaver (Sep 2025)", "Ineffective — account active 14 days after termination"],
                    ["ITGC-03", "Access", "Privileged access reviewed quarterly", "Effective"],
                    ["ITGC-04", "Access", "Password and authentication controls enforced", "Effective"],
                    ["ITGC-05", "Change", "Program changes approved before implementation — sample of 4", "Effective"],
                    ["ITGC-06", "Change", "User acceptance testing documented for changes", "Effective"],
                    ["ITGC-07", "Operations / SoD", "Finance system segregation of duties matrix reviewed", "Effective"],
                    ["ITGC-08", "Operations", "Backup and incident monitoring reviewed", "Effective"],
                ]),
                _t("Compensating procedure for ITGC-02", ["Item", "Result"], [
                    ["Manual journals posted by the leaver account after termination", "4 journals reviewed — all routine reclassification pairs reversing within 30 days; no exception"],
                    ["Additional substantive journal testing", "Full population of 96 manual journals analysed (WP-13); no additional issue"],
                ]),
            ],
            "ITGCs are generally effective except leaver access removal; compensating substantive procedures found no misstatement. Residual IT reliance is documented as limited.",
            "1 ITGC deficiency (ITGC-02) with compensating procedures; no financial statement impact identified."),
        _sw("Accounting estimates", "Accounting estimates register and assessment", "Accounting estimates register and assessment", "Planning",
            "Exception noted", ["WP-06", "WP-28", "WP-31", "WP-41", "WP-42"],
            "Register of six accounting estimates with method, key assumptions, uncertainty and auditor assessment. Material exceptions remain for trade receivable ECL and disclosures.",
            [
                _t("Estimates register", ["Estimate", "Carrying amount / range", "Method and key assumption", "Assessment"], [
                    ["PPE depreciation and useful lives", "Cost USD 5,400,000; charge USD 541,725", "Straight-line; 5–10 years; 10% residual", "Re-performed — USD 3,600 under-recorded (CJE-03); useful lives reasonable"],
                    ["Intangible useful life / impairment", "Carrying USD 500,000; CGU carrying USD 12.4m; recoverable USD 13.8m", "Management expert valuation: discount rate 11%, growth 3%, terminal 2%; headroom USD 1.4m (11.3%)", "No impairment indicated; model provided (expert report contains no sensitivity analysis); auditor sensitivity: 10% decline in recoverable amount leaves only USD 0.02m headroom; useful life/amortisation still unsupported (IAS 38)"],
                    ["ECL on trade receivables", "USD 4,200,000 draft / USD 4,020,000 audited; no allowance", "No ECL model or historical loss rates provided", "Exception — IFRS 9 measurement gap"],
                    ["Inventory net realisable value", "USD 2,015,000 draft / USD 2,100,000 audited", "Count sheet and NRV schedule provided; post-year-end selling prices less costs to sell", "Count and NRV tested — inventory units agree, NRV above cost, no obsolete or slow-moving items, no write-down"],
                    ["Deferred tax temporary differences", "DTL USD 200,000; temporary difference USD 1,000,000", "20% statutory rate; schedule: accelerated depreciation USD 800,000 + other USD 200,000", "Recomputed USD 1,000,000 x 20% = USD 200,000; agrees"],
                    ["Lease term and discount rate", "Lease liability USD 600,000", "Lease agreement inspected; IBR 5.4%; term ends 31 December 2037; 12 remaining annual principal instalments of USD 50,000 plus interest at 5.4%", "Interest USD 35,100 (2024: USD 40,500) unwound and included in finance costs; roll-forward agrees to USD 600,000; ROU asset USD 600,000 (cost 750,000, accumulated depreciation 150,000) not recognised/presented in the draft SFP - exception"],
                ]),
            ],
            "Estimates register completed; depreciation, inventory NRV/count, deferred tax schedule, lease IBR/term and impairment headroom tested. Exception remains for the missing ECL model on trade receivables (IFRS 9); the draft SFP does not recognise the USD 600,000 right-of-use asset (IFRS 16), as noted in the lease workpaper.",
            "Exception noted: ECL model missing (IFRS 9); all other estimate evidence obtained."),
        _sw("Going Concern", "Going-concern assessment and cash-flow sensitivity", "Going-concern assessment and cash-flow sensitivity", "Completion",
            "Addressed (synthetic)", ["WP-09", "WP-17", "WP-18"],
            "Twelve-month going-concern assessment from 1 January 2026 with base and downside cash-flow forecasts; no material uncertainty identified.",
            [
                _t("12-month cash-flow forecast (USD)", ["Line", "Base", "Downside"], [
                    ["Opening cash (audited)", 2455000, 2455000],
                    ["Operating cash inflow before tax and interest", 1150000, 820000],
                    ["Interest and tax paid", -450000, -450000],
                    ["Purchase of PPE", -550000, -550000],
                    ["Repayment of bank borrowings", -300000, -300000],
                    ["Lease payment", -50000, -50000],
                    ["Net cash movement", -200000, -530000],
                    ["Closing cash", 2255000, 1925000],
                ]),
                _t("Assessment", ["Factor", "Conclusion"], [
                    ["Downside scenario", "Revenue 15% below base; closing cash remains USD 1.93m positive"],
                    ["Liquidity / covenants", "No covenant breach; no borrowings falling due within 12 months beyond scheduled repayment"],
                    ["Subsequent events", "Board minutes 18 Feb 2026 and Jan–Feb 2026 management accounts show no adverse trading"],
                ]),
            ],
            "Cash and forecast liquidity remain positive in base and downside scenarios; no material uncertainty related to going concern; financial statements remain on going-concern basis. Forecast is a synthetic supporting schedule.",
            "No material uncertainty identified; forecast assumptions are synthetic."),
        _sw("Consultation and differences of opinion", "Consultation and differences of opinion log", "Consultation and differences of opinion log", "Completion",
            "Addressed (synthetic)", ["WP-10", "WP-19", "WP-20"],
            "Log of two technical consultations and confirmation that no unresolved differences of opinion remain at the partner gate.",
            [
                _t("Consultation log", ["Matter", "Issue", "Participants", "Conclusion"], [
                    ["Revenue cut-off INV-2025-0912", "Whether delivery on 3 Jan 2026 prevents 2025 recognition under IFRS 15", "Engagement Partner, Audit Manager, Independent Review Agent", "Revenue not recognised in 2025; CJE-01 USD 180,000; carried to Basis for Qualified Opinion"],
                    ["Going concern and forecast", "Impact of audit adjustments on liquidity and 12-month forecast", "Engagement Partner, Audit Manager", "No material uncertainty; base and downside forecasts remain positive"],
                ]),
                _t("Differences of opinion", ["Matter", "Status"], [
                    ["Revenue cut-off treatment", "Resolved — no remaining difference"],
                    ["Payroll ledger scope limitation (PBC-20 / EX-06)", "Referred to partner; conclusion documented as not material and not pervasive for opinion purposes"],
                ]),
            ],
            "Consultations are logged and resolved; no unresolved differences of opinion remain. At the L4 gate the human partner may record a different decision.",
            "No unresolved differences."),
        _sw("File assembly and retention", "File assembly, retention and re-open log", "File assembly, retention and re-open log", "Completion",
            "Addressed (synthetic)", ["WP-20"],
            "Assembly, retention and re-open control log for the engagement file; all 43 workpapers, 26 deliverables and the hash-chained audit log are indexed; release, RDIC, billing and annual report review steps are recorded; final lock and any re-open require human partner approval.",
            [
                _t("File assembly and retention", ["Item", "Result"], [
                    ["Main workpapers indexed", "43 of 43"],
                    ["Deliverables indexed", "26 files (DOCX / PDF / XLSX / CSV / JSON)"],
                    ["Audit log integrity", "Hash chain valid; append-only"],
                    ["Retention period", "7 years (simulated); local workspace only"],
                    ["Final lock", "Pending human partner sign-off — system never signs"],
                    ["Re-open events after lock", "None; simulated re-open requires partner and quality partner approval"],
                ]),
                _t("Release, RDIC, billing and annual report review", ["Step", "Status", "Basis / limitation"], [
                    ["Release of financial statements to management", "Pending human partner sign-off",
                     "Draft statements remain subject to partner review; the system does not release or issue documents"],
                    ["Representation letter / RDIC return", "Management representation letter on file (synthetic)",
                     "Board and TCWG approvals and any signed return remain human steps"],
                    ["Audit fee billing and collection", "Fee recorded; billing workflow not simulated",
                     "Audit fee USD 85,000 recorded in the fee schedule; no billing or collection system is in scope"],
                    ["Annual report and directors' report review", "Not applicable — rationale recorded",
                     "No separate annual report or directors' report accompanies the draft financial statements; ISA 720 not applicable"],
                    ["File release and final lock", "Pending human partner sign-off",
                     "System never signs; file remains DRAFT — NOT SIGNED"],
                ]),
            ],
            "Assembly and re-open workflow is documented; access controls remain limited to the local workspace (Q-07 remains partial). Final lock, release, RDIC/billing follow-up and annual report review are documented as pending or not applicable; final lock is pending the human partner gate.",
            "File assembly in progress pending partner sign-off; release, RDIC/billing and annual report review tracked with limitations; no re-open events."),
        _sw("Final analytical review", "Final analytical review memorandum", "Final analytical review memorandum", "Completion",
            "Addressed (synthetic)", ["WP-09", "WP-19", "WP-10"],
            "Final analytical review comparing draft, audited and prior-year figures; all movements are explained by audit adjustments or known business changes; the effective tax rate is stated separately on draft PBT (21.8%) and audited PBT (26.9%) bases.",
            [
                _t("Final analytical review (USD)", ["Metric", "Draft 2025", "Audited 2025", "Prior 2024", "Conclusion"], [
                    ["Revenue", draft_revenue, audited_revenue, prior_revenue,
                     f"Expectation: budget USD {draft_revenue:,.0f} (+7.1% on prior year) ± 2 pp; actual audited +{rev_growth_aud * 100:.1f}%, 1.0 pp below budget - within tolerance; CJE-01 USD 180,000 explains the difference"],
                    ["Gross profit / margin", "6,500,000 / 36.1%", "6,320,000 / 35.5%", "5,900,000 / 35.1%", "Margin within 2 pp of prior; audited margin reflects CJE-01 only"],
                    ["Operating expenses", 4200000, 4350000, 3700000, "Audited USD 4,350,000 after CJE-02 Dr 150,000 only; provisional CJE-04 Cr 12,000 is not recognised (PBC-20 scope limitation)"],
                    ["Finance costs", 150000, 150000, 180000,
                     f"Bank loan interest USD {ld.get('bank_interest_2025', 114900):,.0f} (7.66% x USD 1,500,000) + lease interest USD {ld.get('interest_2025', 35100):,.0f} (5.4% x USD 650,000); prior USD {ld.get('bank_interest_2024', 139500):,.0f} + USD {ld.get('interest_2024', 40500):,.0f}; lower bank interest after repayment"],
                    ["Profit before tax", draft_pbt, audited_pbt, prior_pbt, "Audited decrease driven by CJE-01 USD 180,000, CJE-02 USD 123,000 and CJE-03 USD 3,600"],
                    ["Income tax expense", draft_tax, draft_tax, prior_tax,
                     f"Current tax per 2025 tax computation (taxable profit USD {tax_taxable:,.0f}); audit adjustments reduce accounting profit but do not change current tax; ETR {etr_audited * 100:.1f}% on audited PBT vs {etr_draft * 100:.1f}% on draft PBT"],
                    ["Effective tax rate on PBT", f"{etr_draft * 100:.1f}%", f"{etr_audited * 100:.1f}%", f"{etr_prior * 100:.1f}%",
                     "Draft 21.8% = USD 350,000 / draft PBT USD 1,608,275; audited 26.9% = USD 350,000 / audited PBT USD 1,301,675; tax effect of audit adjustments not recognised in the draft (no deferred tax on the adjustments)"],
                    ["Profit for the year", 1258275, audited_profit, 1220000, "Explained by audit adjustments; no unexplained variance"],
                ]),
            ],
            "No unexplained analytical variance remains; all significant movements are reconciled to audit adjustments or known trading changes. The effective tax rate is 26.9% on audited PBT of USD 1,301,675 (21.8% on draft PBT of USD 1,608,275); current tax is unchanged per the tax computation.",
            "No exceptions; revenue expectation and ETR basis documented."),
        _sw("Cash flow workings", "Statement of cash flows — indirect method working", "Statement of cash flows — indirect method working", "Completion",
            "Addressed (synthetic)", ["WP-09"],
            "Reconciliation of profit before tax to net cash movement for 2025 and 2024, supporting the statement of cash flows.",
            [
                _t("Cash flow working (USD)", ["Section", "Line", "2025", "2024"], cf_rows),
                _t("Tie-out", ["Check", "Result"], [
                    ["Closing cash agrees to statement of financial position", f"USD {float(kf.get('cash', 0)):,.0f} — agrees"],
                    ["Net change in cash", f"USD {float(kf.get('net_change_cash', 0)):,.0f} = closing cash − opening cash"],
                ]),
            ],
            "Cash flow working agrees to the statement of cash flows, articulation checks and statement of financial position cash.",
            "No exceptions."),
        _sw("Lease liabilities and IBR", "Lease liability and IBR schedule", "Lease liability and IBR schedule", "Fieldwork",
            "Exception noted", ["WP-41", "WP-35"],
            "Lease agreement, payment schedule and IBR computation reviewed: non-cancellable term ends 31 December 2037; annual principal instalments of USD 50,000 plus interest at the 5.4% IBR; 12 instalments remain at 31 December 2025. Interest of USD 35,100 (2024: USD 40,500) unwound and is included in finance costs; roll-forward agrees to TB 2300. The draft SFP does not recognise or present the USD 600,000 right-of-use asset and IFRS 16.53 ROU disclosures are omitted.",
            [
                _t("Lease liability roll-forward (USD)", ["Item", "2025", "2024"], [
                    ["Opening lease liability", 650000, 750000],
                    ["Interest unwinding at IBR 5.4%", 35100, 40500],
                    ["Interest paid in cash (INT-LEASE-2025)", -35100, -40500],
                    ["Principal instalment paid (LEASE-PAY-01, 20 December)", -50000, -100000],
                    ["Closing lease liability - agrees to TB 2300", 600000, 650000],
                ]),
                _t("Lease agreement and IBR computation", ["Term / assumption", "Auditor review"], [
                    ["Lessee / asset", "Operating lease of warehouse and office premises"],
                    ["Lease term", "Non-cancellable to 31 December 2037; 12 annual principal instalments remaining at 31 December 2025"],
                    ["Annual payment", "USD 50,000 principal payable each 20 December plus interest at 5.4% on the outstanding liability; 2025 cash paid USD 85,100 (USD 50,000 principal + USD 35,100 interest)"],
                    ["Incremental borrowing rate", "5.4% - determined from synthetic bank term-loan rate adjusted for lease term; equals the contractual interest rate"],
                    ["Present value of remaining payments", "USD 600,000 - agrees to the recorded liability (remaining principal USD 600,000; future interest USD 210,600; undiscounted USD 810,600)"],
                    ["Maturity analysis (undiscounted)", "Within 1 year USD 82,400; more than 1 year but not more than 5 years USD 302,600; more than 5 years USD 425,600; total USD 810,600"],
                    ["Right-of-use asset", "Cost USD 750,000; accumulated depreciation USD 150,000; carrying amount USD 600,000 - not recognised or presented in the draft SFP"],
                ]),
                _t("Remaining presentation exceptions", ["Area", "Result"], [
                    ["ROU asset recognition / separate presentation", "Right-of-use asset of USD 600,000 is not recognised or presented in the draft statement of financial position - IFRS 16 recognition/presentation exception"],
                    ["ROU asset disclosures (IFRS 16.53)", "Draft notes do not disclose the right-of-use asset by class, additions, depreciation or carrying amount - IFRS 16.53 disclosure exception"],
                    ["IBR, term and maturity", "Disclosed in Notes 10 and 16 (IBR 5.4%; term to 31 December 2037; undiscounted maturity analysis) - addressed"],
                ]),
            ],
            "Lease liability measurement is supported: opening USD 650,000 + interest USD 35,100 - interest paid USD 35,100 - principal USD 50,000 = closing USD 600,000, agreeing to TB 2300; the IBR of 5.4%, term to 31 December 2037 and maturity analysis are disclosed in Notes 10 and 16. The remaining IFRS 16 exception is recognition/presentation of the USD 600,000 right-of-use asset and the IFRS 16.53 right-of-use disclosures in the draft statements.",
            "Exception noted: right-of-use asset (USD 600,000) not recognised/presented and IFRS 16.53 ROU disclosures omitted; lease liability measurement, interest unwinding and IBR/maturity evidence addressed."),

        _sw("Related party checklist", "Related party checklist and completeness", "Related party checklist and completeness", "Fieldwork",
            "Exception noted", ["WP-08", "WP-07"],
            "Related party register, KMP compensation and completeness checklist; one disclosure-only omission identified (Aurora Holdings management fee USD 60,000).",
            [
                _t("Related party transactions and balances", ["Party", "Relationship", "Transaction / balance", "Disclosure"], [
                    ["Aurora Holdings Ltd", "40% shareholder", "Management fee USD 60,000 (expense in operating expenses)", "Omitted from Note 14 — CJE-05 disclosure-only; no profit effect"],
                    ["Key management personnel", "KMP", "Compensation USD 420,000", "Disclosed in Note 14"],
                    ["Other related parties", "—", "None identified", "None"],
                ]),
                _t("Completeness and confirmations", ["Procedure", "Result"], [
                    ["Management representation on related parties", "Management representation letter on file (WP-18 / engagement file); not separately indexed in this evidence chain"],
                    ["Register agreed to GL and expense analysis", "Agreed; Aurora fee located in operating expenses"],
                    ["Related party confirmation — Aurora Holdings Ltd", "Synthetic confirmation agrees management fee USD 60,000 for 2025; no other balances"],
                    ["Director / KMP confirmation", "KMP compensation USD 420,000 confirmed; no loans, guarantees or other interests"],
                    ["Loans, guarantees and balances with related parties", "None identified"],
                ]),
            ],
            "Related party population is complete; the only exception is the omitted disclosure of the Aurora management fee (CJE-05). No profit effect, described qualitatively in the Basis.",
            "Disclosure-only exception CJE-05 (EX-07)."),
        _sw("Tax reconciliation and compliance", "Tax reconciliation and compliance schedule", "Tax reconciliation and compliance schedule", "Fieldwork",
            "Addressed (synthetic)", ["WP-36", "WP-42", "WP-43"],
            "Current tax reconciliation, tax return and notice of assessment, and deferred tax temporary-difference schedule reviewed; all agree to the ledger and Note 12. The draft tax reconciliation uses draft profit before tax; the effective tax rate on audited profit before tax is shown separately.",
            [
                _t("Current tax computation and tax status (USD)", ["Line", "Amount"], [
                    ["Profit before tax (draft)", 1608275], ["Tax at 20% statutory rate", 321655], ["Permanent differences", 28345],
                    ["Current tax charge", 350000], ["Provision brought forward", 250000],
                    ["Tax paid during the year", -300000], ["Provision carried forward", 300000],
                    ["Taxable profit per 2025 tax return", 1750000], ["Tax per 2025 tax return at 20%", 350000],
                    ["Over/(under) provision recognised", 0],
                ]),
                _t("Current tax reconciliation (USD)", ["Line", "Amount"], [
                    ["Profit before tax (draft)", 1608275], ["Tax at 20% statutory rate", 321655], ["Permanent differences", 28345],
                    ["Current tax charge", 350000], ["Current tax payable opening", 250000], ["Tax paid", -300000], ["Current tax payable closing", 300000],
                ]),
                _t("Effective tax rate basis", ["Basis", "Profit before tax (USD)", "Current tax (USD)", "Effective tax rate"], [
                    ["Draft (tax computation basis)", 1608275, 350000, "21.8%"],
                    ["Audited (after CJE-01, CJE-02, CJE-03)", 1301675, 350000, "26.9%"],
                    ["Prior year 2024", 1540000, 320000, "20.8%"],
                ]),
                _t("Deferred tax proof (USD)", ["Component", "Temporary difference", "Rate", "DTA/(DTL)"], [
                    ["Accelerated depreciation", 800000, "20%", -160000],
                    ["Other temporary differences", 200000, "20%", -40000],
                    ["Total temporary differences / net DTL", 1000000, "20%", -200000],
                    ["Opening deferred tax liability", "", "", 200000],
                    ["Movement recognised in profit or loss", "", "", 0],
                    ["Closing deferred tax liability", "", "", 200000],
                    ["Proof difference (closing less recalculated)", "", "", 0],
                ]),
                _t("Tax return, assessment and compliance", ["Item", "Result"], [
                    ["2025 tax return", "Filed within the filing deadline; taxable profit USD 1,750,000; tax USD 350,000 agrees to the tax computation and current tax charge"],
                    ["Notice of assessment", "Assessment agrees to the return; no additional tax, penalty or interest"],
                    ["Prior year over/(under) provision", "Nil"],
                    ["Deferred tax liability", "USD 200,000 unchanged; temporary difference USD 1,000,000 at 20%"],
                    ["Temporary-difference schedule", "Accelerated depreciation USD 800,000 + other temporary differences USD 200,000 = USD 1,000,000 x 20% = USD 200,000 - agrees"],
                    ["Regulatory correspondence", "No open assessments, disputes or penalties"],
                    ["Uncertain tax positions", "None identified; no open tax enquiries"],
                ]),
            ],
            "Tax return, assessment and temporary-difference schedule support the current and deferred tax balances. Current tax of USD 350,000 is per the 2025 tax computation (taxable profit USD 1,750,000); the audit adjustments reduce accounting profit but do not change current tax, so the effective tax rate is 26.9% on audited PBT of USD 1,301,675 versus 21.8% on draft PBT of USD 1,608,275. Current tax payable rolls forward from USD 250,000 plus the USD 350,000 charge less USD 300,000 paid to USD 300,000. Deferred tax is proved at USD 200,000 (USD 1,000,000 temporary differences x 20%) with nil movement. The tax effect of the audit adjustments is not recognised in the draft and no deferred tax is recorded on the adjustments; no tax compliance exception identified.",
            "No exceptions; tax computation, provision roll-forward, deferred tax proof and ETR basis agree (draft 21.8% vs audited 26.9%)."),

        _sw("Intangible valuation and ownership", "Intangible ownership and valuation sensitivity checklist", "Intangible ownership and valuation sensitivity checklist", "Fieldwork",
            "Exception noted", ["WP-31", "WP-25"],
            "Purchase agreement, asset register, valuation model and auditor sensitivity reviewed: brand and customer relationships acquired 1 January 2024 for USD 500,000; recoverable amount USD 13.8m vs CGU carrying USD 12.4m (headroom USD 1.4m). The expert report presents no sensitivity analysis; the sensitivity table is an auditor computation. IAS 38 useful life/amortisation and IAS 36 disclosures remain exceptions.",
            [
                _t("Ownership and measurement", ["Procedure", "Result"], [
                    ["Purchase agreement / legal title", "Asset purchase agreement dated 1 January 2024 supports ownership and cost of USD 500,000"],
                    ["Carrying amount", "USD 500,000 intangible within CGU carrying USD 12.4m; no amortisation recorded in 2025"],
                    ["Management expert recoverable amount", "USD 13.8m; headroom USD 1.4m (11.3% of carrying amount)"],
                    ["Valuation model", "Discounted cash flow 2026–2030 plus terminal value; discount rate 11.0%, revenue growth 3%, terminal growth 2%, gross margin 35.5%–36.0%"],
                    ["Useful life / amortisation", "Management asserts indefinite life but no support for indefinite-life assessment and no amortisation recorded — IAS 38 exception"],
                ]),
                _t("Auditor sensitivity (illustrative)", ["Scenario", "Recoverable amount (USD)", "Headroom vs carrying USD 12.4m"], [
                    ["Base", 13800000, "+1,400,000"],
                    ["Recoverable amount 10% lower", 12420000, "+20,000"],
                    ["Recoverable amount 11.3% lower", 12240000, "nil"],
                ]),
            ],
            "No impairment indicated at base, but headroom is narrow: the auditor sensitivity shows a 10% decline in recoverable amount reduces headroom to USD 0.02m, and a 1 percentage point increase in the discount rate would eliminate headroom. Ownership and model evidence are obtained; the expert report itself contains no sensitivity analysis. IAS 38 useful-life/amortisation and IAS 36 disclosures remain exceptions.",
            "Exception noted: no amortisation and inadequate IAS 38/36 disclosures; model/ownership evidence obtained; narrow headroom."),

        _sw("External confirmations", "External confirmation summary — suppliers, lender and bank", "External confirmation summary — suppliers, lender and bank", "Fieldwork",
            "Addressed (synthetic)", ["WP-29", "WP-40", "WP-03", "WP-28"],
            "Summary of external confirmations and alternative procedures: five major suppliers (4 replies, 1 supplier statement alternative), bank and lender confirmations, and AR confirmations cross-referenced to WP-28.",
            [
                _t("Supplier confirmations", ["Vendor", "Balance / population", "Procedure", "Result"], [
                    ["Five largest suppliers", "USD 1,310,000 (70.8% of AP ledger)", "Positive confirmation request", "4 replies agreeing; 1 no reply — supplier statement and post-year-end payments alternative agreed"],
                    ["Orion Industrial Supplies", "Includes PI-2025-0199 USD 85,000", "Confirmation reply", "Agrees unrecorded liability; recorded through RJE-02"],
                    ["Other suppliers", "USD 540,000", "Supplier statements / AP ledger", "No difference beyond identified exceptions"],
                ]),
                _t("Bank and lender confirmations", ["Confirming party", "Item", "Result"], [
                    ["Synthetic Bank Ltd — bank account 100-2025-888", "Balance and charges", "CONF-2025-001: USD 2,285,000 agrees; no overdraft or guarantee"],
                    ["Synthetic Bank Ltd — term loan 2200", "Principal USD 1,500,000; floating rate (7.66% effective 2025, charged monthly at USD 9,575; 7.75% in 2024); repayment USD 300,000 on 2 Jan 2025 (2 Jan 2024: USD 300,000)", "Direct lender confirmation agrees principal, rate and repayment; no covenant breach; unsecured"],
                    ["Legal advisers", "Litigation and claims", "No solicitors' representation letter obtained — legal confirmation limitation remains (WP-18 / K-09)"],
                ]),
                _t("Accounts receivable confirmations (cross-reference)", ["Metric", "Result"], [
                    ["Coverage", "5 customers USD 3,637,000 (86.6%); 4 replies + 1 alternative (Cobalt USD 430,000)"],
                    ["Difference", "Vega USD 180,000 — INV-2025-0912; CJE-01"],
                ]),
            ],
            "Supplier, bank and lender confirmations agree to the ledgers; the unrecorded Orion liability and duplicate payment were already captured. No solicitors' representation letter — K-09 remains partial.",
            "No confirmation exception beyond exceptions already recorded; legal letter absent."),

        _sw("Prepayments and operating expense support", "Prepayments and operating expense support schedule", "Prepayments and operating expense support schedule", "Fieldwork",
            "Addressed (synthetic)", ["WP-37", "WP-33"],
            "Prepayment invoices and amortisation schedule and operating expense fee detail obtained: USD 300,000 prepayments relate to 2026 insurance and software coverage; audit fee USD 85,000 and no non-audit fee.",
            [
                _t("Prepayments support", ["Item", "Amount (USD)", "Period / treatment", "Result"], [
                    ["Prepaid insurance", 180000, "1 Jan 2026 – 31 Dec 2026", "Invoice and policy inspected; no 2025 amortisation required"],
                    ["Prepaid software subscriptions", 120000, "1 Jan 2026 – 31 Dec 2026", "Invoice and contract inspected; no 2025 amortisation required"],
                    ["Total prepayments", 300000, "Agrees to TB 1300", "No expense recognised in 2025; balance confirmed"],
                ]),
                _t("Operating expense fee and category detail", ["Expense", "Amount (USD)", "Result"], [
                    ["Audit fee", 85000, "Included in operating expenses; vendor invoice inspected"],
                    ["Non-audit fees", 0, "None provided — A-05 not applicable"],
                    ["Employee benefits", 1008000, "Agrees to payroll register (WP-07)"],
                    ["Other operating expenses (accrual journals)", 3107000, "Monthly accrual journals evaluated; no unusual items"],
                ]),
            ],
            "Prepayment invoices and amortisation schedule support the USD 300,000 balance; operating expense fee and category detail obtained. Invoice-level vouching of all monthly accrual expenses remains limited to the ledger detail.",
            "No exception; expense-by-nature disclosure enhancement remains."),

        _sw("Materiality and risk assessment", "Materiality and risk assessment tool — benchmark, sensitivity and risk matrix", "Materiality and risk assessment tool — benchmark, sensitivity and risk matrix", "Planning",
            "Addressed (synthetic)", ["WP-01", "WP-02", "WP-16", "WP-17"],
            "Materiality tool with benchmark alternatives, sensitivity analysis, component thresholds and risk matrix for 11 risks: overall USD 180,000, performance USD 135,000, clearly trivial USD 9,000. Climate-related considerations are assessed at entity-understanding level and the conclusion (not material for this synthetic entity) is documented.",
            [
                _t("Materiality benchmark assessment (USD)", ["Benchmark", "Rate", "Amount", "Conclusion"], [
                    ["Revenue", "1.0%", 180000, "Selected as overall materiality — stable revenue base"],
                    ["Profit before tax", "5.0%", 80414, "Not selected — volatile and affected by audit adjustments"],
                    ["Total assets", "1.0%", 124083, "Not selected — capital-intensive balance sheet"],
                    ["Net assets", "2.0%", 143166, "Not selected — secondary sanity check"],
                ]),
                _t("Materiality thresholds and sensitivity (USD)", ["Item", "Base", "10% lower revenue", "10% higher revenue"], [
                    ["Overall materiality", 180000, 162000, 198000],
                    ["Performance materiality (75%)", 135000, 121500, 148500],
                    ["Clearly trivial threshold (5%)", 9000, 8100, 9900],
                    ["Audit difference threshold — performance materiality", 135000, 121500, 148500],
                ]),
                _t("Risk matrix (11 risks)", ["Risk band", "Count", "Risks"], [
                    ["Significant / fraud-related", 5, "R-01, R-03, R-05, R-07, R-10"],
                    ["Significant / other", 2, "R-04, R-08"],
                    ["Higher", 2, "R-02, R-06"],
                    ["Normal", 2, "R-09, R-11"],
                ]),
                _t("Climate-related considerations (qualitative assessment)", ["Question", "Assessment", "Conclusion / treatment"], [
                    ["Are climate-related laws or regulations applicable to the entity?", "Neutral international jurisdiction profile; no carbon-pricing, emissions-reporting or climate-specific disclosure regime applies to this synthetic entity.", "No separate legal or regulatory risk; rationale documented here."],
                    ["Do transition risks affect the business model or cash flows?", "Low energy intensity; no climate-linked customer contract terms or financing covenants identified; raw-material price risk is already captured as a business risk (not climate-specific).", "Not scored as a separate risk; monitored with input-price risk."],
                    ["Do physical climate risks affect operations or assets?", "Single manufacturing site; management identified no flood, heat or water-stress exposure affecting PPE, inventory or the leasehold premises.", "No risk-register entry; rationale documented."],
                    ["Do climate matters affect estimates, going concern or disclosures?", "No climate-related variable is used in the inventory NRV, ECL, impairment, depreciation or lease estimates; forecast cash flows are not climate-conditioned.", "Not included in the risk matrix; rationale recorded for partner review."],
                    ["Conclusion", "Climate-related considerations are assessed as not material for this synthetic entity. Policy: if relevant on another engagement, add the matter to the risk register; if not relevant, document the reason in this schedule.", "Documented; no separate risk-register entry required at this engagement."],
                ]),
                _t("Materiality update assessment (±20% threshold, USD)", ["Item", "Planning", "Actual / final", "Variance", "Conclusion"], [
                    ["Revenue benchmark", 18000000, 18000000, "0.0%", "Within ±20%; no revision required"],
                    ["Overall materiality", 180000, 180000, "0.0%", "Unchanged; below ±20% threshold"],
                    ["Performance materiality", 135000, 135000, "0.0%", "Unchanged; policy 75% of overall"],
                    ["Clearly trivial threshold", 9000, 9000, "0.0%", "Unchanged; policy 5% of overall"],
                    ["Audited PBT (memo)", 1608275, 1301675, "-19.1%", "Below the benchmark; does not change revenue-based materiality"],
                ]),
                _t("Specific materiality consideration", ["Area", "User expectation / sensitivity", "Conclusion"], [
                    ["Sensitive disclosures (related party, judgements, estimates)", "Users rely on disclosure of related party transactions and estimates", "No separate quantitative specific materiality set; qualitative significance is assessed and disclosure exceptions are reported separately"],
                    ["Statutory / regulatory disclosures", "No separate regulator-specific threshold identified for this synthetic entity", "No specific materiality threshold set; checklist S-04 documented"],
                ]),
            ],
            "Materiality thresholds are appropriate for the synthetic engagement; sensitivity does not change the audit approach. Risk matrix agrees to the 11-risk register (7 significant, 5 fraud-related). Climate-related considerations were assessed at entity level; none was assessed as material for this synthetic entity, and the reasons are documented (if relevant, the matter would be added to the risk register).",
            "No exceptions; benchmark rationale, sensitivity, update assessment, specific materiality consideration and climate-related assessment documented."),
    ]

    short = isa.client_short_name(eng["client_name"])
    fy = isa.financial_year_label(eng["year_end"])
    ensure_supporting_evidence(conn, engagement_id)
    ev_by_wp = _supporting_evidence_rows(conn, engagement_id)
    for w in wps:
        w["workpaper"] = f"{short} - {w['name']} {fy}".strip()
        items = ev_by_wp.get(w["name"]) or [
            {"evidence_id": None, "filename": e["filename"], "locator": e["locator"],
             "excerpt": e["excerpt"], "sha256": "", "assertion": e["assertion"]}
            for e in SUPPORTING_EVIDENCE if e["wp"] == w["name"]
        ]
        w["evidence"] = items
        w["evidence_count"] = len(items)
        w["evidence_ids"] = [i["evidence_id"] for i in items if i.get("evidence_id") is not None]

    statuses = ["Addressed (synthetic)", "Partial — limitation noted", "Exception noted"]
    summary = {
        "total": len(wps),
        "addressed": sum(1 for w in wps if w["status"] == "Addressed (synthetic)"),
        "partial": sum(1 for w in wps if w["status"].startswith("Partial")),
        "exception": sum(1 for w in wps if w["status"].startswith("Exception")),
        "evidence_records": sum(w["evidence_count"] for w in wps),
        "evidence_linked_workpapers": sum(1 for w in wps if w["evidence_count"] > 0),
        "status_order": statuses,
    }
    return {
        "engagement_id": engagement_id,
        "engagement": {
            "client_name": eng["client_name"], "year_end": eng["year_end"],
            "framework": eng["framework"], "jurisdiction": eng["jurisdiction"],
        },
        "generated_at": db.now_iso(),
        "boundary_note": (
            "Synthetic demonstration supporting workpapers. They are auditor-prepared schedules that close specific "
            "planning and completion gaps for this synthetic engagement. Each schedule carries linked evidence records "
            "(evidence ID, synthetic source document, row locator, excerpt and SHA-256) in the engagement evidence "
            "chain; the source documents are synthetic and are not real audit evidence, not an audit opinion and not a "
            "quality-management certificate. The system never signs a report."
        ),
        "summary": summary,
        "workpapers": wps,
        "markers": {"synthetic_data": True, "signed_by_system": False, "system_never_signs": True},
    }
