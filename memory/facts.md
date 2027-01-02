# 项目事实（精简速查）

> 最后核对：2026-12-31，v0.54.0，最新（唯一）engagement **#10**。数字若与代码/数据库不一致，以实际运行结果为准，并立即同步本文件、README 与 `docs/`。

## 位置与版本

- 仓库：`D:\Projects\autonomous-audit-firm`（独立 Git 仓库，分支 `main`）
- 旧位置：OneDrive `Documents\Default Project\autonomous-audit-firm`（已冻结为备份，不再开发）
- 版本：`0.54.0`（`app/__init__.py`、`app/server.py`、`app/mcp_server.py`、`service.py` release、`/api/health`）；HTTP Server 头 `AAF/0.54`
- 服务：`http://127.0.0.1:8765/`；启停 `python audit_platform.py start | stop | status`
- Python 3.12；唯一运行时第三方依赖 `python-docx`
- 视图 18（新增 Supporting Workpapers，徽标 16）；supporting workpapers 16 张（11 addressed / 0 partial / 5 exception），标准文件命名 `NPIL - ... 2025`（audit year 2026 = year_end+1；WP 文件名年度 = financial year 2025）；交付物 26（新增 `Supporting_Workpapers.xlsx`）；MCP 26 工具；D1 checklist 36/17/6/5/4/4（gaps 32）
- 测试：**42 项**（`python -m unittest discover -s tests -t .`，约 65–90 秒）；当前 **42/42 通过**（v0.60.2 起）
- MCP：**26 个工具**（`python -m app.mcp_server`）；Web：入口首页 `/`（home.*）+ Command Center `/workspace` **18 个视图**；工作底稿 **43**（WP-01..WP-43；**21 张 FSLI 独立底稿 = 20 个报表行项目 + WP-07**：WP-03/04/28/05/29/30/06/31/07/32/33/34/35/36/37/38/39/40/41/42/43；文件名 `NPIL - <name> 2025`）；交付物 **26**（含 `Audit_Annotations.xlsx`、`Audit_Programme.xlsx` 10 sheets、`Workpapers.xlsx` 12 sheets、`Planning_Checklists.xlsx`、`Completion_Checklists.xlsx`、`Quality_Management_Compliance.xlsx`、`IFRS_Disclosure_Checklist.xlsx`、`Supporting_Workpapers.xlsx`）；源文件 **48**；证据 **135**（含 supporting workpapers 47）
- engagement 编号：live 库只有 **#10**；`reset_engagement` / `run_pipeline.py --reset` 现在**保留同一编号**（以同一 id 重新 seed）；只有全新 seed 才 +1
- 界面：天空蓝主题（`--bg #eaf4ff`、白色卡片、`--primary #1f4f8f`），Georgia 标题，**整体 `html { zoom: 1.10; }`**（用户两次要求共放大 10%）

## 审计程序、工作流与质量门（`app/programme.py`，v0.6.0 起）

- **179 项程序**（43/43 张底稿）：**131 Passed · 41 Exception noted · 2 Scope limitation · 5 Open for partner**；11 类程序类型；8 项认定
- 类型分布：Acceptance & planning 18、Risk assessment 20、Test of controls 7、Substantive - analytical 7、Substantive - test of details 27、External confirmation 4、Journal entry testing 6、Evidence & PBC 8、Completion 19、Review & EQCR 18、Reporting & IFRS 17
- 阶段分布：Acceptance & Continuance 6、Strategy & Planning 42、Risk Assessment 7、Fieldwork & Evidence 45、Completion 21、Reporting 17、Quality Review & Sign-off 13
- **11 阶段 workflow**：intake → planning → risk → fieldwork_cash → fieldwork_revenue → fieldwork_purchases → fieldwork_ppe → fieldwork_payroll_rp → statements → review → partner_pack；11/11 completed（4 个 completed_with_exceptions：revenue / purchases / PPE / payroll_rp）
- **8 道质量门**：G1、G2、G3 = Cleared；G4、G5 = Cleared with exceptions；G6（EQCR）= Open — partner follow-up required；G7（L4 合伙人决策）= Pending — human partner decision；G8（归档留存）= Registered — simulated retention；gates_cleared = 5
- **角色 6 个**：Engagement Partner (human)、Audit Manager、Audit Senior — fieldwork、Financial Reporting Agent、Independent Review Agent (EQCR)、Reporting Agent
- **RACI**：12 项活动 × 6 角色；**复核闭环** 6 步（Prepare → Self-review → Independent review → Response & clearance → Escalation → Partner decision）；10 notes：4 passed / 6 open；Reviewer checks 7/8
- **认定覆盖**：8/8 Covered —— Existence / Occurrence（15 / 6 risks / 3 ex）、Completeness（21 / 2 / 1）、Accuracy, valuation and allocation（49 / 2 / 1）、Cut-off（8 / 1 / 1）、Classification（3）、Rights and obligations（3）、Presentation and disclosure（29 / 2 / 1）、Management override（8 / 1 / 0）
- 接入：`GET /api/engagements/{id}/programme`、MCP `programme_get`、`overview.stats.programme_*`、`overview.programme`；`Audit_Programme.xlsx`（10 sheets：Summary / Programme Overview / Audit Programme / Assertion Coverage / Workflow / Quality Gates / RACI / Roles / Review Loop / ISA Compliance by WP）；Review Pack 第 20 节
- `markers.real_audit_programme = false`、`signed_by_system = false`、`system_never_signs = true`

## 合成客户与审计结果（engagement #10）

- 客户：Northstar Precision Industries Ltd（合成），单一法律实体（无子公司），营收 USD 18,000,000
- 状态：11/11 阶段完成，`awaiting_partner_decision`；审计日志 26 条，哈希链有效
- Materiality：Overall 180,000 / Performance 135,000 / Clearly trivial 9,000
- 风险 11 项（7 significant、5 fraud）；异常 7 项（EX-01..EX-07；2 High / 4 Medium / 1 Low）；植错检出 7/7
- 汇总错报：利润高估 306,600 · 净资产高估 101,600 · 负债低估 205,000 · 恒等式差异 0.00
- 报表：总资产 12,408,275 · 净资产 7,158,275 · 负债 5,250,000 · 营收 18,000,000 · 净利 1,258,275 · 现金 2,335,000；勾稽 **10/10** 通过（含 1 Jan 2024 期初平衡、2024 留存收益滚动、2024 现金流闭合）；CF / SOCIE 均含 2024 比较列；Notes 19 条纯管理层附注
- 草案意见 `Qualified opinion (draft)`（未签字；ISA 700/705 确定性措辞：payroll scope limitation 判定 not material and not pervasive；basis 为叙述式、无 Dr/Cr/CJE/RJE/WP-/NPIL -、无 Other Matters；KAM 表 3 项；责任段完整 ISA 700；日期 `31 December 2025`；报告日期占位不得早于 2026-02-18）
- 证据 135 条（Exceptions 7 + PBC 30 + Controls 20 + JE 31 + Supporting workpapers 47）；异常 7/7 与全量 135/135 SHA-256 校验通过

## ISA 方法论（`app/isa.py`）

- 39 项 ISA/ISQM：**mapping 39 · unmapped 0**；execution = **13 performed（合成数据）· 14 simulated · 1 considered（ISA 706）· 5 partial（ISA 250、501、510、540、570）· 0 not performed · 6 N/A（ISA 402、600、720、800、805、810）**；applicable 33 / addressed 33（`executed_rate 0.3939`）；不再用 `applied` 描述模拟执行；ISA 250 limitation = jurisdiction profile scope（法域中立）
- 程序/工作流：**179 项**（131 passed / 41 exception noted / 2 scope limitation / 5 open for partner，43/43 底稿）；11 阶段；8 道门（G1–G3 cleared、G4–G5 cleared with exceptions、G6 open、G7 pending、G8 registered）；6 角色；12 RACI；6 步复核闭环；8/8 认定覆盖
- 7 个 ISA 阶段；计划矩阵 11 行（covered 3 / deficiency 8 / gap 0）；抽样 6 组；完成清单 9 项（8 done，仅 L4 未完成）；6 open / 4 passed review points
- 签字册 43 张底稿：partner_signoff 永远 `Pending — L4 human partner decision`；`never_signed_by_system = true`
- **新增 / 补齐（ADR 0007 / 0008）**：新增 WP-26 IPE and Data Reliability（4 程序）、WP-27 Audit Report Completion and TCWG Communication（5 程序）；后按用户要求拆出 WP-28 Trade receivables、WP-29 Trade payables、WP-30 Accruals、WP-31 Intangible assets 并重分配程序（合计 179 项 = 131/41/2/5，43 张底稿；详见 ADR 0011）；WP-16 +3（stand-back、fraud brainstorming、materiality revision）、WP-19 +1（projected misstatements）；WP-21 归入 Planning；Reporting 阶段排在 Completion 之后；每张底稿增加 标准文件命名 `display_name`、ISA 条款级要求 `isa_requirements` 与 `isa_compliance`；ISA 目录 **39 项**（+ISA 706 applied；ISA 800/805/810 N/A；ISA 610 内审、ISA 620 专家改为 applied）；新工作底稿 **WP-23** Understanding the Entity, Internal Control, IT and SCOT（planning，10 程序）、**WP-24** Laws and Regulations Register（planning，5 程序）、**WP-25** Review of Internal Audit Work and Management's Expert Valuation（completion，7 程序）；WP-18 增 3 条程序复核 Jan–Feb 2026 期后管理报表；新增 4 个合成源文件（subsequent_management_accounts.txt / internal_audit_report.txt / management_expert_valuation_report.txt / regulatory_correspondence.txt）→ 27 个源文件

## IFRS 合规层（`app/ifrs.py`，WP-22）

- **61 项** IFRS 准则与 IFRIC/SIC 解释公告（41 准则 + 20 解释，均带 `effective_date`）；**18 项适用 —— 9 compliant（IAS 7、8、10、12、19、23、32、37、IFRS 7）· 7 primary exception — mandatory requirement not met（IAS 2、IAS 16、IAS 24、IAS 38、IFRS 9、IFRS 15、IFRS 16；金额调整 EX-01..EX-05/EX-07 与无调整披露缺口分开：`adjustment_refs` / `disclosure_refs` / `disclosure_gaps`）· 1 consequential IAS 1.16（不单独计 primary exception）· 1 enhancement（IAS 36）**；42 N/A · 1 NYE（IFRS 18，2027-01-01 生效，2026 比较期）· 0 unmapped；**IAS 19 compliant 附 scope limitation**（EX-06 为 possible misstatement USD 12,000 gross / 9,600 net，pending payroll ledger，未量化、不进汇总、不进 Basis）；IFRS 7 compliant（nil 损失准备披露已呈现，ECL 属 IFRS 9 计量例外）
- **结论：not yet in full compliance with IFRS Accounting Standards**（不是审计意见、不是合规证书，`ifrs_compliance_certificate=false`）；6 行 `statement_map`（SFP / P&L / OCI / 权益变动 / 现金流量表 / 附注）
- WP-22：phase reporting，19 条 procedures，status `Exception noted`，evidence_count 7，partner sign-off Pending
- `GET /api/engagements/{id}/ifrs`；MCP `ifrs_compliance_get`；`IFRS_Compliance_Checklist.xlsx`（5 sheets）；Review Pack 第 19 节

## 执行层（口径不变，另有修正）

- PBC 30 条全部 `Approved`；20 agreed / 10 differences = 9 条挂异常 + 1 条范围限制（PBC-20 → RV-05）；PBC-21 单位 `employees`（13 vs 12 → 1 employee → EX-06）；150 条消息；client 侧角色 `Client Controller` / `Client Revenue Lead` / `Client Procurement Lead` / `Client Fixed Assets Lead` / `Client Payroll Lead` / `Client Legal & Secretarial Lead`
- 控制 20 项（16 Manual / 1 Automated / 3 IT-dependent）：15 Effective / 5 Ineffective（C-03、C-07、C-12、C-14、C-16）
- JE 96 条（USD 3,192,706）；31 条命中（USD 1,354,322）；44 次命中；High 9 / Medium 22；10 条规则（**已删除中文 `name_zh`**）
- AR 函证 5 封：3 一致、1 差异 180,000（Vega → EX-01 / WP-04）、1 未回函转替代程序
- 覆盖率记分卡 WP-14：closed 11/11 · covered 3（R-09/10/11）· deficiencies 8（R-01..R-08）· gaps 0 · evidence_total 142 · evidence_distinct 88 · clean_coverage_rate 0.2727
- Reviewer：8 checks（仅 `Payroll GL linkage` 故意 False）；10 notes（Passed: RV-01/02/06/10；Open: RV-03/04/05/07/08/09）；reviewer 名称 `Independent Review Agent`
- 管理建议书草案 `DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION`：5 缺陷、10 PBC 差异、JE 观察、风险覆盖、7 建议、16 留空回复表
- **AP roll-forward 修正**：opening 2,000,000 + purchase invoices 11,800,000 − vendor payments 11,865,000 = 1,935,000；TB 1,850,000；差额 85,000 = EX-03（PI-2025-0199）
- **WP-17 修正**：资产 12,408,275（原错算 17,091,725）、净资产 7,158,275、营运资金 5,900,000

## 交付物（21 个，`artifacts/engagement_10/`，Git 忽略）

`Partner_Review_Pack.docx/.pdf`（21 节；§17 ISA 映射与边界、§19 IFRS 61 项、§20 Audit Programme、§21 FSLI）、`Audit_Report_Draft.docx/.pdf`（ISA 700 结构，无内部代码/Other Matters）、`Management_Letter_Draft.docx/.pdf`（含 Internal Follow-up）、`Audit_Strategy_Memorandum.docx`、`Completion_Memorandum.docx`、`Workpapers.xlsx`（12 sheets）、`Financial_Statements.xlsx`（8 sheets：Read Me + 2025/2024 比较列 + 19 条干净 Notes）、**`Audit_Annotations.xlsx`**（Summary / Unadjusted Misstatements / Note Annotations）、`PBC_Ledger.xlsx`、`Control_Testing.xlsx`、`Journal_Entry_Analysis.xlsx`、`Coverage_Scorecard.xlsx`、`ISA_Compliance_Matrix.xlsx`、`Audit_Plan_Matrix.xlsx`、`IFRS_Compliance_Checklist.xlsx`、`Audit_Programme.xlsx`、`Exceptions_Register.csv`、`Audit_Log.json`

## 系统语言（English only）

- 用户要求「这个系统没有中文，只允许出现英文」：`app/`、`web/`、API 响应、CLI（含 `audit_platform.py`）与 `artifacts/engagement_10/` 的 **21 个**交付物均无 CJK 字符
- `app/docgen.py` 的 `_save_doc` 清掉 python-docx 模板 `word/fontTable.xml` 与 `word/theme/theme1.xml` 的东亚字体条目；JE 规则无 `name_zh`
- 仅 README / docs / memory / tasks 与聊天回复使用简体中文

## 主题与品牌

- 品牌：蓝色方块 `A`（#1d4ed8）+ `Autonomous Audit Firm` / `Assurance workspace`；页面标题 `Partner Command Center · Autonomous Audit Firm`；不要改回 ASI
- 主题：**天空蓝**（`--bg #eaf4ff`、`--surface #ffffff`、`--surface-2 #f3f9ff`、`--surface-3 #e4effc`、`--border #d3e3f5`、`--primary #1f4f8f`、`--gold-2 #1f5fa8`；侧栏白→浅蓝渐变；保留 Georgia 标题与语义性琥珀 warning）；**整体缩放 110%**（`html { zoom: 1.10; }`）；不要改回暖纸/金色
- UI 不再显示 engagement 内部编号与币种：侧栏 `Financial year end 2025-12-31`；banner `Engagement · FY2025 · Draft file`；选择器 `Northstar Precision Ind… · FY2025 · 100%`；交付物 chip `Financial year end 2025-12-31`

## 入口首页与上传向导（v0.6.0 已实现；ADR 0005 / 0013）

- `docs/design/entry-homepage-upload.md` 已标为 Implemented；`docs/design/entry-homepage-upload-preview.html` 为静态设计预览；ADR 0005 状态 Accepted（M1–M4），ADR 0013 记录实现。
- 实现：`/` = Clients & Engagements 首页（`web/home.html` / `home.css` / `home.js`，`GET /api/home`）；`/workspace` = Partner Command Center；4 步向导（Client & acceptance → Upload → Map & validate → Review & start）；上传 CSV/TSV/XLSX/PDF/DOCX/PPTX/TXT/MD/ZIP 到本机 `data/uploads/`（SHA-256、重复跳过、TB 平衡 blocking、宏/可执行/路径穿越拒绝、Lightweight 证据模式）；首页顶部边界横幅 **ISA-mapped synthetic demonstration — not an audit opinion, not a compliance certification**。
- 边界：真实上传数据只做 intake 登记与校验，不运行合成 pipeline（M5 未做）；系统永不签字、不作正式报告。

## FSLI 工作底稿结构（2026-12-29，最终版）

- **每个 FSLI 独立一张底稿，P&L 与 BS 不混用** → **21 张 FSLI 底稿（20 个报表行项目 + WP-07 员工福利费用）**，总 **43 张底稿**：WP-03 Cash and cash equivalents (BS)、WP-04 Revenue (P&L)、WP-28 Trade receivables (BS)、WP-05 Inventories (BS)、WP-29 Trade payables (BS)、WP-30 Accruals (BS)、WP-06 Property, plant and equipment (BS)、WP-31 Intangible assets (BS)、WP-07 Employee benefits expense (P&L；operating expenses component)、**WP-32 Cost of sales (P&L)、WP-33 Operating expenses (P&L)、WP-34 Depreciation and amortisation (P&L)、WP-35 Finance costs (P&L)、WP-36 Income tax expense (P&L)、WP-37 Prepayments (BS)、WP-38 Share capital (BS)、WP-39 Retained earnings (BS)、WP-40 Bank borrowings (BS)、WP-41 Lease liabilities (BS)、WP-42 Deferred tax liabilities (BS)、WP-43 Current tax payable (BS)**。
- `app/fsli.py`：21 张 FSLI 底稿四段结构：**1 Lead schedule**（Line item 带 Dr/Cr 余额 | Unaudited | **Debit | Credit**（`side` Dr/Cr + 正数 `amount`；CJE/RJE）| Audited | Prior year | Variance USD | Var %；Dr 行 Audited = Unaudited + Debit − Credit；Cr 行 Audited = Unaudited + Credit − Debit；附 Basis）、**2 Analytical review**（先 **4 段长文 narrative essay**：Balance and overall movement / Why the movement occurred / Audit evidence and exceptions / Conclusion and implications，每张 4 段约 320–515 words，含 “being USD … increased/decreased … due to …”；随后 Analytical procedures summary 表）、**3 Disclosure and presentation**、**4 Detailed work performed**（Step | Procedure performed（下方显示 phase 标签与 assertion）| Work performed and result | Evidence | Outcome；每张 17–22 条 = 5 条 P&D work steps + 原有 8–10 条 + 4–7 条 targeted detailed tests；21 张合计 **411 步**；`app/fsli_detailed.py`、`pipeline._save_workpaper` merge）。
- 数字勾稽（Dr/Cr）：Cash Dr 2,335,000 + RJE-01 Dr 120,000 = 2,455,000（prior 2,300,000）；Revenue Cr 18,000,000 − CJE-01 Dr 180,000 = 17,820,000（prior 16,800,000）；Trade receivables Dr 4,200,000 − CJE-01 Cr 180,000 = 4,020,000（prior 3,600,000）；Inventories Dr 2,015,000 + RJE-02 Dr 85,000 = 2,100,000（prior 1,800,000）；Trade payables Cr 1,850,000 + RJE-01 Cr 120,000 + RJE-02 Cr 85,000 = 2,055,000（prior 2,000,000）；Accruals Cr 800,000（prior 700,000）；PPE Dr 3,058,275 + CJE-02 Dr 27,000 − CJE-02 Cr 150,000 − CJE-03 Cr 3,600 = 2,931,675（prior 3,000,000）；Intangible assets Dr 500,000（prior 500,000）；Employee benefits Dr 1,008,000 − CJE-04 Cr 12,000 = 996,000（prior 未单独列报 → —）。新增 12 张（audited）：WP-32 Cost of sales 11,500,000；WP-33 Operating expenses 4,338,000（Dr CJE-02 150,000 / Cr CJE-04 12,000）；WP-34 D&A 518,325（Dr CJE-03 3,600 / Cr CJE-02 27,000）；WP-35 Finance costs 150,000；WP-36 Income tax expense 350,000；WP-37 Prepayments 300,000；WP-38 Share capital 2,000,000；WP-39 Retained earnings 4,863,675（Dr 306,600 / Cr 12,000；不含 provisional CJE-04 为 4,851,675，对应 WP-19 306,600）；WP-40 Bank borrowings 1,500,000；WP-41 Lease liabilities 600,000；WP-42 Deferred tax liabilities 200,000；WP-43 Current tax payable 300,000。`fsli.validate()` 全绿。
- 异常归属：EX-01 → WP-04（Revenue；WP-28 通过 CJE-01 共享 exception_refs 显示 CJE-01）；EX-02/EX-03 → WP-29（Trade payables）；EX-04/EX-05 → WP-06；EX-06 → WP-07；EX-07 → WP-08。API `GET /api/engagements/{id}/workpapers[/{id}]` 返回 `fsli`（含 narratives、analytics、disclosure）；`GET …/overview` 也带 `fsli`/`exception_refs`。
- 程序：**179 项** = **131 passed · 41 exception noted · 2 scope limitation · 5 open for partner**，覆盖 43/43 底稿。新增/重分配：WP-04 Revenue（3）、WP-28 Trade receivables（2）、WP-05 Inventories（2）、WP-29 Trade payables（3）、WP-30 Accruals（2 新）、WP-06 PPE（5）、WP-31 Intangible assets（2 新）、WP-07（4）、WP-03（3）、WP-32/33/34/35/36/37/38/39/40/41/42/43 各 2 条（共 24 条，WP-33.1 与 WP-34.1 outcome = Exception）。
- `Workpapers.xlsx` **12 个工作表**：新增 **Analytical Review Essays**；Procedures 改为 Step / Procedure performed / Work performed and result / Evidence / Outcome；Lead Schedules 增加 Statement type 列；Review Pack §21 加入长文 narrative essay。
- 合伙人 = **Malwin T'ng Ming Wei**（initial Malwin；ghost employee 仍为 J. Doe）；界面/导出均使用 Agent 名称且无 `WP-xx` / `EX-xx` 可见代码（调整显示为 CJE-01..05 / RJE-01..02；导出物内 EX-07→CJE-05，数据/API 内部仍 EX-xx）；26 个交付物均已重新生成并通过无 WP/EX 扫描。
- 测试：**38 项**；`test_22` 覆盖 21 张 FSLI；`test_23` 审计报告 ISA 700/705 措辞/无内部代码/Other Matters/责任段；`test_24` 干净 Notes/Comporatives/Audit_Annotations；`test_25` ISA execution / IFRS 61 项 / 法域中立；`unittest` 38/38 通过。

## 入口首页与上传向导（v0.6.0，已接入）

