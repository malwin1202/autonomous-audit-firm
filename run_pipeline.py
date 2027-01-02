# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Headless CLI for the Autonomous Audit Firm pipeline.

Seeds the deterministic synthetic client if needed, runs every pending audit
stage (or all stages after --reset), and prints a summary of the results and
the generated deliverables. Synthetic data only — the engine never signs.

Examples:
    python run_pipeline.py
    python run_pipeline.py --reset
    python run_pipeline.py --json
    python run_pipeline.py --partner-decision approved --partner-name "A. Partner" --comment "Cleared for synthesis"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import db, exports, ingest, pipeline, service  # noqa: E402


def _money(value: Any) -> str:
    return f"USD {float(value or 0):,.0f}"


def run(args: argparse.Namespace) -> int:
    conn = db.connect(args.db) if args.db else db.connect()
    try:
        db.init_db(conn)

        latest = ingest.latest_engagement_id(conn)
        if args.reset and latest is not None:
            eid = ingest.reset_engagement(conn, latest)
        elif latest is None:
            eid = ingest.seed_engagement(conn)
        else:
            eid = latest

        results = pipeline.run_pipeline(conn, eid)
        decision_result = None
        if args.partner_decision:
            decision_result = pipeline.record_partner_decision(
                conn, eid, args.partner_decision, args.partner_name, args.comment
            )

        overview = service.get_overview(conn, eid)
        assert overview is not None
        engagement = overview["engagement"]
        stats = overview["stats"]
        aggregate = overview["aggregate"]
        planted = overview["planted_evaluation"]
        log_verification = overview["audit_log_verification"]
        pack = overview["review_pack"] or {}
        draft_opinion = pack.get("draft_opinion") or {}
        artifact_dir = exports.artifact_dir(eid)
        artifacts = []
        for artifact in overview["artifacts"]:
            path = artifact_dir / artifact["filename"]
            artifacts.append({
                "id": artifact["id"],
                "filename": artifact["filename"],
                "kind": artifact.get("kind"),
                "size": artifact.get("size"),
                "sha256": artifact.get("sha256"),
                "path": str(path),
                "exists": path.exists(),
                "download_url": artifact.get("download_url"),
            })

        payload = {
            "engagement": {
                "id": engagement["id"],
                "client_name": engagement["client_name"],
                "framework": engagement["framework"],
                "audit_standard": engagement["audit_standard"],
                "year_end": engagement["year_end"],
                "currency": engagement["currency"],
                "status": engagement["status"],
                "current_stage": engagement["current_stage"],
                "progress": engagement["progress"],
            },
            "stages_run": results,
            "stats": stats,
            "materiality": engagement.get("materiality"),
            "aggregate": {
                "profit_overstatement": aggregate["profit_overstatement"],
                "assets_net_overstatement": aggregate["assets_net_overstatement"],
                "liabilities_net_understatement": aggregate["liabilities_net_understatement"],
                "identity_holds": aggregate["identity_holds"],
                "balance_sheet_identity_difference": aggregate["balance_sheet_identity_difference"],
            },
            "planted_evaluation": {
                "detected_expected": planted["detected_expected"],
                "expected_total": planted["expected_total"],
                "missed": [r["error_type"] for r in planted["missed"]],
                "false_positives": planted["false_positives"],
                "recall": planted["recall"],
            },
            "fs_checks_passed": overview["fs_checks_passed"],
            "fs_checks_count": overview["fs_checks_count"],
            "audit_log": log_verification,
            "evidence_verification": overview["evidence_verification"],
            "draft_opinion": draft_opinion.get("type"),
            "partner_decision": decision_result or pack.get("partner_decision"),
            "artifact_dir": str(artifact_dir),
            "artifacts": artifacts,
        }

        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
            return 0 if log_verification.get("valid") else 2

        en = payload["engagement"]
        mat = payload["materiality"] or {}
        print("=" * 78)
        print("Autonomous Audit Firm — pipeline summary (synthetic data only)")
        print("=" * 78)
        print(f"Engagement #{en['id']}  {en['client_name']}")
        print(f"Framework {en['framework']} · {en['audit_standard']} baseline · year end {en['year_end']} · {en['currency']}")
        print(f"Status: {en['status']} · {en['progress']}% · current stage: {en['current_stage']}")
        print(f"Stages run in this invocation: {len(results)}")
        for item in results:
            flag = "!" if item.get("exceptions_found") else "✓"
            print(f"  {flag} {item['label']}: {item['summary']}")
        print("-" * 78)
        print(f"Materiality: overall {_money(mat.get('overall'))} · performance {_money(mat.get('performance'))} · clearly trivial {_money(mat.get('trivial'))}")
        print(f"Workpapers: {stats['workpapers']} · Exceptions: {stats['exceptions']} (high {stats['high']}, medium {stats['medium']}, low {stats['low']})")
        print(f"Aggregate known misstatement: profit overstatement {_money(aggregate['profit_overstatement'])} · "
              f"net assets overstatement {_money(aggregate['assets_net_overstatement'])} · "
              f"liabilities understated {_money(aggregate['liabilities_net_understatement'])} · "
              f"identity {'holds' if aggregate['identity_holds'] else 'DOES NOT HOLD'}")
        print(f"Planted error recall: {planted['detected_expected']}/{planted['expected_total']} · "
              f"missed {len(planted['missed'])} · false positives {len(planted['false_positives'])}")
        print(f"Articulation checks: {'passed' if overview['fs_checks_passed'] else 'need attention'} ({overview['fs_checks_count']} checks)")
        ev = overview["evidence_verification"] or {}
        print(f"Evidence verification: {ev.get('verified', 0)}/{ev.get('total', 0)} hash links verified")
        print(f"Audit log: {log_verification['entries']} entries · chain {'valid' if log_verification.get('valid') else 'BROKEN'}")
        print(f"Draft opinion: {draft_opinion.get('type', '—')} · not signed")
        if decision_result:
            print(f"Partner decision recorded: {decision_result['decision']} by {decision_result['partner_name']} (synthetic gate; no report signed)")
        print("-" * 78)
        print(f"Deliverables ({len(artifacts)}) in {artifact_dir}:")
        for artifact in artifacts:
            mark = "ok" if artifact["exists"] else "MISSING"
            print(f"  [{mark}] {artifact['filename']} ({artifact['size']:,} bytes)")
        print("=" * 78)
        return 0 if log_verification.get("valid") else 2
    finally:
        conn.close()


def _force_utf8_stdio() -> None:
    """Keep --json (and human output) valid UTF-8 even when stdout is redirected on Windows."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            pass


def main(argv: list[str] | None = None) -> int:
    _force_utf8_stdio()
    parser = argparse.ArgumentParser(description="Run the Autonomous Audit Firm pipeline headlessly (synthetic data only)")
    parser.add_argument("--db", default=None, help="SQLite database path (default: data/audit_firm.db)")
    parser.add_argument("--reset", action="store_true", help="Delete the latest synthetic engagement, reseed and re-run all stages")
    parser.add_argument("--json", action="store_true", help="Print a machine-readable JSON summary")
    parser.add_argument("--partner-decision", choices=["approved", "returned", "rejected"], default=None,
                        help="After the pipeline completes, record a synthetic partner decision at the human gate")
    parser.add_argument("--partner-name", default="Malwin T'ng Ming Wei")
    parser.add_argument("--comment", default="")
    args = parser.parse_args(argv)
    try:
        return run(args)
    except Exception as exc:  # noqa: BLE001 - surface a clean CLI failure
        print(f"Pipeline failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
