# Review Ticket — ISA / IFRS report & disclosure quality

- **开单人**：DSH（只读审阅；本文件是唯一新增文件，未改任何代码或产物）
- **日期**：2026-12-29
- **基线**：`main` @ `91b2a77`（v0.6.0），`artifacts/engagement_10/`（2026-12-29 21:10 生成）
- **审阅对象**：`Audit_Report_Draft.docx`（含表格，已按 XML 全量解析）、`Financial_Statements.xlsx`、`docs/isa-mapping.md`、`README.md`，以及生成它们的代码
- **市场口径（用户 2026-12-29 明确）**：目标市场是**全球**。报告框架保持 **IFRS Accounting Standards（IASB 发布）** + **ISAs（IAASB）**。**不要**做马来西亚 MFRS / MYR 本地化；但代码里写死的英国法律环境同样必须去掉，改成法域中立 / 按 engagement 配置。

> **更正上一轮口头意见**：KAM 一节**不是**空的。上一轮解析 docx 时只取了正文段落、漏了表格；本轮重新解析 XML，`Audit_Report_Draft.docx` 里确有三行 KAM 表（Revenue recognition and cut-off / Existence and valuation of PPE additions / Completeness of related party disclosures），各自带 why + response（`app/docgen.py:669-674`）。该条**撤回**，不列入工单。

## 不能动的底线

- 不改数字：所有勾稽、汇总错报、重要性、审计调整金额已由审阅方独立重算通过。
- 保留所有 `DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION` 水印与边界声明，只加不减。
- 系统保持 English-only；不引入真实客户数据；不新增第三方依赖（标准库 + 现有依赖即可）。
- 完成后按惯例 `python run_pipeline.py --reset` 重建 engagement #10 产物并重启服务，再交回复核。

---

## P0 — 对外展示前必须修（partner 会当场抓住）

### P0-1 审计报告意见段自相矛盾，且没有 ISA 705 的范围限制结论
- **位置**：`app/reporting.py:108-115`（`basis_paragraph` 硬编码），`app/reporting.py:85-99`（`opinion_paragraph`）
- **现状原文**：`"We believe that the audit evidence we have obtained is sufficient and appropriate to provide a basis for our opinion, except for the payroll scope limitation described below."`
- **问题**：一句话里既说证据充分适当、又 except for 范围限制，逻辑上不成立；报告列了 payroll scope limitation，却从未说明它是 material / pervasive、应 qualified 还是 disclaimer（ISA 705）。opinion 只对错报 qualified，对范围限制没有结论。
- **改法**：
  1. 在 `draft_opinion` 构建时显式判定 scope limitation 的 materiality / pervasiveness（合成数据里 payroll occurrence 只涉及 USD 12,000 gross / 9,600 net，明显低于整体重要性 180,000；请按 ISA 705 给出明确判断并在工作底稿记录理由）。
  2. 若判定为不重大 → 删掉 except 从句，改为完整无保留的 basis 措辞；若判定为重大 → Opinion 段必须同时反映错报与范围限制（"except for the possible effects of…"），basis 段不得再无条件宣称 sufficient and appropriate。
  3. 把措辞做成由 scope-limitation 标志决定的确定性分支，不让两组互相矛盾的句子同时出现。
- **验收**：`Audit_Report_Draft.docx`、`Partner_Review_Pack.docx/.pdf` 中同一段落不再出现 "sufficient and appropriate … except for"；新增单测断言矛盾字符串永不共存，且两种分支各有用例。

### P0-2 Basis 段写成了审计调整分录清单，并引用内部编号与内部底稿名
- **位置**：`app/reporting.py:60-65`（把 `ex['proposed_adjustment']` 整段拼进 `basis_points`）、`app/reporting.py:70-83`（WP-22 全称被替换成 `NPIL - IFRS Accounting Standards compliance checklist 2026`）
- **现状样例**：
  - `CJE-01 — Revenue cut-off … Dr Revenue 180,000 / Cr Trade receivables 180,000 …`
  - `CJE-02 — Unsupported PPE addition … FA-2025-004 … Net profit effect USD 123,000.`
  - `… with 7 further disclosure or assessment enhancements identified in NPIL - IFRS Accounting Standards compliance checklist 2026.`
