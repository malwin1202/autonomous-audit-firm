# ADR 0022 — 银行借款利息按实际未偿本金计息：年度本金还款日改为 2 January（v0.12.1）

- 日期：2026-12-30
- 状态：Accepted
- 触发：用户/复核者独立核实 v0.12.0（`7591300`）后发现银行利息口径问题——Note 10、确认函与 WP 写 2025 年银行利息 USD 114,900 = 7.66% × 1,500,000（每月 9,575 × 12），但同一材料写期初借款 1,800,000、2025-12-15 还 300,000、期末 1,500,000；即全年按年末余额计息，按未偿余额应为约 13.7 万（少计约 22,000）；2024（期初 2,100,000、期末 1,800,000、7.75% × 1,800,000 = 139,500）同样问题。

## 决定

采用复核者允许的第二种方式：**修改贷款条款时间线，使未偿本金与全年利息一致**，不保留"按年末余额计息"的公式：

- 年度本金还款日为每年 **2 January**：2024-01-02 偿还 USD 300,000（余额由 2,100,000 → 1,800,000）；2025-01-02 偿还 USD 300,000（余额由 1,800,000 → 1,500,000）。
- 因此 2025 年全年未偿本金为 USD 1,500,000：7.66% × 1,500,000 = **USD 114,900**，等于 12 个月 × USD 9,575；2024 年全年未偿本金为 USD 1,800,000：7.75% × 1,800,000 = **USD 139,500**，等于 12 个月 × USD 11,625。
- GL：`LOAN-REPAY-01` 日期由 2025-12-15 改为 **2025-01-02**（描述 "Term loan principal repayment (annual)"）；银行存款余额由 GL 自动派生，期末余额不变（2,285,000）。
- `app/statements.py` 新增硬校验：`bank_interest_current == _r(BANK_RATE_2025 * borrowings)` 且 `bank_interest_prior == _r(BANK_RATE_2024 * borrowings_prior)`，不一致即 `raise ValueError`——不再允许"凑"出利息。
- 同步文本：`app/statements.py` Note 10（写明 2 January 还款、未偿本金、每月 9,575 / 11,625）；`app/fsli.py` WP-35 / WP-40；`app/fsli_procedures.py`；`app/fsli_detailed.py`；`app/programme.py`；`app/supporting_workpapers.py`（lender confirmation evidence + External confirmations 表）；`app/synthetic.py`（GL 日期与 `lender_confirmation.txt`）；所有 `15 December 2025` / `15 Dec 2025` 引用清零。

## 不变（固定口径）

- 财务费用 USD 150,000 = 银行利息 114,900 + 租赁利息 35,100；PBT 1,301,675；profit 951,675；RE 4,851,675；ETR draft 21.8% / audited 26.9%；aggregate 306,600（净资产的 101,600 / 负债的 205,000）；15% 的利率敏感性 15,000（2024: 18,000）；cash 2,335,000；bank confirmation 2,285,000；lease liability 600,000；ROU 600,000 未确认（IFRS 16 exception）；PBC-20 scope limitation（EX-06 / RV-05）。
- 现金流表 "Repayment of bank borrowings" 仍为 −300,000（时间提前但总额不变），"Interest paid" 仍为 −150,000。

## 验证

- unittest 39/39 OK；live #10 reseed + restart：`/api/health` = 0.12.1；`/api/info` 26 工具；artifacts 26；documents 48；evidence 135（135/135）；supporting 16（11/0/5），evidence_records 47；aggregate 306,600；Notes 10 与 lender confirmation 日期一致；artifacts 无 `15 Dec 2025` / `4,338,000` / `2045` / CJK。
