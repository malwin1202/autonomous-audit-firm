# ADR 0017：Planning 与 Completion 分开的方法学库、质量管理与披露清单（v0.8.0）

- 日期：2026-12-29
- 状态：已采纳
- 相关：`app/checklists.py`、`app/exports.py`、`app/docgen.py`、`app/service.py`、`app/server.py`、`app/mcp_server.py`、`web/app.js`

## 背景

项目早期对照公开准则（ISQM 1/2、ISA、IFRS）与通用审计实践，要求：(1) 做规划与完成阶段的方法学差距分析；(2) 用中性结构升级平台；(3) 使用平台自有、法域中立、English-only 文案，并识别传统底稿做法的薄弱点并加强。

v0.7.0 已有 43 张底稿、21 张 FSLI、179 项程序、39 项 ISA / 61 项 IFRS 清单、21 个交付物，但缺少独立的计划/完成/质量/披露检查清单、功能化底稿框架，以及对静态表单常见弱点的明确防线。

**用户明确纠正**：Planning 与 Completion 是分开的；两者目标、时机、责任人与复核层级不同，将两者合并在同一文件夹会模糊复核责任。本 ADR 据此把两者在所有层面彻底拆成两个 first-class 模型；最初合一的 `Planning_Completion_Pack` / 单一 `Planning & Completion` 视图设计已废止。

## 决定

1. 新增原创中性模块 `app/checklists.py`，按 `section` 分为两组，永不合并：
   - **Planning（4 packs / 40 项；gaps 18）**：Acceptance, Independence & Engagement Terms（8，A-01..A-08）；Entity Understanding, Fraud & Risk Assessment（15，R-01..R-15）；Materiality, Strategy & Sampling（10，S-01..S-10）；Walkthroughs, Tests of Controls & Evidence（7，C-01..C-07）。状态：19 addressed / 12 partial / 2 exception / 3 not_performed / 3 not_applicable / 1 open_for_partner。Planning 视图附带 5 系列中性底稿功能框架（43/43 张底稿，unmapped 0）。
   - **Completion（3 packs / 32 项；gaps 24）**：Completion, Review & Reporting（16，K-01..K-16）；Engagement Quality Review（6，E-01..E-06）；Quality Management Framework (ISQM 1)（10，Q-01..Q-10）。状态：8 addressed / 11 partial / 4 exception / 6 not_performed / 0 not_applicable / 3 open_for_partner。Completion 视图附带 30 项按附注 IFRS 披露清单（17 addressed / 2 partial / 7 exception / 4 not_applicable），与 IFRS 61 项评估互链。
   - 合计 72 项：27 addressed / 23 partial / 6 exception / 9 not_performed / 3 not_applicable / 4 open_for_partner；gaps_open 42。
   - 两个 view 各有 `scope_note` 与 `markers.planning_and_completion_separate = true`；Planning 视图没有 `disclosure_checklist`；Completion 视图没有 `framework`。
   - 8 项平台强化（ST-01..ST-08）：确定性重算、哈希链、10 项勾稽检查、单一事实来源、显式缺口状态、无宏/无凭证、披露清单联动、可机读 API/MCP/可重放。
