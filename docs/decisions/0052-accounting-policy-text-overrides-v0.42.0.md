# ADR 0052 — v0.42.0：会计政策文本覆盖 `settings.policy_overrides` + 明确占位（GOAL M3.1）

- 日期：2026-12-30
- 状态：Accepted
- 背景：`tasks/GOAL.md` M3.1 —— D-02 之前只有 7 项政策大纲（draft_outline），没有可编辑的完整政策文本；本版允许通过 `settings.policy_overrides` 提交完整政策文本，未提供的政策一律显示明确占位，不假称完整。

## 1. 设置与校验
- `DEFAULT_SETTINGS["policy_overrides"] = {}`；`_normalise_settings` 接受 JSON 对象 `{policy key: policy text}`；键别名规范化（Revenue / revenue / IFRS 15 → `revenue`；Basis of preparation → `basis_of_preparation`；Leases → `leases`；PPE / Property plant and equipment → `ppe`；Inventories → `inventories`；Financial instruments → `financial_instruments`；Income tax → `income_tax`）；未知键 / 非对象 / 非字符串 / 空文本忽略（None / ""）/ 单条 > 5000 字符 → ValueError → HTTP 400；存储仅保留非空文本。

## 2. D-02 披露
- `_build_ifrs_disclosures(..., cfg)`：每项政策输出 `{policy, key, draft_outline, policy_text, policy_source}`；已提供者 `policy_text = 设置文本`、`policy_source = "settings.policy_overrides"`；未提供者 `policy_text = "[Placeholder - policy text not provided; enter in settings.policy_overrides['<key>']]"`、`policy_source = "not provided (placeholder)"`。
- D-02 增 `policies_total` 7 / `policies_provided` / `policies_placeholder`；status：0 项时保持 `Draft - policy text requires engagement team input`，有提供时 `Draft - N of 7 policy text(s) provided via settings.policy_overrides`。
- `ifrs_disclosures` 顶层增 `policies_total / policies_provided`；summary 增 `ifrs_disclosures_policies_provided / ifrs_disclosures_policies_total`；Summary sheet 行 `IFRS disclosure accounting policy texts (provided / total)`；IFRS Disclosures sheet 的 D-02 行优先显示 policy_text；memo 增 `Accounting policy texts provided in settings.policy_overrides: N of 7 (the remaining policies are placeholders).`；UI settings 面板新增 `#set-policy` JSON 文本框，IFRS 披露面板显示 policy_text / 占位文本。

## 3. 验证
- 新场景 **Policy Text Ltd**（TB Cash 100,000 / Share 100,000）：默认 policies_total 7 / provided 0 / placeholder 7，D-02 status 与占位前缀断言；非法输入（list / unknown key / 非字符串 / 5001 字符）→ 400；提交 `{"Revenue": ..., "basis_of_preparation": ..., "Income tax": ...}` → 规范化 3 键；policies_provided 3 / placeholder 4 / status `Draft - 3 of 7 ...`；Revenue / Basis / Income tax policy_text + source 断言；Leases 占位文本断言；IFRS sheet 行与 Summary 行；memo 段；清空 `{}` 恢复 0。
- engine 25→26（4 处 tests）；`ast.parse`、`node --check`、CJK/BOM、全量 39/39、live 冒烟；版本 **0.42.0 / `AAF/0.42`**；30 sheets；合成 #10 不变。

## 4. 下一步（GOAL）
- M3.2 重大判断与估计 → M3.3 股份支付与 EPS → M3.4 分部与收入分解 → … → M3.11 missing 动态化。
