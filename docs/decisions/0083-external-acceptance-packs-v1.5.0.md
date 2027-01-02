# ADR 0083 — v1.5.0：外部验收数据包运行器（独立盲测接入格式）

## 决策

- `tools/acceptance_benchmark.py` 增加 `--pack <dir>`（可重复）：读取 `<dir>/pack.json`（name / client / acceptance / files / checks）→ 通过公共 HTTP API 走完整 draft → upload → commit → analytics 流程 → 用声明式期望对账 → 输出逐项 `{ok, actual, expected}` JSON → 清理自己创建的 engagement/draft/上传文件。适用于外部提供的真实格式盲测包：答案由外部预先算好并写入 `checks`。
- 支持断言操作符：`equals`（数值容差 1e-6）、`approx`（可带 `tol`）、`contains`（子串或列表项）、`truthy`、`exists`、`gte`、`lte`；路径为点号路径支持列表下标（`items[0].area`）。
- 新增示例包 `tools/benchmark_packs/sample_services/`（`pack.json` + TB + tax note，14 项手算期望：revenue 50,000 / PBT & profit 30,000 / assets = equity 90,000 / materiality 500 / statutory rate 20% auto / tax expected 6,000、difference −6,000 / input counts auto 1、missing 6 / missing_keys 含 judgements_estimates）与 `tools/benchmark_packs/README.md`（格式说明与使用命令）。
- 版本 1.5.0 / `AAF/1.5`（工具与文档变更；engine 48 不变）；测试 47 → 48（`test_16_external_pack_runner` 直接验证路径解析与全部断言操作符、示例包结构、README 与 `--pack` 接口）。

## 使用（外部验收）

```powershell
python tools/acceptance_benchmark.py --pack <external_pack_dir>
python tools/acceptance_benchmark.py --pack <pack1> --pack <pack2>
```

## 边界

- 运行器只负责盲测执行与对账；期望值必须由外部独立计算，通过只是回归证据，不是审计意见、不签字。仍未取得外部独立数据包与审计师抽检结果，按 ISA 合理保证口径，未发现已知技术性错误；合成 #10 固定口径不变。
