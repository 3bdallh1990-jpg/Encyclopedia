#!/usr/bin/env python3
"""
High-Precision Layout-Aware Re-Extraction of the 3 Usul al-Fiqh Terminology Books
=================================================================================
Processes the original scanned PDFs (Shamil, Sano, Nashaa) using OpenCV layout
analysis + smooth anti-aliased upscaling + Tesseract 5 (tessdata_best):

1. Top Running Header Removal:
   Detects full-width top horizontal rules (y < 18%) and crops strictly below them,
   eliminating running headers, page-number frames, and chapter decorative banners.
2. Footnote Zone Separation (Shamil & Nashaa):
   Detects the right-aligned horizontal footnote separator rule in the lower 65%
   of each page, splitting cleanly into BODY_CROP and FOOTNOTE_CROP.
   Handles 2-column side-by-side footnotes (e.g. Nashaa) via gap-based RTL splitting.
3. Superscript Footnote Anchor Detection:
   Uses TSV bounding boxes + orthographic superscript patterns on BODY_CROP to mark
   exact footnote anchor locations (`{{FN_MARK}}`) without losing prose.
4. Bilingual Arabic+English Mask-and-Merge (Sano):
   Detects left-aligned English term translations via `script/Arabic` TSV, masks
   their pixel bounding boxes out of the page image, OCRs the pure Arabic cleanly
   with `ara`, and re-attaches each verified English translation to its headword line.
5. Resumable JSONL Checkpointing:
   Writes structured per-page records to `sources/terms_texts/<book>_clean_pages.jsonl`
   and regenerates clean UTF-8 page-delimited text files in `sources/terms_texts/`.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pymupdf as fitz

REPO_ROOT = Path(__file__).resolve().parent.parent
TESSDATA_DIR = Path("/tmp/tessdata_best")
PDF_DIR = Path("/tmp/terms_pdfs")
OUT_DIR = REPO_ROOT / "sources" / "terms_texts"

BOOK_CONFIGS: dict[str, dict[str, Any]] = {
    "shamil": {
        "pdf": PDF_DIR / "shamil.pdf",
        "jsonl": OUT_DIR / "shamil_clean_pages.jsonl",
        "txt": OUT_DIR / "الشامل_في_حدود_ومصطلحات_أصول_الفقه.txt",
        "has_footnotes": True,
        "bilingual": False,
        "dpi": 280,
        "body_scale": 1.35,
        "fn_scale": 1.8,
        "has_opener_banner": False,
    },
    "sano": {
        "pdf": PDF_DIR / "sano.pdf",
        "jsonl": OUT_DIR / "sano_clean_pages.jsonl",
        "txt": OUT_DIR / "معجم_مصطلحات_أصول_الفقه.txt",
        "has_footnotes": False,
        "bilingual": True,
        "dpi": 300,
        "body_scale": 1.5,
        "fn_scale": 1.0,
        "has_opener_banner": False,
    },
    "nashaa": {
        "pdf": PDF_DIR / "nashaa.pdf",
        "jsonl": OUT_DIR / "nashaa_clean_pages.jsonl",
        "txt": OUT_DIR / "المصطلحات_الأصولية_نشأتها_وتسلسلها_التاريخي_1_2.txt",
        "has_footnotes": True,
        "bilingual": False,
        "dpi": 280,
        "body_scale": 1.35,
        "fn_scale": 1.8,
        "has_opener_banner": True,
    },
}

BIDI_CTRL_RE = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069\uFEFF]")
DIGIT_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
PERSIAN_CHAR_TRANS = str.maketrans({
    "ک": "ك",
    "ی": "ي",
    "ى": "ى",
    "ۀ": "ة",
    "ھ": "ه",
    "پ": "ب",
    "چ": "ج",
    "ژ": "ز",
    "گ": "ك",
})

# Per-process PyMuPDF document cache
_DOC_CACHE: dict[str, fitz.Document] = {}


def _get_doc(pdf_path: str) -> fitz.Document:
    doc = _DOC_CACHE.get(pdf_path)
    if doc is None:
        doc = fitz.open(pdf_path)
        _DOC_CACHE[pdf_path] = doc
    return doc


def despeckle(gray: np.ndarray, max_area: int = 5) -> np.ndarray:
    """Remove isolated tiny dust specks without harming Arabic dots or diacritics."""
    _, bw = cv2.threshold(gray, 205, 255, cv2.THRESH_BINARY_INV)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    out = gray.copy()
    for i in range(1, n):
        if (
            stats[i, cv2.CC_STAT_AREA] <= max_area
            and stats[i, cv2.CC_STAT_WIDTH] <= 4
            and stats[i, cv2.CC_STAT_HEIGHT] <= 4
        ):
            out[labels == i] = 255
    return out


def smooth_prep(gray: np.ndarray, scale: float = 1.35, pad: int = 36) -> np.ndarray:
    """Despeckle, smooth-upscale (anti-aliasing 1-bit scans), blur lightly, and pad."""
    clean = despeckle(gray)
    if abs(scale - 1.0) > 0.01:
        clean = cv2.resize(clean, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    clean = cv2.GaussianBlur(clean, (3, 3), 0)
    if pad > 0:
        clean = cv2.copyMakeBorder(clean, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
    return clean


def detect_horizontal_rules(gray: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Return sorted list of (x, y, rw, rh) horizontal line segments."""
    h, w = gray.shape
    _, bw = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)
    kern_len = max(36, int(w * 0.13))
    hk = cv2.getStructuringElement(cv2.MORPH_RECT, (kern_len, 1))
    horiz = cv2.morphologyEx(bw, cv2.MORPH_OPEN, hk)
    cnts, _ = cv2.findContours(horiz, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    rules: list[tuple[int, int, int, int]] = []
    for c in cnts:
        x, y, rw, rh = cv2.boundingRect(c)
        if rh <= max(18, int(h * 0.016)) and rw >= int(w * 0.13):
            rules.append((x, y, rw, rh))
    rules.sort(key=lambda r: r[1])
    return rules


def mask_nashaa_opener_banner(body_gray: np.ndarray) -> np.ndarray:
    """
    On Nashaa Mabhath opener pages, a decorative floral graphic spans the top ~14%
    of the body crop (two symmetric corner motifs + horizontal lines). Mask it out
    only when large dense non-text graphic blobs exist near the very top.
    """
    h, w = body_gray.shape
    top_band_h = min(h, int(h * 0.18))
    if top_band_h < 60:
        return body_gray
    sub = body_gray[:top_band_h, :]
    _, bw = cv2.threshold(sub, 190, 255, cv2.THRESH_BINARY_INV)
    # Dilate slightly to group the decorative floral banner
    dil = cv2.dilate(bw, np.ones((7, 7), np.uint8), iterations=1)
    cnts, _ = cv2.findContours(dil, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = body_gray.copy()
    masked_any = False
    for c in cnts:
        x, y, cw, ch = cv2.boundingRect(c)
        # Decorative floral motifs are tall (> 4.5% of page height) or very wide (> 40% w and > 3% h)
        if (ch > h * 0.042 and cw > w * 0.08) or (cw > w * 0.45 and ch > h * 0.03):
            # Don't mask centered chapter title text (which is usually below y > 55% of top band and smaller height)
            if y < top_band_h * 0.55 and ch > 75:
                out[max(0, y - 4):min(h, y + ch + 4), max(0, x - 4):min(w, x + cw + 4)] = 255
                masked_any = True
    # Also mask horizontal rule lines inside top 12% of body (part of decorative opener)
    if masked_any:
        hk = cv2.getStructuringElement(cv2.MORPH_RECT, (max(40, int(w * 0.12)), 1))
        hlines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, hk)
        out[:top_band_h, :][hlines > 0] = 255
    return out


def run_tesseract_tsv(gray: np.ndarray, lang: str, psm: str = "3") -> list[dict[str, Any]]:
    ok, buf = cv2.imencode(".png", gray)
    if not ok:
        return []
    cmd = [
        "tesseract", "stdin", "stdout",
        "--tessdata-dir", str(TESSDATA_DIR),
        "-l", lang, "--oem", "1", "--psm", psm, "tsv",
    ]
    env = os.environ.copy()
    env["OMP_THREAD_LIMIT"] = "1"
    proc = subprocess.run(cmd, input=buf.tobytes(), capture_output=True, env=env, check=False)
    if proc.returncode != 0:
        return []
    rows: list[dict[str, Any]] = []
    for ln in proc.stdout.decode("utf-8", errors="replace").splitlines()[1:]:
        parts = ln.split("\t")
        if len(parts) >= 12 and parts[11].strip():
            try:
                rows.append({
                    "block": int(parts[2]),
                    "par": int(parts[3]),
                    "line": int(parts[4]),
                    "x": int(parts[6]),
                    "y": int(parts[7]),
                    "w": int(parts[8]),
                    "h": int(parts[9]),
                    "conf": float(parts[10]),
                    "text": parts[11].strip(),
                })
            except ValueError:
                continue
    return rows


def run_tesseract_text(gray: np.ndarray, lang: str, psm: str = "6") -> str:
    ok, buf = cv2.imencode(".png", gray)
    if not ok:
        return ""
    cmd = [
        "tesseract", "stdin", "stdout",
        "--tessdata-dir", str(TESSDATA_DIR),
        "-l", lang, "--oem", "1", "--psm", psm,
    ]
    env = os.environ.copy()
    env["OMP_THREAD_LIMIT"] = "1"
    proc = subprocess.run(cmd, input=buf.tobytes(), capture_output=True, env=env, check=False)
    if proc.returncode != 0:
        return ""
    return proc.stdout.decode("utf-8", errors="replace").strip()


## Plain punctuation that must NEVER be mistaken for a superscript footnote marker
PLAIN_PUNCT_RE = re.compile(r"^[\-\–\—\:\.\،\؛\؟\!\«\»\(\)\[\]/\\]+$")
YEAR_PAREN_RE = re.compile(r"^\([0-9٠-٩۰-۹؟]{3,4}\)$")

# Standalone superscript footnote token patterns (elevated or garbled superscripts)
STRICT_STANDALONE_SUPER_RE = re.compile(
    r"^(?:"
    r"\([0-9٠-٩۰-۹؟©]{1,2}\)|"
    r"[”\"'“’]{2,4}[!\?\*]?|"
    r"[”\"'“’]+[!؟\*]+[”\"'“’]*|"
    r"[!؟\*]+[”\"'“’]+|"
    r"!\*|\*!|"
    r"[0-9٠-٩۰-۹]{1,2}[”\"'“’\*]+|"
    r"يو\([\"'0-9٠-٩]*|"
    r"[”\"'“’]\([0-9٠-٩۰-۹؟©]{1,2}\)?|"
    r"\([0-9٠-٩۰-۹؟©]{1,2}[”\"'“’]"
    r")[\.\،\؛\:\-]*$"
)

# Glued superscript garble attached to the end of an Arabic word or closing guillemet »
GLUED_SUPER_RE = re.compile(
    r"(?P<base>[\u0621-\u064A\u064B-\u065F\u0670»\)\]])"
    r"(?P<super>"
    r"[”\"'“’]{2,4}|"
    r"[”\"'“’]+[!؟\*]+[”\"'“’]*|"
    r"[!؟\*]+[”\"'“’]+|"
    r"\([0-9٠-٩۰-۹؟©]{1,2}\)|"
    r"[”\"'“’]\([0-9٠-٩۰-۹؟©]{1,2}\)?|"
    r"\([0-9٠-٩۰-۹؟©]{1,2}[”\"'“’]|"
    r"[”\"'“’][0-9٠-٩۰-۹]{1,2}[”\"'“’]|"
    r"!\*|\*!|"
    r"\"[0-9٠-٩؟©]|"
    r"”[!؟]"
    r")"
    r"(?P<trail>[\.\،\؛\:\-\s]*)$"
)


def clean_latin_ascii(s: str) -> str:
    """Normalize accidental Latin diacritics like honésty -> honesty and strip bidi marks."""
    s = BIDI_CTRL_RE.sub("", s)
    nfkd = unicodedata.normalize("NFKD", s)
    cleaned = "".join(c for c in nfkd if not unicodedata.combining(c))
    cleaned = re.sub(r"[^A-Za-z0-9\s,\-/'\(\)\.;:&]", "", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" .|")
    return cleaned


def reconstruct_body_tsv(rows: list[dict[str, Any]], detect_supers: bool = True) -> str:
    """
    Reconstruct paragraphs & lines from TSV rows while detecting genuine
    superscript footnote markers and normalizing them to `{{FN_MARK}}`.
    """
    if not rows:
        return ""

    lines_map: dict[tuple[int, int, int], list[dict[str, Any]]] = {}
    order_keys: list[tuple[int, int, int]] = []
    for r in rows:
        k = (r["block"], r["par"], r["line"])
        if k not in lines_map:
            lines_map[k] = []
            order_keys.append(k)
        lines_map[k].append(r)

    order_keys.sort(key=lambda k: min(t["y"] for t in lines_map[k]))

    out_lines: list[tuple[int, int, str]] = []
    for k in order_keys:
        toks = lines_map[k]
        ar_toks = [t for t in toks if re.search(r"[\u0621-\u064A]{2,}", t["text"])]
        if ar_toks:
            med_h = float(np.median([t["h"] for t in ar_toks]))
            med_bot = float(np.median([t["y"] + t["h"] for t in ar_toks]))
        else:
            med_h = float(np.median([t["h"] for t in toks]))
            med_bot = float(np.median([t["y"] + t["h"] for t in toks]))

        out_toks: list[str] = []
        for idx, t in enumerate(toks):
            txt = BIDI_CTRL_RE.sub("", t["text"]).strip()
            if not txt:
                continue
            if detect_supers:
                # Never treat plain punctuation (- : . ، ؛ « ») or 3-4 digit years (476) as footnote markers!
                if PLAIN_PUNCT_RE.fullmatch(txt) or YEAR_PAREN_RE.fullmatch(txt):
                    out_toks.append(txt)
                    continue

                tok_bot = t["y"] + t["h"]
                is_strictly_elevated = (
                    med_h >= 20
                    and tok_bot < med_bot - 0.28 * med_h
                    and t["h"] < med_h * 0.78
                    and len(txt) <= 6
                    and not re.search(r"[\u0621-\u064A]{2,}", txt)
                    and not re.fullmatch(r"[\d٠-٩۰-۹]{3,4}", txt)
                )

                # Case 1: standalone superscript token (must not be first token on line, which could be list item "1-")
                if idx > 0 and (
                    STRICT_STANDALONE_SUPER_RE.match(txt)
                    or (is_strictly_elevated and re.search(r"[0-9٠-٩۰-۹”\"'“’\*\(\)؟©!]", txt))
                ):
                    trail_m = re.search(r"([\.\،\؛\:]+)$", txt)
                    trail = trail_m.group(1) if trail_m else ""
                    if out_toks and not out_toks[-1].endswith("{{FN_MARK}}"):
                        out_toks[-1] = out_toks[-1] + "{{FN_MARK}}" + trail
                    else:
                        out_toks.append("{{FN_MARK}}" + trail)
                    continue

                # Case 2: glued superscript at tail of an Arabic word or closing »
                m_glued = GLUED_SUPER_RE.search(txt)
                if m_glued:
                    sup = m_glued.group("super")
                    if not re.fullmatch(r"\([0-9٠-٩۰-۹]{3,4}\)", sup):
                        txt = txt[:m_glued.start()] + m_glued.group("base") + "{{FN_MARK}}" + m_glued.group("trail")
                # Also handle closing » immediately followed by stray digit 1-9 (e.g. المفترس»9.)
                elif re.search(r"»[0-9٠-٩۰-۹]{1,2}[\.\،\؛]?$", txt):
                    txt = re.sub(r"»([0-9٠-٩۰-۹]{1,2})([\.\،\؛]?)$", r"»{{FN_MARK}}\2", txt)

            out_toks.append(txt)

        line_str = " ".join(out_toks).strip()
        if line_str:
            out_lines.append((k[0], k[1], line_str))

    paras: list[str] = []
    cur_par: list[str] = []
    prev_bp: tuple[int, int] | None = None
    for blk, par, ln in out_lines:
        if prev_bp is not None and (blk, par) != prev_bp:
            if cur_par:
                paras.append("\n".join(cur_par))
                cur_par = []
        cur_par.append(ln)
        prev_bp = (blk, par)
    if cur_par:
        paras.append("\n".join(cur_par))

    return "\n\n".join(paras).strip()


def split_fn_2col_crops(gray: np.ndarray) -> list[np.ndarray]:
    """
    Split a cropped footnote zone into ordered horizontal line-bands; if any band
    has two side-by-side footnotes separated by a wide gap (>9% page width),
    emit the RIGHT column first and LEFT column second. Each band is emitted cleanly
    so Tesseract reads each footnote line in isolation without merging lines.
    """
    clean = despeckle(gray, max_area=6)
    _, bw = cv2.threshold(clean, 205, 255, cv2.THRESH_BINARY_INV)
    h, w = bw.shape
    row_ink = (bw > 0).sum(axis=1) >= 4
    bands: list[tuple[int, int]] = []
    in_b, y0 = False, 0
    for y, ok in enumerate(row_ink):
        if ok and not in_b:
            y0 = y
            in_b = True
        elif not ok and in_b:
            if y - y0 >= 8:
                bands.append((y0, y))
            in_b = False
    if in_b and h - y0 >= 8:
        bands.append((y0, h))

    # Merge only tiny diacritic/dot bands onto adjacent text lines (never merge two full lines!)
    merged: list[tuple[int, int]] = []
    for a, b in bands:
        if merged and (a - merged[-1][1] <= 8) and ((merged[-1][1] - merged[-1][0] < 22) or (b - a < 22)):
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))

    crops: list[np.ndarray] = []
    for a, b in merged:
        sub = bw[a:b, :]
        col_ink = (sub > 0).sum(axis=0) >= 2
        xs = np.where(col_ink)[0]
        if len(xs) == 0:
            continue
        lx, rx = int(xs[0]), int(xs[-1])
        best_gap = None
        gs = None
        for x in range(lx, rx + 1):
            if not col_ink[x]:
                if gs is None:
                    gs = x
            else:
                if gs is not None:
                    gw = x - gs
                    if gw > int(w * 0.09) and (gs - lx) > int(w * 0.08) and (rx - x) > int(w * 0.08):
                        if best_gap is None or gw > (best_gap[1] - best_gap[0]):
                            best_gap = (gs, x)
                    gs = None
        if best_gap:
            mid = (best_gap[0] + best_gap[1]) // 2
            crops.append(clean[max(0, a - 8):min(h, b + 8), mid:min(w, rx + 10)])
            crops.append(clean[max(0, a - 8):min(h, b + 8), max(0, lx - 10):mid])
        else:
            crops.append(clean[max(0, a - 8):min(h, b + 8), max(0, lx - 10):min(w, rx + 10)])
    return crops


