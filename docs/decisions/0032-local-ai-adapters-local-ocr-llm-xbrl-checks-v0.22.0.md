# ADR 0032 — v0.22.0：本机可选 AI 适配器（Tesseract 本地 OCR + Ollama 本地小模型建议）+ XBRL 草稿本地结构校验

- 日期：2026-12-30
- 状态：Accepted
- 背景：用户对"还不是绝对 maximum / 三道门"的回复是：（1）"那么你就做啊"（授权在本机安装 OCR / 本地小模型适配器）；（2）法域本地化暂时不需要；（3）"那么你就做啊"（继续做确定性边际项）。本轮落地（A）本机可选 OCR / 本地 LLM 适配器（默认关闭，本机已启用），（B）XBRL 草稿的本地结构校验（不做 taxonomy 验证）。法域本地化仍不做。

## A. 本机安装（仅本机，供可选适配器调用；核心运行时依赖仍只有 `python-docx`）

- Tesseract OCR 5.4.0.20240606（`UB-Mannheim.TesseractOCR`，winget 安装；`C:\Program Files\Tesseract-OCR\tesseract.exe`；语言 eng / osd）。
- Ollama 0.40.26（`Ollama.Ollama`，winget 安装；`%LOCALAPPDATA%\Programs\Ollama\ollama.exe`，loopback API `http://127.0.0.1:11434`）+ 模型 `qwen2.5:1.5b`（约 1 GB；本机配置使用）与 `qwen2.5:0.5b`（约 397 MB，备用）。
- PyMuPDF（已有，用于 PDF 文本层抽取与页面渲染给 OCR）与 Pillow（已有）——均为可选；缺少时优雅降级到原标准库 PDF 抽取器，不报错。

## B. `app/local_ai.py`（本机可选适配器）

- **开关（opt-in）**：`data/local_ai.json`（本机，加入 `.gitignore`，不跨机器共享）`{"ocr": true, "llm": true, "model": "qwen2.5:1.5b"}`；环境变量覆盖 `AAF_LOCAL_AI_OCR=1/0`、`AAF_LOCAL_AI_LLM=1/0`、`AAF_LOCAL_AI_MODEL`、`AAF_OLLAMA_URL`、`AAF_TESSERACT_PATH`。默认（无配置 / 无 env）**关闭**：不调用任何适配器。
- **CLI**：`python audit_platform.py local-ai status | enable | disable | enable-ocr | disable-ocr | enable-llm [model] | disable-llm | model <name>`（status 输出 JSON；本机已 `enable`）。
- **API**：`GET /api/local-ai/status` → `{boundary, privacy, config_file, ocr{enabled, available, engine, version, path, languages, pdf_engine, pdf_available, max_pages}, llm{enabled, available, reachable, engine, endpoint, model, model_installed, models}}`。
- **边界文案**：输出只是本机机器识别文本 / 草稿线索，never audit evidence, never an audit opinion, never signed；无云端调用（OCR 调本机 tesseract，LLM 调 loopback Ollama）。

### OCR

- `extract_pdf(data)`：用 PyMuPDF 先取文本层（≥20 字符 → `Text extracted`）；不足且 OCR 已启用且有 tesseract → 以 150 dpi 渲染至多 8 页（`max_ocr_pages`），逐页写临时 PNG 调 `tesseract <file> stdout -l eng --psm 6`，拼接文本；meta `ocr: true, ocr_engine: "tesseract", ocr_version, ocr_pages, ocr_truncated, text_source: "ocr", pdf_engine: "pymupdf"`；未启用时 meta `ocr: false, ocr_enabled: false, ocr_available: true`（不 OCR）。PyMuPDF 不可用返回 `(None, {})`，entry 回退到原 `_extract_pdf_text`。
- `ocr_image(data, ext)`：`.png/.jpg/.jpeg/.tif/.tiff/.bmp` 进入 `EVIDENCE_EXTS`；启用且有 tesseract 时 OCR（单页）→ `Text extracted`；否则 `Evidence only`。
- `entry._process_bytes` 集成：PDF / 图片走上述逻辑；`status_detail` 标注 `local OCR (tesseract <version>, N page(s))` 或禁用 / 无 Tesseract 的 opt-in 提示；`text_excerpt` 写入 OCR 文本（前 20,000 字符）→ 与普通文本一样进入证据关键词映射、`_extract_document_facts`（金额 / 百分比 / 发票号）与 `_match_sample_support`（抽样凭证匹配）。OCR 文本不参与数值程序。
- `validate_draft` warnings：OCR 文档 → `N evidence document(s) were read with local OCR (tesseract) — machine-recognised text; review the source image before relying on it; OCR text is used only for document facts / keyword leads, not numeric procedures.`；禁用 / 不可用 → 原 `Evidence only` 提示更新为含 `enable local OCR (python audit_platform.py local-ai enable-ocr)`。