- 路由：`GET /` / `/home` = `web/home.html`（Clients & Engagements 首页，`GET /api/home`）；`GET /workspace` = `web/index.html`（Partner Command Center，侧栏 `← All engagements`）；`web/home.js` + `home.css` 实现首页与 4 步向导；`app/entry.py` 本地存储/解析/校验/commit。
- 上传格式：CSV/TSV/XLSX 结构化（解析 headers、行数、dataset 自动识别、TB debit=credit 或 signed balance 校验）；PDF/DOCX/PPTX/TXT/MD 证据（本地文本抽取；扫描 PDF → Evidence only，不 OCR）；ZIP 安全解包（拒加密/路径穿越/可执行/嵌套 ZIP；≤500 entries / ≤200MB）；`.xlsm/.docm/.pptm` 与可执行拒绝；`.xls/.doc/.ppt` Unsupported；单文件 50MB / 合计 250MB；SHA-256 内容寻址 `data/uploads/drafts/<draft_id>/<sha>`，commit 后复制到 `data/uploads/entry_<id>/`。
- 表：`entry_drafts`、`entry_uploads`、`entry_engagements`（`ensure_schema` lazily）。API：`GET /api/home`、`POST /api/entry/drafts`、`PATCH/DELETE /api/entry/drafts/{id}`、`POST /api/entry/drafts/{id}/files`（raw body + `X-Filename-B64`）、`DELETE /api/entry/drafts/{id}/files/{upload_id}`、`POST /api/entry/drafts/{id}/validate`（`lightweight`）、`POST /api/entry/drafts/{id}/commit`（`confirm:true`）、`GET /api/entry/engagements/{id}`、`GET /api/entry/templates/pbc-pack`。
- 边界与完整性：真实上传数据在本机登记/校验/建 intake file，并可由 v0.13.0 Phase 1 影子审计分析（`app/real_analytics.py`）基于上传 TB/GL 本地计算；不运行合成 pipeline；v0.12.1 之前 UI 曾显示 “Analytics not yet available for uploaded data”；默认不加密、单机单用户、无 OCR；系统永不签字。**已提交草稿/文件不可修改或删除（409 `EntryConflict`）；commit 后清理 `drafts/<id>/` 只保留 `entry_<id>/` 一份；后端强制要求 `partner_name` / `client_name`（无静默回退）；Step 4 三项确认仅前端校验（已知边界）；向导不再写 `prior_year_available`。** 测试：`HttpApiTests.test_07_home_and_upload_wizard_connected`（总测试 38 项）。

## v0.7.0 报告与披露质量修正（2026-12-29，ADR 0014）

- **审计报告**：`reporting._opinion_wording` ISA 700/705 分支；payroll scope limitation（USD 12,000 gross / 9,600 net < overall materiality 180,000）判定 not material & not pervasive → basis 完整无保留措辞，绝不出现 "sufficient and appropriate … except for"；Basis 叙述式（无 Dr/Cr/CJE/RJE/WP-/NPIL -）；KAM response 无底稿名；Other Matters 删除（内部待办移入 Management Letter Internal Follow-up 与内部 Reviewer notes）；ISA 700 完整责任段（管理层/治理层 + auditor 责任）；`31 December 2025` 日期格式；报告日期占位不得早于 `18 February 2026`。
- **管理层草案财报**：19 条附注纯管理层口径（无 audit/synthetic/workpaper 等字样；无 Audit annotation 列）；Note 14 只写 KMP 薪酬 420,000（不写 Aurora/60,000）；Cash Flows 2025/2024、Changes in Equity 2024+2025；Note 19 披露 1 Jan 2024 期初假设（现金 1,780,000 等）；勾稽 10/10；审计发现独立成册 `Audit_Annotations.xlsx`（Summary / Unadjusted Misstatements / Note Annotations）。
- **ISA / IFRS 口径**：ISA 39 项 = 39 mapped / 0 unmapped；execution 13 performed · 14 simulated · 1 considered · 5 partial · 0 not performed · 6 N/A；executed rate 39.4%（13/33），addressed（incl. simulated/partial/considered）33/33；IFRS 61 项 = 18 适用（9 compliant / 7 primary exception / 1 consequential IAS 1.16 / 1 enhancement）· 42 N/A · 1 NYE · 0 unmapped；`app/isa.py`、`app/ifrs.py`、`web/app.js`、`exports.py`、`docgen.py` 全部同步；边界声明 "Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate."
- **法域中立**：`engagements.jurisdiction` 默认 `International — IFRS Accounting Standards as issued by the IASB, International Standards on Auditing (ISAs) and the IESBA Code of Ethics`；`app/` 内无 Companies Act 2006 / UK GDPR / Bribery Act 2010 / UK-adopted / PAYE 业务命中；ISA 250 = partial（jurisdiction profile scope）。
- **交付物**：21 个（新增 `Audit_Annotations.xlsx`；`Financial_Statements.xlsx` 8 sheets；`ISA_Compliance_Matrix.xlsx` / `IFRS_Compliance_Checklist.xlsx` 更新）。

## v0.7.0 第二轮复核修正（ADR 0015）

- **EX-05**：`materiality_class` = `Below performance materiality — accumulated`（不再 Clearly trivial）；Basis 叙述 180,000 + 123,000 + 3,600 = **306,600**（与汇总一致）；休眠分支方向修正（duplicate_payment: understates cash & trade payables；depreciation: expense & accumulated depreciation understated）。
- **EX-06 幽灵员工**：`Schema/数据` materiality_class = `Scope limitation — possible misstatement (not quantified)`；Basis 不写（不进量化叙述，不进汇总）；`scope_limitation.possible_misstatement` 记录；IAS 19 = **compliant** with scope limitation（exception_refs []；IAS 19 不再 exception）；IFRS 汇总：compliant 9 / primary exception 7 / consequential 1 / enhancement 1。
- **IAS 1**：status `consequential`（`consequential: True`，exception_refs []）；Summary 单列 `consequential` 与 `consequential_standards: ["IAS 1"]`；primary `exception_standards` = IAS 2, 16, 24, 38, IFRS 9, 15, 16；exception_refs = EX-01..EX-05, EX-07；disclosure_gaps ≥ 6；IFRS 清单新增 Adjustment refs / Disclosure-only refs / Disclosure gaps 三列。
- **ISA P2**：ISA 701 要求改为说明为何关键及如何应对（可索引附注）+ 非上市自愿；ISA 540 limitation 对齐 ECL（无 ECL 准备/模型 → IFRS 9 exception）；ISA 510/710 注明 2024 CF/权益为 Note 19 推导、articulation 只证内部一致；ISA 矩阵 Summary 的 addressed 改名并并列 executed rate 39.4% (13/33)；`overview.stats.isa_executed_rate` 新增；`overview.stats.ifrs_consequential` 新增。
- **测试**：仍 38 项全过（`test_23` 加方向断言与 EX-06 scope 断言；`test_20/25` 新分类、披露缺口列、ISA 701/540/510/710 文本）。

## v0.7.0 第三轮复核措辞（ADR 0016）

- 报告 Basis 汇总段不再出现 payroll / scope limitation；EX-06 只在 `scope_limitation` / WP-19 / WP-07 / Review Pack / TCWG 记录。RJE-01/02 不再称 reclassification，改称 uncorrected misstatements with no profit effect that affect balance sheet captions (cash, trade payables and inventories)。
- 报告 IFRS 段（`app/reporting.py`）：只写 7 个 primary exception 准则 + `These exceptions are among the matters described in the Basis for Qualified Opinion above. They also result in the financial statements not being prepared in accordance with IFRS Accounting Standards (IAS 1.16). The financial statements are not yet in full compliance with IFRS Accounting Standards.`；不含 "see the IFRS compliance workpaper"、不含 "not counted as a separate primary exception" / "consequential non-compliance" / "primary exception"、不含 flat "do not present fairly"。
- IFRS 清单 Summary/明细与 docgen 表头：`Disclosure gaps (no adjustment)` 改名为 **`Other gaps (no adjustment quantified)`**（API `disclosure_gaps` 字段不变）。
- README `/api/engagements/{id}/ifrs` 文档：total 61 / compliant 9 / exceptions 7 / consequential 1 / enhancements 1 / 42 N/A / 1 NYE / 18 in scope / 0 unmapped，exception_refs = EX-01..EX-05、EX-07；WP-22 evidence_count = 6。
- 测试仍 38 项，`test_23` 增加报告 DOCX/PDF 的 disallowed-phrase 断言。


## 方法学库：Planning 与 Completion 分开（`app/checklists.py`，v0.8.0）

- **设计决定（用户要求）**：Planning 与 Completion 彻底分开（两者目标、复核责任与时间安排不同）；两个 first-class 模型、两个视图、两个 API、两个 MCP 工具、两个 workbook、Review Pack 两节。
- **Planning：4 packs / 40 项**（A-01..08 Acceptance, Independence & Engagement Terms 8；R-01..15 Entity Understanding, Fraud & Risk Assessment 15；S-01..10 Materiality, Strategy & Sampling 10；C-01..07 Walkthroughs, Tests of Controls & Evidence 7）：24 addressed · 8 partial · 2 exception · 1 not_performed · 4 not_applicable · 1 open_for_partner；gaps 12。另含 5 系列底稿功能框架（Planning, Evidence & Completion 22；Funding, Equity & Financing 7；Investing & Operating Assets 4；Revenue & Receivables 2；Expenditure, Payables & Related Parties 8 → 43/43 mapped，unmapped 0）。
- **Completion：3 packs / 32 项**（K-01..16 Completion, Review & Reporting 16；E-01..06 Engagement Quality Review 6；Q-01..10 Quality Management Framework (ISQM 1) 10）：12 addressed · 9 partial · 4 exception · 4 not_performed · 0 not_applicable · 3 open_for_partner；gaps 20。另含 30 项 IFRS 披露清单（D-01..D-30：17 addressed · 2 partial · 7 exception · 4 not_applicable；与 IFRS 61 项清单互链）。
- **合计 72 项**：36 addressed · 17 partial · 6 exception · 5 not_performed · 4 not_applicable · 4 open_for_partner；gaps 32。
- **确定性强化 ST-01..ST-08**：重算、哈希链、10 项勾稽、单一事实来源、显式缺口、无宏/无凭证、披露联动、可机读 API/MCP。
- **接入**：`GET /api/engagements/{id}/planning-checklists`（别名 `/checklists`）与 `/completion-checklists`；MCP 第 23/24/26 个工具 `planning_checklists_get` / `completion_checklists_get` / `sampling_tools_get`；UI **18 视图**：Engagement 组 `Planning`（`planning-checklists`，徽标 40）、Completion 组 `Completion`（`completion-checklists`，徽标 32，在 Partner Review 上方）；`overview.stats`：`checklist_items=72 / checklist_gaps=32 / checklist_disclosure_items=30 / planning_checklist_items=40 / planning_checklist_gaps=12 / completion_checklist_items=32 / completion_checklist_gaps=20 / supporting_workpapers_total=13`；`reporting.build_review_pack` 含 `planning_checklists` 与 `completion_checklists` 及两行执行摘要；`docgen` Review Pack §22 Planning Checklists、§23 Completion and Quality Management Checklists；`exports` 新增 4 个 workbook（交付物 21 → 25：`Planning_Checklists.xlsx`、`Completion_Checklists.xlsx`、`Quality_Management_Compliance.xlsx`、`IFRS_Disclosure_Checklist.xlsx`）。
- **边界**：`not a quality management certificate` / `not an audit opinion` / `not a compliance certificate`；系统永不签字；文案保持中性英文与法域中立；敏感文件不入库。
- **文档**：ADR 0017。


## Working paper detailed work 与覆盖矩阵（`app/fsli_detailed.py`，v0.9.0，ADR 0018）

- **逐项覆盖矩阵**：按公开准则与通用审计实践维护方法学覆盖清单（Covered / Partial / Missing / N/A；未完成 P0/P1 backlog 列明）。
- **FSLI detailed work**：`app/fsli_detailed.py` 为 21 张 FSLI（WP-03/04/28/05/29/30/06/31/07 + WP-32..43）各补 5 条 P&D work steps + 4–7 条 detailed tests；合计新增 226 步，FSLI detailed steps 由 183 → **411 步**（每张 17–22 步）；每步含 `phase`（P&D / Detailed test）与 `assertion`；`pipeline._save_workpaper` 用 `fsli_detailed.merge(ref, procedures)`；`Workpapers.xlsx` Procedures 表新增 Phase / Assertion 列；UI drawer 显示 phase 标签 + assertion。
- **边界**：保留平台标准文件命名 / WP-xx；文案保持中性英文与法域中立。
- **仍未完成（写入覆盖矩阵 §6.2，不假装完成）**：P0 —— 抽样/MUS/随机选样工具、ITGC 工作底稿、会计估计工作底稿、时间预算/排期、独立 Planning/Completion workpapers（独立性声明、非审计服务、planning discussion/fraud scenario、EQCR planning/completion、consultation log、file assembly/re-open、going-concern 预测、final analytical review、cash flow workings）；P1 —— 合成证据文件（lease/IBR、无形资产购买协议/估值、税表、供应商/借款人确认、库存盘点/NRV、payroll ledger、审计/非审计费、prepayment 支持、A3 关联方 checklist）；P2/N/A —— 法域特定法定审计、附加行业专题及本地化事项列为后续范围。


## MUS 与确定性抽样工具（`app/sampling_tools.py`，v0.11.0，ADR 0019）

- 按 ISA 530 设计的平台抽样方法学（详见 `docs/mus-methodology.md`）：两层系统 MUS（J=T/n；U1=ceil(J×R/100,000,000) 到分；100% 层 amount≥J；抽样层累计超过 target 选中并推进 J）；评价与随机选样为独立步骤；抽样计划另含属性抽样二项计算。
- 实现：`mus_select`（Decimal）、`mus_evaluate`（实际/投影点估计）、`random_select`（seeded SHA-256 排名）、`attribute_plan`（二项分布属性抽样计划）、`build_sampling_report`；纯 Python 确定性实现。
- 历史 v0.10.0 记录：96 条手工日记账（USD 3,192,706），n=20，interval USD 159,635.30，1 certainty（MJ-2025-001，USD 180,000）+ sampled；当时使用固定日期型 seed，v2.8.5 起已移除并改为系统生成、分别持久化，U1/抽样层/选中项/覆盖率随 seed 变化（当前规则见文末 v2.8.6 节）。
- 接入：`GET /api/engagements/{id}/sampling-tools`、MCP `sampling_tools_get`（第 26 工具）；Planning 视图采样区块；`Planning_Checklists.xlsx` 的 `Sampling Tools` 工作表；S-08 addressed；v0.11.0 清单计数 Planning 24/8/2/1/4/1（gaps 12）、Completion 12/9/4/4/0/3（gaps 20）、合计 36/17/6/5/4/4（gaps 32）。
- v0.11.0 已补：属性抽样计划 `attribute_plan`（二项分布）、16 张 标准文件命名 supporting workpapers（ITGC、会计估计、going concern、external confirmations、prepayments/expense support、materiality/risk 等）；time budget 按用户决定不做（S-09 N/A）。剩余仅为有意保留的 PBC-20 scope limitation、无律师函 K-09 等合成限制与已披露审计发现（见覆盖矩阵 §6.2）。

## v0.12.0 Round 4 复核修复（ADR 0021，2026-12-30）

- 版本 0.12.0 / AAF/0.12；tests 39/39；documents 48；evidence 135 = 7 + 30 + 20 + 31 + 47 supporting；artifacts 26；MCP 26；views 18。
- **P0-1 租赁**：20 年期合同（至 2037-12-31）；年本金 50,000 + 5.4% IBR 利息；2025 利息 35,100（2024: 40,500）计入财务费用；滚动 650,000 + 35,100 − 35,100 − 50,000 = 600,000；财务费用 150,000 = 银行 114,900（7.66% × 1,500,000）+ 租赁 35,100（5.4% × 650,000）；2024 = 139,500（7.75%）+ 40,500。到期分析 810,600（82,400 / 302,600 / 425,600）。ROU 资产 600,000 未确认/列报、IFRS 16.53 ROU 披露缺失 → IFRS 16 仍 primary exception。
- **P0-2**：provisional CJE-04 Cr 12,000 不进 audited；OPEX audited 4,350,000；PBT 1,301,675；profit 951,675；RE audited 4,851,675；aggregate 306,600（= 180,000 + 123,000 + 3,600；net assets 101,600 / liabilities 205,000）不变。
- **P0-3**：ETR draft 21.8%（350,000 / 1,608,275）；audited 26.9%（350,000 / 1,301,675）；current tax 350,000 按 2025 税表 taxable profit 1,750,000 不变；税务影响未在 draft 确认。
- **P1**：21 个新合成源文件（审计独立性声明、非审计服务登记、费用表、舞弊规划备忘录、ITGC 测试表、库存盘点/NRV、递延税表、lease agreement/schedule、going-concern 预测、consultation log、file assembly log、关联方确认、供应商确认、税表/评税、资产购买协议、贷款人确认、prepayment 发票、审计费发票、risk register）；47 条 supporting evidence + `supporting_evidence` 表；Reviewer 来源桶 Supporting workpapers 47；supporting WPs prepared_by/reviewed_by/prepared_at/reviewed_at；独立性表改为合成角色。
- **C1 气候**：R-01/R-04 + Materiality & risk assessment WP 4 问定性评估；结论不重大、理由记录；desk-based，无情景分析/定量模型（诚实边界）。
- 日期：regulatory correspondence 2026-04-24；tax return 2026-03-31；notice of assessment 2026-04-20；supporting WP prepared_at 2026-04-24。
- 仍保留边界：PBC-20 payroll ledger（EX-06 / RV-05）有意 scope limitation；K-09 无律师函、A-02/A-04、R-07 desk-based、Q-07 本地访问等仍 partial；单一合成客户；未做法域特定本地化；time budget 不做（S-09 N/A）。

## v0.12.1 银行利息时间线修正（ADR 0022，2026-12-30）

- 版本 `0.12.1`（HTTP 头 `AAF/0.12`）；tests 39/39；documents 48；evidence 135（135/135）；artifacts 26；视图 18；MCP 26。
- 问题：114,900 = 7.66% × 1,500,000 但期初 1,800,000、2025-12-15 才还 300,000 → 利息按年末余额算，少计约 22,000；2024（2,100,000 → 1,800,000）同样。
- 修法：年度本金还款日改为每年 **2 January**（2024-01-02 与 2025-01-02 各还 300,000）。2025 全年未偿 1,500,000 → 7.66% = **114,900 = 12 × 9,575**；2024 全年未偿 1,800,000 → 7.75% = **139,500 = 12 × 11,625**。`LOAN-REPAY-01` 日期 2025-01-02；bank statement 自动派生；`statements.py` 硬校验 `bank_interest == _r(rate × borrowings)`。
- 不变：财务费用 150,000（银行 114,900 + 租赁 35,100）；PBT 1,301,675；profit 951,675；RE 4,851,675；ETR draft 21.8% / audited 26.9%；aggregate 306,600 / 101,600 / 205,000；cash 2,335,000；bank 2,285,000；lease 600,000；ROU 600,000（IFRS 16 exception）；PBC-20 scope limitation。
- 文档：ADR 0022；README 版本清单 0.12.1；AGENTS §9；覆盖矩阵 §8 注；tasks/current + handoff。
## v0.13.0 真实数据 Phase 1 影子审计分析（ADR 0023，2026-12-30）

- 新增 `app/real_analytics.py` + `entry_analytics` 表；`entry_engagements`（真实上传数据）在 commit 后可计算 Phase 1 分析；合成 engagement #10 与 43 WP / 179 procedures / 26 artifacts / 135 evidence 全部不变。
- 历史 v0.13.0 记录：文档登记；TB 解析（跳过 total 行、借贷平衡、账户分类启发式/显式 type、关键数字）；materiality 候选（revenue 1% / PBT 5% / total assets 1% / net assets 2%；默认顺序 revenue→PBT→total assets→net assets；POST 可覆盖 benchmark/rate/performance_pct/trivial_pct/seed/sample_size/round_threshold/manual_scope）；GL journals（entry/reference 分组；source 列决定 manual；否则 ref 前缀/描述关键词）、unbalanced、TB↔GL 科目勾稽；JE 规则 JE-01..JE-10 → High/Medium/Low；MUS 选样（真实数据 manual journals 总体；当时默认固定 seed；v2.8.5 起由系统首次计算生成并持久化，v2.8.6 增加 schema v2 迁移）；exception candidates（TB-GL 差异 + flagged journals）；assumptions/warnings。
- 接口：`GET /api/entry/engagements/{id}/analytics`（缓存；`?refresh=1` 重算）、`POST .../analytics`（设置覆盖 + 重算）、`GET .../analytics.xlsx`（10 sheets，`Real_Data_Analytics.xlsx`）；`/api/home` real 项新增 `analytics_ready` / `analytics_summary` / `analytics_computed_at`；`entry.py` 的 `_analyze_table` 改进（date+debit/credit → general_ledger；跳过 total 行；TB balance blocking 仅 trial_balance；supporting dataset warning）。
- UI：home.js `[REAL]` 卡片显示 `Analytics ready` + candidates；openRealEngagement 并行获取 engagement + analytics，显示摘要、key figures、materiality、TB/GL/tie-out、JE rules/top、sampling、候选表、assumptions/warnings、下载按钮。
- 边界：`real_data: true / synthetic_data: false / signed_by_system: false / is_audit_opinion: false / workpapers_generated: false`；MA 与 supporting docs 只登记/文本抽取；首 sheet、20,000 行限制；无 OCR；M5 仅 Phase 1；完整底稿/报表/报告对真实数据的适配仍待做。
- 版本 `0.13.0`（HTTP 头 `AAF/0.13`）；ADR 0023；README/AGENTS/docs(product/architecture)/memory/tasks 更新；测试仍 39 项（test_07 扩展 TB-only 与 TB+GL 真实分析断言：materiality 2,000/1,500/100、4 manual journals、6 journals、flagged 4 High、MUS 3 selected、9 candidates、settings override、400 校验、xlsx 10 sheets、home analytics_ready）。
## v0.14.0 真实数据 Phase 2–5（ADR 0024，2026-12-30）

- `app/real_analytics.py` 升级 engine_version 2：Phase 2 statements（SFP/P&L/6 勾稽 checks，heuristic 分类，单期无 CF/附注/比较列）；Phase 3 workpapers（FS 组 ≥ PM + 4 通用：materiality/risk、TB-GL tie-out、JE testing、sampling；standard 名 `{initials} - {caption} {FY}`；RWP-xx 内部 ref）；Phase 4 risk register（数据驱动指标）+ data requests（PBC-R01..R15 收到/未收到清单）；Phase 5 review（8 checks + next steps + draft_status）+ `memo_docx`（Shadow Audit Findings Memorandum，NOT SIGNED / NOT AN AUDIT OPINION）。
- `Real_Data_Analytics.xlsx` 15 sheets（+ Financial Statements / Workpapers / Risk Register / Data Requests / Review & Report）；新增下载 `GET .../analytics.json`、`.../memo.docx`；新页面 `/real?id=<id>`（`web/real.html`/`real.js`/`real.css`，8 tabs + settings 重算面板）；`home.js` `[REAL]` Open → `/real?id=`。
- 结果键：`statements`、`workpapers`、`risks`、`data_requests`、`review`、`engine_version`；markers：`real_data true / synthetic_data false / signed_by_system false / is_audit_opinion false / workpapers_generated true / workpapers_scope`。
- 仍限制：不是审计意见/不是法定审计档案/不签字；MA/PDF/DOCX 不转报表/附注；无现金流量表、比较列、附注、合并、多币种、OCR；workpapers 是分析性底稿；合成 Northstar pipeline 与 #10 产物（43 WP / 179 procedures / 26 artifacts / 135 evidence）不变。
- 版本 0.14.0 / `AAF/0.14`；tests 39/39（test_07 扩展：statements 250,000/110,000/140,000 + P&L 200,000/75,000/70,000；19 workpapers；6 risks；15 data requests；review 6/8；memo docx NOT SIGNED；/real 页面）；ADR 0024。

## v0.15.0 真实数据自动化增强（ADR 0025，2026-12-30）

