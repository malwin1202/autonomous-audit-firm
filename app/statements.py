# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""IFRS-style primary statements, notes and articulation checks.

The statements are generated from the trial balance, GL and supporting
datasets.  No statement figure is written by an LLM.

Management draft financial statements are kept clean of audit findings: the
notes contain only management's accounting policies, amounts and facts.  Audit
findings (exceptions, proposed adjustments and note-specific audit annotations)
are returned separately and published in the Audit_Annotations workbook and the
audit working papers, never inside the management notes.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from .db import load_dataset
from .engine import MONEY, get_gl, get_tb, tb_net, tb_prior_net

# ---------------------------------------------------------------------------
# 1 January 2024 opening balances
# ---------------------------------------------------------------------------
# The synthetic source data provides the 2024 comparative statement of
# financial position (trial balance prior columns) and the 2024 profit or loss,
# but not 1 January 2024 opening records.  The 2024 comparative cash flow
# statement and 2024 statement of changes in equity are derived from the 2024
# closing position and profit, using the opening balances below.  The basis is
# disclosed in Note 19 (Comparative information and opening balances).
PRIOR_OPENING_2024: dict[str, float] = {
    "cash": 1_780_000.0,
    "trade_receivables": 3_200_000.0,
    "inventories": 1_600_000.0,
    "prepayments": 300_000.0,
    "ppe_net": 2_980_000.0,
    "trade_payables": 1_800_000.0,
    "accruals": 600_000.0,
    "current_tax_payable": 230_000.0,
    "borrowings": 2_100_000.0,
    "lease_liabilities": 750_000.0,
    "ppe_additions": 500_000.0,
    "tax_paid": 300_000.0,
}


def _r(value: float) -> float:
    return round(float(value) + 0.0, 2)


# ---------------------------------------------------------------------------
# Lease facts (synthetic) — one consistent lease contract across statements,
# notes, workpapers and the lease supporting schedule.
# ---------------------------------------------------------------------------
LEASE_IBR = 0.054                 # incremental borrowing rate = contractual rate
LEASE_PRINCIPAL = 50_000.0        # annual principal instalment, payable 20 December
LEASE_FIRST_FULL_YEAR = 2025
LEASE_TERM_END = "2037-12-31"
BANK_RATE_2025 = 0.0766           # floating rate, effective for 2025
BANK_RATE_2024 = 0.0775
ROU_COST = 750_000.0
ROU_ACCUMULATED_DEPRECIATION = 150_000.0


def lease_liability_schedule(opening: float = 650_000.0, start_year: int = 2025) -> list[dict[str, Any]]:
    """Deterministic lease-liability roll-forward.

    Each year: opening + interest at the IBR - interest paid in cash - principal
    instalment paid = closing.  Interest is paid in cash in the same year, so
    the closing liability equals the opening liability less the principal paid.
    """
    rows: list[dict[str, Any]] = []
    balance = float(opening)
    year = int(start_year)
    while balance > 0.5:
        interest = _r(balance * LEASE_IBR)
        principal = _r(min(LEASE_PRINCIPAL, balance))
        closing = _r(balance - principal)
        rows.append({
            "year": year, "opening": balance, "interest": interest, "interest_paid": interest,
            "principal_paid": principal, "closing": closing, "cash_payment": _r(interest + principal),
        })
        balance = closing
        year += 1
    return rows


def lease_maturity(opening: float, first_payment_year: int) -> dict[str, float]:
    """Undiscounted maturity bands of lease payments (principal + interest)."""
    rows = lease_liability_schedule(opening, first_payment_year)
    within_one = sum(r["cash_payment"] for r in rows if r["year"] == first_payment_year)
    one_to_five = sum(r["cash_payment"] for r in rows if first_payment_year + 1 <= r["year"] <= first_payment_year + 4)
    over_five = sum(r["cash_payment"] for r in rows if r["year"] >= first_payment_year + 5)
    return {
        "within_one_year": _r(within_one),
        "one_to_five_years": _r(one_to_five),
        "over_five_years": _r(over_five),
        "total": _r(within_one + one_to_five + over_five),
        "principal": _r(sum(r["principal_paid"] for r in rows)),
        "future_interest": _r(sum(r["interest"] for r in rows)),
    }


def _credit(rows: list[dict[str, Any]], code: str, prior: bool = False) -> float:
    net = tb_prior_net(rows, code) if prior else tb_net(rows, code)
    return _r(-net)


def _debit(rows: list[dict[str, Any]], code: str, prior: bool = False) -> float:
    net = tb_prior_net(rows, code) if prior else tb_net(rows, code)
    return _r(net)


def _line(label: str, current: float, prior: float | None = None, kind: str = "item") -> dict[str, Any]:
    d: dict[str, Any] = {"label": label, "current": _r(current), "kind": kind}
    if prior is not None:
        d["prior"] = _r(prior)
    return d


