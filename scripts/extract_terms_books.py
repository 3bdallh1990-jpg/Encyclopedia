#!/usr/bin/env python3
"""
Extract the three Usul al-Fiqh terminology PDF books from `sources/terms_pdfs/`
into faithful, page-delimited UTF-8 text files under `sources/terms_texts/`,
and generate a detailed inspection report at
`sources/terms_texts/extraction_report.json`.

Books handled:
1. الشامل في حدود ومصطلحات أصولالفقه.pdf
   -> sources/terms_texts/الشامل_في_حدود_ومصطلحات_أصول_الفقه.txt
   Mode: hybrid (PyMuPDF embedded text + Arabic encoding check -> OCR fallback)
2. معجم مصطلحات أصول الفقه_2.pdf
   -> sources/terms_texts/معجم_مصطلحات_أصول_الفقه.txt
   Mode: hybrid (PyMuPDF embedded text + Arabic encoding check -> OCR fallback)
3. المصطلحات الأصولية نشأتها وتسلسلها التاريخي «1–2».pdf
   -> sources/terms_texts/المصطلحات_الأصولية_نشأتها_وتسلسلها_التاريخي_1_2.txt
   Mode: ocr (full Arabic OCR at 250-300 DPI via tesseract-ocr-ara)

Page delimiter format:
    === صفحة [رقم الصفحة] ===

Features:
- Hybrid PyMuPDF extraction with Arabic encoding integrity check & automatic OCR fallback
- Parallel multi-core OCR (`OMP_THREAD_LIMIT=1` per worker)
- Per-page JSONL checkpointing & automatic resume (`--cache-dir`, `--batch-size`)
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
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pymupdf as fitz

# Repository root (parent of scripts/)
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PDF_DIR = REPO_ROOT / "sources" / "terms_pdfs"
DEFAULT_OUT_DIR = REPO_ROOT / "sources" / "terms_texts"
DEFAULT_CACHE_DIR = Path("/tmp/terms_ocr_cache")
PREFERRED_TESSDATA_DIRS = [
    Path("/tmp/tessdata_best"),
    Path("/usr/local/share/tessdata_best"),
    Path("/usr/share/tesseract-ocr/5/tessdata"),
]

# Unicode character classes for Arabic text integrity and OCR quality inspection
ARABIC_LETTER_RE = re.compile(r"[\u0621-\u063A\u0641-\u064A\u0671-\u06D3]")
ARABIC_ANY_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
PRES_FORMS_RE = re.compile(r"[\uFB50-\uFDFF\uFE70-\uFEFF]")
CORRUPTION_RE = re.compile(r"[\uFFFD\uE000-\uF8FF\x00-\x08\x0B\x0C\x0E-\x1F]")
BIDI_CTRL_RE = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069\uFEFF]")
WORD_TOKEN_RE = re.compile(r"[\u0621-\u064A\u0671-\u06D30-9٠-٩A-Za-z]+")
ARABIC_WORD_RE = re.compile(r"[\u0621-\u064A\u0671-\u06D3]{2,}")


@dataclass(frozen=True)
class BookSpec:
    book_id: str
    title: str
    expected_pdf_name: str
    output_txt_name: str
    mode: str  # "hybrid" or "ocr"
    ocr_dpi: int


BOOK_SPECS: list[BookSpec] = [
    BookSpec(
        book_id="shamil",
        title="الشامل في حدود وتعريفات مصطلحات علم أصول الفقه",
        expected_pdf_name="الشامل في حدود ومصطلحات أصولالفقه.pdf",
        output_txt_name="الشامل_في_حدود_ومصطلحات_أصول_الفقه.txt",
        mode="hybrid",
        ocr_dpi=280,
    ),
    BookSpec(
        book_id="mujam",
        title="معجم مصطلحات أصول الفقه",
        expected_pdf_name="معجم مصطلحات أصول الفقه_2.pdf",
        output_txt_name="معجم_مصطلحات_أصول_الفقه.txt",
        mode="hybrid",
        ocr_dpi=300,
    ),
    BookSpec(
        book_id="mustalahat_tarikhi",
        title="المصطلحات الأصولية نشأتها وتسلسلها التاريخي (1–2)",
        expected_pdf_name="المصطلحات الأصولية نشأتها وتسلسلها التاريخي «1–2».pdf",
        output_txt_name="المصطلحات_الأصولية_نشأتها_وتسلسلها_التاريخي_1_2.txt",
        mode="ocr",
        ocr_dpi=280,
    ),
]


def normalize_filename(name: str) -> str:
    """Normalize regular spaces, NBSP (\u00a0), and Unicode form for reliable matching."""
    normalized = unicodedata.normalize("NFC", name)
    normalized = normalized.replace("\u00a0", " ")
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def find_pdf_file(pdf_dir: Path, expected_name: str) -> Path:
    """Locate a PDF in pdf_dir by space-normalized and Unicode-normalized name."""
    target = normalize_filename(expected_name)
    for entry in sorted(pdf_dir.iterdir()):
        if entry.is_file() and normalize_filename(entry.name) == target:
            return entry
    raise FileNotFoundError(f"Could not find PDF matching '{expected_name}' inside {pdf_dir}")


def detect_tessdata_dir(explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit)
        if (p / "ara.traineddata").is_file():
            return p
        raise FileNotFoundError(f"ara.traineddata not found in --tessdata-dir={explicit}")
    for candidate in PREFERRED_TESSDATA_DIRS:
        if (candidate / "ara.traineddata").is_file():
            return candidate
    return None


def clean_extracted_text(raw: str) -> str:
    """Preserve original text strictly while normalizing line endings and removing stray bidi marks."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = BIDI_CTRL_RE.sub("", text)
    lines = [line.rstrip() for line in text.split("\n")]
    text = "\n".join(lines).strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def check_embedded_arabic_integrity(text: str) -> tuple[bool, str]:
    """
    Validate embedded text extracted via PyMuPDF.
    Returns (is_valid, reason). If False, the page will automatically fall back to OCR.
    """
    stripped = text.strip()
    if not stripped:
        return False, "empty_embedded_text"

    non_ws = re.sub(r"\s+", "", stripped)
    total_len = len(non_ws)
    if total_len < 30:
        return False, "too_few_chars"

    corrupt_count = len(CORRUPTION_RE.findall(non_ws))
    if corrupt_count / total_len >= 0.03:
        return False, "encoding_corruption_chars"

    pres_count = len(PRES_FORMS_RE.findall(non_ws))
    if pres_count / total_len >= 0.25:
        return False, "presentation_forms_encoding"

    arabic_letters = len(ARABIC_LETTER_RE.findall(non_ws))
    if arabic_letters < 20:
        return False, "insufficient_arabic_letters"

    arabic_ratio = len(ARABIC_ANY_RE.findall(non_ws)) / total_len
    if arabic_ratio < 0.35:
        return False, "low_arabic_ratio"

    return True, "ok"


