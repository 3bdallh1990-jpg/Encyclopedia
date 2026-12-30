#!/usr/bin/env python3
"""
Extract Volume 2 (PDF pages 1103–2006) of:
  «موسوعة مصطلحات أصول الفقه عند المسلمين» — د. رفيق العجم
from the complete 2-volume scanned PDF into a clean, column-separated UTF-8 text file:
  sources/terms_texts/موسوعة_مصطلحات_أصول_الفقه_عند_المسلمين_-_العجم_-_ج2.txt

Layout-aware OCR strategy (using Tesseract 5 + tessdata_best):
- Pages 1103–1106 (Vol 2 cover/front matter): full-page Arabic OCR
- Pages 1107–1768 (Vol 2 glossary غ–ي, printed pp. 1061–1722):
    Gamma contrast boost for light-gray term headings + header-rule detection +
    two-column split (Right column first, then Left column) so zero horizontal
    column interleaving occurs.
- Pages 1769–1770 (Indices divider): full-page Arabic OCR
- Pages 1771–1832 (فهرس الموضوعات وجذورها): center-rule two-column split (Right -> Left)
- Pages 1833–1949 (Trilingual Arabic-French-English indices): full-page ara+eng OCR
- Pages 1950–2006 (فهرس موسوعة مصطلحات علم أصول الفقه): center-rule two-column split (Right -> Left)

Features:
- Per-page JSONL checkpointing & automatic resume
- Parallel multi-core OCR (OMP_THREAD_LIMIT=1 per worker)
- Consistent `=== صفحة N ===` delimiters (matching `sources/terms_texts/*.txt`)
"""

from __future__ import annotations

import argparse
import concurrent.futures
import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pymupdf
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PDF = Path("/tmp/ajam_full.pdf")
DEFAULT_OUT = (
    REPO_ROOT
    / "sources"
    / "terms_texts"
    / "موسوعة_مصطلحات_أصول_الفقه_عند_المسلمين_-_العجم_-_ج2.txt"
)
DEFAULT_CACHE = Path("/tmp/ajam_vol2_ocr_cache.jsonl")
DEFAULT_TESSDATA = Path("/tmp/tessdata_best")

BIDI_CTRL_RE = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069\uFEFF]")
ARABIC_LETTER_RE = re.compile(r"[\u0621-\u063A\u0641-\u064A\u0671-\u06D3]")
WORD_TOKEN_RE = re.compile(r"[\u0621-\u064A\u0671-\u06D30-9٠-٩A-Za-z]+")
CORRUPTION_RE = re.compile(r"[\uFFFD\uE000-\uF8FF\x00-\x08\x0B\x0C\x0E-\x1F]")

_WORKER_DOC_CACHE: dict[str, pymupdf.Document] = {}


def _get_doc(pdf_path: str) -> pymupdf.Document:
    doc = _WORKER_DOC_CACHE.get(pdf_path)
    if doc is None:
        doc = pymupdf.open(pdf_path)
        _WORKER_DOC_CACHE[pdf_path] = doc
    return doc


def clean_text(raw: str) -> str:
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = BIDI_CTRL_RE.sub("", text)
    lines = [line.rstrip() for line in text.split("\n")]
    text = "\n".join(lines).strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def enhance_gray(arr: np.ndarray, gamma: float = 2.8, white_clip: float = 235.0) -> np.ndarray:
    """Darken light-gray term headings while preserving clean white backgrounds."""
    norm = np.clip(arr.astype(np.float32) / white_clip, 0.0, 1.0)
    return (np.power(norm, gamma) * 255.0).astype(np.uint8)


def pad_image(im: Image.Image, pad: int = 24) -> Image.Image:
    out = Image.new("L", (im.width + 2 * pad, im.height + 2 * pad), 255)
    out.paste(im, (pad, pad))
    return out


