> **Note:** historical counts here (31 WP / 155 procedures) are superseded by **ADR 0012** and **ADR 0014** (21 FSLI workpapers / 43 workpapers / 179 procedures / 38 tests / v0.7.0); the split, narrative and detailed-work decisions stand.

# ADR 0011 — One workpaper per FSLI; long-form analytical review narrative; detailed work performed

- Date: 2026-12-29
- Status: Accepted
- Related: ADR 0009, ADR 0010, `app/fsli.py`, `app/pipeline.py`, `app/programme.py`, `app/isa.py`, `app/exports.py`, `app/docgen.py`, `web/app.js`

## Context

The partner reviewed the working paper list and the FSLI drawer and raised three issues:

1. Combined workpapers must be split: **revenue is revenue and trade receivables is trade receivables**; profit or loss (P&L) items and statement of financial position (BS) items must not be combined in one workpaper. Every FSLI gets its own independent workpaper.
2. The **analytical review** must be a long-form narrative essay / paragraphs (the way the partner previously used ChatGPT / Claude): the balance "being USD X", whether it **significantly / slightly increased or decreased** against prior year, and **due to** what — not just a short variance table.
3. The **detailed work performed** section had no detail — only 3–5 brief procedure lines. It must show the actual audit work with results, evidence and outcome.

## Decision

### 1. One FSLI per workpaper (31 workpapers in total)

| WP | FSLI | Statement |
| --- | --- | --- |
| WP-03 | Cash and cash equivalents | BS |
| WP-04 | Revenue | P&L |
| WP-28 (new) | Trade receivables | BS |
| WP-05 | Inventories | BS |
| WP-29 (new) | Trade payables | BS |
| WP-30 (new) | Accruals | BS |
| WP-06 | Property, plant and equipment | BS |
| WP-31 (new) | Intangible assets | BS |
| WP-07 | Employee benefits expense | P&L |

- Each `fsli.FSLI` entry has `statement_type` (`P&L` / `BS`), exactly one lead schedule row, its own analytics, disclosure and narratives.
- Working Papers row hints show `P&L FSLI — Revenue` / `BS FSLI — Trade receivables`; the drawer header shows the same distinction.
- `WP_ORDER` places the nine FSLI workpapers together in the fieldwork block (…WP-03, WP-04, WP-28, WP-05, WP-29, WP-30, WP-06, WP-31, WP-07, WP-08…).
- Exceptions: EX-01 → WP-04 (Revenue), and WP-28 displays CJE-01 because `service.get_workpapers` derives exception refs from the CJE / RJE adjustments on the lead schedule; EX-02 / EX-03 → WP-29 (Trade payables); EX-04 / EX-05 → WP-06; EX-06 → WP-07; EX-07 → WP-08.
- ISA metadata: WP-28..WP-31 added to `WP_META`, `WP_NAMES`, `WP_STAGE`, `WP_ISA_REQUIREMENTS`, ISA catalogue links and IFRS mappings; each workpaper has ISA clause-level requirements and `Compliant - ISA references applied` (partial limitations where relevant).

### 2. Long-form analytical review narrative

- Every FSLI has four narrative paragraphs (about 430–500 words per FSLI, 4,100+ words across the nine FSLIs):
  1. **Balance and overall movement** — "X being USD … (2024: USD …) increased / decreased by USD …, or …%, …"; whether the movement is significant or slight.
  2. **Why the movement occurred** — explicit "is due to …" / "explained by …" drivers with amounts and supporting reconciliations.
  3. **Audit evidence and exceptions** — confirmations, invoice / count / payment testing, expert report, exceptions and adjustments.
  4. **Conclusion and implications** — audited position, unexplained variance conclusion, IFRS presentation / disclosure limitations.
- The web drawer renders the narrative first in `2 · Analytical review` (headings + justified paragraphs), followed by the `Analytical procedures summary` table.
- `Workpapers.xlsx` has a new sheet **Analytical Review Essays** (Workpaper file, FSLI, Statement type, Section, Narrative). Partner Review Pack §21 prints the narrative paragraphs before the procedures summary table.

### 3. Detailed work performed

- The five FSLI stages in `app/pipeline.py` now write **8–10 detailed procedures per FSLI workpaper** (10 for WP-03, WP-04, WP-28, WP-29, WP-06; 9 for WP-05, WP-31; 8 for WP-30; 10 for WP-07). Each procedure carries:
  - `name` — what was done;
  - `result` — specific population, selection, amounts and conclusion;
  - `evidence` — source files / records relied on (e.g. `bank_confirmation.txt`, `ar_confirmations.csv`, `fixed_asset_register.csv`, `management_expert_valuation_report.txt`);
  - `passed` and optional `status` (`Partial`, `Exception`, `Scope limitation`) so partial limitations are not shown as clean passes.
- The web drawer table now shows **Step | Procedure performed | Work performed and result | Evidence | Outcome**, with outcome badges ✓ Passed / ◐ Partial / ! Exception / scope limitation.
- `Workpapers.xlsx` Procedures sheet columns: Workpaper file | Step | Procedure performed | Work performed and result | Evidence | Outcome.

### 4. Programme and counts

- The 151 existing programme procedures were reassigned where needed: WP-04 Revenue (3), WP-28 Trade receivables (2, moved from old WP-04.3/4.4), WP-05 Inventories (2), WP-29 Trade payables (3, moved from old WP-05.1/3/4), WP-06 PPE (5). Four new procedures were added for the new FSLI workpapers: WP-30.1/30.2 (Accruals) and WP-31.1/31.2 (Intangible assets).
- Totals: **155 procedures = 109 passed · 39 exception noted · 2 scope limitation · 5 open for partner**, covering **31/31 workpapers**. WP-28.2 confirmation coverage corrected to USD 3,637,000 (86.6% of the balance).
- Risk register linked workpapers updated (R-01/R-02/R-03/R-04/R-06) so the 11-risk scorecard still closes 11/11 with 88 distinct evidence records.

## Consequences

- The Working Papers view shows 31 workpapers (9 independent FSLI workpapers + WP-08..WP-27). FSLI drawers are wider (940px) and include essay paragraphs plus detailed work tables; no page overflow in browser checks.
- `Workpapers.xlsx` has 12 sheets; Partner Review Pack §21 carries the full narrative; all 20 deliverables were regenerated and scanned for zero `WP-xx` / `EX-xx` codes.
- Tests remain 34 and pass; `test_22` now covers the nine FSLI workpapers, P&L/BS separation, Dr/Cr arithmetic, TB tie-outs, narrative length / content, ≥8 detailed procedures with evidence, the new workbook sheets and Review Pack §21.
- The live engagement #10 is reseeded in place (same engagement id) so the workspace, API and artifacts reflect the split.
