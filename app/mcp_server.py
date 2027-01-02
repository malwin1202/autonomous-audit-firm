# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""MCP Server (stdio) exposing the audit engine as a universal plug.

Run with:  python -m app.mcp_server
Protocol:  JSON-RPC 2.0 over newline-delimited stdin/stdout (MCP 2024-11-05).
All data is synthetic.  The server never signs an audit report.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from . import db, engine, ingest, pipeline, service

SERVER_INFO = {"name": "autonomous-audit-firm", "version": "2.8.10"}
PROTOCOL_VERSION = "2024-11-05"

READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
WRITE = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "engagement_list",
        "description": "List synthetic audit engagements stored in the local audit engine, with status and progress.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "engagement_overview",
        "description": "Get the Partner Command Center overview: stages, workpapers, exceptions, aggregate misstatement schedule, reviewer notes, artifacts and audit-log validity. Defaults to the latest engagement.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "engagement_seed",
        "description": "Create a deterministic synthetic client engagement if none exists. Set reset=true to delete the latest synthetic engagement and regenerate it. Synthetic data only.",
        "inputSchema": {"type": "object", "properties": {
            "reset": {"type": "boolean", "default": False},
        }, "additionalProperties": False},
        "annotations": WRITE,
    },
    {
        "name": "pipeline_run",
        "description": "Run all pending audit stages (intake through Partner Review Pack) for the engagement. Stops on the first error. Returns per-stage summaries.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": WRITE,
    },
    {
        "name": "stage_run",
        "description": "Run one audit stage by key: intake, planning, risk, fieldwork_cash, fieldwork_revenue, fieldwork_purchases, fieldwork_ppe, fieldwork_payroll_rp, statements, review, partner_pack. Stages must run in order.",
        "inputSchema": {"type": "object", "properties": {
            "engagement_id": {"type": "integer"},
            "stage_key": {"type": "string", "enum": ["intake", "planning", "risk", "fieldwork_cash",
                                                       "fieldwork_revenue", "fieldwork_purchases", "fieldwork_ppe",
                                                       "fieldwork_payroll_rp", "statements", "review", "partner_pack"]},
        }, "required": ["stage_key"], "additionalProperties": False},
        "annotations": WRITE,
    },
    {
        "name": "materiality_get",
        "description": "Get planning materiality (overall, performance and clearly trivial thresholds) for the engagement. If planning has not run, returns the computed planning proposal.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "workpapers_list",
        "description": "List workpapers with status, conclusion, confidence, evidence count and linked exception references.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "workpaper_get",
        "description": "Get a workpaper with its full procedures, results, conclusion and reviewer note. Provide workpaper as the database id (integer) or reference such as 'WP-04'.",
        "inputSchema": {"type": "object", "properties": {
            "engagement_id": {"type": "integer"},
            "workpaper": {"oneOf": [{"type": "integer"}, {"type": "string"}]},
        }, "required": ["workpaper"], "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "exceptions_list",
        "description": "List detected audit exceptions with amount, materiality classification, proposed adjustment, FS impact, evidence locator/excerpt/hash and workpaper reference.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "evidence_get",
        "description": "Get one evidence record including source filename, locator, excerpt, reliability, SHA-256 and linked exception.",
        "inputSchema": {"type": "object", "properties": {
            "engagement_id": {"type": "integer"}, "evidence_id": {"type": "integer"},
        }, "required": ["evidence_id"], "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "statements_get",
        "description": "Get the draft IFRS-style financial statements: SFP, P&L, OCI, changes in equity, cash flows, notes and articulation checks.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "review_pack_get",
        "description": "Get the Partner Review Pack: draft opinion, exceptions, aggregate misstatement schedule, independent reviewer challenges, open items and partner decision.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "audit_log_verify",
        "description": "Verify the hash chain of the append-only audit log and return all log entries.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "partner_decision_record",
        "description": "Record a synthetic partner decision (approved, returned or rejected) after the Partner Review Pack exists. This is a demonstration gate; it does not sign or issue a real audit report.",
        "inputSchema": {"type": "object", "properties": {
            "engagement_id": {"type": "integer"},
            "decision": {"type": "string", "enum": ["approved", "returned", "rejected"]},
            "partner_name": {"type": "string", "default": "Malwin T'ng Ming Wei"},
            "comment": {"type": "string", "default": ""},
        }, "required": ["decision"], "additionalProperties": False},
        "annotations": WRITE,
    },
    {
        "name": "pbc_list",
        "description": "List the PBC (Prepared By Client) desk: all requests with category, status, schedule, TB/GL reconciliation, difference, dual-agent approval trail, evidence hash and message thread.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "controls_list",
        "description": "List tests of controls: 20 controls with cycle, risk linkage, sample, test result, effective/ineffective conclusion, linked exceptions and further procedures.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "je_analysis_get",
        "description": "Get the complete manual journal population analysed against the 10 JE risk rules with hit counts, hit matrix fields, linked exceptions and evidence locators/SHA-256.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "scorecard_get",
        "description": "Get the risk-to-evidence coverage scorecard (WP-14): each risk traced through linked controls, workpapers/procedures, evidence, exceptions and conclusion, with deficiencies, further procedures and coverage gaps flagged.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "methodology_get",
        "description": "Get the ISA-first methodology read model: ISA compliance map, IFRS compliance checklist (WP-22), phases, workpaper index with ISA/IFRS references, audit plan matrix (risk to response to evidence), sampling strategy, completion checklist and sign-off register. Never signs a report.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "isa_compliance_get",
        "description": "Get the ISA mapping and execution matrix: each ISA/ISQM standard with mapping (mapped), execution (performed, simulated, considered, partial, not_performed, not_applicable), key requirements, workpapers and honest limitations.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "ifrs_compliance_get",
        "description": "Get the IFRS Accounting Standards and IFRIC/SIC checklist (WP-22): 61 items with status (compliant, exception, consequential, enhancement, not applicable, not yet effective), effective dates, requirements, how addressed in the draft statements, adjustment_refs / disclosure_refs / disclosure_gaps (EX-01..EX-05 and EX-07; EX-06 is a range limitation), statement-by-statement map and the honest conclusion. Not an audit opinion and not an IFRS compliance certificate; draft statements carry exceptions and remain unsigned.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "planning_checklists_get",
        "description": "Get the Planning checklists (separate from completion): four neutral planning packs — acceptance, independence & engagement terms; entity understanding, fraud & risk assessment; materiality, strategy & sampling; walkthroughs, tests of controls & evidence — with item-level status, ISA/IFRS links, workpaper links and basis, plus the five-series workpaper framework and the deterministic strengthening register. Synthetic demonstration only; not an audit opinion and not a quality-management certificate; never signs a report.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "completion_checklists_get",
        "description": "Get the Completion checklists (separate from planning): three neutral completion packs — completion, review & reporting; engagement quality review; ISQM 1 quality management — with item-level status, ISA/IFRS links, workpaper links and basis, plus the note-by-note IFRS disclosure checklist (30 items) and the deterministic strengthening register. Synthetic demonstration only; not an audit opinion and not a quality-management certificate; never signs a report.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "sampling_tools_get",
        "description": "Get sampling tools: two-stratum systematic monetary-unit sampling (MUS) and seeded simple random selection applied to the 96 manual journals (USD 3,192,706; sample size 20), using the engagement's system-generated 8-digit seed persisted in sampling_settings for reproducibility, with the full methodology steps and boundary note. Pure Python implementation; selection only, not an audit opinion.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "supporting_workpapers_get",
        "description": "Get the 16 standard supporting workpapers closing planning and completion gaps: independence/conflicts/non-audit declaration and fee schedule, planning discussion and fraud scenarios, IT general controls (8 ITGCs, 7 effective / 1 ineffective with compensating procedure), accounting estimates register (6 estimates incl. inventory count/NRV and lease IBR), going-concern forecast and sensitivity, consultation log, file assembly and re-open log, final analytical review, cash flow workings, lease/IBR schedule, related party checklist and confirmations, tax reconciliation with return/assessment, intangible valuation sensitivity, external confirmations (suppliers/lender/bank), prepayments and expense support, and materiality & risk assessment tool. Synthetic demonstration only; never signs a report.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "programme_get",
        "description": "Get the audit programme, workflow and quality gates: 179 procedures with type, assertion, risk links, ISA references, population, selection, result, outcome, evidence and conclusion; 11 workflow stages; 8 quality gates; RACI, roles, review loop and the assertion coverage matrix. Never signs a report.",
        "inputSchema": {"type": "object", "properties": {"engagement_id": {"type": "integer"}},
                        "additionalProperties": False},
        "annotations": READ_ONLY,
    },
]


class ToolError(Exception):
    pass


def _resolve_engagement(conn, engagement_id: int | None) -> int:
    if engagement_id is None:
        eid = ingest.latest_engagement_id(conn)
        if eid is None:
            raise ToolError("No engagement exists. Call engagement_seed first.")
        return eid
    eid = int(engagement_id)
    if not service.get_engagement(conn, eid):
        raise ToolError(f"Engagement {eid} not found.")
    return eid


def call_tool(conn, name: str, args: dict[str, Any]) -> Any:
    args = args or {}
    if name == "engagement_list":
        return {"engagements": service.list_engagements(conn), "latest_engagement_id": ingest.latest_engagement_id(conn)}
    if name == "engagement_seed":
        if args.get("reset"):
            existing = ingest.latest_engagement_id(conn)
            if existing is not None:
                new_id = ingest.reset_engagement(conn, existing)
                return {"engagement_id": new_id, "reset": True, "previous_engagement_id": existing,
                        "note": "Synthetic engagement regenerated; all prior synthetic state was deleted."}
        existing = ingest.latest_engagement_id(conn)
        eid = ingest.ensure_engagement(conn)
        return {"engagement_id": eid, "created": existing is None, "reset": False}
    if name == "engagement_overview":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return service.get_overview(conn, eid)
    if name == "pipeline_run":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        results = pipeline.run_pipeline(conn, eid)
        return {"engagement_id": eid, "stages_run": results,
                "overview": service.get_overview(conn, eid)}
    if name == "stage_run":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        result = pipeline.run_stage(conn, eid, str(args.get("stage_key", "")))
        return {"engagement_id": eid, "result": result, "overview": service.get_overview(conn, eid)}
    if name == "materiality_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        eng = service.get_engagement(conn, eid)
        if eng and eng.get("materiality"):
            return eng["materiality"]
        tb = engine.get_tb(conn, eid)
        return {"computed": True, "materiality": engine.materiality_plan(tb),
                "note": "Planning stage has not been completed; this is the computed proposal."}
    if name == "workpapers_list":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return {"engagement_id": eid, "workpapers": service.get_workpapers(conn, eid, include_procedures=False)}
    if name == "workpaper_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        selector = args.get("workpaper")
        workpapers = service.get_workpapers(conn, eid, include_procedures=True)
        found = None
        for wp in workpapers:
            if isinstance(selector, int) and wp["id"] == selector:
                found = wp
            elif isinstance(selector, str) and (wp["workpaper_ref"].lower() == selector.lower() or str(wp["id"]) == selector):
                found = wp
        if not found:
            raise ToolError(f"Workpaper '{selector}' not found.")
        return found
    if name == "exceptions_list":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return {"engagement_id": eid, "exceptions": service.get_exceptions(conn, eid)}
    if name == "evidence_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        ev = service.get_evidence(conn, eid, int(args.get("evidence_id", 0)))
        if not ev:
            raise ToolError("Evidence not found.")
        return ev
    if name == "statements_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return service.get_statements(conn, eid)
    if name == "review_pack_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        pack = service.get_full_review_pack(conn, eid)
        if not pack:
            raise ToolError("Review pack has not been generated yet. Run the pipeline or the 'review' stage first.")
        return pack
    if name == "audit_log_verify":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return service.get_audit_log(conn, eid)
    if name == "partner_decision_record":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return pipeline.record_partner_decision(
            conn, eid, str(args.get("decision", "")), str(args.get("partner_name", "Malwin T'ng Ming Wei")),
            str(args.get("comment", "")),
        )
    if name == "pbc_list":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return service.get_pbc(conn, eid)
    if name == "controls_list":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return service.get_controls(conn, eid)
    if name == "je_analysis_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return service.get_je_analysis(conn, eid)
    if name == "methodology_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return service.get_methodology(conn, eid)
    if name == "isa_compliance_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return service.get_methodology(conn, eid)["isa_compliance"]
    if name == "ifrs_compliance_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return service.get_ifrs(conn, eid)
    if name == "programme_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return service.get_programme(conn, eid)
    if name == "planning_checklists_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        data = service.get_planning_checklists(conn, eid)
        if data is None:
            raise ToolError(f"Engagement {eid} not found")
        return data
    if name == "completion_checklists_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        data = service.get_completion_checklists(conn, eid)
        if data is None:
            raise ToolError(f"Engagement {eid} not found")
        return data
    if name == "scorecard_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        return service.get_scorecard(conn, eid)
    if name == "supporting_workpapers_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        data = service.get_supporting_workpapers(conn, eid)
        if data is None:
            raise ToolError(f"Engagement {eid} not found")
        return data
    if name == "sampling_tools_get":
        eid = _resolve_engagement(conn, args.get("engagement_id"))
        data = service.get_sampling_tools(conn, eid)
        if data is None:
            raise ToolError(f"Engagement {eid} not found")
        return data
    raise ToolError(f"Unknown tool: {name}")


def _response(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": req_id, "error": err}


def handle_message(conn, message: Any) -> dict[str, Any] | None:
    if not isinstance(message, dict):
        return _error(None, -32600, "Invalid Request")
    method = message.get("method")
    req_id = message.get("id")
    params = message.get("params") or {}
    is_notification = "id" not in message or req_id is None
    if not isinstance(method, str):
        return None if is_notification else _error(req_id, -32600, "Invalid Request")
    if method == "initialize":
        return _response(req_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
            "instructions": ("Autonomous Audit Firm audit engine (synthetic data only). "
                             "Use tools to explore the synthetic engagement, run deterministic audit stages, "
                             "inspect evidence and retrieve the Partner Review Pack. The server never signs reports."),
        })
    if method.startswith("notifications/"):
        return None
    if method == "ping":
        return _response(req_id, {})
    if method == "tools/list":
        return _response(req_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name") if isinstance(params, dict) else None
        arguments = params.get("arguments") if isinstance(params, dict) else None
        if not isinstance(name, str):
            return _error(req_id, -32602, "Invalid params: tool name required")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return _error(req_id, -32602, "Invalid params: arguments must be an object")
        try:
            result = call_tool(conn, name, arguments)
            text = json.dumps(result, ensure_ascii=False, default=str)
            return _response(req_id, {
                "content": [{"type": "text", "text": text}],
                "isError": False,
            })
        except ToolError as exc:
            return _response(req_id, {"content": [{"type": "text", "text": str(exc)}], "isError": True})
        except ValueError as exc:
            return _response(req_id, {"content": [{"type": "text", "text": str(exc)}], "isError": True})
        except Exception as exc:  # noqa: BLE001 - do not crash MCP transport
            return _response(req_id, {"content": [{"type": "text", "text": f"Tool execution error: {exc}"}],
                                      "isError": True})
    if is_notification:
        return None
    return _error(req_id, -32601, f"Method not found: {method}")


def serve(db_path: str | None = None, input_stream=None, output_stream=None) -> None:
    if db_path:
        db.DB_PATH = Path(db_path).resolve()
    conn = db.connect()
    db.init_db(conn)
    inp = input_stream or sys.stdin
    out = output_stream or sys.stdout
    for line in inp:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            out.write(json.dumps(_error(None, -32700, f"Parse error: {exc}")) + "\n")
            out.flush()
            continue
        if isinstance(message, list):
            responses = [r for r in (handle_message(conn, m) for m in message) if r is not None]
            if responses:
                out.write(json.dumps(responses, ensure_ascii=False) + "\n")
                out.flush()
        else:
            response = handle_message(conn, message)
            if response is not None:
                out.write(json.dumps(response, ensure_ascii=False) + "\n")
                out.flush()
    conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Autonomous Audit Firm MCP Server (stdio)")
    parser.add_argument("--db", default=os.environ.get("AAF_DB_PATH"),
                        help="SQLite database path (default: data/audit_firm.db)")
    args = parser.parse_args(argv)
    try:
        serve(args.db)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
