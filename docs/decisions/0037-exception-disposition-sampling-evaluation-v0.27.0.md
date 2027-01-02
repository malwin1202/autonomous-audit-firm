# ADR 0037 — v0.27.0：例外事项处置流程（Open → Queried → Replied → Cleared / Accepted + 复核签核）+ 抽样评价与错报推断

- 日期：2026-12-30
- 状态：Accepted
- 背景：外部 review（v0.23.0）在必须修复项与文档数字解析 / 科目映射之后列出的下一批中优先级最高的两项：（1）例外候选没有状态流转（open → 已回复 → 附证据清销 → 复核签核）；（2）抽样只做选样，没有评价样本结果、推断错报、与 materiality 比较。本版完整实现两项（后端持久化 + API + UI + 工作簿 + memo + 测试 + 文档）。

## 1. 例外事项处置流程

- **状态**：`Open`（默认）、`Queried`（已向客户 / 管理层询问）、`Replied`（已收到回复）、`Cleared`（附证据清销）、`Accepted`（接受为错报 / 调整事项）。`DISPOSITION_STATUSES`；响应中大小写不敏感规范化。
- **允许流转**（严格顺序 + 可退回询问）：`Open → Queried`；`Queried → Replied | Open`；`Replied → Cleared | Accepted | Queried`；`Cleared → Replied`；`Accepted → Replied`。其它流转返回 400 并说明允许的下一步。
- **必填校验**：目标状态 `Replied / Cleared / Accepted` 必须有 `response`（回复 / 解释）；`Cleared` 必须有 `evidence`（证据引用：文件名 / 文档 / 备注引用）；`reviewer_signoff = true` 只允许在 `Cleared` 或 `Accepted` 且必须提供 `reviewer_name`（人工复核人）；签核后记录 `signed_off_at` 并**锁定**，后续修改返回 400，需显式 `reopen: true` 重新打开（状态回 `Replied`、清除签核、response 前加 "Reopened after reviewer sign-off."）。
- **持久化**：`entry.py ensure_schema` 新表 `entry_candidate_dispositions(id, engagement_id, ref, status, owner, response, evidence, reviewer_signoff, reviewer_name, signed_off_at, created_at, updated_at, UNIQUE(engagement_id, ref))`。
- **叠加而非重算**：`_apply_workflow(conn, engagement_id, result)` 每次读取 / 计算时用 DB 行覆盖 `candidates[].disposition = {status, owner, response, evidence, reviewer_signoff, reviewer_name, signed_off_at, updated_at}`（无记录 = Open），生成 `result.disposition_summary = {total, open, queried, replied, cleared, accepted, signed_off, unresolved (= open+queried+replied), statuses, note}`；缓存结果同样在返回前叠加（`cached` 分支与写入前都调用），所以处置不要求重算分析。
- **API**：`POST /api/entry/engagements/{id}/candidates/{ref}/disposition` body `{status?, owner?, response?, evidence?, reviewer_signoff?, reviewer_name?, reopen?}`；校验 ref 存在于当前候选；返回 `{candidate_ref, disposition, disposition_summary}`；非法 → 400。
- **输出**：`summary` 新增 `dispositions_total / open / queried / replied / cleared / accepted / signed_off / unresolved`；Summary sheet 行；`Exception Candidates` sheet 增表头 `Disposition / Owner / Response / Evidence / Reviewer sign-off`（15 列）与 disposition 汇总行；memo 段 `Exception dispositions: N candidate(s) - open ..., queried ..., replied ..., cleared ..., accepted ...; X signed off by the reviewer; U unresolved.`；`/real` Risk & Exception Candidates tab：候选表增 5 列 + `Update exception disposition` 面板（候选、状态、owner、reviewer、签核、response、evidence → Save → 重新拉取 analytics 并刷新）。
- **边界**：签核只是本 shadow-review 工具内记录的人工决定，不是审计意见、不是法定审计档案签署；系统永不代签；UI 不限制只能合伙人签核（由流程 / 人工控制）；Accepted 不会自动生成调整分录（调整仍走 adjustments 数据集）。

## 2. 抽样评价与错报推断（MUS 点估计）

- **持久化**：新表 `entry_sampling_findings(id, engagement_id, journal_id, misstatement, note, updated_at, UNIQUE(engagement_id, journal_id))`。
- **API**：`POST /api/entry/engagements/{id}/sampling/findings` body `{items:[{journal, misstatement, note}]}`（也接受单个 `{journal, misstatement, note}`；`misstatement: null / ""` 删除该项）。校验：`journal` 必须在当前选中样本；`misstatement` 为有限数且 `|misstatement| ≤ item.amount + 0.01`；note ≤ 500 字符；非法 → 400。返回 `{sampling_evaluation, summary{...}}`。
- **评价 `_sampling_evaluation(sampling, findings, mat)`**：对每个选中项 `recorded = finding exists`；按 stratum 分组（`100% certainty` / `sampled`）；用 `sampling_tools.mus_evaluate(selection, audited_values)`（audited = book − misstatement）：
  - 100% certainty 层：实际错报（book − audited）；无抽样推断。
  - sampled 层：`tainting_rate = misstatement / book`，projected = `tainting_rate × interval`；`projected_total = certainty actual + Σ(sampled tainting × interval)`（点估计，**无统计上限**）。
  - `known_misstatement` = 所有 recorded 项实际错报合计；`projected_additional = projected_total − known_misstatement`。
  - 输出 `{available, method, selected_count, recorded_count, items:[{id, amount, stratum, selection, misstatement|null, note, recorded, tainting_rate, projected_misstatement}], known_misstatement, projected_total_misstatement, projected_additional, certainty_misstatement, projected_sampled_misstatement, sum_tainting_rates, interval, overall_materiality, performance_materiality, trivial, conclusion_level, conclusion, note}`。
  - **结论等级**（按 |projected_total|，仅当有 recorded 项）：`pending`（无 recorded）→ "No misstatements recorded ... unsampled population remains untested"；`not_compared`（无可比 materiality）；`below_trivial`（≤ clearly trivial）；`below_performance`（< performance）；`below_overall`（< overall）；`at_or_above_overall`（≥ overall）。每级给出对应 deterministic 结论文案（考虑未更正错报汇总 / 追加程序 / 要求调整）。**不是审计意见 / 不是最终结论**。
