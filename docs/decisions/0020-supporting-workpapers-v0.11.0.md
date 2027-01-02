# ADR 0020：Supporting workpapers 全部使用 标准文件命名 + 缺口补齐 + 不做 time budget（v0.11.0）

- 日期：2026-12-30
- 状态：已采纳
- 相关：`app/supporting_workpapers.py`、`app/isa.py`、`app/checklists.py`、`app/service.py`、`app/server.py`、`app/mcp_server.py`、`app/exports.py`、`app/docgen.py`、`web/app.js`、`docs/mus-methodology.md`

## 背景

用户明确要求：
1. **统一使用标准文件命名**；所有工作底稿（包括新增 supporting workpapers）都必须沿用：`NPIL - <workpaper name> <financial year>`，例如 `NPIL - Going Concern 2025`、`NPIL - ITGC 2025`。
2. 澄清：**audit year = year_end + 1（2026）保持不变**；但 **WP 文件名的年度跟 financial year（2025）**。
3. **Time budget & scheduling 不需要**：因为使用 AI，时间/工时成本不重要——不做传统 staff-hours / billable time budget。
4. 除法域特定本地化事项外，继续补齐覆盖矩阵中剩余缺口。

## 决定

1. 标准文件命名：
   - `app/isa.py` 新增 `financial_year_label(year_end)`（FY end 2025-12-31 → 2025）；`workpaper_file_name` 改用 financial year，因此全部 43 张主底稿文件名变为 `NPIL - <name> 2025`（如 `NPIL - Cash and cash equivalents 2025`、`NPIL - Going Concern 2025`）；`audit_year_label` 仍保留 year_end + 1 = 2026 作为 audit year 概念。
   - 13 张 supporting workpapers 全部采用 standard 名称；输出字段 `workpaper` = 文件名，API/UI/Excel/Review Pack 只用 standard 名称；`id`/`reference` 字段移除。
2. 取消 time budget：不实现/不保留 time budget schedule；清单 S-09 改为 `not_applicable`，basis 说明原因（AI-led deterministic sequencing + L4 human gate；不模拟传统工时/计费预算）。
3. 新增 `app/supporting_workpapers.py`（16 张 supporting workpapers，含 P1 证据补齐）：
   1. `NPIL - Independence, conflicts and non-audit services 2025` — Addressed (synthetic)
   2. `NPIL - Planning discussion and fraud scenarios 2025` — Addressed (synthetic)
   3. `NPIL - ITGC 2025` — Exception noted（8 ITGCs：7 effective / 1 ineffective ITGC-02 leaver access removal；补偿程序：复核 leaver 账号 4 条分录 + 全量 JE 分析）
   4. `NPIL - Accounting estimates 2025` — Exception noted（6 estimates register；ECL 模型缺失 IFRS 9 exception；无形资产 headroom USD 1.4m，10% decline → USD 0.02m）
   5. `NPIL - Going Concern 2025` — Addressed (synthetic)（12 个月预测：base closing cash USD 2,255,000；downside revenue -15% closing cash USD 1,925,000；no material uncertainty）
   6. `NPIL - Consultation and differences of opinion 2025` — Addressed (synthetic)（2 consultations：revenue cut-off/IFRS 15；going concern）
   7. `NPIL - File assembly and retention 2025` — Addressed (synthetic)（43 WP + 25 deliverables indexed；re-open log；final lock pending human partner）
   8. `NPIL - Final analytical review 2025` — Addressed (synthetic)
   9. `NPIL - Cash flow workings 2025` — Addressed (synthetic)（indirect method reconciliation from statements）
   10. `NPIL - Lease liabilities and IBR 2025` — Partial（lease agreement / IBR not provided；ROU asset not presented）
   11. `NPIL - Related party checklist 2025` — Exception noted（Aurora USD 60,000 omitted from Note 14 — CJE-05 disclosure-only）
   12. `NPIL - Tax reconciliation and compliance 2025` — Partial（tax return/assessment and temporary-difference schedule not provided）
   13. `NPIL - Intangible valuation and ownership 2025` — Partial（ownership documents/valuation model not provided；headroom narrow）
   14. `NPIL - External confirmations 2025` — Addressed (synthetic)（5 大供应商 4 回复 + 1 替代程序；银行/贷款人直接确认；关联方确认；无律师函 K-09 仍 partial）
   15. `NPIL - Prepayments and operating expense support 2025` — Addressed (synthetic)（prepayment 发票/摊销表：保险 180,000 + 软件 120,000 = 300,000；审计费 85,000，非审计费 0）
   16. `NPIL - Materiality and risk assessment 2025` — Addressed (synthetic)（benchmark alternatives、±10% sensitivity、11-risk matrix）
   - 其中 10 Lease、11 Related party、13 Intangible 更新为 Exception noted（证据已补，报表披露/计量例外仍在）；12 Tax 更新为 Addressed (synthetic)（tax return/assessment、暂时性差异 schedule 已提供）。
   - 汇总：16 张 = 11 addressed / 0 partial / 5 exception（ITGC、Accounting estimates、Lease、Related party、Intangible）。
