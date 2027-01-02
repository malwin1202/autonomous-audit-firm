# 交班记录（append-only）

> 规则：只在**末尾追加**，不修改别人的旧条目。每完成一块写一条，格式见 `AGENTS.md` 第 4 节。
> 最新一条在最下面。开工先读最后一条。

---

## 2026-12-29 · OpenCode · (旧目录, v0.2.0 → v0.3.0)

- **改了什么**：完成第二批增强，版本升至 `0.3.0`。
  - 后端：`app/pbc.py`（`unit` / `follow_up_ref`；PBC-20 范围限制 → RV-05，PBC-21 employees）、`app/reviewer.py`（全量 88 条证据校验 + 8 checks + 10 notes + `assurance`）、`app/scorecard.py`（新增 WP-14 风险覆盖率记分卡）、`app/reporting.py`（`build_management_letter` 与 Review Pack 新章节）、`app/docgen.py` / `app/exports.py`（14 交付物）、`app/pipeline.py`、`app/service.py`、`app/server.py`（`/scorecard`）、`app/mcp_server.py`（18 工具，新增 `scorecard_get`）、`app/__init__.py`（0.3.0）。
  - 前端：`web/app.js`、`web/styles.css`（13 视图，新增 `coverage`；PBC 单位感知 `qty()`；Overview 记分卡摘要条；Partner Pack 的 Assurance desks / scorecard / Management letter 区块；Reviewer 88/88 芯片）。
  - 测试：`tests/test_audit_engine.py` 更新到 30 项，新增 `test_18_coverage_scorecard_closed_loop`。
  - 文档：`README.md` 更新到 0.3.0（engagement #7、14 WP / 14 交付物 / 18 MCP / 30 测试、记分卡实际值 3 covered / 8 deficiency）。
- **怎么验证**：`python run_pipeline.py --reset` 重建 engagement #7；`python -m unittest discover -s tests -t .` → `Ran 30 tests ... OK`；浏览器验证 13 视图、Coverage 抽屉、PBC-20/21 口径、Partner Pack 新章节，无 console error、无横向溢出；改后文件 UTF-8 无 BOM。
- **还差什么 / 风险**：无功能阻塞。README 数字必须使用实际值（covered 3、deficiencies 8、R-01..R-08），不要用旧预估。
- **下一步建议**：把项目迁到独立 Git 工作区并建立多 Agent 协作文件（见下一条）。

## 2026-12-29 · OpenCode · (旧目录, 品牌尝试撤回)

- **改了什么**：按用户要求试做 `ASI` 字标（A/I 陶土橙 `#D97757`、S 墨黑 `#141413`、火花、副标题 `Audit Superintelligence · AI`）并写入 `web/index.html` / `web/styles.css` / `web/app.js`。用户随后明确「算了，还是用回原本的」→ 三个文件全部撤回原状（蓝色方块 `A` + `Autonomous Audit Firm` / `Assurance workspace`；favicon、title、eyebrow 均恢复）。
- **怎么验证**：`node --check web/app.js` 通过；浏览器确认标题 `Partner Command Center · Autonomous Audit Firm`、品牌蓝标与 `brand-sub = ASSURANCE WORKSPACE`；`web/` 中无 `brand-wordmark` / `brand-ai` / `D97757` 残留；临时预览目录 `_preview` 已删除。
- **还差什么 / 风险**：无。**不要**再次改成 ASI，除非用户再次明确要求。
- **下一步建议**：同下一条（独立工作区迁移）。

## 2026-12-29 · OpenCode · main（独立工作区迁移）

- **改了什么**：
  - 把项目从 OneDrive `Documents\Default Project\autonomous-audit-firm` 复制到独立 Git 仓库 **`D:\Projects\autonomous-audit-firm`**（v0.3.0，原样保留 `app/ web/ tests/ data/ artifacts/` 与桌面启动方式；过滤 `__pycache__`、`.platform.pid`、`platform.log`、`audit.db`）。
  - 新增多 Agent 协作骨架：`.gitignore`、`AGENTS.md`、`docs/product.md`、`docs/architecture.md`、`docs/audit-methodology.md`、`docs/isa-mapping.md`、`docs/decisions/0001..0003`、`memory/facts.md`、`memory/decisions.md`、`memory/user-preferences.md`、`tasks/current.md`、`tasks/handoff.md`。
  - 路径更新为 `D:\Projects\autonomous-audit-firm`：`mcp.example.json`、`README.md`（并加「项目位置与多 Agent 协作」段）、仓库内 `启动审计平台.bat` / `停止审计平台.bat`、桌面 `启动审计平台.bat` / `停止审计平台.bat`（UTF-8 无 BOM，CRLF）。
  - 旧 OneDrive 项目目录新增 `MOVED.md` 说明已冻结；旧目录其余文件未改。
  - Git：`git init -b main`，仓库级 `user.name=OpenCode` / `user.email=opencode@local`，`core.autocrlf=false`，首次提交 `df07aab`（70 个跟踪文件，含 `data/synthetic/` 23 个源文件；`data/audit_firm.db` 与 `artifacts/` 被忽略）。
- **怎么验证**：
  - 在新目录运行 `python -m unittest discover -s tests -t .` → `Ran 30 tests in 20.273s` / `OK`；`ast.parse` 全部 `.py` 通过；`node --check web/app.js` 通过；`python run_pipeline.py --json` 读到 engagement #7（11/11 阶段，`awaiting_partner_decision`）。
  - `python audit_platform.py start` 从新目录启动：PID 1996，命令 `python -m app.server --host 127.0.0.1 --port 8765`；`/api/health` → `{"status":"ok","service":"autonomous-audit-firm","version":"0.3.0"}`；`/api/info` → MCP 18 工具；`/api/engagements` → engagement #7。
  - 浏览器 `http://127.0.0.1:8765/`：标题 `Partner Command Center · Autonomous Audit Firm`，13 个导航项，原版蓝标，无 ASI 残留，无横向溢出，无 console error；Coverage 视图渲染 3/8/0 指标、无 `undefined/NaN`。
  - 新增 / 修改的 md、json、bat、web 文件均为 UTF-8 无 BOM。
- **还差什么 / 风险**：
  - 本次未重跑 `run_pipeline.py --reset`（避免把 engagement #7 变成新编号）；新位置使用的数据库是复制过来的 engagement #7，测试套件已在隔离临时目录验证完整重建链路。新克隆仓库后首次运行需执行一次 `python run_pipeline.py --reset`（或页面 Seed + Run）。
  - 当前 OpenCode 会话仍在旧目录上下文中打开；后续协作请在 OpenCode / DSH 中直接打开 `D:\Projects\autonomous-audit-firm`。
  - DSH 的原生记忆不会自动同步；需要把决定写进本仓库 `memory/` / `docs/`。
- **下一步建议**：
  1. 由 DSH（或其他 Agent）读 `AGENTS.md` → `tasks/current.md` → `docs/`，审阅 diff 与数字口径（可在本文件追加复核记录）。
  2. 后续任何任务先更新 `tasks/current.md` 认领；并行开发用 `git worktree add` / 分支。
  3. 如需在本仓库演示「新克隆可重建」：在确认可丢弃 engagement #7 后运行 `python run_pipeline.py --reset`，并同步更新 `memory/facts.md` 与 `README.md` 的 engagement 编号。

## 2026-12-29 · OpenCode · main（v0.4.0 ISA-first + IFRS 合规层 + 天空蓝主题 + 入口设计稿）

- **改了什么**：
  - **ISA-first 方法论（`app/isa.py`，新增）**：35 项 ISA/ISQM 目录（27 applied / 3 partial：ISA 250、501、540 / 5 N/A：ISA 402、600、610、620、720 / 0 gaps；applicable 30、addressed 30）；7 个 ISA 阶段；新增 WP-15 客户接受、WP-16 审计策略与计划、WP-17 风险评估/舞弊/持续经营、WP-18 期后事项/书面声明/诉讼、WP-19 未更正错报、WP-20 完成/EQCR/签字册、WP-21 抽样与测试；计划矩阵（11 风险 → 控制 → 应对 → 底稿 → 证据 → 结论）、6 组抽样、9 项完成清单（8/9，仅 L4 人工门未完成）、签字册（partner sign-off 永远 Pending）。
  - **IFRS 合规层（`app/ifrs.py`，新增 + WP-22）**：35 项 IFRS Accounting Standards 目录；每项 status（applied / partial / exception / not_applicable / not_yet_effective）、requirements、statements、performed、conclusion、workpapers、exception_refs、limitation；实际 18 项适用 —— 5 compliant（IAS 8、IAS 10、IAS 23、IAS 32、IAS 37）、7 partial（IAS 1、IAS 7、IAS 12、IAS 36、IAS 38、IFRS 7、IFRS 16）、6 exception（IAS 2 ← EX-03；IAS 16 ← EX-04/EX-05；IAS 19 ← EX-06；IAS 24 ← EX-07；IFRS 9 ← EX-02；IFRS 15 ← EX-01，覆盖全部 EX-01..EX-07）；16 N/A、1 not yet effective（IFRS 18）、0 gaps；6 行 `statement_map`；结论如实为 **not yet in full compliance with IFRS Accounting Standards**（不是合规证书、不支持「in compliance」措辞），支持 `Qualified opinion (draft)`；`markers.ifrs_compliance_certificate = false`、`signed_by_system = false`。WP-22 在 `review` 阶段由 `ensure_ifrs_workpaper` 生成（phase reporting、19 条 procedures、status `Exception noted`、evidence_count 7、partner sign-off Pending）。
  - **接入**：`app/isa.py`（WP-22 元数据、ifrs_refs、`build_methodology` 含 `ifrs_compliance`、`summary_for_overview` 含 ifrs_*）；`app/service.py`（`get_ifrs`、`overview.ifrs`、`stats.ifrs_*`）；`app/server.py`（`/api/engagements/{id}/ifrs`、`/ifrs-compliance`、`/api/info` 21 工具）；`app/mcp_server.py`（第 21 个工具 `ifrs_compliance_get`）；`app/reporting.py`（Review Pack `ifrs_compliance`、执行摘要条目、草案意见 Basis 的 IFRS 例外点）；`app/docgen.py`（Review Pack DOCX 第 19 节 IFRS Checklist）；`app/exports.py`（`IFRS_Compliance_Checklist.xlsx` 5 个工作表、ISA 矩阵 Summary 加 IFRS 摘要、Workpaper Index 加 IFRS refs 列、PDF 第 17 节 ISA/IFRS 摘要）。
  - **前端**：`web/app.js`（Methodology 视图新增 IFRS 区块：18 行适用准则表 + 6 行报表级结论 + 边界；IFRS 状态 pill；WP 表/抽屉显示 IFRS refs；Overview ISA+IFRS 卡；侧栏 Engagement file 显示 IFRS 统计；空状态/交付物文案更新）；`web/index.html`（meta description 22 WP + IFRS）；`web/styles.css`（**按用户要求把暖纸/金黄色主题改为天空蓝**：`--bg #eaf4ff`、`--surface #ffffff`、`--surface-2 #f3f9ff`、`--surface-3 #e4effc`、`--border #d3e3f5`、`--border-strong #b3cbe6`、`--primary #1f4f8f`、`--gold-2 #1f5fa8`；侧栏白→浅蓝；body 蓝色光晕；保留 Georgia 衬线标题与语义性琥珀 warning/limitation）。
  - **测试**：`tests/test_audit_engine.py` 更新到 **32 项**（EXPECTED_ARTIFACTS +`IFRS_Compliance_Checklist.xlsx`；计数 22 WP / 19 交付物 / 21 MCP；`test_19` 增补 IFRS 统计与第 19 节断言；新增 `test_20_ifrs_compliance_checklist_wp22` 全面断言 IFRS 35/5/7/6/16/1/0、exception 标准与 EX 映射、statement_map、WP-22 元数据与 19 条 procedures、`/ifrs`、MCP `ifrs_compliance_get`）。
  - **文档 / 设计稿**：`docs/design/entry-homepage-upload.md`（**仅设计稿，未改代码**：独立首页 Clients & Engagements、4 步新建向导、上传 CSV/XLSX/ZIP/PDF/DOCX/PPT(X)/TXT、映射与校验规则、SHA-256 登记、安全上限、真实客户数据本地保密边界、数据模型与接口草案、验收清单、分期与风险）；`docs/decisions/0004-v0.4.0-isa-first-auditor-workspace.md`；`docs/decisions/0005-entry-homepage-real-client-data-boundary.md`（Proposed，仅设计）；重写 `docs/isa-mapping.md`；更新 `README.md`、`docs/audit-methodology.md`、`docs/product.md`、`docs/architecture.md`、`memory/facts.md`、`memory/decisions.md`、`memory/user-preferences.md`、`tasks/current.md`。
- **怎么验证**：
  - `python -m unittest discover -s tests -t .` → `Ran 32 tests ... OK`（23–29 秒）；`ast.parse` 全部 `app/*.py` 与测试通过；`node --check web/app.js` 通过。
  - live 库：新建 engagement **#10**（保留 #9 旧 21 WP 记录）→ `python run_pipeline.py` 生成 22 WP / 19 交付物 / IFRS 清单；`python audit_platform.py stop` → `start` 重启；`/api/health` 0.4.0；`/api/info` 21 工具；`/api/engagements/10/overview`（22 WP、19 artifacts、ifrs 35/5/7/6/16/1/0）；`/api/engagements/10/ifrs`。
  - 浏览器：`http://127.0.0.1:8765/` 14 导航项；Methodology 显示 IFRS 区块（18 行 + 6 行）；Working Papers 22 行；WP-22 抽屉含 19 procedures / 7 evidence / IFRS refs / Pending sign-off；Deliverables 19 个含 `IFRS_Compliance_Checklist.xlsx`；无 console error、无横向溢出；body 计算背景色 `rgb(234, 244, 255)`（天空蓝）。
- **还差什么 / 风险**：
  - 入口首页 + 上传只是设计稿（ADR 0005 Proposed），**尚未实现**；当前系统仍只接收合成数据。真实数据若要跑现有 pipeline 必须先做适配（见设计稿 §11 风险 1）。
  - IFRS 结论必须诚实表述为「not yet in full compliance（6 项例外、7 项需补充披露/评估）」，不要宣称已合规。
  - engagement 编号是 SQLite 自增（4 → 9 → 10 属于正常现象），版本号才是 0.4.0；文档中的 engagement 编号须与实际最新库一致（当前 #10）。
  - 旧 `#9`（21 WP / 18 artifacts）已从 live 库删除，live 库只保留 `#10`；如需完全干净库可删除 `data/audit_firm.db` 重建（会变成 #1 起，文档中的 engagement 编号需同步）。
  - **追加（同一轮，用户新增要求「系统没有中文，只允许英文」）**：
    - `app/jetest.py` 删除 `name_zh`；`web/app.js` 不再渲染中文副标题；`audit_platform.py` 全部控制台消息与 docstring 改英文；`app/docgen.py` 新增 `_save_doc`，保存 DOCX 后清除 `word/fontTable.xml` 与 `word/theme/theme1.xml` 的东亚字体条目（保证 DOCX 包内零 CJK）。
    - 角色名修正：`app/reviewer.py` 的 `Independent Independent Review Agent` → `Independent Review Agent`；`app/pbc.py` client 侧角色 → `Client Revenue Lead` / `Client Procurement Lead` / `Client Payroll Lead`。live #10 的 `pbc_requests` / `pbc_messages` / `review_packs` 同步修正并重生成 19 个交付物（DB 残留坏字符串 0）。
    - 验证：`app/`、`web/`、root 脚本、15 个 API 端点、19 个交付物全部零 CJK；浏览器 14 视图无中文、无 console error、无横向溢出、无 undefined/NaN；JE 视图 10 条规则均为英文名；`AGENTS.md` 已更新到 v0.4.0/#10/22 WP/19 交付物/21 MCP/32 测试/天空蓝主题/English-only 规则/入口设计稿说明。
- **下一步建议**：用户确认设计稿与 ADR 0005 后，按 M1（首页 + Demo 入口）→ M2（Step 1/4 + CSV/XLSX 映射校验）→ M3（ZIP/PDF/DOCX/PPTX）→ M4（UI/删除/隐私抽屉）实现；不要直接让真实数据跑现有分析 pipeline。

## 2026-12-29 · OpenCode · main（v0.5.0：ISA 39 项完整性 + 审计程序/工作流/质量门 + 缩放 105% + 设计稿可视化预览）

- **改了什么**：
  - **审计程序 × 工作流 × 质量门（`app/programme.py`，ADR 0006）**：113→**138 项程序**（93 passed · 38 exception noted · 2 scope limitation · 5 open for partner）覆盖 25/25 底稿；每项含 ref / wp / phase / title / type（11 类）/ assertions（8 项认定）/ risks / isa / purpose / population / selection / result / outcome / evidence / conclusion；11 阶段 workflow（owner / reviewer / gate / inputs / outputs / status / 程序数）；8 道质量门（G1–G3 cleared、G4–G5 cleared with exceptions、G6 open、G7 pending、G8 registered）；6 角色、12 项 RACI、6 步复核闭环、8 项认定覆盖矩阵；`/api/engagements/{id}/programme`、MCP `programme_get`（第 22 个工具）、`overview.stats.programme_*`、`Audit_Programme.xlsx`（9 sheets，交付物 19→20）、Review Pack DOCX 第 20 节、前端第 15 个视图 **Audit Programme**（6 统计 + workflow 表 + 8 门卡 + 138 行可筛选程序表 + 抽屉 + assertion matrix + RACI + roles + review loop；宽表 min-width + `.table-wrap` 内部横滚）。
  - **ISA 逐条补齐（ADR 0007）**：38? → **39 项**（+ISA 706 applied 已考虑无需强调事项段；ISA 800/805/810 N/A；ISA 610 内审、ISA 620 专家由 N/A 改 applied；ISA 250 扩充为法规登记表）；结果 **30 applied / 3 partial / 6 N/A / 0 gaps；applicable 33 / addressed 33；full_rate 0.9091**。新增 **WP-23** Understanding the Entity, Its Environment, Internal Control and SCOT（planning，10 程序：行业/监管、实体性质、会计政策、目标战略与经营风险、KPI、内控五要素、IT 环境与 ITGC、SCOT、按 SCOT 的计划程序、重大风险/特殊考虑）；**WP-24** Laws and Regulations Register（planning，5 程序：直接/其他法规、往来函件、询问、书面声明）；**WP-25** Review of Internal Audit Work and Management's Expert Valuation（completion，7 程序：内审职能客观性/胜任、报告范围/发现、重 perform IA-01→EX-01/C-03 等、专家胜任/客观、DCF 假设与源数据、结论 USD 13.8m vs 12.4m、结论与限制）；**WP-18** 增 3 条程序复核 Jan–Feb 2026 期后管理报表（6→9 程序）；WP 总数 22→**25**；`WP_ORDER` 与 `WP_STAGE` 更新（planning 生成 WP-23/24，review 生成 WP-25）。
  - **合成源文件 23→27**：`subsequent_management_accounts.txt`、`internal_audit_report.txt`、`management_expert_valuation_report.txt`、`regulatory_correspondence.txt`（`app/synthetic.py`；docs/evidence 无 CJK）。
  - **口径 / 体验修复**：`reset_engagement` / `--reset` 现在**保留同一 engagement 编号**（`seed_engagement(conn, engagement_id=...)`；测试改 assertEqual）；AP roll-forward 改用采购发票/付款子分类账（1,935,000 vs TB 1,850,000，差额 85,000=EX-03）；WP-17 `_tb_totals` 修正备抵资产符号（资产 12,408,275、净资产 7,158,275、营运资金 5,900,000）；界面去掉 `#id` 与币种（侧栏 `Financial year end 2025-12-31`、banner `Engagement · FY2025 · Draft file`、选择器 `… · FY2025 · 100%`、deliverables chip `Financial year end 2025-12-31`）；**整体 `html { zoom: 1.05 }`**（放大 5%）；Version 0.4.0 → **0.5.0**；English-only 清理（JE `name_zh` 删除、CLI 英文、DOCX 模板东亚字体清掉、Reviewer 名称/PBC client 角色修正、live #10 重建）。
  - **设计稿可视化预览**：`docs/design/entry-homepage-upload-preview.html`（静态 mockup，5 画面：Homepage / Step 1–4，天空蓝主题，English only；临时本地预览 `http://127.0.0.1:8790/entry-homepage-upload-preview.html` 由 `python -m http.server 8790 --directory docs/design` 提供）；ADR 0005 仍 Proposed，未改 live 应用。
  - **文档**：README / AGENTS / product / architecture / audit-methodology / isa-mapping（39 ISA 表自动重生成）/ memory(facts、decisions) / ADR 0006、0007 全部同步为 39 ISA、25 WP、27 docs、138 procedures（93/38/2/5）。
- **怎么验证**：
  - `unittest` → `Ran 33 tests ... OK`（16–26s）；`ast.parse` 全部通过；`node --check web/app.js` 通过。
  - live #10 以同 id 重新 seed：27 docs / 25 WP / 20 artifacts；`/api/health` 0.5.0；`/api/info` 22 工具；`/api/engagements/10/programme` 138/93/38/2/5、11 阶段、8 门、8 认定；`/methodology` 39/30/3/6/33/33/0.9091。
  - 浏览器：15 视图全部无 console error / 无横向溢出 / 无 undefined/NaN/无中文；Working Papers 25 行含 WP-23/24/25；Audit Programme 138 行，搜索 internal audit → 10 条，WP-25.6 抽屉正常；body 背景 rgb(234,244,255)；`zoom 1.05`。
  - English-only 扫描：`app/`、`web/`、根脚本、15 个 API 端点、20 个交付物零 CJK。
  - 所有改动文本 UTF-8 无 BOM。
- **还差什么 / 风险**：
  - 入口首页 + 上传仍只是设计稿（ADR 0005 Proposed）；当前实现仍仅合成数据。
  - ISA 610/620 的结论基于合成内审报告与合成专家估值报告（无敏感性分析、未聘请审计师专家、无法律确认）；ISA 250/501/540 仍为 partial 并已如实标注限制；不要对 partner 宣称已执行真实内审复核或专家复核。
  - IFRS 结论仍为 not yet in full compliance（6 exception 标准覆盖 EX-01..EX-07、7 partial）；qualified draft opinion；非合规证书。
- **下一步建议**：用户 / DSH 复核 diff 与数字口径；确认设计稿与 ADR 0005 后另开任务实现入口；若要继续加深 ISA，可按 IAASB 全文逐段对照补齐（如 ISA 315 的 ITGC 细节、ISA 540 的估计不确定性披露、ISA 701 的 KAM 决策过程），但须诚实保留合成演示边界。

## 2026-12-29 · OpenCode · main（v0.5.0 补丁：标准文件命名、WP 阶段顺序、ISA 条款级合规、WP-26/27、zoom 110%）

- **改了什么**：
  - **工作底稿标准命名**：`NPIL - <workpaper name> 2026`（`client_short_name` 取每词首字母；审计年度 = 年结次年）。`app/isa.py` 新增 `WP_NAMES` / `WP_ISA_REQUIREMENTS` / `workpaper_file_name`；`workpaper_metadata`/`attach_workpaper_metadata`/`build_workpaper_index`/`build_signoff_register` 增加 `wp_name`、`display_name`、`isa_requirements`、`isa_compliance`。界面 Working Papers 表第一列 = standard 名称（WP-xx 为小字索引）；WP 抽屉标题 = standard 名称并新增「ISA compliance — requirements addressed」；Methodology 签字册改 standard 名称；Programme 抽屉 Workpaper 字段显示 standard 名称 + ISA requirements；`Workpapers.xlsx`、`ISA_Compliance_Matrix.xlsx`、`Audit_Programme.xlsx`（新增第 10 个 sheet「ISA Compliance by WP」）、Review Pack DOCX 第 18 节均改用 standard 名称。
  - **阶段顺序**：`WP_ORDER`（27 张）= WP-15 → WP-16 → WP-23 → WP-24 → WP-01 → WP-02 → WP-21 → WP-17 → WP-03..WP-08 → WP-26 → WP-11..WP-13 → WP-18 → WP-25 → WP-19 → WP-09 → WP-27 → WP-22 → WP-10 → WP-14 → WP-20。WP-21 归 Strategy & Planning；Completion（WP-18/25/19）排在 Reporting（WP-09/27/22）之前。
  - **主动补齐 ISA**：新增 **WP-26 Information Produced by the Entity and Data Reliability**（fieldwork，4 程序：IPE 识别、记录数/控制总额、报告逻辑与参数、访问/变更控制与可靠性）；**WP-27 Audit Report Completion and TCWG Communication**（reporting，5 程序：ISA 700 要素、ISA 701 KAM、ISA 706 EOM/OM、ISA 260/265 TCWG 沟通、ISA 560/230 报告日与归档）；**WP-16** +3（ISA 315 paras 37–38 stand-back、ISA 240 paras 17–20 fraud brainstorming、ISA 320 para 14 materiality revision）；**WP-19** +1（ISA 450 paras 10–11 projected misstatements / clearly trivial）。程序总数 **138 → 151** = **105 passed · 39 exception noted · 2 scope limitation · 5 open for partner**（27/27 底稿；类型/阶段分布见 README 6.9）。
  - **WP 必须 comply ISA**：`WP_ISA_REQUIREMENTS` 为 27 张底稿逐张列出 ISA 条款级要求（condensed paraphrase）；`isa_compliance` = `Compliant - ISA references applied`（涉 partial 的 ISA 250/501/540 加注 partial limitations）；ISA 目录 workpapers 链接同步（ISA 500 + WP-26；ISA 700/701/706/260 + WP-27）。
  - **其他**：`html { zoom: 1.10; }`（再放大 5%，现在共 +10%）；人名最初仍为占位名（后按用户要求更正为 **Malwin T'ng Ming Wei**；EMP-999 ghost employee 仍为 J. Doe）；`web/index.html`、`web/app.js` feature tile 更新为 27 张 / 151 程序 / 39 ISA。
  - **文档**：README、AGENTS、docs/product、docs/architecture、docs/audit-methodology、docs/isa-mapping（ISA 表由代码重生成，含 27 WP）/ memory(facts、decisions) / ADR 0008 / tasks；设计预览 `docs/design/entry-homepage-upload-preview.html`（partner 已改为 Malwin T'ng Ming Wei，27 WP 文案已改好）。
- **怎么验证**：
  - `unittest` → `Ran 33 tests ... OK`；`ast.parse` 全部通过；`node --check web/app.js` 通过。
  - live #10 以同 id 重新 seed：27 docs / **27 WP** / 20 artifacts；`/api/engagements/10/overview` → workpapers 27、programme 151/105/39、ISA 39/30/3/6；`/api/engagements/10/programme` → 151 程序、11 阶段、8 门、8 认定；`Audit_Programme.xlsx` 10 个 sheet；WP-23 display_name = `NPIL - Understanding the business entity and its environment 2026`，WP-27 = `NPIL - Audit report completion and TCWG communication 2026`；WP-23 有 5 条 ISA requirements。
  - 浏览器：zoom 1.1；15 视图无 console error / 无横向溢出 / 无 undefined / 无 NaN / 无中文；Workpapers 27 行、第一行 `NPIL - Client acceptance, independence and engagement terms 2026`；WP-23 抽屉显示 standard 名与 5 条 ISA 要求；Programme 151 行、WP-27.2 抽屉显示 `NPIL - Audit report completion and TCWG communication 2026` 与 6 条 ISA 要求。