def run_tesseract(
    crop_img: Image.Image,
    tessdata_dir: str,
    lang: str = "ara",
    psm: str = "6",
) -> str:
    buf = io.BytesIO()
    pad_image(crop_img).save(buf, format="PNG")
    cmd = [
        "tesseract",
        "stdin",
        "stdout",
        "--tessdata-dir",
        tessdata_dir,
        "-l",
        lang,
        "--oem",
        "1",
        "--psm",
        psm,
    ]
    env = os.environ.copy()
    env["OMP_THREAD_LIMIT"] = "1"
    proc = subprocess.run(cmd, input=buf.getvalue(), capture_output=True, env=env, check=False)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"Tesseract failed (rc={proc.returncode}): {err}")
    return clean_text(proc.stdout.decode("utf-8", errors="replace"))


def detect_header_bottom(dark: np.ndarray, margin_l: int, margin_r: int) -> int | None:
    """
    Detect the horizontal rule beneath the running header (top 4.5%..10.5% of page).
    A true header rule spans >60% of the inner width AND crosses the center gutter.
    Letter-opener pages (e.g. 'غ', 'ف', ...) have no header rule and return None.
    """
    h, w = dark.shape
    mid_lo, mid_hi = int(w * 0.44), int(w * 0.56)
    y_lo, y_hi = int(h * 0.045), int(h * 0.105)
    best_cov = 0.0
    best_y = 0
    for y in range(y_lo, max(y_lo + 1, y_hi - 20), 2):
        cov = dark[y : y + 24, margin_l:margin_r].max(axis=0).mean()
        center_cov = dark[y : y + 24, mid_lo:mid_hi].max(axis=0).mean()
        if cov > 0.60 and center_cov > 0.70 and cov > best_cov:
            best_cov = cov
            best_y = y
    if best_cov <= 0.60:
        return None
    center_rows = np.where(dark[best_y : best_y + 34, mid_lo:mid_hi].any(axis=1))[0]
    if len(center_rows):
        return best_y + int(center_rows[-1]) + 3
    return best_y + 24


def classify_page_mode(page_num: int) -> str:
    if 31 <= page_num <= 37:
        return "table_ara"
    if page_num <= 40 or page_num in (1101, 1102, 1103, 1104, 1105, 1106, 1769, 1770):
        return "full_ara"
    if 41 <= page_num <= 1100 or 1107 <= page_num <= 1768:
        return "glossary_2col"
    if 1771 <= page_num <= 1832:
        return "index_2col_banner" if page_num == 1771 else "index_2col"
    if 1833 <= page_num <= 1949:
        return "trilingual_full"
    return "index_2col_banner" if page_num == 1950 else "index_2col"


