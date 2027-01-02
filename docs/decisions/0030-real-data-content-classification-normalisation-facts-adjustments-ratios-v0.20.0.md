# ADR 0030 — 真实数据自动化第六批：内容级自动分类、表格规范化与单位识别、证据文档事实抽取、调整分录与 pro forma 报表、比率分析（v0.20.0）

- 日期：2026-12-30
- 状态：Accepted
- 背景：v0.19.0 之后用户要求"做到 maximum 为止"，并强调 AI 的核心是"自动分辨、自动做"：上传一整套 MA 和 supporting documents 后自动识别是什么、提取数字、执行程序。本 ADR 在 `app/real_analytics.py`（engine_version 8）、`app/entry.py`、`web/real.js` 落地可在纯本地确定性约束内实现的一批能力（无外部 AI、无 OCR）。

## 决定与落地

1. **表格规范化（`_normalize_table`）**
   - `_load_uploads` 对每个 sheet / CSV 表先规范化：去掉全空行列、截断尾部空列；在**前 8 行**内定位真正的表头行（≥2 个非空单元格、填充率 ≥ 前 8 行最大填充率的 60%、文本单元格加分、越靠前优先），其上的行作为 title / preamble 文本（`pre_rows_text`）；数据行裁剪并补齐到表头宽度。
   - 表条目与主表保存 `header_row`（0-based）与 `pre_rows_text`；`all_tables` 透传这些字段。
   - `entry._analyze_table` 同步：若第一行非空单元格 < 2，则在前 7 行内找第一行 ≥2 个非空单元格作为表头（使入口上传元数据对带前置标题的表格识别正确）。
   - `_parse_tb` 返回 `header_row`；若 `header_row > 0`，assumptions 追加 "Trial balance header row was detected at row N; rows above it were treated as a title / preamble."。

2. **单位缩放（`_table_scale` + `_parse_tb`）**
   - 在表头、文件名与 preamble 文本中查找 `in thousands / thousand / '000 / 000s / (000) / usd 000 / rm 000` → 1,000；`in millions / million / mn / (m) / usd m / rm m` → 1,000,000；否则 1。
   - `_parse_tb` 对 debit / credit / balance / prior 列数值统一乘以 scale；输出 `scale`、`scale_note`；compute assumptions 追加 "Trial balance amounts were scaled by 1,000 (amounts appear to be stated in thousands); confirm the unit note in the uploaded file."。仅 TB 规模缩放；其它数据集不做自动缩放。

3. **内容级分类（`_classify_dataset`，替代 `_detect_dataset` 逻辑）**
   - 评分式分类：文件名 / sheet 关键词（`adjustments` / `eliminations` / `group_structure` / `fx_rates` 等结构性数据集给 75 分以压过通用借贷列形状；其它 40 分）+ 表头 / 内容规则：TB（借贷列且无 journal 日期/引用；或 account + balance 无日期；+10 伴 account 列）、GL（借贷列 + 日期 + entry/posted；或 account + 日期 + balance）、management accounts（line-item / 财务报表标题 + 金额列；或 ≥3 行匹配 `_MA_KEYS`）、bank statement（日期 + 描述 + balance 无 account）、ar_aging / ap_aging（客户 / 供应商 + ageing/bucket 列；或表头形状）、ppe_register（asset + depreciation/useful/nbv）、inventory（item + quantity + cost/value）、payroll（employee/gross + payroll 词）、related_party、confirmation（confirm + amount/response 列）、fx_rates、group_structure、eliminations、legal；upload-time 标签仅作 +12 兜底并可在明显矛盾时被覆盖（TB 标签 + journal 列 → 修正为 GL）。
   - 返回 `{dataset, confidence, score, margin, reasons[≤4], candidates[≤4]}`；confidence 规则：score ≥ 60 且比第二名高 ≥15 → High；≥35 → Medium-High；≥18 → Medium；否则 Low；无 ≥12 分 → `other`。
   - `_detect_dataset` 作为 `_classify_dataset(headers, None, ...)` 的兼容包装。
   - `_load_uploads` 每个表用 `_classify_dataset`（含内容样本）分类，表条目与主表保存 `classification`；`documents` 条目新增 `classification`；Files 表与 Documents sheet 展示 confidence / reasons；compute 对 `confidence == Low` 且 dataset 非 other 的主表追加 warning。validate 对无法从文件名识别的 supporting 文件提示文字更新为"analytics 会按表头与内容重新分类（见 Files tab）"。

