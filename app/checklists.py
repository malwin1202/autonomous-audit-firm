# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Planning, completion, quality-management and disclosure checklists.

This module is a neutral methodology library written for this synthetic
demonstration. It is informed by common audit practice (ISQM 1/2, ISA 200-720,
IFRS Accounting Standards) and generic planning and completion workpaper
structures.

Every checklist item is linked to the engagement's workpapers, ISA references
and (where relevant) IFRS requirements.  Status is computed deterministically
from the synthetic engagement data and is stated honestly:
addressed / partial / exception / not_performed / not_applicable /
open_for_partner.  These checklists are not a quality-management certificate
and do not replace firm-level policies or human review.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from . import db, ifrs, programme, reviewer, sampling_tools, scorecard

STATUS_ORDER = ["addressed", "partial", "exception", "not_performed", "not_applicable", "open_for_partner"]
STATUS_LABELS = {
    "addressed": "Addressed (synthetic)",
    "partial": "Partial — limitation noted",
    "exception": "Exception noted",
    "not_performed": "Not performed — gap",
    "not_applicable": "Not applicable",
    "open_for_partner": "Open for partner",
}


def _i(item_id: str, title: str, guidance: str, isa: list[str], ifrs_refs: list[str], workpapers: list[str],
       status: str, basis: str, rule: str | None = None) -> dict[str, Any]:
    return {
        "id": item_id, "title": title, "guidance": guidance, "isa": isa, "ifrs": ifrs_refs,
        "workpapers": workpapers, "status": status, "basis": basis, "rule": rule,
    }


