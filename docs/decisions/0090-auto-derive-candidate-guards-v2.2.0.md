# ADR 0090 — v2.2.0：自动推导改为“候选 → 采用”两层 + 报告期过滤 + 禁止编造默认值（四类反例修复）

## 背景

v1.1.0–v2.1.0 的 `_auto_derive_inputs` 用正则取“第一个看起来像”的数字并直接写入 settings、标成 `auto_derived`，同时用硬编码默认值补齐文档没写的参数。外部复核按真实财报句式构造了四个可稳定复现的反例：持续经营取到上年比较现金、ECL 分阶段参数被忽略且偷偷塞默认、股份支付一律 equity/0 未确认、EPS 把红股当普通新股加权并把可转债利润调整固定为 0。

## 决策

1. **两层分离（candidate → adopt）**：`_auto_derive_inputs(cfg, documents, year_end="")` 仍是确定性抽取，但只有语义完整且无歧义的候选才升级为 `auto_derived` 并写入有效 settings。出现限定词/缺项/冲突时，状态降为 `partial`、`value = None`、不修改有效 settings（计算保持不可用），`detail` 说明未采用的候选及缺少的输入，`needed` 提示手工填写；`partial` 计入 `input_requirements.counts.partial` 与 `summary.inputs_partial`。
2. **报告期过滤**：`compute_analytics` 把 engagement 的 `year_end` 传进 `_auto_derive_inputs`；持续经营预测金额与 EPS 股本变动按报告期过滤，`2024` 等比较期金额/事件不会进入 `2025` 参数（无 year_end 的直接调用按文档中最新的显式年份回退）。被忽略的比较数在 detail 中披露。
3. **ECL（P0）**：
   - 基础 PD/LGD 抽取跳过 stage 2 / stage 3 子句；新增 stage 2 PD（`stage2_pd_pct`，如 “For stage 2 assets the lifetime probability of default is 12%”）与 stage 3 LGD（`stage3_lgd_pct`，如 “for stage 3 assets the loss given default is 45%”）的专门抽取；分阶段值冲突、或文档提到 stage 2/3 但解析不出对应参数时 → `partial`，不自动应用。
   - 删除默认值：`_normalise_settings` 不再注入 `stage2_pd_multiplier = 2.0`、`stage3_lgd_pct = lgd`、`forward_looking_pct = 0`；允许新键 `stage2_pd_pct`（0–100），且与 `stage2_pd_multiplier` 互斥（同时给 → 400/ValueError）。`_ecl_indication` 对未提供的 stage 2 PD / stage 3 LGD / forward-looking 使用明确的计算回退，并在输出 `assumptions` 逐条标注为“系统假设、非文档来源”；`stage2_pd_pct` 存在时 stage 2 ECL = outstanding × stage2 PD × LGD × FL，不再乘隐藏的 2.0。
   - 回归：给定 PD 4% / LGD 50% + stage 2 PD 12% + stage 3 LGD 45%，100,000 Stage 2 + 100,000 Stage 3 → 6,000 + 45,000 = **51,000**（旧逻辑 54,000）。
4. **股份支付（P1）**：自动推导要求同句/相邻分句明确写出结算方式（`equity-settled` / `cash-settled`）和期末尚未确认金额（`remains unrecognised` / `remaining unrecognised`），才采用；缺任一 → `partial`、不应用，不再假设 equity 或 0。`_normalise_settings` 的 settlement 改为必填（缺省/非法 → 400）。回归：cash-settled 7,000 + 3,000 remains unrecognised → equity 0 / cash 7,000 / remaining 3,000。
5. **EPS（P1）**：
   - 红股：股本变动条目支持 `type: "bonus"`；`_eps_and_share_based` 对 bonus 按“自期初即存在”追溯调整此前股数（分段加权），普通发行仍按日期加权；输出 bonus 条目的 `restatement_factor`，notes detail 不再把红股显示成 0 天加权。回归：期初 100,000 股 + 2025-07-01 红股 20,000 股 → 加权 120,000；利润 300,000 → 基本 EPS 2.5000。
   - 可转债：自动推导同时解析本金（principal / loan notes of USD …）与票面利率（interest/coupon … %）→ `profit_adjustment = 本金 × 利率`（税前，税影响未建模，note 声明）；缺本金或利率 → `partial`、不采用，不再固定 0.0。回归：500,000 × 6% = 30,000；稀释分子 330,000 / 分母 145,000 → 稀释 EPS 2.2759。
   - 供股、拆股/合并、无法解析的 bonus mention：明确识别为未解决限定词 → EPS inputs `partial`，不输出任何 EPS 数字，只提示需要的输入。
6. **文档/测试**：`test_23_auto_derive_adversarial_guards` 原样放入四段复核文字，并各加“不应自动采用”断言（仅上年现金 → partial；stage 2 未解析 → partial；SBP 缺结算方式 → partial；rights / 无利率可转债 / 未解析 bonus → partial）；`test_12` 与验收基准场景 A 的合成注记补全显式 stage 2 PD / 剩余未确认金额（期望值不降低：Scenario A ECL 仍 1,100）。`ENGINE_VERSION` 54 → 55；版本 2.2.0 / `AAF/2.2`；测试 54 → 55。

## 验证

- 全量 55/55；`python tools/invariant_fuzz.py --cases 400` 0 失败；live 验收基准（Atlas 27 项、Format Pack 7 项、Sample Services pack 14 项）全过并清理；`check_release` / `final_acceptance` / Node UI test 全绿；合成 #10 不变。

## 仍未完成 / 边界

- 自动推导仍是确定性的正则/句式抽取，不是通用财报语义理解；句式差异可能落到 `partial`（安全但不自动），需要人工填写或外部 pack 继续扩展。
- 红股只支持按股数追溯；供股（theoretical ex-rights）、拆股/合并、复杂可转债（税盾、反稀释序列、部分转换）仍需手工 `settings.eps_inputs`。现金结算股份支付的负债公允价值重估未建模。
- ECL 仍是三阶段示例模型（无 SICR 判定、无完整到期日折现/write-off）；ECL forward-looking 0% 仍是计算回退但已明确列示在 assumptions。无外部独立真实数据盲测/审计师抽检，按 ISA 合理保证口径，未发现已知技术性错误或 100%。
