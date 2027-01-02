# ADR 0054 — v0.44.0：每股收益（加权平均股数、基本 / 稀释）+ 股份支付披露（GOAL M3.3）

- 日期：2026-12-30
- 状态：Accepted
- 背景：`tasks/GOAL.md` M3.3 —— 无 EPS 与股份支付附注；股数 / 期权 / 可转债数据无法从 TB 推导，因此通过 settings 输入，计算保持确定性。

## 1. 设置与校验
- `settings.eps_inputs`：`{}` 或对象：`opening_shares`（正数，必需）、`share_changes`（list of {date: YYYY-MM-DD, shares: 非零数值}，≤100）、`preference_dividends`（≥0，默认 0）、`average_market_price`（可选正数）、`options`（list of {name?, shares>0, exercise_price>0}，≤100）、`convertibles`（list of {name?, shares>0, profit_adjustment?}，≤100）；非法 → 400。
- `settings.share_based_payments`：list of {name（必需 ≤200）, expense（≥0 数值）, settlement（equity | cash，默认 equity）, remaining_unrecognised?（≥0）}，≤50；非法 → 400。

## 2. `_eps_and_share_based(statements, cfg, year_end)`
- SBP：items、count、total_expense、equity_settled_total、cash_settled_total、remaining_unrecognised_total、note（假设计入上传的 P&L / 权益储备；不计算授予日公允价值 / 归属期 / 修改）。
- EPS（仅 statements 可用且 eps_inputs 提供 opening_shares）：
  - 加权平均股数 = opening_shares + Σ change.shares × days_outstanding / days_in_year（days = clamp((year_end − change_date).days, 0, days_in_year)，days_in_year = (year_end − 上一年同日).days）；`share_changes` 输出 days_outstanding / weighted_contribution。
  - basic numerator = profit_for_year − preference_dividends；basic EPS = numerator / weighted average（4 位小数）。
  - 期权：average_market_price > exercise_price 时 incremental shares = shares × (1 − exercise / market)（库存股法）；否则 0（non-dilutive）。
  - 可转债：shares 与 profit_adjustment 计入稀释 numerator / denominator；若稀释 EPS > 基本 EPS → antidilutive，回退为基本 EPS。
  - 输出 `eps = {available, profit_for_year, preference_dividends, basic_numerator, opening_shares, share_changes[], days_in_year, weighted_average_shares, basic_eps, average_market_price, options[], option_incremental_shares, convertibles[], convertible_shares, convertible_profit_adjustment, diluted_numerator, diluted_denominator, diluted_eps, antidilutive, note}`。
- 边界：deterministic IAS 33-style；无 bonus element / rights issue 调整、无潜在普通股合同 / 参与证券。

## 3. 集成与验证
- notes 条件追加 `Share-based payments` 与 `Earnings per share`（仅在各自 available 时；默认场景 notes 数不变）；summary 6 键（eps_available / basic_eps / diluted_eps / weighted_average_shares / share_based_payment_available / share_based_payment_expense）；Summary sheet 2 行；IFRS Disclosures sheet `Earnings per share and share-based payments (draft)` 区块；memo 2 段；`/real` 面板 + settings `#set-eps` / `#set-sbp`。
- 新场景 **EPS Share Scheme Ltd**（TB Cash 150,000 / Share 100,000 / RE 20,000 / Revenue 80,000 / Opex 50,000 → profit 30,000）：
  - 默认 eps / sbp unavailable + reason；8 类非法输入 → 400；
  - 提交 eps_inputs（opening 100,000；2025-07-01 +20,000；pref div 2,000；market 25；options 10,000 @15；CB 5,000 shares / profit adj 1,000）与 2 项 share_based_payments（equity 6,000 + cash 1,000；remaining 4,000）→ weighted average 110,027.3973（183 天）；basic EPS 0.2545；option incremental 4,000；diluted numerator 29,000 / denominator 119,027.3973 / diluted EPS 0.2436；antidilutive False；SBP total 7,000 / equity 6,000 / cash 1,000 / remaining 4,000；
  - notes 追加 2 条（最后两条 Share-based payments / Earnings per share）；summary / Summary sheet / IFRS sheet / memo 断言；清空后 unavailable 且 notes 数回退。
- engine 27→28（4 处 tests）；`ast.parse`、`node --check`、CJK/BOM、全量 39/39、live 冒烟；版本 **0.44.0 / `AAF/0.44`**；30 sheets；合成 #10 不变。

## 4. 下一步（GOAL）
- M3.4 分部与收入分解 → M3.5 金融工具风险与 IFRS 7 → … → M3.11 missing 动态化 → M4。
