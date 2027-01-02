# 技术架构

> 最后核对：2027-01-02（v2.8.10）。适用于 `D:\Projects\autonomous-audit-firm` 独立仓库。

## 1. 技术栈与约束

- Python 3.12 标准库（`http.server` + `sqlite3` + `hashlib` + `zipfile` 等）+ 唯一第三方运行时依赖 `python-docx`。
- 不引入 FastAPI / Flask / openpyxl / reportlab；XLSX 用自写 `app/xlsx.py`，PDF 用自写 `app/pdfwriter.py`。
- 前端零构建：`web/index.html` + `web/styles.css` + `web/app.js`（`/workspace` Partner Command Center，`window.App`）与 `web/home.html` + `web/home.css` + `web/home.js`（`/` Clients & Engagements 首页 + 4 步上传向导）；`.isa-tag` 显式 `text-align: left`（v2.8.8），换行的工作底稿标签每行左对齐。
- 流水线计算是**本地确定性引擎**：Python 规则 + 算术 + SQLite，运行时**不调用在线大模型**；合成源数据与抽样 seed 由系统在 seed/reset（以及 real analytics 首次计算）时生成并记录，之后按保存的 seed 可复现。每个 engagement 的合成源文件隔离保存于 `data/engagements/<id>/synthetic/`，reviewer 复核时重算磁盘 SHA-256。
- 服务端对静态文件返回 `Cache-Control: no-store`，改前端刷新即生效。

## 2. 目录地图

```
D:\Projects\autonomous-audit-firm\
├─ AGENTS.md / README.md / .gitignore
├─ docs/           产品设计、架构、审计方法论、ISA 映射、ADR 决策记录、docs/design/ 入口设计稿
├─ memory/         精简事实、决定索引、用户偏好（不是聊天记录）
├─ tasks/          current.md（当前任务）+ handoff.md（append-only 交班记录）
├─ app/            后端源码（Python 包，相当于 src）
├─ web/            前端源码（index.html / styles.css / app.js）
├─ tests/          端到端/HTTP 测试（97 项：test_audit_engine.py / test_real_workpaper_extensions.py / test_system_seeds.py）
├─ scripts/        预留脚本目录（空）
├─ data/engagements/<id>/synthetic/ 48 个合成源文件（系统 seed 本地生成；Git 忽略；按 engagement 隔离）
├─ data/audit_firm.db  运行库（Git 忽略；当前只含最新合成演示 engagement：43 WP / 25 交付物 / jurisdiction）
├─ artifacts/engagement_<id>/  生成的交付物（Git 忽略；当前合成演示 engagement 有 26 个文件，含 Audit_Annotations.xlsx 与 4 个方法学 workbook）
├─ audit_platform.py  start / stop / status（桌面 .bat 调用）
├─ run_pipeline.py / run_server.py / mcp.example.json / requirements.txt
└─ start_audit_platform.bat / stop_audit_platform.bat
```

> 代码保留 `app/`、`web/`、`tests/` 原名而不塞进 `src/`，避免破坏 97 项测试、导入路径、MCP 配置和桌面启动脚本。

## 3. 后端模块（`app/`）

