# ADR 0097 — v2.4.0：双许可 AGPL-3.0-or-later + 商业授权（首次公开前）

## 背景

项目此前（未公开发布、无 git remote）根目录使用 MIT License。为避免他人直接将代码用于闭源商业竞品，同时保留“开源传播 + 商业授权收费”的可能，在首次公开推送 GitHub / Hugging Face 之前改许可。

## 决策

1. **开源许可改为 GNU Affero General Public License v3.0 or later（AGPL-3.0-or-later）**：根目录 `LICENSE` 替换为 gnu.org 官方 AGPL-3.0 全文；网络服务使用（修改后通过远程网络向用户提供）触发 AGPL 源码提供义务；内部合规使用与开源分发仍可免费。
2. **商业授权**：新增 `LICENSE-COMMERCIAL.md`，说明商业授权**不是自动授予**，需与版权人另行签署书面协议；适用于不愿/不能遵守 AGPL 的闭源集成、SaaS 免披露、企业使用等。商务联系占位符 `malwin1202@gmail.com` 必须在公开发布前替换为真实邮箱。
3. **贡献治理**：新增 `CONTRIBUTING.md`，包含贡献许可/CLA 摘要：贡献者授予版权人永久、全球、免费、可再许可（AGPL 与商业条款）的权利；不接受的贡献不接收；正式发布前建议律师审阅；同时要求不提交真实客户资料/密钥。
4. **NOTICE/README/AGENTS 同步**：`NOTICE.md` 更新 License/第三方组件/免责声明；README 更新 License、当前进度（v2.4.0）、Known limitations 与版本条目；AGENTS 增加许可证规则并更新快照（v2.4.0 / AAF/2.4；engine 61；tests 61/61）。
5. **第三方组件边界**：`python-docx`（MIT）为运行依赖；可选 PyMuPDF（AGPL-3.0 或 Artifex 商业许可）、Tesseract（Apache-2.0）、Ollama（自身许可）不在本项目商业授权内，商业用户需自行合规。
6. **历史提交**：以前仅有本地私有历史（含旧 MIT LICENSE 文本），未对外发布。公开完整历史可能造成许可歧义；建议公开发布时使用干净的初始提交（或重写公开历史）承载当前 AGPL 版本（ADR/文档中保留变更说明即可）。

## 验证

- 版本 2.4.0 / `AAF/2.4`；`ENGINE_VERSION` 61 不变；测试 61/61、fuzz、三套 live 验收基准、`check_release`、`final_acceptance`、Node UI 测试全绿；`web/` 相对 f43ff83 零改动；GOAL 47/47；合成 #10 不变。

## 边界与非法务建议

- 本文与相关文件不是法律意见；商业授权合同、CLA 可执行性、税务/发票、专业责任与当地数据/审计法规需由合格律师与会计师审阅。
- 商业授权定价、退款、支持 SLA、责任上限未在此固定，应在正式合同中约定。
- 不宣称 0 失误/100%；按 ISA 合理保证口径。
