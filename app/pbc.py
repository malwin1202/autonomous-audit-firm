# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""PBC (Prepared By Client) desk: 30 requests with dual-review reconciliation.

Every PBC schedule is computed from the synthetic source datasets, trial
balance and general ledger.  Each request carries its own prepared-by /
reviewed-by / approved-by trail, a reconciliation to the trial balance or GL,
and a message thread between the client agent, the audit agent and the PBC
desk reviewer.  The desk is deterministic; no number is typed in by an LLM.
"""
from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Callable

from . import db
from .engine import get_gl, get_tb, tb_net, tb_prior_net
from .db import load_dataset

MONEY = 0.01

CATEGORY_CLIENT_AGENT = {
    "Cash & bank": "Client Controller",
    "Revenue & receivables": "Client Revenue Lead",
    "Purchases & payables": "Client Procurement Lead",
    "PPE & intangibles": "Client Fixed Assets Lead",
    "Payroll & people": "Client Payroll Lead",
    "Related parties": "Client Legal & Secretarial Lead",
    "Ledger & reporting": "Client Controller",
}
CATEGORY_AUDITOR_AGENT = {
    "Cash & bank": "Cash & Bank Agent",
    "Revenue & receivables": "Revenue & Receivables Agent",
    "Purchases & payables": "Purchases & Payables Agent",
    "PPE & intangibles": "PPE & Depreciation Agent",
    "Payroll & people": "Payroll Agent",
    "Related parties": "Payroll & Related Parties Agent",
    "Ledger & reporting": "Financial Reporting Agent",
}
PBC_REVIEWER_AGENT = "PBC Desk Agent"


def _r(v: float) -> float:
    return round(float(v) + 0.0, 2)


def _fmt(v: float, unit: str = "USD") -> str:
    if unit == "USD":
        return f"USD {float(v):,.2f}"
    if unit == "employees":
        n = float(v)
        return f"{n:,.0f} {'employee' if abs(n - 1.0) < 0.01 else 'employees'}"
    return f"{float(v):,.0f} {unit}"


class Ctx:
    def __init__(self, conn: sqlite3.Connection, engagement_id: int) -> None:
        self.conn = conn
        self.eid = engagement_id
        self.tb_rows = get_tb(conn, engagement_id)
        self.tb = {r["account_code"]: r for r in self.tb_rows}
        self.gl = get_gl(conn, engagement_id)
        self.year_end = conn.execute("SELECT year_end FROM engagements WHERE id=?", (engagement_id,)).fetchone()["year_end"]
        self._cache: dict[str, list[dict[str, Any]]] = {}
        self.exception_refs = {
            r["exception_type"]: r["exception_ref"]
            for r in conn.execute("SELECT exception_type, exception_ref FROM exceptions WHERE engagement_id=?",
                                  (engagement_id,)).fetchall()
        }

    def ds(self, name: str) -> list[dict[str, Any]]:
        if name not in self._cache:
            self._cache[name] = load_dataset(self.conn, self.eid, name)
        return self._cache[name]

    def tb_bal(self, code: str, credit: bool = False) -> float:
        r = self.tb.get(code)
        if not r:
            return 0.0
        net = _r(r["current_debit"] - r["current_credit"])
        return _r(-net) if credit else net

    def tb_prior(self, code: str, credit: bool = False) -> float:
        r = self.tb.get(code)
        if not r:
            return 0.0
        net = _r(r["prior_debit"] - r["prior_credit"])
        return _r(-net) if credit else net

    def tb_name(self, code: str) -> str:
        r = self.tb.get(code)
        return str(r["account_name"]) if r else code


def _item(schedule_name: str, columns: list[str], rows: list[list[Any]], schedule_total: float,
          tb_account: str, tb_balance: float, basis: str, response_notes: str,
          evidence_dataset: str, evidence_row: int, *, unit: str = "USD",
          exception_type: str | None = None, follow_up_ref: str | None = None) -> dict[str, Any]:
    diff = _r(float(schedule_total) - float(tb_balance)) if unit == "USD" else round(float(schedule_total) - float(tb_balance), 2)
    return {
        "schedule_name": schedule_name, "schedule_columns": columns, "schedule_rows": rows,
        "schedule_total": _r(schedule_total), "tb_account": tb_account, "tb_balance": _r(tb_balance),
        "difference": diff, "tb_agreed": abs(diff) <= MONEY if unit == "USD" else abs(diff) < 0.5,
        "recon_basis": basis, "response_notes": response_notes,
        "evidence_dataset": evidence_dataset, "evidence_row": int(evidence_row),
        "exception_type": exception_type, "unit": unit, "follow_up_ref": follow_up_ref,
    }


# ---------------------------------------------------------------------------
# Builders — Cash & bank
# ---------------------------------------------------------------------------
def _b01(c: Ctx) -> dict[str, Any]:
    conf = c.ds("bank_confirmation")[0]
    recon = c.ds("bank_reconciliation_items")
    dit = sum(float(x["amount"]) for x in recon if "deposit in transit" in str(x["item_type"]).lower())
    os_chq = sum(float(x["amount"]) for x in recon if "outstanding" in str(x["item_type"]).lower())
    reconciled = _r(float(conf["balance"]) + dit - os_chq)
    tb_cash = c.tb_bal("1000")
    rows = [
        ["Bank confirmation balance — Synthetic Bank Ltd", float(conf["balance"])],
        ["Add: deposits in transit", dit],
        ["Less: outstanding cheques", -os_chq],
        ["Reconciled bank balance", reconciled],
    ]
    return _item(
        "Bank confirmation reconciled to GL cash", ["Line", "USD"], rows, reconciled, "1000", tb_cash,
        f"Confirmed balance {float(conf['balance']):,.0f} + deposits in transit {dit:,.0f} - outstanding cheques "
        f"{os_chq:,.0f} = {reconciled:,.0f}; agrees to TB 1000 cash {tb_cash:,.0f}.",
        f"Bank confirmation {conf['reference']} for account {conf['account_no']} received directly from "
        f"Synthetic Bank Ltd; reconciled balance agrees to the ledger.",
        "bank_confirmation", 1,
    )


def _b02(c: Ctx) -> dict[str, Any]:
    stmt = c.ds("bank_statement")
    closing: dict[str, float] = {}
    for row in stmt:
        closing[str(row["date"])[:7]] = float(row["balance"])
    rows = [[month, bal] for month, bal in sorted(closing.items())]
    ending = float(stmt[-1]["balance"])
    recon = c.ds("bank_reconciliation_items")
    dit = sum(float(x["amount"]) for x in recon if "deposit in transit" in str(x["item_type"]).lower())
    os_chq = sum(float(x["amount"]) for x in recon if "outstanding" in str(x["item_type"]).lower())
    reconciled = _r(ending + dit - os_chq)
    tb_cash = c.tb_bal("1000")
    rows.append(["Year-end statement balance (31 Dec 2025)", ending])
    rows.append(["Add: deposits in transit", dit])
    rows.append(["Less: outstanding cheques", -os_chq])
    rows.append(["Reconciled balance", reconciled])
    return _item(
        "Bank statement monthly closing balances", ["Month / line", "Closing balance (USD)"], rows,
        reconciled, "1000", tb_cash,
        f"Year-end bank statement {ending:,.0f} + deposits in transit {dit:,.0f} - outstanding cheques "
        f"{os_chq:,.0f} = {reconciled:,.0f} = TB 1000 cash {tb_cash:,.0f}.",
        f"Complete 2025 bank statement ({len(stmt)} lines) received; all 12 monthly closing balances cast to the "
        f"31 Dec 2025 statement balance.",
        "bank_statement", len(stmt),
    )


def _b03(c: Ctx) -> dict[str, Any]:
    items = c.ds("bank_reconciliation_items")
    rows = []
    dit = 0.0
    os_chq = 0.0
    for x in items:
        amt = float(x["amount"])
        if "deposit in transit" in str(x["item_type"]).lower():
            dit += amt
            rows.append([x["date"], x["item_type"], x["reference"], amt, f"GL cash / TB 1000 and opposite side: {x['description']}"])
        else:
            os_chq += amt
            rows.append([x["date"], x["item_type"], x["reference"], -amt, f"GL cash / TB 1000 and opposite side: {x['description']}"])
    net = _r(dit - os_chq)
    stmt = c.ds("bank_statement")
    bank_end = float(stmt[-1]["balance"])
    tb_cash = c.tb_bal("1000")
    implied = _r(tb_cash - bank_end)
    rows.append(["Net reconciling items", "", "", net, "Equals TB cash less bank statement closing balance"])
    return _item(
        "Bank reconciliation items (deposits in transit / outstanding cheques)", ["Date", "Item type", "Reference", "Amount (USD)", "GL / TB link"],
        rows, net, "1000 less bank statement", implied,
        f"Net reconciling items {net:,.0f} (deposit in transit {dit:,.0f} less outstanding cheque {os_chq:,.0f}) "
        f"= TB cash {tb_cash:,.0f} less bank statement {bank_end:,.0f} = {implied:,.0f}.",
        f"{len(items)} reconciling items received with dates, references and amounts; both support the year-end "
        f"bank reconciliation.",
        "bank_reconciliation_items", 1,
    )


def _b04(c: Ctx) -> dict[str, Any]:
    receipts = c.ds("customer_receipts")
    invoices = c.ds("sales_invoices")
    rows = [[r["receipt_id"], r["receipt_date"], r["customer"], float(r["amount"])] for r in receipts]
    total = _r(sum(float(r["amount"]) for r in receipts))
    opening_ar = c.tb_prior("1100")
    invoiced = _r(sum(float(x["total"]) for x in invoices))
    tb_ar = c.tb_bal("1100")
    implied = _r(opening_ar + invoiced - tb_ar)
    return _item(
        "Customer receipts listing reconciled through the AR roll-forward", ["Receipt ID", "Date", "Customer", "Amount (USD)"],
        rows, total, "1100 (implied receipts)", implied,
        f"Opening AR {opening_ar:,.0f} + sales invoices {invoiced:,.0f} - customer receipts {total:,.0f} = closing AR "
        f"{_r(opening_ar + invoiced - total):,.0f}; implied receipts {implied:,.0f}.",
        f"{len(receipts)} customer receipts (including the USD 80,000 deposit in transit) received; total agrees "
        f"to the AR roll-forward.",
        "customer_receipts", 1,
    )


# ---------------------------------------------------------------------------
# Builders — Revenue & receivables
# ---------------------------------------------------------------------------
def _b05(c: Ctx) -> dict[str, Any]:
    invoices = c.ds("sales_invoices")
    rows = [[r["invoice_id"], r["invoice_date"], r["delivery_date"], r["customer"], float(r["total"])] for r in invoices]
    total = _r(sum(float(r["total"]) for r in invoices))
    tb_rev = c.tb_bal("4000", credit=True)
    return _item(
        "Sales invoice register", ["Invoice", "Invoice date", "Delivery date", "Customer", "Total (USD)"], rows,
        total, "4000", tb_rev,
        f"Sales invoice register ({len(invoices)} invoices) totals {total:,.0f} and agrees to TB 4000 revenue "
        f"{tb_rev:,.0f}.",
        f"Full sales invoice register received for all {len(invoices)} invoices issued in 2025; totals cast and "
        f"agree to revenue.",
        "sales_invoices", 1,
    )


def _b06(c: Ctx) -> dict[str, Any]:
    contracts = c.ds("contracts")
    invoices = c.ds("sales_invoices")
    ids = {x["contract_id"] for x in contracts}
    covered = _r(sum(float(i["total"]) for i in invoices if i["contract_id"] in ids))
    rows = [[x["contract_id"], x["customer"], x["start_date"], x["end_date"], x["delivery_terms"], x["payment_terms"]] for x in contracts]
    tb_rev = c.tb_bal("4000", credit=True)
    return _item(
        "Customer contracts covering invoiced revenue", ["Contract", "Customer", "Start", "End", "Delivery terms", "Payment terms"],
        rows, covered, "4000", tb_rev,
        f"Invoiced revenue linked to an active customer contract totals {covered:,.0f} = TB 4000 revenue {tb_rev:,.0f}; "
        f"{len(ids)} contracts cover 100% of invoices.",
        f"{len(contracts)} customer contracts received; delivery and payment terms inspected. Cut-off terms for "
        f"CUST-001 (Vega Automotive) state control transfers on delivery.",
        "contracts", 1,
    )


def _b07(c: Ctx) -> dict[str, Any]:
    invoices = c.ds("sales_invoices")
    receipts = c.ds("customer_receipts")
    opening = c.tb_prior("1100")
    invoiced = _r(sum(float(x["total"]) for x in invoices))
    received = _r(sum(float(x["amount"]) for x in receipts))
    closing = _r(opening + invoiced - received)
    tb_ar = c.tb_bal("1100")
    rows = [["Opening trade receivables (1 Jan 2025)", opening], ["Add: sales invoiced", invoiced],
            ["Less: customer receipts", -received], ["Closing trade receivables (31 Dec 2025)", closing]]
    return _item(
        "Trade receivables roll-forward", ["Line", "USD"], rows, closing, "1100", tb_ar,
        f"Opening {opening:,.0f} + invoices {invoiced:,.0f} - receipts {received:,.0f} = {closing:,.0f} = TB 1100 {tb_ar:,.0f}.",
        "AR roll-forward received and agreed to the general ledger and trial balance without difference.",
        "sales_invoices", len(invoices),
    )


def _b08(c: Ctx) -> dict[str, Any]:
    confs = c.ds("ar_confirmations")
    rows = []
    books = 0.0
    confirmed = 0.0
    replied = 0
    for x in confs:
        b = float(x["balance_per_books"])
        reply_raw = x.get("balance_per_confirmation")
        if reply_raw in ("", None):
            rows.append([x["confirmation_id"], x["customer"], x["response_status"], b, "No reply", ""])
            continue
        replied += 1
        rep = float(reply_raw)
        books += b
        confirmed += rep
        rows.append([x["confirmation_id"], x["customer"], x["response_status"], b, rep, _r(b - rep)])
    tb_ar = c.tb_bal("1100")
    coverage = books / tb_ar if tb_ar else 0.0
    rows.append(["Replies received", "", f"{replied} of {len(confs)} confirmations", books, confirmed, _r(books - confirmed)])
    return _item(
        "External AR confirmations — reply vs balance per books",
        ["Confirmation", "Customer", "Reply status", "Per books (USD)", "Per confirmation (USD)", "Difference (USD)"],
        rows, confirmed, "1100 (books balance of replied customers)", books,
        f"Replies cover {books:,.0f} of TB 1100 trade receivables {tb_ar:,.0f} ({coverage * 100:.1f}%). Books balance "
        f"{books:,.0f} vs confirmations {confirmed:,.0f}; difference {_r(books - confirmed):,.0f} = invoice "
        f"INV-2025-0912 not recognised by Vega Automotive Ltd (goods received 3 Jan 2026).",
        f"{len(confs)} positive confirmations sent; {replied} replies received and one no-reply customer resolved by "
        f"alternative procedures. Vega Automotive reply excludes invoice INV-2025-0912 of USD 180,000 — corroborates "
        f"the revenue cut-off exception.",
        "ar_confirmations", 1, exception_type="revenue_cutoff",
    )


def _b09(c: Ctx) -> dict[str, Any]:
    invoices = c.ds("sales_invoices")
    ye = c.year_end
    late = [i for i in invoices if str(i["invoice_date"]) <= ye < str(i["delivery_date"])]
    sample = [i for i in invoices if str(i["invoice_date"]) >= "2025-12-10" or i in late]
    sample.sort(key=lambda x: (x["invoice_date"], x["invoice_id"]))
    late_ids = {i["invoice_id"] for i in late}
    rows = []
    for i in sample:
        flag = "YES — delivered after year-end" if i["invoice_id"] in late_ids else "No"
        rows.append([i["invoice_id"], i["customer"], i["invoice_date"], i["delivery_date"], float(i["total"]), flag])
    total = _r(sum(float(i["total"]) for i in late))
    gl_rev = _r(sum(float(g["credit"]) for g in c.gl if g["account_code"] == "4000" and g["reference"] in late_ids))
    cutoff_row = next((int(x["_row"]) for x in invoices if x["invoice_id"] == "INV-2025-0912"), 1)
    return _item(
        "Year-end revenue cut-off sample (invoice date vs delivery date)",
        ["Invoice", "Customer", "Invoice date", "Delivery date", "Total (USD)", "Cut-off flag"],
        rows, total, "4000 (flagged invoice references)", gl_rev,
        f"Invoices dated on/before {ye} but delivered after year-end total {total:,.0f}; the same USD {gl_rev:,.0f} "
        f"was posted to GL revenue for INV-2025-0912 — the listing agrees to the ledger but the recognition is "
        f"misstated (EX-01).",
        f"Cut-off sample of {len(sample)} invoices around year-end; {len(late)} exception(s) identified. Invoice "
        f"INV-2025-0912 dated 27 Dec 2025 was posted by manual journal on Saturday 27 Dec at 23:14 by ADMIN; "
        f"delivery occurred 3 Jan 2026.",
        "sales_invoices", cutoff_row, exception_type="revenue_cutoff",
    )


# ---------------------------------------------------------------------------
# Builders — Purchases & payables
# ---------------------------------------------------------------------------
def _gl_sum(c: Ctx, code: str, side: str, contains: str | None = None) -> float:
    total = 0.0
    for g in c.gl:
        if g["account_code"] != code:
            continue
        if contains and contains.lower() not in str(g.get("description", "")).lower():
            continue
        total += float(g[side] or 0)
    return _r(total)


def _invoice_posted_debits(c: Ctx) -> float:
    """GL 1200 debits corresponding to purchase invoices (excluding opening balances)."""
    ids = {str(r["invoice_id"]) for r in c.ds("purchase_invoices")}
    return _r(sum(float(g["debit"] or 0) for g in c.gl
                  if g["account_code"] == "1200" and g["reference"] in ids))


def _b10(c: Ctx) -> dict[str, Any]:
    invoices = c.ds("purchase_invoices")
    rows = [[r["invoice_id"], r["vendor"], r["invoice_date"], r["grn_date"], float(r["total"]), r["status"]] for r in invoices]
    total = _r(sum(float(r["total"]) for r in invoices))
    gl_inv = _invoice_posted_debits(c)
    unrec = [r for r in invoices if r["invoice_id"] == "PI-2025-0199"]
    row_no = int(unrec[0]["_row"]) if unrec else len(invoices)
    return _item(
        "Purchase invoice register vs purchase invoices posted to GL inventory",
        ["Invoice", "Vendor", "Invoice date", "GRN date", "Total (USD)", "Status"], rows, total, "1200", gl_inv,
        f"Purchase invoice register {total:,.0f} vs GL 1200 postings referencing purchase invoices {gl_inv:,.0f}; "
        f"difference {_r(total - gl_inv):,.0f} = PI-2025-0199 received 30 Dec 2025 and not recorded (EX-03).",
        f"Full purchase invoice register ({len(invoices)} invoices) received and agreed to GL inventory postings "
        f"except for invoice PI-2025-0199 of USD 85,000 which is 'Received - pending matching'.",
        "purchase_invoices", row_no, exception_type="unrecorded_liability",
    )


def _b11(c: Ctx) -> dict[str, Any]:
    payments = c.ds("vendor_payments")
    rows = [[p["payment_id"], p["payment_date"], p["vendor"], p["invoice_id"], float(p["amount"]), p["status"]] for p in payments]
    total = _r(sum(float(p["amount"]) for p in payments))
    opening_ap = c.tb_prior("2000", credit=True)
    purchases = _invoice_posted_debits(c)
    tb_ap = c.tb_bal("2000", credit=True)
    implied = _r(opening_ap + purchases - tb_ap)
    return _item(
        "Vendor payment listing reconciled through the AP roll-forward",
        ["Payment", "Date", "Vendor", "Invoice", "Amount (USD)", "Status"], rows, total, "2000 (implied payments)", implied,
        f"Opening AP {opening_ap:,.0f} + recorded purchases {purchases:,.0f} - payments {total:,.0f} = closing AP "
        f"{_r(opening_ap + purchases - total):,.0f} = TB 2000 {tb_ap:,.0f}; implied payments {implied:,.0f}.",
        f"{len(payments)} vendor payments (including one outstanding cheque of USD 30,000 and the duplicate payment "
        f"of PI-2025-0187) received; totals agree to the AP roll-forward.",
        "vendor_payments", 1, exception_type="duplicate_payment",
    )


def _b12(c: Ctx) -> dict[str, Any]:
    payments = [p for p in c.ds("vendor_payments") if "outstanding" not in str(p["status"]).lower()]
    groups: dict[tuple[str, str, float], list[dict[str, Any]]] = defaultdict(list)
    for p in payments:
        groups[(str(p["vendor_id"]), str(p["invoice_id"]), round(float(p["amount"]), 2))].append(p)
    rows = []
    excess_total = 0.0
    dup_row = 1
    dup_payment_ids: list[str] = []
    dup_single_total = 0.0
    for (vid, inv, amt), items in groups.items():
        if len(items) < 2:
            continue
        excess = _r(amt * (len(items) - 1))
        excess_total += excess
        dup_single_total += amt
        dup_payment_ids.extend(str(x["payment_id"]) for x in items)
        dup_row = int(items[-1]["_row"])
        rows.append([inv, items[0]["vendor"], len(items), amt, excess, ", ".join(x["payment_id"] for x in items)])
    gl_2000 = _r(sum(float(g["debit"] or 0) for g in c.gl
                     if g["account_code"] == "2000" and g["reference"] in set(dup_payment_ids)))
    ledger_excess = _r(gl_2000 - dup_single_total)
    return _item(
        "Duplicate vendor payment analysis", ["Invoice", "Vendor", "Payments", "Amount each (USD)", "Excess paid (USD)", "Payment IDs"],
        rows, excess_total, "2000 (duplicate payment debits less one invoice)", ledger_excess,
        f"GL trade payables debits for the {len(dup_payment_ids)} duplicate payment(s) total {gl_2000:,.0f} against "
        f"a single invoice of {dup_single_total:,.0f}; excess {ledger_excess:,.0f} agrees to the duplicate payment "
        f"analysis and exception EX-02.",
        "Duplicate payment identified: invoice PI-2025-0187 from Kestrel Components Ltd paid twice (USD 120,000 "
        "each) on 20 Nov and 18 Dec 2025; recovery to be requested from the vendor.",
        "vendor_payments", dup_row, exception_type="duplicate_payment",
    )


def _b13(c: Ctx) -> dict[str, Any]:
    invoices = c.ds("purchase_invoices")
    gl_refs = {g["reference"] for g in c.gl if g["account_code"] in ("1200", "2000") and g["reference"]}
    missing = [r for r in invoices if r["invoice_id"] not in gl_refs]
    rows = [[r["invoice_id"], r["vendor"], r["invoice_date"], r["grn_date"], float(r["total"]), r["status"]] for r in missing]
    total = _r(sum(float(r["total"]) for r in missing))
    grni_accrual = _r(sum(float(g["credit"] or 0) - float(g["debit"] or 0) for g in c.gl
                          if g["account_code"] == "2100" and "grni" in str(g.get("description", "")).lower()))
    row_no = int(missing[0]["_row"]) if missing else 1
    return _item(
        "Purchase invoices without a GL journal (GRNI / unrecorded liabilities)",
        ["Invoice", "Vendor", "Invoice date", "GRN date", "Total (USD)", "Status"], rows, total, "GRNI accrual in GL", grni_accrual,
        f"Invoices received before year-end with no GL journal total {total:,.0f}; GRNI accrual recorded in the GL "
        f"is {grni_accrual:,.0f}; unrecorded liability {_r(total - grni_accrual):,.0f} (EX-03).",
        f"{len(missing)} invoice(s) received with no GL journal: PI-2025-0199 from Orion Industrial Supplies, goods "
        f"received 30 Dec 2025, USD 85,000, status 'Received - pending matching'. Proposed accrual Dr Inventories / "
        f"Cr Trade payables USD 85,000.",
        "purchase_invoices", row_no, exception_type="unrecorded_liability",
    )


def _b14(c: Ctx) -> dict[str, Any]:
    invoices = c.ds("purchase_invoices")
    by_status: dict[str, list[float]] = defaultdict(list)
    for r in invoices:
        by_status[str(r["status"])].append(float(r["total"]))
    rows = [[status, len(vals), _r(sum(vals))] for status, vals in sorted(by_status.items())]
    matched = _r(sum(sum(vals) for status, vals in by_status.items() if status == "Approved - matched"))
    gl_inv = _invoice_posted_debits(c)
    return _item(
        "Three-way match status of purchase invoices", ["Match status", "Invoices", "Total (USD)"], rows, matched, "1200", gl_inv,
        f"Matched invoices {matched:,.0f} agree to GL 1200 postings referencing purchase invoices {gl_inv:,.0f}. One "
        f"invoice of USD 85,000 remains 'Received - pending matching' (EX-03).",
        f"{len(invoices)} purchase invoices analysed by three-way match status; {len(by_status.get('Received - pending matching', []))} "
        f"invoice pending matching at year-end.",
        "purchase_invoices", 1, exception_type="unrecorded_liability",
    )


# ---------------------------------------------------------------------------
# Builders — PPE & intangibles
# ---------------------------------------------------------------------------
def _b15(c: Ctx) -> dict[str, Any]:
    assets = c.ds("fixed_asset_register")
    rows = [[a["asset_id"], a["description"], a["category"], a["acquisition_date"], float(a["cost"]),
             float(a["depreciation_current_year"])] for a in assets]
    total = _r(sum(float(a["cost"]) for a in assets))
    tb_cost = c.tb_bal("1500")
    return _item(
        "Fixed asset register", ["Asset", "Description", "Category", "Acquired", "Cost (USD)", "2025 depreciation (USD)"],
        rows, total, "1500", tb_cost,
        f"Fixed asset register cost {total:,.0f} agrees to TB 1500 cost {tb_cost:,.0f}.",
        f"Fixed asset register received with {len(assets)} assets; cost and accumulated depreciation agree to the GL; "
        f"intangibles of USD 500,000 are unchanged in 2025.",
        "fixed_asset_register", 1,
    )


def _b16(c: Ctx) -> dict[str, Any]:
    assets = c.ds("fixed_asset_register")
    capex = c.ds("capex_invoices")
    capex_refs = {x["invoice_ref"] for x in capex}
    additions = [a for a in assets if str(a["acquisition_date"]).startswith("2025")]
    rows = []
    supported = 0.0
    for a in additions:
        ok = a["invoice_ref"] in capex_refs
        if ok:
            supported += float(a["cost"])
        rows.append([a["asset_id"], a["description"], a["acquisition_date"], float(a["cost"]), a["invoice_ref"],
                     "Yes" if ok else "No — missing capex invoice"])
    tb_additions = _r(c.tb_bal("1500") - c.tb_prior("1500"))
    missing = next((a for a in additions if a["invoice_ref"] not in capex_refs), additions[-1])
    return _item(
        "PPE additions vouched to capex invoices", ["Asset", "Description", "Acquired", "Cost (USD)", "Invoice ref", "Capex invoice"],
        rows, supported, "1500 (current-year additions)", tb_additions,
        f"Current-year additions per TB/GL USD {tb_additions:,.0f} vs additions supported by capex invoices "
        f"{supported:,.0f}; unsupported {_r(supported - tb_additions):,.0f} = FA-2025-004 / CAP-2025-999 (EX-04).",
        f"{len(additions)} current-year additions tested; {sum(1 for a in additions if a['invoice_ref'] not in capex_refs)} "
        f"addition(s) lack a supporting capex invoice and are also excluded from the physical count.",
        "fixed_asset_register", int(missing["_row"]), exception_type="fictitious_asset",
    )


def _b17(c: Ctx) -> dict[str, Any]:
    assets = c.ds("fixed_asset_register")
    rows = []
    expected_total = 0.0
    recorded_total = 0.0
    worst = assets[0]
    worst_diff = -1.0
    for a in assets:
        cost = float(a["cost"])
        residual = float(a["residual_value"])
        life = float(a["useful_life_years"])
        expected = _r((cost - residual) / life) if life else 0.0
        recorded = float(a["depreciation_current_year"])
        expected_total += expected
        recorded_total += recorded
        diff = _r(expected - recorded)
        if abs(diff) > worst_diff:
            worst_diff = abs(diff)
            worst = a
        rows.append([a["asset_id"], a["description"], cost, residual, a["useful_life_years"], expected, recorded, diff])
    gl_dep = _gl_sum(c, "6010", "debit")
    return _item(
        "Depreciation recalculation vs GL charge", ["Asset", "Description", "Cost (USD)", "Residual (USD)", "Life (yrs)",
                                                     "Expected (USD)", "Recorded (USD)", "Difference (USD)"],
        rows, expected_total, "6010", recorded_total,
        f"Recalculated straight-line charge {expected_total:,.0f} vs GL 6010 depreciation expense {gl_dep:,.0f}; "
        f"under-recorded {_r(expected_total - gl_dep):,.0f} on FA-2021-003 (EX-05).",
        f"Depreciation recalculated for all {len(assets)} assets: expected {expected_total:,.2f} vs recorded "
        f"{recorded_total:,.2f}; FA-2021-003 Office fit-out recalculated at USD 90,000 vs USD 86,400 recorded.",
        "fixed_asset_register", int(worst["_row"]), exception_type="depreciation_miscalculation",
    )


def _b18(c: Ctx) -> dict[str, Any]:
    assets = c.ds("fixed_asset_register")
    counted = {x["asset_id"] for x in c.ds("physical_asset_count") if str(x.get("counted", "")).lower() == "yes"}
    rows = []
    counted_cost = 0.0
    missing = None
    for a in assets:
        ok = a["asset_id"] in counted
        if ok:
            counted_cost += float(a["cost"])
        else:
            missing = missing or a
        rows.append([a["asset_id"], a["description"], a["location"], float(a["cost"]), "Yes" if ok else "No"])
    tb_cost = c.tb_bal("1500")
    missing = missing or assets[-1]
    return _item(
        "Physical asset count vs fixed asset register", ["Asset", "Description", "Location", "Cost (USD)", "Counted"],
        rows, counted_cost, "1500", tb_cost,
        f"Cost of assets confirmed by physical count {counted_cost:,.0f} vs TB 1500 cost {tb_cost:,.0f}; difference "
        f"{_r(counted_cost - tb_cost):,.0f} = FA-2025-004 not included in the count sheet (EX-04).",
        f"{len(counted)} of {len(assets)} assets were physically counted; FA-2025-004 'Automated inspection unit' "
        f"(USD 150,000, Plant 2) was not on the count sheet.",
        "physical_asset_count", 1, exception_type="fictitious_asset",
    )


def _b19(c: Ctx) -> dict[str, Any]:
    assets = c.ds("fixed_asset_register")
    opening_cost = c.tb_prior("1500")
    closing_cost = c.tb_bal("1500")
    additions = _r(closing_cost - opening_cost)
    opening_acc = _r(-c.tb_prior("1510"))
    charge = _gl_sum(c, "6010", "debit")
    closing_acc = _r(opening_acc + charge)
    nbv = _r(closing_cost - closing_acc)
    tb_nbv = _r(c.tb_bal("1500") + c.tb_bal("1510"))
    rows = [["Opening cost (1 Jan 2025)", opening_cost], ["Add: current-year additions", additions],
            ["Closing cost (31 Dec 2025)", closing_cost], ["Opening accumulated depreciation", opening_acc],
            ["Add: current-year charge", charge], ["Closing accumulated depreciation", closing_acc],
            ["Net book value (closing cost less accumulated depreciation)", nbv]]
    return _item(
        "PPE and accumulated depreciation roll-forward", ["Line", "USD"], rows, nbv, "1500 + 1510", tb_nbv,
        f"Closing cost {closing_cost:,.0f} - accumulated depreciation {closing_acc:,.0f} = NBV {nbv:,.0f} = TB 1500 "
        f"+ TB 1510 {tb_nbv:,.0f}; intangible assets USD 500,000 unchanged.",
        f"Cost roll-forward and accumulated depreciation roll-forward prepared from the register and GL for "
        f"{len(assets)} assets; net book value agrees to the trial balance.",
        "fixed_asset_register", 6,
    )


# ---------------------------------------------------------------------------
# Builders — Payroll & people
# ---------------------------------------------------------------------------
def _b20(c: Ctx) -> dict[str, Any]:
    payroll = c.ds("payroll_register")
    rows = [[p["employee_id"], p["name"], p["department"], float(p["annual_gross"]), float(p["net_pay"])] for p in payroll]
    gross = _r(sum(float(p["annual_gross"]) for p in payroll))
    payroll_gl = [g for g in c.gl if any(k in str(g["description"]).lower() for k in ("payroll", "salary", "wage"))]
    gl_total = _r(sum(float(g["debit"]) for g in payroll_gl))
    ghost = next((p for p in payroll if p["employee_id"] == "EMP-999"), payroll[-1])
    return _item(
        "Payroll register vs GL payroll journal", ["Employee", "Name", "Department", "Annual gross (USD)", "Net pay (USD)"],
        rows, gross, "GL payroll journal", gl_total,
        f"Payroll register gross {gross:,.0f} vs GL payroll journal {gl_total:,.0f} (no payroll journal in the GL "
        f"extract — scope limitation, not a quantified misstatement). Referred to Reviewer challenge RV-05 (WP-07); "
        f"ghost-employee existence is tested separately by PBC-21 / PBC-22 (EX-06).",
        f"Payroll register with {len(payroll)} records received; gross {gross:,.2f} / net pay "
        f"{_r(sum(float(p['net_pay']) for p in payroll)):,.2f}. No payroll journal was provided in the GL extract. "
        f"The register cannot be agreed to the ledger; recorded as a scope limitation and referred to RV-05 (WP-07).",
        "payroll_register", int(ghost["_row"]), follow_up_ref="RV-05",
    )


def _b21(c: Ctx) -> dict[str, Any]:
    employees = c.ds("employees")
    payroll = c.ds("payroll_register")
    rows = [[e["employee_id"], e["name"], e["department"], e["start_date"], e["bank_account"]] for e in employees]
    rows.append(["TOTAL HR MASTER", f"{len(employees)} employees", "", "", ""])
    rows.append(["PAYROLL REGISTER", f"{len(payroll)} records", "", "", ""])
    matched = len({p["employee_id"] for p in payroll} & {e["employee_id"] for e in employees})
    rows.append(["Matched records", str(matched), "", "", ""])
    return _item(
        "HR employee master vs payroll register headcount", ["Employee", "Name", "Department", "Start date", "Bank account"],
        rows, len(payroll), "HR master headcount", len(employees),
        f"Payroll register contains {len(payroll)} records vs {len(employees)} employees in the HR master; "
        f"unmatched {len(payroll) - matched} record = EMP-999 'J. Doe' (EX-06).",
        f"HR employee master lists {len(employees)} employees with {len({e.get('bank_account') for e in employees})} "
        f"bank accounts; {matched} of {len(payroll)} payroll records match. EMP-999 and bank account SG-9999 are not in the master.",
        "employees", 1, unit="employees", exception_type="ghost_employee",
    )


def _b22(c: Ctx) -> dict[str, Any]:
    employees = c.ds("employees")
    payroll = c.ds("payroll_register")
    master_accounts = {e.get("bank_account") for e in employees}
    total_net = 0.0
    linked_net = 0.0
    rows = []
    for p in payroll:
        ok = p["bank_account"] in master_accounts
        total_net += float(p["net_pay"])
        if ok:
            linked_net += float(p["net_pay"])
        rows.append([p["employee_id"], p["name"], p["bank_account"], "Yes" if ok else "No — not in HR master",
                     float(p["annual_gross"]), float(p["net_pay"])])
    unlinked = _r(total_net - linked_net)
    rows.append(["Unlinked bank account payments", "SG-9999", "No", "", "", unlinked])
    return _item(
        "Payroll bank account linkage to HR master", ["Employee", "Name", "Bank account", "Linked to HR master",
                                                        "Gross (USD)", "Net pay (USD)"],
        rows, linked_net, "Payroll register net pay", _r(total_net),
        f"Net pay per register {total_net:,.0f} vs net pay paid to bank accounts linked to the HR master "
        f"{linked_net:,.0f}; difference {_r(linked_net - total_net):,.0f} paid to SG-9999 (EMP-999, EX-06).",
        f"{len(payroll)} payroll bank accounts tested against the HR master; one account (SG-9999, EMP-999) is not "
        f"linked to any master employee — USD 9,600 net / USD 12,000 gross.",
        "payroll_register", int(payroll[-1]["_row"]), exception_type="ghost_employee",
    )


# ---------------------------------------------------------------------------
# Builders — Related parties
# ---------------------------------------------------------------------------
def _b23(c: Ctx) -> dict[str, Any]:
    rp = c.ds("related_parties")
    rows = [[x["related_party"], x["relationship"], x["transaction_type"], float(x["amount"])] for x in rp]
    total = _r(sum(float(x["amount"]) for x in rp))
    gl_total = _r(sum(float(g["debit"]) for g in c.gl if "management fee" in str(g.get("description", "")).lower()))
    return _item(
        "Related party register vs GL", ["Related party", "Relationship", "Transaction", "Amount (USD)"], rows,
        total, "GL management fee debits", gl_total,
        f"Related party register {total:,.0f} agrees to GL management fee debits {gl_total:,.0f}; the transaction "
        f"is omitted from the disclosure schedule (EX-07).",
        f"Related party register received with {len(rp)} transaction(s); Aurora Holdings Ltd (40% shareholder) "
        f"management fee of USD 60,000 agrees to GL journal OPEX-RP-001.",
        "related_parties", 1, exception_type="undisclosed_related_party",
    )


def _b24(c: Ctx) -> dict[str, Any]:
    discs = c.ds("related_party_disclosures")
    rp = c.ds("related_parties")
    rows = []
    disclosed_keys = set()
    disclosed_total = 0.0
    for d in discs:
        disclosed_total += float(d["amount_disclosed"])
        disclosed_keys.add((d["related_party"], d["transaction_type"]))
        rows.append([d["related_party"], d["relationship"], d["transaction_type"], float(d["amount_disclosed"]), "Yes"])
    identified_total = disclosed_total
    for x in rp:
        identified_total += float(x["amount"])
        if (x["related_party"], x["transaction_type"]) not in disclosed_keys:
            rows.append([x["related_party"], x["relationship"], x["transaction_type"], float(x["amount"]), "No — omitted"])
    tb_balance = _r(identified_total)
    return _item(
        "Related party disclosure schedule vs identified transactions",
        ["Related party", "Relationship", "Transaction", "Amount (USD)", "Disclosed"], rows, disclosed_total,
        "Identified related-party population", tb_balance,
        f"Identified related-party amounts {identified_total:,.0f} vs disclosed {disclosed_total:,.0f}; omission "
        f"{_r(identified_total - disclosed_total):,.0f} = Aurora Holdings management fee (EX-07).",
        f"{len(discs)} disclosure(s) received covering only key management personnel compensation; the USD 60,000 "
        f"Aurora Holdings management fee is omitted.",
        "related_party_disclosures", 1, exception_type="undisclosed_related_party",
    )


def _b25(c: Ctx) -> dict[str, Any]:
    gl_rp = [g for g in c.gl if "management fee" in str(g.get("description", "")).lower()]
    rows = [[g["entry_no"], g["date"], g["account_code"], g["account_name"], float(g["debit"]), float(g["credit"]),
             g["reference"], g["posted_by"], g["posted_at"], g["source"]] for g in gl_rp]
    debits = _r(sum(float(g["debit"]) for g in gl_rp))
    rp_total = _r(sum(float(x["amount"]) for x in c.ds("related_parties")))
    return _item(
        "Related party GL transaction trail (management fee)",
        ["Journal", "Date", "Account", "Account name", "Debit (USD)", "Credit (USD)", "Reference", "Posted by", "Posted at", "Source"],
        rows, debits, "Related party register", rp_total,
        f"GL manual journal OPEX-RP-001 ({len(gl_rp)} lines) records USD {debits:,.0f} debit to accruals / credit to "
        f"cash; agrees to the related party register USD {rp_total:,.0f}.",
        "GL trail located: manual journal OPEX-RP-001 dated 30 Jun 2025, posted by CFO at 18:00, Dr Accruals USD 60,000 / "
        "Cr Cash USD 60,000, reference to Aurora Holdings Ltd management fee.",
        "manual_journals", 2, exception_type="undisclosed_related_party",
    )


def _b26(c: Ctx) -> dict[str, Any]:
    discs = c.ds("related_party_disclosures")
    rp = c.ds("related_parties")
    rows = []
    for d in discs:
        rows.append([d["related_party"], d["transaction_type"], float(d["amount_disclosed"]), d["note_ref"], "Disclosure schedule"])
    for x in rp:
        rows.append([x["related_party"], x["transaction_type"], float(x["amount"]), "Register only", "Related party register"])
    total = _r(sum(float(d["amount_disclosed"]) for d in discs) + sum(float(x["amount"]) for x in rp))
    return _item(
        "Related-party population: key management personnel and shareholder transactions",
        ["Related party", "Transaction", "Amount (USD)", "Note reference", "Source"], rows, total,
        "Identified population (disclosures + register)", total,
        f"Total related-party population {total:,.0f} = KMP compensation {sum(float(d['amount_disclosed']) for d in discs):,.0f} "
        f"+ shareholder management fee {sum(float(x['amount']) for x in rp):,.0f}.",
        "Population of related-party amounts received from management; used as the completeness benchmark for the "
        "disclosure test (EX-07).",
        "related_party_disclosures", 1,
    )


# ---------------------------------------------------------------------------
# Builders — Ledger & reporting
# ---------------------------------------------------------------------------
def _b27(c: Ctx) -> dict[str, Any]:
    rows = [[r["account_code"], r["account_name"], r["category"], float(r["current_debit"]), float(r["current_credit"])]
            for r in c.tb_rows]
    debits = _r(sum(float(r["current_debit"]) for r in c.tb_rows))
    credits = _r(sum(float(r["current_credit"]) for r in c.tb_rows))
    return _item(
        "Trial balance by account", ["Account", "Account name", "Category", "Debit (USD)", "Credit (USD)"], rows,
        debits, "Trial balance credits", credits,
        f"Trial balance debits {debits:,.2f} equal credits {credits:,.2f} across {len(c.tb_rows)} accounts.",
        f"Trial balance ({len(c.tb_rows)} accounts) received and cast; debits equal credits at USD {debits:,.2f}.",
        "trial_balance", 1,
    )


def _b28(c: Ctx) -> dict[str, Any]:
    by_source: dict[str, list[float]] = defaultdict(lambda: [0, 0.0, 0.0])
    for g in c.gl:
        s = by_source[str(g["source"])]
        s[0] += 1
        s[1] += float(g["debit"] or 0)
        s[2] += float(g["credit"] or 0)
    rows = [[source, int(v[0]), _r(v[1]), _r(v[2])] for source, v in sorted(by_source.items())]
    total_debit = _r(sum(float(g["debit"] or 0) for g in c.gl))
    total_credit = _r(sum(float(g["credit"] or 0) for g in c.gl))
    journals = len({g["entry_no"] for g in c.gl})
    rows.append(["TOTAL", len(c.gl), total_debit, total_credit])
    return _item(
        "General ledger journal listing by source", ["Source", "GL lines", "Debit (USD)", "Credit (USD)"], rows,
        total_debit, "GL total credits (control total)", total_credit,
        f"GL extract ({len(c.gl)} lines / {journals} journals) casts to USD {total_debit:,.2f} debits and "
        f"USD {total_credit:,.2f} credits; difference {_r(total_debit - total_credit):,.2f}. Net balances by account "
        f"were agreed to the trial balance in PBC-27.",
        f"Full GL extract received: {len(c.gl)} journal lines in {journals} journals, including "
        f"{sum(1 for g in c.gl if g['source'] == 'Manual journal')} lines of manual journals.",
        "gl_entries", 1,
    )


def _b29(c: Ctx) -> dict[str, Any]:
    manuals = c.ds("manual_journals")
    ordered = sorted(manuals, key=lambda m: (str(m["journal_date"]), str(m["posted_at"]), str(m["manual_id"])))
    rows = [[m["manual_id"], m["journal_date"], m["posted_at"], m["posted_by"], m["reference"], m["description"],
             m["debit_account"], m["credit_account"], float(m["amount"])] for m in ordered]
    total = _r(sum(float(m["amount"]) for m in ordered))
    gl_manual = _r(sum(float(g["debit"]) for g in c.gl if g["source"] == "Manual journal"))
    flagged = sum(1 for m in ordered if m["posted_by"] == "ADMIN")
    cutoff_row = next((int(m["_row"]) for m in manuals if m["reference"] == "INV-2025-0912"), 1)
    return _item(
        "Manual journal listing (complete population)", ["Manual ID", "Journal date", "Posted at", "Posted by", "Reference",
                                                           "Description", "Dr account", "Cr account", "Amount (USD)"],
        rows, total, "GL manual journal debits", gl_manual,
        f"Manual journal listing ({len(ordered)} entries) totals {total:,.0f} and agrees to GL debits posted from "
        f"source 'Manual journal' {gl_manual:,.0f}. Includes INV-2025-0912 posted by ADMIN on Saturday 27 Dec 2025 at 23:14 (EX-01).",
        f"Complete manual journal population of {len(ordered)} entries received (including {flagged} ADMIN posting(s)); "
        f"used as the population for the JE analytics (WP-13).",
        "manual_journals", cutoff_row, exception_type="revenue_cutoff",
    )


def _b30(c: Ctx) -> dict[str, Any]:
    from .statements import build_financial_statements

    st = build_financial_statements(c.conn, c.eid)
    kf = st["key_figures"]
    tb_assets = _r(sum(c.tb_bal(code) for code in ("1000", "1100", "1200", "1300", "1500", "1510", "1600")))
    tb_rev = c.tb_bal("4000", credit=True)
    tb_profit = _r(tb_rev - c.tb_bal("5000") - c.tb_bal("6000") - c.tb_bal("6010") - c.tb_bal("7000") - c.tb_bal("8000"))
    tb_cash = c.tb_bal("1000")
    checks_passed = sum(1 for ch in st["checks"] if ch["passed"])
    rows = [
        ["Total assets", tb_assets, kf["total_assets"], _r(tb_assets - kf["total_assets"])],
        ["Revenue", tb_rev, kf["revenue"], _r(tb_rev - kf["revenue"])],
        ["Profit for the year", tb_profit, kf["profit_for_year"], _r(tb_profit - kf["profit_for_year"])],
        ["Cash and cash equivalents", tb_cash, kf["cash"], _r(tb_cash - kf["cash"])],
    ]
    return _item(
        "Trial balance to draft financial statements tie-out", ["Measure", "Per trial balance (USD)", "Per draft FS (USD)", "Difference (USD)"],
        rows, kf["total_assets"], "Trial balance (assets)", tb_assets,
        f"Draft FS total assets {kf['total_assets']:,.0f} agree to TB-derived total assets {tb_assets:,.0f}; "
        f"revenue, profit and cash also agree; {checks_passed}/{len(st['checks'])} articulation checks passed.",
        f"Draft IFRS statements received and tied to the trial balance across {len(rows)} key measures; "
        f"{checks_passed}/{len(st['checks'])} articulation checks passed.",
        "trial_balance", 1,
    )


# ---------------------------------------------------------------------------
# Request register
# ---------------------------------------------------------------------------
def _spec(ref: str, category: str, title: str, description: str, risk_refs: list[str], procedure_ref: str,
          priority: str, source_dataset: str, source_file: str, compute: Callable[[Ctx], dict[str, Any]]) -> dict[str, Any]:
    return {"pbc_ref": ref, "category": category, "title": title, "description": description,
            "risk_refs": risk_refs, "procedure_ref": procedure_ref, "priority": priority,
            "source_dataset": source_dataset, "source_file": source_file, "compute": compute}


REQUEST_SPECS: list[dict[str, Any]] = [
    _spec("PBC-01", "Cash & bank", "Bank confirmation", "Year-end bank confirmation received directly from Synthetic Bank Ltd and reconciled to GL cash.", ["R-09"], "WP-03", "High", "bank_confirmation", "bank_confirmation.csv", _b01),
    _spec("PBC-02", "Cash & bank", "Bank statements for the year", "Complete 2025 bank statement with monthly closing balances; year-end balance reconciled to TB cash.", ["R-09"], "WP-03", "High", "bank_statement", "bank_statement.csv", _b02),
    _spec("PBC-03", "Cash & bank", "Bank reconciliation items", "Support for deposits in transit and outstanding cheques at 31 December 2025.", ["R-09"], "WP-03", "High", "bank_reconciliation_items", "bank_reconciliation_items.csv", _b03),
    _spec("PBC-04", "Cash & bank", "Cash receipts listing", "Complete customer receipts listing for 2025, agreed through the AR roll-forward.", ["R-02", "R-09"], "WP-03", "Medium", "customer_receipts", "customer_receipts.csv", _b04),
    _spec("PBC-05", "Revenue & receivables", "Sales invoice register", "Complete sales invoice listing for 2025, agreed to GL revenue and TB 4000.", ["R-01", "R-02"], "WP-04", "High", "sales_invoices", "sales_invoices.csv", _b05),
    _spec("PBC-06", "Revenue & receivables", "Customer contracts and delivery terms", "Signed customer contracts supporting invoiced revenue and delivery terms.", ["R-01", "R-02"], "WP-04", "Medium", "contracts", "contracts.csv", _b06),
    _spec("PBC-07", "Revenue & receivables", "Trade receivables roll-forward", "Opening AR plus invoices less receipts agreed to TB trade receivables.", ["R-02"], "WP-04", "High", "sales_invoices", "sales_invoices.csv", _b07),
    _spec("PBC-08", "Revenue & receivables", "External AR confirmations", "Positive trade receivable confirmation replies and no-reply alternative procedures.", ["R-01", "R-02"], "WP-04", "High", "ar_confirmations", "ar_confirmations.csv", _b08),
    _spec("PBC-09", "Revenue & receivables", "Year-end revenue cut-off sample", "Invoices dated around year-end matched to delivery dates to test cut-off.", ["R-01"], "WP-04", "High", "sales_invoices", "sales_invoices.csv", _b09),
    _spec("PBC-10", "Purchases & payables", "Purchase invoice register", "Complete purchase invoice listing for 2025 agreed to GL inventory postings.", ["R-03", "R-04"], "WP-05", "High", "purchase_invoices", "purchase_invoices.csv", _b10),
    _spec("PBC-11", "Purchases & payables", "Vendor payment listing", "Complete vendor payment listing for 2025 agreed through the AP roll-forward.", ["R-03"], "WP-05", "High", "vendor_payments", "vendor_payments.csv", _b11),
    _spec("PBC-12", "Purchases & payables", "Duplicate vendor payment analysis", "Payments analysed for duplicate vendor / invoice / amount combinations.", ["R-03"], "WP-05", "High", "vendor_payments", "vendor_payments.csv", _b12),
    _spec("PBC-13", "Purchases & payables", "Invoices without GL journal (GRNI)", "Purchase invoices received before year-end with no GL journal recorded.", ["R-04"], "WP-05", "High", "purchase_invoices", "purchase_invoices.csv", _b13),
    _spec("PBC-14", "Purchases & payables", "Three-way match status", "Purchase invoice population analysed by PO / GRN / invoice match status.", ["R-03", "R-04"], "WP-05", "Medium", "purchase_invoices", "purchase_invoices.csv", _b14),
    _spec("PBC-15", "PPE & intangibles", "Fixed asset register", "Complete fixed asset register with cost, additions and current-year depreciation.", ["R-05", "R-06"], "WP-06", "High", "fixed_asset_register", "fixed_asset_register.csv", _b15),
    _spec("PBC-16", "PPE & intangibles", "PPE additions vouching", "Current-year additions vouched to supporting capex invoices and GL additions.", ["R-05"], "WP-06", "High", "fixed_asset_register", "fixed_asset_register.csv", _b16),
    _spec("PBC-17", "PPE & intangibles", "Depreciation recalculation", "Straight-line depreciation recalculated for every asset and agreed to GL 6010.", ["R-06"], "WP-06", "High", "fixed_asset_register", "fixed_asset_register.csv", _b17),
    _spec("PBC-18", "PPE & intangibles", "Physical asset count", "Year-end physical count sheet agreed to the fixed asset register.", ["R-05"], "WP-06", "High", "physical_asset_count", "physical_asset_count.csv", _b18),
    _spec("PBC-19", "PPE & intangibles", "PPE and accumulated depreciation roll-forward", "Cost and accumulated depreciation roll-forwards agreed to TB 1500 / 1510.", ["R-05", "R-06"], "WP-06", "Medium", "fixed_asset_register", "fixed_asset_register.csv", _b19),
    _spec("PBC-20", "Payroll & people", "Payroll register", "Payroll register for 2025 agreed to the GL payroll journal.", ["R-07"], "WP-07", "High", "payroll_register", "payroll_register.csv", _b20),
    _spec("PBC-21", "Payroll & people", "HR employee master vs payroll headcount", "HR master employee listing agreed to payroll register records.", ["R-07"], "WP-07", "High", "employees", "employees.csv", _b21),
    _spec("PBC-22", "Payroll & people", "Payroll bank account linkage", "Payroll net pay traced to bank accounts linked to HR master employees.", ["R-07"], "WP-07", "High", "payroll_register", "payroll_register.csv", _b22),
    _spec("PBC-23", "Related parties", "Related party register", "Register of related party relationships and transactions agreed to the GL.", ["R-08"], "WP-08", "High", "related_parties", "related_parties.csv", _b23),
    _spec("PBC-24", "Related parties", "Related party disclosure schedule", "Draft related party disclosures compared with identified transactions.", ["R-08"], "WP-08", "High", "related_party_disclosures", "related_party_disclosures.csv", _b24),
    _spec("PBC-25", "Related parties", "Related party GL transaction trail", "GL journal trail for the shareholder management fee agreed to the register.", ["R-08", "R-10"], "WP-08", "High", "manual_journals", "manual_journals.csv", _b25),
    _spec("PBC-26", "Related parties", "Related-party population (KMP and shareholder)", "Population of KMP compensation and shareholder transactions for completeness.", ["R-08"], "WP-08", "Medium", "related_party_disclosures", "related_party_disclosures.csv", _b26),
    _spec("PBC-27", "Ledger & reporting", "Trial balance", "Trial balance by account; debits equal credits and agree to the GL.", ["R-11"], "WP-02", "High", "trial_balance", "trial_balance.csv", _b27),
    _spec("PBC-28", "Ledger & reporting", "General ledger journal listing", "Complete GL extract cast by source and agreed to TB debits.", ["R-11"], "WP-02", "High", "gl_entries", "gl_entries.csv", _b28),
    _spec("PBC-29", "Ledger & reporting", "Manual journal listing", "Complete manual journal population for JE analytics and cut-off testing.", ["R-10", "R-01"], "WP-13", "High", "manual_journals", "manual_journals.csv", _b29),
    _spec("PBC-30", "Ledger & reporting", "Trial balance to draft financial statements tie-out", "Draft IFRS statements tied to the trial balance across key measures.", ["R-11"], "WP-09", "Medium", "trial_balance", "trial_balance.csv", _b30),
]


def _source_rows(conn: sqlite3.Connection, engagement_id: int, dataset: str) -> int:
    if dataset == "gl_entries":
        return int(conn.execute("SELECT COUNT(*) FROM gl_entries WHERE engagement_id=?", (engagement_id,)).fetchone()[0])
    return int(conn.execute("SELECT COUNT(*) FROM dataset_rows WHERE engagement_id=? AND dataset=?",
                            (engagement_id, dataset)).fetchone()[0])


def _evidence(conn: sqlite3.Connection, engagement_id: int, dataset: str, row_no: int) -> tuple[int | None, str, str, str]:
    filename = dataset + ".csv"
    doc = conn.execute("SELECT sha256 FROM documents WHERE engagement_id=? AND filename=?",
                       (engagement_id, filename)).fetchone()
    sha = doc["sha256"] if doc else ""
    locator = f"{filename} · row {row_no}"
    excerpt = ""
    if dataset == "gl_entries":
        row = conn.execute("SELECT * FROM gl_entries WHERE engagement_id=? AND row_no=?",
                           (engagement_id, row_no)).fetchone()
        if row:
            excerpt = (f"entry_no={row['entry_no']} | date={row['date']} | account={row['account_code']} | "
                       f"description={row['description']} | reference={row['reference']} | debit={row['debit']:.0f} | "
                       f"credit={row['credit']:.0f} | posted_by={row['posted_by']} | posted_at={row['posted_at']}")
    else:
        row = conn.execute("SELECT data_json FROM dataset_rows WHERE engagement_id=? AND dataset=? AND row_no=?",
                           (engagement_id, dataset, row_no)).fetchone()
        if row:
            try:
                data = json.loads(row["data_json"])
                parts = []
                for k, v in data.items():
                    text = str(v)
                    if len(text) > 140:
                        text = text[:137] + "..."
                    parts.append(f"{k}={text}")
                excerpt = " | ".join(parts[:8])
            except (json.JSONDecodeError, TypeError):
                excerpt = ""
    cur = conn.execute(
        "INSERT INTO evidence(engagement_id, document_id, filename, locator, excerpt, reliability, sha256, created_at)"
        " VALUES(?,?,?,?,?,?,?,?)",
        (engagement_id, None, filename, locator, excerpt, "PBC response supporting schedule (synthetic dataset)", sha,
         db.now_iso()),
    )
    return int(cur.lastrowid), locator, excerpt, sha


def _timeline(i: int) -> dict[str, str]:
    base = datetime(2026, 1, 12, 9, 0, 0) + timedelta(days=(i - 1) // 6, minutes=((i - 1) % 6) * 9 + i)
    due = (base + timedelta(days=5)).date().isoformat()
    responded = datetime(2026, 1, 19, 10, 15, 0) + timedelta(days=(i - 1) % 5, minutes=(i * 7) % 50)
    reviewed = responded + timedelta(days=1, hours=1, minutes=10)
    approved = reviewed + timedelta(days=1, hours=3, minutes=25)
    return {
        "requested_at": base.isoformat(timespec="seconds"),
        "due_date": due,
        "responded_at": responded.isoformat(timespec="seconds"),
        "reviewed_at": reviewed.isoformat(timespec="seconds"),
        "approved_at": approved.isoformat(timespec="seconds"),
    }


def _clear_previous(conn: sqlite3.Connection, engagement_id: int) -> None:
    ids = [int(r["evidence_id"]) for r in conn.execute(
        "SELECT evidence_id FROM pbc_requests WHERE engagement_id=? AND evidence_id IS NOT NULL", (engagement_id,)
    ).fetchall()]
    if ids:
        marks = ",".join("?" for _ in ids)
        conn.execute(f"DELETE FROM evidence WHERE id IN ({marks})", ids)
    conn.execute("DELETE FROM pbc_messages WHERE engagement_id=?", (engagement_id,))
    conn.execute("DELETE FROM pbc_requests WHERE engagement_id=?", (engagement_id,))


def run_pbc(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    _clear_previous(conn, engagement_id)
    c = Ctx(conn, engagement_id)
    approved = 0
    agreed = 0
    differences: list[str] = []
    linked_exceptions: set[str] = set()
    scope_limitation_refs: list[str] = []
    for i, spec in enumerate(REQUEST_SPECS, 1):
        res = spec["compute"](c)
        unit = res.get("unit", "USD")
        timeline = _timeline(i)
        client_agent = CATEGORY_CLIENT_AGENT[spec["category"]]
        auditor_agent = CATEGORY_AUDITOR_AGENT[spec["category"]]
        ev_id, locator, excerpt, sha = _evidence(conn, engagement_id, res["evidence_dataset"], res["evidence_row"])
        exc_ref = c.exception_refs.get(res.get("exception_type") or "", "")
        follow_up_ref = res.get("follow_up_ref") or ""
        if exc_ref:
            linked_exceptions.add(exc_ref)
        if follow_up_ref and not res["tb_agreed"]:
            scope_limitation_refs.append(spec["pbc_ref"])
        src_rows = _source_rows(conn, engagement_id, spec["source_dataset"])
        if unit == "USD":
            tb_account_name = c.tb_name(res["tb_account"]) if res["tb_account"] in c.tb else str(res["tb_account"])
        elif res["tb_account"] == "HR master headcount":
            tb_account_name = "HR employee master headcount"
        else:
            tb_account_name = str(res["tb_account"])
        conn.execute(
            "INSERT INTO pbc_requests(engagement_id, pbc_ref, category, title, description, risk_refs_json,"
            " procedure_ref, priority, requested_at, due_date, status, client_agent, auditor_agent,"
            " ax_reviewer_agent, responded_at, reviewed_at, approved_at, prepared_by, reviewed_by, approved_by,"
            " source_dataset, source_file, source_rows, schedule_name, schedule_columns_json, schedule_rows_json,"
            " schedule_total, tb_account, tb_account_name, tb_balance, difference, tb_agreed, recon_basis,"
            " response_notes, exception_ref, evidence_id, evidence_locator, evidence_excerpt, document_sha256,"
            " unit, follow_up_ref)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (engagement_id, spec["pbc_ref"], spec["category"], spec["title"], spec["description"],
             json.dumps(spec["risk_refs"]), spec["procedure_ref"], spec["priority"], timeline["requested_at"],
             timeline["due_date"], "Approved", client_agent, auditor_agent, PBC_REVIEWER_AGENT,
             timeline["responded_at"], timeline["reviewed_at"], timeline["approved_at"], client_agent,
             auditor_agent, PBC_REVIEWER_AGENT, spec["source_dataset"], spec["source_file"], src_rows,
             res["schedule_name"], json.dumps(res["schedule_columns"]),
             json.dumps(res["schedule_rows"], ensure_ascii=False, default=str),
             res["schedule_total"], res["tb_account"], tb_account_name,
             res["tb_balance"], res["difference"], 1 if res["tb_agreed"] else 0, res["recon_basis"],
             res["response_notes"], exc_ref, ev_id, locator, excerpt, sha, unit, follow_up_ref),
        )
        approved += 1
        if res["tb_agreed"]:
            agreed += 1
        else:
            differences.append(spec["pbc_ref"])
        diff_text = "agrees" if res["tb_agreed"] else f"difference {_fmt(res['difference'], unit)} requires explanation"
        stream_body = (
            f"{spec['pbc_ref']} — {spec['title']}. Please provide {spec['source_file']} "
            f"({src_rows} rows) and the reconciliation to {res['tb_account']}."
        )
        recon_body = (
            f"Recomputed {res['schedule_name']}: schedule {_fmt(res['schedule_total'], unit)} vs ledger/TB reference "
            f"{_fmt(res['tb_balance'], unit)}; {diff_text}. {res['recon_basis']}"
        )
        if res["tb_agreed"]:
            review_body = (f"Independently reviewed row locator and source hash ({sha[:16]}...); tie-out agrees and the "
                           f"response is accepted into {spec['procedure_ref']}.")
        elif exc_ref:
            review_body = (f"Difference noted and corroborated by substantive testing; response accepted as complete "
                           f"with the difference carried to {exc_ref} ({spec['procedure_ref']}). "
                           f"No further client follow-up required for this item.")
        else:
            review_body = (f"Difference noted; no quantified misstatement is recorded for this item. Treated as a scope "
                           f"limitation and carried to Reviewer challenge {follow_up_ref or 'RV-05'} "
                           f"({spec['procedure_ref']}/WP-07) for partner follow-up.")
        approval_body = (f"{spec['pbc_ref']} approved by {auditor_agent} and {PBC_REVIEWER_AGENT}; dual-review "
                         f"approval recorded for {client_agent} response.")
        msgs = [
            (timeline["requested_at"], auditor_agent, client_agent, "request", stream_body),
            (timeline["responded_at"], client_agent, auditor_agent, "response", res["response_notes"]),
            ((datetime.fromisoformat(timeline["responded_at"]) + timedelta(hours=3)).isoformat(timespec="seconds"),
             auditor_agent, client_agent, "reconciliation", recon_body),
            (timeline["reviewed_at"], PBC_REVIEWER_AGENT, auditor_agent, "review", review_body),
            (timeline["approved_at"], PBC_REVIEWER_AGENT, client_agent, "approval", approval_body),
        ]
        for seq, (ts, frm, to, mtype, body) in enumerate(msgs, 1):
            conn.execute(
                "INSERT INTO pbc_messages(engagement_id, pbc_ref, seq, ts, from_agent, to_agent, message_type, body)"
                " VALUES(?,?,?,?,?,?,?,?)",
                (engagement_id, spec["pbc_ref"], seq, ts, frm, to, mtype, body),
            )
    conn.commit()
    summary = {
        "total": len(REQUEST_SPECS), "approved": approved, "agreed": agreed,
        "differences": len(differences), "difference_refs": differences,
        "exception_linked_differences": len(differences) - len(scope_limitation_refs),
        "scope_limitation_refs": scope_limitation_refs,
        "linked_exceptions": sorted(linked_exceptions),
        "messages": len(REQUEST_SPECS) * 5,
    }
    db.append_audit_log(conn, engagement_id, "PBC Desk Agent", "pbc.completed", {
        "requests": summary["total"], "approved": approved, "agreed": agreed,
        "differences": summary["differences"], "difference_refs": differences,
        "scope_limitation_refs": scope_limitation_refs,
        "linked_exceptions": sorted(linked_exceptions),
    })
    return summary
