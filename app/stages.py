# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Ordered engagement stages shared by ingestion, orchestration and the API.

Stages are labelled in audit-team language (acceptance, planning, risk,
fieldwork, review, reporting) rather than system terminology.
"""
from __future__ import annotations

STAGES: list[dict[str, str]] = [
    {"key": "intake", "no": 1, "label": "Acceptance & Data Intake", "actor": "Acceptance & Intake Agent"},
    {"key": "planning", "no": 2, "label": "Planning & Materiality", "actor": "Planning & Strategy Agent"},
    {"key": "risk", "no": 3, "label": "Risk Assessment", "actor": "Risk Assessment Agent"},
    {"key": "fieldwork_cash", "no": 4, "label": "Cash & Bank", "actor": "Cash & Bank Agent"},
    {"key": "fieldwork_revenue", "no": 5, "label": "Revenue & Receivables", "actor": "Revenue & Receivables Agent"},
    {"key": "fieldwork_purchases", "no": 6, "label": "Purchases & Payables", "actor": "Purchases & Payables Agent"},
    {"key": "fieldwork_ppe", "no": 7, "label": "PPE & Depreciation", "actor": "PPE & Depreciation Agent"},
    {"key": "fieldwork_payroll_rp", "no": 8, "label": "Payroll & Related Parties", "actor": "Payroll & Related Parties Agent"},
    {"key": "statements", "no": 9, "label": "Financial Statements", "actor": "Financial Reporting Agent"},
    {"key": "review", "no": 10, "label": "Independent Review", "actor": "Independent Review Agent"},
    {"key": "partner_pack", "no": 11, "label": "Partner Review Pack", "actor": "Reporting Agent"},
]

STAGE_BY_KEY = {s["key"]: s for s in STAGES}
STAGE_KEYS = [s["key"] for s in STAGES]
