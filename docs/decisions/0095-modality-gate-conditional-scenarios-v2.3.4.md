# ADR 0095 — v2.3.4：持续经营候选句的 modality gate（条件/假设/情态/疑问句一律 partial）+ 自动符号推导冻结

## 背景

v2.3.3 已修复英文缩写否定，但自由文本符号判定仍只看“符号”，不看“语气”：
- `If the lender does not renew the facility, the closing cash forecast is a deficit of USD 90,000 ...` → 被读成 auto -90,000 并触发预警（实际是压力情景，不是管理层基准预测）。
- `Unless ...`、句尾 `... if the lender does not renew.` 同理。
- `The closing cash forecast is not negative, is it, USD 90,000 ...`（反意疑问）被读成 auto +90,000。
- 另外发现 `?` 句号未作为分句边界；已一并修正。

## 决策

1. **句级 modality gate**：`_extract_period_amounts` 对每个触发词匹配定位其所在整句（前一个 `. ? ! newline` 到下一个），用 `_MODALITY_GATE_RE` 检查；命中则把该句产生的全部候选标 `modality_gated=True`。`_select_period_amount` 只要选中池内出现 `modality_gated` 候选，就返回 `partial`、`value=None`、不写入有效 settings，detail 说明条件/假设/情态/疑问语言命中并给出候选金额。
2. **gate 词表（情态语气，仅此一次）**：`if / unless / whether / would / could / might / should / assume(s/d/ing) / assumption(s) / scenario(s) / downside / upside / sensitivity / pro forma / hypothetical / conditional / stress case`、`should the`、`were the`、问号 `?`、反意疑问（`, is it` / `, are they` / `isn't it` 等）。
   - 字符串/日期中的 `if` 子串不匹配（词边界）；`May` 月份不误伤（未把 `may` 纳入）。
   - `?` 现在是 `_extract_period_amounts` 的句子边界（`[.?!;\n]`），`_sentence_around` 包含结束标点，确保问号可见。
3. **结果**：
   - 复核四句原文（`If ... deficit`、`Unless ... deficit`、`... deficit ... if the lender does not renew.`、`not negative, is it, USD 90,000`）全部 **partial / value=None / 不应用 / 无预警**。
   - 额外覆盖：`Should the ...`、`Were the ...`、`In the downside scenario ...`、`Assuming no new financing ...`、`Is the ...?`、`would be a deficit`、以及带条件句的正面措辞 `If ..., not negative USD 90,000` → 全部 partial。
   - 无条件/假设/情态的基准句 `The closing cash forecast is a deficit of USD 90,000 ...` 仍 auto -90,000 / flag 1；`negative`/`not negative` 等既往回归保持。
4. **冻结自动符号推导（Known limitations）**：从 v2.3.4 起不再为自由文本持续经营符号/语气追加第五轮词表规则。未覆盖的条件、假设、情态、疑问或新措辞一律应落 `partial` candidate（不自动采用、不静默错算）；下一步验证转向真实文档抽检/外部 pack，而不是继续在合成反例上打补丁。已写入 README 的 Known limitations。
5. **测试/版本**：新增 `test_28_modality_gate_conditional_scenario_question`（11 条 modal/conditional/question 句 + 基准句回归）；测试 59 → 60；`ENGINE_VERSION` 59 → 60；版本 2.3.4 / `AAF/2.3`（HTTP 头 major.minor 保持 AAF/2.3）；web 文件未改动。

## 验证

- 全量 60/60；`tools/invariant_fuzz.py --cases 400` 0 失败；live 验收基准三套场景全过并清理；`check_release` / `final_acceptance` / Node UI test 全绿；合成 #10 不变；`web/` 相对 f43ff83 零改动。

## 边界 / Known limitations

- modality gate 是句级确定性词表+结构判定，不是通用 NLP；它只降低自动采用（partial），不会导致错误方向的自动数值；未覆盖的新语气/新句式应人工填写 `settings.going_concern_inputs`。
- 句子边界按 `. ? ! newline` 简单切分；带缩写点（如 `31 Dec. 2025 if ...`）的文本可能切不到句尾条件词，属于已知限制；生产数据应人工复核 partial/自动项。
- 外部独立真实数据盲测与审计师抽检仍缺；按 ISA 合理保证口径，未发现已知技术性错误。
