# ADR 0109 — v2.8.6：系统 seed 复核修复（MUS 全区间、抽样分域、源文件隔离与磁盘重哈希、旧设置迁移）

> 注：v2.8.6 之后复核发现两个 P2 边界问题（合成数据 seed 上限 `100,000,000` 被拒绝、MUS 相等货币单位边界漏选），已在 **v2.8.7（ADR 0110）** 修复。

## 背景

v2.8.5 改为系统生成 seed 后，独立复核发现 2 个 P1 和 1 个旧数据迁移问题：

1. **MUS 随机起点只覆盖区间的上 90%**：`app/seeds.py` 生成 `10,000,000..99,999,999`，代入 `U1 = ceil(J × R / 100,000,000)` 后 U1 只落在约 `[0.1J, J]`，最早的约 10% 货币单位永远不会被选中；手工日记账 MJ-2025-002 的入样概率被压低（约 30.7% vs 理论约 37.6%）。同一个 `mus_select` 也用于真实数据影子分析。
2. **共享 `data/synthetic` 覆盖旧 engagement 源文件，证据验证假通过**：新 engagement/重置重写同一目录；旧记录仍指向同一路径，但旧 engagement 的 7/48 文件已被新 seed 内容覆盖；reviewer 仅检查 `evidence.sha256 == documents.sha256` 并检查路径存在，没有重新计算磁盘文件哈希，导致仍报告 135/135 全部通过。
3. **旧真实数据设置可能永久保留 `seed=20251231`**：旧版 `entry_analytics_settings.settings_json` 若已保存 `"seed": 20251231`，新请求只改 `sample_size` 时合并后仍保留旧值；前端 seed 输入改为只读且不再提交，普通界面无法替换。
4. 非阻断项：合成数据随机化超出 MUS 范围（用户明确要求所有 seed 都由系统生成，保留）；部分当前事实/任务文档仍把 `seed=20251231`、`U1=32,328.12`、`29.18%` 写成当前结果；需同步。

复核另确认：92/92 测试通过；独立 30 次全新 seed 流程全部到达等待合伙人决定，7 条异常/2 High/推定收入高估 USD 306,600/135 证据/勾稽一致；不需要因随机化回滚整个演示，但需保留显式 seed 回归测试与结构性不变量测试。

## 决定

1. **MUS 取完整区间（全区间均匀映射）**
   - `app/seeds.py`：`SEED_MIN = 1`、`SEED_MAX = 100_000_000`，`system_seed()` 用 `secrets.randbelow(100_000_000) + 1`；
   - `mus_select` 接受 `R ∈ [1, 100,000,000]`；`U1 = ceil(J × R / 100,000,000)`：
     - `R=1` → 最低约 USD 0.01；`R=100,000,000` → `U1 = J`；
     - 覆盖整个 `(0, J]`，不再截掉前 10%；
   - 同步更新真实数据 `_normalise_settings` / `_sampling` 的 seed 校验范围与错误文案；前端仍只读，seed 由系统生成；
   - 文档/常量不再把“8 位数字外观”当作统计约束。

2. **MUS 与随机选样 seed 明确分域并分别持久化**
   - `sampling_settings` 增加 `random_seed INTEGER`；`db.init_db` 对旧库自动 `ALTER TABLE ADD COLUMN` 迁移；
   - `ingest.seed_engagement` 生成两个独立系统 seed：`seed`（MUS）与 `random_seed`（简单随机选样），并写入 `sampling_settings`；`engagement.seeded` 审计日志记录 `sampling_seed`、`random_sampling_seed`、`seed_source`；
   - `sampling_tools._ensure_sampling_seeds(conn, engagement_id)` 统一读取/懒生成并持久化两列（兼容旧库/空列）；提供 `sampling_seed()` 与 `random_sampling_seed()`；
   - `build_sampling_report` 使用 `mus_seed` 驱动 MUS、`random_seed` 驱动 `random_select`；`settings` 输出 `mus_seed`、`random_selection_seed`、`seed_source`；`mus.seed` 与 `random_selection.seed` 分别可复现各自选择；
   - 缺任一 seed 时只补缺失列，不覆盖已有列。

3. **合成源文件按 engagement 物理隔离 + 实际磁盘哈希验证**
   - `ingest.py`：移除全局共享写入；数据目录改为 `data/engagements/<engagement_id>/synthetic/`（`ENGAGEMENTS_DIR`）；新 engagement 先写入 `ENGAGEMENTS_DIR/_pending/<uuid>`，插入 engagement 行取得 id 后移动到 `engagements/<id>/synthetic`；重置复用 id 时只清理/重建该 id 的目录；
   - `delete_engagement` 同步删除 `data/engagements/<id>/`（与 artifacts 一起清理）；`.gitignore` 忽略 `data/engagements/`（保留旧 `data/synthetic/` 忽略条目）；
   - `reviewer._verify_evidence` 对异常级证据与全量 135 条证据均实际读取 `documents.filepath` 对应磁盘文件并计算 SHA-256：
     - 路径缺失/文件不存在/磁盘哈希与登记 `documents.sha256` 不一致都记为问题，`all_ok=False`；
     - 使用按路径缓存避免重复读文件；异常级同样校验磁盘哈希；
     - 任何旧源文件被覆盖/篡改都会被复核检查发现，不再“只看数据库登记值”。
   - 旧版本已创建且共享 `data/synthetic` 的 engagement 无法恢复已覆盖源文件；本地合成演示通过 `--reset` 重新生成到隔离目录（真实数据上传本来就在 `data/uploads/entry_<id>/` 独立存储）。

