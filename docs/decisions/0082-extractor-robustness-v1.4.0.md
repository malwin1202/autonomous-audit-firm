# ADR 0082 — v1.4.0：自动抽取器真实写法变体加固

## 决策

- **政策标题**：`_strip_heading_number` 去除末尾句点（`Revenue recognition.`、`Inventory.`）；PPE 支持 `Property, plant & equipment`；income_tax 支持 `Taxes on income`；编号前缀（如 `3.1.2`）继续支持。
- **判断/估计章节标题**：新增 `_is_judgement_section`，支持 `Critical accounting estimates and judgements`（estimates 在前的顺序）、`Critical judgements, estimates and assumptions`、`Significant judgements`、`Key sources of estimation uncertainty` 等；仍排除普通正文句与不相关章节；空行后遇到其他附注标题停止（沿用 v1.3.0 规则）。
- **税率**：新增表格写法 `Statutory tax rate | 25%`（`_TAX_RATE_RE_3`）；保留 effective/VAT/GST/withholding 过滤。
- **持续经营预测**：新增 `forecast cash balance ... is/of ... USD N` / `cash position is forecast ...` 写法（`is/to be/of/at/: /=` 可选）。
- **EPS 输入**：期权支持 `N share options with an exercise price of USD X`（`_erase` 与 `options over N shares at exercise price X` 并存）；新增可转债 `convertible ... into/for N ordinary shares`（profit_adjustment 默认 0，需人工确认利息影响）；新增优先股股利 `preference dividends ... USD N`。
- `ENGINE_VERSION` 47 → 48；版本 1.4.0 / HTTP 头 `AAF/1.4`；测试 46 → 47（`test_15_extractor_robustness_variants`：带编号/句点/& 的 7 政策；`Critical accounting estimates and judgements` 子标题与后续无关章节截断；EPS 期权/可转债/优先股股利；税率表格 `| 25%`；`forecast cash balance is USD 75,000`）。

## 验证

- `test_15` 通过；全量 47/47；`tools/acceptance_benchmark.py` 两套场景仍全过并清理；`tools/check_release.py`、`tools/final_acceptance.py`、`node tools/test_real_ui.js` 全绿；live `/api/health=1.4.0`。

## 边界（如实）

- 仍是确定性正则/标题启发式：非标准标题、纯表格型政策、低质 OCR、跨页段落、复杂可转债条款（利息/税影响）与多次期权授予可能抽不到或需要人工核对；`input_requirements` 会将未抽到的项保留为 missing/partial。无独立外部盲测与审计师抽检，按 ISA 合理保证口径，未发现已知技术性错误。
