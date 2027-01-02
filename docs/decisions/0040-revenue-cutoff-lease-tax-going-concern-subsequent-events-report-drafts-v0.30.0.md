# ADR 0040 — v0.30.0：收入截止测试、租赁 PV 重算、税会调节、持续经营压力 / 敏感性、期后事项扫描 + 报告草稿（管理建议书 / 管理层声明 / KAM）

- 日期：2026-12-30
- 状态：Accepted
- 背景：外部 review（v0.23.0）backlog 的下一批：实质性程序（收入截止、租赁表、税会调整）、持续经营 / 期后事项数据驱动、报告草稿（管理建议书 / 管理层声明 / KAM）。本版完整实现这些确定性组件（仍不做完整 IFRS 附注整套生成、对外发函 / 复杂合并 / 多列跨页表格解析 / 法域本地化，留待后续并明确记录）。

## 1. 收入截止测试（`_revenue_cutoff`）

- 输入：GL journals（收入类账户代码 / 名称来自 TB 分类 income，或 description 含 sales invoice / sales revenue / revenue recognised / turnover）、`document_facts`、year-end、materiality。
- 对每个 revenue journal（total = journal 总额、date、description）：与文档事实按 amount（±0.01）或 identifier（出现在 journal id / description）匹配；取匹配文档的 date fact。near year-end = journal date 在 year-end 前后 7 天内。
- 例外：① journal date ≤ year-end 且 document date > year-end → `recorded before year-end but document dated after year-end (cut-off risk)`；② |journal date − document date| > 30 天 → `journal date differs from document date by N days (> 30 days)`。severity：journal amount ≥ PM → High 否则 Medium。near year-end 且无匹配文档的 revenue journals 列入 `unmatched_near_year_end`（仅跟进，不产生 candidate）。
- 输出 `result.revenue_cutoff = {available, year_end, revenue_journals, near_year_end, matched_documents, exceptions[{journal, journal_date, amount, description, document, document_date, days_difference, issue, severity}], unmatched_near_year_end[], note}`；每个例外生成 candidate `rule: "CUTOFF"`（title `Revenue cut-off risk - <journal>`；amount = journal amount；date journal date；journal id；rationale；source_file document；locator `journal <id> / document <file>`）。
- 边界：document date 来自文本抽取（leads）；没有交付 / 服务完成日期数据；30 天 / 7 天为启发式阈值；不是审计结论。

## 2. 租赁负债 PV 重算（`_lease_recalc` + 新数据集 `lease_schedule`）

- 新数据集 `lease_schedule`：`entry.DATASET_LABELS["lease_schedule"] = "Lease schedule"`；entry 文件名关键词（lease_schedule / lease schedule / lease_liability / lease liability / lease_pv / rou_schedule）与表头检测（payment / lease + ibr / discount / rate + term / months / years）；real analytics `_classify_dataset` fn_map + header 45 分；validate warning 列表包含 lease_schedule。
- 列：lease name/id；annual_payment（或 payment；若 frequency 含 monthly ×12、quarterly ×4；term_months 转年）；term_years；discount rate（discount_rate_pct / ibr_pct / ibr / rate；`pct` 或数值 > 1 → /100）；timing（advance / beginning / due / prepaid → 期初年金）；可选 reported carrying_amount / lease_liability。
- 计算：`PV = payment × [1 − (1+r)^−n] / r`（r=0 时 payment×n；advance 再乘 (1+r)）；逐 lease 输出 `{name, annual_payment, term_years, discount_rate_pct, timing, present_value, reported_liability}`；合计 `expected_pv` vs TB `Lease liabilities`（`recorded_tb_lease_liability`）；`difference = expected − TB`；`|difference| ≤ 0.01 → Agrees` 否则 Difference / 无 TB → Not compared。
- 输出 `result.lease_recalc = {available, file, leases_count, leases[], skipped_rows, expected_pv, recorded_tb_lease_liability, difference, status, method, note}`；`difference` 绝对值 ≥ PM → candidate `rule: "LEASE-PV"`（title `Lease liability present-value recalculation difference`；≥ overall High 否则 Medium；source_file；locator `lease schedule PV recalculation`）。
- 边界：直线等额年付、无 escalation / variable / residual guarantee / purchase / extension option / tax；单利率折现；重算辅助。

## 3. 税会调节（`_tax_reconciliation` + `settings.statutory_tax_rate`）

- 新设置 `statutory_tax_rate`（百分比 0–100，如 20）：`DEFAULT_SETTINGS["statutory_tax_rate"] = None`；`_normalise_settings` 校验数值 0–100（非法 → 400）；UI Settings 面板新增 `Statutory tax rate (%)` 输入并随 Recompute 提交。
- 未提供税率：`tax_reconciliation = {available: False, reason: "Statutory tax rate not provided - set settings.statutory_tax_rate ..."}`。
- 提供时：`expected_tax = profit_before_tax × rate / 100`；`difference = actual_tax_expense − expected_tax`；`|diff| ≤ 0.01 → Agrees` 否则 Difference；输出 `{available: True, statutory_rate_pct, profit_before_tax, expected_tax, actual_tax_expense, difference, status, effective_tax_rate_pct, note}`。
- `|difference| ≥ PM` 且 Difference → candidate `rule: "TAX-ETR"`（title `Tax expense differs from statutory rate`；≥ overall High 否则 Medium；locator `tax reconciliation: PBT x statutory rate`）。
- 边界：只做简单税率调节；不含永久性 / 暂时性差异、递延税、税收优惠、境外税率、tax return 数据；不是税务计算或审计结论。