- **问题**：对外审计报告的 Basis for Qualified Opinion 应叙述导致非无保留意见的事项及其对财务报表的影响（ISA 705），不是列内部调整分录、发票号、资产编号、CJE/RJE 编号、底稿显示名。现在读起来是审计调整台账，不是报告。
- **改法**：在 `reporting.py` 为每条例外生成一段**叙述式**措辞（事实 + 金额 + 受影响项目 + 为何重要），Dr/Cr、分录号、底稿名留在 `Workpapers.xlsx` / `Partner_Review_Pack` 的内部章节。IFRS 段改为 "…with N further disclosure or assessment enhancements identified (see the IFRS compliance workpaper)."，不出现底稿显示名。
- **验收**：对 `Audit_Report_Draft.docx` 全文解压搜索：不含 `Dr `、`Cr `、`CJE-`、`RJE-`、`WP-`、`NPIL - `；每条 basis bullet 仍含金额与影响。

### P0-3 "Other Matters" 里放的是内部工作备注
- **位置**：`app/reporting.py:132-137`（`other_matters` 两条）
- **现状原文**：
  - `"…are referred to those charged with governance and should be considered in the internal control communication letter."`
  - `"If management records all proposed adjustments, the aggregate uncorrected misstatement would be reduced and the opinion assessment should be revised before any sign-off."`
- **问题**：ISA 706 的 Other Matter 段落是对使用者理解审计有重要意义的事项，不是给项目组/合伙人的待办提醒；而且映射表同时声称不需要 Other Matter 段落，自相矛盾。
- **改法**：从 `draft_opinion` 移除 `other_matters`（或置空并在 docgen 里无内容时不渲染该标题）；把这两句移到内部 reviewer notes / management letter / TCWG 沟通稿。
- **验收**：报告不再出现 "Other Matters" 标题；上述两句只出现在内部文档。

### P0-4 审计师责任段严重不足，不是 ISA 700 要求的责任描述
- **位置**：`app/reporting.py:138-145`（3 条 bullet）；`app/docgen.py:680-682`
- **问题**：现行三条只有"管理层编报/内控责任""审计师计划实施获取合理保证并发表意见""项目合伙人负责整体质量"。缺少 ISA 700 要求的审计师责任要素：合理保证与固有限制、职业怀疑、识别评估重大错报风险（含舞弊）、了解内部控制、评价会计政策与估计、持续经营相关责任、评价报表整体列报、与治理层沟通等。标题 "Responsibilities" 也应改为标准的 "Auditor's Responsibilities for the Audit of the Financial Statements"，并补上报告日期栏（不得早于董事会 2026-02-18 会议日期）。
- **改法**：重写责任段（管理层责任 + 审计师责任 + 合伙人责任），措辞按 ISA 700 标准段落。系统非人主体的边界声明保留在末尾 footnote，不要混在标准责任措辞里替代它。
- **验收**：责任段覆盖上述要素；`tests/` 增加关键字断言。

### P0-5 管理层草案财务报表被审计注记污染
- **位置**：`app/statements.py:249-308`（notes 定义），`app/exports.py:331-333`（Notes sheet 表头 `["Note","Title","Body","Audit annotation"]`）
- **现状原文**（管理层附注正文）：
  - Note 2（`statements.py:255-259`）：`"The audit team identified a cut-off exception within revenue that remains subject to adjustment."`
  - Note 4（`statements.py:267-270`）：`"…independent bank confirmation are held in the audit file."`
  - Note 5（`statements.py:271-274`）：`"…are stated net of expected credit losses; no loss allowance was recorded in the synthetic data."`（自身矛盾）
  - Note 7（`statements.py:277-280`）：`"Completeness is subject to audit adjustment for goods received near year-end."`
  - Note 12（`statements.py:301-304`）：`"…this is not a substitute for a legal confirmation."`
  - Note 13（`statements.py:305-307`）：`"…do not reflect the audit adjustments proposed in the Partner Review Pack…"`
  - Note 11 的 `audit_annotation` 列：`"Exception EX-07 — proposed disclosure addition…"`
