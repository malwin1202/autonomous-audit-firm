# 复核意见 · 第二轮 — v0.7.0 残余口径问题（ISA / IFRS）

- 审阅对象：`HEAD b9d43e7`（docs ADR 0014 措辞）+ `e4cf94b`（v0.7.0）。DSH 只读复核，未改任何代码、未重跑 pipeline。
- 结论：上轮工单的 P0/P1 **大部分确认关闭**；剩下的是口径自洽问题——数字本身没错，但同一件事在「报告正文 / 登记表 / ISA 矩阵 / IFRS 清单」里说法不一致。这类问题在 LinkedIn 上被 Big-4 背景的人逐句读时最容易被抓。
- 优先级：**P1-1 / P1-2 必须修**（报告正文自相矛盾）；P1-3 是清单分类的判断问题；P2 为措辞校准，可一并做。

## 一、已确认关闭（不用再动）

- 测试 38/38 OK；live `/api/health` 返回 `0.7.0`；`artifacts/engagement_10` 21 个文件全部在 22:28:30–32 重新生成；工作树干净。
- 审计报告全文扫描：无 `Dr` / `Cr` / `CJE-` / `RJE-` / `WP-` / `NPIL -`；无 `sufficient and appropriate … except for`；无 UK Companies Act / FRC 字样（`app/` 全目录 grep 也只有 ISA 700 标准措辞里小写 "other matters" 与 KAM 标签）；KAM 三行表在位；`Other Matters` 标题已删。
- 财务报表工作簿：8 个 sheet，2025/2024 两列可比，2024 现金流量表与权益变动表已补，Note 19 明示推导假设；Notes 19 条为纯管理层附注，审计发现全部移到独立的 `Audit_Annotations.xlsx`。
- IFRS 清单 61 项全部有状态（8 compliant / 9 exception / 1 enhancement / 42 N/A / 1 not yet effective / 0 unmapped），报告 IFRS 段列出的 9 个 exception 标准与清单一致。
- Exceptions 口径：`docs/decisions/0012` 已写明 306,600 = 180,000 + 123,000 + 3,600，且 CJE-04 幽灵员工按「未量化、待 payroll ledger」保留——设计本身是清楚的。下面 P1 的问题在于**报告正文没有按这个设计写**。

## 二、P1 — 报告正文与工作底稿/清单不自洽（必须修）

### P1-1　Basis 段落描述的错报加起来只有 303,000，但汇总写 306,600；被漏掉的 CJE-03 同时又被标成 "Clearly trivial"

证据：

- `app/reporting.py:220-225` 决定哪些例外进 Basis 叙述：`amount >= performance` 或类型属于 `(undisclosed_related_party, ghost_employee)`。CJE-03（折旧少提 USD 3,600）两条都不满足 → 被过滤掉，报告 Basis 里**完全没有它的段落**。
- 但 `app/reporting.py:182` 的 `known_profit = aggregate["profit_overstatement"]` 来自 reviewer 汇总，`Exceptions_Register.csv` 的 CJE-03 `profit_overstatement = 3600`，合计 180,000 + 123,000 + 3,600 = **306,600**。报告 Opinion 写的是 "except for the effects of the matters **described in** the Basis for Qualified Opinion"——Basis 里描述的已知利润高估只有 180,000 + 123,000 = **303,000**（第 3 条 payroll 是反方向，第 4 条 related-party 对利润无影响）。读报告的人拿计算器一加就对不上。
- 同一个 CJE-03 在 `Exceptions_Register.csv` 的 classification 是 **"Clearly trivial"**（阈值 9,000）。ISA 450 para 5 要求累计的是「除明显微不足道以外的」错报；把明确归类为 clearly trivial 的项目计入 "Aggregate uncorrected misstatements"，与自己的分类矛盾。ISA 矩阵 ISA 450 行也写 "7 misstatements aggregated … profit overstatement USD 306,600"。

建议修法（二选一，选完把全仓库口径统一）：

