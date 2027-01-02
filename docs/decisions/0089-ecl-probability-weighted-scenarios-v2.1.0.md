# ADR 0089 — v2.1.0：ECL 概率加权情景（settings.ecl_model.scenarios）+ 后台启动 flags 清理

## 决策

- **ECL 概率加权情景**：`settings.ecl_model` 允许可选 `scenarios: [{name, weight_pct, pd_pct, lgd_pct}]`（1–20 个）：
  - 校验：列表、对象、weight/pd/lgd 数值 0–100、weight > 0、权重和 > 0、每个情景必须同时给 pd_pct 与 lgd_pct（不满足 → 可读 400/ValueError）。
  - 归一化：权重按总和归一到 100%，加权平均 `pd_pct = Σw·pd/Σw`、`lgd_pct = Σw·lgd/Σw`，写回归一化后的模型（`scenarios` 含归一化 weight）；不再要求标量 `pd_pct/lgd_pct`。`stage3_lgd_pct` 缺省取加权 LGD；`stage2_pd_multiplier`、`forward_looking_pct`、`discount_rate_pct` 照旧生效。
  - `_ecl_indication` 输出 `scenarios_applied`、`weighted_pd_pct`、`weighted_lgd_pct`；note 更新（不再写“无 probability-weighted scenarios”；仍声明无 SICR 标准、无完整到期日折现、无 write-off）。
- **后台启动 flags**：`audit_platform.py` 与 `local_ai._spawn_ollama` 的 Windows 脱离进程 flags 去掉与 `DETACHED_PROCESS` 冲突的 `CREATE_NO_WINDOW`（保留 `CREATE_NEW_PROCESS_GROUP | DETACHED_PROCESS` + `CREATE_BREAKAWAY_FROM_JOB` 尝试）；验证 start/stop 正常。
- 版本 2.1.0 / `AAF/2.1`；`ENGINE_VERSION` 53 → 54；测试 53 → 54（`test_22_ecl_probability_weighted_scenarios`：Base 60% PD2%/LGD40% + Downside 40% PD8%/LGD60% → 加权 PD 4.4% / LGD 48%；AR 10,000 stage1 → ECL 211.2；权重 3:2 归一为 60:40；标量模型仍 200.0；6 类非法输入抛 ValueError）。

## 验证

- test_22 通过；全量 54/54；live 验收基准三套场景全过并清理；`check_release` / `final_acceptance` / Node UI test 全绿；合成 #10 不变。

## 边界

- 加权平均 PD/LGD 只是单期简化（非逐情景完整 ECL 分布/多期折现）；仍无 SICR 判别、write-off、税影响；按 ISA 合理保证口径，未发现已知技术性错误。
