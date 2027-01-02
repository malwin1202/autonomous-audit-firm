# ADR 0069 — v0.58.0：数据充分性动态更新——新数据集到达即消解 limitation，剩余缺口按重要性排序（GOAL M8.1）

## 决策

1. **动态重算**：`_build_sufficiency` 在每次 analytics 计算（含缓存指纹变化后的重算）都从当前上传的数据集重建结果，不再只增不减。每项检查只在相关数据集缺失或不一致时产生开放 limitation；一旦数据集到达且检查通过，该条从 `limitations` 消失并进入 `resolved`（带 `detail` 与相关 `datasets`）。`dynamics_note` 明确说明该行为。
2. **resolved 明细**：覆盖 Trial balance（上传且平衡）、General ledger / journal listing（GL 上传且 TB-GL tie-out 无差异时写明 `n accounts matched, 0 differences`）、Financial statements（全部勾稽通过）、Comparative period（有前期数据）、Supporting evidence（全部重大 FS 组均有映射证据）、Supporting datasets（有数据集且全部 Agree）、External confirmations（无差异/例外/未回函/未匹配）、Foreign exchange translation / Group consolidation（FX 齐全、抵销平衡）、Adjusting journals（全部平衡）、Management accounts（全部 Agree）、Materiality（已计算）；并且每一条已收到的 data request（PBC-Rxx）都会生成 `Data request PBC-Rxx` resolved 条目。缺失时对应 limitation 保持原有严重级别与文案（向后兼容计数）。
3. **剩余缺口按重要性排序**：`importance = severity 权重（Significant 300 / Moderate 200 / Minor 100）+ area 权重`（Trial balance 20、General ledger 18、Financial statements 16、Materiality 14、Required data 12、Supporting evidence 11、Supporting datasets 10、External confirmations 9、Group consolidation / Adjusting journals 8、FX 7、Management accounts 6、Comparative period 5、Data request 4，其他 3）。`limitations` 按 importance 降序（同分按 area/finding 字典序）排序，每条带 `importance` 与 `rank`（1..n）；输出 `top_gap`（第一项的 rank / severity / area / finding / importance）、`open_count`、`resolved_count`、`ranking_basis`。原有 `significant / moderate / minor`、`level` 与 `isa705_hint` 口径不变。
4. **接口与交付物**：`summary` 新增 `sufficiency_open / sufficiency_resolved / sufficiency_top_gap`；`Summary` sheet 新增两行（resolved / open 与 Top remaining data gap）；30 sheets 不变；UI 在 M9.1 统一展示 resolved 列表与排序后的缺口。
5. 版本：`0.58.0` / HTTP 头 `AAF/0.58`；`ENGINE_VERSION` 41 → 42；测试预期顺序随重要性排序更新一处（`Management accounts` importance 206 排在 `Comparative period` 205 之前，其余断言不变）。

## 验证

- `python -m unittest discover -s tests -t .` → **39/39 OK**。
- test_07 新增 M8.1 断言：
  - `Suff Dynamic Basic Ltd`（仅 TB）：开放含 `General ledger / journal listing` 与 `Comparative period`；resolved 含 `Trial balance` / `Financial statements` / `Materiality` / `Data request PBC-R01`；importance 降序、rank 连续、严重级别非降；`open_count == len(limitations)`、`resolved_count == len(resolved)`；`top_gap` 为 `General ledger / journal listing`（Moderate）；summary 3 键一致；`level=Limitations noted`、`moderate>=1`。
  - `Suff Dynamic With GL Ltd`（同 TB + 与 TB 一致且平衡的 GL）：`tie_out` matched 4 / diff 0；`General ledger / journal listing` 不再出现在开放项且进入 resolved，detail 含 `TB-GL tie-out agrees (4 accounts matched, 0 differences)` 与 `general_ledger`；`Data request PBC-R02` 进入 resolved；`resolved_count` 增大、`open_count` 与 `moderate` 下降；top_gap 变为 `Supporting evidence`（Moderate，证据仍缺失）；排序与 rank 仍成立；Summary sheet 两行精确匹配、30 sheets。
  - 空输入直接调用 `_build_sufficiency(None, None, ...)` → `top_gap=(Significant, Trial balance)`，rank 1。
- Live 重启冒烟：见 `tasks/handoff.md` v0.58.0 条目（live TB-only 对比 TB+GL，清理后 #10 固定口径）。

## 边界

- 充分性只是 shadow checklist 与 ISA 705 提示，不是 scope limitation 结论，不给审计意见，永不签字；`resolved` 表示该自动检查已通过，不等于获得充分适当审计证据；合成 #10 不变。