| 模块 | 职责 |
| --- | --- |
| `synthetic.py` | 确定性合成客户数据生成（Northstar Precision Industries Ltd，营收 USD 18,000,000） |
| `ingest.py` | engagement seed、48 个文档登记与 SHA-256、源数据导入；v2.8.6 合成源文件按 engagement 隔离到 `data/engagements/<id>/synthetic/`，新机构/重置不覆盖旧文件 |
| `db.py` | SQLite schema、轻量迁移、哈希链审计日志与校验；v2.8.5/v2.8.6 `sampling_settings(engagement_id, seed, random_seed, created_at)` 分别持久化系统生成的 MUS / 随机选样 seed（含旧库补列） |
| `stages.py` | 11 个阶段的有序定义 |
| `engine.py` | 确定性审计程序（异常检测、抽样、函证、调整建议） |
| `statements.py` | 管理层 IFRS 风格报表（2025 + 2024 比较列）、19 条纯管理层附注（无审计注记）、10 项勾稽检查（含 1 Jan 2024 期初与 2024 现金流闭合）、`audit_annotations` 单独返回 |
| `pbc.py` | PBC 双代理对账台：30 条请求、schedule、TB/GL 对账、消息线程、证据、`unit` / `follow_up_ref` |
| `controls.py` | 控制测试：20 项控制、风险联动、无效控制与进一步程序 |
| `jetest.py` | 96 条手工日记账 × 10 规则全量分析、命中矩阵、证据 |
| `scorecard.py` | 风险覆盖率记分卡：风险 → 控制 → 程序 → 证据 → 结论闭环（保存为 WP-14） |
| `fsli.py` | FSLI 工作底稿结构：21 张单一 FSLI 底稿（WP-03/04/28/05/29/30/06/31/07 + WP-32..43；`statement_type` P&L/BS）的 lead schedule（Debit/Credit、正常余额、Dr/Cr 算术）、4 段长文 analytical review narrative、analytics、disclosure、`validate()` |
| `fsli_procedures.py` | WP-32..43（12 张补齐的 FSLI 底稿）的 8 条 detailed procedures 数据（name / result / evidence / outcome） |
| `sampling_tools.py` | v0.10.0 / v0.11.0 / v2.8.6 / v2.8.7：抽样工具：`mus_select`（两 strata 系统 MUS，Decimal，R∈1..100,000,000 均匀映射完整 (0,J]，采样层命中条件 `subtotal >= next_target`）、`mus_evaluate`（点估计投影）、`random_select`（seeded SHA-256 排名）、`attribute_plan`（二项分布属性抽样计划）、`build_sampling_report`（96 条手工日记账，n=20；MUS seed 与随机选样 seed 分别由系统生成并持久化在 `sampling_settings.seed` / `.random_seed`；interval 159,635.30，1 certainty + 18/19 sampled；U1/选中项/覆盖率随系统 seed 变化） |
| `fsli_detailed.py` | v0.9.0 / v2.8.1：21 张 FSLI 的 P&D work steps（5 条/张）与 additional detailed tests（4–7 条/张），每步带 `phase` / `assertion`；`merge(ref, procedures)` 在 `pipeline._save_workpaper` 中合并；WP-07 limitation split 后合计 412 步 |
| `audit_wording.py` | v2.8.4：底稿结论收口与结构化状态机（原始 result 不可变；`normalise_procedures` 只补显式 status/state 并派生 passed；缺失 status 与 passed 为 Unclassified/limitation fail-closed；`derive_overall_status` 按固定规范顺序全量合并所有状态维度（Passed / Reviewed / 显式 Reviewed 后缀））；由 pipeline / isa / ifrs / supporting_workpapers / real_analytics 在保存或构建底稿时调用，不改金额、计数或证据 |
| `entry.py` | 入口层：本地 uploads 安全解析（CSV/TSV/XLSX、PDF/DOCX/PPTX/TXT、v0.22 图片 png/jpg/jpeg/tif/tiff/bmp、ZIP 解包）、SHA-256、校验、draft/commit、`data/uploads/`、`GET /api/home`；路由 `/api/entry/*`；v0.15：`_xlsx_all_sheets` 读全部 sheet（每 sheet ≤20,000 行，拒宏）、`_xlsx_rows` 按 sheet 名 + 表头打分选主表（TB 优先）、`_analyze_table` 识别 `management_accounts`、validate 按整本工作簿判断 TB/GL 并提示 `N worksheets read`、模板包含 MA / bank statement / inventory listing 模板；TB/GL 启发式识别（跳过 total 行；GL 不做 TB 平衡 blocking）；**v0.25** `invalidate_analytics(conn, draft_id=?, engagement_id=?)`（update_draft / add_upload / delete_upload 后清除 entry_analytics 缓存）；**v0.26** `_parse_tb` 科目带 `class_source / class_confidence / class_reason`；**v0.27** 新表 `entry_candidate_dispositions`、`entry_sampling_findings`；**v0.29** `DATASET_LABELS["bank_reconciliation"]`、文件名 / 表头识别 bank_reconciliation（先于 bank_statement）；**v0.30** `DATASET_LABELS["lease_schedule"]`、识别 lease schedule；**v0.31** `DATASET_LABELS["subsequent_receipts"]`、识别 customer receipts |
| `real_analytics.py` | **v0.13.0 → v2.8.0** 真实数据影子审计分析（独立于合成 pipeline，**ENGINE_VERSION 61**）：v0.13 文档登记、TB 解析与关键数字、materiality 候选、GL journals / manual 识别、TB↔GL 勾稽、JE 10 规则、MUS 选样、exception candidates；v0.14 `_build_statements`、`_build_workpapers`、`_build_risks`、`_build_data_requests`（PBC-R01..R15）、`_build_review`、`memo_docx`；v0.15 多 sheet 读取（`_load_uploads` / `_detect_dataset` per-sheet）、`_parse_tb` prior 列与先期 TB、`_statement_core` + `_build_cash_flow`（比较期 + 间接法 CF）、`_parse_management_accounts`（`_MA_KEYS`）、`_analyze_supporting_datasets`（bank / AR / inventory / PPE / payroll / related party）、`_map_evidence`（`_EVIDENCE_GROUPS`）、candidates `MA-TB` / `SUP`、workpapers `evidence_files`、review 10 checks、`Real_Data_Analytics.xlsx` **19 sheets**；**v0.16** `_ppe_rollforward` + `_build_cash_flow(..., ppe=...)`（PPE 登记簿 additions / proceeds、净额列示 PPE 的 TB 用 Δ净 PPE + 折旧、`cash_flow.ppe`、`statements.ppe_rollforward` / `cost_basis`）、PPE `components` 分项勾稽（cost / accumulated depreciation / NBV）、MA 多列（`_ma_col_role` + `_tb_map_from`，current / prior / budget / variance，`prior_comparisons` + 前期 `MA-TB` candidates）、证据内容关键词匹配（`_EVIDENCE_CONTENT` + `_excerpt`，`_map_evidence → (mapping, hits)`，documents `text_excerpt` / `content_hits` / `mapping_basis`，workpapers `evidence_content_hits`）；**v0.17** 函证回函表格解析匹配（`_confirmation_type` + `_parse_confirmation_replies` → `confirmations` / `CONF` candidates / 风险 / 第 11 项 review check）与有限自动附注草稿（`_build_notes` → `notes`，N-01 Basis + 非零 caption 附注，PPE / 应收 / 现金 / 所得税等），`_sheets` 21 sheets（+ Confirmations、Draft Notes）；**v0.18** AP ageing 数据集对比 / AP 回函匹配、函证控制列（sent / due / reply date、days_to_reply、replied_late、method、alternative_procedures）与 `Alternative procedures` 状态、`confirmations.control`、`_build_sufficiency`（数据充分性 shadow 指标 + ISA 705 提示 → `sufficiency`）、`request_letter_docx`（客户请求函 DOCX）、附注新增 Retained earnings / Operating expenses / Cash CF 行 / 按 AR/AP 类型分开的回函摘要，`_sheets` 22 sheets（+ Sufficiency）；**v0.19** 多主体合并（`_parse_group_structure` / `_parse_fx_rates` / `_parse_eliminations` / `_translate_accounts` / `_build_consolidation`：实体匹配、FX 折算 + CTA、抵销分录 + 平衡 check、NCI、合并 SFP/P&L/checks → `consolidation`；合并附注 N-15）、XBRL 草稿（`_xbrl_pl_facts` / `_xbrl_sfp_facts` / `_xbrl_info` / `xbrl_instance` → `result.xbrl`；`/instance.xbrl`），`_sheets` 23 sheets（+ Consolidation）；**v0.20** `_normalize_table`（preamble 表头 / 空行列规范化）、`_table_scale`（TB '000 / millions 缩放）、`_classify_dataset`（内容级评分分类 confidence / reasons / candidates）、`_extract_document_facts`（证据文本金额 / 比率 / 发票号抽取）、`_parse_adjustments` + `_apply_adjustments`（CJE / RJE → pro forma adjusted statements / changes）、`_compute_ratios` / `_ratios_block`（12 比率 current / prior），`_sheets` 26 sheets（+ Document Facts、Adjusting Journals、Ratio Analysis）；**v0.21** `_analytical_review`（波动分析：PM + 15% 标记）、`_match_sample_support`（MUS 抽中 journal 与文档事实按金额 / 发票号匹配 → vouched / vouch_gap）、payroll 附注（Employee benefits (payroll register)），`_sheets` **27 sheets**（+ Analytical Review）；**v0.22** `_xbrl_validation`（XBRL 草稿 13 项本地结构检查 → `xbrl.validation`、summary `xbrl_validation_ok / xbrl_checks_passed / xbrl_checks_failed / xbrl_checks_total`、Summary sheet 行、memo 段）、documents 增 `ocr / ocr_engine / llm_suggestion`；**v0.25** `_uploads_fingerprint`（sha256/status/stored_rel/text length）+ `result.uploads_fingerprint` 缓存指纹、`other_income` class / `pl.other_income`、Finance charges→finance、possible_match/pending_vouching 重命名、cash_flow.estimated/within_trivial_tolerance 严格平衡、quick ratio 扣预付款；**v0.26** `_parse_document_financials`（证据文本逐行金额解析 + `_tb_map_from` 比较 + DOC-FS candidates）、`_classify_account_detail`（class_source / confidence / reason）、`_mapping_quality`、`_apply_account_overrides` + settings.account_overrides、`Document Financials` sheet → **28 sheets**；**v0.27** `_apply_workflow`（叠加 `candidates[].disposition` / `disposition_summary` 与 `sampling_evaluation`）、`update_candidate_disposition` / `update_sampling_findings`（API `POST …/candidates/{ref}/disposition`、`POST …/sampling/findings`）、`_sampling_evaluation`（`sampling_tools.mus_evaluate`，certainty 实际 + sampled tainting×interval，结论等级 pending/not_compared/below_trivial/below_performance/below_overall/at_or_above_overall）；**v0.28** `_extract_document_facts` 增 date/party facts、`_match_sample_support` 多要素（amount/identifier/date ±45d/party token）→ `support_matches[].element`、`match_elements`、`match_strength`（Strong/Partial/None）、sampling/summary `strong_matches / partial_matches`、`_depreciation_recalc`（PPE register 直线法 expected vs TB depreciation；DEP-RECALC candidate）、`Substantive Tests` sheet → **29 sheets**；**v0.29** `_inventory_nrv`（qty × unit_cost vs NRV；INV-NRV candidate）、`_ecl_indication`（AR ageing illustrative rates；AR-ECL candidate）、`_bank_reconciliation`（bank_reconciliation 数据集；adjusted bank vs book；BANK-REC candidate）、inventory supporting total qty×unit_cost；**v0.30** `_revenue_cutoff` / `_lease_recalc` / `_tax_reconciliation` / `_going_concern` / `_subsequent_events`、`report_drafts_docx`（管理声明 / 管理建议书 / KAM 草稿）、`settings.statutory_tax_rate`；**v0.31** `_subsequent_receipts`（post year-end receipts 匹配 AR ageing）、`_build_ifrs_disclosures`（D-01..D-10 披露草稿大纲 + missing 清单）、`IFRS Disclosures` sheet → **30 sheets**；**v0.32** 分层合并有效持股（`effective_pct` 递归 / 间接 NCI / `subsidiary (indirect)`）、`consolidation.goodwill` 备忘（acquisition_cost / fair_value_net_assets 可选列）、`_normalize_table` 两行跨列表头合并、`_ma_col_role` 忽略 % 列；**v0.33** `settings.ecl_rates` 可配置 ECL 矩阵、`_misstatement_summary` ISA 450 式未更正错报汇总指标（accepted + projected → combined，与 materiality 比较分级）；**v0.34** `_kam_topics` + `audit_report_draft_docx`（ISA 700 式草稿，永不签字不发表意见）；**v0.35** `_doc_footer` 交付物追溯 footer、Boundary provenance、`audit_pack_zip`（一键 ZIP + manifest sha256）；**v0.36** 自动收购抵销（母公司投资抵销 / 商誉入账 / 负商誉 bargain purchase gain / consolidation elimination reserve）；**v0.37** 合并现金流量表（上年集团 TB → 间接法估算，`_apply_acquisition_eliminations` 共用）；**v0.38** `_deferred_tax`（temporary_differences × statutory rate → DTA/DTL/net）；**v0.39** 收购 FV uplift（PPE / 存货 uplift、后续折旧、存货释放、NCI 调整）；**v0.40** full goodwill（NCI 公允价值）+ 分步收购（原持有权益 remeasurement）；**v0.41** 联营 / 合营权益法 + intercompany 未实现利润抵销；**v0.42** `settings.policy_overrides` 会计政策文本（缺省显式占位）；**v0.43** `_judgements_and_estimates` 重大判断与会计估计附注 + `settings.judgements_estimates`；**v0.44** `_eps_and_share_based` EPS + 股份支付披露；**v0.45** segments / revenue disaggregation / related party transactions / contingencies / financial risk / group & business combination notes / deferred tax detail；**v0.46** IFRS missing 动态状态；**v0.47** 折旧方法；**v0.48** 三阶段 ECL；**v0.49** delivery / nrv_evidence / going_concern_inputs / ROU split / tax breakdown；**v0.50** MUS 简化 Stringer 上限；**v0.51** 拟议分录 + pro forma；**v0.52** `_normalize_table` 多级表头 / 重复页表头 / 前向填充；**v0.53** `_pdf_tables_bytes` / `_docx_tables_bytes`；缓存于 `entry_analytics` |
| `local_ai.py` | **v0.22.0** 本机可选 AI 适配器（opt-in，默认关闭；`data/local_ai.json` / env `AAF_LOCAL_AI_OCR` / `AAF_LOCAL_AI_LLM`）：`extract_pdf`（PyMuPDF 文本层 → 扫描页 Tesseract OCR，≤8 页 150 dpi）、`ocr_image`、`llm_generate` / `llm_suggest`（Ollama loopback `/api/generate`，JSON 文档类型建议）、`status` / `save_config`；CLI `audit_platform.py local-ai ...`；输出仅 assistive leads，不是审计证据；**v0.23.0** 平台自管理服务生命周期：`ollama_path` / `ensure_llm_server`（start 或首次调用自动拉起 loopback `ollama serve`，复用已有实例，pid 写 `data/.ollama.pid`）/ `stop_llm_server`（只停平台自启进程）/ `managed_llm_pid`；`audit_platform.py start|stop|status` 联动；`local-ai start-llm-service|stop-llm-service`；**内置 OCR**：`BUNDLED_OCR_DIR=ROOT/runtime/tesseract`（gitignore）、`bundle_ocr()` 复制 Tesseract 最小运行时（86 files / 173.7 MB：exe + DLL + tessdata eng/osd + configs）、`tesseract_path()` 优先内置副本、`status().ocr` 增 `bundled / bundled_path / system_path`、CLI `local-ai bundle-ocr`；OCR 无后台进程；**v0.24** `_spawn_ollama()` 抽出、`setup_plan()`（只读 ocr / llm / ready / actions / guidance）、`setup_local_ai(install)`（默认自动 bundle + 拉起 / 复用 Ollama + 仅启用就绪适配器；`--install` 在 Windows 用 winget 装 Tesseract / Ollama 并 `ollama pull`；非 Windows 给指引）、CLI `local-ai setup [--install] [--model <name>]` |
| `web/real.html` / `real.js` / `real.css` | **v0.14.0 → v0.20.0** 真实分析工作台 `/real?id=<id>`：Overview（settings 重算 + cash flow / management a/c / mapped evidence / data sufficiency / draft notes / confirmations chips）、Financial Statements（Prior year 列、Cash flow + PP&E source 行、Management accounts agreement（Period 列 + Columns detected）、Supporting datasets agreement、External confirmations（Sent / Replied / Late / Alternative procedures + Control 行）、Draft notes（逐注折叠）面板）、Workpapers（Mapped evidence + Content matches）、Risk & Exception Candidates、Journal Analytics & Sampling、Data Requests（Data sufficiency & scope-limitation indicators 面板 + Download client request letter (.docx) 按钮 + 15 项清单）、Review & Report、Files（Mapped FS groups、Mapping basis、Content keyword hits）；下载 xlsx / docx（memo / request letter）/ json |
| `isa.py` | ISA 方法论：39 项 ISA/ISQM 目录（mapping + execution：performed/simulated/considered/partial/not_performed/not_applicable；`EXECUTION_BY_CODE`）、7 个 ISA 阶段（v0.21.0 显示顺序：Acceptance → Planning → Risk → Fieldwork → **Reporting → Quality Review & Sign-off → Completion**；`programme.py` `phase_order` 同步）、43 张 WP 元数据、WP-15..WP-31、ISA 矩阵（mapping/execution 分列，0 unmapped）、计划矩阵、抽样、完成清单、签字册、`build_methodology`、法域中立 |
| `ifrs.py` | IFRS 与 IFRIC/SIC 合规层：61 项目录（41 准则 + 20 解释，含生效日）、`build_ifrs_compliance`（WP-22）、`ensure_ifrs_workpaper`、6 行 `statement_map`、compliant / exception / consequential / enhancement 语义、`summary_for_overview` |
| `programme.py` | 审计程序与工作流：179 项程序登记（type / assertions / risks / ISA / population / selection / result / outcome / evidence / conclusion）、11 阶段 workflow、8 道质量门、6 角色、12 项 RACI、6 步复核闭环、8 项认定覆盖矩阵、`summary_for_overview` |
| `checklists.py` | 中性方法学库（v0.8.0；v0.11.0/v0.12.0 更新）：**Planning 与 Completion 分开**。Planning 4 packs / 40 项（24/8/2/1/4/1，gaps 12；S-09 time budget = not_applicable）+ 5 系列底稿功能框架（43/43）；Completion 3 packs / 32 项（12/9/4/4/0/3，gaps 20）+ 30 项 IFRS 披露清单；8 项确定性强化 ST-01..ST-08；R-01/R-04 含气候相关考量。`build_checklists`、`planning_view`、`completion_view`、`static_summary` |
| `supporting_workpapers.py` | 16 张 标准文件命名 supporting workpapers（v0.11.0；v0.12.0 起 47 条证据记录、prepared/reviewed/date 字段）：Independence / Planning & fraud / ITGC / Accounting estimates / Going Concern / Consultation / File assembly / Final analytical / Cash flow workings / Lease & IBR / Related party / Tax / Intangible / External confirmations / Prepayments & expense / Materiality & risk（含气候 4 问）。`build_supporting_workpapers`、`ensure_supporting_evidence` |
| `reviewer.py` | 独立 Reviewer：异常级 7/7 + 全量 135/135 证据复核（含 `Supporting workpapers` 47）、materiality 重算、汇总错报、8 项 checks、10 条 notes、`assurance`；v2.8.6 起同时实际读取磁盘源文件重算 SHA-256 并与登记 `documents.sha256` 比对（缺失/覆盖/篡改 fail） |
| `reporting.py` | ISA 700/705 草案意见（`_opinion_wording` 确定性分支；scope-limitation 判定；叙述式 basis 无内部代码；KAM 无底稿名；无 Other Matters；完整责任段；日期格式）、执行摘要（含分开的 planning checklists 与 completion checklists 摘要行）、Partner Review Pack（含 `planning_checklists` / `completion_checklists`）、`build_management_letter`（含 internal_follow_up） |
| `pipeline.py` | 阶段编排（intake → … → partner_pack）、底稿 WP-01..WP-43（21 张 FSLI 独立底稿，`fsli_detailed.merge` 合并后 17–22 条 detailed steps 含 evidence / phase / assertion）+ ISA 阶段调用 `isa.ensure_stage_workpapers`（WP-15..WP-27）、审计日志、合伙决策 |
| `docgen.py` | DOCX/PDF blocks 生成（Review Pack 24 节含第 17 ISA 映射与边界、第 19 IFRS 清单、第 20 Audit Programme、第 21 FSLI、第 22 Planning Checklists、第 23 Completion and Quality Management Checklists、第 24 Supporting Workpapers；审计报告草案按 ISA 700 结构 / 管理建议书草稿含 Internal Follow-up / 策略与完成备忘录；`_save_doc` 清除模板东亚字体） |
| `xlsx.py` / `pdfwriter.py` | 自写 OOXML XLSX 生成器 / 最小 PDF 1.4 生成器 |
| `exports.py` | 26 个交付物生成（含 `Audit_Annotations.xlsx`、`Financial_Statements.xlsx` 8 sheets：Read Me + 2025/2024 比较列、`Planning_Checklists.xlsx`、`Completion_Checklists.xlsx`、`Quality_Management_Compliance.xlsx`、`IFRS_Disclosure_Checklist.xlsx`）、manifest、`Audit_Log.json` 刷新（含 `IFRS_Compliance_Checklist.xlsx` 61 项、`Audit_Programme.xlsx` 10 sheets） |
| `service.py` | 读模型（overview / methodology / ifrs / planning-checklists / completion-checklists / workpapers / exceptions / pbc / controls / je / scorecard / statements / review pack / audit log） |
| `server.py` | 本地 HTTP API + 静态文件服务（`ThreadingHTTPServer`，默认 `127.0.0.1:8765`）；v0.22 增 `GET /api/local-ai/status`；**v0.25** POST commit 成功后自动 `real_analytics.get_analytics(refresh=True)`（异常不影响 commit）；**v0.27** 增 `POST /api/entry/engagements/{id}/candidates/{ref}/disposition`、`POST /api/entry/engagements/{id}/sampling/findings`；**v0.30** 增 `GET /api/entry/engagements/{id}/report-drafts.docx` |
| `supporting_workpapers.py` | v0.11.0 / v0.12.0：16 张 标准文件命名 supporting workpapers（`NPIL - ... 2025`）：independence、planning discussion/fraud、ITGC、accounting estimates、going concern、consultation、file assembly、final analytical review、cash flow workings、lease/IBR、related party checklist、tax reconciliation、intangible valuation、external confirmations、prepayments/expense support、materiality/risk assessment（含气候 4 问）；11 addressed / 0 partial / 5 exception；47 条 supporting evidence + prepared/reviewed/date |
| `mcp_server.py` | 标准 stdio MCP Server（26 个工具） |
| `audit_platform.py`（仓库根） | 一键启停：`start` 后台启动并打开浏览器、`stop` 释放 8765、`status` |

