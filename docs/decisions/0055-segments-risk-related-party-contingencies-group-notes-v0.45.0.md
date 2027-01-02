# ADR 0055 — v0.45.0：分部 / 收入分解 / IFRS 7 风险 / 关联方交易 / 或有事项 / 集团与企业合并附注 / 递延税明细（GOAL M3.4–M3.10）

- 日期：2026-12-30
- 状态：Accepted
- 背景：`tasks/GOAL.md` M3.4–M3.10 —— 7 项完整 IFRS 附注缺口。本版新增 4 个可选数据集（segments、revenue_disaggregation、related_party_transactions、contingencies）与 SFP 推导的 IFRS 7 式风险摘要，并把集团信息、企业合并、递延税明细加入 Draft Notes。

## 1. 新数据集（entry label / 文件名关键词 / 表头检测 / validate 列表；classifier fn_map + header 45 分）
- `segments`：segment + revenue（可选 profit / assets / liabilities）→ `segments{available, file, items[{segment, revenue, profit, assets, liabilities}], count, total_revenue, total_profit, total_assets, total_liabilities, tb_revenue, agrees_to_tb_revenue, note}`。
- `revenue_disaggregation`：stream / category / region + revenue → `revenue_disaggregation{... items[{category, revenue}], count, total_revenue, tb_revenue, agrees_to_tb_revenue, note}`。
- `related_party_transactions`（先于 related_party 匹配）：related_party + relationship + transaction_type + amount + balance → `related_party_transactions{items[], count, total_amount, note}`。
- `contingencies`：item + type（guarantee / commitment / contingency）+ amount + probability → `contingencies{items[], count, total_amount, by_type, note}`。

## 2. 其他附注
- `_financial_risk(statements, ecl_indication)`：credit（receivables、% of total assets、ECL indication allowance / basis）、liquidity（cash、current assets / liabilities、non-current liabilities、borrowings、lease liabilities、net debt、current ratio）、market（presentation currency；无 FX / 利率 / 商品敏感性、无衍生品 / 套期数据）；note 明示无 maturity table 与 market-risk sensitivity。
- **递延税明细**：Deferred tax note 在 3 行汇总后追加逐项 `Temporary difference - <description>` 行（difference；detail: carrying / tax base / type / DTA / DTL）。
- **集团信息**（consolidation 可用时）：`Group information (draft)` note：subsidiaries（ownership、effective、currency、role、parent）、associates / JVs（equity method）；detail 计数。
- **企业合并与商誉**（goodwill entities 或 FV uplift 可用时）：`Business combinations and goodwill (draft)` note：每实体 consideration / FV net assets / method / NCI FV / remeasurement / FV uplift / basis；FV 调整行。
- 所有新 note 条件追加在 notes 末尾（财务风险 note 对每个有 statements 的 engagement 生效 → 既有 notes count +1 已同步 tests；an11 另有 group information note → 18）。

## 3. 集成
- summary 新键：`segments_available / segments_count / segments_total_revenue / segments_agree_tb_revenue / revenue_disaggregation_available / revenue_disaggregation_total / related_party_transactions_available / related_party_transactions_total / contingencies_available / contingencies_total / financial_risk_available`；Summary sheet 5 行；IFRS Disclosures sheet `Segments, revenue disaggregation, risk and other disclosures (draft)` 区块；memo 5 段；`/real` 面板 `Segments, risk & other disclosures (draft)`（segments / revenue disagg / financial risk / related party / contingencies 表）。

## 4. 验证
- 新场景 **Segments Risk Ltd**：TB（Cash 30,000 / Receivables 40,000 / PPE 80,000 / Payables 20,000 / Bank loan 50,000 / Share 50,000 / RE 10,000 / Revenue 100,000 / Opex 50,000 / COGS 30,000 → profit 20,000）+ 5 个数据集 + statutory_tax_rate 20：
  - segments count 2 total_revenue 100,000 agrees True；revenue disagg 2 / 100,000 agrees True；related party 2 / 7,000；contingencies 3 / 47,000（by_type 15,000 / 24,000 / 8,000）；financial risk receivables 40,000（26.67% / ECL None）、cash 30,000、current liabilities 20,000、net debt 20,000、current ratio 3.5；deferred tax DTL 4,000 / net −4,000；summary 11 键；6 条 notes；Summary 5 行；IFRS sheet 区块；memo 5 段。
  - 既有 acquisition 场景（recompute）：Goodwill Posting Group 有 `Business combinations and goodwill (draft)`（2 行）与 `Group information (draft)`（3 entities）；Associates And Intercompany 的 group note 为 2 consolidated / 1 associate + Associate A / Sub D 行。
  - 既有 notes count / 末条断言同步（nt7 17 / nt9 17 / nt10 16 / nt11 18 / sm13 16 / nt15 18 / sm15 18 / an16 15 等）。
- engine 28→29（4 处 tests）；`ast.parse`、`node --check`、CJK/BOM、全量 39/39、live 冒烟；版本 **0.45.0 / `AAF/0.45`**；30 sheets；合成 #10 不变。

## 5. 下一步（GOAL）
- M3.11 `missing` 清单动态化 → M4 实质性程序。