# ---------------------------------------------------------------------------
# Planning packs and completion packs — kept as two separate groups
# ---------------------------------------------------------------------------
PACKS: list[dict[str, Any]] = [
    {
        "section": "planning",
        "key": "acceptance", "title": "Acceptance, Independence & Engagement Terms",
        "phase": "Acceptance & Continuance", "isa_refs": ["ISQM 1", "ISA 220", "ISA 210"],
        "workpapers": ["WP-15"],
        "description": "Client acceptance and continuance, integrity and independence considerations, "
                       "engagement terms, team roles and the handover to the engagement quality review.",
        "items": [
            _i("A-01", "Preconditions for an audit assessed and scope agreed",
               "Confirm the financial reporting framework, management responsibilities, scope and the audit standard "
               "before accepting the engagement.",
               ["ISQM 1", "ISA 210"], [], ["WP-15"], "addressed",
               "Engagement scope recorded in WP-15: IFRS Accounting Standards, ISAs, year end 31 December 2025, "
               "synthetic data boundary and L4 human partner gate. No enforceable engagement letter exists with a "
               "real client because the client is synthetic."),
            _i("A-02", "Client integrity, ownership and background screening",
               "Perform acceptance procedures on the client, its owners and management (identity, adverse media, "
               "sanctions and regulatory standing).",
               ["ISQM 1"], [], ["WP-15"], "not_performed",
               "No external registry, sanctions or adverse-media screening capability exists in this local synthetic "
               "demonstration; screening remains a manual firm procedure. Gap acknowledged."),
            _i("A-03", "Independence and conflicts of interest",
               "Identify threats to independence, conflicts of interest and prohibited services; obtain "
               "declarations from the engagement team and the firm.",
               ["ISQM 1", "ISA 220"], [], ["WP-15", "NPIL - Independence, conflicts and non-audit services 2025"], "addressed",
               "Synthetic independence declarations and conflict-check record for the engagement partner, manager and "
               "team roles are documented in supporting workpaper NPIL - Independence, conflicts and non-audit services 2025; no financial interests, conflicts or non-audit "
               "services identified. External registry screening remains a manual firm procedure (A-02)."),
            _i("A-04", "Engagement terms and fee arrangements",
               "Document the terms of engagement, responsibilities, deliverables, fees and billing arrangements; "
               "obtain a signed engagement letter where required.",
               ["ISA 210", "ISQM 1"], [], ["WP-15"], "partial",
               "Engagement terms and responsibilities are documented in WP-15; a signed engagement letter and fee or "
               "billing arrangements are not simulated."),
            _i("A-05", "Non-audit services and self-review threats",
               "Consider whether non-audit services create self-review, advocacy or management threats and whether "
               "safeguards are required.",
               ["ISQM 1", "IESBA Code"], [], ["WP-15"], "not_applicable",
               "No non-audit services were provided in this synthetic engagement; no self-review threat identified."),
            _i("A-06", "Continuance and change in circumstances",
               "Reassess acceptance when facts change (ownership, scope, reporting framework, litigation or going "
               "concern) and document the conclusion.",
               ["ISQM 1"], [], ["WP-15"], "addressed",
               "No change in ownership, scope or framework was identified after acceptance; continuance indicators are "
               "recorded in WP-15."),
            _i("A-07", "Engagement quality review appointment",
               "Appoint an engagement quality reviewer where required and confirm eligibility, independence and "
               "authority to challenge the engagement team.",
               ["ISQM 2", "ISA 220"], [], ["WP-10", "WP-20"], "open_for_partner",
               "The Independent Review Agent performs deterministic re-performance (8 checks: 7 pass, 1 intentional "
               "open payroll-linkage check). A second human engagement quality reviewer has not been appointed."),
            _i("A-08", "Team roles, competence and supervision",
               "Assign partners, managers and staff with competence, time and authority for the engagement; define "
               "supervision and review responsibilities.",
               ["ISQM 1", "ISA 220"], [], ["WP-15", "WP-20"], "partial",
               "Six agent roles and preparer/reviewer responsibilities are recorded for all {wp_count} workpapers; "
               "human competence, training and ethics declarations are not simulated."),
        ],
    },
    {
        "section": "planning",
        "key": "risk", "title": "Entity Understanding, Fraud & Risk Assessment",
        "phase": "Risk Assessment", "isa_refs": ["ISA 315", "ISA 240", "ISA 540", "ISA 250"],
        "workpapers": ["WP-16", "WP-17", "WP-23", "WP-24", "WP-26"],
        "description": "Understanding the entity, its environment, internal control, IT, fraud risks, accounting "
                       "estimates, revenue recognition, laws and regulations and data reliability.",
        "items": [
            _i("R-01", "Industry, regulatory and external environment",
               "Understand the industry, regulatory framework, external factors and economic conditions, including climate-related laws, transition risks and physical risks where relevant.",
               ["ISA 315"], [], ["WP-23"], "addressed",
               "Manufacturing entity; customer concentration, input-price volatility and skilled-labour availability "
               "considered. Jurisdiction profile is neutral International — IFRS Accounting Standards (IASB), ISAs and "
               "the IESBA Code. Climate-related considerations assessed: no carbon-pricing or climate-specific regime in the "
               "jurisdiction profile and no material transition or physical climate risk identified for this synthetic entity; "
               "rationale documented in NPIL - Materiality and risk assessment 2025. Policy: add climate matters to the risk "
               "register if relevant; otherwise record why not."),
            _i("R-02", "Nature, ownership, governance and financing",
               "Understand operations, ownership, governance, structure and financing arrangements.",
               ["ISA 315"], [], ["WP-23"], "addressed",
               "Single legal entity; 12 employees; 40% shareholder Aurora Holdings Ltd; Board and Audit Committee; "
               "bank borrowings USD 1,500,000 and lease liabilities USD 600,000."),
            _i("R-03", "Accounting policies and financial reporting framework",
               "Understand the accounting policies selected, significant judgements and the requirements of the "
               "financial reporting framework.",
               ["ISA 315", "IAS 1", "IAS 8"], [], ["WP-23", "WP-22"], "exception",
               "Material policies are presented in Note 2; the IFRS checklist reports {ifrs_primary} primary exceptions, "
               "{ifrs_consequential} consequential IAS 1.16 non-compliance and {ifrs_enhancements} best-practice enhancement."),
            _i("R-04", "Business risks, objectives and KPIs",
               "Understand management's objectives, strategies, business risks and key performance measures, including climate-related risks where relevant.",
               ["ISA 315"], [], ["WP-23", "WP-17"], "addressed",
               "Customer concentration, raw-material pricing, skilled labour, product quality and supplier delivery "
               "risks mapped to the risk register ({risks} risks; 7 significant, 5 fraud-related). Climate-related matters were "
               "assessed and not separately scored (no material climate risk identified); rationale in NPIL - Materiality and risk "
               "assessment 2025."),
            _i("R-05", "Internal control — five components",
               "Evaluate the control environment, risk assessment, information system, control activities and "
               "monitoring.",
               ["ISA 315", "ISA 330"], [], ["WP-23", "WP-12"], "addressed",
               "20 controls documented across 8 cycles; 15 effective and 5 ineffective, each linked to further "
               "substantive procedures."),
            _i("R-06", "IT environment and general IT controls",
               "Understand the IT environment, applications, access controls, change management and IT operations.",
               ["ISA 315"], [], ["WP-23", "WP-12", "NPIL - ITGC 2025"], "addressed",
               "IT general controls review documented in NPIL - ITGC 2025: 8 ITGCs across access, change and operations tested — "
               "7 effective, 1 ineffective (leaver access removal, ITGC-02) with compensating journal review; no "
               "financial statement impact identified."),
            _i("R-07", "Fraud risk discussion and inquiry",
               "Discuss the susceptibility of the financial statements to fraud and inquire of management, TCWG "
               "and employees.",
               ["ISA 240"], [], ["WP-17", "WP-23"], "partial",
               "Fraud risks are documented from synthetic board minutes and the representation letter; no live "
               "interviews with management, TCWG or employees were performed."),
            _i("R-08", "Revenue recognition — presumed fraud risk",
               "Presume a fraud risk in revenue recognition and design procedures responsive to cut-off and "
               "recognition risk.",
               ["ISA 240", "IFRS 15"], ["IFRS 15"], ["WP-04", "WP-17"], "exception",
               "36 sales invoices tested (35 routine plus one cut-off journal); revenue cut-off exception EX-01 "
               "USD 180,000 identified and carried to the Basis for Qualified Opinion."),
            _i("R-09", "Management override of controls",
               "Address the risk of management override through journal entry testing, accounting estimate review "
               "and significant unusual transactions.",
               ["ISA 240"], [], ["WP-13", "WP-17"], "addressed",
               "96 manual journals analysed through 10 rules: 31 flagged, 9 high-risk, 44 rule hits; management "
               "override addressed."),
            _i("R-10", "Accounting estimates checklist",
               "Identify accounting estimates, assess estimation uncertainty, evaluate management's method and "
               "consider the adequacy of disclosures.",
               ["ISA 540", "IAS 36", "IFRS 9", "IFRS 16"], [], ["WP-06", "WP-25", "WP-31", "NPIL - Accounting estimates 2025"], "addressed",
               "Six estimates documented in NPIL - Accounting estimates 2025 with method, assumptions, uncertainty and assessment; depreciation "
               "re-performed; intangible headroom sensitivity shows a 10% decline leaves USD 0.02m; ECL model remains "
               "missing for trade receivables USD 4,200,000 (IFRS 9 exception) and lease IBR is undisclosed."),
            _i("R-11", "Laws and regulations and non-compliance",
               "Identify laws and regulations with a direct effect on the financial statements and other laws; "
               "inquire and inspect correspondence; evaluate non-compliance.",
               ["ISA 250"], [], ["WP-24", "WP-18"], "partial",
               "Neutral jurisdiction profile applied; no legal specialist or independent legal confirmation obtained; "
               "compliance relies on inquiry, correspondence summary and representations."),
            _i("R-12", "Service organisations",
               "Determine whether the entity uses a service organisation and whether its controls are relevant to "
               "the audit.",
               ["ISA 402"], [], ["WP-15"], "not_applicable",
               "No service organisation identified; revenue, procurement, payroll and reporting are performed "
               "in-house in the synthetic fact pattern."),
            _i("R-13", "Group audit scoping",
               "Determine whether group audit requirements apply and plan involvement in component audits.",
               ["ISA 600"], [], ["WP-15"], "not_applicable",
               "Single legal entity with no components or component auditors."),
            _i("R-14", "Opening balances and comparative information",
               "Evaluate whether opening balances contain misstatements, agree comparatives and assess consistency "
               "of accounting policies.",
               ["ISA 510", "ISA 710"], [], ["WP-02", "WP-09"], "partial",
               "Prior-year comparatives agree to synthetic prior-year data; 2024 cash flow and equity movements are "
               "derived in Note 19 (no 2023 source records) and prior-year audit workpapers are unavailable."),
            _i("R-15", "Information produced by the entity and data reliability",
               "Evaluate the accuracy, completeness and reliability of reports and data used in audit procedures.",
               ["ISA 500"], [], ["WP-26"], "addressed",
               "27 source documents registered with SHA-256 hashes; TB-to-GL tie-out and dataset validation performed."),
        ],
    },
    {
        "section": "planning",
        "key": "strategy", "title": "Materiality, Strategy & Sampling",
        "phase": "Strategy & Planning", "isa_refs": ["ISA 300", "ISA 320", "ISA 330", "ISA 530"],
        "workpapers": ["WP-01", "WP-02", "WP-16", "WP-21"],
        "description": "Materiality thresholds, overall audit strategy, risk-responsive audit plan, sampling strategy "
                       "and use of data analytics.",
        "items": [
            _i("S-01", "Overall materiality determined",
               "Determine overall materiality using an appropriate benchmark and percentage.",
               ["ISA 320"], [], ["WP-01"], "addressed",
               "Overall materiality USD 180,000, being 1% of revenue USD 18,000,000."),
            _i("S-02", "Performance materiality and clearly trivial threshold",
               "Set performance materiality and the threshold below which misstatements are clearly trivial.",
               ["ISA 320"], [], ["WP-01"], "addressed",
               "Performance materiality USD 135,000 (75% of overall); clearly trivial threshold USD 9,000 (5%)."),
            _i("S-03", "Materiality revision during the audit",
               "Review materiality as the audit progresses and revise it when circumstances indicate a change.",
               ["ISA 320", "ISA 450"], [], ["WP-01", "WP-19"], "addressed",
               "No revision required: aggregate misstatement USD {aggregate} evaluated against unchanged overall "
               "materiality of USD 180,000."),
            _i("S-04", "Specific materiality for particular items",
               "Consider whether a lower materiality is needed for particular classes of transactions, balances or "
               "disclosures.",
               ["ISA 320"], [], ["WP-01"], "partial",
               "No separate specific materiality threshold is set for sensitive disclosures; qualitative significance "
               "is applied to the related-party omission (EX-07)."),
            _i("S-05", "Overall audit strategy",
               "Establish the scope, timing, direction and reporting objectives of the audit.",
               ["ISA 300"], [], ["WP-16"], "addressed",
               "Strategy, framework, significant risk areas, timeline and supervision documented in WP-16."),
            _i("S-06", "Audit plan responsive to assessed risks",
               "Develop an audit plan linking assessed risks to controls, planned responses, workpapers and evidence.",
               ["ISA 300", "ISA 330"], [], ["WP-16", "WP-17", "WP-21"], "addressed",
               "{risks} risks mapped to controls, {programme_procedures} programme procedures and evidence records."),
            _i("S-07", "Sampling strategy",
               "Design the sample for each population, determine the sample size and evaluate results.",
               ["ISA 530"], [], ["WP-21"], "addressed",
               "6 population groups: 20 controls, 5 AR confirmations, 1 bank confirmation, 96 manual journals (100%), "
               "30 PBC reconciliations and 6 PPE assets."),
            _i("S-08", "Statistical sampling / MUS",
               "Use monetary-unit sampling or random selection where statistical sampling is appropriate.",
               ["ISA 530"], [], ["WP-21"], "addressed",
               "Deterministic sampling tools implemented in app/sampling_tools.py: two-stratum systematic MUS and "
               "seeded random selection. MUS on {sampling_count} manual journals (USD {sampling_book}) with sample "
               "size {sampling_n} and system-generated random start {sampling_seed} (persisted for this engagement); "
               "interval USD {sampling_interval}; {sampling_certainty} certainty item(s) and {sampling_sampled} "
               "sampled item(s) = {sampling_selected} selected ({sampling_coverage}% value coverage); random "
               "selection of {sampling_random_count} items uses the same stored seed. Selection tool only, "
               "synthetic data — not an audit opinion."),
            _i("S-09", "Time budget and resourcing",
               "Estimate staff hours, budgets and supervision for the engagement and monitor against plan.",
               ["ISA 300", "ISA 220"], [], ["WP-16"], "not_applicable",
               "Not applicable in this AI-led synthetic demonstration: execution is deterministic and sequenced by "
               "the 11 stages; traditional staff-hours/billable time budgets are not simulated. Human partner and EQCR "
               "availability remain outside the system (L4 gate); phase sequencing is documented in WP-16."),
            _i("S-10", "Use of data analytics and technology",
               "Consider the use of data analytics to improve risk identification, testing and evidence quality.",
               ["ISA 315", "ISA 500"], [], ["WP-13", "WP-21"], "addressed",
               "Deterministic full-population analytics applied to manual journals, invoice testing and PBC "
               "reconciliations."),
        ],
    },
    {
        "section": "planning",
        "key": "controls", "title": "Walkthroughs, Tests of Controls & Evidence",
        "phase": "Fieldwork & Evidence", "isa_refs": ["ISA 315", "ISA 330", "ISA 500", "ISA 240"],
        "workpapers": ["WP-11", "WP-12", "WP-13", "WP-21", "WP-26"],
        "description": "Process walkthroughs, tests of controls, journal entry testing, PBC reconciliation, data "
                       "reliability and unpredictable procedures.",
        "items": [
            _i("C-01", "Process walkthroughs and system notes",
               "Walk through each significant transaction cycle to confirm understanding of the process and controls.",
               ["ISA 315"], [], ["WP-23", "WP-12"], "partial",
               "Desk-based walkthroughs are built from synthetic process data; no live interviews or process "
               "observation are simulated."),
            _i("C-02", "Tests of controls",
               "Test the operating effectiveness of controls on which reliance is placed and perform further "
               "procedures where controls are ineffective.",
               ["ISA 330"], [], ["WP-12"], "addressed",
               "20 controls tested: 15 effective and 5 ineffective; every ineffective control is linked to further "
               "substantive procedures."),
            _i("C-03", "Manual journal entry testing",
               "Test journal entries for indications of management override, unusual timing, amounts, accounts or "
               "users.",
               ["ISA 240"], [], ["WP-13"], "addressed",
               "96 manual journals analysed through 10 rules: 31 flagged, 9 high-risk, 44 rule hits; 100% population "
               "covered."),
            _i("C-04", "PBC reconciliation and evidence completeness",
               "Obtain and reconcile client-prepared schedules to the trial balance and general ledger and resolve "
               "differences.",
               ["ISA 500", "ISA 505"], [], ["WP-11"], "addressed",
               "30 PBC requests: 20 agreed; 10 differences (9 linked to exceptions and 1 scope limitation PBC-20 "
               "carried to RV-05)."),
            _i("C-05", "Information produced by the entity — data reliability",
               "Test the completeness, accuracy and integrity of data and reports used as audit evidence.",
               ["ISA 500"], [], ["WP-26"], "addressed",
               "27 source documents registered and SHA-256 hashed; TB/GL tie-out and dataset validation completed."),
            _i("C-06", "IT general controls review",
               "Test access management, program changes, IT operations and the reliability of automated controls.",
               ["ISA 315"], [], ["WP-23", "WP-12", "NPIL - ITGC 2025"], "addressed",
               "NPIL - ITGC 2025 records 8 ITGC tests: 7 effective / 1 ineffective (ITGC-02 leaver access removal, 14 days); "
               "compensating review of 4 journals by the leaver account and full JE analytics found no misstatement."),
            _i("C-07", "Unpredictable audit procedures",
               "Incorporate an element of unpredictability in the nature, timing and extent of audit procedures.",
               ["ISA 240", "ISA 330"], [], ["WP-21", "WP-13"], "partial",
               "Unpredictability is limited to deterministic selection of low-risk journals and full-population "
               "analytics; no random selection of unpredictable procedures is built in."),
        ],
    },
    {
        "section": "completion",
        "key": "completion", "title": "Completion, Review & Reporting",
        "phase": "Completion & Reporting", "isa_refs": ["ISA 450", "ISA 560", "ISA 570", "ISA 580", "ISA 700", "ISA 701", "ISA 705"],
        "workpapers": ["WP-18", "WP-19", "WP-20", "WP-25", "WP-27", "WP-10", "WP-22"],
        "description": "Evaluation of misstatements, subsequent events, going concern, written representations, "
                       "internal audit and expert work, key audit matters, reporting wording and file assembly.",
        "items": [
            _i("K-01", "Accumulation of misstatements",
               "Accumulate all misstatements identified during the audit other than those that are clearly trivial.",
               ["ISA 450"], [], ["WP-19"], "exception",
               "{exceptions} exceptions recorded; quantified uncorrected profit overstatement USD {aggregate} "
               "(180,000 revenue cut-off + 123,000 net unsupported PPE addition + 3,600 depreciation miscalculation); "
               "net assets USD 101,600; liabilities USD 205,000; balance sheet identity holds."),
            _i("K-02", "Clearly trivial threshold applied",
               "Exclude clearly trivial misstatements from accumulation and document the basis.",
               ["ISA 450"], [], ["WP-19"], "addressed",
               "Threshold USD 9,000. EX-05 USD 3,600 is classified Below performance materiality — accumulated rather "
               "than clearly trivial because it is a known misstatement in the same depreciation population as EX-04."),
            _i("K-03", "Evaluation of uncorrected misstatements",
               "Evaluate whether uncorrected misstatements individually or in aggregate are material and determine "
               "the effect on the opinion.",
               ["ISA 450", "ISA 705"], [], ["WP-19", "WP-10"], "exception",
               "Aggregate USD {aggregate} exceeds overall materiality USD 180,000, supporting a qualified draft "
               "opinion. The Basis quantifies the 180,000 + 123,000 + 3,600 matters and describes the related-party "
               "disclosure qualitatively."),
            _i("K-04", "Scope limitation assessment",
               "Evaluate whether a limitation on the scope of the audit is material or pervasive and determine the "
               "effect on the opinion.",
               ["ISA 705"], [], ["WP-19", "WP-07"], "partial",
               "Payroll ledger journal not provided (PBC-20 / RV-05): possible misstatement USD 12,000 gross / "
               "9,600 net, assessed as not material and not pervasive. No modification for scope; not included in the "
               "Basis; reported to TCWG and recorded in the scope-limitation schedule."),
            _i("K-05", "Related-party completeness and disclosure",
               "Evaluate the completeness of related-party identification and disclosure, including KMP compensation.",
               ["ISA 550", "IAS 24"], ["IAS 24"], ["WP-08"], "exception",
               "Aurora Holdings management fee USD 60,000 omitted from draft Note 14 (EX-07); disclosure-only, no "
               "profit effect; described qualitatively in the Basis and included in the IFRS exception."),
            _i("K-06", "Subsequent events",
               "Perform procedures to identify events after the reporting period and evaluate whether they require "
               "adjustment or disclosure.",
               ["ISA 560", "IAS 10"], ["IAS 10"], ["WP-18"], "addressed",
               "Board minutes dated 18 February 2026 and subsequent management accounts to February 2026 reviewed; "
               "no adjusting or non-adjusting events identified beyond the revenue cut-off exception."),
            _i("K-07", "Going concern",
               "Evaluate management's assessment of the entity's ability to continue as a going concern, including "
               "forecasts and sensitivity analysis.",
               ["ISA 570"], [], ["WP-17", "WP-18", "WP-09", "NPIL - Going Concern 2025"], "addressed",
               "NPIL - Going Concern 2025 12-month forecast from 1 Jan 2026: base closing cash USD 2,255,000; downside (revenue -15%) "
               "closing cash USD 1,925,000 — both positive; no covenant breach; no material uncertainty identified. "
               "Draft profit USD 1,258,275, net assets USD 7,158,275 (draft) / USD 6,851,675 on audited basis; forecast is synthetic."),
            _i("K-08", "Written representations",
               "Obtain written representations from management and TCWG covering responsibilities, information, "
               "related parties, subsequent events and liabilities.",
               ["ISA 580"], [], ["WP-18"], "partial",
               "Synthetic representation letter on file covering IFRS, related-party completeness, subsequent events "
               "and liabilities; no real management signature or legal confirmation."),
            _i("K-09", "Litigation, claims and legal confirmation",
               "Inquire of management and legal advisers about litigation and claims and obtain legal confirmation "
               "where appropriate.",
               ["ISA 501", "ISA 250"], [], ["WP-18", "WP-24"], "partial",
               "Inquiry and regulatory correspondence summary only; no solicitors' representation letter or "
               "independent legal confirmation."),
            _i("K-10", "Internal audit and auditor's expert work",
               "Evaluate whether to use the work of internal auditors or an auditor's expert and assess competence, "
               "objectivity and adequacy of that work.",
               ["ISA 610", "ISA 620"], [], ["WP-25"], "partial",
               "Internal audit report and management's valuation report (recoverable amount USD 13.8m vs carrying "
               "USD 12.4m) reviewed as corroborating evidence only; no auditor's expert appointed and no sensitivity "
               "analysis in the valuation."),
            _i("K-11", "Differences of opinion and consultation",
               "Document consultation on difficult or contentious matters and the resolution of differences of "
               "opinion within the engagement team.",
               ["ISQM 1", "ISA 220"], [], ["WP-20", "NPIL - Consultation and differences of opinion 2025"], "addressed",
               "NPIL - Consultation and differences of opinion 2025 log records two consultations (revenue cut-off/IFRS 15 — CJE-01; going concern "
               "forecast) and confirms no unresolved differences; payroll scope limitation referred to the partner."),
            _i("K-12", "Engagement quality review",
               "Complete an objective evaluation of the engagement team's significant judgements and the draft "
               "report before issuing the report.",
               ["ISQM 2", "ISA 220"], [], ["WP-10", "WP-20"], "open_for_partner",
               "Independent Review Agent re-performed evidence, materiality, aggregation and conclusions (8 checks: "
               "7 pass, 1 intentional open payroll linkage). No second human EQCR and partner decision pending."),
            _i("K-13", "Key audit matters",
               "Determine key audit matters, describe why each was of most significance and how it was addressed.",
               ["ISA 701"], [], ["WP-10", "WP-27"], "addressed",
               "Three KAMs: revenue recognition and cut-off; existence and valuation of PPE additions; completeness of "
               "related-party disclosures. Voluntary KAM presentation for a non-listed synthetic entity."),
            _i("K-14", "Audit report wording and modifications",
               "Form the opinion and include the required report elements, basis, responsibilities, modifications and "
               "report date.",
               ["ISA 700", "ISA 705", "ISA 706", "ISA 710"], [], ["WP-10", "WP-27"], "addressed",
               "Draft report includes opinion, narrative Basis for Qualified Opinion (no internal codes, no workpaper "
               "references, no Other Matters), KAM table, full auditor responsibilities and a report date not earlier "
               "than 18 February 2026. Not signed."),
            _i("K-15", "IFRS disclosure checklist and financial statement review",
               "Evaluate the draft financial statements against the recognition, measurement and disclosure "
               "requirements of the IFRS Accounting Standards and interpretations in scope.",
               ["ISA 700", "ISA 705", "IAS 1", "IAS 8"], [], ["WP-22"], "exception",
               "{ifrs_primary} primary IFRS exceptions, {ifrs_consequential} consequential IAS 1.16 non-compliance and "
               "{ifrs_enhancements} best-practice enhancement across 61 standards and interpretations; {disclosure_gaps} "
               "disclosure or unquantified gaps recorded in the IFRS disclosure checklist."),
            _i("K-16", "Assembly and retention of the final file",
               "Assemble the final engagement file on a timely basis and document retention and access controls.",
               ["ISA 230", "ISQM 1"], [], ["WP-20", "NPIL - File assembly and retention 2025"], "addressed",
               "NPIL - File assembly and retention 2025 log: 43 workpapers and 25 deliverables indexed; hash-chained log "
               "({log_entries} entries, valid); 7-year retention simulated; no re-open events; final lock pending "
               "human partner sign-off; access controls remain local workspace only (Q-07 partial)."),
        ],
    },
    {
        "section": "completion",
        "key": "eqcr", "title": "Engagement Quality Review",
        "phase": "Quality Review & Sign-off", "isa_refs": ["ISQM 2", "ISA 220", "ISA 450"],
        "workpapers": ["WP-10", "WP-20"],
        "description": "Objective evaluation of significant judgements, the draft opinion and reporting before "
                       "issuance; clearly separated from the deterministic independent reviewer role.",
        "items": [
            _i("E-01", "EQCR appointment and eligibility",
               "Appoint an engagement quality reviewer with the competence, authority and time to perform an "
               "objective evaluation.",
               ["ISQM 2", "ISA 220"], [], ["WP-20"], "open_for_partner",
               "No human engagement quality reviewer is appointed; the role remains open at the partner gate."),
            _i("E-02", "EQCR independence and objectivity",
               "Confirm the reviewer's independence, objectivity and freedom from conflicts of interest.",
               ["ISQM 2", "IESBA Code"], [], ["WP-20"], "not_performed",
               "No human EQCR independence declaration is captured. Gap acknowledged."),
            _i("E-03", "Review of significant judgements",
               "Evaluate significant judgements, materiality, risk assessments and conclusions reached by the "
               "engagement team.",
               ["ISQM 2", "ISA 220"], [], ["WP-10", "WP-19"], "partial",
               "Independent Review Agent re-performed materiality, misstatement aggregation and evidence hashes; a "
               "deterministic agent is not a substitute for a second human reviewer."),
            _i("E-04", "Review of draft opinion and report",
               "Evaluate the draft report, proposed modifications and key audit matters before issuance.",
               ["ISQM 2", "ISA 701", "ISA 705"], [], ["WP-10", "WP-27"], "partial",
               "Draft report wording checked against ISA 700/705 requirements; human EQCR review of the draft opinion "
               "and KAMs remains pending."),
            _i("E-05", "Evaluation of uncorrected misstatements and completeness of evidence",
               "Confirm that uncorrected misstatements, scope limitations and evidence sufficiency have been "
               "evaluated and documented.",
               ["ISQM 2", "ISA 450", "ISA 500"], [], ["WP-19", "WP-10"], "addressed",
               "Aggregate USD {aggregate} independently re-performed; 7/7 exception evidence hashes and 135/135 total "
               "evidence records (including 47 supporting-workpaper records) verified by the Independent Review Agent."),
            _i("E-06", "Completion and documentation of the EQCR",
               "Document the EQCR conclusion and confirm completion before the report is issued.",
               ["ISQM 2"], [], ["WP-20"], "open_for_partner",
               "EQCR sign-off is intentionally blank; only a human engagement quality reviewer can complete it."),
        ],
    },
    {
        "section": "completion",
        "key": "quality", "title": "Quality Management Framework (ISQM 1)",
        "phase": "Firm-level Quality Management", "isa_refs": ["ISQM 1", "ISQM 2", "ISA 220", "ISA 230"],
        "workpapers": ["WP-15", "WP-20"],
        "description": "Engagement-level evidence mapped to the eight components of a system of quality management "
                       "(leadership, ethics, acceptance, human resources, engagement performance, monitoring, "
                       "complaints and documentation). Firm-wide processes are not simulated.",
        "items": [
            _i("Q-01", "Leadership responsibilities and tone at the top",
               "Demonstrate commitment to quality through governance, culture, partner appraisal and resource "
               "allocation.",
               ["ISQM 1"], [], ["WP-15", "WP-20"], "partial",
               "Engagement partner gate and six agent roles are defined; no firm-wide governance structure, partner "
               "appraisal or resource-allocation process exists in this single-engagement demonstration."),
            _i("Q-02", "Relevant ethical requirements and independence",
               "Establish policies for ethical requirements, independence, threats and safeguards and partner "
               "rotation.",
               ["ISQM 1", "IESBA Code"], [], ["WP-15"], "not_performed",
               "Independence is assumed by design; no human declarations, rotation tracking, non-audit services "
               "approval or threats-and-safeguards register is simulated."),
            _i("Q-03", "Acceptance and continuance of client relationships",
               "Establish policies for client acceptance and continuance, including integrity, competence and "
               "resources.",
               ["ISQM 1"], [], ["WP-15"], "addressed",
               "Acceptance screening documented in WP-15 for the synthetic client; external screening remains manual "
               "and is not performed by the system."),
            _i("Q-04", "Human resources, competence and training",
               "Establish policies for recruitment, development, performance evaluation and competence.",
               ["ISQM 1"], [], ["WP-20"], "not_performed",
               "No HR records, competence assessments, CPD or training evidence exists in the demonstration. Gap "
               "acknowledged."),
            _i("Q-05", "Engagement performance, supervision and review",
               "Establish policies for consistent engagement performance, supervision, review, consultation and "
               "differences of opinion.",
               ["ISQM 1", "ISA 220"], [], ["WP-10", "WP-20"], "addressed",
               "Preparer and Independent Review Agent assigned to all {wp_count} workpapers; 8 reviewer checks "
               "(7 pass, 1 intentional open payroll linkage) and 10 review notes (6 open / 4 passed) recorded."),
            _i("Q-06", "Consultation on difficult or contentious matters",
               "Establish policies for consultation on technical, ethical and industry matters and documentation of "
               "the conclusions.",
               ["ISQM 1"], [], ["WP-20", "NPIL - Consultation and differences of opinion 2025"], "addressed",
               "NPIL - Consultation and differences of opinion 2025 records two consultations (revenue cut-off/IFRS 15 and going concern forecast) with conclusions; "
               "consultation is engagement-level synthetic evidence, not a firm-wide technical consultation manual."),
            _i("Q-07", "Information retention and access to files",
               "Establish policies for engagement documentation, retention, confidentiality and access.",
               ["ISQM 1", "ISA 230"], [], ["WP-20"], "partial",
               "SHA-256 hash-chained audit log ({log_entries} entries, valid) and local workpaper files; retention is "
               "simulated (7 years) and access controls are not enforced beyond the local workspace."),
            _i("Q-08", "Monitoring and remediation",
               "Monitor the quality management system, inspect engagements and remediate deficiencies on a timely "
               "basis.",
               ["ISQM 1"], [], ["WP-14", "WP-10"], "partial",
               "Engagement-level independent review and coverage scorecard exist; no firm-wide monitoring programme, "
               "file inspection cycle or remediation tracking is simulated."),
            _i("Q-09", "Complaints, allegations and whistleblowing",
               "Establish a channel for complaints and allegations and respond to them.",
               ["ISQM 1"], [], [], "not_performed",
               "No whistleblowing channel or complaints log exists in the demonstration. Gap acknowledged."),
            _i("Q-10", "Documentation of the system of quality management",
               "Document the quality management system, roles, policies and evidence of operation.",
               ["ISQM 1", "ISA 230"], [], ["WP-20"], "addressed",
               "Roles, review trail, sign-off register, 43 workpapers and hash-chained audit log are documented; "
               "partner sign-off remains pending."),
        ],
    },
]


