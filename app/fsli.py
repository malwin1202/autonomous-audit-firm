# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""FSLI workpaper structure: lead schedule -> analytical review -> disclosure & presentation -> detailed work done.

Every financial statement line item (FSLI) in the draft financial statements has its own
workpaper. Profit or loss items and statement of financial position items are never
combined in one workpaper.

For workpapers that cover financial statement line items (FSLIs) the drawer and the
Review Pack show, in this order:

1. Lead schedule - unaudited figure (draft statements), audit adjustments split into
   Debit and Credit (CJE / RJE references), audited figure, prior year, variance (USD and %).
   Debit-balance lines (assets, expenses): audited = unaudited + debit - credit.
   Credit-balance lines (liabilities, equity, revenue): audited = unaudited + credit - debit.
2. Analytical review - long-form narrative essay followed by the analytical procedures summary.
3. Disclosure and presentation - required caption / note / IFRS disclosure and status.
4. Detailed work performed - the detailed procedures recorded in the workpaper.

All data are synthetic and deterministic for the demonstration engagement.
Lead schedule figures are tied to the trial balance and the draft financial statements
(see the checks in tests/test_audit_engine.py).
"""
from __future__ import annotations

from typing import Any

LEAD_NOTE = (
    "Lead schedule: unaudited figures agree to the draft financial statements (trial balance); audit adjustments are "
    "the proposed CJE (client journal entry, persuaded by the auditor) and RJE (reclassification or correction within "
    "the statement of financial position, statement of financial position line to line, no effect on retained "
    "earnings), shown separately as Debit and Credit. Debit-balance lines (assets, expenses): audited = unaudited + debit - credit. Credit-balance "
    "lines (liabilities, equity, revenue): audited = unaudited + credit - debit. Variance is audited against prior year."
)

# Adjustment labels displayed in the workspace (journal-entry naming convention).
EX_LABELS: dict[str, str] = {
    "EX-01": "CJE-01", "EX-02": "RJE-01", "EX-03": "RJE-02", "EX-04": "CJE-02",
    "EX-05": "CJE-03", "EX-06": "CJE-04", "EX-07": "CJE-05",
}
LABEL_TO_EX: dict[str, str] = {v: k for k, v in EX_LABELS.items()}


def _adj(ref: str, side: str, amount: float, memo: str) -> dict[str, Any]:
    if side not in ("Dr", "Cr"):
        raise ValueError(f"Adjustment side must be Dr or Cr, got {side!r}")
    if amount <= 0:
        raise ValueError(f"Adjustment amount must be positive, got {amount}")
    return {"ref": ref, "side": side, "amount": round(float(amount), 2), "memo": memo}


def _row(item: str, balance: str, unaudited: float, adjustments: list[dict[str, Any]], prior: float | None,
         caption: str = "", prior_note: str = "") -> dict[str, Any]:
    if balance not in ("Dr", "Cr"):
        raise ValueError(f"Balance must be Dr or Cr, got {balance!r}")
    debit_total = round(sum(a["amount"] for a in adjustments if a["side"] == "Dr"), 2)
    credit_total = round(sum(a["amount"] for a in adjustments if a["side"] == "Cr"), 2)
    net_change = round((debit_total - credit_total) if balance == "Dr" else (credit_total - debit_total), 2)
    audited = round(float(unaudited) + net_change, 2)
    var = None if prior is None else round(audited - float(prior), 2)
    var_pct = None if not prior else round((audited - float(prior)) / abs(float(prior)), 4)
    return {
        "item": item, "caption": caption or item, "balance": balance,
        "unaudited": round(float(unaudited), 2), "adjustments": adjustments,
        "debit_total": debit_total, "credit_total": credit_total, "adjustment_total": net_change,
        "audited": audited, "prior": None if prior is None else round(float(prior), 2),
        "variance": var, "variance_pct": var_pct, "prior_note": prior_note,
    }

FSLI: dict[str, dict[str, Any]] = {
    "WP-03": {
        "fsli": 'Cash and cash equivalents', "statement_type": 'BS',
        "statement": 'Statement of financial position — current assets (Note 4)',
        "basis": 'Agrees to trial balance account 1000 and to the bank reconciliation: bank confirmation USD 2,285,000 + deposit in transit USD 80,000 − outstanding cheque USD 30,000 = USD 2,335,000.',
        "lead": [
            _row('Cash and cash equivalents', 'Dr', 2335000.0, [_adj('RJE-01', 'Dr', 120000.0, 'Reverse duplicate vendor payment PI-2025-0187')], 2300000.0, caption='Cash and cash equivalents'),
        ],
        "analytics": [
            {'test': 'Cash movement and bank reconciliation', 'expectation': 'Closing cash = opening + net cash flow; reconciled to bank confirmation', 'actual': 'Opening 2,300,000 + net movement 35,000 = 2,335,000; bank reconciliation 2,285,000 + 80,000 − 30,000 = 2,335,000', 'variance': 'Nil', 'threshold': 'Nil difference', 'conclusion': 'Agrees; no exception beyond RJE-01'},
            {'test': 'Cash ratio / liquidity', 'expectation': 'Cash 15–20% of total assets', 'actual': '18.8% of total assets (2,335,000 / 12,408,275)', 'variance': 'In range', 'threshold': '+/- 5 pp', 'conclusion': 'No unexpected movement'},
        ],
        "disclosure": [
            {'requirement': "Statement of financial position caption 'Cash and cash equivalents' — Note 4 (balances with Synthetic Bank Ltd)", 'status': 'Passed'},
            {'requirement': 'IFRS 7 liquidity and credit risk disclosure for cash at bank', 'status': 'Partial — no liquidity risk disclosure (IFRS compliance checklist)'},
            {'requirement': 'Bank reconciliation and independent bank confirmation held in the audit file (ISA 505)', 'status': 'Passed'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Cash and cash equivalents being USD 2,335,000 in the draft statement of financial position (2024: USD '
                '2,300,000) increased by USD 35,000, or 1.5%, year on year. The increase is slight and does not, on its own, '
                "indicate a change in the entity's liquidity profile. After the proposed RJE-01 debit adjustment of USD "
                '120,000, which reverses the duplicate vendor payment to Kestrel Components Ltd, the audited cash balance is '
                'USD 2,455,000, which is USD 155,000, or 6.7%, above the prior year. On the draft figures, cash of USD '
                '2,335,000 represents 18.8% of total assets of USD 12,408,275 (2024: 20.0% of USD 11,500,000), so liquidity '
                'remains comfortable; after RJE-01 the audited cash balance is USD 2,455,000 and the draft liquidity ratio is '
                'correspondingly higher. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The small net increase is due to customer receipts of USD 17,400,000 (including a USD 80,000 receipt on 31 '
                'December 2025 that was in transit at year-end) being almost entirely offset by vendor payments of USD '
                '11,865,000, operating cost and payroll outflows, capital expenditure of USD 600,000, finance costs of USD '
                '150,000 and income tax paid. The cash profile is therefore operating-inflow driven but capital-intensive: '
                'most of the collections were converted into inventory, settlement of payables and investment in plant and '
                'equipment, leaving only a modest year-end cash buffer. The bank reconciliation supports the closing balance: '
                'the independent confirmation from Synthetic Bank Ltd shows USD 2,285,000, to which the USD 80,000 deposit in '
                'transit is added and the USD 30,000 outstanding cheque is deducted, giving USD 2,335,000 with a nil '
                'reconciling difference. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'The principal exception affecting cash is the duplicate payment of invoice PI-2025-0187: two payments of USD '
                '120,000 each were made to Kestrel Components Ltd on 20 November and 18 December 2025, while only one '
                'purchase invoice was recognised. The duplicate payment over-debited trade payables and understated cash; '
                'RJE-01 restates cash upward by USD 120,000 and trade payables upward by the same amount, with no effect on '
                'profit or retained earnings. The bank confirmation (CONF-2025-001), the year-end bank reconciliation and the '
                'cash book are on file and agree after the deposit in transit and outstanding cheque. Because the item is a '
                'reclassification rather than a profit misstatement, it does not affect the draft opinion, but management '
                'must recover the duplicate amount from the supplier. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, the 1.5% increase in unaudited cash is slight and fully explained by the timing of customer '
                'receipts and vendor payments, while the 6.7% increase after RJE-01 reflects the correction of a balance '
                'sheet reclassification that has no profit effect. No unexplained or significant variance remains after '
                'RJE-01, and the IFRS presentation of cash and cash equivalents is consistent with Note 9. The IFRS 7 '
                'liquidity, credit-risk and maturity disclosures for cash and financial liabilities are presented in Notes 10 and 15 '
                '(IFRS 7 compliant); no loss allowance is recognised under IFRS 9, which remains a mandatory exception. '
            )},
        ],
    },
    "WP-04": {
        "fsli": 'Revenue', "statement_type": 'P&L',
        "statement": 'Statement of profit or loss — revenue (Note 2)',
        "basis": 'Agrees to trial balance account 4000 (revenue USD 18,000,000) and to 36 sales invoices.',
        "lead": [
            _row('Revenue', 'Cr', 18000000.0, [_adj('CJE-01', 'Dr', 180000.0, 'Reverse cut-off invoice INV-2025-0912 delivered after year-end')], 16800000.0, caption='Revenue — sale of manufactured components'),
        ],
        "analytics": [
            {'test': 'Revenue growth and gross margin', 'expectation': 'Growth within 5–10%; gross margin stable within 2 pp', 'actual': 'Revenue audited 17,820,000 vs prior 16,800,000 (+6.1%); gross margin 35.5% vs prior 35.1% (+0.4 pp)', 'variance': '+6.1% growth; +0.4 pp margin', 'threshold': '10% growth / 2 pp margin', 'conclusion': 'Within expectation after CJE-01'},
            {'test': 'December revenue and cut-off analytics', 'expectation': 'No manual revenue journals after the last delivery date; cut-off clean', 'actual': 'One manual journal on Saturday 27 Dec 2025 at 23:14 by ADMIN for USD 180,000 (INV-2025-0912); delivered 3 Jan 2026', 'variance': 'USD 180,000 overstatement', 'threshold': 'Nil cut-off differences', 'conclusion': 'Exception identified; CJE-01 proposed'},
            {'test': 'Invoice population and contract agreement', 'expectation': 'All invoices agree to contracts and delivery dates; no gaps in numbering', 'actual': '36 invoices: 35 routine invoices across 8 customers plus 1 manual cut-off journal; routine invoices matched to contracts and delivery dates', 'variance': 'No exceptions', 'threshold': 'Nil', 'conclusion': 'Population complete except cut-off invoice'},
        ],
        "disclosure": [
            {'requirement': 'IFRS 15 revenue recognition policy and cut-off disclosure — Note 2', 'status': 'Passed'},
            {'requirement': 'Disaggregated revenue, contract balances and significant judgements', 'status': 'Partial — disclosure not presented (IFRS compliance checklist)'},
            {'requirement': 'Revenue presented as a separate line item in the statement of profit or loss', 'status': 'Passed'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Revenue being USD 18,000,000 in the draft statement of profit or loss (2024: USD 16,800,000) increased by '
                'USD 1,200,000, or 7.1%, year on year. The increase is significant in absolute terms and lies at the upper '
                'end of the 5–10% expectation range. After CJE-01 of USD 180,000 (debit to revenue and credit to trade '
                'receivables) to reverse invoice INV-2025-0912 dated 27 December 2025 but delivered on 3 January 2026, '
                'audited revenue is USD 17,820,000, an increase of USD 1,020,000, or 6.1%, over the prior year. Gross margin '
                'being 36.1% on the draft figures (2024: 35.1%) moderates to 35.5% after CJE-01, which is still 0.4 '
                'percentage points above prior year and within the 2 percentage point tolerance. The variance therefore '
                'remains meaningful but is fully within the expected range once the cut-off exception is corrected. '
            )},
            {"heading": 'Why the revenue movement occurred', "text": (
                'The revenue increase is due to higher sales activity across the existing customer base rather than to a '
                'change in the customer mix or to a price increase: 36 sales invoices were recorded, comprising 35 routine '
                'invoices spread across eight customers and one manual cut-off journal, and all routine invoices were matched '
                'to the underlying customer contracts and delivery dates on or before 31 December 2025. Cost of sales '
                'increased by USD 600,000, or 5.5%, from USD 10,900,000 to USD 11,500,000, which is less than the 7.1% draft '
                'revenue growth; that operating leverage explains most of the slight gross margin improvement. After CJE-01 '
                'the revenue increase of 6.1% is more closely aligned with the 5.5% increase in cost of sales, leaving only a '
                '0.4 percentage point margin improvement, which is within the threshold. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'The revenue balance is corroborated by invoice-level testing, contract terms and external evidence. Invoice '
                'INV-2025-0912 was dated Saturday 27 December 2025 and posted as a manual journal by the system administrator '
                "at 23:14 that evening; the related goods were delivered on 3 January 2026 and the customer's confirmation "
                '(CONF-AR-2025-01, Vega Automotive Ltd) explicitly excludes the invoice because it was received in January. '
                'Contract CTR-2025-001 states that control transfers on delivery and title passes on delivery, so revenue for '
                'USD 180,000 was recognised before control transferred. No credit note had been issued by management by the '
                'date of the review. The remaining 35 invoices, totalling USD 17,820,000, were tested without exception and '
                'agree to the general ledger revenue account and to the customer contracts. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, draft revenue is overstated by the USD 180,000 cut-off invoice and audited revenue of USD '
                '17,820,000 represents a 6.1% increase over prior year, which is within the expected range and supported by '
                'invoice testing, contract delivery terms and the external confirmation that identified the exception. Gross '
                'margin is stable within tolerance. The related IFRS 15 disaggregation, contract balance and significant '
                'judgement disclosures are not presented; the incomplete IFRS 15 disclosures are a mandatory exception carried to the IFRS compliance checklist, but no '
                'unexplained revenue variance remains after CJE-01. '
            )},
        ],
    },
    "WP-28": {
        "fsli": 'Trade receivables', "statement_type": 'BS',
        "statement": 'Statement of financial position — current assets (Note 5)',
        "basis": 'Agrees to trial balance account 1100 (trade receivables USD 4,200,000).',
        "lead": [
            _row('Trade receivables', 'Dr', 4200000.0, [_adj('CJE-01', 'Cr', 180000.0, 'Reverse cut-off invoice INV-2025-0912 delivered after year-end')], 3600000.0, caption='Trade receivables'),
        ],
        "analytics": [
            {'test': 'AR roll-forward', 'expectation': 'Opening + revenue − customer receipts = closing', 'actual': '3,600,000 + 18,000,000 − 17,400,000 = 4,200,000 draft; 4,020,000 after CJE-01', 'variance': 'Nil', 'threshold': 'Nil difference', 'conclusion': 'Agrees to TB and debtor listing'},
            {'test': 'Receivables days (DSO)', 'expectation': '45–70 days', 'actual': 'Draft 85 days; audited 4,020,000 / 17,820,000 × 365 = 82 days (prior 78 days)', 'variance': '+4 days audited', 'threshold': '10 days', 'conclusion': 'Above the 45–70 day range (82 days audited; prior 78 days) due to revenue growth outpacing collections; no additional misstatement concluded'},
            {'test': 'External confirmations', 'expectation': 'Confirmations agree or differences are resolved', 'actual': '5 largest customers USD 3,637,000 (86.6%): 3 confirmed, 1 exception USD 180,000, 1 no reply with alternative procedures showing no difference', 'variance': 'USD 180,000 = CJE-01', 'threshold': 'Aggregate difference nil', 'conclusion': 'Difference isolated to cut-off invoice'},
            {'test': 'Expected credit loss allowance', 'expectation': 'ECL allowance recognised under IFRS 9', 'actual': 'No loss allowance recorded; no ageing-based ECL calculation', 'variance': 'Presentation / measurement gap', 'threshold': 'IFRS 9', 'conclusion': 'Partial — carried to IFRS compliance checklist'},
        ],
        "disclosure": [
            {'requirement': 'Trade receivables stated net of expected credit loss (IFRS 9) — Note 5', 'status': 'Partial — no loss allowance recorded (IFRS compliance checklist)'},
            {'requirement': 'Trade receivables ageing and credit risk disclosure (IFRS 7)', 'status': 'Partial — no ageing or credit risk disclosure presented'},
            {'requirement': 'Trade receivables presented as a separate current asset line item', 'status': 'Passed'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Trade receivables being USD 4,200,000 in the draft statement of financial position (2024: USD 3,600,000) '
                'increased by USD 600,000, or 16.7%, which is significantly faster than the 7.1% increase in draft revenue. '
                'After CJE-01 of USD 180,000 (credit to trade receivables and debit to revenue) to reverse invoice '
                'INV-2025-0912, audited trade receivables are USD 4,020,000, an increase of USD 420,000, or 11.7%, over prior '
                'year. The audited balance of USD 4,020,000 represents 32.9% of total assets adjusted for CJE-01 (USD '
                '12,228,275) (2024: 31.3% of USD 11,500,000), a slight increase in concentration. All receivables are due '
                'from trade customers, are unsecured and are presented as current assets; no expected credit loss allowance '
                'has been recorded against the balance. '
            )},
            {"heading": 'Why the receivables movement occurred', "text": (
                'The increase is explained by revenue growth outpacing collections: opening trade receivables of USD '
                '3,600,000 plus revenue of USD 18,000,000 less customer receipts of USD 17,400,000 reconciles exactly to the '
                'draft balance of USD 4,200,000. Customer receipts include a USD 80,000 deposit in transit received on 31 '
                'December 2025, so the collection cycle was slightly slower at the year-end than the receipt total alone '
                'suggests. Trade receivables days being 85 days on the draft balance (2024: 78 days) reduce to 82 days after '
                'CJE-01, an increase of 4 days on the audited basis and slightly above the 45–70 day expectation range. The '
                'lengthening is due to revenue growth outpacing collections rather than to the cut-off item alone: CJE-01 '
                'reduces DSO by about 3 days (from 85 to 82 days), and the remaining excess over prior year reflects the '
                'higher year-end revenue level; no evidence of a general deterioration in customer credit quality was '
                'identified in the receipts testing. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'Receivables are corroborated by an ageing analysis, the AR roll-forward, five positive external '
                'confirmations and subsequent receipts testing. The five largest customer balances, totalling USD 3,637,000 '
                'or 86.6% of the draft balance, were circularised: Helios Energy Pte Ltd, Atlas Rail Systems GmbH and Orion '
                'Medical Devices Inc confirmed their balances without difference; Vega Automotive Ltd confirmed USD 832,000 '
                'against books of USD 1,012,000, the USD 180,000 difference being invoice INV-2025-0912 delivered on 3 '
                'January 2026; and Cobalt Marine Services Ltd did not reply, with alternative procedures on post-year-end '
                'receipts and delivery documents identifying no difference. The confirmation exception is therefore isolated '
                'to the cut-off invoice and corrected by CJE-01. No expected credit loss allowance is recorded under IFRS 9 '
                'and no ageing-based credit risk disclosure is presented; the missing ECL allowance and methodology are a mandatory IFRS 9 exception carried to the IFRS compliance '
                'checklist. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, audited trade receivables of USD 4,020,000 are 11.7% higher than prior year and the roll- '
                'forward explains the balance exactly. The confirmation differences are isolated to the USD 180,000 cut-off '
                'invoice, which is corrected by CJE-01; the remaining confirmations and alternative procedures identified no '
                'difference. The audited collection period of 82 days is slightly above the expectation range due to the '
                'timing of year-end revenue, and the absence of an IFRS 9 expected credit loss allowance and credit risk '
                'disclosure is a measurement and presentation limitation. No unexplained trade receivables variance remains '
                'after CJE-01. '
            )},
        ],
    },
    "WP-05": {
        "fsli": 'Inventories', "statement_type": 'BS',
        "statement": 'Statement of financial position — current assets (Note 6)',
        "basis": 'Agrees to trial balance account 1200 (inventories USD 2,015,000).',
        "lead": [
            _row('Inventories', 'Dr', 2015000.0, [_adj('RJE-02', 'Dr', 85000.0, 'Record goods received before year-end, invoice PI-2025-0199')], 1800000.0, caption='Inventories at cost'),
        ],
        "analytics": [
            {'test': 'Inventory days', 'expectation': '55–75 days', 'actual': 'Audited 2,100,000 / 11,500,000 × 365 = 67 days (draft 64 days; prior 60 days)', 'variance': '+7 days', 'threshold': '15 days', 'conclusion': 'Increase explained by RJE-02 goods received not recorded'},
            {'test': 'Inventory roll-forward', 'expectation': 'Opening + purchases − cost of sales = closing', 'actual': '1,800,000 + 11,715,000 − 11,500,000 = 2,015,000 draft; + RJE-02 85,000 = 2,100,000', 'variance': 'Nil', 'threshold': 'Nil difference', 'conclusion': 'Agrees to TB after RJE-02'},
            {'test': 'Net realisable value and slow-moving stock', 'expectation': 'NRV assessment and write-down where required', 'actual': 'No ageing or NRV assessment provided; no write-down recorded', 'variance': 'Not tested', 'threshold': 'IAS 2', 'conclusion': 'Partial — carried to IFRS compliance checklist'},
        ],
        "disclosure": [
            {'requirement': 'IAS 2 inventories at cost and costing method — Note 6', 'status': 'Partial — no net realisable value assessment or cost-formula disclosure (IFRS compliance checklist)'},
            {'requirement': 'Inventory write-down / net realisable value disclosure', 'status': 'Partial — no NRV assessment presented'},
            {'requirement': 'Inventories presented as a separate current asset line item', 'status': 'Passed'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Inventories being USD 2,015,000 in the draft statement of financial position (2024: USD 1,800,000) increased '
                'by USD 215,000, or 11.9%, which is significantly faster than the 5.5% increase in cost of sales from USD '
                '10,900,000 to USD 11,500,000. After RJE-02 of USD 85,000 (debit to inventories and credit to trade payables) '
                'to record goods received on 30 December 2025 under invoice PI-2025-0199, audited inventories are USD '
                '2,100,000, an increase of USD 300,000, or 16.7%, over prior year. Inventory days being 64 days on the draft '
                'balance (2024: 60 days) extend to 67 days after RJE-02, an increase of 7 days but still within the 55–75 day '
                'expectation range. Draft inventories of USD 2,015,000 represent 16.2% of total assets of USD 12,408,275 '
                '(2024: 15.7% of USD 11,500,000), and after RJE-02 the audited balance is USD 2,100,000. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The inventory increase is due to the timing of year-end purchases and the unrecorded liability adjustment '
                'rather than to an accumulation of slow-moving stock: opening inventory of USD 1,800,000 plus recorded '
                'purchases of USD 11,715,000 less cost of sales of USD 11,500,000 equals the draft balance of USD 2,015,000, '
                'and adding the USD 85,000 goods received not recorded gives the audited balance of USD 2,100,000. Purchases '
                'recorded in the ledger increased from the prior-year cost of sales of USD 10,900,000 to USD 11,715,000, '
                'consistent with the 5.5% increase in cost of sales and the higher revenue base. No write-down, obsolescence '
                'provision or slow-moving inventory listing was provided by management, so the increase cannot be tested '
                'against an ageing profile; that limitation is carried to the IFRS compliance checklist rather than being '
                'treated as a quantified misstatement. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'The inventory balance is supported by the inventory roll-forward, vouching of purchase invoices to goods '
                'received notes and cut-off testing around 31 December 2025. Thirty-one purchase invoices were reviewed: 29 '
                'routine invoices matched their purchase orders, goods received notes and the general ledger; invoice '
                'PI-2025-0187 was paid twice and is reported in the trade payables workpaper; and invoice PI-2025-0199 from '
                'Orion Industrial Supplies, for goods received on 30 December 2025 for USD 85,000, was not recorded in the '
                'general ledger extract, which is the reason inventories are understated by USD 85,000 and RJE-02 is '
                'proposed. No other goods received notes around year-end were unmatched to invoices. No physical inventory '
                'count was simulated in the dataset, and no net realisable value assessment was provided; both limitations '
                'are recorded. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, the inventory increase of 11.9% on the draft balance is significant relative to the 5.5% '
                'increase in cost of sales and is fully explained by the USD 85,000 unrecorded purchase and year-end purchase '
                'timing; after adjustment inventories increase by 16.7% and inventory days of 67 remain within the 55–75 day '
                'expectation range. No unexplained inventory variance remains after RJE-02. The absence of an inventory '
                'count, a cost-formula disclosure and a net realisable value assessment means IAS 2 is an exception (mandatory '
                'cost-formula disclosure not met, plus EX-03) in the IFRS compliance checklist; the inventory balance otherwise agrees to the trial '
                'balance and the roll-forward. '
            )},
        ],
    },
    "WP-29": {
        "fsli": 'Trade payables', "statement_type": 'BS',
        "statement": 'Statement of financial position — current liabilities (Note 7)',
        "basis": 'Agrees to trial balance account 2000 (trade payables USD 1,850,000).',
        "lead": [
            _row('Trade payables', 'Cr', 1850000.0, [_adj('RJE-01', 'Cr', 120000.0, 'Reverse duplicate vendor payment PI-2025-0187'), _adj('RJE-02', 'Cr', 85000.0, 'Record goods received before year-end, invoice PI-2025-0199')], 2000000.0, caption='Trade payables'),
        ],
        "analytics": [
            {'test': 'Payable days and AP roll-forward', 'expectation': 'AP roll-forward agrees after known adjustments', 'actual': 'Opening 2,000,000 + purchases 11,800,000 − payments 11,865,000 = 1,935,000; TB 1,850,000 + RJE-01 120,000 + RJE-02 85,000 = 2,055,000', 'variance': 'Nil unexplained', 'threshold': 'Nil unexplained', 'conclusion': 'Reconciles after RJE-01 and RJE-02'},
            {'test': 'Duplicate payment testing', 'expectation': 'No invoice paid more than once', 'actual': 'PI-2025-0187 paid twice: USD 120,000 on 20 Nov and USD 120,000 on 18 Dec 2025', 'variance': 'USD 120,000 duplicate', 'threshold': 'Nil', 'conclusion': 'Exception; RJE-01 proposed'},
            {'test': 'Search for unrecorded liabilities', 'expectation': 'All goods received before year-end are recorded', 'actual': 'PI-2025-0199, GRN 30 Dec 2025, USD 85,000 not in the GL extract', 'variance': 'USD 85,000 unrecorded', 'threshold': 'Nil', 'conclusion': 'Exception; RJE-02 proposed'},
        ],
        "disclosure": [
            {'requirement': 'Trade payables — Note 7 (unsecured, normally settled within 30 days)', 'status': 'Passed'},
            {'requirement': 'Trade payables presented as a separate current liability line item', 'status': 'Passed'},
            {'requirement': 'Goods received not invoiced / unrecorded liabilities disclosure', 'status': 'Partial — no separate GRNI disclosure presented'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Trade payables being USD 1,850,000 in the draft statement of financial position (2024: USD 2,000,000) appear '
                'to have decreased by USD 150,000, or 7.5%, which at first sight suggests faster supplier settlement. After '
                'RJE-01 of USD 120,000 (credit to trade payables and debit to cash) to reverse the duplicate vendor payment '
                'to Kestrel Components Ltd and RJE-02 of USD 85,000 (credit to trade payables and debit to inventories) to '
                'record goods received on 30 December 2025 under invoice PI-2025-0199, audited trade payables are USD '
                '2,055,000, a slight increase of USD 55,000, or 2.75%, over prior year. The apparent decrease is due to the '
                'duplicate payment and the unrecorded year-end liability rather than to faster settlement, and it is reversed '
                'once the two reclassification entries are reflected. Draft trade payables of USD 1,850,000 represent 14.9% '
                'of total assets of USD 12,408,275 (2024: 17.4% of USD 11,500,000); after RJE-01 and RJE-02 the audited '
                'balance is USD 2,055,000. Trade payables are unsecured and carry standard 30-day supplier terms. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The draft decrease is misleading: the AP roll-forward shows opening USD 2,000,000 plus purchases of USD '
                '11,800,000 less payments of USD 11,865,000, giving USD 1,935,000, which is USD 85,000 above the trial '
                'balance. That difference is the unrecorded liability for invoice PI-2025-0199. In addition, payments of USD '
                '11,865,000 include a duplicate payment of USD 120,000 for invoice PI-2025-0187; reversing that duplicate '
                'increases trade payables by USD 120,000 and cash by the same amount without affecting profit. Once RJE-01 '
                'and RJE-02 are recorded, trade payables increase slightly to USD 2,055,000. Payable days being 59 days on '
                'the draft balance (2024: 67 days) extend to 65 days after the two entries, which is within the normal 30-day '
                'credit term profile adjusted for month-end processing. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'The purchase-cycle exceptions were identified through duplicate-payment testing, three-way match testing and '
                'supplier statement reconciliations. Invoice PI-2025-0187 was paid twice (USD 120,000 on 20 November and USD '
                '120,000 on 18 December 2025) for a single recognised invoice, overstating cash payments and over-debiting '
                'trade payables; invoice PI-2025-0199 for goods received on 30 December 2025 was missing from the general '
                'ledger extract and understates trade payables and inventories by USD 85,000. No other differences were '
                'identified across the purchase ledger population of 31 invoices, and after RJE-01 and RJE-02 the AP sub- '
                'ledger, goods receipt records and payment files agree. Supplier statements for the major vendors were '
                'reviewed without further exception, and no supplier finance arrangements were identified. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, the apparent 7.5% decrease in trade payables is reversed to a slight increase of 2.75% once '
                'RJE-01 and RJE-02 are reflected, and the two exceptions are isolated to the duplicate payment and the '
                'unrecorded year-end liability. Payable days of 65 after adjustment are consistent with prior year and the '
                'supplier terms. Trade payables presentation and the Note 7 disclosure pass, but unrecorded liabilities and '
                'goods received not billed are not separately disclosed in the draft statements, which is carried as a disclosure matter '
                'to the IFRS compliance checklist. No unexplained trade payables variance remains after RJE-01 and RJE-02. '
            )},
        ],
    },
    "WP-30": {
        "fsli": 'Accruals', "statement_type": 'BS',
        "statement": 'Statement of financial position — current liabilities (accruals line item)',
        "basis": 'Agrees to trial balance account 2100 (accruals USD 800,000); no adjustment proposed.',
        "lead": [
            _row('Accruals', 'Cr', 800000.0, [], 700000.0, caption='Accruals'),
        ],
        "analytics": [
            {'test': 'Accruals to operating expenses ratio', 'expectation': 'Stable within 2 pp', 'actual': '800,000 / 4,200,000 = 19.0% (prior 700,000 / 3,700,000 = 18.9%)', 'variance': '+0.1 pp', 'threshold': '2 pp', 'conclusion': 'Within expectation'},
            {'test': 'Operating expense and accrual growth', 'expectation': 'Accrual growth in line with operating expenses', 'actual': 'Operating expenses +500,000 (+13.5%); accruals +100,000 (+14.3%)', 'variance': 'In line', 'threshold': '5 pp', 'conclusion': 'Explained; no exception'},
            {'test': 'Search for unrecorded accruals', 'expectation': 'No unrecorded accruals in post-year-end payments', 'actual': 'January–February 2026 invoices and payments reviewed; no unrecorded accruals identified', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'No exception'},
        ],
        "disclosure": [
            {'requirement': 'Accruals presented as a separate line item within current liabilities', 'status': 'Passed'},
            {'requirement': 'Accruals note / other payables disclosure', 'status': 'Partial — no separate note presented in the draft statements'},
            {'requirement': 'Accruals classification and completeness', 'status': 'Passed'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Accruals being USD 800,000 in the draft statement of financial position (2024: USD 700,000) increased by USD '
                '100,000, or 14.3%, year on year. The increase is modest in absolute terms and slightly above the 13.5% '
                'increase in operating expenses from USD 3,700,000 to USD 4,200,000. On the draft figures, accruals of USD '
                '800,000 represent 19.0% of operating expenses of USD 4,200,000 (2024: 18.9%) and 6.4% of total assets of USD '
                '12,408,275 (2024: 6.1% of USD 11,500,000). No audit adjustment is proposed against accruals: RJE-01 and '
                'RJE-02 affect cash, trade payables and inventories only, and the audit difference of USD 85,000 relates to '
                'an unrecorded liability presented in trade payables rather than in accruals. Accruals are presented as a '
                'separate line item within current liabilities. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The increase in accruals is due to the higher operating cost base and the timing of year-end expense '
                'recognition rather than to any identified misstatement. Operating expenses rose by USD 500,000 year on year, '
                'driven largely by employee benefit costs and other operating cost accruals, while accruals rose by USD '
                '100,000; the accrual-to-operating-expense ratio moved only from 18.9% to 19.0%, so the movement is '
                'proportionate and explained. The accrual schedule was reviewed for completeness against January and February '
                '2026 payments and supplier invoices; no material expense incurred before 31 December 2025 was identified '
                'that had not been provided for or recorded. The increase is slight relative to the income statement and does '
                "not indicate any change in the entity's accounting policy for accruals. "
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'Procedures performed over accruals comprised agreement of the accrual schedule to the trial balance account '
                '2100, recalculation of the accrued amounts, comparison of operating expenses and accruals year on year, '
                'vouching of accrual support for items above performance materiality, and a search for unrecorded accruals '
                'through review of post-year-end invoices and payments. No exception was identified: the schedule agrees to '
                'the ledger, the arithmetic is accurate and no unsupported accruals were found. Accruals around year-end were '
                'not reversed in January 2026 without supporting evidence. Trade payables and accruals are presented '
                'separately, and no offsetting against prepayments was identified; note disclosure is limited to the caption '
                'amount in the draft statements. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, the 14.3% increase in accruals is slightly above the 13.5% increase in operating expenses but '
                'is explained by the higher cost base, with the accrual ratio stable at 19.0%. Recalculation, vouching and '
                'the search for unrecorded accruals identified no exception and no audit adjustment is required. The balance '
                'is correctly classified within current liabilities; the absence of a separate accruals note is a '
                'presentation enhancement rather than a misstatement and is carried as an enhancement matter in the IFRS compliance '
                'checklist. No unexplained accruals variance remains. '
            )},
        ],
    },
    "WP-06": {
        "fsli": 'Property, plant and equipment', "statement_type": 'BS',
        "statement": 'Statement of financial position — non-current assets (Note 3)',
        "basis": 'PPE agrees to trial balance account 1500 (cost USD 5,400,000) less account 1510 (accumulated depreciation USD 2,341,725) = USD 3,058,275.',
        "lead": [
            _row('Property, plant and equipment', 'Dr', 3058275.0, [_adj('CJE-02', 'Cr', 150000.0, 'Remove unsupported addition FA-2025-004, invoice CAP-2025-999'), _adj('CJE-02', 'Dr', 27000.0, 'Reverse depreciation on the unsupported addition FA-2025-004'), _adj('CJE-03', 'Cr', 3600.0, 'Under-recorded depreciation on FA-2021-003')], 3000000.0, caption='Property, plant and equipment — net book value'),
        ],
        "analytics": [
            {'test': 'Depreciation charge recalculation', 'expectation': 'Straight-line over useful lives; no exceptions', 'actual': 'Expected 545,325 vs recorded 541,725; difference 3,600 (FA-2021-003)', 'variance': '3,600 under-recorded', 'threshold': 'Clearly trivial 9,000', 'conclusion': 'Exception identified; CJE-03 proposed'},
            {'test': 'PPE roll-forward and capex', 'expectation': 'Opening cost + additions − disposals = closing cost', 'actual': 'Opening 4,800,000 + additions 600,000 = 5,400,000; capex 3.3% of revenue', 'variance': 'Nil', 'threshold': 'Nil difference', 'conclusion': 'Agrees; CJE-02 removes unsupported 150,000 addition'},
            {'test': 'NBV movement', 'expectation': 'NBV movement explained by additions and depreciation', 'actual': 'NBV 3,058,275 draft (+1.9%) vs 3,000,000 prior; 2,931,675 audited (−2.3%) after CJE-02/CJE-03', 'variance': '−126,600 adjustments', 'threshold': '+/−5%', 'conclusion': 'Explained'},
        ],
        "disclosure": [
            {'requirement': 'IAS 16 cost, accumulated depreciation, additions and depreciation charge — Note 3', 'status': 'Passed'},
            {'requirement': 'IAS 16 reconciliation of net book value movement and useful lives', 'status': 'Partial — not presented in the draft statements'},
            {'requirement': 'IAS 36 impairment indicators', 'status': 'Passed — no indicators identified'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Property, plant and equipment being USD 3,058,275 net book value in the draft statement of financial '
                'position (2024: USD 3,000,000) increased by USD 58,275, or 1.9%, a slight movement at the net level. Gross '
                'cost being USD 5,400,000 (2024: USD 4,800,000) increased significantly by USD 600,000, or 12.5%, due to '
                'additions during the year, while accumulated depreciation being USD 2,341,725 (2024: USD 1,800,000) '
                'increased by USD 541,725, or 30.1%. After CJE-02 (credit USD 150,000 to cost and debit USD 27,000 to '
                'accumulated depreciation to remove unsupported addition FA-2025-004 and reverse its depreciation) and CJE-03 '
                '(credit USD 3,600 to accumulated depreciation), audited net book value is USD 2,931,675, a decrease of USD '
                '68,325, or 2.3%, versus prior year and a swing of USD 126,600 from the draft balance. Draft PPE of USD '
                '3,058,275 represents 24.6% of total assets of USD 12,408,275 (2024: 26.1% of USD 11,500,000); after CJE-02 '
                'and CJE-03 the audited balance is USD 2,931,675. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The USD 600,000 cost increase is due to three additions: a CNC machining centre of USD 280,000 (FA-2025-001, '
                'capitalised 15 March 2025), a packaging line upgrade of USD 170,000 (FA-2025-002, capitalised 10 July 2025) '
                'and an automated inspection unit of USD 150,000 (FA-2025-004, capitalised 15 November 2025). The first two '
                'additions are supported by capital expenditure invoices CAP-2025-001 and CAP-2025-002 and were included in '
                'the physical count. The third addition, recorded with invoice reference CAP-2025-999, has no supporting '
                'invoice in the capex register and was not included in the physical count sheet, so the USD 150,000 cost and '
                'associated USD 27,000 depreciation (five-year life with 10% residual value) are unsupported and are removed '
                'or reversed by CJE-02. The remaining USD 3,600 depreciation difference is due to the office fit-out '
                'FA-2021-003 being recorded at USD 86,400 rather than the recalculated USD 90,000. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'The depreciation recalculation across the fixed asset register identified an aggregate expected charge of '
                'USD 545,325 against recorded depreciation of USD 541,725, a difference of USD 3,600. Although the difference '
                'is below the clearly trivial threshold of USD 9,000, it is a known misstatement and is proposed for '
                'correction through CJE-03. The cost and accumulated depreciation roll-forward agrees: opening cost USD '
                '4,800,000 plus additions USD 600,000 equals USD 5,400,000, and opening accumulated depreciation USD '
                '1,800,000 plus the charge USD 541,725 equals USD 2,341,725. Of the three additions, only FA-2025-004 lacked '
                'a capex invoice and a physical count record; the remaining assets were inspected in the count sheet and '
                'agreed to the register, and no disposals or idle assets were identified. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, the 1.9% net increase in PPE on the draft balance is slight, but the gross additions of USD '
                '600,000 are significant and include an unsupported USD 150,000 asset that is removed by CJE-02; after '
                'adjustment PPE decreases by 2.3% against prior year. The USD 3,600 depreciation miscalculation is corrected '
                'by CJE-03, and the roll-forward, physical count and useful-life review support the remaining balance. The '
                'IAS 16 exception (EX-04 / EX-05) and the disclosed useful lives of 5 to 10 years are carried to the IFRS compliance '
                'checklist; no unexplained PPE variance remains after CJE-02 and CJE-03. '
            )},
        ],
    },
    "WP-31": {
        "fsli": 'Intangible assets', "statement_type": 'BS',
        "statement": 'Statement of financial position — non-current assets (intangible assets line item)',
        "basis": 'Agrees to trial balance account 1600 (intangible assets USD 500,000); no adjustment proposed.',
        "lead": [
            _row('Intangible assets', 'Dr', 500000.0, [], 500000.0, caption='Intangible assets (brand and customer relationships)'),
        ],
        "analytics": [
            {'test': 'Carrying amount roll-forward', 'expectation': 'Opening + additions − amortisation = closing', 'actual': 'Opening 500,000; no additions, disposals or amortisation; closing 500,000 agrees to TB', 'variance': 'Nil', 'threshold': 'Nil difference', 'conclusion': 'Agrees; amortisation policy not evidenced'},
            {'test': 'Recoverable amount headroom', 'expectation': 'Recoverable amount exceeds carrying amount', 'actual': 'Management expert: 13.8m vs 12.4m carrying; headroom 1.4m (11.3% of carrying)', 'variance': 'Headroom 1.4m', 'threshold': 'Headroom > 0', 'conclusion': 'No impairment indicated; sensitivity analysis missing'},
            {'test': 'Amortisation and useful life assessment', 'expectation': 'Finite useful life amortised; indefinite life tested annually', 'actual': 'No amortisation recorded and useful lives not disclosed', 'variance': 'Disclosure gap', 'threshold': 'IAS 38', 'conclusion': 'Partial — carried to IFRS compliance checklist'},
        ],
        "disclosure": [
            {'requirement': 'IAS 38 useful lives, amortisation basis and impairment assessment', 'status': 'Partial — useful life and amortisation not disclosed (IFRS compliance checklist)'},
            {'requirement': 'IAS 36 recoverable amount, key assumptions and sensitivity analysis', 'status': 'Partial — recoverable amount not disclosed; no sensitivity analysis (IFRS compliance checklist)'},
            {'requirement': 'Intangible assets presented as a separate non-current asset line item', 'status': 'Passed'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Intangible assets being USD 500,000 in the draft statement of financial position (2024: USD 500,000) are '
                'unchanged year on year, a nil movement that is neither significant nor unexpected. The balance represents '
                '4.0% of total assets of USD 12,408,275 (2024: 4.3% of USD 11,500,000) and comprises the brand and customer '
                'relationships recognised by the entity. No additions, disposals, revaluations or amortisation were recorded '
                'in 2025, and no accumulated amortisation is presented separately. No audit adjustment is proposed against '
                'the carrying amount; the balance agrees to trial balance account 1600 and to the intangible asset register. '
                'The audit focus is therefore on whether the carrying amount is supported by the recoverable amount and '
                'whether the accounting policy and disclosures comply with IAS 38 and IAS 36. '
            )},
            {"heading": 'Why the balance is unchanged', "text": (
                'The balance is unchanged because no intangible assets were acquired or disposed of during 2025 and '
                'management has not recorded any amortisation charge on the brand and customer relationships. The absence of '
                "amortisation is due to management's view that the assets have indefinite useful lives, although no formal "
                'useful-life assessment has been documented in the file. The balance therefore does not change through the '
                'income statement, and the slight decrease in the ratio to total assets from 4.3% to 4.0% is due only to the '
                'growth in total assets. The key judgement is whether indefinite-life treatment is supportable and whether '
                'the annual impairment test demonstrates that the recoverable amount exceeds the carrying amount. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'The audit evidence comprises the intangible asset register, board minutes, the January–February 2026 '
                "management accounts and management's expert valuation report. The expert report states a recoverable amount "
                'of USD 13.8 million for the cash-generating unit against a carrying amount of USD 12.4 million, giving '
                'headroom of USD 1.4 million, or 11.3% of the carrying amount, and concludes that no impairment is indicated. '
                'The forecast was corroborated to board minutes dated 18 February 2026 and to the January–February 2026 '
                'management accounts, which were in line with budget. The report does not include a sensitivity analysis over '
                'the key assumptions, and the useful lives and amortisation basis of the intangible assets are not disclosed; '
                'both are recorded as limitations and carried to the IFRS compliance checklist. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, intangible assets are unchanged at USD 500,000 and the carrying amount agrees to the register '
                "and trial balance. No impairment is indicated on management's expert valuation, which shows headroom of USD "
                '1.4 million over the carrying amount, and the supporting forecast was corroborated to board minutes and '
                'subsequent management accounts. The absence of a sensitivity analysis is a limitation in the expert review '
                'workpaper; IAS 36 is a best-practice enhancement and the missing IAS 38 useful-life and amortisation disclosures '
                'are a mandatory exception in the IFRS compliance checklist. No quantified intangible asset adjustment is proposed; no '
                'unexplained variance remains. '
            )},
        ],
    },
    "WP-07": {
        "fsli": 'Employee benefits expense', "statement_type": 'P&L',
        "statement": 'Statement of profit or loss — operating expenses (employee benefits component)',
        "basis": 'Payroll register gross pay of USD 1,008,000 (13 records), a component of operating expenses (USD 4,200,000) in the trial balance. Provisional CJE-04 (USD 12,000 Cr for potential ghost-employee indicator EMP-999) is not recognised in the audited balance pending the payroll ledger (PBC-20; possible misstatement, not quantified).',
        "lead": [
            _row('Employee benefits expense', 'Dr', 1008000.0, [], None, caption='Employee benefits expense — payroll register gross', prior_note='Prior-year payroll is not separately presented in the prior-year trial balance extract.'),
        ],
        "analytics": [
            {'test': 'Headcount reconciliation', 'expectation': 'Payroll register headcount = HR master (12 employees)', 'actual': 'Payroll register 13 vs HR master 12; 1 potential ghost-employee indicator EMP-999', 'variance': '1 employee (USD 12,000 gross / 9,600 net)', 'threshold': 'Nil', 'conclusion': 'Possible misstatement (scope limitation); provisional CJE-04 pending payroll ledger'},
            {'test': 'Average gross pay per employee', 'expectation': 'Average within HR master salary band of USD 48,000–120,000', 'actual': 'Payroll register USD 1,008,000 / 12 master employees = USD 84,000 average gross; provisional CJE-04 USD 12,000 not recognised', 'variance': 'Within band', 'threshold': 'Band 48,000–120,000', 'conclusion': 'Reasonable; provisional CJE-04 pending payroll ledger'},
            {'test': 'Payroll to GL and bank linkage', 'expectation': 'Payroll register agrees to the GL payroll journal', 'actual': 'No payroll journal included in the GL extract', 'variance': 'Scope limitation PBC-20', 'threshold': 'Nil', 'conclusion': 'Scope limitation carried to RV-05'},
        ],
        "disclosure": [
            {'requirement': 'IAS 19 employee benefit expense disclosure — Note 13 presented; scope limitation (possible misstatement pending payroll ledger)', 'status': 'Passed — scope limitation noted'},
            {'requirement': 'Key management personnel compensation USD 420,000 — Note 11', 'status': 'Passed'},
            {'requirement': 'Post-employment benefit plans', 'status': 'Not applicable — no plan exists'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Employee benefits expense being USD 1,008,000 on the draft payroll register (13 records) is presented as a '
                'component of operating expenses of USD 4,200,000 (2024: USD 3,700,000); prior-year payroll is not separately '
                'presented in the prior-year trial balance extract, so a like-for-like prior-year variance is not available. '
                'The draft amount represents 24.0% of draft operating expenses. Provisional CJE-04 (credit USD 12,000 for the '
                'potential ghost-employee indicator EMP-999, pending payroll ledger) is not recognised in the audited balance; '
                'audited employee benefits expense is USD 1,008,000. Measured across the 12 master employees the average gross '
                'cost is USD 84,000, within the HR master salary band of USD 48,000 to USD 120,000. Operating expenses overall '
                'increased by USD 500,000, or 13.5%, year on year, and audited payroll cost represents 23.2% of audited '
                'operating expenses of USD 4,350,000. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                "The only exception indicator identified in the payroll population is a potential ghost employee: EMP-999 'J. Doe' "
                'appears in the payroll register with annual gross pay of USD 12,000, net pay of USD 9,600 and bank account '
                'SG-9999, but no matching employee exists in the HR master (12 employees, EMP-001 to EMP-012) and bank '
                'account SG-9999 is not linked to any master employee. The discrepancy is slight in dollar terms (1.2% of '
                'draft gross payroll) and is below performance materiality, but it is significant in nature due to its fraud '
                'risk characteristics. Headcount per the trial balance is 12 against 13 payroll records, and the only '
                'difference between the register and the HR master is EMP-999. The remaining 12 employees have matched bank '
                'accounts and gross pay within the approved salary band. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'Payroll analytical procedures comprised a headcount reconciliation between the payroll register and the HR '
                'master, an average gross pay test against the HR salary band, and a payroll-to-general-ledger and bank '
                'linkage test. The headcount test identified one potential ghost-employee indicator and provisional CJE-04 would remove USD '
                '12,000 from gross payroll if confirmed; because the net payment of USD 9,600 has already left the bank, it should be '
                'investigated and recovered. The payroll-to-GL linkage could not be completed because the GL extract contains '
                'no payroll journal, which is a scope limitation (PBC-20) carried to the Independent Review Agent as '
                'challenge RV-05. Consequently the audited payroll figure of USD 1,008,000 is based on the payroll register '
                'rather than on a ledger-tied balance; provisional CJE-04 of USD 12,000 is not recognised. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, the payroll balance cannot be compared meaningfully with a prior-year payroll figure because '
                'payroll is not separately disclosed in the prior-year trial balance, and the linkage to the general ledger '
                'is limited by PBC-20. On the evidence available, the only exception indicator is the potential USD 12,000 gross ghost-employee payment, '
                'which is below overall materiality and not pervasive; because the payroll ledger journal was not provided, it is treated as a '
                'scope limitation and a possible misstatement rather than a confirmed adjustment. Note 13 presents the IAS 19 employee '
                'benefit disclosure (compliant with a scope-limitation note), and the payroll scope limitation remains '
                'open for partner follow-up. No other payroll variance remains unexplained. '
            )},
        ],
    },
    "WP-32": {
        "fsli": 'Cost of sales', "statement_type": 'P&L',
        "statement": 'Statement of profit or loss — cost of sales',
        "basis": 'Agrees to trial balance account 5000 (cost of sales USD 11,500,000) and to the inventory relief journal COGS-2025; no adjustment proposed.',
        "lead": [
            _row('Cost of sales', 'Dr', 11500000, [], 10900000, caption='Cost of sales'),
        ],
        "analytics": [
            {'test': 'Cost of sales ratio and gross margin', 'expectation': 'Cost ratio stable within 2 pp; gross margin within 2 pp', 'actual': 'Cost of sales USD 11,500,000 = 63.9% of draft revenue (2024: 64.9%); gross margin 36.1% draft / 35.5% audited vs prior 35.1%', 'variance': '−1.0 pp cost ratio; +0.4 pp audited margin', 'threshold': '2 pp', 'conclusion': 'Within expectation'},
            {'test': 'Inventory and purchase roll-forward', 'expectation': 'Opening inventory + purchases − closing inventory = cost of sales', 'actual': '1,800,000 + 11,800,000 − 2,100,000 = 11,500,000', 'variance': 'Nil', 'threshold': 'Nil difference', 'conclusion': 'Agrees after RJE-02'},
            {'test': 'Cut-off testing of purchases and cost of sales', 'expectation': 'No cost of sales cut-off errors', 'actual': '31 purchase invoices and GRNs tested; PI-2025-0199 USD 85,000 recorded via RJE-02 in inventory and payables; no cost of sales effect', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'No cut-off exception'},
        ],
        "disclosure": [
            {'requirement': 'Cost of sales presented as a separate line item in the statement of profit or loss', 'status': 'Passed'},
            {'requirement': 'IAS 2 inventory costing method / cost formula underlying cost of sales', 'status': 'Partial — no cost formula disclosed (IFRS compliance checklist)'},
            {'requirement': 'Disclosure of purchases and cost of sales breakdown', 'status': 'Partial — no breakdown note presented'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Cost of sales being USD 11,500,000 in the draft statement of profit or loss (2024: USD 10,900,000) increased '
                'by USD 600,000, or 5.5%, year on year. The increase is moderate and below the 7.1% increase in draft '
                'revenue, which explains the slight increase in gross margin from 35.1% in 2024 to 36.1% on the draft figures '
                '(35.5% after CJE-01). Cost of sales represents 63.9% of draft revenue (2024: 64.9%). No audit adjustment is '
                'proposed against cost of sales: inventory cut-off adjustment RJE-02 of USD 85,000 records goods received '
                'before year-end as inventory and trade payables without changing the cost of sales charge, and the revenue '
                'cut-off adjustment CJE-01 is presented against revenue only. Audited cost of sales is therefore unchanged at '
                'USD 11,500,000. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The increase is due to higher sales activity rather than to a change in the cost structure: cost of sales '
                'rose by USD 600,000 while revenue rose by USD 1,200,000, so the incremental gross margin on the additional '
                'volume is higher than the prior-year average. The gross-margin movement is fully explained by the revenue '
                'mix and the year-end cut-off item: on an audited basis revenue of USD 17,820,000 less cost of sales of USD '
                '11,500,000 gives gross profit of USD 6,320,000 and a gross margin of 35.5%, only 0.4 percentage points above '
                'the prior year and within the 2 percentage point tolerance. Opening inventory of USD 1,800,000 plus full '
                'purchases of USD 11,800,000 less audited closing inventory of USD 2,100,000 also equals cost of sales of USD '
                '11,500,000, which confirms the arithmetic of the roll-forward. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'Cost of sales is supported by the inventory roll-forward, agreement to the inventory relief journal '
                'COGS-2025 dated 31 December 2025 (USD 11,500,000), agreement to trial balance account 5000 and review of the '
                'purchase ledger. Thirty-one purchase invoices were reviewed: 29 routine invoices matched their goods '
                'received notes and the ledger; invoice PI-2025-0187 was paid twice and is reported in trade payables; '
                'invoice PI-2025-0199 related to goods received on 30 December 2025 and was recorded through RJE-02 as '
                'inventory and trade payable, with no cost of sales effect. The 47 manual reclassification/reversal pairs '
                'touching account 5000 were inspected and all reverse within 30 days, leaving no residual balance. No other '
                'cost of sales cut-off or costing exception was identified. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, cost of sales increased by 5.5% to USD 11,500,000, which is slightly below the 7.1% growth in '
                'draft revenue and consistent with a modest improvement in gross margin. The balance agrees to the inventory '
                'relief journal, the inventory roll-forward and the trial balance, and no adjustment is proposed. Gross '
                'margin on an audited basis is 35.5%, within 0.4 percentage points of prior year and inside tolerance. The '
                'inventory costing-method disclosure is a mandatory requirement not met under IAS 2 and is carried to the IFRS compliance '
                'checklist; no unexplained cost of sales variance remains. '
            )},
        ],
    },
    "WP-33": {
        "fsli": 'Operating expenses', "statement_type": 'P&L',
        "statement": 'Statement of profit or loss — operating expenses',
        "basis": 'Agrees to trial balance account 6000 (operating expenses USD 4,200,000); audited operating expenses USD 4,350,000 after CJE-02 Dr 150,000 (unsupported PPE addition). Provisional CJE-04 Cr 12,000 is NOT included in the audited figure (possible misstatement pending payroll ledger, PBC-20).',
        "lead": [
            _row('Operating expenses', 'Dr', 4200000, [_adj('CJE-02', 'Dr', 150000, 'Unsupported PPE addition FA-2025-004 reclassified to operating expenses')], 3700000, caption='Operating expenses'),
        ],
        "analytics": [
            {'test': 'Operating expense ratio and growth', 'expectation': 'Growth in line with revenue; ratio movement within 3 pp', 'actual': 'Draft +13.5% vs revenue +7.1%; audited +17.6% after CJE-02 only; 24.4% of audited revenue (prior 22.0%)', 'variance': '+2.4 pp audited', 'threshold': '3 pp', 'conclusion': 'Explained by CJE-02 and payroll growth; within 3 pp'},
            {'test': 'Monthly accrual run-rate', 'expectation': 'Twelve monthly accruals at USD 350,000 each', 'actual': '12 × 350,000 = 4,200,000; agrees to GL account 6000', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'Agrees'},
            {'test': 'Payroll within operating expenses', 'expectation': 'Payroll register USD 1,008,000 agrees to HR master', 'actual': '13 payroll records vs 12 HR employees; potential ghost-employee indicator EMP-999 USD 12,000; provisional CJE-04 not recognised; payroll USD 1,008,000 included', 'variance': 'USD 12,000 (provisional)', 'threshold': 'Nil', 'conclusion': 'Possible misstatement (scope limitation); provisional CJE-04 pending payroll ledger'},
        ],
        "disclosure": [
            {'requirement': 'Operating expenses presented as a separate line item in the statement of profit or loss', 'status': 'Passed'},
            {'requirement': 'Breakdown of operating expenses by nature', 'status': 'Partial — no breakdown note presented'},
            {'requirement': 'Employee benefits expense disclosure within operating expenses (IAS 19) — Note 13 presented', 'status': 'Passed — scope limitation noted (possible misstatement pending payroll ledger)'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Operating expenses being USD 4,200,000 in the draft statement of profit or loss (2024: USD 3,700,000) '
                'increased by USD 500,000, or 13.5%, a significant increase ahead of the 7.1% growth in draft revenue. The '
                'balance includes the USD 1,008,000 payroll cost recorded in the payroll register and the monthly operating '
                'cost accruals. After CJE-02 (debit USD 150,000 to operating expenses to remove the unsupported PPE addition '
                'FA-2025-004), audited operating expenses are USD 4,350,000, an increase of USD 650,000, or 17.6%, over prior '
                'year. Provisional CJE-04 (credit USD 12,000 for potential ghost-employee indicator EMP-999) is not recognised in '
                'the audited figure because payroll ledger evidence is missing (PBC-20; possible misstatement, not quantified). '
                'Operating expenses represent 23.3% of draft revenue (2024: 22.0%) and 24.4% of audited revenue of USD '
                '17,820,000. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The increase is due to USD 500,000 of higher recorded operating costs, principally the growth in employee '
                'benefit costs and the monthly operating expense accruals, together with the USD 150,000 unsupported capital '
                'addition charged to operating expenses by CJE-02. Twelve monthly operating expense accrual journals of USD '
                '350,000 each total USD 4,200,000 and are consistent with the accrual balance of USD 800,000, which increased '
                'by 14.3% in line with operating expenses. The USD 12,000 provisional CJE-04 relates to one potential '
                'ghost-employee indicator, EMP-999; it is not recognised in audited operating expenses pending the payroll '
                'ledger (PBC-20) and is disclosed as a possible misstatement. On the audited basis, operating expenses of USD '
                '4,350,000 remain consistent with the payroll register of 12 master employees and the monthly accrual pattern. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'Procedures performed comprised agreement of operating expenses to trial balance account 6000 and to the 12 '
                'monthly accrual journals, review of the 47 reclassification/reversal pairs touching account 6000 (all '
                'reversing within 30 days and netting to nil), agreement of the payroll component of USD 1,008,000 to the '
                'payroll register and the HR master, vouching of the unsupported PPE addition to the capex register and capex '
                'invoices, and a search for unrecorded expenses in January and February 2026 payments. The unsupported '
                'addition FA-2025-004 of USD 150,000 had no supporting capex invoice and was not included in the physical '
                'count; CJE-02 debits operating expenses and credits PPE cost by USD 150,000 and reverses related '
                'depreciation of USD 27,000 through accumulated depreciation. The potential ghost-employee indicator EMP-999, gross USD 12,000, '
                'is recorded in the payroll register but not in the HR master; it remains a possible misstatement pending the payroll ledger '
                'under PBC-20 and provisional CJE-04 is NOT recognised in audited operating expenses. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, operating expenses increased by 13.5% on the draft figures and by 17.6% after CJE-02 only, '
                'significantly ahead of revenue growth. The increase is explained by the higher recorded operating cost base '
                'and by the unsupported USD 150,000 PPE addition reclassified to expense. Audited operating expenses are USD '
                '4,350,000; provisional CJE-04 of USD 12,000 (possible misstatement) is not recognised pending the payroll '
                'ledger under PBC-20. The balance agrees to the ledger and the monthly accrual run-rate, and no unexplained '
                'operating expense variance remains after CJE-02. The absence of an expense-by-nature breakdown within '
                'operating expenses is a presentation enhancement; the IAS 19 employee benefit disclosure is presented in '
                'Note 13 (compliant with a scope-limitation note). '
            )},
        ],
    },
    "WP-34": {
        "fsli": 'Depreciation and amortisation', "statement_type": 'P&L',
        "statement": 'Statement of profit or loss — depreciation and amortisation',
        "basis": 'Agrees to trial balance account 6010 (depreciation and amortisation USD 541,725); after CJE-02 Cr 27,000 and CJE-03 Dr 3,600 audited charge is USD 518,325.',
        "lead": [
            _row('Depreciation and amortisation', 'Dr', 541725, [_adj('CJE-02', 'Cr', 27000, 'Reverse depreciation on unsupported addition FA-2025-004'), _adj('CJE-03', 'Dr', 3600, 'Under-recorded depreciation on FA-2021-003')], 480000, caption='Depreciation and amortisation'),
        ],
        "analytics": [
            {'test': 'Depreciation charge recalculation', 'expectation': 'Straight-line over useful lives; no exceptions', 'actual': 'Expected USD 545,325 vs recorded USD 541,725; difference USD 3,600 (FA-2021-003)', 'variance': '3,600 under-recorded', 'threshold': 'Clearly trivial 9,000', 'conclusion': 'Exception; CJE-03 proposed'},
            {'test': 'Depreciation ratio analytics', 'expectation': 'Depreciation stable as % of gross cost', 'actual': '541,725 = 10.0% of gross cost 5,400,000 (prior 480,000 = 10.0%); 3.0% of revenue (prior 2.9%); audited 518,325', 'variance': 'Nil', 'threshold': '0.5 pp', 'conclusion': 'Within expectation'},
            {'test': 'Accumulated depreciation roll-forward', 'expectation': 'Opening + charge = closing', 'actual': '1,800,000 + 541,725 = 2,341,725 agrees to TB 1510; audited 2,318,325 after CJE-02/CJE-03', 'variance': 'Nil', 'threshold': 'Nil difference', 'conclusion': 'Agrees'},
        ],
        "disclosure": [
            {'requirement': 'Depreciation and amortisation presented as a separate line item in the statement of profit or loss', 'status': 'Passed'},
            {'requirement': 'IAS 16 depreciation method, useful lives and residual values', 'status': 'Partial — no useful lives / residual values note presented'},
            {'requirement': 'IAS 38 amortisation of intangible assets', 'status': 'Partial — no amortisation recorded or policy disclosed'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Depreciation and amortisation being USD 541,725 in the draft statement of profit or loss (2024: USD 480,000) '
                'increased by USD 61,725, or 12.9%, a significant increase due to the current-year capital additions and the '
                'higher depreciable asset base. After CJE-02 (credit USD 27,000 to depreciation expense to reverse '
                'depreciation on the unsupported addition FA-2025-004) and CJE-03 (debit USD 3,600 to depreciation expense '
                'for FA-2021-003), audited depreciation and amortisation is USD 518,325, an increase of USD 38,325, or 8.0%, '
                'over prior year. The charge represents 3.0% of draft revenue (2024: 2.9%) and 10.0% of gross PPE cost of USD '
                '5,400,000; no amortisation is recorded on intangible assets of USD 500,000. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The increase is due to the full-year depreciation on the CNC machining centre (USD 280,000, depreciation USD '
                '25,200) and the packaging line upgrade (USD 170,000, depreciation USD 19,125), together with the annual '
                'charge on the existing asset base, partly offset by the reversal of USD 27,000 depreciation on the '
                'unsupported automated inspection unit FA-2025-004. The USD 3,600 difference on the office fit-out '
                'FA-2021-003 arises because the register recorded USD 86,400 against a recalculated straight-line charge of '
                'USD 90,000. The aggregate expected charge across the register is USD 545,325 against recorded depreciation '
                'of USD 541,725, a difference of USD 3,600 which is below the clearly trivial threshold of USD 9,000 but is a '
                'known misstatement proposed for correction through CJE-03. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'The charge agrees to the single annual depreciation journal DEP-2025 dated 31 December 2025 and to trial '
                'balance account 6010. The depreciation recalculation covered every asset in the fixed asset register; useful '
                'lives of five to ten years and a 10% residual value were agreed to the register and are consistent with '
                'prior year. The accumulated depreciation roll-forward of opening USD 1,800,000 plus the charge USD 541,725 '
                'equals USD 2,341,725 and agrees to trial balance account 1510; after CJE-02 and CJE-03 the audited '
                'accumulated depreciation is USD 2,318,325. No post-year-end additions requiring 2025 depreciation were '
                'identified. No amortisation charge has been recorded for the intangible assets of USD 500,000 and no useful- '
                'life assessment was provided. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, depreciation and amortisation increased by 12.9% on the draft figures due to the higher '
                'capital additions, and by 8.0% after the two adjustments. The recalculation confirms the charge is accurate '
                'except for the USD 3,600 office fit-out error corrected by CJE-03 and the USD 27,000 depreciation on the '
                'unsupported addition reversed by CJE-02. The balance agrees to the journal, the register and the trial '
                'balance; no unexplained depreciation variance remains. The absence of an amortisation policy and useful '
                'lives for intangible assets is a presentation limitation carried to the IFRS compliance checklist. '
            )},
        ],
    },
    "WP-35": {
        "fsli": 'Finance costs', "statement_type": 'P&L',
        "statement": 'Statement of profit or loss — finance costs',
        "basis": 'Agrees to trial balance account 7000 (finance costs USD 150,000): bank loan interest USD 114,900 (7.66% x USD 1,500,000; 12 monthly payments of USD 9,575) plus lease interest USD 35,100 (5.4% x USD 650,000; 12 monthly payments of USD 2,925); no adjustment proposed.',
        "lead": [
            _row('Finance costs', 'Dr', 150000, [], 180000, caption='Finance costs'),
        ],
        "analytics": [
            {'test': 'Finance cost trend', 'expectation': 'Moves with average borrowings', 'actual': 'USD 150,000 vs USD 180,000 (−16.7%); bank interest 114,900 (7.66% × 1,500,000) + lease interest 35,100 (5.4% × 650,000); prior 139,500 + 40,500', 'variance': '−30,000', 'threshold': 'Nil unexplained', 'conclusion': 'Explained by repayment and lower bank rate'},
            {'test': 'Interest cover', 'expectation': 'Interest cover > 3×', 'actual': 'Operating profit USD 1,758,275 / finance costs 150,000 = 11.7× (prior 9.6×)', 'variance': 'Improved', 'threshold': '3×', 'conclusion': 'No covenant concern'},
            {'test': 'Interest accrual completeness', 'expectation': 'No unrecorded interest accrual', 'actual': '12 payments made by 28 Dec 2025; no accrual at 31 Dec 2025', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'No accrual required'},
        ],
        "disclosure": [
            {'requirement': 'Finance costs presented as a separate line item in the statement of profit or loss', 'status': 'Passed'},
            {'requirement': 'Borrowing costs / interest expense disclosure (IFRS 7)', 'status': 'Partial — no detailed borrowing cost disclosure (IFRS compliance checklist)'},
            {'requirement': 'Reconciliation of liabilities arising from financing activities (IAS 7)', 'status': 'Partial — not presented'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Finance costs being USD 150,000 in the draft statement of profit or loss (2024: USD 180,000) decreased by '
                'USD 30,000, or 16.7%, a significant decrease due to lower bank loan interest following the USD 300,000 loan '
                'repayment and a lower floating rate (7.66% in 2025; 7.75% in 2024). The charge comprises bank loan interest of '
                'USD 114,900 and lease interest of USD 35,100 (5.4% on the opening lease liability of USD 650,000). No audit '
                'adjustment is proposed and audited finance costs remain USD 150,000. The charge represents 0.8% of draft '
                'revenue (2024: 1.1%) and interest cover, measured as operating profit of USD 1,758,275 divided by finance '
                'costs, improved to 11.7 times from 9.6 times in 2024. Finance costs are presented as a separate line item in '
                'the statement of profit or loss. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'Bank loan interest fell from USD 139,500 (7.75% on USD 1,800,000) to USD 114,900 (7.66% on USD 1,500,000) '
                'after the USD 300,000 principal repayment on 2 January 2025, which left USD 1,500,000 outstanding for the '
                'whole year (2024: USD 300,000 repaid on 2 January 2024, leaving USD 1,800,000 outstanding); lease interest '
                'fell from USD 40,500 (5.4% on USD 750,000) to USD 35,100 (5.4% on USD 650,000) as the principal instalment '
                'reduced the liability. The monthly '
                'cash payments are USD 9,575 bank loan interest and USD 2,925 lease interest (USD 12,500 per month in total), '
                'and the lease principal instalment of USD 50,000 on 20 December 2025 reduced lease liabilities from USD '
                '650,000 to USD 600,000. No unrecorded interest accrual exists at 31 December 2025 because all twelve monthly '
                'payments were made by 28 December 2025, so the finance cost moves in line with the lower bank balance, the '
                'lower floating rate and the lower lease liability. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'The charge agrees to general ledger account 7000 and the trial balance, to the monthly bank statements and '
                'to the loan and lease records (LOAN-REPAY-01, LEASE-PAY-01). Bank loan interest was recomputed at 7.66% on '
                'USD 1,500,000 (USD 114,900) and lease interest at the 5.4% incremental borrowing rate on the USD 650,000 '
                'opening liability (USD 35,100); together USD 150,000. No unrecorded interest accrual or penalty was '
                'identified. The reclassification and reversal pairs touching account 7000 were reviewed and all reverse '
                'within 30 days, netting to nil. The related borrowings and lease liabilities are tested in their own FSLI '
                'workpapers; the finance cost itself is supported by the payment and loan records without exception. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, finance costs decreased by 16.7% due to the lower bank loan balance and floating rate and the '
                'lower lease liability. The charge agrees to the ledger, the monthly interest payments and the loan and lease '
                'records, and no adjustment is required. Interest cover improved to 11.7 times. The absence of a full '
                'reconciliation of liabilities arising from financing activities and of detailed borrowing cost disclosure '
                'is a presentation limitation carried to the IFRS compliance checklist; no unexplained finance cost variance '
                'remains. '
            )},
        ],
    },
    "WP-36": {
        "fsli": 'Income tax expense', "statement_type": 'P&L',
        "statement": 'Statement of profit or loss — income tax expense',
        "basis": 'Agrees to trial balance account 8000 (income tax expense USD 350,000) and year-end tax journal TAX-EXP-2025; no adjustment proposed.',
        "lead": [
            _row('Income tax expense', 'Dr', 350000, [], 320000, caption='Income tax expense'),
        ],
        "analytics": [
            {'test': 'Effective tax rate', 'expectation': 'Within 20–23%', 'actual': '350,000 / 1,608,275 = 21.8% (prior 320,000 / 1,540,000 = 20.8%)', 'variance': '+1.0 pp', 'threshold': '3 pp', 'conclusion': 'Within expectation'},
            {'test': 'Tax charge vs profit before tax growth', 'expectation': 'Moves with profit before tax', 'actual': 'Tax +9.4% vs profit before tax +4.4%; explained by higher effective rate', 'variance': '+5.0 pp', 'threshold': '5 pp', 'conclusion': 'Explained'},
            {'test': 'Current tax payable roll-forward', 'expectation': 'Opening + charge − tax paid = closing', 'actual': '250,000 + 350,000 − 300,000 = 300,000 agrees to TB 2400', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'Agrees'},
        ],
        "disclosure": [
            {'requirement': 'Income tax expense presented as a separate line item in the statement of profit or loss', 'status': 'Passed'},
            {'requirement': 'Tax reconciliation and effective tax rate disclosure (IAS 12)', 'status': 'Partial — not presented'},
            {'requirement': 'Deferred tax movement disclosure (IAS 12)', 'status': 'Partial — no deferred tax movement disclosed'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Income tax expense being USD 350,000 in the draft statement of profit or loss (2024: USD 320,000) increased '
                'by USD 30,000, or 9.4%, slightly ahead of the 4.4% increase in profit before tax from USD 1,540,000 to USD '
                '1,608,275. The effective tax rate being 21.8% (2024: 20.8%) increased by 1.0 percentage point. No audit '
                'adjustment is proposed against income tax expense and the audited charge remains USD 350,000. Tax expense '
                'represents 2.1% of draft revenue (2024: 1.9%), and the current tax charge exceeds tax paid of USD 300,000 by '
                'USD 50,000, which explains the increase in current tax payable. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The increase is due to the higher profit before tax and a slightly higher effective rate rather than to any '
                'change in tax legislation: profit before tax rose by USD 68,275 and the tax charge rose by USD 30,000. The '
                'year-end tax journal TAX-EXP-2025 of USD 350,000 dated 31 December 2025 records the current tax charge; tax '
                'paid of USD 300,000 was recorded on 10 December 2025, leaving current tax payable of USD 300,000 after the '
                'opening balance of USD 250,000. Deferred tax remains unchanged at USD 200,000, so no deferred tax expense or '
                'credit is recognised in 2025. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'The charge agrees to general ledger account 8000 and the trial balance, and the current tax payable roll- '
                'forward (opening USD 250,000 plus charge USD 350,000 less tax paid USD 300,000 equals USD 300,000) agrees to '
                'trial balance account 2400. The tax payment of USD 300,000 agrees to the bank statement. The '
                'reclassification and reversal pairs on the tax accounts were reviewed and all reverse within 30 days, '
                'netting to nil. Regulatory correspondence dated 24 April 2026 shows no open tax assessments or disputes, '
                'and inquiry of management identified no non-compliance or penalties. The tax computation was recomputed at '
                'the effective rate and the charge is consistent with the profit before tax. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, income tax expense increased by 9.4% to USD 350,000, slightly above the increase in profit '
                'before tax and explained by the higher effective tax rate. The charge agrees to the ledger, the tax journal, '
                'the tax payment and the current tax payable roll-forward, and no adjustment is required. Deferred tax is '
                'unchanged and no deferred tax movement is recognised. On the audited profit before tax of USD 1,301,675 the '
                'effective tax rate is 26.9% (draft PBT USD 1,608,275: 21.8%) because current tax of USD 350,000 is per the '
                '2025 tax computation and does not change with the audit adjustments; the tax effect of the audit adjustments '
                'is not recognised in the draft. The absence of a deferred tax movement disclosure is a presentation '
                'limitation under IAS 12 carried to the IFRS compliance checklist; no unexplained income tax variance remains. '
            )},
        ],
    },
    "WP-37": {
        "fsli": 'Prepayments', "statement_type": 'BS',
        "statement": 'Statement of financial position — current assets (prepayments)',
        "basis": 'Agrees to trial balance account 1300 (prepayments USD 300,000); opening USD 300,000 and reclassification pairs net to nil; no adjustment proposed.',
        "lead": [
            _row('Prepayments', 'Dr', 300000, [], 300000, caption='Prepayments'),
        ],
        "analytics": [
            {'test': 'Prepayments ratio', 'expectation': 'Stable within 0.5 pp', 'actual': '2.4% of total assets (prior 2.6%)', 'variance': '−0.2 pp', 'threshold': '0.5 pp', 'conclusion': 'Within expectation'},
            {'test': 'Prepayment movement', 'expectation': 'No unexplained movement', 'actual': 'USD 300,000 unchanged; reclassification pairs net to nil', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'No exception'},
            {'test': 'Unrecorded prepayments', 'expectation': 'None in post-year-end payments', 'actual': 'Jan–Feb 2026 payments reviewed; no 2025 prepayments recorded after year-end', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'No exception'},
        ],
        "disclosure": [
            {'requirement': 'Prepayments presented as a separate line item within current assets', 'status': 'Passed'},
            {'requirement': 'Note detailing prepayment categories and amortisation', 'status': 'Partial — not presented'},
            {'requirement': 'Offsetting against accruals', 'status': 'Passed — no offsetting identified'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Prepayments being USD 300,000 in the draft statement of financial position (2024: USD 300,000) are unchanged '
                'year on year, a nil movement that is neither significant nor unexpected. Prepayments represent 2.4% of total '
                'assets of USD 12,408,275 (2024: 2.6% of USD 11,500,000) and are presented as a separate line item within '
                'current assets. No audit adjustment is proposed against prepayments; the balance agrees to trial balance '
                'account 1300 and to the general ledger. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The balance is unchanged because the opening prepayment of USD 300,000 was neither increased by new '
                'prepayments nor released to expense during 2025; the ledger shows only reclassification and reversal pairs '
                'that net to nil. Prepayment invoices support the balance: USD 180,000 of insurance and USD 120,000 of '
                'software subscriptions both cover the year ending 31 December 2026, so no 2025 amortisation arises; the '
                'schedule agrees to TB 1300. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'Procedures comprised agreement of prepayments to trial balance account 1300 and to the general ledger, '
                'inspection of the 28 reclassification/reversal pairs touching the account (all reversing within 30 days and '
                'netting to nil), review of January and February 2026 payments for unrecorded prepayments, and a review of '
                'classification and presentation. No unrecorded prepayment was identified from post-year-end payments, and no '
                'offsetting against accruals was identified. The prepayment invoices and coverage periods were inspected '
                'and agree to the schedule and TB 1300; recoverability is supported by the prepaid 2026 coverage. The '
                'invoices were issued for the 2026 policy and subscription periods, so no 2025 expense is recognised. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, prepayments are unchanged at USD 300,000 and agree to the ledger and trial balance; no '
                'adjustment is proposed. The nil movement is explained by the lack of new prepayments or releases during the '
                'year, and the reclassification pairs net to nil. The prepayment invoices support the USD 300,000 balance; '
                'the absence of a note detailing prepayment categories or amortisation is a presentation enhancement '
                'carried to the IFRS compliance checklist; no unexplained prepayments variance remains. '
            )},
        ],
    },
    "WP-38": {
        "fsli": 'Share capital', "statement_type": 'BS',
        "statement": 'Statement of financial position — equity (share capital)',
        "basis": 'Agrees to trial balance account 3000 (share capital USD 2,000,000); opening balance only, no movements in 2025; no adjustment proposed.',
        "lead": [
            _row('Share capital', 'Cr', 2000000, [], 2000000, caption='Share capital'),
        ],
        "analytics": [
            {'test': 'Share capital movement', 'expectation': 'No unexplained movement', 'actual': 'USD 2,000,000 unchanged (prior USD 2,000,000)', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'No movement'},
            {'test': 'Equity ratio', 'expectation': 'Share capital / total equity stable', 'actual': '27.9% of total equity (prior 33.9%); change due to retained earnings growth', 'variance': '−6.0 pp', 'threshold': 'Explain', 'conclusion': 'Explained'},
            {'test': 'Share transactions', 'expectation': 'No unrecorded issuances, buybacks or dividends', 'actual': 'No transactions in GL, board minutes or regulatory correspondence', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'No exception'},
        ],
        "disclosure": [
            {'requirement': 'Share capital presented within equity in the statement of financial position', 'status': 'Passed'},
            {'requirement': 'Rights, preferences and restrictions attaching to shares', 'status': 'Partial — not disclosed beyond the caption'},
            {'requirement': 'Share capital note / movement schedule', 'status': 'Partial — not presented'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Share capital being USD 2,000,000 in the draft statement of financial position (2024: USD 2,000,000) is '
                'unchanged year on year, a nil movement that is neither significant nor unexpected. It represents 16.1% of total assets of USD 12,408,275 (2024: 17.4% '
                'of USD 11,500,000) and 27.9% of total equity of USD 7,158,275 (2024: 33.9% of USD 5,900,000); the decrease '
                'in the ratio is due to the increase in retained earnings rather than to any change in share capital. No '
                'audit adjustment is proposed; the balance agrees to trial balance account 3000 and to the statement of '
                'changes in equity. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The balance is unchanged because no shares were issued, repurchased or cancelled during 2025 and no share '
                'premium, treasury shares or other equity instruments are recorded in the ledger. The entire share capital '
                'was brought forward on 1 January 2025 and remains fully paid. Share capital is classified as equity and '
                'there are no compound financial instruments or puttable instruments that would require split accounting. The '
                'audit work therefore focuses on existence of the share register, rights and restrictions, and presentation '
                'rather than on a year-on-year variance analysis. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'Procedures comprised agreement of share capital to trial balance account 3000 and to the general ledger, '
                'inspection of the share register and constitutional documents, review of the general ledger for issuances, '
                'buybacks and dividends, agreement to the statement of changes in equity, and review of board minutes and '
                'regulatory correspondence for equity transactions or compliance matters. No issuance, buyback, share-based '
                'payment or dividend was identified in 2025; board minutes dated 18 February 2026 and the regulatory '
                'correspondence disclosed no equity matters. The share register confirms ordinary shares of USD 2,000,000 '
                'issued and fully paid. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, share capital is unchanged at USD 2,000,000 and agrees to the register, ledger, statement of '
                'changes in equity and statement of financial position. There were no equity transactions in the year and no '
                'adjustment is proposed. Total equity of USD 7,158,275 agrees to share capital plus retained earnings. '
                'Disclosure of the rights, preferences and restrictions attaching to the shares is limited to the caption in '
                'the draft statements, which is a presentation limitation carried to the IFRS compliance checklist; no '
                'unexplained share capital variance remains. '
            )},
        ],
    },
    "WP-39": {
        "fsli": 'Retained earnings', "statement_type": 'BS',
        "statement": 'Statement of financial position — equity (retained earnings)',
        "basis": 'Opening USD 3,900,000 + draft profit USD 1,258,275 = USD 5,158,275; proposed CJE adjustments Dr 180,000 / Dr 123,000 / Dr 3,600 = Dr 306,600 → audited USD 4,851,675. Provisional CJE-04 Cr 12,000 is excluded pending the payroll ledger (PBC-20; possible misstatement, not quantified).',
        "lead": [
            _row('Retained earnings', 'Cr', 5158275, [_adj('CJE-01', 'Dr', 180000, 'Net profit effect of revenue cut-off adjustment'), _adj('CJE-02', 'Dr', 123000, 'Net profit effect of unsupported PPE addition USD 150,000 less depreciation reversal USD 27,000'), _adj('CJE-03', 'Dr', 3600, 'Net profit effect of depreciation correction FA-2021-003')], 3900000, caption='Retained earnings'),
        ],
        "analytics": [
            {'test': 'Retained earnings roll-forward', 'expectation': 'Opening + profit − dividends = closing', 'actual': '3,900,000 + 1,258,275 − 0 = 5,158,275 agrees to SFP and statement of changes in equity', 'variance': 'Nil', 'threshold': 'Nil difference', 'conclusion': 'Agrees'},
            {'test': 'Retained earnings movement', 'expectation': 'Movement fully explained by profit and adjustments', 'actual': '+1,258,275 (+32.3%) draft; audited 4,851,675 (+24.4%) after net adjustments USD 306,600', 'variance': 'Nil unexplained', 'threshold': 'Nil', 'conclusion': 'Explained'},
            {'test': 'Dividends and prior-period adjustments', 'expectation': 'None unrecorded', 'actual': 'No dividends or prior-period adjustments in GL, minutes or reclass pairs', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'No exception'},
        ],
        "disclosure": [
            {'requirement': 'Retained earnings presented within equity and agrees to the statement of changes in equity', 'status': 'Passed'},
            {'requirement': 'Separate note of retained earnings movements and distributable reserves', 'status': 'Partial — not presented'},
            {'requirement': 'Dividends and appropriations disclosure', 'status': 'Passed — no dividends in the year'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Retained earnings being USD 5,158,275 in the draft statement of financial position (2024: USD 3,900,000) '
                'increased by USD 1,258,275, or 32.3%, a significant increase due to the profit for the year of USD '
                '1,258,275; no dividends were declared or paid. After the net profit effect of the proposed audit adjustments '
                '(CJE-01 debit USD 180,000; CJE-02 net debit USD 123,000; CJE-03 debit USD 3,600), audited retained earnings '
                'are USD 4,851,675, an increase of USD 951,675, or 24.4%, over prior year. Provisional CJE-04 (credit USD 12,000) '
                'is not recognised pending the payroll ledger. Retained earnings represent 41.6% of draft total assets (2024: 33.9%). '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The increase is due to profit for the year: opening retained earnings of USD 3,900,000 plus draft profit of '
                'USD 1,258,275 equals the draft balance of USD 5,158,275. The proposed adjustments reduce profit by USD 306,600: '
                'revenue cut-off CJE-01 reduces profit by USD 180,000; the unsupported PPE addition and related depreciation '
                'CJE-02 reduce profit by a net USD 123,000; and the depreciation correction CJE-03 reduces profit by USD 3,600. '
                'The provisional CJE-04 relating to the potential ghost-employee indicator would increase profit by USD 12,000 '
                "if confirmed, but is not recognised pending payroll ledger evidence (PBC-20). The system's aggregate "
                'misstatement schedule quantifies USD 306,600 and excludes the USD 12,000 EX-06 item as a scope limitation; '
                'audited retained earnings are USD 4,851,675. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'Procedures comprised agreement of the opening balance to the prior-year trial balance, proof of the roll- '
                'forward (opening plus profit equals closing), agreement of the closing balance to the statement of changes '
                'in equity and the statement of financial position, review of the 45 reclassification/reversal pairs touching '
                'account 3100 (all reversing within 30 days and netting to nil), review of board minutes and the general '
                'ledger for dividends or prior-period adjustments, and reconciliation of the proposed profit adjustments to '
                'the individual FSLI workpapers. No dividend, prior-period error or appropriation was identified. The '
                'retained earnings movement is therefore fully explained by the profit for the year and the proposed audit '
                'adjustments. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, retained earnings increased by 32.3% on the draft figures and by 24.4% after the proposed '
                'adjustments, driven entirely by the profit for the year; no dividends were paid. The roll-forward proves, '
                'the reclassification pairs net to nil and the net adjustments reconcile to the individual FSLI workpapers '
                '(USD 306,600; provisional CJE-04 of USD 12,000 excluded pending the payroll ledger). Presentation within '
                'equity and agreement to the statement of changes in equity pass; the lack of a separate note is a '
                'presentation limitation only. No unexplained retained earnings variance remains. '
            )},
        ],
    },
    "WP-40": {
        "fsli": 'Bank borrowings', "statement_type": 'BS',
        "statement": 'Statement of financial position — non-current liabilities (bank borrowings)',
        "basis": 'Agrees to trial balance account 2200 (bank borrowings USD 1,500,000); opening USD 1,800,000 less USD 300,000 repayment on 2 Jan 2025; no adjustment proposed.',
        "lead": [
            _row('Bank borrowings', 'Cr', 1500000, [], 1800000, caption='Bank borrowings'),
        ],
        "analytics": [
            {'test': 'Borrowings movement', 'expectation': 'Roll-forward explained by repayments and drawdowns', 'actual': '1,800,000 − 300,000 repayment = 1,500,000; no drawdowns', 'variance': '−300,000 (−16.7%)', 'threshold': 'Nil unexplained', 'conclusion': 'Explained'},
            {'test': 'Interest cover and leverage', 'expectation': 'Interest cover > 3×; borrowings + leases declining', 'actual': 'Interest cover 11.7×; borrowings + leases USD 2,100,000 vs USD 2,450,000 (−14.3%)', 'variance': 'Improved', 'threshold': '3×', 'conclusion': 'No covenant concern'},
            {'test': 'Repayment agreement to bank statement', 'expectation': 'Repayment agrees to bank statement', 'actual': 'LOAN-REPAY-01 USD 300,000 on 2 Jan 2025 agrees to bank statement', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'Agrees'},
        ],
        "disclosure": [
            {'requirement': 'Bank borrowings presented as non-current liabilities', 'status': 'Passed'},
            {'requirement': 'Disclosure of maturity profile, interest rates and security', 'status': 'Partial — maturity band (1–5 years) and 1% rate sensitivity disclosed in Note 10; security and maturity by year not presented'},
            {'requirement': 'Reconciliation of liabilities arising from financing activities (IAS 7)', 'status': 'Partial — not presented'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Bank borrowings being USD 1,500,000 in the draft statement of financial position (2024: USD 1,800,000) '
                'decreased by USD 300,000, or 16.7%, a significant decrease due to the scheduled loan repayment of USD '
                '300,000 on 2 January 2025. No audit adjustment is proposed and audited bank borrowings remain USD '
                '1,500,000. Bank borrowings represent 12.1% of total assets of USD 12,408,275 (2024: 15.7% of USD 11,500,000) '
                'and are presented as non-current liabilities; together with lease liabilities of USD 600,000, total '
                'borrowings are USD 2,100,000 versus USD 2,450,000 in 2024, a decrease of 14.3%. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The decrease is due to the scheduled repayment of USD 300,000 recorded under reference LOAN-REPAY-01, which '
                'reduced principal from USD 1,800,000 to USD 1,500,000; no new drawdowns were made during the year. Interest '
                'paid of USD 12,500 per month (bank loan interest USD 9,575 plus lease interest USD 2,925; USD 150,000 in total) '
                'agrees to finance costs; bank loan interest of USD 114,900 equals 7.66% on USD 1,500,000 and the loan terms. The '
                'repayment was made on 2 January 2025 and cleared through the bank account, and USD 1,500,000 was outstanding '
                'for the whole year so the monthly interest of USD 9,575 equals 7.66% on that balance; no unrecorded interest '
                'accrual or penalty arose at year-end. The borrowings movement is therefore fully explained by the repayment '
                'schedule and not by any change in the loan terms. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'Procedures comprised agreement of bank borrowings to trial balance account 2200 and to the general ledger, '
                'inspection of the loan agreement and repayment schedule, agreement of the USD 300,000 repayment to the bank '
                'statement, recomputation of monthly interest to finance costs, review of board minutes and management '
                'inquiry for covenant compliance, and review of the classification between current and non-current '
                'liabilities. No covenant breach, new facility or unrecorded borrowing was identified. The loan agreement '
                'confirms principal of USD 1,500,000 outstanding at 31 December 2025. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, bank borrowings decreased by 16.7% due to the USD 300,000 scheduled repayment. The balance '
                'agrees to the loan agreement, the ledger and the bank statement, and no adjustment is required. The '
                'presentation as non-current liabilities lacks disclosure of the current portion and maturity profile, and '
                'there is no reconciliation of liabilities arising from financing activities under IAS 7, both of which are '
                'presentation limitations carried to the IFRS compliance checklist. No unexplained borrowings variance '
                'remains. '
            )},
        ],
    },
    "WP-41": {
        "fsli": 'Lease liabilities', "statement_type": 'BS',
        "statement": 'Statement of financial position — non-current liabilities (lease liabilities)',
        "basis": 'Agrees to trial balance account 2300 (lease liabilities USD 600,000); opening USD 650,000 + interest USD 35,100 (5.4% IBR) - interest paid USD 35,100 - principal instalment USD 50,000 on 20 Dec 2025 = USD 600,000; lease term to 31 Dec 2037; no adjustment proposed.',
        "lead": [
            _row('Lease liabilities', 'Cr', 600000, [], 650000, caption='Lease liabilities'),
        ],
        "analytics": [
            {'test': 'Lease liability roll-forward', 'expectation': 'Opening + interest − interest paid − principal = closing', 'actual': '650,000 + 35,100 (5.4%) − 35,100 interest paid − 50,000 principal = 600,000; agrees to TB 2300; no new leases', 'variance': '−50,000 (−7.7%)', 'threshold': 'Nil unexplained', 'conclusion': 'Explained'},
            {'test': 'Lease payment agreement', 'expectation': 'Principal and interest agree to bank statement', 'actual': 'Principal LEASE-PAY-01 USD 50,000 and interest INT-LEASE-2025 USD 35,100 on 20 Dec 2025 agree to bank statement', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'Agrees'},
            {'test': 'Right-of-use asset recognition and presentation', 'expectation': 'ROU asset and depreciation recognised and presented', 'actual': 'No ROU asset or lease depreciation is recognised or presented in the draft statements (ROU cost USD 750,000; accumulated depreciation USD 150,000; carrying amount USD 600,000)', 'variance': 'Recognition and presentation exception', 'threshold': 'IFRS 16', 'conclusion': 'Exception — IFRS compliance checklist'},
        ],
        "disclosure": [
            {'requirement': 'Lease liabilities presented within non-current liabilities', 'status': 'Partial — the USD 50,000 principal instalment due within 12 months is not reclassified as current'},
            {'requirement': 'IFRS 16 right-of-use asset recognition and disclosure', 'status': 'Exception — the USD 600,000 right-of-use asset is not recognised or presented and IFRS 16.53 right-of-use disclosures are omitted'},
            {'requirement': 'IFRS 16 maturity analysis and incremental borrowing rate', 'status': 'Passed — IBR 5.4%, lease term to 31 December 2037 and undiscounted maturity analysis disclosed in Notes 10 and 16'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Lease liabilities being USD 600,000 in the draft statement of financial position (2024: USD 650,000) '
                'decreased by USD 50,000, or 7.7%, due to the principal instalment of USD 50,000 paid on 20 December 2025. '
                'Interest of USD 35,100 at the 5.4% incremental borrowing rate was recognised in finance costs and paid in '
                'cash, so the roll-forward is opening USD 650,000 + interest USD 35,100 − interest paid USD 35,100 − '
                'principal USD 50,000 = closing USD 600,000. No audit adjustment is proposed and audited lease liabilities '
                'remain USD 600,000. Lease liabilities represent 4.8% of total assets of USD 12,408,275 (2024: 5.7% of USD '
                '11,500,000) and are presented within non-current liabilities. The USD 600,000 right-of-use asset (cost USD '
                '750,000 less accumulated depreciation USD 150,000) is not recognised or presented in the draft statement of '
                'financial position. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The decrease is due to the scheduled principal instalment recorded under reference LEASE-PAY-01 on 20 '
                'December 2025, which reduced the lease liability from USD 650,000 to USD 600,000; no new leases were '
                'entered into during 2025 and no lease disposals or modifications occurred. Lease interest at 5.4% on the '
                'opening balance of USD 650,000 was USD 35,100 (2024: USD 40,500 on USD 750,000) and was paid in cash, so '
                'the liability movement is fully explained by the principal instalment and the difference between the '
                'opening and closing balances is only USD 50,000, which is slight relative to total liabilities of USD '
                '5,250,000. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'Procedures comprised agreement of lease liabilities to trial balance account 2300 and the general ledger, '
                'inspection of the lease agreement and lease schedule, recomputation of the roll-forward including interest '
                'unwinding of USD 35,100 and agreement of the USD 50,000 principal instalment and USD 35,100 interest to the '
                'GL and bank statement, review of board minutes and the ledger for new leases or unrecorded lease '
                'obligations, and review of IFRS 16 presentation and disclosure. The IBR of 5.4%, the lease term to 31 '
                'December 2037 and the undiscounted maturity analysis (within 1 year USD 82,400; 1–5 years USD 302,600; more '
                'than 5 years USD 425,600; total USD 810,600) are disclosed in Notes 10 and 16. No new or unrecorded lease '
                'was identified. The USD 600,000 right-of-use asset is not recognised or presented and the IFRS 16.53 '
                'right-of-use disclosures are omitted; this recognition and disclosure exception is carried to the IFRS '
                'compliance checklist. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, lease liabilities decreased by 7.7% to USD 600,000 due to the USD 50,000 principal '
                'instalment, with interest of USD 35,100 unwound at the 5.4% IBR and included in finance costs. The balance '
                'agrees to the lease schedule, the GL and the bank statement, and no adjustment is proposed. The absence of '
                'a current/non-current split and the non-recognition of the USD 600,000 right-of-use asset (with the omitted '
                'IFRS 16.53 disclosures) are carried as presentation and recognition exceptions; the carrying amount of the '
                'lease liability itself is supported. No unexplained lease liability variance remains. '
            )},
        ],
    },
    "WP-42": {
        "fsli": 'Deferred tax liabilities', "statement_type": 'BS',
        "statement": 'Statement of financial position — non-current liabilities (deferred tax liabilities)',
        "basis": 'Agrees to trial balance account 2500 (deferred tax liabilities USD 200,000); opening and closing unchanged, reclassification pairs net to nil; no adjustment proposed.',
        "lead": [
            _row('Deferred tax liabilities', 'Cr', 200000, [], 200000, caption='Deferred tax liabilities'),
        ],
        "analytics": [
            {'test': 'Deferred tax movement', 'expectation': 'No unexplained movement', 'actual': 'USD 200,000 unchanged; reclassification pairs net to nil', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'No movement'},
            {'test': 'Deferred tax ratio', 'expectation': 'Stable as % of total assets', 'actual': '1.6% of total assets (prior 1.7%)', 'variance': '−0.1 pp', 'threshold': '0.5 pp', 'conclusion': 'Within expectation'},
            {'test': 'Tax disputes and assessments', 'expectation': 'None in regulatory correspondence', 'actual': 'No open assessments or disputes in correspondence dated 24 Apr 2026', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'No exception'},
        ],
        "disclosure": [
            {'requirement': 'Deferred tax liabilities presented separately within non-current liabilities', 'status': 'Passed'},
            {'requirement': 'IAS 12 breakdown by temporary difference', 'status': 'Partial — not presented'},
            {'requirement': 'Deferred tax movement reconciliation', 'status': 'Partial — not presented'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Deferred tax liabilities being USD 200,000 in the draft statement of financial position (2024: USD 200,000) '
                'are unchanged year on year, a nil movement that is neither significant nor unexpected. Deferred tax '
                'liabilities represent 1.6% of total assets of USD 12,408,275 (2024: 1.7% of USD 11,500,000) and are '
                'presented within non-current liabilities separately from current tax payable. No audit adjustment is '
                'proposed and the balance agrees to trial balance account 2500 and to the general ledger. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The nil movement is due to no deferred tax expense or credit being recognised in 2025 and no new temporary '
                'differences were recorded; the ledger contains only reclassification/reversal pairs that net to nil during '
                'the year. The temporary-difference schedule was obtained and recomputed: accelerated depreciation USD '
                '800,000 plus other temporary differences USD 200,000 equals USD 1,000,000 at the 20% statutory rate, or '
                'USD 200,000, agreeing to the liability. The related current tax charge is tested in the income tax expense workpaper and '
                'the current tax payable workpaper. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'Procedures comprised agreement of deferred tax liabilities to trial balance account 2500 and to the general '
                'ledger, inspection of the reclassification/reversal pairs (all reversing within 30 days and netting to nil), '
                'review of regulatory correspondence dated 24 April 2026 for open tax matters or assessments, review of the '
                'tax expense and current tax payable workpapers for any deferred tax element, and review of classification '
                'and IAS 12 disclosure. No open tax dispute, assessment or non-compliance was identified. No deferred tax '
                'asset has been recognised in the draft statements. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, deferred tax liabilities are unchanged at USD 200,000 and agree to the ledger and trial '
                'balance; no adjustment is proposed. The temporary-difference schedule supports the USD 200,000 liability, '
                'and the absence of a breakdown of deferred tax by nature in the notes is an IAS '
                '12 presentation limitation carried to the IFRS compliance checklist. No unexplained deferred tax variance '
                'remains. '
            )},
        ],
    },
    "WP-43": {
        "fsli": 'Current tax payable', "statement_type": 'BS',
        "statement": 'Statement of financial position — current liabilities (current tax payable)',
        "basis": 'Agrees to trial balance account 2400 (current tax payable USD 300,000); opening USD 250,000 + charge USD 350,000 − tax paid USD 300,000 = USD 300,000; no adjustment proposed.',
        "lead": [
            _row('Current tax payable', 'Cr', 300000, [], 250000, caption='Current tax payable'),
        ],
        "analytics": [
            {'test': 'Current tax roll-forward', 'expectation': 'Opening + charge − tax paid = closing', 'actual': '250,000 + 350,000 − 300,000 = 300,000 agrees to TB 2400', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'Agrees'},
            {'test': 'Current tax payable movement', 'expectation': 'Explained by charge versus payment', 'actual': '+50,000 (+20.0%) due to charge USD 350,000 exceeding tax paid USD 300,000', 'variance': 'Nil unexplained', 'threshold': 'Nil', 'conclusion': 'Explained'},
            {'test': 'Tax settlement', 'expectation': 'Tax paid agrees to bank statement', 'actual': 'TAX-PAY-2025 USD 300,000 on 10 Dec 2025 agrees to bank statement', 'variance': 'Nil', 'threshold': 'Nil', 'conclusion': 'Agrees'},
        ],
        "disclosure": [
            {'requirement': 'Current tax payable presented separately within current liabilities', 'status': 'Passed'},
            {'requirement': 'Offsetting against deferred tax', 'status': 'Passed — no offsetting'},
            {'requirement': 'IAS 12 tax reconciliation', 'status': 'Partial — not presented'},
        ],
        "narratives": [
            {"heading": 'Balance and overall movement', "text": (
                'Current tax payable being USD 300,000 in the draft statement of financial position (2024: USD 250,000) '
                'increased by USD 50,000, or 20.0%, a significant increase relative to the balance due to the excess of the '
                'current tax charge of USD 350,000 over tax paid of USD 300,000. No audit adjustment is proposed and audited '
                'current tax payable remains USD 300,000. It represents 2.4% of total assets of USD 12,408,275 (2024: 2.2% of '
                'USD 11,500,000) and is presented separately within current liabilities, not offset against deferred tax '
                'liabilities. '
            )},
            {"heading": 'Why the movement occurred', "text": (
                'The increase is due to the current tax charge exceeding the tax paid during the year by USD 50,000: opening '
                'current tax payable of USD 250,000 plus the 2025 charge of USD 350,000 less tax paid of USD 300,000 equals '
                'USD 300,000. The charge of USD 350,000 is recorded in the year-end journal TAX-EXP-2025 dated 31 December '
                '2025, and the payment of USD 300,000 was made on 10 December 2025 under reference TAX-PAY-2025. The balance '
                "therefore represents the unpaid portion of the current year's tax charge and is fully explained by the tax "
                'charge and payment timing. '
            )},
            {"heading": 'Audit evidence and exceptions', "text": (
                'Procedures comprised agreement of current tax payable to trial balance account 2400 and to the general '
                'ledger, proof of the roll-forward from opening balance through charge and payment to closing balance, '
                'agreement of the USD 300,000 tax payment to the bank statement and regulatory correspondence, agreement of '
                'the tax charge to income tax expense, and review of the classification and presentation. No open tax '
                'assessment, penalty or dispute was identified in the regulatory correspondence dated 24 April 2026. The '
                'tax payment cleared the bank account in December 2025 and no unrecorded tax liability was identified. '
            )},
            {"heading": 'Conclusion and implications', "text": (
                'In conclusion, current tax payable increased by 20.0% to USD 300,000 due to the current tax charge exceeding '
                'tax paid by USD 50,000. The roll-forward proves, the payment agrees to the bank statement and the charge '
                'agrees to income tax expense; no adjustment is proposed. Presentation as a separate current liability '
                'passes; the absence of a tax reconciliation note is an IAS 12 presentation limitation carried to the IFRS '
                'compliance checklist. No unexplained current tax payable variance remains. '
            )},
        ],
    },
}


def for_workpaper(ref: str) -> dict[str, Any] | None:
    """Return the FSLI structure for a workpaper, or None if the workpaper is not an FSLI."""
    data = FSLI.get(ref)
    if not data:
        return None
    return {"note": LEAD_NOTE, **data}


def validate(data: dict[str, Any] | None = None) -> list[str]:
    """Return a list of arithmetic errors in the lead schedules (empty when consistent)."""
    errors: list[str] = []
    items = FSLI.items() if data is None else [(data.get("ref", "?"), data)]
    for ref, item in items:
        for row in item.get("lead", []):
            ads = row.get("adjustments", [])
            for a in ads:
                if a.get("side") not in ("Dr", "Cr"):
                    errors.append(f"{ref} {row['item']}: adjustment {a.get('ref')} has invalid side")
                if not isinstance(a.get("amount"), (int, float)) or a["amount"] <= 0:
                    errors.append(f"{ref} {row['item']}: adjustment {a.get('ref')} amount must be positive")
            debit = round(sum(a["amount"] for a in ads if a.get("side") == "Dr"), 2)
            credit = round(sum(a["amount"] for a in ads if a.get("side") == "Cr"), 2)
            if abs(debit - row["debit_total"]) > 0.01 or abs(credit - row["credit_total"]) > 0.01:
                errors.append(f"{ref} {row['item']}: debit / credit total does not agree")
            if row.get("balance") == "Dr":
                net = round(debit - credit, 2)
            elif row.get("balance") == "Cr":
                net = round(credit - debit, 2)
            else:
                errors.append(f"{ref} {row['item']}: invalid normal balance {row.get('balance')!r}")
                continue
            if abs(row["unaudited"] + net - row["audited"]) > 0.01:
                errors.append(f"{ref} {row['item']}: audited <> unaudited + debit - credit (or credit - debit)")
            if abs(net - row["adjustment_total"]) > 0.01:
                errors.append(f"{ref} {row['item']}: net adjustment does not agree")
            if row.get("prior") is not None:
                if abs(row["audited"] - row["prior"] - (row["variance"] or 0)) > 0.01:
                    errors.append(f"{ref} {row['item']}: variance does not agree")
                expected_pct = round((row["audited"] - row["prior"]) / abs(row["prior"]), 4) if row["prior"] else None
                if expected_pct is None or row["variance_pct"] is None or abs(expected_pct - row["variance_pct"]) > 0.0002:
                    errors.append(f"{ref} {row['item']}: variance % does not agree")
    return errors