- **还差什么 / 风险**：ISA requirements 为条款级 condensed paraphrase，不是 ISA 全文逐字复制；ISA 610/620 的结论来自合成内审/专家报告；ISA 250/501/540 仍 partial；IFRS 仍 not yet in full compliance；入口与上传仍只是设计稿（ADR 0005 Proposed）。
- **下一步建议**：用户 / DSH 复核 diff；如需继续加深，可按 IAASB 原文逐段核对 `WP_ISA_REQUIREMENTS` 的段落号与用语（尤其 ISA 315 revised 的 paras、ISA 540、ISA 600/610/620），并考虑在 UI 中显示 ISA 条款对应到每条 procedure。

## 2026-12-29 · OpenCode · main（FSLI 工作底稿结构 + Malwin 合伙人 + 下载/Agent/链接一致性）

- **已完成**：
  - **FSLI 工作底稿四段结构**：`app/fsli.py` 定义 WP-03 Cash、WP-04 Revenue & trade receivables、WP-05 Inventories/payables/accruals、WP-06 PPE & intangibles、WP-07 Employee benefits；每张含 lead（Unaudited / Audit adjustments CJE-RJE / Audited / Prior year / Variance / Var % / Basis）、analytics、disclosure。`service.get_workpapers` 返回 `fsli`（非 FSLI 为 null）；`web/app.js` 的 `renderWorkpaperDrawer` 对 FSLI 按 1/2/3/4 顺序渲染，抽屉加宽 940px，调整芯片 `data-ex` 点击打开调整抽屉（显示 CJE/RJE）；Workpapers 表 5 行带 FSLI 提示。
  - **导出**：`Workpapers.xlsx` 新增 `FSLI Lead Schedules` / `Analytical Review` / `Disclosure & Presentation`（全部 20 交付物）；去掉 Workpapers/ISA 表的 Index 列与 `(standard file naming)` 字样；`Partner_Review_Pack.docx` 新增第 21 节（三张表）；`Completion_Memorandum` 的 workpaper 引用改文件名。
  - **一致性与合伙人**：合伙人 = Malwin T'ng Ming Wei（ghost employee = J. Doe）；界面/导出角色统一 Agent；`EX-xx` 在 UI 显示为 CJE-01–05、RJE-01–02；交叉引用（WP/EX/PBC/C/R/RV）全部可点击；下载：`Download all (ZIP)` + 单文件新标签页；侧栏 SHA-256/Tamper-evident 徽标已移除。
  - **测试/验证**：`test_22`（FSLI 算术自洽、与 TB/报表勾稽、3 个新 sheet、Review Pack 第 21 节）→ `Ran 34 tests ... OK`；live #10 原地 reseed（同 id）并重启服务；浏览器 15 视图无 overflow/console error/WP-xx/EX-xx；WP-04 抽屉顺序正确，CJE-02 芯片可打开 CJE-02 抽屉。
  - **文档**：README、memory/facts.md、memory/decisions.md（0009）、memory/user-preferences.md、ADR 0008 更新说明、ADR 0009、tasks。
- **待办 / 边界**：FSLI 数字为合成演示数据，直接写在 `app/fsli.py` 并已通过测试与草案报表/TB 勾稽；工作底稿调整均为 proposed CJE/RJE（草案报表尚未反映）；IFRS 结论仍为 not yet in full compliance、ISA 250/501/540 仍 partial；design/homepage 真实客户数据边界仍为 ADR 0005 Proposed。
- **下一步**：用户验收 FSLI 抽屉/工作簿效果；若需追加更多 FSLI 底稿（如预付款、借款/租赁、税项），按 `app/fsli.py` 模式扩展并在 `test_22` 加断言。

### 补充：FSLI lead schedule 审计调整分 Debit / Credit（2026-12-29）

- `app/fsli.py`：adjustment 改为 `ref / side (Dr|Cr) / amount>0 / memo`；row 增加 `balance (Dr|Cr) / debit_total / credit_total`；audited 按正常余额公式计算；`validate()` 检查 side、正数、合计和公式。
- UI：`fsliLeadTable` 表头为 `Audit adjustments: Debit | Credit`、`Variance: USD | %`，行项目带 `Dr/Cr` 标签，Debit/Credit 单元格显示 CJE/RJE 芯片（保留点击）；导出 Workpapers.xlsx 列改为 `Balance / Unaudited / Debit / Credit / Audited / Prior year / Variance / Variance % / Audit adjustments detail / Basis`；Review Pack §21 表格改为 9 列并追加 Adjustment detail 段落。
- 数字：Cash Dr 120,000 → 2,455,000；Revenue Dr 180,000 → 17,820,000；Trade receivables Cr 180,000 → 4,020,000；Inventories Dr 85,000 → 2,100,000；Trade payables Cr 205,000 → 2,055,000；PPE Dr 27,000 / Cr 153,600 → 2,931,675；Employee benefits Cr 12,000 → 996,000。
- 测试：`test_22` 覆盖 Dr/Cr 与算术；全量 34/34；live #10 已 reseed 并重启；ADR 0010。

## 2026-12-29 · OpenCode · main（FSLI 独立底稿 + narrative essay + detailed work，最终）

- **需求**：每个 FSLI 独立一张 WP；revenue 就是 revenue，trade receivables 就是 trade receivables；P&L 与 BS 不可混；analytical review 要长文 essay（being… increased/decreased… due to…）；detailed work done 要有真 detail。
- **拆分**：`WP-04` = Revenue（P&L）；新增 `WP-28` Trade receivables（BS）；`WP-05` = Inventories（BS）；新增 `WP-29` Trade payables、`WP-30` Accruals（BS）；`WP-06` = Property, plant and equipment（BS）；新增 `WP-31` Intangible assets（BS）；`WP-03` = Cash and cash equivalents；`WP-07` = Employee benefits expense（P&L）。总数 **43 张**。
- **代码**：`app/fsli.py` 重建（9 张，`statement_type`，4 段 narratives，单一 lead row，analytics/disclosure，`validate()`）；`app/pipeline.py` 5 个 stage 重写（拆分创建、每张 8–10 条 detailed procedures 含 evidence、EX-02/03 → WP-29、R-01..R-06 linked WPs）；`app/isa.py`（新 WP meta/names/order/stage/ISA reqs/catalog links）；`app/programme.py`（重分配 151 行 + 新增 4 行 = 179 = 131/39/2/5，43/43）；`app/service.py`（从 CJE/RJE 推导 exception_refs，WP-28 显示 EX-01）；`app/ifrs.py` 映射；`web/app.js`（P&L/BS 标签、narrative essay、detailed table 5 列）；`web/styles.css`；`app/exports.py`（Workpapers.xlsx 12 sheets：+Analytical Review Essays，Procedures 详细列，Lead Schedules + Statement type）；`app/docgen.py` §21（narrative + 标题含 P&L/BS FSLI）；`tests/test_audit_engine.py`（counts 31/155/109，test_17 WP-28 confirmation，test_22 重写）。
- **验证**：`unittest` 34/34；`ast.parse`；`node --check`；live #10 原地 reseed（31 WP / 155 programme / 20 artifacts）并重启；浏览器 Working Papers 31 行（9 行 P&L/BS FSLI 提示）；WP-04 抽屉 `P&L FSLI — Revenue` + 4 段 essay（134/133/123/85 words）+ `4 · Detailed work performed` 10 行 5 列；WP-28/30/31 各 4 paragraphs + 10/8/9 rows；15 视图无 overflow / console error / WP-xx / EX-xx；artifacts 扫描无 WP-xx / EX-xx / 旧角色名；CJK/BOM 扫描干净。
- **文档**：README、AGENTS、docs/product、docs/architecture、docs/audit-methodology、memory/facts、memory/decisions（ADR 0011）、memory/user-preferences、ADR 0011、tasks。
- **边界**：21 张 FSLI 覆盖当前已有分析的 FSLI；报表其余行项目（Prepayments、Borrowings、Lease liabilities、Deferred tax、Current tax、Share capital、Retained earnings、Cost of sales、Operating expenses、Depreciation & amortisation、Finance costs、Income tax expense）尚未单独建 WP —— 如需按同一模式补齐可继续扩。

---

## 2026-12-29 · OpenCode · main（v0.6.0：所有报表 FSLI 独立底稿 + 入口上传接通 + reviewer 修正）

- **全部 FSLI**：20 个报表行项目 + WP-07 员工福利费用 = 21 张独立 FSLI 底稿；总 43 WP；`app/fsli.py` 21 entries；`app/fsli_procedures.py` WP-32..43（8 steps each）；`stage_statements` 创建；`isa.py`/`programme.py`/`ifrs.py` 全量映射；`programme` 179 = 131 passed / 41 exception noted / 2 scope / 5 open；`test_22` 覆盖 21 FSLI、20 tie-outs、WP-28 比率/DSO、WP-39 与 WP-19 差异说明。
- **Reviewer**：WP-28 比率/DSO 文案；WP-03/05/06/29/30/39 比例口径；RJE 定义（LEAD_NOTE）；版本 0.6.0/AAF/0.6；docs/architecture 22 WP/19 交付物→43/20、33→34、123 行更新；AGENTS 32→34；ADR 0008/0010/0011 加注；README/AGENTS 加 FSLI 硬编码边界说明。
- **Entry/Upload**：`app/entry.py` + server 路由 + `web/home.html/.css/.js`（首页 Clients & Engagements、4 步向导真实上传/校验/commit、隐私抽屉、真实 engagement 文件登记）；`/` → 首页，`/workspace` → Command Center；`data/uploads/` 本地保存；真实数据只登记/校验（不跑合成 pipeline）；`HttpApiTests.test_07`（35 tests total）。
- **验证**：`unittest` 35/35；`ast.parse`；`node --check`；live #10 reseed + restart；浏览器实测首页、向导上传 CSV/TXT、拒绝宏、校验阻塞/通过、commit、真实 engagement drawer、`/workspace` 32/43 视图无溢出/无 console error；无 CJK/BOM。

---

## 2026-12-29 · OpenCode · main（v0.7.0：按 review_ticket_2026-12-29_isa_ifrs.md 修 P0/P1/P2）

- **改了什么**：
  - `app/reporting.py`：`_opinion_wording()` ISA 700/705 确定性分支 + `_basis_narrative()`；scope limitation 判断 dict；完整 ISA 700 责任段；删除 other_matters（移入 management letter `internal_follow_up`）；KAM 无底稿名；日期格式化；`_basis_narrative` 不含内部代码；exec_summary 改新 ISA/IFRS 口径。
  - `app/statements.py`：19 条纯管理层附注（无审计注记；Note 14 仅 KMP 420,000；Note 19 2024 期初假设）；Cash Flows 2025/2024、Changes in Equity 2024+2025（`periods`）；10 项勾稽；`audit_annotations` 单独返回；2025/2024 既有数字未改。
  - `app/exports.py`：`Financial_Statements.xlsx` 8 sheets（Read Me + 2024 比较列 + Notes 无 Audit annotation 列）；新增 `Audit_Annotations.xlsx`（→21 交付物）；`_isa_methodology_sheets` / `_ifrs_compliance_sheets` 新 summary / mapping-execution / 61 项 / effective date / 边界声明；`_report_pdf_blocks` 新报告结构；Management Letter PDF Internal Follow-up。
  - `app/docgen.py`：`_draft_report_docx` 重写（ISA 700 结构）；Review Pack ISA/IFRS 摘要与表格更新；Management Letter DOCX Internal Follow-up；boundary at section 17/19。
  - `app/isa.py`：`EXECUTION_BY_CODE` 等三常量；`build_isa_compliance` 新 summary（mapped/unmapped/performed/simulated/considered/partial/not_performed/not_applicable/executed_rate）；ISA 250/700/701/705 文案；WP-19 加 ISA 705 scope 程序；WP-23/24 法域中立；workpaper `isa_compliance` 文案；7/7→10/10。
  - `app/ifrs.py`：61 项目录（41 准则 + 20 IFRIC/SIC，effective_date）；compliant/exception/enhancement 语义；`_status_summary` / `_statement_map` / `build_ifrs_compliance` / `ensure_ifrs_workpaper` / `summary_for_overview` 全重写。
  - `app/db.py` + `app/ingest.py`：`DEFAULT_JURISDICTION`、`engagements.jurisdiction` 列与回填、seed 写入。
  - `app/synthetic.py` / `app/programme.py`：去掉英国法文案；programme 文案 13 notes/7 checks/31 WP → 19 notes/10 checks/43 WP/179 程序；WP-22 统计 61 项；3–10→5–10 年。
  - `app/service.py`：overview stats keys 改 `isa_mapped/unmapped/applicable/performed/simulated/considered/partial/not_performed/not_applicable/addressed`、`ifrs_compliant/exceptions/enhancements/not_applicable/not_yet_effective/in_scope/unmapped`；版本 0.7.0。
  - `web/app.js` / `web/home.html` / `web/home.css`：新 ISA/IFRS keys 与文案（mapping/execution）；Cash Flows 3 列、Equity 两期、Notes 无 annotation；首页边界横幅。
  - 版本 0.7.0 / `AAF/0.7`（`app/__init__.py`、`server.py`、`mcp_server.py`、`service.py`）。
  - 测试 `tests/test_audit_engine.py`：35→38（test_23/24/25）；既有计数更新（21 artifacts、10 checks、61 IFRS、新 keys、ISA 映射执行分类、export sanitizer 断言 CJE-05）。
  - 文档：README（v0.7.0 段 + §4.2 + 当前口径；去掉 0 gaps 等自夸表述）、AGENTS、docs/product.md、docs/architecture.md、docs/audit-methodology.md、docs/isa-mapping.md（脚本从 live 重生成 39 ISA + 61 IFRS）、memory/facts.md、memory/decisions.md、docs/decisions/0014-report-disclosure-quality-isa-ifrs-semantics-v0.7.0.md（新增）、ADR 0008/0010/0011/0012/0013 注记。
- **怎么验证**：`unittest` 38/38 OK；`ast.parse` 全过；`node --check web/app.js web/home.js` OK；live #10 reseed + restart；`/api/health` 0.7.0；`GET /api/engagements/10/methodology`、`/ifrs`、`/overview` 数字核对；`artifacts/engagement_10/` 21 个文件；解压 `Audit_Report_Draft.docx` grep 无 `Dr `/`Cr `/`CJE-`/`RJE-`/`WP-`/`NPIL - `/`Other Matters`；`Financial_Statements.xlsx` Notes 无 audit/synthetic/workpaper；Note 14 无 Aurora/60,000；Cash Flows 有 2024；Changes in Equity 有 2024；`app/` grep 无英国法；README/docs/isa-mapping 无 `0 gaps` 等自夸表述；CJK/BOM 扫描干净；浏览器复核首页/向导/workspace 15 视图无 console error、无 overflow、无 WP-xx/EX-xx。
- **还差什么 / 风险**：① 2024 比较现金流/权益的 1 Jan 2024 期初为显式假设（Note 19），非源数据；② 导出物继续按既有 sanitizer 把 `EX-xx` 显示为 `CJE-01..05` / `RJE-01..02`（EX-07 → CJE-05），因此 reviewer ticket 中「Exceptions_Register.csv / IFRS checklist 以 EX-07 标注」在导出物中显示为 CJE-05（数据/API 仍 EX-07；IAS 24 仍 exception）；③ `app/fsli.py` 与 `app/pipeline.py` 的 FSLI 数字仍是 Northstar 硬编码；④ 真实上传数据只做 intake 登记/校验（M5 未做）；⑤ 系统永不签字、不出具真实报告。
- **下一步建议**：DSH 从导出物层复核 P0/P1/P2 关闭情况（特别是报告措辞、责任段、Notes 干净、2024 比较、ISA execution、IFRS 61 项、法域中立）；若需在导出物中保留 EX-xx 原文，可另开 ADR 调整 sanitizer（会影响全部 21 个交付物的显示约定与 test_22）。

---

## 2026-12-29 · OpenCode · main（v0.7.0 第二轮复核修正：Basis 与汇总勾稽、幽灵员工范围受限、IAS 1 consequential、ISA/IFRS 措辞校准）

- **改了什么**：
  - P1-1：`app/pipeline.py` EX-05 materiality_class → `Below performance materiality — accumulated`；`app/reporting.py` material_exceptions 纳入 EX-05、Basis 量化合计 306,600；duplicate_payment / depreciation_miscalculation 方向修正；`app/isa.py` ISA 450 / WP-19 文案更新；`test_23` 新增 7 个 narrative 分支方向/措辞断言。
  - P1-2：EX-06 → `Scope limitation — possible misstatement (not quantified)`；`reporting.py` 将 ghost_employee 排除出 Basis，scope_limitation 增加 possible_misstatement，汇总段移除 payroll qualitative；`app/ifrs.py` IAS 19 → compliant with scope limitation（exception_refs []）；`app/fsli.py`、`app/fsli_procedures.py`、`app/pipeline.py`、`app/programme.py`、`app/isa.py` ghost/IAS 19 措辞统一为 possible misstatement / pending payroll ledger；Note 13 已呈现。
  - P1-3：`app/ifrs.py` 新增 `consequential` 状态/IAS 1 重分类；`_status_summary` / `_statement_map` / `build_ifrs_compliance` / WP-22 / exports / docgen / service / web 全部区分 primary exception、consequential、enhancement；IFRS 61 项现为 9 compliant / 7 primary exception / 1 consequential (IAS 1) / 1 enhancement / 42 N/A / 1 NYE / 0 unmapped；exception refs EX-01..EX-05, EX-07。
  - P2：`app/isa.py` ISA 701 requirements/limitation、ISA 540 performed/limitation（ECL）、ISA 510/710（Note 19 推导 + articulation internal consistency only）、ISA 450；`exports.py` ISA Summary 改 "Addressed (incl. simulated, partial & considered)" 并并列 executed rate 39.4% (13/33)；`service.py` 新增 `isa_executed_rate` / `ifrs_consequential`；`app/ifrs.py` 每条新增 `adjustment_refs` / `disclosure_refs` / `disclosure_gaps`，IFRS 7 conclusion 写明 compliant 理由；IFRS 清单导出三列拆分；`docgen.py` 表格同步；`web/app.js` pill/text 同步。
  - 文档：README/AGENTS/docs(product/architecture/audit-methodology)/memory(facts/decisions)/ADR 0014 note + 新增 **ADR 0015**；`docs/isa-mapping.md` 用新脚本从 live 重生成（含 disclosure gaps 与 consequential 分类）；tasks/current.md、tasks/handoff.md 追加本轮记录。
- **怎么验证**：`unittest` 38/38 OK；`ast.parse`；`node --check web/app.js web/home.js`；live #10 reseed + restart；`/api/health` 0.7.0；`/api/engagements/10/ifrs` summary（9/7/1/1/42/1，refs EX-01..05,07）；`/api/engagements/10/methodology` summary 含 ifrs_consequential / executed rate；artifacts 21 个重新生成；Audit_Report_Draft.docx：Basis 含 180,000 + 123,000 + 3,600 = 306,600、无 12,000/ghost 量化表述、无内部代码、无 Other Matters；IFRS_Compliance_Checklist.xlsx：Summary 显示 primary exception 7 / consequential 1 / enhancement 1 / disclosure gaps，三列 refs/gaps；ISA_Compliance_Matrix.xlsx：executed rate 39.4% (13/33)；文档扫 `9 exception`、`8 compliant`、`IAS 19`、`Clearly trivial` 等确认统一口径；CJK/BOM 扫描。
- **还差什么 / 风险**：① 数字未改（306,600 / 101,600 / 205,000 / materiality 均不变）；② EX-06 仍作为异常登记项（scope limitation 性质，profit impact 0），但不进汇总、不进 Basis；③ IFRS 清单中 IAS 24 的 EX-07 在导出物中仍按 sanitizer 显示 CJE-05；④ 2024 CF/权益为 Note 19 显式推导假设；⑤ M5 真实数据 pipeline 仍未做。
- **下一步建议**：DSH 复核：Audit_Report_Draft 的 Basis 合计 = 306,600；EX-06 不在 Basis 且 IAS 19 为 compliant；IAS 1 单列为 consequential 不计 primary exception；ISA 701/540/510/710 文本；IFRS 清单三列与 disclosure gaps；确认后按下一轮决定是否发布。

---

## 2026-12-29 · OpenCode · main（v0.7.0 第三轮复核措辞：R3-1..R3-5，不改数字/意见）

- **改了什么**：
  - `app/reporting.py`：Basis 汇总段删除 payroll/scope limitation 半句；RJE-01/RJE-02 改称 balance sheet caption 错报（非 reclassification）；IFRS 段重写（删内部底稿引用、flat “do not present fairly”、内部计数口径；只写 7 个 primary exception 准则 + IAS 1.16 + not yet in full compliance）。
  - `app/exports.py` / `app/docgen.py`：IFRS 清单 Summary/明细与 docgen 表头改为 `Other gaps (no adjustment quantified)`（API `disclosure_gaps` 字段不变）。
  - `app/mcp_server.py`：IFRS 工具描述更新（consequential、adjustment/disclosure refs、gaps、EX-01..EX-05/EX-07）。
  - `tests/test_audit_engine.py`：`test_23` 增加报告 disallowed phrases 断言（DOCX + PDF 提取文本），保留 306,600/IAS 1.16 断言；仍 38 tests。
  - 文档：README §4.2 报告措辞/IFRS 清单列名、API `/ifrs` summary、`ifrs.py` 目录行、WP-22 evidence_count；docs/audit-methodology §4A.4/4A.5；docs/architecture IFRS 语义；memory facts/decisions；新增 **ADR 0016**；`docs/isa-mapping.md` 重生成。
- **怎么验证**：`unittest` 38/38 OK；`ast.parse`；`node --check web/app.js web/home.js`；live #10 reseed + restart；`/api/health` 0.7.0；`Audit_Report_Draft.docx/.pdf`：无 “payroll occurrence”、“scope limitation”、“reclassification”、“workpaper”、“not counted as a separate”、“consequential non-compliance”、“do not present fairly”、“primary exception”；含 “306,600”、“IAS 1.16”、“They also result in the financial statements not being prepared in accordance with IFRS Accounting Standards (IAS 1.16)”；Opinion 段未变；21 artifacts 重生成；IFRS_Compliance_Checklist.xlsx 表头为 Other gaps (no adjustment quantified)；README `/ifrs` summary 9/7/1/1/42/1；CJK/BOM 扫描。
- **还差什么 / 风险**：无数字/分类改动；报告 IFRS 段不再提 enhancement（内部清单保留）；ISA 701 仍为 performed 并注明 non-listed 自愿适用；M5 真实数据 pipeline 仍未做。
- **下一步建议**：DSH 复核 R3-1..R3-5 验收清单；确认后可对外展示；LinkedIn 文案保留 “synthetic data prototype, not independently validated, not a signed opinion”。

---

## 2026-12-29 · OpenCode · main（v0.8.0：Planning 与 Completion 分开的方法学库 + 质量管理 + 披露清单）

- **改了什么**：
  - 新增中性 `app/checklists.py`：**Planning 4 packs / 40 项**（acceptance 8、risk 15、strategy 10、controls 7；19 addressed / 12 partial / 2 exception / 3 not_performed / 3 not_applicable / 1 open_for_partner；gaps 18）+ **Completion 3 packs / 32 项**（completion 16、eqcr 6、quality 10；8 addressed / 11 partial / 4 exception / 6 not_performed / 0 not_applicable / 3 open_for_partner；gaps 24）；合计 72 项（27/23/6/9/3/4；gaps 42）；Completion 附 30 项按附注 IFRS 披露清单（17/2/7/4）；Planning 附 5 系列功能底稿框架（43/43 mapped，unmapped 0）；8 项确定性强化 ST-01..ST-08；`build_checklists` / `planning_view` / `completion_view` / `static_summary`。
  - **按用户纠正，Planning 与 Completion 彻底分开**：两者目标、时机与复核责任不同；合并版 `Planning & Completion` 视图、`Planning_Completion_Pack.xlsx`、`/planning-completion`、`planning_completion_get` 全部移除。
  - `app/service.py`：`get_planning_checklists` / `get_completion_checklists`；`overview.stats` 新增 `planning_checklist_items=40 / planning_checklist_gaps=18 / completion_checklist_items=32 / completion_checklist_gaps=24`（保留 `checklist_items=72 / gaps=42 / checklist_disclosure_items=30`）。
  - `app/server.py`：`GET /api/engagements/{id}/planning-checklists`（别名 `/checklists`）与 `/completion-checklists`；`/api/info` MCP 工具 24 个；版本 0.8.0 / `AAF/0.8`。
  - `app/mcp_server.py`：`planning_checklists_get`、`completion_checklists_get`（22 → 24）。
  - `app/reporting.py`：`build_review_pack` 输出 `planning_checklists` 与 `completion_checklists` 两个对象；执行摘要分两行（Planning 40 items across 4 packs / Completion 32 items across 3 packs + IFRS disclosure 30 items, 7 exception(s)）。
  - `app/exports.py`：交付物 21 → 25；新增 `Planning_Checklists.xlsx`（Summary / Planning Checklists / Workpaper Framework / Strengthening / Boundary）、`Completion_Checklists.xlsx`（Summary / Completion Checklists / Strengthening / Boundary）、`Quality_Management_Compliance.xlsx`（Summary / Quality Management / EQCR / Strengthening）、`IFRS_Disclosure_Checklist.xlsx`（Summary / Disclosure Checklist / Exceptions & Gaps）；全部无宏/无外链，经 sanitizer 无 WP/EX token。
  - `app/docgen.py`：Review Pack DOCX 21 → 23 节，新增 §22 Planning Checklists 与 §23 Completion and Quality Management Checklists（PDF 结构未改）。
  - `web/app.js`：17 视图；Engagement 组 `Planning`（`planning-checklists`，徽标 40，位于 ISA Methodology 下方）；Completion 组新增 `Completion`（`completion-checklists`，徽标 32，位于 Partner Review 上方）；`renderChecklistsTab(cl, section)` 共用但按 section 显示不同模型（Planning 无披露清单，Completion 无底稿框架）；筛选/卡片/披露/框架/强化/边界；`state.clFilter/clPack`；缓存键 `planningChecklists/completionChecklists`。
  - 文档：新增 ADR 0017 与方法学差距分析记录；同步 README / AGENTS / docs(product/architecture/audit-methodology) / memory(facts/decisions)；`tasks/current.md` 追加本轮记录。
  - 测试：`tests/test_audit_engine.py` 更新 EXPECTED_ARTIFACTS（25）与 MCP（24）、版本 0.8.0；`test_26_planning_and_completion_checklists_are_separate` 覆盖两模型分开（packs keys、专属键互斥、合计 72、与 stats 一致）、底稿引用、框架 43/43、披露清单口径、边界与中性英文检查、4 个 workbook 与 Review Pack §22/§23；`test_13` 增加两个 MCP 工具调用；`HttpApiTests` 增加两 API 与 404。