# ---------------------------------------------------------------------------
# IFRS disclosure checklist (note-by-note, tied to the management notes)
# ---------------------------------------------------------------------------
DISCLOSURE_ITEMS: list[dict[str, Any]] = [
    {"id": "D-01", "area": "Basis of preparation", "requirement": "Basis of preparation, going-concern basis and measurement basis disclosed.", "note": "Note 1", "ifrs": "IAS 1", "status": "addressed", "basis": "Note 1 states going-concern and historical-cost basis in US dollars."},
    {"id": "D-02", "area": "Statement of compliance", "requirement": "Explicit statement of compliance with IFRS Accounting Standards and fair presentation.", "note": "Note 1", "ifrs": "IAS 1.16", "status": "exception", "basis": "Note 1 acknowledges that the draft does not yet comply in full; IAS 1.16 is not met as a consequence of the primary exceptions under other standards."},
    {"id": "D-03", "area": "Material accounting policies", "requirement": "Material accounting policy information disclosed for each significant area.", "note": "Note 2", "ifrs": "IAS 1.117", "status": "addressed", "basis": "Note 2 presents policies for revenue, inventories, PPE, intangibles, financial instruments, leases, income tax and employee benefits."},
    {"id": "D-04", "area": "Judgements and estimates", "requirement": "Significant judgements and sources of estimation uncertainty disclosed.", "note": "Note 3", "ifrs": "IAS 1.122-125", "status": "addressed", "basis": "Note 3 describes judgements and estimates for revenue timing, inventory NRV, useful lives, leases and intangibles."},
    {"id": "D-05", "area": "Comparative information", "requirement": "Comparative information presented for all amounts reported in the financial statements.", "note": "Note 19; primary statements", "ifrs": "IAS 1.38, 54, 106", "status": "partial", "basis": "2025 and 2024 columns are presented for all primary statements; 2024 cash flow and equity movements are derived in Note 19 because no 2023 source records exist."},
    {"id": "D-06", "area": "Revenue recognition policy", "requirement": "Revenue recognition policy, timing of satisfaction of performance obligations and payment terms.", "note": "Note 4", "ifrs": "IFRS 15", "status": "addressed", "basis": "Note 4 states delivery-based point-in-time recognition and 30-day payment terms."},
    {"id": "D-07", "area": "Revenue disaggregation", "requirement": "Disaggregation of revenue into categories depicting how revenue is affected by economic factors.", "note": "Note 4", "ifrs": "IFRS 15.114", "status": "exception", "basis": "Disaggregation of revenue is not disclosed (no-adjustment disclosure gap)."},
    {"id": "D-08", "area": "Contract assets and liabilities", "requirement": "Contract assets, contract liabilities and remaining performance obligations disclosed.", "note": "Note 4", "ifrs": "IFRS 15.105-122", "status": "addressed", "basis": "Note 4 states that no contract assets or contract liabilities were recognised."},
    {"id": "D-09", "area": "Property, plant and equipment", "requirement": "Measurement bases, depreciation methods, useful lives, cost, accumulated depreciation, additions and disposals.", "note": "Note 5", "ifrs": "IAS 16.73", "status": "addressed", "basis": "Note 5 presents cost, accumulated depreciation, additions, depreciation method and useful lives of 5 to 10 years."},
    {"id": "D-10", "area": "Intangible assets", "requirement": "Useful lives, amortisation methods and rates, gross carrying amount and accumulated amortisation.", "note": "Note 6", "ifrs": "IAS 38.118", "status": "exception", "basis": "Useful life, amortisation basis and amortisation rate are not disclosed (no-adjustment disclosure gap)."},
    {"id": "D-11", "area": "Inventories", "requirement": "Accounting policy, cost formula and write-downs.", "note": "Note 7", "ifrs": "IAS 2.36", "status": "exception", "basis": "Cost formula is not disclosed (no-adjustment disclosure gap); Note 7 states lower of cost and NRV and no write-downs."},
    {"id": "D-12", "area": "Trade receivables and ECL", "requirement": "ECL methodology, loss allowance and credit risk exposure for trade receivables.", "note": "Note 8", "ifrs": "IFRS 9.5.5, 7.2", "status": "exception", "basis": "No loss allowance is recognised for USD 4,200,000 trade receivables and no ECL methodology is documented (measurement exception)."},
    {"id": "D-13", "area": "Cash and cash equivalents", "requirement": "Components of cash and cash equivalents and reconciliation to the statement of cash flows.", "note": "Note 9", "ifrs": "IAS 7", "status": "addressed", "basis": "Note 9 describes demand deposits; closing cash agrees to the statement of financial position for both years."},
    {"id": "D-14", "area": "Borrowings and lease liabilities", "requirement": "Carrying amounts, contractual maturity, interest-rate exposure and sensitivity for financial liabilities.", "note": "Note 10", "ifrs": "IFRS 7.31-42", "status": "addressed", "basis": "Note 10 presents carrying amounts, contractual maturity (bank borrowings in the 1–5 year band; lease liabilities analysed by contractual maturity in Notes 10 and 16) and a 1% interest-rate sensitivity."},
    {"id": "D-15", "area": "Share capital and retained earnings", "requirement": "Share capital, movement in retained earnings and dividends.", "note": "Note 11; statement of changes in equity", "ifrs": "IAS 1.106, 107", "status": "addressed", "basis": "Note 11 and the statement of changes in equity show share capital, retained earnings movements and no dividends."},
    {"id": "D-16", "area": "Income tax expense", "requirement": "Major components of tax expense and reconciliation to accounting profit.", "note": "Note 12", "ifrs": "IAS 12.81", "status": "addressed", "basis": "Note 12 presents the current tax reconciliation at the 20% statutory rate for 2025 and 2024."},
    {"id": "D-17", "area": "Deferred tax", "requirement": "Deferred tax assets and liabilities and temporary differences.", "note": "Note 12", "ifrs": "IAS 12.81", "status": "partial", "basis": "Deferred tax liability USD 200,000 is disclosed; a detailed temporary-difference breakdown is not presented."},
    {"id": "D-18", "area": "Employee benefits expense", "requirement": "Employee benefit expense recognised in profit or loss.", "note": "Note 13", "ifrs": "IAS 19", "status": "addressed", "basis": "Note 13 presents employee benefits expense of USD 1,008,000 within operating expenses."},
    {"id": "D-19", "area": "Post-employment benefit plans", "requirement": "Defined contribution and defined benefit plan disclosures.", "note": "Note 13", "ifrs": "IAS 19", "status": "not_applicable", "basis": "No post-employment benefit plans exist."},
    {"id": "D-20", "area": "Key management personnel", "requirement": "Key management personnel compensation.", "note": "Note 14", "ifrs": "IAS 24.17", "status": "addressed", "basis": "Note 14 discloses KMP compensation of USD 420,000."},
    {"id": "D-21", "area": "Other related party transactions", "requirement": "Related party transactions, outstanding balances and commitments.", "note": "Note 14", "ifrs": "IAS 24.18", "status": "exception", "basis": "The USD 60,000 management fee to Aurora Holdings Ltd (40% shareholder) is omitted from Note 14 (EX-07, disclosure-only)."},
    {"id": "D-22", "area": "Financial instruments and risk", "requirement": "Classes, carrying amounts, credit risk, liquidity risk and market risk disclosures.", "note": "Notes 10 and 15", "ifrs": "IFRS 7.7, 31-42", "status": "addressed", "basis": "Notes 10 and 15 present classes, credit risk, liquidity/maturity and interest-rate sensitivity; nil loss allowance is disclosed."},
    {"id": "D-23", "area": "Leases", "requirement": "Right-of-use assets, lease liabilities, maturity analysis and incremental borrowing rate.", "note": "Note 16", "ifrs": "IFRS 16.53, 58", "status": "exception", "basis": "Right-of-use asset of USD 600,000 is not recognised or presented in the draft SFP and the IFRS 16.53 right-of-use disclosures are omitted (no-adjustment disclosure gap); the IBR of 5.4%, lease term to 31 December 2037 and undiscounted maturity analysis are disclosed in Notes 10 and 16."},
    {"id": "D-24", "area": "Provisions and contingencies", "requirement": "Provisions, contingent liabilities and contingent assets.", "note": "Note 17", "ifrs": "IAS 37", "status": "addressed", "basis": "Note 17 states that no provisions, contingent liabilities or contingent assets were recognised."},
    {"id": "D-25", "area": "Subsequent events", "requirement": "Non-adjusting events after the reporting period and date of authorisation of the financial statements.", "note": "Note 18", "ifrs": "IAS 10", "status": "addressed", "basis": "Note 18 reports the board minutes dated 18 February 2026 and no adjusting or non-adjusting events."},
    {"id": "D-26", "area": "Dividends", "requirement": "Dividends recognised as distributions to owners and proposed dividends not recognised.", "note": "Note 11", "ifrs": "IAS 1.107", "status": "addressed", "basis": "Note 11 states that no dividends were declared or paid in 2025 or 2024."},
    {"id": "D-27", "area": "Segment reporting", "requirement": "Operating segment disclosures for entities whose equity instruments are publicly traded.", "note": "—", "ifrs": "IFRS 8", "status": "not_applicable", "basis": "Equity instruments are not publicly traded and no segment disclosure is required."},
    {"id": "D-28", "area": "Earnings per share", "requirement": "Basic and diluted earnings per share for entities with publicly traded shares.", "note": "—", "ifrs": "IAS 33", "status": "not_applicable", "basis": "Private company with no publicly traded shares; EPS is not presented."},
    {"id": "D-29", "area": "Business combinations and goodwill", "requirement": "Business combination disclosures and goodwill reconciliation.", "note": "—", "ifrs": "IFRS 3", "status": "not_applicable", "basis": "No business combinations occurred and no goodwill is recognised."},
    {"id": "D-30", "area": "Going-concern material uncertainty", "requirement": "Disclosure of material uncertainties related to going concern.", "note": "Note 18", "ifrs": "IAS 1.25", "status": "addressed", "basis": "No material uncertainty related to going concern was identified; going-concern basis is disclosed in Note 1."},
]


