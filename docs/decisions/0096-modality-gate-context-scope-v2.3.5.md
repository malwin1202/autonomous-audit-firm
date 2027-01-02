# ADR 0096 — v2.3.5：modality gate 从单句扩到整段 + 前文上下文（最后一次结构性收口，随后冻结）

## 背景

v2.3.4 的 modality gate 只检查触发词所在单句，情景前提/假设/条件常写在上一句，第二句本身是干净的陈述句，因此漏过：
- `Management prepared the forecast on the assumption that no new financing will be obtained. The closing cash forecast is a deficit of USD 90,000 ...` → auto -90,000 / flag 1
- `The downside scenario assumes a 10% revenue decline. The closing cash forecast is a deficit of USD 90,000 ...` → auto -90,000 / flag 1
- `If the lender does not renew the facility, the company would need alternative financing. The closing cash forecast is a deficit of USD 90,000 ...` → auto -90,000 / flag 1

## 决策

1. **上下文范围**：新增 `_modality_context(text, pos)`：
   - 取触发词所在**整段**（以空行 `\n[ \t]*\n` 为段边界）；
   - 再向前带入上一段末尾**最多两句**（跨段情景前提也能覆盖）；
   - `_extract_period_amounts` 对该上下文跑 `_MODALITY_GATE_RE`，命中即把该句产生的全部候选标 `modality_gated=True`，`_select_period_amount` 返回 `partial`、`value=None`、不写入有效 settings（detail 改为 “source sentence or surrounding paragraph context”）。
2. **保守代价（接受）**：例如 `... though the lender should renew in January.` 会因上下文出现 `should` 落 partial；审计场景宁可人工确认，不自动下结论。无任何条件/假设/情态/疑问语言的普通前置句（如 `Revenue was USD 500,000 for the year. The closing cash forecast is a deficit ...`）仍 auto -90,000 / flag 1。
3. **复核四例结果**：
   - `assumption that no new financing ...` + 下一句 forecast → **partial / None / 无 flag**
   - `downside scenario assumes ...` + 下一句 forecast → **partial**
   - `If the lender does not renew ...` + 下一句 forecast → **partial**
   - 以上前提与 forecast 之间隔一个空行（不同段落）→ **partial**（前段末尾两句带入）
4. **冻结声明（不再加规则）**：v2.3.5 是自动符号/语气推导的**最后一次结构性收口**；之后不再为合成反例追加词表或规则。未覆盖的真实文档句式一律落入 `partial` candidate、人工确认；后续工作转向 5–10 份真实格式管理层持续经营评估段落抽检（观察 partial 比例与误采率）与外部独立 pack，不再逐句构造反例。
5. **测试/版本**：新增 `test_29_modality_gate_previous_sentence_and_paragraph_context`（三项复核原文 + 空行分段版本 + `though ... should` 保守 partial + 干净前置句 baseline 回归）；测试 60 → 61；`ENGINE_VERSION` 60 → 61；版本 2.3.5 / `AAF/2.3`；web 零改动。

## 验证

- 全量 61/61；`tools/invariant_fuzz.py --cases 400` 0 失败；live 验收基准三套场景全过并清理；`check_release` / `final_acceptance` / Node UI test 全绿；合成 #10 不变；`web/` 相对 f43ff83 零改动。

## 边界 / Known limitations

- modality gate 是确定性句级/段落级词表+结构判定，不是通用 NLP；它只降低自动采用，不会静默给错数。
- 跨段上下文只向前带入上一段末尾最多两句；更远段落或高度改写的情景前提仍可能不被 gate 捕获，必须依赖人工复核（重点检查自动采用的持续经营预测项）。
- 无外部独立真实文档抽检 / 审计师抽检；按 ISA 合理保证口径，未发现已知技术性错误。
