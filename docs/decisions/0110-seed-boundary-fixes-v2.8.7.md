# ADR 0110 — v2.8.7：seed 边界修复（合成数据上限对齐、MUS 相等边界命中）

## 背景

v2.8.6 独立复核确认：核心的 seed 分域、持久化、旧设置迁移、逐 engagement 源文件隔离与磁盘 SHA-256 复核均成立，没有新 P1；但发现两个采样/生成边界问题（均为 P2）：

1. **新回归：`system_seed()` 可能返回 `100,000,000`，合成数据模块仍拒绝该值**
   - `app/seeds.py` 范围为 `[1, 100,000,000]`；
   - `app/synthetic.py` 的 `_seed()` 仍检查 `<= 99,999,999`；
   - 触发概率 1/100,000,000，但一旦命中 `seed_engagement`/`reset_engagement` 会抛 `ValueError`；在 reset 场景旧 engagement 已删除，会留下空状态。
2. **原有算法边界：MUS 累计金额恰好等于目标时漏选/选错**
   - `app/sampling_tools.py` 原条件为 `subtotal > next_target`（严格大于）；恰好落在货币单位边界时，目标货币单位属于当前项目，应使用 `>=`。
   - 例：金额 `[10, 40, 30, 20]`、n=2、总额 100、间隔 50、R=100,000,000 → U1=50；第 50 个货币单位在 B（累计 10+40=50），第 100 个在 D（累计 100）。旧代码先跳过 B、在 C（80）命中，第二目标 100 又因严格大于不命中，最终只选 C 一项且对象错误。改为 `>=` 后选中 B、D。

复核另提醒部署迁移：升级前已存在的旧 engagement 仍指向旧共享 `data/synthetic`，若历史文件已被覆盖无法恢复，需要重置重建到新目录；当前本地库已使用 `data/engagements/10/synthetic`，无此问题。

## 决定

1. **合成数据生成 seed 上限与系统 seed 对齐**
   - `app/synthetic.py`：`_seed()` 校验范围改为 `1..100,000,000`（错误文案同步更新）；
   - `generate_synthetic(base_dir, seed=None)` 显式传入最大值 `100,000,000` 与默认系统生成均可用；
   - `ingest.seed_engagement` / `reset_engagement` 在系统随机返回最大值时也能正常生成并写入隔离目录，不留下被删除的空 engagement。

2. **MUS 相等边界归属当前项目**
   - `app/sampling_tools.py`：抽样层命中条件 `subtotal > next_target` → `subtotal >= next_target`；文档字符串与方法学步骤同步为“达到或超过（>=）当前目标”；
   - 语义：第 k 个货币单位落在某个项目内（含该项目最后一分钱），该项目命中；
   - `U1` 仍为 `ceil(J × R / 100,000,000)`，R 范围 1..100,000,000 不变；interval、certainty/MUS/随机选样 seed 分域不变。

3. **测试（`tests/test_system_seeds.py` 扩展到 10 项；全量 97/97）**
   - 新增 `test_system_seed_maximum_is_accepted_by_synthetic_and_reset`：mock `seeds.system_seed` 返回 `100_000_000`，验证新建与 reset 均成功、metadata `synthetic_seed=100_000_000`、`sampling_settings` 两列=最大 seed、reset 后 documents=48、engagement 存在；并直接调用 `generate_synthetic(seed=100_000_000)`；
   - 新增 `test_mus_select_includes_exact_monetary_unit_boundaries`：
     - `[10,40,30,20]`、n=2、R=100,000,000：interval=50、U1=50，sampled 项为 `B,D`，selected_count=2；
     - `[10,40,100]`、n=3、最大值 R：首个间隔边界命中 B，C 进入 100% certainty 层；
     - 边界下方 `49 < 50`：B 不命中，C（80）与 D（100 边界）命中；
   - 全量测试从 95 增至 97（原 87 + 10 system-seed tests）。

4. **文档与迁移说明**
   - 新增本 ADR；ADR 0109 顶部注明两个 P2 已由 v2.8.7 修复；
   - 更新 `README.md`、`README.zh-CN.md`、`AGENTS.md`、`docs/architecture.md`、`docs/audit-methodology.md`、`docs/mus-methodology.md`、`docs/product.md`、`memory/facts.md`、`memory/decisions.md`、`tasks/current.md`、`tasks/handoff.md`；
   - 当前文档中的 MUS 命中条件统一为 `subtotal >= next_target`；版本号 **2.8.7**（HTTP 头 `AAF/2.8`，`ENGINE_VERSION = 61` 不变）；测试数 97/97；
   - 当前事实/文档明确升级提示：v2.8.6 之前创建的旧 engagement 不会自动迁移到 `data/engagements/<id>/synthetic/`；若旧共享文件已被覆盖无法恢复，应重置（`python run_pipeline.py --reset`）以系统 seed 重建隔离快照。

## 边界

- R=100,000,000 时 U1 = J（区间右端点），按 >= 命中恰好覆盖第 J 个货币单位的项目；这是完整区间抽样的合法边界，不是偏差。
- 结构性固定口径保持不变：43 WP / 179 programme procedures / 412 FSLI steps / 16 supporting WPs / 26 artifacts / 135 evidence / 48 documents / 7 exceptions / aggregate USD 306,600；每次 reset 合成单据细节与抽样选择随系统 seed 变化。
- 旧版本已共享覆盖的历史源文件无法恢复；新 engagement 物理隔离且 reviewer 按磁盘 SHA-256 复核。
- 系统仍永不自动签字、不自动出具审计意见；BSL 1.1 源可用 + 商业授权边界不变。