# ---------------------------------------------------------------------------
# Workpaper framework (neutral functional series)
# ---------------------------------------------------------------------------
WORKPAPER_SERIES: list[dict[str, Any]] = [
    {"key": "core_file", "title": "Planning, Evidence & Completion",
     "description": "Acceptance, independence, strategy, risk, controls, evidence, completion, review and reporting.",
     "refs": [f"WP-{n:02d}" for n in (1, 2, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27)]},
    {"key": "funding", "title": "Funding, Equity & Financing",
     "description": "Cash, equity, borrowings, lease liabilities and tax liabilities.",
     "refs": [f"WP-{n:02d}" for n in (3, 38, 39, 40, 41, 42, 43)]},
    {"key": "investing", "title": "Investing & Operating Assets",
     "description": "Inventories, property, plant and equipment, intangibles and prepayments.",
     "refs": [f"WP-{n:02d}" for n in (5, 6, 31, 37)]},
    {"key": "revenue", "title": "Revenue & Receivables",
     "description": "Revenue recognition and trade receivables.",
     "refs": [f"WP-{n:02d}" for n in (4, 28)]},
    {"key": "expenditure", "title": "Expenditure, Payables & Related Parties",
     "description": "Employee benefits, payables, accruals, cost of sales, operating expenses, depreciation and "
                    "amortisation, finance costs, income tax expense and related parties.",
     "refs": [f"WP-{n:02d}" for n in (7, 8, 29, 30, 32, 33, 34, 35, 36)]},
]


