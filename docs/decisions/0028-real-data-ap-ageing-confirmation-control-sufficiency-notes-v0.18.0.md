# ADR 0028 — 真实数据自动化第四批：AP ageing、函证控制列 / 替代程序、数据充分性指标与客户请求函、附注扩充（v0.18.0）

- 日期：2026-12-30
- 状态：Accepted
- 背景：v0.17.0（ADR 0027）完成后，用户追问"平台是否会列明欠缺的 supporting documents、生成给客户的 request list，以及如何判断客户给的够不够、是否需要 disclaim opinion"，随后要求"继续自动化"。本 ADR 在 `app/real_analytics.py`（engine_version 6）、`app/entry.py`、`app/server.py`、`web/real.js` 落地四项：（1）AP ageing / 供应商清单数据集；（2）函证控制列（发出 / 到期 / 回复日期、逾期、替代程序）；（3）**数据充分性（shadow）指标 + ISA 705 提示**与**客户请求函 DOCX**；（4）附注扩充。全部维持既有边界：本地、确定性、无外部 AI / 无 OCR、不是审计意见、不签字。

## 决定与落地

1. **AP ageing 数据集（`ap_aging`）**
   - `entry.DATASET_LABELS["ap_aging"] = "AP ageing / supplier listing"`；模板包新增 `AP_ageing_template.csv`（`supplier,supplier_id,invoice_date,amount,ageing_bucket`）。
   - 识别：`entry._analyze_table` 与 `real_analytics._detect_dataset` 的关键词 `ap_aging / ap_ageing / ap_age / ap ageing / ap aging / payable / creditor / purchase ledger / supplier listing / supplier statement`，**排在 ar_aging 之前**（否则 "AP_ageing" 会被 AR 的 "ageing" 抢先命中）；`_detect_dataset` 表头形状：无借贷列、含 supplier / creditor / vendor + amount / balance / outstanding、且无 customer / debtor / receivable。
   - `_analyze_supporting_datasets`：`ap_aging` 的 amount / outstanding / balance / total / value 列求和（跳过 total 行）对比 TB `Trade and other payables`；差异照旧生成 `SUP` candidate / risk。
   - `_parse_confirmation_replies`：构建 AP ageing 客户→金额 lookup（`supplier / creditor / vendor / counterparty / name`），AP 回函按交易对手匹配 AP ageing（`matched_to = "AP ageing listing"`），book 列优先，否则 TB 汇总回函（仅 name 含 total / trade payable(s) / trade and other payable(s) 才视为汇总；不再把任意含 "supplier" 的供应商名视为汇总）。
   - `_map_evidence`：dataset `ar_aging` → Trade and other receivables；`ap_aging` → Trade and other payables（避免 "ageing" 关键词把 AP ageing 误映射到应收）。
   - 数据请求：`PBC-R06`（Purchase ledger / trade payables ageing）dataset 设为 `ap_aging`；`_build_data_requests` 增加"结构化文件已识别为其他 dataset 时不再按松散关键词命中"规则（例如 AP ageing 文件不会因含 "ageing" 而把 R05 应收 ageing 标为已收到）。
   - 附注：Trade and other payables 的 detail 追加 `AP ageing listing ... vs trial balance ...: Agrees/Difference.`。

2. **函证控制列与替代程序（`_parse_confirmation_replies`）**
   - 新增可选列：sent date（sent_date / date sent / issued_date / request_date）、reply due date（due_date / reply due / response due）、reply date（reply_date / date replied / response_date / received_date / reply received）、method（method / channel / delivery）、alternative procedures（alternative / alt procedure / subsequent procedure / follow up）。状态列排除这些日期/程序列。
   - 每行新增 `sent_date / due_date / reply_date / days_to_reply / replied_late / method / alternative_procedures`。
   - 新状态 `Alternative procedures`：当替代程序列有文字或 state 文本含 "alternative" 且没有 confirmed 金额 / difference 数值时；不计入 No reply（即 no reply 只统计既无回复也无替代程序的回函），notes 记录替代程序文字。No reply 计数、风险与复核 next_steps 相应更准确：有替代程序的不再触发 "External confirmations without a reply" 风险与 "Perform alternative procedures..." 步骤，而新增 `Review the alternative procedures performed for confirmations without a reply...` 步骤。
   - `confirmations` 新增 `alternative` 计数与 `control = {sent_dates, reply_dates, due_dates, late_replies, alternative_procedures, no_reply_outstanding}`；review check detail 与 summary line 仅在 alternative > 0 时追加 `... alternative procedure(s)`（v0.17 无替代程序场景文本不变）。summary 新增 `confirmations_alternative`、`confirmations_late_replies`。

