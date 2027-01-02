# ADR 0064 — v0.54.0：OFX / QFX 银行流水文本上传与交易摘要元数据（GOAL M7.3 部分）

- `EVIDENCE_EXTS` 增加 `.ofx` / `.qfx`；上传处理读取文本（或内容含 `<OFX`），解析 `<STMTTRN>` 数量、`<TRNAMT>` 金额合计与数量，写入 meta（format OFX / ofx_transactions / ofx_net_amount / ofx_amounts_count），mime application/x-ofx，detail 记录交易数与净额。
- 验证：OFX Statement Ltd 上传 2 笔交易 OFX（+500 / −200）→ meta format OFX / transactions 2 / net 300.0 / count 2；commit 后 document 注册为 evidence。engine 37→38；版本 0.54.0 / AAF/0.54；M7.3 仍待 ZIP 压缩包与固定宽度文本（未勾选）。
