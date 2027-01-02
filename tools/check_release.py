# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Release consistency checker (GOAL M10.1): version strings, docs sync, English-only UI code, UTF-8 no BOM.

Read-only. Run: python tools/check_release.py
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import __version__ as APP_VERSION  # noqa: E402

CJK = re.compile(r"[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\ufe30-\ufe4f]")
TEXT_EXTS = {".py", ".md", ".js", ".css", ".html", ".json", ".txt", ".bat", ".csv"}


def main() -> int:
    checks: list[tuple[str, bool, str]] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))

    ver = str(APP_VERSION)
    major_minor = ".".join(ver.split(".")[:2]) if len(ver.split(".")) >= 3 else ver
    chk("app.__version__ format", bool(re.fullmatch(r"\d+\.\d+\.\d+", ver)), ver)
    init_t = (ROOT / "app/__init__.py").read_text(encoding="utf-8")
    chk("app/__init__ version literal", f'__version__ = "{ver}"' in init_t, ver)
    for rel, pat in (("app/server.py", [f'"version": "{ver}"']), ("app/mcp_server.py", [f'"version": "{ver}"']),
                     ("app/service.py", [f'"version": "{ver}"'])):
        t = (ROOT / rel).read_text(encoding="utf-8")
        chk(f"{rel} version", all(p in t for p in pat), ver)
    srv = (ROOT / "app/server.py").read_text(encoding="utf-8")
    chk("HTTP server_version header matches major.minor", f'server_version = "AAF/{major_minor}"' in srv, f"AAF/{major_minor}")
    health_ver = re.search(r'"status": "ok", "service": "autonomous-audit-firm", "version": "([^"]+)"', srv)
    chk("health endpoint version", bool(health_ver and health_ver.group(1) == ver), health_ver.group(1) if health_ver else "missing")
    # docs sync
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    chk("AGENTS.md snapshot version", f"v{ver}）" in agents, ver)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    chk("README.md version entry", f"- `{ver}` —" in readme, ver)
    go = (ROOT / "tasks/GOAL.md").read_text(encoding="utf-8")
    done = len(re.findall(r"^- \[x\] M", go, re.M))
    total = len(re.findall(r"^- \[[ x]\] M", go, re.M))
    chk("GOAL checklist present", total == 47, f"{done}/{total} checked")
    # docs referenced in memory/decisions exist
    dec = (ROOT / "memory/decisions.md").read_text(encoding="utf-8")
    missing = []
    for m in re.finditer(r"\]\(\.\./(docs/decisions/[^)]+)\)", dec):
        if not (ROOT / m.group(1)).exists():
            missing.append(m.group(1))
    chk("ADR links resolve", not missing, ", ".join(missing[:5]))
    # English-only UI/backend and no BOM
    cjk_hits = []
    for folder, pat in (("app", "*.py"), ("web", "*.*")):
        for f in (ROOT / folder).glob(pat):
            if f.is_file() and f.suffix.lower() in TEXT_EXTS:
                if CJK.search(f.read_text(encoding="utf-8", errors="replace")):
                    cjk_hits.append(str(f.relative_to(ROOT)))
    chk("app/ and web/ contain no CJK", not cjk_hits, ", ".join(cjk_hits[:5]))
    bom_hits = []
    for f in ROOT.rglob("*"):
        if not f.is_file() or any(part in f.parts for part in (".git", "__pycache__", "artifacts", "data", "runtime", "node_modules")):
            continue
        if f.suffix.lower() in TEXT_EXTS and f.stat().st_size > 0 and f.read_bytes()[:3] == b"\xef\xbb\xbf":
            bom_hits.append(str(f.relative_to(ROOT)))
    chk("UTF-8 without BOM", not bom_hits, ", ".join(bom_hits[:5]))
    # live service version if running
    live = None
    try:
        with urllib.request.urlopen("http://127.0.0.1:8765/api/health", timeout=2) as resp:
            live = json.loads(resp.read().decode("utf-8")).get("version")
    except Exception:
        live = None
    chk("live /api/health version (if running)", (live is None) or (live == ver), f"live={live or 'not running'} expected={ver}")
    print(json.dumps({"app_version": ver, "ok": all(c[1] for c in checks),
                      "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in checks]}, indent=1, ensure_ascii=False))
    return 0 if all(c[1] for c in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
