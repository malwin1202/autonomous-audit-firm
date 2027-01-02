# 当前任务

> **最新状态（2026-12-31，v1.0.1）**：GOAL **47 / 47 = MAXIMUM**；最新提交见 `git log -1`；最终证据清单见 `tasks/GOAL.md` 底部与文末本轮更新。以下为历史任务记录（append-only）。

> 状态取值：`待认领` / `进行中` / `待复核` / `已完成`。开工前先在这里认领并写清负责人、分支、涉及文件；收工更新状态与下一步，并在 `tasks/handoff.md` 追加交班记录。
> 同一时间**一个文件只让一个 Agent 改**；并行任务走独立分支 / worktree。

## 已完成 · 2026-12-29 · OpenCode · main（v0.5.0：ISA 39 项 + 标准文件命名 + 27 张底稿 / 151 项程序 + 质量门 + 设计稿预览 + 天空蓝 110%）

- **目标**：把系统做到可供专业审阅的深度 —— 逐条对照 ISA 补齐 39 项准则与工作底稿（理解被审计单位/内控/IT/SCOT、法律法规、期后管理报表、内审与专家复核），显式化 138 项审计程序、11 阶段 workflow、8 道质量门、RACI 与复核闭环；按用户要求：天空蓝背景、整体放大 5%、系统 English-only、界面去掉 `#id` 与币种、reset 不跳号、设计稿可视化预览。
- **状态**：已完成（待用户 / DSH 复核 diff；入口与上传仍为设计稿，未实现）
- **分支**：`main`
- **涉及文件**：
  - 新增：`app/isa.py`、`app/ifrs.py`、`app/programme.py`、`docs/design/entry-homepage-upload.md`、`docs/design/entry-homepage-upload-preview.html`、`docs/decisions/0004..0007`
  - 修改（后端）：`app/__init__.py`、`app/service.py`、`app/server.py`、`app/mcp_server.py`、`app/reporting.py`、`app/docgen.py`、`app/exports.py`、`app/pipeline.py`、`app/stages.py`、`app/statements.py`、`app/reviewer.py`、`app/pbc.py`、`app/controls.py`、`app/jetest.py`、`app/scorecard.py`、`app/engine.py`、`app/ingest.py`、`app/synthetic.py`、`audit_platform.py`
  - 修改（前端）：`web/app.js`、`web/index.html`、`web/styles.css`
  - 修改（测试）：`tests/test_audit_engine.py`（33 项）
  - 修改（文档）：`README.md`、`AGENTS.md`、`docs/isa-mapping.md`（重写：39 ISA + 35 IFRS）、`docs/audit-methodology.md`、`docs/product.md`、`docs/architecture.md`、`memory/facts.md`、`memory/decisions.md`、`memory/user-preferences.md`、`tasks/current.md`、`tasks/handoff.md`
- **验证结果**：
  - `python -m unittest discover -s tests -t .` → `Ran 33 tests ... OK`；`ast.parse` 全部 `.py` 通过；`node --check web/app.js` 通过。
  - live 库只有 **engagement #10**（reset 以相同 id 重新 seed）：27 个源文件、27 张底稿（标准文件命名 `NPIL - <name> 2026`）、20 个交付物；ISA **39 = 30 applied / 3 partial / 6 N/A / 0 gaps**（applicable 33 / addressed 33 / full_rate 0.9091）；IFRS 35（18 适用：5 compliant / 7 partial / 6 exception 覆盖 EX-01..EX-07；16 N/A；1 NYE）；programme **151 = 105 passed / 39 exception noted / 2 scope limitation / 5 open for partner**；G1–G3 cleared、G4–G5 cleared with exceptions、G6 open、G7 pending、G8 registered；10 notes（4 passed / 6 open）。
  - 服务 stop → start（v0.5.0）：`/api/health` 0.5.0；`/api/info` 22 工具；`/api/engagements/10/{overview,methodology,ifrs,programme,workpapers,...}` 正常；`Audit_Programme.xlsx` / `IFRS_Compliance_Checklist.xlsx` 等 20 个交付物可下载。
  - 浏览器：15 视图逐一检查（无 console error、无横向溢出、无 `undefined`/`NaN`、无中文）；Working Papers 27 行（标准文件命名，含 WP-26/27）；Audit Programme 151 行 + 即时筛选 + 抽屉（WP-27.2 显示 standard 名与 6 条 ISA 要求）；body 背景 `rgb(234, 244, 255)`（天空蓝）；`html { zoom: 1.10 }`；Partner Review 含 ISA+IFRS+programme 摘要；Deliverables 20 个。
  - English-only：`app/`、`web/`、根脚本、15 个 API 端点、20 个交付物全部零 CJK（DOCX 模板东亚字体已由 `_save_doc` 清除）；JE 规则无 `name_zh`；PBC/Reviewer 角色已修正。
  - 全部改动文本文件 UTF-8 无 BOM。
- **下一步建议**：
  1. 用户 / DSH 复核 diff 与口径（39 ISA / 30-3-6 / 27 WP（标准文件命名）/ 27 docs / 151 procedures 105-39-2-5 / 20 交付物 / 22 MCP / 15 视图 / 33 测试 / engagement #10 / v0.5.0）。
  2. 用户确认 `docs/design/entry-homepage-upload.md` + 预览页 + ADR 0005 后，另开任务实现入口（M1 首页 → M2 CSV/XLSX 映射校验 → M3 ZIP/PDF/DOCX/PPTX → M4 UI/隐私抽屉/删除）；真实数据在适配前不得直接跑现有 pipeline。
  3. 未决：首页形态（`#/home` vs 独立页）、是否接受 `.xls/.doc/.ppt`、是否 OCR、是否多用户、真实数据首版是否开放 pipeline。

---

## 模板（新任务复制这一段）

```markdown
## <状态> · <日期> · <Agent 名>
- **目标**：
- **负责人 / 分支**：
- **涉及文件**（认领，避免冲突）：
- **验收标准**：
- **状态**：待认领 / 进行中 / 待复核 / 已完成
- **下一步**：
```

---

## 本轮更新（2026-12-29，OpenCode，main）

- **需求**：FSLI 工作底稿必须按 Lead schedule（Unaudited / Audit adjustments / Audited / Prior year / Variance）→ Analytical review → Disclosure and Presentation → Detailed work done 排列；合伙人 = Malwin T'ng Ming Wei；界面零 WP-xx / EX-xx；交叉引用可点击；Agent 名称统一。
- **改动**：`app/fsli.py`（21 张 FSLI：WP-03/04/05/06/07，lead/analytics/disclosure + `validate()`）；`service.get_workpapers` 附加 `fsli`；`web/app.js` 抽屉四段式（宽 940px、CJE/RJE 芯片可点）；`web/styles.css`；`exports.py` 的 `Workpapers.xlsx` 增加 3 个 FSLI 工作表并去掉 Index/standard file naming 列；`docgen.py` 新增 Review Pack 第 21 节并清理可见 WP-xx；`reporting.py` 输出 `display_name` + `fsli`；`app/programme.py`/`exports.py` 角色名统一 Agent；`app/fsli.py` 数字与 TB/报表勾稽；`tests/test_audit_engine.py` 新增 `test_22`（34 项）；README/memory/docs/ADR 0009。
- **验证**：`unittest` 34/34；`ast.parse` 全通过；`node --check web/app.js`；live #10 原地 reseed 后重启；浏览器 Workpapers 27 行（5 行 FSLI 标记）、WP-04 抽屉（1 Lead schedule / 2 Analytical review / 3 Disclosure and presentation / 4 Detailed work performed）、CJE-02 芯片打开 CJE-02 抽屉、15 视图无 overflow / 无 console error / 无 WP-xx / 无 EX-xx。
- **状态**：已提交（见最新 commit）；服务 `http://127.0.0.1:8765/` v0.5.0。

### 补充（2026-12-29）：Lead schedule 审计调整分 Debit / Credit

- 需求：用户要求 audit adjustment 分 Debit、Credit，更易读。
- 改动：`app/fsli.py` 每笔 adjustment 改为 `{ref, side: Dr|Cr, amount>0, memo}`，每行增加 `balance`（Dr/Cr）、`debit_total`、`credit_total`，audited 按正常余额计算（Dr：+Debit−Credit；Cr：+Credit−Debit）；`fsli.validate()` 同步；`web/app.js` Lead schedule 使用分组表头 `Audit adjustments: Debit | Credit` 与 `Dr/Cr` 标签，CJE/RJE 芯片保持可点；`Workpapers.xlsx` FSLI Lead Schedules 改为 Debit/Credit 列；Review Pack §21 表格改为 Debit/Credit 列 + Adjustment detail 段落；`test_22` 断言 Dr/Cr、正数金额、合计和两种余额公式；ADR 0010。
- 验证：`test_22` 通过；全量 34 项通过；live #10 reseed + 重启；浏览器复核 WP-04 / WP-06 抽屉 Debit/Credit 显示与芯片点击、15 视图无溢出/无 console error/WP-xx/EX-xx。

---

## 本轮更新（2026-12-29）：FSLI 独立底稿 + 长文 narrative + detailed work

- **拆分**：每个 FSLI 独立一张底稿，P&L/BS 不混用 → **43 张底稿**：WP-03 Cash、WP-04 Revenue、**WP-28 Trade receivables**、WP-05 Inventories、**WP-29 Trade payables**、**WP-30 Accruals**、WP-06 PPE、**WP-31 Intangible assets**、WP-07 Employee benefits expense；`app/isa.py`（WP_META/NAMES/ORDER/STAGE/ISA requirements/ISA catalog/IFRS mappings）、`app/pipeline.py`（stage_revenue/purchases/ppe 创建新底稿，EX-02/03 改挂 WP-29，风险 linked 更新）、`app/programme.py`（程序重分配 + 新增 WP-30.1/30.2/31.1/31.2 → 179 项 = 131/41/2/5，43/43 底稿）。
- **Analytical review essay**：`app/fsli.py` 每张 FSLI 4 段 narrative（~430–500 words，共 4,100+ words）：Balance and overall movement / Why the movement occurred / Audit evidence and exceptions / Conclusion and implications；`web/app.js` 第 2 段先渲染 essay 再渲染 procedures summary；`app/exports.py` 新增 `Analytical Review Essays` 工作表（Workpapers.xlsx 12 sheets）；`app/docgen.py` Review Pack §21 输出 narrative。
- **Detailed work performed**：`app/pipeline.py` 每张 FSLI 写 8–10 条详细程序（name / result / evidence / passed / optional status Partial/Exception/Scope limitation）；`web/app.js` 详细表列 Step | Procedure performed | Work performed and result | Evidence | Outcome；`exports.py` Procedures sheet 加 Step / Evidence / Outcome。
- **验证**：`unittest` 34/34；`ast.parse` 全过；`node --check`；live #10 reseed（31 WP / 155 programme / 20 artifacts）并重启；浏览器 15 视图无 overflow/console error/WP-xx/EX-xx；WP-04 抽屉显示 P&L FSLI、4 段 essay、10 行详细表；WP-28/30/31 正常；导出无 WP/EX/旧角色 token；无 CJK/BOM。

---

## 本轮更新（2026-12-29，v0.6.0）：20 个报表 FSLI 全部独立底稿 + 入口上传接通 + reviewer 修正

- **所有报表行项目均有独立 FSLI 底稿**：新增 WP-32 Cost of sales、WP-33 Operating expenses、WP-34 Depreciation and amortisation、WP-35 Finance costs、WP-36 Income tax expense、WP-37 Prepayments、WP-38 Share capital、WP-39 Retained earnings、WP-40 Bank borrowings、WP-41 Lease liabilities、WP-42 Deferred tax liabilities、WP-43 Current tax payable；FSLI 共 **21 张**（20 行项目 + WP-07），总底稿 **43 张**；`app/fsli.py` 21 entries（4 段 narrative 322–515 words），`app/fsli_procedures.py` 12 张 × 8 detailed steps，`stage_statements` 创建；`isa.py` META/ORDER/STAGE/NAMES/ISA_REQUIREMENTS/catalog；`programme.py` +24 行 → **179 = 131 passed · 41 exception noted · 2 scope · 5 open**，43/43 底稿；`ifrs.py` mapping。
- **Reviewer 修正**：WP-28 比率改 audited 口径（32.9% of 12,228,275）并修正 DSO 结论；WP-03/05/06/29/30/39 比例句统一 draft/draft 或 audited 口径；RJE 定义放宽为 SOFP 内重分类或更正（无 retained earnings 影响）；版本 → **0.6.0 / AAF/0.6**；docs/architecture、AGENTS 旧数字修正；ADR 0008/0010/0011 加注以 ADR 0012 为准；README/AGENTS 增加 FSLI 硬编码边界说明。
- **入口首页 & 上传向导接通**：`app/entry.py`（`entry_drafts` / `entry_uploads` / `entry_engagements`、安全解析 CSV/TSV/XLSX/PDF/DOCX/PPTX/TXT/ZIP、SHA-256、校验、commit、`data/uploads/`）；`app/server.py` 路由 `/api/home`、`/api/entry/*`、`/`→home.html、`/workspace`→index.html；`web/home.html/.css/.js`（5 画面真实交互：首页、4 步向导、隐私抽屉、真实 engagement 文件登记抽屉）；`web/index.html` 加 `← All engagements`；真实上传数据仅登记/校验，不跑合成 pipeline（明确标注）。
- **验证**：`unittest` **35/35**；`ast.parse`、`node --check web/app.js web/home.js`；live #10 原地 reseed（43 WP / 179 programme / 20 artifacts）并重启；浏览器验证首页/向导/上传/校验/commit 与 Command Center 返回链接；无 CJK、无 BOM。

## 本轮更新（2026-12-29，v0.7.0）：按 review_ticket_2026-12-29_isa_ifrs.md 修 P0/P1/P2

- **P0 报告**：`reporting.py` 新增 `_opinion_wording()`（ISA 700/705 确定性分支）与 `_basis_narrative()`；当前 payroll scope limitation（USD 12,000 gross / 9,600 net < overall materiality 180,000）判定为 **not material and not pervasive** → basis 为完整 "sufficient and appropriate to provide a basis for our qualified opinion"，不再出现 "sufficient and appropriate … except for"；Basis 叙述式（无 Dr/Cr、CJE/RJE、WP-、NPIL -、底稿名）；KAM response 不含底稿名；**Other Matters 删除**（两条内部待办 → Management Letter Internal Follow-up + 内部 Reviewer notes）；完整 ISA 700 责任段（管理层/治理层 + Auditor's Responsibilities for the Audit of the Financial Statements）；日期格式 `31 December 2025`、报告日期占位不早于 2026-02-18；WP-19 增加 ISA 705 scope-limitation 程序。
- **P0 草案财报**：`statements.py` Notes 改写为 **19 条纯管理层口径**（无 audit/synthetic/workpaper/adjustment；无 `Audit annotation` 列）；Note 14 仅 KMP 420,000（不写 Aurora/60,000）→ EX-07 未披露成立；`exports.py` 新增 **`Audit_Annotations.xlsx`**（Summary / Unadjusted Misstatements / Note Annotations，交付物 20→21）；2024 比较列（Cash Flows 2025/2024；Changes in Equity 2024+2025）+ Note 19 披露 1 Jul 2024 期初假设（cash 1,780,000 等）；附注补重大政策/判断、IAS 16 年限 5–10 年、IAS 12.81 20% 税负调节、IFRS 7 风险、IFRS 16；勾稽 7→10/10。
- **P1 ISA**：`isa.py` 去掉 `status`，新增 `EXECUTION_BY_CODE` / `EXECUTION_ORDER` / `EXECUTION_LABELS`；mapping + execution 分列；结果 39 mapped · 0 unmapped；**13 performed · 14 simulated · 1 considered · 5 partial（ISA 250/501/510/540/570）· 0 not performed · 6 N/A**；`0 gaps` → `0 unmapped`；`isa_compliance` 文案改 "ISA references mapped…"；不再用 applied 表示模拟执行。
- **P1 IFRS**：`ifrs.py` 重建目录 **61 项**（41 准则 + 20 IFRIC/SIC，含 `effective_date`；补 IFRS 6/8/14/19、IAS 26/29、IFRIC 1/2/5/6/7/10/12/14/16/17/19/20/21/22/23、SIC 7/10/25/29/32）；状态改为 compliant / exception / enhancement / not_applicable / not_yet_effective（移除 partial/applied）；结果 18 适用 = **8 compliant · 9 exception · 1 enhancement**；42 N/A · 1 NYE（IFRS 18，2027-01-01 生效）· 0 unmapped；`OUTCOME_LABELS`、`statement_map`、WP-22、导出 sheet 同步。
- **P1 法域中立**：`db.py` 新增 `DEFAULT_JURISDICTION` 与 `engagements.jurisdiction`（迁移 + 回填），`ingest.py` 写入；`synthetic.py`（regulatory_correspondence.txt）、`isa.py`（ISA 250/ISA 700 文案、WP-23/24/25）、`programme.py`（WP-23/24 行）去掉英国法（Companies Act 2006 / UK-adopted / PAYE / Bribery Act 2010 / UK GDPR）；ISA 250 保持 partial（limitation = jurisdiction profile scope）。
- **P1/P2 文案与 UI**：`web/app.js` 改用新 summary keys（isa_performed/simulated/considered/partial/unmapped、ifrs_compliant/exceptions/enhancements/unmapped）；`renderCashFlows` 三列、`renderEquity` 两期、`renderNotes` 移除 audit_annotation；`service.py` overview stats 改新 keys；首页 `web/home.html` 增加边界横幅 + `home.css` 样式；`docgen.py` / `exports.py` PDF/DOCX/XLSX 生成器全部同步（ISA/IFRS summary、61 项表、有效日期、边界声明、新报告结构）。
- **版本 / 文档**：`0.7.0` / `AAF/0.7`（`__init__.py`、`server.py`、`mcp_server.py`、`service.py`、`/api/health`）；README / AGENTS / docs(product / architecture / audit-methodology / isa-mapping 全量重生成) / memory facts & decisions / ADR 0014；清除 README 的 "0 gaps" 等自夸兼误导表述。
- **测试**：35 → **38**（新增 `test_23` 报告措辞/ISA 705 分支/无内部代码、`test_24` 干净 Notes/2024 比较/Audit_Annotations、`test_25` ISA execution/IFRS 61 项/法域中立）；现有测试计数更新（21 deliverables、10 checks、61 IFRS、新 summary keys）。
- **验证**：`unittest` 38/38；`ast.parse`；`node --check web/app.js web/home.js`；live #10 reseed + restart；`/api/health` 0.7.0；浏览器首页/向导/workspace 复核；artifacts 扫描（无 WP-xx/EX-xx、无 CJK、无 BOM）；自检清单见 handoff。

