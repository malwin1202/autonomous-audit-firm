# ADR 0041 — v0.31.0：后续回款匹配（subsequent_receipts）+ IFRS 披露草稿大纲（IFRS Disclosures，30 sheets）

- 日期：2026-12-30
- 状态：Accepted
- 背景：外部 review backlog 的剩余两项可纯本地确定性落地的工作：后续回款验证（receivables existence / recoverability）与更完整的 IFRS 披露（目前有限 notes + 条件注，缺整套披露大纲）。复杂合并、对外发函、多列跨页表格与法域本地化仍未做（见 §6）。

## 1. 后续回款匹配（`_subsequent_receipts` + 新数据集 `subsequent_receipts`）

- 新数据集：`entry.DATASET_LABELS["subsequent_receipts"] = "Subsequent receipts"`；entry 文件名关键词（subsequent_receipt / subsequent receipt / customer_receipt / customer receipt / ar_receipts / receipts_ / cash_receipt）与表头检测（customer/debtor/payer + receipt/payment_date + amount）；real analytics `_classify_dataset` fn_map + header 45 分；validate warning 列表。
- 解析：`customer`（customer/debtor/payer/client/name）、`receipt_date`（receipt_date/payment_date/date）、`amount`（amount/received/value）、可选 `invoice_no`。只取 receipt_date > year_end 的回款；≤ year_end 计入 `prior_to_year_end_count`。
- 匹配：按规范化客户名（小写、去非字母数字）与 `ar_aging` 客户匹配（互相包含）；输出 `{customer, date, amount, invoice, ar_outstanding, fully_settled}`；`fully_settled` 当 receipt amount ≥ outstanding − 0.01。无匹配 → `unmatched`。
- 输出 `result.subsequent_receipts = {available, file, year_end, receipts_count, post_year_end_count, prior_to_year_end_count, total_received, matched_count, unmatched_count, matched[], unmatched[], note}`；无 post year-end 回款 → unavailable + reason。无 candidate（回款是佐证 / 跟进，不是异常候选）。
- 输出位置：summary `subsequent_receipts_available / matched / unmatched / total`；Summary sheet 行；Substantive Tests sheet `Subsequent receipts` 分区（逐项表 + Matched / Unmatched）；memo 段；`/real` Other substantive tests 面板分区 + Overview chip。

## 2. IFRS 披露草稿大纲（`_build_ifrs_disclosures` + 新 sheet `IFRS Disclosures` → 30 sheets）

- 输入：engagement（framework / year_end / currency）、notes、supporting datasets、consolidation、lease_recalc、tax_reconciliation、going_concern、subsequent_events、documents count。
- 输出 `result.ifrs_disclosures = {available, framework, year_end, currency, documents_registered, sections[], section_count, note_count, missing[], status: "Draft disclosure outline - not a complete IFRS disclosure set and not an audit opinion", note}`；每个 section `{ref, title, status, text?, lines?}`：
  - D-01 Statement of compliance (draft)（framework；management 未确认合规；系统不能得出合规结论）；
  - D-02 Significant accounting policies (draft outline)（7 项政策大纲：Basis of preparation / Revenue IFRS 15 / Leases IFRS 16 / PPE IAS 16 / Inventories IAS 2 / Financial instruments IFRS 9 / Income tax IAS 12；policy text 需 engagement team 输入）；
  - D-03 Going concern（going_concern level / flags / note）；
  - D-04 Events after the reporting period（仅 subsequent_events available：significant mentions 列表或 post year-end dates noted）；
  - D-05 Related party disclosures（有 related_party listing → 需披露与公允性评估；否则未编制）；
  - D-06 Leases（仅 lease_recalc available：leases / expected PV vs TB / status；maturity / variable payments 不可得）；
  - D-07 Income tax reconciliation（有 tax_reconciliation → expected/actual/diff；否则 statutory rate not provided）；
  - D-08 Commitments and contingencies（not derivable；需 legal confirmation / management representation）；
  - D-09 Consolidation and NCI（仅 consolidation available：entities / parent / NCI；not statutory consolidation）；
  - D-10 Notes index（现有 draft notes ref / title 清单 + count）。