def normalize_footnote_text(raw: str) -> str:
    """Clean OCR artifacts in footnote text while keeping exact references."""
    s = BIDI_CTRL_RE.sub("", raw)
    s = s.translate(PERSIAN_CHAR_TRANS)

    # In Arabic-Indic books, the digit 5 (٥) is a circle and script/Arabic occasionally reads it as Latin '0'
    # next to Arabic-Indic/Persian digits (whereas real Arabic-Indic zero is a dot ٠).
    s = re.sub(r"0(?=[٠-٩۰-۹])", "5", s)
    s = re.sub(r"(?<=[٠-٩۰-۹])0", "5", s)

    # Fix reversed Persian/Arabic-Indic digit runs immediately glued to ص (e.g., ص۲٥۳ -> ص 352)
    def _fix_sad_digits(m: re.Match[str]) -> str:
        raw_d = m.group(1)
        has_persian = any("\u06F0" <= ch <= "\u06F9" for ch in raw_d)
        asc = raw_d.translate(DIGIT_TRANS)
        if has_persian and len(asc) >= 2:
            asc = asc[::-1]
        return f"ص {asc}"

    s = re.sub(r"ص([٠-٩۰-۹]{2,4})", _fix_sad_digits, s)
    s = s.translate(DIGIT_TRANS)
    # Remove accidental doubled digit right after ص like (ص 99) when single digit was followed by duplicate
    # Wait: keep real 2-digit pages like 99, only fix flipped parens and visual-order tokens!
    # Handle lines where script/Arabic flipped the entire line: `.)148/1( المحلي ... )4(`
    m_flip = re.match(r"^\.\s*\)\s*([0-9\-/]+)\s*\(\s*(.+?)\s*\)\s*(\d{0,2})\s*\($", s.strip())
    if m_flip:
        ref, mid, num = m_flip.group(1), m_flip.group(2).strip(), m_flip.group(3)
        s = f"({num}) {mid} ({ref})."
    # Also handle `.)21/1( المعتمد )1(` without leading dot or with trailing `(1)`
    m_flip2 = re.match(r"^[\.\s]*\)\s*([0-9\-/]+)\s*\(\s*(.+?)\s*[\(\)]\s*(\d{1,2})\s*[\(\)]$", s.strip())
    if m_flip2:
        ref, mid, num = m_flip2.group(1), m_flip2.group(2).strip(), m_flip2.group(3)
        s = f"({num}) {mid} ({ref})."

    # Fix reversed parens around numbers: )1( -> (1), (1/ .)01 -> (1/10).
    s = re.sub(r"\)\s*(\d{1,2})\s*\(", r"(\1)", s)
    s = re.sub(r"\(\s*(\d{1,2})\s*/\s*\.\)\s*(\d{1,4}(?:-\d{1,4})?)", lambda m: f"({m.group(1)}/{m.group(2)[::-1] if m.group(2).startswith('0') else m.group(2)}).", s)
    s = re.sub(r"\.\s*\)\s*(\d{1,4})\s*/\s*(\d{1,2})\s*\(", r"(\2/\1).", s)
    s = re.sub(r"\)\s*(\d{1,4})\s*/\s*(\d{1,2})\s*\(", r"(\2/\1)", s)
    s = re.sub(r"\(\s*ص\s*\.\)\s*(\d{1,4})", r"(ص \1).", s)
    s = re.sub(r"\(\s*ص\s*\(\s*(\d{1,4})", r"(ص \1).", s)

    # Fix (page/vol) -> (vol/page) when vol <= 20 and page > vol
    def _norm_vol_page(m: re.Match[str]) -> str:
        a, b = m.group(1), m.group(2)
        ai, bi = int(a), int(b)
        if bi <= 20 and ai > bi:
            return f"({b}/{a})"
        return f"({a}/{b})"

    s = re.sub(r"\((\d{1,4})\s*/\s*(\d{1,4})\)", _norm_vol_page, s)
    # Fix (ص 9) spacing
    s = re.sub(r"\(ص(\d+)\)", r"(ص \1)", s)
    # Fix trailing Arabic comma misread as ء or »
    s = re.sub(r"(?:ها|نا|ما|ذا)ء(?=\s|$)", lambda m: m.group(0)[:-1] + "،", s)
    s = re.sub(r"([\u0621-\u064A]{2,})ء(?=\s|$)", lambda m: m.group(1) + "،" if not m.group(1).endswith(("ا", "ي", "و", "ى")) else m.group(0), s)
    if "«" not in s:
        s = s.replace("»", "،")
    s = re.sub(r"\s*[\|_~]+\s*", " ", s)
    s = re.sub(r"\s+([،؛\.\:])", r"\1", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def parse_footnote_entries(crops: list[np.ndarray], fn_scale: float = 1.8) -> list[dict[str, Any]]:
    """OCR each ordered footnote line-crop and parse into sequential [{num, text}]."""
    raw_lines: list[str] = []
    for c in crops:
        if c.shape[0] < 8 or c.shape[1] < 15:
            continue
        prepped = smooth_prep(c, scale=fn_scale, pad=35)
        txt = run_tesseract_text(prepped, lang="Arabic", psm="6")
        for ln in txt.splitlines():
            ln_clean = normalize_footnote_text(ln)
            if ln_clean and len(re.findall(r"[\u0621-\u064A0-9]", ln_clean)) >= 2:
                raw_lines.append(ln_clean)

    expanded_lines: list[str] = []
    for ln in raw_lines:
        parts = re.split(r"(?<=[\.\؛])\s+(?=\(\s*(?:\d{1,2}|[؟©])?\s*\)\s+[\u0621-\u064A])", ln)
        for p in parts:
            p = p.strip()
            if p:
                expanded_lines.append(p)

    fn_start_re = re.compile(r"^(?:\(\s*(\d{1,2}|[؟©ه]?)\s*\)|(\d{1,2})\s*[\-\)])\s*(.+)$")
    items: list[dict[str, Any]] = []
    for ln in expanded_lines:
        m = fn_start_re.match(ln)
        if m:
            raw_num = (m.group(1) or m.group(2) or "").strip()
            body = m.group(3).strip()
            if not body or len(re.findall(r"[\u0621-\u064A]", body)) < 2:
                continue
            num = int(raw_num) if raw_num.isdigit() else (len(items) + 1)
            if num <= 0 or num > 25 or (items and num < items[-1]["num"]):
                num = len(items) + 1
            items.append({"num": num, "text": body})
        else:
            if items:
                items[-1]["text"] = (items[-1]["text"] + " " + ln).strip()
            else:
                if len(re.findall(r"[\u0621-\u064A]", ln)) >= 3:
                    items.append({"num": 1, "text": ln})

    for i, it in enumerate(items, 1):
        it["num"] = i
        it["text"] = re.sub(r"^\s*[\-\.\،\؛\:\|]+\s*", "", it["text"]).strip()
    return items


def process_sano_page(arr: np.ndarray, scale: float) -> dict[str, Any]:
    """Bilingual mask-and-merge OCR for Sano (pure Arabic + verified English)."""
    h, w = arr.shape
    rules = detect_horizontal_rules(arr)
    top_y = int(h * 0.06)
    for x, y, rw, rh in rules:
        if y < h * 0.16 and rw > w * 0.45:
            top_y = max(top_y, y + rh + 12)
    body = arr[top_y:, :]
    bh, bw_w = body.shape

    # Check if blank page
    if (body < 200).sum() < 120:
        return {"body": "", "footnotes": [], "eng_headings": []}

    # Pass 1: Detect English spans on left side via script/Arabic TSV
    ar_eng_rows = run_tesseract_tsv(body, lang="Arabic", psm="3")
    # First collect clear multi-letter English tokens on left 68%
    eng_core = [
        r for r in ar_eng_rows
        if re.search(r"[A-Za-z]{2,}", r["text"])
        and not re.search(r"[\u0600-\u06FF]", r["text"])
        and r["x"] < bw_w * 0.68
    ]
    # Also include short connector words ("a", "I", "of", "in", "by", "to", "or", "on", "an")
    # that sit on the SAME y-line and near core English tokens!
    core_ys = [r["y"] + r["h"] / 2 for r in eng_core]
    eng_tokens = list(eng_core)
    seen_ids = {id(r) for r in eng_core}
    for r in ar_eng_rows:
        if id(r) in seen_ids:
            continue
        txt_clean = BIDI_CTRL_RE.sub("", r["text"]).strip()
        if re.fullmatch(r"[A-Za-z][A-Za-z,\-\.;:'/\(\)]*", txt_clean) and r["x"] < bw_w * 0.68:
            yc = r["y"] + r["h"] / 2
            if any(abs(yc - cy) < 24 for cy in core_ys):
                eng_tokens.append(r)

    eng_lines: list[dict[str, Any]] = []
    for r in sorted(eng_tokens, key=lambda d: (d["y"], d["x"])):
        yc = r["y"] + r["h"] / 2
        if eng_lines and abs(yc - eng_lines[-1]["yc"]) < 28:
            eng_lines[-1]["tokens"].append(r)
        else:
            eng_lines.append({"yc": yc, "tokens": [r]})

    masked = body.copy()
    eng_headings: list[dict[str, Any]] = []
    for el in eng_lines:
        el["tokens"].sort(key=lambda d: d["x"])
        eng_str = clean_latin_ascii(" ".join(t["text"] for t in el["tokens"]))
        if len(eng_str) >= 3 and re.search(r"[A-Za-z]{3,}", eng_str):
            x1 = max(0, min(t["x"] for t in el["tokens"]) - 12)
            y1 = max(0, min(t["y"] for t in el["tokens"]) - 10)
            x2 = min(bw_w, max(t["x"] + t["w"] for t in el["tokens"]) + 12)
            y2 = min(bh, max(t["y"] + t["h"] for t in el["tokens"]) + 10)
            masked[y1:y2, x1:x2] = 255
            eng_headings.append({"yc": el["yc"], "text": eng_str, "used": False})

    # Pass 2: Smooth-upscale the pure-Arabic masked image and OCR with ara TSV!
    pad = 36
    prepped = smooth_prep(masked, scale=scale, pad=pad)
    ar_rows = run_tesseract_tsv(prepped, lang="ara", psm="3")

    # Reconstruct Arabic lines and attach matching English heading cleanly!
    lines_map: dict[tuple[int, int, int], list[dict[str, Any]]] = {}
    order_keys: list[tuple[int, int, int]] = []
    for r in ar_rows:
        k = (r["block"], r["par"], r["line"])
        if k not in lines_map:
            lines_map[k] = []
            order_keys.append(k)
        lines_map[k].append(r)
    order_keys.sort(key=lambda k: min(t["y"] for t in lines_map[k]))

    out_lines: list[tuple[int, int, str]] = []
    for k in order_keys:
        toks = lines_map[k]
        # Convert prepped y back to original body y
        y_mid_orig = (sum(t["y"] + t["h"] / 2 for t in toks) / len(toks) - pad) / scale
        ar_text = " ".join(BIDI_CTRL_RE.sub("", t["text"]).strip() for t in toks).strip()
        if not ar_text:
            continue
        # Drop tiny 1-2 char stray margin noise lines
        if len(re.findall(r"[\u0621-\u064A]", ar_text)) < 2 and not re.search(r"[\u0621-\u064A]", ar_text):
            continue
        # Attach matching English translation if Arabic line has >= 2 Arabic letters
        matched_eng = ""
        if len(re.findall(r"[\u0621-\u064A]", ar_text)) >= 2:
            for eh in eng_headings:
                if not eh["used"] and abs(eh["yc"] - y_mid_orig) < 32:
                    matched_eng = eh["text"]
                    eh["used"] = True
                    break
        if matched_eng:
            ar_text = f"{ar_text}  «EN:{matched_eng}»"
        out_lines.append((k[0], k[1], ar_text))

    paras: list[str] = []
    cur: list[str] = []
    prev_bp: tuple[int, int] | None = None
    for blk, par, ln in out_lines:
        if prev_bp is not None and (blk, par) != prev_bp:
            if cur:
                paras.append("\n".join(cur))
                cur = []
        cur.append(ln)
        prev_bp = (blk, par)
    if cur:
        paras.append("\n".join(cur))

    return {
        "body": "\n\n".join(paras).strip(),
        "footnotes": [],
        "eng_headings": [e["text"] for e in eng_headings],
    }


def process_single_page(args: tuple[str, int]) -> dict[str, Any]:
    book_key, page_num = args
    cfg = BOOK_CONFIGS[book_key]
    doc = _get_doc(str(cfg["pdf"]))
    page = doc[page_num - 1]
    pix = page.get_pixmap(dpi=cfg["dpi"], colorspace=fitz.csGRAY)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width).copy()
    h, w = arr.shape

    if cfg["bilingual"]:
        res = process_sano_page(arr, scale=cfg["body_scale"])
        return {"page": page_num, **res}

    # Shamil & Nashaa: detect top header rule and footnote separator rule
    rules = detect_horizontal_rules(arr)
    top_y = int(h * 0.05)
    for x, y, rw, rh in rules:
        if y < h * 0.18 and rw > w * 0.42:
            top_y = max(top_y, y + rh + 10)

    fn_y: int | None = None
    if cfg["has_footnotes"]:
        for x, y, rw, rh in rules:
            if (
                h * 0.32 < y < h * 0.95
                and (x + rw) > w * 0.66
                and w * 0.13 <= rw <= w * 0.58
            ):
                fn_y = y
                break

    body_crop = arr[top_y:(fn_y - 6 if fn_y else h), :]
    if cfg["has_opener_banner"]:
        body_crop = mask_nashaa_opener_banner(body_crop)

    if (body_crop < 200).sum() < 100:
        return {"page": page_num, "body": "", "footnotes": []}

    body_prepped = smooth_prep(body_crop, scale=cfg["body_scale"], pad=36)
    body_rows = run_tesseract_tsv(body_prepped, lang="ara", psm="3")
    body_text = reconstruct_body_tsv(body_rows, detect_supers=cfg["has_footnotes"])

    footnotes: list[dict[str, Any]] = []
    if fn_y is not None:
        fn_crop = arr[fn_y + 8:, :]
        if (fn_crop < 200).sum() >= 60:
            crops = split_fn_2col_crops(fn_crop)
            footnotes = parse_footnote_entries(crops, fn_scale=cfg["fn_scale"])

    return {
        "page": page_num,
        "body": body_text,
        "footnotes": footnotes,
        "has_fn_rule": fn_y is not None,
    }


