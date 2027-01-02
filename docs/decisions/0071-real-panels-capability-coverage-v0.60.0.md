# ADR 0071 — v0.60.0：/real 面板补齐全部新能力（GOAL M9.1）

## 决策

- `web/real.js` 补齐此前只在 API 的字段/面板：
  - **Overview**：Analytics cache & provenance 面板（cache_status / base_computed_at / result_fingerprint / cache_key / settings_hash / workflow_fingerprint + cache note）；Assistive invoice field extraction 回退/错误摘要面板；Settings 增加 `#set-llm` 复选框（`llm_field_extraction`）。
  - **Journal Analytics & Sampling**：Sampling evaluation 增加 basic precision、upper limit（简化 Stringer-style）与 upper_limit_level、confidence level；新增 Proposed adjusting journals 面板（PA 分录行、借贷、计划说明，无 Accepted 时给出明确空状态）与 Pro forma posting of accepted adjustments 面板（已过账时显示利润/资产/负债/权益前后对比与平衡状态，未开启时显示原因）。
  - **Data Requests**：Data sufficiency 增加 top remaining gap（rank/severity/area/finding）、open/resolved 计数、Open limitations 表增加 Rank / Importance 列、ranking basis、dynamics note、Resolved limitations 折叠表（area / datasets / detail）。
  - **Financial Statements**：Other substantive tests 新增 Going-concern forecast indicators、Delivery-date cut-off（例外表）、Inventory NRV evidence re-test（逐项表）、ROU asset / lease liability split（逐租约表）。
  - **Files**：Local AI 列追加 OCR layout 与 Assistive fields 摘要；新增 Scanned PDF OCR layout recovery 面板（engine / OCR tables / multi-column pages / layout pages + OCR-recovered tables 预览）与 Assistive invoice fields 面板（状态 off/on、boundary、逐文件字段表与 field_sources / fallback reason）。
  - **Shell**：chips 新增 OCR layout、LLM fields，并更新 Data sufficiency 副标题为 open ranked / resolved / top gap；footer 显示 cache_status 与 result fingerprint；暴露 `window.RealApp` 供确定性 UI 测试使用。
- 所有动态值经 `esc()` / 数值格式化 / `pill()` 输出；不新增内联事件处理器。
- 新增 Node 测试 `tools/test_real_ui.js`：在 mock DOM 中加载真实 `web/real.js`，以含 `<img src=x onerror=alert(1)>` 与 `</script><script>alert(1)</script>` 的敌意字符串构造覆盖全部面板的数据，逐一渲染 8 个 tab + shell，断言无未转义标签、无异常；`test_08_real_ui_panels_cover_new_capabilities` 在 Python 中运行该 Node 测试，并静态断言所有能力 token 存在、8 个下载端点对真实 engagement 均 HTTP 200、`/real` 与 `/real.js` 零 CJK。
- 版本 0.60.0 / `AAF/0.60`；engine 43 不变（UI-only）；测试数 39 → 40。

## 验证

- `python -m unittest discover -s tests -t .` 全量通过（含 test_08）；`node tools/test_real_ui.js` 退出 0。
- Live 重启冒烟见 `tasks/handoff.md`。

## 边界

- `/real` 仍为 shadow-review 工具；UI 不声称审计意见、不签字；所有数值/标签仍需人工复核；合成 #10 不变。