4. **旧真实数据 analytics 设置迁移**
   - `real_analytics.SETTINGS_SCHEMA_VERSION = 2`，`DEFAULT_SETTINGS["settings_schema"] = 2`；
   - `_migrate_stored_settings(stored_cfg)`：schema < 2 且 `seed == 20251231` → `seed=None`（自动/系统生成）；保留其他显式旧 seed；标记 schema=2；schema=2 的设置不再迁移；
   - `compute_analytics`：
     - 先迁移读取到的旧设置；若请求 `settings` 不为空，与迁移后的 stored 设置合并（保留已有 seed 字段，除非请求显式提供/auto）；
     - 若最终 `seed` 为空 → 用 `seeds.system_seed()` 生成并写入 `entry_analytics_settings`；
     - 迁移后的设置与生成的新 seed 立即持久化；后续 GET 复用；改 benchmark/sample_size 不会静默换 seed；
   - 显式 `{"seed": 12345678}` 仍接受（范围 1..100,000,000）用于复现/测试；`{"seed":"auto"}`/空变为系统生成；
   - 前端 `/real` seed 保持只读、Recompute 不提交 seed；旧库通过迁移自动修复，无需用户手动清缓存。

5. **测试（`tests/test_system_seeds.py` 扩展到 8 项；全量 95/95）**
   - 全区间映射：`system_seed()` 范围 1..100,000,000；`mus_select` 以 R=1/50,000,000/100,000,000 分别得到 U1=0.01/500/1000（示例总体）；非法 0、-5、100,000,001 被拒绝；
   - 两个 seed 持久化、审计日志记录、重复读取稳定、用保存 MUS seed 重放得到相同 sample、reset 后 synthetic/MUS/random 三种 seed 均变化；
   - 旧库懒生成、旧行 `random_seed=NULL` 只补随机 seed 不覆盖 MUS seed；
   - `_normalise_settings` 默认/auto/显式/非法校验（上限 100,000,000）；
   - `_migrate_stored_settings`：旧 `seed=20251231` → None；旧非默认 seed 保留；schema 2 不迁移；合并 `{"sample_size": 30}` 后仍为 auto；
   - 真实旧设置集成测试：直接向 `entry_analytics_settings` 写入 `{"seed": 20251231, "sample_size": 20}`，调用 `compute_analytics(..., {"sample_size": 25})` 后系统生成并持久化新 seed（本测试 mock system_seed=42424242），设置更新后种子不变；
   - 隔离与篡改检测：创建 A 跑完整流程（48 个源文件 / 135 条证据）、再创建 B，断言 A/B 目录不同、A 的 48 文件字节未被 B 覆盖；A reviewer 135/135 通过；篡改 A 的 `sales_invoices.csv` 后 reviewer `all_ok=False` 且报 `source file hash does not match`，B 仍通过；
   - 运行时硬编码检查：`app/*.py`、`web/*.js`、`web/*.html` 不含 `20251231`（`real_analytics.py` 仅允许旧设置迁移判断这一处）；
   - 既有测试适配：SYNTHETIC_DIR → ENGAGEMENTS_DIR；sampling settings 字段改为 mus_seed/random_selection_seed；范围 1..100,000,000；`test_25` 源文件路径改为 `ingest.engagement_synthetic_dir(self.eid)`；其余随机断言保持不变量/动态计算。

6. **文档与版本**
   - 版本 **2.8.6**（HTTP 头仍 `AAF/2.8`，`ENGINE_VERSION = 61` 不变）；
   - 当前事实/任务文档（`README.md`、`README.zh-CN.md`、`AGENTS.md`、`docs/architecture.md`、`docs/audit-methodology.md`、`docs/mus-methodology.md`、`docs/product.md`、`memory/facts.md`、`tasks/current.md`、`tasks/handoff.md`）同步：
     - 数据目录 `data/engagements/<id>/synthetic/`（Git 忽略；旧 `data/synthetic` 不再使用）；
     - seed 范围 1..100,000,000、MUS 全区间、MUS/随机选样 seed 分域、磁盘重哈希验证、旧设置 schema 迁移；
     - 清理/标注历史文档中把固定 seed 数字当作当前结果的表述（历史 ADR 保留旧值）。
   - 固定结构性口径不变：43 WP / 179 procedures / 412 FSLI / 16 supporting WPs / 26 artifacts / 135 evidence / 48 documents / 7 exceptions / aggregate USD 306,600；每次 reset 合成单据细节、MUS U1、抽样层数量/选中项/覆盖率随系统 seed 变化。

## 边界

- 系统生成的不可预测 seed 可避免日期型固定 seed 的可预测选择偏差，但抽样本身不等于完整审计证据或审计结论；仍需记录总体完整性、抽样方法、评价与人工判断。合成演示不是真实审计。
- 旧版本已共享覆盖的 `data/synthetic` 历史 engagement 无法恢复原文件；只能通过重置重建到隔离目录。此变更后新 engagement 之间物理隔离，reviewer 以磁盘实际哈希为准。
- 合成数据随机化范围仍大于 MUS（用户明确要求全 seed 随机化）；以每次 seed/reset 的结构不变量测试与隔离快照控制风险。
- 系统仍永不自动签字、不自动出具审计意见；BSL 1.1 源可用 + 商业授权边界不变。
