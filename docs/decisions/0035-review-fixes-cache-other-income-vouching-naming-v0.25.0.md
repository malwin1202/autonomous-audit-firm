# ADR 0035 — v0.25.0：复核修复——分析缓存指纹失效 / 提交自动重算、Other income 与 Revenue 分离、Finance charges 归类、vouched → possible match（待核销）

- 日期：2026-12-30
- 状态：Accepted
- 背景：外部 review（针对已提交 v0.23.0 `af54689`）指出两处必须先修的问题与若干口径问题：（1）上传变化不触发分析重算、缓存只看 engine_version；（2）Revenue 把 Other income 也算进去，导致毛利率 / 费用率 / 收入 materiality 基准偏高；（3）`vouched` 用词过强；（4）Finance charges 被归为 operating expenses；（5）现金流量表为估算、小额差异仍显示 balanced；（6）quick ratio 未扣预付款。本版全部修复并保留 review 指出的后续 backlog。

## 1. 分析缓存指纹 + 失效 + 提交时自动重算

- `real_analytics._uploads_fingerprint(conn, engagement_id)`：对 `entry_uploads` 的 `(id, sha256, status, status_detail, size_bytes, stored_rel, LENGTH(text_excerpt))` 排序后做 SHA-256；`result["uploads_fingerprint"]` 随结果保存。缓存命中条件改为 `engine_version == ENGINE_VERSION` **且** `uploads_fingerprint` 相同；不一致则重算（`cached=False`）。
- `entry.invalidate_analytics(conn, draft_id=None, engagement_id=None)`：删除 `entry_analytics` 中对应 engagement 的缓存行；在 `update_draft`、`add_upload`、`delete_upload` 后调用（committed draft 本来禁止修改/删除，仍做防未来变化的兜底）。
- `server.py` POST `/api/entry/drafts/{id}/commit`：提交成功后立即调用 `real_analytics.get_analytics(conn, eng_id, refresh=True)`（非致命，异常不影响 commit）——提交即完成首次分析，首页 `[REAL]` 卡片直接是 `Analytics ready`，无需先打开页面。
- `ENGINE_VERSION = 11`。

## 2. Revenue 与 Other income 分离（IFRS 15 口径）

- 分类关键词：新 `_OTHER_INCOME_WORDS = (other income, other operating income, interest income, rental income, dividend income, investment income, gain on disposal, gain on sale, gain on disposal of, foreign exchange gain, exchange gain, miscellaneous income, sundry income, fair value gain, share of profit)`；`_INCOME_WORDS` 仅保留 revenue / sales / turnover / service income / fee income / commission income。`_classify_account_base` 在 income 之前先识别 other_income（type 与 name 两条路径；排除 cost of / expense / deferred income）。
- `_key_figures`：新增 `other_income = -total("other_income")`；`pbt = revenue + other_income - cogs - expenses - dep - fin`；返回 `other_income`；`revenue` 仅 income 类。**materiality 的 revenue 基准只取 Revenue**（示例 Revenue 1,000,000 + Other income 50,000 → benchmark_amount 1,000,000，overall 10,000，而非 10,500）。
- `_statement_core`：`pl.other_income` 单独列示（在 Revenue 下）；`gross_profit = revenue - cogs`（不含 other income）；`operating_profit = gross_profit + other_income - opex - dep`；`pbt = operating_profit - finance_costs`；利润不变。check 名更新为 `Operating profit = gross profit + other income - operating expenses - depreciation and amortisation` 并显示 other income 金额；`pl_detail` 包含 other_income（取负 net）。
- 下游：`_analytical_review` 在 other_income 本期或上期非零时增加 `Other income` 行（零值场景仍 22 行）；`_apply_adjustments` changes 增加 `Other income`；`_build_notes` 增加 `Other income` 附注（存在时）；`_xbrl_pl_facts` 在 other_income 非零时增加 `OtherIncome` fact（默认场景仍 22 facts）；`_MA_KEYS` / `_tb_map_from` 支持 other_income；Financial Statements / Comparative / Consolidation sheet、memo P&L 表、`/real` Statements P&L 表在有 other_income 时显示 Other income 行。
- **Finance charges**：`_classify_account` 的 finance 关键词扩展到 `finance cost(s) / finance charge(s) / interest expense / interest paid / interest payable / bank interest / borrowing cost(s) / loan interest / interest on borrowings`，并按 `name + " | " + type_raw` 匹配；`Finance charges`（type Expenses）归为 `finance`（不再进 operating expenses）→ operating profit 与 interest cover 正确（示例 operating_profit 450,000、finance_costs 20,000、pbt 430,000、interest cover 22.5x）。
- **Quick ratio**：改为 `(current assets − inventories − prepayments) / current liabilities`（默认无预付款场景数值不变）。

