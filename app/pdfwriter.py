# SPDX-License-Identifier: BUSL-1.1
# Copyright (c) 2027 Malwin T'ng Ming Wei
"""Minimal dependency-free PDF writer for draft reports and review packs."""
from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Iterable

PAGE_W = 595.0
PAGE_H = 842.0
MARGIN_L = 50.0
TOP_Y = 792.0
BOTTOM_Y = 50.0

# block type -> (font, size, line_height, space_before, indent, prefix)
BLOCK_STYLES: dict[str, tuple[int, float, float, float, float, str]] = {
    "title": (2, 16.0, 21.0, 0.0, 0.0, ""),
    "subtitle": (1, 10.0, 14.0, 2.0, 0.0, ""),
    "h1": (2, 12.5, 17.0, 12.0, 0.0, ""),
    "h2": (2, 10.5, 14.0, 8.0, 0.0, ""),
    "p": (1, 9.3, 12.4, 2.0, 0.0, ""),
    "bullet": (1, 9.3, 12.4, 1.5, 0.0, "- "),
    "small": (1, 7.8, 10.5, 1.0, 0.0, ""),
}


def _safe(text: object) -> str:
    value = "" if text is None else str(text)
    value = value.encode("latin-1", "replace").decode("latin-1")
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap(text: object, size: float, indent: float = 0.0) -> list[str]:
    value = "" if text is None else str(text)
    usable = PAGE_W - 2 * MARGIN_L - indent
    width = max(20, int(usable / (size * 0.5)))
    lines: list[str] = []
    for paragraph in value.split("\n"):
        wrapped = textwrap.wrap(paragraph, width=width, break_long_words=True, break_on_hyphens=False)
        lines.extend(wrapped or [""])
    return lines


def write_pdf(path: Path, blocks: Iterable[tuple[str, object]], footer: str = "") -> None:
    """Write a simple multi-page text PDF from (kind, text) blocks.

    Supported kinds: title, subtitle, h1, h2, p, bullet, small, spacer.
    """
    pages: list[list[tuple[int, float, float, float, str]]] = [[]]
    y = TOP_Y

    def new_page() -> None:
        nonlocal y
        pages.append([])
        y = TOP_Y

    for block in blocks:
        kind = block[0]
        text = block[1] if len(block) > 1 else ""
        if kind == "spacer":
            y -= float(text) if isinstance(text, (int, float)) else 6.0
            continue
        if kind not in BLOCK_STYLES:
            kind = "p"
        font, size, line_h, space_before, indent, prefix = BLOCK_STYLES[kind]
        y -= space_before
        lines = _wrap(text, size, indent)
        for i, line in enumerate(lines):
            if y - line_h < BOTTOM_Y:
                new_page()
            y -= line_h
            line_prefix = prefix if i == 0 else (" " * len(prefix))
            x = MARGIN_L + indent + (len(prefix) * 4.5 if i > 0 else 0.0)
            pages[-1].append((font, size, x, y, line_prefix + line))

    # Footers
    total = len(pages)
    for idx, lines in enumerate(pages, 1):
        foot = f"{footer}  |  Page {idx} of {total}" if footer else f"Page {idx} of {total}"
        lines.append((1, 7.5, MARGIN_L, 28.0, foot))

    def content_stream(lines: list[tuple[int, float, float, float, str]]) -> bytes:
        parts = []
        for font, size, x, yy, text in lines:
            parts.append(
                f"BT /TAF{font} {size:.2f} Tf 0.10 0.13 0.20 rg 1 0 0 1 {x:.1f} {yy:.1f} Tm ({_safe(text)}) Tj ET"
            )
        # footers/text colour reset is harmless; each line sets its own fill colour.
        return ("\n".join(parts) + "\n").encode("latin-1", "replace")

    # Objects: 1 catalog, 2 pages, 3 normal font, 4 bold font, then page/content pairs.
    page_ids = [5 + 2 * i for i in range(total)]
    content_ids = [6 + 2 * i for i in range(total)]
    objects: list[bytes] = [b""]  # 1-based object numbering

    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {total} >>".encode("latin-1"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    for idx, lines in enumerate(pages):
        stream = content_stream(lines)
        objects.append(
            (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W:.0f} {PAGE_H:.0f}] "
             f"/Resources << /Font << /TAF1 3 0 R /TAF2 4 0 R >> >> /Contents {content_ids[idx]} 0 R >>").encode("latin-1")
        )
        objects.append(b"<< /Length " + str(len(stream)).encode("latin-1") + b" >>\nstream\n" + stream + b"endstream")

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for num in range(1, len(objects)):
        offsets.append(len(out))
        out.extend(f"{num} 0 obj\n".encode("latin-1"))
        out.extend(objects[num])
        out.extend(b"\nendobj\n")
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects)}\n".encode("latin-1"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer\n<< /Size {len(objects)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(out))