4. **证据文档事实抽取（`_extract_document_facts`）**
   - 仅对 role = evidence 且有 text_excerpt 的文档（无 OCR）：按文件名 / 文本判定 document_type（invoice / contract/agreement / minutes / confirmation / document）。
   - 规则抽取：带事实词标签的金额（total / balance / amount / fee / interest / principal / facility / limit / rent / salary / invoice / due / payment / deposit / value / consideration 等 + 可选货币 USD/EUR/GBP/SGD/MYR/HKD/AUD/CAD/JPY/CNY/RM/美元符号 + 金额，过滤 1900–2100 的纯 4 位年份）；百分比（label 含 rate / interest / tax / discount / charge，≤100%）；invoice 编号（`Invoice INV-2041` / `Invoice No. X`）。每个事实 `{kind: amount|rate|identifier, label, value, currency|unit, excerpt（前后 40 字符，≤220）}`；每文档 ≤18 条。
   - 输出 `document_facts = {documents_with_facts, fact_count, documents:[{file, document_type, facts}], note}`（note 声明是 regex lead、非审计结论、无 OCR）；documents 条目新增 `extracted_facts_count`。**仅作线索，不作为审计证据或结论**。

5. **调整分录与 pro forma 调整后报表（`_parse_adjustments` / `_apply_adjustments`）**
   - 新数据集 `adjustments`（label "Adjusting journals (CJE / RJE)"；模板 `Adjusting_journals_template.csv`：journal_no, type, account_code, account_name, account_type, debit, credit, description）；文件名含 adjusting / audit_adjust / proposed_adjust / cje / rje 识别（结构性数据集，75 分）；validate warning "recognised as Adjusting journals (CJE / RJE) — proposed journals are applied to produce pro forma adjusted statements when each journal balances."。
   - 解析：按 journal_no 分组 → `journals[{journal, type, lines, debit_total, credit_total, balanced, description}]`；type 缺省时从 journal 前缀/description 推断（含 RJE/reclass → RJE，否则 CJE）；每 journal 借贷平衡（≤0.01）。全部 journal 平衡 → `balanced: true`。
   - 应用：调整行按 account_code 匹配 TB 科目 class，否则按 account_name 匹配，否则 `_classify_account(name, "", code)`；科目集合 = TB accounts + 调整行（net = debit − credit）→ `_statement_core` → pro forma 调整后 SFP / P&L / 勾稽；对不平衡的 journal，在 checks 末尾追加 "Each adjusting journal balances (debits = credits)" Failed（仍按 pro forma 应用），并写明不平衡的 journal 与金额。
   - 输出 `adjustments = {available, entries, journals, balanced, adjusted{sfp, pl, checks, all_checks_passed}, changes[{caption, unadjusted, adjustment, adjusted}], profit_unadjusted, profit_adjusted, profit_impact, note}`；changes 列出 P&L 行（Revenue / COGS / GP / Opex / D&A / Operating profit / Finance costs / PBT / Tax / Profit）与 Total assets / liabilities / equity 中有变动的项目。
   - `summary` 新增 `adjustments_available / adjustments_journals / adjustments_balanced / adjusted_profit / profit_impact`；result 新增 `adjustments`；sufficiency 新增规则：adjustments available 且 unbalanced → Moderate "Adjusting journals do not balance (debits vs credits)."。
   - 明确：pro forma 报表为建议 / 未审阅的 draft，不自动计算税务影响、不假设反冲或合伙人批准；不是审计意见。

6. **比率分析（`_compute_ratios` / `_ratios_block`）**
   - 由报表计算 12 个比率：gross_margin_pct、operating_margin_pct、net_margin_pct、effective_tax_rate_pct、current_ratio、quick_ratio、receivable_days（AR/Revenue×365）、inventory_days（Inventory/COGS×365）、payable_days（AP/COGS×365）、debt_to_equity_pct（Borrowings/Equity）、interest_cover_x（Operating profit/Finance costs）、return_on_equity_pct（Profit/Equity）；分母为 0 → None。比较期可用时同时计算 prior；`ratios = {available, current, prior, note}`（期末余额、非平均，需判断）。

