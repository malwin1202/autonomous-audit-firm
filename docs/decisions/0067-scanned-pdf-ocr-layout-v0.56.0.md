# ADR 0067 — v0.56.0：扫描 PDF OCR 版面恢复（多列阅读顺序 + 表格网格重建）并入分析（GOAL M7.2）

## 背景与目标

v0.22.0 已有本机 opt-in Tesseract OCR，但只调用 `--psm 6` 输出纯文本：多栏页面按行左右混排，表格丢失列边界，扫描 PDF 的表格无法像 v0.53.0 的数字 PDF 表格那样进入分析数据集。GOAL M7.2 要求「扫描 PDF OCR 版面恢复（多列/表格）+ 测试」，同时保持本机 opt-in、确定性几何算法（不依赖云端/外部 AI）、English-only 与真实边界声明。

## 决策

1. **Tesseract TSV 词框采集**（`app/local_ai.py`）：
   - 新增 `_run_tesseract_tsv`（运行本机 `tesseract` 可执行文件，优先内置 `runtime/tesseract`；子命令带 `tsv` 配置，输出 stdout）与 `parse_tesseract_tsv`（只保留 `level=5` 非空词，解析 `left/top/width/height/conf`，过滤负 `conf`（默认 `min_conf=0`），去除控制字符，返回像素包围盒）。
   - 扫描页 TSV 使用 `--psm 6`（单一块模式）：实测对比 `--psm 3 / 4 / 6 / 11`，`psm 3` 在稀疏数字表格上会漏识别孤立窄数字（如右对齐数量列的 `4`、`2`），而 `psm 6` 同时完整识别双栏文字（72 词全保留）与 2 列 / 4 列右对齐数字表格。纯文本 `--psm 6` 路径保留为版面恢复为空时的回退；`ocr_image` 单图路径不变。
2. **纯几何确定性版面恢复 `recover_layout(words, ...)`**（不调用任何 LLM/云端）：
   - **行聚类**：按词竖直中心距离（相对中位字高 `med_h`）聚成视觉行，行内按 `x0` 排序。
   - **多栏文字识别 `_detect_text_columns`**：sweep-line 求全页干净垂直空白走廊（宽度 ≥ `max(26, 2.2*med_h)`，无任何词覆盖）；按宽走廊切分段，筛选「行数 ≥ 4、每行中位词数 ≥ 4、中位字符数 ≥ 25」的连续文字栏区（排除数字单元格稀疏的表格列）；要求各栏垂直区间重叠 ≥ 35%；输出从左到右的 `columns[{index,x0,x1,y0,y1,line_count,text}]`。阅读顺序 `text` = 栏区上方页眉行 + 第 1 栏全部行 + 空行 + 第 2 栏全部行 + … + 下方页脚行，解决按行左右混排。
   - **表格网格重建 `_tables_from_words` / `_grid_from_table_rows`**：
     - 行内相邻词水平间距 ≤ `cell_gap = max(8, 1.05*med_h)` 合并为同一单元格（保留 `Cost of sales`、`Unit Price` 等多词单元格），间距更大则拆为不同单元格。
     - 连续行组成候选 band（每行 ≥ 2 单元格、行距 ≤ `min(200, max(24, 4.5*med_h))`、单元格数比不突变、水平范围重叠 ≥ 30%）；≥ 3 行才尝试建表。
     - 列分隔符用 **sweep-line 公共垂直空白走廊**（合并相邻基本段后覆盖行比例 < 34% 且宽度 ≥ `max(12, 1.0*med_h)`，且走廊两侧都有 ≥ 50% 行的单元格起始/结束——自动排除左右页边距和列内小间隙，同时容忍表头文字偏宽/右对齐数字左边缘不齐）；走廊中点即列分隔线，单元格按中心 `cx` 用 `bisect` 归入列槽（不拆词）。
     - 质量门：丢弃填充率 < 20% 的空槽后 `n_cols` ∈ [2, 30]；总填充率 ≥ 0.55；≥ 一半数据行有 ≥ 2 个非空单元格；数据单元格中位词数 ≤ 10（防段落误判）；不合格且 ≥ 6 行时递归二分 band 以拆分上下叠放的两张表。表头去空（空表头补 `Column N`）去重，返回 `{headers, rows, fill_ratio, row_count, col_count}`。
