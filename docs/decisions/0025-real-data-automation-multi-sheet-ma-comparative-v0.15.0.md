# ADR 0025 — 真实数据自动化增强：多 sheet xlsx、管理账户对比、比较期与现金流量表、辅助数据集勾稽、证据自动映射（v0.15.0）

- 日期：2026-12-30
- 状态：Accepted
- 背景：v0.13.0 / v0.14.0（ADR 0023 / 0024）让真实上传数据产出分析、单期报表、分析性底稿、风险、数据请求、复核与备忘录；但仍有明显的自动化缺口：xlsx 只读第一个工作表；management accounts 只登记不解析；没有比较期与现金流量表；bank statement / AR ageing 等结构化辅助数据集不参与勾稽；证据文档不映射到报表项目。本 ADR 在 `app/real_analytics.py`（engine_version 3）与 `app/entry.py` 补齐这些自动化，同时保持所有边界不变。

## 决定与落地

1. **多工作表 XLSX（`app/entry.py` + `real_analytics._load_uploads`）**
   - `_xlsx_all_sheets` 读取所有 sheet（每 sheet ≤ 20,000 行），拒绝含宏的工作簿；`_xlsx_rows` 用工作表名与表头形状打分选择主表（trial balance 优先，其次 general ledger、管理账户、辅助数据表；Cover/index 降权）。
   - 上传 meta 增加 `sheet_tables`（每个 sheet 的 name / dataset / dataset_label / rows / columns）与 `sheet_datasets`；校验（validate）对多 sheet 工作簿提示 "N worksheets read — ..."。
   - 入口 `_analyze_table` 新增 `management_accounts` 数据集识别（文件名 management / ma_，或 line item + amount 表头且无借贷列）；`DATASET_LABELS` 增加 `management_accounts`。
   - 校验 warning：TB / GL 的存在性按**整个工作簿**的所有 sheet 判断（多 sheet 打包不再误报缺 TB / 缺 GL）；管理账户 / 银行 / AR / 存货 / PPE / 工资 / 关联方等被识别为"compared with the trial balance-derived figures during analytics where a comparison is defined"；未命名的 supporting 表仍提示不进入数值程序（除非定义比较）。
   - `real_analytics._load_uploads` 读取 xlsx 的全部 sheet，每个 sheet 独立 `_detect_dataset`（文件名 + sheet 名 + 表头形状）；`rec["tables"]` 保存全部 `{sheet, headers, rows, dataset}`，并选出主表（TB/GL > 管理账户 > 命名辅助数据集）。
   - 新增 `_detect_dataset` 顺序：命名辅助数据集（bank statement / AR ageing / PPE register / inventory / payroll / related party / legal）→ management accounts → TB / GL 文件名 → 表头形状 → 仅接受 upload 时的 TB/GL 标签（若表头像 GL 则纠正为 GL）。
   - 模板包新增 `Management_accounts_template.csv`、`Bank_statement_template.csv`、`Inventory_listing_template.csv`；TB 模板已含 `prior_debit,prior_credit` 列。

2. **Trial balance 比较期数据（`_parse_tb` + `compute_analytics`）**
   - `_parse_tb` 新增 prior 列别名：`prior_debit` / `prior_credit`（或 `prior_balance`），并保证借贷/余额列识别排除 prior 列；每账户输出 `prior_net`；先期 TB 的借贷/余额翻转时同步翻转 `prior_net`；`has_prior` 标记。
   - 先期 TB 识别：文件名 / sheet 名含 `prior`、`comparative`、`previous`、`last year`、`py_`、`_py`、`(py)`；或其中出现的年份（优先 sheet 名，其次文件名）全部 ≠ engagement 的财务年度。当前 TB 优先取非 prior 的 TB 表。
   - 比较期来源优先：当前 TB 的 prior 列（≥ 60% 账户有 prior 值）→ 单独的 prior TB；都不存在则声明单期（assumptions + warnings）。