### 本地 LLM（Ollama）

- `llm_generate(prompt, ...)`：`POST {ollama_url}/api/generate`（stream false，temperature 0，seed 42，num_predict 默认 220、`llm_suggest` 用 260）；`format_json=True` 时带 `"format": "json"`；默认超时 90s；失败返回 `{ok: false, error}`（不抛出）。
- `llm_suggest(text, filename)`：仅在 LLM 已启用且 Ollama 可达且模型已安装时；文本截取 2,600 字符；要求 JSON `{document_type, summary（12–30 词完整句，含文件类型 / 当事方 / 金额 / 日期如出现）, key_fields[≤5，逐字引用]}`；解析后清理字段并返回 `{document_type, summary, key_fields, engine: "ollama", model, assisted: true, note: "Local LLM suggestion (assistive only - not audit evidence, not an opinion; may be wrong; review the source document)."}`。
- `entry.validate_draft`：LLM 启用时对每个有文本且尚无 `meta.llm_suggestion` 的 evidence 上传调用 `llm_suggest`，保存到 `meta_json.llm_suggestion`；warning `Local LLM suggested a document type / summary for N evidence file(s) — assistive only, not audit evidence; review the source document.`；失败 / 超时静默跳过，不阻塞 validate。
- `real_analytics`：`documents` 条目新增 `ocr`、`ocr_engine`、`llm_suggestion`；LLM 建议**不进入** `document_facts`、不参与任何金额 / 候选 / 结论；仅作展示线索。`/real` Files tab 表格新增 `Local AI (assistive)` 列（OCR 标记 + LLM 建议），说明文案标注机器识别文本需复核、LLM 仅辅助。

## C. XBRL 草稿本地结构校验（`_xbrl_validation`）

- `xbrl_instance` 生成后解析自身 XML（标准库 ElementTree），13 项检查：XML well-formed；root 为 `xbrli:xbrl`；context id 唯一；instant + duration context 均存在；unit 存在且 measure 为 `iso4217:XXX`；每个 fact 的 contextRef 已声明；每个 fact 的 unitRef 已声明；数值可解析且带 decimals；无重复 `(concept, context)` fact；核心概念 `Assets / Liabilities / Equity / Revenue / ProfitLoss` 齐备；`Assets = Liabilities + Equity`（本期，±0.01）；`link:schemaRef` 存在；比较期 fact 使用 `c-pri-*` context。
- 输出 `xbrl.validation = {performed, ok, passed, failed, total, checks[{name, passed, detail}], standard: "Local structural checks only - not an IFRS taxonomy validation and not a regulator filing validation", note}`；`xbrl.note` 仍声明 not validated against an IFRS taxonomy / regulator、not filed、not an audit opinion。
- `summary` 新增 `xbrl_validation_ok`、`xbrl_checks_passed`、`xbrl_checks_failed`、`xbrl_checks_total`（无 TB 时 null）；Summary sheet 新增 `Draft XBRL local structural checks (passed / failed / total)` 行；memo 的 XBRL 段落追加 `local structural checks P/T passed`；`/real` Overview 新增 `Draft XBRL` chip（`P/T checks`，注明 local structural checks only · not a taxonomy validation）。
- **不是** IFRS taxonomy / calculation linkbase / dimensions / 报送验证；27 sheets 数量不变（validation 在 `xbrl` 对象、Summary sheet 与 memo，不新增 sheet）；合成演示与所有固定口径不变。

## 验证

