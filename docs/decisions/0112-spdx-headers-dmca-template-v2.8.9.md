# ADR 0112 — v2.8.9：源码 SPDX/版权头与 DMCA 取证模板

## 背景

v2.8.8 后用户要求把两项防护补齐：

1. 仓库根目录已有 `LICENSE`（BSL 1.1）、`LICENSE-COMMERCIAL.md`、`NOTICE.md`、README/README.zh 许可声明，但 `app/`、`web/`、`tests/`、`tools/` 等源码文件本身没有逐文件 SPDX/版权头；被复制到其他仓库时缺少最直接的来源标识。
2. `docs/monitoring.md` 和工作流只覆盖监控与证据保存的一般原则，没有可直接填写的 DMCA 表格文本、合规通知/停止侵权函模板与完整取证清单。

## 决定

1. **源码 SPDX/版权头**
   - 为仓库内 61 个源码/前端/脚本/样式/HTML 文件添加：
     - Python：`# SPDX-License-Identifier: BUSL-1.1` / `# Copyright (c) 2027 Malwin T'ng Ming Wei`
     - JS：`// SPDX-...`；CSS：`/* SPDX-... */`；HTML：在 `<!DOCTYPE html>` 之后加注释；BAT：在 `@echo off` 之后加 `REM ...`
   - 带 shebang 的 `.github/scripts/copy_watch.py` 保持 shebang 首行，不破坏 Python 模块 docstring、`from __future__` 与脚本执行。
   - JSON、生成数据、交付物、`data/`、`artifacts/` 不添加；不改任何运行时逻辑。
   - 同步给 Hugging Face 静态演示源文件（`index.html` / `app.js` / `styles.css`）添加同样标识。

2. **DMCA / 取证模板**
   - 新增 `docs/dmca-evidence-takedown-template.md`：BSL 合规判断表、证据保存清单、GitHub DMCA 英文表单文本、合规通知/停止侵权英文模板、其他平台处理与案件记录表。
   - 明确：工作流报警只是线索，先人工核实；不得提交虚假 DMCA；合法非生产衍生版本不应被误投诉。
   - `docs/monitoring.md` 与 `README.md` 监控链接指向该模板。

3. **版本与验证**
   - 版本 **2.8.9**（HTTP 头 `AAF/2.8`，`ENGINE_VERSION = 61` 不变）；ADR 0112；README/AGENTS/产品/架构/facts/decisions/tasks 同步；HF 静态演示同步 2.8.9。
   - 验证：Python `compileall`、Node `--check` 全部通过；源码头扫描覆盖 61 个文件且无 BOM；全量 unittest **97/97**；`check_release`、`final_acceptance`、Node UI、`invariant_fuzz --cases 400`、50k GL benchmark 通过。
   - 固定结构口径不变：43 WP / 179 procedures / 412 FSLI / 16 supporting WPs / 26 artifacts / 135 evidence / 48 documents / 7 exceptions / aggregate USD 306,600。

## 边界

- SPDX 头是许可与来源标识，不替代法律维权；DMCA 模板不构成法律意见，实际投诉前需核实事实。
- 不改变 BSL 1.1 条款、版权年份、商业授权联系方式或数据/审计逻辑；系统永不签字、不自动出具审计意见。
