# ADR 0031 — v0.21.0：真实数据分析性复核（波动分析）、抽样到支持文档匹配、工资附注 + ISA 阶段显示顺序调整（Reporting → Quality Review → Completion）

- 日期：2026-12-30
- 状态：Accepted
- 背景：两部分：（A）v0.20.0 之后继续在纯本地确定性范围内推进"自动做"——用分析性复核（ISA 520 式波动分析）自动指出需解释的科目、把 MUS 样本与证据文档抽取的事实做凭证匹配（vouching）、并补工资附注；（B）用户查看 Command Center 的 ISA Methodology 阶段卡后提出"Completion 应该在 Reporting 和 QC review 的下面"——调整合成演示的阶段显示顺序。

## A. 真实数据自动化第七批（`app/real_analytics.py`，ENGINE_VERSION = 9）

1. **分析性复核 / 波动分析（`_analytical_review(statements, mat)`）**
   - 仅有比较期时可用；比较 P&L 10 行（Revenue、Cost of sales、Gross profit、Operating expenses、D&A、Operating profit、Finance costs、Profit before tax、Income tax expense、Profit for the year）、SFP 各 caption（资产 / 负债 / 权益，非流动与流动 caption 合并去重）、Total assets / Total liabilities / Total equity，合计 22 行（示例数据）。
   - 每行 `{section, caption, current, prior, change, change_pct, flagged, comment}`；`change_pct = change / |prior| × 100`（prior 为 0 → null）。
   - 标记规则：`|change| ≥ performance materiality`（materiality 不可用时用 0.01）**且**（`prior` 为 0 或 `|change_pct| ≥ 15%`）→ `flagged: true`，comment "Change exceeds performance materiality and 15% - obtain an explanation"。
   - 输出 `{available, rows, exceptions, flagged_captions, threshold: {absolute, pct}, note}`；note 声明是需跟进的疑问、不是错报；不建模预期值 / 趋势 / 行业数据。**不追加 candidates、不改变 review checks 数**（避免影响已有候选计数）；summary 新增 `analytical_review_available`、`analytical_review_exceptions`；result 新增 `analytical_review`。
   - `_sheets` 新增 **Analytical Review** sheet（Ratio Analysis 之后、Boundary 之前）→ **27 sheets**；Summary 增加 analytical review exceptions 行；memo §5 追加 `Analytical review (fluctuation analysis vs prior period): N caption(s) compared; K flagged above performance materiality and 15% (...)`；`/real` Statements tab 追加 Analytical review 面板（Flagged pill / comment）；Overview 条件 chip `Analytical review`。

2. **抽样到支持文档匹配（`_match_sample_support(sampling, document_facts)`）**
   - 对 `sampling.selected` 的每个 journal：与 `document_facts` 的 amount 事实按金额相等（|fact.value − journal.amount| ≤ 0.01）匹配；与 identifier 事实（如发票号）按 journal id / description 包含文档编号匹配。
   - 每个选中项新增 `support_matches[{file, label, value, excerpt, basis}]`（≤5）与 `supported: bool`；`sampling.vouched`、`sampling.vouch_gap`、`sampling.vouching_note`（提醒匹配是 lead、不是 occurrence 的审计证据；未匹配项需凭原始文件核证）。
   - summary 新增 `sampling_vouched`、`sampling_vouch_gap`（sampling 不可用时 null）；`_sheets` Sampling 表新增 `Vouched to extracted document facts` 行、`Support matched` 列；memo §5 追加 `Sample vouching: X of Y sampled journal(s) matched ...; Z still need vouching.`；`/real` Journal Analytics 的 sampling 面板新增 `Vouched / gap` 行与 `Support matched` 列。

3. **工资附注（`_build_notes`）**
   - 当 `supporting` 含 `payroll` 数据集且有 computed_total 时追加附注 `Employee benefits (payroll register)`（N-16，比较期场景）：line `Payroll register gross pay (information only)` = computed_total，detail "not agreed to a single trial balance caption"；text 说明 TB 未单列员工福利费用、雇主社保 / 福利 / 应计不可得。Operating expenses 注原有 payroll detail 保留。比较期场景 notes 由 15 → 16 条（仅在存在 payroll 数据集时）。

## B. 合成演示阶段显示顺序（`app/isa.py`、`app/programme.py`、`web/app.js`）

