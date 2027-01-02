# ADR 0027 — 真实数据自动化第三批：函证回函解析匹配 + 有限自动附注草稿（v0.17.0）

- 日期：2026-12-30
- 状态：Accepted
- 背景：v0.16.0（ADR 0026）之后，上一轮列出的 1→3 已完成；用户要求"继续做，不要停"，推进剩余两项可在现有约束内可靠落地的部分：（4）函证回函解析匹配（客户名 + 金额 + 差异 → 候选）；（5）有限自动附注草稿（仅由上传数据可推导的附注，明确标注 draft）。本 ADR 在 `app/real_analytics.py`（engine_version 5）与 `app/entry.py` 落地。

## 决定与落地

1. **函证回函数据集（`confirmation`）**
   - `entry.DATASET_LABELS` 增加 `"confirmation": "External confirmation replies"`；模板包新增 `Confirmation_replies_template.csv`（`confirmation_type,counterparty,confirmed_amount,book_amount,response`）。
   - `entry._analyze_table`：文件名含 `confirmation` / `confirm_reply` / `confirm reply` 优先识别为 `confirmation`（在 ar_aging / bank_statement 等之前）；表头同时含 `confirm` 与 amount / balance / response / status / replied / reply / result 之一时也识别为 `confirmation`。
   - `real_analytics._detect_dataset`：在第 1 步（命名辅助数据集）之前检查 confirmation 关键词（`bank confirmation` / `AR confirmation` 归 confirmation 而非 bank_statement / ar_aging）；表头形状规则同样优先。validate 对已识别数据集给出 "recognised as External confirmation replies — compared with the trial balance-derived figures during analytics where a comparison is defined."。
   - `_map_evidence`：`dataset == "confirmation"` 的表按 `_confirmation_type(filename, dataset)` 映射到 FS 组（bank → Cash and cash equivalents；ar → Trade and other receivables；ap → Trade and other payables），使应收/现金底稿的 `evidence_files` 自动包含回函汇总表。