4. 清单状态更新（支撑 workpapers 生成证据）：
   - A-03 addressed；R-06 addressed；C-06 addressed；R-10 addressed；K-07 addressed；K-11 addressed；K-16 addressed；Q-06 addressed；S-09 not_applicable；S-08 已 addressed（v0.10.0）。
   - 计数：Planning 40 项 = 24 addressed / 8 partial / 2 exception / 1 not_performed / 4 N/A / 1 open（gaps 12）；Completion 32 项 = 12 addressed / 9 partial / 4 exception / 4 not_performed / 0 N/A / 3 open（gaps 20）；合计 72 项 = 36/17/6/5/4/4（gaps 32）。
   - 清单 `workpapers` 引用改使用 supporting 文件名。
5. 属性抽样：`app/sampling_tools.py` 新增 `attribute_plan`（二项分布：最小 n 使 P(X≤expected | true rate=tolerable) ≤ 1-confidence）；示例：95%/5%/0 → 59；90%/5%/0 → 45；95%/10%/0 → 29；95%/5%/1 → 93。加入 sampling 读模型与 Sampling Tools 工作表。
6. 接入：
   - API：`GET /api/engagements/{id}/supporting-workpapers`（别名 `/supporting`）；`/api/info` 工具 26 个。
   - MCP：`supporting_workpapers_get`（第 26 个工具）。
   - 前端新增第 18 视图 **Supporting Workpapers**（Assurance 组，徽标 13；cards + tables + findings + boundary；不显示内部短编号）。
   - 交付物新增 `Supporting_Workpapers.xlsx`（Summary + 13 个 short-named sheets + Boundary）→ 26 个。
   - Review Pack DOCX 新增 §24 Supporting Workpapers（24 节）。
   - `overview.stats.supporting_workpapers_total = 13`。
7. 版本 **0.11.0** / HTTP 头 **AAF/0.11**；测试 39 项（更新计数/标准文件命名/新 API/MCP/交付物断言）。

## 备选方案与放弃

- 保留自造短编号并仅改显示名：不符合统一标准文件命名的要求；已彻底移除短编号字段与文本引用。
- 把所有年份改成 2026（audit year）：不符合用户「WP 的年度跟 financial year」的明确指示；已将 WP 文件名年度改为 2025，audit year 仍保留 2026。
- 实现 time budget：用户明确不需要（AI 无工时成本）；改为 N/A 并说明；不再生成工时计划。
- 法域特定本地化（法定审计、准则过渡、本地缴费等）：不做，保持 N/A。

## 验证

- 39/39 unittest；ast.parse；node --check；live #10 reseed + restart；`/api/health` 0.11.0；`/api/info` 26 工具；`/supporting-workpapers` 16 张（11/0/5）；`/planning-checklists` 24/8/2/1/4/1（gaps 12）；`/completion-checklists` 12/9/4/4/0/3（gaps 20）；`Supporting_Workpapers.xlsx` 存在且 sheets 正确；浏览器 18 视图/Supporting Workpapers 无 console error、无内部 token、无 CJK；详见 `tasks/handoff.md`。
