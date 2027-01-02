#!/usr/bin/env python3
# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Public copy watch: search GitHub public code for distinctive project markers.

This is a heuristic lead generator, not proof of copying or legal advice. It searches
public repositories indexed by GitHub code search, skips the home repository and forks,
and opens a single issue assigned to the repository owner when matches are found.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
DEFAULT_MARKERS = [
    "Autonomous Audit Firm",
    "Northstar Precision Industries Ltd",
    "_modality_context",
    "NPIL - Revenue 2025",
]


def _headers() -> dict[str, str]:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    return {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}" if token else "",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "autonomous-audit-firm-copy-watch",
    }


def _request(method: str, url: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = _headers()
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            payload = json.loads(raw or "{}")
        except json.JSONDecodeError:
            payload = {"message": raw[:500]}
        return exc.code, payload


def _markers() -> list[str]:
    raw = os.environ.get("COPY_WATCH_MARKERS", "").strip()
    if raw:
        values = [line.strip() for line in raw.splitlines() if line.strip()]
        if values:
            return values[:10]
    return DEFAULT_MARKERS


def _search(marker: str) -> tuple[list[dict], str | None]:
    # Exact phrase search; GitHub code search syntax accepts quoted phrases.
    q = f'"{marker}"'
    url = f"{API}/search/code?{urllib.parse.urlencode({'q': q, 'per_page': 20})}"
    status, payload = _request("GET", url)
    if status != 200:
        return [], f"search for {marker!r} returned HTTP {status}: {str(payload.get('message', ''))[:180]}"
    return list(payload.get("items") or []), None


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if not token or "/" not in repo:
        print("GITHUB_TOKEN and GITHUB_REPOSITORY are required", file=sys.stderr)
        return 2
    owner = repo.split("/", 1)[0]
    hits: dict[str, dict] = {}
    warnings: list[str] = []
    for marker in _markers():
        items, warning = _search(marker)
        if warning:
            warnings.append(warning)
            print(f"::warning::{warning}")
        for item in items:
            repository = item.get("repository") or {}
            full_name = str(repository.get("full_name") or "")
            if not full_name or full_name.lower() == repo.lower():
                continue
            if repository.get("fork"):
                continue  # legitimate forks/mirrors are not reported; review manually if needed
            entry = hits.setdefault(full_name, {"url": str(repository.get("html_url") or f"https://github.com/{full_name}"), "markers": set(), "paths": []})
            entry["markers"].add(marker)
            path = str(item.get("path") or "")
            if path and len(entry["paths"]) < 8:
                entry["paths"].append(path)
        time.sleep(2.1)  # stay well inside GitHub search rate limits
    if not hits:
        print("No public copy candidates found.")
        return 0

    # One rolling issue per repository to avoid duplicates, assigned to the owner so GitHub notifies them.
    for full_name in sorted(hits):
        title = f"[copy-watch] Possible public copy: {full_name}"
        status, payload = _request("GET", f"{API}/repos/{repo}/issues?state=open&per_page=100")
        if status == 200:
            existing = [str(i.get("title") or "") for i in payload if isinstance(i, dict)]
            if title in existing:
                print(f"Open issue already exists for {full_name}; skipping duplicate.")
                continue
        entry = hits[full_name]
        lines = [
            "Automated public-code search found a repository containing distinctive markers from this project.",
            "",
            "**This is a heuristic lead, not proof of copying, and not legal advice.** Review the repository and check whether it complies with the project license (BSL 1.1; production use requires a commercial license).",
            "",
            f"- Repository: {entry['url']}",
            "- Markers: " + ", ".join(f"`{m}`" for m in sorted(entry["markers"])),
        ]
        if entry["paths"]:
            lines.append("- Example paths: " + ", ".join(f"`{p}`" for p in entry["paths"][:6]))
        lines += [
            "",
            "### Next step (human review)",
            "1. Confirm it is not a legitimate fork/mirror or allowlisted copy.",
            "2. Check whether it offers production use without a commercial license.",
            "3. Preserve evidence (URL, commit, timestamp) before any takedown request; do not file a false DMCA notice.",
        ]
        status, payload = _request("POST", f"{API}/repos/{repo}/issues", {
            "title": title,
            "body": "\n".join(lines),
            "assignees": [owner],
        })
        if status in (200, 201):
            print(f"Opened issue: {title}")
        else:
            print(f"::warning::Could not open issue for {full_name}: HTTP {status} {str(payload.get('message', ''))[:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
