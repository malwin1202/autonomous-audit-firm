# ADR 0063 — v0.53.0：PDF 多列表格（PyMuPDF）与 DOCX 表格（含嵌套表）抽取并入结构化表（GOAL M1.4 + M1.5）

- `_pdf_tables_bytes`：PyMuPDF `page.find_tables()` 抽取带线框 PDF 表格，返回 (page N table M, headers, rows)；`_docx_tables_bytes`：python-docx 抽取 DOCX 表格（含单元格内嵌套表），返回 (table N, headers, rows)。
- `_load_uploads`：除 structured 外，对 evidence 角色的 .pdf/.docx 也尝试表格抽取（sheet 名 page/table）；evidence 来源仅保留 classifier 识别为非 other 的数据集（避免普通文档表格噪声），然后按既有 primary 逻辑分类/使用。
- 验证：测试内用 python-docx 生成带 Revenue / Operating expenses / Profit for the year 表的 DOCX（Evidence_pack_2025.docx）与 PyMuPDF 绘制带网格线的 PDF 表格（Evidence_pack_2025.pdf）；`_pdf_tables_bytes` 抽取 headers/rows；`_docx_tables_bytes` 抽取 3 行；上传 TB + docx + pdf 后 management_accounts 识别 `Evidence_pack_2025.docx [table 1]`，3 项与 TB 全部 Agrees、差异 0。
- engine 36→37；版本 **0.53.0 / `AAF/0.53`**；39/39 tests；live 0.53.0；M1 5/5 完成（35/47）；合成 #10 不变。
