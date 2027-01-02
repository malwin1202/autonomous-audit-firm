# ADR 0100 — v2.6.0：公开版本号由 0.1.0 调整为 2.6.0

## 背景

v0.1.0 曾按用户要求以“首个公开版本”名义发布，但代码实际包含完整的 v2.x 功能线（engine 61；v1.0.2–v2.5.0 的全部自动推导守卫、模型深度、BSL 双许可、监控 workflows 等）。用户指出应让公开版本反映这次完整 v2.x 的改动，选择方案 A：公开版本号改为 **v2.6.0**。

## 决策

1. 应用版本：`0.1.0` → **2.6.0**（`AAF/2.6`）；测试常量同步；`ENGINE_VERSION = 61` 不变；功能代码未改，`web/` 零改动。
2. `LICENSE`：Licensed Work 由 `Autonomous Audit Firm v0.1.0 and later versions` 更新为 **`Autonomous Audit Firm v2.6.0 and later versions`**；Licensor、Additional Use Grant `None`、Change Date 2030-12-31、Change License AGPL-3.0-or-later、商业联系 malwin1202@gmail.com 不变。
3. 文档：英文 README、中文 README、AGENTS 快照/License 规则、memory/tasks 同步；版本列表 `2.6.0` 置顶，`0.1.0` 标注为已被取代的初始公开标签；新增 ADR 0100。
4. `public-release` 重建为单提交并 force-with-lease 推送到 GitHub `main`；本地 `main` 保留开发历史。

## 验证

- 61/61 测试；fuzz 400 例；三套 live 验收基准全过并清理；`check_release` / `final_acceptance` / Node UI test 通过；live `/api/health = 2.6.0`；GitHub raw `app/__init__.py` 与 README 显示 2.6.0。

## 边界

- BSL 1.1 source-available，非 OSI 开源；非生产使用免费，生产使用需商业授权；Change Date/4 年后转 AGPL-3.0-or-later；非法律意见；不宣称 0 失误/100%。
