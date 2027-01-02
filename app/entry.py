# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Entry layer: clients & engagements home + local upload wizard (real client data stays on this computer).

This module implements the connected version of docs/design/entry-homepage-upload.md:
- local-only draft and upload storage under data/uploads/ (content addressed by SHA-256);
- safe parsing of CSV/TSV/XLSX (structured), PDF/DOCX/PPTX/TXT/MD (evidence text), and ZIP packages;
- deterministic validation (trial balance balance, mapping/headers, missing datasets);
- committing a real-data engagement as a registered intake file, with deterministic
  shadow-audit analytics computed separately by app/real_analytics.py (every worksheet
  of a workbook; TB/GL tie-out, materiality, journal-entry analytics, MUS sampling,
  exception candidates, comparative statements + derived cash flow, management-accounts
  and supporting-dataset agreement, evidence mapping, analytical workpapers, risks,
  data requests, review checks). The synthetic audit pipeline is not run on uploaded
  real data (see ADR 0005 / 0013 / 0023 / 0024 / 0025); nothing leaves 127.0.0.1 and no
  external AI/OCR service is called. Optional opt-in local adapters (app/local_ai.py:
  Tesseract OCR for scanned PDFs / images and a loopback Ollama model for draft document
  suggestions) run only when enabled in data/local_ai.json or AAF_LOCAL_AI_OCR / AAF_LOCAL_AI_LLM.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import re
import sqlite3
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from . import local_ai

ROOT = Path(__file__).resolve().parent.parent
UPLOADS_DIR = ROOT / "data" / "uploads"

MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_TOTAL_BYTES = 250 * 1024 * 1024
MAX_ZIP_ENTRIES = 500
MAX_ZIP_UNPACKED = 200 * 1024 * 1024
MAX_TEXT_CHARS = 2_000_000
MAX_ROWS = 200_000

REJECTED_EXTS = {
    ".xlsm", ".docm", ".pptm", ".exe", ".dll", ".js", ".vbs", ".ps1", ".bat", ".cmd", ".scr", ".msi", ".jar",
    ".com", ".pif", ".hta", ".lnk",
}
UNSUPPORTED_EXTS = {".xls", ".doc", ".ppt"}
STRUCTURED_EXTS = {".csv", ".tsv", ".xlsx"}
EVIDENCE_EXTS = {".pdf", ".docx", ".pptx", ".txt", ".md", ".ofx", ".qfx", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}

DATASET_LABELS = {
    "trial_balance": "Trial balance", "general_ledger": "General ledger / journal", "ar_aging": "AR ageing / confirmations",
    "ppe_register": "PPE register", "inventory": "Inventory listing", "payroll": "Payroll register",
    "related_party": "Related party register", "bank_statement": "Bank statements", "supporting": "Supporting document",
    "legal": "Contracts / minutes / board pack", "management_accounts": "Management accounts",
    "confirmation": "External confirmation replies", "ap_aging": "AP ageing / supplier listing",
    "group_structure": "Group structure / ownership", "fx_rates": "FX rates", "eliminations": "Consolidation eliminations",
    "adjustments": "Adjusting journals (CJE / RJE)",
    "bank_reconciliation": "Bank reconciliation",
    "lease_schedule": "Lease schedule",
    "subsequent_receipts": "Subsequent receipts",
    "temporary_differences": "Temporary differences",
    "intercompany": "Intercompany transactions",
    "segments": "Operating segments",
    "revenue_disaggregation": "Revenue disaggregation",
    "related_party_transactions": "Related party transactions",
    "contingencies": "Commitments, contingencies and guarantees",
    "delivery": "Delivery / shipping notes",
    "nrv_evidence": "NRV evidence (subsequent sales / orders)",
}


class EntryConflict(ValueError):
    """Raised when a committed engagement draft is modified or deleted."""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS entry_drafts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_json TEXT NOT NULL DEFAULT '{}',
            acceptance_json TEXT NOT NULL DEFAULT '{}',
            data_mode TEXT NOT NULL DEFAULT 'real',
            status TEXT NOT NULL DEFAULT 'draft',
            engagement_id INTEGER,
            validation_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS entry_uploads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            draft_id INTEGER NOT NULL,
            engagement_id INTEGER,
            filename TEXT NOT NULL,
            stored_rel TEXT NOT NULL DEFAULT '',
            sha256 TEXT NOT NULL DEFAULT '',
            size_bytes INTEGER NOT NULL DEFAULT 0,
            mime TEXT NOT NULL DEFAULT 'application/octet-stream',
            ext TEXT NOT NULL DEFAULT '',
            role TEXT NOT NULL DEFAULT 'evidence',
            status TEXT NOT NULL DEFAULT 'Ready',
            status_detail TEXT NOT NULL DEFAULT '',
            meta_json TEXT NOT NULL DEFAULT '{}',
            text_excerpt TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS entry_analytics (
            engagement_id INTEGER PRIMARY KEY,
            result_json TEXT NOT NULL DEFAULT '{}',
            settings_json TEXT NOT NULL DEFAULT '{}',
            computed_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS entry_analytics_settings (
            engagement_id INTEGER PRIMARY KEY,
            settings_json TEXT NOT NULL DEFAULT '{}',
            updated_at TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS entry_candidate_dispositions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            engagement_id INTEGER NOT NULL,
            ref TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Open',
            owner TEXT NOT NULL DEFAULT '',
            response TEXT NOT NULL DEFAULT '',
            evidence TEXT NOT NULL DEFAULT '',
            reviewer_signoff INTEGER NOT NULL DEFAULT 0,
            reviewer_name TEXT NOT NULL DEFAULT '',
            signed_off_at TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(engagement_id, ref)
        );
        CREATE TABLE IF NOT EXISTS entry_sampling_findings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            engagement_id INTEGER NOT NULL,
            journal_id TEXT NOT NULL,
            misstatement REAL NOT NULL DEFAULT 0,
            note TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL,
            UNIQUE(engagement_id, journal_id)
        );
        CREATE TABLE IF NOT EXISTS entry_engagements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_name TEXT NOT NULL,
            year_end TEXT NOT NULL,
            framework TEXT NOT NULL,
            currency TEXT NOT NULL,
            partner_name TEXT NOT NULL,
            industry TEXT NOT NULL DEFAULT '',
            registration_no TEXT NOT NULL DEFAULT '',
            data_mode TEXT NOT NULL DEFAULT 'real',
            status TEXT NOT NULL DEFAULT 'registered',
            upload_count INTEGER NOT NULL DEFAULT 0,
            total_bytes INTEGER NOT NULL DEFAULT 0,
            validation_json TEXT NOT NULL DEFAULT '{}',
            draft_id INTEGER,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
    )
    conn.commit()


# --------------------------------------------------------------------------- parsing helpers
def _decode_text(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-16", "gbk", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", "replace")


