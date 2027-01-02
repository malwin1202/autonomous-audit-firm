# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""System-generated seeds for synthetic data and audit sampling.

Seeds are generated at runtime with the operating system CSPRNG (``secrets``)
instead of being hard-coded. The generated values are persisted with the
engagement / analytics settings so an audit trail can reproduce a selection.

For MUS the seed is an integer R in [1, 100,000,000] that maps to the first
monetary unit U1 = ceil(J * R / 100,000,000), covering the whole interval
(0, J] uniformly (rather than truncating the first 10% of the interval).
"""
from __future__ import annotations

import secrets

SEED_MIN = 1
SEED_MAX = 100_000_000


def system_seed() -> int:
    """Return a cryptographically random integer in [1, 100,000,000]."""
    return secrets.randbelow(SEED_MAX - SEED_MIN + 1) + SEED_MIN
