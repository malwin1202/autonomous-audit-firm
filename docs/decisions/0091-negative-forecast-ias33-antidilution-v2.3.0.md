# ADR 0091 — v2.3.0：负向现金预测符号识别 + IAS 33 逐工具反稀释 + SBP 跨句关联 + 可转债税后调整

## 背景

v2.2.0 修复四类自动推导反例后，复核发现三个剩余问题：持续经营现金预测写成 `negative / deficit / shortfall` 时被当正数（会吞掉持续经营警示，P0）；稀释 EPS 只在合计层面判断反稀释，未按 IAS 33 逐工具测试（P1）；股份支付“费用在第一句、剩余未确认在下一句”时被判 partial（P2，安全但漏采）。另提示可转债自动推导的 `profit_adjustment` 为税前利息，IAS 33 要求加回税后利息。

## 决策

1. **负向金额限定词（P0）**：`_scan_money_with_years` 增加 `_amount_sign_qualifier(prefix)`：在当前分句、金额前最多 6 个词内识别 `negative / deficit / shortfall / short of / overdrawn / minus` 并取负；`no / not / without / never / nor / neither / zero / nil / free / absence` 等否定词在限定词前出现时视为未取负（如 `no shortfall`、`not negative`）；正负限定词混杂或与括号负数叠加 → `sign_ambiguous`，`_select_period_amount` 返回 `partial`、不写入有效 settings。覆盖四种写法：`negative USD 90,000`、`a deficit of USD 90,000`、`a net cash shortfall of USD 90,000`、`USD (90,000)` → 全部得到 **-90,000** 并触发 `Forecast cash position turns negative within 12 months (-90,000.00).`（flag_count 1）。`short of` 同样取负；否定写法保持正数。
2. **IAS 33 逐工具反稀释（P1）**：`_eps_and_share_based` 不再把全部期权/可转债合并后才与基本 EPS 比较。改为：
   - 构造候选工具：期权（treasury stock method，增量股数，收益调整为 0，增量 EPS = 0）与可转债（增量股数 = 转股数，增量收益 = profit_adjustment，增量 EPS = profit_adjustment / 转股数）。
   - 按增量 EPS 从低到高排序（最稀释优先；同值时期权优先），逐个与“当前累计稀释 EPS”比较：只有当纳入后 `new_num / new_den < cur_num / cur_den` 才纳入；否则单独排除（`convertible_tests[].dilutive = false` 并说明增量 EPS 与当前稀释 EPS）。期权 `options[].dilutive` 反映最终是否纳入；`convertible_shares / convertible_profit_adjustment` 为“已纳入稀释 EPS 的金额”；新增 `convertible_tests / included_instruments / excluded_instruments`。
   - 复核例子：利润 300,000、期初 100,000 股（基本 EPS 3.00）；期权 10,000 份@行权 1.00、市价 2.00 → 增量 5,000 股，纳入；可转债 10,000 股、调整 100,000 → 增量 EPS 10.00 > 3.00，排除；稀释分子 300,000 / 分母 105,000 → **2.8571**。若全部工具均反稀释，稀释 EPS = 基本 EPS，`antidilutive = true`。
3. **SBP 同段下一句关联（P2）**：`_auto_derive_inputs` 的 SBP 段按段落（空行分隔）再分句；当费用所在分句/分号后分句没有剩余未确认金额时，允许读取**同一段落紧邻下一句**的 `remains/remaining unrecognised` 金额（前提：下一句不引入新的 `share-based payment expense` 金额）。跨空行段落不关联、保持 `partial`；结算方式仍必须在费用分句内明确，仍不假设 equity / 0。复核两句写法 → `cash / 7,000 / remaining 3,000` 自动推导。
4. **可转债税后利润调整**：自动推导可转债 `profit_adjustment = 本金 × 票面利率 × (1 − 法定税率)`（当 `eff["statutory_tax_rate"]` 可用时，含同次从文档自动推导或显式 settings）；无可用法定税率时保留税前金额，并在 `derived_inputs.eps_inputs.detail` 明示 `pre-tax (no statutory tax rate available; tax effect ignored and disclosed)`。复核例子加 20% 税率 → 调整 24,000、稀释分子 324,000 / 分母 145,000 → **2.2345**；无税率时保持 30,000 / 2.2759 并披露。
5. **测试/版本**：新增 `test_24_negative_forecast_per_instrument_dilution_sbp_cross_sentence`（四类负向写法 + 否定写法 + 混杂 partial；逐工具反稀释 + 全部反稀释；SBP 跨句 + 跨段 partial；20% 税率 / 无税率两版）；测试 55 → 56；`ENGINE_VERSION` 55 → 56；版本 2.3.0 / `AAF/2.3`。

## 验证

- 全量 56/56；`tools/invariant_fuzz.py --cases 400` 0 失败；live 验收基准（Atlas 27 项、Format Pack 7 项、Sample Services pack 14 项）全过并清理；`check_release` / `final_acceptance` / Node UI test 全绿；合成 #10 不变。

## 仍未完成 / 边界

- 负向识别是有限词表与 6 词窗口的确定性启发式；新写法会落到 `partial`（安全但不自动），不会静默按正数采用。
- 稀释 EPS 仍无供股理论除权调整、拆股/合并、股份支付潜在普通股、参与性工具、子公司/联营潜在普通股等完整 IAS 33 范围；可转债利润调整以票面利息×本金近似，未处理折溢价摊销、实际利率法、转换/回购、税项复杂差异。
- ECL、自动推导仍为确定性示例/句式抽取；无外部独立真实数据盲测/审计师抽检，按 ISA 合理保证口径，未发现已知技术性错误或 100%。
