# ADR 0103 — v2.8.0：底稿一致性、剩余缺口补齐与自动化验收

## 背景

v2.7.1 的缺口补齐完成后，进一步做了以下内部检查：

1. 底稿总体状态和程序结果之间存在不一致：部分 `Passed` 底稿包含 `Partial` 或 `Exception` 程序，部分结论与程序文字互相矛盾；
2. `audit_wording` 的自动收口可能把包含 exception / outlier / adjustment 的 clean 结果错误补成 `No exception noted.`，或给已经写明限制原因的 Partial 结果重复补 `Limitation noted.`；
3. 还有几项内容缺口：entity-level controls 单独评估、accounting policies consistency review、statutory records / company secretarial confirmation。

## 决定

1. **状态与结果一致性（`app/audit_wording.py`、`pipeline.py`、`isa.py`、`ifrs.py`）**
   - 扩充非 clean 信号（`exception`、`misstatement`、`outlier`、`CJE-/RJE-/AJE-`、`adjustment`、`not evidenced` 等），clean 结果命中这些信号时不再自动补 `No exception noted.`；
   - Partial 结果已有 limitation / partial / not provided / missing / no ... note 等信号时不再盲目追加 `Limitation noted.`；
   - 新增 `derive_overall_status`：原本 `Passed` 的底稿如含 `Exception` 程序转为 `Exception noted`，含 `Partial` / `Limitation` 程序转为 `Partial — limitation`；非 `Passed` 状态不自动改写；
   - 修正 P&D 披露步骤 clean 结果写成 `No presentation exceptions were identified.`，仅 partial 保留 “Presentation exceptions are carried ...”；
   - WP-06 physical count 程序按实际发现（FA-2025-004 无盘点记录）设为未通过；
   - 修正 WP-35/36/37/40/43 中自相矛盾的程序说明（例如缺失的 IAS 7 reconciliation、重复的 “Separate caption presented”、Current tax 的 tax reconciliation 表述），并同步相关结论收口。
2. **剩余内容缺口**
   - `supporting_workpapers.py` 的 Planning discussion and fraud scenarios 增加 `Entity-level controls assessment` 表（control environment / risk assessment / information system / control activities / monitoring）；
   - WP-23 增加 `Review accounting policies for consistency with IFRS and the draft financial statements` 程序；
   - WP-24 增加 `Inspect statutory records and consider the need for a company secretarial confirmation` 程序（manual confirmation limitation）；
   - Independence / File assembly supporting workpaper 摘要同步为当前内容（含 26 deliverables、partner rotation、release/RDIC/billing/annual report）。
3. **自动化验收**
   - `tests/test_real_workpaper_extensions.py` 新增 `test_consistency_disposition_and_status_rules`（该文件 24 tests）；
   - `tests/test_audit_engine.py` 增加：43 张底稿的状态/结论一致性断言、P&D 矛盾句断言、`Supporting_Workpapers.xlsx` 新增表内容断言、`Workpapers.xlsx` Procedures 表保留原列名并包含 WP-17 walkthrough / WP-27 ISA 720 / WP-23 policies / WP-24 statutory records 程序；
   - 全量 unittest 85/85。
4. **文档清理**
   - README / README.zh-CN / AGENTS / docs/product / docs/architecture / docs/audit-methodology 同步版本、测试数、ADR 范围、当前字段名与部门数字（如 README.zh-CN 的旧 61/61 改为 85/85，architecture 头部更新为 2027-01-01 / v2.8.0，real_analytics 行更新为 v2.8.0 / engine_version 61）；历史 ADR 与历史任务记录保持原样。
5. **固定口径不变**：43 WP / 179 programme procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA+ISQM / 61 IFRS；不引入任何外部品牌、编号或来源说明。
6. 版本升至 **2.8.0**（HTTP 头 `AAF/2.8`，`ENGINE_VERSION = 61`）。

## 边界

- 仅使用平台自己的结构、列名和英文措辞；不复制外部工作底稿的版式、措辞或编号。
- 底稿、测试与导出仍是合成演示 / shadow-review 支持，不是审计意见、不是合规认证，系统永不签字。
