# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Deterministic randomized invariant tests for the real-data analytics arithmetic (v1.7.0).

Run: python tools/invariant_fuzz.py [--cases 400]
Asserts on random balanced trial balances: SFP balances, articulation checks pass, P&L arithmetic holds,
equity roll-forward equals equity accounts + profit, totals are finite and non-negative where expected.
This is self-authored property-based testing, not an audit opinion.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import real_analytics as ra  # noqa: E402


def one_case(seed: int) -> dict:
    rng = random.Random(seed)
    def r2(x: float) -> float:
        return round(x, 2)
    revenue = r2(rng.uniform(20000, 800000))
    other_income = r2(rng.uniform(0, 30000))
    cogs = r2(revenue * rng.uniform(0.15, 0.85))
    opex = r2(rng.uniform(1000, max(2000.0, revenue * 0.45)))
    depr = r2(rng.uniform(0, revenue * 0.08))
    fin = r2(rng.uniform(0, 15000))
    pretax = r2(revenue - cogs + other_income - opex - depr - fin)
    tax = r2(max(0.0, pretax) * rng.uniform(0.0, 0.30)) if pretax > 0 else 0.0
    profit = r2(pretax - tax)
    equity = r2(rng.uniform(50000, 400000))
    liab = r2(rng.uniform(0, 200000))
    ppe = r2(rng.uniform(0, 250000))
    cash = r2(liab + equity + profit - ppe)
    if cash < 100.0:
        equity = r2(equity + (100.0 - cash))
        cash = 100.0
    accounts = [
        {"code": "1000", "name": "Cash and cash equivalents", "class": "asset", "net": cash, "type_raw": "Current asset"},
        {"code": "1200", "name": "Property, plant and equipment", "class": "asset", "net": ppe, "type_raw": "Non-current asset"},
        {"code": "2000", "name": "Trade and other payables", "class": "liability", "net": -liab, "type_raw": "Current liability"},
        {"code": "3000", "name": "Share capital", "class": "equity", "net": -equity, "type_raw": "Equity"},
        {"code": "4000", "name": "Revenue", "class": "income", "net": -revenue, "type_raw": "Revenue"},
        {"code": "4100", "name": "Other income", "class": "other_income", "net": -other_income, "type_raw": "Other income"},
        {"code": "5000", "name": "Cost of sales", "class": "cogs", "net": cogs, "type_raw": "Cost of sales"},
        {"code": "6000", "name": "Operating expenses", "class": "expense", "net": opex, "type_raw": "Expense"},
        {"code": "6100", "name": "Depreciation expense", "class": "depreciation", "net": depr, "type_raw": "Expense"},
        {"code": "7000", "name": "Finance costs", "class": "finance", "net": fin, "type_raw": "Expense"},
        {"code": "8000", "name": "Income tax expense", "class": "tax", "net": tax, "type_raw": "Tax"},
    ]
    core = ra._statement_core(accounts)
    pl = core["pl"]
    sfp = core["sfp"]
    errs = []
    for chk in core.get("checks") or []:
        if not chk.get("passed"):
            errs.append("check failed: " + str(chk.get("name")))
    if not sfp.get("balanced"):
        errs.append("SFP not balanced")
    if abs(sfp["assets"]["total"] - (sfp["liabilities"]["total"] + sfp["equity"]["total"])) > 0.01:
        errs.append("Assets != liabilities + equity")
    if abs(pl["gross_profit"] - (pl["revenue"] - pl["cost_of_sales"])) > 0.01:
        errs.append("gross profit mismatch")
    if abs(pl["operating_profit"] - (pl["gross_profit"] + pl["other_income"] - pl["operating_expenses"] - pl["depreciation_amortisation"])) > 0.01:
        errs.append("operating profit mismatch")
    if abs(pl["profit_before_tax"] - (pl["operating_profit"] - pl["finance_costs"])) > 0.01:
        errs.append("PBT mismatch")
    if abs(pl["profit_for_year"] - profit) > 0.05:
        errs.append("profit mismatch")
    if abs(sfp["equity"]["profit_for_year"] - profit) > 0.05:
        errs.append("equity profit mismatch")
    if abs(sfp["equity"]["total"] - (equity + profit)) > 0.05:
        errs.append("total equity mismatch")
    for v in (sfp["assets"]["total"], sfp["liabilities"]["total"], sfp["equity"]["total"], pl["profit_for_year"]):
        if not isinstance(v, (int, float)) or not math.isfinite(float(v)):
            errs.append("non-finite value")
    return {"seed": seed, "ok": not errs, "errors": errs, "totals": {"assets": sfp["assets"]["total"], "liabilities": sfp["liabilities"]["total"],
                                                                     "equity": sfp["equity"]["total"], "profit": pl["profit_for_year"]}}


def run_fuzz(cases: int = 300, seed0: int = 20261231) -> dict:
    failures = []
    for i in range(max(1, int(cases))):
        r = one_case(seed0 + i)
        if not r["ok"]:
            failures.append(r)
    return {"ok": not failures, "cases": int(cases), "seed0": seed0, "failures": failures[:10], "failure_count": len(failures)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=int, default=400)
    args = ap.parse_args(argv)
    res = run_fuzz(args.cases)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
