# 设计稿：事务所首页 + 新建 engagement + 上传客户资料（v0.6.0 已实现 M1–M4）

- 日期：2026-12-29
- 状态：**已实现（v0.6.0，M1–M4 已接入主系统；见 ADR 0013）。** 当前 / = Clients & Engagements 首页、/workspace = Partner Command Center；4 步向导已真实上传/校验/commit 到本地 data/uploads/；真实上传数据仅登记/校验，不运行合成 pipeline（M5 仍未实现）。
- 范围：独立首页（Clients & Engagements）、4 步新建向导（Client & acceptance → Upload client data → Map & validate → Review & start）
- 实现说明：见 [ADR 0013](../decisions/0013-entry-homepage-upload-connected.md) 与 README §6.10
- 关联 ADR：[ADR 0004 — v0.4.0 ISA-first](../decisions/0004-v0.4.0-isa-first-auditor-workspace.md)、[ADR 0005 — 入口设计与真实客户数据边界（Proposed）](../decisions/0005-entry-homepage-real-client-data-boundary.md)
- **可视化预览（静态 HTML，可直接双击打开）**：`docs/design/entry-homepage-upload-preview.html` —— 5 个画面（Homepage / Step 1 / Step 2 / Step 3 / Step 4），与现有 Command Center 同一套天空蓝主题；或在浏览器打开 `http://127.0.0.1:8790/entry-homepage-upload-preview.html`（临时本地预览服务）。
- 用户原话依据：
  - 「然后为什么没有入口的，就是 upload client management accounts, supporting documents, accounting software package... 这些 should be 在这个 engagement 的外面，首页，upload，然后我们可以选 client engagement，才到这个页面，不是吗？」
  - 「（CSV/XLSX/ZIP）不止这些，还有 pdf，docx，甚至 ppt 也可以」

---

## 0. 边界声明（先读这一段）

1. **本稿是设计稿**：没有新增代码，没有新增接口，当前运行系统仍是 v0.4.0 的「仅合成数据」演示；首页与上传入口在实现前不存在。
2. **数据边界变化（仅针对本设计稿的未来入口）**：用户已明确选择「**允许真实客户数据（本地保密）**」。这取代 ADR 0001 中「仅合成数据」的限制**只适用于未来实现的新入口**；当前已实现的系统（engagement、pipeline、交付物）仍只接收合成数据 `Northstar Precision Industries Ltd`。
3. **本地保密**：真实客户文件只保存在本机 `D:\Projects\autonomous-audit-firm\data\`（Git 忽略目录）与浏览器到 `127.0.0.1:8765` 的回环连接中；**不上传云端、不调用任何外部 AI / OCR / 翻译服务、不联网、不发送遥测**。
4. **永不签字、不作正式报告**：入口只负责「客户 → 资料 → 校验 → 建 engagement」；系统永不自动签字（L4 人工合伙人门保留），产出仅为演示/辅助工作底稿，**不能作为正式审计报告、法定审计意见或合规认证**。
5. **诚实限制**：
   - 不做扫描件 OCR；无文本层的 PDF 仅登记为带 SHA-256 的证据文件，不提取文字。
   - 不执行宏（`.xlsm/.docm/.pptm` 一律拒绝或去宏并标记）；不渲染上传文件中的 HTML/脚本。
   - 默认不做静态加密（依赖本机账户、BitLocker 与目录权限）；单机单用户设计，无多用户权限系统。
   - 上传即表示用户确认有权处理该客户资料，并自行承担保密与留存责任。

---

## 1. 背景与问题

当前系统打开 `http://127.0.0.1:8765/` 直接进入 Partner Command Center；没有「事务所」层面的入口：

- 无法看到有哪些客户、哪些 engagement，也无法在多个 engagement 间切换；
- 新客户资料（management accounts、TB、GL、supporting documents、accounting software package 导出）没有上传位置；
- 「上传」是 engagement 的前置动作，却在概念上被放进了 engagement 内部。

本设计把信息架构改成三层：

```
事务所首页 (Clients & Engagements)
   ├─ 客户卡片 → engagement 列表 → 打开 Partner Command Center（现有 14 视图，不改）
   ├─ New engagement → 4 步向导 → 创建 engagement → 打开 Partner Command Center
   ├─ Load demo engagement（合成 Northstar）→ 直接打开现有 Command Center
   └─ Data request templates（PBC 模板下载）
```

- 现有 Partner Command Center 的 14 个视图、`/api/engagements/{id}/*` 读模型、22 张底稿、19 个交付物、21 个 MCP 工具保持不动。
- 首页与向导是新的最外层；`web/index.html` 未来可加 `#/home` 路由，或独立 `web/home.html`（实现阶段再定，见 §11）。

---

## 2. 目标 / 非目标

### 目标

| # | 目标 |
| --- | --- |
| G1 | 首页以客户与 engagement 为中心：能看、能搜、能选、能新建、能加载演示 |
| G2 | 新建向导 4 步完成，尽量少打字（模板、自动识别列名、拖入即可） |
| G3 | 支持上传 **CSV / XLSX / ZIP / PDF / DOCX / PPT(X) / TXT**（见 §5 格式表） |
| G4 | 每个上传文件登记：SHA-256、大小、类型、来源、时间、解析状态；证据可回溯（与现有 evidence 模型一致） |
| G5 | 结构化数据（TB/GL 等）在进入审计前做映射与校验；校验不过不能启动 |
| G6 | 明确、显眼、不可绕过的诚实边界：本地保密、真实数据许可、系统永不签字 |
| G7 | 为后续实现给出可直接照做的数据模型、接口、校验规则、验收测试与分期计划 |

