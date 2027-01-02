# ADR 0079 — v1.1.0：从上传文档自动推导 settings 输入 + 自动化就绪/缺口报告（减少“要人填才有数”）

## 背景（DeepSeek review 指出）

`statutory_tax_rate / ecl_model / going_concern_inputs / eps_inputs / share_based_payments / judgements_estimates / policy_overrides` 等默认为空，只有人工填 settings 才输出对应结果；不填时只能显示 missing / illustrative，无法做到“只丢文件就跑完整”。

## 决策

1. **自动推导（`_auto_derive_inputs(cfg, documents)`）**：对证据文档 `text_excerpt`（含本机 OCR 文本）做确定性正则抽取；**显式 settings 永远优先**（不覆盖用户明确提供的值），抽取结果记录来源文件 + 摘录（`derived_inputs[key] = {status: explicit|auto_derived|partial|missing|by_design, value, source, detail, needed, impact}`）：
   - `statutory_tax_rate`：`statutory/corporate/enacted/applicable ... tax rate ... N%` 或 `tax rate of N%`（0 < N ≤ 60）。
   - `ecl_model`：`probability of default / PD ... N%` 与 `loss given default / LGD ... N%` 同时存在才生成（含默认 `stage2_pd_multiplier = 2.0`、`stage3_lgd_pct = LGD`）；可选 `forward-looking adjustment ... N%`（-50..100）。只有显式 `ecl_rates` 无模型 → status `partial`。
   - `going_concern_inputs`：`cash forecast (for) (the) next 12 months / 12-month cash flow forecast / closing cash forecast ... amount`（必需）→ `cash_forecast_next_12m`；可选 `monthly burn forecast`、成对的 `covenant limit / covenant actual`（limit > 0）。支持负号与括号负数。
   - `eps_inputs`：`opening ordinary shares ... N` / `N ordinary shares in issue at 1 January ...`；`issued N ordinary shares on YYYY-MM-DD`（可多条）；`options over N shares at exercise price X`；可选 `average market price`。至少需 opening_shares > 0。
   - `share_based_payments`：`share-based payment (expense) ... N`（最多 5 条，结算方式默认 equity，注明需对照附注）。
   - `judgements_estimates` 与 `policy_overrides` **不做不可靠的自动抽取**：保持 `missing`/`partial`/`explicit` 状态与明确的缺料指引（需上传附注或填 settings）。
2. **自动化就绪报告（`_build_input_requirements(derived_meta, tb)`）**：输出 `input_requirements = {available, items[], missing_items[], counts{auto_derived, explicit, partial, missing, by_design}, missing_keys[], account_mapping_needs_review, manual_judgement_steps[], note}`；按 key 列出状态、值、来源、需要上传的资料/字段、对输出的影响；`post_accepted_adjustments` 与 disposition / 签字等列 `by_design`（人工判断，永不自动化）；`manual_judgement_steps` 明确列出三项人工判断步骤。缺失输入不阻塞分析（相关程序保持 unavailable/illustrative，不冒充完成）。
3. **生效与追踪**：自动推导在文档读取后、全部计算前把值写入**本次有效 `cfg`**（`result.settings` 显示有效值；显式 settings 表仍只保存用户显式设置，不把推导值写回为显式）；`result.derived_inputs` 与 `assumption` 记录推导来源；显式设置覆盖时 status 变 `explicit`，缓存因 settings_hash 变化全量重算。修复 `compute_analytics` 中重复出现一次的 `_load_uploads` 调用。
4. **summary / 交付物 / UI**：`summary` 增 `inputs_auto_derived / inputs_explicit / inputs_partial / inputs_missing / inputs_missing_keys`；`Summary` sheet 增 3 行（auto/explicit/partial/missing 计数、仍缺失 keys、需复核映射数）；30 sheets 不变；`/real` Overview 新增 **Inputs & automation readiness** 面板（状态 pills、缺失 input 的“需要什么/影响”、逐项 source/detail、人工判断步骤列表），chips 增 Auto inputs 摘要；Node 转义测试加入该面板。版本 1.1.0（HTTP 头 `AAF/1.1`）；`ENGINE_VERSION` 43 → 44；测试数 43 → 44。

## 测试

- `test_12_auto_derived_inputs_and_gap_report`（Auto Inputs Ltd：TB + AR ageing + Tax/ECL/GoingConcern note）：自动推导 tax 24%、ECL PD 4%/LGD 50%/FL 5%（默认 stage2×2.0、stage3 LGD 50 → allowance 210 + 1,260 = 1,470）、cash forecast 250,000 + monthly burn 5,000、opening shares 100,000 + 20,000 issued 2025-07-01、SBP expense 7,000；`judgements_estimates`、`policy_overrides` missing；`post_accepted_adjustments` by_design；counts = 5 auto / 0 explicit / 0 partial / 2 missing / 1 by_design；tax reconciliation expected 7,200（TAX-ETR 候选）、ecl model 1470、going concern forecast available、EPS available、SBP 7000；Summary sheet 3 行；30 sheets；显式 POST tax 20% + ECL 10%/40% 覆盖（expected tax 6,000、allowance 2,800、explicit 2 / auto 3），GET 命中缓存；`/real.js` readiness tokens；清理测试数据。全量 44/44 通过。

## 仍未完成（如实）

- `judgements_estimates` 与 `policy_overrides` 仍未自动抽取（需上传附注或人工填写）；提取值为确定性正则线索，仍需对照源文档复核；无独立真实客户盲测与外部审计师抽检证据，按 ISA 合理保证口径，未发现已知技术性错误。