## 3. `vouched` → possible match / pending vouching（避免被当作已取得审计证据）

- `_match_sample_support`：每项 `supported` → `possible_match`；`sampling.vouched / vouch_gap` → `sampling.possible_matches / pending_vouching`；note 改为 "Possible matches only: ... A match is a lead, not audit evidence of occurrence; items without a match remain pending vouching to source documents."
- `summary`：`sampling_vouched / sampling_vouch_gap` → `sampling_possible_matches / sampling_pending_vouching`（旧键删除）。
- Sampling sheet：行 `Possible matches to extracted document facts (leads only; not vouched)`（`X / Y`）；列表头 `Possible match (pending vouching)`；无匹配单元格 `No possible match`；Summary sheet 行 `Sampling possible matches / pending vouching (leads only; not vouched)`。
- memo：`Sample vouching (possible matches only, pending vouching): X of Y sampled journal(s) have a possible document match ...; Z remain pending vouching. A possible match is a lead, not audit evidence of occurrence.`
- `/real` Journal Analytics sampling 面板：`Possible matches / pending vouching` 行与 `Possible match (pending vouching)` 列；文案注明 leads only, not vouched evidence。

## 4. 现金流量表估算标识与平衡判定

- `_build_cash_flow` 返回新增 `estimated: true`、`within_trivial_tolerance`、`presentation_note: "Derived / estimated indirect-method cash flow statement (not prepared by management) - see assumptions."`（保留 assumptions 说明）。
- `balanced` 改为严格 `abs(diff) <= 0.01`（不再因差异 ≤ 5% overall materiality 就显示 balanced）；`within_trivial_tolerance` 单独标示（≤ clearly trivial）供参考；Reconciliation sheet / 勾稽 check 仍显示 difference。

## 5. 测试（39/39）

- 既有 test_07 断言更新为 `possible_match / possible_matches / pending_vouching`、`sampling_possible_matches / sampling_pending_vouching`、新 sheet/memo 文案；`engine_version` 断言 10 → 11（共 4 处）。
- 新场景 **Other Income & Cache Ltd**：TB（Revenue 1,000,000；Other income 50,000；COGS 400,000；Opex 200,000；Finance charges 20,000（type Expenses）；Tax 100,000；Balance：Cash 700,000 / AR 100,000 / PPE 300,000 / Borrowings 400,000 / Payables 100,000 / Share capital 270,000）：
  - `pl` = revenue 1,000,000 / other_income 50,000 / gross 600,000 / operating 450,000 / finance 20,000 / pbt 430,000 / tax 100,000 / profit 330,000；checks 全过且包含新 operating check 名称；
  - 分类：Revenue=income、Other income=other_income、Finance charges=finance；
  - materiality：benchmark revenue、benchmark_amount 1,000,000、overall 10,000、performance 7,500、trivial 500；
  - ratios：gross 60.0 / operating 45.0 / net 33.0 / interest cover 22.5；
  - notes 13 条含 Other income；Financial Statements sheet 含 `["Other income", 50000.0]`；XBRL 实例含 `OtherIncome`；memo 含 Other income / 50,000.00；
  - 缓存：commit 后首次 GET `cached: True`、`uploads_fingerprint` 存在；直改 `entry_uploads.sha256` 后 GET `cached` 不为真且指纹变化；`entry.invalidate_analytics(engagement_id=...)` 删除缓存行；之后 GET 重新计算（`cached` 不为真）。
- `ast.parse`、`node --check web/real.js web/home.js web/app.js`、CJK/BOM 扫描通过。

## 6. 未在本版处理（review backlog，诚实记录）

- PDF / DOCX / 扫描件管理账户或财报的**数字解析**（数字尚不进报表；OCR 仅证据文本 / facts）。
- 科目映射确认界面与覆盖（当前仍为关键词 / 类型启发式，本版修正 Other income / Finance charges 关键词，但没有低置信度确认 UI）。
- 例外事项处置流程（open → replied → evidence cleared → reviewer sign-off）。
- 凭单多要素核对（日期、对手方、PO、后续回款）。
- 抽样评价与错报推断（样本结果评价、推断错报、汇总未更正错报）。
- 更多实质性程序（折旧重算、租赁表、减值 / ECL、存货 NRV、收入截止、银行余额调节、税会调整）。
- 持续经营 / 期后事项的数据驱动压力与敏感性。
- 完整 IFRS 披露附注、对外发送函证 / 请求、复杂合并结构、管理建议书 / 管理层声明 / KAM 草稿。
- 法域本地化（用户要求暂不做）。
- 仍不是审计意见 / 法定审计档案，不签字；模型输出仅 assistive；合成 #10 与固定口径不变。