### 非目标（本稿不做，实现阶段首版也不做）

- 不做 OCR、不做版式还原、不做 PDF 表格精确抽取（首版只取文本层）。
- 不做云存储、多用户登录、角色权限、审批流。
- 不接在线 LLM / 外部 API；现有 `websearch` 等与系统无关。
- 不让上传的真实数据自动生成审计意见；真实数据入口首版只到「登记 + 校验 + 建 engagement」，后续分析能力逐步开放。
- 不改现有照合/抽样/底稿算法（真实数据下这些算法的适用性需单独评估，见 §11 风险）。

---

## 3. 信息架构与导航

### 3.1 三层结构

| 层 | 页面 | 作用 |
| --- | --- | --- |
| L0 事务所 | **Home · Clients & Engagements** | 看全部客户与 engagement、新建、加载演示、模板下载 |
| L1 向导 | **New engagement**（4 步） | 客户与接受 → 上传资料 → 映射校验 → 复核启动 |
| L2 业务 | **Partner Command Center**（现有） | 现有 14 视图；顶部多一个 `← All engagements` 返回链接 |

### 3.2 首页布局（1440px 桌面，最小 1120px；窄屏单列）

```
┌────────────────────────────────────────────────────────────────────────────────────────────┐
│ [A] Autonomous Audit Firm   Assurance workspace          [Search…]   [Load demo]  [+ New engagement] │
├────────────────────────────────────────────────────────────────────────────────────────────┤
│  Clients & Engagements                                                  Local · Confidential    │
│  Your firm's engagements, client files and data requests.              ● Nothing leaves this computer │
│                                                                                                     │
│  ┌─ Demo data banner（仅在存在合成 engagement 时）───────────────────────────────────────────────┐  │
│  │ [DEMO] Northstar Precision Industries Ltd · FY2025 · synthetic data · 22 working papers       │  │
│  │                                                        [Open demo engagement →]                 │  │
│  └──────────────────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                                     │
│  Clients (2)          [All ▾] [Active] [Archived]          Sort: Last activity ▾     4 engagements │
│                                                                                                     │
│  ┌─ Client card ───────────────────────────────┐  ┌─ Client card ───────────────────────────────┐  │
│  │ Northstar Precision Industries Ltd  [DEMO]  │  │ Acme Manufacturing Ltd              [REAL]  │  │
│  │ Precision manufacturing · IFRS · USD        │  │ Manufacturing · IFRS · USD                  │  │
│  │ Engagements 1 · Latest FY2025               │  │ Engagements 1 · Latest FY2025               │  │
│  │ ┌─ Engagement row ─────────────────────┐    │  │ ┌─ Engagement row ─────────────────────┐    │  │
│  │ │ FY2025 · #10 Awaiting partner decision│    │  │ │ FY2025 · #12  In progress · Intake   │    │  │
│  │ │ 11/11 stages · 22 WPs · 19 files      │    │  │ │ 0/11 stages · 14 files · 5 mapped    │    │  │
│  │ │ Updated 2026-12-29    [Open →]        │    │  │ │ Updated 2026-12-29   [Open →] [•••]  │    │  │
│  │ └───────────────────────────────────────┘    │  │ └───────────────────────────────────────┘    │  │
│  └──────────────────────────────────────────────┘  └──────────────────────────────────────────────┘  │
│                                                                                                     │
│  ┌─ New client? ────────────────────────────────┐  ┌─ Data request templates ─────────────────────┐ │
│  │ No engagement yet for a client?               │  │ Download the PBC templates to send to the   │ │
│  │ Start with the 4-step new engagement wizard.  │  │ client: TB · GL · AR aging · PPE register ·  │ │
│  │                     [+ New engagement →]      │  │ Payroll · Related parties · Bank statements  │ │
│  └───────────────────────────────────────────────┘  │ [Download template pack (.xlsx)]            │ │
│                                                     └──────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────────────────────────────────────┘
```

设计要点：

- **顶部主按钮只有一个**：`+ New engagement`（主色 `#1f4f8f`，沿用现有天空蓝主题 `--bg #eaf4ff` / `--surface #ffffff` / 衬线标题）。
- **隐私徽标常驻顶栏右侧**：`Local · Confidential`，hover 提示 "Files stay on this computer. Nothing is uploaded to the cloud."
- **DEMO 横幅**仅当存在合成 engagement 时出现；`Open demo engagement →` 直接打开现有 `#10`（或最新合成 engagement）的 Partner Command Center，不经过向导。
- **客户卡片**：一个客户可展开多个 engagement（按年结倒序）；每个 engagement 行显示状态 pill、阶段完成数、底稿数、交付物数、更新时间、`Open →`。
- **`•••` 菜单**：`Rename` / `Archive engagement` / `Delete engagement and its files…`（删除必须二次确认并输入客户名确认；删除会清理 `data/uploads/<id>` 与 `artifacts/engagement_<id>`，写审计日志）。
- 空状态（首次打开、无任何客户）：一张大卡，三个动作 `+ New engagement`（主）、`Load demo engagement`、`Download PBC templates`，外加边界三行字。
- 搜索：客户名 / engagement 编号 / 年结；过滤：Active / Archived；排序：Last activity / Client name / Year end。
- 界面文案**英文**（与现有 Command Center 一致）；本稿中文仅作说明。

