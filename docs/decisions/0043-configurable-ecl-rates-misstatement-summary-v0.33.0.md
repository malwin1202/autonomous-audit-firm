# ADR 0043 — v0.33.0：可配置 ECL 矩阵利率 + ISA 450 式未更正错报汇总指标

- 日期：2026-12-30
- 状态：Accepted
- 背景：用户要求加速推进到 maximum / 100% 自动化（机械工作全部自动，人只做判断与签字）。本版先落地两项“可信度与可配置性”缺口：ECL 固定 illustrative 利率改为可配置矩阵；异常处置（Accepted）与 MUS 抽样评价（projected）合并为 ISA 450 式未更正错报汇总指标并在 UI / sheet / memo 展示。

## 1. 可配置 ECL 矩阵利率（`settings.ecl_rates`）
- `DEFAULT_SETTINGS["ecl_rates"] = {}`；`_normalise_settings` 接受 JSON 对象 `{ageing bucket: percentage 0–100}`，别名规范化（current / 0-30 / 1-30 / 31-60 / 61-90 / 90+ / over 90 / 91-180 / over 180 / 180+ / >90 / >180）为 5 个标准桶 `current / 0-30`, `31-60`, `61-90`, `91-180 or over 90`, `over 180`；未知桶 / 非对象 / 非数值 / 超出 0–100 → ValueError → HTTP 400。
- `_ecl_indication(tables, statements, cfg)` 用 `cfg["ecl_rates"]` 覆盖默认桶利率（百分比 → 小数）；输出新增 `rates_source`（`illustrative default` 或 `settings.ecl_rates`）、`custom_rates_applied`；note 动态列出实际应用利率（自定义时列出 5 桶%）；sheet 区块标题与 memo 段落按来源切换（自定义时 memo 写 `custom ECL matrix rates from settings.ecl_rates ... rates applied ...`）。仍非 IFRS 9 计量（无 forward-looking / PD / LGD），仅是 ageing-bucket 指示矩阵。
- UI `#set-ecl` JSON 文本框（settings panel）与 Recompute payload 接入。

## 2. ISA 450 式未更正错报汇总指标（`_misstatement_summary`）
- 在 `_apply_workflow` 每次叠加处置/抽样 finding 后计算：`accepted`（Accepted dispositions）项目列表/数量/总额 + `sampling_evaluation` 的 known / projected total + proposed adjusting journals profit impact（单列，不并入）+ `combined_indicator = accepted_total + sampling_projected_total`；与整体/performance/trivial materiality 比较得 `conclusion_level`：none / not_compared / below_trivial / below_performance / below_overall / at_or_above_overall，并生成结论文案与 note（ISA 450-style indicator only，可能重叠，不是统计汇总，不含税/过账影响，不是完整未更正错报汇总，不是审计结论）。
- 输出 `result.misstatement_summary`；summary 新增 `misstatement_accepted_total / misstatement_combined / misstatement_level`；Summary sheet 行；Substantive Tests sheet 末部 “Misstatement summary” 区块（数量/金额、抽样已知与推断、拟议调整影响、combined、materiality 三档、结论级别与文案、Accepted 明细）；memo 段；`/real` 面板 `Uncorrected misstatement summary (ISA 450-style indicator)`（pill 颜色 + kv + Accepted 明细表）。

## 3. 验证（39/39；30 sheets；ENGINE_VERSION = 19）
- test_07：engine 18 → 19（4 处）；an17 场景追加 custom ECL：非法 bucket / 150% / 非对象 → 400；`{"current": 10, "90+": 50}` → allowance 7,000.00、weighted 23.33%、rates_source settings.ecl_rates、custom_rates_applied、AR-ECL 候选 7,000、settings/summary、note 5 桶%、自定义 memo 文案；重置 `{}` → 2,700.00 / illustrative default。
- an15 工作流场景：after sampling finding (JV-1003 2,500 → projected 3,650) `misstatement_summary` accepted 1 / accepted_total = ref_b amount / sampling_known 2,500 / projected 3,650 / combined acc+3,650 / level at_or_above_overall / summary 3 字段；清空 finding 后 accepted 1 / projected 0 / combined acc / level 按 acc 与 PM 阈值；Substantive Tests 5 行 + Accepted 明细行；memo `Misstatement summary (ISA 450-style indicator): accepted dispositions 1 totalling ..., sampling projected misstatement 0.00; combined indicator ... (...)`。
- `ast.parse`、`node --check`、CJK/BOM 扫描通过；版本 **0.33.0 / `AAF/0.33`**。

## 4. 仍未做 / 边界
- ECL 仍不是 IFRS 9 三阶段模型 / 无 PD×LGD×EAD / 无 forward-looking；折旧仅直线法；税会仅 rate reconciliation；收入截止仅日期比对；持续经营非 ISA 570；抽样推断无统计上限与 tainting 上限（MUS 点估计）；misstatement summary 不自动生成调整分录 / 不自动改报表。
- 复杂合并：商誉未过账 SFP、无合并现金流量表 / 递延税 / 分步收购 / full goodwill；多父行跨页表头仍不支持；
- 对外发送函证 / 客户请求：平台本地、不自动发邮件；法域本地化按用户要求暂不做；完整 IFRS 附注全文/政策/判断与估计仍需人工；系统永不签字，交付物均为草稿。
