# ADR 0009 — FSLI workpaper structure, partner name and UI consistency

- Date: 2026-12-29
- Status: Accepted (lead schedule Debit/Credit split updated by ADR 0010)
- Related: ADR 0008, README, `app/fsli.py`, `app/docgen.py`, `app/exports.py`, `web/app.js`

## Context

The partner asked for four things after reviewing the v0.5.0 demo:

1. Financial statement line item (FSLI) workpapers must follow the working-paper order used in practice:
   **lead schedule → analytical review → disclosure and presentation → detailed work done**.
   The lead schedule must show **unaudited figure, audit adjustments, audited figure, prior year and variance**.
2. The engagement partner is **Malwin T'ng Ming Wei** (initial: Malwin), not a placeholder name. The ghost employee remains J. Doe.
3. Cross-references in the workspace (`WP-xx`, exceptions, PBC, controls, risks, reviewer notes) should be clickable.
4. The workspace must be consistent: AI agents are shown as `<cycle> Agent`, adjustments are shown as `CJE-xx` (client journal entry, persuaded by the auditor), `AJE-xx` (auditor journal entry — rare), `RJE-xx` (reclassification, statement of financial position to statement of financial position, no retained earnings effect), no `EX-xx` or `WP-xx` codes in visible text, and downloads must work reliably (one-click ZIP + single-file downloads in a new tab).

## Decision

- Add `app/fsli.py` with the FSLI structure for five workpapers: WP-03 Cash and cash equivalents, WP-04 Revenue and trade receivables, WP-05 Inventories, trade payables and accruals, WP-06 Property, plant and equipment and intangibles, WP-07 Employee benefits expense.
- Each FSLI structure contains `fsli`, `statement`, `basis`, `lead`, `analytics`, `disclosure`. Lead rows are computed as `audited = unaudited + adjustments`, `variance = audited - prior` and `variance_pct`, with a `validate()` arithmetic check used by the tests. Adjustments use `CJE-xx` / `RJE-xx` references only.
- Unaudited figures tie to the draft statements / trial balance (cash 2,335,000; revenue 18,000,000; trade receivables 4,200,000; inventories 2,015,000; trade payables 1,850,000; accruals 800,000; PPE 3,058,275; intangibles 500,000). Employee benefits is payroll register gross 1,008,000 (a component of operating expenses; prior year not separately presented, shown as —).
- `service.get_workpapers` attaches `fsli` to each workpaper (None for non-FSLI workpapers), so the API, the web drawer and the exports share one source of truth.
- Web drawer: FSLI workpapers render, in order, **1 · Lead schedule**, **2 · Analytical review**, **3 · Disclosure and presentation**, **4 · Detailed work performed**, then conclusion/objective/reviewer note/metadata. The drawer widens to 940px for FSLI workpapers. Adjustment chips are clickable and open the related misstatement drawer.
- `Workpapers.xlsx` adds three sheets: **FSLI Lead Schedules**, **Analytical Review**, **Disclosure & Presentation**. Partner Review Pack adds **21. FSLI Workpapers — Lead Schedules, Analytical Review and Disclosure**.
- Partner defaults are **Malwin T'ng Ming Wei** in pipeline, CLI, MCP, web UI and the design preview. Ghost employee EMP-999 stays J. Doe.
- Cross-reference tokens in the UI are rendered as links: workpaper codes become the full client/year file name (opening the workpaper), exceptions open the adjustment drawer under `CJE-01–05 / RJE-01–02` labels, PBC/controls/risks open their drawers, reviewer notes jump to the Partner Review row.
- AI role labels in API, exports and UI are agent names (for example Revenue & Receivables Agent, PPE & Depreciation Agent, Independent Review Agent).
- Downloads: `GET /api/engagements/{id}/artifacts.zip` and a prominent "Download all (ZIP)" button; single-file download links open in a new tab so browsers do not block consecutive downloads.
- The UI never displays `WP-xx` codes; the internal index remains in the backend only.

## Consequences

- Arithmetic and tie-out checks are enforced by `test_22_fsli_workpapers_lead_schedule_analytical_disclosure`; the suite has 35 tests at v0.6.0 (38 tests at v0.7.0, see ADR 0014) (v0.6.0; see ADR 0012).
- The draft statements do not reflect the adjustments; the lead schedule makes the bridge from unaudited to audited explicit and labels all adjustments as proposed CJE/RJE.
- The live engagement #10 is reseeded in place (same engagement id) so the database, API and all 20 artifacts reflect the new structure.
