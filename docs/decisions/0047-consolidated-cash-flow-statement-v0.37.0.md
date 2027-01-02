# ADR 0047 — v0.37.0：合并现金流量表（间接法，基于集团上年 TB 的 shadow 推算）（GOAL M2.2）

- 日期：2026-12-30
- 状态：Accepted
- 背景：`tasks/GOAL.md` M2.2 —— 合并层面此前无现金流量表；本版在上传了每个合并实体的**上年 trial balance**（文件名 / sheet 含 4 位年份 ≠ year_end 年份，或 prior / comparative / previous / py 关键词）时，用与单体现金流量表相同的间接法推导合并现金流量表。

## 1. 实现
- `_build_consolidation(entity_tbs, all_tables, eng, mat=None)`：新增 `mat` 参数（compute 传入）。
- 将 v0.36 的自动收购抵销逻辑重构为嵌套函数 `_apply_acquisition_eliminations(accounts, ent_slices, notes=None)`（当前年与上年比较期共用；不再直接改 `goodwill_entities`，由调用方 zip 回填），既有当前年数值不变。
- 上年合并 SFP：从 `all_tables` 识别 prior trial_balance 表，按 `_entity_name` 与 group structure 实体匹配（每表至多用一次）；要求**所有已匹配实体**都有上年 TB，否则 `cash_flow.available=False` 并给出 `reason`（含缺失实体）与 `prior_entities_found / prior_entities_missing`。
- 上年账户：FX 折算用与当年相同的 closing / average 利率（上年利率未上传，notes/manifest 说明）；按上年母公司投资余额重新执行同一收购抵销（同一 goodwill / bargain，假设收购在比较期期初已完成）；上传的手工合并抵销分录仅用于当年（notes 提示）。
- `_build_cash_flow(core, prior_core, mat)`（复用既有间接法）：输出 `consolidation.cash_flow` = 既有 CF 字段（lines / net_change / actual_change / difference / balanced / within_trivial_tolerance / estimated / assumptions / ppe）+ `basis`（间接法来源与上年代理假设）、`prior_entities`、`prior_fx_cta_total`、`prior_acquisition_eliminations{entries, goodwill_posted_total, bargain_purchase_gain_recognized, investment_eliminated_total}`。
- 输出/展示：Summary 新增 `consolidation_cash_flow_available / net_change / balanced`；Summary sheet 行；Consolidation sheet 新 section `Consolidated cash flow statement (indirect; derived / estimated)`（Basis / net / actual / difference / balanced / estimated + 逐行 lines，或 reason）；memo 段（available 时）；`/real` consolidation 面板新增现金流表（或 unavailable 原因）并更新 goodwill 提示为 posted / memo-only 两种。

## 2. 验证
- 新场景 **Group Cash Flow Ltd**：Parent H Ltd 当年 TB（Cash 80,000；Investment in Sub H 60,000；Share 100,000；RE 10,000；Revenue 50,000；Opex 20,000）+ 上年 TB（Cash 50,000；Investment 60,000；Share 100,000；RE 10,000）+ Sub H 当年（Cash 30,000；Share 20,000；Revenue 15,000；Opex 5,000）+ 上年（Cash 20,000；Share 20,000）+ Group_structure（Sub H 100% acq 60,000 FV 20,000 → GW 40,000）：
  - 合并当年 SFP assets 150,000 = equity 150,000（Goodwill 40,000 + Cash 110,000）；revenue 65,000；profit 40,000；
  - `cash_flow.available=True`：net_change 40,000；actual_change 40,000；difference 0；balanced True；within_trivial_tolerance True；estimated True；prior_entities `["Parent H Ltd", "Sub H"]`；prior CTA 0；prior acquisition elimination 1 条（goodwill 40,000 / investment eliminated 60,000）；
  - lines：PBT 40,000；CFO 40,000；CFI 0；CFF 0；net increase 40,000；cash beginning 70,000；cash end derived 110,000；difference 0；
  - summary 3 键；Consolidation sheet 10 行 + Summary 行；memo 段；UI 面板同步。
- 既有 **Goodwill Posting Group Ltd**（无上年 TB）：`consolidation.cash_flow.available=False`，reason `Prior-year trial balance not uploaded for: Parent G Ltd, Sub A, Sub B - the consolidated cash flow statement is not derived.`，`prior_entities_missing` 3，summary `consolidation_cash_flow_available=False / net=None / balanced=None`；v0.36 原有断言保持通过。
- engine 20→21（4 处 tests）；`ast.parse`、`node --check`、CJK/BOM、全量 39/39、live 冒烟；版本 **0.37.0 / `AAF/0.37`**；30 sheets；合成 #10 不变。

## 3. 边界与下一步
- 合并 CF 为间接法**推算/估计**（estimated true），非管理层编报；上年利率用当年利率代理；比较期收购结构与当年一致（假设期初完成）；无汇率变动对现金的影响单列；合并 CF 不平衡时 difference 体现在 reconciliation 行并标 balanced False。
- 下一步（GOAL）：M2.3 递延税 → M2.4 公允价值调整 → M2.5 分步收购 / full goodwill → M2.6 联营 / 合营 + 内部交易抵销。