def parse_all_ranges(pages_str: str) -> list[tuple[int, int]]:
    s = str(pages_str or "").translate(DIGIT_TRANS)
    s = re.sub(r"ج\s*\d+\s*[،,؛;]?\s*", "", s)
    out: list[tuple[int, int]] = []
    for part in re.split(r"[؛،,]+|\s+و\s*", s):
        nums = [int(x) for x in re.findall(r"\d+", part)]
        if not nums:
            continue
        if len(nums) == 1:
            out.append((nums[0], nums[0]))
        else:
            lo, hi = min(nums[0], nums[1]), max(nums[0], nums[1])
            if hi - lo > 60:
                out.append((nums[0], nums[0]))
                out.append((nums[1], nums[1]))
            else:
                out.append((lo, hi))
    return out


def collect_target_pages(book_key: str, buffer: int = 0, all_pages: bool = False) -> list[int]:
    cfg = BOOK_CONFIGS[book_key]
    doc = fitz.open(str(cfg["pdf"]))
    total_pages = len(doc)
    doc.close()

    if all_pages:
        return list(range(1, total_pages + 1))

    src_path = REPO_ROOT / "data" / "terms_sources.js"
    raw = src_path.read_text(encoding="utf-8")
    src = json.loads(raw.split("window.TERMS_SOURCES_DATA = ", 1)[1].rstrip(";\n"))

    pages: set[int] = set()
    for _, row in src["terms"].items():
        e = row.get(book_key)
        if not isinstance(e, dict):
            continue
        for lo, hi in parse_all_ranges(str(e.get("pages", ""))):
            for p in range(max(1, lo - buffer), min(total_pages, hi + buffer) + 1):
                pages.add(p)
    return sorted(pages)