- **怎么验证**：
  - `unittest` **39/39 OK**（约 25 秒）；`ast.parse` 全部 `.py`；`node --check web/app.js web/home.js`。
  - live #10 `reseed_live10.py` + `audit_platform.py stop/start`：`/api/health` 0.8.0；`/api/info` 24 工具；`/planning-checklists` 4/40（19/12/2/3/3/1，gaps 18）；`/completion-checklists` 3/32（8/11/4/6/0/3，gaps 24；disclosure 30）；`/overview` artifacts 25。
  - 浏览器 workspace：17 导航项；Engagement：「Engagement Overview / ISA Methodology 33 / Planning 40 / Strategy, Risk & Materiality」；Completion：「Completion 32 / Partner Review / Reports & Exports 25」；Planning 与 Completion 页面分别渲染 4/3 pack 卡、40/32 行清单（+ Planning 功能框架 5 系列；Completion 30 行披露清单）、8 项强化；无 console error、无页面横向溢出、无 WP-xx/EX-xx、无 CJK。
  - 交付物：`artifacts/engagement_10/` 25 个文件；4 个新 workbook 的 sheets/无宏/无外链/无 WP-EX token/中性英文检查通过；`Partner_Review_Pack.docx` 含 §22/§23 与 separate 声明；`scan_cjk.py` 零 CJK；源码/文档无 BOM（源 py/js/css/html）。
- **还差什么 / 风险**：
  - 清单中 42 项 gaps（Planning 18 / Completion 24）是如实反映演示边界：事务所层面 ISQM 1 治理/HR/CPD/投诉/监控整改、独立性声明、外部筛查、咨询记录、MUS/随机抽样、第二人类 EQCR 等仍需真实事务所流程。
  - Review Pack 的 PDF 仍是既有 17 节方法摘要，未加 §22/§23（新增章节只在 DOCX/Excel/UI/API/MCP）。
- **下一步建议**：DSH / 用户复核两个新视图位置与命名（Engagement 组 `Planning`，Completion 组 `Completion` 在 Partner Review 上方）及 4 个新 workbook；确认后可提交并进入下一轮（如把 §22/§23 摘要补进 PDF、或扩大 manual-only 缺口的可配置声明）。

---

## 2026-12-29 · OpenCode · main（v0.9.0：逐项覆盖矩阵 + FSLI detailed work 深度升级）

- **改了什么**：
  - 新增方法学覆盖清单：逐领域盘点（Covered / Partial / Missing / N/A），记录已补与未补 P0/P1/P2；保留 标准文件命名 + WP-xx；文案保持中性英文与法域中立。
  - 新增 `app/fsli_detailed.py`：21 张 FSLI 各 5 条 P&D work steps + 4–7 条 targeted detailed tests（合计 226 新步；183 → **411 步**；每张 17–22 步；每步带 `phase` / `assertion`）；`pipeline._save_workpaper` merge。
  - `app/exports.py`：`Workpapers.xlsx` Procedures 表新增 Phase / Assertion 列；`web/app.js`：drawer 程序名下显示 phase 标签 + assertion。
  - 版本 **0.9.0 / AAF/0.9**；文档（README / AGENTS / docs(product/architecture/audit-methodology) / memory(facts/decisions)）+ 新增 ADR 0018；`tests/test_audit_engine.py` test_22 深度断言 + 版本 0.9.0；测试仍 39。
- **怎么验证**：
  - `unittest` **39/39 OK**（约 35 秒）；`ast.parse` 全通过；`node --check web/app.js web/home.js`。
  - live #10 `reseed_live10.py` + `audit_platform.py stop/start`：`/api/health` 0.9.0；`/api/info` 24 工具；21 张 FSLI procedures 合计 411（min 17 / max 22；WP-03 21）；artifacts 25；43 WP / 179 programme procedures 不变。
  - 浏览器 workspace：17 视图；打开 WP-03 drawer（21 procedures）显示 P&D / Detailed test 标签与 assertion；无 console error、无横向溢出、无 WP/EX 可见代码、无 CJK。
  - `scan_cjk.py` 零 CJK；`Workpapers.xlsx` 有 Phase / Assertion / P&D / Detailed test；artifacts 扫描无 BOM、无 WP/EX token；4 个方法学 workbook 与 Review Pack §22/§23 仍正确。
- **还差什么 / 风险（诚实列出）**：
  - 覆盖矩阵 §6.2 中 P0 仍未补：抽样/MUS/随机选样工具；ITGC；会计估计；时间预算/排期；独立 Planning/Completion workpapers（独立性声明、非审计服务、planning discussion/fraud scenario、EQCR planning/completion、consultation log、file assembly/re-open、going-concern 预测/敏感性、final analytical review、cash flow workings）。
  - P1 数据/证据缺口仍存在：lease/IBR、无形资产购买协议/估值/敏感性、税表/评税、供应商/借款人确认、库存盘点/NRV、payroll ledger（PBC-20）、审计/非审计费用明细、prepayment 发票/摊销表、A3 关联方 checklist/余额交易/确认。
  - 本轮完成按公开准则与通用审计实践的方法学覆盖盘点并记录未补事项；后续按覆盖矩阵逐项补齐。
- **下一步建议**：先复核覆盖矩阵与 411 步 detailed work 质量；随后按 P0 优先（sampling/MUS 工具、ITGC、会计估计、时间预算、独立 completion 底稿）继续补；不把未完成项写成已完成。

---

## 2026-12-29 · OpenCode · main（v0.10.0：MUS 方法学与确定性抽样工具）

- **改了什么**：
- 新增 `docs/mus-methodology.md`：记录按 ISA 530 设计的平台 MUS 方法学（两层系统选样：J=T/n；U1=ceil(J×R/1e8,2)；amount≥J 进 100% 层；否则 subtotal>nextpick 选中并推进 J；评价为点估计；随机选样与属性抽样计划）。
  - 新增 `app/sampling_tools.py`：纯 Python 实现 `mus_select`（Decimal）、`mus_evaluate`、`random_select`（seeded SHA-256 排名）、`build_sampling_report`；确定性、可复现。
  - `app/service.py`：`get_sampling_tools` 委托 `build_sampling_report`；`get_planning_checklists` 附加 `sampling_tools`。
  - `app/server.py`：`GET /api/engagements/{id}/sampling-tools`（别名 `/sampling`）；`/api/info` 25 工具；版本 0.10.0 / AAF/0.10。
  - `app/mcp_server.py`：`sampling_tools_get`（25 工具）。
  - `app/checklists.py`：S-08 更新为 addressed（历史记录：当时使用固定日期型 seed 与当时结果；v2.8.5 起系统生成并分别持久化，v2.8.6 修复全区间/分域/隔离，见文末 v2.8.6 交班）。
  - `app/exports.py`：`Planning_Checklists.xlsx` 新增 `Sampling Tools` 工作表（6 sheets）。
  - `web/app.js`：Planning 视图新增 sampling 区块（MUS 摘要/选中项/随机选样/方法学 6 步/边界）。
- 文档：新增 ADR 0019；README / AGENTS / docs(product/architecture/audit-methodology) / memory(facts/decisions) / 方法学覆盖清单同步。
  - 测试：test_13 增加 sampling_tools 断言；test_26 更新 S-08/计数并断言 Sampling Tools sheet；test_01/14/HttpApiTests 工具数 25 与 `/sampling-tools`；仍 39 项。
- **怎么验证**：
  - `unittest` 39/39 OK；`ast.parse` 全过；`node --check web/app.js web/home.js`。
  - live #10 reseed + restart（历史 0.10.0 记录：当时固定 seed 的 MUS U1/覆盖率/选中数；v2.8.6 起均随系统 seed 动态变化）。
  - 浏览器 Planning 视图：MUS 卡片 + MJ-2025-001 + 方法学；无 console error、无横向溢出、无 WP/EX token、无 CJK。
  - `Planning_Checklists.xlsx` 6 sheets，含 Sampling Tools 内容；`scan_cjk.py` 零 CJK；无 BOM；artifacts 总扫描仍通过。
- **还差什么 / 风险**：
  - 用户要求“都做啊”（除法域特定本地化外），目前只完成了 MUS/随机选样这一项与 v0.9.0 的 FSLI detailed work；覆盖矩阵 §6.2 其余 P0/P1 仍未做：属性抽样样本量表、materiality 方法学细化细节、ITGC、会计估计、时间预算/排期、独立 Planning/Completion workpapers（独立性/非审计/planning discussion/fraud scenario/EQCR/consultation/file assembly/going-concern/final analytical review/cash flow workings）、合成证据文件（lease/IBR、无形资产、税表、确认、盘点/NRV、payroll ledger、费用明细、prepayment、A3 关联方）。
  - MUS 仅做选样与点估计评价；完整统计上限尚未计算。
- **下一步建议**：继续按覆盖矩阵 §6.2 做剩余 P0/P1，不把未完成写成完成；优先 ITGC、会计估计、时间预算、独立 Planning/Completion workpapers 与合成证据文件。

---

## 2026-12-30 · OpenCode · main（v0.11.0：Supporting workpapers 全 标准文件命名 + ITGC/会计估计/Going Concern 等 + 取消 time budget）

- **改了什么**：
  - 标准文件命名：`app/isa.py` 新增 `financial_year_label`（2025），`workpaper_file_name` 改用 financial year → 43 主底稿全部 `NPIL - <name> 2025`；audit year 仍 2026（year_end+1）。
  - 新增 `app/supporting_workpapers.py`：16 张 supporting workpapers 全部 标准文件命名（统一使用平台标准文件命名）：Independence, conflicts and non-audit services / Planning discussion and fraud scenarios / ITGC / Accounting estimates / Going Concern / Consultation and differences of opinion / File assembly and retention / Final analytical review / Cash flow workings / Lease liabilities and IBR / Related party checklist / Tax reconciliation and compliance / Intangible valuation and ownership；11 addressed / 0 partial / 5 exception。
  - 取消 time budget：S-09 not_applicable（AI-led，用户决定）；新增 `attribute_plan`（二项分布属性抽样计划）。
  - 接入：service `get_supporting_workpapers`；API `/supporting-workpapers`（别名 `/supporting`）；MCP `supporting_workpapers_get`（26 工具）；UI 第 18 视图 Supporting Workpapers（全部 standard 名称）；`Supporting_Workpapers.xlsx`（26 交付物）；Review Pack §24；`overview.stats.supporting_workpapers_total=13`。
  - 清单：A-03/R-06/C-06/R-10/K-07/K-11/K-16/Q-06 addressed；S-09 not_applicable；workpapers 引用使用 supporting 文件名；计数 Planning 24/8/2/1/4/1（gaps 12）、Completion 12/9/4/4/0/3（gaps 20）、合计 36/17/6/5/4/4（gaps 32）。
  - 文档：新增 ADR 0020；README/AGENTS/docs/ memory 同步；版本 0.11.0 / AAF/0.11。
- **怎么验证**：unittest 39/39 OK；ast.parse；node --check；live #10 reseed + restart；API health 0.11.0、info 26 工具、supporting-workpapers 16 (11/0/5，名称全 `NPIL - ... 2025`)、planning 24/8/2/1/4/1、completion 12/9/4/4/0/3、artifacts 26、WP-03 display name `NPIL - Cash and cash equivalents 2025`；浏览器 18 视图 + Supporting Workpapers 视图无内部 token/CJK/console error/overflow；`Supporting_Workpapers.xlsx` 15 sheets；artifacts 扫描干净；scan_cjk 零 CJK；无 BOM。
- **还差什么**：P1 合成证据文件（lease/IBR、无形资产购买协议/估值模型、税表/评税、供应商/借款人确认、库存盘点/NRV、payroll ledger PBC-20 保留 scope limitation、审计/非审计费用明细、prepayment 支持、A3 关联方确认）与 materiality 方法学细化细节；其余 P0 项已补。
- **下一步建议**：继续补 P1 证据文件/剩余工具；不把未完成写成完成。

## 2026-12-30 · OpenCode · main（v0.12.0：Round 4 复核修复 — 租赁/ETR/CJE-04/supporting evidence/气候）

- **改了什么**：
  - P0-1 租赁：`app/statements.py` 新增 `LEASE_IBR/LEASE_PRINCIPAL/lease_liability_schedule/lease_maturity` 与 `lease_disclosure`；Notes 10/12/16 重写（期限至 2037-12-31、IBR 5.4%、利息 35,100、到期分析 810,600）；`synthetic.py` 利息分录拆为银行 9,575/月（114,900）+ 租赁 2,925/月（35,100），总额 150,000 与现金流不变；IFRS 16 / WP-35 / WP-41 / programme / supporting WP 同步；ROU 600,000 未确认/列报仍为 IFRS 16 exception。
  - P0-2 CJE-04：WP-07/WP-33/WP-39 lead 剔除 provisional CJE-04；OPEX audited 4,350,000；PBT 1,301,675；profit 951,675；RE 4,851,675；`4,338,000`/`996,000`/`4,863,675`/`294,600`/`24.7%` 清零。
  - P0-3 ETR：Final analytical / Tax WP / WP-36 / Note 12：draft 21.8%（1,608,275）vs audited 26.9%（1,301,675）；税表 1,750,000。
  - P1 证据链：`synthetic.py` 新增 21 个合成源文件（documents 27 → 48）；`supporting_workpapers.py` 新增 `SUPPORTING_EVIDENCE`（47 条）、`ensure_supporting_evidence`、`_supporting_evidence_rows`、prepared_by/reviewed_by/prepared_at/reviewed_at；`db.py` 新增 `supporting_evidence` 表；`pipeline.py` stage_statements 调用 ensure；`reviewer.py` 来源桶 `Supporting workpapers`；`exports.py` / `docgen.py` / `web/app.js` 显示证据链与签核字段。evidence 88 → 135。
  - C1 气候：`checklists.py` R-01/R-04；supporting WP Materiality & risk 新增 4 问表 + 结论。
  - 日期：regulatory correspondence 2026-04-24；tax return 2026-03-31；notice of assessment 2026-04-20；supporting WP prepared_at 2026-04-24；app 内 `10 January 2026`/`10 Jan 2026` 全部同步。
  - 版本 0.12.0 / AAF/0.12；ADR 0021；README/AGENTS/docs/memory 同步；测试预期更新（88→135、documents 27→48、OPEX 4,350,000 等），仍 **39 项**。
- **怎么验证**：unittest 39/39 OK；ast.parse 全 `.py`；node --check；隔离环境 verify（evidence 135/135 verified，by_source 含 Supporting workpapers 47；aggregate 306,600 / 101,600 / 205,000；fee/P&L 口径；Supporting_Workpapers.xlsx 18 sheets 含 Evidence chain，无内部 token、无 4,338,000/2045/within five years，无 CJK）；live #10 reseed + restart 后 `/api/health` 0.12.0、`/api/info` 26 工具、`/supporting-workpapers` 16 张 evidence_records 47、`/overview` artifacts 26 / documents 48 / evidence 135。
- **还差什么（未做 / 有意保留）**：C 类其余五项（required assurance 映射、requirement-level 披露覆盖、entity-level controls/NOCLAR 独立 pack、service org/专家/内审判断矩阵、逐张签核位扩展仍部分）；气候仅定性 4 问；PBC-20 payroll ledger 有意 scope limitation；K-09 无律师函、A-02/A-04、R-07、Q-07 等 partial；法域特定本地化 N/A；time budget 不做（S-09 N/A）；单一合成客户与硬编码 FSLI 边界不变。
- **下一步建议**：等用户/DeepSeek Round 4 复验；若需要再补 C 类深度项，按 roadmap 单项推进；对外只称 single synthetic engagement demo。

## 2026-12-30 · OpenCode · main（v0.12.1：银行利息时间线修正，ADR 0022）

- **改了什么**：年度贷款本金还款日改为每年 2 January（`app/synthetic.py` 的 `LOAN-REPAY-01` → 2025-01-02；2024 同口径），使 2025 全年未偿本金 = 1,500,000、2024 = 1,800,000；银行利息 2025 = 7.66% × 1,500,000 = 114,900 = 12 × 9,575；2024 = 7.75% × 1,800,000 = 139,500 = 12 × 11,625。`app/statements.py` 加硬校验（不一致 raise）并重写 Note 10；`lender_confirmation.txt` 更新；`fsli.py` WP-35/WP-40、`fsli_procedures.py`、`fsli_detailed.py`、`programme.py`、`supporting_workpapers.py`（external confirmations 证据行）同步；版本 0.12.1；ADR 0022；README/AGENTS/memory/覆盖矩阵/tasks 更新。
- **没改**：财务费用 150,000（银行 114,900 + 租赁 35,100）、PBT 1,301,675、profit 951,675、RE 4,851,675、ETR 21.8%/26.9%、aggregate 306,600、cash 2,335,000、bank 2,285,000、lease 600,000、ROU 600,000（IFRS 16 exception）、PBC-20 scope limitation、C 类其余 roadmap。
- **怎么验证**：unittest 39/39 OK；ast.parse；node --check；live #10 reseed + restart：`/api/health` 0.12.1、`/api/info` 26 工具、`/overview` artifacts 26 / documents 48 / evidence 135（135/135）/ aggregate 306,600、`/supporting-workpapers` 16（11/0/5）evidence 47；bank statement 1-02 行 LOAN-REPAY-01 300,000；Notes 10/16 与 lender confirmation 日期/金额一致；artifacts 无 CJK、无 15 Dec 2025 / 4,338,000 / 2045 / 内部短编号。
- **下一步**：可再次复核；对外口径仍为 single synthetic engagement demo。

## 2026-12-30 · OpenCode · main（v0.13.0：真实数据 Phase 1 影子审计分析，ADR 0023）

- **改了什么**：新增 `app/real_analytics.py`；`entry.py` 增加 `entry_analytics` 表、`_analyze_table` 改进（GL 识别/TB 跳过 total 行/GL 非 TB 平衡 blocking/supporting warning）、`home_summary` real 项 analytics 状态；`server.py` 新增 `GET/POST /api/entry/engagements/{id}/analytics`、`GET .../analytics.xlsx`；`web/home.js` `[REAL]` 卡片 + 抽屉显示分析 + 下载 + 文案；版本 0.13.0 / `AAF/0.13`；ADR 0023；README/AGENTS/docs/ memory/覆盖矩阵/tasks 更新。
- **怎么验证**：unittest 39/39 OK（`test_07` 增加 TB-only 分析与 TB+GL 真实分析：materiality 2,000/1,500/100、6 journals / 4 manual / 1 unbalanced、flagged 4 High、MUS 3 selected、9 candidates、settings override、400 校验、xlsx 10 sheets、home analytics_ready）；`ast.parse` 全 `.py`、`node --check web/home.js web/app.js`；live #10 仍 0.13.0 health、artifacts 26、evidence 135。
- **没改/边界**：合成 Northstar pipeline、43 WP / 179 procedures / 26 artifacts / 135 evidence 不变；真实分析不是审计意见/底稿/签字；MA 与其他 supporting docs 仅登记与文本抽取（不转报表/附注）；xlsx 首 sheet / 20,000 行 / 无 OCR；M5 仅 Phase 1，后续阶段（真实数据驱动的 FSLI、报表、PBC、controls、报告）未做。
- **下一步**：用真实/样例 TB + GL 走一遍入口向导（v0.13.0），检查 analytics 抽屉与 `Real_Data_Analytics.xlsx`；后续按阶段扩展 MA 解析与真实数据底稿。

## 2026-12-30 · OpenCode · main（v0.14.0：真实数据 Phase 2–5 完成，ADR 0024）

- **改了什么**：`app/real_analytics.py` engine_version 2 新增 `_build_statements`、`_build_workpapers`、`_build_risks`、`_build_data_requests`、`_build_review`、`memo_docx`；`_sheets` 扩为 15 sheets；结果加 `statements/workpapers/risks/data_requests/review/engine_version`；markers `workpapers_generated: true` + scope。`app/server.py` 新增 `/memo.docx`、`/analytics.json`、`/real` 静态路由。新增 `web/real.html`、`web/real.js`、`web/real.css`（真实分析工作台 8 tabs + 重算面板）；`home.js` `[REAL]` Open → `/real?id=`；版本 0.14.0 / `AAF/0.14`；ADR 0024；README/AGENTS/docs/memory/tasks/覆盖矩阵更新。
- **怎么验证**：unittest 39/39 OK（test_07 扩展：statements 250,000/110,000/140,000 + P&L 200,000/75,000/70,000；19 workpapers；6 risks；15 data requests；review 6/8；15-sheet workbook；memo docx NOT SIGNED；`/real` 页面 200）；`ast.parse`、`node --check web/real.js web/home.js`；隔离 + live HTTP smoke（上传→commit→analytics→xlsx/memo→/real）后清理 live 测试数据。
- **没改/边界**：合成 Northstar pipeline 与 #10 不变；真实数据仍不是审计意见/法定档案/不签字；MA/PDF/DOCX 只登记+文本抽取；无 CF/附注/比较列/合并/OCR；workpapers 为分析性底稿。
- **下一步**：用户用真实 TB/GL 走 `/real` 工作台验收；后续可选：MA 解析为报表/附注、比较列、现金流量表、真实数据底稿深化、OCR。

## 2026-12-30 · OpenCode · main（v0.15.0：真实数据自动化增强，ADR 0025）

- **改了什么**：`app/entry.py`：`_xlsx_all_sheets`（全 sheet 读取）/`_xlsx_rows`（sheet 名 + 表头打分选主表，TB 优先）；上传 meta `sheet_tables` / `sheet_datasets`；`_analyze_table` 新增 `management_accounts`；validate 按整本工作簿判断 TB/GL、提示 `N worksheets read — ...`、更新 supporting/已识别数据集 warnings；模板包新增 `Management_accounts_template.csv`、`Bank_statement_template.csv`、`Inventory_listing_template.csv`。`app/real_analytics.py`：`ENGINE_VERSION = 3`；`_detect_dataset(..., sheet="")` + `_load_uploads` 多表；`_parse_tb` prior 列 / 先期 TB；`_statement_core` + `_build_cash_flow` + 新 `_build_statements`（比较期 + 间接法 CF + 7 项 checks）；`_parse_management_accounts`、`_analyze_supporting_datasets`、`_map_evidence`；`_build_workpapers` 证据映射、`_build_risks` 两条新风险、`_build_review` 10 checks；candidates 追加 `MA-TB` / `SUP`；summary/result 新字段；`_sheets` 19 sheets；`memo_docx` 新段落。`web/real.js`（Prior year 列、CF / MA / supporting 面板、新 chips、Mapped evidence、Mapped FS groups）；`home.js` / `home.html` 文案。版本 0.15.0 / `AAF/0.15`；ADR 0025；README/AGENTS/docs（architecture / product / coverage matrix）/memory/tasks 更新。
- **怎么验证**：unittest 39/39 OK（test_07：Real Analytics Ltd + prior TB / MA / AR / bank → comparative 180,000/66,000/62,000、prior 资产 175,000 / 负债 105,000 / 权益 70,000、CF 77,000/−20,000/−2,000 = 55,000 diff 0、MA 20/20 agree、supporting 2/2 agree、evidence 2/15、requests 6、review 7/10、19 sheets、memo 新段落；Variance Pack → MA-TB/SUP High candidates、两条新风险、supporting check False、single-period 6 checks；Workbook Pack 单 xlsx 7 sheets → 全流程一致且 validate 不误报）；`ast.parse`、`node --check web/real.js web/home.js web/app.js`；live 冒烟（上传多文件 → commit → analytics → comparative/CF/MA/supporting → 下载 xlsx/memo/json → `/real` 200）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0；CJK/BOM 扫描零命中。
- **没改/边界**：合成 Northstar pipeline 与 #10 口径/产物不变；真实数据仍不是审计意见 / 法定审计档案 / 不签字；MA 仅 line-item + amount 表；CF 为间接法推导（未识别处置/合并/非现金/外币）；证据映射为关键词匹配；无附注/合并/多币种/XBRL/OCR。
- **下一步**：用户用真实多 sheet 工作簿 / MA / 银行流水 / AR ageing 走 `/real` 工作台验收；后续可选：AP ageing / 函证匹配 / 税表调节 / 附注结构 / OCR。

## 2026-12-30 · OpenCode · main（v0.16.0：真实数据自动化第二批，ADR 0026）

- **改了什么**：`app/real_analytics.py` ENGINE_VERSION 4：PPE 登记簿进 CF（`_ppe_rollforward`、`_build_cash_flow(..., ppe=None)`、`statements.cost_basis / ppe_rollforward / ppe_cash_flow`、`cash_flow.ppe`、PPE `components` 分项）；MA 多列（`_ma_col_role`、`_tb_map_from`、`_parse_management_accounts` 重写、`prior_comparisons`、前期 `MA-TB` candidates、summary/review 新字段）；证据内容关键词匹配（`_EVIDENCE_CONTENT`、`_excerpt`、`_map_evidence → (mapping, hits)`、documents `text_excerpt / content_hits / mapping_basis`、workpapers `evidence_content_hits`、evidence_coverage/summary 新计数）；`_sheets` 19 sheets 内容扩充（Documents / Cash Flow / Management Accounts / Summary / Boundary）；`memo_docx` 增 `Cash flow PP&E:` 与 `Evidence content matching:`。`web/real.js`：CF PP&E 行、MA Period + Columns detected、Workpapers Content matches、Files Mapping basis / Content keyword hits、Overview chip 副标题。版本 0.16.0 / `AAF/0.16`；ADR 0026；README/AGENTS/docs（architecture / product / coverage matrix）/memory/tasks 更新。
- **怎么验证**：unittest 39/39 OK（test_07：Board minutes 内容命中 → mapped 4/15、content 3、hits 3；Multi Column Ltd 4 列 MA → 当期 10/10、前期 9/10、−1,000 Medium 前期 candidate、`_sheets` 断言；Workbook Pack 8 sheets（+PPE_Register）→ additions 20,000、proceeds 0、disposals None、cost/accum/NBV agree、CF 55,000 diff 0、supporting 3/3、mapped 3、requests 6 含 PBC-R07；单元 disposal proceeds 行 / 净额列示 / roll-forward 推断 disposals 2,000）；`ast.parse`、`node --check web/real.js web/home.js web/app.js`；CJK/BOM 扫描零命中；live 冒烟（8-sheet xlsx 上传 → commit → analytics → xlsx/memo/json → `/real` 200）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
- **没改/边界**：合成 Northstar pipeline 与 #10 口径/产物不变；真实数据仍不是审计意见 / 法定审计档案 / 不签字；内容匹配是关键词 + 摘录（非语义、无 OCR、前 20,000 字符）；MA 仍 line-item + 金额列；PPE 登记簿无 proceeds 列时处置视为 0 proceeds，处置损益 / 合并 / 非现金 / 外币影响未识别时留在 difference 行；无附注 / 合并 / 多币种 / 法域本地化 / XBRL / 函证回函解析。
- **下一步**：把剩余难项按需推进——（4）函证回函解析匹配（客户名 + 金额 + 差异 → `CONF` candidates）、（5）有限自动附注草稿（股本 / 借款 / PPE 变动 / 租赁 / 所得税调节，标明 draft from uploaded data）；更远的合并 / 外币 / OCR / XBRL / 法域本地化需先确定输入格式与边界。

## 2026-12-30 · OpenCode · main（v0.17.0：函证回函匹配 + 有限附注草稿，ADR 0027）