3. **PDF 抽取与分析接入**：
   - `extract_pdf` 仅对文本层 < 20 字符且 OCR opt-in 已启用的扫描页跑 TSV 版面恢复；`meta` 新增 `layout_recovery=True`、`ocr_tables`（最多 10 表、每表 ≤ 300 行 / 20 列、单元格 ≤ 120 字符的 JSON 可序列化表结构，含 `origin="ocr_layout"` / `ocr_derived=True`）、`ocr_tables_count`、`multi_column_pages`、`ocr_layout_pages`（每页词数/栏数/表格数/栏文本预览 ≤160 字符）、`ocr_plain_fallback_pages`。上传时解析一次存入 `meta_json`，分析时直接读取已存 `ocr_tables`，**不在每次 analytics 重算中重跑 OCR**（保证缓存幂等与速度；旧缓存缺 `ocr_tables` 键才回退补跑）。
   - `real_analytics._load_uploads`：PDF 同时读取 `meta.ocr_tables`（`sheet` 标签追加 ` (OCR layout)`，`origin="ocr_layout"`，`ocr_derived=True`）与数字层 `_pdf_tables_bytes`；按表头 + 前 10 行签名去重；evidence PDF/DOCX 仍只保留 `dataset != "other"` 的表（不会把普通发票 OCR 文本当表格混入 GL/TB）。
   - `all_tables` 传递 `origin` / `ocr_derived`；`supporting_datasets` 每项带 `ocr_derived` 并在 note 注明 OCR 机器识别来源；`documents` 增加 `layout_recovery / ocr_tables_count / multi_column_pages / ocr_layout_pages / ocr_tables`（预览 ≤5 表 × 20 行）；summary 新增 `ocr_layout_documents / ocr_recovered_tables_total / ocr_tables_used`（并附英文 assumption 声明 OCR 表格为 assistive leads、非审计证据）；30 sheets 不变（仅在有 OCR 表使用时 Summary 增加 1 行）。
   - `entry.validate_draft` OCR warning 更新为如实说明：OCR 文本用于文档事实/关键词线索，OCR 版面恢复表格标记 `(OCR layout)` / `ocr_derived` 并仅作 assistive 机器识别线索（保留原有 `"read with local OCR (tesseract)"` 片段兼容既有断言）。
4. 版本：`0.56.0` / HTTP 头 `AAF/0.56`；`ENGINE_VERSION` 39 → 40；`EXPECTED_ENGINE_VERSION = 40`、`EXPECTED_APP_VERSION = "0.56.0"`。

## 验证

- `python -m unittest discover -s tests -t .` → **39/39 OK**。
- 新增 test_07 M7.2 断言：
  - 单测：TSV 解析（level 过滤 / `min_conf` / 负数 conf / 坐标）；纯双栏词框（`multi_column` True、2 栏 × 8 行、左栏末句在右栏首句前、不产生伪表格）；4 列合成词框（多词单元格 + 右对齐不等宽数字 → 精确 4 表头与 4 行字符串）。
  - 真实内置 Tesseract 5.4.0 OCR（PyMuPDF 渲染矢量页为 PNG 后嵌入空白 PDF 生成零文本层真扫描 PDF）：
    1. 扫描 MA 表 → OCR 表头精确 `['Line item', 'Amount']`、行含 `Revenue/100000` 与 `Operating expenses/20000`；
    2. 扫描 4 列库存表（右对齐不等宽数字 `10`/`4`/`2`、`Total amount` 行）→ 精确表头与数值行；
    3. 扫描双栏文字 PDF → `multi_column_pages` 含第 1 页、左栏第 6 句在右栏第 1 句之前且左栏内部顺序正确；
    4. HTTP 全流程（TB + 扫描 MA PDF + 扫描库存 PDF → validate → commit → analytics）：MA 4/4 Agrees 且 `files` 带 `OCR layout` 标识；OCR 库存表 `computed_total=3622.0`、`tb_total=3622.0`、`status=Agrees`、`ocr_derived=True`、note 含 `OCR layout recovery table`；`ocr_tables_used=2`；Summary 新行存在；零 CJK 与边界声明齐全。
- Live 重启冒烟：真实 live 服务上传扫描 MA PDF 与扫描双栏文字 PDF，验证 `/api/health=0.56.0`、MA 对比与多栏页标记后完整清理测试 engagement / committed draft / 上传 blob（证据 JSON 与交班记录同步）。

## 边界

- OCR 版面恢复与表格数值均为机器识别 assistive 线索，不是审计证据，不是审计意见，不是法定审计档案，永不签字；必须对照原始扫描件复核。
- 多栏识别面向文字型多栏（中位词数与字符数门槛）而非把每一张表格列都当多栏；宽表格跨页拆表受单页几何限制；仅处理前 `max_ocr_pages`（默认 8，上限 50）页；英文 OCR 模型（`eng`）。合成 #10 口径与产物不变。
