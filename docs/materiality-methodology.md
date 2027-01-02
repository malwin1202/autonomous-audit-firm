# Materiality 方法学

> 实现：`app/engine.py`、`app/real_analytics.py`、`app/supporting_workpapers.py`、`app/isa.py`、`app/programme.py`、`app/checklists.py`。
> 依据：ISA 320（计划与执行审计中的重要性）、ISA 450（评价审计过程中识别出的错报）及一般审计实践。
> 边界：本平台输出为审计执行与底稿草稿支持，不构成审计意见、不是合规认证；系统永不签发报告或签字。

## 1. 总体框架

平台把重要性拆成三层阈值：

- **Overall materiality（OM）**：财务报表整体重要性；
- **Performance materiality（PM）**：为未发现错报留出缓冲的执行重要性；
- **Clearly trivial threshold（CT）**：明显微小错报的临界值。

三条路径协同工作：

1. **合成演示路径**：使用固定合成数据与固定基准，保证演示口径稳定可复现；
2. **真实数据影子分析路径**：从上传的 trial balance 动态识别可用 benchmark，允许通过 settings 覆盖基准与百分比；
3. **复核与质量路径**：Reviewer 独立重算重要性、检查阈值一致性，checklists 与审计程序把重要性判断落到工作底稿。

## 2. 合成演示路径

### 2.1 计算口径

`engine.materiality_plan(tb_rows)` 以营业收入（科目 4000）为基准：

- Revenue = **USD 18,000,000**；
- Overall materiality = Revenue × **1.0%** = **USD 180,000**；
- Performance materiality = Overall × **75%** = **USD 135,000**；
- Clearly trivial = Overall × **5%** = **USD 9,000**。

该结果写入 engagement 的 `materiality_json`，供后续程序、异常分类、复核与导出使用。

### 2.2 支撑底稿

`NPIL - Materiality and risk assessment 2025` 在固定口径之外补充：

- **Benchmark 比较**：
  - Revenue 1.0% = 180,000（选定）；
  - Profit before tax 5.0% = 80,414；
  - Total assets 1.0% = 124,083；
  - Net assets 2.0% = 143,166；
- **±10% 收入敏感性**：OM 162,000–198,000；PM 121,500–148,500；CT 8,100–9,900；
- **11 项风险矩阵**：5 项 significant/fraud、2 项 significant/other、2 项 higher、2 项 normal；
- **气候相关定性评估**：法规、转型风险、物理风险、估计/披露影响 4 问与结论（desk-based 定性判断，无情景模型）。

### 2.3 异常分类与复核

`engine.classify_misstatement` 按金额分为四档：

| 条件 | 分类标签 |
| --- | --- |
| amount ≥ OM | Material (>= overall materiality) |
| PM ≤ amount < OM | Above performance materiality |
| CT ≤ amount < PM | Below performance materiality — aggregate |
| amount < CT | Clearly trivial |

- `WP-10` / Reviewer 的 **RV-02 Materiality recomputation** 会从 trial balance 独立重算并与持久化结果比较，阈值不一致时进入复核；
- `WP-16` 包含 **Materiality revision assessment（ISA 320 para 14）**，记录实际结果与基准复核；
- Planning checklists 的 S-01–S-04 覆盖 OM 确定、PM/CT、修订考虑与特定项目重要性考虑；
- 当前合成路径固定采用 revenue 基准，支撑底稿中的其他 benchmark 金额为演示性比较信息，不参与自动切换。

## 3. 真实数据影子分析路径

### 3.1 候选与选择

`real_analytics._materiality(tb, key_figures, settings)` 从 trial balance 提取 key figures，并按固定顺序生成候选：

| 候选 benchmark | 默认百分比 |
| --- | --- |
| Revenue | 1.0% |
| Profit before tax | 5.0% |
| Total assets | 1.0% |
| Net assets | 2.0% |

- 仅保留金额存在且为正的候选；
- `settings.benchmark = "auto"`（默认）时选择**第一个可用候选**（通常为 revenue）；
- 可显式指定某个候选；不存在的候选会返回不可用原因；
- `settings.rate` 可覆盖选定候选的 overall 百分比（小数，例如 `0.015` 表示 1.5%）。

### 3.2 派生阈值与取整

- `performance = overall × settings.performance_pct`（默认 **0.75**）；
- `trivial = overall × settings.trivial_pct`（默认 **0.05**）；
- 结果按金额两位小数取整（`_r`），没有千位/百位取整，也没有最低金额兜底；
- API/MCP 返回候选列表、选中 benchmark、overall / performance / trivial 及说明。

### 3.3 在工作底稿与分析中的使用

- 生成通用底稿 **Materiality and risk assessment**，展示候选、选中基准、阈值与说明；
- 阈值用于分析规则（例如 JE-10 使用 PM 识别达到执行重要性的手工日记账）及部分程序说明/导出；
- 真实数据影子分析同样受 Reviewer 与边界说明约束：输出是复核线索与草稿，不是审计意见。

## 4. 质量验证与边界

- 合成路径的三层阈值固定（180,000 / 135,000 / 9,000），由测试、Reviewer 重算与 live 验收基准共同保护；
- 真实路径的 benchmark/rate 覆盖与百分比校验在服务层有输入验证（例如 percentages 范围、rate 格式）；
- 边界：
  - 计划值与当前值的比较通过可选的 ±20% update assessment 实现（`settings.planning_benchmark_amount`）；未提供 planning benchmark 时标记 unavailable，不虚构 plan 值；
  - 特定项目重要性目前只在 checklist 层面考虑，不自动计算单独的 specific materiality；
  - 前期错报评价未作为独立表格自动化；
  - 合成路径的 benchmark 比较是固定演示内容，不替代项目组的职业判断；
  - 所有输出均不构成审计意见，系统永不签字。

## 5. 可扩展设计方向

在不改变现有合成口径且不改 UI 的前提下，后续可按确定性、可测试的方式增强：

1. **风险区间与调整因素**：为每个 benchmark 配置 Low/Moderate/High 百分比区间和负面调整因素，并输出落入的风险档位；
2. **更新重要性比较扩展**：在现有 ±20% assessment 基础上支持多次修订、最终审定值与理由留痕；
3. **特定重要性**：对敏感披露或特定交易单独计算 lower materiality，并保留理由；
4. **前期错报表**：记录前期未更正错报与本期首次发现的前期错报，按前期重要性评价；
5. **取整与兜底规则**：按币种与规模配置取整单位及最低金额，减少手工判断误差。

任何新增机制都应继续保持输入可追溯、计算可重放、结果只作为审计支持而不是审计结论。
