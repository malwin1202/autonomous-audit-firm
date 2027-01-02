# ADR 0038 — v0.28.0：多要素凭单核对（金额 / 发票号 / 日期 / 对手方）+ 折旧重算（Substantive Tests）

- 日期：2026-12-30
- 状态：Accepted
- 背景：外部 review（v0.23.0）指出两项中优先级工作：（1）凭证匹配仅按金额或引用号，缺日期、对手方、发票号等多要素交叉验证；（2）更多实质性程序缺位——先补最能从现有上传数据确定性推导的 **折旧重算**（PPE register → 直线法 expected vs 账面），并搭好 `Substantive Tests` 工作表 / 面板结构。后续可继续追加银行余额调节、存货 NRV、ECL、收入截止、税会调整等。

## 1. 多要素凭单核对（仍在 possible match 层，绝不声称 vouched）

- **文档事实扩充（`_extract_document_facts`）**：在 amount / rate / identifier 之外新增：
  - `kind: "date"`：识别 `DD Month YYYY` 与 ISO `YYYY-MM-DD`（月份缩写 / 全称，非法日期跳过），规范为 ISO 日期，label `document date`。
  - `kind: "party"`：识别 `Supplier / Vendor / Seller / From / Issued by / Billed by / Counterparty / Customer :|– <name>`，清理并截断到 60 字符，label `party`。
  - 上限从 18 → 24 facts / 文档；note 更新为 label / amount / rate / identifier / date / party。
- **匹配（`_match_sample_support`）**：每个抽样 journal 与每份文档的 facts 逐项比较，result `support_matches[]` 增加 `element ∈ amount | identifier | date | party`：
  - amount：`|fact.value − journal.amount| ≤ 0.01`，basis `amount equal to journal total`；
  - identifier：发票号等出现在 journal id / description，basis `document reference in journal description`；
  - date：`|journal.date − fact.date| ≤ 45 天`，basis `document date within 45 days of journal date (N day(s))`；
  - party：去掉 the / and / ltd / limited / inc / llc / plc / bhd / sdn / co / corp / gmbh / pty 等后缀后，前三个有效词全部出现在 journal id + description 中，basis `party name appears in journal description`。
  - 每项新增 `match_elements`（排序去重）与 `match_strength`：`Strong` = ≥2 个要素，`Partial` = 仅 1 个要素（如金额相等），`None` 无匹配；**possible match 必须至少有一个主要素（amount 或 identifier）；date / party 只作佐证，单独日期或对手方不构成 possible match**（matches 置空）；`possible_match` 仍为 bool(matches)。sampling 新增 `strong_matches / partial_matches`；note 明确 "Possible matches only (multi-element lead test) ... Strong = two or more elements; Partial = a single element only ... not audit evidence of occurrence"。
- **输出**：summary 新增 `sampling_strong_matches / sampling_partial_matches`；Summary sheet 行；Sampling sheet 加 `Match strength (strong 2+ elements / partial 1 element)` 行；选中行 Support 单元格在匹配后追加 ` — <Strength> (<elements>)`；memo 行追加 `match strength X strong (2+ elements) and Y partial (single element)`；`/real` sampling 面板显示 strength 与 elements。
- **边界**：仍然是 possible match / leads，不是 vouched，不构成发生性审计证据；日期窗口 45 天是固定启发式阈值（可在 ADR 后调整）；party 仅做名称词匹配，不处理别名 / 集团关联；OCR 文本需复核。

## 2. 折旧重算（`_depreciation_recalc`，Substantive Tests）

- **输入**：`ppe_register` 表（Cost、Residual / Salvage、Useful life / useful_life_years、Method 可选、Depreciation（当期）可选、Asset name 可选、Accumulated depreciation 仅作展示不参与重算）。逐行跳过空行 / 合计行；缺 cost 或 life≤0 的行计入 `skipped_rows`；Method 含 reducing / declining / balance / db / unit / production / activity 的行不重算，计入 `unsupported_method_rows`；其余按直线法 `expected = (cost − residual) / useful life`。
- **比较**：`expected_depreciation` 合计 vs 试算表 P&L `depreciation_amortisation`（`recorded_tb_depreciation`）；`difference = expected − TB`；`|difference| ≤ 0.01` → `Agrees`，否则 `Difference`（无 TB 折旧数据 → `Not compared`）。若 register 有 Reported depreciation 列，另返回 `register_reported_depreciation` 与 `register_reported_difference = expected − reported`。逐资产 `{name, cost, residual, useful_life_years, method, expected_depreciation, recorded_depreciation, difference}`。
- **输出**：`result.depreciation_recalc = {available, file, assets_count, skipped_rows, unsupported_method_rows, expected_depreciation, recorded_tb_depreciation, difference, status, register_reported_depreciation, register_reported_difference, assets[], note}`；`summary` 新增 `depreciation_recalc_available / status / difference`；Summary sheet 行；**新 sheet `Substantive Tests`**（`Document Financials` 之后、`Adjusting Journals` 之前）→ **29 sheets**（Depreciation recalculation 汇总 + 逐资产表；为后续其他实质性程序留出分区）；memo 段；`/real` Statements 面板 `Depreciation recalculation`（状态 pill、来源、expected / TB / difference / register reported、资产表）+ Overview chip `Depreciation recalc`。
- **候选**：`status == Difference` 时生成 candidate `rule: "DEP-RECALC"`，title `Depreciation recalculation difference`，amount = |difference|，severity：≥ performance materiality → High 否则 Medium；rationale 含 expected / TB / difference 并要求复核使用寿命 / 残值 / 增减处置后提出调整；`source_file` = register file，`locator` = `PPE register depreciation recalculation`。
- **边界**：只做直线法重算；不处理减值、税务折旧、资本化利息、重估、外币折算、处置损益或使用寿命变更；资产名称/编号来自 register；recalculation 结果不是审计结论，差异需专业人士复核。

