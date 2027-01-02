# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
import pathlib, sys, tempfile, time, csv, io
sys.stdout.reconfigure(encoding='utf-8')
root = pathlib.Path(r'D:\Projects\autonomous-audit-firm'); sys.path.insert(0, str(root))
from app import db, entry, real_analytics
N = 50000
tb = io.StringIO(); w = csv.writer(tb)
w.writerow(["account_code", "account_name", "account_type", "debit", "credit"])
w.writerow(["1000", "Cash and bank", "Asset", "1000000", "0"])
w.writerow(["3000", "Share capital", "Equity", "0", "1000000"])
w.writerow(["Total", "", "", "1000000", "1000000"])
gl = io.StringIO(); g = csv.writer(gl)
g.writerow(["date", "entry_no", "account_code", "account_name", "debit", "credit", "description"])
for i in range(N // 2):
    g.writerow(["2025-12-15", f"JV-{i+1}", "1000", "Cash and bank", "100", "0", f"Round journal {i+1}"])
    g.writerow(["2025-12-15", f"JV-{i+1}", "3000", "Share capital", "0", "100", f"Round journal {i+1}"])
tmp = pathlib.Path(tempfile.mkdtemp(prefix="aaf_bench_"))
entry.UPLOADS_DIR = tmp / "uploads"
conn = db.connect(tmp / "t.db"); db.init_db(conn); entry.ensure_schema(conn)
t0 = time.perf_counter()
st = entry.create_draft(conn, {"client": {"client_name": "Performance Bench Ltd", "year_end": "2025-12-31", "framework": "IFRS Accounting Standards",
                                         "currency": "USD", "partner_name": "P", "industry": "Manufacturing"},
                               "acceptance": {"right_to_process": True, "demo_workspace_ack": True, "independence_considered": True}, "data_mode": "real"})
entry.add_upload(conn, st["id"], "PB_TB_2025.csv", tb.getvalue().encode())
entry.add_upload(conn, st["id"], "PB_GL_2025.csv", gl.getvalue().encode())
t1 = time.perf_counter()
v = entry.validate_draft(conn, st["id"], lightweight=False)
t2 = time.perf_counter()
eng = entry.commit_draft(conn, st["id"], {"confirm": True})
t3 = time.perf_counter()
res = real_analytics.get_analytics(conn, eng["id"])
t4 = time.perf_counter()
print({"gl_rows": N, "upload_s": round(t1 - t0, 2), "validate_s": round(t2 - t1, 2), "commit_s": round(t3 - t2, 2),
       "analytics_s": round(t4 - t3, 2), "journal_count": res["gl"].get("journal_count"), "validate_ok": v["ok"]})
