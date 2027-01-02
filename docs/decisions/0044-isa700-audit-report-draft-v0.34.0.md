# ADR 0044 — v0.34.0：ISA 700 式审计报告草稿（DRAFT - NOT SIGNED）+ KAM 主题抽取（GOAL M6.1）

- 日期：2026-12-30
- 状态：Accepted
- 背景：`tasks/GOAL.md` M6.1 —— 审计报告草稿是完整交付物拼图的最后一块；此前只有管理声明信 / 管理建议书 / KAM 草稿（`report-drafts.docx`），缺一份 ISA 700 结构的审计报告草稿。

## 1. `_kam_topics(result)`
- 从 `report_drafts_docx` 抽出 KAM 主题推导逻辑为模块级 `_kam_topics(result) -> list[tuple[topic, why, how]]`（Revenue recognition and cut-off / PPE / Inventory NRV / Trade receivables ECL / Bank reconciliation / Income tax expense / Going concern & liquidity）；`report_drafts_docx` 与新的 `audit_report_draft_docx` 共用，避免两处漂移。

## 2. `audit_report_draft_docx(result)` + `GET /api/entry/engagements/{id}/audit-report-draft.docx`
- 生成 ISA 700 要素草稿 DOCX：标题 `Independent Auditor's Report (DRAFT - NOT SIGNED - NOT AN AUDIT OPINION)`；顶部加粗 `DRAFT FOR DISCUSSION ONLY - NO OPINION IS EXPRESSED HERE - THE SYSTEM NEVER SIGNS`；boundary note；meta 表（client / year end / framework / currency / partner / generated at / engine version）；Addressee；§1 意见段（illustrative wording only，明确 “No audit opinion, conclusion or assurance report is expressed by this draft or by the system”，替代意见类型（qualified/adverse/disclaimer）不自动生成，由 human partner 判断）；§2 Basis for Opinion（材料性 / 候选数 / misstatement summary level / disclosure sections 小表）；§3 Going concern（引用 going_concern 结果或声明未计算）；§4 KAM（`_kam_topics`）；§5 Management responsibilities；§6 Auditor responsibilities；§7 Other legal/regulatory placeholder；§8 Signature block（Engagement Partner (human) / firm / date / 签名线 / 加粗 `DRAFT - NOT SIGNED - NOT AN AUDIT OPINION. The system never signs and never issues an audit report.`）；§9 Boundary。
- 下载文件名 `Audit_Report_Draft_Not_Signed.docx`；`/real` 顶部按钮 `Audit report draft (.docx)`。
- 系统永不签字、不出具意见；所有正文为草稿模板，human partner 必须编辑/审批/签署。

## 3. 验证
- test_07 Cutoff Lease Tax Ltd 场景：`_kam_topics(an18)` = `["Revenue recognition and cut-off", "Going concern / liquidity"]` 且每项 3 个非空字符串；GET `audit-report-draft.docx` 200 + wordprocessingml + filename；XML 断言 24 个必需元素（标题 / 加粗警示 / Addressee / 意见段 illustrative + 不构成意见 / Basis / Going concern / KAM（缓存含 tax rate 20 后 KAM 1 Revenue、KAM 2 Income tax expense、KAM 3 Going concern / liquidity）/ Management responsibilities / Auditor responsibilities / Other legal placeholder / Signature block (NOT SIGNED) / 签名线 / 加粗永不签字 / client / year_end / framework / not an audit opinion）；断言文档不含 `Signed by:` / `Date signed`。
- `node --check`、`ast.parse`、CJK/BOM 扫描通过；live 冒烟新增 audit report draft 输出；`ENGINE_VERSION` 保持 19（交付物函数，不改变 analytics 计算）；30 sheets 不变；版本 **0.34.0 / `AAF/0.34`**；合成 #10 不变。

## 4. 下一步（GOAL）
- M6.2 一键审计包 `audit-pack.zip`、M6.3 交付物版本/追溯页脚；随后 M2 合并深化、M3 附注、M4 实质性程序等。