def analyze_page_quality(page_num: int, text: str) -> dict[str, Any]:
    """Compute word/character stats and flag blank or low-quality pages."""
    words = WORD_TOKEN_RE.findall(text)
    arabic_words = ARABIC_WORD_RE.findall(text)
    non_ws = re.sub(r"\s+", "", text)
    non_ws_len = len(non_ws)
    arabic_chars = len(ARABIC_LETTER_RE.findall(text))
    arabic_any = len(ARABIC_ANY_RE.findall(text))
    corrupt_chars = len(CORRUPTION_RE.findall(text))

    is_blank = len(words) == 0 or non_ws_len == 0
    low_quality_reasons: list[str] = []

    if not is_blank:
        arabic_ratio = arabic_any / max(non_ws_len, 1)
        if len(arabic_words) < 5 and len(words) < 12:
            low_quality_reasons.append("very_short_text_or_divider")
        if non_ws_len >= 30 and arabic_ratio < 0.45:
            low_quality_reasons.append(f"low_arabic_ratio({arabic_ratio:.2f})")
        if corrupt_chars > 0:
            low_quality_reasons.append(f"corruption_chars({corrupt_chars})")

    return {
        "page": page_num,
        "words": len(words),
        "arabic_words": len(arabic_words),
        "chars": len(text),
        "arabic_chars": arabic_chars,
        "is_blank": is_blank,
        "low_quality_reasons": low_quality_reasons,
    }


# Per-process cached PDF handle to avoid reopening large PDFs on every page
_WORKER_DOC_CACHE: dict[str, fitz.Document] = {}


def _get_worker_doc(pdf_path: str) -> fitz.Document:
    doc = _WORKER_DOC_CACHE.get(pdf_path)
    if doc is None:
        doc = fitz.open(pdf_path)
        _WORKER_DOC_CACHE[pdf_path] = doc
    return doc


