# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""One-step launcher for the Partner Command Center (Windows-friendly).

Usage:
    python audit_platform.py start    # start the local server in the background and open the browser
    python audit_platform.py stop     # stop whatever is listening on 127.0.0.1:8765
    python audit_platform.py status   # print whether the platform is running

The desktop shortcuts simply call this script, so non-technical users can
double-click the Start / Stop shortcut files instead of typing commands.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
HOST = "127.0.0.1"
PORT = 8765
URL = f"http://{HOST}:{PORT}/"
HEALTH_URL = f"{URL}api/health"
DATA_DIR = BASE_DIR / "data"
PID_FILE = DATA_DIR / ".platform.pid"
LOG_FILE = DATA_DIR / "platform.log"


def healthy(timeout: float = 1.0) -> bool:
    """Return True only if our own audit server answers the health check."""
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        return payload.get("status") == "ok" and payload.get("service") == "autonomous-audit-firm"
    except Exception:
        return False


def port_open() -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(0.5)
    try:
        sock.connect((HOST, PORT))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def listening_pids() -> set[str]:
    """Find processes listening on the platform port (Windows netstat)."""
    try:
        out = subprocess.run(
            ["netstat", "-ano", "-p", "tcp"],
            capture_output=True,
            text=True,
            errors="replace",
        ).stdout
    except Exception:
        return set()
    pids: set[str] = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 5 or parts[0].upper() != "TCP" or parts[3].upper() != "LISTENING":
            continue
        local = parts[1]
        if local.rsplit(":", 1)[-1] == str(PORT):
            pids.add(parts[-1])
    return pids


def _open_browser() -> None:
    if os.environ.get("AUDIT_PLATFORM_NO_BROWSER") == "1":
        return
    try:
        webbrowser.open(URL)
    except Exception:
        pass


def _ensure_local_llm(verbose: bool = True) -> None:
    """Start the loopback local LLM service when the opt-in local LLM adapter is enabled."""
    try:
        from app import local_ai
        if local_ai.llm_enabled():
            res = local_ai.ensure_llm_server()
            if verbose:
                print("Local LLM service: " + str(res.get("detail", "")))
    except Exception as exc:  # noqa: BLE001 - never block platform start
        if verbose:
            print(f"Local LLM service: not started ({str(exc)[:120]})")


def _stop_local_llm(verbose: bool = True) -> None:
    try:
        from app import local_ai
        res = local_ai.stop_llm_server()
        if verbose and res.get("stopped"):
            print("Local LLM service: " + str(res.get("detail", "")))
    except Exception:  # noqa: BLE001
        pass


def start() -> int:
    if healthy():
        print("Audit platform is already running. Opening the browser...")
        _open_browser()
        return 0
    if port_open():
        print(f"Port {PORT} is in use by another program. Cannot start.")
        return 1

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    log_handle = open(LOG_FILE, "ab")
    def _spawn() -> subprocess.Popen:
        flags = 0
        if os.name == "nt":
            base_flags = subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "DETACHED_PROCESS", 0)
            breakaway = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
            if breakaway:
                try:
                    return subprocess.Popen(
                        [sys.executable, "-m", "app.server", "--host", HOST, "--port", str(PORT)],
                        cwd=str(BASE_DIR), stdin=subprocess.DEVNULL, stdout=log_handle, stderr=subprocess.STDOUT,
                        creationflags=base_flags | breakaway, close_fds=True,
                    )
                except OSError:
                    pass
            flags = base_flags
        return subprocess.Popen(
            [sys.executable, "-m", "app.server", "--host", HOST, "--port", str(PORT)],
            cwd=str(BASE_DIR), stdin=subprocess.DEVNULL, stdout=log_handle, stderr=subprocess.STDOUT,
            creationflags=flags, close_fds=True,
        )

    try:
        proc = _spawn()
    finally:
        log_handle.close()
    PID_FILE.write_text(str(proc.pid), encoding="utf-8")

    deadline = time.time() + 25
    while time.time() < deadline:
        if healthy(timeout=0.8):
            print("Audit platform started. Opening the browser...")
            _ensure_local_llm()
            _open_browser()
            return 0
        if proc.poll() is not None:
            print("Server failed to start. See data\\platform.log")
            return 1
        time.sleep(0.4)
    print("Server startup timed out. See data\\platform.log")
    return 1


def stop() -> int:
    pids = listening_pids()
    if not pids:
        if PID_FILE.exists():
            PID_FILE.unlink(missing_ok=True)
        print("Audit platform is not running.")
        return 0
    for pid in pids:
        subprocess.run(["taskkill", "/PID", pid, "/T", "/F"], capture_output=True)
    deadline = time.time() + 10
    while time.time() < deadline and port_open():
        time.sleep(0.3)
    if PID_FILE.exists():
        PID_FILE.unlink(missing_ok=True)
    if port_open():
        print("Stop failed. Please run the Stop shortcut again.")
        return 1
    print("Audit platform stopped.")
    _stop_local_llm()
    return 0


