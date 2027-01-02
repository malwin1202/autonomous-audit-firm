# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Risk-to-evidence coverage scorecard.

For every risk in the register, trace the audit response as one closed loop:

    risk -> controls (effectiveness) -> workpapers / procedures -> evidence -> exceptions -> conclusion

The scorecard never suppresses a gap: a risk without a linked procedure, without
evidence, or affected by an ineffective control is flagged explicitly.  All
figures are computed from the local SQLite tables; nothing is hard-coded.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any


def _json(value: Any, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return default


def build_scorecard(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    risks = [dict(r) for r in conn.execute(
        "SELECT * FROM risks WHERE engagement_id=? ORDER BY risk_ref", (engagement_id,)
    ).fetchall()]
    workpapers = {
        r["workpaper_ref"]: {
            "id": r["id"], "ref": r["workpaper_ref"], "title": r["title"], "cycle": r["cycle"],
            "status": r["status"], "procedure_count": len(_json(r["procedures_json"], [])),
        }
        for r in conn.execute(
            "SELECT * FROM workpapers WHERE engagement_id=? ORDER BY workpaper_ref", (engagement_id,)
        ).fetchall()
    }
    controls = [dict(r) for r in conn.execute(
        "SELECT * FROM controls WHERE engagement_id=? ORDER BY control_ref", (engagement_id,)
    ).fetchall()]
    pbc_rows = [dict(r) for r in conn.execute(
        "SELECT * FROM pbc_requests WHERE engagement_id=? ORDER BY pbc_ref", (engagement_id,)
    ).fetchall()]
    exceptions = [dict(r) for r in conn.execute(
        "SELECT * FROM exceptions WHERE engagement_id=? ORDER BY exception_ref", (engagement_id,)
    ).fetchall()]
    je_rows = [dict(r) for r in conn.execute(
        "SELECT entry_no, reference, evidence_id, linked_exception_ref, risk_band, hit_count"
        " FROM je_results WHERE engagement_id=? AND hit_count>0 ORDER BY entry_no", (engagement_id,)
    ).fetchall()]

    controls_by_risk: dict[str, list[dict[str, Any]]] = {}
    for c in controls:
        for ref in _json(c.get("risk_refs_json"), []):
            controls_by_risk.setdefault(str(ref), []).append(c)

    pbc_by_risk: dict[str, list[dict[str, Any]]] = {}
    for p in pbc_rows:
        for ref in _json(p.get("risk_refs_json"), []):
            pbc_by_risk.setdefault(str(ref), []).append(p)

    rows: list[dict[str, Any]] = []
    status_counts: dict[str, int] = {}
    all_evidence_ids: set[int] = set()
    for risk in risks:
        ref = risk["risk_ref"]
        linked_refs = [str(x) for x in _json(risk.get("linked_procedures_json"), [])]
        linked_wps = [workpapers[x] for x in linked_refs if x in workpapers]
        procedures_total = sum(int(w["procedure_count"]) for w in linked_wps)

        linked_controls = controls_by_risk.get(ref, [])
        control_cards = [{
            "control_ref": c["control_ref"], "name": c["name"], "cycle": c["cycle"],
            "conclusion": c["conclusion"], "deficiency": c.get("deficiency") or "",
            "further_procedure": c.get("further_procedure") or "",
            "linked_exception_refs": _json(c.get("linked_exception_refs_json"), []),
            "workpaper_ref": c.get("workpaper_ref") or "", "evidence_id": c.get("evidence_id"),
        } for c in linked_controls]
        ineffective = [c for c in control_cards if c["conclusion"] == "Ineffective"]
        effective = [c for c in control_cards if c["conclusion"] == "Effective"]

        linked_pbc = pbc_by_risk.get(ref, [])
        pbc_cards = [{
            "pbc_ref": p["pbc_ref"], "title": p["title"], "tb_agreed": bool(p.get("tb_agreed")),
            "difference": p.get("difference"), "unit": p.get("unit") or "USD",
            "exception_ref": p.get("exception_ref") or "", "follow_up_ref": p.get("follow_up_ref") or "",
            "procedure_ref": p.get("procedure_ref") or "", "evidence_id": p.get("evidence_id"),
        } for p in linked_pbc]

        linked_exceptions = [ex for ex in exceptions if ex.get("workpaper_ref") in linked_refs]
        exception_refs: list[str] = [ex["exception_ref"] for ex in linked_exceptions]
        for c in control_cards:
            for ex_ref in c["linked_exception_refs"]:
                if ex_ref not in exception_refs:
                    exception_refs.append(ex_ref)
        for p in pbc_cards:
            if p["exception_ref"] and p["exception_ref"] not in exception_refs:
                exception_refs.append(p["exception_ref"])

        evidence_map: dict[int, set[str]] = {}

        def _add_evidence(ev_id: Any, label: str) -> None:
            if ev_id is None:
                return
            evidence_map.setdefault(int(ev_id), set()).add(label)

        for ex in linked_exceptions:
            _add_evidence(ex.get("evidence_id"), f"exception:{ex['exception_ref']}")
        for c in linked_controls:
            _add_evidence(c.get("evidence_id"), f"control:{c['control_ref']}")
        for p in linked_pbc:
            _add_evidence(p.get("evidence_id"), f"pbc:{p['pbc_ref']}")
        if "WP-13" in linked_refs:
            for j in je_rows:
                _add_evidence(j.get("evidence_id"), f"journal:{j['entry_no']}")

        evidence_total = len(evidence_map)
        all_evidence_ids.update(evidence_map.keys())
        breakdown: dict[str, int] = {}
        for labels in evidence_map.values():
            for label in labels:
                key = label.split(":", 1)[0]
                breakdown[key] = breakdown.get(key, 0) + 1
        # One representative label per evidence record (for the drawer).
        evidence_refs = [
            {"evidence_id": ev_id, "sources": sorted(labels)}
            for ev_id, labels in sorted(evidence_map.items())
        ]

        if not linked_refs or procedures_total == 0:
            status = "Gap — no procedure"
        elif evidence_total == 0:
            status = "Gap — no evidence"
        elif ineffective:
            status = "Deficiency — further procedures"
        elif effective:
            status = "Covered — control reliance"
        else:
            status = "Covered — substantive"
        status_counts[status] = status_counts.get(status, 0) + 1

        rows.append({
            "risk_ref": ref, "cycle": risk.get("cycle") or "", "assertion": risk.get("assertion") or "",
            "description": risk.get("description") or "", "inherent_risk": risk.get("inherent_risk") or "",
            "significant": bool(risk.get("significant")), "fraud_risk": bool(risk.get("fraud_risk")),
            "linked_procedures": linked_refs,
            "workpapers": [{
                "id": w["id"], "ref": w["ref"], "title": w["title"], "status": w["status"],
                "procedure_count": w["procedure_count"],
            } for w in linked_wps],
            "procedures_total": procedures_total,
            "controls": control_cards,
            "controls_total": len(control_cards),
            "effective_controls": [c["control_ref"] for c in effective],
            "ineffective_controls": [c["control_ref"] for c in ineffective],
            "further_procedures": [c["further_procedure"] for c in ineffective if c["further_procedure"]],
            "pbc_links": pbc_cards,
            "exceptions": [{
                "exception_ref": ex["exception_ref"], "title": ex.get("title") or "",
                "amount": ex.get("amount"), "severity": ex.get("severity") or "",
                "materiality_class": ex.get("materiality_class") or "",
                "workpaper_ref": ex.get("workpaper_ref") or "",
            } for ex in linked_exceptions],
            "exception_refs": exception_refs,
            "evidence_count": evidence_total,
            "evidence_breakdown": breakdown,
            "evidence_refs": evidence_refs,
            "status": status,
            "covered": status.startswith("Covered"),
            "gap": status.startswith("Gap"),
        })

    total = len(rows)
    with_procedures = sum(1 for r in rows if r["procedures_total"] > 0)
    with_evidence = sum(1 for r in rows if r["evidence_count"] > 0)
    covered = sum(1 for r in rows if r["covered"])
    deficiency_rows = [r for r in rows if r["ineffective_controls"]]
    gaps = [r for r in rows if r["gap"]]
    closed = sum(1 for r in rows if r["procedures_total"] > 0 and r["evidence_count"] > 0)
    summary = {
        "total": total,
        "with_procedures": with_procedures,
        "with_evidence": with_evidence,
        "closed": closed,
        "covered": covered,
        "deficiencies": len(deficiency_rows),
        "deficiency_refs": [r["risk_ref"] for r in deficiency_rows],
        "gaps": len(gaps),
        "gap_refs": [r["risk_ref"] for r in gaps],
        "closure_rate": round(closed / total, 4) if total else 1.0,
        "clean_coverage_rate": round(covered / total, 4) if total else 1.0,
        "by_status": status_counts,
        "evidence_total": sum(r["evidence_count"] for r in rows),
        "evidence_distinct": len(all_evidence_ids),
    }
    return {"engagement_id": engagement_id, "workpaper_ref": "WP-14", "summary": summary, "rows": rows}
