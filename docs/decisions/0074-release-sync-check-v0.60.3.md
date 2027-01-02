# ADR 0074 — v0.60.3：发布同步审计与一致性检查脚本（GOAL M10.1 收尾）

## 决策

- 复核 v0.55.0–v0.60.2 每一项均有：版本号（`app/__init__.py` / `app/server.py` / `app/mcp_server.py` / `app/service.py` / `/api/health`）、独立 ADR（0066–0073）、README 版本条目、AGENTS 快照与逐项记录、docs/architecture 引擎/版本索引、memory/facts 与 memory/decisions、tasks/current 与 tasks/handoff、全量 unittest、live 重启冒烟与 commit 记录。
- 同步陈旧计数：README 质量行、AGENTS 说明、docs/architecture 测试数量、memory/facts 测试统计从 39 更新为 42。
- 新增只读检查脚本 `tools/check_release.py`：校验版本四处一致、HTTP 头 `AAF/<major.minor>`、`/api/health` 字面版本、AGENTS 快照版本、README 当前版本条目、GOAL 47 项检查表存在、memory/decisions 中 ADR 链接均存在、`app/` 与 `web/` 零 CJK、仓库文本 UTF-8 无 BOM、live `/api/health` 版本（若服务在运行）。
- 版本 0.60.3（HTTP 头 `AAF/0.60`）；engine 43 不变；测试 42 项不变。

## 验证

- `python -m unittest discover -s tests -t .` → 42/42 OK。
- `python tools/check_release.py` → ok=true（全部检查通过）。
- live 重启冒烟：`/api/health=0.60.3`；`/workspace`、`/real`、合成 #10 43 WP / 179 procedures / 26 artifacts / 135 evidence / 48 documents / aggregate 306,600 不变。

## 边界

- 检查脚本只读、不联网、不改文件；不是审计意见；合成 #10 不变；系统永不签字。
