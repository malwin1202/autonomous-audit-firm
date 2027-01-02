# ADR 0029 — 真实数据自动化第五批：多主体合并（FX 折算 / NCI / 抵销）与 XBRL 草稿实例（v0.19.0）

- 日期：2026-12-30
- 状态：Accepted
- 背景：v0.18.0 之后用户再次追问"合并、外币、OCR、XBRL、法域本地化为什么不做完？"。其中**合并 + 外币折算**与**XBRL 草稿**可以在现有约束内落地，前提是把缺失的输入显式化（集团结构 / 汇率 / 抵销分录），而不是靠猜测。本 ADR 在 `app/real_analytics.py`（engine_version 7）、`app/entry.py`、`app/server.py`、`web/real.js` 实现两项；OCR 与法域本地化仍明确不做（原因见下）。

## 决定与落地

1. **新数据集：集团结构 / 汇率 / 抵销分录**
   - `entry.DATASET_LABELS`：`group_structure = "Group structure / ownership"`、`fx_rates = "FX rates"`、`eliminations = "Consolidation eliminations"`；模板包新增 `Group_structure_template.csv`（entity, parent, ownership_pct, functional_currency）、`FX_rates_template.csv`（currency, closing_rate, average_rate）、`Consolidation_eliminations_template.csv`（entity, account_name, account_type, debit, credit, description）。
   - 识别（`entry._analyze_table` 与 `real_analytics._detect_dataset`，文件名 + 表头形状）：group_structure（group_structure / ownership / shareholding / subsidiaries；表头 entity/subsidiary + parent/ownership/holding）；fx_rates（fx_rates / fx rates / exchange_rate / currency_rates；表头 currency/ccy + rate + closing/close/spot）；eliminations（elimination / consolidation_adjust；表头 elimin + debit + credit）。
   - validate 对三类文件的 warning：`recognised as ... — used for the group consolidation (FX translation / elimination entries) when a group structure with at least two entity trial balances is present.`。

2. **多主体实体识别（`_entity_name` + `compute_analytics.entity_tbs`）**
   - 所有当前期 TB 表（非 prior）都被 `_parse_tb` 解析为候选实体 TB；主实体仍为第一个（不动原有 `tb` / `statements` 逻辑）。
   - 实体名称从文件名 / sheet 名推导：去掉 `TB` / `Trial balance` / `FY2025` / 20xx 等 token（如 `TB_Subsidiary_A_FY2025.csv` → `Subsidiary A`），空则回退 sheet 或文件名。

