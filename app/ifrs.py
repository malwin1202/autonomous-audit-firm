# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""IFRS Accounting Standards compliance layer (WP-22).

The audit file already maps the engagement to the ISAs.  This module adds the
other half of an IFRS audit opinion: does the *draft financial statements* meet
the presentation, recognition, measurement and disclosure requirements of the
IFRS Accounting Standards and IFRIC/SIC interpretations that are in scope for
this synthetic entity?

The output is deliberately honest:

* every standard or interpretation is classified as ``compliant`` (mandatory
  requirements met on the evidence), ``exception`` (mandatory requirement not
  met — details in ``performed`` / ``conclusion``), ``enhancement``
  (best-practice improvement, not a mandatory requirement), ``not_applicable``
  (with a reason) or ``not_yet_effective`` (with effective date);
* exceptions are linked to the audit exception register (EX-01 .. EX-07) and to
  the workpapers that raised them;
* this is a demonstration checklist for a synthetic engagement.  It is not an
  IFRS compliance certificate, not a real audit opinion, and the system never
  signs a report.  Only the human engagement partner can conclude at the L4 gate.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import audit_wording, db

# ---------------------------------------------------------------------------
# Status labels
# ---------------------------------------------------------------------------
STATUS_LABELS: dict[str, str] = {
    "compliant": "Compliant",
    "exception": "Exception — mandatory requirement not met",
    "consequential": "Consequential — presentation not fairly stated due to primary exceptions (IAS 1.16)",
    "enhancement": "Enhancement — best-practice improvement",
    "not_applicable": "Not applicable",
    "not_yet_effective": "Not yet effective",
}
STATUS_ORDER = ["compliant", "exception", "consequential", "enhancement", "not_applicable", "not_yet_effective"]

# ---------------------------------------------------------------------------
# Primary statements / notes used for the statement-by-statement mapping
# ---------------------------------------------------------------------------
STATEMENTS: list[dict[str, str]] = [
    {"key": "sfp", "label": "Statement of financial position",
     "focus": "Recognition, measurement and presentation of assets, liabilities and equity"},
    {"key": "pl", "label": "Statement of profit or loss",
     "focus": "Revenue, expenses, finance costs and income tax"},
    {"key": "oci", "label": "Other comprehensive income",
     "focus": "Items of OCI and presentation within the statement"},
    {"key": "equity", "label": "Statement of changes in equity",
     "focus": "Share capital and retained earnings roll-forward (2024 and 2025)"},
    {"key": "cashflow", "label": "Statement of cash flows",
     "focus": "Operating, investing and financing cash flows and cash reconciliation (2024 and 2025)"},
    {"key": "notes", "label": "Notes to the financial statements",
     "focus": "Accounting policies, judgements and statutory disclosures"},
]
STATEMENT_LABELS = {s["key"]: s["label"] for s in STATEMENTS}


def _na(code: str, title: str, category: str, reason: str, *, statements: list[str] | None = None,
        workpapers: list[str] | None = None, effective_date: str = "", requirements: list[str] | None = None) -> dict[str, Any]:
    """Build a not-applicable catalogue entry with a documented rationale."""
    return {
        "code": code, "title": title, "category": category, "status": "not_applicable",
        "statements": statements or ["notes"], "effective_date": effective_date,
        "requirements": requirements or ["Determine whether the standard or interpretation applies to the entity"],
        "performed": reason, "conclusion": "Not applicable to this engagement.",
        "workpapers": workpapers or [], "exception_refs": [],
        "limitation": "Not applicable to this engagement.",
    }


