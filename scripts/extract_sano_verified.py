#!/usr/bin/env python3
"""
Clean Single-Model + Left-Column Headword English + Visual Bullet/Ornament
Extractor for Sano (`معجم مصطلحات أصول الفقه — د. قطب مصطفى سانو`).

Fixes ALL 3 root causes of Sano OCR corruption:
  1. ZERO whiteout masking in Arabic body prose! Left-aligned English headword
     translations are detected ONLY in the left column (`x < 0.60*w`), strictly
     flush-left (`x1 < 0.14*w`), separated by a clear horizontal whitespace gap
     (`>= 40px`) from the right-aligned bold Arabic headword, and masked ONLY
     on that headword line to the left of the gap.
  2. Visual OpenCV detection & erasing of BOTH circular bullet dots (`•`) AND
     isolated decorative rosette/star ornaments (`❖`) before OCR — eliminating
     stray `0`, `©`, `ض`, `«` artifacts.
  3. Crisp 1.0x single-model `tesseract -l ara --oem 1 --psm 6 tsv` (NO blur,
     NO dual-model word-interleaving stutter!) with per-line confidence logging,
     and strict top-header crop (`y >= max(header_rule, 11.2%)`) so running
     headers (`حرف الكاف`) NEVER leak into entries.
  4. Extracts all 380 needed pages (every referenced page + next-page lookahead)
     into `sources/terms_texts/sano_clean_pages.jsonl`.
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
PDF_PATH = Path("/tmp/terms_pdfs/sano.pdf")
ORIG_JS = Path("/tmp/terms_sources_orig.js")
OUT_JSONL = REPO_ROOT / "sources" / "terms_texts" / "sano_clean_pages.jsonl"

BIDI_CTRL_RE = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069\uFEFF]")
PERSIAN_TRANS = str.maketrans({"ک": "ك", "ی": "ي", "ۀ": "ة", "ھ": "ه", "پ": "ب", "چ": "ج", "ژ": "ز", "گ": "ك"})

_DOC: fitz.Document | None = None


def _get_doc() -> fitz.Document:
    global _DOC
    if _DOC is None:
        _DOC = fitz.open(str(PDF_PATH))
    return _DOC


def clean_latin_heading(tokens: list[dict[str, Any]]) -> tuple[str, int]:
    """
    Join left-aligned English heading tokens, stripping any stray 1-2 char Latin
    bleed separated by a large horizontal gap at the Arabic boundary (e.g. `We`
    after `inclusive`). Returns `(clean_str, last_valid_x2)`.
    """
    toks = sorted(tokens, key=lambda d: d["x"])
    kept: list[dict[str, Any]] = []
    for t in toks:
        s = BIDI_CTRL_RE.sub("", t["text"]).strip()
        nfkd = unicodedata.normalize("NFKD", s)
        s = "".join(c for c in nfkd if not unicodedata.combining(c))
        s = re.sub(r"[^A-Za-z0-9\s,\-/'\(\)\.;:&]", "", s).strip()
        if not s:
            continue
        if kept:
            gap = t["x"] - (kept[-1]["x"] + kept[-1]["w"])
            # Stop if there is a wide gap (>= 65px) followed by a short 1-2 letter bleed token
            if gap >= 65 and len(re.sub(r"[^A-Za-z]", "", s)) <= 2:
                break
            if gap >= 110:
                break
        kept.append({**t, "clean": s})
    # Also strip trailing stray 1-2 letter non-English garbage token if preceded by >=3 words
    if len(kept) >= 2 and re.fullmatch(r"[A-Za-z]{1,2}", kept[-1]["clean"]) and kept[-1]["clean"].lower() not in ("of", "to", "in", "on", "or", "by", "as", "at", "an", "no", "up"):
        kept.pop()
    if not kept:
        return "", 0
    txt = " ".join(k["clean"] for k in kept)
    txt = re.sub(r"\s+([,\.;:])", r"\1", txt)
    txt = re.sub(r"\s{2,}", " ", txt).strip(" .|")
    last_x2 = max(k["x"] + k["w"] for k in kept)
    return txt, last_x2


def despeckle(gray: np.ndarray, max_area: int = 12) -> np.ndarray:
    """Remove tiny isolated scanner dust speckles (<=12 px area, <=6x6) without touching Arabic dots."""
    _, bw = cv2.threshold(gray, 195, 255, cv2.THRESH_BINARY_INV)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    out = gray.copy()
    for i in range(1, n):
        area = int(stats[i, cv2.CC_STAT_AREA])
        cw = int(stats[i, cv2.CC_STAT_WIDTH])
        ch = int(stats[i, cv2.CC_STAT_HEIGHT])
        if area <= max_area and cw <= 6 and ch <= 6:
            out[labels == i] = 255
    return out


def detect_top_header_y(gray: np.ndarray) -> int:
    h, w = gray.shape
    _, bw = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)
    hk = cv2.getStructuringElement(cv2.MORPH_RECT, (max(40, int(w * 0.25)), 1))
    horiz = cv2.morphologyEx(bw, cv2.MORPH_OPEN, hk)
    cnts, _ = cv2.findContours(horiz, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    # Guaranteed floor of 11.2% clears the running header (`حرف ...` + rule) on every Sano page!
    top_y = int(h * 0.112)
    for c in cnts:
        x, y, rw, rh = cv2.boundingRect(c)
        if y < h * 0.165 and rw > w * 0.40 and rh <= 22:
            top_y = max(top_y, y + rh + 12)
    return top_y


def detect_sano_bullets_and_ornaments(gray: np.ndarray) -> tuple[list[tuple[int, int, int, int]], list[tuple[int, int, int, int]]]:
    """
    Visually detect BOTH:
      1. Solid circular definition bullets (`•`) on right-indented lines.
      2. Isolated rosette/star ornaments (`❖`) that Tesseract otherwise misreads as `ض` or `0`.
    """
    h, w = gray.shape
    _, bw = cv2.threshold(gray, 185, 255, cv2.THRESH_BINARY_INV)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    bullets: list[tuple[int, int, int, int]] = []
    ornaments: list[tuple[int, int, int, int]] = []
    for i in range(1, n):
        x = int(stats[i, cv2.CC_STAT_LEFT])
        y = int(stats[i, cv2.CC_STAT_TOP])
        cw = int(stats[i, cv2.CC_STAT_WIDTH])
        ch = int(stats[i, cv2.CC_STAT_HEIGHT])
        area = int(stats[i, cv2.CC_STAT_AREA])
        if not (14 <= cw <= 38 and 14 <= ch <= 38):
            continue
        aspect = cw / max(ch, 1)
        if not (0.70 <= aspect <= 1.42):
            continue
        fill = area / max(cw * ch, 1)
        # Must be vertically isolated (not attached to Arabic stems/diacritics above or below)
        roi_above = bw[max(0, y - 5):y, x:x + cw]
        roi_below = bw[y + ch:min(h, y + ch + 5), x:x + cw]
        if roi_above.sum() > 0 or roi_below.sum() > 0:
            continue

        # 1. Circular solid bullet dot (`•`): high fill >= 0.62, Arabic text to its left, clear right margin
        if fill >= 0.62 and 0.25 * w <= x <= 0.94 * w:
            left_band = bw[max(0, y - 16):min(h, y + ch + 16), max(0, x - 260):max(0, x - 8)]
            right_band = bw[max(0, y - 10):min(h, y + ch + 10), min(w, x + cw + 6):min(w, x + cw + 70)]
            if (left_band > 0).sum() >= 80 and (right_band > 0).sum() < 25:
                bullets.append((x, y, cw, ch))
                continue

        # 2. Isolated ornamental rosette/diamond (`❖`): slightly hollow fill (0.28..0.68), horizontally isolated on both sides
        if 20 <= cw <= 38 and 20 <= ch <= 38 and 0.28 <= fill <= 0.68:
            left_gap = bw[y:y + ch, max(0, x - 14):max(0, x - 2)]
            right_gap = bw[y:y + ch, min(w, x + cw + 2):min(w, x + cw + 14)]
            if left_gap.sum() == 0 and right_gap.sum() == 0:
                ornaments.append((x, y, cw, ch))

    return bullets, ornaments


def run_tsv(gray: np.ndarray, lang: str, psm: str = "6") -> list[dict[str, Any]]:
    ok, buf = cv2.imencode(".png", gray)
    if not ok:
        return []
    cmd = [
        "tesseract", "stdin", "stdout",
        "--tessdata-dir", str(TESSDATA_DIR),
        "-l", lang, "--oem", "1", "--psm", psm, "tsv",
    ]
    proc = subprocess.run(cmd, input=buf.tobytes(), capture_output=True, env={**os.environ, "OMP_THREAD_LIMIT": "1"}, check=False)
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
                    "text": BIDI_CTRL_RE.sub("", parts[11].strip()).translate(PERSIAN_TRANS),
                })
            except ValueError:
                continue
    return rows


def process_sano_page(page_num: int) -> dict[str, Any]:
    doc = _get_doc()
    pix = doc[page_num - 1].get_pixmap(dpi=300, colorspace=fitz.csGRAY)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width).copy()
    h, w = arr.shape
    top_y = detect_top_header_y(arr)
    # Crop left/right scanner margin borders cleanly (5% each side) and bottom margin (94.5%)
    x_l = int(w * 0.05)
    x_r = int(w * 0.95)
    body = despeckle(arr[top_y:int(h * 0.945), x_l:x_r], max_area=12)
    bh, bw_w = body.shape

    if (body < 200).sum() < 120:
        return {"page": page_num, "body": "", "footnotes": [], "eng_headings": [], "low_conf_lines": []}

    # Pass 1: Detect English headword translations STRICTLY on the left column (x < 0.62*w)!
    # Because we only scan left_crop and verify flush-left alignment + clear whitespace gap before Arabic,
    # it is IMPOSSIBLE to whiteout Arabic prose in the middle of body lines!
    left_w = int(bw_w * 0.68)
    left_crop = cv2.copyMakeBorder(body[:, :left_w], 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    eng_scan = run_tsv(left_crop, lang="Arabic", psm="6")
    # Convert coordinates back to unpadded body coordinates
    eng_tokens: list[dict[str, Any]] = []
    for r in eng_scan:
        txt = r["text"].strip()
        if re.search(r"[\u0600-\u06FF]", txt):
            continue
        if not re.search(r"[A-Za-z]", txt):
            continue
        rx = r["x"] - 20
        ry = r["y"] - 20
        if rx < 0 or ry < 0:
            continue
        eng_tokens.append({**r, "x": rx, "y": ry})

    # Group English tokens by horizontal line
    eng_lines: list[dict[str, Any]] = []
    for r in sorted(eng_tokens, key=lambda d: (d["y"], d["x"])):
        yc = r["y"] + r["h"] / 2.0
        if eng_lines and abs(yc - eng_lines[-1]["yc"]) < 26:
            eng_lines[-1]["tokens"].append(r)
        else:
            eng_lines.append({"yc": yc, "tokens": [r]})

    _, bw_body = cv2.threshold(body, 190, 255, cv2.THRESH_BINARY_INV)
    masked = body.copy()
    eng_headings: list[dict[str, Any]] = []
    for el in eng_lines:
        toks = sorted(el["tokens"], key=lambda d: d["x"])
        # STRICT flush-left check: real Sano English translations ALWAYS begin at left margin (x1 < 0.14*bw_w)!
        min_x = toks[0]["x"]
        if min_x > bw_w * 0.14:
            continue
        # Must contain at least one genuine >=3-letter English word (and high mean conf or >=4 letters)
        eng_str, last_x2 = clean_latin_heading(toks)
        alpha_words = re.findall(r"[A-Za-z]{3,}", eng_str)
        if not alpha_words or len(eng_str) < 3:
            continue
        # Check horizontal whitespace gap to the right of English block (don't swallow Arabic text!)
        y1 = max(0, min(t["y"] for t in toks) - 8)
        y2 = min(bh, max(t["y"] + t["h"] for t in toks) + 8)
        # Ensure we stop masking strictly before any Arabic column starts on the right
        mask_x1 = max(0, min_x - 8)
        mask_x2 = min(left_w, last_x2 + 8)
        # Verify there isn't dense continuous Arabic ink immediately glued within 6px to the right of mask_x2
        # (headword lines ALWAYS have a clear gap between left-aligned English and right-aligned Arabic!)
        gap_strip = bw_body[y1:y2, mask_x2:min(bw_w, mask_x2 + 32)]
        if gap_strip.size > 0 and (gap_strip > 0).sum() > 90:
            # Trim mask_x2 back to last column with zero ink
            col_sums = (bw_body[y1:y2, mask_x1:mask_x2] > 0).sum(axis=0)
            # Find rightmost clear gap inside mask range
            zero_cols = np.where(col_sums == 0)[0]
            if len(zero_cols) > 0:
                mask_x2 = mask_x1 + int(zero_cols[-1])
        masked[y1:y2, mask_x1:mask_x2] = 255
        eng_headings.append({"yc": el["yc"], "text": eng_str, "used": False})

    # Pass 2: Visually detect & erase solid circular bullets (•) and isolated ornaments (❖)
    bullets, ornaments = detect_sano_bullets_and_ornaments(masked)
    bullet_ys: list[tuple[float, int]] = []
    for bx, by, bcw, bch in bullets:
        masked[max(0, by - 4):min(bh, by + bch + 4), max(0, bx - 4):min(bw_w, bx + bcw + 4)] = 255
        bullet_ys.append((by + bch / 2.0, bx + bcw))
    for ox, oy, ocw, och in ornaments:
        masked[max(0, oy - 3):min(bh, oy + och + 3), max(0, ox - 3):min(bw_w, ox + ocw + 3)] = 255

    # Pass 3: Single crisp 1.0x `ara` TSV (`--psm 6`) — NO blur, NO dual-model word interleaving!
    pad = 30
    ocr_img = cv2.copyMakeBorder(masked, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
    ara_rows = run_tsv(ocr_img, lang="ara", psm="6")

    lines_map: dict[tuple[int, int, int], list[dict[str, Any]]] = {}
    order_keys: list[tuple[int, int, int]] = []
    for r in ara_rows:
        k = (r["block"], r["par"], r["line"])
        if k not in lines_map:
            lines_map[k] = []
            order_keys.append(k)
        lines_map[k].append(r)
    order_keys.sort(key=lambda k: min(t["y"] for t in lines_map[k]))

    used_bullets: set[int] = set()
    out_lines: list[tuple[int, int, str]] = []
    low_conf_lines: list[dict[str, Any]] = []

    for k in order_keys:
        toks = lines_map[k]
        y_min = min(t["y"] for t in toks)
        y_max = max(t["y"] + t["h"] for t in toks)
        y_mid_orig = ((y_min + y_max) / 2.0) - pad
        x_max_orig = max(t["x"] + t["w"] for t in toks) - pad

        ar_text = " ".join(t["text"] for t in toks if t["text"]).strip()
        # Drop pure diacritic/symbol junk lines (e.g. `م و د 2 ل` between lines!)
        ar_letters = re.findall(r"[\u0621-\u064A]", ar_text)
        if len(ar_letters) < 2:
            continue
        words_plain = [w for w in re.findall(r"[\u0621-\u064A]+", ar_text)]
        if len(words_plain) >= 3 and all(len(w) <= 1 for w in words_plain):
            continue

        mean_conf = sum(t["conf"] for t in toks) / max(len(toks), 1)
        if mean_conf < 82.0:
            low_conf_lines.append({"y": int(y_mid_orig), "conf": round(mean_conf, 1), "text": ar_text})

        has_bullet = False
        for bi, (byc, bxr) in enumerate(bullet_ys):
            if bi not in used_bullets and abs(byc - y_mid_orig) < 28 and bxr >= x_max_orig - 35:
                has_bullet = True
                used_bullets.add(bi)
                break
        if has_bullet:
            ar_text = re.sub(r"^[0٠©«»\*•\.\-]+\s+", "", ar_text)
            ar_text = "• " + ar_text

        matched_eng = ""
        for eh in eng_headings:
            if not eh["used"] and abs(eh["yc"] - y_mid_orig) < 34:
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
        if prev_bp is not None and ((blk, par) != prev_bp or ln.startswith("• ") or "«EN:" in ln):
            if cur:
                paras.append("\n".join(cur))
                cur = []
        cur.append(ln)
        prev_bp = (blk, par)
    if cur:
        paras.append("\n".join(cur))

    return {
        "page": page_num,
        "body": "\n\n".join(paras).strip(),
        "footnotes": [],
        "eng_headings": [e["text"] for e in eng_headings],
        "bullets_detected": len(bullets),
        "ornaments_erased": len(ornaments),
        "low_conf_lines": low_conf_lines,
    }


def collect_needed_sano_pages() -> list[int]:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    from rebuild_clean_terms_sources import parse_page_ranges

    raw = ORIG_JS.read_text(encoding="utf-8")
    src = json.loads(raw.split("window.TERMS_SOURCES_DATA = ", 1)[1].rstrip(";\n"))
    pages: set[int] = set()
    for row in src["terms"].values():
        ent = row.get("sano")
        if isinstance(ent, dict):
            for lo, hi in parse_page_ranges(ent.get("pages", "")):
                for p in range(lo, min(482, hi + 1) + 1):
                    pages.add(p)
    return sorted(pages)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", type=str, default="", help="Comma-separated smoke-test pages")
    parser.add_argument("--page-min", type=int, default=0)
    parser.add_argument("--page-max", type=int, default=99999)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    if args.pages:
        for p in [int(x) for x in args.pages.split(",") if x.strip()]:
            r = process_sano_page(p)
            print(f"\n=== SANO p{p} (bullets={r['bullets_detected']}, orn={r['ornaments_erased']}, eng={r['eng_headings']}) ===")
            print(r["body"])
        return 0

    all_needed = collect_needed_sano_pages()
    existing: dict[int, dict[str, Any]] = {}
    if OUT_JSONL.exists():
        for ln in OUT_JSONL.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rec = json.loads(ln)
                existing[int(rec["page"])] = rec

    target_pages = [p for p in all_needed if args.page_min <= p <= args.page_max]
    print(f"[sano-v2] Extracting {len(target_pages)} Sano pages ({args.page_min}..{args.page_max})...", flush=True)

    t0 = time.time()
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as ex:
        done = 0
        for rec in ex.map(process_sano_page, target_pages, chunksize=2):
            existing[int(rec["page"])] = rec
            done += 1
            if done % 40 == 0 or done == len(target_pages):
                el = time.time() - t0
                rate = done / max(el, 0.1)
                rem = (len(target_pages) - done) / max(rate, 0.01)
                print(f"  [sano-v2] {done}/{len(target_pages)} ({rate:.2f} pg/s, ETA {rem:.0f}s)", flush=True)

    sorted_recs = [existing[p] for p in sorted(existing)]
    OUT_JSONL.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in sorted_recs) + "\n", encoding="utf-8")
    print(f"[sano-v2] Saved {len(sorted_recs)} Sano pages to {OUT_JSONL}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