3. **合并（`_build_consolidation(entity_tbs, all_tables, eng)`）**
   - 仅当上传 group_structure 且**至少两个实体 TB**通过名称匹配到结构时才 `available: true`；否则保持 `available: false`，并在有多余 TB 或缺失 TB 时把说明写入 `notes`（同时进入 `warnings`，前缀 `Consolidation:`）。
   - 实体匹配：规范化名称相等 / 包含；根实体（无 parent 或 parent 不在列表）若没有匹配 TB，则把第一个未匹配 TB 视为母公司 TB（记录说明）；其余未匹配 TB 被排除并说明；结构中有但无 TB 的实体也说明。
   - 结构表列：`entity`、`parent`、`ownership_pct`（`80` 或 `0.8` 均视为 80%；带 `%` 直接取百分数；clamp 0–100）、`functional_currency`（默认列报币种，取 engagement currency 前 3 位大写）。
   - 汇率表列：`currency`、`closing_rate`、`average_rate`（缺失时 = closing）；可选 `equity_rate`（记录但本期未用于折算）。列报币种 = engagement currency。
   - **外币折算（`_translate_accounts`）**：P&L 类科目（income / cogs / expense / depreciation / finance / tax）按 average rate，其余（资产 / 负债 / 权益）按 closing rate；折算后借贷差额以权益科目 `Translation reserve`（CTA，code `FXCTA`）补平（贷方余额 = 差额），使每个实体折算后 TB 平衡。功能币种 = 列报币种的实体不折算（rate 1.0，CTA 0）。**缺少某币种汇率**：按 1.0 折算 + 说明 "FX rate for EUR was not provided - 1.0 assumed; the translation for '...' is not meaningful." + warning + sufficiency Moderate。
   - **抵销分录（`_parse_eliminations`）**：列 entity、account_name、account_type、debit、credit、description；每行转为 `net = debit − credit` 的科目（class 由 `_classify_account(account_name, account_type)` 判定），追加到合并科目集合；校验借方合计 = 贷方合计（差异 > 0.01 → 说明 + 合并 checks 中新增 "Consolidation elimination entries balance (debits = credits)" 不通过）。例：抵销内部应收/应付：Cr Trade receivables 10,000（减少资产）+ Dr Trade payables 10,000（减少负债）。
   - **合并报表**：合并科目集合 = 各实体折算后科目 + 抵销科目 → `_statement_core` → 合并 SFP / P&L / 5 项勾稽（+ 抵销平衡 check）；注明合并只是 shadow schedule。
   - **NCI**：仅直接持股（对每个非母公司与 ownership < 100 的子公司）：`NCI net assets = 折算后净资产 × (1−ownership)`；`NCI profit = 折算后利润 × (1−ownership)`；合并权益展示 `equity.has_nci`、`non_controlling_interests`、`owners_of_parent = 总权益 − NCI`；合并 P&L 增加 `profit_attributable_to_nci` 与 `profit_attributable_to_owners`。不做分步收购、商誉、公允价值调整、逆算/顺算未实现利润抵销、税务影响（note 明确）。
   - `consolidation = {available, structure_found, parent, entity_count, entities[{entity, role, parent, ownership_pct, functional_currency, closing_rate, average_rate, translated, file, total_assets, net_assets, profit, cta, nci_net_assets, nci_profit}], eliminations{rows, debit_total, credit_total, balanced, items}, fx{presentation_currency, rates_used, missing, cta_total}, nci{total, profit_share, entities}, consolidated{sfp, pl, checks, all_checks_passed}, notes, tb_files, note}`。
   - `summary` 新增 `consolidation_available`、`group_entities`、`nci_total`、`nci_profit_share`、`fx_cta_total`、`eliminations_balanced`；result 新增 `consolidation`。
   - 附注：合并可用时追加一条 `Group consolidation and non-controlling interests`（NCI 净资产、NCI 利润、CTA、抵销分录借贷合计与是否平衡；单期场景 notes 14 → 15 条）。
   - `Sufficiency` 规则：结构已上传但未形成合并 → Minor；FX 缺汇率 → Moderate "Foreign exchange translation"；抵销不平衡 → Moderate "Group consolidation"；结构中有实体缺 TB → Minor。
   - `_sheets`：新增 **Consolidation** sheet（位于 Comparative 之后）→ 工作簿 **23 sheets**；Summary 增加合并 / NCI / CTA / XBRL 行；memo §5 增加 `Group consolidation: ...` 段落。
   - `web/real.js`：Statements tab 增加 Group consolidation 面板（实体表：ownership / currency / closing / average / assets / net assets / profit / CTA / NCI；合并摘要表；notes）；Overview 增加 `Group consolidation` chip（仅当 available）。