def status() -> int:
    if healthy():
        print(f"Audit platform is running: {URL}")
        try:
            from app import local_ai
            st = local_ai.status()
            llm = st.get("llm") or {}
            ocr = st.get("ocr") or {}
            print(f"Local OCR: enabled={bool(ocr.get('enabled'))} available={bool(ocr.get('available'))} engine={ocr.get('engine')} {ocr.get('version', '')}".rstrip())
            print(f"Local LLM: enabled={bool(llm.get('enabled'))} available={bool(llm.get('available'))} model={llm.get('model')} "
                  f"reachable={bool(llm.get('reachable'))} managed_by_platform={bool(llm.get('managed_by_platform'))}")
        except Exception:  # noqa: BLE001
            pass
        return 0
    print("Audit platform is not running.")
    return 1


def local_ai_cli() -> int:
    """Inspect or toggle the optional local AI adapters (Tesseract OCR / loopback Ollama)."""
    from app import local_ai

    args = [a.strip().lower() for a in sys.argv[2:]]
    action = args[0] if args else "status"
    if action in ("enable", "on"):
        local_ai.save_config(ocr=True, llm=True)
        print("Local AI adapters enabled (OCR + LLM).")
    elif action in ("disable", "off"):
        local_ai.save_config(ocr=False, llm=False)
        print("Local AI adapters disabled.")
    elif action == "enable-ocr":
        local_ai.save_config(ocr=True)
        print("Local OCR enabled.")
    elif action == "disable-ocr":
        local_ai.save_config(ocr=False)
        print("Local OCR disabled.")
    elif action == "enable-llm":
        model = sys.argv[3].strip() if len(sys.argv) > 3 else None
        local_ai.save_config(llm=True, model=model)
        print("Local LLM enabled" + (f" (model {model})" if model else "") + ".")
    elif action == "disable-llm":
        local_ai.save_config(llm=False)
        print("Local LLM disabled.")
    elif action == "model":
        if len(sys.argv) < 4:
            print("Usage: python audit_platform.py local-ai model <ollama-model>")
            return 2
        local_ai.save_config(model=sys.argv[3])
        print(f"Local LLM model set to {sys.argv[3]}.")
    elif action == "bundle-ocr":
        res = local_ai.bundle_ocr()
        print(str(res.get("detail", "")))
        if res.get("ok"):
            print(json.dumps(local_ai.status()["ocr"], indent=2, ensure_ascii=False))
        return 0 if res.get("ok") else 1
    elif action == "setup":
        raw = [a.strip() for a in sys.argv[2:]]
        install = any(a.lower() in ("--install", "--yes", "-y") for a in raw)
        model_arg = None
        for i, a in enumerate(raw):
            if a.lower() == "--model" and i + 1 < len(raw):
                model_arg = raw[i + 1]
        res = local_ai.setup_local_ai(install=install, model=model_arg)
        print(str(res.get("detail", "")))
        for s in res.get("steps") or []:
            print(("  [ok] " if s["ok"] else "  [--] ") + f"{s['step']}: {s['detail']}")
        print(json.dumps({"model": res.get("model"), "ocr": res.get("ocr"), "llm": res.get("llm"),
                          "ready": res.get("ready"), "guidance": res.get("guidance")}, indent=2, ensure_ascii=False))
        return 0 if res.get("ready") else 1
    elif action == "start-llm-service":
        res = local_ai.ensure_llm_server()
        print(str(res.get("detail", "")))
        print(json.dumps(local_ai.status()["llm"], indent=2, ensure_ascii=False))
        return 0 if res.get("reachable") else 1
    elif action == "stop-llm-service":
        res = local_ai.stop_llm_server()
        print(str(res.get("detail", "")))
        return 0 if not res.get("stopped") or res.get("stopped") else 1
    elif action not in ("status", "show", "info"):
        print("Usage: python audit_platform.py local-ai status | enable | disable | enable-ocr | disable-ocr | "
              "enable-llm [model] | disable-llm | model <name> | setup [--install] [--model <name>] | bundle-ocr | start-llm-service | stop-llm-service")
        return 2
    print(json.dumps(local_ai.status(), indent=2, ensure_ascii=False))
    return 0


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    command = (sys.argv[1] if len(sys.argv) > 1 else "start").strip().lower()
    if command in ("local-ai", "local_ai", "localai"):
        return local_ai_cli()
    actions = {"start": start, "stop": stop, "status": status}
    if command not in actions:
        print("Usage: python audit_platform.py start | stop | status | local-ai status|enable|disable|enable-ocr|enable-llm")
        return 2
    return actions[command]()


if __name__ == "__main__":
    sys.exit(main())