## 4. 流水线（11 阶段）

1. `intake` — Intake & Data Validation
2. `planning` — Planning & Materiality
3. `risk` — Risk Assessment
4. `fieldwork_cash` — Cash & Bank
5. `fieldwork_revenue` — Revenue & Receivables
6. `fieldwork_purchases` — Purchases & Payables
7. `fieldwork_ppe` — PPE & Depreciation
8. `fieldwork_payroll_rp` — Payroll & Related Parties
9. `statements` — Financial Statements & Disclosure
10. `review` — Independent Review（先跑 JE / Controls / PBC / Scorecard，再 Reviewer）
11. `partner_pack` — Partner Review Pack（草案意见、Pack、26 个交付物、等待人类合伙人决定）

阶段幂等：已完成的阶段再次调用 `run` 不会重复执行；每个阶段开始/结束写入 `audit_log`。

## 5. 数据层（SQLite：`data/audit_firm.db`）

表：`meta`、`engagements`（含 `jurisdiction`，默认法域中立配置）、`documents`、`dataset_rows`、`tb_rows`、`gl_entries`、`planted_errors`、`risks`、`workpapers`、`exceptions`、`evidence`、`supporting_evidence`、`audit_log`、`artifacts`、`pipeline_runs`、`review_packs`、`partner_decisions`、`stage_runs`、`pbc_requests`、`pbc_messages`、`controls`、`je_results`、`entry_drafts`、`entry_uploads`、`entry_engagements`、`entry_analytics`（入口上传向导与真实数据 Phase 1 分析，lazily created）。