4. **XBRL 草稿实例（`_xbrl_pl_facts` / `_xbrl_sfp_facts` / `_xbrl_info` / `xbrl_instance` + `GET /api/entry/engagements/{id}/instance.xbrl`）**
   - 基于主报表（单实体 `statements`，不取合并）生成 XBRL 2.1 草稿实例 `Draft_IFRS_Instance.xbrl`（content-type `application/xml; charset=utf-8`）：
     - 命名空间：xbrli、ifrs-full（`https://xbrl.ifrs.org/taxonomy/2024-03-27/ifrs-full`）、iso4217、link、xlink；`<link:schemaRef>` 指向 IFRS taxonomy XSD（仅引用，不随包验证）；XML 注释声明 "Draft XBRL 2.1 instance for shadow review. Limited core IFRS taxonomy mapping; not validated, not filed, not an audit opinion. Notes are not tagged."
     - contexts：本期 duration（1 Jan – year end）与 instant（year end）；有比较期时增加上期 duration 与 instant；entity identifier：scheme `http://autonomous-audit-firm.local/entity-id`，值为客户名 slug（非注册编号）；unit：`u-<CCY>` = iso4217:<engagement currency>。
     - 元素（18 个核心概念，PL 7 + SFP 15 视余额而定）：Revenue、CostOfSales、GrossProfit、FinanceCosts、ProfitLossBeforeTax、IncomeTaxExpenseContinuingOperations、ProfitLoss；Assets、NoncurrentAssets、CurrentAssets、CashAndCashEquivalents、TradeAndOtherReceivables、Inventories、PropertyPlantAndEquipment、Liabilities、NoncurrentLiabilities、CurrentLiabilities、TradeAndOtherPayables、Borrowings、LeaseLiabilities、ShareCapital、RetainedEarnings、Equity。`decimals="-2"` 当金额为整百，否则 `decimals="2"`；数值保留两位小数。**不含** operating expenses / D&A / 其他综合收益 / 权益变动 / 附注 / 会计政策 / 分部 / 税项调节等（无把握的 taxonomy 元素不硬编）。
   - `xbrl = {available, standard, facts, prior_facts, contexts, endpoint, note}` 写入 result；summary 新增 `xbrl_available`、`xbrl_facts`（本期 + 上期）。memo §5 增加 `Draft XBRL instance: N current-period fact(s) and M prior-period fact(s) ...`。
   - `web/real.js` 顶部操作区新增 `Request letter (.docx)` 与 `Draft XBRL (.xbrl)` 下载按钮。
   - 明确边界：不是经校验的 XBRL、不是 iXBRL、没有 taxonomy 验证、没有附注 tagging、不向任何监管机构报送；实体标识非官方编号。

5. **OCR 与法域本地化（本批不做，原因）**
   - **OCR**：需要第三方引擎（Tesseract 等）或系统 WinRT OCR，与"本地确定性、不联网、无额外依赖、电脑白痴双击即用"的约束冲突；识别错误会直接污染数值型分析。平台保持：扫描 PDF 登记为 Evidence only，不猜内容。若用户接受安装本地 OCR 引擎，可在后续加"可选 OCR 适配器"（默认关闭、仅在检测到本地引擎时启用）。
   - **法域本地化**：每个法域（如马来西亚 MFRS / Companies Act 2016、新加坡 SFRS(I)、英国 UK-adopted IFRS、香港 HKFRS 等）的法定报表格式、税务、披露与审计报告要求各不相同，且需要持续维护与本地专业确认；平台目前刻意保持法域中立（合成 engagement 的 `jurisdiction` 默认 International），真实数据以用户在向导中选择的 framework / currency 为准。要做"完整法域本地化"必须先由用户选定 1 个法域并确认范围；当前只提供法定/注册要求未评估的提示（草稿附注与 XBRL note 均声明）。

## 边界 / 仍不做

- 仍不是审计意见、不是法定审计档案、不签字；`markers` 不变；L4 人类合伙人门不变。
- 合并是 **shadow-review schedule**，不是法定合并：仅直接持股、无商誉 / 公允价值调整 / 分步收购 / 逆算顺算未实现利润抵销 / 递延税 / 合并权益变动表；权益按 closing rate 折算（无历史汇率）；外币折算差额以 CTA 补平；抵销依赖用户上传的抵销分录表。
- XBRL 仅有限核心元素映射的草稿实例，未做 taxonomy 校验、无附注/政策/维度；不构成报送文件。
- 无 OCR、无法域本地化、无完整附注、无合并现金流量表（合并报表只含合并 SFP / P&L）、无多币种现金流量表重述。
- 合成 demo #10 口径与产物不变。

## 验证

