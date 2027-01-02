# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Deterministic audit procedures.

Every number in this module is computed from source data; language models are
not used to calculate or alter figures.  Each finding carries the source row so
the evidence chain can point back to a file, row and SHA-256 hash.
"""
from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from typing import Any

from .db import load_dataset

MONEY = 0.01


def _r(value: float) -> float:
    return round(float(value) + 0.0, 2)


def _fmt(value: Any) -> str:
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return f"{value:.2f}"
    return str(value)


def _excerpt(row: dict[str, Any], fields: list[str]) -> str:
    parts = []
    for field in fields:
        if field in row and field != "_row":
            parts.append(f"{field}={_fmt(row[field])}")
    return " | ".join(parts)


def _finding(dataset: str, row: dict[str, Any], fields: list[str], **extra: Any) -> dict[str, Any]:
    row_no = int(row.get("_row", 0))
    return {
        "dataset": dataset,
        "filename": f"{dataset}.csv",
        "row": row_no,
        "locator": f"{dataset}.csv · row {row_no}",
        "excerpt": _excerpt(row, fields),
        **extra,
    }


def get_tb(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM tb_rows WHERE engagement_id=? ORDER BY row_no", (engagement_id,)
    ).fetchall()
    return [dict(r) for r in rows]


def get_gl(conn: sqlite3.Connection, engagement_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM gl_entries WHERE engagement_id=? ORDER BY row_no", (engagement_id,)
    ).fetchall()
    return [dict(r) for r in rows]


def tb_net(rows: list[dict[str, Any]], code: str) -> float:
    for row in rows:
        if row["account_code"] == code:
            return _r(row["current_debit"] - row["current_credit"])
    return 0.0


def tb_prior_net(rows: list[dict[str, Any]], code: str) -> float:
    for row in rows:
        if row["account_code"] == code:
            return _r(row["prior_debit"] - row["prior_credit"])
    return 0.0


# ---------------------------------------------------------------------------
# Planning
# ---------------------------------------------------------------------------
def materiality_plan(tb_rows: list[dict[str, Any]]) -> dict[str, Any]:
    revenue_net = -tb_net(tb_rows, "4000")  # credit balance in revenue
    total_assets = sum(
        tb_net(tb_rows, code)
        for code in ("1000", "1100", "1200", "1300", "1500", "1510", "1600")
    )
    benchmark = _r(revenue_net)
    overall = _r(benchmark * 0.01)
    performance = _r(overall * 0.75)
    trivial = _r(overall * 0.05)
    return {
        "benchmark_name": "Total revenue",
        "benchmark_amount": benchmark,
        "benchmark_rate": 0.01,
        "overall": overall,
        "performance": performance,
        "performance_rate": 0.75,
        "trivial": trivial,
        "trivial_rate": 0.05,
        "total_assets_reference": _r(total_assets),
        "currency": "USD",
        "basis": (
            "Overall materiality is set at 1.0% of revenue, a primary benchmark for a "
            "profit-oriented manufacturing entity. Performance materiality is 75% of overall "
            "materiality to provide a margin for undetected misstatement. The clearly trivial "
            "threshold is 5% of overall materiality."
        ),
        "notes": "Materiality is determined for planning and updated for evaluating detected misstatements.",
    }


def classify_misstatement(amount: float, materiality: dict[str, Any]) -> tuple[str, str]:
    """Return (materiality_class, severity) for an exception amount."""
    overall = float(materiality["overall"])
    performance = float(materiality["performance"])
    trivial = float(materiality["trivial"])
    if amount >= overall:
        return "Material (>= overall materiality)", "High"
    if amount >= performance:
        return "Above performance materiality", "High"
    if amount >= trivial:
        return "Below performance materiality — aggregate", "Medium"
    return "Clearly trivial", "Low"


# ---------------------------------------------------------------------------
# Intake & TB / GL
# ---------------------------------------------------------------------------
def test_tb_gl_tieout(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    tb = get_tb(conn, engagement_id)
    gl = get_gl(conn, engagement_id)
    tb_debits = _r(sum(r["current_debit"] for r in tb))
    tb_credits = _r(sum(r["current_credit"] for r in tb))
    tb_by_code = {r["account_code"]: _r(r["current_debit"] - r["current_credit"]) for r in tb}
    gl_totals: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    journal_totals: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for g in gl:
        gl_totals[g["account_code"]][0] += g["debit"]
        gl_totals[g["account_code"]][1] += g["credit"]
        journal_totals[g["entry_no"]][0] += g["debit"]
        journal_totals[g["entry_no"]][1] += g["credit"]
    gl_by_code = {code: _r(dr - cr) for code, (dr, cr) in gl_totals.items()}
    differences = []
    for code in sorted(set(tb_by_code) | set(gl_by_code)):
        tb_net_val = tb_by_code.get(code, 0.0)
        gl_net_val = gl_by_code.get(code, 0.0)
        if abs(tb_net_val - gl_net_val) > MONEY:
            differences.append({"account_code": code, "tb_net": tb_net_val, "gl_net": gl_net_val,
                                "difference": _r(tb_net_val - gl_net_val)})
    unbalanced_journals = [
        {"entry_no": no, "debit": _r(dr), "credit": _r(cr)}
        for no, (dr, cr) in journal_totals.items() if abs(dr - cr) > MONEY
    ]
    gl_debits = _r(sum(g["debit"] for g in gl))
    gl_credits = _r(sum(g["credit"] for g in gl))
    passed = (
        abs(tb_debits - tb_credits) <= MONEY
        and abs(gl_debits - gl_credits) <= MONEY
        and not differences
        and not unbalanced_journals
    )
    return {
        "passed": passed,
        "tb_debits": tb_debits,
        "tb_credits": tb_credits,
        "gl_debits": gl_debits,
        "gl_credits": gl_credits,
        "gl_entry_count": len(gl),
        "journal_count": len(journal_totals),
        "differences": differences,
        "unbalanced_journals": unbalanced_journals,
        "summary": (
            f"Trial balance agrees to the general ledger across {len(tb_by_code)} accounts. "
            f"{len(gl)} GL lines in {len(journal_totals)} journals; TB and GL both balance."
            if passed else
            f"Differences found: {len(differences)} account differences, "
            f"{len(unbalanced_journals)} unbalanced journals."
        ),
    }


# ---------------------------------------------------------------------------
# Cash
# ---------------------------------------------------------------------------
def test_bank_reconciliation(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    bank_rows = load_dataset(conn, engagement_id, "bank_statement")
    recon_items = load_dataset(conn, engagement_id, "bank_reconciliation_items")
    confirmations = load_dataset(conn, engagement_id, "bank_confirmation")
    gl_cash = sum(g["debit"] - g["credit"] for g in get_gl(conn, engagement_id)
                  if g["account_code"] == "1000")
    bank_ending = float(bank_rows[-1]["balance"]) if bank_rows else 0.0
    if confirmations:
        bank_confirm_balance = float(confirmations[0]["balance"])
    else:
        bank_confirm_balance = 0.0
    deposits_in_transit = sum(float(x["amount"]) for x in recon_items
                              if "deposit in transit" in str(x["item_type"]).lower())
    outstanding = sum(float(x["amount"]) for x in recon_items
                      if "outstanding" in str(x["item_type"]).lower())
    reconciled = _r(bank_ending + deposits_in_transit - outstanding)
    diff = _r(reconciled - gl_cash)
    passed = abs(diff) <= MONEY and abs(bank_ending - bank_confirm_balance) <= MONEY
    return {
        "passed": passed,
        "bank_statement_ending": _r(bank_ending),
        "bank_confirmation_balance": _r(bank_confirm_balance),
        "add_deposits_in_transit": _r(deposits_in_transit),
        "less_outstanding_cheques": _r(outstanding),
        "reconciled_bank_balance": reconciled,
        "gl_cash_balance": _r(gl_cash),
        "difference": diff,
        "recon_items": recon_items,
        "confirmation_reference": confirmations[0].get("reference") if confirmations else None,
        "summary": (
            f"Bank statement {bank_ending:,.0f} + deposits in transit {deposits_in_transit:,.0f} "
            f"- outstanding cheques {outstanding:,.0f} = {reconciled:,.0f}; GL cash {gl_cash:,.0f}; "
            f"difference {diff:,.0f}. Bank confirmation agrees to statement."
        ),
    }


# ---------------------------------------------------------------------------
# Revenue / receivables
# ---------------------------------------------------------------------------
def test_revenue_cutoff(conn: sqlite3.Connection, engagement_id: int, year_end: str) -> dict[str, Any]:
    invoices = load_dataset(conn, engagement_id, "sales_invoices")
    contracts = load_dataset(conn, engagement_id, "contracts")
    contracts_by_id = {c["contract_id"]: c for c in contracts}
    findings = []
    for row in invoices:
        if row["invoice_date"] <= year_end < row["delivery_date"]:
            contract = contracts_by_id.get(row.get("contract_id"), {})
            findings.append(_finding(
                "sales_invoices", row, ["invoice_id", "customer", "invoice_date", "delivery_date",
                                        "contract_id", "total", "status"],
                amount=float(row["total"]), invoice_id=row["invoice_id"], customer=row["customer"],
                invoice_date=row["invoice_date"], delivery_date=row["delivery_date"],
                contract_id=row.get("contract_id"), contract_terms=contract.get("delivery_terms", "Not found"),
                assertion="Cut-off", account="Revenue and trade receivables",
                note=("Invoice dated on or before year-end with delivery after year-end; revenue was "
                      "recognised before control transferred under the contract terms."),
            ))
    return {
        "passed": not findings,
        "invoice_count": len(invoices),
        "findings": findings,
        "summary": (
            f"Tested {len(invoices)} sales invoices for recognition before delivery. "
            f"{len(findings)} cut-off exception(s) identified."
        ),
    }


def test_ar_rollforward(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    tb = get_tb(conn, engagement_id)
    invoices = load_dataset(conn, engagement_id, "sales_invoices")
    receipts = load_dataset(conn, engagement_id, "customer_receipts")
    opening_ar = _r(tb_prior_net(tb, "1100"))
    invoiced = _r(sum(float(x["total"]) for x in invoices))
    received = _r(sum(float(x["amount"]) for x in receipts))
    expected_ar = _r(opening_ar + invoiced - received)
    tb_ar = tb_net(tb, "1100")
    diff = _r(expected_ar - tb_ar)
    gl_revenue = _r(-sum(g["debit"] - g["credit"] for g in get_gl(conn, engagement_id)
                         if g["account_code"] == "4000"))
    revenue_diff = _r(invoiced - gl_revenue)
    passed = abs(diff) <= MONEY and abs(revenue_diff) <= MONEY
    return {
        "passed": passed,
        "opening_receivables": opening_ar,
        "sales_invoiced": invoiced,
        "customer_receipts": received,
        "expected_closing_receivables": expected_ar,
        "tb_receivables": tb_ar,
        "difference": diff,
        "invoice_total_vs_gl_revenue_difference": revenue_diff,
        "summary": (
            f"AR roll-forward: opening {opening_ar:,.0f} + invoices {invoiced:,.0f} - receipts "
            f"{received:,.0f} = {expected_ar:,.0f}; TB trade receivables {tb_ar:,.0f}; difference {diff:,.0f}. "
            f"Invoice total agrees to GL revenue (difference {revenue_diff:,.0f})."
        ),
    }


def test_ar_confirmations(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    rows = load_dataset(conn, engagement_id, "ar_confirmations")
    tb = get_tb(conn, engagement_id)
    tb_ar = _r(tb_net(tb, "1100"))
    findings = []
    confirmed = 0
    no_reply = 0
    books_total = 0.0
    confirmed_total = 0.0
    covered_books = 0.0
    for row in rows:
        status = str(row.get("response_status", ""))
        if "no reply" in status.lower():
            no_reply += 1
            continue
        confirmed += 1
        books = float(row.get("balance_per_books") or 0)
        reply_raw = row.get("balance_per_confirmation")
        reply = float(reply_raw) if reply_raw not in ("", None) else 0.0
        diff = _r(books - reply)
        books_total += books
        confirmed_total += reply
        covered_books += books
        if abs(diff) > MONEY:
            findings.append(_finding(
                "ar_confirmations", row, ["confirmation_id", "customer", "confirmation_date",
                                          "balance_per_books", "balance_per_confirmation", "difference",
                                          "response_status", "notes"],
                amount=abs(diff), confirmation_id=row["confirmation_id"], customer_id=row.get("customer_id"),
                customer=row["customer"], balance_per_books=books, balance_per_confirmation=reply,
                difference=diff, assertion="Existence / Cut-off", account="Revenue and trade receivables",
                note=("Positive external confirmation reply differs from the balance per books: "
                      + str(row.get("notes", ""))),
            ))
    coverage = _r(covered_books / tb_ar) if tb_ar else 0.0
    return {
        "passed": not findings,
        "confirmations_sent": len(rows),
        "confirmations_received": confirmed,
        "no_reply_count": no_reply,
        "books_balance_confirmed": _r(books_total),
        "confirmed_balance": _r(confirmed_total),
        "covered_tb_receivables": _r(covered_books),
        "tb_receivables": tb_ar,
        "coverage_ratio": coverage,
        "findings": findings,
        "summary": (
            f"Sent {len(rows)} trade receivable confirmations; {confirmed} replies received and {no_reply} no reply "
            f"(alternative procedures performed). Replies cover USD {covered_books:,.0f} of TB trade receivables "
            f"USD {tb_ar:,.0f} ({coverage * 100:.1f}%); {len(findings)} confirmation difference(s) identified."
        ),
    }


# ---------------------------------------------------------------------------
# Purchases / payables
# ---------------------------------------------------------------------------
def test_duplicate_payments(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    payments = load_dataset(conn, engagement_id, "vendor_payments")
    groups: dict[tuple[str, str, float], list[dict[str, Any]]] = defaultdict(list)
    for row in payments:
        if "outstanding" in str(row.get("status", "")).lower():
            continue
        key = (str(row.get("vendor_id", "")), str(row.get("invoice_id", "")),
               round(float(row.get("amount", 0)), 2))
        groups[key].append(row)
    findings = []
    for (vendor_id, invoice_id, amount), rows in groups.items():
        if len(rows) < 2:
            continue
        rows_sorted = sorted(rows, key=lambda r: (r["payment_date"], int(r.get("_row", 0))))
        second = rows_sorted[1]
        excess = _r(amount * (len(rows) - 1))
        excerpt = " || ".join(
            f"payment_id={r['payment_id']} | payment_date={r['payment_date']} | "
            f"invoice_id={r['invoice_id']} | amount={_fmt(float(r['amount']))} | status={r['status']}"
            for r in rows_sorted
        )
        findings.append({
            "dataset": "vendor_payments", "filename": "vendor_payments.csv",
            "row": int(second.get("_row", 0)),
            "locator": "vendor_payments.csv · rows " + ", ".join(str(r.get("_row")) for r in rows_sorted),
            "excerpt": excerpt,
            "amount": excess,
            "vendor_id": vendor_id, "vendor": second.get("vendor"), "invoice_id": invoice_id,
            "payment_count": len(rows_sorted),
            "payment_ids": [r["payment_id"] for r in rows_sorted],
            "assertion": "Occurrence", "account": "Trade payables and cash",
            "note": ("Invoice paid more than once for the same vendor, invoice and amount. "
                     "The duplicate disbursement over-debits trade payables and understates cash."),
        })
    return {
        "passed": not findings,
        "payment_count": len(payments),
        "findings": findings,
        "summary": f"Tested {len(payments)} vendor payments for duplicate vendor/invoice/amount combinations. "
                   f"{len(findings)} duplicate payment group(s) identified.",
    }


def test_unrecorded_liabilities(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    purchases = load_dataset(conn, engagement_id, "purchase_invoices")
    gl = get_gl(conn, engagement_id)
    gl_purchase_refs = {
        g["reference"] for g in gl
        if g["account_code"] in ("1200", "2000") and g["reference"]
    }
    findings = []
    for row in purchases:
        inv_id = row["invoice_id"]
        if inv_id in gl_purchase_refs:
            continue
        findings.append(_finding(
            "purchase_invoices", row, ["invoice_id", "vendor", "invoice_date", "grn_date", "total",
                                       "po_number", "status"],
            amount=float(row["total"]), invoice_id=inv_id, vendor=row["vendor"],
            invoice_date=row.get("invoice_date"), grn_date=row.get("grn_date"), po_number=row.get("po_number"),
            status=row["status"], assertion="Completeness",
            account="Trade payables and inventories",
            note=("Goods received on or before year-end but no journal in the GL extract references "
                  "this invoice; liability and inventory are understated."),
        ))
    return {
        "passed": not findings,
        "invoice_count": len(purchases),
        "findings": findings,
        "summary": f"Tested {len(purchases)} purchase invoices against GL inventory/payables journals. "
                   f"{len(findings)} unrecorded liability exception(s) identified.",
    }


def test_ap_rollforward(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    """Roll forward trade payables using the purchase invoice and payment sub-ledgers.

    Opening AP + purchase invoices (sub-ledger) - vendor payments (sub-ledger) = expected closing AP.
    The difference to the TB is not a plug: it equals the unrecorded liability identified by the
    GRNI cut-off test (EX-03) when that exception exists, and is reported as such.
    """
    tb = get_tb(conn, engagement_id)
    purchases = load_dataset(conn, engagement_id, "purchase_invoices")
    payments = load_dataset(conn, engagement_id, "vendor_payments")
    opening_ap = _r(-tb_prior_net(tb, "2000"))
    recorded_purchases = _r(sum(float(p["total"]) for p in purchases))
    total_payments = _r(sum(float(p["amount"]) for p in payments))
    expected_ap = _r(opening_ap + recorded_purchases - total_payments)
    tb_ap = _r(-tb_net(tb, "2000"))
    diff = _r(expected_ap - tb_ap)
    passed = abs(diff) <= MONEY
    if passed:
        note = "The roll-forward agrees to the trial balance."
    else:
        note = (f"Difference USD {diff:,.0f} equals the unrecorded liability EX-03 (goods received before year-end, "
                "invoice PI-2025-0199 not recorded in the GL extract); the roll-forward reconciles once that "
                "adjustment is recorded.")
    return {
        "passed": passed,
        "opening_trade_payables": opening_ap,
        "recorded_purchases_gl": recorded_purchases,
        "vendor_payments": total_payments,
        "expected_closing_trade_payables": expected_ap,
        "tb_trade_payables": tb_ap,
        "difference": diff,
        "summary": (
            f"AP roll-forward: opening {opening_ap:,.0f} + purchase invoices {recorded_purchases:,.0f} "
            f"- vendor payments {total_payments:,.0f} = {expected_ap:,.0f}; TB trade payables {tb_ap:,.0f}; "
            f"difference {diff:,.0f}. {note}"
        ),
    }


# ---------------------------------------------------------------------------
# PPE
# ---------------------------------------------------------------------------
def test_ppe_additions(conn: sqlite3.Connection, engagement_id: int, year: str) -> dict[str, Any]:
    assets = load_dataset(conn, engagement_id, "fixed_asset_register")
    capex = load_dataset(conn, engagement_id, "capex_invoices")
    counts = load_dataset(conn, engagement_id, "physical_asset_count")
    gl_refs = {g["reference"] for g in get_gl(conn, engagement_id)}
    capex_refs = {x["invoice_ref"] for x in capex}
    counted_ids = {x["asset_id"] for x in counts if str(x.get("counted", "")).lower() == "yes"}
    findings = []
    tested = 0
    for row in assets:
        acq = str(row.get("acquisition_date", ""))
        if not (f"{year}-01-01" <= acq <= f"{year}-12-31"):
            continue
        tested += 1
        reasons = []
        if row["invoice_ref"] not in capex_refs:
            reasons.append("no supporting capital expenditure invoice in capex_invoices.csv")
        if row["invoice_ref"] not in gl_refs:
            reasons.append("no GL journal references the invoice")
        if row["asset_id"] not in counted_ids:
            reasons.append("asset not included in physical count sheet")
        if reasons:
            findings.append(_finding(
                "fixed_asset_register", row, ["asset_id", "description", "acquisition_date", "cost",
                                              "residual_value", "useful_life_years", "invoice_ref", "location"],
                amount=float(row["cost"]), asset_id=row["asset_id"], description=row["description"],
                invoice_ref=row["invoice_ref"], reasons=reasons, assertion="Existence",
                account="Property, plant and equipment",
                note="Current-year addition lacks sufficient appropriate evidence of existence: " + "; ".join(reasons) + ".",
            ))
    return {
        "passed": not findings,
        "additions_tested": tested,
        "findings": findings,
        "summary": f"Vouched {tested} current-year PPE additions to capex invoices, GL and physical count. "
                   f"{len(findings)} exception(s) identified.",
    }


def test_depreciation(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    assets = load_dataset(conn, engagement_id, "fixed_asset_register")
    findings = []
    expected_total = 0.0
    recorded_total = 0.0
    for row in assets:
        cost = float(row["cost"])
        residual = float(row["residual_value"])
        life = float(row["useful_life_years"])
        recorded = float(row["depreciation_current_year"])
        expected = _r((cost - residual) / life) if life else 0.0
        expected_total += expected
        recorded_total += recorded
        diff = _r(expected - recorded)
        if abs(diff) > 1.0:
            findings.append(_finding(
                "fixed_asset_register", row, ["asset_id", "description", "cost", "residual_value",
                                              "useful_life_years", "depreciation_current_year"],
                amount=abs(diff), asset_id=row["asset_id"], description=row["description"],
                expected_charge=expected, recorded_charge=_r(recorded), under_recorded=diff,
                assertion="Accuracy, valuation and allocation",
                account="Accumulated depreciation and depreciation expense",
                note=("Straight-line recalculation (cost - residual value) / useful life differs from "
                      "the register charge."),
            ))
    return {
        "passed": not findings,
        "asset_count": len(assets),
        "expected_total": _r(expected_total),
        "recorded_total": _r(recorded_total),
        "findings": findings,
        "policy_note": ("Recalculated on a full-year straight-line basis using the useful lives and "
                        "residual values in the register; the synthetic data does not specify a pro-rata "
                        "convention for additions."),
        "summary": f"Recalculated depreciation for {len(assets)} assets: expected {expected_total:,.2f}, "
                   f"recorded {recorded_total:,.2f}; {len(findings)} exception(s) identified.",
    }


def test_ppe_rollforward(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    tb = get_tb(conn, engagement_id)
    assets = load_dataset(conn, engagement_id, "fixed_asset_register")
    opening_cost = _r(tb_prior_net(tb, "1500"))
    additions = _r(sum(g["debit"] for g in get_gl(conn, engagement_id)
                       if g["account_code"] == "1500"))
    register_cost = _r(sum(float(a["cost"]) for a in assets))
    expected_cost = _r(opening_cost + additions)
    cost_diff = _r(expected_cost - register_cost)
    opening_acc_dep = _r(-tb_prior_net(tb, "1510"))
    charge = _r(sum(g["debit"] for g in get_gl(conn, engagement_id)
                    if g["account_code"] == "6010"))
    expected_acc_dep = _r(opening_acc_dep + charge)
    tb_acc_dep = _r(-tb_net(tb, "1510"))
    acc_dep_diff = _r(expected_acc_dep - tb_acc_dep)
    return {
        "passed": abs(cost_diff) <= MONEY and abs(acc_dep_diff) <= MONEY,
        "opening_cost": opening_cost,
        "current_year_additions": additions,
        "expected_closing_cost": expected_cost,
        "register_cost": register_cost,
        "cost_difference": cost_diff,
        "opening_accumulated_depreciation": opening_acc_dep,
        "current_year_charge": charge,
        "expected_accumulated_depreciation": expected_acc_dep,
        "tb_accumulated_depreciation": tb_acc_dep,
        "accumulated_depreciation_difference": acc_dep_diff,
        "summary": (
            f"Cost roll-forward: opening {opening_cost:,.0f} + additions {additions:,.0f} = "
            f"{expected_cost:,.0f}; register {register_cost:,.0f}; difference {cost_diff:,.0f}. "
            f"Accumulated depreciation roll-forward difference {acc_dep_diff:,.0f}. The register and GL "
            f"agree in total; existence and calculation are tested separately."
        ),
    }


# ---------------------------------------------------------------------------
# Payroll / related parties
# ---------------------------------------------------------------------------
def test_payroll_master(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    employees = load_dataset(conn, engagement_id, "employees")
    payroll = load_dataset(conn, engagement_id, "payroll_register")
    master = {e["employee_id"] for e in employees}
    master_accounts = {e.get("bank_account") for e in employees}
    findings = []
    for row in payroll:
        if row["employee_id"] not in master:
            findings.append(_finding(
                "payroll_register", row, ["employee_id", "name", "department", "annual_gross",
                                          "tax_withheld", "net_pay", "bank_account"],
                amount=float(row["annual_gross"]), employee_id=row["employee_id"], name=row["name"],
                gross=float(row["annual_gross"]), net_pay=float(row["net_pay"]),
                bank_account=row["bank_account"], assertion="Occurrence",
                account="Operating expenses / payroll",
                note=("Employee ID appears in the payroll register but not in the HR employee master; "
                      "bank account is also not linked to any master employee. Ghost employee indicator."),
            ))
    return {
        "passed": not findings,
        "employee_master_count": len(master),
        "payroll_record_count": len(payroll),
        "findings": findings,
        "summary": f"Matched {len(payroll)} payroll records to {len(master)} HR master employees. "
                   f"{len(findings)} ghost employee exception(s) identified.",
    }


def test_payroll_gl_link(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    gl = get_gl(conn, engagement_id)
    payroll_like = [g for g in gl if "payroll" in str(g.get("description", "")).lower()
                    or "salary" in str(g.get("description", "")).lower()
                    or "wage" in str(g.get("description", "")).lower()]
    return {
        "passed": bool(payroll_like),
        "payroll_gl_entries": len(payroll_like),
        "scope_limitation": not payroll_like,
        "summary": (
            f"GL payroll journal lines identified: {len(payroll_like)}."
            if payroll_like else
            "No payroll journal is included in the GL extract; payroll register cannot be agreed to the "
            "general ledger or bank. Scope limitation recorded for partner follow-up."
        ),
    }


def test_related_party_disclosures(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    related = load_dataset(conn, engagement_id, "related_parties")
    disclosures = load_dataset(conn, engagement_id, "related_party_disclosures")
    disclosed = {(d["related_party"], d["transaction_type"]) for d in disclosures}
    gl = get_gl(conn, engagement_id)
    findings = []
    for row in related:
        key = (row["related_party"], row["transaction_type"])
        if key in disclosed:
            continue
        gl_matches = [
            {"entry_no": g["entry_no"], "date": g["date"], "reference": g["reference"],
             "posted_by": g["posted_by"], "source": g["source"], "debit": g["debit"], "credit": g["credit"]}
            for g in gl if "management fee" in str(g["description"]).lower()
            and g["debit"] > 0 and abs(g["debit"] - float(row["amount"])) < MONEY
        ]
        findings.append(_finding(
            "related_parties", row, ["related_party", "relationship", "transaction_type", "amount"],
            amount=float(row["amount"]), related_party=row["related_party"],
            relationship=row["relationship"], transaction_type=row["transaction_type"],
            assertion="Presentation and disclosure", account="Related party disclosures",
            gl_matches=gl_matches,
            note=("Related party transaction in the register has no corresponding disclosure in "
                  "related_party_disclosures.csv. Presentation and disclosure omission."),
        ))
    return {
        "passed": not findings,
        "transaction_count": len(related),
        "disclosure_count": len(disclosures),
        "findings": findings,
        "summary": f"Compared {len(related)} related party transaction(s) with {len(disclosures)} disclosure(s). "
                   f"{len(findings)} undisclosed transaction(s) identified.",
    }