- **方案 A（推荐，数字不动）**：CJE-03 保留在汇总里（306,600 不变），但把它的 classification 从 "Clearly trivial" 改为 e.g. "Below performance materiality — accumulated"（并在 ADR/WP-19 说明为何不按 clearly trivial 处理：例如它与其他错报同属 PPE/折旧领域，合并考虑），同时把 `reporting.py:220-225` 的过滤条件放宽到能纳入 CJE-03；再修 `reporting.py:82-85` 的叙述方向（见下）。
- **方案 B（数字变小）**：维持 CJE-03 为 clearly trivial 并从汇总中剔除 → profit overstatement 变成 **303,000**；随之要改 reviewer aggregate、net assets / liabilities understated 两个数、WP-19、WP-39 retained earnings、ISA 450 行、README:47/232/235/306/340、AGENTS.md:131、memory/facts.md:36/94、docs/audit-methodology.md:45/47/127/154、ADR 0012/0014。改动面大，除非你认为分类比数字稳定更重要，否则选 A。

同一函数的 dormant 分支还有方向写反的（当前没被渲染，但阈值一变就会冒出来，且单测没覆盖）：

- `app/reporting.py:76-78` duplicate_payment："…understates cash and **overstates** trade payables" → RJE-01 登记表是 liability **understated** 120,000，应为 "understates trade payables"。
- `app/reporting.py:82-85` depreciation_miscalculation："Depreciation expense is understated and accumulated depreciation is **overstated** by USD …" → CJE-03 是 Dr Depreciation expense / Cr Accumulated depreciation，累计折旧应是 **understated**。

建议给每条 narrative 分支加方向断言单测。

### P1-2　幽灵员工（CJE-04 / EX-06）在报告 Basis 里被写成「已确认的虚增费用」，但汇总表和 ISA 705 都把它当「未量化、证据不足、非重大」的范围受限处理

证据：

- `app/reporting.py:68-70` 硬编码：`"Operating expenses are overstated by USD 12,000 (USD 9,600 net of payroll taxes) because a payroll payment was recorded for an employee who does not exist in the human resources master file."` —— 这是把一项 **possible misstatement** 说成了既定事实，而且给了量化金额。
- 但 `Exceptions_Register.csv` CJE-04：`profit_overstatement = 0`；proposed 列写 "… **No GL adjustment recorded pending payroll ledger evidence**"；disclosure 列写 "potential gross USD 12,000 / net USD 9,600; GL payroll journal not provided"。
- `app/reporting.py:188-217` 把它当 scope limitation：`scope_conclusion` 写 "Not material and not pervasive: **the possible misstatement** is limited to payroll occurrence of USD 12,000 gross (USD 9,600 net)… No modification to the opinion is made for scope under ISA 705"；ISA 矩阵的 ISA 705 行也是同一口径（"payroll scope limitation … assessed as not material and not pervasive, so no modification is made for scope"）。
- 汇总 306,600 没有扣掉这笔（如果它真是已确认错报，费用高估 12,000 → 利润低估，考虑税后应为 −9,600，汇总是 297,000 而不是 306,600）。`docs/decisions/0012` 也明确说 CJE-04 是 "kept unquantified pending the payroll ledger"。
- 报告 Basis 末段还写 "…the related-party omission and **payroll matter are also qualitatively significant**"，等于把一个自己判为 not material、not pervasive 的范围受限事项写进了限定意见的理由。按 ISA 705，限定意见的 Basis 描述的是导致限定的事项（这里只有错报汇总超重要性）；不影响意见的非重大范围受限不必写进 Basis，只需按 ISA 260 与治理层沟通并记录在底稿。

建议修法（先定立场，再统一措辞）：