---

## 4. 新建 engagement 向导（4 步）

```
New engagement                                                         Step 2 of 4
① Client & acceptance ── ② Upload client data ── ③ Map & validate ── ④ Review & start
```

- 步骤条可点回已完成的步骤；未完成的步骤不能跳过（`Lightweight mode` 见 §6.5 例外）。
- 任意时刻 `Save draft`（仅本地）；草稿出现在首页的 `Drafts` 分组，可继续或丢弃。
- 每一步底部固定 `Back` / `Continue`；最后一步 `Create & open engagement`。

### 4.1 Step 1 — Client & acceptance

**目的**：确定客户、期间、准则与接受/独立性检查；明确数据许可。

| 字段 | 控件 | 默认 / 校验 |
| --- | --- | --- |
| Client name | 文本 | 必填，2–120 字符；已有同名客户时提示「Add to existing client」或改名 |
| Registration / tax ID (optional) | 文本 | 可空；仅本地展示 |
| Industry | 文本 + 建议 | 可空 |
| Year end | 日期 | 默认 2025-12-31；必须是月末？不强制，仅提示 |
| Framework | 下拉 | `IFRS Accounting Standards`（默认）/ `IFRS for SMEs`（灰置，v1 仅 IFRS） |
| Reporting currency | 下拉 | `USD` 默认；`EUR` / `GBP` / `CNY` 可选（仅记录展示，不做换算） |
| Engagement partner (human) | 文本 | 必填，默认取上次使用；仅作为 L4 门的人名记录，不是签名 |
| Engagement type | 单选 | `Annual audit (demonstration)` 默认 |
| Prior year comparative available? | 复选 | 影响 Step 3 是否要求上年 TB |

**Acceptance & independence（全部勾选才能 Continue）**

- [ ] I have the right to process this client's data on this computer.
- [ ] I understand this system is a demonstration workspace: it never signs and its output is not a statutory audit report.
- [ ] I have considered client acceptance, independence and conflicts (documented in the file, not verified by the system).

**数据边界选择（默认已选，不可静默关闭）**

- (•) **Local confidential — real client data allowed**：文件只存本机 `data/`，不上传云端、不调用外部服务。
- ( ) **Synthetic data only**：只用合成/演示资料（等同现有系统边界）。

底部灰字：`Files are processed on 127.0.0.1 only. No cloud, no external AI, no telemetry. The system never signs a report.`

### 4.2 Step 2 — Upload client data

**主交互**：整页大拖放区 + `Browse files` + `Browse folder`（可选）+ 文件清单。

```
┌──────────────────────────────────────────────────────────────────────────────┐
│  Upload client data                                                          │
│  Client: Acme Manufacturing Ltd · FY2025 · IFRS Accounting Standards        │
│                                                                              │
│  ┌─ Drop zone ────────────────────────────────────────────────────────────┐  │
│  │        ⇧  Drop files or folders here, or [Browse files…]              │  │
│  │  CSV · XLSX · ZIP · PDF · DOCX · PPTX · TXT        (max 50 MB per file)│  │
│  │  Structured data (CSV/XLSX/ZIP) drives the numbers; PDF/DOCX/PPTX are  │  │
│  │  registered as evidence documents and text is extracted for reading.   │  │
│  │  Macros are never executed. Legacy .xls/.doc/.ppt: save as new format. │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
│  14 files · 86.4 MB · 0 problems                     [Clear list] [Continue] │
│                                                                              │
│  ┌─ File row ─────────────────────────────────────────────────────────────┐  │
│  │ [XLSX] TB_FY2025.xlsx               4.2 MB  SHA-256 9f3a…c1e2  ● Ready  │  │
│  │        Sheet "TB" · 148 rows × 9 cols            [Details ▾]  [Remove]  │  │
│  ├────────────────────────────────────────────────────────────────────────┤  │
│  │ [PDF]  Board_minutes_Feb2026.pdf     0.4 MB  SHA-256 2b77…9aa0  ● Text  │  │
│  │        4 pages · text extracted (1,820 chars)        [Preview] [Remove] │  │
│  ├────────────────────────────────────────────────────────────────────────┤  │
│  │ [PPTX] Interim_board_review.pptx     1.1 MB  SHA-256 7c10…44fe  ● Text  │  │
│  │        8 slides · speaker notes included             [Preview] [Remove] │  │
│  ├────────────────────────────────────────────────────────────────────────┤  │
│  │ [ZIP]  accounting_package_export.zip 41.0 MB SHA-256 e5d2…08b1 ● Unpacked│  │
│  │        31 files unpacked → added below · [View contents]               │  │
│  ├────────────────────────────────────────────────────────────────────────┤  │
│  │ [PDF]  Scanned_contracts.pdf         12.0 MB SHA-256 1ad9…77c3 △ No text│  │
│  │        Registered as evidence only (scanned PDF — OCR not supported)   │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
│  ⓘ Duplicate check: 1 file already uploaded (same SHA-256) — skipped.       │
│  ⓘ You can add more files later from the engagement's Documents view.       │
└──────────────────────────────────────────────────────────────────────────────┘
```

**每文件状态**（英文 UI 标签固定）：