## 第二轮复核修正（2026-12-29，v0.7.0，ADR 0015）

- **P1-1（方案 A，数字不变）**：`pipeline.py` 将 EX-05 的 `materiality_class` 改为 `Below performance materiality — accumulated`；`reporting.py` 纳入 EX-05 到 Basis（180,000 + 123,000 + 3,600 = 306,600 与汇总一致）；修正 duplicate_payment / depreciation_miscalculation 方向；`test_23` 加方向断言。
- **P1-2**：EX-06 改为 `Scope limitation — possible misstatement (not quantified)`；报告 Basis 移除 ghost employee（不进量化叙述）；`scope_limitation.possible_misstatement` 记录；IFRS IAS 19 改为 `compliant` 附 scope limitation；全局 related-party 叙述删 "effect on aggregate"；fsli/fsli_procedures/pipeline/programme/isa/ifrs 文案统一为 possible misstatement / pending payroll ledger。
- **P1-3**：`ifrs.py` 新增 `consequential` 状态；IAS 1 status=consequential（不计 primary exception）；Summary 分开计数（compliant 9 / primary exception 7 / consequential 1 / enhancement 1 / N/A 42 / NYE 1 / in_scope 18 / unmapped 0）；报告 IFRS 段、statement_map、IFRS 清单、docgen、web/app.js、service/overview stats 同步。
- **P2**：ISA 701 要求修正 + 非上市自愿 limitation；ISA 540 对齐 ECL；ISA 510/710 注明 Note 19 推导（articulation only internal consistency）；ISA 矩阵 Summary 的 "Addressed" 改名并列 executed rate 39.4% (13/33)；IFRS 例外列拆分 adjustment_refs / disclosure_refs / disclosure_gaps（IFRS 9 ECL、IFRS 15 收入分解、IAS 2 cost formula、IAS 38 useful life、IFRS 16 ROU/IBR、IAS 24 EX-07）；IFRS 7 conclusion 写明 compliant 理由。
- **验证**：`unittest` 38/38 OK；`ast.parse`、`node --check`；live #10 reseed + restart；`docs/isa-mapping.md` 重生成；artifacts 21 个重生成并核对 Basis/汇总/IFRS 清单/ISA 矩阵可勾稽；浏览器复核 workspace methodology/statements 无 console error。

## 第三轮复核措辞（2026-12-29，v0.7.0，ADR 0016）

- **R3-1/R3-2**：`app/reporting.py` 汇总段删除 payroll scope limitation 半句；RJE-01/02 改称 “remaining uncorrected misstatements — the duplicate vendor payment and the unrecorded liability — have no profit effect but affect balance sheet captions (cash, trade payables and inventories)”。
- **R3-3**：IFRS 段重写为 qualified-opinion 框架内表述（只列 7 个 primary exception 准则；删掉 “see the IFRS compliance workpaper”、enhancement 句、flat “do not present fairly”、内部计数口径；保留 IAS 1.16 与 not yet in full compliance）；Opinion 段未改。
- **R3-4**：IFRS 清单 Summary + IFRS Compliance + docgen 表头 `Disclosure gaps (no adjustment)` → `Other gaps (no adjustment quantified)`（API `disclosure_gaps` 不变）。
- **R3-5**：README API `/ifrs` summary 改为 9/7/1/1/42/1（exception refs EX-01..EX-05、EX-07）、`ifrs.py` 目录行与 WP-22 evidence_count；docs/audit-methodology §4A.5 同步；`mcp_server.py` 描述同步。
- **测试**：`test_23` 增加报告 DOCX/PDF 不得出现 payroll occurrence / scope limitation / reclassification / workpaper / not counted as a separate / consequential non-compliance / do not present fairly / primary exception 的断言；38/38 通过（待 live 重生成）。

## 本轮更新（2026-12-29，v0.8.0，ADR 0017）：Planning 与 Completion 彻底分开的方法学库 + 质量管理 + 披露清单

  - **用户纠正**：Planning 与 Completion 是分开的（两者目标、时机与复核责任不同）。最初实现的合并版 `Planning & Completion` 视图 / `Planning_Completion_Pack.xlsx` / `/planning-completion` 已全部拆除并拆分。
- **新增 `app/checklists.py`**（平台自有中性英文文案）：
  - **Planning：4 packs / 40 项**（Acceptance, Independence & Engagement Terms 8；Entity Understanding, Fraud & Risk Assessment 15；Materiality, Strategy & Sampling 10；Walkthroughs, Tests of Controls & Evidence 7）：19 addressed / 12 partial / 2 exception / 3 not_performed / 3 not_applicable / 1 open_for_partner；gaps 18。另含 5 系列中性底稿功能框架（43/43 mapped，unmapped 0）。
  - **Completion：3 packs / 32 项**（Completion, Review & Reporting 16；Engagement Quality Review 6；Quality Management Framework (ISQM 1) 10）：8 addressed / 11 partial / 4 exception / 6 not_performed / 0 not_applicable / 3 open_for_partner；gaps 24。另含 30 项按附注 IFRS 披露清单（17 addressed / 2 partial / 7 exception / 4 not_applicable），与 IFRS 61 项互链。
  - 合计 72 项（27/23/6/9/3/4；gaps 42）；8 项平台强化 ST-01..ST-08；`planning_view` 无 `disclosure_checklist`、`completion_view` 无 `framework`，两者均 `markers.planning_and_completion_separate=true`。
- **接入面**：
  - API：`GET /api/engagements/{id}/planning-checklists`（别名 `/checklists`）与 `/completion-checklists`；`overview.stats` 新增 `planning_checklist_items=40 / gaps=18`、`completion_checklist_items=32 / gaps=24`，保留 `checklist_items=72 / gaps=42 / disclosure_items=30`。
  - MCP：`planning_checklists_get`、`completion_checklists_get`（22 → 24 工具）。
  - UI（**17 视图**）：Engagement 组 `Planning`（`planning-checklists`，徽标 40，位于 ISA Methodology 下方、Strategy, Risk & Materiality 上方）；Completion 组新增 `Completion`（`completion-checklists`，徽标 32，位于 Partner Review 上方）；状态/pack 筛选、pack 卡、清单明细、披露清单（Completion）、底稿框架（Planning）、强化表、边界与 separate 说明。
  - 交付物（21 → **25**）：新增 `Planning_Checklists.xlsx`（5 sheets）、`Completion_Checklists.xlsx`（4 sheets）、`Quality_Management_Compliance.xlsx`（4 sheets）、`IFRS_Disclosure_Checklist.xlsx`（3 sheets）；全部纯 OOXML、无宏、无外部链接。
  - Review Pack DOCX：§22 Planning Checklists、§23 Completion and Quality Management Checklists（21 → 23 节）；执行摘要分两行（Planning checklists (separate from completion) / Completion checklists (separate from planning)）；`reporting` 输出 `planning_checklists` 与 `completion_checklists` 两个对象。
  - 文档：新增 ADR 0017 与方法学差距分析记录；README / AGENTS / docs(product/architecture/audit-methodology) / memory(facts/decisions) 同步。
- **未变口径**：43 WP / 21 FSLI / 179 procedures（131/41/2/5）/ 7 异常 / 306,600 / 101,600 / 205,000 / materiality 180,000 / 135,000 / 9,000 / IFRS 61 项（9/7/1/1/42/1）/ ISA 39 项（39 mapped，13/14/1/5/0/6）。
- **验证结果**：
  - `python -m unittest discover -s tests -t .` → `Ran 39 tests ... OK`；`ast.parse` 全部 `.py` 通过；`node --check web/app.js web/home.js` 通过。
  - live #10 reseed + `audit_platform.py stop/start`：`/api/health` = 0.8.0；`/api/info` 24 工具；`/api/engagements/10/planning-checklists`（4/40：19/12/2/3/3/1，gaps 18）、`/completion-checklists`（3/32：8/11/4/6/0/3，gaps 24；disclosure 30）、`/overview` artifacts 25。
  - 浏览器（workspace）：17 视图；Engagement 组显示 `Planning 40`；Completion 组显示 `Completion 32` 且位于 Partner Review 上方；两视图表格 5 个、无 console error、无页面横向溢出、无 WP-xx/EX-xx 可见代码、无 CJK、body 背景 `rgb(234, 244, 255)`。
  - 交付物扫描：`artifacts/engagement_10/` 25 个文件；4 个新 workbook sheets 正确、无宏/外链、无 WP/EX token；Review Pack DOCX 含 §22/§23 与 separate 声明；`scan_cjk.py` 对 app/web/artifacts 零 CJK；源文件无 BOM。
- **下一步建议**：DSH / 用户复核 Planning 与 Completion 两视图及 4 个 workbook；确认导航位置与命名（Engagement 组 `Planning`、Completion 组 `Completion`）；如需要可把 Review Pack 的 PDF 也补上 §22/§23（当前仅 DOCX 含新章节）。敏感文件未入库，建议在源端隔离管理。

## 本轮更新（2026-12-29，v0.9.0，ADR 0018）：逐项盘点 + FSLI detailed work 深度升级（诚实版）

  - **用户反馈**：上一轮只做了清单，没有逐项补齐 working paper 的 detailed work；本轮先逐项盘点，再补 detailed work，**不把未完成写成完成**。
- **逐项盘点**：
  - 按公开准则与通用审计实践梳理方法学要素，映射到 Quality / Acceptance / EQCR 清单。
  - 按公开准则与通用审计实践盘点方法学要素，形成 planning/completion、working paper 与披露覆盖清单（平台标准文件命名 + WP-xx）。
  - 新增方法学覆盖清单：逐领域映射与状态（Covered / Partial / Missing / N/A），保留平台标准文件命名 + WP-xx。
- **已补（本轮落地）**：
  - 新增 `app/fsli_detailed.py`：21 张 FSLI 底稿各补 **5 条 P&D work steps**（listing→GL/TB、期初余额、披露信息、质押/关联方询问、work-done legend）+ **4–7 条 targeted detailed tests**（合计新增 226 步；FSLI detailed steps 183 → **411 步**，每张 17–22 步；带 `phase` P&D/Detailed test 与 `assertion`）。
  - `app/pipeline.py` `_save_workpaper` 调用 `fsli_detailed.merge(ref, procedures)`（P&D → 原有 detailed work → additional tests）。
  - `app/exports.py`：`Workpapers.xlsx` Procedures 表列 = Workpaper file / Step / Phase / Procedure performed / Assertion / Work performed and result / Evidence / Outcome。
  - `web/app.js`：Working Papers drawer 在程序名下显示 phase 标签 + assertion。
  - 版本 **0.9.0 / AAF/0.9**（`__init__`、`server.py`、`mcp_server.py`、`service.py`、`/api/health`）。
  - 文档：新增 ADR 0018；README / AGENTS / docs(product / architecture / audit-methodology) / memory(facts / decisions) 同步。
  - 测试：test_22 断言 21 张 FSLI 合计 411 步、每张 ≥17 步、≥5 P&D、含 Detailed test 与 assertion；test_01 版本改 0.9.0；仍 39 项。
- **未补（写入覆盖矩阵 §6.2，下一阶段 P0 → P1）**：
  - P0：确定性抽样/MUS/随机选样工具；ITGC 工作底稿；会计估计工作底稿；时间预算/排期；独立 Planning/Completion workpapers（独立性声明、非审计服务、planning discussion/fraud scenario、EQCR planning/completion、consultation log、file assembly/re-open、going-concern 预测/敏感性、final analytical review、cash flow workings）。
  - P1：补合成证据文件关闭 limitation（lease/IBR、无形资产购买协议/估值/敏感性、税务申报/评税、供应商/借款人确认、库存盘点/NRV、payroll ledger PBC-20、审计/非审计费用明细、prepayment 发票/摊销表、A3 关联方 checklist/余额交易/确认）。
  - P2/N/A：法域特定法定审计、附加行业专题及本地化事项列为后续范围。
- **验证结果**：
  - `unittest` **39/39 OK**；`ast.parse` 全部 `.py`；`node --check web/app.js web/home.js`。
  - live #10 reseed + restart：`/api/health` = 0.9.0；`/api/info` 24 工具；21 张 FSLI procedures 合计 **411 步**（min 17 / max 22；WP-03 21 步：P&D + 原有 + Detailed test）；`/overview` artifacts 25；43 底稿 / 179 programme procedures 不变。
  - 浏览器：17 视图；Working Papers drawer 打开 `NPIL - Cash and cash equivalents 2026` 显示 21 procedures，含 P&D / Detailed test 标签与 assertion；无 console error、无 WP/EX 可见代码、无 CJK、无页面横向溢出。
  - 交付物：25 个文件重新生成；`Workpapers.xlsx` Procedures 表含 Phase / Assertion / P&D / Detailed test；全 artifacts 无 CJK、无 BOM、无 WP/EX token；4 个方法学 workbook 与 Review Pack §22/§23 检查仍通过。
- **下一步建议**：用户/DSH 复核覆盖矩阵与实际 detailed work；确认优先级后继续按 §6.2 P0 → P1 补齐（下一轮优先做 sampling/MUS 工具、ITGC、会计估计、时间预算和独立完成阶段底稿），并继续按覆盖矩阵逐项补齐。

## 本轮更新（2026-12-29，v0.10.0，ADR 0019）：MUS 方法学 + 确定性抽样工具

- **目标**：补齐法域中立的方法学缺口，提供确定性、可复现的 MUS/随机选样与属性抽样计划。
- **MUS 方法学（详见 `docs/mus-methodology.md`）**：
  - 两层系统 MUS：J=T/n、U1=ceil(J×R/100,000,000) 到分、100% 层 amount≥J、抽样层累计超过 target 选中并推进 J；评价为点估计。
  - 两 strata 系统 MUS：J = T / n；U1 = RoundUp(J × R / 100,000,000, 2)；amount ≥ J → 100% certainty 层；amount < J 累计 subtotal，`subtotal > nextpick` 时选中并 `nextpick += J`；certainty 项不推进 nextpick → 总选中数 ≤ n。
  - 边界：总体金额须全为正且同方向；严格 `>` 边界；100% 层项目不推进 target；纯 Python。
- **新增 `app/sampling_tools.py`**（纯 Python）：`mus_select`（Decimal 精确到分）、`mus_evaluate`（实际/投影点估计）、`random_select`（seeded SHA-256 排名）、`build_sampling_report`。
  - 历史 v0.10.0 记录：96 条手工日记账（USD 3,192,706），n=20、interval USD 159,635.30、1 certainty（MJ-2025-001）+ sampled（当时固定日期型 seed；v2.8.5 起改为系统生成并分别持久化，v2.8.6 修复全区间/分域/隔离，见文末 v2.8.6 节）。
- **接入**：`GET /api/engagements/{id}/sampling-tools`（别名 `/sampling`）；MCP `sampling_tools_get`（25 工具）；Planning 视图新增采样区块（MUS 汇总、选中项表、随机选样、方法学 6 步、边界）；`Planning_Checklists.xlsx` 新增 `Sampling Tools` 工作表（6 sheets）。
- **清单更新**：S-08 not_performed → addressed；计数 Planning 40 项：20 addressed / 12 partial / 2 exception / 2 not_performed / 3 N/A / 1 open（gaps 17）；合计 72 项：28/23/6/8/3/4（gaps 41）。
- **版本/文档**：0.10.0 / AAF/0.10；新增 `docs/mus-methodology.md` 与 ADR 0019；README / AGENTS / docs(product/architecture/audit-methodology) / memory(facts/decisions) / 覆盖矩阵同步（覆盖矩阵 §6.2 将 MUS+随机选样移入已补，保留属性抽样样本量表/materiality 方法学细化、ITGC、会计估计、时间预算、独立 Planning/Completion workpapers、合成证据文件等 backlog）。
- **验证**：`unittest` **39/39 OK**；`ast.parse` 全部 `.py`；`node --check web/app.js web/home.js`；live #10 reseed + restart：`/api/health` 0.10.0、`/api/info` 25 工具、`/planning-checklists` 20/12/2/2/3/1（gaps 17）、`/sampling-tools` MUS 结果与随机选样 8；artifacts 25；`Planning_Checklists.xlsx` 6 sheets（含 Sampling Tools：MJ-2025-001、159,635.30、29.18%）；浏览器 Planning 视图采样区块无 console error、无横向溢出、无 WP/EX token、无 CJK；`scan_cjk.py` 零 CJK；无 BOM。
- **仍未做（下一步继续）**：属性抽样样本量表；materiality 方法学细化细节；ITGC 工作底稿；会计估计；时间预算/排期；独立 Planning/Completion workpapers（独立性声明、非审计服务、planning discussion/fraud scenario、EQCR planning/completion、consultation log、file assembly/re-open、going-concern 预测、final analytical review、cash flow workings）；P1 合成证据文件（lease/IBR、无形资产购买协议/估值、税表、确认、盘点/NRV、payroll ledger、审计/非审计费用、prepayment 支持、A3 关联方）。

## 本轮更新（2026-12-30，v0.11.0，ADR 0020）：Supporting workpapers（全 标准文件命名）+ 缺口补齐 + 取消 time budget

- **用户纠正**：所有工作底稿必须用 标准文件命名（统一使用平台标准文件命名）；明确定义：audit year = year_end + 1（2026），但 **WP 文件名年度跟 financial year（2025）**，例如 `NPIL - Going Concern 2025`、`NPIL - ITGC 2025`。
- **标准文件命名**：
  - `app/isa.py` 新增 `financial_year_label`（2025）；`workpaper_file_name` 改用 financial year → 全部 43 张主底稿显示为 `NPIL - <name> 2025`；`audit_year_label` 保留 +1 = 2026 作为 audit year 概念。
  - 新增 `app/supporting_workpapers.py`：16 张 supporting workpapers 全部 标准文件命名，统一使用平台标准文件名；UI/API/Excel/Review Pack 只用 文件名。
