# ADR 0073 — v0.60.2：侧栏/顶部保持克制回归检查（GOAL M9.3）

## 决策

- 不新增任何内部指标卡到侧栏或顶栏：侧栏只保留 brand、`← All engagements` 链接、紧凑的当前 engagement 身份（名称 / 财年结束日 / 状态，由 `app.js` 渲染）与一行边界声明 `Synthetic data only · Not a real audit · L4 human gate`；`#side-file-note` / `.mcp-mini` / `.file-mini` 等旧指标卡代码保持移除。
- Workspace 顶栏只保留：面包屑、单个 `Synthetic data` 徽标、engagement 下拉、`Run audit stages` 与 `Reset` 两个按钮。`/real` 顶栏：`Local · Confidential` 徽标 + 2 个导航链接。首页顶栏：3 个操作按钮 + 1 个链接。内部数字仅在 Overview 等正文视图展示，不在 chrome 重复。
- 新增回归测试 `HttpApiTests.test_10_workspace_chrome_stays_restrained`：解析 `/workspace` 的 `<aside class="sidebar">` 与 `<header class="topbar">` 区块，断言边界声明恰好出现一次、`side-home-link / side-engagement / side-foot / side-boundary` 各一次、无 `side-file-note / mcp-mini / file-mini / ENGAGEMENT FILE / kpi / metric / stat-card / summary-chip`，顶栏 1 徽标 + 2 按钮 + 1 select 且无内部指标文字；检查 `/app.js` 侧栏渲染模板只含 Current engagement / name / Financial year end / status 且不含 metric/score/isa/ifrs/audit log/working paper/evidence/count；`/app.js` 无旧指标卡逻辑；`/real` 顶栏 1 徽标 + 2 链接；首页顶栏 3 按钮 + 1 链接；全部零 CJK。
- 版本 0.60.2（HTTP 头 `AAF/0.60`）；engine 43 不变；测试 41 → 42。

## 验证

- `python -m unittest discover -s tests -t .` 全量通过（42/42）；live 冒烟 `/api/health=0.60.2`、`/workspace` 与 `/real` 正常。

## 边界

- 仅 UI chrome 约束，不改变任何审计逻辑/口径；合成 #10 不变；不是审计意见、永不签字。
