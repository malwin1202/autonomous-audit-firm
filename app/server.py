# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Local HTTP API + static web app server (standard library only)."""
from __future__ import annotations

import argparse
import base64
import io
import json
import mimetypes
import re
import sys
import threading
import traceback
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from . import db, entry, exports, ingest, local_ai, pipeline, real_analytics, service

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"


class ServerState:
    lock = threading.Lock()
    db_path: Path | None = None


def _connect():
    conn = db.connect(ServerState.db_path) if ServerState.db_path else db.connect()
    return conn


def _api_info() -> dict[str, Any]:
    return {
        "name": "Autonomous Audit Firm — Partner Command Center",
        "version": "2.8.10",
        "data_classification": "Synthetic / non-production",
        "automation_level": "L4 — automated audit procedures with human partner review and decision gate",
        "framework": "IFRS Accounting Standards",
        "audit_standard": "International Standards on Auditing (ISA)",
        "mcp": {
            "transport": "stdio",
            "command": "python",
            "args": ["-m", "app.mcp_server"],
            "env": {"PYTHONPATH": "<project root>"},
            "safety": "All data is synthetic; write tools must be called explicitly; MCP cannot sign reports.",
            "tools": [
                "engagement_list", "engagement_overview", "engagement_seed", "stage_run", "pipeline_run",
                "materiality_get", "workpapers_list", "workpaper_get", "exceptions_list", "evidence_get",
                "statements_get", "review_pack_get", "audit_log_verify", "partner_decision_record",
                "pbc_list", "controls_list", "je_analysis_get", "scorecard_get", "methodology_get", "isa_compliance_get",
                "ifrs_compliance_get", "programme_get", "planning_checklists_get", "completion_checklists_get",
                "sampling_tools_get", "supporting_workpapers_get",
            ],
        },
    }


