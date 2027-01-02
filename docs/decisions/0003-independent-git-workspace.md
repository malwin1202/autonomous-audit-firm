# ADR 0003 — 独立 Git 工作区 `D:\Projects\autonomous-audit-firm`

- 日期：2026-12-29
- 状态：已采纳

## 背景

用户希望把整个「无人审计师事务所」项目拉出来放到独立文件夹 / Git 仓库，让多个 AI Agent（OpenCode、DSH 及其他）在同一项目上协作。原位置在 OneDrive 的 `Default Project\autonomous-audit-firm`，且项目此前没有 Git 历史。

## 决定

1. 新独立目录：**`D:\Projects\autonomous-audit-firm`**（D 盘 16.6 GB 可用，避免 OneDrive 同步 `.git` 与 `artifacts` 权限问题）；原 OneDrive 目录**冻结为备份**，不再开发。
2. 目录结构：
   - `AGENTS.md`（所有 Agent 共读规则）、`docs/`、`memory/`、`tasks/current.md`、`tasks/handoff.md`；
   - 代码保留 `app/`、`web/`、`tests/` 原名，不强制塞进 `src/`（避免破坏导入、MCP、测试与桌面启动脚本）；`scripts/` 为空的预留目录。
3. 多 Agent 协作三规则：
   - 同一文件同一时间只让一个 AI 改；
   - 并行任务开 Git 分支 / worktree，改完由另一方 review diff、由 OpenCode 跑测试后合并；
   - 每完成一块在 `tasks/handoff.md` 末尾追加一条交班记录（append-only）。
4. `.gitignore`：忽略 `data/audit_firm.db*`、`data/audit.db`、`data/.platform.pid`、`data/platform.log`、`artifacts/`、`__pycache__/` 等生成物；跟踪源码、测试、文档、配置与 `data/synthetic/` 23 个源文件。
5. 路径引用更新：`mcp.example.json`、`README.md`、仓库内与桌面 `启动审计平台.bat` / `停止审计平台.bat` 全部指向新目录。
6. Git 首次提交由本地配置 `user.name` / `user.email`（仓库级）完成；默认分支 `main`。

## 后果

- 新位置独立运行：`python audit_platform.py start` 启动的是 `D:\Projects\autonomous-audit-firm` 的 v0.3.0 服务与数据库（engagement #7）。
- 运行库与交付物不进 Git；新克隆后执行 `python run_pipeline.py --reset` 即可重建。
- DSH 等 Agent 只需打开同一目录并阅读 `AGENTS.md` → `tasks/current.md` → `tasks/handoff.md`；DSH 原生记忆若涉及项目决定，必须落到 `memory/` 或 `docs/`。
- 旧 OneDrive 副本与 `dsh_export/` 仅作历史备份，不参与构建。
