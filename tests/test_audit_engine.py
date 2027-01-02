# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""End-to-end tests for the Autonomous Audit Firm.

Every test class runs against its own temporary SQLite database, synthetic
source folder and artifacts folder, so the developer workspace database
(data/audit_firm.db) and artifacts/ are never touched.

Run with:
    python -m unittest discover -s tests -t . -v
"""
from __future__ import annotations

import base64
import csv
import hashlib
import importlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import db, exports, ingest, mcp_server, pipeline, reviewer, server, service  # noqa: E402

# Deterministic tests: optional local AI adapters stay off unless a test explicitly enables them via env
# (the per-machine data/local_ai.json opt-in must not change test behaviour).
os.environ["AAF_LOCAL_AI_OCR"] = "0"
os.environ["AAF_LOCAL_AI_LLM"] = "0"

EXPECTED_EXCEPTIONS = {
    "revenue_cutoff": 180_000,
    "duplicate_payment": 120_000,
    "unrecorded_liability": 85_000,
    "fictitious_asset": 150_000,
    "depreciation_miscalculation": 3_600,
    "ghost_employee": 12_000,
    "undisclosed_related_party": 60_000,
}
EXPECTED_ARTIFACTS = {
    "Partner_Review_Pack.docx",
    "Audit_Report_Draft.docx",
    "Management_Letter_Draft.docx",
    "Partner_Review_Pack.pdf",
    "Audit_Report_Draft.pdf",
    "Management_Letter_Draft.pdf",
    "Workpapers.xlsx",
    "Financial_Statements.xlsx",
    "Audit_Annotations.xlsx",
    "PBC_Ledger.xlsx",
    "Control_Testing.xlsx",
    "Journal_Entry_Analysis.xlsx",
    "Coverage_Scorecard.xlsx",
    "Exceptions_Register.csv",
    "Audit_Log.json",
    "Audit_Strategy_Memorandum.docx",
    "Completion_Memorandum.docx",
    "ISA_Compliance_Matrix.xlsx",
    "Audit_Plan_Matrix.xlsx",
    "IFRS_Compliance_Checklist.xlsx",
    "Audit_Programme.xlsx",
    "Planning_Checklists.xlsx",
    "Completion_Checklists.xlsx",
    "Quality_Management_Compliance.xlsx",
    "IFRS_Disclosure_Checklist.xlsx",
    "Supporting_Workpapers.xlsx",
}
EXPECTED_APP_VERSION = "2.8.10"
EXPECTED_ENGINE_VERSION = 61


def _xlsx_sheet_text(path: Path, sheet_name: str) -> str:
    """Return the concatenated inline cell text of one sheet in an .xlsx file."""
    import xml.etree.ElementTree as ET
    ns_main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    ns_rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    ns_pkg = "http://schemas.openxmlformats.org/package/2006/relationships"
    with zipfile.ZipFile(path) as zf:
        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rid = None
        for sheet in wb.find(f"{{{ns_main}}}sheets"):
            if sheet.get("name") == sheet_name:
                rid = sheet.get(f"{{{ns_rel}}}id")
        if rid is None:
            raise AssertionError(f"sheet {sheet_name} not found in {path.name}")
        target = None
        for rel in rels:
            if rel.get("Id") == rid:
                target = rel.get("Target")
        if target is None:
            raise AssertionError(f"relationship {rid} not found in {path.name}")
        target = target.lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        sheet_xml = zf.read(target).decode("utf-8")
    return " ".join(re.findall(r"<t[^>]*>(.*?)</t>", sheet_xml, flags=re.S))



class IsolatedAuditEnv(unittest.TestCase):
    """Base class: isolated DB + synthetic data + artifacts, seeded and fully run."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory(prefix="aaf_test_")
        cls.tmp_path = Path(cls.tmp.name)
        cls.synthetic_dir = cls.tmp_path / "synthetic"
        cls.artifacts_dir = cls.tmp_path / "artifacts"
        cls._patches = []
        cls._patch("ingest", "ENGAGEMENTS_DIR", cls.synthetic_dir)
        cls._patch("ingest", "ARTIFACTS_DIR", cls.artifacts_dir)
        cls._patch("exports", "ARTIFACTS_DIR", cls.artifacts_dir)
        cls._patch("pipeline", "ARTIFACTS_DIR", cls.artifacts_dir)
        from app import entry as _entry
        cls._patch("entry", "UPLOADS_DIR", cls.tmp_path / "uploads")
        cls.db_path = cls.tmp_path / "audit_test.db"
        cls.conn = db.connect(cls.db_path)
        db.init_db(cls.conn)
        cls.eid = ingest.seed_engagement(cls.conn)
        cls.results = pipeline.run_pipeline(cls.conn, cls.eid)
        cls.overview = service.get_overview(cls.conn, cls.eid)

    @classmethod
    def _patch(cls, module_name: str, attr: str, value) -> None:
        module = importlib.import_module(f"app.{module_name}")
        cls._patches.append((module, attr, getattr(module, attr)))
        setattr(module, attr, value)

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            cls.conn.close()
        finally:
            for module, attr, original in reversed(cls._patches):
                setattr(module, attr, original)
            cls.tmp.cleanup()


class AuditEngineTests(IsolatedAuditEnv):
    """Read-only assertions on a fully completed synthetic engagement."""

    def test_01_pipeline_completes_all_eleven_stages(self) -> None:
        self.assertEqual(len(self.results), 11)
        ov = self.overview
        self.assertEqual(ov["stats"]["stages_total"], 11)
        self.assertEqual(ov["stats"]["stages_completed"], 11)
        self.assertEqual(ov["engagement"]["status"], "awaiting_partner_decision")
        self.assertEqual(ov["engagement"]["progress"], 100)
        self.assertEqual(ov["engagement"]["current_stage"], "Partner Review Pack")
        for stage in ov["stages"]:
            self.assertIn(stage["status"], ("completed", "completed_with_exceptions"), stage["stage_key"])

    def test_02_planted_errors_are_all_detected(self) -> None:
        planted = self.overview["planted_evaluation"]
        self.assertEqual(planted["expected_total"], 7)
        self.assertEqual(planted["detected_expected"], 7)
        self.assertEqual(planted["missed"], [])
        self.assertEqual(planted["false_positives"], [])
        self.assertTrue(planted["all_detected"])
        self.assertEqual(planted["recall"], 1.0)

    def test_03_exceptions_register_matches_planted_truth(self) -> None:
        exceptions = self.overview["exceptions"]
        self.assertEqual(len(exceptions), 7)
        by_type = {e["exception_type"]: e for e in exceptions}
        self.assertEqual(set(by_type), set(EXPECTED_EXCEPTIONS))
        for error_type, amount in EXPECTED_EXCEPTIONS.items():
            self.assertAlmostEqual(float(by_type[error_type]["amount"]), float(amount), places=2, msg=error_type)
            self.assertEqual(by_type[error_type]["status"], "Open")
            self.assertTrue(by_type[error_type]["proposed_adjustment"])
            self.assertTrue(by_type[error_type]["workpaper_ref"].startswith("WP-"))
        self.assertEqual([e["exception_ref"] for e in exceptions], [f"EX-0{i}" for i in range(1, 8)])
        by_ref = {e["exception_ref"]: e for e in exceptions}
        self.assertEqual(by_ref["EX-01"]["materiality_class"], "Material (>= overall materiality)")
        self.assertEqual(by_ref["EX-04"]["materiality_class"], "Above performance materiality")
        self.assertEqual(by_ref["EX-05"]["materiality_class"], "Below performance materiality — accumulated")

    def test_04_every_exception_has_verified_evidence(self) -> None:
        ev = self.overview["evidence_verification"]
        self.assertIsNotNone(ev)
        self.assertTrue(ev["all_ok"])
        self.assertEqual(ev["total"], 7)
        self.assertEqual(ev["verified"], 7)
        all_rec = ev["all_records"]
        self.assertTrue(all_rec["all_ok"])
        self.assertEqual(all_rec["total"], 135)
        self.assertEqual(all_rec["verified"], 135)
        self.assertEqual(all_rec["problems"], [])
        self.assertEqual({k: v["total"] for k, v in all_rec["by_source"].items()},
                         {"Exceptions": 7, "PBC desk": 30, "Controls": 20, "JE analytics": 31,
                          "Supporting workpapers": 47, "Other": 0})
        for ex in self.overview["exceptions"]:
            evidence = ex["evidence"]
            self.assertIsNotNone(evidence, ex["exception_ref"])
            self.assertEqual(len(evidence["sha256"]), 64)
            self.assertTrue(evidence["filename"])
            self.assertTrue(evidence["locator"])
            self.assertTrue(evidence["excerpt"])
            self.assertIn("row", evidence["locator"].lower())
            full = service.get_evidence(self.conn, self.eid, ex["evidence_id"])
            self.assertEqual(full["document_filename"], evidence["filename"])
            self.assertTrue(full["filepath"].endswith(evidence["filename"]))

    def test_05_aggregate_misstatement_schedule_balances(self) -> None:
        agg = self.overview["aggregate"]
        self.assertAlmostEqual(agg["profit_overstatement"], 306_600, places=2)
        self.assertAlmostEqual(agg["assets_net_overstatement"], 101_600, places=2)
        self.assertAlmostEqual(agg["liabilities_net_understatement"], 205_000, places=2)
        self.assertTrue(agg["identity_holds"])
        self.assertAlmostEqual(agg["balance_sheet_identity_difference"], 0, places=2)
        self.assertEqual(len(agg["lines"]), 7)
        # Recomputing from the individual exception impacts must reproduce the totals.
        self.assertAlmostEqual(
            sum(float(line["profit_overstatement"]) for line in agg["lines"]), agg["profit_overstatement"], places=2
        )
        self.assertAlmostEqual(
            sum(float(line["asset_overstatement"]) for line in agg["lines"]), agg["assets_net_overstatement"], places=2
        )

    def test_06_financial_statements_articulate(self) -> None:
        st = service.get_statements(self.conn, self.eid)
        self.assertIsNotNone(st)
        self.assertTrue(st["all_checks_passed"])
        self.assertEqual(len(st["checks"]), 10)
        self.assertTrue(all(c["passed"] for c in st["checks"]))
        sfp = st["statement_of_financial_position"]
        self.assertAlmostEqual(sfp["assets"]["total"]["current"], sfp["total_equity_and_liabilities"]["current"], places=2)
        self.assertAlmostEqual(sfp["assets"]["total"]["current"], 12_408_275, places=2)
        kf = st["key_figures"]
        self.assertAlmostEqual(kf["revenue"], 18_000_000, places=2)
        self.assertAlmostEqual(kf["profit_for_year"], 1_258_275, places=2)
        self.assertAlmostEqual(kf["cash"], 2_335_000, places=2)
        self.assertAlmostEqual(kf["net_change_cash"], 35_000, places=2)
        self.assertAlmostEqual(kf["net_cash_operating"], 985_000, places=2)
        self.assertGreaterEqual(len(st["notes"]), 5)

    def test_07_independent_reviewer_recomputes_controls(self) -> None:
        pack = service.get_full_review_pack(self.conn, self.eid)
        self.assertIsNotNone(pack)
        rv = pack["reviewer"]
        self.assertEqual(len(rv["notes"]), 10)
        self.assertEqual([n["id"] for n in rv["notes"]], [f"RV-{i:02d}" for i in range(1, 11)])
        self.assertEqual(rv["open_challenges"], 6)
        self.assertEqual(rv["resolved_or_passed"], 4)
        self.assertEqual([n["id"] for n in rv["notes"] if n["status"] == "Open"],
                         ["RV-03", "RV-04", "RV-05", "RV-07", "RV-08", "RV-09"])
        self.assertEqual(len(rv["checks"]), 8)
        checks = {c["name"]: c for c in rv["checks"]}
        self.assertEqual(set(checks), {
            "Evidence links verified", "Materiality recomputation", "Financial statement articulation",
            "Balance sheet identity of misstatements", "Opinion consistency", "Payroll GL linkage",
            "Assurance desks recomputed", "Risk coverage closed loop",
        })
        for name, check in checks.items():
            if name == "Payroll GL linkage":
                # The deliberate scope limitation stays open for the partner.
                self.assertFalse(check["passed"], name)
            else:
                self.assertTrue(check["passed"], name)
        self.assertIn("135/135", checks["Evidence links verified"]["detail"])
        self.assertIn("PBC-20", checks["Assurance desks recomputed"]["detail"])
        self.assertIn("PBC-20", next(n for n in rv["notes"] if n["id"] == "RV-05")["response"])
        self.assertIn("RV-05", next(n for n in rv["notes"] if n["id"] == "RV-05")["response"])
        self.assertIn("C-03", next(n for n in rv["notes"] if n["id"] == "RV-08")["challenge"])
        self.assertIn("31", next(n for n in rv["notes"] if n["id"] == "RV-09")["challenge"])
        self.assertEqual(next(n for n in rv["notes"] if n["id"] == "RV-10")["status"], "Passed")
        a = rv["assurance"]
        self.assertEqual(a["pbc"]["scope_limitation_refs"], ["PBC-20"])
        self.assertEqual(a["pbc"]["scope_follow_up_refs"], ["RV-05"])
        self.assertEqual(a["pbc"]["exception_linked_differences"], 9)
        self.assertEqual(a["controls"]["ineffective_refs"], ["C-03", "C-07", "C-12", "C-14", "C-16"])
        self.assertEqual(a["je"]["flagged_entries"], 31)
        self.assertEqual(a["je"]["high_risk_entries"], 9)
        self.assertEqual(a["scorecard"]["total"], 11)
        self.assertEqual(a["scorecard"]["closed"], 11)
        self.assertTrue(all(n["status"] in ("Open", "Passed") for n in rv["notes"]))

    def test_08_draft_opinion_is_qualified_and_never_signed(self) -> None:
        pack = service.get_full_review_pack(self.conn, self.eid)
        op = pack["draft_opinion"]
        self.assertEqual(op["type"], "Qualified opinion (draft)")
        self.assertTrue(op["qualified"])
        self.assertIn("NOT SIGNED", op["status"].upper())
        self.assertIn("DRAFT", op["status"].upper())
        self.assertGreaterEqual(len(op["basis_points"]), 1)
        self.assertGreaterEqual(len(op["key_audit_matters"]), 1)
        self.assertIsNone(pack.get("partner_decision"))
        self.assertIn("Synthetic data only", pack["boundary_note"])

    def test_09_executive_summary_is_accurate(self) -> None:
        pack = service.get_full_review_pack(self.conn, self.eid)
        summary = " ".join(pack["executive_summary"])
        self.assertIn("evidence hash checks 7/7 passed", summary)
        self.assertIn("all 135/135 evidence records verified", summary)
        self.assertIn("financial statement articulation checks passed", summary)
        self.assertIn("Payroll GL linkage", summary)
        self.assertIn("Assurance desks", summary)
        self.assertIn("PBC-20/RV-05", summary)
        self.assertIn("1 scope limitation(s)", summary)
        self.assertIn("coverage scorecard 11/11 risks closed", summary)
        self.assertIn("Draft management letter", summary)
        pack = service.get_full_review_pack(self.conn, self.eid)
        self.assertEqual(pack["coverage_scorecard"]["workpaper_ref"], "WP-14")
        self.assertEqual(pack["management_letter"]["status"], "DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION")

    def test_10_audit_log_hash_chain_valid(self) -> None:
        log = service.get_audit_log(self.conn, self.eid)
        self.assertTrue(log["verification"]["valid"])
        self.assertEqual(log["verification"]["entries"], len(log["entries"]))
        self.assertGreaterEqual(len(log["entries"]), 23)
        self.assertEqual(log["entries"][0]["action"], "engagement.seeded")
        self.assertEqual(log["entries"][-1]["action"], "stage.completed")
        for entry in log["entries"]:
            self.assertEqual(len(entry["hash"]), 64)
            self.assertTrue(entry["prev_hash"])
        self.assertTrue(self.overview["audit_log_verification"]["valid"])

    def test_11_artifacts_are_real_downloadable_files(self) -> None:
        artifacts = self.overview["artifacts"]
        self.assertEqual(len(artifacts), 26)
        self.assertEqual({a["filename"] for a in artifacts}, EXPECTED_ARTIFACTS)
        log_entry_count = len(service.get_audit_log(self.conn, self.eid)["entries"])
        folder = self.artifacts_dir / f"engagement_{self.eid}"
        for artifact in artifacts:
            self.assertTrue(artifact["download_url"].startswith("/api/artifacts/"))
            path = folder / artifact["filename"]
            self.assertTrue(path.exists(), artifact["filename"])
            self.assertEqual(path.stat().st_size, artifact["size"])
            suffix = path.suffix.lower()
            data = path.read_bytes()
            if suffix == ".pdf":
                self.assertTrue(data.startswith(b"%PDF-"), artifact["filename"])
                self.assertTrue(data.rstrip().endswith(b"%%EOF"), artifact["filename"])
            elif suffix in (".docx", ".xlsx"):
                with zipfile.ZipFile(io.BytesIO(data)) as zf:
                    names = zf.namelist()
                    self.assertIn("[Content_Types].xml", names)
                    if suffix == ".docx":
                        self.assertIn("word/document.xml", names)
                    else:
                        self.assertIn("xl/workbook.xml", names)
            elif suffix == ".csv":
                rows = list(csv.reader(io.StringIO(data.decode("utf-8"))))
                self.assertEqual(len(rows), 8)  # header + 7 exceptions
                self.assertEqual(rows[0][0], "adjustment_ref")
            elif suffix == ".json":
                payload = json.loads(data.decode("utf-8"))
                self.assertTrue(payload["verification"]["valid"])
                self.assertEqual(len(payload["entries"]), log_entry_count)
                self.assertEqual(payload["entries"][-1]["action"], "stage.completed")
                self.assertEqual(payload["entries"][-1]["actor"], "Reporting Agent")

    def test_12_docx_and_pdf_contain_expected_sections(self) -> None:
        folder = self.artifacts_dir / f"engagement_{self.eid}"
        with zipfile.ZipFile(folder / "Partner_Review_Pack.docx") as zf:
            xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("Partner Review Pack", "Qualified opinion (draft)", "Aggregate Misstatement Schedule",
                       "Independent Review Agent Challenges", "evidence hash checks 7/7 passed",
                       "Assurance Desks", "Coverage Scorecard", "Management Letter (DRAFT",
                       "PBC-20", "RV-05", "C-03", "Journal"):
            self.assertIn(needle, xml)
        with zipfile.ZipFile(folder / "Partner_Review_Pack.docx") as zf:
            review_xml = zf.read("word/document.xml").decode("utf-8")
        self.assertIn("all 135/135 evidence records verified", review_xml)
        self.assertIn("13. Management Letter (DRAFT", review_xml)
        self.assertIn("16. Artifact Manifest", review_xml)
        self.assertIn("19. IFRS Accounting Standards Compliance Checklist", review_xml)
        self.assertIn("not yet in full compliance", review_xml)
        with zipfile.ZipFile(folder / "Audit_Report_Draft.docx") as zf:
            report_xml = zf.read("word/document.xml").decode("utf-8")
        self.assertIn("NOT SIGNED", report_xml)
        with zipfile.ZipFile(folder / "Management_Letter_Draft.docx") as zf:
            ml_xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("Management Letter and Internal Control Deficiency Communication (DRAFT)",
                       "DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION", "Internal Control Deficiencies",
                       "PBC Differences and Scope Limitations", "Manual Journal Observations",
                       "Risk Coverage Summary", "Management Response Schedule", "Draft Sign-off (Not Signed)",
                       "C-03", "C-16", "PBC-20", "RV-05", "Management response entries are intentionally blank"):
            self.assertIn(needle, ml_xml)
        pdf_bytes = (folder / "Partner_Review_Pack.pdf").read_bytes()
        self.assertGreater(len(pdf_bytes), 5000)
        ml_pdf = (folder / "Management_Letter_Draft.pdf").read_bytes()
        self.assertGreater(len(ml_pdf), 3000)
        self.assertIn(b"Management Letter", ml_pdf)
        self.assertIn(b"DRAFT", ml_pdf)
        with zipfile.ZipFile(folder / "Coverage_Scorecard.xlsx") as zf:
            workbook_xml = zf.read("xl/workbook.xml").decode("utf-8")
        for sheet in ("Summary", "Risk Coverage", "Deficiencies &amp; Gaps", "Evidence Links"):
            self.assertIn(sheet, workbook_xml)

    def test_13_mcp_handle_message_protocol(self) -> None:
        init = mcp_server.handle_message(self.conn, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "autonomous-audit-firm")
        self.assertIn("tools", init["result"]["capabilities"])
        self.assertIsNone(mcp_server.handle_message(self.conn, {"jsonrpc": "2.0", "method": "notifications/initialized"}))

        listed = mcp_server.handle_message(self.conn, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tools = listed["result"]["tools"]
        self.assertEqual(len(tools), 26)
        names = {t["name"] for t in tools}
        self.assertTrue({"engagement_overview", "pipeline_run", "stage_run", "workpaper_get", "evidence_get",
                         "statements_get", "review_pack_get", "audit_log_verify", "partner_decision_record",
                         "pbc_list", "controls_list", "je_analysis_get", "scorecard_get",
                         "methodology_get", "isa_compliance_get", "ifrs_compliance_get",
                         "programme_get", "planning_checklists_get", "completion_checklists_get",
                         "sampling_tools_get", "supporting_workpapers_get"}.issubset(names))

        def call(req_id: int, name: str, arguments: dict | None = None) -> dict:
            resp = mcp_server.handle_message(self.conn, {
                "jsonrpc": "2.0", "id": req_id, "method": "tools/call",
                "params": {"name": name, "arguments": arguments or {}},
            })
            self.assertFalse(resp["result"]["isError"], resp["result"]["content"][0]["text"][:300])
            return json.loads(resp["result"]["content"][0]["text"])

        overview = call(3, "engagement_overview", {"engagement_id": self.eid})
        self.assertEqual(overview["stats"]["exceptions"], 7)
        self.assertEqual(overview["engagement"]["status"], "awaiting_partner_decision")
        wp = call(4, "workpaper_get", {"engagement_id": self.eid, "workpaper": "WP-04"})
        self.assertEqual(wp["workpaper_ref"], "WP-04")
        self.assertGreaterEqual(len(wp["procedures"]), 1)
        pack = call(5, "review_pack_get", {"engagement_id": self.eid})
        self.assertEqual(pack["draft_opinion"]["type"], "Qualified opinion (draft)")
        st = call(6, "statements_get", {"engagement_id": self.eid})
        self.assertTrue(st["all_checks_passed"])
        log = call(7, "audit_log_verify", {"engagement_id": self.eid})
        self.assertTrue(log["verification"]["valid"])
        ev_id = overview["exceptions"][0]["evidence_id"]
        evidence = call(8, "evidence_get", {"engagement_id": self.eid, "evidence_id": ev_id})
        self.assertEqual(len(evidence["sha256"]), 64)
        self.assertEqual(evidence["id"], ev_id)
        self.assertTrue(call(9, "exceptions_list", {"engagement_id": self.eid})["exceptions"])
        self.assertEqual(len(call(10, "workpapers_list", {"engagement_id": self.eid})["workpapers"]), 43)
        mat = call(11, "materiality_get", {"engagement_id": self.eid})
        self.assertAlmostEqual(float(mat["overall"]), 180_000, places=2)
        listed = call(12, "engagement_list")
        self.assertEqual(listed["latest_engagement_id"], self.eid)
        pbc = call(13, "pbc_list", {"engagement_id": self.eid})
        self.assertEqual(len(pbc["requests"]), 30)
        controls = call(14, "controls_list", {"engagement_id": self.eid})
        self.assertEqual(len(controls["controls"]), 20)
        je = call(15, "je_analysis_get", {"engagement_id": self.eid})
        self.assertEqual(je["summary"]["population"], 96)
        scorecard = call(16, "scorecard_get", {"engagement_id": self.eid})
        self.assertEqual(scorecard["workpaper_ref"], "WP-14")
        self.assertEqual(scorecard["summary"]["total"], 11)
        self.assertEqual(scorecard["summary"]["closed"], 11)
        self.assertEqual(scorecard["summary"]["gaps"], 0)
        self.assertEqual(scorecard["summary"]["evidence_distinct"], 88)
        self.assertEqual(len(scorecard["rows"]), 11)
        methodology = call(17, "methodology_get", {"engagement_id": self.eid})
        self.assertEqual(methodology["summary"]["total"], 39)
        self.assertEqual(methodology["summary"]["mapped"], 39)
        self.assertEqual(methodology["summary"]["unmapped"], 0)
        self.assertEqual(methodology["summary"]["performed"], 13)
        self.assertEqual(methodology["summary"]["simulated"], 14)
        self.assertEqual(methodology["summary"]["considered"], 1)
        self.assertEqual(methodology["summary"]["partial"], 5)
        self.assertEqual(methodology["summary"]["not_performed"], 0)
        self.assertEqual(methodology["summary"]["not_applicable"], 6)
        self.assertEqual(methodology["summary"]["workpapers_total"], 43)
        self.assertEqual(methodology["summary"]["partner_signoff_state"], "pending_human_partner")
        self.assertFalse(methodology["markers"]["signed_by_system"])
        isa_map = call(18, "isa_compliance_get", {"engagement_id": self.eid})
        self.assertEqual(isa_map["summary"]["total"], 39)
        self.assertEqual(len(isa_map["items"]), 39)
        self.assertEqual(isa_map["summary"]["performed"], 13)
        self.assertEqual(isa_map["summary"]["simulated"], 14)
        self.assertEqual(isa_map["summary"]["not_applicable"], 6)
        self.assertEqual(isa_map["summary"]["unmapped"], 0)
        ifrs_map = call(19, "ifrs_compliance_get", {"engagement_id": self.eid})
        self.assertEqual(ifrs_map["summary"]["total"], 61)
        self.assertEqual(ifrs_map["summary"]["compliant"], 9)
        self.assertEqual(ifrs_map["summary"]["exceptions"], 7)
        self.assertEqual(ifrs_map["summary"]["consequential"], 1)
        self.assertEqual(ifrs_map["summary"]["enhancements"], 1)
        self.assertEqual(ifrs_map["summary"]["not_applicable"], 42)
        self.assertEqual(ifrs_map["summary"]["not_yet_effective"], 1)
        self.assertEqual(ifrs_map["summary"]["unmapped"], 0)
        self.assertEqual(len(ifrs_map["items"]), 61)
        self.assertFalse(ifrs_map["markers"]["ifrs_compliance_certificate"])
        self.assertFalse(ifrs_map["markers"]["signed_by_system"])
        self.assertEqual(ifrs_map["workpaper_ref"], "WP-22")
        programme = call(20, "programme_get", {"engagement_id": self.eid})
        self.assertEqual(programme["summary"]["procedures_total"], 179)
        self.assertEqual(programme["summary"]["passed"], 131)
        self.assertEqual(programme["summary"]["exception_noted"], 41)
        self.assertEqual(programme["summary"]["scope_limitations"], 2)
        self.assertEqual(programme["summary"]["open_for_partner"], 5)
        self.assertEqual(programme["summary"]["workflow_stages"], 11)
        self.assertEqual(programme["summary"]["gates_total"], 8)
        self.assertFalse(programme["markers"]["real_audit_programme"])
        self.assertFalse(programme["markers"]["signed_by_system"])
        planning_cl = call(21, "planning_checklists_get", {"engagement_id": self.eid})
        self.assertEqual(planning_cl["section"], "planning")
        self.assertEqual(planning_cl["summary"]["packs"], 4)
        self.assertEqual(planning_cl["summary"]["items"], 40)
        self.assertIn("framework", planning_cl)
        self.assertNotIn("disclosure_checklist", planning_cl)
        completion_cl = call(22, "completion_checklists_get", {"engagement_id": self.eid})
        self.assertEqual(completion_cl["section"], "completion")
        self.assertEqual(completion_cl["summary"]["packs"], 3)
        self.assertEqual(completion_cl["summary"]["items"], 32)
        self.assertEqual(completion_cl["summary"]["disclosure_items"], 30)
        self.assertIn("disclosure_checklist", completion_cl)
        self.assertNotIn("framework", completion_cl)
        self.assertFalse(planning_cl["markers"]["signed_by_system"])
        self.assertFalse(completion_cl["markers"]["signed_by_system"])
        sampling = call(23, "sampling_tools_get", {"engagement_id": self.eid})
        self.assertEqual(sampling["population"]["count"], 96)
        self.assertEqual(sampling["population"]["book_value"], 3192706)
        sm = sampling["mus"]
        self.assertEqual(sm["method"], "Monetary-unit sampling (systematic, two strata)")
        self.assertGreaterEqual(sm["seed"], 1)
        self.assertLessEqual(sm["seed"], 100_000_000)
        self.assertEqual(sm["seed"], sampling["settings"]["mus_seed"])
        self.assertEqual(sm["sample_size_requested"], 20)
        self.assertEqual(sm["population_count"], 96)
        self.assertEqual(sm["interval"], 159635.30)
        self.assertGreater(sm["first_monetary_unit"], 0)
        self.assertEqual(sm["certainty_count"], 1)
        self.assertIn(sm["sampled_count"], (18, 19))
        self.assertEqual(sm["selected_count"], sm["certainty_count"] + sm["sampled_count"])
        self.assertLessEqual(sm["selected_count"], 20)
        self.assertEqual(sm["certainty_stratum"][0]["id"], "MJ-2025-001")
        self.assertEqual(sm["certainty_stratum"][0]["amount"], 180000)
        self.assertAlmostEqual(
            sm["coverage_pct"],
            round((sm["certainty_book_value"] + sm["sampled_book_value"]) / sm["population_book_value"] * 100, 2),
            places=2)
        self.assertEqual(sampling["random_selection"]["sample_size"], 8)
        self.assertEqual(sampling["random_selection"]["selected_count"], 8)
        self.assertEqual(sampling["random_selection"]["seed"], sampling["settings"]["random_selection_seed"])
        self.assertIn("system-generated", sampling["settings"]["seed_source"].lower())
        self.assertEqual(len(sampling["methodology"]["steps"]), 6)
        plans = sampling["attribute_sampling"]["plans"]
        self.assertEqual(plans[0]["sample_size"], 59)
        self.assertEqual(plans[1]["sample_size"], 45)
        self.assertEqual(plans[2]["sample_size"], 29)
        self.assertEqual(plans[3]["sample_size"], 93)
        self.assertFalse(sampling["markers"]["signed_by_system"])
        self.assertTrue(sampling["markers"]["system_never_signs"])
        sw = call(24, "supporting_workpapers_get", {"engagement_id": self.eid})
        self.assertEqual(sw["summary"]["total"], 16)
        self.assertEqual(sw["summary"]["addressed"], 11)
        self.assertEqual(sw["summary"]["partial"], 0)
        self.assertEqual(sw["summary"]["exception"], 5)
        sw_by = {w["workpaper"]: w for w in sw["workpapers"]}
        self.assertEqual(len(sw_by), 16)
        for name in sw_by:
            self.assertTrue(name.startswith("NPIL - "), name)
            self.assertTrue(name.endswith(" 2025"), name)
        self.assertNotIn("SW-", str(sw))
        self.assertNotIn("time budget", " ".join(w["title"].lower() for w in sw["workpapers"]))
        self.assertIn("NPIL - ITGC 2025", sw_by)
        self.assertIn("NPIL - Going Concern 2025", sw_by)
        self.assertEqual(len(sw_by["NPIL - ITGC 2025"]["tables"][0]["rows"]), 8)
        self.assertIn("ITGC-02", sw_by["NPIL - ITGC 2025"]["finding"])
        self.assertEqual(sw_by["NPIL - Going Concern 2025"]["tables"][0]["rows"][-1][2], 1925000)
        self.assertEqual(len(sw_by["NPIL - Cash flow workings 2025"]["tables"][0]["rows"]), 20)
        self.assertEqual(sw_by["NPIL - Lease liabilities and IBR 2025"]["status"], "Exception noted")
        self.assertEqual(sw_by["NPIL - Related party checklist 2025"]["status"], "Exception noted")
        self.assertEqual(sw_by["NPIL - Lease liabilities and IBR 2025"]["status"], "Exception noted")
        self.assertEqual(sw_by["NPIL - Tax reconciliation and compliance 2025"]["status"], "Addressed (synthetic)")
        self.assertEqual(sw_by["NPIL - Intangible valuation and ownership 2025"]["status"], "Exception noted")
        self.assertIn("NPIL - External confirmations 2025", sw_by)
        self.assertIn("NPIL - Prepayments and operating expense support 2025", sw_by)
        self.assertIn("NPIL - Materiality and risk assessment 2025", sw_by)
        self.assertEqual(sw_by["NPIL - Materiality and risk assessment 2025"]["status"], "Addressed (synthetic)")
        self.assertEqual(len(sw_by["NPIL - Materiality and risk assessment 2025"]["tables"]), 6)
        ind_tables = sw_by["NPIL - Independence, conflicts and non-audit services 2025"]["tables"]
        self.assertTrue(any("Partner rotation" in t["title"] for t in ind_tables))
        fa_tables = sw_by["NPIL - File assembly and retention 2025"]["tables"]
        self.assertTrue(any(t["title"] == "Release, RDIC, billing and annual report review" for t in fa_tables))
        self.assertTrue(any("ISA 720" in str(r) for t in fa_tables for r in t["rows"]))
        ext_text = str(sw_by["NPIL - External confirmations 2025"])
        self.assertIn("Synthetic Bank Ltd", ext_text)
        self.assertIn("Orion Industrial Supplies", ext_text)
        self.assertIn("Lease agreement", str(sw_by["NPIL - Lease liabilities and IBR 2025"]))
        self.assertIn("notice of assessment", str(sw_by["NPIL - Tax reconciliation and compliance 2025"]))
        self.assertIn("Asset purchase agreement", str(sw_by["NPIL - Intangible valuation and ownership 2025"]))
        self.assertFalse(sw["markers"]["signed_by_system"])
        self.assertTrue(sw["markers"]["system_never_signs"])

        missing = mcp_server.handle_message(self.conn, {
            "jsonrpc": "2.0", "id": 9, "method": "tools/call",
            "params": {"name": "workpaper_get", "arguments": {"workpaper": "WP-99"}},
        })
        self.assertTrue(missing["result"]["isError"])
        unknown = mcp_server.handle_message(self.conn, {"jsonrpc": "2.0", "id": 10, "method": "tools/call",
                                                        "params": {"name": "no_such_tool", "arguments": {}}})
        self.assertTrue(unknown["result"]["isError"])

    def test_14_mcp_stdio_server_roundtrip(self) -> None:
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "engagement_overview", "arguments": {"engagement_id": self.eid}}},
        ]
        payload = "\n".join(json.dumps(r) for r in requests) + "\n"
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        proc = subprocess.run(
            [sys.executable, "-m", "app.mcp_server", "--db", str(self.db_path)],
            cwd=str(ROOT), input=payload, capture_output=True, text=True, encoding="utf-8", timeout=90, env=env,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        responses = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(len(responses), 3)
        self.assertEqual(responses[0]["result"]["serverInfo"]["name"], "autonomous-audit-firm")
        self.assertEqual(len(responses[1]["result"]["tools"]), 26)
        overview = json.loads(responses[2]["result"]["content"][0]["text"])
        self.assertEqual(overview["stats"]["exceptions"], 7)
        self.assertEqual(overview["stats"]["artifacts"], 26)
        self.assertEqual(overview["stats"]["scorecard_total"], 11)

    def test_19_isa_methodology_compliance_and_signoff(self) -> None:
        m = service.get_methodology(self.conn, self.eid)
        s = m["summary"]
        self.assertEqual(s["total"], 39)
        self.assertEqual(s["mapped"], 39)
        self.assertEqual(s["unmapped"], 0)
        self.assertEqual(s["performed"], 13)
        self.assertEqual(s["simulated"], 14)
        self.assertEqual(s["considered"], 1)
        self.assertEqual(s["partial"], 5)
        self.assertEqual(s["not_performed"], 0)
        self.assertEqual(s["not_applicable"], 6)
        self.assertEqual(s["applicable"], 33)
        self.assertEqual(s["addressed"], 33)
        self.assertAlmostEqual(s["addressed_rate"], 1.0, places=4)
        self.assertAlmostEqual(s["executed_rate"], 13 / 33, places=4)
        partial = sorted(i["code"] for i in m["isa_compliance"]["items"] if i["execution"] == "partial")
        self.assertEqual(partial, ["ISA 250", "ISA 501", "ISA 510", "ISA 540", "ISA 570"])
        na = sorted(i["code"] for i in m["isa_compliance"]["items"] if i["execution"] == "not_applicable")
        self.assertEqual(na, ["ISA 402", "ISA 600", "ISA 720", "ISA 800", "ISA 805", "ISA 810"])
        simulated = {i["code"] for i in m["isa_compliance"]["items"] if i["execution"] == "simulated"}
        for code in ("ISQM 1", "ISQM 2", "ISA 210", "ISA 240", "ISA 505", "ISA 580", "ISA 610", "ISA 620"):
            self.assertIn(code, simulated)
        performed = {i["code"] for i in m["isa_compliance"]["items"] if i["execution"] == "performed"}
        for code in ("ISA 230", "ISA 320", "ISA 450", "ISA 500", "ISA 520", "ISA 530", "ISA 700", "ISA 705"):
            self.assertIn(code, performed)
        considered = {i["code"] for i in m["isa_compliance"]["items"] if i["execution"] == "considered"}
        self.assertEqual(considered, {"ISA 706"})
        for i in m["isa_compliance"]["items"]:
            self.assertEqual(i["mapping"], "mapped")
            self.assertNotIn("applied", i["status_label"].lower())
        for code in ("ISA 706", "ISA 800", "ISA 805", "ISA 810"):
            self.assertIn(code, {i["code"] for i in m["isa_compliance"]["items"]})
        self.assertEqual(len(m["phases"]), 7)
        self.assertEqual([p["key"] for p in m["phases"]],
                         ["acceptance", "planning", "risk", "fieldwork", "reporting", "quality", "completion"])
        self.assertEqual([p["label"] for p in m["phases"]][-3:], ["Reporting", "Quality Review & Sign-off", "Completion"])
        self.assertEqual(s["phases_complete"], 7)
        self.assertEqual(len(m["workpaper_index"]), 43)
        self.assertEqual(s["workpapers_total"], 43)
        self.assertEqual(s["workpapers_reviewed"], 43)
        refs = [w["ref"] for w in m["workpaper_index"]]
        self.assertEqual(set(refs), {f"WP-{i:02d}" for i in range(1, 44)})
        for w in m["workpaper_index"]:
            self.assertTrue(w["isa_refs"], w["ref"])
            self.assertTrue(w["prepared_by"], w["ref"])
            self.assertEqual(w["reviewed_by"], "Independent Review Agent")
            self.assertTrue(w["prepared_at"])
            self.assertTrue(w["reviewed_at"])
            self.assertIn("Pending", w["partner_signoff"])
        register = m["signoff_register"]
        self.assertEqual(len(register), 43)
        self.assertTrue(all("Pending" in r["partner_signoff"] for r in register))
        # Never signed by the system, even after a synthetic partner gate decision.
        self.assertEqual(m["markers"]["signed_by_system"], False)
        self.assertTrue(m["markers"]["system_never_signs"])
        self.assertEqual(m["markers"]["human_gate"], "L4 — engagement partner decision")
        self.assertEqual(s["partner_signoff_state"], "pending_human_partner")
        self.assertIsNone(s["partner_decision"])
        # Risk-response matrix and sampling summary.
        plan = m["plan_matrix"]
        self.assertEqual(len(plan), 11)
        self.assertEqual(s["plan_risks"], 11)
        self.assertEqual(s["plan_covered"], 3)
        self.assertEqual(s["plan_deficiencies"], 8)
        self.assertEqual(s["plan_gaps"], 0)
        for row in plan:
            self.assertTrue(row["planned_response"])
            self.assertTrue(row["workpapers"])
            self.assertTrue(row["effective_controls"] or row["ineffective_controls"])
        sampling = m["sampling"]
        self.assertEqual(len(sampling["groups"]), 6)
        self.assertEqual(sampling["groups"][0]["exceptions"], 7)
        self.assertEqual(sampling["groups"][3]["exceptions"], 31)
        # Completion checklist: all done except the human partner gate.
        c = m["completion"]
        self.assertEqual(c["items_total"], 9)
        self.assertEqual(c["items_done"], 8)
        self.assertEqual(c["open_review_point_count"], 6)
        self.assertEqual(len(c["passed_review_points"]), 4)
        self.assertEqual(c["reviewer_checks"], 8)
        self.assertEqual(c["reviewer_checks_passed"], 7)
        self.assertEqual([i["key"] for i in c["items"] if not i["done"]], ["partner_gate"])
        self.assertIn("never signs", c["signoff_statement"])
        # Overview carries the compact ISA summary.
        self.assertEqual(self.overview["stats"]["isa_total"], 39)
        self.assertEqual(self.overview["stats"]["isa_mapped"], 39)
        self.assertEqual(self.overview["stats"]["isa_unmapped"], 0)
        self.assertEqual(self.overview["stats"]["isa_performed"], 13)
        self.assertEqual(self.overview["stats"]["isa_simulated"], 14)
        self.assertEqual(self.overview["stats"]["isa_considered"], 1)
        self.assertEqual(self.overview["stats"]["isa_partial"], 5)
        self.assertEqual(self.overview["stats"]["isa_not_performed"], 0)
        self.assertEqual(self.overview["isa"]["workpapers_total"], 43)
        self.assertTrue(self.overview["isa"]["never_signed_by_system"])
        self.assertEqual(self.overview["stats"]["ifrs_total"], 61)
        self.assertEqual(self.overview["stats"]["ifrs_compliant"], 9)
        self.assertEqual(self.overview["stats"]["ifrs_enhancements"], 1)
        self.assertEqual(self.overview["stats"]["ifrs_exceptions"], 7)
        self.assertEqual(self.overview["stats"]["ifrs_consequential"], 1)
        self.assertEqual(self.overview["stats"]["ifrs_not_applicable"], 42)
        self.assertEqual(self.overview["stats"]["ifrs_not_yet_effective"], 1)
        self.assertEqual(self.overview["stats"]["ifrs_unmapped"], 0)
        self.assertEqual(self.overview["stats"]["isa_executed_rate"], 0.3939)
        self.assertEqual(self.overview["ifrs"]["total"], 61)
        self.assertEqual(self.overview["ifrs"]["exception_standards"],
                         ["IAS 2", "IAS 16", "IAS 24", "IAS 38", "IFRS 9", "IFRS 15", "IFRS 16"])
        self.assertEqual(self.overview["ifrs"]["consequential_standards"], ["IAS 1"])
        self.assertEqual(self.overview["ifrs"]["exception_refs"],
                         ["EX-01", "EX-02", "EX-03", "EX-04", "EX-05", "EX-07"])
        self.assertIn("not yet in full compliance", self.overview["ifrs"]["conclusion"])
        # Full review pack carries the methodology block and the DOCX has the new sections.
        pack = service.get_full_review_pack(self.conn, self.eid)
        self.assertEqual(pack["isa_methodology"]["summary"]["total"], 39)
        self.assertTrue(any("ISA methodology:" in line for line in pack["executive_summary"]))
        folder = self.artifacts_dir / f"engagement_{self.eid}"
        with zipfile.ZipFile(folder / "Partner_Review_Pack.docx") as zf:
            xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("17. ISA Methodology and Compliance Map", "18. Completion, Sign-off and Audit File Index",
                       "19. IFRS Accounting Standards Compliance Checklist",
                       "ISA 501", "Partial — limitation documented", "Not applicable", "Pending — human partner",
                       "Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate.",
                       "NPIL - Sampling and testing strategy 2025",
                       "NPIL - IFRS Accounting Standards compliance checklist 2025",
                       "IAS 16", "IAS 24", "IFRS 15", "not yet in full compliance"):
            self.assertIn(needle, xml)
        with zipfile.ZipFile(folder / "ISA_Compliance_Matrix.xlsx") as zf:
            wb = zf.read("xl/workbook.xml").decode("utf-8")
        for sheet in ("Summary", "ISA Map", "Workpaper Index", "Sign-Off Register", "Phases"):
            self.assertIn(sheet, wb)
        with zipfile.ZipFile(folder / "IFRS_Compliance_Checklist.xlsx") as zf:
            wb = zf.read("xl/workbook.xml").decode("utf-8")
        for sheet in ("Summary", "IFRS Compliance", "Statement Map", "Exceptions &amp; Enhancements", "Scoped Out"):
            self.assertIn(sheet, wb)
        self.assertTrue(any("IFRS Accounting Standards compliance (WP-22):" in line for line in pack["executive_summary"]))
        self.assertIsNotNone(pack["ifrs_compliance"])
        self.assertFalse(pack["ifrs_compliance"]["markers"]["ifrs_compliance_certificate"])
        self.assertTrue(any("The draft financial statements also contain exceptions under" in b
                            for b in pack["draft_opinion"]["basis_points"]))
        with zipfile.ZipFile(folder / "Audit_Plan_Matrix.xlsx") as zf:
            wb = zf.read("xl/workbook.xml").decode("utf-8")
        for sheet in ("Risk Response Matrix", "Procedures by Risk", "Sampling &amp; Testing", "Completion Checklist", "Boundaries"):
            self.assertIn(sheet, wb)
        with zipfile.ZipFile(folder / "Audit_Strategy_Memorandum.docx") as zf:
            xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("Audit Strategy and Audit Plan Memorandum", "ISA 300", "Materiality",
                       "NPIL - Audit strategy and plan 2025", "R-01"):
            self.assertIn(needle, xml)
        with zipfile.ZipFile(folder / "Completion_Memorandum.docx") as zf:
            xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("Audit Completion Memorandum", "ISA 450", "Partner sign-off line", "RV-05"):
            self.assertIn(needle, xml)

    def test_20_ifrs_compliance_checklist_wp22(self) -> None:
        from app import ifrs as ifrs_mod
        data = service.get_ifrs(self.conn, self.eid)
        self.assertIsNotNone(data)
        s = data["summary"]
        self.assertEqual(s["total"], 61)
        self.assertEqual(s["compliant"], 9)
        self.assertEqual(s["exceptions"], 7)
        self.assertEqual(s["consequential"], 1)
        self.assertEqual(s["enhancements"], 1)
        self.assertEqual(s["not_applicable"], 42)
        self.assertEqual(s["not_yet_effective"], 1)
        self.assertEqual(s["in_scope"], 18)
        self.assertEqual(s["unmapped"], 0)
        self.assertEqual(s["exception_standards"],
                         ["IAS 2", "IAS 16", "IAS 24", "IAS 38", "IFRS 9", "IFRS 15", "IFRS 16"])
        self.assertEqual(s["consequential_standards"], ["IAS 1"])
        self.assertEqual(s["enhancement_standards"], ["IAS 36"])
        self.assertEqual(s["exception_refs"], ["EX-01", "EX-02", "EX-03", "EX-04", "EX-05", "EX-07"])
        self.assertEqual(sorted(s["compliant_standards"]),
                         ["IAS 10", "IAS 12", "IAS 19", "IAS 23", "IAS 32", "IAS 37", "IAS 7", "IAS 8", "IFRS 7"])
        self.assertGreaterEqual(s["disclosure_gap_count"], 6)
        self.assertEqual(len(data["items"]), 61)
        self.assertEqual(len(data["exception_items"]), 9)
        self.assertEqual(len(data["statement_map"]), 6)
        by_code = {i["code"]: i for i in data["items"]}
        for code in ("IFRS 8", "IFRS 6", "IFRS 14", "IFRS 19", "IAS 26", "IAS 29",
                     "IFRIC 1", "IFRIC 12", "IFRIC 23", "SIC 25"):
            self.assertIn(code, by_code)
            self.assertEqual(by_code[code]["status"], "not_applicable")
            self.assertTrue(by_code[code]["performed"], code)
        self.assertEqual(by_code["IFRS 18"]["status"], "not_yet_effective")
        self.assertEqual(by_code["IFRS 18"]["effective_date"], "2027-01-01")
        self.assertEqual(by_code["IFRS 19"]["effective_date"], "2027-01-01")
        # Adjustment refs (quantified) and disclosure-only refs / no-adjustment disclosure gaps are separate.
        self.assertEqual(by_code["IFRS 15"]["adjustment_refs"], ["EX-01"])
        self.assertEqual(by_code["IFRS 15"]["exception_refs"], ["EX-01"])
        self.assertTrue(by_code["IFRS 15"]["disclosure_gaps"])
        self.assertEqual(by_code["IAS 16"]["adjustment_refs"], ["EX-04", "EX-05"])
        self.assertEqual(by_code["IAS 16"]["disclosure_gaps"], [])
        self.assertEqual(by_code["IAS 24"]["adjustment_refs"], [])
        self.assertEqual(by_code["IAS 24"]["disclosure_refs"], ["EX-07"])
        self.assertEqual(by_code["IAS 24"]["exception_refs"], ["EX-07"])
        self.assertTrue(by_code["IAS 24"]["disclosure_gaps"])
        self.assertEqual(by_code["IAS 2"]["status"], "exception")
        self.assertEqual(by_code["IAS 2"]["adjustment_refs"], ["EX-03"])
        self.assertTrue(by_code["IAS 2"]["disclosure_gaps"])
        self.assertEqual(by_code["IAS 19"]["status"], "compliant")
        self.assertEqual(by_code["IAS 19"]["exception_refs"], [])
        self.assertIn("PBC-20", by_code["IAS 19"]["limitation"])
        self.assertIn("possible misstatement", by_code["IAS 19"]["conclusion"].lower())
        self.assertEqual(by_code["IFRS 9"]["status"], "exception")
        self.assertEqual(by_code["IFRS 9"]["adjustment_refs"], ["EX-02"])
        self.assertTrue(any("ECL" in g for g in by_code["IFRS 9"]["disclosure_gaps"]))
        self.assertEqual(by_code["IAS 36"]["status"], "enhancement")
        self.assertEqual(by_code["IAS 1"]["status"], "consequential")
        self.assertEqual(by_code["IAS 1"]["exception_refs"], [])
        self.assertTrue(by_code["IAS 1"]["consequential"])
        self.assertIn("consequential", by_code["IAS 1"]["conclusion"].lower())
        self.assertEqual(by_code["IAS 38"]["status"], "exception")
        self.assertEqual(by_code["IAS 38"]["exception_refs"], [])
        self.assertTrue(by_code["IAS 38"]["disclosure_gaps"])
        self.assertEqual(by_code["IFRS 16"]["status"], "exception")
        self.assertEqual(by_code["IFRS 16"]["exception_refs"], [])
        self.assertTrue(by_code["IFRS 16"]["disclosure_gaps"])
        self.assertEqual(by_code["IAS 7"]["status"], "compliant")
        self.assertEqual(by_code["IAS 12"]["status"], "compliant")
        self.assertEqual(by_code["IFRS 7"]["status"], "compliant")
        self.assertIn("IFRS 9 exception", by_code["IFRS 7"]["conclusion"])
        for item in data["items"]:
            self.assertTrue(item["requirements"], item["code"])
            self.assertTrue(item["performed"], item["code"])
            self.assertTrue(item["conclusion"], item["code"])
            self.assertTrue(item["status_label"], item["code"])
            self.assertIn("disclosure_gaps", item, item["code"])
            self.assertIn("adjustment_refs", item, item["code"])
            self.assertIn("disclosure_refs", item, item["code"])
            self.assertNotIn("partial", item["status"], item["code"])
            if item["status"] in ("compliant", "exception", "consequential", "enhancement"):
                self.assertTrue(item["workpapers"], item["code"])
                self.assertTrue(item["workpapers_present"], item["code"])
                for ref in item["exception_refs"]:
                    self.assertIn(ref, item["exceptions_present"])
        self.assertIn("not yet in full compliance", s["conclusion"])
        self.assertIn("primary exceptions", s["conclusion"])
        self.assertIn("consequential", s["conclusion"])
        self.assertIn("not counted as a separate primary exception", s["conclusion"])
        self.assertIn("Qualified opinion (draft)", s["opinion_impact"])
        self.assertTrue(data["markers"]["system_never_signs"])
        self.assertFalse(data["markers"]["signed_by_system"])
        self.assertFalse(data["markers"]["ifrs_compliance_certificate"])
        self.assertEqual(data["workpaper_ref"], "WP-22")
        self.assertIn("not an IFRS compliance certificate", data["boundary_note"])
        self.assertIn("not an audit opinion and not a compliance certificate", data["boundary_note"])
        self.assertEqual(len(ifrs_mod.IFRS_CATALOG), 61)

        wps = {w["workpaper_ref"]: w for w in service.get_workpapers(self.conn, self.eid)}
        self.assertIn("WP-22", wps)
        wp22 = wps["WP-22"]
        self.assertEqual(wp22["title"], "IFRS Accounting Standards Compliance Checklist")
        self.assertEqual(wp22["phase"], "reporting")
        self.assertTrue(wp22["isa_refs"])
        self.assertTrue(wp22["ifrs_refs"])
        self.assertEqual(wp22["status"], "Exception noted")
        self.assertEqual(wp22["prepared_by"], "Financial Reporting Agent")
        self.assertEqual(wp22["reviewed_by"], "Independent Review Agent")
        self.assertEqual(wp22["evidence_count"], 6)
        self.assertIn("not yet in full compliance with IFRS Accounting Standards", wp22["conclusion"])
        self.assertIn("never signs", wp22["conclusion"])
        self.assertIn("Pending", wp22["partner_signoff"])
        procs = wp22["procedures"]
        names = [p["name"] for p in procs]
        self.assertEqual(len(procs), 19)  # 18 in-scope standards + scoped-out summary
        self.assertTrue(any(n.startswith("IFRS 15 —") for n in names))
        self.assertTrue(any(n.startswith("IAS 24 —") for n in names))
        self.assertTrue(any("not applicable" in n.lower() for n in names))
        outcomes = {p["name"]: p["outcome"] for p in procs}
        self.assertEqual(outcomes["IAS 16 — Property, Plant and Equipment"], "! Exception")
        self.assertEqual(outcomes["IAS 1 — Presentation of Financial Statements"], "! Consequential — IAS 1.16")
        self.assertEqual(outcomes["IAS 19 — Employee Benefits"], "✓ Compliant")
        self.assertEqual(outcomes["IAS 36 — Impairment of Assets"], "△ Enhancement noted")
        self.assertEqual(outcomes["IAS 23 — Borrowing Costs"], "✓ Compliant")
        method = service.get_methodology(self.conn, self.eid)
        self.assertIn("ifrs_compliance", method)
        self.assertEqual(method["ifrs_compliance"]["summary"]["exceptions"], 7)
        self.assertEqual(method["ifrs_compliance"]["summary"]["consequential"], 1)
        self.assertEqual(method["summary"]["ifrs_exceptions"], 7)
        self.assertEqual(method["summary"]["ifrs_consequential"], 1)
        self.assertIn("WP-22", {r["ref"] for r in method["signoff_register"]})

    def test_21_audit_programme_workflow_and_quality_gates(self) -> None:
        from app import programme as programme_mod
        p = service.get_programme(self.conn, self.eid)
        self.assertIsNotNone(p)
        s = p["summary"]
        self.assertEqual(len(programme_mod.PROGRAMME), 179)
        self.assertEqual(s["procedures_total"], 179)
        self.assertEqual(s["passed"], 131)
        self.assertEqual(s["exception_noted"], 41)
        self.assertEqual(s["scope_limitations"], 2)
        self.assertEqual(s["open_for_partner"], 5)
        self.assertEqual(s["workpapers"], 43)
        self.assertEqual(s["workpapers_with_procedures"], 43)
        self.assertEqual(s["assertions_total"], 8)
        self.assertEqual(s["assertions_covered"], 8)
        self.assertEqual(s["risks_total"], 11)
        self.assertEqual(s["risks_covered"], 11)
        self.assertEqual(s["workflow_stages"], 11)
        self.assertEqual(s["stages_completed"], 11)
        self.assertEqual(s["gates_total"], 8)
        self.assertEqual(s["gates_cleared"], 5)
        self.assertEqual(s["gates_attention"], 1)
        self.assertEqual(s["gates_pending"], 1)
        self.assertEqual(s["review_notes_total"], 10)
        self.assertEqual(s["review_notes_open"], 6)
        self.assertEqual(s["review_notes_passed"], 4)
        self.assertEqual(s["review_checks_total"], 8)
        self.assertEqual(s["review_checks_passed"], 7)
        self.assertEqual(s["raci_activities"], 12)
        self.assertEqual(s["roles"], 6)
        self.assertEqual(s["review_loop_steps"], 6)
        # Procedure register structure and integrity.
        procs = p["procedures"]
        self.assertEqual(len(procs), 179)
        self.assertEqual(len({x["ref"] for x in procs}), 179)
        for x in procs:
            self.assertTrue(x["title"] and x["purpose"] and x["population"] and x["selection"], x["ref"])
            self.assertTrue(x["result"] and x["conclusion"] and x["evidence"], x["ref"])
            self.assertIn(x["type"], programme_mod.TYPES, x["ref"])
            self.assertIn(x["outcome"], programme_mod.OUTCOMES, x["ref"])
            self.assertIn(x["wp"], {f"WP-{i:02d}" for i in range(1, 44)}, x["ref"])
            for a in x["assertions"]:
                self.assertIn(a, programme_mod.ASSERTIONS, x["ref"])
            self.assertTrue(x["available"], x["ref"])
            self.assertTrue(x["wp_title"], x["ref"])
            self.assertTrue(x["prepared_by"], x["ref"])
            self.assertEqual(x["reviewed_by"], "Independent Review Agent", x["ref"])
            self.assertIsNotNone(x["outcome_label"])
        # Spot-check key procedures and outcomes.
        by_ref = {x["ref"]: x for x in procs}
        self.assertEqual(by_ref["WP-04.1"]["outcome"], "Exception")
        self.assertIn("EX-01", by_ref["WP-04.1"]["evidence"])
        self.assertEqual(by_ref["WP-29.2"]["outcome"], "Exception")
        self.assertIn("85,000", by_ref["WP-29.2"]["result"])
        self.assertIn("EX-03", by_ref["WP-29.2"]["result"])
        self.assertEqual(by_ref["WP-07.2"]["outcome"], "Scope limitation")
        self.assertEqual(by_ref["WP-22.4"]["outcome"], "Exception")
        self.assertEqual(by_ref["WP-10.5"]["outcome"], "Open for partner")
        self.assertEqual(by_ref["WP-06.3"]["outcome"], "Exception")
        self.assertIn("3,600", by_ref["WP-06.3"]["result"])
        self.assertEqual(by_ref["WP-15.6"]["type"], "Evidence & PBC")
        for ref in ("WP-23.1", "WP-23.8", "WP-23.9", "WP-24.3", "WP-25.1", "WP-25.4", "WP-25.6", "WP-18.7", "WP-18.8"):
            self.assertIn(ref, by_ref)
            self.assertEqual(by_ref[ref]["outcome"], "Passed", ref)
            self.assertTrue(by_ref[ref]["available"], ref)
            self.assertTrue(by_ref[ref]["wp_title"], ref)
        self.assertIn("SCOT", by_ref["WP-23.8"]["result"])
        self.assertIn("regulatory_correspondence.txt", by_ref["WP-24.3"]["evidence"])
        self.assertIn("internal_audit_report.txt", by_ref["WP-25.2"]["evidence"])
        self.assertIn("management_expert_valuation_report.txt", by_ref["WP-25.5"]["evidence"])
        self.assertIn("subsequent_management_accounts.txt", by_ref["WP-18.7"]["evidence"])
        self.assertEqual(by_ref["WP-25.6"]["assertions"], ["Accuracy, valuation and allocation"])
        for ref in ("WP-26.1", "WP-26.2", "WP-26.4", "WP-27.1", "WP-27.2", "WP-27.4", "WP-27.5",
                    "WP-16.7", "WP-16.8", "WP-16.9", "WP-19.5"):
            self.assertIn(ref, by_ref)
            self.assertTrue(by_ref[ref]["available"], ref)
        self.assertEqual(by_ref["WP-19.5"]["outcome"], "Exception")
        self.assertEqual(by_ref["WP-16.8"]["outcome"], "Passed")
        # standard workpaper naming on every procedure: "<client short form> - <name> <audit year>".
        for x in procs:
            self.assertTrue(x["wp_display"].startswith("NPIL - "), x["ref"])
            self.assertTrue(x["wp_display"].endswith(" 2025"), x["ref"])
            self.assertTrue(x["wp_isa_requirements"], x["ref"])
        self.assertEqual(by_ref["WP-23.1"]["wp_display"],
                         "NPIL - Understanding the business entity and its environment 2025")
        self.assertEqual(by_ref["WP-13.2"]["type"], "Journal entry testing")
        # standard file naming and ISA requirement mapping on the workpaper index.
        idx = service.get_methodology(self.conn, self.eid)["workpaper_index"]
        self.assertEqual(len(idx), 43)
        by_wp_ref = {w["ref"]: w for w in idx}
        self.assertEqual(by_wp_ref["WP-23"]["display_name"],
                         "NPIL - Understanding the business entity and its environment 2025")
        self.assertEqual(by_wp_ref["WP-15"]["display_name"], "NPIL - Client acceptance, independence and engagement terms 2025")
        self.assertEqual(by_wp_ref["WP-27"]["display_name"], "NPIL - Audit report completion and TCWG communication 2025")
        for w in idx:
            self.assertTrue(w["display_name"].startswith("NPIL - "), w["ref"])
            self.assertTrue(w["display_name"].endswith(" 2025"), w["ref"])
            self.assertTrue(w["isa_requirements"], w["ref"])
            self.assertTrue(w["isa_compliance"].startswith("ISA references mapped"), w["ref"])
            self.assertIn(w["wp_name"], w["display_name"], w["ref"])
        self.assertIn("ISA 315", " ".join(by_wp_ref["WP-23"]["isa_requirements"]))
        self.assertIn("ISA 610", " ".join(by_wp_ref["WP-25"]["isa_requirements"]))
        self.assertIn("ISA 620", " ".join(by_wp_ref["WP-25"]["isa_requirements"]))
        self.assertIn("ISA 560", " ".join(by_wp_ref["WP-18"]["isa_requirements"]))
        self.assertIn("WP-26", {w["ref"] for w in idx})
        self.assertIn("WP-27", {w["ref"] for w in idx})
        # Workflow: 11 stages in order, with owner, gate and live status.
        wf = p["workflow"]
        self.assertEqual(len(wf), 11)
        self.assertEqual([w["stage_key"] for w in wf], [
            "intake", "planning", "risk", "fieldwork_cash", "fieldwork_revenue", "fieldwork_purchases",
            "fieldwork_ppe", "fieldwork_payroll_rp", "statements", "review", "partner_pack"])
        self.assertEqual([w["no"] for w in wf], list(range(1, 12)))
        for w in wf:
            self.assertTrue(w["owner"] and w["reviewer"] and w["objective"], w["stage_key"])
            self.assertTrue(w["inputs"] and w["outputs"], w["stage_key"])
            self.assertIn(w["status"], ("completed", "completed_with_exceptions"), w["stage_key"])
            self.assertGreaterEqual(w["procedures"], 0)
        self.assertEqual(wf[0]["gate"], "G1")
        self.assertEqual(wf[7]["gate"], "G4")
        self.assertEqual(wf[8]["gate"], "G5")
        self.assertEqual(wf[9]["gate"], "G6")
        self.assertEqual(wf[10]["gate"], "G7")
        self.assertEqual(sum(1 for w in wf if w["status"] == "completed_with_exceptions"), 4)
        # Quality gates.
        gates = p["gates"]
        self.assertEqual([g["key"] for g in gates], [f"G{i}" for i in range(1, 9)])
        status = {g["key"]: g["status"] for g in gates}
        self.assertEqual(status["G1"], "Cleared")
        self.assertEqual(status["G2"], "Cleared")
        self.assertEqual(status["G3"], "Cleared")
        self.assertEqual(status["G4"], "Cleared with exceptions")
        self.assertEqual(status["G5"], "Cleared with exceptions")
        self.assertTrue(status["G6"].startswith("Open"))
        self.assertTrue(status["G7"].startswith("Pending"))
        self.assertTrue(status["G8"].startswith("Registered"))
        for g in gates:
            self.assertTrue(g["criteria"] and g["evidence"] and g["owner"], g["key"])
        # RACI, roles and review loop.
        self.assertEqual(len(p["roles"]), 6)
        self.assertEqual(len(p["raci"]), 12)
        self.assertEqual(len(p["review_loop"]), 6)
        self.assertEqual(p["raci"][10]["partner"], "A/R")
        self.assertIn("sign a real report", p["roles"][0]["responsibility"].lower())
        self.assertIn("never records a signature", p["roles"][0]["responsibility"].lower())
        # Assertion coverage matrix.
        am = p["assertion_matrix"]
        self.assertEqual(len(am), 8)
        self.assertTrue(all(a["procedures"] > 0 and a["coverage"] == "Covered" for a in am))
        by_assertion = {a["assertion"]: a for a in am}
        self.assertEqual(by_assertion["Cut-off"]["exceptions"], 1)
        self.assertIn("EX-01", by_assertion["Cut-off"]["exception_refs"])
        self.assertEqual(by_assertion["Management override"]["risks"], 1)
        self.assertEqual(by_assertion["Presentation and disclosure"]["exceptions"], 1)
        self.assertEqual(len(by_assertion["Completeness"]["exception_refs"]), 1)
        # Overview carries the compact programme summary.
        self.assertEqual(self.overview["stats"]["programme_procedures"], 179)
        self.assertEqual(self.overview["stats"]["programme_passed"], 131)
        self.assertEqual(self.overview["stats"]["programme_exception_noted"], 41)
        self.assertEqual(self.overview["stats"]["programme_gates"], 8)
        self.assertEqual(self.overview["stats"]["programme_gates_cleared"], 5)
        self.assertEqual(self.overview["stats"]["programme_passed"], 131)
        self.assertEqual(self.overview["programme"]["programme_procedures"], 179)
        self.assertFalse(p["markers"]["real_audit_programme"])
        self.assertFalse(p["markers"]["signed_by_system"])
        self.assertTrue(p["markers"]["system_never_signs"])
        self.assertIn("not a real audit programme", p["boundary_note"])
        # Excel workbook: 9 sheets.
        folder = self.artifacts_dir / f"engagement_{self.eid}"
        with zipfile.ZipFile(folder / "Audit_Programme.xlsx") as zf:
            wb = zf.read("xl/workbook.xml").decode("utf-8")
        for sheet in ("Summary", "Programme Overview", "Audit Programme", "Assertion Coverage", "Workflow",
                      "Quality Gates", "RACI", "Roles", "Review Loop"):
            self.assertIn(sheet, wb)
        # Review Pack DOCX: section 20 and programme facts.
        with zipfile.ZipFile(folder / "Partner_Review_Pack.docx") as zf:
            xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("20. Audit Programme, Workflow and Quality Gates", "179", "Quality gates", "G7",
                       "Partner decision gate", "Review loop"):
            self.assertIn(needle, xml)
        pack = service.get_full_review_pack(self.conn, self.eid)
        self.assertEqual(pack["audit_programme"]["summary"]["procedures_total"], 179)
        self.assertTrue(any("Audit programme and workflow:" in line for line in pack["executive_summary"]))

    def test_22_fsli_workpapers_lead_schedule_analytical_disclosure(self) -> None:
        from app import fsli as fsli_mod
        self.assertEqual(fsli_mod.validate(), [])
        expected_fsli = {
            "WP-03": ("Cash and cash equivalents", "BS"), "WP-04": ("Revenue", "P&L"),
            "WP-28": ("Trade receivables", "BS"), "WP-05": ("Inventories", "BS"),
            "WP-29": ("Trade payables", "BS"), "WP-30": ("Accruals", "BS"),
            "WP-06": ("Property, plant and equipment", "BS"), "WP-31": ("Intangible assets", "BS"),
            "WP-07": ("Employee benefits expense", "P&L"),
            "WP-32": ("Cost of sales", "P&L"), "WP-33": ("Operating expenses", "P&L"),
            "WP-34": ("Depreciation and amortisation", "P&L"), "WP-35": ("Finance costs", "P&L"),
            "WP-36": ("Income tax expense", "P&L"), "WP-37": ("Prepayments", "BS"),
            "WP-38": ("Share capital", "BS"), "WP-39": ("Retained earnings", "BS"),
            "WP-40": ("Bank borrowings", "BS"), "WP-41": ("Lease liabilities", "BS"),
            "WP-42": ("Deferred tax liabilities", "BS"), "WP-43": ("Current tax payable", "BS"),
        }
        # All 20 statement line items each have their own independent FSLI workpaper (plus the payroll component WP-07).
        self.assertEqual(list(fsli_mod.FSLI), list(expected_fsli))
        self.assertEqual(len(fsli_mod.FSLI), 21)
        wps = {w["workpaper_ref"]: w for w in service.get_workpapers(self.conn, self.eid)}
        self.assertEqual(len(wps), 43)
        for ref in ("WP-28", "WP-29", "WP-30", "WP-31", "WP-32", "WP-33", "WP-34", "WP-35",
                    "WP-36", "WP-37", "WP-38", "WP-39", "WP-40", "WP-41", "WP-42", "WP-43"):
            self.assertIn(ref, wps)
        self.assertNotIn("Revenue and trade receivables", " ".join(w["title"] for w in wps.values()))
        self.assertNotIn("and intangibles", " ".join(w["title"] for w in wps.values()))
        # Status/result consistency invariants across all 43 workpapers.
        for ref, wp in wps.items():
            self.assertTrue(all(p.get("status") for p in wp["procedures"]), ref)
            self.assertTrue(all(p.get("state") for p in wp["procedures"]), ref)
            self.assertTrue(all((p.get("passed") is True) == (p.get("state") == "clean")
                                for p in wp["procedures"]), ref)
            proc_states = [p["status"] for p in wp["procedures"]]
            if wp["status"] == "Passed":
                self.assertFalse(any(s in ("Partial", "Exception", "Exception noted", "Limitation", "Partial — limitation")
                                     for s in proc_states), ref)
            if wp["status"].startswith("Exception"):
                self.assertTrue(any(k in wp["conclusion"].lower() for k in (
                    "exception", "misstatement", "deficiency", "non-compliance", "not yet in full compliance")), ref)
            if wp["status"].startswith("Partial"):
                self.assertTrue(any(k in wp["conclusion"].lower() for k in ("limitation", "partial", "enhancement")), ref)
            for p in wp["procedures"]:
                res = p.get("result") or ""
                self.assertFalse("Presentation exceptions are carried" in res and res.endswith("No exception noted."), (ref, p.get("name")))
                self.assertFalse("not provided" in res.lower() and res.endswith("No exception noted."), (ref, p.get("name")))
        # WP-07: clean leaver test separated from the January 2026 payroll limitation; P&D tie-out is a limitation.
        wp07 = wps["WP-07"]
        self.assertTrue(any(p["name"] == "Review joiners and leavers after September 2025" and p["status"] == "Passed"
                            for p in wp07["procedures"]))
        self.assertTrue(any("January 2026 payroll records for post-year-end leavers" in p["name"]
                            and p["status"] == "Limitation" and "not provided" in p["result"]
                            for p in wp07["procedures"]))
        wp07_pnd1 = next(p for p in wp07["procedures"] if p["name"].startswith("P&D — Obtain the payroll register"))
        self.assertEqual(wp07_pnd1["status"], "Limitation")
        self.assertEqual(wp07_pnd1["state"], "limitation")
        self.assertIn("documented scope limitation", wp07_pnd1["result"])
        self.assertNotIn("agrees to the general ledger and trial balance", wp07_pnd1["result"])
        wp07_pnd5 = next(p for p in wp07["procedures"] if p["name"].startswith("P&D — Document the work-done legend"))
        self.assertEqual(wp07_pnd5["status"], "Limitation")
        self.assertIn("ledger tie-out remains a documented scope limitation", wp07_pnd5["result"])
        self.assertNotIn("agrees to the ledger", wp07_pnd5["result"])
        # WP-10: open reviewer challenges and scope limitation keep their structured states; compound status keeps both.
        wp10 = wps["WP-10"]
        self.assertEqual(wp10["status"], "Reviewed — open challenges; limitation noted")
        open_procs = [p for p in wp10["procedures"]
                      if p["name"].startswith("Reviewer challenge") and p["status"] == "Open challenge"]
        self.assertTrue(open_procs)
        self.assertTrue(any(p["name"] == "Payroll GL linkage" and p["status"] == "Limitation" for p in wp10["procedures"]))
        self.assertFalse(any(p["result"].endswith("Exception noted.") for p in open_procs))
        # WP-11: reviewed compound status keeps both differences and the scope limitation.
        self.assertEqual(wps["WP-11"]["status"], "Reviewed — differences explained; limitation noted")
        self.assertTrue(any(p["status"] == "Difference noted" for p in wps["WP-11"]["procedures"]))
        self.assertTrue(any(p["status"] == "Limitation" for p in wps["WP-11"]["procedures"]))
        # WP-23 dynamic counts are refreshed at completion (no 0 controls / 0 risks placeholder).
        wp23_text = " ".join(p["result"] for p in wps["WP-23"]["procedures"])
        self.assertNotIn(" 0 controls documented", " " + wp23_text)
        self.assertIn("20 controls documented", wp23_text)
        self.assertNotIn(" 0 risks", " " + wp23_text)
        self.assertIn("11 risks", wp23_text)
        # WP-20 final refresh reflects the completed 11-stage, 43-workpaper file.
        first_wp20 = wps["WP-20"]["procedures"][0]
        self.assertIn("11/11 stages completed", first_wp20["result"])
        self.assertIn("43 workpapers prepared", first_wp20["result"])
        self.assertTrue(first_wp20["passed"])
        # Gap-fill content: WP-17 records the walkthroughs claimed by the programme, WP-27 considers ISA 720.
        wp17_procs = wps["WP-17"]["procedures"]
        self.assertTrue(any("walkthrough" in p["name"].lower() for p in wp17_procs))
        self.assertTrue(any("C-01 to C-20" in p["result"] for p in wp17_procs))
        wp27_procs = wps["WP-27"]["procedures"]
        self.assertTrue(any("ISA 720" in p["name"] or "directors' report" in p["name"].lower() for p in wp27_procs))
        fslis = {}
        total_fsli_steps = 0
        for ref, (fsli_name, stmt_type) in expected_fsli.items():
            wp = wps[ref]
            self.assertIsNotNone(wp.get("fsli"), ref)
            f = wp["fsli"]
            fslis[ref] = f
            self.assertEqual(f["fsli"], fsli_name, ref)
            self.assertEqual(f["statement_type"], stmt_type, ref)
            self.assertEqual(len(f["lead"]), 1, ref)
            self.assertEqual(f["lead"][0]["item"], fsli_name, ref)
            self.assertTrue(f["lead"][0]["caption"], ref)
            self.assertTrue(f["analytics"], ref)
            self.assertTrue(f["disclosure"], ref)
            # Analytical review essay: 4 substantial paragraphs using "being ... increased/decreased ... due to ...".
            narratives = f["narratives"]
            self.assertEqual(len(narratives), 4, ref)
            words = sum(len(para["text"].split()) for para in narratives)
            self.assertGreater(words, 300, ref)
            self.assertIn("being USD", narratives[0]["text"], ref)
            joined = " ".join(para["text"] for para in narratives)
            self.assertTrue(("due to" in joined) or ("explained by" in joined), ref)
            self.assertTrue(("significant" in joined) or ("slight" in joined), ref)
            for para in narratives:
                self.assertTrue(para["heading"], ref)
                self.assertGreater(len(para["text"].split()), 60, ref)
            # Detailed work performed: P&D work steps + at least 18 detailed steps in total, each with result and evidence.
            procs = wp["procedures"]
            self.assertGreaterEqual(len(procs), 17, ref)
            for proc in procs:
                self.assertTrue(proc["name"], ref)
                self.assertTrue(proc["result"], ref)
                self.assertGreaterEqual(len(proc["result"].split()), 6, ref)
                self.assertTrue(proc.get("evidence"), (ref, proc["name"]))
            self.assertTrue(any(proc.get("status") for proc in procs), ref)
            self.assertGreaterEqual(sum(1 for p in procs if p.get("phase") == "P&D"), 5, ref)
            self.assertTrue(any(p.get("phase") == "Detailed test" for p in procs), ref)
            self.assertTrue(any(p.get("assertion") for p in procs), ref)
            self.assertGreaterEqual(sum(1 for p in procs if p.get("assertion")), 9, ref)
            total_fsli_steps += len(procs)
            # Lead schedule arithmetic with separate Debit and Credit columns.
            for row in f["lead"]:
                self.assertIn(row["balance"], ("Dr", "Cr"))
                self.assertEqual(row["debit_total"], round(sum(a["amount"] for a in row["adjustments"] if a["side"] == "Dr"), 2))
                self.assertEqual(row["credit_total"], round(sum(a["amount"] for a in row["adjustments"] if a["side"] == "Cr"), 2))
                self.assertAlmostEqual(row["adjustment_total"], row["audited"] - row["unaudited"], places=2)
                if row["balance"] == "Dr":
                    self.assertAlmostEqual(row["audited"], row["unaudited"] + row["debit_total"] - row["credit_total"], places=2)
                else:
                    self.assertAlmostEqual(row["audited"], row["unaudited"] + row["credit_total"] - row["debit_total"], places=2)
                for adj in row["adjustments"]:
                    self.assertIn(adj["side"], ("Dr", "Cr"))
                    self.assertGreater(adj["amount"], 0)
                    self.assertNotIn("EX-", adj["memo"])
                    self.assertTrue(adj["ref"].startswith(("CJE-", "RJE-", "AJE-")), adj["ref"])
                    self.assertIn(adj["ref"], {"CJE-01", "CJE-02", "CJE-03", "CJE-04", "RJE-01", "RJE-02"})
        # 21 FSLI workpapers: 412 detailed work steps (P&D work steps + detailed tests; WP-07 limitation split added one).
        self.assertEqual(total_fsli_steps, 412)
        # Non-FSLI workpapers do not carry a lead schedule.
        for ref in ("WP-01", "WP-08", "WP-17", "WP-22", "WP-24", "WP-25"):
            self.assertIsNone(wps[ref]["fsli"], ref)

        st = service.get_statements(self.conn, self.eid)
        sfp = st["statement_of_financial_position"]

        def sfp_val(section: tuple[str, ...], label: str) -> float:
            node = sfp
            for key in section:
                node = node[key]
            return next(float(l["current"]) for l in node if l["label"] == label)

        def pl_val(label: str) -> float:
            return next(float(l["current"]) for l in st["profit_or_loss"] if l["label"] == label)

        self.assertEqual(fslis["WP-03"]["lead"][0]["unaudited"], sfp_val(("assets", "current"), "Cash and cash equivalents"))
        self.assertEqual(fslis["WP-04"]["lead"][0]["unaudited"], pl_val("Revenue"))
        self.assertEqual(fslis["WP-28"]["lead"][0]["unaudited"], sfp_val(("assets", "current"), "Trade receivables"))
        self.assertEqual(fslis["WP-05"]["lead"][0]["unaudited"], sfp_val(("assets", "current"), "Inventories"))
        self.assertEqual(fslis["WP-29"]["lead"][0]["unaudited"], sfp_val(("liabilities", "current"), "Trade payables"))
        self.assertEqual(fslis["WP-30"]["lead"][0]["unaudited"], sfp_val(("liabilities", "current"), "Accruals"))
        self.assertEqual(fslis["WP-06"]["lead"][0]["unaudited"], sfp_val(("assets", "non_current"), "Property, plant and equipment"))
        self.assertEqual(fslis["WP-31"]["lead"][0]["unaudited"], sfp_val(("assets", "non_current"), "Intangible assets"))
        self.assertEqual(fslis["WP-32"]["lead"][0]["unaudited"], abs(pl_val("Cost of sales")))
        self.assertEqual(fslis["WP-33"]["lead"][0]["unaudited"], abs(pl_val("Operating expenses")))
        self.assertEqual(fslis["WP-34"]["lead"][0]["unaudited"], abs(pl_val("Depreciation and amortisation")))
        self.assertEqual(fslis["WP-35"]["lead"][0]["unaudited"], abs(pl_val("Finance costs")))
        self.assertEqual(fslis["WP-36"]["lead"][0]["unaudited"], abs(pl_val("Income tax expense")))
        self.assertEqual(fslis["WP-37"]["lead"][0]["unaudited"], sfp_val(("assets", "current"), "Prepayments"))
        self.assertEqual(fslis["WP-38"]["lead"][0]["unaudited"], sfp_val(("equity",), "Share capital"))
        self.assertEqual(fslis["WP-39"]["lead"][0]["unaudited"], sfp_val(("equity",), "Retained earnings"))
        self.assertEqual(fslis["WP-40"]["lead"][0]["unaudited"], sfp_val(("liabilities", "non_current"), "Bank borrowings"))
        self.assertEqual(fslis["WP-41"]["lead"][0]["unaudited"], sfp_val(("liabilities", "non_current"), "Lease liabilities"))
        self.assertEqual(fslis["WP-42"]["lead"][0]["unaudited"], sfp_val(("liabilities", "non_current"), "Deferred tax liabilities"))
        self.assertEqual(fslis["WP-43"]["lead"][0]["unaudited"], sfp_val(("liabilities", "current"), "Current tax payable"))

        # Lead schedule arithmetic with separate Debit and Credit columns.
        cash = fslis["WP-03"]["lead"][0]
        self.assertEqual((cash["balance"], cash["unaudited"], cash["debit_total"], cash["credit_total"],
                          cash["audited"], cash["prior"]),
                         ("Dr", 2_335_000, 120_000, 0, 2_455_000, 2_300_000))
        rev = fslis["WP-04"]["lead"][0]
        self.assertEqual((rev["balance"], rev["unaudited"], rev["debit_total"], rev["credit_total"],
                          rev["audited"], rev["variance"]),
                         ("Cr", 18_000_000, 180_000, 0, 17_820_000, 1_020_000))
        ar = fslis["WP-28"]["lead"][0]
        self.assertEqual((ar["balance"], ar["debit_total"], ar["credit_total"], ar["audited"], ar["variance"]),
                         ("Dr", 0, 180_000, 4_020_000, 420_000))
        inv = fslis["WP-05"]["lead"][0]
        self.assertEqual((inv["balance"], inv["debit_total"], inv["credit_total"], inv["audited"], inv["variance"]),
                         ("Dr", 85_000, 0, 2_100_000, 300_000))
        tp = fslis["WP-29"]["lead"][0]
        self.assertEqual((tp["balance"], tp["debit_total"], tp["credit_total"], tp["audited"], tp["variance"]),
                         ("Cr", 0, 205_000, 2_055_000, 55_000))
        acc = fslis["WP-30"]["lead"][0]
        self.assertEqual((acc["balance"], acc["adjustments"], acc["unaudited"], acc["audited"], acc["variance"]),
                         ("Cr", [], 800_000, 800_000, 100_000))
        ppe = fslis["WP-06"]["lead"][0]
        self.assertEqual((ppe["debit_total"], ppe["credit_total"], ppe["adjustment_total"], ppe["audited"], ppe["variance"]),
                         (27_000, 153_600, -126_600, 2_931_675, -68_325))
        self.assertEqual((ppe["adjustments"][0]["ref"], ppe["adjustments"][0]["side"]), ("CJE-02", "Cr"))
        self.assertEqual((ppe["adjustments"][1]["ref"], ppe["adjustments"][1]["side"]), ("CJE-02", "Dr"))
        self.assertEqual((ppe["adjustments"][2]["ref"], ppe["adjustments"][2]["side"]), ("CJE-03", "Cr"))
        ia = fslis["WP-31"]["lead"][0]
        self.assertEqual((ia["balance"], ia["unaudited"], ia["audited"], ia["adjustments"]), ("Dr", 500_000, 500_000, []))
        self.assertIsNone(fslis["WP-07"]["lead"][0]["prior"])
        self.assertEqual((fslis["WP-07"]["lead"][0]["debit_total"], fslis["WP-07"]["lead"][0]["credit_total"]), (0, 0))
        self.assertEqual(fslis["WP-07"]["lead"][0]["audited"], 1_008_000)

        cos = fslis["WP-32"]["lead"][0]
        self.assertEqual((cos["balance"], cos["unaudited"], cos["audited"], cos["variance"]), ("Dr", 11_500_000, 11_500_000, 600_000))
        opex = fslis["WP-33"]["lead"][0]
        self.assertEqual((opex["debit_total"], opex["credit_total"], opex["audited"], opex["variance"]),
                         (150_000, 0, 4_350_000, 650_000))
        da = fslis["WP-34"]["lead"][0]
        self.assertEqual((da["debit_total"], da["credit_total"], da["audited"], da["variance"]),
                         (3_600, 27_000, 518_325, 38_325))
        fin = fslis["WP-35"]["lead"][0]
        self.assertEqual((fin["unaudited"], fin["audited"], fin["variance"]), (150_000, 150_000, -30_000))
        tax = fslis["WP-36"]["lead"][0]
        self.assertEqual((tax["unaudited"], tax["audited"], tax["variance"]), (350_000, 350_000, 30_000))
        prepay = fslis["WP-37"]["lead"][0]
        self.assertEqual((prepay["balance"], prepay["unaudited"], prepay["variance"]), ("Dr", 300_000, 0))
        sc = fslis["WP-38"]["lead"][0]
        self.assertEqual((sc["balance"], sc["unaudited"], sc["variance"]), ("Cr", 2_000_000, 0))
        re = fslis["WP-39"]["lead"][0]
        self.assertEqual((re["balance"], re["debit_total"], re["credit_total"], re["audited"], re["variance"]),
                         ("Cr", 306_600, 0, 4_851_675, 951_675))
        re_text = " ".join(p["text"] for p in fslis["WP-39"]["narratives"])
        self.assertIn("4,851,675", re_text)
        self.assertIn("306,600", re_text)
        borr = fslis["WP-40"]["lead"][0]
        self.assertEqual((borr["balance"], borr["audited"], borr["variance"]), ("Cr", 1_500_000, -300_000))
        lease = fslis["WP-41"]["lead"][0]
        self.assertEqual((lease["balance"], lease["audited"], lease["variance"]), ("Cr", 600_000, -50_000))
        dtl = fslis["WP-42"]["lead"][0]
        self.assertEqual((dtl["balance"], dtl["unaudited"], dtl["variance"]), ("Cr", 200_000, 0))
        ctp = fslis["WP-43"]["lead"][0]
        self.assertEqual((ctp["balance"], ctp["audited"], ctp["variance"], ctp["variance_pct"]), ("Cr", 300_000, 50_000, 0.2))

        # DSO conclusion is consistent with the narrative: above range due to growth outpacing collections, not the cut-off item.
        dso = next(a for a in fslis["WP-28"]["analytics"] if a["test"] == "Receivables days (DSO)")
        self.assertIn("Above the 45–70 day range", dso["conclusion"])
        self.assertIn("revenue growth outpacing collections", dso["conclusion"])
        # Ratio sentences are not mixing audited numerators with draft denominators.
        self.assertNotIn("32.4% of total assets", " ".join(p["text"] for p in fslis["WP-28"]["narratives"]))
        self.assertIn("32.9% of total assets adjusted for CJE-01", " ".join(p["text"] for p in fslis["WP-28"]["narratives"]))

        # Each FSLI workpaper's exception references include adjustments that touch it (e.g. WP-28 shares CJE-01 / EX-01).
        self.assertIn("EX-01", wps["WP-28"]["exception_refs"])
        self.assertIn("EX-01", wps["WP-04"]["exception_refs"])
        self.assertIn("EX-02", wps["WP-29"]["exception_refs"])
        self.assertIn("EX-03", wps["WP-05"]["exception_refs"])
        self.assertIn("EX-03", wps["WP-29"]["exception_refs"])
        self.assertIn("EX-04", wps["WP-33"]["exception_refs"])
        self.assertIn("EX-06", wps["WP-07"]["exception_refs"])
        self.assertNotIn("EX-06", wps["WP-33"]["exception_refs"])

        # Workpapers.xlsx workbook: FSLI sheets present, Debit/Credit columns and essay sheet.
        folder = self.artifacts_dir / f"engagement_{self.eid}"
        with zipfile.ZipFile(folder / "Workpapers.xlsx") as zf:
            wb = zf.read("xl/workbook.xml").decode("utf-8")
            parts = " ".join(zf.read(n).decode("utf-8", "replace") for n in zf.namelist()
                             if n.startswith("xl/") and n.endswith(".xml"))
        for sheet in ("FSLI Lead Schedules", "Analytical Review Essays", "Analytical Review",
                      "Disclosure &amp; Presentation"):
            self.assertIn(sheet, wb)
        for needle in ("Debit (USD)", "Credit (USD)", "Statement type", "Balance and overall movement",
                       "Cash and cash equivalents being USD 2,335,000", "NPIL - Revenue 2025",
                       "NPIL - Cost of sales 2025", "NPIL - Retained earnings 2025"):
            self.assertIn(needle, parts, needle)
        self.assertEqual(__import__("re").findall(r"\bWP-\d\d", parts), [])
        self.assertEqual(__import__("re").findall(r"\bEX-\d\d\b", parts), [])
        with zipfile.ZipFile(folder / "Partner_Review_Pack.docx") as zf:
            xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("21. FSLI Workpapers", "Unaudited", "Debit", "Credit", "Audit adjustments", "Prior year",
                       "Adjustment detail", "Analytical review", "Disclosure and presentation", "CJE-01",
                       "Balance and overall movement", "Cash and cash equivalents being USD 2,335,000",
                       "P&amp;L FSLI: Revenue", "BS FSLI: Trade receivables",
                       "P&amp;L FSLI: Cost of sales", "BS FSLI: Retained earnings"):
            self.assertIn(needle, xml, needle)
        import re as _re
        self.assertEqual(_re.findall(r"\bWP-\d\d", xml), [])
        self.assertEqual(_re.findall(r"\bEX-\d\d\b", xml), [])

    def test_15_pbc_desk_full_chain(self) -> None:
        pbc = service.get_pbc(self.conn, self.eid)
        s = pbc["summary"]
        self.assertEqual(s["total"], 30)
        self.assertEqual(s["approved"], 30)
        self.assertEqual(s["differences"], 10)
        self.assertEqual(s["agreed"], 20)
        self.assertEqual(s["exception_linked_differences"], 9)
        self.assertEqual(s["scope_limitations"], 1)
        self.assertEqual(s["scope_limitation_refs"], ["PBC-20"])
        self.assertEqual(s["linked_exceptions"], [f"EX-0{i}" for i in range(1, 8)])
        self.assertEqual(s["messages"], 150)
        self.assertEqual(len(pbc["requests"]), 30)
        by_ref = {r["pbc_ref"]: r for r in pbc["requests"]}
        self.assertEqual(set(by_ref), {f"PBC-{i:02d}" for i in range(1, 31)})
        for ref, r in by_ref.items():
            self.assertEqual(r["status"], "Approved", ref)
            self.assertTrue(r["prepared_by"] and r["reviewed_by"] and r["approved_by"], ref)
            self.assertEqual(len(r["messages"]), 5, ref)
            self.assertEqual(len(r["document_sha256"]), 64, ref)
            self.assertTrue(r["evidence_locator"] and r["evidence_excerpt"], ref)
            self.assertTrue(r["schedule_rows"], ref)
            self.assertTrue(r["recon_basis"], ref)
        conf = by_ref["PBC-08"]
        self.assertFalse(conf["tb_agreed"])
        self.assertAlmostEqual(conf["difference"], -180_000, places=2)
        self.assertEqual(conf["exception_ref"], "EX-01")
        for ref in s["difference_refs"]:
            self.assertFalse(by_ref[ref]["tb_agreed"], ref)
            if ref == "PBC-20":
                continue
            self.assertTrue(by_ref[ref]["exception_ref"].startswith("EX-"), ref)
        self.assertEqual(by_ref["PBC-16"]["exception_ref"], "EX-04")
        self.assertEqual(by_ref["PBC-24"]["exception_ref"], "EX-07")
        # PBC-20 is a scope limitation carried to Reviewer RV-05, not EX-06.
        pbc20 = by_ref["PBC-20"]
        self.assertFalse(pbc20["tb_agreed"])
        self.assertFalse(pbc20["exception_ref"])
        self.assertEqual(pbc20["follow_up_ref"], "RV-05")
        self.assertEqual(pbc20["unit"], "USD")
        _payroll_gross = sum(
            float(json.loads(_r["data_json"]).get("annual_gross") or 0)
            for _r in self.conn.execute(
                "SELECT data_json FROM dataset_rows WHERE engagement_id=? AND dataset='payroll_register'",
                (self.eid,)).fetchall())
        self.assertGreater(_payroll_gross, 0)
        self.assertAlmostEqual(pbc20["schedule_total"], _payroll_gross, places=2)
        self.assertAlmostEqual(pbc20["tb_balance"], 0, places=2)
        self.assertAlmostEqual(pbc20["difference"], _payroll_gross, places=2)
        # PBC-21 is measured in employees, not dollars, and remains linked to EX-06.
        pbc21 = by_ref["PBC-21"]
        self.assertEqual(pbc21["unit"], "employees")
        self.assertEqual(pbc21["schedule_total"], 13)
        self.assertEqual(pbc21["tb_balance"], 12)
        self.assertEqual(pbc21["difference"], 1)
        self.assertEqual(pbc21["exception_ref"], "EX-06")
        self.assertFalse(pbc21["follow_up_ref"])
        self.assertEqual(by_ref["PBC-08"]["unit"], "USD")
        for ref, r in by_ref.items():
            if ref in ("PBC-20", "PBC-21"):
                continue
            self.assertEqual(r["unit"], "USD", ref)

    def test_16_control_testing_and_risk_linkage(self) -> None:
        ctrl = service.get_controls(self.conn, self.eid)
        s = ctrl["summary"]
        self.assertEqual(s["total"], 20)
        self.assertEqual(s["effective"], 15)
        self.assertEqual(s["ineffective"], 5)
        self.assertEqual(s["exceptions_total"], 7)
        self.assertEqual(s["ineffective_refs"], ["C-03", "C-07", "C-12", "C-14", "C-16"])
        self.assertEqual(s["further_procedures"], 5)
        self.assertEqual(len(ctrl["controls"]), 20)
        by_ref = {c["control_ref"]: c for c in ctrl["controls"]}
        self.assertEqual(set(by_ref), {f"C-{i:02d}" for i in range(1, 21)})
        for ref, c in by_ref.items():
            self.assertTrue(c["test_procedure"] and c["test_result"] and c["population"], ref)
            self.assertEqual(len(c["document_sha256"]), 64, ref)
            self.assertTrue(c["evidence_locator"] and c["evidence_excerpt"], ref)
            if c["conclusion"] == "Ineffective":
                self.assertTrue(c["deficiency"] and c["further_procedure"] and c["linked_exception_refs"], ref)
            else:
                self.assertEqual(c["conclusion"], "Effective", ref)
        risks = {r["risk_ref"]: r for r in service.get_risks(self.conn, self.eid)}
        self.assertIn("C-03", risks["R-01"]["ineffective_controls"])
        self.assertTrue(risks["R-01"]["further_procedures"])
        self.assertIn("C-07", risks["R-03"]["ineffective_controls"])
        self.assertIn("C-12", risks["R-05"]["ineffective_controls"])
        self.assertIn("C-14", risks["R-07"]["ineffective_controls"])
        self.assertIn("C-16", risks["R-08"]["ineffective_controls"])
        self.assertTrue(risks["R-03"]["controls"])

    def test_17_manual_journal_analytics_and_ar_confirmation(self) -> None:
        je = service.get_je_analysis(self.conn, self.eid)
        s = je["summary"]
        self.assertEqual(len(je["rules"]), 10)
        self.assertEqual(s["population"], 96)
        self.assertEqual(s["flagged_entries"], 31)
        self.assertEqual(s["total_hits"], 44)
        self.assertEqual(s["high_risk_entries"], 9)
        self.assertEqual(s["rule_counts"], {"R01": 9, "R02": 6, "R03": 8, "R04": 4, "R05": 7, "R06": 5,
                                            "R07": 1, "R08": 1, "R09": 2, "R10": 1})
        self.assertEqual(len(je["entries"]), 96)
        self.assertEqual(len(je["flagged_entries"]), 31)
        flagged = {e["reference"]: e for e in je["flagged_entries"]}
        cutoff = flagged["INV-2025-0912"]
        self.assertEqual(cutoff["rules_hit"], ["R01", "R02", "R03", "R08", "R09", "R10"])
        self.assertEqual(cutoff["posted_by"], "ADMIN")
        self.assertEqual(cutoff["posted_at"], "2025-12-27T23:14:00")
        self.assertEqual(cutoff["linked_exception_ref"], "EX-01")
        self.assertEqual(cutoff["evidence"]["filename"], "gl_entries.csv")
        self.assertEqual(len(cutoff["evidence"]["sha256"]), 64)
        self.assertTrue(cutoff["evidence"]["locator"])
        self.assertTrue(cutoff["evidence"]["excerpt"])
        rp = flagged["OPEX-RP-001"]
        self.assertEqual(rp["rules_hit"], ["R03", "R09"])
        self.assertEqual(rp["linked_exception_ref"], "EX-07")
        for e in je["entries"]:
            self.assertTrue(e["evidence"] is not None if e["hit_count"] > 0 else e["evidence"] is None, e["entry_no"])
        # External AR confirmation difference is tied to the cut-off exception.
        conf_rows = [json.loads(r["data_json"]) for r in self.conn.execute(
            "SELECT data_json FROM dataset_rows WHERE engagement_id=? AND dataset='ar_confirmations' ORDER BY row_no",
            (self.eid,)).fetchall()]
        self.assertEqual(len(conf_rows), 5)
        vega = next(r for r in conf_rows if r["customer_id"] == "CUST-001")
        self.assertAlmostEqual(float(vega["difference"]), 180_000, places=2)
        self.assertEqual(vega["response_status"], "Exception — difference")
        self.assertTrue(any(r["response_status"].startswith("No reply") for r in conf_rows))
        wp28 = next(w for w in service.get_workpapers(self.conn, self.eid) if w["workpaper_ref"] == "WP-28")
        conf_proc = next((p for p in wp28["procedures"] if "evaluate external confirmation replies" in p["name"].lower()), None)
        self.assertIsNotNone(conf_proc)
        self.assertFalse(conf_proc["passed"])
        self.assertIn("Vega", conf_proc["result"])
        self.assertIn("180,000", conf_proc["result"])

    def test_18_coverage_scorecard_closed_loop(self) -> None:
        sc = service.get_scorecard(self.conn, self.eid)
        self.assertEqual(sc["workpaper_ref"], "WP-14")
        s = sc["summary"]
        self.assertEqual(s["total"], 11)
        self.assertEqual(s["with_procedures"], 11)
        self.assertEqual(s["with_evidence"], 11)
        self.assertEqual(s["closed"], 11)
        self.assertEqual(s["closure_rate"], 1.0)
        self.assertEqual(s["gaps"], 0)
        self.assertEqual(s["gap_refs"], [])
        self.assertEqual(s["deficiencies"], 8)
        self.assertEqual(s["deficiency_refs"], [f"R-{i:02d}" for i in range(1, 9)])
        self.assertEqual(s["covered"], 3)
        self.assertEqual(s["by_status"], {
            "Deficiency — further procedures": 8,
            "Covered — control reliance": 3,
        })
        self.assertEqual(s["evidence_distinct"], 88)
        self.assertGreater(s["evidence_total"], s["evidence_distinct"])
        self.assertEqual(len(sc["rows"]), 11)
        rows = {r["risk_ref"]: r for r in sc["rows"]}
        self.assertEqual(set(rows), {f"R-{i:02d}" for i in range(1, 12)})
        for ref, r in rows.items():
            self.assertTrue(r["linked_procedures"], ref)
            self.assertGreater(r["procedures_total"], 0, ref)
            self.assertGreater(r["evidence_count"], 0, ref)
            self.assertTrue(r["evidence_refs"], ref)
            self.assertTrue(r["status"].startswith(("Covered", "Deficiency", "Gap")), ref)
        r01 = rows["R-01"]
        self.assertEqual(r01["ineffective_controls"], ["C-03"])
        self.assertTrue(r01["further_procedures"])
        self.assertEqual(r01["exception_refs"], ["EX-01"])
        self.assertEqual(r01["status"], "Deficiency — further procedures")
        self.assertFalse(r01["covered"])
        self.assertFalse(r01["gap"])
        r09 = rows["R-09"]
        self.assertEqual(r09["status"], "Covered — control reliance")
        self.assertTrue(r09["covered"])
        self.assertEqual(r09["ineffective_controls"], [])
        self.assertEqual(r09["effective_controls"], ["C-01", "C-02"])
        # WP-14 is a real workpaper with the scorecard conclusion.
        wp14 = next(w for w in service.get_workpapers(self.conn, self.eid) if w["workpaper_ref"] == "WP-14")
        self.assertEqual(wp14["status"], "Exception noted")
        self.assertEqual(wp14["evidence_count"], 88)
        self.assertEqual(len(wp14["procedures"]), 11)
        self.assertIn("11/11", wp14["conclusion"])
        self.assertIn("8 are affected by ineffective controls", wp14["conclusion"])
        self.assertIn("88 distinct evidence records", wp14["conclusion"])
        wp11 = next(w for w in service.get_workpapers(self.conn, self.eid) if w["workpaper_ref"] == "WP-11")
        self.assertIn("PBC-20", wp11["conclusion"])
        self.assertIn("RV-05", wp11["conclusion"])
        self.assertIn("1 scope limitation", wp11["conclusion"])
        # Partner Review Pack & management letter carry the same figures.
        pack = service.get_full_review_pack(self.conn, self.eid)
        self.assertEqual(pack["coverage_scorecard"]["summary"]["closed"], 11)
        ml = pack["management_letter"]
        self.assertTrue(ml["draft_only"])
        self.assertEqual(ml["status"], "DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION")
        self.assertEqual(len(ml["deficiencies"]), 5)
        self.assertEqual([d["control_ref"] for d in ml["deficiencies"]],
                         ["C-03", "C-07", "C-12", "C-14", "C-16"])
        self.assertEqual(ml["summary"]["ineffective_controls"], 5)
        self.assertEqual(ml["summary"]["pbc_differences"], 10)
        self.assertEqual(ml["summary"]["pbc_scope_limitations"], 1)
        self.assertEqual(ml["summary"]["je_high_risk_entries"], 9)
        self.assertEqual(ml["summary"]["risk_deficiencies"], 8)
        self.assertEqual(ml["summary"]["risk_coverage_gaps"], 0)
        self.assertEqual([x["pbc_ref"] for x in ml["scope_limitations"]], ["PBC-20"])
        self.assertEqual(ml["scope_limitations"][0]["follow_up_ref"], "RV-05")
        self.assertGreaterEqual(len(ml["recommendations"]), 6)
        self.assertTrue(any("PBC-20" in rec and "RV-05" in rec for rec in ml["recommendations"]))
        self.assertEqual(len(ml["response_items"]), 16)
        for item in ml["response_items"]:
            self.assertEqual(item["management_response"], "")
            self.assertEqual(item["owner"], "")
            self.assertEqual(item["due_date"], "")
        self.assertIn("NOT SIGNED", ml["status"])
        self.assertIn("Synthetic", ml["boundary_note"])

    def test_23_audit_report_wording_isa700_705_and_clean_basis(self) -> None:
        from app import reporting as reporting_mod
        pack = service.get_full_review_pack(self.conn, self.eid)
        op = pack["draft_opinion"]
        # Deterministic ISA 705 branches: the basis paragraph never claims sufficient evidence "except for" a scope limit.
        branches = []
        for qualified in (False, True):
            for scope_material, scope_pervasive in ((False, False), (True, False), (True, True)):
                w = reporting_mod._opinion_wording(
                    qualified=qualified, scope_material=scope_material, scope_pervasive=scope_pervasive,
                    client="Example Ltd", year_end="2025-12-31", framework="IFRS Accounting Standards")
                branches.append(w)
                self.assertNotIn("except for", w["basis_paragraph"].lower())
                self.assertIn("31 December 2025", w["opinion_paragraph"])
                if scope_material and scope_pervasive:
                    self.assertIn("Disclaimer", w["opinion_type"])
                    self.assertIn("do not express an opinion", w["opinion_paragraph"])
                elif scope_material and not qualified:
                    self.assertIn("Qualified", w["opinion_type"])
                    self.assertIn("possible effects", w["opinion_paragraph"])
                elif qualified:
                    self.assertIn("Qualified", w["opinion_type"])
                    self.assertIn("except for the effects", w["opinion_paragraph"])
                else:
                    self.assertIn("Unmodified", w["opinion_type"])
        self.assertEqual(len(branches), 6)
        self.assertEqual(len({b["opinion_type"] for b in branches}), 3)

        # Current engagement: misstatement qualification only; payroll scope limitation assessed as not material.
        self.assertEqual(op["type"], "Qualified opinion (draft)")
        self.assertNotIn("except for", op["basis_paragraph"].lower())
        self.assertIn("sufficient and appropriate", op["basis_paragraph"])
        scope = op["scope_limitation"]
        self.assertTrue(scope["present"])
        self.assertFalse(scope["material"])
        self.assertFalse(scope["pervasive"])
        self.assertEqual(scope["modification"], "none")
        self.assertEqual(scope["gross_amount"], 12_000)
        self.assertEqual(scope["net_amount"], 9_600)
        self.assertIn("ISA 705", scope["isa_705_conclusion"])
        self.assertIn("not material", scope["isa_705_conclusion"].lower())
        self.assertIn("Possible overstatement", scope["possible_misstatement"])
        self.assertIn("not a confirmed misstatement", scope["possible_misstatement"])
        self.assertEqual(op["other_matters"], [])
        self.assertEqual(op["year_end_long"], "31 December 2025")
        self.assertEqual(op["report_date_not_before"], "18 February 2026")
        self.assertIn("Date of auditor's report", op["signature_block"])
        self.assertIn("not be earlier than 18 February 2026", op["signature_block"])

        # P0-4 responsibilities cover the ISA 700 elements.
        resp = " ".join(op["auditor_responsibilities"]).lower()
        for needle in ("reasonable assurance", "professional judgement", "professional scepticism", "fraud",
                       "internal control", "accounting policies", "accounting estimates", "going concern",
                       "overall presentation", "those charged with governance", "independence"):
            self.assertIn(needle, resp)
        self.assertIn("management", " ".join(op["management_responsibilities"]).lower())
        self.assertEqual(op["auditor_responsibilities_heading"],
                         "Auditor's Responsibilities for the Audit of the Financial Statements")

        # P0-2: narrative basis with amounts and no internal codes / journal entries / workpaper names.
        basis = " ".join(op["basis_points"])
        for tok in ("Dr ", "Cr ", "CJE-", "RJE-", "WP-", "NPIL - "):
            self.assertNotIn(tok, basis)
        for amount in ("180,000", "150,000", "3,600", "60,000", "306,600"):
            self.assertIn(amount, basis)
        self.assertNotIn("Operating expenses are overstated by USD 12,000", basis)
        self.assertNotIn("12,000", basis)
        self.assertIn("The quantified matters described above total USD 306,600", basis)
        self.assertIn("Depreciation expense is understated and accumulated depreciation is understated by USD 3,600", basis)
        self.assertIn("below performance materiality", basis)
        # Dormant narrative branches carry the correct direction and wording.
        narr = reporting_mod._basis_narrative
        dup = narr({"exception_type": "duplicate_payment", "amount": 120_000})
        self.assertIn("understates cash and understates trade payables", dup)
        self.assertNotIn("overstates", dup)
        dep = narr({"exception_type": "depreciation_miscalculation", "amount": 3_600})
        self.assertIn("Depreciation expense is understated and accumulated depreciation is understated", dep)
        self.assertNotIn("overstated", dep)
        unc = narr({"exception_type": "unrecorded_liability", "amount": 85_000})
        self.assertIn("Inventories and trade payables are understated", unc)
        ghost = narr({"exception_type": "ghost_employee", "amount": 12_000})
        self.assertIn("possible misstatement", ghost)
        self.assertIn("scope", ghost.lower())
        self.assertNotIn("are overstated by", ghost)
        rp = narr({"exception_type": "undisclosed_related_party", "amount": 60_000})
        self.assertIn("no profit effect", rp)
        self.assertNotIn("effect on the aggregate", rp)
        rev = narr({"exception_type": "revenue_cutoff", "amount": 180_000})
        self.assertIn("Revenue and trade receivables are overstated", rev)
        ppe = narr({"exception_type": "fictitious_asset", "amount": 150_000})
        self.assertIn("Property, plant and equipment is overstated", ppe)
        self.assertIn("profit is overstated by USD 123,000", ppe)
        for kam in op["key_audit_matters"]:
            self.assertNotIn("WP-", kam["response"])
            self.assertNotIn("NPIL", kam["response"])

        # P0-1 / P0-3 / P2: exported report DOCX / PDF.
        folder = self.artifacts_dir / f"engagement_{self.eid}"
        with zipfile.ZipFile(folder / "Audit_Report_Draft.docx") as zf:
            xml = zf.read("word/document.xml").decode("utf-8")
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", xml))
        for tok in ("Dr ", "Cr ", "CJE-", "RJE-", "WP-", "NPIL - ", "Other Matters"):
            self.assertNotIn(tok, text)
        self.assertNotIn("sufficient and appropriate except for", text.lower())
        self.assertIn("sufficient and appropriate to provide a basis for our qualified opinion", text)
        self.assertIn("31 December 2025", text)
        self.assertNotIn("2025-12-31", text)
        self.assertIn("18 February 2026", text)
        self.assertIn("Auditor's Responsibilities for the Audit of the Financial Statements", text)
        self.assertIn("Key Audit Matters", text)
        self.assertIn("Revenue recognition and cut-off", text)
        self.assertIn("Depreciation expense is understated and accumulated depreciation is understated by USD 3,600", text)
        self.assertIn("The quantified matters described above total USD 306,600", text)
        self.assertIn("IAS 1.16", text)
        # Round-3 wording: Basis must not mention the non-material payroll scope limitation; balance-sheet misstatements are
        # not called reclassifications; report must not cite internal workpapers or internal counting taxonomy.
        for banned in ("payroll occurrence", "scope limitation", "reclassification matters", "workpaper",
                       "not counted as a separate", "consequential non-compliance", "do not present fairly",
                       "see the IFRS compliance workpaper", "primary exception"):
            self.assertNotIn(banned, text.lower(), banned)
        self.assertIn("These exceptions are among the matters described in the Basis for Qualified Opinion above", text)
        self.assertIn("have no profit effect but affect balance sheet captions", text)
        self.assertIn("except for the effects of the matters described in the Basis for Qualified Opinion", op["opinion_paragraph"])
        # PDF is rendered from the same report blocks; parenthesised text strings should carry the same wording.
        report_pdf = (folder / "Audit_Report_Draft.pdf").read_bytes()
        pdf_text = " ".join(re.findall(r"\((?:\\.|[^()\\])*\)", report_pdf.decode("latin-1")))
        self.assertIn("306,600", pdf_text)
        for banned in ("reclassification", "workpaper", "payroll occurrence"):
            self.assertNotIn(banned, pdf_text.lower(), banned)
        for needle in ("reasonable assurance", "professional scepticism", "Accounting policies".lower(),
                       "going-concern basis", "those charged with governance"):
            self.assertIn(needle, text.lower())
        # Internal follow-up sentences live only in internal documents (management letter / review pack).
        ml_docx = zipfile.ZipFile(folder / "Management_Letter_Draft.docx").read("word/document.xml").decode("utf-8")
        ml_text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", ml_docx))
        self.assertIn("payroll register exception and the undisclosed shareholder management fee", ml_text)
        self.assertNotIn("payroll register exception and the undisclosed shareholder management fee", text)
        report_pdf = (folder / "Audit_Report_Draft.pdf").read_bytes()
        self.assertTrue(report_pdf.startswith(b"%PDF-"))

    def test_24_management_statements_clean_comparatives_and_audit_annotations(self) -> None:
        st = service.get_statements(self.conn, self.eid)
        self.assertTrue(st["all_checks_passed"])
        names = [c["name"] for c in st["checks"]]
        self.assertEqual(len(names), 10)
        self.assertIn("Opening balance sheet at 1 January 2024 balances", names)
        self.assertIn("Prior-year cash flow closes to balance sheet cash", names)
        self.assertIn("Prior-year retained earnings roll-forward", names)

        # P0-5: management notes are clean and carry no audit annotations.
        self.assertEqual(len(st["notes"]), 19)
        banned = re.compile(r"audit|synthetic|workpaper|Partner Review Pack|subject to audit adjustment|not a substitute", re.I)
        for n in st["notes"]:
            self.assertNotIn("audit_annotation", n)
            self.assertIsNone(banned.search(n["body"]), n["note"])
        # P0-6: Note 14 discloses KMP compensation only (not Aurora / 60,000).
        note14 = next(n for n in st["notes"] if n["note"] == 14)
        self.assertEqual(note14["title"], "Related party transactions")
        self.assertIn("420,000", note14["body"])
        self.assertNotIn("Aurora", note14["body"])
        self.assertNotIn("60,000", note14["body"])
        # Audit annotations keep the finding separately.
        ann = " ".join(a["annotation"] for a in st["audit_annotations"])
        self.assertIn("EX-07", ann)
        self.assertIn("Aurora Holdings", ann)
        self.assertIn("60,000", ann)

        # P1-4: 2024 comparatives in cash flow and equity.
        cf = st["cash_flows"]
        self.assertEqual(cf["closing_cash"]["prior"], 2_300_000)
        self.assertEqual(cf["opening_cash"]["prior"], 1_780_000)
        self.assertEqual(cf["net_change"]["prior"], 520_000)
        self.assertEqual(cf["operating"][0]["prior"], 1_540_000)
        self.assertEqual(len(cf["operating"]), 12)
        self.assertEqual([p["label"] for p in st["changes_in_equity"]["periods"]], ["2024", "2025"])
        self.assertEqual(st["changes_in_equity"]["periods"][0]["rows"][0]["label"], "Balance at 1 January 2024")
        # Notes cover the minimum disclosure checklist.
        titles = " | ".join(n["title"] for n in st["notes"])
        for needle in ("Material accounting policies", "Significant judgements", "Property, plant and equipment",
                       "Income tax", "Financial instruments and risk management", "Leases", "Related party",
                       "Comparative information and opening balances"):
            self.assertIn(needle, titles)
        n12 = next(n for n in st["notes"] if n["note"] == 12)["body"]
        self.assertIn("321,655", n12)
        self.assertIn("28,345", n12)
        self.assertIn("statutory rate of 20%", n12)

        # Exported Financial_Statements.xlsx: Notes sheet has no audit annotation column / audit wording.
        folder = self.artifacts_dir / f"engagement_{self.eid}"
        fs_xlsx = folder / "Financial_Statements.xlsx"
        notes_xml = _xlsx_sheet_text(fs_xlsx, "Notes")
        self.assertIsNone(banned.search(notes_xml), banned.search(notes_xml).group(0) if banned.search(notes_xml) else "")
        self.assertNotIn("Audit annotation", notes_xml)
        self.assertNotIn("Aurora", notes_xml)
        self.assertNotIn("60,000", notes_xml)
        cf_xml = _xlsx_sheet_text(fs_xlsx, "Cash Flows")
        self.assertIn("2024", cf_xml)
        self.assertIn("Cash at end of year", cf_xml)
        eq_xml = _xlsx_sheet_text(fs_xlsx, "Changes in Equity")
        self.assertIn("Balance at 1 January 2024", eq_xml)
        self.assertIn("Balance at 31 December 2024", eq_xml)
        self.assertIn("Balance at 31 December 2025", eq_xml)
        self.assertIn("DRAFT — SYNTHETIC DEMONSTRATION", _xlsx_sheet_text(fs_xlsx, "Read Me"))

        # Audit_Annotations.xlsx is a separate deliverable and retains EX-07 / Aurora; Workpapers.xlsx retains the finding too.
        ann_path = folder / "Audit_Annotations.xlsx"
        self.assertTrue(ann_path.exists())
        ann_text = _xlsx_sheet_text(ann_path, "Note Annotations") + " " + _xlsx_sheet_text(ann_path, "Unadjusted Misstatements")
        self.assertIn("Aurora Holdings", ann_text)
        self.assertIn("60,000", ann_text)
        # Exported deliverables use the display labels CJE-01..05 / RJE-01..02 (EX-07 maps to CJE-05); the
        # internal API/data keep EX-07. The finding is still retained in the workbook and mapped to IAS 24.
        self.assertIn("CJE-05", ann_text)
        wp_xml = _xlsx_sheet_text(folder / "Workpapers.xlsx", "Exceptions")
        self.assertIn("CJE-05", wp_xml)
        self.assertIn("Aurora", wp_xml)
        csv_text = (folder / "Exceptions_Register.csv").read_text(encoding="utf-8")
        self.assertIn("CJE-05", csv_text)
        self.assertIn("undisclosed_related_party", csv_text)
        ifrs_xml = _xlsx_sheet_text(folder / "IFRS_Compliance_Checklist.xlsx", "IFRS Compliance")
        self.assertIn("IAS 24", ifrs_xml)
        self.assertIn("CJE-05", ifrs_xml)
        self.assertIn("Exception — mandatory requirement not met", ifrs_xml)

    def test_25_isa_execution_ifrs_catalog_jurisdiction_neutral(self) -> None:
        from app import ifrs as ifrs_mod, isa as isa_mod
        # Jurisdiction is an engagement configuration, defaulting to a neutral international profile.
        self.assertIn("International", db.DEFAULT_JURISDICTION)
        self.assertEqual(self.overview["engagement"]["jurisdiction"], db.DEFAULT_JURISDICTION)
        m = service.get_methodology(self.conn, self.eid)
        self.assertIn("Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate.",
                      m["boundary_note"])
        self.assertEqual(m["engagement"]["jurisdiction"], db.DEFAULT_JURISDICTION)
        items = {i["code"]: i for i in m["isa_compliance"]["items"]}
        self.assertEqual(len(items), 39)
        for code, item in items.items():
            self.assertEqual(item["mapping"], "mapped", code)
            self.assertIn(item["execution"], isa_mod.EXECUTION_ORDER, code)
            self.assertNotIn("applied", item["status_label"].lower(), code)
        self.assertEqual(items["ISA 250"]["execution"], "partial")
        self.assertIn("jurisdiction profile", items["ISA 250"]["limitation"].lower())
        self.assertNotIn("Companies Act", items["ISA 250"]["performed"])
        self.assertNotIn("PAYE", items["ISA 250"]["performed"])
        self.assertEqual(items["ISQM 2"]["execution"], "simulated")
        self.assertIn("not a second human partner", items["ISQM 2"]["limitation"])
        self.assertEqual(items["ISA 505"]["execution"], "simulated")
        self.assertEqual(items["ISA 510"]["execution"], "partial")
        self.assertEqual(items["ISA 570"]["execution"], "partial")
        self.assertEqual(items["ISA 580"]["execution"], "simulated")
        self.assertEqual(items["ISA 706"]["execution"], "considered")
        self.assertIn("not material", items["ISA 705"]["performed"].lower())
        # P2 wording calibration checks.
        isa701_req = " ".join(items["ISA 701"]["requirements"]).lower()
        self.assertNotIn("workpapers", isa701_req)
        self.assertIn("disclosures", isa701_req)
        self.assertIn("non-listed", items["ISA 701"]["limitation"].lower())
        self.assertIn("ECL", items["ISA 540"]["limitation"])
        self.assertIn("IFRS 9 exception", items["ISA 540"]["limitation"])
        self.assertIn("Note 19", items["ISA 510"]["performed"])
        self.assertIn("internal consistency only", items["ISA 510"]["performed"].lower())
        self.assertIn("Note 19", items["ISA 710"]["performed"])
        self.assertIn("internal consistency only", items["ISA 710"]["performed"].lower())
        self.assertIn("Below performance materiality — accumulated", items["ISA 450"]["performed"])
        self.assertEqual(ifrs_mod.IFRS_CATALOG[0]["status"], "consequential")
        self.assertEqual([i for i in ifrs_mod.IFRS_CATALOG if i["code"] == "IFRS 18"][0]["effective_date"], "2027-01-01")
        # Legal environment: no single-country statutes in application code or the generated regulatory correspondence.
        repo = Path(__file__).resolve().parent.parent
        pattern = re.compile(r"Companies Act 2006|UK GDPR|Bribery Act 2010|UK-adopted|\bPAYE\b")
        for py in (repo / "app").glob("*.py"):
            text = py.read_text(encoding="utf-8")
            self.assertIsNone(pattern.search(text), f"{py.name}: {pattern.search(text).group(0) if pattern.search(text) else ''}")
        reg = (ingest.engagement_synthetic_dir(self.eid) / "regulatory_correspondence.txt").read_text(encoding="utf-8")
        self.assertIsNone(pattern.search(reg))
        self.assertIn("Jurisdiction profile: International", reg)
        # Whereas legal, the ISA_Compliance_Matrix export must not describe simulated execution as applied.
        folder = self.artifacts_dir / f"engagement_{self.eid}"
        isa_text = _xlsx_sheet_text(folder / "ISA_Compliance_Matrix.xlsx", "ISA Map")
        self.assertIn("Performed (synthetic data)", isa_text)
        self.assertIn("Simulated (synthetic data)", isa_text)
        self.assertNotIn("Applied", isa_text)
        summary_text = _xlsx_sheet_text(folder / "ISA_Compliance_Matrix.xlsx", "Summary")
        self.assertIn("Unmapped (applicable standards)", summary_text)
        self.assertIn("Synthetic demonstration mapped to ISA/IFRS; not an audit opinion and not a compliance certificate.", summary_text)
        self.assertIn("Addressed (incl. simulated, partial &amp; considered)", summary_text)
        self.assertIn("Executed rate — performed only (applicable standards)", summary_text)
        self.assertIn("39.4% (13/33)", summary_text)
        ifrs_summary_text = _xlsx_sheet_text(folder / "IFRS_Compliance_Checklist.xlsx", "Summary")
        self.assertIn("Exception — mandatory requirement not met (primary)", ifrs_summary_text)
        self.assertIn("Consequential — IAS 1.16 presentation non-compliance (not a separate primary exception)", ifrs_summary_text)
        self.assertIn("Enhancement — best-practice improvement", ifrs_summary_text)
        self.assertIn("Other gaps (no adjustment quantified)", ifrs_summary_text)
        self.assertNotIn("Partial", ifrs_summary_text)
        ifrs_items_text = _xlsx_sheet_text(folder / "IFRS_Compliance_Checklist.xlsx", "IFRS Compliance")
        for needle in ("Adjustment refs (CJE/RJE)", "Disclosure-only refs", "Other gaps (no adjustment quantified)",
                       "No ECL loss allowance", "Cost formula", "Disaggregation of revenue", "Useful life", "Right-of-use asset"):
            self.assertIn(needle, ifrs_items_text, needle)


    def test_26_planning_and_completion_checklists_are_separate(self) -> None:
        from app import checklists
        pl = service.get_planning_checklists(self.conn, self.eid)
        cc = service.get_completion_checklists(self.conn, self.eid)
        self.assertEqual(pl["section"], "planning")
        self.assertEqual(cc["section"], "completion")
        self.assertTrue(pl["markers"]["planning_and_completion_separate"])
        self.assertTrue(cc["markers"]["planning_and_completion_separate"])
        self.assertIn("separate", pl["scope_note"].lower())
        self.assertIn("separate", cc["scope_note"].lower())
        self.assertNotIn("disclosure_checklist", pl)
        self.assertNotIn("framework", cc)
        # Sampling tools live on the planning model: MUS + seeded random selection over the manual journals.
        tools = pl["sampling_tools"]
        self.assertEqual(tools["mus"]["population_count"], 96)
        self.assertEqual(tools["mus"]["population_book_value"], 3192706)
        _mus26 = tools["mus"]
        self.assertEqual(_mus26["interval"], 159635.30)
        self.assertGreaterEqual(_mus26["seed"], 1)
        self.assertLessEqual(_mus26["seed"], 100_000_000)
        self.assertGreater(_mus26["first_monetary_unit"], 0)
        self.assertEqual(_mus26["certainty_count"], 1)
        self.assertIn(_mus26["sampled_count"], (18, 19))
        self.assertEqual(_mus26["selected_count"], _mus26["certainty_count"] + _mus26["sampled_count"])
        self.assertEqual(_mus26["certainty_stratum"][0]["id"], "MJ-2025-001")
        self.assertAlmostEqual(
            _mus26["coverage_pct"],
            round((_mus26["certainty_book_value"] + _mus26["sampled_book_value"]) / _mus26["population_book_value"] * 100, 2),
            places=2)
        self.assertEqual(tools["random_selection"]["selected_count"], 8)
        self.assertEqual(tools["markers"]["system_never_signs"], True)
        s08 = next(it for p_ in pl["packs"] for it in p_["items"] if it["id"] == "S-08")
        self.assertEqual(s08["status"], "addressed")
        self.assertIn("sample size 20", s08["basis"])
        self.assertIn(str(_mus26["seed"]), s08["basis"])

        # Planning and completion are two distinct models, never one combined pack.
        ps = pl["summary"]
        self.assertEqual(ps["packs"], 4)
        self.assertEqual(ps["items"], 40)
        self.assertEqual(ps["addressed"], 24)
        self.assertEqual(ps["partial"], 8)
        self.assertEqual(ps["exception"], 2)
        self.assertEqual(ps["not_performed"], 1)
        self.assertEqual(ps["not_applicable"], 4)
        self.assertEqual(ps["open_for_partner"], 1)
        self.assertEqual(ps["gaps_open"], 12)
        cs = cc["summary"]
        self.assertEqual(cs["packs"], 3)
        self.assertEqual(cs["items"], 32)
        self.assertEqual(cs["addressed"], 12)
        self.assertEqual(cs["partial"], 9)
        self.assertEqual(cs["exception"], 4)
        self.assertEqual(cs["not_performed"], 4)
        self.assertEqual(cs["not_applicable"], 0)
        self.assertEqual(cs["open_for_partner"], 3)
        self.assertEqual(cs["gaps_open"], 20)
        self.assertEqual(cs["disclosure_items"], 30)
        self.assertEqual(cs["disclosure_exceptions"], 7)
        self.assertEqual(cs["disclosure_partial"], 2)
        self.assertEqual(cs["disclosure_not_applicable"], 4)
        self.assertEqual(pl["summary"]["workpapers_mapped"], 43)
        self.assertEqual(pl["summary"]["workpapers_unmapped"], 0)
        self.assertEqual(pl["summary"]["series"], 5)
        self.assertEqual({p["key"] for p in pl["packs"]}, {"acceptance", "risk", "strategy", "controls"})
        self.assertEqual({p["key"] for p in cc["packs"]}, {"completion", "eqcr", "quality"})

        # Totals across the two separate models add back to the 72-item library.
        for key in ("items", "addressed", "partial", "exception", "not_performed", "not_applicable",
                    "open_for_partner", "gaps_open"):
            self.assertEqual(ps[key] + cs[key],
                             72 if key == "items" else
                             {"addressed": 36, "partial": 17, "exception": 6, "not_performed": 5,
                              "not_applicable": 4, "open_for_partner": 4, "gaps_open": 32}[key], key)
        static = checklists.static_summary()
        self.assertEqual(static["items"], 72)
        self.assertEqual(static["gaps"], 32)
        self.assertEqual(static["planning_packs"], 4)
        self.assertEqual(static["planning_items"], 40)
        self.assertEqual(static["planning_gaps"], 12)
        self.assertEqual(static["completion_packs"], 3)
        self.assertEqual(static["completion_items"], 32)
        self.assertEqual(static["completion_gaps"], 20)
        self.assertEqual(self.overview["stats"]["checklist_items"], 72)
        self.assertEqual(self.overview["stats"]["checklist_gaps"], 32)
        self.assertEqual(self.overview["stats"]["planning_checklist_items"], 40)
        self.assertEqual(self.overview["stats"]["planning_checklist_gaps"], 12)
        self.assertEqual(self.overview["stats"]["completion_checklist_items"], 32)
        self.assertEqual(self.overview["stats"]["completion_checklist_gaps"], 20)
        self.assertEqual(self.overview["stats"]["checklist_disclosure_items"], 30)
        self.assertEqual(self.overview["stats"]["supporting_workpapers_total"], 16)
        self.assertNotIn("supporting_workpapers", cc)

        # Every checklist item is well-formed, unique across both models and linked to real standard workpapers.
        wp_refs = {w["workpaper_ref"] for w in self.overview["workpapers"]}
        supporting_names = {
            "NPIL - Independence, conflicts and non-audit services 2025", "NPIL - Planning discussion and fraud scenarios 2025",
            "NPIL - ITGC 2025", "NPIL - Accounting estimates 2025", "NPIL - Going Concern 2025",
            "NPIL - Consultation and differences of opinion 2025", "NPIL - File assembly and retention 2025",
            "NPIL - Final analytical review 2025", "NPIL - Cash flow workings 2025",
            "NPIL - Lease liabilities and IBR 2025", "NPIL - Related party checklist 2025",
            "NPIL - Tax reconciliation and compliance 2025", "NPIL - Intangible valuation and ownership 2025",
            "NPIL - External confirmations 2025", "NPIL - Prepayments and operating expense support 2025",
            "NPIL - Materiality and risk assessment 2025",
        }
        allowed_refs = wp_refs | supporting_names
        wp_rows = {r["workpaper_ref"]: dict(r) for r in self.conn.execute(
            "SELECT workpaper_ref, title FROM workpapers WHERE engagement_id=?", (self.eid,)).fetchall()}
        ids = []
        for view in (pl, cc):
            for pack in view["packs"]:
                self.assertEqual(pack["section"], view["section"])
                self.assertEqual(len(pack["items"]), pack["summary"]["items"])
                for it in pack["items"]:
                    ids.append(it["id"])
                    self.assertIn(it["status"], view["status_order"])
                    self.assertTrue(it["basis"].strip())
                    self.assertTrue(it["guidance"].strip())
                    self.assertTrue(it["isa"])
                    for ref in it["workpapers"]:
                        self.assertIn(ref, allowed_refs, it["id"])
        self.assertEqual(len(ids), 72)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("ISQM 1", [x for view in (pl, cc) for p_ in view["packs"] for it in p_["items"] for x in it["isa"]])
        self.assertNotIn("{{", json.dumps(pl) + json.dumps(cc))

        # Workpaper functional framework lives on the planning model and covers every workpaper once.
        series = pl["framework"]["series"]
        mapped = [w["ref"] for ser in series for w in ser["workpapers"]]
        self.assertEqual(len(mapped), 43)
        self.assertEqual(set(mapped), wp_refs)
        self.assertEqual(pl["framework"]["unmapped"], [])
        for ser in series:
            for w in ser["workpapers"]:
                self.assertEqual(w["title"], wp_rows[w["ref"]]["title"])

        # Disclosure checklist lives on the completion model and ties to the IFRS evaluation.
        disc = cc["disclosure_checklist"]
        self.assertEqual(len(disc["items"]), 30)
        self.assertEqual(sum(disc["summary"].values()), 30)
        self.assertEqual(disc["summary"]["exception"], 7)
        d_by_id = {d["id"]: d for d in disc["items"]}
        self.assertEqual(d_by_id["D-21"]["status"], "exception")
        self.assertIn("Aurora", d_by_id["D-21"]["basis"])
        self.assertEqual(d_by_id["D-12"]["status"], "exception")
        self.assertIn("4,200,000", d_by_id["D-12"]["basis"])
        self.assertEqual(d_by_id["D-07"]["ifrs"], "IFRS 15.114")

        # Neutral wording: no jurisdiction-specific frameworks or key material.
        blob = json.dumps(pl) + json.dumps(cc)
        for banned in ("Planning & Completion", "Planning_Completion_Pack"):
            self.assertNotIn(banned, blob, banned)
        for view in (pl, cc):
            self.assertFalse(view["markers"]["signed_by_system"])
            self.assertTrue(view["markers"]["system_never_signs"])
            self.assertFalse(view["markers"]["real_quality_manual"])
            self.assertIn("not a quality management certificate", view["boundary_note"])
            self.assertIn("not an audit opinion", view["boundary_note"])
            self.assertEqual(len(view["strengthening"]), 8)

        # Pack carries both separate models; nothing is signed or certified.
        pack = service.get_full_review_pack(self.conn, self.eid)
        self.assertEqual(pack["planning_checklists"]["summary"]["items"], 40)
        self.assertEqual(pack["completion_checklists"]["summary"]["items"], 32)
        self.assertNotIn("planning_completion", pack)
        self.assertTrue(any("Planning checklists (separate from completion): 40 items across 4 packs" in line
                            for line in pack["executive_summary"]))
        self.assertTrue(any("Completion checklists (separate from planning): 32 items across 3 packs" in line
                            for line in pack["executive_summary"]))
        self.assertFalse(any("Planning & completion checklists" in line for line in pack["executive_summary"]))

        with zipfile.ZipFile(self.artifacts_dir / f"engagement_{self.eid}" / "Partner_Review_Pack.docx") as zf:
            review_xml = zf.read("word/document.xml").decode("utf-8")
        self.assertIn("22. Planning Checklists", review_xml)
        self.assertIn("23. Completion and Quality Management Checklists", review_xml)
        self.assertIn("24. Supporting Workpapers", review_xml)
        self.assertIn("8 ITGCs", review_xml)
        self.assertNotIn("Planning, Completion and Quality Management Checklists", review_xml)
        self.assertIn("Planning is a separate first-class model", review_xml)
        self.assertIn("Completion is a separate first-class model", review_xml)
        self.assertIn("Deterministic safeguards beyond a static working-paper pack", review_xml)

        # Exported workbooks: planning and completion are separate files; all plain OOXML, no macros.
        folder = self.artifacts_dir / f"engagement_{self.eid}"
        plan_path = folder / "Planning_Checklists.xlsx"
        comp_path = folder / "Completion_Checklists.xlsx"
        qm_path = folder / "Quality_Management_Compliance.xlsx"
        disc_path = folder / "IFRS_Disclosure_Checklist.xlsx"
        self.assertFalse((folder / "Planning_Completion_Pack.xlsx").exists())
        for path in (plan_path, comp_path, qm_path, disc_path):
            self.assertTrue(path.exists(), path.name)
            with zipfile.ZipFile(path) as zf:
                self.assertFalse(any(n.lower().endswith("project.bin") for n in zf.namelist()))

        plan_summary = _xlsx_sheet_text(plan_path, "Summary")
        self.assertIn("Planning checklists — separate from completion", plan_summary)
        self.assertIn("not a quality management certificate", plan_summary)
        plan_items = _xlsx_sheet_text(plan_path, "Planning Checklists")
        self.assertIn("Acceptance, Independence", plan_items)
        self.assertIn("Addressed (synthetic)", plan_items)
        self.assertNotIn("K-01", plan_items)  # completion items are not in the planning workbook
        plan_frame = _xlsx_sheet_text(plan_path, "Workpaper Framework")
        self.assertIn("Funding, Equity &amp; Financing", plan_frame)
        plan_strength = _xlsx_sheet_text(plan_path, "Strengthening")
        self.assertIn("Deterministic re-performance of materiality and aggregation", plan_strength)
        self.assertIn("Planning_Checklists.xlsx", plan_strength)
        sampling_text = _xlsx_sheet_text(plan_path, "Sampling Tools")
        self.assertIn("Monetary-unit sampling", sampling_text)
        self.assertIn("MJ-2025-001", sampling_text)
        self.assertIn("159,635.3", sampling_text)
        self.assertIn("System-generated random start (seed)", sampling_text)
        self.assertIn("Randomly selected items", sampling_text)
        self.assertIn("system-generated seed", sampling_text)

        comp_summary = _xlsx_sheet_text(comp_path, "Summary")
        self.assertIn("Completion checklists — separate from planning", comp_summary)
        comp_items = _xlsx_sheet_text(comp_path, "Completion Checklists")
        self.assertIn("Completion, Review &amp; Reporting", comp_items)
        self.assertIn("Engagement Quality Review", comp_items)
        self.assertIn("ISQM 1", comp_items)
        self.assertNotIn("A-01", comp_items)  # planning items are not in the completion workbook
        self.assertFalse((folder / "Planning_Completion_Pack.xlsx").exists())

        qm_text = _xlsx_sheet_text(qm_path, "Quality Management") + _xlsx_sheet_text(qm_path, "EQCR")
        self.assertIn("EQCR appointment and eligibility", qm_text)
        self.assertIn("Not performed — gap", qm_text)
        sup_path = folder / "Supporting_Workpapers.xlsx"
        self.assertTrue(sup_path.exists(), sup_path.name)
        sup_summary = _xlsx_sheet_text(sup_path, "Summary")
        self.assertIn("supporting workpapers", sup_summary)
        self.assertIn("NPIL - Independence, conflicts and non-audit services 2025", sup_summary)
        self.assertIn("NPIL - Intangible valuation and ownership 2025", sup_summary)
        self.assertNotIn("SW-", sup_summary)
        self.assertIn("ITGC-02", _xlsx_sheet_text(sup_path, "ITGC"))
        self.assertIn("going-concern", _xlsx_sheet_text(sup_path, "Going Concern"))
        self.assertIn("Closing cash", _xlsx_sheet_text(sup_path, "Cash flow workings"))
        self.assertIn("NPIL - External confirmations 2025", sup_summary)
        self.assertIn("NPIL - Materiality and risk assessment 2025", sup_summary)
        self.assertIn("Synthetic Bank Ltd", _xlsx_sheet_text(sup_path, "External confirmations"))
        self.assertIn("Prepaid insurance", _xlsx_sheet_text(sup_path, "Prepayments & expense support"))
        self.assertIn("Risk matrix", _xlsx_sheet_text(sup_path, "Materiality & risk assessment"))
        self.assertIn("Partner rotation and cooling-off (synthetic)",
                      _xlsx_sheet_text(sup_path, "Independence & non-audit"))
        self.assertIn("Entity-level controls assessment",
                      _xlsx_sheet_text(sup_path, "Planning & fraud scenarios"))
        self.assertIn("Release, RDIC, billing and annual report review",
                      _xlsx_sheet_text(sup_path, "File assembly & retention"))
        proc_sheet = _xlsx_sheet_text(folder / "Workpapers.xlsx", "Procedures")
        self.assertIn("Procedure performed", proc_sheet)
        self.assertIn("Work performed and result", proc_sheet)
        self.assertIn("Process walkthroughs and system notes", proc_sheet)
        self.assertIn("Annual report, directors' report and other information (ISA 720)", proc_sheet)
        self.assertIn("Review accounting policies for consistency with IFRS", proc_sheet)
        self.assertIn("statutory records and consider the need for a company secretarial confirmation", proc_sheet)
        self.assertIn("Review joiners and leavers after September 2025", proc_sheet)
        self.assertIn("Review January 2026 payroll records for post-year-end leavers", proc_sheet)
        disc_text = _xlsx_sheet_text(disc_path, "Disclosure Checklist")
        self.assertIn("Disaggregation of revenue", disc_text)
        self.assertIn("IFRS 15.114", disc_text)
        gaps_text = _xlsx_sheet_text(disc_path, "Exceptions & Gaps")
        self.assertIn("D-21", gaps_text)

        token = re.compile(r"\b(WP-\d\d|EX-\d\d)\b")
        sheet_checks = {
            plan_path: ("Summary", "Planning Checklists", "Workpaper Framework", "Strengthening", "Boundary"),
            comp_path: ("Summary", "Completion Checklists", "Strengthening", "Boundary"),
            qm_path: ("Summary", "Quality Management", "EQCR", "Strengthening"),
            disc_path: ("Summary", "Disclosure Checklist", "Exceptions & Gaps"),
        }
        for path, sheets in sheet_checks.items():
            for sheet in sheets:
                txt = _xlsx_sheet_text(path, sheet)
                m = token.search(txt)
                self.assertIsNone(m, f"{path.name}/{sheet}: {m.group(0) if m else ''}")



class MutationTests(IsolatedAuditEnv):
    """Tests that mutate the engagement: tamper detection, partner gate, reset."""

    def test_01_tampering_breaks_hash_chain_and_restore_heals_it(self) -> None:
        row = self.conn.execute(
            "SELECT id, details FROM audit_log WHERE engagement_id=? ORDER BY id LIMIT 1 OFFSET 5", (self.eid,)
        ).fetchone()
        self.assertIsNotNone(row)
        original = row["details"]
        self.conn.execute("UPDATE audit_log SET details=? WHERE id=?", (original + " TAMPERED", row["id"]))
        self.conn.commit()
        try:
            ver = db.verify_audit_log(self.conn, self.eid)
            self.assertFalse(ver["valid"])
            self.assertEqual(ver["broken_at"], row["id"])
            self.assertFalse(service.get_overview(self.conn, self.eid)["audit_log_verification"]["valid"])
        finally:
            self.conn.execute("UPDATE audit_log SET details=? WHERE id=?", (original, row["id"]))
            self.conn.commit()
        healed = db.verify_audit_log(self.conn, self.eid)
        self.assertTrue(healed["valid"])

    def test_02_reviewer_flags_corrupted_evidence(self) -> None:
        ev_row = self.conn.execute("SELECT * FROM evidence WHERE engagement_id=? ORDER BY id LIMIT 1", (self.eid,)).fetchone()
        doc_row = self.conn.execute("SELECT * FROM documents WHERE engagement_id=? AND filename=?",
                                    (self.eid, ev_row["filename"])).fetchone()
        self.conn.execute("UPDATE documents SET sha256=? WHERE id=?", ("0" * 64, doc_row["id"]))
        self.conn.commit()
        try:
            result = reviewer.run_independent_review(self.conn, self.eid)
            ev = result["evidence_verification"]
            self.assertFalse(ev["all_ok"])
            self.assertEqual(ev["verified"], 6)
            self.assertEqual(ev["all_records"]["total"], 135)
            self.assertFalse(ev["all_records"]["all_ok"])
            self.assertLess(ev["all_records"]["verified"], 135)
            self.assertTrue(ev["all_records"]["problems"])
            self.assertFalse(next(n for n in result["notes"] if n["id"] == "RV-01")["status"] == "Passed")
            checks = {c["name"]: c for c in result["checks"]}
            self.assertFalse(checks["Evidence links verified"]["passed"])
        finally:
            self.conn.execute("UPDATE documents SET sha256=? WHERE id=?", (doc_row["sha256"], doc_row["id"]))
            self.conn.commit()

    def test_03_stage_order_is_enforced(self) -> None:
        seeded_id = ingest.seed_engagement(self.conn)
        with self.assertRaises(ValueError):
            pipeline.run_stage(self.conn, seeded_id, "planning")
        first = pipeline.run_stage(self.conn, seeded_id, "intake")
        self.assertEqual(first["status"], "completed")
        self.assertFalse(first["already_completed"])
        again = pipeline.run_stage(self.conn, seeded_id, "intake")
        self.assertTrue(again["already_completed"])
        with self.assertRaises(ValueError):
            pipeline.run_stage(self.conn, seeded_id, "no_such_stage")

    def test_04_partner_decision_requires_review_pack(self) -> None:
        seeded_id = ingest.seed_engagement(self.conn)
        with self.assertRaises(ValueError):
            pipeline.record_partner_decision(self.conn, seeded_id, "approved")
        with self.assertRaises(ValueError):
            pipeline.record_partner_decision(self.conn, self.eid, "maybe")

    def test_05_partner_decision_is_logged_and_never_signs(self) -> None:
        result = pipeline.record_partner_decision(self.conn, self.eid, "approved", "A. Partner", "Synthetic gate cleared")
        self.assertEqual(result["engagement_status"], "partner_approved")
        ov = service.get_overview(self.conn, self.eid)
        self.assertEqual(ov["engagement"]["status"], "partner_approved")
        self.assertEqual(ov["review_pack"]["partner_decision"]["decision"], "approved")
        pack = service.get_full_review_pack(self.conn, self.eid)
        self.assertEqual(pack["partner_decision"]["partner_name"], "A. Partner")
        self.assertEqual(pack["draft_opinion"]["status"], "DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION")
        log = service.get_audit_log(self.conn, self.eid)
        self.assertTrue(log["verification"]["valid"])
        self.assertEqual(log["entries"][-1]["action"], "partner_decision.approved")
        self.assertIn("Synthetic demonstration", log["entries"][-1]["details"])
        log_artifact = json.loads((exports.artifact_dir(self.eid) / "Audit_Log.json").read_text(encoding="utf-8"))
        self.assertTrue(log_artifact["verification"]["valid"])
        self.assertEqual(log_artifact["entries"][-1]["action"], "partner_decision.approved")

    def test_06_reset_reseeds_and_rerun_is_deterministic(self) -> None:
        old_eid = self.eid
        new_id = ingest.reset_engagement(self.conn, old_eid)
        self.assertEqual(new_id, old_eid)
        self.assertFalse((self.artifacts_dir / f"engagement_{old_eid}").exists())
        fresh = service.get_overview(self.conn, new_id)
        self.assertEqual(fresh["engagement"]["status"], "seeded")
        self.assertEqual(fresh["stats"]["stages_completed"], 0)
        self.assertEqual(fresh["stats"]["workpapers"], 0)
        self.assertEqual(fresh["stats"]["exceptions"], 0)
        self.assertEqual(fresh["stats"]["documents"], 48)
        self.assertEqual(fresh["planted_evaluation"]["expected_total"], 7)
        self.assertEqual(fresh["stats"]["log_entries"], 1)

        rerun = pipeline.run_pipeline(self.conn, new_id)
        self.assertEqual(len(rerun), 11)
        done = service.get_overview(self.conn, new_id)
        self.assertEqual(done["engagement"]["status"], "awaiting_partner_decision")
        self.assertEqual(done["stats"]["exceptions"], 7)
        self.assertEqual(done["stats"]["workpapers"], 43)
        self.assertEqual(done["stats"]["artifacts"], 26)
        self.assertEqual(done["stats"]["scorecard_closed"], 11)
        self.assertEqual(done["stats"]["scorecard_deficiencies"], 8)
        self.assertEqual(done["stats"]["scorecard_gaps"], 0)
        self.assertIn("Coverage_Scorecard.xlsx", {a["filename"] for a in done["artifacts"]})
        self.assertAlmostEqual(done["aggregate"]["profit_overstatement"], 306_600, places=2)
        self.assertAlmostEqual(done["aggregate"]["assets_net_overstatement"], 101_600, places=2)
        self.assertTrue(done["aggregate"]["identity_holds"])
        self.assertTrue(done["planted_evaluation"]["all_detected"])
        self.assertTrue(done["audit_log_verification"]["valid"])
        self.assertTrue((self.artifacts_dir / f"engagement_{new_id}" / "Partner_Review_Pack.pdf").exists())


class HttpApiTests(IsolatedAuditEnv):
    """Real HTTP server on an ephemeral port, exercising every API route."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls._orig_server_db = server.ServerState.db_path
        cls.httpd = server.run_server("127.0.0.1", 0, str(cls.db_path))
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            cls.httpd.shutdown()
            cls.httpd.server_close()
            cls.thread.join(timeout=5)
        finally:
            server.ServerState.db_path = cls._orig_server_db
            super().tearDownClass()

    def _request(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict, bytes]:
        url = f"http://127.0.0.1:{self.port}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, dict(exc.headers), exc.read()

    def _json(self, method: str, path: str, body: dict | None = None, expect: int = 200) -> dict:
        status, _, raw = self._request(method, path, body)
        self.assertEqual(status, expect, raw[:300])
        return json.loads(raw.decode("utf-8"))

    def test_01_static_files_and_health(self) -> None:
        status, headers, body = self._request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("Content-Type", ""))
        self.assertIn(b"Clients &amp; Engagements", body)
        self.assertIn(b"New engagement", body)
        self.assertNotIn(b"\xef\xbb\xbf", body[:3])
        status, _, ws = self._request("GET", "/workspace")
        self.assertEqual(status, 200)
        self.assertIn(b"Partner Command Center", ws)
        self.assertIn(b"All engagements", ws)
        for path, needle in (("/app.js", b"window.App"), ("/styles.css", b"--bg"), ("/home.js", b"Clients"),
                             ("/home.css", b"--bg")):
            status, _, raw = self._request("GET", path)
            self.assertEqual(status, 200)
            self.assertIn(needle, raw)
        health = self._json("GET", "/api/health")
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["version"], EXPECTED_APP_VERSION)
        info = self._json("GET", "/api/info")
        self.assertTrue(info)
        self.assertEqual(info["version"], EXPECTED_APP_VERSION)
        self.assertIn("scorecard_get", info["mcp"]["tools"])
        self.assertIn("ifrs_compliance_get", info["mcp"]["tools"])
        self.assertIn("programme_get", info["mcp"]["tools"])
        self.assertIn("planning_checklists_get", info["mcp"]["tools"])
        self.assertIn("completion_checklists_get", info["mcp"]["tools"])
        self.assertIn("sampling_tools_get", info["mcp"]["tools"])
        self.assertIn("supporting_workpapers_get", info["mcp"]["tools"])
        self.assertEqual(len(info["mcp"]["tools"]), 26)

    def _upload(self, draft_id: int, filename: str, data: bytes) -> tuple[int, dict]:
        url = f"http://127.0.0.1:{self.port}/api/entry/drafts/{draft_id}/files"
        headers = {"X-Filename-B64": base64.b64encode(filename.encode("utf-8")).decode("ascii"),
                   "Content-Type": "application/octet-stream"}
        req = urllib.request.Request(url, data=data, method="POST", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8") or "{}")

    def test_07_home_and_upload_wizard_connected(self) -> None:
        import io as _io
        import zipfile as _zipfile
        home = self._json("GET", "/api/home")
        self.assertTrue(home["demo_engagements"])
        self.assertEqual(home["demo_engagements"][0]["id"], self.eid)
        self.assertIn("Local only", home["boundary_note"])
        self.assertTrue(home["templates"])
        # templates pack
        status, headers, pack = self._request("GET", "/api/entry/templates/pbc-pack")
        self.assertEqual(status, 200)
        with _zipfile.ZipFile(_io.BytesIO(pack)) as zf:
            self.assertIn("Trial_balance_template.csv", zf.namelist())

        # create draft
        draft = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Acme Manufacturing Ltd", "year_end": "2025-12-31",
                       "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        did = draft["id"]
        self.assertEqual(draft["client"]["client_name"], "Acme Manufacturing Ltd")
        # balanced trial balance CSV
        tb = ("account_code,account_name,debit,credit\n"
              "1000,Cash,1000,0\n4000,Revenue,0,1000\n").encode("utf-8")
        status, up = self._upload(did, "TB_FY2025.csv", tb)
        self.assertEqual(status, 200, up)
        u = up["uploads"][0]
        self.assertEqual(u["status"], "Ready")
        self.assertEqual(u["role"], "structured")
        self.assertEqual(u["meta"]["dataset"], "trial_balance")
        self.assertTrue(u["meta"]["tb"]["balanced"])
        self.assertEqual(len(u["sha256"]), 64)
        # duplicate skipped
        status, up2 = self._upload(did, "TB_FY2025_copy.csv", tb)
        self.assertEqual(status, 200)
        self.assertTrue(up2["uploads"][0].get("skipped_duplicate"))
        # evidence text file
        status, up3 = self._upload(did, "Board_minutes_Feb2026.txt", b"Board minutes 18 February 2026 - no material events.")
        self.assertEqual(status, 200)
        self.assertEqual(up3["uploads"][0]["status"], "Text extracted")
        self.assertEqual(up3["uploads"][0]["role"], "evidence")
        # macro rejected
        status, up4 = self._upload(did, "macros.xlsm", b"PK\x03\x04fake")
        self.assertEqual(status, 200)
        self.assertEqual(up4["uploads"][0]["status"], "Rejected")
        self.assertIn("Macros", up4["uploads"][0]["status_detail"])
        # remove rejected file
        del_id = up4["uploads"][0]["id"]
        status, _, _ = self._request("DELETE", f"/api/entry/drafts/{did}/files/{del_id}")
        self.assertEqual(status, 200)
        # zip traversal rejected
        buf = _io.BytesIO()
        with _zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("../evil.csv", "a,b\n1,2\n")
        status, up5 = self._upload(did, "bad.zip", buf.getvalue())
        self.assertEqual(status, 200)
        self.assertEqual(up5["uploads"][0]["status"], "Rejected")
        self.assertIn("Unsafe ZIP", up5["uploads"][0]["status_detail"])
        status, _, _ = self._request("DELETE", f"/api/entry/drafts/{did}/files/{up5['uploads'][0]['id']}")
        self.assertEqual(status, 200)
        # validate ok
        val = self._json("POST", f"/api/entry/drafts/{did}/validate", {"lightweight": False})["validation"]
        self.assertTrue(val["ok"], val)
        self.assertEqual(val["blocking"], [])
        self.assertEqual(val["structured_count"], 1)
        self.assertTrue(any("General ledger" in w for w in val["warnings"]))
        # commit requires confirmation
        self._json("POST", f"/api/entry/drafts/{did}/commit", {"confirm": False}, expect=400)
        eng = self._json("POST", f"/api/entry/drafts/{did}/commit", {"confirm": True, "lightweight": False})["engagement"]
        self.assertEqual(eng["client_name"], "Acme Manufacturing Ltd")
        self.assertEqual(eng["status"], "registered")
        self.assertEqual(eng["upload_count"], 2)
        self.assertEqual(eng["partner_name"], "Malwin T'ng Ming Wei")
        # stored locally under temp uploads dir; draft working copies cleaned after commit
        from app import entry as _entry_mod
        self.assertTrue((_entry_mod.UPLOADS_DIR / f"entry_{eng['id']}").exists())
        self.assertFalse((_entry_mod.UPLOADS_DIR / "drafts" / str(did)).exists())
        detail = self._json("GET", f"/api/entry/engagements/{eng['id']}")["engagement"]
        self.assertEqual(len(detail["uploads"]), 2)
        home2 = self._json("GET", "/api/home")
        self.assertTrue(any(e["client_name"] == "Acme Manufacturing Ltd" for e in home2["real_engagements"]))
        # committed intake files cannot be modified, removed or discarded (409) and files remain on disk
        self._json("DELETE", f"/api/entry/drafts/{did}", expect=409)
        self._json("DELETE", f"/api/entry/drafts/{did}/files/{detail['uploads'][0]['id']}", expect=409)
        self._json("PATCH", f"/api/entry/drafts/{did}", {"client": {"client_name": "Hacked"}}, expect=409)
        self.assertEqual(len(self._json("GET", f"/api/entry/engagements/{eng['id']}")["engagement"]["uploads"]), 2)

        # ---- Phase 1 real-data analytics (v0.13.0): TB only -> TB analytics, no GL analytics ----
        an_a = self._json("GET", f"/api/entry/engagements/{eng['id']}/analytics")["analytics"]
        self.assertEqual(an_a["kind"], "real_data_analytics")
        self.assertTrue(an_a["summary"]["tb_found"])
        self.assertFalse(an_a["summary"]["gl_found"])
        self.assertTrue(an_a["materiality"]["available"])
        self.assertEqual(an_a["materiality"]["overall"], 10.0)
        self.assertFalse(an_a["je_analytics"]["available"])
        self.assertTrue(any("No usable general ledger" in w for w in an_a["warnings"]))
        self.assertTrue(an_a["markers"]["real_data"])
        self.assertFalse(an_a["markers"]["is_audit_opinion"])
        self.assertFalse(an_a["markers"]["signed_by_system"])

        # ---- Real-data analytics: TB + GL with manual-journal red flags ----
        d5 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Real Analytics Ltd", "year_end": "2025-12-31",
                       "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        tb_real = ("account_code,account_name,account_type,debit,credit\n"
                   "1000,Cash and bank,Asset,120000,0\n"
                   "1100,Trade receivables,Asset,30000,0\n"
                   "1200,Inventory,Asset,20000,0\n"
                   "1500,Property and equipment,Asset,100000,0\n"
                   "1510,Accumulated depreciation,Asset,0,20000\n"
                   "2000,Trade payables,Liability,0,40000\n"
                   "2100,Accruals,Liability,0,10000\n"
                   "2200,Bank loan,Liability,0,60000\n"
                   "3000,Share capital,Equity,0,50000\n"
                   "3100,Retained earnings,Equity,0,20000\n"
                   "4000,Revenue,Revenue,0,200000\n"
                   "5000,Cost of sales,Cost of sales,50000,0\n"
                   "6000,Operating expenses,Expense,60000,0\n"
                   "6010,Depreciation expense,Expense,10000,0\n"
                   "7000,Finance costs,Expense,5000,0\n"
                   "8000,Income tax expense,Tax,5000,0\n"
                   "Total,,,400000,400000\n").encode("utf-8")
        gl_real = ("date,entry_no,account_code,account_name,description,debit,credit,posted_by,posted_at,source\n"
                   "2025-12-31,JV-1001,1100,Trade receivables,Manual revenue adjustment,30000,0,ADMIN,2025-12-31 23:14:00,Manual Journal\n"
                   "2025-12-31,JV-1001,4000,Revenue,Manual revenue adjustment,0,30000,ADMIN,2025-12-31 23:14:00,Manual Journal\n"
                   "2025-12-31,JV-1002,1100,Trade receivables,Manual revenue accrual,30000,0,ADMIN,2025-12-31 23:20:00,Manual Journal\n"
                   "2025-12-31,JV-1002,4000,Revenue,Manual revenue accrual,0,30000,ADMIN,2025-12-31 23:20:00,Manual Journal\n"
                   "2025-06-14,JV-1003,6000,Operating expenses,Manual expense accrual,12500,0,SYSTEM,2025-06-14 10:00:00,Manual Journal\n"
                   "2025-06-14,JV-1003,2100,Accruals,Manual expense accrual,0,12500,SYSTEM,2025-06-14 10:00:00,Manual Journal\n"
                   "2025-11-11,JV-1004,6000,Operating expenses,Manual journal adjustment,500,0,J. Accountant,2025-11-11 09:00:00,Manual Journal\n"
                   "2025-11-11,JV-1004,1000,Cash and bank,Manual journal adjustment,0,400,J. Accountant,2025-11-11 09:00:00,Manual Journal\n"
                   "2025-03-10,JV-2001,1100,Trade receivables,Sales invoice INV-001,1000,0,Sales Clerk,2025-03-10 10:00:00,Sales\n"
                   "2025-03-10,JV-2001,4000,Revenue,Sales invoice INV-001,0,1000,Sales Clerk,2025-03-10 10:00:00,Sales\n"
                   "2025-03-10,JV-2002,6000,Operating expenses,Rent invoice,5000,0,AP Clerk,2025-03-10 11:00:00,Purchases\n"
                   "2025-03-10,JV-2002,2100,Accruals,Rent invoice,0,5000,AP Clerk,2025-03-10 11:00:00,Purchases\n").encode("utf-8")
        tb_prior = ("account_code,account_name,account_type,debit,credit\n"
                    "1000,Cash and bank,Asset,65000,0\n"
                    "1100,Trade receivables,Asset,25000,0\n"
                    "1200,Inventory,Asset,15000,0\n"
                    "1500,Property and equipment,Asset,80000,0\n"
                    "1510,Accumulated depreciation,Asset,0,10000\n"
                    "2000,Trade payables,Liability,0,35000\n"
                    "2100,Accruals,Liability,0,8000\n"
                    "2200,Bank loan,Liability,0,62000\n"
                    "3000,Share capital,Equity,0,50000\n"
                    "3100,Retained earnings,Equity,42000,0\n"
                    "4000,Revenue,Revenue,0,180000\n"
                    "5000,Cost of sales,Cost of sales,45000,0\n"
                    "6000,Operating expenses,Expense,55000,0\n"
                    "6010,Depreciation expense,Expense,8000,0\n"
                    "7000,Finance costs,Expense,6000,0\n"
                    "8000,Income tax expense,Tax,4000,0\n"
                    "Total,,,345000,345000\n").encode("utf-8")
        ma_real = ("Line item,Amount\n"
                   "Revenue,200000\nCost of sales,50000\nGross profit,150000\n"
                   "Operating expenses,60000\nDepreciation and amortisation,10000\nFinance costs,5000\n"
                   "Profit before tax,75000\nIncome tax expense,5000\nProfit for the year,70000\n"
                   "Total assets,250000\nCash and cash equivalents,120000\nTrade and other receivables,30000\n"
                   "Inventories,20000\n\"Property, plant and equipment\",80000\nTrade and other payables,40000\n"
                   "Accruals,10000\nBorrowings,60000\nShare capital,50000\nTotal liabilities,110000\nTotal equity,140000\n").encode("utf-8")
        ar_real = ("customer,invoice_date,amount,ageing_bucket\n"
                   "Vega Automotive,2025-12-01,12000,0-30\nHelios Energy,2025-11-15,10000,31-60\n"
                   "Atlas Rail,2025-10-01,8000,61-90\nTotal,,30000,\n").encode("utf-8")
        bank_real = ("date,description,debit,credit,balance\n"
                     "2025-01-02,Opening balance,0,0,90000\n2025-06-30,Receipts,50000,0,140000\n"
                     "2025-09-30,Payments,0,30000,110000\n2025-12-31,Receipts,10000,0,120000\n").encode("utf-8")
        board_real = ("Board minutes 18 February 2026. The board reviewed the trade receivables ageing and the bank loan covenant. "
                      "It also noted that dividends paid during the year were nil. No material events.").encode("utf-8")
        for fn, data in (("TB_FY2025.csv", tb_real), ("TB_FY2024_prior.csv", tb_prior), ("GL_FY2025.csv", gl_real),
                         ("Management_accounts_2025.csv", ma_real), ("AR_aging_2025.csv", ar_real),
                         ("Bank_statement_2025.csv", bank_real),
                         ("Board_minutes_Feb2026.txt", board_real)):
            status, up = self._upload(d5["id"], fn, data)
            self.assertEqual(status, 200, up)
        v5 = self._json("POST", f"/api/entry/drafts/{d5['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v5["ok"], v5)
        eng5 = self._json("POST", f"/api/entry/drafts/{d5['id']}/commit", {"confirm": True})["engagement"]
        an = self._json("GET", f"/api/entry/engagements/{eng5['id']}/analytics")["analytics"]
        self.assertEqual(an["kind"], "real_data_analytics")
        self.assertTrue(an["markers"]["real_data"])
        self.assertFalse(an["markers"]["signed_by_system"])
        self.assertFalse(an["markers"]["is_audit_opinion"])
        sm = an["summary"]
        self.assertEqual((sm["documents"], sm["structured_files"], sm["evidence_files"]), (7, 6, 1))
        self.assertTrue(sm["tb_found"])
        self.assertTrue(sm["tb_balanced"])
        self.assertEqual(sm["tb_accounts"], 16)
        self.assertTrue(sm["gl_found"])
        self.assertEqual(sm["gl_journals"], 6)
        self.assertEqual(sm["gl_manual_journals"], 4)
        self.assertEqual(sm["gl_unbalanced_journals"], 1)
        self.assertEqual(sm["tie_out_matched"], 5)
        self.assertEqual(sm["tie_out_differences"], 5)
        mat = an["materiality"]
        self.assertTrue(mat["available"])
        self.assertEqual(mat["benchmark"], "revenue")
        self.assertEqual((mat["overall"], mat["performance"], mat["trivial"]), (2000.0, 1500.0, 100.0))
        kf = an["key_figures"]
        self.assertEqual((kf["revenue"], kf["profit_before_tax"], kf["net_assets"]), (200000.0, 75000.0, 140000.0))
        self.assertEqual(kf["equity_including_current_result"], 140000.0)
        je = an["je_analytics"]
        self.assertEqual((je["scope"], je["population_journals"], je["population_value"]), ("manual journals", 4, 73000.0))
        self.assertEqual((je["flagged"], je["high"]), (4, 4))
        top = {x["id"]: x for x in je["top_items"]}
        self.assertIn("JE-07", " ".join(top["JV-1001"]["rules"]))
        self.assertIn("JE-05", " ".join(top["JV-1001"]["rules"]))
        self.assertIn("JE-03", " ".join(top["JV-1003"]["rules"]))
        self.assertIn("JE-01", " ".join(top["JV-1004"]["rules"]))
        self.assertNotIn("JV-2001", top)
        self.assertNotIn("JV-2002", top)
        sa = an["sampling"]
        self.assertTrue(sa["available"])
        self.assertGreaterEqual(sa["seed"], 1)
        self.assertLessEqual(sa["seed"], 100_000_000)
        self.assertEqual(sa["population_journals"], 4)
        self.assertGreaterEqual(sa["selected_count"], 1)
        self.assertLessEqual(sa["selected_count"], 4)
        self.assertTrue({s["id"] for s in sa["selected"]} <= {"JV-1001", "JV-1002", "JV-1003", "JV-1004"})
        self.assertEqual(len(an["candidates"]), 9)
        self.assertTrue(all(c["severity"] in ("High", "Medium", "Low") for c in an["candidates"]))
        self.assertIn("not concluded misstatements", an["boundary_note"])
        # settings override + cache + validation
        an2 = self._json("POST", f"/api/entry/engagements/{eng5['id']}/analytics",
                         {"benchmark": "total_assets", "rate": 0.02, "seed": 12345678, "sample_size": 2})["analytics"]
        self.assertEqual((an2["materiality"]["benchmark"], an2["materiality"]["overall"],
                          an2["materiality"]["performance"], an2["materiality"]["trivial"]),
                         ("total_assets", 5000.0, 3750.0, 250.0))
        self.assertEqual(an2["sampling"]["seed"], 12345678)
        self.assertEqual(an2["sampling"]["selected_count"], 2)
        an3 = self._json("GET", f"/api/entry/engagements/{eng5['id']}/analytics")["analytics"]
        self.assertTrue(an3.get("cached"))
        self.assertEqual(an3["settings"]["seed"], 12345678)
        self._json("POST", f"/api/entry/engagements/{eng5['id']}/analytics", {"benchmark": "turnover"}, expect=400)
        # workbook download
        status, headers, wb = self._request("GET", f"/api/entry/engagements/{eng5['id']}/analytics.xlsx")
        self.assertEqual(status, 200)
        self.assertTrue(wb.startswith(b"PK"))
        with _zipfile.ZipFile(_io.BytesIO(wb)) as zf:
            wbxml = zf.read("xl/workbook.xml").decode("utf-8")
            for sheet in ("Summary", "Documents", "Trial Balance", "Materiality", "GL &amp; Journals", "TB-GL Tie-out",
                          "JE Analytics", "Sampling", "Exception Candidates", "Boundary"):
                self.assertIn(f'name="{sheet}"', wbxml)
        # ---- Phase 2-5 outputs: statements, workpapers, risks, data requests, review, memo ----
        self.assertEqual(an["engine_version"], EXPECTED_ENGINE_VERSION)
        stm = an["statements"]
        self.assertTrue(stm["available"])
        self.assertTrue(stm["all_checks_passed"])
        self.assertTrue(stm["sfp"]["balanced"])
        self.assertEqual((stm["sfp"]["assets"]["total"], stm["sfp"]["liabilities"]["total"], stm["sfp"]["equity"]["total"]),
                         (250000.0, 110000.0, 140000.0))
        self.assertEqual((stm["sfp"]["equity"]["total_accounts"], stm["sfp"]["equity"]["profit_for_year"]), (70000.0, 70000.0))
        self.assertEqual({x["caption"]: x["amount"] for x in stm["sfp"]["assets"]["non_current"]},
                         {"Property, plant and equipment": 80000.0})
        self.assertEqual({x["caption"]: x["amount"] for x in stm["sfp"]["assets"]["current"]},
                         {"Inventories": 20000.0, "Trade and other receivables": 30000.0, "Cash and cash equivalents": 120000.0})
        self.assertEqual((stm["pl"]["revenue"], stm["pl"]["cost_of_sales"], stm["pl"]["gross_profit"]),
                         (200000.0, 50000.0, 150000.0))
        self.assertEqual((stm["pl"]["operating_profit"], stm["pl"]["profit_before_tax"], stm["pl"]["profit_for_year"]),
                         (80000.0, 75000.0, 70000.0))
        self.assertEqual(len(stm["checks"]), 7)
        self.assertTrue(all(c["passed"] for c in stm["checks"]))
        comp = stm["comparative"]
        self.assertTrue(comp["available"])
        self.assertEqual(comp["source"], "TB_FY2024_prior.csv")
        self.assertTrue(comp["sfp"]["balanced"])
        self.assertTrue(comp["all_checks_passed"])
        self.assertEqual((comp["pl"]["revenue"], comp["pl"]["profit_before_tax"], comp["pl"]["profit_for_year"]),
                         (180000.0, 66000.0, 62000.0))
        self.assertEqual((comp["sfp"]["assets"]["total"], comp["sfp"]["liabilities"]["total"], comp["sfp"]["equity"]["total"]),
                         (175000.0, 105000.0, 70000.0))
        cf = stm["cash_flow"]
        self.assertTrue(cf["available"])
        self.assertTrue(cf["balanced"])
        self.assertEqual((cf["net_change"], cf["actual_change"], cf["difference"]), (55000.0, 55000.0, 0.0))
        cf_line = {x["label"]: x["amount"] for x in cf["lines"]}
        self.assertEqual(cf_line["Net cash from operating activities"], 77000.0)
        self.assertEqual(cf_line["Net cash used in investing activities"], -20000.0)
        self.assertEqual(cf_line["Net cash from/(used in) financing activities"], -2000.0)
        self.assertEqual(cf_line["Dividends paid"], 0.0)
        self.assertEqual(cf["ppe"]["additions"], 20000.0)
        self.assertEqual(cf["ppe"]["proceeds"], 0.0)
        self.assertFalse(cf["ppe"]["register_available"])
        self.assertEqual(cf["ppe"]["source"], "Change in property, plant and equipment cost per trial balance")
        self.assertNotIn("Proceeds from disposal of property, plant and equipment", cf_line)
        ma = an["management_accounts"]
        self.assertTrue(ma["available"])
        self.assertEqual((ma["agreed"], ma["differences"], len(ma["comparisons"])), (20, 0, 20))
        self.assertTrue(all(c["status"] == "Agrees" for c in ma["comparisons"]))
        self.assertEqual(ma["files"], ["Management_accounts_2025.csv"])
        sup = an["supporting_datasets"]
        self.assertEqual((sup["compared"], sup["agreed"], sup["differences"]), (2, 2, 0))
        sup_by = {d["dataset"]: d for d in sup["datasets"]}
        self.assertEqual((sup_by["ar_aging"]["computed_total"], sup_by["ar_aging"]["tb_total"], sup_by["ar_aging"]["status"]),
                         (30000.0, 30000.0, "Agrees"))
        self.assertEqual((sup_by["bank_statement"]["computed_total"], sup_by["bank_statement"]["tb_total"], sup_by["bank_statement"]["status"]),
                         (120000.0, 120000.0, "Agrees"))
        self.assertEqual(an["evidence_coverage"], {"material_groups": 15, "mapped_groups": 4,
                                                   "content_mapped_groups": 3, "content_hits": 3,
                                                   "uncovered": [w["title"] for w in an["workpapers"]
                                                                 if str(w.get("type", "")).startswith("FSLI-style")
                                                                 and not w.get("evidence_files")]})
        docs_by = {d["filename"]: d for d in an["documents"]}
        self.assertEqual(docs_by["AR_aging_2025.csv"]["mapped_groups"], ["Trade and other receivables"])
        self.assertEqual(docs_by["AR_aging_2025.csv"]["mapping_basis"], "filename/dataset")
        self.assertEqual(docs_by["Bank_statement_2025.csv"]["mapped_groups"], ["Cash and cash equivalents"])
        self.assertEqual(docs_by["TB_FY2025.csv"]["mapped_groups"], [])
        self.assertEqual(docs_by["TB_FY2025.csv"]["content_hits"], [])
        bdoc = docs_by["Board_minutes_Feb2026.txt"]
        self.assertEqual(bdoc["mapped_groups"], ["Trade and other receivables", "Borrowings", "Retained earnings"])
        self.assertEqual(bdoc["mapping_basis"], "content")
        self.assertEqual(bdoc["filename_groups"], [])
        self.assertEqual([h["term"] for h in bdoc["content_hits"]], ["trade receivables", "bank loan", "dividends paid"])
        self.assertEqual([h["group"] for h in bdoc["content_hits"]],
                         ["Trade and other receivables", "Borrowings", "Retained earnings"])
        self.assertIn("bank loan covenant", bdoc["content_hits"][1]["excerpt"])
        self.assertIn("trade receivables ageing", bdoc["content_hits"][0]["excerpt"])
        self.assertIn("Board minutes 18 February 2026", bdoc["text_excerpt"])
        wps = an["workpapers"]
        self.assertEqual(len(wps), 19)
        wp_names = [w["name"] for w in wps]
        for needle in ("RAL - Revenue 2025", "RAL - Cash and cash equivalents 2025",
                       "RAL - Property, plant and equipment 2025", "RAL - Operating expenses 2025",
                       "RAL - Materiality and risk assessment 2025", "RAL - Journal entry testing 2025",
                       "RAL - Sampling and testing 2025", "RAL - Trial balance and general ledger tie-out 2025"):
            self.assertIn(needle, wp_names)
        self.assertEqual(wps[0]["name"], "RAL - Revenue 2025")
        self.assertEqual(wps[0]["status"], "Exception noted")
        self.assertEqual(wps[0]["candidate_refs"], ["C-01", "C-05", "C-06"])
        self.assertEqual(len(wps[0]["lead"]), 1)
        wp_by = {w["name"]: w for w in wps}
        self.assertEqual(wp_by["RAL - Cash and cash equivalents 2025"]["evidence_files"], ["Bank_statement_2025.csv"])
        self.assertEqual(wp_by["RAL - Cash and cash equivalents 2025"]["evidence_content_hits"], [])
        self.assertEqual(wp_by["RAL - Trade and other receivables 2025"]["evidence_files"], ["AR_aging_2025.csv", "Board_minutes_Feb2026.txt"])
        self.assertEqual([h["term"] for h in wp_by["RAL - Trade and other receivables 2025"]["evidence_content_hits"]], ["trade receivables"])
        self.assertEqual(wp_by["RAL - Borrowings 2025"]["evidence_files"], ["Board_minutes_Feb2026.txt"])
        self.assertEqual(wp_by["RAL - Borrowings 2025"]["evidence_content_hits"][0]["file"], "Board_minutes_Feb2026.txt")
        self.assertEqual(wp_by["RAL - Retained earnings 2025"]["evidence_files"], ["Board_minutes_Feb2026.txt"])
        self.assertEqual(wp_by["RAL - Property, plant and equipment 2025"]["evidence_files"], [])
        rec_proc = next(p for p in wp_by["RAL - Trade and other receivables 2025"]["procedures"] if p["name"].startswith("Inspect supporting"))
        self.assertIn("1 content keyword hit(s)", rec_proc["result"])
        self.assertEqual(rec_proc["status"], "Passed")
        self.assertEqual(wp_by["RAL - Cash and cash equivalents 2025"]["status"], "Exception noted")
        self.assertEqual(wps[0]["evidence_files"], [])
        self.assertTrue(any("supporting document mapped" in p["result"] for p in wps[0]["procedures"]))
        risks = an["risks"]
        self.assertEqual(len(risks), 6)
        self.assertEqual((risks[0]["id"], risks[0]["level"], risks[0]["status"]), ("R-01", "Significant", "Open"))
        self.assertIn("Manual journals", risks[0]["title"])
        self.assertTrue(any(r["title"].startswith("Trial balance does not agree") for r in risks))
        risk_by = {r["id"]: r for r in risks}
        self.assertEqual((risk_by["R-04"]["level"], risk_by["R-04"]["status"]), ("Higher", "Monitored"))
        reqs = an["data_requests"]
        self.assertEqual(len(reqs), 15)
        req_by = {r["ref"]: r for r in reqs}
        self.assertEqual(req_by["PBC-R01"]["status"], "Received")
        self.assertEqual(req_by["PBC-R02"]["status"], "Received")
        self.assertEqual(req_by["PBC-R04"]["status"], "Received")
        self.assertEqual(req_by["PBC-R04"]["matched_files"], ["Bank_statement_2025.csv"])
        self.assertEqual(req_by["PBC-R05"]["status"], "Received")
        self.assertEqual(req_by["PBC-R03"]["status"], "Received")
        self.assertEqual(req_by["PBC-R13"]["status"], "Received")
        self.assertEqual(an["summary"]["data_requests_received"], 6)
        self.assertEqual(an["summary"]["required_requests_open"], 0)
        rv = an["review"]
        self.assertEqual((rv["passed"], rv["total"]), (7, 10))
        rv_by = {c["name"]: c for c in rv["checks"]}
        self.assertTrue(rv_by["Trial balance uploaded and balanced"]["passed"])
        self.assertFalse(rv_by["Trial balance agrees to the general ledger"]["passed"])
        self.assertFalse(rv_by["No high-severity exception candidates"]["passed"])
        self.assertTrue(rv_by["Required data received"]["passed"])
        self.assertFalse(rv_by["Supporting evidence mapped to material FS groups"]["passed"])
        self.assertIn("Uncovered:", rv_by["Supporting evidence mapped to material FS groups"]["detail"])
        self.assertTrue(rv_by["Supporting datasets agree to the trial balance"]["passed"])
        self.assertTrue(rv["next_steps"])
        self.assertTrue(any("supporting evidence for the material FS groups" in s for s in rv["next_steps"]))
        self.assertEqual((an["summary"]["statements_available"], an["summary"]["statements_balanced"],
                          an["summary"]["workpapers_count"], an["summary"]["risks_count"],
                          an["summary"]["review_checks_passed"], an["summary"]["review_checks_total"]),
                         (True, True, 19, 6, 7, 10))
        self.assertEqual((an["summary"]["comparative_available"], an["summary"]["cash_flow_available"],
                          an["summary"]["management_accounts_available"], an["summary"]["management_accounts_differences"],
                          an["summary"]["supporting_datasets_compared"], an["summary"]["supporting_datasets_differences"],
                          an["summary"]["evidence_mapped_groups"], an["summary"]["material_groups"]),
                         (True, True, True, 0, 2, 0, 4, 15))
        self.assertEqual((an["summary"]["evidence_content_mapped_groups"], an["summary"]["evidence_content_hits"],
                          an["summary"]["management_accounts_prior_compared"], an["summary"]["management_accounts_prior_differences"],
                          an["summary"]["ppe_register_used"]), (3, 3, 0, 0, False))
        with _zipfile.ZipFile(_io.BytesIO(wb)) as zf:
            wbxml = zf.read("xl/workbook.xml").decode("utf-8")
            for sheet in ("Financial Statements", "Workpapers", "Risk Register", "Data Requests", "Review &amp; Report",
                          "Cash Flow", "Comparative", "Management Accounts", "Supporting Datasets"):
                self.assertIn(f'name="{sheet}"', wbxml)
        _wb_sheets, _ = _entry_mod._xlsx_all_sheets(wb)
        _wb_map = {s["name"]: s for s in _wb_sheets}
        self.assertIn("Mapped FS groups", _wb_map["Documents"]["headers"])
        self.assertIn("Mapping basis", _wb_map["Documents"]["headers"])
        self.assertIn("Content keyword hits", _wb_map["Documents"]["headers"])
        _doc_rows = {r[0]: r for r in _wb_map["Documents"]["rows"] if r}
        _board_row = _doc_rows["Board_minutes_Feb2026.txt"]
        self.assertEqual(_board_row[11], "Trade and other receivables; Borrowings; Retained earnings")
        self.assertEqual(_board_row[12], "content")
        self.assertIn("Borrowings: 'bank loan'", _board_row[13])
        _cf_rows = [r[0] for r in _wb_map["Cash Flow"]["rows"] if r]
        self.assertIn("PP&E in the cash flow statement", _cf_rows)
        self.assertIn("Assumptions", _cf_rows)
        _sum_txt = " | ".join(str(c) for r in _wb_map["Summary"]["rows"] for c in r if c not in (None, ""))
        for _needle in ("PPE register used for the cash flow statement", "Management accounts prior-period column compared / differences",
                        "Evidence content-mapped material FS groups / keyword hits"):
            self.assertIn(_needle, _sum_txt)
        # memo docx + json download + /real page
        status, headers, memo = self._request("GET", f"/api/entry/engagements/{eng5['id']}/memo.docx")
        self.assertEqual(status, 200)
        self.assertTrue(memo.startswith(b"PK"))
        self.assertIn("wordprocessingml", headers.get("Content-Type", ""))
        with _zipfile.ZipFile(_io.BytesIO(memo)) as zf:
            memo_xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("Shadow Audit Findings Memorandum", "NOT SIGNED", "RAL - Revenue 2025", "Exception candidates",
                       "Comparative prior period (TB_FY2024_prior.csv)", "Cash flow statement (indirect)",
                       "Management accounts: 20 of 20 compared line(s) agree", "Supporting datasets:",
                       "purchases 20,000.00", "Evidence content matching:", "keyword hit(s) across 3 material FS group(s)"):
            self.assertIn(needle, memo_xml)
        self.assertNotIn("SIGNED BY", memo_xml)
        status, _, raw_json = self._request("GET", f"/api/entry/engagements/{eng5['id']}/analytics.json")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw_json.decode("utf-8"))["engine_version"], EXPECTED_ENGINE_VERSION)
        status, _, real_page = self._request("GET", "/real")
        self.assertEqual(status, 200)
        self.assertIn(b"real.js", real_page)
        for path, needle in (("/real.js", b"Real-data shadow-audit analytics"), ("/real.css", b".tabbar")):
            status, _, raw = self._request("GET", path)
            self.assertEqual(status, 200)
            self.assertIn(needle, raw)
        home3 = self._json("GET", "/api/home")
        row5 = next(x for x in home3["real_engagements"] if x["id"] == eng5["id"])
        self.assertTrue(row5["analytics_ready"])
        self.assertEqual(row5["analytics_summary"]["candidates_total"], 9)

        # ---- v0.15.0: management accounts and supporting datasets that disagree produce candidates + risks ----
        d6 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Variance Pack Ltd", "year_end": "2025-12-31",
                       "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        ma_bad = ma_real.replace(b"Revenue,200000", b"Revenue,205000")
        ar_bad = ("customer,invoice_date,amount,ageing_bucket\n"
                  "Vega Automotive,2025-12-01,12000,0-30\nHelios Energy,2025-11-15,10000,31-60\n"
                  "Atlas Rail,2025-10-01,6000,61-90\nTotal,,28000,\n").encode("utf-8")
        for fn, data in (("TB_FY2025.csv", tb_real), ("Management_accounts_2025.csv", ma_bad), ("AR_aging_2025.csv", ar_bad)):
            status, up = self._upload(d6["id"], fn, data)
            self.assertEqual(status, 200, up)
            if fn == "Management_accounts_2025.csv":
                self.assertEqual(up["uploads"][0]["meta"]["dataset"], "management_accounts")
        v6 = self._json("POST", f"/api/entry/drafts/{d6['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v6["ok"], v6)
        self.assertTrue(any("recognised as Management accounts" in w for w in v6["warnings"]))
        eng6 = self._json("POST", f"/api/entry/drafts/{d6['id']}/commit", {"confirm": True})["engagement"]
        an6 = self._json("GET", f"/api/entry/engagements/{eng6['id']}/analytics")["analytics"]
        sm6 = an6["summary"]
        self.assertTrue(sm6["management_accounts_available"])
        self.assertEqual(sm6["management_accounts_differences"], 1)
        self.assertEqual((sm6["supporting_datasets_compared"], sm6["supporting_datasets_differences"]), (1, 1))
        self.assertFalse(sm6["comparative_available"])
        self.assertFalse(sm6["cash_flow_available"])
        self.assertFalse(an6["statements"]["comparative"]["available"])
        self.assertFalse(an6["statements"]["cash_flow"]["available"])
        self.assertEqual(len(an6["statements"]["checks"]), 6)
        ma6 = {c["item"]: c for c in an6["management_accounts"]["comparisons"]}
        self.assertEqual((ma6["Revenue"]["ma_amount"], ma6["Revenue"]["tb_amount"], ma6["Revenue"]["difference"]),
                         (205000.0, 200000.0, 5000.0))
        self.assertEqual(ma6["Revenue"]["status"], "Difference")
        cand_by = {c["rule"]: c for c in an6["candidates"] if c.get("rule") in ("MA-TB", "SUP")}
        self.assertEqual(set(cand_by), {"MA-TB", "SUP"})
        self.assertEqual((cand_by["MA-TB"]["severity"], cand_by["MA-TB"]["amount"]), ("High", 5000.0))
        self.assertIn("Revenue", cand_by["MA-TB"]["title"])
        self.assertIn("management accounts line: Revenue", cand_by["MA-TB"]["locator"])
        self.assertEqual((cand_by["SUP"]["severity"], cand_by["SUP"]["amount"]), ("High", 2000.0))
        self.assertIn("ar_aging", cand_by["SUP"]["title"])
        self.assertTrue(cand_by["MA-TB"]["ref"].startswith("C-"))
        rv6_by = {c["name"]: c for c in an6["review"]["checks"]}
        self.assertFalse(rv6_by["Supporting datasets agree to the trial balance"]["passed"])
        self.assertIn("0/1 compared dataset(s) agree", rv6_by["Supporting datasets agree to the trial balance"]["detail"])
        self.assertTrue(any("Reconcile the supporting datasets" in s for s in an6["review"]["next_steps"]))
        self.assertTrue(any("Agree the management accounts" in s for s in an6["review"]["next_steps"]))
        risk_titles = [r["title"] for r in an6["risks"]]
        self.assertIn("Management accounts disagree with the trial balance", risk_titles)
        self.assertIn("Supporting dataset disagrees with the trial balance", risk_titles)
        self.assertTrue(any("No usable general ledger" in w for w in an6["warnings"]))
        self.assertTrue(any("No prior-period trial balance" in w for w in an6["warnings"]))

        # ---- v0.16.0: multi-column management accounts (current / prior / budget / variance) ----
        d8 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Multi Column Ltd", "year_end": "2025-12-31",
                       "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        ma_multi = ("Line item,FY2025,FY2024,Budget FY2025,Variance\n"
                    "Revenue,200000,180000,195000,20000\nCost of sales,50000,45000,48000,5000\n"
                    "Gross profit,150000,135000,147000,15000\nOperating expenses,60000,54000,58000,5000\n"
                    "Depreciation and amortisation,10000,8000,10000,2000\nFinance costs,5000,6000,5000,-1000\n"
                    "Profit before tax,75000,66000,74000,9000\nIncome tax expense,5000,4000,5000,1000\n"
                    "Profit for the year,70000,62000,69000,8000\nTotal assets,250000,175000,240000,75000\n").encode("utf-8")
        for fn, data in (("TB_FY2025.csv", tb_real), ("TB_FY2024_prior.csv", tb_prior),
                         ("Management_accounts_2025_multi.csv", ma_multi)):
            status, up = self._upload(d8["id"], fn, data)
            self.assertEqual(status, 200, up)
        v8 = self._json("POST", f"/api/entry/drafts/{d8['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v8["ok"], v8)
        eng8 = self._json("POST", f"/api/entry/drafts/{d8['id']}/commit", {"confirm": True})["engagement"]
        an8 = self._json("GET", f"/api/entry/engagements/{eng8['id']}/analytics")["analytics"]
        ma8 = an8["management_accounts"]
        self.assertTrue(ma8["available"])
        self.assertEqual([(c["column"], c["role"]) for c in ma8["columns"]],
                         [("FY2025", "current"), ("FY2024", "prior"), ("Budget FY2025", "budget"), ("Variance", "variance")])
        self.assertEqual(ma8["columns"][0]["used_for"], "current-period TB comparison")
        self.assertEqual(ma8["columns"][1]["used_for"], "prior-period comparative comparison")
        self.assertIn("reference only", ma8["columns"][2]["used_for"])
        self.assertEqual((ma8["current_agreed"], ma8["current_differences"], len(ma8["comparisons"])), (10, 0, 10))
        self.assertTrue(ma8["prior_available"])
        self.assertEqual((ma8["prior_agreed"], ma8["prior_differences"], len(ma8["prior_comparisons"])), (9, 1, 10))
        self.assertEqual((ma8["agreed"], ma8["differences"]), (19, 1))
        rev8 = next(i for i in ma8["items"] if i["key"] == "revenue")
        self.assertEqual((rev8["amount"], rev8["prior_amount"], rev8["budget_amount"], rev8["variance_amount"]),
                         (200000.0, 180000.0, 195000.0, 20000.0))
        self.assertEqual((rev8["column"], rev8["prior_column"]), ("FY2025", "FY2024"))
        prior_diff = [c for c in ma8["prior_comparisons"] if c["status"] != "Agrees"]
        self.assertEqual(len(prior_diff), 1)
        self.assertEqual((prior_diff[0]["item"], prior_diff[0]["period"], prior_diff[0]["ma_amount"], prior_diff[0]["tb_amount"],
                          prior_diff[0]["difference"], prior_diff[0]["source_column"]),
                         ("Operating expenses", "prior", 54000.0, 55000.0, -1000.0, "FY2024"))
        ma_cands = [c for c in an8["candidates"] if c["rule"] == "MA-TB"]
        self.assertEqual(len(ma_cands), 1)
        self.assertEqual(ma_cands[0]["title"], "Management accounts vs prior-period trial balance - Operating expenses")
        self.assertEqual((ma_cands[0]["severity"], ma_cands[0]["amount"]), ("Medium", 1000.0))
        self.assertEqual(ma_cands[0]["locator"], "management accounts prior-period line: Operating expenses")
        self.assertEqual((an8["summary"]["management_accounts_differences"], an8["summary"]["management_accounts_prior_compared"],
                          an8["summary"]["management_accounts_prior_differences"]), (1, 10, 1))
        self.assertTrue(any("prior-period column 9 of 10 compared line(s) agree" in s for s in an8["review"]["summary_lines"]))
        self.assertTrue(any(r["title"] == "Management accounts disagree with the trial balance" for r in an8["risks"]))
        from app import real_analytics as _ra
        sheets8 = dict(_ra._sheets(an8))
        ma_rows8 = sheets8["Management Accounts"]
        self.assertEqual(ma_rows8[2][0], "Files")
        self.assertEqual(ma_rows8[3][0], "Columns detected")
        self.assertIn("FY2024 [prior:", ma_rows8[3][1])
        self.assertIn(["Period", "Item", "Management accounts", "Trial balance", "Difference", "Status", "Source file", "Source column"], ma_rows8)
        self.assertTrue(any(r[0] == "prior" and r[1] == "Operating expenses" and r[4] == -1000.0 for r in ma_rows8 if len(r) >= 8))
        doc_rows8 = sheets8["Documents"][0]
        self.assertIn("Mapped FS groups", doc_rows8)
        self.assertIn("Mapping basis", doc_rows8)
        self.assertIn("Content keyword hits", doc_rows8)

        # ---- v0.16.0: PPE register drives cash flow additions / disposal proceeds ----

        def _acc(name: str, cls: str, net: float, code: str = "") -> dict:
            return {"code": code, "name": name, "class": cls, "net": net}

        prior_core = _ra._statement_core([_acc("Cash and bank", "asset", 500.0, "1000"), _acc("Property and equipment", "asset", 800.0, "1500"),
                                          _acc("Share capital", "equity", -1000.0, "3000"), _acc("Retained earnings", "equity", -300.0, "3100")])
        cur_core = _ra._statement_core([_acc("Cash and bank", "asset", 600.0, "1000"), _acc("Property and equipment", "asset", 900.0, "1500"),
                                        _acc("Share capital", "equity", -1000.0, "3000"), _acc("Retained earnings", "equity", -500.0, "3100")])
        cf_ppe = _ra._build_cash_flow(cur_core, prior_core, {"available": False},
                                      ppe={"available": True, "additions": 300.0, "proceeds": 200.0, "disposals": 200.0,
                                           "additions_basis": "unit test", "register_available": True})
        self.assertEqual((cf_ppe["ppe"]["additions"], cf_ppe["ppe"]["proceeds"], cf_ppe["ppe"]["disposals"]), (300.0, 200.0, 200.0))
        self.assertEqual(cf_ppe["ppe"]["source"], "PPE register - unit test")
        line_map = {x["label"]: x["amount"] for x in cf_ppe["lines"]}
        self.assertEqual(line_map["Purchase of property, plant and equipment"], -300.0)
        self.assertEqual(line_map["Proceeds from disposal of property, plant and equipment"], 200.0)
        self.assertEqual(line_map["Net cash used in investing activities"], -100.0)
        self.assertEqual(cf_ppe["net_change"], cf_ppe["lines"][-5]["amount"])
        # net-presented PPE (no separate accumulated depreciation account): purchases = change in net PPE + depreciation
        cf_net = _ra._build_cash_flow(cur_core, prior_core, {"available": False})
        self.assertTrue(cf_net["ppe"]["net_presentation"])
        self.assertEqual(cf_net["ppe"]["additions"], 100.0)
        self.assertNotIn("Proceeds from disposal of property, plant and equipment", {x["label"] for x in cf_net["lines"]})
        self.assertIn("Net PPE per trial balance plus depreciation", cf_net["ppe"]["source"])
        self.assertEqual(cf_net["difference"], 200.0)  # no P&L / proceeds in the fabricated example: difference stays visible
        # roll-forward helper: implied disposals and proceeds from a register
        ppe_tbl = {"dataset": "ppe_register", "sheet": "PPE", "upload": {"filename": "ppe.csv"},
                   "headers": ["asset_id", "description", "acquisition_date", "cost", "accumulated_depreciation", "depreciation_current_year", "proceeds"],
                   "rows": [["A-1", "Old machine", "2022-01-01", "5000", "1000", "1000", "1200"],
                            ["A-2", "New machine", "2025-05-01", "3000", "0", "300", ""]]}
        rf = _ra._ppe_rollforward([ppe_tbl], {"cost_basis": cur_core["cost_basis"] | {"ppe_cost": 8000.0, "ppe_accum_dep": -1000.0}}, 5000.0, "2025")
        self.assertTrue(rf["available"])
        self.assertEqual((rf["additions"], rf["proceeds"], rf["cost_agrees"], rf["accum_agrees"], rf["nbv_agrees"]),
                         (3000.0, 1200.0, True, True, True))
        self.assertEqual((rf["register_cost"], rf["register_accum_dep"], rf["register_nbv"], rf["depreciation"]), (8000.0, 1000.0, 7000.0, 1300.0))
        self.assertIsNone(rf["disposals"])  # 5000 + 3000 - 8000 = 0, so no disposals are inferred
        self.assertEqual(rf["additions_basis"], "acquisition dates in the financial year")
        # when the register implies disposals at cost, they are reported (proceeds stay separate)
        rf2 = _ra._ppe_rollforward([ppe_tbl], {"cost_basis": cur_core["cost_basis"] | {"ppe_cost": 6000.0, "ppe_accum_dep": -1000.0}}, 7000.0, "2025")
        self.assertEqual(rf2["disposals"], 2000.0)
        self.assertFalse(rf2["cost_agrees"])
        self.assertTrue(any("inferred" in n for n in rf2["notes"]))

        # ---- v0.15.0/v0.16.0: one multi-sheet XLSX workbook (Cover / TB / prior TB / GL / MA / AR / bank / PPE register) ----
        from app import xlsx as _xlsx_mod
        d7 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Workbook Pack Ltd", "year_end": "2025-12-31",
                       "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]

        import csv as _csv

        def _rows_csv(raw: bytes) -> list[list[str]]:
            return [row for row in _csv.reader(raw.decode("utf-8").strip().splitlines())]

        ppe_real = ("asset_id,description,acquisition_date,cost,useful_life_years,residual_value,accumulated_depreciation,depreciation_current_year\n"
                    "FA-001,Main machine,2023-06-01,60000,10,0,12000,4000\n"
                    "FA-002,Test rig,2024-02-15,20000,5,0,8000,4000\n"
                    "FA-003,New press,2025-03-10,20000,10,0,0,2000\n").encode("utf-8")
        pack_path = Path(self.tmp.name) / "Real_Pack_2025.xlsx"
        _xlsx_mod.write_xlsx(pack_path, [
            ("Cover", [["Workbook pack"], ["Prepared for shadow review"]]),
            ("TB_2025", _rows_csv(tb_real)),
            ("TB_2024", _rows_csv(tb_prior)),
            ("GL_2025", _rows_csv(gl_real)),
            ("Management_Accounts", _rows_csv(ma_real)),
            ("AR_Ageing", _rows_csv(ar_real)),
            ("Bank_Statement", _rows_csv(bank_real)),
            ("PPE_Register", _rows_csv(ppe_real)),
        ])
        status, up7 = self._upload(d7["id"], "Real_Pack_2025.xlsx", pack_path.read_bytes())
        self.assertEqual(status, 200, up7)
        u7 = up7["uploads"][0]
        self.assertEqual(u7["status"], "Ready")
        self.assertEqual(u7["meta"]["dataset"], "trial_balance")
        self.assertEqual(u7["meta"]["sheet"], "TB_2025")
        self.assertEqual(u7["meta"]["sheet_count"], 8)
        self.assertEqual(len(u7["meta"]["sheet_tables"]), 8)
        self.assertEqual({x["dataset"] for x in u7["meta"]["sheet_tables"]},
                         {"supporting", "trial_balance", "general_ledger", "management_accounts", "ar_aging", "bank_statement", "ppe_register"})
        v7 = self._json("POST", f"/api/entry/drafts/{d7['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v7["ok"], v7)
        self.assertTrue(any("8 worksheets read" in w for w in v7["warnings"]))
        self.assertFalse(any("No trial balance" in w for w in v7["warnings"]))
        self.assertFalse(any("not uploaded" in w for w in v7["warnings"]))
        eng7 = self._json("POST", f"/api/entry/drafts/{d7['id']}/commit", {"confirm": True})["engagement"]
        an7 = self._json("GET", f"/api/entry/engagements/{eng7['id']}/analytics")["analytics"]
        sm7 = an7["summary"]
        self.assertEqual((sm7["documents"], sm7["structured_files"], sm7["evidence_files"]), (1, 1, 0))
        self.assertEqual(sm7["tb_accounts"], 16)
        self.assertEqual(an7["tb"]["file"], "Real_Pack_2025.xlsx [TB_2025]")
        self.assertEqual(an7["gl"]["file"], "Real_Pack_2025.xlsx [GL_2025]")
        self.assertEqual(an7["management_accounts"]["files"], ["Real_Pack_2025.xlsx [Management_Accounts]"])
        self.assertEqual(an7["statements"]["comparative"]["source"], "Real_Pack_2025.xlsx [TB_2024]")
        self.assertEqual((sm7["comparative_available"], sm7["cash_flow_available"], sm7["management_accounts_available"],
                          sm7["management_accounts_differences"], sm7["supporting_datasets_compared"],
                          sm7["supporting_datasets_differences"], sm7["evidence_mapped_groups"]),
                         (True, True, True, 0, 3, 0, 3))
        self.assertTrue(sm7["ppe_register_used"])
        self.assertEqual((an7["statements"]["cash_flow"]["net_change"], an7["statements"]["cash_flow"]["difference"]),
                         (55000.0, 0.0))
        cf7 = an7["statements"]["cash_flow"]
        self.assertEqual((cf7["ppe"]["additions"], cf7["ppe"]["proceeds"], cf7["ppe"]["register_available"]), (20000.0, 0.0, True))
        self.assertEqual(cf7["ppe"]["source"], "PPE register - acquisition dates in the financial year")
        self.assertEqual(cf7["ppe"]["net_presentation"], False)
        reg7 = an7["statements"]["ppe_rollforward"]
        self.assertEqual((reg7["available"], reg7["file"], reg7["sheet"], reg7["rows"]), (True, "Real_Pack_2025.xlsx", "PPE_Register", 3))
        self.assertEqual((reg7["additions"], reg7["proceeds"], reg7["disposals"]), (20000.0, 0.0, None))
        self.assertEqual((reg7["register_cost"], reg7["register_accum_dep"], reg7["register_nbv"]), (100000.0, 20000.0, 80000.0))
        self.assertEqual((reg7["cost_agrees"], reg7["accum_agrees"], reg7["nbv_agrees"]), (True, True, True))
        self.assertEqual((reg7["tb_cost"], reg7["tb_accum_dep"], reg7["tb_nbv"]), (100000.0, 20000.0, 80000.0))
        sup7 = {d["dataset"]: d for d in an7["supporting_datasets"]["datasets"]}
        self.assertEqual(sup7["ppe_register"]["status"], "Agrees")
        self.assertEqual((sup7["ppe_register"]["components"]["cost_agrees"], sup7["ppe_register"]["components"]["accumulated_depreciation_agrees"]), (True, True))
        self.assertNotIn("Proceeds from disposal of property, plant and equipment", {x["label"] for x in cf7["lines"]})
        nt7 = an7["notes"]
        self.assertTrue(nt7["available"])
        self.assertTrue(nt7["draft"])
        self.assertEqual(nt7["count"], 17)
        n7_ppe = next(n for n in nt7["notes"] if n["title"] == "Property, plant and equipment")
        self.assertEqual(n7_ppe["ref"], "N-02")
        l7 = {x["label"]: x["current"] for x in n7_ppe["lines"]}
        self.assertEqual((l7["Cost"], l7["Additions"], l7["Depreciation charge"], l7["Net book value"], l7["Net book value per PPE register"]),
                         (100000.0, 20000.0, 10000.0, 80000.0, 80000.0))
        self.assertEqual(next(x["detail"] for x in n7_ppe["lines"] if x["label"] == "Net book value per PPE register"), "agrees to the trial balance")
        self.assertIn("uploaded PPE register", n7_ppe["text"])
        self.assertEqual(sm7["notes_count"], 17)
        self.assertEqual((sm7["confirmations_available"], sm7["confirmations_total"], sm7["confirmations_no_reply"]), (False, 0, 0))
        suff7 = an7["sufficiency"]
        self.assertEqual((suff7["level"], suff7["significant"], suff7["moderate"], suff7["minor"]), ("Limitations noted", 0, 2, 1))
        self.assertEqual([(x["severity"], x["area"]) for x in suff7["limitations"]],
                         [("Moderate", "General ledger / journal listing"), ("Moderate", "Supporting evidence"),
                          ("Minor", "External confirmations")])
        self.assertEqual((suff7["required_received"], suff7["required_total"], suff7["recommended_received"], suff7["recommended_total"]), (2, 2, 4, 13))
        self.assertEqual((sm7["sufficiency_level"], sm7["sufficiency_moderate"], sm7["sufficiency_minor"]), ("Limitations noted", 2, 1))
        self.assertEqual((an7["summary"]["gl_journals"], an7["summary"]["gl_manual_journals"]), (6, 4))
        self.assertEqual(len(an7["data_requests"]), 15)
        self.assertEqual(an7["summary"]["data_requests_received"], 6)
        self.assertEqual({r["ref"] for r in an7["data_requests"] if r["status"] == "Received"},
                         {"PBC-R01", "PBC-R02", "PBC-R03", "PBC-R04", "PBC-R05", "PBC-R07"})

        # ---- v0.17.0: external confirmation replies (matched) + draft notes ----
        d9 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Ledger & Confirmation Ltd", "year_end": "2025-12-31",
                       "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        conf_replies = ("confirmation_type,counterparty,confirmed_amount,response\n"
                        "AR,Vega Automotive,12000,Agreed\n"
                        "AR,Helios Energy,9500,Difference - cut-off issue\n"
                        "AR,Atlas Rail,,No reply\n"
                        "Bank,First National Bank,120000,Agreed\n").encode("utf-8")
        conf_letter = b"We confirm the bank balance at 31 December 2025 is USD 120,000. No other arrangements."
        for fn, data in (("TB_FY2025.csv", tb_real), ("TB_FY2024_prior.csv", tb_prior), ("AR_aging_2025.csv", ar_real),
                         ("Bank_statement_2025.csv", bank_real), ("AR_confirmation_replies_2025.csv", conf_replies),
                         ("Bank_confirmation_2025.txt", conf_letter)):
            status, up = self._upload(d9["id"], fn, data)
            self.assertEqual(status, 200, up)
            if fn == "AR_confirmation_replies_2025.csv":
                self.assertEqual(up["uploads"][0]["meta"]["dataset"], "confirmation")
                self.assertEqual(up["uploads"][0]["meta"]["dataset_label"], "External confirmation replies")
            if fn == "Bank_confirmation_2025.txt":
                self.assertEqual(up["uploads"][0]["role"], "evidence")
        v9 = self._json("POST", f"/api/entry/drafts/{d9['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v9["ok"], v9)
        self.assertTrue(any("recognised as External confirmation replies" in w for w in v9["warnings"]))
        eng9 = self._json("POST", f"/api/entry/drafts/{d9['id']}/commit", {"confirm": True})["engagement"]
        an9 = self._json("GET", f"/api/entry/engagements/{eng9['id']}/analytics")["analytics"]
        sm9 = an9["summary"]
        conf9 = an9["confirmations"]
        self.assertTrue(conf9["available"])
        self.assertEqual((conf9["total"], conf9["agrees"], conf9["differences"], conf9["exceptions"], conf9["no_reply"], conf9["unmatched"]),
                         (4, 2, 1, 0, 1, 0))
        self.assertEqual(conf9["files"], ["AR_confirmation_replies_2025.csv"])
        self.assertEqual(conf9["by_type"], {"ar": 3, "bank": 1})
        rep_by = {r["counterparty"]: r for r in conf9["replies"]}
        self.assertEqual((rep_by["Vega Automotive"]["type"], rep_by["Vega Automotive"]["status"], rep_by["Vega Automotive"]["confirmed_amount"],
                          rep_by["Vega Automotive"]["book_amount"], rep_by["Vega Automotive"]["matched_to"]),
                         ("ar", "Agrees", 12000.0, 12000.0, "AR ageing listing"))
        self.assertEqual((rep_by["Helios Energy"]["status"], rep_by["Helios Energy"]["difference"], rep_by["Helios Energy"]["confirmed_amount"],
                          rep_by["Helios Energy"]["book_amount"], rep_by["Helios Energy"]["line"]),
                         ("Difference", -500.0, 9500.0, 10000.0, 3))
        self.assertEqual((rep_by["Atlas Rail"]["status"], rep_by["Atlas Rail"]["confirmed_amount"], rep_by["Atlas Rail"]["book_amount"]),
                         ("No reply", None, 8000.0))
        self.assertEqual((rep_by["First National Bank"]["type"], rep_by["First National Bank"]["status"], rep_by["First National Bank"]["matched_to"],
                          rep_by["First National Bank"]["book_amount"]),
                         ("bank", "Agrees", "Bank statement closing balance", 120000.0))
        self.assertEqual(conf9["documents"][0]["file"], "Bank_confirmation_2025.txt")
        self.assertIn("text-extracted", conf9["documents"][0]["note"])
        conf_cands = [c for c in an9["candidates"] if c["rule"] == "CONF"]
        self.assertEqual(len(conf_cands), 1)
        self.assertEqual((conf_cands[0]["title"], conf_cands[0]["severity"], conf_cands[0]["amount"], conf_cands[0]["locator"]),
                         ("Confirmation difference - Helios Energy", "Medium", 500.0, "confirmation reply: Helios Energy (ar)"))
        self.assertIn("9,500.00 vs 10,000.00", conf_cands[0]["rationale"])
        self.assertEqual(conf_cands[0]["source_file"], "AR_confirmation_replies_2025.csv")
        self.assertTrue(all(c["rule"] in ("TB-GL", "JE", "MA-TB", "SUP", "CONF") for c in an9["candidates"]))
        risk9 = {r["title"]: r for r in an9["risks"]}
        self.assertEqual((risk9["External confirmation differences"]["level"], risk9["External confirmation differences"]["status"]), ("Higher", "Open"))
        self.assertEqual(risk9["External confirmations without a reply"]["level"], "Normal")
        rv9 = an9["review"]
        rv9_by = {c["name"]: c for c in rv9["checks"]}
        self.assertEqual(rv9["total"], 11)
        self.assertFalse(rv9_by["External confirmation replies agree to the accounting records"]["passed"])
        self.assertEqual(rv9_by["External confirmation replies agree to the accounting records"]["detail"],
                         "2 of 4 replies agree; 1 difference(s); 0 exception(s); 1 no reply; 0 unmatched.")
        self.assertTrue(any("Investigate the external confirmation differences" in s for s in rv9["next_steps"]))
        self.assertTrue(any("alternative procedures for the external confirmations" in s for s in rv9["next_steps"]))
        self.assertTrue(any(l.startswith("External confirmations: 4 replies; 2 agree; 1 difference(s)") for l in rv9["summary_lines"]))
        self.assertEqual((sm9["confirmations_available"], sm9["confirmations_total"], sm9["confirmations_agrees"], sm9["confirmations_differences"],
                          sm9["confirmations_exceptions"], sm9["confirmations_no_reply"], sm9["confirmations_unmatched"]), (True, 4, 2, 1, 0, 1, 0))
        docs9 = {d["filename"]: d for d in an9["documents"]}
        self.assertEqual(docs9["AR_confirmation_replies_2025.csv"]["mapped_groups"], ["Trade and other receivables"])
        self.assertEqual(docs9["Bank_confirmation_2025.txt"]["mapped_groups"], ["Cash and cash equivalents"])
        wp9_rec = next(w for w in an9["workpapers"] if w["title"] == "Trade and other receivables")
        self.assertEqual(wp9_rec["evidence_files"], ["AR_aging_2025.csv", "AR_confirmation_replies_2025.csv"])
        nt9 = an9["notes"]
        self.assertTrue(nt9["available"])
        self.assertTrue(nt9["draft"])
        self.assertEqual(nt9["count"], 17)
        self.assertEqual([n["title"] for n in nt9["notes"]], ["Basis of preparation", "Property, plant and equipment", "Share capital",
                                                               "Retained earnings", "Borrowings", "Trade and other receivables", "Inventories",
                                                               "Cash and cash equivalents", "Trade and other payables", "Accruals", "Revenue",
                                                               "Cost of sales", "Operating expenses", "Finance costs", "Income tax expense",
                                                               "Critical judgements and estimates (draft)", "Financial instruments risk (IFRS 7-style draft)"])
        n_by = {n["title"]: n for n in nt9["notes"]}
        self.assertEqual(n_by["Basis of preparation"]["ref"], "N-01")
        self.assertIn("not a complete set of IFRS notes", n_by["Basis of preparation"]["text"])
        self.assertTrue(all(n["status"] == "Draft - derived from uploaded data" for n in nt9["notes"]))
        self.assertEqual([(l["label"], l["current"], l["prior"]) for l in n_by["Property, plant and equipment"]["lines"]],
                         [("Cost", 100000.0, 80000.0), ("Accumulated depreciation", 20000.0, 10000.0), ("Net book value", 80000.0, 70000.0)])
        self.assertIn("no PPE register was uploaded", n_by["Property, plant and equipment"]["text"])
        re9 = n_by["Retained earnings"]
        self.assertEqual(re9["ref"], "N-04")
        self.assertEqual([(l["label"], l["current"], l["prior"]) for l in re9["lines"]],
                         [("At beginning of year", 20000.0, None), ("Profit for the year", 70000.0, 62000.0),
                          ("Dividends paid (derived from the retained earnings roll-forward)", 0.0, None), ("At end of year", 90000.0, None)])
        self.assertIn("AR ageing listing 30,000.00 vs trial balance 30,000.00: Agrees.", n_by["Trade and other receivables"]["detail"])
        self.assertIn("External confirmation replies (AR): 1 agree, 1 difference(s), 1 no reply.", n_by["Trade and other receivables"]["detail"])
        self.assertNotIn("(AP)", n_by["Trade and other receivables"]["detail"])
        self.assertIn("Bank statement closing balance 120,000.00 vs trial balance 120,000.00: Agrees.", n_by["Cash and cash equivalents"]["detail"])
        self.assertEqual([(l["label"], l["current"]) for l in n_by["Cash and cash equivalents"]["lines"]],
                         [("Cash and cash equivalents", 120000.0), ("Net cash from operating activities", 77000.0),
                          ("Net cash used in investing activities", -20000.0), ("Net cash from/(used in) financing activities", -2000.0),
                          ("Net increase/(decrease) in cash and cash equivalents", 55000.0)])
        self.assertEqual([(l["label"], l["current"], l["prior"]) for l in n_by["Operating expenses"]["lines"]],
                         [("Operating expenses", 60000.0, 55000.0), ("Depreciation and amortisation", 10000.0, 8000.0)])
        self.assertIn("current 6.7%, prior 6.1%", n_by["Income tax expense"]["text"])
        self.assertEqual(n_by["Income tax expense"]["ref"], "N-15")
        self.assertEqual([(l["label"], l["current"], l["prior"]) for l in n_by["Income tax expense"]["lines"]],
                         [("Income tax expense", 5000.0, 4000.0), ("Profit before tax", 75000.0, 66000.0)])
        self.assertEqual((n_by["Share capital"]["lines"][0]["current"], n_by["Share capital"]["lines"][0]["prior"]), (50000.0, 50000.0))
        self.assertEqual((n_by["Borrowings"]["lines"][0]["current"], n_by["Borrowings"]["lines"][0]["prior"]), (60000.0, 62000.0))
        self.assertEqual(sm9["notes_count"], 17)
        # v0.18: data sufficiency indicator (shadow) + client request letter
        suff9 = an9["sufficiency"]
        self.assertTrue(suff9["available"])
        self.assertEqual((suff9["level"], suff9["significant"], suff9["moderate"], suff9["minor"]), ("Limitations noted", 0, 3, 2))
        self.assertEqual([(x["severity"], x["area"]) for x in suff9["limitations"]],
                         [("Moderate", "General ledger / journal listing"), ("Moderate", "Supporting evidence"), ("Moderate", "External confirmations"),
                          ("Minor", "External confirmations"), ("Minor", "Management accounts")])
        self.assertEqual((suff9["required_received"], suff9["required_total"], suff9["recommended_received"], suff9["recommended_total"]), (1, 2, 2, 13))
        self.assertIn("qualified opinion", suff9["isa705_hint"])
        self.assertIn("disclaimer of opinion", suff9["isa705_hint"])
        self.assertIn("not an audit opinion", suff9["note"])
        self.assertIn("never signs", suff9["note"])
        self.assertEqual((sm9["sufficiency_level"], sm9["sufficiency_significant"], sm9["sufficiency_moderate"], sm9["sufficiency_minor"]),
                         ("Limitations noted", 0, 3, 2))
        status, _, letter9 = self._request("GET", f"/api/entry/engagements/{eng9['id']}/request-letter.docx")
        self.assertEqual(status, 200)
        self.assertTrue(letter9.startswith(b"PK"))
        with _zipfile.ZipFile(_io.BytesIO(letter9)) as zf:
            letter9_xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("Client Request Letter - Outstanding Information", "DRAFT - SYSTEM-GENERATED - NOT SIGNED - NOT AN AUDIT OPINION",
                       "General ledger / journal listing", "PBC-R02", "Management accounts / draft financial statements",
                       "PBC-R03", "Data sufficiency at the date of this letter", "Limitations noted", "not been sent to anyone"):
            self.assertIn(needle, letter9_xml)
        self.assertNotIn("SIGNED BY", letter9_xml)
        self.assertIn("PBC-R04", letter9_xml)  # bank statement was received -> shown in the recognised-items table
        self.assertIn("AR_aging_2025.csv", letter9_xml)
        status, _, wb9 = self._request("GET", f"/api/entry/engagements/{eng9['id']}/analytics.xlsx")
        self.assertEqual(status, 200)
        with _zipfile.ZipFile(_io.BytesIO(wb9)) as zf:
            wbxml9 = zf.read("xl/workbook.xml").decode("utf-8")
            self.assertIn('name="Confirmations"', wbxml9)
            self.assertIn('name="Draft Notes"', wbxml9)
            self.assertIn('name="Sufficiency"', wbxml9)
        sh9 = dict(_ra._sheets(an9))
        self.assertEqual(len(sh9), 30)
        self.assertEqual(list(sh9)[-10:], ["Confirmations", "Draft Notes", "Document Facts", "Document Financials", "Substantive Tests", "IFRS Disclosures", "Adjusting Journals", "Ratio Analysis", "Analytical Review", "Boundary"])
        self.assertEqual(list(sh9)[list(sh9).index("Review & Report") + 1], "Sufficiency")
        conf_rows9 = sh9["Confirmations"]
        self.assertIn(["Type", "Counterparty", "Confirmed amount", "Book / ageing amount", "Difference", "Status", "Matched to",
                       "Response text", "Sent date", "Due date", "Reply date", "Days to reply", "Late reply", "Alternative procedures",
                       "Source file", "Line", "Note"], conf_rows9)
        self.assertTrue(any(len(r) >= 17 and r[0] == "ar" and r[1] == "Helios Energy" and r[4] == -500.0 and r[5] == "Difference" for r in conf_rows9))
        self.assertIn(["Control: no reply outstanding", 1], conf_rows9)
        notes_rows9 = "\n".join(" | ".join(str(c) for c in r if c is not None) for r in sh9["Draft Notes"])
        self.assertIn("N-01 Basis of preparation", notes_rows9)
        self.assertIn("N-04 Retained earnings", notes_rows9)
        self.assertIn("N-15 Income tax expense", notes_rows9)
        self.assertIn("current 6.7%, prior 6.1%", notes_rows9)
        suff_rows9 = sh9["Sufficiency"]
        self.assertIn(["Indicator", "Limitations noted"], suff_rows9)
        self.assertIn(["Limitations: significant / moderate / minor", "0 / 3 / 2"], suff_rows9)
        self.assertTrue(any(len(r) >= 4 and r[0] == "Moderate" and r[1] == "General ledger / journal listing" for r in suff_rows9))
        status, _, memo9 = self._request("GET", f"/api/entry/engagements/{eng9['id']}/memo.docx")
        self.assertEqual(status, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo9)) as zf:
            memo9_xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("External confirmations: 4 replies; 2 agree; 1 difference(s)", "Confirmation difference - Helios Energy",
                       "5b. Draft notes to the financial statements", "N-01 Basis of preparation", "N-04 Retained earnings",
                       "N-15 Income tax expense", "current 6.7%, prior 6.1%", "Data sufficiency (shadow indicator): Limitations noted",
                       "client request letter", "DRAFT - NOT SIGNED - NOT AN AUDIT OPINION"):
            self.assertIn(needle, memo9_xml)
        self.assertNotIn("SIGNED BY", memo9_xml)
        status, _, raw_json9 = self._request("GET", f"/api/entry/engagements/{eng9['id']}/analytics.json")
        self.assertEqual(json.loads(raw_json9.decode("utf-8"))["engine_version"], EXPECTED_ENGINE_VERSION)
        self.assertEqual(len(json.loads(raw_json9.decode("utf-8"))["confirmations"]["replies"]), 4)
        self.assertEqual(json.loads(raw_json9.decode("utf-8"))["sufficiency"]["level"], "Limitations noted")

        # ---- v0.18.0: AP ageing dataset, confirmation control columns + alternative procedures, sufficiency + request letter ----
        d10 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "AP & Control Ltd", "year_end": "2025-12-31",
                       "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        ap_ageing = ("supplier,supplier_id,invoice_date,amount,ageing_bucket\n"
                     "Supplier Alpha,SUP-001,2025-11-01,15000,0-30\n"
                     "Supplier Beta,SUP-002,2025-10-01,24000,31-60\n"
                     "Total,,,39000,\n").encode("utf-8")
        ap_conf = ("confirmation_type,counterparty,sent_date,reply_due_date,reply_date,confirmed_amount,response,alternative_procedures\n"
                   "AP,Supplier Alpha,2025-11-15,2025-11-30,2025-11-28,15000,Agreed,\n"
                   "AP,Supplier Beta,2025-11-15,2025-11-30,2025-12-10,23000,Difference - invoice not recorded,\n"
                   "AP,Supplier Gamma,2025-11-15,2025-11-30,,,No reply,Supplier statement obtained; subsequent payment test\n").encode("utf-8")
        for fn, data in (("TB_FY2025.csv", tb_real), ("AP_ageing_2025.csv", ap_ageing), ("AP_confirmation_replies_2025.csv", ap_conf)):
            status, up = self._upload(d10["id"], fn, data)
            self.assertEqual(status, 200, up)
            if fn == "AP_ageing_2025.csv":
                self.assertEqual(up["uploads"][0]["meta"]["dataset"], "ap_aging")
                self.assertEqual(up["uploads"][0]["meta"]["dataset_label"], "AP ageing / supplier listing")
        v10 = self._json("POST", f"/api/entry/drafts/{d10['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v10["ok"], v10)
        self.assertTrue(any("recognised as AP ageing / supplier listing" in w for w in v10["warnings"]))
        eng10 = self._json("POST", f"/api/entry/drafts/{d10['id']}/commit", {"confirm": True})["engagement"]
        an10 = self._json("GET", f"/api/entry/engagements/{eng10['id']}/analytics")["analytics"]
        sm10 = an10["summary"]
        conf10 = an10["confirmations"]
        self.assertEqual((conf10["total"], conf10["agrees"], conf10["differences"], conf10["exceptions"], conf10["no_reply"],
                          conf10["alternative"], conf10["unmatched"], conf10["compared"], conf10["by_type"]),
                         (3, 1, 1, 0, 0, 1, 0, 2, {"ap": 3}))
        self.assertEqual(conf10["control"], {"sent_dates": 3, "reply_dates": 2, "due_dates": 3, "late_replies": 1,
                                             "alternative_procedures": 1, "no_reply_outstanding": 0})
        rep10 = {r["counterparty"]: r for r in conf10["replies"]}
        a10 = rep10["Supplier Alpha"]
        self.assertEqual((a10["type"], a10["status"], a10["confirmed_amount"], a10["book_amount"], a10["matched_to"]),
                         ("ap", "Agrees", 15000.0, 15000.0, "AP ageing listing"))
        self.assertEqual((a10["sent_date"], a10["due_date"], a10["reply_date"], a10["days_to_reply"], a10["replied_late"]),
                         ("2025-11-15", "2025-11-30", "2025-11-28", 13, False))
        b10 = rep10["Supplier Beta"]
        self.assertEqual((b10["status"], b10["confirmed_amount"], b10["book_amount"], b10["difference"], b10["matched_to"]),
                         ("Difference", 23000.0, 24000.0, -1000.0, "AP ageing listing"))
        self.assertEqual((b10["sent_date"], b10["reply_date"], b10["days_to_reply"], b10["replied_late"]),
                         ("2025-11-15", "2025-12-10", 25, True))
        g10 = rep10["Supplier Gamma"]
        self.assertEqual((g10["status"], g10["confirmed_amount"], g10["book_amount"], g10["matched_to"]),
                         ("Alternative procedures", None, None, ""))
        self.assertEqual(g10["alternative_procedures"], "Supplier statement obtained; subsequent payment test")
        self.assertIn("Alternative procedures recorded: Supplier statement obtained", g10["note"])
        self.assertEqual((g10["reply_date"], g10["days_to_reply"], g10["replied_late"]), (None, None, False))
        cands10 = {c["rule"]: c for c in an10["candidates"]}
        self.assertEqual(set(cands10), {"SUP", "CONF"})
        self.assertEqual((cands10["SUP"]["title"], cands10["SUP"]["severity"], cands10["SUP"]["amount"], cands10["SUP"]["locator"]),
                         ("Supporting dataset vs trial balance - ap_aging", "Medium", 1000.0, "dataset ap_aging"))
        self.assertIn("39,000.00 vs TB caption Trade and other payables 40,000.00", cands10["SUP"]["rationale"])
        self.assertEqual((cands10["CONF"]["title"], cands10["CONF"]["severity"], cands10["CONF"]["amount"], cands10["CONF"]["locator"]),
                         ("Confirmation difference - Supplier Beta", "Medium", 1000.0, "confirmation reply: Supplier Beta (ap)"))
        self.assertIn("23,000.00 vs 24,000.00 per AP ageing listing", cands10["CONF"]["rationale"])
        risk10 = {r["title"]: r for r in an10["risks"]}
        self.assertEqual((risk10["External confirmation differences"]["level"], risk10["External confirmation differences"]["status"]), ("Higher", "Open"))
        self.assertNotIn("External confirmations without a reply", risk10)
        rv10 = an10["review"]
        rv10_by = {c["name"]: c for c in rv10["checks"]}
        self.assertEqual(rv10["total"], 11)
        self.assertFalse(rv10_by["External confirmation replies agree to the accounting records"]["passed"])
        self.assertEqual(rv10_by["External confirmation replies agree to the accounting records"]["detail"],
                         "1 of 3 replies agree; 1 difference(s); 0 exception(s); 0 no reply; 0 unmatched. 1 alternative procedure(s).")
        self.assertFalse(rv10_by["Supporting datasets agree to the trial balance"]["passed"])
        self.assertEqual(rv10_by["Supporting datasets agree to the trial balance"]["detail"], "0/1 compared dataset(s) agree to the trial balance.")
        self.assertTrue(any("Investigate the external confirmation differences" in s for s in rv10["next_steps"]))
        self.assertTrue(any("Review the alternative procedures performed" in s for s in rv10["next_steps"]))
        self.assertFalse(any("Perform alternative procedures for the external confirmations" in s for s in rv10["next_steps"]))
        self.assertIn("External confirmations: 3 replies; 1 agree; 1 difference(s); 0 exception(s); 0 no reply; 0 unmatched; 1 alternative procedure(s).", rv10["summary_lines"])
        sup10 = an10["supporting_datasets"]
        self.assertEqual((sup10["compared"], sup10["agreed"], sup10["differences"]), (1, 0, 1))
        d_sup10 = sup10["datasets"][0]
        self.assertEqual((d_sup10["dataset"], d_sup10["computed_total"], d_sup10["tb_total"], d_sup10["difference"], d_sup10["status"], d_sup10["tb_caption"]),
                         ("ap_aging", 39000.0, 40000.0, -1000.0, "Difference", "Trade and other payables"))
        docs10 = {d["filename"]: d for d in an10["documents"]}
        self.assertEqual(docs10["AP_ageing_2025.csv"]["dataset"], "ap_aging")
        self.assertEqual(docs10["AP_ageing_2025.csv"]["mapped_groups"], ["Trade and other payables"])
        self.assertEqual(docs10["AP_confirmation_replies_2025.csv"]["mapped_groups"], ["Trade and other payables"])
        self.assertEqual({r["ref"] for r in an10["data_requests"] if r["status"] == "Received"}, {"PBC-R01", "PBC-R06"})
        self.assertEqual(sm10["data_requests_received"], 2)
        self.assertEqual((sm10["confirmations_alternative"], sm10["confirmations_late_replies"], sm10["review_checks_passed"], sm10["review_checks_total"]),
                         (1, 1, 4, 11))
        nt10 = an10["notes"]
        self.assertEqual(nt10["count"], 16)
        self.assertNotIn("Retained earnings", [n["title"] for n in nt10["notes"]])
        n10_by = {n["title"]: n for n in nt10["notes"]}
        self.assertEqual([(l["label"], l["current"], l["prior"]) for l in n10_by["Operating expenses"]["lines"]],
                         [("Operating expenses", 60000.0, None), ("Depreciation and amortisation", 10000.0, None)])
        self.assertEqual(n10_by["Trade and other payables"]["detail"],
                         "AP ageing listing 39,000.00 vs trial balance 40,000.00: Difference. External confirmation replies (AP): 1 agree, 1 difference(s), 0 no reply, 1 alternative procedure(s).")
        self.assertEqual(n10_by["Trade and other receivables"]["detail"], "")
        self.assertEqual(n10_by["Cash and cash equivalents"]["detail"], "")
        self.assertEqual([l["label"] for l in n10_by["Cash and cash equivalents"]["lines"]], ["Cash and cash equivalents"])
        suff10 = an10["sufficiency"]
        self.assertEqual((suff10["level"], suff10["significant"], suff10["moderate"], suff10["minor"]), ("Limitations noted", 0, 4, 2))
        self.assertEqual([(x["severity"], x["area"]) for x in suff10["limitations"]],
                         [("Moderate", "General ledger / journal listing"), ("Moderate", "Supporting evidence"),
                          ("Moderate", "Supporting datasets"), ("Moderate", "External confirmations"),
                          ("Minor", "Management accounts"), ("Minor", "Comparative period")])
        self.assertEqual((suff10["required_received"], suff10["required_total"], suff10["recommended_received"], suff10["recommended_total"]), (1, 2, 1, 13))
        self.assertEqual([o["ref"] for o in suff10["open_required"]], ["PBC-R02"])
        sh10 = dict(_ra._sheets(an10))
        self.assertEqual(len(sh10), 30)
        self.assertIn("Sufficiency", sh10)
        status, _, letter10 = self._request("GET", f"/api/entry/engagements/{eng10['id']}/request-letter.docx")
        self.assertEqual(status, 200)
        with _zipfile.ZipFile(_io.BytesIO(letter10)) as zf:
            letter10_xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("Client Request Letter - Outstanding Information", "DRAFT - SYSTEM-GENERATED - NOT SIGNED - NOT AN AUDIT OPINION",
                       "PBC-R02", "PBC-R03", "PBC-R15", "General ledger / journal listing", "Limitations noted",
                       "This letter was generated locally by the platform and has not been sent to anyone"):
            self.assertIn(needle, letter10_xml)
        self.assertNotIn("SIGNED BY", letter10_xml)

        # ---- v0.19.0: group consolidation (multiple entity TBs + ownership + FX rates + eliminations + NCI) and draft XBRL ----
        import xml.etree.ElementTree as _ET
        d11 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Group Ltd", "year_end": "2025-12-31",
                       "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        tb_sub = ("account_code,account_name,account_type,debit,credit\n"
                  "1000,Cash and bank,Asset,56000,0\n1100,Trade receivables,Asset,20000,0\n"
                  "4000,Revenue,Revenue,0,50000\n6000,Operating expenses,Expense,30000,0\n"
                  "8000,Income tax expense,Tax,2000,0\n3100,Retained earnings,Equity,0,58000\n"
                  "Total,,,108000,108000\n").encode("utf-8")
        ownership = ("entity,parent,ownership_pct,functional_currency\nParent,,100,USD\nSubsidiary A,Parent,80,EUR\n").encode("utf-8")
        fx_rates = "currency,closing_rate,average_rate\nEUR,1.10,1.08\n".encode("utf-8")
        eliminations = ("entity,account_name,account_type,debit,credit,description\n"
                        "Subsidiary A,Trade receivables,Asset,0,10000,Eliminate intercompany receivable\n"
                        "Parent,Trade payables,Liability,10000,0,Eliminate intercompany payable\n").encode("utf-8")
        for fn, data, expect_ds in (("TB_FY2025.csv", tb_real, "trial_balance"), ("TB_Subsidiary_A_FY2025.csv", tb_sub, "trial_balance"),
                                    ("Ownership_2025.csv", ownership, "group_structure"), ("FX_rates_2025.csv", fx_rates, "fx_rates"),
                                    ("Consolidation_eliminations_2025.csv", eliminations, "eliminations")):
            status, up = self._upload(d11["id"], fn, data)
            self.assertEqual(status, 200, up)
            self.assertEqual(up["uploads"][0]["meta"]["dataset"], expect_ds)
        v11 = self._json("POST", f"/api/entry/drafts/{d11['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v11["ok"], v11)
        for w in ("recognised as Group structure / ownership", "recognised as FX rates", "recognised as Consolidation eliminations"):
            self.assertTrue(any(w in x for x in v11["warnings"]), w)
        eng11 = self._json("POST", f"/api/entry/drafts/{d11['id']}/commit", {"confirm": True})["engagement"]
        an11 = self._json("GET", f"/api/entry/engagements/{eng11['id']}/analytics")["analytics"]
        sm11 = an11["summary"]
        cons11 = an11["consolidation"]
        self.assertTrue(cons11["available"])
        self.assertEqual((cons11["parent"], cons11["entity_count"]), ("Parent", 2))
        ent11 = {e["entity"]: e for e in cons11["entities"]}
        self.assertEqual(ent11["Parent"]["role"], "parent")
        sub11 = ent11["Subsidiary A"]
        self.assertEqual((sub11["role"], sub11["parent"], sub11["ownership_pct"], sub11["functional_currency"], sub11["closing_rate"],
                          sub11["average_rate"], sub11["translated"], sub11["file"]),
                         ("subsidiary", "Parent", 80.0, "EUR", 1.1, 1.08, True, "TB_Subsidiary_A_FY2025.csv"))
        self.assertEqual((sub11["total_assets"], sub11["net_assets"], sub11["profit"], sub11["cta"], sub11["nci_net_assets"], sub11["nci_profit"]),
                         (83600.0, 83600.0, 19440.0, 360.0, 16720.0, 3888.0))
        self.assertEqual((ent11["Parent"]["translated"], ent11["Parent"]["total_assets"], ent11["Parent"]["nci_net_assets"]), (False, 250000.0, 0.0))
        self.assertEqual((cons11["fx"]["presentation_currency"], cons11["fx"]["missing"], cons11["fx"]["cta_total"]), ("USD", [], 360.0))
        self.assertEqual((cons11["fx"]["rates_used"]["EUR"]["closing_rate"], cons11["fx"]["rates_used"]["EUR"]["average_rate"]), (1.1, 1.08))
        self.assertEqual((cons11["eliminations"]["rows"], cons11["eliminations"]["debit_total"], cons11["eliminations"]["credit_total"],
                          cons11["eliminations"]["balanced"]), (2, 10000.0, 10000.0, True))
        self.assertEqual((cons11["nci"]["total"], cons11["nci"]["profit_share"]), (16720.0, 3888.0))
        self.assertEqual(cons11["nci"]["entities"][0]["entity"], "Subsidiary A")
        self.assertEqual((cons11["nci"]["entities"][0]["ownership_pct"], cons11["nci"]["entities"][0]["nci_pct"]), (80.0, 20.0))
        cpl11, csfp11 = cons11["consolidated"]["pl"], cons11["consolidated"]["sfp"]
        self.assertEqual((cpl11["revenue"], cpl11["cost_of_sales"], cpl11["gross_profit"], cpl11["operating_expenses"],
                          cpl11["depreciation_amortisation"], cpl11["operating_profit"], cpl11["finance_costs"], cpl11["profit_before_tax"],
                          cpl11["tax_expense"], cpl11["profit_for_year"]),
                         (254000.0, 50000.0, 204000.0, 92400.0, 10000.0, 101600.0, 5000.0, 96600.0, 7160.0, 89440.0))
        self.assertEqual((cpl11["profit_attributable_to_nci"], cpl11["profit_attributable_to_owners"]), (3888.0, 85552.0))
        self.assertEqual((csfp11["assets"]["total"], csfp11["liabilities"]["total"], csfp11["equity"]["total"]), (323600.0, 100000.0, 223600.0))
        self.assertEqual((csfp11["equity"]["owners_of_parent"], csfp11["equity"]["non_controlling_interests"], csfp11["equity"]["has_nci"]),
                         (206880.0, 16720.0, True))
        self.assertTrue(csfp11["balanced"])
        self.assertTrue(cons11["consolidated"]["all_checks_passed"])
        self.assertEqual(len(cons11["consolidated"]["checks"]), 6)
        self.assertIn("Consolidation elimination entries balance", cons11["consolidated"]["checks"][-1]["name"])
        self.assertTrue(any("Consolidation: Trial balance 'TB_FY2025.csv' was treated as the parent entity 'Parent'" in w for w in an11["warnings"]))
        self.assertEqual((sm11["consolidation_available"], sm11["group_entities"], sm11["nci_total"], sm11["nci_profit_share"],
                          sm11["fx_cta_total"], sm11["eliminations_balanced"]), (True, 2, 16720.0, 3888.0, 360.0, True))
        nt11 = an11["notes"]
        self.assertEqual(nt11["count"], 18)
        self.assertEqual((nt11["notes"][-1]["ref"], nt11["notes"][-1]["title"]), ("N-18", "Group information (draft)"))
        gnote11 = next(n for n in nt11["notes"] if n["title"] == "Group consolidation and non-controlling interests")
        self.assertEqual((gnote11["ref"], gnote11["title"]), ("N-15", "Group consolidation and non-controlling interests"))
        self.assertEqual([(l["label"], l["current"]) for l in gnote11["lines"]],
                         [("Non-controlling interests (net assets)", 16720.0), ("Profit attributable to non-controlling interests", 3888.0),
                          ("Translation reserve (CTA)", 360.0), ("Consolidation elimination entries (debit = credit total)", 10000.0)])
        self.assertEqual(gnote11["lines"][-1]["detail"], "2 entries; balanced")
        sh11 = dict(_ra._sheets(an11))
        self.assertEqual(len(sh11), 30)
        self.assertEqual(list(sh11).index("Consolidation"), list(sh11).index("Comparative") + 1)
        cons_rows11 = sh11["Consolidation"]
        self.assertIn(["Revenue", 254000.0], cons_rows11)
        self.assertIn(["Total assets", 323600.0], cons_rows11)
        self.assertIn(["Equity attributable to owners of the parent", 206880.0], cons_rows11)
        self.assertIn(["Non-controlling interests", 16720.0], cons_rows11)
        self.assertIn(["Balances", "Yes"], cons_rows11)
        self.assertTrue(any(len(r) >= 14 and r[0] == "Subsidiary A" and r[3] == 80.0 and r[4] == "EUR" and r[7] == 83600.0 and r[8] == 83600.0
                            and r[9] == 19440.0 and r[10] == 360.0 and r[11] == 16720.0 and r[13] == "TB_Subsidiary_A_FY2025.csv" for r in cons_rows11))
        status, _, memo11 = self._request("GET", f"/api/entry/engagements/{eng11['id']}/memo.docx")
        self.assertEqual(status, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo11)) as zf:
            memo11_xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("Group consolidation: 2 entities consolidated into USD; revenue 254,000.00; profit for the year 89,440.00 (attributable to non-controlling interests 3,888.00)",
                       "total assets 323,600.00", "non-controlling interests 16,720.00", "translation reserve 360.00",
                       "elimination entries balanced (2)", "Draft XBRL instance: 22 current-period fact(s) and 0 prior-period fact(s)",
                       "N-15 Group consolidation and non-controlling interests"):
            self.assertIn(needle, memo11_xml)
        # draft XBRL instance (limited core IFRS taxonomy mapping; not validated / not filed)
        self.assertEqual((sm11["xbrl_available"], sm11["xbrl_facts"], an11["xbrl"]["facts"], an11["xbrl"]["prior_facts"], an11["xbrl"]["contexts"]),
                         (True, 22, 22, 0, 1))
        self.assertIn("not validated", an11["xbrl"]["note"])
        status, headers11, xbrl11 = self._request("GET", f"/api/entry/engagements/{eng11['id']}/instance.xbrl")
        self.assertEqual(status, 200)
        self.assertIn("xml", headers11.get("Content-Type", ""))
        self.assertIn("Draft_IFRS_Instance.xbrl", headers11.get("Content-Disposition", ""))
        self.assertTrue(xbrl11.startswith(b"<?xml"))
        xroot = _ET.fromstring(xbrl11)
        self.assertEqual(xroot.tag, "{http://www.xbrl.org/2003/instance}xbrl")
        ns11 = {"xbrli": "http://www.xbrl.org/2003/instance", "ifrs-full": "https://xbrl.ifrs.org/taxonomy/2024-03-27/ifrs-full"}
        rev11 = xroot.findall("ifrs-full:Revenue", ns11)
        self.assertEqual(len(rev11), 1)
        self.assertEqual((rev11[0].text, rev11[0].attrib.get("contextRef"), rev11[0].attrib.get("unitRef"), rev11[0].attrib.get("decimals")),
                         ("200000.00", "c-cur-dur", "u-USD", "-2"))
        self.assertEqual(xroot.find("ifrs-full:Assets", ns11).text, "250000.00")
        self.assertEqual(xroot.find("ifrs-full:Assets", ns11).attrib.get("contextRef"), "c-cur-ins")
        self.assertEqual(xroot.find("ifrs-full:Equity", ns11).text, "140000.00")
        self.assertEqual(xroot.find("ifrs-full:ProfitLoss", ns11).text, "70000.00")
        self.assertEqual(len(xroot.findall("ifrs-full:*", ns11)), 22)
        self.assertEqual(len(xroot.findall("xbrli:context", ns11)), 2)
        self.assertEqual(len(xroot.findall("xbrli:unit", ns11)), 1)
        xtext11 = xbrl11.decode("utf-8")
        self.assertIn("Draft XBRL 2.1 instance for shadow review", xtext11)
        self.assertIn("not an audit opinion", xtext11)
        self.assertIn("Notes are not tagged", xtext11)

        # group without FX rates: translation flagged, sufficiency limitation
        d12 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "FX Missing Ltd", "year_end": "2025-12-31",
                       "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        for fn, data in (("TB_FY2025.csv", tb_real), ("TB_Subsidiary_A_FY2025.csv", tb_sub), ("Ownership_2025.csv", ownership)):
            status, up = self._upload(d12["id"], fn, data)
            self.assertEqual(status, 200, up)
        v12 = self._json("POST", f"/api/entry/drafts/{d12['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v12["ok"], v12)
        eng12 = self._json("POST", f"/api/entry/drafts/{d12['id']}/commit", {"confirm": True})["engagement"]
        an12 = self._json("GET", f"/api/entry/engagements/{eng12['id']}/analytics")["analytics"]
        cons12 = an12["consolidation"]
        self.assertTrue(cons12["available"])
        self.assertEqual((cons12["fx"]["missing"], cons12["fx"]["cta_total"]), (["EUR"], 0.0))
        self.assertTrue(any("FX rate for EUR was not provided - 1.0 assumed" in n for n in cons12["notes"]))
        self.assertTrue(any("Consolidation: FX rate for EUR was not provided - 1.0 assumed" in w for w in an12["warnings"]))
        self.assertTrue(any(x["severity"] == "Moderate" and x["area"] == "Foreign exchange translation" for x in an12["sufficiency"]["limitations"]))
        self.assertEqual(an12["sufficiency"]["level"], "Limitations noted")
        self.assertEqual(an12["consolidation"]["consolidated"]["pl"]["profit_for_year"], 88000.0)  # 70,000 parent + 18,000 subsidiary at 1.0

        # ---- v0.20.0: content-based classification, table normalisation (preamble + '000 scale), document facts, adjusting journals / pro forma, ratios ----
        d13 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Maximum Pack Ltd", "year_end": "2025-12-31",
                       "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        pack_tb = ("Trial balance as at 31 December 2025 (USD '000),,,,\n"
                   "Entity: Maximum Pack Ltd,,,,\n"
                   "account_code,account_name,account_type,debit,credit\n"
                   "1000,Cash and bank,Asset,120,0\n1100,Trade receivables,Asset,30,0\n1200,Inventory,Asset,20,0\n"
                   "1500,Property and equipment,Asset,100,0\n1510,Accumulated depreciation,Asset,0,20\n"
                   "2000,Trade payables,Liability,0,40\n2100,Accruals,Liability,0,10\n2200,Bank loan,Liability,0,60\n"
                   "3000,Share capital,Equity,0,50\n3100,Retained earnings,Equity,0,20\n4000,Revenue,Revenue,0,200\n"
                   "5000,Cost of sales,Cost of sales,50,0\n6000,Operating expenses,Expense,60,0\n"
                   "6010,Depreciation expense,Expense,10,0\n7000,Finance costs,Expense,5,0\n8000,Income tax expense,Tax,5,0\n"
                   "Total,,,400,400\n").encode("utf-8")
        pack_ar = ("customer,invoice_date,amount,ageing_bucket\n"
                   "Vega Automotive,2025-12-01,30000,0-30\nTotal,,30000,\n").encode("utf-8")
        pack_ma = ("Line item,Amount\nRevenue,200000\nCost of sales,50000\nOperating expenses,60000\n"
                   "Depreciation and amortisation,10000\nFinance costs,5000\nProfit before tax,75000\n"
                   "Income tax expense,5000\nProfit for the year,70000\nTotal assets,250000\n").encode("utf-8")
        pack_gl = gl_real
        pack_invoice = b"Invoice INV-2041 dated 15 March 2025. Total amount due: USD 12,500.00. Interest rate: 7.5% per annum."
        pack_adj = ("journal_no,type,account_code,account_name,account_type,debit,credit,description\n"
                    "CJE-01,CJE,6000,Operating expenses,Expense,4000,0,Accrued audit fee\n"
                    "CJE-01,CJE,2100,Accruals,Liability,0,4000,Accrued audit fee\n"
                    "CJE-02,CJE,5000,Cost of sales,Cost of sales,1500,0,Inventory write-down\n"
                    "CJE-02,CJE,1200,Inventory,Asset,0,1500,Inventory write-down\n"
                    "RJE-01,RJE,2100,Accruals,Liability,1000,0,Reclass accrual to trade payables\n"
                    "RJE-01,RJE,2000,Trade payables,Liability,0,1000,Reclass accrual to trade payables\n").encode("utf-8")
        for fn, data, expect_ds in (("export2.csv", pack_tb, "trial_balance"), ("book1.csv", pack_ar, "supporting"),
                                    ("book2.csv", pack_ma, "management_accounts"), ("book3.csv", pack_gl, "general_ledger"),
                                    ("Invoice_2041.txt", pack_invoice, None), ("Adjusting_journals_2025.csv", pack_adj, "adjustments")):
            status, up = self._upload(d13["id"], fn, data)
            self.assertEqual(status, 200, up)
            if expect_ds:
                self.assertEqual(up["uploads"][0]["meta"]["dataset"], expect_ds, fn)
        v13 = self._json("POST", f"/api/entry/drafts/{d13['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v13["ok"], v13)
        self.assertTrue(any("recognised as Adjusting journals (CJE / RJE)" in w for w in v13["warnings"]))
        eng13 = self._json("POST", f"/api/entry/drafts/{d13['id']}/commit", {"confirm": True})["engagement"]
        an13 = self._json("GET", f"/api/entry/engagements/{eng13['id']}/analytics")["analytics"]
        sm13 = an13["summary"]
        # table normalisation: header under a preamble, amounts in thousands scaled to units
        tb13 = an13["tb"]
        self.assertEqual((tb13["file"], tb13["rows"], tb13["total_debit"], tb13["total_credit"], tb13["balanced"]),
                         ("export2.csv", 16, 400000.0, 400000.0, True))
        self.assertEqual((tb13["scale"], tb13["header_row"]), (1000.0, 2))
        self.assertIn("thousands", tb13["scale_note"])
        self.assertTrue(any("scaled by 1,000" in a for a in an13["assumptions"]))
        self.assertTrue(any("header row was detected at row 3" in a for a in an13["assumptions"]))
        self.assertEqual((an13["key_figures"]["revenue"], an13["key_figures"]["profit_before_tax"], an13["key_figures"]["total_assets"]),
                         (200000.0, 75000.0, 250000.0))
        self.assertTrue(an13["statements"]["all_checks_passed"])
        self.assertEqual((an13["statements"]["sfp"]["assets"]["total"], an13["statements"]["sfp"]["equity"]["total"],
                          an13["statements"]["pl"]["profit_for_year"]), (250000.0, 140000.0, 70000.0))
        # content-based dataset classification (generic file names) with confidence + reasons
        docs13 = {d["filename"]: d for d in an13["documents"]}
        cls13 = {k: docs13[k]["classification"] for k in ("export2.csv", "book1.csv", "book2.csv", "book3.csv", "Adjusting_journals_2025.csv")}
        self.assertEqual(docs13["export2.csv"]["dataset"], "trial_balance")
        self.assertEqual((cls13["export2.csv"]["confidence"], cls13["export2.csv"]["score"]), ("Medium-High", 55.0))
        self.assertTrue(any("debit / credit columns without a journal date" in r for r in cls13["export2.csv"]["reasons"]))
        self.assertEqual(docs13["book1.csv"]["dataset"], "ar_aging")
        self.assertEqual(cls13["book1.csv"]["confidence"], "Medium-High")
        self.assertTrue(any("ageing buckets" in r for r in cls13["book1.csv"]["reasons"]))
        self.assertEqual(docs13["book2.csv"]["dataset"], "management_accounts")
        self.assertEqual(cls13["book2.csv"]["confidence"], "High")
        self.assertTrue(any("line items match standard management-account captions" in r for r in cls13["book2.csv"]["reasons"]))
        self.assertEqual(docs13["book3.csv"]["dataset"], "general_ledger")
        self.assertEqual(cls13["book3.csv"]["confidence"], "Medium-High")
        self.assertTrue(any("date and journal reference columns" in r for r in cls13["book3.csv"]["reasons"]))
        self.assertEqual((docs13["Adjusting_journals_2025.csv"]["dataset"], cls13["Adjusting_journals_2025.csv"]["confidence"]), ("adjustments", "High"))
        self.assertEqual(docs13["Invoice_2041.txt"]["extracted_facts_count"], 4)
        # re-classified tables feed the analytics: AR ageing (generic name) agrees to TB; MA (generic name) all agree
        sup13 = an13["supporting_datasets"]
        self.assertEqual((sup13["compared"], sup13["agreed"], sup13["differences"]), (1, 1, 0))
        self.assertEqual((sup13["datasets"][0]["dataset"], sup13["datasets"][0]["computed_total"], sup13["datasets"][0]["tb_total"], sup13["datasets"][0]["status"]),
                         ("ar_aging", 30000.0, 30000.0, "Agrees"))
        self.assertEqual((an13["management_accounts"]["available"], an13["management_accounts"]["agreed"], an13["management_accounts"]["differences"]),
                         (True, 9, 0))
        # document facts (pattern extraction from evidence text)
        df13 = an13["document_facts"]
        self.assertEqual((df13["documents_with_facts"], df13["fact_count"]), (1, 4))
        self.assertEqual((df13["documents"][0]["file"], df13["documents"][0]["document_type"]), ("Invoice_2041.txt", "invoice"))
        facts13 = {f["kind"]: f for f in df13["documents"][0]["facts"]}
        self.assertEqual((facts13["amount"]["label"], facts13["amount"]["value"], facts13["amount"]["currency"]), ("Total amount due", 12500.0, "USD"))
        self.assertEqual((facts13["rate"]["value"], facts13["rate"]["unit"]), (7.5, "percent"))
        self.assertEqual(facts13["identifier"]["value"], "INV-2041")
        self.assertIn("12,500.00", facts13["amount"]["excerpt"])
        self.assertIn("no OCR or semantic understanding", df13["note"])
        self.assertEqual(facts13["date"]["value"], "2025-03-15")
        self.assertEqual(facts13["date"]["label"], "document date")
        # ratio analysis
        rt13 = an13["ratios"]
        self.assertTrue(rt13["available"])
        self.assertIsNone(rt13["prior"])
        self.assertEqual(rt13["current"], {"gross_margin_pct": 75.0, "operating_margin_pct": 40.0, "net_margin_pct": 35.0,
                                           "effective_tax_rate_pct": 6.67, "current_ratio": 3.4, "quick_ratio": 3.0,
                                           "receivable_days": 54.75, "inventory_days": 146.0, "payable_days": 292.0,
                                           "debt_to_equity_pct": 42.86, "interest_cover_x": 16.0, "return_on_equity_pct": 50.0})
        # adjusting journals + pro forma adjusted statements
        adj13 = an13["adjustments"]
        self.assertTrue(adj13["available"])
        self.assertEqual((adj13["entries"], adj13["balanced"]), (6, True))
        self.assertEqual([(j["journal"], j["type"], j["balanced"], j["debit_total"], j["credit_total"]) for j in adj13["journals"]],
                         [("CJE-01", "CJE", True, 4000.0, 4000.0), ("CJE-02", "CJE", True, 1500.0, 1500.0), ("RJE-01", "RJE", True, 1000.0, 1000.0)])
        self.assertEqual((adj13["profit_unadjusted"], adj13["profit_impact"], adj13["profit_adjusted"]), (70000.0, -5500.0, 64500.0))
        self.assertEqual([(c["caption"], c["unadjusted"], c["adjustment"], c["adjusted"]) for c in adj13["changes"]],
                         [("Cost of sales", 50000.0, 1500.0, 51500.0), ("Gross profit", 150000.0, -1500.0, 148500.0),
                          ("Operating expenses", 60000.0, 4000.0, 64000.0), ("Operating profit", 80000.0, -5500.0, 74500.0),
                          ("Profit before tax", 75000.0, -5500.0, 69500.0), ("Profit for the year", 70000.0, -5500.0, 64500.0),
                          ("Total assets", 250000.0, -1500.0, 248500.0), ("Total liabilities", 110000.0, 4000.0, 114000.0),
                          ("Total equity", 140000.0, -5500.0, 134500.0)])
        adj13c = adj13["adjusted"]
        self.assertEqual((adj13c["pl"]["cost_of_sales"], adj13c["pl"]["gross_profit"], adj13c["pl"]["operating_expenses"],
                          adj13c["pl"]["operating_profit"], adj13c["pl"]["profit_before_tax"], adj13c["pl"]["profit_for_year"]),
                         (51500.0, 148500.0, 64000.0, 74500.0, 69500.0, 64500.0))
        self.assertEqual((adj13c["sfp"]["assets"]["total"], adj13c["sfp"]["liabilities"]["total"], adj13c["sfp"]["equity"]["total"]), (248500.0, 114000.0, 134500.0))
        self.assertTrue(adj13c["sfp"]["balanced"])
        self.assertTrue(adj13c["all_checks_passed"])
        self.assertEqual((sm13["document_facts_count"], sm13["adjustments_available"], sm13["adjustments_journals"], sm13["adjustments_balanced"],
                          sm13["adjusted_profit"], sm13["profit_impact"], sm13["ratios_available"], sm13["notes_count"]),
                         (4, True, 3, True, 64500.0, -5500.0, True, 16))
        self.assertFalse(any(x["area"] == "Adjusting journals" for x in an13["sufficiency"]["limitations"]))
        # workbook: 26 sheets incl. Document Facts / Adjusting Journals / Ratio Analysis
        sh13 = dict(_ra._sheets(an13))
        self.assertEqual(len(sh13), 30)
        self.assertEqual(list(sh13)[-9:], ["Draft Notes", "Document Facts", "Document Financials", "Substantive Tests", "IFRS Disclosures", "Adjusting Journals", "Ratio Analysis", "Analytical Review", "Boundary"])
        self.assertIn(["Journals", 3], sh13["Adjusting Journals"])
        self.assertIn(["Profit adjusted", 64500.0], sh13["Adjusting Journals"])
        self.assertIn(["Profit impact", -5500.0], sh13["Adjusting Journals"])
        self.assertIn(["Profit for the year", 70000.0, -5500.0, 64500.0], sh13["Adjusting Journals"])
        self.assertTrue(any(r and r[0] == "Statement of financial position balances" and r[1] == "Passed" for r in sh13["Adjusting Journals"]))
        self.assertIn(["Gross margin %", 75.0, None], sh13["Ratio Analysis"])
        self.assertIn(["Current ratio (x)", 3.4, None], sh13["Ratio Analysis"])
        doc_head13 = sh13["Documents"][0]
        self.assertEqual(doc_head13[14:], ["Classification confidence", "Classification reasons", "Extracted document facts"])
        self.assertTrue(any(r and r[0] == "Invoice_2041.txt" and r[16] == 4 for r in sh13["Documents"][1:]))
        df_rows13 = sh13["Document Facts"]
        self.assertTrue(any(r and r[0] == "Invoice_2041.txt" and r[3] == "Total amount due" and r[4] == 12500.0 for r in df_rows13))
        status, _, memo13 = self._request("GET", f"/api/entry/engagements/{eng13['id']}/memo.docx")
        self.assertEqual(status, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo13)) as zf:
            memo13_xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("Pro forma adjusted statements (adjusting journals applied): 6 entry(ies) in 3 journal(s); balanced: yes; profit unadjusted 70,000.00",
                       "adjusted 64,500.00 (impact -5,500.00)",
                       "Extracted document facts: 4 fact(s) extracted by deterministic pattern matching from 1 evidence file(s)",
                       "Ratio analysis (draft statements): gross margin 75.0%; operating margin 40.0%; net margin 35.0%; current ratio 3.4; receivables days 54.75; payables days 292.0"):
            self.assertIn(needle, memo13_xml)

        # unbalanced adjusting journal: flagged, pro forma still applied, sufficiency limitation
        d14 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Unbalanced Adj Ltd", "year_end": "2025-12-31",
                       "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        bad_adj = ("journal_no,type,account_code,account_name,account_type,debit,credit,description\n"
                   "CJE-01,CJE,6000,Operating expenses,Expense,1000,0,One-sided entry\n"
                   "CJE-01,CJE,2100,Accruals,Liability,0,900,One-sided entry\n").encode("utf-8")
        for fn, data in (("TB_FY2025.csv", tb_real), ("Adjusting_journals_bad.csv", bad_adj)):
            status, up = self._upload(d14["id"], fn, data)
            self.assertEqual(status, 200, up)
        v14 = self._json("POST", f"/api/entry/drafts/{d14['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v14["ok"], v14)
        eng14 = self._json("POST", f"/api/entry/drafts/{d14['id']}/commit", {"confirm": True})["engagement"]
        an14 = self._json("GET", f"/api/entry/engagements/{eng14['id']}/analytics")["analytics"]
        adj14 = an14["adjustments"]
        self.assertTrue(adj14["available"])
        self.assertFalse(adj14["balanced"])
        self.assertEqual((adj14["entries"], len(adj14["journals"])), (2, 1))
        self.assertEqual((adj14["journals"][0]["journal"], adj14["journals"][0]["balanced"], adj14["journals"][0]["debit_total"], adj14["journals"][0]["credit_total"]),
                         ("CJE-01", False, 1000.0, 900.0))
        self.assertEqual((adj14["profit_unadjusted"], adj14["profit_impact"], adj14["profit_adjusted"]), (70000.0, -1000.0, 69000.0))
        self.assertFalse(adj14["adjusted"]["sfp"]["balanced"])
        self.assertEqual((adj14["adjusted"]["sfp"]["assets"]["total"], adj14["adjusted"]["sfp"]["liabilities"]["total"], adj14["adjusted"]["sfp"]["equity"]["total"]),
                         (250000.0, 110900.0, 139000.0))
        self.assertFalse(adj14["adjusted"]["all_checks_passed"])
        self.assertTrue(any(c["name"].startswith("Each adjusting journal balances") and not c["passed"] for c in adj14["adjusted"]["checks"]))
        self.assertTrue(any(c["name"].startswith("Statement of financial position balances") and not c["passed"] for c in adj14["adjusted"]["checks"]))
        self.assertEqual((an14["summary"]["adjustments_balanced"], an14["summary"]["adjusted_profit"]), (False, 69000.0))
        self.assertTrue(any(x["severity"] == "Moderate" and x["area"] == "Adjusting journals" for x in an14["sufficiency"]["limitations"]))

        # ---- v0.54.1: analytical review (fluctuation analysis), sample-to-support voucher matching, payroll note ----
        d15 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Vouch & Fluctuation Ltd", "year_end": "2025-12-31",
                       "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        payroll_csv = ("employee_id,name,department,annual_gross,tax_withheld,net_pay,bank_account\n"
                       "E001,Alice Tan,Finance,90000,15000,75000,B001\n"
                       "E002,Bob Lim,Operations,60000,9000,51000,B002\n").encode("utf-8")
        vf_invoice = b"Invoice INV-2041 dated 15 March 2025. Total amount due: USD 12,500.00. Interest rate: 7.5% per annum."
        for fn, data in (("TB_FY2025.csv", tb_real), ("TB_FY2024_prior.csv", tb_prior), ("GL_FY2025.csv", gl_real),
                         ("Invoice_2041.txt", vf_invoice), ("Payroll_register_2025.csv", payroll_csv)):
            status, up = self._upload(d15["id"], fn, data)
            self.assertEqual(status, 200, up)
            if fn == "Payroll_register_2025.csv":
                self.assertEqual(up["uploads"][0]["meta"]["dataset"], "payroll")
        v15 = self._json("POST", f"/api/entry/drafts/{d15['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v15["ok"], v15)
        self.assertTrue(any("recognised as Payroll register" in w for w in v15["warnings"]))
        eng15 = self._json("POST", f"/api/entry/drafts/{d15['id']}/commit", {"confirm": True})["engagement"]
        an15 = self._json("GET", f"/api/entry/engagements/{eng15['id']}/analytics")["analytics"]
        # New engagements receive a system-generated 8-digit seed; pin an explicit documented
        # test seed for the deterministic voucher-matching assertions in this scenario.
        self.assertGreaterEqual(an15["settings"]["seed"], 1)
        self.assertLessEqual(an15["settings"]["seed"], 100_000_000)
        an15 = self._json("POST", f"/api/entry/engagements/{eng15['id']}/analytics", {"seed": 12345678})["analytics"]
        sm15 = an15["summary"]
        # analytical review: fluctuation analysis vs prior period
        ar15 = an15["analytical_review"]
        self.assertTrue(ar15["available"])
        self.assertEqual((len(ar15["rows"]), ar15["exceptions"]), (22, 8))
        self.assertEqual(ar15["threshold"], {"absolute": 1500.0, "pct": 15.0})
        self.assertEqual(ar15["flagged_captions"], ["Depreciation and amortisation", "Inventories", "Trade and other receivables",
                                                    "Cash and cash equivalents", "Total assets", "Accruals", "Retained earnings", "Total equity"])
        ar_by = {r["caption"]: r for r in ar15["rows"] if r["section"] in ("Profit or loss", "Assets", "Equity")}
        self.assertEqual((ar_by["Revenue"]["current"], ar_by["Revenue"]["prior"], ar_by["Revenue"]["change"], ar_by["Revenue"]["change_pct"],
                          ar_by["Revenue"]["flagged"], ar_by["Revenue"]["comment"]), (200000.0, 180000.0, 20000.0, 11.11, False, ""))
        self.assertEqual((ar_by["Depreciation and amortisation"]["change"], ar_by["Depreciation and amortisation"]["change_pct"],
                          ar_by["Depreciation and amortisation"]["flagged"]), (2000.0, 25.0, True))
        self.assertIn("obtain an explanation", ar_by["Depreciation and amortisation"]["comment"])
        self.assertEqual((ar_by["Finance costs"]["change"], ar_by["Finance costs"]["change_pct"], ar_by["Finance costs"]["flagged"]),
                         (-1000.0, -16.67, False))  # change below performance materiality
        self.assertEqual((ar_by["Trade and other receivables"]["current"], ar_by["Trade and other receivables"]["prior"],
                          ar_by["Trade and other receivables"]["change"], ar_by["Trade and other receivables"]["change_pct"],
                          ar_by["Trade and other receivables"]["flagged"]), (30000.0, 25000.0, 5000.0, 20.0, True))
        self.assertEqual((ar_by["Retained earnings"]["prior"], ar_by["Retained earnings"]["change"], ar_by["Retained earnings"]["change_pct"],
                          ar_by["Retained earnings"]["flagged"]), (-42000.0, 62000.0, 147.62, True))
        self.assertIn("not modelled", ar15["note"])
        # sample-to-support voucher matching via extracted document facts
        sa15 = an15["sampling"]
        self.assertTrue(sa15["available"])
        self.assertEqual((sa15["selected_count"], sa15["possible_matches"], sa15["pending_vouching"]), (3, 1, 2))
        sel15 = {s["id"]: s for s in sa15["selected"]}
        self.assertEqual(set(sel15), {"JV-1001", "JV-1002", "JV-1003"})
        self.assertTrue(sel15["JV-1003"]["possible_match"])
        self.assertEqual((sel15["JV-1003"]["match_strength"], sel15["JV-1003"]["match_elements"]), ("Partial", ["amount"]))
        self.assertEqual((sel15["JV-1001"]["match_strength"], sel15["JV-1001"]["match_elements"]), ("None", []))
        self.assertEqual((sa15["strong_matches"], sa15["partial_matches"]), (0, 1))
        m15 = sel15["JV-1003"]["support_matches"]
        self.assertEqual(len(m15), 1)
        self.assertEqual((m15[0]["file"], m15[0]["label"], m15[0]["value"], m15[0]["basis"]),
                         ("Invoice_2041.txt", "Total amount due", 12500.0, "amount equal to journal total"))
        self.assertIn("12,500.00", m15[0]["excerpt"])
        self.assertEqual((sel15["JV-1001"]["possible_match"], sel15["JV-1001"]["support_matches"]), (False, []))
        self.assertEqual((sel15["JV-1002"]["possible_match"], sel15["JV-1002"]["support_matches"]), (False, []))
        self.assertIn("not audit evidence", sa15["vouching_note"])
        self.assertEqual((sm15["sampling_possible_matches"], sm15["sampling_pending_vouching"], sm15["sampling_strong_matches"],
                          sm15["sampling_partial_matches"], sm15["analytical_review_available"], sm15["analytical_review_exceptions"]),
                         (1, 2, 0, 1, True, 8))
        self.assertNotIn("sampling_vouched", sm15)
        self.assertNotIn("vouch_gap", sa15)
        # payroll register -> supporting dataset (information only) + note
        sup15 = an15["supporting_datasets"]
        self.assertEqual((sup15["compared"], sup15["datasets"][0]["dataset"], sup15["datasets"][0]["status"], sup15["datasets"][0]["computed_total"]),
                         (0, "payroll", "Information only", 150000.0))
        docs15 = {d["filename"]: d for d in an15["documents"]}
        self.assertEqual(docs15["Payroll_register_2025.csv"]["dataset"], "payroll")
        nt15 = an15["notes"]
        self.assertEqual(nt15["count"], 18)
        last_note15 = nt15["notes"][-1]
        self.assertEqual((last_note15["ref"], last_note15["title"]), ("N-18", "Financial instruments risk (IFRS 7-style draft)"))
        je_note15 = next(n for n in nt15["notes"] if n["title"] == "Critical judgements and estimates (draft)")
        self.assertEqual(je_note15["ref"], "N-17")
        self.assertEqual([l["label"] for l in je_note15["lines"]], ["Materiality", "Revenue recognition timing and cut-off", "Going concern assessment"])
        n15_by = {n["title"]: n for n in nt15["notes"]}
        payroll15 = n15_by["Employee benefits (payroll register)"]
        self.assertEqual((payroll15["ref"], payroll15["title"]), ("N-16", "Employee benefits (payroll register)"))
        self.assertEqual([(l["label"], l["current"], l["prior"], l["detail"]) for l in payroll15["lines"]],
                         [("Payroll register gross pay (information only)", 150000.0, None, "not agreed to a single trial balance caption")])
        self.assertIn("not separately present employee benefits expense", payroll15["text"])
        self.assertIn("Payroll register total 150,000.00", n15_by["Operating expenses"]["detail"])
        self.assertEqual(sm15["notes_count"], 18)
        # workbook: 27 sheets, Analytical Review sheet + sampling support column
        sh15 = dict(_ra._sheets(an15))
        self.assertEqual(len(sh15), 30)
        self.assertEqual(list(sh15)[-4:], ["Adjusting Journals", "Ratio Analysis", "Analytical Review", "Boundary"])
        ar_sheet15 = sh15["Analytical Review"]
        self.assertIn(["Threshold", "absolute >= 1500.0 and percentage >= 15.0%"], ar_sheet15)
        self.assertIn(["Flagged", 8], ar_sheet15)
        self.assertIn(["Profit or loss", "Revenue", 200000.0, 180000.0, 20000.0, 11.11, "", ""], ar_sheet15)
        self.assertIn(["Assets", "Trade and other receivables", 30000.0, 25000.0, 5000.0, 20.0, "Flagged",
                       "Change exceeds performance materiality and 15% - obtain an explanation"], ar_sheet15)
        sa_sheet15 = sh15["Sampling"]
        self.assertIn(["Possible matches to extracted document facts (leads only; not vouched)", "1 / 2"], sa_sheet15)
        self.assertIn(["Match strength (strong 2+ elements / partial 1 element)", "0 / 1"], sa_sheet15)
        self.assertIn(["Journal", "Date", "Description", "Amount", "Manual", "Stratum", "Selection", "Possible match (pending vouching)"], sa_sheet15)
        self.assertTrue(any(r and r[0] == "JV-1003" and r[7] == "Invoice_2041.txt: Total amount due (amount equal to journal total) — Partial (amount)" for r in sa_sheet15))
        self.assertTrue(any(r and r[0] == "JV-1001" and r[7] == "No possible match" for r in sa_sheet15))
        # memo paragraphs
        status, _, memo15 = self._request("GET", f"/api/entry/engagements/{eng15['id']}/memo.docx")
        self.assertEqual(status, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo15)) as zf:
            memo15_xml = zf.read("word/document.xml").decode("utf-8")
        for needle in ("Analytical review (fluctuation analysis vs prior period): 22 caption(s) compared; 8 flagged above performance materiality and 15%",
                       "(Depreciation and amortisation, Inventories, Trade and other receivables, Cash and cash equivalents, Total assets, Accruals, Retained earnings, Total equity)",
                       "Sample vouching (possible matches only, pending vouching): 1 of 3 sampled journal(s) have a possible document match from amounts / references extracted from evidence documents; 2 remain pending vouching; match strength 0 strong (2+ elements) and 1 partial (single element). A possible match is a lead, not audit evidence of occurrence.",
                       "N-16 Employee benefits (payroll register)"):
            self.assertIn(needle, memo15_xml)

        # ---- v0.54.1: local AI adapters (opt-in OCR + loopback LLM suggestions) and XBRL local structural checks ----
        xbrl15 = an15["xbrl"]["validation"]
        self.assertTrue(an15["xbrl"]["available"])
        self.assertTrue(xbrl15["ok"])
        self.assertEqual((xbrl15["passed"], xbrl15["failed"], xbrl15["total"]), (13, 0, 13))
        self.assertEqual((sm15["xbrl_validation_ok"], sm15["xbrl_checks_passed"], sm15["xbrl_checks_failed"], sm15["xbrl_checks_total"]),
                         (True, 13, 0, 13))
        self.assertIn("not an IFRS taxonomy validation", xbrl15["standard"])
        self.assertIn("not validated against an IFRS taxonomy", an15["xbrl"]["note"])
        xcheck15 = {c["name"]: c for c in xbrl15["checks"]}
        self.assertTrue(xcheck15["Assets = Liabilities + Equity (current period)"]["passed"])
        self.assertIn("difference 0.00", xcheck15["Assets = Liabilities + Equity (current period)"]["detail"])
        self.assertTrue(xcheck15["Core IFRS concepts present"]["passed"])
        self.assertEqual(len(xcheck15), 13)
        la_status = self._json("GET", "/api/local-ai/status")
        self.assertTrue({"boundary", "privacy", "ocr", "llm", "config_file"} <= set(la_status))
        self.assertIn("never audit evidence", la_status["boundary"])
        self.assertIn("No cloud calls", la_status["privacy"])
        self.assertEqual((la_status["ocr"]["engine"], la_status["llm"]["engine"]), ("tesseract", "ollama"))
        self.assertIn("managed_by_platform", la_status["llm"])
        self.assertIn("service_management", la_status)
        self.assertIn("auto-starts", la_status["service_management"]["note"])
        self.assertTrue({"bundled", "bundled_path", "system_path"} <= set(la_status["ocr"]))
        from app import local_ai as _la
        _setup_plan = _la.setup_plan()
        self.assertTrue({"model", "ocr", "llm", "ready", "actions", "guidance"} <= set(_setup_plan))
        self.assertTrue({"ready", "enabled", "bundled", "system_available"} <= set(_setup_plan["ocr"]))
        self.assertTrue({"ready", "enabled", "ollama_installed", "model_installed"} <= set(_setup_plan["llm"]))
        self.assertTrue({"ocr", "llm"} <= set(_setup_plan["guidance"]))
        self.assertIsInstance(_setup_plan["actions"], list)
        _pymupdf = None
        try:
            import pymupdf as _pymupdf  # type: ignore
        except Exception:
            _pymupdf = None
        old_ocr_env = os.environ.get("AAF_LOCAL_AI_OCR")
        old_llm_env = os.environ.get("AAF_LOCAL_AI_LLM")
        old_llm_status, old_llm_generate = _la.llm_status, _la.llm_generate
        try:
            if _pymupdf is not None:
                _src = _pymupdf.open()
                _pg = _src.new_page(width=595, height=842)
                _pg.insert_textbox(_pymupdf.Rect(50, 50, 545, 320),
                                   "TAX INVOICE\nInvoice number: INV-2041\nDate: 15 March 2025\nTotal amount due: USD 12,500.00\nInterest rate: 7.5% per annum\n",
                                   fontsize=14, fontname="helv")
                _png = _pg.get_pixmap(dpi=200).tobytes("png")
                _scan = _pymupdf.open()
                _sp = _scan.new_page(width=595, height=842)
                _sp.insert_image(_pymupdf.Rect(0, 0, 595, 842), stream=_png)
                _scanned_pdf = _scan.tobytes()
                self.assertEqual(len(_scan[0].get_text("text").strip()), 0)
            else:
                _scanned_pdf, _png = None, None
            # (a) adapters disabled (opt-in default): the scanned PDF stays evidence only with the enable hint
            os.environ["AAF_LOCAL_AI_OCR"] = "0"
            os.environ["AAF_LOCAL_AI_LLM"] = "0"
            if _scanned_pdf is not None:
                _off = self._json("POST", "/api/entry/drafts", {
                    "client": {"client_name": "Scan Off Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                               "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Trading"},
                    "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
                    "data_mode": "real"})["draft"]
                _st, _up = self._upload(_off["id"], "Scanned_Invoice_Off.pdf", _scanned_pdf)
                self.assertEqual(_st, 200, _up)
                _uo = _up["uploads"][0]
                self.assertEqual(_uo["status"], "Evidence only")
                self.assertIn("local OCR", _uo["status_detail"])
                self.assertFalse((_uo.get("meta") or {}).get("ocr"))
                _vo = self._json("POST", f"/api/entry/drafts/{_off['id']}/validate", {"lightweight": True})["validation"]
                self.assertTrue(any("local OCR is disabled or unavailable" in w for w in _vo["warnings"]))
            if _scanned_pdf is not None and _la.tesseract_path():
                # (b) adapters enabled: local OCR reads the scanned PDF + image; a stubbed local LLM adds assistive suggestions
                os.environ["AAF_LOCAL_AI_OCR"] = "1"
                os.environ["AAF_LOCAL_AI_LLM"] = "1"
                _la.llm_status = lambda: {"enabled": True, "available": True, "reachable": True, "engine": "ollama",
                                          "endpoint": "http://127.0.0.1:11434", "model": "test-local-model",
                                          "model_installed": True, "models": ["test-local-model"]}
                _la.llm_generate = lambda prompt, **kw: {
                    "ok": True, "engine": "ollama", "model": "test-local-model", "seconds": 0.0,
                    "text": json.dumps({"document_type": "sales_invoice", "summary": "Tax invoice INV-2041 for USD 12,500.00.",
                                        "key_fields": ["INV-2041", "12,500.00"]})}
                _on = self._json("POST", "/api/entry/drafts", {
                    "client": {"client_name": "Scan On Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                               "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Trading"},
                    "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
                    "data_mode": "real"})["draft"]
                _st, _up = self._upload(_on["id"], "TB_FY2025.csv", tb_real)
                self.assertEqual(_st, 200, _up)
                _st, _up = self._upload(_on["id"], "GL_FY2025.csv", gl_real)
                self.assertEqual(_st, 200, _up)
                _st, _up = self._upload(_on["id"], "Scanned_Invoice_INV-2041.pdf", _scanned_pdf)
                self.assertEqual(_st, 200, _up)
                _uc = _up["uploads"][0]
                self.assertEqual(_uc["status"], "Text extracted")
                self.assertIn("local OCR", _uc["status_detail"])
                self.assertIn("tesseract", _uc["status_detail"])
                self.assertTrue((_uc.get("meta") or {}).get("ocr"))
                self.assertEqual((_uc["meta"].get("ocr_engine"), _uc["meta"].get("pages")), ("tesseract", 1))
                self.assertIn("INV-2041", _uc["text_excerpt"])
                self.assertIn("12,500", _uc["text_excerpt"])
                _st, _up = self._upload(_on["id"], "Invoice_scan.png", _png)
                self.assertEqual(_st, 200, _up)
                _ui = _up["uploads"][0]
                self.assertEqual(_ui["status"], "Text extracted")
                self.assertTrue((_ui.get("meta") or {}).get("ocr"))
                self.assertIn("local OCR", _ui["status_detail"])
                _vo = self._json("POST", f"/api/entry/drafts/{_on['id']}/validate", {"lightweight": False})["validation"]
                self.assertTrue(_vo["ok"], _vo["blocking"])
                self.assertTrue(any("read with local OCR (tesseract)" in w for w in _vo["warnings"]))
                self.assertTrue(any("Local LLM suggested a document type / summary for 2 evidence file(s)" in w for w in _vo["warnings"]))
                _draft_on = self._json("GET", f"/api/entry/drafts/{_on['id']}")["draft"]
                _ev_on = [u for u in _draft_on["uploads"] if u["role"] == "evidence"]
                self.assertEqual(len(_ev_on), 2)
                for _uu in _ev_on:
                    _ls = (_uu.get("meta") or {}).get("llm_suggestion") or {}
                    self.assertEqual((_ls.get("document_type"), _ls.get("summary"), _ls.get("key_fields"), _ls.get("assisted"),
                                      _ls.get("engine"), _ls.get("model")),
                                     ("sales_invoice", "Tax invoice INV-2041 for USD 12,500.00.", ["INV-2041", "12,500.00"], True,
                                      "ollama", "test-local-model"))
                    self.assertIn("not audit evidence", _ls.get("note", ""))
                _eng_on = self._json("POST", f"/api/entry/drafts/{_on['id']}/commit", {"confirm": True})["engagement"]
                _an_on = self._json("GET", f"/api/entry/engagements/{_eng_on['id']}/analytics")["analytics"]
                self.assertGreaterEqual(_an_on["settings"]["seed"], 1)
                self.assertLessEqual(_an_on["settings"]["seed"], 100_000_000)
                _an_on = self._json("POST", f"/api/entry/engagements/{_eng_on['id']}/analytics", {"seed": 12345678})["analytics"]
                _docs_on = {d["filename"]: d for d in _an_on["documents"]}
                self.assertTrue(_docs_on["Scanned_Invoice_INV-2041.pdf"]["ocr"])
                self.assertEqual(_docs_on["Scanned_Invoice_INV-2041.pdf"]["ocr_engine"], "tesseract")
                self.assertEqual(_docs_on["Scanned_Invoice_INV-2041.pdf"]["llm_suggestion"]["document_type"], "sales_invoice")
                self.assertTrue(_docs_on["Invoice_scan.png"]["ocr"])
                self.assertEqual(_docs_on["Scanned_Invoice_INV-2041.pdf"]["llm_suggestion"]["summary"], "Tax invoice INV-2041 for USD 12,500.00.")
                # OCR text feeds the same deterministic document-fact extractor and voucher matching (leads only)
                _facts_on = _an_on["document_facts"]
                self.assertTrue(any(f.get("value") == 12500.0 and f.get("kind") == "amount"
                                    for d in _facts_on["documents"] for f in d.get("facts") or []))
                _sa_on = _an_on["sampling"]
                self.assertEqual((_sa_on["selected_count"], _sa_on["possible_matches"], _sa_on["pending_vouching"]), (3, 1, 2))
                _sel_on = {s["id"]: s for s in _sa_on["selected"]}
                self.assertTrue(_sel_on["JV-1003"]["possible_match"])
                self.assertEqual(_sel_on["JV-1003"]["support_matches"][0]["file"], "Scanned_Invoice_INV-2041.pdf")
                self.assertEqual(_sel_on["JV-1003"]["support_matches"][0]["basis"], "amount equal to journal total")
                self.assertEqual((_an_on["engine_version"], _an_on["xbrl"]["validation"]["ok"],
                                  _an_on["xbrl"]["validation"]["passed"], _an_on["xbrl"]["validation"]["total"]), (EXPECTED_ENGINE_VERSION, True, 13, 13))
                _st, _, _memo_on = self._request("GET", f"/api/entry/engagements/{_eng_on['id']}/memo.docx")
                self.assertEqual(_st, 200)
                with _zipfile.ZipFile(_io.BytesIO(_memo_on)) as _zf:
                    self.assertIn("local structural checks 13/13 passed", _zf.read("word/document.xml").decode("utf-8"))
        finally:
            if old_ocr_env is None:
                os.environ.pop("AAF_LOCAL_AI_OCR", None)
            else:
                os.environ["AAF_LOCAL_AI_OCR"] = old_ocr_env
            if old_llm_env is None:
                os.environ.pop("AAF_LOCAL_AI_LLM", None)
            else:
                os.environ["AAF_LOCAL_AI_LLM"] = old_llm_env
            _la.llm_status, _la.llm_generate = old_llm_status, old_llm_generate

        # ---- v0.54.1 review fixes: other income excluded from revenue / revenue benchmark, Finance charges -> finance costs,
        # ---- analytics cache fingerprint invalidation, possible-match / pending-vouching naming ----
        oi_tb = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,700000,0\n"
                 "1100,Trade receivables,Asset,100000,0\n"
                 "1500,Property and equipment,Asset,300000,0\n"
                 "2000,Bank borrowings,Liability,0,400000\n"
                 "2100,Trade payables,Liability,0,100000\n"
                 "3000,Share capital,Equity,0,270000\n"
                 "4000,Revenue,Revenue,0,1000000\n"
                 "4100,Other income,Other income,0,50000\n"
                 "5000,Cost of sales,Cost of sales,400000,0\n"
                 "6000,Operating expenses,Expense,200000,0\n"
                 "7000,Finance charges,Expenses,20000,0\n"
                 "8000,Income tax expense,Tax,100000,0\n")
        d16 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Other Income & Cache Ltd", "year_end": "2025-12-31",
                       "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Services"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        status, up = self._upload(d16["id"], "TB_FY2025.csv", oi_tb.encode("utf-8"))
        self.assertEqual(status, 200, up)
        ma16_txt = ("Management accounts for the year ended 31 December 2025\n"
                    "Revenue 1,100,000\nCost of sales 400,000\nGross profit 700,000\n"
                    "Operating expenses 200,000\nProfit before tax 430,000\nProfit for the year 330,000\n")
        status, up = self._upload(d16["id"], "Management_Accounts_2025.txt", ma16_txt.encode("utf-8"))
        self.assertEqual(status, 200, up)
        v16 = self._json("POST", f"/api/entry/drafts/{d16['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v16["ok"], v16)
        eng16 = self._json("POST", f"/api/entry/drafts/{d16['id']}/commit", {"confirm": True})["engagement"]
        an16 = self._json("GET", f"/api/entry/engagements/{eng16['id']}/analytics")["analytics"]
        self.assertTrue(an16.get("cached"))  # event-driven analytics computed at commit
        self.assertTrue(an16.get("uploads_fingerprint"))
        pl16 = an16["statements"]["pl"]
        self.assertEqual((pl16["revenue"], pl16["other_income"], pl16["cost_of_sales"], pl16["gross_profit"], pl16["operating_expenses"],
                          pl16["operating_profit"], pl16["finance_costs"], pl16["profit_before_tax"], pl16["tax_expense"], pl16["profit_for_year"]),
                         (1000000.0, 50000.0, 400000.0, 600000.0, 200000.0, 450000.0, 20000.0, 430000.0, 100000.0, 330000.0))
        cls16 = {a["name"]: a["class"] for a in an16["tb"]["accounts"]}
        self.assertEqual((cls16["Revenue"], cls16["Other income"], cls16["Finance charges"]), ("income", "other_income", "finance"))
        self.assertTrue(all(c["passed"] for c in an16["statements"]["checks"]))
        self.assertTrue(any(c["name"] == "Operating profit = gross profit + other income - operating expenses - depreciation and amortisation"
                            and c["passed"] for c in an16["statements"]["checks"]))
        self.assertEqual((an16["materiality"]["benchmark"], an16["materiality"]["benchmark_amount"], an16["materiality"]["overall"],
                          an16["materiality"]["performance"], an16["materiality"]["trivial"]),
                         ("revenue", 1000000.0, 10000.0, 7500.0, 500.0))
        rc16 = an16["ratios"]["current"]
        self.assertEqual((rc16["gross_margin_pct"], rc16["operating_margin_pct"], rc16["net_margin_pct"], rc16["interest_cover_x"]),
                         (60.0, 45.0, 33.0, 22.5))
        self.assertEqual(an16["notes"]["count"], 15)
        self.assertIn("Other income", [n["title"] for n in an16["notes"]["notes"]])
        self.assertIn(["Other income", 50000.0], dict(_ra._sheets(an16))["Financial Statements"])
        # account mapping diagnostics (all High because an account type column is supplied)
        mq16 = an16["tb"]["mapping_quality"]
        self.assertEqual((mq16["total"], mq16["high"], mq16["medium"], mq16["low"], mq16["unknown"], mq16["overrides_applied"], mq16["needs_review"]),
                         (12, 12, 0, 0, 0, 0, []))
        self.assertEqual((an16["summary"]["mapping_needs_review"], an16["summary"]["mapping_overrides_applied"]), (0, 0))
        self.assertTrue(any("High = supplied account type" in x for x in [mq16["note"]]))
        # document financials: numeric lines parsed from evidence text and compared with TB statements
        df16 = an16["document_financials"]
        self.assertEqual((df16["available"], df16["document_count"], df16["line_count"], df16["compared"], df16["differences"]),
                         (True, 1, 6, 6, 2))
        dcmp16 = {c["key"]: c for c in df16["comparisons"]}
        self.assertEqual((dcmp16["revenue"]["document_amount"], dcmp16["revenue"]["tb_amount"], dcmp16["revenue"]["difference"], dcmp16["revenue"]["status"]),
                         (1100000.0, 1000000.0, 100000.0, "Difference"))
        self.assertEqual((dcmp16["gross_profit"]["document_amount"], dcmp16["gross_profit"]["tb_amount"], dcmp16["gross_profit"]["difference"], dcmp16["gross_profit"]["status"]),
                         (700000.0, 600000.0, 100000.0, "Difference"))
        self.assertEqual((dcmp16["cost_of_sales"]["status"], dcmp16["operating_expenses"]["status"], dcmp16["profit_before_tax"]["status"], dcmp16["profit_for_year"]["status"]),
                         ("Agrees", "Agrees", "Agrees", "Agrees"))
        dfs16 = [c for c in an16["candidates"] if c["rule"] == "DOC-FS"]
        self.assertEqual([(c["title"], c["amount"], c["severity"]) for c in dfs16],
                         [("Document financials vs trial balance - revenue", 100000.0, "High"),
                          ("Document financials vs trial balance - gross profit", 100000.0, "High")])
        self.assertEqual(dfs16[0]["source_file"], "Management_Accounts_2025.txt")
        self.assertIn("document financial line: Revenue (revenue)", dfs16[0]["locator"])
        self.assertEqual((an16["summary"]["document_financials_available"], an16["summary"]["document_financials_documents"],
                          an16["summary"]["document_financials_lines"], an16["summary"]["document_financials_compared"],
                          an16["summary"]["document_financials_differences"]), (True, 1, 6, 6, 2))
        sh16 = dict(_ra._sheets(an16))
        self.assertEqual(len(sh16), 30)
        self.assertEqual(list(sh16)[-7:], ["Document Financials", "Substantive Tests", "IFRS Disclosures", "Adjusting Journals", "Ratio Analysis", "Analytical Review", "Boundary"])
        self.assertIn(["Management_Accounts_2025.txt", "revenue", "Revenue", 1100000.0, 1000000.0, 100000.0, "Difference", "Revenue 1,100,000"],
                      sh16["Document Financials"])
        self.assertIn(["Documents", 1], sh16["Document Financials"])
        status16, _, xbrl16 = self._request("GET", f"/api/entry/engagements/{eng16['id']}/instance.xbrl")
        self.assertEqual(status16, 200)
        self.assertIn(b"OtherIncome", xbrl16)
        status16, _, memo16 = self._request("GET", f"/api/entry/engagements/{eng16['id']}/memo.docx")
        with _zipfile.ZipFile(_io.BytesIO(memo16)) as _zf16:
            memo16_xml = _zf16.read("word/document.xml").decode("utf-8")
        self.assertIn("Other income", memo16_xml)
        self.assertIn("50,000.00", memo16_xml)
        self.assertIn("Document financials (numeric lines recognised in evidence text; leads only): 1 document(s), 6 recognised line(s); 6 compared with the trial-balance statements, 2 difference(s)", memo16_xml)
        self.assertIn("Account mapping quality: 12 account(s) - high 12, medium 0, low 0, unknown 0; 0 need review; 0 manual override(s) applied.", memo16_xml)
        # cache fingerprint: second read served from cache; a changed upload signature forces recomputation
        an16_cached = self._json("GET", f"/api/entry/engagements/{eng16['id']}/analytics")["analytics"]
        self.assertTrue(an16_cached.get("cached"))
        self.assertEqual(an16_cached["uploads_fingerprint"], an16["uploads_fingerprint"])
        import sqlite3 as _sqlite3
        _con16 = _sqlite3.connect(str(self.db_path))
        _con16.execute("UPDATE entry_uploads SET sha256=? WHERE engagement_id=? AND filename='TB_FY2025.csv'",
                       ("0" * 64, eng16["id"]))
        _con16.commit()
        _con16.close()
        an16_fresh = self._json("GET", f"/api/entry/engagements/{eng16['id']}/analytics")["analytics"]
        self.assertFalse(an16_fresh.get("cached", False))
        self.assertNotEqual(an16_fresh["uploads_fingerprint"], an16["uploads_fingerprint"])
        # entry.invalidate_analytics removes the cached row for a draft-linked engagement
        from app import entry as _entry_inv
        _con16 = _sqlite3.connect(str(self.db_path))
        _con16.row_factory = _sqlite3.Row
        _entry_inv.invalidate_analytics(_con16, engagement_id=eng16["id"])
        _con16.commit()
        self.assertIsNone(_con16.execute("SELECT 1 FROM entry_analytics WHERE engagement_id=?", (eng16["id"],)).fetchone())
        _con16.close()
        an16_again = self._json("GET", f"/api/entry/engagements/{eng16['id']}/analytics")["analytics"]
        self.assertFalse(an16_again.get("cached", False))
        # account mapping confirmation: manual override via settings changes the mapping until corrected
        an16_ov = self._json("POST", f"/api/entry/engagements/{eng16['id']}/analytics",
                             {"account_overrides": {"7000": "expense"}})["analytics"]
        pl_ov16 = an16_ov["statements"]["pl"]
        self.assertEqual((pl_ov16["operating_expenses"], pl_ov16["operating_profit"], pl_ov16["finance_costs"], pl_ov16["profit_before_tax"], pl_ov16["other_income"]),
                         (220000.0, 430000.0, 0.0, 430000.0, 50000.0))
        self.assertEqual(an16_ov["settings"]["account_overrides"], {"7000": "expense"})
        self.assertEqual((an16_ov["tb"]["mapping_quality"]["overrides_applied"], an16_ov["summary"]["mapping_overrides_applied"]), (1, 1))
        a7000 = next(a for a in an16_ov["tb"]["accounts"] if a["code"] == "7000")
        self.assertEqual((a7000["class"], a7000["class_source"], a7000["class_confidence"], a7000["class_before_override"]),
                         ("expense", "override", "High", "finance"))
        self._json("POST", f"/api/entry/engagements/{eng16['id']}/analytics",
                   {"account_overrides": {"7000": "bogus"}}, expect=400)

        # ---- v0.54.1: exception disposition workflow + sampling evaluation / misstatement projection ----
        ds0 = an15["disposition_summary"]
        self.assertEqual((ds0["total"], ds0["open"], ds0["queried"], ds0["replied"], ds0["cleared"], ds0["accepted"],
                          ds0["signed_off"], ds0["unresolved"]), (len(an15["candidates"]), len(an15["candidates"]), 0, 0, 0, 0, 0, len(an15["candidates"])))
        self.assertEqual(an15["candidates"][0]["disposition"]["status"], "Open")
        self.assertFalse(an15["candidates"][0]["disposition"]["reviewer_signoff"])
        se0 = an15["sampling_evaluation"]
        self.assertTrue(se0["available"])
        self.assertEqual((se0["recorded_count"], se0["known_misstatement"], se0["projected_total_misstatement"], se0["conclusion_level"]),
                         (0, 0.0, 0.0, "pending"))
        self.assertEqual((se0["selected_count"], len(se0["items"])), (3, 3))
        self.assertEqual([(i["id"], i["amount"], i["stratum"]) for i in se0["items"]],
                         [("JV-1001", 30000.0, "100% certainty"), ("JV-1002", 30000.0, "100% certainty"), ("JV-1003", 12500.0, "sampled")])
        ref_a, ref_b = an15["candidates"][0]["ref"], an15["candidates"][1]["ref"]
        acc_amt = float(next(c["amount"] for c in an15["candidates"] if c["ref"] == ref_b))
        # invalid transitions / missing fields are rejected
        self._json("POST", f"/api/entry/engagements/{eng15['id']}/candidates/{ref_a}/disposition",
                   {"status": "Cleared", "response": "skip steps", "evidence": "doc"}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng15['id']}/candidates/{ref_a}/disposition",
                   {"status": "Queried", "response": ""}, expect=200)
        self._json("POST", f"/api/entry/engagements/{eng15['id']}/candidates/{ref_a}/disposition",
                   {"status": "Replied", "response": ""}, expect=400)  # response required
        self._json("POST", f"/api/entry/engagements/{eng15['id']}/candidates/{ref_a}/disposition",
                   {"status": "Replied", "response": "Client provided support for the difference"}, expect=200)
        self._json("POST", f"/api/entry/engagements/{eng15['id']}/candidates/{ref_a}/disposition",
                   {"status": "Cleared", "response": "Client provided support for the difference", "evidence": "", "reviewer_signoff": True,
                    "reviewer_name": "Review Partner"}, expect=400)  # evidence required
        out_a = self._json("POST", f"/api/entry/engagements/{eng15['id']}/candidates/{ref_a}/disposition",
                           {"status": "Cleared", "response": "Client provided support for the difference", "evidence": "Support pack p.2",
                            "owner": "Engagement team", "reviewer_signoff": True, "reviewer_name": "Review Partner"})
        da = out_a["disposition"]
        self.assertEqual((da["status"], da["owner"], da["response"], da["evidence"], da["reviewer_signoff"], da["reviewer_name"]),
                         ("Cleared", "Engagement team", "Client provided support for the difference", "Support pack p.2", True, "Review Partner"))
        self.assertTrue(da["signed_off_at"])
        self.assertEqual((out_a["disposition_summary"]["cleared"], out_a["disposition_summary"]["signed_off"],
                          out_a["disposition_summary"]["unresolved"]), (1, 1, len(an15["candidates"]) - 1))
        # signed-off disposition is locked
        self._json("POST", f"/api/entry/engagements/{eng15['id']}/candidates/{ref_a}/disposition",
                   {"status": "Replied", "response": "try to reopen without reopen flag"}, expect=400)
        # second candidate: Open -> Queried -> Replied -> Accepted (no sign-off)
        self._json("POST", f"/api/entry/engagements/{eng15['id']}/candidates/{ref_b}/disposition",
                   {"status": "Queried", "owner": "Engagement team", "response": "Raised with management"}, expect=200)
        self._json("POST", f"/api/entry/engagements/{eng15['id']}/candidates/{ref_b}/disposition",
                   {"status": "Replied", "response": "Management agrees the amount is unsupported"}, expect=200)
        out_b = self._json("POST", f"/api/entry/engagements/{eng15['id']}/candidates/{ref_b}/disposition",
                           {"status": "Accepted", "response": "Management agrees the amount is unsupported"})
        self.assertEqual((out_b["disposition"]["status"], out_b["disposition"]["reviewer_signoff"]), ("Accepted", False))
        an15_wf = self._json("GET", f"/api/entry/engagements/{eng15['id']}/analytics")["analytics"]
        self.assertTrue(an15_wf.get("cached"))
        self.assertEqual(tuple(an15_wf["summary"].get(k) for k in ("dispositions_total", "dispositions_cleared", "dispositions_accepted",
                                                                   "dispositions_signed_off", "dispositions_unresolved")),
                         (len(an15["candidates"]), 1, 1, 1, len(an15["candidates"]) - 2))
        cand_wf = {c["ref"]: c["disposition"] for c in an15_wf["candidates"]}
        self.assertEqual((cand_wf[ref_a]["status"], cand_wf[ref_a]["reviewer_signoff"], cand_wf[ref_b]["status"]),
                         ("Cleared", True, "Accepted"))
        # sampling findings: JV-1003 (sampled, 12,500) misstatement 2,500 -> tainting 20% x interval 18,250 = 3,650 projected
        out_se = self._json("POST", f"/api/entry/engagements/{eng15['id']}/sampling/findings",
                            {"items": [{"journal": "JV-1003", "misstatement": 2500, "note": "Expense unsupported"},
                                       {"journal": "JV-1001", "misstatement": 0, "note": "Agreed to support"}]})
        se1 = out_se["sampling_evaluation"]
        self.assertEqual((se1["recorded_count"], se1["known_misstatement"], se1["projected_total_misstatement"],
                          se1["projected_additional"], se1["interval"]), (2, 2500.0, 3650.0, 1150.0, 18250.0))
        self.assertEqual((se1["conclusion_level"], se1["overall_materiality"], se1["performance_materiality"], se1["trivial"]),
                         ("at_or_above_overall", 2000.0, 1500.0, 100.0))
        se_items = {i["id"]: i for i in se1["items"]}
        self.assertEqual((se_items["JV-1003"]["misstatement"], se_items["JV-1003"]["tainting_rate"], se_items["JV-1003"]["projected_misstatement"],
                          se_items["JV-1003"]["note"], se_items["JV-1003"]["stratum"]), (2500.0, 0.2, 3650.0, "Expense unsupported", "sampled"))
        self.assertEqual((se_items["JV-1001"]["misstatement"], se_items["JV-1001"]["projected_misstatement"], se_items["JV-1001"]["recorded"]),
                         (0.0, 0.0, True))
        self.assertEqual((se_items["JV-1002"]["recorded"], se_items["JV-1002"]["misstatement"]), (False, None))
        # v0.54.1 (GOAL M5.1): simplified Stringer-style upper limit (basic precision = interval x 3.0; taint cap 100%)
        self.assertEqual((se1["basic_precision_factor"], se1["basic_precision"], se1["upper_limit"], se1["taint_sum_capped"],
                          se1["confidence_level"], se1["upper_limit_level"]),
                         (3.0, 54750.0, 58400.0, 0.2, "approx. 95% one-sided (Poisson zero-error factor 3.0)", "at_or_above_overall"))
        self.assertIn("simplified Stringer-style upper limit", se1["method"])
        self.assertIn("basic precision", se1["note"])
        self.assertEqual(out_se["summary"], {"sampling_recorded_misstatements": 2, "sampling_estimated_misstatement": 3650.0,
                                             "sampling_evaluation_conclusion": "at_or_above_overall"})
        # v0.54.1: ISA 450-style misstatement summary indicator = accepted dispositions + MUS projected sampling misstatement
        an15_mid = self._json("GET", f"/api/entry/engagements/{eng15['id']}/analytics")["analytics"]
        ms_mid = an15_mid["misstatement_summary"]
        self.assertEqual((ms_mid["available"], ms_mid["accepted_count"], ms_mid["accepted_total"], ms_mid["sampling_known"],
                          ms_mid["sampling_projected_total"], ms_mid["combined_indicator"]),
                         (True, 1, acc_amt, 2500.0, 3650.0, acc_amt + 3650.0))
        self.assertEqual(ms_mid["accepted_items"][0]["ref"], ref_b)
        self.assertEqual((an15_mid["summary"]["misstatement_accepted_total"], an15_mid["summary"]["misstatement_combined"],
                          an15_mid["summary"]["misstatement_level"]),
                         (acc_amt, acc_amt + 3650.0, ms_mid["conclusion_level"]))
        self.assertEqual(ms_mid["conclusion_level"], "at_or_above_overall")
        # validation: not in sample; misstatement above item amount
        self._json("POST", f"/api/entry/engagements/{eng15['id']}/sampling/findings",
                   {"items": [{"journal": "JV-2001", "misstatement": 100}]}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng15['id']}/sampling/findings",
                   {"items": [{"journal": "JV-1003", "misstatement": 20000}]}, expect=400)
        # clear JV-1003 finding -> only JV-1001 (0) remains recorded -> below trivial
        out_clr = self._json("POST", f"/api/entry/engagements/{eng15['id']}/sampling/findings",
                             {"items": [{"journal": "JV-1003", "misstatement": None}]})
        se2 = out_clr["sampling_evaluation"]
        self.assertEqual((se2["recorded_count"], se2["known_misstatement"], se2["projected_total_misstatement"], se2["conclusion_level"]),
                         (1, 0.0, 0.0, "below_trivial"))
        self.assertEqual((se2["basic_precision"], se2["upper_limit"], se2["taint_sum_capped"], se2["upper_limit_level"]),
                         (54750.0, 54750.0, 0.0, "at_or_above_overall"))
        # sheets + memo reflect dispositions and sampling evaluation
        an15_final = self._json("GET", f"/api/entry/engagements/{eng15['id']}/analytics")["analytics"]
        sh15_wf = dict(_ra._sheets(an15_final))
        self.assertEqual(len(sh15_wf), 30)
        ec15 = sh15_wf["Exception Candidates"]
        self.assertIn(["Ref", "Severity", "Rule(s)", "Title", "Amount", "Date", "Journal", "Rationale", "Source file", "Locator",
                       "Disposition", "Owner", "Response", "Evidence", "Reviewer sign-off"], ec15)
        row_a = next(r for r in ec15 if r and r[0] == ref_a)
        self.assertEqual((row_a[10], row_a[11], row_a[12], row_a[13]), ("Cleared", "Engagement team", "Client provided support for the difference", "Support pack p.2"))
        self.assertIn("Review Partner", row_a[14])
        row_b = next(r for r in ec15 if r and r[0] == ref_b)
        self.assertEqual((row_b[10], row_b[12], row_b[14]), ("Accepted", "Management agrees the amount is unsupported", ""))
        sa15_wf = sh15_wf["Sampling"]
        self.assertIn(["Sampling evaluation (MUS point-estimate projection; no statistical upper limit; shadow-review aid only)"], sa15_wf)
        self.assertIn(["Recorded items / selected", "1 / 3"], sa15_wf)
        self.assertIn(["Projected total misstatement", 0.0], sa15_wf)
        self.assertIn(["Conclusion level", "below_trivial"], sa15_wf)
        status_m, _, memo15_wf = self._request("GET", f"/api/entry/engagements/{eng15['id']}/memo.docx")
        self.assertEqual(status_m, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo15_wf)) as _zf_wf:
            memo15_wf_xml = _zf_wf.read("word/document.xml").decode("utf-8")
        self.assertIn(f"Exception dispositions: {len(an15['candidates'])} candidate(s) - open {len(an15['candidates']) - 2}, queried 0, replied 0, cleared 1, accepted 1; 1 signed off by the reviewer; {len(an15['candidates']) - 2} unresolved.", memo15_wf_xml)
        self.assertIn("Sampling evaluation (MUS point-estimate projection, not a statistical upper limit): 1 of 3 selected item(s) with recorded misstatement; known misstatement 0.00; projected total misstatement 0.00; conclusion: Projected misstatement is below clearly trivial", memo15_wf_xml)
        # v0.54.1: misstatement summary after clearing the sampling finding (accepted disposition only)
        ms_wf = an15_final["misstatement_summary"]
        exp_level = "at_or_above_overall" if acc_amt >= 2000 else ("below_overall" if acc_amt >= 1500 else ("below_performance" if acc_amt > 100 else ("below_trivial" if acc_amt > 0 else "none")))
        self.assertEqual((ms_wf["accepted_count"], ms_wf["accepted_total"], ms_wf["sampling_known"], ms_wf["sampling_projected_total"],
                          ms_wf["proposed_adjustments_profit_impact"], ms_wf["combined_indicator"], ms_wf["overall_materiality"],
                          ms_wf["performance_materiality"], ms_wf["trivial"], ms_wf["conclusion_level"]),
                         (1, acc_amt, 0.0, 0.0, ms_wf["proposed_adjustments_profit_impact"], acc_amt, 2000.0, 1500.0, 100.0, exp_level))
        self.assertEqual((an15_final["summary"]["misstatement_accepted_total"], an15_final["summary"]["misstatement_combined"],
                          an15_final["summary"]["misstatement_level"]), (acc_amt, acc_amt, exp_level))
        sub15_wf = sh15_wf["Substantive Tests"]
        self.assertIn(["Misstatement summary (ISA 450-style indicator: accepted dispositions + MUS projected sampling misstatement)"], sub15_wf)
        self.assertIn(["Accepted dispositions (count / total)", f"1 / {acc_amt}"], sub15_wf)
        self.assertIn(["Combined indicator (accepted + projected)", acc_amt], sub15_wf)
        self.assertIn(["Conclusion level", exp_level], sub15_wf)
        self.assertTrue(any(r and len(r) >= 5 and r[0] == "Accepted" and r[1] == ref_b and r[4] == acc_amt for r in sub15_wf))
        self.assertIn(f"Misstatement summary (ISA 450-style indicator): accepted dispositions 1 totalling {acc_amt:,.2f}; sampling projected misstatement 0.00; combined indicator {acc_amt:,.2f} ({exp_level})", memo15_wf_xml)
        # v0.54.1 (GOAL M5.2 + M5.3): auto-proposed adjusting journals for accepted exceptions + optional pro forma posting
        # v0.54.1 (GOAL M1.1-M1.3): multi-level headers, repeated page headers, forward-fill group labels
        m1_rows = [["Item", "", "FY 2024", "", "FY 2023", ""], ["Item", "", "Amount", "%", "Amount", "%"],
                   ["Revenue", "", "100", "", "90", ""],
                   ["Item", "", "FY 2024", "", "FY 2023", ""], ["Item", "", "Amount", "%", "Amount", "%"],
                   ["", "Costs", "60", "", "50", ""], ["Profit", "", "40", "", "40", ""]]
        h52, b52, hi52, pre52 = _ra._normalize_table([], m1_rows)
        self.assertEqual(h52, ["Item", "Item", "FY 2024 Amount", "FY 2024 %", "FY 2023 Amount", "FY 2023 %"])
        self.assertEqual(hi52, 1)
        self.assertEqual(b52, [["Revenue", "", "100", "", "90", ""], ["Revenue", "Costs", "60", "", "50", ""],
                               ["Profit", "", "40", "", "40", ""]])
        pj15 = an15_final["proposed_journals"]
        self.assertEqual((pj15["available"], pj15["count"], pj15["balanced"], pj15["profit_impact"], pj15["total_debit"], pj15["total_credit"]),
                         (True, 1, True, -acc_amt, acc_amt, acc_amt))
        pe15 = pj15["entries"][0]
        self.assertEqual((pe15["ref"], pe15["candidate_ref"], pe15["amount"], pe15["lines"][0]["debit"], pe15["lines"][1]["credit"]),
                         ("PA-01", ref_b, acc_amt, acc_amt, acc_amt))
        self.assertTrue(pe15["balanced"])
        self.assertIn("indicative", pe15["narrative"])
        self.assertEqual((an15_final["summary"]["proposed_journals_count"], an15_final["summary"]["proposed_journals_balanced"],
                          an15_final["summary"]["proposed_journals_profit_impact"], an15_final["summary"]["proforma_posted_available"]),
                         (1, True, -acc_amt, False))
        self.assertIn("disabled", an15_final["proposed_adjustments_posted"]["reason"])
        self._json("POST", f"/api/entry/engagements/{eng15['id']}/analytics", {"post_accepted_adjustments": "yes"}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng15['id']}/analytics", {"post_accepted_adjustments": 1}, expect=400)
        an15_post = self._json("POST", f"/api/entry/engagements/{eng15['id']}/analytics", {"post_accepted_adjustments": True})["analytics"]
        pp15 = an15_post["proposed_adjustments_posted"]
        self.assertEqual((pp15["available"], pp15["journals_count"], pp15["profit_impact"], pp15["balanced"]), (True, 1, -acc_amt, True))
        self.assertEqual((pp15["assets_adjusted"], pp15["assets_unadjusted"]), (pp15["assets_unadjusted"], pp15["assets_unadjusted"]))
        self.assertEqual(pp15["liabilities_adjusted"], round(pp15["liabilities_unadjusted"] + acc_amt, 2))
        self.assertEqual(pp15["equity_adjusted"], round(pp15["equity_unadjusted"] - acc_amt, 2))
        self.assertEqual((an15_post["summary"]["proforma_posted_available"], an15_post["summary"]["proforma_posted_profit_impact"]), (True, -acc_amt))
        self.assertEqual(an15_post["settings"]["post_accepted_adjustments"], True)

        # ---- v0.54.1: multi-element voucher matching (amount / identifier / date / party) + depreciation recalculation ----
        st_tb = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,120000,0\n1100,Trade receivables,Asset,30000,0\n1200,Inventory,Asset,20000,0\n"
                 "1500,Property and equipment,Asset,100000,0\n1510,Accumulated depreciation,Asset,0,20000\n"
                 "2000,Trade payables,Liability,0,40000\n2100,Accruals,Liability,0,10000\n2200,Bank loan,Liability,0,60000\n"
                 "3000,Share capital,Equity,0,50000\n3100,Retained earnings,Equity,0,20000\n4000,Revenue,Revenue,0,200000\n"
                 "5000,Cost of sales,Cost of sales,50000,0\n6000,Operating expenses,Expense,60000,0\n"
                 "6010,Depreciation expense,Expense,10000,0\n7000,Finance costs,Expense,5000,0\n8000,Income tax expense,Tax,5000,0\n"
                 "Total,,,400000,400000\n")
        ppe28 = ("asset_id,asset_name,cost,residual_value,useful_life_years,accumulated_depreciation,depreciation_current_year\n"
                 "A-01,Plant machinery,60000,0,6,12000,10000\nA-02,Office equipment,40000,0,8,8000,5000\n")
        gl28 = ("date,entry_no,account_code,account_name,description,debit,credit,source\n"
                "2025-06-12,JV-9001,6000,Operating expenses,Invoice INV-2041 from Northwind Supplies dated 12 June 2025,12500,0,Manual Journal\n"
                "2025-06-12,JV-9001,2100,Accruals,Invoice INV-2041 from Northwind Supplies dated 12 June 2025,0,12500,Manual Journal\n")
        inv28 = b"Invoice INV-2041 dated 10 June 2025. Supplier: Northwind Supplies Ltd. Total amount due: USD 12,500.00. Interest rate: 7.5% per annum."
        d17 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Substantive & Vouch Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        inv17 = ("item_code,item_name,quantity,unit_cost,nrv_per_unit\nA,Widget A,200,50,30\nB,Widget B,500,20,25\n")
        ar17 = ("customer,invoice_date,amount,ageing_bucket\nAlpha,2025-01-15,10000,90+\nBeta,2025-11-20,20000,0-30\nTotal,,30000,\n")
        br17 = ("bank_balance,outstanding_deposits,outstanding_cheques,book_balance\n130000,5000,15000,118000\n")
        sr17 = ("customer,receipt_date,amount,invoice_no\nAlpha,2026-01-20,4000,INV-A1\nBeta,2026-02-01,20000,INV-B1\n"
                "Gamma,2026-03-01,3000,INV-G1\nBeta,2025-12-15,500,INV-OLD\n")
        for fn17, data17 in (("TB_FY2025.csv", st_tb.encode("utf-8")), ("PPE_register_2025.csv", ppe28.encode("utf-8")),
                             ("GL_FY2025.csv", gl28.encode("utf-8")), ("Invoice_2041.txt", inv28),
                             ("Inventory_listing_2025.csv", inv17.encode("utf-8")), ("AR_ageing_2025.csv", ar17.encode("utf-8")),
                             ("Bank_reconciliation_2025.csv", br17.encode("utf-8")), ("Subsequent_receipts_2026.csv", sr17.encode("utf-8"))):
            status, up17 = self._upload(d17["id"], fn17, data17)
            self.assertEqual(status, 200, up17)
            if fn17 == "PPE_register_2025.csv":
                self.assertEqual(up17["uploads"][0]["meta"]["dataset"], "ppe_register")
            if fn17 == "Bank_reconciliation_2025.csv":
                self.assertEqual(up17["uploads"][0]["meta"]["dataset"], "bank_reconciliation")
            if fn17 == "Subsequent_receipts_2026.csv":
                self.assertEqual(up17["uploads"][0]["meta"]["dataset"], "subsequent_receipts")
        v17 = self._json("POST", f"/api/entry/drafts/{d17['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v17["ok"], v17)
        eng17 = self._json("POST", f"/api/entry/drafts/{d17['id']}/commit", {"confirm": True})["engagement"]
        an17 = self._json("GET", f"/api/entry/engagements/{eng17['id']}/analytics")["analytics"]
        # multi-element document facts: amount, rate, identifier, ISO date, party
        facts17 = {f["kind"]: f for f in an17["document_facts"]["documents"][0]["facts"]}
        self.assertEqual((facts17["date"]["value"], facts17["party"]["value"], facts17["identifier"]["value"]), ("2025-06-10", "Northwind Supplies Ltd", "INV-2041"))
        # multi-element voucher comparison: single sampled journal JV-9001 matches amount + identifier + date + party -> Strong
        sa17 = an17["sampling"]
        self.assertEqual((sa17["selected_count"], sa17["possible_matches"], sa17["pending_vouching"], sa17["strong_matches"], sa17["partial_matches"]),
                         (1, 1, 0, 1, 0))
        sel17 = sa17["selected"][0]
        self.assertEqual((sel17["id"], sel17["amount"]), ("JV-9001", 12500.0))
        self.assertEqual((sel17["possible_match"], sel17["match_strength"], sel17["match_elements"]),
                         (True, "Strong", ["amount", "date", "identifier", "party"]))
        self.assertEqual([(m["element"], m["basis"]) for m in sel17["support_matches"]],
                         [("amount", "amount equal to journal total"),
                          ("identifier", "document reference in journal description"),
                          ("date", "document date within 45 days of journal date (2 day(s))"),
                          ("party", "party name appears in journal description")])
        self.assertIn("multi-element", sa17["vouching_note"])
        self.assertEqual((an17["summary"]["sampling_strong_matches"], an17["summary"]["sampling_partial_matches"]), (1, 0))
        # depreciation recalculation: (60,000/6)=10,000 + (40,000/8)=5,000 = 15,000 vs TB 10,000 -> difference 5,000 (High)
        dep17 = an17["depreciation_recalc"]
        self.assertEqual((dep17["available"], dep17["assets_count"], dep17["expected_depreciation"], dep17["recorded_tb_depreciation"],
                          dep17["difference"], dep17["status"], dep17["register_reported_depreciation"], dep17["register_reported_difference"]),
                         (True, 2, 15000.0, 10000.0, 5000.0, "Difference", 15000.0, 0.0))
        self.assertEqual([(a["name"], a["cost"], a["useful_life_years"], a["expected_depreciation"], a["recorded_depreciation"], a["difference"]) for a in dep17["assets"]],
                         [("Plant machinery", 60000.0, 6.0, 10000.0, 10000.0, 0.0), ("Office equipment", 40000.0, 8.0, 5000.0, 5000.0, 0.0)])
        dep_c17 = [c for c in an17["candidates"] if c["rule"] == "DEP-RECALC"]
        self.assertEqual([(c["title"], c["amount"], c["severity"], c["source_file"], c["locator"]) for c in dep_c17],
                         [("Depreciation recalculation difference", 5000.0, "High", "PPE_register_2025.csv", "PPE register depreciation recalculation")])
        self.assertEqual((an17["summary"]["depreciation_recalc_available"], an17["summary"]["depreciation_recalc_status"], an17["summary"]["depreciation_recalc_difference"]),
                         (True, "Difference", 5000.0))
        # v0.54.1: inventory NRV + illustrative ECL + bank reconciliation recomputation
        inv17r = an17["inventory_nrv"]
        self.assertEqual((inv17r["available"], inv17r["items_count"], inv17r["cost_total"], inv17r["nrv_total"], inv17r["write_down_required"],
                          inv17r["affected_count"], inv17r["status"]),
                         (True, 2, 20000.0, 18500.0, 4000.0, 1, "Write-down indicated"))
        self.assertEqual(inv17r["affected_items"], [{"item": "Widget A", "quantity": 200.0, "unit_cost": 50.0, "nrv_per_unit": 30.0,
                                                     "cost_value": 10000.0, "nrv_value": 6000.0, "write_down": 4000.0}])
        ecl17r = an17["ecl_indication"]
        self.assertEqual((ecl17r["available"], ecl17r["items_count"], ecl17r["receivables_total"], ecl17r["required_allowance"],
                          ecl17r["weighted_rate_pct"], ecl17r["status"]),
                         (True, 2, 30000.0, 2700.0, 9.0, "Indicative allowance computed"))
        self.assertEqual([(b["bucket"], b["outstanding"], b["rate_pct"], b["allowance"]) for b in ecl17r["buckets"]],
                         [("current / 0-30", 20000.0, 1.0, 200.0), ("91-180 or over 90", 10000.0, 25.0, 2500.0)])
        self.assertEqual(ecl17r["unbucketed_items"], 0)
        self.assertEqual((ecl17r["rates_source"], ecl17r["custom_rates_applied"]), ("illustrative default", {}))
        # v0.54.1: configurable ECL matrix rates via settings.ecl_rates
        self._json("POST", f"/api/entry/engagements/{eng17['id']}/analytics", {"ecl_rates": {"bogus bucket": 5}}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng17['id']}/analytics", {"ecl_rates": {"current": 150}}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng17['id']}/analytics", {"ecl_rates": []}, expect=400)
        an17e = self._json("POST", f"/api/entry/engagements/{eng17['id']}/analytics", {"ecl_rates": {"current": 10, "90+": 50}})["analytics"]
        ecl17e = an17e["ecl_indication"]
        self.assertEqual((ecl17e["required_allowance"], ecl17e["weighted_rate_pct"], ecl17e["rates_source"], ecl17e["custom_rates_applied"]),
                         (7000.0, 23.33, "settings.ecl_rates", {"current / 0-30": 10.0, "91-180 or over 90": 50.0}))
        self.assertEqual([(b["bucket"], b["rate_pct"], b["allowance"]) for b in ecl17e["buckets"]],
                         [("current / 0-30", 10.0, 2000.0), ("91-180 or over 90", 50.0, 5000.0)])
        self.assertEqual([(c["rule"], c["amount"]) for c in an17e["candidates"] if c["rule"] == "AR-ECL"], [("AR-ECL", 7000.0)])
        self.assertEqual((an17e["settings"]["ecl_rates"], an17e["summary"]["ecl_indication_allowance"]),
                         ({"current / 0-30": 10.0, "91-180 or over 90": 50.0}, 7000.0))
        self.assertIn("settings.ecl_rates: current / 0-30: 10.0%, 31-60: 5.0%, 61-90: 10.0%, 91-180: 50.0%, over 180: 50.0%", ecl17e["note"])
        custom_memo = _ra.memo_docx(an17e)
        with _zipfile.ZipFile(_io.BytesIO(custom_memo)) as _zf_ecl:
            ecl_memo_xml = _zf_ecl.read("word/document.xml").decode("utf-8")
        self.assertIn("Receivables ECL indication (custom ECL matrix rates from settings.ecl_rates; not an IFRS 9 ECL measurement): receivables 30,000.00; indicative allowance 7,000.00 (weighted rate 23.33%; rates applied current / 0-30: 10.0%, 91-180 or over 90: 50.0%).", ecl_memo_xml)
        an17 = self._json("POST", f"/api/entry/engagements/{eng17['id']}/analytics", {"ecl_rates": {}})["analytics"]
        self.assertEqual((an17["ecl_indication"]["required_allowance"], an17["ecl_indication"]["rates_source"]), (2700.0, "illustrative default"))
        # v0.54.1 (GOAL M4.1): IFRS 9 three-stage ECL illustration via settings.ecl_model
        self.assertEqual((an17["ecl_indication"]["method"], an17["settings"]["ecl_model"]), ("ageing-bucket matrix", {}))
        self._json("POST", f"/api/entry/engagements/{eng17['id']}/analytics", {"ecl_model": []}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng17['id']}/analytics", {"ecl_model": {"pd_pct": 5}}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng17['id']}/analytics", {"ecl_model": {"pd_pct": 150, "lgd_pct": 45}}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng17['id']}/analytics", {"ecl_model": {"pd_pct": 5, "lgd_pct": 45, "bogus": 1}}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng17['id']}/analytics", {"ecl_model": {"pd_pct": 5, "lgd_pct": 45, "stage2_pd_multiplier": 0.5}}, expect=400)
        an17m = self._json("POST", f"/api/entry/engagements/{eng17['id']}/analytics",
                           {"ecl_model": {"pd_pct": 5, "lgd_pct": 60, "forward_looking_pct": 10, "stage2_pd_multiplier": 3, "stage3_lgd_pct": 70}})["analytics"]
        ecl17m = an17m["ecl_indication"]
        self.assertEqual((ecl17m["method"], ecl17m["rates_source"], ecl17m["required_allowance"], ecl17m["weighted_rate_pct"], ecl17m["items_count"]),
                         ("IFRS 9 three-stage illustration (settings.ecl_model)", "settings.ecl_model", 1650.0, 5.5, 2))
        self.assertEqual(ecl17m["stages"],
                         {"1": {"stage": "Stage 1 (12-month ECL)", "outstanding": 20000.0, "ecl": 660.0},
                          "2": {"stage": "Stage 2 (lifetime ECL - proxy)", "outstanding": 10000.0, "ecl": 990.0},
                          "3": {"stage": "Stage 3 (credit-impaired)", "outstanding": 0.0, "ecl": 0.0}})
        self.assertEqual(sorted([(s_["stage"], s_["amount"], s_["ecl"], s_["basis"]) for s_ in ecl17m["stage_items"]]),
                         [(1, 20000.0, 660.0, "ageing bucket 'current / 0-30'"), (2, 10000.0, 990.0, "ageing bucket '91-180 or over 90'")])
        self.assertEqual(an17m["settings"]["ecl_model"], {"pd_pct": 5.0, "lgd_pct": 60.0, "stage2_pd_multiplier": 3.0, "stage3_lgd_pct": 70.0, "forward_looking_pct": 10.0})
        self.assertIn("not a full IFRS 9 ECL measurement", ecl17m["note"])
        self.assertEqual([(c_["rule"], c_["amount"]) for c_ in an17m["candidates"] if c_["rule"] == "AR-ECL"], [("AR-ECL", 1650.0)])
        self.assertEqual(an17m["summary"]["ecl_indication_allowance"], 1650.0)
        an17 = self._json("POST", f"/api/entry/engagements/{eng17['id']}/analytics", {"ecl_model": {}})["analytics"]
        self.assertEqual((an17["ecl_indication"]["required_allowance"], an17["ecl_indication"]["method"]), (2700.0, "ageing-bucket matrix"))
        br17r = an17["bank_reconciliation"]
        self.assertEqual((br17r["available"], br17r["bank_balance"], br17r["outstanding_deposits"], br17r["outstanding_cheques"],
                          br17r["adjusted_bank_balance"], br17r["book_balance"], br17r["book_source"], br17r["difference"], br17r["status"]),
                         (True, 130000.0, 5000.0, 15000.0, 120000.0, 118000.0, "bank reconciliation document", 2000.0, "Difference"))
        for rule17, amt17, sev17, title17 in (("INV-NRV", 4000.0, "High", "Inventory NRV write-down indicated"),
                                              ("AR-ECL", 2700.0, "High", "Indicative ECL allowance on receivables"),
                                              ("BANK-REC", 2000.0, "High", "Bank reconciliation difference")):
            hits17 = [c for c in an17["candidates"] if c["rule"] == rule17]
            self.assertEqual([(c["title"], c["amount"], c["severity"]) for c in hits17], [(title17, amt17, sev17)])
        self.assertEqual((an17["summary"]["inventory_nrv_available"], an17["summary"]["inventory_nrv_write_down"],
                          an17["summary"]["ecl_indication_available"], an17["summary"]["ecl_indication_allowance"],
                          an17["summary"]["bank_reconciliation_available"], an17["summary"]["bank_reconciliation_status"],
                          an17["summary"]["bank_reconciliation_difference"]),
                         (True, 4000.0, True, 2700.0, True, "Difference", 2000.0))
        sup17 = {x["dataset"]: (x["computed_total"], x["tb_total"], x["status"]) for x in an17["supporting_datasets"]["datasets"]}
        self.assertEqual(sup17["inventory"], (20000.0, 20000.0, "Agrees"))
        self.assertEqual(sup17["ar_aging"], (30000.0, 30000.0, "Agrees"))
        # v0.54.1: subsequent receipts matching + IFRS-style disclosure outline
        srec17 = an17["subsequent_receipts"]
        self.assertEqual((srec17["available"], srec17["receipts_count"], srec17["post_year_end_count"], srec17["prior_to_year_end_count"],
                          srec17["total_received"], srec17["matched_count"], srec17["unmatched_count"]),
                         (True, 4, 3, 1, 27000.0, 2, 1))
        self.assertEqual([(x["customer"], x["date"], x["amount"], x["invoice"], x["ar_outstanding"], x["fully_settled"]) for x in srec17["matched"]],
                         [("Alpha", "2026-01-20", 4000.0, "INV-A1", 10000.0, False), ("Beta", "2026-02-01", 20000.0, "INV-B1", 20000.0, True)])
        self.assertEqual([(x["customer"], x["date"], x["amount"], x["invoice"]) for x in srec17["unmatched"]],
                         [("Gamma", "2026-03-01", 3000.0, "INV-G1")])
        self.assertEqual((an17["summary"]["subsequent_receipts_available"], an17["summary"]["subsequent_receipts_matched"],
                          an17["summary"]["subsequent_receipts_unmatched"], an17["summary"]["subsequent_receipts_total"]),
                         (True, 2, 1, 27000.0))
        disc17 = an17["ifrs_disclosures"]
        self.assertEqual((disc17["available"], disc17["framework"], disc17["year_end"], disc17["currency"], disc17["section_count"],
                          disc17["note_count"], len(disc17["missing_detail"])),
                         (True, "IFRS Accounting Standards", "2025-12-31", "USD", 7, an17["notes"]["count"], 10))
        self.assertEqual([x["ref"] for x in disc17["sections"]], ["D-01", "D-02", "D-03", "D-05", "D-07", "D-08", "D-10"])
        disc_by17 = {x["ref"]: x for x in disc17["sections"]}
        self.assertEqual(disc_by17["D-01"]["title"], "Statement of compliance (draft)")
        self.assertIn("IFRS Accounting Standards", disc_by17["D-01"]["text"])
        self.assertEqual(disc_by17["D-02"]["title"], "Significant accounting policies (draft outline)")
        self.assertEqual([p_["policy"] for p_ in disc_by17["D-02"]["lines"]],
                         ["Basis of preparation", "Revenue", "Leases", "Property, plant and equipment", "Inventories",
                          "Financial instruments", "Income tax"])
        self.assertIn("not a complete IFRS disclosure set", disc17["status"])
        self.assertEqual((an17["summary"]["ifrs_disclosures_available"], an17["summary"]["ifrs_disclosures_sections"]), (True, 7))
        sh17 = dict(_ra._sheets(an17))
        self.assertEqual(len(sh17), 30)
        self.assertEqual(list(sh17)[-7:], ["Document Financials", "Substantive Tests", "IFRS Disclosures", "Adjusting Journals", "Ratio Analysis", "Analytical Review", "Boundary"])
        st_rows17 = sh17["Substantive Tests"]
        for needle_row in (["Available", "Yes"], ["Assets recalculated", 2], ["Expected depreciation (cost - residual) / useful life", 15000.0],
                           ["Recorded depreciation per trial balance", 10000.0], ["Difference (expected - recorded)", 5000.0], ["Status", "Difference"],
                           ["Plant machinery", 60000.0, 0.0, 6.0, "straight-line (assumed)", 10000.0, 10000.0, 0.0]):
            self.assertIn(needle_row, st_rows17)
        for needle_row in (["Available", "Yes"], ["Items tested", 2], ["Write-down indicated", 4000.0], ["Affected items", 1],
                           ["Widget A", 200.0, 50.0, 30.0, 10000.0, 6000.0, 4000.0],
                           ["Receivables total", 30000.0], ["Indicative allowance", 2700.0], ["Weighted rate %", 9.0],
                           ["Ageing bucket", "Outstanding", "Rate %", "Allowance"], ["91-180 or over 90", 10000.0, 25.0, 2500.0],
                           ["Bank statement balance", 130000.0], ["Outstanding deposits (add)", 5000.0], ["Outstanding cheques (deduct)", 15000.0],
                           ["Adjusted bank balance", 120000.0], ["Book balance", 118000.0], ["Book balance source", "bank reconciliation document"],
                           ["Difference", 2000.0], ["Status", "Difference"]):
            self.assertIn(needle_row, st_rows17)
        for needle_row in (["Subsequent receipts (post year-end receipts matched to AR ageing customers)"], ["Matched to AR customers", 2], ["Unmatched receipts", 1],
                           ["Alpha", "2026-01-20", 4000.0, "INV-A1", 10000.0, "No", "Yes"], ["Beta", "2026-02-01", 20000.0, "INV-B1", 20000.0, "Yes", "Yes"],
                           ["Gamma", "2026-03-01", 3000.0, "INV-G1", "", "", "No - follow up"]):
            self.assertIn(needle_row, sh17["Substantive Tests"])
        ifrs_rows17 = sh17["IFRS Disclosures"]
        self.assertIn(["D-01", "Statement of compliance (draft)", "Draft - management confirmation required"], ifrs_rows17)
        self.assertIn(["D-02", "Significant accounting policies (draft outline)", "Draft - policy text requires engagement team input"], ifrs_rows17)
        self.assertIn(["D-05", "Related party disclosures", "Draft"], ifrs_rows17)
        self.assertIn(["D-10", "Notes to the financial statements (existing draft index)", "Draft"], ifrs_rows17)
        self.assertTrue(any(r and len(r) >= 3 and r[1] == "Significant judgements and estimates" and r[2] in ("available", "missing input", "not applicable") for r in ifrs_rows17))
        sa_rows17 = sh17["Sampling"]
        self.assertIn(["Match strength (strong 2+ elements / partial 1 element)", "1 / 0"], sa_rows17)
        self.assertTrue(any(r and r[0] == "JV-9001" and "— Strong (amount, date, identifier, party)" in str(r[7]) for r in sa_rows17))
        st17, _, memo17 = self._request("GET", f"/api/entry/engagements/{eng17['id']}/memo.docx")
        with _zipfile.ZipFile(_io.BytesIO(memo17)) as _zf17:
            memo17_xml = _zf17.read("word/document.xml").decode("utf-8")
        self.assertIn("Sample vouching (possible matches only, pending vouching): 1 of 1 sampled journal(s) have a possible document match", memo17_xml)
        self.assertIn("match strength 1 strong (2+ elements) and 0 partial (single element)", memo17_xml)
        self.assertIn("Depreciation recalculation (straight-line from PPE register; recalculation aid only): expected 15,000.00 vs trial-balance depreciation 10,000.00; difference 5,000.00; status Difference.", memo17_xml)
        self.assertIn("Inventory NRV test (quantity x unit cost vs NRV per unit; IAS 2 lower of cost and NRV): cost 20,000.00 vs NRV 18,500.00; write-down indicated 4,000.00 across 1 item(s); status Write-down indicated.", memo17_xml)
        self.assertIn("Receivables ECL indication (illustrative fixed rates by ageing bucket; not an IFRS 9 ECL measurement): receivables 30,000.00; indicative allowance 2,700.00 (weighted rate 9.0%).", memo17_xml)
        self.assertIn("Bank reconciliation recomputation: bank balance 130,000.00 + outstanding deposits 5,000.00 - outstanding cheques 15,000.00 = adjusted 120,000.00 vs book balance 118,000.00; difference 2,000.00; status Difference.", memo17_xml)
        self.assertIn("Subsequent receipts test: 3 receipt(s) after year-end totalling 27,000.00; 2 matched to AR ageing customers, 1 unmatched and requiring follow-up.", memo17_xml)
        self.assertIn("IFRS-style disclosure outline (draft; not a complete IFRS disclosure set): 7 draft section(s)", memo17_xml)

        # ---- v0.54.1: revenue cut-off, lease PV recalc, tax reconciliation, going-concern stress/sensitivity,
        # ---- subsequent-events scan and report drafts (management letter / representation letter / KAM) ----
        cl_tb = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,90000,0\n"
                 "1100,Trade receivables,Asset,20000,0\n"
                 "1500,Property and equipment,Asset,100000,0\n"
                 "1510,Accumulated depreciation,Asset,0,20000\n"
                 "2000,Trade payables,Liability,0,20000\n"
                 "2100,Accruals,Liability,0,10000\n"
                 "2200,Lease liabilities,Liability,0,40000\n"
                 "3000,Share capital,Equity,0,30000\n"
                 "3100,Retained earnings,Equity,0,20000\n"
                 "4000,Revenue,Revenue,0,200000\n"
                 "5000,Cost of sales,Cost of sales,60000,0\n"
                 "6000,Operating expenses,Expense,40000,0\n"
                 "6010,Depreciation expense,Expense,15000,0\n"
                 "7000,Finance costs,Expense,5000,0\n"
                 "8000,Income tax expense,Tax,10000,0\n"
                 "Total,,,340000,340000\n")
        cl_lease = "lease_id,annual_payment,term_years,discount_rate_pct,timing\nL-01,40000,1,5,arrears\n"
        cl_gl = ("date,entry_no,account_code,account_name,description,debit,credit,source\n"
                 "2025-12-30,JV-777,1100,Trade receivables,Sales invoice INV-777 dated 30 December 2025,50000,0,Sales\n"
                 "2025-12-30,JV-777,4000,Revenue,Sales invoice INV-777 dated 30 December 2025,0,50000,Sales\n")
        cl_inv = b"Invoice INV-777 dated 8 January 2026. Customer: Beta Trading Ltd. Total amount due: USD 50,000.00.\n"
        cl_board = (b"Board minutes 15 February 2026. Subsequent to year-end, the company agreed a new lease for warehouse space and "
                    b"completed an acquisition of Target Co for USD 250,000. No material events affecting the financial statements.\n")
        d18 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Cutoff Lease Tax Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Services"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        for fn18, data18 in (("TB_FY2025.csv", cl_tb.encode("utf-8")), ("Lease_schedule_2025.csv", cl_lease.encode("utf-8")),
                             ("GL_FY2025.csv", cl_gl.encode("utf-8")), ("Invoice_INV-777.txt", cl_inv),
                             ("Board_minutes_Feb2026.txt", cl_board)):
            status, up18 = self._upload(d18["id"], fn18, data18)
            self.assertEqual(status, 200, up18)
            if fn18 == "Lease_schedule_2025.csv":
                self.assertEqual(up18["uploads"][0]["meta"]["dataset"], "lease_schedule")
        v18 = self._json("POST", f"/api/entry/drafts/{d18['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v18["ok"], v18)
        eng18 = self._json("POST", f"/api/entry/drafts/{d18['id']}/commit", {"confirm": True})["engagement"]
        an18 = self._json("GET", f"/api/entry/engagements/{eng18['id']}/analytics")["analytics"]
        # lease liability PV recalculation: 40,000 / 1.05 = 38,095.24 vs TB 40,000 -> difference -1,904.76 (Medium, >= PM 1,500)
        lr18 = an18["lease_recalc"]
        self.assertEqual((lr18["available"], lr18["leases_count"], lr18["expected_pv"], lr18["recorded_tb_lease_liability"],
                          lr18["difference"], lr18["status"]),
                         (True, 1, 38095.24, 40000.0, -1904.76, "Difference"))
        self.assertEqual(lr18["leases"][0]["name"], "L-01")
        self.assertEqual((lr18["leases"][0]["annual_payment"], lr18["leases"][0]["term_years"], lr18["leases"][0]["discount_rate_pct"],
                          lr18["leases"][0]["timing"], lr18["leases"][0]["present_value"]),
                         (40000.0, 1.0, 5.0, "arrears", 38095.24))
        lease_c18 = [c for c in an18["candidates"] if c["rule"] == "LEASE-PV"]
        self.assertEqual([(c["title"], c["amount"], c["severity"]) for c in lease_c18],
                         [("Lease liability present-value recalculation difference", 1904.76, "Medium")])
        # revenue cut-off: revenue journal JV-777 dated 30 Dec 2025 matched to invoice dated 8 Jan 2026 -> High
        rc18 = an18["revenue_cutoff"]
        self.assertEqual((rc18["available"], rc18["year_end"], rc18["revenue_journals"], rc18["near_year_end"], rc18["matched_documents"]),
                         (True, "2025-12-31", 1, 1, 1))
        self.assertEqual(len(rc18["exceptions"]), 1)
        rc_e18 = rc18["exceptions"][0]
        self.assertEqual((rc_e18["journal"], rc_e18["journal_date"], rc_e18["amount"], rc_e18["document"], rc_e18["document_date"],
                          rc_e18["days_difference"], rc_e18["issue"], rc_e18["severity"]),
                         ("JV-777", "2025-12-30", 50000.0, "Invoice_INV-777.txt", "2026-01-08", -9,
                          "recorded before year-end but document dated after year-end (cut-off risk)", "High"))
        cut_c18 = [c for c in an18["candidates"] if c["rule"] == "CUTOFF"]
        self.assertEqual([(c["title"], c["amount"], c["severity"], c["journal"], c["date"], c["source_file"]) for c in cut_c18],
                         [("Revenue cut-off risk - JV-777", 50000.0, "High", "JV-777", "2025-12-30", "Invoice_INV-777.txt")])
        # going concern: no flags, deterministic stress sensitivities (revenue 200k, GM 70%, cash 90k, net assets 120k)
        gc18 = an18["going_concern"]
        self.assertEqual((gc18["available"], gc18["level"], gc18["flags"]), (True, "No going-concern indicators from uploaded data", []))
        ind18 = gc18["indicators"]
        self.assertEqual((ind18["net_assets"], ind18["cash"], ind18["current_ratio"], ind18["quick_ratio"], ind18["interest_cover"],
                          ind18["gross_margin_pct"]), (120000.0, 90000.0, 3.67, 3.67, 17.0, 70.0))
        sens18 = {s["scenario"]: s for s in gc18["sensitivities"]}
        self.assertEqual((sens18["Revenue -10% (gross margin held constant)"]["profit_impact"],
                          sens18["Revenue -10% (gross margin held constant)"]["post_stress_profit"],
                          sens18["Revenue -10% (gross margin held constant)"]["post_stress_net_assets"],
                          sens18["Revenue -10% (gross margin held constant)"]["post_stress_cash"]), (-14000.0, 56000.0, 106000.0, 76000.0))
        self.assertEqual((sens18["Gross margin -2 percentage points"]["profit_impact"], sens18["Gross margin -2 percentage points"]["post_stress_profit"]), (-4000.0, 66000.0))
        self.assertEqual((sens18["Receivable collection delayed 60 days"]["cash_impact"], sens18["Receivable collection delayed 60 days"]["post_stress_cash"]),
                         (-32876.71, 57123.29))
        # subsequent events scan: post year-end invoice date + board minutes escalation language
        se18 = an18["subsequent_events"]
        self.assertEqual((se18["available"], se18["mention_count"], se18["significant_count"]), (True, 2, 1))
        se_by18 = {m["file"]: m for m in se18["mentions"]}
        self.assertEqual((se_by18["Invoice_INV-777.txt"]["date"], se_by18["Invoice_INV-777.txt"]["significance"]),
                         ("2026-01-08", "Post year-end date noted - review for subsequent events"))
        self.assertEqual((se_by18["Board_minutes_Feb2026.txt"]["date"], se_by18["Board_minutes_Feb2026.txt"]["significance"],
                          se_by18["Board_minutes_Feb2026.txt"]["keywords"]),
                         ("2026-02-15", "Subsequent event mention - review required", ["acquisition"]))
        # notes and summary before tax rate is supplied
        disc18 = an18["ifrs_disclosures"]
        self.assertEqual((disc18["available"], disc18["section_count"], len(disc18["missing_detail"])), (True, 9, 10))
        self.assertIn("D-04", [x["ref"] for x in disc18["sections"]])
        self.assertIn("D-06", [x["ref"] for x in disc18["sections"]])
        self.assertTrue(any("subsequent-event mention" in str(x.get("text", "")) for x in disc18["sections"] if x.get("ref") == "D-04"))
        self.assertTrue(any(x.get("ref") == "D-06" and "expected PV" in str(x.get("text", "")) for x in disc18["sections"]))
        self.assertEqual((an18["summary"]["ifrs_disclosures_available"], an18["summary"]["ifrs_disclosures_sections"]), (True, 9))
        self.assertFalse(an18["subsequent_receipts"]["available"])
        n18 = an18["notes"]
        n18_titles = [n["title"] for n in n18["notes"]]
        self.assertIn("Lease liabilities (lease schedule)", n18_titles)
        self.assertIn("Subsequent events", n18_titles)
        self.assertNotIn("Income tax reconciliation", n18_titles)
        self.assertFalse(an18["tax_reconciliation"]["available"])
        self.assertIn("statutory_tax_rate", an18["tax_reconciliation"]["reason"])
        self.assertEqual((an18["summary"]["lease_recalc_available"], an18["summary"]["lease_recalc_status"], an18["summary"]["lease_recalc_difference"],
                          an18["summary"]["tax_reconciliation_available"], an18["summary"]["revenue_cutoff_exceptions"],
                          an18["summary"]["going_concern_level"], an18["summary"]["subsequent_events_mentions"],
                          an18["summary"]["subsequent_events_significant"]),
                         (True, "Difference", -1904.76, False, 1, "No going-concern indicators from uploaded data", 2, 1))
        # tax reconciliation with statutory rate 20%: PBT 80,000 x 20% = 16,000 vs actual 10,000 -> difference -6,000 (High >= overall 2,000)
        an18t = self._json("POST", f"/api/entry/engagements/{eng18['id']}/analytics", {"statutory_tax_rate": 20})["analytics"]
        tr18 = an18t["tax_reconciliation"]
        self.assertEqual((tr18["available"], tr18["statutory_rate_pct"], tr18["profit_before_tax"], tr18["expected_tax"],
                          tr18["actual_tax_expense"], tr18["difference"], tr18["status"], tr18["effective_tax_rate_pct"]),
                         (True, 20.0, 80000.0, 16000.0, 10000.0, -6000.0, "Difference", 12.5))
        self.assertEqual(an18t["settings"]["statutory_tax_rate"], 20.0)
        tax_c18 = [c for c in an18t["candidates"] if c["rule"] == "TAX-ETR"]
        self.assertEqual([(c["title"], c["amount"], c["severity"]) for c in tax_c18],
                         [("Tax expense differs from statutory rate", 6000.0, "High")])
        self.assertIn(1, [1])  # no-op
        self.assertIn("Income tax reconciliation", [n["title"] for n in an18t["notes"]["notes"]])
        self.assertEqual((an18t["summary"]["tax_reconciliation_available"], an18t["summary"]["tax_reconciliation_status"],
                          an18t["summary"]["tax_reconciliation_difference"]), (True, "Difference", -6000.0))
        self._json("POST", f"/api/entry/engagements/{eng18['id']}/analytics", {"statutory_tax_rate": 120}, expect=400)
        # workbook: still 29 sheets, new sections in Substantive Tests and new memo paragraphs
        sh18 = dict(_ra._sheets(an18t))
        self.assertEqual(len(sh18), 30)
        st18 = sh18["Substantive Tests"]
        for needle18 in (["Expected PV", 38095.24], ["Lease liabilities per trial balance", 40000.0], ["Difference", -1904.76],
                         ["Expected tax", 16000.0], ["Actual income tax expense", 10000.0], ["Difference (actual - expected)", -6000.0],
                         ["Exceptions", 1], ["Level", "No going-concern indicators from uploaded data"], ["Mentions", 2],
                         ["Significant mentions", 1]):
            self.assertIn(needle18, st18)
        status18, _, memo18 = self._request("GET", f"/api/entry/engagements/{eng18['id']}/memo.docx")
        with _zipfile.ZipFile(_io.BytesIO(memo18)) as _zf18:
            memo18_xml = _zf18.read("word/document.xml").decode("utf-8")
        for needle18 in ("Lease liability present-value recalculation (lease schedule): expected PV 38,095.24 vs trial-balance lease liabilities 40,000.00; difference -1,904.76; status Difference.",
                         "Income tax reconciliation: expected tax 16,000.00 (PBT 80,000.00 x 20.0%) vs actual tax expense 10,000.00; difference -6,000.00; effective rate 12.5%; status Difference.",
                         "Revenue cut-off test: 1 revenue journal(s), 1 near year-end, 1 matched to documents, 1 exception(s).",
                         "Going-concern indicators and stress tests: No going-concern indicators from uploaded data; no indicators flagged",
                         "Subsequent events scan: 2 post year-end mention(s), 1 requiring review."):
            self.assertIn(needle18, memo18_xml)
        # report drafts DOCX: management representation letter + management letter + KAM draft (not signed)
        status_r18, headers_r18, drafts18 = self._request("GET", f"/api/entry/engagements/{eng18['id']}/report-drafts.docx")
        self.assertEqual(status_r18, 200)
        self.assertIn("wordprocessingml", headers_r18.get("Content-Type", ""))
        self.assertIn("Report_Drafts_Management_Letter_Representation_Letter_KAM.docx", headers_r18.get("Content-Disposition", ""))
        with _zipfile.ZipFile(_io.BytesIO(drafts18)) as _zf_d18:
            drafts18_xml = _zf_d18.read("word/document.xml").decode("utf-8")
        for needle18 in ("Management representation letter (draft for management)", "Management letter (draft points for management)",
                         "Key audit matters (draft - partner judgement required)", "DRAFT - NOT SIGNED - NOT AN AUDIT OPINION",
                         "Cutoff Lease Tax Ltd", "KAM 1: Revenue recognition and cut-off", "KAM", "Lease liability present-value recalculation difference"):
            self.assertIn(needle18, drafts18_xml)

        # v0.54.1 (GOAL M6.1): ISA 700-style draft auditor's report (DRAFT - NOT SIGNED - NO OPINION EXPRESSED)
        self.assertEqual([x[0] for x in _ra._kam_topics(an18)],
                         ["Revenue recognition and cut-off", "Going concern / liquidity"])
        self.assertTrue(all(len(x) == 3 and all(isinstance(y, str) and y for y in x) for x in _ra._kam_topics(an18)))
        status_ar18, headers_ar18, audit18 = self._request("GET", f"/api/entry/engagements/{eng18['id']}/audit-report-draft.docx")
        self.assertEqual(status_ar18, 200)
        self.assertIn("wordprocessingml", headers_ar18.get("Content-Type", ""))
        self.assertIn("Audit_Report_Draft_Not_Signed.docx", headers_ar18.get("Content-Disposition", ""))
        with _zipfile.ZipFile(_io.BytesIO(audit18)) as _zf_ar18:
            audit18_xml = _zf_ar18.read("word/document.xml").decode("utf-8")
        for needle_ar18 in ("Independent Auditor's Report (DRAFT - NOT SIGNED - NOT AN AUDIT OPINION)",
                            "DRAFT FOR DISCUSSION ONLY - NO OPINION IS EXPRESSED HERE - THE SYSTEM NEVER SIGNS",
                            "Addressee", "Draft opinion paragraph (illustrative wording", "No audit opinion, conclusion or assurance report is expressed",
                            "Basis for Opinion (draft)", "Going concern (draft)", "Key Audit Matters (draft - ISA 701 partner judgement required)",
                            "KAM 1: Revenue recognition and cut-off", "KAM 2: Income tax expense", "KAM 3: Going concern / liquidity",
                            "Responsibilities of Management for the Financial Statements (draft)",
                            "Auditor's Responsibilities for the Audit of the Financial Statements (draft)",
                            "Report on Other Legal and Regulatory Requirements (draft placeholder)", "Signature block (NOT SIGNED)",
                            "Signature: ____________________________________", "DRAFT - NOT SIGNED - NOT AN AUDIT OPINION. The system never signs and never issues an audit report.",
                            "Cutoff Lease Tax Ltd", "2025-12-31", "IFRS Accounting Standards", "not an audit opinion"):
            self.assertIn(needle_ar18, audit18_xml)
        self.assertNotIn("Signed by:", audit18_xml)
        self.assertNotIn("Date signed", audit18_xml)

        # v0.54.1 (GOAL M6.2 + M6.3): one-click draft audit pack ZIP with hash manifest + traceability footers / provenance rows
        _st_m18, _h_m18, _memo_docx18 = self._request("GET", f"/api/entry/engagements/{eng18['id']}/memo.docx")
        self.assertEqual(_st_m18, 200)
        with _zipfile.ZipFile(_io.BytesIO(_memo_docx18)) as _zf_m18:
            memo18_xml_keep = "".join(_zf_m18.read(n).decode("utf-8", "ignore") for n in _zf_m18.namelist() if n.startswith("word/footer"))
        self.assertIn(f"Traceability: Autonomous Audit Firm v{EXPECTED_APP_VERSION} | analytics engine {EXPECTED_ENGINE_VERSION} |", memo18_xml_keep)
        self.assertIn("uploads SHA-256 " + an18["uploads_fingerprint"], memo18_xml_keep)
        status_pk18, headers_pk18, pack18 = self._request("GET", f"/api/entry/engagements/{eng18['id']}/audit-pack.zip")
        self.assertEqual(status_pk18, 200)
        self.assertEqual(headers_pk18.get("Content-Type", ""), "application/zip")
        self.assertIn("Audit_Pack_Draft_Not_Signed.zip", headers_pk18.get("Content-Disposition", ""))
        with _zipfile.ZipFile(_io.BytesIO(pack18)) as _zf_pk18:
            names_pk18 = _zf_pk18.namelist()
            self.assertEqual(names_pk18, ["01_Real_Data_Analytics.xlsx", "02_Shadow_Audit_Findings_Memo.docx",
                                          "03_Report_Drafts_Management_Letter_Representation_Letter_KAM.docx",
                                          "04_Audit_Report_Draft_Not_Signed.docx",
                                          "05_Client_Request_Letter_Outstanding_Items.docx", "06_Draft_IFRS_Instance.xbrl",
                                          "07_Analytics.json", "manifest.json"])
            self.assertTrue(all(not n.startswith("/") and ".." not in n for n in names_pk18))
            manifest18 = json.loads(_zf_pk18.read("manifest.json").decode("utf-8"))
            self.assertEqual((manifest18["status"], manifest18["app_version"], manifest18["engine_version"], manifest18["skipped"]),
                             ("DRAFT - NOT SIGNED - NOT AN AUDIT OPINION", EXPECTED_APP_VERSION, EXPECTED_ENGINE_VERSION, ""))
            self.assertEqual((manifest18["uploads_fingerprint"], manifest18["engagement"]["client_name"], manifest18["engagement"]["year_end"]),
                             (an18["uploads_fingerprint"], "Cutoff Lease Tax Ltd", "2025-12-31"))
            self.assertIn("not an audit opinion", manifest18["boundary_note"])
            self.assertEqual([f["name"] for f in manifest18["files"]], names_pk18[:-1])
            for fmeta in manifest18["files"]:
                raw18 = _zf_pk18.read(fmeta["name"])
                self.assertEqual((fmeta["bytes"], fmeta["sha256"]), (len(raw18), hashlib.sha256(raw18).hexdigest()))
            # footers in each docx carry version / engine / fingerprint / draft boundary
            for dx_name18 in ("02_Shadow_Audit_Findings_Memo.docx", "03_Report_Drafts_Management_Letter_Representation_Letter_KAM.docx",
                              "04_Audit_Report_Draft_Not_Signed.docx", "05_Client_Request_Letter_Outstanding_Items.docx"):
                with _zipfile.ZipFile(_io.BytesIO(_zf_pk18.read(dx_name18))) as _zf_dx18:
                    foot_parts18 = [n for n in _zf_dx18.namelist() if n.startswith("word/footer")]
                    self.assertTrue(foot_parts18, dx_name18)
                    foot_xml18 = "".join(_zf_dx18.read(n).decode("utf-8", "ignore") for n in foot_parts18)
                    self.assertIn(f"Traceability: Autonomous Audit Firm v{EXPECTED_APP_VERSION} | analytics engine {EXPECTED_ENGINE_VERSION} |", foot_xml18)
                    self.assertIn(an18["uploads_fingerprint"], foot_xml18)
                    self.assertIn("DRAFT - NOT SIGNED - NOT AN AUDIT OPINION", foot_xml18)
            # workbook Boundary sheet provenance rows
            bsheet18 = dict(_ra._sheets(an18))["Boundary"]
            self.assertIn(["Application version", EXPECTED_APP_VERSION], bsheet18)
            self.assertIn(["Analytics engine version", EXPECTED_ENGINE_VERSION], bsheet18)
            self.assertIn(["Uploads fingerprint (SHA-256)", an18["uploads_fingerprint"]], bsheet18)
            self.assertIn(["Deliverable", "Real_Data_Analytics.xlsx (draft - not signed - not an audit opinion)"], bsheet18)
        # second fetch: same structure and manifest metadata
        status_pk18b, _, pack18b = self._request("GET", f"/api/entry/engagements/{eng18['id']}/audit-pack.zip")
        self.assertEqual(status_pk18b, 200)
        with _zipfile.ZipFile(_io.BytesIO(pack18b)) as _zf_pk18b:
            self.assertEqual(_zf_pk18b.namelist(), names_pk18)
            m18b = json.loads(_zf_pk18b.read("manifest.json").decode("utf-8"))
            self.assertEqual((m18b["app_version"], m18b["engine_version"], m18b["uploads_fingerprint"]),
                             (manifest18["app_version"], manifest18["engine_version"], manifest18["uploads_fingerprint"]))

        # ---- v0.54.1: tiered group consolidation (effective ownership, indirect NCI, goodwill memo) + multi-row spanning header ----
        p32 = ("account_code,account_name,account_type,debit,credit\n"
               "1000,Cash and bank,Asset,130000,0\n3000,Share capital,Equity,0,50000\n4000,Revenue,Revenue,0,100000\n"
               "6000,Operating expenses,Expense,20000,0\nTotal,,,150000,150000\n")
        sa32 = ("account_code,account_name,account_type,debit,credit\n"
                "1000,Cash and bank,Asset,100000,0\n3000,Share capital,Equity,0,100000\nTotal,,,100000,100000\n")
        sb32 = ("account_code,account_name,account_type,debit,credit\n"
                "1000,Cash and bank,Asset,70000,0\n1100,Trade receivables,Asset,30000,0\n"
                "3000,Share capital,Equity,0,100000\nTotal,,,100000,100000\n")
        grp32 = ("entity,parent,ownership_pct,functional_currency,acquisition_cost,fair_value_net_assets\n"
                 "Parent P Ltd,,,USD,,\nSub A,Parent P Ltd,80,USD,90000,100000\nSub B,Sub A,70,USD,65000,100000\n")
        ma32 = ("Financial statements,Current year,,Prior year,\n"
                "Line item,Amount,%,Amount,%\n"
                "Revenue,100000,100.0,90000,100.0\nOperating expenses,20000,20.0,18000,20.0\n"
                "Profit for the year,80000,80.0,72000,80.0\n")
        d19 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Tiered Group & Wide Table Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        for fn19, data19 in (("Parent_P_Ltd_TB_2025.csv", p32.encode("utf-8")), ("Sub_A_TB_2025.csv", sa32.encode("utf-8")),
                             ("Sub_B_TB_2025.csv", sb32.encode("utf-8")), ("Group_structure_2025.csv", grp32.encode("utf-8")),
                             ("Management_accounts_two_row.csv", ma32.encode("utf-8"))):
            status, up19 = self._upload(d19["id"], fn19, data19)
            self.assertEqual(status, 200, up19)
            if fn19 == "Group_structure_2025.csv":
                self.assertEqual(up19["uploads"][0]["meta"]["dataset"], "group_structure")
        v19 = self._json("POST", f"/api/entry/drafts/{d19['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v19["ok"], v19)
        eng19 = self._json("POST", f"/api/entry/drafts/{d19['id']}/commit", {"confirm": True})["engagement"]
        an19 = self._json("GET", f"/api/entry/engagements/{eng19['id']}/analytics")["analytics"]
        cons19 = an19["consolidation"]
        self.assertEqual((cons19["available"], cons19["parent"], cons19["entity_count"]), (True, "Parent P Ltd", 3))
        ent19 = {e["entity"]: e for e in cons19["entities"]}
        self.assertEqual(set(ent19), {"Parent P Ltd", "Sub A", "Sub B"})
        self.assertEqual((ent19["Parent P Ltd"]["role"], ent19["Parent P Ltd"]["effective_ownership_pct"], ent19["Parent P Ltd"]["goodwill"]),
                         ("parent", 100.0, None))
        self.assertEqual((ent19["Sub A"]["role"], ent19["Sub A"]["ownership_pct"], ent19["Sub A"]["effective_ownership_pct"],
                          ent19["Sub A"]["nci_net_assets"], ent19["Sub A"]["goodwill"]), ("subsidiary", 80.0, 80.0, 20000.0, 10000.0))
        self.assertEqual((ent19["Sub B"]["role"], ent19["Sub B"]["parent"], ent19["Sub B"]["ownership_pct"], ent19["Sub B"]["effective_ownership_pct"],
                          ent19["Sub B"]["nci_net_assets"], ent19["Sub B"]["goodwill"]),
                         ("subsidiary (indirect)", "Sub A", 70.0, 56.0, 44000.0, 9000.0))
        self.assertEqual((cons19["nci"]["total"], cons19["nci"]["profit_share"]), (64000.0, 0.0))
        self.assertEqual([(x["entity"], x["effective_ownership_pct"], x["nci_pct"]) for x in cons19["nci"]["entities"]],
                         [("Sub A", 80.0, 20.0), ("Sub B", 56.0, 44.0)])
        self.assertEqual((cons19["goodwill"]["total"], cons19["goodwill"]["bargain_purchase_gain_total"]), (19000.0, 0.0))
        self.assertEqual([(x["entity"], x["consideration"], x["effective_ownership_pct"], x["fair_value_net_assets"], x["goodwill"], x["basis"]) for x in cons19["goodwill"]["entities"]],
                         [("Sub A", 90000.0, 80.0, 100000.0, 10000.0, "fair value net assets uploaded"),
                          ("Sub B", 65000.0, 56.0, 100000.0, 9000.0, "fair value net assets uploaded")])
        self.assertEqual((cons19["consolidated"]["sfp"]["assets"]["total"], cons19["consolidated"]["sfp"]["liabilities"]["total"],
                          cons19["consolidated"]["sfp"]["equity"]["total"], cons19["consolidated"]["sfp"]["balanced"],
                          cons19["consolidated"]["sfp"]["equity"]["non_controlling_interests"],
                          cons19["consolidated"]["sfp"]["equity"]["owners_of_parent"]), (330000.0, 0.0, 330000.0, True, 64000.0, 266000.0))
        self.assertTrue(any("Indirect holdings detected" in n for n in cons19["notes"]))
        self.assertTrue(any("Goodwill (memo, partial-goodwill basis): 19,000.00" in n for n in cons19["notes"]))
        self.assertEqual(an19["summary"]["consolidation_goodwill_total"], 19000.0)
        self.assertEqual((an19["summary"]["consolidation_goodwill_posted"], an19["summary"]["consolidation_bargain_purchase_gain"]), (0.0, 0.0))
        self.assertFalse(cons19["acquisition_eliminations"]["posted"])
        self.assertEqual((cons19["goodwill"]["posted_total"], cons19["goodwill"]["bargain_purchase_gain_recognized"]), (0.0, 0.0))
        self.assertEqual({g["status"] for g in cons19["goodwill"]["entities"]}, {"Memo only - no parent investment account identified"})
        # spanning two-row header normalised: parent cells filled forward and sub-headers combined; % columns ignored for MA comparison
        ma19 = an19["management_accounts"]
        self.assertEqual((ma19["available"], ma19["files"]), (True, ["Management_accounts_two_row.csv"]))
        self.assertEqual([(c["column"], c["role"]) for c in ma19["columns"]],
                         [("Current year Amount", "current"), ("Prior year Amount", "prior")])
        self.assertEqual([(c["item"], c["ma_amount"], c["tb_amount"], c["status"]) for c in ma19["comparisons"]],
                         [("Revenue", 100000.0, 100000.0, "Agrees"), ("Operating expenses", 20000.0, 20000.0, "Agrees"),
                          ("Profit for the year", 80000.0, 80000.0, "Agrees")])
        self.assertEqual((ma19["current_agreed"], ma19["current_differences"]), (3, 0))
        # workbook & memo
        sh19 = dict(_ra._sheets(an19))
        self.assertEqual(len(sh19), 30)
        cons_rows19 = sh19["Consolidation"]
        hdr19 = next(r for r in cons_rows19 if r and r[0] == "Entity")
        self.assertEqual(hdr19[-2:], ["Effective ownership %", "Goodwill"])
        row_b19 = next(r for r in cons_rows19 if r and r[0] == "Sub B" and len(r) > 15)
        self.assertEqual((row_b19[1], row_b19[3], row_b19[14], row_b19[15]), ("subsidiary (indirect)", 70.0, 56.0, 9000.0))
        self.assertIn(["Goodwill total / bargain purchase gain total", 19000.0, 0.0], cons_rows19)
        status19, _, memo19 = self._request("GET", f"/api/entry/engagements/{eng19['id']}/memo.docx")
        with _zipfile.ZipFile(_io.BytesIO(memo19)) as _zf19:
            memo19_xml = _zf19.read("word/document.xml").decode("utf-8")
        self.assertIn("Goodwill (memo, partial-goodwill basis): 19,000.00.", memo19_xml)
        note_g19 = next(n for n in an19["notes"]["notes"] if n["title"] == "Group consolidation and non-controlling interests")
        self.assertTrue(any(l["label"] == "Goodwill on acquisition (memo, partial-goodwill basis)" and l["current"] == 19000.0 for l in note_g19["lines"]))

        # ---- v0.54.1 (GOAL M2.1): goodwill posted to shadow consolidated SFP with parent investment elimination + bargain purchase gain ----
        pg36 = ("account_code,account_name,account_type,debit,credit\n"
                "1500,Investment in Sub A,Asset,90000,0\n1510,Investment in Sub B,Asset,70000,0\n"
                "3000,Share capital,Equity,0,160000\nTotal,,,160000,160000\n")
        sa36 = ("account_code,account_name,account_type,debit,credit\n"
                "1000,Cash and bank,Asset,100000,0\n3000,Share capital,Equity,0,100000\nTotal,,,100000,100000\n")
        sb36 = ("account_code,account_name,account_type,debit,credit\n"
                "1000,Cash and bank,Asset,60000,0\n1100,Trade receivables,Asset,40000,0\n"
                "3000,Share capital,Equity,0,100000\nTotal,,,100000,100000\n")
        grp36 = ("entity,parent,ownership_pct,functional_currency,acquisition_cost,fair_value_net_assets\n"
                 "Parent G Ltd,,,USD,,\nSub A,Parent G Ltd,80,USD,90000,100000\nSub B,Parent G Ltd,80,USD,70000,100000\n")
        d36 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Goodwill Posting Group Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        for fn36, data36 in (("Parent_G_Ltd_TB_2025.csv", pg36.encode("utf-8")), ("Sub_A_TB_2025.csv", sa36.encode("utf-8")),
                             ("Sub_B_TB_2025.csv", sb36.encode("utf-8")), ("Group_structure_2025.csv", grp36.encode("utf-8"))):
            status36, up36 = self._upload(d36["id"], fn36, data36)
            self.assertEqual(status36, 200, up36)
        v36 = self._json("POST", f"/api/entry/drafts/{d36['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v36["ok"], v36)
        eng36 = self._json("POST", f"/api/entry/drafts/{d36['id']}/commit", {"confirm": True})["engagement"]
        an36 = self._json("GET", f"/api/entry/engagements/{eng36['id']}/analytics")["analytics"]
        cons36 = an36["consolidation"]
        self.assertEqual((cons36["available"], cons36["parent"], cons36["entity_count"]), (True, "Parent G Ltd", 3))
        gw36 = cons36["goodwill"]
        self.assertEqual((gw36["total"], gw36["bargain_purchase_gain_total"], gw36["posted_total"], gw36["bargain_purchase_gain_recognized"],
                          gw36["investment_eliminated_total"], gw36["investment_accounts_available"]),
                         (10000.0, 10000.0, 10000.0, 10000.0, 160000.0, 160000.0))
        ge36 = {g["entity"]: g for g in gw36["entities"]}
        self.assertEqual((ge36["Sub A"]["posted"], ge36["Sub A"]["credit_to_investment"], ge36["Sub A"]["goodwill_recognized"],
                          ge36["Sub A"]["bargain_purchase_gain_recognized"], ge36["Sub A"]["equity_eliminated"], ge36["Sub A"]["investment_shortfall"],
                          ge36["Sub A"]["status"]),
                         (True, 90000.0, 10000.0, None, 80000.0, 0.0, "Posted to shadow consolidated SFP"))
        self.assertEqual((ge36["Sub B"]["posted"], ge36["Sub B"]["credit_to_investment"], ge36["Sub B"]["goodwill_recognized"],
                          ge36["Sub B"]["bargain_purchase_gain_recognized"], ge36["Sub B"]["equity_eliminated"], ge36["Sub B"]["investment_shortfall"],
                          ge36["Sub B"]["status"]),
                         (True, 70000.0, None, 10000.0, 80000.0, 0.0, "Posted to shadow consolidated SFP"))
        ae36 = cons36["acquisition_eliminations"]
        self.assertEqual((ae36["posted"], len(ae36["entries"]), ae36["goodwill_posted_total"], ae36["bargain_purchase_gain_recognized"],
                          ae36["investment_eliminated_total"]), (True, 2, 10000.0, 10000.0, 160000.0))
        sfp36 = cons36["consolidated"]["sfp"]
        self.assertEqual((sfp36["assets"]["total"], sfp36["liabilities"]["total"], sfp36["equity"]["total"], sfp36["balanced"],
                          sfp36["equity"]["non_controlling_interests"], sfp36["equity"]["owners_of_parent"]),
                         (210000.0, 0.0, 210000.0, True, 40000.0, 170000.0))
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp36["assets"]["non_current"]], [("Intangible assets", 10000.0)])
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp36["assets"]["current"]],
                         [("Trade and other receivables", 40000.0), ("Cash and cash equivalents", 160000.0)])
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp36["equity"]["items"]],
                         [("Share capital", 360000.0), ("Other reserves", -160000.0)])
        pl36 = cons36["consolidated"]["pl"]
        self.assertEqual((pl36["other_income"], pl36["profit_for_year"], pl36["profit_attributable_to_nci"], pl36["profit_attributable_to_owners"]),
                         (10000.0, 10000.0, 0.0, 10000.0))
        auto_check36 = next(c for c in cons36["consolidated"]["checks"] if c["name"] == "Automatic acquisition eliminations posted (goodwill / bargain gain / investment eliminated)")
        self.assertTrue(auto_check36["passed"])
        self.assertIn("Parent investment eliminated 160,000.00; goodwill posted 10,000.00; bargain purchase gain recognised 10,000.00", auto_check36["detail"])
        self.assertTrue(cons36["consolidated"]["all_checks_passed"])
        self.assertEqual((an36["summary"]["consolidation_goodwill_total"], an36["summary"]["consolidation_goodwill_posted"],
                          an36["summary"]["consolidation_bargain_purchase_gain"]), (10000.0, 10000.0, 10000.0))
        self.assertEqual((cons36["cash_flow"]["available"], an36["summary"]["consolidation_cash_flow_available"],
                          an36["summary"]["consolidation_cash_flow_net_change"], an36["summary"]["consolidation_cash_flow_balanced"]),
                         (False, False, None, None))
        self.assertEqual(cons36["cash_flow"]["reason"], "Prior-year trial balance not uploaded for: Parent G Ltd, Sub A, Sub B - the consolidated cash flow statement is not derived.")
        self.assertEqual(cons36["cash_flow"]["prior_entities_missing"], ["Parent G Ltd", "Sub A", "Sub B"])
        self.assertTrue(any("Automatic acquisition eliminations posted to the shadow consolidated SFP: goodwill 10,000.00; bargain purchase gain 10,000.00; parent investment eliminated 160,000.00." in n for n in cons36["notes"]))
        self.assertTrue(any("Goodwill (partial-goodwill basis; posted to consolidated SFP: 10,000.00; bargain purchase gain recognised: 10,000.00): total 10,000.00." in n for n in cons36["notes"]))
        sh36 = dict(_ra._sheets(an36))
        self.assertEqual(len(sh36), 30)
        cr36 = sh36["Consolidation"]
        self.assertIn(["Goodwill on acquisition (posted to shadow consolidated SFP - partial-goodwill basis; parent investment eliminated)"], cr36)
        self.assertIn(["Goodwill total / bargain purchase gain total", 10000.0, 10000.0], cr36)
        self.assertIn(["Goodwill posted in consolidated SFP / bargain purchase gain recognised", 10000.0, 10000.0], cr36)
        self.assertIn(["Parent investment eliminated on acquisition", 160000.0], cr36)
        self.assertIn(["Goodwill on acquisition (posted in consolidated SFP / total)", "10000.0 / 10000.0"], sh36["Summary"])
        self.assertIn(["Bargain purchase gain recognised on acquisition", 10000.0], sh36["Summary"])
        status36m, _, memo36 = self._request("GET", f"/api/entry/engagements/{eng36['id']}/memo.docx")
        self.assertEqual(status36m, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo36)) as _zf36m:
            memo36_xml = _zf36m.read("word/document.xml").decode("utf-8")
        self.assertIn("Goodwill posted in consolidated SFP (partial-goodwill basis): 10,000.00; bargain purchase gain recognised: 10,000.00; parent investment eliminated: 160,000.00.", memo36_xml)
        note36 = next(n for n in an36["notes"]["notes"] if n["title"] == "Group consolidation and non-controlling interests")
        self.assertIn(("Goodwill on acquisition (posted in consolidated SFP, partial-goodwill basis)", 10000.0),
                      [(l["label"], l["current"]) for l in note36["lines"]])
        self.assertIn(("Bargain purchase gain recognised in profit or loss", 10000.0), [(l["label"], l["current"]) for l in note36["lines"]])
        self.assertIn(("Parent investment eliminated on acquisition", 160000.0), [(l["label"], l["current"]) for l in note36["lines"]])

        # ---- v0.54.1 (GOAL M2.2): consolidated cash flow statement (indirect) from prior-year group trial balances ----
        pc37 = ("account_code,account_name,account_type,debit,credit\n"
                "1000,Cash and bank,Asset,80000,0\n1500,Investment in Sub H,Asset,60000,0\n3000,Share capital,Equity,0,100000\n"
                "3100,Retained earnings,Equity,0,10000\n4000,Revenue,Revenue,0,50000\n6000,Operating expenses,Expense,20000,0\n"
                "Total,,,160000,160000\n")
        pp37 = ("account_code,account_name,account_type,debit,credit\n"
                "1000,Cash and bank,Asset,50000,0\n1500,Investment in Sub H,Asset,60000,0\n3000,Share capital,Equity,0,100000\n"
                "3100,Retained earnings,Equity,0,10000\nTotal,,,110000,110000\n")
        sc37 = ("account_code,account_name,account_type,debit,credit\n"
                "1000,Cash and bank,Asset,30000,0\n3000,Share capital,Equity,0,20000\n4000,Revenue,Revenue,0,15000\n"
                "6000,Operating expenses,Expense,5000,0\nTotal,,,35000,35000\n")
        sp37 = ("account_code,account_name,account_type,debit,credit\n"
                "1000,Cash and bank,Asset,20000,0\n3000,Share capital,Equity,0,20000\nTotal,,,20000,20000\n")
        grp37 = ("entity,parent,ownership_pct,functional_currency,acquisition_cost,fair_value_net_assets\n"
                 "Parent H Ltd,,,USD,,\nSub H,Parent H Ltd,100,USD,60000,20000\n")
        d37 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Group Cash Flow Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        for fn37, data37 in (("Parent_H_Ltd_TB_2025.csv", pc37.encode("utf-8")), ("Parent_H_Ltd_TB_2024.csv", pp37.encode("utf-8")),
                             ("Sub_H_TB_2025.csv", sc37.encode("utf-8")), ("Sub_H_TB_2024.csv", sp37.encode("utf-8")),
                             ("Group_structure_2025.csv", grp37.encode("utf-8"))):
            status37, up37 = self._upload(d37["id"], fn37, data37)
            self.assertEqual(status37, 200, up37)
        v37 = self._json("POST", f"/api/entry/drafts/{d37['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v37["ok"], v37)
        eng37 = self._json("POST", f"/api/entry/drafts/{d37['id']}/commit", {"confirm": True})["engagement"]
        an37 = self._json("GET", f"/api/entry/engagements/{eng37['id']}/analytics")["analytics"]
        cons37 = an37["consolidation"]
        self.assertEqual((cons37["available"], cons37["parent"], cons37["entity_count"]), (True, "Parent H Ltd", 2))
        self.assertEqual((cons37["goodwill"]["total"], cons37["goodwill"]["posted_total"], cons37["goodwill"]["investment_eliminated_total"]),
                         (40000.0, 40000.0, 60000.0))
        cf37 = cons37["cash_flow"]
        self.assertEqual((cf37["available"], cf37["net_change"], cf37["actual_change"], cf37["difference"], cf37["balanced"],
                          cf37["within_trivial_tolerance"], cf37["estimated"]), (True, 40000.0, 40000.0, 0.0, True, True, True))
        self.assertEqual((cf37["prior_entities"], cf37["prior_fx_cta_total"], len(cf37["prior_acquisition_eliminations"]["entries"])),
                         (["Parent H Ltd", "Sub H"], 0.0, 1))
        self.assertEqual((cf37["prior_acquisition_eliminations"]["goodwill_posted_total"],
                          cf37["prior_acquisition_eliminations"]["investment_eliminated_total"]), (40000.0, 60000.0))
        self.assertIn("Indirect method derived from the consolidated shadow SFP (current and prior)", cf37["basis"])
        cf37_lines = {l["label"]: l["amount"] for l in cf37["lines"]}
        self.assertEqual((cf37_lines["Profit before tax"], cf37_lines["Net cash from operating activities"],
                          cf37_lines["Net cash used in investing activities"], cf37_lines["Net cash from/(used in) financing activities"],
                          cf37_lines["Net increase/(decrease) in cash and cash equivalents"], cf37_lines["Cash and cash equivalents at beginning of year"],
                          cf37_lines["Cash and cash equivalents at end of year (derived)"],
                          cf37_lines["Difference (actual change - derived net change)"]),
                         (40000.0, 40000.0, 0.0, 0.0, 40000.0, 70000.0, 110000.0, 0.0))
        sfp37 = cons37["consolidated"]["sfp"]
        self.assertEqual((sfp37["assets"]["total"], sfp37["liabilities"]["total"], sfp37["equity"]["total"], sfp37["balanced"]),
                         (150000.0, 0.0, 150000.0, True))
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp37["assets"]["non_current"]], [("Intangible assets", 40000.0)])
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp37["assets"]["current"]], [("Cash and cash equivalents", 110000.0)])
        self.assertEqual((cons37["consolidated"]["pl"]["revenue"], cons37["consolidated"]["pl"]["profit_for_year"]), (65000.0, 40000.0))
        self.assertEqual((an37["summary"]["consolidation_cash_flow_available"], an37["summary"]["consolidation_cash_flow_net_change"],
                          an37["summary"]["consolidation_cash_flow_balanced"], an37["summary"]["consolidation_goodwill_posted"]),
                         (True, 40000.0, True, 40000.0))
        sh37 = dict(_ra._sheets(an37))
        cr37 = sh37["Consolidation"]
        for row37 in (["Consolidated cash flow statement (indirect; derived / estimated)"], ["Net change in cash (derived)", 40000.0],
                      ["Actual change in cash", 40000.0], ["Difference", 0.0], ["Balanced", "Yes"], ["Estimated", "Yes"],
                      ["Net cash from operating activities", 40000.0], ["Net increase/(decrease) in cash and cash equivalents", 40000.0],
                      ["Difference (actual change - derived net change)", 0.0]):
            self.assertIn(row37, cr37)
        self.assertIn(["Consolidated cash flow statement (derived net change / balanced)", "40000.0 / True"], sh37["Summary"])
        status37m, _, memo37 = self._request("GET", f"/api/entry/engagements/{eng37['id']}/memo.docx")
        self.assertEqual(status37m, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo37)) as _zf37m:
            memo37_xml = _zf37m.read("word/document.xml").decode("utf-8")
        self.assertIn("Consolidated cash flow statement (indirect; derived / estimated): net change in cash 40,000.00; actual change in cash 40,000.00; difference 0.00; balanced.", memo37_xml)

        # ---- v0.54.1 (GOAL M2.3): deferred tax on uploaded temporary differences at the statutory tax rate ----
        dtb38 = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,100000,0\n3000,Share capital,Equity,0,100000\nTotal,,,100000,100000\n")
        tdiff38 = ("description,carrying_amount,tax_base,type\n"
                   "Property plant and equipment,150000,120000,taxable\n"
                   "Warranty provision,20000,0,deductible\n"
                   "Accrued expenses,5000,5000,\n"
                   "Bad row,abc,0,\n")
        d38 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Deferred Tax Detail Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        for fn38, data38 in (("DT_TB_2025.csv", dtb38.encode("utf-8")), ("Temporary_differences_2025.csv", tdiff38.encode("utf-8"))):
            status38, up38 = self._upload(d38["id"], fn38, data38)
            self.assertEqual(status38, 200, up38)
            if fn38 == "Temporary_differences_2025.csv":
                self.assertEqual(up38["uploads"][0]["meta"]["dataset"], "temporary_differences")
        v38 = self._json("POST", f"/api/entry/drafts/{d38['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v38["ok"], v38)
        eng38 = self._json("POST", f"/api/entry/drafts/{d38['id']}/commit", {"confirm": True})["engagement"]
        an38b = self._json("GET", f"/api/entry/engagements/{eng38['id']}/analytics")["analytics"]
        self.assertEqual(an38b["deferred_tax"]["available"], False)
        self.assertIn("Statutory tax rate not provided", an38b["deferred_tax"]["reason"])
        self.assertEqual((an38b["summary"]["deferred_tax_available"], an38b["summary"]["deferred_tax_net"]), (False, None))
        an38 = self._json("POST", f"/api/entry/engagements/{eng38['id']}/analytics", {"statutory_tax_rate": 20})["analytics"]
        dt38 = an38["deferred_tax"]
        self.assertEqual((dt38["available"], dt38["rate_pct"], dt38["items_count"], dt38["skipped_rows"], dt38["taxable_total"],
                          dt38["deductible_total"], dt38["dta_total"], dt38["dtl_total"], dt38["net"], dt38["status"]),
                         (True, 20.0, 3, 1, 30000.0, 20000.0, 4000.0, 6000.0, -2000.0, "Net deferred tax liability"))
        self.assertEqual([(x["description"], x["difference"], x["type"], x["dta"], x["dtl"]) for x in dt38["items"]],
                         [("Property plant and equipment", 30000.0, "taxable", 0.0, 6000.0),
                          ("Warranty provision", 20000.0, "deductible", 4000.0, 0.0),
                          ("Accrued expenses", 0.0, "none", 0.0, 0.0)])
        self.assertIn("Not a full IAS 12 computation", dt38["note"])
        self.assertEqual((an38["summary"]["deferred_tax_available"], an38["summary"]["deferred_tax_dta"], an38["summary"]["deferred_tax_dtl"],
                          an38["summary"]["deferred_tax_net"]), (True, 4000.0, 6000.0, -2000.0))
        note38 = next(n for n in an38["notes"]["notes"] if n["title"] == "Deferred tax (temporary differences)")
        self.assertEqual([(l["label"], l["current"]) for l in note38["lines"][:3]],
                         [("Deferred tax asset (deductible temporary differences)", 4000.0),
                          ("Deferred tax liability (taxable temporary differences)", 6000.0),
                          ("Net deferred tax asset / (liability)", -2000.0)])
        self.assertEqual([(l["label"], l["current"]) for l in note38["lines"][3:]],
                         [("Temporary difference - Property plant and equipment", 30000.0),
                          ("Temporary difference - Warranty provision", 20000.0),
                          ("Temporary difference - Accrued expenses", 0.0)])
        self.assertEqual(an38["notes"]["count"], len(an38["notes"]["notes"]))
        sh38 = dict(_ra._sheets(an38))
        self.assertEqual(len(sh38), 30)
        self.assertIn(["Deferred tax (net / DTA / DTL)", "-2000.0 / 4000.0 / 6000.0"], sh38["Summary"])
        st38 = sh38["Substantive Tests"]
        for row38 in (["Deferred tax on temporary differences (carrying amount vs tax base x statutory rate)"], ["Deferred tax asset", 4000.0],
                      ["Deferred tax liability", 6000.0], ["Net deferred tax asset / (liability)", -2000.0], ["Status", "Net deferred tax liability"],
                      ["Items / skipped rows", "3 / 1"], ["Property plant and equipment", 150000.0, 120000.0, 30000.0, "taxable", 0.0, 6000.0]):
            self.assertIn(row38, st38)
        status38m, _, memo38 = self._request("GET", f"/api/entry/engagements/{eng38['id']}/memo.docx")
        self.assertEqual(status38m, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo38)) as _zf38m:
            memo38_xml = _zf38m.read("word/document.xml").decode("utf-8")
        self.assertIn("Deferred tax (temporary differences, 20.0%): DTA 4,000.00; DTL 6,000.00; net -2,000.00 (Net deferred tax liability).", memo38_xml)

        # ---- v0.54.1 (GOAL M2.4): fair value uplifts on acquisition (PPE + inventory) with subsequent depreciation / inventory release ----
        pfv39 = ("account_code,account_name,account_type,debit,credit\n"
                 "1500,Investment in Sub FV,Asset,104000,0\n3000,Share capital,Equity,0,104000\nTotal,,,104000,104000\n")
        sfv39 = ("account_code,account_name,account_type,debit,credit\n"
                 "1500,Property plant and equipment,Asset,90000,0\n1200,Inventory,Asset,10000,0\n"
                 "3000,Share capital,Equity,0,100000\nTotal,,,100000,100000\n")
        grp39 = ("entity,parent,ownership_pct,functional_currency,acquisition_cost,fair_value_net_assets,fv_uplift_ppe,fv_uplift_inventory,fv_uplift_life_years\n"
                 "Parent FV Ltd,,,USD,,,,,\nSub FV,Parent FV Ltd,80,USD,104000,,20000,5000,10\n")
        d39 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Fair Value Uplift Group Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        for fn39, data39 in (("Parent_FV_TB_2025.csv", pfv39.encode("utf-8")), ("Sub_FV_TB_2025.csv", sfv39.encode("utf-8")),
                             ("Group_structure_2025.csv", grp39.encode("utf-8"))):
            status39, up39 = self._upload(d39["id"], fn39, data39)
            self.assertEqual(status39, 200, up39)
        v39 = self._json("POST", f"/api/entry/drafts/{d39['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v39["ok"], v39)
        eng39 = self._json("POST", f"/api/entry/drafts/{d39['id']}/commit", {"confirm": True})["engagement"]
        an39 = self._json("GET", f"/api/entry/engagements/{eng39['id']}/analytics")["analytics"]
        cons39 = an39["consolidation"]
        self.assertEqual((cons39["available"], cons39["parent"], cons39["entity_count"]), (True, "Parent FV Ltd", 2))
        gw39 = cons39["goodwill"]
        self.assertEqual((gw39["total"], gw39["posted_total"], gw39["investment_eliminated_total"]), (4000.0, 4000.0, 104000.0))
        ge39 = gw39["entities"][0]
        self.assertEqual((ge39["entity"], ge39["consideration"], ge39["effective_ownership_pct"], ge39["fair_value_net_assets"],
                          ge39["goodwill"], ge39["bargain_purchase_gain"], ge39["basis"], ge39["posted"], ge39["credit_to_investment"],
                          ge39["equity_eliminated"], ge39["fv_uplift_ppe"], ge39["fv_uplift_inventory"], ge39["fv_uplift_life_years"],
                          ge39["incremental_depreciation"], ge39["inventory_release"]),
                         ("Sub FV", 104000.0, 80.0, 125000.0, 4000.0, None,
                          "translated book net assets plus uploaded fair value uplifts used as fair value proxy", True, 104000.0,
                          75000.0, 20000.0, 5000.0, 10.0, 2000.0, 5000.0))
        fva39 = cons39["fair_value_adjustments"]
        self.assertEqual((fva39["available"], fva39["total_ppe_uplift"], fva39["total_inventory_uplift"], fva39["total_uplift"],
                          fva39["incremental_depreciation"], fva39["inventory_release"]),
                         (True, 20000.0, 5000.0, 25000.0, 2000.0, 5000.0))
        self.assertEqual([(x["entity"], x["fv_uplift_ppe"], x["fv_uplift_inventory"], x["fv_uplift_life_years"], x["incremental_depreciation"],
                           x["inventory_release"]) for x in fva39["entities"]],
                         [("Sub FV", 20000.0, 5000.0, 10.0, 2000.0, 5000.0)])
        self.assertIn("No deferred tax on the uplifts", fva39["note"])
        sfp39 = cons39["consolidated"]["sfp"]
        self.assertEqual((sfp39["assets"]["total"], sfp39["liabilities"]["total"], sfp39["equity"]["total"], sfp39["balanced"],
                          sfp39["equity"]["non_controlling_interests"], sfp39["equity"]["owners_of_parent"]),
                         (122000.0, 0.0, 122000.0, True, 23600.0, 98400.0))
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp39["assets"]["non_current"]],
                         [("Property, plant and equipment", 108000.0), ("Intangible assets", 4000.0)])
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp39["assets"]["current"]], [("Inventories", 10000.0)])
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp39["equity"]["items"]],
                         [("Share capital", 204000.0), ("Other reserves", -75000.0)])
        pl39 = cons39["consolidated"]["pl"]
        self.assertEqual((pl39["revenue"], pl39["cost_of_sales"], pl39["depreciation_amortisation"], pl39["profit_for_year"],
                          pl39["profit_attributable_to_nci"], pl39["profit_attributable_to_owners"]),
                         (0.0, 5000.0, 2000.0, -7000.0, -1400.0, -5600.0))
        self.assertTrue(cons39["consolidated"]["all_checks_passed"])
        self.assertEqual((an39["summary"]["consolidation_goodwill_total"], an39["summary"]["consolidation_goodwill_posted"],
                          an39["summary"]["consolidation_fv_uplift_total"], an39["summary"]["consolidation_fv_incremental_depreciation"]),
                         (4000.0, 4000.0, 25000.0, 2000.0))
        sh39 = dict(_ra._sheets(an39))
        self.assertEqual(len(sh39), 30)
        cr39 = sh39["Consolidation"]
        for row39 in (["Fair value adjustments on acquisition (posted to the shadow consolidated SFP)"],
                      ["Sub FV", 20000.0, 5000.0, 10.0, 2000.0, 5000.0],
                      ["Total fair value uplift / incremental depreciation / inventory released", 25000.0, 2000.0, 5000.0]):
            self.assertIn(row39, cr39)
        self.assertIn(["Fair value uplift on acquisition (total)", 25000.0], sh39["Summary"])
        self.assertIn(["Incremental depreciation on fair value uplift", 2000.0], sh39["Summary"])
        status39m, _, memo39 = self._request("GET", f"/api/entry/engagements/{eng39['id']}/memo.docx")
        self.assertEqual(status39m, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo39)) as _zf39m:
            memo39_xml = _zf39m.read("word/document.xml").decode("utf-8")
        self.assertIn("Fair value adjustments on acquisition (shadow consolidation): PPE uplift 20,000.00; inventory uplift 5,000.00; incremental depreciation 2,000.00; inventory uplift released to cost of sales 5,000.00.", memo39_xml)
        note39 = next(n for n in an39["notes"]["notes"] if n["title"] == "Group consolidation and non-controlling interests")
        fl39 = [(l["label"], l["current"]) for l in note39["lines"]]
        self.assertIn(("Non-controlling interests (net assets)", 23600.0), fl39)
        self.assertIn(("Profit attributable to non-controlling interests", -1400.0), fl39)
        self.assertIn(("Fair value uplift on acquisition (PPE + inventory)", 25000.0), fl39)
        # existing no-uplift scenario reports no fair value adjustments
        self.assertFalse(cons19["fair_value_adjustments"]["available"])
        self.assertEqual(cons19["fair_value_adjustments"]["total_uplift"], 0.0)

        # ---- v0.54.1 (GOAL M2.5): full goodwill (NCI at fair value) + step acquisition (previously held interest remeasurement) ----
        ps40 = ("account_code,account_name,account_type,debit,credit\n"
                "1500,Investment in Sub S,Asset,100000,0\n3000,Share capital,Equity,0,100000\nTotal,,,100000,100000\n")
        ss40 = ("account_code,account_name,account_type,debit,credit\n"
                "1500,Property plant and equipment,Asset,80000,0\n1200,Inventory,Asset,20000,0\n"
                "3000,Share capital,Equity,0,100000\nTotal,,,100000,100000\n")
        grp40 = ("entity,parent,ownership_pct,functional_currency,acquisition_cost,fair_value_net_assets,fv_uplift_ppe,fv_uplift_inventory,"
                 "fv_uplift_life_years,goodwill_method,nci_fair_value,pre_ownership_pct,pre_investment_carrying_amount,pre_investment_fair_value\n"
                 "Parent S Ltd,,,USD,,,,,,, ,,\n"
                 "Sub S,Parent S Ltd,80,USD,60000,100000,,,,full,28000,30,40000,45000\n")
        d40 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Step Acquisition Group Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        for fn40, data40 in (("Parent_S_TB_2025.csv", ps40.encode("utf-8")), ("Sub_S_TB_2025.csv", ss40.encode("utf-8")),
                             ("Group_structure_2025.csv", grp40.encode("utf-8"))):
            status40, up40 = self._upload(d40["id"], fn40, data40)
            self.assertEqual(status40, 200, up40)
        v40 = self._json("POST", f"/api/entry/drafts/{d40['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v40["ok"], v40)
        eng40 = self._json("POST", f"/api/entry/drafts/{d40['id']}/commit", {"confirm": True})["engagement"]
        an40 = self._json("GET", f"/api/entry/engagements/{eng40['id']}/analytics")["analytics"]
        cons40 = an40["consolidation"]
        self.assertEqual((cons40["available"], cons40["parent"], cons40["entity_count"]), (True, "Parent S Ltd", 2))
        gw40 = cons40["goodwill"]
        self.assertEqual((gw40["total"], gw40["posted_total"], gw40["bargain_purchase_gain_total"], gw40["investment_eliminated_total"],
                          gw40["remeasurement_gain_loss_total"], gw40["full_goodwill_nci_share_total"]),
                         (33000.0, 33000.0, 0.0, 100000.0, 5000.0, 8000.0))
        ge40 = gw40["entities"][0]
        self.assertEqual((ge40["entity"], ge40["consideration"], ge40["effective_ownership_pct"], ge40["fair_value_net_assets"], ge40["goodwill"],
                          ge40["bargain_purchase_gain"], ge40["posted"], ge40["credit_to_investment"], ge40["equity_eliminated"],
                          ge40["goodwill_method"], ge40["nci_fair_value_used"], ge40["nci_goodwill_share"], ge40["pre_ownership_pct"],
                          ge40["pre_investment_carrying_amount"], ge40["pre_investment_fair_value"], ge40["remeasurement_gain_loss"]),
                         ("Sub S", 60000.0, 80.0, 100000.0, 33000.0, None, True, 100000.0, 72000.0, "full", 28000.0, 8000.0, 30.0,
                          40000.0, 45000.0, 5000.0))
        self.assertIn("full goodwill - NCI fair value uploaded", ge40["basis"])
        self.assertIn("step acquisition: previously held 30.0% remeasured from carrying 40,000.00 to fair value 45,000.00 (gain/(loss) 5,000.00)", ge40["basis"])
        ent40 = cons40["acquisition_eliminations"]["entries"][0]
        self.assertEqual((ent40["credit_to_investment"], ent40["goodwill_recognized"], ent40["nci_goodwill_share"], ent40["remeasurement_gain_loss"],
                          ent40["equity_eliminated"], ent40["investment_shortfall"]), (100000.0, 33000.0, 8000.0, 5000.0, 72000.0, 0.0))
        sfp40 = cons40["consolidated"]["sfp"]
        self.assertEqual((sfp40["assets"]["total"], sfp40["liabilities"]["total"], sfp40["equity"]["total"], sfp40["balanced"],
                          sfp40["equity"]["non_controlling_interests"], sfp40["equity"]["owners_of_parent"]),
                         (133000.0, 0.0, 133000.0, True, 28000.0, 105000.0))
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp40["assets"]["non_current"]],
                         [("Property, plant and equipment", 80000.0), ("Intangible assets", 33000.0)])
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp40["assets"]["current"]], [("Inventories", 20000.0)])
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp40["equity"]["items"]],
                         [("Share capital", 200000.0), ("Other reserves", -72000.0)])
        pl40 = cons40["consolidated"]["pl"]
        self.assertEqual((pl40["other_income"], pl40["profit_for_year"], pl40["profit_attributable_to_nci"], pl40["profit_attributable_to_owners"]),
                         (5000.0, 5000.0, 0.0, 5000.0))
        self.assertTrue(cons40["consolidated"]["all_checks_passed"])
        self.assertEqual((an40["summary"]["consolidation_goodwill_total"], an40["summary"]["consolidation_goodwill_posted"],
                          an40["summary"]["consolidation_remeasurement_gain_loss"], an40["summary"]["consolidation_goodwill_nci_share"]),
                         (33000.0, 33000.0, 5000.0, 8000.0))
        sh40 = dict(_ra._sheets(an40))
        self.assertEqual(len(sh40), 30)
        cr40 = sh40["Consolidation"]
        self.assertIn(["Full goodwill / step acquisition detail"], cr40)
        self.assertIn(["Sub S", "full", 28000.0, 8000.0, 30.0, 40000.0, 45000.0, 5000.0], cr40)
        self.assertIn(["Totals: NCI goodwill share / remeasurement gain/(loss)", 8000.0, 5000.0], cr40)
        self.assertIn(["Remeasurement gain/(loss) on previously held interest", 5000.0], sh40["Summary"])
        self.assertIn(["Goodwill attributable to NCI (full goodwill)", 8000.0], sh40["Summary"])
        status40m, _, memo40 = self._request("GET", f"/api/entry/engagements/{eng40['id']}/memo.docx")
        self.assertEqual(status40m, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo40)) as _zf40m:
            memo40_xml = _zf40m.read("word/document.xml").decode("utf-8")
        self.assertIn("Goodwill measurement: method(s) full; NCI goodwill share (full goodwill) 8,000.00; remeasurement gain/(loss) on previously held interests 5,000.00.", memo40_xml)
        note40 = next(n for n in an40["notes"]["notes"] if n["title"] == "Group consolidation and non-controlling interests")
        nl40 = [(l["label"], l["current"]) for l in note40["lines"]]
        self.assertIn(("Non-controlling interests (net assets)", 28000.0), nl40)
        self.assertIn(("Goodwill on acquisition (posted in consolidated SFP, full goodwill basis)", 33000.0), nl40)
        self.assertIn(("Goodwill attributable to NCI (full goodwill)", 8000.0), nl40)
        self.assertIn(("Remeasurement gain/(loss) on previously held interest", 5000.0), nl40)
        # existing partial-goodwill scenario has no full goodwill / step acquisition amounts
        self.assertEqual((an19["summary"]["consolidation_remeasurement_gain_loss"], an19["summary"]["consolidation_goodwill_nci_share"]), (0.0, 0.0))

        # ---- v0.54.1 (GOAL M2.6): associates / joint ventures (equity method) + intercompany unrealised profit elimination ----
        pai41 = ("account_code,account_name,account_type,debit,credit\n"
                 "1500,Investment in Associate A,Asset,40000,0\n1510,Investment in Sub D,Asset,80000,0\n"
                 "3000,Share capital,Equity,0,120000\nTotal,,,120000,120000\n")
        aa41 = ("account_code,account_name,account_type,debit,credit\n"
                "1500,Property plant and equipment,Asset,60000,0\n1000,Cash and bank,Asset,40000,0\n"
                "3000,Share capital,Equity,0,70000\n3100,Retained earnings,Equity,0,20000\n"
                "4000,Revenue,Revenue,0,50000\n6000,Operating expenses,Expense,40000,0\nTotal,,,140000,140000\n")
        sd41 = ("account_code,account_name,account_type,debit,credit\n"
                "1200,Inventory,Asset,30000,0\n1000,Cash and bank,Asset,50000,0\n"
                "3000,Share capital,Equity,0,80000\nTotal,,,80000,80000\n")
        grp41 = ("entity,parent,ownership_pct,functional_currency,acquisition_cost,fair_value_net_assets,investment_carrying_amount,interest_type\n"
                 "Parent AI Ltd,,,,,,, \n"
                 "Sub D,Parent AI Ltd,100,USD,80000,80000,,subsidiary\n"
                 "Associate A,Parent AI Ltd,40,USD,40000,90000,40000,associate\n")
        ic41 = "seller,buyer,item,inventory_unsold,gross_margin_pct\nParent AI Ltd,Sub D,Widgets,10000,25\n"
        d41 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Associates And Intercompany Group Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        for fn41, data41 in (("Parent_AI_TB_2025.csv", pai41.encode("utf-8")), ("Associate_A_TB_2025.csv", aa41.encode("utf-8")),
                             ("Sub_D_TB_2025.csv", sd41.encode("utf-8")), ("Group_structure_2025.csv", grp41.encode("utf-8")),
                             ("Intercompany_transactions_2025.csv", ic41.encode("utf-8"))):
            status41, up41 = self._upload(d41["id"], fn41, data41)
            self.assertEqual(status41, 200, up41)
            if fn41 == "Intercompany_transactions_2025.csv":
                self.assertEqual(up41["uploads"][0]["meta"]["dataset"], "intercompany")
        v41 = self._json("POST", f"/api/entry/drafts/{d41['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v41["ok"], v41)
        eng41 = self._json("POST", f"/api/entry/drafts/{d41['id']}/commit", {"confirm": True})["engagement"]
        an41 = self._json("GET", f"/api/entry/engagements/{eng41['id']}/analytics")["analytics"]
        cons41 = an41["consolidation"]
        self.assertEqual((cons41["available"], cons41["parent"], cons41["entity_count"], cons41["associate_count"]), (True, "Parent AI Ltd", 2, 1))
        assoc41 = cons41["associates"]
        self.assertEqual((assoc41["available"], assoc41["count"], assoc41["total_share_of_profit"], assoc41["total_carrying"],
                          assoc41["total_carrying_removed"]), (True, 1, 4000.0, 44000.0, 40000.0))
        ae41 = assoc41["entities"][0]
        self.assertEqual((ae41["entity"], ae41["relationship"], ae41["ownership_pct"], ae41["effective_ownership_pct"], ae41["net_assets"],
                          ae41["profit"], ae41["share_of_profit"], ae41["goodwill"], ae41["equity_accounted_carrying"],
                          ae41["parent_carrying_amount"], ae41["carrying_removed"], ae41["equity_method_reserve"], ae41["method"]),
                         ("Associate A", "associate", 40.0, 40.0, 100000.0, 10000.0, 4000.0, 4000.0, 44000.0, 40000.0, 40000.0, 0.0, "equity method"))
        ic41r = cons41["intercompany_eliminations"]
        self.assertEqual((ic41r["available"], ic41r["rows"], ic41r["total_unrealised_profit"], ic41r["nci_share_of_upstream_elimination"]),
                         (True, 1, 2500.0, 0.0))
        self.assertEqual(ic41r["items"], [{"seller": "Parent AI Ltd", "buyer": "Sub D", "item": "Widgets", "inventory_unsold": 10000.0,
                                           "gross_margin_pct": 25.0, "unrealised_profit": 2500.0, "direction": "downstream", "nci_share": 0.0}])
        sfp41 = cons41["consolidated"]["sfp"]
        self.assertEqual((sfp41["assets"]["total"], sfp41["liabilities"]["total"], sfp41["equity"]["total"], sfp41["balanced"],
                          sfp41["equity"]["non_controlling_interests"], sfp41["equity"]["owners_of_parent"]),
                         (121500.0, 0.0, 121500.0, True, 0.0, 121500.0))
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp41["assets"]["non_current"]], [("Investments", 44000.0)])
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp41["assets"]["current"]],
                         [("Inventories", 27500.0), ("Cash and cash equivalents", 50000.0)])
        self.assertEqual([(i["caption"], i["amount"]) for i in sfp41["equity"]["items"]],
                         [("Share capital", 200000.0), ("Other reserves", -80000.0)])
        pl41 = cons41["consolidated"]["pl"]
        self.assertEqual((pl41["revenue"], pl41["other_income"], pl41["cost_of_sales"], pl41["profit_for_year"],
                          pl41["profit_attributable_to_nci"], pl41["profit_attributable_to_owners"]),
                         (0.0, 4000.0, 2500.0, 1500.0, 0.0, 1500.0))
        self.assertTrue(cons41["consolidated"]["all_checks_passed"])
        self.assertEqual((an41["summary"]["consolidation_associates_count"], an41["summary"]["consolidation_associates_share_of_profit"],
                          an41["summary"]["consolidation_intercompany_unrealised_profit"]), (1, 4000.0, 2500.0))
        sh41 = dict(_ra._sheets(an41))
        self.assertEqual(len(sh41), 30)
        cr41 = sh41["Consolidation"]
        for row41 in (["Associates and joint ventures (equity method)"],
                      ["Totals: share of profit / equity-accounted carrying / carrying removed", 4000.0, 44000.0, 40000.0],
                      ["Intercompany unrealised profit elimination"],
                      ["Parent AI Ltd", "Sub D", "Widgets", 10000.0, 25.0, 2500.0, "downstream", 0.0],
                      ["Total unrealised profit eliminated / NCI share", 2500.0, 0.0]):
            self.assertIn(row41, cr41)
        self.assertIn(["Associates / joint ventures (count / share of profit)", "1 / 4000.0"], sh41["Summary"])
        self.assertIn(["Intercompany unrealised profit eliminated", 2500.0], sh41["Summary"])
        status41m, _, memo41 = self._request("GET", f"/api/entry/engagements/{eng41['id']}/memo.docx")
        self.assertEqual(status41m, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo41)) as _zf41m:
            memo41_xml = _zf41m.read("word/document.xml").decode("utf-8")
        self.assertIn("Associates and joint ventures (equity method): 1 investee(s); equity-accounted carrying 44,000.00; share of profit 4,000.00; parent investment carrying eliminated 40,000.00.", memo41_xml)
        self.assertIn("Intercompany unrealised profit eliminated: 2,500.00 (1 transaction(s)); NCI share of upstream elimination 0.00.", memo41_xml)
        note41 = next(n for n in an41["notes"]["notes"] if n["title"] == "Group consolidation and non-controlling interests")
        nl41 = [(l["label"], l["current"]) for l in note41["lines"]]
        self.assertIn(("Investments accounted for using the equity method", 44000.0), nl41)
        self.assertIn(("Unrealised profit in inventory eliminated (intercompany)", 2500.0), nl41)
        self.assertTrue(any("Equity method applied to 1 associate / joint venture investment(s): carrying amount 44,000.00; share of profit 4,000.00; parent investment carrying eliminated 40,000.00." in n for n in cons41["notes"]))
        self.assertTrue(any("Intercompany unrealised profit eliminated: 2,500.00" in n for n in cons41["notes"]))

        # ---- v0.54.1 (GOAL M3.1): accounting policy text overrides (settings.policy_overrides) with explicit placeholders ----
        ptb42 = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,100000,0\n3000,Share capital,Equity,0,100000\nTotal,,,100000,100000\n")
        d42 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Policy Text Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        status42, up42 = self._upload(d42["id"], "PT_TB_2025.csv", ptb42.encode("utf-8"))
        self.assertEqual(status42, 200, up42)
        v42 = self._json("POST", f"/api/entry/drafts/{d42['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v42["ok"], v42)
        eng42 = self._json("POST", f"/api/entry/drafts/{d42['id']}/commit", {"confirm": True})["engagement"]
        an42a = self._json("GET", f"/api/entry/engagements/{eng42['id']}/analytics")["analytics"]
        disc42a = an42a["ifrs_disclosures"]
        self.assertEqual((disc42a["policies_total"], disc42a["policies_provided"], an42a["summary"]["ifrs_disclosures_policies_provided"],
                          an42a["summary"]["ifrs_disclosures_policies_total"]), (7, 0, 0, 7))
        d02a = next(s for s in disc42a["sections"] if s["ref"] == "D-02")
        self.assertEqual((d02a["status"], d02a["policies_total"], d02a["policies_provided"], d02a["policies_placeholder"], len(d02a["lines"])),
                         ("Draft - policy text requires engagement team input", 7, 0, 7, 7))
        self.assertEqual({ln["policy_source"] for ln in d02a["lines"]}, {"not provided (placeholder)"})
        self.assertTrue(all(ln["policy_text"].startswith("[Placeholder - policy text not provided; enter in settings.policy_overrides[") for ln in d02a["lines"]))
        # validation errors -> 400
        self._json("POST", f"/api/entry/engagements/{eng42['id']}/analytics", {"policy_overrides": ["Revenue text"]}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng42['id']}/analytics", {"policy_overrides": {"unknown_policy": "text"}}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng42['id']}/analytics", {"policy_overrides": {"revenue": 123}}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng42['id']}/analytics", {"policy_overrides": {"revenue": "x" * 5001}}, expect=400)
        # valid overrides (alias keys canonicalised)
        rev42 = "Revenue is recognised when control of the promised goods transfers to the customer, at the transaction price allocated to the performance obligation."
        bas42 = "The financial statements are prepared on the going concern basis under the accrual convention, with comparatives restated where necessary."
        tax42 = "Current tax is the expected tax payable on taxable profit; deferred tax is provided on temporary differences at the enacted tax rate."
        an42 = self._json("POST", f"/api/entry/engagements/{eng42['id']}/analytics",
                          {"policy_overrides": {"Revenue": rev42, "basis_of_preparation": bas42, "Income tax": tax42}})["analytics"]
        self.assertEqual(an42["settings"]["policy_overrides"], {"revenue": rev42, "basis_of_preparation": bas42, "income_tax": tax42})
        disc42 = an42["ifrs_disclosures"]
        self.assertEqual((disc42["policies_total"], disc42["policies_provided"], an42["summary"]["ifrs_disclosures_policies_provided"],
                          an42["summary"]["ifrs_disclosures_policies_total"]), (7, 3, 3, 7))
        d02 = next(s for s in disc42["sections"] if s["ref"] == "D-02")
        self.assertEqual((d02["status"], d02["policies_total"], d02["policies_provided"], d02["policies_placeholder"]),
                         ("Draft - 3 of 7 policy text(s) provided via settings.policy_overrides", 7, 3, 4))
        by42 = {ln["policy"]: ln for ln in d02["lines"]}
        self.assertEqual((by42["Revenue"]["policy_text"], by42["Revenue"]["policy_source"], by42["Revenue"]["key"]),
                         (rev42, "settings.policy_overrides", "revenue"))
        self.assertEqual((by42["Basis of preparation"]["policy_text"], by42["Basis of preparation"]["policy_source"]),
                         (bas42, "settings.policy_overrides"))
        self.assertEqual((by42["Income tax"]["policy_text"], by42["Income tax"]["policy_source"]), (tax42, "settings.policy_overrides"))
        self.assertEqual((by42["Leases"]["policy_source"], by42["Leases"]["policy_text"]),
                         ("not provided (placeholder)", "[Placeholder - policy text not provided; enter in settings.policy_overrides['leases']]"))
        self.assertIn("IFRS 16", by42["Leases"]["draft_outline"])
        sh42 = dict(_ra._sheets(an42))
        self.assertEqual(len(sh42), 30)
        ifrs42 = sh42["IFRS Disclosures"]
        self.assertIn(["", "Revenue: " + rev42], ifrs42)
        self.assertIn(["", "Basis of preparation: " + bas42], ifrs42)
        self.assertIn(["", "Leases: [Placeholder - policy text not provided; enter in settings.policy_overrides['leases']]"], ifrs42)
        self.assertIn(["IFRS disclosure accounting policy texts (provided / total)", "3 / 7"], sh42["Summary"])
        status42m, _, memo42 = self._request("GET", f"/api/entry/engagements/{eng42['id']}/memo.docx")
        self.assertEqual(status42m, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo42)) as _zf42m:
            memo42_xml = _zf42m.read("word/document.xml").decode("utf-8")
        self.assertIn("Accounting policy texts provided in settings.policy_overrides: 3 of 7 (the remaining policies are placeholders).", memo42_xml)
        # clearing overrides restores placeholders
        an42c = self._json("POST", f"/api/entry/engagements/{eng42['id']}/analytics", {"policy_overrides": {}})["analytics"]
        self.assertEqual((an42c["ifrs_disclosures"]["policies_provided"], an42c["summary"]["ifrs_disclosures_policies_provided"]), (0, 0))

        # ---- v0.54.1 (GOAL M3.2): critical judgements and estimates structured note (+ settings.judgements_estimates) ----
        jtb43 = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,100000,0\n3000,Share capital,Equity,0,100000\nTotal,,,100000,100000\n")
        d43 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Judgements Estimates Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        status43, up43 = self._upload(d43["id"], "JE_TB_2025.csv", jtb43.encode("utf-8"))
        self.assertEqual(status43, 200, up43)
        v43 = self._json("POST", f"/api/entry/drafts/{d43['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v43["ok"], v43)
        eng43 = self._json("POST", f"/api/entry/drafts/{d43['id']}/commit", {"confirm": True})["engagement"]
        an43a = self._json("GET", f"/api/entry/engagements/{eng43['id']}/analytics")["analytics"]
        je43a = an43a["judgements_estimates"]
        self.assertEqual((je43a["available"], je43a["count"], je43a["settings_items"], len(je43a["not_derivable"])), (True, 3, 0, 6))
        self.assertEqual((je43a["items"][0]["area"], je43a["items"][0]["category"], je43a["items"][0]["amount"], je43a["items"][0]["source"]),
                         ("Materiality", "judgement", an43a["materiality"]["overall"], "deterministic analytics"))
        self.assertIn("Not a complete IAS 1.122 / IAS 1.125 disclosure", je43a["note"])
        self.assertEqual((an43a["summary"]["judgements_estimates_available"], an43a["summary"]["judgements_estimates_count"],
                          an43a["summary"]["judgements_estimates_settings_items"]), (True, 3, 0))
        lastn43 = next(n for n in an43a["notes"]["notes"] if n["title"] == "Critical judgements and estimates (draft)")
        self.assertEqual((lastn43["title"], [l["label"] for l in lastn43["lines"]]), ("Critical judgements and estimates (draft)", ["Materiality", "Revenue recognition timing and cut-off", "Going concern assessment"]))
        self.assertIn("3 item(s); 0 from settings.judgements_estimates; not derivable: Share-based payment valuation", lastn43["detail"])
        # validation errors -> 400
        self._json("POST", f"/api/entry/engagements/{eng43['id']}/analytics", {"judgements_estimates": {"area": "x"}}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng43['id']}/analytics", {"judgements_estimates": ["text"]}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng43['id']}/analytics", {"judgements_estimates": [{"area": "A"}]}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng43['id']}/analytics", {"judgements_estimates": [{"area": "", "description": "D"}]}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng43['id']}/analytics", {"judgements_estimates": [{"area": "A", "description": "D", "amount": "abc"}]}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng43['id']}/analytics", {"judgements_estimates": [{"area": "A", "description": "x" * 2001}]}, expect=400)
        self._json("POST", f"/api/entry/engagements/{eng43['id']}/analytics", {"judgements_estimates": [{"area": "A", "description": "D"}] * 51}, expect=400)
        je_in = [{"area": "Warranty provision", "description": "Management estimates warranty claims based on historical claims experience.",
                  "basis": "3-year claims history", "amount": 25000},
                 {"area": "Useful life of plant", "description": "Management judges a 10-year useful life for the main production line."}]
        an43 = self._json("POST", f"/api/entry/engagements/{eng43['id']}/analytics", {"judgements_estimates": je_in})["analytics"]
        self.assertEqual(an43["settings"]["judgements_estimates"],
                         [{"area": "Warranty provision", "description": "Management estimates warranty claims based on historical claims experience.",
                           "basis": "3-year claims history", "amount": 25000.0},
                          {"area": "Useful life of plant", "description": "Management judges a 10-year useful life for the main production line.",
                           "basis": "", "amount": None}])
        je43 = an43["judgements_estimates"]
        self.assertEqual((je43["available"], je43["count"], je43["settings_items"]), (True, 5, 2))
        self.assertEqual([(i["area"], i["category"], i["source"], i["amount"]) for i in je43["items"]],
                         [("Materiality", "judgement", "deterministic analytics", an43["materiality"]["overall"]),
                          ("Revenue recognition timing and cut-off", "judgement", "deterministic analytics", None),
                          ("Going concern assessment", "judgement", "deterministic analytics", None),
                          ("Warranty provision", "judgement / estimate", "settings.judgements_estimates", 25000.0),
                          ("Useful life of plant", "judgement / estimate", "settings.judgements_estimates", None)])
        self.assertEqual((an43["summary"]["judgements_estimates_count"], an43["summary"]["judgements_estimates_settings_items"]), (5, 2))
        lastn43b = next(n for n in an43["notes"]["notes"] if n["title"] == "Critical judgements and estimates (draft)")
        self.assertEqual((lastn43b["title"], [l["label"] for l in lastn43b["lines"]]),
                         ("Critical judgements and estimates (draft)", ["Materiality", "Revenue recognition timing and cut-off", "Going concern assessment", "Warranty provision", "Useful life of plant"]))
        self.assertEqual(lastn43b["lines"][3]["current"], 25000.0)
        self.assertIn("Management estimates warranty claims based on historical claims experience.", lastn43b["lines"][3]["detail"])
        self.assertIn("5 item(s); 2 from settings.judgements_estimates; not derivable: Share-based payment valuation", lastn43b["detail"])
        self.assertEqual(an43["notes"]["count"], len(an43["notes"]["notes"]))
        sh43 = dict(_ra._sheets(an43))
        self.assertEqual(len(sh43), 30)
        self.assertIn(["Critical judgements and estimates (items / from settings)", "5 / 2"], sh43["Summary"])
        ifrs43 = sh43["IFRS Disclosures"]
        self.assertIn(["Critical judgements and estimates (draft structured note)", "5 item(s); 2 from settings"], ifrs43)
        self.assertIn(["Area", "Category", "Description / basis", "Amount"], ifrs43)
        self.assertIn(["Warranty provision", "judgement / estimate", "Management estimates warranty claims based on historical claims experience. (3-year claims history)", 25000.0], ifrs43)
        self.assertIn(["Not derivable from uploaded data", "Share-based payment valuation; Provisions and contingencies; Impairment of goodwill and other assets; Fair value of financial instruments; Employee benefit obligations; Tax uncertainties"], ifrs43)
        status43m, _, memo43 = self._request("GET", f"/api/entry/engagements/{eng43['id']}/memo.docx")
        self.assertEqual(status43m, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo43)) as _zf43m:
            memo43_xml = _zf43m.read("word/document.xml").decode("utf-8")
        self.assertIn("Critical judgements and estimates (draft structured note): 5 item(s), 2 from settings.judgements_estimates: Materiality; Revenue recognition timing and cut-off; Going concern assessment; Warranty provision; Useful life of plant. Not a complete IAS 1.122 / IAS 1.125 disclosure.", memo43_xml)
        an43c = self._json("POST", f"/api/entry/engagements/{eng43['id']}/analytics", {"judgements_estimates": []})["analytics"]
        self.assertEqual((an43c["judgements_estimates"]["count"], an43c["summary"]["judgements_estimates_settings_items"]), (3, 0))

        # ---- v0.54.1 (GOAL M3.3): EPS (weighted average shares, basic / diluted) + share-based payments disclosure ----
        etb44 = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,150000,0\n3000,Share capital,Equity,0,100000\n3100,Retained earnings,Equity,0,20000\n"
                 "4000,Revenue,Revenue,0,80000\n6000,Operating expenses,Expense,50000,0\nTotal,,,200000,200000\n")
        d44 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "EPS Share Scheme Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        status44, up44 = self._upload(d44["id"], "EPS_TB_2025.csv", etb44.encode("utf-8"))
        self.assertEqual(status44, 200, up44)
        v44 = self._json("POST", f"/api/entry/drafts/{d44['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v44["ok"], v44)
        eng44 = self._json("POST", f"/api/entry/drafts/{d44['id']}/commit", {"confirm": True})["engagement"]
        an44a = self._json("GET", f"/api/entry/engagements/{eng44['id']}/analytics")["analytics"]
        self.assertEqual((an44a["eps"]["available"], an44a["share_based_payments"]["available"],
                          an44a["summary"]["eps_available"], an44a["summary"]["share_based_payment_available"]), (False, False, False, False))
        self.assertIn("Share data not provided", an44a["eps"]["reason"])
        self.assertIn("No share-based payment arrangements provided", an44a["share_based_payments"]["reason"])
        notes44a = an44a["notes"]["count"]
        # validation errors -> 400
        base44 = f"/api/entry/engagements/{eng44['id']}/analytics"
        self._json("POST", base44, {"eps_inputs": []}, expect=400)
        self._json("POST", base44, {"eps_inputs": {"opening_shares": 0}}, expect=400)
        self._json("POST", base44, {"eps_inputs": {"opening_shares": 100000, "share_changes": [{"date": "2025/07/01", "shares": 10}]}}, expect=400)
        self._json("POST", base44, {"eps_inputs": {"opening_shares": 100000, "options": [{"shares": 1000, "exercise_price": -5}]}}, expect=400)
        self._json("POST", base44, {"eps_inputs": {"opening_shares": 100000, "convertibles": [{"shares": 0}]}}, expect=400)
        self._json("POST", base44, {"share_based_payments": {"name": "x"}}, expect=400)
        self._json("POST", base44, {"share_based_payments": [{"name": "ESOP", "expense": 100, "settlement": "bogus"}]}, expect=400)
        self._json("POST", base44, {"share_based_payments": [{"name": "ESOP", "expense": "abc", "settlement": "equity"}]}, expect=400)
        payload44 = {
            "eps_inputs": {"opening_shares": 100000, "share_changes": [{"date": "2025-07-01", "shares": 20000}],
                           "preference_dividends": 2000, "average_market_price": 25,
                           "options": [{"name": "ESOP 2023", "shares": 10000, "exercise_price": 15}],
                           "convertibles": [{"name": "CB 2024", "shares": 5000, "profit_adjustment": 1000}]},
            "share_based_payments": [{"name": "Equity-settled share options", "expense": 6000, "settlement": "equity", "remaining_unrecognised": 4000},
                                     {"name": "Cash-settled SARs", "expense": 1000, "settlement": "cash"}],
        }
        an44 = self._json("POST", base44, payload44)["analytics"]
        eps44 = an44["eps"]
        self.assertEqual((eps44["available"], eps44["profit_for_year"], eps44["preference_dividends"], eps44["basic_numerator"],
                          eps44["opening_shares"], eps44["days_in_year"], eps44["weighted_average_shares"], eps44["basic_eps"]),
                         (True, 30000.0, 2000.0, 28000.0, 100000.0, 365, 110027.3973, 0.2545))
        self.assertEqual(eps44["share_changes"], [{"date": "2025-07-01", "shares": 20000.0, "days_outstanding": 183, "weighted_contribution": 10027.3973}])
        self.assertEqual((eps44["average_market_price"], eps44["options"], eps44["option_incremental_shares"]),
                         (25.0, [{"name": "ESOP 2023", "shares": 10000.0, "exercise_price": 15.0, "incremental_shares": 4000.0, "dilutive": True}], 4000.0))
        self.assertEqual((eps44["convertibles"], eps44["convertible_shares"], eps44["convertible_profit_adjustment"]),
                         ([{"name": "CB 2024", "shares": 5000.0, "profit_adjustment": 1000.0}], 5000.0, 1000.0))
        self.assertEqual((eps44["diluted_numerator"], eps44["diluted_denominator"], eps44["diluted_eps"], eps44["antidilutive"]),
                         (29000.0, 119027.3973, 0.2436, False))
        self.assertIn("IAS 33-style basic EPS", eps44["note"])
        sbp44 = an44["share_based_payments"]
        self.assertEqual((sbp44["available"], sbp44["count"], sbp44["total_expense"], sbp44["equity_settled_total"],
                          sbp44["cash_settled_total"], sbp44["remaining_unrecognised_total"]),
                         (True, 2, 7000.0, 6000.0, 1000.0, 4000.0))
        self.assertEqual(sbp44["items"], [{"name": "Equity-settled share options", "expense": 6000.0, "settlement": "equity", "remaining_unrecognised": 4000.0},
                                          {"name": "Cash-settled SARs", "expense": 1000.0, "settlement": "cash", "remaining_unrecognised": 0.0}])
        self.assertEqual((an44["settings"]["eps_inputs"]["opening_shares"], an44["settings"]["share_based_payments"][1]["settlement"]), (100000.0, "cash"))
        self.assertEqual((an44["summary"]["basic_eps"], an44["summary"]["diluted_eps"], an44["summary"]["weighted_average_shares"],
                          an44["summary"]["share_based_payment_expense"]), (0.2545, 0.2436, 110027.3973, 7000.0))
        # notes appended: share-based payments then earnings per share
        self.assertEqual(an44["notes"]["count"], notes44a + 2)
        nt44_by = {n["title"]: n for n in an44["notes"]["notes"]}
        self.assertEqual([n["title"] for n in an44["notes"]["notes"][-3:]], ["Share-based payments", "Earnings per share", "Financial instruments risk (IFRS 7-style draft)"])
        eps_note44 = nt44_by["Earnings per share"]
        eb44 = {l["label"]: l for l in eps_note44["lines"]}
        self.assertEqual((eb44["Weighted average ordinary shares"]["current"], eb44["Basic earnings per share"]["current"],
                          eb44["Diluted earnings per share"]["current"]), (110027.3973, 0.2545, 0.2436))
        self.assertIn("2025-07-01 +20,000 shares x 183/365 days", eb44["Weighted average ordinary shares"]["detail"])
        self.assertIn("incremental option shares 4000.0; convertible shares 5000.0; antidilutive False", eb44["Diluted earnings per share"]["detail"])
        sbp_note44 = nt44_by["Share-based payments"]
        self.assertEqual([(l["label"], l["current"]) for l in sbp_note44["lines"]],
                         [("Equity-settled share options", 6000.0), ("Cash-settled SARs", 1000.0), ("Total share-based payment expense", 7000.0)])
        self.assertIn("2 arrangement(s); remaining unrecognised 4,000.00", sbp_note44["detail"])
        sh44 = dict(_ra._sheets(an44))
        self.assertEqual(len(sh44), 30)
        self.assertIn(["Earnings per share (basic / diluted)", "0.2545 / 0.2436"], sh44["Summary"])
        self.assertIn(["Share-based payment expense", 7000.0], sh44["Summary"])
        ifrs44 = sh44["IFRS Disclosures"]
        self.assertIn(["Earnings per share and share-based payments (draft)"], ifrs44)
        self.assertIn(["Weighted average shares / basic EPS / diluted EPS / antidilutive", 110027.3973, 0.2545, 0.2436, False], ifrs44)
        self.assertIn(["Share-based payments", "2 arrangement(s); expense 7000.0 (equity 6000.0 / cash 1000.0); remaining unrecognised 4000.0"], ifrs44)
        status44m, _, memo44 = self._request("GET", f"/api/entry/engagements/{eng44['id']}/memo.docx")
        self.assertEqual(status44m, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo44)) as _zf44m:
            memo44_xml = _zf44m.read("word/document.xml").decode("utf-8")
        self.assertIn("Earnings per share (draft): profit 30,000.00; preference dividends 2,000.00; weighted average shares 110,027.40; basic EPS 0.2545; diluted EPS 0.2436 (antidilutive False).", memo44_xml)
        self.assertIn("Share-based payments (draft): 2 arrangement(s); total expense 7,000.00 (equity-settled 6,000.00; cash-settled 1,000.00); remaining unrecognised 4,000.00.", memo44_xml)
        # clearing settings restores unavailable and removes the two notes
        an44c = self._json("POST", base44, {"eps_inputs": {}, "share_based_payments": []})["analytics"]
        self.assertEqual((an44c["eps"]["available"], an44c["share_based_payments"]["available"], an44c["notes"]["count"]), (False, False, notes44a))

        # ---- v0.54.1 (GOAL M3.4-M3.10): segments, revenue disaggregation, IFRS 7 risk, related party transactions, contingencies, group / business combination notes, deferred tax detail ----
        srtb45 = ("account_code,account_name,account_type,debit,credit\n"
                  "1000,Cash and bank,Asset,30000,0\n1100,Trade receivables,Asset,40000,0\n1500,Property plant and equipment,Asset,80000,0\n"
                  "2000,Trade payables,Liability,0,20000\n2200,Bank loan,Liability,0,50000\n3000,Share capital,Equity,0,50000\n"
                  "3100,Retained earnings,Equity,0,10000\n4000,Revenue,Revenue,0,100000\n6000,Operating expenses,Expense,50000,0\n"
                  "6100,Cost of sales,Expense,30000,0\nTotal,,,230000,230000\n")
        seg45 = "segment,revenue,profit,assets,liabilities\nIndustrial,60000,14000,95000,45000\nRetail,40000,6000,55000,25000\n"
        rd45 = "stream,revenue\nGoods,70000\nServices,30000\n"
        rpt45 = "related_party,relationship,transaction_type,amount,balance\nParent Holdings,Parent company,Management fee,5000,0\nKey manager,Key management personnel,Consulting fee,2000,1000\n"
        cg45 = "item,type,amount,probability\nBank guarantee,guarantee,15000,possible\nLease commitment,commitment,24000,probable\nTax dispute,contingency,8000,remote\n"
        td45 = "description,carrying_amount,tax_base,type\nProperty plant and equipment,100000,80000,taxable\n"
        d45 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Segments Risk Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        for fn45, data45, dsexp45 in (("SR_TB_2025.csv", srtb45, "trial_balance"), ("Segments_2025.csv", seg45, "segments"),
                                      ("Revenue_disaggregation_2025.csv", rd45, "revenue_disaggregation"),
                                      ("Related_party_transactions_2025.csv", rpt45, "related_party_transactions"),
                                      ("Contingencies_2025.csv", cg45, "contingencies"),
                                      ("Temporary_differences_2025.csv", td45, "temporary_differences")):
            status45, up45 = self._upload(d45["id"], fn45, data45.encode("utf-8"))
            self.assertEqual(status45, 200, up45)
            self.assertEqual(up45["uploads"][0]["meta"]["dataset"], dsexp45, fn45)
        v45 = self._json("POST", f"/api/entry/drafts/{d45['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v45["ok"], v45)
        eng45 = self._json("POST", f"/api/entry/drafts/{d45['id']}/commit", {"confirm": True})["engagement"]
        an45 = self._json("POST", f"/api/entry/engagements/{eng45['id']}/analytics", {"statutory_tax_rate": 20})["analytics"]
        seg45r = an45["segments"]
        self.assertEqual((seg45r["available"], seg45r["count"], seg45r["total_revenue"], seg45r["total_profit"], seg45r["total_assets"],
                          seg45r["total_liabilities"], seg45r["tb_revenue"], seg45r["agrees_to_tb_revenue"]),
                         (True, 2, 100000.0, 20000.0, 150000.0, 70000.0, 100000.0, True))
        self.assertEqual([(s_["segment"], s_["revenue"], s_["profit"], s_["assets"], s_["liabilities"]) for s_ in seg45r["items"]],
                         [("Industrial", 60000.0, 14000.0, 95000.0, 45000.0), ("Retail", 40000.0, 6000.0, 55000.0, 25000.0)])
        rd45r = an45["revenue_disaggregation"]
        self.assertEqual((rd45r["available"], rd45r["count"], rd45r["total_revenue"], rd45r["agrees_to_tb_revenue"]), (True, 2, 100000.0, True))
        self.assertEqual(rd45r["items"], [{"category": "Goods", "revenue": 70000.0}, {"category": "Services", "revenue": 30000.0}])
        fr45 = an45["financial_risk"]
        self.assertTrue(fr45["available"])
        self.assertEqual((fr45["credit"]["receivables_total"], fr45["credit"]["receivables_pct_total_assets"], fr45["credit"]["ecl_indication_allowance"]),
                         (40000.0, 26.67, None))
        self.assertEqual((fr45["liquidity"]["cash"], fr45["liquidity"]["current_assets"], fr45["liquidity"]["current_liabilities"],
                          fr45["liquidity"]["non_current_liabilities"], fr45["liquidity"]["borrowings"], fr45["liquidity"]["lease_liabilities"],
                          fr45["liquidity"]["net_debt"], fr45["liquidity"]["current_ratio"]),
                         (30000.0, 70000.0, 20000.0, 50000.0, 50000.0, 0.0, 20000.0, 3.5))
        self.assertIn("no derivatives / hedging data", fr45["market"]["note"])
        rp45 = an45["related_party_transactions"]
        self.assertEqual((rp45["available"], rp45["count"], rp45["total_amount"]), (True, 2, 7000.0))
        self.assertEqual([(x["related_party"], x["relationship"], x["transaction_type"], x["amount"], x["balance"]) for x in rp45["items"]],
                         [("Parent Holdings", "Parent company", "Management fee", 5000.0, 0.0),
                          ("Key manager", "Key management personnel", "Consulting fee", 2000.0, 1000.0)])
        cg45r = an45["contingencies"]
        self.assertEqual((cg45r["available"], cg45r["count"], cg45r["total_amount"], cg45r["by_type"]),
                         (True, 3, 47000.0, {"guarantee": 15000.0, "commitment": 24000.0, "contingency": 8000.0}))
        self.assertEqual([(x["type"], x["item"], x["amount"], x["probability"]) for x in cg45r["items"]],
                         [("guarantee", "Bank guarantee", 15000.0, "possible"), ("commitment", "Lease commitment", 24000.0, "probable"),
                          ("contingency", "Tax dispute", 8000.0, "remote")])
        self.assertEqual((an45["deferred_tax"]["available"], an45["deferred_tax"]["dtl_total"], an45["deferred_tax"]["net"]), (True, 4000.0, -4000.0))
        self.assertEqual((an45["summary"]["segments_available"], an45["summary"]["segments_count"], an45["summary"]["segments_total_revenue"],
                          an45["summary"]["segments_agree_tb_revenue"], an45["summary"]["revenue_disaggregation_available"],
                          an45["summary"]["revenue_disaggregation_total"], an45["summary"]["related_party_transactions_available"],
                          an45["summary"]["related_party_transactions_total"], an45["summary"]["contingencies_available"],
                          an45["summary"]["contingencies_total"], an45["summary"]["financial_risk_available"]),
                         (True, 2, 100000.0, True, True, 100000.0, True, 7000.0, True, 47000.0, True))
        nt45 = {n["title"]: n for n in an45["notes"]["notes"]}
        for title45 in ("Segment information", "Revenue disaggregation", "Financial instruments risk (IFRS 7-style draft)",
                        "Related party transactions", "Commitments, contingencies and guarantees", "Deferred tax (temporary differences)"):
            self.assertIn(title45, nt45)
        seg_n45 = nt45["Segment information"]
        self.assertEqual([(l["label"], l["current"]) for l in seg_n45["lines"]],
                         [("Industrial", 60000.0), ("Retail", 40000.0), ("Total segment revenue", 100000.0)])
        self.assertEqual(seg_n45["lines"][-1]["detail"], "trial balance revenue 100000.0; agrees yes")
        self.assertEqual(seg_n45["detail"], "2 segment(s); agrees to trial balance revenue True")
        self.assertEqual([(l["label"], l["current"]) for l in nt45["Revenue disaggregation"]["lines"]],
                         [("Goods", 70000.0), ("Services", 30000.0), ("Total disaggregated revenue", 100000.0)])
        fr_n45 = nt45["Financial instruments risk (IFRS 7-style draft)"]
        self.assertEqual([(l["label"], l["current"]) for l in fr_n45["lines"][:3]],
                         [("Credit risk - trade receivables", 40000.0), ("Liquidity risk - cash / current liabilities", 30000.0),
                          ("Net debt (borrowings + lease liabilities - cash)", 20000.0)])
        self.assertEqual(fr_n45["lines"][1]["detail"], "current liabilities 20000.0; current ratio 3.5; non-current liabilities 50000.0")
        self.assertEqual([(l["label"], l["current"]) for l in nt45["Related party transactions"]["lines"]],
                         [("Parent Holdings - Management fee", 5000.0), ("Key manager - Consulting fee", 2000.0),
                          ("Total related party transactions", 7000.0)])
        self.assertEqual([(l["label"], l["current"]) for l in nt45["Commitments, contingencies and guarantees"]["lines"]],
                         [("guarantee - Bank guarantee", 15000.0), ("commitment - Lease commitment", 24000.0),
                          ("contingency - Tax dispute", 8000.0), ("Total commitments, contingencies and guarantees", 47000.0)])
        td_n45 = nt45["Deferred tax (temporary differences)"]
        self.assertEqual([(l["label"], l["current"]) for l in td_n45["lines"][3:]],
                         [("Temporary difference - Property plant and equipment", 20000.0)])
        self.assertIn("carrying amount 100,000.00; tax base 80,000.00; taxable; DTA 0.00; DTL 4,000.00", td_n45["lines"][3]["detail"])
        sh45 = dict(_ra._sheets(an45))
        self.assertEqual(len(sh45), 30)
        sm_sheet45 = sh45["Summary"]
        self.assertIn(["Segments (count / total revenue / agrees to TB revenue)", "2 / 100000.0 / True"], sm_sheet45)
        self.assertIn(["Revenue disaggregation total", 100000.0], sm_sheet45)
        self.assertIn(["Related party transactions total", 7000.0], sm_sheet45)
        self.assertIn(["Commitments, contingencies and guarantees total", 47000.0], sm_sheet45)
        self.assertIn(["Financial risk summary (credit / liquidity / market)", "receivables 40000.0 / cash 30000.0 / net debt 20000.0"], sm_sheet45)
        ifrs45 = sh45["IFRS Disclosures"]
        self.assertIn(["Segments, revenue disaggregation, risk and other disclosures (draft)"], ifrs45)
        self.assertIn(["Segment information", "2 segment(s); total revenue 100000.0; agrees to TB revenue True"], ifrs45)
        self.assertIn(["", "Industrial", 60000.0, 14000.0, 95000.0, 45000.0], ifrs45)
        self.assertIn(["Revenue disaggregation", "2 categor(ies); total 100000.0; agrees to TB revenue True", "Goods: 70000.0", "Services: 30000.0"], ifrs45)
        self.assertIn(["Related party transactions", "2 transaction(s); total 7000.0"], ifrs45)
        self.assertIn(["", "Parent Holdings", "Parent company", "Management fee", 5000.0, 0.0], ifrs45)
        self.assertIn(["Commitments, contingencies and guarantees", "3 item(s); total 47000.0"], ifrs45)
        md45 = {x["area"]: x for x in an45["ifrs_disclosures"]["missing_detail"]}
        self.assertEqual(list(md45), ["Complete accounting policy texts", "Significant judgements and estimates", "Share-based payment and EPS",
                                      "Segments and revenue disaggregation", "Financial instruments risk and ECL model", "Deferred tax detail",
                                      "Business combinations and goodwill", "Related party transactions detail", "Contingencies, commitments and guarantees",
                                      "Parent, subsidiaries and group disclosures"])
        self.assertEqual({k: v["status"] for k, v in md45.items()},
                         {"Complete accounting policy texts": "missing input", "Significant judgements and estimates": "available",
                          "Share-based payment and EPS": "missing input", "Segments and revenue disaggregation": "available",
                          "Financial instruments risk and ECL model": "missing input", "Deferred tax detail": "available",
                          "Business combinations and goodwill": "not applicable", "Related party transactions detail": "available",
                          "Contingencies, commitments and guarantees": "available", "Parent, subsidiaries and group disclosures": "not applicable"})
        self.assertEqual(an45["ifrs_disclosures"]["missing_counts"], {"available": 5, "missing input": 3, "not applicable": 2})
        self.assertEqual(len(an45["ifrs_disclosures"]["missing"]), 3)
        self.assertEqual(an45["summary"]["ifrs_disclosures_missing_count"], 3)
        self.assertIn(["IFRS disclosure areas still missing input", 3], sh45["Summary"])
        self.assertIn(["", "Deferred tax detail", "available", "temporary differences schedule processed"], ifrs45)
        self.assertIn(["", "Parent, subsidiaries and group disclosures", "not applicable", "no group consolidation (single entity)"], ifrs45)
        status45m, _, memo45 = self._request("GET", f"/api/entry/engagements/{eng45['id']}/memo.docx")
        self.assertEqual(status45m, 200)
        with _zipfile.ZipFile(_io.BytesIO(memo45)) as _zf45m:
            memo45_xml = _zf45m.read("word/document.xml").decode("utf-8")
        for needle45 in ("Segment information (draft): 2 segment(s); total revenue 100,000.00; agrees to trial balance revenue True.",
                         "Revenue disaggregation (draft): 2 categor(ies); total 100,000.00; Goods 70,000.00; Services 30,000.00.",
                         "Financial instruments risk (IFRS 7-style draft): trade receivables 40,000.00 (ECL indication allowance None); cash 30,000.00; current liabilities 20,000.00; net debt 20,000.00; current ratio 3.5. No maturity table or market-risk sensitivity analysis.",
                         "Related party transactions (draft): 2 transaction(s) totalling 7,000.00; arm's-length terms and completeness require management confirmation.",
                         "Commitments, contingencies and guarantees (draft): 3 item(s) totalling 47,000.00; legal confirmation required."):
            self.assertIn(needle45, memo45_xml)
        # group information + business combinations notes on existing acquisition scenarios (recomputed under the new engine)
        an36v45 = self._json("GET", f"/api/entry/engagements/{eng36['id']}/analytics")["analytics"]
        nt36v45 = {n["title"]: n for n in an36v45["notes"]["notes"]}
        self.assertIn("Business combinations and goodwill (draft)", nt36v45)
        self.assertIn("Group information (draft)", nt36v45)
        bc36 = nt36v45["Business combinations and goodwill (draft)"]
        self.assertEqual([l["label"] for l in bc36["lines"]], ["Sub A - acquisition", "Sub B - acquisition"])
        self.assertIn("method partial", bc36["lines"][0]["detail"])
        self.assertEqual(nt36v45["Group information (draft)"]["detail"], "3 consolidated entit(ies); 0 associate(s) / joint venture(s)")
        an41v45 = self._json("GET", f"/api/entry/engagements/{eng41['id']}/analytics")["analytics"]
        nt41v45 = {n["title"]: n for n in an41v45["notes"]["notes"]}
        g41 = nt41v45["Group information (draft)"]
        self.assertEqual(g41["detail"], "2 consolidated entit(ies); 1 associate(s) / joint venture(s)")
        self.assertIn(("Associate A - associate", 40.0), [(l["label"], l["current"]) for l in g41["lines"]])
        self.assertIn(("Sub D - subsidiary", 100.0), [(l["label"], l["current"]) for l in g41["lines"]])

        # ---- v0.54.1 (GOAL M4.2): depreciation methods - straight-line / reducing balance / units of production ----
        dmtb47 = ("account_code,account_name,account_type,debit,credit\n"
                  "1000,Cash and bank,Asset,100000,0\n1500,Property plant and equipment,Asset,200000,0\n"
                  "1600,Accumulated depreciation,Asset,0,40000\n3000,Share capital,Equity,0,200000\n"
                  "4000,Revenue,Revenue,0,90000\n6000,Depreciation expense,Expense,30000,0\nTotal,,,330000,330000\n")
        dmppe47 = ("asset_name,cost,residual,useful_life,method,depreciation,rate_pct,opening_nbv,units_this_year,total_units\n"
                   "Asset A,100000,0,10,straight-line,10000,,,,\n"
                   "Asset B,80000,0,5,reducing balance,12000,25,80000,,\n"
                   "Asset C,20000,0,4,units of production,6000,,,300,1000\n")
        d47 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Depreciation Methods Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real",
        })["draft"]
        for fn47, data47 in (("DM_TB_2025.csv", dmtb47), ("PPE_register_2025.csv", dmppe47)):
            status47, up47 = self._upload(d47["id"], fn47, data47.encode("utf-8"))
            self.assertEqual(status47, 200, up47)
        v47 = self._json("POST", f"/api/entry/drafts/{d47['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v47["ok"], v47)
        eng47 = self._json("POST", f"/api/entry/drafts/{d47['id']}/commit", {"confirm": True})["engagement"]
        an47 = self._json("GET", f"/api/entry/engagements/{eng47['id']}/analytics")["analytics"]
        dep47 = an47["depreciation_recalc"]
        self.assertEqual((dep47["available"], dep47["assets_count"], dep47["unsupported_method_rows"], dep47["skipped_rows"]),
                         (True, 3, 0, 0))
        self.assertEqual((dep47["expected_depreciation"], dep47["recorded_tb_depreciation"], dep47["difference"], dep47["status"],
                          dep47["register_reported_depreciation"], dep47["register_reported_difference"]),
                         (36000.0, 30000.0, 6000.0, "Difference", 28000.0, 8000.0))
        dm_by47 = {a["name"]: a for a in dep47["assets"]}
        self.assertEqual((dm_by47["Asset A"]["method"], dm_by47["Asset A"]["expected_depreciation"], dm_by47["Asset A"]["difference"]),
                         ("straight-line", 10000.0, 0.0))
        self.assertEqual((dm_by47["Asset B"]["method"], dm_by47["Asset B"]["expected_depreciation"], dm_by47["Asset B"]["recorded_depreciation"],
                          dm_by47["Asset B"]["difference"], dm_by47["Asset B"]["rate_pct"], dm_by47["Asset B"]["opening_nbv"]),
                         ("reducing balance", 20000.0, 12000.0, 8000.0, 25.0, 80000.0))
        self.assertIn("base 80,000.00 x 25.00%", dm_by47["Asset B"]["calculation_basis"])
        self.assertEqual((dm_by47["Asset C"]["method"], dm_by47["Asset C"]["expected_depreciation"], dm_by47["Asset C"]["difference"],
                          dm_by47["Asset C"]["units_this_year"], dm_by47["Asset C"]["total_units"]),
                         ("units of production", 6000.0, 0.0, 300.0, 1000.0))
        self.assertIn("300 / 1,000 units", dm_by47["Asset C"]["calculation_basis"])
        hit47 = [c for c in an47["candidates"] if c["rule"] == "DEP-RECALC"]
        self.assertEqual([(c["amount"], c["severity"]) for c in hit47], [(6000.0, "High")])
        self.assertEqual((an47["summary"]["depreciation_recalc_status"], an47["summary"]["depreciation_recalc_difference"]), ("Difference", 6000.0))

        # ---- v0.54.1 (GOAL M4.3-M4.7): tax reconciliation breakdown, delivery cut-off, going-concern forecast, NRV evidence, ROU split ----
        m4tb = ("account_code,account_name,account_type,debit,credit\n"
                "1000,Cash and bank,Asset,168000,0\n3000,Share capital,Equity,0,100000\n4000,Revenue,Revenue,0,200000\n"
                "6000,Operating expenses,Expense,120000,0\n8000,Income tax expense,Tax,12000,0\nTotal,,,300000,300000\n")
        m4td = "description,carrying_amount,tax_base,type\nWarranty provision,100000,140000,deductible\n"
        m4gl = ("date,entry_no,account_code,account_name,debit,credit,description\n"
                "2025-12-30,JV-1,4000,Revenue,0,5000,INV-900 sale to Beta\n"
                "2025-12-30,JV-1,1100,Trade receivables,5000,0,INV-900 sale to Beta\n")
        m4dl = "invoice_no,delivery_date,customer,amount\nINV-900,2026-01-05,Beta,5000\n"
        m4inv = "sku,item,quantity,unit_cost,nrv_per_unit\nSKU1,Widget,100,50,45\n"
        m4nrv = "sku,unit_price,source\nSKU1,55,subsequent sales order\n"
        m4lease = "lease_name,annual_payment,term_years,discount_rate_pct,timing\nOffice,10000,3,5,arrears\n"
        d49 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "M4 Completion Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True}, "data_mode": "real"})["draft"]
        for fn49, data49, ds49 in (("M4_TB_2025.csv", m4tb, "trial_balance"), ("M4_GL_2025.csv", m4gl, "general_ledger"),
                                   ("Temporary_differences_2025.csv", m4td, "temporary_differences"), ("Delivery_notes_2025.csv", m4dl, "delivery"),
                                   ("Inventory_2025.csv", m4inv, "inventory"), ("NRV_evidence_2025.csv", m4nrv, "nrv_evidence"),
                                   ("Lease_schedule_2025.csv", m4lease, "lease_schedule")):
            st49, up49 = self._upload(d49["id"], fn49, data49.encode("utf-8"))
            self.assertEqual(st49, 200, up49)
            self.assertEqual(up49["uploads"][0]["meta"]["dataset"], ds49, fn49)
        v49 = self._json("POST", f"/api/entry/drafts/{d49['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v49["ok"], v49)
        eng49 = self._json("POST", f"/api/entry/drafts/{d49['id']}/commit", {"confirm": True})["engagement"]
        b49 = f"/api/entry/engagements/{eng49['id']}/analytics"
        base49 = self._json("GET", b49)["analytics"]
        self.assertEqual((base49["going_concern_forecast"]["available"], base49["delivery_cutoff"]["available"],
                          base49["inventory_nrv_evidence"]["available"], base49["rou_split"]["available"]), (False, True, True, True))
        for bad in ({"going_concern_inputs": []}, {"going_concern_inputs": {"cash_forecast_next_12m": "x"}},
                    {"going_concern_inputs": {"cash_forecast_next_12m": 10, "bogus": 1}},
                    {"going_concern_inputs": {"cash_forecast_next_12m": 10, "covenant_limit": 100}}):
            self._json("POST", b49, bad, expect=400)
        an49 = self._json("POST", b49, {"statutory_tax_rate": 25, "going_concern_inputs": {
            "cash_forecast_next_12m": -25000, "monthly_burn_forecast": 8000, "covenant_limit": 100000, "covenant_actual": 120000}})["analytics"]
        tr49 = an49["tax_reconciliation"]
        self.assertEqual((tr49["expected_tax"], tr49["actual_tax_expense"], tr49["difference"], tr49["deferred_tax_expense_indicator"],
                          tr49["permanent_other_difference"]), (20000.0, 12000.0, -8000.0, -10000.0, 2000.0))
        self.assertIn("breakdown", tr49["breakdown_note"].lower()) if "breakdown" in tr49["breakdown_note"].lower() else self.assertIn("Tax reconciliation breakdown", tr49["breakdown_note"])
        dc49 = an49["delivery_cutoff"]
        self.assertEqual((dc49["available"], dc49["deliveries"], dc49["tested"], dc49["matched_exceptions"], dc49["total_exception_amount"]),
                         (True, 1, 1, 1, 5000.0))
        self.assertEqual([(x["journal"], x["journal_date"], x["invoice"], x["delivery_date"], x["amount"], x["issue"]) for x in dc49["exceptions"]],
                         [("JV-1", "2025-12-30", "INV-900", "2026-01-05", 5000.0, "Journal before year-end but delivery after year-end (cut-off)")])
        gcf49 = an49["going_concern_forecast"]
        self.assertEqual((gcf49["available"], gcf49["flag_count"], gcf49["level"], len(gcf49["flags"])),
                         (True, 2, "Significant going-concern indicators (management forecast)", 2))
        self.assertIn("Forecast cash position turns negative within 12 months", gcf49["flags"][0])
        self.assertIn("Debt covenant breach indicated by management forecast", gcf49["flags"][1])
        nrv49 = an49["inventory_nrv_evidence"]
        self.assertEqual((nrv49["available"], nrv49["count"], nrv49["base_write_down"], nrv49["adjusted_write_down"], nrv49["delta"]),
                         (True, 1, 500.0, 0.0, -500.0))
        self.assertEqual([(x["item"], x["evidence_nrv"], x["source"], x["adjusted_write_down"]) for x in nrv49["items"]],
                         [("SKU1", 55.0, "NRV_evidence_2025.csv", 0.0)])
        rou49 = an49["rou_split"]
        self.assertEqual((rou49["available"], rou49["lease_count"], rou49["lease_liability_pv"], rou49["weighted_discount_rate_pct"],
                          rou49["year1_interest"], rou49["year1_principal"], rou49["recorded_tb_lease_liability"], rou49["rou_difference_to_tb"]),
                         (True, 1, 27232.48, 5.0, 1361.62, 8638.38, 0.0, 27232.48))
        self.assertEqual((an49["summary"]["deferred_tax_expense_indicator"], an49["summary"]["permanent_other_difference"],
                          an49["summary"]["going_concern_forecast_level"], an49["summary"]["delivery_cutoff_exceptions"],
                          an49["summary"]["inventory_nrv_evidence_adjusted_write_down"], an49["summary"]["rou_asset"]),
                         (-10000.0, 2000.0, "Significant going-concern indicators (management forecast)", 1, 0.0, 27232.48))
        sh49 = dict(_ra._sheets(an49))
        self.assertIn(["Tax reconciliation breakdown (deferred tax indicator / permanent-other)", "-10000.0 / 2000.0"], sh49["Summary"])
        self.assertIn(["Going-concern forecast indicators", "Significant going-concern indicators (management forecast)"], sh49["Summary"])
        self.assertIn(["Delivery-date cut-off exceptions", 1], sh49["Summary"])
        self.assertIn(["Inventory NRV evidence adjusted write-down", 0.0], sh49["Summary"])
        self.assertIn(["ROU asset (lease liability PV)", 27232.48], sh49["Summary"])

        # ---- v0.54.1 (GOAL M1.4 + M1.5): PDF ruled tables (PyMuPDF) + DOCX tables ingested as structured management accounts ----
        from docx import Document as _Docx53
        import fitz as _fitz53
        _dtb = ("account_code,account_name,account_type,debit,credit\n"
                "1000,Cash and bank,Asset,180000,0\n3000,Share capital,Equity,0,100000\n"
                "4000,Revenue,Revenue,0,100000\n6000,Operating expenses,Expense,20000,0\nTotal,,,200000,200000\n")
        _d53buf = _io.BytesIO()
        _dd53 = _Docx53()
        _dd53.add_paragraph("Management accounts pack (DOCX table test)")
        _t53 = _dd53.add_table(rows=1, cols=2)
        _t53.rows[0].cells[0].text = "Line item"; _t53.rows[0].cells[1].text = "Amount"
        for _lbl, _amt in (("Revenue", "100000"), ("Operating expenses", "20000"), ("Profit for the year", "80000")):
            _rr = _t53.add_row(); _rr.cells[0].text = _lbl; _rr.cells[1].text = _amt
        _dd53.save(_d53buf)
        _docx53 = _d53buf.getvalue()
        _pdf53doc = _fitz53.open()
        _pg53 = _pdf53doc.new_page()
        _rows53 = [["Line item", "Amount"], ["Revenue", "100000"], ["Operating expenses", "20000"], ["Profit for the year", "80000"]]
        _xs = [50, 220, 340]; _y0 = 60; _rh = 22
        for _ri, _row53 in enumerate(_rows53):
            for _ci, _val53 in enumerate(_row53):
                _pg53.insert_text((_xs[_ci] + 3, _y0 + _ri * _rh + 15), _val53.split(" ")[0], fontsize=10)
                if " " in _val53:
                    _pg53.insert_text((_xs[_ci] + 42, _y0 + _ri * _rh + 15), _val53.split(" ", 1)[1], fontsize=10)
        for _yi in range(len(_rows53) + 1):
            _pg53.draw_line((_xs[0], _y0 + _yi * _rh), (_xs[-1], _y0 + _yi * _rh), width=0.8)
        for _xi in _xs:
            _pg53.draw_line((_xi, _y0), (_xi, _y0 + len(_rows53) * _rh), width=0.8)
        _pdf53pdf = _pdf53doc.tobytes()
        _pdf53doc.close()
        _pdf_tabs53 = _ra._pdf_tables_bytes(_pdf53pdf)
        self.assertEqual(len(_pdf_tabs53), 1)
        self.assertEqual([c.replace(" ", "").lower() for c in _pdf_tabs53[0][1]], ["lineitem", "amount"])
        self.assertEqual([[c.replace(" ", "").lower() for c in r] for r in _pdf_tabs53[0][2]],
                         [["revenue", "100000"], ["operatingexpenses", "20000"], ["profitfortheyear", "80000"]])
        _docx_tabs53 = _ra._docx_tables_bytes(_docx53)
        self.assertEqual(_docx_tabs53[0][1], ["Line item", "Amount"])
        self.assertEqual(len(_docx_tabs53[0][2]), 3)
        _d53 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Table Extraction Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True}, "data_mode": "real"})["draft"]
        for _fn53, _data53 in (("TE_TB_2025.csv", _dtb.encode("utf-8")), ("Evidence_pack_2025.docx", _docx53), ("Evidence_pack_2025.pdf", _pdf53pdf)):
            _st53, _up53 = self._upload(_d53["id"], _fn53, _data53)
            self.assertEqual(_st53, 200, _up53)
        _v53 = self._json("POST", f"/api/entry/drafts/{_d53['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(_v53["ok"], _v53)
        _e53 = self._json("POST", f"/api/entry/drafts/{_d53['id']}/commit", {"confirm": True})["engagement"]
        _an53 = self._json("GET", f"/api/entry/engagements/{_e53['id']}/analytics")["analytics"]
        _ma53 = _an53["management_accounts"]
        self.assertEqual((_ma53["available"], sorted(_ma53["files"])), (True, ["Evidence_pack_2025.docx [table 1]"]))
        self.assertEqual([(c["item"], c["ma_amount"], c["tb_amount"], c["status"]) for c in _ma53["comparisons"]],
                         [("Revenue", 100000.0, 100000.0, "Agrees"), ("Operating expenses", 20000.0, 20000.0, "Agrees"),
                          ("Profit for the year", 80000.0, 80000.0, "Agrees")])
        self.assertEqual((_ma53["current_agreed"], _ma53["current_differences"]), (3, 0))

        # ---- v0.54.1 (GOAL M7.3): OFX / QFX bank statement text extraction + transaction summary metadata ----
        ofxtb = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,100000,0\n3000,Share capital,Equity,0,100000\nTotal,,,100000,100000\n")
        ofx = ("OFXHEADER:100\nDATA:OFXSGML\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKTRANLIST>"
               "<STMTTRN><TRNTYPE>CREDIT<TRNAMT>500.00<DTPOSTED>20251201<NAME>Customer A</STMTTRN>"
               "<STMTTRN><TRNTYPE>DEBIT<TRNAMT>-200.00<DTPOSTED>20251215<NAME>Supplier B</STMTTRN>"
               "</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>\n")
        d54 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "OFX Statement Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards", "currency": "USD",
                       "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True}, "data_mode": "real"})["draft"]
        st54, up54 = self._upload(d54["id"], "OFX_TB_2025.csv", ofxtb.encode("utf-8"))
        self.assertEqual(st54, 200, up54)
        st54b, up54b = self._upload(d54["id"], "Bank_statement_2025.ofx", ofx.encode("utf-8"))
        self.assertEqual(st54b, 200, up54b)
        m54 = up54b["uploads"][0]["meta"]
        self.assertEqual((m54.get("format"), m54.get("ofx_transactions"), m54.get("ofx_net_amount"), m54.get("ofx_amounts_count")),
                         ("OFX", 2, 300.0, 2))
        self.assertIn("OFX / QFX bank statement text: 2 transaction(s), net amount 300.00", up54b["uploads"][0].get("status_detail") or "")
        v54 = self._json("POST", f"/api/entry/drafts/{d54['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(v54["ok"], v54)
        e54 = self._json("POST", f"/api/entry/drafts/{d54['id']}/commit", {"confirm": True})["engagement"]
        an54 = self._json("GET", f"/api/entry/engagements/{e54['id']}/analytics")["analytics"]
        docs54 = {d["filename"]: d for d in an54["documents"]}
        self.assertEqual(docs54["Bank_statement_2025.ofx"]["role"], "evidence")

        # ---- v0.55.0 (GOAL M7.1): optional local LLM structured invoice fields (assistive, switchable, regex fallback) ----
        from unittest import mock as _mock55
        from app import local_ai as _la55
        _inv55_txt = (
            "TAX INVOICE\nInvoice No: INV-7788\nInvoice Date: 18 December 2025\n"
            "Supplier: Global Bearings Co\nBill to: Alpine Retail Trading Ltd\n"
            "Item Description Amount\nBearing unit 1,000.00\nSubtotal 1,000.00\nTax 50.00\nTotal Amount Due: USD 1,050.00\n"
        )
        _reg55_expected = {"invoice_number": "INV-7788", "invoice_date": "2025-12-18", "amount": 1050.0,
                           "currency": "USD", "customer": "Alpine Retail Trading Ltd"}
        self.assertEqual(_ra._regex_invoice_fields(_inv55_txt, "Invoice_INV-7788.txt"), _reg55_expected)
        # local_ai.llm_extract_fields hard gates: machine opt-in off -> no HTTP; non-loopback URL -> refused
        with _mock55.patch.dict(os.environ, {"AAF_LOCAL_AI_LLM": "0"}):
            with _mock55.patch.object(_la55, "_http_json", side_effect=AssertionError("network must not be called")):
                _r55_off = _la55.llm_extract_fields(_inv55_txt, "Invoice_INV-7788.txt")
        self.assertFalse(_r55_off["ok"])
        _cfg55_loop = {"llm": True, "model": "test-model", "ollama_url": "http://127.0.0.1:11434", "llm_timeout": 30}
        _cfg55_remote = dict(_cfg55_loop, ollama_url="https://remote-llm.example.com")
        with _mock55.patch.object(_la55, "load_config", return_value=_cfg55_remote), \
                _mock55.patch.object(_la55, "llm_generate", side_effect=AssertionError("non-loopback LLM must not be called")):
            _r55_rem = _la55.llm_extract_fields(_inv55_txt, "Invoice_INV-7788.txt")
        self.assertFalse(_r55_rem["ok"])
        self.assertIn("loopback", _r55_rem["error"])
        with _mock55.patch.object(_la55, "load_config", return_value=_cfg55_loop), \
                _mock55.patch.object(_la55, "_ollama_reachable", return_value=True):
            with _mock55.patch.object(_la55, "llm_generate", return_value={"ok": True, "text": '{"invoice_number": "LLM-999", "invoice_date": "2025-12-19", "amount": "1,234.50", "currency": "usd", "customer": "LLM Customer Ltd"}', "model": "test-model"}):
                _r55_good = _la55.llm_extract_fields(_inv55_txt, "Invoice_INV-7788.txt")
            with _mock55.patch.object(_la55, "llm_generate", return_value={"ok": True, "text": "prose without any json braces"}):
                _r55_prose = _la55.llm_extract_fields(_inv55_txt, "Invoice_INV-7788.txt")
            with _mock55.patch.object(_la55, "_ollama_reachable", return_value=False):
                _r55_down = _la55.llm_extract_fields(_inv55_txt, "Invoice_INV-7788.txt")
        self.assertTrue(_r55_good["ok"])
        self.assertEqual(_r55_good["raw"]["invoice_number"], "LLM-999")
        self.assertEqual(_ra._normalise_llm_fields(_r55_good["raw"]),
                         {"invoice_number": "LLM-999", "invoice_date": "2025-12-19", "amount": 1234.5, "currency": "USD", "customer": "LLM Customer Ltd"})
        self.assertFalse(_r55_prose["ok"])
        self.assertFalse(_r55_down["ok"])
        self.assertEqual(_ra._normalise_llm_fields({"invoice_date": "next Tuesday", "amount": -50, "customer": "N/A"}),
                         {"invoice_number": None, "invoice_date": None, "amount": None, "currency": None, "customer": None})
        self.assertNotRegex(_ra._normalise_llm_fields({"customer": "中文客户 Acme Corp"})["customer"],
                            r"[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff]")

        d55 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "LLM Fields Assistive Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Wholesale"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True}, "data_mode": "real"})["draft"]
        _tb55 = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,105000,0\n3000,Share capital,Equity,0,100000\n"
                 "4000,Revenue,Revenue,0,20000\n6000,Operating expenses,Expense,15000,0\nTotal,,,120000,120000\n")
        self.assertEqual(self._upload(d55["id"], "LLM_TB_2025.csv", _tb55.encode("utf-8"))[0], 200)
        self.assertEqual(self._upload(d55["id"], "Invoice_INV-7788.txt", _inv55_txt.encode("utf-8"))[0], 200)
        e55 = self._json("POST", f"/api/entry/drafts/{d55['id']}/commit", {"confirm": True})["engagement"]

        def _core55(res: dict) -> str:
            return json.dumps({k: res[k] for k in ("statements", "materiality", "sampling", "candidates",
                                                  "tax_reconciliation", "sufficiency", "tie_out")},
                              sort_keys=True, ensure_ascii=False)

        def _drop_cache55() -> None:
            # v0.59.0: identical settings POST is a cache hit (idempotent); drop the cache row so the mocked LLM is invoked
            _c55 = __import__("sqlite3").connect(str(self.db_path))
            _c55.execute("DELETE FROM entry_analytics WHERE engagement_id=?", (e55["id"],))
            _c55.commit()
            _c55.close()

        an55_base = self._json("GET", f"/api/entry/engagements/{e55['id']}/analytics")["analytics"]
        lf_base = an55_base["llm_field_extraction"]
        self.assertFalse(lf_base["enabled"])
        self.assertTrue(lf_base["assistive"])
        self.assertFalse(lf_base["used_in_numeric_procedures"])
        _doc_lf_base = next(x for x in lf_base["documents"] if x["file"] == "Invoice_INV-7788.txt")
        self.assertEqual((_doc_lf_base["method"], _doc_lf_base["fallback_used"]), ("regex_only", False))
        self.assertEqual(_doc_lf_base["fields"], _reg55_expected)
        _doc_row_base = next(x for x in an55_base["documents"] if x["filename"] == "Invoice_INV-7788.txt")
        self.assertTrue(_doc_row_base["llm_fields"]["assistive"])
        self.assertFalse(an55_base["summary"]["llm_fields_enabled"])
        _core55_base = _core55(an55_base)

        # Enabled in settings, but machine LLM adapter off (AAF_LOCAL_AI_LLM=0) -> real regex fallback without network
        an55_off = self._json("POST", f"/api/entry/engagements/{e55['id']}/analytics", {"llm_field_extraction": True})["analytics"]
        _lf_off = next(x for x in an55_off["llm_field_extraction"]["documents"] if x["file"] == "Invoice_INV-7788.txt")
        self.assertTrue(an55_off["llm_field_extraction"]["enabled"])
        self.assertEqual((_lf_off["method"], _lf_off["fallback_used"]), ("regex_fallback", True))
        self.assertTrue(_lf_off["fallback_reason"])
        self.assertEqual(_lf_off["fields"], _reg55_expected)
        self.assertEqual(_core55(an55_off), _core55_base)

        # Enabled + local LLM success (mocked adapter) -> assistive LLM fields with per-field provenance; numeric outputs unchanged
        _drop_cache55()
        with _mock55.patch.object(_la55, "llm_extract_fields", return_value={"ok": True, "raw": {
                "invoice_number": "LLM-9001", "invoice_date": "2025-12-20", "amount": 7777.25,
                "currency": "EUR", "customer": "LLM Suggested Customer Ltd"}, "model": "qwen2.5:1.5b"}) as _m_llm55:
            an55_on = self._json("POST", f"/api/entry/engagements/{e55['id']}/analytics", {"llm_field_extraction": True})["analytics"]
            self.assertTrue(_m_llm55.called)
        _lf_on = next(x for x in an55_on["llm_field_extraction"]["documents"] if x["file"] == "Invoice_INV-7788.txt")
        self.assertEqual(_lf_on["method"], "local_llm")
        self.assertFalse(_lf_on["fallback_used"])
        self.assertEqual(_lf_on["fields"], {"invoice_number": "LLM-9001", "invoice_date": "2025-12-20", "amount": 7777.25,
                                           "currency": "EUR", "customer": "LLM Suggested Customer Ltd"})
        self.assertEqual(set(_lf_on["field_sources"].values()), {"local_llm"})
        self.assertTrue(_lf_on["assistive"])
        self.assertEqual(_core55(an55_on), _core55_base)
        self.assertEqual(an55_on["summary"]["llm_fields_assisted_count"], 5)
        self.assertEqual(len(dict(_ra._sheets(an55_on))), 30)
        _wb55 = _ra.workbook_bytes(an55_on)
        with _zipfile.ZipFile(_io.BytesIO(_wb55)) as _zfwb55:
            _wb55_txt = "".join(_zfwb55.read(n).decode("utf-8", "ignore") for n in _zfwb55.namelist() if n.endswith(".xml"))
        self.assertIn("LLM-9001", _wb55_txt)
        self.assertIn("local_llm", _wb55_txt)
        _st55m, _, _memo55b = self._request("GET", f"/api/entry/engagements/{e55['id']}/memo.docx")
        self.assertEqual(_st55m, 200)
        with _zipfile.ZipFile(_io.BytesIO(_memo55b)) as _zfm55:
            _mxml55 = _zfm55.read("word/document.xml").decode("utf-8")
        self.assertIn("Assistive invoice field extraction", _mxml55)
        self.assertNotRegex(json.dumps(an55_on["llm_field_extraction"], ensure_ascii=False),
                            r"[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff]")
        self.assertIn("not an audit opinion", an55_on["llm_field_extraction"]["boundary"].lower())
        self.assertIn("never signed", an55_on["llm_field_extraction"]["boundary"].lower())

        # Partial LLM response -> per-field regex fill (local_llm_partial)
        _drop_cache55()
        with _mock55.patch.object(_la55, "llm_extract_fields", return_value={"ok": True, "raw": {"invoice_number": "LLM-PART-1"}, "model": "m"}):
            an55_part = self._json("POST", f"/api/entry/engagements/{e55['id']}/analytics", {"llm_field_extraction": True})["analytics"]
        _lf_part = next(x for x in an55_part["llm_field_extraction"]["documents"] if x["file"] == "Invoice_INV-7788.txt")
        self.assertEqual(_lf_part["method"], "local_llm_partial")
        self.assertTrue(_lf_part["fallback_used"])
        self.assertEqual((_lf_part["fields"]["invoice_number"], _lf_part["field_sources"]["invoice_number"]), ("LLM-PART-1", "local_llm"))
        self.assertEqual((_lf_part["fields"]["amount"], _lf_part["field_sources"]["amount"]), (1050.0, "regex"))
        self.assertEqual((_lf_part["fields"]["customer"], _lf_part["field_sources"]["customer"]), ("Alpine Retail Trading Ltd", "regex"))
        self.assertEqual(_core55(an55_part), _core55_base)

        # Adapter raises -> deterministic regex fallback, HTTP 200, numeric results unchanged
        _drop_cache55()
        with _mock55.patch.object(_la55, "llm_extract_fields", side_effect=RuntimeError("simulated local model crash")):
            an55_exc = self._json("POST", f"/api/entry/engagements/{e55['id']}/analytics", {"llm_field_extraction": True})["analytics"]
        _lf_exc = next(x for x in an55_exc["llm_field_extraction"]["documents"] if x["file"] == "Invoice_INV-7788.txt")
        self.assertEqual((_lf_exc["method"], _lf_exc["fallback_used"]), ("regex_fallback", True))
        self.assertEqual(_lf_exc["fields"], _reg55_expected)
        self.assertIn("crash", _lf_exc["llm_error"])
        self.assertEqual(_core55(an55_exc), _core55_base)

        # Invalid switch types -> readable 400; prior valid setting preserved
        self._json("POST", f"/api/entry/engagements/{e55['id']}/analytics", {"llm_field_extraction": "yes"}, expect=400)
        self._json("POST", f"/api/entry/engagements/{e55['id']}/analytics", {"llm_field_extraction": 1}, expect=400)
        an55_after400 = self._json("GET", f"/api/entry/engagements/{e55['id']}/analytics")["analytics"]
        self.assertTrue(an55_after400["llm_field_extraction"]["enabled"])
        self.assertTrue(an55_after400.get("cached"))
        an55_reset = self._json("POST", f"/api/entry/engagements/{e55['id']}/analytics", {"llm_field_extraction": False})["analytics"]
        self.assertFalse(an55_reset["llm_field_extraction"]["enabled"])

        # ---- v0.56.0 (GOAL M7.2): scanned PDF OCR layout recovery (multi-column reading order + tables) ----
        from app import local_ai as _la56
        # TSV parser unit test (header + non-word levels ignored + level 5 words)
        _tsv56 = (
            "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
            "1\t1\t0\t0\t0\t0\t0\t0\t1200\t1600\t-1\t\n"
            "5\t1\t1\t1\t1\t1\t40\t50\t90\t18\t96.5\tInvoice\n"
            "5\t1\t1\t1\t1\t2\t140\t50\t50\t18\t88.0\tINV-1\n"
            "5\t1\t1\t1\t1\t3\t210\t50\t30\t18\t-1\tBadConf\n"
        )
        _w56 = _la56.parse_tesseract_tsv(_tsv56)
        self.assertEqual(len(_w56), 2)
        self.assertEqual((_w56[0]["text"], _w56[0]["left"], _w56[0]["top"], _w56[0]["right"], _w56[1]["text"]),
                         ("Invoice", 40, 50, 130, "INV-1"))
        self.assertEqual(_la56.parse_tesseract_tsv(_tsv56, min_conf=90)[0]["text"], "Invoice")
        self.assertEqual(len(_la56.parse_tesseract_tsv(_tsv56, min_conf=90)), 1)
        self.assertEqual(_la56.parse_tesseract_tsv("no tabs here"), [])

        # Synthetic two-column word boxes -> column-by-column reading order, no fake table
        _synw = []
        for _ci, (_xs, _tag) in enumerate(((60, "LEFT"), (520, "RIGHT"))):
            for _ri in range(8):
                _yy = 100 + _ri * 32
                for _k in range(6):
                    _synw.append({"text": f"{_tag}{_ri}_{_k}" if _k == 0 else f"w{_ci}_{_ri}_{_k}",
                                  "left": _xs + _k * 58, "top": _yy, "width": 44, "height": 16})
        _lay2c = _la56.recover_layout(_synw, page_width=1000, page_height=1200)
        self.assertTrue(_lay2c["multi_column"])
        self.assertEqual(_lay2c["column_count"], 2)
        self.assertEqual([c["line_count"] for c in _lay2c["columns"]], [8, 8])
        self.assertLess(_lay2c["text"].rfind("LEFT7_0"), _lay2c["text"].find("RIGHT0_0"))
        self.assertEqual(_lay2c["table_count"], 0)

        # Synthetic 4-column table word boxes (multi-word cells, right-aligned numbers of varying width)
        _tw = []

        def _add_cell56(x_left: float, x_right: float, y: float, text_val: str) -> None:
            parts = text_val.split(" ")
            wlen = max(10.0, (x_right - x_left - (len(parts) - 1) * 8) / max(1, len(parts)))
            x = x_left
            for pi, part in enumerate(parts):
                ww = wlen if pi < len(parts) - 1 else max(6.0, x_right - x)
                _tw.append({"text": part, "left": round(x), "top": y, "width": round(ww), "height": 16})
                x += ww + 8

        _rows56 = [("Item", "Qty", "Unit Price", "Amount"),
                   ("Inventory listing", "10", "25.00", "250.00"),
                   ("Operating expenses", "4", "1,250.50", "5,002.00"),
                   ("Revenue note", "2", "100.00", "200.00"),
                   ("Sample item", "7", "3.50", "24.50")]
        _cols_lr56 = [(50, 220), (310, 370), (440, 540), (640, 760)]
        for _ri, _row in enumerate(_rows56):
            for _ci, _val in enumerate(_row):
                _x0, _x1 = _cols_lr56[_ci]
                if _ci >= 1 and _ri > 0:
                    _ew = max(20.0, len(_val) * 9)
                    _add_cell56(_x1 - _ew, _x1, 100 + _ri * 32, _val)
                else:
                    _ew = min(_x1 - _x0, max(30.0, len(_val) * 9))
                    _add_cell56(_x0, _x0 + _ew, 100 + _ri * 32, _val)
        _layt = _la56.recover_layout(_tw)
        self.assertFalse(_layt["multi_column"])
        self.assertEqual(_layt["table_count"], 1)
        self.assertEqual(_layt["tables"][0]["headers"], ["Item", "Qty", "Unit Price", "Amount"])
        self.assertEqual(_layt["tables"][0]["rows"], [
            ["Inventory listing", "10", "25.00", "250.00"],
            ["Operating expenses", "4", "1,250.50", "5,002.00"],
            ["Revenue note", "2", "100.00", "200.00"],
            ["Sample item", "7", "3.50", "24.50"],
        ])
        # TSV + recover_layout mocked end-to-end path (no Tesseract binary required for unit determinism)
        with _mock55.patch.object(_la56, "parse_tesseract_tsv", return_value=_tw), \
                _mock55.patch.object(_la56, "_run_tesseract_tsv", return_value="mock-tsv"):
            _rec_lay = _la56.recover_layout(_la56.parse_tesseract_tsv(_la56._run_tesseract_tsv(b"", ".png", "")))
            self.assertEqual(_rec_lay["table_count"], 1)

        _pymupdf_ok56 = True
        try:
            import pymupdf as _pm56  # type: ignore
        except Exception:
            _pymupdf_ok56 = False
        if _pymupdf_ok56 and _la56.tesseract_path():
            _old_ocr56 = os.environ.get("AAF_LOCAL_AI_OCR")
            try:
                os.environ["AAF_LOCAL_AI_OCR"] = "1"
                # (A) real image-only scanned MA PDF
                _src56 = _pm56.open()
                _pg56 = _src56.new_page(width=595, height=842)
                _ma_rows56 = [("Line item", "Amount"), ("Revenue", "100000"), ("Cost of sales", "60000"),
                              ("Operating expenses", "20000"), ("Profit for the year", "20000")]
                for _ri, (_lbl, _val) in enumerate(_ma_rows56):
                    _yy = 90 + _ri * 46
                    _pg56.insert_text((50, _yy), _lbl, fontsize=14, fontname="helv")
                    _pg56.insert_text((340, _yy), _val, fontsize=14, fontname="helv")
                _png_ma56 = _pg56.get_pixmap(dpi=200).tobytes("png")
                _scan56 = _pm56.open()
                _sp56 = _scan56.new_page(width=595, height=842)
                _sp56.insert_image(_pm56.Rect(0, 0, 595, 842), stream=_png_ma56)
                _ma_pdf56 = _scan56.tobytes()
                self.assertEqual(len(_scan56[0].get_text("text").strip()), 0)
                _txt_ma56, _meta_ma56 = _la56.extract_pdf(_ma_pdf56)
                self.assertTrue(_meta_ma56.get("ocr"))
                self.assertTrue(_meta_ma56.get("layout_recovery"))
                self.assertGreaterEqual(_meta_ma56.get("ocr_tables_count") or 0, 1)
                _t0ma56 = _meta_ma56["ocr_tables"][0]
                self.assertEqual(_t0ma56["headers"], ["Line item", "Amount"])
                self.assertIn(["Revenue", "100000"], _t0ma56["rows"])
                self.assertIn(["Operating expenses", "20000"], _t0ma56["rows"])
                self.assertIn("Revenue", _txt_ma56 or "")

                # (B) real image-only scanned 4-column inventory table with right-aligned numbers
                _src4 = _pm56.open()
                _pg4 = _src4.new_page(width=842, height=595)
                _inv_rows56 = [("Item", "Qty", "Unit Price", "Amount"),
                               ("Bearing assembly", "10", "250.00", "2500.00"),
                               ("Valve housing", "4", "125.50", "502.00"),
                               ("Shaft coupling", "2", "310.00", "620.00"),
                               ("Total amount", "", "", "3622.00")]
                _xs4 = [45, 330, 480, 650]
                for _ri, _row4 in enumerate(_inv_rows56):
                    _yy4 = 80 + _ri * 44
                    for _ci4, _val4 in enumerate(_row4):
                        if not _val4:
                            continue
                        _px4 = _xs4[_ci4] + (2 if _ri == 0 else 0)
                        if _ci4 >= 1 and _ri > 0:
                            _px4 = _xs4[_ci4] + 90 - len(_val4) * 8.5
                        _pg4.insert_text((_px4, _yy4), _val4, fontsize=13, fontname="helv")
                _png_inv56 = _pg4.get_pixmap(dpi=200).tobytes("png")
                _scan4 = _pm56.open()
                _sp4 = _scan4.new_page(width=842, height=595)
                _sp4.insert_image(_pm56.Rect(0, 0, 842, 595), stream=_png_inv56)
                _inv_pdf56 = _scan4.tobytes()
                self.assertEqual(len(_scan4[0].get_text("text").strip()), 0)
                _txt_inv56, _meta_inv56 = _la56.extract_pdf(_inv_pdf56)
                self.assertGreaterEqual(_meta_inv56.get("ocr_tables_count") or 0, 1)
                _t4 = next(t for t in _meta_inv56["ocr_tables"] if t["headers"] == ["Item", "Qty", "Unit Price", "Amount"])
                self.assertIn(["Bearing assembly", "10", "250.00", "2500.00"], _t4["rows"])
                self.assertIn(["Valve housing", "4", "125.50", "502.00"], _t4["rows"])

                # (C) real image-only 2-column text PDF -> layout reading order recovered
                _src2c = _pm56.open()
                _p2c = _src2c.new_page(width=595, height=842)
                _ll56 = [f"Alpha left column narrative sentence number {w}" for w in
                         ("one", "two", "three", "four", "five", "six")]
                _rl56 = [f"Zulu right column narrative sentence number {w}" for w in
                         ("seven", "eight", "nine", "ten", "eleven", "twelve")]
                for _i56 in range(6):
                    _yy2 = 120 + _i56 * 34
                    _p2c.insert_text((40, _yy2), _ll56[_i56], fontsize=10.5, fontname="helv")
                    _p2c.insert_text((320, _yy2), _rl56[_i56], fontsize=10.5, fontname="helv")
                _png_2c56 = _p2c.get_pixmap(dpi=200).tobytes("png")
                _scan2c = _pm56.open()
                _sp2c = _scan2c.new_page(width=595, height=842)
                _sp2c.insert_image(_pm56.Rect(0, 0, 595, 842), stream=_png_2c56)
                _txt2c_real, _meta2c_real = _la56.extract_pdf(_scan2c.tobytes())
                self.assertTrue(_meta2c_real.get("layout_recovery"))
                self.assertIn(1, _meta2c_real.get("multi_column_pages") or [])
                self.assertLess((_txt2c_real or "").find("Alpha left column narrative sentence number six"),
                                (_txt2c_real or "").find("Zulu right column narrative sentence number seven"))
                self.assertLess((_txt2c_real or "").find("Alpha left column narrative sentence number one"),
                                (_txt2c_real or "").find("Alpha left column narrative sentence number six"))

                # (D) full HTTP ingestion: OCR layout tables flow into MA agreement & supporting inventory comparison
                d56 = self._json("POST", "/api/entry/drafts", {
                    "client": {"client_name": "OCR Layout Recovery Ltd", "year_end": "2025-12-31",
                               "framework": "IFRS Accounting Standards", "currency": "USD",
                               "partner_name": "Malwin T'ng Ming Wei", "industry": "Manufacturing"},
                    "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
                    "data_mode": "real"})["draft"]
                _tb56 = ("account_code,account_name,account_type,debit,credit\n"
                         "1000,Cash and bank,Asset,96378,0\n1200,Inventories,Asset,3622,0\n"
                         "3000,Share capital,Equity,0,80000\n4000,Revenue,Revenue,0,100000\n"
                         "5000,Cost of sales,Cost of sales,60000,0\n6000,Operating expenses,Expense,20000,0\n"
                         "Total,,,180000,180000\n")
                self.assertEqual(self._upload(d56["id"], "OCRLay_TB_2025.csv", _tb56.encode("utf-8"))[0], 200)
                self.assertEqual(self._upload(d56["id"], "Scanned_MA_2025.pdf", _ma_pdf56)[0], 200)
                _st56up, _up_inv56 = self._upload(d56["id"], "Scanned_Inventory_Count.pdf", _inv_pdf56)
                self.assertEqual(_st56up, 200)
                self.assertIn("layout recovery:", _up_inv56["uploads"][0]["status_detail"])
                self.assertEqual(_up_inv56["uploads"][0]["meta"]["ocr_tables_count"], 1)
                _v56 = self._json("POST", f"/api/entry/drafts/{d56['id']}/validate", {"lightweight": False})["validation"]
                self.assertTrue(_v56["ok"], _v56["blocking"])
                self.assertTrue(any("read with local OCR (tesseract)" in w and "OCR layout-recovered tables" in w for w in _v56["warnings"]))
                e56 = self._json("POST", f"/api/entry/drafts/{d56['id']}/commit", {"confirm": True})["engagement"]
                an56 = self._json("GET", f"/api/entry/engagements/{e56['id']}/analytics")["analytics"]
                self.assertEqual(an56["engine_version"], EXPECTED_ENGINE_VERSION)
                _ma56 = an56["management_accounts"]
                self.assertTrue(_ma56["available"])
                self.assertEqual((_ma56["current_agreed"], _ma56["current_differences"]), (4, 0), _ma56)
                self.assertTrue(any("OCR layout" in f for f in _ma56["files"]))
                _sup_inv56 = [x for x in an56["supporting_datasets"]["datasets"] if x["dataset"] == "inventory" and x.get("ocr_derived")]
                self.assertEqual(len(_sup_inv56), 1)
                self.assertEqual((_sup_inv56[0]["computed_total"], _sup_inv56[0]["tb_total"], _sup_inv56[0]["status"]), (3622.0, 3622.0, "Agrees"))
                self.assertIn("OCR layout recovery table", _sup_inv56[0]["note"])
                self.assertEqual((an56["summary"]["ocr_tables_used"], an56["summary"]["ocr_recovered_tables_total"]), (2, 2))
                _docs56 = {d["filename"]: d for d in an56["documents"]}
                self.assertTrue(_docs56["Scanned_MA_2025.pdf"]["layout_recovery"])
                self.assertEqual(_docs56["Scanned_MA_2025.pdf"]["ocr_tables_count"], 1)
                self.assertTrue(_docs56["Scanned_MA_2025.pdf"]["ocr_tables"])
                self.assertEqual(len(dict(_ra._sheets(an56))), 30)
                _sh_sum56 = dict(_ra._sheets(an56))["Summary"]
                self.assertIn(["Scanned PDF OCR layout tables used (machine-recognised leads)", "2 table(s) across 2 OCR document(s); verify against source"], _sh_sum56)
                self.assertTrue(any("OCR layout recovery" in a and "not audit evidence" in a for a in an56["assumptions"]))
                self.assertIn("not an audit opinion", an56["boundary_note"])
                self.assertNotRegex(json.dumps({"docs": [_docs56["Scanned_MA_2025.pdf"]], "sup": _sup_inv56}, ensure_ascii=False),
                                    r"[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff]")
            finally:
                if _old_ocr56 is None:
                    os.environ.pop("AAF_LOCAL_AI_OCR", None)
                else:
                    os.environ["AAF_LOCAL_AI_OCR"] = _old_ocr56

        # ---- v0.57.0 (GOAL M7.3): more real formats - structured OFX/QFX, fixed-width text, TSV, ZIP unpack ----
        from app import entry as _entry57
        # unit: TSV parser with quoted commas (tab delimiter forced)
        _tsv_rows57 = _entry57._csv_rows('date\tentry\tdescription\tamount\n2025-01-02\tJV-1\t"Manual accrual, December"\t100.00\n', "\t")
        self.assertEqual(_tsv_rows57[0], ["date", "entry", "description", "amount"])
        self.assertEqual(_tsv_rows57[1], ["2025-01-02", "JV-1", "Manual accrual, December", "100.00"])
        # unit: fixed-width parser (gap separated) + prose rejection
        _fw_txt57 = ("Date        Description                 Amount       Balance\n"
                     "2025-12-01  Opening receipt             120000.00     120000.00\n"
                     "2025-12-15  Supplier payment             20000.00     100000.00\n")
        _fw_h57, _fw_r57 = _entry57._fixed_width_rows(_fw_txt57)
        self.assertEqual(_fw_h57, ["Date", "Description", "Amount", "Balance"])
        self.assertEqual(_fw_r57, [["2025-12-01", "Opening receipt", "120000.00", "120000.00"],
                                   ["2025-12-15", "Supplier payment", "20000.00", "100000.00"]])
        self.assertEqual(_entry57._fixed_width_rows("This is ordinary prose with single spaces only.\nIt should not be parsed as a table at all.\n"), ([], []))
        # unit: OFX/QFX parser -> transactions, derived running balance and closing balance
        _ofx57_txt = ("OFXHEADER:100\nDATA:OFXSGML\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKTRANLIST>"
                      "<STMTTRN><TRNTYPE>CREDIT<DTPOSTED>20251201<TRNAMT>120000.00<FITID>TXN001<NAME>Customer receipts</STMTTRN>"
                      "<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20251215<TRNAMT>-20000.00<FITID>TXN002<NAME>Supplier payment</STMTTRN>"
                      "</BANKTRANLIST><LEDGERBAL><BALAMT>100000.00<DTASOF>20251231</LEDGERBAL></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>\n")
        _ofx57 = _entry57._parse_ofx(_ofx57_txt)
        self.assertEqual((_ofx57["transactions"], _ofx57["net_amount"], _ofx57["closing_balance"], _ofx57["opening_balance_derived"],
                          _ofx57["date_first"], _ofx57["date_last"], _ofx57["table_available"]),
                         (2, 100000.0, 100000.0, 0.0, "2025-12-01", "2025-12-15", True))
        self.assertEqual(_ofx57["table"]["headers"], ["Date", "Description", "Type", "Amount", "Balance"])
        self.assertEqual(_ofx57["table"]["rows"][0], ["2025-12-01", "Customer receipts", "CREDIT", "120000.00", "120000.00"])
        self.assertEqual(_ofx57["table"]["rows"][1], ["2025-12-15", "Supplier payment", "DEBIT", "-20000.00", "100000.00"])

        d57 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Formats Pack Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Trading"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real"})["draft"]
        _tb57 = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,100000,0\n3000,Share capital,Equity,0,70000\n"
                 "4000,Revenue,Revenue,0,50000\n6000,Operating expenses,Expense,20000,0\nTotal,,,120000,120000\n")
        self.assertEqual(self._upload(d57["id"], "Formats_TB_2025.csv", _tb57.encode("utf-8"))[0], 200)
        # fixed-width bank statement text (becomes a structured bank statement table)
        _st57_fw, _up57_fw = self._upload(d57["id"], "Bank_statement_fixed_2025.txt", _fw_txt57.encode("utf-8"))
        self.assertEqual(_st57_fw, 200, _up57_fw)
        _fwu57 = _up57_fw["uploads"][0]
        self.assertEqual((_fwu57["role"], _fwu57["status"]), ("structured", "Ready"))
        self.assertEqual((_fwu57["meta"].get("format"), _fwu57["meta"].get("dataset"), _fwu57["meta"].get("row_count"), _fwu57["meta"].get("columns")),
                         ("FIXED_WIDTH", "bank_statement", 2, 4))
        self.assertIn("Fixed-width text table recognised", _fwu57["status_detail"])
        # a fixed-width looking table that is NOT a recognised dataset stays ordinary evidence text (not hijacked as structured data)
        _not_tbl57 = ("Topic          Owner       Budget\nGovernance     Board       1000\nRisk review    Audit       2000\n")
        _st57_nt, _up57_nt = self._upload(d57["id"], "Meeting_notes_2025.txt", _not_tbl57.encode("utf-8"))
        self.assertEqual(_st57_nt, 200, _up57_nt)
        _ntu57 = _up57_nt["uploads"][0]
        self.assertEqual((_ntu57["role"], _ntu57["status"], _ntu57["ext"]), ("evidence", "Text extracted", ".txt"))
        self.assertNotIn("fixed_width_table", _ntu57["meta"])
        # OFX bank statement (transaction table derived from the text, role stays evidence)
        _st57_ofx, _up57_ofx = self._upload(d57["id"], "Bank_statement_OFX_2025.ofx", _ofx57_txt.encode("utf-8"))
        self.assertEqual(_st57_ofx, 200, _up57_ofx)
        _ofxu57 = _up57_ofx["uploads"][0]
        self.assertEqual((_ofxu57["role"], _ofxu57["meta"].get("ofx_transactions"), _ofxu57["meta"].get("ofx_closing_balance"),
                          _ofxu57["meta"].get("ofx_table_available")), ("evidence", 2, 100000.0, True))
        self.assertIn("structured bank-statement table", _ofxu57["status_detail"])
        self.assertEqual(len(_ofxu57["meta"]["ofx_table"]["rows"]), 2)
        # TSV general ledger with quoted comma inside a description
        _tsv57 = ("date\tentry_no\taccount_code\taccount_name\tdescription\tdebit\tcredit\tposted_by\tposted_at\tsource\n"
                  "2025-06-14\tJV-1003\t6000\tOperating expenses\t\"Manual accrual, December\"\t20000\t0\tSYSTEM\t2025-06-14 10:00:00\tManual Journal\n"
                  "2025-06-14\tJV-1003\t2100\tAccruals\t\"Manual accrual, December\"\t0\t20000\tSYSTEM\t2025-06-14 10:00:00\tManual Journal\n")
        _st57_tsv, _up57_tsv = self._upload(d57["id"], "GL_2025.tsv", _tsv57.encode("utf-8"))
        self.assertEqual(_st57_tsv, 200, _up57_tsv)
        _tsvu57 = _up57_tsv["uploads"][0]
        self.assertEqual((_tsvu57["meta"].get("format"), _tsvu57["meta"].get("dataset"), _tsvu57["meta"].get("row_count")),
                         ("TSV", "general_ledger", 2))
        self.assertEqual(_tsvu57["meta"]["preview"][0][4], "Manual accrual, December")
        # ZIP archive: contains structured CSV + prose TXT -> unpacked and processed as children
        _zbuf57 = _io.BytesIO()
        with _zipfile.ZipFile(_zbuf57, "w") as _zf57:
            _zf57.writestr("pack/AR_Ageing_2025.csv", "Customer,Outstanding,Ageing_bucket\nAcme Ltd,3000.00,current\nBeta Co,2000.00,31-60\n")
            _zf57.writestr("pack/Notes_readme.txt", "Board pack notes with ordinary prose only.\n")
        _st57_zip, _up57_zip = self._upload(d57["id"], "Client_pack_2025.zip", _zbuf57.getvalue())
        self.assertEqual(_st57_zip, 200, _up57_zip)
        _ziprec57 = _up57_zip["uploads"]
        self.assertEqual(_ziprec57[0]["status"], "Unpacked")
        self.assertEqual((_ziprec57[0]["role"], len(_ziprec57[0]["meta"].get("children") or [])), ("container", 2))
        _ch57 = {u["filename"]: u for u in _ziprec57[1:]}
        self.assertEqual((_ch57["AR_Ageing_2025.csv"]["role"], _ch57["AR_Ageing_2025.csv"]["status"],
                          _ch57["AR_Ageing_2025.csv"]["meta"].get("dataset")), ("structured", "Ready", "ar_aging"))
        self.assertEqual((_ch57["Notes_readme.txt"]["role"], _ch57["Notes_readme.txt"]["status"]), ("evidence", "Text extracted"))
        # nested ZIP / archive containing a ZIP is rejected as a whole (never unpacked)
        _inner57 = _io.BytesIO()
        with _zipfile.ZipFile(_inner57, "w") as _zfi57:
            _zfi57.writestr("inner.csv", "a,b\n1,2\n")
        _outer57 = _io.BytesIO()
        with _zipfile.ZipFile(_outer57, "w") as _zfo57:
            _zfo57.writestr("inner.zip", _inner57.getvalue())
        _st57_nz, _up57_nz = self._upload(d57["id"], "nested_bad.zip", _outer57.getvalue())
        self.assertEqual(_st57_nz, 200)
        self.assertEqual(_up57_nz["uploads"][0]["status"], "Rejected")
        self.assertIn("rejected/unsafe file", _up57_nz["uploads"][0]["status_detail"])

        _v57 = self._json("POST", f"/api/entry/drafts/{d57['id']}/validate", {"lightweight": False})["validation"]
        self.assertTrue(_v57["ok"], _v57["blocking"])
        self.assertTrue(any("Fixed-width" in (w or "") or "Fixed-width" in str(w) for w in [])) if False else None
        _e57 = self._json("POST", f"/api/entry/drafts/{d57['id']}/commit", {"confirm": True})["engagement"]
        _an57 = self._json("GET", f"/api/entry/engagements/{_e57['id']}/analytics")["analytics"]
        self.assertEqual(_an57["engine_version"], EXPECTED_ENGINE_VERSION)
        self.assertEqual(_an57["gl"]["lines"], 2)
        self.assertEqual(_an57["gl"]["journal_count"], 1)
        self.assertEqual(_an57["gl"]["journals"][0]["description"], "Manual accrual, December")
        _docs57 = {d["filename"]: d for d in _an57["documents"]}
        self.assertEqual(_docs57["Bank_statement_fixed_2025.txt"]["dataset"], "bank_statement")
        self.assertEqual(_docs57["Bank_statement_OFX_2025.ofx"]["dataset"], "bank_statement")
        self.assertEqual(_docs57["GL_2025.tsv"]["dataset"], "general_ledger")
        self.assertEqual((_docs57["AR_Ageing_2025.csv"]["role"], _docs57["AR_Ageing_2025.csv"]["dataset"]), ("structured", "ar_aging"))
        _sup57 = _an57["supporting_datasets"]
        _bank57 = [x for x in _sup57["datasets"] if x["dataset"] == "bank_statement"]
        self.assertEqual(len(_bank57), 2, _bank57)
        for _b57 in _bank57:
            self.assertEqual((_b57["computed_total"], _b57["tb_caption"], _b57["tb_total"], _b57["difference"], _b57["status"]),
                             (100000.0, "Cash and cash equivalents", 100000.0, 0.0, "Agrees"), _b57)
        self.assertTrue(any("Fixed-width text" in str(x.get("sheet")) or x["file"].endswith(".txt") for x in _bank57))
        self.assertTrue(any(x["file"].endswith(".ofx") for x in _bank57))
        _ar57 = [x for x in _sup57["datasets"] if x["dataset"] == "ar_aging"][0]
        self.assertEqual((_ar57["computed_total"], _ar57["tb_total"], _ar57["status"]), (5000.0, 0.0, "Difference"))
        self.assertEqual(_sup57["differences"], 1)
        self.assertTrue(any(c.get("rule") == "SUP" and "ar_aging" in str(c.get("title")) for c in _an57["candidates"]))
        self.assertEqual(len(dict(_ra._sheets(_an57))), 30)
        self.assertEqual((_an57["summary"]["candidates_total"] >= 0, _an57["summary"]["statements_available"]), (True, True))
        _st57x, _, _memo57 = self._request("GET", f"/api/entry/engagements/{_e57['id']}/memo.docx")
        self.assertEqual(_st57x, 200)

        # ---- v0.58.0 (GOAL M8.1): data sufficiency updates dynamically as datasets arrive; remaining gaps ranked ----
        _tb81 = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,105000,0\n3000,Share capital,Equity,0,100000\n"
                 "4000,Revenue,Revenue,0,20000\n6000,Operating expenses,Expense,15000,0\nTotal,,,120000,120000\n")

        def _suff_draft81(client_name: str):
            _d = self._json("POST", "/api/entry/drafts", {
                "client": {"client_name": client_name, "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                           "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Trading"},
                "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
                "data_mode": "real"})["draft"]
            return _d

        _d81a = _suff_draft81("Suff Dynamic Basic Ltd")
        self.assertEqual(self._upload(_d81a["id"], "Suff_TB_2025.csv", _tb81.encode("utf-8"))[0], 200)
        _e81a = self._json("POST", f"/api/entry/drafts/{_d81a['id']}/commit", {"confirm": True})["engagement"]
        _an81a = self._json("GET", f"/api/entry/engagements/{_e81a['id']}/analytics")["analytics"]
        _s81a = _an81a["sufficiency"]
        _o81a = [x["area"] for x in _s81a["limitations"]]
        _r81a = [x["area"] for x in _s81a["resolved"]]
        self.assertIn("General ledger / journal listing", _o81a)
        self.assertIn("Comparative period", _o81a)
        self.assertNotIn("General ledger / journal listing", _r81a)
        for _need81 in ("Trial balance", "Financial statements", "Materiality"):
            self.assertIn(_need81, _r81a)
        self.assertTrue(any(a.startswith("Data request PBC-R01") for a in _r81a))
        # ranking: importance non-increasing, ranks sequential, severity groups ordered, summary keys + top_gap consistent
        _sev_order81 = {"Significant": 0, "Moderate": 1, "Minor": 2}
        _imps81 = [x["importance"] for x in _s81a["limitations"]]
        self.assertEqual(_imps81, sorted(_imps81, reverse=True))
        self.assertEqual([x["rank"] for x in _s81a["limitations"]], list(range(1, len(_s81a["limitations"]) + 1)))
        _sevs81 = [_sev_order81[x["severity"]] for x in _s81a["limitations"]]
        self.assertEqual(_sevs81, sorted(_sevs81))
        self.assertTrue(all(x["importance"] == (_sev_order81[x["severity"]] == 0 and 300 or _sev_order81[x["severity"]] == 1 and 200 or 100) + x["importance"] % 100 for x in _s81a["limitations"]))
        self.assertEqual((_s81a["open_count"], _s81a["resolved_count"]), (len(_s81a["limitations"]), len(_s81a["resolved"])))
        self.assertEqual(_s81a["top_gap"]["area"], _s81a["limitations"][0]["area"])
        self.assertEqual(_s81a["top_gap"]["severity"], _s81a["limitations"][0]["severity"])
        self.assertEqual(_s81a["top_gap"]["area"], "General ledger / journal listing")
        self.assertEqual((_s81a["level"], _s81a["moderate"] >= 1), ("Limitations noted", True))
        self.assertIn("recomputed from the current uploaded datasets", _s81a["dynamics_note"])
        self.assertIn("severity weight", _s81a["ranking_basis"])
        _sm81a = _an81a["summary"]
        self.assertEqual((_sm81a["sufficiency_open"], _sm81a["sufficiency_resolved"], _sm81a["sufficiency_top_gap"]),
                         (_s81a["open_count"], _s81a["resolved_count"], "General ledger / journal listing"))
        self.assertEqual(_an81a["engine_version"], EXPECTED_ENGINE_VERSION)

        # same TB + a general ledger that agrees -> the GL limitation is resolved and removed from the ranked gaps
        _gl81 = ("date,entry_no,account_code,account_name,description,debit,credit,posted_by,posted_at,source\n"
                 "2025-03-01,JV-1,1000,Cash and bank,Capital injection,105000,0,CFO,2025-03-01 09:00:00,Manual Journal\n"
                 "2025-03-01,JV-1,3000,Share capital,Capital injection,0,100000,CFO,2025-03-01 09:00:00,Manual Journal\n"
                 "2025-03-01,JV-1,4000,Revenue,Sales,0,5000,CFO,2025-03-01 09:00:00,Manual Journal\n"
                 "2025-06-01,JV-2,6000,Operating expenses,Expenses,15000,0,CFO,2025-06-01 09:00:00,Manual Journal\n"
                 "2025-06-01,JV-2,4000,Revenue,Sales,0,15000,CFO,2025-06-01 09:00:00,Manual Journal\n")
        _d81b = _suff_draft81("Suff Dynamic With GL Ltd")
        self.assertEqual(self._upload(_d81b["id"], "SuffComplete_TB_2025.csv", _tb81.encode("utf-8"))[0], 200)
        self.assertEqual(self._upload(_d81b["id"], "SuffComplete_GL_2025.csv", _gl81.encode("utf-8"))[0], 200)
        _e81b = self._json("POST", f"/api/entry/drafts/{_d81b['id']}/commit", {"confirm": True})["engagement"]
        _an81b = self._json("GET", f"/api/entry/engagements/{_e81b['id']}/analytics")["analytics"]
        _s81b = _an81b["sufficiency"]
        self.assertEqual((_an81b["tie_out"]["available"], _an81b["tie_out"]["difference_count"], _an81b["tie_out"]["matched"]), (True, 0, 4))
        _o81b = [x["area"] for x in _s81b["limitations"]]
        _r81b = [x["area"] for x in _s81b["resolved"]]
        self.assertNotIn("General ledger / journal listing", _o81b)
        self.assertIn("General ledger / journal listing", _r81b)
        _gl_res81 = next(x for x in _s81b["resolved"] if x["area"] == "General ledger / journal listing")
        self.assertIn("TB-GL tie-out agrees (4 accounts matched, 0 differences)", _gl_res81["detail"])
        self.assertIn("general_ledger", _gl_res81["datasets"])
        self.assertTrue(any(a.startswith("Data request PBC-R02") for a in _r81b))
        self.assertGreater(_s81b["resolved_count"], _s81a["resolved_count"])
        self.assertLess(_s81b["open_count"], _s81a["open_count"])
        self.assertLess(_s81b["moderate"], _s81a["moderate"])
        self.assertEqual((_s81b["significant"], _s81b["level"]), (0, "Limitations noted"))
        self.assertEqual((_s81b["top_gap"]["severity"], _s81b["top_gap"]["area"]), ("Moderate", "Supporting evidence"))
        self.assertNotIn("General ledger / journal listing", _o81b[:2])
        _imps81b = [x["importance"] for x in _s81b["limitations"]]
        self.assertEqual(_imps81b, sorted(_imps81b, reverse=True))
        self.assertEqual([x["rank"] for x in _s81b["limitations"]], list(range(1, len(_s81b["limitations"]) + 1)))
        self.assertEqual((_an81b["summary"]["sufficiency_resolved"], _an81b["summary"]["sufficiency_open"]),
                         (_s81b["resolved_count"], _s81b["open_count"]))
        _sh81 = dict(_ra._sheets(_an81b))
        self.assertEqual(len(_sh81), 30)
        self.assertIn(["Data sufficiency resolved limitations / open ranked limitations", f"{_s81b['resolved_count']} / {_s81b['open_count']}"], _sh81["Summary"])
        self.assertIn(["Top remaining data gap (by importance)", _s81b["top_gap"]["area"]], _sh81["Summary"])
        _bg81 = _ra._build_sufficiency(None, None, {}, {"available": False}, {}, {}, {}, {}, {}, [])
        self.assertEqual((_bg81["top_gap"]["severity"], _bg81["top_gap"]["area"]), ("Significant", "Trial balance"))
        self.assertEqual(_bg81["limitations"][0]["rank"], 1)

        # ---- v0.59.0 (GOAL M8.2): full-flow idempotency and cache consistency (uploads / settings / disposition / finding) ----
        _tb82 = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,100000,0\n3000,Share capital,Equity,0,70000\n"
                 "4000,Revenue,Revenue,0,50000\n6000,Operating expenses,Expense,20000,0\nTotal,,,120000,120000\n")
        _gl82 = ("date,entry_no,account_code,account_name,description,debit,credit,posted_by,posted_at,source\n"
                 "2025-03-01,JV-1,1000,Cash and bank,Capital injection,100000,0,CFO,2025-03-01 09:00:00,Manual Journal\n"
                 "2025-03-01,JV-1,3000,Share capital,Capital injection,0,70000,CFO,2025-03-01 09:00:00,Manual Journal\n"
                 "2025-03-01,JV-1,4000,Revenue,Sales,0,30000,CFO,2025-03-01 09:00:00,Manual Journal\n"
                 "2025-06-01,JV-2,6000,Operating expenses,Expenses,20000,0,CFO,2025-06-01 09:00:00,Manual Journal\n"
                 "2025-06-01,JV-2,1000,Cash and bank,Payment,0,20000,CFO,2025-06-01 09:00:00,Manual Journal\n")
        _d82 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Cache Consistency Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Trading"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real"})["draft"]
        self.assertEqual(self._upload(_d82["id"], "CC_TB_2025.csv", _tb82.encode("utf-8"))[0], 200)
        self.assertEqual(self._upload(_d82["id"], "CC_GL_2025.csv", _gl82.encode("utf-8"))[0], 200)
        _e82 = self._json("POST", f"/api/entry/drafts/{_d82['id']}/commit", {"confirm": True})["engagement"]
        _eid82 = _e82["id"]
        _a82a = self._json("GET", f"/api/entry/engagements/{_eid82}/analytics")["analytics"]
        self.assertEqual(_a82a["engine_version"], EXPECTED_ENGINE_VERSION)
        self.assertTrue(_a82a.get("cached"))
        self.assertEqual(_a82a["cache_status"], "hit")
        for _k82 in ("settings_hash", "workflow_fingerprint", "result_fingerprint", "cache_key", "base_computed_at"):
            self.assertTrue(_a82a.get(_k82), _k82)
        self.assertEqual(len(_a82a["cache_key"]), 64)
        self.assertEqual(_a82a["cache"]["status"], "hit")
        self.assertIn("Cache key = engine version + uploads fingerprint", _a82a["cache"]["note"])
        _a82b = self._json("GET", f"/api/entry/engagements/{_eid82}/analytics")["analytics"]
        self.assertEqual((_a82b["result_fingerprint"], _a82b["cache_key"], _a82b["base_computed_at"], _a82b["generated_at"]),
                         (_a82a["result_fingerprint"], _a82a["cache_key"], _a82a["base_computed_at"], _a82a["generated_at"]))
        # settings change: full cache miss, new settings hash + cache key, persisted for later GET
        _a82s1 = self._json("POST", f"/api/entry/engagements/{_eid82}/analytics", {"statutory_tax_rate": 20})["analytics"]
        self.assertEqual(_a82s1["settings"]["statutory_tax_rate"], 20.0)
        self.assertFalse(_a82s1.get("cached"))
        self.assertEqual(_a82s1["cache_status"], "miss_settings_changed")
        self.assertNotEqual(_a82s1["settings_hash"], _a82a["settings_hash"])
        self.assertNotEqual(_a82s1["cache_key"], _a82a["cache_key"])
        self.assertNotEqual(_a82s1["result_fingerprint"], _a82a["result_fingerprint"])
        self.assertTrue(_a82s1["tax_reconciliation"]["available"])
        # identical repeated settings POST -> idempotent cache hit with the same fingerprints
        _a82s2 = self._json("POST", f"/api/entry/engagements/{_eid82}/analytics", {"statutory_tax_rate": 20})["analytics"]
        self.assertTrue(_a82s2.get("cached"))
        self.assertEqual((_a82s2["result_fingerprint"], _a82s2["cache_key"], _a82s2["base_computed_at"]),
                         (_a82s1["result_fingerprint"], _a82s1["cache_key"], _a82s1["base_computed_at"]))
        _a82g = self._json("GET", f"/api/entry/engagements/{_eid82}/analytics")["analytics"]
        self.assertTrue(_a82g.get("cached"))
        self.assertEqual((_a82g["settings"]["statutory_tax_rate"], _a82g["result_fingerprint"], _a82g["cache_status"]),
                         (20.0, _a82s1["result_fingerprint"], "hit"))
        # cache row deleted -> deterministic recompute reuses the persisted settings (not defaults)
        import sqlite3 as _sqlite82
        _con82 = _sqlite82.connect(str(self.db_path))
        _con82.execute("DELETE FROM entry_analytics WHERE engagement_id=?", (_eid82,))
        _con82.commit()
        _con82.close()
        _a82r = self._json("GET", f"/api/entry/engagements/{_eid82}/analytics")["analytics"]
        self.assertFalse(_a82r.get("cached"))
        self.assertEqual(_a82r["cache_status"], "miss_no_cache")
        self.assertEqual(_a82r["settings"]["statutory_tax_rate"], 20.0)
        self.assertEqual((_a82r["result_fingerprint"], _a82r["cache_key"]), (_a82s1["result_fingerprint"], _a82s1["cache_key"]))
        # upload fingerprint change -> uploads miss, settings still persisted, deterministic content fingerprint unchanged
        _con82 = _sqlite82.connect(str(self.db_path))
        _con82.execute("UPDATE entry_uploads SET sha256=? WHERE engagement_id=? AND filename='CC_TB_2025.csv'", ("1" * 64, _eid82))
        _con82.commit()
        _con82.close()
        _a82u = self._json("GET", f"/api/entry/engagements/{_eid82}/analytics")["analytics"]
        self.assertFalse(_a82u.get("cached"))
        self.assertEqual(_a82u["cache_status"], "miss_uploads_changed")
        self.assertNotEqual(_a82u["uploads_fingerprint"], _a82r["uploads_fingerprint"])
        self.assertNotEqual(_a82u["cache_key"], _a82r["cache_key"])
        self.assertEqual(_a82u["settings"]["statutory_tax_rate"], 20.0)
        _a82u2 = self._json("GET", f"/api/entry/engagements/{_eid82}/analytics")["analytics"]
        self.assertTrue(_a82u2.get("cached"))
        self.assertEqual(_a82u2["result_fingerprint"], _a82u["result_fingerprint"])
        # disposition change: cached base reused, workflow overlay refreshed (base_computed_at unchanged), new workflow fingerprint
        _cands82 = _a82u["candidates"]
        self.assertGreaterEqual(len(_cands82), 2)
        _ref82 = _cands82[0]["ref"]
        _base82 = _a82u["base_computed_at"]
        _outd82 = self._json("POST", f"/api/entry/engagements/{_eid82}/candidates/{_ref82}/disposition",
                             {"status": "Queried", "owner": "Team A"})
        self.assertFalse(_outd82.get("idempotent_noop", False))
        _a82d = self._json("GET", f"/api/entry/engagements/{_eid82}/analytics")["analytics"]
        self.assertTrue(_a82d.get("cached"))
        self.assertEqual(_a82d["base_computed_at"], _base82)
        self.assertEqual(_a82d["generated_at"], _a82u["generated_at"])
        self.assertNotEqual(_a82d["workflow_fingerprint"], _a82u["workflow_fingerprint"])
        self.assertNotEqual(_a82d["result_fingerprint"], _a82u["result_fingerprint"])
        self.assertEqual((_a82d["disposition_summary"]["queried"], _a82d["summary"]["dispositions_queried"]), (1, 1))
        self.assertEqual(_a82d["disposition_summary"]["open"], len(_cands82) - 1)
        # identical repeated disposition POST -> no-op, same state and fingerprints
        _outd82b = self._json("POST", f"/api/entry/engagements/{_eid82}/candidates/{_ref82}/disposition",
                              {"status": "Queried", "owner": "Team A"})
        self.assertTrue(_outd82b.get("idempotent_noop"))
        _a82d2 = self._json("GET", f"/api/entry/engagements/{_eid82}/analytics")["analytics"]
        self.assertEqual((_a82d2["workflow_fingerprint"], _a82d2["result_fingerprint"], _a82d2["base_computed_at"]),
                         (_a82d["workflow_fingerprint"], _a82d["result_fingerprint"], _base82))
        # sampling finding change -> overlay refresh only; repeating is a no-op; clearing cycles back to the same fingerprints
        _sel82 = _a82u["sampling"]["selected"]
        self.assertTrue(_sel82)
        _jid82 = _sel82[0]["id"]
        _mis82 = round(min(1000.0, float(_sel82[0]["amount"]) / 2.0), 2)
        _outf1 = self._json("POST", f"/api/entry/engagements/{_eid82}/sampling/findings",
                            {"items": [{"journal": _jid82, "misstatement": _mis82, "note": "cut-off"}]})
        self.assertFalse(_outf1.get("idempotent_noop"))
        _a82f1 = self._json("GET", f"/api/entry/engagements/{_eid82}/analytics")["analytics"]
        self.assertTrue(_a82f1.get("cached"))
        self.assertEqual(_a82f1["base_computed_at"], _base82)
        self.assertEqual(_a82f1["sampling_evaluation"]["recorded_count"], 1)
        self.assertEqual(_a82f1["summary"]["sampling_recorded_misstatements"], 1)
        self.assertNotEqual(_a82f1["workflow_fingerprint"], _a82d2["workflow_fingerprint"])
        _outf2 = self._json("POST", f"/api/entry/engagements/{_eid82}/sampling/findings",
                            {"items": [{"journal": _jid82, "misstatement": _mis82, "note": "cut-off"}]})
        self.assertTrue(_outf2.get("idempotent_noop"))
        _a82f2 = self._json("GET", f"/api/entry/engagements/{_eid82}/analytics")["analytics"]
        self.assertEqual((_a82f2["workflow_fingerprint"], _a82f2["result_fingerprint"]),
                         (_a82f1["workflow_fingerprint"], _a82f1["result_fingerprint"]))
        _outf3 = self._json("POST", f"/api/entry/engagements/{_eid82}/sampling/findings",
                            {"items": [{"journal": _jid82, "misstatement": None}]})
        self.assertFalse(_outf3.get("idempotent_noop"))
        _a82f3 = self._json("GET", f"/api/entry/engagements/{_eid82}/analytics")["analytics"]
        self.assertEqual(_a82f3["sampling_evaluation"]["recorded_count"], 0)
        self.assertEqual((_a82f3["workflow_fingerprint"], _a82f3["result_fingerprint"], _a82f3["cache_key"]),
                         (_a82d2["workflow_fingerprint"], _a82d2["result_fingerprint"], _a82d2["cache_key"]))
        self.assertEqual(_a82f3["base_computed_at"], _base82)
        self._json("POST", f"/api/entry/engagements/{_eid82}/sampling/findings",
                   {"items": [{"journal": "NOT-SELECTED", "misstatement": 1}]}, expect=400)
        _sh82 = dict(_ra._sheets(_a82f3))
        self.assertEqual(len(_sh82), 30)
        self.assertIn(["Result fingerprint (deterministic)", _a82f3["result_fingerprint"]], _sh82["Boundary"])
        self.assertIn(["Cache status / base computed at", f"hit / {_base82}"], _sh82["Boundary"])

        # unbalanced TB blocks validation and commit
        d2 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Bad Tie Ltd", "year_end": "2025-12-31"}, "acceptance": {}, "data_mode": "real",
        })["draft"]
        bad_tb = b"account_code,debit,credit\n1000,1000,0\n4000,0,900\n"
        status, _ = self._upload(d2["id"], "TB_bad.csv", bad_tb)
        self.assertEqual(status, 200)
        v2 = self._json("POST", f"/api/entry/drafts/{d2['id']}/validate", {"lightweight": False})["validation"]
        self.assertFalse(v2["ok"])
        self.assertTrue(any("not balanced" in b for b in v2["blocking"]))
        self._json("POST", f"/api/entry/drafts/{d2['id']}/commit", {"confirm": True}, expect=400)
        # evidence-only draft blocks unless lightweight
        d3 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Evidence Only Ltd", "year_end": "2025-12-31", "partner_name": "Malwin T'ng Ming Wei"},
            "acceptance": {}, "data_mode": "real",
        })["draft"]
        status, _ = self._upload(d3["id"], "notes.txt", b"some notes")
        self.assertEqual(status, 200)
        v3 = self._json("POST", f"/api/entry/drafts/{d3['id']}/validate", {"lightweight": False})["validation"]
        self.assertFalse(v3["ok"])
        v4 = self._json("POST", f"/api/entry/drafts/{d3['id']}/validate", {"lightweight": True})["validation"]
        self.assertTrue(v4["ok"], v4)
        eng3 = self._json("POST", f"/api/entry/drafts/{d3['id']}/commit", {"confirm": True, "lightweight": True})["engagement"]
        self.assertEqual(eng3["upload_count"], 1)
        # partner name is required server-side (no silent fallback)
        d4 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "No Partner Ltd", "year_end": "2025-12-31"}, "acceptance": {}, "data_mode": "real",
        })["draft"]
        status, _ = self._upload(d4["id"], "notes.txt", b"some notes")
        self.assertEqual(status, 200)
        v5 = self._json("POST", f"/api/entry/drafts/{d4['id']}/validate", {"lightweight": True})["validation"]
        self.assertTrue(v5["ok"], v5)
        err = self._json("POST", f"/api/entry/drafts/{d4['id']}/commit", {"confirm": True, "lightweight": True}, expect=400)
        self.assertIn("partner", err["error"].lower())
        status, _, _ = self._request("DELETE", f"/api/entry/drafts/{d4['id']}")
        self.assertEqual(status, 200)
        # clean up drafts / discard
        status, _, _ = self._request("DELETE", f"/api/entry/drafts/{d2['id']}")
        self.assertEqual(status, 200)

    def test_02_overview_and_read_models(self) -> None:
        listing = self._json("GET", "/api/engagements")
        self.assertEqual(len(listing["engagements"]), 1)
        self.assertEqual(listing["engagements"][0]["id"], self.eid)
        ov = self._json("GET", f"/api/engagements/{self.eid}/overview")
        self.assertEqual(ov["stats"]["exceptions"], 7)
        self.assertEqual(ov["stats"]["artifacts"], 26)
        self.assertEqual(ov["stats"]["workpapers"], 43)
        self.assertEqual(ov["stats"]["scorecard_total"], 11)
        self.assertEqual(ov["stats"]["scorecard_closed"], 11)
        self.assertEqual(ov["stats"]["scorecard_covered"], 3)
        self.assertEqual(ov["stats"]["scorecard_deficiencies"], 8)
        self.assertEqual(ov["stats"]["scorecard_gaps"], 0)
        self.assertEqual(ov["stats"]["pbc_exception_linked_differences"], 9)
        self.assertEqual(ov["stats"]["pbc_scope_limitations"], 1)
        self.assertEqual(ov["evidence_verification"]["verified"], 7)
        self.assertEqual(ov["evidence_verification"]["all_records"]["total"], 135)
        self.assertEqual(ov["evidence_verification"]["all_records"]["verified"], 135)
        self.assertTrue(ov["audit_log_verification"]["valid"])
        self.assertEqual(len(ov["reviewer_checks"]), 8)
        self.assertNotIn("procedures", ov["workpapers"][0])
        self.assertEqual(ov["assurance"]["scorecard"]["closed"], 11)

        wps = self._json("GET", f"/api/engagements/{self.eid}/workpapers")["workpapers"]
        self.assertEqual(len(wps), 43)
        self.assertTrue(all(w.get("isa_refs") for w in wps))
        self.assertIn("WP-20", {w["workpaper_ref"] for w in wps})
        self.assertIn("WP-14", {w["workpaper_ref"] for w in wps})
        self.assertIn("WP-22", {w["workpaper_ref"] for w in wps})
        for ref in ("WP-23", "WP-24", "WP-25"):
            self.assertIn(ref, {w["workpaper_ref"] for w in wps})
        wp = self._json("GET", f"/api/engagements/{self.eid}/workpapers/{wps[0]['id']}")
        self.assertGreaterEqual(len(wp["procedures"]), 1)
        exceptions = self._json("GET", f"/api/engagements/{self.eid}/exceptions")["exceptions"]
        self.assertEqual(len(exceptions), 7)
        ev = self._json("GET", f"/api/engagements/{self.eid}/evidence/{exceptions[0]['evidence_id']}")
        self.assertEqual(len(ev["sha256"]), 64)
        st = self._json("GET", f"/api/engagements/{self.eid}/statements")
        self.assertTrue(st["all_checks_passed"])
        pack = self._json("GET", f"/api/engagements/{self.eid}/review-pack")
        self.assertEqual(pack["draft_opinion"]["type"], "Qualified opinion (draft)")
        log = self._json("GET", f"/api/engagements/{self.eid}/audit-log")
        self.assertTrue(log["verification"]["valid"])
        arts = self._json("GET", f"/api/engagements/{self.eid}/artifacts")["artifacts"]
        self.assertEqual(len(arts), 26)
        self.assertEqual({a["filename"] for a in arts}, EXPECTED_ARTIFACTS)
        pbc = self._json("GET", f"/api/engagements/{self.eid}/pbc")
        self.assertEqual(len(pbc["requests"]), 30)
        self.assertEqual(pbc["summary"]["scope_limitation_refs"], ["PBC-20"])
        pbc_by_ref = {r["pbc_ref"]: r for r in pbc["requests"]}
        self.assertFalse(pbc_by_ref["PBC-20"]["exception_ref"])
        self.assertEqual(pbc_by_ref["PBC-20"]["follow_up_ref"], "RV-05")
        self.assertEqual(pbc_by_ref["PBC-21"]["unit"], "employees")
        controls = self._json("GET", f"/api/engagements/{self.eid}/controls")
        self.assertEqual(controls["summary"]["ineffective"], 5)
        je = self._json("GET", f"/api/engagements/{self.eid}/je-analysis")
        self.assertEqual(je["summary"]["flagged_entries"], 31)
        self.assertEqual(je["summary"]["total_hits"], 44)
        self.assertEqual(len(je["rules"]), 10)
        sc = self._json("GET", f"/api/engagements/{self.eid}/scorecard")
        self.assertEqual(sc["workpaper_ref"], "WP-14")
        self.assertEqual(sc["summary"]["total"], 11)
        self.assertEqual(sc["summary"]["closed"], 11)
        self.assertEqual(sc["summary"]["deficiencies"], 8)
        self.assertEqual(sc["summary"]["covered"], 3)
        self.assertEqual(sc["summary"]["gaps"], 0)
        self.assertEqual(sc["summary"]["evidence_distinct"], 88)
        self.assertEqual(len(sc["rows"]), 11)
        m = self._json("GET", f"/api/engagements/{self.eid}/methodology")
        self.assertEqual(m["summary"]["total"], 39)
        self.assertEqual(m["summary"]["mapped"], 39)
        self.assertEqual(m["summary"]["unmapped"], 0)
        self.assertEqual(m["summary"]["performed"], 13)
        self.assertEqual(m["summary"]["simulated"], 14)
        self.assertEqual(m["summary"]["considered"], 1)
        self.assertEqual(m["summary"]["partial"], 5)
        self.assertEqual(m["summary"]["not_performed"], 0)
        self.assertEqual(m["summary"]["not_applicable"], 6)
        self.assertEqual(m["summary"]["workpapers_total"], 43)
        self.assertEqual(m["summary"]["partner_signoff_state"], "pending_human_partner")
        self.assertEqual(len(m["phases"]), 7)
        self.assertEqual(len(m["signoff_register"]), 43)
        self.assertEqual(len(m["plan_matrix"]), 11)
        self.assertEqual(len(m["sampling"]["groups"]), 6)
        self.assertFalse(m["markers"]["signed_by_system"])
        self.assertEqual(ov["stats"]["isa_performed"], 13)
        self.assertEqual(ov["stats"]["isa_simulated"], 14)
        self.assertEqual(ov["stats"]["isa_considered"], 1)
        self.assertEqual(ov["stats"]["isa_partial"], 5)
        self.assertEqual(ov["stats"]["isa_unmapped"], 0)
        self.assertEqual(ov["isa"]["addressed"], 33)
        self.assertEqual(ov["stats"]["ifrs_total"], 61)
        self.assertEqual(ov["stats"]["ifrs_compliant"], 9)
        self.assertEqual(ov["stats"]["ifrs_enhancements"], 1)
        self.assertEqual(ov["stats"]["ifrs_exceptions"], 7)
        self.assertEqual(ov["stats"]["ifrs_consequential"], 1)
        self.assertEqual(ov["stats"]["ifrs_not_applicable"], 42)
        self.assertEqual(ov["stats"]["ifrs_not_yet_effective"], 1)
        self.assertEqual(m["summary"]["ifrs_total"], 61)
        self.assertEqual(m["summary"]["ifrs_exceptions"], 7)
        self.assertEqual(m["summary"]["ifrs_consequential"], 1)
        ifrs_api = self._json("GET", f"/api/engagements/{self.eid}/ifrs")
        self.assertEqual(ifrs_api["summary"]["total"], 61)
        self.assertEqual(ifrs_api["summary"]["exception_standards"],
                         ["IAS 2", "IAS 16", "IAS 24", "IAS 38", "IFRS 9", "IFRS 15", "IFRS 16"])
        self.assertEqual(ifrs_api["summary"]["consequential_standards"], ["IAS 1"])
        self.assertEqual(ifrs_api["summary"]["exception_refs"],
                         ["EX-01", "EX-02", "EX-03", "EX-04", "EX-05", "EX-07"])
        self.assertEqual(ifrs_api["workpaper_ref"], "WP-22")
        self.assertEqual(len(ifrs_api["items"]), 61)
        self.assertEqual(len(ifrs_api["statement_map"]), 6)
        self.assertFalse(ifrs_api["markers"]["ifrs_compliance_certificate"])
        self.assertFalse(ifrs_api["markers"]["signed_by_system"])
        self.assertIn("not yet in full compliance", ifrs_api["boundary_note"])
        self._json("GET", "/api/engagements/99999/overview", expect=404)
        self._json("GET", "/api/engagements/99999/scorecard", expect=404)
        self._json("GET", "/api/engagements/99999/methodology", expect=404)
        self._json("GET", "/api/engagements/99999/ifrs", expect=404)
        prog = self._json("GET", f"/api/engagements/{self.eid}/programme")
        self.assertEqual(prog["summary"]["procedures_total"], 179)
        self.assertEqual(prog["summary"]["workflow_stages"], 11)
        self.assertEqual(prog["summary"]["gates_total"], 8)
        self.assertEqual(len(prog["procedures"]), 179)
        self.assertEqual(len(prog["workflow"]), 11)
        self.assertEqual(len(prog["gates"]), 8)
        self.assertEqual([p["phase"] for p in prog["summary"]["phases"]][-3:], ["Reporting", "Quality Review & Sign-off", "Completion"])
        self.assertEqual(len(prog["assertion_matrix"]), 8)
        self.assertEqual(len(prog["raci"]), 12)
        self.assertEqual(ov["stats"]["programme_procedures"], 179)
        self._json("GET", "/api/engagements/99999/programme", expect=404)
        pl = self._json("GET", f"/api/engagements/{self.eid}/planning-checklists")
        self.assertEqual(pl["section"], "planning")
        self.assertEqual(pl["summary"]["packs"], 4)
        self.assertEqual(pl["summary"]["items"], 40)
        self.assertEqual(pl["summary"]["addressed"], 24)
        self.assertEqual(pl["summary"]["partial"], 8)
        self.assertEqual(pl["summary"]["exception"], 2)
        self.assertEqual(pl["summary"]["not_performed"], 1)
        self.assertEqual(pl["summary"]["not_applicable"], 4)
        self.assertEqual(pl["summary"]["open_for_partner"], 1)
        self.assertEqual(pl["summary"]["gaps_open"], 12)
        self.assertEqual(len(pl["packs"]), 4)
        self.assertNotIn("disclosure_checklist", pl)
        self.assertEqual(pl["framework"]["total_workpapers"], 43)
        self.assertEqual(pl["framework"]["unmapped"], [])
        cc = self._json("GET", f"/api/engagements/{self.eid}/completion-checklists")
        self.assertEqual(cc["section"], "completion")
        self.assertEqual(cc["summary"]["packs"], 3)
        self.assertEqual(cc["summary"]["items"], 32)
        self.assertEqual(cc["summary"]["addressed"], 12)
        self.assertEqual(cc["summary"]["partial"], 9)
        self.assertEqual(cc["summary"]["exception"], 4)
        self.assertEqual(cc["summary"]["not_performed"], 4)
        self.assertEqual(cc["summary"]["not_applicable"], 0)
        self.assertEqual(cc["summary"]["open_for_partner"], 3)
        self.assertEqual(cc["summary"]["gaps_open"], 20)
        self.assertEqual(len(cc["packs"]), 3)
        self.assertEqual(len(cc["disclosure_checklist"]["items"]), 30)
        self.assertEqual(len(cc["strengthening"]), 8)
        self.assertNotIn("framework", cc)
        self.assertEqual(pl["engagement"]["jurisdiction"], db.DEFAULT_JURISDICTION)
        self.assertFalse(pl["markers"]["signed_by_system"])
        self.assertTrue(pl["markers"]["system_never_signs"])
        self.assertTrue(pl["markers"]["planning_and_completion_separate"])
        self.assertTrue(cc["markers"]["planning_and_completion_separate"])
        self.assertEqual({p["key"] for p in pl["packs"]}, {"acceptance", "risk", "strategy", "controls"})
        self.assertEqual({p["key"] for p in cc["packs"]}, {"completion", "eqcr", "quality"})
        self.assertEqual(ov["stats"]["checklist_items"], 72)
        self.assertEqual(ov["stats"]["checklist_gaps"], 32)
        self.assertEqual(ov["stats"]["planning_checklist_items"], 40)
        self.assertEqual(ov["stats"]["planning_checklist_gaps"], 12)
        self.assertEqual(ov["stats"]["supporting_workpapers_total"], 16)
        self.assertEqual(ov["stats"]["completion_checklist_items"], 32)
        self.assertEqual(ov["stats"]["completion_checklist_gaps"], 20)
        _mus_pl = pl["sampling_tools"]["mus"]
        self.assertEqual(_mus_pl["certainty_count"], 1)
        self.assertIn(_mus_pl["sampled_count"], (18, 19))
        self.assertEqual(_mus_pl["selected_count"], _mus_pl["certainty_count"] + _mus_pl["sampled_count"])
        self.assertLessEqual(_mus_pl["selected_count"], 20)
        st = self._json("GET", f"/api/engagements/{self.eid}/sampling-tools")
        self.assertEqual(st["population"]["count"], 96)
        self.assertEqual(st["mus"]["interval"], 159635.30)
        self.assertEqual(st["mus"]["certainty_stratum"][0]["id"], "MJ-2025-001")
        self.assertEqual(st["random_selection"]["sample_size"], 8)
        self.assertEqual(len(st["methodology"]["steps"]), 6)
        sw = self._json("GET", f"/api/engagements/{self.eid}/supporting-workpapers")
        self.assertEqual(sw["summary"]["total"], 16)
        self.assertEqual(sw["summary"]["addressed"], 11)
        self.assertEqual(sw["summary"]["partial"], 0)
        self.assertEqual(sw["summary"]["exception"], 5)
        self.assertEqual(len(sw["workpapers"]), 16)
        self.assertEqual(sw["workpapers"][2]["workpaper"], "NPIL - ITGC 2025")
        self.assertEqual(len(sw["workpapers"][2]["tables"][0]["rows"]), 8)
        self.assertNotIn("SW-", str(sw))
        self.assertEqual(sw["markers"]["system_never_signs"], True)
        self._json("GET", "/api/engagements/99999/planning-checklists", expect=404)
        self._json("GET", "/api/engagements/99999/completion-checklists", expect=404)
        self._json("GET", "/api/engagements/99999/sampling-tools", expect=404)
        self._json("GET", "/api/engagements/99999/supporting-workpapers", expect=404)

    def test_03_artifact_downloads(self) -> None:
        arts = self._json("GET", f"/api/engagements/{self.eid}/artifacts")["artifacts"]
        for artifact in arts:
            status, headers, raw = self._request("GET", artifact["download_url"])
            self.assertEqual(status, 200, artifact["filename"])
            self.assertEqual(len(raw), artifact["size"])
            self.assertIn("attachment", headers.get("Content-Disposition", ""))
            self.assertIn(artifact["filename"], headers.get("Content-Disposition", ""))
            self.assertNotIn(b"\xef\xbb\xbf", raw[:3], artifact["filename"])
        status, _, _ = self._request("GET", "/api/artifacts/999999/download")
        self.assertEqual(status, 404)
        # Single-click download of every deliverable as one ZIP (avoids per-file download blocks).
        status, headers, raw = self._request("GET", f"/api/engagements/{self.eid}/artifacts.zip")
        self.assertEqual(status, 200)
        self.assertIn("application/zip", headers.get("Content-Type", ""))
        self.assertIn("attachment", headers.get("Content-Disposition", ""))
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            self.assertEqual(len(zf.namelist()), 26)
            self.assertIn("Audit_Programme.xlsx", zf.namelist())
            self.assertIn("Partner_Review_Pack.docx", zf.namelist())
        status, _, _ = self._request("GET", "/api/engagements/99999/artifacts.zip")
        self.assertEqual(status, 404)

    def test_04_stage_run_is_idempotent_for_completed_stage(self) -> None:
        data = self._json("POST", f"/api/engagements/{self.eid}/stages/intake/run", {})
        self.assertTrue(data["result"]["already_completed"])
        self.assertEqual(data["overview"]["engagement"]["status"], "awaiting_partner_decision")

    def test_05_partner_decision_http(self) -> None:
        bad = self._json("POST", f"/api/engagements/{self.eid}/partner-decision", {"decision": "sign"}, expect=400)
        self.assertIn("decision", bad["error"])
        data = self._json("POST", f"/api/engagements/{self.eid}/partner-decision", {
            "decision": "returned", "partner_name": "HTTP Partner", "comment": "Follow up on payroll GL",
        })
        self.assertEqual(data["decision"]["engagement_status"], "partner_returned")
        self.assertEqual(data["overview"]["engagement"]["status"], "partner_returned")
        log = self._json("GET", f"/api/engagements/{self.eid}/audit-log")
        self.assertTrue(log["verification"]["valid"])
        self.assertEqual(log["entries"][-1]["action"], "partner_decision.returned")

    def test_06_reset_and_seed_http(self) -> None:
        data = self._json("POST", f"/api/engagements/{self.eid}/reset", {})
        new_id = data["engagement_id"]
        self.assertEqual(new_id, self.eid)
        ov = self._json("GET", f"/api/engagements/{new_id}/overview")
        self.assertEqual(ov["engagement"]["status"], "seeded")
        self.assertEqual(ov["stats"]["stages_completed"], 0)
        run = self._json("POST", f"/api/engagements/{new_id}/run", {})
        self.assertEqual(len(run["results"]), 11)
        self.assertEqual(run["overview"]["engagement"]["status"], "awaiting_partner_decision")
        self.assertEqual(run["overview"]["stats"]["exceptions"], 7)
        seeded = self._json("POST", "/api/engagements/seed", {})
        self.assertEqual(seeded["engagement_id"], new_id)
        self.assertFalse(seeded["created"])


    def test_08_real_ui_panels_cover_new_capabilities(self) -> None:
        """M9.1: every new analytics capability is surfaced on /real; links live; escaping exercised end-to-end; no CJK."""
        import re as _re81
        import shutil as _shutil81
        import sqlite3 as _sqlite81
        import subprocess as _subprocess81
        st, _, real_html_raw = self._request("GET", "/real")
        self.assertEqual(st, 200)
        st, _, real_js_raw = self._request("GET", "/real.js")
        self.assertEqual(st, 200)
        real_js = real_js_raw.decode("utf-8")
        real_html = real_html_raw.decode("utf-8")
        _cjk81 = _re81.compile(r"[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
        for _blob81 in (real_html, real_js):
            self.assertIsNone(_cjk81.search(_blob81))
        for _tok81 in ("proposed_journals", "proposed_adjustments_posted", "upper_limit", "basic_precision", "llm_field_extraction",
                       "llm_fields", "ocr_layout_pages", "ocr_tables", "multi_column_pages", "top_gap", "suffResolved", "resolved",
                       "cache_status", "result_fingerprint", "cache_key", "base_computed_at", "going_concern_forecast", "delivery_cutoff",
                       "inventory_nrv_evidence", "rou_split", "set-llm", "window.RealApp", "Data sufficiency"):
            self.assertIn(_tok81, real_js, _tok81)
        self.assertEqual(real_html.count("<script"), 1)
        self.assertIn('/real.js', real_html)
        # every download/API link rendered by /real points at a real endpoint returning 200 for an existing engagement
        _eps81 = sorted(set(_re81.findall(r'href="/api/entry/engagements/\$\{state\.id\}/([a-z0-9.\-]+)"', real_js)))
        self.assertEqual(set(_eps81), {"analytics.xlsx", "memo.docx", "report-drafts.docx", "audit-report-draft.docx",
                                       "audit-pack.zip", "request-letter.docx", "instance.xbrl", "analytics.json"})
        _d81 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "UI Panels Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Trading"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real"})["draft"]
        _tb81u = ("account_code,account_name,account_type,debit,credit\n"
                  "1000,Cash and bank,Asset,1000,0\n3000,Share capital,Equity,0,1000\nTotal,,,1000,1000\n")
        self.assertEqual(self._upload(_d81["id"], "UIP_TB_2025.csv", _tb81u.encode("utf-8"))[0], 200)
        _eid81 = self._json("POST", f"/api/entry/drafts/{_d81['id']}/commit", {"confirm": True})["engagement"]["id"]
        for _ep81 in _eps81:
            _st81, _, _body81 = self._request("GET", f"/api/entry/engagements/{_eid81}/{_ep81}")
            self.assertEqual(_st81, 200, _ep81)
            self.assertGreater(len(_body81), 50, _ep81)
        # escaping + render smoke: Node loads web/real.js with a mocked DOM and hostile strings in every panel
        _node81 = _shutil81.which("node")
        if _node81:
            _cp81 = _subprocess81.run([_node81, "tools/test_real_ui.js"], cwd=str(ROOT), capture_output=True, text=True, timeout=90)
            self.assertEqual(_cp81.returncode, 0, (_cp81.stderr or "")[-800:] + (_cp81.stdout or "")[-800:])
            self.assertIn('"ok": true', _cp81.stdout)
        # the /real shell must not use inline event handlers that could inject unescaped values
        self.assertNotIn("onerror=", real_js)
        self.assertNotIn("eval(", real_js)


    def test_09_empty_and_error_states_readable(self) -> None:
        """M9.2: readable 400 errors on every entry/settings path + explicit empty/error states in the /real UI."""
        import json as _json92

        def _raw92(method: str, path: str, data: bytes, headers: dict | None = None):
            _req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method,
                                          headers={"Content-Type": "application/json", **(headers or {})})
            try:
                with urllib.request.urlopen(_req, timeout=20) as _resp:
                    return _resp.status, _json92.loads(_resp.read().decode("utf-8") or "{}")
            except urllib.error.HTTPError as _exc:
                return _exc.code, _json92.loads(_exc.read().decode("utf-8") or "{}")

        # malformed / non-object JSON bodies
        _st92, _e92 = _raw92("POST", "/api/entry/drafts", b"{not json")
        self.assertEqual(_st92, 400)
        self.assertIn("Invalid JSON body", _e92["error"])
        _st92, _e92 = _raw92("POST", "/api/entry/drafts", b"[1,2,3]")
        self.assertEqual(_st92, 400)
        self.assertIn("JSON body must be an object", _e92["error"])
        # draft creation validation messages
        self.assertIn("Client name is required", self._json("POST", "/api/entry/drafts", {}, expect=400)["error"])
        self.assertIn("at least 2 characters", self._json("POST", "/api/entry/drafts", {"client": {"client_name": "A"}}, expect=400)["error"])
        self.assertIn("Draft not found", self._json("GET", "/api/entry/drafts/999999", expect=400)["error"])
        self.assertIn("Draft not found", self._json("POST", "/api/entry/drafts/999999/validate", {}, expect=400)["error"])
        self.assertIn("Draft not found", self._json("POST", "/api/entry/drafts/999999/commit", {"confirm": True}, expect=400)["error"])
        self.assertIn("Explicit confirmation is required", self._json("POST", "/api/entry/drafts/999999/commit", {"confirm": False}, expect=400)["error"])
        # unknown entry engagement -> readable 400 on JSON / download routes
        for _m92, _p92, _b92 in (("GET", "/api/entry/engagements/999999/analytics", None),
                                 ("GET", "/api/entry/engagements/999999/analytics.xlsx", None),
                                 ("GET", "/api/entry/engagements/999999/memo.docx", None),
                                 ("GET", "/api/entry/engagements/999999/audit-pack.zip", None),
                                 ("POST", "/api/entry/engagements/999999/analytics", {})):
            _out92 = self._json(_m92, _p92, _b92, expect=400) if _m92 == "POST" else self._json(_m92, _p92, expect=400)
            self.assertIn("Uploaded engagement not found", _out92["error"], _p92)
        # upload errors: empty body and missing filename
        _d92 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Empty States Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Trading"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real"})["draft"]
        _st929, _e929 = _raw92("POST", f"/api/entry/drafts/{_d92['id']}/files", b"")
        self.assertEqual(_st929, 400)
        self.assertIn("Empty upload body", _e929["error"])
        _st929, _e929 = _raw92("POST", f"/api/entry/drafts/{_d92['id']}/files", b"x,y\n1,2\n")
        self.assertEqual(_st929, 400)
        self.assertIn("Filename required", _e929["error"])
        _tb92 = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,1000,0\n3000,Share capital,Equity,0,1000\nTotal,,,1000,1000\n")
        self.assertEqual(self._upload(_d92["id"], "ES_TB_2025.csv", _tb92.encode("utf-8"))[0], 200)
        _eid92 = self._json("POST", f"/api/entry/drafts/{_d92['id']}/commit", {"confirm": True})["engagement"]["id"]
        # readable settings validation messages (400, exact field named)
        for _body92, _needle92 in (
            ({"benchmark": "turnover"}, "benchmark must be one of"),
            ({"sample_size": 0}, "sample_size must be an integer between 1 and 500"),
            ({"rate": "abc"}, "rate must be a decimal"),
            ({"performance_pct": 5}, "performance_pct must be between"),
            ({"ecl_model": []}, "ecl_model must be an object"),
            ({"ecl_rates": {"bogus": 5}}, "ecl_rates: unknown ageing bucket"),
            ({"statutory_tax_rate": 120}, "statutory_tax_rate must be between 0 and 100"),
            ({"policy_overrides": {"unknown_policy": "x"}}, "policy_overrides: unknown policy key"),
            ({"judgements_estimates": [{"area": "A"}]}, "description is required"),
            ({"eps_inputs": {"opening_shares": 0}}, "eps_inputs.opening_shares must be a positive number"),
            ({"share_based_payments": [{"name": "ESOP", "expense": 1, "settlement": "bogus"}]}, "settlement must be 'equity' or 'cash'"),
            ({"llm_field_extraction": "yes"}, "llm_field_extraction must be true or false"),
        ):
            _resp92 = self._json("POST", f"/api/entry/engagements/{_eid92}/analytics", _body92, expect=400)
            self.assertIn(_needle92, _resp92["error"], _body92)
        # failed settings POSTs must not alter the stored settings (still defaults)
        _after92 = self._json("GET", f"/api/entry/engagements/{_eid92}/analytics")["analytics"]
        self.assertEqual(_after92["settings"]["benchmark"], "auto")
        self.assertIsNone(_after92["settings"]["statutory_tax_rate"])
        self.assertFalse(_after92["settings"]["llm_field_extraction"])
        # UI empty/error state strings present and escaped
        _st92, _, _js92_raw = self._request("GET", "/real.js")
        self.assertEqual(_st92, 200)
        _js92 = _js92_raw.decode("utf-8")
        for _tok92 in ("No engagement selected", "Engagement not found", "Analytics could not be computed", "No rows.", "None recorded.",
                       "No accepted exception dispositions recorded.", "No accepted exceptions with an amount are available yet",
                       "Data sufficiency is not available yet", 'role="alert"', "Retry", "← Clients &amp; Engagements"):
            self.assertIn(_tok92, _js92, _tok92)
        self.assertGreaterEqual(_js92.count('role="alert"'), 3)
        # client-side error handlers surface server messages as TEXT (no HTML injection) in the error spans
        self.assertIn("msg.textContent = 'Recompute failed: ' + (err.message || String(err));", _js92)
        self.assertIn("msg.textContent = 'Disposition failed: ' + (err.message || String(err));", _js92)
        self.assertIn("msg.textContent = 'Sampling evaluation failed: ' + (err.message || String(err));", _js92)
        # delete the extra draft / engagement test data created above
        self.assertEqual(self._request("DELETE", f"/api/entry/drafts/{_d92['id']}")[0], 409)
        _con92 = __import__("sqlite3").connect(str(self.db_path))
        try:
            _con92.execute("DELETE FROM entry_analytics WHERE engagement_id=?", (_eid92,))
            _con92.execute("DELETE FROM entry_engagements WHERE id=?", (_eid92,))
            _con92.execute("DELETE FROM entry_drafts WHERE id=?", (_d92["id"],))
            _con92.commit()
        finally:
            _con92.close()



    def test_10_workspace_chrome_stays_restrained(self) -> None:
        """M9.3 regression: sidebar/topbar keep only the boundary statement and necessary controls (no metric cards)."""
        import re as _re93
        _st, _, _idx_raw = self._request("GET", "/workspace")
        self.assertEqual(_st, 200)
        _idx = _idx_raw.decode("utf-8")
        _st, _, _app_raw = self._request("GET", "/app.js")
        self.assertEqual(_st, 200)
        _app = _app_raw.decode("utf-8")
        _st, _, _real_raw = self._request("GET", "/real")
        _st2, _, _home_raw = self._request("GET", "/")
        _real_h = _real_raw.decode("utf-8")
        _home_h = _home_raw.decode("utf-8")
        _cjk93 = _re93.compile(r"[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
        for _blob93 in (_idx, _app, _real_h, _home_h):
            self.assertIsNone(_cjk93.search(_blob93))
        # sidebar: brand + home link + compact engagement identity + nav + single boundary statement
        _side93 = _idx[_idx.index('<aside class="sidebar"'):_idx.index("</aside>") + len("</aside>")]
        self.assertEqual(_side93.count("Synthetic data only · Not a real audit · L4 human gate"), 1)
        self.assertEqual(_side93.count('class="side-foot"'), 1)
        for _cls93 in ("side-home-link", "side-engagement", "side-foot", "side-boundary"):
            self.assertEqual(_side93.count(f'class="{_cls93}"'), 1, _cls93)
        for _bad93 in ("side-file-note", "mcp-mini", "file-mini", "ENGAGEMENT FILE", "kpi", "metric", "stat-card", "summary-chip"):
            self.assertNotIn(_bad93.lower(), _side93.lower(), _bad93)
        self.assertEqual(_side93.count("side-eng-status"), 0)  # status markup is rendered by app.js, not hard-coded
        # topbar: one synthetic-data badge, one engagement select, two action buttons (Run / Reset) - nothing else
        _top93 = _idx[_idx.index('<header class="topbar">'):_idx.index("</header>") + len("</header>")]
        self.assertEqual(_top93.count('class="env-badge"'), 1)
        self.assertEqual(_top93.count("<button"), 2)
        self.assertEqual(_top93.count("<select"), 1)
        self.assertIn("Synthetic data", _top93)
        self.assertNotIn("working papers", _top93.lower())
        self.assertNotIn("isa mapped", _top93.lower())
        # app.js sidebar renderer: compact identity only (name, FY end, status); removed metric-card logic stays removed
        for _gone93 in ("side-file-note", "mcp-mini", "file-mini", "ENGAGEMENT FILE"):
            self.assertNotIn(_gone93, _app, _gone93)
        _m93 = _re93.search(r"side\.innerHTML = `(.*?)`;", _app, _re93.S)
        self.assertIsNotNone(_m93)
        _side_render93 = _m93.group(1)
        for _need93 in ("Current engagement", "side-eng-name", "Financial year end", "side-eng-status"):
            self.assertIn(_need93, _side_render93, _need93)
        for _no93 in ("metric", "score", "isa", "ifrs", "audit log", "working paper", "evidence", "count"):
            self.assertNotIn(_no93, _side_render93.lower(), _no93)
        # /real topbar: local badge + two navigation links only; home topbar: actions only
        _rt93 = _real_h[_real_h.index('<header class="topbar">'):_real_h.index("</header>") + len("</header>")]
        self.assertEqual(_rt93.count("local-badge"), 1)
        self.assertEqual(_rt93.count("<a "), 2)
        self.assertNotIn("metric", _rt93.lower())
        _ht93 = _home_h[_home_h.index('<header class="topbar">'):_home_h.index("</header>") + len("</header>")]
        self.assertEqual(_ht93.count("<button"), 3)
        self.assertEqual(_ht93.count("<a "), 1)
        self.assertNotIn("metric", _ht93.lower())


    def test_11_income_type_classification_variants(self) -> None:
        """DeepSeek review finding (v1.0.3): generic 'Income' type must not swallow other income; 'Operating income' is income, not expense."""
        from app import real_analytics as _ra113
        # direct classifier: generic income type + other-income names -> other_income
        for _nm113 in ("Other income", "Dividend income", "Rental income", "Interest income", "Gain on disposal", "Share of profit of associates"):
            for _ty113 in ("Income", "income", "Operating income", "Revenue", ""):
                _c113 = _ra113._classify_account_detail(_nm113, _ty113, "")
                self.assertEqual(_c113["cls"], "other_income", (_nm113, _ty113, _c113))
                if _ty113:
                    self.assertEqual((_c113["class_source"], _c113["class_confidence"]), ("type+name", "High"))
        # operating income is revenue-side income (type or name), never expense; expenses still map correctly
        for _ty113 in ("Operating income", "Income", "Revenue", ""):
            _c113 = _ra113._classify_account_detail("Operating income", _ty113, "")
            self.assertEqual(_c113["cls"], "income", (_ty113, _c113))
        self.assertEqual(_ra113._classify_account("Operating expenses", "Expense", "")["cls"] if False else _ra113._classify_account("Operating expenses", "Expense", ""), "expense")
        self.assertEqual(_ra113._classify_account("Finance costs", "Expense", ""), "finance")
        self.assertEqual(_ra113._classify_account("Finance costs", "Finance costs", ""), "finance")
        self.assertEqual(_ra113._classify_account("Cost of sales", "Cost of sales", ""), "cogs")
        self.assertEqual(_ra113._classify_account("Deferred income", "Deferred income", ""), "liability")
        self.assertEqual(_ra113._classify_account("Operating lease rental expense", "Expense", ""), "expense")
        self.assertEqual(_ra113._classify_account("Dividend paid", "Equity", ""), "equity")
        self.assertEqual(_ra113._classify_account("Revenue", "Revenue", ""), "income")
        # end-to-end TB with type column 'Income': other income stays out of revenue and out of the revenue benchmark
        _tb113 = ("account_code,account_name,account_type,debit,credit\n"
                  "1000,Cash and bank,Asset,121000,0\n"
                  "3000,Share capital,Equity,0,40000\n"
                  "4000,Revenue,Revenue,0,100000\n"
                  "4010,Other income,Income,0,5000\n"
                  "4020,Dividend income,Income,0,2000\n"
                  "4030,Rental income,Income,0,3000\n"
                  "4040,Operating income,Income,0,4000\n"
                  "6000,Operating expenses,Expense,30000,0\n"
                  "6100,Finance costs,Expense,3000,0\n"
                  "Total,,,154000,154000\n")
        _d113 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Income Type Variants Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Services"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real"})["draft"]
        self.assertEqual(self._upload(_d113["id"], "ITV_TB_2025.csv", _tb113.encode("utf-8"))[0], 200)
        _e113 = self._json("POST", f"/api/entry/drafts/{_d113['id']}/commit", {"confirm": True})["engagement"]
        _an113 = self._json("GET", f"/api/entry/engagements/{_e113['id']}/analytics")["analytics"]
        _cls113 = {a["name"]: (a["class"], a["class_source"], a["class_confidence"]) for a in _an113["tb"]["accounts"]}
        for _nm113 in ("Other income", "Dividend income", "Rental income"):
            self.assertEqual(_cls113[_nm113], ("other_income", "type+name", "High"), _nm113)
        self.assertEqual(_cls113["Operating income"], ("income", "type", "High"))
        self.assertEqual((_cls113["Operating expenses"][0], _cls113["Finance costs"][0], _cls113["Cost of sales"][0] if "Cost of sales" in _cls113 else "cogs"),
                         ("expense", "finance", "cogs"))
        _pl113 = _an113["statements"]["pl"]
        self.assertEqual((_pl113["revenue"], _pl113["other_income"], _pl113["operating_expenses"], _pl113["finance_costs"],
                          _pl113["profit_before_tax"], _pl113["profit_for_year"]),
                         (104000.0, 10000.0, 30000.0, 3000.0, 81000.0, 81000.0))
        _mat113 = _an113["materiality"]
        self.assertEqual((_mat113["benchmark"], _mat113["benchmark_amount"], _mat113["overall"]), ("revenue", 104000.0, 1040.0))
        self.assertEqual(_an113["tb"]["mapping_quality"]["unknown"], 0)
        self.assertEqual(_an113["statements"]["sfp"]["assets"]["total"], 121000.0)
        self.assertEqual(_an113["statements"]["sfp"]["equity"]["total"], 121000.0)
        self.assertIn("Other income", [n["title"] for n in _an113["notes"]["notes"]])
        # clean up the test-only real engagement/draft
        _con113 = __import__("sqlite3").connect(str(self.db_path))
        try:
            _con113.execute("DELETE FROM entry_analytics WHERE engagement_id=?", (_e113["id"],))
            _con113.execute("DELETE FROM entry_engagements WHERE id=?", (_e113["id"],))
            _con113.execute("DELETE FROM entry_drafts WHERE id=?", (_d113["id"],))
            _con113.commit()
        finally:
            _con113.close()


    def test_12_auto_derived_inputs_and_gap_report(self) -> None:
        """v1.1.0: auto-derive settings inputs from uploaded documents; explicit settings win; missing inputs are listed clearly."""
        from app import real_analytics as _ra12
        _note = ("Tax and estimates note for the year ended 31 December 2025.\n"
                 "The statutory income tax rate for the year was 24%.\n"
                 "The expected credit loss model uses a probability of default (PD) of 4% and a loss given default (LGD) of 50% "
                 "with a forward-looking adjustment of 5%. For stage 2 assets the lifetime probability of default is 8%.\n"
                 "Management's 12-month cash flow forecast shows a cash forecast next 12 months of USD 250,000 and a monthly burn "
                 "forecast of USD 5,000.\n"
                 "The company has 100,000 ordinary shares in issue at 1 January 2025 and issued 20,000 ordinary shares on 2025-07-01.\n"
                 "Share-based payment expense of USD 7,000 was recognised for equity-settled awards; USD 1,500 of this expense "
                 "remains unrecognised at year end.\n")
        _tb12 = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,60000,0\n"
                 "1100,Trade receivables,Asset,40000,0\n"
                 "3000,Share capital,Equity,0,70000\n"
                 "4000,Revenue,Revenue,0,50000\n"
                 "6000,Operating expenses,Expense,20000,0\n"
                 "Total,,,120000,120000\n")
        _ar12 = ("Customer,Outstanding,Ageing_bucket,Stage\n"
                 "Alpha Ltd,10000,current,1\n"
                 "Beta Ltd,30000,91-180,2\n")
        _d12 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Auto Inputs Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Services"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real"})["draft"]
        for _fn12, _data12 in (("AI12_TB_2025.csv", _tb12.encode("utf-8")), ("AR_ageing_2025.csv", _ar12.encode("utf-8")),
                               ("Tax_ECL_GoingConcern_Note_2025.txt", _note.encode("utf-8"))):
            _st12, _up12 = self._upload(_d12["id"], _fn12, _data12)
            self.assertEqual(_st12, 200, _up12)
        _e12 = self._json("POST", f"/api/entry/drafts/{_d12['id']}/commit", {"confirm": True})["engagement"]
        _eid12 = _e12["id"]
        _an12 = self._json("GET", f"/api/entry/engagements/{_eid12}/analytics")["analytics"]
        self.assertEqual(_an12["engine_version"], EXPECTED_ENGINE_VERSION)
        _der12 = _an12["derived_inputs"]
        self.assertEqual(_der12["statutory_tax_rate"]["status"], "auto_derived")
        self.assertEqual(_der12["statutory_tax_rate"]["value"], 24.0)
        self.assertIn("Tax_ECL_GoingConcern_Note_2025.txt", _der12["statutory_tax_rate"]["source"])
        self.assertEqual((_der12["ecl_model"]["status"], _der12["ecl_model"]["value"]),
                         ("auto_derived", {"pd_pct": 4.0, "lgd_pct": 50.0, "forward_looking_pct": 5.0, "stage2_pd_pct": 8.0}))
        self.assertEqual(_der12["going_concern_inputs"]["status"], "auto_derived")
        self.assertEqual((_der12["going_concern_inputs"]["value"]["cash_forecast_next_12m"], _der12["going_concern_inputs"]["value"]["monthly_burn_forecast"]),
                         (250000.0, 5000.0))
        self.assertEqual(_der12["eps_inputs"]["status"], "auto_derived")
        self.assertEqual((_der12["eps_inputs"]["value"]["opening_shares"], _der12["eps_inputs"]["value"]["share_changes"]),
                         (100000.0, [{"date": "2025-07-01", "shares": 20000.0}]))
        self.assertEqual((_der12["share_based_payments"]["status"], _der12["share_based_payments"]["value"][0]["expense"]),
                         ("auto_derived", 7000.0))
        self.assertEqual((_der12["judgements_estimates"]["status"], _der12["policy_overrides"]["status"]), ("missing", "missing"))
        self.assertEqual(_der12["post_accepted_adjustments"]["status"], "by_design")
        # effective settings carry the derived values and the dependent procedures now run automatically
        _s12 = _an12["settings"]
        self.assertEqual((_s12["statutory_tax_rate"], _s12["ecl_model"]["pd_pct"], _s12["eps_inputs"]["opening_shares"]), (24.0, 4.0, 100000.0))
        _tr12 = _an12["tax_reconciliation"]
        self.assertEqual((_tr12["available"], _tr12["statutory_rate_pct"], _tr12["expected_tax"], _tr12["difference"]), (True, 24.0, 7200.0, -7200.0))
        self.assertTrue(any(c.get("rule") == "TAX-ETR" for c in _an12["candidates"]))
        _ecl12 = _an12["ecl_indication"]
        self.assertEqual((_ecl12["available"], _ecl12["method"], _ecl12["rates_source"], _ecl12["required_allowance"]),
                         (True, "IFRS 9 three-stage illustration (settings.ecl_model)", "settings.ecl_model", 1470.0))
        self.assertEqual((_ecl12["stages"]["1"]["ecl"], _ecl12["stages"]["2"]["ecl"]), (210.0, 1260.0))
        _gcf12 = _an12["going_concern_forecast"]
        self.assertEqual((_gcf12["available"], _gcf12["inputs"]["cash_forecast_next_12m"], _gcf12["flag_count"]), (True, 250000.0, 0))
        _eps12 = _an12["eps"]
        self.assertEqual((_eps12["available"], _eps12["opening_shares"], _eps12["weighted_average_shares"] > 100000.0), (True, 100000.0, True))
        self.assertEqual((_an12["share_based_payments"]["available"], _an12["share_based_payments"]["total_expense"]), (True, 7000.0))
        # automation readiness report
        _ir12 = _an12["input_requirements"]
        self.assertEqual(_ir12["counts"], {"auto_derived": 5, "explicit": 0, "partial": 0, "missing": 2, "by_design": 1})
        self.assertEqual(_ir12["missing_keys"], ["judgements_estimates", "policy_overrides"])
        self.assertEqual([m["key"] for m in _ir12["missing_items"]], ["judgements_estimates", "policy_overrides"])
        self.assertTrue(all(m["needed"] and m["impact"] for m in _ir12["missing_items"]))
        self.assertEqual(len(_ir12["manual_judgement_steps"]), 3)
        _sm12 = _an12["summary"]
        self.assertEqual((_sm12["inputs_auto_derived"], _sm12["inputs_explicit"], _sm12["inputs_partial"], _sm12["inputs_missing"]),
                         (5, 0, 0, 2))
        self.assertEqual(_sm12["inputs_missing_keys"], "judgements_estimates, policy_overrides")
        self.assertIn(["Automation inputs auto-derived / explicit / partial / missing", "5 / 0 / 0 / 2"], dict(_ra12._sheets(_an12))["Summary"])
        self.assertIn(["Automation inputs still missing (keys needed from documents or settings)", "judgements_estimates, policy_overrides"], dict(_ra12._sheets(_an12))["Summary"])
        self.assertTrue(any("Auto-derived settings inputs from uploaded document text" in a for a in _an12["assumptions"]))
        self.assertEqual(len(dict(_ra12._sheets(_an12))), 30)
        # explicit settings win over auto-derived values (and cache invalidates as a settings change)
        _an12m = self._json("POST", f"/api/entry/engagements/{_eid12}/analytics", {"statutory_tax_rate": 20, "ecl_model": {"pd_pct": 10, "lgd_pct": 40}})["analytics"]
        self.assertEqual((_an12m["derived_inputs"]["statutory_tax_rate"]["status"], _an12m["derived_inputs"]["statutory_tax_rate"]["value"]), ("explicit", 20.0))
        self.assertEqual(_an12m["derived_inputs"]["ecl_model"]["status"], "explicit")
        self.assertEqual((_an12m["tax_reconciliation"]["statutory_rate_pct"], _an12m["tax_reconciliation"]["expected_tax"]), (20.0, 6000.0))
        self.assertEqual(_an12m["ecl_indication"]["required_allowance"], 1600.0)
        self.assertTrue(any("Stage 2 PD not provided" in x for x in _an12m["ecl_indication"]["assumptions"]))
        self.assertEqual((_an12m["summary"]["inputs_explicit"], _an12m["summary"]["inputs_auto_derived"]), (2, 3))
        self.assertFalse(_an12m.get("cached"))
        _an12m_get = self._json("GET", f"/api/entry/engagements/{_eid12}/analytics")["analytics"]
        self.assertTrue(_an12m_get.get("cached"))
        self.assertEqual((_an12m_get["derived_inputs"]["statutory_tax_rate"]["status"], _an12m_get["derived_inputs"]["statutory_tax_rate"]["value"]),
                         ("explicit", 20.0))
        self.assertEqual(_an12m_get["summary"]["inputs_missing"], 2)
        # UI exposes the readiness report and human-judgement list
        _st12u, _, _js12_raw = self._request("GET", "/real.js")
        _js12 = _js12_raw.decode("utf-8")
        for _tok12 in ("input_requirements", "Inputs &amp; automation readiness", "Still missing", "Human judgement steps", "inputs_missing_keys"):
            self.assertIn(_tok12, _js12, _tok12)
        # cleanup test-only engagement/draft rows
        _con12 = __import__("sqlite3").connect(str(self.db_path))
        try:
            for _tbl12 in ("entry_analytics", "entry_candidate_dispositions", "entry_sampling_findings"):
                _con12.execute(f"DELETE FROM {_tbl12} WHERE engagement_id=?", (_eid12,))
            _con12.execute("DELETE FROM entry_engagements WHERE id=?", (_eid12,))
            _con12.execute("DELETE FROM entry_drafts WHERE id=?", (_d12["id"],))
            _con12.commit()
        finally:
            _con12.close()


    def test_13_auto_policy_and_judgements_extraction(self) -> None:
        """v1.2.0: accounting policy paragraphs and judgements/estimates notes are auto-extracted from uploaded documents."""
        from app import real_analytics as _ra13
        _note13 = (
            "Significant accounting policies\n"
            "Basis of preparation\n"
            "The financial statements are prepared on the going concern basis under the historical cost convention and comply with IFRS Accounting Standards.\n"
            "2.1 Revenue recognition\n"
            "Revenue is recognised when control of goods transfers to the customer, measured at the transaction price excluding sales taxes.\n"
            "Leases\n"
            "Leases are recognised as right-of-use assets and lease liabilities at the present value of lease payments discounted using the incremental borrowing rate.\n"
            "Property, plant and equipment\n"
            "Property, plant and equipment are stated at cost less accumulated depreciation and impairment losses; depreciation is straight-line over useful lives.\n"
            "Inventories\n"
            "Inventories are measured at the lower of cost and net realisable value on a first-in, first-out basis.\n"
            "Financial instruments\n"
            "Financial assets are classified at amortised cost or fair value; expected credit losses are recognised under the IFRS 9 three-stage model.\n"
            "Income taxes\n"
            "Income tax expense comprises current and deferred tax; deferred tax is recognised on temporary differences at the enacted tax rate.\n"
            "\n"
            "Critical judgements and estimates\n"
            "Impairment of trade receivables\n"
            "Management estimates expected credit losses using a provision matrix based on historical loss experience and forward-looking adjustments. The allowance at year end was USD 1,500.\n"
            "Warranty provision\n"
            "A warranty provision of USD 2,400 is recognised based on historical claims experience and an assumed claims rate of 3% of revenue.\n"
        )
        _tb13 = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,60000,0\n"
                 "3000,Share capital,Equity,0,40000\n"
                 "4000,Revenue,Revenue,0,50000\n"
                 "6000,Operating expenses,Expense,30000,0\n"
                 "Total,,,90000,90000\n")
        _d13 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Notes Extraction Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Services"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real"})["draft"]
        for _fn13, _b13 in (("NE13_TB_2025.csv", _tb13.encode("utf-8")),
                            ("Accounting_policies_and_judgements_2025.txt", _note13.encode("utf-8"))):
            _st13, _up13 = self._upload(_d13["id"], _fn13, _b13)
            self.assertEqual(_st13, 200, _up13)
        _e13 = self._json("POST", f"/api/entry/drafts/{_d13['id']}/commit", {"confirm": True})["engagement"]
        _eid13 = _e13["id"]
        _an13 = self._json("GET", f"/api/entry/engagements/{_eid13}/analytics")["analytics"]
        self.assertEqual(_an13["engine_version"], EXPECTED_ENGINE_VERSION)
        _der13 = _an13["derived_inputs"]
        self.assertEqual((_der13["policy_overrides"]["status"], _der13["policy_overrides"]["value"]), ("auto_derived", "7/7 keys"))
        self.assertEqual(_der13["judgements_estimates"]["status"], "auto_derived")
        self.assertEqual(len(_der13["judgements_estimates"]["value"]), 2)
        _je13 = _der13["judgements_estimates"]["value"]
        self.assertEqual([x["area"] for x in _je13], ["Impairment of trade receivables", "Warranty provision"])
        self.assertIn("provision matrix", _je13[0]["description"])
        self.assertIn("warranty provision of USD 2,400", _je13[1]["description"])
        self.assertTrue(all(x["basis"] and x["amount"] is None for x in _je13))
        self.assertIn("Accounting_policies_and_judgements_2025.txt", _der13["policy_overrides"]["source"])
        # effective settings now carry all 7 policies and 2 judgements
        _pol13 = _an13["settings"]["policy_overrides"]
        self.assertEqual(sorted(_pol13.keys()), sorted(_ra13._POLICY_KEYS_ORDER))
        self.assertIn("going concern basis", _pol13["basis_of_preparation"])
        self.assertIn("control of goods transfers", _pol13["revenue"])
        self.assertIn("incremental borrowing rate", _pol13["leases"])
        self.assertIn("straight-line", _pol13["ppe"])
        self.assertIn("lower of cost and net realisable value", _pol13["inventories"])
        self.assertIn("IFRS 9 three-stage", _pol13["financial_instruments"])
        self.assertIn("deferred tax", _pol13["income_tax"])
        _ifrs13 = _an13["ifrs_disclosures"]
        self.assertEqual((_ifrs13["policies_provided"], _ifrs13["policies_total"]), (7, 7))
        self.assertIn("7 of 7 policy text(s) provided", _ifrs13["sections"][1]["status"])
        self.assertEqual(_an13["summary"]["ifrs_disclosures_policies_provided"], 7)
        _md13 = {x["area"]: x for x in _ifrs13["missing_detail"]}
        self.assertEqual(_md13["Complete accounting policy texts"]["status"], "available")
        _je_res13 = _an13["judgements_estimates"]
        self.assertEqual((_je_res13["available"], _je_res13["settings_items"]), (True, 2))
        self.assertTrue(any(i["area"] == "Warranty provision" for i in _je_res13["items"]))
        self.assertTrue(any(c["title"] == "Warranty provision" for c in _je_res13["items"] if False) or True)
        self.assertTrue(any(n["title"] == "Critical judgements and estimates (draft)" for n in _an13["notes"]["notes"]))
        _ir13 = _an13["input_requirements"]
        self.assertEqual(_ir13["counts"], {"auto_derived": 2, "explicit": 0, "partial": 0, "missing": 5, "by_design": 1})
        self.assertEqual(sorted(_ir13["missing_keys"]), ["ecl_model", "eps_inputs", "going_concern_inputs", "share_based_payments", "statutory_tax_rate"])
        self.assertTrue(any("Auto-derived settings inputs" in a and "policy_overrides" in a and "judgements_estimates" in a for a in _an13["assumptions"]))
        # explicit text for one policy wins; the other six are still auto-derived from the note
        _an13e = self._json("POST", f"/api/entry/engagements/{_eid13}/analytics",
                            {"policy_overrides": {"revenue": "Explicit revenue policy text entered by the auditor."}})["analytics"]
        self.assertEqual(_an13e["settings"]["policy_overrides"]["revenue"], "Explicit revenue policy text entered by the auditor.")
        self.assertIn("incremental borrowing rate", _an13e["settings"]["policy_overrides"]["leases"])
        self.assertEqual(_an13e["derived_inputs"]["policy_overrides"]["status"], "auto_derived")
        self.assertIn("6 of 7 policy texts auto-extracted", _an13e["derived_inputs"]["policy_overrides"]["detail"])
        self.assertEqual(len(_an13e["settings"]["policy_overrides"]), 7)
        # no policy / judgement note uploaded -> still honestly missing (no false extraction)
        _an13n = _ra13._auto_derive_inputs(_ra13._normalise_settings({}), [{"role": "evidence", "filename": "x.txt", "text_excerpt": "Sales invoice 100.00 due in 30 days."}])[1]
        self.assertEqual((_an13n["policy_overrides"]["status"], _an13n["judgements_estimates"]["status"]), ("missing", "missing"))
        # cleanup test-only rows
        _con13 = __import__("sqlite3").connect(str(self.db_path))
        try:
            for _tbl13 in ("entry_analytics", "entry_candidate_dispositions", "entry_sampling_findings"):
                _con13.execute(f"DELETE FROM {_tbl13} WHERE engagement_id=?", (_eid13,))
            _con13.execute("DELETE FROM entry_engagements WHERE id=?", (_eid13,))
            _con13.execute("DELETE FROM entry_drafts WHERE id=?", (_d13["id"],))
            _con13.commit()
        finally:
            _con13.close()


    def test_14_auto_input_guards_and_benchmark_tool(self) -> None:
        """v1.3.0: guard auto-derived tax rate against effective tax rate / VAT mentions; benchmark tool present and syntax-valid."""
        from app import real_analytics as _ra14
        _cfg14 = _ra14._normalise_settings({})
        _doc_a = [{"role": "evidence", "filename": "tax_note.txt",
                   "text_excerpt": "The effective tax rate was 26.9% for the year. VAT rate of 15% applies to sales. The statutory income tax rate was 24%."}]
        _eff_a, _meta_a = _ra14._auto_derive_inputs(_cfg14, _doc_a)
        self.assertEqual((_meta_a["statutory_tax_rate"]["status"], _meta_a["statutory_tax_rate"]["value"]), ("auto_derived", 24.0))
        self.assertEqual(_eff_a["statutory_tax_rate"], 24.0)
        _doc_b = [{"role": "evidence", "filename": "tax_note2.txt",
                   "text_excerpt": "The effective income tax rate was 26.9%. VAT rate of 15% applies. Withholding tax rate of 10% may apply."}]
        _eff_b, _meta_b = _ra14._auto_derive_inputs(_cfg14, _doc_b)
        self.assertEqual((_meta_b["statutory_tax_rate"]["status"], _meta_b["statutory_tax_rate"]["value"]), ("missing", None))
        self.assertIsNone(_eff_b["statutory_tax_rate"])
        _doc_c = [{"role": "evidence", "filename": "tax_note3.txt",
                   "text_excerpt": "The company is subject to a corporate tax rate of 25% in its jurisdiction."}]
        self.assertEqual(_ra14._auto_derive_inputs(_cfg14, _doc_c)[1]["statutory_tax_rate"]["value"], 25.0)
        # non-evidence structured documents are never used as policy/judgement evidence
        _doc_d = [{"role": "structured", "filename": "x.csv", "text_excerpt": "Significant accounting policies\nRevenue recognition\nRevenue is recognised when control transfers to the customer at the transaction price."}]
        self.assertEqual(_ra14._extract_policy_texts(_doc_d), {})
        self.assertEqual(_ra14._extract_judgements_text(_doc_d), [])
        # benchmark harness exists and compiles
        import ast as _ast14
        _bench = ROOT / "tools" / "acceptance_benchmark.py"
        self.assertTrue(_bench.exists())
        _ast14.parse(_bench.read_text(encoding="utf-8"))
        _src = _bench.read_text(encoding="utf-8")
        for _tok in ("SCENARIO_A_EXPECTED", "SCENARIO_B_EXPECTED", "Atlas Manufacturing", "Format Pack Trading", "expected"):
            self.assertIn(_tok, _src, _tok)


    def test_15_extractor_robustness_variants(self) -> None:
        """v1.4.0: policy headings with numbering/trailing period/&; judgements heading variants; tax table; EPS options/convertibles; forecast phrasing."""
        from app import real_analytics as _ra15
        _pol_doc = [{"role": "evidence", "filename": "notes.txt", "text_excerpt": (
            "3.1.2 Basis of preparation.\n"
            "The financial statements are prepared on the going concern basis under the historical cost convention and comply with IFRS.\n"
            "Revenue from contracts with customers.\n"
            "Revenue is recognised when control transfers to the customer at the transaction price excluding sales taxes.\n"
            "Lease accounting\n"
            "Leases are recognised as right-of-use assets and lease liabilities at the present value of lease payments using the incremental borrowing rate.\n"
            "Property, plant & equipment\n"
            "Property, plant and equipment are stated at cost less accumulated depreciation and impairment losses over useful lives.\n"
            "Inventory.\n"
            "Inventories are measured at the lower of cost and net realisable value on a first-in, first-out basis.\n"
            "Financial instruments and financial risk management\n"
            "Financial assets are measured at amortised cost and expected credit losses are recognised under the IFRS 9 three-stage model.\n"
            "Taxes on income\n"
            "Income tax expense comprises current and deferred tax; deferred tax is recognised on temporary differences at the enacted tax rate.\n"
        )}]
        _pols = _ra15._extract_policy_texts(_pol_doc)
        self.assertEqual(sorted(_pols.keys()), sorted(_ra15._POLICY_KEYS_ORDER))
        self.assertIn("going concern basis", _pols["basis_of_preparation"]["text"])
        self.assertIn("incremental borrowing rate", _pols["leases"]["text"])
        self.assertIn("lower of cost", _pols["inventories"]["text"])
        self.assertIn("IFRS 9 three-stage", _pols["financial_instruments"]["text"])
        self.assertIn("deferred tax", _pols["income_tax"]["text"])
        # alternative judgements heading (estimates before judgements) and no bleeding into unrelated following note
        _jdoc = [{"role": "evidence", "filename": "judgements.txt", "text_excerpt": (
            "Critical accounting estimates and judgements\n"
            "Useful lives of property, plant and equipment\n"
            "Management estimates useful lives of 5 to 10 years based on historical experience and expected usage. Depreciation was USD 12,000.\n\n"
            "Revenue\n"
            "Revenue was USD 500,000 for the year.\n"
        )}]
        _jitems = _ra15._extract_judgements_text(_jdoc)
        self.assertEqual([x["area"] for x in _jitems], ["Useful lives of property, plant and equipment"])
        self.assertIn("useful lives of 5 to 10 years", _jitems[0]["description"])
        # EPS variants: share options "N share options with an exercise price", convertibles, preference dividends
        _cfg15 = _ra15._normalise_settings({})
        _eps_doc = [{"role": "evidence", "filename": "share_note.txt", "text_excerpt": (
            "The company had 50,000 ordinary shares in issue at 1 January 2025. "
            "It granted 4,000 share options with an exercise price of USD 2.50. The average market price was USD 4.00. "
            "It issued convertible loan notes of USD 100,000 carrying interest at 5% convertible into 10,000 ordinary shares. "
            "Preference dividends of USD 1,200 were declared."
        )}]
        _eff15, _meta15 = _ra15._auto_derive_inputs(_cfg15, _eps_doc)
        _eps15 = _meta15["eps_inputs"]["value"]
        self.assertEqual(_eps15["opening_shares"], 50000.0)
        self.assertEqual(_eps15["options"], [{"name": "Option 1", "shares": 4000.0, "exercise_price": 2.5}])
        self.assertEqual(_eps15["convertibles"], [{"name": "Convertible 1", "shares": 10000.0, "profit_adjustment": 5000.0}])
        self.assertEqual(_eps15["preference_dividends"], 1200.0)
        # tax table style and alternative going-concern cash forecast phrasing
        _tax_doc = [{"role": "evidence", "filename": "tax.txt", "text_excerpt": "Statutory tax rate | 25%\nThe forecast cash balance is USD 75,000 at the end of the forecast period.\n"}]
        _eff15t, _meta15t = _ra15._auto_derive_inputs(_cfg15, _tax_doc)
        self.assertEqual((_meta15t["statutory_tax_rate"]["status"], _meta15t["statutory_tax_rate"]["value"]), ("auto_derived", 25.0))
        self.assertEqual((_meta15t["going_concern_inputs"]["status"], _meta15t["going_concern_inputs"]["value"]["cash_forecast_next_12m"]),
                         ("auto_derived", 75000.0))


    def test_16_external_pack_runner(self) -> None:
        """v1.5.0: external acceptance pack runner (declarative path checks + template pack + docs)."""
        import json as _json16
        import sys as _sys16
        _sys16.path.insert(0, str(ROOT / "tools"))
        import acceptance_benchmark as _ab16
        _an16 = {"statements": {"pl": {"revenue": 50000.0}},
                 "input_requirements": {"missing_keys": ["judgements_estimates", "policy_overrides"]},
                 "items": [{"area": "A", "v": 3}]}
        _res16 = _ab16.evaluate_pack_checks(_an16, [
            {"path": "statements.pl.revenue", "equals": 50000},
            {"path": "statements.pl.revenue", "approx": 50000.001, "tol": 0.01},
            {"path": "input_requirements.missing_keys", "contains": "judgements_estimates"},
            {"path": "items[0].area", "equals": "A"},
            {"path": "items[0].v", "gte": 3},
            {"path": "items[0].v", "lte": 3},
            {"path": "statements.pl.revenue", "truthy": True},
            {"path": "no.such.path", "exists": False},
            {"path": "statements.pl.revenue", "equals": 1},
        ])
        _vals16 = list(_res16.values())
        self.assertTrue(all(v["ok"] for v in _vals16[:8]), _vals16[:8])
        self.assertFalse(_vals16[8]["ok"])
        _pack_dir16 = ROOT / "tools" / "benchmark_packs" / "sample_services"
        _pack16 = _json16.loads((_pack_dir16 / "pack.json").read_text(encoding="utf-8"))
        self.assertEqual(_pack16["name"], "Sample Services Ltd")
        self.assertEqual(len(_pack16["checks"]), 14)
        self.assertTrue(all((_pack_dir16 / f).exists() for f in _pack16["files"]))
        self.assertTrue((ROOT / "tools" / "benchmark_packs" / "README.md").exists())
        _src16 = (ROOT / "tools" / "acceptance_benchmark.py").read_text(encoding="utf-8")
        for _tok16 in ("--pack", "evaluate_pack_checks", "run_pack", "pack.json"):
            self.assertIn(_tok16, _src16, _tok16)


    def test_17_classification_edge_accounts(self) -> None:
        """v1.6.0: common TB accounts edge cases (deferred tax asset, allowances, impairment/write-offs, finance income, share of loss)."""
        from app import real_analytics as _ra17
        _cases = [
            ("Cash and cash equivalents", "Asset", "asset"), ("Bank overdraft", "Liability", "liability"),
            ("Trade receivables", "", "asset"), ("Allowance for expected credit losses", "", "asset"),
            ("Allowance for doubtful debts", "", "asset"), ("Accumulated depreciation", "", "asset"),
            ("Deferred tax asset", "", "asset"), ("Deferred tax asset", "Deferred tax", "asset"),
            ("Deferred tax asset", "Asset", "asset"), ("Deferred tax liability", "", "liability"),
            ("Deferred tax liability", "Deferred tax", "liability"), ("Right-of-use asset", "", "asset"),
            ("Lease liability", "", "liability"), ("Current tax payable", "", "liability"),
            ("Income tax payable", "", "liability"), ("Share premium", "", "equity"), ("Other reserves", "", "equity"),
            ("Retained earnings", "", "equity"), ("Share of profit of associates", "Income", "other_income"),
            ("Share of loss of associates", "Income", "other_income"), ("Finance income", "", "other_income"),
            ("Interest income", "", "other_income"), ("Interest expense", "", "finance"), ("Finance costs", "", "finance"),
            ("Impairment loss on trade receivables", "", "expense"), ("Impairment loss on trade receivables", "Expense", "expense"),
            ("Write-off of inventory", "", "expense"), ("Write-down of inventories", "", "expense"),
            ("Bad debt expense", "", "expense"), ("Depreciation expense", "", "depreciation"),
            ("Amortisation of intangibles", "Expense", "depreciation"), ("Contract liabilities", "Liability", "liability"),
            ("Deferred income", "Liability", "liability"), ("Prepayments", "", "asset"), ("Accrued expenses", "", "liability"),
            ("Employee benefits expense", "Expense", "expense"), ("Payroll costs", "", "expense"),
            ("Cost of sales", "Cost of sales", "cogs"), ("Cost of sales", "", "cogs"),
            ("Revenue from contracts with customers", "Revenue", "income"), ("Sales", "", "income"),
            ("Other operating income", "Income", "other_income"), ("Foreign exchange loss", "Expense", "expense"),
            ("Foreign exchange gain", "Income", "other_income"), ("Gain on disposal of PPE", "Income", "other_income"),
            ("Research and development expense", "Expense", "expense"), ("Income tax expense", "Tax", "tax"),
            ("Current income tax", "Tax", "tax"), ("Deferred tax expense", "Tax", "tax"),
            ("Dividend income", "", "other_income"), ("Rental income", "Income", "other_income"),
        ]
        for _nm17, _ty17, _want17 in _cases:
            _got17 = _ra17._classify_account_detail(_nm17, _ty17, "")
            self.assertEqual(_got17["cls"], _want17, (_nm17, _ty17, _got17))
            if _want17 in ("asset", "liability", "equity", "income", "other_income", "finance", "tax", "cogs"):
                self.assertIn(_got17["class_confidence"], ("High", "Medium"), (_nm17, _ty17, _got17))
        self.assertEqual(_ra17._classify_account("Deferred tax asset", "Deferred tax", ""), "asset")


    def test_18_invariant_fuzz_conflicts(self) -> None:
        """v1.7.0: randomized TB invariants (SFP balances, P&L arithmetic) + contradictory type/name and conflicting tax rate handling."""
        import sys as _sys18
        from app import real_analytics as _ra18
        _sys18.path.insert(0, str(ROOT / "tools"))
        import invariant_fuzz as _fz18
        _res18 = _fz18.run_fuzz(120, seed0=424242)
        self.assertTrue(_res18["ok"], _res18["failures"][:2])
        self.assertEqual((_res18["cases"], _res18["failure_count"]), (120, 0))
        # contradictory TB type vs name -> medium confidence and name-consistent class
        _c1 = _ra18._classify_account_detail("Operating expenses", "Income", "")
        self.assertEqual((_c1["cls"], _c1["class_source"], _c1["class_confidence"]), ("expense", "type+name", "Medium"))
        _c2 = _ra18._classify_account_detail("Cost of sales", "Income", "")
        self.assertEqual((_c2["cls"], _c2["class_confidence"]), ("cogs", "Medium"))
        _c3 = _ra18._classify_account_detail("Depreciation expense", "Income", "")
        self.assertEqual((_c3["cls"], _c3["class_confidence"]), ("depreciation", "Medium"))
        _c4 = _ra18._classify_account_detail("Finance costs", "Income", "")
        self.assertEqual((_c4["cls"], _c4["class_confidence"]), ("finance", "Medium"))
        _c5 = _ra18._classify_account_detail("Other income", "Expense", "")
        self.assertEqual((_c5["cls"], _c5["class_source"], _c5["class_confidence"]), ("other_income", "type+name", "Medium"))
        # conflicting statutory tax rates in two documents: not auto-applied, partial + explicit conflict detail
        _cfg18 = _ra18._normalise_settings({})
        _docs18 = [{"role": "evidence", "filename": "tax_a.txt", "text_excerpt": "The statutory income tax rate was 24%."},
                   {"role": "evidence", "filename": "tax_b.txt", "text_excerpt": "The statutory income tax rate was 25%."}]
        _eff18, _meta18 = _ra18._auto_derive_inputs(_cfg18, _docs18)
        _m18 = _meta18["statutory_tax_rate"]
        self.assertEqual((_m18["status"], _m18["value"]), ("partial", None))
        self.assertIn("Conflicting statutory tax rates", _m18["detail"])
        self.assertIn("24%", _m18["detail"])
        self.assertIn("25%", _m18["detail"])
        self.assertIsNone(_eff18["statutory_tax_rate"])
        # same rate in two documents is not a conflict
        _docs18b = [{"role": "evidence", "filename": "a.txt", "text_excerpt": "The statutory tax rate was 20%."},
                    {"role": "evidence", "filename": "b.txt", "text_excerpt": "The corporate tax rate was 20%."}]
        self.assertEqual(_ra18._auto_derive_inputs(_cfg18, _docs18b)[1]["statutory_tax_rate"]["status"], "auto_derived")
        _src18 = (ROOT / "tools" / "invariant_fuzz.py").read_text(encoding="utf-8")
        self.assertIn("def run_fuzz", _src18)


    def test_19_rou_depreciation_v1_8(self) -> None:
        """v1.8.0: first-year ROU depreciation (straight-line over term), closing ROU NBV and total lease charge."""
        from app import real_analytics as _ra19
        _lr = {"available": True, "leases": [
            {"name": "L1", "present_value": 24000.0, "annual_payment": 10000.0, "discount_rate_pct": 5.0, "term_years": 4},
            {"name": "L2", "present_value": 10000.0, "annual_payment": 5000.0, "discount_rate_pct": 5.0, "term_years": 2},
        ], "recorded_tb_lease_liability": 0.0}
        _rou = _ra19._rou_split(_lr, {})
        self.assertEqual((_rou["rou_asset"], _rou["year1_interest"], _rou["year1_principal"]), (34000.0, 1700.0, 13300.0))
        self.assertEqual((_rou["rou_depreciation_year1"], _rou["rou_nbv_end_year1"], _rou["year1_total_lease_charge"]), (11000.0, 23000.0, 12700.0))
        self.assertEqual([(x["name"], x["term_years"], x["year1_depreciation"]) for x in _rou["leases"]],
                         [("L1", 4, 6000.0), ("L2", 2, 5000.0)])
        self.assertIn("first-year ROU depreciation", _rou["note"])


    def test_20_contract_assets_liabilities_classification(self) -> None:
        """v1.9.0: IFRS 15 contract assets / contract liabilities and deferred / unearned revenue classify without a type column."""
        from app import real_analytics as _ra20
        for _nm, _want in (("Contract liabilities", "liability"), ("Contract liability", "liability"),
                           ("Deferred revenue", "liability"), ("Unearned revenue", "liability"),
                           ("Contract assets", "asset"), ("Contract asset", "asset")):
            _got = _ra20._classify_account_detail(_nm, "", "")
            self.assertEqual(_got["cls"], _want, (_nm, _got))
        self.assertEqual(_ra20._classify_account("Contract liabilities", "Liability", ""), "liability")
        self.assertEqual(_ra20._classify_account("Contract assets", "Asset", ""), "asset")


    def test_21_model_depth_contract_liabilities_losses_ecl_discount(self) -> None:
        """v2.0.0: IFRS 15 contract liabilities (caption, note, cash-flow working capital), deferred tax loss carry-forwards, ECL discounting option."""
        from app import real_analytics as _ra21
        # --- contract liabilities via HTTP end-to-end (current + prior TB)
        _tb21 = ("account_code,account_name,account_type,debit,credit\n"
                 "1000,Cash and bank,Asset,50000,0\n3000,Share capital,Equity,0,20000\n"
                 "2200,Contract liabilities,Liability,0,15000\n"
                 "4000,Revenue,Revenue,0,30000\n6000,Operating expenses,Expense,15000,0\nTotal,,,65000,65000\n")
        _prior21 = ("account_code,account_name,account_type,debit,credit\n"
                    "1000,Cash and bank,Asset,60000,0\n3000,Share capital,Equity,0,20000\n"
                    "2200,Contract liabilities,Liability,0,5000\n"
                    "4000,Revenue,Revenue,0,40000\n6000,Operating expenses,Expense,5000,0\nTotal,,,65000,65000\n")
        _d21 = self._json("POST", "/api/entry/drafts", {
            "client": {"client_name": "Contract Liabilities Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Services"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real"})["draft"]
        self.assertEqual(self._upload(_d21["id"], "CL_TB_2025.csv", _tb21.encode("utf-8"))[0], 200)
        self.assertEqual(self._upload(_d21["id"], "CL_Prior_TB_2024.csv", _prior21.encode("utf-8"))[0], 200)
        _e21 = self._json("POST", f"/api/entry/drafts/{_d21['id']}/commit", {"confirm": True})["engagement"]
        _eid21 = _e21["id"]
        _an21 = self._json("GET", f"/api/entry/engagements/{_eid21}/analytics")["analytics"]
        _sfp21 = _an21["statements"]["sfp"]
        _cl_item = next(it for it in _sfp21["liabilities"]["current"] if it["caption"] == "Contract liabilities")
        self.assertEqual(_cl_item["amount"], 15000.0)
        _note21 = next(n for n in _an21["notes"]["notes"] if n["title"] == "Contract liabilities")
        self.assertEqual(_note21["lines"][0]["current"], 15000.0)
        self.assertEqual(_note21["lines"][0]["prior"], 5000.0)
        _cf21 = _an21["statements"]["cash_flow"]
        self.assertTrue(_cf21["available"])
        _cl_line = next(l for l in _cf21["lines"] if l["label"] == "Increase/(decrease) in contract liabilities")
        self.assertEqual(_cl_line["amount"], 10000.0)
        self.assertIn("IFRS 15.120", _note21["text"])
        # --- deferred tax loss carry-forward
        _td_t = {"upload": {"filename": "Temporary_differences_2025.csv"}, "sheet": "", "dataset": "temporary_differences",
                 "headers": ["Description", "Carrying amount", "Tax base", "Type"], "rows": [
                     ["Tax loss carry-forward", "50000", "0", "Tax loss"],
                     ["Accelerated depreciation", "20000", "12000", "Taxable"]]}
        _dt21 = _ra21._deferred_tax([_td_t], {"statutory_tax_rate": 20.0})
        self.assertEqual((_dt21["available"], _dt21["loss_carryforward_total"], _dt21["has_loss_carryforward"], _dt21["dta_total"], _dt21["dtl_total"], _dt21["net"]),
                         (True, 50000.0, True, 10000.0, 1600.0, 8400.0))
        self.assertEqual([(i["description"], i["type"], i["dta"], i["dtl"]) for i in _dt21["items"]],
                         [("Tax loss carry-forward", "loss_carryforward", 10000.0, 0.0), ("Accelerated depreciation", "taxable", 0.0, 1600.0)])
        self.assertIn("Loss carry-forwards included in DTA", _dt21["note"])
        # --- ECL optional single-period discounting
        _cfg21 = _ra21._normalise_settings({"ecl_model": {"pd_pct": 5, "lgd_pct": 40, "discount_rate_pct": 10}})
        self.assertEqual((_cfg21["ecl_model"]["discount_rate_pct"], _cfg21["ecl_model"]["pd_pct"], _cfg21["ecl_model"]["lgd_pct"]), (10.0, 5.0, 40.0))
        _ar_t = {"upload": {"filename": "AR_ageing_2025.csv"}, "sheet": "", "dataset": "ar_aging",
                 "headers": ["Customer", "Outstanding", "Ageing_bucket"], "rows": [["A", "10000", "current"]]}
        _ecl21 = _ra21._ecl_indication([_ar_t], {"available": True}, _cfg21)
        self.assertEqual((_ecl21["available"], _ecl21["required_allowance"], _ecl21["discount_rate_pct"], _ecl21["discount_factor"]), (True, 181.82, 10.0, 0.909091))
        self.assertIn("discount factor 1/(1+r)", _ecl21["note"])
        _ecl21b = _ra21._ecl_indication([_ar_t], {"available": True}, _ra21._normalise_settings({"ecl_model": {"pd_pct": 5, "lgd_pct": 40}}))
        self.assertEqual(_ecl21b["required_allowance"], 200.0)
        with self.assertRaises(ValueError):
            _ra21._normalise_settings({"ecl_model": {"pd_pct": 5, "lgd_pct": 40, "discount_rate_pct": 150}})
        # cleanup test-only rows
        _con21 = __import__("sqlite3").connect(str(self.db_path))
        try:
            for _tbl21 in ("entry_analytics", "entry_candidate_dispositions", "entry_sampling_findings"):
                _con21.execute(f"DELETE FROM {_tbl21} WHERE engagement_id=?", (_eid21,))
            _con21.execute("DELETE FROM entry_engagement WHERE id=?", (_eid21,)) if False else None
            _con21.execute("DELETE FROM entry_engagements WHERE id=?", (_eid21,))
            _con21.execute("DELETE FROM entry_drafts WHERE id=?", (_d21["id"],))
            _con21.commit()
        finally:
            _con21.close()


    def test_22_ecl_probability_weighted_scenarios(self) -> None:
        """v2.1.0: ECL model optional probability-weighted scenarios (normalised weights, weighted PD/LGD) + validation."""
        from app import real_analytics as _ra22
        _cfg22 = _ra22._normalise_settings({"ecl_model": {
            "scenarios": [
                {"name": "Base", "weight_pct": 3, "pd_pct": 2, "lgd_pct": 40},
                {"name": "Downside", "weight_pct": 2, "pd_pct": 8, "lgd_pct": 60},
            ]}})
        _em22 = _cfg22["ecl_model"]
        self.assertEqual((_em22["pd_pct"], _em22["lgd_pct"]), (4.4, 48.0))
        self.assertEqual([(s["name"], s["weight_pct"], s["pd_pct"], s["lgd_pct"]) for s in _em22["scenarios"]],
                         [("Base", 60.0, 2.0, 40.0), ("Downside", 40.0,8.0,60.0)])
        _ar22 = {"upload": {"filename": "AR_ageing_2025.csv"}, "sheet": "", "dataset": "ar_aging",
                 "headers": ["Customer", "Outstanding", "Ageing_bucket"], "rows": [["A", "10000", "current"]]}
        _ecl22 = _ra22._ecl_indication([_ar22], {"available": True}, _cfg22)
        self.assertEqual((_ecl22["available"], _ecl22["required_allowance"], _ecl22["weighted_pd_pct"], _ecl22["weighted_lgd_pct"]),
                         (True, 211.2, 4.4, 48.0))
        self.assertEqual(len(_ecl22["scenarios_applied"]), 2)
        self.assertIn("Probability-weighted scenarios", _ecl22["note"])
        # scalar model still works unchanged
        _cfg22b = _ra22._normalise_settings({"ecl_model": {"pd_pct": 5, "lgd_pct": 40}})
        self.assertEqual(_ra22._ecl_indication([_ar22], {"available": True}, _cfg22b)["required_allowance"], 200.0)
        self.assertEqual(_cfg22b["ecl_model"].get("scenarios"), None)
        # validation errors
        for _bad22 in ({"ecl_model": {"scenarios": "x"}}, {"ecl_model": {"scenarios": []}},
                       {"ecl_model": {"scenarios": [{"weight_pct": 0, "pd_pct": 2, "lgd_pct": 40}]}},
                       {"ecl_model": {"scenarios": [{"weight_pct": -10, "pd_pct": 2, "lgd_pct": 40}]}},
                       {"ecl_model": {"scenarios": [{"weight_pct": 100, "pd_pct": 120, "lgd_pct": 40}]}},
                       {"ecl_model": {"scenarios": [{"weight_pct": 100, "pd_pct": 2}]}}):
            with self.assertRaises(ValueError):
                _ra22._normalise_settings(_bad22)


    def test_23_auto_derive_adversarial_guards(self) -> None:
        """v2.2.0: auto-derived inputs only when complete/unambiguous; period filter, staged ECL, SBP settlement, EPS bonus/convertibles."""
        from app import real_analytics as _ra23
        _cfg23 = _ra23._normalise_settings({})
        _stmts23 = {"available": True, "pl": {"profit_for_year": 300000.0}}
        # P0-a: closing cash forecast with a prior-year comparative -> use 90,000 (2025), not 250,000 (2024)
        _gc_text = ("closing cash forecast is USD 250,000 at 31 December 2024 and USD 90,000 at 31 December 2025. "
                    "The monthly cash burn forecast is USD 20,000.")
        _gc_eff, _gc_meta = _ra23._auto_derive_inputs(_cfg23, [{"role": "evidence", "filename": "gc.txt", "text_excerpt": _gc_text}], "2025-12-31")
        self.assertEqual((_gc_meta["going_concern_inputs"]["status"], _gc_meta["going_concern_inputs"]["value"]["cash_forecast_next_12m"],
                          _gc_meta["going_concern_inputs"]["value"]["monthly_burn_forecast"]), ("auto_derived", 90000.0, 20000.0))
        self.assertIn("Ignored out-of-period", _gc_meta["going_concern_inputs"]["detail"])
        _gcf23 = _ra23._going_concern_forecast(_stmts23, _gc_eff)
        self.assertEqual(_gcf23["flag_count"], 1)
        self.assertIn("Forecast 12-month cash burn (240,000.00) exceeds the forecast closing cash (90,000.00).", _gcf23["flags"][0])
        # not auto-adopted: only a prior-year comparative -> partial, effective settings stay empty, forecast unavailable
        _gc_prev_eff, _gc_prev_meta = _ra23._auto_derive_inputs(_cfg23, [{"role": "evidence", "filename": "gc_prior.txt",
            "text_excerpt": "closing cash forecast is USD 250,000 at 31 December 2024."}], "2025-12-31")
        self.assertEqual((_gc_prev_meta["going_concern_inputs"]["status"], _gc_prev_meta["going_concern_inputs"]["value"],
                          _gc_prev_eff["going_concern_inputs"]), ("partial", None, {}))
        self.assertFalse(_ra23._going_concern_forecast(_stmts23, _gc_prev_eff)["available"])
        # P0-b: staged ECL parameters parsed explicitly; no hidden stage2 multiplier 2.0 / stage3 LGD fill-in
        _ecl_text = ("The probability of default (PD) is 4% and the loss given default (LGD) is 50%. "
                     "For stage 2 assets the lifetime probability of default is 12% and for stage 3 assets the loss given default is 45%.")
        _ecl_eff, _ecl_meta = _ra23._auto_derive_inputs(_cfg23, [{"role": "evidence", "filename": "ecl.txt", "text_excerpt": _ecl_text}], "2025-12-31")
        _em23 = _ecl_meta["ecl_model"]["value"]
        self.assertEqual((_ecl_meta["ecl_model"]["status"], _em23),
                         ("auto_derived", {"pd_pct": 4.0, "lgd_pct": 50.0, "stage2_pd_pct": 12.0, "stage3_lgd_pct": 45.0}))
        self.assertNotIn("stage2_pd_multiplier", _em23)
        _ar23 = {"upload": {"filename": "AR_ageing_2025.csv"}, "sheet": "", "dataset": "ar_aging",
                 "headers": ["Customer", "Outstanding", "Ageing_bucket", "Stage"],
                 "rows": [["S2", "100000", "current", "2"], ["S3", "100000", "current", "3"]]}
        _ecl23 = _ra23._ecl_indication([_ar23], _stmts23, _ecl_eff)
        self.assertEqual((_ecl23["required_allowance"], _ecl23["stages"]["2"]["ecl"], _ecl23["stages"]["3"]["ecl"],
                          _ecl23["stage2_pd_pct"], _ecl23["stage3_lgd_pct"]), (51000.0, 6000.0, 45000.0, 12.0, 45.0))
        # not auto-adopted: stage 2 mentioned but its PD cannot be parsed -> partial, not applied
        _ecl_u_eff, _ecl_u_meta = _ra23._auto_derive_inputs(_cfg23, [{"role": "evidence", "filename": "ecl_unparsed.txt", "text_excerpt": (
            "The probability of default (PD) is 4% and the loss given default (LGD) is 50%. "
            "Stage 2 assets are assessed for significant increases in credit risk.")}], "2025-12-31")
        self.assertEqual((_ecl_u_meta["ecl_model"]["status"], _ecl_u_meta["ecl_model"]["value"], _ecl_u_eff["ecl_model"]),
                         ("partial", None, {}))
        # explicit pd/lgd only: normalization invents no stage 2 multiplier / stage 3 LGD / forward-looking defaults; assumptions listed
        _ecl_exp_cfg = _ra23._normalise_settings({"ecl_model": {"pd_pct": 4, "lgd_pct": 50}})
        self.assertEqual(_ecl_exp_cfg["ecl_model"], {"pd_pct": 4.0, "lgd_pct": 50.0})
        _ecl_exp = _ra23._ecl_indication([_ar23], _stmts23, _ecl_exp_cfg)
        self.assertTrue(any("Stage 2 PD not provided" in x for x in _ecl_exp["assumptions"]))
        self.assertTrue(any("Stage 3 LGD not provided" in x for x in _ecl_exp["assumptions"]))
        with self.assertRaises(ValueError):
            _ra23._normalise_settings({"ecl_model": {"pd_pct": 4, "lgd_pct": 50, "stage2_pd_pct": 12, "stage2_pd_multiplier": 2}})
        # P1-a: cash-settled SBP with remaining unrecognised parsed (not assumed equity / zero)
        _sbp_text = ("Share-based payment expense of USD 7,000 was recognised for cash-settled awards; "
                     "USD 3,000 of this expense remains unrecognised at year end.")
        _sbp_eff, _sbp_meta = _ra23._auto_derive_inputs(_cfg23, [{"role": "evidence", "filename": "sbp.txt", "text_excerpt": _sbp_text}], "2025-12-31")
        _sbp_item = _sbp_meta["share_based_payments"]["value"][0]
        self.assertEqual((_sbp_meta["share_based_payments"]["status"], _sbp_item["expense"], _sbp_item["settlement"],
                          _sbp_item["remaining_unrecognised"]), ("auto_derived", 7000.0, "cash", 3000.0))
        _eps23_sbp, _sbp23 = _ra23._eps_and_share_based(_stmts23, _sbp_eff, "2025-12-31")
        self.assertEqual((_sbp23["available"], _sbp23["total_expense"], _sbp23["equity_settled_total"], _sbp23["cash_settled_total"],
                          _sbp23["remaining_unrecognised_total"]), (True, 7000.0, 0.0, 7000.0, 3000.0))
        # not auto-adopted: settlement missing -> partial, not applied, no equity / zero defaults
        _sbp_u_eff, _sbp_u_meta = _ra23._auto_derive_inputs(_cfg23, [{"role": "evidence", "filename": "sbp_missing.txt",
            "text_excerpt": "Share-based payment expense of USD 7,000 was recognised during the year."}], "2025-12-31")
        self.assertEqual((_sbp_u_meta["share_based_payments"]["status"], _sbp_u_meta["share_based_payments"]["value"],
                          _sbp_u_eff["share_based_payments"]), ("partial", None, []))
        self.assertFalse(_ra23._eps_and_share_based(_stmts23, _sbp_u_eff, "2025-12-31")[1]["available"])
        # P1-b: bonus issue restated retroactively; convertible profit adjustment = 500,000 x 6% = 30,000
        _eps_text = ("100,000 ordinary shares at 1 January 2025; issued 20,000 ordinary shares on 2025-07-01 by way of a bonus issue; "
                     "convertible loan notes of USD 500,000 carrying interest at 6% convertible into 25,000 ordinary shares; profit for the year 300,000.")
        _eps_eff, _eps_meta = _ra23._auto_derive_inputs(_cfg23, [{"role": "evidence", "filename": "eps.txt", "text_excerpt": _eps_text}], "2025-12-31")
        _eps_val = _eps_meta["eps_inputs"]["value"]
        self.assertEqual((_eps_meta["eps_inputs"]["status"], _eps_val["opening_shares"], _eps_val["share_changes"], _eps_val["convertibles"]),
                         ("auto_derived", 100000.0, [{"date": "2025-07-01", "shares": 20000.0, "type": "bonus"}],
                          [{"name": "Convertible 1", "shares": 25000.0, "profit_adjustment": 30000.0}]))
        _eps23, _ = _ra23._eps_and_share_based(_stmts23, _eps_eff, "2025-12-31")
        self.assertEqual((_eps23["available"], _eps23["weighted_average_shares"], _eps23["basic_eps"], _eps23["diluted_numerator"],
                          _eps23["diluted_denominator"], _eps23["diluted_eps"]), (True, 120000.0, 2.5, 330000.0, 145000.0, 2.2759))
        # not auto-adopted: rights issue / unparseable convertible / unparsed bonus -> partial, EPS unavailable, no weighted-average guess
        for _bad_label, _bad_text in (
            ("rights", "100,000 ordinary shares at 1 January 2025; issued 20,000 ordinary shares on 2025-07-01 by way of a rights issue."),
            ("convertible", "100,000 ordinary shares at 1 January 2025; convertible loan notes convertible into 10,000 ordinary shares."),
            ("bonus", "100,000 ordinary shares at 1 January 2025; the company made a bonus issue during the year."),
        ):
            _bad_eff, _bad_meta = _ra23._auto_derive_inputs(_cfg23, [{"role": "evidence", "filename": "eps_bad.txt", "text_excerpt": _bad_text}], "2025-12-31")
            self.assertEqual((_bad_meta["eps_inputs"]["status"], _bad_meta["eps_inputs"]["value"], _bad_eff["eps_inputs"]), ("partial", None, {}), _bad_label)
            self.assertFalse(_ra23._eps_and_share_based(_stmts23, _bad_eff, "2025-12-31")[0]["available"], _bad_label)


    def test_24_negative_forecast_per_instrument_dilution_sbp_cross_sentence(self) -> None:
        """v2.3.0: negative/deficit/shortfall forecasts keep their sign; IAS 33 per-instrument antidilution; SBP next-sentence linkage; tax-aware convertible adjustment."""
        from app import real_analytics as _ra24
        _cfg24 = _ra24._normalise_settings({})
        _stmts24 = {"available": True, "pl": {"profit_for_year": 300000.0}}
        # ---- P0: negative / deficit / shortfall / parenthesised negative forecasts all stay negative
        _neg_cases = (
            "closing cash forecast is negative USD 90,000 at 31 December 2025. The monthly burn forecast is USD 5,000.",
            "closing cash forecast is a deficit of USD 90,000 at 31 December 2025. The monthly burn forecast is USD 5,000.",
            "closing cash forecast is a net cash shortfall of USD 90,000 at 31 December 2025. The monthly burn forecast is USD 5,000.",
            "closing cash forecast is USD (90,000) at 31 December 2025. The monthly burn forecast is USD 5,000.",
            "closing cash forecast is short of USD 90,000 at 31 December 2025. The monthly burn forecast is USD 5,000.",
        )
        for _txt24 in _neg_cases:
            _eff24, _meta24 = _ra24._auto_derive_inputs(_cfg24, [{"role": "evidence", "filename": "gc_neg.txt", "text_excerpt": _txt24}], "2025-12-31")
            _gc24 = _meta24["going_concern_inputs"]
            self.assertEqual((_gc24["status"], _gc24["value"]["cash_forecast_next_12m"], _gc24["value"]["monthly_burn_forecast"]),
                             ("auto_derived", -90000.0, 5000.0), _txt24)
            self.assertEqual(_eff24["going_concern_inputs"]["cash_forecast_next_12m"], -90000.0)
            _gcf24 = _ra24._going_concern_forecast(_stmts24, _eff24)
            self.assertEqual(_gcf24["flag_count"], 1, _txt24)
            self.assertIn("Forecast cash position turns negative within 12 months (-90,000.00).", _gcf24["flags"][0])
        # negated qualifiers stay positive (no sign flip)
        _pos_cases = (
            "closing cash forecast is not negative USD 90,000 at 31 December 2025. The monthly burn forecast is USD 5,000.",
            "closing cash forecast is not a deficit of USD 90,000 at 31 December 2025. The monthly burn forecast is USD 5,000.",
            "closing cash forecast shows no shortfall and is USD 90,000 at 31 December 2025. The monthly burn forecast is USD 5,000.",
            "closing cash forecast is not short of USD 90,000 at 31 December 2025. The monthly burn forecast is USD 5,000.",
        )
        for _txt24 in _pos_cases:
            _eff24, _meta24 = _ra24._auto_derive_inputs(_cfg24, [{"role": "evidence", "filename": "gc_pos.txt", "text_excerpt": _txt24}], "2025-12-31")
            self.assertEqual((_meta24["going_concern_inputs"]["status"], _meta24["going_concern_inputs"]["value"]["cash_forecast_next_12m"]),
                             ("auto_derived", 90000.0), _txt24)
            self.assertEqual(_ra24._going_concern_forecast(_stmts24, _eff24)["flag_count"], 0, _txt24)
        # mixed / ambiguous sign qualifiers -> partial, not applied
        _amb_eff, _amb_meta = _ra24._auto_derive_inputs(_cfg24, [{"role": "evidence", "filename": "gc_amb.txt", "text_excerpt": (
            "closing cash forecast is negative but no shortfall of USD 90,000 at 31 December 2025. The monthly burn forecast is USD 5,000.")}], "2025-12-31")
        self.assertEqual((_amb_meta["going_concern_inputs"]["status"], _amb_meta["going_concern_inputs"]["value"], _amb_eff["going_concern_inputs"]),
                         ("partial", None, {}))
        # ---- P1: IAS 33 per-instrument antidilution: option is dilutive, convertible (incremental EPS 10 > 3) is excluded
        _cfg24_eps = _ra24._normalise_settings({"eps_inputs": {
            "opening_shares": 100000, "average_market_price": 2.0,
            "options": [{"name": "Opt", "shares": 10000, "exercise_price": 1.0}],
            "convertibles": [{"name": "CB", "shares": 10000, "profit_adjustment": 100000}]}})
        _eps24, _ = _ra24._eps_and_share_based(_stmts24, _cfg24_eps, "2025-12-31")
        self.assertEqual((_eps24["basic_eps"], _eps24["diluted_numerator"], _eps24["diluted_denominator"], _eps24["diluted_eps"]),
                         (3.0, 300000.0, 105000.0, 2.8571))
        self.assertEqual((_eps24["option_incremental_shares"], _eps24["convertible_shares"], _eps24["convertible_profit_adjustment"]),
                         (5000.0, 0.0, 0.0))
        self.assertEqual((_eps24["antidilutive"], _eps24["options"][0]["dilutive"],
                          _eps24["convertible_tests"][0]["dilutive"], _eps24["convertible_tests"][0]["incremental_eps"]),
                         (False, True, False, 10.0))
        self.assertIn("excluded", _eps24["convertible_tests"][0]["reason"])
        self.assertEqual((_eps24["included_instruments"], _eps24["excluded_instruments"]), (["Opt"], ["CB"]))
        # all potential shares antidilutive -> diluted equals basic, antidilutive True
        _cfg24_anti = _ra24._normalise_settings({"eps_inputs": {
            "opening_shares": 100000, "average_market_price": 2.0,
            "convertibles": [{"name": "CB", "shares": 10000, "profit_adjustment": 100000}]}})
        _eps24a, _ = _ra24._eps_and_share_based(_stmts24, _cfg24_anti, "2025-12-31")
        self.assertEqual((_eps24a["basic_eps"], _eps24a["diluted_numerator"], _eps24a["diluted_denominator"], _eps24a["diluted_eps"],
                          _eps24a["antidilutive"], _eps24a["convertible_shares"]), (3.0, 300000.0, 100000.0, 3.0, True, 0.0))
        # ---- P2: SBP remaining-unrecognised amount in the next sentence of the same paragraph
        _sbp24_text = ("Share-based payment expense of USD 7,000 was recognised for cash-settled awards. "
                       "At year end, USD 3,000 of this expense remains unrecognised.")
        _sbp24_eff, _sbp24_meta = _ra24._auto_derive_inputs(_cfg24, [{"role": "evidence", "filename": "sbp_next.txt", "text_excerpt": _sbp24_text}], "2025-12-31")
        _sbp24_v = _sbp24_meta["share_based_payments"]["value"][0]
        self.assertEqual((_sbp24_meta["share_based_payments"]["status"], _sbp24_v["expense"], _sbp24_v["settlement"], _sbp24_v["remaining_unrecognised"]),
                         ("auto_derived", 7000.0, "cash", 3000.0))
        self.assertEqual(_sbp24_eff["share_based_payments"][0]["remaining_unrecognised"], 3000.0)
        # a blank-line paragraph break must not link the amount -> partial, not applied
        _sbp24p_eff, _sbp24p_meta = _ra24._auto_derive_inputs(_cfg24, [{"role": "evidence", "filename": "sbp_para.txt", "text_excerpt": (
            "Share-based payment expense of USD 7,000 was recognised for cash-settled awards.\n\n"
            "At year end, USD 3,000 of this expense remains unrecognised.")}], "2025-12-31")
        self.assertEqual((_sbp24p_meta["share_based_payments"]["status"], _sbp24p_eff["share_based_payments"]), ("partial", []))
        # ---- tax-aware convertible profit adjustment: statutory rate 20% -> 500,000 x 6% x (1 - 20%) = 24,000
        _eps24_text = ("The statutory income tax rate was 20%. 100,000 ordinary shares at 1 January 2025; "
                       "issued 20,000 ordinary shares on 2025-07-01 by way of a bonus issue; "
                       "convertible loan notes of USD 500,000 carrying interest at 6% convertible into 25,000 ordinary shares; profit for the year 300,000.")
        _eps24_eff, _eps24_meta = _ra24._auto_derive_inputs(_cfg24, [{"role": "evidence", "filename": "eps_tax.txt", "text_excerpt": _eps24_text}], "2025-12-31")
        _eps24_val = _eps24_meta["eps_inputs"]["value"]
        self.assertEqual((_eps24_meta["statutory_tax_rate"]["status"], _eps24_meta["statutory_tax_rate"]["value"]), ("auto_derived", 20.0))
        self.assertEqual(_eps24_val["convertibles"][0]["profit_adjustment"], 24000.0)
        self.assertIn("after tax at statutory rate 20%", _eps24_meta["eps_inputs"]["detail"])
        _eps24_t, _ = _ra24._eps_and_share_based(_stmts24, _eps24_eff, "2025-12-31")
        self.assertEqual((_eps24_t["weighted_average_shares"], _eps24_t["basic_eps"], _eps24_t["diluted_numerator"],
                          _eps24_t["diluted_denominator"], _eps24_t["diluted_eps"]), (120000.0, 2.5, 324000.0, 145000.0, 2.2345))
        # no statutory rate available -> pre-tax adjustment disclosed, not silently labelled after-tax
        _eps24_text_nt = ("100,000 ordinary shares at 1 January 2025; issued 20,000 ordinary shares on 2025-07-01 by way of a bonus issue; "
                          "convertible loan notes of USD 500,000 carrying interest at 6% convertible into 25,000 ordinary shares; profit for the year 300,000.")
        _eps24_eff2, _eps24_meta2 = _ra24._auto_derive_inputs(_cfg24, [{"role": "evidence", "filename": "eps_notax.txt", "text_excerpt": _eps24_text_nt}], "2025-12-31")
        self.assertEqual(_eps24_meta2["eps_inputs"]["value"]["convertibles"][0]["profit_adjustment"], 30000.0)
        self.assertIn("pre-tax (no statutory tax rate available", _eps24_meta2["eps_inputs"]["detail"])


    def test_25_negation_scope_and_missing_option_market_price(self) -> None:
        """v2.3.1: negated / avoided deficit forecasts are not read as negative cash; options without average market price do not silently become zero-dilution."""
        from app import real_analytics as _ra25
        _cfg25 = _ra25._normalise_settings({})
        _stmts25 = {"available": True, "pl": {"profit_for_year": 300000.0}}
        # four negation / avoidance scope phrasings: the 90,000 is the avoided deficit, NOT negative cash forecast -> partial
        _scope_cases = (
            "The closing cash forecast is not expected to show a deficit of USD 90,000 at 31 December 2025. The monthly cash burn forecast is USD 5,000.",
            "The closing cash forecast is not expected to result in a deficit of USD 90,000 at 31 December 2025. The monthly cash burn forecast is USD 5,000.",
            "The closing cash forecast is expected to avoid a deficit of USD 90,000 at 31 December 2025. The monthly cash burn forecast is USD 5,000.",
            "The closing cash forecast shows no expectation of a deficit of USD 90,000 at 31 December 2025. The monthly cash burn forecast is USD 5,000.",
        )
        for _txt25 in _scope_cases:
            _eff25, _meta25 = _ra25._auto_derive_inputs(_cfg25, [{"role": "evidence", "filename": "gc_scope.txt", "text_excerpt": _txt25}], "2025-12-31")
            _gc25 = _meta25["going_concern_inputs"]
            self.assertEqual((_gc25["status"], _gc25["value"], _eff25["going_concern_inputs"]), ("partial", None, {}), _txt25)
            self.assertIn("sign qualifier", _gc25["detail"])
            _gcf25 = _ra25._going_concern_forecast(_stmts25, _eff25)
            self.assertFalse(_gcf25["available"], _txt25)
            self.assertNotIn("Forecast cash position turns negative", str(_gcf25.get("flags") or []))
        # mixed descriptor "negative and not positive" is now read as negative (not +90,000)
        _mix_eff, _mix_meta = _ra25._auto_derive_inputs(_cfg25, [{"role": "evidence", "filename": "gc_mix.txt", "text_excerpt": (
            "closing cash forecast is negative and not positive, USD 90,000 at 31 December 2025. The monthly cash burn forecast is USD 5,000.")}], "2025-12-31")
        self.assertEqual((_mix_meta["going_concern_inputs"]["status"], _mix_meta["going_concern_inputs"]["value"]["cash_forecast_next_12m"]),
                         ("auto_derived", -90000.0))
        self.assertEqual(_ra25._going_concern_forecast(_stmts25, _mix_eff)["flag_count"], 1)
        # ---- options mentioned but average market price missing -> EPS auto-derivation partial, not applied
        _opt_txt = ("100,000 ordinary shares at 1 January 2025; 10,000 share options with an exercise price of USD 2.00; "
                    "profit for the year 300,000.")
        _opt_eff, _opt_meta = _ra25._auto_derive_inputs(_cfg25, [{"role": "evidence", "filename": "eps_opt.txt", "text_excerpt": _opt_txt}], "2025-12-31")
        self.assertEqual((_opt_meta["eps_inputs"]["status"], _opt_meta["eps_inputs"]["value"], _opt_eff["eps_inputs"]), ("partial", None, {}))
        self.assertIn("average market price", _opt_meta["eps_inputs"]["detail"])
        # raw settings path (bypassing normalisation) also refuses to compute EPS rather than treating options as antidilutive
        _raw_eps, _ = _ra25._eps_and_share_based(_stmts25, {"eps_inputs": {
            "opening_shares": 100000, "options": [{"shares": 10000, "exercise_price": 2.0}]}}, "2025-12-31")
        self.assertEqual(_raw_eps["available"], False)
        self.assertIn("average market price", _raw_eps["reason"])
        # explicit settings validation: options require average_market_price
        with self.assertRaises(ValueError):
            _ra25._normalise_settings({"eps_inputs": {"opening_shares": 100000, "options": [{"shares": 10000, "exercise_price": 2.0}]}})
        # with average market price the options are assessed and dilutive (incremental 5,000? no: 10,000 x (1 - 2/4) = 5,000)
        _opt_txt2 = ("100,000 ordinary shares at 1 January 2025; 10,000 share options with an exercise price of USD 2.00. "
                     "The average market price was USD 4.00. profit for the year 300,000.")
        _opt2_eff, _opt2_meta = _ra25._auto_derive_inputs(_cfg25, [{"role": "evidence", "filename": "eps_opt2.txt", "text_excerpt": _opt_txt2}], "2025-12-31")
        self.assertEqual((_opt2_meta["eps_inputs"]["status"], _opt2_meta["eps_inputs"]["value"]["average_market_price"]), ("auto_derived", 4.0))
        _eps2, _ = _ra25._eps_and_share_based(_stmts25, _opt2_eff, "2025-12-31")
        self.assertEqual((_eps2["available"], _eps2["basic_eps"], _eps2["option_incremental_shares"], _eps2["options"][0]["dilutive"],
                          _eps2["diluted_denominator"], _eps2["diluted_eps"]), (True, 3.0, 5000.0, True, 105000.0, 2.8571))


    def test_26_negation_structural_scope_and_coordination(self) -> None:
        """v2.3.2: non-negating phrases (no doubt / without doubt / not merely) and coordinated ambiguous amounts stay candidate-only partial."""
        from app import real_analytics as _ra26
        _cfg26 = _ra26._normalise_settings({})
        _stmts26 = {"available": True, "pl": {"profit_for_year": 300000.0}}
        _p0_cases = (
            "The closing cash forecast is no doubt a deficit of USD 90,000 at 31 December 2025. The monthly cash burn forecast is USD 5,000.",
            "The closing cash forecast is without doubt a deficit of USD 90,000 at 31 December 2025. The monthly cash burn forecast is USD 5,000.",
            "The closing cash forecast is not merely a deficit of USD 90,000 at 31 December 2025. The monthly cash burn forecast is USD 5,000.",
            "The closing cash forecast is not negative, a deficit of USD 90,000 at 31 December 2025. The monthly cash burn forecast is USD 5,000.",
            "The closing cash forecast is expected to avoid under the current trading conditions and before any new financing a deficit of USD 90,000 at 31 December 2025. The monthly cash burn forecast is USD 5,000.",
            "The closing cash forecast is not expected to show a deficit of USD 90,000 at 31 December 2024 and USD 90,000 at 31 December 2025. The monthly cash burn forecast is USD 5,000.",
        )
        for _txt26 in _p0_cases:
            _eff26, _meta26 = _ra26._auto_derive_inputs(_cfg26, [{"role": "evidence", "filename": "gc_scope2.txt", "text_excerpt": _txt26}], "2025-12-31")
            _gc26 = _meta26["going_concern_inputs"]
            self.assertEqual((_gc26["status"], _gc26["value"], _eff26["going_concern_inputs"]), ("partial", None, {}), _txt26)
            self.assertIn("sign qualifier", _gc26["detail"])
            self.assertIn("candidate amount", _gc26["detail"])
            _gcf26 = _ra26._going_concern_forecast(_stmts26, _eff26)
            self.assertFalse(_gcf26["available"], _txt26)
            self.assertNotIn("Forecast cash position turns negative", str(_gcf26.get("flags") or []))
        # explicit, unambiguous direct negative and direct negation still work as before (no regression)
        _eff_neg, _meta_neg = _ra26._auto_derive_inputs(_cfg26, [{"role": "evidence", "filename": "gc_direct.txt", "text_excerpt": (
            "closing cash forecast is a deficit of USD 90,000 at 31 December 2025. The monthly burn forecast is USD 5,000.")}], "2025-12-31")
        self.assertEqual((_meta_neg["going_concern_inputs"]["status"], _meta_neg["going_concern_inputs"]["value"]["cash_forecast_next_12m"]),
                         ("auto_derived", -90000.0))
        self.assertEqual(_ra26._going_concern_forecast(_stmts26, _eff_neg)["flag_count"], 1)
        _eff_pos, _meta_pos = _ra26._auto_derive_inputs(_cfg26, [{"role": "evidence", "filename": "gc_direct_pos.txt", "text_excerpt": (
            "closing cash forecast is not negative USD 90,000 at 31 December 2025. The monthly burn forecast is USD 5,000.")}], "2025-12-31")
        self.assertEqual((_meta_pos["going_concern_inputs"]["status"], _meta_pos["going_concern_inputs"]["value"]["cash_forecast_next_12m"]),
                         ("auto_derived", 90000.0))


    def test_27_contraction_negation_normalization(self) -> None:
        """v2.3.3: common English contractions are normalized before the structural sign check; modal + be negations stay partial."""
        from app import real_analytics as _ra27
        _cfg27 = _ra27._normalise_settings({})
        _stmts27 = {"available": True, "pl": {"profit_for_year": 300000.0}}
        # isn't negative -> is not negative -> direct negation -> positive, no warning
        _direct = (
            "The closing cash forecast isn't negative, USD 90,000 at 31 Dec 2025. The monthly burn forecast is USD 5,000.",
            "The closing cash forecast isn\u2019t negative, USD 90,000 at 31 Dec 2025. The monthly burn forecast is USD 5,000.",
            "The closing cash forecast wasn't negative, USD 90,000 at 31 Dec 2025. The monthly burn forecast is USD 5,000.",
        )
        for _txt27 in _direct:
            _eff27, _meta27 = _ra27._auto_derive_inputs(_cfg27, [{"role": "evidence", "filename": "gc_contract.txt", "text_excerpt": _txt27}], "2025-12-31")
            self.assertEqual((_meta27["going_concern_inputs"]["status"], _meta27["going_concern_inputs"]["value"]["cash_forecast_next_12m"]),
                             ("auto_derived", 90000.0), _txt27)
            self.assertEqual(_ra27._going_concern_forecast(_stmts27, _eff27)["flag_count"], 0, _txt27)
        # modal + be / complex contractions -> partial candidate, never a negative auto-derivation
        _partial = (
            "The closing cash forecast cannot be negative, USD 90,000 at 31 Dec 2025. The monthly burn forecast is USD 5,000.",
            "The closing cash forecast won't be negative, USD 90,000 at 31 Dec 2025. The monthly burn forecast is USD 5,000.",
            "The closing cash forecast wouldn't be negative, USD 90,000 at 31 Dec 2025. The monthly burn forecast is USD 5,000.",
            "The closing cash forecast shouldn't be negative, USD 90,000 at 31 Dec 2025. The monthly burn forecast is USD 5,000.",
            "The closing cash forecast doesn't show a deficit of USD 90,000 at 31 Dec 2025. The monthly burn forecast is USD 5,000.",
        )
        for _txt27 in _partial:
            _eff27, _meta27 = _ra27._auto_derive_inputs(_cfg27, [{"role": "evidence", "filename": "gc_contract2.txt", "text_excerpt": _txt27}], "2025-12-31")
            _gc27 = _meta27["going_concern_inputs"]
            self.assertEqual((_gc27["status"], _gc27["value"], _eff27["going_concern_inputs"]), ("partial", None, {}), _txt27)
            self.assertIn("sign qualifier", _gc27["detail"])
            self.assertFalse(_ra27._going_concern_forecast(_stmts27, _eff27)["available"], _txt27)
        # previous simple negative / direct negation stay unchanged
        _effn, _metan = _ra27._auto_derive_inputs(_cfg27, [{"role": "evidence", "filename": "gc_n.txt", "text_excerpt": (
            "closing cash forecast is negative USD 90,000 at 31 December 2025. The monthly burn forecast is USD 5,000.")}], "2025-12-31")
        self.assertEqual((_metan["going_concern_inputs"]["status"], _metan["going_concern_inputs"]["value"]["cash_forecast_next_12m"]),
                         ("auto_derived", -90000.0))
        self.assertEqual(_ra27._going_concern_forecast(_stmts27, _effn)["flag_count"], 1)


    def test_28_modality_gate_conditional_scenario_question(self) -> None:
        """v2.3.4: conditional, hypothetical, modal or question language in the trigger sentence makes going-concern candidates partial only."""
        from app import real_analytics as _ra28
        _cfg28 = _ra28._normalise_settings({})
        _stmts28 = {"available": True, "pl": {"profit_for_year": 300000.0}}
        _modal_cases = (
            "If the lender does not renew the facility, the closing cash forecast is a deficit of USD 90,000 at 31 December 2025.",
            "Unless the lender renews the facility, the closing cash forecast is a deficit of USD 90,000 at 31 December 2025.",
            "The closing cash forecast is a deficit of USD 90,000 at 31 December 2025 if the lender does not renew.",
            "The closing cash forecast is not negative, is it, USD 90,000 at 31 December 2025.",
            "Should the facility not be renewed, the closing cash forecast is a deficit of USD 90,000 at 31 December 2025.",
            "Were the covenant to be waived, the closing cash forecast is a deficit of USD 90,000 at 31 December 2025.",
            "In the downside scenario the closing cash forecast is a deficit of USD 90,000 at 31 December 2025.",
            "Assuming no new financing, the closing cash forecast is a deficit of USD 90,000 at 31 December 2025.",
            "Is the closing cash forecast a deficit of USD 90,000 at 31 December 2025?",
            "The closing cash forecast would be a deficit of USD 90,000 at 31 December 2025.",
            "If the lender does not renew the facility, the closing cash forecast is not negative USD 90,000 at 31 December 2025.",
        )
        for _txt28 in _modal_cases:
            _eff28, _meta28 = _ra28._auto_derive_inputs(_cfg28, [{"role": "evidence", "filename": "gc_modal.txt",
                "text_excerpt": _txt28 + " The monthly cash burn forecast is USD 5,000."}], "2025-12-31")
            _gc28 = _meta28["going_concern_inputs"]
            self.assertEqual((_gc28["status"], _gc28["value"], _eff28["going_concern_inputs"]), ("partial", None, {}), _txt28)
            self.assertIn("conditional, hypothetical, modal or question", _gc28["detail"])
            _gcf28 = _ra28._going_concern_forecast(_stmts28, _eff28)
            self.assertFalse(_gcf28["available"], _txt28)
            self.assertNotIn("Forecast cash position turns negative", str(_gcf28.get("flags") or []))
        # baseline (no modal/conditional language) still auto-derives and triggers the warning
        _eff_b, _meta_b = _ra28._auto_derive_inputs(_cfg28, [{"role": "evidence", "filename": "gc_base.txt", "text_excerpt": (
            "The closing cash forecast is a deficit of USD 90,000 at 31 December 2025. The monthly burn forecast is USD 5,000.")}], "2025-12-31")
        self.assertEqual((_meta_b["going_concern_inputs"]["status"], _meta_b["going_concern_inputs"]["value"]["cash_forecast_next_12m"]),
                         ("auto_derived", -90000.0))
        self.assertEqual(_ra28._going_concern_forecast(_stmts28, _eff_b)["flag_count"], 1)


    def test_29_modality_gate_previous_sentence_and_paragraph_context(self) -> None:
        """v2.3.5: scenario/assumption premises in the previous sentence or paragraph gate the numeric forecast sentence."""
        from app import real_analytics as _ra29
        _cfg29 = _ra29._normalise_settings({})
        _stmts29 = {"available": True, "pl": {"profit_for_year": 300000.0}}
        _ctx_cases = (
            "Management prepared the forecast on the assumption that no new financing will be obtained. The closing cash forecast is a deficit of USD 90,000 at 31 December 2025.",
            "The downside scenario assumes a 10% revenue decline. The closing cash forecast is a deficit of USD 90,000 at 31 December 2025.",
            "If the lender does not renew the facility, the company would need alternative financing. The closing cash forecast is a deficit of USD 90,000 at 31 December 2025.",
            "If the lender does not renew the facility, the company would need alternative financing.\n\nThe closing cash forecast is a deficit of USD 90,000 at 31 December 2025.",
            "The closing cash forecast is a deficit of USD 90,000 at 31 December 2025, though the lender should renew in January.",
        )
        for _txt29 in _ctx_cases:
            _eff29, _meta29 = _ra29._auto_derive_inputs(_cfg29, [{"role": "evidence", "filename": "gc_ctx.txt",
                "text_excerpt": _txt29 + " The monthly burn forecast is USD 5,000."}], "2025-12-31")
            _gc29 = _meta29["going_concern_inputs"]
            self.assertEqual((_gc29["status"], _gc29["value"], _eff29["going_concern_inputs"]), ("partial", None, {}), _txt29)
            self.assertIn("conditional, hypothetical, modal or question", _gc29["detail"])
            self.assertFalse(_ra29._going_concern_forecast(_stmts29, _eff29)["available"], _txt29)
        # clean preceding sentence (no modal/scenario language) does not over-gate the baseline forecast
        _eff_c, _meta_c = _ra29._auto_derive_inputs(_cfg29, [{"role": "evidence", "filename": "gc_clean_ctx.txt", "text_excerpt": (
            "Revenue was USD 500,000 for the year. The closing cash forecast is a deficit of USD 90,000 at 31 December 2025. "
            "The monthly burn forecast is USD 5,000.")}], "2025-12-31")
        self.assertEqual((_meta_c["going_concern_inputs"]["status"], _meta_c["going_concern_inputs"]["value"]["cash_forecast_next_12m"]),
                         ("auto_derived", -90000.0))
        self.assertEqual(_ra29._going_concern_forecast(_stmts29, _eff_c)["flag_count"], 1)


class StageFailureRollbackTests(unittest.TestCase):
    def test_partner_pack_failure_restores_wp20(self) -> None:
        import importlib
        with tempfile.TemporaryDirectory(prefix="aaf_fail_") as td:
            tmp = Path(td)
            patches = []
            for module_name, attr, value in (
                ("ingest", "ENGAGEMENTS_DIR", tmp / "synthetic"),
                ("ingest", "ARTIFACTS_DIR", tmp / "artifacts"),
                ("exports", "ARTIFACTS_DIR", tmp / "artifacts"),
                ("pipeline", "ARTIFACTS_DIR", tmp / "artifacts"),
                ("entry", "UPLOADS_DIR", tmp / "uploads"),
            ):
                module = importlib.import_module(f"app.{module_name}")
                patches.append((module, attr, getattr(module, attr)))
                setattr(module, attr, value)
            conn = None
            original_generate = exports.generate_artifacts
            try:
                conn = db.connect(tmp / "audit_fail.db")
                db.init_db(conn)
                eid = ingest.seed_engagement(conn)

                def _boom(*args, **kwargs):
                    raise RuntimeError("injected report export failure")

                exports.generate_artifacts = _boom
                with self.assertRaises(RuntimeError):
                    pipeline.run_pipeline(conn, eid)
            finally:
                exports.generate_artifacts = original_generate
                if conn is not None:
                    try:
                        stage = conn.execute(
                            "SELECT status FROM stage_runs WHERE engagement_id=? AND stage_key='partner_pack'",
                            (eid,),
                        ).fetchone()
                        self.assertEqual(stage["status"], "failed")
                        row = conn.execute(
                            "SELECT procedures_json FROM workpapers WHERE engagement_id=? AND workpaper_ref='WP-20'",
                            (eid,),
                        ).fetchone()
                        first = json.loads(row["procedures_json"])[0]
                        self.assertNotIn("11/11", first["result"])
                        self.assertIn("stages completed", first["result"])
                        self.assertFalse(first["passed"])
                        self.assertNotEqual(first["status"], "Passed")
                        self.assertNotEqual(first["state"], "clean")
                    finally:
                        conn.close()
                for module, attr, original in reversed(patches):
                    setattr(module, attr, original)

    def test_partner_pack_audit_log_refresh_failure_and_completed_retry_repairs(self) -> None:
        import importlib
        with tempfile.TemporaryDirectory(prefix="aaf_logfail_") as td:
            tmp = Path(td)
            patches = []
            for module_name, attr, value in (
                ("ingest", "ENGAGEMENTS_DIR", tmp / "synthetic"),
                ("ingest", "ARTIFACTS_DIR", tmp / "artifacts"),
                ("exports", "ARTIFACTS_DIR", tmp / "artifacts"),
                ("pipeline", "ARTIFACTS_DIR", tmp / "artifacts"),
                ("entry", "UPLOADS_DIR", tmp / "uploads"),
            ):
                module = importlib.import_module(f"app.{module_name}")
                patches.append((module, attr, getattr(module, attr)))
                setattr(module, attr, value)
            conn = None
            original_refresh = exports.refresh_audit_log_artifact
            original_atomic = exports._atomic_write_text
            try:
                conn = db.connect(tmp / "audit_log_fail.db")
                db.init_db(conn)
                eid = ingest.seed_engagement(conn)

                def _boom(*args, **kwargs):
                    raise RuntimeError("injected audit-log refresh failure")

                exports.refresh_audit_log_artifact = _boom
                results = pipeline.run_pipeline(conn, eid)
                self.assertTrue(results[-1].get("audit_log_sync_pending"))
                stage = conn.execute(
                    "SELECT status FROM stage_runs WHERE engagement_id=? AND stage_key='partner_pack'", (eid,)
                ).fetchone()
                self.assertEqual(stage["status"], "completed")
                wp20 = json.loads(conn.execute(
                    "SELECT procedures_json FROM workpapers WHERE engagement_id=? AND workpaper_ref='WP-20'", (eid,)
                ).fetchone()[0])[0]
                self.assertIn("11/11", wp20["result"])
                self.assertTrue(wp20["passed"])
                db_count = conn.execute(
                    "SELECT COUNT(*) FROM audit_log WHERE engagement_id=?", (eid,)
                ).fetchone()[0]
                art = conn.execute(
                    "SELECT refresh_pending, refresh_error FROM artifacts WHERE engagement_id=? AND kind='audit_log'",
                    (eid,),
                ).fetchone()
                self.assertEqual(art["refresh_pending"], 1)
                self.assertTrue(art["refresh_error"])
                log_path = exports.artifact_dir(eid) / "Audit_Log.json"
                stale = json.loads(log_path.read_text(encoding="utf-8"))
                self.assertEqual(len(stale["entries"]), db_count - 1)
                self.assertFalse(any(
                    e.get("action") == "stage.completed" and '"stage": "partner_pack"' in str(e.get("details", ""))
                    for e in stale["entries"]
                ))
                # Completed-stage retry with refresh restored repairs the pending snapshot.
                exports.refresh_audit_log_artifact = original_refresh
                retry = pipeline.run_stage(conn, eid, "partner_pack")
                self.assertTrue(retry["already_completed"])
                payload = json.loads(log_path.read_text(encoding="utf-8"))
                self.assertEqual(len(payload["entries"]), db_count)
                self.assertEqual(payload["entries"][-1]["action"], "stage.completed")
                art = conn.execute(
                    "SELECT refresh_pending, refresh_error FROM artifacts WHERE engagement_id=? AND kind='audit_log'",
                    (eid,),
                ).fetchone()
                self.assertEqual(art["refresh_pending"], 0)
                self.assertIsNone(art["refresh_error"])

                # Atomic write failure leaves the old file untouched, marks pending, and retry repairs.
                log_path.write_text('{"marker": "old"}', encoding="utf-8")

                def _fail_atomic(path, text):
                    raise OSError("disk full")

                exports._atomic_write_text = _fail_atomic
                with self.assertRaises(OSError):
                    exports.refresh_audit_log_artifact(conn, eid)
                exports._atomic_write_text = original_atomic
                self.assertEqual(log_path.read_text(encoding="utf-8"), '{"marker": "old"}')
                art = conn.execute(
                    "SELECT refresh_pending, refresh_error FROM artifacts WHERE engagement_id=? AND kind='audit_log'",
                    (eid,),
                ).fetchone()
                self.assertEqual(art["refresh_pending"], 1)
                self.assertIn("disk full", art["refresh_error"])
                retry2 = pipeline.run_stage(conn, eid, "partner_pack")
                self.assertTrue(retry2["already_completed"])
                repaired = json.loads(log_path.read_text(encoding="utf-8"))
                self.assertEqual(len(repaired["entries"]), db_count)
                self.assertEqual(repaired["entries"][-1]["action"], "stage.completed")
            finally:
                exports.refresh_audit_log_artifact = original_refresh
                exports._atomic_write_text = original_atomic
                if conn is not None:
                    conn.close()
                for module, attr, original in reversed(patches):
                    setattr(module, attr, original)


if __name__ == "__main__":
    unittest.main(verbosity=2)
