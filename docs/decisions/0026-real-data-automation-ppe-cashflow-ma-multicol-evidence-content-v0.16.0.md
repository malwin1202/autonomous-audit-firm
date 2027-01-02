# ADR 0026 — 真实数据自动化第二批：PPE 登记簿进现金流量表、管理账户多列对比、证据内容关键词匹配（v0.16.0）

- 日期：2026-12-30
- 状态：Accepted
- 背景：v0.15.0（ADR 0025）把多 sheet xlsx、比较期与间接法现金流量表、MA 对比、辅助数据集勾稽、证据关键词映射补齐；仍有三处已知限制可在**不改变边界**（本地确定性、无外部 AI、无 OCR、不签字、非审计意见）的前提下继续推进：（1）现金流量表的 PPE 购买/处置仅靠 TB 原值变动，遇到 PPE 登记簿、处置或净额列示的 TB 时出现可解释差异；（2）MA 只取一个金额列；（3）证据映射只看文件名/dataset，不看抽取出的文本内容。本 ADR 在 `app/real_analytics.py`（engine_version 4）落地这三项。

## 决定与落地

1. **PPE 登记簿进现金流量表（`_ppe_rollforward` + `_build_cash_flow` + `_statement_core`）**
   - `_statement_core.cost_basis` 增加 `ppe_net`（成本 + 累计折旧）；SFP 呈列不变。
   - 新增 `_ppe_rollforward(tables, statements, prior_cost, year)`：解析 `ppe_register` 数据集（全部 sheet 中第一个有数据行的 PPE 表）：
     - 费用/成本列（`cost` 优先；排除 accumulated / disposal 列）、累计折旧列（`accumulated*`）、NBV 列（`nbv / net book / carrying`）、additions 列（`addition* / capex`）、proceeds 列（`proceeds*`）、disposals 列（`disposal*` 且非 proceeds/date）、当年折旧列（含 `depreciation` 且非 accumulated）、日期列（`acquisition* / purchase date / capitalis* / in_service`，否则非 disposal 的 `date` 列）。
     - 合计跳过空行与 total 行；`register_nbv = NBV 列合计`，缺失时 `cost − |accum|`；`register_cost` 缺失时 `nbv + |accum|`。
     - `additions`：优先 additions 列合计；否则按 acquisition 日期等于财务年度的资产 cost 合计（`additions_basis` 记录来源）。无日期列或无可解析日期时为 None。
     - `proceeds`：proceeds 列合计（无该列 → 0，`proceeds_known: false`）；`disposals`：disposal 列合计，否则当 prior_cost、additions、register_cost 都有时按 `prior_cost + additions − register_cost` 推断（> 0.01 才记，写入 notes）。
     - 与 TB 对比：`register_cost / accum / nbv` vs `tb_cost / tb_accum_dep / tb_nbv`（来自 `statements.cost_basis`），输出 `cost_agrees / accum_agrees / nbv_agrees`、`tb_net_presentation`。
   - `_build_cash_flow(cur, prior, mat, ppe=None)`：
     - 默认 `additions = ΔPPE cost`（`source = "Change in property, plant and equipment cost per trial balance"`）；
     - 若 TB 把 PPE 以**净额**列示（两期均无独立累计折旧账户：`|ppe_accum_dep| ≤ 0.01` 且 PPE 非零）→ `additions = Δ净 PPE + 本期折旧`，`source = "Net PPE per trial balance plus depreciation (no separate accumulated-depreciation account)"`；这修复了 v0.15 对净额列示 TB 会出现的可解释差异；
     - 若 PPE 登记簿可用且有 additions → 使用登记簿 additions（`source = "PPE register - <additions_basis>"`）；proceeds 记入新行 "Proceeds from disposal of property, plant and equipment"（仅当非零）；`CFI = −additions + proceeds − Δ无形资产 − Δ投资`；
     - `cash_flow.ppe = {additions, disposals, proceeds, depreciation, source, register_available, net_presentation, note}`；`disposals` 与 proceeds 同时出现时在 note 与 assumptions 中说明：未单独识别的处置损益仍留在 difference 行；
     - assumptions 更新：PPE 购买/处置 proceeds 的来源优先顺序；企业合并、非现金交易、外币影响只有在上传数据中显现时才识别（例如登记簿 roll-forward），否则体现在 difference。
   - `_build_statements(tb, kf, comparative=None, mat=None, ppe_tables=None, year="")`：比较期可用时计算 `ppe_info = _ppe_rollforward(...)` 并传入 CF；结果新增 `cost_basis`、`ppe_rollforward`（登记簿明细 + agrees + notes）、`ppe_cash_flow`（即 `cash_flow.ppe`）；单期时 `ppe_rollforward = {available: false}`。
   - `_analyze_supporting_datasets` 的 `ppe_register` 行：在原有 NBV 对比（`computed_total` vs TB PPE caption）之外，新增 `components = {cost, accumulated_depreciation, nbv, tb_cost, tb_accumulated_depreciation, tb_nbv, tb_net_presentation, cost_agrees, accumulated_depreciation_agrees}`；NBV 一致但成本/累计折旧不一致时 note 提示"possible fully depreciated or missing assets"；净额列示 TB 时 note 说明成本/累计折旧不可单独比较（只给 TB 净额）。差异仍按 NBV 进入 `SUP` candidates。