- `app/real_analytics.py` 升级 **engine_version 3**：
  - 多 sheet xlsx：`_load_uploads` 读全部 sheet（逐 sheet `_detect_dataset(upload, meta, headers, sheet)`），`rec["tables"]` 保存每表 dataset 并选主表（TB/GL > MA > 命名辅助数据集）；`entry.py` `_xlsx_all_sheets` / `_xlsx_rows`（sheet 名 + 表头打分，TB 优先）、上传 meta `sheet_tables` / `sheet_datasets`、validate 按整本工作簿判断 TB/GL 并提示 `N worksheets read — ...`、`_analyze_table` 新增 `management_accounts`。
  - 比较期：`_parse_tb` 支持 `PRIOR_DEBIT` / `PRIOR_CREDIT` / `PRIOR_BALANCE` 列 → `prior_net`；先期 TB 识别（prior/comparative/previous/last year/py 或年份 ≠ 财年，sheet 名优先）；当前 TB 的 prior 列（≥60% 账户）优先于单独 prior TB。
  - 报表/CF：`_statement_core`（SFP 负债正数呈列）、`_build_cash_flow`（间接法；CFO = PBT + D&A + finance − ΔAR − ΔInv − ΔPre − Δ其他流资 + ΔAP + Δ应计 − 已付利息 − 已付税；CFI = −ΔPPE − Δ无形 − Δ投资；CFF = Δ借款 + Δ租赁 + Δ股本 + Δ储备 − 股利；股利由留存收益滚动反推）；`_build_statements(tb, kf, comparative=None, mat=None)`，checks 7 项（含 CF 勾稽），`statements.comparative = {available, source, sfp, pl, checks, all_checks_passed}`、`statements.cash_flow = {available, lines, net_change, actual_change, difference, balanced, assumptions}`；无比较期 → warnings 含 no prior-period。
  - MA：`_parse_management_accounts`（label + 金额列；`_MA_KEYS` 24 键；Total assets/liabilities/equity 保留、其他 total 行跳过）；与 TB 报表对比 `comparisons`，差异 candidate `rule = "MA-TB"`（|差异| ≥ PM → High 否则 Medium）。
  - 辅助数据集：`_analyze_supporting_datasets`（bank_statement 期末余额、ar_aging、inventory、ppe_register → 对比 Cash / Trade and other receivables / Inventories / PP&E；payroll、related_party 仅信息性）；差异 candidate `rule = "SUP"`。
  - 证据映射：`_map_evidence` + `_EVIDENCE_GROUPS`（证据文件名 / dataset / detail 关键词 → FS caption；辅助数据表文件名带 sheet 同样映射）；documents 增 `mapped_groups`、`sheet`；workpapers 增 `evidence_files` + 程序 "Inspect supporting documents mapped to the balance"（无证据 → Limitation）；`evidence_coverage = {material_groups, mapped_groups, uncovered}`。
  - 风险新增（MA 差异、辅助数据集差异：Higher/Error/Open）；review **10 checks**（新增 "Supporting evidence mapped to material FS groups"、"Supporting datasets agree to the trial balance"）；summary 新增 `comparative_available`、`cash_flow_available`、`management_accounts_available`、`management_accounts_differences`、`supporting_datasets_compared`、`supporting_datasets_differences`、`evidence_mapped_groups`、`material_groups`；result 新增 `management_accounts`、`supporting_datasets`、`evidence_coverage`、`comparative_source`。
- 交付物：`Real_Data_Analytics.xlsx` **19 sheets**（+ Cash Flow / Comparative / Management Accounts / Supporting Datasets）；memo 增比较期、CF、MA、supporting 段落；模板包 + `Management_accounts_template.csv`、`Bank_statement_template.csv`、`Inventory_listing_template.csv`。
- UI：`web/real.js` Statements tab（Prior year 列、Cash flow 面板、Management accounts agreement、Supporting datasets agreement）；Overview 3 个新 chips；Workpapers Mapped evidence；Files Mapped FS groups；`home.js` / `home.html` 文案更新。
- 版本 0.15.0 / `AAF/0.15`；tests 39/39（test_07：Real Analytics Ltd 加 prior TB / MA / AR / bank → documents 7/6/1、comparative 180,000/66,000/62,000、prior 175,000/105,000/70,000、CF 77,000/−20,000/−2,000 = 55,000 diff 0、MA 20/20 agree、supporting 2/2 agree、evidence 2/15、requests 6、review 7/10、workbook 19 sheets；Variance Pack → MA-TB/SUP High candidates、两条新风险、supporting check False、single-period 6 checks；Workbook Pack 单 xlsx 7 sheets 全流程）；ADR 0025。
- 边界不变：不是审计意见 / 不是法定审计档案 / 不签字；MA 仅 line-item + amount 表；CF 为间接法推导（未识别处置/合并/非现金/外币）；无附注/合并/多币种/XBRL/OCR；证据映射为关键词匹配；合成 #10 口径与产物不变。

## v0.16.0 真实数据自动化第二批（ADR 0026，2026-12-30）

- `app/real_analytics.py` 升级 **engine_version 4**：
  - **PPE 登记簿进 CF**：`_statement_core.cost_basis` 增加 `ppe_net`；`_ppe_rollforward(tables, statements, prior_cost, year)` 解析 `ppe_register`（cost / accumulated depreciation / NBV / additions / proceeds / disposals / depreciation / acquisition date 列，跳过 total 行；additions 优先 additions 列，否则 acquisition 日期在财年内的资产 cost；`additions_basis`；proceeds 取 proceeds 列（缺列 0）；disposals 取 disposal 列，否则 `prior_cost + additions − register_cost` 推断（>0.01 才记）；输出 `register_cost/accum_dep/nbv`、`tb_cost/tb_accum_dep/tb_nbv`、`cost_agrees/accum_agrees/nbv_agrees`、`tb_net_presentation`、`notes`）。`_build_cash_flow(cur, prior, mat, ppe=None)`：默认 additions = ΔPPE 原值；净额列示 PPE 的 TB（两期均无独立累计折旧账户）→ additions = Δ净 PPE + 本期折旧；登记簿可用且有 additions → 用登记簿 additions，proceeds 非零时新增 "Proceeds from disposal of property, plant and equipment" 行；`CFI = −additions + proceeds − Δ无形 − Δ投资`；`cash_flow.ppe = {additions, disposals, proceeds, depreciation, source, register_available, net_presentation, note}`；assumptions 更新。`_build_statements(tb, kf, comparative=None, mat=None, ppe_tables=None, year="")` 新增 `cost_basis`、`ppe_rollforward`、`ppe_cash_flow`。`_analyze_supporting_datasets` 的 `ppe_register` 新增 `components`（cost / accum / nbv vs TB 分项 + agrees + net presentation 说明）。
  - **MA 多列**：`_ma_col_role(header, year)`（variance → budget → 年份（含财年 current / 其他 prior）→ prior 词 → current 词 → amount → other）；当前列优先显式 current 否则 amount/other；`_tb_map_from(pl, sfp)` 共用；item 增加 `prior_amount / budget_amount / variance_amount / column / prior_column / budget_column / variance_column`；表级 `columns = [{column, role, file, used_for}]`；`comparisons`（period current，`source_column`）+ `prior_comparisons`（period prior，对比 `statements.comparative`）；`current_agreed/current_differences/prior_agreed/prior_differences/prior_available`，`agreed/differences` 合计；budget / variance 仅 reference；前期差异 candidate title `Management accounts vs prior-period trial balance - {item}`、locator `management accounts prior-period line: {item}`、规则 `MA-TB`；summary 新增 `management_accounts_prior_compared`、`management_accounts_prior_differences`；review summary_lines 有 prior 时拆 current / prior。
  - **证据内容匹配**：documents 为 evidence 文档带 `text_excerpt`（`entry_uploads.text_excerpt` ≤20,000 字符）；`_EVIDENCE_CONTENT` 17 组具体短语；`_excerpt`（前后 70 字符、折叠空白、≤220 字符）；`_map_evidence(documents)` 返回 `(mapping, hits)`：`filename_groups`（`_EVIDENCE_GROUPS`）+ `content_groups`（文本命中，每组首个词）；documents 新增 `content_hits[{group, term, excerpt}]`、`content_groups`、`filename_groups`、`mapping_basis`（filename/dataset | content | filename + content | 空）；结构化表清空；workpapers `_build_workpapers(..., evidence_hits=...)` 程序 result 追加 `N content keyword hit(s) in the extracted text of: ...`，底稿新增 `evidence_content_hits`（≤6）；`evidence_coverage` 新增 `content_mapped_groups`、`content_hits`；summary 新增 `evidence_content_mapped_groups`、`evidence_content_hits`、`ppe_register_used`。
- 输出：`_sheets` 仍 19 sheets（Summary 新行；Documents 增 Mapped FS groups / Mapping basis / Content keyword hits 列；Cash Flow 增 `PP&E in the cash flow statement` 区块；Management Accounts 增 Columns detected + Period / Source column；Boundary 文案更新）；memo 增 `Cash flow PP&E: purchases ...; disposal proceeds ...; source: ...` 与 `Evidence content matching: N keyword hit(s) across M material FS group(s)...`。
- UI：`web/real.js` Cash flow 面板 PP&E 行；MA 面板 Period 列 + Columns detected；Workpapers 卡片 Content matches；Files 表 Mapping basis / Content keyword hits；Overview Mapped evidence chip 副标题含 content hits。
- 版本 0.16.0 / `AAF/0.16`；tests 39/39（test_07：Board minutes 内容命中 → mapped 4/15、content mapped 3、content hits 3，excerpt 含原句；Multi Column Ltd 4 列 MA → 当期 10/10、前期 9/10、−1,000 Medium 前期 MA-TB candidate、summary (1, 10, 1)、`_sheets` Management Accounts 含 Columns detected 与 Period；Workbook Pack 8 sheets（+PPE_Register）→ 8 worksheets read、additions 20,000、proceeds 0、disposals None、cost/accum/NBV agree、CF 55,000 diff 0、supporting 3/3、mapped 3、requests 6（含 PBC-R07）；单元：`_build_cash_flow` disposal proceeds 行（Purchase −300 / Proceeds 200 / CFI −100）、净额列示（additions 100、source Net PPE…、difference 200 保留）、`_ppe_rollforward` 推断 disposals 2,000 / cost_agrees False；净额列示 TB 全流程 CF 55,000 diff 0）；ADR 0026。
- 边界不变：不是审计意见 / 不是法定审计档案 / 不签字；内容匹配是关键词 + 摘录（非语义、无 OCR、前 20,000 字符）；MA 仍 line-item + 金额列；PPE 登记簿无 proceeds 列时处置视为 0 proceeds；未识别的处置损益 / 合并 / 非现金 / 外币影响留在 difference 行并说明；仍无附注 / 合并 / 多币种 / 法域本地化 / XBRL / 函证回函解析；合成 #10 口径与产物不变。

## v0.17.0 真实数据自动化第三批（ADR 0027，2026-12-30）

- `app/entry.py`：`DATASET_LABELS["confirmation"] = "External confirmation replies"`；`_analyze_table` 文件名含 confirmation / confirm_reply / confirm reply（优先于 ar_aging / bank_statement 等）或表头含 `confirm` + amount / balance / response / status / replied / reply / result → `confirmation`；validate recognised 列表加入 confirmation；模板包新增 `Confirmation_replies_template.csv`。
- `app/real_analytics.py`（**ENGINE_VERSION = 5**）：
  - `_detect_dataset` confirmation 文件名 / 表头规则优先；`_map_evidence`：dataset confirmation 按 `_confirmation_type` 映射 FS 组（bank → Cash；ar → Receivables；ap → Payables）。
  - `_confirmation_type` + `_parse_confirmation_replies(tables, statements, supporting, documents, mat)`：AR ageing 客户→金额 lookup（跳过 total）、bank statement computed_total、TB caption 兜底；列识别 type / name / confirmed / book / difference / status；逐行 `{type, counterparty, confirmed_amount, book_amount, difference, status, response_text, matched_to, file, sheet, line, note}`；status ∈ Agrees / Difference（|diff| > 0.01）/ Exception / No reply / Unmatched / Information only；输出 `{available, files, replies, total, agrees, differences, exceptions, no_reply, unmatched, information_only, by_type, compared, documents, note}`；documents = 文件名含 confirm 的 evidence 文档（仅文本抽取、不解析自由文本金额）。
  - candidates 追加 `CONF`（Difference / Exception；title `Confirmation difference - {counterparty}` / `Confirmation exception - {counterparty}`；amount |diff|；|diff| ≥ PM → High 否则 Medium；locator `confirmation reply: {counterparty} ({type})`）；risks 新增 `External confirmation differences`（Higher / Error / Open）与 `External confirmations without a reply`（Normal / Error / Open）；review 有回函时新增第 11 项 check `External confirmation replies agree to the accounting records`（differences + exceptions + unmatched = 0 且 agrees + information_only > 0；detail `X of Y replies agree; D difference(s); E exception(s); N no reply; U unmatched.`）+ next_steps + summary line `External confirmations: ...`；无回函仍 10 项。
  - `_build_notes(tb, statements, ppe_reg, supporting, confirmations)`：N-01 Basis of preparation + 非零 caption 附注（PPE、Share capital、Borrowings、Lease liabilities、Trade and other receivables、Inventories、Cash and cash equivalents、Trade and other payables、Accruals、Revenue、Cost of sales、Finance costs、Income tax expense；13–14 条）；每条 `{ref, title, status: "Draft - derived from uploaded data", text, lines:[{label, current, prior, detail}], detail}`；PPE 注含 Cost / Accumulated depreciation / Net book value（本期 + 比较期），有登记簿追加 Additions（additions_basis）/ Disposals at cost / Disposal proceeds / Depreciation charge / Net book value per PPE register（agrees / does not agree）；应收 detail = AR ageing 对比 + `External confirmation replies: X agree, D difference(s), N no reply.`；现金 detail = `Bank statement closing balance ...: Agrees.`；存货 detail = inventory listing 对比；税注 ETR 派生（本期 / 比较期，PBT ≤ 0 → n/a）+ statutory rate reconciliation 未编制声明；`comparative` 块新增 `cost_basis`。输出 `{available, draft: true, basis, notes, count, with_comparative}`；basis 声明非完整 IFRS 附注集。
  - summary 新增 `confirmations_available/total/agrees/differences/exceptions/no_reply/unmatched`、`notes_count`；result 新增 `confirmations`、`notes`；`_sheets` → **21 sheets**（+ `Confirmations`、`Draft Notes`，位于 Supporting Datasets 与 Boundary 之间；Summary 新行）；memo §5 增加 `External confirmations: ...` + flagged replies 表，新增 `5b. Draft notes to the financial statements (derived from uploaded data - not a complete disclosure set)`。
- UI `web/real.js`：Statements tab 增加 External confirmations 面板（仅 conf.available）与 Draft notes 面板（逐注 `<details>`：ref/title/status pill/text/lines 表/detail）；Overview 新增 `Draft notes` chip（恒显）与条件 `Confirmations` chip。
- 版本 0.17.0 / `AAF/0.17`；tests 39/39（test_07：Ledger & Confirmation Ltd（TB + prior TB + AR ageing + bank statement + AR_confirmation_replies_2025.csv + Bank_confirmation_2025.txt）→ confirmation dataset（label External confirmation replies）、total 4 / agrees 2 / differences 1 / no_reply 1 / by_type {ar: 3, bank: 1}、Helios 9,500 vs 10,000 diff −500 line 3、Atlas Rail No reply book 8,000、First National Bank 120,000 agrees（bank statement closing）、documents 含 Bank_confirmation_2025.txt、CONF Medium candidate（title Confirmation difference - Helios Energy，locator confirmation reply: Helios Energy (ar)）、风险两条、review 11 checks（detail 2 of 4 replies agree; 1 difference(s); 0 exception(s); 1 no reply; 0 unmatched.）、next_steps、summary line、证据映射（回函 CSV → Receivables；银行确认函 → Cash）、应收底稿 evidence_files 含回函 CSV；13 条 notes（标题顺序、PPE lines 100,000/80,000 + 20,000/10,000 + 80,000/70,000、no PPE register uploaded、Receivables detail AR ageing + 回函摘要、Cash detail bank statement、Tax 6.7% / 6.1%、全部 Draft）；21 sheets；memo 含 External confirmations / Confirmation difference / 5b. Draft notes / N-01 / N-13 / 6.7%；Workbook Pack notes 13 条且 PPE 注含 Additions 20,000 / Depreciation charge 10,000 / NBV per register 80,000 agrees）；ADR 0027。
- 边界不变：不是审计意见 / 不是法定审计档案 / 不签字；回函仅解析表格汇总（PDF/DOCX/TXT 只文本抽取、不解析金额）；No reply 不使回函一致 check 失败但进 next steps 与风险；附注为有限草稿（无会计政策 / 判断与估计 / 分部 / 关联方 / 金融工具风险 / 租赁到期 / 递延税 / 或有事项 / 期后事项等）；仍无合并 / 多币种 / 法域本地化 / XBRL / OCR / 语义证据理解；合成 #10 口径与产物不变。

## v0.18.0 真实数据自动化第四批（ADR 0028，2026-12-30）

- 触发：用户追问平台是否有"欠缺 supporting documents / 给客户的 request list / 如何判断够不够 / 是否 disclaim opinion"，随后要求"继续自动化"。
- `app/entry.py`：`DATASET_LABELS["ap_aging"] = "AP ageing / supplier listing"`；`_analyze_table` 关键词 ap_aging / ap_ageing / ap_age / ap ageing / ap aging / payable / creditor / purchase ledger / supplier listing / supplier statement（**排在 ar_aging 之前**）；validate recognised 列表；模板包 + `AP_ageing_template.csv`；`Confirmation_replies_template.csv` 更新为含 sent_date / reply_due_date / reply_date / book_amount / response / alternative_procedures。
- `app/real_analytics.py`（**ENGINE_VERSION = 6**）：
  - `_detect_dataset` ap_aging 排在 ar_aging 之前 + 表头形状（supplier/creditor/vendor + amount/balance/outstanding，无 customer/debtor/receivable、无借贷列）；`_analyze_supporting_datasets` ap_aging（合计 vs Trade and other payables → Difference → SUP）；`sup_tables` 加 ap_aging；`_map_evidence` ap_aging → Trade and other payables、ar_aging → Trade and other receivables；PBC-R06 dataset = ap_aging；`_build_data_requests`：结构化文件已识别为其他 dataset 时不再按松散关键词命中（`other_structured`）。
  - `_parse_confirmation_replies`：`_ageing_balances` AR + AP 客户 lookup；AP 回函按 AP ageing 匹配（"AP ageing listing"），book 列优先，AP 汇总回函仅 name 含 total / trade payable(s) / trade and other payable(s)（不再把任意含 supplier 的名字当汇总）；控制列 sent_date / reply_due_date / reply_date / method / alternative_procedures；每行新增 sent_date / due_date / reply_date / days_to_reply / replied_late / method / alternative_procedures；新状态 `Alternative procedures`（有替代程序文字且无金额；不计入 no reply）；`confirmations.alternative`、`confirmations.control = {sent_dates, reply_dates, due_dates, late_replies, alternative_procedures, no_reply_outstanding}`。
  - 风险/复核：无回函风险仅 no_reply > 0；next_steps 有 alternative > 0 时加 "Review the alternative procedures performed..."；confirmation check detail / summary line 在 alternative > 0 时追加 `... alternative procedure(s)`；summary 新增 `confirmations_alternative`、`confirmations_late_replies`。
  - `_build_sufficiency(tb, gl, tie, statements, mat, ma, supporting, confirmations, evidence_cov, data_requests)` → level（Significant limitations / Limitations noted / Sufficient for shadow analytics）+ Significant/Moderate/Minor 计数 + limitations[{severity, area, finding, implication}] + required/recommended 收到数 + open_required/open_recommended + isa705_hint（无 TB → 通常考虑 disclaimer；无 GL → material but not pervasive → qualified、material and pervasive → disclaimer；有 Moderate → 评估影响；均注明不出意见）+ note（不是审计意见、不是 scope limitation 结论、never signs）；summary 新增 `sufficiency_level / sufficiency_significant / sufficiency_moderate / sufficiency_minor`；result 新增 `sufficiency`；`_sheets` 新增 `Sufficiency` sheet（Review & Report 之后）→ **22 sheets**；memo §8 Data sufficiency 段落 + limitations 表 + 请求函提示。
  - `_build_notes`：新增 `Retained earnings`（比较期可用：At beginning of year 20,000 / Profit for the year 70,000 / Dividends paid（滚动与 CF 反推）0.0 / At end of year 90,000）、`Operating expenses`（含折旧摊销；payroll dataset detail）；Cash 注在有 CF 时追加 CFO / CFI / CFF / 净变动行；`conf_summary(ctype)` 回函摘要按 AR / AP 分开（应收注仅 AR、应付注仅 AP + AP ageing detail）；比较期 15 条、单期 14 条。
  - `request_letter_docx(result)`：Client Request Letter - Outstanding Information（DRAFT - SYSTEM-GENERATED - NOT SIGNED - NOT AN AUDIT OPINION；Outstanding items 表 + Items already recognised 表 + Data sufficiency + How to use：本地生成、未发送、自行邮件发送）；`server.py` 新增 `GET /api/entry/engagements/(\d+)/request-letter.docx`（`Client_Request_Letter_Outstanding_Items.docx`）。
- `web/real.js`：`renderRequests` 增加 Data sufficiency & scope-limitation indicators 面板（level pill、required/recommended、limitations 表、ISA 705 hint、note）+ Download client request letter (.docx) 按钮 + 本地生成不自动发送说明；External confirmations 面板增加 Sent / Replied / Late / Alternative procedures 列与 Control 行；Overview 增加 Data sufficiency chip。
- 版本 0.18.0 / `AAF/0.18`；tests 39/39（test_07：Ledger 场景 notes 15 条（N-04 Retained earnings lines、N-13 Operating expenses、Cash 注 CF 行、Receivables detail AR 回函 1 agree/1 diff/1 no reply、N-15 ETR 6.7%/6.1%）、sufficiency Limitations noted / 0 / 3 / 2、required 1/2、recommended 2/13、request-letter 200 含 PBC-R02/R03、General ledger、Limitations noted、not been sent to anyone、无 SIGNED BY、22 sheets（Sufficiency 在 Review & Report 后）、Confirmations 17 列 + Control 行、memo 含 N-04 / N-15 / Data sufficiency (shadow indicator): Limitations noted / client request letter；Workbook Pack notes 15 条、sufficiency 0/2/1、required 2/2、recommended 4/13；新 AP & Control 场景 → AP ageing dataset、confirmations 3/1/1/0/1（total/agree/diff/no_reply/alternative）、control {sent_dates 3, reply_dates 2, due_dates 3, late_replies 1, alternative_procedures 1, no_reply_outstanding 0}、Alpha Agrees 13 天不逾期、Beta Difference −1,000 25 天逾期、Gamma Alternative procedures、SUP + CONF Medium、无 without-a-reply 风险、review 11（conf False detail 1 of 3 ... 1 alternative procedure(s).；support False 0/1）、notes 14 条（无 RE；Payables detail AP ageing + AP 回函；Receivables/Cash detail 空）、data requests {PBC-R01, PBC-R06}、sufficiency 0/4/2、required 1/2、recommended 1/13、request-letter 含 PBC-R02/R03/R15 与未发送声明）；ADR 0028。
- 边界不变：不是审计意见 / 不是法定审计档案 / 不签字；平台不发送邮件、不联系客户（请求函仅本地 DOCX 草稿）；sufficiency 只是 shadow 检查 + ISA 705 提示，不是 scope limitation 结论也不给意见；回函控制列依赖上传表格中的日期 / 替代程序文字（自由文本不解析）；AP ageing 仅合计对比 TB 与按供应商匹配回函；附注有限（无政策/判断/分部/关联方/金融工具/租赁到期/递延税/或然/期后）；仍无合并 / 多币种 / 法域本地化 / XBRL / OCR / 语义证据理解；合成 #10 口径与产物不变。

## v0.19.0 真实数据自动化第五批（ADR 0029，2026-12-30）

