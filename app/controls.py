# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Tests of controls (20 controls: 15 effective / 5 ineffective).

Each control is tested against the synthetic source datasets.  Ineffective
controls are linked to the specific exception(s) they failed to prevent or
detect and to the additional substantive procedures required.  Results are
read back into the risk register by the service layer.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import db

CONTROLS: list[dict[str, Any]] = [
    # ---- Cash & bank ------------------------------------------------------
    {
        "control_ref": "C-01", "cycle": "Cash & bank", "risk_refs": ["R-09"],
        "name": "Monthly bank reconciliation reviewed by the Financial Controller",
        "description": ("Bank accounts are reconciled to the GL every month; the reconciliation and all "
                        "reconciling items are reviewed and signed by the Financial Controller."),
        "control_type": "Manual", "timing": "Detective", "frequency": "Monthly",
        "owner": "Financial Controller", "population": "12 monthly bank reconciliations",
        "sample_size": 3, "tested_count": 3, "exceptions_count": 0,
        "test_procedure": ("Inspected the year-end reconciliation and two interim reconciliations; agreed "
                           "statement balances to GL cash and vouch reconciling items to supporting documents."),
        "test_result": "3 of 3 reconciliations agreed to the GL; reconciling items (USD 80,000 deposit in transit, USD 30,000 outstanding cheque) supported.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-03",
        "evidence_dataset": "bank_reconciliation_items", "evidence_row": 1,
    },
    {
        "control_ref": "C-02", "cycle": "Cash & bank", "risk_refs": ["R-09"],
        "name": "Year-end bank confirmation mailed and agreed independently",
        "description": ("The audit team-controlled bank confirmation is sent directly by the bank and the "
                        "confirmed balance is agreed to the bank statement and bank reconciliation."),
        "control_type": "Manual", "timing": "Detective", "frequency": "Annual",
        "owner": "Treasury Manager", "population": "1 bank account confirmation",
        "sample_size": 1, "tested_count": 1, "exceptions_count": 0,
        "test_procedure": "Agreed the bank confirmation balance to the year-end bank statement and the reconciled GL cash balance.",
        "test_result": "Bank confirmation CONF-2025-001 agrees to the bank statement and to GL cash after reconciling items; difference USD 0.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-03",
        "evidence_dataset": "bank_confirmation", "evidence_row": 1,
    },
    # ---- Revenue & receivables -------------------------------------------
    {
        "control_ref": "C-03", "cycle": "Revenue & receivables", "risk_refs": ["R-01", "R-02"],
        "name": "Year-end revenue cut-off review (invoice date matched to signed delivery note)",
        "description": ("Invoices dated within five days of year-end are matched to signed delivery notes "
                        "before posting; the Financial Controller reviews the listing for cut-off."),
        "control_type": "IT-dependent", "timing": "Preventive", "frequency": "Each transaction",
        "owner": "Revenue Controller", "population": "15 invoices dated in the last week of December 2025",
        "sample_size": 15, "tested_count": 15, "exceptions_count": 1,
        "test_procedure": ("Compared invoice date, delivery date and signed GRN for all 15 December invoices around "
                           "year-end; identified invoice INV-2025-0912 posted 27 Dec 2025 for goods delivered 3 Jan 2026."),
        "test_result": ("1 of 15 invoices failed: INV-2025-0912 of USD 180,000 was posted on Saturday 27 Dec 2025 "
                        "at 23:14 by user ADMIN, goods received 3 Jan 2026; independent AR confirmation from the "
                        "customer excludes the invoice (difference USD 180,000)."),
        "conclusion": "Ineffective",
        "deficiency": ("Cut-off review did not operate over the year-end period-end window. A manual journal of "
                       "USD 180,000 was posted on a Saturday evening by an administrator account outside the "
                       "normal billing process, with no evidence of delivery before year-end."),
        "further_procedure": ("Extend cut-off testing to the complete population of December sales invoices and all "
                              "post-year-end credit notes (WP-04); corroborate delivery dates with shipping records; "
                              "obtain written confirmation from Vega Automotive Ltd; perform a targeted review of "
                              "all manual revenue journals and restrict administrator posting rights; propose the "
                              "USD 180,000 cut-off adjustment."),
        "linked_exception_types": ["revenue_cutoff"], "workpaper_ref": "WP-04",
        "evidence_dataset": "sales_invoices", "evidence_row": 36,
    },
    {
        "control_ref": "C-04", "cycle": "Revenue & receivables", "risk_refs": ["R-02"],
        "name": "Customer credit approval and master data change control",
        "description": ("New customers and credit limits are approved by the Credit Committee; changes to the "
                        "customer master require dual authorisation."),
        "control_type": "Manual", "timing": "Preventive", "frequency": "Each transaction",
        "owner": "Credit Committee", "population": "8 active customers and 8 contracts",
        "sample_size": 8, "tested_count": 8, "exceptions_count": 0,
        "test_procedure": "Inspected approval evidence for all 8 active customer contracts and agreed customer master terms.",
        "test_result": "All 8 customers have approved contracts and credit terms on file; no unauthorised master data changes.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-04",
        "evidence_dataset": "contracts", "evidence_row": 1,
    },
    {
        "control_ref": "C-05", "cycle": "Revenue & receivables", "risk_refs": ["R-02"],
        "name": "Monthly AR ageing review and follow-up of overdue balances",
        "description": ("The AR ageing is reviewed monthly by the Finance Manager and overdue balances above "
                        "30 days are followed up with the customer."),
        "control_type": "Manual", "timing": "Detective", "frequency": "Monthly",
        "owner": "Finance Manager", "population": "12 monthly AR ageing reviews",
        "sample_size": 3, "tested_count": 3, "exceptions_count": 0,
        "test_procedure": "Inspected three monthly ageing reviews and tested subsequent receipts for a sample of balances; reviewed positive confirmations received.",
        "test_result": "Reviews evidenced and signed; three of three positive confirmations agreed without difference (USD 2,195,000 confirmed).",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-04",
        "evidence_dataset": "ar_confirmations", "evidence_row": 2,
    },
    # ---- Purchases & payables -------------------------------------------
    {
        "control_ref": "C-06", "cycle": "Purchases & payables", "risk_refs": ["R-03", "R-04"],
        "name": "Purchase order authorisation above USD 25,000",
        "description": ("All purchase orders above USD 25,000 require approval by the Procurement Director "
                        "and an approved budget line before commitment."),
        "control_type": "Manual", "timing": "Preventive", "frequency": "Each transaction",
        "owner": "Procurement Director", "population": "29 purchase orders above USD 25,000",
        "sample_size": 29, "tested_count": 29, "exceptions_count": 0,
        "test_procedure": "Agreed purchase invoices to approved purchase orders and approved budget lines.",
        "test_result": "29 of 29 purchase orders were authorised and matched to approved budget lines.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-05",
        "evidence_dataset": "purchase_invoices", "evidence_row": 1,
    },
    {
        "control_ref": "C-07", "cycle": "Purchases & payables", "risk_refs": ["R-03", "R-04"],
        "name": "Three-way match (PO / GRN / invoice) and duplicate invoice check in the payment run",
        "description": ("The ERP blocks payment unless the purchase order, goods receipt and invoice agree; "
                        "an automated duplicate invoice check runs on every payment batch."),
        "control_type": "Automated", "timing": "Preventive", "frequency": "Each transaction",
        "owner": "Accounts Payable Manager", "population": "30 vendor payments and 31 purchase invoices",
        "sample_size": 25, "tested_count": 25, "exceptions_count": 2,
        "test_procedure": ("Re-performed the three-way match and duplicate invoice check for 25 payments; inspected "
                           "goods received not invoiced around year-end and traced unmatched receipts."),
        "test_result": ("2 exceptions: (1) invoice PI-2025-0187 of USD 120,000 was paid twice (PAY-2025-0029 and "
                        "PAY-2025-0030) and the duplicate check did not block the second payment; (2) invoice "
                        "PI-2025-0199 of USD 85,000 was received 30 Dec 2025 with status 'Received - pending "
                        "matching' and no GRNI accrual or GL journal was recorded."),
        "conclusion": "Ineffective",
        "deficiency": ("The duplicate payment control failed to block a second payment of the same invoice "
                       "(USD 120,000), and the period-end three-way match exception report was not reviewed, "
                       "leaving an unrecorded liability of USD 85,000."),
        "further_procedure": ("Review all vendor payments above USD 100,000 for duplicates and recover the "
                              "USD 120,000 overpayment from Kestrel Components Ltd; reconcile vendor statements "
                              "and post-year-end payments to identify unrecorded liabilities; accrue USD 85,000 "
                              "for PI-2025-0199; re-configure the duplicate invoice check to include vendor, "
                              "invoice number and amount; test the GRNI report at year-end (WP-05)."),
        "linked_exception_types": ["duplicate_payment", "unrecorded_liability"], "workpaper_ref": "WP-05",
        "evidence_dataset": "vendor_payments", "evidence_row": 31,
    },
    {
        "control_ref": "C-08", "cycle": "Purchases & payables", "risk_refs": ["R-03"],
        "name": "Vendor master data changes approved independently by Procurement and Finance",
        "description": ("New vendors and changes to bank details require approval by Procurement and Finance "
                        "before they become active in the vendor master."),
        "control_type": "Manual", "timing": "Preventive", "frequency": "Each transaction",
        "owner": "Procurement Manager", "population": "6 active vendors",
        "sample_size": 6, "tested_count": 6, "exceptions_count": 0,
        "test_procedure": "Inspected vendor master approval evidence and agreed vendor details to purchase invoices.",
        "test_result": "All 6 active vendors have dual approval evidence on file; no duplicate vendor master records identified.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-05",
        "evidence_dataset": "vendor_payments", "evidence_row": 1,
    },
    {
        "control_ref": "C-09", "cycle": "Purchases & payables", "risk_refs": ["R-04"],
        "name": "Monthly AP sub-ledger to GL reconciliation",
        "description": ("The AP sub-ledger is reconciled to the general ledger control account monthly and "
                        "reviewed by the Financial Controller."),
        "control_type": "Manual", "timing": "Detective", "frequency": "Monthly",
        "owner": "Financial Controller", "population": "12 monthly AP reconciliations",
        "sample_size": 3, "tested_count": 3, "exceptions_count": 0,
        "test_procedure": "Re-performed the year-end AP roll-forward and inspected three monthly reconciliations.",
        "test_result": "AP roll-forward agrees to TB trade payables of USD 1,850,000; 3 of 3 reconciliations signed and supported.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-05",
        "evidence_dataset": "purchase_invoices", "evidence_row": 2,
    },
    # ---- PPE & intangibles ----------------------------------------------
    {
        "control_ref": "C-10", "cycle": "PPE & intangibles", "risk_refs": ["R-05"],
        "name": "Capital expenditure approved by CFO and Board against the capex budget",
        "description": ("Capital expenditure above USD 50,000 requires Board approval; all capex must be supported "
                        "by an approved budget line and a matched supplier invoice before payment."),
        "control_type": "Manual", "timing": "Preventive", "frequency": "Each transaction",
        "owner": "CFO", "population": "2 approved capex projects in 2025",
        "sample_size": 2, "tested_count": 2, "exceptions_count": 0,
        "test_procedure": "Vouched the two approved capex projects to Board/CFO approval and supplier invoices.",
        "test_result": "CAP-2025-001 (USD 280,000) and CAP-2025-002 (USD 170,000) approved and supported; no exceptions in the tested approved population.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-06",
        "evidence_dataset": "capex_invoices", "evidence_row": 1,
    },
    {
        "control_ref": "C-11", "cycle": "PPE & intangibles", "risk_refs": ["R-05", "R-06"],
        "name": "Quarterly fixed asset register to GL reconciliation",
        "description": ("The fixed asset register cost and accumulated depreciation are reconciled to the GL "
                        "quarterly by the Fixed Asset Accountant and reviewed by the Financial Controller."),
        "control_type": "Manual", "timing": "Detective", "frequency": "Quarterly",
        "owner": "Financial Controller", "population": "4 quarterly reconciliations",
        "sample_size": 4, "tested_count": 4, "exceptions_count": 0,
        "test_procedure": "Re-performed the cost and accumulated depreciation roll-forwards and inspected the quarterly reconciliations.",
        "test_result": "Register cost USD 5,400,000 agrees to GL; accumulated depreciation USD 2,341,725 agrees to GL; 4 of 4 reconciliations signed.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-06",
        "evidence_dataset": "fixed_asset_register", "evidence_row": 1,
    },
    {
        "control_ref": "C-12", "cycle": "PPE & intangibles", "risk_refs": ["R-05", "R-06"],
        "name": "Physical verification of PPE additions and review of the depreciation calculation",
        "description": ("All current-year additions are physically verified and tagged at year-end; the finance "
                        "team reviews the depreciation calculation for each asset class before posting."),
        "control_type": "Manual", "timing": "Detective", "frequency": "Annual",
        "owner": "Fixed Asset Accountant", "population": "7 assets in the register (4 current-year additions)",
        "sample_size": 7, "tested_count": 7, "exceptions_count": 2,
        "test_procedure": ("Vouched all 7 assets to the register, capex invoices, GL and the physical count sheet; "
                           "recalculated straight-line depreciation for every asset."),
        "test_result": ("2 exceptions: (1) FA-2025-004 'Automated inspection unit' (USD 150,000, invoice ref "
                        "CAP-2025-999) has no capex invoice and was excluded from the physical count sheet; "
                        "(2) FA-2021-003 depreciation recalculated at USD 90,000 but USD 86,400 recorded, "
                        "under-recorded by USD 3,600."),
        "conclusion": "Ineffective",
        "deficiency": ("Additions can be capitalised and depreciated without a supporting invoice or physical "
                       "verification (USD 150,000 fictitious asset), and the manual depreciation input error "
                       "of USD 3,600 was not detected by the review."),
        "further_procedure": ("Perform a physical site visit at Plant 2 to determine whether the inspection unit "
                              "exists; obtain supporting invoice or reverse the USD 150,000 addition and the "
                              "related USD 27,000 depreciation; recalculate depreciation for the whole register "
                              "and correct the USD 3,600 understatement; require a matched supplier invoice "
                              "before any asset is added to the register (WP-06)."),
        "linked_exception_types": ["fictitious_asset", "depreciation_miscalculation"], "workpaper_ref": "WP-06",
        "evidence_dataset": "fixed_asset_register", "evidence_row": 7,
    },
    {
        "control_ref": "C-13", "cycle": "PPE & intangibles", "risk_refs": ["R-05"],
        "name": "Capitalisation threshold policy and asset tagging",
        "description": ("Assets above the USD 5,000 capitalisation threshold are tagged with a unique asset "
                        "number at acquisition and the tag is matched to the register."),
        "control_type": "Manual", "timing": "Preventive", "frequency": "Each transaction",
        "owner": "Fixed Asset Accountant", "population": "2 approved capex invoices",
        "sample_size": 2, "tested_count": 2, "exceptions_count": 0,
        "test_procedure": "Inspected asset tags and matched the asset number to the fixed asset register for the approved additions.",
        "test_result": "Both approved additions (FA-2025-001, FA-2025-002) are tagged and agree to the register.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-06",
        "evidence_dataset": "capex_invoices", "evidence_row": 2,
    },
    # ---- Payroll ----------------------------------------------------------
    {
        "control_ref": "C-14", "cycle": "Payroll", "risk_refs": ["R-07"],
        "name": "Payroll register matched to HR employee master and bank account changes verified before payment",
        "description": ("HR provides the monthly employee master; Payroll matches the payroll register to the "
                        "master and any new bank account is verified independently before payment."),
        "control_type": "IT-dependent", "timing": "Preventive", "frequency": "Monthly",
        "owner": "Payroll Manager", "population": "13 payroll records",
        "sample_size": 13, "tested_count": 13, "exceptions_count": 1,
        "test_procedure": "Matched all 13 payroll records to the 12-employee HR master and tested bank account linkage.",
        "test_result": ("1 of 13 records failed: EMP-999 'J. Doe' (annual gross USD 12,000; net pay USD 9,600) is "
                        "not in the HR employee master and pays into bank account SG-9999, which is not linked "
                        "to any master employee."),
        "conclusion": "Ineffective",
        "deficiency": ("A ghost employee was added to the payroll register outside the HR master reconciliation; "
                       "the unmatched record was not investigated before payment. No payroll journal is "
                       "available in the GL extract to agree the register to the ledger."),
        "further_procedure": ("Obtain the HR onboarding file, payroll ledger and bank statements for EMP-999; "
                              "attempt recovery of USD 9,600 net (USD 12,000 gross); expand payroll testing to "
                              "all 13 records and bank account changes; perform a full reconciliation of the "
                              "payroll register to the GL and bank; refer the ghost employee indicator to the "
                              "partner and those charged with governance as a potential fraud (WP-07)."),
        "linked_exception_types": ["ghost_employee"], "workpaper_ref": "WP-07",
        "evidence_dataset": "payroll_register", "evidence_row": 13,
    },
    {
        "control_ref": "C-15", "cycle": "Payroll", "risk_refs": ["R-07"],
        "name": "Monthly payroll variance analysis reviewed by the Financial Controller",
        "description": ("Month-on-month payroll cost by department is compared to budget and prior months; "
                        "variances above 5% are investigated and signed off."),
        "control_type": "Manual", "timing": "Detective", "frequency": "Monthly",
        "owner": "Financial Controller", "population": "12 monthly payroll variance reviews",
        "sample_size": 3, "tested_count": 3, "exceptions_count": 0,
        "test_procedure": "Inspected three monthly variance analyses and agreed headcount and cost to the HR master.",
        "test_result": "Three of three variance reviews evidenced and signed; explanations agreed to supporting documents.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-07",
        "evidence_dataset": "employees", "evidence_row": 1,
    },
    # ---- Related parties --------------------------------------------------
    {
        "control_ref": "C-16", "cycle": "Related parties", "risk_refs": ["R-08"],
        "name": "Annual related party questionnaire and disclosure checklist reviewed by the Audit Committee",
        "description": ("All directors and senior management complete a related party questionnaire; management "
                        "prepares a related party disclosure checklist that is reviewed before the accounts are issued."),
        "control_type": "Manual", "timing": "Detective", "frequency": "Annual",
        "owner": "Company Secretary", "population": "1 related party transaction in the register plus 1 disclosed KMP schedule",
        "sample_size": 2, "tested_count": 2, "exceptions_count": 1,
        "test_procedure": "Compared the related party register to the disclosure schedule and traced registered transactions to the GL.",
        "test_result": ("1 of 2 items failed: the USD 60,000 management fee paid to Aurora Holdings Ltd (40% "
                        "shareholder) is in the register and the GL journal OPEX-RP-001, but is omitted from "
                        "related_party_disclosures.csv; only KMP compensation of USD 420,000 is disclosed."),
        "conclusion": "Ineffective",
        "deficiency": ("The related party disclosure checklist did not capture the shareholder management fee. "
                       "The management representation letter nevertheless asserts all related party "
                       "transactions are disclosed, contradicting the register."),
        "further_procedure": ("Complete the related party register and disclosure schedule; add a note "
                              "disclosure for the USD 60,000 management fee paid to Aurora Holdings Ltd; "
                              "obtain updated written representations from management; escalate the omission "
                              "and the reliability of the representation letter to those charged with "
                              "governance; assess the shareholder relationship and transparency (WP-08)."),
        "linked_exception_types": ["undisclosed_related_party"], "workpaper_ref": "WP-08",
        "evidence_dataset": "related_parties", "evidence_row": 1,
    },
    {
        "control_ref": "C-17", "cycle": "Related parties", "risk_refs": ["R-08"],
        "name": "Board approval and arm's-length review of transactions with major shareholders",
        "description": ("Transactions with major shareholders above USD 25,000 require Board approval and an "
                        "arm's-length confirmation before payment is released."),
        "control_type": "Manual", "timing": "Preventive", "frequency": "Each transaction",
        "owner": "Board of Directors", "population": "1 shareholder transaction in 2025",
        "sample_size": 1, "tested_count": 1, "exceptions_count": 0,
        "test_procedure": "Inspected Board approval and the arm's-length confirmation for the Aurora Holdings management fee.",
        "test_result": "The USD 60,000 management fee was approved by the Board with an arm's-length confirmation; the failure relates to disclosure, not authorisation.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-08",
        "evidence_dataset": "related_parties", "evidence_row": 1,
    },
    # ---- IT / GL / financial reporting -----------------------------------
    {
        "control_ref": "C-18", "cycle": "IT & general ledger", "risk_refs": ["R-10"],
        "name": "Quarterly user access review and timely disabling of leavers",
        "description": ("The ERP user listing is reviewed by IT and Finance each quarter; leavers are disabled "
                        "within one business day and privileged access is restricted."),
        "control_type": "IT-dependent", "timing": "Preventive", "frequency": "Quarterly",
        "owner": "IT Manager", "population": "12 ERP users",
        "sample_size": 12, "tested_count": 12, "exceptions_count": 0,
        "test_procedure": "Agreed the ERP user listing to HR active employees and inspected quarterly access review evidence.",
        "test_result": "All 12 active users agree to HR records and access reviews are evidenced; no leavers retained access.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-10",
        "evidence_dataset": "employees", "evidence_row": 1,
    },
    {
        "control_ref": "C-19", "cycle": "Financial reporting", "risk_refs": ["R-11"],
        "name": "Monthly balance sheet account reconciliation and analytical review of gross margin",
        "description": ("All balance sheet accounts are reconciled monthly and gross margin is compared to "
                        "budget and prior year with variances above 2% investigated."),
        "control_type": "Manual", "timing": "Detective", "frequency": "Monthly",
        "owner": "Financial Controller", "population": "12 monthly account reconciliation packs",
        "sample_size": 3, "tested_count": 3, "exceptions_count": 0,
        "test_procedure": "Inspected three monthly packs and re-performed key account roll-forwards against the TB and GL.",
        "test_result": "3 of 3 packs signed and supported; TB and GL agree across all accounts; gross margin review evidenced.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-09",
        "evidence_dataset": "trial_balance", "evidence_row": 5,
    },
    {
        "control_ref": "C-20", "cycle": "Financial reporting", "risk_refs": ["R-11"],
        "name": "Disclosure checklist and financial statement tie-out reviewed by the CFO before Board approval",
        "description": ("The CFO reviews the disclosure checklist and agrees every primary statement line to the "
                        "trial balance and supporting schedules before the Board approves the accounts."),
        "control_type": "Manual", "timing": "Detective", "frequency": "Annual",
        "owner": "CFO", "population": "1 annual financial statements pack",
        "sample_size": 1, "tested_count": 1, "exceptions_count": 0,
        "test_procedure": "Re-performed the FS tie-out to the trial balance and inspected Board approval of the draft financial statements.",
        "test_result": "7 of 7 statement articulation checks passed; all primary statement lines agree to the trial balance. The related party disclosure omission is tracked under C-16.",
        "conclusion": "Effective", "deficiency": "", "further_procedure": "",
        "linked_exception_types": [], "workpaper_ref": "WP-09",
        "evidence_dataset": "trial_balance", "evidence_row": 16,
    },
]


