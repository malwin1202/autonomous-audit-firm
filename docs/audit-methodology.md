# 审计方法论 — 系统如何模拟一次 IFRS + ISA 基线审计

> 最后核对：2026-12-29（合成演示 engagement，合成客户 Northstar Precision Industries Ltd）。
> 本文是**系统内建的方法论与演示基线**，不构成完整 ISA 合规声明，也不用于真实审计。

## 1. 业务与重要性

- 客户：Northstar Precision Industries Ltd（合成），年度营收 USD 18,000,000；单一法律实体（无子公司），IFRS Accounting Standards 报表。
- 重要性（Planning 阶段计算并写入 WP-02）：
  - Overall materiality：**USD 180,000**（1% × 营收）
  - Performance materiality：**USD 135,000**
  - Clearly trivial：**USD 9,000**
- 风险等级：`Significant` / `Higher` / `Normal`；11 项风险中 7 项 significant、5 项舞弊风险（R-01 / R-03 / R-05 / R-07 / R-10）。

## 2. 风险登记册（11 项）

| 风险 | 循环 | 认定 | 等级 | 关联控制（部分） |
| --- | --- | --- | --- | --- |
| R-01 | 收入与应收 | Cut-off / Occurrence | Significant · Fraud | C-03（无效） |
| R-02 | 收入与应收 | Existence / Valuation | Higher | C-03（无效） |
| R-03 | 采购与应付 | Occurrence | Significant · Fraud | C-07（无效） |
| R-04 | 采购与应付 | Completeness | Significant | C-07（无效） |
| R-05 | 固定资产 | Existence | Significant · Fraud | C-12（无效） |
| R-06 | 固定资产 | Accuracy, valuation and allocation | Normal | C-12（无效） |
| R-07 | 薪酬 | Occurrence | Significant · Fraud | C-14（无效） |
| R-08 | 关联方 | Completeness / Presentation and disclosure | Significant | C-16（无效） |
| R-09 | 现金与银行 | Existence | Normal | C-01 等（有效） |
| R-10 | 全所层面 | Management override | Significant · Fraud | 有效控制 |
| R-11 | 财务报表 | Presentation and disclosure | Normal | 有效控制 |

## 3. 植入错误与 7 项异常（`EX-01`..`EX-07`）

系统在合成数据生成阶段植入 7 个错误（`planted_errors.json`），用于验证 7/7 检出、0 missed、0 false positives：

| 异常 | 标题 | 严重度 | 金额 (USD) | 重要性分类 | 底稿 |
| --- | --- | --- | ---: | --- | --- |
| EX-01 | 收入截止性 — INV-2025-0912 年末后交付 | High | 180,000 | Material（≥ overall） | WP-04 |
| EX-02 | 供应商重复付款 — PI-2025-0187 | Medium | 120,000 | Below performance — aggregate | WP-29 |
| EX-03 | 未入账负债 — PI-2025-0199 | Medium | 85,000 | Below performance — aggregate | WP-29（并影响 WP-05 Inventories） |
| EX-04 | 无支持 PPE 新增 — FA-2025-004 | High | 150,000 | Above performance | WP-06 |
| EX-05 | 折旧计算错误 — FA-2021-003 | Low | 3,600 | Below performance materiality — accumulated（与 EX-04 同一折旧总体，计入汇总 306,600） | WP-06 |
| EX-06 | 幽灵员工指标 — EMP-999 J. Doe（possible misstatement，pending payroll ledger；未量化） | Medium | 12,000 | Scope limitation — possible misstatement (not quantified) | WP-07 |
| EX-07 | 未披露关联方交易 — Aurora Holdings Ltd | Medium | 60,000 | Below performance — aggregate | WP-08 |

- 汇总错报（草案，不含未调整的审计调整）：利润高估 USD 306,600 · 净资产高估 USD 101,600 · 负债低估 USD 205,000；资产 = 负债 + 权益恒等式差异 0.00。
- AR 函证 5 封：3 封一致；1 封差异 USD 180,000（Vega，并入 EX-01 / WP-04，不新增异常）；1 封未回函转替代程序。
- 草案意见：`Qualified opinion (draft)`（利润高估 306,600 > overall 180,000），**未签字、未出具**。

## 4. 执行层增强

### 4.1 PBC 客户请求与对账台（30 条，`WP-11`）

- 角色：Client Controller（客户财务，准备）、对应循环的 Audit Senior（审计团队，复核）、PBC Desk Agent（审计项目质量，批准）；全部 `Approved`，150 条消息线程。界面与导出使用审计角色名（数据库字段名沿用 `client_agent` / `auditor_agent` / `ax_reviewer_agent` 以兼容旧库）。
- 对账：每条 PBC 有真实明细 schedule、TB/GL 参照、差异计算；20 条一致，10 条差异。
- **口径修正（v0.3.0）**：
  - 9 条差异挂到对应异常（EX-01/03/04/05/06/07）。
  - `PBC-20`（工资登记簿 vs GL 工资分录，schedule 1,008,000 vs GL 0）：GL 中没有薪资日记账，属于**审计范围限制**，不是可量化错报 → `exception_ref` 为空、`follow_up_ref = RV-05`、`unit = USD`，不进入汇总错报。
  - `PBC-21`（HR 主数据 vs 工资表人数）：`unit = employees`，schedule 13 vs 12，差异 **1 employee**，挂 EX-06；不再按美元显示为 `$1.00`。
  - 其余请求 `unit = USD`。前端用单位感知 `qty()` 显示。

### 4.2 控制测试与风险联动（20 项，`WP-12`）

- 20 项控制：16 Manual / 1 Automated / 3 IT-dependent；覆盖 8 个循环；**15 Effective / 5 Ineffective**。
- 5 项无效控制：`C-03`（收入截止性复核 → R-01/R-02，EX-01）、`C-07`（三单匹配与重复发票检查 → R-03/R-04，EX-02/EX-03）、`C-12`（PPE 新增实地验证与折旧复核 → R-05/R-06，EX-04/EX-05）、`C-14`（工资表与 HR 主数据匹配及银行账户变更验证 → R-07，EX-06）、`C-16`（年度关联方问卷与披露清单复核 → R-08，EX-07）。
- 每项无效控制记录缺陷、进一步程序（substantive procedures）与关联异常，并进入记分卡与管理建议书。

### 4.3 手工日记账分析（96 条，10 规则，`WP-13`）

- 总体 96 条手工 JE（USD 3,192,706）；10 条规则覆盖周末/假日过账、整数金额、异常科目组合、少见编制人、反向冲销、临近结账大额、Round-tripping 等。
- **31 条命中**（USD 1,354,322），**44 次命中**；High 9 / Medium 22；每条命中生成证据（`gl_entries.csv` 行号 locator + 摘要 + SHA-256）。
- 命中中关联异常的分录并入对应风险闭环；未命中分录 `evidence` 为 `null`。

