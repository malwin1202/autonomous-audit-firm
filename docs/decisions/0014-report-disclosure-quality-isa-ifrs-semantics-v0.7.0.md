# ADR 0014 — Report, disclosure and ISA/IFRS semantics (v0.7.0)

> **Note (round 2 follow-up, ADR 0015):** the IFRS counts in §4 and the treatment of the payroll matter in §1 are superseded by **ADR 0015** — current result: 9 compliant / 7 primary exceptions / 1 consequential IAS 1.16 / 1 enhancement; IAS 19 is compliant with a scope limitation; EX-06 is a possible misstatement (not quantified, not in the aggregate, not in the Basis); EX-05 is classified Below performance materiality — accumulated.

- **日期**：2026-12-29
- **状态**：Accepted
- **基线**：`main` @ `91b2a77`（v0.6.0）；本 ADR 对应 `tasks/review_ticket_2026-12-29_isa_ifrs.md` 的 P0 / P1 / P2 处理。
- **底线**：不改已复核的勾稽/汇总错报/重要性/审计调整金额；保留所有 `DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION` 与边界声明；系统 English-only；不新增依赖（仍只有 `python-docx`）。

## 背景

Reviewer 按专业审阅标准指出：审计报告的意见/范围限制/责任段/Basis/Other Matters 措辞与 ISA 700/705 不符；管理层草案财报附注混入审计注记且 Note 11 与 EX-07 矛盾；ISA「applied」把模拟写成执行；IFRS 目录不完整且 `partial` 语义不诚实；英国法环境写死；对外文案有零 coverage gaps 与「顶级工作底稿深度」等自夸兼误导表述。国际定位：IFRS Accounting Standards（IASB）+ ISAs + IESBA，不做 MFRS/MYR 本地化，但代码必须法域中立。

## 决定

### 1. 审计报告（ISA 700 / 705）

- `reporting._opinion_wording()` 是确定性分支函数，输入 `qualified` / `scope_material` / `scope_pervasive`：
  - 当前 payroll scope limitation（USD 12,000 gross / USD 9,600 net，低于 overall materiality USD 180,000）判定为 **not material and not pervasive** → **不修改意见**；basis 用完整「sufficient and appropriate to provide a basis for our qualified opinion」，**绝不出现 "sufficient and appropriate … except for"**；scope 判断、金额与 ISA 705 结论写入 `draft_opinion["scope_limitation"]`、WP-19 程序与 Review Pack §2。
  - 若 scope material/not pervasive → qualified（"possible effects"）；materal & pervasive → disclaimer（"we do not express an opinion"）；两者都有单元测试（`test_23`），当前 engagement 只触发错报 qualified 分支。
- **Basis for Qualified Opinion** 改为叙述式：事实 + 金额 + 受影响项目 + 为何重要；不含 `Dr `/`Cr `/`CJE-`/`RJE-`/`WP-`/`NPIL - `；IFRS 段只写准则代码与 "see the IFRS compliance workpaper"。内部调整分录保留在 Workpapers.xlsx / Review Pack 内部章节。
- **KAM 表**保留（3 行：revenue recognition and cut-off / existence and valuation of PPE additions / completeness of related party disclosures）；`response` 只写程序，不写底稿名。
- **Other Matters 删除**：两条内部待办移到 `Management_Letter_Draft` 的 "Internal Follow-up for the Engagement Team (DRAFT)" 与内部 Reviewer notes；报告不再出现 "Other Matters" 标题。
- **责任段**：`Responsibilities of Management and Those Charged with Governance` + `Auditor's Responsibilities for the Audit of the Financial Statements`（ISA 700 要素：reasonable assurance 与固有限制、professional scepticism、fraud、internal control、accounting policies、accounting estimates、going concern、overall presentation、communication with those charged with governance、independence、engagement partner responsibility）；系统非人边界保留在末段 footnote。
- **日期**：报告与意见内日期格式化为 `31 December 2025`；签名区加 `Date of auditor's report` 占位并注明不得早于 `18 February 2026`（董事会批准日）；无 material uncertainty 时不在报告中单列 Going Concern 段（并入标准责任措辞，内部 Review Pack 保留判断）。
- **定性重要性**：basis 说明低于 performance materiality 的单项（payroll USD 12,000、related party USD 60,000）因合计超过 overall materiality 及定性显著性而纳入 basis。

### 2. 管理层草案财务报表与 Audit Annotations 分离

