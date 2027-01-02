# ADR 0104 — v2.8.1：原始证据文字不可变 + 结构化状态机

## 背景

独立复核指出，v2.8.0 的 `audit_wording` 仍会根据 `passed` / `status` 与关键词，自动向程序 `result` 原文追加 `No exception noted.` / `Exception noted.` / `Limitation noted.`。实际回归包括：

- 含虚构供应商、舞弊迹象、逾期税款等负面语义的 clean 结果被错误补成 `No exception noted.`；
- 线上 WP-07 的“January 2026 payroll not provided”程序被补成 `No exception noted.`；
- 线上 WP-10 的开放复核事项（`passed=False, status=None`）被统一补成 `Exception noted.`，混淆了 exception、limitation 与 open reviewer challenge；
- `derive_overall_status` 对 `N/A` 与 `Reviewed` 的边界规则不清晰；
- WP-23 / WP-20 在流水线较早阶段保存了动态计数，最终数据库残留 “0 controls / 0 risks” 与 “9/11 stages completed；42 workpapers” 等过期数字。

## 决定

1. **原始 `result` 永远不可变**
   - 删除 `polish_result`、`polish_procedures`、`polish_real_workpaper` 等改写程序结果的逻辑；
   - `normalise_procedures` 只复制程序、补齐结构化 `status` 并记录 `state`，绝不修改 `result` 文本；
   - real-data 底稿的源 conclusion / result 也保持原样，只附加结构化状态；
   - 合成 / supporting 底稿的 `conclusion` 仍使用按 WP 编号人工维护的收口措辞，但不再向原始结果追加任何自然语言结论。
2. **结构化状态机（`app/audit_wording.py`）**
   - canonical states：`clean`、`exception`、`limitation`、`open_challenge`、`pending_partner`、`difference`、`not_applicable`、`monitored`、`unknown`；
   - 每个保存的程序都有显式 `status` 与 `state`；
   - `N/A` 没有 `rationale` 时记 `limitation`，不允许静默作为 clean；
   - 未识别的显式状态记 `limitation`，需人工分类；
   - `Passed` 底稿根据结构化程序状态降级：exception → `Exception noted`；limitation/difference → `Partial — limitation`；pending → `Pending — partner decision`；open → `Open challenges — partner follow-up`；
   - 仅当底稿状态为纯 `Reviewed` 时按结构化状态补后缀（`Reviewed — open challenges` / `Reviewed — differences explained` / `Reviewed — exception noted` / `Reviewed — limitation noted` / `Reviewed — partner decision pending`）；显式 `Reviewed — ...` 保持。
3. **真实线上回归修复**
   - WP-07 拆为两条程序：
     - `Review joiners and leavers after September 2025`（Passed，clean 结果）；
     - `Review January 2026 payroll records for post-year-end leavers`（`passed=False, status=Limitation`，结果原文保留 limitation 说明）。
     21 张 FSLI 步骤由 411 → 412；固定口径 43 WP / 179 programme procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA / 61 IFRS 不变。
   - WP-10：reviewer checks 显式标记 Passed / Limitation；reviewer notes 显式标记 Passed / `Open challenge`；不再自动追加 `Exception noted.`。
   - WP-11：PBC 对账程序显式标记 Passed / Difference noted / Limitation。
   - WP-23 在 `stage_partner_pack` 末尾刷新，获得最终 20 controls / 11 risks 计数，不再残留 0；
   - WP-20 在 `stage_partner_pack` 以 `final=True` 刷新，最终显示 11/11 stages、43 workpapers、passed。
4. **测试与文档**
   - 更新 `test_workpaper_wording_standard_dispositions` 与 `test_consistency_disposition_and_status_rules`，覆盖：负面语义原文不被改写、状态 × passed 组合、N/A rationale、Reviewed 状态机、WP-07/WP-10/WP-23/WP-20 线上回归、412 FSLI 步骤、导出层内容；
   - 全量 unittest 85/85；
   - 当前文档中的 FSLI 步骤数同步为 412，历史 ADR 保持历史值。

## 边界

- 仅使用平台自己的结构与英文措辞；不引入外部品牌、参考编号或来源说明。
- 结构化状态来自显式字段和布尔 `passed`，不从自然语言结果猜测；结论闭口仅作用于独立的 `conclusion` 字段。
- 系统仍是合成演示 / shadow-review 原型，不是审计意见，不构成合规认证，永不签字。
