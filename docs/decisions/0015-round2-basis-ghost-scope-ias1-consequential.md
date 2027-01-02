# ADR 0015 — Round-2 review fixes: Basis ties to aggregate, ghost employee as scope limitation, IAS 1 consequential (v0.7.0)

- **日期**：2026-12-29
- **状态**：Accepted
- **基线**：`main` @ `b9d43e7`（v0.7.0）；处理 `tasks/review_ticket_round2_v0.7.0_isa_ifrs.md` 的 P1-1 / P1-2 / P1-3 与 P2 措辞校准。
- **底线**：金额不变（306,600 = 180,000 + 123,000 + 3,600；net assets 101,600；liabilities 205,000；materiality 180,000/135,000/9,000）；仍为 61 项 IFRS/IFRIC/SIC 与 39 项 ISA；系统永不签字；English-only；无新依赖。

## 背景

第二轮审阅发现「数字本身没错，但同一件事在报告正文 / 登记表 / ISA 矩阵 / IFRS 清单中说法不一致」：Basis 只写 180,000 + 123,000 = 303,000 而汇总 306,600（漏 EX-05 3,600，且 EX-05 仍标 Clearly trivial）；幽灵员工在 Basis 被写成已确认费用虚增 12,000，但登记表 profit 影响为 0、ISA 705 当作非重大范围受限；IAS 1 被列为独立的 primary exception 但无任何独立 exception ref；以及若干措辞/指标问题。

## 决定

### P1-1 — EX-05 保留在汇总（方案 A，数字不动）

- `app/pipeline.py`：EX-05（depreciation_miscalculation，USD 3,600）的 `materiality_class` 由 `Clearly trivial` 改为 **`Below performance materiality — accumulated`**；理由：它与其他错报同属 PPE/折旧领域，与 EX-04 是同一折旧总体的已知错报，按 ISA 450 累计评估（不再矛盾地既称 clearly trivial 又计入 aggregate）。
- `app/reporting.py`：`material_exceptions` 过滤条件放宽为 `amount >= performance` OR related-party OR `materiality_class == "Below performance materiality — accumulated"`（且排除 ghost_employee）。
- Basis 现在叙述 EX-01 180,000、EX-04 净 123,000、EX-05 3,600（合计 **306,600**，与汇总一致）、EX-07 60,000（披露遗漏、无利润影响、仅定性意义）；汇总段明确 "The quantified matters described above total USD 306,600 of profit overstatement"；EX-02/EX-03 为无利润影响的重分类。
- 休眠 narrative 方向修正：duplicate_payment → `understates cash and understates trade payables`；depreciation_miscalculation → `Depreciation expense is understated and accumulated depreciation is understated`。`test_23` 对全部 7 个分支加方向/措辞断言。
- WP-19 / ISA 450 / program 程序与结论同步；WP-19 仍以 306,600 汇总。

### P1-2 — 幽灵员工（EX-06）统一为范围受限 possible misstatement

- `app/pipeline.py`：EX-06 的 `materiality_class` 改为 `Scope limitation — possible misstatement (not quantified)`；`fs_impact.profit = 0` 不变（不进 aggregate）。
- `app/reporting.py`：ghost_employee 不再进入 Basis 的量化叙述（`_basis_narrative` 分支改为 "Payroll occurrence testing was limited... possible misstatement of USD 12,000 gross (USD 9,600 net), not a confirmed misstatement... not material and not pervasive, no modification for scope"）；汇总段不再称 "payroll matter ... qualitatively significant"；`scope_limitation` 新增 `possible_misstatement` 文本，写入 WP-19 程序 / WP-07 / Review Pack §2，并向 TCWG 报告。报告 Opinion 仍只由汇总错报 306,600 > 180,000 触发 qualified。
- **IFRS IAS 19**：由 `exception` 改回 **`compliant` with scope limitation**（exception_refs 清空；limitation 明确 payroll ledger 缺失、possible misstatement USD 12,000 gross / 9,600 net、非重大且不广泛、不修改意见）；WP-22 的 IAS 19 程序 outcome 为 ✓ Compliant。IAS 19 不再是 IFRS exception；报告 IFRS 段与 IFRS summary 不再列 IAS 19。
- 同步措辞：`app/fsli.py`、`app/fsli_procedures.py`、`app/programme.py`、`app/isa.py`（ISA 705 明确 Basis 只含 306,600 三项，scope 不在 Basis）、`app/ifrs.py`、`app/pipeline.py`（WP-07 结论）、`docs/isa-mapping.md`（重生成）、docs/README/AGENTS/memory。
- 不改数字：aggregate 仍 306,600；ghost 不纳入汇总；不采用"确认虚增→297,000"的备选。

### P1-3 — IAS 1 重新定性为 consequential，不再作为 primary exception

