# ADR 0066 — v0.55.0：可选本地 LLM 发票结构化字段抽取（assistive 标记、可关闭、正则回退）与上传目录防提交（GOAL M7.1）

## 背景与目标

GOAL M7.1 要求：本地 LLM 可选结构化字段抽取（发票号 / 日期 / 金额 / 客户），带 assistive 标记、可关闭、失败回退正则，并有直接测试；同时满足 GOAL 第 4 条「确定性（不依赖云端/外部 AI）」与 AGENTS「English-only 界面/API/交付物、不是审计意见 / 不是法定审计档案 / 永不签字」红线。

## 决策

1. **默认关闭，双层开关，绝不触云**：
   - 分析层开关 `settings.llm_field_extraction`（`DEFAULT_SETTINGS` 默认 `False`，严格 bool 校验，非法值返回可读 400）。
   - 机器层开关仍为原有 opt-in `local_ai.load_config()["llm"]`（`data/local_ai.json` 或 `AAF_LOCAL_AI_LLM=1`；测试环境强制 `AAF_LOCAL_AI_LLM=0`，因此测试绝不真实调用模型）。
   - `app/local_ai.py` 新增 `llm_extract_fields(text, filename, *, timeout=None)`：强制 `_is_loopback(ollama_url)`（非 `127.0.0.1 / localhost` 一律拒绝调用，即使配置了远程 URL 也拒绝）；模型未启用、服务在 loopback 不可达（`_ollama_reachable(1.0)` 快速检查，不在分析路径里做 25s 自动拉起阻塞）、返回空文本或非 JSON 对象时一律返回 `{"ok": False, "error": ...}`，绝不抛异常到分析主流程。
2. **确定性正则基线 + 逐字段来源标注**：
   - `real_analytics._regex_invoice_fields(text, filename)` 确定性抽取 5 个字段：`invoice_number`、`invoice_date`（统一 ISO `YYYY-MM-DD`）、`amount`（优先 `amount due / grand total / total amount` 等标签行最后一个货币金额，排除 `%` 税率与日期年份；再回退通用 `total` 行与带币种金额）、`currency`、`customer`（`bill to / customer / client / buyer` 标签，显式排除 `supplier/vendor`）。日期仅接受 `_parse_date` 可解析日期，金额仅接受有限正数（≤1e12），字符串剥离 CJK 与控制字符并截断长度（保证 API 字段无 CJK）。
   - `_build_llm_field_extraction` 输出 `llm_field_extraction` 块（`assistive: true`、`used_in_numeric_procedures: false`、中英边界禁用→英文边界声明 `boundary/note`），每条文档含 `method`（`regex_only` / `local_llm` / `local_llm_partial` / `regex_fallback`）、`assistive: true`、`fallback_used`、`fallback_reason`、`llm_error`、`fields`、`field_sources`（逐字段 `local_llm` / `regex` / `none`）与 `regex_fields` 对照基线；同时在每个 `documents[]` 项挂 `llm_fields` 摘要。
   - LLM 字符串中的 `"N/A"`、`"null"`、`"unknown"` 等视为未抽取到，触发该字段回退正则。
3. **数值确定性隔离**：`llm_field_extraction` 在 `doc_facts` 之后计算，**从不传入**报表、错报候选、重要性、抽样、截止测试或充分性计算。开启或关闭 LLM、或 LLM 返回不同建议值时，`statements / materiality / sampling / candidates / tie_out / tax_reconciliation / sufficiency` 完全不变（测试直接断言 JSON 深度相等）。
4. **交付物与追溯**：
   - 保持 30 sheets 不变；仅在 `llm_field_extraction.enabled=True` 时向 `Summary`（插入在 Assumptions 之前）与 `Document Facts`（追加 Assistive invoice fields 区块，含逐字段 source 与 fallback 原因）写入辅助信息，向 `memo.docx` 追加一段 assistive 说明；关闭时既有工作表/备忘录结构不变。
   - `result.llm_field_extraction` 与 `summary` 4 个计数键（`llm_fields_enabled / llm_fields_documents / llm_fields_assisted_count / llm_fields_fallback_count`）入库，随缓存指纹复用（缓存一致性在 M8.2 进一步强化）。
5. **安全修补（顺带）**：`.gitignore` 增加 `data/uploads/` —— 真实客户上传文件只保存在本机、绝不进入 Git 提交。
6. 版本：`0.55.0` / HTTP 头 `AAF/0.55`；`ENGINE_VERSION` 38 → 39；测试版本/引擎断言统一改用 `EXPECTED_APP_VERSION` / `EXPECTED_ENGINE_VERSION` 常量（断言仍严格相等，未放宽）。

## 验证

- `python -m unittest discover -s tests -t .` → **39/39 OK**。
- 新增 test_07 M7.1 断言覆盖：
  - `local_ai.llm_extract_fields`：env 关闭时不发起任何 HTTP（patch `_http_json` 抛错守护）；非 loopback URL 拒绝且不调 `llm_generate`；loopback 可达时合法 JSON 解析、散文非 JSON 拒绝、服务不可达拒绝；非法日期/负金额/`N/A` 清洗拒绝；CJK 值清洗。
  - 端到端 HTTP：默认关闭走 `regex_only`；开启 settings 但机器适配器关闭 → 真实回退 `regex_fallback` 且不联网；mock LLM 成功 → `local_llm` 全字段 LLM 值且数值快照（statements/materiality/sampling/candidates/tax/sufficiency/tie-out）与基线完全一致；partial 响应 → `local_llm_partial` 逐字段混合来源；适配器抛 `RuntimeError` → `regex_fallback` 且 HTTP 200；`"yes"` / `1` → 400 且保留旧设置；工作簿含 `LLM-9001` 与 `local_llm`、memo 含 assistive 段落、整块 JSON 零 CJK、边界文案含 `not an audit opinion` 与 `never signed`。
- Live 重启冒烟：见 `tasks/handoff.md` v0.55.0 条目（含真实 loopback Ollama `qwen2.5:1.5b` 调用结果与冒烟后清理证明）。

## 边界

- 本地 LLM 输出永远是 assistive 草稿线索，不是审计证据，不进入数值程序，不是审计意见，永不签字；系统不联网、不调用云端或外部 AI（loopback Ollama 为本机进程间调用，非 loopback 地址被硬性拒绝）。
- `/real` 面板的统一补齐在 M9.1 完成（GOAL 既定顺序）。合成 #10 固定口径与 26 个交付物不变。