def process_page(task: tuple[str, int, int, str]) -> dict[str, Any]:
    pdf_path, page_num, dpi, tessdata_dir = task
    t0 = time.time()
    doc = _get_doc(pdf_path)
    page = doc[page_num - 1]
    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
    raw_arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    h, w = raw_arr.shape

    margin_l, margin_r = int(w * 0.025), int(w * 0.965)
    inner_dark_ratio = (raw_arr[int(h * 0.05) : int(h * 0.95), margin_l:margin_r] < 200).mean()

    mode = classify_page_mode(page_num)

    if inner_dark_ratio < 0.0015:
        text = ""
        mode = "blank"
    elif mode in ("full_ara", "table_ara"):
        enh = enhance_gray(raw_arr, gamma=2.0 if mode == "table_ara" else 2.2)
        img = Image.fromarray(enh, mode="L")
        psm = "6" if mode == "table_ara" else "3"
        text = run_tesseract(img.crop((margin_l, int(h * 0.02), margin_r, int(h * 0.96))), tessdata_dir, "ara", psm)
    elif mode == "trilingual_full":
        enh = enhance_gray(raw_arr, gamma=2.0)
        img = Image.fromarray(enh, mode="L")
        dark = (enh < 180).astype(np.uint8)
        hdr_bot = detect_header_bottom(dark, margin_l, margin_r)
        top_y = hdr_bot if hdr_bot is not None else int(h * 0.03)
        text = run_tesseract(img.crop((margin_l, top_y, margin_r, int(h * 0.955))), tessdata_dir, "ara+eng", "6")
    elif mode == "glossary_2col":
        enh = enhance_gray(raw_arr, gamma=2.8)
        img = Image.fromarray(enh, mode="L")
        dark = (enh < 180).astype(np.uint8)
        hdr_bot = detect_header_bottom(dark, margin_l, margin_r)
        body_top = hdr_bot if hdr_bot is not None else int(h * 0.02)

        mid_lo, mid_hi = int(w * 0.44), int(w * 0.56)
        col_density = dark[body_top + 10 : int(h * 0.92), :].mean(axis=0)
        win = 15
        smooth = np.convolve(col_density[mid_lo:mid_hi], np.ones(win) / win, mode="valid")
        gutter_x = mid_lo + int(np.argmin(smooth)) + win // 2

        right_crop = img.crop((gutter_x, body_top, margin_r, int(h * 0.955)))
        left_crop = img.crop((margin_l, body_top, gutter_x, int(h * 0.955)))

        r_txt = run_tesseract(right_crop, tessdata_dir, "ara", "6")
        l_txt = run_tesseract(left_crop, tessdata_dir, "ara", "6")
        parts = [p for p in (r_txt, l_txt) if p]
        text = "\n\n".join(parts)
    else:
        # index_2col or index_2col_banner: has a center vertical dividing rule
        enh = enhance_gray(raw_arr, gamma=2.2)
        img = Image.fromarray(enh, mode="L")
        dark = (enh < 180).astype(np.uint8)
        parts: list[str] = []

        if mode == "index_2col_banner":
            banner_top = int(h * 0.04)
            banner_bot = int(h * (0.125 if page_num == 1950 else 0.21))
            banner_txt = run_tesseract(img.crop((margin_l, banner_top, margin_r, banner_bot)), tessdata_dir, "ara", "6")
            if banner_txt:
                parts.append(banner_txt)
            body_top = banner_bot
        else:
            hdr_bot = detect_header_bottom(dark, margin_l, margin_r)
            body_top = hdr_bot if hdr_bot is not None else int(h * 0.07)

        mid_lo, mid_hi = int(w * 0.45), int(w * 0.55)
        col_density = dark[body_top + 15 : int(h * 0.90), mid_lo:mid_hi].mean(axis=0)
        if col_density.max() > 0.35:
            # Center vertical line found — exclude ±8px around the line
            line_x = mid_lo + int(np.argmax(col_density))
            r_start = min(margin_r - 20, line_x + 8)
            l_end = max(margin_l + 20, line_x - 8)
        else:
            gutter_x = mid_lo + int(np.argmin(col_density))
            r_start = gutter_x
            l_end = gutter_x

        r_txt = run_tesseract(img.crop((r_start, body_top, margin_r, int(h * 0.955))), tessdata_dir, "ara", "6")
        l_txt = run_tesseract(img.crop((margin_l, body_top, l_end, int(h * 0.955))), tessdata_dir, "ara", "6")
        for p in (r_txt, l_txt):
            if p:
                parts.append(p)
        text = "\n\n".join(parts)

    words = WORD_TOKEN_RE.findall(text)
    arabic_chars = len(ARABIC_LETTER_RE.findall(text))
    corrupt_chars = len(CORRUPTION_RE.findall(text))

    return {
        "page": page_num,
        "mode": mode,
        "text": text,
        "words": len(words),
        "chars": len(text),
        "arabic_chars": arabic_chars,
        "corrupt_chars": corrupt_chars,
        "elapsed": round(time.time() - t0, 3),
    }


