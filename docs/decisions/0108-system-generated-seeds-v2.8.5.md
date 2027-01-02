# ADR 0108 — v2.8.5：系统生成 seed（废除固定 20251231）

> 注：v2.8.5 初版的 MUS seed 区间（10,000,000..99,999,999）只覆盖区间上 90%、合成源文件共享目录、旧 real seed 未迁移，已在 **v2.8.6（ADR 0109）** 修复；当前实现以 ADR 0109 为准。

## 背景

此前平台在三个不同位置使用固定数字 `20251231`：

1. `app/synthetic.py` 的 `_rng()`：用 `random.Random(20251231)` 生成合成客户的部分发票日期/金额、工资明细等；
2. `app/sampling_tools.py` 的 `build_sampling_report()`：MUS 随机起点 `seed = 20251231` 及随机选样 SHA-256 seed；
3. `app/real_analytics.py` 的 `DEFAULT_SETTINGS["seed"] = 20251231`（真实数据影子审计默认抽样 seed，前端设置面板可改）。

固定成日期型的 seed 是可预测的，且让合成演示的抽样选择与数据细节每次都相同；用户明确要求**所有 seed 由系统生成**，不要固定数字；即使每次重置后合成数据与抽样结果发生变化也接受，重新建立测试与文档。

## 决定

1. **统一系统 seed 生成器**
   - 新增 `app/seeds.py`：`system_seed()` 使用 `secrets.randbelow(...)` 生成 8 位整数 `[10,000,000, 99,999,999]`（操作系统 CSPRNG，不是可预测的日期/伪随机默认值）；
   - 运行时代码（`app/`、`web/`）不再出现硬编码 `20251231`。

2. **合成数据生成 seed**
   - `synthetic.generate_synthetic(base_dir, seed=None)`：`seed` 默认由 `seeds.system_seed()` 生成；显式参数只用于测试/复现调用；
   - 生成结果 metadata 增加 `synthetic_seed`；`ingest.seed_engagement` 将其写入 engagement `summary_json.metadata`，并在 `engagement.seeded` 审计日志中记录 `synthetic_seed`、`sampling_seed`、`seed_source`；
   - 每次 seed/reset 都会生成新的合成客户文件（字段结构、43 WP / 179 procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 7 exceptions / aggregate 306,600 等结构性口径仍保持）；
   - `data/synthetic/` 不再跟踪进 Git（加入 `.gitignore`；`git rm --cached`）；克隆后首次运行/重置时在本地生成 48 个源文件，避免每次随机生成都把工作区弄脏。

3. **抽样 seed（合成演示 MUS）**
   - `db.py` 新增 `sampling_settings(engagement_id PRIMARY KEY, seed INTEGER NOT NULL, created_at TEXT)`；
   - `ingest.seed_engagement`/`reset_engagement` 为每个 engagement 生成并保存独立 8 位 `sampling_seed`；删除 engagement 时由 `DEPENDENT_TABLES` 同步清理；
   - `sampling_tools.sampling_seed(conn, engagement_id)` 读取持久化 seed；缺失时（旧库）懒生成并保存；
   - `build_sampling_report()` 使用该 seed（不再 `seed = 20251231`）驱动 `mus_select` 与 `random_select`；`settings` 返回 `random_seed` 与 `seed_source = system-generated (persisted per engagement)`；
   - 同一 engagement 的后续读取/导出/API/MCP 稳定复用同一 seed；重置生成新 seed；样本金额、U1、选中项、抽样层数量（可能 18 或 19 条）与覆盖率随 seed 变化，interval（USD 159,635.30）与 100% 层（MJ-2025-001）保持；
   - `checklists.py` 的 S-08 basis 改为动态使用当前 sampling report 的 seed、interval、选中数、覆盖率；`exports.py` 的 Sampling Tools 工作表与 MCP `sampling_tools_get` 描述同步。

4. **真实数据影子审计 seed**
   - `real_analytics.DEFAULT_SETTINGS["seed"] = None`（None / 空 / auto 表示由系统生成）；
   - `_normalise_settings` 将 `None`/空/`auto` 归一为 `None`，显式整数仍校验 1..99,999,999（用于审计复现/测试）；
   - `compute_analytics` 首次计算（或旧设置缺少 seed）时生成 `seeds.system_seed()` 并写入 `entry_analytics_settings`；后续设置更新会合并保留已保存 seed，不因改 benchmark/sample size 而静默换样；
   - 前端 `/real` 设置面板的 seed 字段改为只读（显示系统已保存 seed），Recompute 请求不再提交 seed；API 仍接受显式 seed 覆盖用于复现；
   - `sampling` 输出增加 `seed_source` 说明。

5. **测试（新增 `tests/test_system_seeds.py`，5 项）**
   - `system_seed()` 为 8 位整数、范围 10,000,000..99,999,999 且多次取值不重复（抽样检查）；
   - `seed_engagement` 持久化 synthetic/sampling seed、审计日志记录 seed；`build_sampling_report` 两次读取同 seed、随机选样同 seed；用保存的 seed 重放 `mus_select` 得到相同 sample；`reset_engagement` 后两类 seed 均更新；
   - 旧 engagement 缺少 `sampling_settings` 行时懒生成并持久化；
   - `_normalise_settings` 默认/auto/显式 seed 与非法 seed 校验；
   - 扫描 `app/*.py`、`web/*.js`、`web/*.html` 不得含 `20251231`。
   - 既有测试中依赖固定 seed/随机合成值的断言改为动态或不变量：
     - PBC-20 schedule total 改为由当次 `payroll_register` 数据集求和；
     - MUS/规划测试断言 seed 范围、持久化、interval 固定、certainty/覆盖率公式一致，不再断言 U1=32,328.12 或 coverage=29.18；
     - 两个真实数据凭证匹配测试先断言默认 seed 为系统生成范围，再显式 `POST {"seed": 12345678}` 固定测试样本以验证匹配逻辑（测试夹具显式 seed，不代表生产默认）；
     - Planning_Checklists.xlsx 测试断言 `System-generated random start (seed)` 与动态 seed 文案，不再断言 29.18；
     - 全量测试 **92/92**（原 87 + 5 新测试）。

6. **版本与验证**
   - 版本 **2.8.5**（HTTP 头保持 `AAF/2.8`，`ENGINE_VERSION = 61` 不变）；
   - 固定结构性口径不变：43 WP / 179 programme procedures / 412 FSLI steps / 16 supporting WPs / 26 artifacts / 135 evidence / 48 documents / 39 ISA / 61 IFRS / aggregate 306,600；
   - 每次 reset 的合成单据日期/金额细节、MUS U1/抽样层/覆盖率与随机选样 8 条会变化；保存的 `synthetic_seed` 与 `sampling_seed` 是复现记录；
   - 交付物、`Planning_Checklists.xlsx`、静态演示快照需按新运行重新生成。

## 边界

- 系统生成不可预测 seed 能避免“固定日期型 seed”带来的可预测选择偏差，是可复现审计抽样的基础；但它本身不等同于完整审计证据或真实审计结论，仍需记录抽样方法、总体完整性、抽样风险、评价与人工判断。合成演示不是真实审计。
- 前端不再允许直接改 seed；API 保留显式 seed 仅用于复现/测试/受控的人工设定。
- 合成数据与抽样的随机变化不改变 `ACTIVE` 结构性固定口径；但任何依赖具体随机单据日期/金额、U1、覆盖率、选中凭证清单的旧示例文字必须改为动态或泛化描述。
- 系统仍永不自动签字、不自动出具审计意见；BSL 1.1 源可用 + 商业授权边界不变。
