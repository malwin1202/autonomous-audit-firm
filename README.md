# Autonomous Audit Firm

**Local-first audit automation and shadow-review workbench** — upload client files, draft IFRS/ISA-style working papers, findings, evidence hashes and deliverables. Deterministic, runs on your machine, and leaves judgement and sign-off to the human auditor.

> **Source-available under Business Source License 1.1 (BSL 1.1), not an OSI open-source license.** Non-production use is free; production use requires a commercial license. Each version converts to **AGPL-3.0-or-later** on **2030-12-31** or the fourth anniversary of its first public distribution, whichever comes first. See [License](#license).

English | [简体中文](README.zh-CN.md) · [License](LICENSE) · [Commercial license](LICENSE-COMMERCIAL.md) · [Post-publication monitoring & DMCA templates](docs/monitoring.md)

---

## What it is

Autonomous Audit Firm is a Python + vanilla-JS local web application for audit automation. It has two modes:

- **Synthetic demo (`/workspace`)**: a complete ISA-first, 11-stage audit demonstration for a fictional client, **Northstar Precision Industries Ltd** (FY2025): working papers, procedures, findings, evidence hashes, draft statements, an independent review view and a human partner decision gate.
- **Real-data shadow review (`/real`)**: upload a client's trial balance, general ledger, supporting schedules and evidence documents; the engine produces deterministic analytics, draft statements, substantive procedures, draft notes/disclosures, exception candidates, proposed adjustments and exportable workpapers. Outputs are review leads and drafts for a human engagement team — **not an audit opinion, not a statutory audit file, and the system never signs**.

The built-in demo uses synthetic data only. Real-data uploads stay on the local machine under `data/uploads/`; no cloud service or external AI API is required. Optional local adapters (Tesseract OCR, loopback Ollama, PyMuPDF) are off by default and only process data on the same machine.

Methodology notes (Chinese): [MUS sampling](docs/mus-methodology.md) · [Materiality](docs/materiality-methodology.md) · [Tax](docs/tax-methodology.md).

![Home](docs/screenshots/01-home.png)

![Workspace](docs/screenshots/02-workspace.png)

## Demo snapshot (synthetic demonstration engagement)

| Area | Numbers |
|---|---|
| Audit workflow | 11 stages · 43 working papers (21 FSLI workpapers) · 179 procedures · 8 quality gates |
| Evidence and documents | 135 evidence records · 48 source documents · SHA-256 hash chain valid |
| Deliverables | 26 files: Partner Review Pack, draft report, memoranda, workbooks, audit pack ZIP |
| Findings | 7 exceptions (2 high · 4 medium · 1 low) · aggregate known misstatement USD 306,600 vs overall materiality USD 180,000 |
| Draft conclusion | Qualified opinion (draft) — not signed, not issued, awaiting human partner decision |
| Reference catalogs | 39 ISA/ISQM standards mapped · 61 IFRS disclosure checklist items |
| Interfaces | 18-view workspace · 26 read-only MCP tools |

## Key capabilities

- **Local data intake**: CSV/TSV, XLSX (multi-sheet), PDF text and bordered tables, DOCX/PPTX/TXT/MD, fixed-width text, OFX/QFX, ZIP archives; optional Tesseract OCR with table-layout recovery for scanned pages.
- **Trial balance and statements**: account classification with type/name conflict handling, materiality, draft SFP/P&L/cash flow, comparative columns, management accounts comparison, TB↔GL reconciliation, checks and mapping-quality reporting.
- **Substantive analytics**: straight-line / reducing-balance / units-of-production depreciation recalculation, inventory NRV (including subsequent-evidence adjustments), receivables ECL (ageing matrix plus configurable three-stage model with optional probability-weighted scenarios and single-period discounting), bank reconciliation, lease PV and ROU first-year depreciation, income tax reconciliation, deferred tax including tax-loss carry-forwards, revenue cut-off, going-concern indicators, subsequent events and receipts, related parties, contingencies.
- **Journals and sampling**: full manual-journal analysis across 10 risk rules, MUS and random selection, sampling evaluation, multi-element voucher matching, exception disposition workflow with reviewer sign-off, ISA 450-style misstatement aggregation, proposed adjusting entries and optional pro-forma posting.
- **Consolidation**: layered ownership, NCI, FX/CTA, eliminations, goodwill and bargain purchase, fair-value uplifts, full goodwill, step-acquisition remeasurement, equity-accounted associates and joint ventures, unrealized profit elimination, consolidated cash flow and group notes.
- **Disclosures and exports**: draft notes (policies, judgements and estimates, contract liabilities, EPS, share-based payments), IFRS disclosure draft with dynamic missing states, segment/revenue disaggregation, IFRS 7-style financial risk summary, draft auditor's report, management letter and KAM drafts, Excel workbooks, DOCX memo, XBRL draft instance, `audit-pack.zip` and provenance footers.
- **Real-data workpaper suite**: generic FSLI workpapers plus deterministic schedule workpapers for tax/indirect tax/IFRS 15, investments, cash and fixed deposits, inventory, payroll (recognises deductions such as EPF/KWSP/SOCSO/EIS and flags unmapped pay components as limitations), provisions, related parties, PPE movements, bearer plants (IAS 16; kept separate from IAS 41 biological assets), derivatives/hedging (direction-aware net dollar-offset indicator; same-direction movements flagged as no offset; IFRS 9 has no fixed 80%-125% bright line), share-based payments/warrants, equity/dividends, borrowings/covenants, voucher testing, property development/construction contracts (total contract loss indicator and remaining onerous provision proxy), biological assets, investment properties, client accounts and group components. Status/approval/recorded cells use a controlled vocabulary; unrecognised values are surfaced as limitations, and revenue cut-off dates are parsed before comparison. Planning-only and Completion-only trackers remain separate, and quality review terminology follows **EQCR**.
- **System-generated seeds (v2.8.7)**: synthetic client generation, synthetic MUS / random selection and default real-data sampling use `secrets`-generated seeds created by the system and persisted (`summary_json.metadata`, `sampling_settings.seed` for MUS and `sampling_settings.random_seed` for random selection, audit log, `entry_analytics_settings`). Synthetic seed validation and MUS R both cover `1..100,000,000`; MUS R maps uniformly to the full first-unit interval `(0, J]` (`U1 = ceil(J*R/100,000,000)`), avoiding the v2.8.5 10% truncation. The cumulative selection test is `subtotal >= next_target`, so an item owning an exact monetary-unit boundary is selected (v2.8.7). Synthetic source files are stored per engagement under `data/engagements/<id>/synthetic/` (git-ignored) and the independent reviewer re-hashes source files on disk against registered SHA-256 values. Legacy real-data settings with `seed=20251231` migrate to auto via settings schema v2. The `/real` seed field is read-only; API explicit seed remains for controlled reproducibility/tests.
- **Automation-input guardrails**: `derived_inputs` and `input_requirements` report every settings input as `auto_derived`, `explicit`, `partial`, `missing` or `by_design`. Extraction and adoption are separate layers: ambiguous or incomplete free-text candidates become `partial`, are not written into effective settings, and require human confirmation. No document defaults are invented; going-concern sign/tone extraction was frozen after v2.3.5 (see Known limitations).

## Quick start

Requirements: Python 3.11+ (developed on Python 3.12). The only runtime dependency in `requirements.txt` is `python-docx`; optional OCR/LLM adapters are local and opt-in.

```powershell
python -m pip install -r requirements.txt

# Build/rebuild the synthetic demonstration engagement and run all stages
python run_pipeline.py --reset

# Start the local server
python run_server.py
# or: python audit_platform.py start
```

Open:

- Home / clients and upload wizard: `http://127.0.0.1:8765/`
- Synthetic workspace: `http://127.0.0.1:8765/workspace`
- Real-data shadow review: `http://127.0.0.1:8765/real`

Useful commands:

```powershell
python run_pipeline.py --reset --json          # machine-readable result
python -m app.mcp_server                       # read-only MCP stdio server (26 tools)
python audit_platform.py stop                  # stop local server
```

On Windows, `start_audit_platform.bat` and `stop_audit_platform.bat` launch and stop the platform; they resolve `audit_platform.py` relative to their own folder.

## Tests and verification status

Run the full suite:

```powershell
python -m unittest discover -s tests -t .
node tools/test_real_ui.js
python tools/invariant_fuzz.py --cases 400
python tools/check_release.py
python tools/final_acceptance.py
```

Current status (2027-01-02, **v2.8.10**, `AAF/2.8`, `ENGINE_VERSION = 61`):

- **97 / 97** unit and HTTP API tests pass locally (about 60–150 seconds; includes 10 system-seed tests).
- `invariant_fuzz` (400 randomized balanced trial balances): 0 failures.
- Live acceptance benchmark (`python tools/acceptance_benchmark.py --pack tools/benchmark_packs/sample_services`): three packs pass and clean up, leaving only the synthetic demo engagement (Atlas Manufacturing 27 checks, Format Pack Trading 7 checks, Sample Services 14 checks).
- `check_release`, `final_acceptance` and the Node UI safety test pass; live `/api/health` reports `2.8.10`.
- Multiple rounds of independent adversarial review were fixed and re-tested (classification edge cases, auto-derived input candidate/adopt guards, ECL stage parameters, SBP terms, EPS bonus/per-instrument antidilution, negation/contraction/modality gates).
- **External validation still open**: blind test on 5–10 real management going-concern assessment paragraphs; 2–3 external real-format data packs with pre-computed expected answers; independent auditor sampling of 30 outputs. Until those are done, treat the automation as a reviewable draft generator under the ISA reasonable-assurance framework, not an absolute guarantee. No known technical errors remain in the current test scope.

## Known limitations

- **Deterministic extraction, not general NLP**: auto-derived inputs use regex/phrase rules. Unresolved stage/class/EPS/SBP terms, conflicts, comparative-period issues, missing option market prices, or complex negation/avoidance/modality phrasing fall to `partial` and are not applied. Auto-derived values are leads and must be checked against source documents.
- **Going-concern free-text extraction is frozen**: the modality gate checks the trigger sentence, its paragraph and the last two sentences of the preceding paragraph, and covers conditionals, hypotheticals, questions, negations and avoidance wording. More distant or heavily rewritten scenario premises can still evade the gate; any auto-adopted `going_concern_inputs` must be manually reviewed. No further synthetic word-list expansion is planned.
- **Model scope**: ECL is an illustrative three-stage/ageing model, not a full IFRS 9 measurement; deferred tax is a deterministic temporary-difference/tax-loss calculation without recoverability assessment or discounting; lease/ROU is simplified IFRS 16 (no initial direct costs, incentives, restoration, modification, impairment or tax); IFRS 15 contract liabilities have a statement line/note/cash-flow line but no RPO quantification; EPS supports bonus restatement and per-instrument antidilution but not rights issues, splits/consolidations or all potential ordinary shares; auto-derived convertible profit adjustments use principal × coupon × (1 − statutory tax rate when available), otherwise pre-tax with disclosure, and do not model effective-interest amortisation.
- **Documents and OCR**: policy/judgement extraction relies on headings and paragraph patterns; OCR table output is a machine-recognised lead, not audit evidence, and must be verified against the source image.
- **System-generated seeds make resets/reseeds vary**: exact generated synthetic invoice dates/amounts, MUS first monetary unit, sampled stratum count (18 or 19) and selection coverage change with each system seed; structural counts, planted exceptions and aggregate USD 306,600 remain designed invariants. The persisted seeds are the reproducible record. Per-engagement snapshots live under `data/engagements/<id>/synthetic/` (git-ignored); a new seed/engagement never overwrites another engagement's source files, and reviewer verifies disk SHA-256. **Upgrading from pre-v2.8.6 databases**: old synthetic engagements still point at the legacy shared `data/synthetic/`; if those files were overwritten they cannot be recovered, so reset the engagement to rebuild an isolated snapshot under `data/engagements/<id>/synthetic/`.
- **UI**: the workspace currently keeps the original 18-item layout. A UI redesign was attempted and fully reverted; `web/` keeps the original layout with targeted fixes (outcome fallback, read-only real-data seed field, and left-aligned workpaper tags in v2.8.8).
- **No external audit-grade validation yet**: no real-client production deployment, external blind test or independent auditor error-rate sample has been completed. See `docs/decisions/` (ADRs 0001–0113) for detailed boundaries.

## License

Copyright (c) 2027 Malwin T'ng Ming Wei.

**Source-available — Business Source License 1.1 (BSL 1.1) + commercial license.**

- **Free non-production use**: you may copy, modify, create derivative works of, redistribute and make **non-production** use of the Licensed Work under the BSL 1.1 terms in [`LICENSE`](LICENSE).
- **No production use without a commercial license**: `Additional Use Grant: None`. Any production use requires a separate commercial license — including internal business/audit use, hosted or managed services, embedding in a commercial product, or production deployment. The commercial license is **not granted automatically**; see [`LICENSE-COMMERCIAL.md`](LICENSE-COMMERCIAL.md). Contact: **malwin1202@gmail.com**.
- **Change Date and Change License**: each version converts to **AGPL-3.0-or-later** on **2030-12-31** or the fourth anniversary of its first public distribution, whichever comes first.
- **Not open source**: BSL 1.1 is a source-available license, not an OSI-approved open-source license. Please describe the project as *source-available under BSL 1.1*, not as open source.
- **Contributions**: submitting a PR means agreeing to the contribution/relicensing terms in [`CONTRIBUTING.md`](CONTRIBUTING.md), which preserve the ability to license under BSL, AGPL-3.0-or-later and commercial terms.
- **Third-party components**: `python-docx` is MIT. Optional PyMuPDF (AGPL-3.0 or Artifex commercial), Tesseract OCR (Apache-2.0) and Ollama (its own license) are not covered by this project's commercial license and require separate compliance.
- **History**: this repository was developed privately under MIT and then AGPL-3.0-or-later before switching to BSL 1.1 before its first public release. The public branch is a clean single-commit snapshot so old license texts are not part of the public history. Details: ADR 0098 and ADR 0099 in `docs/decisions/`.

This is not legal advice; consult a qualified lawyer before relying on the license or commercial terms.

## Version

- `2.8.10` — **Public documentation cleanup (v2.8.10)**: removes informal audience/review-comparison wording from `memory/`, `tasks/` and historical ADR notes, replacing it with neutral wording; documentation-only cleanup, no code/API/data/license change; 97/97 tests pass.
- `2.8.9` — **SPDX headers and DMCA templates (v2.8.9)**: adds `SPDX-License-Identifier: BUSL-1.1` and `Copyright (c) 2027 Malwin T'ng Ming Wei` headers to all repository source files (Python, JS, CSS, HTML, BAT; 61 files) plus the static HF demo sources; adds `docs/dmca-evidence-takedown-template.md` with a BSL compliance triage table, evidence-preservation checklist, GitHub DMCA form text, compliance/cease-and-desist notice template and case log; links it from `docs/monitoring.md` and README; no runtime/audit logic change; 97/97 tests pass.
- `2.8.8` — **Workpaper tag alignment (v2.8.8)**: `.isa-tag` now sets `text-align: left`, so wrapped workpaper-name buttons (which otherwise inherit the browser's default centered button text) align every line to the left edge in the plan matrix, planning/completion checklists, phase cards and gate evidence; cosmetic CSS only, no engine/data/API change; 97/97 tests pass.
- `2.8.7` — **Seed boundary fixes (v2.8.7)**: aligns synthetic seed validation with `seeds.system_seed()` up to `100,000,000` (a max seed no longer breaks seed/reset); MUS sampled-stratum boundary condition changed to `subtotal >= next_target` so exact monetary-unit boundary items are selected correctly (e.g. `[10,40,30,20]`, n=2, R=100,000,000 selects B and D); adds max-seed reset and exact-boundary tests; documents legacy-DB migration note; 97/97 tests pass (10 system-seed tests).
- `2.8.6` — **Seed review fixes (v2.8.6)**: MUS start seed is uniform over `1..100,000,000` mapping to the full `(0, J]` interval (fixes v2.8.5's upper-90% truncation); MUS and random-selection seeds are separate persisted columns (`sampling_settings.seed` / `.random_seed`) with domain-separated use; synthetic source files are isolated per engagement under `data/engagements/<id>/synthetic/` and the reviewer re-hashes files on disk (overwrites/tampering fail verification); legacy real-data `seed=20251231` settings migrate to auto via schema v2 (explicit overrides preserved); current docs/facts synced; 95/95 tests (8 system-seed tests) pass.
- `2.8.5` — **System-generated seeds (v2.8.5)**: removes fixed `20251231` from all runtime seed paths; adds `app/seeds.py` (`secrets`-generated 8-digit seeds); synthetic generation, synthetic MUS/random selection and default real-data analytics seeds are generated by the system and persisted (`sampling_settings`, metadata, audit log, `entry_analytics_settings`); MUS/random selection reproduce from the saved seed and vary across resets; `checklists`/exports/MCP/UI show system-generated seeds; `data/synthetic/` becomes locally generated and git-ignored; 92/92 tests pass (5 new system-seed tests).
- `2.8.4` — **Review fixes (v2.8.4)**: database is the single source of truth for audit log snapshots; `db.append_audit_log` marks the `audit_log` artifact `refresh_pending=1` inside the same transaction; `run_stage` commits stage completion before touching the file, then writes `Audit_Log.json` with a temp-file + fsync + `os.replace` atomic swap; write failure keeps the old file intact and records `refresh_pending`/`refresh_error`; `stage.completed` can never appear in a file after a rolled-back DB transaction; Audit_Log downloads/zip refresh before serving (503 if refresh fails) and completed-stage retries repair pending/stale snapshots; 87/87 tests pass.
- `2.8.3` — **Review fixes (v2.8.3)**: `derive_overall_status` now merges every present state dimension in a fixed canonical order (exception → open_challenge → pending_partner → difference → limitation) for Passed and Reviewed statuses, including explicit `Reviewed — ...` suffixes; final stage completion, `stage.completed` audit-log append and `Audit_Log.json` refresh run in one SQLite transaction with rollback to the pre-final WP-20 snapshot on failure; completed partner_pack retries refresh/repair the downloadable audit-log snapshot; 87/87 tests including refresh-failure injection and stale-snapshot repair.
- `2.8.2` — **Review fixes (v2.8.2)**: WP-07 P&D ledger/prior/legend steps are marked Limitation/Partial with corrected wording (no false 'agrees to the ledger'); WP-20 final refresh counts real completed stages and restores its pre-final snapshot if partner_pack fails (failure-injection test added); missing status+passed now fails closed to `Unclassified` / `limitation` (never default clean); legacy `passed` is derived from structured state as a single source of truth (`reviewer`, exports and UI fallbacks use state/status); compound statuses preserve multiple dimensions (`Reviewed — differences explained; limitation noted`, `Reviewed — open challenges; limitation noted`, `Partial — difference noted`, `Exception noted; limitation noted`); 86/86 tests pass.
- `2.8.1` — **Immutable raw results and structured status machine**: removes all automatic natural-language appending from procedure result text (raw evidence is preserved verbatim); adds canonical structured states (`clean` / `exception` / `limitation` / `open_challenge` / `pending_partner` / `difference` / `not_applicable`) with explicit status and state on every procedure; `N/A` without a rationale becomes limitation; `Passed` and plain `Reviewed` status derivation uses structured states only; WP-07 splits the clean leaver test from the January 2026 payroll limitation (21 FSLI steps 411 → 412); WP-10 reviewer challenges use `Open challenge` / `Limitation` instead of auto `Exception noted.`; WP-11 PBC rows use Passed / Difference noted / Limitation; WP-23 and WP-20 dynamic counts are refreshed at completion (no 0 controls / 0 risks / 9-of-11 placeholders); fixed counts 43 WP / 179 procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA / 61 IFRS unchanged; 85/85 tests pass.
- `2.8.0` — **Workpaper consistency, remaining gap fill and acceptance tests**: workpaper overall status follows procedure outcomes (`Exception noted` / `Partial — limitation` when exception or partial procedures exist); automatic closings no longer add `No exception noted.` to results mentioning exceptions/outliers/adjustments or duplicate `Limitation noted.` on explained partial results; P&D disclosure clean/partial wording and WP-06 count-sheet outcome corrected; contradictory notes in WP-35/36/37/40/43 fixed; added entity-level controls assessment, accounting-policies consistency review and statutory-records/company-secretarial confirmation; 85/85 tests with export-layer assertions for the new content and original column names; 43 WP / 179 procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA / 61 IFRS unchanged.
- `2.7.1` — **Workpaper gap fill**: WP-17 now records the desk-based process walkthroughs and system notes already claimed by programme WP-17.2; the Independence supporting workpaper adds a partner rotation / cooling-off record (manual firm procedure limitation; manager N/A rationale recorded); the File assembly supporting workpaper adds release, RDIC, billing and annual report review checks; WP-27 adds the ISA 720 annual report / directors' report consideration (not applicable in the synthetic engagement); fixed counts unchanged; 84/84 tests pass.
- `2.7.0` — **Workpaper wording alignment**: new `app/audit_wording.py` standardises workpaper conclusions and procedure results with controlled dispositions (`No exception noted.`, `Difference noted.`, `Exception noted.`, `Limitation noted.`, `Exception noted; scope limitation noted.`; `N/A — rationale required`); applied to the 43 main workpapers, 16 supporting workpapers and real-data shadow schedule workpapers at save/build time; statuses, counts, amounts, evidence links and ISA 700/705 report wording are unchanged; 84/84 tests pass.
- `2.6.11` — **Rollback branch + manual-review safeguard**: rolls back the v2.6.7–v2.6.10 narrative-classifier churn to v2.6.6 semantics, then removes free-text Opinion/Exceptions/Notes/Conclusion classification from automatic Exception/Passed decisions in Service organisation and Group component workpapers. Those narratives now only add manual-review limitations; overall workpaper status cannot be Passed when any included procedure is Limitation; 83/83 tests pass.
- `2.6.6` — **Review fixes (v2.6.6)**: `_opinion_kind` now evaluates clauses with severity precedence so earlier negations cannot suppress a later adverse/qualified/disclaimer/clean opinion; post-negation is anchored immediately after the keyword (relative-clause negations no longer cancel a real exception); predicate detection supports explicit subjects plus regular/irregular finite verbs and denial verbs negate what follows; `subject to` is limited to scope-limitation wording and benign `except for` qualifiers no longer trigger adverse conclusions; 82/82 tests pass.
- `2.6.5` — **Review fixes (v2.6.5)**: decoupled `_opinion_kind` from clause rewriting and made it scan all sentences with severity precedence so `Unmodified opinion, except for ...` is qualified rather than clean; exception introducers retain their wording instead of injecting `exception`; predicate detection accepts explicit actors with regular/irregular finite verbs so `management acknowledged/confirmed`, `we discovered`, `the investigation uncovered` and `the audit team flagged` split as independent clauses; 82/82 tests pass.
- `2.6.4` — **Review fixes (v2.6.4)**: `_has_adverse_conclusion` requires real finite predicates (auxiliary or explicit subject+verb), so attributive participles such as 'reported/identified exceptions' no longer split shared-negation lists; exception introducers (`other than`, `except for`, `apart from`, `aside from`, `save for`, `with the exception of`) and contrast conjunctions (`although`, `though`, `yet`, etc.) are evaluated as independent clauses so real exceptions are not swallowed by a leading `No`; 82/82 tests pass.
- `2.6.3` — **Review fixes (v2.6.3)**: `_has_adverse_conclusion` now keeps coordinated noun lists with a shared predicate/negation together (including commas and `and`), while separating true independent clauses; `No exceptions, qualifications, or deficiencies were noted` and similar clean conclusions no longer trigger false service-organisation exceptions; 82/82 tests pass.
- `2.6.2` — **Review fixes (v2.6.2)**: calculated dollar-offset controls the hedge effectiveness range check and uploaded effectiveness is compared with the calculated value; uploaded-only effectiveness remains a limitation; `_has_adverse_conclusion` handles post-negation and comma-separated independent clauses; `_opinion_kind` treats scope limitations as non-clean and leaves ambiguous `Modified opinion` for human confirmation; 82/82 tests pass.
- `2.6.1` — **Review fixes (v2.6.1)**: controlled status vocabulary no longer passes `N/A` silently for approvals, postings, independence or tracker statuses; payroll treats blank `Tax Withheld` as 0 for the net-pay check and records a limitation; `_has_adverse_conclusion` is negation-aware and service-organisation opinions use a controlled classifier; hedge rows with only uploaded effectiveness retain a row-level limitation and the derivative workpaper is not shown as Passed; 81/81 tests pass.
- `2.6.0` — **Public release v2.6.0 (ADR 0100; post-release docs/UI synced for real-data schedules, separate Planning/Completion trackers and EQCR terminology)**: public version label moved from the initial `0.1.0` label to `2.6.0` to reflect the full v2.x line (engine 61; all v1.0.2–v2.5.0 features, BSL 1.1 + commercial licensing, monitoring workflows, English README); **2.6.0 / AAF/2.6**; Business Source License 1.1 with `Additional Use Grant: None`, Change Date 2030-12-31, Change License AGPL-3.0-or-later; commercial licensing: `malwin1202@gmail.com`; 61/61 tests; source-available (not OSI open source); synthetic demo unchanged.
- `0.1.0` — **Initial public label (superseded by 2.6.0, ADR 0099/0100)**: first public release label, renumbered to `2.6.0`; Business Source License 1.1 with `Additional Use Grant: None`; engine 61; 61/61 tests.

The full development changelog (internal pre-release 0.x/1.x/2.x history) is in [`README.zh-CN.md`](README.zh-CN.md).
