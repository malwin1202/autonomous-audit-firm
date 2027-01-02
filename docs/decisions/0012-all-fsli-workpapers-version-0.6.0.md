# ADR 0012 — Every financial statement line item has its own FSLI workpaper (v0.6.0)

- Date: 2026-12-29
- Status: Accepted
- Related: ADR 0009, ADR 0010, ADR 0011, `app/fsli.py`, `app/fsli_procedures.py`, `app/pipeline.py`, `app/programme.py`, `app/isa.py`, `app/ifrs.py`

## Context

The partner confirmed that **every FSLI appearing in the financial statements must have its own independent workpaper** — not only the first nine (Cash, Revenue, Trade receivables, Inventories, Trade payables, Accruals, Property, plant and equipment, Intangible assets, Employee benefits expense). The DeepSeek Harness reviewer identified the same gap: 12 statement line items had no FSLI workpaper (Cost of sales, Operating expenses, Depreciation and amortisation, Finance costs, Income tax expense, Prepayments, Share capital, Retained earnings, Bank borrowings, Lease liabilities, Deferred tax liabilities, Current tax payable). The reviewer also flagged:
- P0 stale numbers in docs (`docs/architecture.md`, `AGENTS.md`) and no version bump despite the larger workpaper/programme counts;
- P1 WP-28 narrative mixed an audited numerator with a draft total-assets denominator, and the DSO conclusion contradicted its narrative;
- P2 RJE wording (RJE-01 duplicate payment correction) risked challenge against a narrow definition of reclassification;
- Optional: document that the FSLI lead/narrative data are hardcoded for the synthetic Northstar client.

## Decision

### 1. Complete FSLI coverage — 21 FSLI workpapers

The 12 missing FSLI workpapers are added with the same four-part structure (Lead schedule → Analytical review narrative + procedures summary → Disclosure and presentation → Detailed work performed) and TB/statement tie-out:

| WP | FSLI | Statement | Unaudited | Adjustments (Dr / Cr) | Audited | Prior |
| --- | --- | --- | ---: | --- | ---: | ---: |
| WP-32 | Cost of sales | P&L | 11,500,000 | — | 11,500,000 | 10,900,000 |
| WP-33 | Operating expenses | P&L | 4,200,000 | Dr CJE-02 150,000; Cr CJE-04 12,000 | 4,338,000 | 3,700,000 |
| WP-34 | Depreciation and amortisation | P&L | 541,725 | Dr CJE-03 3,600; Cr CJE-02 27,000 | 518,325 | 480,000 |
| WP-35 | Finance costs | P&L | 150,000 | — | 150,000 | 180,000 |
| WP-36 | Income tax expense | P&L | 350,000 | — | 350,000 | 320,000 |
| WP-37 | Prepayments | BS | 300,000 | — | 300,000 | 300,000 |
| WP-38 | Share capital | BS | 2,000,000 | — | 2,000,000 | 2,000,000 |
| WP-39 | Retained earnings | BS | 5,158,275 | Dr CJE-01 180,000; Dr CJE-02 123,000; Dr CJE-03 3,600; Cr CJE-04 12,000 | 4,863,675 | 3,900,000 |
| WP-40 | Bank borrowings | BS | 1,500,000 | — | 1,500,000 | 1,800,000 |
| WP-41 | Lease liabilities | BS | 600,000 | — | 600,000 | 650,000 |
| WP-42 | Deferred tax liabilities | BS | 200,000 | — | 200,000 | 200,000 |
| WP-43 | Current tax payable | BS | 300,000 | — | 300,000 | 250,000 |

Together with WP-03/04/28/05/29/30/06/31/07 this gives **21 FSLI workpapers** (all 20 real statement line items plus WP-07 Employee benefits expense as an operating-expense component) and **43 workpapers in total**.

- Retained earnings lead schedule reflects the net profit effect of every proposed CJE (net Dr 294,600 → audited R/E 4,863,675). The narrative and basis explain that WP-19 aggregate misstatement is 306,600 because the USD 12,000 EX-06 ghost-employee item (CJE-04) is kept unquantified pending the payroll ledger (PBC-20); excluding CJE-04, R/E would be 4,851,675.
- Detailed procedures: `app/fsli_procedures.py` adds 8 detailed steps per new workpaper (Each with name / result / evidence / outcome; `Partial` where a disclosure or evidence limitation exists). Created in `stage_statements` after WP-09.
- `WP_META`, `WP_ORDER`, `WP_STAGE`, `WP_NAMES`, `WP_ISA_REQUIREMENTS`, ISA catalogue links and IFRS mappings are extended to WP-32..WP-43.
- Programme: 24 new procedures (2 per new WP; WP-33.1 and WP-34.1 outcomes are Exception because they record CJE-02/CJE-03/CJE-04 effects) → **179 procedures = 131 passed · 41 exception noted · 2 scope limitation · 5 open for partner**, covering **43/43 workpapers**.

### 2. Review fixes

- **P1 ratio consistency** — WP-28 audited receivables of 4,020,000 now state 32.9% of total assets adjusted for CJE-01 (12,228,275). WP-03/05/06/29/30/39 ratio sentences were reviewed and now use matched draft/draft (or audited/audited) bases; WP-28 DSO conclusion and narrative both say 82 days is above the 45–70 day range due to revenue growth outpacing collections, not the cut-off item.
- **P2 RJE definition** — `LEAD_NOTE` now defines RJE as "reclassification or correction within the statement of financial position, statement of financial position line to line, no effect on retained earnings", so RJE-01 (duplicate payment correction: Dr Cash / Cr Trade payables) is consistent with the stated definition.
- **P0 docs and version** — version bumped to **0.6.0** (`app/__init__.py`, `app/server.py` / `AAF/0.6`, `app/mcp_server.py`, `app/service.py`, `/api/health`, tests); stale numbers in `docs/architecture.md` and `AGENTS.md` corrected; ADR 0008/0010/0011 carry a note that current numbers are governed by ADR 0012.
- **Boundary** — README and AGENTS state that FSLI lead/narrative data are hardcoded synthetic numbers for Northstar Precision Industries Ltd, not a generic calculation engine for arbitrary clients.

## Consequences

- Every line item on the face of the draft financial statements (20 line items) has an independent FSLI workpaper with lead schedule, narrative essay, disclosure review and at least 8 detailed procedures tied to TB/statements; WP-07 Employee benefits expense remains as the operating-expense component.
- Workpapers view shows 43 workpapers; `Workpapers.xlsx` FSLI sheets and Review Pack §21 iterate all 21 FSLI workpapers; exports remain free of WP-xx / EX-xx codes.
- Tests: 35 tests at v0.6.0 (38 tests at v0.7.0, see ADR 0014) pass (including the entry homepage/upload test); `test_22` covers all 21 FSLI workpapers, the 20 statement line-item tie-outs, ratio/DSO wording fixes, and the detailed step / evidence requirements.
