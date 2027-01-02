# ADR 0086 — v1.8.0：租赁 ROU 资产首年折旧（直线法）+ 期末账面价值 + 首年总租赁费用

## 决策

- `_rou_split`（engine 51）在原有 ROU 资产 = 租赁付款现值、首年利息 = 期初租赁负债 × 折现率、首年本金 = 付款 − 利息的基础上增加：
  - 每个租约 `year1_depreciation = PV / term_years`（直线法、残值 0，`term_years` 缺失时不计并保持原行为）；
  - 合计 `rou_depreciation_year1`、`rou_nbv_end_year1 = ROU 资产 − 首年折旧`、`year1_total_lease_charge = 首年利息 + 首年折旧`；rows 增加 `term_years` / `year1_depreciation`；
  - note 更新并明确：无初始直接费用、激励、复原成本、重估、修改、减值；首年总租赁费用仅为利息 + 折旧的简化口径（非 IFRS 16.53 到期分析/费用披露的完整替代）。
- `summary` 新增 `rou_depreciation_year1`；Summary sheet 增加一行；`/real` ROU 面板增加首年折旧 / 期末 ROU NBV / 首年总租赁费用 kv 及 Term / Year-1 depreciation 列。
- 测试 50 → 51（`test_19_rou_depreciation_v1_8`：两租约 PV 24,000/4 年 + 10,000/2 年 → ROU 34,000、利息 1,700、本金 13,300、折旧 11,000、期末 NBV 23,000、首年总费用 12,700）；版本 1.8.0 / `AAF/1.8`。

## 边界

- 简化 IFRS 16 示例计算，不含初始直接费用/激励/复原成本、重估、修改、减值、税影响；仍需人工复核。按 ISA 合理保证口径，未发现已知技术性错误；合成 #10 不变。
