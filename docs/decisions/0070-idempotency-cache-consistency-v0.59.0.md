# ADR 0070 — v0.59.0：全流程幂等与缓存一致性——uploads / settings / disposition / finding 任一变化正确失效（GOAL M8.2）

## 背景

v0.25.0 起缓存只校验 engine version + uploads fingerprint；settings 仅存在缓存行 `entry_analytics.settings_json` 中，缓存行被删除、失效或服务重启后 GET 会以默认设置重算（已保存的设置丢失）；settings 相同重复 POST 每次都全量重算；disposition / sampling finding 变化依赖读取时的 `_apply_workflow` 覆盖，但缓存行中持久化的 summary 与 overlay 指纹没有显式一致性校验；重复提交相同的 disposition / finding 仍会改写 `updated_at`。

## 决策

1. **设置单独持久化**：新表 `entry_analytics_settings(engagement_id PK, settings_json, updated_at)`（`entry.ensure_schema` 自动创建）。POST analytics 时归一化并写入该表；GET / 任何无 settings 的重算都读取已保存设置（缺失时回退默认）。`entry.invalidate_analytics` 只删结果缓存，不删设置。`entry_analytics.settings_json` 继续保存当前归一化设置快照。
2. **四要素缓存键**：`cache_key = sha256(engine_version | uploads_fingerprint | settings_hash | workflow_fingerprint)`：
   - `settings_hash` = 归一化后的 settings 的 canonical JSON（`sort_keys=True`）SHA-256；
   - `workflow_fingerprint` = 持久化的候选 disposition 行（ref / status / owner / response / evidence / reviewer_signoff / reviewer_name / signed_off_at）与 sampling findings 行（journal_id / misstatement / note）的 canonical JSON SHA-256；
   - 结果中输出 `cache_key / cache_status / cache / settings_hash / workflow_fingerprint / result_fingerprint / base_computed_at`。
   - `result_fingerprint` = 剔除易变字段（generated_at / cached / cache_status / base_computed_at / cache / result_fingerprint / cache_key）后的 canonical JSON SHA-256，用于验证确定性重算与幂等（同输入 → 同指纹）。
3. **失效规则**：
   - `engine_version` 变化 → 全量失效（`miss_engine_changed`）；
   - uploads 指纹变化 → 全量失效（`miss_uploads_changed`），保留已保存设置；
   - settings 变化（或首次/缓存行被删）→ 全量失效（`miss_settings_changed` / `miss_no_cache`），用新设置重算并保存；
   - 仅 disposition / sampling finding 变化 → 复用缓存的基础结果，仅刷新 workflow overlay（`cache_status=base_hit_workflow_refreshed`，持久化刷新后的结果但保留 `base_computed_at` 原值）；`update_candidate_disposition` / `update_sampling_findings` 写入数据库后立即触发该刷新，随后 GET 命中 `hit` 且 `cached=True`；
   - `GET ?refresh=1`（无 settings）→ 强制重算（`miss_forced_refresh`），仍使用已保存设置。
4. **幂等**：
   - 相同 settings 的重复 POST → 直接命中缓存（`cached=True`，不重算、指纹与 base_computed_at 不变）。
   - 相同 disposition 的重复 POST（状态/owner/response/evidence/signoff/reviewer 全部相同且非 reopen）→ 不写库，返回 `idempotent_noop: true`，`updated_at` 与 workflow 指纹不变。
   - 相同 sampling finding 的重复 POST → 不写库，返回 `idempotent_noop: true`；清空不存在的 finding 同样 no-op；清空后 workflow 指纹与结果指纹回到加入 finding 之前的精确值（可逆）。
   - 缓存行被删除、服务重启或 settings 重新应用后，确定性重算得到相同的 `result_fingerprint` 与 `cache_key`（除 uploads 元数据变化外）。
5. **交付物**：`Boundary` sheet 在 Deliverable provenance 下新增 `Result fingerprint (deterministic)` 与 `Cache status / base computed at` 两行；30 sheets 不变。
6. 版本：`0.59.0` / HTTP 头 `AAF/0.59`；`ENGINE_VERSION` 42 → 43；测试常量 `EXPECTED_APP_VERSION = "0.59.0"`、`EXPECTED_ENGINE_VERSION = 43`。M7.1 测试中对 mock LLM 的 3 处调用前显式删除缓存行（因相同 settings 重复 POST 现在是幂等缓存命中，不再触发 LLM 调用）。

## 验证

- `python -m unittest discover -s tests -t .` → **39/39 OK**。
- test_07 新增 M8.2 全流程断言（`Cache Consistency Ltd`：TB + 2 张手工日记账 GL）：
  - 初始 GET `cached=True` / `cache_status=hit`，缓存元数据齐全（64 位 cache_key 等）；重复 GET 全部指纹、base_computed_at、generated_at 相同。
  - POST `statutory_tax_rate=20` → `cached=False`、`cache_status=miss_settings_changed`、settings_hash / cache_key / result_fingerprint 改变、税会调节可用；再次相同 POST → `cached=True` 且指纹与 base_computed_at 相同；随后 GET 保持税率 20 与相同 result_fingerprint。
  - 直接删除 `entry_analytics` 行 → GET `cached=False` / `miss_no_cache`，但仍用已保存税率 20 重算，`result_fingerprint` 与 `cache_key` 与 POST 后完全一致。
  - 直接改 TB 上传行 sha256 → GET `cached=False` / `miss_uploads_changed`、uploads_fingerprint 与 cache_key 改变、设置仍为 20；再次 GET 命中且指纹稳定。
  - disposition 改为 Queried → GET `cached=True`、`base_computed_at` 与 `generated_at` 不变（基础结果复用）、workflow_fingerprint 与 result_fingerprint 改变、`disposition_summary.queried=1`、summary 同步；重复相同 POST → `idempotent_noop=True`，GET 指纹不变。
  - sampling finding 写入 → `cached=True`、base_computed_at 不变、recorded_count=1、summary 同步、workflow 与 result 指纹改变；重复相同 POST → no-op、指纹不变；清空 finding → recorded_count=0 且 workflow_fingerprint / result_fingerprint / cache_key 精确回到加入 finding 之前；未选中日记账 400。
  - Boundary sheet 含 Result fingerprint 行与 `hit / <base_computed_at>` 行，30 sheets。
- Live 重启冒烟：见 `tasks/handoff.md` v0.59.0 条目。

## 边界

- 缓存与设置只存本机 SQLite；`result_fingerprint` 仅用于一致性验证，不是审计证据或意见；幂等 no-op 仅针对完全相同的状态字段；合成 #10 口径与产物不变，系统永不签字。
