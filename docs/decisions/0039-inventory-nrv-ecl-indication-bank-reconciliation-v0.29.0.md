# ADR 0039 — v0.29.0：更多实质性程序——存货 NRV 测试、应收 ECL 指示、银行余额调节重算（Substantive Tests 扩展）

- 日期：2026-12-30
- 状态：Accepted
- 背景：外部 review（v0.23.0）的 backlog 列明「更多实质性程序（折旧/摊销重算、租赁表、减值与 ECL、存货跌价、收入截止性测试、银行存款余额调节表、税会调整）」。v0.28.0 已做折旧重算；本版继续做 **存货 NRV**、**应收 ECL 指示**、**银行余额调节重算** 三项，全部由已上传的结构化数据确定性重算，结果进入 `Substantive Tests` 工作表 / 面板 / memo / candidates / summary。

## 1. 存货 NRV 测试（`_inventory_nrv`）

- 输入：`inventory` 数据集（listing）。列：数量（quantity / qty / units / stock_qty）、单位成本（unit_cost / unit cost / unit price / cost_per_unit / cost per unit；或当存在数量列时 `cost`）、NRV（nrv / net realisable / net realizable / realisable value / realizable value / selling price）、可选 item name（优先 item_name / item name / description / product / name / sku，否则 item）。
- 计算：每行 `cost_value = qty × unit_cost`；`nrv_value = qty × nrv`；`write_down = max(0, cost_value − nrv_value)`；跳过空行 / 合计行 / 非数值 / qty≤0。
- 输出 `result.inventory_nrv = {available, file, items_count, cost_total, nrv_total, write_down_required, affected_count, affected_items[{item, quantity, unit_cost, nrv_per_unit, cost_value, nrv_value, write_down}], status, note}`；`status = Write-down indicated / No write-down indicated`。note 声明 IAS 2 lower of cost and NRV 的重算辅助、无税务 / 过账 / 判断。`available False` 时给出 reason。
- 候选：`write_down_required > 0.005` 且 ≥ performance materiality（materiality 可用时）→ candidate `rule: "INV-NRV"`，title `Inventory NRV write-down indicated`，amount = write_down，severity ≥ overall → High 否则 Medium；rationale 含 cost / NRV / write-down / affected count；source_file = listing；locator `inventory listing NRV test`。

## 2. 应收 ECL 指示（`_ecl_indication`）

- 输入：`ar_aging` 数据集。列：outstanding（outstanding / amount / balance / total / value）；账龄 bucket（ageing_bucket / ageing bucket / age_bucket / age bucket / bucket / ageing / aging）或 days overdue（days_overdue / days overdue / overdue_days / days past due）。两者都无则 `available False`。
- **固定 illustrative rate matrix**（非 IFRS 9 计量）：`current / 0-30 → 1%`，`31-60 → 5%`，`61-90 → 10%`，`91-180 or over 90 → 25%`，`over 180 → 50%`。bucket 文本规范化（去空格/下划线，支持 `90+`、`over90`、`>90`、`91-180`、`61-90`、`31-60`、`0-30`/`current` 等）；days overdue ≤30→0-30，≤60→31-60，≤90→61-90，≤180→91-180，>180→over 180。无 bucket 文本且无 days → 计入 current（并计 `unbucketed_items`）。
- 输出 `result.ecl_indication = {available, file, items_count, receivables_total, required_allowance, weighted_rate_pct, buckets[{bucket, outstanding, rate_pct, allowance}], unbucketed_items, rates_pct, status: "Indicative allowance computed", note}`；note 明确 illustrative rates only、无前瞻信息 / PD / LGD 建模、不是 IFRS 9 ECL 计量，需以实体 ECL 模型替换。
- 候选：`required_allowance ≥ performance materiality`（且 >0）→ candidate `rule: "AR-ECL"`，title `Indicative ECL allowance on receivables`，amount，severity ≥ overall → High 否则 Medium；source_file / locator `AR ageing ECL indication`。低于 PM 仅显示在 Substantive Tests，不生成 candidate（避免既有低额场景噪声；例如现有 30,000 AR 账龄 ECL 1,420 < PM 1,500，不产生候选）。

## 3. 银行余额调节重算（`_bank_reconciliation` + 新数据集 `bank_reconciliation`）

- 新数据集 `bank_reconciliation`：`entry.DATASET_LABELS["bank_reconciliation"] = "Bank reconciliation"`；entry 文件名关键词（bank_recon / bank recon / bank_reconciliation / bank reconciliation，排在 bank_statement 之前）；header-shape 检测（outstanding + cheque/check/deposit + balance）；real analytics `_classify_dataset` fn_map（同样先于 bank_statement）与 header 加分（45）。validate warning 比较数据集列表包含它。
- 解析两种形状：
  1. 单行/多行宽表：`bank_balance` / `bank_statement_balance` + `outstanding_deposits`（或 receipts / credits）+ `outstanding_cheques`（或 checks / payments / debits）+ `book_balance` / `cash_book_balance`；
  2. 明细表：`item_type / type / item / description` + `amount / value`，按 item 文本分类（bank balance、outstanding deposit/receipt/credit、outstanding cheque/check/payment/debit、book/cash book/ledger balance）。