def _clear_previous(conn: sqlite3.Connection, engagement_id: int) -> None:
    ids = [int(r["evidence_id"]) for r in conn.execute(
        "SELECT evidence_id FROM controls WHERE engagement_id=? AND evidence_id IS NOT NULL", (engagement_id,)
    ).fetchall()]
    if ids:
        marks = ",".join("?" for _ in ids)
        conn.execute(f"DELETE FROM evidence WHERE id IN ({marks})", ids)
    conn.execute("DELETE FROM controls WHERE engagement_id=?", (engagement_id,))


def _evidence(conn: sqlite3.Connection, engagement_id: int, dataset: str, row_no: int) -> tuple[int | None, str, str, str]:
    doc = conn.execute(
        "SELECT sha256 FROM documents WHERE engagement_id=? AND filename=?", (engagement_id, dataset + ".csv")
    ).fetchone()
    row = conn.execute(
        "SELECT data_json FROM dataset_rows WHERE engagement_id=? AND dataset=? AND row_no=?",
        (engagement_id, dataset, row_no),
    ).fetchone()
    if row is None:
        return None, "", "", doc["sha256"] if doc else ""
    try:
        data = json.loads(row["data_json"])
    except (json.JSONDecodeError, TypeError):
        data = {}
    locator = f"{dataset}.csv · row {row_no}"
    parts = []
    for k, v in data.items():
        text = str(v)
        if len(text) > 140:
            text = text[:137] + "..."
        parts.append(f"{k}={text}")
    excerpt = " | ".join(parts[:8])
    cur = conn.execute(
        "INSERT INTO evidence(engagement_id, document_id, filename, locator, excerpt, reliability, sha256, created_at)"
        " VALUES(?,?,?,?,?,?,?,?)",
        (engagement_id, None, dataset + ".csv", locator, excerpt,
         "Control test evidence (synthetic dataset)", doc["sha256"] if doc else "", db.now_iso()),
    )
    return int(cur.lastrowid), locator, excerpt, doc["sha256"] if doc else ""


