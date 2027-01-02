# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Tests for system-generated seeds (synthetic data + sampling + real analytics settings)."""
from __future__ import annotations

import hashlib
import importlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("AAF_LOCAL_AI_OCR", "0")
os.environ["AAF_LOCAL_AI_LLM"] = "0"

from app import db, entry, exports, ingest, pipeline, real_analytics, reviewer, sampling_tools, seeds  # noqa: E402
from app import synthetic  # noqa: E402


class SystemSeedTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="aaf_sysseed_")
        p = Path(self.tmp.name)
        self._patches = []
        for mod_name, attr, value in (
            ("ingest", "ENGAGEMENTS_DIR", p / "engagements"),
            ("ingest", "ARTIFACTS_DIR", p / "artifacts"),
            ("exports", "ARTIFACTS_DIR", p / "artifacts"),
            ("pipeline", "ARTIFACTS_DIR", p / "artifacts"),
        ):
            mod = importlib.import_module(f"app.{mod_name}")
            self._patches.append((mod, attr, getattr(mod, attr)))
            setattr(mod, attr, value)
        self.conn = db.connect(p / "sysseed.db")
        db.init_db(self.conn)

    def tearDown(self) -> None:
        try:
            self.conn.close()
        finally:
            for mod, attr, value in reversed(self._patches):
                setattr(mod, attr, value)
            self.tmp.cleanup()

    def test_system_seed_generator_covers_full_mus_interval(self) -> None:
        values = [seeds.system_seed() for _ in range(40)]
        for v in values:
            self.assertIsInstance(v, int)
            self.assertGreaterEqual(v, 1)
            self.assertLessEqual(v, 100_000_000)
        self.assertGreater(len(set(values)), 30)
        # R = 1 maps to the smallest cent; R = 100,000,000 maps to the full interval J.
        one = [{"id": "A", "amount": 1000}]
        lo = sampling_tools.mus_select(one, 1, 1)
        mid = sampling_tools.mus_select(one, 1, 50_000_000)
        hi = sampling_tools.mus_select(one, 1, 100_000_000)
        self.assertEqual(lo["first_monetary_unit"], 0.01)
        self.assertEqual(mid["first_monetary_unit"], 500.0)
        self.assertEqual(hi["first_monetary_unit"], 1000.0)
        for bad in (0, 100_000_001, -5):
            with self.assertRaises(ValueError):
                sampling_tools.mus_select(one, 1, bad)

    def test_system_seed_maximum_is_accepted_by_synthetic_and_reset(self) -> None:
        # Regression: system_seed() range includes 100,000,000; synthetic generation must accept it too.
        with mock.patch.object(seeds, "system_seed", return_value=100_000_000):
            eid = ingest.seed_engagement(self.conn)
            summary = json.loads(self.conn.execute(
                "SELECT summary_json FROM engagements WHERE id=?", (eid,)).fetchone()[0])
            self.assertEqual(summary["metadata"]["synthetic_seed"], 100_000_000)
            row = self.conn.execute(
                "SELECT seed, random_seed FROM sampling_settings WHERE engagement_id=?", (eid,)).fetchone()
            self.assertEqual((int(row["seed"]), int(row["random_seed"])), (100_000_000, 100_000_000))
            # A reset that hits the maximum must delete + regenerate successfully (not leave an empty state).
            self.assertEqual(ingest.reset_engagement(self.conn, eid), eid)
            count = self.conn.execute("SELECT COUNT(*) FROM documents WHERE engagement_id=?", (eid,)).fetchone()[0]
            self.assertEqual(count, 48)
            summary2 = json.loads(self.conn.execute(
                "SELECT summary_json FROM engagements WHERE id=?", (eid,)).fetchone()[0])
            self.assertEqual(summary2["metadata"]["synthetic_seed"], 100_000_000)
        direct = Path(self.tmp.name) / "max_seed_direct"
        meta = synthetic.generate_synthetic(direct, seed=100_000_000)
        self.assertEqual(meta["metadata"]["synthetic_seed"], 100_000_000)

    def test_mus_select_includes_exact_monetary_unit_boundaries(self) -> None:
        # R = 100,000,000 -> U1 = J = 50. At cumulative 50, item B (units 11-50) owns the 50th unit;
        # at cumulative 100, item D (units 81-100) owns the 100th unit. Both boundaries must select.
        items = [{"id": "A", "amount": 10}, {"id": "B", "amount": 40},
                 {"id": "C", "amount": 30}, {"id": "D", "amount": 20}]
        res = sampling_tools.mus_select(items, 2, 100_000_000)
        self.assertEqual(res["interval"], 50.0)
        self.assertEqual(res["first_monetary_unit"], 50.0)
        self.assertEqual([x["id"] for x in res["sampled_stratum"]], ["B", "D"])
        self.assertEqual((res["sampled_count"], res["selected_count"]), (2, 2))
        # First-interval boundary with a 100% certainty item (C = 100 >= J = 50).
        res1 = sampling_tools.mus_select(
            [{"id": "A", "amount": 10}, {"id": "B", "amount": 40}, {"id": "C", "amount": 100}], 3, 100_000_000)
        self.assertEqual(res1["first_monetary_unit"], 50.0)
        self.assertEqual([x["id"] for x in res1["sampled_stratum"]], ["B"])
        self.assertEqual([x["id"] for x in res1["certainty_stratum"]], ["C"])
        # Just below the boundary: subtotal 49 < 50 does not hit B; C is selected at 80, and D at 100.
        res2 = sampling_tools.mus_select(
            [{"id": "A", "amount": 10}, {"id": "B", "amount": 39},
             {"id": "C", "amount": 31}, {"id": "D", "amount": 20}], 2, 100_000_000)
        self.assertEqual([x["id"] for x in res2["sampled_stratum"]], ["C", "D"])

    def test_synthetic_and_sampling_seeds_are_persisted_recorded_and_rotate_on_reset(self) -> None:
        eid = ingest.seed_engagement(self.conn)
        summary = json.loads(self.conn.execute(
            "SELECT summary_json FROM engagements WHERE id=?", (eid,)).fetchone()[0])
        syn_seed = int(summary["metadata"]["synthetic_seed"])
        self.assertGreaterEqual(syn_seed, 1)
        self.assertLessEqual(syn_seed, 100_000_000)
        row = self.conn.execute("SELECT seed, random_seed FROM sampling_settings WHERE engagement_id=?", (eid,)).fetchone()
        self.assertIsNotNone(row)
        mus_seed, rnd_seed = int(row["seed"]), int(row["random_seed"])
        for s in (mus_seed, rnd_seed):
            self.assertGreaterEqual(s, 1)
            self.assertLessEqual(s, 100_000_000)
        log_row = self.conn.execute(
            "SELECT details FROM audit_log WHERE engagement_id=? AND action='engagement.seeded'", (eid,)
        ).fetchone()
        details = json.loads(log_row["details"])
        self.assertEqual((details["synthetic_seed"], details["sampling_seed"], details["random_sampling_seed"]),
                         (syn_seed, mus_seed, rnd_seed))
        self.assertIn("system-generated", details["seed_source"].lower())

        # MUS and random-selection seeds are persisted separately; repeated reads are stable.
        r1 = sampling_tools.build_sampling_report(self.conn, eid)
        r2 = sampling_tools.build_sampling_report(self.conn, eid)
        self.assertEqual(r1["mus"]["seed"], mus_seed)
        self.assertEqual(r2["mus"]["seed"], mus_seed)
        self.assertEqual(r1["random_selection"]["seed"], rnd_seed)
        self.assertEqual(r1["settings"]["mus_seed"], mus_seed)
        self.assertEqual(r1["settings"]["random_selection_seed"], rnd_seed)
        self.assertIn("system-generated", r1["settings"]["seed_source"])
        # Reproducible after the fact when the saved MUS seed is replayed through mus_select.
        pop = []
        for r in self.conn.execute(
            "SELECT data_json FROM dataset_rows WHERE engagement_id=? AND dataset='manual_journals' ORDER BY row_no",
            (eid,),
        ).fetchall():
            d = json.loads(r["data_json"])
            if d.get("amount") is not None:
                pop.append({"id": d.get("manual_id") or d.get("entry_no") or "", "amount": d["amount"]})
        replay = sampling_tools.mus_select(pop, 20, mus_seed)
        self.assertEqual(replay["first_monetary_unit"], r1["mus"]["first_monetary_unit"])
        self.assertEqual([x["id"] for x in replay["sampled_stratum"]],
                         [x["id"] for x in r1["mus"]["sampled_stratum"]])

        # Reset generates fresh synthetic + MUS/random seeds and replaces the persisted sampling row.
        ingest.reset_engagement(self.conn, eid)
        summary2 = json.loads(self.conn.execute(
            "SELECT summary_json FROM engagements WHERE id=?", (eid,)).fetchone()[0])
        syn_seed2 = int(summary2["metadata"]["synthetic_seed"])
        row2 = self.conn.execute("SELECT seed, random_seed FROM sampling_settings WHERE engagement_id=?", (eid,)).fetchone()
        mus_seed2, rnd_seed2 = int(row2["seed"]), int(row2["random_seed"])
        for a, b in ((syn_seed2, syn_seed), (mus_seed2, mus_seed), (rnd_seed2, rnd_seed)):
            self.assertNotEqual(a, b)

    def test_sampling_seed_is_created_lazily_for_legacy_engagement(self) -> None:
        eid = ingest.seed_engagement(self.conn)
        self.conn.execute("DELETE FROM sampling_settings WHERE engagement_id=?", (eid,))
        self.conn.commit()
        rep = sampling_tools.build_sampling_report(self.conn, eid)
        self.assertIsNotNone(rep)
        seed = int(rep["mus"]["seed"])
        rnd = int(rep["random_selection"]["seed"])
        for s in (seed, rnd):
            self.assertGreaterEqual(s, 1)
            self.assertLessEqual(s, 100_000_000)
        row = self.conn.execute("SELECT seed, random_seed FROM sampling_settings WHERE engagement_id=?", (eid,)).fetchone()
        self.assertEqual((int(row["seed"]), int(row["random_seed"])), (seed, rnd))

        # Legacy row with MUS seed but NULL random_seed gets a fresh persisted random seed.
        self.conn.execute("UPDATE sampling_settings SET random_seed=NULL WHERE engagement_id=?", (eid,))
        self.conn.commit()
        rep2 = sampling_tools.build_sampling_report(self.conn, eid)
        self.assertEqual(rep2["mus"]["seed"], seed)
        self.assertIsNotNone(rep2["random_selection"]["seed"])
        row2 = self.conn.execute("SELECT random_seed FROM sampling_settings WHERE engagement_id=?", (eid,)).fetchone()
        self.assertEqual(int(row2["random_seed"]), rep2["random_selection"]["seed"])

    def test_real_analytics_default_seed_is_auto_and_explicit_seed_is_validated(self) -> None:
        cfg = real_analytics._normalise_settings({})
        self.assertIsNone(cfg["seed"])
        self.assertEqual(cfg["settings_schema"], real_analytics.SETTINGS_SCHEMA_VERSION)
        self.assertIsNone(real_analytics._normalise_settings({"seed": ""})["seed"])
        self.assertIsNone(real_analytics._normalise_settings({"seed": "auto"})["seed"])
        self.assertEqual(real_analytics._normalise_settings({"seed": 12345678})["seed"], 12345678)
        self.assertEqual(real_analytics._normalise_settings({"seed": 100_000_000})["seed"], 100_000_000)
        for bad in (0, -1, 100_000_001, "abc"):
            with self.assertRaises(ValueError):
                real_analytics._normalise_settings({"seed": bad})

    def test_legacy_real_analytics_seed_20251231_migrates_to_auto(self) -> None:
        legacy = {"seed": 20251231, "sample_size": 25, "benchmark": "auto"}
        migrated, changed = real_analytics._migrate_stored_settings(legacy)
        self.assertTrue(changed)
        self.assertIsNone(migrated["seed"])
        self.assertEqual(migrated["settings_schema"], real_analytics.SETTINGS_SCHEMA_VERSION)
        self.assertEqual(migrated["sample_size"], 25)
        # Merging a new request (e.g. sample_size only) keeps seed auto rather than reviving the legacy default.
        merged = dict(migrated)
        merged.update({"sample_size": 30})
        cfg = real_analytics._normalise_settings(merged)
        self.assertIsNone(cfg["seed"])
        self.assertEqual(cfg["sample_size"], 30)
        # Explicit non-default legacy seed is preserved; schema-v2 values are not migrated again.
        kept, changed2 = real_analytics._migrate_stored_settings({"seed": 12345678})
        self.assertTrue(changed2)
        self.assertEqual(kept["seed"], 12345678)
        current, changed3 = real_analytics._migrate_stored_settings({"seed": 20251231, "settings_schema": 2})
        self.assertFalse(changed3)
        self.assertEqual(current["seed"], 20251231)

    def test_legacy_stored_real_analytics_settings_migrate_on_compute(self) -> None:
        entry.ensure_schema(self.conn)
        now = "2027-01-02T00:00:00Z"
        cur = self.conn.execute(
            "INSERT INTO entry_engagements(client_name, year_end, framework, currency, partner_name, industry,"
            " registration_no, data_mode, status, upload_count, total_bytes, validation_json, created_at, updated_at)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("Legacy Real Co", "2025-12-31", "IFRS Accounting Standards", "USD", "Partner", "", "", "real",
             "registered", 0, 0, "{}", now, now))
        eid = int(cur.lastrowid)
        self.conn.execute(
            "INSERT INTO entry_analytics_settings(engagement_id, settings_json, updated_at) VALUES(?,?,?)",
            (eid, json.dumps({"seed": 20251231, "sample_size": 20}), now))
        self.conn.commit()
        with mock.patch.object(seeds, "system_seed", return_value=42424242):
            res = real_analytics.compute_analytics(self.conn, eid, {"sample_size": 25})
        self.assertEqual(res["settings"]["seed"], 42424242)
        self.assertEqual(res["settings"]["sample_size"], 25)
        self.assertEqual(res["settings"]["settings_schema"], real_analytics.SETTINGS_SCHEMA_VERSION)
        stored = json.loads(self.conn.execute(
            "SELECT settings_json FROM entry_analytics_settings WHERE engagement_id=?", (eid,)
        ).fetchone()["settings_json"])
        self.assertEqual(stored["seed"], 42424242)
        self.assertEqual(stored["settings_schema"], real_analytics.SETTINGS_SCHEMA_VERSION)
        res2 = real_analytics.compute_analytics(self.conn, eid, None)
        self.assertEqual(res2["settings"]["seed"], 42424242)

    def test_no_hardcoded_seed_in_runtime_modules(self) -> None:
        for pattern in ("app/*.py", "web/*.js", "web/*.html"):
            for path in ROOT.glob(pattern):
                text = path.read_text(encoding="utf-8")
                if path.name == "real_analytics.py":
                    # Legacy migration references the old default solely to detect and replace it.
                    stripped = text.replace('if str(cfg.get("seed")) == "20251231":', "")
                    self.assertNotIn("20251231", stripped, str(path.relative_to(ROOT)))
                else:
                    self.assertNotIn("20251231", text, str(path.relative_to(ROOT)))

    def test_engagements_have_isolated_synthetic_snapshots_and_detect_tampering(self) -> None:
        eid_a = ingest.seed_engagement(self.conn)
        pipeline.run_pipeline(self.conn, eid_a)
        docs_a = self.conn.execute(
            "SELECT filename, filepath, sha256 FROM documents WHERE engagement_id=? ORDER BY filename", (eid_a,)
        ).fetchall()
        self.assertEqual(len(docs_a), 48)
        dir_a = Path(docs_a[0]["filepath"]).parent.resolve()
        self.assertEqual(dir_a, ingest.engagement_synthetic_dir(eid_a).resolve())
        bytes_a = {r["filename"]: Path(r["filepath"]).read_bytes() for r in docs_a}

        eid_b = ingest.seed_engagement(self.conn)
        docs_b = self.conn.execute(
            "SELECT filename, filepath, sha256 FROM documents WHERE engagement_id=? ORDER BY filename", (eid_b,)
        ).fetchall()
        self.assertEqual(len(docs_b), 48)
        dir_b = Path(docs_b[0]["filepath"]).parent.resolve()
        self.assertEqual(dir_b, ingest.engagement_synthetic_dir(eid_b).resolve())
        self.assertNotEqual(dir_a, dir_b)
        for r in docs_a:
            self.assertEqual(Path(r["filepath"]).read_bytes(), bytes_a[r["filename"]],
                             f"A source file was overwritten by B: {r['filename']}")
        before = reviewer.run_independent_review(self.conn, eid_a)["evidence_verification"]
        self.assertTrue(before["all_ok"])
        self.assertEqual(before["verified"], 7)
        self.assertEqual(before["all_records"]["verified"], 135)

        # Tampering with A's source file is detected by re-hashing the file on disk.
        target = dir_a / "sales_invoices.csv"
        target.write_bytes(target.read_bytes() + b"\nTAMPERED\n")
        after = reviewer.run_independent_review(self.conn, eid_a)["evidence_verification"]
        self.assertFalse(after["all_ok"])
        self.assertLess(after["all_records"]["verified"], 135)
        self.assertTrue(any(
            any("source file hash does not match" in msg for msg in item["problems"])
            for item in after["all_records"]["problems"]
        ))
        # B's isolated snapshot remains valid after A is tampered with.
        rb = reviewer.run_independent_review(self.conn, eid_b)["evidence_verification"]
        self.assertTrue(rb["all_ok"])


if __name__ == "__main__":
    unittest.main()
