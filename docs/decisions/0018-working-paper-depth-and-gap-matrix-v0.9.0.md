# ADR 0018：逐项 gap 盘点与 FSLI 底稿 detailed work 深度升级（v0.9.0）

- 日期：2026-12-29
- 状态：已采纳
- 相关：`app/fsli_detailed.py`、`app/pipeline.py`、`app/exports.py`、`web/app.js`、`tests/test_audit_engine.py`

## 背景

v0.8.0 只完成了方法学清单层的升级，working paper 的 detailed work 深度仍不足；用户要求逐项盘点缺口并补齐：把 21 张 FSLI 底稿的 P&D work steps 与 detailed tests 做到完整可复核；索引沿用平台标准的 `WP-xx` 与标准文件命名。

因此本轮先做逐目录/逐文件盘点，再把最核心的 working paper detailed work 深度补上；其余缺口如实列为 backlog，不把未实现写成已完成。

## 决定

1. 新增中文内部方法学覆盖记录（逐领域列出已补与未补 P0/P1/P2）：
   - 按公开准则与通用审计实践把工作底稿要素映射到 Quality Management / Acceptance / EQCR 清单、WP 与工作流，标出 partial / 缺失。
   - 按工作底稿领域逐项映射，区分 Covered / Partial / Missing / N/A（合成客户事实模式不适用项列为 N/A）。
   - 底稿与清单编号统一采用平台标准文件命名 + WP-xx。
2. 新增 `app/fsli_detailed.py`，为 21 张 FSLI 底稿各补充：
   - **5 项 P&D work steps**（列出 listing 并 agree GL/TB；期初余额 agree prior year；取得披露信息与草稿报表核对；询问质押/限制/担保/关联方；记录 work-done legend C/GL/TB/OB/FS/R 并给出 P&D 结论）。
   - **4–7 项 additional detailed tests**（按各领域通用审计程序主题：账龄、ECL/信用风险、存货 compilation/roll-forward/unit cost/NRV/consignment、PPE 实物盘点/授权/维修/使用寿命/折旧/处置/重估/承诺/恢复、无形资产权属/摊销/估值/敏感性、借款 facilities/covenants/security/确认/到期/利率敏感、租赁识别/负债滚动/ROU/折现率/到期、股东权益/股利/留存收益滚动、所得税重算/ETR/递延税暂时性差异、预付款摊销/可回收性等）。
   - 每步新增 `phase`（P&D / Detailed test）与 `assertion` 字段；通过 `pipeline._save_workpaper` 的 `fsli_detailed.merge(ref, procedures)` 合并（顺序：P&D → 原有 detailed work → additional detailed tests）。
   - 数量：新增 226 步；FSLI detailed work 183 → **411 步**；每张 FSLI 17–22 步。
3. 展示与导出：
   - UI 抽屉 detailed work 表在程序名下方显示 phase 标签与 assertion。
   - `Workpapers.xlsx` 的 Procedures 工作表新增 Phase 与 Assertion 两列。
4. 测试：`test_22` 断言每张 FSLI ≥17 步、≥5 个 P&D、含 Detailed test、跨步有 assertion、总数 411；全量测试仍 39 项。
5. 版本 **0.9.0** / HTTP 头 **AAF/0.9**。
6. 保持既有口径与设计不变：43 张底稿 / 21 张 FSLI / 179 项程序 / 7 项异常 / 汇总错报 306,600 / 2025/2024 比较列 / 报告与披露措辞 / 永不签字 / English-only / no-CJK。

## 诚实边界与未完成 backlog（写入覆盖矩阵 §6.2）

- **P0**：确定性抽样/MUS/随机选样工具；ITGC 工作底稿；会计估计工作底稿；时间预算/排期；独立 Planning/Completion workpapers（独立性声明、非审计服务、planning discussion/fraud scenario、EQCR planning/completion、consultation log、file assembly/re-open、going-concern 预测/敏感性、final analytical review、cash flow workings）。
- **P1**：补合成证据文件以关闭 limitation：租赁合同/IBR 计算、无形资产购买协议/估值模型/敏感性、税务申报/评税通知、供应商/借款人确认、库存盘点/NRV 明细、薪资总账（PBC-20）、审计/非审计费用明细、prepayment 发票/摊销表；关联方 checklist/余额交易/确认底稿（A3）。
- **P2 / N/A**：法域特定法定审计、附加行业专题及本地化事项列为后续范围，不在本期实现并标为 N/A。

## 验证

- `python -m unittest discover -s tests -t .` → 39/39 OK；
- `ast.parse` 全部 `.py`；`node --check web/app.js web/home.js`；
- live #10 reseed + restart，`/api/health` = 0.9.0；drawer/browser smoke；artifacts 重新生成并扫描（无 CJK/BOM/WP-EX token）；
- 详见 `tasks/handoff.md` 最新条目。