## 4. 持续经营压力 / 敏感性（`_going_concern`）

- 指标：net assets、cash、current ratio、quick ratio、interest cover（operating profit / finance costs）、operating cash flow（cash_flow 的 `Net cash from operating activities` 小计）、monthly operating burn、cash runway months（仅当 OCF < 0）、revenue、gross margin %、profit for the year、borrowings、effective tax rate。
- Flags：净负债、current ratio <1、quick ratio <1、operating loss、net loss、interest cover <2x、operating cash outflow、cash runway <12 个月。Level：无 flags → `No going-concern indicators from uploaded data`；净负债 / runway <6 / flags ≥2 → `Significant indicators - going-concern assessment required`；否则 `Indicators noted - further assessment required`。
- 敏感性（deterministic）：Revenue −10% / −20% / −30%（gross margin 不变，profit impact = −revenue × pct × gm）；Gross margin −2pp / −5pp；Receivable collection delayed 30 / 60 days（cash impact = −revenue × days / 365）；Interest rate +1pp / +2pp（profit impact = −borrowings × pp / 100）；每项 `{scenario, type, profit_impact, cash_impact, post_stress_profit, post_stress_net_assets, post_stress_cash}`。
- 输出 `result.going_concern = {available, indicators, flags, level, sensitivities[], note}`；不生成 candidate（going concern 是评估而非异常候选）；note 声明不使用管理层预测 / 预算 / 契约数据 / 概率加权，不是 ISA 570 评估。
- 条件附注：有 flags 时 `_build_notes` 追加 `Going concern` 注（level + flags）。

## 5. 期后事项扫描（`_subsequent_events`）

- 扫描 evidence 文本（含 OCR 文本）中 year-end 之后的日期（`DD Month YYYY`）：取日期前后 ±80/160 字符摘录；关键词（acquisition / disposal / litigation / lawsuit / claim / dividend / restructuring / impairment / fire / flood / issue of shares / new loan / bankruptcy / administration / fraud / settlement / terminated / material adverse）；否定短语（no material events / no subsequent events / nothing material / no material impact / none noted / no events）。
- 分类：`negative_language` 且无（关键词 + context）→ `Post year-end date noted - no material events language`；关键词 + context（subsequent / after the reporting / after year-end / post year-end / since year-end / after the balance sheet）→ `Subsequent event mention - review required`；否则 `Post year-end date noted - review for subsequent events`。
- 输出 `result.subsequent_events = {available, year_end, mentions[{file, date, excerpt, keywords, negative_language, significance}], significant_count, mention_count, note, reason}`；`significant_count > 0` 时 `_build_notes` 追加 `Subsequent events` 注。无 candidate（需人工判断）。

## 6. 报告草稿（`report_drafts_docx` + `GET /api/entry/engagements/{id}/report-drafts.docx`）

- 单个 DOCX `Report_Drafts_Management_Letter_Representation_Letter_KAM.docx`，标 `DRAFT - NOT SIGNED - NOT AN AUDIT OPINION - SHADOW-REVIEW REAL-DATA WORKSPACE`，包含：
  1. **Management representation letter (draft for management)**：收件人 / 公司 / 日期占位；8 项标准声明（framework 公允列报、完整记录、资料提供、关联方、期后事项、持续经营、或有事项、未更正错报）；管理层签名 / 日期空行；标注未签署、模板仅供人工完成。
  2. **Management letter (draft points for management)**：未解决 exception candidates 表（ref / severity / title / amount / rule / disposition status，≤15；无则注明）；未收到 data requests 列表（≤10）；建议的管理层行动（草稿）。
  3. **Key audit matters (draft - partner judgement required)**：按 analytics 输出推导的 KAM 主题（收入确认与截止、PPE 账面价值 / 折旧重算、存货 NRV、应收 ECL、银行余额调节、所得税、持续经营），每项含 Why considered significant / How addressed in the shadow analytics；无主题则注明；明确最终 KAM 由 human partner 按 ISA 701 判断。
  4. **Boundary**：草稿，不是审计意见 / 法定审计文件 / 已签署声明或报告；系统永不签字。
- UI `/real` 顶部按钮 `Report drafts (.docx)`。

## 7. 其他输出 / UI / 工作簿

