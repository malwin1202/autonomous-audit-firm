# ADR 0046 — v0.36.0：商誉入账到 shadow consolidated SFP（母公司投资抵销 + 负商誉 bargain purchase gain）（GOAL M2.1）

- 日期：2026-12-30
- 状态：Accepted
- 背景：`tasks/GOAL.md` M2.1 —— v0.32 的商誉只是备忘，未进入合并 SFP；本版在母公司 TB 存在投资类账户时，自动做收购抵销：消除母公司投资、把正商誉确认为无形资产、负商誉确认为 bargain purchase gain，并把平衡差额记入合并抵销储备（equity）。

## 1. 自动收购抵销（`_build_consolidation`）
- 追踪母公司（root）翻译后账户切片 `entity_slices`；识别母公司投资类资产账户（名称含 investment / investment in / subsidiar / associate / joint venture / group compan / shares in，且不含 property 以排除投资性房地产）。
- 对每个在 `group_structure` 中带 `acquisition_cost` 的子公司（`goodwill_entities`）：
  - 从可用的母公司投资余额中依次抵销 `credit_to_investment = min(consideration, remaining investment)`（不足时记录 shortfall 并在 notes 提示）；
  - 正商誉 `goodwill_recognized = gw` → 追加资产账户 `Goodwill on acquisition`（caption → Intangible assets，非流动）；
  - 负商誉 `bargain_purchase_gain_recognized = -gw` → 追加 `other_income` 账户 `Bargain purchase gain on acquisition`（计入当期损益）；
  - 平衡项：追加权益账户 `Consolidation elimination reserve (subsidiary equity at acquisition)`，净额 = `credit − gw_signed`（对正商誉 = credit − gw；对负商誉 = credit + bargain），使 SFP 保持 `资产 = 负债 + 权益`；
  - 抵销后余额为 0 的母公司投资账户从合并账户中移除（保留小余额）。
- 若母公司 TB 不存在投资类账户：保持 v0.32 行为 —— 商誉仅备忘（memo-only），不进入 SFP，不改变既有场景数值。
- 输出：`consolidation.goodwill` 新增 `posted_total / bargain_purchase_gain_recognized / investment_eliminated_total / investment_accounts_available`，每个 entity 新增 `posted / credit_to_investment / goodwill_recognized / bargain_purchase_gain_recognized / equity_eliminated / investment_shortfall / status`；新增 `consolidation.acquisition_eliminations{posted, entries[], goodwill_posted_total, bargain_purchase_gain_recognized, investment_eliminated_total, investment_accounts_available, note}`；新增检查 `Automatic acquisition eliminations posted (goodwill / bargain gain / investment eliminated)`；notes 追加已入账摘要。
- Summary 新增 `consolidation_goodwill_posted / consolidation_bargain_purchase_gain`；Summary sheet 2 行；Consolidation sheet 的 Goodwill 区块：标题按是否入账切换、表头追加 Status / Credit to investment / Goodwill recognised / Bargain gain recognised，并新增 posted / investment eliminated 行；N-15 附注行（posted 时标签改为 posted in consolidated SFP + bargain gain + investment eliminated 行）；memo 段（posted 时写 `Goodwill posted in consolidated SFP ...`）；notes 文案更新。
- 边界：still shadow schedule；非 purchase price allocation；商誉不摊销不减值；无 FV uplift、无递延税、无分步收购 / full goodwill。

## 2. 验证
- 新场景 **Goodwill Posting Group Ltd**：Parent G Ltd TB（Investment in Sub A 90,000；Investment in Sub B 70,000；Share capital 160,000）+ Sub A（Cash 100,000；Share 100,000）+ Sub B（Cash 60,000；AR 40,000；Share 100,000）+ Group_structure（Sub A 80% acq 90,000 FV 100,000；Sub B 80% acq 70,000 FV 100,000）：
  - goodwill total 10,000 / bargain total 10,000 / posted 10,000 / recognized 10,000 / investment eliminated 160,000 / available 160,000；
  - Sub A posted credit 90,000 gw recognized 10,000 equity elim 80,000 shortfall 0；Sub B posted credit 70,000 bargain recognized 10,000 equity elim 80,000 shortfall 0；
  - SFP assets 210,000 = liabilities 0 + equity 210,000 balanced True；non-current assets [Intangible assets 10,000]；current [AR 40,000, Cash 160,000]；equity items [Share capital 360,000, Other reserves −160,000]；NCI 40,000；owners 170,000；
  - P&L other income 10,000 / profit 10,000 / NCI profit 0 / owners 10,000；auto check passed + all_checks_passed；notes 两条；summary 3 键；sheet 4 行 + Summary 2 行；memo posted 文本；N-15 3 行标签。
- 既有 **Tiered Group & Wide Table Ltd**（母公司无投资账户）：posted flag False、posted_total 0、bargain 0、entity status 全部 `Memo only - no parent investment account identified`、SFP 330,000 不变、旧 notes / memo / sheet 断言保持通过。
- engine 19 → 20（4 处 tests）；`ast.parse`、`node --check`、CJK/BOM 扫描、全量 39/39、live 冒烟；版本 **0.36.0 / `AAF/0.36`**；30 sheets；合成 #10 不变。

## 3. 下一步（GOAL）
- M2.2 合并现金流量表 → M2.3 递延税 → M2.4 FV adjustments → M2.5 分步收购/full goodwill → M2.6 联营/合营 + 内部交易抵销。
