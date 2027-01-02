# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Curated workpaper conclusion closings and structured outcome-state rules.

Procedure ``result`` text is audit evidence. It is never rewritten or
appended to by this module: the raw result sentence is preserved exactly.
Structured procedure status (``status`` / ``passed`` / ``state``) is kept
separately, and an overall workpaper status is derived only from those
structured states - never by parsing the natural-language result text.

Conclusion fields are separate from evidence results and use curated
per-workpaper closing wording. They never replace or alter procedure results.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

NO_EXCEPTION = "No exception noted."
DIFFERENCE = "Difference noted."
DIFFERENCE_EXPLAINED = "Difference noted; explanation documented."
EXCEPTION = "Exception noted."
SCOPE_EXCEPTION = "Exception noted; scope limitation noted."
LIMITATION = "Limitation noted."
NA_RATIONALE = "N/A — rationale required"

STATE_CLEAN = "clean"
STATE_EXCEPTION = "exception"
STATE_LIMITATION = "limitation"
STATE_OPEN_CHALLENGE = "open_challenge"
STATE_PENDING_PARTNER = "pending_partner"
STATE_DIFFERENCE = "difference"
STATE_NOT_APPLICABLE = "not_applicable"
STATE_MONITORED = "monitored"
STATE_UNKNOWN = "unknown"

_CLEAN_STATES = frozenset({"passed", "pass", "clean", "compliant", "effective", "addressed", "addressed (synthetic)"})
_EXCEPTION_STATES = frozenset({"exception", "exception noted", "exception identified", "exception - scope limitation", "exception — scope limitation"})
_LIMITATION_STATES = frozenset({
    "partial", "partial - limitation", "partial — limitation",
    "partial - limitation noted", "partial — limitation noted",
    "limitation", "limitation noted", "scope limitation", "limitation — limitation",
})
_OPEN_STATES = frozenset({"open challenge", "open challenges", "open reviewer challenge", "open"})
_PENDING_STATES = frozenset({"pending partner decision", "pending - partner decision", "pending — partner decision", "pending"})
_DIFFERENCE_STATES = frozenset({"difference", "difference noted", "difference identified"})
_NA_STATES = frozenset({"n/a", "na", "not applicable"})
_MONITORED_STATES = frozenset({"monitored"})

