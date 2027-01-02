# ADR 0102 — v2.7.1：底稿缺口补齐（walkthrough、partner rotation、completion 检查与 ISA 720）

## 背景

平台的合成演示底稿已经覆盖 43 张主底稿与 16 张 supporting workpapers。对照常见审计工作底稿包进行缺口检查后，发现三类“内容缺口”（不是措辞或列名问题）：

1. `app/programme.py` 的 WP-17.2 声明 walkthrough 已在 WP-17 中记录，但 WP-17 底稿本身没有 walkthrough 程序与结果；
2. Independence supporting workpaper 已有独立性声明、非审计服务与收费记录，但没有 partner rotation / cooling-off（合伙人轮换与冷却期）记录；
3. 合成演示侧缺少 release、RDIC、billing、annual report / directors' report review 与 ISA 720 其他信息的记录。

本轮坚持使用平台自己的结构、列名与英文措辞，不引入外部品牌、参考编号或来源说明；只补内容缺口，不改变固定口径。

## 决定

1. `app/isa.py` 的 WP-17 增加一条程序：desk-based process walkthroughs and system notes（覆盖 order-to-cash、procure-to-pay、fixed assets、payroll、financial reporting），记录关键控制 C-01..C-20 并被带到 WP-12；明确 walkthrough 基于文件与询问，无现场观察。
2. `app/supporting_workpapers.py`：
   - Independence supporting workpaper 增加 `Partner rotation and cooling-off (synthetic)` 表：Engagement Partner 轮换/冷却期记录为 manual firm procedure limitation；Audit Manager 非签字合伙人，N/A 理由记录在案；
   - File assembly and retention supporting workpaper 增加 `Release, RDIC, billing and annual report review` 表：release 与 final lock 为待人类合伙人签核，RDIC 以管理层声明信为边界，billing 不模拟（费用表记录审计费 USD 85,000），annual report / directors' report 无独立文件→ISA 720 not applicable。
3. `app/isa.py` 的 WP-27 增加一条程序：`Annual report, directors' report and other information (ISA 720)`，明确合成演示无独立 annual report / directors' report，ISA 720 不适用。
4. `app/audit_wording.py` 中 Independence 与 File assembly 的收口措辞同步提到新增 limitation（仍使用我们自己的标准处置语）。
5. 固定口径不变：43 WP / 179 programme procedures / 16 supporting WPs / 26 artifacts / 135 evidence / 39 ISA+ISQM / 61 IFRS；WP-17 与 WP-27 底稿程序数量增加，但 programme 179 项不变；supporting 仍为 16 张（11 addressed / 0 partial / 5 exception）。
6. 版本升至 **2.7.1**（HTTP 头 `AAF/2.7`，`ENGINE_VERSION = 61`）；全量测试 84/84。

## 边界

- 只做内容补齐，不复制任何外部工作底稿的措辞、版式或编号。
- 底稿仍是合成演示与 shadow-review 支持，不是审计意见，不构成合规认证，系统永不签字。