def _ocr_page_pixmap(
    page: fitz.Page,
    dpi: int,
    tessdata_dir: str | None,
    lang: str,
    psm: str,
) -> str:
    pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY)
    png_bytes = pix.tobytes("png")

    cmd = ["tesseract", "stdin", "stdout"]
    if tessdata_dir:
        cmd.extend(["--tessdata-dir", tessdata_dir])
    cmd.extend(["-l", lang, "--oem", "1", "--psm", psm])

    env = os.environ.copy()
    env["OMP_THREAD_LIMIT"] = "1"

    proc = subprocess.run(
        cmd,
        input=png_bytes,
        capture_output=True,
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"Tesseract failed (rc={proc.returncode}): {err}")

    return clean_extracted_text(proc.stdout.decode("utf-8", errors="replace"))


def _process_single_page(task: tuple[str, int, str, int, str | None, str, str]) -> dict[str, Any]:
    pdf_path, page_idx, mode, dpi, tessdata_dir, lang, psm = task
    doc = _get_worker_doc(pdf_path)
    page = doc[page_idx]
    page_num = page_idx + 1

    t0 = time.time()
    has_fonts = bool(page.get_fonts())
    embedded_raw = page.get_text("text") or ""
    has_embedded_text = bool(embedded_raw.strip())

    method = "ocr"
    fallback_reason: str | None = None

    if mode == "hybrid":
        is_valid, reason = check_embedded_arabic_integrity(embedded_raw)
        if is_valid:
            text = clean_extracted_text(embedded_raw)
            method = "text"
        else:
            fallback_reason = reason
            text = _ocr_page_pixmap(page, dpi=dpi, tessdata_dir=tessdata_dir, lang=lang, psm=psm)
            method = "ocr_fallback"
    else:
        text = _ocr_page_pixmap(page, dpi=dpi, tessdata_dir=tessdata_dir, lang=lang, psm=psm)
        method = "ocr"

    stats = analyze_page_quality(page_num, text)
    return {
        "page": page_num,
        "text": text,
        "method": method,
        "fallback_reason": fallback_reason,
        "has_fonts": has_fonts,
        "has_embedded_text": has_embedded_text,
        "stats": stats,
        "elapsed": round(time.time() - t0, 3),
    }


def load_cache(cache_file: Path) -> dict[int, dict[str, Any]]:
    cached: dict[int, dict[str, Any]] = {}
    if not cache_file.is_file():
        return cached
    with cache_file.open("r", encoding="utf-8") as fh:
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


