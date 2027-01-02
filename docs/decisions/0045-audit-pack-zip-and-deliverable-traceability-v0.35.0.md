# ADR 0045 — v0.35.0：一键审计包 `audit-pack.zip` + 交付物追溯页脚 / provenance（GOAL M6.2 + M6.3）

- 日期：2026-12-30
- 状态：Accepted
- 背景：`tasks/GOAL.md` M6.2（一键打包全部交付物 + 哈希清单）与 M6.3（交付物版本 / 来源追溯页脚）。

## 1. 交付物追溯（M6.3）
- `_app_version()`：读取 `app.__version__`（失败返回空串）。
- `_doc_footer(doc, result, deliverable)`：向 DOCX footer 写入 `Traceability: Autonomous Audit Firm v{app_version} | analytics engine {engine_version} | generated {generated_at} | uploads SHA-256 {uploads_fingerprint} | deliverable {name} | DRAFT - NOT SIGNED - NOT AN AUDIT OPINION`，并写入 `core_properties.comments` / `author`。
- 接入 4 个 DOCX：memo、request letter、report drafts、audit report draft。
- Workbook `Boundary` sheet 增加 `Deliverable provenance` 区块：Application version / Analytics engine version / Generated at / Uploads fingerprint (SHA-256) / Deliverable（Real_Data_Analytics.xlsx (draft - not signed - not an audit opinion)）。

## 2. 一键审计包（M6.2）
- `audit_pack_zip(result)` 返回确定性时间戳（1980-01-01）的 ZIP，含：
  `01_Real_Data_Analytics.xlsx`、`02_Shadow_Audit_Findings_Memo.docx`、`03_Report_Drafts_Management_Letter_Representation_Letter_KAM.docx`、`04_Audit_Report_Draft_Not_Signed.docx`、`05_Client_Request_Letter_Outstanding_Items.docx`、`06_Draft_IFRS_Instance.xbrl`（无报表时跳过并记入 manifest.skipped）、`07_Analytics.json`、`manifest.json`。
- `manifest.json`：status `DRAFT - NOT SIGNED - NOT AN AUDIT OPINION`、app_version、engine_version、generated_at、uploads_fingerprint、engagement 摘要、boundary_note、skipped、files[{name, bytes, sha256}]。
- 路由 `GET /api/entry/engagements/{id}/audit-pack.zip`（`application/zip`，`Audit_Pack_Draft_Not_Signed.zip`）；`/real` 顶部主按钮 `Audit pack (.zip)`。

## 3. 验证
- test_07 Cutoff Lease Tax Ltd：GET memo footer 含 `Traceability: Autonomous Audit Firm v0.35.0 | analytics engine 19 |` 与 uploads SHA-256；GET audit-pack.zip 200 / `application/zip` / filename；ZIP 8 个条目精确名称与顺序、无路径穿越；manifest status / app_version 0.35.0 / engine 19 / skipped "" / fingerprint / client / year_end / boundary_note 含 "not an audit opinion"；每个 manifest file 的 bytes 与 sha256 与 ZIP 实际字节一致；4 个 DOCX footer 均含 Traceability / version / engine / fingerprint / DRAFT - NOT SIGNED - NOT AN AUDIT OPINION；Boundary sheet provenance 行（Application version 0.35.0 / engine 19 / fingerprint / Deliverable）；第二次 GET 结构一致。
- `node --check`、`ast.parse`、CJK/BOM 扫描、全量 unittest 39/39、live 重启冒烟（新增 audit pack 输出）；ENGINE_VERSION 19 不变；30 sheets；版本 **0.35.0 / `AAF/0.35`**；合成 #10 不变。

## 4. 下一步（GOAL）
- M2.1 商誉入账到 shadow consolidated SFP → M2 其余 → M3 附注 → M4 实质性程序。
