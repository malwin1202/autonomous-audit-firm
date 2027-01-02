# 用户偏好（项目协作相关）

> 仅记录与项目工作相关的偏好；来源为用户在当前会话与历史会话中的明确约定。遇到冲突以用户最新的话为准。

- **语言**：始终用**简体中文**回复；界面文案保持英文。
- **操作方式**：用户自称「电脑白痴」，要**极简、可双击、少敲命令**；能做成 `.bat` / 一键按钮的就不要要求用户敲命令行。需要用户操作时给出一步步、可照做的说明。
- **边界**：当前实现只用合成数据（Northstar Precision Industries Ltd）；不接真实客户、不出审计报告、不做影子审计；**系统永不自动签字**（L4），不要绕过人工决策门。
  - 2026-12-29 用户为「未来入口（首页 + 上传向导）」选择了**允许真实客户数据（本地保密）**——但**仅记录在设计稿 `docs/design/entry-homepage-upload.md` 与 ADR 0005（Proposed）**，尚未实现；实现前当前系统仍只接收合成数据。
- **成本**：默认免费 / 本地；付费服务仅在明显提升效果时才可选，且不要擅自启用。DeepSeek 等在线推理层未获明确启用。
- **产品标准**：要「真系统」而不是 demo；新功能加在现有系统上，不能改坏已有功能，测试要保持全绿；改动后要真实验证（测试、刷新浏览器、重启服务），不能只说不做。不能偷工减料、不要浮夸，诚实标注边界，数字与文档口径必须前后一致。
- **前端审美**：浅色企业审计平台风格；**背景要天空蓝（`#eaf4ff` 系），不要暖纸/金黄色背景**（2026-12-29 用户明确不喜欢金黄色，给了天空蓝参考图）；一次只显示一个视图；不要横向溢出；数字/口径必须准确（例如 PBC-21 显示员工人数而不是美元）。
- **系统只允许英文**：2026-12-29 用户要求「确保这个系统没有中文，只允许出现英文」→ Web 界面、API/JSON、CLI、DOCX/PDF/XLSX/CSV/JSON 交付物、代码内用户可见字符串（含 DOCX 模板的东亚字体表）一律英文、零中文字符；README/docs/memory/tasks 与给用户的回复仍用简体中文。
- **品牌**：2026-12-29 尝试 ASI 陶土橙字标后，用户明确说「算了，还是用回原本的」→ 保留蓝色方块 A + `Autonomous Audit Firm` / `Assurance workspace`。
- **文档与编码**：JSON / HTML / 脚本 / 文本一律 UTF-8 无 BOM；改完要校验。
- **协作**：用户希望多个 AI Agent（OpenCode、DSH 等）围绕同一 Git 项目协作；偏好「同一文件同时只让一个 AI 改 + 交接文件（`tasks/handoff.md`）+ 精简事实（`memory/`）」，而不是互读完整聊天记录。
- **合伙人姓名**：用户的 full name = **Malwin T'ng Ming Wei**（initial = **Malwin**）；所有界面、设计稿、API、导出文档和默认值都用这个名字，**不要使用占位人名**。合成 ghost employee EMP-999 仍叫 **J. Doe**（只是审计发现中的虚构员工）。
- **界面一致性**：工作底稿显示为 `NPIL - <workpaper name> 2026` 文件名（不显示 WP-xx 编号）；调整显示为 `CJE-xx` / `AJE-xx` / `RJE-xx`（不显示 EX-xx）；角色显示为 `<cycle> Agent`（不显示 Audit Senior / Audit Manager 等人类职位）；界面不要出现 "standard file naming / standard file naming" 字样。
- **下载**：20 个交付物必须都能下载；提供醒目的 `Download all (ZIP)`，单文件链接在新标签页打开。
- **FSLI 底稿**：每个 FSLI 必须有自己独立一张 workpaper，P&L item 和 BS item **绝不可以参在同一张底稿**（revenue 就是 revenue，trade receivables 就是 trade receivables）。
- **Analytical review**：要像 ChatGPT / Claude 写的 audit analytical review 那样，写很长很长的 essay / paragraphs（`… being USD X (2024: USD Y) increased/decreased by …, or …%, due to …`，区分 significantly / slightly），不能只放一张小表。
- **Detailed work done**：必须有真正的 detail（每条程序写清楚做了什么、样本/金额/结果、证据文件、结论），不能只有 3–4 行泛泛的描述。