| 状态 | 含义 | 可 Continue？ |
| --- | --- | --- |
| `● Ready` | 结构化数据已解析，等待 Step 3 映射 | 是 |
| `● Unpacked` | ZIP 已安全解包，子文件逐条列出并各自登记 | 是 |
| `● Text extracted` | 证据文档已登记，文本层已抽取 | 是 |
| `△ Evidence only` | 扫描 PDF 无文本层 / 纯图片 PPTX → 登记为证据文件，不抽取文字 | 是 |
| `△ Unsupported` | 格式不支持（如 `.xls`、`.doc`、`.ppt`、`.msg` 等） | 是（但不入库，可移除；显示「Save as .xlsx/.docx/.pptx」） |
| `✕ Rejected` | 超限、加密文件、宏/可执行内容、解压越界 | 否（必须移除） |
| `● Macro stripped` | OOXML 含宏，已丢弃宏部件并记录标记；或按配置直接 `✕ Rejected`（默认：**拒绝**，见 §5） | 否（移除/转换后重传） |

**按钮**：`Details` 展开显示路径（仅文件名，不显示本机绝对路径）、MIME、页数/工作表数/行数、抽取字符数、SHA-256 全文、登记时间；`Preview` 只读展示抽取文本（纯文本转义，不渲染 HTML）。

**示例资料（学习用）**：空拖放区下方提供 `Use sample data package`（合成 Northstar 的 TB/GL/PDF/DOCX/PPTX/ZIP 示例）；点击后本 engagement 标记为 **SYNTHETIC**，不允许与真实文件混在同一 engagement（混合时提示并阻止）。

### 4.3 Step 3 — Map & validate

```
① Client & acceptance ── ② Upload client data ── ③ Map & validate ── ④ Review & start
```

**左列：数据集卡片（按上传内容自动出现）**

| 数据集 | 必需性 | 来源（结构化） | 说明 |
| --- | --- | --- | --- |
| Trial balance | 必需（非轻量模式） | CSV/XLSX | account code, account name, debit, credit（或 signed balance） |
| General ledger / journal | 可选（解锁 JE 分析） | CSV/XLSX | entry date, entry no, account, debit, credit, description, posted by, reference |
| AR aging / confirmations | 可选 | CSV/XLSX | customer, invoice, date, amount, aging bucket |
| PPE register | 可选 | CSV/XLSX | asset id, description, acquisition date, cost, useful life, accumulated depreciation, depreciation |
| Inventory count / listing | 可选 | CSV/XLSX | item, qty, unit cost, location |
| Payroll register | 可选 | CSV/XLSX | employee id, name, department, gross, net |
| Related party register | 可选 | CSV/XLSX | related party, relationship, transaction type, amount |
| Bank statements | 可选 | CSV/XLSX/PDF（证据） | 结构化才进入映射；PDF 仅证据 |
| Contracts, invoices, minutes, board packs | 证据 | PDF/DOCX/PPTX | 不映射，作为证据文件登记并抽取文本 |

**右列：映射面板（当前选中数据集）**

- `Auto-detect headers`：按别名词典识别（如 `Dr/Debit/借方`、`Cr/Credit/贷方`、`Acct/Account Code/科目编码`），显示识别置信度。
- 列映射控件：`Source column → Target field` 下拉；每列预览前 3 行；`Sample` 行数 10 行可翻页。
- 分隔符/编码（CSV）：自动探测 `, ; Tab` 与 UTF-8 / UTF-16 / GBK，可手动覆盖。
- `Download blank template`（每个数据集一个 `.xlsx` / `.csv`）与 `Download filled example`（合成示例）。
- **列映射档案**：`Save mapping profile as "Acme standard"`，同一客户下次自动套用。
- `Skip this dataset`：标记为 `Not used`，记录原因（审计日志留痕）。

**校验（每个数据集 + 全 engagement）**

| 检查 | 级别 | 规则 |
| --- | --- | --- |
| TB 借贷平衡 | Blocking | Σdebit − Σcredit = 0（tolerance 0.01）；或 signed 模式 Σbalance = 0 |
| TB 至少两行 | Blocking | 空表/只有表头 → Blocking |
| 科目到报表项目映射覆盖 | Blocking | 未映射科目不为空；允许映射到 `Other assets/liabilities` 但必须显式选择 |
| 金额可解析 | Blocking | 非数字、混合货币符号 → 标出具体行（前 50 条）；支持 `(1,234.00)`、`-`、千分位 |
| 日期在期间内 | Warning | GL/JE 日期晚于 year end → 可以保留（期后），计数并列出 |
| 重复凭证号 | Warning | GL 中 `(date, reference, amount)` 重复；只警告不阻断（可能合法） |
| TB ↔ GL 勾稽 | Warning | 对每个已映射科目：TB 余额 vs GL 汇总；差异 > 0.01 列出 |
| 上年比较数 | Warning | 若有上年 TB：本年 opening / 上年 closing 不一致时列出 |
| 币种一致 | Blocking | 混入非 reporting currency 且无汇率列 → Blocking |
| 文件已加密 / 需密码 | Blocking | 带密码的 XLSX/PDF/DOCX 无法解析 → 必须移除或提供无密码版 |
| 扩展名与内容不符 | Blocking | magic bytes 与扩展名不一致 → 拒绝（防伪装） |

**结果条**：`3 blocking · 5 warnings · 2 datasets mapped`；Blocking 未清零时 `Continue` 禁用，并给出「Fix」直达对应单元格/行或「Remove file」。Warning 可 `Acknowledge`（记录到审计日志）。

