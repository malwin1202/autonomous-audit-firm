# ADR 0036 — v0.26.0：文档数字解析（Document financials）+ 科目映射确认（mapping quality / overrides）

- 日期：2026-12-30
- 状态：Accepted
- 背景：外部 review（v0.23.0）在必须修复项之后列出的高优先级下一层：「真实客户 MA / 财报的数字解析」与「科目映射与分类确认（低置信度科目请确认）」。用户要求"继续做，不要停"并强调"不要做一半"。本版完整落地这两项，并保持确定性、本地、边界不变。

## 1. 文档数字解析 — Document financials（`_parse_document_financials`）

- **输入**：所有 `role=evidence` 且有 `text_excerpt` 的文档（TXT/MD、PDF/DOCX/PPTX 文本层、以及启用本机 OCR 时的扫描 PDF / 图片识别文本）。本功能本身不调用 OCR / LLM，只解析已抽取文本。
- **解析**：按行切分（`\r\n`），每行用 `_DOC_NUM_RE = re.compile(r"\(?-?(?:[$€£¥]\s*)?\d[\d,]*(?:\.\d+)?\)?")` 找数值 token；跳过 `%` 金额与紧跟字母的 token；对每个候选 token 取前缀作为标签（去标点 / 编号前缀），用 `_ma_key(label)` 映射到标准报表 key（Revenue、Cost of sales、Gross profit、Operating expenses、Depreciation and amortisation、Finance costs、Profit before tax、Income tax expense、Profit for the year、Total assets、Cash、Trade receivables、Inventories、Prepayments、PPE、Intangibles、Trade payables、Accruals、Borrowings、Lease liabilities、Share capital、Retained earnings、Total liabilities、Total equity、Other income）；金额用 `entry._num`（支持括号负数、货币符号 / 代码、千分位、小数）。跳过 1900–2100 的 4 位年份（当行还有后续数值时）。同一文档同 key 只取第一行。
- **文档筛选（防误报）**：文件名或前 600 字符含 hint（management account / mgmt account / financial statement / statement of profit / statement of financial / profit and loss / profit & loss / p&l / income statement / balance sheet / trial balance / management pack）时至少识别 2 行；无 hint 时至少识别 3 行。合同 / 发票 / 法律文本通常不满足。
- **比较**：`_tb_map_from(pl, sfp)` 提供试算表报表金额；逐行 `document_amount` vs `tb_amount`，`difference = document - tb`，`|difference| ≤ 0.01` → `Agrees`，否则 `Difference`。输出 `document_financials = {available, documents:[{file, hint, lines:[{key,label,amount,excerpt}], matched}], document_count, line_count, compared, differences, comparisons:[{file,key,item,label,document_amount,tb_amount,difference,status,excerpt}], note, reason}`。
- **候选**：每个 `Difference` 生成 candidate `rule: "DOC-FS"`（title `Document financials vs trial balance - <key>`；`|diff| ≥ performance materiality` → High 否则 Medium；rationale 含文档金额 / 报表金额 / 差额；source_file；locator `document financial line: <label> (<key>)`）。不改动 `MA-TB` / `SUP` / `CONF` 规则。
- **输出接入**：`result.document_financials`；`summary.document_financials_available / documents / lines / compared / differences`；Summary sheet 行；**新 sheet `Document Financials`**（在 `Document Facts` 之后、`Adjusting Journals` 之前）→ **28 sheets**；memo 段落 `Document financials (numeric lines recognised in evidence text; leads only): N document(s), M recognised line(s); K compared with the trial-balance statements, D difference(s) (...)`；`/real` Statements tab 面板（File / Recognised line / Document amount / Trial-balance statement / Difference / Status）+ Overview chip `Document financials`。
- **限制**：启发式逐行解析；单行只取一个金额（当前期）；不解析多列比较表 / 复杂表头 / 合并单元格 / 小数点在数字中间 / 负数说明；不把文档数字写回报表（只比较）；不替代完整财报解析器；leads only，不是审计证据。

## 2. 科目映射确认（mapping quality / overrides）

