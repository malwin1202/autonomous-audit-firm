# ADR 0023 — 真实数据 Phase 1 影子审计分析（TB / GL 分析、materiality、JE 规则、MUS、exception candidates）（v0.13.0）

- 日期：2026-12-30
- 状态：Accepted
- 背景：此前真实数据上传只做 intake 登记 + 校验（ADR 0005 / 0013），不产生分析；用户要求开始改造，使新 client 上传 MA / supporting docs 后能产出可用的真实/影子审计成果。完整适配合成 pipeline（FSLI 硬编码、报表附注、PBC 对账、controls、报告）是更大的工程，分阶段推进。

## 决定

Phase 1 先做**可靠、确定性、只依赖上传 TB 与 GL 即可计算**的部分，放在独立的 `app/real_analytics.py`（不触碰合成 Northline pipeline、不改变engagement #10）：

1. **输入**：`entry_engagements` 的 `data/uploads/entry_<id>/` 中 `role=structured` 的 Trial Balance 与 General Ledger/日记账文件；其他结构化文件与 PDF/DOCX/PPTX/TXT evidence 只登记、SHA-256、文本抽取，不参与数值分析。
2. **文档登记**：filename / ext / role / status / size / SHA-256 / 识别 dataset（`trial_balance` / `general_ledger` / 其他）/ 解析错误。
3. **Trial balance**：解析（debit/credit 或 signed balance；跳过 Total/Subtotal 行）、借贷平衡、账户分类（显式 Account Type/Category 列优先；否则按科目名/代码启发式并在 assumptions 声明；expense 下细分 depreciation 与 finance）、关键数字（revenue / cost of sales / operating expenses / D&A / finance costs / tax / PBT / total assets / total liabilities / total equity / net assets / equity including current result）。signed balance 列若明显为 credit-positive 自动翻转并说明。
4. **Materiality 候选**：revenue 1%、PBT 5%、total assets 1%、net assets 2%；默认顺序 revenue → PBT → total assets → net assets；overall = benchmark × rate；performance = overall × 75%；clearly trivial = overall × 5%；`POST .../analytics` 可覆盖 `benchmark` / `rate` / `performance_pct` / `trivial_pct` / `seed` / `sample_size` / `round_threshold` / `manual_scope`；非法值 400。明确标注为 indicative、需 engagement team 判断。
5. **General ledger**：解析行；按 entry/reference 分组为 journals（无 reference 时 date + description + user 推断并声明）；识别 unbalanced journals；manual journal 识别优先级：source/journal type 列（manual/journal/adjust/mj/jv）→ reference 前缀（无 source 列时）→ 描述关键词（manual/adjust/accrual/reclass/...）。
6. **TB ↔ GL 勾稽**：code 优先、name 兜底；差异、TB-only、GL-only 汇总并进入 candidates。
7. **JE analytics 10 规则**：JE-01 unbalanced；JE-02 round-amount（≥ round_threshold 且 10,000 倍数）；JE-03 weekend；JE-04 after-hours（<08:00 / ≥19:00）；JE-05 year-end proximity（年结前 5 天/后 3 天）；JE-06 posted >3 天后于分录日；JE-07 potential duplicate（±1 天同金额同科目组合）；JE-08 unusual user（ADMIN/SYSTEM/ROOT 等或 manual 无 user）；JE-09 manual 触及 revenue/cash/related-party 科目；JE-10 manual ≥ performance materiality。按 High=5 / Medium=3 / Low=1 加权，任何 High 规则或 score≥5 → High，score≥3 → Medium，否则 Low；out-of-scope（非 manual 且 manual 标识存在）只查 unbalanced。
8. **MUS 选样**：复用 `sampling_tools.mus_select`（Decimal、两 strata、固定 seed）；总体默认 manual journals（无 manual 标识时全部 journals）；默认 seed 20251231、sample_size 20（min(request, population)）；仅选样不评价。
9. **Exception candidates**：TB-GL 差异 + 被规则命中的 journals（ref、severity、title、amount、rule(s)、rationale、source file、locator）；明确为 auditor follow-up，不是 concluded misstatements。
10. **Assumptions / warnings**：Phase 1 范围；xlsx 首 sheet、上限 20,000 行；日期为文本/ISO/Excel serial，DD/MM/YYYY 优先；无 OCR；分类启发式；无 GL / 无 TB / 无 manual 标识等 warning。
11. **存储与接口**：表 `entry_analytics(engagement_id PK, result_json, settings_json, computed_at)`；`GET /api/entry/engagements/{id}/analytics`（缓存；`?refresh=1` 重算）；`POST .../analytics`（设置覆盖并重算）；`GET .../analytics.xlsx`（`Real_Data_Analytics.xlsx`，10 sheets：Summary / Documents / Trial Balance / Materiality / GL & Journals / TB-GL Tie-out / JE Analytics / Sampling / Exception Candidates / Boundary）；`/api/home` real 项增加 `analytics_ready` / `analytics_summary` / `analytics_computed_at`。
12. **入口改进**（`app/entry.py`）：`_analyze_table` 用 header 形状识别 GL（date + debit/credit 或 entry/reference）；TB/GL 统计跳过 total/subtotal 行；TB balance blocking 仅针对 `trial_balance` 数据集（GL 不再被 TB 平衡 block）；`supporting` 结构化文件 / 无 GL / 无 TB 给 warning。
13. **UI**（`web/home.js`）：`[REAL]` 卡片显示 `Analytics ready` + 候选数；`openRealEngagement` 并行获取 engagement + analytics，展示摘要 chips、key figures、materiality、TB/GL/tie-out、JE 规则命中与 top journals、MUS sample、exception candidates、assumptions/warnings、文件登记、下载按钮。
14. **边界**：`markers.real_data=true, synthetic_data=false, signed_by_system=false, is_audit_opinion=false, workpapers_generated=false`；不生成 FSLI 底稿、报表、PBC、controls、审计意见或签字；合成 Northstar pipeline 不在真实数据上运行。

## 不做（留给后续阶段）

- 把 management accounts / PDF / DOCX 解析为报表或附注；
- 真实数据驱动的 FSLI lead schedule / 叙述式底稿 / 程序结果；
- PBC 对账、控制测试、风险矩阵、IFRS/ISA 覆盖状态、报告草案；
- 多币种、多期间、合并、法域税务/披露本地化；
- 完整 xlsx 多 sheet 解析、扫描件 OCR。

## 验证

- unittest 39/39 OK（`test_07_home_and_upload_wizard_connected` 扩展：TB-only 路径与 TB+GL 路径；materiality 2,000/1,500/100；6 journals / 4 manual / 1 unbalanced；flagged 4 High；MUS 3 selected；candidates 9；settings override；400；xlsx 10 sheets；home `analytics_ready`）。
- 版本 0.13.0 / HTTP 头 `AAF/0.13`；live #10 不受影响（仍 0.13.0 health、artifacts 26、evidence 135）。