- **问题**：这是**管理层编制的草案财务报表**，不应出现审计师发现、审计调整预告、底稿/复核包引用、合成数据元说明。审计师的发现应只在工作底稿 / 单独的 Audit Annotations 文件里。
- **改法**：
  1. 附注重写为纯管理层口径：只写会计政策、金额、事实，不含任何 audit / adjustment / workpaper / synthetic 字样；Note 1 可保留一句 demo 声明（放在首页 banner 即可，不放在每条附注里）。
  2. `exports.py` 的 FS Notes 去掉 `Audit annotation` 列；把 `audit_annotation` 移到 `Workpapers.xlsx` 或新增独立的 `Audit_Annotations.xlsx`（并在交付物索引登记）。
  3. 管理层草案仍保留**未调整**错报数字（如 RE 5,158,275、利润 1,258,275），不要改数。
- **验收**：`Financial_Statements.xlsx` 的 Notes 表中正则不命中 `audit|synthetic|workpaper|Partner Review Pack|subject to audit adjustment|not a substitute`（英文大小写不敏感；Note 1 的 demo 声明可白名单豁免）。

### P0-6 EX-07「关联方交易未披露」与 Note 11 已披露 USD 60,000 自相矛盾
- **位置**：`app/statements.py:295-300`（Note 11 正文已经写出 Aurora Holdings 60,000 管理费）；`app/ifrs.py:186-198`（IAS 24 exception 的 exception_refs / EX-07）
- **问题**：管理层草案附注自己已经披露了这笔交易，异常 EX-07 / CJE-05 / IAS 24 exception 却说"未披露"；对外文件互相对不上。
- **改法**：按"关联方登记册"与"管理层披露清单"两套数据建模——管理层草案 FS 的 Note 11 **只**写登记册中已进入披露清单的项目（KMP 薪酬 420,000），不披露那笔 60,000；EX-07 的"未披露"才成立。审计发现的 60,000 及其建议披露只进 audit annotation / 底稿 / 管理建议书。
- **验收**：FS Note 11 不含 "Aurora"/"60,000"；`Exceptions_Register.csv`、IFRS checklist 仍以 EX-07/IAS 24 标 exception；`Workpapers.xlsx` 的审计注记仍保留该发现。

---

## P1 — 应当修（决定能不能说"ISA-mapped / IFRS-mapped"）

### P1-1 "applied" 状态过度声明；"0 gaps" 措辞误导
- **位置**：`app/isa.py:191-520` ISA_CATALOG（每项 `"status": "applied"`）
- **过度的例子（行号 = 该 `"status"` 行）**：
  - `ISQM 1` :195、`ISQM 2` :203 — applied；但 EQCR 只是确定性 reviewer，不是第二人类合伙人，ISQM 2 的客观性/资格要求无从谈起
  - `ISA 210` :219 — applied；并无真实签署的 engagement letter（只是合成底稿里的一条记录）
  - `ISA 240` :243 — applied；无访谈、无取证
  - `ISA 260`/`265` :263/:271 — applied；只是 DRAFT，从未真正沟通
  - `ISA 315` :288 — applied；walkthroughs/IT 询问是 desk-based 模拟
  - `ISA 505` :349 — applied；确认函是合成数据行，无对外寄发/回函控制（正文自己 limitation 也这么写）
  - `ISA 510` :357 — applied；无可用的上年审计底稿（前一年数据只是比较数）
  - `ISA 570` :406 — applied；无现金流预测/敏感性分析
  - `ISA 580` :414 — applied；管理层声明是合成的、无真实签署
  - 其余如 `ISA 500` :333、`ISA 530` :373 等也请逐项复核
- **改法**：
  1. 把状态拆成两个维度：`mapping`（这号准则有无对应设计/底稿）与 `execution`（performed / simulated / considered / not performed）。页面与导出物只展示 execution 的诚实值。合成数据模拟的写 `simulated`；只做考虑/记录的写 `considered`；没有做的写 `not performed`。
  2. 汇总里的 `0 gaps` 改成 `0 unmapped`（或 "No applicable standard left unmapped"），不要用 compliance 语感。
  3. 每个导出方法论产物顶部保留边界声明："Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate."
  4. `partial` 保留给"部分程序做了"，但 limitation 要写清缺什么。
- **验收**：`GET /api/engagements/10/methodology` 与 `ISA_Compliance_Matrix.xlsx` 不再有 "applied" 字样表示模拟执行；新增 summary 字段（如 simulated / performed / considered / not_performed 计数）自洽；README 更新。