- 触发：用户追问"合并、外币、OCR、XBRL、法域本地化为什么不做完？" → 本批落地可在现有约束内显式输入即可完成的两项：**多主体合并（FX / NCI / 抵销）** 与 **XBRL 草稿实例**；OCR / 法域本地化仍不做（原因写入 ADR）。
- `entry.py`：`DATASET_LABELS` + `group_structure = "Group structure / ownership"`、`fx_rates = "FX rates"`、`eliminations = "Consolidation eliminations"`；`_analyze_table` 文件名 + 表头形状识别；validate recognised 文案；模板 `Group_structure_template.csv`、`FX_rates_template.csv`、`Consolidation_eliminations_template.csv`。
- `real_analytics.py`（**ENGINE_VERSION = 7**）：
  - `_detect_dataset` 三类新数据集（文件名 + 表头形状）；`_norm_name` / `_entity_name` / `_parse_group_structure` / `_parse_fx_rates` / `_parse_eliminations` / `_translate_accounts`（P&L × average，其余 × closing，CTA 补平）/ `_build_consolidation`（结构 + ≥2 实体 TB 才 available；根实体；未匹配/缺 TB notes；FX 缺汇率 → 1.0 + note + warning；抵销科目 net=debit−credit + 借贷平衡 check；`_statement_core` 合并报表；NCI 直接持股；equity `has_nci / non_controlling_interests / owners_of_parent`；pl `profit_attributable_to_nci / owners`）。
  - compute：`entity_tbs`（全部当前期 TB）；`consolidation` 在 confirmations 之后计算，notes 以 "Consolidation: ..." 入 warnings；notes 追加 N-15 `Group consolidation and non-controlling interests`；`_build_sufficiency(..., consolidation=...)` 规则（结构在未合并 Minor；FX 缺 Moderate；抵销不平衡 Moderate；缺实体 TB Minor）；`xbrl = _xbrl_info(...)`；summary 新增 `consolidation_available / group_entities / nci_total / nci_profit_share / fx_cta_total / eliminations_balanced / xbrl_available / xbrl_facts`；result 新增 `consolidation`、`xbrl`。
  - `_xbrl_pl_facts` / `_xbrl_sfp_facts` / `_xbrl_info` / `xbrl_instance`：XBRL 2.1 草稿（xbrli / ifrs-full 2024-03-27 / iso4217 / link / xlink；schemaRef 引用；c-cur-dur / c-cur-ins（+ c-pri-* 当有比较期）；identifier scheme http://autonomous-audit-firm.local/entity-id + slug；unit u-CCY；decimals -2/2；18 个核心 IFRS 元素；XML 注释 Draft / limited / not validated / not filed / not an audit opinion / notes not tagged）。
  - `_sheets` **23 sheets**（+ `Consolidation` 位于 Comparative 之后；Summary 增合并 / NCI / CTA / XBRL 行）；memo §5 增 `Group consolidation: ...` 与 `Draft XBRL instance: ...`；`server.py` 新增 `GET /api/entry/engagements/(\d+)/instance\.xbrl`；`web/real.js` 顶部操作区新增 Request letter (.docx) 与 Draft XBRL (.xbrl) 按钮、Statements tab Group consolidation 面板、Overview Group consolidation chip。
- 版本 0.19.0 / `AAF/0.19`；tests 39/39（test_07：Group Ltd → 合并 revenue 254,000 / GP 204,000 / opex 92,400 / operating 101,600 / PBT 96,600 / tax 7,160 / profit 89,440（NCI 3,888 / owners 85,552）/ assets 323,600 / liabilities 100,000 / equity 223,600（owners 206,880 / NCI 16,720）/ CTA 360 / elim 2 行 10,000 balanced / 6 checks 全过；Subsidiary A 80% EUR 1.1/1.08 assets 83,600 net 83,600 profit 19,440 cta 360 nci 16,720/3,888；notes 15 条 N-15；23 sheets；memo 段落；instance.xbrl 200 / XML / Revenue 200000.00 c-cur-dur u-USD −2 / Assets 250000.00 c-cur-ins / Equity 140000.00 / ProfitLoss 70000.00 / 22 facts / 2 contexts / 1 unit；FX Missing Ltd → missing ["EUR"]、cta 0、warning、sufficiency Moderate Foreign exchange translation、profit 88,000；单实体回归 consolidation unavailable、notes 14、23 sheets）；ADR 0029。
- 边界：不是审计意见 / 不是法定审计档案 / 不签字；合并仅 shadow schedule（直接持股、无商誉/公允价值/分步收购/递延税/额外内部利润抵销/合并现金流量表；权益按 closing rate；抵销依赖上传表）；XBRL 为有限核心元素草稿（不验证、无附注 tagging、不报送）；OCR 不做（需第三方引擎，与无额外依赖冲突）；法域本地化不做（需用户先选定法域，保持法域中立）；合成 #10 口径与产物不变。

## v0.20.0 真实数据自动化第六批（ADR 0030，2026-12-30）

- 触发：用户要求"做到 maximum 为止"，强调 AI 核心是自动分辨 / 自动做。
- `entry.py`：`_num` 升级（€/£/¥、EUR/GBP/SGD/MYR/HKD/AUD/CAD/JPY/CNY/RM、k/m/b 后缀、nil/n/a、括号负数；% 仍 None）；`_analyze_table` 前置标题修正（首行非空 <2 → 前 7 行找 ≥2 非空表头）；`DATASET_LABELS["adjustments"] = "Adjusting journals (CJE / RJE)"`；adjustments 文件名关键词（adjusting / audit_adjust / proposed_adjust / cje / rje）；validate warning（adjustments 专用；supporting 文案改为 analytics 按表头与内容重分类）；模板 `Adjusting_journals_template.csv`。
- `real_analytics.py`（**ENGINE_VERSION = 8**）：
  - `_normalize_table(headers, rows)` → (headers, body, header_row, pre_rows_text)：去空行列、截断尾部空列、前 8 行选表头（f≥2 且 ≥max(2,int(max_fill×0.6))，score=f+text_cells×0.5−i×0.25）、数据行裁剪补齐。`_table_scale(headers, filename, pre_rows_text)`：thousands/'000/000s/(000)/usd 000 → 1000；millions/million/mn/(m)/usd m → 1e6。`_load_uploads` 用 normalize + classify，表条目记录 classification/header_row/pre_rows_text；compute all_tables 透传。
  - `_classify_dataset(headers, rows, filename, sheet, meta)`：fn_map（adjustments/eliminations/group_structure/fx_rates 75 分，其余 40；顺序 adjustments → confirmation → group → fx → eliminations → trial → GL → MA → ap → ar → ppe → inventory → payroll → related → bank → legal）+ 表头 / 内容规则（TB/GL/MA……；meta 标签 +12 兜底；TB↔GL 矛盾修正）；返回 `{dataset, confidence, score, margin, reasons, candidates}`；confidence：High（≥60 且领先 ≥15）/ Medium-High（≥35）/ Medium（≥18）/ Low；无 ≥12 → other。`_detect_dataset` 为包装。
  - `_parse_tb`：scale 乘 debit/credit/balance/prior；输出 `scale / scale_note / header_row`；assumptions 追加缩放与 header 行说明；documents 加 `classification`；Low confidence 非 other 主表 warning。
  - `_extract_document_facts(documents)`：evidence 文档（有 text_excerpt）→ document_type；金额（事实词 label + 货币 + 数字；过滤 1900–2100 纯 4 位年份）/ 百分比（rate/interest/tax/discount/charge ≤100）/ invoice 编号（`Invoice INV-2041`，regex `invoice\s*(?:no\.?|number|#)?\s*[:#]?\s*([A-Za-z]{2,6}[-/]?\d{2,10})`）；每文档 ≤18 fact `{kind, label, value, currency|unit, excerpt}`；`extracted_facts_count`；result `document_facts = {documents_with_facts, fact_count, documents, note}`；summary `document_facts_count`。
  - `_parse_adjustments` / `_apply_adjustments`：adjustments 表（journal_no / type / account_code / account_name / account_type / debit / credit / description）→ journals（balanced = |debit−credit| ≤0.01；type 缺省 RJE/reclass → RJE 否则 CJE）；调整行按 code → name → `_classify_account` 归类，net = debit − credit 追加到 TB accounts → `_statement_core`；changes（P&L 10 行 + Total assets / liabilities / equity 有变动的）；不平衡 journal 仍应用但 checks 追加 "Each adjusting journal balances (debits = credits)" Failed；`adjustments = {available, entries, journals, balanced, adjusted{sfp, pl, checks, all_checks_passed}, changes, profit_unadjusted, profit_adjusted, profit_impact, note}`；summary `adjustments_available / adjustments_journals / adjustments_balanced / adjusted_profit / profit_impact`；sufficiency 不平衡 → Moderate "Adjusting journals"。
  - `_compute_ratios` / `_ratios_block`：12 比率（gross / operating / net margin、effective tax rate、current、quick、receivable days、inventory days、payable days、debt to equity、interest cover、ROE）current / prior；result `ratios`；summary `ratios_available`。
  - `_sheets` → **26 sheets**（+ Document Facts、Adjusting Journals、Ratio Analysis，Draft Notes 后、Boundary 前）；Documents 末尾三列 Classification confidence / Classification reasons / Extracted document facts；Summary 加 extracted facts / adjusting journals & profit impact 行；memo §5 加 pro forma / document facts / ratio 段落。`web/real.js`：Statements tab Ratio analysis 与 Adjusting journals & pro forma 面板；Files tab Document facts 面板；Overview Document facts chip 与条件 Adjustments chip。
- 版本 0.20.0 / `AAF/0.20`；tests 39/39（test_07：Maximum Pack Ltd → export2.csv preamble TB '000 → scale 1000、header_row 2、revenue 200,000、balance 400,000；book1/2/3 通用文件名内容识别 ar_aging / management_accounts / general_ledger（Medium-High / High / Medium-High）、AR Agrees、MA 9/9 agree；Invoice_2041.txt → 3 facts（Total amount due 12,500.00 USD、Interest 7.5%、INV-2041）；12 比率值（gross 75.0、operating 40.0、net 35.0、ETR 6.67、current 3.4、quick 3.0、receivable days 54.75、inventory days 146.0、payable days 292.0、D/E 42.86、interest cover 16.0、ROE 50.0、prior None）；调整 3 journals 6 entries → profit 70,000 → 64,500（impact −5,500），changes 9 行，adjusted SFP 248,500 / 114,000 / 134,500 balanced、checks 全过；summary & 26 sheets & memo 断言；Unbalanced Adj Ltd → balanced False、adjusted profit 69,000、SFP 250,000 / 110,900 / 139,000 unbalanced、checks 2 项 Failed、sufficiency Moderate Adjusting journals；旧场景 sheet 数 26、其余通过）；ADR 0030。
- 边界不变：不是审计意见 / 不是法定审计档案 / 不签字；分类是启发式评分（非语义理解）；仅 preamble + 单行表头；缩放仅 TB 且依赖明确字样；文档事实是正则线索（无 OCR / 无语义模型，需人工核对）；调整分录依赖用户上传（不自动判定错报、不生成金额、无税务影响、不审批）；比率用期末余额；仍无 OCR / 法域本地化 / 完整附注 / 合并现金流量表 / XBRL 验证；合成 #10 口径与产物不变。

## v0.53.0 PDF / DOCX 表格抽取（ADR 0063，2026-12-31，GOAL M1.4 + M1.5）

- `/pdf/tables/bytes` / `/docx/tables/bytes`；evidence PDF/DOCX 表格入结构化；engine 37；版本 0.53.0 / `AAF/0.53`；GOAL 35/47（M1 5/5）。

## v0.52.0 M1.1–M1.3 表头 / 前向填充（ADR 0062，2026-12-31）

- `_normalize_table` 多级表头循环、重复页表头跳过、首列前向填充；engine 36；版本 0.52.0 / `AAF/0.52`；GOAL 33/47。

## v0.51.0 拟议分录 + pro forma 过账（ADR 0061，2026-12-31，GOAL M5.2 + M5.3）

- `_build_proposed_journals`；`settings.post_accepted_adjustments`；`proposed_adjustments_posted`；engine 35；版本 0.51.0 / `AAF/0.51`；GOAL 30/47（M5 3/3）。

## v0.50.0 MUS 简化 Stringer 上限（ADR 0060，2026-12-31，GOAL M5.1）

- `_sampling_evaluation` basic_precision = interval×3；upper_limit = |projected| + basic_precision；se1 58,400；engine 34；版本 0.50.0 / `AAF/0.50`；GOAL 28/47。

## v0.49.0 M4.3–M4.7（ADR 0059，2026-12-31）

- 递延税拆分 / delivery 截止 / going concern 预测 / nrv_evidence / ROU split；M4 Completion Ltd；engine 33；版本 0.49.0 / `AAF/0.49`；GOAL 27/47（M4 7/7）。

## v0.48.0 IFRS 9 三阶段 ECL（ADR 0058，2026-12-31，GOAL M4.1）

- `settings.ecl_model` 三阶段 ECL（Stage 1 660 / Stage 2 990 = 1,650；AR-ECL）；默认账龄桶矩阵保持；engine 32；版本 0.48.0 / `AAF/0.48`；GOAL 22/47。

## v0.47.0 折旧方法扩展（ADR 0057，2026-12-31，GOAL M4.2）

- `_depreciation_recalc` 直线 / 余额递减 / 工作量法；Depreciation Methods Ltd；engine 31；版本 0.47.0 / `AAF/0.47`；GOAL 21/47；合成 #10 不变。

## v0.46.0 IFRS missing 动态化（ADR 0056，2026-12-31，GOAL M3.11）

- `missing_detail` / `missing` / `missing_counts`；summary / Summary sheet / IFRS sheet；Segments Risk Ltd（available 5 / missing input 3 / not applicable 2）；engine 30；版本 0.46.0 / `AAF/0.46`；GOAL 20/47（M3 11/11）；合成 #10 不变。

## v0.45.0 M3.4–M3.10 完整附注包（ADR 0055，2026-12-30）

- 新数据集 segments / revenue_disaggregation / related_party_transactions / contingencies；IFRS 7 式 financial_risk；递延税逐项明细；Group information / Business combinations and goodwill notes；summary 11 键 / sheet / memo / UI；Segments Risk Ltd；engine 29；版本 0.45.0 / `AAF/0.45`；GOAL 19/47；合成 #10 不变。

## v0.44.0 EPS + 股份支付披露（ADR 0054，2026-12-30，GOAL M3.3）

- `settings.eps_inputs` / `share_based_payments`；`_eps_and_share_based`；notes 条件追加；summary 6 键 / sheet / memo / UI；新 EPS Share Scheme Ltd（weighted 110,027.3973；basic 0.2545；diluted 0.2436；SBP 7,000）；engine 28；版本 0.44.0 / `AAF/0.44`；GOAL 12/47；合成 #10 不变。

## v0.43.0 重大判断与会计估计结构化附注（ADR 0053，2026-12-30，GOAL M3.2）

- `_judgements_and_estimates` + `settings.judgements_estimates`；notes 末尾追加；summary 3 键 / sheet / memo / UI；新 Judgements Estimates Ltd（默认 3 → 追加 2 → 5；清空恢复 3）；既有 notes count +1 同步；engine 27；版本 0.43.0 / `AAF/0.43`；GOAL 11/47；合成 #10 不变。

## v0.42.0 会计政策文本覆盖（ADR 0052，2026-12-30，GOAL M3.1）

- `settings.policy_overrides`（7 规范键 + 别名；非法 400）；D-02 policy_text / policy_source（显式占位）；policies_total / provided / placeholder；summary 2 键 / sheet / memo / UI `#set-policy`；新 Policy Text Ltd（默认 0/7；3 项覆盖 → 3/7；清空恢复 0）；engine 26；版本 0.42.0 / `AAF/0.42`；GOAL 10/47；合成 #10 不变。

## v0.41.0 联营 / 合营权益法 + 内部交易未实现利润抵销（ADR 0051，2026-12-30，GOAL M2.6）

- `interest_type` / `investment_carrying_amount`；associates equity method；新数据集 `intercompany`；summary 3 键 / sheet / N-15 / memo / UI；新 Associates And Intercompany Group Ltd（associate carrying 44,000 / share 4,000；IC 2,500；assets 121,500 = equity 121,500；profit 1,500）；engine 25；版本 0.41.0 / `AAF/0.41`；GOAL 9/47；合成 #10 不变。

## v0.40.0 full goodwill + 分步收购（ADR 0050，2026-12-30，GOAL M2.5）

- `group_structure` 新可选列；full goodwill；NCI goodwill share；原持有权益 remeasurement 计入 P&L；credit 含 pre_carry；summary 2 键 / sheet / N-15 / memo / UI；新 Step Acquisition Group Ltd（GW 33,000；NCI goodwill share 8,000；remeasure 5,000；assets 133,000 = equity 133,000；NCI 28,000；owners 105,000）；engine 24；版本 0.40.0 / `AAF/0.40`；GOAL 8/47；合成 #10 不变。

## v0.39.0 收购公允价值调整（ADR 0049，2026-12-30，GOAL M2.4）

- `group_structure` 可选 `fv_uplift_ppe / fv_uplift_inventory / fv_uplift_life_years`；PPE uplift + 折旧 / 存货 uplift 释放至 COGS / elimination reserve 平衡 / NCI FV 调整；`fair_value_adjustments` + summary 2 键 + sheet + N-15 + memo + UI；新 Fair Value Uplift Group Ltd（GW 4,000；assets 122,000 = equity 122,000；NCI 23,600；owners 98,400；profit −7,000）；engine 23；版本 0.39.0 / `AAF/0.39`；GOAL 7/47；合成 #10 不变。

## v0.38.0 递延税 temporary differences（ADR 0048，2026-12-30，GOAL M2.3）

- 新数据集 `temporary_differences`；`_deferred_tax`（statutory_tax_rate；DTA/DTL/net/status）；result / summary 4 键 / Summary sheet / Substantive Tests section / notes 附注 / memo / UI；新 Deferred Tax Detail Ltd（DTA 4,000 / DTL 6,000 / net −2,000；items 3 / skipped 1）；engine 22；版本 0.38.0 / `AAF/0.38`；GOAL 6/47；合成 #10 不变。

## v0.37.0 合并现金流量表（ADR 0047，2026-12-30，GOAL M2.2)

- 各合并实体上年 TB → 上年合并 SFP（当年 FX 利率 + 同一收购抵销）→ `_build_cash_flow` 间接法；`consolidation.cash_flow`（含 basis / prior_entities / prior_fx_cta_total / prior_acquisition_eliminations）；缺失实体 unavailable + reason；`_apply_acquisition_eliminations` 助手；summary 3 键 / sheet / memo / UI；新 Group Cash Flow Ltd（net = actual 40,000；diff 0；balanced；estimated；GW 40,000）；Goodwill Posting 缺上年 TB unavailable；engine 21；版本 0.37.0 / `AAF/0.37`；GOAL 5/47；合成 #10 不变。

## v0.36.0 商誉入账到 shadow consolidated SFP（ADR 0046，2026-12-30，GOAL M2.1）

- `_build_consolidation` 自动收购抵销：母公司投资账户抵销 / 正商誉入账 Intangible assets / 负商誉 other_income bargain purchase gain / 平衡项 Other reserves consolidation elimination reserve；无投资账户 memo-only 保持旧行为；`goodwill` / `acquisition_eliminations` / summary 2 键 / Summary 与 Consolidation sheet / N-15 / memo；新场景 Goodwill Posting Group Ltd（posted 10k / bargain 10k / eliminated 160k / assets 210k = equity 210k / NCI 40k / owners 170k）；Tiered Group 旧场景不变；engine 20；版本 0.36.0 / `AAF/0.36`；GOAL 4/47；合成 #10 不变。

## v0.35.0 一键审计包 + 交付物追溯（ADR 0045，2026-12-30，GOAL M6.2 + M6.3）

- `_app_version` / `_doc_footer`（footer + core props）；4 个 DOCX 接入；Boundary `Deliverable provenance`；`audit_pack_zip` + 路由 `/audit-pack.zip`（8 条目 + manifest sha256；固定 ZIP 时间戳）；`/real` `Audit pack (.zip)`；test_07 断言 footer / ZIP / manifest / 逐文件 sha256 / provenance / 二次 GET；engine 19 不变；版本 0.35.0 / `AAF/0.35`；GOAL 3/47；合成 #10 不变。

## v0.34.0 ISA 700 式审计报告草稿 + KAM 主题抽取（ADR 0044，2026-12-30，GOAL M6.1）

- `_kam_topics(result)` 共用；`audit_report_draft_docx(result)` + 路由 `audit-report-draft.docx`（`Audit_Report_Draft_Not_Signed.docx`）；`/real` 按钮 `Audit report draft (.docx)`；ISA 700 要素草稿 + 永不签字/不发表意见边界；engine 19 不变；test_07 断言 `_kam_topics(an18)` 两项 + XML 24 元素 + 不含签名；GOAL M6.1 打勾（1/47）；版本 0.34.0 / `AAF/0.34`；合成 #10 不变。

## v0.33.1 侧栏清理（2026-12-30）

- 删除工作台侧栏底部 "ENGAGEMENT FILE" 指标卡（`web/index.html` `.mcp-mini.file-mini` / `#side-file-note`），保留 `.side-boundary` 一行 `Synthetic data only · Not a real audit · L4 human gate`；`web/app.js` 移除填充逻辑；`web/styles.css` 移除 `.mcp-mini` / `.mcp-mini-head` / `.file-mini`。版本 0.33.1；合成 #10 不变。

## v0.33.0 可配置 ECL 矩阵利率 + ISA 450 式未更正错报汇总指标（ADR 0043，2026-12-30）

- `settings.ecl_rates`（默认 {}）：5 桶（current / 0-30, 31-60, 61-90, 91-180 or over 90, over 180），别名规范化；非法（未知桶 / 非对象 / 非数值 / 超 0–100）→ 400；`_ecl_indication(..., cfg)` 覆盖默认 1/5/10/25/50% 并输出 `rates_source` / `custom_rates_applied`；note / sheet 标题 / memo 动态；UI `#set-ecl`。
- `_misstatement_summary`（`_apply_workflow` 内）：accepted dispositions 总额 + 抽样 known/projected + proposed journals impact（单列）→ combined_indicator；materiality 分级 none / not_compared / below_trivial / below_performance / below_overall / at_or_above_overall；result `misstatement_summary`；summary `misstatement_accepted_total / misstatement_combined / misstatement_level`；Summary sheet 行；Substantive Tests 区块；memo 段；`/real` 面板。
- 测试 39/39（engine 18→19 4 处）：custom ECL → 7,000.00 / 23.33% / AR-ECL 7,000 / note 5 桶 / 自定义 memo；重置 → 2,700.00 / illustrative default；workflow：sampling 2,500 → projected 3,650，combined = accepted + 3,650；清空后 accepted only，level 按阈值；sheet / memo 断言。版本 0.33.0 / `AAF/0.33`；ENGINE_VERSION 19；30 sheets；合成 #10 不变。

## v0.32.0 分层合并 + 商誉备忘 + 两行跨列表头（ADR 0042，2026-12-30）

- `_build_consolidation`：`effective_pct` parent 链递归；entities 增 effective_ownership_pct / goodwill；role `subsidiary (indirect)`；NCI effective；`_parse_group_structure` 支持 acquisition_cost / fair_value_net_assets；`consolidation.goodwill{total, bargain_purchase_gain_total, entities[], note}`（partial goodwill；备忘不入 SFP）；Consolidation sheet 追加 Effective ownership % / Goodwill（旧索引不变）+ Goodwill 区块；memo / N-15 note / summary consolidation_goodwill_total / UI。
- `_normalize_table` 两行 / 跨列表头：父表头空单元格 + 下一行纯文本短标签子表头 → 父表头填充 span 后与子表头合并；`_ma_col_role` `% / percent / pct / margin` → other（MA 仅用 Amount 列）。
- 测试 39/39（engine 17→18 4 处；新 Tiered Group & Wide Table Ltd：Parent P Ltd TB + Sub A + Sub B + Group_structure 80% acq 90k FV 100k / 70% acq 65k FV 100k + 两行表头 MA → 3 entities；Sub A eff 80 / NCI 20,000 / GW 10,000；Sub B indirect eff 56 / NCI 44,000 / GW 9,000；NCI 64,000；GW 19,000；assets 330,000 = equity 330,000（owners 266,000）；notes / memo / sheet / MA 2 列 3 Agrees）。版本 0.32.0 / `AAF/0.32`；ENGINE_VERSION 18；30 sheets；合成 #10 不变。

## v0.31.0 后续回款匹配 + IFRS 披露草稿大纲（ADR 0041，2026-12-30）

