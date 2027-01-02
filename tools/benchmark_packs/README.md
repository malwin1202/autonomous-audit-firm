# External acceptance packs

Drop a folder here (or anywhere on disk) containing `pack.json` plus the client files to run the same public
upload -> commit -> analytics flow as a real user, and compare outputs with pre-computed expected answers:

```powershell
python tools/acceptance_benchmark.py --pack tools/benchmark_packs/sample_services
```

`pack.json` format:

```json
{
  "name": "External Client Ltd",
  "client": {"client_name": "External Client Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
             "currency": "USD", "partner_name": "Malwin T'ng Ming Wei", "industry": "Services"},
  "acceptance": {"right_to_process": true, "demo_workspace_ack": true, "independence_considered": true},
  "files": ["TB_2025.csv", "Notes_2025.txt"],
  "checks": [
    {"path": "statements.pl.revenue", "equals": 50000},
    {"path": "tax_reconciliation.expected_tax", "approx": 6000, "tol": 0.01},
    {"path": "input_requirements.missing_keys", "contains": "judgements_estimates"},
    {"path": "statements.available", "truthy": true}
  ]
}
```

Supported check operators: `equals` (numeric tolerance 1e-6), `approx` (+ `tol`), `contains` (substring or list item),
`truthy`, `exists`, `gte`, `lte`. Paths use dotted keys with optional list indexes (`foo[0].bar`).

The runner prints a JSON report (`ok`, per-check `actual` / `expected`) and removes the engagement, draft and uploads it
created. Expected answers must be computed independently by the reviewer / engagement team before running; a pack
passing is regression evidence, not an audit opinion and never signed.