### 4.4 风险覆盖率记分卡（`WP-14`，`app/scorecard.py`）

- 对 11 条风险逐条回溯 **风险 → 控制（有效性）→ 底稿/程序 → 证据 → 异常 → 结论**：
  - 关联证据 = 风险异常的异常证据 + 关联异常下命中的 JE 证据 + 关联控制的测试证据 + 各风险控制对应的 PBC 证据（按文件/hash 去重）。
  - 结论三态：
    - `Covered — control reliance`：有程序 + 证据，且关联控制全部有效；
    - `Deficiency — further procedures`：有程序 + 证据，但至少一项关联控制无效（列出无效控制、进一步程序、关联异常）；
    - `Gap — no procedure / evidence`：缺少程序或证据（永不隐藏，本 engagement 为 0）。
- 实际结果：**total 11 · closed 11 · closure_rate 1.0 · covered 3（R-09 / R-10 / R-11）· deficiencies 8（R-01..R-08）· gaps 0 · evidence_total 142 · evidence_distinct 88 · clean_coverage_rate 0.2727**。
- 8 项缺陷源于 5 项无效控制被多个风险共用（见 4.2）。

## 4A. ISA-first 方法论（`app/isa.py`，v0.4.0）

### 4A.1 ISA 目录与合规映射（39 项）

- 目录覆盖 ISQM 1、ISQM 2 与 37 号 ISA（200、210、220、230、240、250、260、265、300、315、320、330、402、450、500、501、505、510、520、530、540、550、560、570、580、600、610、620、700、701、705、706、710、720、800、805、810）。
- 每项记录：`code`、`title`、`phase`、`requirements`（关键要求要点）、**`mapping`（mapped，附 mapping_label）与 `execution`（performed / simulated / considered / partial / not_performed / not_applicable）**、`performed`（在本 engagement 如何执行）、`workpapers`（关联底稿）、`limitation`（诚实限制）。
- **结果口径**：39 total · **39 mapped · 0 unmapped**；执行：**13 performed（在合成数据上执行的确定性程序）· 14 simulated（用合成数据行模拟外部/人工交互）· 1 considered（ISA 706）· 5 partial（ISA 250、ISA 501、ISA 510、ISA 540、ISA 570）· 0 not performed · 6 not applicable（ISA 402、ISA 600、ISA 720、ISA 800、ISA 805、ISA 810）**；applicable 33；`addressed`（incl. simulated, partial & considered）= 33/33，但 **`executed_rate = 0.3939`（仅 13/33 performed on synthetic data）** —— 对外文案并列 execution 分项，不单独引用 100%。不再用 `applied` 描述模拟执行（ISQM 1/2、ISA 210、240、505、560、580、610、620 等为 simulated；ISA 505 为合成确认函；ISA 510/570 为 partial 并写明缺什么）。
- 边界面：Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate. 这是合成演示的 ISA 程序映射，不是合规认证，也不代表完整执行了每号 ISA 的全部要求。

### 4A.2 七个 ISA 阶段与 43 张工作底稿（21 张 FSLI 底稿）（文件名：`NPIL - <workpaper name> 2025`；每个 FSLI 独立一张底稿）

| ISA 阶段 | 目标 | 工作底稿 |
| --- | --- | --- |
| Acceptance & Continuance | 在接受业务前记录接受与续约、独立性、胜任能力与业务约定条款 | WP-15 |
| Strategy & Planning | 了解被审计单位及其环境/内控/IT、识别 SCOT 与法规、制定审计策略、重要性、计划/抽样策略与期初余额/比较数程序 | WP-16、WP-23、WP-24、WP-01、WP-02、WP-21 |
| Risk Assessment | 识别与评估重大错报风险（含舞弊、关联方、持续经营）并设计应对 | WP-17 |
| Fieldwork & Evidence | 执行控制测试、实质性程序、函证、抽样与日记账测试、IPE 数据可靠性，记录证据链 | WP-03..WP-08、WP-26、WP-11..WP-13 |
| Completion | 期后事项（含期后管理报表）、书面声明、诉讼与法规、内审与专家复核、未更正错报评价 | WP-18、WP-25、WP-19 |
| Reporting | 形成意见、关键审计事项、附注与报表勾稽、IFRS 合规对照、报告完成与 TCWG 沟通（WP-27） | WP-09、WP-27、WP-22 |
| Quality Review & Sign-off | 独立复核、EQCR、风险覆盖率闭环、签字册与档案归集 | WP-10、WP-14、WP-20 |

- 每张底稿带 `display_name`（标准文件命名：`<Client short form> - <name> <audit year>`，NPIL → 2026）、`wp_name`、`isa_refs`、`isa_requirements`（ISA 条款级要求，如 ISA 315 paras 19–20/21–26/28–29/33–36）、`isa_compliance`（"ISA references mapped; procedures performed or simulated as stated in the programme" 或附 partial limitations 列表）、`phase` / `phase_label` / `order`（展示顺序）/ `cross_refs` / `prepared_by` / `prepared_at` / `reviewed_by` / `reviewed_at` / `review_status` / `partner_signoff`；`WP-22` 另带 `ifrs_refs`（18 项），`WP-23` 7 项 IFRS，`WP-25` IAS 36/38。
- **展示顺序（43 张）**：WP-15 → WP-16 → WP-23 → WP-24 → WP-01 → WP-02 → WP-21 → WP-17 → **WP-03 → WP-04 → WP-28 → WP-05 → WP-29 → WP-30 → WP-06 → WP-31 → WP-07 → WP-32 → WP-33 → WP-34 → WP-35 → WP-36 → WP-37 → WP-38 → WP-39 → WP-40 → WP-41 → WP-42 → WP-43 → WP-08** → WP-26 → WP-11..WP-13 → WP-18 → WP-25 → WP-19 → WP-09 → WP-27 → WP-22 → WP-10 → WP-14 → WP-20。FSLI 共 21 张（20 个报表行项目 + WP-07），每个 FSLI 独立一张，P&L/BS 不混用。
- `partner_signoff` 永远为 `Pending — L4 human partner decision`；系统永不签字（`never_signed_by_system = true`）。

### 4A.3 审计计划矩阵、抽样与完成清单