# ---------------------------------------------------------------------------
# Platform strengthenings — deterministic safeguards that go beyond a static
# form-based working-paper pack.  Each has a concrete traceable artefact.
# ---------------------------------------------------------------------------
PLATFORM_STRENGTHS: list[dict[str, str]] = [
    {"id": "ST-01", "title": "Deterministic re-performance of materiality and aggregation",
     "detail": "Materiality (USD 180,000 / 135,000 / 9,000), the aggregate uncorrected misstatement (USD 306,600 = "
               "180,000 + 123,000 + 3,600) and the balance-sheet identity are recalculated by code from the trial "
               "balance and exceptions, not typed into a form.", "evidence": "WP-19 / WP-10; Audit_Log.json"},
    {"id": "ST-02", "title": "Hash-chained audit trail and SHA-256 evidence",
     "detail": "Every evidence record carries the source document SHA-256 and row-level locator; the append-only "
               "audit log is hash-chained and re-verified before export ({log_entries} entries valid).", "evidence": "WP-26 / WP-14; Audit_Log.json"},
    {"id": "ST-03", "title": "Automatic tie-out and articulation checks",
     "detail": "Ten deterministic checks cover TB balance, SFP balance, 1 January 2024 opening balance sheet, retained "
               "earnings roll-forward (2025 and 2024), cash-flow closure (2025 and 2024), profit arithmetic and prior-year "
               "P&L agreement; a failed check blocks clean reporting.", "evidence": "WP-09; Financial_Statements.xlsx"},
    {"id": "ST-04", "title": "Single source of truth for exception classification and report wording",
     "detail": "The Basis for Qualified Opinion, Exceptions Register, WP-19 and IFRS checklist are generated from the same "
               "classification data; EX-05 is consistently Below performance materiality — accumulated and EX-06 is a "
               "possible misstatement / range limitation that never enters the aggregate or the Basis.", "evidence": "WP-19 / WP-07; Audit_Report_Draft.docx"},
    {"id": "ST-05", "title": "Explicit status taxonomy including not-performed gaps",
     "detail": "Each checklist item is explicitly addressed, partial, exception, not_performed, not_applicable or "
               "open_for_partner. Manual-only steps (AML/KYC, human independence declarations, HR/CPD, consultation "
               "and complaints logs, statistical sampling) are surfaced as gaps instead of being implied by a blank form.",
     "evidence": "Planning_Checklists.xlsx; Completion_Checklists.xlsx; Quality_Management_Compliance.xlsx"},
    {"id": "ST-06", "title": "No macros and no embedded credentials",
     "detail": "All workbooks are generated as plain OOXML without macros (.xlsm), external links or embedded keys; "
               "the local server listens on 127.0.0.1 only and never sends data to external services.", "evidence": "app/xlsx.py; app/server.py"},
    {"id": "ST-07", "title": "Disclosure checklist linked to the IFRS evaluation",
     "detail": "The note-by-note disclosure checklist is tied to the 61-item IFRS/IFRIC/SIC evaluation, separating "
               "adjustment refs, disclosure-only refs and other unquantified gaps (including the IFRS 9 ECL measurement "
               "gap) and identifying missing disclosures such as the cost formula, useful life, revenue disaggregation, "
               "ROU asset recognition and IFRS 16.53 right-of-use disclosures.", "evidence": "IFRS_Disclosure_Checklist.xlsx; WP-22"},
    {"id": "ST-08", "title": "Machine-readable API, MCP and replayable regeneration",
     "detail": "Planning checklists and completion checklists are separate first-class models, exposed with the framework "
               "mapping, IFRS disclosure checklist, audit trail and deliverables through a local JSON API and MCP tools; "
               "they can be regenerated deterministically from the same synthetic seed, and human partner sign-off is left "
               "open by design.", "evidence": "GET /api/engagements/10/planning-checklists; GET /api/engagements/10/completion-checklists"},
]