- **推荐：按你们在登记表/ISA 705 行里已经采用的立场——范围受限**。则：
  - `reporting.py:68-70` 改为「未能取得 payroll ledger journal（PBC-20 / RV-05）；HR master 中无该收款人记录，存在雇员福利费用可能高估 USD 12,000 毛 / 9,600 净的可能错报；金额低于整体重要性，非重大且不具广泛性，故不因此修改意见」。是否还放在 Basis for Qualified Opinion 里由你判断——若放，必须明确是 range/scope 性质、不是已确认错报，并且**不要**再进 "matters described in the Basis" 的量化叙述；若按 ISA 705 从 Basis 中移出，则 `reporting.py:226-232` 的总结句也要删掉 "payroll matter"。
  - 把 "已确认虚增" 的措辞在全仓库统一改成 "possible misstatement / pending payroll ledger"。已知出现位置：`app/ifrs.py:163-164`（IAS 19 的 how-addressed 与 conclusion）、`app/programme.py:467`、`app/reviewer.py:326-328`（open challenge，措辞本身还好）、`app/fsli.py`、`app/fsli_procedures.py`、`docs/isa-mapping.md:66`、`docs/audit-methodology.md`。工作底稿里可以保留 "indicator / proposed adjustment pending evidence"，但审计报告的表述必须与登记表和 WP-19 一致。
  - IAS 19 的 IFRS 状态连带要改：在「范围受限、非已确认错报」的立场下，IAS 19 没有可认定的强制要求被违反 → 不应继续是 `Exception — mandatory requirement not met`；较合理的是回到 compliant/considered 并附 limitation 说明（或按你们方法论里处理「未取得证据」的状态）。若 IAS 19 移出 exception：IFRS Summary 的 compliant 8→9、exception 9→8、in_scope 18 不变、conclusion 文本、报告 IFRS 段的标准清单（去掉 IAS 19）、`docs/decisions/0014:46`、`memory/facts.md`、ISA 矩阵 ISA 705 行与 IFRS 清单的交叉引用全部要同步。
- 备选：若你们认为现有证据（HR master 查无此人 + 银行账户 SG-9999 不在 master）已足够支持确认，那就把登记表改成 known misstatement（量化 profit 影响、纳入汇总 → 297,000），并重算所有下游数。但登记表现在明写 "pending payroll ledger evidence / no GL adjustment recorded"，与「已确认」不相容——不能两边都占。

### P1-3　IAS 1 被列为 "Exception — mandatory requirement not met"，但理由完全是其他准则的例外（双重计数）

证据：`app/ifrs.py:80-87`（IAS 1 行）`exception_refs = "—"`，`conclusion` = "Presentation requirements are substantially presented, but the draft financial statements as a whole do not present fairly in accordance with IFRS Accounting Standards (IAS 1.16) **because of the exceptions under other standards**. Exception — mandatory requirement not met." 报告 IFRS 段因此把 IAS 1 排在 exception 标准第一位，读起来像是一个额外的、独立的 IAS 1 违规，但清单给不出任何独立的要求或 ref。

建议：把 IAS 1 的结论重新定性为「其他准则例外的后果（consequential）」，并在 Summary 里把主要例外（primary exceptions）与后果性列报不当时的计数分开呈现；或者明确指向一条被违反的 IAS 1 要求并给出依据（目前写的是 IAS 1.16 fairly presentation，这本身也是由其他准则的例外推出来的）。无论选哪种，报告 IFRS 段、Summary 的 "9 standards carry exceptions — mandatory requirements not met"、`docs/audit-methodology.md:120`、`docs/decisions/0014:46`、memory 都要用同一套分类。

## 三、P2 — 措辞 / 指标校准（建议顺手做，不改数字）