- `Financial_Statements.xlsx` 的 Notes 改为 **19 条纯管理层口径**（无 audit/synthetic/workpaper/adjustment/not a substitute 等字样；无 `Audit annotation` 列）。新增 Read Me 边界页（`DRAFT — SYNTHETIC DEMONSTRATION — NOT FOR DISTRIBUTION`）。
- **Note 14（Related party transactions）**只写 KMP 薪酬 USD 420,000；不写 Aurora / 60,000 → EX-07「未披露」成立。Aurora 60,000 与建议披露留在 `Audit_Annotations.xlsx`、`Workpapers.xlsx`（Exceptions / WP-08）与管理建议书。
- **新增交付物 `Audit_Annotations.xlsx`**（Summary / Unadjusted Misstatements / Note Annotations），交付物 **20 → 21**。导出物沿用既有 sanitizer：`EX-xx` 显示为 `CJE-01..05` / `RJE-01..02`（EX-07 → CJE-05），数据/API 内部仍用 EX-01..EX-07；IFRS checklist 仍把 IAS 24 标为 exception。
- **2024 比较列**：Cash Flows 增加 2024 列（期末现金 2,300,000 = 2024 BS 现金）；Changes in Equity 增加 2024 段（1 Jan 2024 → 31 Dec 2024），2025 段保留。1 Jan 2024 期初余额源数据不存在，使用并在 **Note 19** 明示的假设：cash 1,780,000；AR 3,200,000；inventories 1,600,000；prepayments 300,000；PPE net 2,980,000；payables 1,800,000；accruals 600,000；current tax payable 230,000；borrowings 2,100,000；lease liabilities 750,000；2024 capex 500,000；2024 tax paid 300,000；no dividends / no OCI。期初 BS 平衡、2024 CF 闭合、2024 RE 滚动均通过；勾稽检查 **7 → 10**。
- 附注补最低披露：Material accounting policies（Note 2）、Significant judgements/estimates（Note 3）、IAS 16 折旧年限 5–10 年（Note 5）、IAS 12.81 税负调节（20% statutory rate；2025: 321,655 + 28,345 = 350,000；2024: 308,000 + 12,000 = 320,000）（Note 12）、IFRS 7 分类/信用风险/到期/1% 利率敏感性（Notes 10/15）、IFRS 16 租赁（Note 16）。
- 2025 年所有原数字不变（TB/报表/勾稽/汇总错报/重要性）。

### 3. ISA 执行口径

- `ISA_CATALOG` 去掉单一 `status`；`EXECUTION_BY_CODE` 为每个准则定义 `execution`；`mapping = mapped`（全部 39 项）。
- `execution` 取值：`performed`（合成数据上执行的确定性程序）/ `simulated`（合成数据行代替外部/人工交互）/ `considered`（仅记录考虑结论）/ `partial`（部分执行，有 limitation）/ `not_performed` / `not_applicable`。
- 当前结果：**39 mapped · 0 unmapped；13 performed · 14 simulated · 1 considered（ISA 706）· 5 partial（ISA 250、501、510、540、570）· 0 not performed · 6 N/A**；applicable 33 / addressed 33；`executed_rate 0.3939`。`0 coverage gaps` 改为 `0 unmapped`。
- `GET /methodology`、`overview.stats`、`ISA_Compliance_Matrix.xlsx`、页面只展示 execution 的诚实值；不再用 `applied` 表示模拟执行；`isa_compliance` 字段改为 "ISA references mapped; procedures performed or simulated as stated in the programme"。

### 4. IFRS 目录与语义

- `IFRS_CATALOG` 从 35 项扩到 **61 项**：41 项准则（补 IFRS 6/8/14/19、IAS 26/29）+ 20 项解释公告（IFRIC 1/2/5/6/7/10/12/14/16/17/19/20/21/22/23；SIC 7/10/25/29/32）；每项含 `effective_date`；IFRS 18 生效日 `2027-01-01`（最早适用期间 2027，2026 为比较期）；IFRS 19 生效日 2027-01-01 但本实体不适用/未选择。
- 状态语义：`compliant` / `exception — mandatory requirement not met` / `enhancement — best-practice improvement` / `not_applicable` / `not_yet_effective`；移除 `partial` / `applied`（IFRS 名单）。
- 当前结果：total 61；in scope 18 = **8 compliant**（IAS 7、8、10、12、23、32、37、IFRS 7）+ **9 exception**（IAS 1、IAS 2、IAS 16、IAS 19、IAS 24、IAS 38、IFRS 9、IFRS 15、IFRS 16；覆盖 EX-01..EX-07）+ **1 enhancement**（IAS 36）；42 N/A；1 NYE；0 unmapped。结论仍为 not yet in full compliance，不是合规认证。

### 5. 法域中立

- `engagements` 新增 `jurisdiction` 列（迁移 + 回填），默认 `International — IFRS Accounting Standards as issued by the IASB, International Standards on Auditing (ISAs) and the IESBA Code of Ethics`。
- 移除 `synthetic.py` / `isa.py` / `programme.py` 中写死的英国法环境（Companies Act 2006、UK-adopted、PAYE、Bribery Act 2010、UK GDPR 等）；`regulatory_correspondence.txt` 改为 jurisdiction profile 表述；ISA 250 保持 `partial`，limitation = jurisdiction profile scope。

### 6. 文档与边界

- README / AGENTS / docs(product / architecture / audit-methodology / isa-mapping) / memory 更新为 v0.7.0 口径；删除零 coverage gaps 与「顶级工作底稿深度」等自夸/误导表述；定位统一为 **ISA-mapped synthetic demonstration — not an audit opinion, not a compliance certification**；首页加边界横幅；ISA/IFRS 导出物顶部加 "Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate."
- 版本 **0.7.0**（`app/__init__.py`、`server.py`、`mcp_server.py`、`service.py`、`/api/health`；Server 头 `AAF/0.7`）。
- 测试 **35 → 38**（新增 `test_23` 报告措辞与 ISA 705 分支、`test_24` 干净附注/2024 比较/审计注记分册、`test_25` ISA execution/IFRS 61 项/法域中立）。

## 未变 / 仍然诚实

- 数字未改：revenue 18,000,000；profit 1,258,275；total assets 12,408,275；audited retained earnings 4,863,675 与 WP-19 306,600 的关系不变；汇总错报 306,600 / 101,600 / 205,000；materiality 180,000 / 135,000 / 9,000。
- 系统不签字、不出具报告；真实上传数据只做 intake 登记/校验（M5 未做）。
- 2024 比较现金流/权益的 1 Jan 2024 期初为显式假设（Note 19），不是源数据。
- ISA/IFRS 的"执行"仍是对合成数据的确定性演示，不构成真实审计证据。
