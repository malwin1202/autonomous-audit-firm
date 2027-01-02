# ADR 0099 — v0.1.0：首个公开版本（版本号从 0.1.0 起算；BSL 1.1 Additional Use Grant = None）

## 背景

用户在首次公开发布前选择：公开版本从 **v0.1.0** 开始（比 0.0.1 更能表达“早期测试版”）；继续使用 **Business Source License 1.1（BSL 1.1）**，并把 **Additional Use Grant 写成 `None`**：代码公开供人查看/学习/评估，但任何生产性使用都必须先取得商业授权。

## 决策

1. **版本号**：应用/仓库公开版本改为 **0.1.0**（`AAF/0.1`，engine 61 不变）。此前 2.x 为内部迭代历史；`public-release` 单提交分支为干净的公开起点；README 版本列表新增 `0.1.0` 条目并注明旧 2.x 为内部 pre-release 记录。
2. **LICENSE 参数**：
   - Licensor：Malwin T'ng Ming Wei
   - Licensed Work：Autonomous Audit Firm **v0.1.0 and later versions** publicly released by the Licensor（© 2026 Malwin T'ng Ming Wei）
   - Additional Use Grant：**None**（精确模板值；BSL 基础条款只允许非生产使用，生产使用不在任何免费授权范围内）
   - Change Date：2030-12-31（每个版本最迟首次公开满 4 年，以较早者为准）
   - Change License：AGPL-3.0-or-later
   - 商业联系：malwin1202@gmail.com
3. **对外口径**：BSL 1.1 非 OSI 开源；README/NOTICE/对外文案一律称 **source-available**，不得称 open source。开发、测试、学习、评估等非生产使用免费；任何生产性使用（包括事务所用于真实业务、内部生产部署、SaaS/托管、商业嵌入）必须取得商业授权。
4. **不可取消转换**：BSL 1.1 强制每个版本在 Change Date 或首次公开满 4 年后转换为 Change License；如未来不想转换，需改用 PolyForm Noncommercial 等 source-available 许可（本版按用户选择保留 BSL）。
5. **文档/分支**：README、AGENTS、memory/tasks、ADR 0099 同步；`public-release` 重建为单提交，提交内 `LICENSE` 为 BSL 1.1 + `Additional Use Grant: None` + `Licensed Work v0.1.0 and later versions`。

## 验证

- 测试 61/61；engine 61；`check_release` / `final_acceptance` / Node UI test / fuzz 400 / 三套 live 验收基准全绿；live health 0.1.0；`web/` 零改动；GOAL 47/47；合成 #10 不变。

## 边界

- 非法律意见；BSL 参数、商业授权合同、CLA 可执行性请律师审阅。BSL 到期会转 AGPL-3.0-or-later；源码公开可用于学习，但生产使用必须商业授权；BSL 不能完全阻止独立实现。