- **计划矩阵**（`build_plan_matrix`，11 行）：复用 `scorecard.build_scorecard`，每条风险映射 controls（有效/无效）、`planned_response`、working papers（含底稿 id 可下钻）、evidence 计数、findings（异常编号）、conclusion；结果 covered 3 / deficiency 8 / gap 0。
- **抽样与测试策略**（`build_sampling`，WP-21，6 组）：Tests of controls（20 项，样本 143，异常 7）、Trade receivable confirmations（5 封）、Bank confirmation、Manual journal entry testing（96 → 31 hits）、PBC reconciliations（30）、PPE physical count；每组记录总体、选择依据、样本、发现与结论。
- **完成清单**（`build_completion`，9 项）：阶段完成、接受与独立性、策略与风险、证据复核、未更正错报评价、期后事项与书面声明、与治理层沟通、签字册与档案归集 8 项完成；仅 `Human partner decision (L4)` 未完成；6 条 open review points（RV-03/04/05/07/08/09）与 4 条 passed。
- **导出**：`Audit_Strategy_Memorandum.docx`、`Completion_Memorandum.docx`、`ISA_Compliance_Matrix.xlsx`（Summary / ISA Map / Workpaper Index / Sign-Off Register / Phases）、`Audit_Plan_Matrix.xlsx`（Risk Response Matrix / Procedures by Risk / Sampling & Testing / Completion Checklist / Boundaries）、`IFRS_Compliance_Checklist.xlsx`（Summary / IFRS Compliance / Statement Map / Exceptions & Enhancements / Scoped Out）；Review Pack 第 17 节 ISA Methodology and Compliance Map、第 18 节 Completion, Sign-off and Audit File Index、第 19 节 IFRS Accounting Standards Compliance Checklist (WP-22)。

### 4A.4 IFRS Accounting Standards 合规层（`app/ifrs.py`，WP-22）

- **对照对象**：管理层草案财务报表（SFP、P&L、OCI、权益变动（2024 + 2025）、现金流量表（2025 + 2024）、19 条附注）与 **61 项** IFRS Accounting Standards + IFRIC/SIC 解释公告（41 项准则 + 20 项解释：IFRIC 1/2/5/6/7/10/12/14/16/17/19/20/21/22/23；SIC 7/10/25/29/32）。
- **每项记录**：`status`（**compliant / exception — mandatory requirement not met / consequential — IAS 1.16 / enhancement — best-practice improvement / not_applicable / not_yet_effective**，不再有 partial）、`effective_date`、`requirements`、`statements`、`performed`、`conclusion`、`workpapers`、`exception_refs`、`limitation`。
- **实际结果（合成演示 engagement，第二轮复核后）**：61 项 · **18 项适用** —— **9 compliant**（IAS 7、IAS 8、IAS 10、IAS 12、IAS 19、IAS 23、IAS 32、IAS 37、IFRS 7）· **7 primary exception — mandatory requirement not met**（IAS 2 ← EX-03 + cost formula 缺口；IAS 16 ← EX-04/EX-05；IAS 24 ← EX-07 披露-only；IAS 38 使用寿命缺口；IFRS 9 ← EX-02 + ECL 缺口；IFRS 15 ← EX-01 + 收入分解缺口；IFRS 16 ROU/IBR 缺口）· **1 consequential IAS 1.16**（仅因主要例外导致不公允列报，**不单独计为 primary exception**）· **1 enhancement**（IAS 36）· 42 N/A · 1 NYE（IFRS 18，2027-01-01，2026 比较期）· 0 unmapped。`adjustment_refs`（EX-01..EX-05）、`disclosure_refs`（EX-07）与 `disclosure_gaps`（无对应调整的披露缺口）分开列示；**IAS 19 为 compliant 附 scope limitation**（EX-06 是 possible misstatement USD 12,000 gross / 9,600 net，pending payroll ledger，未量化、不进汇总、不进 Basis）；IFRS 7 的 compliant 理由已在行内写明（损失准备为 nil 的披露已呈现；ECL 缺失属 IFRS 9 计量例外）。
- **报表级结论**（`statement_map`，6 行）：SFP / P&L / OCI / 权益变动 / 现金流量表 / 附注；按「exception 优先 → enhancement → compliant」给出结论并列出关联例外与准则。
- **结论口径（诚实）**：草案报表**尚未完全符合 IFRS Accounting Standards**；该清单不是 IFRS 合规认证，只支持 `Qualified opinion (draft)`，最终结论属于人类合伙人。`markers.ifrs_compliance_certificate = false`、`signed_by_system = false`。
- **WP-22**：`ensure_ifrs_workpaper` → 19 条 procedures（18 项适用准则逐项 + 1 条 scoped-out 汇总，列出 42 项 N/A 与 IFRS 18）；结论 `Exception noted`；`evidence_count = 6`（EX-01..EX-05、EX-07；EX-06 为 range limitation，不计入 IFRS exception）；phase = reporting；在 `review` 阶段生成并纳入签字册（partner sign-off Pending）。

### 4A.5 审计报告与管理层草案财报（v0.7.0，按 reviewer ticket）

- **ISA 700/705 确定性措辞**：`reporting._opinion_wording` 按 `qualified` / `scope_material` / `scope_pervasive` 分支；当前 payroll scope limitation（USD 12,000 gross / 9,600 net，低于 overall materiality 180,000）判定为 **not material and not pervasive** → basis 用完整无保留措辞（"sufficient and appropriate to provide a basis for our qualified opinion"），**不出现 "sufficient and appropriate … except for"**；qualified 只来自汇总错报 306,600 > 180,000。`scope_limitation` 字典暴露判断理由并写入 WP-19 程序与 Review Pack。
- **Basis 叙述式**：每条 basis 含事实 + 金额 + 受影响项目 + 重要性说明；不出现 `Dr ` / `Cr ` / `CJE-` / `RJE-` / `WP-` / `NPIL - `；汇总段描述 306,600 = 180,000 + 123,000 + 3,600，其余无利润影响的资产负债表错报（duplicate vendor payment / unrecorded liability）**不称为 reclassification**；**报告 Basis 不写 payroll / scope limitation**（只留在 scope_limitation、WP-19/WP-07、Review Pack 与 TCWG 沟通）。IFRS 段仅列 7 个 primary exception 准则代码，**不引用内部底稿**、**不写内部计数口径（not counted as a separate primary exception）**、**不写 flat "do not present fairly"**；在 qualified opinion 框架内写 "These exceptions are among the matters described in the Basis for Qualified Opinion above. They also result in the financial statements not being prepared in accordance with IFRS Accounting Standards (IAS 1.16). The financial statements are not yet in full compliance with IFRS Accounting Standards." KAM response 不引用底稿名；**Other Matters 已删除**（两条内部待办进入 Management Letter 的 Internal Follow-up for the Engagement Team 与内部 Reviewer notes）。
- **责任段**：完整 ISA 700 要素（合理保证与固有限制、职业怀疑、舞弊、内控、会计政策与估计、持续经营、整体列报、与治理层沟通、独立性、合伙人责任）；标题 `Auditor's Responsibilities for the Audit of the Financial Statements`；日期格式 `31 December 2025`；报告日期占位不得早于 2026-02-18。
- **管理层草案财报**：19 条纯管理层附注（无 audit/synthetic/workpaper/adjustment 字样；无 Audit annotation 列）；Note 14 仅 KMP 420,000；2024 比较列（CF 与 SOCIE）及 1 Jan 2024 期初假设披露于 Note 19；勾稽 10/10。审计发现独立到 `Audit_Annotations.xlsx`（Summary / Unadjusted Misstatements / Note Annotations）。
- **法域中立**：`engagements.jurisdiction` 默认 International — IFRS (IASB) + ISA + IESBA Code；`synthetic.py`、`isa.py`、`programme.py` 中不再出现英国成文法表述；ISA 250 = partial，limitation = jurisdiction profile scope。
- **读模型**：`GET /api/engagements/{id}/ifrs`；`/methodology` 的 `ifrs_compliance` 与 `summary.ifrs_*`；`overview.ifrs` 与 `stats.ifrs_*`；MCP `ifrs_compliance_get`。