2. 接入面：
   - API：`GET /api/engagements/{id}/planning-checklists`（别名 `/checklists`）与 `GET /api/engagements/{id}/completion-checklists`；`service.get_planning_checklists` / `get_completion_checklists`。原 `/planning-completion` 路由移除。
   - MCP：新增只读工具 `planning_checklists_get` 与 `completion_checklists_get`（22 → 24）。
   - 前端（17 视图）：Engagement 组 **Planning**（`planning-checklists`，徽标 40）取代原 `Planning & Completion`；Completion 组新增 **Completion**（`completion-checklists`，徽标 32），位于 Partner Review 上方。导航计数：`planning_checklist_items`（40）/ `completion_checklist_items`（32）；总 `checklist_items`（72）。
   - 新交付物（21 → 25，4 个方法学 workbook）：`Planning_Checklists.xlsx`（5 sheets：Summary / Planning Checklists / Workpaper Framework / Strengthening / Boundary）、`Completion_Checklists.xlsx`（4 sheets：Summary / Completion Checklists / Strengthening / Boundary）、`Quality_Management_Compliance.xlsx`（4 sheets：Summary / Quality Management / EQCR / Strengthening）、`IFRS_Disclosure_Checklist.xlsx`（3 sheets：Summary / Disclosure Checklist / Exceptions & Gaps）。全部纯 OOXML、无宏、无外部链接、无内嵌凭证；交付物内 WP-xx/EX-xx 经 sanitizer 转显示名/CJE-RJE。`Planning_Completion_Pack.xlsx` 不再生成。
   - Review Pack DOCX：§22 Planning Checklists、§23 Completion and Quality Management Checklists（21 → 23 节）；执行摘要分两行（Planning checklists (separate from completion)；Completion checklists (separate from planning)）。
   - `reporting.build_review_pack` 输出 `planning_checklists` 与 `completion_checklists` 两个对象，不输出合并对象。
3. 边界与口径：
   - 不改既有数字：43 张底稿 / 21 张 FSLI / 179 项程序（131/41/2/5）/ 7 项异常 / 汇总错报 USD 306,600（180,000 + 123,000 + 3,600）/ 净资产 101,600 / 负债 205,000 / materiality 180,000 / 135,000 / 9,000；IFRS 与 ISA 既有结论不变。
   - 文案只写通用方法，引用公开准则编号（ISA/ISQM/IFRS/IAS/IESBA）；保持中性英文、法域中立与平台自有编号。
   - 边界声明：清单是合成演示的内部方法学工具，**不是质量管理证书、不是审计意见、不是合规认证**；系统永不签字；人工合伙人门保持开放。
   - 手工步骤（客户背景/制裁筛查、独立性声明、咨询记录、HR/CPD、投诉渠道、统计抽样、第二人类 EQCR 等）必须如实标为 partial / not_performed / open_for_partner，不用空白表单暗示已执行。
4. 安全边界：平台不读取、不保存任何密钥材料，不在仓库记录文件名或口令；上传与交付物保持无宏、无外部链接。
5. 版本 0.8.0 / HTTP 头 `AAF/0.8`；测试 38 → 39（`test_26_planning_and_completion_checklists_are_separate` 及 API/MCP/产物断言）。

## 备选方案与放弃原因

- 直接本地化外部模板：会引入宏、外部链接、品牌标识与单一国家准则依赖，不符合法域中立与平台自有方法学要求。
- 不再沿用合并的 `Planning & Completion` 结构：合一会模糊责任与复核边界，使 Completion 成为 Planning 的附庸。已在代码、API、UI、交付物与 Review Pack 中全部拆开。
- 仅增加静态清单文档、不做代码状态计算：会重蹈「空白表单暗示已完成」的漏洞，无法与证据/底稿/IFRS 评估联动，也无法测试。
- 缺少独立清单而继续把完成事项散落在各底稿：可读性与复核完整性弱，难以让 reviewer 一眼看到未执行的人工步骤。

## 后果

- 正面：Planning 与 Completion 各自成为显式、可机读、可测试、可导出的 first-class 模块；缺口透明；对外仍为中性英文与合成演示边界。
- 代价/限制：packs 中大量 partial/not_performed/open_for_partner 是如实反映演示边界（事务所层面 ISQM、人工 EQCR、独立性、统计抽样等仍需真实流程）；未新增事务所级治理模拟，也不改变 43 张底稿结构。
- 回归保障：`test_26` 断言两个模型分开（pack keys、互斥专属键、合计 72、与 stats 一致）、底稿引用有效、功能框架覆盖 43 张、披露清单口径、边界声明、中性英文与法域中立检查、4 个 workbook 结构与无 WP/EX 代码；既有 38 项测试在更新计数与版本后全部通过（合计 39）。