class AuditHandler(BaseHTTPRequestHandler):
    server_version = "AAF/2.8"

    # ------------------------------------------------------------------ utils
    def log_message(self, fmt: str, *args: Any) -> None:  # quieter console
        if getattr(self.server, "verbose", False):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, status: int, body: bytes, content_type: str, extra_headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _error(self, status: int, message: str, **extra: Any) -> None:
        self._json(status, {"error": message, **extra})

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        if length > 2_000_000:
            raise ValueError("Request body too large")
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"Invalid JSON body: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        return data

    def _path(self) -> str:
        return urlparse(self.path).path.rstrip("/") or "/"

    # ---------------------------------------------------------------- verbs
    def do_OPTIONS(self) -> None:
        self._send(204, b"", "text/plain", {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, PATCH, DELETE, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type",
        })

    def do_GET(self) -> None:
        path = self._path()
        try:
            if path == "/api/health":
                self._json(200, {"status": "ok", "service": "autonomous-audit-firm", "version": "2.8.10"})
                return
            if path == "/api/info" or path == "/api/mcp-info":
                self._json(200, _api_info())
                return
            if path == "/api/local-ai/status":
                self._json(200, local_ai.status())
                return
            if path == "/api/home":
                conn = _connect()
                try:
                    self._json(200, entry.home_summary(conn))
                finally:
                    conn.close()
                return
            if path == "/api/entry/templates/pbc-pack":
                self._send(200, entry.template_pack(), "application/zip", {
                    "Content-Disposition": 'attachment; filename="PBC_templates.zip"',
                })
                return
            m_entry = re.fullmatch(r"/api/entry/engagements/(\d+)", path)
            if m_entry:
                conn = _connect()
                try:
                    self._json(200, {"engagement": entry.get_entry_engagement(conn, int(m_entry.group(1)))})
                finally:
                    conn.close()
                return
            m_entry = re.fullmatch(r"/api/entry/engagements/(\d+)/analytics", path)
            if m_entry:
                qs = parse_qs(urlparse(self.path).query)
                refresh = str((qs.get("refresh") or ["0"])[0]).lower() in ("1", "true", "yes")
                conn = _connect()
                try:
                    data = real_analytics.get_analytics(conn, int(m_entry.group(1)), refresh=refresh)
                    self._json(200, {"analytics": data})
                finally:
                    conn.close()
                return
            m_entry = re.fullmatch(r"/api/entry/engagements/(\d+)/analytics\.xlsx", path)
            if m_entry:
                conn = _connect()
                try:
                    data = real_analytics.get_analytics(conn, int(m_entry.group(1)), refresh=False)
                    body = real_analytics.workbook_bytes(data)
                    self._send(200, body, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", {
                        "Content-Disposition": 'attachment; filename="Real_Data_Analytics.xlsx"',
                    })
                finally:
                    conn.close()
                return
            m_entry = re.fullmatch(r"/api/entry/engagements/(\d+)/report-drafts\.docx", path)
            if m_entry:
                conn = _connect()
                try:
                    data = real_analytics.get_analytics(conn, int(m_entry.group(1)), refresh=False)
                    body = real_analytics.report_drafts_docx(data)
                    self._send(200, body, "application/vnd.openxmlformats-officedocument.wordprocessingml.document", {
                        "Content-Disposition": 'attachment; filename="Report_Drafts_Management_Letter_Representation_Letter_KAM.docx"',
                    })
                finally:
                    conn.close()
                return
            m_entry = re.fullmatch(r"/api/entry/engagements/(\d+)/audit-report-draft\.docx", path)
            if m_entry:
                conn = _connect()
                try:
                    data = real_analytics.get_analytics(conn, int(m_entry.group(1)), refresh=False)
                    body = real_analytics.audit_report_draft_docx(data)
                    self._send(200, body, "application/vnd.openxmlformats-officedocument.wordprocessingml.document", {
                        "Content-Disposition": 'attachment; filename="Audit_Report_Draft_Not_Signed.docx"',
                    })
                finally:
                    conn.close()
                return
            m_entry = re.fullmatch(r"/api/entry/engagements/(\d+)/audit-pack\.zip", path)
            if m_entry:
                conn = _connect()
                try:
                    data = real_analytics.get_analytics(conn, int(m_entry.group(1)), refresh=False)
                    body = real_analytics.audit_pack_zip(data)
                    self._send(200, body, "application/zip", {
                        "Content-Disposition": 'attachment; filename="Audit_Pack_Draft_Not_Signed.zip"',
                    })
                finally:
                    conn.close()
                return
            m_entry = re.fullmatch(r"/api/entry/engagements/(\d+)/memo\.docx", path)
            if m_entry:
                conn = _connect()
                try:
                    data = real_analytics.get_analytics(conn, int(m_entry.group(1)), refresh=False)
                    body = real_analytics.memo_docx(data)
                    self._send(200, body, "application/vnd.openxmlformats-officedocument.wordprocessingml.document", {
                        "Content-Disposition": 'attachment; filename="Shadow_Audit_Findings_Memo.docx"',
                    })
                finally:
                    conn.close()
                return
            m_entry = re.fullmatch(r"/api/entry/engagements/(\d+)/instance\.xbrl", path)
            if m_entry:
                conn = _connect()
                try:
                    data = real_analytics.get_analytics(conn, int(m_entry.group(1)), refresh=False)
                    body = real_analytics.xbrl_instance(data)
                    self._send(200, body, "application/xml; charset=utf-8", {
                        "Content-Disposition": 'attachment; filename="Draft_IFRS_Instance.xbrl"',
                    })
                finally:
                    conn.close()
                return
            m_entry = re.fullmatch(r"/api/entry/engagements/(\d+)/request-letter\.docx", path)
            if m_entry:
                conn = _connect()
                try:
                    data = real_analytics.get_analytics(conn, int(m_entry.group(1)), refresh=False)
                    body = real_analytics.request_letter_docx(data)
                    self._send(200, body, "application/vnd.openxmlformats-officedocument.wordprocessingml.document", {
                        "Content-Disposition": 'attachment; filename="Client_Request_Letter_Outstanding_Items.docx"',
                    })
                finally:
                    conn.close()
                return
            m_entry = re.fullmatch(r"/api/entry/engagements/(\d+)/analytics\.json", path)
            if m_entry:
                conn = _connect()
                try:
                    data = real_analytics.get_analytics(conn, int(m_entry.group(1)), refresh=False)
                    body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
                    self._send(200, body, "application/json; charset=utf-8", {
                        "Content-Disposition": 'attachment; filename="Real_Data_Analytics.json"',
                    })
                finally:
                    conn.close()
                return
            m_entry = re.fullmatch(r"/api/entry/drafts/(\d+)", path)
            if m_entry:
                conn = _connect()
                try:
                    self._json(200, {"draft": entry.get_draft(conn, int(m_entry.group(1)))})
                finally:
                    conn.close()
                return
            if path == "/api/engagements":
                conn = _connect()
                try:
                    self._json(200, {"engagements": service.list_engagements(conn)})
                finally:
                    conn.close()
                return
            m_zip = re.fullmatch(r"/api/engagements/(\d+)/artifacts\.zip", path)
            if m_zip:
                eid = int(m_zip.group(1))
                conn = _connect()
                try:
                    try:
                        exports.refresh_audit_log_artifact(conn, eid)
                    except Exception as exc:
                        self._error(503, f"Audit log snapshot refresh pending: {exc}")
                        return
                    rows = conn.execute(
                        "SELECT filename FROM artifacts WHERE engagement_id=? ORDER BY filename", (eid,)
                    ).fetchall()
                finally:
                    conn.close()
                folder = exports.artifact_dir(eid)
                files = [folder / r["filename"] for r in rows if (folder / r["filename"]).exists()]
                if not files:
                    self._error(404, "No deliverables generated yet")
                    return
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                    for f in files:
                        zf.write(f, arcname=f.name)
                self._send(200, buf.getvalue(), "application/zip", {
                    "Content-Disposition": f'attachment; filename="engagement_{eid}_deliverables.zip"',
                })
                return
            if path.startswith("/api/"):
                self._handle_api_get(path)
                return
            self._serve_static(path)
        except ValueError as exc:
            self._error(400, str(exc))
        except Exception as exc:  # noqa: BLE001 - API boundary
            traceback.print_exc()
            self._error(500, f"Server error: {exc}")

    def do_POST(self) -> None:
        path = self._path()
        try:
            if path == "/api/entry/drafts":
                conn = _connect()
                try:
                    draft = entry.create_draft(conn, self._read_json())
                    self._json(200, {"draft": draft})
                finally:
                    conn.close()
                return
            m = re.fullmatch(r"/api/entry/drafts/(\d+)/files", path)
            if m:
                draft_id = int(m.group(1))
                length = int(self.headers.get("Content-Length", "0") or 0)
                if length <= 0:
                    self._error(400, "Empty upload body")
                    return
                if length > entry.MAX_FILE_BYTES + 1024:
                    self._error(413, "File exceeds the 50 MB limit")
                    return
                data = self.rfile.read(length)
                fname = ""
                hdr = self.headers.get("X-Filename-B64", "")
                if hdr:
                    try:
                        fname = base64.b64decode(hdr + "=" * (-len(hdr) % 4)).decode("utf-8")
                    except Exception:
                        self._error(400, "Invalid X-Filename-B64 header")
                        return
                if not fname:
                    qs = parse_qs(urlparse(self.path).query)
                    fname = unquote((qs.get("filename") or [""])[0])
                if not fname:
                    self._error(400, "Filename required (X-Filename-B64 header or filename query parameter)")
                    return
                conn = _connect()
                try:
                    records = entry.add_upload(conn, draft_id, fname, data)
                    self._json(200, {"uploads": records})
                finally:
                    conn.close()
                return
            m = re.fullmatch(r"/api/entry/drafts/(\d+)/validate", path)
            if m:
                body = self._read_json()
                conn = _connect()
                try:
                    result = entry.validate_draft(conn, int(m.group(1)), lightweight=bool(body.get("lightweight")))
                    self._json(200, {"validation": result, "draft": entry.get_draft(conn, int(m.group(1)))})
                finally:
                    conn.close()
                return
            m = re.fullmatch(r"/api/entry/drafts/(\d+)/commit", path)
            if m:
                body = self._read_json()
                if not body.get("confirm"):
                    self._error(400, "Explicit confirmation is required before creating the engagement")
                    return
                conn = _connect()
                try:
                    eng = entry.commit_draft(conn, int(m.group(1)), body)
                    # Event-driven compute: refreshing analytics right after commit makes results ready without opening the page.
                    try:
                        real_analytics.get_analytics(conn, int(eng["id"]), refresh=True)
                    except Exception:  # noqa: BLE001 - analytics failure must never break a successful commit
                        pass
                    self._json(200, {"engagement": eng})
                finally:
                    conn.close()
                return
            m = re.fullmatch(r"/api/entry/engagements/(\d+)/analytics", path)
            if m:
                body = self._read_json()
                conn = _connect()
                try:
                    data = real_analytics.get_analytics(conn, int(m.group(1)), refresh=True, settings=body or {})
                    self._json(200, {"analytics": data})
                finally:
                    conn.close()
                return
            m = re.fullmatch(r"/api/entry/engagements/(\d+)/candidates/([A-Za-z0-9\-]+)/disposition", path)
            if m:
                body = self._read_json()
                conn = _connect()
                try:
                    out = real_analytics.update_candidate_disposition(conn, int(m.group(1)), m.group(2), body or {})
                    self._json(200, out)
                finally:
                    conn.close()
                return
            m = re.fullmatch(r"/api/entry/engagements/(\d+)/sampling/findings", path)
            if m:
                body = self._read_json()
                conn = _connect()
                try:
                    out = real_analytics.update_sampling_findings(conn, int(m.group(1)), body or {})
                    self._json(200, out)
                finally:
                    conn.close()
                return
            if path == "/api/engagements/seed":
                conn = _connect()
                try:
                    existing = ingest.latest_engagement_id(conn)
                    eid = ingest.ensure_engagement(conn)
                    self._json(200, {"engagement_id": eid, "created": existing is None})
                finally:
                    conn.close()
                return
            if path.startswith("/api/"):
                self._handle_api_post(path)
                return
            self._error(404, "Not found")
        except ValueError as exc:
            self._error(400, str(exc))
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            self._error(500, f"Server error: {exc}")

    # ------------------------------------------------------------- API GET
    def _handle_api_get(self, path: str) -> None:
        m = re.fullmatch(r"/api/artifacts/(\d+)/download", path)
        if m:
            asset_id = int(m.group(1))
            conn = _connect()
            try:
                artifact, filepath = service.get_artifact_path(conn, asset_id)
                if artifact and artifact.get("kind") == "audit_log":
                    try:
                        exports.refresh_audit_log_artifact(conn, int(artifact["engagement_id"]))
                    except Exception as exc:
                        self._error(503, f"Audit log snapshot refresh pending: {exc}")
                        return
                    artifact, filepath = service.get_artifact_path(conn, asset_id)
            finally:
                conn.close()
            if not artifact or not filepath:
                self._error(404, "Artifact not found")
                return
            p = Path(filepath)
            if not p.exists():
                self._error(404, "Artifact file missing on disk; reset and rerun the pipeline.")
                return
            ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
            body = p.read_bytes()
            self._send(200, body, ctype, {
                "Content-Disposition": f'attachment; filename="{p.name}"',
            })
            return

        m = re.fullmatch(r"/api/engagements/(\d+)(?:/([a-z0-9\-/]+))?", path)
        if not m:
            self._error(404, "Not found")
            return
        eid = int(m.group(1))
        sub = (m.group(2) or "").strip("/")
        conn = _connect()
        try:
            eng = service.get_engagement(conn, eid)
            if not eng:
                self._error(404, "Engagement not found")
                return
            if sub == "overview":
                self._json(200, service.get_overview(conn, eid))
            elif sub == "workpapers":
                self._json(200, {"workpapers": service.get_workpapers(conn, eid)})
            elif re.fullmatch(r"workpapers/\d+", sub):
                wp_id = int(sub.split("/")[1])
                wp = service.get_workpaper(conn, eid, wp_id)
                if not wp:
                    self._error(404, "Workpaper not found")
                else:
                    self._json(200, wp)
            elif sub == "exceptions":
                self._json(200, {"exceptions": service.get_exceptions(conn, eid)})
            elif re.fullmatch(r"evidence/\d+", sub):
                ev_id = int(sub.split("/")[1])
                ev = service.get_evidence(conn, eid, ev_id)
                if not ev:
                    self._error(404, "Evidence not found")
                else:
                    self._json(200, ev)
            elif sub == "statements":
                self._json(200, service.get_statements(conn, eid))
            elif sub == "review-pack":
                pack = service.get_full_review_pack(conn, eid)
                if not pack:
                    self._error(404, "Review pack not generated yet. Complete the pipeline first.")
                else:
                    self._json(200, pack)
            elif sub == "audit-log":
                self._json(200, service.get_audit_log(conn, eid))
            elif sub == "planted-evaluation":
                self._json(200, service.get_planted_evaluation(conn, eid))
            elif sub == "risks":
                self._json(200, {"risks": service.get_risks(conn, eid)})
            elif sub == "pbc":
                self._json(200, service.get_pbc(conn, eid))
            elif sub == "controls":
                self._json(200, service.get_controls(conn, eid))
            elif sub == "je-analysis":
                self._json(200, service.get_je_analysis(conn, eid))
            elif sub == "scorecard":
                self._json(200, service.get_scorecard(conn, eid))
            elif sub == "methodology":
                self._json(200, service.get_methodology(conn, eid))
            elif sub in ("ifrs", "ifrs-compliance"):
                self._json(200, service.get_ifrs(conn, eid))
            elif sub == "programme":
                self._json(200, service.get_programme(conn, eid))
            elif sub in ("planning-checklists", "checklists"):
                self._json(200, service.get_planning_checklists(conn, eid))
            elif sub == "completion-checklists":
                self._json(200, service.get_completion_checklists(conn, eid))
            elif sub in ("sampling-tools", "sampling"):
                self._json(200, service.get_sampling_tools(conn, eid))
            elif sub in ("supporting-workpapers", "supporting"):
                self._json(200, service.get_supporting_workpapers(conn, eid))
            elif sub == "artifacts":
                self._json(200, {"artifacts": service.get_artifacts(conn, eid)})
            else:
                self._error(404, "Not found")
        finally:
            conn.close()

    # ------------------------------------------------------------ API POST
    def _handle_api_post(self, path: str) -> None:
        body = self._read_json()
        m = re.fullmatch(r"/api/engagements/(\d+)/reset", path)
        if m:
            eid = int(m.group(1))
            conn = _connect()
            try:
                old = service.get_engagement(conn, eid)
                if not old:
                    self._error(404, "Engagement not found")
                    return
                new_id = ingest.reset_engagement(conn, eid)
                self._json(200, {"engagement_id": new_id, "previous_engagement_id": eid})
            finally:
                conn.close()
            return

        m = re.fullmatch(r"/api/engagements/(\d+)/run", path)
        if m:
            eid = int(m.group(1))
            with ServerState.lock:
                conn = _connect()
                try:
                    if not service.get_engagement(conn, eid):
                        self._error(404, "Engagement not found")
                        return
                    results = pipeline.run_pipeline(conn, eid)
                    overview = service.get_overview(conn, eid)
                    self._json(200, {"results": results, "overview": overview})
                finally:
                    conn.close()
            return

        m = re.fullmatch(r"/api/engagements/(\d+)/stages/([a-z_]+)/run", path)
        if m:
            eid, stage_key = int(m.group(1)), m.group(2)
            with ServerState.lock:
                conn = _connect()
                try:
                    if not service.get_engagement(conn, eid):
                        self._error(404, "Engagement not found")
                        return
                    result = pipeline.run_stage(conn, eid, stage_key)
                    self._json(200, {"result": result, "overview": service.get_overview(conn, eid)})
                finally:
                    conn.close()
            return

        m = re.fullmatch(r"/api/engagements/(\d+)/partner-decision", path)
        if m:
            eid = int(m.group(1))
            with ServerState.lock:
                conn = _connect()
                try:
                    if not service.get_engagement(conn, eid):
                        self._error(404, "Engagement not found")
                        return
                    result = pipeline.record_partner_decision(
                        conn, eid, body.get("decision", ""),
                        body.get("partner_name", "Engagement Partner"),
                        body.get("comment", ""),
                    )
                    self._json(200, {"decision": result, "overview": service.get_overview(conn, eid)})
                finally:
                    conn.close()
            return

        self._error(404, "Not found")

    def do_PATCH(self) -> None:
        path = self._path()
        try:
            m = re.fullmatch(r"/api/entry/drafts/(\d+)", path)
            if not m:
                self._error(404, "Not found")
                return
            conn = _connect()
            try:
                draft = entry.update_draft(conn, int(m.group(1)), self._read_json())
                self._json(200, {"draft": draft})
            finally:
                conn.close()
        except entry.EntryConflict as exc:
            self._error(409, str(exc))
        except ValueError as exc:
            self._error(400, str(exc))
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            self._error(500, f"Server error: {exc}")

    def do_DELETE(self) -> None:
        path = self._path()
        try:
            m = re.fullmatch(r"/api/entry/drafts/(\d+)/files/(\d+)", path)
            if m:
                conn = _connect()
                try:
                    entry.delete_upload(conn, int(m.group(1)), int(m.group(2)))
                    self._json(200, {"deleted": True, "draft": entry.get_draft(conn, int(m.group(1)))})
                finally:
                    conn.close()
                return
            m = re.fullmatch(r"/api/entry/drafts/(\d+)", path)
            if m:
                conn = _connect()
                try:
                    entry.delete_draft(conn, int(m.group(1)))
                    self._json(200, {"deleted": True})
                finally:
                    conn.close()
                return
            self._error(404, "Not found")
        except entry.EntryConflict as exc:
            self._error(409, str(exc))
        except ValueError as exc:
            self._error(400, str(exc))
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            self._error(500, f"Server error: {exc}")

    # --------------------------------------------------------------- static
    def _serve_static(self, path: str) -> None:
        if path in ("/", "/home"):
            rel = "home.html"
        elif path == "/real" or path.startswith("/real/"):
            rel = "real.html"
        elif path == "/workspace" or path.startswith("/workspace/"):
            rel = "index.html"
        else:
            rel = path.lstrip("/")
        web_root = WEB_DIR.resolve()
        target = (web_root / rel).resolve()
        try:
            target.relative_to(web_root)
        except ValueError:
            self._error(404, "Not found")
            return
        if not target.exists() or not target.is_file():
            # SPA fallback for unknown non-API paths: entry home for routes, index for workspace-like paths
            target = web_root / ("home.html" if "." not in rel else "index.html")
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if target.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif target.suffix == ".css":
            ctype = "text/css; charset=utf-8"
        elif target.suffix == ".html":
            ctype = "text/html; charset=utf-8"
        elif target.suffix == ".svg":
            ctype = "image/svg+xml"
        self._send(200, target.read_bytes(), ctype)


def run_server(host: str = "127.0.0.1", port: int = 8765, db_path: str | None = None,
               open_browser: bool = False, verbose: bool = False) -> ThreadingHTTPServer:
    if db_path:
        ServerState.db_path = Path(db_path).resolve()
    conn = db.connect(ServerState.db_path) if ServerState.db_path else db.connect()
    try:
        db.init_db(conn)
    finally:
        conn.close()
    httpd = ThreadingHTTPServer((host, port), AuditHandler)
    httpd.verbose = verbose  # type: ignore[attr-defined]
    if open_browser:
        url = f"http://{host}:{port}/"
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    return httpd


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Autonomous Audit Firm — Partner Command Center")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", default=None, help="SQLite database path (default: data/audit_firm.db)")
    parser.add_argument("--open", action="store_true", help="Open the browser after starting")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)
    httpd = run_server(args.host, args.port, args.db, open_browser=args.open, verbose=args.verbose)
    print(f"Partner Command Center running at http://{args.host}:{httpd.server_address[1]}/")
    print("Synthetic data only. Press Ctrl+C to stop.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