2. **回函解析与匹配（`_confirmation_type` + `_parse_confirmation_replies`）**
   - `_confirmation_type(*texts)`：含 `bank` → bank；含独立词 `ar` 或 receivable / debtor / customer / sales ledger → ar；含独立词 `ap` 或 payable / creditor / supplier / vendor / purchase ledger → ap；否则 other。
   - `_parse_confirmation_replies(tables, statements, supporting, documents, mat)`：
     - 从 `ar_aging` 表构建客户名（小写、空白规范）→ 金额的 lookup（跳过空行与 total 行）；bank statement 的 `computed_total` 作为银行期末余额；TB 中 Cash and cash equivalents / Trade and other receivables / Trade and other payables 作为兜底（仅用于 name 含 total / trade receivable(s) / trade payable(s) / supplier 的汇总性回函）。
     - 对每个 `confirmation` 表：数值列比例 ≥ 50% 的列为候选数值列。列识别：`type`（type / confirmation type / category / conf type）、`name`（counterparty / customer / supplier / vendor / debtor / creditor / respondent / bank name / party / account name / name，缺省用第一个非数值列）、`confirmed`（含 confirmed / confirmation amount / confirmation balance / per confirmation / reply amount / response amount；否则数值列中排除 book / ledger / ageing / outstanding / differ / variance 后含 amount / balance / value 的第一个）、`book`（per books / book amount / book balance / book value / ledger / carrying / ageing / aging / outstanding / recorded / our balance，排除 confirmed / differ / variance / response / status / date / age）、`difference`（differ / variance / discrepanc）、`status`（status / response / replied / reply / result / outcome / remark / comment / agree）。
     - 每行：`name`、`confirmed`、`book_val`、`diff_col_val`、`status_txt`；类型优先 type 列，其次文件名 / sheet，再其次 counterparty。
       - bank：book 缺失时用银行流水期末余额（matched_to = "Bank statement closing balance"），否则 TB cash（matched_to = "Cash and cash equivalents per trial balance"）；
       - ar：按 counterparty 在 AR ageing lookup 中查找（精确匹配，否则子串匹配）；找到时 book 缺失则取该客户余额（matched_to = "AR ageing listing"）；若无 ageing 但有 book 列 → "book amount column"；若均无且 name 为汇总项 → TB 应收（"Trade and other receivables per trial balance"）；
       - ap：book 列 → "book amount column"；否则 name 为汇总项（total / trade payable / supplier）→ TB 应付（"Trade and other payables per trial balance"）。
     - `diff = confirmed − book`（两者都有）；若只有 difference 列则用该值并注明；分类：
       - `No reply`：status 文本含 no reply / not replied / no response / not received / pending / unanswered / outstanding / nil reply，且没有 confirmed 与 difference 数值；
       - `Difference`：有 diff 且 |diff| > 0.01；`Exception`：diff ≈ 0 但 status 文本含 differ / exception / discrepanc / not agree / disagree / mismatch / error，或无数值时文本含这些词；`Agrees`：diff ≈ 0 且无 exception 词，或无数值时文本含 agree / confirmed / match / clean / ok / no exception（注明 "Reply text indicates agreement; no amounts were provided."）；
       - `Unmatched`：有 confirmed 金额但无任何 book 基准（注明）；其余 `Information only`。
     - 输出 `{available, files, replies[{type, counterparty, confirmed_amount, book_amount, difference, status, response_text, matched_to, file, sheet, line, note}], total, agrees, differences, exceptions, no_reply, unmatched, information_only, by_type, compared, documents[...], note}`；`documents` 为文件名含 `confirm` 的 evidence 文档，注明"已文本抽取、不从自由文本解析金额；如需自动匹配请上传汇总表"。
   - `compute_analytics`：在 supporting 之后计算 `confirmations` 与 `notes`；candidates 在 MA-TB / SUP 之后追加 `rule = "CONF"`（status 为 Difference 或 Exception）：title `Confirmation difference - {counterparty}` / `Confirmation exception - {counterparty}`；amount = |difference|（Exception 无金额时 0）；severity：|diff| ≥ performance materiality → High 否则 Medium；rationale 写明 confirmed vs book/ageing、matched_to 与 difference（无金额时写 response_text）；source_file = 回函文件；locator `confirmation reply: {counterparty} ({type})`；refs 继续顺延编号。
   - 风险：`_build_risks(..., confirmations=...)` 新增 "External confirmation differences"（Higher / Error / Open，当 differences + exceptions > 0）与 "External confirmations without a reply"（Normal / Error / Open，当 no_reply > 0）。
   - 复核：`_build_review(..., confirmations=...)` 当 total > 0 时新增 check "External confirmation replies agree to the accounting records"（passed：differences + exceptions + unmatched = 0 且 agrees + information_only > 0；detail `"{agrees} of {total} replies agree; {differences} difference(s); {exceptions} exception(s); {no_reply} no reply; {unmatched} unmatched."`）；next_steps 增加差异调查 / 无回函替代程序 / 未匹配回函处理；summary_lines 增加 `"External confirmations: {total} replies; {agrees} agree; {differences} difference(s); {exceptions} exception(s); {no_reply} no reply; {unmatched} unmatched."`。无确认函时复核总数仍为 10。
   - summary 新增 `confirmations_available`、`confirmations_total`、`confirmations_agrees`、`confirmations_differences`、`confirmations_exceptions`、`confirmations_no_reply`、`confirmations_unmatched`；result 新增 `confirmations`。