- 所有新结果 / summary 字段 / Summary sheet 行 / `Substantive Tests` sheet 新分区（Lease PV、Tax reconciliation、Revenue cut-off、Going-concern indicators & sensitivities、Subsequent events，仍 **29 sheets**）/ memo 各段落 / `/real` Other substantive tests 面板新分区与 Overview chips（Lease PV recalc、Tax reconciliation、Revenue cut-off、Going concern、Subsequent events）。
- `_build_notes` 新可选参数 `lease_recalc / tax_reconciliation / going_concern / subsequent_events`，条件追加 `Lease liabilities (lease schedule)`、`Income tax reconciliation`、`Going concern`、`Subsequent events` 注（既有场景无新增，notes 数不变）。
- `ENGINE_VERSION = 16`。

## 8. 验证（39/39，共 29 sheets）

- 新场景 **Cutoff Lease Tax Ltd**（TB：Cash 90,000 / AR 20,000 / PPE 100,000 / AccDep 20,000 / Trade payables 20,000 / Accruals 10,000 / Lease liabilities 40,000 / Share capital 30,000 / RE 20,000 / Revenue 200,000 / COGS 60,000 / Opex 40,000 / Dep 15,000 / Finance 5,000 / Tax 10,000；Lease_schedule L-01 40,000 / 1 年 / 5% / arrears；GL JV-777 50,000 revenue 2025-12-30；Invoice_INV-777.txt dated 2026-01-08 Customer Beta Trading Ltd USD 50,000；Board minutes 15 Feb 2026 subsequent acquisition Target Co USD 250,000）：
  - lease_recalc available / 1 / expected PV 38,095.24 / TB 40,000 / difference -1,904.76 / Difference；lease 行 L-01 40,000 / 1 / 5% / arrears / 38,095.24；candidate LEASE-PV 1,904.76 Medium（< overall 2,000）。
  - revenue_cutoff available / year_end / 1 revenue journal / 1 near year-end / 1 matched；exception JV-777 / 2025-12-30 / 50,000 / Invoice_INV-777.txt / 2026-01-08 / -9 days / cut-off issue / High；candidate CUTOFF 50,000 High。
  - going_concern level No indicators、flags []；indicators net assets 120,000 / cash 90,000 / current 3.67 / quick 3.67 / interest cover 17.0 / gross margin 70%；sensitivities Revenue -10% → profit -14,000 / post profit 56,000 / net assets 106,000 / cash 76,000；Gross margin -2pp → -4,000 / 66,000；Receivables 60 days → cash -32,876.71 / 57,123.29。
  - subsequent_events mention_count 2 / significant 1：Invoice_INV-777.txt 2026-01-08 `Post year-end date noted - review for subsequent events`；Board_minutes 2026-02-15 `Subsequent event mention - review required` keywords ["acquisition"]。
  - notes 含 `Lease liabilities (lease schedule)` 与 `Subsequent events`；无税率时 tax reconciliation unavailable + reason 含 statutory_tax_rate。
  - POST analytics `{"statutory_tax_rate": 20}` → tax available / PBT 80,000 / expected 16,000 / actual 10,000 / difference -6,000 / status Difference / ETR 12.5%；candidate TAX-ETR 6,000 High；settings 回显 20.0；`Income tax reconciliation` 注出现；summary tax fields；非法 120% → 400。
  - 29 sheets；Substantive Tests 行断言（Expected PV 38095.24 / TB lease 40000 / Difference -1904.76 / Expected tax 16000 / Actual 10000 / Difference (actual - expected) -6000 / Exceptions 1 / Level / Mentions 2 / Significant mentions 1）；memo 五段（lease / tax / cutoff / going concern / subsequent events）。
  - `GET /api/entry/engagements/{id}/report-drafts.docx` 200，docx content type，filename `Report_Drafts_Management_Letter_Representation_Letter_KAM.docx`；文档含三段标题、`DRAFT - NOT SIGNED - NOT AN AUDIT OPINION`、client name、`KAM 1: Revenue recognition and cut-off`、`Lease liability present-value recalculation difference`。
- 既有断言：`engine_version` 15 → 16（4 处）；sheet 数仍 29；既有 ar_real ECL 1,420 < PM、故 candidates_total 9 不变；notes 既有场景不因后续事项扫描新增（"No material events" / 无 context 不升级）。
- `ast.parse`、`node --check web/real.js web/home.js web/app.js`、CJK/BOM 扫描通过；版本 **0.30.0 / `AAF/0.30`**；`ENGINE_VERSION = 16`。

## 9. 仍未处理（review backlog）

- 完整 IFRS 整套披露附注（目前有限草稿 + 条件附注；完整披露需法域 / 政策输入）；对外发送函证 / 客户请求（平台仍只生成 DOCX、不发送；回函只核对已收到）；
- 复杂合并（间接持股 / 商誉 / 递延税 / 合并现金流量表）；凭证后续回款匹配；多列 / 跨页表格结构解析；法域本地化（用户要求暂不做）；
- ECL 仍 illustrative 固定矩阵（非 IFRS 9 计量）；NRV 取 listing 列；税会调节为简单 rate reconciliation；持续经营仅确定性指标与敏感性、不是 ISA 570 评估；收入截止只比较 journal date 与 document date（无交付 / 服务完成日期数据）；报告草稿为模板 / 自动草稿，必须由 human partner 审阅签署。
- 系统永不签字，不构成审计意见 / 法定审计档案；合成 #10 不变。