3. **比较报表与现金流量表（`_statement_core` + `_build_cash_flow` + `_build_statements`）**
   - 抽离 `_statement_core(accounts)`：同一套 SFP / P&L 构建逻辑同时用于本期与比较期；SFP 负债以正数呈列（原来对负债也按负数列示，v0.15 修正为与资产/权益同向可加的列报口径），`balanced` 判定不变。
   - `statements.comparative`：`{available, source, sfp, pl, checks, all_checks_passed}`；先期 TP 也跑 5 项内部勾稽（GP、Operating profit、PBT、Profit、SFP 平衡）。
   - `statements.cash_flow`：间接法，由**本期与比较期两张资产负债表 + 本期 P&L** 推导：
     - CFO = PBT + D&A + finance costs − ΔAR − ΔInv − ΔPrepayments − ΔOther current assets + ΔAP + ΔAccruals/other liabilities − interest paid（= finance costs）− income tax paid（= tax expense − Δcurrent tax payable）；
     - CFI = −(ΔPPE cost + Δintangible assets + Δinvestments)；
     - CFF = Δborrowings + Δlease liabilities + Δshare capital + Δother reserves − dividends（由留存收益滚动反推：期初留存+比较期利润−期末留存，仅取正数）；
     - `net_change`、`actual_change`（期末−期初现金）、`difference = actual − net`、`balanced`（差异 ≤ max(trivial, 0.01)）；`lines` 带 section / label / amount / kind（item/subtotal/total）；`assumptions` 声明利息与税视为现金支付、借款/租赁/股本视为现金变动、股利由留存收益反推、处置/合并/非现金交易/外币影响未识别。
   - 报表 checks 在 6 项基础上增加第 7 项 "Cash flow statement reconciles to the change in cash and cash equivalents"（仅当比较期可用）；`all_checks_passed` 重算。
   - `basis` 按单期 / 比较期动态说明；无比较期时警告并声明不推导 CF；抽离 `_cap_amount` / `_eq_amount` 供 CF、MA、辅助数据集复用。

4. **Management accounts 解析与对比（`_parse_management_accounts`）**
   - 对 `management_accounts` 表：自动找 label 列（item / line / particular / description / account / caption / name，否则第一个非数值列）与金额列（优先含 current / this year / ytd / 金额 / 财年 的列，否则第一个数值列）；跳过空行；`total / subtotal` 行通常跳过（避免重复计算），但 `Total assets` / `Total liabilities` / `Total equity` 作为有意义的 MA 行保留。
   - `_MA_KEYS` 规范键（revenue、cost_of_sales、gross_profit、operating_expenses、depreciation_amortisation、finance_costs、profit_before_tax、tax_expense、profit_for_year、total_assets、cash、trade_receivables、inventories、prepayments、ppe、intangibles、trade_payables、accruals、borrowings、lease_liabilities、share_capital、retained_earnings、total_liabilities、total_equity）匹配 label。
   - 与 TB 推导报表逐项对比：`comparisons[{key,item,ma_amount,tb_amount,difference,status,file,sheet}]`；`agreed` / `differences` 计数；每项差异生成 candidate `rule = "MA-TB"`（severity：|差异| ≥ performance materiality → High，否则 Medium；title "Management accounts vs trial balance - {item}"；rationale 含双方金额与差异；locator "management accounts line: {item}"）。
   - 无差异时 `management_accounts.differences = 0`；无 MA 时 `available: false` + reason。

5. **结构化辅助数据集勾稽（`_analyze_supporting_datasets`）**
   - 对 `bank_statement`（balance 列最后一个非 total 行 → 期末余额）、`ar_aging`（amount / outstanding / balance / total / value 列求和，跳过 total 行）、`inventory`（value / amount / carrying / total / cost 列求和）、`ppe_register`（优先 NBV / net book value / carrying 列求和；否则 cost − accumulated depreciation；否则 cost）分别计算合计，并与 TB 报表对应 caption 对比：Cash and cash equivalents、Trade and other receivables、Inventories、Property, plant and equipment。
   - `payroll`（gross / salary / annual pay / amount 列求合计）与 `related_party`（amount / value / balance / total 列求合计）仅信息性列示（`Information only`），不与单一 TB caption 比较。
   - 输出 `{datasets:[{dataset,file,sheet,rows,computed_total,tb_caption,tb_total,difference,status,note}], compared, agreed, differences}`；status ∈ `Agrees` / `Difference` / `Information only`；每项差异生成 candidate `rule = "SUP"`（title "Supporting dataset vs trial balance - {dataset}"，High/Medium 规则同上；locator "dataset {dataset}"）。