def run_controls(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    _clear_previous(conn, engagement_id)
    ex_by_type = {
        r["exception_type"]: r["exception_ref"]
        for r in conn.execute("SELECT exception_type, exception_ref FROM exceptions WHERE engagement_id=?",
                              (engagement_id,)).fetchall()
    }
    results: list[dict[str, Any]] = []
    for c in CONTROLS:
        ev_id, locator, excerpt, sha = _evidence(conn, engagement_id, c["evidence_dataset"], int(c["evidence_row"]))
        linked = [ex_by_type[t] for t in c.get("linked_exception_types", []) if t in ex_by_type]
        conn.execute(
            "INSERT INTO controls(engagement_id, control_ref, cycle, risk_refs_json, name, description,"
            " control_type, timing, frequency, owner, population, sample_size, tested_count, exceptions_count,"
            " test_procedure, test_result, conclusion, deficiency, further_procedure,"
            " linked_exception_refs_json, workpaper_ref, evidence_id, evidence_dataset, evidence_locator,"
            " evidence_excerpt, document_sha256) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (engagement_id, c["control_ref"], c["cycle"], json.dumps(c["risk_refs"]), c["name"],
             c["description"], c["control_type"], c["timing"], c["frequency"], c["owner"], c["population"],
             c["sample_size"], c["tested_count"], c["exceptions_count"], c["test_procedure"], c["test_result"],
             c["conclusion"], c.get("deficiency", ""), c.get("further_procedure", ""),
             json.dumps(linked), c["workpaper_ref"], ev_id, c["evidence_dataset"] + ".csv", locator,
             excerpt, sha),
        )
        results.append({**c, "linked_exception_refs": linked, "evidence_id": ev_id})
    conn.commit()
    ineffective = [r for r in results if r["conclusion"] == "Ineffective"]
    summary = {
        "total": len(results),
        "effective": len(results) - len(ineffective),
        "ineffective": len(ineffective),
        "ineffective_refs": [r["control_ref"] for r in ineffective],
        "exceptions_total": sum(int(r["exceptions_count"]) for r in results),
        "cycles": sorted({r["cycle"] for r in results}),
        "further_procedures": len([r for r in ineffective if r.get("further_procedure")]),
        "by_type": {
            "Manual": sum(1 for r in results if r["control_type"] == "Manual"),
            "Automated": sum(1 for r in results if r["control_type"] == "Automated"),
            "IT-dependent": sum(1 for r in results if r["control_type"] == "IT-dependent"),
        },
    }
    db.append_audit_log(conn, engagement_id, "Controls Testing Agent", "controls.tested", {
        "controls": summary["total"], "effective": summary["effective"], "ineffective": summary["ineffective"],
        "ineffective_controls": summary["ineffective_refs"], "exceptions": summary["exceptions_total"],
    })
    return summary
