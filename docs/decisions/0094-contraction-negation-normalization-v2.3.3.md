# ADR 0094 — v2.3.3：英文缩写否定归一化 + 触发词整词边界

## 背景

v2.3.2 的结构判定已挡住 `no doubt / without doubt / not merely / not negative, a deficit`、长 `avoid` 与并列金额作用域，但分词前未处理英文缩写：`isn't` 被拆成 `isn` + `t`，`won't` 拆成 `won` + `t`，`cannot` 不在否定词表；同时 `_GC_CASH_TRIGGERS` 的可选动词 `(?:is|was|of|:|=)?` 没有词边界，把 `isn't` 的 `is` 部分吃掉，剩余 `n't` 无法识别。结果 `isn't negative, USD 90,000`、`cannot be negative, USD 90,000`、`won't be negative, USD 90,000` 都被读成自动 -90,000 并触发警示（保守误报，但方向错且自动采用）。

## 决策

1. **缩写归一化**：在 `_amount_sign_qualifier` 分词前，统一把弯引号 `’/‘` 转为 `'`，再按词边界展开常见否定缩写：
   - `isn't / aren't / wasn't / weren't → is/are/was/were not`
   - `won't → will not`，`wouldn't → would not`，`can't / cannot → can not`，`couldn't → could not`
   - `doesn't / didn't / don't → does/did/do not`，`shouldn't → should not`
   - `hasn't / haven't / hadn't → has/have/had not`，`mustn't / needn't / mightn't / shan't / oughtn't / ain't → ... not`
   归一化后再走 v2.3.2 的严格结构判定，不新增特例分支。
2. **触发词整词边界**：`_GC_CASH_TRIGGERS`、`_GC_BURN_TRIGGERS`、`_GC_CLIMIT_TRIGGERS`、`_GC_CACT_TRIGGERS` 的可选动词改为 `\bis\b / \bwas\b / \bof\b / \bto\s+be\b / \bat\b / : / =`，不再把 `isn't` 的 `is` 局部吃掉；前缀保留完整 `isn't ...` 供归一化。
3. **结果**：
   - `The closing cash forecast isn't negative, USD 90,000 ...` → 归一化为 `is not negative` → 直接否定 → `auto_derived +90,000`，无误报；弯引号 `isn’t` 与 `wasn't negative` 同样处理。
   - `cannot be negative` → `can not be negative`（否定词与 marker 间有 `be`）→ **partial candidate**、不应用。
   - `won't be negative` → `will not be negative` → **partial candidate**。
   - `wouldn't / shouldn't be negative`、`doesn't show a deficit` → **partial candidate**。
   - 既有 `never negative` 仍 partial；简单 `negative USD 90,000` 仍 auto -90,000 / flag 1；`no doubt / avoid / 并列 / not negative` 等 v2.3.2 回归保持不变。
4. **测试/版本**：新增 `test_27_contraction_negation_normalization`（3 个直接缩写否定正数 + 5 个情态/复杂缩写 partial + 既有 simple negative 回归）；测试 58 → 59；`ENGINE_VERSION` 58 → 59；版本 2.3.3 / `AAF/2.3`（HTTP 头 major.minor 保持 AAF/2.3）。

## 验证

- 全量 59/59；`tools/invariant_fuzz.py --cases 400` 0 失败；live 验收基准三套场景全过并清理；`check_release` / `final_acceptance` / Node UI test 全绿；合成 #10 不变；web 文件未改动。

## 边界

- 仍是确定性词法/结构规则，不是通用自然语言理解；未列入缩写或更复杂句式会落入 `partial` candidate（安全但不自动采用），不会静默给出错误方向。
- 若需最严格模式，可进一步把所有带自由文本符号限定词的金额一律改为 candidate-only；本版保留已验收的简单直接写法（`negative USD 90,000`、`is not negative USD 90,000` 等）的自动采用。
- 外部独立真实数据盲测与审计师抽检仍缺；按 ISA 合理保证口径，未发现已知技术性错误。