2. **管理账户多列解析（`_ma_col_role`、`_tb_map_from`、`_parse_management_accounts` 重写）**
   - `_ma_col_role(header, year)`：按表头语义把每个数值列归为 `variance`（variance / change / difference / diff / var）、`budget`（budget / forecast / plan）、`current`（含财年数字或 current / this year / ytd / actual）、`prior`（含其他 4 位年份或 prior / previous / last year / comparative / py 标记）、`amount`（amount / value / usd / balance / total）、`other`。判断顺序：variance → budget → 年份（含财年 = current，其他年份 = prior）→ prior 词 → current 词 → amount → other。
   - 当前列选择：优先显式 `current` 列；否则第一个 `amount/other` 列；再否则第一个数值列。`prior_col` / `budget_col` / `var_col` 各自取对应角色的第一个列（且不等于当前列）。
   - 每行提取 `amount` / `prior_amount` / `budget_amount` / `variance_amount`，item 附 `column / prior_column / budget_column / variance_column`；表级 `columns = [{column, role, file, used_for}]`（current → current-period TB comparison；prior → prior-period comparative comparison；budget/variance → reference only）。
   - 抽出 `_tb_map_from(pl, sfp)`（24 个规范键 → 金额）同时用于本期与比较期。
   - `comparisons`（当期，`period: "current"`，带 `source_column`）与 `prior_comparisons`（当存在 prior 列且比较期报表可用时；`period: "prior"`，对比对象为 `statements.comparative` 的 P&L/SFP）。输出 `current_agreed/current_differences/prior_agreed/prior_differences/prior_available`；`agreed/differences` 为两期合计；`note` 说明预算/差异列仅作 reference。
   - `compute_analytics`：candidates 循环 current + prior；prior 差异 title 为 `"Management accounts vs prior-period trial balance - {item}"`，rationale 注明 prior-period、source_file 用 MA 文件 + comparative source、locator 为 `"management accounts prior-period line: {item}"`；规则仍 `MA-TB`，severity 仍按 |差异| ≥ performance materiality → High，否则 Medium。
   - `_build_review` summary_lines：MA 行改写为当前期 `x of y compared line(s) agree with the trial balance`；当 `prior_available` 时补充 `prior-period column a of b compared line(s) agree with the comparative statements; n difference(s) in total`（无 prior 时文本与 v0.15 相同）。`summary` 新增 `management_accounts_prior_compared`、`management_accounts_prior_differences`。

