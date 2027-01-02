# ADR 0048 — v0.38.0：递延税（temporary_differences 数据集 + 可配置税率）（GOAL M2.3）

- 日期：2026-12-30
- 状态：Accepted
- 背景：`tasks/GOAL.md` M2.3 —— 合并 / 单体均无递延税明细；本版新增 `temporary_differences` 数据集，用 `settings.statutory_tax_rate` 计算 DTA / DTL / 净额并出具附注。

## 1. 数据集与解析
- `entry.DATASET_LABELS["temporary_differences"] = "Temporary differences"`；文件名关键词（temporary_difference / temporary difference / temp_diff / deferred_tax / tax_base 等）；表头检测（carrying / book_value + tax_base / tax base / tax value）；validate warning 列表；classifier fn_map + header 45 分。
- `_deferred_tax(tables, cfg)`：需 `settings.statutory_tax_rate`（未提供 → unavailable + reason）；列：description（description/item/account/name/particulars）、carrying_amount（carrying / book_value）、tax_base（tax_base / tax value）、可选 type（taxable / deductible，否则按 difference 符号判断）；非数值行跳过并计入 `skipped_rows`。
- 每行 difference = carrying − tax base；taxable → DTL = |diff| × rate；deductible → DTA = |diff| × rate；difference ≈ 0 → none。输出 `{available, file, rate_pct, items_count, items[], taxable_total, deductible_total, dta_total, dtl_total, net, skipped_rows, status: Net deferred tax liability / Net deferred tax asset / Nil, note}`。
- 边界：not a full IAS 12 computation（无未来应纳税所得额概率评估、无折现、无税损结转、无企业合并 / 外币影响）。

## 2. 集成
- result `deferred_tax`；summary `deferred_tax_available / dta / dtl / net`；Summary sheet 行；Substantive Tests sheet `Deferred tax on temporary differences` section（含逐项表）；available 时 notes 追加 `Deferred tax (temporary differences)` 附注（DTA / DTL / Net 三行 + skipped 明细）；memo 段；`/real` Other substantive tests 面板 `Deferred tax on temporary differences` 区块（kv + 逐项表）。

## 3. 验证
- 新场景 **Deferred Tax Detail Ltd**（TB Cash 100,000 / Share 100,000 + `Temporary_differences_2025.csv`：PPE 150,000/120,000 taxable；Warranty provision 20,000/0 deductible；Accrued expenses 5,000/5,000；Bad row abc/0）：
  - dataset 识别 temporary_differences；未设税率 → unavailable + reason；细览 summary deferred_tax_available False / net None；
  - POST statutory_tax_rate 20 → available True / rate 20.0 / items 3 / skipped 1 / taxable_total 30,000 / deductible_total 20,000 / DTA 4,000 / DTL 6,000 / net −2,000 / status Net deferred tax liability；items 三项；note 含 "Not a full IAS 12 computation"；
  - summary 4 键；notes 追加附注（三行）；notes.count 同步；Summary sheet 行 `-2000.0 / 4000.0 / 6000.0`；Substantive Tests 7 行断言；memo `Deferred tax (temporary differences, 20.0%): DTA 4,000.00; DTL 6,000.00; net -2,000.00 (Net deferred tax liability).`；30 sheets。
- engine 21→22（4 处 tests）；`ast.parse`、`node --check`、CJK/BOM、全量 39/39、live 冒烟；版本 **0.38.0 / `AAF/0.38`**；合成 #10 不变。

## 4. 下一步（GOAL）
- M2.4 公允价值调整 → M2.5 分步收购 / full goodwill → M2.6 联营 / 合营 + 内部交易抵销 → M3 附注。