# Curated closing disposition for each synthetic main workpaper (WP-01..WP-43).
SYNTHETIC_CONCLUSION_CLOSINGS: dict[str, str | None] = {
    "WP-01": "No exception noted; materiality basis recorded.",
    "WP-02": NO_EXCEPTION,
    "WP-03": "No exception noted on the cash procedures; the IFRS 7 liquidity disclosure limitation remains stated above.",
    "WP-04": EXCEPTION,
    "WP-05": EXCEPTION,
    "WP-06": EXCEPTION,
    "WP-07": SCOPE_EXCEPTION,
    "WP-08": EXCEPTION,
    "WP-09": "No exception noted on the articulation checks; the draft statements remain subject to the proposed audit adjustments.",
    "WP-10": "Reviewed — open challenges remain escalated to the human partner.",
    "WP-11": DIFFERENCE_EXPLAINED,
    "WP-12": EXCEPTION,
    "WP-13": EXCEPTION,
    "WP-14": EXCEPTION,
    "WP-15": "No exception noted on the acceptance procedures; human partner acceptance remains pending.",
    "WP-16": NO_EXCEPTION,
    "WP-17": NO_EXCEPTION,
    "WP-18": "No exception noted on the subsequent-events procedures.",
    "WP-19": EXCEPTION,
    "WP-20": "Reviewed — partner decision remains pending at the L4 human gate.",
    "WP-21": "No exception noted on the sampling strategy; statistical extrapolation is not asserted.",
    "WP-22": None,
    "WP-23": "No exception noted on the procedures performed; the limitation on interviews and independent IT review remains stated above.",
    "WP-24": "No exception noted on the procedures performed; the ISA 250 and company secretarial confirmation limitations remain stated above.",
    "WP-25": "Limitation noted; no exception noted on the evaluation procedures.",
    "WP-26": "No exception noted on the IPE reliability procedures; the ITGC limitations stated in WP-23.7 remain.",
    "WP-27": "No exception noted on the report completion procedures.",
    "WP-28": EXCEPTION,
    "WP-29": EXCEPTION,
    "WP-30": "No exception noted on the accruals procedures; the disclosure limitation remains stated above.",
    "WP-31": "Exception noted — the IAS 38 useful-life and amortisation exception remains recorded in WP-22; the sensitivity and disclosure limitations remain stated above.",
    "WP-32": "Exception noted — the IAS 2 costing-formula disclosure exception remains recorded in WP-22; no cost of sales adjustment proposed.",
    "WP-33": EXCEPTION,
    "WP-34": EXCEPTION,
    "WP-35": "No exception noted on the finance cost procedures; the IAS 7 reconciliation of liabilities arising from financing activities is not presented — limitation.",
    "WP-36": "No exception noted on the income tax procedures; the deferred tax breakdown by temporary difference is not presented — limitation.",
    "WP-37": "No exception noted on the prepayment procedures; prepayment category and amortisation disclosure is not presented — presentation enhancement.",
    "WP-38": "No exception noted on the audit procedures; the presentation enhancement remains recorded.",
    "WP-39": "No exception noted; no separate note beyond the statement of changes in equity is presented — presentation enhancement.",
    "WP-40": "No exception noted on the borrowing procedures; the presentation limitation remains stated above.",
    "WP-41": "Exception noted — the IFRS 16 right-of-use asset and disclosures remain unrecognised/omitted as recorded in WP-22; no exception noted on the lease liability measurement procedures.",
    "WP-42": "No exception noted; the deferred tax breakdown by temporary difference and expected reversal is not presented — limitation.",
    "WP-43": "No exception noted on the tax procedures; the tax return/notice of assessment and detailed temporary-difference analysis are not in the file — limitation.",
}

SUPPORTING_CONCLUSION_CLOSINGS: dict[str, str] = {
    "Independence, conflicts and non-audit services":
        "No exception noted on the independence procedures; the A-02 external screening and partner rotation limitations remain recorded.",
    "Planning discussion and fraud scenarios":
        "No exception noted on the planning discussion; the desk-based limitation remains recorded.",
    "ITGC": EXCEPTION,
    "Accounting estimates": EXCEPTION,
    "Going Concern": NO_EXCEPTION,
    "Consultation and differences of opinion": NO_EXCEPTION,
    "File assembly and retention":
        "No exception noted on the assembly procedures; the Q-07 access, release and billing limitations remain recorded.",
    "Final analytical review": NO_EXCEPTION,
    "Cash flow workings": NO_EXCEPTION,
    "Lease liabilities and IBR": EXCEPTION,
    "Related party checklist": EXCEPTION,
    "Tax reconciliation and compliance": NO_EXCEPTION,
    "Intangible valuation and ownership": EXCEPTION,
    "External confirmations":
        "No exception noted on the confirmation procedures; the K-09 solicitors' letter limitation remains recorded.",
    "Prepayments and operating expense support":
        "No exception noted on the procedures performed; the invoice-level vouching limitation remains recorded.",
    "Materiality and risk assessment": NO_EXCEPTION,
}


def normalise_phrases(text: str) -> str:
    """Normalise 'No exceptions' in curated conclusion text to singular."""
    def _repl(match: re.Match[str]) -> str:
        matched = match.group(0)
        return ("No" if matched[0].isupper() else "no") + " exception" + matched[len("no exceptions"):]
    return re.sub(r"\bno exceptions\b", _repl, text, flags=re.I)


def _append_closing(text: str, closing: str) -> str:
    t = text.rstrip()
    if not closing or t.lower().endswith(closing.lower()):
        return t
    sep = "" if t.endswith((".", "!", "?")) else "."
    return f"{t}{sep} {closing}"


def _status_key(status: Any) -> str:
    return re.sub(r"\s+", " ", str(status).strip().lower())