## 4B. 审计程序、工作流与质量门（`app/programme.py`，v0.7.0）

- **目的**：把「做了哪些审计程序、对什么认定、针对哪些风险、用什么总体/样本、结果如何、证据在哪、结论是什么」逐项写清楚，并把从接受到合伙人决策的 workflow、质量门、RACI 与复核闭环显式化 —— 这是应对审计同行追问「show me the programme」的核心工作底稿。
- **程序登记表（179 项程序，43/43 张底稿）**：每项含 `ref`（`WP-04.1` 形式）、`wp`、`phase`（7 个 ISA 阶段）、`title`、`type`（11 类）、`assertions`（8 项认定之一或多）、`risks`（R-01..R-11）、`isa`、`purpose`、`population`、`selection`、`result`、`outcome`、`evidence`、`conclusion`；读模型另附底稿标题/状态/编制人/复核人（必须为 Independent Review Agent）。
- **实际结果**：**131 passed · 41 exception noted · 2 scope limitation · 5 open for partner**；类型分布：Acceptance & planning 18、Risk assessment 20、Test of controls 7、Substantive - analytical 7、Substantive - test of details 27、External confirmation 4、Journal entry testing 6、Evidence & PBC 8、Completion 19、Review & EQCR 18、Reporting & IFRS 17。举例：WP-04.1 收入截止测试（36 张发票全查，EX-01）；WP-29.2 AP roll-forward（opening 2,000,000 + 采购发票 11,800,000 − 付款 11,865,000 = 1,935,000，与 TB 1,850,000 的 85,000 差额即 EX-03）；WP-07.2 工资 GL 范围限制（PBC-20 → RV-05）；WP-13.2 96 条手工 JE × 10 规则；WP-22.3 审计异常映射：EX-01..EX-05、EX-07 映射到 7 个 primary exception 准则（含无调整披露缺口），EX-06 为范围受限的可能错报（不是 IFRS exception；IAS 19 compliant with scope limitation）。
- **11 阶段 workflow**：intake → planning → risk → fieldwork_cash → fieldwork_revenue → fieldwork_purchases → fieldwork_ppe → fieldwork_payroll_rp → statements → review → partner_pack；每阶段含 owner、reviewer、ISA、workpapers、gate、inputs、outputs、live status 与关联程序数；实际 11/11 完成（revenue / purchases / PPE / payroll_rp 为 completed_with_exceptions）。
- **8 道质量门**：G1 接受与独立性（Cleared）→ G2 策略/重要性与计划（Cleared）→ G3 风险评估/舞弊/持续经营（Cleared）→ G4 现场复核与例外升级（Cleared with exceptions）→ G5 财务报告与 IFRS 评价（Cleared with exceptions）→ G6 完成与 EQCR（**Open — partner follow-up required**：Reviewer 7/8 checks、6 open notes）→ G7 L4 合伙人决策门（**Pending — human partner decision**）→ G8 归档与留存（Registered — simulated retention 7 years）。每道门列出 criteria、owner 与 evidence。
- **角色 / RACI / 复核闭环**：6 角色（Engagement Partner (human)、Audit Manager、Audit Senior — fieldwork、Financial Reporting Agent、Independent Review Agent (EQCR)、Reporting Agent）；12 项活动 × 6 角色 RACI（L4 决策只由 Partner 承担 A/R）；6 步复核闭环（Prepare → Self-review → Independent review → Response & clearance → Escalation → Partner decision）；当前 10 notes：4 passed（RV-01/02/06/10）/ 6 open（RV-03/04/05/07/08/09）。
- **认定覆盖**：8/8 项认定均 Covered —— Existence / Occurrence（15 程序 / 6 风险 / 3 异常）、Completeness（21 / 2 / 1）、Accuracy, valuation and allocation（49 / 2 / 1）、Cut-off（8 / 1 / 1）、Classification（3）、Rights and obligations（3）、Presentation and disclosure（29 / 2 / 1）、Management override（8 / 1 / 0）。
- **导出与接口**：`Audit_Programme.xlsx`（10 个工作表：Summary / Programme Overview / Audit Programme / Assertion Coverage / Workflow / Quality Gates / RACI / Roles / Review Loop / ISA Compliance by WP）；Review Pack 第 20 节；PDF 第 17 节含 programme 摘要；`GET /api/engagements/{id}/programme`；MCP `programme_get`；`overview.stats.programme_*` 与 `overview.programme`。边界：`real_audit_programme = false`、`signed_by_system = false`、`system_never_signs = true`。
- **其他修正**：AP roll-forward 改用采购/付款子分类账并解释 EX-03（不再有无法解释的 1,800,000 差额）；WP-17 `_tb_totals` 修正备抵资产符号（资产 12,408,275）与净资产 7,158,275、营运资金 5,900,000；`reset_engagement` 保留原 engagement 编号。

## 4C. Planning 与 Completion 方法学库（`app/checklists.py`，v0.8.0）

> 边界：中性英文方法学工具，为合成演示而写；**不是质量管理证书、不是审计意见、不是合规认证**；系统永不签字。方法学依据公开准则（ISQM 1/2、ISA、IFRS）与通用审计实践编写。
>
> **关键设计决定（按用户要求）：Planning 与 Completion 彻底分开。** 两者目标、时机、责任人与复核层级不同，合并会让 completion 看起来像 planning 的附庸，模糊复核责任。因此本项目在模型、API、MCP、UI、交付物、Review Pack 各层面均将两者分开。

