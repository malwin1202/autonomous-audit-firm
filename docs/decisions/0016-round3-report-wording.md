# ADR 0016 — Round-3 report wording (v0.7.0, wording only)

- **日期**：2026-12-29
- **状态**：Accepted
- **基线**：`main` @ `8491cf3`（v0.7.0）；处理 `tasks/review_ticket_round3_v0.7.0_report_wording.md` 的 R3-1..R3-5。
- **范围**：仅措辞与列名/文档同步；不改任何金额、分类金额、意见类型（仍为 Qualified opinion (draft) / 不签字）或 IFRS/ISA 计数（IFRS 9 compliant / 7 primary exception / 1 consequential / 1 enhancement / 42 N/A / 1 NYE；ISA 13/14/1/5/6 N/A executed 39.4%）。

## 决定

- **R3-1**：报告 Basis 汇总段删除 payroll scope limitation 半句；现在以“The remaining uncorrected misstatements — the duplicate vendor payment and the unrecorded liability — have no profit effect but affect balance sheet captions (cash, trade payables and inventories).”结束。`scope_limitation`、WP-19 / WP-07、Review Pack §2、TCWG/Management Letter 记录保持不变；报告正文不再出现 "payroll occurrence" 或 "scope limitation"。
- **R3-2**：RJE-01 / RJE-02 的错报不再称为 "reclassification matters"；改为 uncorrected misstatements affecting balance sheet captions（no profit effect）。金额、Dr/Cr 与分类不变。
- **R3-3**：报告 IFRS 段重写为：
  > The draft financial statements also contain exceptions under IAS 2, IAS 16, IAS 24, IAS 38, IFRS 9, IFRS 15 and IFRS 16 in respect of mandatory recognition, measurement or disclosure requirements of IFRS Accounting Standards. These exceptions are among the matters described in the Basis for Qualified Opinion above. They also result in the financial statements not being prepared in accordance with IFRS Accounting Standards (IAS 1.16). The financial statements are not yet in full compliance with IFRS Accounting Standards.
  - 删除 "(see the IFRS compliance workpaper)" 与 best-practice enhancement 句；
  - 删除 "do not present fairly" 的无限定 adverse 式表述（保留 IAS 1.16 锚点并留在 qualified opinion 框架内）；
  - 删除 "primary exceptions" / "not counted as a separate primary exception" / "consequential non-compliance" 等内部计数口径；IFI 清单与 WP-22 仍保留内部计数。
  - Opinion 段 P005 未改。
- **R3-4**：`IFRS_Compliance_Checklist.xlsx`（Summary + IFRS Compliance）与 `docgen.py` 表格的列名由 `Disclosure gaps (no adjustment)` 改为 **`Other gaps (no adjustment quantified)`**；Summary 行同步；API 字段 `disclosure_gaps` 与数据结构不变（IFRS 9 ECL USD 4,200,000 计量例外仍在此列，列名不再暗示纯披露）。
- **R3-5**：README 的 `/api/engagements/{id}/ifrs` 描述更新为 total 61 / compliant 9 / exceptions 7 / consequential 1 / enhancements 1 / 42 N/A / 1 NYE / 18 in scope / 0 unmapped，`exception_refs` = EX-01..EX-05、EX-07；README 的 `ifrs.py` 目录行改为 compliant/exception/consequential/enhancement 与 adjustment_refs / disclosure_refs / disclosure_gaps；WP-22 evidence_count 说明更新为 6；docs/audit-methodology §4A.5 与 REPORT 描述同步；新增 ADR 0016。
- **测试**：`test_23` 增加断言：报告 DOCX/PDF 不含 "payroll occurrence" / "scope limitation" / "reclassification" / "workpaper" / "not counted as a separate" / "consequential non-compliance" / "do not present fairly" / "primary exception"；仍含 306,600、IAS 1.16、qualified opinion 例外措辞。测试仍 38 项。

## 当前报告措辞（最终）

- Basis 量化：EX-01 180,000 + EX-04 123,000（净）+ EX-05 3,600 = 306,600；EX-07 披露遗漏 0 利润影响（仅定性）；其余无利润影响的资产负债表错报（duplicate vendor payment / unrecorded liability）affect balance sheet captions；EX-06 range limitation 不写进 Basis，只在 scope_limitation / 底稿 / TCWG。
- IFRS 段只列 7 个 primary exception 准则，不提内部底稿、不提 enhancement、不提内部计数口径；IAS 1.16 与 not yet in full compliance 保留。