- 证据 135 条 = 异常 7 + PBC 30 + 控制 20 + JE 31 + **supporting workpapers 47**；每条记录 dataset、locator、摘录、`document_sha256`；`supporting_evidence` 表记录 workpaper_name / assertion / evidence_id。
- 审计日志 26 条，`hash = SHA-256(prev_hash | ts | actor | action | details)`，首条 `prev_hash = GENESIS`。
- 数据库**不要手改**；用 `python run_pipeline.py --reset` 重建。

## 6. HTTP API（`app/server.py`）

| 方法与路径 | 说明 |
| --- | --- |
| GET | `/`、`/home` → `web/home.html`（Clients & Engagements 首页）；`/workspace` → `web/index.html`（Partner Command Center）；`/home.js`、`/app.js`、`/styles.css` 等静态文件（`no-store`） |
| GET | `/api/home`；`POST/GET/PATCH/DELETE /api/entry/drafts[/{id}]`、`POST /api/entry/drafts/{id}/files`、`DELETE /files/{upload_id}`、`POST /validate`、`POST /commit`、`GET /api/entry/engagements/{id}`、`GET/POST /api/entry/engagements/{id}/analytics`、`GET /api/entry/engagements/{id}/analytics.xlsx`、`GET /api/entry/engagements/{id}/memo.docx`、`GET /api/entry/engagements/{id}/analytics.json`、`GET /api/entry/templates/pbc-pack`（committed 草稿/文件 PATCH/DELETE → 409）；页面 `/real`（真实分析工作台） |
| GET | `/api/health` → `{"status":"ok","service":"autonomous-audit-firm","version":"0.12.0"}` |
| GET | `/api/info`、`/api/mcp-info`（26 个 MCP 工具） |
| GET | `/api/engagements` |
| GET | `/api/engagements/{id}` 及子资源：`/overview`、`/methodology`、`/ifrs`（或 `/ifrs-compliance`）、`/programme`、`/planning-checklists`（或 `/checklists`）、`/completion-checklists`、`/sampling-tools`（或 `/sampling`）、`/supporting-workpapers`（或 `/supporting`）、`/workpapers`、`/workpapers/{wp}`、`/exceptions`、`/pbc`、`/controls`、`/je-analysis`、`/scorecard`、`/statements`、`/review-pack`、`/audit-log`、`/artifacts` 等（`app/server.py` 中 `GET` 路由） |
| POST | `/api/engagements/seed`、`/api/engagements/{id}/reset` |
| POST | `/api/engagements/{id}/run`（全量或续跑）、`/api/engagements/{id}/stages/{stage}/run` |
| POST | `/api/engagements/{id}/partner-decision`（仅记录决定，永不签字；无 Review Pack 时拒绝） |
| GET | `/api/artifacts/{artifact_id}/download` |

