# ADR 0105 — v2.8.2：WP-07 P&D 修正、默认 fail-closed、单一 passed 事实源、复合状态与失败回滚

## 背景

v2.8.1 的独立复核确认原始结果不再被改写、WP-07 拆分与 WP-10 状态修复有效，但仍发现 2 个 P1 和 3 个 P2：

1. WP-07 的 P&D 第 1 条仍写 “has no separate payroll ledger journal ... documented scope limitation ... agrees to the general ledger and trial balance”，却被标为 `Passed / clean`；P&D 第 2 条与第 5 条也有类似不一致；
2. 最后阶段失败路径：`_wp20_completion(final=True)` 无条件写 `len(stages)`，若 WP-20 刷新后报告导出失败，已保存的 WP-20 仍显示 11/11 stages、首条程序 Passed；
3. `normalise_procedures` 对既无 status 又无 passed 的程序默认 `passed=True` → 缺字段默认 clean，违反 fail-closed；
4. `passed` 布尔与新 `status/state` 形成双轨：线上 77 条记录 passed=True 但 state=exception/limitation；`reviewer.py` 仍只读旧 passed；
5. `derive_overall_status` 的复合状态摘要丢信息：WP-11 有 9 条 Difference noted + 1 条 Limitation，却只显示 `Reviewed — differences explained`；Passed 底稿中的 Difference noted 被混入 `Partial — limitation`。

## 决定

1. **WP-07 P&D 修正（`app/fsli_detailed.py`）**
   - `_pnd` 增加 `ledger_limited` / `prior_limited` 选项；
   - WP-07 P&D 第 1 条：结果改为“Payroll register gross pay ...; no separate payroll ledger journal ... so ledger tie-out is a documented scope limitation (PBC-20 / RV-05); the listing was cast and cross-cast without difference.”，`passed=False, status=Limitation`，不再写 agrees to ledger；
   - P&D 第 2 条：prior-year 比较说明改为 limitation（`status=Partial, passed=False`），避免不存在余额比较却写 agrees；
   - P&D 第 5 条 legend：明确 “ledger tie-out remains a documented scope limitation”，`status=Limitation, passed=False`，不再声称 agrees to the ledger。
2. **WP-20 最终刷新与失败回滚（`app/isa.py`、`app/pipeline.py`）**
   - `_wp20_completion(final=True)` 只统计真实 completed 状态；仅当 partner_pack 为 running 且其余阶段全部完成时才计为最终完成数，否则使用实际 completed 数；
   - `stage_partner_pack` 在刷新前保存 WP-20 原始行快照，包裹刷新 + Review Pack + 导出；任何异常时恢复 WP-20 原行并重新抛出，由 `run_stage` 把 partner_pack 标为 failed；
   - 新增 `StageFailureRollbackTests.test_partner_pack_failure_restores_wp20` 失败注入测试（模拟导出异常，断言 phase failed 且 WP-20 不含 11/11、不是 Passed/clean）。
3. **Fail closed 默认值（`app/audit_wording.py`）**
   - 无 status 且无有效 passed → `status="Unclassified"`、`state="limitation"`、`passed=False`；`Passed` 底稿随之降为 `Partial — limitation`；
   - N/A with rationale → not_applicable；N/A without rationale → limitation；未知显式状态 → limitation。
4. **单一事实源：passed 由 state 派生**
   - `normalise_procedures` 统一写 `passed = (state == "clean")`，消除 passed 与 status/state 矛盾；
   - `reviewer._procedures` 改读 `state == "clean"`；`exports.py` 与 `web/app.js` 的 outcome fallback 改为 `status` / `state`，不再依赖旧 passed。
5. **复合状态摘要（`derive_overall_status`）**
   - Passed：Exception + limitation → `Exception noted; limitation noted`；limitation + difference → `Partial — limitation; difference noted`；仅 difference → `Partial — difference noted`；
   - Reviewed：差异 + limitation → `Reviewed — differences explained; limitation noted`；open + limitation → `Reviewed — open challenges; limitation noted`；
   - WP-10 / WP-11 源状态改为 plain `Reviewed`，由结构化状态派生为上述复合摘要；显式 `Reviewed — ...`（如 WP-20）保持。
6. **版本与验收**
   - 版本 **2.8.2**（`AAF/2.8`，`ENGINE_VERSION = 61`）；
   - 全量 unittest **86/86**；Node UI、`check_release`、`final_acceptance`、`invariant_fuzz 400`、`bench_large_gl` 通过；
   - 固定口径 43 WP / 179 programme procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA / 61 IFRS 不变；FSLI 步骤仍 412；
   - `web/app.js` 仅一行 outcome fallback 改为 `p.status || p.state || 'Unclassified'`。

## 边界

- 原始 `result` 仍不可变；状态只来自显式结构化字段。
- 不引入外部品牌、参考编号或来源说明；系统仍是合成演示 / shadow-review 原型，不是审计意见，永不签字。
