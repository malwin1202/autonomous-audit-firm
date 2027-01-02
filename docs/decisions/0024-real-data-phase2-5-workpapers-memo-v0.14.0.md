# ADR 0024 — 真实数据 Phase 2–5：报表、分析性底稿、风险指标、数据请求、复核与备忘录、真实分析工作台（v0.14.0）

- 日期：2026-12-30
- 状态：Accepted
- 背景：v0.13.0（ADR 0023）完成真实数据 Phase 1（TB/GL 分析）；用户要求把全部 Phase 做完、不要停。本 ADR 在 `app/real_analytics.py`（engine_version 2）完成 Phase 2–5，使真实上传数据可以产出接近合成 demo 结构、但完全由上传数据计算且诚实标注边界的成果。

## 决定与落地

1. **Phase 2 — Financial Statements（from the uploaded trial balance）**
   - 账户分类沿用启发式（Account Type/Category 列优先，否则科目名/代码），细分 asset / liability / equity / income / cogs / expense / depreciation / finance / tax。
   - SFP：资产/负债分 non-current / current（按 type/name 关键词）；权益分 Share capital / Retained earnings / Other reserves 并加"Profit for the year (if not yet closed to retained earnings)"；输出 `total_equity_and_liabilities` 与 `balanced`。
   - P&L：Revenue / Cost of sales / Gross profit / Operating expenses / Depreciation and amortisation / Operating profit / Finance costs / Profit before tax / Income tax expense / Profit for the year；附 P&L account detail。
   - 6 项 articulation checks（TB 平衡、GP、Operating profit、PBT、Profit、SFP 平衡）；单期、无比较列、无现金流量表、无附注（在 `basis` 与 limitations 声明）。
2. **Phase 3 — Data-driven analytical workpapers**（`_build_workpapers`）
   - FSLI-style：各 FS 组金额 ≥ performance materiality（无 materiality 时全部非零）按绝对值降序最多 20 张；每张含 lead schedule（TB/GL/difference）、procedures（TB 一致、GL 一致、manual journals、candidates、materiality 对比）、candidate refs、conclusion、status（Exception noted / Partial — limitation / Passed）。
   - 4 张通用：Materiality and risk assessment；Trial balance and general ledger tie-out；Journal entry testing；Sampling and testing。
   - 命名沿用 标准命名：`{client initials} - {caption} {FY}`（如 `RAL - Revenue 2025`）；内部 ref `RWP-01..`；每张注明 shadow-review analytical workpaper，不是法定审计文件。
3. **Phase 4 — Risk register + Data completeness checklist**
   - 风险指标（data-driven）：manual journal override（Significant/Fraud，Open）、revenue cut-off、TB-GL differences、TB/GL missing（Scope limitation）、cash & bank confirmation（按 PBC-R04 状态）、estimates、related party、going concern/subsequent events；含 level/category/finding/response/linked workpapers/status。
   - 数据请求清单：PBC-R01..R15（TB、GL、MA、banks、AR ageing、AP、FA register、inventory、payroll、related party、tax、lease、minutes/legal、going-concern forecast、subsequent/representation）；按上传文件名与 detected dataset 判定 Received / Not received 与 matched files；明确不是 PBC 对账。
4. **Phase 5 — Review & report**
   - 8 项 review checks（TB 平衡、报表勾稽、TB-GL 一致、materiality、JE analytics、MUS、无 High 候选、Required 数据收到）+ summary lines + recommended next steps + `draft_status`。
   - `Shadow_Audit_Findings_Memo.docx`（`memo_docx`）：标题 + "DRAFT - NOT SIGNED - NOT AN AUDIT OPINION - SHADOW REVIEW ANALYTICS ONLY"；10+ 节（scope、data & limitations、materiality、draft statements、analytics、workpapers、exception candidates、risks、open data requests、review checks & next steps、sign-off boundary）；无 CJK。
5. **Outputs / API**
   - 结果新增 `statements`、`workpapers`、`risks`、`data_requests`、`review`、`engine_version: 2`；summary 新增 statements/workpapers/risks/data requests/review 计数；markers：`workpapers_generated: true` + `workpapers_scope`（data-driven analytical workpapers for shadow review; not a statutory audit file）。
   - `Real_Data_Analytics.xlsx` 扩为 15 sheets：原 10 + Financial Statements、Workpapers、Risk Register、Data Requests、Review & Report。
   - 新增 `GET /api/entry/engagements/{id}/memo.docx`、`GET /api/entry/engagements/{id}/analytics.json`；`/real` 静态页路由。
6. **UI**：`web/real.html` / `real.js` / `real.css` 真实分析工作台 `/real?id=<id>`（8 tabs：Overview / Financial Statements / Workpapers / Risk & Exception Candidates / Journal Analytics & Sampling / Data Requests / Review & Report / Files；Overview 含 settings 重算面板：benchmark / rate override / sample size / seed；下载 xlsx / docx / json）；`home.js` `[REAL]` `Open →` 进入 `/real?id=`，向导完成按钮改为 Open shadow-audit analytics。
7. **入口校验**（`entry.py`）：维持 v0.13 的 GL 识别/TB 跳过 total 行/GL 非 TB blocking/supporting warning；模板包含带 `account_type`、`entry_no`、`posted_at`、`source` 列的 TB/GL 模板。

## 明确不做 / 边界

- 不是审计意见、不是法定审计档案、不签字；`signed_by_system: false`、`is_audit_opinion: false`。
- Management accounts / PDF / DOCX 仍只做登记 + 本地文本抽取，不解析成报表或附注；没有 OCR。
- 无现金流量表、比较期间列、附注披露、合并、多币种折算、法域税务/披露本地化；无 confirmation / PBC 实际对账；workpapers 是分析性底稿，不是完整 ISA 230 文件；risk register 不是完整 ISA 315 风险评估。
- 合成客户 Northstar 的 43 WP / 179 procedures / 26 artifacts / 135 evidence 保持不动，仍是 synthetic demo 口径。

## 验证

- unittest 39/39 OK；`test_07` 扩展 phase 2–5：statements 250,000/110,000/140,000 平衡，P&L revenue 200,000 / PBT 75,000 / profit 70,000；19 workpapers（含 `RAL - Revenue 2025` 等 standard 名）；6 risks；15 data requests（3 received）；review 6/8；workbook 15 sheets；memo docx 含 NOT SIGNED、RAL 名称；`/real` 页面与静态资源 200；analytics.json。
- 版本 0.14.0 / `AAF/0.14`；live 测试流程后清理测试数据。
