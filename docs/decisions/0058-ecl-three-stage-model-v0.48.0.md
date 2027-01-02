# ADR 0058 — v0.48.0：IFRS 9 三阶段 ECL 模型（settings.ecl_model）（GOAL M4.1）

- `settings.ecl_model`（可选对象）：pd_pct、lgd_pct（0–100 必填）；stage2_pd_multiplier（1–20，默认 2）；stage3_lgd_pct（0–100，默认 lgd_pct）；forward_looking_pct（-50–100，默认 0）；未知 key / 非对象 / 缺字段 / 越界 → 400。
- `_ecl_indication`：存在 ecl_model 时按逐笔应收计算三阶段：Stage 1 = 余额 × PD × LGD × (1+FL)；Stage 2 = 余额 × PD × stage2 倍数 × LGD × (1+FL)；Stage 3 = 余额 × stage3 LGD × (1+FL)（PD=100%）；stage 取上传 stage 列或账龄桶（current → 1；over 180 → 3；其余 → 2）。输出 method / stages / stage_items / model；无 ecl_model 时保持原账龄桶矩阵（method = ageing-bucket matrix，旧断言不变）。
- 测试：an17 场景非法输入 5 类 → 400；ecl_model pd 5 / lgd 60 / FL 10 / mult 3 / stage3 70 → Stage 1 20,000 → 660；Stage 2 10,000 → 990；total 1,650（5.5%）；AR-ECL 候选 1,650；清空恢复 2,700。
- engine 31→32；版本 0.48.0 / AAF/0.48；39/39 测试；live 0.48.0；30 sheets；GOAL M4.1 打勾（22/47）；合成 #10 不变。
