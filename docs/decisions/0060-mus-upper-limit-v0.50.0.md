# ADR 0060 — v0.50.0：MUS 简化 Stringer 式统计上限（GOAL M5.1）

- `_sampling_evaluation`：基本精度 basic_precision = interval × 3.0（约 95% 单侧 Poisson 零误差因子）；taint 上限 100%（sum_tainting_rates capped）；upper_limit = |projected_total_misstatement| + basic_precision；upper_limit_level = at_or_above_overall / below_overall / not_compared；输出 basic_precision_factor / basic_precision / upper_limit / taint_sum_capped / confidence_level / upper_limit_level；method / note 更新（简化 Stringer 式，不是完整 Stringer 增量可靠性因子）。
- 验证：an15 工作流场景 se1（JV-1003 2,500 → projected 3,650）→ basic_precision 54,750；upper_limit 58,400；taint_sum_capped 0.2；upper_limit_level at_or_above_overall；清空 finding 后 se2 → upper_limit 54,750。
- engine 33→34；版本 0.50.0 / AAF/0.50；30 sheets；GOAL 28/47；合成 #10 不变。