- 后续回款：新数据集 `subsequent_receipts`（entry `DATASET_LABELS`、文件名关键词、表头检测；classifier fn_map + header 45）；`_subsequent_receipts(tables, statements, year_end)`：解析 customer / receipt_date / amount / invoice；只取 date > year_end（≤ year_end → prior count）；按规范化客户名匹配 ar_aging 客户（互相包含）→ matched `{customer,date,amount,invoice,ar_outstanding,fully_settled}` / unmatched；输出 `subsequent_receipts{available, file, year_end, receipts_count, post_year_end_count, prior_to_year_end_count, total_received, matched_count, unmatched_count, matched[], unmatched[], note}`；无 candidate；summary 4 字段；Summary sheet 行；Substantive Tests 分区；memo 段；UI panel + chip。
- IFRS 披露大纲：`_build_ifrs_disclosures(eng, statements, notes, supporting, consolidation, lease_recalc, tax_reconciliation, going_concern, subsequent_events, doc_count)` → `ifrs_disclosures{available, framework, year_end, currency, documents_registered, sections[], section_count, note_count, missing[], status, note}`；sections D-01 Statement of compliance (draft)、D-02 Significant accounting policies (draft outline)（Basis of preparation / Revenue IFRS 15 / Leases IFRS 16 / PPE IAS 16 / Inventories IAS 2 / Financial instruments IFRS 9 / Income tax IAS 12）、D-03 Going concern、D-04 Events after the reporting period（subsequent_events available）、D-05 Related party disclosures、D-06 Leases（lease_recalc available）、D-07 Income tax reconciliation、D-08 Commitments and contingencies、D-09 Consolidation and NCI（consolidation available）、D-10 Notes index；missing 固定 10 类；summary `ifrs_disclosures_available / ifrs_disclosures_sections`；Summary sheet 行；**新 sheet `IFRS Disclosures`**（Substantive Tests 后）→ **30 sheets**；memo 段；Statements `IFRS-style disclosures (draft)` 面板 + Overview chip。
- 测试 39/39：既有 sheet 数 29→30（sh9/10/11/13/15/16/17 + sh15_wf）、sh9[-10:] / sh13[-9:] / sh16[-7:] / sh17[-7:] 含 IFRS Disclosures、engine 16→17（4 处）；Substantive & Vouch Ltd 增上传 Subsequent_receipts_2026.csv（Alpha 4,000 2026-01-20 INV-A1；Beta 20,000 2026-02-01 INV-B1；Gamma 3,000 2026-03-01 INV-G1；Beta 500 2025-12-15 INV-OLD）→ dataset subsequent_receipts；receipts_count 4 / post 3 / prior 1 / total 27,000 / matched 2（Alpha 4,000 vs 10,000 not fully；Beta 20,000 vs 20,000 fully）/ unmatched 1 Gamma；summary 4 字段；sheet 行；memo 两段；disc available / framework / year_end / currency / section_count 7 / note_count = notes count / missing 10 / refs [D-01,D-02,D-03,D-05,D-07,D-08,D-10] / D-02 7 policies / summary ifrs 2 字段；IFRS Disclosures sheet 行；Cutoff Lease Tax Ltd disc section_count 9 / refs 含 D-04、D-06（D-04 文本 subsequent-event mention；D-06 expected PV）/ summary 9；subsequent_receipts unavailable。
- 文档：ADR 0041（§4 backlog：复杂合并、对外发送、多列/跨页表格、法域本地化、完整附注全文）、README §4.1.19 + 版本条目、AGENTS §28、architecture / product / coverage matrix / memory / tasks 同步。版本 0.31.0 / `AAF/0.31`；ENGINE_VERSION 17；30 sheets；合成 #10 不变。

## v0.30.0 收入截止、租赁 PV、税会调节、持续经营压力/敏感性、期后事项 + 报告草稿（ADR 0040，2026-12-30）

- 收入截止 `_revenue_cutoff(journals, tb, doc_facts, year_end, mat)`：revenue journal 按 amount / identifier 匹配文档 facts；near ±7 天；例外：journal ≤ year-end 且 doc date > year-end；|jd−dd|>30 天；≥PM High；unmatched_near_year_end；candidate CUTOFF。
- 租赁 PV `_lease_recalc(tables, statements)` + 新数据集 `lease_schedule`（entry label / filename / header detect；classifier fn_map + header；PV = pay×[1−(1+r)^−n]/r，advance ×(1+r)；monthly×12 / quarterly×4；term_months→years；pct/>1→/100；compare TB Lease liabilities；≥PM → LEASE-PV candidate）。
- 税会 `_tax_reconciliation(statements, cfg, mat)` + `settings.statutory_tax_rate`（None default；0–100 校验 400）；expected = PBT×rate/100；difference = actual − expected；≥PM → TAX-ETR candidate；UI `#set-tax`。
- 持续经营 `_going_concern(statements, cash_flow, mat)`：indicators（net_assets / cash / current / quick / interest cover / OCF / burn / runway / revenue / GM% / profit / borrowings / ETR）；flags 8 类；level 3 档；sensitivities Revenue −10/20/30%、GM −2/−5pp、AR 延迟 30/60d、利率 +1/+2pp；无 candidate。
- 期后事项 `_subsequent_events(documents, year_end)`：post year-end 日期 + 摘录 + strong words / negative phrases / context（subsequent / after year-end 等）→ significance 三档；significant_count。
- 附注条件追加 `_build_notes(..., lease_recalc, tax_reconciliation, going_concern, subsequent_events)`：Lease liabilities (lease schedule) / Income tax reconciliation / Going concern（flags）/ Subsequent events（significant_count>0）。
- 报告草稿 `report_drafts_docx(result)` + GET `/api/entry/engagements/{id}/report-drafts.docx`（`Report_Drafts_Management_Letter_Representation_Letter_KAM.docx`）：Management representation letter（8 声明 + 空签名）、Management letter（未解决候选 + 未收到数据请求 + 行动）、KAM draft（7 类主题 Why / How；partner judgement）、Boundary；header `Report drafts (.docx)` 按钮。
- result 5 键；summary 13 字段；Summary sheet 5 行；Substantive Tests 5 新分区（仍 29 sheets）；memo 5 段；`Other substantive tests` 面板 + Overview 5 chips；ENGINE_VERSION 16。
- 测试 39/39：新 Cutoff Lease Tax Ltd 场景（TB 见 ADR；Lease L-01 40,000/1y/5%/arrears；GL JV-777 50,000 2025-12-30；Invoice INV-777 2026-01-08 Beta Trading Ltd 50,000；Board minutes 2026-02-15 subsequent acquisition）→ lease PV 38,095.24 vs TB 40,000 diff −1,904.76 Difference / LEASE-PV 1,904.76 Medium；cut-off JV-777 2026-01-08 −9 days High / CUTOFF 50,000 High；going concern No indicators / net assets 120,000 / cash 90,000 / current 3.67 / quick 3.67 / interest cover 17 / GM 70% / Rev−10% profit −14,000 post profit 56,000 / GM−2pp −4,000 / AR60d cash −32,876.71 post cash 57,123.29；subsequent mention_count 2 / significant 1（Board acquisition review required；Invoice post year-end noted）；notes 含 Lease liabilities (lease schedule) / Subsequent events，无 tax note；POST statutory_tax_rate 20 → expected 16,000 / actual 10,000 / diff −6,000 / ETR 12.5% / TAX-ETR 6,000 High / tax note added；120 → 400；29 sheets；Substantive Tests 行；memo 5 段；report-drafts 200 + filename + 三段标题 + NOT SIGNED + KAM 1 + LEASE-PV；engine 15→16（4 处）；既有断言不变。
- 文档：ADR 0040（§9 backlog：完整 IFRS 附注、对外发送、复杂合并、回款匹配、多列/跨页表格、法域本地化）、README §4.1.18 + 版本条目、AGENTS §27、architecture / product / coverage matrix / memory / tasks 同步。版本 0.30.0 / `AAF/0.30`；ENGINE_VERSION 16；29 sheets；合成 #10 不变。

## v0.29.0 更多实质性程序：存货 NRV + 应收 ECL 指示 + 银行余额调节重算（ADR 0039，2026-12-30）

- 存货 NRV：`_inventory_nrv`（inventory listing：qty / unit_cost（或 cost）/ NRV / item name）；cost_value = qty×unit_cost，nrv_value = qty×nrv，write-down = max(0, cost−nrv)；输出 `inventory_nrv{available,file,items_count,cost_total,nrv_total,write_down_required,affected_count,affected_items,status,note}`；write_down ≥ PM → candidate `INV-NRV`（title `Inventory NRV write-down indicated`；≥ overall High 否则 Medium；locator `inventory listing NRV test`）。
- 应收 ECL：`_ecl_indication`（ar_aging outstanding + ageing bucket / days overdue；固定 illustrative rates current/0-30 1%、31-60 5%、61-90 10%、91-180 or over 90 25%、over 180 50%；`_ecl_bucket` 规范化 bucket 文本与天数）；输出 `ecl_indication{available,file,items_count,receivables_total,required_allowance,weighted_rate_pct,buckets,unbucketed_items,rates_pct,status,note}`（note：illustrative only、非 IFRS 9 计量）；allowance ≥ PM → candidate `AR-ECL`（title `Indicative ECL allowance on receivables`；≥ overall High 否则 Medium；locator `AR ageing ECL indication`）。
- 银行余额调节：entry `DATASET_LABELS["bank_reconciliation"] = "Bank reconciliation"`；entry 文件名检测（bank_recon/bank recon/bank_reconciliation/bank reconciliation，排在 bank_statement 前）与表头检测（outstanding + cheque/check/deposit + balance）；real_analytics `_classify_dataset` fn_map 同样先于 bank_statement + header 45 分；validate warning 列表含 bank_reconciliation。`_bank_reconciliation`：宽表（bank_balance / outstanding_deposits / outstanding_cheques / book_balance）或明细表（item_type/type/item/description + amount/value）；adjusted = bank + deposits − cheques；book 缺失回退 TB Cash and cash equivalents；difference = adjusted − book；Agrees ±0.01 否则 Difference；输出 `bank_reconciliation{available,file,bank_balance,outstanding_deposits,outstanding_cheques,adjusted_bank_balance,book_balance,book_source,difference,status,note}`；Difference → candidate `BANK-REC`（title `Bank reconciliation difference`；≥ PM High 否则 Medium；locator `bank reconciliation recomputation`）。
- `_analyze_supporting_datasets` inventory：vcol 优先 value/amount/carrying/total（排除 unit/per）；否则 qty + unit_cost → Σ qty×unit_cost；否则 col_sum cost。result 3 键；summary `inventory_nrv_available / write_down`、`ecl_indication_available / allowance`、`bank_reconciliation_available / status / difference`；Summary sheet 3 行；Substantive Tests sheet 三新分区（仍 29 sheets）；memo 三段；`/real` Statements `Other substantive tests` 面板 + Overview 3 chips。
- 测试 39/39：Substantive & Vouch Ltd 扩展上传 — Inventory_listing（A Widget A 200×50 NRV 30；B Widget B 500×20 NRV 25）→ cost 20,000 / NRV 18,500 / write-down 4,000 / affected Widget A / INV-NRV 4,000 High；AR_ageing（Alpha 10,000 90+；Beta 20,000 0-30）→ allowance 2,700（weighted 9.0%；buckets 0-30 20,000×1%=200；91-180 or over 90 10,000×25%=2,500）/ AR-ECL 2,700 High；Bank_reconciliation（130,000 / 5,000 / 15,000 / book 118,000）→ adjusted 120,000 / diff 2,000 / Difference / BANK-REC 2,000 High；上传 meta dataset bank_reconciliation；supporting inventory 20,000 Agrees / ar_aging 30,000 Agrees；summary 7 字段；29 sheets；Substantive Tests 行断言；memo 三段（Inventory NRV / Receivables ECL / Bank reconciliation）；engine 14→15（4 处）。既有 ar_real ECL 1,420 < PM 1,500 不生成 AR-ECL candidate，旧 candidates_total 9 等断言不变。
- 文档：ADR 0039（§6 backlog：收入截止、租赁表、税会调整、持续经营、完整附注、对外函证等）、README §4.1.17 + 版本条目、AGENTS §26、architecture / product / coverage matrix / memory / tasks 同步。版本 0.29.0 / `AAF/0.29`；ENGINE_VERSION 15；29 sheets；合成 #10 不变。

## v0.28.0 多要素凭单核对 + 折旧重算（ADR 0038，2026-12-30）

- 文档事实：`_extract_document_facts` 新增 `date`（DD Month YYYY → ISO；否则 ISO YYYY-MM-DD；label `document date`）与 `party`（Supplier / Vendor / Seller / From / Issued by / Billed by / Counterparty / Customer 后名称，清理 / 截断 60，label `party`）；上限 18→24；note 含 date / party。
- 多要素匹配 `_match_sample_support`：逐文档比较 amount（±0.01）/ identifier（id+desc）/ date（±45 天，basis `document date within 45 days of journal date (N day(s))`）/ party（去 the,and,ltd,limited,inc,incorporated,llc,plc,bhd,sdn,co,corp,corporation,gmbh,pty,sa,ag 后前三个有效词全部出现在 desc，basis `party name appears in journal description`）；`support_matches[]` 每项带 `element`；每项 `match_elements`（排序去重）与 `match_strength`（Strong ≥2 / Partial 1 / None 0）；主要素要求：无 amount / identifier 时 matches 清空（date / party 仅佐证）；sampling `strong_matches / partial_matches`；note "Possible matches only (multi-element lead test) ... not audit evidence of occurrence"；summary `sampling_strong_matches / sampling_partial_matches`；Summary sheet 行；Sampling sheet 行 `Match strength (strong 2+ elements / partial 1 element)`；选中行 Support 单元格追加 ` — <Strength> (<elements>)`；memo 追加 strength；`/real` sampling 面板 strength。
- 折旧重算 `_depreciation_recalc(ppe_tables, statements)`：Cost / Residual / Useful life / Method / Depreciation(当期) / asset name；跳过空行合计、缺 cost 或 life≤0（skipped_rows）与 reducing/declining/balance/db/unit/production/activity 方法（unsupported_method_rows）；直线法 expected=(cost−residual)/life；对比 TB `depreciation_amortisation` → `recorded_tb_depreciation / difference / status`（Agrees / Difference / Not compared）；register reported 列 → `register_reported_depreciation / register_reported_difference`；assets 逐项；result `depreciation_recalc`；summary `depreciation_recalc_available / status / difference`；Summary sheet 行；**新 sheet `Substantive Tests`**（Document Financials 后）→ **29 sheets**；memo 段；Statements 面板 + Overview chip；Difference → candidate `DEP-RECALC`（title `Depreciation recalculation difference`；≥PM High 否则 Medium；source_file register；locator `PPE register depreciation recalculation`）。
- 测试 39/39：既有更新 — Invoice facts 3→4（date 2025-03-15）；df13 count / Documents col / memo `4 fact(s)`；v0.21 JV-1003 Partial `["amount"]`、summary strong 0 / partial 1、Sampling sheet `0 / 1`、cell `... — Partial (amount)`、memo strength；sheet 数 28→29（sh9/10/11/13/15/16）、sh9[-9:] / sh13[-8:] / sh16[-6:]；engine_version 13→14（4 处）。新场景 **Substantive & Vouch Ltd**：TB + `PPE_register_2025.csv`（Plant machinery 60,000/6/accum 12,000/reported 10,000；Office equipment 40,000/8/accum 8,000/reported 5,000）+ GL（JV-9001 Invoice INV-2041 from Northwind Supplies dated 12 June 2025，12,500，Manual）+ Invoice_2041.txt（dated 10 June 2025；Supplier Northwind Supplies Ltd；USD 12,500.00；7.5%）→ facts date 2025-06-10 / party Northwind Supplies Ltd / identifier INV-2041 / amount 12,500 / rate 7.5；sampling selected 1 / possible_matches 1 / pending 0 / strong 1 / partial 0；JV-9001 match_elements `[amount,date,identifier,party]` Strong；4 basis；dep expected 15,000 / TB 10,000 / diff 5,000 / Difference / register 15,000 / diff 0；assets Plant machinery / Office equipment；DEP-RECALC 5,000 High；summary 3 字段；29 sheets；Substantive Tests 行；Sampling sheet `1 / 0` 与 JV-9001 单元格 `— Strong (amount, date, identifier, party)`；memo 两段。
- 文档：ADR 0038（§4 backlog：银行余额调节、存货 NRV、ECL、收入截止、税会调整、持续经营、完整附注、对外函证等）、README §4.1.16 + 版本条目、AGENTS §25、architecture / product / coverage matrix / memory / tasks 同步。版本 0.28.0 / `AAF/0.28`；ENGINE_VERSION 14；29 sheets；合成 #10 不变。

## v0.27.0 例外事项处置流程 + 抽样评价与错报推断（ADR 0037，2026-12-30）

- 表（entry.ensure_schema）：`entry_candidate_dispositions`（engagement_id, ref, status, owner, response, evidence, reviewer_signoff, reviewer_name, signed_off_at, created_at, updated_at, UNIQUE(engagement_id, ref)）；`entry_sampling_findings`（engagement_id, journal_id, misstatement, note, updated_at, UNIQUE(engagement_id, journal_id)）。
- 处置：`DISPOSITION_STATUSES = (Open, Queried, Replied, Cleared, Accepted)`；流转 Open→{Queried}；Queried→{Replied, Open}；Replied→{Cleared, Accepted, Queried}；Cleared→{Replied}；Accepted→{Replied}；其他 400。Replied/Cleared/Accepted 需 response；Cleared 需 evidence；reviewer_signoff 仅 Cleared/Accepted 且需 reviewer_name；签核写 signed_off_at 并锁定（变更 400；`reopen:true` 回 Replied、清除签核、response 前缀 "Reopened after reviewer sign-off. "）。`update_candidate_disposition(conn, eid, ref, payload)`；API `POST /api/entry/engagements/{id}/candidates/{ref}/disposition`。
- `_apply_workflow(conn, eid, result)`：叠加 `candidates[].disposition{status, owner, response, evidence, reviewer_signoff, reviewer_name, signed_off_at, updated_at}`；`disposition_summary{total, open, queried, replied, cleared, accepted, signed_off, unresolved (=open+queried+replied), statuses, note}`；调用 `_sampling_evaluation` → `result.sampling_evaluation`；更新 summary `dispositions_total/open/queried/replied/cleared/accepted/signed_off/unresolved`、`sampling_evaluation_available / sampling_recorded_misstatements / sampling_estimated_misstatement / sampling_evaluation_conclusion`；compute cached 分支与写入前都调用（不要求重算）。
- 抽样评价：`_sampling_evaluation(sampling, findings, mat)`；certainty / sampled 分组；audited = book − misstatement；`sampling_tools.mus_evaluate(selection, audited)`；items 带 tainting_rate / projected_misstatement（certainty=misstatement；sampled=taint×interval）；输出 selected_count / recorded_count / items / known_misstatement / projected_total_misstatement / projected_additional / certainty_misstatement / projected_sampled_misstatement / sum_tainting_rates / interval / overall_materiality / performance_materiality / trivial / conclusion_level / conclusion / method / note；等级 pending（recorded 0）/ not_compared / below_trivial（≤trivial）/ below_performance（<PM）/ below_overall（<overall）/ at_or_above_overall（≥overall）。`update_sampling_findings(conn, eid, payload)`：items 或单 object；校验 journal 在 selected、finite、|misstatement| ≤ amount + 0.01、note ≤500；null 删除；API `POST /api/entry/engagements/{id}/sampling/findings`。
- 输出：Summary sheet 2 行；Exception Candidates sheet 15 列 + disposition 汇总行；Sampling sheet evaluation 区 + 逐项表；memo 两段（Exception dispositions / Sampling evaluation (MUS point-estimate projection, not a statistical upper limit)）；`/real` Risk tab `Update exception disposition` 表单（bindDisposition）+ 候选 5 列；Journal Analytics tab `Sampling evaluation & misstatement projection` 面板（每选中项 misstatement / note 输入 + bindSamplingEval）。
- 测试 39/39：Vouch & Fluctuation（eng15）追加 —— 初始 9 候选 total=open=unresolved=9、disposition Open；sampling_evaluation recorded 0 / pending / 3 items（JV-1001/2 30,000 certainty；JV-1003 12,500 sampled）；Open→Cleared 400；Open→Queried 200；Queried→Replied 无 response 400；带 response 200；Replied→Cleared 无 evidence 400；带 evidence + signoff Review Partner 200（cleared 1 / signed_off 1 / unresolved 8）；签核后改 Replied 400；第二候选 Open→Queried→Replied→Accepted；GET cached True summary (9,1,1,1,7)；findings JV-1003 2,500 + JV-1001 0 → recorded 2 / known 2,500 / interval 18,250 / projected 3,650 / additional 1,150 / level at_or_above_overall（overall 2,000 / PM 1,500 / trivial 100）；JV-1003 tainting 0.2 / projected 3,650；JV-1001 certainty 0 / projected 0 / recorded True；JV-1002 recorded False；JV-2001 & 20,000 → 400；清空 JV-1003 → recorded 1 / known 0 / projected 0 / below_trivial；sheets 28；Exception Candidates 15 列 + C-01 行（Cleared / Engagement team / response / Support pack p.2 / Review Partner）/ C-02 行（Accepted / response / signoff 空）；Sampling sheet evaluation 行；memo 两段；engine_version 12→13（4 处）。`ast.parse` / `node --check` / CJK/BOM 通过。
- 文档：ADR 0037（§4 backlog）、README §4.1.15 + 版本条目、AGENTS §24、architecture / product / coverage matrix / memory / tasks 同步。版本 0.27.0 / `AAF/0.27`；ENGINE_VERSION 13；28 sheets；合成 #10 不变。

## v0.26.0 文档数字解析（Document financials）+ 科目映射确认（ADR 0036，2026-12-30）

- Document financials：`_parse_document_financials(documents, statements)`；`_DOC_NUM_RE = r"\(?-?(?:[$€£¥]\s*)?\d[\d,]*(?:\.\d+)?\)?"`（不含前导空格）；逐行找 token → 前缀 label → `_ma_key` → `entry._num`；跳过 `%`、紧跟字母、1900–2100 年份（行内有后续数值）；同文档同 key 首行。hint（filename + text[:600] 含 management account / mgmt account / financial statement / statement of profit / statement of financial / profit and loss / profit & loss / p&l / income statement / balance sheet / trial balance / management pack）→ ≥2 行，否则 ≥3 行。比较 `_tb_map_from(pl, sfp)`：difference = doc − tb，|diff| ≤ 0.01 → Agrees 否则 Difference；Difference → candidate `DOC-FS`（≥PM High 否则 Medium；title `Document financials vs trial balance - <key>`；locator `document financial line: <label> (<key>)`）。result `document_financials{available, documents, document_count, line_count, comparisons, compared, differences, note, reason}`；summary `document_financials_available / documents / lines / compared / differences`；Summary sheet 2 行；`Document Financials` sheet（Document Facts 后）→ 28 sheets；memo `Document financials (numeric lines recognised in evidence text; leads only): ...`；Statements 面板 + Overview chip。
- Mapping quality / overrides：`_classify_account_detail`（`{cls, class_source, class_confidence, class_reason}`；source type / type+name / name / code / none；High / Medium / Low）；`_parse_tb` 存三字段；`_mapping_quality(tb)` → `tb.mapping_quality{available, total, high, medium, low, unknown, overrides_applied, needs_review[], note}`；summary `mapping_needs_review / mapping_overrides_applied`；Summary sheet 行；memo `Account mapping quality: ...`；Overview 面板；`CLASS_CHOICES` 10 类；`DEFAULT_SETTINGS["account_overrides"] = {}`；`_normalise_settings` 校验对象 / ≤500 / 合法 class（别名 revenue/sales→income、operating_expense(s)→expense、cost_of_sales→cogs、depreciation_amortisation→depreciation、finance_costs→finance）；`_apply_account_overrides` 在 key figures 前应用（`class_before_override`、`class_source=override`、`class_confidence=High`、`class_reason`）；UI `#set-overrides` JSON 文本框随 Recompute 提交。
- 测试 39/39：sheet 数 27→28（sh9/10/11/13/15）；sh9 最后 8 个 / sh13 最后 7 个含 Document Financials；engine_version 11→12（4 处）；Other Income & Cache Ltd 上传 `Management_Accounts_2025.txt`（Revenue 1,100,000 / COGS 400,000 / GP 700,000 / Opex 200,000 / PBT 430,000 / Profit 330,000）→ document_financials 1 / 6 / 6 / 2；Revenue & Gross profit 各 +100,000 Difference、其余 Agrees；DOC-FS 2 条 High 100,000（source_file + locator）；summary 5 字段；28 sheets + sheet 行断言；memo 两段；mapping_quality 12 High / needs_review []; POST analytics `{"account_overrides": {"7000": "expense"}}` → opex 220,000 / operating 430,000 / finance 0 / PBT 430,000 / other_income 50,000；overrides_applied 1；account 7000 expense / override / High / before finance；summary mapping_overrides_applied 1；bogus class → 400。手测 probe 同。
- 文档：ADR 0036（§4 backlog）、README §4.1.14 + 版本条目、AGENTS §23、architecture / product / coverage matrix / memory / tasks 同步。版本 0.26.0 / `AAF/0.26`；ENGINE_VERSION 12；28 sheets；合成 #10 不变。