def _prior_pl(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    rows = load_dataset(conn, engagement_id, "prior_year_pl")
    data = {r["line_item"]: float(r["amount"]) for r in rows}
    revenue = data.get("Revenue", 0.0)
    cos = -data.get("Cost of sales", 0.0)
    opex = -data.get("Operating expenses", 0.0)
    dep = -data.get("Depreciation and amortisation", 0.0)
    finance = -data.get("Finance costs", 0.0)
    tax = -data.get("Income tax expense", 0.0)
    gross = _r(revenue - cos)
    operating = _r(gross - opex - dep)
    pbt = _r(operating - finance)
    profit = _r(pbt - tax)
    listed_sum = _r(sum(data.values()))
    return {
        "revenue": revenue, "cost_of_sales": cos, "gross_profit": gross,
        "operating_expenses": opex, "depreciation_amortisation": dep,
        "operating_profit": operating, "finance_costs": finance, "profit_before_tax": pbt,
        "income_tax_expense": tax, "profit_for_year": profit,
        "listed_sum_check": listed_sum,
    }


def build_financial_statements(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any]:
    tb = get_tb(conn, engagement_id)
    gl = get_gl(conn, engagement_id)
    engagement = conn.execute("SELECT * FROM engagements WHERE id=?", (engagement_id,)).fetchone()
    prior_pl = _prior_pl(conn, engagement_id)
    o = PRIOR_OPENING_2024

    # ---- Current-year P&L from TB -------------------------------------
    revenue = _credit(tb, "4000")
    cost_of_sales = _debit(tb, "5000")
    operating_expenses = _debit(tb, "6000")
    dep_amort = _debit(tb, "6010")
    finance_costs = _debit(tb, "7000")
    tax_expense = _debit(tb, "8000")
    gross_profit = _r(revenue - cost_of_sales)
    operating_profit = _r(gross_profit - operating_expenses - dep_amort)
    profit_before_tax = _r(operating_profit - finance_costs)
    profit_for_year = _r(profit_before_tax - tax_expense)

    profit_or_loss = [
        _line("Revenue", revenue, prior_pl["revenue"]),
        _line("Cost of sales", -cost_of_sales, -prior_pl["cost_of_sales"]),
        _line("Gross profit", gross_profit, prior_pl["gross_profit"], "subtotal"),
        _line("Operating expenses", -operating_expenses, -prior_pl["operating_expenses"]),
        _line("Depreciation and amortisation", -dep_amort, -prior_pl["depreciation_amortisation"]),
        _line("Operating profit", operating_profit, prior_pl["operating_profit"], "subtotal"),
        _line("Finance costs", -finance_costs, -prior_pl["finance_costs"]),
        _line("Profit before tax", profit_before_tax, prior_pl["profit_before_tax"], "subtotal"),
        _line("Income tax expense", -tax_expense, -prior_pl["income_tax_expense"]),
        _line("Profit for the year", profit_for_year, prior_pl["profit_for_year"], "total"),
    ]

    # ---- Statement of financial position --------------------------------
    ppe_cost_current = _r(tb_net(tb, "1500"))
    ppe_cost_prior = _r(tb_prior_net(tb, "1500"))
    acc_dep_current = _r(-tb_net(tb, "1510"))
    acc_dep_prior = _r(-tb_prior_net(tb, "1510"))
    ppe_current = _r(ppe_cost_current - acc_dep_current)
    ppe_prior = _r(ppe_cost_prior - acc_dep_prior)
    intangibles_current = _debit(tb, "1600")
    intangibles_prior = _debit(tb, "1600", prior=True)
    inventories_current = _debit(tb, "1200")
    inventories_prior = _debit(tb, "1200", prior=True)
    receivables_current = _debit(tb, "1100")
    receivables_prior = _debit(tb, "1100", prior=True)
    prepayments_current = _debit(tb, "1300")
    prepayments_prior = _debit(tb, "1300", prior=True)
    cash_current = _debit(tb, "1000")
    cash_prior = _debit(tb, "1000", prior=True)

    total_non_current_assets = _r(ppe_current + intangibles_current)
    total_non_current_assets_prior = _r(ppe_prior + intangibles_prior)
    total_current_assets = _r(inventories_current + receivables_current + prepayments_current + cash_current)
    total_current_assets_prior = _r(inventories_prior + receivables_prior + prepayments_prior + cash_prior)
    total_assets = _r(total_non_current_assets + total_current_assets)
    total_assets_prior = _r(total_non_current_assets_prior + total_current_assets_prior)

    share_capital = _credit(tb, "3000")
    share_capital_prior = _credit(tb, "3000", prior=True)
    opening_retained = _credit(tb, "3100", prior=True)
    retained_earnings = _r(opening_retained + profit_for_year)
    total_equity = _r(share_capital + retained_earnings)
    total_equity_prior = _r(share_capital_prior + opening_retained)

    borrowings = _credit(tb, "2200")
    borrowings_prior = _credit(tb, "2200", prior=True)
    lease_liabilities = _credit(tb, "2300")
    lease_liabilities_prior = _credit(tb, "2300", prior=True)
    lease_interest_current = _r(lease_liabilities_prior * LEASE_IBR)
    lease_interest_prior = _r(o["lease_liabilities"] * LEASE_IBR)
    bank_interest_current = _r(finance_costs - lease_interest_current)
    bank_interest_prior = _r(prior_pl["finance_costs"] - lease_interest_prior)
    # The USD 300,000 principal repayment is made on 2 January each year, so the
    # outstanding loan equals the year-end balance for the whole year and the
    # interest charge must equal the floating rate on that balance.
    if abs(bank_interest_current - _r(BANK_RATE_2025 * borrowings)) > 0.5:
        raise ValueError("Bank interest 2025 does not agree to the floating rate on the outstanding principal")
    if abs(bank_interest_prior - _r(BANK_RATE_2024 * borrowings_prior)) > 0.5:
        raise ValueError("Bank interest 2024 does not agree to the floating rate on the outstanding principal")
    lease_maturity_current = lease_maturity(lease_liabilities, 2026)
    lease_maturity_prior = lease_maturity(lease_liabilities_prior, 2025)
    deferred_tax = _credit(tb, "2500")
    deferred_tax_prior = _credit(tb, "2500", prior=True)
    total_non_current_liabilities = _r(borrowings + lease_liabilities + deferred_tax)
    total_non_current_liabilities_prior = _r(borrowings_prior + lease_liabilities_prior + deferred_tax_prior)

    trade_payables = _credit(tb, "2000")
    trade_payables_prior = _credit(tb, "2000", prior=True)
    accruals = _credit(tb, "2100")
    accruals_prior = _credit(tb, "2100", prior=True)
    current_tax_payable = _credit(tb, "2400")
    current_tax_payable_prior = _credit(tb, "2400", prior=True)
    total_current_liabilities = _r(trade_payables + accruals + current_tax_payable)
    total_current_liabilities_prior = _r(trade_payables_prior + accruals_prior + current_tax_payable_prior)
    total_liabilities = _r(total_non_current_liabilities + total_current_liabilities)
    total_liabilities_prior = _r(total_non_current_liabilities_prior + total_current_liabilities_prior)
    total_equity_and_liabilities = _r(total_equity + total_liabilities)
    total_equity_and_liabilities_prior = _r(total_equity_prior + total_liabilities_prior)

    sfp = {
        "assets": {
            "non_current": [
                _line("Property, plant and equipment", ppe_current, ppe_prior),
                _line("Intangible assets", intangibles_current, intangibles_prior),
                _line("Total non-current assets", total_non_current_assets, total_non_current_assets_prior, "subtotal"),
            ],
            "current": [
                _line("Inventories", inventories_current, inventories_prior),
                _line("Trade receivables", receivables_current, receivables_prior),
                _line("Prepayments", prepayments_current, prepayments_prior),
                _line("Cash and cash equivalents", cash_current, cash_prior),
                _line("Total current assets", total_current_assets, total_current_assets_prior, "subtotal"),
            ],
            "total": _line("Total assets", total_assets, total_assets_prior, "total"),
        },
        "equity": [
            _line("Share capital", share_capital, share_capital_prior),
            _line("Retained earnings", retained_earnings, opening_retained),
            _line("Total equity", total_equity, total_equity_prior, "subtotal"),
        ],
        "liabilities": {
            "non_current": [
                _line("Bank borrowings", borrowings, borrowings_prior),
                _line("Lease liabilities", lease_liabilities, lease_liabilities_prior),
                _line("Deferred tax liabilities", deferred_tax, deferred_tax_prior),
                _line("Total non-current liabilities", total_non_current_liabilities, total_non_current_liabilities_prior, "subtotal"),
            ],
            "current": [
                _line("Trade payables", trade_payables, trade_payables_prior),
                _line("Accruals", accruals, accruals_prior),
                _line("Current tax payable", current_tax_payable, current_tax_payable_prior),
                _line("Total current liabilities", total_current_liabilities, total_current_liabilities_prior, "subtotal"),
            ],
            "total": _line("Total liabilities", total_liabilities, total_liabilities_prior, "subtotal"),
        },
        "total_equity_and_liabilities": _line("Total equity and liabilities", total_equity_and_liabilities,
                                               total_equity_and_liabilities_prior, "total"),
    }

    # ---- Cash flow statement (indirect method) — 2025 -------------------
    increase_receivables = _r(receivables_current - receivables_prior)
    increase_inventories = _r(inventories_current - inventories_prior)
    change_prepayments = _r(prepayments_current - prepayments_prior)
    change_payables = _r(trade_payables - trade_payables_prior)
    change_accruals = _r(accruals - accruals_prior)
    working_capital_movement = _r(-increase_receivables - increase_inventories - change_prepayments
                                  + change_payables + change_accruals)
    cash_generated_from_operations = _r(profit_before_tax + dep_amort + finance_costs + working_capital_movement)
    interest_paid = _r(finance_costs)  # finance costs equal cash interest in the synthetic GL
    tax_paid = _r(sum(g["debit"] for g in gl if g["account_code"] == "2400" and g["date"] >= "2025-01-01"))
    net_cash_operating = _r(cash_generated_from_operations - interest_paid - tax_paid)
    # Exclude the opening-balance journal (which brings forward prior-year cost);
    # only current-year additions are investing cash outflows.
    ppe_purchases = _r(sum(
        g["debit"] for g in gl
        if g["account_code"] == "1500"
        and g["reference"] != "OPEN-2025"
        and not str(g.get("description", "")).lower().startswith("opening balance")
    ))
    net_cash_investing = _r(-ppe_purchases)
    loan_repayments = _r(sum(g["debit"] for g in gl if g["account_code"] == "2200" and g["date"] >= "2025-01-01"))
    lease_repayments = _r(sum(g["debit"] for g in gl if g["account_code"] == "2300" and g["date"] >= "2025-01-01"))
    net_cash_financing = _r(-loan_repayments - lease_repayments)
    net_change_cash = _r(net_cash_operating + net_cash_investing + net_cash_financing)
    opening_cash = _r(cash_prior)
    closing_cash_calculated = _r(opening_cash + net_change_cash)

    # ---- Cash flow statement — 2024 comparative -------------------------
    prior_change_receivables = _r(receivables_prior - o["trade_receivables"])
    prior_change_inventories = _r(inventories_prior - o["inventories"])
    prior_change_prepayments = _r(prepayments_prior - o["prepayments"])
    prior_change_payables = _r(trade_payables_prior - o["trade_payables"])
    prior_change_accruals = _r(accruals_prior - o["accruals"])
    prior_wc_movement = _r(-prior_change_receivables - prior_change_inventories - prior_change_prepayments
                           + prior_change_payables + prior_change_accruals)
    prior_cash_generated = _r(prior_pl["profit_before_tax"] + prior_pl["depreciation_amortisation"]
                              + prior_pl["finance_costs"] + prior_wc_movement)
    prior_net_operating = _r(prior_cash_generated - prior_pl["finance_costs"] - o["tax_paid"])
    prior_capex = _r(o["ppe_additions"])
    prior_net_investing = _r(-prior_capex)
    prior_loan_repayments = _r(o["borrowings"] - borrowings_prior)
    prior_lease_repayments = _r(o["lease_liabilities"] - lease_liabilities_prior)
    prior_net_financing = _r(-prior_loan_repayments - prior_lease_repayments)
    prior_net_change = _r(prior_net_operating + prior_net_investing + prior_net_financing)
    prior_opening_cash = _r(o["cash"])
    prior_closing_cash = _r(prior_opening_cash + prior_net_change)

    cash_flows = {
        "operating": [
            _line("Profit before tax", profit_before_tax, prior_pl["profit_before_tax"]),
            _line("Depreciation and amortisation", dep_amort, prior_pl["depreciation_amortisation"]),
            _line("Finance costs", finance_costs, prior_pl["finance_costs"]),
            _line("Increase in trade receivables", -increase_receivables, -prior_change_receivables),
            _line("Increase in inventories", -increase_inventories, -prior_change_inventories),
            _line("Decrease/(increase) in prepayments", -change_prepayments, -prior_change_prepayments),
            _line("(Decrease)/increase in trade payables", change_payables, prior_change_payables),
            _line("Increase in accruals", change_accruals, prior_change_accruals),
            _line("Cash generated from operations", cash_generated_from_operations, prior_cash_generated, "subtotal"),
            _line("Interest paid", -interest_paid, -prior_pl["finance_costs"]),
            _line("Income tax paid", -tax_paid, -o["tax_paid"]),
            _line("Net cash from operating activities", net_cash_operating, prior_net_operating, "subtotal"),
        ],
        "investing": [
            _line("Purchase of property, plant and equipment", -ppe_purchases, -prior_capex),
            _line("Net cash used in investing activities", net_cash_investing, prior_net_investing, "subtotal"),
        ],
        "financing": [
            _line("Repayment of bank borrowings", -loan_repayments, -prior_loan_repayments),
            _line("Repayment of lease liabilities", -lease_repayments, -prior_lease_repayments),
            _line("Net cash used in financing activities", net_cash_financing, prior_net_financing, "subtotal"),
        ],
        "net_change": _line("Net increase/(decrease) in cash", net_change_cash, prior_net_change),
        "opening_cash": _line("Cash at beginning of year", opening_cash, prior_opening_cash),
        "closing_cash": _line("Cash at end of year", closing_cash_calculated, prior_closing_cash, "total"),
    }

    # ---- Changes in equity (2024 and 2025) ------------------------------
    prior_opening_retained = _r(opening_retained - prior_pl["profit_for_year"])
    prior_opening_equity = _r(share_capital_prior + prior_opening_retained)
    prior_close_equity = _r(share_capital_prior + opening_retained)
    prior_equity_rows = [
        {"label": "Balance at 1 January 2024", "values": [_r(share_capital_prior), prior_opening_retained, prior_opening_equity], "kind": "item"},
        {"label": "Profit for the year", "values": [0.0, _r(prior_pl["profit_for_year"]), _r(prior_pl["profit_for_year"])], "kind": "item"},
        {"label": "Other comprehensive income", "values": [0.0, 0.0, 0.0], "kind": "item"},
        {"label": "Balance at 31 December 2024", "values": [_r(share_capital_prior), _r(opening_retained), prior_close_equity], "kind": "total"},
    ]
    current_equity_rows = [
        {"label": "Balance at 1 January 2025", "values": [_r(share_capital_prior), _r(opening_retained), _r(total_equity_prior)], "kind": "item"},
        {"label": "Profit for the year", "values": [0.0, _r(profit_for_year), _r(profit_for_year)], "kind": "item"},
        {"label": "Other comprehensive income", "values": [0.0, 0.0, 0.0], "kind": "item"},
        {"label": "Balance at 31 December 2025", "values": [_r(share_capital), _r(retained_earnings), _r(total_equity)], "kind": "total"},
    ]
    changes_in_equity = {
        "columns": ["Share capital", "Retained earnings", "Total equity"],
        "rows": current_equity_rows,
        "periods": [
            {"label": "2024", "rows": prior_equity_rows},
            {"label": "2025", "rows": current_equity_rows},
        ],
    }

    # ---- Useful-life range from the fixed asset register -----------------
    lives = [int(r["useful_life_years"]) for r in load_dataset(conn, engagement_id, "fixed_asset_register")
             if str(r.get("useful_life_years", "")).strip() not in ("", "None")]
    life_min = min(lives) if lives else 3
    life_max = max(lives) if lives else 10

    # ---- Notes (management voice only — no audit findings) --------------
    notes = [
        {"note": 1, "title": "Reporting entity and basis of preparation",
         "body": ("Northstar Precision Industries Ltd is a private company limited by shares that manufactures "
                  "precision components. These draft financial statements cover the year ended 31 December 2025 "
                  "and are presented in US dollars, which is also the company's functional currency. The financial "
                  "statements are prepared on a going-concern basis and under the historical cost convention. "
                  "Management acknowledges that these draft financial statements do not yet comply in full with "
                  "IFRS Accounting Standards as issued by the International Accounting Standards Board; further "
                  "measurement and disclosure matters remain to be finalised before the financial statements are "
                  "issued.")},
        {"note": 2, "title": "Material accounting policies",
         "body": ("Revenue is recognised when control of the goods transfers to the customer, generally on delivery. "
                  "Inventories are measured at the lower of cost and net realisable value. Property, plant and "
                  "equipment is stated at cost less accumulated depreciation and is depreciated on a straight-line "
                  "basis over its useful life. Intangible assets are stated at cost less accumulated amortisation. "
                  "Trade receivables, cash and cash equivalents, trade payables, accruals, bank borrowings and lease "
                  "liabilities are measured at amortised cost. Lease liabilities are recognised at the present value "
                  "of future lease payments. Current and deferred tax are recognised in profit or loss, except where "
                  "they relate to items recognised directly in equity. Short-term employee benefits are expensed as "
                  "the related service is provided.")},
        {"note": 3, "title": "Significant judgements, estimates and assumptions",
         "body": ("The preparation of financial statements requires management to make judgements, estimates and "
                  "assumptions that affect the reported amounts of assets, liabilities, income and expenses. Actual "
                  "results may differ from these estimates. Significant judgements relate to the timing of revenue "
                  "recognition on delivery, the measurement of inventories at the lower of cost and net realisable "
                  "value, the useful lives and residual values of property, plant and equipment, the recognition and "
                  "measurement of lease liabilities and the recoverability of intangible assets. Estimates and "
                  "underlying assumptions are reviewed on an ongoing basis.")},
        {"note": 4, "title": "Revenue",
         "body": (f"Revenue of USD {revenue:,.0f} (2024: USD {prior_pl['revenue']:,.0f}) comprises sales of manufactured "
                  f"precision components to industrial customers. Revenue is recognised at a point in time when control "
                  f"transfers to the customer, generally on delivery. Payment terms are 30 days from the invoice date. "
                  f"No contract assets or contract liabilities were recognised at the reporting date.")},
        {"note": 5, "title": "Property, plant and equipment",
         "body": (f"Cost at 31 December 2025 was USD {ppe_cost_current:,.0f} (2024: USD {ppe_cost_prior:,.0f}), "
                  f"accumulated depreciation was USD {acc_dep_current:,.0f} (2024: USD {acc_dep_prior:,.0f}) and net "
                  f"book value was USD {ppe_current:,.0f} (2024: USD {ppe_prior:,.0f}). Additions of USD "
                  f"{_r(ppe_cost_current - ppe_cost_prior):,.0f} (2024: USD {o['ppe_additions']:,.0f}) comprise plant and "
                  f"machinery. Depreciation is charged on a straight-line basis over the estimated useful lives of "
                  f"assets, which range from {life_min} to {life_max} years. Residual values are assessed as negligible.")},
        {"note": 6, "title": "Intangible assets",
         "body": (f"Intangible assets of USD {intangibles_current:,.0f} (2024: USD {intangibles_prior:,.0f}) comprise "
                  f"acquired software licences and customer-related rights. No additions or disposals were recognised "
                  f"during 2025 or 2024.")},
        {"note": 7, "title": "Inventories",
         "body": (f"Inventories of USD {inventories_current:,.0f} (2024: USD {inventories_prior:,.0f}) are stated at "
                  f"the lower of cost and net realisable value. No inventory write-downs were recognised during the year.")},
        {"note": 8, "title": "Trade receivables",
         "body": (f"Trade receivables of USD {receivables_current:,.0f} (2024: USD {receivables_prior:,.0f}) are amounts "
                  f"due from customers for goods sold in the ordinary course of business and are measured at amortised "
                  f"cost. Trade receivables are presented net of any loss allowance; no loss allowance was recognised at "
                  f"31 December 2025 or 31 December 2024. The carrying amount represents the maximum exposure to credit risk.")},
        {"note": 9, "title": "Cash and cash equivalents",
         "body": (f"Cash and cash equivalents of USD {cash_current:,.0f} (2024: USD {cash_prior:,.0f}) comprise demand "
                  f"deposits held with a bank.")},
        {"note": 10, "title": "Bank borrowings and lease liabilities",
         "body": (f"Bank borrowings of USD {borrowings:,.0f} (2024: USD {borrowings_prior:,.0f}) are unsecured and "
                  f"measured at amortised cost; the annual principal repayment of USD {loan_repayments:,.0f} was made on "
                  f"2 January 2025 (2024: USD {prior_loan_repayments:,.0f} on 2 January 2024), leaving USD {borrowings:,.0f} "
                  f"outstanding from that date (2024: USD {borrowings_prior:,.0f}). Bank borrowings bear interest at a "
                  f"floating market rate on the outstanding principal (effective rate 7.66% in 2025, charged monthly at USD "
                  f"{_r(bank_interest_current / 12):,.0f}; 2024: 7.75%, USD {_r(bank_interest_prior / 12):,.0f} per month); a "
                  f"1% increase in the rate would increase finance costs by USD {_r(borrowings * 0.01):,.0f} (2024: USD "
                  f"{_r(borrowings_prior * 0.01):,.0f}). Lease liabilities of "
                  f"USD {lease_liabilities:,.0f} (2024: USD {lease_liabilities_prior:,.0f}) are measured at amortised cost "
                  f"using an incremental borrowing rate of 5.4%; interest of USD {lease_interest_current:,.0f} (2024: USD "
                  f"{lease_interest_prior:,.0f}) is included in finance costs and principal repayments of USD "
                  f"{lease_repayments:,.0f} were made during 2025 (2024: USD {prior_lease_repayments:,.0f}). The carrying "
                  f"amounts of financial liabilities by contractual maturity are: trade payables and accruals USD "
                  f"{_r(trade_payables + accruals):,.0f} (2024: USD {_r(trade_payables_prior + accruals_prior):,.0f}) "
                  f"within one year; bank borrowings USD {borrowings:,.0f} (2024: USD {borrowings_prior:,.0f}) in more "
                  f"than one year but not more than five years; and lease liabilities (undiscounted, including contractual "
                  f"interest) USD {lease_maturity_current['total']:,.0f} (2024: USD {lease_maturity_prior['total']:,.0f}), "
                  f"of which USD {lease_maturity_current['within_one_year']:,.0f} (2024: USD "
                  f"{lease_maturity_prior['within_one_year']:,.0f}) is within one year, USD "
                  f"{lease_maturity_current['one_to_five_years']:,.0f} (2024: USD "
                  f"{lease_maturity_prior['one_to_five_years']:,.0f}) is in more than one year but not more than five "
                  f"years and USD {lease_maturity_current['over_five_years']:,.0f} (2024: USD "
                  f"{lease_maturity_prior['over_five_years']:,.0f}) is in more than five years.")},
        {"note": 11, "title": "Share capital and retained earnings",
         "body": (f"Share capital of USD {share_capital:,.0f} (2024: USD {share_capital_prior:,.0f}) comprises fully "
                  f"paid ordinary shares. No shares were issued or repurchased during 2025 or 2024. Retained earnings "
                  f"increased from USD {opening_retained:,.0f} at 1 January 2025 to USD {retained_earnings:,.0f} at "
                  f"31 December 2025, reflecting the profit for the year of USD {profit_for_year:,.0f}. In 2024 retained "
                  f"earnings increased from USD {prior_opening_retained:,.0f} to USD {opening_retained:,.0f}, reflecting "
                  f"the profit for the year of USD {prior_pl['profit_for_year']:,.0f}. No dividends were declared or paid "
                  f"in 2025 or 2024 and no other movements in equity occurred.")},
        {"note": 12, "title": "Income tax",
         "body": (f"Income tax expense of USD {tax_expense:,.0f} (2024: USD {prior_pl['income_tax_expense']:,.0f}) "
                  f"comprises current tax of USD {tax_expense:,.0f} (2024: USD {prior_pl['income_tax_expense']:,.0f}). "
                  f"Current tax payable was USD {current_tax_payable:,.0f} (2024: USD {current_tax_payable_prior:,.0f}) "
                  f"and deferred tax liabilities were USD {deferred_tax:,.0f} (2024: USD {deferred_tax_prior:,.0f}). Tax "
                  f"paid during the year was USD {tax_paid:,.0f} (2024: USD {o['tax_paid']:,.0f}). The reconciliation of "
                  f"income tax expense to accounting profit is: profit before tax USD {profit_before_tax:,.0f} "
                  f"(2024: USD {prior_pl['profit_before_tax']:,.0f}); tax at the statutory rate of 20% USD "
                  f"{_r(profit_before_tax * 0.20):,.0f} (2024: USD {_r(prior_pl['profit_before_tax'] * 0.20):,.0f}); "
                  f"tax effect of non-deductible expenses and other differences USD "
                  f"{_r(tax_expense - profit_before_tax * 0.20):,.0f} (2024: USD "
                  f"{_r(prior_pl['income_tax_expense'] - prior_pl['profit_before_tax'] * 0.20):,.0f}); income tax "
                  f"expense USD {tax_expense:,.0f} (2024: USD {prior_pl['income_tax_expense']:,.0f}). The reconciliation "
                  f"is based on the draft accounting profit of USD {profit_before_tax:,.0f} before any adjustments; the "
                  f"current tax expense agrees to the 2025 tax computation (taxable profit USD {_r(tax_expense / 0.20):,.0f} "
                  f"at the statutory rate of 20%). No deferred tax was recognised or reversed in 2025 or 2024.")},
        {"note": 13, "title": "Employee benefits",
         "body": ("Employee benefits expense of USD 1,008,000 is included in operating expenses and comprises wages, "
                  "salaries and social security contributions. The company has no post-employment benefit plans or "
                  "share-based payment arrangements.")},
        {"note": 14, "title": "Related party transactions",
         "body": ("Key management personnel compensation recognised in operating expenses is USD 420,000.")},
        {"note": 15, "title": "Financial instruments and risk management",
         "body": (f"Financial assets measured at amortised cost comprise trade receivables of USD {receivables_current:,.0f} "
                  f"(2024: USD {receivables_prior:,.0f}) and cash and cash equivalents of USD {cash_current:,.0f} "
                  f"(2024: USD {cash_prior:,.0f}). Financial liabilities measured at amortised cost comprise trade payables "
                  f"of USD {trade_payables:,.0f} (2024: USD {trade_payables_prior:,.0f}), accruals of USD {accruals:,.0f} "
                  f"(2024: USD {accruals_prior:,.0f}), bank borrowings of USD {borrowings:,.0f} (2024: USD "
                  f"{borrowings_prior:,.0f}) and lease liabilities of USD {lease_liabilities:,.0f} (2024: USD "
                  f"{lease_liabilities_prior:,.0f}). Credit risk: the exposure is limited to the carrying amount of trade "
                  f"receivables and cash; no loss allowance was recognised. Liquidity risk: the company manages liquidity "
                  f"through operating cash flows and bank facilities; the contractual maturity of financial liabilities "
                  f"is presented in Note 10. Market risk: the company has no foreign currency exposure; interest rate "
                  f"risk arises on floating-rate bank borrowings and a 1% change in interest rates would change finance "
                  f"costs by USD {_r(borrowings * 0.01):,.0f} (2024: USD {_r(borrowings_prior * 0.01):,.0f}). No "
                  f"financial assets or liabilities are measured at fair value.")},
        {"note": 16, "title": "Leases",
         "body": (f"Lease liabilities of USD {lease_liabilities:,.0f} (2024: USD {lease_liabilities_prior:,.0f}) are "
                  f"measured at the present value of the remaining lease payments using an incremental borrowing rate of "
                  f"5.4%. The lease has a non-cancellable term ending 31 December 2037; annual principal instalments of "
                  f"USD 50,000 are payable on 20 December, together with interest at 5.4% per annum on the outstanding "
                  f"lease liability. During 2025 interest of USD {lease_interest_current:,.0f} (2024: USD "
                  f"{lease_interest_prior:,.0f}) was recognised in finance costs and paid, and principal instalments of "
                  f"USD {lease_repayments:,.0f} (2024: USD {prior_lease_repayments:,.0f}) were paid. The undiscounted "
                  f"contractual maturity of lease payments is: within one year USD {lease_maturity_current['within_one_year']:,.0f} "
                  f"(2024: USD {lease_maturity_prior['within_one_year']:,.0f}); more than one year but not more than five "
                  f"years USD {lease_maturity_current['one_to_five_years']:,.0f} (2024: USD "
                  f"{lease_maturity_prior['one_to_five_years']:,.0f}); more than five years USD "
                  f"{lease_maturity_current['over_five_years']:,.0f} (2024: USD {lease_maturity_prior['over_five_years']:,.0f}); "
                  f"total USD {lease_maturity_current['total']:,.0f} (2024: USD {lease_maturity_prior['total']:,.0f}).")},
        {"note": 17, "title": "Provisions and contingencies",
         "body": ("No provisions for liabilities, contingent liabilities or contingent assets were recognised or "
                  "disclosed at 31 December 2025 or 31 December 2024. No litigation, claims, restructuring or onerous "
                  "contracts were identified.")},
        {"note": 18, "title": "Subsequent events",
         "body": ("Board minutes dated 18 February 2026 record no adjusting or non-adjusting events after the reporting "
                  "period that require adjustment to or disclosure in the financial statements. No material uncertainty "
                  "related to going concern was identified.")},
        {"note": 19, "title": "Comparative information and opening balances",
         "body": ("Comparatives for 2024 are presented for the statement of financial position, profit or loss, statement "
                  "of cash flows and statement of changes in equity. The 2024 statement of cash flows and the 2024 "
                  "movements in equity are derived from the 2024 comparative statement of financial position and the 2024 "
                  "profit or loss. Source records for 1 January 2024 opening balances are not available; the following "
                  "opening balances have been used: cash and cash equivalents USD 1,780,000; trade receivables USD "
                  "3,200,000; inventories USD 1,600,000; prepayments USD 300,000; property, plant and equipment (net book "
                  "value) USD 2,980,000; trade payables USD 1,800,000; accruals USD 600,000; current tax payable USD "
                  "230,000; bank borrowings USD 2,100,000; lease liabilities USD 750,000. 2024 additions to property, "
                  "plant and equipment of USD 500,000 and 2024 tax paid of USD 300,000 are used in the 2024 statement "
                  "of cash flows. No dividends were paid and no other comprehensive income was recognised in 2024.")},
    ]

    # ---- Audit annotations (separate from the management notes) ----------
    audit_annotations = [
        {"note": 4, "title": "Revenue", "annotation": "EX-01 — Revenue cut-off: invoice INV-2025-0912 (USD 180,000) was recognised before control transferred on delivery on 3 January 2026. Proposed adjustment reverses revenue and trade receivables by USD 180,000.", "exception_ref": "EX-01", "workpaper": "WP-04"},
        {"note": 5, "title": "Property, plant and equipment", "annotation": "EX-04 — Unsupported PPE addition FA-2025-004 (USD 150,000; related depreciation USD 27,000) and EX-05 — depreciation miscalculation on FA-2021-003 (USD 3,600). Proposed adjustments remove the unsupported asset and correct depreciation.", "exception_ref": "EX-04, EX-05", "workpaper": "WP-06"},
        {"note": 8, "title": "Trade receivables", "annotation": "EX-01 reduces trade receivables by USD 180,000. IFRS 9 — no expected credit loss allowance is recognised and no ECL methodology is documented; measurement and disclosure matter carried to the IFRS compliance checklist.", "exception_ref": "EX-01", "workpaper": "WP-28"},
        {"note": 10, "title": "Bank borrowings and lease liabilities", "annotation": "IFRS 16 — the lease liability agrees to the roll-forward and the term (to 31 December 2037), IBR (5.4%) and maturity analysis are disclosed in Notes 10 and 16; the right-of-use asset (cost USD 750,000; accumulated depreciation USD 150,000; carrying amount USD 600,000) is not recognised or presented in the draft statement of financial position and IFRS 16.53 right-of-use asset disclosures are omitted; recognition and disclosure matter carried to the IFRS compliance checklist.", "exception_ref": "", "workpaper": "WP-41"},
        {"note": 13, "title": "Employee benefits", "annotation": "EX-06 — Ghost employee EMP-999 J. Doe in the payroll register (USD 12,000 gross / USD 9,600 net). The payroll GL journal was not provided (PBC-20 scope limitation, carried to RV-05).", "exception_ref": "EX-06", "workpaper": "WP-07"},
        {"note": 14, "title": "Related party transactions", "annotation": "EX-07 — The related party register records a management fee of USD 60,000 paid to Aurora Holdings Ltd (40% shareholder). Management's draft Note 14 discloses only KMP compensation of USD 420,000; a related party disclosure for the USD 60,000 fee is missing.", "exception_ref": "EX-07", "workpaper": "WP-08"},
        {"note": 15, "title": "Financial instruments and risk management", "annotation": "IFRS 7 — classes, credit risk, liquidity/maturity and interest rate sensitivity are now presented in Notes 10 and 15; no loss allowance is recognised (IFRS 9).", "exception_ref": "", "workpaper": "WP-09"},
        {"note": 19, "title": "Comparative information and opening balances", "annotation": "The 1 January 2024 opening balances used to derive the 2024 comparative cash flow statement and equity movements are an explicit assumption disclosed in Note 19; no 2023 source records exist in the synthetic dataset.", "exception_ref": "", "workpaper": "WP-09"},
    ]

    # ---- Articulation checks -------------------------------------------
    opening_2024_assets = (o["cash"] + o["trade_receivables"] + o["inventories"] + o["prepayments"]
                           + o["ppe_net"] + intangibles_prior)
    opening_2024_liabilities = (o["trade_payables"] + o["accruals"] + o["current_tax_payable"]
                                + o["borrowings"] + o["lease_liabilities"] + deferred_tax_prior)
    opening_2024_equity = share_capital_prior + prior_opening_retained
    checks = [
        {"name": "Trial balance debits equal credits",
         "passed": abs(sum(r["current_debit"] for r in tb) - sum(r["current_credit"] for r in tb)) <= MONEY,
         "detail": f"Debits {sum(r['current_debit'] for r in tb):,.2f}; credits {sum(r['current_credit'] for r in tb):,.2f}"},
        {"name": "Statement of financial position balances",
         "passed": abs(total_assets - total_equity_and_liabilities) <= MONEY,
         "detail": f"Assets {total_assets:,.2f}; equity and liabilities {total_equity_and_liabilities:,.2f}"},
        {"name": "Prior-year SFP balances",
         "passed": abs(total_assets_prior - total_equity_and_liabilities_prior) <= MONEY,
         "detail": f"Prior assets {total_assets_prior:,.2f}; prior equity and liabilities {total_equity_and_liabilities_prior:,.2f}"},
        {"name": "Opening balance sheet at 1 January 2024 balances",
         "passed": abs(opening_2024_assets - opening_2024_liabilities - opening_2024_equity) <= MONEY,
         "detail": (f"Assets {opening_2024_assets:,.2f}; liabilities {opening_2024_liabilities:,.2f}; "
                    f"equity {opening_2024_equity:,.2f}")},
        {"name": "Profit agrees to revenue less expenses",
         "passed": abs(profit_for_year - (revenue - cost_of_sales - operating_expenses - dep_amort
                                           - finance_costs - tax_expense)) <= MONEY,
         "detail": f"Profit for the year {profit_for_year:,.2f}"},
        {"name": "Retained earnings roll-forward",
         "passed": abs(retained_earnings - (opening_retained + profit_for_year)) <= MONEY,
         "detail": f"{opening_retained:,.2f} + {profit_for_year:,.2f} = {retained_earnings:,.2f}"},
        {"name": "Prior-year retained earnings roll-forward",
         "passed": abs(opening_retained - (prior_opening_retained + prior_pl["profit_for_year"])) <= MONEY,
         "detail": f"{prior_opening_retained:,.2f} + {prior_pl['profit_for_year']:,.2f} = {opening_retained:,.2f}"},
        {"name": "Cash flow closes to balance sheet cash",
         "passed": abs(closing_cash_calculated - cash_current) <= MONEY,
         "detail": f"Opening {opening_cash:,.2f} + movement {net_change_cash:,.2f} = {closing_cash_calculated:,.2f}; BS cash {cash_current:,.2f}"},
        {"name": "Prior-year cash flow closes to balance sheet cash",
         "passed": abs(prior_closing_cash - cash_prior) <= MONEY,
         "detail": (f"Opening {prior_opening_cash:,.2f} + movement {prior_net_change:,.2f} = {prior_closing_cash:,.2f}; "
                    f"BS cash {cash_prior:,.2f}")},
        {"name": "Prior-year P&L source reconciles",
         "passed": abs(prior_pl["listed_sum_check"] - prior_pl["profit_for_year"]) <= MONEY,
         "detail": f"Prior profit per line items {prior_pl['listed_sum_check']:,.2f}; derived prior profit {prior_pl['profit_for_year']:,.2f}"},
    ]

    return {
        "entity": engagement["client_name"] if engagement else "Synthetic client",
        "framework": engagement["framework"] if engagement else "IFRS Accounting Standards",
        "year_end": engagement["year_end"] if engagement else "2025-12-31",
        "currency": engagement["currency"] if engagement else "USD",
        "status": "Draft — subject to audit adjustments",
        "statement_of_financial_position": sfp,
        "profit_or_loss": profit_or_loss,
        "other_comprehensive_income": "No items of other comprehensive income were recognised in either year.",
        "changes_in_equity": changes_in_equity,
        "cash_flows": cash_flows,
        "notes": notes,
        "audit_annotations": audit_annotations,
        "key_figures": {
            "revenue": revenue, "gross_profit": gross_profit, "operating_profit": operating_profit,
            "profit_before_tax": profit_before_tax, "profit_for_year": profit_for_year,
            "total_assets": total_assets, "total_equity": total_equity,
            "total_liabilities": total_liabilities, "cash": cash_current,
            "net_cash_operating": net_cash_operating, "net_change_cash": net_change_cash,
        },
        "checks": checks,
        "all_checks_passed": all(c["passed"] for c in checks),
        "lease_disclosure": {
            "ibr": LEASE_IBR, "term_end": LEASE_TERM_END, "principal_instalment": LEASE_PRINCIPAL,
            "interest_2025": lease_interest_current, "interest_2024": lease_interest_prior,
            "bank_interest_2025": bank_interest_current, "bank_interest_2024": bank_interest_prior,
            "bank_rate_2025": BANK_RATE_2025, "bank_rate_2024": BANK_RATE_2024,
            "maturity_2025": lease_maturity_current, "maturity_2024": lease_maturity_prior,
            "schedule": lease_liability_schedule(),
            "rou_cost": ROU_COST, "rou_accumulated_depreciation": ROU_ACCUMULATED_DEPRECIATION,
            "rou_carrying": _r(ROU_COST - ROU_ACCUMULATED_DEPRECIATION),
        },
        "prepared_by": "Financial Reporting Agent (deterministic statements builder)",
    }