3. **数据充分性（shadow）指标与 ISA 705 提示（`_build_sufficiency`）**
   - 由 TB / GL / tie-out / 报表勾稽 / 比较期 / 15 项数据请求（Required vs Recommended）/ 证据覆盖 / supporting datasets / confirmations / MA / materiality 推导 `limitations = [{severity: Significant|Moderate|Minor, area, finding, implication}]`。
   - 规则摘要：无可用 TB 或 TB 不平衡 → Significant；无 GL、TB-GL 差异、报表勾稽未全过、Required 项（除已描述者）未收到、证据覆盖 < 34% 或为 0、supporting datasets 有差异、回函差异 / 例外、MA 差异 → Moderate；无比较期、证据覆盖 34%–<100%、无任何 supporting dataset、无回函表、回函无回复 / 未匹配、无 MA → Minor。
   - `level`：有 Significant → "Significant limitations"；否则有 Moderate → "Limitations noted"；否则 "Sufficient for shadow analytics"。
   - `isa705_hint`（仅提示、非结论）：无 TB → 说明法定审计下无法取得会计记录通常会考虑 disclaimer（ISA 705）；有 TB 但无 GL → 说明法定审计会评估缺失的 ledger 证据是否 material and pervasive（material but not pervasive → qualified；material and pervasive → disclaimer）；有其它 Moderate → 说明法定审计会评估其对意见的影响；无 → 无重大限制但专业判断仍需。明确"No opinion is expressed here"。
   - 输出 `{available, level, significant, moderate, minor, limitations, required_received/total, recommended_received/total, open_required, open_recommended, isa705_hint, note}`（note 声明不是审计意见、不是 scope limitation 结论、不替代专业判断、系统永不签字）；`summary` 新增 `sufficiency_level / sufficiency_significant / sufficiency_moderate / sufficiency_minor`；result 新增 `sufficiency`。
   - `_sheets` 新增 **Sufficiency** sheet（位于 Review & Report 之后、Cash Flow 之前）：指标、计数、要求项 / 推荐项收到数、ISA 705 提示、limitations 表（Severity / Area / Finding / Possible implication）、open required / open recommended 列表；Summary sheet 增加两行 → 工作簿 **22 sheets**。
   - memo §8 增加 `Data sufficiency (shadow indicator): ...` 段落 + limitations 表（前 15 条），并提示可从 Data Requests 生成客户请求函。

4. **客户请求函（`request_letter_docx` + `GET /api/entry/engagements/{id}/request-letter.docx`）**
   - 依据 `data_requests` 生成 DOCX："Client Request Letter - Outstanding Information"，顶部 `DRAFT - SYSTEM-GENERATED - NOT SIGNED - NOT AN AUDIT OPINION`；收件人（客户财务团队）、发件人（engagement team draft）、engagement 信息、日期；说明文字（shadow-review analytics；不是审计意见、不是法定要求、不签字）；Outstanding items 表（Ref / Item / Priority / Why needed，仅未收到项）；Items already recognised in the uploaded files 表（Ref / Item / Matched files）；Data sufficiency at the date of this letter（level、significant/moderate/minor、isa705_hint）；How to use this letter（本地生成、未发送给任何人、请自行用邮件发送；上传客户回复后清单与指标自动更新）；底部 `DRAFT - NOT SIGNED - NOT AN AUDIT OPINION - SYSTEM-GENERATED REQUEST LIST`。
   - `server.py`：新增 `GET /api/entry/engagements/(\d+)/request-letter.docx`（与 memo 相同：读取缓存/计算 result，返回 `Client_Request_Letter_Outstanding_Items.docx`，no-store）。
   - **平台不发送任何邮件或消息**（local-only、不联网）；请求函只是本地生成的草稿文件，由人审阅后自行发送。

