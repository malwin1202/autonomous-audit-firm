# ADR 0080 — v1.2.0：自动抽取会计政策文本与重大判断/估计附注（补齐最后 2 项 settings 缺口）

## 决策

1. **会计政策文本抽取（`_extract_policy_texts`）**：在上传证据文本中按标准标题（忽略编号前缀/冒号，大小写不敏感）匹配 7 个政策：`Basis of preparation`（及 and statement of compliance）、`Revenue (recognition / from contracts with customers)`、`Leases / Lease accounting`、`Property, plant and equipment / PPE`、`Inventories`、`Financial instruments ...`、`Income taxes / Taxation / Current and deferred tax`；捕获标题后的段落（直到空行、下一政策标题、判断/估计章节标题或疑似下一小节标题；≤12 行 / ≤1400 字符），≥30 字符才采信；记录来源文件 + 摘录。显式 `settings.policy_overrides` 逐 key 优先。
   - `policy_overrides` 状态：显式 7/7 → `explicit`；合并后 7/7 且含自动抽取 → `auto_derived`（detail 写明 N auto + M explicit）；1–6/7 → `partial`；0/7 → `missing`。
2. **重大判断与估计附注抽取（`_extract_judgements_text`）**：识别 `Critical judgements and estimates` / `Significant accounting judgements, judgements and estimates` 等章节标题；章节内“短标题行 + 段落行”成对生成 item（`area` = 子标题，`description` = 段落；若首段直接跟在章节标题后则 area = 章节标题）；≥25 字符且 ≤2000 字符，最多 20 条；捕获到下一政策章节或空行后的新章节停止。生成 `{area, description, basis: auto-extracted..., amount: None}`；显式 `settings.judgements_estimates` 优先（整体不合并）。
3. **接入**：`_auto_derive_inputs` 在 `judgements_estimates` / `policy_overrides` 为空或部分时调用；有效 `cfg` 带入后续 `D-02`、`missing_detail`、`judgements_estimates` 计算（政策 7/7 → D-02 `7 of 7 policy text(s) provided`，`judgements_estimates.settings_items = 2`，Notes 追加 Critical judgements and estimates）。`input_requirements` 计数随状态自动反映；`/real` Inputs & automation readiness 面板无需改动（通用渲染）。版本 1.2.0 / HTTP 头 `AAF/1.2`；`ENGINE_VERSION` 44 → 45；测试 44 → 45。

## 测试

- `test_13_auto_policy_and_judgements_extraction`：上传 `Accounting_policies_and_judgements_2025.txt`（含 7 个政策标题段落 + `Critical judgements and estimates` 下 2 项：Impairment of trade receivables / Warranty provision）→ `derived_inputs.policy_overrides` auto_derived 7/7 keys、`judgements_estimates` auto_derived 2 条（area / description / basis）；有效 settings.policy_overrides 7 个 key 文本正确；`ifrs_disclosures.policies_provided = 7/7`、D-02 status 含 `7 of 7 policy text(s) provided`、`missing_detail["Complete accounting policy texts"].status = available`；`judgements_estimates.settings_items = 2` 且 Note 存在；`input_requirements.counts = {auto_derived: 2, explicit: 0, partial: 0, missing: 5, by_design: 1}`、missing 5 个 key；显式 `policy_overrides.revenue` 覆盖后 1 explicit + 6 auto 仍 7/7 且 status auto_derived（detail 含 `6 of 7 policy texts auto-extracted`）；无政策/判断文本的发票文档 → 两项仍 `missing`（不误抽）。全量 45/45。

## 尚未完成（如实）

- 抽取依赖标准标题与段落结构；PDF 表格型政策、扫描低质量 OCR、无标题段落、跨页段落仍可能抽不到或质量不足（保留 partial/missing 并给 D-02 占位与缺料提示）；自动抽取文本需对照源附注复核。无独立盲测/审计师抽检证据，按 ISA 合理保证口径，未发现已知技术性错误。