错误输入返回 400；未知资源 404；响应 JSON 统一 `application/json; charset=utf-8`。

## 7. MCP 工具（25 个）

只读：`engagement_list`、`engagement_overview`、`planning_checklists_get`、`completion_checklists_get`、`materiality_get`、`workpapers_list`、`workpaper_get`、`exceptions_list`、`evidence_get`、`statements_get`、`review_pack_get`、`audit_log_verify`、`pbc_list`、`controls_list`、`je_analysis_get`、`scorecard_get`、`methodology_get`、`isa_compliance_get`、`ifrs_compliance_get`、`programme_get`、`sampling_tools_get`、`supporting_workpapers_get`。

写/执行：`engagement_seed`、`pipeline_run`、`stage_run`、`partner_decision_record`（仅记录人类决定，不签字）。

- 传输：stdio JSON-RPC；工具错误以 `isError: true` 返回；未知方法 `-32601`。
- 配置示例见 `mcp.example.json`（已指向 `D:\Projects\autonomous-audit-firm`）。

## 8. 启动、测试与验证

```powershell
python audit_platform.py start | stop | status
python -m unittest discover -s tests -t .          # 39 项，约 42–50 秒
python run_pipeline.py --reset                     # 重建最新 engagement（保留同一编号）
python run_pipeline.py --json                      # 机器可读结果
python -m app.mcp_server                           # stdio MCP
```