6. **证据自动映射（`_map_evidence` + `_EVIDENCE_GROUPS`）**
   - 依据证据文件名 / 数据集 / detail 中的关键词映射到 FS caption（cash、receivables、inventories、PPE、intangibles、payables、accruals、borrowings、leases、revenue、cost of sales、operating expenses、D&A、finance costs、tax、share capital、retained earnings）；每个文档输出 `mapped_groups`；结构化辅助数据表的文件名（含 sheet 后缀）同样参与映射（bank statement → Cash and cash equivalents 等）。
   - workpapers：每个 FSLI 底稿新增 `evidence_files`（映射到该 caption 的文件名列表）与程序 "Inspect supporting documents mapped to the balance"（有证据 → Passed 并列出文件；无证据 → Limitation）；`evidence` 字段合并证据文件与 TB/GL 来源；conclusion 增加 "N supporting document(s) mapped" / "No supporting document mapped - evidence coverage limitation"。
   - `evidence_coverage = {material_groups, mapped_groups, uncovered}`（material_groups = FSLI 底稿数）。

7. **风险 / 复核 / 摘要 / 输出**
   - `_build_risks`：MA 差异 → "Management accounts disagree with the trial balance"（Higher / Error / Open）；辅助数据集差异 → "Supporting dataset disagrees with the trial balance"（Higher / Error / Open）。
   - `_build_review`：10 项 checks（原 8 项 + "Supporting evidence mapped to material FS groups" + 当有 compared 数据集时的 "Supporting datasets agree to the trial balance"）；next_steps 增加未覆盖证据组、需对账的辅助数据集、MA 差异等建议；`passed/total` 动态。
   - `summary` 新增 `comparative_available`、`cash_flow_available`、`management_accounts_available`、`management_accounts_differences`、`supporting_datasets_compared`、`supporting_datasets_differences`、`evidence_mapped_groups`、`material_groups`。
   - result 新增 `management_accounts`、`supporting_datasets`、`evidence_coverage`、`comparative_source`；`documents` 每项增加 `sheet` 与 `mapped_groups`；`summary.phase` 文案更新为完整流水线描述；`ENGINE_VERSION = 3`。
   - candidates 顺序：原有 9 类（TB-GL 差异 + JE 规则命中）在前（refs 稳定），MA-TB / SUP 追加在后并继续编号 C-xx。
   - `_sheets`：新增 4 个 sheet → 19 sheets：Cash Flow、Comparative、Management Accounts、Supporting Datasets；Summary 增加 comparative / cash flow / MA / supporting / evidence 行。
   - `memo_docx`：draft statements 节增加比较期摘要与 "Cash flow statement (indirect): ..."；新增 management accounts 与 supporting datasets 段落（"Management accounts: X of Y compared line(s) agree..."; "Supporting datasets: ..."）。
   - 入口 `validate_draft` warning 更新（见 §1）。

8. **UI（`web/real.js` / `home.js` / `home.html`）**
   - Statements tab：P&L 与 SFP 增加 "Prior year" 列（有比较期时）；新增 Cash flow statement 面板（Reconciles/Difference pill、derived vs actual vs difference、lines 表、assumptions）；Management accounts agreement 面板（逐项 MA/TB/差异/Status/Source）；Supporting datasets agreement 面板（dataset/file/rows/computed/TB caption/TB total/difference/status/note）；articulation checks 含 CF check 与 basis。
   - Overview chips 新增 Cash flow（Reconciles/Difference/n/a）、Management a/c（Agree / N diff / n/a）、Mapped evidence（x/y material FS groups）；Financial statements chip 的副标题按比较期切换。
   - Workpapers 卡片 key-value 增加 "Mapped evidence"；Files 表增加 "Mapped FS groups" 列。
   - 首页 / 向导文案更新为多 sheet、MA 对比、比较期+CF、辅助数据集、证据映射、分析性底稿与 10 项复核（不再称 "Phase 1 only" 或 "management accounts registered as evidence only"）。