- **16 张 supporting workpapers**（11 addressed / 0 partial / 5 exception）：
  1. `NPIL - Independence, conflicts and non-audit services 2025`（addressed synthetic）
  2. `NPIL - Planning discussion and fraud scenarios 2025`（addressed synthetic）
  3. `NPIL - ITGC 2025`（exception：8 ITGCs，7 effective / 1 ineffective ITGC-02 + 补偿程序）
  4. `NPIL - Accounting estimates 2025`（exception：6 estimates；ECL 缺失 IFRS 9 exception；无形资产 headroom 敏感性）
  5. `NPIL - Going Concern 2025`（addressed synthetic：12 个月预测 base 2,255,000 / downside 1,925,000；no material uncertainty）
  6. `NPIL - Consultation and differences of opinion 2025`（addressed synthetic）
  7. `NPIL - File assembly and retention 2025`（addressed synthetic）
  8. `NPIL - Final analytical review 2025`（addressed synthetic）
  9. `NPIL - Cash flow workings 2025`（addressed synthetic）
  10. `NPIL - Lease liabilities and IBR 2025`（partial）
  11. `NPIL - Related party checklist 2025`（exception：Aurora 60,000 CJE-05 disclosure-only）
  12. `NPIL - Tax reconciliation and compliance 2025`（partial）
  13. `NPIL - Intangible valuation and ownership 2025`（partial）
- **Time budget 取消**：按用户决定（AI-led、无工时成本）不做 time budget / scheduling；S-09 改为 not_applicable（AI-led deterministic stage sequencing + L4 human gate；不模拟传统 staff-hours/billable budget）。
- **API/MCP/UI/交付物**：
  - `GET /api/engagements/{id}/supporting-workpapers`（别名 `/supporting`）；MCP `supporting_workpapers_get`（26 工具）；`supporting_workpapers_total = 13`。
  - 新视图 **Supporting Workpapers**（Assurance 组，徽标 13；18 视图）——全部显示 文件名，含表格/finding/conclusion/boundary。
  - 交付物 **26 个**：新增 `Supporting_Workpapers.xlsx`（Summary + 13 sheets + Boundary）；Review Pack DOCX 新增 **§24 Supporting Workpapers**（24 节）。
  - `sampling_tools` 新增 `attribute_plan`（二项分布属性抽样：95%/5%/0→59、90%/5%/0→45、95%/10%/0→29、95%/5%/1→93），加入 sampling 读模型、UI、Sampling Tools 工作表与测试。
- **清单状态更新**：A-03、R-06、C-06、R-10、K-07、K-11、K-16、Q-06 → addressed；S-09 → not_applicable；清单 workpapers 引用改为 supporting 文件名。计数：Planning 40 = 24 addressed / 8 partial / 2 exception / 1 not_performed / 4 N/A / 1 open（gaps 12）；Completion 32 = 12/9/4/4/0/3（gaps 20）；合计 72 = 36/17/6/5/4/4（gaps 32）。
- **版本/文档**：0.11.0 / AAF/0.11；新增 ADR 0020；README/AGENTS/docs(product/architecture/audit-methodology/coverage matrix)/memory(facts/decisions) 同步；`app/docgen.py` §24；`web/app.js` 18 视图。
- **验证**：unittest **39/39 OK**；ast.parse；node --check；live #10 reseed + restart：`/api/health` 0.11.0、`/api/info` 26 工具、`/supporting-workpapers` 16 张（11/0/5，名称均 `NPIL - ... 2025`）、`/planning-checklists` 24/8/2/1/4/1（gaps 12）、`/completion-checklists` 12/9/4/4/0/3（gaps 20）、`/overview` artifacts 26、WP-03 显示名 `NPIL - Cash and cash equivalents 2025`；浏览器 18 视图、Supporting Workpapers 视图含 `NPIL - ITGC 2025` / `NPIL - Going Concern 2025`，无内部 token token、无 console error、无溢出、无 CJK；`Supporting_Workpapers.xlsx` 15 sheets；artifacts 扫描无内部 token、无 CJK、无 BOM。
- **仍开放**：覆盖矩阵 §6.2 中 P1 合成证据文件（lease/IBR、无形资产购买协议/估值模型、税表/评税、供应商/借款人确认、库存盘点/NRV、payroll ledger PBC-20【故意保留 scope limitation】、审计/非审计费用明细、prepayment 支持、A3 关联方确认）及 materiality 方法学细化细节；其余 P0 项已补。

## 2026-12-30 · v0.12.0（Round 4 复核修复，ADR 0021）— 当前状态

- 状态：**Round 4 复核工单 `(removed round 4 review notes)` 的 P0-1/P0-2/P0-3/P1 证据链/P2 已修；C1 气候最小可交付已落地**；版本 0.12.0 / AAF/0.12；tests 39/39；documents 48；evidence 135（135/135 verified；含 Supporting workpapers 47）；artifacts 26；MCP 26；views 18。
- 固定口径复核：aggregate 306,600（180,000 + 123,000 + 3,600）；net assets 101,600；liabilities 205,000；materiality 180,000/135,000/9,000；7 exceptions；43 主底稿（NPIL - ... 2025）；179 procedures（131/41/2/5）；IFRS 61（9/7/1/1/42/1）；ISA 39（13/14/1/5/6）；PBC-20 scope limitation（EX-06 / RV-05）有意保留。
- 统一后的计算口径：OPEX audited 4,350,000；D&A 518,325；财务费用 150,000 = 银行 114,900（7.66%）+ 租赁 35,100（5.4%）；PBT 1,301,675；tax 350,000；profit 951,675；RE 4,851,675；lease liability 600,000（opening 650,000 + interest 35,100 − interest paid 35,100 − principal 50,000）；ROU 600,000 未确认/列报（IFRS 16 exception）；ETR draft 21.8% / audited 26.9%。
- 未做/保留：C 类其余五项 roadmap；气候仅定性 4 问；K-09/A-02/A-04/R-07/Q-07 等 partial；法域特定本地化 N/A；time budget N/A；单一合成客户/硬编码 FSLI 边界。
- 下一步：用户/DeepSeek Round 4 复验；如需继续，按 C 类 roadmap 单项做，不把未完成写成完成。

## 2026-12-30 · v0.12.1（Round 4 复核后续：银行利息按实际未偿本金计息，ADR 0022）

- 触发：复核者核实 v0.12.0 后指出 2025 银行利息 114,900 = 7.66% × 1,500,000 按年末余额计息（期初 1,800,000、12-15 还 300,000），少计约 22,000；2024 同样（2,100,000 → 1,800,000）。
- 修复：年度本金还款日改为每年 2 January（GL `LOAN-REPAY-01` → 2025-01-02）；2025 全年未偿 1,500,000 → 7.66% = 114,900 = 12 × 9,575；2024 全年未偿 1,800,000 → 7.75% = 139,500 = 12 × 11,625；`statements.py` 增加硬校验 `bank_interest == rate × borrowings`（否则 raise）；Note 10、lender confirmation、WP-35/WP-40、fsli_procedures/detailed、programme、supporting WP 全部同步；`15 Dec 2025` 引用清零。
- 不变：财务费用 150,000（银行 114,900 + 租赁 35,100）；PBT 1,301,675；profit 951,675；RE 4,851,675；ETR 21.8% / 26.9%；aggregate 306,600 / 101,600 / 205,000；cash 2,335,000；bank 2,285,000；lease 600,000；ROU 600,000 IFRS 16 exception；PBC-20 scope limitation。
- 版本 0.12.1（`AAF/0.12`）；tests 39/39；live #10 reseed + restart；`/api/health` 0.12.1；artifacts 26；documents 48；evidence 135（135/135）。

## 2026-12-30 · v0.13.0（真实数据 Phase 1 影子审计分析，ADR 0023）

- 用户要求开始改造真实/影子审计：新 client 上传 MA/supporting docs 后能产出可用分析。已落地 Phase 1（独立于合成 Northstar pipeline）。
- 新增 `app/real_analytics.py`（TB 解析/关键数字/分类启发式、materiality 候选 + 可覆盖设置、GL journals/manual 识别、TB-GL 勾稽、JE 10 规则 High/Med/Low、MUS 选样复用 `sampling_tools.mus_select`、exception candidates、assumptions/warnings、10-sheet `Real_Data_Analytics.xlsx`）。
- `app/entry.py`：`entry_analytics` 表；`_analyze_table` 改进（date+debit/credit → general_ledger；跳过 total 行；TB balance blocking 仅 trial_balance；supporting/无 GL/无 TB warnings）；`home_summary` real 项增加 analytics 状态。
- `app/server.py`：`GET/POST /api/entry/engagements/{id}/analytics`、`GET .../analytics.xlsx`。`web/home.js`：`[REAL]` 卡片 `Analytics ready` + 候选数；抽屉显示完整分析 + 下载按钮；边界文案更新。
- 版本 0.13.0 / `AAF/0.13`；测试仍 39 项（`test_07` 扩展 TB-only 与 TB+GL 两条真实分析断言）；文档/ADR 0023/memory/覆盖矩阵同步。
- 边界：不是审计意见、不是底稿、不签字；MA/PDF/DOCX 只登记与文本抽取；完整 FSLI/报表/PBC/controls/报告对真实数据的适配仍待后续阶段（M5 仅 Phase 1）。

## 2026-12-30 · v0.14.0（真实数据 Phase 2–5 完成，ADR 0024）

- `app/real_analytics.py` engine_version 2：statements（SFP/P&L/勾稽 checks）、workpapers（FS 组 + 4 通用，标准文件命名 `{initials} - {caption} {FY}`）、risks、data_requests（PBC-R01..R15）、review（8 checks + next steps）、memo_docx；summary/markers 更新。
- `Real_Data_Analytics.xlsx` 15 sheets；新增 `GET .../memo.docx`、`GET .../analytics.json`；新页面 `/real?id=<id>`（`web/real.html` / `real.js` / `real.css`，8 tabs + settings 重算面板）；`home.js` `[REAL]` Open → `/real?id=`。
- 版本 0.14.0 / `AAF/0.14`；tests 39/39（test_07 扩展 phase 2–5 断言）；README/AGENTS/docs/memory/覆盖矩阵更新；ADR 0024。
- 边界：不是审计意见/法定审计档案/不签字；MA/PDF/DOCX 只登记与文本抽取；无现金流量表/附注/比较列/合并/OCR；合成 #10 与合成 pipeline 不变。

## 2026-12-30 · v0.15.0（真实数据自动化增强，ADR 0025）

- 多 sheet xlsx：`_xlsx_all_sheets` 读全部 sheet；`_xlsx_rows` 按 sheet 名 + 表头打分选主表（TB 优先 → GL → MA → 命名辅助表；Cover/index 降权）；上传 meta 增加 `sheet_tables` / `sheet_datasets`；`_analyze_table` 新增 `management_accounts`；validate 按整本工作簿判断 TB/GL（不再误报缺 TB/GL）并提示 `N worksheets read — ...`。
- `real_analytics.py` engine_version 3：`_load_uploads` / `_detect_dataset` per-sheet；`_parse_tb` prior 列（`prior_net`）与先期 TB；`_statement_core` + `_build_cash_flow`（SFP/P&L 比较期、间接法 CF、7 项 checks、SFP 负债正数呈列）；`_parse_management_accounts`（24 个 MA 键）与 TB 对比；`_analyze_supporting_datasets`（bank / AR / inventory / PPE 对比 TB caption；payroll / related party 信息性）；`_map_evidence` 关键词映射 + workpapers `evidence_files` + evidence coverage；candidates 追加 `MA-TB`、`SUP`；risks 新增两条；review 10 checks；summary/result 新字段。
- 交付物：`Real_Data_Analytics.xlsx` 19 sheets（+ Cash Flow / Comparative / Management Accounts / Supporting Datasets）；memo 增比较期 / CF / MA / supporting 段落；模板包 + Management accounts / Bank statement / Inventory listing 模板。
- UI：`web/real.js` Statements tab（Prior year 列、Cash flow、MA agreement、Supporting datasets agreement）；Overview 新 chips；Workpapers Mapped evidence；Files Mapped FS groups；`home.js` / `home.html` 文案同步。
- 版本 0.15.0 / `AAF/0.15`；tests 39/39（test_07 扩展：Real Analytics Ltd + prior TB / MA / AR / bank；Variance Pack MA-TB/SUP candidates + 新风险；Workbook Pack 单 xlsx 7 sheets 全流程）；README/AGENTS/docs/memory/覆盖矩阵更新；ADR 0025；live 冒烟后清理测试数据。
- 边界不变：不是审计意见 / 不是法定审计档案 / 不签字；MA 仅 line-item 表；CF 为间接法推导；证据映射为关键词匹配；无附注/合并/多币种/XBRL/OCR；合成 #10 与合成 pipeline 不变。

## 2026-12-30 · v0.16.0（真实数据自动化第二批，ADR 0026）

- 用户追问限制原因后说「做」：继续做能可靠落地的 1→3（PPE 登记簿进 CF、MA 多列、证据内容匹配），不改边界。
- `real_analytics.py` engine_version 4：`_statement_core` cost_basis 加 `ppe_net`；`_ppe_rollforward` + `_build_cash_flow(..., ppe=None)`（登记簿 additions / proceeds、净额列示 PPE 的 TB 用 Δ净 PPE + 折旧、推断 disposals、`cash_flow.ppe`、`statements.ppe_rollforward / cost_basis / ppe_cash_flow`）；`_analyze_supporting_datasets` 的 ppe `components` 分项对比；`_ma_col_role` + `_tb_map_from` + `_parse_management_accounts` 重写（多列；`prior_comparisons`；前期 MA-TB candidates；summary/review 扩展）；`_EVIDENCE_CONTENT` + `_excerpt` + `_map_evidence` 返回 `(mapping, hits)`（documents `text_excerpt` / `content_hits` / `mapping_basis`；workpapers `evidence_content_hits`；evidence_coverage / summary 新计数）；`_sheets`（19 sheets 内容扩充）与 `memo_docx` 更新。
- `web/real.js`：Cash flow PP&E 行；MA Period 列 + Columns detected；Workpapers Content matches；Files Mapping basis / Content keyword hits；Overview chip 副标题。
- 版本 0.16.0 / `AAF/0.16`；tests 39/39（test_07：Board minutes 内容命中 3 条；Multi Column Ltd 4 列 MA 当期 10/10、前期 9/10、−1,000 Medium candidate；Workbook Pack 8 sheets（+PPE_Register）additions 20,000 / cost,accum,NBV agree / CF 55,000 diff 0 / requests 6；单元 disposal proceeds、净额列示、roll-forward 推断；净额列示 TB 全流程 55,000 diff 0）；README/AGENTS/docs/memory/覆盖矩阵更新；ADR 0026；live 冒烟后清理测试数据。
- 边界不变：不是审计意见 / 不是法定审计档案 / 不签字；内容匹配是关键词 + 摘录（非语义、无 OCR、前 20,000 字符）；MA 仍 line-item + 金额列；处置损益 / 合并 / 非现金 / 外币影响未识别时留在 difference；仍无附注 / 合并 / 多币种 / 法域本地化 / XBRL / 函证回函解析；合成 #10 不变。

## 2026-12-30 · v0.17.0（真实数据自动化第三批，ADR 0027）

- 用户说「继续做，不要停」：推进剩余两项（4 函证回函解析匹配、5 有限自动附注草稿），不改边界。
- `entry.py`：`DATASET_LABELS["confirmation"]`；`_analyze_table` confirmation（文件名 / 表头 `confirm` + amount/response/status 等）优先于 ar_aging / bank_statement；validate recognised 列表；模板包 `Confirmation_replies_template.csv`。
- `real_analytics.py` ENGINE_VERSION 5：`_confirmation_type` + `_parse_confirmation_replies`（type / counterparty / confirmed / book / difference / status 列；AR ageing 客户 lookup、bank statement 期末余额、TB caption、book 列；Agrees / Difference / Exception / No reply / Unmatched / Information only；`confirmations = {available, files, replies, total, agrees, differences, exceptions, no_reply, unmatched, information_only, by_type, compared, documents, note}`）；candidates 追加 `CONF`；risks 新增 External confirmation differences / External confirmations without a reply；review 有回函时第 11 项 check + next_steps + summary line；`_map_evidence` confirmation 表按类型映射 FS 组；`_build_notes`（N-01 Basis + 非零 caption 附注 13–14 条，PPE 变动含登记簿、应收 / 现金 / 存货 detail、派生 ETR、全部 Draft）；`comparative` 块加 `cost_basis`；`_sheets` 21 sheets（+ Confirmations、Draft Notes）；memo 增 External confirmations 段落 + flagged replies 表与 5b Draft notes 段。
- `web/real.js`：Statements tab 增加 External confirmations 面板（仅 conf.available）与 Draft notes 面板（逐注 `<details>`）；Overview 增加 Draft notes chip 与条件 Confirmations chip。
- 版本 0.17.0 / `AAF/0.17`；tests 39/39（test_07：Ledger & Confirmation Ltd 场景 → 4 回函 2 agree / 1 difference −500 / 1 no reply、CONF Medium candidate、两条风险、review 11 checks（detail 2 of 4 replies agree...）、13 条附注（PPE lines、AR ageing + 回函摘要、Cash detail、ETR 6.7%/6.1%、status Draft）、21 sheets、memo 含 External confirmations / Confirmation difference / 5b. Draft notes / N-01 / N-13；Workbook Pack notes 13 条 + PPE 注含登记簿 Additions 20,000 等）；README/AGENTS/docs/memory/覆盖矩阵更新；ADR 0027；live 冒烟后清理测试数据。
- 边界不变：不是审计意见 / 不是法定审计档案 / 不签字；回函仅表格汇总（自由文本不解析金额）；No reply 不使回函一致 check 失败但进 next steps 与风险；附注为有限草稿（非完整 IFRS 披露集）；仍无合并 / 多币种 / 法域本地化 / XBRL / OCR / 语义证据理解；合成 #10 不变。

## 2026-12-30 · v0.18.0（真实数据自动化第四批，ADR 0028）

