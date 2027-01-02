# ADR 0053 — v0.43.0：重大判断与会计估计结构化附注（GOAL M3.2）

- 日期：2026-12-30
- 状态：Accepted
- 背景：`tasks/GOAL.md` M3.2 —— 之前没有 IAS 1.122 / 1.125 式的重大判断与估计结构化附注；本版由确定性分析自动汇总可用估计 / 判断，并允许 `settings.judgements_estimates` 追加管理层输入项，不可推导领域明确列示。

## 1. `_judgements_and_estimates(...)` 与设置
- 输入：materiality / ecl_indication / inventory_nrv / depreciation_recalc / lease_recalc / deferred_tax / revenue_cutoff / going_concern / consolidation / subsequent_events / cfg。
- 自动条目（area, category = judgement / estimate, description, basis, amount, source = deterministic analytics）：Materiality（overall）；ECL allowance；Inventory NRV write-down；Depreciation useful lives；Lease discount rates / terms；Deferred tax；Revenue recognition timing & cut-off；Going concern assessment；Goodwill and fair value on acquisition（若有 goodwill / FV）；Subsequent events assessment（若有 significant mentions）。
- `settings.judgements_estimates`（DEFAULT []）：list of objects `{area, description, basis?, amount?}`；area ≤ 500、description ≤ 2000、basis ≤ 2000、amount 数值；非 list / 非 dict / 缺 area 或 description / 超长 / 非数值 / 超 50 项 → 400；清洗后保存（basis 空串、amount None 保留）。
- 输出 `result.judgements_estimates = {available, items[], count, settings_items, not_derivable[6], note}`；`not_derivable` 固定 6 项（Share-based payment valuation / Provisions and contingencies / Impairment of goodwill and other assets / Fair value of financial instruments / Employee benefit obligations / Tax uncertainties）。
- 边界：draft structured note only；非完整 IAS 1.122 / IAS 1.125 披露；需管理层确认与项目组判断。

## 2. 集成
- **Draft Notes 追加** `Critical judgements and estimates (draft)`（status `Draft - derived from uploaded data`，ref 由 notes 自动编号；lines = 各 item，label = area，current = amount，detail = `category: description (basis)`；detail 汇总 `N item(s); M from settings.judgements_estimates; not derivable: ...`）；既有 note 顺序 / refs 不变（新 note 追加在末尾；各既有场景 notes count +1）。
- summary `judgements_estimates_available / judgements_estimates_count / judgements_estimates_settings_items`；Summary sheet 行；IFRS Disclosures sheet 追加 section（header + 逐项 Area/Category/Description & basis/Amount + not derivable 行）；memo 段；`/real` Statements 面板 `Critical judgements and estimates (draft structured note)`；settings 面板 `#set-judgements` JSON 文本框。

## 3. 验证
- 新场景 **Judgements Estimates Ltd**（TB Cash 100,000 / Share 100,000）：默认 count 3（Materiality / Revenue recognition timing and cut-off / Going concern assessment），settings_items 0，not_derivable 6；notes 末条为 judgements note；非法输入 7 类 → 400；追加 2 项（Warranty provision amount 25,000 + basis；Useful life of plant 无 amount）→ settings 规范化、count 5 / settings 2、items 断言；notes lines 5 项 + detail；Summary `5 / 2`；IFRS sheet 行；memo 段；清空 `[]` → count 3。
- 既有场景 notes count +1 同步（nt7 16 / nt9 16 / nt10 15 / nt11 16 / sm13 15 / nt15 17 / sm15 17 / an16 14）与末条 note 断言更新；其余旧断言保持通过。engine 26→27（4 处 tests）；`ast.parse`、`node --check`、CJK/BOM、全量 39/39、live 冒烟；版本 **0.43.0 / `AAF/0.43`**；30 sheets；合成 #10 不变。

## 4. 下一步（GOAL）
- M3.3 股份支付与 EPS → M3.4 分部与收入分解 → … → M3.11 missing 动态化 → M4。
