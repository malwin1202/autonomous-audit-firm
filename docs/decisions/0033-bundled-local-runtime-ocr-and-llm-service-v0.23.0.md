# ADR 0033 — v0.23.0：平台内置/自管理本地运行时（Ollama 自动启停、复用 + 内置 Tesseract OCR 运行时）

- 日期：2026-12-30
- 状态：Accepted
- 背景：用户问"Ollama 运行是什么，不能让他内置进无人审计师事务所系统里面吗"，随后补充"其他OCR也是，如果可以内置就内置，这样就不用电脑本机再开别的东西了"。v0.22.0 的本地 LLM 适配器需要本机另有一个 `ollama serve` 后台进程（之前由我手动 `Start-Process` 启动），平台停止后它仍在运行；对用户来说就是"还要先开 Ollama"。本轮把本地模型服务的生命周期并入平台：`audit_platform.py start` 在本地 LLM 适配器启用时自动启动 loopback Ollama；`stop` 关闭由平台启动的服务；若已有外部 Ollama 在跑则直接复用、停止时不杀它。

## A. 本地模型服务管理（Ollama，`app/local_ai.py` + `audit_platform.py`）

- `ollama_path()`：按 `AAF_OLLAMA_PATH` → `PATH` → `%LOCALAPPDATA%\Programs\Ollama\ollama.exe` / `C:\Program Files\Ollama\ollama.exe` / unix 路径定位本机 Ollama 可执行文件。
- `ensure_llm_server(wait_seconds=12)`：
  - 先探测 loopback `{ollama_url}/api/tags`；可达 → `{started: false, reachable: true, detail: "already running (reused)"}`（不重复启动）。
  - 仅在 LLM 适配器启用（`data/local_ai.json` 或 `AAF_LOCAL_AI_LLM=1`）且 `ollama_url` 为 loopback 时才自动启动；非 loopback 不自动启动（避免把客户数据引向远端）。
  - 用 `subprocess.Popen([ollama, "serve"], cwd=ROOT, stdin/stdout/stderr=DEVNULL, close_fds=True, creationflags=CREATE_NO_WINDOW|DETACHED_PROCESS|CREATE_NEW_PROCESS_GROUP)` 启动独立后台进程；pid 写入 `data/.ollama.pid`（加入 `.gitignore`）；轮询 `/api/tags` 最多 25 秒确认可达。
  - 未启用 / 未安装 Ollama 时返回说明文本，不抛异常。
- `managed_llm_pid()`：读取 `data/.ollama.pid` 并检查进程是否存活（Windows `OpenProcess` + `GetExitCodeProcess` == STILL_ACTIVE；unix `os.kill(pid, 0)`）；失效则清理 pid 文件。
- `stop_llm_server()`：只停止**由平台启动**且 pid 存活的 Ollama 进程（Windows `taskkill /PID <pid> /T /F`，unix SIGTERM），等待退出并清理 pid 文件；若当前 Ollama 是外部启动（无 pid 文件），什么都不杀。
- `llm_status()` 新增 `ollama_installed`、`ollama_path`、`managed_by_platform`、`pid`；`status()` 新增 `service_management{managed_by_platform, pid_file, note}`；`llm_generate` 在启用但 `/api/tags` 不可达时先 `ensure_llm_server()` 再发请求（即使直接运行 server 模块也能自拉起）。
- `audit_platform.py`：
  - `start()`：平台健康后调用 `_ensure_local_llm()`（LLM 启用时 `ensure_llm_server()`），打印 `Local LLM service: ...`。
  - `stop()`：平台停止后调用 `_stop_local_llm()` → `stop_llm_server()`（仅平台自启的服务）。
  - `status()`：额外打印 `Local OCR: enabled=... available=... engine=...` 与 `Local LLM: enabled=... available=... model=... reachable=... managed_by_platform=...`。
  - `local-ai` CLI 新增 `start-llm-service` / `stop-llm-service` 子命令（也便于手动控制）。

## B. 内置 OCR 运行时（Tesseract，`runtime/tesseract`）