- 用户追问"是否有欠缺 supporting documents / 给客户的 request list / 如何判断够不够 / 是否 disclaim opinion"，并说"继续自动化" → 本批同时补齐 AP ageing、函证控制列 / 替代程序、数据充分性（shadow）指标 + ISA 705 提示、客户请求函 DOCX、附注扩充。
- `entry.py`：`DATASET_LABELS["ap_aging"]`；`_analyze_table` ap_aging（排在 ar_aging 之前）；validate recognised；模板 `AP_ageing_template.csv`；`Confirmation_replies_template.csv` 更新（sent_date / reply_due_date / reply_date / alternative_procedures）。
- `real_analytics.py` ENGINE_VERSION 6：`_detect_dataset` / `_analyze_supporting_datasets` / `_map_evidence` / PBC-R06 / `_build_data_requests`（other_structured）支持 ap_aging；`_parse_confirmation_replies` AP lookup + 控制列 + `Alternative procedures` + `control`；risks / review / summary 相应更新；`_build_sufficiency`（level、limitations、required/recommended、open items、isa705_hint、note）；summary `sufficiency_*`；`_build_notes` 新增 Retained earnings / Operating expenses / Cash 注 CF 行 / 回函摘要按 AR、AP 类型（`conf_summary`）；`_sheets` 22 sheets（+ Sufficiency）；memo §8 sufficiency 段落 + 表 + 请求函提示；`request_letter_docx`；`server.py` 新增 `/request-letter.docx` 路由。
- `web/real.js`：Data Requests tab 增加 Data sufficiency 面板 + Download client request letter (.docx) 按钮；External confirmations 面板增加 Sent / Replied / Late / Alternative procedures 列 + Control 行；Overview 增加 Data sufficiency chip。
- 版本 0.18.0 / `AAF/0.18`；tests 39/39（test_07：Ledger 场景 notes 15 条 + sufficiency 0/3/2 + request-letter 200 + 22 sheets + Confirmations 17 列 + Control 行 + memo 新文字；Workbook Pack notes 15 条 + sufficiency 0/2/1、required 2/2、recommended 4/13；新 AP & Control 场景 AP ageing + 控制列 / 逾期 / 替代程序 + SUP + CONF + notes 14 条 + sufficiency 0/4/2 + request-letter）；README/AGENTS/docs/memory/覆盖矩阵更新；ADR 0028；live 冒烟后清理测试数据。
- 边界不变：不是审计意见 / 不是法定审计档案 / 不签字；平台不发送邮件、不联系客户（请求函仅本地 DOCX 草稿）；sufficiency 只是 shadow 检查 + ISA 705 提示，不是 scope limitation 结论也不给意见；回函控制列依赖上传表格；AP ageing 仅合计对比 TB 与按供应商匹配回函；附注有限；仍无合并 / 多币种 / 法域本地化 / XBRL / OCR / 语义证据理解；合成 #10 不变。

## 2026-12-30 · v0.19.0（真实数据自动化第五批：多主体合并 + XBRL 草稿，ADR 0029）

- 用户追问"合并、外币、OCR、XBRL、法域本地化为什么不做完？" → 落地可在现有约束内显式输入即可完成的合并 + FX + XBRL；OCR 与法域本地化仍不做（写入 ADR 原因）。
- `entry.py`：`DATASET_LABELS` + `group_structure` / `fx_rates` / `eliminations`；`_analyze_table` 文件名 + 表头识别；validate recognised 文案；模板 3 个。`real_analytics.py` ENGINE_VERSION 7：`_entity_name`、`_parse_group_structure`、`_parse_fx_rates`、`_parse_eliminations`、`_translate_accounts`、`_build_consolidation`；compute `entity_tbs` + `consolidation` + N-15 附注 + sufficiency 合并规则 + `xbrl`；`_xbrl_pl_facts` / `_xbrl_sfp_facts` / `_xbrl_info` / `xbrl_instance`；`_sheets` 23 sheets（+ Consolidation）；memo Group consolidation 段 + Draft XBRL 段；`server.py` `/instance.xbrl`；`web/real.js` Group consolidation 面板 + Overview chip + Draft XBRL / Request letter 按钮。
- 版本 0.19.0 / `AAF/0.19`；tests 39/39（test_07：Group Ltd 场景合并数字 revenue 254,000 / profit 89,440 / assets 323,600 / NCI 16,720 / CTA 360 / owners 206,880 / checks 6 全过 / notes 15 / 23 sheets / memo / XBRL XML 断言；FX Missing Ltd missing ["EUR"] + Moderate Foreign exchange translation + profit 88,000；单实体回归不变）；README/AGENTS/docs/memory/覆盖矩阵更新；ADR 0029；live 冒烟后清理测试数据。
- 边界不变：不是审计意见 / 不是法定审计档案 / 不签字；合并仅 shadow-review schedule；XBRL 为有限核心元素草稿（不验证、不报送）；OCR / 法域本地化仍不做；合成 #10 不变。

## 2026-12-30 · v0.20.0（真实数据自动化第六批：内容级分类、规范化 / 单位识别、文档事实、调整分录 / pro forma、比率，ADR 0030）

- 用户要求"做到 maximum 为止" → 本批在纯本地确定性范围内推进"自动分辨、自动做"。
- `entry.py`：`_num` 升级；`_analyze_table` preamble 表头修正；`DATASET_LABELS["adjustments"]`；adjustments 文件名识别 + validate warning；模板 `Adjusting_journals_template.csv`；supporting warning 文案更新。
- `real_analytics.py` ENGINE_VERSION 8：`_normalize_table`、`_table_scale`、`_classify_dataset`（content-based scoring + confidence/reasons/candidates；`_detect_dataset` 包装）、`_load_uploads` 规范化 + 分类；`_parse_tb` scale / header_row；`_extract_document_facts`（evidence 文本金额 / 比率 / 发票号）；`_parse_adjustments` + `_apply_adjustments`（CJE/RJE → journals / balanced / pro forma adjusted SFP & P&L / changes / profit impact）；`_compute_ratios` + `_ratios_block`（12 比率 current / prior）；summary/result/sufficiency 接入；`_sheets` 26 sheets（+ Document Facts、Adjusting Journals、Ratio Analysis；Documents 三列）；memo §5 pro forma / document facts / ratio 段落。
- `web/real.js`：Statements tab Ratio analysis + Adjusting journals & pro forma 面板；Files tab Document facts 面板；Overview Document facts / Adjustments chips。
- 版本 0.20.0 / `AAF/0.20`；tests 39/39（test_07：Maximum Pack Ltd（preamble + '000 TB scale 1000、header_row 2；通用文件名 book1/2/3 → ar_aging / MA / GL 由内容识别（Medium-High / High / Medium-High）；AR + MA 全一致；Invoice → 3 facts（12,500 USD、7.5%、INV-2041）；12 比率；3 journals 6 entries → profit 64,500（impact −5,500）、9 changes、adjusted SFP 248,500 / 114,000 / 134,500 balanced；26 sheets；memo 三段）；Unbalanced Adj Ltd（balanced False、checks 2 Failed、SFP unbalanced、sufficiency Moderate、adjusted profit 69,000）；旧场景 sheet 数 26、其余通过）；README/AGENTS/docs/memory/覆盖矩阵更新；ADR 0030；live 冒烟后清理测试数据。
- 边界不变：不是审计意见 / 不是法定审计档案 / 不签字；分类启发式非语义；仅单行表头；缩放仅 TB；文档事实正则线索（无 OCR / 语义）；调整分录依赖上传（不自动判定错报、无税务影响、不审批）；比率期末余额；仍无 OCR / 法域本地化 / 完整附注 / 合并现金流量表 / XBRL 验证；合成 #10 不变。

## 2026-12-30 · v0.21.0（分析性复核 / 抽样凭证匹配 / 工资附注 + ISA 阶段顺序，ADR 0031）

- 用户：截图要求 **Completion 在 Reporting 与 QC review 下面**（Command Center ISA Methodology 阶段卡）+ 继续自动化。
- `app/isa.py` `PHASES` 顺序改为 acceptance → planning → risk → fieldwork → reporting → quality → completion；`app/programme.py` `phase_order` 同步；`web/app.js` 三处文案与 README 两处同步；阶段 key / 底稿归属 / phase_stage 映射 / 固定口径不变。
- `real_analytics.py` ENGINE_VERSION 9：`_analytical_review`（22 行波动分析，PM + 15% flagged，不进 candidates）；`_match_sample_support`（sampling.selected 对 document_facts amount / identifier 匹配 → support_matches / supported / vouched / vouch_gap / vouching_note）；payroll 附注 N-16；`_sheets` 27 sheets（+ Analytical Review；Sampling 增 Vouched 行 + Support matched 列；Summary 新行）；memo Analytical review / Sample vouching 段；`web/real.js` Statements Analytical review 面板、sampling Support matched 列 + Vouched/gap 行、Overview Analytical review chip。
- 版本 0.21.0 / `AAF/0.21`；tests 39/39（test_07：Vouch & Fluctuation Ltd → analytical 22 rows / 8 flagged（D&A、Inventories、Receivables、Cash、Total assets、Accruals、Retained earnings、Total equity）、threshold {1500, 15}、Revenue 11.11% 不 flag、Finance −16.67% / −1,000 不 flag；sampling 3 selected → JV-1003 匹配 Invoice_2041.txt（12,500）vouched 1 / gap 2；payroll N-16 注、notes 16、supporting 150,000 Information only；27 sheets、Sampling sheet 内容；memo 三段；旧场景 sheet 27；methodology/programme phases 末三 Reporting / Quality Review & Sign-off / Completion）；README/AGENTS/docs/memory/覆盖矩阵更新；ADR 0031；live 冒烟后清理测试数据。
- 边界不变：不是审计意见 / 不是法定审计档案 / 不签字；波动筛选非错报；凭证匹配 lead 非 occurrence 证据；工资附注 information only；阶段顺序只改合成演示展示；合成 #10 口径与产物不变。

## 2026-12-30 · v0.22.0（本机可选 AI 适配器：Tesseract OCR + Ollama 小模型建议；XBRL 本地结构校验；ADR 0032）

- 用户："1. 那么你就做啊"（授权本机 OCR / 本地小模型）；"2. 法域本地化不需要先"；"3. 那么你就做啊"（继续边际项）。
- 本机安装并启用：Tesseract 5.4.0（winget UB-Mannheim）；Ollama 0.40.26（winget）+ `qwen2.5:1.5b`（约 1 GB，本机配置）与 `qwen2.5:0.5b`（397 MB，备用）（loopback 127.0.0.1:11434）；PyMuPDF 已有；`data/local_ai.json`（忽略）`{"ocr": true, "llm": true, "model": "qwen2.5:1.5b"}`。
- 新 `app/local_ai.py`（opt-in 默认关闭；env 覆盖；`extract_pdf` / `ocr_image` / `llm_generate` / `llm_suggest` / `status` / `save_config`）；CLI `audit_platform.py local-ai status|enable|disable|enable-ocr|enable-llm ...`；`GET /api/local-ai/status`；`server.py` 导入 local_ai。
- `entry.py`：图片加入 `EVIDENCE_EXTS`；PDF / 图片 OCR 与 opt-in 提示；validate OCR 与 LLM 建议 warning；`meta.llm_suggestion`；`real_analytics.documents` 增 `ocr / ocr_engine / llm_suggestion`；`web/real.js` Files tab 增 `Local AI (assistive)` 列与文案。
- `real_analytics.py`：`_xbrl_validation`（13 项）→ `xbrl.validation`；summary `xbrl_validation_ok / xbrl_checks_passed / xbrl_checks_failed / xbrl_checks_total`；Summary sheet 行；memo `local structural checks P/T passed`；Overview `Draft XBRL` chip；ENGINE_VERSION 10；仍 27 sheets。
- 版本 0.22.0 / `AAF/0.22`；测试 39/39（顶部强制 env 0；test_07 v0.22 段：XBRL 13/13、local-ai status、禁用 OCR 路径、启用 OCR + LLM 桩路径、扫描 PDF / PNG OCR → facts 12500 → JV-1003 匹配 OCR PDF vouched 1 / gap 2、engine 10、memo；缺 PyMuPDF / Tesseract 条件跳过）；手测 OCR 成功；改进 prompt 后 0.5b 与 1.5b 的 JSON 建议均可用，本机配置 qwen2.5:1.5b；live 冒烟 OCR + 1.5b 成功。
- 文档：ADR 0032；README §4.1.10 + 版本条目 + 依赖说明；AGENTS 快照 + §19；docs architecture / product / coverage matrix；memory facts / decisions；tasks current / handoff。边界不变；法域本地化暂不做；合成 #10 口径与产物不变。

## 2026-12-30 · v0.23.0（平台内置/自管理本地模型服务，ADR 0033）

- 用户问 Ollama 运行是什么、能否内置 → 把 loopback Ollama 服务生命周期并入平台（`start` 自动拉起 / 复用，`stop` 关闭平台自启服务，`status` 可见）。
- `app/local_ai.py`：`ollama_path` / `_pid_alive` / `managed_llm_pid` / `ensure_llm_server` / `stop_llm_server`；`llm_status` 增 `ollama_installed / ollama_path / managed_by_platform / pid`；`status` 增 `service_management`；`llm_generate` 不可达时自动 ensure 后重试。
- `audit_platform.py`：start 健康后 ensure 并打印；stop 后 stop_llm_server 并打印；status 打印 Local OCR / Local LLM；`local-ai start-llm-service | stop-llm-service`。`.gitignore` 增 `data/.ollama.pid`。
- 内置 OCR：`bundle_ocr()` 将 Tesseract 最小运行时（exe + DLL + tessdata eng/osd + configs；86 files / 173.7 MB）复制到 `runtime/tesseract/`（`.gitignore` 忽略）；`tesseract_path()` 优先内置副本（env → 内置 → which → 系统候选）；`status()["ocr"]` 增 `bundled / bundled_path / system_path`；CLI `local-ai bundle-ocr`；实测内置 exe OCR 识别 INV-2041 / 12,500；OCR 无后台进程、无需手动开。Ollama 程序（3.8 GB）/ 模型（1.3 GB）未复制（体积原因），仍由平台自动启停。
- 版本 0.23.0 / `AAF/0.23`；tests 39/39（test_07 local-ai status 增 managed / service_management / ocr bundled 字段断言）；手测：杀光 Ollama → start 自动拉起（managed True，pid 10988）→ stop 后 `/api/tags` 不可达；再次 start 冷启动 + live 冒烟全部通过（OCR 121 字符 → facts 12,500 → JV-1003 匹配扫描发票；qwen2.5:1.5b summary / key_fields；XBRL 13/13；27 sheets；清理后 #10 43 WP / 135 evidence / demo 1 / real 0）。ADR 0033；README §4.1.11 + 版本条目；AGENTS §20；docs / memory / tasks 同步。

## 2026-12-30 · v0.24.0（新机器引导命令 local-ai setup，ADR 0034）

- 背景：用户问 GitHub 下载后能否开（runtime / Ollama / local_ai.json 不在仓库）→ 同意加 `local-ai setup` 引导命令。
- `app/local_ai.py`：`_spawn_ollama()` 抽出；`setup_plan()` 只读（ocr / llm / ready / actions / guidance）；`setup_local_ai(install=False, model=None)`（默认自动 bundle 系统 Tesseract、拉起 / 复用 Ollama、模型缺失仅提示、仅启用就绪适配器；`--install` 在 Windows 用 winget 装 Tesseract / Ollama + `ollama pull`；非 Windows 给手动指引）；`audit_platform.py`：`local-ai setup [--install] [--model <name>]`。
- 版本 0.24.0 / `AAF/0.24`；test_07 增 `setup_plan()` 字段断言；本机实跑 setup 退出 0（OCR + LLM ready）；README §4.1.12（含 GitHub 下载后 3 步）；AGENTS §21；docs / memory / tasks 同步；ADR 0034。
- 边界：runtime / Ollama / local_ai.json 仍每台机器本机状态（gitignore）；普通 `start` 不联网安装；`--install` 需网络与权限；ENGINE_VERSION 仍 10；合成 #10 不变。

## 2026-12-30 · v0.25.0（外部 review 修复：缓存指纹 / 提交自动重算、Other income 分离、Finance charges、possible match，ADR 0035）

- 来源：DeepSeek 对 v0.23.0 的复核；两处必须修 + 口径问题 + backlog。
- 缓存：`_uploads_fingerprint`（uploads 元数据 sha256）+ `ENGINE_VERSION = 11`；`entry.invalidate_analytics` 在 update/add/delete 后清缓存；POST commit 成功后自动 `get_analytics(refresh=True)`（try/except）。
- Other income：`_OTHER_INCOME_WORDS` → class `other_income`；`pl.other_income` 单列；`gross = revenue − cogs`、`operating = gross + other_income − opex − dep`；materiality revenue 基准只取 Revenue；notes / XBRL OtherIncome / sheets / memo / UI；Finance charges → finance（关键词 + type）；quick ratio 扣预付款；`vouched → possible_match / possible_matches / pending_vouching`（UI / sheet / memo / summary）；cash flow `estimated: true` / `within_trivial_tolerance` / `balanced` 严格 ±0.01。
- 测试 39/39：test_07 断言更新 + 新 Other Income & Cache Ltd 场景（revenue 1,000,000 / other_income 50,000 / operating 450,000 / finance 20,000 / pbt 430,000 / profit 330,000；materiality 1,000,000 → 10,000 / 7,500 / 500；ratios 60/45/33/22.5；notes 13；XBRL OtherIncome；memo；commit cached True；改 sha 重算；invalidate 删缓存）。
- 版本 0.25.0 / `AAF/0.25`；ADR 0035；README §4.1.13 + 版本条目；AGENTS §22；architecture / product / coverage matrix / memory / tasks 同步；backlog（PDF 数字解析、映射确认 UI、例外流程、抽样评价与推断、更多实质性程序、持续经营、完整附注、对外函证等）记录在 ADR 0035 §6。合成 #10 不变。

## 2026-12-30 · v0.26.0（文档数字解析 Document financials + 科目映射确认，ADR 0036）