**ZIP / 文件包特别说明**：解包后的每个子文件等同于直接上传（独立 SHA-256、独立状态、独立映射）；ZIP 本身保留登记为容器记录。

### 4.4 Step 4 — Review & start

```
┌──────────────────────────────────────────────────────────────────────────────┐
│  Review & start                                                              │
│  ┌─ Engagement ────────────────────────────────────────────────────────────┐  │
│  │ Client      Acme Manufacturing Ltd                                      │  │
│  │ Period      1 Jan 2025 – 31 Dec 2025 · USD · IFRS Accounting Standards  │  │
│  │ Partner     Malwin T'ng Ming Wei (human — L4 gate)                                  │  │
│  │ Mode        Local confidential — real client data allowed               │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
│  ┌─ Files (14) ────────────────────────────────────────────────────────────┐  │
│  │ 9 structured files · 5 evidence documents · 86.4 MB · SHA-256 recorded  │  │
│  │ [XLSX] TB_FY2025.xlsx · [CSV] GL_FY2025.csv · [PDF] Board_minutes…      │  │
│  │ [DOCX] Accounting_policies.docx · [PPTX] Interim_board_review.pptx      │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
│  ┌─ Validation ────────────────────────────────────────────────────────────┐  │
│  │ ✓ 0 blocking   ✓ 5 warnings acknowledged                                │  │
│  │ Trial balance  mapped · balanced (Σ Dr = Σ Cr = 14,200,000.00)          │  │
│  │ General ledger mapped · 4,812 lines · ties to TB (0 difference)         │  │
│  │ PPE register   mapped · 24 assets                                       │  │
│  │ 3 datasets not used · 2 evidence documents without text layer (noted)   │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
│  ┌─ Before you start (all required) ───────────────────────────────────────┐  │
│  │ [ ] I understand the system never signs and this file is not a statutory│  │
│  │     audit report or a compliance certificate.                           │  │
│  │ [ ] I confirm I may store this client's data locally on this computer.  │  │
│  │ [ ] I understand files are stored unencrypted in data/ by default.      │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
│                                  [Back]   [Create & open engagement →]       │
└──────────────────────────────────────────────────────────────────────────────┘
```

- `Create & open engagement`：创建 engagement（状态 `seeded`，进度 0%）、写入日志（`engagement.created`、`documents.registered`、`datasets.mapped`、`validation.completed`）、跳转到现有 Partner Command Center（Overview），显示 toast：`Engagement #12 created. 14 files registered. Intake has not been run yet.`
- 不自动跑 pipeline：由用户在 Command Center 里点 `Run pipeline` 或逐阶段运行（保持现有 L4 与阶段顺序控制）。
- 若用户上传的是仅证据文档（无 TB）：需在 Step 3 显式选择 **Lightweight mode — evidence only**，则允许无 TB 启动，状态 `seeded`、标签 `Evidence only (no structured data)`；现有依赖数值的 pipeline 阶段对此类 engagement 不可用（见 §11）。

---

## 5. 上传格式与处理策略

### 5.1 格式总表

| 格式 | 扩展名 | 角色 | 解析方式 | 进入数据表？ | 限制（默认） |
| --- | --- | --- | --- | --- | --- |
| CSV | `.csv` `.tsv` `.txt`（分隔符探测为表格时） | 结构化驱动程序数据 | 标准库 `csv` + 编码探测（UTF-8/UTF-8-BOM/UTF-16/GBK） | 是（`dataset_rows`） | 50 MB / 200,000 行 |
| Excel | `.xlsx`（`.xlsm` 拒绝） | 结构化驱动程序数据 | 自写只读解析（`zipfile` + XML，见 `app/xlsx.py` 写侧的反向实现） | 是 | 50 MB / 20 个工作表 / 200,000 行；只读首 20 列×200k 单元格 |
| ZIP | `.zip` | 容器 | 标准库 `zipfile` 安全解包 → 子文件按各自类型处理 | 视子文件 | 压缩包 ≤ 50 MB；解包后 ≤ 200 MB；≤ 500 个条目；禁止嵌套 ZIP、绝对路径、`..`、符号链接、加密条目 |
| PDF | `.pdf` | 证据文档（+文本） | 自写最小文本层提取（解 `FlateDecode` 流、取 `Tj/TJ` 文本对象、标准字体编码；无文本层 → `Evidence only`） | 否（登记 `documents` + 证据定位 `page`） | 50 MB / 2,000 页；扫描件不 OCR |
| Word | `.docx`（`.docm` 拒绝） | 证据文档（+文本） | `python-docx` 读取段落 + 表格文本 | 否 | 50 MB；不渲染嵌入对象 |
| PowerPoint | `.pptx`（`.pptm` 拒绝） | 证据文档（+文本） | 自写只读 OOXML：`ppt/slides/slideN.xml` 的 `a:t` 文本 + `notesSlides` 备注 | 否 | 50 MB / 500 页 |
| Text | `.txt` `.md` | 证据文档（+文本） | UTF-8/UTF-16/GBK 解码 | 否 | 5 MB |
| 旧格式 | `.xls` `.doc` `.ppt` | 不支持 | 显示 `Unsupported — save as .xlsx / .docx / .pptx` | 否 | — |
| 其他 | 任意其他扩展名 | 拒绝 | `✕ Rejected — file type not allowed` | 否 | — |

