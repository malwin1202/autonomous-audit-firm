# ADR 0049 — v0.39.0：收购公允价值调整（PPE / 存货 uplift 及后续折旧 / 存货释放）（GOAL M2.4）

- 日期：2026-12-30
- 状态：Accepted
- 背景：`tasks/GOAL.md` M2.4 —— v0.36 商誉基于 FV net assets 但未把 FV uplift 过入合并 SFP，也无后续折旧 / 存货释放影响；本版在 `group_structure` 增加可选列 `fv_uplift_ppe` / `fv_uplift_inventory` / `fv_uplift_life_years` 并在 shadow 合并中过账。

## 1. 解析与计算
- `_parse_group_structure`：可选列 uplift_ppe / uplift_inventory / uplift_life（别名 ppe_uplift / inventory_uplift / remaining_useful_life / life_years）；正值保留，否则 None。
- 实体循环（仅非 root 且有 acquisition_cost 的实体）：`_incr_dep = fv_uplift_ppe / fv_uplift_life_years`（无 life 时为 0，note 提示未计折旧）；`_inv_release = fv_uplift_inventory`（假设当年售出 / 转入成本）。FV net assets：若上传 `fair_value_net_assets` 则用上传值；否则 = translated book net assets + PPE uplift + inventory uplift（basis 记为 `translated book net assets plus uploaded fair value uplifts used as fair value proxy`）。
- NCI：`nci_net_assets = (net_assets + uplifts − incr_dep − inv_release) × nci%`；`nci_profit = (profit − incr_dep − inv_release) × nci%`（使 NCI 与 FV 调整后的净资产 / 利润一致）。
- `_apply_acquisition_eliminations`（当前年 + 上年共用）为每个 posted 实体追加：
  - `Fair value uplift on property, plant and equipment`（asset，PPE）+
  - `Fair value uplift on inventory`（asset，Inventories）+
  - `Accumulated depreciation on fair value uplift (property, plant and equipment)`（asset 负项）+ `Incremental depreciation on fair value uplift`（depreciation 费用）
  - `Fair value uplift on inventory released to cost of sales`（asset 负项）+ `Cost of sales - fair value uplift on inventory`（cogs）
  - 平衡项 `Consolidation elimination reserve` 调整为 `equity_eliminated = credit − gw_signed − uplift_ppe − uplift_inventory`；资产 = 负债 + 权益保持平衡。
- 输出：`consolidation.fair_value_adjustments = {available, total_ppe_uplift, total_inventory_uplift, total_uplift, incremental_depreciation, inventory_release, entities[{entity, fv_uplift_ppe, fv_uplift_inventory, fv_uplift_life_years, incremental_depreciation, inventory_release}], note}`；`goodwill.entities` 增 fv_uplift_* / incremental_depreciation / inventory_release。
- 集成：summary 新增 `consolidation_fv_uplift_total / consolidation_fv_incremental_depreciation`；Summary sheet 2 行；Consolidation sheet `Fair value adjustments on acquisition` section（entity 表 + 合计）；N-15 附注行 `Fair value uplift on acquisition (PPE + inventory)`；memo 段；`/real` consolidation 面板提示；边界：不确认 uplifts 的递延税、不做其他 FV 调整、不是 PPA。

## 2. 验证
- 新场景 **Fair Value Uplift Group Ltd**：Parent FV Ltd TB（Investment in Sub FV 104,000 / Share 104,000）+ Sub FV TB（PPE 90,000 / Inventory 10,000 / Share 100,000）+ Group_structure（Sub FV 80% acq 104,000；uplift PPE 20,000 / inventory 5,000 / life 10）：
  - FV net assets 125,000；goodwill 4,000 posted；credit 104,000；equity_eliminated 75,000；basis 含 `fair value uplifts`；incremental depreciation 2,000；inventory release 5,000；
  - SFP assets 122,000 = equity 122,000（PPE 108,000；Intangible 4,000；Inventories 10,000；Share 204,000 / Other reserves −75,000）；NCI 23,600；owners 98,400；
  - P&L cost of sales 5,000；depreciation 2,000；profit −7,000；NCI profit −1,400；owners −5,600；all checks passed；
  - fair_value_adjustments 字段与 entities；summary 4 键；sheet 3 行 + Summary 2 行；memo 段；N-15 3 行；旧场景（Tiered Group）`fair_value_adjustments.available == False`、total_uplift 0。
- engine 22→23（4 处 tests）；`ast.parse`、`node --check`、CJK/BOM、全量 39/39、live 冒烟；版本 **0.39.0 / `AAF/0.39`**；30 sheets；合成 #10 不变。

## 3. 下一步（GOAL）
- M2.5 分步收购 / full goodwill → M2.6 联营 / 合营权益法 + 内部交易抵销 → M3 附注。