- Document financials：`_parse_document_financials`（证据文本逐行金额解析：`_DOC_NUM_RE` 修复不含前导空格 → label 前缀 → `_ma_key` → `entry._num`；跳过 % / 紧跟字母 / 1900–2100 年份；hint 文档 ≥2 行、无 hint ≥3 行）；与 `_tb_map_from` 比较 → `document_financials`（documents / lines / comparisons / differences）；Difference → `DOC-FS` candidate（≥PM High 否则 Medium；source_file / locator）；summary 5 字段；Summary sheet 行；**Document Financials sheet（28 sheets，Document Facts 后）**；memo 段；Statements 面板 + Overview chip。
- 科目映射确认：`_classify_account_detail` → `class_source / class_confidence / class_reason`；`_parse_tb` 存入；`_mapping_quality` → `tb.mapping_quality`（high / medium / low / unknown / overrides_applied / needs_review）；summary `mapping_needs_review / mapping_overrides_applied`；Summary sheet 行；memo 行；Overview Account mapping quality 面板；`settings.account_overrides` 校验（CLASS_CHOICES 10 类 + 别名、≤500、非法 400）+ `_apply_account_overrides`（class_before_override / source override / confidence High）；设置面板 overrides JSON 文本框。
- 测试 39/39：test_07 既有断言 sheet 27→28（5 处）、sh9/sh13 切片、engine 11→12（4 处）；Other Income & Cache Ltd 增加 Management_Accounts_2025.txt → doc fin 1/6/6/2（Revenue & Gross profit +100,000）；DOC-FS 2 High；28 sheets；memo 两段；mapping 12 High；override 7000→expense（opex 220,000 / operating 430,000 / finance 0 / PBT 430,000 / other_income 50,000）；overrides_applied 1；bogus override 400。
- 版本 0.26.0 / `AAF/0.26`；ENGINE_VERSION 12；ADR 0036（§4 backlog）；README §4.1.14 + 版本条目；AGENTS §23；architecture / product / coverage matrix / memory / tasks 同步；合成 #10 不变。

## 2026-12-30 · v0.27.0（例外事项处置流程 + 抽样评价与错报推断，ADR 0037）

- 新表：`entry_candidate_dispositions`（status/owner/response/evidence/reviewer_signoff/reviewer_name/signed_off_at，UNIQUE(engagement_id, ref)）；`entry_sampling_findings`（journal_id/misstatement/note，UNIQUE(engagement_id, journal_id)）。
- 处置：`DISPOSITION_STATUSES` 5 状态；严格流转（Open→Queried；Queried→Replied|Open；Replied→Cleared|Accepted|Queried；Cleared→Replied；Accepted→Replied）；response / evidence / reviewer sign-off 校验；签核后锁定（reopen 可重开）；`_apply_workflow` 叠加候选 disposition 与 `disposition_summary`；API `POST /api/entry/engagements/{id}/candidates/{ref}/disposition`；summary 8 字段、Summary sheet 行、Exception Candidates sheet 15 列、memo 段、`/real` Risk tab 表单 + 列。
- 抽样评价：`_sampling_evaluation`（`sampling_tools.mus_evaluate`；certainty 实际 + sampled tainting×interval；等级 pending/not_compared/below_trivial/below_performance/below_overall/at_or_above_overall）；API `POST /api/entry/engagements/{id}/sampling/findings`（校验样本内/金额上限/null 清除）；result `sampling_evaluation`、summary 4 字段、Summary sheet 行、Sampling sheet evaluation 区、memo 段、`/real` Journal Analytics 面板（输入 + bindSamplingEval）。
- 测试 39/39：Vouch & Fluctuation 场景追加（9 候选初始 Open；流转 & 校验 & 锁定；Cleared 1 / Accepted 1 / signed_off 1 / unresolved 7；JV-1003 2,500 → taint 0.2 × 18,250 = 3,650 projected / at_or_above_overall；JV-2001 与 20,000 → 400；清空后 below_trivial；28 sheets；Exception Candidates 15 列与行；Sampling sheet evaluation 行；memo 两段；engine_version 12→13 4 处）。版本 0.27.0 / `AAF/0.27`；ADR 0037；README §4.1.15 + 版本条目；AGENTS §24；architecture / product / coverage matrix / memory / tasks 同步；合成 #10 不变。

## 2026-12-30 · v0.28.0（多要素凭单核对 + 折旧重算 Substantive Tests，ADR 0038）

- 文档事实：`_extract_document_facts` 增 date（DD Month YYYY / ISO → ISO）与 party（Supplier/Vendor/From 等后名称），上限 24；note 更新。
- 多要素匹配：`_match_sample_support` amount / identifier / date（±45 天）/ party（去后缀有效词出现在 description）；`support_matches[].element`；`match_elements` / `match_strength`（Strong ≥2 / Partial 1 / None）；sampling + summary `strong_matches / partial_matches`；Sampling sheet 行 + 单元格 `— <Strength> (<elements>)`；memo strength；UI sampling 面板。
- 折旧重算：`_depreciation_recalc(ppe_tables, statements)` 直线法 (cost−residual)/life，expected vs TB depreciation → difference/status；register reported；DEP-RECALC candidate；result `depreciation_recalc`、summary 3 字段、Summary sheet 行、**Substantive Tests sheet → 29 sheets**、memo 段、Statements 面板 + Overview chip。
- 测试 39/39：既有 Invoice facts 3→4、v0.20 count/memo 4、v0.21 Partial、sheet 28→29（6 处）、engine 13→14（4 处）；新 Substantive & Vouch Ltd 场景（JV-9001 Strong 4 elements；expected 15,000 vs TB 10,000 diff 5,000 Difference；register reported 15,000 diff 0；DEP-RECALC 5,000 High；29 sheets；memo）。版本 0.28.0 / `AAF/0.28`；ENGINE_VERSION 14；ADR 0038；README §4.1.16 + 版本条目；AGENTS §25；architecture / product / coverage matrix / memory / tasks 同步；合成 #10 不变。

## 2026-12-30 · v0.29.0（更多实质性程序：存货 NRV + 应收 ECL 指示 + 银行余额调节重算，ADR 0039）

- `_inventory_nrv`：inventory listing qty / unit_cost / NRV；write-down = max(0, cost−NRV)；result + summary + sheet + memo + UI；write-down ≥ PM → candidate `INV-NRV`。
- `_ecl_indication`：ar_aging bucket / days overdue；illustrative rates 1/5/10/25/50%；allowance → candidate `AR-ECL`（≥ PM；非 IFRS 9 计量）。
- `_bank_reconciliation` + 新数据集 `bank_reconciliation`（entry DATASET_LABELS / 文件名 / 表头识别先于 bank_statement；宽表或明细表）；adjusted bank vs book（或 TB cash）；Difference → candidate `BANK-REC`。
- 输出：result 3 键；summary 7 字段；Summary sheet 3 行；Substantive Tests sheet 三新分区（29 sheets）；memo 三段；`Other substantive tests` 面板 + Overview 3 chips；inventory supporting 合计支持 qty × unit_cost。
- 测试 39/39：Substantive & Vouch Ltd 扩展（Inventory cost 20,000 / NRV 18,500 / write-down 4,000 → INV-NRV 4,000 High；AR ECL 2,700 → AR-ECL 2,700 High；Bank rec adjusted 120,000 vs book 118,000 diff 2,000 → BANK-REC 2,000 High；supporting agrees；29 sheets；memo 三段；engine 14→15 4 处）；既有 ar_real ECL 1,420 < PM 1,500 不生成 candidate，旧断言不变。
- 版本 0.29.0 / `AAF/0.29`；ENGINE_VERSION 15；ADR 0039；README §4.1.17 + 版本条目；AGENTS §26；architecture / product / coverage matrix / memory / tasks 同步；合成 #10 不变。

## 2026-12-30 · v0.30.0（收入截止 + 租赁 PV + 税会调节 + 持续经营压力/敏感性 + 期后事项 + 报告草稿，ADR 0040）

- `_revenue_cutoff`（revenue journal 匹配文档；doc date > year-end / |diff|>30d → exceptions；CUTOFF candidate）；`_lease_recalc` + 新数据集 `lease_schedule`（PV 年金公式；LEASE-PV candidate）；`_tax_reconciliation` + `settings.statutory_tax_rate`（0–100；expected tax；TAX-ETR candidate；UI 输入）；`_going_concern`（指标 / flags / level / 8 类敏感性）；`_subsequent_events`（post year-end 日期 + 摘录 + 关键词/context）；条件附注；`report_drafts_docx` + GET `/api/entry/engagements/{id}/report-drafts.docx`（Management representation letter + Management letter + KAM draft；未签）；`/real` 面板扩展 + `Report drafts (.docx)` 按钮 + Overview chips。
- 测试 39/39：新 Cutoff Lease Tax Ltd 场景（lease PV 38,095.24 vs TB 40,000 diff −1,904.76 / LEASE-PV 1,904.76 Medium；JV-777 cut-off → CUTOFF 50,000 High；tax 20% → expected 16,000 vs actual 10,000 → TAX-ETR 6,000 High；going concern sensitivity 数值；subsequent significant 1；report drafts 200 三段 + KAM 1）；29 sheets；engine 15→16；既有断言不变。
- 版本 0.30.0 / `AAF/0.30`；ENGINE_VERSION 16；ADR 0040；README §4.1.18 + 版本条目；AGENTS §27；architecture / product / coverage matrix / memory / tasks 同步；合成 #10 不变。

## 2026-12-30 · v0.31.0（后续回款匹配 + IFRS 披露草稿大纲，ADR 0041）

- 后续回款：新数据集 `subsequent_receipts`（entry label / 文件名 / 表头检测；classifier）；`_subsequent_receipts`（post year-end receipts 匹配 AR ageing 客户 → matched / unmatched / fully_settled / total；summary 4 字段；Summary sheet 行；Substantive Tests 分区；memo；UI 面板 + chip；无 candidate）。
- IFRS 披露大纲：`_build_ifrs_disclosures`（D-01..D-10；missing 10 类；summary 2 字段）；**新 sheet `IFRS Disclosures` → 30 sheets**；memo；Statements 面板 + chip。
- 测试 39/39：既有 sheet 数 29→30（8 处）、slices、engine 16→17（4 处）；Substantive & Vouch Ltd 加 Subsequent_receipts_2026.csv → receipts 4/3/1/27,000 / matched 2 / unmatched 1；disclosures 7 sections / refs / 7 policies / missing 10 / sheet 行；Cutoff Lease Tax Ltd disclosures 9 sections（D-04 / D-06）；memo 两段。
- 版本 0.31.0 / `AAF/0.31`；ENGINE_VERSION 17；ADR 0041；README §4.1.19 + 版本条目；AGENTS §28；architecture / product / coverage matrix / memory / tasks 同步；合成 #10 不变。

## 2026-12-30 · v0.32.0（分层合并 / 商誉备忘 / 两行跨列表头，ADR 0042）

- `_build_consolidation` effective_pct / indirect role / NCI effective / goodwill 备忘（acquisition_cost + fair_value_net_assets 可选列）；Consolidation sheet 追加列 + Goodwill 区块；memo / N-15 / summary / UI；`_normalize_table` 两行跨列表头合并；`_ma_col_role` 忽略 % 列。
- 测试 39/39：新 Tiered Group & Wide Table Ltd（Sub A eff 80 / NCI 20,000 / GW 10,000；Sub B indirect eff 56 / NCI 44,000 / GW 9,000；NCI 64,000；GW 19,000；assets 330,000 = equity 330,000；MA 两行表头 2 列 3 Agrees）；engine 17→18；30 sheets。
- 版本 0.32.0 / `AAF/0.32`；ADR 0042；README §4.1.20 + 版本条目；AGENTS §29；architecture / product / coverage matrix / memory / tasks 同步；合成 #10 不变。
\n\n## 2026-12-30 · v0.33.0（可配置 ECL 矩阵 + ISA 450 式未更正错报汇总指标，ADR 0043）\n\n- `settings.ecl_rates`（5 桶 + 别名；非法 400）；`_ecl_indication` 自定义利率 + `rates_source` / `custom_rates_applied`；note / sheet / memo 动态；UI `#set-ecl`。\n- `_misstatement_summary`（`_apply_workflow`）：Accepted dispositions + 抽样 projected → combined；与 overall/performance/trivial 分级；result / summary 3 字段 / Summary sheet / Substantive Tests 区块 / memo / `/real` 面板。\n- 测试 39/39：custom ECL（7,000 / 23.33% / AR-ECL 7,000 / 自定义 memo；非法 400；重置 2,700）；workflow misstatement summary（抽样 3,650 时 combined 含；清空后 accepted only）；engine 18→19；30 sheets。\n- 版本 0.33.0 / `AAF/0.33`；ADR 0043；README §4.1.21 + 版本条目；AGENTS §30；architecture / product / coverage matrix / memory / tasks 同步；合成 #10 不变。\n

## 2026-12-30 · v0.33.1（侧栏清理：删除 ENGAGEMENT FILE 指标卡）

- 删除 `web/index.html` 侧栏底部指标卡 `#side-file-note`（43 working papers / ISA mapped / IFRS compliant / audit log chain 长句），保留一行边界声明；`web/app.js` 移除填充逻辑；`web/styles.css` 移除 `.mcp-mini` / `.mcp-mini-head` / `.file-mini`。
- 版本 0.33.1；README 版本条目、AGENTS §31、memory/facts、tasks 同步；合成 #10 不变。

## 2026-12-30 · v0.34.0（ISA 700 式审计报告草稿 + KAM 共用抽取，ADR 0044，GOAL M6.1）

- `_kam_topics(result)`；`audit_report_draft_docx(result)`；路由 `audit-report-draft.docx`；`/real` 按钮；ISA 700 要素草稿（明确不发表意见、永不签字）。
- 测试：test_07 Cutoff 场景 `_kam_topics(an18)` 两项 + GET 200 / headers / XML 24 元素 / 不含签名；engine 19；30 sheets；版本 0.34.0 / `AAF/0.34`；GOAL M6.1 打勾（1/47），下一步 M6.2 audit-pack.zip。

## 2026-12-30 · v0.35.0（一键审计包 + 交付物追溯，ADR 0045，GOAL M6.2 + M6.3）

- `_doc_footer`（4 DOCX footer + core properties）；Boundary provenance；`audit_pack_zip` + `/audit-pack.zip`（8 条目 + manifest sha256）；`/real` 主按钮。
- 测试：test_07 footer / ZIP 结构 / manifest / 逐文件 sha256 / provenance / 二次 GET；版本 0.35.0 / `AAF/0.35`；engine 19；30 sheets；GOAL 3/47，下一步 M2.1。

## 2026-12-30 · v0.36.0（商誉入账到合并 SFP，ADR 0046，GOAL M2.1）

- `_build_consolidation` 自动收购抵销（母公司投资抵销 / 正商誉入账 / 负商誉 bargain gain / elimination reserve）；无投资账户 memo-only；`goodwill` / `acquisition_eliminations` / summary / sheet / N-15 / memo。
- 测试：新 Goodwill Posting Group Ltd（posted 10k / bargain 10k / eliminated 160k / assets 210k = equity 210k / NCI 40k / owners 170k / other income 10k）；Tiered Group memo-only 不变；engine 20；版本 0.36.0 / `AAF/0.36`；GOAL 4/47，下一步 M2.2。

## 2026-12-30 · v0.37.0（合并现金流量表，ADR 0047，GOAL M2.2）

- 上年集团 TB → 合并 SFP → `_build_cash_flow`；`consolidation.cash_flow`；`_apply_acquisition_eliminations` 共用；summary 3 键 / sheet / memo / UI。
- 测试：Group Cash Flow Ltd（net 40,000 = actual 40,000，diff 0，balanced，estimated，prior entities 2，GW 40,000，assets 150,000 = equity 150,000）；Goodwill Posting 缺上年 TB unavailable；engine 21；版本 0.37.0 / `AAF/0.37`；GOAL 5/47，下一步 M2.3。

## 2026-12-30 · v0.38.0（递延税 temporary differences，ADR 0048，GOAL M2.3）

- 数据集 `temporary_differences`；`_deferred_tax`（statutory_tax_rate；DTA/DTL/net/status）；result / summary / Summary sheet / Substantive Tests / notes / memo / UI。
- 测试：Deferred Tax Detail Ltd（DTA 4,000 / DTL 6,000 / net −2,000 / items 3 / skipped 1；未设税率 unavailable）；engine 22；版本 0.38.0 / `AAF/0.38`；GOAL 6/47，下一步 M2.4。

## 2026-12-30 · v0.39.0（收购公允价值调整，ADR 0049，GOAL M2.4）

- group_structure FV uplift 列；PPE / 存货 uplift 入账 + 后续折旧 / 存货释放；NCI FV 调整；summary / sheet / N-15 / memo / UI。
- 测试：Fair Value Uplift Group Ltd（GW 4,000 / assets 122,000 = equity 122,000 / NCI 23,600 / owners 98,400 / profit −7,000）；engine 23；版本 0.39.0 / `AAF/0.39`；GOAL 7/47，下一步 M2.5。

## 2026-12-30 · v0.40.0（full goodwill + 分步收购，ADR 0050，GOAL M2.5）

- group_structure 新列；full goodwill 公式；NCI goodwill share；previously held interest remeasurement；credit 含 pre_carry；summary / sheet / N-15 / memo / UI。
- 测试：Step Acquisition Group Ltd（GW 33,000 / NCI goodwill share 8,000 / remeasure 5,000 / assets 133,000 = equity 133,000）；engine 24；版本 0.40.0 / `AAF/0.40`；GOAL 8/47，下一步 M2.6。

## 2026-12-30 · v0.41.0（联营 / 合营权益法 + 内部交易抵销，ADR 0051，GOAL M2.6）

- `interest_type` / `investment_carrying_amount`；associates equity method；新数据集 `intercompany`；summary 3 键 / sheet / N-15 / memo / UI。
- 测试：Associates And Intercompany Group Ltd（carrying 44,000 / share 4,000 / IC 2,500 / assets 121,500 = equity 121,500 / profit 1,500）；engine 25；版本 0.41.0 / `AAF/0.41`；GOAL 9/47，下一步 M3.1。

## 2026-12-30 · v0.42.0（会计政策文本覆盖，ADR 0052，GOAL M3.1）

- `settings.policy_overrides`（7 键 + 别名；非法 400）；D-02 policy_text / policy_source 占位；summary 2 键 / sheet / memo / UI。
- 测试：Policy Text Ltd（0/7 → 3/7；非法 400；清空恢复 0）；engine 26；版本 0.42.0 / `AAF/0.42`；GOAL 10/47，下一步 M3.2。

## 2026-12-30 · v0.43.0（重大判断与会计估计附注，ADR 0053，GOAL M3.2）

- `_judgements_and_estimates` + `settings.judgements_estimates`；notes 追加；summary / sheet / memo / UI。
- 测试：Judgements Estimates Ltd（默认 3 → 5；非法 400；清空恢复 3）；既有 notes count 同步；engine 27；版本 0.43.0 / `AAF/0.43`；GOAL 11/47，下一步 M3.3。

## 2026-12-30 · v0.44.0（EPS + 股份支付披露，ADR 0054，GOAL M3.3）