- `missing` 固定列出 10 类仍需人工输入的披露区（完整政策文本 / 判断与估计 / 股份支付与 EPS / 分部与收入分解 / 金融工具风险与 ECL 模型 / 递延税明细 / 企业合并商誉 / 关联方交易明细 / 或有事项承诺担保 / 母子公司与集团披露）。
- 输出位置：result `ifrs_disclosures`；summary `ifrs_disclosures_available / ifrs_disclosures_sections`；Summary sheet 行；**新 sheet `IFRS Disclosures`**（`Substantive Tests` 之后、`Adjusting Journals` 之前）→ **30 sheets**（内容：说明 / status / framework / year end / currency / sections 列表 / missing 清单）；memo 段；`/real` Statements `IFRS-style disclosures (draft)` 面板（sections + 可折叠 missing）+ Overview chip。
- 边界：不是完整 IFRS 披露集，不替代完整附注 / 会计政策 / 判断与估计；不构成合规认证或审计意见。

## 3. 验证（39/39，30 sheets）

- 既有断言：sheet 数 29 → 30（sh9 / sh10 / sh11 / sh13 / sh15 / sh16 / sh17 / sh15_wf 共 8 处）；sh9[-10:] / sh13[-9:] / sh16[-7:] / sh17[-7:] 切片含 `IFRS Disclosures`；`engine_version` 16 → 17（4 处）。
- 扩展 **Substantive & Vouch Ltd**：上传 `Subsequent_receipts_2026.csv`（Alpha 2026-01-20 4,000 INV-A1；Beta 2026-02-01 20,000 INV-B1；Gamma 2026-03-01 3,000 INV-G1；Beta 2025-12-15 500 INV-OLD）→ dataset subsequent_receipts；`subsequent_receipts` receipts_count 4 / post 3 / prior 1 / total 27,000 / matched 2（Alpha 4,000 outstanding 10,000 not fully；Beta 20,000 outstanding 20,000 fully） / unmatched 1（Gamma 3,000）；summary 4 字段；sheet 行；memo `Subsequent receipts test: 3 receipt(s) after year-end totalling 27,000.00; 2 matched to AR ageing customers, 1 unmatched and requiring follow-up.`；disclosures available / framework / year_end / currency / section_count 7 / note_count = notes.count / missing 10 / sections refs [D-01, D-02, D-03, D-05, D-07, D-08, D-10]；D-01 / D-02 政策 7 项断言；summary ifrs fields；`IFRS Disclosures` sheet 行（D-01 / D-02 / D-05 / D-10 / missing 行）；memo `IFRS-style disclosure outline (draft; not a complete IFRS disclosure set): 7 draft section(s)`。
- **Cutoff Lease Tax Ltd**：disclosures section_count 9（含 D-04 后续事项 / D-06 leases）；D-04 文本含 subsequent-event mention；D-06 含 expected PV；summary ifrs sections 9；`subsequent_receipts` unavailable（无数据集）。
- 手测 probe（Disclosure Probe Ltd）同；`ast.parse`、`node --check web/real.js web/home.js web/app.js`、CJK/BOM 扫描通过；版本 **0.31.0 / `AAF/0.31`**；`ENGINE_VERSION = 17`；30 sheets；合成 #10 不变。

## 4. 仍未处理（review backlog）

- 复杂合并：间接持股 / 商誉 / 递延税 / 合并现金流量表；
- 对外流程：函证 / 客户请求的发送与回收仍依靠人工发送；回函只核对已收到（平台保持本地、不发送邮件）；
- 多列 / 跨页表格的 PDF / Excel 结构解析；
- ECL 仍 illustrative 固定矩阵（非 IFRS 9 计量）；NRV 取 listing 列；折旧仅直线法；税会仅简单 rate reconciliation；持续经营仅指标 + 敏感性（非 ISA 570）；收入截止只比 journal date 与 document date；后续回款按客户名匹配 AR ageing；
- 完整 IFRS 附注全文 / 会计政策 / 判断与估计仍需人工；
- 法域本地化按用户要求不做。
- 不是审计意见 / 非法定审计档案，不签字；报告草稿 / 披露大纲均为草稿，需 human partner 审阅签署；合成 #10 不变。
