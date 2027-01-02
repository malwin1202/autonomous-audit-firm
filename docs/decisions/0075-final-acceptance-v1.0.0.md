# ADR 0075 — v1.0.0（1.0.0）：最终验收（GOAL M10.2）

## 决策

- 正式版本升至 **1.0.0**（HTTP 头 `AAF/1.0`；旧 `AAF/0.x` 仅代表 0.x 开发期）；engine 43 不变。
- 新增只读最终验收脚本 `tools/final_acceptance.py`：核对 live `/api/health` 与 `/api/info` 版本等于 `app.__version__`、状态 ok；合成 engagements 仅 1 个（id 10）；`/api/engagements/10/overview` 的 `workpapers=43 / documents=48 / artifacts=26 / evidence=135`、aggregate `profit_overstatement=306600 / assets_net_overstatement=101600 / liabilities_net_understatement=205000 / identity_holds=true`、状态 `awaiting_partner_decision`；`/programme` 179 项；`/artifacts` 列表与 `artifacts/engagement_10/` 文件均为 26；`/api/home` 无残留 real engagement / drafts；SQLite 计数 43/48/26/135/1/0/0；`git status --porcelain` 为空（`--allow-dirty` 供提交前预检）。
- 验收结果（提交后运行 `python tools/final_acceptance.py`）：全部检查 `ok=true`，HEAD 为 v1.0.0 提交；完整 JSON 证据在 `tasks/GOAL.md` 底部证据清单（M10.3）与 `tasks/handoff.md`。
- 全量 `unittest` 42/42 通过；`tools/check_release.py` 全部通过；`/api/health` 返回 `1.0.0`。

## 边界

- 最终验收仅核对合成 #10 固定口径与工程状态，不构成审计意见/合规认证；系统永不签字；合成 #10 口径不变。