- **改了什么**：`app/entry.py`：`DATASET_LABELS["confirmation"] = "External confirmation replies"`；`_analyze_table` confirmation 识别（文件名 confirmation / confirm_reply，优先于 ar_aging / bank_statement；表头 `confirm` + amount / balance / response / status 等）；validate recognised 列表；模板包 `Confirmation_replies_template.csv`。`app/real_analytics.py` ENGINE_VERSION 5：`_confirmation_type` + `_parse_confirmation_replies`（AR ageing 客户 lookup、bank statement 期末余额、TB caption、book 列；Agrees / Difference / Exception / No reply / Unmatched / Information only；`confirmations` 输出含 documents 提示）；candidates 追加 `CONF`；`_build_risks` 新增 External confirmation differences / External confirmations without a reply；`_build_review` 有回函时第 11 项 check + next_steps + summary line；`_map_evidence` confirmation 表按类型映射 FS 组；`_build_notes`（N-01 Basis + 非零 caption 附注 13–14 条；PPE 变动含登记簿；应收 / 现金 / 存货 detail；派生 ETR；全部 Draft；`comparative.cost_basis`）；`_sheets` 21 sheets（+ Confirmations、Draft Notes）；`memo_docx` 增加 External confirmations + flagged replies 表与 5b Draft notes 段。`web/real.js`：Statements tab 增加 External confirmations 与 Draft notes 面板；Overview 增加 Draft notes / Confirmations chips。版本 0.17.0 / `AAF/0.17`；ADR 0027；README/AGENTS/docs（architecture / product / coverage matrix）/memory/tasks 更新。
- **怎么验证**：unittest 39/39 OK（test_07：Ledger & Confirmation Ltd → confirmation dataset、total 4 / agrees 2 / differences 1 / no_reply 1、Helios −500 line 3、Bank agrees to closing 120,000、CONF Medium candidate、两条风险、review 11 checks detail、next_steps、summary line、证据映射（回函→Receivables、银行确认函→Cash）、应收底稿 evidence_files；13 条 notes（标题顺序、PPE lines、AR ageing + 回函 detail、Cash detail、Tax 6.7%/6.1%、status Draft）、21 sheets、`_sheets` Confirmations / Draft Notes、memo External confirmations / Confirmation difference / 5b. Draft notes / N-01 / N-13 / ETR；Workbook Pack notes 13 条 + PPE 注包含 Additions 20,000 / Depreciation charge 10,000 / NBV per register 80,000 agrees）；`ast.parse`、`node --check web/real.js web/home.js web/app.js`；CJK/BOM 扫描零命中；live 冒烟（TB + prior TB + AR ageing + bank statement + AR 回函 CSV + 银行确认函文本 → commit → analytics → xlsx 21 sheets / memo / json → `/real` 200）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
- **没改/边界**：合成 Northstar pipeline 与 #10 口径/产物不变；真实数据仍不是审计意见 / 法定审计档案 / 不签字；回函仅解析表格汇总（PDF/DOCX/TXT 只文本抽取、不解析自由文本金额）；No reply 不使回函一致 check 失败但进 next steps 与风险；附注为有限草稿（非完整 IFRS 披露集：无会计政策 / 判断与估计 / 分部 / 关联方 / 金融工具风险 / 租赁到期 / 递延税 / 或有事项 / 期后事项等）；仍无合并 / 多币种 / 法域本地化 / XBRL / OCR / 语义证据理解。
- **下一步**：用户用真实（表格形式）回函汇总走 `/real` 验收；更远的合并 / 外币 / OCR / XBRL / 法域本地化需先确定新的输入格式与边界（不建议在现有约束下硬做）；可选的轻量增强：AP ageing 数据集对比、函证控制清单（发出 / 回复 / 替代程序状态）、附注里补充更多可推导披露。

## 2026-12-30 · OpenCode · main（v0.18.0：AP ageing + 函证控制 / 替代程序 + 数据充分性指标 + 客户请求函 + 附注扩充，ADR 0028）

- **改了什么**：`app/entry.py`：`DATASET_LABELS["ap_aging"]`；`_analyze_table` ap_aging（排在 ar_aging 之前）；validate recognised；模板 `AP_ageing_template.csv`；`Confirmation_replies_template.csv` 更新。`app/real_analytics.py` ENGINE_VERSION 6：AP ageing 数据集（`_detect_dataset` / `_analyze_supporting_datasets` / `_parse_confirmation_replies` AP lookup / `_map_evidence` / PBC-R06 / `_build_data_requests` other_structured）；`_parse_confirmation_replies` 控制列（sent_date / due_date / reply_date / days_to_reply / replied_late / method / alternative_procedures）、`Alternative procedures` 状态、`confirmations.control`；risks / review next_steps / check detail / summary line 处理 alternative；`_build_sufficiency`（level / significant / moderate / minor / limitations / required·recommended 收到数 / open_required·open_recommended / isa705_hint / note）→ result `sufficiency`、summary `sufficiency_*`、`Sufficiency` sheet（22 sheets）、memo §8；`_build_notes` 新增 Retained earnings / Operating expenses / Cash 注 CF 行 / 回函摘要按 AR/AP（`conf_summary`）；`request_letter_docx`；`server.py` 新增 `GET /api/entry/engagements/(\d+)/request-letter.docx`。`web/real.js`：Data Requests tab Data sufficiency 面板 + request letter 按钮；External confirmations 面板 Sent / Replied / Late / Alternative procedures 列 + Control 行；Overview Data sufficiency chip。版本 0.18.0 / `AAF/0.18`；ADR 0028；README/AGENTS/docs（architecture / product / coverage matrix）/memory/tasks 更新。
- **怎么验证**：unittest 39/39 OK（test_07：Ledger 场景 → notes 15 条（N-04 Retained earnings 20,000 / 70,000 / 0 / 90,000；N-13 Operating expenses；Cash 注 CFO 77,000 / CFI −20,000 / CFF −2,000 / net 55,000；Receivables detail AR 回函 1 agree / 1 diff / 1 no reply；N-15 ETR）、sufficiency Limitations noted 0/3/2、required 1/2、recommended 2/13、isa705_hint；request-letter 200 含 PBC-R02/R03、General ledger、Limitations noted、not been sent to anyone、无 SIGNED BY；22 sheets（Sufficiency 在 Review & Report 后）；Confirmations 17 列 + Control 行；memo 含 N-04 / N-15 / Data sufficiency (shadow indicator): Limitations noted / client request letter；Workbook Pack → notes 15 条、sufficiency 0/2/1、required 2/2、recommended 4/13；新 AP & Control 场景 → AP ageing dataset、confirmations total 3 / agree 1 / diff 1 / alternative 1 / no_reply 0、control {sent 3, reply 2, due 3, late 1, alt 1, no_reply_outstanding 0}、Alpha Agrees 13 天不逾期、Beta Difference −1,000 25 天逾期、Gamma Alternative procedures、SUP + CONF Medium、无 without-a-reply 风险、review 11（conf False detail 1 of 3 ... 1 alternative procedure(s).；support False 0/1）、notes 14 条、data requests {PBC-R01, PBC-R06}、sufficiency 0/4/2、required 1/2、recommended 1/13、request-letter 含 PBC-R02/R03/R15 与未发送声明）；`ast.parse`、`node --check web/real.js web/home.js web/app.js`；CJK/BOM 扫描零命中；live 冒烟（含 AP ageing / 控制列 / request-letter / sufficiency / 22 sheets）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
- **没改/边界**：合成 Northstar pipeline 与 #10 口径/产物不变；真实数据仍不是审计意见 / 法定审计档案 / 不签字；平台不发送邮件、不联系客户（请求函只是本地 DOCX 草稿，只反映已上传 / 已识别）；数据充分性只是 shadow 检查 + ISA 705 提示，不是 scope limitation 结论，真实数据路径不出具任何意见（包括 disclaimer）；回函控制列依赖上传表格中的日期 / 替代程序文字（自由文本不解析）；AP ageing 仅合计对比 TB 与按供应商匹配回函（不做账龄 / 截止 / 完整性测试）；附注有限；仍无合并 / 多币种 / 法域本地化 / XBRL / OCR / 语义证据理解。
- **下一步**：用户用真实数据（含 AP ageing / 带控制列的回函表）走 `/real` 验收并把 request letter 作为给客户的清单草稿；若要更接近"完整审计"，下一步可按需扩展：把 request letter 做成可编辑模板（联系人 / 截止日期字段）或生成纯文本邮件版；对 synthetic demo 的 PBC 台展示请求函样例；合并 / 外币 / OCR / XBRL / 法域本地化仍需先确定新输入格式与边界。

## 2026-12-30 · OpenCode · main（v0.19.0：多主体合并 FX/NCI/抵销 + XBRL 草稿实例，ADR 0029）

- **改了什么**：`app/entry.py`：`DATASET_LABELS` 加 `group_structure` / `fx_rates` / `eliminations`；`_analyze_table` 文件名 + 表头形状识别；validate 文案；模板 `Group_structure_template.csv`、`FX_rates_template.csv`、`Consolidation_eliminations_template.csv`。`app/real_analytics.py` ENGINE_VERSION 7：`_norm_name` / `_entity_name` / `_parse_group_structure` / `_parse_fx_rates` / `_parse_eliminations` / `_translate_accounts` / `_build_consolidation`；compute `entity_tbs`、`consolidation`、N-15 合并附注、`_build_sufficiency(..., consolidation=)`、`xbrl = _xbrl_info(...)`；summary `consolidation_available / group_entities / nci_total / nci_profit_share / fx_cta_total / eliminations_balanced / xbrl_available / xbrl_facts`；result `consolidation`、`xbrl`；`_xbrl_pl_facts` / `_xbrl_sfp_facts` / `_xbrl_info` / `xbrl_instance`；`_sheets` 23 sheets（+ Consolidation，Comparative 之后）；memo §5 Group consolidation 段 + Draft XBRL 段。`app/server.py`：`GET /api/entry/engagements/(\d+)/instance\.xbrl`（`Draft_IFRS_Instance.xbrl`）。`web/real.js`：顶部 Request letter (.docx) 与 Draft XBRL (.xbrl) 按钮；Statements tab Group consolidation 面板；Overview Group consolidation chip。版本 0.19.0 / `AAF/0.19`；ADR 0029；README/AGENTS/docs（architecture / product / coverage matrix）/memory/tasks 更新。
- **怎么验证**：unittest 39/39 OK（test_07：Group Ltd（TB parent + EUR sub + Ownership 80% + FX EUR 1.10/1.08 + eliminations 10,000）→ consolidated revenue 254,000 / GP 204,000 / opex 92,400 / operating 101,600 / PBT 96,600 / tax 7,160 / profit 89,440 / NCI profit 3,888 / owners 85,552 / assets 323,600 / liabilities 100,000 / equity 223,600 / owners 206,880 / NCI 16,720 / CTA 360 / 6 checks 全过；Subsidiary A 实体行；notes 15 条 N-15；23 sheets；memo 段落；instance.xbrl 200 / XML 解析 / Revenue 200000.00 c-cur-dur u-USD −2 / Assets 250000.00 c-cur-ins / Equity 140000.00 / ProfitLoss 70000.00 / 22 facts / 2 contexts / 1 unit；FX Missing Ltd → missing ["EUR"]、cta 0、warnings、Moderate Foreign exchange translation、profit 88,000；单实体回归）；`ast.parse`、`node --check web/real.js web/home.js web/app.js`；CJK/BOM 扫描零命中；live 冒烟（Group 场景 + instance.xbrl + memo + xlsx）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
- **没改/边界**：合成 Northstar pipeline 与 #10 口径/产物不变；真实数据仍不是审计意见 / 法定审计档案 / 不签字；合并仅 shadow-review schedule（直接持股；无商誉 / 公允价值 / 分步收购 / 递延税 / 额外内部利润抵销 / 合并现金流量表；权益按 closing rate；抵销依赖上传表）；XBRL 为有限核心元素草稿（不验证、无附注 tagging、不报送）；OCR 不做（第三方引擎，与无额外依赖冲突）；法域本地化不做（需先选定法域，保持法域中立）。
- **下一步**：用户可用多实体 + Ownership + FX + eliminations 走 `/real` 验收合并；如需 OCR，可确认是否接受安装本地 Tesseract 作为可选适配器（默认关闭）；如需法域本地化，请指定一个法域（如 MFRS / SFRS(I) / UK-adopted IFRS / HKFRS）并确认范围（披露、税务、格式）。

## 2026-12-30 · OpenCode · main（v0.20.0：内容级分类 + 规范化 / 单位识别 + 文档事实 + 调整分录 / pro forma + 比率，ADR 0030）

- **改了什么**：`app/entry.py`：`_num` 升级（货币符号 / 代码、k/m/b、nil/n/a、括号负数）；`_analyze_table` preamble 表头修正；`DATASET_LABELS["adjustments"]`；adjustments 文件名识别 + validate warning；supporting warning 文案；模板 `Adjusting_journals_template.csv`。`app/real_analytics.py` ENGINE_VERSION 8：`_normalize_table`（preamble / 空行列 / 补齐）、`_table_scale`（TB '000 / millions）、`_classify_dataset`（score / confidence / margin / reasons / candidates；`_detect_dataset` 包装）、`_load_uploads` 规范化 + 分类（表条目 classification / header_row / pre_rows_text；all_tables 透传）、`_parse_tb` scale / header_row、`_extract_document_facts`、`_parse_adjustments` / `_apply_adjustments`、`_compute_ratios` / `_ratios_block`；compute documents classification + doc facts + low-confidence warnings + assumptions（scale / header row）+ ratios + adjustments + sufficiency 参数；summary `document_facts_count / adjustments_* / adjusted_profit / profit_impact / ratios_available`；result `document_facts / adjustments / ratios`；`_sheets` 26 sheets（+ Document Facts / Adjusting Journals / Ratio Analysis；Documents 三列；Summary 新行）；memo §5 pro forma / document facts / ratio 段。`web/real.js`：Statements tab Ratio analysis + Adjusting journals & pro forma 面板；Files tab Document facts 面板；Overview Document facts / Adjustments chips。版本 0.20.0 / `AAF/0.20`；ADR 0030；README/AGENTS/docs（architecture / product / coverage matrix）/memory/tasks 更新。
- **怎么验证**：unittest 39/39 OK（test_07：Maximum Pack Ltd（preamble + '000 TB → scale 1000 / header_row 2 / revenue 200,000 / balanced 400,000；book1/2/3 通用文件名 → ar_aging / management_accounts / general_ledger（Medium-High / High / Medium-High）；AR Agrees、MA 9/9 agree；Invoice → 3 facts（Total amount due 12,500.00 USD、Interest 7.5%、INV-2041）；12 比率精确值；adjustments 3 journals 6 entries balanced → profit 70,000 → 64,500（impact −5,500）、9 changes、adjusted SFP 248,500 / 114,000 / 134,500、checks passed；summary、26 sheets、memo 三段）；Unbalanced Adj Ltd（balanced False、1 journal / 2 entries 1000 vs 900、profit 69,000、SFP 250,000 / 110,900 / 139,000 unbalanced、checks 2 Failed、sufficiency Moderate Adjusting journals）；旧场景 sheet 数 26、其余通过）；`ast.parse`、`node --check web/real.js web/home.js web/app.js`；CJK/BOM 扫描零命中；live 冒烟（通用文件名 + preamble TB + invoice + adjusting journals → classification / facts / adjustments / ratios / 26 sheets）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
- **没改/边界**：合成 Northstar pipeline 与 #10 口径/产物不变；真实数据仍不是审计意见 / 法定审计档案 / 不签字；分类是启发式评分（非语义理解）；仅 preamble + 单行表头；单位缩放仅 TB 且依赖明确字样；文档事实是正则线索（无 OCR / 无语义模型，需人工核对）；调整分录依赖用户上传（不自动判定错报、不生成金额、无税务影响、不审批）；比率使用期末余额；仍无 OCR / 法域本地化 / 完整附注 / 合并现金流量表 / XBRL 验证。
- **下一步**：用户可用真实"乱名 / 带标题 / 千元单位"文件 + 发票 / 合同文本 + 调整分录表走 `/real` 验收；想再往上到语义级抽取，需确认允许本机 OCR（Tesseract）或本地小模型适配器；法域本地化需先选定法域。

## 2026-12-30 · OpenCode · main（v0.21.0：分析性复核 + 抽样凭证匹配 + 工资附注 + ISA 阶段顺序，ADR 0031）

- **改了什么**：`app/isa.py` `PHASES` 顺序 → acceptance, planning, risk, fieldwork, reporting, quality, completion（Completion 在 Reporting / Quality Review 之后）；`app/programme.py` `phase_order` 同步；`web/app.js` 三处阶段顺序文案与 README 两处同步。`app/real_analytics.py` ENGINE_VERSION 9：`_analytical_review`（波动分析 22 行；flagged = |change| ≥ PM 且（prior 0 或 |%| ≥ 15%）；exceptions / flagged_captions / threshold / note；result `analytical_review`；summary `analytical_review_available / analytical_review_exceptions`；不进 candidates）；`_match_sample_support`（selected 每项 amount ±0.01 或 identifier 出现在 id+description → support_matches / supported；sampling.vouched / vouch_gap / vouching_note；summary `sampling_vouched / sampling_vouch_gap`）；`_build_notes` payroll 附注 `Employee benefits (payroll register)`（N-16，比较期场景）；`_sheets` 27 sheets（+ Analytical Review；Sampling Vouched 行 + Support matched 列；Summary 新行）；memo §5 Analytical review 与 Sample vouching 段。`web/real.js` Statements Analytical review 面板、sampling Support matched 列 + Vouched/gap 行、Overview Analytical review chip。版本 0.21.0 / `AAF/0.21`；ADR 0031；README/AGENTS/docs（architecture / product / coverage matrix）/memory/tasks 更新。
- **怎么验证**：unittest 39/39 OK（test_07：Vouch & Fluctuation Ltd → analytical 22 rows / 8 flagged = D&A、Inventories、Receivables、Cash、Total assets、Accruals、Retained earnings、Total equity；threshold {1500.0, 15.0}；Revenue 11.11% 不 flag；Finance −16.67% 但 −1,000 低于 PM 不 flag；Receivables 20% flagged；RE prior −42,000 change 62,000 147.62 flagged；sampling selected 3 → JV-1003 匹配 Invoice_2041.txt（Total amount due 12,500）vouched 1 / gap 2，JV-1001/2 unsupported；payroll dataset、supporting 150,000 Information only、notes 16 条 N-16、Operating expenses detail 含 Payroll register total 150,000.00；27 sheets（Analytical Review 行断言；Sampling Vouched 行、Support matched 列、JV-1003 行、JV-1001 "No supporting document matched"）；memo Analytical review（22 / 8 + 列表）、Sample vouching（1 of 3 / 2）、N-16；旧场景 sheet 数 27；methodology/programme 末三阶段断言）；`ast.parse`、`node --check web/real.js web/home.js web/app.js`；CJK/BOM 扫描零命中；live 冒烟（Vouch & Fluctuation 场景 + methodology phases 顺序）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
- **没改/边界**：合成 Northstar pipeline 口径 / 43 WP / 179 procedures / 26 artifacts / 135 evidence 不变；阶段顺序只改显示；真实数据仍不是审计意见 / 法定审计档案 / 不签字；波动筛选非错报、不建模预期；凭证匹配 lead 非 occurrence 证据（无 OCR / 语义）；工资附注 information only；仍无 OCR / 法域本地化 / 完整附注 / 合并现金流量表 / XBRL 验证。
- **下一步**：用户可在 `/workspace` 的 ISA Methodology 查看新阶段顺序（Completion 在 Reporting 与 Quality Review 下方）；真实数据可用带比较期 + 发票文本 + payroll register 的包走 `/real` 验收分析性复核与 vouching。

## 2026-12-30 · OpenCode · main（v0.22.0：本机可选 AI 适配器（Tesseract OCR + Ollama 小模型建议）+ XBRL 本地结构校验，ADR 0032）

- **用户授权**：本机安装 OCR / 本地小模型适配器；法域本地化暂不做；继续边际项。
- **改了什么**：新增 `app/local_ai.py`（opt-in：`data/local_ai.json` 忽略 + env 覆盖；Tesseract OCR 扫描 PDF（PyMuPDF 渲染 ≤8 页 150 dpi）与图片；Ollama loopback `llm_suggest` 返回 `{document_type, summary, key_fields}`；`status` / `save_config`；`ast` CLI 不变但 `audit_platform.py` 增 `local-ai status|enable|disable|enable-ocr|disable-ocr|enable-llm [model]|disable-llm|model <name>`；`server.py` 增 `GET /api/local-ai/status`）。`entry.py`：`EVIDENCE_EXTS` 加图片；PDF / 图片 OCR 状态与 meta；validate OCR / LLM warnings；`meta.llm_suggestion`。`real_analytics.py`：`_xbrl_validation` 13 项（`xbrl.validation`、summary 4 字段、Summary sheet 行、memo 段）；ENGINE_VERSION 10；documents 加 `ocr / ocr_engine / llm_suggestion`；`web/real.js` Files tab `Local AI (assistive)` 列 + Overview XBRL chip。版本 0.22.0 / `AAF/0.22`；ADR 0032；README/AGENTS/docs/memory/tasks 更新。本机安装：Tesseract 5.4.0、Ollama 0.40.26 + qwen2.5:1.5b（本机配置）与 qwen2.5:0.5b（备用）；`data/local_ai.json` 本机启用。
- **怎么验证**：unittest 39/39 OK（测试顶部强制 `AAF_LOCAL_AI_OCR=0` / `AAF_LOCAL_AI_LLM=0`；test_07 v0.22 段：Vouch & Fluctuation XBRL 13/13、ok、standard / note / balance detail；`/api/local-ai/status` 结构；禁用路径纯图片 PDF → Evidence only + meta ocr False + warning；启用路径真实 Tesseract + LLM 桩 → 扫描 PDF 与 PNG `Text extracted`、meta ocr True、tesseract / pages 1、excerpt 含 INV-2041 / 12,500；validate 2 个 warning；两 evidence `llm_suggestion` 精确值；commit → documents ocr / llm 字段；OCR 文本 → document_facts 12500.0 → sampling JV-1003 匹配 `Scanned_Invoice_INV-2041.pdf`、vouched 1 / gap 2；engine_version 10；memo `local structural checks 13/13 passed`；缺 PyMuPDF / Tesseract 条件跳过）。手测：本机 OCR 154 字符（INV-9001 / USD 12,500.00 / 7.5%）；改进 prompt 后 0.5b 约 4.5s / 1.5b 热约 7.6s（冷约 25s）JSON 建议可用，本机配置 qwen2.5:1.5b；live 冒烟 OCR 121 字符 + 1.5b 成功（facts 12,500 → JV-1003 匹配扫描发票）。`node --check`、`ast.parse`、CJK/BOM 扫描零命中；live 冒烟（本地 OCR 扫描发票 + LLM 建议 + XBRL 校验）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
- **没改/边界**：合成 Northstar pipeline 与 #10 口径不变；法域本地化按用户要求暂不做；OCR / LLM 默认关闭、仅本机、无云端；OCR 文本为机器识别需复核，LLM 建议仅 assistive 非证据、不进 facts/候选/结论；XBRL 校验非 taxonomy / 计算链接库 / 维度 / 附注 / 报送验证；仍无完整附注 / 合并现金流量表 / 多行合并表头 / 语义级凭证理解。
- **下一步**：用户可在 `/real` 上传扫描 PDF / 图片发票观察 OCR 文本、document facts 与抽样凭证匹配及 Files 的 Local AI 列；`python audit_platform.py local-ai status|disable` 控制适配器；若要跨到法域本地化，告知所选法域与范围；若要更强语义抽取，可换更大本地模型（`python audit_platform.py local-ai model <name>`）或需要用户确认其他本机组件。

## 2026-12-30 · OpenCode · main（v0.23.0：平台内置/自管理本地模型服务，ADR 0033）

- **用户问题**："Ollama 运行是什么，不能让他内置进无人审计师事务所系统里面吗"。
- **改了什么**：`app/local_ai.py` 增 `ollama_path()`、`_pid_alive()`、`managed_llm_pid()`、`ensure_llm_server()`（`/api/tags` 探测 → 复用；LLM 启用 + loopback 时 `Popen([ollama,"serve"], DETACHED_PROCESS, ...)` 并轮询 ≤25s，pid 写 `data/.ollama.pid`；未启用 / 非 loopback / 未安装返回说明不抛异常）、`stop_llm_server()`（只杀平台自启 pid，外部 Ollama 不杀）、`llm_status` 增 `ollama_installed / ollama_path / managed_by_platform / pid`、`status` 增 `service_management`、`llm_generate` 不可达时先 ensure 再请求。`audit_platform.py`：`start()` 健康后 `_ensure_local_llm()`；`stop()` 调用 `_stop_local_llm()`；`status()` 打印 Local OCR / Local LLM 行；`local-ai start-llm-service | stop-llm-service`。`.gitignore` 增 `data/.ollama.pid`。版本 0.23.0 / `AAF/0.23`（app/__init__ / service / server / mcp_server / tests）；ADR 0033；README §4.1.11 + 版本条目；AGENTS §20；docs（architecture / product / coverage matrix）；memory（facts / decisions）；tasks（current / handoff）。
- **怎么验证**：unittest 39/39（test_07 `/api/local-ai/status` 断言 `managed_by_platform`、`service_management`、note 含 "auto-starts"）。手测：杀光 Ollama → `python audit_platform.py start` 输出 `Local LLM service started by the platform (ollama serve, loopback only)`，`/api/local-ai/status` reachable / available / managed_by_platform / pid 均 True；`python audit_platform.py stop` 输出 `Platform-started local LLM service stopped.` 后 `/api/tags` 不可达；再次 `start`（冷启动）→ live 冒烟 OCR 121 字符 → facts 12,500 → JV-1003 匹配扫描发票（vouched 1 / gap 2）；qwen2.5:1.5b summary / key_fields 正常；XBRL 13/13；27 sheets；memo；清理后 #10 仍 43 WP / 135 evidence / demo 1 / real 0。`node --check`、`ast.parse`、CJK/BOM 扫描通过。
- **内置 OCR 运行时**：`local_ai.BUNDLED_OCR_DIR = ROOT/runtime/tesseract`（`runtime/` 已加入 `.gitignore`）；`bundle_ocr()`（CLI `local-ai bundle-ocr`）复制 tesseract.exe + 同目录 DLL + `tessdata/eng.traineddata` / `osd.traineddata` + configs/tessconfigs → 本机 86 files / 173.7 MB；`tesseract_path()` 优先 env `AAF_TESSERACT_PATH` → 内置副本 → `shutil.which` → 系统候选；`status()["ocr"]` 增 `bundled / bundled_path / system_path`；`privacy` 更新。实测内置 exe OCR 扫描图 → INV-2041 / 12,500 正确。OCR 无后台进程、无需手动开任何东西；平台不再依赖系统 Tesseract 安装（系统安装仅作为 bundle 来源）。Ollama 程序（约 3.8 GB）/ 模型（约 1.3 GB）未复制进项目（体积原因），仍由平台自动启停。
- **边界**：OCR 运行时已内置 `runtime/tesseract`（173.7 MB，gitignore，不提交 Git；换机可重新 `bundle-ocr`）；Ollama 二进制（约 3.8 GB）/ 模型（约 1.3 GB）仍本机安装（不进 Git），"内置"= 平台自动管理服务生命周期、用户无需手动开；换机器需装 Ollama + 拉模型，或关闭 LLM 适配器（其余功能照常）；模型输出仍仅 assistive；法域本地化暂不做；ENGINE_VERSION 仍 10；合成 #10 不变。
- **下一步**：用户只要 `python audit_platform.py start`（或桌面快捷方式）即可，无需手动开 Ollama；`stop` 会关掉平台启动的 Ollama；若先开了 Ollama 桌面应用则平台复用且停止时不杀它。

## 2026-12-30 · OpenCode · main（v0.24.0：新机器引导命令 local-ai setup，ADR 0034）