### 5.2 安全与健壮性规则（对所有格式）

1. **不信任扩展名**：先读 magic bytes（`%PDF-`、`PK\x03\x04`、`D0 CF 11 E0`、文本嗅探）再判类型；不符 → 拒绝。
2. **宏与可执行内容**：`.xlsm/.docm/.pptm` 以及 ZIP 内的 `.exe/.dll/.js/.vbs/.ps1/.bat/.cmd/.scr/.msi/.jar` 与任何宏工程部件 → **整文件拒绝**（首版默认，不做去宏改造）；宏提示 "Macros are never executed. Remove macros and re-upload as .xlsx/.docx/.pptx."
3. **ZIP 安全**：拒绝加密条目；条目路径归一化后必须落在解包目录内；拒绝 `..`、绝对路径、盘符、符号链接/硬链接；解包总量与条目数上限；解包时逐个读取并校验实际大小（防 zip bomb）；嵌套 ZIP 不展开。
4. **OOXML 安全**：只读取 XML 文本节点，不解析外部实体（`defusedxml` 不引入；用 `xml.etree.ElementTree` 时禁止 DTD 的外部实体；首版对含 `<!DOCTYPE` 的部件直接拒读该文件）；解压总量上限；不写回、不执行。
5. **PDF 安全**：不执行 JS、不打开嵌入文件、不渲染；只解压文本流；流解压上限（如 200 MB）防解压炸弹；加密 PDF → 拒绝。
6. **存储**：原始文件写入 `data/uploads/engagement_<id>/<sha256>`（内容寻址，原名记录在 DB），同一内容只存一份；目录 Git 忽略；文件名只存 DB 并在 UI 转义。
7. **预览安全**：抽取文本只以 `textContent` / `esc()` 展示，绝不 `innerHTML` 注入；不提供 HTML 预览。
8. **本地绑定**：HTTP 只绑定 `127.0.0.1`；上传接口加 `Origin`/`Sec-Fetch-Site` 校验与简单 CSRF token；请求体上限（单文件 50 MB，整包 250 MB）与超时；先落临时文件再原子改名。
9. **不做**：不联网、不 DNS、不调用外部进程（除内置解析）、不做杀毒软件集成（诚实提示：上传前请自行用本机杀毒扫描）。

### 5.3 上限默认值（集中配置，可调）

| 项 | 默认 |
| --- | --- |
| 单文件 | 50 MB |
| 单次向导合计 | 250 MB（ZIP 以解包后计入） |
| 单 engagement 文件数 | 2,000 |
| ZIP 条目数 | 500 |
| ZIP 解包总量 | 200 MB |
| 文本抽取字符上限 / 文件 | 2,000,000 字符（超出截断并标记 `truncated`） |
| 单数据集行数 | 200,000 |

---

## 6. 数据边界、隐私与保留（真实客户数据）

### 6.1 边界变化（须由 ADR 0005 记录）

| 维度 | 现行（ADR 0001 / v0.4.0 实现） | 本设计稿（未来入口实现后） |
| --- | --- | --- |
| 数据 | 仅合成 `Northstar Precision Industries Ltd` | 合成**或**真实客户数据（用户自选；同一 engagement 不混用） |
| 网络 | 本机 `127.0.0.1:8765` | 不变：只本机回环、不出站、不调用外部 AI |
| 存储 | `data/synthetic/` + `data/audit_firm.db` | 新增 `data/uploads/engagement_<id>/`（内容寻址、Git 忽略） |
| 签名 | 系统永不签字 | 不变 |
| 报告 | 合成演示，不作正式报告 | 不变：演示/辅助底稿，不作正式审计报告或合规认证 |

### 6.2 给用户的承诺（必须在 UI 上可见）

1. **Local only**：文件只从浏览器传到本机 `127.0.0.1`，保存在本机磁盘；无云、无 CDN、无外部字体、无分析埋点。
2. **No external AI**：解析与校验全部为本地确定性代码；不调用在线模型。
3. **Never signs**：L4 人工合伙人门不变；系统不生成、不签发任何签名。
4. **Not an audit**：真实数据下的结果同样只是演示/工作底稿；正式审计需要持牌审计师按 ISA/IFRS 与当地法规独立执行。
5. **You own the data**：随时可 `Delete engagement and its files…`（清理上传文件、DB 行、artifacts、日志里保留删除记录但不再保留文件内容）。

### 6.3 诚实限制（同样要写进 UI 的 `Privacy & data` 抽屉）

- 文件在磁盘上**默认不加密**；请使用本机账户密码 + 磁盘加密（BitLocker）与目录权限。
- 系统是单机单用户，无登录与权限隔离；同一台电脑的其他账户若能访问该目录即可读到文件。
- 提供的是本机保密，不是合规认证（如 SOC 2 / ISO 27001 / GDPR 合规）；数据保留/删除由用户负责。
- 若使用云同步文件夹（OneDrive/Dropbox）存放 `data/`，文件会被同步到云端——安装路径应提示避免放在同步目录；本机默认 `D:\Projects\...` 不在 OneDrive 内。
- 备份与文件夹权限由用户管理。

### 6.4 混合规则

- 一个 engagement 一旦选择 `Local confidential`，不允许再 `Use sample data package`；反之合成 engagement 不允许上传真实文件（UI 明确提示建新 engagement）。
- 客户卡片右上角 `[DEMO]` / `[REAL]` 标签常驻；DEMO 客户不可改名为真实客户。