## v0.25.0 外部 review 修复（ADR 0035，2026-12-30）

- 来源：DeepSeek 对 v0.23.0 `af54689` 的 review（缓存不失效；Revenue 含 Other income；Finance charges 归 operating；vouched 提法过强；cash flow 估算 / balanced 容差；quick ratio 未扣预付款；PDF 数字解析等 backlog）。
- 缓存：`real_analytics._uploads_fingerprint(conn, eid)` = sha256 of ordered `(id, sha256, status, status_detail, size_bytes, stored_rel, LENGTH(text_excerpt))`；`result.uploads_fingerprint`；缓存条件 engine_version == 11 且指纹一致；`entry.invalidate_analytics(conn, draft_id=?, engagement_id=?)`（update_draft / add_upload / delete_upload 调用）；`server.py` POST commit 成功后自动 `get_analytics(conn, eng_id, refresh=True)`（try/except）。`ENGINE_VERSION = 11`。
- Other income：`_OTHER_INCOME_WORDS`（other income / other operating income / interest income / rental income / dividend income / investment income / gain on disposal / gain on sale / foreign exchange gain / exchange gain / miscellaneous income / sundry income / fair value gain / share of profit）；`_INCOME_WORDS` 只留 revenue/sales/turnover/service income/fee income/commission income；class `other_income`；`_key_figures.other_income`、pbt + other_income、revenue benchmark 仅 income；`_statement_core` pl.revenue / pl.other_income、gross = revenue − cogs、operating = gross + other_income − opex − dep；check 名更新；`_analytical_review` 非零时加行；`_apply_adjustments` changes / `_build_notes` Other income / `_xbrl_pl_facts` OtherIncome（非零）/ `_MA_KEYS` / `_tb_map_from` / sheets（Financial Statements、Comparative、Consolidation）/ memo / `web/real.js` P&L Other income 行。
- Finance charges：`_classify_account` 扩关键词（finance cost(s)/finance charge(s)/interest expense/interest paid/interest payable/bank interest/borrowing cost(s)/loan interest/interest on borrowings）+ `name + " | " + type_raw` → `finance`；quick ratio = (CA − inventories − prepayments) / CL。
- 重命名：每项 `possible_match`；`sampling.possible_matches / pending_vouching`；`summary.sampling_possible_matches / sampling_pending_vouching`；note "Possible matches only ... a lead, not audit evidence of occurrence; ... remain pending vouching to source documents."；Sampling sheet 行 `Possible matches to extracted document facts (leads only; not vouched)`、列 `Possible match (pending vouching)`、无匹配 `No possible match`；Summary sheet 行；memo `Sample vouching (possible matches only, pending vouching): X of Y sampled journal(s) have a possible document match ...; Z remain pending vouching. A possible match is a lead, not audit evidence of occurrence.`；`/real` sampling 面板 `Possible matches / pending vouching`。
- Cash flow：`estimated: true`、`within_trivial_tolerance`、`presentation_note`；`balanced` 严格 `|diff| ≤ 0.01`。
- 测试 39/39：test_07 既有断言改新名与 engine 11（4 处）；新 Other Income & Cache Ltd 场景（Revenue 1,000,000 / Other income 50,000 / COGS 400,000 / Opex 200,000 / Finance charges 20,000(Expenses) / Tax 100,000；Cash 700,000 / AR 100,000 / PPE 300,000 / Borrowings 400,000 / Payables 100,000 / Share 270,000）→ revenue 1,000,000、other_income 50,000、gross 600,000、operating 450,000、finance 20,000、pbt 430,000、profit 330,000；materiality revenue 1,000,000 / overall 10,000 / PM 7,500 / trivial 500；ratios 60.0 / 45.0 / 33.0 / interest cover 22.5；notes 13 含 Other income；Financial Statements sheet `["Other income", 50000.0]`；XBRL 含 OtherIncome；memo 含 Other income / 50,000.00；commit 后 cached True；改 `entry_uploads.sha256` 后 GET 重算、指纹变；`invalidate_analytics` 删缓存行后 GET 重算。
- 文档：ADR 0035（§6 记录未做的 review backlog：PDF/扫描件 MA/财报数字解析、映射确认 UI、例外流程、凭单多要素核对、抽样评价与错报推断、更多实质性程序、持续经营/期后、完整附注、对外发函/请求、复杂合并、管理建议书/声明/KAM、法域本地化）；README §4.1.13 + 版本条目；AGENTS §22；architecture / product / coverage matrix / memory / tasks 同步。版本 0.25.0 / `AAF/0.25`；27 sheets；合成 #10 不变。

## v0.24.0 新机器引导命令 `local-ai setup`（ADR 0034，2026-12-30）

- 背景：用户问别人从 GitHub 下载后能否开（`runtime/`、Ollama 程序 / 模型、`data/local_ai.json` 不在仓库；核心可开，本地 OCR / LLM 需在对方机器重建）→ 同意加引导命令。
- `app/local_ai.py`：`_spawn_ollama(exe, wait_seconds)` 从 `ensure_llm_server()` 抽出；`setup_plan(model=None)` 只读 `{model, ocr{ready, enabled, bundled, path, system_available, system_path, needs_bundle}, llm{ready, enabled, ollama_installed, ollama_path, reachable, model, model_installed, models}, ready, actions[], guidance{ocr, llm}}`；`setup_local_ai(install=False, model=None)`：默认自动 bundle 系统 Tesseract、拉起 / 复用 Ollama、模型缺失只提示、最后 `save_config(ocr=ready, llm=ready, model=model)`；`install=True` 在 Windows 用 winget 装 Tesseract (`UB-Mannheim.TesseractOCR`) / Ollama (`Ollama.Ollama`)、自动 bundle、`ollama pull <model>`（≤1800s）；非 Windows / 无 winget 给手动指引；返回 steps + detail。
- `audit_platform.py`：`local-ai setup [--install] [--model <name>]` 输出每步 `[ok]/[--]` + JSON，全部就绪退出 0 否则 1；普通 `start` 不联网安装 / 不下载模型。
- 测试 39/39：test_07 增 `_la.setup_plan()` 字段断言（只读；测试 env 仍 OCR/LLM=0）。本机实跑 `python audit_platform.py local-ai setup` exit 0：`Local AI setup complete: OCR and local LLM are ready.`；steps：bundle_ocr already bundled / start_llm_service reused / pull_model installed / enable_adapters OCR enabled=True ready=True; LLM enabled=True ready=True。ADR 0034；README §4.1.12 增 GitHub 下载后新机器 3 步路径；AGENTS §21；docs / memory / tasks 同步。版本 0.24.0 / `AAF/0.24`；ENGINE_VERSION 仍 10；27 sheets；合成 #10 不变。
- 边界：`runtime/tesseract`、Ollama 程序 / 模型、`data/local_ai.json` 仍每台机器本机状态（gitignore，不在 GitHub）；`--install` 需要网络 / 权限与大下载；模型输出仅 assistive；法域本地化暂不做。

## v0.23.0 平台内置/自管理本地模型服务（ADR 0033，2026-12-30）

- 用户问："Ollama 运行是什么，不能让他内置进无人审计师事务所系统里面吗" → 把 loopback Ollama 生命周期并入平台：`start` 自动拉起 / 复用，`stop` 关闭平台自启服务，`status` 可见，`GET /api/local-ai/status` 带 `managed_by_platform` / pid / `service_management`。
- `app/local_ai.py`：`ollama_path`（env `AAF_OLLAMA_PATH` → PATH → `%LOCALAPPDATA%\Programs\Ollama\ollama.exe` / `C:\Program Files\Ollama\ollama.exe` / unix）；`_pid_alive`（Win OpenProcess / GetExitCodeProcess STILL_ACTIVE）；`managed_llm_pid`（`data/.ollama.pid`，gitignore）；`ensure_llm_server`（探测 `/api/tags` → 复用；仅 LLM 启用 + loopback 时 `Popen([ollama,"serve"], detached)` 轮询 ≤25s；未启用 / 非 loopback / 未安装不抛异常）；`stop_llm_server`（只杀平台自启 pid，外部 Ollama 不杀）；`llm_status` 增 `ollama_installed / ollama_path / managed_by_platform / pid`；`status` 增 `service_management`；`llm_generate` 不可达时先 ensure 再请求。
- `audit_platform.py`：`start` 健康后 `_ensure_local_llm()`；`stop` 后 `_stop_local_llm()`；`status` 打印 Local OCR / Local LLM 状态；`local-ai start-llm-service | stop-llm-service`。`.gitignore` 增 `data/.ollama.pid`。
- 测试 39/39（test_07 `/api/local-ai/status` 增 `managed_by_platform` / `service_management` / note 含 "auto-starts"；测试环境 OCR/LLM env=0 不触发服务管理）。手测 / live：杀光 Ollama → `start` 自动拉起（managed=True，pid 10988，model qwen2.5:1.5b）；`stop` 后 `/api/tags` 不可达；再次 `start` 冷启动 + 冒烟：OCR 121 字符 → facts 12,500 → JV-1003 匹配扫描发票；LLM summary "TAX INVOICE for USD 12,500.00 due 15 March 2025, 7.5% interest rate"、key_fields [INV-2041, 15 March 2025, USD 12,500.00, 7.5%]；XBRL 13/13；27 sheets；清理后 #10 43 WP / 135 evidence / demo 1 / real 0。
- **内置 OCR 运行时**：`BUNDLED_OCR_DIR = ROOT/runtime/tesseract`（`runtime/` 加入 `.gitignore`）；`bundle_ocr()` 复制 tesseract.exe + DLL + `tessdata/eng.traineddata` + `osd.traineddata` + configs/tessconfigs（本机 86 files / 173.7 MB）；`tesseract_path()` 优先级 env `AAF_TESSERACT_PATH` → 内置（需 tessdata/eng.traineddata）→ `shutil.which` → 系统候选；`status()["ocr"]` 增 `bundled / bundled_path / system_path`、`privacy` 更新；CLI `local-ai bundle-ocr`；`_system_tesseract_path()` 用于 bundle 源；内置 exe 实测 OCR 识别 INV-2041 / 12,500；OCR 无后台进程、无需手动开，平台不再依赖系统 Tesseract 安装。
- 边界：OCR 运行时已内置 `runtime/tesseract`（173.7 MB，gitignore，不提交；换机可重新 `bundle-ocr`）；Ollama 二进制（3.8 GB）/ 模型（1.3 GB）仍本机安装（不进 Git，体积原因），"内置"= 平台自动管理服务生命周期、用户无需手动开；无 Ollama 时关闭 LLM 适配器其余照常；模型输出仅 assistive；法域本地化暂不做；ENGINE_VERSION 仍 10；合成 #10 不变。

## v0.22.0 本机可选 AI 适配器（本地 OCR + 本地小模型建议）+ XBRL 本地结构校验（ADR 0032，2026-12-30）

- 用户授权：本机安装 OCR / 本地小模型适配器（"那么你就做啊"）；法域本地化暂不需要；继续边际项。
- 本机安装（可选，不加入 requirements，核心运行时依赖仍仅 `python-docx`）：Tesseract 5.4.0.20240606（`C:\Program Files\Tesseract-OCR\tesseract.exe`，eng/osd）；Ollama 0.40.26（`%LOCALAPPDATA%\Programs\Ollama\ollama.exe`，loopback `http://127.0.0.1:11434`）+ `qwen2.5:1.5b`（约 1 GB，本机配置）与 `qwen2.5:0.5b`（397 MB，备用）；PyMuPDF 已有。
- `app/local_ai.py`：opt-in（`data/local_ai.json` 已加入 `.gitignore`，本机 `{"ocr": true, "llm": true, "model": "qwen2.5:1.5b"}` 已启用；env 覆盖 `AAF_LOCAL_AI_OCR` / `AAF_LOCAL_AI_LLM` / `AAF_LOCAL_AI_MODEL` / `AAF_OLLAMA_URL` / `AAF_TESSERACT_PATH`；无配置即关闭）；`extract_pdf`（PyMuPDF 文本层；扫描页 ≤8 页 150 dpi → tesseract `stdout -l eng --psm 6`）、`ocr_image`、`llm_generate`（Ollama `/api/generate`，stream false / temp 0 / seed 42 / JSON）、`llm_suggest`（`{document_type, summary, key_fields≤5, engine, model, assisted, note}`）、`status`。CLI `python audit_platform.py local-ai status|enable|disable|enable-ocr|disable-ocr|enable-llm [model]|disable-llm|model <name>`；`GET /api/local-ai/status`。
- `entry.py`：`EVIDENCE_EXTS` 加 `.png/.jpg/.jpeg/.tif/.tiff/.bmp`；PDF / 图片 OCR 成功 → `Text extracted` + `local OCR (tesseract <v>, N page(s))`，禁用 / 无 Tesseract → `Evidence only` + opt-in 提示；meta `ocr / ocr_engine / ocr_version / ocr_pages / text_source`；validate warning OCR 文档 + LLM 建议（"Local LLM suggested a document type / summary for N evidence file(s)..."）。`documents` 增 `ocr / ocr_engine / llm_suggestion`；`/real` Files tab 增 `Local AI (assistive)` 列。
- XBRL 本地结构校验 `_xbrl_validation`（13 项）：well-formed；root；context id 唯一；instant + duration；units ISO 4217；fact contextRef；fact unitRef；数值 + decimals；无重复 fact；核心概念 5 个；Assets = Liabilities + Equity ±0.01；schemaRef；比较期 c-pri-* contexts → `xbrl.validation{performed, ok, passed, failed, total, checks, standard, note}`；summary `xbrl_validation_ok / xbrl_checks_passed / xbrl_checks_failed / xbrl_checks_total`；Summary sheet 行；memo `local structural checks P/T passed`；Overview `Draft XBRL` chip。ENGINE_VERSION = 10；仍 27 sheets。
- 测试 39/39（测试顶部强制 env 0 保持确定性；test_07 v0.22 段：XBRL 13/13；`/api/local-ai/status`；禁用路径扫描 PDF → Evidence only + meta ocr False + warning；启用路径（OCR 真 Tesseract + LLM 桩）扫描 PDF / PNG → Text extracted + OCR meta + excerpt 含 INV-2041 / 12,500；validate 2 个 warning；两 evidence llm_suggestion 精确断言；commit → documents ocr / llm 字段；OCR 文本 → document_facts 12500.0 → JV-1003 匹配 `Scanned_Invoice_INV-2041.pdf` vouched 1 / gap 2；engine_version 10；memo `local structural checks 13/13 passed`；缺 PyMuPDF / Tesseract 条件跳过）。手测：OCR 154 字符（INV-9001 / USD 12,500.00 / 7.5%）；改进 prompt 后 0.5b 约 4.5s（summary 完整句）、1.5b 热约 7.6s / 冷约 25s（key_fields 含 INV-2041 / 日期 / 金额 / 供应商 / 7.5% / 30 days）；本机配置 qwen2.5:1.5b；live 冒烟 OCR + 1.5b 成功（OCR 121 字符 → facts 12,500 → JV-1003 匹配扫描发票）。
- 边界：不是审计意见 / 不是法定审计档案 / 不签字；OCR / LLM 默认关闭、仅本机、无云端；输出仅机器识别文本 / 草稿建议，不是审计证据；LLM 不进入 facts / 候选 / 结论；XBRL 校验仅本地结构、不是 taxonomy / 监管报送验证；法域本地化暂不做；仍无完整附注 / 合并现金流量表 / 多行合并表头 / 语义级凭证理解；合成 #10 口径与产物不变。

## v0.21.0 真实数据自动化第七批 + ISA 阶段顺序（ADR 0031，2026-12-30）

- 用户请求：ISA Methodology 阶段卡中 **Completion 应在 Reporting 与 QC review（Quality Review & Sign-off）下面**；同时继续自动化。
- 阶段顺序：`app/isa.py` `PHASES` → acceptance → planning → risk → fieldwork → **reporting → quality → completion**（key / label / objective / 底稿（Completion = WP-18 / WP-25 / WP-19；Reporting = WP-09 / WP-22；Quality = WP-10 / WP-14 / WP-20）/ `phase_stage`（completion↔review）不变）；`app/programme.py` `phase_order` 同步；`web/app.js` 三处文案与 README 两处同步；历史 ADR 0004 / 0008 不改。测试：methodology `[p["key"] for p in m["phases"]] == [acceptance, planning, risk, fieldwork, reporting, quality, completion]`，末三 label Reporting / Quality Review & Sign-off / Completion；programme `summary.phases` 末三同名。
- `real_analytics.py`（**ENGINE_VERSION = 9**）：`_analytical_review(statements, mat)`（比较期可用：P&L 10 行 + SFP 各 caption + totals，示例 22 行；`change_pct = change / |prior| × 100`；flagged = `|change| ≥ PM`（无 materiality 用 0.01）且（prior 0 或 `|pct| ≥ 15%`）；rows `{section, caption, current, prior, change, change_pct, flagged, comment}`；`exceptions / flagged_captions / threshold{absolute,pct} / note`；不进 candidates、不改 review 总数；result `analytical_review`；summary `analytical_review_available / analytical_review_exceptions`）；`_match_sample_support(sampling, document_facts)`（selected 每项 amount 匹配 |fact.value − amount| ≤ 0.01 或 identifier 出现在 id+description → `support_matches[{file,label,value,excerpt,basis}]`、`supported`；`sampling.vouched / vouch_gap / vouching_note`；summary `sampling_vouched / sampling_vouch_gap`）；`_build_notes` payroll 数据集 → N-16 `Employee benefits (payroll register)`（比较期场景 notes 16 条；`Payroll register gross pay (information only)`，detail "not agreed to a single trial balance caption"）；`_sheets` **27 sheets**（+ Analytical Review 在 Ratio Analysis 之后、Boundary 之前；Summary 增 analytical review exceptions / sample vouched-gap 行；Sampling sheet 增 Vouched 行 + Support matched 列）；memo §5 增 Analytical review 与 Sample vouching 段；`web/real.js` Statements Analytical review 面板、sampling Support matched 列 / Vouched-gap 行、Overview Analytical review chip。
- 版本 0.21.0 / `AAF/0.21`；tests 39/39（test_07：Vouch & Fluctuation Ltd（TB + prior TB + GL + Invoice_2041.txt 12,500 + Payroll_register 150,000）→ analytical 22 rows / 8 flagged = [Depreciation and amortisation, Inventories, Trade and other receivables, Cash and cash equivalents, Total assets, Accruals, Retained earnings, Total equity]、threshold {1500.0, 15.0}、Revenue 11.11% 不 flag、Finance −16.67% / −1,000 不 flag、Receivables 20% flagged、RE prior −42,000 / change 62,000 / 147.62 flagged；sampling selected 3（JV-1001/2/3）、JV-1003 匹配 Invoice_2041.txt / Total amount due / 12500.0 / "amount equal to journal total"，vouched 1 / gap 2；payroll dataset、supporting 150,000 Information only、notes 16 条 N-16、Operating expenses detail 含 Payroll register total 150,000.00；27 sheets（Analytical Review 单元格断言、Sampling sheet Vouched 行 / Support matched 列 / JV-1003 行 / JV-1001 "No supporting document matched"）；memo Analytical review（22 / 8 + 括号列表）、Sample vouching（1 of 3 / 2）、N-16；旧场景 sheet 数 27；methodology / programme 断言）；ADR 0031。
- 边界不变：不是审计意见 / 不是法定审计档案 / 不签字；波动分析是确定性筛选（flagged 是问题不是错报，不建模预期 / 趋势 / 行业）；凭证匹配只对已抽取文档事实做金额 / 引用号匹配（lead 不是 occurrence 证据）；工资附注 information only；阶段顺序只改合成演示展示；合成 #10 口径与产物不变。

## v0.55.0 可选本地 LLM 发票结构化字段抽取（ADR 0066，GOAL M7.1，2026-12-31）

- `DEFAULT_SETTINGS["llm_field_extraction"] = False`（bool 严格校验，非 bool → 400）；机器层仍需 `local_ai` LLM opt-in（`data/local_ai.json` / `AAF_LOCAL_AI_LLM`）。`local_ai.llm_extract_fields` 强制 `_is_loopback`（非 127.0.0.1/localhost 硬拒绝），不在分析路径自动拉起服务，`_ollama_reachable(1.0)` 不可达即返回 `ok=False`。
- `_regex_invoice_fields` 抽 5 字段 `invoice_number / invoice_date(ISO) / amount / currency / customer`（排除 supplier 与 N/A 空词）；`_normalise_llm_fields` 严格清洗类型/日期/正数金额/CJK；`_build_llm_field_extraction` 输出 `method` ∈ `regex_only / local_llm / local_llm_partial / regex_fallback`，`field_sources` ∈ `local_llm / regex / none`，`assistive=true`，`used_in_numeric_procedures=false`。
- 数值隔离：LLM 开关与输出不改变 `statements / materiality / sampling / candidates / tie_out / tax_reconciliation / sufficiency`（测试 JSON 相等断言）；30 sheets 不变（开启时 Summary / Document Facts / memo 条件追加 assistive 段落）；`documents[].llm_fields` 同步挂载；summary 4 键 `llm_fields_*`。
- `.gitignore` 新增 `data/uploads/`（真实客户文件绝不入库 Git）；测试用 `EXPECTED_APP_VERSION` / `EXPECTED_ENGINE_VERSION` 常量做严格版本断言；版本 0.55.0 / `AAF/0.55`；`ENGINE_VERSION = 39`；tests 39/39。

## v0.56.0 扫描 PDF OCR 版面恢复（ADR 0067，GOAL M7.2，2026-12-31）

- `local_ai.parse_tesseract_tsv`（level 5、conf ≥ 0、包围盒）与 `recover_layout`（sweep-line 公共空白走廊；多栏文字判定：≥4 行、中位词数 ≥4、中位字符 ≥25、垂直重叠 ≥35%，栏外页眉/页脚按序拼接；表格：词间距 ≤ `max(8, 1.05*med_h)` 合单元格，列走廊宽 ≥ `max(12, 1.0*med_h)` 且覆盖行 <34%，填充率 ≥0.55、多数行 ≥2 非空、单元格中位词数 ≤10）。扫描页用 `--psm 6` TSV（`psm 3` 实测漏右对齐孤立数字 `4`/`2`）。
- `extract_pdf` `meta` 存 `ocr_tables`（≤10 表 × ≤300 行 × ≤20 列）等版面元数据；`real_analytics._load_uploads` 直接读 `meta.ocr_tables`（不在 analytics 重跑 OCR），带 ` (OCR layout)` sheet 标签、`origin="ocr_layout"`、`ocr_derived=True` 并去重；evidence PDF 非 `other` 表入分析（MA / supporting 对比带 OCR 来源标记与 assistive note）；`documents` 增 OCR 版面字段与预览；summary 3 键 `ocr_layout_*` / `ocr_recovered_tables_total` / `ocr_tables_used`；30 sheets 不变。
- 版本 0.56.0 / `AAF/0.56`；`ENGINE_VERSION = 40`；tests 39/39（真实内置 Tesseract 扫描 MA 4/4 Agrees、4 列库存 3622 Agrees、双栏文字左栏先于右栏）。