## 明确不做 / 边界

- 仍不是审计意见、不是法定审计档案、不是签字；`signed_by_system: false`、`is_audit_opinion: false`、`workpapers_scope` 不变；系统永不签字、L4 人类合伙人门保持开放。
- MA 仅支持 **line item + amount** 形式的表；多列 / 多期 MA 只取一个金额列（优先 current / this year / ytd / 金额 / 财年），不做附注解析。
- 现金流量表是**间接法推导**（两张资产负债表 + 本期 P&L），未识别处置、企业合并、非现金交易与外币影响，差异会体现在 difference 行；不是基于凭证级现金流数据的报表。
- 辅助数据集只做限定 caption 的合计对比（bank 余额、AR、存货、PPE）；工资与关联方仅信息性汇总；无 AP ageing、无函证回函匹配、无 tax reconciliation。
- 证据映射是关键词匹配（文件名 / dataset / detail），不是对文档内容的语义阅读；无 OCR。
- 仍无附注、合并、多币种折算、法域本地化、XBRL、实际 PBC 对账；analysis workpapers 仍为分析性底稿，不是完整 ISA 230 文件。
- 合成 demo engagement #10（Northstar Precision Industries Ltd）的一切口径与产物不变：43 主底稿 / 21 FSLI / 179 procedures / 7 exceptions / 26 artifacts / 135 evidence / IFRS 61 / ISA 39；synthetic pipeline 不受影响。

## 验证

- unittest 39/39 OK（新增断言并入 `test_07`，不新增 test 方法）：
  - Real Analytics Ltd 场景增加 `TB_FY2024_prior.csv`、`Management_accounts_2025.csv`、`AR_aging_2025.csv`、`Bank_statement_2025.csv`：documents 7 / structured 6 / evidence 1；comparative 可用（prior revenue 180,000 / PBT 66,000 / profit 62,000；assets 175,000 / liabilities 105,000 / equity 70,000；balanced）；cash flow 77,000 / −20,000 / −2,000 → net 55,000 = actual 55,000，difference 0；checks 7/7；MA 20/20 agree；supporting 2/2 agree（AR 30,000、bank 120,000）；evidence mapped 2/15；data requests received 6；review 7/10；risks R-04 Monitored；workpaper evidence_files（Cash ← Bank_statement，Receivables ← AR_aging，PPE ← 空）；memo 含比较期 / CF / MA / supporting 文字；workbook 19 sheets。
  - Variance Pack Ltd 场景（MA Revenue 205,000 vs 200,000；AR ageing 28,000 vs 30,000；无 prior）：MA-TB 与 SUP candidates（High）、risks 新增两条、review supporting check False、next_steps 含对账建议、无比较期时 statements 6 checks 且 CF unavailable、warnings 含 no prior-period。
  - Workbook Pack Ltd 场景（单个多 sheet xlsx：Cover / TB_2025 / TB_2024 / GL_2025 / Management_Accounts / AR_Ageing / Bank_Statement）：上传 meta dataset trial_balance、sheet TB_2025、sheet_count 7；validate 提示 "7 worksheets read" 且不再误报缺 TB / 缺 GL；analytics 正确识别 TB / prior TB / GL / MA / AR / bank 并得到同样的 comparative / CF（55,000，diff 0）/ MA / supporting / evidence 结果；validate 不误报 "not uploaded"。
- `node --check web/real.js web/home.js` 通过；`ast.parse` 通过；CJK / BOM 扫描通过。
- 版本 0.15.0 / `AAF/0.15`（`app/__init__.py`、`server.py`、`mcp_server.py`、`service.py`、tests health/info）；live 冒烟后清理测试数据。