SECTION_LABELS = {"planning": "Planning checklists", "completion": "Completion checklists"}


def _pack_statuses(packs: list[dict[str, Any]]) -> list[str]:
    statuses = []
    for pack in packs:
        for it in pack["items"]:
            statuses.append("open_for_partner" if it.get("rule") == "partner_gate" else it["status"])
    return statuses


def _status_counts(statuses: list[str]) -> dict[str, int]:
    counts = {k: statuses.count(k) for k in STATUS_ORDER}
    counts["items"] = len(statuses)
    counts["gaps_open"] = counts["partial"] + counts["not_performed"] + counts["open_for_partner"] + counts["exception"]
    return counts


def static_summary() -> dict[str, int]:
    """Lightweight counts used by the navigation badges without rebuilding everything."""
    planning = [p for p in PACKS if p.get("section") == "planning"]
    completion = [p for p in PACKS if p.get("section") == "completion"]
    ps = _pack_statuses(planning)
    cs = _pack_statuses(completion)
    all_statuses = ps + cs
    all_counts = _status_counts(all_statuses)
    p_counts = _status_counts(ps)
    c_counts = _status_counts(cs)
    return {
        "items": all_counts["items"], "gaps": all_counts["gaps_open"],
        "disclosure_items": len(DISCLOSURE_ITEMS), "packs": len(PACKS),
        "planning_packs": len(planning), "planning_items": p_counts["items"], "planning_gaps": p_counts["gaps_open"],
        "planning_addressed": p_counts["addressed"], "planning_partial": p_counts["partial"],
        "planning_exception": p_counts["exception"], "planning_not_performed": p_counts["not_performed"],
        "planning_not_applicable": p_counts["not_applicable"], "planning_open_for_partner": p_counts["open_for_partner"],
        "completion_packs": len(completion), "completion_items": c_counts["items"], "completion_gaps": c_counts["gaps_open"],
        "completion_addressed": c_counts["addressed"], "completion_partial": c_counts["partial"],
        "completion_exception": c_counts["exception"], "completion_not_performed": c_counts["not_performed"],
        "completion_not_applicable": c_counts["not_applicable"], "completion_open_for_partner": c_counts["open_for_partner"],
    }