## 3. 验证（39/39）

- 既有断言更新：Invoice_2041.txt document facts 3 → 4（新增 date `2025-03-15`）；v0.20 场景 fact_count 3 → 4、Documents sheet fact 列 3 → 4、memo `Extracted document facts: 4 fact(s)`；v0.21 场景 JV-1003 仅金额匹配 → `match_strength Partial / match_elements ["amount"]`、summary strong 0 / partial 1、Sampling sheet 行 `Match strength... 0 / 1`、JV-1003 Support 单元格追加 ` — Partial (amount)`、memo 追加 strength；sheet 数 28 → 29（sh9/10/11/13/15/16 六处）、sh9[-9:] / sh13[-8:] / sh16[-6:] 切片含 `Substantive Tests`；`engine_version` 13 → 14（4 处）。
- 新场景 **Substantive & Vouch Ltd**（TB + `PPE_register_2025.csv`（A-01 Plant machinery 60,000 / 6 年；A-02 Office equipment 40,000 / 8 年；accumulated 12,000 + 8,000；reported dep 10,000 + 5,000）+ GL（JV-9001：Invoice INV-2041 from Northwind Supplies dated 12 June 2025，12,500，Manual）+ `Invoice_2041.txt`（dated 10 June 2025；Supplier Northwind Supplies Ltd；USD 12,500.00；7.5%））：
  - facts：date `2025-06-10`、party `Northwind Supplies Ltd`、identifier `INV-2041`、amount 12,500、rate 7.5；
  - sampling：selected 1（JV-9001，12,500，100% certainty），possible_matches 1 / pending 0 / strong 1 / partial 0，match_elements `["amount","date","identifier","party"]`，match_strength `Strong`，4 条 support_matches basis（amount equal / document reference / date within 45 days (2 day(s)) / party name appears）；vouching_note 含 multi-element；summary strong 1 / partial 0；
  - depreciation_recalc：available、2 assets、expected 15,000、TB 10,000、difference 5,000、status Difference、register_reported 15,000、register_reported_difference 0；资产明细（Plant machinery 60,000 / 6 年 / expected 10,000 / recorded 10,000 / diff 0；Office equipment 40,000 / 8 年 / expected 5,000 / recorded 5,000 / diff 0）；
  - DEP-RECALC candidate：title `Depreciation recalculation difference`、amount 5,000、High、source_file `PPE_register_2025.csv`、locator `PPE register depreciation recalculation`；
  - summary depreciation 字段；`_sheets` 29，`[-6:] == [Document Financials, Substantive Tests, Adjusting Journals, Ratio Analysis, Analytical Review, Boundary]`；Substantive Tests sheet 行断言（Available Yes / Assets recalculated 2 / Expected 15000 / Recorded 10000 / Difference 5000 / Status Difference / Plant machinery 行）；Sampling sheet `Match strength... 1 / 0` 与 JV-9001 单元格含 `— Strong (amount, date, identifier, party)`；memo 含 `match strength 1 strong (2+ elements) and 0 partial (single element)` 与 `Depreciation recalculation (straight-line from PPE register; recalculation aid only): expected 15,000.00 vs trial-balance depreciation 10,000.00; difference 5,000.00; status Difference.`。
- 手测 probe（Substantive Probe Ltd）结果一致；`ast.parse`、`node --check web/real.js web/home.js web/app.js`、CJK/BOM 扫描通过；版本 **0.28.0 / `AAF/0.28`**；`ENGINE_VERSION = 14`。

## 4. 仍未处理（review backlog）

- 更多实质性程序：银行余额调节（outstanding items 数据集）、存货 NRV / 跌价、ECL / 应收减值、收入截止性测试、租赁表重算、税会调整；
- 持续经营 / 期后事项数据驱动压力与敏感性；
- 完整 IFRS 披露附注；对外发送函证 / 客户请求；复杂合并（间接持股、商誉、递延税）；管理建议书 / 管理层声明 / KAM 草稿；多列 / 跨页表格解析；法域本地化（按用户要求暂不做）。
- 不是审计意见 / 非法定审计档案，不签字；模型仅 assistive；合成 #10 不变。