修改后必做：`ast.parse` / `py_compile` → `node --check web/app.js web/home.js` → 42/42 测试 → 改了流水线则重跑核对 43 WP / 179 程序 / 25 交付物（含 `Audit_Annotations.xlsx` 与 4 个方法学 workbook、Review Pack 第 22/23 节与 `Audit_Programme.xlsx`）→ 改了后端 `stop` 再 `start`、改了前端刷新浏览器验证（18 视图、无横向溢出）→ 校验 UTF-8 无 BOM。

## 9. 安全与数据边界

- 仅监听 `127.0.0.1`；无登录、无外网请求、无遥测。
- 核心合成演示只使用本地由系统 seed 生成、按 engagement 隔离的 `data/engagements/<id>/synthetic/` 合成数据（Git 忽略；旧 `data/synthetic/` 停用）；入口上传向导（v0.6.0 已实现，ADR 0013）允许用户选择真实客户数据，只保存到本机 `data/uploads/`（v0.55.0 起已加入 `.gitignore`）并做 intake 登记/校验与影子分析（`app/real_analytics.py`），**不运行合成 pipeline**、不调用云端或外部 AI；原始 committed 草稿/文件记录不可修改/删除（409）。可选本机适配器 `app/local_ai.py`（Tesseract OCR / loopback Ollama LLM）默认 opt-in、仅本机运行（LLM 端点强制 loopback 127.0.0.1），输出为机器识别文本或 assistive 草稿建议；v0.55.0 起可选本地 LLM 发票字段抽取（`settings.llm_field_extraction`）同样强制 loopback 与正则回退，且不进入数值程序（ADR 0066）。
- 不把 `data/audit_firm.db`、`artifacts/`、`data/engagements/`（系统 seed 本地生成）、`data/synthetic/`、密钥和个人文件提交进 Git；`web/`、`app/` 与交付物保持中性英文、法域中立的平台自有文案，不含密钥内容（v0.8.0 起）。
- 系统永不自动签字：`partner_decision_record` / `/partner-decision` 只记录 `approved` / `returned` / `rejected`，草案文件永远带 `DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION`。
- `ingest.reset_engagement(conn, id)` 删除并以**同一 id** 重新 seed（编号稳定）；新建（无 id）才由 SQLite 自增。
- 前端整体 `html { zoom: 1.10; }`（用户要求共放大 10%）；主题天空蓝（`--bg #eaf4ff`）。