def _num(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    if s == "-":
        return 0.0
    if s in ("—", "–", "n/a", "N/A", "na", "NA", "nil", "Nil", "NIL"):
        return None
    neg = s.startswith("(") and s.endswith(")")
    if neg:
        s = s[1:-1]
    s = s.upper().replace("US$", "USD").replace("RM", "MYR")
    for code in ("USD", "EUR", "GBP", "SGD", "MYR", "HKD", "AUD", "CAD", "JPY", "CNY"):
        s = s.replace(code, "")
    for sym in (",", "$", "€", "£", "¥", " "):
        s = s.replace(sym, "")
    if not s or s.endswith("%"):
        return None
    mult = 1.0
    if s[-1] in ("K", "M", "B"):
        head = s[:-1]
        try:
            float(head)
            mult = {"K": 1e3, "M": 1e6, "B": 1e9}[s[-1]]
            s = head
        except ValueError:
            pass
    try:
        v = float(s) * mult
        return -v if neg else v
    except ValueError:
        return None


def _csv_rows(text: str, delimiter: str | None = None) -> list[list[str]]:
    """Parse CSV/TSV text. delimiter='\\t' forces tab-separated parsing (quoted fields may contain commas)."""
    if delimiter is None:
        sample = text[:4096]
        delim = ","
        best = 0
        for d in (",", ";", "\t", "|"):
            n = sample.count(d)
            if n > best:
                best, delim = n, d
    else:
        delim = delimiter
    rows: list[list[str]] = []
    for i, row in enumerate(csv.reader(io.StringIO(text), delimiter=delim)):
        if i >= MAX_ROWS:
            break
        if not row or all(not str(c).strip() for c in row):
            continue
        rows.append([str(c).strip() for c in row])
    return rows


def _parse_ofx(text: str) -> dict[str, Any]:
    """Parse OFX/QFX bank statement text (SGML or XML flavour) into transaction rows with a derived closing balance.

    Deterministic tag scraping only: STMTTRN blocks (DTPOSTED / TRNTYPE / TRNAMT / NAME|MEMO / FITID) and the
    LEDGERBAL BALAMT closing balance (if present). A running Balance column is derived backwards from the
    closing balance when available; opening balance = closing minus the sum of transactions.
    """
    txns = re.findall(r"<STMTTRN>(.*?)</STMTTRN>", str(text or ""), re.I | re.S)
    parsed: list[dict[str, Any]] = []
    for tx in txns:
        def _tag(name: str) -> str:
            m = re.search(rf"<{name}>\s*([^<\r\n]+)", tx, re.I)
            return m.group(1).strip() if m else ""
        raw_amt = _tag("TRNAMT").replace(",", "")
        try:
            amount = float(raw_amt)
        except ValueError:
            amount = None
        dt_raw = _tag("DTPOSTED")
        date_iso = ""
        m = re.match(r"(\d{4})(\d{2})(\d{2})", dt_raw)
        if m:
            date_iso = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        else:
            for fmt in ("%Y%m%d", "%Y-%m-%d", "%Y/%m/%d"):
                try:
                    date_iso = datetime.strptime(dt_raw[:10].replace("/", "-"), fmt.replace("/", "-")).strftime("%Y-%m-%d")
                    break
                except ValueError:
                    continue
        desc = (_tag("NAME") or _tag("MEMO") or _tag("PAYEE") or _tag("FITID") or _tag("TRNTYPE") or "Transaction").strip()
        parsed.append({"date": date_iso, "description": re.sub(r"\s+", " ", desc)[:200], "type": _tag("TRNTYPE")[:30],
                       "amount": amount, "fitid": _tag("FITID")[:60]})
    amts = [p["amount"] for p in parsed if p["amount"] is not None]
    closing = None
    mb = re.search(r"<LEDGERBAL>.*?<BALAMT>\s*([-+0-9.,]+)", str(text or ""), re.I | re.S)
    if not mb:
        mb = re.search(r"<BALAMT>\s*([-+0-9.,]+)", str(text or ""), re.I)
    if mb:
        try:
            closing = float(mb.group(1).replace(",", ""))
        except ValueError:
            closing = None
    balances: list[float | None] = [None] * len(parsed)
    opening = None
    if closing is not None and parsed and all(p["amount"] is not None for p in parsed):
        running = closing
        for i in range(len(parsed) - 1, -1, -1):
            balances[i] = round(running, 2)
            running -= float(parsed[i]["amount"])
        opening = round(running, 2)
    headers = ["Date", "Description", "Type", "Amount", "Balance"]
    rows: list[list[str]] = []
    for i, p in enumerate(parsed):
        rows.append([p["date"], p["description"], p["type"],
                     "" if p["amount"] is None else f"{p['amount']:.2f}",
                     "" if balances[i] is None else f"{balances[i]:.2f}"])
    dates = sorted(p["date"] for p in parsed if p["date"])
    return {
        "transactions": len(txns), "amounts_count": len(amts), "net_amount": round(sum(amts), 2) if amts else 0.0,
        "closing_balance": closing, "opening_balance_derived": opening,
        "date_first": dates[0] if dates else "", "date_last": dates[-1] if dates else "",
        "table_available": bool(rows),
        "table": {"headers": headers, "rows": rows[:5000], "rows_total": len(rows), "rows_truncated": len(rows) > 5000},
    }


def _fixed_width_rows(text: str) -> tuple[list[str], list[list[str]]]:
    """Detect and parse a fixed-width / column-aligned plain-text table (columns separated by 2+ spaces).

    Deterministic: a header line (2..30 column labels, separated by 2+ spaces) followed by at least two data
    lines that split into the same number of fields; at least half the rows must contain a numeric value.
    Repeated header lines and dashed separator lines are skipped. Returns ([], []) when the text is prose.
    """
    lines = [ln.rstrip("\r\n") for ln in str(text or "").splitlines()]

    def _split(line: str) -> list[str]:
        return [p.strip() for p in re.split(r"\s{2,}", line.strip()) if p.strip()]

    for hi in range(min(25, len(lines))):
        hl = lines[hi]
        if not hl.strip():
            continue
        hdr_tokens = _split(hl)
        n = len(hdr_tokens)
        if n < 2 or n > 30:
            continue
        # header labels should be mostly text (not a numeric data row)
        numeric_hdr = sum(1 for t in hdr_tokens if _num(t) is not None and not re.fullmatch(r"(?:19|20)\d{2}", t))
        if numeric_hdr > max(1, n // 3):
            continue
        block: list[list[str]] = []
        for j in range(hi + 1, min(len(lines), hi + 1 + 10000)):
            ln = lines[j]
            if not ln.strip():
                break
            if set(ln.strip()) <= set("-=_ "):
                continue
            toks = _split(ln)
            if [t.lower() for t in toks] == [t.lower() for t in hdr_tokens]:
                continue
            block.append(toks)
            if len(block) >= 5000:
                break
        if len(block) < 2:
            continue
        good = [t for t in block if len(t) == n]
        if len(good) < 2 or len(good) < int(0.7 * len(block)):
            continue
        rows = [(t + [""] * n)[:n] for t in good]
        numeric_rows = sum(1 for r in rows if any(_num(c) is not None for c in r))
        if numeric_rows < max(1, (len(rows) + 1) // 2):
            continue
        return hdr_tokens, rows
    return [], []


def _col_index(cell_ref: str) -> int:
    letters = re.match(r"[A-Z]+", cell_ref or "")
    if not letters:
        return 0
    n = 0
    for ch in letters.group(0):
        n = n * 26 + (ord(ch) - 64)
    return max(0, n - 1)


def _has_macro_part(names: list[str]) -> bool:
    """Detect embedded macro project parts in OOXML packages (path-independent)."""
    return any(n.lower().endswith("project.bin") and n.lower().split("/")[-1].startswith("vb") for n in names)


def _xlsx_all_sheets(data: bytes) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Read every worksheet of an .xlsx workbook (up to 20,000 rows per sheet)."""
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        if _has_macro_part(names):
            raise ValueError("Macros detected in workbook — remove macros and re-upload as .xlsx")
        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall(".//{http://schemas.openxmlformats.org/spreadsheetml/2006/main}si"):
                shared.append("".join(t.text or "" for t in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")))
        rels: dict[str, str] = {}
        if "xl/_rels/workbook.xml.rels" in names:
            try:
                rroot = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
                for rel in rroot:
                    rid = rel.attrib.get("Id", "")
                    target = rel.attrib.get("Target", "")
                    if rid and target:
                        rels[rid] = target
            except ET.ParseError:
                rels = {}
        sheet_defs: list[tuple[str, str]] = []
        if "xl/workbook.xml" in names:
            wb = ET.fromstring(zf.read("xl/workbook.xml"))
            for s in wb.iter():
                if s.tag.endswith("}sheet"):
                    nm = s.attrib.get("name", "")
                    rid = next((v for k, v in s.attrib.items() if k.endswith("}id")), "")
                    target = rels.get(rid, "")
                    if target:
                        target = target.lstrip("/")
                        if not target.startswith("xl/"):
                            target = "xl/" + target
                    sheet_defs.append((nm, target))
        if not sheet_defs:
            sheet_defs = [(f"Sheet{i + 1}", n) for i, n in enumerate(
                sorted(n for n in names if re.match(r"xl/worksheets/sheet\d+\.xml$", n)))]
        sheets: list[dict[str, Any]] = []
        for nm, target in sheet_defs:
            if target not in names:
                m = re.search(r"sheet(\d+)\.xml$", target or "")
                cand = f"xl/worksheets/sheet{m.group(1)}.xml" if m else ""
                if cand in names:
                    target = cand
                else:
                    continue
            root = ET.fromstring(zf.read(target))
            rows_out: list[list[str]] = []
            for row in root.iter():
                if not row.tag.endswith("}row"):
                    continue
                cells: dict[int, str] = {}
                for c in row:
                    if not c.tag.endswith("}c"):
                        continue
                    ref = c.attrib.get("r", "")
                    idx = _col_index(ref)
                    ctype = c.attrib.get("t", "")
                    v = ""
                    if ctype == "inlineStr":
                        v = "".join(x.text or "" for x in c.iter() if x.tag.endswith("}t"))
                    else:
                        val = next((x.text or "" for x in c if x.tag.endswith("}v")), "")
                        if ctype == "s":
                            try:
                                v = shared[int(val)]
                            except (ValueError, IndexError):
                                v = ""
                        else:
                            v = val
                    cells[idx] = v.strip()
                if cells:
                    width = max(cells) + 1
                    rows_out.append([cells.get(j, "") for j in range(width)])
                if len(rows_out) >= 20000:
                    break
            if not rows_out:
                continue
            sheets.append({"name": nm, "headers": rows_out[0], "rows": rows_out[1:], "row_count": len(rows_out) - 1})
        meta = {"sheets": [s["name"] for s in sheets], "sheet_count": len(sheets)}
        return sheets, meta


def _xlsx_rows(data: bytes) -> tuple[list[str], list[list[str]], dict[str, Any]]:
    """Select the sheet that looks most like the primary data table (TB / GL preferred)."""
    sheets, meta = _xlsx_all_sheets(data)
    if not sheets:
        return [], [], {"sheets": [], "sheet_count": 0}

    def sheet_score(sh: dict[str, Any]) -> float:
        headers = [str(h).strip().lower() for h in sh["headers"]]
        rows = sh["rows"]
        if not rows:
            return -1.0
        score = min(len(rows), 5000) * 0.01
        has_dc = (any("debit" in h or h in ("dr", "dr.") for h in headers)
                  and any("credit" in h or h in ("cr", "cr.") for h in headers))
        if has_dc:
            score += 100
        if any(("account" in h or "code" in h or "ledger" in h or "nominal" in h) for h in headers):
            score += 40
        if any("date" in h for h in headers):
            score += 30
        if any(("amount" in h or "balance" in h) for h in headers):
            score += 20
        nm = str(sh.get("name", "")).lower()
        if any(w in nm for w in ("cover", "index", "readme", "instruction", "contents", "notes")):
            score -= 50
        # Sheet-name hints: prefer a trial balance, then a general ledger, then other data tables.
        if "trial" in nm or re.search(r"\btb\b|tb[_ ]", nm) or nm.startswith("tb"):
            score += 60
        elif "general ledger" in nm or re.search(r"\bgl\b|gl[_ ]", nm) or nm.startswith("gl") or "journal" in nm or "ledger" in nm:
            score += 35
        elif any(w in nm for w in ("management", "ma_", "draft")):
            score += 25
        elif any(w in nm for w in ("bank", "aging", "ageing", "ar_", "inventory", "ppe", "payroll", "related", "support")):
            score += 10
        # A debit/credit table with no date or journal reference column is more likely the trial balance.
        has_date = any("date" in h or h == "time" for h in headers)
        has_entry = any(w in h for h in headers for w in ("entry", "journal", "reference", "voucher", "ref"))
        if has_dc and not has_date and not has_entry and any(("account" in h or "code" in h or "ledger" in h or "nominal" in h) for h in headers):
            score += 50
        numeric_cells = 0
        for r in rows[:200]:
            numeric_cells += sum(1 for c in r if _num(c) is not None)
        score += min(numeric_cells, 2000) * 0.02
        return score

    best = max(sheets, key=sheet_score)
    meta["sheet"] = best["name"]
    per_sheet: list[dict[str, Any]] = []
    for sh in sheets:
        try:
            ds = _analyze_table(sh["headers"], sh["rows"], str(sh.get("name", ""))).get("dataset", "supporting")
        except Exception:  # noqa: BLE001
            ds = "supporting"
        per_sheet.append({"name": sh["name"], "dataset": ds, "dataset_label": DATASET_LABELS.get(ds, ds),
                          "rows": len(sh["rows"]), "columns": len(sh["headers"])})
    meta["sheet_tables"] = per_sheet
    meta["sheet_datasets"] = sorted({p["dataset"] for p in per_sheet})
    return best["headers"], best["rows"], meta


def _row_is_total(row: list[str]) -> bool:
    """True for human total/subtotal rows in TB or GL extracts (they must not be summed)."""
    for c in row[:4]:
        s = str(c or "").strip().lower()
        if not s:
            continue
        if s in ("total", "totals", "grand total", "grand-total", "subtotal", "sub-total", "sub total", "sum", "total:"):
            return True
        if s.startswith(("total ", "total:", "grand total", "subtotal", "sub-total", "sub total", "total -")):
            return True
    return False


def _analyze_table(headers: list[str], rows: list[list[str]], filename: str) -> dict[str, Any]:
    # Skip a title / preamble above the real header row (e.g. "Trial balance (USD '000)" then the column row).
    if sum(1 for h in headers if str(h).strip()) < 2:
        for _i, _r in enumerate(rows[:7]):
            if sum(1 for c in _r if str(c).strip()) >= 2:
                headers = [str(c).strip() for c in _r]
                rows = rows[_i + 1:]
                break
    lower = [str(h).strip().lower() for h in headers]
    fname = filename.lower()
    dataset = "supporting"
    for key, words in (
        ("confirmation", ("confirmation", "confirm_reply", "confirm reply")),
        ("group_structure", ("group_structure", "group structure", "ownership", "shareholding", "subsidiaries", "group_entities")),
        ("fx_rates", ("fx_rates", "fx rates", "fx_rate", "fx rate", "fx_conversion", "fx conversion", "exchange_rate", "exchange rate", "currency_rates", "currency rates")),
        ("eliminations", ("elimination", "consolidation_adjust", "consolidation adjust", "consol_adjust")),
        ("adjustments", ("adjusting", "audit_adjust", "audit adjustment", "proposed_adjust", "proposed adjustment", "cje", "rje")),
        ("trial_balance", ("trial", "tb_", "tb ", "_tb", "trial_balance")),
        ("general_ledger", ("gl_", "_gl", "general_ledger", "journal", "ledger")),
        ("ap_aging", ("ap_aging", "ap_ageing", "ap_age", "ap ageing", "ap aging", "payable", "creditor", "purchase ledger", "supplier listing", "supplier statement")),
        ("ar_aging", ("ar_", "receivable", "debtor", "aging")),
        ("ppe_register", ("ppe", "fixed_asset", "far", "asset_register")),
        ("inventory", ("inventory", "stock", "inventory_count")),
        ("payroll", ("payroll", "salary", "employee")),
        ("related_party_transactions", ("related_party_transaction", "related party transaction", "related_party_tx", "related transactions")),
        ("related_party", ("related", "related_parties")),
        ("segments", ("segment", "segments", "business_unit")),
        ("revenue_disaggregation", ("revenue_disaggregation", "revenue_disagg", "revenue split", "revenue_split", "revenue_stream", "revenue stream")),
        ("contingencies", ("contingenc", "guarantee", "commitment", "litigation")),
        ("nrv_evidence", ("nrv_evidence", "nrv evidence", "subsequent_sales", "subsequent sales", "sales_evidence", "nrv_support")),
        ("delivery", ("delivery", "shipping", "dispatch", "goods_issued", "grn_")),
        ("bank_reconciliation", ("bank_recon", "bank recon", "bank_reconciliation", "bank reconciliation")),
        ("bank_statement", ("bank",)),
        ("lease_schedule", ("lease_schedule", "lease schedule", "lease_liability", "lease liability", "lease_pv", "rou_schedule")),
        ("subsequent_receipts", ("subsequent_receipt", "subsequent receipt", "customer_receipt", "customer receipt", "ar_receipts", "receipts_", "cash_receipt")),
        ("temporary_differences", ("temporary_difference", "temporary difference", "temp_diff", "temp diff", "deferred_tax", "deferred tax", "tax_base", "tax base")),
        ("intercompany", ("intercompany", "inter_company", "intra_group", "intragroup")),
        ("management_accounts", ("management", "management_accounts", "ma_")),
    ):
        if any(w in fname for w in words):
            dataset = key
            break
    else:
        # Header-shape detection: a table with date / journal reference columns is a ledger,
        # a table with debit/credit columns and no date/reference is a trial balance,
        # a line-item + amount table is management accounts.
        has_dc0 = (any("debit" in h or h in ("dr", "dr.") for h in lower)
                   and any("credit" in h or h in ("cr", "cr.") for h in lower))
        has_date = any("date" in h or h == "time" for h in lower)
        has_entry = any(w in h for h in lower for w in ("entry", "journal", "reference", "voucher", "ref"))
        has_confirm0 = any("confirm" in h for h in lower) and any(
            w in h for h in lower for w in ("amount", "balance", "response", "status", "replied", "reply", "result"))
        has_fx0 = (any("currency" in h or h in ("ccy",) for h in lower) and any("rate" in h for h in lower)
                   and any(("closing" in h or "close" in h or "spot" in h) for h in lower))
        has_group0 = (any(("entity" in h or "subsidiary" in h) for h in lower)
                      and any(("ownership" in h or "holding" in h or "parent" in h or "shareholding" in h) for h in lower))
        has_elim0 = (any("debit" in h for h in lower) and any("credit" in h for h in lower)
                     and any(("account" in h or "caption" in h) for h in lower) and any("elimin" in h for h in lower))
        if has_fx0:
            dataset = "fx_rates"
        elif has_group0:
            dataset = "group_structure"
        elif has_elim0:
            dataset = "eliminations"
        elif has_confirm0:
            dataset = "confirmation"
        elif (any("outstanding" in h for h in lower) and any(("cheque" in h or "check" in h or "deposit" in h) for h in lower)
              and any("balance" in h for h in lower)):
            dataset = "bank_reconciliation"
        elif any("payment" in h or "lease" in h for h in lower) and any(("ibr" in h or "discount" in h or "rate" in h) for h in lower) and any(("term" in h or "months" in h or "years" in h) for h in lower):
            dataset = "lease_schedule"
        elif any(("customer" in h or "debtor" in h or "payer" in h) for h in lower) and any("receipt" in h or "payment_date" in h or "receipt_date" in h for h in lower) and any("amount" in h for h in lower):
            dataset = "subsequent_receipts"
        elif any(("carrying" in h or "book_value" in h or "book value" in h) for h in lower) and any(("tax_base" in h or "tax base" in h or "tax value" in h) for h in lower):
            dataset = "temporary_differences"
        elif any(("seller" in h or "vendor" in h or "from_entity" in h or "from entity" in h) for h in lower) and any(("buyer" in h or "to_entity" in h or "to entity" in h) for h in lower) and any(("inventory" in h or "unsold" in h or "margin" in h or "unrealised" in h or "unrealized" in h) for h in lower):
            dataset = "intercompany"
        elif any("related" in h for h in lower) and any(("transaction" in h or "nature" in h or "amount" in h) for h in lower) and any(("party" in h or "related" in h) for h in lower):
            dataset = "related_party_transactions"
        elif any(h in ("segment", "segments", "business segment", "business segments", "division", "component") or "segment" in h for h in lower) and any(("revenue" in h or "sales" in h or h == "income") for h in lower):
            dataset = "segments"
        elif any(h in ("stream", "revenue stream", "product", "product line", "category", "region", "channel", "geography") or ("revenue" in h and ("stream" in h or "category" in h or "region" in h)) for h in lower) and any(("revenue" in h or "sales" in h) for h in lower) and any(h in ("stream", "category", "product", "product line", "region", "channel", "geography") for h in lower):
            dataset = "revenue_disaggregation"
        elif any(("contingen" in h or "guarantee" in h or "commitment" in h or "claim" in h or "litigation" in h) for h in lower) and any(("amount" in h or "provision" in h or "probability" in h or "likelihood" in h) for h in lower):
            dataset = "contingencies"
        elif any(("delivery" in h or "shipping" in h or "dispatch" in h or "delivered" in h) for h in lower) and any("invoice" in h or h in ("ref", "reference", "order") for h in lower):
            dataset = "delivery"
        elif any(h == "sku" or "sku" in h or h == "item" or "product" in h for h in lower) and any(("nrv" in h or "unit_price" in h or "realised" in h or "realized" in h or "selling_price" in h) for h in lower):
            dataset = "nrv_evidence"
        elif has_dc0 and (has_date or has_entry):
            dataset = "general_ledger"
        elif has_dc0:
            dataset = "trial_balance"
        elif any(h in ("line item", "line_item", "lineitem", "particulars", "caption") for h in lower) and any(
                h in ("amount", "amount (usd)", "amount_usd", "value", "current year", "this year") for h in lower):
            dataset = "management_accounts"
    dcol = next((i for i, h in enumerate(lower) if "debit" in h or h in ("dr", "dr.")), None)
    ccol = next((i for i, h in enumerate(lower) if "credit" in h or h in ("cr", "cr.")), None)
    bcol = next((i for i, h in enumerate(lower) if "balance" in h), None)
    tb_stats: dict[str, Any] | None = None
    if (dcol is not None and ccol is not None) or bcol is not None:
        total_dr = 0.0
        total_cr = 0.0
        total_bal = 0.0
        bad = 0
        skipped_totals = 0
        for r in rows:
            if not any(str(c).strip() for c in r):
                continue
            if _row_is_total(r):
                skipped_totals += 1
                continue
            if dcol is not None and ccol is not None:
                d = _num(r[dcol]) if dcol < len(r) else None
                c = _num(r[ccol]) if ccol < len(r) else None
                if d is None and c is None:
                    bad += 1
                    continue
                total_dr += d or 0.0
                total_cr += c or 0.0
            elif bcol is not None:
                b = _num(r[bcol]) if bcol < len(r) else None
                if b is None:
                    bad += 1
                    continue
                total_bal += b or 0.0
        if dcol is not None and ccol is not None:
            tb_stats = {"mode": "debit_credit", "total_debit": round(total_dr, 2), "total_credit": round(total_cr, 2),
                        "difference": round(total_dr - total_cr, 2), "balanced": abs(total_dr - total_cr) <= 0.01,
                        "unparsable_rows": bad, "skipped_total_rows": skipped_totals}
        else:
            tb_stats = {"mode": "signed_balance", "total_balance": round(total_bal, 2), "difference": round(total_bal, 2),
                        "balanced": abs(total_bal) <= 0.01, "unparsable_rows": bad,
                        "skipped_total_rows": skipped_totals}
    return {
        "dataset": dataset, "dataset_label": DATASET_LABELS.get(dataset, dataset), "headers": headers[:40],
        "columns": len(headers), "row_count": len(rows), "preview": rows[:5], "tb": tb_stats,
        "debit_col": dcol, "credit_col": ccol,
    }


def _extract_ooxml_text(data: bytes, kind: str) -> tuple[str, dict[str, Any]]:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        if _has_macro_part(names):
            raise ValueError("Macros detected — remove macros and re-upload as .docx / .pptx")
        parts: list[str] = []
        if kind == "docx":
            if "word/document.xml" in names:
                root = ET.fromstring(zf.read("word/document.xml"))
                for p in root.iter():
                    if p.tag.endswith("}p"):
                        txt = "".join(t.text or "" for t in p.iter() if t.tag.endswith("}t"))
                        if txt.strip():
                            parts.append(txt.strip())
            meta = {"paragraphs": len(parts)}
        else:  # pptx
            slides = sorted((n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                            key=lambda n: int(re.search(r"(\d+)", n).group(1)))
            notes = sorted(n for n in names if re.match(r"ppt/notesSlides/notesSlide\d+\.xml$", n))
            for n in slides + notes:
                root = ET.fromstring(zf.read(n))
                for t in root.iter():
                    if t.tag.endswith("}t") and (t.text or "").strip():
                        parts.append(t.text.strip())
            meta = {"slides": len(slides), "notes_slides": len(notes)}
        return "\n".join(parts), meta


def _extract_pdf_text(data: bytes) -> tuple[str, dict[str, Any]]:
    if b"/Encrypt" in data[:200000]:
        raise ValueError("Encrypted PDF — decrypt and re-upload")
    texts: list[str] = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        raw = m.group(1)
        try:
            chunk = zlib.decompress(raw)
        except Exception:
            chunk = raw
        if b"BT" not in chunk and b"Tj" not in chunk and b"TJ" not in chunk:
            continue
        for tm in re.finditer(rb"\((?:\\.|[^()\\])*\)\s*Tj|\[(.*?)\]\s*TJ", chunk, re.S):
            seg = tm.group(0)
            for s in re.findall(rb"\((?:\\.|[^()\\])*\)", seg):
                try:
                    texts.append(s[1:-1].decode("latin-1", "replace"))
                except Exception:
                    pass
    text = " ".join(t.strip() for t in texts if t.strip())
    text = re.sub(r"\s+", " ", text).strip()
    pages = len(re.findall(rb"/Type\s*/Page\b", data))
    return text, {"pages": pages or 1}


# --------------------------------------------------------------------------- uploads
def _sanitize_name(filename: str) -> str:
    name = (filename or "upload.bin").replace("\\", "/").split("/")[-1].strip()
    name = re.sub(r"[\x00-\x1f<>:\"|?*]", "_", name)[:200]
    return name or "upload.bin"


def _record(conn: sqlite3.Connection, upload_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM entry_uploads WHERE id=?", (upload_id,)).fetchone()
    d = dict(row) if row else {}
    if d:
        d["meta"] = json.loads(d.pop("meta_json", "{}") or "{}")
    return d


def _insert_upload(conn: sqlite3.Connection, draft_id: int, filename: str, *, stored_rel: str, sha: str,
                   size: int, mime: str, ext: str, role: str, status: str, detail: str = "",
                   meta: dict[str, Any] | None = None, text: str = "") -> int:
    cur = conn.execute(
        "INSERT INTO entry_uploads(draft_id, filename, stored_rel, sha256, size_bytes, mime, ext, role, status,"
        " status_detail, meta_json, text_excerpt, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (draft_id, filename, stored_rel, sha, size, mime, ext, role, status, detail,
         json.dumps(meta or {}, ensure_ascii=False), (text or "")[:MAX_TEXT_CHARS], _now()),
    )
    return int(cur.lastrowid)


def _store_blob(draft_id: int, sha: str, data: bytes) -> str:
    rel = f"drafts/{draft_id}/{sha}"
    target = UPLOADS_DIR / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        tmp = target.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(target)
    return rel


def _process_bytes(conn: sqlite3.Connection, draft_id: int, display_name: str, data: bytes, depth: int = 0) -> list[dict[str, Any]]:
    filename = _sanitize_name(display_name)
    ext = Path(filename).suffix.lower()
    size = len(data)
    sha = hashlib.sha256(data).hexdigest()
    out: list[dict[str, Any]] = []

    if size > MAX_FILE_BYTES:
        uid = _insert_upload(conn, draft_id, filename, stored_rel="", sha=sha, size=size, mime="application/octet-stream",
                             ext=ext, role="rejected", status="Rejected", detail="File exceeds 50 MB limit")
        return [_record(conn, uid)]

    if ext in REJECTED_EXTS or ext not in (STRUCTURED_EXTS | EVIDENCE_EXTS | UNSUPPORTED_EXTS | {".zip"}):
        detail = ("Macros/executables are never accepted — remove macros and re-upload as .xlsx / .docx / .pptx"
                  if ext in (".xlsm", ".docm", ".pptm") else f"File type not allowed ({ext or 'no extension'})")
        uid = _insert_upload(conn, draft_id, filename, stored_rel="", sha=sha, size=size, mime="application/octet-stream",
                             ext=ext, role="rejected", status="Rejected", detail=detail)
        return [_record(conn, uid)]

    if ext in UNSUPPORTED_EXTS:
        uid = _insert_upload(conn, draft_id, filename, stored_rel="", sha=sha, size=size, mime="application/octet-stream",
                             ext=ext, role="unsupported", status="Unsupported",
                             detail="Unsupported legacy format — save as .xlsx / .docx / .pptx")
        return [_record(conn, uid)]

    # duplicate check (same content in same draft)
    dup = conn.execute("SELECT id FROM entry_uploads WHERE draft_id=? AND sha256=? AND status NOT IN ('Rejected','Unsupported')",
                       (draft_id, sha)).fetchone()
    if dup and depth == 0:
        d = _record(conn, int(dup["id"]))
        d["skipped_duplicate"] = True
        return [d]

    try:
        if ext in (".csv", ".tsv"):
            if b"\x00" in data[:512] and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
                raise ValueError("Binary content does not match a CSV/text file")
            rows = _csv_rows(_decode_text(data), "\t" if ext == ".tsv" else None)
            if not rows:
                raise ValueError("Empty table — no header row found")
            headers = rows[0]
            meta = _analyze_table(headers, rows[1:], filename)
            meta["format"] = ext[1:].upper()
            rel = _store_blob(draft_id, sha, data)
            uid = _insert_upload(conn, draft_id, filename, stored_rel=rel, sha=sha, size=size,
                                 mime="text/csv" if ext == ".csv" else "text/tab-separated-values", ext=ext,
                                 role="structured", status="Ready", meta=meta)
        elif ext == ".xlsx":
            if not data.startswith(b"PK\x03\x04"):
                raise ValueError("Content is not a valid XLSX (magic bytes do not match extension)")
            try:
                headers, rows, xmeta = _xlsx_rows(data)
            except zipfile.BadZipFile as exc:
                raise ValueError("Invalid or corrupted XLSX file") from exc
            if not headers:
                raise ValueError("Workbook has no readable rows in the first sheet")
            meta = _analyze_table(headers, rows, filename)
            meta.update(xmeta)
            meta["format"] = "XLSX"
            rel = _store_blob(draft_id, sha, data)
            uid = _insert_upload(conn, draft_id, filename, stored_rel=rel, sha=sha, size=size,
                                 mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ext=ext,
                                 role="structured", status="Ready", meta=meta)
        elif ext in (".txt", ".md", ".ofx", ".qfx"):
            text = _decode_text(data)
            if "\x00" in text[:512]:
                raise ValueError("Binary content is not valid text")
            _meta: dict[str, Any] = {"chars": len(text)}
            _mime = "text/plain"
            _detail = f"{len(text):,} characters extracted"
            _role = "evidence"
            _status = "Text extracted"
            if ext in (".ofx", ".qfx") or "<OFX" in text[:2000].upper():
                _ofx = _parse_ofx(text)
                _txns = _ofx["transactions"]
                _meta = {"format": "OFX", "chars": len(text), "ofx_transactions": _txns,
                         "ofx_net_amount": _ofx["net_amount"], "ofx_amounts_count": _ofx["amounts_count"],
                         "ofx_closing_balance": _ofx["closing_balance"],
                         "ofx_opening_balance_derived": _ofx["opening_balance_derived"],
                         "ofx_date_first": _ofx["date_first"], "ofx_date_last": _ofx["date_last"],
                         "ofx_table_available": _ofx["table_available"]}
                if _ofx["table_available"]:
                    _meta["ofx_table"] = _ofx["table"]
                _mime = "application/x-ofx"
                _detail = f"OFX / QFX bank statement text: {_txns} transaction(s), net amount {_ofx['net_amount']:,.2f}"
                if _ofx["closing_balance"] is not None:
                    _detail += f", closing balance {_ofx['closing_balance']:,.2f}"
                if _ofx["table_available"]:
                    _detail += "; transactions parsed as a structured bank-statement table (Date / Description / Type / Amount / Balance)"
                _detail += f"; {len(text):,} characters extracted"
            elif ext == ".txt":
                _fw_h, _fw_rows = _fixed_width_rows(text)
                if _fw_h:
                    _an = _analyze_table(_fw_h, _fw_rows, filename)
                # Only promote a fixed-width table to a structured dataset when it is recognised as a known dataset;
                # otherwise keep the .txt as ordinary evidence text (prevents prose/report-like text being hijacked).
                if _fw_h and _an["dataset"] != "supporting":
                    _meta = {"format": "FIXED_WIDTH", "chars": len(text), "headers": _fw_h[:40], "columns": len(_fw_h),
                             "row_count": len(_fw_rows), "dataset": _an["dataset"], "dataset_label": _an["dataset_label"],
                             "tb": _an.get("tb"), "debit_col": _an.get("debit_col"), "credit_col": _an.get("credit_col"),
                             "preview": _fw_rows[:5],
                             "fixed_width_table": {"headers": _fw_h[:40], "rows": [r[:40] for r in _fw_rows[:5000]],
                                                   "rows_total": len(_fw_rows), "rows_truncated": len(_fw_rows) > 5000}}
                    _role, _status = "structured", "Ready"
                    _mime = "text/plain"
                    _detail = (f"Fixed-width text table recognised: {len(_fw_rows)} row(s) x {len(_fw_h)} column(s) - "
                               f"{_an['dataset_label']}; {len(text):,} characters extracted")
            rel = _store_blob(draft_id, sha, data)
            uid = _insert_upload(conn, draft_id, filename, stored_rel=rel, sha=sha, size=size, mime=_mime,
                                 ext=ext, role=_role, status=_status,
                                 detail=_detail, meta=_meta,
                                 text=text[:20000])
        elif ext in (".docx", ".pptx"):
            if not data.startswith(b"PK\x03\x04"):
                raise ValueError("Content is not a valid OOXML file (magic bytes do not match extension)")
            try:
                text, emeta = _extract_ooxml_text(data, ext[1:])
            except zipfile.BadZipFile as exc:
                raise ValueError("Invalid or corrupted OOXML file") from exc
            rel = _store_blob(draft_id, sha, data)
            status = "Text extracted" if text.strip() else "Evidence only"
            detail = f"{len(text):,} characters extracted" if text.strip() else "No text layer — registered as evidence only"
            emeta["chars"] = len(text)
            uid = _insert_upload(conn, draft_id, filename, stored_rel=rel, sha=sha, size=size,
                                 mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document" if ext == ".docx"
                                 else "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                                 ext=ext, role="evidence", status=status, detail=detail, meta=emeta, text=text[:20000])
        elif ext == ".pdf":
            if not data.startswith(b"%PDF-"):
                raise ValueError("Content is not a valid PDF (magic bytes do not match extension)")
            text, pmeta = local_ai.extract_pdf(data)
            if text is None:
                text, pmeta = _extract_pdf_text(data)
                pmeta.setdefault("ocr", False)
            rel = _store_blob(draft_id, sha, data)
            if len(text.strip()) > 20:
                status = "Text extracted"
                if pmeta.get("ocr"):
                    detail = (f"{len(text):,} characters extracted by local OCR (tesseract {pmeta.get('ocr_version') or 'unknown'}, "
                              f"{pmeta.get('ocr_pages', 0)} page(s))")
                    if pmeta.get("layout_recovery"):
                        detail += f"; layout recovery: {pmeta.get('ocr_tables_count', 0)} table(s), {len(pmeta.get('multi_column_pages') or [])} multi-column page(s)"
                else:
                    detail = f"{len(text):,} characters extracted"
            else:
                status = "Evidence only"
                if pmeta.get("ocr"):
                    detail = "Scanned PDF — local OCR returned no usable text; registered as evidence only"
                elif pmeta.get("ocr_available"):
                    detail = ("Scanned PDF — evidence only (local OCR is available but disabled; enable with: "
                              "python audit_platform.py local-ai enable-ocr)")
                else:
                    detail = "Scanned PDF — evidence only (local OCR is not enabled or Tesseract is not installed)"
            pmeta["chars"] = len(text)
            uid = _insert_upload(conn, draft_id, filename, stored_rel=rel, sha=sha, size=size, mime="application/pdf",
                                 ext=ext, role="evidence", status=status, detail=detail, meta=pmeta, text=text[:20000])
        elif ext in local_ai.IMAGE_EXTS:
            rel = _store_blob(draft_id, sha, data)
            text, imeta = local_ai.ocr_image(data, ext)
            if len(text.strip()) > 20:
                status = "Text extracted"
                imeta["chars"] = len(text)
                detail = f"{len(text):,} characters extracted by local OCR (tesseract {imeta.get('ocr_version') or 'unknown'})"
            else:
                status = "Evidence only"
                imeta["chars"] = 0
                if imeta.get("ocr"):
                    detail = "Image — local OCR returned no usable text; registered as evidence only"
                elif imeta.get("ocr_available"):
                    detail = ("Image — evidence only (local OCR is available but disabled; enable with: "
                              "python audit_platform.py local-ai enable-ocr)")
                else:
                    detail = "Image — evidence only (local OCR is not enabled or Tesseract is not installed)"
            image_mimes = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".tif": "image/tiff",
                           ".tiff": "image/tiff", ".bmp": "image/bmp"}
            uid = _insert_upload(conn, draft_id, filename, stored_rel=rel, sha=sha, size=size,
                                 mime=image_mimes.get(ext, "image/" + ext[1:]), ext=ext, role="evidence", status=status,
                                 detail=detail, meta=imeta, text=text[:20000])
        elif ext == ".zip":
            if depth > 0:
                uid = _insert_upload(conn, draft_id, filename, stored_rel="", sha=sha, size=size, mime="application/zip",
                                     ext=ext, role="unsupported", status="Rejected", detail="Nested ZIP files are not unpacked")
                return [_record(conn, uid)]
            if not data.startswith(b"PK\x03\x04"):
                raise ValueError("Content is not a valid ZIP file")
            children: list[tuple[str, bytes]] = []
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as zf:
                    infos = zf.infolist()
                    if len(infos) > MAX_ZIP_ENTRIES:
                        raise ValueError(f"ZIP has more than {MAX_ZIP_ENTRIES} entries")
                    total = 0
                    for info in infos:
                        if info.is_dir():
                            continue
                        nm = info.filename.replace("\\", "/")
                        if info.flag_bits & 0x1:
                            raise ValueError("Encrypted ZIP entries are not accepted")
                        if nm.startswith("/") or ".." in nm.split("/") or re.match(r"^[A-Za-z]:", nm):
                            raise ValueError("Unsafe ZIP entry path rejected")
                        cext = Path(nm).suffix.lower()
                        if cext in REJECTED_EXTS or cext == ".zip":
                            raise ValueError(f"ZIP contains a rejected/unsafe file: {nm}")
                        with zf.open(info) as fh:
                            chunk = fh.read(MAX_FILE_BYTES + 1)
                        total += len(chunk)
                        if len(chunk) > MAX_FILE_BYTES or total > MAX_ZIP_UNPACKED:
                            raise ValueError("ZIP expands beyond size limits")
                        children.append((nm, chunk))
            except zipfile.BadZipFile as exc:
                raise ValueError("Invalid or corrupted ZIP file") from exc
            rel = _store_blob(draft_id, sha, data)
            uid = _insert_upload(conn, draft_id, filename, stored_rel=rel, sha=sha, size=size, mime="application/zip",
                                 ext=ext, role="container", status="Unpacked",
                                 detail=f"{len(children)} files unpacked → added below",
                                 meta={"children": [c[0] for c in children]})
            out.append(_record(conn, uid))
            for nm, chunk in children:
                out.extend(_process_bytes(conn, draft_id, f"{filename}/{nm}", chunk, depth + 1))
            return out
        else:
            raise ValueError("File type not allowed")
        out.append(_record(conn, uid))
        return out
    except ValueError as exc:
        uid = _insert_upload(conn, draft_id, filename, stored_rel="", sha=sha, size=size, mime="application/octet-stream",
                             ext=ext, role="rejected", status="Rejected", detail=str(exc))
        return [_record(conn, uid)]


def create_draft(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    ensure_schema(conn)
    client = payload.get("client") or {}
    acceptance = payload.get("acceptance") or {}
    if not str(client.get("client_name", "")).strip():
        raise ValueError("Client name is required")
    if len(str(client.get("client_name")).strip()) < 2:
        raise ValueError("Client name must be at least 2 characters")
    data_mode = payload.get("data_mode") or "real"
    now = _now()
    cur = conn.execute(
        "INSERT INTO entry_drafts(client_json, acceptance_json, data_mode, status, created_at, updated_at)"
        " VALUES(?,?,?,?,?,?)",
        (json.dumps(client, ensure_ascii=False), json.dumps(acceptance, ensure_ascii=False), data_mode, "draft", now, now),
    )
    conn.commit()
    return get_draft(conn, int(cur.lastrowid))


def get_draft(conn: sqlite3.Connection, draft_id: int) -> dict[str, Any]:
    ensure_schema(conn)
    row = conn.execute("SELECT * FROM entry_drafts WHERE id=?", (draft_id,)).fetchone()
    if not row:
        raise ValueError("Draft not found")
    d = dict(row)
    d["client"] = json.loads(d.pop("client_json", "{}") or "{}")
    d["acceptance"] = json.loads(d.pop("acceptance_json", "{}") or "{}")
    d["validation"] = json.loads(d.pop("validation_json", "{}") or "{}")
    uploads = [dict(r) for r in conn.execute("SELECT * FROM entry_uploads WHERE draft_id=? ORDER BY id", (draft_id,)).fetchall()]
    for u in uploads:
        u["meta"] = json.loads(u.pop("meta_json", "{}") or "{}")
        if not u.get("stored_rel"):
            u["stored_rel"] = ""
    d["uploads"] = uploads
    d["total_bytes"] = sum(int(u["size_bytes"] or 0) for u in uploads if u["status"] not in ("Rejected", "Unsupported"))
    return d


def invalidate_analytics(conn: sqlite3.Connection, *, draft_id: int | None = None, engagement_id: int | None = None) -> None:
    """Drop cached shadow-audit analytics so the next read recomputes from the current files / settings."""
    try:
        if engagement_id is not None:
            conn.execute("DELETE FROM entry_analytics WHERE engagement_id=?", (int(engagement_id),))
        if draft_id is not None:
            row = conn.execute("SELECT engagement_id FROM entry_drafts WHERE id=?", (int(draft_id),)).fetchone()
            if row and row["engagement_id"] is not None:
                conn.execute("DELETE FROM entry_analytics WHERE engagement_id=?", (int(row["engagement_id"]),))
    except sqlite3.OperationalError:
        pass


def update_draft(conn: sqlite3.Connection, draft_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    ensure_schema(conn)
    row = conn.execute("SELECT * FROM entry_drafts WHERE id=?", (draft_id,)).fetchone()
    if not row:
        raise ValueError("Draft not found")
    if row["status"] == "committed" or row["engagement_id"]:
        raise EntryConflict("Committed engagements cannot be modified")
    sets, vals = [], []
    if "client" in payload:
        sets.append("client_json=?"); vals.append(json.dumps(payload["client"] or {}, ensure_ascii=False))
    if "acceptance" in payload:
        sets.append("acceptance_json=?"); vals.append(json.dumps(payload["acceptance"] or {}, ensure_ascii=False))
    if "data_mode" in payload:
        sets.append("data_mode=?"); vals.append(payload["data_mode"])
    if sets:
        sets.append("updated_at=?"); vals.append(_now()); vals.append(draft_id)
        conn.execute(f"UPDATE entry_drafts SET {', '.join(sets)} WHERE id=?", vals)
        invalidate_analytics(conn, draft_id=draft_id)
        conn.commit()
    return get_draft(conn, draft_id)


def add_upload(conn: sqlite3.Connection, draft_id: int, filename: str, data: bytes) -> list[dict[str, Any]]:
    ensure_schema(conn)
    row = conn.execute("SELECT * FROM entry_drafts WHERE id=?", (draft_id,)).fetchone()
    if not row:
        raise ValueError("Draft not found")
    if row["status"] == "committed":
        raise ValueError("Draft already committed")
    cur_total = conn.execute("SELECT COALESCE(SUM(size_bytes),0) FROM entry_uploads WHERE draft_id=? AND status NOT IN ('Rejected','Unsupported')",
                             (draft_id,)).fetchone()[0]
    if cur_total + len(data) > MAX_TOTAL_BYTES:
        raise ValueError("Total upload limit of 250 MB exceeded")
    records = _process_bytes(conn, draft_id, filename, data)
    conn.execute("UPDATE entry_drafts SET updated_at=? WHERE id=?", (_now(), draft_id))
    invalidate_analytics(conn, draft_id=draft_id)
    conn.commit()
    return records


def delete_upload(conn: sqlite3.Connection, draft_id: int, upload_id: int) -> None:
    ensure_schema(conn)
    row = conn.execute("SELECT * FROM entry_uploads WHERE id=? AND draft_id=?", (upload_id, draft_id)).fetchone()
    if not row:
        raise ValueError("Upload not found")
    draft = conn.execute("SELECT status, engagement_id FROM entry_drafts WHERE id=?", (draft_id,)).fetchone()
    if (draft and (draft["status"] == "committed" or draft["engagement_id"])) or row["engagement_id"]:
        raise EntryConflict("Files of a committed engagement cannot be removed")
    conn.execute("DELETE FROM entry_uploads WHERE id=?", (upload_id,))
    invalidate_analytics(conn, draft_id=draft_id, engagement_id=row["engagement_id"])
    conn.commit()
    if row["stored_rel"]:
        p = UPLOADS_DIR / row["stored_rel"]
        try:
            if p.exists() and not conn.execute("SELECT 1 FROM entry_uploads WHERE stored_rel=? LIMIT 1", (row["stored_rel"],)).fetchone():
                p.unlink()
        except OSError:
            pass


def delete_draft(conn: sqlite3.Connection, draft_id: int) -> None:
    ensure_schema(conn)
    row = conn.execute("SELECT status, engagement_id FROM entry_drafts WHERE id=?", (draft_id,)).fetchone()
    if row and (row["status"] == "committed" or row["engagement_id"]):
        raise EntryConflict("Committed engagements cannot be discarded")
    conn.execute("DELETE FROM entry_uploads WHERE draft_id=?", (draft_id,))
    conn.execute("DELETE FROM entry_drafts WHERE id=?", (draft_id,))
    conn.commit()
    folder = UPLOADS_DIR / "drafts" / str(draft_id)
    if folder.exists():
        for p in folder.glob("*"):
            try:
                p.unlink()
            except OSError:
                pass
        try:
            folder.rmdir()
        except OSError:
            pass


def validate_draft(conn: sqlite3.Connection, draft_id: int, lightweight: bool = False) -> dict[str, Any]:
    d = get_draft(conn, draft_id)
    uploads = [u for u in d["uploads"] if u["status"] not in ("Rejected", "Unsupported")]
    structured = [u for u in uploads if u["role"] == "structured" and u["status"] == "Ready"]
    evidence = [u for u in uploads if u["role"] == "evidence"]
    blocking: list[str] = []
    warnings: list[str] = []
    datasets = []
    if not uploads:
        blocking.append("No files uploaded — add client data before validating.")
    for u in structured:
        meta = u.get("meta") or {}
        if int(meta.get("row_count", 0)) < 1 or not meta.get("headers"):
            blocking.append(f"{u['filename']}: no data rows or missing header row.")
        if meta.get("tb") and meta.get("dataset") == "trial_balance":
            tb = meta["tb"]
            if not tb.get("balanced"):
                if tb.get("mode") == "debit_credit":
                    blocking.append(f"{u['filename']}: trial balance is not balanced — debits {tb.get('total_debit', 0):,.2f} vs credits {tb.get('total_credit', 0):,.2f} (difference {tb.get('difference', 0):,.2f}).")
                else:
                    blocking.append(f"{u['filename']}: trial balance signed balance does not sum to zero (difference {tb.get('difference', 0):,.2f}).")
            if tb.get("unparsable_rows"):
                blocking.append(f"{u['filename']}: {tb['unparsable_rows']} row(s) contain non-numeric amount values.")
        datasets.append({"upload_id": u["id"], "filename": u["filename"], "dataset": meta.get("dataset"),
                         "dataset_label": meta.get("dataset_label"), "rows": meta.get("row_count"),
                         "columns": meta.get("columns"), "tb": meta.get("tb")})
    if not structured:
        if not lightweight:
            blocking.append("No structured data (CSV / XLSX) uploaded. Select Lightweight mode (evidence only) to continue without trial balance data.")
        elif uploads:
            warnings.append("Lightweight mode: evidence only — numeric audit procedures and pipeline analytics are not available for this engagement.")
    all_ds: set[str] = set()
    for x in datasets:
        if x.get("dataset"):
            all_ds.add(str(x["dataset"]))
    for u in structured:
        for ds_name in (u.get("meta") or {}).get("sheet_datasets") or []:
            all_ds.add(str(ds_name))
    if not any(x["dataset"] == "general_ledger" for x in datasets) and "general_ledger" not in all_ds:
        warnings.append("General ledger / journal not uploaded — journal entry analytics and sampling will not be available.")
    if structured and not any(x["dataset"] == "trial_balance" for x in datasets) and "trial_balance" not in all_ds:
        warnings.append("No trial balance uploaded or found in the workbook — key figures and materiality are unavailable; upload a trial balance for materiality and TB-GL tie-out.")
    for u in structured:
        m = u.get("meta") or {}
        if m.get("format") == "XLSX" and len(m.get("sheet_tables") or []) > 1:
            named = ", ".join(f"{p['name']} ({p['dataset_label']})" for p in m["sheet_tables"][:10])
            warnings.append(f"{u['filename']}: {len(m['sheet_tables'])} worksheets read — {named}" + ("..." if len(m["sheet_tables"]) > 10 else "") + ".")
    for x in datasets:
        if x["dataset"] == "supporting":
            warnings.append(f"{x['filename']}: not recognised from the file name as a trial balance, general ledger, management accounts or a named supporting dataset — when analytics runs it re-classifies every table by its headers and content (see the Files tab); unnamed tables are not used in numeric procedures unless a dataset is detected by content.")
        if x["dataset"] in ("group_structure", "fx_rates", "eliminations"):
            label = DATASET_LABELS.get(x["dataset"], x["dataset"])
            warnings.append(f"{x['filename']}: recognised as {label} — used for the group consolidation (FX translation / elimination entries) when a group structure with at least two entity trial balances is present.")
        elif x["dataset"] == "adjustments":
            label = DATASET_LABELS.get(x["dataset"], x["dataset"])
            warnings.append(f"{x['filename']}: recognised as {label} — proposed journals are applied to produce pro forma adjusted statements when each journal balances.")
        elif x["dataset"] in ("management_accounts", "bank_statement", "ar_aging", "ap_aging", "inventory", "ppe_register", "payroll", "related_party", "confirmation", "bank_reconciliation", "lease_schedule", "subsequent_receipts", "temporary_differences", "intercompany", "segments", "revenue_disaggregation", "related_party_transactions", "contingencies", "delivery", "nrv_evidence"):
            label = DATASET_LABELS.get(x["dataset"], x["dataset"])
            warnings.append(f"{x['filename']}: recognised as {label} — compared with the trial balance-derived figures during analytics where a comparison is defined.")
    ocr_docs = [u for u in evidence if (u.get("meta") or {}).get("ocr")]
    if ocr_docs:
        warnings.append(f"{len(ocr_docs)} evidence document(s) were read with local OCR (tesseract) — machine-recognised text; review the source image before relying on it; OCR text feeds document facts / keyword leads, and OCR layout-recovered tables are flagged (OCR layout) / ocr_derived and used only as assistive machine-recognised leads (verify against source; never audit evidence or an audit opinion).")
    if any(u["status"] == "Evidence only" for u in evidence):
        warnings.append("One or more evidence documents have no text layer (scanned PDF / image) and local OCR is disabled or unavailable — registered as evidence only; enable local OCR (python audit_platform.py local-ai enable-ocr) to extract text.")
    if any(u["status"] == "Text extracted" for u in evidence):
        warnings.append("Evidence text was extracted locally for reading; it is not used by numeric procedures.")
    if local_ai.llm_enabled():
        _llm_done = 0
        for u in evidence:
            meta = u.get("meta") or {}
            if meta.get("llm_suggestion") or not str(u.get("text_excerpt") or "").strip():
                continue
            sugg = local_ai.llm_suggest(str(u.get("text_excerpt") or ""), u.get("filename", ""))
            if sugg:
                meta["llm_suggestion"] = sugg
                conn.execute("UPDATE entry_uploads SET meta_json=? WHERE id=?",
                             (json.dumps(meta, ensure_ascii=False), u["id"]))
                u["meta"] = meta
                _llm_done += 1
        if _llm_done:
            warnings.append(f"Local LLM suggested a document type / summary for {_llm_done} evidence file(s) — assistive only, not audit evidence; review the source document.")
            conn.commit()
    validation = {
        "validated_at": _now(), "lightweight": bool(lightweight), "file_count": len(uploads),
        "structured_count": len(structured), "evidence_count": len(evidence),
        "blocking": blocking, "warnings": warnings, "datasets": datasets,
        "datasets_mapped": len(structured), "ok": len(blocking) == 0,
    }
    conn.execute("UPDATE entry_drafts SET validation_json=?, updated_at=? WHERE id=?",
                 (json.dumps(validation, ensure_ascii=False), _now(), draft_id))
    conn.commit()
    return validation


def commit_draft(conn: sqlite3.Connection, draft_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    d = get_draft(conn, draft_id)
    if d["status"] == "committed" and d.get("engagement_id"):
        return get_entry_engagement(conn, int(d["engagement_id"]))
    lightweight = bool(payload.get("lightweight"))
    validation = validate_draft(conn, draft_id, lightweight=lightweight)
    if validation["blocking"]:
        raise ValueError("Validation has blocking issues: " + " ".join(validation["blocking"]))
    client = d["client"]
    client_name = str(client.get("client_name") or "").strip()
    if len(client_name) < 2:
        raise ValueError("Client name is required (at least 2 characters)")
    partner_name = str(client.get("partner_name") or "").strip()
    if not partner_name:
        raise ValueError("Engagement partner (human) is required")
    now = _now()
    cur = conn.execute(
        "INSERT INTO entry_engagements(client_name, year_end, framework, currency, partner_name, industry,"
        " registration_no, data_mode, status, upload_count, total_bytes, validation_json, draft_id, created_at, updated_at)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (client_name, str(client.get("year_end") or "2025-12-31"),
         str(client.get("framework") or "IFRS Accounting Standards"), str(client.get("currency") or "USD"),
         partner_name, str(client.get("industry") or ""),
         str(client.get("registration_no") or ""), d["data_mode"], "registered",
         sum(1 for u in d["uploads"] if u["status"] not in ("Rejected", "Unsupported")), d["total_bytes"],
         json.dumps(validation, ensure_ascii=False), draft_id, now, now),
    )
    eid = int(cur.lastrowid)
    folder = UPLOADS_DIR / f"entry_{eid}"
    folder.mkdir(parents=True, exist_ok=True)
    for u in d["uploads"]:
        if u.get("stored_rel") and u["status"] not in ("Rejected", "Unsupported"):
            src = UPLOADS_DIR / u["stored_rel"]
            if src.exists():
                dst_rel = f"entry_{eid}/{u['sha256']}"
                dst = UPLOADS_DIR / dst_rel
                if not dst.exists():
                    dst.write_bytes(src.read_bytes())
                conn.execute("UPDATE entry_uploads SET stored_rel=?, engagement_id=? WHERE id=?", (dst_rel, eid, u["id"]))
        else:
            conn.execute("UPDATE entry_uploads SET engagement_id=? WHERE id=?", (eid, u["id"]))
    conn.execute("UPDATE entry_drafts SET status='committed', engagement_id=?, updated_at=? WHERE id=?", (eid, now, draft_id))
    conn.commit()
    # The intake register now lives under data/uploads/entry_<id>/; remove the draft working copy
    # so the same content is not stored twice.
    draft_folder = UPLOADS_DIR / "drafts" / str(draft_id)
    if draft_folder.exists():
        for path in draft_folder.glob("*"):
            try:
                if path.is_file():
                    path.unlink()
            except OSError:
                pass
        try:
            draft_folder.rmdir()
        except OSError:
            pass
    return get_entry_engagement(conn, eid)


def get_entry_engagement(conn: sqlite3.Connection, eid: int) -> dict[str, Any]:
    ensure_schema(conn)
    row = conn.execute("SELECT * FROM entry_engagements WHERE id=?", (eid,)).fetchone()
    if not row:
        raise ValueError("Uploaded engagement not found")
    d = dict(row)
    d["validation"] = json.loads(d.pop("validation_json", "{}") or "{}")
    ups = [dict(r) for r in conn.execute("SELECT * FROM entry_uploads WHERE engagement_id=? ORDER BY id", (eid,)).fetchall()]
    for u in ups:
        u["meta"] = json.loads(u.pop("meta_json", "{}") or "{}")
    d["uploads"] = ups
    return d


def _cached_analytics(conn: sqlite3.Connection, engagement_id: int) -> dict[str, Any] | None:
    try:
        row = conn.execute("SELECT result_json, computed_at FROM entry_analytics WHERE engagement_id=?",
                           (engagement_id,)).fetchone()
    except sqlite3.OperationalError:
        return None
    if row is None:
        return None
    try:
        res = json.loads(row["result_json"] or "{}")
    except Exception:  # noqa: BLE001
        return None
    return {"computed_at": row["computed_at"], "summary": res.get("summary", {}),
            "phase": res.get("phase", "")}


def home_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    ensure_schema(conn)
    synthetic = []
    for r in conn.execute(
        "SELECT id, client_name, framework, year_end, currency, status, current_stage, progress, summary_json, updated_at"
        " FROM engagements ORDER BY id DESC"
    ).fetchall():
        d = dict(r)
        summary = {}
        try:
            summary = json.loads(d.pop("summary_json", "{}") or "{}")
        except Exception:
            summary = {}
        wp = conn.execute("SELECT COUNT(*) FROM workpapers WHERE engagement_id=?", (d["id"],)).fetchone()[0]
        art = conn.execute("SELECT COUNT(*) FROM artifacts WHERE engagement_id=?", (d["id"],)).fetchone()[0]
        stages = conn.execute("SELECT COUNT(*) FROM stage_runs WHERE engagement_id=? AND status IN ('completed','completed_with_exceptions')", (d["id"],)).fetchone()[0]
        synthetic.append({
            "kind": "synthetic", "id": d["id"], "client_name": d["client_name"], "framework": d["framework"],
            "year_end": d["year_end"], "currency": d["currency"], "status": d["status"],
            "current_stage": d["current_stage"], "progress": d["progress"], "data_mode": "synthetic",
            "workpapers": wp, "artifacts": art, "stages_completed": stages, "stages_total": 11,
            "updated_at": d["updated_at"], "open_url": f"/workspace?id={d['id']}",
        })
    real = []
    for r in conn.execute("SELECT * FROM entry_engagements ORDER BY id DESC").fetchall():
        d = dict(r)
        val = json.loads(d.pop("validation_json", "{}") or "{}")
        an = _cached_analytics(conn, d["id"])
        real.append({
            "kind": "real", "id": d["id"], "client_name": d["client_name"], "framework": d["framework"],
            "year_end": d["year_end"], "currency": d["currency"], "status": d["status"],
            "current_stage": "Analytics ready" if an else "Intake registered", "progress": 0, "data_mode": "real",
            "partner_name": d["partner_name"],
            "industry": d["industry"], "upload_count": d["upload_count"], "total_bytes": d["total_bytes"],
            "datasets_mapped": val.get("datasets_mapped", 0), "validation_ok": val.get("ok", False),
            "analytics_ready": bool(an), "analytics_summary": (an or {}).get("summary"),
            "analytics_computed_at": (an or {}).get("computed_at"),
            "updated_at": d["updated_at"], "open_url": f"/api/entry/engagements/{d['id']}",
        })
    drafts = []
    for r in conn.execute("SELECT * FROM entry_drafts WHERE status='draft' ORDER BY updated_at DESC LIMIT 20").fetchall():
        d = dict(r)
        client = json.loads(d.pop("client_json", "{}") or "{}")
        cnt = conn.execute("SELECT COUNT(*) FROM entry_uploads WHERE draft_id=?", (d["id"],)).fetchone()[0]
        drafts.append({"id": d["id"], "client_name": client.get("client_name", ""), "year_end": client.get("year_end", ""),
                       "files": cnt, "updated_at": d["updated_at"]})
    return {
        "demo_engagements": synthetic, "real_engagements": real, "drafts": drafts,
        "templates": [{"id": "pbc-pack", "label": "Download PBC template pack (.zip)", "url": "/api/entry/templates/pbc-pack"}],
        "boundary_note": ("Local only. Uploaded files stay on this computer under data/uploads and are never sent to the cloud, "
                          "external AI or an OCR service. Real-client-data engagements are registered and validated at intake, "
                          "and deterministic shadow-audit analytics can be computed locally from the uploaded files (all "
                          "worksheets of a workbook): trial balance and general ledger analysis, materiality, TB-GL tie-out, "
                          "journal-entry analytics, MUS sampling, exception candidates, draft statements with a comparative "
                          "period and derived cash flow statement when a prior period is uploaded, management-accounts and "
                          "supporting-dataset agreement, evidence mapping, data-driven analytical workpapers, risks, data "
                          "requests and review checks. These are not an audit opinion, not a statutory audit file and not "
                          "signed. The synthetic audit pipeline is not run on uploaded data. The system never signs."),
    }


def template_pack() -> bytes:
    files = {
        "Trial_balance_template.csv": (
            "account_code,account_name,account_type,debit,credit,prior_debit,prior_credit\n"
            "1000,Cash and cash equivalents,Asset,0,0,0,0\n"
            "4000,Revenue,Revenue,0,0,0,0\n"
        ),
        "General_ledger_template.csv": (
            "entry_date,entry_no,account_code,account_name,description,debit,credit,posted_by,posted_at,source\n"
            "2025-01-01,MJ-001,1000,Cash and cash equivalents,Example manual journal,0,0,ADMIN,2025-01-01 09:00:00,Manual Journal\n"
        ),
        "AR_ageing_template.csv": "customer,invoice_id,invoice_date,amount,aging_bucket\n",
        "PPE_register_template.csv": "asset_id,description,acquisition_date,cost,useful_life_years,residual_value,accumulated_depreciation,depreciation_current_year\n",
        "Payroll_register_template.csv": "employee_id,name,department,annual_gross,tax_withheld,net_pay,bank_account\n",
        "Related_parties_template.csv": "related_party,relationship,transaction_type,amount\n",
        "Management_accounts_template.csv": (
            "line_item,amount\n"
            "Revenue,0\nCost of sales,0\nGross profit,0\nOperating expenses,0\nDepreciation and amortisation,0\n"
            "Finance costs,0\nProfit before tax,0\nIncome tax expense,0\nProfit for the year,0\n"
            "Total assets,0\nCash and cash equivalents,0\nTrade and other receivables,0\nInventories,0\n"
            "\"Property, plant and equipment\",0\nTrade and other payables,0\nAccruals,0\nBorrowings,0\n"
            "Share capital,0\nTotal liabilities,0\nTotal equity,0\n"
        ),
        "Bank_statement_template.csv": "date,description,debit,credit,balance\n",
        "Inventory_listing_template.csv": "item_code,description,quantity,unit_cost,value\n",
        "Confirmation_replies_template.csv": (
            "confirmation_type,counterparty,sent_date,reply_due_date,reply_date,confirmed_amount,book_amount,response,alternative_procedures\n"
            "AR,Example Customer,2025-11-15,2025-11-30,2025-11-28,0,0,Agreed,\nBank,Example Bank,2025-11-15,2025-11-30,2025-11-28,0,0,Agreed,\n"
        ),
        "AP_ageing_template.csv": "supplier,supplier_id,invoice_date,amount,ageing_bucket\n",
        "Group_structure_template.csv": (
            "entity,parent,ownership_pct,functional_currency\n"
            "Parent,,100,USD\n"
            "Subsidiary A,Parent,80,EUR\n"
        ),
        "FX_rates_template.csv": "currency,closing_rate,average_rate\nEUR,1.10,1.08\n",
        "Consolidation_eliminations_template.csv": (
            "entity,account_name,account_type,debit,credit,description\n"
            "Subsidiary A,Trade receivables,Asset,0,0,Eliminate intercompany receivable\n"
            "Parent,Trade payables,Liability,0,0,Eliminate intercompany payable\n"
        ),
        "Adjusting_journals_template.csv": (
            "journal_no,type,account_code,account_name,account_type,debit,credit,description\n"
            "CJE-01,CJE,6000,Operating expenses,Expense,0,0,Example proposed adjustment\n"
            "CJE-01,CJE,2100,Accruals,Liability,0,0,Example proposed adjustment\n"
        ),
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return buf.getvalue()
