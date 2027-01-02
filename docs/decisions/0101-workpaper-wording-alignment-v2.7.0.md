# ADR 0101 — v2.7.0：底稿结论与程序结果措辞统一

## 背景

复核指出，平台底稿的结论与程序结果写法不统一，且部分书面结论没有明确的审计处置语（disposition）。审计工作底稿的常见写法是在事实与依据之后，以受控措辞收口，例如：

- `No exception noted.`
- `Difference noted.`
- `Exception noted.`
- `Limitation noted.`
- `Exception noted; scope limitation noted.`
- `N/A — rationale required`（N/A 必须记录理由）

本轮只调整英文措辞规范，不新增自然语言分类规则，不改变任何程序结果、底稿状态、金额、数量、证据链接或审计判断。

## 决定

1. 新增 `app/audit_wording.py`，集中定义标准处置语与规范化函数：
   - `polish_result` / `polish_procedures`：规范化程序结果的处置语；非 clean 状态（Partial / Limitation / Exception / scope limitation / Difference）补充对应处置语；FSLI 明细测试中尚未给出结论的 clean 结果补充 `No exception noted.`；已有结论、风险/差异提示或结构化标签（如 WP-22 的 `[Compliant]`）不重复追加。
   - `polish_synthetic_conclusion`：43 张合成主底稿按 WP 编号使用明确的收口措辞；对含有限制、例外或人工决策边界的事项，收口同时指向对应限制或 WP-22 例外。
   - `polish_supporting_conclusion`：16 张 supporting workpapers 使用对应的收口措辞。
   - `polish_real_workpaper`：real-data shadow 专用 schedule 底稿统一追加处置语并规范化程序结果。
2. 统一单复数：应用内生成的 `No exceptions noted.` 统一为 `No exception noted.`（保留句首大写），不改写审计准则原文或报告意见段措辞。
3. 接入位置：
   - `pipeline._save_workpaper`、`isa._save_workpaper`、`ifrs._save_workpaper` 在写入 SQLite 前规范化程序结果与结论；
   - `supporting_workpapers._sw` 规范化 16 张 supporting workpapers 结论；
   - `real_analytics._build_workpapers` 在分配 RWP 编号前统一规范化 real-data 底稿。
4. 标准化 real-data 人工复核 limitation 与 N/A 措辞：
   - `Narrative notes/conclusion require manual review — no automated conclusion`
   - `Report opinion narrative requires manual review — no automated conclusion`
   - `Exceptions narrative requires manual review — no automated conclusion`
   - `N/A — rationale required`
5. 保持合成演示固定口径不变：43 WP / 179 programme procedures / 16 supporting workpapers / 26 artifacts / 135 evidence / 39 ISA+ISQM / 61 IFRS；不改变任何状态或数量；`web/` 零改动。
6. 版本升至 **2.7.0**（HTTP 头 `AAF/2.7`，`ENGINE_VERSION = 61`）；全量测试 84/84。

## 边界

- 措辞规范化只作用于合成演示底稿、supporting workpapers 与 real-data shadow schedule 底稿的展示/导出文本；不构成审计意见，系统永不签字。
- 不改变 ISA 700/705 报告草案的法定措辞（包括 `free from material misstatement` 等原文），不新增或修改自然语言分类器。
- 仅使用中性英文原创措辞；不引入任何外部品牌、参考编号或外部来源说明。