7. **输出 / UI**
   - `ENGINE_VERSION = 8`；`summary` 新增 `document_facts_count / adjustments_journals / adjusted_profit / profit_impact / ratios_available` 等；result 新增 `document_facts / adjustments / ratios`。
   - `_sheets` → **26 sheets**：新增 `Document Facts`、`Adjusting Journals`、`Ratio Analysis`（位于 Draft Notes 之后、Boundary 之前）；Summary 增加三条；Documents sheet 增加 Classification confidence / Classification reasons / Extracted document facts 三列。
   - `memo_docx` §5 增加 `Pro forma adjusted statements (adjusting journals applied): ...` 段落 + changes 表、`Extracted document facts: ...`、`Ratio analysis (draft statements): ...`。
   - `web/real.js`：Statements tab 增加 Ratio analysis 面板（current / prior 两列）与 Adjusting journals & pro forma 面板（journals 表 + profit unadjusted / adjustment / adjusted + changes 表；不平衡时 pill 标红）；Files tab 增加 Document facts 面板；Overview 增加 `Document facts` chip 与条件 `Adjustments` chip。
   - `entry.py`：`_num` 升级（处理 €/£/¥、EUR/GBP/SGD/MYR/HKD/AUD/CAD/JPY/CNY/RM、k/m/b 后缀、nil/n/a、括号负数；%(百分号) 不解析为数字）；`_analyze_table` preamble 表头识别；`DATASET_LABELS["adjustments"]`、adjustments 识别与模板。

## 明确不做 / 仍保留的限制

- 仍不是审计意见、不是法定审计档案、不签字；`markers` 不变；L4 合伙人门不变。
- 分类是启发式评分（文件名 + 表头 + 样本内容），不是语义理解；置信度 Low 的表会给出 warning 但仍按其最高分 dataset 使用；用户可在 Files tab 看到 confidence 与 reasons。多行合并表头（两行表头）仍不支持（只支持 preamble + 单行表头）。
- 单位缩放仅对 TB 生效且依赖文件中明确的 '000 / thousands / millions 字样；未标注时不猜测。
- 文档事实抽取仅针对有文本层的 evidence（TXT/MD/PDF/DOCX/PPTX 已抽取文本前 20,000 字符），是正则模式线索，不是对文档的理解；无 OCR、无语义模型；可能漏抽 / 误抽，必须人工核对。
- 调整分录依赖用户上传（CJE/RJE 表），系统不自动判定错报或自动生成调整金额；pro forma 不做税务影响、不自动反转、不审批；不平衡 journal 仍按 pro forma 应用但明确失败。
- 比率分析为使用期末余额的简单比率，不是完整 analytical procedures（无预期值模型、无行业基准）。
- 仍无 OCR、法域本地化、完整附注、合并现金流量表、XBRL 验证。
- 合成 demo #10（Northstar Precision Industries Ltd）一切口径与产物不变。

## 验证