- `BUNDLED_OCR_DIR = ROOT / "runtime" / "tesseract"`（`runtime/` 加入 `.gitignore`，本机运行时副本不提交 Git）。
- `bundle_ocr(source=None)`：从本机已安装的 Tesseract 复制最小运行时到 `runtime/tesseract/`：`tesseract.exe`、同目录全部 `.dll`、`tessdata/eng.traineddata` + `tessdata/osd.traineddata`、`tessdata/configs`、`tessdata/tessconfigs`；本机结果 **86 files / 173.7 MB**；返回 `{ok, detail, source, target, files, bytes, languages}`。CLI：`python audit_platform.py local-ai bundle-ocr`。
- `tesseract_path()` 优先级：`AAF_TESSERACT_PATH` 环境变量 → **内置 `runtime/tesseract`**（要求 `tessdata/eng.traineddata` 存在）→ `shutil.which("tesseract")` → 系统安装候选路径。`_system_tesseract_path()` 单独用于 bundle 源 / status 展示。
- `status()["ocr"]` 新增 `bundled`、`bundled_path`、`system_path`；`privacy` 文案注明优先使用 `runtime/tesseract` 副本。OCR 仍为按需调用（无常驻进程，不需要"开"任何东西）；bundled 后用内置 exe 验证 OCR（`INV-2041` / `12,500` 正确识别）。
- 本机原系统安装（`C:\Program Files\Tesseract-OCR`，237.9 MB）只作为 bundle 来源；之后平台 OCR 使用 `D:\Projects\autonomous-audit-firm\runtime\tesseract\tesseract.exe`。换机器时可重新 `bundle-ocr` 或沿用系统安装 / env 指定。
- **Ollama 不整体复制**：Ollama 程序目录约 3.8 GB、模型约 1.3 GB，复制进项目会显著膨胀且无必要；它已由平台 `start` 自动拉起、复用、`stop` 关闭（见 A 节），用户无需手动开 Ollama（Ollama 二进制 / 模型仍为本机安装组件）；如未来需要完全脱离系统安装，可再评估打包裁剪版推理运行时。

## 验证

- 杀死全部 Ollama 进程（`/api/tags` 不可达）→ `python audit_platform.py start`：输出 `Local LLM service started by the platform (ollama serve, loopback only)`；`GET /api/local-ai/status` → `llm.enabled=True / reachable=True / available=True / managed_by_platform=True / pid=<pid> / model=qwen2.5:1.5b`；`python audit_platform.py status` 显示 managed_by_platform=True。
- `python audit_platform.py stop`：输出 `Local LLM service: Platform-started local LLM service stopped.`；随后 `/api/tags` 不可达（平台启动的 Ollama 已关闭）。
- 再次 `python audit_platform.py start`（Ollama 为冷启动）→ live 冒烟：扫描发票 PDF / PNG OCR 121 字符 → document facts 12,500 → 抽样 `JV-1003` 匹配扫描发票（vouched 1 / gap 2）；本地 LLM（qwen2.5:1.5b，冷启动）生成 `{document_type: invoice, summary: "TAX INVOICE for USD 12,500.00 due 15 March 2025, 7.5% interest rate", key_fields: [INV-2041, 15 March 2025, USD 12,500.00, 7.5%]}`；XBRL 13/13；27 sheets；memo 正常；清理测试数据后 `#10` 仍 43 WP / 135 evidence / demo 1 / real 0。
- 若外部已有 Ollama 在跑：`ensure_llm_server()` 复用且 `stop` 不会杀它（由 pid 文件仅记录平台启动的进程保证）。
- 内置 OCR：`python audit_platform.py local-ai bundle-ocr` → `Bundled Tesseract runtime into runtime/tesseract (86 files, 173.7 MB).`；`status()["ocr"]`：`bundled=True`、`path=runtime\tesseract\tesseract.exe`、`system_path=C:\Program Files\Tesseract-OCR\tesseract.exe`；用内置 exe 对扫描图片 OCR → 文本含 `INV-2041` / `12,500`（meta `ocr_engine tesseract / ocr_version 5.4.0.20240606`）。
- unittest 39/39：test_07 `/api/local-ai/status` 断言扩展 `managed_by_platform` 与 `service_management.note` 含 "auto-starts"；测试顶部仍强制 `AAF_LOCAL_AI_OCR=0` / `AAF_LOCAL_AI_LLM=0`（不触发服务管理）；`ast.parse`、`node --check`、CJK/BOM 扫描通过。版本 **0.23.0 / `AAF/0.23`**（ENGINE_VERSION 仍 10；27 sheets；分析口径不变）。

## 边界

- **OCR 运行时已内置**到项目 `runtime/tesseract/`（173.7 MB，`.gitignore` 忽略，不提交 Git；平台优先使用它，不再依赖系统 Tesseract 安装，也无需启动任何 OCR 服务）。换机器可 `python audit_platform.py local-ai bundle-ocr` 从已装 Tesseract 重新打包，或直接使用系统安装 / `AAF_TESSERACT_PATH`。
- **Ollama 二进制（约 3.8 GB）与模型（约 1.3 GB）仍是本机安装组件**，未复制进项目（体积原因）；"内置"体现在：平台启动时自动拉起服务、复用已有服务、状态可见、停止时关闭自启服务，用户不再需要手动开 Ollama。换机器仍需安装 Ollama 并拉取模型（或关闭 LLM 适配器，平台其余功能不受影响）。
- 本地模型输出仍仅 assistive 建议（不是审计证据、不进 facts / 候选 / 结论）；法域本地化按用户要求暂不做；不签字、不是审计意见；合成 #10 与所有固定口径不变。