def status_state(status: Any) -> str:
    """Map an explicit structured status string to a canonical outcome state."""
    s = _status_key(status) if status is not None else ""
    if not s:
        return STATE_UNKNOWN
    if s in _CLEAN_STATES:
        return STATE_CLEAN
    if s in _EXCEPTION_STATES:
        return STATE_EXCEPTION
    if s in _LIMITATION_STATES:
        return STATE_LIMITATION
    if s in _OPEN_STATES:
        return STATE_OPEN_CHALLENGE
    if s in _PENDING_STATES:
        return STATE_PENDING_PARTNER
    if s in _DIFFERENCE_STATES:
        return STATE_DIFFERENCE
    if s in _NA_STATES:
        return STATE_NOT_APPLICABLE
    if s in _MONITORED_STATES:
        return STATE_MONITORED
    return STATE_UNKNOWN


def procedure_state(proc: dict[str, Any]) -> str:
    """Canonical structured state of one procedure.

    Only explicit structured fields are used. N/A without a recorded
    rationale is treated as a limitation, never as a silent pass.
    Unknown explicit statuses become limitation (needs human classification).
    """
    if not isinstance(proc, dict):
        return STATE_UNKNOWN
    status = proc.get("status")
    if status is not None and str(status).strip():
        state = status_state(status)
        if state == STATE_NOT_APPLICABLE:
            return STATE_NOT_APPLICABLE if str(proc.get("rationale") or "").strip() else STATE_LIMITATION
        if state == STATE_UNKNOWN:
            return STATE_LIMITATION
        return state
    if proc.get("passed") is False:
        return STATE_EXCEPTION
    if proc.get("passed") is True:
        return STATE_CLEAN
    return STATE_UNKNOWN