- unittest 39/39 OK（断言并入 `test_07`）：
  - **Maximum Pack Ltd**（`export2.csv`：带两行 preamble 的 TB，表头 "Trial balance as at 31 December 2025 (USD '000)"，金额以千为单位；`book1.csv`：无命名 AR ageing（customer / ageing_bucket）；`book2.csv`：无命名 MA（Line item / Amount，9 个标准 caption）；`book3.csv`：无命名 GL；`Invoice_2041.txt`；`Adjusting_journals_2025.csv` 三个 journal 6 行）：
    - 上传元数据：export2 trial_balance（entry preamble 修正生效）、book1 supporting（内容级再分类为 ar_aging）、book2 management_accounts、book3 general_ledger、Adjusting journals adjustments；validate ok，warning 含 "recognised as Adjusting journals (CJE / RJE)"。
    - TB：`scale 1000.0`、`header_row 2`、total debit/credit 400,000、balanced、key figures revenue 200,000 / PBT 75,000 / assets 250,000；statements assets 250,000 / equity 140,000 / profit 70,000 / checks passed；assumptions 含 "scaled by 1,000" 与 "header row was detected at row 3"。
    - 分类（documents.classification）：export2 trial_balance Medium-High（score 55，reason 含 "debit / credit columns without a journal date"）；book1 ar_aging Medium-High（reason 含 "ageing buckets"）；book2 management_accounts High（reason 含 "line items match standard management-account captions"）；book3 general_ledger Medium-High（reason 含 "date and journal reference columns"）；Adjusting adjustments High；Invoice extracted_facts_count 3。
    - 再分类结果进入分析：supporting 1/1 Agrees（ar_aging 30,000 = TB 30,000）；MA 9/9 agree。
    - document_facts：1 doc / 3 facts；invoice：amount "Total amount due" 12,500.00 USD（excerpt 含 "12,500.00"）、rate 7.5 percent、identifier "INV-2041"；note 含 "no OCR"。
    - ratios：gross 75.0、operating 40.0、net 35.0、effective tax 6.67、current 3.4、quick 3.0、receivable days 54.75、inventory days 146.0、payable days 292.0、debt to equity 42.86、interest cover 16.0、ROE 50.0；prior None。
    - adjustments：entries 6、journals 3（CJE-01 CJE 4,000/4,000；CJE-02 CJE 1,500/1,500；RJE-01 RJE 1,000/1,000）balanced；profit 70,000 → 64,500（impact −5,500）；changes 9 行（COGS 50,000/+1,500/51,500；GP 150,000/−1,500/148,500；Opex 60,000/+4,000/64,000；Operating 80,000/−5,500/74,500；PBT 75,000/−5,500/69,500；Profit 70,000/−5,500/64,500；Total assets 250,000/−1,500/248,500；Total liabilities 110,000/+4,000/114,000；Total equity 140,000/−5,500/134,500）；adjusted pl / sfp 与 changes 一致、balanced、all checks passed。
    - summary：document_facts_count 3、adjustments_available True、adjustments_journals 3、adjustments_balanced True、adjusted_profit 64,500、profit_impact −5,500、ratios_available True、notes_count 14；sufficiency 无 "Adjusting journals" limitation。
    - `_sheets` 26 sheets，最后 5 个为 Draft Notes / Document Facts / Adjusting Journals / Ratio Analysis / Boundary；Adjusting Journals sheet 含 ["Journals", 3]、["Profit adjusted", 64500.0]、["Profit impact", -5500.0]、["Profit for the year", 70000.0, -5500.0, 64500.0]、SFP balances Passed；Ratio Analysis 含 ["Gross margin %", 75.0, None]、["Current ratio (x)", 3.4, None]；Documents sheet 后三列 Classification confidence / reasons / Extracted facts（Invoice 行 facts 3）；Document Facts 含 "Total amount due" 12500.0。
    - memo 含 "Pro forma adjusted statements (adjusting journals applied): 6 entry(ies) in 3 journal(s); balanced: yes; profit unadjusted 70,000.00" / "adjusted 64,500.00 (impact -5,500.00)" / "Extracted document facts: 3 fact(s) extracted by deterministic pattern matching from 1 evidence file(s)" / "Ratio analysis (draft statements): gross margin 75.0%; operating margin 40.0%; net margin 35.0%; current ratio 3.4; receivables days 54.75; payables days 292.0"。
  - **Unbalanced Adj Ltd**（TB + `Adjusting_journals_bad.csv`：CJE-01 Dr Opex 1,000 / Cr Accruals 900）：adjustments available、balanced False、1 journal / 2 entries、debit 1,000 / credit 900、profit 70,000 → 69,000（impact −1,000）；adjusted SFP assets 250,000 / liabilities 110,900 / equity 139,000、balanced False；checks 含 "Each adjusting journal balances" Failed 与 "Statement of financial position balances" Failed；summary adjustments_balanced False、adjusted_profit 69,000；sufficiency 含 Moderate "Adjusting journals"。
  - 既有场景（Ledger / Workbook Pack / AP / Group）升级后仍全过（sheet 数断言更新为 26；文件名识别 + 借贷列形状仍在结构性数据集文件上让位于文件名，如 Consolidation_eliminations）。
- `ast.parse`、`node --check web/real.js web/home.js web/app.js` 通过；CJK / BOM 扫描零命中。
- 版本 0.20.0 / `AAF/0.20`；live 冒烟（通用文件名 + preamble TB + invoice + adjusting journals）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