def extract_book(
    spec: BookSpec,
    pdf_dir: Path,
    out_dir: Path,
    cache_dir: Path,
    workers: int,
    tessdata_dir: Path | None,
    lang: str,
    psm: str,
    dpi_override: int | None = None,
    batch_size: int = 0,
) -> tuple[dict[str, Any] | None, bool]:
    """
    Extract one book with per-page checkpointing.
    Returns (book_report_or_None, is_complete).
    """
    pdf_path = find_pdf_file(pdf_dir, spec.expected_pdf_name)
    out_path = out_dir / spec.output_txt_name
    dpi = dpi_override or spec.ocr_dpi

    with fitz.open(str(pdf_path)) as doc:
        total_pages = len(doc)

    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{spec.book_id}.jsonl"
    cached = load_cache(cache_file)

    pending_indices = [idx for idx in range(total_pages) if (idx + 1) not in cached]
    if batch_size > 0:
        run_indices = pending_indices[:batch_size]
    else:
        run_indices = pending_indices

    print(
        f"\n[{spec.book_id}] {pdf_path.name}: total={total_pages}, "
        f"cached={len(cached)}, pending={len(pending_indices)}, "
        f"this_run={len(run_indices)} (mode={spec.mode}, dpi={dpi}, workers={workers})",
        flush=True,
    )

    t0 = time.time()
    if run_indices:
        tess_arg = str(tessdata_dir) if tessdata_dir else None
        tasks = [
            (str(pdf_path), idx, spec.mode, dpi, tess_arg, lang, psm)
            for idx in run_indices
        ]

        done_this_run = 0
        with cache_file.open("a", encoding="utf-8") as cache_fh:
            with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as executor:
                future_map = {
                    executor.submit(_process_single_page, t): t[1]
                    for t in tasks
                }
                for future in concurrent.futures.as_completed(future_map):
                    res = future.result()
                    cached[res["page"]] = res
                    cache_fh.write(json.dumps(res, ensure_ascii=False) + "\n")
                    cache_fh.flush()
                    done_this_run += 1
                    if done_this_run % 50 == 0 or done_this_run == len(run_indices):
                        elapsed = time.time() - t0
                        rate = done_this_run / max(elapsed, 0.001)
                        rem = (len(run_indices) - done_this_run) / max(rate, 0.001)
                        print(
                            f"  [{spec.book_id}] +{done_this_run}/{len(run_indices)} "
                            f"(overall {len(cached)}/{total_pages}, {elapsed:.1f}s, "
                            f"{rate:.2f} pg/s, batch ETA {rem:.0f}s)",
                            flush=True,
                        )

    if len(cached) < total_pages:
        print(
            f"[{spec.book_id}] Batch checkpoint saved ({len(cached)}/{total_pages} pages done). "
            f"Re-run to continue.",
            flush=True,
        )
        return None, False

    # All pages present — assemble final UTF-8 text file and report
    chunks: list[str] = []
    detected_text_pages = 0
    detected_font_pages = 0
    extracted_text_pages = 0
    ocr_pages = 0
    fallback_to_ocr_pages = 0
    total_words = 0
    total_chars = 0
    total_arabic_chars = 0
    total_cpu_page_seconds = 0.0
    blank_pages: list[int] = []
    low_quality_pages: list[dict[str, Any]] = []

    for pg in range(1, total_pages + 1):
        item = cached[pg]
        txt = item["text"]
        st = item["stats"]
        total_cpu_page_seconds += float(item.get("elapsed", 0.0))

        if item["has_embedded_text"]:
            detected_text_pages += 1
        if item["has_fonts"]:
            detected_font_pages += 1

        if item["method"] == "text":
            extracted_text_pages += 1
        elif item["method"] == "ocr_fallback":
            ocr_pages += 1
            fallback_to_ocr_pages += 1
        else:
            ocr_pages += 1

        total_words += st["words"]
        total_chars += st["chars"]
        total_arabic_chars += st["arabic_chars"]

        if st["is_blank"]:
            blank_pages.append(pg)
        elif st["low_quality_reasons"]:
            low_quality_pages.append(
                {
                    "page": pg,
                    "words": st["words"],
                    "arabic_words": st["arabic_words"],
                    "arabic_chars": st["arabic_chars"],
                    "reasons": st["low_quality_reasons"],
                }
            )

        if txt:
            chunks.append(f"=== صفحة {pg} ===\n{txt}\n")
        else:
            chunks.append(f"=== صفحة {pg} ===\n\n")

    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(".txt.tmp")
    tmp_path.write_text("\n".join(chunks), encoding="utf-8")
    tmp_path.replace(out_path)

    notes: list[str] = []
    if spec.mode == "hybrid" and detected_text_pages == 0:
        notes.append(
            "بالفحص الفني المباشر عبر PyMuPDF تبيّن أن ملف الـ PDF مصوّر ضوئياً بالكامل بلا طبقة نصية أو خطوط مضمّنة (0 صفحات نصية)، فتم التحويل التلقائي الكامل إلى التعرف الضوئي (OCR)."
        )

    est_wall_seconds = round(total_cpu_page_seconds / max(workers, 1), 2)
    print(
        f"[{spec.book_id}] COMPLETE -> {out_path.name} "
        f"(pages={total_pages}, text={extracted_text_pages}, ocr={ocr_pages}, "
        f"words={total_words:,}, blank={len(blank_pages)}, low_q={len(low_quality_pages)})",
        flush=True,
    )

    return (
        {
            "book_id": spec.book_id,
            "title": spec.title,
            "source_pdf": str(pdf_path.relative_to(REPO_ROOT)),
            "output_txt": str(out_path.relative_to(REPO_ROOT)),
            "configured_mode": spec.mode,
            "ocr_dpi": dpi,
            "total_pages": total_pages,
            "detected_pdf_text_pages": detected_text_pages,
            "detected_pdf_font_pages": detected_font_pages,
            "extracted_text_pages": extracted_text_pages,
            "ocr_pages": ocr_pages,
            "fallback_to_ocr_pages": fallback_to_ocr_pages,
            "total_words": total_words,
            "total_characters": total_chars,
            "total_arabic_characters": total_arabic_chars,
            "blank_pages_count": len(blank_pages),
            "blank_pages": blank_pages,
            "low_quality_pages_count": len(low_quality_pages),
            "low_quality_pages": low_quality_pages,
            "estimated_wall_seconds": est_wall_seconds,
            "notes": notes,
        },
        True,
    )