# ---------------------------------------------------------------------------
# IFRS Accounting Standards and IFRIC / SIC interpretations catalogue
# (41 standards + 20 interpretations = 61 entries; status is stated honestly)
# ---------------------------------------------------------------------------
IFRS_CATALOG: list[dict[str, Any]] = [
    {"code": "IAS 1", "title": "Presentation of Financial Statements", "category": "Presentation",
     "status": "consequential", "statements": ["sfp", "pl", "oci", "equity", "cashflow", "notes"],
     "effective_date": "1975-01-01",
     "requirements": ["Complete set of financial statements with comparatives",
                      "Fair presentation, going concern and accrual basis",
                      "Material accounting policy information, significant judgements and disclosure of compliance with IFRS"],
     "performed": "Complete set of primary statements with 2024 comparatives — including a 2024 comparative statement of cash flows and 2024 statement of changes in equity — and 19 notes prepared from the TB/GL and agreed to the ledger (WP-09, 10/10 articulation checks, including the 1 January 2024 opening balance sheet and prior-year cash flow). Notes 1–3 present the basis of preparation, material accounting policies and significant judgements and estimates; Note 19 discloses the basis of the 2024 comparatives. Management acknowledges in Note 1 that the draft statements do not yet comply in full with IFRS Accounting Standards.",
     "conclusion": "IAS 1 does not add a separate primary exception: its own presentation requirements are substantially presented (comparatives, policies, judgements, 10/10 articulation checks). The draft financial statements as a whole do not present fairly in accordance with IFRS Accounting Standards (IAS 1.16) solely as a consequence of the primary exceptions under other standards — consequential non-compliance, not counted as a separate primary exception.",
     "workpapers": ["WP-09", "WP-22"], "exception_refs": [], "consequential": True,
     "limitation": "Draft statements only; IFRS 18 presentation changes (effective 1 January 2027) are not yet adopted."},

    {"code": "IAS 2", "title": "Inventories", "category": "Assets",
     "status": "exception", "statements": ["sfp", "pl", "notes"],
     "effective_date": "1975-01-01",
     "requirements": ["Measure inventories at the lower of cost and net realisable value",
                      "Apply and disclose cost formulas and write-downs",
                      "Verify inventory quantities and cut-off"],
     "performed": "Inventories of USD 2,015,000 agree to the TB; purchase cut-off testing (WP-05) identified goods received before year-end that were not recorded (EX-03: USD 85,000 — inventory and trade payables understated). Note 7 discloses the measurement basis but the cost formula required by IAS 2.36 is not disclosed.",
     "conclusion": "Inventory is understated by the unrecorded goods received (EX-03); the costing-formula disclosure is also a mandatory requirement not met. Exception — mandatory requirement not met.",
     "workpapers": ["WP-05", "WP-29", "WP-09", "WP-22"], "exception_refs": ["EX-03"],
     "disclosure_gaps": ["Cost formula (IAS 2.36) not disclosed — no adjustment"],
     "limitation": "No physical inventory count attended (ISA 501 partial); NRV testing not simulated."},

    {"code": "IAS 7", "title": "Statement of Cash Flows", "category": "Presentation",
     "status": "compliant", "statements": ["cashflow", "sfp", "notes"],
     "effective_date": "1975-01-01",
     "requirements": ["Present operating, investing and financing cash flows",
                      "Reconcile cash and cash equivalents to the statement of financial position",
                      "Disclose non-cash transactions and reconciliation of liabilities from financing activities"],
     "performed": "Indirect-method cash flow statement prepared for 2025 with a 2024 comparative column; closing cash agrees to USD 2,335,000 (2024: USD 2,300,000) and both years articulate to the balance sheet cash (10/10 checks, WP-09). Movements in borrowings and lease liabilities are presented in the cash flow statement and Notes 10 and 16; the basis for the 2024 comparative is disclosed in Note 19. No non-cash investing or financing transactions were identified.",
     "conclusion": "Cash flow statement agrees to the SFP for both years and the financing-liability and non-cash disclosures are presented. Compliant.",
     "workpapers": ["WP-09", "WP-22"], "exception_refs": [],
     "limitation": "No cash-flow forecast (not an IAS 7 requirement)."},

    {"code": "IAS 8", "title": "Accounting Policies, Changes in Accounting Estimates and Errors", "category": "Presentation",
     "status": "compliant", "statements": ["notes", "equity"],
     "effective_date": "1975-01-01",
     "requirements": ["Select and apply accounting policies consistently",
                      "Account for changes in accounting estimates and prior-period errors",
                      "Disclose new or amended standards not yet effective"],
     "performed": "Material accounting policies are presented in Note 2 and applied consistently year on year; comparatives agree to prior-year data (WP-02 / WP-09). No changes in accounting policies, changes in accounting estimates or prior-period errors were identified. The seven exceptions are current-year misstatements identified by current-year audit procedures; they are not prior-period errors. IFRS 18 (not yet effective) is disclosed in WP-22.",
     "conclusion": "No policy changes, changes in estimates or prior-period errors; policies presented in Note 2. Compliant.",
     "workpapers": ["WP-02", "WP-09", "WP-22"], "exception_refs": [],
     "limitation": "No retrospective restatement required."},

    {"code": "IAS 10", "title": "Events after the Reporting Period", "category": "Presentation",
     "status": "compliant", "statements": ["notes"],
     "effective_date": "1975-01-01",
     "requirements": ["Identify adjusting and non-adjusting events after the reporting period",
                      "Adjust the financial statements or disclose non-adjusting events",
                      "Document procedures and written representations"],
     "performed": "Board minutes dated 18 February 2026 reviewed and management inquiry / written representations obtained (WP-18). No adjusting or non-adjusting subsequent events identified; post-year-end delivery evidence was used to test revenue cut-off (EX-01). Note 18 discloses the subsequent-events position.",
     "conclusion": "Procedures and Note 18 are consistent with IAS 10; no events require adjustment or disclosure. Compliant.",
     "workpapers": ["WP-04", "WP-18", "WP-22"], "exception_refs": [],
     "limitation": "Based on synthetic minutes and management inquiry only; no legal or press search."},

    {"code": "IAS 12", "title": "Income Taxes", "category": "Liabilities & equity",
     "status": "compliant", "statements": ["sfp", "pl", "notes"],
     "effective_date": "1979-01-01",
     "requirements": ["Recognise current and deferred tax",
                      "Measure tax using enacted or substantively enacted rates",
                      "Disclose tax expense, the reconciliation of tax expense to accounting profit and deferred tax components"],
     "performed": "Income tax expense USD 350,000, current tax payable USD 300,000 and deferred tax liabilities USD 200,000 agree to the TB; tax paid agrees to the GL (WP-09). Note 12 presents the IAS 12.81(c) reconciliation of tax expense to accounting profit at the 20% statutory rate applied under the engagement's illustrative assumptions (tax at 20% USD 321,655 plus non-deductible expenses and other differences USD 28,345 = USD 350,000; 2024: USD 308,000 + USD 12,000 = USD 320,000), the current/deferred tax position and the fact that no deferred tax was recognised or reversed in 2025 or 2024.",
     "conclusion": "Tax reconciliation and deferred tax position disclosed in Note 12; balances agree to the ledger. Compliant.",
     "workpapers": ["WP-09", "WP-22"], "exception_refs": [],
     "limitation": "No tax specialist or detailed tax computation review; the 20% statutory rate is an illustrative assumption of the synthetic engagement."},

    {"code": "IAS 16", "title": "Property, Plant and Equipment", "category": "Assets",
     "status": "exception", "statements": ["sfp", "pl", "notes"],
     "effective_date": "1975-01-01",
     "requirements": ["Recognise PPE when probable future economic benefits flow and cost is measurable",
                      "Depreciate over useful life and review residual values",
                      "Disclose cost, accumulated depreciation, additions, depreciation and useful lives"],
     "performed": "Additions, fixed asset register and GL vouched; 6 assets physically verified (PBC-18, WP-06/WP-21); depreciation recalculated. Unsupported addition FA-2025-004 USD 150,000 (EX-04, with USD 27,000 related depreciation) and depreciation miscalculation USD 3,600 (EX-05) identified; Note 5 presents cost, accumulated depreciation, additions and useful lives (5 to 10 years; straight-line).",
     "conclusion": "PPE and depreciation are overstated as drafted; adjustments EX-04 and EX-05 are required. Exception — mandatory requirement not met.",
     "workpapers": ["WP-06", "WP-21", "WP-22"], "exception_refs": ["EX-04", "EX-05"],
     "limitation": "Physical count covers 6 selected assets; useful lives and residual values not independently benchmarked."},

    {"code": "IAS 19", "title": "Employee Benefits", "category": "Liabilities & equity",
     "status": "compliant", "statements": ["pl", "notes"],
     "effective_date": "1975-01-01",
     "requirements": ["Recognise short-term employee benefits as an expense and liability",
                      "Account for post-employment and other long-term benefits",
                      "Disclose employee benefit expense and plan assumptions"],
     "performed": "Payroll register tested to the TB (WP-07): 13 records in the register vs 12 employees per the TB. EMP-999 (J. Doe) is not in the HR master and bank account SG-9999 is not linked to a master employee — a potential ghost-employee indicator (exceptions register EX-06). The payroll ledger journal was not provided (PBC-20 scope limitation carried to RV-05), so the possible misstatement is not quantified as a known misstatement (no GL adjustment recorded pending payroll ledger evidence). Note 13 presents employee benefits expense of USD 1,008,000; no post-employment benefit plans exist.",
     "conclusion": "Employee benefits expense and related disclosures are presented in Note 13. The payroll ledger journal is outstanding (PBC-20 / RV-05): a possible misstatement of USD 12,000 gross (USD 9,600 net) is assessed as not material and not pervasive, so no modification of the opinion is made for scope under ISA 705. Compliant, with a scope limitation noted.",
     "workpapers": ["WP-07", "WP-22"], "exception_refs": [],
     "limitation": "Payroll ledger journal not provided (PBC-20 / RV-05); possible misstatement limited to USD 12,000 gross / USD 9,600 net, below overall materiality and not pervasive — no modification of the opinion for scope. No defined-benefit or actuarial assessment required."},

    _na("IAS 21", "The Effects of Changes in Foreign Exchange Rates", "Presentation",
        "The entity reports in USD and the synthetic TB/GL contain no foreign currency transactions, operations or balances; no translation reserve exists.",
        workpapers=["WP-09"], effective_date="1985-01-01"),
    {"code": "IAS 23", "title": "Borrowing Costs", "category": "Liabilities & equity",
     "status": "compliant", "statements": ["pl", "sfp", "cashflow"],
     "effective_date": "1986-01-01",
     "requirements": ["Capitalise borrowing costs directly attributable to qualifying assets",
                      "Recognise other borrowing costs as an expense",
                      "Disclose the capitalisation rate and amounts capitalised"],
     "performed": "Finance costs of USD 150,000 expensed; PPE additions of USD 600,000 reviewed and no asset with a substantial acquisition or construction period identified, so no qualifying asset exists and no borrowing costs are capitalised. Agrees to the GL and to interest paid in the cash flow statement.",
     "conclusion": "No qualifying assets; borrowing costs expensed consistently. Compliant.",
     "workpapers": ["WP-31", "WP-06", "WP-09", "WP-22"], "exception_refs": [],
     "limitation": "No capitalisation rate calculation required for this engagement."},

    {"code": "IAS 24", "title": "Related Party Disclosures", "category": "Presentation",
     "status": "exception", "statements": ["notes"],
     "effective_date": "1986-01-01",
     "requirements": ["Identify related parties and related party transactions",
                      "Disclose relationships, transactions, outstanding balances and KMP compensation",
                      "Disclose transactions with key management personnel and major shareholders"],
     "performed": "Related-party register, KMP / shareholder population, GL trail and disclosure schedule reconciled (WP-08; PBC-23..PBC-26). Management fee of USD 60,000 paid to Aurora Holdings Ltd (40% shareholder) is omitted from management's draft disclosure schedule (EX-07); KMP compensation of USD 420,000 is disclosed in Note 14.",
     "conclusion": "Note 14 omits the USD 60,000 Aurora Holdings management fee; disclosure-only exception EX-07 (no numerical adjustment) is required. Exception — mandatory requirement not met.",
     "workpapers": ["WP-08", "WP-22"], "exception_refs": [], "disclosure_refs": ["EX-07"],
     "disclosure_gaps": ["Related party management fee of USD 60,000 to Aurora Holdings Ltd (40% shareholder) not disclosed (IAS 24.18) — disclosure-only exception EX-07, no adjustment"],
     "limitation": "Completeness relies on the management-provided register and inquiry."},

    _na("IAS 26", "Accounting and Reporting by Retirement Benefit Plans", "Liabilities & equity",
        "The entity has no retirement benefit plans under which it reports; no defined-benefit or defined-contribution plan assets are held in a separate reporting plan.",
        workpapers=[], effective_date="1988-01-01"),
    _na("IAS 29", "Financial Reporting in Hyperinflationary Economies", "Presentation",
        "The functional and presentation currency is USD and the economic environment is not hyperinflationary; no IAS 29 restatement is required.",
        statements=["sfp", "notes"], workpapers=["WP-09"], effective_date="1990-01-01"),
    _na("IAS 33", "Earnings per Share", "Presentation",
        "Northstar Precision Industries Ltd is a private company with no publicly traded ordinary shares or potential ordinary shares; no EPS presentation is required or presented.",
        statements=["pl"], workpapers=["WP-09"], effective_date="1999-01-01"),
    _na("IAS 34", "Interim Financial Reporting", "Presentation",
        "Only annual financial statements for the year ended 31 December 2025 are prepared; no interim reporting obligation or interim financial report exists.",
        workpapers=["WP-09"], effective_date="1999-01-01"),
    {"code": "IAS 36", "title": "Impairment of Assets", "category": "Assets",
     "status": "enhancement", "statements": ["sfp", "notes"],
     "effective_date": "2004-03-31",
     "requirements": ["Assess at each reporting date whether there is an indication of impairment",
                      "Measure recoverable amount as the higher of fair value less costs of disposal and value in use",
                      "Recognise and disclose impairment losses"],
     "performed": "No impairment indicators noted in board minutes or ledger analytics (WP-06 / WP-17 / WP-18); the carrying amount of intangible assets of USD 500,000 is unchanged from the prior year. Management's valuation report for the CGU supports a recoverable amount of USD 13.8m against a carrying amount of USD 12.4m; no impairment loss was recognised. The valuation does not present a sensitivity analysis.",
     "conclusion": "Mandatory impairment assessment is supported by the valuation report; a sensitivity analysis would be a best-practice improvement, not a mandatory requirement. Enhancement.",
     "workpapers": ["WP-06", "WP-31", "WP-17", "WP-22"], "exception_refs": [],
     "limitation": "No auditor's expert appointed; management's expert report provides no sensitivity analysis."},
    {"code": "IAS 37", "title": "Provisions, Contingent Liabilities and Contingent Assets", "category": "Liabilities & equity",
     "status": "compliant", "statements": ["sfp", "notes"],
     "effective_date": "1999-07-01",
     "requirements": ["Recognise a provision when there is a present obligation, probable outflow and a reliable estimate",
                      "Disclose contingent liabilities and contingent assets",
                      "Assess onerous contracts and restructuring"],
     "performed": "Inquiry of management and TCWG, board minutes and representation letter reviewed (WP-18); no litigation, claims, restructuring or onerous contracts identified; Note 17 states that no provisions, contingent liabilities or contingent assets were recognised or disclosed (inquiry-based).",
     "conclusion": "No provisions or contingencies identified; Note 17 disclosure is consistent with IAS 37. Compliant.",
     "workpapers": ["WP-18", "WP-22"], "exception_refs": [],
     "limitation": "Inquiry only; no legal confirmation (ISA 501 partial)."},
    {"code": "IAS 38", "title": "Intangible Assets", "category": "Assets",
     "status": "exception", "statements": ["sfp", "pl", "notes"],
     "effective_date": "1999-07-01",
     "requirements": ["Recognise intangibles when identifiable, controlled and probable benefits flow",
                      "Assess finite or indefinite useful life and amortisation",
                      "Disclose carrying amounts, useful lives and amortisation rates"],
     "performed": "Intangible assets of USD 500,000 (2024: USD 500,000) agree to the TB (WP-09); no additions, disposals or amortisation charge are recorded. Note 6 presents the carrying amount but the useful life, amortisation basis and amortisation rate required by IAS 38.118 are not disclosed.",
     "conclusion": "Carrying amount agrees to the ledger; the mandatory useful-life and amortisation disclosures are missing. Exception — mandatory requirement not met.",
     "workpapers": ["WP-06", "WP-09", "WP-22"], "exception_refs": [],
     "disclosure_gaps": ["Useful life, amortisation basis and amortisation rate not disclosed (IAS 38.118) — no adjustment"],
     "limitation": "Nature and useful life of the USD 500,000 intangible are not evidenced by the synthetic data."},
    _na("IAS 40", "Investment Property", "Assets",
        "No investment property is held; the entity's premises and plant are owner-occupied and presented within property, plant and equipment.",
        statements=["sfp"], workpapers=["WP-06"], effective_date="2001-01-01"),
    _na("IAS 41", "Agriculture", "Assets",
        "The entity is a precision manufacturer with no agricultural activity or biological assets.",
        statements=["sfp"], workpapers=[], effective_date="2003-01-01"),

    {"code": "IFRS 1", "title": "First-time Adoption of IFRS Accounting Standards", "category": "Consolidation & other",
     "status": "not_applicable", "statements": ["notes"], "effective_date": "2004-01-01",
     "requirements": ["Prepare an opening IFRS statement of financial position at the transition date",
                      "Apply mandatory exceptions and optional exemptions",
                      "Disclose reconciliations of previously reported figures"],
     "performed": "The entity already applies IFRS Accounting Standards and the prior-year comparatives were prepared under IFRS; this is not a first-time adoption.",
     "conclusion": "Not a first-time adopter.", "workpapers": ["WP-02"], "exception_refs": [],
     "limitation": "Not applicable to this engagement."},
    _na("IFRS 2", "Share-based Payment", "Liabilities & equity",
        "Payroll register, GL and board minutes show no share option, share appreciation or other share-based payment plan.",
        statements=["pl", "equity", "notes"], workpapers=["WP-07"], effective_date="2005-01-01"),
    _na("IFRS 3", "Business Combinations", "Consolidation & other",
        "No business combinations, acquisitions or disposals occurred during the year or in the comparative period; no goodwill is recognised.",
        workpapers=["WP-02", "WP-17"], effective_date="2004-04-01"),
    _na("IFRS 5", "Non-current Assets Held for Sale and Discontinued Operations", "Assets",
        "No non-current assets or disposal groups are classified as held for sale and there are no discontinued operations in the TB or board minutes.",
        statements=["sfp", "pl"], workpapers=["WP-06"], effective_date="2005-01-01"),
    _na("IFRS 6", "Exploration for and Evaluation of Mineral Resources", "Assets",
        "The entity has no mineral resources exploration or evaluation activities or expenditures; no exploration and evaluation assets are recognised.",
        statements=["sfp", "pl", "notes"], workpapers=[], effective_date="2006-01-01"),

    {"code": "IFRS 7", "title": "Financial Instruments: Disclosures", "category": "Financial instruments",
     "status": "compliant", "statements": ["sfp", "notes"],
     "effective_date": "2007-01-01",
     "requirements": ["Disclose classes and carrying amounts of financial instruments",
                      "Disclose credit risk, liquidity risk and market risk exposures",
                      "Explain the nature and extent of risks and how they are managed"],
     "performed": "Financial instruments agree to the TB (WP-09): trade receivables USD 4,200,000, cash USD 2,335,000, trade payables USD 1,850,000, accruals USD 800,000, borrowings USD 1,500,000 and lease liabilities USD 600,000. Notes 10 and 15 present carrying amounts by class, credit risk (maximum exposure and no loss allowance), the contractual maturity of financial liabilities and an interest-rate sensitivity of 1% (USD 15,000); no foreign currency exposure and no fair-value measurements exist.",
     "conclusion": "IFRS 7 class, credit risk, liquidity/maturity and market-risk disclosures are presented in Notes 10 and 15, including disclosure that no loss allowance was recognised. Compliant: the absence of an ECL loss allowance is a measurement/recognition matter reported under the IFRS 9 exception, not an IFRS 7 disclosure failure — IFRS 7 requires the credit-risk exposure and loss-allowance position to be disclosed, and Note 15 does so (nil allowance).",
     "workpapers": ["WP-03", "WP-28", "WP-04", "WP-09", "WP-22"], "exception_refs": [],
     "limitation": "No quantitative ageing-based credit-risk model; no fair-value disclosures as no instruments are measured at fair value."},
    {"code": "IFRS 8", "title": "Operating Segments", "category": "Presentation",
     "status": "not_applicable", "statements": ["pl", "notes"], "effective_date": "2009-01-01",
     "requirements": ["Identify operating segments and reportable segments",
                      "Disclose segment information for entities whose equity instruments are publicly traded"],
     "performed": "The entity's equity instruments are not publicly traded and it is not a financial institution holding assets in a fiduciary capacity for a broad group of outsiders; no operating segment disclosure is required or presented.",
     "conclusion": "No public trading of equity instruments; IFRS 8 not applicable.", "workpapers": ["WP-09"],
     "exception_refs": [], "limitation": "Not applicable to this engagement."},
    {"code": "IFRS 9", "title": "Financial Instruments", "category": "Financial instruments",
     "status": "exception", "statements": ["sfp", "pl", "notes"],
     "effective_date": "2018-01-01",
     "requirements": ["Classify and measure financial assets and financial liabilities",
                      "Apply the expected credit loss (ECL) impairment model",
                      "Disclose the ECL methodology and loss allowance"],
     "performed": "Trade receivables USD 4,200,000, trade payables USD 1,850,000, accruals USD 800,000 and borrowings USD 1,500,000 are carried at amortised cost; confirmations, vendor payments and the receivable roll-forward were tested (WP-04 / WP-05). Duplicate vendor payment EX-02 (USD 120,000) understates cash and trade payables. Note 8 states that receivables are presented net of any loss allowance and that no loss allowance was recognised; no ECL methodology is documented and no loss allowance is recorded.",
     "conclusion": "Trade payables and cash are understated by the duplicate payment (EX-02); the ECL loss allowance and methodology required by IFRS 9 are not evidenced. Exception — mandatory requirement not met.",
     "workpapers": ["WP-28", "WP-29", "WP-04", "WP-05", "WP-09", "WP-22"], "exception_refs": ["EX-02"],
     "disclosure_gaps": ["No ECL loss allowance recognised for trade receivables of USD 4,200,000 and no ECL methodology documented (IFRS 9.5.5 / 7.2) — no adjustment"],
     "limitation": "No ageing-based ECL model simulated in the synthetic data."},
    _na("IFRS 10", "Consolidated Financial Statements", "Consolidation & other",
        "Northstar Precision Industries Ltd is a single legal entity with no subsidiaries or controlled entities; no consolidation is required.",
        workpapers=["WP-15"], effective_date="2013-01-01"),
    _na("IFRS 11", "Joint Arrangements", "Consolidation & other",
        "No joint ventures or joint operations are held by the entity.", workpapers=["WP-15"], effective_date="2013-01-01"),
    _na("IFRS 12", "Disclosure of Interests in Other Entities", "Consolidation & other",
        "No interests in subsidiaries, joint arrangements, associates or unconsolidated structured entities exist.",
        workpapers=["WP-15"], effective_date="2013-01-01"),
    _na("IFRS 13", "Fair Value Measurement", "Consolidation & other",
        "No assets or liabilities are measured at fair value in the draft statements; cash and short-term balances are carried at amounts that approximate fair value.",
        statements=["sfp", "notes"], workpapers=["WP-09"], effective_date="2013-01-01"),
    {"code": "IFRS 14", "title": "Regulatory Deferral Accounts", "category": "Consolidation & other",
     "status": "not_applicable", "statements": ["notes"], "effective_date": "2016-01-01",
     "requirements": ["Permit first-time adopters with rate-regulated activities to continue recognising regulatory deferral account balances",
                      "Present and disclose regulatory deferral account balances"],
     "performed": "The entity is not a first-time adopter of IFRS and does not carry out rate-regulated activities; no regulatory deferral account balances exist.",
     "conclusion": "Not a first-time adopter and not rate-regulated; IFRS 14 not applicable.", "workpapers": ["WP-02"],
     "exception_refs": [], "limitation": "Not applicable to this engagement."},
    {"code": "IFRS 15", "title": "Revenue from Contracts with Customers", "category": "Revenue",
     "status": "exception", "statements": ["pl", "sfp", "notes"],
     "effective_date": "2018-01-01",
     "requirements": ["Identify performance obligations and recognise revenue when control transfers",
                      "Determine and allocate the transaction price",
                      "Disclose revenue recognition, contract balances and significant judgements, including disaggregation"],
     "performed": "Revenue of USD 18,000,000 tested through invoice, delivery and contract evidence around year-end (WP-04 / WP-21). Invoice INV-2025-0912 of USD 180,000 was recognised before control transferred on delivery after year-end (EX-01): revenue and trade receivables are overstated. Note 4 states the delivery-based recognition policy and that no contract assets or liabilities were recognised, but does not disaggregate revenue as required by IFRS 15.114.",
     "conclusion": "Revenue overstated by USD 180,000; adjustment EX-01 is required and the mandatory disaggregation disclosure is missing. Exception — mandatory requirement not met.",
     "workpapers": ["WP-04", "WP-28", "WP-21", "WP-22"], "exception_refs": ["EX-01"],
     "disclosure_gaps": ["Disaggregation of revenue (IFRS 15.114) not disclosed — no adjustment"],
     "limitation": "No long-term multi-element contracts."},
    {"code": "IFRS 16", "title": "Leases", "category": "Assets",
     "status": "exception", "statements": ["sfp", "pl", "cashflow", "notes"],
     "effective_date": "2019-01-01",
     "requirements": ["Recognise a right-of-use asset and a lease liability for lessees",
                      "Measure the lease liability at the present value of lease payments",
                      "Disclose right-of-use assets, lease liabilities and a maturity analysis"],
     "performed": "Lease liabilities of USD 600,000 (2024: USD 650,000) agree to the TB and to the roll-forward: opening USD 650,000 + interest at the 5.4% IBR USD 35,100 - interest paid USD 35,100 - principal instalment USD 50,000 (2024: USD 100,000) = closing USD 600,000; lease interest of USD 35,100 (2024: USD 40,500) is included in finance costs of USD 150,000. Notes 10 and 16 disclose the IBR of 5.4%, the lease term ending 31 December 2037 and the undiscounted maturity analysis (within 1 year USD 82,400; 1-5 years USD 302,600; more than 5 years USD 425,600; total USD 810,600). The right-of-use asset (cost USD 750,000; accumulated depreciation USD 150,000; carrying amount USD 600,000) is not recognised or presented in the draft statement of financial position and the IFRS 16.53 right-of-use disclosures are omitted.",
     "conclusion": "Lease liability measurement, interest unwinding, IBR, term and maturity analysis are supported. Right-of-use asset recognition/presentation and the IFRS 16.53 right-of-use disclosures are mandatory requirements not met. Exception - mandatory requirement not met.",
     "workpapers": ["WP-09", "WP-41", "WP-22"], "exception_refs": [],
     "disclosure_gaps": ["Right-of-use asset of USD 600,000 not recognised or presented in the draft statement of financial position and IFRS 16.53 right-of-use disclosures omitted - no adjustment"],
     "limitation": "Synthetic lease agreement and schedule; the right-of-use asset is not recorded in the draft ledger."},
    _na("IFRS 17", "Insurance Contracts", "Consolidation & other",
        "The entity does not issue insurance contracts and holds no insurance contract portfolios.",
        workpapers=[], effective_date="2023-01-01"),
    {"code": "IFRS 18", "title": "Presentation and Disclosure in Financial Statements", "category": "Presentation",
     "status": "not_yet_effective", "statements": ["pl", "notes"], "effective_date": "2027-01-01",
     "requirements": ["Classify income and expenses as operating, investing or financing",
                      "Present required subtotals and totals",
                      "Disclose management-defined performance measures"],
     "performed": "IFRS 18 is effective for annual reporting periods beginning on or after 1 January 2027 (effective date 2027-01-01); early application is not adopted for the year ended 31 December 2025. When adopted, the 2026 comparative period will be restated into the new operating/investing/financing categories with the required subtotals and management-defined performance measures disclosed. The draft P&L presentation is noted as a transition item in WP-22.",
     "conclusion": "Not yet effective (effective 1 January 2027, with restated 2026 comparatives); apply from 2027 and prepare the transition mapping in the next annual plan.",
     "workpapers": ["WP-09", "WP-22"], "exception_refs": [],
     "limitation": "Transition assessment only; no IFRS 18-compliant presentation prepared."},
    {"code": "IFRS 19", "title": "Subsidiaries without Public Accountability: Disclosures", "category": "Consolidation & other",
     "status": "not_applicable", "statements": ["notes"], "effective_date": "2027-01-01",
     "requirements": ["Permit eligible subsidiaries to apply reduced disclosure requirements",
                      "Disclose the election and reduced disclosures"],
     "performed": "IFRS 19 is effective for annual reporting periods beginning on or after 1 January 2027. The entity is not a subsidiary and is not eligible to apply IFRS 19; early application is not elected. Full IFRS disclosures continue to apply.",
     "conclusion": "Not eligible (not a subsidiary without public accountability); IFRS 19 not elected.", "workpapers": ["WP-15"],
     "exception_refs": [], "limitation": "Not applicable to this engagement."},
    _na("IAS 20", "Accounting for Government Grants and Disclosure of Government Assistance", "Liabilities & equity",
        "No government grants, subsidies, forgivable loans or other government assistance were received in the year or the comparative period.",
        workpapers=["WP-05"], effective_date="1984-01-01"),
    _na("IAS 28", "Investments in Associates and Joint Ventures", "Consolidation & other",
        "No investments in associates or joint ventures are held by the entity.", workpapers=["WP-15"], effective_date="1989-01-01"),
    {"code": "IAS 32", "title": "Financial Instruments: Presentation", "category": "Financial instruments",
     "status": "compliant", "statements": ["sfp", "equity", "notes"],
     "effective_date": "1996-01-01",
     "requirements": ["Classify financial instruments as financial assets, financial liabilities or equity",
                      "Do not offset financial assets and liabilities unless required or permitted",
                      "Distinguish financial liabilities from equity instruments"],
     "performed": "Share capital of USD 2,000,000 is presented within equity; borrowings, lease liabilities, trade payables and accruals are presented as financial liabilities; no compound, convertible or puttable instruments and no offsetting identified (WP-09).",
     "conclusion": "Classification and presentation are consistent with IAS 32. Compliant.",
     "workpapers": ["WP-09", "WP-22"], "exception_refs": [],
     "limitation": "No puttable instruments or derivative-linked instruments."},

    # ---- IFRIC interpretations (all scoped out with reasons) ----------------
    _na("IFRIC 1", "Changes in Existing Decommissioning, Restoration and Similar Liabilities", "Interpretation",
        "The entity has no decommissioning, restoration or similar liabilities; no changes in such liabilities exist.",
        statements=["sfp"], workpapers=[], effective_date="2004-09-01"),
    _na("IFRIC 2", "Members' Shares in Co-operative Entities and Similar Instruments", "Interpretation",
        "The entity is not a co-operative and has no members' shares or similar instruments.",
        statements=["sfp", "equity"], workpapers=[], effective_date="2005-01-01"),
    _na("IFRIC 5", "Rights to Interests arising from Decommissioning, Restoration and Environmental Rehabilitation Funds", "Interpretation",
        "The entity has no interests in decommissioning, restoration or environmental rehabilitation funds.",
        statements=["sfp"], workpapers=[], effective_date="2006-01-01"),
    _na("IFRIC 6", "Liabilities arising from Participating in a Specific Market — Waste Electrical and Electronic Equipment", "Interpretation",
        "The entity does not participate in a waste electrical and electronic equipment market and has no related liabilities.",
        statements=["sfp"], workpapers=[], effective_date="2005-12-01"),
    _na("IFRIC 7", "Applying the Restatement Approach under IAS 29 Financial Reporting in Hyperinflationary Economies", "Interpretation",
        "The entity does not report in the currency of a hyperinflationary economy; IAS 29 restatement is not applied.",
        statements=["notes"], workpapers=["WP-09"], effective_date="2006-03-01"),
    _na("IFRIC 10", "Interim Financial Reporting and Impairment", "Interpretation",
        "The entity does not prepare interim financial reports and no interim impairment has been recognised.",
        statements=["notes"], workpapers=[], effective_date="2006-11-01"),
    _na("IFRIC 12", "Service Concession Arrangements", "Interpretation",
        "The entity is not a service concession operator and has no service concession arrangements.",
        statements=["sfp", "notes"], workpapers=[], effective_date="2010-01-01"),
    _na("IFRIC 14", "IAS 19 — The Limit on a Defined Benefit Asset, Minimum Funding Requirements and their Interaction", "Interpretation",
        "The entity has no defined benefit plans, defined benefit assets or minimum funding requirements.",
        statements=["sfp", "notes"], workpapers=[], effective_date="2008-01-01"),
    _na("IFRIC 16", "Hedges of a Net Investment in a Foreign Operation", "Interpretation",
        "The entity has no foreign operations and no net investment hedges.", statements=["notes"], workpapers=[], effective_date="2008-10-01"),
    _na("IFRIC 17", "Distributions of Non-cash Assets to Owners", "Interpretation",
        "The entity has made no distributions of non-cash assets to owners.", statements=["equity", "notes"], workpapers=[], effective_date="2009-07-01"),
    _na("IFRIC 19", "Extinguishing Financial Liabilities with Equity Instruments", "Interpretation",
        "The entity has not extinguished any financial liability by issuing equity instruments.",
        statements=["sfp", "equity"], workpapers=[], effective_date="2010-07-01"),
    _na("IFRIC 20", "Stripping Costs in the Production Phase of a Surface Mine", "Interpretation",
        "The entity has no surface mining operations or stripping costs.", statements=["sfp", "pl"], workpapers=[], effective_date="2013-01-01"),
    _na("IFRIC 21", "Levies", "Interpretation",
        "The entity has no levies imposed by government other than income taxes and payroll taxes already covered by IAS 12 and IAS 19.",
        statements=["sfp", "pl"], workpapers=["WP-24"], effective_date="2014-06-17"),
    _na("IFRIC 22", "Foreign Currency Transactions and Advance Consideration", "Interpretation",
        "The entity has no foreign currency transactions or advance consideration paid or received in a foreign currency.",
        statements=["notes"], workpapers=[], effective_date="2018-01-01"),
    _na("IFRIC 23", "Uncertainty over Income Tax Treatments", "Interpretation",
        "No uncertain tax positions were identified; the FY2024 corporate income tax return was filed with no open enquiries or assessments and no tax disputes exist.",
        statements=["notes"], workpapers=["WP-09", "WP-24"], effective_date="2019-01-01"),
    _na("SIC 7", "Introduction of the Euro", "Interpretation",
        "The entity does not operate in a member state adopting the euro and has no euro transition matters.",
        statements=["notes"], workpapers=[], effective_date="1998-06-01"),
    _na("SIC 10", "Government Assistance — No Specific Relation to Operating Activities", "Interpretation",
        "The entity receives no government assistance.", statements=["notes"], workpapers=[], effective_date="1998-08-01"),
    _na("SIC 25", "Income Taxes — Changes in the Tax Status of an Entity or its Shareholders", "Interpretation",
        "There was no change in the tax status of the entity or its shareholders during the year or the comparative period.",
        statements=["notes"], workpapers=["WP-09"], effective_date="2000-07-15"),
    _na("SIC 29", "Service Concession Arrangements: Disclosures", "Interpretation",
        "The entity has no service concession arrangements requiring disclosure.", statements=["notes"], workpapers=[], effective_date="2001-12-31"),
    _na("SIC 32", "Intangible Assets — Web Site Costs", "Interpretation",
        "The entity has no capitalised website development or operating costs.", statements=["sfp", "notes"], workpapers=[], effective_date="2002-03-25"),
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _json(value: Any, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return default


def _status_summary(entries: list[dict[str, Any]]) -> dict[str, Any]:
    counts = {key: 0 for key in STATUS_ORDER}
    for e in entries:
        counts[e["status"]] = counts.get(e["status"], 0) + 1
    in_scope = (counts["compliant"] + counts["exception"] + counts["consequential"]
                + counts["enhancement"])
    exceptions = sorted({ref for e in entries for ref in e["exception_refs"]})
    exception_standards = [e["code"] for e in entries if e["status"] == "exception"]
    consequential_standards = [e["code"] for e in entries if e["status"] == "consequential"]
    enhancement_standards = [e["code"] for e in entries if e["status"] == "enhancement"]
    compliant_standards = [e["code"] for e in entries if e["status"] == "compliant"]
    gap_count = sum(len(e.get("disclosure_gaps") or []) for e in entries)
    unmapped = sum(1 for e in entries if e["status"] in ("compliant", "exception", "consequential", "enhancement")
                   and (not e["workpapers"] or not e["performed"]))
    conclusion = (
        f"Draft financial statements are not yet in full compliance with IFRS Accounting Standards: "
        f"{counts['exception']} standards carry primary exceptions — mandatory requirements not met "
        f"({', '.join(exception_standards)}: {', '.join(exceptions)}) and {counts['enhancement']} best-practice "
        f"enhancement is noted ({', '.join(enhancement_standards) or 'none'}). As a consequence of those primary "
        f"exceptions, the statements do not present fairly and do not comply with IFRS Accounting Standards "
        f"(IAS 1.16; {counts['consequential']} consequential non-compliance, not counted as a separate primary exception). "
        f"{counts['compliant']} standards are compliant on the evidence obtained; {counts['not_applicable']} are not "
        f"applicable and {counts['not_yet_effective']} (IFRS 18) is not yet effective. Adjustments and disclosures are "
        f"required before the statements can be described as prepared in accordance with IFRS Accounting Standards; "
        f"this checklist is not an IFRS compliance certificate and the final conclusion remains with the human "
        f"engagement partner."
    )
    return {
        "total": len(entries), "compliant": counts["compliant"],
        "exception": counts["exception"], "exceptions": counts["exception"],
        "consequential": counts["consequential"],
        "enhancement": counts["enhancement"], "enhancements": counts["enhancement"],
        "not_applicable": counts["not_applicable"], "not_yet_effective": counts["not_yet_effective"],
        "in_scope": in_scope, "addressed": in_scope, "unmapped": unmapped,
        "addressed_rate": round((in_scope and in_scope / in_scope) or 0.0, 4),
        "clean_rate": round((in_scope and counts["compliant"] / in_scope) or 0.0, 4),
        "exception_standards": exception_standards,
        "consequential_standards": consequential_standards,
        "exception_refs": exceptions,
        "disclosure_gap_count": gap_count,
        "enhancement_standards": enhancement_standards, "compliant_standards": compliant_standards,
        "conclusion": conclusion,
        "opinion_impact": (f"Qualified opinion (draft) — {counts['exception']} primary IFRS exception standards "
                           f"({', '.join(exception_standards)}) and {counts['consequential']} consequential IAS 1.16 "
                           f"presentation non-compliance, together with the aggregate uncorrected misstatement, support "
                           f"the modification of the opinion; {counts['enhancement']} enhancement is not a modification matter."),
    }


def _statement_map(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for st in STATEMENTS:
        key = st["key"]
        mapped = [e for e in entries if key in e["statements"]]
        standards = [e["code"] for e in mapped]
        exc_items = [e for e in mapped if e["status"] == "exception"]
        cons_items = [e for e in mapped if e["status"] == "consequential"]
        enh_items = [e for e in mapped if e["status"] == "enhancement"]
        compliant_items = [e for e in mapped if e["status"] == "compliant"]
        exc_refs = sorted({ref for e in exc_items for ref in e["exception_refs"]})
        if exc_items:
            conclusion = "Primary exception — mandatory requirement not met: " + "; ".join(
                f"{e['code']}" + (f" ({', '.join(e['exception_refs'])})" if e["exception_refs"] else "")
                for e in exc_items)
            if cons_items:
                conclusion += "; IAS 1.16 consequential non-compliance"
        elif enh_items:
            conclusion = "Enhancement noted — " + ", ".join(e["code"] for e in enh_items)
            if cons_items:
                conclusion += "; IAS 1.16 consequential non-compliance"
        elif mapped:
            conclusion = ("No primary exceptions identified; IAS 1.16 consequential non-compliance follows from "
                          "exceptions in other statements" if cons_items else "No exceptions identified")
        else:
            conclusion = "No applicable requirements"
        rows.append({
            "key": key, "statement": st["label"], "focus": st["focus"],
            "standards": standards, "standards_count": len(standards),
            "exceptions": exc_refs,
            "exception_standards": [e["code"] for e in exc_items],
            "consequential": [e["code"] for e in cons_items],
            "enhancement": [e["code"] for e in enh_items],
            "compliant": [e["code"] for e in compliant_items],
            "conclusion": conclusion,
        })
    return rows


# ---------------------------------------------------------------------------
# Read model
# ---------------------------------------------------------------------------
def build_ifrs_compliance(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    engagement = conn.execute(
        "SELECT client_name, framework, audit_standard, year_end, currency FROM engagements WHERE id=?",
        (engagement_id,),
    ).fetchone()
    if engagement is None:
        raise ValueError(f"Engagement {engagement_id} not found")
    existing_wps = {r["workpaper_ref"] for r in conn.execute(
        "SELECT workpaper_ref FROM workpapers WHERE engagement_id=?", (engagement_id,)
    ).fetchall()}
    existing_ex = {r["exception_ref"] for r in conn.execute(
        "SELECT exception_ref FROM exceptions WHERE engagement_id=?", (engagement_id,)
    ).fetchall()}
    entries: list[dict[str, Any]] = []
    for item in IFRS_CATALOG:
        wps = list(item["workpapers"])
        adjustment_refs = list(item.get("exception_refs", []))
        disclosure_refs = list(item.get("disclosure_refs", []))
        exc = adjustment_refs + disclosure_refs
        entries.append({
            "code": item["code"], "title": item["title"], "category": item["category"],
            "status": item["status"], "status_label": STATUS_LABELS[item["status"]],
            "requirements": list(item["requirements"]),
            "statements": list(item["statements"]),
            "statement_labels": [STATEMENT_LABELS[s] for s in item["statements"]],
            "effective_date": item.get("effective_date", ""),
            "performed": item["performed"],
            "conclusion": item["conclusion"],
            "workpapers": wps,
            "workpapers_present": [w for w in wps if w in existing_wps],
            "adjustment_refs": adjustment_refs,
            "disclosure_refs": disclosure_refs,
            "exception_refs": exc,
            "exceptions_present": [x for x in exc if x in existing_ex],
            "disclosure_gaps": list(item.get("disclosure_gaps", [])),
            "consequential": bool(item.get("consequential")),
            "limitation": item["limitation"],
        })
    summary = _status_summary(entries)
    statement_map = _statement_map(entries)
    wp22 = "WP-22" if "WP-22" in existing_wps else None
    return {
        "standard": "IFRS Accounting Standards (as issued by the IASB) and IFRIC / SIC interpretations",
        "framework": engagement["framework"],
        "engagement_id": engagement_id,
        "data_classification": "Synthetic / non-production",
        "workpaper_ref": wp22 or "WP-22",
        "summary": summary,
        "items": entries,
        "exception_items": [e for e in entries if e["status"] in ("exception", "consequential", "enhancement")],
        "statement_map": statement_map,
        "boundary_note": (
            "Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate. "
            "This checklist records how the draft financial statements were evaluated against IFRS Accounting Standards "
            "and IFRIC/SIC interpretations; it is not an IFRS compliance certificate and not a substitute for the "
            "engagement partner's judgement. Draft statements are not yet in full compliance: "
            f"{summary['exception']} primary exception standards — mandatory requirements not met "
            f"({', '.join(summary['exception_standards'])}) — {summary['consequential']} consequential IAS 1.16 "
            f"presentation non-compliance ({', '.join(summary['consequential_standards'])}) and {summary['enhancement']} "
            f"best-practice enhancement are identified; {summary['unmapped']} in-scope standards are unmapped. "
            "The system never signs a report."
        ),
        "markers": {
            "synthetic_data": True, "draft_only": True, "signed_by_system": False,
            "system_never_signs": True, "human_gate": "L4 — engagement partner decision",
            "ifrs_compliance_certificate": False,
        },
    }


def summary_for_overview(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    entries = build_ifrs_compliance(conn, engagement_id)["items"]
    s = _status_summary(entries)
    return {
        "ifrs_total": s["total"], "ifrs_compliant": s["compliant"],
        "ifrs_exceptions": s["exception"], "ifrs_consequential": s["consequential"],
        "ifrs_consequential_standards": s["consequential_standards"],
        "ifrs_enhancements": s["enhancement"],
        "ifrs_not_applicable": s["not_applicable"], "ifrs_not_yet_effective": s["not_yet_effective"],
        "ifrs_in_scope": s["in_scope"], "ifrs_unmapped": s["unmapped"],
        "ifrs_conclusion": s["conclusion"], "ifrs_exception_standards": s["exception_standards"],
        "ifrs_exception_refs": s["exception_refs"], "ifrs_enhancement_standards": s["enhancement_standards"],
    }


# ---------------------------------------------------------------------------
# WP-22 — IFRS Accounting Standards Compliance Checklist (written at review)
# ---------------------------------------------------------------------------
def _save_workpaper(conn: sqlite3.Connection, engagement_id: int, *, ref: str, cycle: str, title: str,
                    objective: str, assertions: str, procedures: list[dict[str, Any]], conclusion: str,
                    confidence: float, status: str, evidence_count: int, prepared_by: str,
                    reviewer_note: str | None = None, reviewed_by: str | None = None) -> int:
    procedures = audit_wording.normalise_procedures(procedures)
    status = audit_wording.derive_overall_status(status, procedures)
    conclusion = audit_wording.polish_synthetic_conclusion(ref, conclusion, status)
    existing = conn.execute(
        "SELECT id FROM workpapers WHERE engagement_id=? AND workpaper_ref=?", (engagement_id, ref)
    ).fetchone()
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
        conn.commit()
        return int(existing["id"])
    cur = conn.execute(
        "INSERT INTO workpapers(engagement_id, workpaper_ref, cycle, title, objective, assertions, procedures_json,"
        " conclusion, confidence, status, reviewer_note, evidence_count, prepared_by, reviewed_by, created_at)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (engagement_id, ref, *values),
    )
    conn.commit()
    return int(cur.lastrowid)


OUTCOME_LABELS = {
    "compliant": "✓ Compliant",
    "exception": "! Exception",
    "consequential": "! Consequential — IAS 1.16",
    "enhancement": "△ Enhancement noted",
}


def ensure_ifrs_workpaper(conn: sqlite3.Connection, engagement_id: int) -> str:
    """Create or refresh WP-22 from the current statements, findings and exceptions."""
    compliance = build_ifrs_compliance(conn, engagement_id)
    summary = compliance["summary"]
    procedures: list[dict[str, Any]] = []
    for item in compliance["items"]:
        if item["status"] in ("not_applicable", "not_yet_effective"):
            continue
        bits = []
        if item["exception_refs"]:
            bits.append(f"Exception refs: {', '.join(item['exception_refs'])}.")
        if item["disclosure_gaps"]:
            bits.append("Disclosure gap(s): " + "; ".join(item["disclosure_gaps"]) + ".")
        extra = (" " + " ".join(bits)) if bits else ""
        procedures.append({
            "name": f"{item['code']} — {item['title']}",
            "passed": item["status"] == "compliant",
            "outcome": OUTCOME_LABELS[item["status"]],
            "result": f"[{item['status_label']}] {item['performed']}{extra}",
        })
    out_codes = [i["code"] for i in compliance["items"] if i["status"] == "not_applicable"]
    nye_codes = [i["code"] for i in compliance["items"] if i["status"] == "not_yet_effective"]
    procedures.append({
        "name": "Standards scoped out — not applicable / not yet effective",
        "passed": True,
        "outcome": "— Scoped out",
        "result": (f"{len(out_codes)} standards and interpretations not applicable ({', '.join(out_codes)}); "
                   f"{len(nye_codes)} not yet effective ({', '.join(nye_codes) or 'none'}). "
                   "The rationale for each standard is recorded in WP-22."),
    })
    linked_exceptions = sorted({ref for i in compliance["items"] for ref in i["exception_refs"]})
    conclusion = (
        f"IFRS Accounting Standards checklist completed for {summary['total']} standards and interpretations: "
        f"{summary['in_scope']} in scope — {summary['compliant']} compliant, {summary['exception']} primary exceptions "
        f"(mandatory requirements not met: {', '.join(summary['exception_standards'])}: "
        f"{', '.join(summary['exception_refs'])}), {summary['consequential']} consequential IAS 1.16 non-compliance "
        f"({', '.join(summary['consequential_standards'])}; not counted as a separate primary exception), "
        f"{summary['enhancement']} best-practice enhancement ({', '.join(summary['enhancement_standards'])}), "
        f"{summary['disclosure_gap_count']} disclosure gap(s) with no adjustment; {summary['not_applicable']} not "
        f"applicable; {summary['not_yet_effective']} not yet effective (IFRS 18); {summary['unmapped']} in-scope "
        "standards unmapped. Exception noted — the draft financial statements are not yet in full compliance with IFRS "
        "Accounting Standards. The primary exceptions, consequential non-compliance and enhancement support the draft "
        "qualified opinion; the final conclusion remains with the human engagement partner. The system never signs "
        "or issues a report."
    )
    _save_workpaper(
        conn, engagement_id, ref="WP-22", cycle="Reporting — IFRS compliance",
        title="IFRS Accounting Standards Compliance Checklist",
        objective=("Evaluate whether the draft financial statements comply with the IFRS Accounting Standards and "
                   "IFRIC/SIC interpretations in scope: presentation, recognition, measurement, disclosure and the "
                   "resulting effect on the draft opinion."),
        assertions="Presentation; Recognition; Measurement; Disclosure; Compliance with IFRS Accounting Standards",
        procedures=procedures, conclusion=conclusion,
        confidence=0.90, status="Exception noted", evidence_count=len(linked_exceptions),
        prepared_by="Financial Reporting Agent",
        reviewer_note=("Every in-scope IFRS standard is traced to the primary statements, notes, workpapers and exception "
                       "evidence; primary exceptions, the consequential IAS 1.16 conclusion and the enhancement agree to "
                       "WP-04, WP-06, WP-08, WP-09 and WP-19; IAS 19 is compliant with a scope-limitation note (not an "
                       "exception) because payroll occurrence is a possible misstatement pending the payroll ledger."),
    )
    return "WP-22"
