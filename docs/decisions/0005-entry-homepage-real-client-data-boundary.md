# ADR 0005 — 入口首页、上传向导与真实客户数据边界（Accepted，已实现 M1–M4）

- 日期：2026-12-29
- 状态：**Accepted — M1–M4 已实现并接入主系统（v0.6.0，见 ADR 0013）；M5（把合成 pipeline 适配到任意真实上传数据）仍未实现并在 UI 明确标注**
- 设计稿：[docs/design/entry-homepage-upload.md](../design/entry-homepage-upload.md)
- 可视化预览（静态 mockup，仅设计）：`docs/design/entry-homepage-upload-preview.html`
- 关联：ADR 0001（仅合成数据）、ADR 0004（v0.4.0）

## 背景

用户指出：上传 client management accounts、supporting documents、accounting software package 等资料，应该发生在 engagement **外面** —— 即先在事务所首页看到客户与 engagement 列表，新建 engagement 并上传资料，然后才进入 Partner Command Center。用户还补充上传格式不止 CSV / XLSX / ZIP，**还包括 PDF、DOCX，甚至 PPT(X)**。并且用户已明确选择入口的数据边界为：**允许真实客户数据（本地保密）**。

## 决定（提案，待用户确认后实现）

1. **入口结构**：新增独立首页 `Clients & Engagements`（客户卡片 + engagement 行 + `+ New engagement` + `Load demo engagement` + `Data request templates`）；`New engagement` 为 4 步向导：
   - Step 1 Client & acceptance（客户、年结、准则、币种、人类合伙人、接受与独立性勾选、数据边界选择）
   - Step 2 Upload client data（拖放/浏览；批量；SHA-256 登记；重复检测）
   - Step 3 Map & validate（TB/GL 等数据集列映射、模板、借贷平衡、科目覆盖、TB↔GL、日期、重复凭证等校验；Blocking 未清零不可启动；显式 Lightweight mode 仅证据）
   - Step 4 Review & start（汇总 + 三项确认 → 创建 engagement（`seeded`）→ 打开现有 Command Center；不自动跑 pipeline）
2. **格式范围**（首版）：
   - 结构化驱动程序数据：`CSV` / `TSV` / `XLSX` / `ZIP`（安全解包后子文件按类型处理）；
   - 证据文档（登记 + 文本抽取，不进入数值表）：`PDF`（仅文本层，无文本层 → `Evidence only`，**不 OCR**）、`DOCX`、`PPTX`（含备注）；
   - 文本：`TXT` / `MD`（5 MB）；
   - 不支持/拒绝：`.xls` / `.doc` / `.ppt`（提示另存新格式）；`.xlsm` / `.docm` / `.pptm` 及含可执行内容/宏的 ZIP 条目 → 拒绝；**永不执行宏**。
3. **安全与健壮性**：magic-byte 嗅探（不信任扩展名）；单文件 50 MB / 单向导 250 MB / ZIP ≤ 500 条目且解包 ≤ 200 MB；拒绝 `..`/绝对路径/符号链接/嵌套 ZIP/加密条目（防 zip bomb 与路径穿越）；OOXML 不读外部实体；PDF 不执行 JS；文件存 `data/uploads/engagement_<id>/<sha256>`（内容寻址，Git 忽略）；文本预览只经 `esc()` 插入；只绑定 `127.0.0.1`、无出站请求、无遥测。
4. **数据边界变化（仅对未来的入口实现生效）**：
   - 取代 ADR 0001 的「仅合成数据」——但**仅适用于新入口**；当前已实现系统（v0.4.0，engagement #1..#10）仍只接收合成数据。
   - 真实客户数据**本地保密**：只存本机磁盘与 `127.0.0.1` 回环连接；不上传云端、不调用外部 AI/OCR、不联网。
   - 同一 engagement 不可混用真实数据与合成示例（`[DEMO]` / `[REAL]` 标签常驻）。
   - 系统**永不签字**；真实数据下所有输出仍是演示/辅助工作底稿，**不是正式审计报告、不是法定审计意见、不是合规认证**。
   - 诚实限制（UI `Privacy & data` 抽屉必须显示）：默认不加密静态存储（依赖本机账户、磁盘加密与目录权限）；单机单用户无权限隔离；若放入云同步文件夹会被同步；备份与保留由用户负责；用户须确认有权处理该客户资料。
5. **实现前必须满足的前置条件（风险）**：
   - 现有 `statements.py` / `engine.py` / `pbc.py` 等假设合成客户的科目表与数据结构。**真实数据不得在未适配前直接跑现有 pipeline**；过渡期真实数据 engagement 仅提供 Documents / Uploads，并明确标注 `Analytics not yet available for uploaded data`，或需另立 ADR 逐模块适配。
   - 新增只读 XLSX 解析、PDF 文本层提取、ZIP 安全解包、PPTX 文本提取均需大小上限与模糊/边界测试。
6. **不改动现有系统**：现有 14 视图、22 张底稿、19 交付物、21 MCP 工具、32 测试与合成演示路径（`Load demo engagement` 直接进入当前最新合成 engagement `#10`）保持不变；首页只新增读模型与路由。

## 未决问题（不阻塞设计稿）

- 首页采用现有 SPA 的 `#/home` 视图还是独立 `web/home.html`；
- 是否接受旧格式 `.xls/.doc/.ppt`（本稿建议拒绝）；
- 是否做 OCR（本稿建议不做）；
- 是否引入多用户/登录（本稿假设单机单用户）；
- 真实数据首版是否开放完整 pipeline（本稿建议不开放）。

## 后果

- 在实现完成前，**README / docs / UI 仍声明「Synthetic data only / 仅合成数据」**，不得宣称已支持真实客户数据或上传入口。
- 实现时新增 `clients`、`uploads`、`dataset_mappings`、`validation_runs`、`mapping_profiles` 等表与 `GET /api/home`、上传/映射/校验/commit 接口（见设计稿 §7–§8）；完成实现后把本条状态改为 Accepted，并同步修改 ADR 0001 的适用范围说明。