3. **有限自动附注草稿（`_build_notes`）**
   - 输入：`tb`、`statements`（含 `comparative` 与 `cost_basis`；v0.17 起 `comparative` 块也带 `cost_basis`）、`statements.ppe_rollforward`、`supporting`、`confirmations`。
   - 无 TB / 报表不可用 → `{available: false, reason, draft: true, notes: [], count: 0}`。
   - 附注（仅当对应 caption 本期或比较期非零时生成，Basis 除外）：`N-01 Basis of preparation`（声明自动生成、非完整 IFRS 附注、无政策/判断/估计）；`Property, plant and equipment`（Cost、Accumulated depreciation、Net book value 本期/比较期；有 PPE 登记簿时追加 Additions（additions_basis）、Disposals at cost（推断）、Disposal proceeds、Depreciation charge、Net book value per PPE register（agrees / does not agree），否则注明未上传登记簿、不呈列变动）；`Share capital`（金额；声明股数/面值不可得）；`Borrowings`（金额；利率/担保/契约不可得）；`Lease liabilities`（如存在）；`Trade and other receivables`（金额；detail：AR ageing 对比 + 确认函摘要（agree / difference / no reply））；`Inventories`（金额；detail：inventory listing 对比如有）；`Cash and cash equivalents`（金额；detail：bank statement closing 对比如有）；`Trade and other payables`、`Accruals`、`Revenue`、`Cost of sales`、`Finance costs`（金额 + 不可推导声明）；`Income tax expense`（Income tax expense、Profit before tax 本期/比较期；text 给出派生有效税率 ETR：本期与比较期，`{tax}/{pbt}`，PBT ≤ 0 时写 n/a；声明 statutory rate reconciliation 未编制）。
   - 输出 `{available, draft: true, basis, notes:[{ref: "N-01..", title, status: "Draft - derived from uploaded data", text, lines:[{label, current, prior, detail}], detail}], count, with_comparative}`；`summary.notes_count`；result 新增 `notes`。

4. **输出 / UI**
   - `ENGINE_VERSION = 5`；`_sheets` 新增 2 个 sheet → **21 sheets**：`Confirmations`（说明、计数、by type、表头 Type / Counterparty / Confirmed amount / Book / ageing amount / Difference / Status / Matched to / Response text / Source file / Line / Note、可见文档列表）与 `Draft Notes`（basis、逐注明 ref+title / status / text / detail / lines 表）；插入在 Supporting Datasets 之后、Boundary 之前；Summary 增加 confirmation 与 draft notes 行。
   - `memo_docx`：§5 增加 `External confirmations: ...` 段落与 flagged replies 表（Difference / Exception / Unmatched，最多 15 行）；新增 `5b. Draft notes to the financial statements (derived from uploaded data - not a complete disclosure set)` 段（basis + 逐注标题加粗 + text + lines 表 + detail）。
   - `web/real.js`：Statements tab 在 supporting datasets 之后渲染 External confirmations 面板（状态 pill、类型/交易对手/confirmed/book/difference/status/matched to/response/source 表；仅当 `confirmations.available`）与 Draft notes 面板（逐注 `<details>`：status pill、text、lines 表、detail）；Overview 增加 `Draft notes` chip（恒显）与 `Confirmations` chip（有回函时显示 agrees/total + diff / no reply）。
   - `entry.py`：`DATASET_LABELS`、`_analyze_table`、validate 的 recognised 数据集列表加入 confirmation；模板包加 `Confirmation_replies_template.csv`。

## 明确不做 / 仍保留的限制

- 仍不是审计意见、不是法定审计档案、不签字；`markers` 不变；L4 人类合伙人门保持开放。
- 函证：仅解析**表格形式**的回函汇总（type / counterparty / confirmed amount / response 等列）；PDF/DOCX/TXT 回函只做文本抽取与映射提示，**不从自由文本解析金额**；不替客户发函、不做函证控制；AP 逐供应商余额在没有采购账龄表时只能对汇总回函对比 TB；`No reply` 不使"回函一致"check 失败，但会进入 next steps 与风险。
- 附注：仅限上传数据可推导的有限项目（Basis、PPE、股本、借款、租赁、应收、存货、现金、应付、应计、收入、销售成本、财务费用、所得税 ETR）；**不是完整 IFRS 披露集**——无会计政策、重大判断与估计、分部/地区、关联方、金融工具风险、租赁到期分析、递延税、或有事项、期后事项等；无比较期时 `prior` 为空；PPE 变动的完整性取决于登记簿；没有附注的 XBRL 标记。
- 仍无完整附注、合并、多币种折算、法域本地化、XBRL、OCR、语义证据理解。
- 合成 demo #10（Northstar Precision Industries Ltd）一切口径与产物不变。

