# ADR 0088 — v2.0.0：模型深度包——IFRS 15 合同负债、递延税亏损结转、ECL 可选折现

## 决策

1. **IFRS 15 合同负债**（`app/real_analytics.py`）：`_caption_for_account` 将名称含 `contract liab* / deferred revenue / unearned revenue` 的负债归入新报表行 `Contract liabilities`（`LIAB_CAPTION_ORDER` 在 Accruals 之后；`_is_current_account` 视为流动）；`_build_cash_flow` 增加 `d_cl` 与经营现金流行 `Increase/(decrease) in contract liabilities`（`cfo` 加 `+ d_cl`）；`_build_notes` 非零时生成 `Contract liabilities` 附注（current / prior，说明预收对价、IFRS 15.120 剩余履约义务需合同级数据、未从上传记录推导）。`LIAB_WORDS`/名称资产已支持 `contract asset(s)`。
2. **递延税亏损结转**：`_deferred_tax` 将类型或描述含 `tax loss` / `loss carry`（或类型同时含 carry 与 loss）的行识别为 `loss_carryforward`，按 `|carrying_amount| × 法定税率` 计入 DTA（不评估未来应税利润可实现性）；输出 `loss_carryforward_total / has_loss_carryforward`，note 注明；summary `deferred_tax_loss_carryforward` + Summary sheet 一行。
3. **ECL 可选单期折现**：`settings.ecl_model` 允许可选 `discount_rate_pct`（0–100，非法 400）；提供时对每个 stage 的 ECL 乘单期折现因子 `1/(1+r)`（illustrative proxy，非完整到期日折现）；输出 `discount_rate_pct / discount_factor`，note 说明；未提供时行为不变。
4. 版本 2.0.0 / `AAF/2.0`；`ENGINE_VERSION` 52 → 53；测试 52 → 53（`test_21_model_depth_contract_liabilities_losses_ecl_discount`：合同负债 15,000 vs prior 5,000 → 流动负债行、附注、经营现金流行 +10,000；亏损结转 50,000@20% → DTA 10,000、DTL 1,600、net 8,400；ECL PD5%/LGD40%/折现 10% → 200/1.1 = 181.82，无折现 200.00，非法 150 抛 ValueError）。

## 验证

- 全量 53/53；live 验收基准三套场景全过并清理；`tools/invariant_fuzz.py` 400 例；`check_release` / `final_acceptance` / Node UI test 全绿；合成 #10 不变。

## 仍未完成（如实）

- IFRS 15 仅合同负债行/附注/现金流，不含履约义务分解与 IFRS 15.120 量化；递延税亏损结转不做可实现性评估；ECL 折现为单期代理，无多期/概率加权情景；现金流量表处置损益/FX 影响仍在差异行。无外部真实数据盲测/审计师抽检，按 ISA 合理保证口径，未发现已知技术性错误或 100%。
