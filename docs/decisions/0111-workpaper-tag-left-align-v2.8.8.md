# ADR 0111 — v2.8.8：工作底稿标签文本左对齐

## 背景

界面中的工作底稿名称标签使用 `<button class="isa-tag tag-link">` / `<span class="isa-tag">` 渲染。`.isa-tag` 未显式设置 `text-align`，而浏览器对 `<button>` 的默认样式为 `text-align: center`；在 methodology 的 risk plan matrix、Planning / Completion checklists 等窄列中，长工作底稿名称换行后每行居中（第二行相对第一行缩进），视觉上不齐、也不利于扫读。

## 决定

- 在 `web/styles.css` 的 `.isa-tag` 基础规则中增加 `text-align: left;`。
- 由于 `.tag-link`、`.phase-wps .isa-tag`、`.gate-evidence .isa-tag`、`.wp-isa .isa-tag` 等都复用 `.isa-tag`，全部工作底稿/ISA/方法学标签（按钮与 span）统一为左对齐；换行后的每一行都从同一左边缘开始。
- 不改标签宽度、换行行为、颜色、间距或任何审计逻辑、API、数据与结构口径；仅样式层修正。

## 验证

- Playwright + Edge 打开本地工作台实测：
  - ISA Methodology 视图 39 个 `.isa-tag.tag-link` 全部 computed `text-align: left`；
  - Planning checklists 视图 103 个 `.isa-tag.tag-link` 全部 computed `text-align: left`；
  - 换行长工作底稿名（如 `NPIL - Understanding the business entity and its environment 2025`）截图确认每行左对齐。
- 全量 unittest **97/97** 通过；`check_release`、`final_acceptance`、Node UI 测试通过；`invariant_fuzz --cases 400` 0 失败；50,000 行 GL benchmark 通过。
- 版本 **2.8.8**（HTTP 头 `AAF/2.8`，`ENGINE_VERSION = 61` 不变）；固定结构口径不变：43 WP / 179 procedures / 412 FSLI / 16 supporting WPs / 26 artifacts / 135 evidence / 48 documents / 7 exceptions / aggregate USD 306,600。

## 顺带修正的测试脆弱断言

- `tests/test_audit_engine.py::test_02_overview_and_read_models` 原先把 planning checklist 的 `sampling_tools.mus.selected_count` 固定断言为 `20`；系统 seed 下 `sampled_count` 随 U1 在 18 与 19 之间变化（`selected_count` 为 19 或 20，概率约 13% 落 19），该断言会随机失败（v2.8.8 全量测试实际触发 19 != 20）。
- 改为动态不变量：`certainty_count == 1`、`sampled_count in (18, 19)`、`selected_count == certainty_count + sampled_count`、`selected_count <= 20`。仅测试断言，不改变引擎行为。

## 边界

- 纯显示层修正，不改变任何数据、底稿或结论，也不改变系统永不签字、不自动出具审计意见的边界。
- 许可与发布口径不变（BSL 1.1 源可用 + 商业授权）。
