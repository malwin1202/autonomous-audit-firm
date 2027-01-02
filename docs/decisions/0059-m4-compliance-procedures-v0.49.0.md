# ADR 0059 — v0.49.0：M4.3–M4.7（递延税调节拆分 / 交付日期截止 / 持续经营预测 / NRV 多来源 / ROU 拆分）

- **M4.3**：`tax_reconciliation` 与 `deferred_tax` 同时可用时追加 `deferred_tax_expense_indicator = DTL − DTA`、`permanent_other_difference = (actual − expected) − indicator`、`breakdown_note`；summary 2 键。
- **M4.4**：新数据集 `delivery`（invoice_no + delivery_date）：`_delivery_cutoff` 以发票号匹配 GL 收入分录描述；journal ≤ year-end < delivery_date 或 |delivery − journal| > 30 天 → 例外；输出 deliveries / tested / exceptions / total_exception_amount；summary`delivery_cutoff_available/exceptions`。
- **M4.5**：`settings.going_concern_inputs`（cash_forecast_next_12m 必填；monthly_burn_forecast / covenant_limit + covenant_actual 成对；非法 400）；`_going_concern_forecast`：负现金预测 / 12 个月 burn > 期末现金 / covenant breach → flags；level Significant / No indicators；非 ISA 570。
- **M4.6**：新数据集 `nrv_evidence`（sku / item + unit_price / nrv）：`_inventory_nrv_evidence` 匹配存货清单 SKU，证据价替换清单 NRV 重算 write-down；输出 items / base_write_down / adjusted_write_down / delta；summary 2 键。
- **M4.7**：`_rou_split(lease_recalc)`：ROU 资产 = 租赁付款 PV；加权折现率；首年利息 = Σ PV × rate；首年本金 = payments − interest；与 TB lease liability 差异；summary 2 键。
- Summary sheet 5 行；result 新增 `going_concern_forecast / delivery_cutoff / inventory_nrv_evidence / rou_split`；未改 UI/notes（M9.1 时补面板）。
- 验证：新 **M4 Completion Ltd**（TB PBT 80,000 / tax 12,000；temp diff deductible 40,000；GL INV-900 12-30 revenue 5,000；delivery INV-900 2026-01-05；inventory SKU1 100×50 NRV 45 + evidence 55；lease 10,000×3y@5%）+ settings statutory_tax_rate 25 + going concern forecast（−25,000；covenant 120,000 vs 100,000）：
  - tax：expected 20,000 / actual 12,000 / diff −8,000 / deferred indicator −10,000 / permanent-other 2,000；
  - delivery：1 exception 5,000（Journal before year-end but delivery after year-end (cut-off)）；
  - forecast：2 flags，Significant going-concern indicators (management forecast)；4 类非法输入 400；
  - NRV evidence：base 500 → adjusted 0（delta −500）；ROU：PV 27,232.48 / rate 5.0 / interest 1,361.62 / principal 8,638.38 / difference to TB 27,232.48；
  - summary / Summary sheet 断言。
- engine 32→33；版本 **0.49.0 / `AAF/0.49`**；M4 7/7 完成（27/47）；30 sheets；合成 #10 不变。
