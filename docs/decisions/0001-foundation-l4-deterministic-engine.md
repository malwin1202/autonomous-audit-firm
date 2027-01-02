# ADR 0001 — L4 人工决策门 + 本地确定性引擎

- 日期：2026-12（项目建立时）
- 状态：已采纳

## 背景

项目要把「无人审计师事务所」做成可真实运行的系统，但真实审计报告涉及法律责任与执业边界；同时项目为个人 / 非商用，默认免费、本地。

## 决定

1. 自动化级别固定为 **L4**：Agent 执行完整审计链路，人类合伙人做最终审阅与决定；**系统永不自动签字**，不做 L5。
2. 流水线是**本地确定性引擎**（Python 规则 + 算术 + SQLite），运行时不调用在线大模型。
3. 只使用合成数据（Northstar Precision Industries Ltd）；不接真实客户、不做影子审计。
4. 运行时依赖只有 `python-docx`；XLSX / PDF 用自写生成器，不引入 FastAPI / Flask / openpyxl / reportlab。
5. 所有草案文件与界面保留 `DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION` / `Synthetic data` 标注。

## 后果

- 结果可复现、可测试、离线可跑；`partner_decision` 只记录工作流决定（approved / returned / rejected）并写入哈希链日志。
- 不提供在线 LLM 能力；如未来用户明确启用，必须作为可选增量并默认关闭。
