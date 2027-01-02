# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Optional local AI adapters: local OCR (Tesseract) and a local LLM (Ollama).

Both adapters are **opt-in** and disabled unless enabled in ``data/local_ai.json``
(``{"ocr": true, "llm": true, "model": "qwen2.5:0.5b"}``) or with the environment
variables ``AAF_LOCAL_AI_OCR=1`` / ``AAF_LOCAL_AI_LLM=1``. Nothing leaves the
machine: OCR runs the locally installed ``tesseract`` executable and the LLM
calls the loopback Ollama API on 127.0.0.1.

Everything returned by these adapters is assistive only: machine-recognised
text, keyword/amount leads and draft suggestions. It is never audit evidence,
never an audit opinion, never signed, and must be reviewed against the source
document by the engagement team.
"""
from __future__ import annotations

import bisect
import csv
import io
import json
import os
import re
import shutil
import statistics
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "data" / "local_ai.json"
OLLAMA_PID_FILE = ROOT / "data" / ".ollama.pid"
BUNDLED_OCR_DIR = ROOT / "runtime" / "tesseract"
BUNDLED_TESSDATA_FILES = ("eng.traineddata", "osd.traineddata")
DEFAULT_MODEL = "qwen2.5:0.5b"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}

_OLLAMA_CANDIDATES = (
    r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe",
    r"C:\Program Files\Ollama\ollama.exe",
    "/usr/local/bin/ollama",
    "/usr/bin/ollama",
    "/opt/homebrew/bin/ollama",
)

_TESS_CANDIDATES = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    "/usr/bin/tesseract",
    "/usr/local/bin/tesseract",
    "/opt/homebrew/bin/tesseract",
)

BOUNDARY_NOTE = ("Local AI adapters are opt-in assistants running on this machine only (Tesseract OCR / Ollama loopback). "
                 "Their output is machine-recognised text or draft suggestions, never audit evidence, never an audit opinion and "
                 "never signed; review the source document before relying on any output.")


# --------------------------------------------------------------------------- config
def _env_flag(name: str) -> bool | None:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return None
    return raw.strip().lower() in ("1", "true", "yes", "on", "enabled")


def load_config() -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "ocr": False, "llm": False, "model": DEFAULT_MODEL, "ollama_url": DEFAULT_OLLAMA_URL,
        "max_ocr_pages": 8, "ocr_dpi": 150, "llm_timeout": 90,
    }
    try:
        if CONFIG_PATH.exists():
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                cfg.update({k: v for k, v in data.items() if k in cfg})
    except Exception:  # noqa: BLE001 - a broken local config must never break the platform
        pass
    ocr_env, llm_env = _env_flag("AAF_LOCAL_AI_OCR"), _env_flag("AAF_LOCAL_AI_LLM")
    if ocr_env is not None:
        cfg["ocr"] = ocr_env
    if llm_env is not None:
        cfg["llm"] = llm_env
    for env_key, key in (("AAF_LOCAL_AI_MODEL", "model"), ("AAF_OLLAMA_URL", "ollama_url")):
        if os.environ.get(env_key):
            cfg[key] = os.environ[env_key]
    return cfg


def save_config(*, ocr: bool | None = None, llm: bool | None = None, model: str | None = None) -> dict[str, Any]:
    cfg: dict[str, Any] = {}
    try:
        if CONFIG_PATH.exists():
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                cfg.update(raw)
    except Exception:  # noqa: BLE001
        pass
    if ocr is not None:
        cfg["ocr"] = bool(ocr)
    if llm is not None:
        cfg["llm"] = bool(llm)
    if model:
        cfg["model"] = str(model).strip()
    cfg.setdefault("model", DEFAULT_MODEL)
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8", newline="")
    return cfg


def ocr_enabled() -> bool:
    return bool(load_config().get("ocr"))


def llm_enabled() -> bool:
    return bool(load_config().get("llm"))


# --------------------------------------------------------------------------- OCR
def _bundled_tesseract() -> str:
    for name in ("tesseract.exe", "tesseract"):
        cand = BUNDLED_OCR_DIR / name
        if cand.exists():
            return str(cand)
    return ""


def tesseract_path() -> str:
    """Effective Tesseract binary: AAF_TESSERACT_PATH override -> bundled runtime -> system install."""
    env_path = os.environ.get("AAF_TESSERACT_PATH", "").strip()
    candidates: list[str] = [env_path] if env_path else []
    bundled = _bundled_tesseract()
    if bundled:
        candidates.append(bundled)
    which = shutil.which("tesseract")
    if which:
        candidates.append(which)
    candidates.extend(_TESS_CANDIDATES)
    bundled_norm = os.path.normcase(os.path.abspath(bundled)) if bundled else ""
    for c in candidates:
        if not c or not Path(c).exists():
            continue
        if bundled_norm and os.path.normcase(os.path.abspath(c)) == bundled_norm:
            # only trust the bundled runtime when its tessdata language file is present
            if not (BUNDLED_OCR_DIR / "tessdata" / "eng.traineddata").exists():
                continue
        return c
    return ""


def _system_tesseract_path() -> str:
    env_path = os.environ.get("AAF_TESSERACT_PATH", "").strip()
    candidates: list[str] = [env_path] if env_path else []
    which = shutil.which("tesseract")
    if which:
        candidates.append(which)
    candidates.extend(_TESS_CANDIDATES)
    for c in candidates:
        if c and Path(c).exists():
            return c
    return ""


def bundle_ocr(source: str | None = None) -> dict[str, Any]:
    """Copy the local Tesseract runtime (binary, DLLs, eng/osd tessdata) into runtime/tesseract.

    After bundling the platform uses its own copy under runtime/ (gitignored) and no longer
    depends on a system-wide Tesseract installation. No service or background process is needed.
    """
    src = source or _system_tesseract_path()
    if not src:
        return {"ok": False, "detail": "No system Tesseract installation found to bundle (install Tesseract or set AAF_TESSERACT_PATH)."}
    src_path = Path(src).resolve()
    src_dir = src_path.parent
    if os.path.normcase(str(src_dir)) == os.path.normcase(str(BUNDLED_OCR_DIR.resolve())):
        return {"ok": True, "detail": "Tesseract is already bundled in runtime/tesseract.", "target": str(BUNDLED_OCR_DIR),
                "files": 0, "bytes": 0}
    target = BUNDLED_OCR_DIR
    try:
        target.mkdir(parents=True, exist_ok=True)
        copied = 0
        total = 0

        def _copy(src_file: Path, dst_file: Path) -> None:
            nonlocal copied, total
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_file, dst_file)
            copied += 1
            total += src_file.stat().st_size

        _copy(src_path, target / src_path.name)
        for item in src_dir.iterdir():
            if not item.is_file():
                continue
            low = item.name.lower()
            if low.endswith((".dll", ".dylib")) or ".so" in low:
                _copy(item, target / item.name)
        tessdata_src = src_dir / "tessdata"
        tessdata_dst = target / "tessdata"
        tessdata_dst.mkdir(parents=True, exist_ok=True)
        lang_copied: list[str] = []
        for name in BUNDLED_TESSDATA_FILES:
            sf = tessdata_src / name
            if sf.exists():
                _copy(sf, tessdata_dst / name)
                lang_copied.append(name)
        for sub in ("configs", "tessconfigs"):
            sd = tessdata_src / sub
            if sd.is_dir():
                for sf in sd.rglob("*"):
                    if sf.is_file():
                        _copy(sf, tessdata_dst / sf.relative_to(tessdata_src))
        if "eng.traineddata" not in lang_copied:
            return {"ok": False, "detail": f"Source Tesseract at {src_dir} has no tessdata/eng.traineddata.", "target": str(target)}
        return {"ok": True, "detail": f"Bundled Tesseract runtime into runtime/tesseract ({copied} files, {total / (1024 * 1024):.1f} MB).",
                "source": str(src_dir), "target": str(target), "files": copied, "bytes": total, "languages": lang_copied}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": f"Bundling Tesseract failed: {str(exc)[:200]}"}


@lru_cache(maxsize=4)
def _tesseract_info(path: str) -> tuple[str, tuple[str, ...]]:
    version, langs = "", ()
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True, errors="replace", timeout=15,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout or ""
        m = re.search(r"tesseract\s+v?([\w.\-]+)", out, re.I)
        version = m.group(1) if m else out.strip().splitlines()[0][:40] if out.strip() else ""
    except Exception:  # noqa: BLE001
        pass
    try:
        out = subprocess.run([path, "--list-langs"], capture_output=True, text=True, errors="replace", timeout=15,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout or ""
        langs = tuple(ln.strip() for ln in out.splitlines()[1:] if ln.strip() and len(ln.strip()) <= 24)
    except Exception:  # noqa: BLE001
        pass
    return version, langs


def _pdf_module():
    try:
        import pymupdf  # type: ignore
        return pymupdf
    except Exception:  # noqa: BLE001
        try:
            import fitz  # type: ignore
            return fitz
        except Exception:  # noqa: BLE001
            return None


def _clean_text(text: str) -> str:
    text = text.replace("\x0c", "\n").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _run_tesseract(data: bytes, suffix: str, tess: str, *, lang: str | None = None, psm: int = 6,
                   timeout: int = 120) -> str:
    fd, tmp = tempfile.mkstemp(prefix="aaf_ocr_", suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        cfg = load_config()
        langs = _tesseract_info(tess)[1]
        use_lang = lang or ("eng" if (not langs or "eng" in langs) else langs[0])
        proc = subprocess.run([tess, tmp, "stdout", "-l", use_lang, "--psm", str(psm)],
                              capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if proc.returncode != 0 and not proc.stdout:
            return ""
        return _clean_text(proc.stdout.decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return ""
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass



def _run_tesseract_tsv(data: bytes, suffix: str, tess: str, *, lang: str | None = None, psm: int = 6,
                       timeout: int = 120) -> str:
    """Run local Tesseract with the TSV config output so word bounding boxes are available."""
    fd, tmp = tempfile.mkstemp(prefix="aaf_ocrtsv_", suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        cfg = load_config()
        langs = _tesseract_info(tess)[1]
        use_lang = lang or ("eng" if (not langs or "eng" in langs) else langs[0])
        proc = subprocess.run([tess, tmp, "stdout", "-l", use_lang, "--psm", str(psm), "tsv"],
                              capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if proc.returncode != 0 and not proc.stdout:
            return ""
        return proc.stdout.decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return ""
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


# --------------------------------------------------------------------------- OCR layout recovery (GOAL M7.2)
def parse_tesseract_tsv(tsv_text: str, *, min_conf: float = 0.0) -> list[dict[str, Any]]:
    """Parse Tesseract TSV output into level-5 word dictionaries with pixel bounding boxes."""
    words: list[dict[str, Any]] = []
    if not tsv_text or "\t" not in tsv_text:
        return words
    reader = csv.reader(io.StringIO(tsv_text), delimiter="\t", quoting=csv.QUOTE_NONE)
    header: list[str] | None = None
    for row in reader:
        if not row:
            continue
        if header is None:
            header = [str(h).lstrip("\ufeff").strip().lower() for h in row]
            continue
        if len(row) < len(header):
            row = list(row) + [""] * (len(header) - len(row))
        d = dict(zip(header, row))
        try:
            level = int(float(d.get("level") or 0))
        except ValueError:
            continue
        if level != 5:
            continue
        text = re.sub(r"[\x00-\x1f\x7f]+", "", str(d.get("text") or "")).strip()
        if not text:
            continue
        try:
            left = int(round(float(d.get("left") or 0)))
            top = int(round(float(d.get("top") or 0)))
            width = int(round(float(d.get("width") or 0)))
            height = int(round(float(d.get("height") or 0)))
            conf = float(d.get("conf") if d.get("conf") not in (None, "") else 0.0)
        except ValueError:
            continue
        if width <= 0 or height <= 0 or conf < min_conf:
            continue
        words.append({
            "text": text, "left": left, "top": top, "width": width, "height": height,
            "right": left + width, "bottom": top + height, "conf": conf,
            "block": int(float(d.get("block_num") or 0)), "par": int(float(d.get("par_num") or 0)),
            "line": int(float(d.get("line_num") or 0)),
        })
    return words


def _norm_words(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for w in words or []:
        if not isinstance(w, dict):
            continue
        text = str(w.get("text") or "").strip()
        if not text:
            continue
        try:
            if "left" in w or "width" in w:
                x0 = float(w.get("left", w.get("x0", 0)) or 0)
                y0 = float(w.get("top", w.get("y0", 0)) or 0)
                ww = float(w.get("width", 0) or 0)
                hh = float(w.get("height", 0) or 0)
                x1 = float(w.get("right", x0 + ww)) if ww == 0 else x0 + ww
                y1 = float(w.get("bottom", y0 + hh)) if hh == 0 else y0 + hh
            elif "w" in w or "h" in w:
                x0 = float(w.get("x", w.get("x0", 0)) or 0)
                y0 = float(w.get("y", w.get("y0", 0)) or 0)
                x1 = x0 + float(w.get("w") or 0)
                y1 = y0 + float(w.get("h") or 0)
            else:
                x0, y0 = float(w.get("x0", 0)), float(w.get("y0", 0))
                x1, y1 = float(w.get("x1", x0)), float(w.get("y1", y0))
        except (TypeError, ValueError):
            continue
        if x1 <= x0 or y1 <= y0:
            continue
        out.append({"text": text, "x0": x0, "y0": y0, "x1": x1, "y1": y1,
                    "cx": (x0 + x1) / 2.0, "cy": (y0 + y1) / 2.0, "h": y1 - y0})
    out.sort(key=lambda w: (round(w["cy"], 1), w["x0"], w["text"]))
    return out


def _cluster_lines(words: list[dict[str, Any]], med_h: float) -> list[dict[str, Any]]:
    """Group words into visual rows by vertical centre proximity (sorted left-to-right inside each row)."""
    if not words:
        return []
    ordered = sorted(words, key=lambda w: (w["cy"], w["x0"]))
    groups: list[list[dict[str, Any]]] = []
    tol = max(2.0, 0.5 * med_h)
    for w in ordered:
        placed = False
        if groups:
            g = groups[-1]
            g_cys = [x["cy"] for x in g]
            mean_cy = statistics.median(g_cys)
            if abs(w["cy"] - mean_cy) <= max(tol, 0.55 * min(w["h"], med_h)):
                g.append(w)
                placed = True
        if not placed:
            groups.append([w])
    lines: list[dict[str, Any]] = []
    for g in groups:
        g_sorted = sorted(g, key=lambda w: (w["x0"], w["y0"]))
        x0 = min(w["x0"] for w in g_sorted)
        x1 = max(w["x1"] for w in g_sorted)
        y0 = min(w["y0"] for w in g_sorted)
        y1 = max(w["y1"] for w in g_sorted)
        lines.append({"words": g_sorted, "x0": x0, "x1": x1, "y0": y0, "y1": y1,
                      "cy": statistics.median(w["cy"] for w in g_sorted), "width": x1 - x0,
                      "text": " ".join(w["text"] for w in g_sorted)})
    lines.sort(key=lambda ln: (ln["cy"], ln["x0"]))
    return lines


def _cells_in_line(line_words: list[dict[str, Any]], cell_gap: float) -> list[dict[str, Any]]:
    cells: list[dict[str, Any]] = []
    cur: list[dict[str, Any]] = []
    for w in sorted(line_words, key=lambda x: x["x0"]):
        if cur and (w["x0"] - cur[-1]["x1"]) > cell_gap:
            cells.append({"x0": cur[0]["x0"], "x1": cur[-1]["x1"], "text": " ".join(x["text"] for x in cur)})
            cur = [w]
        else:
            cur.append(w)
    if cur:
        cells.append({"x0": cur[0]["x0"], "x1": cur[-1]["x1"], "text": " ".join(x["text"] for x in cur)})
    return cells


def _uncovered_corridors(intervals: list[tuple[float, float]], min_width: float,
                         max_cover_frac: float = 0.0) -> list[tuple[float, float, int]]:
    """Sweep-line common whitespace corridors: x-segments covered by at most max_cover_frac of intervals."""
    if not intervals:
        return []
    n = len(intervals)
    events: list[tuple[float, int]] = []
    for a, b in intervals:
        if b > a:
            events.append((a, 1))
            events.append((b, -1))
    events.sort(key=lambda e: e[0])
    max_cov = max_cover_frac * n if max_cover_frac > 0 else 0.0
    corridors: list[tuple[float, float, int]] = []
    cur = 0
    i = 0
    run_start: float | None = None
    run_max_cov = 0
    while i < len(events):
        pos = events[i][0]
        j = i
        delta = 0
        while j < len(events) and events[j][0] == pos:
            delta += events[j][1]
            j += 1
        cur_new = cur + delta
        if j < len(events):
            next_pos = events[j][0]
            if next_pos > pos and cur_new <= max_cov + 1e-9:
                if run_start is None:
                    run_start = pos
                    run_max_cov = 0
                run_max_cov = max(run_max_cov, cur_new)
            else:
                if run_start is not None and pos - run_start >= min_width:
                    corridors.append((run_start, pos, int(round(run_max_cov))))
                run_start = None
                run_max_cov = 0
        else:
            if run_start is not None and pos - run_start >= min_width:
                corridors.append((run_start, pos, int(round(run_max_cov))))
            run_start = None
            run_max_cov = 0
        cur = cur_new
        i = j
    return corridors


def _detect_text_columns(words: list[dict[str, Any]], med_h: float) -> tuple[list[dict[str, Any]], bool]:
    """Detect newspaper-style side-by-side text columns separated by wide clean vertical gutters."""
    if len(words) < 40:
        return [], False
    min_gutter = max(26.0, 2.2 * med_h)
    gutters = _uncovered_corridors([(w["x0"], w["x1"]) for w in words], min_gutter, max_cover_frac=0.0)
    if not gutters:
        return [], False
    bounds = [w["x0"] for w in words] + [w["x1"] for w in words]
    page_l, page_r = min(bounds) - 1.0, max(bounds) + 1.0
    edges = [page_l] + [(g[0] + g[1]) / 2.0 for g in gutters] + [page_r]
    segs: list[list[dict[str, Any]]] = []
    for k in range(len(edges) - 1):
        a, b = edges[k], edges[k + 1]
        segs.append([w for w in words if a <= w["cx"] < b or (k == 0 and w["x0"] >= a and w["x1"] <= b) or (k == len(edges) - 2 and w["x0"] >= a and w["x1"] <= b)])

    def qualifies(seg_words: list[dict[str, Any]]) -> bool:
        if len(seg_words) < 20:
            return False
        lns = _cluster_lines(seg_words, med_h)
        if len(lns) < 4:
            return False
        wp = statistics.median(len(ln["words"]) for ln in lns)
        cp = statistics.median(len(ln["text"]) for ln in lns)
        return wp >= 4 and cp >= 25

    qual = [qualifies(s) for s in segs]
    best_run: list[int] = []
    cur_run: list[int] = []
    for idx, ok in enumerate(qual + [False]):
        if ok:
            cur_run.append(idx)
        else:
            if len(cur_run) > len(best_run) or (len(cur_run) == len(best_run) and len(cur_run) > 0 and sum(len(segs[i]) for i in cur_run) > sum(len(segs[i]) for i in best_run)):
                best_run = cur_run
            cur_run = []
    if len(best_run) < 2:
        return [], False
    cols: list[dict[str, Any]] = []
    for col_idx, seg_i in enumerate(best_run, 1):
        sw = sorted(segs[seg_i], key=lambda w: (w["cy"], w["x0"]))
        lns = _cluster_lines(sw, med_h)
        lns.sort(key=lambda ln: (ln["cy"], ln["x0"]))
        cols.append({
            "index": col_idx,
            "x0": round(min(w["x0"] for w in sw), 1), "x1": round(max(w["x1"] for w in sw), 1),
            "y0": round(min(w["y0"] for w in sw), 1), "y1": round(max(w["y1"] for w in sw), 1),
            "line_count": len(lns), "lines": [ln["text"] for ln in lns],
            "text": "\n".join(ln["text"] for ln in lns),
            "_words": sw,
        })
    ov_top = max(c["y0"] for c in cols)
    ov_bottom = min(c["y1"] for c in cols)
    if ov_bottom - ov_top < 0.35 * max(c["y1"] - c["y0"] for c in cols):
        return [], False
    return cols, True


def _grid_from_table_rows(rows: list[dict[str, Any]], med_h: float, depth: int = 0) -> list[dict[str, Any]]:
    """Build candidate table grids from consecutive visual rows whose cells align into vertical columns."""
    if len(rows) < 3:
        return []
    n_rows = len(rows)
    events: list[tuple[float, int]] = []
    for r in rows:
        for c in r["cells"]:
            events.append((c["x0"], 1))
            events.append((c["x1"], -1))
    events.sort(key=lambda e: (e[0], -e[1]))
    min_corr = max(12.0, 1.0 * med_h)
    cov_segments: list[tuple[float, float, bool]] = []
    i = 0
    cov_count = 0
    while i < len(events):
        pos = events[i][0]
        j = i
        while j < len(events) and events[j][0] == pos:
            cov_count += events[j][1]
            j += 1
        if j < len(events):
            nxt = events[j][0]
            if nxt > pos:
                cov_segments.append((pos, nxt, (cov_count / max(1, n_rows)) < 0.34))
        i = j
    runs: list[tuple[float, float]] = []
    ra: float | None = None
    rb: float = 0.0
    for a, b, ok in cov_segments:
        if ok:
            if ra is None:
                ra, rb = a, b
            elif a <= rb + 1e-6:
                rb = b
            else:
                runs.append((ra, rb))
                ra, rb = a, b
        else:
            if ra is not None:
                runs.append((ra, rb))
                ra, rb = None, 0.0
    if ra is not None:
        runs.append((ra, rb))
    raw_corrs: list[tuple[float, float, float]] = []
    cell_lists = [r["cells"] for r in rows]
    for pos, nxt in runs:
        width = nxt - pos
        if width < min_corr:
            continue
        xm_l, xm_r = pos + 0.05, nxt - 0.05
        n_left_start = sum(1 for cl in cell_lists if any(c["x0"] <= xm_l for c in cl))
        n_right_end = sum(1 for cl in cell_lists if any(c["x1"] >= xm_r for c in cl))
        if n_left_start >= max(2, int(0.5 * n_rows + 0.999)) and n_right_end >= max(2, int(0.5 * n_rows + 0.999)):
            raw_corrs.append((pos, nxt, width))
    if not raw_corrs:
        return []
    chosen: list[tuple[float, float, float]] = []
    for corr in sorted(raw_corrs, key=lambda c: (-c[2], c[0])):
        if all(corr[1] <= c[0] + 1e-6 or corr[0] >= c[1] - 1e-6 for c in chosen):
            chosen.append(corr)
    chosen.sort(key=lambda c: c[0])
    seps = [(c[0] + c[1]) / 2.0 for c in chosen]
    n_cols = len(seps) + 1
    if n_cols < 2 or n_cols > 30:
        return []
    grid: list[list[str]] = []
    for r in rows:
        buckets: list[list[tuple[float, str]]] = [[] for _ in range(n_cols)]
        for c in r["cells"]:
            cx = (c["x0"] + c["x1"]) / 2.0
            slot = bisect.bisect_right(seps, cx)
            if slot >= n_cols:
                slot = n_cols - 1
            buckets[slot].append((c["x0"], c["text"]))
        row_vec = [" ".join(t for _, t in sorted(b, key=lambda z: z[0])).strip() for b in buckets]
        grid.append(row_vec)

    keep_cols: list[int] = []
    for ci in range(n_cols):
        fill = sum(1 for r in grid if r[ci].strip()) / n_rows
        if fill >= 0.2 or (grid[0][ci].strip() and fill >= 0.1):
            keep_cols.append(ci)
    if len(keep_cols) < 2:
        if depth < 2 and len(rows) >= 6:
            mid = len(rows) // 2
            return _grid_from_table_rows(rows[:mid], med_h, depth + 1) + _grid_from_table_rows(rows[mid:], med_h, depth + 1)
        return []
    grid = [[r[ci] for ci in keep_cols] for r in grid]
    n_cols = len(keep_cols)
    total_cells = n_rows * n_cols
    non_empty = sum(1 for r in grid for c in r if c.strip())
    fill_ratio = non_empty / total_cells if total_cells else 0.0
    hdr_raw, body = grid[0], grid[1:]
    if len(body) < 2:
        if depth < 2 and len(rows) >= 6:
            mid = len(rows) // 2
            return _grid_from_table_rows(rows[:mid], med_h, depth + 1) + _grid_from_table_rows(rows[mid:], med_h, depth + 1)
        return []
    multi_rows = sum(1 for r in body if sum(1 for c in r if c.strip()) >= 2)
    cell_word_counts = [len(c.split()) for r in body for c in r if c.strip()]
    med_cell_words = statistics.median(cell_word_counts) if cell_word_counts else 99
    if fill_ratio < 0.55 or multi_rows < max(1, int(0.5 * len(body) + 0.999)) or med_cell_words > 10:
        if depth < 2 and len(rows) >= 6:
            mid = len(rows) // 2
            return _grid_from_table_rows(rows[:mid], med_h, depth + 1) + _grid_from_table_rows(rows[mid:], med_h, depth + 1)
        return []
    headers: list[str] = []
    seen: dict[str, int] = {}
    for ci, h in enumerate(hdr_raw):
        hh = " ".join(h.split()).strip()[:120] or f"Column {ci + 1}"
        key = hh.lower()
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            hh = f"{hh} ({seen[key]})"
        headers.append(hh)
    out_rows = [[" ".join(c.split()).strip()[:200] for c in r] for r in body]
    return [{"headers": headers, "rows": out_rows, "fill_ratio": round(fill_ratio, 3),
             "row_count": len(out_rows), "col_count": len(headers)}]


def _tables_from_words(words: list[dict[str, Any]], med_h: float) -> list[dict[str, Any]]:
    if not words:
        return []
    lines = _cluster_lines(words, med_h)
    cell_gap = max(8.0, 1.05 * med_h)
    row_objs: list[dict[str, Any]] = []
    for ln in lines:
        cells = _cells_in_line(ln["words"], cell_gap)
        row_objs.append({"y0": ln["y0"], "y1": ln["y1"], "cy": ln["cy"], "x0": ln["x0"], "x1": ln["x1"],
                         "width": ln["width"], "cells": cells})
    max_vgap = min(200.0, max(24.0, 4.5 * med_h))
    bands: list[list[dict[str, Any]]] = []
    cur_band: list[dict[str, Any]] = []
    for r in row_objs:
        if len(r["cells"]) < 2:
            if cur_band:
                bands.append(cur_band)
                cur_band = []
            continue
        if cur_band:
            prev = cur_band[-1]
            vgap = r["y0"] - prev["y1"]
            nc1, nc2 = len(prev["cells"]), len(r["cells"])
            cnt_jump = (min(nc1, nc2) < 0.5 * max(nc1, nc2)) and abs(nc1 - nc2) >= 3
            ov = min(prev["x1"], r["x1"]) - max(prev["x0"], r["x0"])
            min_w = max(1.0, min(prev["width"], r["width"]))
            if vgap > max_vgap or cnt_jump or ov < 0.3 * min_w:
                bands.append(cur_band)
                cur_band = []
        cur_band.append(r)
    if cur_band:
        bands.append(cur_band)
    out: list[dict[str, Any]] = []
    for b in bands:
        if len(b) < 3:
            continue
        out.extend(_grid_from_table_rows(b, med_h))
    return out


def recover_layout(words: list[dict[str, Any]], *, page_width: float | None = None,
                   page_height: float | None = None) -> dict[str, Any]:
    """Deterministic geometric layout recovery from OCR word bounding boxes.

    Restores multi-column reading order (column-by-column text plus header/footer lines outside
    the columns) and reconstructs tabular grids (headers + rows) from aligned cell positions and
    shared vertical whitespace corridors. Pure geometry - no AI model calls.
    """
    nw = _norm_words(words)
    if not nw:
        return {"words": 0, "multi_column": False, "column_count": 0, "columns": [], "lines": [],
                "text": "", "tables": [], "table_count": 0,
                "boundary": "OCR layout recovery is machine-recognised geometry from local Tesseract word boxes; review against the source document. Not audit evidence, not an audit opinion, never signed."}
    med_h = float(statistics.median(w["h"] for w in nw)) or 12.0
    cols_raw, multi_col = _detect_text_columns(nw, med_h)
    all_lines = _cluster_lines(nw, med_h)
    tables: list[dict[str, Any]] = []
    columns_out: list[dict[str, Any]] = []
    header_txts: list[str] = []
    footer_txts: list[str] = []
    if multi_col:
        col_top = min(c["y0"] for c in cols_raw)
        col_bot = max(c["y1"] for c in cols_raw)
        for ln in all_lines:
            if ln["y1"] <= col_top + 0.5 * med_h:
                header_txts.append(ln["text"])
            elif ln["y0"] >= col_bot - 0.5 * med_h:
                footer_txts.append(ln["text"])
        blocks: list[str] = []
        if header_txts:
            blocks.append("\n".join(header_txts))
        for c in cols_raw:
            cw = c["_words"]
            columns_out.append({"index": c["index"], "x0": c["x0"], "x1": c["x1"], "y0": c["y0"], "y1": c["y1"],
                                "line_count": c["line_count"], "text": c["text"]})
            blocks.append(c["text"])
            for t in _tables_from_words(cw, med_h):
                t["column"] = c["index"]
                tables.append(t)
        if footer_txts:
            blocks.append("\n".join(footer_txts))
        text = "\n\n".join(b for b in blocks if b.strip())
        line_texts = [ln["text"] for ln in all_lines]
    else:
        line_texts = [ln["text"] for ln in all_lines]
        text = "\n".join(line_texts)
        tables = _tables_from_words(nw, med_h)

    tables.sort(key=lambda t: (-t.get("col_count", 0), -t.get("row_count", 0), str(t.get("headers"))))
    for i, t in enumerate(tables):
        t["index"] = i + 1
    return {
        "words": len(nw), "multi_column": bool(multi_col), "column_count": len(columns_out) if multi_col else 1,
        "columns": columns_out, "lines": line_texts, "text": text,
        "tables": tables, "table_count": len(tables),
        "boundary": "OCR layout recovery is deterministic geometry over local Tesseract word boxes (assistive, machine-recognised text and tables); not audit evidence, not an audit opinion and never signed - verify against the source document.",
    }


def extract_pdf(data: bytes) -> tuple[str | None, dict[str, Any]]:
    """Extract PDF text locally; use Tesseract OCR for scanned pages when enabled.

    Returns ``(None, {})`` when PyMuPDF is not installed so the caller can fall back
    to the standard-library-only extractor.
    """
    module = _pdf_module()
    if module is None:
        return None, {}
    try:
        doc = module.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        return "", {"pages": 1, "pdf_error": str(exc)[:200], "ocr": False, "text_source": "none"}
    try:
        pages = int(getattr(doc, "page_count", 0) or 0)
        parts: list[str] = []
        for i in range(pages):
            try:
                parts.append(doc.load_page(i).get_text("text") or "")
            except Exception:  # noqa: BLE001
                parts.append("")
        text = _clean_text("\n".join(parts))
        meta: dict[str, Any] = {"pages": pages or 1, "pdf_engine": "pymupdf", "ocr": False, "text_source": "text_layer"}
        if len(text) >= 20:
            return text, meta
        tess = tesseract_path()
        meta["ocr_enabled"] = ocr_enabled()
        meta["ocr_available"] = bool(tess)
        if not (ocr_enabled() and tess):
            meta["text_source"] = "none"
            return text, meta
        cfg = load_config()
        max_pages = max(1, min(50, int(cfg.get("max_ocr_pages") or 8)))
        dpi = max(72, min(300, int(cfg.get("ocr_dpi") or 150)))
        ocr_parts: list[str] = []
        used = 0
        ocr_tables_meta: list[dict[str, Any]] = []
        ocr_layout_pages: list[dict[str, Any]] = []
        multi_col_pages: list[int] = []
        used_plain_fallback = 0
        for i in range(min(pages, max_pages)):
            try:
                pix = doc.load_page(i).get_pixmap(dpi=dpi)
                png = pix.tobytes("png")
                pw, ph = float(getattr(pix, "width", 0) or 0), float(getattr(pix, "height", 0) or 0)
            except Exception:  # noqa: BLE001
                continue
            layout: dict[str, Any] = {}
            words: list[dict[str, Any]] = []
            try:
                tsv = _run_tesseract_tsv(png, ".png", tess, psm=6)
                words = parse_tesseract_tsv(tsv)
                if words:
                    layout = recover_layout(words, page_width=pw, page_height=ph)
            except Exception:  # noqa: BLE001 - layout recovery failure falls back to plain OCR text
                layout = {}
            part = str(layout.get("text") or "").strip() if layout else ""
            if not part:
                part = _run_tesseract(png, ".png", tess)
                used_plain_fallback += 1
            if part:
                ocr_parts.append(part)
                used += 1
            tables_here = list(layout.get("tables") or []) if layout else []
            for ti, tb in enumerate(tables_here):
                if len(ocr_tables_meta) >= 10:
                    break
                hdr = [str(h)[:120] for h in (tb.get("headers") or [])[:20]]
                raw_rows = list(tb.get("rows") or [])
                rows_capped = [[str(c)[:120] for c in (r or [])[:20]] for r in raw_rows[:300]]
                ocr_tables_meta.append({"name": f"page {i + 1} ocr table {ti + 1}", "headers": hdr, "rows": rows_capped,
                                        "total_rows": len(raw_rows), "rows_capped": len(raw_rows) > len(rows_capped),
                                        "origin": "ocr_layout", "ocr_derived": True})
            if layout:
                mc = bool(layout.get("multi_column"))
                if mc:
                    multi_col_pages.append(i + 1)
                ocr_layout_pages.append({
                    "page": i + 1, "words": int(layout.get("words") or 0), "multi_column": mc,
                    "column_count": int(layout.get("column_count") or 1), "table_count": int(layout.get("table_count") or 0),
                    "columns": [{"index": c.get("index"), "line_count": c.get("line_count"),
                                 "text_preview": str(c.get("text") or "")[:160]} for c in (layout.get("columns") or [])[:6]],
                })
        ocr_text = _clean_text("\n\n".join(ocr_parts))
        version, _langs = _tesseract_info(tess)
        meta.update({"ocr": True, "ocr_engine": "tesseract", "ocr_version": version, "ocr_pages": used,
                     "ocr_truncated": pages > max_pages, "text_source": "ocr_layout" if (ocr_text and used_plain_fallback == 0) else ("ocr" if ocr_text else "none"),
                     "layout_recovery": True, "ocr_layout_engine": "tesseract-tsv + deterministic geometry",
                     "ocr_tables": ocr_tables_meta, "ocr_tables_count": len(ocr_tables_meta),
                     "ocr_tables_truncated": any(t.get("rows_capped") for t in ocr_tables_meta),
                     "multi_column_pages": multi_col_pages, "ocr_layout_pages": ocr_layout_pages,
                     "ocr_plain_fallback_pages": used_plain_fallback})
        return ocr_text, meta
    finally:
        try:
            doc.close()
        except Exception:  # noqa: BLE001
            pass


def ocr_image(data: bytes, ext: str = ".png") -> tuple[str, dict[str, Any]]:
    """OCR a single uploaded image locally when enabled (otherwise return empty text)."""
    tess = tesseract_path()
    meta: dict[str, Any] = {"image": True, "ocr": False, "text_source": "none",
                            "ocr_enabled": ocr_enabled(), "ocr_available": bool(tess)}
    if not (ocr_enabled() and tess):
        return "", meta
    suffix = ext.lower() if ext.lower() in IMAGE_EXTS else ".png"
    text = _run_tesseract(data, suffix, tess)
    version, _langs = _tesseract_info(tess)
    meta.update({"ocr": True, "ocr_engine": "tesseract", "ocr_version": version, "ocr_pages": 1 if text else 0,
                 "text_source": "ocr" if text else "none"})
    return text, meta


# --------------------------------------------------------------------------- local LLM (Ollama)
def ollama_path() -> str:
    """Locate the locally installed Ollama executable (used to start the loopback model service)."""
    env_path = os.environ.get("AAF_OLLAMA_PATH", "").strip()
    candidates: list[str] = [env_path] if env_path else []
    which = shutil.which("ollama")
    if which:
        candidates.append(which)
    for c in _OLLAMA_CANDIDATES:
        candidates.append(os.path.expandvars(c))
    for c in candidates:
        if c and Path(c).exists():
            return c
    return ""


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
            if not handle:
                return False
            code = ctypes.c_ulong()
            ok = ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(handle)
            return bool(ok) and code.value == 259  # STILL_ACTIVE
        except Exception:  # noqa: BLE001
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def managed_llm_pid() -> int | None:
    """Return the pid of the Ollama service started by this platform, if it is still running."""
    try:
        pid = int(OLLAMA_PID_FILE.read_text(encoding="utf-8").strip())
    except Exception:  # noqa: BLE001
        return None
    if _pid_alive(pid):
        return pid
    try:
        OLLAMA_PID_FILE.unlink(missing_ok=True)
    except OSError:
        pass
    return None


def _is_loopback(url: str) -> bool:
    low = url.lower()
    return ("127.0.0.1" in low) or ("localhost" in low) or ("[::1]" in low)


def _ollama_reachable(timeout: float = 1.0) -> bool:
    cfg = load_config()
    base = str(cfg.get("ollama_url") or DEFAULT_OLLAMA_URL).rstrip("/")
    payload = _http_json("GET", f"{base}/api/tags", timeout=timeout)
    return isinstance(payload, dict)


def ensure_llm_server(wait_seconds: float = 25.0) -> dict[str, Any]:
    """Make sure the loopback Ollama service is running; start it detached if needed.

    Only a loopback Ollama URL is ever auto-started. An already running service
    (for example the Ollama desktop app) is reused and not terminated by stop_llm_server().
    """
    cfg = load_config()
    base = str(cfg.get("ollama_url") or DEFAULT_OLLAMA_URL).rstrip("/")
    if _ollama_reachable(timeout=1.0):
        return {"started": False, "reachable": True, "managed": managed_llm_pid() is not None,
                "detail": "Local LLM service already running (reused)."}
    if not cfg.get("llm"):
        return {"started": False, "reachable": False, "managed": False,
                "detail": "Local LLM adapter is disabled (opt-in) - service not started."}
    if not _is_loopback(base):
        return {"started": False, "reachable": False, "managed": False,
                "detail": f"Ollama URL {base} is not loopback - the platform only auto-starts a local service."}
    exe = ollama_path()
    if not exe:
        return {"started": False, "reachable": False, "managed": False,
                "detail": "Ollama executable not found - install Ollama on this machine (or set AAF_OLLAMA_PATH)."}
    return _spawn_ollama(exe, wait_seconds=wait_seconds)


def _spawn_ollama(exe: str, wait_seconds: float = 25.0) -> dict[str, Any]:
    """Start a detached loopback `ollama serve` (platform-managed) and wait until it answers."""
    flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    proc = None
    if os.name == "nt" and getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0):
        try:
            proc = subprocess.Popen([exe, "serve"], cwd=str(ROOT), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, close_fds=True,
                                    creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB)
        except OSError:
            proc = None
    if proc is None:
        try:
            proc = subprocess.Popen([exe, "serve"], cwd=str(ROOT), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, close_fds=True, creationflags=flags)
        except Exception as exc:  # noqa: BLE001
            return {"started": False, "reachable": False, "managed": False, "detail": f"Could not start Ollama: {str(exc)[:160]}"}
    try:
        OLLAMA_PID_FILE.parent.mkdir(parents=True, exist_ok=True)
        OLLAMA_PID_FILE.write_text(str(proc.pid), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    deadline = time.time() + max(1.0, float(wait_seconds))
    while time.time() < deadline:
        if _ollama_reachable(timeout=0.8):
            return {"started": True, "reachable": True, "managed": True, "pid": proc.pid,
                    "detail": "Local LLM service started by the platform (ollama serve, loopback only)."}
        if proc.poll() is not None and not _ollama_reachable(timeout=0.5):
            break
        time.sleep(0.3)
    ok = _ollama_reachable(timeout=1.0)
    return {"started": True, "reachable": ok, "managed": _pid_alive(proc.pid), "pid": proc.pid,
            "detail": "Local LLM service started." if ok else "Local LLM service was started and is still starting; it will answer once ready."}


def stop_llm_server() -> dict[str, Any]:
    """Stop the platform-started Ollama service (never touches an externally started Ollama)."""
    pid = managed_llm_pid()
    if pid is None:
        return {"stopped": False, "detail": "No platform-started local LLM service is running."}
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=15,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            os.kill(pid, 15)
    except Exception:  # noqa: BLE001
        pass
    deadline = time.time() + 6.0
    while time.time() < deadline and _pid_alive(pid):
        time.sleep(0.25)
    try:
        OLLAMA_PID_FILE.unlink(missing_ok=True)
    except OSError:
        pass
    return {"stopped": not _pid_alive(pid), "pid": pid,
            "detail": "Platform-started local LLM service stopped." if not _pid_alive(pid) else "Could not stop the local LLM service."}


def _http_json(method: str, url: str, payload: dict[str, Any] | None = None, timeout: float = 3.0) -> dict[str, Any] | None:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - loopback URL from local config
            return json.loads(resp.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _ollama_models() -> tuple[bool, list[str]]:
    cfg = load_config()
    base = str(cfg.get("ollama_url") or DEFAULT_OLLAMA_URL).rstrip("/")
    payload = _http_json("GET", f"{base}/api/tags", timeout=1.5)
    if not isinstance(payload, dict):
        return False, []
    names: list[str] = []
    for m in payload.get("models") or []:
        if isinstance(m, dict):
            nm = str(m.get("name") or m.get("model") or "").strip()
            if nm:
                names.append(nm)
    return True, names


def llm_status() -> dict[str, Any]:
    cfg = load_config()
    reachable, models = _ollama_models()
    model = str(cfg.get("model") or DEFAULT_MODEL)
    base_model = model.split(":")[0]
    installed = any(m == model or m.split(":")[0] == base_model for m in models)
    exe = ollama_path()
    managed_pid = managed_llm_pid()
    return {"enabled": bool(cfg.get("llm")), "available": bool(reachable and installed), "reachable": reachable,
            "engine": "ollama", "endpoint": str(cfg.get("ollama_url") or DEFAULT_OLLAMA_URL),
            "model": model, "model_installed": installed, "models": models,
            "ollama_installed": bool(exe), "ollama_path": exe, "managed_by_platform": managed_pid is not None,
            "pid": managed_pid}


def llm_generate(prompt: str, *, system: str | None = None, model: str | None = None,
                 timeout: float | None = None, format_json: bool = False, num_predict: int = 220) -> dict[str, Any]:
    """Call the loopback Ollama generate API. Returns {ok, text, model, engine} or {ok: False, error}."""
    cfg = load_config()
    if not cfg.get("llm"):
        return {"ok": False, "error": "Local LLM is disabled - enable it with: python audit_platform.py local-ai enable-llm"}
    if not _ollama_reachable(timeout=1.0):
        ensure_llm_server()
    use_model = model or str(cfg.get("model") or DEFAULT_MODEL)
    base = str(cfg.get("ollama_url") or DEFAULT_OLLAMA_URL).rstrip("/")
    payload: dict[str, Any] = {
        "model": use_model, "prompt": prompt, "stream": False,
        "options": {"temperature": 0, "seed": 42, "num_predict": int(num_predict)},
    }
    if system:
        payload["system"] = system
    if format_json:
        payload["format"] = "json"
    started = time.time()
    resp = _http_json("POST", f"{base}/api/generate", payload, timeout=float(timeout or cfg.get("llm_timeout") or 90))
    if not isinstance(resp, dict):
        return {"ok": False, "error": f"Local LLM endpoint did not answer at {base} (is Ollama running?)", "model": use_model}
    text = str(resp.get("response") or "").strip()
    if not text:
        return {"ok": False, "error": "Local LLM returned an empty response", "model": use_model}
    return {"ok": True, "text": text, "model": use_model, "engine": "ollama",
            "seconds": round(time.time() - started, 2)}


def _parse_json_object(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.I)
    for candidate in (cleaned, cleaned[cleaned.find("{"): cleaned.rfind("}") + 1] if "{" in cleaned else ""):
        if not candidate:
            continue
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj
        except Exception:  # noqa: BLE001
            continue
    return {}


def llm_suggest(text: str, filename: str = "") -> dict[str, Any] | None:
    """Ask the local LLM for a draft document-type / summary suggestion (assistive only)."""
    cfg = load_config()
    if not cfg.get("llm") or not str(text or "").strip():
        return None
    st = llm_status()
    if not st["available"]:
        return None
    excerpt = re.sub(r"\s+", " ", str(text))[:2600]
    prompt = (
        "You are helping an auditor sort incoming documents. Reply with JSON only, keys: "
        "document_type (one short snake_case label such as sales_invoice, purchase_invoice, bank_statement, payroll_register, "
        "loan_agreement, confirmation_reply, contract, remittance_advice, other), "
        "summary (one complete sentence of 12 to 30 words naming the document, the parties if shown, the amount and the date if shown), "
        "key_fields (up to 5 short strings copied exactly from the text: identifiers, dates, amounts, names). "
        "Use only facts in the text; never invent; never give an opinion.\n\n"
        f"Filename: {filename or 'unknown'}\nExtracted text:\n{excerpt}"
    )
    result = llm_generate(prompt, system="You extract document metadata. Reply with JSON only.", format_json=True, num_predict=260)
    if not result.get("ok"):
        return None
    obj = _parse_json_object(result["text"])
    if not obj:
        return None
    dtype = re.sub(r"[^a-z0-9_]+", "_", str(obj.get("document_type") or "other").lower()).strip("_")[:40] or "other"
    summary = re.sub(r"\s+", " ", str(obj.get("summary") or "")).strip()[:240]
    fields_raw = obj.get("key_fields")
    fields: list[str] = []
    if isinstance(fields_raw, list):
        for f in fields_raw[:5]:
            fs = re.sub(r"\s+", " ", str(f)).strip()[:120]
            if fs:
                fields.append(fs)
    return {"document_type": dtype, "summary": summary, "key_fields": fields, "engine": "ollama",
            "model": result.get("model", st["model"]), "assisted": True,
            "note": ("Local LLM suggestion (assistive only - not audit evidence, not an opinion; may be wrong; "
                     "review the source document).")}

def llm_extract_fields(text: str, filename: str = "", *, timeout: float | None = None) -> dict[str, Any]:
    """Optional loopback-only LLM structured invoice field extraction (assistive; never auto-starts services).

    Returns ``{"ok": True, "raw": <dict>, "model": ..., "engine": "ollama"}`` or
    ``{"ok": False, "error": ...}``. Hard gates: machine opt-in (``data/local_ai.json`` / env),
    loopback Ollama URL only (never a remote / cloud endpoint), service already reachable on
    loopback (no blocking auto-start here so callers can fall back to regex immediately), and a
    parseable JSON object response. Field-level type validation is performed by the caller.
    """
    cfg = load_config()
    if not cfg.get("llm"):
        return {"ok": False, "error": "Local LLM adapter is disabled on this machine (opt-in via data/local_ai.json or AAF_LOCAL_AI_LLM=1)."}
    base = str(cfg.get("ollama_url") or DEFAULT_OLLAMA_URL).rstrip("/")
    if not _is_loopback(base):
        return {"ok": False, "error": "Local LLM endpoint is not loopback (127.0.0.1 / localhost only); non-local LLM extraction is refused."}
    clean = str(text or "").strip()
    if not clean:
        return {"ok": False, "error": "No text available for local LLM field extraction."}
    if not _ollama_reachable(timeout=1.0):
        return {"ok": False, "error": "Local Ollama service is not running or unreachable on loopback (127.0.0.1)."}
    excerpt = clean[:3500]
    prompt = (
        "Extract invoice fields from the document text for an auditor. Reply with one JSON object only with exactly these keys: "
        "invoice_number (string: the invoice reference / number as printed, or null), "
        "invoice_date (string: the invoice date in YYYY-MM-DD format if identifiable, otherwise as printed, or null), "
        "amount (number: the invoice total or amount due as a plain number without currency symbols or thousands separators, or null), "
        "currency (string: 3-letter currency code such as USD, EUR, GBP, or null), "
        "customer (string: the bill-to customer / client name only - not the supplier - or null). "
        "Copy values strictly from the text; never invent or calculate values; use null when a field is not stated.\n\n"
        f"Filename: {filename or 'unknown'}\nDocument text:\n{excerpt}"
    )
    to = float(timeout if timeout is not None else min(60.0, float(cfg.get("llm_timeout") or 90)))
    result = llm_generate(
        prompt,
        system="You extract structured invoice fields as JSON. Reply with JSON only. Use null for missing fields. Never give an opinion.",
        model=str(cfg.get("model") or DEFAULT_MODEL),
        timeout=max(3.0, to),
        format_json=True,
        num_predict=200,
    )
    if not result.get("ok"):
        return {"ok": False, "error": str(result.get("error") or "Local LLM call failed.")[:200]}
    raw_text = str(result.get("text") or "")
    obj = _parse_json_object(raw_text)
    if not obj and raw_text.strip().strip("`").strip().lower() != "{}" and "{}" not in raw_text:
        return {"ok": False, "error": "Local LLM response was not a parseable JSON object."}
    return {"ok": True, "raw": obj, "model": str(result.get("model") or cfg.get("model") or DEFAULT_MODEL),
            "engine": "ollama", "seconds": result.get("seconds")}


# --------------------------------------------------------------------------- status
def status() -> dict[str, Any]:
    cfg = load_config()
    tess = tesseract_path()
    version, langs = _tesseract_info(tess) if tess else ("", ())
    pdf_ok = _pdf_module() is not None
    return {
        "boundary": BOUNDARY_NOTE,
        "privacy": "No cloud calls: OCR runs the local tesseract executable (preferring the bundled runtime/tesseract copy) and the LLM calls the loopback Ollama API (127.0.0.1). Nothing is uploaded.",
        "config_file": str(CONFIG_PATH),
        "ocr": {"enabled": bool(cfg.get("ocr")), "available": bool(tess), "engine": "tesseract",
                "version": version, "path": tess, "languages": list(langs), "pdf_engine": "pymupdf" if pdf_ok else None,
                "pdf_available": pdf_ok, "max_pages": int(cfg.get("max_ocr_pages") or 8),
                "bundled": bool(tess) and os.path.normcase(os.path.abspath(tess)).startswith(
                    os.path.normcase(str(BUNDLED_OCR_DIR.resolve()))),
                "bundled_path": str(BUNDLED_OCR_DIR),
                "system_path": _system_tesseract_path()},
        "llm": llm_status(),
        "service_management": {
            "managed_by_platform": managed_llm_pid() is not None,
            "pid_file": str(OLLAMA_PID_FILE),
            "note": ("When the local LLM adapter is enabled, the platform auto-starts the loopback Ollama service "
                     "(ollama serve) on start / first use, reuses an Ollama that is already running, and stops the "
                     "service it started when the platform stops. It never auto-starts a non-loopback URL."),
        },
    }


# --------------------------------------------------------------------------- guided first-run setup
def _model_installed(model: str, models: list[str]) -> bool:
    want = model.strip().lower()
    base = want.split(":")[0]
    return any(m.strip().lower() == want or m.strip().lower().split(":")[0] == base for m in models)


def setup_plan(model: str | None = None) -> dict[str, Any]:
    """Read-only check of what is missing for the optional local AI adapters (no installs, no config changes)."""
    cfg = load_config()
    model = str(model or cfg.get("model") or DEFAULT_MODEL)
    tess = tesseract_path()
    bundled = bool(tess) and os.path.normcase(os.path.abspath(tess)).startswith(
        os.path.normcase(str(BUNDLED_OCR_DIR.resolve()))) and (BUNDLED_OCR_DIR / "tessdata" / "eng.traineddata").exists()
    sys_tess = _system_tesseract_path()
    exe = ollama_path()
    reachable, models = _ollama_models() if exe else (False, [])
    installed = _model_installed(model, models)
    ocr_ready = bool(tess)
    llm_ready = bool(exe and reachable and installed)
    actions: list[str] = []
    if not bundled and sys_tess:
        actions.append("bundle_ocr")
    if not ocr_ready:
        actions.append("install_tesseract")
    if not exe:
        actions.append("install_ollama")
    if exe and not installed:
        actions.append("pull_model")
    if actions:
        actions.append("enable_adapters")
    return {
        "model": model,
        "ocr": {"ready": ocr_ready, "enabled": bool(cfg.get("ocr")), "bundled": bundled, "path": tess,
                "system_available": bool(sys_tess), "system_path": sys_tess, "needs_bundle": bool(sys_tess and not bundled)},
        "llm": {"ready": llm_ready, "enabled": bool(cfg.get("llm")), "ollama_installed": bool(exe), "ollama_path": exe,
                "reachable": reachable, "model": model, "model_installed": installed, "models": models},
        "ready": bool(ocr_ready and llm_ready),
        "actions": actions,
        "guidance": {
            "ocr": ("OCR runtime is ready (bundled in runtime/tesseract)." if bundled and tess else
                    (f"Tesseract found at {tess} - run setup to bundle it into runtime/tesseract." if tess else
                     "Install Tesseract OCR (Windows: winget install UB-Mannheim.TesseractOCR; macOS: brew install tesseract; "
                     "Linux: apt install tesseract-ocr), then run: python audit_platform.py local-ai setup")),
            "llm": ("Local model is installed and the service is reachable." if llm_ready else
                    (f"Ollama is installed but model {model} is not pulled - run: python audit_platform.py local-ai setup --install "
                     f"(or: ollama pull {model})" if exe and not installed else
                     ("Ollama is installed but the service is not answering - run: python audit_platform.py local-ai start-llm-service"
                      if exe else
                      "Install Ollama (https://ollama.com/download or winget install Ollama.Ollama), then run: "
                      "python audit_platform.py local-ai setup --install"))),
        },
    }


def _install_with_winget(package_id: str, label: str) -> dict[str, Any]:
    if os.name != "nt":
        return {"ok": False, "detail": f"{label}: automatic install is only supported on Windows with winget; install it manually."}
    winget = shutil.which("winget")
    if not winget:
        return {"ok": False, "detail": f"{label}: winget is not available; install it manually."}
    cmd = [winget, "install", "--id", package_id, "-e", "--silent", "--accept-package-agreements",
           "--accept-source-agreements", "--disable-interactivity"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=900,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        ok = proc.returncode == 0
        lines = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip().splitlines()
        tail = lines[-1][:160] if lines else ""
        return {"ok": ok, "detail": f"{label}: " + ("installed with winget." if ok else f"winget did not install it ({tail}).")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": f"{label}: winget install failed ({str(exc)[:160]})."}


def _pull_ollama_model(exe: str, model: str) -> dict[str, Any]:
    try:
        proc = subprocess.run([exe, "pull", model], capture_output=True, text=True, errors="replace", timeout=1800,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        ok = proc.returncode == 0
        tail = ((proc.stderr or proc.stdout or "").strip())[-160:]
        return {"ok": ok, "detail": f"Ollama model {model}: " + ("pulled." if ok else f"pull failed ({tail}).")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": f"Ollama model {model}: pull failed ({str(exc)[:160]})."}


def setup_local_ai(install: bool = False, model: str | None = None) -> dict[str, Any]:
    """Guided first-run setup for the optional local AI adapters.

    Default (no install): detect what exists, bundle Tesseract if a system copy is found, start/reuse the
    loopback Ollama service, and enable the adapters that are ready. With install=True (Windows + winget)
    it also installs missing Tesseract / Ollama and pulls the configured model (large download).
    """
    cfg = load_config()
    model = str(model or cfg.get("model") or DEFAULT_MODEL)
    steps: list[dict[str, Any]] = []

    def step(name: str, ok: bool, detail: str) -> None:
        steps.append({"step": name, "ok": bool(ok), "detail": str(detail)})

    plan = setup_plan(model)
    if install and not plan["ocr"]["system_available"] and not plan["ocr"]["bundled"]:
        res = _install_with_winget("UB-Mannheim.TesseractOCR", "Tesseract OCR")
        step("install_ocr", res["ok"], res["detail"])
        plan = setup_plan(model)
    sys_tess = _system_tesseract_path()
    if plan["ocr"]["bundled"]:
        step("bundle_ocr", True, "OCR runtime already bundled in runtime/tesseract.")
    elif sys_tess:
        res = bundle_ocr(sys_tess)
        step("bundle_ocr", bool(res.get("ok")), res.get("detail", ""))
    else:
        step("bundle_ocr", False, "No Tesseract installation found to bundle. Install Tesseract OCR (or run with --install on Windows).")

    exe = ollama_path()
    if install and not exe:
        res = _install_with_winget("Ollama.Ollama", "Ollama")
        step("install_ollama", res["ok"], res["detail"])
        exe = ollama_path()
    if exe:
        if not _ollama_reachable(1.0):
            started = _spawn_ollama(exe, wait_seconds=25.0)
            step("start_llm_service", bool(started.get("reachable")), started.get("detail", ""))
        else:
            step("start_llm_service", True, "Local LLM service already running (reused).")
        _reach, models = _ollama_models()
        if not _model_installed(model, models):
            if install:
                res = _pull_ollama_model(exe, model)
                step("pull_model", res["ok"], res["detail"])
            else:
                step("pull_model", False, f"Model {model} is not installed - run: python audit_platform.py local-ai setup --install (or: ollama pull {model})")
        else:
            step("pull_model", True, f"Model {model} is installed.")
    else:
        step("install_ollama", False, "Ollama not found - run with --install on Windows (winget) or install from https://ollama.com/download.")

    after = setup_plan(model)
    save_config(ocr=bool(after["ocr"]["ready"]), llm=bool(after["llm"]["ready"]), model=model)
    after = setup_plan(model)
    step("enable_adapters", bool(after["ocr"]["ready"] or after["llm"]["ready"]),
         f"OCR enabled={after['ocr']['enabled']} ready={after['ocr']['ready']}; LLM enabled={after['llm']['enabled']} ready={after['llm']['ready']}.")
    return {**after, "steps": steps, "install": bool(install),
            "detail": ("Local AI setup complete: OCR and local LLM are ready." if after["ready"]
                       else "Local AI setup finished with missing pieces - see steps and guidance.")}