- **Planning（4 packs / 40 项）**：
  - Acceptance, Independence & Engagement Terms — 8 项（A-01..A-08）
  - Entity Understanding, Fraud & Risk Assessment — 15 项（R-01..R-15）
  - Materiality, Strategy & Sampling — 10 项（S-01..S-10）
  - Walkthroughs, Tests of Controls & Evidence — 7 项（C-01..C-07）
  - 状态：20 addressed（synthetic）· 12 partial · 2 exception · 2 not_performed · 3 not_applicable · 1 open_for_partner（gaps 17；S-08 MUS/随机选样于 v0.11.0 补为 addressed）。
  - 同属 Planning 视图：5 系列底稿功能框架 —— Planning, Evidence & Completion（22）；Funding, Equity & Financing（7）；Investing & Operating Assets（4）；Revenue & Receivables（2）；Expenditure, Payables & Related Parties（8）→ 43/43 张底稿，unmapped 0。
- **Completion（3 packs / 32 项）**：
  - Completion, Review & Reporting — 16 项（K-01..K-16）
  - Engagement Quality Review — 6 项（E-01..E-06）
  - Quality Management Framework (ISQM 1) — 10 项（Q-01..Q-10）
  - 状态：8 addressed · 11 partial · 4 exception · 6 not_performed · 0 not_applicable · 3 open_for_partner（gaps 24）。
  - 同属 Completion 视图：**IFRS 披露清单 30 项**（D-01..D-30，按附注，对应管理层 Notes）：17 addressed · 2 partial · 7 exception · 4 not_applicable；与 IFRS 61 项清单互链（如 IFRS 15.114 收入分解、IAS 38.118 无形资产、IAS 2.36 成本公式、IFRS 9 应收款 ECL、IAS 24 关联方、IFRS 16 租赁）。
- **合计 72 项**（36 addressed · 17 partial · 6 exception · 5 not_performed · 4 not_applicable · 4 open_for_partner；gaps_open 32），每项含 `id / title / guidance / isa / ifrs / workpapers / status / basis`。
- **确定性强化 ST-01..ST-08**：重要性与汇总错报重算；证据 SHA-256 + 哈希链；10 项勾稽检查；分类/措辞单一事实来源；显式缺口状态；无宏/无凭证；披露清单与 IFRS 联动；可机读 API/MCP/可重放重建。
- **接入**：`GET /api/engagements/{id}/planning-checklists`（别名 `/checklists`）与 `GET /api/engagements/{id}/completion-checklists`；MCP `planning_checklists_get`、`completion_checklists_get` 与 `sampling_tools_get`（26 个工具）；UI：Engagement 组 **Planning**（`planning-checklists`，徽标 40）与 Completion 组 **Completion**（`completion-checklists`，徽标 32，位于 Partner Review 上方）；交付物 `Planning_Checklists.xlsx`、`Completion_Checklists.xlsx`、`Quality_Management_Compliance.xlsx`、`IFRS_Disclosure_Checklist.xlsx`；Review Pack §22 Planning Checklists 与 §23 Completion and Quality Management Checklists；`overview.stats`：`checklist_items`（72）/ `checklist_gaps`（32）/ `checklist_disclosure_items`（30）/ `planning_checklist_items`（40）/ `planning_checklist_gaps`（12）/ `completion_checklist_items`（32）/ `completion_checklist_gaps`（20）。
- **诚实边界**：外部背景筛查、独立性声明/冲突检索、签署业务约定、ITGC 专项、咨询记录、HR/CPD、投诉渠道、统计抽样/MUS、第二人类 EQCR 等仍未模拟，清单中如实标为 not_performed / partial / open_for_partner。

## 4D. Working paper detailed work 深度（`app/fsli_detailed.py`，v0.9.0）

- 底稿结构按通用审计实践与公开准则设计：21 张 FSLI 底稿采用标准文件命名（`NPIL - <name> 2025`）与 `WP-xx` 索引，覆盖各领域的 P&D work steps 与 detailed tests；文案保持中性英文与法域中立。
- 21 张 FSLI 底稿每张在原有 8–10 条 detailed work 基础上增加 **5 条 P&D work steps**（listing 与 GL/TB 一致、期初余额、披露信息、质押/关联方询问、work-done legend C/GL/TB/OB/FS/R）+ **4–7 条 detailed tests**（按领域补：账龄/ECL、NRV/存货、PPE 盘点/授权/折旧/处置、无形资产权属/摊销/估值、借款 facilities/covenants/security、租赁识别/负债滚动/ROU/IBR、所得税重算/暂时性差异等）。
- 合计 **412 步**（183 → 411 → 412；WP-07 的 leaver 测试与 January 2026 payroll limitation 拆分为两条；17–23 步/张）；每步含 `phase`（P&D / Detailed test）与 `assertion`；UI 抽屉、`Workpapers.xlsx` Procedures 表均显示。
- v0.9.0 时的高优先级缺口已按后续版本逐步补齐（抽样/MUS、ITGC、会计估计、独立计划/完成底稿等）；仍未覆盖的边界如实反映在 checklists 的 `not_performed` / `open_for_partner` 状态与 Known limitations 中。

## 4E. MUS 与确定性抽样工具（`app/sampling_tools.py`，v0.11.0）

- 按 ISA 530 货币单位抽样思路设计平台自有方法：两层系统 MUS、100% certainty 层 + sampled 层、确定性随机起点、可复现随机选样与属性抽样计划；方法学与公式说明见 `docs/mus-methodology.md`。
- 实现：`mus_select`（两 strata 系统 MUS：J=T/n；U1=RoundUp(J×R/100,000,000,2)；amount≥J 进 100% 层；否则累计 subtotal>=nextpick 时选中并推进 J；Decimal 精确到分）；`mus_evaluate`（100% 层实际错报 + J×Σtainting 点估计）；`random_select`（seeded SHA-256 排名）；`build_sampling_report`。
- 抽样参数（v2.8.7，命中条件 `subtotal >= next_target`，相等货币单位边界归属当前项目）：96 条手工日记账（USD 3,192,706），n=20；MUS 起点 R 由系统生成（1..100,000,000），`U1=ceil(J×R/100,000,000)` 均匀覆盖完整 `(0,J]`；`sampling_settings` 分别持久化 MUS seed 与独立随机选样 seed；interval 固定 USD 159,635.30，1 个 certainty（MJ-2025-001，USD 180,000）固定；U1、抽样层数量（18 或 19）、选中项与覆盖率随 MUS seed 变化；随机选样 8/96 使用独立持久化 seed，两者均可按保存的 seed 复现。
- 接入：`GET /api/engagements/{id}/sampling-tools`；MCP `sampling_tools_get`；Planning 视图采样区块；`Planning_Checklists.xlsx` 的 `Sampling Tools` 工作表；S-08 addressed。仅选样与点估计评价，不构成审计意见；纯 Python 确定性实现。

