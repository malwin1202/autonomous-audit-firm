# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Start the Autonomous Audit Firm — Partner Command Center (local web UI + JSON API).

Examples:
    python run_server.py                     # http://127.0.0.1:8765/
    python run_server.py --open              # also open the default browser
    python run_server.py --port 9000 --db data/audit_firm.db

Synthetic data only. The engine never signs or issues an audit report.
"""
from __future__ import annotations

from app.server import main

if __name__ == "__main__":
    raise SystemExit(main())
