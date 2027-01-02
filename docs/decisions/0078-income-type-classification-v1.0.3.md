# ADR 0078 — v1.0.3：收入类账户分类修复（DeepSeek review 反例：类型列 Income / Operating income）

## 复核发现（DeepSeek review，已复现）

v1.0.2 的 `_classify_account_detail` 在类型列非空时先按 `_INCOME_WORDS` 返回通用 `income`，而 `_OTHER_INCOME_WORDS` 的名称细分在类型分支之后：类型为 `Income`（客户 TB 最常见写法之一）时 `Other income / Dividend income / Rental income / Interest income` 全部 High confidence 归入 `income`（进 Revenue），连带高估 revenue / 毛利率 / revenue 1% materiality；类型列 `Operating income` 因 `_EXPENSE_WORDS` 含 `operating` 被判为 `expense`；空类型下名称 `Dividend income` 又被 `_EQUITY_WORDS` 的 `dividend` 误判为 `equity`；空类型 `Operating income` 同样被 `operating` 判为 `expense`。

## 修复（`app/real_analytics.py`）

1. `_EXPENSE_WORDS` 移除过宽单词 `operating`（保留 `operating expense(s)` 由 `expense`/`expenses` 命中；`Operating income` 不再落入费用）。
2. 新增 `_is_other_income_name(n)` 与 `_is_income_like_type(t)`：泛类收入类型（`Income / Revenue / Sales / Turnover / Operating income` 及含独立词 `income` 且不含 `expense/tax/cost` 的类型；显式排除 `Deferred income` / `contract liability` → 负债）在类型分支中**先按名称细分**：名称命中 `_OTHER_INCOME_WORDS`（other income / dividend income / rental income / interest income / gain on disposal / share of profit 等）→ `other_income`（source `type+name`, High）；其余 → `income`。
3. 名称分支：`other_income` 检查提前；在 equity 命中时排除 `dividend income / dividend received(s) / dividend paid(s)`；新增独立词 `\bincome\b` 名称 → `income` 规则（在费用判断之前，排除 cost of / expense / deferred income / income tax / tax expense）；`Deferred income` 在类型分支归 `liability`。
4. 保持原有：`Cost of sales` → cogs、`Finance costs`（Expense 类型）→ finance、`Operating expenses` → expense、`Revenue` → income、资产/负债/权益/税规则不变。

## 回归测试

- 新增 `HttpApiTests.test_11_income_type_classification_variants`（测试数 42 → 43）：
  - 直接单测：`Other income / Dividend income / Rental income / Interest income / Gain on disposal / Share of profit of associates` × 类型 `Income / income / Operating income / Revenue / 空` 全部 `other_income`（非空类型 source `type+name`, High）；`Operating income`（类型或空类型）→ `income`；`Operating expenses` → expense、`Finance costs`（Expense 与 Finance costs 类型）→ finance、`Cost of sales` → cogs、`Deferred income` → liability、`Operating lease rental expense` → expense、`Dividend paid`（Equity）→ equity、`Revenue` → income。
  - 端到端 TB（类型列含 `Income` 的 Other income 5,000 / Dividend income 2,000 / Rental income 3,000 / Operating income 4,000）：`revenue=104,000`（Revenue 100,000 + Operating income 4,000）、`other_income=10,000`、`operating_expenses=30,000`、`finance_costs=3,000`、`profit_before_tax=profit_for_year=81,000`、materiality benchmark `revenue=104,000` / overall `1,040`（不再被其他收入污染）、SFP assets = equity = 121,000、`mapping_quality.unknown=0`、Notes 含 Other income。
- 版本 1.0.3（HTTP 头 `AAF/1.0`）；engine 43 不变；全量测试 43/43；check_release / final_acceptance / Node UI test 全绿。

## 仍未完成（如实说明，按 ISA 合理保证口径，未发现已知技术性错误）

- 多项 settings 输入（statutory_tax_rate / ecl_model / going_concern_inputs / eps_inputs / policy_overrides 等）仍需人工提供或从文档中自动抽取（尚未实现自动抽取）；判断性步骤（处置、过账、意见、签字）按设计由人做。
- 尚无独立真实客户盲测与外部审计师抽检错误率证据；因此当前只承诺“已修复并回归覆盖该反例”，按 ISA 合理保证口径，未发现已知技术性错误。
