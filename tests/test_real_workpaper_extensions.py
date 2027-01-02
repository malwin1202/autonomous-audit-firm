# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
import unittest

from app import real_analytics as ra


class RealWorkpaperExtensionTests(unittest.TestCase):
    def test_caption_specific_captions_and_procedures(self) -> None:
        cases = {
            "Provision for warranty": ("liability", "Provisions"),
            "Derivative financial asset": ("asset", "Derivatives"),
            "Investment in listed shares": ("asset", "Investments"),
            "GST payable": ("liability", "Indirect tax"),
            "Input tax receivable": ("asset", "Indirect tax"),
            "Investment property": ("asset", "Investment properties"),
            "Biological assets - livestock": ("asset", "Biological assets"),
            "Property development costs": ("asset", "Development properties"),
            "Contract asset - unbilled revenue": ("asset", "Contract assets"),
            "Client account funds": ("asset", "Client account funds"),
        }
        for name, (cls, expected) in cases.items():
            acc = {"name": name, "class": cls, "type_raw": cls.title(), "net": 1000.0}
            self.assertEqual(ra._caption_for_account(acc), expected, name)
        proc = ra._caption_specific_procedures("Provisions", [{"name": "Provision for warranty"}], 1000.0)
        self.assertTrue(any("provision schedule" in p["result"].lower() for p in proc))
        proc_d = ra._caption_specific_procedures("Derivatives", [{"name": "Interest rate swap"}], 500.0)
        self.assertTrue(any("hedge documentation" in p["result"].lower() for p in proc_d))
        proc_inv = ra._caption_specific_procedures("Inventories", [{"name": "Finished goods"}], 20000.0)
        self.assertTrue(any("net realisable value" in p["result"].lower() for p in proc_inv))
        proc_tax = ra._caption_specific_procedures("Indirect tax", [{"name": "GST payable"}], 800.0)
        self.assertTrue(any("indirect tax returns" in p["result"].lower() for p in proc_tax))
        proc_opex = ra._caption_specific_procedures("Operating expenses", [{"name": "Operating expenses", "net": 60000.0}], 60000.0)
        self.assertTrue(any("by-nature" in p["result"].lower() or "by nature" in p["result"].lower() for p in proc_opex))
        proc_rev = ra._caption_specific_procedures("Revenue", [{"name": "Revenue"}], 200000.0)
        self.assertTrue(any("ifrs 15" in (p["name"] + " " + p["result"]).lower() for p in proc_rev))
        proc_pay = ra._caption_specific_procedures("Trade and other payables", [{"name": "Trade payables"}], 40000.0)
        self.assertTrue(any("unrecorded liabilities" in (p["name"] + " " + p["result"]).lower() for p in proc_pay))
        proc_tax = ra._caption_specific_procedures(
            "Income tax expense", [{"name": "Income tax expense"}], 5000.0,
            tax_reconciliation={"available": True, "expected_tax": 4000.0, "actual_tax_expense": 5000.0,
                                "difference": 1000.0, "statutory_rate_pct": 20.0, "profit_before_tax": 20000.0,
                                "effective_tax_rate_pct": 25.0, "status": "Difference"},
            deferred_tax={"available": True, "items_count": 2, "rate_pct": 20.0, "dta_total": 100.0,
                          "dtl_total": 500.0, "net": -400.0, "status": "Net deferred tax liability"},
        )
        self.assertTrue(any("expected tax" in p["result"].lower() for p in proc_tax))
        self.assertTrue(any("deferred tax" in p["result"].lower() for p in proc_tax))
        for caption, needle in (("Investment properties", "valuation"), ("Biological assets", "biological"),
                                ("Development properties", "development"), ("Contract liabilities", "onerous"),
                                ("Client account funds", "segregation")):
            proc = ra._caption_specific_procedures(caption, [{"name": caption}], 1000.0)
            self.assertTrue(any(needle in (p["name"] + " " + p["result"]).lower() for p in proc), caption)

    def test_materiality_update_assessment(self) -> None:
        kf = {"revenue": 1000.0}
        tb = {"accounts": []}
        base = ra._materiality(tb, kf, {"performance_pct": 0.75, "trivial_pct": 0.05})
        self.assertTrue(base["available"])
        self.assertFalse(base["update_assessment"]["available"])
        within = ra._materiality(tb, kf, {"performance_pct": 0.75, "trivial_pct": 0.05,
                                          "planning_benchmark_amount": 1200.0})
        upd = within["update_assessment"]
        self.assertTrue(upd["available"])
        self.assertTrue(upd["within_threshold"])
        self.assertEqual(upd["status"], "No revision")
        self.assertAlmostEqual(upd["planning_overall"], 12.0, places=2)
        self.assertAlmostEqual(upd["applied_overall"], 12.0, places=2)
        outside = ra._materiality(tb, kf, {"performance_pct": 0.75, "trivial_pct": 0.05,
                                           "planning_benchmark_amount": 1250.0})
        upd2 = outside["update_assessment"]
        self.assertFalse(upd2["within_threshold"])
        self.assertEqual(upd2["status"], "Revision indicated")
        self.assertAlmostEqual(upd2["applied_overall"], 10.0, places=2)
        norm = ra._normalise_settings({"planning_benchmark_amount": "1200"})
        self.assertEqual(norm["planning_benchmark_amount"], 1200.0)
        with self.assertRaises(ValueError):
            ra._normalise_settings({"planning_benchmark_amount": 0})

    def test_specialised_schedules_parse_and_build_workpapers(self) -> None:
        tables = [
            {"upload": {"filename": "property_development_projects.xlsx"}, "sheet": "Projects",
             "headers": ["Project", "Budget Cost", "Costs Incurred", "Progress %", "Transaction Price", "Billings"],
             "rows": [["Project A", "1000", "400", "50%", "1500", "600"],
                      ["Project B", "800", "900", "80%", "700", "500"]]},
            {"upload": {"filename": "biological_assets.xlsx"}, "sheet": "Livestock",
             "headers": ["Category", "Count", "Unit Fair Value", "Prior Fair Value"],
             "rows": [["Layer hens", "100", "12.5", "1000"]]},
            {"upload": {"filename": "investment_properties.xlsx"}, "sheet": "Investment properties",
             "headers": ["Property", "Valuation", "Prior Valuation", "Rental Income", "Model", "Cap Rate"],
             "rows": [["Office unit", "2000000", "1900000", "100000", "Fair value", "5"]]},
            {"upload": {"filename": "client_accounts.xlsx"}, "sheet": "Client ledger",
             "headers": ["Client", "Bank Balance", "Client Ledger"],
             "rows": [["Client A", "5000", "5000"], ["Client B", "2000", "1800"]]},
        ]
        sp = ra._parse_specialised_schedules(tables)
        self.assertEqual(len(sp["projects"]), 2)
        self.assertEqual(sp["projects"][0]["progress_pct"], 50.0)
        self.assertEqual(sp["projects"][0]["revenue_recognised"], 750.0)
        self.assertEqual(sp["projects"][0]["over_under_billing"], -150.0)
        self.assertTrue(sp["projects"][1]["flags"])
        self.assertTrue(any("onerous" in f.lower() for f in sp["projects"][1]["flags"]))
        self.assertEqual(sp["projects"][1]["total_contract_loss_indicator"], 100.0)
        self.assertEqual(sp["projects"][1]["remaining_onerous_provision"], 0.0)
        self.assertEqual(sp["projects"][0]["expected_contract_asset"], 150.0)
        self.assertEqual(sp["biological_assets"][0]["fair_value"], 1250.0)
        self.assertEqual(sp["biological_assets"][0]["change"], 250.0)
        self.assertEqual(sp["investment_properties"][0]["yield_pct"], 5.0)
        self.assertEqual(sp["investment_properties"][0]["cap_rate_pct"], 5.0)
        self.assertEqual(sp["investment_properties"][0]["income_cap_valuation"], 2000000.0)
        self.assertFalse(sp["investment_properties"][0]["flags"])
        self.assertEqual(sp["client_accounts"][1]["status"], "Difference")
        self.assertEqual(sp["client_accounts"][1]["difference"], 200.0)
        wps = ra._specialised_schedule_workpapers("Test Co", "FY2025", sp)
        titles = [w["title"] for w in wps]
        self.assertIn("Development and construction contract schedule", titles)
        self.assertIn("Biological assets valuation schedule", titles)
        self.assertIn("Investment properties valuation schedule", titles)
        self.assertIn("Client account reconciliation", titles)
        self.assertEqual(next(w for w in wps if w["title"] == "Client account reconciliation")["status"], "Exception noted")

    def test_supplementary_schedules_parse_and_build_workpapers(self) -> None:
        tables = [
            {"upload": {"filename": "tax_computation.xlsx"}, "sheet": "Tax",
             "headers": ["Description", "Amount", "Type"],
             "rows": [["Profit before tax", "1608275", "base"], ["Permanent differences", "28345", "permanent"],
                      ["Taxable profit", "1750000", "total"], ["Tax at 20%", "350000", "tax"]]},
            {"upload": {"filename": "indirect_tax_return.xlsx"}, "sheet": "Returns",
             "headers": ["Period", "Taxable Supplies", "Output Tax", "Input Tax", "Tax Payable", "Tax Paid"],
             "rows": [["Q1", "100000", "10000", "4000", "6000", "6000"],
                      ["Q2", "120000", "12000", "5000", "7000", "6500"]]},
            {"upload": {"filename": "ifrs15_contracts.xlsx"}, "sheet": "Contracts",
             "headers": ["Contract", "Transaction Price", "Revenue Recognised", "Billings", "Contract Asset",
                         "Contract Liability", "Remaining Performance Obligation"],
             "rows": [["C1", "1000", "400", "300", "100", "", "500"],
                      ["C2", "2000", "200", "500", "", "250", "800"]]},
            {"upload": {"filename": "group_reporting_pack.xlsx"}, "sheet": "Components",
             "headers": ["Entity", "Component Materiality", "Reporting Pack", "Component Auditor", "Notes", "Conclusion"],
             "rows": [["Sub A", "100000", "Received", "Auditor X", "", "Unmodified"],
                      ["Sub B", "50000", "Pending", "", "", "Qualified opinion"]]},
        ]
        sch = ra._parse_supplementary_schedules(tables)
        self.assertEqual(len(sch["tax_computation"]), 4)
        self.assertEqual(len(sch["indirect_tax"]), 2)
        self.assertTrue(sch["indirect_tax"][1]["flags"])
        self.assertEqual(len(sch["revenue_contracts"]), 2)
        self.assertTrue(sch["revenue_contracts"][1]["flags"])
        self.assertEqual(sch["revenue_contracts"][0]["remaining_performance_obligation"], 500.0)
        self.assertEqual(len(sch["group_components"]), 2)
        self.assertTrue(sch["group_components"][1]["flags"])
        self.assertEqual(sch["group_components"][1]["conclusion"], "Qualified opinion")
        wps = ra._supplementary_schedule_workpapers(
            "Test Co", "FY2025", sch,
            tax_reconciliation={"available": True, "expected_tax": 321655.0, "actual_tax_expense": 350000.0,
                                "difference": 28345.0, "statutory_rate_pct": 20.0, "profit_before_tax": 1608275.0,
                                "effective_tax_rate_pct": 21.8, "status": "Difference"},
            deferred_tax={"available": True, "items_count": 2, "rate_pct": 20.0, "dta_total": 0.0,
                          "dtl_total": 200000.0, "net": -200000.0},
            tb={"accounts": [{"name": "GST payable", "class": "liability", "net": -500.0}]},
        )
        titles = [w["title"] for w in wps]
        for title in ("Tax computation schedule", "Indirect tax reconciliation",
                      "Revenue contracts and contract balances schedule", "Group component reporting pack tracker"):
            self.assertIn(title, titles)
        self.assertEqual(next(w for w in wps if w["title"] == "Indirect tax reconciliation")["status"], "Exception noted")
        self.assertEqual(next(w for w in wps if w["title"] == "Revenue contracts and contract balances schedule")["status"], "Exception noted")
        self.assertEqual(next(w for w in wps if w["title"] == "Group component reporting pack tracker")["status"], "Exception noted")
        self.assertEqual(sch["indirect_tax"][0]["implied_rate_pct"], 10.0)
        ind_wp = next(w for w in wps if w["title"] == "Indirect tax reconciliation")
        self.assertTrue(any("trial balance" in p["name"].lower() for p in ind_wp["procedures"]))
        self.assertTrue(any(p["name"] == "Agree indirect tax schedule to trial balance" and p["status"] == "Passed"
                            for p in ind_wp["procedures"]))

    def test_control_schedules_parse_and_build_workpapers(self) -> None:
        tables = [
            {"upload": {"filename": "share_capital_dividends.xlsx"}, "sheet": "Equity",
             "headers": ["Item", "Amount", "Shares", "Price", "Date"],
             "rows": [["Share capital", "100000", "", "", ""], ["Dividends paid", "50000", "", "", "2025-06-30"],
                      ["Warrants", "", "", "", ""]]},
            {"upload": {"filename": "loan_facilities_covenants.xlsx"}, "sheet": "Facilities",
             "headers": ["Facility", "Facility Limit", "Drawn", "Interest Rate", "Maturity",
                         "Covenant Requirement", "Covenant Actual"],
             "rows": [["Term loan A", "1000000", "600000", "5.5", "2030-01-01", "100000", "150000"],
                      ["Revolving B", "500000", "550000", "4.0", "2028-01-01", "50000", "40000"]]},
            {"upload": {"filename": "invoice_register.xlsx"}, "sheet": "Invoices",
             "headers": ["Invoice No", "Supplier", "Amount", "Date", "Approved", "PO", "GRN", "Payment Status"],
             "rows": [["INV-1", "Vendor A", "1000", "2025-01-01", "Yes", "PO-1", "GRN-1", "Paid"],
                      ["INV-1", "Vendor A", "1000", "2025-01-02", "Yes", "PO-1", "GRN-1", "Paid"],
                      ["INV-2", "Vendor B", "500", "", "No", "", "", "Unpaid"]]},
        ]
        sp = ra._parse_control_schedules(tables)
        self.assertEqual(len(sp["equity"]), 3)
        self.assertTrue(sp["equity"][2]["flags"])
        self.assertEqual(len(sp["borrowings"]), 2)
        self.assertEqual(sp["borrowings"][0]["undrawn"], 400000.0)
        self.assertEqual(sp["borrowings"][0]["covenant_headroom"], 50000.0)
        self.assertTrue(sp["borrowings"][1]["flags"])
        self.assertEqual(len(sp["vouchers"]), 3)
        self.assertTrue(sp["vouchers"][1]["flags"])
        self.assertTrue(sp["vouchers"][2]["flags"])
        wps = ra._control_schedule_workpapers("Test Co", "FY2025", sp)
        titles = [w["title"] for w in wps]
        self.assertIn("Equity, reserves, warrants and dividends schedule", titles)
        self.assertIn("Borrowings and covenant compliance schedule", titles)
        self.assertIn("Voucher testing exceptions", titles)
        self.assertEqual(next(w for w in wps if w["title"] == "Voucher testing exceptions")["status"], "Exception noted")
        self.assertEqual(len(next(w for w in wps if w["title"] == "Voucher testing exceptions")["lead"]), 2)

    def test_financial_schedules_parse_and_build_workpapers(self) -> None:
        tables = [
            {"upload": {"filename": "investment_schedule.xlsx"}, "sheet": "Investments",
             "headers": ["Investment", "Classification", "Cost", "Fair Value", "Ownership %", "Prior Fair Value"],
             "rows": [["Bond A", "Amortised cost", "1000", "980", "", "1000"],
                      ["Equity B", "FVTPL", "500", "700", "10", "600"]]},
            {"upload": {"filename": "bank_accounts_fixed_deposits.xlsx"}, "sheet": "Bank",
             "headers": ["Account", "Account Type", "Balance", "Currency", "Maturity Days", "Restricted", "Reconciled"],
             "rows": [["Bank current", "Cash and bank", "10000", "USD", "", "No", "Yes"],
                      ["Fixed deposit 6m", "Cash equivalents", "5000", "USD", "180", "No", "Yes"],
                      ["Petty cash", "Petty cash", "200", "USD", "", "No", "Yes"]]},
            {"upload": {"filename": "inventory_listing.xlsx"}, "sheet": "Inventory",
             "headers": ["Item", "Quantity", "Counted Quantity", "Unit Cost", "NRV per Unit", "Carrying Value"],
             "rows": [["Item 1", "100", "95", "10", "8", "1000"],
                      ["Item 2", "50", "50", "20", "25", "1000"]]},
            {"upload": {"filename": "payroll_register.xlsx"}, "sheet": "Payroll",
             "headers": ["Employee ID", "Department", "Gross Pay", "Tax Withheld", "Net Pay", "Bank Account"],
             "rows": [["E1", "Ops", "1000", "100", "900", "123"],
                      ["E2", "Ops", "2000", "200", "1800", "123"],
                      ["E3", "Fin", "1500", "150", "1300", ""]]},
            {"upload": {"filename": "tax_provision_rollforward.xlsx"}, "sheet": "Tax status",
             "headers": ["Year", "Opening Provision", "Current Charge", "Tax Paid", "Closing Provision",
                         "Assessment", "Over Under Provision"],
             "rows": [["2024", "100", "50", "40", "110", "110", "0"],
                      ["2025", "110", "60", "50", "130", "140", "0"]]},
        ]
        sp = ra._parse_financial_schedules(tables)
        self.assertEqual(len(sp["investments"]), 2)
        self.assertTrue(sp["investments"][0]["flags"])
        self.assertEqual(sp["cash"][1]["flags"], ["Fixed deposit maturity over 90 days classified as cash equivalent"])
        self.assertEqual(sp["inventory"][0]["write_down"], 200.0)
        self.assertTrue(sp["inventory"][0]["flags"])
        self.assertEqual(len(sp["payroll"]), 3)
        self.assertTrue(any("shared" in f.lower() for f in sp["payroll"][0]["flags"]))
        self.assertTrue(sp["payroll"][2]["flags"])
        self.assertTrue(sp["tax_status"][1]["flags"])
        wps = ra._financial_schedule_workpapers("Test Co", "FY2025", sp)
        titles = [w["title"] for w in wps]
        for title in ("Investments and financial assets schedule", "Cash, bank and fixed deposits schedule",
                      "Inventory count and valuation schedule", "Payroll register analysis",
                      "Tax provision roll-forward schedule"):
            self.assertIn(title, titles)
        self.assertEqual(next(w for w in wps if w["title"] == "Payroll register analysis")["status"], "Exception noted")
        self.assertEqual(next(w for w in wps if w["title"] == "Tax provision roll-forward schedule")["status"], "Exception noted")

    def test_governance_schedules_parse_and_build_workpapers(self) -> None:
        tables = [
            {"upload": {"filename": "provisions_schedule.xlsx"}, "sheet": "Provisions",
             "headers": ["Provision", "Opening", "Additions", "Utilised", "Reversals", "Closing", "Discount Rate", "Probability"],
             "rows": [["Warranty", "100", "50", "20", "5", "125", "5%", "Probable"],
                      ["Restoration", "200", "30", "10", "0", "210", "6%", "Probable"]]},
            {"upload": {"filename": "related_party_transactions.xlsx"}, "sheet": "Related parties",
             "headers": ["Party", "Relationship", "Transaction Type", "Amount", "Terms", "Arm's Length"],
             "rows": [["Aurora Holdings", "Shareholder", "Management fee", "60000", "30 days", "Yes"],
                      ["Director A", "", "Loan", "10000", "", "No"]]},
            {"upload": {"filename": "fixed_asset_register.xlsx"}, "sheet": "PPE movement",
             "headers": ["Asset Class", "Opening Cost", "Additions", "Disposals", "Closing Cost",
                         "Depreciation Charge", "Closing Accumulated Depreciation", "Net Book Value",
                         "Useful Life", "Residual Value"],
             "rows": [["Plant", "100000", "20000", "5000", "115000", "10000", "40000", "75000", "10 years", "5000"],
                      ["Office equipment", "20000", "0", "0", "25000", "2000", "8000", "17000", "", "1000"]]},
        ]
        sp = ra._parse_governance_schedules(tables)
        self.assertEqual(len(sp["provisions"]), 2)
        self.assertEqual(sp["provisions"][0]["expected_closing"], 125.0)
        self.assertTrue(sp["provisions"][1]["flags"])
        self.assertEqual(len(sp["related_parties"]), 2)
        self.assertTrue(sp["related_parties"][1]["flags"])
        self.assertEqual(len(sp["ppe_movements"]), 2)
        self.assertTrue(sp["ppe_movements"][1]["flags"])
        self.assertEqual(sp["ppe_movements"][0]["expected_nbv"], 75000.0)
        wps = ra._governance_schedule_workpapers("Test Co", "FY2025", sp)
        titles = [w["title"] for w in wps]
        for title in ("Provisions roll-forward schedule", "Related party transactions and balances schedule",
                      "PPE movement and useful life schedule"):
            self.assertIn(title, titles)
        self.assertEqual(next(w for w in wps if w["title"] == "Provisions roll-forward schedule")["status"], "Exception noted")
        self.assertEqual(next(w for w in wps if w["title"] == "Related party transactions and balances schedule")["status"], "Exception noted")
        self.assertEqual(next(w for w in wps if w["title"] == "PPE movement and useful life schedule")["status"], "Exception noted")

    def test_instrument_schedules_parse_and_build_workpapers(self) -> None:
        tables = [
            {"upload": {"filename": "derivative_hedging_schedule.xlsx"}, "sheet": "Derivatives",
             "headers": ["Instrument", "Notional", "Fair Value", "Maturity", "Hedge Relationship",
                         "Effectiveness %", "Counterparty", "Hedge Gain Loss", "Hedged Item Gain Loss"],
             "rows": [["Interest rate swap", "1000000", "25000", "2030-01-01", "Cash flow hedge", "95", "Bank A", "500", "-520"],
                      ["FX forward", "500000", "-10000", "2027-06-30", "", "70", "Bank B", "300", "-100"]]},
            {"upload": {"filename": "share_based_payments_warrants.xlsx"}, "sheet": "SBP",
             "headers": ["Award", "Grant Date", "Vesting Period", "Units", "Exercise Price", "Fair Value",
                         "Share Price", "Volatility %", "Risk-Free Rate %", "Expected Term", "Dividend Yield %",
                         "Expense", "Unrecognised", "Settlement"],
             "rows": [["ESOP 2025", "2025-01-01", "3 years", "10000", "2.50", "", "10", "30", "4", "3", "0", "12000", "8000", "Equity"],
                      ["Warrants 2024", "2024-06-01", "", "5000", "", "0.80", "", "", "", "", "", "0", "0", ""]]},
            {"upload": {"filename": "credit_notes_2025.xlsx"}, "sheet": "Credit notes",
             "headers": ["Credit Note No", "Invoice No", "Date", "Customer", "Amount", "Reason", "Approved", "Posted"],
             "rows": [["CN-1", "INV-1", "2025-07-01", "Cust A", "500", "Return", "Yes", "Yes"],
                      ["CN-1", "INV-2", "2025-08-01", "Cust B", "300", "", "No", "No"]]},
            {"upload": {"filename": "sales_transactions_2025.xlsx"}, "sheet": "Sales",
             "headers": ["Invoice No", "Date", "Customer", "Revenue Amount", "Delivery Date",
                         "Recognition Date", "Contract ID"],
             "rows": [["INV-1", "2025-12-20", "Cust A", "1000", "2025-12-28", "2025-12-27", "C-1"],
                      ["INV-2", "2025-12-30", "Cust B", "2000", "2025-12-31", "2025-12-31", "C-2"]]},
        ]
        sp = ra._parse_instrument_schedules(tables)
        self.assertEqual(len(sp["derivatives"]), 2)
        self.assertTrue(sp["derivatives"][1]["flags"])
        self.assertAlmostEqual(sp["derivatives"][0]["dollar_offset_pct"], 96.15, places=2)
        self.assertEqual(sp["derivatives"][0]["hedge_offset_direction"], "Opposite")
        self.assertEqual(sp["derivatives"][1]["dollar_offset_pct"], -100.0)
        self.assertEqual(sp["derivatives"][1]["hedge_offset_direction"], "Opposite")
        self.assertEqual(len(sp["share_based"]), 2)
        self.assertTrue(sp["share_based"][1]["flags"])
        self.assertIn("Black-Scholes", sp["share_based"][0]["valuation_basis"])
        self.assertGreater(sp["share_based"][0]["fair_value"], 0.0)
        self.assertEqual(len(sp["credit_notes"]), 2)
        self.assertTrue(sp["credit_notes"][1]["flags"])
        self.assertEqual(len(sp["revenue_transactions"]), 2)
        self.assertTrue(sp["revenue_transactions"][0]["flags"])
        wps = ra._instrument_schedule_workpapers("Test Co", "FY2025", sp)
        titles = [w["title"] for w in wps]
        for title in ("Derivatives and hedge documentation schedule", "Share-based payments and warrants schedule",
                      "Revenue transaction testing", "Credit notes and returns testing"):
            self.assertIn(title, titles)
        self.assertEqual(next(w for w in wps if w["title"] == "Derivatives and hedge documentation schedule")["status"], "Exception noted")
        self.assertEqual(next(w for w in wps if w["title"] == "Share-based payments and warrants schedule")["status"], "Exception noted")
        self.assertEqual(next(w for w in wps if w["title"] == "Revenue transaction testing")["status"], "Exception noted")

    def test_planning_and_completion_schedules_remain_separate(self) -> None:
        tables = [
            {"upload": {"filename": "service_organisation_schedule.xlsx"}, "sheet": "Service org",
             "headers": ["Provider", "Report Type", "Period", "Opinion", "CUEC", "Exceptions"],
             "rows": [["Cloud ERP Hosting", "SOC 1 Type 2", "2025-01-01 to 2025-12-31", "Unmodified",
                       "CUEC-1 user access review", "None"],
                      ["Payroll Bureau", "SOC 2", "2025", "", "", "Qualified opinion on availability"]]},
            {"upload": {"filename": "functional_currency_assessment.xlsx"}, "sheet": "Functional currency",
             "headers": ["Entity", "Functional Currency", "Revenue Currency", "Cost Currency", "Financing Currency", "Basis"],
             "rows": [["Parent", "USD", "USD", "USD", "USD", "Sales and costs denominated in USD"]]},
            {"upload": {"filename": "planning_procedures_tracker.xlsx"}, "sheet": "Planning tracker",
             "headers": ["Area", "Assessment", "Status", "Owner", "Evidence"],
             "rows": [["Management override", "Journal entry testing plan", "Completed", "Audit Manager", "WP-13"],
                      ["Unpredictable test", "Inventory count surprise", "Pending", "", ""]]},
            {"upload": {"filename": "predecessor_auditor_tracker.xlsx"}, "sheet": "Initial engagement",
             "headers": ["Item", "Status", "Owner", "Date", "Notes"],
             "rows": [["Obtain professional clearance", "Completed", "Partner", "2025-12-01", "Cleared"],
                      ["Review opening balances", "Pending", "Senior", "", ""]]},
            {"upload": {"filename": "completion_clearance_queries.xlsx"}, "sheet": "Clearance",
             "headers": ["Reference", "Subject", "Response", "Status", "Owner", "Date"],
             "rows": [["TQ-01", "Revenue cut-off", "Concluded no adjustment", "Cleared", "Partner", "2026-03-10"],
                      ["TQ-02", "Lease IBR", "", "Open", "Senior", ""]]},
            {"upload": {"filename": "consultation_memo.xlsx"}, "sheet": "Consultation",
             "headers": ["Issue", "Panel Member", "Points Considered", "Consultation Response", "Conclusion", "Status",
                         "Engagement Partner", "EQCR Partner", "Independence Confirmation"],
             "rows": [["Modified opinion for component", "Partner A", "Reviewed evidence", "Concur with modified opinion",
                       "Obtain additional evidence", "Signed", "Partner EP", "Partner EQCR", "Confirmed"],
                      ["Going concern uncertainty", "", "Review forecast", "", "Pending", "Open", "", "", ""]]},
            {"upload": {"filename": "completion_release_tracker.xlsx"}, "sheet": "Release FS",
             "headers": ["Item", "Owner", "Status", "Date", "Notes"],
             "rows": [["Release FS to management", "Partner", "Completed", "2026-04-01", "Sent"],
                      ["RDIC", "Partner", "Pending", "", ""]]},
        ]
        sp = ra._parse_planning_completion_schedules(tables)
        self.assertEqual(len(sp["planning_service_org"]), 2)
        self.assertTrue(sp["planning_service_org"][1]["flags"])
        self.assertEqual(len(sp["planning_functional_currency"]), 1)
        self.assertEqual(len(sp["planning_risk_tracker"]), 2)
        self.assertTrue(sp["planning_risk_tracker"][1]["flags"])
        self.assertEqual(len(sp["planning_predecessor"]), 2)
        self.assertTrue(sp["planning_predecessor"][1]["flags"])
        self.assertEqual(len(sp["completion_clearance"]), 4)
        self.assertFalse(sp["completion_clearance"][0]["flags"])
        self.assertTrue(sp["completion_clearance"][1]["flags"])
        self.assertFalse(sp["completion_clearance"][2]["flags"])
        self.assertTrue(sp["completion_clearance"][3]["flags"])
        self.assertEqual(sp["completion_clearance"][2]["panel_member"], "Partner A")
        self.assertEqual(sp["completion_clearance"][2]["independence_confirmation"], "Confirmed")
        self.assertEqual(len(sp["completion_release"]), 2)
        self.assertTrue(sp["completion_release"][1]["flags"])
        wps = ra._planning_completion_workpapers("Test Co", "FY2025", sp)
        planning = [w for w in wps if w.get("stage") == "Planning"]
        completion = [w for w in wps if w.get("stage") == "Completion"]
        self.assertEqual(len(planning), 4)
        self.assertEqual(len(completion), 2)
        completion_titles = {w["title"] for w in completion}
        self.assertIn("Completion - Clearance and technical query tracker", completion_titles)
        self.assertIn("Completion - Release, RDIC, billing and annual report review tracker", completion_titles)
        self.assertTrue(all(w["title"].startswith("Planning - ") for w in planning))
        self.assertTrue(all(w["title"].startswith("Completion - ") for w in completion))
        self.assertTrue(all("- Planning - " in w["name"] for w in planning))
        self.assertTrue(all("- Completion - " in w["name"] for w in completion))

    def test_support_schedules_unrecorded_liabilities_and_opex_by_nature(self) -> None:
        tables = [
            {"upload": {"filename": "subsequent_payments_2026.xlsx"}, "sheet": "Subsequent payments",
             "headers": ["Supplier", "Invoice No", "Invoice Date", "Payment Date", "Amount", "Recorded", "GRN"],
             "rows": [["Vendor A", "INV-1", "2025-12-20", "2026-01-10", "5000", "No", ""],
                      ["Vendor B", "INV-2", "2025-12-15", "2026-01-15", "3000", "Yes", "GRN-1"]]},
            {"upload": {"filename": "operating_expenses_by_nature.xlsx"}, "sheet": "Opex",
             "headers": ["Expense", "Current", "Prior", "Budget", "Notes"],
             "rows": [["Staff costs", "100000", "80000", "95000", ""],
                      ["Professional fees", "30000", "25000", "35000", ""]]},
        ]
        sp = ra._parse_support_schedules(tables)
        self.assertEqual(len(sp["unrecorded_liabilities"]), 2)
        self.assertTrue(sp["unrecorded_liabilities"][0]["flags"])
        self.assertFalse(sp["unrecorded_liabilities"][1]["flags"])
        self.assertEqual(len(sp["opex_by_nature"]), 2)
        self.assertTrue(sp["opex_by_nature"][0]["flags"])
        wps = ra._support_schedule_workpapers("Test Co", "FY2025", sp)
        titles = [w["title"] for w in wps]
        self.assertIn("Unrecorded liabilities and subsequent payments testing", titles)
        self.assertIn("Operating expenses by nature and variance analysis", titles)
        self.assertEqual(next(w for w in wps if w["title"] == "Unrecorded liabilities and subsequent payments testing")["status"], "Exception noted")
        self.assertEqual(next(w for w in wps if w["title"] == "Operating expenses by nature and variance analysis")["status"], "Exception noted")

    def test_other_income_and_group_workpapers_generated(self) -> None:
        tb = {
            "file": "tb.csv",
            "rows": 8,
            "accounts": [
                {"code": "4000", "name": "Revenue", "class": "income", "net": -200000.0},
                {"code": "4100", "name": "Interest income", "class": "other_income", "net": -3000.0},
                {"code": "5000", "name": "Cost of sales", "class": "cogs", "net": 50000.0},
                {"code": "6000", "name": "Operating expenses", "class": "expense", "net": 40000.0},
                {"code": "7000", "name": "Finance costs", "class": "finance", "net": 5000.0},
                {"code": "8000", "name": "Income tax expense", "class": "tax", "net": 5000.0},
            ],
        }
        statements = {
            "available": True,
            "sfp": {
                "assets": {"non_current": [], "current": []},
                "liabilities": {"non_current": [], "current": []},
                "equity": {"items": []},
                "assets_total": 0.0, "liabilities_total": 0.0, "equity_total": 0.0,
            },
            "pl": {
                "revenue": 200000.0, "other_income": 3000.0, "cost_of_sales": 50000.0,
                "operating_expenses": 40000.0, "depreciation_amortisation": 0.0,
                "finance_costs": 5000.0, "tax_expense": 5000.0,
                "profit_before_tax": 103000.0, "profit_for_year": 98000.0,
            },
        }
        consolidation = {
            "available": True, "parent": "Parent Ltd", "entity_count": 1,
            "entities": [{"entity": "Parent Ltd", "role": "parent", "ownership_pct": 100.0,
                          "effective_ownership_pct": 100.0, "functional_currency": "USD",
                          "net_assets": 50000.0, "profit": 98000.0, "goodwill": 0.0, "file": "tb.csv"}],
            "associates": {"available": False, "count": 0, "total_carrying": 0.0},
            "fx": {"cta_total": 0.0, "presentation_currency": "USD"},
            "nci": {"total": 0.0}, "goodwill": {"total": 0.0, "posted_total": 0.0},
            "eliminations": {"rows": 0, "balanced": True},
        }
        wps = ra._build_workpapers(
            "Test Co", "FY2025", tb, None, None, {"available": False, "difference_count": 0},
            {"available": False}, {"available": False}, {"available": False}, [], statements, [],
            consolidation=consolidation,
        )
        names = [w["title"] for w in wps]
        self.assertIn("Other income", names)
        self.assertIn("Group audit scoping and consolidation review", names)
        oi = next(w for w in wps if w["title"] == "Other income")
        self.assertEqual(oi["fs_amount"], 3000.0)
        self.assertTrue(any("composition" in p["name"].lower() for p in oi["procedures"]))
        grp = next(w for w in wps if w["title"] == "Group audit scoping and consolidation review")
        self.assertEqual(grp["lead"][0]["entity"], "Parent Ltd")
        self.assertTrue(any("component auditor" in p["name"].lower() for p in grp["procedures"]))


    def test_support_recorded_status_controlled_vocabulary(self) -> None:
        recorded_ok = ("Yes", "Recorded", "Accrued", "Recognised", "Recognized", "Recorded in books", "Done", "Booked")
        recorded_bad = ("No", "n", "Not recorded", "Unrecorded", "False")
        rows = []
        for i, val in enumerate(recorded_ok + recorded_bad):
            rows.append([f"V{i}", f"INV-{i}", "2025-12-20", "2026-01-10", "100", val, "GRN"])
        rows.append(["V-unknown", "INV-U", "2025-12-20", "2026-01-10", "100", "Pending review", "GRN"])
        rows.append(["V-blank", "INV-B", "2025-12-20", "2026-01-10", "100", "", "GRN"])
        tbl = {"upload": {"filename": "subsequent_payments_2026.xlsx"}, "sheet": "Subsequent payments",
               "headers": ["Supplier", "Invoice No", "Invoice Date", "Payment Date", "Amount", "Recorded", "GRN"],
               "rows": rows}
        sp = ra._parse_support_schedules([tbl])
        ul = sp["unrecorded_liabilities"]
        n_ok = len(recorded_ok)
        for row in ul[:n_ok]:
            self.assertEqual(row["flags"], [], row["recorded_before_year_end"])
            self.assertEqual(row["limitations"], [], row["recorded_before_year_end"])
        for row in ul[n_ok:n_ok + len(recorded_bad)]:
            self.assertIn("Payment/invoice not recorded or accrued before year-end", row["flags"],
                          row["recorded_before_year_end"])
            self.assertEqual(row["limitations"], [], row["recorded_before_year_end"])
        self.assertEqual(ul[-2]["flags"], [])
        self.assertTrue(any("not recognised" in x for x in ul[-2]["limitations"]))
        self.assertEqual(ul[-1]["flags"], [])
        self.assertTrue(any("not recognised" in x for x in ul[-1]["limitations"]))
        wps = ra._support_schedule_workpapers("Test Co", "FY2025", sp)
        wpu = next(w for w in wps if w["title"] == "Unrecorded liabilities and subsequent payments testing")
        self.assertEqual(wpu["status"], "Exception noted")
        self.assertEqual(wpu["fs_amount"], 500.0)
        self.assertEqual(len(wpu["lead"]), len(recorded_bad) + 2)
        # Limitation-only table must not be reported as an exception
        tbl2 = dict(tbl, rows=[rows[0], rows[-2]])
        sp2 = ra._parse_support_schedules([tbl2])
        wp2 = next(w for w in ra._support_schedule_workpapers("Test Co", "FY2025", sp2)
                   if w["title"] == "Unrecorded liabilities and subsequent payments testing")
        self.assertEqual(wp2["status"], "Partial — limitation")
        self.assertEqual(wp2["fs_amount"], 0.0)

    def test_hedge_direction_and_ifrs9_indicator(self) -> None:
        headers = ["Instrument", "Notional", "Fair Value", "Maturity", "Hedge Relationship",
                   "Counterparty", "Hedge Gain Loss", "Hedged Item Gain Loss"]
        rows = [
            ["Perfect offset", "1000", "0", "2030-01-01", "Fair value hedge", "Bank", "500", "-520"],
            ["Exact offset", "1000", "0", "2030-01-01", "Fair value hedge", "Bank", "100", "-100"],
            ["Same gain", "1000", "0", "2030-01-01", "Fair value hedge", "Bank", "100", "100"],
            ["Same loss", "1000", "0", "2030-01-01", "Fair value hedge", "Bank", "-100", "-100"],
        ]
        sp = ra._parse_instrument_schedules([{"upload": {"filename": "derivative_hedging_schedule.xlsx"},
                                              "sheet": "Derivatives", "headers": headers, "rows": rows}])
        d = sp["derivatives"]
        self.assertEqual(d[0]["hedge_offset_direction"], "Opposite")
        self.assertAlmostEqual(d[0]["dollar_offset_pct"], 96.15, places=2)
        self.assertEqual(d[0]["flags"], [])
        self.assertEqual(d[1]["hedge_offset_direction"], "Opposite")
        self.assertAlmostEqual(d[1]["dollar_offset_pct"], 100.0, places=2)
        self.assertEqual(d[1]["flags"], [])
        for same in d[2:]:
            self.assertEqual(same["hedge_offset_direction"], "Same direction")
            self.assertLess(same["dollar_offset_pct"], 0.0)
            self.assertTrue(any("same direction" in f.lower() for f in same["flags"]))
            self.assertTrue(any("80%-125%" in f for f in same["flags"]))
        # An uploaded effectiveness value must not mask same-direction movement
        headers2 = headers[:5] + ["Effectiveness %"] + headers[5:]
        rows2 = [["Same with reported eff", "1000", "0", "2030-01-01", "Fair value hedge",
                  "95", "Bank", "100", "100"]]
        d2 = ra._parse_instrument_schedules([{"upload": {"filename": "derivative_hedging_schedule.xlsx"},
                                              "sheet": "Derivatives", "headers": headers2, "rows": rows2}])["derivatives"][0]
        self.assertEqual(d2["effectiveness_pct"], 95.0)
        self.assertEqual(d2["effectiveness_basis"], "uploaded")
        self.assertTrue(any("same direction" in f.lower() for f in d2["flags"]))
        wps = ra._instrument_schedule_workpapers("Test Co", "FY2025", sp)
        hw = next(w for w in wps if w["title"] == "Derivatives and hedge documentation schedule")
        self.assertEqual(hw["status"], "Exception noted")
        self.assertTrue(any("does not prescribe a fixed" in p["result"] for p in hw["procedures"]))

    def test_status_vocabulary_avoids_substring_false_positives(self) -> None:
        tables = [
            {"upload": {"filename": "planning_procedures_tracker.xlsx"}, "sheet": "Planning tracker",
             "headers": ["Area", "Assessment", "Status", "Owner", "Evidence"],
             "rows": [["Management override", "x", "Completed - no exceptions", "A", "WP"],
                      ["Revenue risk", "x", "Noted", "A", "WP"],
                      ["Unpredictable", "x", "In progress", "A", "WP"],
                      ["Override", "x", "Waiting on client", "A", "WP"],
                      ["Data integrity", "x", "N/A", "A", "WP"]]},
            {"upload": {"filename": "predecessor_auditor_tracker.xlsx"}, "sheet": "Initial engagement",
             "headers": ["Item", "Status", "Owner", "Date", "Notes"],
             "rows": [["Obtain professional clearance", "Done", "Partner", "2025-12-01", "Cleared"],
                      ["Review opening balances", "On hold", "Senior", "", ""]]},
            {"upload": {"filename": "completion_clearance_queries.xlsx"}, "sheet": "Clearance",
             "headers": ["Reference", "Subject", "Response", "Status", "Owner", "Date"],
             "rows": [["TQ-1", "Cut-off", "Concluded", "Cleared - no exceptions", "P", "2026-01-01"],
                      ["TQ-2", "Lease", "Concluded", "In progress", "P", "2026-01-01"]]},
            {"upload": {"filename": "completion_release_tracker.xlsx"}, "sheet": "Release FS",
             "headers": ["Item", "Owner", "Status", "Date", "Notes"],
             "rows": [["Release FS", "P", "Completed", "2026-01-01", "Sent"],
                      ["RDIC", "P", "Blocked", "", ""]]},
            {"upload": {"filename": "invoice_register.xlsx"}, "sheet": "Invoices",
             "headers": ["Invoice No", "Supplier", "Amount", "Date", "Approved", "PO", "GRN", "Payment Status"],
             "rows": [["INV-1", "V", "100", "2025-01-01", "Approved by Nora", "PO-1", "GRN-1", "Paid"]]},
            {"upload": {"filename": "credit_notes_2025.xlsx"}, "sheet": "Credit notes",
             "headers": ["Credit Note No", "Invoice No", "Date", "Customer", "Amount", "Reason", "Approved", "Posted"],
             "rows": [["CN-1", "INV-1", "2025-01-01", "C", "10", "Return", "Approved by Nora", "Posted"]]},
        ]
        pc = ra._parse_planning_completion_schedules(tables)
        pt = pc["planning_risk_tracker"]
        self.assertEqual([len(x["flags"]) for x in pt], [0, 0, 1, 1, 0])
        self.assertEqual(pt[4]["status"], "N/A")
        self.assertTrue(any("N/A" in x for x in pt[4]["limitations"]))
        self.assertEqual(pc["planning_predecessor"][0]["flags"], [])
        self.assertTrue(pc["planning_predecessor"][1]["flags"])
        self.assertEqual(pc["completion_clearance"][0]["flags"], [])
        self.assertTrue(pc["completion_clearance"][1]["flags"])
        self.assertEqual(pc["completion_release"][0]["flags"], [])
        self.assertTrue(pc["completion_release"][1]["flags"])
        ctrl = ra._parse_control_schedules(tables)
        self.assertEqual(ctrl["vouchers"][0]["flags"], [])
        inst = ra._parse_instrument_schedules(tables)
        self.assertEqual(inst["credit_notes"][0]["flags"], [])
        # Unknown status text is a limitation, not an exception, and never silently passes
        unknown_tbl = {"upload": {"filename": "planning_procedures_tracker.xlsx"}, "sheet": "Planning tracker",
                       "headers": ["Area", "Assessment", "Status", "Owner", "Evidence"],
                       "rows": [["Management override", "x", "Mystery status", "A", "WP"]]}
        unk = ra._parse_planning_completion_schedules([unknown_tbl])["planning_risk_tracker"][0]
        self.assertEqual(unk["flags"], [])
        self.assertTrue(any("not recognised" in x for x in unk["limitations"]))
        unk_wp = next(w for w in ra._planning_completion_workpapers(
            "Test Co", "FY2025", ra._parse_planning_completion_schedules([unknown_tbl]))
            if w["title"] == "Planning - Override, revenue risk and unpredictable procedures tracker")
        self.assertEqual(unk_wp["status"], "Partial — limitation")
        # Reporting pack / pack wording with "Nov" / "no exceptions" must not false-flag
        pack_ok = {"upload": {"filename": "group_reporting_pack.xlsx"}, "sheet": "Components",
                   "headers": ["Entity", "Component Materiality", "Reporting Pack", "Component Auditor", "Notes", "Conclusion"],
                   "rows": [["Sub A", "1", "Received Nov 2026", "Auditor X", "No exceptions", "Unmodified"]]}
        comp_ok = ra._parse_supplementary_schedules([pack_ok])["group_components"][0]
        self.assertEqual(comp_ok["flags"], [])
        pack_lim = {"upload": {"filename": "group_reporting_pack.xlsx"}, "sheet": "Components",
                    "headers": ["Entity", "Component Materiality", "Reporting Pack", "Component Auditor", "Notes", "Conclusion"],
                    "rows": [["Sub B", "1", "Mystery", "Auditor Y", "", "Unmodified"]]}
        sp_lim = ra._parse_supplementary_schedules([pack_lim])
        self.assertEqual(sp_lim["group_components"][0]["flags"], [])
        self.assertTrue(sp_lim["group_components"][0]["limitations"])
        wp_lim = next(w for w in ra._supplementary_schedule_workpapers("T", "FY2025", sp_lim)
                      if w["title"] == "Group component reporting pack tracker")
        self.assertEqual(wp_lim["status"], "Partial — limitation")
        # Service organisation, related party and cash reconciliation wording
        service_ok = {"upload": {"filename": "service_organisation_schedule.xlsx"}, "sheet": "Service org",
                      "headers": ["Provider", "Report Type", "Period", "Opinion", "CUEC", "Exceptions"],
                      "rows": [["Hosting", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "None"]]}
        self.assertEqual(ra._parse_planning_completion_schedules([service_ok])["planning_service_org"][0]["flags"], [])
        rp_ok = {"upload": {"filename": "related_party_transactions.xlsx"}, "sheet": "Related parties",
                 "headers": ["Party", "Relationship", "Transaction Type", "Amount", "Terms", "Arm's Length"],
                 "rows": [["Aurora", "Shareholder", "Management fee", "100", "30 days", "Arm's length - no exceptions"]]}
        self.assertEqual(ra._parse_governance_schedules([rp_ok])["related_parties"][0]["flags"], [])
        cash_ok = {"upload": {"filename": "bank_accounts_fixed_deposits.xlsx"}, "sheet": "Bank",
                   "headers": ["Account", "Account Type", "Balance", "Currency", "Maturity Days", "Restricted", "Reconciled"],
                   "rows": [["Bank current", "Cash and bank", "1000", "USD", "", "No", "Reconciled - no difference"]]}
        cash_row = ra._parse_financial_schedules([cash_ok])["cash"][0]
        self.assertEqual(cash_row["flags"], [])
        self.assertEqual(cash_row["limitations"], [])

    def test_payroll_deductions_and_unmapped_components(self) -> None:
        tables = [
            {"upload": {"filename": "payroll_register.xlsx"}, "sheet": "Payroll",
             "headers": ["Employee ID", "Department", "Gross Pay", "Tax Withheld", "EPF", "SOCSO", "Net Pay", "Bank Account"],
             "rows": [["E001", "Ops", "5000", "500", "550", "50", "3900", "123"],
                      ["E002", "Ops", "5000", "500", "0", "0", "4500", "124"],
                      ["E003", "Ops", "5000", "500", "100", "0", "4300", "125"]]},
        ]
        sp = ra._parse_financial_schedules(tables)
        pay = sp["payroll"]
        self.assertEqual(pay[0]["flags"], [])
        self.assertEqual(pay[0]["other_deductions"], 600.0)
        self.assertEqual(pay[0]["deduction_columns"], "epf, socso")
        self.assertEqual(pay[0]["limitations"], [])
        self.assertEqual(pay[1]["flags"], [])
        self.assertTrue(any("does not agree" in f for f in pay[2]["flags"]))
        tbl2 = {"upload": {"filename": "payroll_register.xlsx"}, "sheet": "Payroll",
                "headers": ["Employee ID", "Gross Pay", "Tax Withheld", "Allowance", "Net Pay"],
                "rows": [["E1", "5000", "500", "200", "4500"]]}
        sp2 = ra._parse_financial_schedules([tbl2])
        self.assertEqual(sp2["payroll"][0]["flags"], [])
        self.assertTrue(any("unmapped" in x.lower() for x in sp2["payroll"][0]["limitations"]))
        wp = next(w for w in ra._financial_schedule_workpapers("T", "FY2025", sp2)
                  if w["title"] == "Payroll register analysis")
        self.assertEqual(wp["status"], "Partial — limitation")
        # Blank Tax Withheld cell must not skip the net-pay check: treat as 0 and record a limitation.
        tbl3 = {"upload": {"filename": "payroll_register.xlsx"}, "sheet": "Payroll",
                "headers": ["Employee ID", "Gross Pay", "Tax Withheld", "EPF", "Net Pay"],
                "rows": [["E1", "5000", "", "550", "5000"], ["E2", "5000", "", "0", "5000"]]}
        sp3 = ra._parse_financial_schedules([tbl3])
        self.assertTrue(any("does not agree" in f for f in sp3["payroll"][0]["flags"]))
        self.assertTrue(any("Tax withheld" in x and "blank" in x for x in sp3["payroll"][0]["limitations"]))
        self.assertEqual(sp3["payroll"][1]["flags"], [])
        self.assertTrue(any("Tax withheld" in x for x in sp3["payroll"][1]["limitations"]))

    def test_revenue_cutoff_date_parsing_and_limitations(self) -> None:
        rows = [
            ["ISO", "2025-12-20", "C", "100", "2025-01-10", "2025-01-09", "C1"],
            ["DMY", "2025-12-20", "C", "100", "10 Jan 2025", "9 Jan 2025", "C1"],
            ["SLASH", "2025-12-20", "C", "100", "10/01/2025", "09/01/2025", "C1"],
            ["NORMAL", "2025-12-20", "C", "100", "31/12/2024", "01/01/2025", "C1"],
            ["EXCEL", "2025-12-20", "C", "100", "45666", "45665", "C1"],
            ["BAD", "2025-12-20", "C", "100", "early Jan", "2025-01-02", "C1"],
        ]
        tbl = {"upload": {"filename": "sales_transactions_2025.xlsx"}, "sheet": "Sales",
               "headers": ["Invoice No", "Date", "Customer", "Revenue Amount", "Delivery Date",
                           "Recognition Date", "Contract ID"],
               "rows": rows}
        sp = ra._parse_instrument_schedules([tbl])
        tx = {r["invoice"]: r for r in sp["revenue_transactions"]}
        for inv in ("ISO", "DMY", "SLASH", "EXCEL"):
            self.assertIn("Revenue recognised before delivery date", tx[inv]["flags"], inv)
        self.assertEqual(tx["NORMAL"]["flags"], [])
        self.assertEqual(tx["BAD"]["flags"], [])
        self.assertTrue(any("Could not parse" in x for x in tx["BAD"]["limitations"]))
        wp_bad = ra._instrument_schedule_workpapers("T", "FY2025", {"revenue_transactions": [tx["BAD"]]})[0]
        self.assertEqual(wp_bad["status"], "Partial — limitation")
        self.assertTrue(any(p["status"] == "Limitation" for p in wp_bad["procedures"]))

    def test_onerous_remaining_provision_and_bearer_plant_scope(self) -> None:
        tables = [
            {"upload": {"filename": "property_development_projects.xlsx"}, "sheet": "Projects",
             "headers": ["Project", "Budget Cost", "Costs Incurred", "Progress %", "Transaction Price", "Billings"],
             "rows": [["P1", "1000", "300", "30%", "800", "200"],
                      ["P2", "800", "", "50%", "600", "100"]]},
            {"upload": {"filename": "oil_palm_bearer_plants.xlsx"}, "sheet": "Bearer plants",
             "headers": ["Plantation", "Cost", "Accumulated Depreciation", "Carrying Amount", "Useful Life", "Area"],
             "rows": [["Oil palm estate", "5000000", "1200000", "3800000", "20 years", "1200"]]},
            {"upload": {"filename": "biological_assets.xlsx"}, "sheet": "Livestock",
             "headers": ["Category", "Count", "Unit Fair Value", "Prior Fair Value"],
             "rows": [["Layer hens", "100", "12.5", "1000"]]},
        ]
        sp = ra._parse_specialised_schedules(tables)
        p1 = sp["projects"][0]
        self.assertEqual(p1["revenue_recognised"], 240.0)
        self.assertEqual(p1["total_contract_loss_indicator"], 200.0)
        self.assertEqual(p1["remaining_onerous_provision"], 140.0)
        self.assertEqual(p1["limitations"], [])
        self.assertNotIn("onerous_loss_estimate", p1)
        p2 = sp["projects"][1]
        self.assertEqual(p2["total_contract_loss_indicator"], 200.0)
        self.assertIsNone(p2["remaining_onerous_provision"])
        self.assertTrue(any("Remaining onerous provision not computed" in x for x in p2["limitations"]))
        self.assertEqual(len(sp["bearer_plants"]), 1)
        self.assertEqual(sp["bearer_plants"][0]["carrying_amount"], 3800000.0)
        self.assertEqual([b["category"] for b in sp["biological_assets"]], ["Layer hens"])
        self.assertEqual(ra._caption_for_account({"name": "Bearer plants - oil palm", "class": "asset"}),
                         "Property, plant and equipment")
        wps = ra._specialised_schedule_workpapers("T", "FY2025", sp)
        titles = [w["title"] for w in wps]
        self.assertIn("Bearer plants (IAS 16) schedule", titles)
        bio_wp = next(w for w in wps if w["title"] == "Biological assets valuation schedule")
        self.assertEqual(len(bio_wp["lead"]), 1)
        self.assertNotIn("Oil palm estate", str(bio_wp["lead"]))
        dev_wp = next(w for w in wps if w["title"] == "Development and construction contract schedule")
        self.assertEqual(dev_wp["lead"][0]["total_contract_loss_indicator"], 200.0)
        self.assertEqual(dev_wp["lead"][0]["remaining_onerous_provision"], 140.0)



    def test_status_na_is_never_silent_across_trackers(self) -> None:
        voucher_tbl = {"upload": {"filename": "invoice_register.xlsx"}, "sheet": "Invoices",
                       "headers": ["Invoice No", "Supplier", "Amount", "Date", "Approved", "PO", "GRN", "Payment Status"],
                       "rows": [["INV-1", "V", "100", "2025-01-01", "N/A", "PO-1", "GRN-1", "Paid"]]}
        voucher = ra._parse_control_schedules([voucher_tbl])["vouchers"][0]
        self.assertIn("Approval missing or not approved", voucher["flags"])
        self.assertEqual(ra._status_kind("N/A"), "na")
        credit_tbl = {"upload": {"filename": "credit_notes_2025.xlsx"}, "sheet": "Credit notes",
                      "headers": ["Credit Note No", "Invoice No", "Date", "Customer", "Amount", "Reason", "Approved", "Posted"],
                      "rows": [["CN-1", "INV-1", "2025-01-01", "C", "10", "Return", "N/A", "N/A"]]}
        cn = ra._parse_instrument_schedules([credit_tbl])["credit_notes"][0]
        self.assertIn("Approval missing or not approved", cn["flags"])
        self.assertIn("Not posted to ledger", cn["flags"])
        # Cash indicators: N/A becomes limitation (restricted + reconciliation), never silent pass
        cash_tbl = {"upload": {"filename": "bank_accounts_fixed_deposits.xlsx"}, "sheet": "Bank",
                    "headers": ["Account", "Account Type", "Balance", "Currency", "Maturity Days", "Restricted", "Reconciled"],
                    "rows": [["Bank current", "Cash and bank", "1000", "USD", "", "N/A", "N/A"]]}
        cash = ra._parse_financial_schedules([cash_tbl])["cash"][0]
        self.assertEqual(cash["flags"], [])
        self.assertEqual(len(cash["limitations"]), 2)
        # Related party arm's length N/A
        rp_tbl = {"upload": {"filename": "related_party_transactions.xlsx"}, "sheet": "Related parties",
                  "headers": ["Party", "Relationship", "Transaction Type", "Amount", "Terms", "Arm's Length"],
                  "rows": [["Aurora", "Shareholder", "Management fee", "100", "30 days", "N/A"]]}
        rp = ra._parse_governance_schedules([rp_tbl])["related_parties"][0]
        self.assertEqual(rp["flags"], [])
        self.assertTrue(any("N/A" in x for x in rp["limitations"]))
        # Reporting pack N/A
        pack_tbl = {"upload": {"filename": "group_reporting_pack.xlsx"}, "sheet": "Components",
                    "headers": ["Entity", "Component Materiality", "Reporting Pack", "Component Auditor", "Notes", "Conclusion"],
                    "rows": [["Sub A", "1", "N/A", "Auditor X", "", "Unmodified"]]}
        pack = ra._parse_supplementary_schedules([pack_tbl])["group_components"][0]
        self.assertIn("Reporting pack outstanding", pack["flags"])
        # Planning/completion trackers: N/A status -> limitation; independence N/A -> flag
        pc_tbls = [
            {"upload": {"filename": "planning_procedures_tracker.xlsx"}, "sheet": "Planning tracker",
             "headers": ["Area", "Assessment", "Status", "Owner", "Evidence"],
             "rows": [["Management override", "x", "N/A", "A", "WP"]]},
            {"upload": {"filename": "predecessor_auditor_tracker.xlsx"}, "sheet": "Initial engagement",
             "headers": ["Item", "Status", "Owner", "Date", "Notes"],
             "rows": [["Clearance", "N/A", "Partner", "", ""]]},
            {"upload": {"filename": "completion_clearance_queries.xlsx"}, "sheet": "Clearance",
             "headers": ["Reference", "Subject", "Response", "Status", "Owner", "Date", "Independence Confirmation"],
             "rows": [["TQ-1", "Cut-off", "Concluded", "N/A", "P", "", "N/A"],
                      ["TQ-2", "Lease", "Concluded", "Cleared", "P", "", "N/A"]]},
            {"upload": {"filename": "completion_release_tracker.xlsx"}, "sheet": "Release FS",
             "headers": ["Item", "Owner", "Status", "Date", "Notes"],
             "rows": [["Release FS", "P", "N/A", "", ""]]},
            {"upload": {"filename": "service_organisation_schedule.xlsx"}, "sheet": "Service org",
             "headers": ["Provider", "Report Type", "Period", "Opinion", "CUEC", "Exceptions"],
             "rows": [["Hosting", "SOC 1 Type 2", "2025", "N/A", "CUEC-1", "None"]]},
        ]
        pc = ra._parse_planning_completion_schedules(pc_tbls)
        for group, idx in (("planning_risk_tracker", 0), ("planning_predecessor", 0),
                           ("completion_release", 0), ("planning_service_org", 0)):
            row = pc[group][idx]
            self.assertTrue(row["flags"] or row["limitations"], group)
        clr = pc["completion_clearance"]
        self.assertTrue(any("N/A" in x for x in clr[0]["limitations"]))
        self.assertIn("Panel member independence not confirmed", clr[0]["flags"])
        self.assertEqual(clr[1]["limitations"], [])
        self.assertIn("Panel member independence not confirmed", clr[1]["flags"])
        # No workpaper is Passed when a row only carries N/A limitations
        wp = next(w for w in ra._planning_completion_workpapers("T", "FY2025", pc)
                  if w["title"].endswith("Override, revenue risk and unpredictable procedures tracker"))
        self.assertEqual(wp["status"], "Partial — limitation")

    def test_adverse_conclusion_negation_and_opinion_classification(self) -> None:
        for sentence in ("There are no uncorrected misstatements.",
                         "We identified no uncorrected misstatements and no deficiencies.",
                         "Clean report, no open items.",
                         "No qualified opinion was issued.",
                         "No exceptions, qualifications or deficiencies.",
                         "No exceptions, qualifications, or deficiencies were noted.",
                         "No exceptions, control deficiencies, or significant misstatements were identified.",
                         "No exceptions and deficiencies were noted.",
                         "No material weaknesses, significant deficiencies, or misstatements were identified.",
                         "No reported exceptions, control deficiencies, or misstatements were identified during the audit.",
                         "No identified exceptions, qualifications, or deficiencies were noted.",
                         "No previously reported exceptions, deficiencies, or misstatements were noted in the current period.",
                         "No exceptions noted, deficiencies identified, or misstatements found.",
                         "No exceptions or deficiencies were noted.",
                         "The report was delivered on time, other than a delay in translation.",
                         "All amounts were fairly stated, apart from a rounding difference.",
                         "No adjustments were required other than a reclassification of a cash equivalent.",
                         "The report was delivered on time, except for a delay in translation.",
                         "No adjustments were required, except for a reclassification of a cash equivalent.",
                         "The review was completed on schedule, with the exception of a late partner sign-off.",
                         "No exceptions were noted, except for a minor typographical error in the cover page.",
                         "No exceptions were noted and management denies that a misstatement exists.",
                         "An exception was not identified.",
                         "Misstatements were not identified.",
                         "Adverse opinion not expressed.",
                         "None", "No exceptions noted"):
            self.assertFalse(ra._has_adverse_conclusion(sentence), sentence)
        for sentence in ("Qualified opinion", "Adverse opinion", "Disclaimer of opinion",
                         "One uncorrected misstatement remains", "Deficiency identified", "Open",
                         "No fraud was identified, an uncorrected misstatement was noted.",
                         "No exceptions were identified, an exception was noted in revenue.",
                         "No exceptions were noted, but one deficiency was identified.",
                         "No exceptions were noted other than a misstatement in revenue.",
                         "No exceptions were noted, except for a deficiency in revenue.",
                         "No exceptions were identified, although a deficiency existed in billing.",
                         "Except for the misstatement in revenue, the financial statements are fairly presented.",
                         "No exceptions were noted and management acknowledged a misstatement in revenue.",
                         "No exceptions were identified and management confirmed a misstatement in revenue.",
                         "No exceptions were noted and we discovered a misstatement in revenue.",
                         "No exceptions were found and the investigation uncovered a deficiency in billing.",
                         "No exceptions were identified and the audit team flagged a deficiency in billing controls.",
                         "An exception was noted in revenue that was not disclosed to the audit committee.",
                         "A misstatement was identified in inventory that was not recorded in the ledger.",
                         "An exception was identified that was not reported to management.",
                         "No exceptions were noted and the client acknowledged a misstatement in revenue.",
                         "No exceptions were identified and the CFO confirmed a misstatement in inventory.",
                         "No exceptions were found and the controller uncovered a deficiency in billing.",
                         "No exceptions were noted and management considers the misstatement material.",
                         "No exceptions were noted and the auditor believes the financial statements contain a misstatement."):
            self.assertTrue(ra._has_adverse_conclusion(sentence), sentence)
        self.assertEqual(ra._opinion_kind("Unmodified"), "clean")
        self.assertEqual(ra._opinion_kind("Unqualified"), "clean")
        self.assertEqual(ra._opinion_kind("Qualified"), "qualified")
        self.assertEqual(ra._opinion_kind("Adverse opinion"), "adverse")
        self.assertEqual(ra._opinion_kind("Disclaimer of opinion"), "disclaimer")
        self.assertIn(ra._opinion_kind("Unqualified with scope limitation"), ("qualified", "disclaimer"))
        self.assertIn(ra._opinion_kind("Unmodified opinion subject to a scope limitation"), ("qualified", "disclaimer"))
        self.assertNotEqual(ra._opinion_kind("Adverse opinion not expressed"), "adverse")
        self.assertEqual(ra._opinion_kind("Modified opinion"), "unknown")
        self.assertEqual(ra._opinion_kind("Unmodified opinion, except for the scope limitation on inventory."), "qualified")
        self.assertEqual(ra._opinion_kind("Except for the misstatement in revenue, the financial statements are fairly presented."), "qualified")
        self.assertEqual(ra._opinion_kind("Except for the departure from IFRS described in the basis paragraph, the financial statements are fairly presented."), "qualified")
        self.assertEqual(ra._opinion_kind("Unqualified opinion, except for the qualification on revenue recognition."), "qualified")
        self.assertEqual(ra._opinion_kind("No exceptions were noted, but the auditor expressed an adverse opinion."), "adverse")
        self.assertEqual(ra._opinion_kind("No exceptions were noted, and the auditor issued a qualified opinion."), "qualified")
        self.assertEqual(ra._opinion_kind("No exceptions were noted, but the auditor was unable to obtain sufficient appropriate audit evidence."), "disclaimer")
        self.assertEqual(ra._opinion_kind("No exceptions were identified, and the auditor expressed an unqualified opinion."), "clean")
        self.assertEqual(ra._opinion_kind("The auditor expressed a qualified opinion because management had not identified the misstatement."), "qualified")
        self.assertEqual(ra._opinion_kind("Unmodified opinion, subject to an emphasis of matter paragraph regarding going concern."), "clean")
        self.assertEqual(ra._opinion_kind("Unmodified opinion subject to a going concern material uncertainty disclosure."), "clean")
        self.assertEqual(ra._opinion_kind("The financial statements are fairly presented, subject to the emphasis of matter explained in Note 2."), "clean")
        self.assertEqual(ra._opinion_kind("Unqualified opinion, subject to the company's normal credit terms."), "clean")
        self.assertEqual(ra._opinion_kind("N/A"), "na")
        svc_tbl = {"upload": {"filename": "service_organisation_schedule.xlsx"}, "sheet": "Service org",
                   "headers": ["Provider", "Report Type", "Period", "Opinion", "CUEC", "Exceptions"],
                   "rows": [["Clean 1", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "There are no uncorrected misstatements"],
                            ["Clean 2", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "We identified no uncorrected misstatements and no deficiencies"],
                            ["Clean 3", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "Clean report, no open items"],
                            ["Clean 4", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "No qualified opinion was issued"],
                            ["Qualified", "SOC 1 Type 2", "2025", "Qualified", "CUEC-1", "None"],
                            ["Adverse", "SOC 1 Type 2", "2025", "Adverse", "CUEC-1", "None"],
                            ["Disclaimer", "SOC 1 Type 2", "2025", "Disclaimer", "CUEC-1", "None"],
                            ["Exception", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "Qualified opinion on availability"],
                            ["Scope limitation", "SOC 1 Type 2", "2025", "Unqualified with scope limitation", "CUEC-1", "None"],
                            ["Modified unspecified", "SOC 1 Type 2", "2025", "Modified opinion", "CUEC-1", "None"],
                            ["Negated exception", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "An exception was not identified."],
                            ["Negated then real 1", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "No fraud was identified, an uncorrected misstatement was noted."],
                            ["Negated then real 2", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "No exceptions were identified, an exception was noted in revenue."],
                            ["Clean reported", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "No reported exceptions, control deficiencies, or misstatements were identified during the audit."],
                            ["Exception after negative", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "No exceptions were noted, except for a deficiency in revenue."],
                            ["Reserved 1", "SOC 1 Type 2", "2025", "Unmodified opinion, except for the scope limitation on inventory.", "CUEC-1", "None"],
                            ["Reserved 2", "SOC 1 Type 2", "2025", "Except for the misstatement in revenue, the financial statements are fairly presented.", "CUEC-1", "None"],
                            ["Reserved 3", "SOC 1 Type 2", "2025", "Except for the departure from IFRS described in the basis paragraph, the financial statements are fairly presented.", "CUEC-1", "None"],
                            ["Reserved 4", "SOC 1 Type 2", "2025", "Unqualified opinion, except for the qualification on revenue recognition.", "CUEC-1", "None"],
                            ["Acknowledged exception", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "No exceptions were noted and management acknowledged a misstatement in revenue."],
                            ["After neg adverse", "SOC 1 Type 2", "2025", "No exceptions were noted, but the auditor expressed an adverse opinion.", "CUEC-1", "None"],
                            ["After neg qualified", "SOC 1 Type 2", "2025", "No exceptions were noted, and the auditor issued a qualified opinion.", "CUEC-1", "None"],
                            ["After neg disclaimer", "SOC 1 Type 2", "2025", "No exceptions were noted, but the auditor was unable to obtain sufficient appropriate audit evidence.", "CUEC-1", "None"],
                            ["After neg clean", "SOC 1 Type 2", "2025", "No exceptions were identified, and the auditor expressed an unqualified opinion.", "CUEC-1", "None"],
                            ["Qualified because clause", "SOC 1 Type 2", "2025", "The auditor expressed a qualified opinion because management had not identified the misstatement.", "CUEC-1", "None"],
                            ["Emphasis clean", "SOC 1 Type 2", "2025", "Unmodified opinion, subject to an emphasis of matter paragraph regarding going concern.", "CUEC-1", "None"],
                            ["Late disclosure", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "An exception was noted in revenue that was not disclosed to the audit committee."],
                            ["Unrecorded misstatement", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "A misstatement was identified in inventory that was not recorded in the ledger."],
                            ["Management denies", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "No exceptions were noted and management denies that a misstatement exists."],
                            ["Client acknowledged", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "No exceptions were noted and the client acknowledged a misstatement in revenue."],
                            ["Benign except typo", "SOC 1 Type 2", "2025", "Unmodified", "CUEC-1", "No exceptions were noted, except for a minor typographical error in the cover page."]]}
        rows = ra._parse_planning_completion_schedules([svc_tbl])["planning_service_org"]
        # Free-text Opinion/Exceptions narratives are shown for manual review only; they never auto-flag or auto-pass.
        for row in rows:
            self.assertEqual(row["flags"], [], row["provider"])
            self.assertTrue(any("manual review" in x.lower() for x in row["limitations"]), row["provider"])
        wps = ra._planning_completion_workpapers(
            "Test Co", "FY2025", ra._parse_planning_completion_schedules([svc_tbl])
        )
        so_wp = next(w for w in wps if w["title"] == "Planning - Service organisation (ISA 402) schedule")
        self.assertEqual(so_wp["status"], "Partial — limitation")
        self.assertTrue(any(p["status"] == "Limitation" for p in so_wp["procedures"]))

    def test_free_text_narratives_are_manual_review_only(self) -> None:
        so_tbl = {"upload": {"filename": "service_organisation_schedule.xlsx"}, "sheet": "Service org",
                  "headers": ["Provider", "Report Type", "Period", "Opinion", "CUEC", "Exceptions"],
                  "rows": [["Hosting", "SOC 1 Type 2", "2025", "The engagement team included qualified staff.", "CUEC-1",
                            "No management adjustments recorded in the ledger, uncorrected misstatements, or deficiencies were identified."],
                           ["Payroll", "SOC 1 Type 2", "2025", "Qualified", "CUEC-1",
                            "No exceptions were noted, except for a deficiency in revenue."]]}
        pc = ra._parse_planning_completion_schedules([so_tbl])
        for row in pc["planning_service_org"]:
            self.assertEqual(row["flags"], [], row["provider"])
            self.assertTrue(any("manual review" in x.lower() for x in row["limitations"]), row["provider"])
        wps = ra._planning_completion_workpapers("Test Co", "FY2025", pc)
        so_wp = next(w for w in wps if w["title"] == "Planning - Service organisation (ISA 402) schedule")
        self.assertEqual(so_wp["status"], "Partial — limitation")
        self.assertNotEqual(so_wp["status"], "Passed")
        comp_tbl = {"upload": {"filename": "group_reporting_pack.xlsx"}, "sheet": "Components",
                    "headers": ["Entity", "Component Materiality", "Reporting Pack", "Component Auditor", "Notes", "Conclusion"],
                    "rows": [["Sub A", "1000", "Received", "Auditor X",
                              "The auditor identified, and management denies, a misstatement in inventory.", "Qualified opinion"],
                             ["Sub B", "500", "Received", "Auditor Y", "", "Unmodified"]]}
        sch = ra._parse_supplementary_schedules([comp_tbl])
        for row in sch["group_components"]:
            self.assertEqual(row["flags"], [], row["entity"])
            self.assertTrue(any("manual review" in x.lower() for x in row["limitations"]), row["entity"])
        wps2 = ra._supplementary_schedule_workpapers("Test Co", "FY2025", sch)
        grp = next(w for w in wps2 if w["title"] == "Group component reporting pack tracker")
        self.assertEqual(grp["status"], "Partial — limitation")
        self.assertTrue(any(p["status"] == "Limitation" for p in grp["procedures"]))
        # Even a clean component row with no narrative cannot show Passed when a Limitation procedure is present.
        comp_clean = {"upload": {"filename": "group_reporting_pack.xlsx"}, "sheet": "Components",
                      "headers": ["Entity", "Component Materiality", "Reporting Pack", "Component Auditor"],
                      "rows": [["Sub C", "100", "Received", "Auditor Z"]]}
        sch_clean = ra._parse_supplementary_schedules([comp_clean])
        self.assertEqual(sch_clean["group_components"][0]["flags"], [])
        grp_clean = next(w for w in ra._supplementary_schedule_workpapers("Test Co", "FY2025", sch_clean)
                         if w["title"] == "Group component reporting pack tracker")
        self.assertEqual(grp_clean["status"], "Partial — limitation")
        self.assertNotEqual(grp_clean["status"], "Passed")

    def test_hedge_uploaded_effectiveness_only_is_limitation(self) -> None:
        tbl = {"upload": {"filename": "derivative_hedging_schedule.xlsx"}, "sheet": "Derivatives",
               "headers": ["Instrument", "Notional", "Fair Value", "Maturity", "Hedge Relationship",
                           "Effectiveness %", "Counterparty"],
               "rows": [["Interest rate swap", "1000000", "25000", "2030-01-01", "Cash flow hedge", "95", "Bank A"]]}
        d = ra._parse_instrument_schedules([tbl])["derivatives"][0]
        self.assertEqual(d["flags"], [])
        self.assertTrue(d["limitations"])
        self.assertIn("management data only", " ".join(d["limitations"]).lower())
        self.assertEqual(d["effectiveness_basis"], "uploaded")
        wp = ra._instrument_schedule_workpapers("T", "FY2025", {"derivatives": [d]})[0]
        self.assertEqual(wp["status"], "Partial — limitation")
        self.assertTrue(any(p["status"] == "Limitation" for p in wp["procedures"]))



    def test_hedge_uploaded_effectiveness_cannot_mask_poor_offset(self) -> None:
        headers = ["Instrument", "Notional", "Fair Value", "Maturity", "Hedge Relationship",
                   "Effectiveness %", "Counterparty", "Hedge Gain Loss", "Hedged Item Gain Loss"]
        rows = [
            ["Over-hedged", "1000000", "0", "2030-01-01", "Fair value hedge", "95", "Bank", "-200000", "100000"],
            ["Under-offset", "1000000", "0", "2030-01-01", "Fair value hedge", "95", "Bank", "-50000", "100000"],
            ["Over-compensated", "1000000", "0", "2030-01-01", "Fair value hedge", "95", "Bank", "-250000", "100000"],
        ]
        sp = ra._parse_instrument_schedules([{"upload": {"filename": "derivative_hedging_schedule.xlsx"},
                                              "sheet": "Derivatives", "headers": headers, "rows": rows}])
        d = sp["derivatives"]
        self.assertEqual([x["dollar_offset_pct"] for x in d], [0.0, 50.0, -50.0])
        for row in d:
            self.assertEqual(row["hedge_offset_direction"], "Opposite")
            self.assertTrue(any("80%-125%" in f for f in row["flags"]), row["flags"])
            self.assertTrue(any("differs from calculated dollar-offset" in f for f in row["flags"]), row["flags"])
            self.assertEqual(row["limitations"], [])
        wp = ra._instrument_schedule_workpapers("T", "FY2025", sp)[0]
        self.assertEqual(wp["status"], "Exception noted")
        ok = ra._parse_instrument_schedules([{
            "upload": {"filename": "derivative_hedging_schedule.xlsx"},
            "sheet": "Derivatives", "headers": headers,
            "rows": [["Matched", "1000000", "0", "2030-01-01", "Fair value hedge", "95", "Bank", "500", "-520"]]}])["derivatives"][0]
        self.assertEqual(ok["flags"], [])
        self.assertEqual(ok["limitations"], [])

    def test_workpaper_wording_standard_dispositions(self) -> None:
        from app import audit_wording as aw
        # Plural/singular normalisation applies only to curated conclusion text.
        self.assertEqual(aw.normalise_phrases("No exceptions noted. no exceptions noted."),
                         "No exception noted. no exception noted.")
        self.assertEqual(aw.NA_RATIONALE, "N/A — rationale required")
        # Raw procedure results are immutable: no semantic closing is ever appended.
        for result in (
            "The supplier is fictitious.",
            "A fraud indicator was noted in revenue.",
            "Payroll tax was remitted late.",
            "The procedure identified no material misstatement. The revenue account is fictitious.",
            "One exception identified; CJE-02 proposed.",
            "December manual journal identified as an outlier.",
        ):
            proc = aw.normalise_procedures([{"name": "x", "result": result, "passed": True}])[0]
            self.assertEqual(proc["result"], result)
            self.assertEqual(proc["status"], "Passed")
            self.assertEqual(proc["state"], "clean")
        partial_result = "IAS 7 reconciliation of liabilities from financing activities is not presented — partial."
        proc = aw.normalise_procedures([{"result": partial_result, "status": "Partial", "passed": False}])[0]
        self.assertEqual(proc["result"], partial_result)
        self.assertEqual(proc["state"], "limitation")
        # Structured states are attached without touching result text.
        proc = aw.normalise_procedures([{"result": "No ledger uploaded.", "passed": False}])[0]
        self.assertEqual(proc["result"], "No ledger uploaded.")
        self.assertEqual(proc["status"], "Exception")
        self.assertEqual(proc["state"], "exception")
        self.assertFalse(proc["passed"])
        # Status is the source of truth; legacy passed is derived from state.
        proc = aw.normalise_procedures([{"result": "Scope limitation text.", "passed": True, "status": "Limitation"}])[0]
        self.assertEqual(proc["result"], "Scope limitation text.")
        self.assertEqual(proc["state"], "limitation")
        self.assertFalse(proc["passed"])
        # Missing status AND missing passed must fail closed (never default clean).
        proc = aw.normalise_procedures([{"result": "Insufficient evidence obtained."}])[0]
        self.assertEqual(proc["result"], "Insufficient evidence obtained.")
        self.assertEqual(proc["status"], "Unclassified")
        self.assertEqual(proc["state"], "limitation")
        self.assertFalse(proc["passed"])
        self.assertEqual(aw.derive_overall_status("Passed", [proc]), "Partial — limitation")
        # Curated conclusion fields still use their per-workpaper closing.
        self.assertTrue(aw.polish_synthetic_conclusion(
            "WP-04", "Revenue is overstated by USD 180,000.", "Exception noted").endswith("Exception noted."))
        self.assertTrue(aw.polish_synthetic_conclusion(
            "WP-09", "Draft statements are subject to adjustment.", "Passed"
        ).endswith("remain subject to the proposed audit adjustments."))
        self.assertEqual(
            aw.polish_synthetic_conclusion("WP-22", "Existing conclusion.", "Exception noted"),
            "Existing conclusion.",
        )
        self.assertTrue(aw.polish_supporting_conclusion(
            "ITGC", "ITGCs are generally effective.", "Exception noted").endswith("Exception noted."))
        self.assertTrue(aw.polish_supporting_conclusion(
            "Going Concern", "Forecast liquidity remains positive.", "Addressed (synthetic)"
        ).endswith("No exception noted."))
        # Real-data workpapers keep their source conclusion and raw result text unchanged.
        real = aw.normalise_real_workpaper({
            "status": "Partial — limitation",
            "conclusion": "GL not uploaded; tie-out not performed.",
            "procedures": [
                {"result": "TB balance USD 1,000.00 across 1 account.", "status": "Passed"},
                {"result": "No general ledger uploaded.", "passed": False},
            ],
        })
        self.assertEqual(real["conclusion"], "GL not uploaded; tie-out not performed.")
        self.assertEqual(real["procedures"][0]["result"], "TB balance USD 1,000.00 across 1 account.")
        self.assertEqual(real["procedures"][1]["result"], "No general ledger uploaded.")
        self.assertEqual(real["procedures"][1]["status"], "Exception")
        self.assertEqual(real["procedures"][1]["state"], "exception")

    def test_consistency_disposition_and_status_rules(self) -> None:
        from app import audit_wording as aw
        from app import fsli_detailed
        self.assertEqual(aw.procedure_state({"status": "Passed"}), "clean")
        self.assertEqual(aw.procedure_state({"status": "Exception"}), "exception")
        self.assertEqual(aw.procedure_state({"status": "Partial"}), "limitation")
        self.assertEqual(aw.procedure_state({"status": "Limitation"}), "limitation")
        self.assertEqual(aw.procedure_state({"status": "Open challenge"}), "open_challenge")
        self.assertEqual(aw.procedure_state({"status": "Pending partner decision"}), "pending_partner")
        self.assertEqual(aw.procedure_state({"status": "Difference noted"}), "difference")
        self.assertEqual(aw.procedure_state({"status": "N/A", "passed": False}), "limitation")
        self.assertEqual(aw.procedure_state({"status": "N/A", "passed": False, "rationale": "Not applicable"}),
                         "not_applicable")
        self.assertEqual(aw.procedure_state({"status": "Unknown custom status"}), "limitation")
        # Overall workpaper status follows structured procedure states only.
        self.assertEqual(aw.derive_overall_status("Passed", [{"passed": True}, {"passed": True}]), "Passed")
        self.assertEqual(
            aw.derive_overall_status("Passed", [{"passed": True}, {"status": "Partial"}]),
            "Partial — limitation",
        )
        self.assertEqual(aw.derive_overall_status("Passed", [{"passed": False}]), "Exception noted")
        self.assertEqual(
            aw.derive_overall_status("Passed", [{"passed": False, "status": "N/A"}]),
            "Partial — limitation",
        )
        self.assertEqual(
            aw.derive_overall_status("Passed", [{"passed": False, "status": "N/A", "rationale": "Not applicable"}]),
            "Passed",
        )
        self.assertEqual(aw.derive_overall_status("Reviewed", [{"status": "Exception"}]),
                         "Reviewed — exception noted")
        self.assertEqual(aw.derive_overall_status("Reviewed", [{"status": "Open challenge"}]),
                         "Reviewed — open challenges")
        self.assertEqual(aw.derive_overall_status("Reviewed", [{"status": "Difference noted"}]),
                         "Reviewed — differences explained")
        self.assertEqual(aw.derive_overall_status("Reviewed", [{"status": "Limitation"}]),
                         "Reviewed — limitation noted")
        self.assertEqual(
            aw.derive_overall_status("Reviewed", [{"status": "Difference noted"}, {"status": "Limitation"}]),
            "Reviewed — differences explained; limitation noted",
        )
        self.assertEqual(
            aw.derive_overall_status("Reviewed", [{"status": "Open challenge"}, {"status": "Limitation"}]),
            "Reviewed — open challenges; limitation noted",
        )
        self.assertEqual(aw.derive_overall_status("Passed", [{"status": "Difference noted"}]),
                         "Partial — difference noted")
        self.assertEqual(
            aw.derive_overall_status("Passed", [{"status": "Difference noted"}, {"status": "Limitation"}]),
            "Partial — difference noted; limitation noted",
        )
        self.assertEqual(
            aw.derive_overall_status("Passed", [{"status": "Exception"}, {"status": "Limitation"}]),
            "Exception noted; limitation noted",
        )
        self.assertEqual(aw.derive_overall_status("Reviewed — open challenges", [{"status": "Exception"}]),
                         "Reviewed — exception noted; open challenges")
        # Every combination merges all present dimensions in canonical order.
        self.assertEqual(
            aw.derive_overall_status("Reviewed", [{"status": "Exception noted"}, {"status": "Open challenge"}]),
            "Reviewed — exception noted; open challenges",
        )
        self.assertEqual(
            aw.derive_overall_status("Reviewed", [{"status": "Exception noted"}, {"status": "Difference noted"}]),
            "Reviewed — exception noted; differences explained",
        )
        self.assertEqual(
            aw.derive_overall_status("Reviewed", [{"status": "Open challenge"}, {"status": "Difference noted"}]),
            "Reviewed — open challenges; differences explained",
        )
        self.assertEqual(
            aw.derive_overall_status("Passed", [{"status": "Open challenge"}, {"status": "Difference noted"}]),
            "Open challenges — partner follow-up; difference noted",
        )
        self.assertEqual(
            aw.derive_overall_status("Reviewed", [
                {"status": "Exception noted"}, {"status": "Open challenge"},
                {"status": "Pending partner decision"}, {"status": "Difference noted"},
            ]),
            "Reviewed — exception noted; open challenges; partner decision pending; differences explained",
        )
        self.assertEqual(
            aw.derive_overall_status("Passed", [
                {"status": "Exception noted"}, {"status": "Open challenge"},
                {"status": "Pending partner decision"}, {"status": "Difference noted"},
                {"status": "Limitation"},
            ]),
            "Exception noted; open challenges; partner decision pending; difference noted; limitation noted",
        )
        # P&D disclosure observation no longer contradicts the procedure outcome.
        clean = fsli_detailed.EXTRA["WP-07"]["pnd"][2]["result"]
        partial = fsli_detailed.EXTRA["WP-03"]["pnd"][2]["result"]
        self.assertIn("No presentation exceptions were identified.", clean)
        self.assertNotIn("Presentation exceptions are carried", clean)
        self.assertIn("Presentation exceptions are carried", partial)


if __name__ == "__main__":
    unittest.main()
