# ADR 0056 — v0.46.0：IFRS 披露 `missing` 清单动态化（GOAL M3.11）

- 日期：2026-12-30
- 状态：Accepted
- 背景：`missing` 之前固定 10 条；现改为按实际数据 / 设置计算 10 个披露领域的 `missing_detail[{area, status, detail}]`（status = available / missing input / not applicable），`missing` 仅保留仍缺输入的条目（字符串）。

## 1. 动态规则
- Complete accounting policy texts：7 项政策全部由 settings.policy_overrides 提供 → available，否则 missing input（detail N of 7）。
- Significant judgements and estimates：judgements_estimates.available → available（detail count / settings 数）。
- Share-based payment and EPS：eps.available 或 share_based_payments.available → available，否则 missing input。
- Segments and revenue disaggregation：两个数据集均可用 → available，否则 missing input（detail 标明缺哪个）。
- Financial instruments risk and ECL model：financial_risk.available 且 ecl_indication.available → available，否则 missing input（detail 标明 IFRS 7 摘要 vs entity ECL model）。
- Deferred tax detail：deferred_tax.available → available，否则 missing input（reason）。
- Business combinations and goodwill：有 acquisition（goodwill entities 或 FV adjustments）→ available；否则 not applicable（detail 区分 group 无 acquisition 与 single entity）。
- Related party transactions detail：related_party_transactions.available → available，否则 missing input。
- Contingencies, commitments and guarantees：contingencies.available → available，否则 missing input。
- Parent, subsidiaries and group disclosures：consolidation.available → available，否则 not applicable。

## 2. 输出与验证
- `ifrs_disclosures.missing_detail` / `missing`（仅 missing input 条目）/ `missing_counts{available, missing input, not applicable}`；summary `ifrs_disclosures_missing_count`；Summary sheet 行；IFRS Disclosures sheet 动态状态表（area / status / detail）+ 缺失计数；既有 `missing` 列表保留。
- tests：disc17/disc18 的 `len(missing)` 断言改为 `len(missing_detail)==10`；v0.31 IFRS sheet missing-row 断言改为动态状态行；Segments Risk Ltd（an45）断言 10 个状态（available 5 / missing input 3 / not applicable 2）、missing 3 条、summary / sheet 行。
- engine 29→30；`ast.parse`、`node --check`、CJK/BOM、全量 39/39、live 冒烟；版本 **0.46.0 / `AAF/0.46`**；30 sheets；合成 #10 不变。

## 3. 下一步（GOAL）
- M4.1 IFRS 9 三阶段 ECL 模型 → M4.2 折旧方法 → M4.3 递延税调节 → M4.4 交付日期 → M4.5 持续经营预测 → M4.6 NRV 多来源 → M4.7 ROU 拆分 → M5/M1/M7/M8/M9/M10。