- **`_classify_account_detail(name, type_raw, code)`**：重写分类为带来源与置信度的确定性函数：返回 `{cls, class_source, class_confidence, class_reason}`；`class_source ∈ type / type+name / name / code / none`；`class_confidence ∈ High / Medium / Low`（type 匹配或明确名称关键词 = High；较弱名称关键词 = Medium；仅代码首位或未匹配 = Low）。保留原有优先级（COGS → 负债 → 权益 → 资产 → 税 → other_income → income → expense；expense 下按名称 / type 细化 depreciation / finance）。`_classify_account` 为其包装（返回 cls），行为与 v0.25 一致（Other income、Finance charges 保持正确）。
- **`_parse_tb`**：每个 account 增 `class_source / class_confidence / class_reason`。
- **`_mapping_quality(tb)`**：`{available, total, high, medium, low, unknown, overrides_applied, needs_review:[{code,name,type_raw,class,class_source,class_confidence,class_reason,net}], note}`；`needs_review` 为非 High 且非 override 的科目（≤30）。写入 `tb.mapping_quality`；如有 needs_review 加 assumption 提示。`summary.mapping_needs_review / mapping_overrides_applied`；Summary sheet 行；memo 行 `Account mapping quality: N account(s) - high .., medium .., low .., unknown ..; K need review; O manual override(s) applied.`；`/real` Overview 新增 **Account mapping quality** 面板（High/Medium/Low、Unknown、overrides、需复核表：Code / Account / Type supplied / Class used / Source / Confidence / Why / action）。
- **设置 `account_overrides`**：`settings.account_overrides` 为 `{account code 或 name: class}`（JSON object）；`_normalise_settings` 校验：必须为对象、最多 500 项、class 必须在 `CLASS_CHOICES = (income, other_income, cogs, expense, depreciation, finance, tax, asset, liability, equity)`，接受别名 revenue/sales→income、operating_expense(s)→expense、cost_of_sales→cogs、depreciation_amortisation→depreciation、finance_costs→finance；非法值抛 ValueError → API 400。`_apply_account_overrides(tb, overrides)` 在 key figures / materiality / statements 之前按账号或规范化名称（大小写、空白不敏感）应用：`class_before_override` 保留、`class` 更新、`class_source="override"`、`class_confidence="High"`、`class_reason` 说明；更新 `unknown_class_accounts`、`mapping_overrides_applied`、`classification_basis` 加 `+ N manual override(s)`。
- **界面**：Overview 的 Recompute 设置面板新增 `Account mapping overrides (JSON object ...)` 文本框（预填已保存的 `settings.account_overrides`）；点击 Recompute 时解析 JSON 并随请求提交；无效 JSON 前端提示；非法 class 由后端返回 400 并在面板显示错误。提交后 `settings.account_overrides` 持久化在缓存结果里。
- **边界**：映射仍是人工判断辅助——覆盖是用户确认 / 指定，不是系统自动审计判断；不改变数字，只改变分类进而影响 key figures / 报表行 / 比率 / materiality 基准；合成 #10 与固定口径不变。

## 3. 验证（39/39）

- 既有 test_07 断言更新：sheet 数 27 → 28（sh9 / sh10 / sh11 / sh13 / sh15），sh9 最后 8 个含 `Document Financials`（Confirmations → Draft Notes → Document Facts → Document Financials → Adjusting Journals → Ratio Analysis → Analytical Review → Boundary），sh13 最后 7 个含 Document Financials；`engine_version` 11 → 12（4 处）。
- **Other Income & Cache Ltd** 场景增加 `Management_Accounts_2025.txt` 上传（Revenue 1,100,000 / Cost of sales 400,000 / Gross profit 700,000 / Operating expenses 200,000 / Profit before tax 430,000 / Profit for the year 330,000）：
  - `document_financials`：available、1 document、6 lines、6 compared、2 differences；Revenue 1,100,000 vs 1,000,000（diff 100,000，Difference）；Gross profit 700,000 vs 600,000（diff 100,000，Difference）；Cost of sales / Operating expenses / PBT / Profit for the year 均 Agrees；
  - 候选 `DOC-FS` 2 条（revenue / gross profit，amount 100,000，High，source_file Management_Accounts_2025.txt，locator `document financial line: Revenue (revenue)`）；
  - summary 字段；`_sheets` 28 sheets，`list(sh16)[-5:] == [Document Financials, Adjusting Journals, Ratio Analysis, Analytical Review, Boundary]`；Document Financials sheet 行断言；memo 含 Document financials 段与 Account mapping quality 段（12 accounts - high 12 ...；0 need review；0 overrides）；
  - `tb.mapping_quality`：total 12 / high 12 / medium 0 / low 0 / unknown 0 / overrides 0 / needs_review []；summary mapping_needs_review 0。
  - **覆盖**：POST `/analytics` `{"account_overrides": {"7000": "expense"}}` → opex 220,000、operating profit 430,000、finance costs 0、PBT 430,000、other_income 50,000；settings 回显 `{"7000": "expense"}`；mapping_quality overrides_applied 1；account 7000 `class=expense / class_source=override / class_confidence=High / class_before_override=finance`；summary mapping_overrides_applied 1；非法 class `bogus` → HTTP 400。
- 手测 probe：document financials 解析 / 比较 / DOC-FS 候选 / 28 sheets；overrides 生效与非法值拒绝均符合预期。
- `ast.parse`、`node --check web/real.js web/home.js web/app.js`、CJK/BOM 扫描通过；版本 **0.26.0 / `AAF/0.26`**；`ENGINE_VERSION = 12`。

## 4. 仍未处理（review backlog，保持诚实）

- 真正的 PDF/表格结构解析（多列比较、复杂表头、合并单元格、跨页表格）；扫描件数字解析依赖本机可选 OCR 且仍需复核。
- 例外处置流程（open → replied → evidence cleared → reviewer sign-off）；凭单多要素核对（日期 / 对手方 / PO / 回款）；抽样评价与错报推断 / 汇总未更正错报；更多实质性程序（折旧重算、租赁表、减值 ECL、存货 NRV、收入截止、银行余额调节、税会调整）；持续经营 / 期后事项数据驱动压力测试；完整 IFRS 披露附注；对外发送函证 / 客户请求；复杂合并结构；管理建议书 / 管理层声明 / KAM 草稿；法域本地化（用户要求暂不做）。
- 系统仍不是审计意见 / 法定审计档案，不签字；模型仅 assistive；合成 #10 不变。