- 计算：`adjusted_bank_balance = bank_balance + outstanding_deposits − outstanding_cheques`；book balance 缺失时回退到试算表 `Cash and cash equivalents`（`book_source = "trial balance cash and cash equivalents"`，否则 `"bank reconciliation document"`）；`difference = adjusted − book`；`|difference| ≤ 0.01 → Agrees` 否则 `Difference`；无 book balance → `Book balance not available`。
- 输出 `result.bank_reconciliation = {available, file, bank_balance, outstanding_deposits, outstanding_cheques, adjusted_bank_balance, book_balance, book_source, difference, status, note}`；note 提示复核未达账项、未入账银行费用/利息、时间性差异。
- 候选：`status == Difference` → candidate `rule: "BANK-REC"`，title `Bank reconciliation difference`，amount = |difference|，severity ≥ PM → High 否则 Medium；source_file / locator `bank reconciliation recomputation`（银行调节差异无论大小都应跟进）。

## 4. 输出 / 界面

- `result.inventory_nrv / ecl_indication / bank_reconciliation`；summary 新增 `inventory_nrv_available / write_down`、`ecl_indication_available / allowance`、`bank_reconciliation_available / status / difference`；Summary sheet 行；**`Substantive Tests` 工作表追加三个分区**（不变 29 sheets）；memo 分别追加 Inventory NRV / Receivables ECL indication / Bank reconciliation recomputation 三段；`/real` Statements 新增 **Other substantive tests** 面板（Inventory NRV 表 + ECL bucket 表 + bank rec 汇总）+ Overview chips（Inventory NRV / ECL indication / Bank reconciliation）。
- `_analyze_supporting_datasets` 的 inventory 分支改进：优先取 carrying/value/amount/total（排除 unit/per），否则当存在数量列且成本为单价（unit_cost / cost per unit）时计算 `Σ qty × unit_cost`，否则 col_sum 成本列；避免把 unit_cost 直接相加（此前会得出错误合计）。现有带 value 列的 listing 行为不变。

## 5. 验证（39/39）

- 扩展 v0.28 新场景 **Substantive & Vouch Ltd**，增加上传：
  - `Inventory_listing_2025.csv`：A Widget A qty 200 unit_cost 50 NRV 30；B Widget B qty 500 unit_cost 20 NRV 25 → cost 20,000 / NRV 18,500 / write-down 4,000 / affected 1（Widget A）→ candidate INV-NRV 4,000 High；supporting inventory computed_total 20,000 = TB 20,000 Agrees。
  - `AR_ageing_2025.csv`：Alpha 10,000 90+；Beta 20,000 0-30 → ECL 2,500 + 200 = 2,700（weighted 9.0%）→ candidate AR-ECL 2,700 High；buckets `[("current / 0-30", 20000, 1.0, 200), ("91-180 or over 90", 10000, 25.0, 2500)]`；supporting ar_aging 30,000 Agrees。
  - `Bank_reconciliation_2025.csv`：bank 130,000 / deposits 5,000 / cheques 15,000 / book 118,000 → adjusted 120,000 / difference 2,000 / Difference → candidate BANK-REC 2,000 High；上传 meta dataset = bank_reconciliation。
  - 断言：result 字段、summary 7 字段、candidates 三条（title / amount / High）；`_sheets` 29；`Substantive Tests` 行（Items tested 2 / Write-down indicated 4000 / Widget A 行 / Receivables total 30000 / Indicative allowance 2700 / Weighted rate 9.0 / bucket 行 / Bank statement balance 130000 / Outstanding deposits 5000 / Outstanding cheques 15000 / Adjusted 120000 / Book 118000 / Book balance source / Difference 2000 / Status Difference）；memo 三段；`engine_version` 14 → 15（4 处）。
- 既有 AR ageing 场景（ar_real）ECL 1,420 < PM 1,500 → 不生成 AR-ECL candidate，既有 candidates_total 9 等断言不变；Ecl indication 仅在 sheet/memo/summary 追加说明。
- 手测 probe（Substantive Two Ltd）结果一致；`ast.parse`、`node --check web/real.js web/home.js web/app.js`、CJK/BOM 扫描通过；版本 **0.29.0 / `AAF/0.29`**；`ENGINE_VERSION = 15`；29 sheets；合成 #10 不变。

## 6. 仍未处理（review backlog）

- 收入截止性测试（GL + 发票/交付日期交叉）、租赁负债表重算、税会调整（法定税率与 ETR 差异）、持续经营 / 期后事项数据驱动压力测试；
- 完整 IFRS 披露附注；对外发送函证 / 客户请求；复杂合并（间接持股、商誉、递延税）；管理建议书 / 管理层声明 / KAM 草稿；多列 / 跨页表格结构解析；法域本地化（按用户要求暂不做）。
- ECL 为 illustrative 固定矩阵（不是 IFRS 9 计量）；NRV 取上传 listing 的 NRV 列（未建模可变现费用 / 完工成本）；银行调节依赖上传的未达账项表；均为重算辅助，不是审计结论 / 不是审计意见 / 不签字。
