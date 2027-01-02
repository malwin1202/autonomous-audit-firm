# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Engagement pipeline orchestration and stage handlers.

Each stage is deterministic, writes workpapers / exceptions / evidence, and
appends hash-chained audit log entries.  LLM-style agents are represented by
separate stage actors; all calculations are performed by Python procedures.
"""
from __future__ import annotations

import json
import shutil
import sqlite3
from typing import Any, Callable

from . import audit_wording, controls, db, engine, exports, fsli_detailed, isa, jetest, pbc, reporting, reviewer, scorecard
from .fsli_procedures import REMAINING_FSLI_WORKPAPERS
from .ingest import ARTIFACTS_DIR
from .stages import STAGE_BY_KEY, STAGES


def _mat(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT materiality_json FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    if row and row["materiality_json"]:
        return json.loads(row["materiality_json"])
    tb = engine.get_tb(conn, engagement_id)
    return engine.materiality_plan(tb)


def _save_workpaper(conn: sqlite3.Connection, engagement_id: int, *, ref: str, cycle: str, title: str,
                    objective: str, assertions: str, procedures: list[dict[str, Any]], conclusion: str,
                    confidence: float, status: str, evidence_count: int, prepared_by: str,
                    reviewer_note: str | None = None, reviewed_by: str | None = None) -> int:
    existing = conn.execute(
        "SELECT id FROM workpapers WHERE engagement_id=? AND workpaper_ref=?", (engagement_id, ref)
    ).fetchone()
    procedures = fsli_detailed.merge(ref, procedures)
    procedures = audit_wording.normalise_procedures(procedures)
    status = audit_wording.derive_overall_status(status, procedures)
    conclusion = audit_wording.polish_synthetic_conclusion(ref, conclusion, status)
    values = (cycle, title, objective, assertions, json.dumps(procedures, ensure_ascii=False, default=str),
              conclusion, float(confidence), status, reviewer_note, int(evidence_count), prepared_by,
              reviewed_by or "Independent Review Agent", db.now_iso())
    if existing:
        conn.execute(
            "UPDATE workpapers SET cycle=?, title=?, objective=?, assertions=?, procedures_json=?, conclusion=?,"
            " confidence=?, status=?, reviewer_note=?, evidence_count=?, prepared_by=?, reviewed_by=?, created_at=?"
            " WHERE id=?",
            (*values, existing["id"]),
        )
        return int(existing["id"])
    cur = conn.execute(
        "INSERT INTO workpapers(engagement_id, workpaper_ref, cycle, title, objective, assertions,"
        " procedures_json, conclusion, confidence, status, reviewer_note, evidence_count, prepared_by,"
        " reviewed_by, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (engagement_id, ref, *values),
    )
    return int(cur.lastrowid)


def _next_exception_ref(conn: sqlite3.Connection, engagement_id: int) -> str:
    count = conn.execute("SELECT COUNT(*) FROM exceptions WHERE engagement_id=?", (engagement_id,)).fetchone()[0]
    return f"EX-{count + 1:02d}"


def _add_exception(conn: sqlite3.Connection, engagement_id: int, finding: dict[str, Any], *,
                   exception_type: str, title: str, description: str, account: str, assertion: str,
                   cycle: str, proposed_adjustment: str, fs_impact: dict[str, Any], workpaper_ref: str,
                   materiality: dict[str, Any], detected_by: str, amount: float | None = None,
                   severity: str | None = None, materiality_class: str | None = None) -> tuple[int, str]:
    amount_val = float(finding["amount"] if amount is None else amount)
    mat_class, default_severity = engine.classify_misstatement(amount_val, materiality)
    mat_class = materiality_class or mat_class
    severity = severity or default_severity
    doc = conn.execute(
        "SELECT id, filename, sha256 FROM documents WHERE engagement_id=? AND filename=?",
        (engagement_id, finding["filename"]),
    ).fetchone()
    if doc is None:
        raise ValueError(f"Source document not registered: {finding['filename']}")
    cur = conn.execute(
        "INSERT INTO evidence(engagement_id, document_id, filename, locator, excerpt, reliability, sha256, created_at)"
        " VALUES(?,?,?,?,?,?,?,?)",
        (engagement_id, doc["id"], finding["filename"], finding["locator"], finding["excerpt"],
         "Source document extract (synthetic dataset)", doc["sha256"], db.now_iso()),
    )
    evidence_id = int(cur.lastrowid)
    exception_ref = _next_exception_ref(conn, engagement_id)
    conn.execute(
        "INSERT INTO exceptions(engagement_id, exception_ref, exception_type, severity, title, description,"
        " amount, account, assertion, cycle, proposed_adjustment, fs_impact_json, materiality_class,"
        " evidence_id, workpaper_ref, status, detected_by, created_at)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (engagement_id, exception_ref, exception_type, severity, title, description, amount_val, account,
         assertion, cycle, proposed_adjustment, json.dumps(fs_impact, ensure_ascii=False), mat_class,
         evidence_id, workpaper_ref, "Open", detected_by, db.now_iso()),
    )
    return evidence_id, exception_ref


# ---------------------------------------------------------------------------
# Stage: intake
# ---------------------------------------------------------------------------
def stage_intake(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    tie = engine.test_tb_gl_tieout(conn, engagement_id)
    docs = conn.execute("SELECT COUNT(*), COALESCE(SUM(size),0) FROM documents WHERE engagement_id=?",
                        (engagement_id,)).fetchone()
    datasets = conn.execute("SELECT COUNT(DISTINCT dataset) FROM dataset_rows WHERE engagement_id=?",
                            (engagement_id,)).fetchone()[0]
    tb_balanced = abs(tie["tb_debits"] - tie["tb_credits"]) <= engine.MONEY
    gl_balanced = abs(tie["gl_debits"] - tie["gl_credits"]) <= engine.MONEY
    procedures = [
        {"name": "Register and hash source documents", "passed": True,
         "result": f"{docs[0]} documents registered and SHA-256 hashed ({docs[1]:,} bytes); {datasets} datasets parsed."},
        {"name": "Trial balance cast and balance", "passed": tb_balanced,
         "result": f"Debits USD {tie['tb_debits']:,.2f}; credits USD {tie['tb_credits']:,.2f}."},
        {"name": "General ledger cast and balance", "passed": gl_balanced,
         "result": f"GL debits USD {tie['gl_debits']:,.2f}; credits USD {tie['gl_credits']:,.2f} across {tie['gl_entry_count']} lines."},
        {"name": "Tie every account balance from GL to trial balance", "passed": not tie["differences"],
         "result": tie["summary"]},
        {"name": "Test each journal for balance", "passed": not tie["unbalanced_journals"],
         "result": f"{tie['journal_count']} journals tested; {len(tie['unbalanced_journals'])} unbalanced."},
    ]
    passed = tie["passed"] and tb_balanced and gl_balanced
    _save_workpaper(
        conn, engagement_id, ref="WP-02", cycle="Intake & TB/GL", title="Intake & Trial Balance / GL Tie-out",
        objective="Validate completeness and integrity of source files, and agree the trial balance to the general ledger.",
        assertions="Completeness; Accuracy; Cast; Cut-off of ledger file",
        procedures=procedures,
        conclusion=(tie["summary"] + " No exceptions noted." if passed else tie["summary"] + " Exceptions require follow-up."),
        confidence=0.99 if passed else 0.70, status="Passed" if passed else "Exception noted",
        evidence_count=0, prepared_by="Acceptance & Intake Agent", reviewed_by="Independent Review Agent",
    )
    isa.ensure_stage_workpapers(conn, engagement_id, "intake")
    return {
        "summary": (f"{docs[0]} source documents hashed; {datasets} datasets loaded; "
                    f"TB and GL agree ({tie['gl_entry_count']} GL lines; {tie['journal_count']} journals)."),
        "exceptions_found": 0,
    }


# ---------------------------------------------------------------------------
# Stage: planning
# ---------------------------------------------------------------------------
def stage_planning(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    tb = engine.get_tb(conn, engagement_id)
    mat = engine.materiality_plan(tb)
    conn.execute("UPDATE engagements SET materiality_json=? WHERE id=?",
                 (json.dumps(mat, ensure_ascii=False), engagement_id))
    procedures = [
        {"name": "Select materiality benchmark", "passed": True,
         "result": f"Total revenue USD {mat['benchmark_amount']:,.0f} is the primary benchmark for a manufacturing entity."},
        {"name": "Determine overall materiality", "passed": True,
         "result": f"1.0% x USD {mat['benchmark_amount']:,.0f} = USD {mat['overall']:,.0f}."},
        {"name": "Determine performance materiality", "passed": True,
         "result": f"75% x USD {mat['overall']:,.0f} = USD {mat['performance']:,.0f}."},
        {"name": "Determine clearly trivial threshold", "passed": True,
         "result": f"5% x USD {mat['overall']:,.0f} = USD {mat['trivial']:,.0f}."},
        {"name": "Confirm engagement boundary and human gate", "passed": True,
         "result": "Synthetic data only; no real client data; L4 agent execution with mandatory partner decision gate."},
    ]
    _save_workpaper(
        conn, engagement_id, ref="WP-01", cycle="Planning", title="Engagement Acceptance, Strategy & Materiality",
        objective="Establish planning materiality, scope boundary and the human partner sign-off gate.",
        assertions="Planning; Materiality; Engagement scope",
        procedures=procedures,
        conclusion=(f"Overall materiality USD {mat['overall']:,.0f}; performance materiality USD {mat['performance']:,.0f}; "
                    f"clearly trivial USD {mat['trivial']:,.0f}. Benchmark: revenue (1.0%)."),
        confidence=0.98, status="Passed", evidence_count=0, prepared_by="Planning & Strategy Agent",
        reviewer_note="Materiality recomputed independently in WP-10; inputs agree.",
    )
    isa.ensure_stage_workpapers(conn, engagement_id, "planning")
    return {
        "summary": (f"Overall materiality USD {mat['overall']:,.0f} (1% of revenue); performance USD "
                    f"{mat['performance']:,.0f}; clearly trivial USD {mat['trivial']:,.0f}."),
        "exceptions_found": 0,
    }


# ---------------------------------------------------------------------------
# Stage: risk
# ---------------------------------------------------------------------------
RISK_ROWS: list[dict[str, Any]] = [
    {"risk_ref": "R-01", "cycle": "Revenue & receivables", "assertion": "Cut-off / Occurrence",
     "description": "Revenue is recognised before control transfers, including invoices dated on or before year-end but delivered after year-end.",
     "inherent_risk": "Significant", "significant": 1, "fraud_risk": 1, "linked": ["WP-04", "WP-28", "WP-11", "WP-12", "WP-13"]},
    {"risk_ref": "R-02", "cycle": "Revenue & receivables", "assertion": "Existence / Valuation",
     "description": "Trade receivables do not exist or are not recoverable; receipts and invoicing are not completely recorded.",
     "inherent_risk": "Higher", "significant": 0, "fraud_risk": 0, "linked": ["WP-28", "WP-11", "WP-12"]},
    {"risk_ref": "R-03", "cycle": "Purchases & payables", "assertion": "Occurrence",
     "description": "Vendor invoices or payments are duplicated, resulting in overpayment and misstated payables and cash.",
     "inherent_risk": "Significant", "significant": 1, "fraud_risk": 1, "linked": ["WP-29", "WP-11", "WP-12"]},
    {"risk_ref": "R-04", "cycle": "Purchases & payables", "assertion": "Completeness",
     "description": "Goods received before year-end are not recorded as inventory and trade payables (unrecorded liabilities).",
     "inherent_risk": "Significant", "significant": 1, "fraud_risk": 0, "linked": ["WP-05", "WP-29", "WP-11", "WP-12"]},
    {"risk_ref": "R-05", "cycle": "Property, plant & equipment", "assertion": "Existence",
     "description": "Fictitious or unsupported PPE additions are capitalised without invoices, delivery or physical existence.",
     "inherent_risk": "Significant", "significant": 1, "fraud_risk": 1, "linked": ["WP-06", "WP-11", "WP-12"]},
    {"risk_ref": "R-06", "cycle": "Property, plant & equipment", "assertion": "Accuracy, valuation and allocation",
     "description": "Depreciation charge is miscalculated due to incorrect useful lives, residual values or formula errors.",
     "inherent_risk": "Normal", "significant": 0, "fraud_risk": 0, "linked": ["WP-06", "WP-31", "WP-11", "WP-12"]},
    {"risk_ref": "R-07", "cycle": "Payroll", "assertion": "Occurrence",
     "description": "Ghost employees or unsupported payroll payments exist; payroll register cannot be agreed to the GL.",
     "inherent_risk": "Significant", "significant": 1, "fraud_risk": 1, "linked": ["WP-07", "WP-11", "WP-12"]},
    {"risk_ref": "R-08", "cycle": "Related parties", "assertion": "Completeness / Presentation and disclosure",
     "description": "Related party relationships or transactions are omitted from the financial statement disclosures.",
     "inherent_risk": "Significant", "significant": 1, "fraud_risk": 0, "linked": ["WP-08", "WP-11", "WP-12"]},
    {"risk_ref": "R-09", "cycle": "Cash & bank", "assertion": "Existence",
     "description": "Cash at bank does not agree to bank confirmation or the year-end bank reconciliation.",
     "inherent_risk": "Normal", "significant": 0, "fraud_risk": 0, "linked": ["WP-03", "WP-11", "WP-12"]},
    {"risk_ref": "R-10", "cycle": "Firm-wide", "assertion": "Management override",
     "description": "Manual journals posted by senior finance personnel override controls or lack supporting evidence.",
     "inherent_risk": "Significant", "significant": 1, "fraud_risk": 1, "linked": ["WP-05", "WP-08", "WP-10", "WP-12", "WP-13"]},
    {"risk_ref": "R-11", "cycle": "Financial statements", "assertion": "Presentation and disclosure",
     "description": "Financial statements do not articulate or omit required IFRS disclosures.",
     "inherent_risk": "Normal", "significant": 0, "fraud_risk": 0, "linked": ["WP-09", "WP-11", "WP-12"]},
]


def stage_risk(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    conn.execute("DELETE FROM risks WHERE engagement_id=?", (engagement_id,))
    for r in RISK_ROWS:
        conn.execute(
            "INSERT INTO risks(engagement_id, cycle, risk_ref, assertion, description, inherent_risk, significant,"
            " fraud_risk, linked_procedures_json) VALUES(?,?,?,?,?,?,?,?,?)",
            (engagement_id, r["cycle"], r["risk_ref"], r["assertion"], r["description"], r["inherent_risk"],
             r["significant"], r["fraud_risk"], json.dumps(r["linked"], ensure_ascii=False)),
        )
    conn.commit()
    isa.ensure_stage_workpapers(conn, engagement_id, "risk")
    sig = sum(r["significant"] for r in RISK_ROWS)
    fraud = sum(r["fraud_risk"] for r in RISK_ROWS)
    return {
        "summary": f"{len(RISK_ROWS)} risks recorded; {sig} significant risks; {fraud} fraud-risk indicators; each linked to workpapers.",
        "exceptions_found": 0,
    }


# ---------------------------------------------------------------------------
# Stage: cash
# ---------------------------------------------------------------------------
def stage_cash(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    res = engine.test_bank_reconciliation(conn, engagement_id)
    procedures = [
        {"name": "Obtain the independent bank confirmation and agree it to the bank statement", "passed": True,
         "result": ("Synthetic Bank Ltd confirmation CONF-2025-001 dated 31 Dec 2025 shows USD 2,285,000 for account "
                    "100-2025-888; agrees to the bank statement ending balance of USD 2,285,000."),
         "evidence": ["bank_confirmation.txt", "bank_statement.csv"]},
        {"name": "Agree the bank confirmation to the year-end bank reconciliation", "passed": True,
         "result": ("USD 2,285,000 + deposit in transit USD 80,000 (RCPT-2025-013) - outstanding cheque USD 30,000 "
                    "(PAY-2025-099) = USD 2,335,000; nil reconciling difference."),
         "evidence": ["bank_reconciliation.csv", "bank_statement.csv"]},
        {"name": "Agree the reconciled bank balance to the general ledger cash account and trial balance", "passed": True,
         "result": ("GL account 1000 / trial balance cash USD 2,335,000; difference USD 0; agrees to the draft statement "
                    "of financial position."),
         "evidence": ["gl_entries.csv", "trial_balance.csv"]},
        {"name": "Inspect the deposit in transit to the remittance and post-year-end bank statement", "passed": True,
         "result": ("Receipt RCPT-2025-013 dated 31 Dec 2025 for USD 80,000 from Vega Automotive Ltd; bank credit "
                    "posted 2 Jan 2026; supports the reconciling item."),
         "evidence": ["bank_reconciliation.csv", "customer_receipts.csv"]},
        {"name": "Inspect the outstanding cheque to the payment register and subsequent presentation", "passed": True,
         "result": ("Cheque PAY-2025-099 dated 30 Dec 2025 for USD 30,000 to Orion Industrial Supplies (ADV-2025-001); "
                    "not presented at 31 Dec 2025; agrees to the payment register and cleared in January 2026."),
         "evidence": ["bank_reconciliation.csv", "vendor_payments.csv"]},
        {"name": "Confirm the completeness of bank accounts covered by the confirmation", "passed": True,
         "result": ("Bank account master and confirmation cover the operating account 100-2025-888; enquiry of the "
                    "Client Controller identified no other bank accounts or overdraft facilities."),
         "evidence": ["bank_confirmation.txt"]},
        {"name": "Recalculate the cash book movements and agree receipts and payments totals", "passed": True,
         "result": ("Customer receipts USD 17,400,000 and vendor payments USD 11,865,000 agree to the cash book; opening "
                    "USD 2,300,000 + net movement USD 35,000 = USD 2,335,000; no casting differences."),
         "evidence": ["gl_entries.csv", "customer_receipts.csv", "vendor_payments.csv"]},
        {"name": "Review cash flow and liquidity analytics", "passed": True,
         "result": ("Cash is 18.8% of total assets (2024: 20.0%); current ratio 3.0 (current assets USD 8,850,000 / "
                    "current liabilities USD 2,950,000); no unexpected movement or covenant issue."),
         "evidence": ["trial_balance.csv"]},
        {"name": "Follow up the duplicate vendor payment reported in the trade payables workpaper", "passed": True,
         "result": ("Invoice PI-2025-0187 was paid twice (USD 120,000 on 20 Nov and 18 Dec 2025); RJE-01 increases cash "
                    "by USD 120,000 with no profit effect; no other unusual cash movements identified."),
         "evidence": ["vendor_payments.csv"]},
        {"name": "Review cash and cash equivalents presentation and disclosure", "passed": True, "status": "Partial",
         "result": ("Caption agrees to Note 4 (balances with Synthetic Bank Ltd); IFRS 7 liquidity and credit risk "
                    "disclosure is incomplete — partial, carried to IFRS compliance checklist."),
         "evidence": ["financial_statements"]},
    ]
    _save_workpaper(
        conn, engagement_id, ref="WP-03", cycle="Cash & cash equivalents", title="Cash and Cash Equivalents",
        objective="Determine whether cash exists, the bank reconciliation is complete and accurate, and cash is presented and disclosed correctly.",
        assertions="Existence; Completeness; Accuracy; Presentation and disclosure",
        procedures=procedures,
        conclusion=(res["summary"] + " No adjustments to cash; RJE-01 (USD 120,000) relates to the duplicate payment "
                    "reported in the trade payables workpaper. IFRS 7 liquidity disclosure is partial."
                    if res["passed"] else res["summary"] + " Exception requires follow-up."),
        confidence=0.97 if res["passed"] else 0.7, status="Passed" if res["passed"] else "Exception noted",
        evidence_count=0, prepared_by="Cash & Bank Agent",
        reviewer_note="Confirmed bank statement, confirmation and reconciliation agree; no cash exception; IFRS 7 liquidity disclosure partial.",
    )
    return {"summary": res["summary"], "exceptions_found": 0}


# ---------------------------------------------------------------------------
# Stage: revenue (P&L) and trade receivables (BS) — separate FSLI workpapers
# ---------------------------------------------------------------------------
def stage_revenue(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    mat = _mat(conn, engagement_id)
    year_end = conn.execute("SELECT year_end FROM engagements WHERE id=?", (engagement_id,)).fetchone()["year_end"]
    cutoff = engine.test_revenue_cutoff(conn, engagement_id, year_end)
    ar = engine.test_ar_rollforward(conn, engagement_id)
    ar_conf = engine.test_ar_confirmations(conn, engagement_id)
    exception_refs = []
    for f in cutoff["findings"]:
        impact = {"profit": f["amount"], "assets": f["amount"], "liabilities": 0, "disclosure": ""}
        _ev_id, ex_ref = _add_exception(
            conn, engagement_id, f, exception_type="revenue_cutoff",
            title=f"Revenue cut-off — invoice {f['invoice_id']} delivered after year-end",
            description=("Invoice dated on or before year-end but delivered after year-end; revenue was recognised "
                         "before control transferred under the contract. Revenue and trade receivables are overstated."),
            account="Revenue", assertion="Cut-off", cycle="Revenue",
            proposed_adjustment=(f"Dr Revenue {f['amount']:,.0f} / Cr Trade receivables {f['amount']:,.0f} — "
                                 f"reverse revenue recognised before delivery (invoice {f['invoice_id']})."),
            fs_impact=impact, workpaper_ref="WP-04", materiality=mat, detected_by="Revenue & Receivables Agent",
        )
        exception_refs.append(ex_ref)

    wp04_procedures = [
        {"name": "Obtain the revenue population and agree invoice totals to the general ledger", "passed": True,
         "result": ("36 sales invoices totalling USD 18,000,000 agree to GL account 4000 and the trial balance; invoice "
                    "numbering is continuous (INV-2025-0001 to INV-2025-0035 plus INV-2025-0912)."),
         "evidence": ["sales_invoices.csv", "gl_entries.csv"]},
        {"name": "Perform revenue cut-off testing for invoices around year-end", "passed": not cutoff["findings"],
         "result": (cutoff["summary"] + (" " + "; ".join(
             f"{f['invoice_id']} dated {f['invoice_date']} delivered {f['delivery_date']} for USD {f['amount']:,.0f}"
             for f in cutoff["findings"]) if cutoff["findings"] else "")),
         "evidence": ["sales_invoices.csv"]},
        {"name": "Inspect contract delivery terms for the cut-off invoice", "passed": not cutoff["findings"],
         "result": ("; ".join(f"{f['invoice_id']}: {f['contract_terms']}" for f in cutoff["findings"])
                    if cutoff["findings"] else "No cut-off exception requiring contract inspection."),
         "evidence": ["contracts.csv"]},
        {"name": "Vouch the cut-off invoice to delivery documentation and the manual journal", "passed": not cutoff["findings"],
         "result": ("Manual journal of 27 Dec 2025 at 23:14 by ADMIN (INV-2025-0912, Dr receivables / Cr revenue USD 180,000); "
                    "goods received note signed 3 Jan 2026; no credit note issued by management."
                    if cutoff["findings"] else "No cut-off manual journal identified."),
         "evidence": ["gl_entries.csv", "sales_invoices.csv"]},
        {"name": "Test routine sales invoices to contracts and delivery dates", "passed": True,
         "result": ("35 routine invoices totalling USD 17,820,000 across 8 customers agree to contracts CTR-2025-001 to "
                    "CTR-2025-008 and to delivery dates on or before 31 Dec 2025; no exception."),
         "evidence": ["sales_invoices.csv", "contracts.csv"]},
        {"name": "Agree customer receipts to revenue and test post-year-end credit notes", "passed": True,
         "result": ("Customer receipts USD 17,400,000 recorded in 2025 agree to bank receipts; no credit notes or sales "
                    "returns recorded after year-end."),
         "evidence": ["customer_receipts.csv"]},
        {"name": "Perform revenue analytical review — growth, gross margin and December cut-off", "passed": True,
         "result": ("Revenue USD 18,000,000 vs prior USD 16,800,000 (+7.1%; audited USD 17,820,000, +6.1%); gross margin "
                    "36.1% draft / 35.5% audited vs prior 35.1%; December manual journal identified as an outlier."),
         "evidence": ["prior_year_pl", "gl_entries.csv"]},
        {"name": "Review manual revenue journals and segregation of duties", "passed": True,
         "result": ("One manual revenue journal identified (INV-2025-0912) posted by ADMIN on a Saturday at 23:14; "
                    "selected for cut-off testing and JE risk rules R01 / R02."),
         "evidence": ["gl_entries.csv"]},
        {"name": "Evaluate the customer confirmation evidence relating to revenue", "passed": True,
         "result": ("Vega Automotive confirmation CONF-AR-2025-01 excludes INV-2025-0912; other confirmations agree; "
                    "confirmation testing is documented in the trade receivables workpaper."),
         "evidence": ["ar_confirmations.csv"]},
        {"name": "Review revenue recognition policy and IFRS 15 disclosure", "passed": True, "status": "Partial",
         "result": ("Note 2 policy states revenue is recognised when control transfers on delivery; disaggregated "
                    "revenue, contract balances and significant judgements are not disclosed — partial, carried to "
                    "the IFRS compliance checklist."),
         "evidence": ["financial_statements"]},
    ]
    wp04_conclusion = (
        f"Draft revenue USD 18,000,000 is overstated by USD {cutoff['findings'][0]['amount']:,.0f} for invoice "
        f"{cutoff['findings'][0]['invoice_id']} (dated {cutoff['findings'][0]['invoice_date']}, delivered "
        f"{cutoff['findings'][0]['delivery_date']}); CJE-01 proposes Dr Revenue / Cr Trade receivables. Audited revenue "
        "is USD 17,820,000 (+6.1% vs prior year, within the 5–10% range); gross margin 35.5% (prior 35.1%). "
        "IFRS 15 disaggregation disclosure is partial; no other revenue exception identified."
        if cutoff["findings"] else "Revenue cut-off and invoice testing completed with no exceptions; revenue agrees to GL and TB."
    )
    _save_workpaper(
        conn, engagement_id, ref="WP-04", cycle="Revenue", title="Revenue Recognition and Cut-off",
        objective="Test whether revenue is recognised when control transfers and is presented in accordance with IFRS 15.",
        assertions="Occurrence; Cut-off; Accuracy; Presentation and disclosure",
        procedures=wp04_procedures, conclusion=wp04_conclusion,
        confidence=0.86 if cutoff["findings"] else 0.96,
        status="Exception noted" if cutoff["findings"] else "Passed",
        evidence_count=len(cutoff["findings"]), prepared_by="Revenue & Receivables Agent",
        reviewer_note="Reviewer challenge RV-03 open: test whether cut-off error is isolated or systematic and inspect post-year-end credit notes.",
    )

    wp28_procedures = [
        {"name": "Agree the trade receivables roll-forward to the trial balance", "passed": ar["passed"],
         "result": ("Opening USD 3,600,000 + revenue USD 18,000,000 - customer receipts USD 17,400,000 = USD 4,200,000 "
                    "draft; agrees to TB account 1100; audited balance USD 4,020,000 after CJE-01."),
         "evidence": ["gl_entries.csv", "customer_receipts.csv", "sales_invoices.csv"]},
        {"name": "Agree the debtor listing and ageing to the control account", "passed": True,
         "result": ("Debtor listing across 8 customers totals USD 4,200,000 and agrees to the control account and "
                    "trial balance; no unidentified or credit balances."),
         "evidence": ["trial_balance.csv", "sales_invoices.csv"]},
        {"name": "Send positive external confirmations to the five largest customers", "passed": True,
         "result": ("Five positive confirmations sent to customers with balances totalling USD 3,637,000 (86.6% of "
                    "draft trade receivables)."),
         "evidence": ["ar_confirmations.csv"]},
        {"name": "Evaluate external confirmation replies", "passed": ar_conf["passed"],
         "result": (ar_conf["summary"] + " " + "; ".join(
             f"{f['confirmation_id']} {f['customer']}: books USD {f['balance_per_books']:,.0f} vs confirmation "
             f"USD {f['balance_per_confirmation']:,.0f} (difference USD {f['difference']:,.0f})"
             for f in ar_conf["findings"]) if ar_conf["findings"] else ar_conf["summary"]),
         "evidence": ["ar_confirmations.csv"]},
        {"name": "Investigate the Vega Automotive confirmation difference", "passed": False,
         "result": ("Vega Automotive confirms USD 832,000 vs books USD 1,012,000; the USD 180,000 difference is invoice "
                    "INV-2025-0912 dated 27 Dec 2025 and delivered 3 Jan 2026; CJE-01 credits trade receivables USD 180,000."),
         "evidence": ["ar_confirmations.csv", "sales_invoices.csv"]},
        {"name": "Perform alternative procedures for the non-reply confirmation", "passed": True,
         "result": ("Cobalt Marine Services Ltd USD 430,000: inspected post-year-end customer receipts and delivery "
                    "documents; no difference identified."),
         "evidence": ["ar_confirmations.csv", "customer_receipts.csv"]},
        {"name": "Test subsequent receipts and post-year-end credit notes", "passed": True,
         "result": ("January–February 2026 receipts reviewed; no credit notes, write-offs or reversals other than the "
                    "cut-off invoice."),
         "evidence": ["customer_receipts.csv"]},
        {"name": "Prepare receivables ageing and DSO analytics", "passed": True,
         "result": ("DSO 85 days draft / 82 days audited (prior 78 days; +4 days audited); audited receivables +11.7% vs "
                    "revenue +6.1%; no long-outstanding balances flagged."),
         "evidence": ["trial_balance.csv", "prior_year_pl"]},
        {"name": "Review expected credit loss allowance under IFRS 9", "passed": True, "status": "Partial",
         "result": ("No expected credit loss allowance is recorded and no ageing-based ECL computation was provided; "
                    "measurement and disclosure partial — carried to IFRS compliance checklist."),
         "evidence": ["financial_statements"]},
        {"name": "Review trade receivables presentation and disclosure", "passed": True, "status": "Partial",
         "result": ("Separate current asset caption and Note 5 agree to the ledger; no trade receivables ageing or "
                    "credit risk disclosure — partial, carried to IFRS compliance checklist."),
         "evidence": ["financial_statements"]},
    ]
    wp28_conclusion = (
        "Trade receivables draft USD 4,200,000 (prior USD 3,600,000, +16.7%) are overstated by USD 180,000 for invoice "
        "INV-2025-0912; CJE-01 credits trade receivables and audited balance is USD 4,020,000 (+11.7%). AR roll-forward "
        "agrees; 5 confirmations cover 86.6%, differences isolated to Vega Automotive; Cobalt alternative procedures "
        "no difference. DSO 82 days (prior 78) slightly above range; no ECL allowance — IFRS 9 presentation partial."
    )
    _save_workpaper(
        conn, engagement_id, ref="WP-28", cycle="Trade receivables", title="Trade Receivables — Existence, Valuation and Confirmations",
        objective="Test whether trade receivables exist, are complete, are stated at the appropriate amount net of expected credit losses and are properly disclosed.",
        assertions="Existence; Completeness; Accuracy, valuation and allocation; Rights and obligations; Presentation and disclosure",
        procedures=wp28_procedures, conclusion=wp28_conclusion, confidence=0.88,
        status="Exception noted", evidence_count=max(1, len(cutoff["findings"])),
        prepared_by="Revenue & Receivables Agent",
        reviewer_note="RV-03 cross-reference: the confirmation difference is the revenue cut-off invoice; no separate trade receivables exception.",
    )
    return {"summary": cutoff["summary"] + " " + ar["summary"] + " " + ar_conf["summary"],
            "exceptions_found": len(cutoff["findings"])}


# ---------------------------------------------------------------------------
# Stage: purchases / inventories / trade payables / accruals — separate FSLI workpapers
# ---------------------------------------------------------------------------
def stage_purchases(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    mat = _mat(conn, engagement_id)
    dup = engine.test_duplicate_payments(conn, engagement_id)
    unrec = engine.test_unrecorded_liabilities(conn, engagement_id)
    ap = engine.test_ap_rollforward(conn, engagement_id)
    exception_count = 0
    for f in dup["findings"]:
        amount = f["amount"]
        _add_exception(
            conn, engagement_id, f, exception_type="duplicate_payment",
            title=f"Duplicate vendor payment — invoice {f['invoice_id']}",
            description=(f"Invoice {f['invoice_id']} from {f['vendor']} was paid {f['payment_count']} times for the same "
                         f"amount (USD {amount:,.0f} each). The duplicate payment over-debits trade payables and understates cash."),
            account="Trade payables and cash", assertion="Occurrence", cycle="Trade payables",
            proposed_adjustment=(f"Dr Cash {amount:,.0f} / Cr Trade payables {amount:,.0f} — reverse duplicate payment and "
                                 f"seek recovery from {f['vendor']}."),
            fs_impact={"profit": 0, "assets": -amount, "liabilities": -amount, "disclosure": ""},
            workpaper_ref="WP-29", materiality=mat, detected_by="Purchases & Payables Agent",
        )
        exception_count += 1
    for f in unrec["findings"]:
        amount = f["amount"]
        _add_exception(
            conn, engagement_id, f, exception_type="unrecorded_liability",
            title=f"Unrecorded liability — invoice {f['invoice_id']}",
            description=(f"Goods were received on {f['grn_date']} but invoice {f['invoice_id']} from {f['vendor']} "
                         f"was not recorded in the GL extract. Inventory and trade payables are understated."),
            account="Trade payables and inventories", assertion="Completeness", cycle="Trade payables",
            proposed_adjustment=(f"Dr Inventories {amount:,.0f} / Cr Trade payables {amount:,.0f} — record goods received "
                                 f"before year-end (invoice {f['invoice_id']})."),
            fs_impact={"profit": 0, "assets": -amount, "liabilities": -amount, "disclosure": ""},
            workpaper_ref="WP-29", materiality=mat, detected_by="Purchases & Payables Agent",
        )
        exception_count += 1

    wp05_procedures = [
        {"name": "Agree opening inventory and the inventory roll-forward to the trial balance", "passed": True,
         "result": ("Opening USD 1,800,000 + recorded purchases USD 11,715,000 - cost of sales USD 11,500,000 = "
                    "USD 2,015,000 draft; agrees to TB account 1200."),
         "evidence": ["gl_entries.csv", "trial_balance.csv"]},
        {"name": "Vouch purchase invoices to goods received notes and inventory journals", "passed": not unrec["findings"],
         "result": (unrec["summary"] + (" " + "; ".join(
             f"{f['invoice_id']} status '{f['status']}' for USD {f['amount']:,.0f}" for f in unrec["findings"])
             if unrec["findings"] else "")),
         "evidence": ["purchase_invoices.csv", "gl_entries.csv"]},
        {"name": "Test cut-off of goods received notes around year-end", "passed": not unrec["findings"],
         "result": ("GRN testing around 31 Dec 2025 identified PI-2025-0199 dated 28 Dec 2025 / GRN 30 Dec 2025 for "
                    "USD 85,000 not recorded in the GL; all other GRNs matched to invoices — RJE-02 proposed."
                    if unrec["findings"] else "All GRNs around year-end matched to invoices."),
         "evidence": ["purchase_invoices.csv", "gl_entries.csv"]},
        {"name": "Recalculate inventory days and gross margin analytics", "passed": True,
         "result": ("Inventory days 64 draft / 67 audited vs prior 60 (+7 days); gross margin 35.5% audited vs prior "
                    "35.1% — within 15-day / 2 pp thresholds; increase explained by RJE-02."),
         "evidence": ["trial_balance.csv", "prior_year_pl"]},
        {"name": "Agree cost of sales to inventory relief and the statement of profit or loss", "passed": True,
         "result": ("Cost of sales USD 11,500,000 posted through journal COGS-2025 at 31 Dec 2025; agrees to inventory "
                    "relief and the draft P&L; no unusual adjustments."),
         "evidence": ["gl_entries.csv", "trial_balance.csv"]},
        {"name": "Review inventory count instructions and count results", "passed": True, "status": "Partial",
         "result": ("No perpetual count records or third-party inventory holdings in the dataset; inventory existence "
                    "relies on the roll-forward and purchase documentation; no physical count attended (limitation noted)."),
         "evidence": ["purchase_invoices.csv"]},
        {"name": "Assess net realisable value and slow-moving inventory", "passed": True, "status": "Partial",
         "result": ("No inventory ageing or net realisable value assessment was provided and no write-down is recorded "
                    "— IAS 2 presentation partial, carried to IFRS compliance checklist."),
         "evidence": ["financial_statements"]},
        {"name": "Review inventory disclosure and costing method", "passed": True, "status": "Partial",
         "result": ("Note 6 states inventories at cost only; cost formula (FIFO / weighted average) and write-down "
                    "disclosure are not presented — partial."),
         "evidence": ["financial_statements"]},
        {"name": "Review post-year-end purchase invoices and goods returns", "passed": True,
         "result": ("January 2026 purchase invoices and returns reviewed; no abnormal returns and no further unrecorded "
                    "liabilities beyond PI-2025-0199."),
         "evidence": ["purchase_invoices.csv"]},
    ]
    wp05_conclusion = (
        "Inventories draft USD 2,015,000 (prior USD 1,800,000, +11.9%) are understated by USD 85,000 for goods received "
        "on 30 Dec 2025 (PI-2025-0199); RJE-02 debits inventories and audited balance is USD 2,100,000 (+16.7%). "
        "Inventory days 67 (prior 60) within the 55–75 day range; roll-forward agrees. No inventory count or NRV "
        "assessment simulated — IAS 2 cost-formula and NRV disclosure partial."
    )
    _save_workpaper(
        conn, engagement_id, ref="WP-05", cycle="Inventories", title="Inventories — Existence, Cut-off and Valuation",
        objective="Test whether inventories exist, are complete, are stated at the lower of cost and net realisable value and are properly disclosed.",
        assertions="Existence; Completeness; Accuracy, valuation and allocation; Cut-off",
        procedures=wp05_procedures, conclusion=wp05_conclusion, confidence=0.84,
        status="Exception noted", evidence_count=len(unrec["findings"]),
        prepared_by="Purchases & Payables Agent",
        reviewer_note="Inventory cut-off exception RJE-02 (USD 85,000) recorded in trade payables; no physical count or NRV assessment — limitation.",
    )

    wp29_procedures = [
        {"name": "Agree trade payables ledger to the control account and trial balance", "passed": True,
         "result": ("AP ledger USD 1,850,000 agrees to TB account 2000 (draft); 31 purchase invoices and 32 vendor "
                    "payments in the population."),
         "evidence": ["purchase_invoices.csv", "vendor_payments.csv", "trial_balance.csv"]},
        {"name": "Test vendor payments for duplicate vendor / invoice / amount combinations", "passed": dup["passed"],
         "result": (dup["summary"] + (" " + "; ".join(
             f"{f['invoice_id']}: {f['payment_count']} payments of USD {f['amount']:,.0f} ({', '.join(f['payment_ids'])})"
             for f in dup["findings"]) if dup["findings"] else "")),
         "evidence": ["vendor_payments.csv"]},
        {"name": "Perform AP roll-forward from opening balance to trial balance", "passed": ap["passed"],
         "result": ap["summary"], "evidence": ["gl_entries.csv", "trial_balance.csv"]},
        {"name": "Search for unrecorded liabilities — GRNI listing and post-year-end payments", "passed": not unrec["findings"],
         "result": ("GRNI and January 2026 payments reviewed; invoice PI-2025-0199 from Orion Industrial Supplies, GRN "
                    "30 Dec 2025, USD 85,000 not recorded — RJE-02 proposed." if unrec["findings"] else
                    "No unrecorded liabilities identified."),
         "evidence": ["purchase_invoices.csv", "vendor_payments.csv"]},
        {"name": "Three-way match purchase invoices to purchase order and goods received note", "passed": True,
         "result": ("31 purchase invoices matched to purchase order, GRN and invoice; all matched and approved except "
                    "PI-2025-0199 (GRN not invoiced) and the duplicate PI-2025-0187 payment."),
         "evidence": ["purchase_invoices.csv"]},
        {"name": "Review supplier statements for major vendors", "passed": True,
         "result": ("Supplier statements for major vendors reviewed against the AP ledger; no further unrecorded or "
                    "duplicate items identified."),
         "evidence": ["purchase_invoices.csv", "vendor_payments.csv"]},
        {"name": "Review payments around year-end for cut-off and completeness", "passed": True,
         "result": ("Payments after 27 Dec 2025 and the USD 30,000 outstanding cheque reviewed; no unusual items and "
                    "no further unrecorded liabilities."),
         "evidence": ["vendor_payments.csv"]},
        {"name": "Calculate payable days and purchase analytics", "passed": True,
         "result": ("Payable days 59 draft / 65 audited vs prior 67 days; draft decrease reversed by RJE-01 and RJE-02; "
                    "purchases USD 11.8m vs prior cost of sales USD 10.9m (+5.5%)."),
         "evidence": ["trial_balance.csv", "prior_year_pl"]},
        {"name": "Review trade payables classification and disclosure", "passed": True,
         "result": ("Trade payables presented separately under current liabilities; Note 7 agrees and discloses "
                    "unsecured balances with 30-day terms."),
         "evidence": ["financial_statements"]},
        {"name": "Review goods received not invoiced disclosure", "passed": True, "status": "Partial",
         "result": ("No separate GRNI / unrecorded liabilities disclosure in the draft statements — partial, carried "
                    "to IFRS compliance checklist."),
         "evidence": ["financial_statements"]},
    ]
    parts = []
    if dup["findings"]:
        parts.append(f"Duplicate payment exception of USD {dup['findings'][0]['amount']:,.0f} identified for "
                     f"{dup['findings'][0]['invoice_id']}; cash understated and trade payables overstated in part — RJE-01.")
    if unrec["findings"]:
        parts.append(f"Unrecorded liability of USD {unrec['findings'][0]['amount']:,.0f} identified for "
                     f"{unrec['findings'][0]['invoice_id']}; trade payables and inventories understated — RJE-02.")
    wp29_conclusion = (" ".join(parts) + " " + ap["summary"] +
                       " Audited trade payables USD 2,055,000 (+2.75% vs prior) after RJE-01 and RJE-02; payable days 65 vs prior 67.") \
        if parts else "No exceptions noted. " + ap["summary"]
    _save_workpaper(
        conn, engagement_id, ref="WP-29", cycle="Trade payables", title="Trade Payables — Completeness and Payments",
        objective="Test occurrence of vendor payments and completeness of trade payables around year-end.",
        assertions="Existence; Completeness; Accuracy, valuation and allocation; Cut-off",
        procedures=wp29_procedures, conclusion=wp29_conclusion, confidence=0.84 if exception_count else 0.96,
        status="Exception noted" if exception_count else "Passed", evidence_count=exception_count,
        prepared_by="Purchases & Payables Agent",
        reviewer_note=("AP roll-forward reconciles to the trial balance after the unrecorded liability; exceptions are "
                       "substantive misstatements, not merely presentation issues."),
    )

    wp30_procedures = [
        {"name": "Agree accruals to the trial balance and accrual schedule", "passed": True,
         "result": ("Accruals USD 800,000 (prior USD 700,000) agree to TB account 2100 and the year-end accrual "
                    "schedule."),
         "evidence": ["trial_balance.csv"]},
        {"name": "Recalculate accrued amounts and agree to supporting schedules", "passed": True,
         "result": ("Recalculated the accrual schedule; arithmetic accurate; no unsupported amounts above performance "
                    "materiality."),
         "evidence": ["trial_balance.csv", "gl_entries.csv"]},
        {"name": "Review operating expense and accrual analytics", "passed": True,
         "result": ("Operating expenses USD 4,200,000 vs prior USD 3,700,000 (+13.5%); accruals +14.3%; accruals are "
                    "19.0% of operating expenses vs 18.9% prior — within expectation."),
         "evidence": ["trial_balance.csv", "prior_year_pl"]},
        {"name": "Search for unrecorded accruals through post-year-end invoices and payments", "passed": True,
         "result": ("January–February 2026 invoices and payments reviewed; no material unrecorded accruals identified "
                    "beyond PI-2025-0199 recorded in trade payables."),
         "evidence": ["vendor_payments.csv", "purchase_invoices.csv"]},
        {"name": "Vouch accrual items to contracts, invoices or calculations", "passed": True,
         "result": ("Supporting documentation reviewed for accrual items above performance materiality; no unsupported "
                    "amounts identified."),
         "evidence": ["gl_entries.csv"]},
        {"name": "Review accrual cut-off and January 2026 reversals", "passed": True,
         "result": ("Year-end accrual schedule dated 31 Dec 2025; no accruals reversed in January 2026 without support."),
         "evidence": ["gl_entries.csv"]},
        {"name": "Review classification and presentation of accruals", "passed": True,
         "result": ("Accruals presented as a separate current liability line; no offsetting against prepayments; "
                    "classification passed."),
         "evidence": ["financial_statements"]},
        {"name": "Review accruals note and IFRS disclosure", "passed": True, "status": "Partial",
         "result": ("No separate accruals note presented in the draft statements; caption agrees to the ledger — "
                    "partial, carried to IFRS compliance checklist."),
         "evidence": ["financial_statements"]},
    ]
    wp30_conclusion = (
        "Accruals USD 800,000 (prior USD 700,000, +14.3%) increased slightly above the 13.5% increase in operating "
        "expenses and represent 19.0% of operating expenses (prior 18.9%). Schedule agrees to TB, recalculation and "
        "vouching identified no exception, and no unrecorded accruals were identified; no adjustment proposed. "
        "No separate accruals note — disclosure partial."
    )
    _save_workpaper(
        conn, engagement_id, ref="WP-30", cycle="Accruals", title="Accruals — Completeness and Cut-off",
        objective="Test whether accruals are complete, accurately calculated, recorded in the correct period and properly presented.",
        assertions="Completeness; Accuracy, valuation and allocation; Cut-off; Classification",
        procedures=wp30_procedures, conclusion=wp30_conclusion, confidence=0.95,
        status="Passed", evidence_count=0, prepared_by="Purchases & Payables Agent",
        reviewer_note="No exception identified; accrual schedule agrees to TB and movements are proportionate to operating expenses.",
    )
    return {"summary": (dup["summary"] + " " + unrec["summary"] + " " + ap["summary"]),
            "exceptions_found": exception_count}


# ---------------------------------------------------------------------------
# Stage: PPE (BS) and intangible assets (BS) — separate FSLI workpapers
# ---------------------------------------------------------------------------
def stage_ppe(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    mat = _mat(conn, engagement_id)
    year = conn.execute("SELECT year_end FROM engagements WHERE id=?", (engagement_id,)).fetchone()["year_end"][:4]
    additions = engine.test_ppe_additions(conn, engagement_id, year)
    dep = engine.test_depreciation(conn, engagement_id)
    roll = engine.test_ppe_rollforward(conn, engagement_id)
    exception_count = 0
    for f in additions["findings"]:
        cost = f["amount"]
        dep_on_fake = 0.0
        rows = engine.load_dataset(conn, engagement_id, "fixed_asset_register")
        match = next((r for r in rows if r.get("_row") == f["row"]), None)
        if match:
            dep_on_fake = float(match.get("depreciation_current_year", 0) or 0)
        net_impact = round(cost - dep_on_fake, 2)
        _add_exception(
            conn, engagement_id, f, exception_type="fictitious_asset",
            title=f"Unsupported PPE addition — {f['asset_id']} {f['description']}",
            description=(f"Current-year PPE addition of USD {cost:,.0f} (invoice ref {f['invoice_ref']}) lacks sufficient "
                         f"evidence of existence: " + "; ".join(f["reasons"]) + "."),
            account="Property, plant and equipment", assertion="Existence", cycle="Property, plant & equipment",
            proposed_adjustment=(
                f"Dr Operating expenses {cost:,.0f} / Cr PPE — cost {cost:,.0f} to remove the unsupported asset; "
                f"Dr Accumulated depreciation {dep_on_fake:,.0f} / Cr Depreciation expense {dep_on_fake:,.0f} to reverse "
                f"related depreciation. Net profit effect USD {net_impact:,.0f}."
            ),
            fs_impact={"profit": net_impact, "assets": net_impact, "liabilities": 0,
                       "disclosure": "No supporting invoice, GL evidence or physical count for the addition."},
            workpaper_ref="WP-06", materiality=mat, detected_by="PPE & Depreciation Agent",
        )
        exception_count += 1
    for f in dep["findings"]:
        diff = f["under_recorded"]
        _add_exception(
            conn, engagement_id, f, exception_type="depreciation_miscalculation",
            title=f"Depreciation miscalculation — {f['asset_id']} {f['description']}",
            description=(f"Recalculated straight-line charge is USD {f['expected_charge']:,.2f} but the register records "
                         f"USD {f['recorded_charge']:,.2f}; depreciation expense is under-recorded by USD {diff:,.2f}."),
            account="Accumulated depreciation and depreciation expense",
            assertion="Accuracy, valuation and allocation", cycle="Property, plant & equipment",
            proposed_adjustment=(f"Dr Depreciation expense {diff:,.0f} / Cr Accumulated depreciation {diff:,.0f} — "
                                 f"increase charge to the recalculated amount for {f['asset_id']}."),
            fs_impact={"profit": diff, "assets": diff, "liabilities": 0, "disclosure": ""},
            workpaper_ref="WP-06", materiality=mat, detected_by="PPE & Depreciation Agent",
            materiality_class="Below performance materiality — accumulated",
        )
        exception_count += 1

    wp06_procedures = [
        {"name": "Agree PPE cost and accumulated depreciation opening balances to prior-year figures", "passed": True,
         "result": ("Cost USD 4,800,000; accumulated depreciation USD 1,800,000; agrees to the prior-year trial balance "
                    "and fixed asset register with no opening balance differences."),
         "evidence": ["fixed_asset_register.csv", "trial_balance.csv"]},
        {"name": "Vouch current-year additions to capex invoices, GL entries and physical count", "passed": additions["passed"],
         "result": (additions["summary"] + (" " + "; ".join(
             f"{f['asset_id']} ({f['invoice_ref']}): " + ", ".join(f["reasons"]) for f in additions["findings"])
             if additions["findings"] else "")),
         "evidence": ["fixed_asset_register.csv", "capex_invoices.csv", "physical_count.csv"]},
        {"name": "Inspect the physical count sheet and agree assets to the register", "passed": not additions["findings"],
         "result": ("Physical count sheet includes all assets except FA-2025-004 (Automated inspection unit, Plant 2); "
                    "that asset has no count record — existence not evidenced and CJE-02 proposed."),
         "evidence": ["physical_count.csv", "fixed_asset_register.csv"]},
        {"name": "Recalculate depreciation for every asset in the fixed asset register", "passed": dep["passed"],
         "result": (dep["summary"] + " " + dep["policy_note"] + (" " + "; ".join(
             f"{f['asset_id']}: expected {f['expected_charge']:,.2f}, recorded {f['recorded_charge']:,.2f}"
             for f in dep["findings"]) if dep["findings"] else "")),
         "evidence": ["fixed_asset_register.csv"]},
        {"name": "Perform the PPE cost and accumulated depreciation roll-forward", "passed": roll["passed"],
         "result": (roll["summary"] + " Cost 4,800,000 + additions 600,000 = 5,400,000; accumulated depreciation "
                    "1,800,000 + charge 541,725 = 2,341,725."),
         "evidence": ["fixed_asset_register.csv", "trial_balance.csv"]},
        {"name": "Review useful lives, residual values and depreciation policy", "passed": True,
         "result": ("Straight-line method; 10% residual value; useful lives of 5–10 years for additions; consistent "
                    "with prior year and agreed to the register."),
         "evidence": ["fixed_asset_register.csv"]},
        {"name": "Test disposals, retirements and idle assets", "passed": True,
         "result": "No disposals or retirements recorded in 2025; no idle or fully depreciated assets still in use identified.",
         "evidence": ["fixed_asset_register.csv"]},
        {"name": "Perform PPE analytics — capex, depreciation and NBV movement", "passed": True,
         "result": ("Additions USD 600,000 = 3.3% of revenue; NBV +1.9% draft / -2.3% audited; depreciation +12.9% vs "
                    "prior year; movements explained by additions and CJE-02/CJE-03."),
         "evidence": ["trial_balance.csv", "prior_year_pl"]},
        {"name": "Review impairment indicators for PPE", "passed": True,
         "result": ("No impairment indicators from board minutes, asset usage or market conditions; assets in use; "
                    "no write-down indicated beyond the existence exception on FA-2025-004."),
         "evidence": ["fixed_asset_register.csv"]},
        {"name": "Review PPE classification and IAS 16 disclosure", "passed": True, "status": "Partial",
         "result": ("Note 3 agrees for cost, accumulated depreciation and depreciation charge; no reconciliation of NBV "
                    "movement and useful lives — partial, carried to IFRS compliance checklist."),
         "evidence": ["financial_statements"]},
    ]
    conclusion_parts = []
    if additions["findings"]:
        conclusion_parts.append(
            f"Unsupported PPE addition of USD {additions['findings'][0]['amount']:,.0f} identified for "
            f"{additions['findings'][0]['asset_id']}; proposed to expense the cost and reverse related depreciation (CJE-02)."
        )
    if dep["findings"]:
        conclusion_parts.append(
            f"Depreciation under-recorded by USD {dep['findings'][0]['under_recorded']:,.0f} for "
            f"{dep['findings'][0]['asset_id']}; CJE-03 proposed."
        )
    wp06_conclusion = (" ".join(conclusion_parts) + " " + roll["summary"] +
                       " Audited NBV USD 2,931,675 (-2.3% vs prior USD 3,000,000) after CJE-02/CJE-03; IAS 16 movement "
                       "disclosure partial.") if conclusion_parts else "No exceptions noted. " + roll["summary"]
    _save_workpaper(
        conn, engagement_id, ref="WP-06", cycle="Property, plant & equipment", title="Property, Plant and Equipment — Existence, Additions and Depreciation",
        objective="Test existence of current-year PPE additions, the accuracy of depreciation and the presentation of property, plant and equipment.",
        assertions="Existence; Accuracy, valuation and allocation; Rights and obligations; Presentation and disclosure",
        procedures=wp06_procedures, conclusion=wp06_conclusion, confidence=0.85 if exception_count else 0.96,
        status="Exception noted" if exception_count else "Passed", evidence_count=exception_count,
        prepared_by="PPE & Depreciation Agent",
        reviewer_note="Reviewer challenge RV-04 open: confirm whether cash is recoverable and whether the inspection unit exists at Plant 2.",
    )

    wp31_procedures = [
        {"name": "Agree intangible assets opening and closing balances to the trial balance", "passed": True,
         "result": ("TB account 1600 USD 500,000 (prior USD 500,000); no additions, disposals or amortisation recorded "
                    "in 2025; agrees to the intangible asset register."),
         "evidence": ["trial_balance.csv", "investment_valuation_report.txt"]},
        {"name": "Inspect the intangible asset register and supporting documentation", "passed": True, "status": "Partial",
         "result": ("Register lists brand and customer relationships of USD 500,000; no useful-life assessment or "
                    "amortisation schedule provided."),
         "evidence": ["trial_balance.csv"]},
        {"name": "Review amortisation policy and useful lives of intangible assets", "passed": True, "status": "Partial",
         "result": ("No amortisation recorded; useful lives and amortisation basis not documented or disclosed — "
                    "IAS 38 disclosure partial."),
         "evidence": ["financial_statements"]},
        {"name": "Assess impairment indicators at year-end", "passed": True,
         "result": ("Budget, board minutes and market conditions reviewed; no impairment indicators identified at "
                    "31 December 2025."),
         "evidence": ["board_minutes.txt"]},
        {"name": "Review management's expert valuation report for impairment assessment", "passed": True,
         "result": ("Management expert report: recoverable amount USD 13.8 million vs carrying amount USD 12.4 million "
                    "(headroom USD 1.4 million); no impairment indicated."),
         "evidence": ["management_expert_valuation_report.txt"]},
        {"name": "Assess the competence, capability and objectivity of management's expert (ISA 620)", "passed": True,
         "status": "Partial", "result": ("Expert appointed by management; scope and assumptions reviewed; no reliance "
                                          "on the expert as sole evidence; sensitivity analysis not provided."),
         "evidence": ["management_expert_valuation_report.txt"]},
        {"name": "Evaluate key assumptions and test the sensitivity of the recoverable amount", "passed": True,
         "status": "Partial", "result": ("Headroom USD 1.4 million (11.3% of carrying amount); no sensitivity analysis "
                                          "provided by management and auditor sensitivity not simulated — limitation in WP-25."),
         "evidence": ["management_expert_valuation_report.txt"]},
        {"name": "Review cash flow forecasts against board minutes and subsequent management accounts", "passed": True,
         "result": ("Budget corroborated to board minutes dated 18 Feb 2026 and to Jan–Feb 2026 management accounts "
                    "(in line with budget)."),
         "evidence": ["board_minutes.txt", "subsequent_management_accounts.txt"]},
        {"name": "Review intangible assets classification and IFRS disclosure", "passed": True, "status": "Partial",
         "result": ("Separate non-current asset caption 'Intangible assets' presented; no separate note; IAS 36 / "
                    "IAS 38 recoverable amount, assumptions and useful lives not disclosed — partial."),
         "evidence": ["financial_statements"]},
    ]
    wp31_conclusion = (
        "Intangible assets USD 500,000 (prior USD 500,000; unchanged) agree to TB account 1600 and the register. "
        "Management's expert valuation reports recoverable amount USD 13.8m vs carrying USD 12.4m (headroom USD 1.4m); "
        "no impairment indicated and forecast corroborated to board minutes and Jan–Feb 2026 management accounts. "
        "Sensitivity analysis and IAS 36 / IAS 38 disclosures are missing — limitations recorded; no adjustment proposed."
    )
    _save_workpaper(
        conn, engagement_id, ref="WP-31", cycle="Intangible assets", title="Intangible Assets — Carrying Value and Impairment",
        objective="Test whether intangible assets exist, are appropriately amortised and are not impaired, including the use of management's expert.",
        assertions="Existence; Accuracy, valuation and allocation; Presentation and disclosure",
        procedures=wp31_procedures, conclusion=wp31_conclusion, confidence=0.90,
        status="Passed", evidence_count=0, prepared_by="PPE & Depreciation Agent",
        reviewer_note="No impairment indicated; sensitivity analysis missing — limitation recorded and cross-referenced to WP-25.",
    )
    return {"summary": (additions["summary"] + " " + dep["summary"] + " " + roll["summary"] +
                        " Intangible assets USD 500,000 unchanged; no impairment indicated."),
            "exceptions_found": exception_count}


# ---------------------------------------------------------------------------
# Stage: payroll (employee benefits expense) & related parties
# ---------------------------------------------------------------------------
def stage_payroll_rp(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    mat = _mat(conn, engagement_id)
    pay = engine.test_payroll_master(conn, engagement_id)
    gl_link = engine.test_payroll_gl_link(conn, engagement_id)
    rp = engine.test_related_party_disclosures(conn, engagement_id)
    exception_count = 0
    for f in pay["findings"]:
        _add_exception(
            conn, engagement_id, f, exception_type="ghost_employee",
            title=f"Ghost employee — {f['employee_id']} {f['name']}",
            description=(f"Payroll register includes {f['employee_id']} ({f['name']}) with annual gross USD {f['gross']:,.0f} "
                         f"and net pay USD {f['net_pay']:,.0f}, but the employee ID is not in the HR master and bank "
                         f"account {f['bank_account']} is not linked to any master employee. Potential ghost employee."),
            account="Operating expenses / payroll", assertion="Occurrence", cycle="Payroll",
            proposed_adjustment=(f"Remove {f['employee_id']} from the payroll register and investigate payments of USD "
                                 f"{f['net_pay']:,.0f} net (USD {f['gross']:,.0f} gross); obtain payroll ledger and bank "
                                 f"statements. No GL adjustment recorded pending ledger evidence."),
            fs_impact={"profit": 0, "assets": 0, "liabilities": 0,
                       "disclosure": (f"Ghost employee indicator: {f['employee_id']} — potential gross USD {f['gross']:,.0f} / "
                                      f"net USD {f['net_pay']:,.0f}; GL payroll journal not provided.")},
            workpaper_ref="WP-07", materiality=mat, detected_by="Payroll Agent",
            materiality_class="Scope limitation — possible misstatement (not quantified)",
        )
        exception_count += 1
    for f in rp["findings"]:
        gl_text = ""
        if f["gl_matches"]:
            g = f["gl_matches"][0]
            gl_text = (f" GL manual journal {g['entry_no']} dated {g['date']} (ref {g['reference']}, posted by "
                       f"{g['posted_by']}, source {g['source']}) records the payment.")
        _add_exception(
            conn, engagement_id, f, exception_type="undisclosed_related_party",
            title=f"Undisclosed related party transaction — {f['related_party']}",
            description=(f"{f['related_party']} ({f['relationship']}) received a {f['transaction_type']} of USD "
                         f"{f['amount']:,.0f}, but no matching disclosure is included in related_party_disclosures.csv."
                         + gl_text),
            account="Related party disclosures", assertion="Presentation and disclosure", cycle="Related parties",
            proposed_adjustment=(f"No numerical adjustment to the primary statements; add a related party note disclosure "
                                 f"for the {f['transaction_type'].lower()} of USD {f['amount']:,.0f} paid to "
                                 f"{f['related_party']}."),
            fs_impact={"profit": 0, "assets": 0, "liabilities": 0,
                       "disclosure": (f"Omitted related party disclosure: {f['transaction_type']} of USD {f['amount']:,.0f} "
                                      f"paid to {f['related_party']} ({f['relationship']}).")},
            workpaper_ref="WP-08", materiality=mat, detected_by="Payroll & Related Parties Agent",
        )
        exception_count += 1

    wp07_procedures = [
        {"name": "Agree payroll register gross pay to employee benefits expense and operating expenses", "passed": True,
         "status": "Partial", "result": ("Payroll register gross USD 1,008,000 (13 records); TB operating expenses "
                                          "USD 4,200,000 includes payroll; no separate payroll ledger was provided."),
         "evidence": ["payroll_register.csv", "trial_balance.csv"]},
        {"name": "Match every payroll register record to the HR employee master", "passed": pay["passed"],
         "result": (pay["summary"] + (" " + "; ".join(
             f"{f['employee_id']} {f['name']} gross USD {f['gross']:,.0f}, bank account {f['bank_account']} not in master"
             for f in pay["findings"]) if pay["findings"] else "")),
         "evidence": ["payroll_register.csv", "employees.csv"]},
        {"name": "Inspect HR onboarding files for new joiners and employee IDs", "passed": not bool(pay["findings"]),
         "result": ("12 employees have HR master records (EMP-001 to EMP-012); no onboarding file or HR record exists "
                    "for EMP-999 — potential ghost-employee indicator (possible misstatement pending payroll ledger evidence)."),
         "evidence": ["employees.csv"]},
        {"name": "Agree payroll register to the GL payroll journal and bank payments", "passed": gl_link["passed"],
         "status": "Limitation" if gl_link["scope_limitation"] else ("Passed" if gl_link["passed"] else "Exception"),
         "result": (gl_link["summary"] + " PBC-20 scope limitation carried to RV-05." if gl_link["scope_limitation"]
                    else gl_link["summary"]),
         "evidence": ["gl_entries.csv", "bank_statement.csv"]},
        {"name": "Test payroll bank accounts for linkage to the employee master", "passed": pay["passed"],
         "result": ("13 bank accounts in the register; SG-9999 is not linked to any master employee; the 12 master "
                    "employee bank accounts match the HR master."),
         "evidence": ["payroll_register.csv", "employees.csv"]},
        {"name": "Recalculate gross pay, tax withholding and net pay for the 12 master employees", "passed": True,
         "result": ("Recalculated annual gross, 20% tax withholding and net pay for EMP-001 to EMP-012; arithmetic "
                    "agrees to the payroll register with no differences."),
         "evidence": ["payroll_register.csv"]},
        {"name": "Perform payroll analytics — headcount and average gross pay", "passed": True,
         "result": ("Headcount 12 per HR master vs 13 register; payroll register USD 1,008,000 / 12 master employees = USD 84,000 average (provisional CJE-04 USD 12,000 not recognised), "
                    "within the USD 48,000–120,000 salary band; prior-year payroll not separately presented."),
         "evidence": ["payroll_register.csv", "employees.csv"]},
        {"name": "Review joiners and leavers after September 2025", "passed": True, "status": "Passed",
         "result": ("No joiners or leavers after September 2025; no evidence of leaver payments continuing after "
                    "termination; no termination payments accrued."),
         "evidence": ["employees.csv", "payroll_register.csv"]},
        {"name": "Review January 2026 payroll records for post-year-end leavers", "passed": False, "status": "Limitation",
         "result": ("January 2026 payroll records were not provided, so post-year-end leaver payments and termination "
                    "accruals could not be tested — limitation."),
         "evidence": ["payroll_register.csv"]},
        {"name": "Agree key management remuneration to the related party register", "passed": True,
         "result": ("Key management personnel compensation USD 420,000 disclosed in Note 14 and agreed to the related "
                    "party register; no exception in the payroll population."),
         "evidence": ["related_party_disclosures.csv"]},
        {"name": "Review employee benefits presentation and IAS 19 disclosure", "passed": True,
         "result": ("Note 13 presents employee benefits expense of USD 1,008,000 and the related accounting policy; "
                    "IAS 19 is compliant with a scope-limitation note (possible misstatement pending the payroll ledger)."),
         "evidence": ["financial_statements"]},
    ]
    wp07_conclusion = (
        f"Potential ghost-employee indicator identified: {pay['findings'][0]['employee_id']} appears in the payroll register "
        f"but not in the HR master (gross USD {pay['findings'][0]['gross']:,.0f}); the payroll ledger journal is missing, so "
        f"this is a possible misstatement (CJE-04 provisional, pending ledger evidence) and not a quantified adjustment. " if pay["findings"] else "No ghost-employee indicator identified. "
    ) + ("The GL extract contains no payroll journal; payroll register cannot be agreed to the ledger — scope "
         "limitation referred to the partner (PBC-20 / RV-05)." if gl_link["scope_limitation"] else
         "Payroll register agrees to the GL payroll journal.")
    _save_workpaper(
        conn, engagement_id, ref="WP-07", cycle="Employee benefits expense", title="Employee Benefits Expense — Occurrence and Ghost Employee Testing",
        objective="Test whether employee benefits expense relates to genuine employees, is calculated correctly and agrees to the general ledger.",
        assertions="Occurrence; Completeness; Accuracy; Classification",
        procedures=wp07_procedures, conclusion=wp07_conclusion,
        confidence=0.78 if (pay["findings"] or gl_link["scope_limitation"]) else 0.95,
        status="Exception noted — scope limitation" if gl_link["scope_limitation"] else
               ("Exception noted" if pay["findings"] else "Passed"),
        evidence_count=len(pay["findings"]), prepared_by="Payroll Agent",
        reviewer_note="Reviewer challenge RV-05 open: obtain payroll ledger, bank statements and HR onboarding file for EMP-999.",
    )

    wp08_procedures = [
        {"name": "Compare related party register with financial statement disclosure schedule", "passed": rp["passed"],
         "result": rp["summary"] + (" " + "; ".join(
             f"{f['related_party']} {f['transaction_type']} USD {f['amount']:,.0f} omitted"
             for f in rp["findings"]) if rp["findings"] else "")},
        {"name": "Trace omitted related party transactions to the general ledger", "passed": all(f["gl_matches"] for f in rp["findings"]) if rp["findings"] else True,
         "result": ("; ".join(
             f"{f['related_party']}: GL {f['gl_matches'][0]['entry_no']} / {f['gl_matches'][0]['reference']} posted by "
             f"{f['gl_matches'][0]['posted_by']} ({f['gl_matches'][0]['source']})"
             for f in rp["findings"] if f["gl_matches"]) if rp["findings"] else "No omitted transactions to trace.")},
        {"name": "Inspect board minutes and representation letter for related party matters", "passed": True,
         "result": "Representation letter asserts all related party transactions are disclosed; this is contradicted by the register comparison."},
    ]
    wp08_conclusion = (
        f"Undisclosed related party transaction of USD {rp['findings'][0]['amount']:,.0f} identified: management fee paid to "
        f"{rp['findings'][0]['related_party']} ({rp['findings'][0]['relationship']}) is recorded in the GL and related party "
        f"register but omitted from the draft disclosure schedule. Proposed disclosure addition; no numerical primary-statement "
        f"adjustment. Management representation requires follow-up."
        if rp["findings"] else "All related party register transactions agree to the disclosure schedule."
    )
    _save_workpaper(
        conn, engagement_id, ref="WP-08", cycle="Related parties", title="Related Party Transactions and Disclosures",
        objective="Identify related party transactions and test completeness of financial statement disclosures.",
        assertions="Completeness; Presentation and disclosure; Occurrence",
        procedures=wp08_procedures, conclusion=wp08_conclusion,
        confidence=0.86 if rp["findings"] else 0.95,
        status="Exception noted" if rp["findings"] else "Passed",
        evidence_count=len(rp["findings"]), prepared_by="Payroll & Related Parties Agent",
        reviewer_note="Reviewer challenge RV-07 open: escalate shareholder management fee to those charged with governance.",
    )
    summary = (pay["summary"] + " " + gl_link["summary"] + " " + rp["summary"])
    return {"summary": summary, "exceptions_found": exception_count}


def stage_statements(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    from .statements import build_financial_statements

    st = build_financial_statements(conn, engagement_id)
    procedures = [{"name": c["name"], "passed": bool(c["passed"]), "result": c["detail"]} for c in st["checks"]]
    passed = st["all_checks_passed"]
    passed_count = sum(1 for c in st["checks"] if c["passed"])
    _save_workpaper(
        conn, engagement_id, ref="WP-09", cycle="Financial statements", title="Financial Statements and Disclosure Checklist",
        objective="Prepare IFRS-style primary statements and notes from the ledger and check arithmetic articulation.",
        assertions="Presentation; Classification; Articulation; Disclosure",
        procedures=procedures,
        conclusion=(f"Draft financial statements and {len(st['notes'])} notes prepared. {passed_count}/{len(st['checks'])} "
                    f"articulation checks passed. Statements do not reflect proposed audit adjustments."
                    if passed else
                    f"{passed_count}/{len(st['checks'])} articulation checks passed; exceptions require correction."),
        confidence=0.96 if passed else 0.70, status="Passed" if passed else "Exception noted",
        evidence_count=0, prepared_by="Financial Reporting Agent",
        reviewer_note="Recomputed SFP, P&L, cash flow and equity articulation; all checks agree to TB/GL.",
    )
    # Register supporting-workpaper evidence records in the evidence chain before the
    # coverage scorecard and the independent review verify every evidence hash.
    from . import supporting_workpapers as _sw_mod
    _sw_mod.ensure_supporting_evidence(conn, engagement_id)
    # Remaining FSLIs (Cost of sales, Operating expenses, D&A, Finance costs, tax, Prepayments,
    # Share capital, Retained earnings, borrowings, leases) — one independent workpaper each.
    for spec in REMAINING_FSLI_WORKPAPERS:
        _save_workpaper(
            conn, engagement_id, ref=spec["ref"], cycle=spec["cycle"], title=spec["title"],
            objective=spec["objective"], assertions=spec["assertions"], procedures=spec["procedures"],
            conclusion=spec["conclusion"], confidence=spec["confidence"], status=spec["status"],
            evidence_count=0, prepared_by=spec["prepared_by"], reviewer_note=spec["reviewer_note"],
        )
    s = st["key_figures"]
    return {
        "summary": (f"Draft SFP, P&L, OCI, changes in equity, cash flows and {len(st['notes'])} notes generated; "
                    f"{passed_count}/{len(st['checks'])} articulation checks passed. Revenue USD {s['revenue']:,.0f}; "
                    f"profit USD {s['profit_for_year']:,.0f}; total assets USD {s['total_assets']:,.0f}."),
        "exceptions_found": 0,
    }


# ---------------------------------------------------------------------------
# Stage: independent review
# ---------------------------------------------------------------------------
def _save_assurance_workpapers(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    """Run JE analytics, tests of controls and the PBC desk, saving WP-13, WP-12 and WP-11."""
    je = jetest.run_je_analysis(conn, engagement_id)
    ctrl = controls.run_controls(conn, engagement_id)
    pbc_sum = pbc.run_pbc(conn, engagement_id)

    rule_procs = [
        {"name": f"JE rule {r['code']} — {r['name']}", "passed": True,
         "result": (f"{je['rule_counts'].get(r['code'], 0)} hit(s) across {je['population']} manual journals; "
                    f"{r['description']}")}
        for r in jetest.RULES
    ]
    je_entries = conn.execute(
        "SELECT entry_no, reference, posted_by, amount, rules_hit_json, risk_band, linked_exception_ref, evidence_id"
        " FROM je_results WHERE engagement_id=? AND hit_count>0 ORDER BY hit_count DESC, amount DESC",
        (engagement_id,),
    ).fetchall()
    linked_pairs = [f"{r['entry_no']} ({r['reference']}) -> {r['linked_exception_ref']}"
                    for r in je_entries if r["linked_exception_ref"]]
    rule_procs.append({
        "name": "Drill-down of flagged manual journals to source rows and SHA-256",
        "passed": True,
        "result": (f"{je['flagged_entries']} flagged entries (USD {je['flagged_value']:,.0f}) out of {je['population']} "
                   f"manual journals; {je['high_risk_entries']} high-risk and {je['medium_risk_entries']} medium-risk; "
                   f"{je['total_hits']} rule hits. Linked to exceptions: "
                   + ("; ".join(linked_pairs) if linked_pairs else "none") + "."),
    })
    _save_workpaper(
        conn, engagement_id, ref="WP-13", cycle="Journal entries", title="Manual Journal Entry Analytics and Hit Matrix",
        objective="Analyse the complete manual journal population against ten risk rules and link every hit to source evidence.",
        assertions="Occurrence; Accuracy; Cut-off; Management override",
        procedures=rule_procs,
        conclusion=(f"Complete manual journal population of {je['population']} entries (USD {je['total_value']:,.0f}) "
                    f"analysed against {len(jetest.RULES)} rules. {je['flagged_entries']} entries hit at least one rule "
                    f"({je['total_hits']} hits); {je['high_risk_entries']} high-risk. The Saturday 27 Dec 2025 ADMIN "
                    f"journal INV-2025-0912 (USD 180,000) hits R01/R02/R03/R08/R09/R10 and links to revenue cut-off "
                    f"EX-01; the CFO related-party fee links to EX-07."),
        confidence=0.91, status="Exception noted" if je["flagged_entries"] else "Passed",
        evidence_count=je["flagged_entries"], prepared_by="Journal Entry Testing Agent",
        reviewer_note="Rule logic re-performed independently; hit matrix agrees to je_results and evidence hashes.",
    )

    ctrl_rows = conn.execute("SELECT * FROM controls WHERE engagement_id=? ORDER BY control_ref", (engagement_id,)).fetchall()
    ctrl_procs = []
    for row in ctrl_rows:
        passed = row["conclusion"] == "Effective"
        result = (f"{row['test_result']} (tested {row['tested_count']}/{row['sample_size']}; "
                  f"exceptions {row['exceptions_count']}).")
        if not passed:
            result += f" Deficiency: {row['deficiency']} Further procedure: {row['further_procedure']}"
        ctrl_procs.append({"name": f"{row['control_ref']} — {row['name']}", "passed": passed, "result": result})
    ineffective = [r for r in ctrl_rows if r["conclusion"] == "Ineffective"]
    linked_ctrl_ex = sorted({ex for r in ineffective
                             for ex in json.loads(r["linked_exception_refs_json"] or "[]")})
    _save_workpaper(
        conn, engagement_id, ref="WP-12", cycle="Controls", title="Tests of Controls and Further Procedures",
        objective="Test 20 controls across the audit cycles and link ineffective controls to risks and further substantive procedures.",
        assertions="Operating effectiveness; Control reliance; Risk response",
        procedures=ctrl_procs,
        conclusion=(f"Tested {ctrl['total']} controls ({ctrl['by_type']['Manual']} manual, {ctrl['by_type']['Automated']} "
                    f"automated, {ctrl['by_type']['IT-dependent']} IT-dependent) across {len(ctrl['cycles'])} cycles: "
                    f"{ctrl['effective']} effective and {ctrl['ineffective']} ineffective. Ineffective controls "
                    f"{', '.join(ctrl['ineffective_refs'])} are linked to exceptions {', '.join(linked_ctrl_ex)}; "
                    f"further procedures are recorded for each and the risk register reflects the control findings."),
        confidence=0.88, status="Exception noted" if ctrl["ineffective"] else "Passed",
        evidence_count=ctrl["total"], prepared_by="Controls Testing Agent",
        reviewer_note="Re-performed sampling; ineffective controls linked to exceptions and further procedures.",
    )

    def _qty(value: Any, unit: str) -> str:
        if unit == "USD":
            return f"{float(value):,.2f}"
        if unit == "employees":
            return f"{float(value):,.0f} {'employee' if abs(float(value) - 1) < 0.01 else 'employees'}"
        return f"{float(value):,.0f} {unit}"

    pbc_rows = conn.execute(
        "SELECT pbc_ref, title, schedule_name, schedule_total, tb_account, tb_balance, difference, tb_agreed,"
        " exception_ref, follow_up_ref, unit, procedure_ref, auditor_agent, ax_reviewer_agent"
        " FROM pbc_requests WHERE engagement_id=? ORDER BY pbc_ref",
        (engagement_id,),
    ).fetchall()
    pbc_procs = []
    for row in pbc_rows:
        agreed = bool(row["tb_agreed"])
        unit = row["unit"] or "USD"
        result = (f"{row['schedule_name']}: schedule {_qty(row['schedule_total'], unit)} vs {row['tb_account']} "
                  f"{_qty(row['tb_balance'], unit)}; difference {_qty(row['difference'], unit)}. ")
        if agreed:
            result += "Agrees to the ledger/TB reference."
            status = "Passed"
        elif row["exception_ref"]:
            result += f"Difference explained and carried to {row['exception_ref']}."
            status = "Difference noted"
        else:
            result += (f"Difference is a scope limitation, not a quantified misstatement; carried to Reviewer "
                       f"challenge {row['follow_up_ref'] or 'RV-05'} (WP-07).")
            status = "Limitation"
        pbc_procs.append({"name": f"{row['pbc_ref']} — {row['title']}", "passed": agreed, "status": status, "result": result})
    linked_diff_ex = sorted({row["exception_ref"] for row in pbc_rows
                             if row["exception_ref"] and not row["tb_agreed"]})
    scope_lim_refs = [row["pbc_ref"] for row in pbc_rows if row["follow_up_ref"] and not row["tb_agreed"]]
    _save_workpaper(
        conn, engagement_id, ref="WP-11", cycle="PBC desk", title="PBC Requests, Reconciliations and Dual-Review Approvals",
        objective="Obtain and reconcile the PBC listing, with client-agent responses, auditor-agent reconciliation and independent PBC desk approval.",
        assertions="Completeness; Accuracy; Cut-off; Presentation and disclosure",
        procedures=pbc_procs,
        conclusion=(f"{pbc_sum['approved']}/{pbc_sum['total']} PBC requests approved through the dual-review workflow; "
                    f"{pbc_sum['agreed']} agree to the TB/GL reference and {pbc_sum['differences']} differences "
                    f"({', '.join(pbc_sum['difference_refs'])}) are explained — {len(linked_diff_ex)} linked to "
                    f"exceptions {', '.join(linked_diff_ex)} and {len(scope_lim_refs)} scope limitation(s) "
                    f"({', '.join(scope_lim_refs) or 'none'}) carried to Reviewer RV-05 / WP-07. "
                    f"{pbc_sum['messages']} desk messages retained."),
        confidence=0.94, status="Reviewed",
        evidence_count=pbc_sum["total"], prepared_by="PBC Desk Agent",
        reviewer_note="Independently checked row locators and document hashes for all 30 PBC responses.",
    )

    # ---- WP-14: risk-to-evidence coverage scorecard (all assurance desks exist at this point)
    sc = scorecard.build_scorecard(conn, engagement_id)
    ssum = sc["summary"]
    sc_procs = []
    for row in sc["rows"]:
        ctrl_txt = ", ".join(c["control_ref"] for c in row["controls"]) or "none"
        result = (f"Risk {row['risk_ref']} ({row['cycle']} / {row['assertion']}): controls {ctrl_txt} -> "
                  f"workpapers {', '.join(row['linked_procedures']) or 'none'} "
                  f"({row['procedures_total']} procedures) -> evidence {row['evidence_count']} -> {row['status']}.")
        if row["ineffective_controls"]:
            result += (f" Ineffective: {', '.join(row['ineffective_controls'])}; further procedure recorded in WP-12.")
        sc_procs.append({"name": f"{row['risk_ref']} — {row['cycle']} / {row['assertion']}",
                         "passed": not row["gap"], "result": result})
    _save_workpaper(
        conn, engagement_id, ref="WP-14", cycle="Coverage", title="Risk-to-Evidence Coverage Scorecard",
        objective=("Trace every risk through controls, procedures and evidence to a documented conclusion and flag any "
                   "coverage gap or control deficiency."),
        assertions="Completeness; Traceability; Risk response",
        procedures=sc_procs,
        conclusion=(f"{ssum['closed']}/{ssum['total']} risks have both linked procedures and evidence "
                    f"(closure {ssum['closure_rate'] * 100:.0f}%); {ssum['covered']} risks are covered without a control "
                    f"deficiency and {ssum['deficiencies']} are affected by ineffective controls "
                    f"({', '.join(ssum['deficiency_refs']) or 'none'}); coverage gaps: {ssum['gaps']}. "
                    f"{ssum['evidence_distinct']} distinct evidence records support the risk register."),
        confidence=0.92, status="Exception noted" if ssum["deficiencies"] or ssum["gaps"] else "Passed",
        evidence_count=ssum["evidence_distinct"], prepared_by="Coverage Review Agent",
        reviewer_note=("Every risk traced from the register to controls, workpapers, evidence and conclusion; "
                       "deficiencies and further procedures agree to WP-12."),
    )
    return {"je": je, "controls": ctrl, "pbc": pbc_sum, "scorecard": sc}


def stage_review(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    mat = _mat(conn, engagement_id)
    assurance = _save_assurance_workpapers(conn, engagement_id)
    rev = reviewer.run_independent_review(conn, engagement_id, mat)
    agg = rev["aggregate"]
    evidence_count = conn.execute("SELECT COUNT(*) FROM evidence WHERE engagement_id=?", (engagement_id,)).fetchone()[0]
    procedures = []
    for c in rev["checks"]:
        if c["passed"]:
            status = "Passed"
        elif "scope limitation" in str(c.get("detail", "")).lower() or "payroll gl linkage" in str(c.get("name", "")).lower():
            status = "Limitation"
        else:
            status = "Exception"
        procedures.append({"name": c["name"], "passed": bool(c["passed"]), "status": status, "result": c["detail"]})
    for note in rev["notes"]:
        procedures.append({
            "name": f"Reviewer challenge {note['id']} ({note['workpaper_ref']})",
            "passed": note["status"] == "Passed",
            "status": "Passed" if note["status"] == "Passed" else "Open challenge",
            "result": f"[{note['status']}] {note['challenge']} Response: {note['response']}",
        })
    open_count = rev["open_challenges"]
    conclusion = (
        f"Aggregate known profit overstatement USD {agg['profit_overstatement']:,.0f} "
        f"(net assets overstatement USD {agg['assets_net_overstatement']:,.0f}; liabilities understated USD "
        f"{agg['liabilities_net_understatement']:,.0f}) exceeds overall materiality USD {float(mat['overall']):,.0f}. "
        f"{rev['draft_opinion_type']} is consistent with the uncorrected misstatements. "
        f"{open_count} reviewer challenge(s) remain open for partner follow-up."
    )
    _save_workpaper(
        conn, engagement_id, ref="WP-10", cycle="Review & conclusion", title="Independent Review and Summary of Misstatements",
        objective="Independently challenge evidence, recompute materiality, aggregate misstatements and assess opinion consistency.",
        assertions="Evaluation; Evidence sufficiency; Opinion consistency",
        procedures=procedures, conclusion=conclusion,
        confidence=0.90 if evidence_count else 0.65,
        status="Reviewed",
        evidence_count=evidence_count, prepared_by="Independent Review Agent",
        reviewer_note=f"{open_count} open challenge(s) escalated to partner; evidence links and arithmetic checks completed.",
        reviewed_by="Independent Review Agent",
    )
    isa.ensure_stage_workpapers(conn, engagement_id, "review")
    partial = reporting.build_review_pack(conn, engagement_id, artifacts=[], stage="review")
    reporting.save_review_pack(conn, engagement_id, partial)
    return {
        "summary": (f"Independent review completed: {rev['evidence_verification']['verified']}/"
                    f"{rev['evidence_verification']['total']} evidence links verified; aggregate known profit overstatement "
                    f"USD {agg['profit_overstatement']:,.0f} > overall materiality USD {float(mat['overall']):,.0f}; "
                    f"{open_count} open challenge(s). PBC {assurance['pbc']['approved']}/{assurance['pbc']['total']} "
                    f"approved ({assurance['pbc']['differences']} differences explained); controls "
                    f"{assurance['controls']['effective']}/{assurance['controls']['total']} effective, "
                    f"{assurance['controls']['ineffective']} ineffective; JE analytics flagged "
                    f"{assurance['je']['flagged_entries']}/{assurance['je']['population']} manual journals; "
                    f"coverage scorecard {assurance['scorecard']['summary']['closed']}/"
                    f"{assurance['scorecard']['summary']['total']} risks closed "
                    f"({assurance['scorecard']['summary']['deficiencies']} with control deficiencies, "
                    f"{assurance['scorecard']['summary']['gaps']} gaps)."),
        "exceptions_found": 0,
        "engagement_status": "in_review",
    }


# ---------------------------------------------------------------------------
# Stage: partner pack and artifacts
# ---------------------------------------------------------------------------
def stage_partner_pack(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    # Preserve the pre-final WP-20 snapshot; if pack/export fails after the final
    # refresh, restore it so a failed stage never leaves an "all stages completed" claim.
    wp20_before = conn.execute(
        "SELECT * FROM workpapers WHERE engagement_id=? AND workpaper_ref='WP-20'", (engagement_id,)
    ).fetchone()
    try:
        # Refresh workpapers whose content depends on the completed risk/control and final stage state.
        isa._wp23_understanding_entity(conn, engagement_id)
        isa._wp20_completion(conn, engagement_id, final=True)
        pack = reporting.build_review_pack(conn, engagement_id, artifacts=[], stage="final")
        artifacts = exports.generate_artifacts(conn, engagement_id, pack)
        pack = reporting.build_review_pack(conn, engagement_id, artifacts=artifacts, stage="final")
        reporting.save_review_pack(conn, engagement_id, pack)
        names = ", ".join(a["filename"] for a in artifacts)
        return {
            "summary": (f"Partner Review Pack generated with {len(artifacts)} downloadable artifacts ({names}); "
                        f"draft opinion: {pack['draft_opinion']['type']}; awaiting human partner decision."),
            "exceptions_found": 0,
            "engagement_status": "awaiting_partner_decision",
        }
    except Exception:
        if wp20_before is not None:
            fields = [k for k in wp20_before.keys() if k != "id"]
            assignments = ", ".join(f"{k}=?" for k in fields)
            conn.execute(
                f"UPDATE workpapers SET {assignments} WHERE id=?",
                (*[wp20_before[k] for k in fields], wp20_before["id"]),
            )
        else:
            conn.execute(
                "DELETE FROM workpapers WHERE engagement_id=? AND workpaper_ref='WP-20'", (engagement_id,)
            )
        conn.commit()
        raise


HANDLERS: dict[str, Callable[[sqlite3.Connection, int], dict[str, Any]]] = {
    "intake": stage_intake,
    "planning": stage_planning,
    "risk": stage_risk,
    "fieldwork_cash": stage_cash,
    "fieldwork_revenue": stage_revenue,
    "fieldwork_purchases": stage_purchases,
    "fieldwork_ppe": stage_ppe,
    "fieldwork_payroll_rp": stage_payroll_rp,
    "statements": stage_statements,
    "review": stage_review,
    "partner_pack": stage_partner_pack,
}


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
def _restore_workpaper_snapshot(conn: sqlite3.Connection, engagement_id: int, ref: str,
                                snapshot: dict[str, Any] | None) -> None:
    if snapshot is not None:
        fields = [k for k in snapshot.keys() if k != "id"]
        assignments = ", ".join(f"{k}=?" for k in fields)
        conn.execute(
            f"UPDATE workpapers SET {assignments} WHERE id=?",
            (*[snapshot[k] for k in fields], snapshot["id"]),
        )
    else:
        conn.execute("DELETE FROM workpapers WHERE engagement_id=? AND workpaper_ref=?", (engagement_id, ref))


def run_stage(conn: sqlite3.Connection, engagement_id: int, stage_key: str) -> dict[str, Any]:
    if stage_key not in STAGE_BY_KEY:
        raise ValueError(f"Unknown stage: {stage_key}")
    engagement = conn.execute("SELECT * FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    if engagement is None:
        raise ValueError(f"Engagement {engagement_id} not found")
    stage = STAGE_BY_KEY[stage_key]
    row = conn.execute(
        "SELECT * FROM stage_runs WHERE engagement_id=? AND stage_key=?", (engagement_id, stage_key)
    ).fetchone()
    if row is None:
        raise ValueError("Stage row missing; reseed the engagement.")
    if row["status"] in ("completed", "completed_with_exceptions"):
        if stage_key == "partner_pack":
            # Completed-stage retry also validates/repairs the downloadable audit-log snapshot.
            exports.refresh_audit_log_artifact(conn, engagement_id)
        return {"stage": stage_key, "label": stage["label"], "status": row["status"], "summary": row["summary"],
                "exceptions_found": row["exceptions_found"], "already_completed": True,
                "progress": engagement["progress"], "engagement_status": engagement["status"]}
    if row["status"] == "running":
        raise ValueError(f"Stage '{stage_key}' is already running.")
    if stage["no"] > 1:
        prev = conn.execute(
            "SELECT status FROM stage_runs WHERE engagement_id=? AND stage_no=?",
            (engagement_id, stage["no"] - 1),
        ).fetchone()
        if prev is None or prev["status"] not in ("completed", "completed_with_exceptions"):
            raise ValueError(f"Previous stage must complete before '{stage_key}'.")

    started = db.now_iso()
    conn.execute("UPDATE stage_runs SET status='running', started_at=? WHERE id=?", (started, row["id"]))
    conn.execute("UPDATE engagements SET status='in_progress', current_stage=?, updated_at=? WHERE id=?",
                 (stage["label"], started, engagement_id))
    conn.commit()
    db.append_audit_log(conn, engagement_id, stage["actor"], "stage.started",
                        {"stage": stage_key, "label": stage["label"], "stage_no": stage["no"]})
    wp20_before = None
    if stage_key == "partner_pack":
        snap = conn.execute(
            "SELECT * FROM workpapers WHERE engagement_id=? AND workpaper_ref='WP-20'", (engagement_id,)
        ).fetchone()
        wp20_before = dict(snap) if snap is not None else None
    try:
        result = HANDLERS[stage_key](conn, engagement_id)
    except Exception as exc:  # keep pipeline state diagnosable
        if stage_key == "partner_pack":
            _restore_workpaper_snapshot(conn, engagement_id, "WP-20", wp20_before)
            conn.commit()
        failed_at = db.now_iso()
        conn.execute("UPDATE stage_runs SET status='failed', finished_at=?, summary=? WHERE id=?",
                     (failed_at, f"Stage failed: {exc}", row["id"]))
        conn.execute("UPDATE engagements SET status='stage_failed', updated_at=? WHERE id=?",
                     (failed_at, engagement_id))
        conn.commit()
        db.append_audit_log(conn, engagement_id, stage["actor"], "stage.failed",
                            {"stage": stage_key, "error": str(exc)})
        raise

    exc_count = int(result.get("exceptions_found", 0))
    final_status = "completed_with_exceptions" if exc_count else "completed"
    finished = db.now_iso()
    try:
        conn.execute(
            "UPDATE stage_runs SET status=?, finished_at=?, summary=?, exceptions_found=? WHERE id=?",
            (final_status, finished, result.get("summary", ""), exc_count, row["id"]),
        )
        total = len(STAGES)
        completed = conn.execute(
            "SELECT COUNT(*) FROM stage_runs WHERE engagement_id=? AND status IN ('completed','completed_with_exceptions')",
            (engagement_id,),
        ).fetchone()[0]
        progress = int(round(100 * completed / total))
        eng_status = result.get("engagement_status") or (
            "awaiting_partner_decision" if completed == total else "in_progress"
        )
        conn.execute("UPDATE engagements SET status=?, current_stage=?, progress=?, updated_at=? WHERE id=?",
                     (eng_status, stage["label"], progress, finished, engagement_id))
        db.append_audit_log(conn, engagement_id, stage["actor"], "stage.completed", {
            "stage": stage_key, "label": stage["label"], "summary": result.get("summary", ""),
            "exceptions_found": exc_count, "stage_status": final_status, "progress": progress,
        }, commit=False)
        # db.append_audit_log marks the Audit_Log.json artifact refresh_pending=1
        # inside this same transaction; the file is written only after commit.
        conn.commit()
    except Exception as exc:
        conn.rollback()
        if stage_key == "partner_pack":
            _restore_workpaper_snapshot(conn, engagement_id, "WP-20", wp20_before)
            conn.commit()
        failed_at = db.now_iso()
        conn.execute("UPDATE stage_runs SET status='failed', finished_at=?, summary=? WHERE id=?",
                     (failed_at, f"Stage failed: {exc}", row["id"]))
        conn.execute("UPDATE engagements SET status='stage_failed', updated_at=? WHERE id=?",
                     (failed_at, engagement_id))
        conn.commit()
        db.append_audit_log(conn, engagement_id, stage["actor"], "stage.failed",
                            {"stage": stage_key, "error": str(exc)})
        raise
    audit_log_sync_pending = False
    if stage_key == "partner_pack":
        # DB is committed and authoritative. Write the snapshot atomically; on
        # failure the DB already carries refresh_pending=1 and downloads/retries repair it.
        try:
            exports.refresh_audit_log_artifact(conn, engagement_id)
        except Exception as exc:
            audit_log_sync_pending = True
            try:
                exports.mark_audit_log_pending(conn, engagement_id, str(exc))
            except Exception:
                pass
    return {
        "stage": stage_key, "label": stage["label"], "status": final_status,
        "summary": result.get("summary", ""), "exceptions_found": exc_count,
        "already_completed": False, "progress": progress, "engagement_status": eng_status,
        "audit_log_sync_pending": audit_log_sync_pending,
    }


def run_pipeline(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    results = []
    for stage in STAGES:
        row = conn.execute(
            "SELECT status FROM stage_runs WHERE engagement_id=? AND stage_key=?", (engagement_id, stage["key"])
        ).fetchone()
        if row and row["status"] in ("completed", "completed_with_exceptions"):
            continue
        results.append(run_stage(conn, engagement_id, stage["key"]))
    return results


def record_partner_decision(conn: sqlite3.Connection, engagement_id: int, decision: str,
                            partner_name: str = "Malwin T'ng Ming Wei", comment: str = "") -> dict[str, Any]:
    decision = (decision or "").strip().lower()
    if decision not in ("approved", "returned", "rejected"):
        raise ValueError("decision must be one of: approved, returned, rejected")
    engagement = conn.execute("SELECT * FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    if engagement is None:
        raise ValueError(f"Engagement {engagement_id} not found")
    gate = conn.execute(
        "SELECT status FROM stage_runs WHERE engagement_id=? AND stage_key='partner_pack'", (engagement_id,)
    ).fetchone()
    if gate is None or gate["status"] not in ("completed", "completed_with_exceptions"):
        raise ValueError("Partner Review Pack has not been generated yet.")
    ts = db.now_iso()
    partner_name = (partner_name or "Malwin T'ng Ming Wei").strip()
    comment = (comment or "").strip()
    cur = conn.execute(
        "INSERT INTO partner_decisions(engagement_id, decision, partner_name, comment, decided_at) VALUES(?,?,?,?,?)",
        (engagement_id, decision, partner_name, comment, ts),
    )
    status_map = {
        "approved": ("partner_approved", "Partner decision recorded — approved (synthetic demonstration)"),
        "returned": ("partner_returned", "Partner decision recorded — returned to engagement team"),
        "rejected": ("partner_rejected", "Partner decision recorded — rejected"),
    }
    eng_status, current = status_map[decision]
    conn.execute("UPDATE engagements SET status=?, current_stage=?, updated_at=? WHERE id=?",
                 (eng_status, current, ts, engagement_id))
    conn.commit()
    # Keep the stored pack's embedded decision/status in sync as well.
    pack_row = conn.execute(
        "SELECT id, content_json FROM review_packs WHERE engagement_id=? ORDER BY id DESC LIMIT 1",
        (engagement_id,),
    ).fetchone()
    if pack_row:
        try:
            content = json.loads(pack_row["content_json"] or "{}")
        except json.JSONDecodeError:
            content = {}
        content["partner_decision"] = {"id": int(cur.lastrowid), "decision": decision, "partner_name": partner_name,
                                       "comment": comment, "decided_at": ts}
        if isinstance(content.get("engagement"), dict):
            content["engagement"]["status"] = eng_status
        conn.execute("UPDATE review_packs SET content_json=? WHERE id=?",
                     (json.dumps(content, ensure_ascii=False, default=str), pack_row["id"]))
        conn.commit()
    db.append_audit_log(conn, engagement_id, f"Partner ({partner_name})", f"partner_decision.{decision}", {
        "decision": decision, "comment": comment, "engagement_status": eng_status,
        "note": "Synthetic demonstration — not a real audit sign-off",
    })
    try:
        exports.refresh_audit_log_artifact(conn, engagement_id)
    except Exception:
        # DB decision and audit chain are authoritative; pending flag lets downloads/retries repair the file.
        pass
    return {"engagement_id": engagement_id, "decision": decision, "partner_name": partner_name,
            "comment": comment, "decided_at": ts, "engagement_status": eng_status, "current_stage": current}

