# ADR 0081 — v1.3.0：税率抽取防误用 + 预计算验收基准（2 套场景）

## 修正

1. **法定税率抽取过滤 effective / VAT / GST 等提及**（`_find_tax_rate_doc`）：此前通用 `tax rate of N%` 正则会先命中附注里的 “effective tax rate was 26.9%” / “VAT rate of 15%”，把实际税率误当法定税率。现在逐条扫描全部匹配，跳过前缀含 `effective / VAT / GST / sales tax / withholding / deferred / reduced / penalty` 的提及，仅采用合法 0 < rate ≤ 60；`test_14` 覆盖 effective→statutory 混排、只有 effective+VAT（→ missing）、`corporate tax rate 25%`（→ 25）。
2. **判断/估计章节抽取停止条件加固**（`_extract_judgements_text`）：空行后若下一行是其他附注章节标题（tax / employee / share-based / EPS / subsequent / related party / commitments / contingencies / share capital / segment / revenue / financial instruments / leases / PPE / inventories / note N 等）即停止当前章节，避免把后续无关段落误当第二条判断。
3. `ENGINE_VERSION` 46 → 47（抽取行为变化）；版本 1.3.0 / HTTP 头 `AAF/1.3`；测试数 45 → 46。

## 预计算验收基准 `tools/acceptance_benchmark.py`

- 通过公共 API（与用户同样的 draft → upload → commit → GET analytics 流程）上传 2 套场景包，对比代码中**预先手算**的期望值（`SCENARIO_A_EXPECTED` / `SCENARIO_B_EXPECTED`），逐项输出 `{ok, actual, expected}`，结束后清理自己创建的 engagement / draft / 上传 blob 并校验计数归零：
  - **A · Atlas Manufacturing Ltd**（全自动输入）：TB（现金 40k、应收 30k、存货 20k、PPE 80k、应付 20k、借款 40k、股本 80k、收入 120k、成本 50k、费用 30k、财务费用 5k、税 5k）+ AR ageing（10k stage 1 / 20k stage 2）+ 附注（7 政策 + 1 条判断；正文先写 effective tax 24.2% 与 VAT 15%，再写 statutory 25%；PD 5% / LGD 40% / FL 10%；cash forecast 90,000 / burn 2,000 / covenant 50,000 vs 45,000；opening shares 50,000；SBP 3,000）。手算期望：收入 120,000、毛利 70,000、PBT 35,000、税 5,000、利润 30,000、总资产 170,000 = 负债 60,000 + 权益 110,000；materiality revenue 1% = 1,200 / 900 / 60；tax expected 8,750、difference −3,750；ECL 10,000×5%×40%×1.10 = 220 + 20,000×5%×2×40%×1.10 = 880 → 1,100；going concern flags 0；EPS 30,000/50,000 = 0.60；SBP 3,000；policies 7；judgements settings_items 1；inputs auto_derived 7 / missing 0；税率来源必须是 statutory 25%（非 effective 24.2% / VAT 15%）。
  - **B · Format Pack Trading Ltd**（格式包）：TB + 固定宽度银行流水 TXT（期末 100,000）+ OFX 银行流水（期末 100,000）+ TSV GL（描述含逗号 `Manual accrual, December`）+ ZIP（内含 AR ageing CSV 5,000 与 prose TXT）。期望：cash 100,000；2 个 bank_statement 数据集全部 Agrees；TSV 描述保留逗号；ZIP 子文件 `AR_Ageing_2025.csv` structured；AR ageing total 5,000；生成 ar_aging SUP 候选。
- 2026-12-31 live 运行结果：**两套场景全部 `ok=true`**，`cleanup_counts = {engagements:1, entry_engagements:0, entry_drafts:0, entry_uploads:0}`（仅 #10 保留）。
- **局限**：这是同一作者编写的自检基准，不等于“独立盲测”。独立验收仍需 2–3 套由外部提供、答案预先独立计算的数据包，以及独立审计师抽检错误率；对外按 ISA 合理保证口径，未发现已知技术性错误。
