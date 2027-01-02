# ADR 0021 — Round 4 复核修复：租赁计量、CJE-04 口径、ETR 口径、supporting evidence 与气候考量（v0.12.0）

- 日期：2026-12-30
- 状态：Accepted
- 触发：`(removed round 4 review notes)`（DSH 独立复核，基线 `e9feaf1` / v0.11.0）
- 范围：只修 P0 / P1 / P2 与本轮最小 C 项；**不改变固定审计结果**：aggregate 306,600 = 180,000 + 123,000 + 3,600；net assets overstatement 101,600；liabilities understatement 205,000；materiality 180,000 / 135,000 / 9,000；7 exceptions；43 main WPs；179 programme procedures（131/41/2/5）；IFRS 61（9/7/1/1/42/1）；ISA 39（13/14/1/5/6）；PBC-20 payroll ledger scope limitation（EX-06 / RV-05）有意保留。

## 1. P0-1 租赁负债：统一为一份自洽的 20 年期租赁合同（不改变利润与汇总错报）

- 合同事实：不可取消期限至 **2037-12-31**；每年 12 月 20 日支付本金 USD 50,000，另按未偿租赁负债余额以 **5.4%**（= 承租人增量借款利率）支付利息；2025 年末剩 12 期本金。
- 2025 滚动：期初 650,000 + 利息 unwinding 35,100 − 已付利息 35,100 − 本金 50,000 = 期末 600,000（2024: 750,000 + 40,500 − 40,500 − 100,000 = 650,000）。
- 财务费用 150,000 = 银行贷款利息 114,900（7.66% × 1,500,000；12 × 9,575）+ 租赁利息 35,100（5.4% × 650,000；12 × 2,925）；2024：139,500（7.75% × 1,800,000）+ 40,500 = 180,000。**利润、PBT、留存收益与汇总错报均不变**。
- 未折现到期分析（Notes 10/16）：within 1 year 82,400；1–5 years 302,600；>5 years 425,600；total 810,600（2024: 85,100 / 313,400 / 497,200 / 895,700）。
- ROU 资产 USD 600,000（成本 750,000；累计折旧 150,000）在 draft SFP 中未确认/列报，IFRS 16.53 的 ROU 披露缺失 → **IFRS 16 仍为 primary exception**（不再声称只是"未单独列报"）；IBR、期限、到期分析已在 Notes 10/16 披露。
- 修改位置：`app/statements.py`（lease helpers / Notes 10、12、16 / annotation / `lease_disclosure`）、`app/ifrs.py`（IFRS 16）、`app/fsli.py`（WP-35、WP-41）、`app/fsli_procedures.py`、`app/fsli_detailed.py`、`app/programme.py`、`app/supporting_workpapers.py`、`app/synthetic.py`（利息分录拆分；bank statement 由 GL 自动派生）。

## 2. P0-2 provisional CJE-04 不再进入 audited 数据

- CJE-04（potential ghost employee EMP-999，USD 12,000）为 PBC-20 范围限制下的可能错报，**不确认**；保持 `profit_overstatement = 0`、不入汇总 306,600。
- WP-07 lead：audited payroll 1,008,000（13 条薪资记录；原 996,000 为假设调整后数字）；平均薪资 84,000（1,008,000 / 12 名 HR 员工）。
- WP-33 lead：仅 CJE-02 Dr 150,000；audited OPEX **4,350,000**（4,200,000 + 150,000）；PBT 1,301,675；profit 951,675；WP-39 audited RE **4,851,675**（5,158,275 − 306,600）。
- `4,338,000` / `996,000`（audited 语境）/ `4,863,675` / `294,600` 在 `app/` 中清零；`tests` 对应断言同步。

## 3. P0-3 ETR 分母口径

- Draft：350,000 / 1,608,275 = **21.8%**（draft/tax computation basis）；Audited：350,000 / 1,301,675 = **26.9%**；2024：320,000 / 1,540,000 = 20.8%。
- 解释：当期税 350,000 按 2025 税表（taxable profit 1,750,000）计算；审计调整减少会计利润但不改变当期税；调整的税务影响未在 draft 确认（无递延税确认）；Note 12 明确基于 draft 会计利润。
- Final analytical review、Tax reconciliation WP、WP-35/WP-36/WP-43、supporting WP 与 Note 12 同步；数值由 `statements`/`supporting_workpapers` 动态计算，不手填。

