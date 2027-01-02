# ADR 0092 — v2.3.1：否定作用域扩至整分句（避免把“不会出现赤字”读成负现金）+ 期权缺平均市价不再静默按零稀释

## 背景

v2.3.0 的 `_amount_sign_qualifier` 只看金额前最后 6 个词、否定词只看 marker 前 3 个词，导致 `not expected to show a deficit of USD 90,000`、`expected to avoid a deficit of USD 90,000`、`no expectation of a deficit of USD 90,000` 等“否定/避免赤字”句式被读成 **-90,000** 并触发持续经营警示；人造混合句 `negative and not positive, USD 90,000` 也被读成 +90,000。另：期权在缺少 `average_market_price` 时增量股数为 0 并被标成不稀释，相当于静默按零稀释处理。

## 决策

1. **否定作用域扩到整个分句片段**：`_amount_sign_qualifier` 不再截取最后 6 词、不再只回看 marker 前 3 词，而是取当前金额之前、触发器之后的整个分句片段（最多 30 词）：
   - 负向 marker：`negative / deficit / shortfall / short of / overdrawn / minus`；正向 marker：`positive / surplus`；否定词：`no / not / without / never / nor / neither / zero / nil / free / absence`；另识别 `avoid / avoids / avoided / avoiding / prevent*` 等避免语义。
   - 规则：marker 前有 1 个否定词，若否定词与 marker 之间 ≤2 个词且不含预期/情态/避免类 scope 词（`expected / show / result / remain / avoid / expectation` 等）→ 简单直接否定（如 `not negative`、`not a deficit`、`no shortfall`、`not short of`）保持正数；若含 scope 词或距离更远 → `ambiguous`（不采用）；无否定词但 marker 前 6 词内出现 `avoid` 等 → `ambiguous`；两个及以上否定词（双重否定）→ `ambiguous`；neg 与 pos 结果同时出现（如 `positive but a deficit`）→ `ambiguous`。
   - 结果：四句复核原文（`not expected to show a deficit of USD 90,000` / `not expected to result in a deficit of USD 90,000` / `expected to avoid a deficit of USD 90,000` / `shows no expectation of a deficit of USD 90,000`）→ `going_concern_inputs.status = partial`、`value = None`、不写入有效 settings、不触发持续经营 flag（90,000 是被避免的赤字金额，不是正现金预测也不是负现金预测）。
   - 混合句 `negative and not positive, USD 90,000` → `negative`（-90,000，flag 1），不再读成 +90,000。`negative but no shortfall of USD 90,000` 等正负冲突仍 `ambiguous` → partial。
   - 扫描前缀改为“上一金额 token 结束处到当前金额”的片段，避免同一句中前一个金额的符号限定词污染后一个金额。
2. **期权缺平均市价不静默按零稀释**：
   - 自动推导：若抽到期权但文档未给 `average_market_price` → 加入 unresolved → `eps_inputs.status = partial`、`value = None`、不写入有效 settings（EPS 不可用，提示需要平均市价）。
   - 显式 settings：`_normalise_settings` 在 `options` 非空且 `average_market_price` 缺失/为空 → 400 / `ValueError("eps_inputs.average_market_price is required when options are provided (treasury stock method)")`。
   - `_eps_and_share_based` 对绕过规范化的原始 dict 做防御：期权存在但无平均市价 → `available = False`，原因明确说明无法按库存股法评估、不假设反稀释或零稀释。
   - 提供平均市价后正常逐工具评估：例 100,000 股、10,000 份@行权价 2.00、平均市价 4.00 → 增量 5,000 股、纳入；基本 EPS 3.00 → 稀释 300,000 / 105,000 = 2.8571。
3. **测试/版本**：`test_15` 合成注记补上平均市价 USD 4.00；新增 `test_25_negation_scope_and_missing_option_market_price`（四句复核原文 + 混合句 + 期权缺/有市价 + 显式校验）；测试 56 → 57；`ENGINE_VERSION` 56 → 57；版本 2.3.1 / `AAF/2.3`（HTTP 头 major.minor 保持 AAF/2.3）。

## 验证

- 全量 57/57；`tools/invariant_fuzz.py --cases 400` 0 失败；live 验收基准三套场景全过并清理；`check_release` / `final_acceptance` / Node UI test 全绿；合成 #10 不变。

## 边界

- 否定/避免作用域仍是确定性词表 + scope 词启发式；未覆盖表达会落到 `partial`（不自动采用、不误报），不宣称完整自然语言理解。
- 负向 marker 前的“预期/避免”等复杂句式不尝试推断现金是正是负，一律 partial 并要求人工输入 `settings.going_concern_inputs`。
- 期权/可转债其余 IAS 33 边界（供股、拆股/合并、税后票息近似、实际利率法）与外部独立验收缺口不变；按 ISA 合理保证口径，未发现已知技术性错误。
