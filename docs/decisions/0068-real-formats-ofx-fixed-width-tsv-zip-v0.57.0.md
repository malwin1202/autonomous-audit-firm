# ADR 0068 — v0.57.0：更多真实格式——OFX/QFX 银行流水结构化、固定宽度文本、TSV、ZIP 解包（GOAL M7.3）

## 背景

v0.54.0 只把 `.ofx/.qfx` 当文本抽取并用正则统计 `<STMTTRN>` 数量与净额；`.tsv` 走 CSV 的自动分隔符嗅探（描述字段含逗号时会被逗号计数误导）；固定宽度文本表格无法解析；ZIP 仅有安全解包实现但缺少成功的端到端覆盖。GOAL M7.3 要求这些真实格式全部可用并有测试。

## 决策

1. **TSV 强制制表符**（`app/entry.py`）：`_csv_rows(text, delimiter=None)` 支持强制分隔符；`.tsv` 上传与 `real_analytics._load_uploads` 均以 `"\t"` 解析，带引号字段内部可含逗号（如 `"Manual accrual, December"`）。`_csv_rows` 自动嗅探仅用于 `.csv`。
2. **OFX/QFX 交易表结构化**（`entry._parse_ofx`）：解析 `<STMTTRN>` 块（`TRNTYPE / DTPOSTED → YYYY-MM-DD / TRNAMT / NAME|MEMO|PAYEE|FITID / FITID`）与 `<LEDGERBAL><BALAMT>` 期末余额；若期末余额存在且每笔金额可解析，则倒推每行 `Balance` 与 `opening_balance_derived = closing − Σamounts`。输出表头 `Date / Description / Type / Amount / Balance`（最多 5000 行存 meta，标明 `rows_truncated`）。meta 增 `ofx_closing_balance / ofx_opening_balance_derived / ofx_date_first / ofx_date_last / ofx_table_available / ofx_table`；上传 detail 说明已解析为结构化银行流水表。`real_analytics._load_uploads` 对 `.ofx/.qfx` 读取 `meta.ofx_table` 作为 `bank_statement` 表（sheet `OFX transactions`，origin `ofx`），因此期末余额进入 `supporting_datasets` 与 TB 现金科目对比；上传 role 仍为 `evidence`（保留原 v0.54 行为与文本抽取）。
3. **固定宽度文本表格**（`entry._fixed_width_rows`）：检出 2+ 空格分隔的 2–30 列标题行（表头以文字为主）及其后连续数据块；数据行按 2+ 空格切分且列数一致率 ≥ 70%、至少 2 行、至少一半行含数值；跳过重复表头行与 `--- / ===` 分隔线；普通单空格散文不误判。识别成功的 `.txt` 作为结构化数据（role `structured`、status `Ready`、format `FIXED_WIDTH`），写 `headers / columns / row_count / dataset / dataset_label / tb / fixed_width_table`（≤5000 行）并走 `_analyze_table` 分类（TB / GL / 银行流水等）；detail 为 `Fixed-width text table recognised: N row(s) x M column(s) - <label>`。`_load_uploads` 对 `.txt` 读取 `meta.fixed_width_table`（sheet `Fixed-width text`，origin `fixed_width`）。
4. **ZIP 压缩包**：沿用原有安全限制（≤500 条目、解压 ≤200 MB、禁止嵌套 ZIP、禁止加密条目、拒绝绝对路径与 `..` 路径穿越、拒绝宏/可执行文件、同名内容去重、ZIP 内 ZIP 整包拒绝）；本轮补成功路径测试：ZIP 子文件被解包并作为独立上传处理（CSV 结构化、prose TXT 证据），ZIP 内含 ZIP 整包 Rejected。
5. **分类器修正（顺带）**：`fx_rates` 文件名关键词由过宽的 `"fx_"` 改为 `fx_rate(s) / fx rate(s) / fx_conversion / exchange_rate / currency_rates`，避免 `Bank_statement_OFX_2025.ofx` 被误判为 `fx_rates`（`_classify_dataset` 与 `entry._analyze_table` 同步）。
6. **银行流水识别**：`bank_statement` 分类词扩展支持 `money in / money out` 列；固定宽度/OFX 的 `bank_statement` 表与 CSV 银行流水走同一 `supporting_datasets` 对比逻辑（取最后一行 Balance / closing balance 与 TB `Cash and cash equivalents` 比较）。
7. 版本：`0.57.0` / HTTP 头 `AAF/0.57`；`ENGINE_VERSION` 40 → 41；`EXPECTED_APP_VERSION = "0.57.0"`、`EXPECTED_ENGINE_VERSION = 41`；30 sheets 不变。

## 验证

- `python -m unittest discover -s tests -t .` → **39/39 OK**。
- 新增 test_07 M7.3 断言：
  - 单测：TSV 强制 `\t` 解析（引号内逗号保留）；固定宽度解析得到精确 4 列 / 2 行 + 散文返回空；`_parse_ofx` 2 笔交易、净额 100000、期末余额 100000、倒推期初 0、日期范围、表头与两行精确内容。
  - HTTP 全流程 `Formats Pack Ltd`：TB CSV + 固定宽度 `.txt` 银行流水（role structured / Ready / dataset bank_statement / row_count 2 / columns 4 / detail 含 `Fixed-width text table recognised`）+ `.ofx`（role evidence / 2 txns / closing 100000 / table 2 行 / detail 含 structured bank-statement table）+ `GL_2025.tsv`（format TSV / dataset general_ledger / preview 含 `Manual accrual, December`）+ `Client_pack_2025.zip`（Unpacked、2 children：`AR_Ageing_2025.csv` structured ar_aging、`Notes_readme.txt` evidence）+ `nested_bad.zip`（整包 Rejected、`rejected/unsafe file`）。validate ok → commit → analytics：engine 41；GL 2 行 1 日记账描述保留逗号；三份文件 dataset 正确；`supporting_datasets` 中 2 个 `bank_statement`（固定宽度与 OFX）均 `computed_total=100000.0 / tb_caption=Cash and cash equivalents / tb_total=100000.0 / status=Agrees`；ZIP 内 AR ageing `computed_total=5000.0 / tb_total=0.0 / Difference` 生成 `SUP` 候选；30 sheets；memo 200。
- Live 重启冒烟：见 `tasks/handoff.md` v0.57.0 条目（OFX + 固定宽度银行流水在线对比、ZIP 解包、清理后 #10 固定口径）。

## 边界

- OFX 解析为确定性标签抓取（SGML/XML 两种写法），不处理多账户 `<STMTRS>` 分离（取文件中全部 `STMTTRN` 与首个 `BALAMT`）；倒推余额假设 BALAMT 为全部交易后的期末余额；固定宽度依赖 2+ 空格列间距（对单空格对齐/制表符对齐的固定宽度文件不适用，改用 TSV/CSV）。
- ZIP 只解包不执行；文件名仅保留 basename；固定宽度与 OFX 表格均为确定性解析的机器数据，仍需人工复核；不改变合成 #10 口径与产物，系统永不签字，不是审计意见。
