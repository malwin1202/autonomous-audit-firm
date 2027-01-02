# ADR 0050 — v0.40.0：full goodwill（NCI 按公允价值）+ 分步收购（原持有权益重新计量）（GOAL M2.5）

- 日期：2026-12-30
- 状态：Accepted
- 背景：`tasks/GOAL.md` M2.5 —— 之前仅 partial goodwill（NCI 按可辨认净资产份额）且不支持分步收购。本版在 `group_structure` 扩展可选列：`goodwill_method`（partial / full）、`nci_fair_value`、`pre_ownership_pct`、`pre_investment_carrying_amount`、`pre_investment_fair_value`。

## 1. 解析
- `_parse_group_structure`：`ocol` 排除 pre_/previous/prior 列；`fvcol` 限定为含 net assets 的 fair value 列（避免误匹配 nci_fair_value / pre_investment_fair_value）；新增可选列解析并写入结构行：`goodwill_method`（默认 partial；含 full → full）、`nci_fair_value`、`pre_ownership_pct`、`pre_investment_carrying_amount`、`pre_investment_fair_value`。

## 2. 商誉 / NCI / 分步收购
- 商誉：
  - partial：`consideration + pre_fv − eff% × FV net assets`；
  - full：`consideration + pre_fv + NCI_fv − 100% × FV net assets`，其中 NCI_fv = 上传的 `nci_fair_value`，未上传时按 NCI 份额 × FV net assets 代理；
  - `nci_goodwill_share = NCI_fv − NCI% × FV net assets`（full 时归入 NCI 列报：`nci_na += nci_goodwill_share`）；full 时 `nci_fair_value_used` 记录使用的 NCI 公允价值。
- 分步收购：`pre_fv` 默认 = `pre_carry`；`remeasurement_gain_loss = pre_fv − pre_carry`（正数 → other income 利得；负数 → expense 损失）。
- 合并抵销（`_apply_acquisition_eliminations`，当年与上年共用）：
  - 需抵销的投资额 `credit_need = acquisition_cost + pre_investment_carrying_amount`（母公司投资账面 = 原持有 + 新增对价）；
  - 平衡项 `equity_debit = credit − gw_signed + remeasurement − PPE uplift − inventory uplift`；
  - 追加 P&L 账户 `Gain on remeasurement of previously held interest`（other_income）或 `Loss on remeasurement of previously held interest`（expense）；
  - entry 增 `goodwill_method / nci_fair_value_used / nci_goodwill_share / pre_investment_carrying_amount / pre_investment_fair_value / remeasurement_gain_loss`，helper 增 totals `remeasurement_gain_loss_total / full_goodwill_nci_share_total`。
- 输出：`goodwill` 增 `remeasurement_gain_loss_total / full_goodwill_nci_share_total`，note 说明 partial / full / step；basis 附 `; full goodwill - NCI fair value uploaded|proxied...` 与 `; step acquisition: previously held X% remeasured from carrying ... to fair value ... (gain/(loss) ...)`。
- 集成：summary 增 `consolidation_remeasurement_gain_loss / consolidation_goodwill_nci_share`；Summary sheet 2 行；Consolidation sheet 新增 `Full goodwill / step acquisition detail` 表 + totals；N-15 附注（label 动态 full / partial，+ NCI goodwill share 行 + remeasurement 行）；memo 段 `Goodwill measurement: method(s) ...; NCI goodwill share (full goodwill) ...; remeasurement gain/(loss) ...`；`/real` 合并面板提示。

## 3. 验证
- 新场景 **Step Acquisition Group Ltd**：Parent S Ltd TB（Investment in Sub S 100,000 / Share 100,000）+ Sub S TB（PPE 80,000 / Inventory 20,000 / Share 100,000）+ Group_structure（Sub S ownership 80% / acq 60,000 / FV net assets 100,000 / full / nci_fair_value 28,000 / pre 30% / pre carrying 40,000 / pre fair value 45,000）：
  - credit_need 100,000；goodwill full = 60,000 + 45,000 + 28,000 − 100,000 = 33,000 posted；NCI goodwill share 8,000；remeasurement +5,000；equity eliminated = 100,000 − 33,000 + 5,000 = 72,000；
  - SFP assets 133,000 = liabilities 0 + equity 133,000 balanced；PPE 80,000 / Intangible 33,000 / Inventories 20,000；Share 200,000 / Other reserves −72,000；NCI 28,000；owners 105,000；
  - P&L other income 5,000 / profit 5,000 / NCI profit 0 / owners 5,000；all checks passed；
  - basis 含 `full goodwill - NCI fair value uploaded` 与 step 文案；entry 字段；summary 4 键；sheet 3 行 + Summary 2 行；memo 段；N-15 4 行（含 `Goodwill on acquisition (posted in consolidated SFP, full goodwill basis)`）。
  - 既有 partial 场景（Tiered Group）`consolidation_remeasurement_gain_loss == 0`、`consolidation_goodwill_nci_share == 0`，全部旧断言保持通过。
- engine 23→24（4 处 tests）；`ast.parse`、`node --check`、CJK/BOM、全量 39/39、live 冒烟；版本 **0.40.0 / `AAF/0.40`**；30 sheets；合成 #10 不变。

## 4. 下一步（GOAL）
- M2.6 联营 / 合营权益法 + 内部交易抵销 → M3 附注（完整披露）→ M4 实质性程序 → 其余。