### P1-2 法律环境写死英国 → 改为全球 / 法域中立（不是改做 MFRS）
- **位置**：`app/isa.py:256-257`（ISA 250 performed：Companies Act 2006 (UK)、UK-adopted IFRS、VAT、PAYE、Bribery Act 2010、UK GDPR）、`:998-999`（理解被审计单位：regulatory environment 同上）、`:1067-1068`（结果：Companies Act 2006 annual accounts and filing）、`:1071`、`:1076`（PAYE 查询）
- **问题**：全球定位下，把英国法案与 UK-adopted IFRS 当成这家公司的法律环境是明显错位；而且 IFRS 框架写 "as issued by IASB"，这里又写 "UK-adopted"，不一致。
- **改法**：在 engagement 上加 `jurisdiction` 配置（默认 `International / IFRM — IFRS Accounting Standards as issued by IASB, ISA, IESBA Code`）。法律/税务/non-compliance 相关字段改为由 jurisdiction profile 提供；默认 profile 只描述国际层面（如 IFRS、ISA、IESBA、贿赂/反洗钱等适用范围由法域确定的说明），不得把任何单一国家的成文法当作被审计单位的法律环境。ISA 250 仍保持 partial，limitation 改为"scope of jurisdiction profile"。ISA 250 的 `status` 与 `performed` 中不再出现 UK 字样。**不要**引入 MFRS / MYR 或任何马来西亚本地化。
- **验收**：`grep -rn "Companies Act 2006\|UK GDPR\|Bribery Act 2010\|UK-adopted\|PAYE" app/` 无业务性命中（如需示例，只能放在明确标注的 portfolio fixture 且不进默认 engagement）；默认 engagement 的 ISA 250 / 理解被审计单位文本为法域中立。

### P1-3 IFRS 目录不完整
- **位置**：`app/ifrs.py:62-460`（IFRS_CATALOG，当前 35 项）
- **缺失**（已核对）：IFRS 8、IFRS 6、IFRS 14、IFRS 19、IAS 26、IAS 29，以及解释公告 IFRIC 1、IFRIC 12、IFRIC 23、SIC 25 等。IFRS 18 已列入但只标 not yet effective，未写生效日（2027-01-01，需同时说明比较期影响）。
- **改法**：补全现行有效的准则与解释公告；每项写 `status`（not_applicable 要带理由，如 IFRS 8 无公开交易权益工具、IAS 29 无恶性通胀、IFRS 6 无矿产资源、IFRS 19 不适用/不选择、IAS 26 无退休福利计划）与 `requirements`。对 IFRS 18 写明 effective 1 Jan 2027 及最早适用期间为 2027（2026 为比较期）。
- **验收**：新版 IFRS_CATALOG 含上述全部代码；UI / `IFRS_Compliance_Checklist.xlsx` 同步；summary 数字更新且与目录逐项 count 一致；测试覆盖。

### P1-4 草案财报：比较期缺失 + 附注披露缺口 → 按 IAS 1 处理
- **位置**：
  - 现金流量表只有 2025 一列：`app/statements.py:208-235`（只有 `current`），`app/exports.py:318-324`（表头 `["Line item", "USD"]`）
  - 权益变动表只有 2025 年度的期初→期末移动：`app/statements.py:238-246`；`app/exports.py:326-329`
  - 附注仅 13 条：`app/statements.py:249-308`
- **问题**：IAS 1 要求所有列报金额提供比较期信息（para 38、54），权益变动表须列报每个期间（para 106）；现在 CF 与 SOCIE 缺 2024 比较列。附注缺：重大会计政策（IAS 1.117）、重大判断与估计不确定性（IAS 1.122-125）、IAS 16.73 折旧方法/年限/残值、IAS 12.81 税负调节、IFRS 7.31-42 金融工具风险（信用风险、流动性/到期分析、账面价值类别）、IFRS 16.53/58 租赁披露、IAS 1.106 权益变动明细、IAS 1.16 遵循 IFRS 的声明与公允列报基础（现 Note 1 只有一句 basis of preparation）。映射表把 IAS 1 仅标 "partial — 缺重大政策附注" 明显低估了。
- **改法**：优先生成 2024 比较数：CF（需要 2024 年度的 CFO/投资/筹资或直接由 2024 比较资产负债表 + 已知 2024 利润/股利推得并披露不可直接推得的假设）与 SOCIE（2024 期初 5,000,000? 需用 2023 年末数 → 按已有 prior 数据；若数据不存在，则明确标为局限并在 IAS 1 判 exception）。若选择不补，就必须把 IAS 1 改判 exception 并在报告意见里反映，不能算 partial。附注按最低披露清单补齐（至少上述各项）。
- **验收**：`Financial_Statements.xlsx` 的 Cash Flows 表头含 2024 列且期末现金与其列报一致；Changes in Equity 含 2024 与 2025 两段；每题附注可回链底稿；`Articulation Checks` 仍全绿。