- **输出**：`result.sampling_evaluation`；`summary` 新增 `sampling_evaluation_available / sampling_recorded_misstatements / sampling_estimated_misstatement / sampling_evaluation_conclusion`；Summary sheet 行；`Sampling` sheet 追加 Sampling evaluation 区（方法、recorded/selected、known、projected total、projected additional、materiality、conclusion level / conclusion、逐项表 Journal / Amount / Stratum / Recorded misstatement / Tainting rate / Projected misstatement / Note）；memo 段；`/real` Journal Analytics tab 新增 `Sampling evaluation & misstatement projection` 面板（每选中项 misstatement + note 输入框 → Save sampling evaluation → 刷新；显示结论 pill、已知 / 推断错报、materiality 对比）。
- **边界**：MUS 点估计（certainty 实际 + sampled tainting×interval），不计算统计上限 / 置信区间；不评价未抽取总体；不处理随后发现的其他错报、税务或过账影响；shadow-review 辅助，不是审计结论也不是审计意见。

## 3. 验证（39/39）

- Vouch & Fluctuation Ltd（eng15）场景追加：
  - 初始 `disposition_summary`：total = open = unresolved = 9（候选数），其余 0；首候选 disposition.status Open；`sampling_evaluation`：available、selected 3、recorded 0、known 0、projected 0、level pending；items = JV-1001/JV-1002 30,000（100% certainty）、JV-1003 12,500（sampled）。
  - 处置：Open→Cleared 直接 → 400；Open→Queried 200；Queried→Replied 无 response → 400；带 response → 200；Replied→Cleared 无 evidence → 400；带 response + evidence "Support pack p.2" + owner "Engagement team" + reviewer_signoff true + reviewer_name "Review Partner" → 200，disposition 字段与 signed_off_at；summary cleared 1 / signed_off 1 / unresolved 8；已签核再改为 Replied → 400（locked）；第二候选 Open→Queried→Replied→Accepted → Accepted（未签核）；GET analytics cached True，summary total 9 / cleared 1 / accepted 1 / signed_off 1 / unresolved 7；candidate dispositions 精确。
  - 抽样评价：POST findings JV-1003 misstatement 2500（note "Expense unsupported"）、JV-1001 0（"Agreed to support"）→ recorded 2、known 2500、interval 18,250、tainting 0.2、projected sampled 3,650、projected additional 1,150、projected total 3,650、level at_or_above_overall、overall 2,000 / PM 1,500 / trivial 100；JV-1001 certainty projected 0；JV-1002 recorded False；summary 3 字段；JV-2001（不在样本）→ 400；JV-1003 misstatement 20000（>12,500）→ 400；清空 JV-1003 → recorded 1、known 0、projected 0、level below_trivial。
  - 工作簿 28 sheets；Exception Candidates sheet 15 列表头 + C-01 行 Cleared / Engagement team / response / Support pack p.2 / "Review Partner"；Sampling sheet 含 evaluation 区行（Recorded items / selected 1 / 3、Projected total misstatement 0.0、Conclusion level below_trivial）；memo 含 `Exception dispositions: 9 candidate(s) - open 7, queried 0, replied 0, cleared 1, accepted 1; 1 signed off by the reviewer; 7 unresolved.` 与 `Sampling evaluation (MUS point-estimate projection, not a statistical upper limit): 1 of 3 selected item(s) with recorded misstatement; known misstatement 0.00; projected total misstatement 0.00; conclusion: Projected misstatement is below clearly trivial ...`。
- 既有断言：`engine_version` 12 → 13（4 处）；sheet 数仍 **28**；既有工作表 / memo 断言未受影响（新增行 / 段落为追加）。
- 手测 probe（Workflow Probe Ltd）：9 候选 / 初始 Open；JV-1003 misstatement 2,500 → projected 3,650（0.2 × 18,250）、at_or_above_overall；流转非法 / 锁定 / 证据必填全部按预期；sheets 28；memo 两段含。
- `ast.parse`、`node --check web/real.js web/home.js web/app.js`、CJK/BOM 扫描通过；版本 **0.27.0 / `AAF/0.27`**；`ENGINE_VERSION = 13`。

## 4. 仍未处理（review backlog）

- 凭证 / 凭单多要素核对（日期、对手方、PO、后续回款）；更多实质性程序（折旧重算、租赁表、减值 ECL、存货 NRV、收入截止、银行余额调节、税会调整）；持续经营 / 期后事项数据驱动压力测试；完整 IFRS 披露附注；对外发送函证 / 客户请求；复杂合并结构；管理建议书 / 管理层声明 / KAM 草稿；多列 / 跨页表格结构解析；法域本地化（用户要求暂不做）。
- 仍不是审计意见 / 法定审计档案，不签字；模型仅 assistive；合成 #10 不变。