## 4. P1 Supporting workpapers 证据可追溯性

- 新增 21 个合成源文件（`app/synthetic.py`，documents 27 → **48**）：`independence_declarations.csv`、`non_audit_services_register.csv`、`fee_schedule.csv`、`itgc_test_sheet.csv`、`inventory_count_nrv.csv`、`deferred_tax_schedule.csv`、`lease_schedule.csv`、`going_concern_forecast.csv`、`consultation_log.csv`、`related_party_confirmations.csv`、`supplier_confirmations.csv`、`prepayment_invoices.csv`、`risk_register.csv`、`fraud_planning_memo.txt`、`lease_agreement.txt`、`file_assembly_log.txt`、`tax_return_2025.txt`、`notice_of_assessment_2025.txt`、`asset_purchase_agreement.txt`、`lender_confirmation.txt`、`audit_fee_invoice.txt`。
- 47 条 supporting evidence 记录写入 `evidence` 表 + 新表 `supporting_evidence`（engagement_id、evidence_id、workpaper_name、assertion、locator、created_at）；`pipeline.stage_statements` 调用 `supporting_workpapers.ensure_supporting_evidence`（幂等）；Reviewer 新增来源桶 `Supporting workpapers`（47）；总 evidence **135**，135/135 verified。scorecard 的 88 distinct（仅风险链接证据）不变。
- Supporting WPs 增加 `prepared_by`（"Synthetic preparer role - engagement team (no real individual)"）、`reviewed_by`（"Pending - human partner review (L4 gate); the system never signs"）、`prepared_at`（2026-04-24）、`reviewed_at`（null）；UI 卡片与 `Supporting_Workpapers.xlsx` 显示 Evidence chain（Evidence ID / source document / locator / excerpt / SHA-256）与签核字段。
- 独立性声明与确认函改为合成角色/合成机构；supporting WP 不再出现具名真人（Engagement Partner 为 synthetic role）。
- 相关 stale 文案同步：WP-37 prepayment invoices、WP-42 temporary-difference schedule、WP-40 direct lender confirmation、IFRS 16 limitation、checklists D-23/D-14、ST-07、regulatory correspondence 日期 2026-04-24、tax return 2026-03-31、notice of assessment 2026-04-20。

## 5. C1 气候相关考量（最小可交付）

- `checklists.py` R-01 guidance/basis 与 R-04 guidance/basis 增加气候相关问题与"相关则入风险矩阵、不相关则记录理由"政策。
- `NPIL - Materiality and risk assessment 2025` 新增 "Climate-related considerations (qualitative assessment)" 4 问表（法规、转型风险、物理风险、估计/披露影响）+ 结论（对合成实体不重大；理由记录）；`fraud_planning_memo.txt` 注明无独立气候舞弊风险。
- 诚实边界：desk-based 定性评估，未做气候情景分析/定量模型；其他 C 项（required assurance 映射、requirement-level 披露、entity-level controls/NOCLAR、service org/专家/内审判断矩阵、逐张签核位）保留为后续 roadmap。

## 6. 未改变 / 仍保留的边界

- PBC-20 payroll ledger（EX-06 / RV-05）有意 scope limitation；K-09 无律师函、A-02 未做外部筛查、A-04 无签署 engagement letter、R-07 desk-based、Q-07 本地访问等 partial 状态不变。
- 单一合成客户、FSLI 硬编码演示数据边界不变；法域特定本地化不做；time budget 不做（S-09 N/A）。
- 对外口径：只称 "single synthetic engagement demo"，强调机制（确定性重算、证据哈希、无宏无外链），不使用自夸式对比宣传。

## 7. 验证

- unittest 39/39 OK；`ast.parse`、`node --check` 通过；artifacts 26 个；`Supporting_Workpapers.xlsx` 18 sheets 含 47 条证据；artifacts 无 CJK、无内部短编号可见代码、无 `4,338,000`/`2045`/`within five years` 等旧口径。