def load_cache(cache_path: Path) -> dict[int, dict[str, Any]]:
    cached: dict[int, dict[str, Any]] = {}
    if not cache_path.is_file():
        return cached
    with cache_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                cached[int(rec["page"])] = rec
            except Exception:
                continue
    return cached


def main() -> int:
    parser = argparse.ArgumentParser(description="Column-aware OCR extractor for Al-Ajam Vol. 2.")
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--tessdata-dir", type=Path, default=DEFAULT_TESSDATA)
    parser.add_argument("--start-page", type=int, default=1103)
    parser.add_argument("--end-page", type=int, default=2006)
    parser.add_argument("--dpi", type=int, default=250)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 4)
    parser.add_argument("--batch-size", type=int, default=0, help="Max pending pages per invocation (0 = all)")
    args = parser.parse_args()

    if not args.pdf.is_file():
        raise FileNotFoundError(f"PDF not found: {args.pdf}")
    if not (args.tessdata_dir / "ara.traineddata").is_file():
        raise FileNotFoundError(f"ara.traineddata not found in {args.tessdata_dir}")

    all_pages = list(range(args.start_page, args.end_page + 1))
    cached = load_cache(args.cache)
    pending = [p for p in all_pages if p not in cached]
    run_pages = pending[: args.batch_size] if args.batch_size > 0 else pending

    print(
        f"[ajam_vol2] Pages {args.start_page}..{args.end_page} (total={len(all_pages)}, "
        f"cached={len(cached)}, pending={len(pending)}, this_batch={len(run_pages)}, "
        f"dpi={args.dpi}, workers={args.workers})",
        flush=True,
    )

    t0 = time.time()
    if run_pages:
        args.cache.parent.mkdir(parents=True, exist_ok=True)
        tasks = [(str(args.pdf), p, args.dpi, str(args.tessdata_dir)) for p in run_pages]
        done = 0
        with args.cache.open("a", encoding="utf-8") as cfh:
            with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as ex:
                futs = {ex.submit(process_page, t): t[1] for t in tasks}
                for fut in concurrent.futures.as_completed(futs):
                    rec = fut.result()
                    cached[rec["page"]] = rec
                    cfh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    cfh.flush()
                    done += 1
                    if done % 50 == 0 or done == len(run_pages):
                        el = time.time() - t0
                        rate = done / max(el, 0.001)
                        eta = (len(run_pages) - done) / max(rate, 0.001)
                        print(
                            f"  [ajam_vol2] +{done}/{len(run_pages)} "
                            f"(overall {len(cached)}/{len(all_pages)}, {el:.1f}s, "
                            f"{rate:.2f} pg/s, batch ETA {eta/60:.1f} min)",
                            flush=True,
                        )

    if len(cached) < len(all_pages):
        print(
            f"[ajam_vol2] Batch complete ({len(cached)}/{len(all_pages)} cached). Re-run to finish.",
            flush=True,
        )
        return 0

    # Assemble final UTF-8 file
    chunks: list[str] = []
    total_words = 0
    total_chars = 0
    total_arabic = 0
    total_corrupt = 0
    blank_pages: list[int] = []

    for p in all_pages:
        rec = cached[p]
        txt = rec["text"]
        total_words += rec["words"]
        total_chars += rec["chars"]
        total_arabic += rec["arabic_chars"]
        total_corrupt += rec["corrupt_chars"]
        if not txt.strip():
            blank_pages.append(p)
            chunks.append(f"=== صفحة {p} ===\n\n")
        else:
            chunks.append(f"=== صفحة {p} ===\n{txt}\n")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.out.with_suffix(".txt.tmp")
    tmp.write_text("\n".join(chunks), encoding="utf-8", newline="\n")
    tmp.replace(args.out)

    print(
        f"\n[ajam_vol2] DONE -> {args.out} | pages={len(all_pages)}, words={total_words:,}, "
        f"chars={total_chars:,}, arabic_chars={total_arabic:,}, blank={blank_pages}, corrupt={total_corrupt}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