- unittest 39/39 OK（约 50s；测试模块顶部固定 `AAF_LOCAL_AI_OCR=0`、`AAF_LOCAL_AI_LLM=0` 保证确定性，v0.22 测试段内显式用 env 启用）：
  - Vouch & Fluctuation Ltd 场景补充：`xbrl.validation` 13/13 通过、ok True、standard 含 "not an IFRS taxonomy validation"；summary `xbrl_validation_ok True / passed 13 / failed 0 / total 13`；balance 检查 detail 含 `difference 0.00`；note 含 "not validated against an IFRS taxonomy"。
  - `GET /api/local-ai/status` 返回 boundary / privacy / ocr / llm 结构（engine tesseract / ollama；"No cloud calls"；"never audit evidence"）。
  - 禁用路径（env 0）：扫描 PDF（PyMuPDF 由文本页渲染成纯图片 PDF，无文本层）上传 → `Evidence only`、meta ocr False、validate warning 含 "local OCR is disabled or unavailable"。
  - 启用路径（env OCR=1、LLM=1；LLM 的 `llm_status` / `llm_generate` 用确定性桩替代，不依赖 Ollama 在线）：扫描 PDF 上传 → `Text extracted`、detail 含 local OCR / tesseract、meta `ocr True / ocr_engine tesseract / pages 1`、text_excerpt 含 INV-2041 与 12,500；图片 PNG 上传 → `Text extracted`、meta ocr True；validate 警告含 "read with local OCR (tesseract)" 与 "Local LLM suggested a document type / summary for 2 evidence file(s)"；两 evidence 上传 meta `llm_suggestion = {sales_invoice, "Tax invoice INV-2041 for USD 12,500.00.", ["INV-2041", "12,500.00"], assisted True, engine ollama, model test-local-model, note 含 not audit evidence}`；commit 后 analytics：documents `ocr True`、`ocr_engine tesseract`、`llm_suggestion.document_type sales_invoice`；OCR 文本进入 `document_facts`（amount 12500.0）→ sampling 3 选中、JV-1003 匹配 `Scanned_Invoice_INV-2041.pdf`（"amount equal to journal total"）、vouched 1 / gap 2；engine_version 10；memo 含 "local structural checks 13/13 passed"。
  - 若测试机无 PyMuPDF 或无 Tesseract：OCR 路径条件跳过（仍断言 disabled 提示与 status 结构），不因缺少可选组件失败。
- 真机手测（本机已启用 OCR + Ollama）：扫描 PDF OCR 文本 154 字符（INV-9001 / USD 12,500.00 / 7.5%）、图片 OCR 同；初始 prompt 下 0.5b 的 summary 仅为 "TAX INVOICE"（过短）→ 改进 prompt（summary 12–30 词完整句、key_fields 逐字引用、禁编造）后：0.5b 约 4.5s 返回 "Northwind Supplies Ltd issued a tax invoice for USD 12,500.00 on 15 March 2025."，1.5b 冷启动约 25s / 热约 7.6s 返回更完整 key_fields（INV-2041 / 15 March 2025 / USD 12,500.00 / Northwind Supplies Ltd / 7.5% / 30 days）；本机配置切换为 `qwen2.5:1.5b`；validate 对 2 个 evidence 保存建议并给出 warning。live 冒烟使用本机 OCR + qwen2.5:1.5b 成功（OCR 121 字符 → document facts 12,500 → JV-1003 匹配扫描发票）。
- `ast.parse`、`node --check web/real.js web/home.js web/app.js`；CJK / BOM 扫描零命中。
- 版本 **0.22.0 / `AAF/0.22`**；`ENGINE_VERSION = 10`；live 冒烟（本地 OCR 扫描发票 + 本地 LLM 建议；XBRL 校验）后清理测试数据，确认 #10 仍 43 WP / 135 evidence / demo 1 / real 0。

## 边界 / 仍不做

- 法域本地化按用户要求暂时不做，平台仍法域中立。
- OCR / LLM 均默认关闭的本机可选适配器；输出只是机器识别文本 / 草稿建议（leads），不是审计证据、不是审计意见、不签字；扫描件与图片识别错误可能污染线索，必须人工核对源文件。
- 本地模型（本机配置 qwen2.5:1.5b，0.5b 备用）仅做文档类型 / 摘要 / 引用字段建议，不生成金额事实、不参与数值程序、不生成审计结论；不保证正确。
- XBRL 校验仅本地结构检查，不是 IFRS taxonomy、计算链接库、维度、附注或监管报送验证。
- 仍无完整附注、合并现金流量表、多行合并表头、语义级凭证理解；合成 #10 与合成 pipeline 固定口径不变。