def normalise_procedures(procedures: Iterable[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Copy procedures, attach an explicit status/state and derive ``passed``.

    - ``result`` text is never modified;
    - missing status with a valid boolean ``passed`` maps to Passed/Exception;
    - missing status AND missing/invalid ``passed`` becomes ``Unclassified``
      (fail closed: state becomes limitation, never clean);
    - the legacy boolean ``passed`` is rewritten to match the structured
      state (True only for clean), so there is one source of truth.
    """
    out: list[dict[str, Any]] = []
    for proc in procedures or []:
        if not isinstance(proc, dict):
            continue
        item = dict(proc)
        status = item.get("status")
        if status is None or not str(status).strip():
            if item.get("passed") is True:
                item["status"] = "Passed"
            elif item.get("passed") is False:
                item["status"] = "Exception"
            else:
                item["status"] = "Unclassified"
        state = procedure_state(item)
        item["state"] = state
        item["passed"] = state == STATE_CLEAN
        out.append(item)
    return out


def _join_status(base: str, extras: list[str]) -> str:
    return base + ("; " + "; ".join(extras) if extras else "")


_DIMENSION_ORDER = (
    STATE_EXCEPTION,
    STATE_OPEN_CHALLENGE,
    STATE_PENDING_PARTNER,
    STATE_DIFFERENCE,
    STATE_LIMITATION,
)

_REVIEWED_LABELS = {
    STATE_EXCEPTION: "exception noted",
    STATE_OPEN_CHALLENGE: "open challenges",
    STATE_PENDING_PARTNER: "partner decision pending",
    STATE_DIFFERENCE: "differences explained",
    STATE_LIMITATION: "limitation noted",
}

_PASSED_BASE = {
    STATE_EXCEPTION: ("Exception noted", "exception"),
    STATE_OPEN_CHALLENGE: ("Open challenges — partner follow-up", "open challenges"),
    STATE_PENDING_PARTNER: ("Pending — partner decision", "partner decision pending"),
    STATE_DIFFERENCE: ("Partial — difference noted", "difference noted"),
    STATE_LIMITATION: ("Partial — limitation", "limitation noted"),
}

_SUFFIX_DIMENSIONS = {
    "exception noted": STATE_EXCEPTION,
    "open challenges": STATE_OPEN_CHALLENGE,
    "open challenge": STATE_OPEN_CHALLENGE,
    "partner decision pending": STATE_PENDING_PARTNER,
    "differences explained": STATE_DIFFERENCE,
    "difference noted": STATE_DIFFERENCE,
    "limitation noted": STATE_LIMITATION,
}


def _ordered_dimensions(dims: set[str]) -> list[str]:
    return [d for d in _DIMENSION_ORDER if d in dims]


def derive_overall_status(status: Any, procedures: Iterable[dict[str, Any]] | None) -> Any:
    """Derive a workpaper status by merging ALL structured procedure states.

    Dimensions are merged in a fixed canonical order:
    exception → open_challenge → pending_partner → difference → limitation.
    No state dimension is dropped for any combination.

    - ``Passed`` uses a severity base phrase plus all remaining dimension labels.
    - plain ``Reviewed`` and explicit ``Reviewed — ...`` statuses both merge the
      reviewed dimensions present in the status suffix and in procedures.
    - all other statuses are left unchanged.
    """
    s = str(status).strip()
    states = [procedure_state(p) for p in procedures or [] if isinstance(p, dict)]
    dims = {st for st in states if st in _DIMENSION_ORDER}
    if s == "Passed":
        ordered = _ordered_dimensions(dims)
        if not ordered:
            return "Passed"
        first = ordered[0]
        base, first_label = _PASSED_BASE[first]
        extras = [first_label if first in (STATE_DIFFERENCE, STATE_LIMITATION) else _PASSED_BASE[d][1]
                  for d in ordered[1:]]
        if first in (STATE_DIFFERENCE, STATE_LIMITATION):
            # Base text already includes the dimension; append only other dimensions.
            extras = []
            for d in ordered[1:]:
                extras.append(_PASSED_BASE[d][1])
        else:
            extras = [_PASSED_BASE[d][1] for d in ordered[1:]]
        return _join_status(base, extras)
    if s == "Reviewed":
        ordered = _ordered_dimensions(dims)
        if not ordered:
            return "Reviewed"
        return "Reviewed — " + "; ".join(_REVIEWED_LABELS[d] for d in ordered)
    if s.startswith("Reviewed — "):
        suffix = s.split("—", 1)[1].strip()
        unknown = []
        for token in [t.strip() for t in suffix.split(";") if t.strip()]:
            dim = _SUFFIX_DIMENSIONS.get(token.lower())
            if dim:
                dims.add(dim)
            else:
                unknown.append(token)
        ordered = _ordered_dimensions(dims)
        labels = [_REVIEWED_LABELS[d] for d in ordered] + unknown
        if not labels:
            return "Reviewed"
        return "Reviewed — " + "; ".join(labels)
    return status


def polish_synthetic_conclusion(ref: str, conclusion: Any, status: Any = None) -> Any:
    """Append the curated closing to a synthetic workpaper conclusion field."""
    if not isinstance(conclusion, str) or not conclusion.strip():
        return conclusion
    t = normalise_phrases(conclusion.strip())
    if ref in SYNTHETIC_CONCLUSION_CLOSINGS:
        closing = SYNTHETIC_CONCLUSION_CLOSINGS[ref]
        return t if closing is None else _append_closing(t, closing)
    return t


def polish_supporting_conclusion(name: str, conclusion: Any, status: Any = None) -> Any:
    """Append the curated closing to a supporting workpaper conclusion field."""
    if not isinstance(conclusion, str) or not conclusion.strip():
        return conclusion
    t = normalise_phrases(conclusion.strip())
    closing = SUPPORTING_CONCLUSION_CLOSINGS.get(name)
    return t if closing is None else _append_closing(t, closing)


def normalise_real_workpaper(wp: dict[str, Any]) -> dict[str, Any]:
    """Return a real-data workpaper copy with structured procedure states.

    Raw procedure results and source conclusions are preserved unchanged.
    """
    out = dict(wp)
    out["procedures"] = normalise_procedures(wp.get("procedures"))
    return out
