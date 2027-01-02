# ADR 0077 — v1.0.2：提交 DeepSeek review 前的自我复核修正

## 发现与修正

1. **固定宽度文本误吞保护（代码，`app/entry.py`）**：`.txt` 经 `_fixed_width_rows` 识别为列对齐表后，只有当 `_analyze_table` 分类为已识别数据集（dataset != `supporting`，如 trial_balance / general_ledger / management_accounts / bank_statement 等）才提升为结构化数据（role structured / format FIXED_WIDTH / `fixed_width_table`）；若只是通用的两空格列对齐文本（如会议纪要、报告段落），保持普通 evidence 文本，不写 `fixed_width_table`，避免证据文本被误转为 structured 而丢失 `text_excerpt` 文档事实/关键词映射。补充 test_07 断言：`Meeting_notes_2025.txt`（固定宽度外观但 dataset=supporting）→ role evidence / status Text extracted / 无 `fixed_width_table`。
2. **文档陈旧的测试/引擎计数**：AGENTS 快照与命令说明 39/39 → 42/42（并补线 3 处）；README 顶部快照 `engine_version 38, v0.54.1` → `engine_version 43, v1.0.1`；README 自动化测试 39 项 → 42 项；docs/architecture 修改后必做 39/39 → 42/42；README/AGENTS/docs 说明测试数量同步。
3. **任务记录模型归属与状态**：`tasks/current.md` 与 `tasks/handoff.md` 中误写的 “OpenCode（Kimi K3.2 Flash）” 改为 “OpenCode”；`tasks/current.md` 顶部加入最新状态提示（v1.0.1 → 本版后的 v1.0.2，47/47 MAXIMUM），旧 “进行中” 标题改为历史记录（v0.55.0 时点），不再被误读为仍在进行。
4. 复核范围：`git log`/逐项 commit 与 ADR 链接、README/AGENTS/docs/memory/tasks 同步、`tests` 42/42、`tools/check_release.py`、`tools/final_acceptance.py`、`node tools/test_real_ui.js`、live `/api/health`、合成 #10 固定口径与 26 个交付物、`app/` 与 `web/` 零 CJK、全部文本 UTF-8 无 BOM；本次修改不改变审计逻辑/合成 #10 口径。

## 版本与验证

- 版本 1.0.2（HTTP 头 `AAF/1.0`）；engine 43 不变；测试仍 42 项。
- `python -m unittest discover -s tests -t .` → 42/42 OK；`python tools/check_release.py` ok=true；`python tools/final_acceptance.py` 提交后 ok=true；live 重启 `/api/health=1.0.2`。

## 边界

- 仅自我复核修正（一处输入健壮性 + 文档同步）；不是审计意见、不签字；合成 #10 不变。