### P1-5 把 "partial" 与"合规"的语义改诚实
- **位置**：`app/ifrs.py:33-38`（outcome labels）、`:479-533`（summary 组装）；`docs/isa-mapping.md:51`、`README.md:34` 的 "5 compliant · 7 partial · 6 exception"
- **问题**：IFRS 下 required disclosure 缺失不是 "partial"，是未遵循（exception）。5 个 "compliant" 中也有需复核的（例如 IAS 8 标 compliant 但系统同时发现了 7 项会计差错/判断，需确认 IAS 8 的 compliant 指什么）。把强制要求的缺失叫 "enhancement required" 会惹怒 partner。
- **改法**：区分 `compliant` / `exception — mandatory requirement not met` / `enhancement — best-practice improvement`；对 7 个 partial 逐项判断每一处缺失是强制（→ exception）还是建议（→ enhancement），并写清依据。`README`/`docs` 同步新数字与新措辞。

### P1-6 对外文案去掉 "0 gaps" 等自夸兼误导表述
- **位置**：`README.md:33-34`、`:149`、`:160`、`:537`（多次 `0 gaps` 与自夸式深度表述）；`docs/isa-mapping.md:3-5`、`:51`
- **改法**：统一改为 `mapped` / `simulated` / `demonstrated` 口径；"0 gaps" → "0 unmapped"；自夸式级别表述改为中性描述（如 "ISA-referenced workpaper architecture"）。保留 `docs/isa-mapping.md:3` 的"不是合规认证"声明并在 Methodology 页面与导出物上同样显眼。

---

## P2 — 打磨

- `docs/isa-mapping.md:3` 仍写 `v0.5.0，engagement #10` → 更新版本号或删掉版本，只留最后核对日期。
- 日期格式：`app/reporting.py:89,96` 及 `app/docgen.py:660` 把 `2025-12-31` 直接插入 opinion/标题 → 输出 "31 December 2025"；签名区补 "Date of auditor's report" 占位。
- KAM 的 "How it was addressed" 列（`app/docgen.py:672-674`）显示的是底稿显示名 `NPIL - Revenue 2026` 等 → 建议只写程序描述，不写底稿名（与 P0-2 一致）。
- Basis 中 CJE-04（12,000）与 CJE-05（60,000）单项低于 performance materiality 却列入 qualified opinion 基础：补一句定性重要性说明，或只在汇总错报里呈现，避免被追问。
- Going Concern 一节（`app/reporting.py:128-131`）可保留但建议措辞贴近 ISA 570 的标准表达（无重大不确定性时并入标准报告，不必单列）。

---

## 交付时的自检清单（OpenCode 完成后逐条回复）

1. `python -m unittest discover -s tests -t .` 全绿（新增回归测试见各条）；`node --check web/*.js` 无错。
2. `python run_pipeline.py --reset` 重建 engagement #10；`artifacts/engagement_10/` 全部 20 个文件时间戳更新。
3. 解压 `Audit_Report_Draft.docx` 后 grep：无 `Dr ` / `Cr ` / `CJE-` / `RJE-` / `WP-` / `NPIL - `；无 `sufficient and appropriate … except for` 共存；无 `Other Matters`；责任段覆盖 P0-4 要素。
4. `Financial_Statements.xlsx`：Notes 无 `Audit annotation` 列、无审计注记字样；Note 11 不含 Aurora/60,000；Cash Flows 有 2024 列；Changes in Equity 含 2024。
5. `grep -rn "Companies Act 2006\|UK GDPR\|Bribery Act 2010\|UK-adopted\|PAYE" app/` 默认路径零命中。
6. `app/ifrs.py` 含补全的准则/解释公告代码与生效日；`app/isa.py` 状态词汇已换。
7. `README.md` / `docs/isa-mapping.md` 不再出现 `0 gaps` 等自夸表述。
8. 在 `tasks/handoff.md` 追加一条交班记录，写明改了哪些文件、测试数、产物重建结果；然后回复用户"可复核"。