3. **证据内容关键词匹配（`_EVIDENCE_CONTENT`、`_excerpt`、`_map_evidence` 重写）**
   - `documents` 构建时为 evidence 文档带入 `text_excerpt`（`entry_uploads.text_excerpt`，最多 20,000 字符；结构化/表格不带）。
   - `_map_evidence(documents)` 返回 `(mapping, hits)`：
     - 文件名/dataset/detail 关键词映射沿用 `_EVIDENCE_GROUPS`（`filename_groups`）；
     - 对 role=evidence 且有 `text_excerpt` 的文档：用小写文本搜索 `_EVIDENCE_CONTENT`（17 个 FS 组的**更具体短语**，如 `trade receivables`、`bank loan covenant` 的 `bank loan`、`dividends paid`、`right-of-use`、`payroll register` 等，避免只用 bank / tax / sales 这类宽泛词）；每组首个命中词记录 `{group, term, excerpt}`（`_excerpt` 取命中词前后各 70 字符、折叠空白、去控制字符、最长 220 字符，带 `...` 截断标记）；`content_groups` 为命中组。
     - `mapped_groups` = filename_groups + content_groups 去重（filename 优先）；`mapping_basis` ∈ `filename/dataset` / `content` / `filename + content` / 空；结构化 dataset（TB/GL/MA）的 `mapped_groups = []`、`content_hits = []`。
     - `mapping`：caption → 文件名列表（workpapers 用）；`hits`：caption → [{file, term, excerpt}]。
   - `_build_workpapers(..., evidence_hits=...)`：FSLI 底稿程序 "Inspect supporting documents mapped to the balance" 的 result 追加 `N content keyword hit(s) in the extracted text of: <files>`；底稿新增 `evidence_content_hits`（最多 6 条 {group, term, file, excerpt}）。
   - `evidence_coverage` 新增 `content_mapped_groups`（有内容命中的 material FS 组数）与 `content_hits`（总命中数）；`summary` 新增 `evidence_content_mapped_groups`、`evidence_content_hits`。
   - memo：§4 CF 段落之后增加 `Cash flow PP&E: purchases ...; disposal proceeds ...; source: ...`；§5 增加 `Evidence content matching: N keyword hit(s) across M material FS group(s); excerpts are listed in the Documents sheet and Files tab (keyword matching only, not semantic review).`（仅当有命中）。

4. **输出 / UI**
   - `ENGINE_VERSION = 4`；`summary` 新增 `management_accounts_prior_compared`、`management_accounts_prior_differences`、`evidence_content_mapped_groups`、`evidence_content_hits`、`ppe_register_used`；result.documents 增加 `text_excerpt`、`content_hits`、`filename_groups`、`content_groups`、`mapping_basis`；statements 增加 `cost_basis`、`ppe_rollforward`、`ppe_cash_flow`；cash_flow 增加 `ppe`；supporting_datasets 的 `ppe_register` 增加 `components`；management_accounts 增加 `columns`、`prior_comparisons`、item 多列金额；MA candidates/locator 区分当期/前期。
   - `_sheets`（仍 19 sheets）：Summary 增加 PPE 登记簿、MA 前期对比、证据内容匹配行；Documents 增加 `Mapped FS groups`、`Mapping basis`、`Content keyword hits` 列；Cash Flow 增加 `PP&E in the cash flow statement` 区块（source / additions / proceeds / disposals / register agrees / notes）；Management Accounts 表增加 `Columns detected` 与 `Period`、`Source column` 列（当期 + 前期行）；Boundary sheet 文案更新为"来自全部上传文件"。
   - `web/real.js`：Cash flow 面板增加 PP&E 行（purchases / disposal proceeds / source / note）；MA 面板增加 Period 列（Current/Prior）、Column / source 列与 `Columns detected` 行；Workpapers 卡片增加 `Content matches`（term / file / excerpt 摘要）；Files 表增加 `Mapping basis`、`Content keyword hits` 列；Overview `Mapped evidence` chip 副标题显示 content hits。
   - 未改动：`entry.py` 上传/校验逻辑、模板包、合成 pipeline 与 #10 口径。

## 明确不做 / 仍保留的限制