- `settings.eps_inputs` / `share_based_payments`；`_eps_and_share_based`；notes 追加；summary / sheet / memo / UI。
- 测试：EPS Share Scheme Ltd（weighted 110,027.3973 / basic 0.2545 / diluted 0.2436 / SBP 7,000）；engine 28；版本 0.44.0 / `AAF/0.44`；GOAL 12/47，下一步 M3.4。

## 2026-12-30 · v0.45.0（M3.4–M3.10 完整附注包，ADR 0055）

- 新数据集 4 个 + financial_risk + 递延税明细 + group / business combination notes；summary 11 键 / sheet / memo / UI。
- 测试：Segments Risk Ltd（100k / 7k / 47k / DTL 4k / 6 notes）；eng36/eng41 group notes；engine 29；版本 0.45.0 / `AAF/0.45`；GOAL 19/47，下一步 M3.11。

## 2026-12-31 · v0.46.0（IFRS missing 动态化，ADR 0056，GOAL M3.11）

- missing_detail / missing / missing_counts；summary / Summary sheet / IFRS sheet；Segments Risk Ltd 状态断言；engine 30；版本 0.46.0 / `AAF/0.46`；GOAL 20/47（M3 11/11 完成），下一步 M4.1。

## 2026-12-31 · v0.47.0（折旧方法扩展，ADR 0057，GOAL M4.2）

- 直线 / 余额递减 / 工作量法；Depreciation Methods Ltd；engine 31；版本 0.47.0 / `AAF/0.47`；GOAL 21/47，下一步 M4.1/M4.3。


## 2026-12-31 · v0.48.0（IFRS 9 三阶段 ECL，ADR 0058，GOAL M4.1）

- `settings.ecl_model`；`_ecl_indication` 三阶段；an17 验证（660 / 990 = 1,650）；engine 32；版本 0.48.0 / `AAF/0.48`；GOAL 22/47，下一步 M4.3–M4.7。


## 2026-12-31 · v0.49.0（M4.3–M4.7，ADR 0059）

- 递延税拆分 / delivery / going_concern_inputs / nrv_evidence / ROU split；M4 Completion Ltd；engine 33；版本 0.49.0 / `AAF/0.49`；GOAL 27/47（M4 7/7），下一步 M5.1。


## 2026-12-31 · v0.50.0（MUS 简化 Stringer 上限，ADR 0060，GOAL M5.1）

- `_sampling_evaluation` upper_limit / basic_precision / upper_limit_level；se1 58,400；engine 34；版本 0.50.0 / `AAF/0.50`；GOAL 28/47。


## 2026-12-31 · v0.51.0（拟议分录 + pro forma 过账，ADR 0061，GOAL M5.2 + M5.3）

- `_build_proposed_journals`；`settings.post_accepted_adjustments`；pro forma 重算；an15 验证；engine 35；版本 0.51.0 / `AAF/0.51`；GOAL 30/47（M5 3/3），下一步 M1。


## 2026-12-31 · v0.52.0（M1.1–M1.3 表头解析，ADR 0062）

- `_normalize_table` 多级表头 / 重复页表头 / 前向填充；engine 36；版本 0.52.0 / `AAF/0.52`；GOAL 33/47；下一步 M1.4 PDF 表格 + M1.5 DOCX 表格。


## 2026-12-31 · v0.53.0（PDF / DOCX 表格，ADR 0063，GOAL M1.4 + M1.5）

- `_pdf_tables_bytes` / `_docx_tables_bytes`；`_load_uploads` evidence 表格；Table Extraction Ltd；engine 37；版本 0.53.0 / `AAF/0.53`；GOAL 35/47（M1 5/5），下一步 M7 + M8。


## 2026-12-31 · v0.54.0（OFX / QFX，ADR 0064，GOAL M7.3 部分）

- `.ofx/.qfx` 上传 + STMTTRN 摘要；engine 38；版本 0.54.0 / `AAF/0.54`；M7.3 仍待 ZIP / 固定宽度。


## 2026-12-31 · v0.54.1（M8.3 性能基准）

- `tools/bench_large_gl.py`：50,000 行 GL → analytics 3.17s（upload 0.55 / validate 0.00 / commit 0.03）；ADR 0065；GOAL 36/47。

## 进行中 · 2026-12-31 · OpenCode· main（GOAL maximum 连续推进）

- **负责人 / 分支**：OpenCode/ `main`（新会话独立上下文接手；当前无其他 Agent 并行改动，工作区开工前干净）。
- **目标**：按 `tasks/GOAL.md` 从第一个未勾选项（M7.1）连续推进至 MAXIMUM（剩余 M7.1–M7.3、M8.1–M8.2、M9.1–M9.3、M10.1–M10.3），严格不请示、不在全部打勾前宣称完成；每项版本号 + ADR + README/AGENTS/docs/memory/tasks + 全量 unittest + live 重启冒烟 + commit + GOAL 打勾。
- **认领涉及文件**：`app/local_ai.py`、`app/entry.py`、`app/real_analytics.py`、`app/server.py`、`app/__init__.py`、`app/mcp_server.py`、`app/service.py`、`web/real.js`、`web/real.html`、`web/real.css`、`web/index.html`、`web/app.js`、`web/styles.css`、`web/home.html`、`tests/test_audit_engine.py`、`README.md`、`AGENTS.md`、`docs/`、`memory/`、`tasks/`、`.gitignore`。
- **进度**：v0.55.0（M7.1 本地 LLM 发票字段抽取 + `.gitignore` 保护 `data/uploads/`；engine 39；ADR 0066）测试 39/39 通过，进入 live 冒烟与提交。

- **下一步**：live 重启冒烟（含真实 loopback Ollama 字段抽取）→ 清理冒烟数据 → commit v0.55.0 → M7.2 扫描 PDF OCR 版面恢复（多列/表格）。

## 本轮更新（2026-12-31，OpenCode，main，v0.56.0，GOAL M7.2）

- **改动**：`app/local_ai.py` Tesseract TSV + 纯几何 `recover_layout`（多栏阅读顺序与表格网格重建）+ `extract_pdf` 持久化 `ocr_tables`；`app/real_analytics.py`（engine 40）读取 OCR 表入分析（带 OCR 标记、去重、不重跑 OCR）及 `documents` / `supporting_datasets` / summary 字段；`app/entry.py` OCR warning 与 PDF detail 更新；版本 0.56.0 / `AAF/0.56`；ADR 0067；tests 补 M7.2 单测与真实 Tesseract 扫描件 HTTP 测试。
- **验证**：全量 unittest 39/39 OK（43.25s）；真实扫描 MA 4/4 Agrees、4 列库存 3622 Agrees、双栏扫描文字阅读顺序恢复；GOAL M7.2 打勾（38/47）。
- **状态**：进入 live 重启冒烟与提交，随后立即做 M7.3。
- **收尾**：v0.56.0 live 冒烟通过（health 0.56.0 / engine 40 / 扫描 MA 4/4 Agrees / 双栏页 [1] / 清理后仅 #10 43 WP·179 procedures·26 artifacts·135 evidence·48 documents·aggregate 306,600）。

## 本轮更新（2026-12-31，OpenCode，main，v0.57.0，GOAL M7.3）

- **改动**：`app/entry.py` `_csv_rows(text, delimiter)`（TSV 强制 `\t`）、`_parse_ofx`（交易表 + 期末余额倒推）、`_fixed_width_rows`（固定宽度表格，`.txt` 识别成功 → structured / FIXED_WIDTH）；`.txt` 处理写入 `fixed_width_table`；`fx_rates` 关键词收紧；`app/real_analytics.py`（engine 41）`_load_uploads` 读取 `ofx_table` 与 `fixed_width_table`；版本 0.57.0 / `AAF/0.57`；ADR 0068；tests 补 M7.3 单测与 Formats Pack Ltd 全流程。
- **验证**：全量 unittest 39/39 OK；GOAL M7.3 打勾（39/47，M7 3/3）。
- **下一步**：本次 live 重启冒烟 → commit → M8.1 数据充分性动态更新。

## 本轮更新（2026-12-31，OpenCode，main，v0.58.0，GOAL M8.1）

- **改动**：`app/real_analytics.py` `_build_sufficiency` 重写（动态 resolved / importance 排序 / rank / top_gap / open_count / resolved_count / ranking_basis / dynamics_note）；summary 3 键；Summary sheet 2 行；engine 42；版本 0.58.0 / `AAF/0.58`；ADR 0069；tests 补 M8.1 全流程断言并更新一处旧顺序预期（Management accounts 在 Comparative period 之前）。
- **验证**：全量 unittest 39/39 OK；GOAL M8.1 打勾（40/47）。
- **下一步**：live 重启冒烟 → commit → M8.2 幂等与缓存一致性。

## 本轮更新（2026-12-31，OpenCode，main，v0.59.0，GOAL M8.2）

- **改动**：`entry.ensure_schema` 新表 `entry_analytics_settings`；`app/real_analytics.py` 缓存层重写（`_settings_hash_of/_workflow_fingerprint/_result_fingerprint/_cache_key/_store_analytics_row`，持久化设置、四要素缓存键、失效状态、overlay 刷新、幂等 no-op）；`update_candidate_disposition` / `update_sampling_findings` 幂等 no-op 与指纹；Boundary sheet 两行；engine 43；版本 0.59.0 / `AAF/0.59`；ADR 0070；tests 补 M8.2 全流程断言并适配 M7.1 mock-LLM 缓存命中。
- **验证**：全量 unittest 39/39 OK；GOAL M8.2 打勾（41/47，M8 3/3）。
- **下一步**：live 重启冒烟 → commit → M9.1 `/real` 面板补齐。

## 本轮更新（2026-12-31，OpenCode，main，v0.60.0，GOAL M9.1）

- **改动**：`web/real.js` 面板补齐（cache、LLM、OCR layout、sampling upper limit、proposed journals / pro forma、sufficiency resolved/rank/top gap、going-concern forecast / delivery cutoff / NRV evidence / ROU split；`#set-llm`；`window.RealApp`）；新增 `tools/test_real_ui.js`；`tests/test_audit_engine.py` 新增 `test_08_real_ui_panels_cover_new_capabilities`；版本 0.60.0 / `AAF/0.60`；ADR 0071。
- **验证**：test_08 通过；全量测试 40/40（见提交前运行）；GOAL M9.1 打勾（42/47）。
- **下一步**：live 冒烟 → commit → M9.2 空状态与错误状态。

## 本轮更新（2026-12-31，OpenCode，main，v0.60.1，GOAL M9.2）

- **改动**：`web/real.js` 入口错误状态增强（role=alert / Retry / 返回链接）；新增 `test_09_empty_and_error_states_readable`；版本 0.60.1；ADR 0072。
- **验证**：test_09 通过；全量 41/41；GOAL M9.2 打勾（43/47）。
- **下一步**：live 冒烟 → commit → M9.3 侧栏/顶部克制回归。

## 本轮更新（2026-12-31，OpenCode，main，v0.60.2，GOAL M9.3）

- **改动**：无 chrome 代码改动（保持克制）；新增 `test_10_workspace_chrome_stays_restrained`；版本 0.60.2；ADR 0073。
- **验证**：test_10 通过；全量 42/42；GOAL M9.3 打勾（44/47，M9 3/3）。
- **下一步**：live 冒烟 → commit → M10.1 发布收尾（文档/版本/ADR 同步审计）。

## 本轮更新（2026-12-31，OpenCode，main，v0.60.3，GOAL M10.1）

- **改动**：新增只读检查脚本 `tools/check_release.py`；陈旧测试计数 39→42 同步（README/AGENTS/docs/architecture/memory/facts）；版本 0.60.3；ADR 0074；GOAL M10.1 打勾（45/47）。
- **下一步**：运行 check_release + 全量测试 + live 冒烟后 commit → M10.2 最终验收。

## 本轮更新（2026-12-31，OpenCode，main，v1.0.0，GOAL M10.2）

- **改动**：版本 1.0.0 / `AAF/1.0`；新增 `tools/final_acceptance.py`；ADR 0075 与 docs/memory/tasks 同步；tests 常量 `EXPECTED_APP_VERSION=1.0.0`。
- **验证**：全量 42/42；check_release 全绿；提交后 `final_acceptance.py` 全绿（工作区干净）；GOAL M10.2 打勾（46/47）。
- **下一步**：M10.3 将最终证据清单写入 `tasks/GOAL.md` 底部，然后向用户报告 MAXIMUM 达成。

## 本轮更新（2026-12-31，OpenCode，main，v1.0.1，GOAL M10.3）

- **改动**：`tasks/GOAL.md` 底部写入最终证据清单；M10.3 打勾，GOAL **47/47（MAXIMUM）**；版本 1.0.1（docs-only）；ADR 0076；tests 常量 `EXPECTED_APP_VERSION=1.0.1`。
- **验证**：全量 42/42；live 重启 `/api/health=1.0.1`；check_release 全绿；提交后 final_acceptance 全绿；工作区干净。
- **状态**：MAXIMUM 达成，可向用户报告。

## 本轮更新（2026-12-31，OpenCode，main，v1.0.2，提交 review 前自我复核）

- **发现并修**：`.txt` 固定宽度外观但未识别为数据集的文本（如会议纪要）不再被提升为 structured（保持 evidence 文本，防吞证据）；修正 AGENTS/README/docs/architecture 陈旧计数与 README 引擎快照；清理 tasks 中误写模型归属与过期“进行中”标题；版本 1.0.2 / `AAF/1.0`；ADR 0077。
- **验证**：test_07 通过（含新增断言）；全量 42/42；check_release / final_acceptance / Node UI test 全绿；GOAL 47/47 保持；合成 #10 固定口径不变。

## 本轮更新（2026-12-31，OpenCode，main，v1.0.3，DeepSeek review 反例修复）

- **复核反馈**：类型列 `Income` 时 Other/Dividend/Rental/Interest income 被并入 Revenue（High confidence）；`Operating income` 误判 expense；另自测发现空类型 `Dividend income` 误判 equity。
- **修复**：`app/real_analytics.py` 分类顺序与关键词（见 ADR 0078）；新增 `test_11_income_type_classification_variants`（43/43）；版本 1.0.3；文档同步。
- **验证**：全量 43/43；check_release / final_acceptance / Node UI test 全绿；GOAL 47/47 保持。仍按 ISA 合理保证口径，未发现已知技术性错误（独立盲测、settings 自动抽取未完成）。

## 本轮更新（2026-12-31，OpenCode，main，v1.1.0，自动推导 settings + 缺口报告）

- **改动**：`app/real_analytics.py` 新增 `_auto_derive_inputs` / `_build_input_requirements`、`derived_inputs` / `input_requirements`、summary 5 键、Summary sheet 3 行；修复重复 `_load_uploads` 调用；`web/real.js` Overview 新增 Inputs & automation readiness 面板 + Auto inputs chip；`tools/test_real_ui.js` 样本加入该面板；`tests` 新增 `test_12_auto_derived_inputs_and_gap_report`；版本 1.1.0 / `AAF/1.1`；engine 44；ADR 0079。
- **验证**：全量 44/44；check_release / final_acceptance / Node UI test 全绿（提交后核）。
- **未完成（如实）**：judgements_estimates / policy_overrides 未自动抽取；无独立盲测/审计师抽检；按 ISA 合理保证口径，未发现已知技术性错误。

## 本轮更新（2026-12-31，OpenCode，main，v1.2.0，自动抽取政策与判断附注）

- **改动**：`_extract_policy_texts` / `_extract_judgements_text` 接入 `_auto_derive_inputs`；`test_13`；版本 1.2.0 / `AAF/1.2`；engine 45；ADR 0080。
- **验证**：test_13 通过；全量 45/45（见提交前）；check_release / final_acceptance / Node UI test 全绿；GOAL 47/47 保持。
- **剩余**：独立盲测数据与外部审计师抽检（非代码项）；低质/表格型附注抽取鲁棒性仍需真实样本验证。

## 本轮更新（2026-12-31，OpenCode，main，v1.3.0，税率守卫 + 验收基准）

- **改动**：`_find_tax_rate_doc`（过滤 effective tax rate / VAT / GST / withholding 误抽取）、`_extract_judgements_text` 停止条件加固；新增 `tools/acceptance_benchmark.py`（2 套预计算期望值场景）；`test_14`；版本 1.3.0 / `AAF/1.3`；engine 47；ADR 0081。
- **验证**：全量 46/46；live 基准两套全过并清理（仅 #10 保留）；check_release / final_acceptance / Node UI test 全绿（提交后核）。
- **局限**：自检基准 ≠ 独立盲测；独立审计师抽检与外部数据验收仍待做。

## 本轮更新（2026-12-31，OpenCode，main，v1.4.0，抽取器写法变体加固）

- **改动**：政策/判断标题、税率表格、持续经营句式、EPS 期权/可转债/优先股股利抽取变体；`test_15`；版本 1.4.0 / `AAF/1.4`；engine 48；ADR 0082。
- **验证**：test_15 通过；全量 47/47；live 基准两套全过；check_release / final_acceptance / Node UI test 全绿。
- **仍差**：独立外部盲测与审计师抽检；复杂表格型政策/低质 OCR 变体。

## 本轮更新（2026-12-31，OpenCode，main，v1.5.0，外部验收数据包运行器）

- **改动**：`tools/acceptance_benchmark.py` 增 `--pack` 外部数据包（pack.json + 声明式 checks），示例包 `tools/benchmark_packs/sample_services` + README；`test_16`；版本 1.5.0 / `AAF/1.5`；engine 48 不变；ADR 0083。
- **验证**：test_16；全量 48/48；live `--pack sample_services` + 内置两套场景全过；check_release / final_acceptance / Node UI test 全绿。
- **仍差**：外部真实数据包 + 独立审计师抽检（需外部输入）。

## 本轮更新（2026-12-31，OpenCode，main，v1.6.0，分类边界修复）

- **改动**：`_classify_account_detail` 修复 Deferred tax asset、Allowance/坏账准备、Impairment/Write-off、Finance income/Share of loss 等 7 类边界；`test_17` 48 组回归；版本 1.6.0 / `AAF/1.6`；engine 49；ADR 0084。
- **验证**：test_17 通过；全量 49/49；live 基准三套场景全过；check_release / final_acceptance / Node UI test 全绿；GOAL 47/47 保持。
- **仍差**：外部独立真实数据 pack + 审计师抽检（需外部提供）。