## v0.57.0 更多真实格式（ADR 0068，GOAL M7.3，2026-12-31）

- `entry._csv_rows(text, delimiter="\t")`：`.tsv` 上传/分析强制制表符（引号字段内逗号保留）；自动嗅探仅 `.csv`。
- `entry._parse_ofx`：`<STMTTRN>` → 日期 ISO / 描述 / 类型 / 金额 / 余额；`LEDGERBAL BALAMT` 期末余额倒推 `Balance` 列与 `opening_balance_derived`；meta `ofx_table`（≤5000 行）、`ofx_closing_balance` 等；`real_analytics._load_uploads` 生成 `OFX transactions` 银行流水表（role 仍 evidence）。
- `entry._fixed_width_rows`：2+ 空格列间距表头 + 连续数据块（2–30 列、≥2 行、≥70% 列数一致、≥半行含数值、跳过重复表头/分隔线、散文拒绝）；`.txt` 识别 → role structured / format FIXED_WIDTH / `_analyze_table` 分类 / `fixed_width_table`（≤5000 行）；`_load_uploads` 生成 `Fixed-width text` 表。
- ZIP：成功解包子文件独立处理（CSV structured / TXT evidence）；嵌套 ZIP 整包 Rejected（`rejected/unsafe file`）。
- `fx_rates` 关键词去除过宽 `fx_`（`OFX` 文件名不再误判）；bank_statement 词加 `money in / money out`。
- 版本 0.57.0 / `AAF/0.57`；`ENGINE_VERSION = 41`；tests 39/39（Formats Pack Ltd：OFX + 固定宽度银行流水均 100000.0 Agrees；TSV GL 描述 `Manual accrual, December`；ZIP AR ageing 5000.0 Difference SUP 候选；nested ZIP Rejected）。

## v0.58.0 数据充分性动态更新与缺口排序（ADR 0069，GOAL M8.1，2026-12-31）

- `_build_sufficiency`：每次 analytics 重算；数据集到达且检查通过 → limitation 移入 `resolved`（含 `detail / datasets / importance`）；每个 Received data request 生成 `Data request PBC-Rxx` resolved 条目。
- `_SUFF_SEVERITY_WEIGHT = {Significant: 300, Moderate: 200, Minor: 100}`；`_SUFF_AREA_WEIGHT`：Trial balance 20 / GL 18 / FS 16 / Materiality 14 / Required data 12 / Supporting evidence 11 / Supporting datasets 10 / Confirmations 9 / Group consolidation & Adjusting journals 8 / FX 7 / Management accounts 6 / Comparative period 5 / Data request 4 / 其他 3；`limitations` 按 importance 降序带 `importance`、`rank`（1..n）；输出 `top_gap`、`open_count`、`resolved_count`、`ranking_basis`、`dynamics_note`。
- summary 3 键 `sufficiency_open / sufficiency_resolved / sufficiency_top_gap`；Summary sheet 2 行（resolved/open 与 Top remaining data gap）；30 sheets 不变；engine 42；版本 0.58.0 / `AAF/0.58`；tests 39/39。

## v0.59.0 全流程幂等与缓存一致性（ADR 0070，GOAL M8.2，2026-12-31）

- 新表 `entry_analytics_settings(engagement_id PK, settings_json, updated_at)`；POST settings 写表；GET / 重算读取已保存设置（缺省回退默认）；`invalidate_analytics` 不删设置。
- 缓存键 `cache_key = sha256(engine|uploads_fp|settings_hash|workflow_fp)`；`_result_fingerprint` 排除 generated_at/cached/cache_status/base_computed_at/cache/result_fingerprint/cache_key；结果字段 `cache_key / cache_status / cache / settings_hash / workflow_fingerprint / result_fingerprint / base_computed_at`。
- 失效状态：`hit / base_hit_workflow_refreshed / miss_no_cache / miss_settings_changed / miss_uploads_changed / miss_engine_changed / miss_forced_refresh`；disposition/finding 变化只在缓存基础上刷新 overlay（base_computed_at 不变）；相同 settings POST → cached True；相同 disposition/finding POST → `idempotent_noop: true` 且不改 updated_at；清空 finding 后指纹可逆回到之前值。
- Boundary sheet 加 `Result fingerprint (deterministic)` 与 `Cache status / base computed at`；30 sheets 不变；engine 43；版本 0.59.0 / `AAF/0.59`；tests 39/39。

## v0.60.0 `/real` 面板补齐（ADR 0071，GOAL M9.1，2026-12-31）

- `web/real.js`：Overview cache provenance 面板 + assistive LLM 摘要 + `#set-llm`；Journals sampling evaluation 增 basic precision / upper limit / upper_limit_level / confidence，新增 proposed journals（PA 行）与 pro forma posting 面板；Requests sufficiency 增 top_gap / open-resolved / rank+importance / ranking_basis / dynamics_note / resolved 折叠表；Statements 增 going_concern_forecast / delivery_cutoff / inventory_nrv_evidence / rou_split 面板；Files 增 OCR layout 面板与 Assistive invoice fields 面板；chips 增 OCR layout / LLM fields；footer 显示 cache 状态与 result fingerprint；暴露 `window.RealApp`。
- 测试：`tools/test_real_ui.js`（Node mock DOM 敌意字符串 `<img src=x onerror=...>` / `<script>` 全 tab + shell 无未转义、无异常）；`test_08_real_ui_panels_cover_new_capabilities`（能力 token、8 个下载链接 HTTP 200、零 CJK、运行 Node、无内联 onerror/eval）。版本 0.60.0 / `AAF/0.60`；engine 43；tests 40/40。

## v0.60.1 空状态与错误状态（ADR 0072，GOAL M9.2，2026-12-31）

- `/real.js` 入口错误面板：No engagement selected / Analytics could not be computed（含 Retry + 返回链接 + 排查提示）/ Engagement not found，均 `role="alert"`；错误处理用 `textContent`。
- 测试 `test_09_empty_and_error_states_readable` 已加入（含 400 文案与失败不改设置）。版本 0.60.1 / `AAF/0.60`；tests 41/41。

## v0.60.2 侧栏/顶部克制回归（ADR 0073，GOAL M9.3，2026-12-31）

- 测试 `test_10_workspace_chrome_stays_restrained` 锁定：侧栏边界声明恰好一次、side-* 4 元素、无指标卡 token；Workspace 顶栏 1 env-badge + 2 button + 1 select；`/app.js` 侧栏模板仅 Current engagement / name / FY end / status；`/real` 顶栏 1 local-badge + 2 links；首页顶栏 3 buttons + 1 link；全部零 CJK。版本 0.60.2 / `AAF/0.60`；tests 42/42。

## v0.60.3 发布同步审计（ADR 0074，GOAL M10.1，2026-12-31）

- `tools/check_release.py` 只读检查：版本四处（`__init__ / server / mcp_server / service`）+ `AAF/<major.minor>` + health 字面版本 + AGENTS 快照 + README 版本条目 + GOAL 47 项 + memory/decisions ADR 链接存在 + app/web 零 CJK + 文本 UTF-8 无 BOM + live health（若运行）。
- 陈旧测试计数 39 → 42（README / AGENTS / docs/architecture / memory/facts）。版本 0.60.3 / `AAF/0.60`；tests 42/42。

## v1.0.0 最终验收（ADR 0075，GOAL M10.2，2026-12-31）

- 版本 1.0.0 / `AAF/1.0`；engine 43；`tools/final_acceptance.py`（只读，`--allow-dirty` 可预检）：live health/info 版本、仅 #10、43 WP / 48 documents / 26 artifacts / 135 evidence、aggregate 306,600 / 101,600 / 205,000 / identity_holds、179 procedures、26 artifact 文件、无残留 real/drafts、DB 计数、工作区干净。全量 unittest 42/42；check_release 全绿。

## v1.0.1 最终证据清单（ADR 0076，GOAL M10.3，2026-12-31）

- 证据清单已写入 `tasks/GOAL.md` 底部；GOAL 47/47 全部打勾；版本 1.0.1 / `AAF/1.0`（docs-only，engine 43）；tests 42/42；check_release / final_acceptance / `node tools/test_real_ui.js` 全绿。

## v1.0.2 自我复核修正（ADR 0077，2026-12-31）

- `entry._process_bytes` `.txt` 固定宽度：仅 `_analyze_table` 分类 dataset != `supporting` 时提升 role structured + `fixed_width_table`；未识别保持 evidence 文本（test_07 `Meeting_notes_2025.txt` 断言）。
- 文档同步：AGENTS 42/42；README engine 43 / v1.0.1 快照、42 项测试；docs/architecture 42/42；tasks 记录去误写模型并标注历史时点。版本 1.0.2 / `AAF/1.0`；tests 42/42。

## v1.0.3 收入类型分类修复（ADR 0078，DeepSeek review 反例，2026-12-31）

- 类型为 `Income` / `Operating income` 等泛类收入时先按名称细分：Other/Dividend/Rental/Interest income、Gain on disposal、Share of profit → `other_income`（type+name High）；其余 → `income`；`Operating income` 不再误判 expense（`_EXPENSE_WORDS` 移除 `operating`）；空类型 `Dividend income` 不再误判 equity；`Deferred income` → liability。
- `test_11_income_type_classification_variants`：端到端 TB revenue 104,000 / other_income 10,000 / opex 30,000 / finance 3,000 / PBT & profit 81,000 / benchmark revenue overall 1,040 / assets=equity=121,000。版本 1.0.3 / `AAF/1.0`；engine 43；tests 43/43。

## v1.1.0 自动推导 settings 输入 + 就绪报告（ADR 0079，2026-12-31）

- `_auto_derive_inputs(cfg, documents)`：显式 settings 优先；正则从 evidence `text_excerpt` 推导 tax rate（≤60%）、ecl_model（PD/LGD 同现 + 可选 FL，默认 stage2_pd_multiplier 2.0、stage3_lgd_pct=LGD）、going_concern_inputs（cash_forecast_next_12m 必需，可选 monthly_burn_forecast 与成对 covenant）、eps_inputs（opening_shares 必需，issued N shares on date / options / avg price）、share_based_payments（expense 文本，默认 equity，最多 5 条）；`derived_inputs` 状态 explicit/auto_derived/partial/missing/by_design + source（文件+摘录）+ needed/impact。
- `judgements_estimates`、`policy_overrides` 不做不可靠自动抽取（missing/partial/explicit + 指引）；`post_accepted_adjustments` 与人工判断步骤 by_design。
- `input_requirements` 块 + summary 5 键 `inputs_auto_derived / inputs_explicit / inputs_partial / inputs_missing / inputs_missing_keys`；Summary sheet 3 行；`/real` Inputs & automation readiness 面板 + Auto inputs chip；engine 44；版本 1.1.0 / `AAF/1.1`；tests 44/44。

## v1.2.0 自动抽取政策与判断附注（ADR 0080，2026-12-31）

- `_extract_policy_texts`：7 个标准政策标题（basis_of_preparation / revenue / leases / ppe / inventories / financial_instruments / income_tax）→ 段落（≥30 字符）→ `policy_overrides`；显式逐 key 优先；状态 explicit 7/7、auto_derived 7/7、partial 1-6、missing 0。D-02 `7 of 7 policy text(s) provided`、missing_detail available。
- `_extract_judgements_text`：`Critical/Significant judgements and estimates` 章节内“短标题+段落”→ `judgements_estimates` items（area/description/basis，amount None，≤20）；显式优先整体不合并。
- `test_13`（45/45）：7/7 政策 + 2 条判断（Impairment of trade receivables / Warranty provision）；explicit revenue 覆盖后 1 explicit + 6 auto；发票文本不误抽；版本 1.2.0 / `AAF/1.2`；engine 45。

## v1.3.0 税率守卫 + 预计算验收基准（ADR 0081，2026-12-31）

- `_find_tax_rate_doc`：跳过 effective/VAT/GST/sales/withholding/deferred/reduced/penalty 前缀；只取 0<rate≤60；`_extract_judgements_text` 空行后遇其他附注标题即停。
- `tools/acceptance_benchmark.py`：场景 A（Atlas Manufacturing：收入 120k / 毛利 70k / PBT 35k / 利润 30k / 资产 170k=负债 60k+权益 110k / materiality 1,200-900-60 / tax expected 8,750 diff −3,750 / ECL 1,100 / flags 0 / EPS 0.60 / SBP 3,000 / policies 7 / judgements 1 / inputs auto 7 missing 0）；场景 B（Format Pack：cash 100k、2 家银行流水 Agrees、TSV 逗号描述、ZIP 子文件、AR 5,000 SUP）；live 两场景全部 ok=true、清理计数归零；`test_14` 守卫；版本 1.3.0 / `AAF/1.3`；engine 47；tests 46/46。

## v1.4.0 抽取器写法变体加固（ADR 0082，2026-12-31）

- 政策：去尾句点/`&`/`Taxes on income`；判断章节 `_is_judgement_section` 支持 estimates/judgements 任意顺序、sources of estimation uncertainty；税率新增 `| 25%` 表格；持续经营新增 `forecast cash balance is USD N`；EPS 期权支持 `N share options with an exercise price of USD X`、可转债 `convertible ... into N ordinary shares`、优先股股利；`test_15`（47/47）；版本 1.4.0 / `AAF/1.4`；engine 48。

## v1.5.0 外部验收数据包运行器（ADR 0083，2026-12-31）

- `tools/acceptance_benchmark.py --pack <dir>`：读取 pack.json（name/client/acceptance/files/checks），公共 API 全流程，evaluate_pack_checks（equals/approx(tol)/contains/truthy/exists/gte/lte，支持 items[0].area），输出 JSON 并清理；示例包 `tools/benchmark_packs/sample_services`（TB + tax note，14 checks；revenue 50k / profit 30k / assets=equity 90k / materiality 500 / tax expected 6,000 diff −6,000 / auto 1 missing 6）；`tools/benchmark_packs/README.md`；`test_16`；版本 1.5.0 / `AAF/1.5`；engine 48；tests 48/48。

## v1.6.0 常见 TB 科目分类边界（ADR 0084，2026-12-31）

- Deferred tax asset（含 type=Deferred tax）→ asset；减值/核销/坏账（非 accumulated）→ expense；Allowance for expected credit losses / doubtful debts / loss allowance / accumulated impairment → asset；Finance income / interest revenue / share of loss(es) → other_income；`test_17` 48 组科目×类型回归；版本 1.6.0 / `AAF/1.6`；engine 49；tests 49/49。

## v1.7.0 随机不变量 + 冲突处理（ADR 0085，2026-12-31）

- `tools/invariant_fuzz.py --cases 400`：随机平衡 TB → SFP 平衡、勾稽 checks 全过、PBT/利润/权益精确一致，0 失败；`run_fuzz` 供 `test_18`（seed 424242, 120 例）。
- 类型-名称矛盾：泛类收入类型 + 费用名称 → expense/cogs/depreciation/finance（type+name, Medium）；费用类型 + other income 名称 → other_income Medium。
- 税率冲突：`_find_tax_rate_candidates` 收集多个不同税率 → `partial`、value None、detail 列出值+来源，不自动应用；同值多文档不算冲突。
- 版本 1.7.0 / `AAF/1.7`；engine 50；tests 50/50。

## v1.8.0 ROU 首年折旧（ADR 0086，2026-12-31）

- `_rou_split` 新增 rows `term_years / year1_depreciation = PV / term_years`；输出 `rou_depreciation_year1 / rou_nbv_end_year1 / year1_total_lease_charge`；summary `rou_depreciation_year1`；Summary sheet 1 行；`/real` ROU 面板 Term / Year-1 depreciation / 折旧·NBV·总费用；`test_19`（L1 24,000/4y + L2 10,000/2y → ROU 34,000、利息 1,700、本金 13,300、折旧 11,000、NBV 23,000、总费用 12,700）；版本 1.8.0 / `AAF/1.8`；engine 51；tests 51/51。

## v1.9.0 合同资产/负债分类（ADR 0087，2026-12-31）

- 空类型 `Contract liabilities / Deferred revenue / Unearned revenue` → liability；`Contract assets` → asset；`test_20`；版本 1.9.0 / `AAF/1.9`；engine 52；tests 52/52。

## v2.0.0 模型深度包（ADR 0088，2026-12-31）

- 合同负债：caption `Contract liabilities`（流动负债）；cash flow `d_cl` + 经营行；Note Contract liabilities（IFRS 15.120 说明）；test_21：15,000 vs 5,000 → 现金流行 10,000。
- 递延税：type/描述含 tax loss / loss carry → `loss_carryforward`，DTA = |carrying| × rate；`loss_carryforward_total` / `has_loss_carryforward`；summary/sheet。
- ECL：`ecl_model.discount_rate_pct` 0–100；因子 1/(1+r)；200 → 181.82 @10%；output `discount_rate_pct / discount_factor`；非法 400/ValueError。
- 版本 2.0.0 / `AAF/2.0`；engine 53；tests 53/53。

## v2.1.0 ECL 概率加权情景（ADR 0089，2026-12-31）

- `ecl_model.scenarios`：1–20 个 {name, weight_pct, pd_pct, lgd_pct}；权重归一 100%，加权 PD/LGD 写回 `pd_pct/lgd_pct`；Base 60% 2%/40% + Downside 40% 8%/60% → PD 4.4 / LGD 48；AR 10,000 stage1 ECL 211.2；非法（非列表、空、权重≤0、pd>100、缺 lgd）ValueError/400；输出 `scenarios_applied / weighted_pd_pct / weighted_lgd_pct`；版本 2.1.0 / `AAF/2.1`；engine 54；tests 54/54。

## v2.2.0 自动推导候选守卫（ADR 0090，2026-12-31）

- `_auto_derive_inputs(cfg, documents, year_end="")`：仅完整无歧义才 `auto_derived`；否则 `partial`、`value=None`、不写有效 settings；`compute_analytics` 传 engagement `year_end`。
- 持续经营：`closing cash forecast is USD 250,000 at 31 Dec 2024 and USD 90,000 at 31 Dec 2025` + burn 20,000 → 取 90,000/burn 20,000，flag 1（240,000 > 90,000）；仅上年比较数 → partial。
- ECL：PD 4% / LGD 50% + stage 2 PD 12% + stage 3 LGD 45% → `{pd_pct:4, lgd_pct:50, stage2_pd_pct:12, stage3_lgd_pct:45}`；100k S2 + 100k S3 → 6,000 + 45,000 = 51,000；normalise 不再注入 multiplier 2.0 / stage3 LGD / FL 0；`assumptions` 列系统回退。
- SBP：cash-settled 7,000 + 3,000 remains unrecognised → `{settlement:"cash", remaining_unrecognised:3000}`；缺任一 → partial，不应用。
- EPS：100k 期初 + 20k 红股 2025-07-01 → 加权 120,000、基本 2.5000；可转债本金 500,000 × 6% → profit_adjustment 30,000、稀释 330,000/145,000 = 2.2759；rights / 拆股 / 无利率可转债 / 未解析 bonus → partial、EPS 不可用。
- 版本 2.2.0 / `AAF/2.2`；engine 55；tests 55/55。

## v2.3.0 负向预测符号 + IAS 33 逐工具反稀释（ADR 0091，2026-12-31）

- 负向预测：`negative USD 90,000` / `a deficit of USD 90,000` / `a net cash shortfall of USD 90,000` / `USD (90,000)` → 全部 -90,000，flag `Forecast cash position turns negative within 12 months (-90,000.00).`，flag_count 1；`no shortfall` / `not negative` / `not a deficit` / `not short of` → +90,000；正负混杂 → partial 不应用。
- 逐工具反稀释：利润 300,000、期初 100,000 股（基本 3.00）；期权 10,000@1.00、市价 2.00 → 增量 5,000 纳；可转债 10,000 股/调整 100,000 → 增量 EPS 10.00 排除；稀释 300,000/105,000 = 2.8571；`convertible_shares=0`、`convertible_tests[0].dilutive=false`；仅反稀释工具时 diluted=basic、`antidilutive=true`。
- SBP 两句同段：`Share-based payment expense ... cash-settled awards. At year end, USD 3,000 ... remains unrecognised.` → `cash / 7,000 / remaining 3,000` auto_derived；空行分段 → partial。
- 可转债税后调整：加 20% 法定税率 → 500,000×6%×(1−20%) = 24,000；基本 2.5000；稀释 324,000/145,000 = 2.2345；无税率 → 30,000 税前并披露，稀释 2.2759。
- 版本 2.3.0 / `AAF/2.3`；engine 56；tests 56/56。

## v2.3.1 否定作用域 + 期权缺平均市价（ADR 0092，2026-12-31）

- 四句复核：`not expected to show a deficit` / `not expected to result in a deficit` / `expected to avoid a deficit` / `shows no expectation of a deficit` of USD 90,000 → `going_concern_inputs.status = partial`、value None、effective {}、forecast 不可用、不触发 flag（不再 -90,000）。
- 简单直接否定保持 +90,000：`not negative` / `not a deficit` / `no shortfall` / `not short of`。混合句 `negative and not positive, USD 90,000` → -90,000、flag 1；`negative but no shortfall of USD 90,000` → partial。
- 期权缺市价：自动推导 `eps_inputs` partial、value None、effective {}；显式 settings → ValueError/400 `eps_inputs.average_market_price is required when options are provided`；原始调用 `_eps_and_share_based` → available False。有市价 4.00、期权 10,000@2.00 → 增量 5,000、稀释 300,000/105,000 = 2.8571。
- 版本 2.3.1 / `AAF/2.3`；engine 57；tests 57/57。

## v2.3.2 否定结构判定 + avoid 全句 + 并列作用域（ADR 0093，2026-12-31）

- P0：`no doubt a deficit` / `without doubt a deficit` / `not merely a deficit` / `not negative, a deficit` → `going_concern_inputs.status = partial`、value None、effective settings {}、forecast 不可用、无持续经营 flag；detail 含 candidate amount。
- P1：`expected to avoid under the current trading conditions and before any new financing a deficit` → partial（avoid 全前缀搜索）。
- P2：`not expected to show a deficit of USD 90,000 at 31 December 2024 and USD 90,000 at 31 December 2025` → partial（并列金额继承 sign_ambiguous）。
- 回归：`a deficit of USD 90,000` → auto -90,000 / flag 1；`not negative USD 90,000` → auto +90,000；四种直接否定 + 四种负面写法 + `negative and not positive` 保持通过。
- 版本 2.3.2 / `AAF/2.3`；engine 58；tests 58/58。

## v2.3.3 缩写否定归一化（ADR 0094，2026-12-31）

- `_CONTRACTION_MAP` + `_CONTRACTION_RE`：isn't/aren't/wasn't/weren't/won't/wouldn't/can't/cannot/doesn't/didn't/shouldn't 等 → is not / will not / can not / ...；弯引号 `’` 统一为 `'`。
- 触发词可选动词加 `\b` 边界，`isn't` 不再被吃成 `is` + `n't`。
- `The closing cash forecast isn't negative, USD 90,000 ...` → auto +90,000，flag 0；`isn’t` / `wasn't` 同；`cannot be negative` / `won't be negative` / `wouldn't` / `shouldn't` / `doesn't show a deficit` → partial None、effective {}；`never negative` partial；simple negative 仍 -90,000 flag 1。
- 版本 2.3.3 / `AAF/2.3`；engine 59；tests 59/59。

## v2.3.4 条件/假设/情态/疑问句闸门 + 自动符号推导冻结（ADR 0095，2026-12-31）

