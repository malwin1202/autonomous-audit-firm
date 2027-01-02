# ADR 0051 — v0.41.0：联营 / 合营权益法 + 内部交易未实现利润抵销（GOAL M2.6）

- 日期：2026-12-30
- 状态：Accepted
- 背景：`tasks/GOAL.md` M2.6 —— 之前 group structure 中所有非 root 实体按子公司并表；无联营 / 合营权益法，也无自动内部交易未实现利润抵销。

## 1. 联营 / 合营权益法
- `group_structure` 新可选列：`interest_type`（associate / joint venture / jv / subsidiary，默认 subsidiary）、`investment_carrying_amount`（母公司对投资账面）。
- 实体循环：associate / joint venture 不并入 line-by-line 合并账户（不纳入 consolidated_accounts / entities / NCI）；计算 `share_of_profit = eff% × profit`；`goodwill = max(0, acquisition_cost − eff% × fv_net_assets)`；`equity_accounted_carrying = eff% × net_assets + goodwill`；记录 `associates_out`。
- 调整账户（在子公司收购抵销之后）：消耗母公司投资账户中名称含 associate / joint venture 的余额（最多 `parent_carrying_amount`；子公司抵销 helper 跳过名称含 associate / joint venture 的账户）；追加 `Equity-accounted investment in associate - <name>`（asset，Investments）+ `Share of profit of associates and joint ventures`（other_income）+（如有）`Equity method reserve`（equity，net = removed + share − carrying）；`equity_debit` 平衡使 SFP 维持平衡。
- 输出 `consolidation.associates = {available, count, entities[{entity, relationship, ownership_pct, effective_ownership_pct, functional_currency, closing_rate, average_rate, translated, file, net_assets, profit, share_of_profit, goodwill, equity_accounted_carrying, parent_carrying_amount, carrying_removed, equity_method_reserve, method}], total_share_of_profit, total_carrying, total_carrying_removed, note}`；`associate_count`；上年合并现金流匹配跳过 associates。
- 边界：shadow equity method；无减值测试 / 统一会计政策调整 / 稀释或分步权益法事件。

## 2. 内部交易未实现利润抵销
- 新数据集 `intercompany`（entry: label / 文件名关键词 intercompany / inter_company / intra_group / intragroup；表头 seller/vendor/from_entity + buyer/to_entity + inventory/unsold/margin/unrealised；validate 列表；classifier fn_map + header 45）。
- `_build_consolidation` 读取 intercompany 表：`unrealised_profit = 显式 unrealised_profit 或 inventory_unsold × gross_margin_pct%`；卖方 / 买方必须均属于集团（root / 合并子公司 / associate），否则跳过并记 notes；方向 downstream（卖方 root）/ upstream（卖方子公司 → buyer root）/ lateral；upstream 时 `nci_share = U × (100 − seller eff)%`。
- 抵销账户：`Unrealised profit in inventory - intercompany`（asset −U → Inventories 减少）+ `Cost of sales - unrealised intercompany profit`（cogs +U）；NCI 净资产总额与 NCI 利润份额各扣除 `nci_share_total`（upstream 时）。
- 输出 `consolidation.intercompany_eliminations = {available, rows, total_unrealised_profit, nci_share_of_upstream_elimination, items[{seller, buyer, item, inventory_unsold, gross_margin_pct, unrealised_profit, direction, nci_share}], note}`。

## 3. 集成与验证
- summary 新 3 键 `consolidation_associates_count / consolidation_associates_share_of_profit / consolidation_intercompany_unrealised_profit`；Summary sheet 2 行；Consolidation sheet 新增 `Associates and joint ventures (equity method)` 与 `Intercompany unrealised profit elimination` section；N-15 附注 2 行；memo 2 段；`/real` 合并面板表格 + note。
- 新场景 **Associates And Intercompany Group Ltd**：Parent AI Ltd TB（Investment in Associate A 40,000；Investment in Sub D 80,000；Share 120,000）+ Associate A TB（PPE 60,000 / Cash 40,000 / Share 70,000 / RE 20,000 / Revenue 50,000 / Opex 40,000）+ Sub D TB（Inventory 30,000 / Cash 50,000 / Share 80,000）+ Group_structure（Sub D 100% acq 80,000 FV 80,000；Associate A 40% acq 40,000 FV 90,000 carrying 40,000）+ Intercompany（Parent AI Ltd → Sub D Widgets unsold 10,000 margin 25%）：
  - associates：count 1；share_of_profit 4,000；goodwill 4,000；equity-accounted carrying 44,000；carrying removed 40,000；reserve 0；
  - intercompany：rows 1；unrealised profit 2,500；direction downstream；NCI share 0；
  - SFP assets 121,500 = equity 121,500：Investments 44,000；Inventories 27,500；Cash 50,000；Share 200,000 / Other reserves −80,000；NCI 0；owners 121,500；
  - P&L revenue 0 / other income 4,000 / cost of sales 2,500 / profit 1,500；all checks passed；summary / sheet / memo / N-15 / notes 断言。
- 既有场景保持通过（无 associates / intercompany 时 count 0、totals 0）。engine 24→25（4 处 tests）；`ast.parse`、`node --check`、CJK/BOM、全量 39/39、live 冒烟；版本 **0.41.0 / `AAF/0.41`**；30 sheets；合成 #10 不变。

## 4. 下一步（GOAL）
- M3 附注与完整 IFRS 披露（11 项，最大缺口）→ M4 实质性程序 → M5 抽样统计上限与自动调整 → M1/M7/M8/M9/M10。