## 4F. Supporting workpapers（`app/supporting_workpapers.py`，v0.11.0，ADR 0020）

- 所有 supporting workpapers 均为 **标准文件命名**（`NPIL - <name> 2025`，年度跟 financial year；audit year 仍为 year_end+1 = 2026）；统一使用标准文件名，不添加额外短编号。
- 16 张（11 addressed synthetic / 0 partial / 5 exception）：
  1. `NPIL - Independence, conflicts and non-audit services 2025`（含 fee schedule：审计费 USD 85,000、非审计费 0）
  2. `NPIL - Planning discussion and fraud scenarios 2025`
  3. `NPIL - ITGC 2025`（8 ITGCs：7 effective / 1 ineffective ITGC-02 + 补偿程序）
  4. `NPIL - Accounting estimates 2025`（6 estimates；inventory count/NRV、deferred tax schedule、lease IBR 已补；ECL 模型仍 IFRS 9 exception）
  5. `NPIL - Going Concern 2025`（12 个月预测 base 现金 USD 2,255,000 / downside USD 1,925,000）
  6. `NPIL - Consultation and differences of opinion 2025`
  7. `NPIL - File assembly and retention 2025`
  8. `NPIL - Final analytical review 2025`
  9. `NPIL - Cash flow workings 2025`
  10. `NPIL - Lease liabilities and IBR 2025`（lease agreement、lease schedule、5.4% IBR、利息 unwinding 35,100、到期分析 810,600；ROU 资产 600,000 未确认/列报与 IFRS 16.53 披露仍 exception）
  11. `NPIL - Related party checklist 2025`（Aurora/KMP confirmations 已补；CJE-05 披露遗漏仍 exception）
  12. `NPIL - Tax reconciliation and compliance 2025`（tax return 2026-03-31 / notice of assessment 2026-04-20 / temporary difference schedule；ETR：draft 21.8% vs audited 26.9%；addressed）
  13. `NPIL - Intangible valuation and ownership 2025`（purchase agreement/valuation model/sensitivity 已补；IAS 38 摊销/披露仍 exception）
  14. `NPIL - External confirmations 2025`（5 大供应商 4 回复 + 1 替代程序；银行/贷款人确认；无律师函 K-09 仍 partial）
  15. `NPIL - Prepayments and operating expense support 2025`（prepaid insurance 180,000 + software 120,000；audit fee 85,000）
  16. `NPIL - Materiality and risk assessment 2025`（benchmark 比较、±10% 敏感性、11-risk matrix、气候相关考量 4 问 + 结论）
- 接入：`GET /api/engagements/{id}/supporting-workpapers`（别名 `/supporting`）；MCP `supporting_workpapers_get`（26 工具）；视图 **Supporting Workpapers**（第 18 视图，Assurance 组）；交付物 `Supporting_Workpapers.xlsx`（26 个交付物；18 sheets）；Review Pack §24。
- **证据链（v0.12.0）**：16 张 supporting WPs 全部挂 47 条 evidence（evidence id + 合成源文件 + 行定位 + 摘录 + SHA-256），写入 `evidence` 与 `supporting_evidence` 表；Reviewer 来源桶 `Supporting workpapers`（47）；UI 卡片与 Excel 每张 WP 显示 Evidence chain；每张 WP 增加 `prepared_by` / `reviewed_by` / `prepared_at` / `reviewed_at`（合成编制角色；复核留待 L4 人类合伙人）。
- **租赁口径（v0.12.0）**：非取消期限至 2037-12-31；年本金 USD 50,000 + 5.4% IBR 利息；2025 利息 35,100（2024: 40,500）计入财务费用；滚动 650,000 + 35,100 − 35,100 − 50,000 = 600,000；银行利息 = 150,000 − 35,100 = 114,900（7.66% × 1,500,000；2024: 7.75%）；未折现到期分析 810,600（within 1y 82,400 / 1–5y 302,600 / >5y 425,600）。
- **ETR 口径（v0.12.0）**：draft PBT 1,608,275 → 21.8%（350,000 / 1,608,275）；audited PBT 1,301,675 → 26.9%；current tax 350,000 按 2025 税表（taxable profit 1,750,000）不变，税务影响未在 draft 确认。
- **气候考量（v0.12.0）**：checklists R-01/R-04 增加气候相关问题与理由；`NPIL - Materiality and risk assessment 2025` 新增 4 问定性评估（法规、转型风险、物理风险、估计/披露影响）+ 结论：对合成实体不重大，若相关则入风险矩阵，否则记录理由（desk-based，未做情景分析/定量模型）。
- 有意保留：PBC-20 payroll ledger scope limitation（EX-06 / PBC-20 → RV-05）；无律师函（K-09 partial）；time budget 不做（S-09 not_applicable，AI-led）。

## 4G. Materiality 方法学（`app/engine.py` / `app/real_analytics.py` / `app/supporting_workpapers.py`）

- 按 ISA 320 / ISA 450 的一般框架，平台采用 overall / performance / clearly trivial 三层阈值，并以 benchmark × 百分比计算；Reviewer 独立重算（RV-02）、checklists S-01–S-04 与 WP-16 修订评估共同留痕与复核。
- 实现现状：合成路径固定 revenue 1%（180,000 / 135,000 / 9,000，CT 5%），支撑底稿含 benchmark 比较、±10% 敏感性、11-risk matrix 与气候定性评估；real shadow 从 trial balance 动态识别 revenue / PBT / total assets / net assets 候选（默认费率 1% / 5% / 1% / 2%，PM 75%、CT 5%），支持 settings 覆盖基准与费率。详见 [`docs/materiality-methodology.md`](materiality-methodology.md)。

## 4H. Tax 方法学（`app/fsli_procedures.py` / `app/fsli.py` / `app/supporting_workpapers.py` / `app/real_analytics.py`）

- 按 IAS 12 / IFRIC 23 与一般审计实践，平台把税务底稿分成四条主线：当期所得税计算（PBT → 永久性/暂时性调整 → 应税所得）、应交所得税滚动（期初 + 当期费用 − 已缴 ± 以前年度调整 = 期末）、递延所得税（资产负债表债务法：暂时性差异 × 适用税率）、税务调节与合规（ETR、申报表/评税通知、税务支付、争议与不确定税务事项）。
- 合成演示：WP-36 所得税费用 USD 350,000（draft ETR 21.8% / audited ETR 26.9%）、WP-42 递延所得税负债 USD 200,000（暂时性差异 USD 1,000,000 × 20%）、WP-43 应交所得税 USD 300,000（250,000 + 350,000 − 300,000）；Tax reconciliation and compliance 支撑底稿核对税表、评税通知与暂时性差异。
- 真实数据影子路径：`_tax_reconciliation` 以 PBT × statutory rate 对比实际税费用并计算 ETR；`_deferred_tax` 解析上传的 temporary differences，按税率计算 DTA/DTL、亏损结转与净额；税率可由 settings 显式提供或从文档候选推导（冲突不自动采用）。详见 [`docs/tax-methodology.md`](tax-methodology.md)。