def merge_into_txt(book_key: str, records: dict[int, dict[str, Any]]) -> None:
    """Update the clean UTF-8 page-delimited txt file in sources/terms_texts/ with re-extracted pages."""
    cfg = BOOK_CONFIGS[book_key]
    txt_path: Path = cfg["txt"]
    existing_pages: dict[int, str] = {}
    if txt_path.exists():
        raw = txt_path.read_text(encoding="utf-8")
        for m in re.finditer(r"=== صفحة (\d+) ===\n(.*?)(?=\n=== صفحة \d+ ===|\Z)", raw, flags=re.S):
            existing_pages[int(m.group(1))] = m.group(2).strip()

    for pg, rec in records.items():
        body = rec.get("body", "").strip()
        fns = rec.get("footnotes") or []
        if fns:
            fn_block = "\n".join(f"({f['num']}) {f['text']}" for f in fns)
            combined = f"{body}\n\n--- الحواشي ---\n{fn_block}".strip()
        else:
            combined = body
        existing_pages[pg] = combined

    out_chunks = [
        f"=== صفحة {pg} ===\n{existing_pages[pg]}\n"
        for pg in sorted(existing_pages)
    ]
    txt_path.write_text("\n".join(out_chunks), encoding="utf-8")


def run_book(book_key: str, target_pages: list[int], workers: int, resume: bool) -> None:
    cfg = BOOK_CONFIGS[book_key]
    jsonl_path: Path = cfg["jsonl"]
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)

    done: dict[int, dict[str, Any]] = {}
    if resume and jsonl_path.exists():
        for ln in jsonl_path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                try:
                    rec = json.loads(ln)
                    done[int(rec["page"])] = rec
                except Exception:
                    continue

    todo = [p for p in target_pages if p not in done]
    print(f"[{book_key}] Target pages: {len(target_pages)}, cached: {len(done)}, to OCR: {len(todo)}", flush=True)

    if todo:
        t0 = time.time()
        mode = "a" if (resume and jsonl_path.exists()) else "w"
        with jsonl_path.open(mode, encoding="utf-8") as fout:
            with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
                tasks = [(book_key, p) for p in todo]
                completed = 0
                for rec in ex.map(process_single_page, tasks, chunksize=2):
                    fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    fout.flush()
                    done[int(rec["page"])] = rec
                    completed += 1
                    if completed % 40 == 0 or completed == len(todo):
                        el = time.time() - t0
                        rate = completed / max(el, 0.1)
                        rem = (len(todo) - completed) / max(rate, 0.01)
                        print(
                            f"  [{book_key}] {completed}/{len(todo)} ({rate:.2f} pg/s, ETA {rem:.0f}s)",
                            flush=True,
                        )

    sorted_recs = [done[p] for p in sorted(done)]
    jsonl_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in sorted_recs) + "\n",
        encoding="utf-8",
    )
    merge_into_txt(book_key, done)
    fn_total = sum(len(r.get("footnotes") or []) for r in sorted_recs)
    print(f"[{book_key}] Saved {len(sorted_recs)} clean pages ({fn_total} separated footnotes) -> {jsonl_path.name}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--books", nargs="+", default=["shamil", "sano", "nashaa"], choices=["shamil", "sano", "nashaa"])
    parser.add_argument("--pages", type=str, default="", help="Optional comma-separated page numbers for testing")
    parser.add_argument("--buffer", type=int, default=0)
    parser.add_argument("--page-min", type=int, default=0)
    parser.add_argument("--page-max", type=int, default=99999)
    parser.add_argument("--all-pages", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--no-resume", action="store_true")
    args = parser.parse_args()

    for bk in args.books:
        if args.pages:
            pgs = sorted({int(x.strip()) for x in args.pages.split(",") if x.strip()})
        else:
            pgs = collect_target_pages(bk, buffer=args.buffer, all_pages=args.all_pages)
        pgs = [p for p in pgs if args.page_min <= p <= args.page_max]
        run_book(bk, pgs, workers=args.workers, resume=not args.no_resume)
    return 0


if __name__ == "__main__":
    sys.exit(main())
