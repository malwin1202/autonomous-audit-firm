# ADR 0019：MUS 方法学与确定性抽样工具（v0.10.0）

- 日期：2026-12-29
- 状态：已采纳
- 相关：`docs/mus-methodology.md`、`app/sampling_tools.py`、`app/service.py`、`app/server.py`、`app/mcp_server.py`、`app/checklists.py`、`app/exports.py`、`web/app.js`

## 背景

平台需要补齐抽样工具缺口，按 ISA 530 的货币单位抽样思路提供确定性、可复现、可审计的选样能力，并同时覆盖简单随机选样与控制测试属性抽样计划。

## 方法设计

- **两层系统 MUS**：100% certainty 层 + sampled 抽样层；`J = T / n`；首货币单位 `U1 = ceil(J × R / 100,000,000)` 到分；按总体顺序扫描，`amount ≥ J` 进入 100% 层，否则累加 `subtotal`，`subtotal > next_target` 时选中并 `next_target += J`。
- **输入边界**：总体金额必须全为正且同方向；随机起点为 1..99,999,999 的整数；金额用 `Decimal` 精确到分。
- **评价**：100% 层按实际错报；抽样层按 tainting × interval 计算投影错报点估计，不计算统计上限。
- **随机选样**：对每项计算 `SHA-256(seed:index:item_id)` 排序取前 n 项，无放回且可复现。
- **属性抽样计划**：用精确二项分布计算给定置信水平、可容忍偏差率、预期偏差数下的最小样本量。

## 决定

1. 新增模块 `app/sampling_tools.py`：
   - `mus_select(items, sample_size, seed)`：两层系统 MUS 的纯 Python 实现（Decimal；拒绝非正数；seed 1..99,999,999；输出间隔、首货币单位、certainty/sampled 明细、覆盖率等）。
   - `mus_evaluate(selection, audited_values)`：实际/投影错报点估计（100% 层实际错报 + interval × Σ tainting；明确不计算统计下限/上限）。
   - `random_select(items, sample_size, seed)`：seeded SHA-256 排名的无放回随机选样。
   - `attribute_plan(confidence, tolerable_deviation, expected_deviations)`：二项分布属性抽样计划。
   - `build_sampling_report(conn, engagement_id)`：对 96 条手工日记账（USD 3,192,706）运行 MUS（n=20、seed=20251231）与随机选样（n=8）；结果：J=USD 159,635.30，U1=USD 32,328.12，1 个 100% 项（MJ-2025-001，USD 180,000）+ 19 个 sampled 项 = 20 项，覆盖率 29.18%。
2. 接入：
   - `GET /api/engagements/{id}/sampling-tools`（别名 `/sampling`）；`service.get_sampling_tools`。
   - MCP 新只读工具 `sampling_tools_get`（24 → 25）。
   - Planning 视图新增 sampling 区块（MUS 汇总、选中项表、随机选样、方法学步骤、边界）；`Planning_Checklists.xlsx` 新增 `Sampling Tools` 工作表。
   - 清单 S-08（Statistical sampling / MUS）由 not_performed 更新为 addressed；计数变为：Planning 20 addressed / 12 partial / 2 exception / 2 not_performed / 3 N/A / 1 open（gaps 17）；合计 28/23/6/8/3/4（gaps 41）。
   - 文档：`docs/mus-methodology.md` 记录平台抽样方法学、实现与结果；README / AGENTS / docs(product/architecture/audit-methodology) / memory 同步。
3. 边界：纯 Python 确定性实现；MUS 工具只做选样与点估计评价，不是审计意见，系统永不签字；属性抽样计划只是 planning 参考，不替代控制测试结论。

## 验证

- 新增/更新测试：`test_13` 增加 `sampling_tools_get` 断言（96 项、3,192,706、interval 159,635.30、U1 32,328.12、1 certainty MJ-2025-001、19 sampled、20 total、29.18%、random 8、methodology 6 steps）；test_26 更新 S-08 与计数并断言 `Sampling Tools` 工作表；HTTP 测试断言 `/sampling-tools` 与 404；MCP 工具数 25。
- 全量 `unittest` 39 项预期通过；live reseed + restart、/api/health = 0.10.0、浏览器验证 Planning 新采样区块；详见 `tasks/handoff.md`。