- 用户要求：Completion 应排在 Reporting 与 QC review（Quality Review & Sign-off）之后（下方）。
- `isa.PHASES` 顺序改为：Acceptance & Continuance → Strategy & Planning → Risk Assessment → Fieldwork & Evidence → **Reporting → Quality Review & Sign-off → Completion**。`build_phases` 与 Methodology 页面阶段卡按新顺序显示（Completion 卡片位于 Reporting 与 Quality Review 卡片下方）。
- `programme.py` 的 `phase_order`（`summary.phases`）同步为相同顺序。
- 文案同步：`web/app.js`（方法学提示、ISA 概览、工作台文件命名提示中的阶段顺序）、README（ISA Methodology 与 7 个阶段说明）。
- 不动：阶段 key、各阶段底稿（Completion = WP-18 / WP-25 / WP-19；Reporting = WP-09 / WP-22；Quality = WP-10 / WP-14 / WP-20）、`phase_label`、ISA 映射 / 执行计数、阶段状态（`build_phases` 的 `phase_stage` 映射不变：completion↔review、reporting↔statements、quality↔partner_pack）、43 WP / 179 procedures / 26 artifacts / 135 evidence、所有固定口径不变。历史 ADR 0004 / 0008 保持原记录。

## 验证

- unittest 39/39 OK：
  - 既有 methodology 断言扩展：`[p["key"] for p in m["phases"]] == ["acceptance", "planning", "risk", "fieldwork", "reporting", "quality", "completion"]`，最后三个 label 为 Reporting / Quality Review & Sign-off / Completion；`programme.summary.phases` 最后三个 phase 同名。
  - 新场景 **Vouch & Fluctuation Ltd**（TB + prior TB + GL（6 journals / 4 manual）+ `Invoice_2041.txt`（Total amount due USD 12,500.00 / 7.5% / INV-2041）+ `Payroll_register_2025.csv`（2 名员工 gross 90,000 + 60,000 = 150,000））：
    - 上传 payroll dataset = payroll；validate warning 含 "recognised as Payroll register"。
    - analytical_review：available、22 rows、8 exceptions、threshold `{absolute: 1500.0, pct: 15.0}`、flagged = [Depreciation and amortisation, Inventories, Trade and other receivables, Cash and cash equivalents, Total assets, Accruals, Retained earnings, Total equity]；Revenue change 20,000 / 11.11 / not flagged；D&A change 2,000 / 25.0 / flagged + comment；Finance costs change −1,000 / −16.67 / not flagged（低于 PM）；Receivables 5,000 / 20.0 / flagged；Retained earnings prior −42,000 / change 62,000 / 147.62 / flagged；note 含 "not modelled"。
    - sampling：selected 3（JV-1001 / JV-1002 / JV-1003）、vouched 1、vouch_gap 2；JV-1003 supported，support_matches[0] = Invoice_2041.txt / Total amount due / 12500.0 / "amount equal to journal total"，excerpt 含 "12,500.00"；JV-1001 / JV-1002 unsupported、matches []；vouching_note 含 "not audit evidence"；summary sampling_vouched 1 / sampling_vouch_gap 2。
    - payroll：supporting datasets 仅 payroll Information only 150,000.0（compared 0）；notes 16 条，N-16 "Employee benefits (payroll register)" lines `[("Payroll register gross pay (information only)", 150000.0, None, "not agreed to a single trial balance caption")]`；Operating expenses detail 含 "Payroll register total 150,000.00"；summary notes_count 16。
    - `_sheets` 27 sheets，最后四个为 Adjusting Journals / Ratio Analysis / Analytical Review / Boundary；Analytical Review sheet 含 Threshold 行、Flagged 8、Revenue 行、Receivables flagged 行；Sampling sheet 含 `["Vouched to extracted document facts", "1 / 2"]`、8 列表头（含 Support matched）、JV-1003 行含 `Invoice_2041.txt: Total amount due (amount equal to journal total)`、JV-1001 行 "No supporting document matched"；memo 含 Analytical review（22 captions / 8 flagged + 括号列表）、Sample vouching（1 of 3 / 2 still need vouching）、N-16 标题。
  - 既有场景：sheet 数断言更新为 27（新 sheet 追加在 Ratio Analysis 与 Boundary 之间）；其余不变。
- `ast.parse`、`node --check web/real.js web/home.js web/app.js` 通过；CJK / BOM 扫描零命中。
- 版本 0.21.0 / `AAF/0.21`（`app/__init__.py`、`server.py`、`mcp_server.py`、`service.py`、tests health/info）；live 冒烟后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0，`/api/engagements/10/methodology` phases 顺序为 acceptance → planning → risk → fieldwork → reporting → quality → completion。

## 边界 / 仍不做

- 分析性复核只做确定性波动筛选（PM + 15%），不建模预期、趋势、行业基准；flagged 是问题不是错报；不自动进 candidates。
- 凭证匹配只对已抽取的文档事实做金额相等 / 引用号匹配，是 lead 不是 occurrence 证据；无 OCR、无语义匹配。
- 工资附注仅列示 payroll register gross 合计（information only），不等同员工福利费用披露（雇主社保、福利、应计不可得）。
- 阶段顺序调整仅改变合成演示的展示顺序（methodology 阶段卡与 programme 摘要），不改阶段 key、底稿归属、状态或任何固定数字；也不影响真实数据路径。
- 仍无 OCR、法域本地化、完整附注、合并现金流量表、XBRL 验证；系统仍不是审计意见、不签字。
