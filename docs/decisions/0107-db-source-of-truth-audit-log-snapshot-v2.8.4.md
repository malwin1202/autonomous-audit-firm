# ADR 0107 — v2.8.4：DB 为唯一事实源、Audit_Log.json 原子替换与待修复状态

## 背景

v2.8.3 把 `stage.completed` 与 `Audit_Log.json` 刷新放进同一 SQLite 事务，但审计日志快照是文件系统写入，**不会随 SQLite 回滚**：

- 事务顺序原为：更新阶段/进度并插入 stage.completed → 覆盖 Audit_Log.json → `conn.commit()`；
- 如果文件已写成功而随后 commit 失败，DB 回滚为 failed（无 stage.completed），但文件已包含 stage.completed，形成“文件声称最终阶段完成、界面显示失败”的相反状态；
- 如果文件在写入前/写入中失败，又可能出现快照落后或截断 JSON；
- 直接 `write_text` 覆盖不是原子替换。

## 决定

1. **数据库为唯一事实源**
   - 所有审计日志条目、阶段状态与完成声明只在 SQLite 事务内提交；
   - `db.append_audit_log` 在同一事务内把该 engagement 的 `audit_log` artifact 标记为 `refresh_pending=1`（`refresh_error=NULL`），因此任何日志追加都会留下“快照待刷新”状态，直到成功刷新后才清除。
2. **schema 与迁移**
   - `artifacts` 表新增 `refresh_pending INTEGER NOT NULL DEFAULT 0` 与 `refresh_error TEXT`；
   - `db.init_db` 对既有 DB 自动 `ALTER TABLE` 补列。
3. **提交后写文件 + 原子替换**
   - `run_stage` 完成事务只更新 stage_runs / engagements 并插入 stage.completed（同时将 artifact 标记 pending），然后 `conn.commit()`；
   - **提交成功之后** 才调用 `exports.refresh_audit_log_artifact(conn, engagement_id)`；
   - `refresh_audit_log_artifact` 使用 `_atomic_write_text`：同目录临时文件 + `flush/fsync` + `os.replace` 原子替换正式文件；成功后更新 artifact `size`、`refresh_pending=0`、`refresh_error=NULL`；
   - 写入失败时保留旧文件（不截断、不半写），rollback 当前事务，记录 `refresh_pending=1` 与错误信息并抛出；`run_stage` 捕获后阶段仍为 completed（DB 已提交，为事实源），返回结果带 `audit_log_sync_pending=True`。
4. **失败事务回滚不写文件**
   - 如果完成事务在 commit 前失败（或 commit 本身失败），代码不会触碰 Audit_Log.json；回滚 + `stage.failed` 会重新把 artifact 标记 pending；下载/重试会从 DB 重新生成快照，因此文件永远不会包含已回滚的 stage.completed。
5. **下载与重试自愈**
   - `GET /api/artifacts/{id}/download` 与 `GET /api/engagements/{id}/artifacts.zip` 在读取 Audit_Log.json 前调用 `refresh_audit_log_artifact`；若刷新失败返回 503，绝不提供 pending/陈旧快照；
   - `run_stage` 对已完成 `partner_pack` 的重试先刷新该快照；修复成功后清除 pending；
   - `record_partner_decision` 的日志追加后刷新快照，刷新失败保留 pending 由下载/重试修复。
6. **测试**
   - 更新 `test_partner_pack_audit_log_refresh_failure_and_completed_retry_repairs`：
     - 注入 refresh 失败：阶段仍 completed、WP-20 保持 11/11、DB 有 stage.completed，artifact `refresh_pending=1`，旧文件不含 partner_pack stage.completed（文件条目数比 DB 少 1）；
     - 恢复后已完成阶段重试刷新，文件条目数与 DB 一致并清除 pending；
     - 模拟 `_atomic_write_text` 磁盘失败：旧文件逐字保留、pending/error 置位、重试后修复。
   - 全量 unittest 87/87。
7. 版本 **2.8.4**（`AAF/2.8`，`ENGINE_VERSION = 61`）；固定口径不变（43 WP / 179 procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA / 61 IFRS；FSLI 412）。

## 边界

- 原始 procedure `result` 仍不可变；状态仅来自结构化字段。
- 不引入外部品牌、参考编号或来源说明；系统仍是合成演示 / shadow-review 原型，不是审计意见，永不签字。