1. **ISA 701 的 "Key requirements" 写错了一条**：`app/isa.py:442` 写 "Refer to the related workpapers"。ISA 701 para 14 要求的是描述该事项为何被视为关键审计事项、以及如何应对（并可在相关时索引财务报表附注披露）；**并没有要求提到工作底稿**，审计报告正文也不应在 KAM 里引用底稿（除非法律法规要求）。报告正文本身目前没引用底稿（正确），错的是矩阵。把这条改成 e.g. "Describe why the matter was of most significance and how it was addressed in the audit; refer to the related financial statement disclosures where relevant"。（`docs/isa-mapping.md` 若由它生成也会同步。）
2. **"Addressed rate (applicable standards) 100%" 会被误读**：`app/isa.py:1907-1920` 的 `addressed = performed + simulated + considered + partial`，所以 13 performed + 14 simulated + 1 considered + 5 partial 全部算作 addressed，得出 100%（实际 `executed_rate` = 13/33 ≈ 39%）。矩阵里已有分项，但 Summary 的 100% 单独看很像合规宣称。建议 Summary 把 "Addressed rate" 改名为 "Mapped / addressed (incl. simulated, partial & considered)"，或把 `executed_rate` 与 100% 并列放在同一行旁边；对外文案不要单独引用 100%。涉及 `app/exports.py:1205`、`app/service.py:486`、docs。
3. **ISA 540 的 honest limitation 与 IFRS 9 的例外口径打架**：`app/isa.py` ISA 540 行写 "No complex fair-value, impairment or **expected-credit-loss** estimates in the synthetic ledger."，但 IFRS 9 的 exception 正是「贸易应收 USD 4,200,000 未确认 ECL 损失准备、无 ECL 方法论」。建议改为 "Depreciation and lease/deferred-tax estimates were recalculated; no ECL allowance or ECL model is recorded or evidenced — see IFRS 9 exception"，并重新考虑 ISA 540 的 partial 结论措辞是否覆盖 ECL。
4. **related-party 段说它对 "the aggregate of uncorrected misstatements" 有影响**（`app/reporting.py:72-75`，总结句 `226-232`）：CJE-05 是披露遗漏，`profit_overstatement = 0`，对汇总金额没有影响，只有定性意义。删掉 "and its effect on the aggregate…"，只保留 "because of its qualitative significance"。
5. **ISA 510 / ISA 710 行把推导出来的 2024 比较数写得像有来源**：ISA 510 行 "…prior-year statement of financial position, P&L and comparative cash flow articulation checks passed (10/10)"、ISA 710 行 "Prior-year comparatives for … cash flow agreed to prior-year data"。但 FS Note 19 明说 2024 CF / 权益变动表是推导的显式假设。建议在这两行加上 "2024 comparative cash flow and equity movements are derived in Note 19 (no 2023 source records); articulation checks confirm internal consistency only"。 ISA 510 行 "Honest limitation" 已有 "prior-year audit workpapers are not available; comparatives agreed to synthetic prior-year data" —— 保留并补上推导说明。
6. **例外引用列不完整**：IFRS 9 行 `Exception refs = RJE-01`（那是重复付款，跟 ECL 无关；ECL 缺口没有 ref）；IFRS 15 行只挂 CJE-01，未挂「收入分解披露缺失」；IAS 2 只挂 RJE-02，未挂「成本公式披露缺失」；IAS 38 挂 "—"。建议在 Exception refs 列把「金额调整 ref（CJE/RJE）」与「无对应调整的披露缺口（disclosure gap）」分开标，或在 Conclusion 里说明。顺带：IFRS 7 标 Compliant 而 IFRS 9 说 ECL 损失准备未确认——IFRS 7 关于信用风险/损失准备的披露是否真能称 compliant，值得复核一次（若维持 compliant，请在 IFRS 7 行的 how-addressed 里写明理由）。
7. （可选）ISA 701 对非上市实体是自愿适用（仅上市公司强制）；矩阵写 performed 问题不大，但可在 honest limitation 里补一句 "voluntary KAM presentation for a non-listed synthetic entity"。

## 四、修完请交回

- 重跑并重新生成 `artifacts/engagement_10` 全部文件（含 docx + pdf），`Audit_Report_Draft` 的 Basis 与汇总、IFRS 清单/Summary、ISA 矩阵/Summary 必须相互可勾稽。
- 38 个测试全过（如改了 narrative 分支，补方向断言测试）。
- 全仓库扫一遍 `306,600` / `9 standards` / `IAS 19` / `ghost` / `overstated by USD 12,000` 等关键词（含 README、AGENTS.md、memory/facts.md、docs/audit-methodology.md、docs/isa-mapping.md、docs/decisions/0012、0014），保证只有一套口径；更新 ADR。
- 提交后回报：commit 号、改了哪些文件、每个 P1 选的是哪个方案、新的数字/计数、测试结果。