- `app/ifrs.py`：新增状态 **`consequential`**（label：`Consequential — presentation not fairly stated due to primary exceptions (IAS 1.16)`）；IAS 1 的 status 改为 `consequential`（`consequential: True`、`exception_refs: []`），明确 "own presentation requirements substantially presented; IAS 1.16 not met solely as a consequence of primary exceptions; not counted as a separate primary exception"。
- Summary 分开计数：`compliant 9` · `exception (primary) 7`（IAS 2, IAS 16, IAS 24, IAS 38, IFRS 9, IFRS 15, IFRS 16；refs EX-01..EX-05, EX-07）· `consequential 1`（IAS 1，`consequential_standards: ["IAS 1"]`）· `enhancement 1`（IAS 36）· `not_applicable 42` · `not_yet_effective 1` · `in_scope 18` · `unmapped 0`；`exception_standards` 仅 7 个 primary，`consequential` 单独字段；conclusion / opinion_impact / boundary_note 同步。
- 报告 IFRS 段：只列 7 个 primary exception 标准，并写 "As a consequence of these exceptions, the financial statements do not present fairly and are not prepared in accordance with IFRS Accounting Standards (IAS 1.16 consequential non-compliance, not counted as a separate primary exception)."
- `statement_map`、`IFRS_Compliance_Checklist.xlsx`（Summary / IFRS Compliance / Statement Map / Exceptions & Enhancements）、`docgen.py` 表格、`web/app.js` pill、`service.overview.stats`（新增 `ifrs_consequential`）同步。

### P2 措辞 / 指标校准

1. **ISA 701**：requirements 改为 "Describe why the matter was of most significance and how it was addressed in the audit; refer to the related financial statement disclosures where relevant"（去除 "Refer to the related workpapers"）；limitation 补 "voluntary KAM presentation for a non-listed synthetic entity (ISA 701 is mandatory only for listed entities)"。
2. **Addressed rate**：`ISA_Compliance_Matrix.xlsx` Summary 改为 **"Addressed (incl. simulated, partial & considered) 33/33 (100%)"** 并并列 **"Executed rate — performed only (applicable standards) 39.4% (13/33)"**；`overview.stats` 新增 `isa_executed_rate`；页面 ISA 卡显示 executed 13/33 (39%)；文档不再单独引用 100%。
3. **ISA 540**：performed/limitation 改为明确 ECL：折旧、租赁、递延税估计已复核；**无 ECL 准备也无 ECL 模型（USD 4,200,000 应收）— 见 IFRS 9 exception**；ISA 540 coverage partial。
4. **Related party**：EX-07 叙述删除 "its effect on the aggregate…"，只保留 "solely because of its qualitative significance"（无利润影响）。
5. **ISA 510 / 710**：两行均补 "2024 comparative cash flow and equity movements are derived in Note 19 (no 2023 source records); the articulation checks confirm internal consistency only."；limitation 同步。
6. **例外引用分列**：每条 IFRS 项目新增 `adjustment_refs`（金额调整）、`disclosure_refs`（仅披露例外，如 EX-07）、`disclosure_gaps`（无对应调整的披露缺口：IAS 2 cost formula、IAS 24 Aurora 60,000、IAS 38 useful life、IFRS 9 ECL 4,200,000、IFRS 15 disaggregation、IFRS 16 ROU/IBR）；`exception_refs` 保留为合并列表供 overview 使用；IFRS 清单导出新增 **Adjustment refs (CJE/RJE) / Disclosure-only refs / Other gaps (no adjustment quantified)** 三列。IFRS 7 在 conclusion 中写明：nil 损失准备的披露已呈现，ECL 缺失属 IFRS 9 计量例外，故 IFRS 7 compliant。
7. **ISA 701** limitation 补非上市实体自愿适用说明。
8. **EX-06 登记表**：`materiality_class = Scope limitation — possible misstatement (not quantified)`；UI/README 的豁免声明与表同步。

## 当前口径（唯一一套）

- **Basis 量化错报**：EX-01 180,000 + EX-04 123,000（net）+ EX-05 3,600 = **306,600**；EX-07 披露遗漏 0 利润影响（定性）。
- **EX-06**：possible misstatement 12,000 gross / 9,600 net，scope limitation，非重大且不广泛 → 不修改意见、不进汇总、不进 Basis；WP-19/WP-07 与 TCWG 沟通记录。
- **IFRS**：61 项 → **9 compliant / 7 primary exception / 1 consequential (IAS 1) / 1 enhancement (IAS 36) / 42 N/A / 1 NYE**；18 in scope；0 unmapped；exception refs = EX-01..EX-05, EX-07；disclosure gaps ≥ 6。
- **ISA**：39 mapped / 0 unmapped；13 performed / 14 simulated / 1 considered / 5 partial / 0 not performed / 6 N/A；executed rate 39.4%（13/33）vs addressed（incl. simulated/partial/considered）33/33。
- **测试**：仍 38 项（`test_23` 扩展方向/范围受限断言，`test_20/25` 覆盖新分类与披露缺口列），38/38 通过。

## 未变 / 仍然诚实

- 汇总错报、net assets 101,600、liabilities 205,000、materiality 不变；2024 比较推导假设见 Note 19；ISA/IFRS 仍为合成数据演示，不是审计意见或合规认证；M5 仍未做。
