# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Final acceptance gate (GOAL M10.2): live version, synthetic demo fixed numbers, artefacts, clean workspace.

Read-only. Run: python tools/final_acceptance.py [--allow-dirty]
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import __version__ as APP_VERSION  # noqa: E402

BASE = "http://127.0.0.1:8765"


def get(path: str):
    with urllib.request.urlopen(BASE + path, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-dirty", action="store_true")
    args = ap.parse_args()
    results: list[dict] = []

    def chk(name: str, ok: bool, detail) -> None:
        results.append({"name": name, "ok": bool(ok), "detail": detail})

    health = get("/api/health")
    chk("live /api/health version == app version", health.get("version") == APP_VERSION, f"{health.get('version')} vs {APP_VERSION}")
    chk("live /api/health status ok", health.get("status") == "ok", health.get("status"))
    info = get("/api/info")
    chk("/api/info version == app version", info.get("version") == APP_VERSION, info.get("version"))
    engs = get("/api/engagements")["engagements"]
    chk("synthetic engagements == 1", len(engs) == 1, [e.get("id") for e in engs])
    demo_id = engs[0]["id"] if len(engs) == 1 else None
    if demo_id is None:
        print(json.dumps({"ok": False, "app_version": APP_VERSION, "checks": results}, indent=1, ensure_ascii=False))
        return 1
    ov = get(f"/api/engagements/{demo_id}/overview")
    st = ov["stats"]
    chk("synthetic demo workpapers == 43", st.get("workpapers") == 43, st.get("workpapers"))
    chk("synthetic demo documents == 48", st.get("documents") == 48, st.get("documents"))
    chk("synthetic demo artifacts == 26", st.get("artifacts") == 26, st.get("artifacts"))
    chk("synthetic demo evidence == 135", st.get("evidence") == 135, st.get("evidence"))
    agg = ov.get("aggregate") or {}
    chk("synthetic demo aggregate profit overstatement == 306600", agg.get("profit_overstatement") == 306600.0, agg.get("profit_overstatement"))
    chk("synthetic demo assets net overstatement == 101600", agg.get("assets_net_overstatement") == 101600.0, agg.get("assets_net_overstatement"))
    chk("synthetic demo liabilities understatement == 205000", agg.get("liabilities_net_understatement") == 205000.0, agg.get("liabilities_net_understatement"))
    chk("synthetic demo aggregate identity holds", agg.get("identity_holds") is True, agg.get("identity_holds"))
    chk("synthetic demo status awaiting_partner_decision", ov["engagement"]["status"] == "awaiting_partner_decision", ov["engagement"]["status"])
    prog = get(f"/api/engagements/{demo_id}/programme")
    chk("synthetic demo procedures == 179", len(prog.get("procedures") or []) == 179, len(prog.get("procedures") or []))
    arts = get(f"/api/engagements/{demo_id}/artifacts")["artifacts"]
    chk("synthetic demo artifact list == 26", len(arts) == 26, len(arts))
    folder = ROOT / "artifacts" / f"engagement_{demo_id}"
    files = sorted(p for p in folder.iterdir() if p.is_file()) if folder.is_dir() else []
    chk(f"artifacts/engagement_{demo_id} files == 26", len(files) == 26, len(files))
    home = get("/api/home")
    real = home.get("real_engagements") or []
    drafts = home.get("drafts") or []
    chk("no leftover real engagements / drafts", len(real) == 0 and len(drafts) == 0, {"real": len(real), "drafts": len(drafts)})
    conn = sqlite3.connect(str(ROOT / "data" / "audit_firm.db"))
    try:
        counts = {}
        for tbl in ("workpapers", "documents", "artifacts", "evidence", "engagements"):
            counts[tbl] = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        counts["entry_engagements"] = conn.execute("SELECT COUNT(*) FROM entry_engagements").fetchone()[0]
        counts["entry_drafts"] = conn.execute("SELECT COUNT(*) FROM entry_drafts").fetchone()[0]
    finally:
        conn.close()
    chk("DB counts: 43 WP / 48 documents / 26 artifacts / 135 evidence / 1 engagement / 0 real / 0 drafts",
        (counts["workpapers"], counts["documents"], counts["artifacts"], counts["evidence"], counts["engagements"],
         counts["entry_engagements"], counts["entry_drafts"]) == (43, 48, 26, 135, 1, 0, 0), counts)
    status_lines = subprocess.run(["git", "status", "--porcelain"], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip().splitlines()
    dirty = [x for x in status_lines if x.strip()]
    if args.allow_dirty:
        chk("workspace clean (checked after commit; --allow-dirty pre-commit run)", True, f"dirty entries now: {len(dirty)}")
    else:
        chk("workspace clean (git status --porcelain empty)", len(dirty) == 0, dirty[:5])
    head = subprocess.run(["git", "log", "-1", "--oneline"], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
    results.append({"name": "HEAD", "ok": True, "detail": head})
    ok = all(r["ok"] for r in results)
    print(json.dumps({"ok": ok, "app_version": APP_VERSION, "head": head, "checks": results}, indent=1, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
