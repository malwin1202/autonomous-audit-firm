# ADR 0113 — v2.8.10：公开文档脱敏清理

## 背景

用户指出，之前在对话中提到的个人审阅对象/宣传对比表述只是聊天语境，不需要写进公开仓库或文档。仓库的 `memory/`、`tasks/` 与历史 ADR 中仍残留了相关表述，公开可见。

## 决定

- 从公开仓库文档中移除该类个人动机与宣传对比用语，改为中性描述：
  - `memory/user-preferences.md`（产品标准条目）
  - `tasks/current.md`、`tasks/handoff.md`、`tasks/review_ticket_2026-12-29_isa_ifrs.md`
  - `docs/decisions/0004-v0.4.0-isa-first-auditor-workspace.md`
  - `docs/decisions/0006-v0.5.0-audit-programme-workflow-quality-gates.md`
  - `docs/decisions/0014-report-disclosure-quality-isa-ifrs-semantics-v0.7.0.md`
  - `docs/decisions/0021-round4-fixes-v0.12.0.md`
- 保留原有技术内容、版本号与历史事实，只调整措辞；不改变任何代码、API、数据、许可条款、版权声明或测试断言。
- 版本 **2.8.10**（HTTP 头 `AAF/2.8`，`ENGINE_VERSION = 61` 不变）；README/README.zh/AGENTS/产品/架构/facts/decisions/tasks 同步；HF 静态演示同步 2.8.10。

## 验证

- 仓库全文检索无该类表述残留。
- 全量 unittest **97/97**；`check_release`、`final_acceptance`、Node UI、`invariant_fuzz --cases 400`、50k GL benchmark 通过。
- 固定结构口径不变：43 WP / 179 procedures / 412 FSLI / 16 supporting WPs / 26 artifacts / 135 evidence / 48 documents / 7 exceptions / aggregate USD 306,600。
