> **Note:** current numbers are governed by **ADR 0012** and **ADR 0014** (43 workpapers / 21 FSLI workpapers / 179 procedures / 38 tests / v0.7.0); this ADR records the Debit/Credit decision only.

# ADR 0010 — FSLI lead schedule: audit adjustments split into Debit and Credit

- Date: 2026-12-29
- Status: Accepted
- Related: ADR 0009, `app/fsli.py`, `app/exports.py`, `app/docgen.py`, `web/app.js`, `tests/test_audit_engine.py`

## Context

The partner reviewed the FSLI lead schedules and asked for the audit adjustments to be split into **Debit** and **Credit** columns (instead of a single signed adjustments column) so the double-entry direction is easier to read.

## Decision

- Each lead schedule adjustment now carries `ref` (CJE-xx / RJE-xx), `side` (`Dr` or `Cr`), a positive `amount` and a `memo` (no signed amounts, no internal `EX-xx` codes).
- Each lead schedule row carries a normal balance (`balance`: `Dr` for assets and expenses, `Cr` for liabilities and revenue), and the computed totals `debit_total`, `credit_total`, `adjustment_total` (net movement of the line) and `audited`:
  - Debit-balance lines: `audited = unaudited + debit − credit`
  - Credit-balance lines: `audited = unaudited + credit − debit`
  - `adjustment_total = audited − unaudited`; `variance = audited − prior`; `variance_pct = variance / |prior|`.
- Web drawer lead schedule columns: `Line item (with Dr/Cr tag) | Unaudited | Debit | Credit | Audited | Prior year | Variance USD | Var %` (`Audit adjustments` group header over Debit and Credit; `Variance` group header over USD and %). Adjustment chips show `CJE/RJE ref + amount` and remain clickable to the related adjustment drawer.
- `Workpapers.xlsx` sheet `FSLI Lead Schedules` columns: Workpaper file, FSLI, Statement, Line item, Caption, Balance, Unaudited (USD), Debit (USD), Credit (USD), Audited (USD), Prior year (USD), Variance (USD), Variance %, Audit adjustments detail, Basis.
- Review Pack DOCX §21 lead table columns: Line item, Dr/Cr, Unaudited, Debit, Credit, Audited, Prior year, Variance, Var %; followed by an `Adjustment detail` paragraph listing each `line item: ref side amount — memo`.
- Current adjustment sides and amounts:

| FSLI line | Balance | Debit adjustments | Credit adjustments |
| --- | --- | --- | --- |
| Cash and cash equivalents | Dr | RJE-01 120,000 | — |
| Revenue | Cr | CJE-01 180,000 | — |
| Trade receivables | Dr | — | CJE-01 180,000 |
| Inventories | Dr | RJE-02 85,000 | — |
| Trade payables | Cr | — | RJE-01 120,000; RJE-02 85,000 |
| Property, plant and equipment (NBV) | Dr | CJE-02 27,000 | CJE-02 150,000; CJE-03 3,600 |
| Employee benefits expense | Dr | — | CJE-04 12,000 |

- `fsli.validate()` and `test_22` check the side, positive amounts, totals and both balance formulas.

## Consequences

- The direction of each entry is visible at a glance; the arithmetic remains tied to the draft statements/trial balance (unaudited figures unchanged; audited figures unchanged from ADR 0009).
- PPE net book value shows both the credit for the unsupported addition (150,000) and the debit for reversing its depreciation (27,000), which is clearer than a single net adjustment of 123,000.
- Employee benefits expense shows only the credit of 12,000 to reduce the expense (proposed CJE-04, pending payroll ledger evidence); the payroll scope limitation PBC-20 remains open.