- 仍不是审计意见、不是法定审计档案、不签字；`markers` 不变；L4 人类合伙人门保持开放。
- 证据"内容匹配"是**关键词命中 + 摘录**，不是语义理解；没有 OCR；`text_excerpt` 只覆盖已抽取文本的前 20,000 字符（超长文档可能漏掉后部命中）；同一 FS 组每组只记首个命中词。
- 管理账户仍要求 line-item + 金额列（可多列）；不解析预算/差异列对 TB 的勾稽（仅 reference）；MA 的前期列只能与已上传的比较期报表对比（无比较期时只保留 prior_amount，不做对比）。
- 现金流量表的 PPE 改进依赖登记簿数据：`proceeds` 只有在登记簿有 proceeds 列时才识别；处置损益、企业合并、非现金交易、外币影响仍不识别，差异仍留在 difference 行并如实说明。
- 证据内容匹配可能产生"提到即命中"的宽泛映射（如董事会纪要提到 "dividends paid" → Retained earnings）；通过 `excerpt` 与 `mapping_basis = content` 明示依据，由审计人员判断。
- 仍无附注、合并、多币种折算、法域本地化、XBRL、函证回函解析（留作后续批次）。
- 合成 demo #10（Northstar Precision Industries Ltd）一切口径与产物不变：43 主底稿 / 21 FSLI / 179 procedures / 7 exceptions / 26 artifacts / 135 evidence / IFRS 61 / ISA 39。

## 验证

- unittest 39/39 OK（断言并入 `test_07`，不新增 test 方法）：
  - Real Analytics Ltd 的 Board minutes 文本改为包含 `trade receivables ageing`、`bank loan covenant`、`dividends paid`：content hits 3 条（Receivables / Borrowings / Retained earnings），`mapping_basis = content`，`excerpt` 含原句片段；`mapped_groups` 4（Cash、Receivables、Borrowings、Retained earnings）/15；`content_mapped_groups` 3；`evidence_content_hits` 3；workpapers：Receivables evidence_files = [AR ageing, Board minutes] 且 `evidence_content_hits` 含 `trade receivables`，Borrowings / Retained earnings 仅 Board minutes，PPE 无；memo 含 "Evidence content matching:"、"keyword hit(s) across 3 material FS group(s)"、"purchases 20,000.00"；CF `ppe.source` 为 fallback Δcost（该场景未上传 PPE 登记簿）。
  - Multi Column Ltd（TB + prior TB + 4 列 MA：`Line item,FY2025,FY2024,Budget FY2025,Variance`；FY2024 Operating expenses 故意 54,000 vs 比较期 55,000）：columns 角色 current/prior/budget/variance；当期 10/10 agree；前期 9/10 agree、1 差异 −1,000（Medium，`Management accounts vs prior-period trial balance - Operating expenses`，locator `management accounts prior-period line: Operating expenses`）；summary 三项字段 (1, 10, 1)；review summary line 含 `prior-period column 9 of 10 compared line(s) agree`；`_sheets` 的 Management Accounts 表含 `Columns detected` 与 Period 行。
  - Workbook Pack Ltd 的单 xlsx 增加 `PPE_Register` sheet（8 sheets：Cover / TB / prior TB / GL / MA / AR / bank / PPE register）：`sheet_count` 8，validate 提示 `8 worksheets read`；PPE 登记簿 3 项资产（2023 成本 60,000、2024 成本 20,000、2025-03-10 成本 20,000；累计折旧 12,000 + 8,000 + 0 = 20,000；当年折旧 10,000）→ additions 20,000（acquisition dates）、proceeds 0、disposals None、cost/accum/NBV 与 TB 全部 agree；CF additions 20,000、net change 55,000、difference 0、`source = "PPE register - acquisition dates in the financial year"`、investing 不含 disposal proceeds 行；supporting 3/3 agree（AR、bank、PPE）；evidence mapped 3/15（Cash、Receivables、PPE）；data requests received 6（新增 PBC-R07）。
  - 单元级断言：`_build_cash_flow` 传入包含 additions 300 / proceeds 200 / disposals 200 的 PPE 信息 → Purchase −300、Proceeds 200、CFI −100；默认（净额列示 PPE）→ additions = Δ净 PPE 100、无 proceeds 行、source 为 Net PPE per trial balance plus depreciation、difference 200 如实保留；`_ppe_rollforward` 推断 disposals（同一登记簿、prior cost 7,000 → 2,000，cost_agrees False）。
  - 净额列示 TB（signed balance，无独立累计折旧）全流程：CF 55,000 = actual 55,000，difference 0，`ppe.net_presentation = True`。
- `ast.parse`、`node --check web/real.js web/home.js web/app.js` 通过；CJK / BOM 扫描零命中。
- 版本 0.16.0 / `AAF/0.16`；live 冒烟（上传 8-sheet xlsx → commit → analytics → xlsx/memo/json → `/real` 200）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