---

## 7. 数据模型草案（实现阶段再建迁移）

复用现有 `engagements`、`documents`、`dataset_rows`、`audit_log`，新增：

| 表 | 字段（要点） |
| --- | --- |
| `clients` | `id`, `name`, `name_norm` (unique), `registration_no`, `industry`, `data_mode` (`synthetic`/`real`), `created_at`, `updated_at`, `archived_at` |
| `engagements`（加列） | `client_id` → `clients.id`, `data_mode` (`synthetic`/`real`), `partner_name`, `upload_dir`（相对路径）；`client_name` 保留快照 |
| `engagement_drafts` | `id`, `client_json`, `acceptance_json`, `data_mode`, `mapping_json`, `created_at`, `updated_at`（仅本地） |
| `uploads` | `id`, `engagement_id`, `filename`, `stored_name` (=sha256), `sha256`, `size_bytes`, `mime`, `ext`, `role` (`structured`/`evidence`/`container`), `status`, `status_detail`, `source_zip_id`, `pages`/`rows`/`sheets`, `text_chars`, `truncated`, `flags_json`, `uploaded_at`；`UNIQUE(engagement_id, sha256)` 去重 |
| `upload_extracted` | `upload_id` (PK), `text`（截断后文本）, `pages_json`（每页/slide 文本与定位） |
| `dataset_mappings` | `id`, `engagement_id`, `dataset` (`tb`/`gl`/`ppe`/…), `upload_id`, `sheet_or_table`, `mapping_json`（源列 → 目标字段）, `options_json`, `status`, `updated_at` |
| `validation_runs` | `id`, `engagement_id`, `dataset`, `ran_at`, `summary_json`, `blocking` (int), `warnings` (int), `issues_json` |
| `mapping_profiles` | `id`, `client_id` (nullable), `name`, `dataset`, `mapping_json`, `created_at` |

`documents` 与 `evidence`：上传的证据文档登记进 `documents`（或由 `uploads` 视图统一呈现），证据定位格式扩展为 `upload:<upload_id> · page 3 / slide 5 / sheet TB!B14`；现有合成证据的定位格式保持不变。

---

## 8. 接口草案（仅提案，未实现）

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/api/home` | 首页聚合：clients、engagements、drafts、demo 标记、模板列表 |
| GET/POST | `/api/clients` | 列出 / 新建客户 |
| PATCH | `/api/clients/{id}` | 改名 / 归档 |
| POST | `/api/engagements` | 创建草稿（Step 1）；返回 `draft_id` |
| POST | `/api/engagements/drafts/{draft_id}/files` | 流式上传（`multipart/form-data` 或原始 `application/octet-stream` + 头 `X-Filename-B64`），返回单文件登记结果（sha256、状态、摘要） |
| DELETE | `/api/engagements/drafts/{draft_id}/files/{upload_id}` | 移除 |
| GET | `/api/engagements/drafts/{draft_id}/files/{upload_id}/text` | 只读抽取文本（分页） |
| GET/PUT | `/api/engagements/drafts/{draft_id}/mappings/{dataset}` | 读取 / 保存列映射 |
| POST | `/api/engagements/drafts/{draft_id}/validate` | 运行校验，返回 blocking/warnings |
| POST | `/api/engagements/drafts/{draft_id}/commit` | 创建正式 engagement（`seeded`），落库 + 写日志，返回新 id |
| DELETE | `/api/engagements/drafts/{draft_id}` | 丢弃草稿并清理临时文件 |
| GET | `/api/templates/{dataset}.xlsx` | 空白模板 |
| GET | `/api/templates/sample-pack.zip` | 合成示例包 |
| DELETE | `/api/engagements/{id}` | 删除 engagement 与全部上传/产物（需确认参数） |

- 所有读接口沿用 `no-store`；错误用现有 `{"error": ...}` 结构。
- MCP：新增只读 `client_list`、`home_summary`；**不**通过 MCP 暴露上传（避免工具侧无边界写文件）；删除/创建可用显式工具，但默认不加入首版。

---

## 9. 现有读取模型与前端改动面（实现阶段参考）

- `web/index.html` / `web/app.js`：新增首页骨架与向导模块（建议新文件 `web/home.js` + `web/home.css`，或并入 `app.js` 的独立 IIFE；实现时再定）。现有 `state.view` 机制不动。
- 路由：首页 `#/home`，向导 `#/new`，Command Center 保持 `#/engagement/<id>/<tab>` 或现有 hash 形式（实现前核对 `app.js` 现有路由）。
- 复用 `esc()`、`chip`、`status pill`、现有天空蓝主题 token；首页沿用衬线标题与天空蓝背景。
- 视觉：新组件只有拖放区、文件行、映射表、校验条；均使用现有颜色语义（绿=通过/就绪，琥珀=警告，红=阻断）。

---

## 10. 验收标准（实现阶段的测试清单）

**首页**

- [ ] 无客户时显示空状态与三个动作；有合成 engagement 时显示 DEMO 横幅且 `Open demo engagement` 打开现有 `#10`。
- [ ] 客户卡片显示 engagement 状态、阶段数、底稿数、交付物数；搜索、过滤、排序生效。
- [ ] 顶栏隐私徽标常驻；点击打开 `Privacy & data` 抽屉，文案与 §6 一致。

**向导**