- unittest 39/39 OK（断言并入 `test_07`）：
  - **Group Ltd**（`TB_FY2025.csv` + `TB_Subsidiary_A_FY2025.csv`（EUR：Cash 56,000、AR 20,000、Revenue 50,000、Opex 30,000、Tax 2,000、RE 58,000）+ `Ownership_2025.csv`（Parent 100 USD；Subsidiary A 80 EUR）+ `FX_rates_2025.csv`（EUR closing 1.10 / average 1.08）+ `Consolidation_eliminations_2025.csv`（Cr Trade receivables 10,000 / Dr Trade payables 10,000））：数据集识别 trial_balance / group_structure / fx_rates / eliminations 及对应 warnings；consolidation available、parent Parent、2 entities；Subsidiary A：80%、EUR、1.1 / 1.08、translated True、file `TB_Subsidiary_A_FY2025.csv`、total_assets 83,600、net_assets 83,600、profit 19,440、cta 360、nci_net_assets 16,720、nci_profit 3,888；Parent translated False、assets 250,000、NCI 0；fx missing []、cta_total 360、rates_used EUR 1.1/1.08；eliminations rows 2、debit 10,000、credit 10,000、balanced True；NCI total 16,720、profit_share 3,888、Subsidiary A nci_pct 20；合并 P&L：revenue 254,000、COGS 50,000、GP 204,000、opex 92,400、D&A 10,000、operating 101,600、finance 5,000、PBT 96,600、tax 7,160、profit 89,440、profit to NCI 3,888、to owners 85,552；合并 SFP：assets 323,600、liabilities 100,000、equity 223,600、owners 206,880、NCI 16,720、has_nci True、balanced；6 项 checks 全过（含 "Consolidation elimination entries balance"）；warning 含 "Consolidation: Trial balance 'TB_FY2025.csv' was treated as the parent entity 'Parent'"；summary consolidation_available / group_entities 2 / nci_total 16,720 / nci_profit_share 3,888 / fx_cta_total 360 / eliminations_balanced True；notes 15 条，N-15 "Group consolidation and non-controlling interests" lines 16,720 / 3,888 / 360 / 10,000（detail "2 entries; balanced"）；`_sheets` 23 sheets，Consolidation 位于 Comparative 之后，含 Revenue 254,000、Total assets 323,600、Equity attributable to owners 206,880、NCI 16,720、Balances Yes、Subsidiary A 实体行；memo 含 "Group consolidation: 2 entities consolidated into USD; revenue 254,000.00; profit for the year 89,440.00 (attributable to non-controlling interests 3,888.00)"、total assets 323,600.00、NCI 16,720.00、translation reserve 360.00、elimination entries balanced (2)、"Draft XBRL instance: 22 current-period fact(s) and 0 prior-period fact(s)"、N-15 标题。
  - **XBRL**：`an11["xbrl"]` facts 22、prior_facts 0、contexts 1、note 含 "not validated"；`GET .../instance.xbrl` 200、Content-Type 含 xml、`Draft_IFRS_Instance.xbrl`、`<?xml` 开头、XML 可解析、根 `{http://www.xbrl.org/2003/instance}xbrl`、`ifrs-full:Revenue` = 200000.00（contextRef c-cur-dur、unitRef u-USD、decimals -2）、Assets 250000.00（c-cur-ins）、Equity 140000.00、ProfitLoss 70000.00、22 个 ifrs-full 事实、2 contexts、1 unit，文本含 "Draft XBRL 2.1 instance for shadow review" / "not an audit opinion" / "Notes are not tagged"。
  - **FX Missing Ltd**（Parent USD + Subsidiary A EUR + Ownership，未上传 FX）：consolidation available、fx.missing ["EUR"]、cta_total 0.0、notes 含 "FX rate for EUR was not provided - 1.0 assumed"、warning 含 "Consolidation: FX rate for EUR was not provided - 1.0 assumed"、sufficiency 含 ("Moderate", "Foreign exchange translation")、level Limitations noted、合并 profit_for_year 88,000（70,000 + 18,000 at 1.0）。
  - 单实体回归（无 group 文件）：consolidation unavailable、structure_found False、notes 空、summary 字段不变（notes 14 条、sheets 23）。
- `ast.parse`、`node --check web/real.js web/home.js web/app.js` 通过；CJK / BOM 扫描零命中。
- 版本 0.19.0 / `AAF/0.19`；live 冒烟（集团场景 + instance.xbrl / memo / request-letter / xlsx）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
