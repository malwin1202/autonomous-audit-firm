# ADR 0072 — v0.60.1：空状态与错误状态清晰、400 错误可读（GOAL M9.2）

## 决策

- `/real` 三个入口错误面板统一加 `role="alert"` 与可操作链接：未选择 engagement（提示从 Clients & Engagements 打开或用 4 步向导入，附 `← Clients & Engagements`）、Analytics 计算失败（显示服务端可读错误 + `Retry` 链接 + 返回首页链接 + 排查提示）、engagement 不存在（显示服务端错误 + 返回首页链接）。
- 既有空状态保留并纳入测试：表格 `No rows.`、列表 `None recorded.`、无 Accepted 候选时的 `No accepted exception dispositions recorded.` 与 proposed journals 明确空状态、Data sufficiency 未计算时的 `Data sufficiency is not available yet` 面板。
- 客户端错误处理（Recompute / Disposition / Sampling evaluation）把服务端 `error` 字段以 `textContent` 作为纯文本显示（不拼 HTML），不吞错、不显示 500 堆栈。
- 服务端 400 可读性核查（无需改代码，测试锁定）：非法 JSON（`Invalid JSON body: ...`）、非对象 JSON（`JSON body must be an object`）、缺/过短客户名、草稿不存在（`Draft not found`）、未确认 commit、未知 entry engagement（`Uploaded engagement not found`，JSON 与下载路由均为 400）、空上传体、缺文件名、各 settings 字段校验消息（benchmark / sample_size / rate / performance_pct / ecl_model / ecl_rates / statutory_tax_rate / policy_overrides / judgements_estimates / eps_inputs / share_based_payments / llm_field_extraction）。失败的 POST 不改变已保存设置。
- 新增 `HttpApiTests.test_09_empty_and_error_states_readable`；测试 40 → 41；版本 0.60.1（HTTP 头 `AAF/0.60`）；engine 43 不变。

## 验证

- `python -m unittest discover -s tests -t .` 全量通过（41/41）。
- Live 冒烟：`/api/health=0.60.1`、未知 engagement 400 文案可读、`/real.js` 状态文案存在；清理测试数据后 #10 固定口径不变。

## 边界

- 错误消息只描述本机校验/数据状态，不含密钥或堆栈；永不签字、不是审计意见；合成 #10 不变。