- [ ] 未完成 Step 1 的接受/独立性勾选不能 Continue；必填项有错误提示。
- [ ] 拖入 CSV/XLSX/ZIP/PDF/DOCX/PPTX/TXT 分别进入 `Ready` / `Unpacked` / `Text extracted` / `Evidence only`；`.xls/.doc/.ppt` 显示 `Unsupported`；`.xlsm/.docm/.pptm` 与可执行文件显示 `Rejected`。
- [ ] 每个上传文件有 64 位 SHA-256；同内容重复上传被跳过并提示；ZIP 内文件逐个登记。
- [ ] 伪装扩展名（如改名的 exe）、`../` 路径 ZIP、zip bomb、加密文件被拒绝且不落盘到正式目录。
- [ ] TB 借贷不平 → Blocking；未映射科目 → Blocking；重复凭证 → Warning；TB↔GL 差异 → Warning；Blocking 未清零不能 Continue。
- [ ] 仅证据文档时只有显式选择 Lightweight mode 才能启动。
- [ ] 合成与真实数据不能混在同一 engagement。
- [ ] Step 4 三项确认全勾选才能创建；创建后状态 `seeded`、日志有 `engagement.created` 等条目、上传文件在 `data/uploads/engagement_<id>/`、Command Center 可看到 Documents/Uploads。
- [ ] 删除 engagement 会清理上传文件与 artifacts，并写审计日志。
- [ ] 全程无 console error、无横向溢出（1440 / 1280 / 1024）；键盘可完成上传与映射；所有服务端文本经 `esc()` 转义。

**边界与安全**

- [ ] 上传、校验、建 engagement 过程中没有任何出站网络请求（浏览器 DevTools Network 仅 `127.0.0.1`）。
- [ ] 统一响应带 `Cache-Control: no-store`、`X-Content-Type-Options: nosniff`。
- [ ] 大文件/超限请求返回 413/400 且有可读错误，不崩溃。

---

## 11. 分期实施计划与风险（提案）

| 阶段 | 内容 | 依赖 / 产出 |
| --- | --- | --- |
| M0（本稿） | 设计稿 + ADR 0005 Proposed | 用户确认 |
| M1 | 首页 + 客户/engagement 列表 + Demo 入口 + 模板下载（读模型 + 现有 DB 加 `clients`/`client_id` 列） | `GET /api/home`；现有 Command Center 可返回首页 |
| M2 | 向导 Step 1 + Step 4 + 草稿；CSV/XLSX 上传、SHA-256、TB/GL 映射与校验 | 新 `app/uploads.py`（安全解析）、`app/mapping.py`（列映射/校验） |
| M3 | ZIP 安全解包 + PDF/DOCX/PPTX 文本抽取（证据文档角色） | 只读提取器；`Evidence only` 状态 |
| M4 | 校验结果、稿纸化 UI、错误态、删除/保留、Privacy 抽屉、浏览器验证 | 前端 `home.js`、测试 |
| M5 | 真实数据与现有 pipeline 的适配评估（重要） | 见下 |

**关键风险（须在 M5 之前解决，不能假装已解决）**

1. **现有 pipeline 假设合成客户的科目表与数据集 schema**：真实 TB/GL 的科目名、科目数、期间、币种都可能不同；`app/statements.py`/`engine.py`/`pbc.py` 等硬编码了 Northstar 的测试数据和异常规则。真实数据下直接跑现有 pipeline 会产生错误或无意义的「异常」。→ M5 必须逐模块审计适配，或在过渡期对真实数据 engagement 仅开放 Documents/Uploads/Working Papers 空壳，明确标注 `Analytics not yet available for uploaded data`。
2. **XLSX 只读解析**（合并单元格、共享字符串、日期序列号、公式缓存值）与 PDF 文本层提取是新增解析面，需充分模糊测试与大小上限。
3. **PPTX/DOCX 文本抽取**只取文本，不做版式；用户预期管理。
4. **数据保护**：不做静态加密与访问控制是已知限制；如未来要多人使用，需要另立 ADR。
5. **真实数据版底稿/意见的合规风险**：系统永不签字；真实数据下所有输出必须带 `DEMO / WORKPAPER ONLY — NOT A STATUTORY AUDIT` 水印与边界声明。

---

## 12. 与现有系统的衔接（保持不变的部分）

- 现有 `Partner Command Center` 的 14 视图、`GET /api/engagements/{id}/*`、22 张底稿、19 个交付物、21 个 MCP 工具、`app/isa.py` / `app/ifrs.py` 合规层、Review Pack 第 17–19 节、L4 决策门全部不变。
- 合成演示路径（`Load demo engagement`）不经向导、不做映射校验，直接进入 `#10`；保证现有演示与测试不受影响。
- 新增入口的读模型字段均追加，不删改现有键。

---

## 13. 待确认（不阻塞本稿）

1. 首页是作为现有 SPA 的 `#/home` 视图，还是独立 `web/home.html`？（实现时按“少改现有文件”原则定，倾向 `#/home` + 懒加载模块）
2. 真实数据首版是否接受 `.xls/.doc/.ppt`？（本稿建议拒绝并提示另存新格式）
3. 是否需要扫描件 OCR？（本稿建议不做，仅登记证据）
4. 是否需要多用户与登录？（本稿假设单机单用户）
5. 真实数据 engagement 是否在首版即开放完整 pipeline？（本稿建议先不开放，见 §11 风险 1）