5. **附注扩充（`_build_notes`）**
   - 新增 `Retained earnings`（需比较期）：At beginning of year（= 比较期留存收益 + 比较期利润）、Profit for the year（本期 / 比较期）、Dividends paid（由留存收益滚动与现金流量表反推，注明可能含其他储备变动）、At end of year（= 本期留存收益 + 本期利润）。
   - 新增 `Operating expenses`：Operating expenses 与 Depreciation and amortisation 本期 / 比较期；有 payroll 数据集时 detail 注明 `Payroll register total ... (information only...)`。
   - Cash and cash equivalents 注：有现金流量表时追加 `Net cash from operating activities / Net cash used in investing activities / Net cash from/(used in) financing activities / Net increase/(decrease) in cash and cash equivalents`（detail = derived cash flow statement）并把 text 说明为间接法推导。
   - 回函摘要在附注中按类型分开：Trade and other receivables 只显示 AR 回函 `External confirmation replies (AR): x agree, y difference(s), z no reply[, a alternative procedure(s)].`；Trade and other payables 显示 AP 回函（并附 AP ageing detail）。没有对应类型回函时为空。
   - 有比较期的场景附注 15 条（Basis、PPE、Share capital、Retained earnings、Borrowings、[Lease liabilities]、Trade and other receivables、Inventories、Cash and cash equivalents、Trade and other payables、Accruals、Revenue、Cost of sales、Operating expenses、Finance costs、Income tax expense）；单期 14 条（无 Retained earnings）。

6. **UI（`web/real.js`）与入口（`entry.py`）**
   - `renderRequests`：在清单上方渲染 **Data sufficiency & scope-limitation indicators** 面板（level pill、required / recommended 收到数、limitations 表、ISA 705 hint、note）与 **Download client request letter (.docx)** 按钮（提示本地生成、不自动发送）。
   - External confirmations 面板：新增 Sent / Replied / Late / Alternative procedures 列与 Control 摘要行（sent / reply / due dates、late replies、alternative procedures、no reply outstanding）。
   - Overview：新增 `Data sufficiency` chip（level + significant / moderate 计数）。
   - `entry.py`：AP ageing 模板与数据集名、validate recognised 列表；`Confirmation_replies_template.csv` 更新为含 sent_date / reply_due_date / reply_date / alternative_procedures 列。

## 明确不做 / 仍保留的限制

- 不是审计意见、不是法定审计档案、不签字；`markers` 不变；L4 人类合伙人门保持开放。
- **平台不发送邮件 / 不联系客户**：请求函只是本地生成的 DOCX 草稿；清单只反映"已上传 / 已识别"与"未上传 / 未识别"，不代表客户实际没有该文件；不是 PBC 对账。
- 数据充分性指标是确定性 shadow 检查 + ISA 705 的**提示文字**，不是 scope limitation 结论，也不替代专业判断；真实数据路径仍不出具任何意见（包括 disclaimer）。
- 回函控制列依赖上传表格中的日期与替代程序文字；自由文本回函仍不解析；函证发出 / 回复过程本身不跟踪（只从表格列读取）。
- AP ageing 仅做合计 vs TB 应付 caption 与按供应商匹配回函，不做账龄分析 / 采购截止 / 完整性测试。
- 附注仍为有限草稿（无会计政策、判断与估计、分部、关联方、金融工具风险、租赁到期、递延税、或有事项、期后事项等）；Retained earnings 的股利为滚动反推，可能含其他储备变动。
- 仍无合并、多币种折算、法域本地化、XBRL、OCR、语义证据理解；合成 demo #10 口径与产物不变。

## 验证

