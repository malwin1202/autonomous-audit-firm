# ADR 0057 — v0.47.0：折旧方法扩展（直线 / 余额递减 / 工作量法）（GOAL M4.2）

- `_depreciation_recalc` 支持 PPE register 的 `method` 列：直线法 (cost − residual)/life；余额递减 reducing balance：opening NBV（未提供时用 cost）× rate%（rate 列 `rate_pct` / `depreciation_rate`，未提供时 2/life 双倍余额递减），上限为 opening base − residual；工作量法 units of production：(cost − residual) × units_this_year / total_units（缺 units 列计入 unsupported_method_rows）。
- 识别列新增 ratecol / nbvcol / unitscol / totunitscol（dcol 排除 rate / units 列）；资产输出新增 `calculation_basis`、`rate_pct`、`opening_nbv`、`units_this_year`、`total_units`；note 更新。
- 验证：新 Depreciation Methods Ltd（TB depreciation 30,000；register Asset A 100,000/10y SL 10,000；Asset B 80,000 opening NBV 80,000 × 25% = 20,000 recorded 12,000；Asset C 20,000 × 300/1,000 = 6,000）→ expected 36,000 / difference 6,000 / status Difference / register reported 28,000 / register diff 8,000 / unsupported 0 / DEP-RECALC candidate 6,000 High。既有直线法场景不变。
- engine 30→31；39/39 tests；live 0.47.0；版本 **0.47.0 / `AAF/0.47`**；30 sheets；合成 #10 不变；GOAL M4.2 打勾（21/47）。
