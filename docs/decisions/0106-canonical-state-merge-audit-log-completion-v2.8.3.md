# ADR 0106 — v2.8.3：复合状态全量规范合并与最终审计日志刷新受控事务

## 背景

v2.8.2 复核确认 WP-07、WP-20 主路径、fail-closed、passed 单一事实源和复合状态主路径已修复，但仍有两个 P2：

1. `derive_overall_status` 仍按固定组合分支，未把所有状态维度合并：
   - `Reviewed + Exception noted + Open challenge` 只返回 `Reviewed — open challenges`，丢失 exception；
   - `Reviewed + Open challenge + Difference noted` 丢失 difference；
   - `Passed + Open challenge + Difference noted` 丢失 difference；
   - `Reviewed + 异常 + 开放挑战 + 待合伙人决定 + 差异` 只保留 pending，异常/开放/差异全部消失。
2. 最终审计日志刷新在 `run_stage` 提交 stage completed 之后、受控 try 之外：
   - 若 `exports.refresh_audit_log_artifact` 失败，阶段已经是 completed、进度 100%、WP-20 已是 11/11，但 Audit_Log.json 落后一条（缺 stage.completed）；
   - 重试 `run_stage(..., "partner_pack")` 命中 `already_completed` 提前返回，不补刷新陈旧文件。

## 决定

1. **复合状态规范顺序全量合并（`app/audit_wording.py`）**
   - 固定 canonical order：`exception → open_challenge → pending_partner → difference → limitation`；
   - `Passed`：取最先存在的维度作为基础前缀，其余维度以标签形式全部追加（不丢任何维度）；
     - 例：`Exception noted; limitation noted`；`Partial — difference noted; limitation noted`；`Open challenges — partner follow-up; difference noted`；
   - `Reviewed` 与显式 `Reviewed — ...`：解析现有后缀中的已知维度，与程序状态维度合并后按 canonical order 输出；
     - 例：`Reviewed — exception noted; open challenges; partner decision pending; differences explained; limitation noted`；
     - 未知后缀 token 保留在已知维度之后，不丢弃。
2. **最终刷新纳入完成事务（`app/db.py`、`app/exports.py`、`app/pipeline.py`）**
   - `db.append_audit_log(..., commit=False)` 与 `exports.refresh_audit_log_artifact(..., commit=False)` 支持不提交事务；
   - `run_stage` 的 stage completed / engagement status / audit log stage.completed / Audit_Log.json 刷新放在同一 SQLite 事务内，全部成功后一次 `conn.commit()`；
   - 任一步失败 `conn.rollback()`，恢复 partner_pack 的 WP-20 快照，将 stage_runs 标为 failed、engagement 标为 stage_failed，并追加 stage.failed。
3. **已完成阶段重试自愈**
   - `run_stage` 对 `already_completed` 的 `partner_pack` 先调用 `exports.refresh_audit_log_artifact`，校验/修复下载快照；若刷新失败仍会抛错，下一次重试可继续修复。
4. **测试**
   - `test_consistency_disposition_and_status_rules` 增加全部 reviewer 反例组合；
   - `StageFailureRollbackTests` 新增 `test_partner_pack_audit_log_refresh_failure_and_completed_retry_repairs`：
     - 注入 refresh 失败，断言阶段 failed、WP-20 回滚（无 11/11）、无 partner_pack stage.completed 审计日志；
     - 恢复后重试失败阶段成功，Audit_Log.json 条目数等于 DB 审计日志数；
     - 破坏 Audit_Log.json 后再次调用已完成阶段，断言已完成重试自动修复快照。
   - 全量 unittest **87/87**。
5. 版本 **2.8.3**（`AAF/2.8`，`ENGINE_VERSION = 61`）；固定口径 43 WP / 179 procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA / 61 IFRS 不变；FSLI 步骤仍 412。

## 边界

- 原始 `result` 不可变；状态只来自显式结构化字段，不从结果文本猜测。
- 不引入外部品牌、参考编号或来源说明；系统仍是合成演示 / shadow-review 原型，不是审计意见，永不签字。