- **背景**：用户关心别人从 GitHub 下载后能否开；仓库不含 `runtime/`、Ollama 程序 / 模型、`data/local_ai.json`（都 gitignore），核心可开但本地 OCR / LLM 需在对方机器重建；用户同意加引导命令。
- **改了什么**：`app/local_ai.py`：`ensure_llm_server()` 的启动部分抽为 `_spawn_ollama(exe, wait_seconds)`；新增 `setup_plan(model=None)`（只读 `{model, ocr{ready, enabled, bundled, path, system_available, system_path, needs_bundle}, llm{ready, enabled, ollama_installed, ollama_path, reachable, model, model_installed, models}, ready, actions[], guidance{ocr, llm}}`）与 `setup_local_ai(install=False, model=None)`（默认自动 `bundle_ocr`、拉起 / 复用 Ollama、模型缺失仅提示、写入仅就绪的 `data/local_ai.json`；`install=True` 用 winget 装 `UB-Mannheim.TesseractOCR` / `Ollama.Ollama`、自动 bundle、`ollama pull <model>`、启用；非 Windows / 无 winget 返回手动指引）；`audit_platform.py`：`local-ai setup [--install] [--model <name>]` 输出每步 `[ok]/[--]` + JSON，就绪退出 0 否则 1；普通 `start` 不联网安装 / 不下载。版本 0.24.0 / `AAF/0.24`；ADR 0034；README §4.1.12 + 版本条目；AGENTS §21；architecture / product / coverage matrix / memory facts+decisions / tasks（current / handoff）已同步。
- **怎么验证**：unittest 39/39（test_07 增 `_la.setup_plan()` 断言：键、ocr / llm 子键、guidance；只读不触发安装）；本机 `python audit_platform.py local-ai setup` 退出码 0，输出 `Local AI setup complete: OCR and local LLM are ready.`（bundle_ocr already bundled / start_llm_service reused / pull_model installed / enable_adapters OCR enabled=True ready=True; LLM enabled=True ready=True）；`node --check`、`ast.parse`、CJK/BOM 扫描通过；live 冒烟（重启平台自动拉起 Ollama + 内置 OCR + qwen2.5:1.5b + XBRL 13/13 + 27 sheets）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
- **边界**：`runtime/tesseract`、Ollama 程序（3.8 GB）/ 模型（1.3 GB）、`data/local_ai.json` 仍每台机器本机状态（`.gitignore`，不在 GitHub）；核心平台仅需 `python-docx`；OCR 运行时已内置本机 `runtime/tesseract`（换机 `setup` 可重新 bundle）；Ollama 由平台自动启停；`--install` 需网络 / 权限；模型输出仅 assistive；法域本地化暂不做；ENGINE_VERSION 仍 10；合成 #10 不变。
- **下一步**：GitHub 下载者按 README §4.1.12 三步：`pip install -r requirements.txt` → `python audit_platform.py start`（核心可用）；如需本地 AI：`python audit_platform.py local-ai setup` 或 `setup --install`。

## 2026-12-30 · OpenCode · main（v0.25.0：外部 review 修复，ADR 0035）

- **来源**：DeepSeek 对已提交 v0.23.0 `af54689` 的复核（另见用户消息）。
- **改了什么**：① 缓存：`real_analytics._uploads_fingerprint(conn, eid)`（ordered uploads id/sha256/status/status_detail/size_bytes/stored_rel/text length 的 sha256）→ `result.uploads_fingerprint`；缓存命中需 engine_version == 11 且指纹一致；`entry.invalidate_analytics(conn, draft_id=?, engagement_id=?)` 在 `update_draft / add_upload / delete_upload` 后删除 `entry_analytics`；`server.py` POST commit 成功后自动 `real_analytics.get_analytics(conn, eng_id, refresh=True)`（try/except）。② Other income：`_OTHER_INCOME_WORDS` → `other_income`；`_INCOME_WORDS` 仅 revenue/sales/turnover/service income/fee income/commission income；`_key_figures.other_income`、pbt、revenue benchmark 仅 Revenue；`_statement_core`：`pl.other_income`、gross = revenue − cogs、operating = gross + other_income − opex − dep、check 名；`_analytical_review` / `_apply_adjustments` / `_build_notes` / `_xbrl_pl_facts`（OtherIncome）/ `_MA_KEYS` / `_tb_map_from` / sheets（Financial Statements、Comparative、Consolidation）/ memo / `web/real.js` P&L；Finance charges 关键词 + type 匹配 → finance；quick ratio 扣预付款。③ 重命名：`supported → possible_match`、`sampling.vouched/vouch_gap → possible_matches/pending_vouching`、`summary.sampling_vouched/sampling_vouch_gap → sampling_possible_matches/sampling_pending_vouching`；Sampling sheet / Summary sheet / memo / `web/real.js` sampling 面板文案同步（leads only; not vouched evidence）。④ `_build_cash_flow`：`estimated: true`、`within_trivial_tolerance`、`presentation_note`；`balanced` 严格 ±0.01。
- **怎么验证**：unittest 39/39（test_07：既有断言改名 & engine 11 4 处；新 Other Income & Cache Ltd 场景：TB Revenue 1,000,000 / Other income 50,000 / COGS 400,000 / Opex 200,000 / Finance charges 20,000 (Expenses) / Tax 100,000 → pl revenue 1,000,000、other_income 50,000、gross 600,000、operating 450,000、finance 20,000、pbt 430,000、profit 330,000；分类 Revenue=income / Other income=other_income / Finance charges=finance；materiality benchmark revenue 1,000,000 / overall 10,000 / PM 7,500 / trivial 500；ratios 60.0 / 45.0 / 33.0 / interest cover 22.5；notes 13 含 Other income；Financial Statements sheet `["Other income", 50000.0]`；XBRL 实例含 OtherIncome；memo 含 Other income / 50,000.00；commit 后 GET cached True；直接 UPDATE entry_uploads.sha256 后 GET 重算、指纹变化；`invalidate_analytics` 删缓存行；再 GET 重算）。`ast.parse`、`node --check web/real.js web/home.js web/app.js`、CJK/BOM 扫描通过；live 冒烟（重启平台自动拉起 Ollama、v0.25.0 health、scan OCR + facts + JV-1003 possible match、XBRL 13/13、27 sheets）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
- **没改 / backlog**：ADR 0035 §6 明确未做：PDF/DOCX/扫描件 MA/财报数字解析、科目映射确认 UI、例外处置流程、凭单多要素核对、抽样评价与错报推断、更多实质性程序（折旧重算 / 租赁表 / 减值 ECL / NRV / 收入截止 / 银行余额调节 / 税会调整）、持续经营 / 期后事项数据驱动评估、完整 IFRS 披露附注、对外发送函证 / 请求、复杂合并、管理建议书 / 管理层声明 / KAM、法域本地化。边界不变：不是审计意见 / 非法定审计档案 / 不签字；模型输出仅 assistive；合成 #10 不变；ENGINE_VERSION 11；27 sheets。
- **下一步建议**：按 review 优先级，下一步做「PDF/DOCX 数字型 MA/财报解析 + 科目映射确认」；再往下的例外处置流程、抽样评价与错报推断、更多实质性程序。

## 2026-12-30 · OpenCode · main（v0.26.0：文档数字解析 Document financials + 科目映射确认，ADR 0036）

- **来源**：外部 review 高优先级下一层（"PDF 数字解析 + 科目映射确认"）；用户要求继续做且不要做一半。
- **改了什么**：`app/real_analytics.py`：① `_parse_document_financials(documents, statements)`（`_DOC_NUM_RE` 无前导空格；行内第一个产生 `_ma_key` 的 token；跳过 % / 紧跟字母 / 1900–2100 年份（有后续数值）；hint 文档 ≥2 行否则 ≥3 行；比较 `_tb_map_from(pl, sfp)`，Agrees / Difference；`document_financials` result + summary 5 字段 + `DOC-FS` candidates（≥PM High 否则 Medium）+ `Document Financials` sheet（Document Facts 后）→ **28 sheets** + Summary sheet 2 行 + memo 段）；② `_classify_account_detail`（source type / type+name / name / code / none；conf High / Medium / Low；reason）、`_classify_account` 包装、`_parse_tb` 存三字段、`_mapping_quality` → `tb.mapping_quality`、`_apply_account_overrides`、`CLASS_CHOICES`、`DEFAULT_SETTINGS.account_overrides`、`_normalise_settings` 校验（对象 / ≤500 / 合法 class 别名 / 非法 ValueError→400）；summary `mapping_needs_review / mapping_overrides_applied`；Summary sheet 行；memo `Account mapping quality`；`web/real.js`：设置面板 `#set-overrides` JSON 文本框 + Recompute 提交 + 无效 JSON 提示、Overview `Account mapping quality` 面板、Statements `Document financials` 面板 + Overview chip。版本 0.26.0 / `AAF/0.26`；ENGINE_VERSION 12；ADR 0036；README §4.1.14 + 版本条目；AGENTS §23；architecture / product / coverage matrix / memory / tasks 同步。
- **怎么验证**：unittest 39/39（test_07：既有 sheet 数 27→28 5 处、sh9[-8:] / sh13[-7:] 含 Document Financials、engine_version 11→12 4 处；Other Income & Cache Ltd 上传 `Management_Accounts_2025.txt` → document_financials 1 文档 / 6 行 / 6 比较 / 2 差异（Revenue 1,100,000 vs 1,000,000 与 Gross profit 700,000 vs 600,000 各 +100,000，其余 Agrees）；DOC-FS 2 条 High、source_file / locator `document financial line: Revenue (revenue)`；sheet 行 `["Management_Accounts_2025.txt","revenue","Revenue",1100000.0,1000000.0,100000.0,"Difference","Revenue 1,100,000"]`；memo 两段；mapping_quality total 12 / high 12 / needs_review []；POST analytics `{"account_overrides":{"7000":"expense"}}` → opex 220,000 / operating 430,000 / finance 0 / PBT 430,000 / other_income 50,000，overrides_applied 1，account 7000 class expense / source override / confidence High / before finance，settings 回显；非法 class → 400）；`ast.parse`、`node --check`、CJK/BOM 扫描通过；live 冒烟（重启自动拉起 Ollama、0.26.0 health、OCR + facts + JV-1003 possible match、Management_Accounts_2025.txt → document financials、XBRL 13/13、28 sheets）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。
- **没改 / backlog**：ADR 0036 §4 —— 多列 / 复杂表头 / 跨页表格结构解析；例外处置流程；凭单多要素核对；抽样评价与错报推断；更多实质性程序；持续经营 / 期后事项；完整 IFRS 披露附注；对外发送函证 / 请求；复杂合并；管理建议书 / 管理层声明 / KAM；法域本地化（用户暂不做）。文档数字仅逐行单金额启发式 leads，不是审计证据；override 为人工判断。合成 #10 不变；不是审计意见 / 不签字。
- **下一步**：按 review 顺序继续：例外事项处置流程（状态流转）→ 抽样评价与错报推断 → 更多实质性程序（折旧重算、银行余额调节、收入截止等）。

## 2026-12-30 · OpenCode · main（v0.27.0：例外事项处置流程 + 抽样评价与错报推断，ADR 0037）

- **来源**：外部 review 中优先级最高的两项剩余工作（例外处置状态流转、抽样评价 / 错报推断）；用户要求继续做。
- **改了什么**：`app/entry.py`：ensure_schema 增 `entry_candidate_dispositions` 与 `entry_sampling_findings` 两表。`app/real_analytics.py`：`DISPOSITION_STATUSES` / `_DISPOSITION_TRANSITIONS`（严格 Open→Queried→Replied→Cleared|Accepted，可退回 Queried/Open）；`_blank_disposition`；`update_candidate_disposition(conn, eid, ref, payload)`（ref 必须存在；流转校验；response / evidence / reviewer_name 必填；signoff 仅 Cleared/Accepted；签核锁定 + reopen；upsert；返回 disposition + summary）；`_sampling_evaluation(sampling, findings, mat)`（certainty / sampled 分组；audited = book − misstatement；`sampling_tools.mus_evaluate`；projected_total = certainty actual + sampled taint×interval；结论等级）；`_apply_workflow(conn, eid, result)`（叠加候选 disposition、`disposition_summary`、`sampling_evaluation`、summary 12 字段；缓存分支与写入前都调用）；`update_sampling_findings(conn, eid, payload)`（items / 单 object；journal 必须在选中样本；finite；|misstatement| ≤ amount + 0.01；note ≤500；null 清除）。`compute_analytics` 缓存返回与存储前调用 overlay。`_sheets`：Summary 行 2 个、Exception Candidates 15 列 + disposition 行、Sampling evaluation 区与逐项表。memo 两段。`app/server.py`：POST `…/candidates/{ref}/disposition`、`…/sampling/findings`。`web/real.js`：renderRisk 候选列 + `Update exception disposition` 表单（bindDisposition）；renderJournals `Sampling evaluation & misstatement projection` 面板（bindSamplingEval）；renderShell 调用两个 bind；保存后重新 GET analytics 刷新。版本 0.27.0 / `AAF/0.27`；ENGINE_VERSION 13；ADR 0037；README §4.1.15 + 版本条目；AGENTS §24；architecture / product / coverage matrix / memory / tasks 同步。
- **怎么验证**：unittest 39/39（test_07：engine_version 12→13 4 处；Vouch & Fluctuation 场景追加 —— 初始 9 候选 total=open=unresolved=9 / disposition Open / sampling_evaluation recorded 0 / pending / 3 items（JV-1001/2 30,000 100% certainty，JV-1003 12,500 sampled）；Open→Cleared 400；Open→Queried 200；Queried→Replied 无 response 400；带 response 200；Replied→Cleared 无 evidence 400；带 response + evidence "Support pack p.2" + reviewer_signoff Review Partner 200（cleared 1 / signed_off 1 / unresolved 8）；签核后改 Replied 400；第二候选 Open→Queried→Replied→Accepted；GET cached True summary (9,1,1,1,7)；findings JV-1003 2,500 + JV-1001 0 → recorded 2 / known 2,500 / interval 18,250 / projected 3,650 / additional 1,150 / at_or_above_overall（overall 2,000 / PM 1,500 / trivial 100）；JV-1003 taint 0.2 / projected 3,650 / note；JV-1001 certainty projected 0 / recorded True；JV-1002 recorded False；JV-2001 与 20,000 → 400；清空 JV-1003 → recorded 1 / known 0 / projected 0 / below_trivial；sheets 28；Exception Candidates 15 列 + 行值；Sampling sheet evaluation 行；memo 两段）。手测 probe（Workflow Probe Ltd）同结果；`ast.parse`、`node --check`、CJK/BOM 扫描通过；live 冒烟（重启自动拉起 Ollama；0.27.0 health；OCR + facts + JV-1003 2,500 findings → projected 3,650 at_or_above_overall；候选 disposition Queried→Replied→Cleared signoff；28 sheets；清理 entry_candidate_dispositions / entry_sampling_findings；#10 仍 43 WP / 135 evidence / demo 1 / real 0）。
- **没改 / backlog**：ADR 0037 §4 —— 多要素凭单核对；更多实质性程序（折旧重算 / 租赁表 / 减值 ECL / 存货 NRV / 收入截止 / 银行余额调节 / 税会调整）；持续经营 / 期后事项；完整 IFRS 披露附注；对外发函 / 请求；复杂合并；管理建议书 / 管理层声明 / KAM；多列 / 跨页表格解析；法域本地化（暂不做）。边界不变：签核仅工具内人工记录非审计意见；Accepted 不自动生成调整分录；MUS 点估计无统计上限；合成 #10 不变。
- **下一步**：继续 backlog —— 凭单多要素核对 / 更多实质性程序（折旧重算、银行余额调节、收入截止等），再考虑持续经营 / 期后事项数据驱动评估。

## 2026-12-30 · OpenCode · main（v0.28.0：多要素凭单核对 + 折旧重算，ADR 0038）

- **来源**：review backlog —— 凭单多要素核对、更多实质性程序（折旧重算）。用户要求继续。
- **改了什么**：`app/real_analytics.py`：① `_extract_document_facts` 新增 `date`（DD Month YYYY → ISO；否则 ISO YYYY-MM-DD）与 `party`（Supplier / Vendor / Seller / From / Issued by / Billed by / Counterparty / Customer 后名称）；上限 18→24；note。② `_match_sample_support` 重写为逐文档多要素匹配：amount（±0.01）、identifier（id+desc）、date（±45 天：basis `document date within 45 days of journal date (N day(s))`）、party（去后缀有效词前三个全部出现在 desc：basis `party name appears in journal description`）；`support_matches[].element`；每项 `match_elements`、`match_strength`（Strong ≥2 / Partial 1 / None）；sampling `strong_matches / partial_matches`；note；summary `sampling_strong_matches / sampling_partial_matches`；Summary sheet 行；Sampling sheet 行 `Match strength (strong 2+ elements / partial 1 element)` + 单元格 `— <Strength> (<elements>)`；memo strength。③ `_depreciation_recalc(ppe_tables, statements)`：PPE register 直线法 expected=(cost−residual)/life；跳过合计/空/缺值（skipped_rows）与 reducing/units 方法（unsupported_method_rows）；对比 TB `depreciation_amortisation` → expected / recorded_tb_depreciation / difference / status（Agrees/Difference/Not compared）；register reported 列 → register_reported_depreciation / difference；assets；result `depreciation_recalc`；summary 3 字段；Summary sheet 行；**新 sheet `Substantive Tests`（Document Financials 后）→ 29 sheets**；memo 段；Difference → candidate `DEP-RECALC`（≥PM High 否则 Medium；source_file register；locator `PPE register depreciation recalculation`）。`web/real.js`：Statements `Depreciation recalculation` 面板 + Overview chip；sampling 面板 strength + 单元格。版本 0.28.0 / `AAF/0.28`；ENGINE_VERSION 14；ADR 0038；README §4.1.16 + 版本条目；AGENTS §25；architecture / product / coverage matrix / memory / tasks 同步。
- **怎么验证**：unittest 39/39（test_07：既有断言 — Invoice facts 3→4（含 date 2025-03-15）、df13 fact_count 4、Documents r[16]=4、memo `4 fact(s)`；v0.21 JV-1003 `Partial / ["amount"]`、JV-1001 `None / []`、summary strong 0 / partial 1、Sampling sheet `0 / 1`、cell `... — Partial (amount)`、memo strength；sheet 数 28→29 六处、sh9[-9:] / sh13[-8:] / sh16[-6:] 含 Substantive Tests、sh15_wf 29；engine 13→14 四处。新 **Substantive & Vouch Ltd**：facts date 2025-06-10 / party Northwind Supplies Ltd / identifier INV-2041 / amount 12,500 / rate 7.5；sampling selected 1 / possible 1 / pending 0 / strong 1 / partial 0；JV-9001 match_elements `[amount,date,identifier,party]` Strong；support bases 4 条；dep available/2/15,000/10,000/5,000/Difference/15,000/0；assets Plant machinery 与 Office equipment；DEP-RECALC 5,000 High source PPE_register_2025.csv locator；summary 3 字段；`_sheets` 29；Substantive Tests 行；Sampling sheet `1 / 0` 与 JV-9001 cell；memo 两段）。手测 probe 同；`ast.parse`、`node --check`、CJK/BOM 通过；live 冒烟（重启自动拉起 Ollama；0.28.0；OCR + facts + JV-1003 2,500 评价 + disposition + document financials + PPE register → depreciation 15,000 vs TB 10,000 diff 5,000；29 sheets；清理 entry_candidate_dispositions / entry_sampling_findings 等；#10 仍 43 WP / 135 evidence / demo 1 / real 0）。
- **没改 / backlog**：ADR 0038 §4 —— 更多实质性程序（银行余额调节 outstanding items、存货 NRV、ECL、收入截止、租赁表、税会调整）；持续经营 / 期后事项；完整 IFRS 披露附注；对外发函 / 请求；复杂合并；管理建议书 / 管理层声明 / KAM；多列 / 跨页表格解析；法域本地化（暂不做）。边界：仍 possible match leads 非 vouched 非审计证据；日期 45 天 / party 词匹配为启发式；折旧仅直线法、无减值/税务/重估/处置损益；DEP-RECALC 为跟进问题非调整结论；合成 #10 不变。
- **下一步**：继续 backlog —— 存货 NRV / ECL（若上传 inventory / AR ageing 明细列）、银行余额调节（新增数据集）、收入截止（GL + 发票日期），以及持续经营 / 期后事项。

## 2026-12-30 · OpenCode · main（v0.29.0：存货 NRV + 应收 ECL 指示 + 银行余额调节重算，ADR 0039）

- **来源**：review backlog「更多实质性程序（折旧/摊销重算、租赁表、减值与 ECL、存货跌价、收入截止性测试、银行存款余额调节表、税会调整）」的下一批；用户继续要求推进。
- **改了什么**：`app/real_analytics.py`：① `_inventory_nrv(tables, statements)`（qty / unit_cost / NRV / item name；write-down；affected_items；INV-NRV candidate ≥PM，≥overall High 否则 Medium）；② `_ecl_indication(tables, statements)` + `_ECL_RATES` + `_ecl_bucket`（ageing bucket / days overdue；illustrative 1%/5%/10%/25%/50%；allowance / buckets / weighted rate；AR-ECL candidate ≥PM；note 非 IFRS 9 计量）；③ `_bank_reconciliation(tables, statements)`（宽表 / 明细表；adjusted bank + deposits − cheques vs book（或 TB cash）；BANK-REC candidate Difference）；④ compute 集成（result 3 键、summary 7 字段、candidates 追加、Summary sheet 3 行、Substantive Tests sheet 三新分区仍 29 sheets、memo 三段）；⑤ `_classify_dataset` bank_reconciliation fn_map（先于 bank_statement）+ header 45 分；⑥ `_analyze_supporting_datasets` inventory 合计改进（qty × unit_cost）。`app/entry.py`：DATASET_LABELS 增 bank_reconciliation；文件名 / 表头识别；validate warning 列表。`web/real.js`：Statements `Other substantive tests` 面板（Inventory NRV 表 / ECL bucket 表 / Bank rec 汇总）+ Overview chips。版本 0.29.0 / `AAF/0.29`；ENGINE_VERSION 15；ADR 0039；README §4.1.17 + 版本条目；AGENTS §26；architecture / product / coverage matrix / memory / tasks 同步。
- **怎么验证**：unittest 39/39（test_07：Substantive & Vouch Ltd 增上传 Inventory_listing_2025.csv（A Widget A 200×50 NRV 30；B Widget B 500×20 NRV 25）→ inventory_nrv available / 2 / cost 20,000 / NRV 18,500 / write-down 4,000 / affected 1（Widget A：200, 50, 30, 10,000, 6,000, 4,000）/ status Write-down indicated；AR_ageing_2025.csv（Alpha 10,000 90+；Beta 20,000 0-30）→ ecl available / 2 / receivables 30,000 / allowance 2,700 / weighted 9.0 / buckets (0-30 20,000×1%=200; 91-180 or over 90 10,000×25%=2,500) / unbucketed 0；Bank_reconciliation_2025.csv（130,000/5,000/15,000/book 118,000）→ adjusted 120,000 / difference 2,000 / Difference / book_source bank reconciliation document；upload dataset bank_reconciliation；candidates INV-NRV 4,000 High、AR-ECL 2,700 High、BANK-REC 2,000 High；summary 7 字段；supporting inventory 20,000==20,000 Agrees / ar_aging 30,000==30,000 Agrees；29 sheets；Substantive Tests 行断言；memo 三段；engine 14→15 四处；既有 ar_real ECL 1,420 < PM 1,500 不生成 candidate，旧 candidates_total 9 等断言不变）。手测 probe（Substantive Two Ltd）同结果；`ast.parse`、`node --check`、CJK/BOM 通过；live 冒烟（重启自动拉起 Ollama；0.29.0；OCR + facts + document financials + depreciation 15,000 vs 10,000 + inventory NRV 4,000 + ECL 2,700 + bank rec adjusted 120,000 vs 118,000 diff 2,000；disposition / sampling eval；29 sheets；清理测试数据后 #10 仍 43 WP / 135 evidence / demo 1 / real 0）。
- **没改 / backlog**：ADR 0039 §6 —— 收入截止性测试、租赁负债表重算、税会调整（法定税率与 ETR 差异）、持续经营 / 期后事项数据驱动压力测试；完整 IFRS 披露附注；对外发函 / 请求；复杂合并；管理建议书 / 管理层声明 / KAM；多列 / 跨页表格解析；法域本地化（暂不做）。边界：NRV 取 listing 列、ECL 为 illustrative 固定矩阵非 IFRS 9 计量、银行调节依赖上传未达账项表；均为重算辅助 / 跟进问题非审计结论；合成 #10 不变。
- **下一步**：继续 backlog —— 收入截止性测试（GL 收入分录日期 vs 发票 / 交付日期）、租赁表重算、持续经营 / 期后事项，然后完整附注 / 对外函证草稿。

## 2026-12-30 · OpenCode · main（v0.29.1：首页移除过时冗长 boundary footer，Privacy 更新可选本机 OCR / LLM 文案）

- 用户截图指出首页底部 `Local only · No cloud · No external AI · No OCR ...` 长段不必要 → `web/home.html` 删除该 `<p class="foot-note">`（顶部两条简短 boundary 横幅保留）；`web/home.js` Privacy 抽屉把 "No OCR" 更新为可选本机 Tesseract OCR / loopback LLM（默认关闭，启用时仅本机）。版本 0.29.1 / `AAF/0.29.1`；测试 39/39；无功能 / 口径变化。

## 2026-12-30 · OpenCode · main（v0.30.0：收入截止 + 租赁 PV 重算 + 税会调节 + 持续经营压力/敏感性 + 期后事项 + 报告草稿，ADR 0040）

