# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Sampling tools for the synthetic audit demonstration.

Two tools are implemented in plain Python:

* Monetary-unit sampling (MUS) with two strata: a 100% stratum for items at or
  above the sampling interval and a sampled stratum for items below the
  interval using a system-generated 8-digit random start (persisted per
  engagement) and a constant selection interval.
* Simple random selection without replacement using a seeded SHA-256 ranking
  with the same persisted system-generated seed, so the selection is
  reproducible and auditable after the fact.

The implementation follows ISA 530 monetary-unit sampling principles.
"""
from __future__ import annotations

import hashlib
import json
import math
import sqlite3
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from typing import Any, Iterable

CENT = Decimal("0.01")


def _d(value: Any) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _f(value: Decimal) -> float:
    return float(value.quantize(CENT, rounding=ROUND_HALF_UP))


def _validate_population(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for it in items:
        amount = _d(it["amount"])
        if amount <= 0:
            raise ValueError("MUS population must contain positive amounts only (all debits or all credits; no mixed signs or zero balances)")
        rows.append({**it, "_amount": amount})
    if not rows:
        raise ValueError("MUS population is empty")
    return rows


def mus_select(items: Iterable[dict[str, Any]], sample_size: int, seed: int) -> dict[str, Any]:
    """Systematic monetary-unit selection with a 100% stratum and a sampled stratum.

    Algorithm (our own implementation of the methodology):
    1. total book value T = sum of recorded amounts; interval J = T / sample_size.
    2. random start: an integer R in [1, 100,000,000] mapping uniformly over the
       whole first-unit interval: U1 = ceil(J * R / 100,000,000) to the cent
       (R = 100,000,000 gives J; the full interval (0, J] is covered). Next target = U1.
    3. Scan items in population order:
       - recorded amount >= J: item is selected in the 100% stratum (certainty);
       - recorded amount < J: add amount to running subtotal; when subtotal
         reaches or exceeds the current target (>=), select the item in the
         sampled stratum and advance target by J. Because amount < J, an item
         can be selected at most once.
    4. The two strata are returned with selection counts, book values and
       coverage. Totals selected can be below sample_size when certainty items
       consume part of the interval coverage, which is a property of this
       methodology (reliability is not reduced).
    """
    rows = _validate_population(items)
    try:
        n = int(sample_size)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("sample_size must be a positive integer") from exc
    if n <= 0:
        raise ValueError("sample_size must be a positive integer")
    try:
        r = int(seed)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("seed must be an integer between 1 and 100,000,000") from exc
    if r < 1 or r > 100_000_000:
        raise ValueError("seed must be an integer between 1 and 100,000,000")

    total = sum((row["_amount"] for row in rows), Decimal("0"))
    interval = total / Decimal(n)
    first_pick = (interval * Decimal(r) / Decimal(100_000_000)).quantize(CENT, rounding=ROUND_CEILING)
    if first_pick <= 0:
        first_pick = CENT
    next_target = first_pick

    certainty: list[dict[str, Any]] = []
    sampled: list[dict[str, Any]] = []
    subtotal = Decimal("0")
    sampled_book = Decimal("0")
    certainty_book = Decimal("0")

    for row in rows:
        amount = row["_amount"]
        base = {k: v for k, v in row.items() if not k.startswith("_")}
        if amount >= interval:
            certainty.append({**base, "amount": _f(amount), "stratum": "100%", "selection": "certainty (amount >= interval)"})
            certainty_book += amount
        else:
            subtotal += amount
            if subtotal >= next_target:
                sampled.append({
                    **base, "amount": _f(amount), "stratum": "sampled",
                    "selection": "monetary unit selected",
                    "cumulative_monetary_units": _f(subtotal),
                    "target_at_selection": _f(next_target),
                })
                sampled_book += amount
                next_target += interval

    selected_count = len(certainty) + len(sampled)
    selected_book = certainty_book + sampled_book
    notes = [
        "Systematic monetary-unit selection: two strata (100% certainty items and sampled items).",
        "Population must be all debits or all credits with positive amounts; mixed signs are rejected.",
        "When certainty items exist, total items selected can be fewer than the requested sample size; reliability is not reduced.",
        "This tool selects items only. Evaluation of audited values is a separate step (see mus_evaluate).",
    ]
    return {
        "method": "Monetary-unit sampling (systematic, two strata)",
        "seed": r,
        "sample_size_requested": n,
        "population_count": len(rows),
        "population_book_value": _f(total),
        "interval": _f(interval),
        "first_monetary_unit": _f(first_pick),
        "certainty_count": len(certainty),
        "sampled_count": len(sampled),
        "selected_count": selected_count,
        "certainty_book_value": _f(certainty_book),
        "sampled_book_value": _f(sampled_book),
        "selected_book_value": _f(selected_book),
        "coverage_pct": round(float(selected_book / total * 100), 2) if total else 0.0,
        "certainty_stratum": certainty,
        "sampled_stratum": sampled,
        "notes": notes,
        "markers": {"synthetic_data": True, "signed_by_system": False},
    }


def mus_evaluate(selection: dict[str, Any], audited_values: dict[str, float]) -> dict[str, Any]:
    """Summarise audited values for a MUS selection (projected misstatement only, no statistical upper limit).

    For the sampled stratum each item's tainting = (book - audited) / book is
    multiplied by the selection interval; the 100% stratum uses actual
    misstatements. This is a transparent point-estimate projection, not a
    statistical confidence bound.
    """
    interval = Decimal(str(selection["interval"]))
    certainty_rows = []
    sampled_rows = []
    certainty_mis = Decimal("0")
    taintings = []
    for it in selection.get("certainty_stratum", []):
        book = _d(it["amount"])
        audited = _d(audited_values.get(it["id"], it["amount"])) if "id" in it else book
        mis = book - audited
        certainty_mis += mis
        certainty_rows.append({**it, "audited": _f(audited), "misstatement": _f(mis)})
    for it in selection.get("sampled_stratum", []):
        key = it.get("id")
        book = _d(it["amount"])
        audited = _d(audited_values.get(key, it["amount"])) if key is not None else book
        mis = book - audited
        taint = (mis / book) if book else Decimal("0")
        taintings.append(taint)
        sampled_rows.append({**it, "audited": _f(audited), "misstatement": _f(mis), "tainting_rate": float(taint)})
    projected_sampled = sum(taintings, Decimal("0")) * interval
    total_projected = certainty_mis + projected_sampled
    return {
        "certainty_misstatement": _f(certainty_mis),
        "sum_tainting_rates": round(float(sum(taintings, Decimal("0"))), 6),
        "projected_sampled_misstatement": _f(projected_sampled),
        "projected_total_misstatement": _f(total_projected),
        "certainty_items": certainty_rows,
        "sampled_items": sampled_rows,
        "note": "Point-estimate projection only: actual misstatement in the 100% stratum plus interval x sum of tainting rates in the sampled stratum; no statistical upper misstatement limit is computed.",
    }


def random_select(items: Iterable[dict[str, Any]], sample_size: int, seed: int) -> dict[str, Any]:
    """Simple random selection without replacement using seeded SHA-256 ranking."""
    rows = [dict(it) for it in items]
    if not rows:
        raise ValueError("Population is empty")
    n = int(sample_size)
    if n <= 0:
        raise ValueError("sample_size must be a positive integer")
    if n > len(rows):
        raise ValueError("sample_size cannot exceed population size")
    ranked = []
    for idx, row in enumerate(rows):
        key = f"{int(seed)}:{idx}:{row.get('id', '')}"
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        ranked.append((digest, idx, row))
    ranked.sort(key=lambda x: x[0])
    chosen = sorted(ranked[:n], key=lambda x: x[1])
    selected = [
        {**row, "selection_rank": rank + 1, "ranking_hash": digest[:16]}
        for rank, (digest, idx, row) in enumerate(chosen)
    ]
    return {
        "method": "Simple random selection without replacement (seeded SHA-256 ranking)",
        "seed": int(seed),
        "population_count": len(rows),
        "sample_size": n,
        "selected_count": len(selected),
        "selected": selected,
        "notes": [
            "Each population item is ranked by SHA-256(seed:index:item_id); the lowest n hashes are selected.",
            "Reproducible: the same seed and population always produce the same selection.",
        ],
        "markers": {"synthetic_data": True, "signed_by_system": False},
    }



def attribute_plan(confidence: float = 0.95, tolerable_deviation: float = 0.05,
                   expected_deviations: int = 0) -> dict[str, Any]:
    """Binomial attribute sampling plan for a test of controls.

    Finds the smallest sample size n such that, if the true deviation rate is
    the tolerable rate, the probability of observing at most the expected
    number of deviations is no more than (1 - confidence). This is the same
    statistical logic as a standard attribute sampling table, implemented
    transparently with the exact binomial distribution.
    """
    if not (0 < confidence < 1):
        raise ValueError("confidence must be between 0 and 1")
    if not (0 < tolerable_deviation < 1):
        raise ValueError("tolerable_deviation must be between 0 and 1")
    if expected_deviations < 0:
        raise ValueError("expected_deviations cannot be negative")
    risk = 1.0 - confidence
    chosen = None
    for n in range(max(1, expected_deviations + 1), 2001):
        cdf = sum(math.comb(n, k) * (tolerable_deviation ** k) * ((1 - tolerable_deviation) ** (n - k))
                  for k in range(0, min(expected_deviations, n) + 1))
        if cdf <= risk + 1e-12:
            chosen = n
            break
    if chosen is None:
        raise ValueError("No plan found within 2,000 items; increase tolerable deviation or reduce confidence")
    return {
        "confidence": confidence, "tolerable_deviation": tolerable_deviation,
        "expected_deviations": expected_deviations, "sample_size": chosen,
        "basis": "Exact binomial: smallest n with P(X <= expected deviations | true rate = tolerable deviation) <= 1 - confidence.",
    }


def _ensure_sampling_seeds(conn: sqlite3.Connection, engagement_id: int) -> tuple[int, int]:
    """Return (MUS seed, random-selection seed), persisted separately per engagement.

    Seeds are created with ``secrets`` when missing (for example on databases
    created before this feature or legacy rows without a random_seed) and
    stored in ``sampling_settings`` so the same sample can be reproduced.
    """
    from . import db as _db, seeds as _seeds
    row = conn.execute(
        "SELECT seed, random_seed FROM sampling_settings WHERE engagement_id=?", (engagement_id,)
    ).fetchone()
    mus_seed = int(row["seed"]) if row is not None and row["seed"] is not None else None
    random_seed = int(row["random_seed"]) if row is not None and row["random_seed"] is not None else None
    changed = False
    if mus_seed is None:
        mus_seed = _seeds.system_seed()
        changed = True
    if random_seed is None:
        random_seed = _seeds.system_seed()
        changed = True
    if row is None:
        conn.execute(
            "INSERT OR IGNORE INTO sampling_settings(engagement_id, seed, random_seed, created_at) VALUES(?,?,?,?)",
            (engagement_id, mus_seed, random_seed, _db.now_iso()),
        )
        conn.commit()
    elif changed:
        conn.execute(
            "UPDATE sampling_settings SET seed=?, random_seed=? WHERE engagement_id=?",
            (mus_seed, random_seed, engagement_id),
        )
        conn.commit()
    row = conn.execute(
        "SELECT seed, random_seed FROM sampling_settings WHERE engagement_id=?", (engagement_id,)
    ).fetchone()
    return int(row["seed"]), int(row["random_seed"])


def sampling_seed(conn: sqlite3.Connection, engagement_id: int) -> int:
    """Return the persisted system-generated MUS seed for an engagement."""
    return _ensure_sampling_seeds(conn, engagement_id)[0]


def random_sampling_seed(conn: sqlite3.Connection, engagement_id: int) -> int:
    """Return the persisted system-generated simple-random-selection seed for an engagement."""
    return _ensure_sampling_seeds(conn, engagement_id)[1]


def build_sampling_report(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    """Build the sampling read model using the engagement's system-generated seed."""
    from . import db
    if conn.execute("SELECT 1 FROM engagements WHERE id=?", (engagement_id,)).fetchone() is None:
        return None
    population: list[dict[str, Any]] = []
    for row in conn.execute(
        "SELECT data_json FROM dataset_rows WHERE engagement_id=? AND dataset='manual_journals' ORDER BY row_no",
        (engagement_id,),
    ).fetchall():
        try:
            d = json.loads(row["data_json"])
        except (json.JSONDecodeError, TypeError):
            continue
        amount = d.get("amount")
        if amount is None:
            continue
        population.append({
            "id": d.get("manual_id") or d.get("entry_no") or "",
            "amount": amount,
            "reference": d.get("reference", ""),
            "description": d.get("description", ""),
            "date": d.get("journal_date", ""),
            "posted_by": d.get("posted_by", ""),
            "debit_account": d.get("debit_account", ""),
            "credit_account": d.get("credit_account", ""),
        })
    sample_size = 20
    mus_seed, random_seed = _ensure_sampling_seeds(conn, engagement_id)
    random_size = 8
    mus = mus_select(population, sample_size, mus_seed)
    random_sel = random_select(population, random_size, random_seed)
    methodology = {
        "title": "Monetary-unit sampling (systematic, two strata)",
        "population": "Manual journals — 96 entries, recorded amounts all positive (debit-side monetary units).",
        "steps": [
            "Total the recorded amounts of the population (T) and divide by the requested sample size (n) to get the selection interval J = T / n.",
            "Use the engagement's system-generated MUS start R (persisted separately in sampling_settings, integer 1..100,000,000); first monetary unit U1 = round up (J x R / 100,000,000) to the cent. R maps uniformly over the whole interval (0, J].",
            "Scan the population in order. Any item with recorded amount >= J is selected in the 100% stratum (certainty item).",
            "For items below J, accumulate a running subtotal; when the subtotal reaches or exceeds (>=) the current target, select that item in the sampled stratum and advance the target by J.",
            "Because a lower-stratum item is smaller than J, it can be hit at most once. Certainty items consume interval coverage, so total items selected may be below n; reliability is not reduced.",
            "Selection only: audited values are entered afterwards and misstatement = book - audited; tainting rate = misstatement / book; projected misstatement = sum(tainting rates) x J (point estimate, not an upper limit).",
        ],
        "boundary": "Deterministic Python implementation of two-stratum MUS for the synthetic demonstration, using system-generated seeds persisted separately for MUS and simple random selection for reproducibility. Selection is not an audit opinion.",
    }
    return {
        "engagement_id": engagement_id,
        "generated_at": db.now_iso(),
        "population": {"dataset": "manual_journals", "count": len(population), "book_value": mus["population_book_value"]},
        "settings": {"sample_size": sample_size, "mus_seed": mus_seed,
                     "random_selection_seed": random_seed, "random_selection_size": random_size,
                     "seed_source": "system-generated (persisted per engagement; separate MUS and random-selection seeds)"},
        "mus": mus,
        "random_selection": random_sel,
        "attribute_sampling": {
            "note": "Illustrative binomial attribute sampling plans (tests of controls); transparent implementation using the exact binomial distribution.",
            "plans": [
                attribute_plan(0.95, 0.05, 0),
                attribute_plan(0.90, 0.05, 0),
                attribute_plan(0.95, 0.10, 0),
                attribute_plan(0.95, 0.05, 1),
            ],
        },
        "methodology": methodology,
        "boundary_note": methodology["boundary"],
        "markers": {"synthetic_data": True, "signed_by_system": False, "system_never_signs": True},
    }