def get_tesseract_version() -> str:
    try:
        out = subprocess.run(["tesseract", "--version"], capture_output=True, text=True, check=True)
        return out.stdout.splitlines()[0].strip()
    except Exception:
        return "tesseract (unknown version)"


def write_report(
    report_path: Path,
    existing_books: dict[str, dict[str, Any]],
    tessdata_dir: Path | None,
    lang: str,
    psm: str,
    workers: int,
) -> None:
    ordered_books = [
        existing_books[b.book_id]
        for b in BOOK_SPECS
        if b.book_id in existing_books
    ]
    summary = {
        "total_books": len(ordered_books),
        "total_pages": sum(b["total_pages"] for b in ordered_books),
        "extracted_text_pages": sum(b["extracted_text_pages"] for b in ordered_books),
        "ocr_pages": sum(b["ocr_pages"] for b in ordered_books),
        "total_words": sum(b["total_words"] for b in ordered_books),
        "total_characters": sum(b["total_characters"] for b in ordered_books),
        "blank_pages_count": sum(b["blank_pages_count"] for b in ordered_books),
        "low_quality_pages_count": sum(b["low_quality_pages_count"] for b in ordered_books),
        "estimated_wall_seconds": round(
            sum(b["estimated_wall_seconds"] for b in ordered_books), 2
        ),
    }

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "ocr_engine": get_tesseract_version(),
        "tessdata_dir": str(tessdata_dir) if tessdata_dir else "system_default",
        "ocr_model_variant": (
            "tessdata_best"
            if (tessdata_dir and "best" in str(tessdata_dir))
            else "system_default"
        ),
        "ocr_lang": lang,
        "ocr_psm": psm,
        "workers": workers,
        "summary": summary,
        "books": ordered_books,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract the 3 Usul al-Fiqh terminology PDFs into UTF-8 text files with OCR fallback."
    )
    parser.add_argument("--pdf-dir", type=Path, default=DEFAULT_PDF_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 4)
    parser.add_argument("--tessdata-dir", type=str, default=None)
    parser.add_argument("--lang", type=str, default="ara")
    parser.add_argument("--psm", type=str, default="3")
    parser.add_argument("--dpi", type=int, default=None, help="Override OCR DPI for all books")
    parser.add_argument(
        "--batch-size",
        type=int,
        default=0,
        help="Max new pages to process per book in this invocation (0 = all pending pages)",
    )
    parser.add_argument(
        "--book",
        choices=[b.book_id for b in BOOK_SPECS],
        default=None,
        help="Optional single book_id to process",
    )
    args = parser.parse_args()

    tessdata_dir = detect_tessdata_dir(args.tessdata_dir)
    selected_specs = [b for b in BOOK_SPECS if args.book is None or b.book_id == args.book]

    print(f"OCR Engine  : {get_tesseract_version()}", flush=True)
    print(f"Tessdata Dir: {tessdata_dir or 'system default'}", flush=True)
    print(f"Language/PSM: {args.lang} / PSM {args.psm}", flush=True)
    print(f"Workers     : {args.workers}", flush=True)
    print(f"Cache Dir   : {args.cache_dir}", flush=True)

    report_path = args.out_dir / "extraction_report.json"
    existing_books: dict[str, dict[str, Any]] = {}
    if report_path.is_file():
        try:
            old_data = json.loads(report_path.read_text(encoding="utf-8"))
            for b in old_data.get("books", []):
                existing_books[b["book_id"]] = b
        except Exception:
            pass

    all_complete = True
    for spec in selected_specs:
        book_report, complete = extract_book(
            spec=spec,
            pdf_dir=args.pdf_dir,
            out_dir=args.out_dir,
            cache_dir=args.cache_dir,
            workers=args.workers,
            tessdata_dir=tessdata_dir,
            lang=args.lang,
            psm=args.psm,
            dpi_override=args.dpi,
            batch_size=args.batch_size,
        )
        if complete and book_report is not None:
            existing_books[spec.book_id] = book_report
            write_report(
                report_path, existing_books, tessdata_dir, args.lang, args.psm, args.workers
            )
        else:
            all_complete = False

    if all_complete:
        print(f"\nReport updated: {report_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