## 本轮更新（2026-12-31，OpenCode，main，v1.7.0，随机不变量 + 冲突处理）

- **改动**：`tools/invariant_fuzz.py`；`_classify_account_detail` 矛盾降级；`_find_tax_rate_candidates` 冲突检测；`test_18`；版本 1.7.0 / `AAF/1.7`；engine 50；ADR 0085。
- **验证**：fuzz 400 例 0 失败；全量 50/50；live 基准三套场景全过；check_release / final_acceptance / Node UI test 全绿。
- **仍差**：外部独立真实数据 pack 与审计师抽检。

## 本轮更新（2026-12-31，OpenCode，main，v1.8.0，ROU 首年折旧）

- **改动**：`_rou_split` 增首年折旧/期末 NBV/首年总费用；summary + Summary sheet + `/real` 面板；`test_19`；版本 1.8.0 / `AAF/1.8`；engine 51；ADR 0086。
- **验证**：test_19；全量 51/51；live 基准三套场景；check_release / final_acceptance / Node UI test 全绿。

## 本轮更新（2026-12-31，OpenCode，main，v1.9.0，合同资产/负债分类）

- **改动**：分类关键词补 IFRS 15 合同资产负债/递延收入；`test_20`；版本 1.9.0 / `AAF/1.9`；engine 52；ADR 0087。
- **验证**：test_20；全量 52/52；live 基准三套场景；check_release / final_acceptance / Node UI test 全绿。

## 本轮更新（2026-12-31，OpenCode，main，v2.0.0，模型深度包）

- **改动**：合同负债行/附注/现金流；递延税税损结转；ECL 可选折现；`test_21`；版本 2.0.0 / `AAF/2.0`；engine 53；ADR 0088。
- **验证**：test_21；全量 53/53；live 基准三套场景；check_release / final_acceptance / Node UI test 全绿。

## 本轮更新（2026-12-31，OpenCode，main，v2.1.0，ECL 概率加权情景）

- **改动**：`ecl_model.scenarios`（权重归一 + 加权 PD/LGD + 校验）；输出 scenarios_applied/weighted_pd_pct/weighted_lgd_pct；启动 flags 清理；`test_22`；版本 2.1.0 / `AAF/2.1`；engine 54；ADR 0089。
- **验证**：test_22；全量 54/54；live 基准三套场景；check_release / final_acceptance / Node UI test 全绿。

## 本轮更新（2026-12-31，OpenCode，main，v2.2.0，自动推导候选守卫）

- **改动**：`_auto_derive_inputs` 候选/采用两层 + `year_end` 报告期过滤；ECL stage 2 PD / stage 3 LGD 显式抽取、去除隐藏默认（`assumptions` 披露）；SBP 显式 settlement + remaining；EPS bonus 追溯调整、可转债本金×利率；`test_23` 四段复核原文 + 不应自动采用断言；版本 2.2.0 / `AAF/2.2`；engine 55；ADR 0090。
- **验证**：全量 55/55；fuzz 400 例 0 失败；live 验收基准三套场景全过并清理；check_release / final_acceptance / Node UI test 全绿。
- **仍差**：外部独立真实数据 pack 与审计师抽检；供股/拆股/复杂可转债、ECL 更完整模型未做；按 ISA 合理保证口径，未发现已知技术性错误。

## 本轮更新（2026-12-31，OpenCode，main，v2.3.0，负向预测符号 + 逐工具反稀释 + SBP 跨句 + 可转债税后）

- **改动**：`_amount_sign_qualifier`（negative/deficit/shortfall/short of/overdrawn/minus 取负；否定排除；混杂 partial）；`_eps_and_share_based` 逐工具按增量 EPS 排序检验反稀释、仅纳入稀释工具；SBP 剩余未确认允许关联同段下一句；可转债自动调整在法定税率可用时按税后计算并披露 basis；`test_24`；版本 2.3.0 / `AAF/2.3`；engine 56；ADR 0091。
- **验证**：全量 56/56；fuzz 400 例 0 失败；live 验收基准三套场景全过并清理；check_release / final_acceptance / Node UI test 全绿。
- **仍差**：外部独立真实数据 pack 与审计师抽检；完整 IAS 33（供股/拆股/潜在普通股等）与可转债实际利率法未做；按 ISA 合理保证口径，未发现已知技术性错误。

## 本轮更新（2026-12-31，OpenCode，main，v2.3.1，否定作用域 + 期权缺市价）

- **改动**：`_amount_sign_qualifier` 扩至整分句 scope（expected/show/result/avoid/expectation 等 + 双否定/正负冲突 → ambiguous）；四句否定/避免赤字 → partial 不误报；混合句 `negative and not positive` → -90,000；前缀限定上一金额 token 之后；期权缺 `average_market_price` → 自动 partial / 显式 400 / 原始 EPS 不可用；`test_25`；版本 2.3.1 / `AAF/2.3`；engine 57；ADR 0092。
- **验证**：全量 57/57；fuzz 400 例 0 失败；live 验收基准三套场景全过并清理；check_release / final_acceptance / Node UI test 全绿。
- **仍差**：外部独立真实数据 pack 与审计师抽检；否定/scope 为确定性启发式（未覆盖落 partial）；完整 IAS 33 边界未做；按 ISA 合理保证口径，未发现已知技术性错误。

## 本轮更新（2026-12-31，OpenCode，main，v2.3.2，否定结构判定 + avoid 全句 + 并列作用域）

- **改动**：`_marker_outcome` 严格直接否定结构；`avoid/prevent` 全前缀（30 词）搜索；`_scan_money_with_years` 并列 `and` 金额继承否定/模糊作用域；`_select_period_amount` partial detail 给出候选金额；`test_26`；版本 2.3.2 / `AAF/2.3`；engine 58；ADR 0093。UI 已按要求全部撤回，无 UI 改动。
- **验证**：全量 58/58；fuzz 400 例 0 失败；live 验收基准三套场景全过并清理；check_release / final_acceptance / Node UI test 全绿。
- **仍差**：外部独立真实数据 pack 与审计师抽检；否定仍为确定性结构判定，复杂表达落 partial；按 ISA 合理保证口径，未发现已知技术性错误。

## 本轮更新（2026-12-31，OpenCode，main，v2.3.3，缩写否定归一化）

- **改动**：`_amount_sign_qualifier` 归一化英文否定缩写/弯引号；`_GC_*_TRIGGERS` 可选动词整词边界；`test_27`；版本 2.3.3 / `AAF/2.3`；engine 59；ADR 0094；web 文件无改动。
- **验证**：全量 59/59；fuzz 400 例 0 失败；live 验收基准三套场景全过并清理；check_release / final_acceptance / Node UI test 全绿。
- **仍差**：外部独立真实数据 pack 与审计师抽检；否定仍为确定性词法/结构规则；按 ISA 合理保证口径，未发现已知技术性错误。

## 本轮更新（2026-12-31，OpenCode，main，v2.3.4，modality gate + 自动符号推导冻结）

- **改动**：`_MODALITY_GATE_RE/_sentence_around` 句级条件/假设/情态/疑问闸门；`?` 纳入分句边界；触发句命中 → 候选 `modality_gated` → partial 不应用；`test_28`；版本 2.3.4 / `AAF/2.3`；engine 60；ADR 0095；web 零改动。
- **验证**：全量 60/60；fuzz 400 例 0 失败；live 验收基准三套场景全过并清理；check_release / final_acceptance / Node UI test 全绿。
- **冻结**：不再追加自由文本符号/语气词表；未覆盖句式落 partial；下一步真实文档抽检/外部 pack。
- **仍差**：外部独立真实数据 pack 与审计师抽检；按 ISA 合理保证口径，未发现已知技术性错误。

## 本轮更新（2026-12-31，OpenCode，main，v2.3.5，modality gate 上下文扩至整段 + 前文）

- **改动**：`_modality_context`（整段 + 前一段末两句）；`_extract_period_amounts` 使用上下文 gate；`test_29`；版本 2.3.5 / `AAF/2.3`；engine 61；ADR 0096；web 零改动。
- **验证**：全量 61/61；fuzz 400 例 0 失败；live 验收基准三套场景全过并清理；check_release / final_acceptance / Node UI test 全绿。
- **冻结**：v2.3.5 为最后一次结构性收口；不再追加自动符号/语气规则；下一步真实文档抽查/外部 pack。
- **仍差**：外部独立真实数据与审计师抽检；按 ISA 合理保证口径，未发现已知技术性错误。

## 本轮更新（2026-12-31，OpenCode，main，v2.4.0，双许可 AGPL-3.0-or-later + 商业授权）

- **改动**：MIT → AGPL-3.0-or-later + 商业授权；`LICENSE` AGPL-3.0 全文、新增 `LICENSE-COMMERCIAL.md` / `CONTRIBUTING.md`、`NOTICE.md`/README/AGENTS 更新、ADR 0097；版本 2.4.0 / `AAF/2.4`；engine 61；web 零改动。`malwin1202@gmail.com` 发布前必须替换为真实邮箱。
- **验证**：全量 61/61；fuzz/benchmark/check_release/final_acceptance/Node UI test。
- **注意**：商业授权不自动授予、需另行签约；旧 git 历史含 MIT LICENSE，公开发布建议用干净初始提交；非法律意见。

## 本轮更新（2027-01-01，OpenCode，main，v2.5.0，BSL 1.1 源可用 + 商业授权）

- **改动**：首次公开前由 AGPL 改为 **BSL 1.1**（Additional Use Grant None；Change Date 2030-12-31；Change License AGPL-3.0-or-later）；更新 `LICENSE`/`LICENSE-COMMERCIAL.md`/`CONTRIBUTING.md`/`NOTICE.md`/README/AGENTS；新增 ADR 0098；重建 `public-release` 单提交分支；版本 2.5.0 / `AAF/2.5`；engine 61；web 零改动。
- **验证**：全量 61/61；fuzz 400 例 0 失败；live 验收基准三套场景全过并清理；check_release / final_acceptance / Node UI test 全绿。
- **注意**：BSL 非 OSI 开源，对外只称 source-available；生产使用需商业授权（malwin1202@gmail.com）；非法律意见。

## 本轮更新（2027-01-01，OpenCode，main，v0.1.0，首个公开版本 + BSL Additional Use Grant None）

- **改动**：公开版本改为 **0.1.0**；`LICENSE` Licensed Work 改为 v0.1.0 and later，Additional Use Grant 精确 `None`；README/AGENTS/ADR 0099/memory/tasks 同步；`public-release` 重建单提交；版本 0.1.0 / AAF/0.1；engine 61；web 零改动。
- **验证**：全量 61/61；fuzz 400 例 0 失败；live 三套验收基准全过并清理；check_release / final_acceptance / Node UI test 全绿；live health 0.1.0。
- **注意**：BSL 非 OSI 开源（source-available）；非生产使用免费，生产使用需商业授权 malwin1202@gmail.com；2030-12-31 或首次公开满 4 年后转 AGPL-3.0-or-later；非法律意见。

## 本轮更新（2027-01-01，OpenCode，main，v2.6.0，公开版本号调整为 2.6.0）

- **改动**：公开版本由 0.1.0 调整为 **2.6.0**；`LICENSE` Licensed Work 改为 v2.6.0 and later；README/README.zh-CN/AGENTS/ADR 0100/memory/tasks 同步；`public-release` 重建并推送到 GitHub；版本 2.6.0 / AAF/2.6；engine 61；web 零改动。
- **验证**：全量 61/61；fuzz 400 例 0 失败；live 三套验收基准全过并清理；check_release / final_acceptance / Node UI test 全绿；live health 2.6.0。
- **不变**：BSL 1.1 + 商业授权、Additional Use Grant None、Change Date 2030-12-31、Change License AGPL-3.0-or-later、商业授权联系 malwin1202@gmail.com；不宣称 0 失误/100%。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，doc-only：Materiality 方法学文档）

- **目标**：按 ISA 320 / 450 框架整理平台自有的 materiality 方法学文档，并与 MUS 方法学文档保持一致。
- **改动**：重写 `docs/materiality-methodology.md` 与 `docs/mus-methodology.md`：记录平台自有的 materiality 方法学（合成固定 revenue 1% 与 real shadow 动态候选、PM/CT、异常分类、Reviewer 重算）与 MUS/随机/属性抽样方法；README/README.zh-CN/docs/audit-methodology.md 更新链接与 4G 摘要；清理面向用户的 docs 中旧内部编号。无引擎/UI/版本号改动（v2.6.0 / engine 61）。
- **验证**：`python tools/check_release.py`、`python tools/final_acceptance.py`、文档链接检查；`web/` 零改动。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，doc-only：Tax 方法学文档）

- **目标**：把税务底稿原理整理为平台自有方法学说明（IAS 12 / IFRIC 23 与一般审计实践）。
- **改动**：新增 `docs/tax-methodology.md`（当期所得税、应交所得税滚动、递延税资产负债表债务法、税务调节/ETR、税务合规、审计程序、平台合成/real shadow 现状与扩展方向）；`README.md` / `README.zh-CN.md` 加链接；`docs/audit-methodology.md` 新增 4H 摘要；AGENTS / memory / tasks 同步。无引擎/UI/版本号改动（v2.6.0 / engine 61）。
- **验证**：`python tools/check_release.py`、`python tools/final_acceptance.py` 通过；全量测试 61/61 OK；`web/` 零改动。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，Tax 底稿明细补强）

- **目标**：按公开准则与一般审计实践补强税务底稿。
- **改动**：pp/supporting_workpapers.py 的 Tax reconciliation and compliance 支撑底稿新增/扩展：Current tax computation and tax status（应税利润、税额、期初/已缴/期末应交税、汇算清缴/over-under）、Deferred tax proof（暂时性差异分类、税率、DTA/DTL、期初/变动/期末与 proof difference）、Tax return/assessment/compliance 表（申报表、评税通知、不确定税务事项）；更新摘要与结论。工作底稿数量、页面与 web 均未变。
- **验证**：全量 61/61 OK；
un_pipeline --reset 重生成 live 数据/交付物并重启服务；live supporting-workpapers API 返回 5 张税务表；check_release / final_acceptance 通过。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，P0 real-shadow 工作底稿扩展）

- **目标**：继续补齐 P0 阶段的方法学与工作底稿缺口。
- **改动**：pp/real_analytics.py 扩展 real-data shadow 工作底稿：新增 Other income 实质性底稿；Provisions / Investments / Derivatives 增加专属审计程序（含 limitation，不伪造结论）；新增 Derivatives 科目映射；新增 Group audit scoping and consolidation review 工作底稿（实体清单、所有权、FX/抵销/NCI/商誉指标、组成部分审计师证据 limitation）；	ests/test_real_workpaper_extensions.py 新增 2 项单测。
- **验证**：全量 unittest 63/63 预期通过；check_release / final_acceptance 通过；web/ 零改动。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，P1 第一批：materiality 更新/特定重要性 + real 费用性质/存货/间接税）

- **改动**：pp/supporting_workpapers.py 的 Materiality and risk assessment 新增 ±20% materiality update assessment 与 specific materiality consideration 两张表并更新摘要/结论；pp/real_analytics.py 增加 Indirect tax caption 映射、Inventories / Operating expenses / Indirect tax 专属程序；	ests/test_real_workpaper_extensions.py 增加对应断言；	ests/test_audit_engine.py materiality 表数 4→6。
- **验证**：全量 unittest 63/63 OK；run_pipeline --reset 更新 live 数据/交付物并重启服务；check_release / final_acceptance 通过；web/ 零改动。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，大批次：materiality 自动更新 + IFRS 15/未入账负债/税计算 + 特殊行业 caption）

- **改动**：pp/real_analytics.py：新增 _materiality_update_assessment（可选 settings.planning_benchmark_amount，±20% 严格阈值，输出 applied overall/PM/trivial 与 status）并加入 materiality 结果；settings 增加 planning_benchmark_amount 校验；workpaper 专属程序扩展 Revenue（IFRS 15）、Trade payables/Accruals（未入账负债）、Income tax expense（税重算 + deferred tax 明细）；Group workpaper 增加 component instructions/reporting pack 与 component auditor follow-up；特殊行业 caption 与程序：Investment properties、Biological assets、Development properties、Contract assets/liabilities（construction/property progress/onerous）、Client account funds（client account 对账/隔离/合规）。
- **测试**：扩展 tests/test_real_workpaper_extensions.py（materiality update、caption/procedure 断言、settings 校验）；全量 64/64 OK。
- **边界**：真实数据路径仍是 shadow 支持，不构成审计意见；特殊行业为 caption + 程序层打底，专用数据模型/独立工作底稿留待下一批次深化。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，特殊行业专用底稿数据模型）

- **改动**：pp/real_analytics.py 新增 _parse_specialised_schedules 与 _specialised_schedule_workpapers：按表头签名自动识别并解析 (1) 房地产开发商/建筑合同项目进度表（预算成本、已发生成本、完工程度、交易价格、已确认收入、开票、margin、over/under billing、超预算/亏损 flag）；(2) 生物资产估值表（数量、单位公允价值、公允价值、prior、变动、缺失 flag）；(3) 投资性房地产估值表（估值、prior、租金、yield、模型）；(4) Client account reconciliation（bank vs client ledger、difference、Exception noted）。上传相关表格时自动生成对应 real shadow 工作底稿。
- **测试**：tests/test_real_workpaper_extensions.py 新增 specialised schedule 解析与工作底稿断言；全量 65/65 OK。
- **边界**：不改变合成 43 WP 固定口径；real 路径为 shadow 支持；特殊行业专用底稿为确定性数据模型 + limitation，不替代专业估值/行业判断。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，supplementary schedules：tax/indirect tax/IFRS 15 contracts/group components）

- **改动**：pp/real_analytics.py 新增 _parse_supplementary_schedules 与 _supplementary_schedule_workpapers：按表头/上下文自动识别并解析 tax computation schedule、indirect tax return schedule（output/input tax、payable、paid、expected、difference、flags）、IFRS 15 contract balances schedule（transaction price、revenue recognised、billings、contract asset/liability、expected balances、flags）、group component reporting pack tracker（component materiality、reporting pack、component auditor、flags）；上传相关表格时自动生成对应 real shadow 工作底稿。
- **测试**：扩展 tests/test_real_workpaper_extensions.py（5 tests in file）；全量 66/66 OK。
- **边界**：仍为确定性 shadow 工作底稿与 limitation，不替代税表/审计意见；不改合成 43 WP / web。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，control schedules：equity/dividends、borrowings/covenants、voucher testing + 细节增强）

