# ADR 0098 — v2.5.0：首次公开前改为 BSL 1.1 源可用 + 商业授权

## 背景

v2.4.0 曾将许可从 MIT 改为 AGPL-3.0-or-later + 商业授权（ADR 0097），但用户认为 AGPL 对商业使用仍偏松（AGPL 允许合规的商用/托管服务），希望在首次公开发布前采用更严格的 **Business Source License 1.1（BSL 1.1）**。仓库仍未配置 remote、未公开发布；`public-release` 分支仅为本地干净快照。

## 决策

1. **许可改为 BSL 1.1 + 商业授权**：
   - `LICENSE`：MariaDB BSL 1.1 模板，参数为：
     - Licensor：Malwin T'ng Ming Wei
     - Licensed Work：Autonomous Audit Firm v2.5.0 and later versions publicly released by the Licensor（© 2026 Malwin T'ng Ming Wei）
     - Additional Use Grant：None（不授予生产用途）
     - Change Date：2030-12-31（且每个版本最迟在首次公开分发满 4 年时转换，以较早者为准）
     - Change License：AGPL-3.0-or-later
     - 商业联系：malwin1202@gmail.com
   - BSL 允许复制/修改/再分发/非生产使用，不授予生产使用；生产使用需要商业授权。每个版本在 Change Date/4 年后转为 AGPL-3.0-or-later。
2. **不是开源**：BSL 1.1 非 OSI 批准的开源许可证；README/NOTICE/对外文案必须称 **source-available**，不得称 open source。GitHub/HF 上放置源码公开是允许的，但需明确标注 BSL 1.1 + 商业授权。
3. **商业授权**：`LICENSE-COMMERCIAL.md` 更新为 BSL + 商业授权说明：生产使用（内部生产、SaaS/托管、嵌入商业产品、生产分发等）需另行签署商业授权，非自动授予；联系 malwin1202@gmail.com。
4. **贡献治理**：`CONTRIBUTING.md` 更新：贡献者授予版权人 BSL 1.1、AGPL-3.0-or-later（Change License）及商业条款下的再许可权利；不接受则不要提交；建议律师审阅正式 CLA。
5. **发布分支**：重新生成单提交的 `public-release` 分支（当前仅 BSL 版本），避免公开历史中的 MIT/AGPL `LICENSE` 文本造成许可歧义；`main` 保留完整开发历史并记录本 ADR。
6. **版本**：2.4.0 → 2.5.0 / `AAF/2.5`；`ENGINE_VERSION` 61 不变；测试 61/61；`web/` 零改动。

## 验证

- 全量 61/61；`invariant_fuzz` 400 例；三套 live 验收基准全过并清理；`check_release` / `final_acceptance` / Node UI 测试全绿；live health 2.5.0；`public-release` 单提交且 `LICENSE` 为 BSL 1.1。

## 边界与非法务建议

- 本文与相关文件不是法律意见；BSL 参数（Change Date/Change License/Additional Use Grant）、商业授权合同、CLA 可执行性需由合格律师审阅。
- BSL 仍是源码公开许可，别人可阅读/学习代码，非生产使用免费；它不能完全阻止他人独立实现相似功能；到期后版本会转为 AGPL-3.0-or-later。
- 若此前已有人获得 MIT 或 AGPL 副本，那些副本仍按原许可；仓库未公开发布，当前仅本地分支。第三方组件（python-docx MIT；可选 PyMuPDF AGPL/Artifex 等）不包含在项目商业授权内。
- 不宣称 0 失误/100%；按 ISA 合理保证口径。
