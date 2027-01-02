# Round 3 review ticket — v0.7.0 report wording (commit 8491cf3)

Reviewer: DSH (independent review pass). Scope: **wording only** — do not change any number, classification amount, or the opinion type (still qualified, draft, never signed).
Baseline verified by DSH on the regenerated artifacts of 2026-12-29 22:51 (engagement #10): 38/38 unittest OK in 42s; `/api/health` = 0.7.0; live `/api/engagements/10/ifrs` summary = 9 compliant / 7 exception / 1 consequential / 1 enhancement / 42 N.A. / 1 NYE / 18 in scope.

## Second-round items confirmed CLOSED (for the record)

- P1-1 closed: Basis narrative now describes 180,000 + 123,000 (net) + 3,600 = **306,600**, which equals the aggregate in the register and the Evaluation workpaper. EX-05 = `Below performance materiality — accumulated`. Dormant branch directions corrected. IFRS 9 conclusion text matches the gap.
- P1-2 closed: EX-06 is only in `scope_limitation.possible_misstatement`; register profit_overstatement = 0 and class = `Scope limitation — possible misstatement (not quantified)`; IAS 19 = Compliant with scope limitation; no "Operating expenses are overstated by USD 12,000" / "12,000 gross" text in the report.
- P1-3 closed: IFRS counts 9 / 7 primary / 1 consequential (IAS 1) / 1 enhancement / 42 N.A. / 1 NYE; report IFRS paragraph lists 7 primary standards and no longer lists IAS 19; IAS 1 is counted once under consequential.
- P2 closed: ISA 701 requirement no longer says "Refer to the related workpapers"; ISA 540/510/710/450 wording updated; ISA Summary shows "Addressed (incl. simulated, partial & considered) 33/33 (100%)" next to "Executed rate — performed only 39.4% (13/33)"; IFRS exception refs split into adjustment refs / disclosure-only refs / disclosure gaps; related-party "effect on the aggregate" removed.

What remains are four wording / documentation residuals that I noticed while reading the regenerated documents end to end.

## R3-1 [P2] The report's Basis paragraph still mentions the payroll scope limitation, which contradicts the ISA 705 workpaper and the docs

- Evidence: `Audit_Report_Draft.docx` paragraph P012 (from `app/reporting.py:240-249`): "...The remaining exceptions are reclassification matters with no profit effect (duplicate vendor payment and unrecorded liability) or a possible misstatement arising from a non-material scope limitation (payroll occurrence), which is reported to those charged with governance."
- Contradiction: `ISA_Compliance_Matrix.xlsx` → ISA Map → ISA 705 → How addressed says the payroll scope limitation "...is assessed as not material and not pervasive, so no modification is made for scope and **it is not included in the Basis**; the reasoning is recorded in NPIL - Uncorrected misstatements and evaluation 2026/NPIL - Employee benefits expense 2026 and reported to those charged with governance." `memory/facts.md:119` and `README.md` also state "Basis 不写 / 不进 Basis".
- Why it matters: the Basis for Qualified Opinion section should describe only the matters that give rise to the modification (ISA 705.20). A non-material, non-pervasive scope limitation that does not modify the opinion belongs in the TCWG communication and the workpapers, not in the auditor's report. As drafted the report and the workpaper disagree and a reviewer can cite either one against the other.
- Suggested fix: delete the payroll half-sentence from P012 and end the paragraph at "(duplicate vendor payment and unrecorded liability)." Keep the `scope_limitation` record, the WP-19 / WP-07 entries, the Review Pack §2 and the TCWG letter unchanged. After this, `memory/facts.md` and ISA 705 are true as written.
- Test: extend `test_23` with assertions that the report text contains neither "payroll occurrence" nor "scope limitation" (and still contains the 306,600 total).

## R3-2 [P2] Two balance-sheet misstatements are called "reclassification matters"

- Evidence: same P012 sentence: "The remaining exceptions are reclassification matters with no profit effect (duplicate vendor payment and unrecorded liability)".
- Facts: RJE-01 duplicate vendor payment USD 120,000 → cash understated and trade payables understated (Dr Cash / Cr Trade payables); RJE-02 unrecorded liability USD 85,000 → inventories understated and trade payables understated (Dr Inventories / Cr Trade payables). Both are recognition / measurement errors in assets and liabilities, not reclassifications between captions. "No profit effect" is correct; "reclassification" is not.
- Suggested fix: e.g. "The remaining uncorrected misstatements — the duplicate vendor payment and the unrecorded liability — have no profit effect but affect balance sheet captions." (or simply "are misstatements of asset and liability captions with no profit effect"). Keep amounts, Dr/Cr and the classification of both rows unchanged.

## R3-3 [P2] IFRS paragraph in the report (P013, `app/reporting.py:253-262`) — three wording issues

Current text: "The draft financial statements also contain primary exceptions under IAS 2, IAS 16, IAS 24, IAS 38, IFRS 9, IFRS 15, IFRS 16 in respect of mandatory recognition, measurement or disclosure requirements of IFRS Accounting Standards, with 1 further best-practice enhancement identified (see the IFRS compliance workpaper). As a consequence of these exceptions, the financial statements do not present fairly and are not prepared in accordance with IFRS Accounting Standards (IAS 1.16 consequential non-compliance, not counted as a separate primary exception). The financial statements are not yet in full compliance with IFRS Accounting Standards."

(a) **Internal workpaper reference in the auditor's report.** "(see the IFRS compliance workpaper)" — an auditor's report refers the reader to the financial statements and their notes, never to the auditor's own workpapers. This is the same class of issue as the earlier ISA 701 "Refer to the related workpapers". Delete the parenthetical (and if you want to keep the enhancement sentence, end it at "identified."). This sentence is inherited from v0.7.0 and I missed it in round 2; noting it here honestly.
(b) **Flat "do not present fairly" sits badly with the qualified opinion.** P005 says "except for the effects of the matters described …, the accompanying financial statements present fairly, in all material respects, … in accordance with IFRS Accounting Standards." P013 then says, without qualification, "the financial statements do not present fairly and are not prepared in accordance with IFRS Accounting Standards". That is the tone of an adverse conclusion and a careful reader will ask which paragraph expresses the auditor's opinion. Reword P013 so that it stays inside the qualified-opinion frame — e.g. "These matters represent departures from mandatory recognition, measurement or disclosure requirements of IFRS Accounting Standards (see note X)." or "Except for those matters, the financial statements present fairly …; those departures mean the draft statements are not yet in full compliance with IFRS Accounting Standards." Do not change P005 or the opinion type.
(c) **Internal counting taxonomy in the report.** "(IAS 1.16 consequential non-compliance, not counted as a separate primary exception)" and the label "primary exceptions" are internal checklist categories. Keep the words "IAS 1.16" if you want the presentation requirement anchored, but drop the counting explanation ("not counted as a separate primary exception") from the report; that belongs in the IFRS checklist / WP-22 / ADR. Suggested replacement for the closing: "These exceptions also result in the financial statements not being prepared in accordance with IFRS Accounting Standards (IAS 1.16). The financial statements are not yet in full compliance with IFRS Accounting Standards." — phrased consistently with the qualified opinion.
- Test: `test_23` — the report text must not contain "workpaper", "not counted as a separate", "consequential non-compliance" (internal wording); it may contain "IAS 1.16". Check the PDF too (it is rendered from the same text).
- Out of scope of this ticket: whether IAS 36 enhancement should be mentioned in the auditor's report at all — optional, deleting the enhancement sentence is acceptable.

## R3-4 [P3, optional] IFRS 9 ECL sits in the "Disclosure gaps (no adjustment)" column

- `IFRS_Compliance_Checklist.xlsx` → IFRS Compliance → IFRS 9: the ECL item "No ECL loss allowance recognised for trade receivables of USD 4,200,000 and no ECL methodology documented (IFRS 9.5.5 / 7.2) — no adjustment" is a recognition / measurement exception, not a disclosure gap. The column header "Disclosure gaps (no adjustment)" makes a reader think it is only a missing note. It was my round-2 suggestion to put it in this column, so this is a refinement, not a regression.
- Suggested minimal fix: keep the column and data structure (no export breakage) but rename the header to "Other gaps (no adjustment quantified)" or add a short note in the Summary that this column includes measurement exceptions for which no adjustment could be quantified. If you do rename, sync the exports, the docgen table and the docs.
- Low priority — can be deferred if time matters.

## R3-5 [P3] README stale number

- `README.md:479` still documents the API `/api/engagements/{id}/ifrs` as "summary (total 61 / compliant 8 / exceptions 9 / enhancements 1 …)". Live API now returns compliant 9, exception 7 (alias exceptions 7), consequential 1, enhancement 1. Update that line (and check `README.md:404` "例外映射 EX-01..EX-07" and any other "8 compliant / 9 exception" occurrences) so the docs match the build. `docs/decisions/0014…` already carries the supersession note — leave historical ADRs as they are.

## Acceptance checklist for round 3

- [ ] P012 no longer mentions payroll / scope limitation in the Basis; ends with the duplicate payment & unrecorded liability clause.
- [ ] P012 no longer calls RJE-01 / RJE-02 "reclassification matters".
- [ ] P013 no longer contains "see the IFRS compliance workpaper", "not counted as a separate primary exception", or a flat unqualified "do not present fairly".
- [ ] Opinion paragraph P005 unchanged; still qualified due to misstatement; report still says draft, synthetic, not signed.
- [ ] Numbers unchanged: aggregate 306,600 = 180,000 + 123,000 + 3,600; net assets 101,600; liabilities 205,000; materiality 180,000 / 135,000 / 9,000; IFRS counts 9 / 7 / 1 / 1 / 42 / 1; ISA 13/14/1/5/6.
- [ ] `unittest` 38/38 (or more); live #10 regenerated (docx + pdf); handoff note appended.