- `_MODALITY_GATE_RE` 句级 gate（`if/unless/whether/would/could/might/should/assume/scenario/downside/sensitivity/pro forma/?/反意疑问` 等）；`_sentence_around` 包含结束标点；触发词所在句命中即整句候选 `modality_gated` → partial None、effective {}、无 flag、detail 含 "conditional, hypothetical, modal or question"。
- 四句复核原文全部 partial：`If ... deficit`、`Unless ... deficit`、`... deficit ... if the lender does not renew.`、`not negative, is it, USD 90,000`；额外 `Should the / Were the / downside scenario / Assuming / Is ...? / would be a deficit / If ... not negative` 全部 partial。
- 基准句 `The closing cash forecast is a deficit of USD 90,000 at 31 December 2025.` → auto -90,000、flag 1；既往回归保持。
- 冻结声明：自 v2.3.4 起不再追加自由文本符号/语气词表；未覆盖落 partial；后续转真实文档抽检/外部 pack。
- 版本 2.3.4 / `AAF/2.3`；engine 60；tests 60/60；web 零改动。

## v2.3.5 modality gate 上下文扩至整段 + 前文（ADR 0096，2026-12-31）

- `_modality_context(text, pos)`：触发句所在整段（空行分隔）+ 上一段末尾最多两句；`_has_modality_gate` 命中即触发句候选 `modality_gated` → partial None、effective {}、无 flag。
- 三项复核原文（assumption that no new financing / downside scenario assumes / If ... would need alternative financing 写在上一句）→ 下一句 forecast 全部 partial；前提与 forecast 隔空行同样 partial；`though the lender should renew` → partial（保守）。
- 干净前置句 `Revenue was USD 500,000 for the year.` 后 forecast 仍 auto -90,000、flag 1；既往回归保持。
- 冻结：不再加词表/规则；后续转 5–10 份真实持续经营评估段落抽检与外部 pack。
- 版本 2.3.5 / `AAF/2.3`；engine 61；tests 61/61；web 零改动。

## v2.4.0 双许可 AGPL-3.0-or-later + 商业授权（ADR 0097，2026-12-31）

- `LICENSE` = GNU AGPL-3.0 全文（约 34.5 KB）；`LICENSE-COMMERCIAL.md` 说明商业授权非自动授予、适用场景、`malwin1202@gmail.com` 占位符；`CONTRIBUTING.md` 贡献许可/CLA 摘要（允许以 AGPL 与商业条款再许可）；`NOTICE.md` 更新第三方组件（python-docx MIT；可选 PyMuPDF AGPL-3.0/Artifex 等）。
- 此前仅本地私有开发（无 remote），首次公开前改许可；旧 git 历史含 MIT LICENSE，建议干净初始提交发布。
- 版本 2.4.0 / `AAF/2.4`；engine 61；tests 61/61；web 零改动；GOAL 47/47。

## v2.5.0 BSL 1.1 源可用 + 商业授权（ADR 0098，2027-01-01）

- `LICENSE` = Business Source License 1.1 参数化文本：Licensor Malwin T'ng Ming Wei；Licensed Work Autonomous Audit Firm v2.5.0 and later；Additional Use Grant None；Change Date 2030-12-31；Change License AGPL-3.0-or-later；商业联系 malwin1202@gmail.com。
- BSL 允许复制/修改/再分发/非生产使用；不授予生产用途；每个版本在 Change Date 或首次公开满 4 年（较早者）转 AGPL-3.0-or-later；BSL 不是 OSI 开源。
- `LICENSE-COMMERCIAL.md` 说明生产使用需商业授权；`CONTRIBUTING.md` 贡献许可允许 BSL/AGPL/商业再许可；`NOTICE.md`/README/AGENTS/ADR 0098 更新；`public-release` 重建为无旧 MIT/AGPL 历史的单提交。
- 版本 2.5.0 / `AAF/2.5`；engine 61；tests 61/61；web 零改动；GOAL 47/47。

## v0.1.0 首个公开版本（ADR 0099，2027-01-01）

- 公开版本号从 **0.1.0** 开始；此前 2.x 为内部迭代记录。
- `LICENSE` 参数：Licensor Malwin T'ng Ming Wei；Licensed Work `Autonomous Audit Firm v0.1.0 and later versions`；Additional Use Grant `None`；Change Date `2030-12-31`；Change License `AGPL-3.0-or-later`；商业联系 `malwin1202@gmail.com`。
- 非生产使用（学习/评估/测试/修改/再分发）免费；任何生产使用需商业授权；BSL 非 OSI 开源；2030-12-31 或首次公开满 4 年（较早者）转 AGPL。
- 版本 0.1.0 / `AAF/0.1`；engine 61；tests 61/61；`public-release` 单提交；web 零改动；GOAL 47/47。

## v2.6.0 公开版本号调整为 2.6.0（ADR 0100，2027-01-01）

- 公开版本标签由 0.1.0 调整为 **2.6.0**（`AAF/2.6`，engine 61）；`LICENSE` Licensed Work 改为 `Autonomous Audit Firm v2.6.0 and later versions`；BSL 1.1、Additional Use Grant None、Change Date 2030-12-31、Change License AGPL-3.0-or-later、商业联系 malwin1202@gmail.com 不变。
- 0.1.0 为初始公开标签，已被 2.6.0 取代；代码与 0.1.0 相同（含完整 v2.x 功能线），仅更改版本标识/LICENSE Licensed Work/文档并重建 public-release。
- 版本 2.6.0 / AAF/2.6；engine 61；tests 61/61；web 零改动；GOAL 47/47。

## Materiality 方法学文档（2027-01-01，doc-only，v2.6.0）

- 新增/重写 `docs/materiality-methodology.md` 与 `docs/mus-methodology.md`：按 ISA 320 / 450 / 530 的公开框架记录平台自有的重要性方法学（合成固定 revenue 1% 与 real shadow 动态候选、PM/CT、异常分类、Reviewer 重算）与 MUS/随机/属性抽样方法；纯 Python 确定性实现；无引擎/UI 改动。
- 本平台对照：合成路径固定 revenue 1% = 180,000 / 135,000 / 9,000（CT 5%）；real shadow 候选为 revenue 1% / PBT 5% / total assets 1% / net assets 2%，默认 auto 选第一个可用正值，PM 75% / CT 5% 可 settings 覆盖；尚无风险区间反推、±20% 更新、specific materiality 与前期错报表。无引擎/UI 改动。

## Tax 方法学文档（2027-01-01，doc-only，v2.6.0）

- 新增 `docs/tax-methodology.md`：平台自有 tax 方法学（IAS 12 / IFRIC 23 依据）；合成路径 WP-36 所得税费用 USD 350,000（draft ETR 21.8% / audited 26.9%）、WP-42 递延税负债 USD 200,000（暂时性差异 USD 1,000,000 × 20%）、WP-43 应交所得税 USD 300,000（250,000 + 350,000 − 300,000）、Tax reconciliation and compliance 支撑底稿；real shadow 路径 `_tax_reconciliation`（PBT × statutory rate vs 实际税费用、ETR、差异）与 `_deferred_tax`（temporary differences → DTA/DTL/亏损结转/净额，税率来自 settings 或文档候选）。
- 边界：real 路径为简化确定性模型，非完整 IAS 12 计算；不提供税务申报/转让定价/间接税模块；无引擎/UI 改动。

## v2.7.0 底稿结论与程序结果措辞统一（ADR 0101，2027-01-01）

- 新增 `app/audit_wording.py`：受控处置语 `No exception noted.` / `Difference noted.` / `Exception noted.` / `Limitation noted.` / `Exception noted; scope limitation noted.`；N/A 统一 `N/A — rationale required`；应用内 `No exceptions noted.` 归一为 `No exception noted.`。
- 接入：`pipeline._save_workpaper`、`isa._save_workpaper`、`ifrs._save_workpaper`（43 张主底稿）、`supporting_workpapers._sw`（16 张 supporting）、`real_analytics._build_workpapers`（real-data shadow schedule 底稿）；仅改展示/导出文本，不改状态、计数、金额、证据链接或 ISA 700/705 报告原文。
- 版本 2.7.0 / `AAF/2.7`；engine 61；tests 84/84；固定口径 43 WP / 179 procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA+ISQM / 61 IFRS 不变；`web/` 零改动。

## v2.7.1 底稿内容缺口补齐（ADR 0102，2027-01-01）

- WP-17（`app/isa.py`）增加 `Process walkthroughs and system notes — order-to-cash, procure-to-pay, fixed assets, payroll and financial reporting` 程序，记录 desk-based walkthrough 与 C-01..C-20 关联，与 programme WP-17.2 对齐。
- Independence supporting workpaper 增加 `Partner rotation and cooling-off (synthetic)` 表；File assembly supporting workpaper 增加 `Release, RDIC, billing and annual report review` 表；WP-27 增加 `Annual report, directors' report and other information (ISA 720)` 程序。
- 固定口径不变（43 WP / 179 programme procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA+ISQM / 61 IFRS）；版本 2.7.1 / AAF/2.7；engine 61；tests 84/84；无品牌/外部引用。

## v2.8.0 底稿一致性、剩余缺口与自动化验收（ADR 0103，2027-01-01）

- `audit_wording`：扩大非 clean 风险信号，clean 结果命中 exception/outlier/adjustment 等不补 `No exception noted.`；Partial 结果已有 limitation 信号不重复补 `Limitation noted.`；新增 `derive_overall_status`（Passed 底稿含 Exception 程序 → Exception noted；含 Partial 程序 → Partial — limitation）。
- 修正：P&D 披露 clean 结果 `No presentation exceptions were identified.`；WP-06 physical count 程序 passed 随盘点发现；WP-35/36/37/40/43 矛盾说明与结论收口。
- 缺口补齐：Entity-level controls assessment 表；WP-23 accounting policies consistency 程序；WP-24 statutory records / company secretarial confirmation 程序（limitation）。
- 测试：`test_consistency_disposition_and_status_rules` 新增（test_real_workpaper_extensions 24 tests）；test_audit_engine 增加状态/结论一致性、P&D 矛盾句、Workpapers.xlsx / Supporting_Workpapers.xlsx 导出层断言；全量 85/85。
- 版本 2.8.0 / `AAF/2.8`；engine 61；固定口径 43 WP / 179 procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA+ISQM / 61 IFRS 不变；无品牌/外部引用。

## v2.8.1 原始证据文字不可变 + 结构化状态机（ADR 0104，2027-01-01）

- 停止改写程序 `result`：删除 polish_result / polish_procedures / polish_real_workpaper；normalise_procedures 只补显式 status 与 canonical state，原文逐字保留。
- 结构化状态：clean / exception / limitation / open_challenge / pending_partner / difference / not_applicable / monitored / unknown；N/A 无 rationale 记 limitation；未知显式状态记 limitation；derive_overall_status 按结构化状态处理 Passed 与 plain Reviewed，显式 Reviewed — 状态保留。
- WP-07 拆分 clean leaver 测试与 January 2026 payroll limitation（FSLI 步骤 411 → 412）；WP-10 reviewer challenges 显式 Open challenge / Limitation；WP-11 PBC 显式 Passed / Difference noted / Limitation；WP-23 与 WP-20 在 stage_partner_pack 刷新最终计数（20 controls / 11 risks；11/11 stages、43 workpapers）。
- 测试：负面语义原文不改写、状态 × passed 组合、N/A rationale、Reviewed 状态机、WP-07/10/11/20/23 回归、导出层断言；全量 85/85。
- 版本 2.8.1 / `AAF/2.8`；engine 61；固定口径 43 WP / 179 procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA+ISQM / 61 IFRS 不变；无品牌/外部引用。

## v2.8.2 WP-07 P&D、fail-closed、passed 单一事实源与失败回滚（ADR 0105，2027-01-01）

- WP-07 P&D 第 1 条（payroll register）标 Limitation 并改文字，不再写 agrees to the ledger；第 2 条 prior-year limitation 标 Partial；第 5 条 legend 标 Limitation 且结论不再声称 agrees。
- WP-20 `_wp20_completion(final=True)` 仅按真实 completed 状态计数（partner_pack running 且其余全完成时才计最终数）；`stage_partner_pack` 保存快照，刷新/导出异常时恢复 WP-20 原行；新增 `StageFailureRollbackTests.test_partner_pack_failure_restores_wp20`。
- `normalise_procedures`：无 status 且无有效 passed → Unclassified/limitation/passed False；passed 统一由 state 派生（只有 clean 为 True）；`reviewer._procedures` 读 state==clean；exports/UI fallback 改 status/state。
- `derive_overall_status`：复合状态保留多维（Exception+limitation、Partial — limitation; difference noted、Partial — difference noted、Reviewed — differences explained; limitation noted、Reviewed — open challenges; limitation noted）；WP-10/WP-11 源状态为 plain Reviewed 由状态机派生。
- 版本 2.8.2 / `AAF/2.8`；engine 61；tests 86/86；固定口径 43 WP / 179 procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA / 61 IFRS 不变；FSLI 412 步不变。

## v2.8.3 复合状态全量合并与最终日志刷新事务（ADR 0106，2027-01-01）

- `derive_overall_status`：固定 canonical order（exception → open_challenge → pending_partner → difference → limitation）合并所有实际维度；Passed 取首维度基础前缀 + 其余标签；Reviewed 与显式 Reviewed — 后缀解析合并；未知后缀保留。
- `run_stage`：stage completed / engagement 状态 / stage.completed 审计日志（commit=False）/ Audit_Log.json 刷新（commit=False）同一事务提交；失败 rollback、恢复 partner_pack 的 WP-20 快照、阶段记 failed、追加 stage.failed。
- 已完成 partner_pack 重试调用 refresh_audit_log_artifact 校验/修复下载快照；新增 refresh 失败注入与陈旧快照修复测试。
- 版本 2.8.3 / `AAF/2.8`；engine 61；tests 87/87；固定口径 43 WP / 179 procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA / 61 IFRS 不变；FSLI 412。

## v2.8.4 DB 唯一事实源 + Audit_Log.json 原子刷新/待修复（ADR 0107，2027-01-01）

- artifacts 表新增 refresh_pending / refresh_error（init_db 迁移）；db.append_audit_log 在同一事务内标记 pending。
- run_stage 完成事务只提交 DB；commit 后调用 refresh_audit_log_artifact 通过临时文件 + fsync + os.replace 原子写；失败保留旧文件并标记 pending/error，返回 audit_log_sync_pending；回滚事务不会写文件。
- Audit_Log 下载与 zip 前先刷新（失败 503）；已完成 partner_pack 重试可修复 pending/陈旧快照；partner_decision 日志刷新失败保留 pending。
- 测试更新 refresh 失败注入、陈旧快照修复、原子写磁盘失败保留旧文件；全量 87/87；版本 2.8.4 / AAF/2.8；固定口径不变。

## v2.8.5 系统生成 seed（ADR 0108，2027-01-02）

- v2.8.5 初版：新增 `app/seeds.py`；运行时代码移除固定 `20251231`。v2.8.6 已修正 seed 范围/分域/文件隔离/旧设置迁移，v2.8.7 已修正合成 seed 上限与 MUS 相等边界（见文末各节）。
- 合成数据：`synthetic.generate_synthetic(base_dir, seed=None)` 默认系统 seed；`summary_json.metadata.synthetic_seed` 与 `engagement.seeded` audit log 记录 `synthetic_seed` / `sampling_seed` / `seed_source`；每次 seed/reset 新 seed；v2.8.6 起源文件改为按 engagement 隔离到 `data/engagements/<id>/synthetic/`（Git 忽略）。
- 合成抽样：v2.8.5 初版 `sampling_settings(engagement_id, seed, created_at)`；v2.8.6 增加 `random_seed` 分域列并按 1..100,000,000 完整 MUS 区间映射（旧库自动补列）；seed 在 seed/reset 时生成并持久化，`build_sampling_report` 复用（旧库懒生成）；`checklists` S-08、exports、MCP 描述动态显示系统 seed，interval 固定 159,635.30 / certainty MJ-2025-001 固定，U1/抽样层 18 或 19/覆盖率随 seed 变化。
- 真实数据：`DEFAULT_SETTINGS['seed']=None`；首次 `compute_analytics` 生成并写入 `entry_analytics_settings`，设置更新合并保留 seed（可显式 seed 覆盖用于复现/测试）；`/real` seed 输入只读，Recompute 不提交 seed；`sampling.seed_source` 标注。
- 测试（v2.8.5 当时）：新增 `tests/test_system_seeds.py` 5 项，全量 92/92，运行时无硬编码 `20251231`；既有依赖固定 seed/随机合成值的断言改为动态公式或显式 test seed（PBC-20 payroll total 动态求和；real voucher 测试先断言默认范围再 POST `seed=12345678`）。v2.8.6 扩展到 8 项、全量 95/95；v2.8.7 扩展到 10 项、全量 97/97（见文末）。
- 版本 2.8.5 / `AAF/2.8`；engine 61；结构性口径不变：43 WP / 179 procedures / 412 FSLI / 16 supporting WPs / 26 artifacts / 135 evidence / 48 documents / 7 exceptions / aggregate 306,600；每次 reset 单据细节与抽样选择变化。

## v2.8.6 seed 复核修复（ADR 0109，2027-01-02）

- **MUS 全区间**：`app/seeds.py` 的 `system_seed()` 改为 `secrets.randbelow(100_000_000)+1`（1..100,000,000）；`mus_select` 允许 R=1..100,000,000，`U1=ceil(J×R/100,000,000)` 覆盖完整 `(0,J]`（R=1→约 USD 0.01，R=100,000,000→J；修正 v2.8.5 只覆盖 0.1J..J 的 P1）；`real_analytics` seed 校验范围同步 1..100,000,000。
- **抽样分域**：`sampling_settings` 增 `random_seed`（`db.init_db` 旧库 `ALTER TABLE` 补列）；`ingest.seed_engagement` 生成独立 MUS / random seed 并记入 audit log（`sampling_seed` / `random_sampling_seed` / `seed_source`）；`sampling_tools._ensure_sampling_seeds()` 懒生成/读取两列；`build_sampling_report` 用 mus_seed / random_seed 分别驱动 MUS / random_select；`settings` 输出 `mus_seed` / `random_selection_seed`。
- **源文件隔离**：`ingest.py` 新增 `ENGAGEMENTS_DIR = data/engagements`、`engagement_synthetic_dir(eid)`；新 engagement 生成到 `_pending/<uuid>` 后移动到 `data/engagements/<id>/synthetic/`；reset 只清理/重建该 id 目录；`delete_engagement` 删除该目录；`.gitignore` 增 `data/engagements/`（旧 `data/synthetic/` 停用）。
- **reviewer 磁盘重哈希**：`_verify_evidence` 对异常级与全量证据实际读取 `documents.filepath` 并计算 SHA-256，与登记 `documents.sha256` 比对（缺失/路径缺失/哈希不符均 fail；按路径缓存）；覆盖/篡改旧源文件不再假通过。
- **旧 real 设置迁移**：`SETTINGS_SCHEMA_VERSION=2`；`_migrate_stored_settings()` 把 schema<2 且 seed=20251231 的旧默认转为 None/auto，保留其他显式旧 seed；`compute_analytics` 先迁移、再合并请求、最终无 seed 则生成并持久化；后续设置更新保留已存 seed；显式 seed 仍可覆盖（1..100,000,000）。`/real` 前端 seed 只读且不提交。
- **测试**：`tests/test_system_seeds.py` 8 项（全区间映射/边界、双 seed 持久化与 reset 轮换、懒生成与旧行补列、real 默认/校验、旧设置迁移 helper、真实旧设置集成迁移、运行时无硬编码 20251231、隔离+篡改检测）；既有测试 patch `ENGAGEMENTS_DIR`、动态 sampling 字段/范围；`test_25` 改 per-engagement 路径；全量 **95/95**。
- 版本 2.8.6 / `AAF/2.8`；engine 61；结构性固定口径不变（43 WP / 179 procedures / 412 FSLI / 16 supporting WPs / 26 artifacts / 135 evidence / 48 documents / 7 exceptions / aggregate 306,600）；每次 reset 合成单据细节与抽样选择变化。

## v2.8.7 seed 边界修复（ADR 0110，2027-01-02）

- 合成数据上限对齐：`app/synthetic.py::_seed` 校验改为 1..100,000,000，`system_seed()` 返回最大值 100,000,000 时 `seed_engagement` / `reset_engagement` 正常（新增最大值 mock 测试；reset 不再留下空状态）。
- MUS 相等边界：`app/sampling_tools.py` 采样层命中条件 `subtotal > next_target` → `subtotal >= next_target`；货币单位边界归属当前项目。测试 `[10,40,30,20]`、n=2、R=100,000,000（J=50,U1=50）选中 B、D；`[10,40,100]` n=3 首个边界 B + certainty C；`[10,39,31,20]`（49<50）选 C、D。
- 当前文档/方法学/MCP 描述同步 `>=` 与边界说明；新增 ADR 0110，ADR 0109 标注 v2.8.7 修正；补充升级说明：v2.8.6 之前的旧 engagement 仍指向旧共享 `data/synthetic`，被覆盖无法恢复，需 reset 重建到 `data/engagements/<id>/synthetic/`。
- 测试：`tests/test_system_seeds.py` 10 项；全量 97/97；版本 2.8.7 / `AAF/2.8`；engine 61；结构性口径不变（43 WP / 179 procedures / 412 FSLI / 16 supporting WPs / 26 artifacts / 135 evidence / 48 documents / 7 exceptions / aggregate 306,600）。

## v2.8.8 工作底稿标签左对齐（ADR 0111，2027-01-02）

- 问题：`<button class="isa-tag tag-link">` 未显式设置 `text-align`，继承浏览器 button 默认居中；plan matrix / planning checklists 的窄列换行工作底稿名称每行居中，显示不齐。
- 修复：`web/styles.css` 的 `.isa-tag` 增加 `text-align: left;`；所有 `.isa-tag`（按钮/span，含 phase cards、gate evidence、plan matrix、planning/completion checklists）统一左对齐；仅样式变更，不改引擎、API、数据或口径。
- 顺带修正：`test_audit_engine.py::test_02` 原先硬编码 `mus.selected_count == 20`，会因系统 seed 产生 19/20 的合法变化而随机失败；改为检查 `certainty_count==1`、`sampled_count in (18,19)` 与 `selected_count == certainty_count + sampled_count` 的动态不变量。
- 验证：Playwright/Edge 实测 methodology 39 个 `.tag-link`、planning checklists 103 个 `.tag-link` computed `textAlign=left`；全量 97/97；check_release、final_acceptance、Node UI、fuzz 400、benchmark 通过；版本 2.8.8 / `AAF/2.8`；engine 61；结构口径不变（43 WP / 179 procedures / 412 FSLI / 16 supporting WPs / 26 artifacts / 135 evidence / 48 documents / 7 exceptions / aggregate 306,600）。

## v2.8.9 源码 SPDX 版权头与 DMCA 模板（ADR 0112，2027-01-02）

- 源码头：为 61 个 `.py/.js/.css/.html/.bat` 文件与 HF 静态演示源文件添加 `SPDX-License-Identifier: BUSL-1.1` 与 `Copyright (c) 2027 Malwin T'ng Ming Wei`；保留 shebang、docstring、`<!DOCTYPE html>` 首行与 `@echo off` 首行；不改运行时逻辑。
- 维权模板：新增 `docs/dmca-evidence-takedown-template.md`（BSL 合规判断表、证据保存清单、GitHub DMCA 英文表单文本、合规/停止侵权通知模板、其他平台处理、案件记录表）；`docs/monitoring.md` 与 README 链接；监控 workflow 仍只是线索，禁止虚假 DMCA。
- 验证：Python compileall、Node --check 全过；全量 97/97；check_release、final_acceptance、Node UI、fuzz 400、50k GL benchmark 通过；版本 2.8.9 / `AAF/2.8`；engine 61；结构口径不变。

## v2.8.10 公开文档脱敏清理（ADR 0113，2027-01-02）

- 按用户要求，移除 `memory/user-preferences.md`、`tasks/current.md`、`tasks/handoff.md`、`tasks/review_ticket_2026-12-29_isa_ifrs.md` 及历史 ADR 0004/0006/0014/0021 中个人聊天语境下的审阅对象/宣传对比表述，改为中性措辞；技术内容与历史事实不变。
- 全仓检索确认无该类表述残留；纯文档改动，不改代码/API/数据/许可/版权/结构口径；版本 2.8.10 / `AAF/2.8`，engine 61，全量 97/97。