## 验证

- unittest 39/39 OK（断言并入 `test_07`，不新增 test 方法）：
  - 新场景 **Ledger & Confirmation Ltd**（TB + prior TB + AR ageing + bank statement + `AR_confirmation_replies_2025.csv` + `Bank_confirmation_2025.txt`）：回函文件 dataset = confirmation（label "External confirmation replies"）；confirmations total 4 / agrees 2 / differences 1 / no_reply 1 / unmatched 0，by_type {ar: 3, bank: 1}；Vega 12,000 vs 12,000 Agrees（AR ageing）；Helios 9,500 vs 10,000 Difference −500（line 3）；Atlas Rail 无金额 → No reply（book 8,000）；First National Bank 120,000 vs bank statement closing Agrees；`Bank_confirmation_2025.txt` 出现在 `confirmations.documents`（text-extracted note）并映射到 Cash；`AR_confirmation_replies_2025.csv` 映射到 Receivables 且进入应收底稿 `evidence_files`；`CONF` candidate：`Confirmation difference - Helios Energy`（Medium，500，locator `confirmation reply: Helios Energy (ar)`，rationale 含 "9,500.00 vs 10,000.00"）；风险新增 External confirmation differences（Higher/Open）与 External confirmations without a reply（Normal）；review 11 checks、该 check False、detail `2 of 4 replies agree; 1 difference(s); 0 exception(s); 1 no reply; 0 unmatched.`、next_steps 含差异调查 / 替代程序提示、summary line 含 External confirmations；summary 7 个 confirmation 字段 + notes_count 13。
  - Draft notes：13 条，标题顺序 Basis of preparation、PPE、Share capital、Borrowings、Trade and other receivables、Inventories、Cash and cash equivalents、Trade and other payables、Accruals、Revenue、Cost of sales、Finance costs、Income tax expense；PPE lines = Cost 100,000/80,000、Accumulated depreciation 20,000/10,000、Net book value 80,000/70,000，text 含 "no PPE register was uploaded"；Receivables detail 含 AR ageing 对比与 "External confirmation replies: 2 agree, 1 difference(s), 1 no reply."；Cash detail 含 bank statement closing 对比；Tax text 含 "current 6.7%, prior 6.1%"，lines = Income tax expense 5,000/4,000、Profit before tax 75,000/66,000；全部 status = "Draft - derived from uploaded data"；basis 含 "not a complete set of IFRS notes"。
  - Workbook：21 sheets（含 Confirmations、Draft Notes，位于 Supporting Datasets 与 Boundary 之间）；`_sheets` 的 Confirmations 表含 Helios 行（−500，Difference）；Draft Notes 含 "N-01 Basis of preparation" 与 "N-13 Income tax expense"；memo 含 "External confirmations: 4 replies; 2 agree; 1 difference(s)"、`Confirmation difference - Helios Energy`、`5b. Draft notes to the financial statements`、`N-01 Basis of preparation`、`N-13 Income tax expense`、`current 6.7%, prior 6.1%`、DRAFT - NOT SIGNED，且不含 "SIGNED BY"；analytics.json engine_version 5。
  - Workbook Pack Ltd（v0.16 场景）notes：13 条，PPE 注（N-02）含 Additions 20,000、Depreciation charge 10,000、NBV per register 80,000（"agrees to the trial balance"），text 含 "uploaded PPE register"；summary confirmations 字段为 False/0。
- `ast.parse`、`node --check web/real.js web/home.js web/app.js` 通过；CJK / BOM 扫描零命中。
- 版本 0.17.0 / `AAF/0.17`；live 冒烟（含回函 CSV + 银行确认函文本 → `/confirmations`、`/notes`、xlsx 21 sheets、memo）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