## 10. 真实数据分析引擎近期版本索引（GOAL 批次，截至 v0.55.0）

- `ENGINE_VERSION = 43`（`app/real_analytics.py`），30 个交付工作表（`Real_Data_Analytics.xlsx`），`audit-pack.zip` 8 条目 + manifest SHA-256；合成 pipeline 与合成演示固定口径独立、不受影响。
- v0.48.0（engine 32）IFRS 9 三阶段 ECL（ADR 0058）；v0.49.0（engine 33）M4.3–M4.7 实质性程序包（ADR 0059）；v0.50.0（engine 34）MUS Stringer 上限（ADR 0060）；v0.51.0（engine 35）拟议调整分录与 pro forma 过账（ADR 0061）；v0.52.0（engine 36）多级表头/重复表头/前向填充（ADR 0062）；v0.53.0（engine 37）PDF/DOCX 表格入分析（ADR 0063）；v0.54.0（engine 38）OFX 文本元数据（ADR 0064）；v0.54.1 50k 行基准（ADR 0065）；v0.55.0（engine 39）可选本地 LLM 发票字段抽取 + 正则回退（ADR 0066，assistive、不进数值程序）。

- v0.56.0（engine 40）扫描 PDF OCR 版面恢复（ADR 0067）：Tesseract TSV 词框 → 确定性几何多栏阅读顺序与表格网格重建 → `meta.ocr_tables` 持久化并在 `_load_uploads` 按 `(OCR layout)` / `ocr_derived` 线索并入分析（不在分析阶段重跑 OCR）。