- **来源**：review backlog 第二批（收入截止、租赁表、税会调整、持续经营 / 期后事项、报告草稿）；用户继续要求全部推进。
- **改了什么**：`app/real_analytics.py`：新增 `_lease_recalc`、`_tax_reconciliation`、`_revenue_cutoff`、`_going_concern`、`_subsequent_events`；`settings.statutory_tax_rate`（DEFAULT/NORMALISE 0–100）；`_classify_dataset` lease_schedule；`_build_notes` 条件注（Lease liabilities (lease schedule) / Income tax reconciliation / Going concern / Subsequent events）；compute 集成（result 5 键、summary 13 字段、候选 LEASE-PV / TAX-ETR / CUTOFF）；Substantive Tests 5 新分区；memo 5 段；`report_drafts_docx`（Management representation letter / Management letter / KAM draft，DRAFT - NOT SIGNED）。`app/entry.py`：DATASET_LABELS lease_schedule、文件名 / 表头检测、validate warning 列表。`app/server.py`：GET `report-drafts.docx` 路由。`web/real.js`：Settings Statutory tax rate 输入；header `Report drafts (.docx)` 按钮；Other substantive tests 面板 5 新分区；Overview 5 chips。版本 0.30.0 / `AAF/0.30`；ENGINE_VERSION 16；ADR 0040；README §4.1.18 + 版本条目；AGENTS §27；architecture / product / coverage matrix / memory / tasks 同步。
- **怎么验证**：unittest 39/39（test_07 engine 15→16 四处；新 **Cutoff Lease Tax Ltd** 场景：TB（Cash 90,000 / AR 20,000 / PPE 100,000 / AccDep 20,000 / Payables 20,000 / Accruals 10,000 / Lease liabilities 40,000 / Share 30,000 / RE 20,000 / Revenue 200,000 / COGS 60,000 / Opex 40,000 / Dep 15,000 / Finance 5,000 / Tax 10,000）+ Lease_schedule L-01 40,000/1y/5%/arrears（dataset lease_schedule）+ GL JV-777 50,000 2025-12-30 + Invoice_INV-777 2026-01-08 Beta Trading Ltd 50,000 + Board minutes 2026-02-15 subsequent acquisition Target Co 250,000 → lease_recalc available/1/38,095.24/40,000/−1,904.76/Difference; lease L-01 行；LEASE-PV 1,904.76 Medium；revenue_cutoff 1/1/1，exception JV-777/2025-12-30/50,000/Invoice/2026-01-08/−9/issue/High；CUTOFF 50,000 High；going_concern No indicators / flags [] / indicators net assets 120,000、cash 90,000、current 3.67、quick 3.67、interest cover 17.0、GM 70%；sensitivities Revenue −10% −14,000 / 56,000 / 106,000 / 76,000；GM −2pp −4,000 / 66,000；AR 60d −32,876.71 / 57,123.29；subsequent available / 2 mentions / significant 1（Invoice noted；Board minutes review required keywords ["acquisition"]）；notes 含 Lease liabilities (lease schedule) / Subsequent events；tax 初始 unavailable reason 含 statutory_tax_rate；POST analytics statutory_tax_rate 20 → available/20/80,000/16,000/10,000/−6,000/Difference/ETR 12.5、TAX-ETR 6,000 High、tax 注出现、summary 3 字段；120 → 400；29 sheets；Substantive Tests 行（Expected PV 38095.24、TB lease 40000、Difference −1904.76、Expected tax 16000、Actual 10000、Difference (actual - expected) −6000、Exceptions 1、Level、Mentions 2、Significant mentions 1）；memo 5 段；GET report-drafts.docx 200 + content type + filename + 三段标题 + NOT SIGNED + client + KAM 1: Revenue recognition and cut-off + LEASE-PV 文本）。`ast.parse`、`node --check`、CJK/BOM 通过；live 冒烟（重启自动拉起 Ollama；0.30.0；OCR + facts + document financials + depreciation + inventory NRV + ECL + bank rec + lease PV / board minutes subsequent / POST tax rate 20 → tax reconciliation + report drafts 200；29 sheets；cleanup 测试数据 #10 不变）。
- **没改 / backlog**：ADR 0040 §9 —— 完整 IFRS 整套披露附注；对外发送函证 / 客户请求；复杂合并（间接持股 / 商誉 / 递延税 / 合并 CF）；后续回款匹配；多列 / 跨页表格结构解析；法域本地化（用户暂不做）。边界：ECL illustrative 非 IFRS 9；持续经营仅指标 + 敏感性非 ISA 570；税会仅简单 rate reconciliation；收入截止只比 journal date 与 document date（无交付 / 服务完成日期数据）；报告草稿为模板 / 自动草稿，须 human partner 审阅签署；系统不签字；合成 #10 不变。
- **下一步**：继续 backlog —— 完整附注（更多披露 + 条件注）/ 复杂合并（商誉 / 递延税 / 合并 CF）/ 后续回款匹配 / 多列跨页表格解析；法域本地化待用户选法域。

## 2026-12-30 · OpenCode · main（v0.31.0：后续回款匹配 + IFRS 披露草稿大纲，ADR 0041）

- **来源**：review backlog 剩余可确定性落地项；用户要求继续、无需每次指示。
- **改了什么**：`app/entry.py`：`DATASET_LABELS["subsequent_receipts"]="Subsequent receipts"`；文件名关键词（subsequent_receipt / customer_receipt / ar_receipts / receipts_ / cash_receipt）与表头检测（customer/debtor/payer + receipt/payment_date + amount）；validate warning 列表。`app/real_analytics.py`：① `_subsequent_receipts(tables, statements, year_end)`（post year-end receipts 匹配 ar_aging 客户；matched/unmatched；fully_settled；note）；② `_build_ifrs_disclosures(eng, statements, notes, supporting, consolidation, lease_recalc, tax_reconciliation, going_concern, subsequent_events, doc_count)`（D-01 compliance / D-02 7 policies outline / D-03 going concern / D-04 subsequent events / D-05 related party / D-06 leases / D-07 tax / D-08 commitments & contingencies / D-09 consolidation / D-10 notes index；missing 10 类；status/note）；③ classifier fn_map + header for subsequent_receipts；④ compute 集成 result `subsequent_receipts` / `ifrs_disclosures`、summary 6 字段、Summary sheet 行、Substantive Tests `Subsequent receipts` 分区、**新 sheet `IFRS Disclosures`（Substantive Tests 后）→ 30 sheets**、memo 两段。`web/real.js`：Substantive 面板 receipts 分区 + IFRS-style disclosures (draft) 面板 + Overview chips。版本 0.31.0 / `AAF/0.31`；ENGINE_VERSION 17；ADR 0041；README §4.1.19 + 版本条目；AGENTS §28；architecture / product / coverage matrix / memory / tasks 同步。
- **怎么验证**：unittest 39/39（test_07：既有 sheet 数 29→30 sh9/10/11/13/15/16/17/sh15_wf；sh9[-10:] / sh13[-9:] / sh16[-7:] / sh17[-7:] 含 IFRS Disclosures；engine 16→17 四处；Substantive & Vouch Ltd 增 Subsequent_receipts_2026.csv → dataset subsequent_receipts；receipts_count 4 / post 3 / prior 1 / total 27,000 / matched 2（Alpha 4,000 outstanding 10,000 not fully；Beta 20,000 outstanding 20,000 fully）/ unmatched 1 Gamma 3,000；summary 4 字段；Substantive Tests 行；memo receipts / IFRS 段；disc available / framework / year_end / currency / section_count 7 / note_count = notes count / missing 10 / refs [D-01,D-02,D-03,D-05,D-07,D-08,D-10] / D-01 title / D-02 7 policies / summary ifrs 2 字段；IFRS Disclosures sheet 行 + missing 行；Cutoff Lease Tax Ltd disc section_count 9、refs 含 D-04 / D-06、D-04 subsequent-event mention、D-06 expected PV、subsequent_receipts unavailable）。手测 probe（Disclosure Probe Ltd）同；`ast.parse`、`node --check`、CJK/BOM 通过；live 冒烟（重启自动拉起 Ollama；0.31.0；OCR + facts + document financials + depreciation + inventory NRV + ECL + bank rec + lease PV + cutoff + going concern + subsequent events + subsequent receipts + IFRS disclosures + tax + report drafts 200；30 sheets；cleanup #10 不变）。
- **没改 / backlog**：ADR 0041 §4 —— 复杂合并（间接持股 / 商誉 / 递延税 / 合并现金流量表）；对外发送函证 / 客户请求（平台仍本地不发送）；多列 / 跨页表格结构解析；法域本地化（用户暂不做）；ECL illustrative；完整 IFRS 附注全文 / 会计政策 / 判断与估计仍需人工；报告草稿与披露大纲均须 human partner 审阅签署；系统永不签字；合成 #10 不变。
- **下一步**：继续 backlog（复杂合并增强 / 多列跨页表格解析 / 完整附注深化）；法域本地化待用户选法域。

## 2026-12-30 · OpenCode · main（v0.32.0：分层合并 / 商誉备忘 / 两行跨列表头，ADR 0042）

- 来源：backlog 复杂合并 + 多列 / 多行表头解析。
- 改了什么：`app/real_analytics.py` `_build_consolidation` 增 effective_pct 递归、effective_ownership_pct / indirect role / NCI effective / goodwill（`_parse_group_structure` 可选 acquisition_cost / fair_value_net_assets；partial goodwill；bargain purchase gain；备忘不入 SFP）；Consolidation sheet 列（Effective ownership % / Goodwill）+ Goodwill 区块；memo / N-15 / summary consolidation_goodwill_total；`_normalize_table` 父表头 + 子表头两行合并（fill-forward span）；`_ma_col_role` % 列 other。`web/real.js` consolidation 表列与 goodwill 提示。版本 0.32.0 / `AAF/0.32`；ENGINE_VERSION 18；ADR 0042；README §4.1.20；AGENTS §29；docs / memory / tasks 同步。
- 验证：unittest 39/39（新 Tiered Group & Wide Table Ltd：Sub A eff 80 NCI 20,000 GW 10,000；Sub B indirect eff 56 NCI 44,000 GW 9,000；NCI 64,000；GW 19,000；assets 330,000 = equity 330,000；MA 两行表头 Current year Amount / Prior year Amount 3 Agrees；engine 17→18 四处）；`ast.parse`、`node --check`、CJK/BOM 扫描通过；live 冒烟（重启自动拉起 Ollama；0.32.0；既有 substantive / workflow / report drafts 全通过；30 sheets；cleanup #10 不变）。
- 边界/backlog：商誉未过账到 SFP；无合并现金流量表 / 递延税 / 分步收购 / full goodwill；跨页 / 多父行复杂表头仍不支持；其余 backlog（完整附注全文、对外发送、ECL 仍 illustrative、法域本地化）见 ADR 0042。
\n\n## 2026-12-30 · OpenCode · main（v0.33.0：可配置 ECL 矩阵 + ISA 450 式未更正错报汇总指标，ADR 0043）\n\n- 来源：用户要求加速冲向 maximum / 100% 自动化；先补 ECL 可配置性与未更正错报汇总缺口。\n- 改了什么：`app/real_analytics.py` `DEFAULT_SETTINGS["ecl_rates"]={}`、`_normalise_settings` 5 桶 + 别名校验、`_ecl_indication(..., cfg)` 覆盖 + rates_source / custom_rates_applied / note、sheet 标题与 memo 动态；`_misstatement_summary(result)` + `_apply_workflow` 集成 + summary 3 字段 + Summary sheet 行 + Substantive Tests 区块 + memo 段。`web/real.js` settings `#set-ecl` JSON 文本框 + payload；`Uncorrected misstatement summary (ISA 450-style indicator)` 面板。版本 0.33.0 / `AAF/0.33`；ENGINE_VERSION 19；ADR 0043；README §4.1.21 + 版本条目；AGENTS §30；docs / memory / tasks 同步。\n- 验证：unittest 39/39（custom ECL / 非法 400 / 重置；workflow misstatement summary 抽样 3,650 与清空；engine 18→19 四处）；`ast.parse`、`node --check`、CJK/BOM 扫描通过；live 冒烟（重启；0.33.0；misstatement summary / ecl custom / 既有所有流程；30 sheets；cleanup #10 不变）。\n- 边界/backlog：ECL 非 IFRS 9；misstatement summary 可能重叠且不含税/过账；其余见 ADR 0043 §4。\n

## 2026-12-30 · OpenCode · main（v0.33.1：侧栏清理）

- 用户询问首页/侧栏 "ENGAGEMENT FILE" 卡片是否需要：内部指标长句重复且易误读，删除卡片，仅保留 `Synthetic data only · Not a real audit · L4 human gate` 边界行。
- 改动：`web/index.html`、`web/app.js`（移除 `#side-file-note` 填充块）、`web/styles.css`（移除 `.mcp-mini` / `.mcp-mini-head` / `.file-mini`）；版本 0.33.1；README/AGENTS §31/memory/tasks 同步。
- 验证：node --check、unittest 39/39、live 重启与冒烟、侧栏 HTML/JS 检查。

## 2026-12-30 · OpenCode · main（v0.34.0：ISA 700 审计报告草稿，GOAL M6.1）

- GOAL 自主循环：tasks/GOAL.md 已建立，自动续跑自动化已建。M6.1 完成。
- 改动：`app/real_analytics.py` `_kam_topics` + `audit_report_draft_docx`；`app/server.py` 路由；`web/real.js` 按钮；tests 断言；版本 0.34.0 / `AAF/0.34`；ADR 0044；docs/memory/tasks 同步；GOAL M6.1 打勾。
- 下一步：M6.2 一键审计包 audit-pack.zip → M6.3 页脚追溯 → M2/M3/M4。

## 2026-12-30 · OpenCode · main（v0.35.0：一键审计包 + 追溯，GOAL M6.2 + M6.3）

- 改动：`app/real_analytics.py` `_app_version` / `_doc_footer` / Boundary provenance / `audit_pack_zip`；`app/server.py` 路由；`web/real.js` 按钮；tests；版本 0.35.0 / `AAF/0.35`；ADR 0045；docs/memory/tasks 同步；GOAL M6.2 + M6.3 打勾（3/47）。
- 下一步：M2.1 商誉入账到 shadow consolidated SFP。

## 2026-12-30 · OpenCode · main（v0.36.0：商誉入账，GOAL M2.1）

- 改动：`app/real_analytics.py` `_build_consolidation` 自动收购抵销 + 输出/检查/summary/sheet/notes/memo；tests 新 Goodwill Posting Group Ltd 场景；版本 0.36.0 / `AAF/0.36`；engine 20；ADR 0046；docs/memory/tasks 同步；GOAL M2.1 打勾（4/47）。
- 下一步：M2.2 合并现金流量表。

## 2026-12-30 · OpenCode · main（v0.37.0：合并现金流量表，GOAL M2.2）

- 改动：`app/real_analytics.py` `_build_consolidation` 上年合并 SFP + `_build_cash_flow` + `_apply_acquisition_eliminations` 助手 + summary/sheet/memo；`web/real.js` 合并面板现金流表 + goodwill posted/memo-only 文案；tests 新 Group Cash Flow Ltd 场景；版本 0.37.0 / `AAF/0.37`；engine 21；ADR 0047；docs/memory/tasks 同步；GOAL M2.2 打勾（5/47）。
- 下一步：M2.3 递延税。

## 2026-12-30 · OpenCode · main（v0.38.0：递延税，GOAL M2.3）

- 改动：`app/entry.py` / `app/real_analytics.py` / `web/real.js` / tests；版本 0.38.0 / `AAF/0.38`；engine 22；ADR 0048；docs/memory/tasks 同步；GOAL M2.3 打勾（6/47）。
- 下一步：M2.4 公允价值调整。

## 2026-12-30 · OpenCode · main（v0.39.0：收购 FV 调整，GOAL M2.4）

- 改动：`app/real_analytics.py`（`_parse_group_structure` uplift 列、entity loop NCI/商誉、helper FV 账户与 reserve、输出 / summary / sheet / notes / memo）；`web/real.js` 合并面板；tests 新 Fair Value Uplift Group Ltd 场景；版本 0.39.0 / `AAF/0.39`；engine 23；ADR 0049；docs/memory/tasks 同步；GOAL M2.4 打勾（7/47）。
- 下一步：M2.5 分步收购 / full goodwill。

## 2026-12-30 · OpenCode · main（v0.40.0：full goodwill + 分步收购，GOAL M2.5）

- 改动：`app/real_analytics.py`（parser 列、entity loop goodwill/NCI、helper credit/remeasurement、输出/summary/sheet/notes/memo）；`web/real.js`；tests 新 Step Acquisition Group Ltd；版本 0.40.0 / `AAF/0.40`；engine 24；ADR 0050；docs/memory/tasks 同步；GOAL M2.5 打勾（8/47）。
- 下一步：M2.6 联营 / 合营 + 内部交易抵销。

## 2026-12-30 · OpenCode · main（v0.41.0：联营 / 合营 + 内部交易抵销，GOAL M2.6）

- 改动：`app/entry.py`（intercompany 数据集）；`app/real_analytics.py`（structure 新列、associate 分支、权益法调整、intercompany 抵销、输出/summary/sheet/notes/memo）；`web/real.js`；tests 新 Associates And Intercompany Group Ltd；版本 0.41.0 / `AAF/0.41`；engine 25；ADR 0051；docs/memory/tasks 同步；GOAL M2.6 打勾（9/47）。
- 下一步：M3.1 完整会计政策文本（settings.policy_overrides）。

## 2026-12-30 · OpenCode · main（v0.42.0：会计政策文本覆盖，GOAL M3.1）

- 改动：`app/real_analytics.py`（DEFAULT_SETTINGS / normalise policy_overrides、_build_ifrs_disclosures cfg、D-02 policy_text / source、summary/sheet/memo）；`web/real.js`（#set-policy、IFRS 面板）；tests 新 Policy Text Ltd；版本 0.42.0 / `AAF/0.42`；engine 26；ADR 0052；docs/memory/tasks 同步；GOAL M3.1 打勾（10/47）。
- 下一步：M3.2 重大判断与估计。

## 2026-12-30 · OpenCode · main（v0.43.0：重大判断与估计附注，GOAL M3.2）

- 改动：`app/real_analytics.py`（settings.judgements_estimates、`_judgements_and_estimates`、notes 追加、summary/sheet/memo）；`web/real.js`（面板 + `#set-judgements`）；tests 新 Judgements Estimates Ltd 场景 + 旧 notes count 同步；版本 0.43.0 / `AAF/0.43`；engine 27；ADR 0053；docs/memory/tasks 同步；GOAL M3.2 打勾（11/47）。
- 下一步：M3.3 股份支付与 EPS。

## 2026-12-30 · OpenCode · main（v0.44.0：EPS + 股份支付披露，GOAL M3.3）

- 改动：`app/real_analytics.py`（settings 校验、`_eps_and_share_based`、notes/summary/sheet/memo）；`web/real.js`（EPS/SBP 面板 + `#set-eps` / `#set-sbp`）；tests 新 EPS Share Scheme Ltd；版本 0.44.0 / `AAF/0.44`；engine 28；ADR 0054；docs/memory/tasks 同步；GOAL M3.3 打勾（12/47）。
- 下一步：M3.4 分部与收入分解。

## 2026-12-30 · OpenCode · main（v0.45.0：M3.4–M3.10 完整附注包，GOAL 19/47）

- 改动：`app/entry.py`、`app/real_analytics.py`、`web/real.js`、tests；版本 0.45.0 / `AAF/0.45`；engine 29；ADR 0055；GOAL M3.4–M3.10 打勾（19/47）。
- 下一步：M3.11 missing 动态化。

## 2026-12-31 · OpenCode · main（v0.46.0：missing 动态化，GOAL M3.11，M3 完成）

- 改动：`app/real_analytics.py`（missing_detail 计算、summary/sheet）；tests 断言同步 + Segments Risk 状态断言；版本 0.46.0 / `AAF/0.46`；engine 30；ADR 0056；docs/memory/tasks 同步；GOAL M3.11 打勾（20/47）。
- 下一步：M4.1 IFRS 9 三阶段 ECL 模型。

## 2026-12-31 · OpenCode · main（v0.47.0：折旧方法扩展，GOAL M4.2）

- 改动：`app/real_analytics.py` `_depreciation_recalc`；tests 新 Depreciation Methods Ltd；版本 0.47.0 / `AAF/0.47`；engine 31；ADR 0057；GOAL M4.2 打勾（21/47）。
- 下一步：M4.1 IFRS 9 三阶段 ECL。


## 2026-12-31 · OpenCode · main（v0.48.0：三阶段 ECL，GOAL M4.1）

- `settings.ecl_model` 三阶段 ECL；engine 32；版本 0.48.0；GOAL 22/47；下一步 M4.3–M4.7。


## 2026-12-31 · OpenCode · main（v0.49.0：M4.3–M4.7，M4 完成）

- 改动：`app/entry.py`、`app/real_analytics.py`、tests；版本 0.49.0 / `AAF/0.49`；engine 33；ADR 0059；GOAL M4 7/7（27/47）；下一步 M5.1 Stringer bound / M1 / M7 / M8 / M9 / M10。


## 2026-12-31 · OpenCode · main（v0.50.0：MUS 上限，GOAL M5.1）

- engine 34；版本 0.50.0 / `AAF/0.50`；ADR 0060；GOAL 28/47；下一步 M5.2 / M5.3 与 M1 / M7 / M8 / M9 / M10。


## 2026-12-31 · OpenCode · main（v0.51.0：M5.2 + M5.3，M5 完成）

- engine 35；版本 0.51.0 / `AAF/0.51`；ADR 0061；GOAL 30/47；下一步批次 B（M1.1–M1.5 表格解析）。


## 2026-12-31 · OpenCode · main（v0.52.0：M1.1–M1.3）

- engine 36；版本 0.52.0 / `AAF/0.52`；ADR 0062；GOAL 33/47；下一步 M1.4 PDF 表格解析 + M1.5 DOCX 表格。


## 2026-12-31 · OpenCode · main（v0.53.0：M1.4 + M1.5，M1 完成）

- engine 37；版本 0.53.0 / `AAF/0.53`；ADR 0063；GOAL 35/47；下一步 M7.1–M7.3 + M8.1–M8.3。


## 2026-12-31 · OpenCode · main（v0.54.0：OFX，M7.3 部分）

- engine 38；版本 0.54.0 / `AAF/0.54`；下一步 M7.3 剩余（ZIP / 固定宽度）、M7.1、M7.2、M8、M9、M10。

## 2026-12-31 · OpenCode· main（v0.55.0：GOAL M7.1 本地 LLM 可选发票字段抽取）

- 改了什么：`app/local_ai.py` 新增 `llm_extract_fields`（强制 loopback、机器 opt-in、快速可达性检查、JSON 解析失败返回 ok=False）；`app/real_analytics.py`（engine 39）新增 `_regex_invoice_fields` / `_normalise_llm_fields` / `_build_llm_field_extraction`、`settings.llm_field_extraction`（默认 False、严格 bool 400）、`result.llm_field_extraction` 与 `documents[].llm_fields`、summary 4 键、条件 Summary / Document Facts / memo assistive 内容（30 sheets 不变），LLM 输出不进入数值程序；`.gitignore` 增加 `data/uploads/`；版本升至 0.55.0 / `AAF/0.55`；tests 引入 `EXPECTED_APP_VERSION` / `EXPECTED_ENGINE_VERSION` 并补 M7.1 全套单测与 HTTP 断言；ADR 0066；README（补齐 0.48.0–0.55.0 版本条目）/AGENTS/docs/memory/tasks 同步。
- 怎么验证：`python -m unittest discover -s tests -t .` → 39/39 OK（约 50s）；AST 解析通过；live 重启与真实 Ollama 冒烟记录见本次提交说明及后续追加。
- 还差什么 / 风险：GOAL 剩余 M7.2、M7.3、M8.1、M8.2、M9.1–M9.3、M10.1–M10.3；`/real` 对应 LLM 字段面板统一在 M9.1 落地；LLM 输出仅 assistive 线索。
- 下一步建议：立即做 M7.2 扫描 PDF OCR 版面恢复（多列/表格，Tesseract TSV 坐标 + 确定性版面恢复算法）。
- **Live 冒烟补充（已验证）**：`audit_platform.py stop/start` 后 `/api/health` = `0.55.0`；真实 loopback Ollama `qwen2.5:1.5b` 对 `Invoice_INV-2025-7788.txt` 返回 `method=local_llm`、5/5 字段全部 `local_llm`（INV-2025-7788 / 2025-12-18 / 1050.0 / USD / Alpine Retail Trading Ltd）、`regex_fallback_documents=0`；关闭开关走 `regex_only` 字段一致；8 个下载端点与 `/real?id=` HTTP 200。冒烟后清理测试 engagement / draft / blob：`engagements=1`（仅 #10）、`entry_engagements=0`、`entry_drafts=0`；合成 #10 复核 43 WP / 179 procedures / 26 artifacts / 135 evidence / 48 documents / aggregate 306,600.0。

## 2026-12-31 · OpenCode· main（v0.56.0：GOAL M7.2 扫描 PDF OCR 版面恢复）

- 改了什么：`app/local_ai.py` 新增 `_run_tesseract_tsv` / `parse_tesseract_tsv` / `recover_layout`（多栏走廊检测 + 阅读顺序重排 + 公共空白走廊表格网格重建），`extract_pdf` 扫描页用 `--psm 6` TSV 写入 `ocr_tables` / `multi_column_pages` 等 meta；`app/real_analytics.py`（engine 40）`_load_uploads` 读取 `meta.ocr_tables`（带 ` (OCR layout)`、`ocr_derived`、去重、非 `other` 过滤），`supporting_datasets` 与 `documents` 增加 OCR 来源字段，summary 3 键与条件 Summary 行（仍 30 sheets）；`app/entry.py` OCR warning / PDF detail 更新；版本 0.56.0 / `AAF/0.56`；ADR 0067 与 README/AGENTS/docs/memory/tasks 同步。
- 怎么验证：`python -m unittest discover -s tests -t .` → 39/39 OK（43.25s）；真实内置 Tesseract 测试覆盖扫描 MA、4 列右对齐库存表、双栏文字扫描 PDF 与端到端 HTTP 分析（MA 4/4 Agrees、库存 3622.0 Agrees）。
- 还差什么 / 风险：OCR 数字仍为机器识别 assistive 线索；默认最多 8 页；GOAL 剩余 M7.3、M8.1、M8.2、M9.1–M9.3、M10.1–M10.3；`/real` OCR 版面面板在 M9.1 补齐。
- 下一步建议：完成本次 live 重启冒烟与 commit 后立即做 M7.3（OFX 结构化银行流水 / CSV 银行流水 / 固定宽度文本 / TSV 分隔符嗅探 / ZIP 细节完善）。
- **Live 冒烟补充（已验证）**：`audit_platform.py stop/start` 后 `/api/health` = `0.56.0`、engine 40；live 扫描 MA PDF 对比 4/4 Agrees、双栏扫描 PDF `multi_column_pages=[1]`、`ocr_tables_used=1`（Tesseract 5.4.0.20240606）；清理后仅 #10（43 WP / 179 procedures / 26 artifacts / 135 evidence / 48 documents / aggregate 306,600 / awaiting_partner_decision）。

## 2026-12-31 · OpenCode · main（v0.57.0：GOAL M7.3 更多真实格式）

- 改了什么：`app/entry.py` 新增 `_parse_ofx`、`_fixed_width_rows`，`_csv_rows` 支持强制分隔符（`.tsv` 用 `\t`），`.txt` 固定宽度表格识别为结构化，`fx_rates` 关键词收紧；`app/real_analytics.py`（engine 41）`_load_uploads` 读取 `.ofx/.qfx` 的 `ofx_table` 与 `.txt` 的 `fixed_width_table` 进入数据集；版本 0.57.0 / `AAF/0.57`；ADR 0068 与 README/AGENTS/docs/memory/tasks 同步。
- 怎么验证：`python -m unittest discover -s tests -t .` → 39/39 OK；单测 + Formats Pack Ltd HTTP 全流程（OFX 与固定宽度银行流水 100000.0 Agrees；TSV GL 描述含逗号；ZIP 子文件解包；nested ZIP Rejected）。
- 还差什么 / 风险：OFX 多账户未拆分；固定宽度仅支持 2+ 空格列间距；GOAL 剩余 M8.1、M8.2、M9.1–M9.3、M10.1–M10.3。
- 下一步建议：live 冒烟 + commit 后立即做 M8.1（数据充分性动态更新：新数据集到达即消解 limitation、缺口按重要性排序）。
- **Live 冒烟补充（已验证）**：`audit_platform.py stop/start` 后 `/api/health=0.57.0`、engine 41；live 上传 TB + 固定宽度 `.txt` 银行流水 + OFX + TSV GL + ZIP → supporting `bank_statement` 两项（fixed / OFX）均 `computed_total=100000.0 / tb_total=100000.0 / Agrees`；TSV GL 描述 `Manual accrual, December`；ZIP 子文件 `AR_Ageing_2025.csv` structured Ready + `Readme.txt` evidence；清理后仅 #10（43 WP / 179 procedures / 26 artifacts / 135 evidence / 48 documents / aggregate 306,600 / awaiting_partner_decision）。

## 2026-12-31 · OpenCode · main（v0.58.0：GOAL M8.1 数据充分性动态更新 + 缺口排序）