# ---------------------------------------------------------------------------
# Builder
# ---------------------------------------------------------------------------
def _count(conn: sqlite3.Connection, table: str, engagement_id: int) -> int:
    return int(conn.execute(f"SELECT COUNT(*) FROM {table} WHERE engagement_id=?", (engagement_id,)).fetchone()[0])


def _resolve_strength(item: dict[str, Any], ctx: dict[str, Any]) -> dict[str, str]:
    return {
        "id": item["id"], "title": item["title"],
        "detail": item["detail"].format(**ctx), "evidence": item["evidence"].format(**ctx),
    }


def _resolve_item(item: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    status = item["status"]
    if item.get("rule") == "partner_gate":
        status = "open_for_partner"
    return {
        "id": item["id"],
        "title": item["title"],
        "guidance": item["guidance"].format(**ctx),
        "isa": list(item["isa"]),
        "ifrs": list(item.get("ifrs", [])),
        "workpapers": list(item.get("workpapers", [])),
        "status": status,
        "status_label": STATUS_LABELS[status],
        "basis": item["basis"].format(**ctx),
    }


def build_checklists(conn: sqlite3.Connection, engagement_id: int,
                              reviewer_result: dict[str, Any] | None = None,
                              ifrs_data: dict[str, Any] | None = None,
                              programme_summary: dict[str, Any] | None = None,
                              scorecard_data: dict[str, Any] | None = None) -> dict[str, Any]:
    engagement = conn.execute("SELECT * FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    if engagement is None:
        raise ValueError(f"Engagement {engagement_id} not found")
    rv = reviewer_result or reviewer.run_independent_review(conn, engagement_id)
    aggregate = rv["aggregate"]
    ifrs_data = ifrs_data or ifrs.build_ifrs_compliance(conn, engagement_id)
    ifrs_sum = ifrs_data["summary"]
    prog_sum = programme_summary or programme.summary_for_overview(conn, engagement_id)
    sc = scorecard_data or scorecard.build_scorecard(conn, engagement_id)
    sc_sum = sc["summary"]
    wp_rows = {r["workpaper_ref"]: dict(r) for r in conn.execute(
        "SELECT * FROM workpapers WHERE engagement_id=?", (engagement_id,)
    ).fetchall()}
    exceptions = reviewer.get_exceptions(conn, engagement_id)
    evidence_count = _count(conn, "evidence", engagement_id)
    log = db.verify_audit_log(conn, engagement_id)
    risks = _count(conn, "risks", engagement_id)
    sampling_report = sampling_tools.build_sampling_report(conn, engagement_id) or {}
    mus = sampling_report.get("mus") or {}
    random_sel = sampling_report.get("random_selection") or {}
    ctx = {
        "sampling_count": int(mus.get("population_count") or 0),
        "sampling_book": f"{float(mus.get('population_book_value') or 0):,.0f}",
        "sampling_n": int(mus.get("sample_size_requested") or 0),
        "sampling_seed": int(mus.get("seed") or 0),
        "sampling_interval": f"{float(mus.get('interval') or 0):,.2f}",
        "sampling_certainty": int(mus.get("certainty_count") or 0),
        "sampling_sampled": int(mus.get("sampled_count") or 0),
        "sampling_selected": int(mus.get("selected_count") or 0),
        "sampling_coverage": f"{float(mus.get('coverage_pct') or 0):.2f}",
        "sampling_random_count": int(random_sel.get("selected_count") or 0),
        "wp_count": len(wp_rows), "exceptions": len(exceptions), "risks": risks,
        "aggregate": f"{float(aggregate['profit_overstatement']):,.0f}",
        "assets_over": f"{float(aggregate['assets_net_overstatement']):,.0f}",
        "liabilities_under": f"{float(aggregate['liabilities_net_understatement']):,.0f}",
        "ev": evidence_count, "log_entries": int(log["entries"]),
        "ifrs_primary": int(ifrs_sum["exception"]), "ifrs_consequential": int(ifrs_sum["consequential"]),
        "ifrs_enhancements": int(ifrs_sum["enhancement"]),
        "disclosure_gaps": int(ifrs_sum.get("disclosure_gap_count", 0)),
        "programme_procedures": int(prog_sum.get("procedures_total", 0)),
        "programme_passed": int(prog_sum.get("passed", 0)),
        "open_notes": int(rv.get("open_challenges", 0)),
        "scorecard_closed": int(sc_sum.get("closed", 0)), "scorecard_total": int(sc_sum.get("total", 0)),
    }
    packs: list[dict[str, Any]] = []
    totals = {k: 0 for k in STATUS_ORDER}
    for pack in PACKS:
        items = [_resolve_item(it, ctx) for it in pack["items"]]
        for it in items:
            totals[it["status"]] = totals.get(it["status"], 0) + 1
        packs.append({
            "key": pack["key"], "section": pack["section"], "title": pack["title"], "phase": pack["phase"],
            "description": pack["description"], "isa_refs": list(pack["isa_refs"]),
            "workpapers": list(pack.get("workpapers", [])),
            "items": items,
            "summary": {
                "items": len(items),
                **{k: sum(1 for it in items if it["status"] == k) for k in STATUS_ORDER},
            },
        })
    disclosure_items = []
    for it in DISCLOSURE_ITEMS:
        disclosure_items.append({
            "id": it["id"], "area": it["area"], "requirement": it["requirement"], "note": it["note"],
            "ifrs": it["ifrs"], "status": it["status"], "status_label": STATUS_LABELS[it["status"]],
            "basis": it["basis"],
        })
    disclosure_counts = {k: sum(1 for it in disclosure_items if it["status"] == k) for k in STATUS_ORDER}
    series_rows: list[dict[str, Any]] = []
    mapped_refs: list[str] = []
    for s in WORKPAPER_SERIES:
        rows = []
        for ref in s["refs"]:
            mapped_refs.append(ref)
            row = wp_rows.get(ref)
            rows.append({
                "ref": ref,
                "title": row["title"] if row else ref,
                "display_name": row["title"] if row else ref,
                "status": row["status"] if row else "Not generated",
                "exception_refs": [],
            })
        series_rows.append({
            "key": s["key"], "title": s["title"], "description": s["description"],
            "workpapers": rows, "count": len(rows),
        })
    # ensure series cover all 43 workpapers exactly once
    missing = sorted(set(wp_rows) - set(mapped_refs))
    by_section: dict[str, dict[str, int]] = {}
    for sec in ("planning", "completion"):
        sec_packs = [p for p in packs if p["section"] == sec]
        sec_items = [it for p in sec_packs for it in p["items"]]
        sec_counts = {k: sum(1 for it in sec_items if it["status"] == k) for k in STATUS_ORDER}
        by_section[sec] = {
            "packs": len(sec_packs), "items": len(sec_items), **sec_counts,
            "gaps_open": sec_counts["partial"] + sec_counts["not_performed"] + sec_counts["open_for_partner"] + sec_counts["exception"],
        }
    summary = {
        "packs": len(packs),
        "items": sum(totals.values()),
        **totals,
        "gaps_open": totals["partial"] + totals["not_performed"] + totals["open_for_partner"] + totals["exception"],
        "disclosure_items": len(disclosure_items),
        "disclosure_exceptions": disclosure_counts["exception"],
        "disclosure_partial": disclosure_counts["partial"],
        "disclosure_not_applicable": disclosure_counts["not_applicable"],
        "workpapers_mapped": len(set(mapped_refs)),
        "workpapers_unmapped": len(missing),
        "series": len(series_rows),
        "planning_packs": by_section["planning"]["packs"],
        "planning_items": by_section["planning"]["items"],
        "planning_addressed": by_section["planning"]["addressed"],
        "planning_gaps_open": by_section["planning"]["gaps_open"],
        "completion_packs": by_section["completion"]["packs"],
        "completion_items": by_section["completion"]["items"],
        "completion_addressed": by_section["completion"]["addressed"],
        "completion_gaps_open": by_section["completion"]["gaps_open"],
        "by_section": by_section,
    }
    return {
        "engagement_id": engagement_id,
        "engagement": {
            "client_name": engagement["client_name"], "year_end": engagement["year_end"],
            "framework": engagement["framework"], "jurisdiction": engagement["jurisdiction"],
        },
        "generated_at": db.now_iso(),
        "boundary_note": (
            "Synthetic demonstration only. These planning, completion, quality-management and disclosure checklists are "
            "a neutral methodology library written for this synthetic engagement; they are not a quality "
            "management certificate, not an audit opinion, and do not replace firm-level policies or human judgement. "
            "The system never signs an audit report."
        ),
        "summary": summary,
        "ifrs_overview": {
            "total": int(ifrs_sum.get("total", 0)), "compliant": int(ifrs_sum.get("compliant", 0)),
            "primary_exception": int(ifrs_sum.get("exception", 0)),
            "consequential": int(ifrs_sum.get("consequential", 0)),
            "enhancement": int(ifrs_sum.get("enhancement", 0)),
            "not_applicable": int(ifrs_sum.get("not_applicable", 0)),
            "not_yet_effective": int(ifrs_sum.get("not_yet_effective", 0)),
            "disclosure_gap_count": int(ifrs_sum.get("disclosure_gap_count", 0)),
            "exception_refs": list(ifrs_sum.get("exception_refs") or []),
        },
        "status_order": STATUS_ORDER,
        "status_labels": STATUS_LABELS,
        "packs": packs,
        "disclosure_checklist": {
            "items": disclosure_items, "summary": disclosure_counts,
            "areas": sorted({it["area"] for it in disclosure_items}),
        },
        "framework": {"series": series_rows, "total_workpapers": len(wp_rows), "unmapped": missing},
        "strengthening": [_resolve_strength(s, ctx) for s in PLATFORM_STRENGTHS],
        "markers": {
            "synthetic_data": True, "real_quality_manual": False, "signed_by_system": False,
            "system_never_signs": True, "human_gate": "L4 — engagement partner decision",
        },
    }


# ---------------------------------------------------------------------------
# Separate first-class views: planning and completion are NOT one pack.
# ---------------------------------------------------------------------------
def _section_view(library: dict[str, Any], section: str) -> dict[str, Any]:
    packs = [p for p in library["packs"] if p.get("section") == section]
    items = [it for p in packs for it in p["items"]]
    counts = {k: sum(1 for it in items if it["status"] == k) for k in STATUS_ORDER}
    summary: dict[str, Any] = {
        "section": section,
        "label": SECTION_LABELS[section],
        "packs": len(packs),
        "items": len(items),
        **counts,
        "gaps_open": counts["partial"] + counts["not_performed"] + counts["open_for_partner"] + counts["exception"],
        "workpapers_mapped": library["summary"]["workpapers_mapped"],
        "workpapers_unmapped": library["summary"]["workpapers_unmapped"],
        "series": library["summary"]["series"],
    }
    view: dict[str, Any] = {
        "engagement_id": library["engagement_id"],
        "engagement": library["engagement"],
        "generated_at": library["generated_at"],
        "section": section,
        "title": SECTION_LABELS[section],
        "boundary_note": library["boundary_note"],
        "summary": summary,
        "status_order": library["status_order"],
        "status_labels": library["status_labels"],
        "packs": packs,
        "strengthening": library["strengthening"],
        "markers": dict(library["markers"], planning_and_completion_separate=True),
    }
    if section == "planning":
        view["framework"] = library["framework"]
        view["subtitle"] = ("Acceptance and independence, understanding the entity and risk, materiality, strategy and "
                            "sampling, and walkthroughs and tests of controls. Planning is kept separate from completion.")
        view["scope_note"] = ("Planning checklists cover the pre-fieldwork and risk-response phases. They are intentionally "
                              "separate from the completion and quality-management checklists.")
    else:
        view["disclosure_checklist"] = library["disclosure_checklist"]
        view["ifrs_overview"] = library["ifrs_overview"]
        view["subtitle"] = ("Completion and reporting, engagement quality review, ISQM 1 quality management and the "
                            "note-by-note IFRS disclosure checklist. Completion is kept separate from planning.")
        view["scope_note"] = ("Completion checklists cover the evaluation, review, reporting and quality-management "
                              "phases. They are intentionally separate from the planning checklists.")
    return view


def planning_view(library: dict[str, Any]) -> dict[str, Any]:
    return _section_view(library, "planning")


def completion_view(library: dict[str, Any]) -> dict[str, Any]:
    view = _section_view(library, "completion")
    disc = library["disclosure_checklist"]["summary"]
    view["summary"].update({
        "disclosure_items": library["summary"]["disclosure_items"],
        "disclosure_exceptions": library["summary"]["disclosure_exceptions"],
        "disclosure_partial": library["summary"]["disclosure_partial"],
        "disclosure_not_applicable": library["summary"]["disclosure_not_applicable"],
    })
    return view