## 4I. Real-data shadow 专用工作底稿（`app/real_analytics.py`）

- 除通用 FSLI 程序外，real-data shadow 会按上传表的表头签名自动识别并生成专用 schedule 工作底稿：
  - 房地产开发商 / 建筑合同：项目预算成本、已发生成本、完工程度、交易价格、已确认收入、开票、margin、over/under billing、超预算与亏损合同指标、expected contract asset/liability、**total contract loss indicator** 与 **remaining onerous provision proxy**（未折现剩余成本 − 剩余收入；输入不完整时记为 limitation）；
  - 生物资产（IAS 41）：数量、单位公允价值、公允价值、prior、变动、缺失估值标记与 count × unit fair value 一致性检查；**bearer plants 按 IAS 16 单独建底稿**（成本、累计折旧、账面价值、使用寿命、面积），不纳入 IAS 41 biological assets，只有生长其上的农产品属于 IAS 41；
  - 投资性房地产：估值、prior、租金收入、yield、估值模型、cap rate 与 income-capitalisation proxy 对比（差异超过 10% 标记）；
  - Client account reconciliation：bank balance 与 client ledger 差异，存在差异时 Exception noted；
  - Tax computation / Income tax reconciliation：上传税表解析、expected tax、actual tax、差异、ETR、递延税指标；
  - Indirect tax reconciliation：output/input tax、implied rate、tax payable/paid、与 trial balance 的间接税科目净额勾稽；
  - IFRS 15 合同资产/负债：transaction price、revenue recognised、billings、contract asset/liability、remaining performance obligation 与预期差额；
  - Group component reporting pack tracker：component materiality、reporting pack、component auditor、结构化的 pending/missing 异常；Notes/Conclusion 自由文本只作人工复核 limitation，不自动生成 exception flag；
  - Equity/reserves/dividends、Borrowings/covenants、Voucher testing exceptions 等专用底稿；
  - Investments/financial assets、Cash & fixed deposits、Inventory count/valuation、Payroll register（gross − tax − 已识别扣款如 EPF/KWSP/SOCSO/EIS/pension/insurance/advances = net、重复员工/共享银行账户；未映射的数值薪酬组成列记为 limitation）与 Tax provision roll-forward / tax status 专用底稿；
  - Provisions roll-forward、Related party transactions/balances、PPE movement/useful life/residual 专用底稿；
  - **Planning 与 Completion 始终分开**：Planning 侧专用底稿（Service organisation / ISA 402、Functional currency assessment、Override/revenue risk/unpredictable procedures tracker、Predecessor auditor and opening balances tracker）与 Completion 侧专用底稿（Clearance and technical query tracker、Release/RDIC/billing/annual report review tracker）采用独立命名、独立 stage 字段与独立工作底稿前缀，不合并为一个 pack；
  - 追加支持性底稿：Unrecorded liabilities and subsequent payments testing（Recorded 列使用受控词表：显式否定值才判为未记录异常；空白或无法识别的值记为 limitation）、Operating expenses by nature and variance analysis。
- 状态/审批类字段统一使用 `_status_kind` 受控词表（done / pending / negative / na / unknown / empty）：先识别整词与短语（如 Completed、Done、Completed - no exceptions、Noted、Approved by Nora、Received Nov 2026、N/A），再识别明确否定词与进行中状态；不使用裸子串匹配，无法识别的值进入 limitation（底稿为 Partial — limitation）而不是异常或默认通过。
- 部分 schedule 还提供确定性计算：project expected contract balances / total contract loss indicator / remaining onerous provision proxy、direction-aware net dollar-offset indicator（同向变动直接标记为无抵销；IFRS 9 不设固定 80%–125% 亮线，该比例仅作为指示性指标并保留 limitation）、share-based payment Black-Scholes fallback 与 units × fair value 检查、investment property income-capitalisation proxy、biological asset fair-value consistency、indirect tax implied rate 与 TB reconciliation、tax provision roll-forward 等；revenue transaction testing 的交付日/确认日先解析为日期再比较（支持 ISO、日/月/年、日 月 年、Excel 日期序列；无法解析时记为 limitation）。
- Service organisation 的 Opinion/Exceptions 与 Group component 的 Notes/Conclusion 自由文本不参与自动 Exception/Passed 判定，只显示并记录“需人工复核” limitation；底稿总体状态不得优于其包含的 Limitation 程序（任一程序为 Limitation 时总体为 Partial — limitation）。
- 日志快照以 DB 为唯一事实源（v2.8.4）：`db.append_audit_log` 在同一事务内把 audit_log artifact 标记 `refresh_pending=1`；`run_stage` 先提交 stage completed，再用临时文件 + fsync + `os.replace` 原子刷新 Audit_Log.json；刷新失败保留旧文件与 pending/error 状态；下载/zip 前先刷新（失败 503），已完成阶段重试修复 pending 快照；回滚事务不会把 stage.completed 写入文件。
- 复合状态与最终日志事务（v2.8.3）：`derive_overall_status` 按 canonical order（exception → open_challenge → pending_partner → difference → limitation）合并所有维度，不再枚举组合；`run_stage` 的 stage completed / engagement 状态 / `stage.completed` 审计日志 / `Audit_Log.json` 刷新在同一事务内提交，失败回滚并恢复 WP-20 快照；已完成 partner_pack 重试自动刷新审计日志快照。
- 结构化状态收口（v2.8.2）：WP-07 P&D ledger/prior/legend 步骤改为 Limitation/Partial 并修正文字；WP-20 最终刷新只统计真实 completed 阶段并在 partner_pack 失败时回滚快照（失败注入测试）；缺失 status 与 passed 时 fail closed 为 Unclassified/limitation；passed 由 state 派生作为单一事实源；`reviewer` / 导出 / UI fallback 改读 state/status；复合状态保留多维摘要（如 `Reviewed — differences explained; limitation noted`）。
- 原始证据不可变与结构化状态机（v2.8.1）：程序 `result` 原文绝不自动改写或追加结论；每个程序保存显式 `status` 与 canonical `state`（clean / exception / limitation / open_challenge / pending_partner / difference / not_applicable）；N/A 无 rationale 与未知状态记为 limitation；仅按结构化状态推导 `Passed` / plain `Reviewed` 总状态；WP-07 拆分 clean leaver 与 January 2026 payroll limitation 两条程序；WP-10 reviewer challenges 使用 `Open challenge` / `Limitation`；WP-11 PBC 程序使用 Passed / Difference noted / Limitation；WP-23 / WP-20 在最终阶段刷新动态计数。
- 底稿一致性与剩余缺口（v2.8.0）：底稿总体状态按程序结果推导（Exception 程序 → Exception noted；Partial 程序 → Partial — limitation）；`audit_wording` 对含 exception/outlier/adjustment 的 clean 结果不补 clean 收口，对已说明原因的 Partial 结果不重复补 limitation；修正 P&D 披露 clean/partial 文案及 WP-06/35/36/37/40/43 矛盾说明；新增 Entity-level controls assessment 表、WP-23 accounting policies consistency 程序、WP-24 statutory records / company secretarial confirmation 程序；验收测试覆盖状态一致性、P&D 矛盾句、Workpapers.xlsx Procedures 保留原列名与新增内容、Supporting_Workpapers.xlsx 新增表（全量 85/85）。
- 底稿内容缺口补齐（v2.7.1）：WP-17 记录 desk-based process walkthroughs and system notes（order-to-cash / procure-to-pay / fixed assets / payroll / financial reporting，关联 controls C-01..C-20 并带到 WP-12）；Independence supporting workpaper 增加 partner rotation / cooling-off 表（Engagement Partner 为 manual firm procedure limitation，Audit Manager 为 N/A 并记录理由）；File assembly supporting workpaper 增加 release / RDIC / billing / annual report review 表；WP-27 增加 ISA 720 annual report、directors' report and other information 程序（合成演示无独立 annual report，不适用）。只补内容缺口，不改变固定计数与现有列名。
- 底稿结论与程序结果措辞（v2.7.0，`app/audit_wording.py`）：统一以受控处置语收口 —— `No exception noted.` / `Difference noted.` / `Exception noted.` / `Limitation noted.` / `Exception noted; scope limitation noted.`；N/A 统一为 `N/A — rationale required`；应用内 `No exceptions noted.` 归一为 `No exception noted.`。仅规范化展示/导出文本，不改状态、金额、计数、证据或 ISA 700/705 报告原文。
- 这些底稿均为确定性 shadow-review 支持，保留明确的 limitation（审批、合同、估值报告、底层凭证与专业判断仍需人工完成），不构成审计意见，系统永不签字。