- 改了什么：`app/real_analytics.py` `_build_sufficiency` 重写（resolved 列表、importance 排序、rank、top_gap、open_count / resolved_count、ranking_basis、dynamics_note）；summary 3 键 `sufficiency_open / resolved / top_gap`；Summary sheet 2 行；engine 42；版本 0.58.0 / `AAF/0.58`；ADR 0069 与 docs/memory/tasks 同步；测试更新一处旧顺序预期并新增 M8.1 断言。
- 怎么验证：`python -m unittest discover -s tests -t .` → 39/39 OK；TB-only → top gap `General ledger / journal listing`；加一致 GL → GL 条目进入 resolved、open 与 moderate 下降、top gap 变 `Supporting evidence`；空输入 direct call top gap `(Significant, Trial balance)`。
- 还差什么 / 风险：充分性仍只是 shadow checklist 提示；GOAL 剩余 M8.2、M9.1–M9.3、M10.1–M10.3；`/real` 显示 resolved 列表与排序缺口在 M9.1 补齐。
- 下一步建议：live 冒烟 + commit 后立即做 M8.2（全流程幂等与缓存一致性：uploads / settings / disposition / finding 任一变化正确失效，重复操作幂等）。

## 2026-12-31 · OpenCode · main（v0.59.0：GOAL M8.2 全流程幂等与缓存一致性）

- 改了什么：`entry.py` 新表 `entry_analytics_settings`；`real_analytics.py` 缓存/幂等层（持久化设置、settings_hash / workflow_fingerprint / cache_key / result_fingerprint / base_computed_at / cache_status；uploads/settings 全量失效；disposition/finding 只刷新 overlay；相同请求 no-op）；disposition/finding 更新幂等；Boundary sheet 两行；engine 43；版本 0.59.0 / `AAF/0.59`；ADR 0070 与 docs/memory/tasks 同步。
- 怎么验证：`python -m unittest discover -s tests -t .` → 39/39 OK；`Cache Consistency Ltd` 全流程：GET hit → POST settings miss + 重复 POST 命中 → 删除缓存行重算仍用已保存设置且 result_fingerprint/cache_key 相同 → uploads 变更 miss_uploads_changed → disposition 改 Queried（base_computed_at 不变，workflow/result 指纹变；重复 POST idempotent_noop）→ sampling finding 写/重复/清空（指纹可逆回到 disposition-only 状态）→ Boundary sheet 行。
- 还差什么 / 风险：缓存只存本机 SQLite；GOAL 剩余 M9.1–M9.3、M10.1–M10.3；`/real` 展示新字段在 M9.1 补齐。
- 下一步建议：live 冒烟 + commit 后立即做 M9.1（所有新能力在 `/real` 有对应面板/字段，无死链/无未转义/无 CJK + 测试）。

## 2026-12-31 · OpenCode · main（v0.60.0：GOAL M9.1 `/real` 面板补齐全部新能力）

- 改了什么：`web/real.js` 全面补齐新能力面板与字段（见 ADR 0071 清单）；`tools/test_real_ui.js` 新增 Node 敌意输入转义 + tab 渲染测试；`tests/test_audit_engine.py` 新增 `test_08_real_ui_panels_cover_new_capabilities`；版本 0.60.0 / `AAF/0.60`；ADR 0071 与 docs/memory/tasks 同步。
- 怎么验证：`node --check web/real.js`；`node tools/test_real_ui.js` exit 0；`test_08` 通过（能力 token 全部存在、8 个下载端点 HTTP 200、`/real` 与 `/real.js` 零 CJK、无内联 onerror/eval、Node 测试通过）。
- 还差什么 / 风险：GOAL 剩余 M9.2、M9.3、M10.1–M10.3；`/real` 仍为 shadow-review 工具、不签字。
- 下一步建议：live 冒烟 + commit 后立即做 M9.2（空状态与错误状态清晰、400 错误可读 + 测试）。

## 2026-12-31 · OpenCode · main（v0.60.1：GOAL M9.2 空状态与错误状态）

- 改了什么：`web/real.js` 三个入口错误面板加 `role="alert"`、Retry 与返回链接、排查提示；`tests/test_audit_engine.py` 新增 `test_09_empty_and_error_states_readable`；版本 0.60.1；ADR 0072 与 docs/memory/tasks 同步。
- 怎么验证：test_09 通过（400 文案 + 设置失败不改值 + UI 状态 token）；全量 41/41。
- 还差什么 / 风险：GOAL 剩余 M9.3、M10.1–M10.3。
- 下一步建议：live 冒烟 + commit 后做 M9.3 侧栏/顶部克制回归检查。

## 2026-12-31 · OpenCode · main（v0.60.2：GOAL M9.3 侧栏/顶部克制回归）

- 改了什么：无 UI chrome 改动；新增 `tests/test_audit_engine.py::HttpApiTests.test_10_workspace_chrome_stays_restrained`；版本 0.60.2；ADR 0073 与 docs/memory/tasks 同步。
- 怎么验证：test_10 通过（侧栏唯一 boundary、4 个 side-*、无指标 token；Workspace 顶栏 1 徽标 2 按钮 1 select；app.js 侧栏模板仅身份/财年/状态且旧指标卡逻辑不存在；/real 顶栏 1 徽标 2 链接；首页顶栏 3 按钮 1 链接；零 CJK）；全量 42/42。
- 还差什么 / 风险：GOAL 剩余 M10.1–M10.3（发布收尾、最终验收、证据清单）。
- 下一步建议：live 冒烟 + commit 后进入 M10 最终收尾。

## 2026-12-31 · OpenCode · main（v0.60.3：GOAL M10.1 发布同步审计）

- 改了什么：新增 `tools/check_release.py`；同步陈旧测试计数 39→42；版本 0.60.3 / `AAF/0.60`；ADR 0074 与 docs/memory/tasks/GOAL 同步。
- 怎么验证：`python tools/check_release.py` 全绿；全量 unittest 42/42；live 重启 `/api/health=0.60.3`；合成 #10 固定口径核对。
- 还差什么：M10.2 最终验收（写入正式 1.0.0 版本与最终验收数字）、M10.3 最终证据清单写入 GOAL 底部。
- 下一步建议：直接进入 M10.2。

## 2026-12-31 · OpenCode · main（v1.0.0：GOAL M10.2 最终验收 / 正式版）

- 改了什么：版本 1.0.0（HTTP 头 `AAF/1.0`）；新增 `tools/final_acceptance.py`；ADR 0075；README/AGENTS/memory/tasks/GOAL M10.2 同步；tests `EXPECTED_APP_VERSION = "1.0.0"`。
- 怎么验证：unittest 42/42 OK；check_release ok=true；live 重启后 `/api/health=1.0.0`；提交后 `python tools/final_acceptance.py` 全部 ok=true（#10 43 WP / 179 procedures / 26 artifacts / 135 evidence / 48 documents / aggregate 306,600 / engagements 1；工作区干净）。
- 还差什么：仅 M10.3（将最终证据清单写入 tasks/GOAL.md 底部）。
- 下一步建议：执行 M10.3 并提交。

## 2026-12-31 · OpenCode · main（v1.0.1：GOAL M10.3 最终证据清单，MAXIMUM）

- 改了什么：`tasks/GOAL.md` 底部写入最终证据清单（11 项逐项版本/ADR/证据 + 固定口径复核 + 复现命令）；GOAL 47/47；版本 1.0.1（docs-only，engine 43）；ADR 0076。
- 怎么验证：unittest 42/42；live 重启 `/api/health=1.0.1`；`tools/check_release.py` ok=true；提交后 `tools/final_acceptance.py` 全部 ok=true（包含工作区干净）；Node UI 测试 ok=true。
- 还差什么 / 风险：GOAL 47 项全部完成，无工程遗留项；既有 by-design 边界不变（系统永不签字、不是审计意见/法定审计档案、不做平台自动外发、法域本地化暂缓、云端服务/外部 AI 不接入；LLM 仅本机 loopback + opt-in + assistive；OCR 表格为机器识别线索）。合成 #10 固定口径与 26 个交付物不变。
- 下一步建议：可向用户报告 MAXIMUM 达成；后续如需可做人工浏览器走查或用户新需求。

## 2026-12-31 · OpenCode · main（v1.0.2：提交 DeepSeek review 前自我复核修正）

- 发现并修：固定宽度 `.txt` 仅在识别为已知数据集（dataset != supporting）时提升为 structured，避免会议纪要/报告类文本被误吞为数据表而丢 evidence 文本（`app/entry.py` + test_07 `Meeting_notes_2025.txt` 断言）；修正 AGENTS 42/42、README 引擎快照 engine 43 / v1.0.1、README 42 项测试、docs/architecture 42/42；清理 tasks 误写 “Kimi K3.2 Flash” 与过期 “进行中” 标题。
- 验证：unittest 42/42；check_release 全绿；live 重启 `/api/health=1.0.2`；提交后 final_acceptance 全绿（工作区干净、#10 固定口径不变）。ADR 0077。GOAL 47/47 保持 MAXIMUM。

## 2026-12-31 · OpenCode · main（v1.0.3：DeepSeek review 反例修复——收入类型分类）

- 改了什么：`app/real_analytics.py` 修复分类顺序/关键词（泛类收入类型先按名称细分 other_income；`Operating income` → income；空类型 `Dividend income` 不再 equity；`_EXPENSE_WORDS` 去 `operating`；`Deferred income` → liability）；新增 `test_11_income_type_classification_variants`；版本 1.0.3；ADR 0078。
- 怎么验证：单测 + 端到端 TB（revenue 104,000 / other_income 10,000 / benchmark overall 1,040 / assets=equity=121,000）；全量 43/43；check_release / final_acceptance / Node UI test 全绿；live 重启 1.0.3。
- 还差什么 / 风险：DeepSeek 指出的 settings 依赖（tax rate / ECL model / going concern inputs / EPS / policy / judgements 等未自动抽取）与独立真实数据盲测、外部审计师抽检尚未完成；判断性步骤（处置、过账、意见、签字）按设计由人做。按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：实现 settings 输入的文档自动抽取/明确缺料清单；准备 2–3 套独立标注数据的盲测；邀请独立审计师抽检并记录错误率。

## 2026-12-31 · OpenCode · main（v1.1.0：自动推导 settings 输入 + 自动化就绪报告）

- 改了什么：`app/real_analytics.py` `_auto_derive_inputs`（tax rate / ECL model / going concern forecast / EPS inputs / share-based expense 从上传证据文本正则推导，显式 settings 优先，来源文件+摘录，不写回显式设置表）与 `_build_input_requirements`（auto/explicit/partial/missing/by_design、missing_items、manual_judgement_steps）；`derived_inputs` / `input_requirements` / summary 5 键 / Summary sheet 3 行；`/real` 面板与 chip；`test_12`（44/44）；修复重复 `_load_uploads`；版本 1.1.0 / `AAF/1.1`；engine 44；ADR 0079。
- 怎么验证：test_12 通过（tax 24% / ECL 1470 / forecast 250k / EPS / SBP 7k 自动生效；missing 2 + by_design 1；显式覆盖 20%/10%/40% 生效且缓存命中）；全量 44/44；live 冒烟与 final_acceptance 见提交后。
- 仍差：judgements_estimates 与 policy_overrides 仍未自动抽取；独立真实客户盲测与外部审计师抽检未做；按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：补充真实格式盲测（2–3 套预计算答案）与政策/判断附注抽取可行性评估。

## 2026-12-31 · OpenCode · main（v1.2.0：自动抽取会计政策与重大判断/估计附注）

- 改了什么：`app/real_analytics.py` 新增 `_extract_policy_texts`（7 个政策标题→段落→`policy_overrides`，显式逐 key 优先）与 `_extract_judgements_text`（judgements/estimates 章节子标题+段落→items）并接入 `_auto_derive_inputs`；`test_13_auto_policy_and_judgements_extraction`；版本 1.2.0 / `AAF/1.2`；engine 45；ADR 0080。
- 怎么验证：test_13 通过（7/7 政策、2 条判断、输入要求 counts、显式覆盖、不误抽）；全量 45/45；live 冒烟见提交后。
- 仍差：独立真实格式盲测与独立审计师抽检错误率（非代码）；低质量扫描/表格型政策附注的抽取仍需真实样本检验；按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：构造 2–3 套独立标注数据做盲测并记录结果；对抽取器补充真实写法变体。

## 2026-12-31 · OpenCode · main（v1.3.0：税率抽取守卫 + 预计算验收基准）

- 改了什么：`app/real_analytics.py` 新增 `_find_tax_rate_doc`（防 effective/VAT/GST 误用）并加固判断章节停止条件；新增 `tools/acceptance_benchmark.py`（Atlas Manufacturing 全自动输入 + Format Pack Trading 两套预计算期望值场景）；`test_14_auto_input_guards_and_benchmark_tool`；版本 1.3.0 / `AAF/1.3`；engine 47；ADR 0081。
- 怎么验证：test_14 通过；全量 46/46；live `python tools/acceptance_benchmark.py` → 两套场景全部 `ok=true`、`cleanup_counts` 归零；check_release / final_acceptance / Node UI test 全绿。
- 仍差：独立外部数据盲测（答案由外部预先计算）与独立审计师抽检错误率（非代码可自证）；抽取器对真实排版变体仍需样本打磨；按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：请外部用 `tools/acceptance_benchmark.py` 的 JSON 输出格式作为独立场景模板，补充 2–3 套真实格式数据并记录错误率。

## 2026-12-31 · OpenCode · main（v1.4.0：抽取器写法变体加固）

- 改了什么：`app/real_analytics.py` 政策标题去尾句点/`&`/`Taxes on income`、`_is_judgement_section`、税率 `|` 表格、`forecast cash balance is`、EPS 期权/可转债/优先股股利；`test_15`；版本 1.4.0 / `AAF/1.4`；engine 48；ADR 0082。
- 怎么验证：test_15 通过；全量 47/47；live acceptance_benchmark 两套 ok=true；check_release / final_acceptance / Node UI test 全绿。
- 仍差：独立外部盲测与审计师抽检错误率；复杂条款（可转债利息调整、多次授予、表格型政策、低质 OCR）仍需人工复核；按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：外部提供 2–3 套真实格式数据套入 benchmark 格式，记录错误率；继续针对真实样本补抽取变体。

## 2026-12-31 · OpenCode · main（v1.5.0：外部验收数据包运行器）

- 改了什么：`tools/acceptance_benchmark.py` 增 `evaluate_pack_checks` / `run_pack` / `--pack`；示例包 `tools/benchmark_packs/sample_services/pack.json`（14 项手算 checks）+ TB/note 文件；`tools/benchmark_packs/README.md`；`test_16`；版本 1.5.0 / `AAF/1.5`；engine 48 不变；ADR 0083。
- 怎么验证：test_16 通过；全量 48/48；live `acceptance_benchmark.py --pack tools/benchmark_packs/sample_services` 全过并清理；check_release / final_acceptance / Node UI test 全绿。
- 仍差：外部提供 2–3 套独立真实格式 pack（预期由外部预计算）与审计师抽检；本工具就绪可接。
- 下一步建议：让外部审计师/同事按 `tools/benchmark_packs/README.md` 编写 pack.json，直接跑 `--pack`。

## 2026-12-31 · OpenCode · main（v1.6.0：常见 TB 科目分类边界修复）

- 改了什么：`app/real_analytics.py` 修复 `Deferred tax asset`（空类型/Deferred tax 类型）被误判 liability、Allowance/坏账准备 unknown、Impairment/Write-off/Bad debt 被误判 asset、Finance income/Share of loss 被误判 income；`test_17_classification_edge_accounts` 48 组；版本 1.6.0 / `AAF/1.6`；engine 49；ADR 0084。
- 怎么验证：test_17 通过；全量 49/49；live `acceptance_benchmark.py --pack tools/benchmark_packs/sample_services` 三套全过并清理；check_release / final_acceptance / Node UI test 全绿。
- 仍差：外部真实数据包与审计师抽检；争议科目（Dividends paid 等）保留 unknown 低置信提示人工判断；按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：用 `--pack` 接入外部预计算答案的数据包并记录通过率/错误。

## 2026-12-31 · OpenCode · main（v1.7.0：随机不变量 + 类型/名称矛盾与税率冲突）

- 改了什么：`tools/invariant_fuzz.py`（随机 TB 不变量）；`app/real_analytics.py` 类型-名称矛盾降级 Medium 并按名称归类、`_find_tax_rate_candidates` 多文档税率冲突 partial 不自动应用；`test_18_invariant_fuzz_conflicts`；版本 1.7.0 / `AAF/1.7`；engine 50；ADR 0085。
- 怎么验证：fuzz 400 例 0 失败；test_18 通过；全量 50/50；live `acceptance_benchmark.py --pack tools/benchmark_packs/sample_services` 三套全过并清理；check_release / final_acceptance / Node UI test 全绿。
- 仍差：外部真实数据 pack 与审计师抽检（需外部输入）；按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：接收外部 pack 并跑 `--pack`；可继续加深 ROU 折旧等模型（按需）。

## 2026-12-31 · OpenCode · main（v1.8.0：ROU 首年折旧）

- 改了什么：`app/real_analytics.py` `_rou_split` 首年折旧（PV / term_years）、`rou_nbv_end_year1`、`year1_total_lease_charge`；summary / Summary sheet / `web/real.js` ROU 面板；`test_19_rou_depreciation_v1_8`；版本 1.8.0 / `AAF/1.8`；engine 51；ADR 0086。
- 怎么验证：test_19 通过；全量 51/51；live `acceptance_benchmark.py --pack tools/benchmark_packs/sample_services` 三套全过并清理；check_release / final_acceptance / Node UI test 全绿。
- 仍差：外部真实数据 pack 与独立审计师抽检；ROU 折旧为简化口径（无初始直接费用/激励/复原/减值/税）；按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：接入外部 pack 验证；按需补 ECL 折现/情景与 IFRS 15 合同负债等模型深度。

## 2026-12-31 · OpenCode · main（v1.9.0：IFRS 15 合同资产/负债分类）

- 改了什么：`app/real_analytics.py` 分类词（contract liabilities / deferred revenue / unearned revenue / contract assets）；`test_20_contract_assets_liabilities_classification`；版本 1.9.0 / `AAF/1.9`；engine 52；ADR 0087。
- 怎么验证：test_20；全量 52/52；live `acceptance_benchmark.py --pack tools/benchmark_packs/sample_services` 三套全过；check_release / final_acceptance / Node UI test 全绿。
- 仍差：外部真实数据 pack 与独立审计师抽检；IFRS 15 合同负债附注/剩余履约义务模型未做；按 ISA 合理保证口径，未发现已知技术性错误。

## 2026-12-31 · OpenCode · main（v2.0.0：模型深度包）

- 改了什么：`app/real_analytics.py` 合同负债 caption/notes/cash flow；`_deferred_tax` loss carry-forward → DTA + summary/sheet；`_normalise_settings` + `_ecl_indication` 可选 `discount_rate_pct` 单期折现；`test_21_model_depth_contract_liabilities_losses_ecl_discount`；版本 2.0.0 / `AAF/2.0`；engine 53；ADR 0088。
- 怎么验证：test_21 通过；全量 53/53；live benchmark 三套场景全过并清理；check_release / final_acceptance / Node UI test 全绿。
- 仍差：RPO 量化、税损可实现性评估、ECL 多期/情景折现、CF 处置损益/FX、外部真实数据 pack 与审计师抽检；按 ISA 合理保证口径，未发现已知技术性错误。

## 2026-12-31 · OpenCode · main（v2.1.0：ECL 概率加权情景）

- 改了什么：`app/real_analytics.py` `ecl_model.scenarios` 校验/归一/加权并输出 `scenarios_applied / weighted_pd_pct / weighted_lgd_pct`；`audit_platform.py` 与 `app/local_ai._spawn_ollama` 去掉与 DETACHED_PROCESS 冲突的 CREATE_NO_WINDOW；`test_22_ecl_probability_weighted_scenarios`；版本 2.1.0 / `AAF/2.1`；engine 54；ADR 0089。
- 怎么验证：test_22 通过；全量 54/54；live benchmark 三套场景全过并清理；check_release / final_acceptance / Node UI test 全绿。
- 仍差：外部真实数据 pack + 审计师抽检（外部输入）；ECL 为单期加权平均简化；CF 处置损益/FX、浏览器真实走查仍待做；按 ISA 合理保证口径，未发现已知技术性错误。

## 2026-12-31 · OpenCode · main（v2.2.0：自动推导候选守卫——四类复核反例修复）

- 改了什么：`app/real_analytics.py` `_auto_derive_inputs(cfg, documents, year_end)` 候选/采用两层（partial 不写有效 settings）+ 报告期过滤；ECL 新增 `stage2_pd_pct` / `stage3_lgd_pct` 解析与校验，`_normalise_settings` 不再注入隐藏默认、`_ecl_indication` 输出 `assumptions`；SBP 必须显式 settlement + remaining；EPS `type=bonus` 追溯调整 + 可转债本金×利率 `profit_adjustment`，rights/split/未解析项 → partial；`test_23_auto_derive_adversarial_guards`（55/55）；`test_12` / `test_15` / Scenario A 合成注记补全显式参数；版本 2.2.0 / `AAF/2.2`；engine 55；ADR 0090。
- 怎么验证：test_23 四段复核原文全部通过（GC 90,000 → flag 1；ECL 51,000；SBP cash 7,000/remaining 3,000；EPS 加权 120,000/基本 2.5/稀释 2.2759）；全量 55/55；fuzz 400；live benchmark 三套全过并清理；check_release / final_acceptance / Node UI test 全绿。
- 仍差：外部独立真实数据 pack 与审计师抽检（外部输入）；自动推导仍为确定性句式抽取，供股/拆股/复杂可转债与现金结算负债重估未做；按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：用新的 `--pack` 运行器接收外部 packs；逐步增加句式变体与 partial 回归，而非再堆默认值。

## 2026-12-31 · OpenCode · main（v2.3.0：负向预测符号、IAS 33 逐工具反稀释、SBP 跨句、可转债税后）

- 改了什么：`app/real_analytics.py` `_amount_sign_qualifier` + `_scan_money_with_years` / `_select_period_amount` 符号/否定/混杂处理；`_eps_and_share_based` 逐工具按增量 EPS 排序测试反稀释并输出 `convertible_tests / included_instruments / excluded_instruments`；SBP 同段紧邻下一句关联 remaining；可转债自动调整在 `statutory_tax_rate` 可用时税后、否则税前并披露；`test_24_negative_forecast_per_instrument_dilution_sbp_cross_sentence`（56/56）；版本 2.3.0 / `AAF/2.3`；engine 56；ADR 0091。
- 怎么验证：test_24 通过（四类负向预测 -90,000/flag 1；逐工具反稀释 2.8571；SBP 跨句 cash/7,000/3,000；20% 税率 24,000/2.2345）；全量 56/56；fuzz 400；live benchmark 三套全过并清理；check_release / final_acceptance / Node UI test 全绿。
- 仍差：外部独立真实数据 pack 与审计师抽检（外部输入）；负向限定词为有限词表；EPS 仍缺供股/拆股/股份支付潜在普通股等完整 IAS 33 处理；可转债调整以票面利息×本金近似；按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：继续用外部 packs/更多真实句式增加 partial 与回归；避免为求 auto_derived 而放宽符号或稀释判断。

## 2026-12-31 · OpenCode · main（v2.3.1：否定作用域 + 期权缺平均市价）

- 改了什么：`app/real_analytics.py` `_amount_sign_qualifier` 重写（整分句 30 词、负/正 marker、scope 词、avoid 词表、双否定/正负冲突 ambiguous；直接否定保持正数）、`_scan_money_with_years` 前缀改为上一金额 token 之后；期权缺 `average_market_price` 在自动推导置 partial、`_normalise_settings` 抛 400/ValueError、`_eps_and_share_based` 返回 unavailable；`test_15` 合成注记补平均市价 USD 4.00；新增 `test_25_negation_scope_and_missing_option_market_price`（57/57）；版本 2.3.1 / `AAF/2.3`；engine 57；ADR 0092。
- 怎么验证：四句复核原文 → partial 不应用、forecast 不可用；混合句 → -90,000 flag 1；直接否定仍 +90,000；期权缺市价 → partial/400/unavailable，有市价 4.00 → 增量 5,000、稀释 2.8571；全量 57/57；fuzz 400；live benchmark 三套全过并清理；check_release / final_acceptance / Node UI test 全绿。
- 仍差：外部独立真实数据 pack 与审计师抽检（外部输入）；否定/scope 为有限词表启发式，未覆盖表达落 partial 不自动采用；IAS 33 其余边界不变；按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：停止在自动推导上继续堆默认/放宽规则；用外部 packs 与更多 partial 回归做验证。

## 2026-12-31 · OpenCode · main（v2.3.2：否定结构判定 + avoid 全句 + 并列作用域）

- 改了什么：`app/real_analytics.py` `_marker_outcome` / `_amount_sign_qualifier`（直接否定严格结构；avoid/prevent 全 pre 搜索；负/正 marker 冲突/多否定 → ambiguous）、`_scan_money_with_years` 并列金额作用域延续与 detect flag、`_select_period_amount` partial detail 给出候选；`test_26_negation_structural_scope_and_coordination`（58/58）；版本 2.3.2 / `AAF/2.3`；engine 58；ADR 0093。
- 怎么验证：4 个 P0 反例 + 长 avoid 句 + 并列金额句全部 partial、value None、effective settings {}、无 flag；简单负面/直接否定回归保持；全量 58/58；fuzz 400；live benchmark 三套全过并清理；check_release / final_acceptance / Node UI test 全绿。
- 仍差：外部独立真实数据 pack 与审计师抽检；UI 重构未做（用户明确撤回，不做）；否定为确定性结构启发式，复杂/否定/避免/并列表达只到 candidate；按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：不再扩展自动符号词表；若仍要收紧，可将所有带符号限定词的文本金额一律降为 candidate-only。

## 2026-12-31 · OpenCode · main（v2.3.3：缩写否定归一化 + 触发词整词边界）

- 改了什么：`app/real_analytics.py` 新增 `_CONTRACTION_MAP/_CONTRACTION_RE`，在 `_amount_sign_qualifier` 分词前归一化缩写与弯引号；`_GC_CASH/BURN/CLIMIT/CACT_TRIGGERS` 可选动词加词边界；`test_27_contraction_negation_normalization`（59/59）；版本 2.3.3 / `AAF/2.3`；engine 59；ADR 0094；web 未改。
- 怎么验证：isn't/isn’t/wasn't negative → auto +90,000；cannot/won't/wouldn't/shouldn't be negative、doesn't show a deficit → partial None；既有回归测试通过；全量 59/59；fuzz 400；live benchmark 三套全过并清理；check_release / final_acceptance / Node UI test 全绿。
- 仍差：外部独立真实数据 pack 与审计师抽检；未列缩写/复杂句式落 partial；按 ISA 合理保证口径，未发现已知技术性错误；UI 重构未做（已撤回）。
- 下一步建议：不再扩展词表；若需最严格模式，将带自由文本符号限定词的金额一律降为 candidate-only。

## 2026-12-31 · OpenCode · main（v2.3.4：modality gate 条件/假设/情态/疑问 + 自动符号推导冻结）

