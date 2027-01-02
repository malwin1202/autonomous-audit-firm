# ADR 0034 — v0.24.0：`local-ai setup` 引导命令（新机器一键检测 / 打包 OCR / 安装 Ollama / 拉模型 / 启用适配器）

- 日期：2026-12-30
- 状态：Accepted
- 背景：v0.23.0 的 `runtime/tesseract` 与 Ollama / 模型 / `data/local_ai.json` 都是本机状态、不随 Git 仓库分发；别人从 GitHub 下载后核心系统能开，但要启用本机 OCR / 本地模型建议，需要逐项安装 / 打包 / 启用。用户同意增加 `python audit_platform.py local-ai setup` 引导命令，降低新机器上手成本。

## 实现（`app/local_ai.py` + `audit_platform.py`）

- `setup_plan(model=None)`（只读，不安装 / 不改配置）：返回 `{model, ocr{ready, enabled, bundled, path, system_available, system_path, needs_bundle}, llm{ready, enabled, ollama_installed, ollama_path, reachable, model, model_installed, models}, ready, actions[], guidance{ocr, llm}}`；`actions` 是仍需执行的步骤（`bundle_ocr / install_tesseract / install_ollama / pull_model / enable_adapters`）；`guidance` 给出对应安装命令或下一步。
- `setup_local_ai(install=False, model=None)`：
  - **默认（不安装）**：如找到系统 Tesseract 且尚未内置 → 自动 `bundle_ocr()` 到 `runtime/tesseract`；如 Ollama 可执行文件存在但服务未跑 → `_spawn_ollama()` 拉起并复用；若配置模型未拉取 → 不自动下载，提示 `setup --install` / `ollama pull <model>`；最后把已就绪的适配器写入 `data/local_ai.json`（OCR ready → `ocr: true`；LLM 安装+可达+模型存在 → `llm: true`），未就绪的保持关闭。
  - **`--install`（Windows + winget）**：缺 Tesseract 时 `winget install --id UB-Mannheim.TesseractOCR -e --silent --accept-package-agreements --accept-source-agreements --disable-interactivity`；缺 Ollama 时 `winget install --id Ollama.Ollama ...`；检测到系统 Tesseract 后自动打包；Ollama 服务用 `_spawn_ollama()` 拉起；模型未安装时 `ollama pull <model>`（下载量大、最长 1800s）；最后启用已就绪适配器。非 Windows 或没有 winget 时返回明确手动安装指引（不失败崩溃）。
  - 返回 `{...plan, steps[{step, ok, detail}], install, detail}`；`steps` 记录 `install_ocr / bundle_ocr / install_ollama / start_llm_service / pull_model / enable_adapters`。
  - `ensure_llm_server()` 的启动逻辑抽为 `_spawn_ollama(exe, wait_seconds)`（detached `ollama serve`、pid 写 `data/.ollama.pid`、轮询 `/api/tags`）；`ensure_llm_server` 行为不变。
- CLI：`python audit_platform.py local-ai setup [--install] [--model <name>]`；打印每步 `[ok] / [--]`、最终 JSON（ocr / llm / ready / guidance）；全部就绪退出码 0，否则 1。`local-ai status|enable|...|bundle-ocr|start-llm-service|stop-llm-service` 保留。
- 不改变默认 opt-in 原则：只有用户运行 `setup` 且组件实装就绪时才写 `data/local_ai.json`；普通 `start` 不会自动联网安装或下载模型。

## 别人从 GitHub 下载后的路径（README §4.1.12 同步）

1. clone → `python -m pip install -r requirements.txt` → `python audit_platform.py start`：核心平台 / 合成 #10 / 真实数据全部分析可用（OCR / LLM 适配器默认关闭，不影响运行）。
2. 想启用本机 OCR / 本地模型：`python audit_platform.py local-ai setup`（已有 Tesseract / Ollama 时自动打包 + 拉起 + 启用）；或 `python audit_platform.py local-ai setup --install`（Windows 用 winget 自动安装缺失组件并 `ollama pull` 配置模型）。
3. `setup` 后再 `python audit_platform.py start`：平台自动拉起并管理 loopback Ollama；OCR 用内置 `runtime/tesseract`；`stop` 关闭平台自启服务。

## 验证

- 本机（OCR 已内置、Ollama 已装、`qwen2.5:1.5b` 已拉取）：`python audit_platform.py local-ai setup` 退出码 0，输出 `Local AI setup complete: OCR and local LLM are ready.`，steps：`bundle_ocr` already bundled、`start_llm_service` reused、`pull_model` installed、`enable_adapters` OCR enabled=True / LLM enabled=True；`setup_plan()` 字段齐全。
- unittest 39/39：test_07 增 `_la.setup_plan()` 断言（`model/ocr/llm/ready/actions/guidance` 键、ocr `ready/enabled/bundled/system_available`、llm `ready/enabled/ollama_installed/model_installed`、guidance `ocr/llm`）；测试仍强制 `AAF_LOCAL_AI_OCR=0` / `AAF_LOCAL_AI_LLM=0`，不触发安装 / 服务副作用（`setup_plan` 只读）。
- `ast.parse`、`node --check`、CJK/BOM 扫描通过；版本 **0.24.0 / `AAF/0.24`**；ENGINE_VERSION 仍 10；27 sheets；合成 #10 与全部固定口径不变。

## 边界

- `--install` 仅 Windows + winget 自动安装；macOS / Linux 或没有 winget 时只给出手动命令（brew / apt / ollama.com）。自动安装与 `ollama pull` 需要网络与管理员/用户权限，下载体积大（Tesseract 安装包、Ollama 安装包、模型 1 GB 级），默认不执行，必须由用户显式 `--install`。
- `runtime/tesseract`、Ollama 程序 / 模型、`data/local_ai.json` 仍是每台机器本机状态（`.gitignore`），不在 GitHub 仓库内；`setup` 负责在新机器重建它们。
- 模型输出仍仅 assistive 建议（不是审计证据、不进 facts / 候选 / 结论）；法域本地化按用户要求暂不做；不签字、不是审计意见。