## 5. 独立 Reviewer（`app/reviewer.py`）

在 JE / Controls / PBC / Scorecard 之后运行，独立重算并校验：

1. **Evidence links verified** — 异常级 7/7 **且** 全量 135/135（`evidence_verification.all_records`）：按 filename 关联登记文档，重算 SHA-256 与摘录行；来源分布 Exceptions 7 / PBC 30 / Controls 20 / JE 31 / **Supporting workpapers 47** / Other 0；顶层 `all_ok = 异常级 && 全量`。
2. **Materiality recomputation** — 从 TB 重算，阈值一致。
3. **Financial statement articulation** — 10/10 勾稽检查通过（含 1 Jan 2024 期初平衡、2024 留存收益滚动与 2024 现金流闭合）。
4. **Balance sheet identity of misstatements** — 汇总错报恒等式成立。
5. **Opinion consistency** — 利润高估 306,600 > 180,000 → 草案必须 qualified。
6. **Payroll GL linkage** — **故意保持未通过**：GL 中没有薪资日记账，属于范围限制（PBC-20），留给合伙人跟进（RV-05）。
7. **Assurance desks recomputed** — PBC 30/20/10（9 条异常关联 + 1 条范围限制）、控制 15/5、JE 96/31/9 与各 desk 摘要一致。
8. **Risk coverage closed loop** — 11/11、3/8/0、88 条去重证据与 WP-14 一致。

**10 条 Reviewer notes**：

- Passed（4）：`RV-01` 证据完整性、`RV-02` materiality 重算、`RV-06` 报表勾稽、`RV-10` 风险覆盖率记分卡。
- Open（6）：`RV-03` 收入截止性、`RV-04` 虚构资产、`RV-05` 薪资范围限制（含 PBC-20）、`RV-07` 舞弊与关联方升级、`RV-08` 无效控制与进一步程序、`RV-09` JE 分析复核（31 命中 / 9 High）。

Reviewer 不会自动关闭 Open notes；它们进入 Partner Review Pack 与界面，由人类合伙人决定。

## 6. 《内控缺陷沟通函 / 管理建议书》草案

- 由 `reporting.build_management_letter` 生成：**永远是草案**，`status = "DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION"`、`draft_only = true`，不改变审计意见、不代合伙人签字。
- 内容：收件人（审计委员会与管理层）、主题、引言；5 项控制缺陷（C-03/C-07/C-12/C-14/C-16，含缺陷、进一步程序、关联异常、建议）；10 项 PBC 差异（含 1 项范围限制 PBC-20 → RV-05）；JE 观察（31 命中、9 High）；风险覆盖摘要（11/11、8 deficiency、coverage gaps 0）；7 条建议；16 项管理层回复表（`management_response` / `owner` / `due_date` 全部留空）；Internal Follow-up for the Engagement Team（DRAFT，承接从审计报告移除的两条内部待办）；草稿签署栏与合成数据边界声明。
- 输出：`Management_Letter_Draft.docx/.pdf`，并纳入 Partner Review Pack（网页与 DOCX/PDF）。

## 7. 证据链、日志与 L4 决策门

- 文档登记：48 个合成文件写入 `documents`（含 SHA-256）；证据记录指向 dataset + locator + 摘录 + `document_sha256`。
- Reviewer 重读 `data/engagements/<id>/synthetic/` 下源文件并重算磁盘 SHA-256（与登记 `documents.sha256` 对比）；篡改 `documents.sha256` 或磁盘源文件（覆盖/改写）都会使证据校验失败（异常级下降、`all_ok=false`、`RV-01` 转 Open）。
- 审计日志哈希链：每条含 `prev_hash` 与 `hash = SHA-256(prev_hash | ts | actor | action | details)`，首条 `GENESIS`；`verify_audit_log` 可从任意断裂点检测。合成演示 engagement 共 26 条，有效。
- 合伙人决定（L4）：只有存在 Review Pack 后才允许 `approved` / `returned` / `rejected`；写入 `partner_decisions` 与哈希链日志并刷新 `Audit_Log.json`。系统没有「签字」或「出具报告」接口。

## 8. 已知边界（诚实声明）

- 所有数据、控制、PBC、JE 均为确定性合成，不代表真实审计证据。
- 抽样与测试程序为演示级规则，不覆盖完整 ISA 要求（见 `isa-mapping.md`）。
- 流水线不调用在线大模型；不提供真实函证、外部数据、税务或法律判断。
- 未实现 L5 自动签字，且按产品边界永不实现。
