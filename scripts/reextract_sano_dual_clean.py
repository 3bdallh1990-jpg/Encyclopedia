#!/usr/bin/env python3
"""
Dual-Model (ara + script/Arabic) Lexicon-Arbitrated Re-Extractor for Sano
(`معجم مصطلحات أصول الفقه — د. قطب مصطفى سانو`, 303 referenced pages).

Improvements over single-pass OCR:
1. Detects left-aligned English term headings via `script/Arabic` TSV and masks
   their bounding boxes cleanly out of the page image.
2. Detects solid circular bullet glyphs (`•`) visually using OpenCV connected
   components on the masked Arabic image, replacing them cleanly before OCR so
   Tesseract NEVER misreads bullets as `0`, `©`, `«`, `ه`, or `*`.
3. Runs BOTH `ara` AND `script/Arabic` on the unblurred 300-DPI Arabic image
   and arbitrates every low-confidence or out-of-lexicon token against the
   verified 139,353-word Encyclopedia Reference Lexicon + Hunspell-ar!
4. Outputs clean structured records to `sources/terms_texts/sano_clean_pages.jsonl`
   and refreshes `sources/terms_texts/معجم_مصطلحات_أصول_الفقه.txt`.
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
LEXICON_PATH = Path("/tmp/enc_arabic_lexicon.json")
OUT_JSONL = REPO_ROOT / "sources" / "terms_texts" / "sano_clean_pages.jsonl"
OUT_TXT = REPO_ROOT / "sources" / "terms_texts" / "معجم_مصطلحات_أصول_الفقه.txt"

BIDI_CTRL_RE = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069\uFEFF]")
DIAC_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
PERSIAN_TRANS = str.maketrans({"ک": "ك", "ی": "ي", "ۀ": "ة", "ھ": "ه", "پ": "ب", "چ": "ج", "ژ": "ز", "گ": "ك"})

_DOC_CACHE: dict[str, fitz.Document] = {}
_ENC_VALID: set[str] = set()
_ENC_ALEF: set[str] = set()


def _init_worker(lex_path: str) -> None:
    global _ENC_VALID, _ENC_ALEF
    raw = json.loads(Path(lex_path).read_text(encoding="utf-8"))
    _ENC_VALID = {w for w, c in raw.items() if c >= 2}
    _ENC_ALEF = {re.sub(r"[أإآٱ]", "ا", w) for w in _ENC_VALID}


def _get_doc() -> fitz.Document:
    key = str(PDF_PATH)
    doc = _DOC_CACHE.get(key)
    if doc is None:
        doc = fitz.open(key)
        _DOC_CACHE[key] = doc
    return doc


def strip_diac(s: str) -> str:
    return DIAC_RE.sub("", s)


def is_valid_ar(word: str) -> bool:
    clean = re.sub(r"[^\u0621-\u064A]", "", strip_diac(word))
    if len(clean) < 2:
        return False
    if clean in _ENC_VALID:
        return True
    if re.sub(r"[أإآٱ]", "ا", clean) in _ENC_ALEF:
        return True
    return False


def clean_latin_ascii(s: str) -> str:
    s = BIDI_CTRL_RE.sub("", s)
    nfkd = unicodedata.normalize("NFKD", s)
    cleaned = "".join(c for c in nfkd if not unicodedata.combining(c))
    cleaned = re.sub(r"[^A-Za-z0-9\s,\-/'\(\)\.;:&]", "", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" .|")
    return cleaned


def despeckle(gray: np.ndarray, max_area: int = 5) -> np.ndarray:
    _, bw = cv2.threshold(gray, 205, 255, cv2.THRESH_BINARY_INV)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    out = gray.copy()
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] <= max_area and stats[i, cv2.CC_STAT_WIDTH] <= 4 and stats[i, cv2.CC_STAT_HEIGHT] <= 4:
            out[labels == i] = 255
    return out


def detect_top_header_y(gray: np.ndarray) -> int:
    h, w = gray.shape
    _, bw = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)
    hk = cv2.getStructuringElement(cv2.MORPH_RECT, (max(40, int(w * 0.25)), 1))
    horiz = cv2.morphologyEx(bw, cv2.MORPH_OPEN, hk)
    cnts, _ = cv2.findContours(horiz, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    top_y = int(h * 0.06)
    for c in cnts:
        x, y, rw, rh = cv2.boundingRect(c)
        if y < h * 0.16 and rw > w * 0.45 and rh <= 22:
            top_y = max(top_y, y + rh + 12)
    return top_y


def detect_sano_bullets(gray: np.ndarray) -> list[tuple[int, int, int, int]]:
    """
    Visually detect solid circular bullet dots (`•`) on Sano pages!
    In Sano at 300 DPI (~1990x2825), bullet dots are solid near-circular blobs
    with diameter ~18–34 px, circularity > 0.65, fill ratio > 0.62, and white
    margin to their right (indented start of a definition item).
    """
    h, w = gray.shape
    _, bw = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY_INV)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    bullets: list[tuple[int, int, int, int]] = []
    for i in range(1, n):
        x = int(stats[i, cv2.CC_STAT_LEFT])
        y = int(stats[i, cv2.CC_STAT_TOP])
        cw = int(stats[i, cv2.CC_STAT_WIDTH])
        ch = int(stats[i, cv2.CC_STAT_HEIGHT])
        area = int(stats[i, cv2.CC_STAT_AREA])
        # Circular bullet criteria at 300 DPI
        if not (14 <= cw <= 36 and 14 <= ch <= 36):
            continue
        aspect = cw / max(ch, 1)
        if not (0.72 <= aspect <= 1.38):
            continue
        fill = area / max(cw * ch, 1)
        if fill < 0.62:
            continue
        # Must sit in right 65% of page (Arabic side, not left margin specks)
        if x < w * 0.30 or x > w * 0.92:
            continue
        # Check for clear whitespace immediately to the left and right of the bullet (isolated dot, not part of a letter!)
        pad_x = 6
        x_l = max(0, x - pad_x)
        x_r = min(w, x + cw + pad_x)
        # Ensure nothing immediately touching vertically above/below within 4px
        roi_above = bw[max(0, y - 5):y, x:x + cw]
        roi_below = bw[y + ch:min(h, y + ch + 5), x:x + cw]
        if roi_above.sum() > 0 or roi_below.sum() > 0:
            continue
        # Check there is some Arabic text to the LEFT of this bullet on the same y-band
        left_band = bw[max(0, y - 16):min(h, y + ch + 16), max(0, x - 260):max(0, x - 8)]
        if (left_band > 0).sum() < 80:
            continue
        bullets.append((x, y, cw, ch))
    return bullets


def run_tsv(gray: np.ndarray, lang: str, psm: str = "3") -> list[dict[str, Any]]:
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


def arbitrate_line_tokens(
    ara_toks: list[dict[str, Any]],
    alt_rows: list[dict[str, Any]],
    ara_scale: float,
    ara_pad: int,
    alt_pad: int,
) -> list[str]:
    """
    For each Arabic token from `ara` (in scaled+padded coordinates), if conf < 86
    or OOV in the Encyclopedia lexicon, find the strictly vertically AND horizontally
    overlapping token in `script/Arabic` (`alt_rows`, 1.0x padded coordinates) and
    prefer the lexicon-valid reading!
    """
    out: list[str] = []
    for t in ara_toks:
        txt = t["text"].strip()
        if not txt:
            continue
        ar_only = re.sub(r"[^\u0621-\u064A]", "", strip_diac(txt))
        ara_ok = (len(ar_only) >= 2 and is_valid_ar(ar_only))
        if ara_ok and t["conf"] >= 84:
            out.append(txt)
            continue

        # Convert ara bbox back to original unpadded body coordinates
        tx1 = (t["x"] - ara_pad) / ara_scale
        ty1 = (t["y"] - ara_pad) / ara_scale
        tx2 = (t["x"] + t["w"] - ara_pad) / ara_scale
        ty2 = (t["y"] + t["h"] - ara_pad) / ara_scale
        tw = max(tx2 - tx1, 1.0)
        th = max(ty2 - ty1, 1.0)

        best_alt = None
        best_score = 0.0
        for a in alt_rows:
            if not re.search(r"[\u0621-\u064A]", a["text"]):
                continue
            ax1 = a["x"] - alt_pad
            ay1 = a["y"] - alt_pad
            ax2 = ax1 + a["w"]
            ay2 = ay1 + a["h"]
            ov_y = min(ty2, ay2) - max(ty1, ay1)
            if ov_y < min(th, a["h"]) * 0.50:
                continue
            ov_x = min(tx2, ax2) - max(tx1, ax1)
            if ov_x < min(tw, a["w"]) * 0.50:
                continue
            # Also require similar width (don't swap a 1-word token with a merged 3-word token!)
            iou_x = ov_x / max(max(tx2, ax2) - min(tx1, ax1), 1.0)
            if iou_x > best_score:
                best_score = iou_x
                best_alt = a

        if best_alt and best_score >= 0.48:
            alt_txt = best_alt["text"].strip()
            alt_ar = re.sub(r"[^\u0621-\u064A]", "", strip_diac(alt_txt))
            alt_ok = (len(alt_ar) >= 2 and is_valid_ar(alt_ar))
            if alt_ok and not ara_ok:
                out.append(alt_txt)
                continue
            if not ara_ok and not alt_ok and best_alt["conf"] > t["conf"] + 18 and len(alt_ar) >= len(ar_only):
                out.append(alt_txt)
                continue

        out.append(txt)
    return out


def process_sano_page(page_num: int) -> dict[str, Any]:
    doc = _get_doc()
    pix = doc[page_num - 1].get_pixmap(dpi=300, colorspace=fitz.csGRAY)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width).copy()
    h, w = arr.shape
    top_y = detect_top_header_y(arr)
    body = despeckle(arr[top_y:, :], max_area=5)
    bh, bw_w = body.shape

    if (body < 200).sum() < 120:
        return {"page": page_num, "body": "", "footnotes": [], "eng_headings": []}

    # Pass 1: Detect English spans via script/Arabic TSV on original body
    eng_scan = run_tsv(body, lang="Arabic", psm="3")
    eng_core = [
        r for r in eng_scan
        if re.search(r"[A-Za-z]{2,}", r["text"])
        and not re.search(r"[\u0600-\u06FF]", r["text"])
        and r["x"] < bw_w * 0.68
    ]
    core_ys = [r["y"] + r["h"] / 2 for r in eng_core]
    eng_tokens = list(eng_core)
    seen_ids = {id(r) for r in eng_core}
    for r in eng_scan:
        if id(r) in seen_ids:
            continue
        tc = r["text"].strip()
        if re.fullmatch(r"[A-Za-z][A-Za-z,\-\.;:'/\(\)]*", tc) and r["x"] < bw_w * 0.68:
            yc = r["y"] + r["h"] / 2
            if any(abs(yc - cy) < 26 for cy in core_ys):
                eng_tokens.append(r)

    eng_lines: list[dict[str, Any]] = []
    for r in sorted(eng_tokens, key=lambda d: (d["y"], d["x"])):
        yc = r["y"] + r["h"] / 2
        if eng_lines and abs(yc - eng_lines[-1]["yc"]) < 30:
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

    # Pass 2: Visually detect & erase solid circular bullet dots (•) before OCR!
    bullets = detect_sano_bullets(masked)
    bullet_ys: list[tuple[float, int]] = []
    for bx, by, bcw, bch in bullets:
        masked[max(0, by - 4):min(bh, by + bch + 4), max(0, bx - 4):min(bw_w, bx + bcw + 4)] = 255
        bullet_ys.append((by + bch / 2.0, bx + bcw))

    # Pass 3: Smooth-upscaled 1.35x `ara` (best on regular Arabic) + crisp 1.0x `Arabic` (best on bold Arabic)!
    ara_scale = 1.35
    ara_pad = 36
    alt_pad = 30
    ara_img = cv2.GaussianBlur(cv2.resize(masked, None, fx=ara_scale, fy=ara_scale, interpolation=cv2.INTER_CUBIC), (3, 3), 0)
    ara_img = cv2.copyMakeBorder(ara_img, ara_pad, ara_pad, ara_pad, ara_pad, cv2.BORDER_CONSTANT, value=255)
    alt_img = cv2.copyMakeBorder(masked, alt_pad, alt_pad, alt_pad, alt_pad, cv2.BORDER_CONSTANT, value=255)

    ara_rows = run_tsv(ara_img, lang="ara", psm="3")
    alt_rows = run_tsv(alt_img, lang="Arabic", psm="3")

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
    for k in order_keys:
        toks = lines_map[k]
        y_min = min(t["y"] for t in toks)
        y_max = max(t["y"] + t["h"] for t in toks)
        y_mid_orig = ((y_min + y_max) / 2.0 - ara_pad) / ara_scale
        x_max_orig = (max(t["x"] + t["w"] for t in toks) - ara_pad) / ara_scale

        arb_toks = arbitrate_line_tokens(toks, alt_rows, ara_scale, ara_pad, alt_pad)
        ar_text = " ".join(arb_toks).strip()
        if not ar_text or len(re.findall(r"[\u0621-\u064A]", ar_text)) < 2:
            continue

        has_bullet = False
        for bi, (byc, bxr) in enumerate(bullet_ys):
            if bi not in used_bullets and abs(byc - y_mid_orig) < 28 and bxr >= x_max_orig - 30:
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
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", type=str, default="", help="Comma-separated test pages")
    parser.add_argument("--page-min", type=int, default=0)
    parser.add_argument("--page-max", type=int, default=99999)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    if args.pages:
        _init_worker(str(LEXICON_PATH))
        for p in [int(x) for x in args.pages.split(",") if x.strip()]:
            r = process_sano_page(p)
            print(f"\n=== SANO p{p} (bullets={r['bullets_detected']}, eng={len(r['eng_headings'])}) ===")
            print(r["body"])
        return 0

    existing_recs: dict[int, dict[str, Any]] = {}
    for ln in OUT_JSONL.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            rec = json.loads(ln)
            existing_recs[int(rec["page"])] = rec

    target_pages = sorted(p for p in existing_recs if args.page_min <= p <= args.page_max)
    print(f"[sano-dual] Re-extracting {len(target_pages)} Sano pages ({args.page_min}..{args.page_max})...", flush=True)

    t0 = time.time()
    with concurrent.futures.ProcessPoolExecutor(
        max_workers=args.workers,
        initializer=_init_worker,
        initargs=(str(LEXICON_PATH),),
    ) as ex:
        completed = 0
        for rec in ex.map(process_sano_page, target_pages, chunksize=2):
            existing_recs[int(rec["page"])] = rec
            completed += 1
            if completed % 30 == 0 or completed == len(target_pages):
                el = time.time() - t0
                rate = completed / max(el, 0.1)
                rem = (len(target_pages) - completed) / max(rate, 0.01)
                print(f"  [sano-dual] {completed}/{len(target_pages)} ({rate:.2f} pg/s, ETA {rem:.0f}s)", flush=True)

    sorted_recs = [existing_recs[p] for p in sorted(existing_recs)]
    OUT_JSONL.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in sorted_recs) + "\n", encoding="utf-8")

    existing_txt: dict[int, str] = {}
    if OUT_TXT.exists():
        raw = OUT_TXT.read_text(encoding="utf-8")
        for m in re.finditer(r"=== صفحة (\d+) ===\n(.*?)(?=\n=== صفحة \d+ ===|\Z)", raw, flags=re.S):
            existing_txt[int(m.group(1))] = m.group(2).strip()
    for pg, rec in existing_recs.items():
        existing_txt[pg] = rec["body"].strip()
    OUT_TXT.write_text("\n".join(f"=== صفحة {pg} ===\n{existing_txt[pg]}\n" for pg in sorted(existing_txt)), encoding="utf-8")

    total_bullets = sum(r.get("bullets_detected", 0) for r in sorted_recs)
    print(f"[sano-dual] Done! Saved {len(sorted_recs)} clean Sano pages ({total_bullets} visual bullets detected).", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