- unittest 39/39 OK（断言并入 `test_07`，不新增 test 方法）：
  - **Ledger & Confirmation Ltd**（v0.17 场景更新）：notes 15 条（含 N-04 Retained earnings：opening 20,000 / profit 70,000 / dividends 0 / closing 90,000；N-13 Operating expenses：60,000/55,000 与 10,000/8,000；Cash 注含 CFO 77,000、CFI −20,000、CFF −2,000、net 55,000；Receivables detail 含 `External confirmation replies (AR): 1 agree, 1 difference(s), 1 no reply.` 且不含 AP）；sufficiency = Limitations noted / 0 significant / 3 moderate（GL、evidence、confirmation difference）/ 2 minor（confirmation no reply、MA），required 1/2、recommended 2/13，isa705_hint 含 qualified opinion 与 disclaimer of opinion；request-letter.docx 200、含 PBC-R02 / PBC-R03 / General ledger / Management accounts / Limitations noted / DRAFT - SYSTEM-GENERATED... / "not been sent to anyone" / PBC-R04 与 AR_aging 在已收到表，不含 "SIGNED BY"；22 sheets（含 Sufficiency，位于 Review & Report 之后）；Confirmations sheet 新表头 17 列 + Control 行；memo 含 N-04 / N-15 / Data sufficiency (shadow indicator): Limitations noted / client request letter。
  - **Workbook Pack Ltd**（v0.16 场景更新）：notes 15 条、summary notes_count 15；sufficiency = Limitations noted / 0 / 2 / 1（GL tie-out differences、evidence；confirmations），required 2/2、recommended 4/13。
  - **AP & Control Ltd**（新场景：TB + `AP_ageing_2025.csv`（Alpha 15,000 + Beta 24,000 = 39,000 vs TB 40,000）+ `AP_confirmation_replies_2025.csv`（含 sent_date / reply_due_date / reply_date / alternative_procedures 列））：AP ageing dataset = ap_aging（label "AP ageing / supplier listing"）；confirmations total 3 / agrees 1 / differences 1 / alternative 1 / no_reply 0 / compared 2 / by_type {ap: 3}；control = {sent_dates 3, reply_dates 2, due_dates 3, late_replies 1, alternative_procedures 1, no_reply_outstanding 0}；Alpha Agrees（15,000 vs AP ageing 15,000；sent 11-15 / reply 11-28 / due 11-30 / 13 days / not late）；Beta Difference −1,000（23,000 vs 24,000；reply 12-10 / 25 days / late）；Gamma → Alternative procedures（无金额；note 含替代程序文字）；candidates：SUP ap_aging Medium 1,000（"39,000.00 vs TB caption Trade and other payables 40,000.00"）与 CONF Medium 1,000（"Confirmation difference - Supplier Beta"，"23,000.00 vs 24,000.00 per AP ageing listing"）；risks 有 External confirmation differences、**没有** External confirmations without a reply；review 11 项，confirmation check False（detail 含 `1 alternative procedure(s).`）、supporting check False（0/1），next_steps 含 investigate 与 review alternative、不含 "Perform alternative procedures for the external confirmations"；summary line 含 `; 1 alternative procedure(s).`；supporting ap_aging computed 39,000 vs tb 40,000 Difference（caption Trade and other payables）；docs 映射 AP ageing / AP confirmation → Trade and other payables；data requests received = {PBC-R01, PBC-R06}（AP ageing 不再误标 R05）；notes 14 条（无 Retained earnings），Payables detail = `AP ageing listing 39,000.00 vs trial balance 40,000.00: Difference. External confirmation replies (AP): 1 agree, 1 difference(s), 0 no reply, 1 alternative procedure(s).`，Receivables / Cash detail 为空，Cash 注无 CF 行；sufficiency = Limitations noted / 0 / 4 / 2（GL、evidence、supporting datasets、confirmation difference；comparative、MA），required 1/2、recommended 1/13，open_required [PBC-R02]；request-letter 含 PBC-R02 / PBC-R03 / PBC-R15 / "This letter was generated locally by the platform and has not been sent to anyone"。
- `ast.parse`、`node --check web/real.js web/home.js web/app.js` 通过；CJK / BOM 扫描零命中。
- 版本 0.18.0 / `AAF/0.18`；live 冒烟（含 AP ageing / 确认函控制列 / request-letter / sufficiency / 22 sheets）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