- v0.57.0（engine 41）更多真实格式（ADR 0068）：TSV 强制 `\t`；OFX/QFX 交易表结构化（`OFX transactions`，LEDGERBAL 期末余额入 supporting）；固定宽度文本（`Fixed-width text`，role structured）；ZIP 成功解包端到端；`fx_rates` 关键词收紧。

- v0.58.0（engine 42）数据充分性动态更新（ADR 0069）：新数据集到达即消解 limitation 并进入 `resolved`，开放缺口按 importance（severity + area 权重）降序排名（`rank / top_gap`）。

- v0.59.0（engine 43）全流程幂等与缓存一致性（ADR 0070）：`entry_analytics_settings`；四要素缓存键；uploads/settings 全量失效、workflow overlay 增量刷新；相同请求 no-op / cached；`result_fingerprint`。

- v0.60.0（UI，ADR 0071）`/real` 面板补齐全部新能力（cache provenance、LLM 字段、OCR layout、采样上限、proposed journals / pro forma、sufficiency rank/resolved/top gap、4 个新实质性程序）；`tools/test_real_ui.js` Node 转义测试；`HttpApiTests.test_08`。

## Real-data shadow schedule suite（2027-01-01）

- `app/real_analytics.py` 增加多组确定性 schedule parser/workpaper builder：`_parse_specialised_schedules`、`_parse_supplementary_schedules`、`_parse_control_schedules`、`_parse_financial_schedules`、`_parse_governance_schedules`、`_parse_instrument_schedules`、`_parse_planning_completion_schedules`、`_parse_support_schedules`；均按上传表的表头/上下文签名识别，输出 lead schedule、确定性计算/flag 与 limitation，由现有 Workpapers 动态渲染显示。
- 计算结果包括：合同进度/收入/成本/margin/over-under billing、total contract loss indicator 与 remaining onerous provision proxy（输入不完整时 limitation）；生物资产 count × unit fair value 与变动、bearer plants 按 IAS 16 单独解析（不纳入 IAS 41）；投资性房地产 yield 与 income-capitalisation 对比；间接税 implied rate 与 TB 勾稽；IFRS 15 合同资产/负债/RPO；衍生品 direction-aware net dollar-offset indicator（同向无抵销直接标记；IFRS 9 无固定 80%–125% 亮线）；股份支付/认股权证 Black-Scholes 确定性 fallback 与 units × FV 对比；payroll 在 gross − tax − 已识别扣款 = net 等式下检查，未映射数值组成列记 limitation；revenue testing 日期解析后比较，无法解析记 limitation；unrecorded liabilities 的 Recorded 列使用受控词表；状态/审批字段统一由 `_status_kind` 分类，未知值进入 limitation（Partial — limitation），避免裸子串误报；税务/间接税/凭证/借款 covenant 等异常 flag。
- `web/real.js` 与 `web/app.js` 已同步展示上述能力；Planning 与 Completion 的 trackers 在数据模型、API 与 UI 均严格分开；质量复核术语统一为 EQCR。