- 改了什么：`app/real_analytics.py` 新增 `_MODALITY_GATE_RE`、`_sentence_around`、`_has_modality_gate`，`_extract_period_amounts` 对触发句整句检测并标 `modality_gated`，`_select_period_amount` 命中即 partial None；`?` 作为分句边界；`test_28_modality_gate_conditional_scenario_question`（60/60）；版本 2.3.4 / `AAF/2.3`；engine 60；ADR 0095；web 零改动。
- 怎么验证：四句复核原文 + should/were/downside/assuming/question/would/if+not negative 共 11 条全部 partial None、不应用、无 flag；基准句仍 auto -90,000 flag 1；全量 60/60；fuzz 400；live benchmark 三套全过并清理；check_release / final_acceptance / Node UI test 全绿。
- 冻结与仍差：v2.3.4 起冻结自动符号/语气词表扩展（Known limitations 写入 README/ADR）；未覆盖句式一律人工确认；外部真实文档抽检/独立 pack 与审计师抽检仍缺；UI 重构未做（已撤回）；按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：不再按合成反例加词表；用真实文档/外部 pack 做抽检并按结果决定是否回到更粗的 structural candidates 模式。

## 2026-12-31 · OpenCode · main（v2.3.5：modality gate 整段 + 前文上下文；最后一次结构性收口）

- 改了什么：`app/real_analytics.py` 新增 `_modality_context`（空行段落 + 上一段末两句），`_extract_period_amounts` 改用上下文 gate，`_select_period_amount` detail 改为 sentence or surrounding paragraph context；`test_29_modality_gate_previous_sentence_and_paragraph_context`（61/61）；版本 2.3.5 / `AAF/2.3`；engine 61；ADR 0096；web 零改动。
- 怎么验证：三项复核原文（assumption / downside scenario / If ... would）下一句 forecast 全部 partial None 无 flag；空行分段版本同样 partial；`though ... should` partial；干净前置句 baseline 仍 auto -90,000 flag 1；全量 61/61；fuzz 400；live benchmark 三套全过并清理；check_release / final_acceptance / Node UI test 全绿。
- 冻结与仍差：v2.3.5 起冻结自由文本符号/语气规则扩展；跨段仅向前带上一段末两句，更远前提仍可能漏 gate，必须人工复核；5–10 份真实持续经营评估段落抽检与外部独立 pack 仍缺；UI 重构未做（已撤回）；按 ISA 合理保证口径，未发现已知技术性错误。
- 下一步建议：停止合成反例补丁；用真实格式文档做 partial 比例与误采率盲测，并据结果决定是否缩减自动采用范围。

## 2026-12-31 · OpenCode · main（v2.4.0：双许可 AGPL-3.0-or-later + 商业授权）

- 改了什么：替换 `LICENSE` 为 GNU AGPL-3.0 全文；新增 `LICENSE-COMMERCIAL.md`、`CONTRIBUTING.md`；更新 `NOTICE.md`、README（License、Known limitations、版本 2.4.0）、AGENTS（许可证规则/快照）；新增 ADR 0097；任务/记忆同步；版本 2.4.0 / AAF/2.4；engine 61；tests 61/61；web 零改动。
- 怎么验证：check_release / final_acceptance / 全量测试 / live health 2.4.0。
- 仍差/注意：`malwin1202@gmail.com` 必须替换；商业授权需真实合同与当地法律/税务意见（非法律意见）；旧 git 历史包含历史 MIT LICENSE，公开发布需用干净初始提交或重写历史以避免歧义；不宣称 0 失误/100%。
- 下一步建议：公开前配置好联系邮箱、律师审阅 CLA/商业合同模板、决定是否用干净初始提交推送 GitHub；HF 只放合成 Demo（AGPL 同样适用于公开部署的对应源码）。

## 2027-01-01 · OpenCode · main（v2.5.0：BSL 1.1 源可用 + 商业授权）

- 改了什么：`LICENSE` 改为 Business Source License 1.1（Licensor Malwin T'ng Ming Wei；Licensed Work Autonomous Audit Firm v2.5.0 and later；Additional Use Grant None；Change Date 2030-12-31；Change License AGPL-3.0-or-later；商业联系 malwin1202@gmail.com）；`LICENSE-COMMERCIAL.md`/`CONTRIBUTING.md`/`NOTICE.md`/README/AGENTS 更新；ADR 0098；`public-release` 重建为干净单提交（不含旧 MIT/AGPL 历史）；版本 2.5.0 / AAF/2.5；engine 61；tests 61/61；web 零改动。
- 怎么验证：check_release / final_acceptance / 全量 61/61 / live health 2.5.0；public-release 单提交且 LICENSE 为 BSL 1.1。
- 仍差/注意：BSL 非 OSI 开源，对外不要称 open source；生产使用需另签商业授权；`LICENSE`/商业合同/CLA 建议律师审阅（非法律意见）；第三方可选 PyMuPDF 需单独合规；不宣称 0 失误/100%。
- 下一步建议：公开发布前确认 BSL 参数（Change Date/Change License/Additional Use Grant）与商业合同；推送时用 `git push origin public-release:main`。

## 2027-01-01 · OpenCode · main（v0.1.0：首个公开版本，BSL 1.1 Additional Use Grant = None）

- 改了什么：版本号由 2.5.0 改为 **0.1.0**（公开版本从 0.1.0 起算，旧 2.x 为内部迭代）；`LICENSE` Licensed Work 改为 `Autonomous Audit Firm v0.1.0 and later versions`，`Additional Use Grant: None`；README（当前进度/13.1/版本列表 0.1.0 条目/许可说明）、AGENTS 规则与快照、ADR 0099、memory/tasks 同步；`public-release` 重建为干净单提交。
- 怎么验证：全量 61/61；live health 0.1.0；三套 live 验收基准全过并清理；fuzz 400；check_release / final_acceptance / Node UI test 全绿；`public-release` 单提交且 LICENSE 为 BSL 1.1 + Additional Use Grant None。
- 仍差/注意：BSL 非 OSI 开源，对外不要称 open source；非生产使用免费，任何生产使用需商业授权（malwin1202@gmail.com）；BSL 会在 2030-12-31 或首次公开满 4 年（较早者）转 AGPL-3.0-or-later，这是 BSL 1.1 强制条款；商业授权合同/CLA 建议律师审阅；不宣称 0 失误/100%。
- 下一步建议：确认 BSL 参数后，用 `git push origin public-release:main` 推送到新的公开仓库；不要推本地 main 完整历史。

## 2027-01-01 · OpenCode · main（v2.6.0：公开版本号调整为 2.6.0，方案 A）

- 改了什么：版本由 0.1.0 调整为 2.6.0（AA/2.6）；`LICENSE` Licensed Work 改为 `Autonomous Audit Firm v2.6.0 and later versions`；README/README.zh-CN 当前进度、13.1、版本列表更新（2.6.0 置顶，0.1.0 标注被取代）；AGENTS 快照/License 规则/§87；ADR 0100；memory/tasks；public-release 重建并推送 GitHub。
- 怎么验证：全量 61/61；live health 2.6.0；三套 live 验收基准全过并清理；fuzz 400；check_release / final_acceptance / Node UI test 全绿；GitHub raw 文件确认版本 2.6.0。
- 仍差/注意：BSL 1.1 Additional Use Grant None，非 OSI 开源；生产使用需商业授权 malwin1202@gmail.com；2030-12-31 或首次公开满 4 年转 AGPL-3.0-or-later；外部真实数据盲测/审计师抽检仍缺；Hugging Face Space 尚未创建上传；不宣称 0 失误/100%。

## 2027-01-01 · OpenCode · main（v2.6.0，doc-only：Materiality 方法学文档）

- 改了什么：重写 `docs/materiality-methodology.md` 与 `docs/mus-methodology.md`（平台自有的 materiality 方法学：合成固定 revenue 1% + 支撑底稿 benchmark 比较/敏感性/风险矩阵；real shadow 动态候选与 settings 覆盖；MUS/随机/属性抽样方法）；README/README.zh-CN/docs/audit-methodology.md 更新链接与 4G 摘要；清理面向用户的 docs 中旧内部编号；AGENTS/memory/tasks 同步。
- 怎么验证：`python tools/check_release.py`、`python tools/final_acceptance.py` 通过；文档链接检查通过；`web/` 零改动；live health 2.6.0；public-release 单提交重建并推送。
- 仍差/注意：仅方法学文档，未改引擎口径与 UI；后续可扩展风险区间、±20% 更新、specific materiality 与前期错报表；Hugging Face Space 仍未上传；外部真实数据盲测/审计师抽检仍缺；不宣称 0 失误/100%。

## 2027-01-01 · OpenCode · main（v2.6.0，doc-only：Tax 方法学文档）

- 改了什么：新增 `docs/tax-methodology.md`（平台自有 tax 方法学：IAS 12 / IFRIC 23；当期税、应交税滚动、递延税资产负债表债务法、税务调节/ETR、税务合规与审计程序；合成 WP-36/WP-42/WP-43 + supporting tax schedule；real shadow `_tax_reconciliation` / `_deferred_tax` 与税率推导；边界与扩展方向）；README/README.zh-CN/docs/audit-methodology.md 加链接与 4H 摘要；AGENTS/memory/tasks 同步。
- 怎么验证：`python tools/check_release.py`、`python tools/final_acceptance.py`、全量测试 61/61 OK；`web/` 零改动；public-release 重建并推送。
- 仍差/注意：仅文档整理，未改引擎；real 路径税务调节/递延税仍是简化确定性模型（非完整 IAS 12 计算）；间接税/税务申报/税务专家流程未实现；不宣称 0 失误/100%。

## 2027-01-01 · OpenCode · main（v2.6.0，Tax 底稿明细补强）

- 改了什么：pp/supporting_workpapers.py 的 Tax reconciliation and compliance 支撑底稿增加 Current tax computation/tax status、Deferred tax proof、tax return/assessment/compliance 与 uncertain tax positions 明细表，并更新摘要/结论；保持 16 张 supporting workpapers、43 WP、179 procedures、26 deliverables 不变。
- 怎么验证：全量 unittest 61/61 OK；
un_pipeline --reset 后 live API /supporting-workpapers 显示 5 张税务表；check_release、
inal_acceptance 通过；web/ 零改动。
- 下一步：继续 P0 方法学与底稿缺口批次（provisions、investments/derivatives、other income、group audit）。

## 2027-01-01 · OpenCode · main（v2.6.0，P0 real-shadow 工作底稿扩展）

- 改了什么：pp/real_analytics.py 新增/增强 real-data shadow 底稿：Other income 成表；Provisions / Investments / Derivatives caption 专属程序；Derivatives 资产/负债 caption 映射；多主体场景生成 Group audit scoping and consolidation review 工作底稿（含 component auditor evidence limitation）；新增 	ests/test_real_workpaper_extensions.py。
- 怎么验证：全量 unittest 63/63 OK；check_release / final_acceptance 通过；web/ 零改动；public-release 重建并推送。
- 仍差/注意：继续 P0 的 tax 计算表/Indirect tax/Group component communication 细节与后续批次；real 路径仍是 shadow 支持，不构成审计意见；不宣称 0 失误/100%。

## 2027-01-01 · OpenCode · main（v2.6.0，P1 第一批：materiality + real 存货/费用/间接税）

- 改了什么：Materiality 支撑底稿新增 materiality update ±20% 表与 specific materiality consideration 表；real shadow 增加 Indirect tax caption 与 Inventories / Operating expenses / Indirect tax 专属审计程序；补充单测。
- 怎么验证：全量 63/63 OK；live reset 后 supporting API 显示 6 张 materiality 表；check_release / final_acceptance 通过；web 零改动。
- 下一步：继续 P1（IFRS 15 收入、未入账负债、payroll/expense by nature 明细、tax computation builder、group component communication 细节）。

## 2027-01-01 · OpenCode · main（v2.6.0，大批次：materiality update + IFRS 15/未入账负债/税/特殊行业）

- 改了什么：real shadow 增加 materiality ±20% 更新评估（planning_benchmark_amount）；settings 校验；Revenue/Trade payables/Accruals/Income tax expense 专属程序（IFRS 15、未入账负债、税重算+deferred tax）；Group 底稿增加 component instructions/reporting pack 与 component auditor response；新增 Investment properties、Biological assets、Development properties、Contract assets/liabilities、Client account funds caption 与程序。
- 怎么验证：tests/test_real_workpaper_extensions.py 扩展；全量 64/64 OK；check_release / final_acceptance 通过；web/ 零改动。
- 下一步：继续深化特殊行业专用工作底稿（房地产开发商项目成本/进度、建筑合同、生物资产估值、投资性房地产、solicitors client account）与数据模型；继续 P1/P2 通用模块。

## 2027-01-01 · OpenCode · main（v2.6.0，特殊行业专用底稿数据模型）

- 改了什么：real shadow 新增特殊行业 schedules 解析与工作底稿：development/construction project schedule、biological assets valuation、investment properties valuation、client account reconciliation；自动检测表头签名并输出进度/成本/收入/margin、公允价值与变动、租金 yield、client bank-vs-ledger difference 与 flags。
- 怎么验证：扩展 tests/test_real_workpaper_extensions.py；全量 65/65 OK；check_release / final_acceptance 通过；web 零改动。
- 下一步：继续剩余模块（税务计算表构建器/间接税申报、完整 IFRS 15 合同资产/负债明细、group 合并/组件报告包、发票/凭证级测试、docs/README 更新）。

## 2027-01-01 · OpenCode · main（v2.6.0，supplementary schedules）

- 改了什么：real shadow 增加 tax computation / indirect tax / IFRS 15 contract balances / group component reporting pack 四类 schedule 解析与工作底稿；tax computation 工作底稿结合 tax_reconciliation 与 deferred_tax 输出重算程序。
- 怎么验证：tests/test_real_workpaper_extensions.py 增加解析与工作底稿断言；全量 66/66 OK；check_release / final_acceptance 通过；web 零改动。
- 下一步：继续完善间接税/税务申报细节、合同资产/负债负债表与 Onerous contract 判断、组件报告包审计闭环、凭证级测试与文案/文档更新。

## 2027-01-01 · OpenCode · main（v2.6.0，control schedules + 细节增强）

- 改了什么：real shadow 新增 equity/dividends schedule、borrowings & covenant compliance schedule、voucher testing exceptions 工作底稿；project schedule 增加 onerous contract indicator，indirect tax 增加 implied rate，component tracker 增加 reporting exception flag。
- 怎么验证：tests/test_real_workpaper_extensions.py 扩展；全量 67/67 OK；check_release / final_acceptance 通过；web 零改动。
- 下一步：继续补完整间接税到 GL 的勾稽、合同资产/负债明细的 onerous/remaining performance obligation、component 审计结论跟踪、文档/README 更新。

## 2027-01-01 · OpenCode · main（v2.6.0，间接税勾稽 + RPO/component conclusion + docs 4I）

- 改了什么：indirect tax workpaper 增加 implied rate 与 TB 勾稽；contract schedule 增加 RPO；component tracker 增加 conclusion/exception flags；audit-methodology 新增 4I。
- 怎么验证：全量 67/67 OK；check_release / final_acceptance 通过；web 零改动。
- 下一步：继续补凭证级/税表细节与文档 README/index 同步，并保持口径稳定。

## 2027-01-01 · OpenCode · main（v2.6.0，financial + governance schedules）

- 改了什么：real shadow 新增投资、现金/定存、存货盘点估值、薪酬名册、税务 provision roll-forward、provisions roll-forward、related party、PPE movement/useful life 等专用工作底稿；docs 4I 同步。
- 怎么验证：全量 69/69 OK；check_release / final_acceptance 通过；web 零改动。
- 下一步：继续补未覆盖细节（衍生品估值/套期、股份支付/认股权证、完整 IFRS 15 交易测试等）并做文档/README 总同步。

## 2027-01-01 · OpenCode · main（v2.6.0，financial/governance/instrument schedules 完成）

- 改了什么：real shadow 新增投资、现金定存、存货、薪酬、tax/provision roll-forward、related party、PPE movement、衍生品与套期、股份支付/认股权证、收入交易测试、credit notes 专用 workpapers。
- 怎么验证：全量 70/70 OK；check_release / final_acceptance 通过；web 零改动。
- 下一步：按 Planning 与 Completion 严格分开，补 Planning 的 service organisation、management override、revenue risk、unpredictable test、EQCR planning、functional currency、cycle walkthrough/TOC；Completion 的 clearance and technical query/RDIC/release FS/billing/annual report review。

## 2027-01-01 · OpenCode · main（v2.6.0，Planning/Completion 独立专用底稿）

- 改了什么：real shadow 增加 Planning 侧 service organisation/functional currency/override & revenue risk/unpredictable tracker；Completion 侧 clearance and technical query 与 release/RDIC/billing/annual report review tracker；严格分开、分别命名。
- 怎么验证：全量 71/71 OK；check_release / final_acceptance 通过；web 零改动。
- 下一步：补未覆盖的细节并做 README/文档总同步；保持 Planning/Completion 分开。

## 2027-01-01 · OpenCode · main（v2.6.0，support schedules + consultation 合并 + EQCR）

- 改了什么：新增未入账负债/期后付款、费用按性质与 variance、Predecessor auditor/opening balances tracker；咨询相关事项已并入 Clearance and technical query tracker；全库统一使用 EQCR 术语。
- 怎么验证：全量 72/72 OK；check_release / final_acceptance 通过；术语一致性检查通过。
- 下一步：README/文档最终同步与收尾验收。

## 2027-01-01 · OpenCode · main（v2.6.0，web real UI 同步）

- 改了什么：web/real.js 增加 planning benchmark amount 设置、Overview 的 materiality update 展示、Workpapers 面板 Planning/Completion 计数；所有新工作底稿由既有动态渲染自动显示。
- 怎么验证：Node 语法检查、工具测试 test_real_ui.js 通过；check_release / final_acceptance 通过。
- 下一步：最终 README/docs 同步与收尾。

## 2027-01-01 · OpenCode · main（v2.6.0，web UI 全量同步收尾）

- 改了什么：web/real.js 增加 Planning/Completion workpaper 统计与调度说明；web/app.js supporting workpapers 文案同步新 table；所有新增 real-data schedules 已在动态 Workpapers 列表显示。
- 怎么验证：Node 语法检查 + test_real_ui.js 通过；check_release / final_acceptance 通过。
- 下一步：最终全面回归与发布检查。

## 2027-01-01 · OpenCode · main（v2.6.0，deep models + docs sync）

- 改了什么：real analytics 增加 onerous loss estimate、expected contract asset/liability、investment property income-cap 对比、derivative dollar-offset effectiveness、Black-Scholes SBP fallback 与 FV 一致性检查、biological fair value consistency；README / README.zh-CN / product / architecture / audit-methodology 同步。
- 怎么验证：全量 72/72 OK；UI 测试与发布检查通过；术语一致性检查通过。
- 下一步：最终收尾检查与外部验证（需用户材料）。

## 2027-01-01 · OpenCode · main（v2.6.0，文案统一）

- 改了什么：`app/checklists.py` 与 `web/app.js` 统一为 MUS sampling 文案；入口宏检测采用 `_has_macro_part`；设计文档统一 macro-enabled/macro 表述；Completion 咨询相关 tracker 保持严格分开。
- 怎么验证：全量 72/72 OK；Node 语法检查通过。
- 下一步：提交推送并最终确认。

## 2027-01-01 · OpenCode · main（v2.6.0，DeepSeek review 修复）

- 改了什么：按复核修复 P0/P1/P2——`Recorded` 受控词表、hedge 方向感知净抵销、统一状态词表与 limitation 分流、payroll 扣款等式、revenue 日期解析、onerous remaining provision、bearer plants 移出 IAS 41；新增 6 个反例测试；文档同步。
- 怎么验证：`tests.test_real_workpaper_extensions` 17/17；全量 unittest 78/78 OK；Node 语法/UI 测试、`check_release`、`final_acceptance` 通过。
- 下一步：已提交并重建 public-release 单提交推送。

## 2027-01-01 · OpenCode · v2.7.0（底稿结论/程序结果措辞统一）

- 改了什么：新增 `app/audit_wording.py` 并在 pipeline / isa / ifrs / supporting_workpapers / real_analytics 保存或构建底稿时统一处置语；未改任何状态、数字、证据或报告原文。
- 怎么验证：全量 84/84 OK；Node UI、check_release、final_acceptance 通过。
- 下一步：待用户确认后更新 main / 重建 GitHub 公开仓库；外部独立验证仍待材料。

## 2027-01-01 · OpenCode · v2.7.1（底稿内容缺口补齐）

- 改了什么：补齐 WP-17 walkthrough 记录、Independence partner rotation 表、File assembly release/RDIC/billing/annual report 检查、WP-27 ISA 720 程序；均为我们自己的结构与措辞。
- 怎么验证：全量 84/84 OK；Node UI、check_release、final_acceptance 通过。
- 下一步：待用户确认后更新 main / 重建 GitHub 公开仓库；外部独立验证仍待材料。

## 2027-01-01 · OpenCode · v2.8.0（一致性 + 剩余缺口 + 验收测试）

- 改了什么：修复底稿状态/程序结果/结论矛盾；补 entity-level controls、accounting policies consistency、statutory records/company secretarial；新增一致性规则与导出层测试；清理当前文档旧数字。
- 怎么验证：全量 85/85 OK；Node UI、check_release、final_acceptance、invariant_fuzz、bench_large_gl 通过。
- 下一步：main 更新到 v2.8.0 本地提交（保留备份分支）；GitHub 重建与 push 等用户确认；外部独立验证仍待材料。

## 2027-01-01 · OpenCode · v2.8.1（原始证据不可变 + 结构化状态机）

- 改了什么：停止改写程序 result；建立结构化状态机；修复 WP-07/WP-10/WP-11/WP-20/WP-23 线上回归与过期计数；FSLI 步骤 411→412；更新测试与文档。
- 怎么验证：全量 85/85 OK；Node UI、check_release、final_acceptance、invariant_fuzz、bench_large_gl 通过。
- 下一步：更新 main 单提交并保留备份；GitHub 重建与 push 等用户确认；外部独立验证仍待材料。

## 2027-01-01 · OpenCode · v2.8.2（WP-07 P&D、fail-closed、passed 单一事实源、回滚测试）

- 改了什么：修复 WP-07 P&D 语义/状态；WP-20 最终刷新真实计数与失败回滚；缺 status/passed fail-closed；passed 由 state 派生并更新 consumer；复合状态前缀。
- 怎么验证：全量 86/86 OK；Node UI、check_release、final_acceptance、invariant_fuzz、bench_large_gl 通过。
- 下一步：更新 main 单提交并保留备份；GitHub 重建与 push 等用户确认；外部独立验证仍待材料。

## 2027-01-01 · OpenCode · v2.8.3（复合状态全量合并 + 日志事务/重试修复）

- 改了什么：复合状态按规范顺序合并所有维度；最终审计日志刷新纳入 stage 完成事务，失败回滚 WP-20；已完成阶段重试自动修复 Audit_Log.json。
- 怎么验证：全量 87/87 OK；Node UI、check_release、final_acceptance、invariant_fuzz、bench_large_gl 通过。
- 下一步：更新 main 单提交并保留备份；GitHub 重建与 push 等用户确认；外部独立验证仍待材料。

## 2027-01-01 · OpenCode · v2.8.4（DB 唯一事实源 + Audit_Log.json 原子刷新/待修复）

- 改了什么：审计日志快照改为 commit 后原子替换文件，DB pending/error 可重试；下载/zip 先刷新；失败不再留下相反文件状态。
- 怎么验证：全量 87/87 OK；Node UI、check_release、final_acceptance、invariant_fuzz、bench_large_gl 通过。
- 下一步：更新 main 单提交并保留备份；GitHub 重建与 push 等用户确认；外部独立验证仍待材料。

## 2027-01-02 · OpenCode · v2.8.5（系统生成 seed）

- 改了什么（v2.8.5 初版；v2.8.6 已修正范围/分域/隔离/迁移）：运行时固定 `20251231` 全部替换为系统 CSPRNG 生成 seed 并持久化（合成数据 metadata/audit log；合成抽样 `sampling_settings`；real analytics 默认/持久化设置）；新增 seed 测试。
- 怎么验证：全量 92/92 OK；Node UI、check_release、final_acceptance 通过；reset 两次 seed 变化，抽样按保存 seed 可复现。
- 下一步：提交 main 单提交并推送 GitHub；更新 Hugging Face 静态演示快照与说明；外部独立验证仍待材料。

## 2027-01-02 · OpenCode · v2.8.6（seed 复核 P1/P1/迁移修复）

- 改了什么：MUS seed 改为 1..100,000,000 全区间（修正上 90% 截断）；MUS/随机选样 seed 分域（`sampling_settings.seed`/`.random_seed`）；合成源文件按 engagement 隔离到 `data/engagements/<id>/synthetic/`，reviewer 重算磁盘 SHA-256；旧 real `seed=20251231` 按 settings schema 2 迁移 auto；文档/facts 同步并清理旧固定 seed “当前结果”表述；tests 扩至 8 项。
- 怎么验证：全量 95/95 OK；check_release、final_acceptance、Node UI 通过；隔离/篡改测试与旧设置迁移集成测试通过；live 重建并验证 2.8.6。
- 下一步：提交 main 单提交并推送 GitHub；更新 Hugging Face 静态演示快照/说明；真实审计抽样仍只作为辅助工具，需人工判断。

## 2027-01-02 · OpenCode · v2.8.7（seed 边界修复）

- 改了什么：`synthetic._seed` 接受 100,000,000；MUS 采样层改为 `subtotal >= next_target`（相等边界选中当前项目）；方法与 README/AGENTS/文档同步；新增 ADR 0110 与旧库升级说明。
- 怎么验证：全量 97/97 OK；最大值 seed（含 reset）与 MUS 边界测试通过；check_release、final_acceptance、Node UI 通过；live 2.8.7 重建验证。
- 下一步：提交 main 单提交并推送 GitHub；更新 Hugging Face 静态演示快照/说明；外部独立验证仍待材料。

## 2027-01-02 · OpenCode · v2.8.8（工作底稿标签左对齐）

- 改了什么：`web/styles.css` 的 `.isa-tag` 增加 `text-align: left`（并修正 `test_02` 固定 `selected_count==20` 的随机脆弱断言），修正 workpaper 名称按钮换行后浏览器默认居中；新增 ADR 0111，文档同步到 2.8.8。
- 怎么验证：Playwright/Edge 检查 `.isa-tag.tag-link` computed `textAlign=left`；全量 97/97 OK；check_release、final_acceptance、Node UI、fuzz、benchmark 通过；live 2.8.8 重建验证。
- 下一步：提交 main 单提交并推送 GitHub；更新 Hugging Face 静态演示到 2.8.8。

## 2027-01-02 · OpenCode · v2.8.9（源码 SPDX 头与 DMCA 模板）

- 改了什么：61 个源码/前端/脚本/HTML/CSS 文件与 HF 静态源添加 SPDX/版权头；新增 `docs/dmca-evidence-takedown-template.md` 并从 monitoring/README 链接；ADR 0112；版本 2.8.9。
- 怎么验证：compileall、Node --check、全量 97/97；check_release、final_acceptance、Node UI、fuzz、benchmark 通过；live 2.8.9 验证。
- 下一步：提交 main 单提交并推送 GitHub；同步 Hugging Face 静态演示到 2.8.9。

## 2027-01-02 · OpenCode · v2.8.10（公开文档脱敏清理）

- 改了什么：移除公开仓库文档中个人聊天语境下的审阅对象/宣传对比表述，改为中性措辞；ADR 0113；版本 2.8.10。
- 怎么验证：全仓检索无残留；全量 97/97；check_release、final_acceptance、Node UI、fuzz、benchmark 通过。
- 下一步：提交 main 单提交并推送 GitHub；同步 Hugging Face 静态演示到 2.8.10。
