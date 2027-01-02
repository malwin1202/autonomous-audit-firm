# 侵权证据保存、DMCA / 下架投诉与合规通知模板

> 适用项目：**Autonomous Audit Firm**（`https://github.com/malwin1202/autonomous-audit-firm`）
> 版权人 / Licensor：**Malwin T'ng Ming Wei**（`malwin1202@gmail.com`）
> 本文件是操作清单与可填写模板，**不是法律意见**。涉及商业规模使用、跨境侵权、诉讼或大额索赔时，请让当地知识产权律师审核后再发送或提交。

## 0. 先判断：对方是否真的违反 BSL 1.1

仓库当前许可是 **Business Source License 1.1**（`Additional Use Grant: None`），Change Date `2030-12-31`，Change License `AGPL-3.0-or-later`。在发投诉前先区分：

| 对方行为 | 是否违反许可 | 处理建议 |
|---|---|---|
| 复制 / 修改 / 再分发，但保留 `LICENSE` + 版权声明 + `NOTICE`，仅用于非生产评估，不作官方身份误导 | 通常不违反（BSL 明确允许 non-production copy/modify/redistribute） | 不需要 DMCA；可发友好提醒补齐明显缺失的署名 |
| 修改或重写后仍保留原许可和版权，但用于生产、商业服务、内部业务系统、对外托管 | **违反** `Additional Use Grant: None` | 先取证，发合规通知，要求停止/取得商业许可；拒不配合再走下架或法律途径 |
| 删除 `LICENSE`、版权声明、`NOTICE` 或来源说明 | **违反** BSL（必须 conspicuous display this License） | 取证后可向托管平台投诉；严重时许可自动终止 |
| 改成 MIT / Apache / 专有许可证，或声称整个项目是自己原创 | **违反** BSL，并可能构成版权侵权 / 虚假署名 | 取证后投诉或律师函 |
| 用项目名称、logo 冒充官方版本 | 可能违反许可（不授予商标权）及平台规则 | 取证后向平台投诉冒用 / impersonation |
| 使用 AI 照着仓库改写，但仍保留实质性相似表达且删许可 | **仍可能侵权 / 违约**；“AI 生成”不是免责 | 按下方取证，保存相似性对照 |
| 真正的 clean-room 独立实现，不复制受保护表达 | 通常不构成版权侵权 | 仅凭功能相似不要发虚假 DMCA |

> 重要：**不要提交虚假或夸大的 DMCA 通知**。美国法下明知重大失实可能承担 17 U.S.C. § 512(f) 等责任，其他法域也有类似规则；GitHub 也可能限制滥用投诉的账号。只陈述你有善意确信的事实。

## 1. 证据保存清单（发现候选仓库后立即做）

先保存，再联系对方或平台；不要先惊动对方导致删库。建议放入独立文件夹 `evidence/<case-id>/`：

- [ ] **原始作品证据**
  - 原仓库 URL：`https://github.com/malwin1202/autonomous-audit-firm`
  - 被侵权版本号 / 原始 commit SHA：`<original_commit>`
  - 原始文件路径列表与 SHA-256（`git ls-tree -r <original_commit>` + `sha256sum`）
  - `LICENSE`、`NOTICE.md`、`README.md` 的原始文本
  - 首次公开日期 / GitHub release 页面 / Hugging Face Space 版本
- [ ] **涉嫌侵权证据**
  - 仓库 URL、owner、fork 来源（若有）、创建时间、当前默认分支与 commit SHA
  - 具体路径 / 文件 / commit / release 链接（不要只保存仓库首页）
  - UTC 时间戳
  - 证据归档：
    - `git clone --mirror <infringing-url> evidence/<case-id>/repo.git`
    - 或 `git archive --format=zip --output=... <commit>`；对导出文件生成 SHA-256
    - 对关键页面截图（包含 URL、时间、commit SHA）
    - 对动态内容保存 HTML 或打印为 PDF
  - 若仓库之后可能被删除：在 GitHub 上截图 star/fork/commit 时间线，必要时通过 GitHub API 保存 JSON 元数据
- [ ] **许可合规证据**
  - 是否包含 `LICENSE` / `NOTICE` / 原版权行？
  - 是否改成其他许可证？
  - README / release / 网站是否声称“原创”“author”或删除来源？
  - 是否有生产/商业使用迹象：付费、托管、内部系统、客户服务、商业网站
  - 是否保留或移除源码文件头 `SPDX-License-Identifier: BUSL-1.1` / `Copyright (c) 2027 Malwin T'ng Ming Wei`
- [ ] **相似性对照**
  - 完全相同的文件列表及 SHA-256
  - 近似文件 diff（`git diff --no-index` / GitHub compare）
  - 独特表达对照：底稿名（如 `NPIL - Revenue 2025`）、合成客户名、审计结构、独有文案、ADR 编号、独特函数/变量/注释
  - 判断是否属于“实质性相似”或明显的改写/裁剪许可痕迹
- [ ] **沟通记录**
  - 发出通知日期、收件人、渠道、通知内容、回应、是否修复
  - 若对方取得商业许可，保存书面授权，不要继续投诉

## 2. GitHub DMCA 下架通知模板（英文，GitHub 表单用）

GitHub 的 DMCA Takedown 表单位于 GitHub 支持页（搜索 “DMCA takedown”；常见入口为 `https://github.com/contact/dmca`）。按表单问题分项填写；以下内容可直接改写：

