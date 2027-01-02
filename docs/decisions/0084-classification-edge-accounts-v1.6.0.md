# ADR 0084 — v1.6.0：常见 TB 科目分类边界修复 + 分类回归表

## 发现（用常见科目/类型组合批量审计）

对 48 组常见 TB 科目名与类型（含空类型）跑 `_classify_account_detail` 发现 7 类误判（Dividends paid 未定不强判，其余全部修复）：
- `Allowance for expected credit losses` / `Allowance for doubtful debts`（空类型）→ unknown（应为资产备抵）→ 新增 `allowance for expected credit / allowance for doubtful / allowance for credit losses / loss allowance / accumulated impairment` 资产关键词；
- `Deferred tax asset`（空类型或类型 `Deferred tax`）→ 误判 liability（`_LIAB_WORDS` 的 `deferred tax` 先命中）→ 类型分支与名称分支在负债判断**之前**显式判定 `deferred tax asset` → asset；
- `Impairment loss on trade receivables` / `Write-off of inventory` / `Write-down of inventories`（空类型）→ 误判 asset（名称含 receivable/inventory）→ 在资产关键词之前新增减值/核销/坏账支出规则（`impairment loss/charge / credit loss expense / write-off / write-down / bad debt` 且非 `accumulated`）→ expense；
- `Finance income`（空类型）→ 误判 income（进 Revenue）→ `_OTHER_INCOME_WORDS` 增加 `finance income / interest revenue / share of loss / share of losses / share of profit or loss`；`Share of loss of associates` 类型 Income 现归 `other_income`。

## 测试

- 新增 `HttpApiTests.test_17_classification_edge_accounts`：48 组常见科目×类型逐一断言 class（asset / liability / equity / income / other_income / cogs / expense / depreciation / finance / tax），且非 unknown 项 confidence 为 High/Medium；`Deferred tax asset` 在 `Deferred tax` 类型下为 asset。测试 48 → 49。
- `ENGINE_VERSION` 48 → 49；版本 1.6.0 / `AAF/1.6`。

## 验证

- 全量 49/49；live `python tools/acceptance_benchmark.py --pack tools/benchmark_packs/sample_services` 三套场景全过并清理；`check_release` / `final_acceptance` / Node UI test 全绿；合成 #10 不变。

## 边界

- 规则仍是确定性启发式，只覆盖表内常见写法；`Dividends paid` 等有争议口径不强行分类（unknown 低置信提示人工确认）。按 ISA 合理保证口径，未发现已知技术性错误。
