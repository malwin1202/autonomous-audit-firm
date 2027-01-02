# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Pre-computed acceptance benchmark (v1.3.0): two scenario packs with hand-calculated expected answers.

Uploads each pack to a running local server (http://127.0.0.1:8765) through the same public API a user would
use, compares the computed analytics with the pre-computed expected values, and removes its own test data.

Run: python tools/acceptance_benchmark.py [--base http://127.0.0.1:8765] [--db data/audit_firm.db]

This harness is self-authored regression evidence, NOT an independent audit validation. Results are leads for
review, not an audit opinion; the system never signs.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import re
import shutil
import sqlite3
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCENARIO_A_EXPECTED = {
    "client": "Atlas Manufacturing Ltd",
    "revenue": 120000.0, "cost_of_sales": 50000.0, "gross_profit": 70000.0, "operating_expenses": 30000.0,
    "finance_costs": 5000.0, "profit_before_tax": 35000.0, "tax_expense": 5000.0, "profit_for_year": 30000.0,
    "total_assets": 170000.0, "total_liabilities": 60000.0, "total_equity": 110000.0,
    "materiality_overall": 1200.0, "materiality_performance": 900.0, "materiality_trivial": 60.0,
    "tax_rate_pct": 25.0, "expected_tax": 8750.0, "tax_difference": -3750.0,
    "ecl_allowance": 1100.0, "ecl_rule": "settings.ecl_model",
    "going_concern_flags": 0, "eps_basic": 0.6, "sbp_expense": 3000.0,
    "policies_provided": 7, "judgements_settings_items": 1,
    "inputs_auto_derived": 7, "inputs_missing": 0,
}

SCENARIO_B_EXPECTED = {
    "client": "Format Pack Trading Ltd",
    "cash_total": 100000.0, "bank_statements_compared": 2, "bank_statements_agreed": 2,
    "gl_description": "Manual accrual, December", "zip_child": "AR_Ageing_2025.csv",
    "ar_aging_total": 5000.0, "sup_candidate": "ar_aging",
}

SCENARIO_A_TB = (
    "account_code,account_name,account_type,debit,credit\n"
    "1000,Cash and bank,Asset,40000,0\n"
    "1100,Trade receivables,Asset,30000,0\n"
    "1200,Inventories,Asset,20000,0\n"
    "1500,\"Property, plant and equipment\",Asset,80000,0\n"
    "2000,Trade payables,Liability,0,20000\n"
    "2100,Borrowings,Liability,0,40000\n"
    "3000,Share capital,Equity,0,80000\n"
    "4000,Revenue,Revenue,0,120000\n"
    "5000,Cost of sales,Cost of sales,50000,0\n"
    "6000,Operating expenses,Expense,30000,0\n"
    "7000,Finance costs,Expense,5000,0\n"
    "8000,Income tax expense,Tax,5000,0\n"
    "Total,,,260000,260000\n"
).encode("utf-8")

SCENARIO_A_AR = ("Customer,Outstanding,Ageing_bucket,Stage\nAlpha Ltd,10000,current,1\nBeta Ltd,20000,91-180,2\n").encode("utf-8")

SCENARIO_A_NOTE = (
    "Atlas Manufacturing Ltd - notes for the year ended 31 December 2025\n"
    "Significant accounting policies\n"
    "Basis of preparation\n"
    "The financial statements are prepared on the going concern basis under the historical cost convention and comply with IFRS Accounting Standards.\n"
    "Revenue recognition\n"
    "Revenue is recognised when control of goods transfers to the customer, measured at the transaction price excluding sales taxes.\n"
    "Leases\n"
    "Leases are recognised as right-of-use assets and lease liabilities at the present value of lease payments using the incremental borrowing rate.\n"
    "Property, plant and equipment\n"
    "Property, plant and equipment are stated at cost less accumulated depreciation and impairment losses on a straight-line basis over useful lives.\n"
    "Inventories\n"
    "Inventories are measured at the lower of cost and net realisable value on a first-in, first-out basis.\n"
    "Financial instruments\n"
    "Financial assets are measured at amortised cost; expected credit losses are recognised under the IFRS 9 three-stage model.\n"
    "Income taxes\n"
    "Income tax expense comprises current and deferred tax; deferred tax is recognised on temporary differences at the enacted tax rate.\n\n"
    "Critical judgements and estimates\n"
    "Impairment of trade receivables\n"
    "Management estimates expected credit losses using a provision matrix based on historical loss experience and forward-looking adjustments.\n\n"
    "Tax and employee note\n"
    "The effective tax rate was 24.2% for the year. The statutory income tax rate was 25%.\n"
    "VAT rate of 15% applies to domestic sales.\n"
    "The expected credit loss model uses a probability of default (PD) of 5% and a loss given default (LGD) of 40% with a forward-looking adjustment of 10%. For stage 2 assets the lifetime probability of default is 10%.\n"
    "Management's 12-month cash flow forecast shows a cash forecast next 12 months of USD 90,000, a monthly burn forecast of USD 2,000, a covenant limit of USD 50,000 and a covenant actual of USD 45,000.\n"
    "The company has 50,000 ordinary shares in issue at 1 January 2025.\n"
    "Share-based payment expense of USD 3,000 was recognised for equity-settled awards; USD 1,000 of this expense remains unrecognised at year end.\n"
).encode("utf-8")

SCENARIO_B_TB = (
    "account_code,account_name,account_type,debit,credit\n"
    "1000,Cash and bank,Asset,100000,0\n3000,Share capital,Equity,0,70000\n"
    "4000,Revenue,Revenue,0,50000\n6000,Operating expenses,Expense,20000,0\nTotal,,,120000,120000\n"
).encode("utf-8")
SCENARIO_B_FW = (
    "Date        Description                 Amount       Balance\n"
    "2025-12-01  Opening receipt             120000.00     120000.00\n"
    "2025-12-15  Supplier payment             20000.00     100000.00\n"
).encode("utf-8")
SCENARIO_B_OFX = (
    "OFXHEADER:100\nDATA:OFXSGML\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKTRANLIST>"
    "<STMTTRN><TRNTYPE>CREDIT<DTPOSTED>20251201<TRNAMT>120000.00<FITID>TXN001<NAME>Customer receipts</STMTTRN>"
    "<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20251215<TRNAMT>-20000.00<FITID>TXN002<NAME>Supplier payment</STMTTRN>"
    "</BANKTRANLIST><LEDGERBAL><BALAMT>100000.00<DTASOF>20251231</LEDGERBAL></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>\n"
).encode("utf-8")
SCENARIO_B_TSV = (
    "date\tentry_no\taccount_code\taccount_name\tdescription\tdebit\tcredit\tposted_by\tposted_at\tsource\n"
    "2025-06-14\tJV-1003\t6000\tOperating expenses\t\"Manual accrual, December\"\t20000\t0\tSYSTEM\t2025-06-14 10:00:00\tManual Journal\n"
    "2025-06-14\tJV-1003\t2100\tAccruals\t\"Manual accrual, December\"\t0\t20000\tSYSTEM\t2025-06-14 10:00:00\tManual Journal\n"
).encode("utf-8")


class Bench:
    def __init__(self, base: str, db_path: Path):
        self.base = base.rstrip("/")
        self.db_path = db_path
        self.created: list[tuple[int, int]] = []
        self.drafts: list[int] = []

    def _http(self, method: str, path: str, data: bytes | None = None, headers: dict | None = None):
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                return json.loads(resp.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            raise RuntimeError(f"HTTP {exc.code} for {method} {path}: {body[:500]}") from exc

    def jreq(self, method: str, path: str, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        hdr = {"Content-Type": "application/json"} if body is not None else {}
        return self._http(method, path, data, hdr)

    def upload(self, draft_id: int, filename: str, data: bytes):
        hdr = {"X-Filename-B64": base64.b64encode(filename.encode("utf-8")).decode("ascii")}
        return self._http("POST", f"/api/entry/drafts/{draft_id}/files", data, hdr)

    def run_scenario(self, name: str, files: list[tuple[str, bytes]], commit: bool = True) -> dict:
        draft = self.jreq("POST", "/api/entry/drafts", {
            "client": {"client_name": name, "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                       "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Benchmark"},
            "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True},
            "data_mode": "real"})["draft"]
        self.drafts.append(draft["id"])
        for fn, data in files:
            self.upload(draft["id"], fn, data)
        if not commit:
            return {"draft_id": draft["id"]}
        eng = self.jreq("POST", f"/api/entry/drafts/{draft['id']}/commit", {"confirm": True})["engagement"]
        self.created.append((draft["id"], eng["id"]))
        return self.jreq("GET", f"/api/entry/engagements/{eng['id']}/analytics")["analytics"]

    def cleanup(self) -> dict:
        counts = {}
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            for draft_id, eng_id in self.created:
                rels = [r[0] for r in conn.execute("SELECT stored_rel FROM entry_uploads WHERE engagement_id=?", (eng_id,)).fetchall() if r[0]]
                for tbl in ("entry_analytics", "entry_candidate_dispositions", "entry_sampling_findings"):
                    conn.execute(f"DELETE FROM {tbl} WHERE engagement_id=?", (eng_id,))
                conn.execute("DELETE FROM entry_uploads WHERE engagement_id=?", (eng_id,))
                conn.execute("DELETE FROM entry_engagements WHERE id=?", (eng_id,))
                conn.execute("DELETE FROM entry_drafts WHERE id=?", (draft_id,))
                conn.commit()
                for rel in rels:
                    p = ROOT / "data" / "uploads" / rel
                    if p.exists() and p.is_file():
                        p.unlink()
                for folder in (ROOT / "data" / "uploads" / f"entry_{eng_id}", ROOT / "data" / "uploads" / "drafts" / str(draft_id)):
                    if folder.exists():
                        shutil.rmtree(folder, ignore_errors=True)
            done_draft_ids = {d for d, _ in self.created}
            for draft_id in self.drafts:
                if draft_id in done_draft_ids:
                    continue
                conn.execute("DELETE FROM entry_uploads WHERE draft_id=?", (draft_id,))
                conn.execute("DELETE FROM entry_drafts WHERE id=?", (draft_id,))
                conn.commit()
                folder = ROOT / "data" / "uploads" / "drafts" / str(draft_id)
                if folder.exists():
                    shutil.rmtree(folder, ignore_errors=True)
            for t in ("engagements", "entry_engagements", "entry_drafts", "entry_uploads"):
                counts[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        finally:
            conn.close()
        return counts


def evaluate_a(an: dict) -> dict[str, tuple[bool, object, object]]:
    pl = an["statements"]["pl"]
    sfp = an["statements"]["sfp"]
    mat = an["materiality"]
    tr = an["tax_reconciliation"]
    der = an["derived_inputs"]
    checks = {
        "revenue": (pl["revenue"] == 120000.0, pl["revenue"], 120000.0),
        "cost_of_sales": (pl["cost_of_sales"] == 50000.0, pl["cost_of_sales"], 50000.0),
        "gross_profit": (pl["gross_profit"] == 70000.0, pl["gross_profit"], 70000.0),
        "operating_expenses": (pl["operating_expenses"] == 30000.0, pl["operating_expenses"], 30000.0),
        "finance_costs": (pl["finance_costs"] == 5000.0, pl["finance_costs"], 5000.0),
        "profit_before_tax": (pl["profit_before_tax"] == 35000.0, pl["profit_before_tax"], 35000.0),
        "tax_expense": (pl["tax_expense"] == 5000.0, pl["tax_expense"], 5000.0),
        "profit_for_year": (pl["profit_for_year"] == 30000.0, pl["profit_for_year"], 30000.0),
        "total_assets": (sfp["assets"]["total"] == 170000.0, sfp["assets"]["total"], 170000.0),
        "total_liabilities": (sfp["liabilities"]["total"] == 60000.0, sfp["liabilities"]["total"], 60000.0),
        "total_equity": (sfp["equity"]["total"] == 110000.0, sfp["equity"]["total"], 110000.0),
        "materiality_overall": (mat["overall"] == 1200.0, mat["overall"], 1200.0),
        "materiality_performance": (mat["performance"] == 900.0, mat["performance"], 900.0),
        "materiality_trivial": (mat["trivial"] == 60.0, mat["trivial"], 60.0),
        "tax_rate_pct": ((tr.get("available"), tr.get("statutory_rate_pct")) == (True, 25.0), tr.get("statutory_rate_pct"), 25.0),
        "expected_tax": (tr.get("expected_tax") == 8750.0, tr.get("expected_tax"), 8750.0),
        "tax_difference": (tr.get("difference") == -3750.0, tr.get("difference"), -3750.0),
        "ecl_allowance": (an["ecl_indication"].get("required_allowance") == 1100.0, an["ecl_indication"].get("required_allowance"), 1100.0),
        "ecl_rule": (an["ecl_indication"].get("rates_source") == "settings.ecl_model", an["ecl_indication"].get("rates_source"), "settings.ecl_model"),
        "going_concern_flags": (an["going_concern_forecast"].get("flag_count") == 0, an["going_concern_forecast"].get("flag_count"), 0),
        "eps_basic": (an["eps"].get("basic_eps") == 0.6, an["eps"].get("basic_eps"), 0.6),
        "sbp_expense": (an["share_based_payments"].get("total_expense") == 3000.0, an["share_based_payments"].get("total_expense"), 3000.0),
        "policies_provided": (an["ifrs_disclosures"].get("policies_provided") == 7, an["ifrs_disclosures"].get("policies_provided"), 7),
        "judgements_settings_items": (an["judgements_estimates"].get("settings_items") == 1, an["judgements_estimates"].get("settings_items"), 1),
        "inputs_auto_derived": (an["input_requirements"]["counts"]["auto_derived"] == 7, an["input_requirements"]["counts"]["auto_derived"], 7),
        "inputs_missing": (an["input_requirements"]["counts"]["missing"] == 0, an["input_requirements"]["counts"]["missing"], 0),
        "tax_rate_source": (der["statutory_tax_rate"]["value"] == 25.0 and "statutory income tax rate was 25%" in str(der["statutory_tax_rate"]["source"]).lower(),
                            der["statutory_tax_rate"]["source"], "statutory 25% (not the effective 24.2% or VAT 15%)"),
    }
    return checks


def evaluate_b(an: dict) -> dict[str, tuple[bool, object, object]]:
    sup = an["supporting_datasets"]["datasets"]
    banks = [x for x in sup if x["dataset"] == "bank_statement"]
    ar = [x for x in sup if x["dataset"] == "ar_aging"]
    docs = {d["filename"]: d for d in an["documents"]}
    gl_desc = (an["gl"]["journals"][0]["description"] if an["gl"].get("journals") else None)
    return {
        "cash_total": (an["statements"]["sfp"]["assets"]["capital"] if False else
                       next((it["amount"] for key in ("current",) for it in (an["statements"]["sfp"]["assets"].get(key) or []) if it["caption"] == "Cash and cash equivalents"), None) == 100000.0,
                       next((it["amount"] for it in (an["statements"]["sfp"]["assets"].get("current") or []) if it["caption"] == "Cash and cash equivalents"), None), 100000.0),
        "bank_statements_compared": (len(banks) >= 2, len(banks), ">= 2"),
        "bank_statements_agreed": (len([x for x in banks if x["status"] == "Agrees"]) == len(banks) and len(banks) >= 2, [x["status"] for x in banks], "all Agrees"),
        "gl_description": (gl_desc == "Manual accrual, December", gl_desc, "Manual accrual, December"),
        "zip_child": ("AR_Ageing_2025.csv" in docs and docs["AR_Ageing_2025.csv"]["role"] == "structured",
                      sorted(k for k in docs if "AR_Ageing" in k), "AR_Ageing_2025.csv structured"),
        "ar_aging_total": (bool(ar) and ar[0]["computed_total"] == 5000.0, ar[0]["computed_total"] if ar else None, 5000.0),
        "sup_candidate": (any(c.get("rule") == "SUP" and "ar_aging" in str(c.get("title")) for c in an["candidates"]),
                          [c.get("title") for c in an["candidates"] if c.get("rule") == "SUP"], "ar_aging SUP candidate"),
    }


def _get_path(obj, path: str):
    """Resolve a dotted path with optional list indexes, e.g. 'statements.pl.revenue' or 'items[0].area'."""
    cur = obj
    for part in str(path).split("."):
        m = re.match(r"^([^\[]*)(?:\[(\d+)\])?$", part)
        if not m:
            return None
        key, idx = m.group(1), m.group(2)
        if key:
            if isinstance(cur, dict) and key in cur:
                cur = cur[key]
            else:
                return None
        if idx is not None:
            if isinstance(cur, list) and int(idx) < len(cur):
                cur = cur[int(idx)]
            else:
                return None
    return cur


def evaluate_pack_checks(an: dict, checks: list[dict]) -> dict[str, dict]:
    """Evaluate declarative expected-answer checks for an external pack (equals / approx / contains / truthy / exists / gte / lte)."""
    out: dict[str, dict] = {}
    for i, chk in enumerate(checks or []):
        path = str(chk.get("path") or "")
        actual = _get_path(an, path)
        ok = False
        expected = None
        if "equals" in chk:
            expected = chk["equals"]
            if isinstance(expected, (int, float)) and not isinstance(expected, bool) and isinstance(actual, (int, float)) and not isinstance(actual, bool):
                ok = abs(float(actual) - float(expected)) <= 1e-6
            else:
                ok = actual == expected
        elif "approx" in chk:
            expected = chk["approx"]
            tol = float(chk.get("tol", 0.01))
            ok = isinstance(actual, (int, float)) and not isinstance(actual, bool) and abs(float(actual) - float(expected)) <= tol
        elif "contains" in chk:
            expected = chk["contains"]
            if isinstance(actual, list):
                ok = any((expected in str(x)) if isinstance(x, str) else (x == expected) for x in actual)
            else:
                ok = actual is not None and str(expected) in str(actual)
        elif "truthy" in chk:
            expected = chk["truthy"]
            ok = bool(actual) is bool(expected)
        elif "exists" in chk:
            expected = chk["exists"]
            ok = (actual is not None and actual != "") is bool(expected)
        elif "gte" in chk:
            expected = chk["gte"]
            ok = isinstance(actual, (int, float)) and not isinstance(actual, bool) and float(actual) >= float(expected)
        elif "lte" in chk:
            expected = chk["lte"]
            ok = isinstance(actual, (int, float)) and not isinstance(actual, bool) and float(actual) <= float(expected)
        else:
            expected = "(no known operator: use equals/approx/contains/truthy/exists/gte/lte)"
        label = str(chk.get("name") or path or f"check_{i + 1}")
        out[f"{label}#{i + 1}"] = {"ok": bool(ok), "path": path, "actual": actual, "expected": expected}
    return out


def run_pack(bench: "Bench", pack_dir: Path) -> dict:
    """Run one external pack directory: pack.json + files (client metadata, acceptance, checks)."""
    pack_path = pack_dir / "pack.json"
    if not pack_path.exists():
        return {"ok": False, "error": f"pack.json not found in {pack_dir}"}
    pack = json.loads(pack_path.read_text(encoding="utf-8"))
    files: list[tuple[str, bytes]] = []
    for fn in pack.get("files") or []:
        fp = pack_dir / fn
        if not fp.exists():
            return {"ok": False, "error": f"pack file not found: {fp}"}
        files.append((fn, fp.read_bytes()))
    client = dict(pack.get("client") or {})
    if not client.get("client_name"):
        client["client_name"] = str(pack.get("name") or pack_dir.name)
    client.setdefault("year_end", "2025-12-31")
    client.setdefault("framework", "IFRS Accounting Standards")
    client.setdefault("currency", "USD")
    client.setdefault("partner_name", "Malwin T'ng Ming Wei")
    client.setdefault("industry", "External pack")
    acceptance = pack.get("acceptance") or {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True}
    draft = bench.jreq("POST", "/api/entry/drafts", {"client": client, "acceptance": acceptance, "data_mode": "real"})["draft"]
    bench.drafts.append(draft["id"])
    for fn, data in files:
        bench.upload(draft["id"], fn, data)
    eng = bench.jreq("POST", f"/api/entry/drafts/{draft['id']}/commit", {"confirm": True})["engagement"]
    bench.created.append((draft["id"], eng["id"]))
    an = bench.jreq("GET", f"/api/entry/engagements/{eng['id']}/analytics")["analytics"]
    checks = evaluate_pack_checks(an, pack.get("checks") or [])
    return {"ok": bool(checks) and all(v["ok"] for v in checks.values()), "name": pack.get("name") or pack_dir.name,
            "engine_version": an.get("engine_version"), "checks": checks}


def _zip_bytes(entries: list[tuple[str, bytes]]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries:
            zf.writestr(name, data)
    return buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Pre-computed acceptance benchmark (2 scenario packs)")
    ap.add_argument("--base", default="http://127.0.0.1:8765")
    ap.add_argument("--db", default=str(ROOT / "data" / "audit_firm.db"))
    ap.add_argument("--pack", action="append", default=[], help="external pack directory (repeatable; contains pack.json + data files)")
    args = ap.parse_args(argv)
    bench = Bench(args.base, Path(args.db))
    report: dict = {"kind": "acceptance_benchmark", "note": "Self-authored pre-computed regression harness - not an independent audit validation; not an audit opinion; never signed.", "scenarios": {}}
    overall = True
    try:
        for _pdir in args.pack:
            _pack_res = run_pack(bench, Path(_pdir))
            report["scenarios"]["pack_" + str(_pack_res.get("name") or Path(_pdir).name)] = _pack_res
            overall = overall and bool(_pack_res.get("ok"))
        an_a = bench.run_scenario("Atlas Manufacturing Ltd", [
            ("Atlas_TB_2025.csv", SCENARIO_A_TB),
            ("Atlas_AR_ageing_2025.csv", SCENARIO_A_AR),
            ("Atlas_Notes_2025.txt", SCENARIO_A_NOTE),
        ])
        checks_a = evaluate_a(an_a)
        ok_a = all(v[0] for v in checks_a.values())
        overall = overall and ok_a
        report["scenarios"]["A_atlas_manufacturing"] = {
            "ok": ok_a, "engine_version": an_a.get("engine_version"),
            "checks": {k: {"ok": bool(v[0]), "actual": v[1], "expected": v[2]} for k, v in checks_a.items()},
        }
        zip_b = _zip_bytes([("pack/AR_Ageing_2025.csv", b"Customer,Outstanding,Ageing_bucket\nAcme Ltd,3000.00,current\nBeta Co,2000.00,31-60\n"),
                            ("pack/Notes_readme.txt", b"Pack notes prose only.\n")])
        an_b = bench.run_scenario("Format Pack Trading Ltd", [
            ("FormatPack_TB_2025.csv", SCENARIO_B_TB),
            ("FormatPack_Bank_statement_fixed_2025.txt", SCENARIO_B_FW),
            ("FormatPack_Bank_statement_OFX_2025.ofx", SCENARIO_B_OFX),
            ("FormatPack_GL_2025.tsv", SCENARIO_B_TSV),
            ("FormatPack_Client_pack_2025.zip", zip_b),
        ])
        checks_b = evaluate_b(an_b)
        ok_b = all(v[0] for v in checks_b.values())
        overall = overall and ok_b
        report["scenarios"]["B_format_pack_trading"] = {
            "ok": ok_b, "engine_version": an_b.get("engine_version"),
            "checks": {k: {"ok": bool(v[0]), "actual": v[1], "expected": v[2]} for k, v in checks_b.items()},
        }
    finally:
        report["cleanup_counts"] = bench.cleanup()
    report["ok"] = bool(overall)
    report["cleanup_ok"] = report["cleanup_counts"].get("entry_engagements") == 0 and report["cleanup_counts"].get("entry_drafts") == 0
    report["ok"] = bool(all(v.get("ok") for v in report["scenarios"].values()) and report["cleanup_ok"])
    report["external_packs"] = list(args.pack)
    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
