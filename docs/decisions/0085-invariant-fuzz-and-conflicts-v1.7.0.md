# ADR 0085 — v1.7.0：随机不变量测试 + 类型/名称矛盾降级 + 税率冲突不静默采用

## 决策

1. **随机不变量测试** `tools/invariant_fuzz.py`（确定性种子）：对 400 组随机平衡 TB（random revenue / other income / COGS / opex / depreciation / finance / tax / liabilities / PPE，现金为平衡项）调用 `_statement_core`，断言全部勾稽通过、SFP 资产 = 负债 + 权益、毛利 / 营业利润 / PBT / 利润 / 权益合计精确一致、数值有限；400 组 0 失败（`run_fuzz(cases)` 可被测试复用；`test_18` 以 seed 424242 跑 120 组）。
2. **类型与名称矛盾降级**（`_classify_account_detail`）：类型为泛类收入但名称明显是费用/成本（`Operating expenses` / `Cost of sales` / `Depreciation expense` / `Finance costs`）→ 按名称归对应 class，`class_source = type+name`、`class_confidence = Medium`（提示确认映射），不再 High confidence 判成收入；类型为费用但名称命中 other income（`Other income` / `Interest income` 等）→ `other_income` + Medium。正常一致组合仍 High / 原规则不变。
3. **税率冲突不静默采用**（`_find_tax_rate_candidates`）：收集所有证据文档里合法税率（仍跳过 effective/VAT/GST/withholding）；唯一值 → `auto_derived`；多个不同值 → `statutory_tax_rate.status = partial`、`value = None`、`detail` 列出冲突值及来源摘录，**不自动应用**（有效 settings 仍为空），要求用户解决冲突或显式填写；相同值出现在多份文档不算冲突。
4. 版本 1.7.0 / `AAF/1.7`；`ENGINE_VERSION` 49 → 50；测试 49 → 50（`test_18_invariant_fuzz_conflicts`）。

## 验证

- `python tools/invariant_fuzz.py --cases 400` → `ok=true`、failure_count 0；`test_18` 通过；全量 50/50；live 验收基准三套场景全过并清理；`check_release` / `final_acceptance` / Node UI test 全绿；合成 #10 不变。

## 边界

- 不变量测试只证明所选算术恒等式对随机输入成立，不证明分类/抽取/计量口径正确；仍是自检，不是独立验收。
