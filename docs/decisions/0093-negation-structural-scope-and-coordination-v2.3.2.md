# ADR 0093 — v2.3.2：符号限定词结构判定（否定作用域/avoid 全句/并列金额作用域）

## 背景

v2.3.1 的 `_marker_outcome` 把“marker 前 3 词内有 no/not/without 且中间最多 2 词”判为直接否定 → 正数，导致 `no doubt a deficit`、`without doubt a deficit`、`not merely a deficit`、`not negative, a deficit` 被读成 +90,000 自动采用且不预警；`avoid` 只在 marker 前 6 词搜索，长句 `expected to avoid under the current trading conditions and before any new financing a deficit` 被读成 -90,000 并误报；第一个金额带否定/模糊作用域时，`and` 后面的第二个金额丢掉作用域被读成 +90,000。

## 决策

1. **直接否定改为严格结构**：`_marker_outcome` 仅在否定词（`no / not / without`）紧邻 marker、中间最多一个冠词 `a / an` 时，才把负向 marker 判为直接否定（正数）；出现 `doubt / merely / just / only / question / expected / show / ...` 等任何额外词，或 `no/not/without` 与 marker 之间有其它词，或两个及以上否定词，一律 `ambiguous` → `partial` candidate，不写入有效 settings。
2. **avoid / prevent 全 pre 搜索**：取消 `pre[-6:]` 限制，改为在 marker 前整个分句前缀（最多 30 词）中搜索 `avoid / avoids / avoided / avoiding / prevent*`，命中即 `ambiguous` → `partial`。
3. **并列金额作用域延续**：`_scan_money_with_years` 记录前一个金额的 `sign_ambiguous`；同一分句内后续金额若通过 `and` 与前一个金额并列，且前一个金额带否定/模糊作用域，则后续金额同样标 `sign_ambiguous` → `_select_period_amount` 返回 `partial`、`value = None`、不自动应用，detail 给出候选金额示例。
4. **保留已验收的简单直接写法**：`negative USD 90,000`、`a deficit of USD 90,000`、`a net cash shortfall of USD 90,000`、`USD (90,000)`、`negative and not positive, USD 90,000` 仍自动得到 -90,000 并触发预警；`not negative`、`not a deficit`、`no shortfall`、`not short of` 等简单直接否定仍得到 +90,000（回归兼容）。
   - 新反例结果：`no doubt a deficit` / `without doubt a deficit` / `not merely a deficit` / `not negative, a deficit` 四句 → `going_concern_inputs.status = partial`、`value = None`、有效 settings 为空、无持续经营 flag；长 `avoid ... a deficit` → partial；`not expected to show a deficit of USD 90,000 at 2024 and USD 90,000 at 2025` → partial（两个 90,000 均不 auto 应用）。
5. **测试/版本**：新增 `test_26_negation_structural_scope_and_coordination`（4 个 P0 + 长 avoid + 并列金额 + 简单负面/直接否定回归）；测试 57 → 58；`ENGINE_VERSION` 57 → 58；版本 2.3.2 / `AAF/2.3`。

## 验证

- 全量 58/58；`tools/invariant_fuzz.py --cases 400` 0 失败；live 验收基准三套场景全过并清理；`check_release` / `final_acceptance` / Node UI test 全绿；合成 #10 不变。

## 边界

- 仍为确定性词表 + 结构判定，不是通用自然语言理解；任何非直接、否定、避免、疑问或并列传递的符号表达一律落入 `partial` candidate（不自动采用、不误报）。
- 简单直接负面/直接否定仍自动采用（兼容既有已验证行为）；若未来需要最严格模式，可再将所有带符号限定词的文本金额一律改为 candidate-only。
- 外部独立真实数据盲测与审计师抽检仍缺；按 ISA 合理保证口径，未发现已知技术性错误。