```text
DMCA Takedown Notice

1. Contact information
Name: [Your full legal name]
Email: [your-email]
Address: [optional mailing address]
Phone: [optional]

2. Copyright owner
I am the copyright owner, or authorized to act on behalf of the copyright owner, of the work identified below.
Copyright owner: Malwin T'ng Ming Wei
Original project: Autonomous Audit Firm

3. Original work
URL: https://github.com/malwin1202/autonomous-audit-firm
Original commit / version: [original commit SHA], version [version]
Description: Source code, documentation, text, audit workpaper templates and related files for Autonomous Audit Firm.
Copyright notice: Copyright (c) 2027 Malwin T'ng Ming Wei
License: Business Source License 1.1 (BSL 1.1), Additional Use Grant: None; Change Date 2030-12-31; Change License AGPL-3.0-or-later.

4. Infringing material
URL(s):
- [infringing repository URL]
- [specific file/folder/commit/release URL]
Description: [e.g. The repository copies and/or modifies the original source files, documentation and/or distinctive text without retaining the required BSL 1.1 license notice and copyright notice, and/or presents the copied work as original.]
Evidence: [brief list of identical/near-identical file paths and commit SHAs; attach or reference evidence files if the form allows]

5. Good-faith statement
I have a good-faith belief that the use of the copyrighted material described above is not authorized by the copyright owner, its agent, or the law.

6. Accuracy statement
I swear, under penalty of perjury, that the information in this notification is accurate and that I am the copyright owner, or am authorized to act on behalf of the owner, of an exclusive right that is allegedly infringed.

7. Electronic signature
[Your full legal name]
Date: [YYYY-MM-DD]
```

填写要点：

- 只列你能明确对照的文件 / commit；不要把“功能相似”写成“逐行复制”。
- 若对方保留了 LICENSE 与署名且只是非生产使用，通常不要走 DMCA；先按第 0 节判断。
- 如果被投诉仓库包含商业/生产使用，在描述中具体说明事实（例如收费、托管、内部业务部署），但不要夸大。
- 提交后保存完整副本与 GitHub 的确认邮件；对方可能提交 counter-notice，保留应对时间。

## 3. 合规通知 / 停止侵权函模板（英文，先礼后兵）

适合先发给侵权仓库 owner（或作为律师函底稿），要求恢复许可声明 / 停止商业使用 / 取得商业许可：

```text
Subject: Unauthorized use of Autonomous Audit Firm (BSL 1.1) - notice and request to comply

Dear [name / owner],

I am the copyright owner and licensor of Autonomous Audit Firm (the "Work"), available at:
https://github.com/malwin1202/autonomous-audit-firm

The Work is licensed under the Business Source License 1.1 (BSL 1.1) with:
- Additional Use Grant: None
- Change Date: 2030-12-31
- Change License: AGPL-3.0-or-later

Your repository [URL] appears to copy and/or modify the Work. Specifically:
- [list original files/commits and corresponding copied files/commits]
- [describe removed LICENSE / copyright / NOTICE if applicable]
- [describe production or commercial use if applicable]

BSL 1.1 permits copying, modification, derivative works and redistribution only for non-production use and requires the License to be conspicuously displayed on every original or modified copy; all derivative works remain subject to BSL 1.1. Production or commercial use requires a separate written commercial license from me, which has not been granted.

Please, within [10] calendar days:
1. restore the LICENSE, NOTICE and copyright notices and clearly identify the Work as the source; and/or
2. cease any production/commercial use and any distribution in violation of BSL 1.1; and/or
3. contact me at malwin1202@gmail.com to obtain a commercial license if you wish to continue such use.

Please preserve all relevant records. Nothing in this notice waives any rights or remedies, which are expressly reserved.

Sincerely,
Malwin T'ng Ming Wei
malwin1202@gmail.com
Date: [YYYY-MM-DD]
```

发送前检查：

- 如果只是漏了署名，而对方愿意立即补上 LICENSE/版权，通常给合理期限即可。
- 如果对方在 GitHub 上，可同时通过 GitHub Issue 或站内方式发送，并截图保存送达记录；不要在未核实前公开指控。
- 涉及金额、持续商业使用、大规模分发时，让律师替你发正式函。

## 4. 其他平台

如果照搬内容出现在其他平台，使用该平台的版权 / 侵权投诉渠道，并沿用同一份证据包：

- **Hugging Face**：Space / 模型 / 数据集页面有 report / copyright complaint 渠道；注明原始 GitHub 仓库 URL、版本 commit、侵权 Space URL 和具体文件。
- **GitLab / Gitee / 个人网站 / 博客 / 社交平台**：优先使用平台 copyright / DMCA 表单；若无表单，联系平台客服或使用律师函。
- **独立站点 / 商业产品**：保存 WHOIS / 页面 / 定价 / 登录后界面证据，咨询律师后发函；必要时申请证据保全或临时禁令。

## 5. 记录表（每案一行）

| Case ID | 发现日期 (UTC) | 对方 URL / commit | 违规类型 | 通知发出日期 | 平台投诉编号 | 状态 | 证据目录 |
|---|---|---|---|---|---|---|---|
| `case-YYYYMMDD-01` | | | 删除许可 / 商用 / 冒名 / 其他 | | | 待取证 / 已通知 / 已投诉 / 已修复 / 已关闭 | `evidence/case-YYYYMMDD-01/` |

## 6. 与自动监控的关系

- `.github/workflows/impersonation-scan.yml` 与 `.github/workflows/copy-watch.yml` 产生的 Issue **只是线索**，不是侵权结论。
- 按第 0、1 节人工核实、保存证据后，再决定是否发第 2/3 节的模板。
- 若需要使用 SPDX 标识搜索被搬走的文件，可在 GitHub code search 中搜索：
  - `"SPDX-License-Identifier: BUSL-1.1" "Malwin T'ng Ming Wei"`
  - `"Northstar Precision Industries Ltd" "Autonomous Audit Firm"`
  - 其他独特底稿名 / 文案（见 `docs/monitoring.md`）。
