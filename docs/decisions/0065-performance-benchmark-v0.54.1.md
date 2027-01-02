# ADR 0065 — v0.54.1：大文件性能基准（50,000 行 GL）（GOAL M8.3）

- 新增可复现基准脚本 `tools/bench_large_gl.py`：生成 50,000 行 GL（25,000 笔借贷平衡 journal）+ 1,000,000 资产 TB；经 entry 上传 / validate / commit 后调用 `real_analytics.get_analytics`。
- 本机结果（Windows，Python 3.12）：upload 0.55s；validate 0.00s；commit 0.03s；analytics 3.17s；journal_count 25,000；validate_ok True。在可接受范围内（<10s）。
- 版本 0.54.1（`AAF/0.54` 不变）；39/39 tests；live 0.54.1；GOAL M8.3 打勾（36/47）；合成 #10 不变。