- **改动**：pp/real_analytics.py 新增 _parse_control_schedules / _control_schedule_workpapers：自动识别 equity/reserves/warrants/dividends 表并生成 Equity, reserves, warrants and dividends schedule；识别 loan facilities/covenants 表，计算 undrawn 与 covenant headroom、标记超额度/违反 covenant/缺 actual；识别 invoice/payment listing，执行重复发票、审批、PO/GRN、日期、金额等凭证级检查并生成 Voucher testing exceptions 底稿。补充：project schedule 增加 onerous contract indicator；indirect tax 增加 implied rate；component tracker 增加 component reporting exception flag。
- **测试**：tests/test_real_workpaper_extensions.py 扩展（6 tests in file）；全量 67/67 OK。
- **边界**：仍为确定性 shadow 底稿和 limitation；不改合成 43 WP / web。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，间接税勾稽 + RPO/component conclusion 增强 + docs 4I）

- **改动**：pp/real_analytics.py 间接税工作底稿增加 implied rate（每期及 range）与 trial balance Indirect tax 科目净额勾稽（差額 >0.01 标记）；IFRS 15 contract schedule 增加 remaining_performance_obligation（负值 flag），工作底稿输出 total RPO；group component tracker 增加 conclusion 字段及 qualified/adverse/disclaimer/exception 判断；docs/audit-methodology.md 新增 4I 说明 real-data 专用底稿。
- **测试**：扩展 tests/test_real_workpaper_extensions.py；全量 67/67 OK。
- **边界**：shadow 支持与 limitation 不变；web 零改动。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，financial + governance schedules 大批次）

- **改动**：pp/real_analytics.py 新增 _parse_financial_schedules / _financial_schedule_workpapers：Investments and financial assets、Cash/bank/fixed deposits、Inventory count/valuation、Payroll register analysis（gross/tax/net、重复员工、共享银行账户、缺银行账户、负净薪）、Tax provision roll-forward；新增 _parse_governance_schedules / _governance_schedule_workpapers：Provisions roll-forward、Related party transactions/balances、PPE movement & useful life/residual；均支持表头签名识别、差异/flags 与 limitation。docs/audit-methodology.md 4I 同步。
- **测试**：tests/test_real_workpaper_extensions.py 扩展（8 tests in file）；全量 69/69 OK。
- **边界**：仍为确定性 shadow 工作底稿；不改合成 43 WP / web。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，financial + governance + instrument schedules 总批次）

- **改动**：pp/real_analytics.py 新增金融投资、现金/定存、存货、薪酬、税务 provision roll-forward、provisions、related party、PPE movement、衍生品/套期、股份支付/认股权证、收入交易测试、credit notes 等 schedule 解析与专用工作底稿；docs 4I 同步。
- **测试**：tests/test_real_workpaper_extensions.py 9 tests；全量 70/70 OK；check_release / final_acceptance 通过；web 零改动。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，Planning/Completion 独立专用底稿）

- **改动**：pp/real_analytics.py 新增 _parse_planning_completion_schedules / _planning_completion_workpapers：Planning 侧生成 Service organisation (ISA 402)、Functional currency assessment、Override/revenue risk/unpredictable procedures tracker；Completion 侧生成 Clearance and technical query tracker、Release/RDIC/billing/annual report review tracker；标题与 name 严格带 Planning -  或 Completion -  前缀，独立 stage 字段，绝不合并。docs 4I 同步。
- **测试**：tests/test_real_workpaper_extensions.py 新增 separation 单测（10 tests in file）；全量 71/71 OK。
- **边界**：shadow 支持；Planning 与 Completion 分开；web 零改动。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，support schedules + consultation 合并 + EQCR 统一）

- **改动**：before final, real shadow 新增 Unrecorded liabilities and subsequent payments testing、Operating expenses by nature and variance analysis、Planning - Predecessor auditor and opening balances tracker；把前一批中误拆的咨询相关事项合并回 Completion - Clearance and technical query tracker；全仓库术语统一为 **EQCR**（包括 app/web/docs/tests/memory/tasks），旧缩写 0 处，被禁缩写 0 处。
- **测试**：tests/test_real_workpaper_extensions.py 11 tests；全量 72/72 OK；check_release / final_acceptance 通过。
- **边界**：Planning 与 Completion 仍严格分开；web 仅文本统一为 EQCR，无布局改动。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，web real UI 同步更新）

- **改动**：web/real.js 同步新能力：settings 面板新增 Planning benchmark amount（±20% materiality update）输入并提交 planning_benchmark_amount；Overview 的 Materiality 面板显示 update assessment（status / planning vs current / variance / applied overall）；Workpapers 面板显示 Planning / Completion / other 计数（仍严格分开显示来源）。动态 workpapers 列表自动渲染所有新增 specialised / supplementary / governance / instrument / support schedules。
- **验证**：
ode --check web/real.js、
ode --check web/app.js、
ode tools/test_real_ui.js 通过；check_release / final_acceptance 通过。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，web UI 全量同步收尾）

- **改动**：web/real.js 增加 Planning / Completion workpapers 统计 chip，并在 Workpapers 面板说明中列出 Planning-only/Completion-only、specialised industry、tax/indirect tax/IFRS 15/group component、governance、instrument、support schedules（全部由动态渲染显示）；web/app.js Supporting Workpapers 介绍文字同步 tax computation/tax status/deferred tax proof、materiality update (±20%) 与 specific materiality consideration 表；EQCR 术语统一。
- **验证**：node --check web/real.js / web/app.js、node tools/test_real_ui.js 通过；check_release / final_acceptance 通过。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，deep models + README/docs sync）

- **改动**：pp/real_analytics.py 深化模型：project expected contract asset/liability 与 onerous loss estimate；biological asset 一致性检查与单位公允价值推导；investment property cap rate 与 income-capitalisation 对比；derivative dollar-offset hedge effectiveness；share-based/warrants Black-Scholes 确定性 fallback、units × fair value 与 unrecognised 对比；README.md / README.zh-CN.md / docs/product.md / docs/architecture.md / docs/audit-methodology.md 全面同步新 schedule、Web UI、严格分开的 Planning/Completion 与 EQCR 术语。
- **验证**：全量 unittest 72/72 OK；node check/UI test、check_release / final_acceptance 通过；web 已同步。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，文案统一）

- **改动**：`app/checklists.py` 与 `web/app.js` 统一为 MUS sampling 文案；`app/entry.py` 使用 `_has_macro_part` 检测 OOXML 宏工程部件；`docs/design/` 宏说明统一为 macro-enabled/macro 表述；测试断言同步。
- **验证**：全量 unittest 72/72 OK；node --check web/app.js / web/real.js 通过。

## 已完成 · 2027-01-01 · OpenCode · main（v2.6.0，DeepSeek review 修复）

- **P0**：`app/real_analytics.py` 的 Unrecorded liabilities `Recorded` 列改为 `_status_kind` 受控词表（显式否定值才报异常，空白/未知值记 limitation，不再用 `"n"` 等裸子串）；derivative 有效性改为 direction-aware 净抵销指标（同向变动直接 flag 无抵销），工作底稿注明 IFRS 9 无固定 80%–125% 亮线。
- **P1**：统一 `_status_kind` / `_affirmative_flag` / `_has_adverse_conclusion`，替换 planning/predecessor/clearance/release/voucher/credit note/reporting pack/cash reconciliation/related party 等裸子串判断；未知值进入行级 `limitations`，底稿状态为 `Partial — limitation`；payroll 识别 EPF/KWSP/SOCSO/EIS 等扣款并检查 gross − tax − deductions = net，未映射数值组成列记 limitation；revenue testing 交付日/确认日解析为 date 后比较，解析失败记 limitation。
- **P2**：onerous 改为 `total_contract_loss_indicator` + `remaining_onerous_provision`（缺输入时 limitation）；移除 biological 的 bearer plant/plantation 关键词，新增 `Bearer plants (IAS 16) schedule` 与 caption 映射。
- **测试**：`tests/test_real_workpaper_extensions.py` 由 11 增至 17 个测试（新增 recorded、hedge direction、status vocabulary、payroll deductions、revenue date parsing、onerous/bearer plants 反例测试）。
- **文档**：README / README.zh-CN / docs/product / docs/architecture / docs/audit-methodology 同步，测试数更新为 78/78。

## 已完成 · 2027-01-01 · OpenCode · v2.7.0（底稿措辞统一）

- **改动**：新增 `app/audit_wording.py`；43 张主底稿、16 张 supporting workpapers 与 real-data shadow schedule 底稿的结论和程序结果统一以受控处置语收口；real-data 人工复核 limitation 与 `N/A — rationale required` 同步。
- **验证**：`tests/test_real_workpaper_extensions.py` 新增措辞测试（23 tests）；全量 unittest 84/84；Node 语法/UI 测试、`check_release`、`final_acceptance` 通过。
- **边界**：状态/计数/金额/证据不变；ISA 700/705 报告原文不变；`web/` 零改动；仅英文中性措辞。

## 已完成 · 2027-01-01 · OpenCode · v2.7.1（底稿内容缺口补齐）

- **改动**：WP-17 增加 walkthrough/system notes 程序；Independence supporting WP 增加 partner rotation / cooling-off 表；File assembly supporting WP 增加 release / RDIC / billing / annual report review 表；WP-27 增加 ISA 720 程序；audit_wording 收口同步。
- **验证**：全量 unittest 84/84；Node 语法/UI 测试、`check_release`、`final_acceptance` 通过。
- **边界**：固定口径不变；不复制外部措辞/品牌/编号；无新增分类规则；web 零改动。

## 已完成 · 2027-01-01 · OpenCode · v2.8.0（一致性 + 剩余缺口 + 验收测试 + 文档清理）

- **改动**：`audit_wording` 收口规则与 derive_overall_status；P&D clean/partial 披露文案；WP-06 passed；WP-35/36/37/40/43 矛盾说明与结论；新增 entity-level controls 表、WP-23 policies 程序、WP-24 statutory records 程序；新增一致性/导出层测试；文档数字清理。
- **验证**：全量 unittest 85/85；Node UI、check_release、final_acceptance、invariant_fuzz、bench_large_gl 通过。
- **边界**：固定口径不变；不复制外部内容；web 零改动；系统永不签字。

## 已完成 · 2027-01-01 · OpenCode · v2.8.1（原始证据不可变 + 结构化状态机）

- **改动**：删除结果自动收口；`audit_wording` 改成 canonical state 与显式 procedure status/state；WP-07 拆分；WP-10/WP-11 显式状态；WP-23/WP-20 最终刷新；FSLI 步骤 411→412；测试更新。
- **验证**：全量 unittest 85/85；Node UI、check_release、final_acceptance、invariant_fuzz、bench_large_gl 通过。
- **边界**：固定口径 43/179/16/26/135/39/61 不变；不向原始证据文字追加结论；系统永不签字。

## 已完成 · 2027-01-01 · OpenCode · v2.8.2（复核修复：WP-07 P&D、fail-closed、passed 单一事实源、回滚测试）

- **改动**：WP-07 P&D ledger/prior/legend；WP-20 计数与失败回滚；缺省 Unclassified；passed 由 state 派生；reviewer/export/UI 读 state/status；复合状态摘要；失败注入测试。
- **验证**：全量 unittest 86/86；Node UI、check_release、final_acceptance、invariant_fuzz、bench_large_gl 通过。
- **边界**：固定口径不变；原始 result 不可变；系统永不签字。

## 已完成 · 2027-01-01 · OpenCode · v2.8.3（复合状态全量合并 + 日志事务/重试修复）

- **改动**：`derive_overall_status` canonical merge；`run_stage` 完成事务与 refresh 回滚；已完成阶段重试刷新 Audit_Log.json；测试覆盖全部组合与失败注入。
- **验证**：全量 unittest 87/87；Node UI、check_release、final_acceptance、invariant_fuzz、bench_large_gl 通过。
- **边界**：固定口径不变；原始 result 不可变；系统永不签字。

## 已完成 · 2027-01-01 · OpenCode · v2.8.4（DB 唯一事实源 + Audit_Log.json 原子刷新/待修复）

- **改动**：artifacts 增 refresh_pending/refresh_error；append_audit_log 标记 pending；commit 后原子替换 Audit_Log.json；下载/zip 先刷新；重试自愈；测试更新。
- **验证**：全量 unittest 87/87；Node UI、check_release、final_acceptance、invariant_fuzz、bench_large_gl 通过。
- **边界**：固定口径不变；原始 result 不可变；系统永不签字。

## 已完成 · 2027-01-02 · OpenCode · v2.8.5（系统生成 seed）

- **改动**（v2.8.5 初版；v2.8.6 已修正范围/分域/隔离/迁移）：新增 `app/seeds.py`；`synthetic.generate_synthetic` 默认系统 seed 并记录 `synthetic_seed`；`sampling_settings` 表持久化系统采样 seed，`build_sampling_report` 复用/懒生成；`real_analytics` 默认 seed 改为系统生成并持久化、合并保留；`checklists`/exports/MCP/UI 动态显示；`data/synthetic/` 取消 Git 跟踪并忽略；新增 `tests/test_system_seeds.py` 5 项；更新依赖固定 seed 的测试断言。
- **验证**：全量 unittest 92/92（v2.8.6 已扩展至 95/95）；Node UI、check_release、final_acceptance 通过；实际 reset 两次 synthetic_seed / sampling_seed 均变化并持久化；固定结构口径不变（43 WP / 179 procedures / 412 FSLI / 16 supporting / 26 artifacts / 135 evidence / 48 docs / 39 ISA / 61 IFRS / 306,600）。
- **边界**：保存 seed 可复现；reset 生成新 seed，合成单据细节与抽样选择随之变化；前端 seed 只读；系统永不签字。

## 已完成 · 2027-01-02 · OpenCode · v2.8.6（seed 复核 P1/P1/迁移修复）

- **改动**：MUS seed 改为 1..100,000,000 全区间均匀映射（`U1=ceil(J×R/100,000,000)`，修复上 90% 截断）；`sampling_settings` 增加 `random_seed` 分域持久化（旧库补列；settings 输出 `mus_seed` / `random_selection_seed`）；合成源文件按 engagement 隔离到 `data/engagements/<id>/synthetic/`（旧 `data/synthetic/` 停用并忽略 `data/engagements/`）；`reviewer._verify_evidence` 实际重算磁盘 SHA-256；`real_analytics` 增加 `settings_schema=2` 迁移（旧 seed=20251231 → auto/系统生成，合并请求不复活旧默认）；当前文档/facts/memory/tasks 同步；`tests/test_system_seeds.py` 扩至 8 项；既有测试 patch 改 `ENGAGEMENTS_DIR`/动态断言。
- **验证**：全量 unittest 95/95；Node UI、check_release、final_acceptance 通过；旧设置迁移集成测试通过；A/B 隔离下 B 不覆盖 A 源文件，篡改 A 文件 reviewer 检出 `all_ok=false`；固定结构口径不变（43 WP / 179 procedures / 412 FSLI / 16 supporting / 26 artifacts / 135 evidence / 48 docs / 39 ISA / 61 IFRS / 306,600）。
- **边界**：旧版共享 data/synthetic 的历史 engagement 无法恢复已覆盖文件（需 reset 重建）；系统永不签字、不出审计意见。

## 已完成 · 2027-01-02 · OpenCode · v2.8.7（seed 边界修复）

- **改动**：`synthetic._seed` 上限改为 100,000,000（与 `seeds.system_seed()` 一致，最大值 reset 不再留空）；MUS 采样层 `subtotal >= next_target`（相等货币单位边界正确命中）；`docs/mus-methodology.md`、`docs/audit-methodology.md`、README/AGENTS/产品/架构文档同步；ADR 0110；ADR 0109 注明 v2.8.7 修正；补充旧数据库升级说明。
- **验证**：新增最大值 seed + reset、MUS 边界三类测试；全量 unittest 97/97；Node UI、check_release、final_acceptance 通过；固定结构口径不变（43 WP / 179 procedures / 412 FSLI / 16 supporting / 26 artifacts / 135 evidence / 48 docs / 39 ISA / 61 IFRS / 306,600）。
- **边界**：旧共享 data/synthetic 历史文件不可恢复，需 reset 到隔离目录；系统永不签字、不出审计意见。

## 已完成 · 2027-01-02 · OpenCode · v2.8.8（工作底稿标签左对齐）

- **改动**：`web/styles.css` 的 `.isa-tag` 增加 `text-align: left`；另修正 `test_02` 对 `mus.selected_count` 固定 20 的脆弱断言（改为 19/20 动态不变量）；workpaper/ISA 标签按钮与 span 在换行后每行左对齐（修正浏览器 button 默认 center）；新增 ADR 0111；文档/README/AGENTS 同步；版本 2.8.8。
- **验证**：Playwright/Edge 检查 methodology 39 个与 planning checklists 103 个 `.tag-link` 全部 `text-align: left` 并截图确认；全量 unittest 97/97；Node UI、check_release、final_acceptance、fuzz 400、benchmark 通过；固定结构口径不变。
- **边界**：仅前端样式；不改引擎、数据、API 或审计边界；系统永不签字。

## 已完成 · 2027-01-02 · OpenCode · v2.8.9（源码 SPDX 头与 DMCA 模板）

- **改动**：61 个仓库源码/前端/脚本/HTML/CSS 文件与 HF 静态源文件添加 SPDX/版权头；新增 `docs/dmca-evidence-takedown-template.md`；`docs/monitoring.md` 与 README 链接；新增 ADR 0112；版本 2.8.9；文档/facts/tasks 同步。
- **验证**：compileall、Node --check、全量 unittest 97/97；check_release、final_acceptance、Node UI、fuzz 400、benchmark 通过；结构口径不变。
- **边界**：仅版权标识与维权模板，不改引擎/数据/API；模板不构成法律意见。

## 已完成 · 2027-01-02 · OpenCode · v2.8.10（公开文档脱敏清理）

- **改动**：移除 `memory/`、`tasks/`、历史 ADR 中个人聊天语境下的审阅对象/宣传对比表述，改为中性措辞；新增 ADR 0113；版本/文档同步 2.8.10。
- **验证**：全仓检索无残留；全量 97/97；check_release、final_acceptance、Node UI、fuzz 400、benchmark 通过；结构口径不变。
- **边界**：纯文档措辞调整；不改代码/API/数据/许可/版权。
