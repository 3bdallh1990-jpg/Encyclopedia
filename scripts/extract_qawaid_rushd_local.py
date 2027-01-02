#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
المسار المحلي لتفريغ وتحقيق كتاب «القواعد والفوائد الأصولية» لابن اللحام (ت 803هـ)
اعتماداً حصرياً على ملف PDF لطبعة مكتبة الرشد (تحقيق د. عايض الشهراني وناصر الغامدي، ط1، 1423هـ).

بدون أي مفتاح API خارجي — يعمل 100% محلياً داخل بيئة Antigravity ومستودع GitHub:
1. فصل هندسي دقيق لكل صفحة إلى 4 مناطق مستقلة:
   - الترويسة العلوية (فوق خط الترويسة)
   - المتن الأصلي لابن اللحام (بين خط الترويسة وخط الحاشية)
   - الحواشي (تحت خط الحاشية وفوق رقم الصفحة)
   - رقم الصفحة المطبوع أسفل الوسط
2. تفريغ بصري محلي متعدد الأنوية عبر Tesseract 5 (`tessdata_best/ara.traineddata`).
3. ربط تلقائي ببوابات التدقيق الصارمة في المستودع:
   - بوابة 1: تطابق أرقام الإحالات `[[fn:...]]` مع الحواشي ودمج الحواشي الممتدة (`=`) وتسلسل الصفحات والفروع.
   - بوابة 2: فحص الآيات القرآنية عبر `scripts/quran_verse_restorer.py` (6,236 آية).
   - بوابة 3: رصد التصحيفات والشذوذ السياقي عبر `scripts/build_ngram_lm.py` (`ContextualLM`) ومعجم متون الموسوعة المحققة (`/tmp/enc_arabic_lexicon.json`).
   - بوابة 4: توليد قائمة المراجعة البصرية المباشرة (`visual_review_queue`) لفحصها بأداة الرؤية (View) على صور طبعة الرشد.
4. يحفظ السجلات المعتمدة (`vision_verified` / `verified_initial_sample`) ولا يستبدلها أبداً بالتفريغ الأولي.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import copy
import io
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pymupdf
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from build_ngram_lm import ContextualLM, LM_OUT, build_lm, norm_word  # noqa: E402
from quran_verse_restorer import QuranVerseRestorer  # noqa: E402

DEFAULT_TESSDATA = Path("/tmp/tessdata_best")
FALLBACK_TESSDATA = Path("/usr/share/tesseract-ocr/5/tessdata")
LEXICON_PATH = Path("/tmp/enc_arabic_lexicon.json")

DIGIT_TO_ASCII = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
BIDI_CTRL_RE = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069\uFEFF]")
DIAC_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
AR_WORD_RE = re.compile(r"[\u0621-\u064A]{2,}")
STRAY_ASCII_RE = re.compile(r"[*<>+'\"~^|\\@$%&]")
REPEAT_AR_RE = re.compile(r"([\u0621-\u064A])\1{2,}")

# Arabic ordinals for Qaida headings (1..66)
ORDINAL_QAIDA_MAP: list[tuple[str, int]] = [
    ("الأولى", 1), ("الأول", 1), ("الثانية", 2), ("الثالثة", 3), ("الرابعة", 4),
    ("الخامسة", 5), ("السادسة", 6), ("السابعة", 7), ("الثامنة", 8), ("التاسعة", 9),
    ("العاشرة", 10), ("الحادية عشرة", 11), ("الثانية عشرة", 12), ("الثالثة عشرة", 13),
    ("الرابعة عشرة", 14), ("الخامسة عشرة", 15), ("السادسة عشرة", 16), ("السابعة عشرة", 17),
    ("الثامنة عشرة", 18), ("التاسعة عشرة", 19), ("العشرون", 20),
]

_WORKER_DOC_CACHE: dict[str, pymupdf.Document] = {}


def _get_doc(pdf_path: str) -> pymupdf.Document:
    doc = _WORKER_DOC_CACHE.get(pdf_path)
    if doc is None:
        doc = pymupdf.open(pdf_path)
        _WORKER_DOC_CACHE[pdf_path] = doc
    return doc


def clean_ocr_text(raw: str) -> str:
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = BIDI_CTRL_RE.sub("", text)
    lines = [ln.rstrip() for ln in text.split("\n")]
    text = "\n".join(lines).strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def pad_gray_image(arr: np.ndarray, pad: int = 28) -> Image.Image:
    im = Image.fromarray(arr, mode="L")
    out = Image.new("L", (im.width + 2 * pad, im.height + 2 * pad), 255)
    out.paste(im, (pad, pad))
    return out


def resolve_tessdata_dir() -> str:
    if (DEFAULT_TESSDATA / "ara.traineddata").exists():
        return str(DEFAULT_TESSDATA)
    return str(FALLBACK_TESSDATA)


def run_tesseract(
    arr: np.ndarray,
    tessdata_dir: str,
    lang: str = "ara",
    psm: str = "6",
    extra_args: list[str] | None = None,
) -> str:
    if arr.size == 0 or arr.shape[0] < 8 or arr.shape[1] < 8:
        return ""
    buf = io.BytesIO()
    pad_gray_image(arr).save(buf, format="PNG")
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
    if extra_args:
        cmd.extend(extra_args)
    env = os.environ.copy()
    env["OMP_THREAD_LIMIT"] = "1"
    proc = subprocess.run(cmd, input=buf.getvalue(), capture_output=True, env=env, check=False)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"Tesseract failed (rc={proc.returncode}): {err}")
    return clean_ocr_text(proc.stdout.decode("utf-8", errors="replace"))


# ==============================================================================
# 1. الفصل الهندسي الدقيق لصفحة طبعة مكتبة الرشد
# ==============================================================================


def detect_page_geometry(gray: np.ndarray) -> dict[str, Any]:
    """
    يكتشف هندسياً:
    - `header_y`: الخط الأفقي أسفل الترويسة العلوية (`y < 0.095 * h`)
    - `footnote_y`: الخط الفاصل بين المتن والحواشي (`y > 0.105 * h` وممتد يميناً)
    - `footer_y`: بداية شريط رقم الصفحة المطبوع أسفل الوسط
    - `has_left_continuation_eq`: هل توجد علامة `=` في الهامش الأيسر لآخر سطر في الحواشي
    """
    h, w = gray.shape
    dark = gray < 175
    band_half = max(3, int(round(h * 0.0032)))

    header_y: int | None = None
    footnote_y: int | None = None

    for y in range(int(h * 0.03), int(h * 0.92)):
        band = dark[max(0, y - band_half) : min(h, y + band_half + 1)].any(axis=0)
        xs = np.where(band)[0]
        if len(xs) < w * 0.18:
            continue
        splits = np.where(np.diff(xs) > max(4, int(w * 0.007)))[0]
        starts = np.r_[0, splits + 1]
        ends = np.r_[splits, len(xs) - 1]
        best_i = int(np.argmax(ends - starts))
        x0, x1 = int(xs[starts[best_i]]), int(xs[ends[best_i]])
        run_len = x1 - x0
        if run_len >= w * 0.20:
            vwin = max(8, int(round(h * 0.008)))
            win = dark[max(0, y - vwin) : min(h, y + vwin + 1), x0:x1]
            # Thin horizontal rule vs text line
            if float(np.median(win.sum(axis=0))) <= max(5.0, h * 0.0035):
                rel_y = y / h
                if rel_y < 0.095:
                    if header_y is None:
                        header_y = y
                elif rel_y > 0.105 and x1 > w * 0.72:
                    if footnote_y is None:
                        footnote_y = y

    # Detect bottom printed page number strip (centered in x=[0.35w..0.65w], y >= 0.91h)
    footer_y = int(h * 0.942)
    row_has_ink = dark[:, int(w * 0.08) : int(w * 0.92)].sum(axis=1) > 4
    # Walk upwards from bottom margin to find the isolated centered page-number ink block
    y_bot = int(h * 0.985)
    while y_bot > int(h * 0.90) and not row_has_ink[y_bot]:
        y_bot -= 1
    if y_bot > int(h * 0.91):
        y_top = y_bot
        while y_top > int(h * 0.89) and row_has_ink[y_top]:
            y_top -= 1
        # Check if this bottom ink block is narrow and centered (a page number)
        ink_xs = np.where(dark[y_top : y_bot + 1, :].any(axis=0))[0]
        if len(ink_xs) > 0 and (ink_xs[-1] - ink_xs[0]) < w * 0.22 and ink_xs[0] > w * 0.30 and ink_xs[-1] < w * 0.70:
            footer_y = max(int(h * 0.90), y_top - 4)

    # Check left-margin `=` continuation glyph on bottom line of footnote area
    has_left_eq = False
    if footnote_y is not None and footer_y - footnote_y > 40:
        fn_bottom = dark[max(footnote_y + 10, footer_y - int(h * 0.045)) : footer_y - 2, int(w * 0.01) : int(w * 0.065)]
        ink_px = int(fn_bottom.sum())
        if 12 <= ink_px <= 260:
            has_left_eq = True

    return {
        "width": w,
        "height": h,
        "header_y": header_y,
        "footnote_y": footnote_y,
        "footer_y": footer_y,
        "has_left_continuation_eq": has_left_eq,
    }


def parse_footnote_blocks(raw_fn_text: str, has_left_eq: bool) -> list[dict[str, Any]]:
    """تفكيك نص منطقة الحواشي إلى قائمة حواشٍ مرقمة مع كشف التكملة من السابقة وإلى التالية."""
    text = raw_fn_text.strip()
    if not text:
        return []

    # Normalize Arabic-Indic digits inside footnote start markers at line start: (١) or ١) or (1)
    marker_re = re.compile(
        r"(?m)^[\s\-\•\*]*[\(\[]?\s*([٠-٩0-9]{1,2})\s*[\)\]]\s*"
    )
    matches = list(marker_re.finditer(text))
    items: list[dict[str, Any]] = []

    if not matches:
        # Entire footnote region is continuation from previous page
        cleaned = re.sub(r"^\s*=\s*", "", text)
        cont_next = has_left_eq or bool(re.search(r"=\s*$", cleaned))
        cleaned = re.sub(r"\s*=\s*$", "", cleaned).strip()
        if cleaned:
            items.append(
                {
                    "num": 0,
                    "text": cleaned,
                    "is_continuation_from_prev": True,
                    "continues_to_next": cont_next,
                }
            )
        return items

    # Text before first numbered footnote -> continuation from previous page
    pre = text[: matches[0].start()].strip()
    pre = re.sub(r"^\s*=\s*", "", pre).strip()
    if pre:
        items.append(
            {
                "num": 0,
                "text": pre,
                "is_continuation_from_prev": True,
                "continues_to_next": False,
            }
        )

    for idx, m in enumerate(matches):
        num = int(m.group(1).translate(DIGIT_TO_ASCII))
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        body = re.sub(r"\s*\n\s*", " ", body).strip()
        cont_next = False
        if idx == len(matches) - 1:
            if has_left_eq or re.search(r"=\s*$", body):
                cont_next = True
            body = re.sub(r"\s*=\s*$", "", body).strip()
        items.append(
            {
                "num": num,
                "text": body,
                "is_continuation_from_prev": False,
                "continues_to_next": cont_next,
            }
        )
    return items


def convert_matn_markers(matn_text: str, max_fn_num: int) -> str:
    """
    تحويل علامات الإحالة داخل المتن مثل (١) أو (2) إلى [[fn:N]]
    مع حماية ترقيم الفروع مثل `١ - ومنها:` أو `١٠ - ومنها:`.
    """
    upper = max(max_fn_num, 18)

    def repl(m: re.Match) -> str:
        n = int(m.group(1).translate(DIGIT_TO_ASCII))
        if 1 <= n <= upper:
            return f"[[fn:{n}]]"
        return m.group(0)

    # Match parenthesized footnote numbers like (١), ( ١ ), (12)
    out = re.sub(r"\(\s*([٠-٩0-9]{1,2})\s*\)", repl, matn_text)
    return out


def detect_qaida_header(running_header: str, matn_text: str) -> tuple[str, bool, int | None, str]:
    """تصنيف الصفحة واكتشاف بداية قاعدة جديدة من الترويسة وبداية المتن."""
    hdr = running_header.strip()
    if "مقدمة المؤلف" in hdr:
        return "intro_author", False, None, ""
    if "الفوائد" in hdr:
        starts = bool(re.search(r"(?:^|\n)\s*الفوائد", matn_text))
        return "fawaid", starts, None, ("الفوائد" if starts else "")

    # Detect new Qaida title at top of Matn
    first_lines = "\n".join(matn_text.splitlines()[:3])
    m_q = re.search(
        r"(?:^|\n)\s*(\[?ال\]?\s*قاعدة\s+\[?[^\n\.\:]{2,30}\]?)",
        first_lines,
    )
    if m_q:
        title = m_q.group(1).strip()
        q_num = None
        for ord_word, val in ORDINAL_QAIDA_MAP:
            if ord_word in title:
                q_num = val
                break
        return "qaida", True, q_num, title

    if "القاعدة" in hdr:
        return "qaida", False, None, ""
    if not matn_text.strip():
        return "front_matter", False, None, ""
    return "qaida", False, None, ""


def ocr_single_page_local(args_tuple: tuple[str, int, int, str]) -> dict[str, Any]:
    """استخراج هندسي + Tesseract محلي لصفحة واحدة."""
    pdf_path, pdf_page_num, dpi, tessdata_dir = args_tuple
    doc = _get_doc(pdf_path)
    page = doc.load_page(pdf_page_num - 1)
    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
    gray = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width).copy()

    geom = detect_page_geometry(gray)
    h, w = geom["height"], geom["width"]
    hy = geom["header_y"] if geom["header_y"] is not None else int(h * 0.065)
    fy = geom["footnote_y"]
    bot_y = geom["footer_y"]

    pad_rule = max(5, int(round(h * 0.004)))
    header_crop = gray[max(0, int(h * 0.01)) : max(10, hy - pad_rule), :]
    if fy is not None:
        matn_crop = gray[hy + pad_rule : max(hy + pad_rule + 10, fy - pad_rule), :]
        fn_crop = gray[fy + pad_rule : max(fy + pad_rule + 10, bot_y - 2), :]
    else:
        matn_crop = gray[hy + pad_rule : max(hy + pad_rule + 10, bot_y - 2), :]
        fn_crop = np.empty((0, 0), dtype=np.uint8)
    page_num_crop = gray[bot_y : min(h, int(h * 0.99)), int(w * 0.30) : int(w * 0.70)]

    header_txt = run_tesseract(header_crop, tessdata_dir, lang="ara", psm="6")
    header_txt = re.sub(r"\s+", " ", header_txt).strip()
    matn_raw = run_tesseract(matn_crop, tessdata_dir, lang="ara", psm="6")
    fn_raw = run_tesseract(fn_crop, tessdata_dir, lang="ara", psm="6") if fn_crop.size else ""
    pnum_raw = run_tesseract(page_num_crop, tessdata_dir, lang="ara", psm="7")

    pnum_digits = re.findall(r"[٠-٩0-9]+", pnum_raw)
    printed_page: int | None = None
    if pnum_digits:
        try:
            printed_page = int(pnum_digits[0].translate(DIGIT_TO_ASCII))
        except ValueError:
            printed_page = None
    if printed_page is None or abs(printed_page - pdf_page_num) > 25:
        printed_page = pdf_page_num

    footnotes = parse_footnote_blocks(fn_raw, geom["has_left_continuation_eq"])
    max_fn_num = max((f["num"] for f in footnotes if f["num"] > 0), default=0)
    matn_text = convert_matn_markers(matn_raw, max_fn_num)
    sec_type, starts_new, q_num, q_title = detect_qaida_header(header_txt, matn_text)

    return {
        "pdf_page": pdf_page_num,
        "printed_page": printed_page,
        "running_header": header_txt,
        "section_type": sec_type,
        "starts_new_qaida": starts_new,
        "new_qaida_number": q_num,
        "new_qaida_title": q_title,
        "matn_text": matn_text,
        "footnotes": footnotes,
        "source_method": "local_geometric_tesseract",
        "geometry": {
            "header_y_ratio": round(hy / h, 4),
            "footnote_y_ratio": round(fy / h, 4) if fy is not None else None,
            "footer_y_ratio": round(bot_y / h, 4),
            "has_left_continuation_eq": geom["has_left_continuation_eq"],
        },
    }


# ==============================================================================
# 2. تجميع الكتاب وبوابات التدقيق الصارمة (المستودع + الحواشي + القرآن + N-gram)
# ==============================================================================


def load_lexicon() -> set[str]:
    if not LEXICON_PATH.exists():
        return set()
    data = json.loads(LEXICON_PATH.read_text(encoding="utf-8"))
    # Include both exact forms (freq >= 2) and normalized forms
    vocab: set[str] = set()
    for w, c in data.items():
        if c >= 2:
            vocab.add(w)
            vocab.add(norm_word(w))
    return vocab


def load_contextual_lm() -> ContextualLM:
    if not LM_OUT.exists():
        build_lm()
    return ContextualLM(LM_OUT)


def build_and_audit_book(
    pages: list[dict[str, Any]],
    source_title: str,
    batch_label: str | None = None,
    part: str = "main",
) -> tuple[dict[str, Any], str, dict[str, Any]]:
    """
    يدمج الحواشي الممتدة عبر الصفحات، ويربط [[fn:p{page}_{N}]] (أو [[fn:intro_p{page}_{N}]] لمقدمة التحقيق)،
    ويشغّل بوابات التدقيق الأربع (تطابق الحواشي + القرآن الكريم + N-gram/المعجم + تسلسل الصفحات والفروع).
    """
    is_study_intro = part == "study_intro"
    fn_prefix = "intro_p" if is_study_intro else "p"
    pages = sorted(copy.deepcopy(pages), key=lambda x: int(x["pdf_page"]))

    # --- الخطوة أ: دمج الحواشي الممتدة عبر الصفحات (=) ---
    last_fn_ref: dict[str, Any] | None = None
    merged_continuations: list[dict[str, Any]] = []
    orphan_continuations: list[dict[str, Any]] = []

    for p in pages:
        cleaned_fns = []
        for fn in p.get("footnotes", []):
            fn_text = re.sub(r"^\s*=\s*", "", fn["text"])
            fn_text = re.sub(r"\s*=\s*$", "", fn_text).strip()
            fn["text"] = fn_text
            if fn.get("is_continuation_from_prev"):
                if last_fn_ref is not None:
                    last_fn_ref["text"] = (
                        last_fn_ref["text"].rstrip() + " " + fn["text"].lstrip()
                    ).strip()
                    last_fn_ref["continues_to_next"] = fn.get("continues_to_next", False)
                    merged_continuations.append(
                        {
                            "from_pdf_page": last_fn_ref.get("_origin_pdf_page"),
                            "to_pdf_page": p["pdf_page"],
                            "fn_num": last_fn_ref.get("num"),
                        }
                    )
                else:
                    orphan_continuations.append(
                        {"pdf_page": p["pdf_page"], "snippet": fn_text[:80]}
                    )
            else:
                fn["_origin_pdf_page"] = p["pdf_page"]
                cleaned_fns.append(fn)
                last_fn_ref = fn
        p["footnotes"] = cleaned_fns
        if cleaned_fns and not cleaned_fns[-1].get("continues_to_next"):
            last_fn_ref = None

    # --- الخطوة ب: تجميع الأقسام والقواعد وربط الحواشي التفاعلية ---
    sections: list[dict[str, Any]] = []
    intro_sec_counter = 0
    if is_study_intro:
        current_section: dict[str, Any] | None = None
    else:
        current_section = {
            "id": "intro",
            "book_part": "main_text",
            "type": "intro_author",
            "number": 0,
            "title": "مقدمة المؤلف",
            "printed_pages": [],
            "paragraphs": [],
            "footnotes": {},
        }

    footnote_mismatches: list[dict[str, Any]] = []
    unconverted_markers: list[dict[str, Any]] = []
    total_footnotes = 0

    for p in pages:
        sec_type = p.get("section_type", "intro_editor" if is_study_intro else "qaida")
        if sec_type == "front_matter":
            continue

        printed_p = p.get("printed_page") or p["pdf_page"]

        should_start_new = (
            current_section is None
            or p.get("starts_new_qaida")
            or (not is_study_intro and sec_type == "fawaid" and current_section["type"] != "fawaid")
        )
        if should_start_new:
            if current_section is not None and current_section["paragraphs"]:
                sections.append(current_section)
            q_num = p.get("new_qaida_number")
            if is_study_intro:
                intro_sec_counter += 1
                num_val = int(q_num) if q_num is not None else intro_sec_counter
                sec_id = f"intro_{num_val:02d}"
                q_title = p.get("new_qaida_title") or f"مبحث الدراسة {num_val}"
                bpart = "study_intro"
                sec_num = num_val
            else:
                q_title = p.get("new_qaida_title") or (
                    f"القاعدة {q_num}"
                    if q_num
                    else ("الفوائد الملحقة بآخر القواعد" if sec_type == "fawaid" else "قسم")
                )
                sec_id = f"qaida_{q_num:02d}" if q_num else f"{sec_type}_{printed_p}"
                bpart = "general_indices" if sec_type == "index" else "main_text"
                sec_num = q_num
            current_section = {
                "id": sec_id,
                "book_part": bpart,
                "type": sec_type,
                "number": sec_num,
                "title": q_title,
                "printed_pages": [],
                "paragraphs": [],
                "footnotes": {},
            }

        assert current_section is not None
        if printed_p not in current_section["printed_pages"]:
            current_section["printed_pages"].append(printed_p)

        matn = p.get("matn_text", "").strip()
        page_fns = p.get("footnotes", [])

        # Check stray unconverted (١) or (1) inside matn (skip backmatter/study index tables)
        if sec_type not in ("index", "intro_index"):
            max_page_fn = max(
                (int(fn["num"]) for fn in page_fns if 0 < int(fn["num"]) < 900),
                default=0,
            )
            stray_parens = []
            for m_sp in re.finditer(r"\(\s*([٠-٩0-9]{1,2})\s*\)", matn):
                val = int(m_sp.group(1).translate(DIGIT_TO_ASCII))
                before = matn[max(0, m_sp.start() - 18) : m_sp.start()]
                if re.search(r"[:：]\s*$|(?:رقم|نمرة|سنة|بـ|الورقة|ورقة|صفحة|لوحة|اللوحة|قاعدة|عدد)\s*$", before):
                    continue
                if max_page_fn > 0 and 1 <= val <= max_page_fn:
                    stray_parens.append(m_sp.group(0))
            if stray_parens:
                unconverted_markers.append(
                    {"pdf_page": p["pdf_page"], "printed_page": printed_p, "markers": stray_parens}
                )

        fn_map_on_page: dict[int, str] = {}
        for fn in page_fns:
            n = int(fn["num"])
            gid = f"{fn_prefix}{printed_p}_{n}"
            fn_map_on_page[n] = gid
            current_section["footnotes"][gid] = {
                "id": gid,
                "num_in_page": n,
                "printed_page": printed_p,
                "text": fn["text"].strip(),
            }
            total_footnotes += 1

        referenced_nums: set[int] = set()

        def replace_marker(match: re.Match) -> str:
            n = int(match.group(1))
            referenced_nums.add(n)
            gid = fn_map_on_page.get(n, f"{fn_prefix}{printed_p}_{n}_MISSING")
            return f"[[fn:{gid}]]"

        linked_matn = re.sub(r"\[\[fn:(\d+)\]\]", replace_marker, matn)

        defined_nums = set(fn_map_on_page.keys())
        missing_in_footnotes = sorted(referenced_nums - defined_nums)
        orphan_footnotes = sorted(defined_nums - referenced_nums)
        if missing_in_footnotes or orphan_footnotes:
            footnote_mismatches.append(
                {
                    "pdf_page": p["pdf_page"],
                    "printed_page": printed_p,
                    "missing_footnotes_for_markers": missing_in_footnotes,
                    "unreferenced_footnotes": orphan_footnotes,
                }
            )

        if linked_matn:
            current_section["paragraphs"].append(
                {
                    "printed_page": printed_p,
                    "pdf_page": p["pdf_page"],
                    "text": linked_matn,
                }
            )

    if current_section is not None and current_section["paragraphs"]:
        sections.append(current_section)

    # --- الخطوة ج: تشغيل بوابات التدقيق الصارمة من المستودع ---
    q_restorer = QuranVerseRestorer()
    lm = load_contextual_lm()
    lex_vocab = load_lexicon()

    quran_issues: list[dict[str, Any]] = []
    quran_quotes_verified = 0
    ngram_anomalies: list[dict[str, Any]] = []
    surface_defects: list[dict[str, Any]] = []
    oov_suspects_by_page: dict[int, list[str]] = {}
    branch_sequence_checks: list[dict[str, Any]] = []

    for sec in sections:
        is_index_sec = sec.get("type") in ("index", "intro_index")
        # Track numbered branches (`١ - ...`, `٣٤ - ...`, ...) inside each Qaida
        if not is_index_sec:
            branch_nums: list[tuple[int, int]] = []
            for para in sec["paragraphs"]:
                pno = para["pdf_page"]
                txt = para["text"]
                for m_br in re.finditer(r"(?:^|\n)\s*([٠-٩0-9]{1,3})\s*[-–—]\s*\S", txt):
                    branch_nums.append((pno, int(m_br.group(1).translate(DIGIT_TO_ASCII))))
            if branch_nums:
                gaps = []
                for i in range(1, len(branch_nums)):
                    prev_p, prev_n = branch_nums[i - 1]
                    cur_p, cur_n = branch_nums[i]
                    if cur_n != prev_n + 1:
                        gaps.append(
                            {"prev": [prev_p, prev_n], "curr": [cur_p, cur_n]}
                        )
                branch_sequence_checks.append(
                    {
                        "section_id": sec["id"],
                        "title": sec["title"],
                        "branches_found": len(branch_nums),
                        "first_num": branch_nums[0][1],
                        "last_num": branch_nums[-1][1],
                        "sequence_gaps": gaps,
                    }
                )

            # Check guillemets «...» balance across the entire section's continuous Matn
            sec_matn_full = "\n".join(para["text"] for para in sec["paragraphs"])
            sec_matn_no_q = re.sub(r"﴿[^﴾]+﴾", " ", sec_matn_full)
            if sec_matn_no_q.count("«") != sec_matn_no_q.count("»"):
                surface_defects.append(
                    {
                        "pdf_page": sec["paragraphs"][0]["pdf_page"],
                        "loc": f"section:{sec['id']}:matn",
                        "type": "unbalanced_guillemets",
                        "snippet": f"open={sec_matn_no_q.count('«')}, close={sec_matn_no_q.count('»')}",
                    }
                )

        # Audit paragraphs & footnotes with Gates 2 and 3
        blocks: list[tuple[int, str, str]] = [
            (para["pdf_page"], "matn", para["text"]) for para in sec["paragraphs"]
        ] + [
            (fn["printed_page"], f"fn:{gid}", fn["text"])
            for gid, fn in sec["footnotes"].items()
        ]
        for pno, loc, blk in blocks:
            clean_blk = re.sub(r"\[\[fn:[^\]]+\]\]", "", blk)

            # Gate 2: Noble Qur'an Mus'haf audit (skip ellipsized backmatter index quotes)
            if not is_index_sec:
                q_hits = re.findall(r"﴿[^﴾]+﴾", clean_blk)
                quran_quotes_verified += len(q_hits)
                for qerr in q_restorer.audit_text(clean_blk):
                    quran_issues.append({"pdf_page": pno, "loc": loc, **qerr})

            # Gate 3A: Contextual N-gram LM anomalies (skip tabular backmatter indices)
            if not is_index_sec:
                for anom in lm.scan_contextual_anomalies(clean_blk):
                    if anom["kind"] == "stray_single_char":
                        w = anom["word"]
                        # Ignore legitimate manuscript sigla `(ك)`, `(د)`, `(س)`, `(ظ)` and list letters `(أ)`, `(ب)`, `(جـ)`
                        if re.search(rf"[\(\[]\s*{re.escape(w)}\s*[\)\]]", clean_blk):
                            continue
                        # Ignore legitimate scholarly abbreviations: `د/`, `كـ`, `ت 803`, `ط 1`, manuscript folio `ق ١٢ أ/ب`, shelfmark `٥٧٦ ف`
                        if w == "د" and re.search(r"(?:^|\s)د\s*/", clean_blk):
                            continue
                        if w == "ك" and re.search(r"(?:^|\s)كـ", clean_blk):
                            continue
                        if w in ("ت", "ط", "ق", "ب", "ح", "ل") and re.search(rf"(?:^|\s|\[){re.escape(w)}\s*[\(\[]?[٠-٩0-9]", clean_blk):
                            continue
                        if w in ("أ", "ب") and re.search(r"(?:^|\s|\()ق\s*[٠-٩0-9]+|[٠-٩0-9]+\s*[أب](?:\s|[\،\.\)\-]|$)", clean_blk):
                            continue
                        if w == "ف" and re.search(r"[٠-٩0-9]+\s*ف(?:\s|[\،\.\)]|$)", clean_blk):
                            continue
                    ngram_anomalies.append({"pdf_page": pno, "loc": loc, **anom})

            # Gate 3B: Surface OCR corruption patterns (strip Quran spans, '* * *' dividers, leading '* ' bullets, and Part 2 '(*)' folio markers)
            no_q = re.sub(r"﴿[^﴾]+﴾", " ", clean_blk)
            no_q = re.sub(r"(?m)^\s*\*\s*\*\s*\*\s*$", "", no_q)
            no_q = re.sub(r"(?m)^\s*\*\s+", "", no_q)
            no_q = re.sub(r"\(\*{1,3}\)", "", no_q)
            if is_index_sec:
                no_q = no_q.replace("|", " ")
            for m_asc in STRAY_ASCII_RE.finditer(no_q):
                surface_defects.append(
                    {
                        "pdf_page": pno,
                        "loc": loc,
                        "type": "stray_ascii",
                        "match": m_asc.group(0),
                        "snippet": no_q[max(0, m_asc.start() - 20) : m_asc.end() + 20],
                    }
                )
            for m_rep in REPEAT_AR_RE.finditer(no_q):
                # Skip legitimate `الله` / `اللهم` / `لله`
                tok_lo = max(0, m_rep.start() - 5)
                tok_hi = min(len(no_q), m_rep.end() + 5)
                if "لله" in no_q[tok_lo:tok_hi]:
                    continue
                surface_defects.append(
                    {
                        "pdf_page": pno,
                        "loc": loc,
                        "type": "repeat_arabic_char",
                        "match": m_rep.group(0),
                        "snippet": no_q[max(0, m_rep.start() - 20) : m_rep.end() + 20],
                    }
                )
            if loc.startswith("fn:") and no_q.count("«") != no_q.count("»"):
                surface_defects.append(
                    {
                        "pdf_page": pno,
                        "loc": loc,
                        "type": "unbalanced_guillemets",
                        "snippet": no_q[:100],
                    }
                )

            # Gate 3C: Encyclopedia Lexicon OOV check (for OCR draft pages)
            if lex_vocab:
                plain = DIAC_RE.sub("", no_q)
                oov_here = []
                for w in AR_WORD_RE.findall(plain):
                    if len(w) >= 4 and w not in lex_vocab and norm_word(w) not in lex_vocab:
                        oov_here.append(w)
                if oov_here:
                    oov_suspects_by_page.setdefault(pno, []).extend(oov_here)

    # Page sequence & verification coverage
    pdf_nums = [int(p["pdf_page"]) for p in pages]
    missing_pdf_pages: list[int] = []
    if pdf_nums:
        expected = set(range(min(pdf_nums), max(pdf_nums) + 1))
        missing_pdf_pages = sorted(expected - set(pdf_nums))

    method_counts = Counter(p.get("source_method", "unknown") for p in pages)
    flagged_pages = sorted(
        {x["pdf_page"] for x in footnote_mismatches}
        | {x["pdf_page"] for x in unconverted_markers}
        | {x["pdf_page"] for x in quran_issues}
        | {x["pdf_page"] for x in ngram_anomalies}
        | {x["pdf_page"] for x in surface_defects}
        | {x["pdf_page"] for x in orphan_continuations}
    )

    book_json = {
        "meta": {
            "title": (
                "مقدمة التحقيق وقسم الدراسة — القواعد والفوائد الأصولية لابن اللحام"
                if is_study_intro
                else "القواعد والفوائد الأصولية وما يتعلق بها من الأحكام الفرعية"
            ),
            "book_part": "study_intro" if is_study_intro else "main_and_indices",
            "author": "أبو الحسن علاء الدين علي بن محمد بن عباس البعلي الحنبلي المعروف بابن اللحام (ت 803هـ)",
            "edition": "مكتبة الرشد – الرياض، الطبعة الأولى، 1423هـ / 2002م",
            "editors": (
                "د. عايض بن عبد الله بن عبد العزيز آل عزيز الشهراني (قسم الدراسة والتحقيق ق1–ق37)"
                if is_study_intro
                else "د. عايض بن عبد الله الشهراني (ق1–ق37)، وناصر بن عثمان الغامدي (ق38–آخر الكتاب)"
            ),
            "source_file": source_title,
            "pipeline": "local_geometric_extraction_with_vision_verification",
            "total_pages_processed": len(pages),
            "total_sections": len(sections),
            "total_footnotes": total_footnotes,
            "interactive_marker_syntax": (
                "[[fn:intro_p{printed_page}_{num}]]"
                if is_study_intro
                else "[[fn:p{printed_page}_{num}]]"
            ),
        },
        "sections": sections,
    }

    # --- الخطوة د: توليد Markdown للمراجعة ---
    md_lines = [
        f"# {book_json['meta']['title']}",
        f"**المؤلف:** {book_json['meta']['author']}  ",
        f"**الطبعة المعتمدة:** {book_json['meta']['edition']}  ",
        f"**التحقيق:** {book_json['meta']['editors']}\n",
        "---\n",
    ]
    for sec in sections:
        md_lines.append(f"## {sec['title']}\n")
        for para in sec["paragraphs"]:
            md_lines.append(f"*(ص {para['printed_page']})* {para['text']}\n")
        if sec["footnotes"]:
            md_lines.append("### الحواشي:")
            for gid, fn in sec["footnotes"].items():
                md_lines.append(
                    f"- **[{gid}]** *(ص {fn['printed_page']}، حاشية {fn['num_in_page']})*: {fn['text']}"
                )
            md_lines.append("")
        md_lines.append("---\n")

    qa_report: dict[str, Any] = {
        "batch": batch_label or f"pages_{min(pdf_nums)}_{max(pdf_nums)}" if pdf_nums else "empty",
        "book_part": "study_intro" if is_study_intro else "main_and_indices",
        "total_pages_processed": len(pages),
        "page_range": [min(pdf_nums), max(pdf_nums)] if pdf_nums else [],
        "missing_pdf_pages_in_range": missing_pdf_pages,
        "source_methods": dict(method_counts),
        "total_sections": len(sections),
        "total_footnotes": total_footnotes,
        "cross_page_continuations_merged": len(merged_continuations),
        "orphan_continuations": orphan_continuations,
        "gate1_footnote_parity": {
            "pages_with_footnote_mismatch": len(footnote_mismatches),
            "unconverted_markers_count": len(unconverted_markers),
            "mismatches": footnote_mismatches,
            "unconverted_markers": unconverted_markers,
            "branch_sequence_checks": branch_sequence_checks,
        },
        "gate2_quran_audit": {
            "quran_quotes_found": quran_quotes_verified,
            "quran_issues_count": len(quran_issues),
            "issues": quran_issues,
        },
        "gate3_ngram_and_lexical_audit": {
            "ngram_anomalies_count": len(ngram_anomalies),
            "surface_defects_count": len(surface_defects),
            "ngram_anomalies": ngram_anomalies[:100],
            "surface_defects": surface_defects[:100],
            "pages_with_oov_tokens": len(oov_suspects_by_page),
        },
        "visual_review_queue": flagged_pages,
        # Backwards-compatible summary fields
        "pages_with_footnote_mismatch": len(footnote_mismatches),
        "issues": footnote_mismatches,
    }
    return book_json, "\n".join(md_lines), qa_report


def build_unified_book(
    intro_pages: list[dict[str, Any]],
    main_pages: list[dict[str, Any]],
    intro_source: str,
    main_source: str,
) -> tuple[dict[str, Any], str, dict[str, Any], dict[str, Any], str, dict[str, Any]]:
    """
    يبني النسخة الموحدة الكاملة للكتاب (مقدمة التحقيق والدراسة + المتن المحقق + الفهارس العامة)
    بمعرفات حواشٍ غير متصادمة ([[fn:intro_p...]] للمقدمة و[[fn:p...]] للمتن) وفهرس manifest علوي.
    """
    intro_json, intro_md, intro_qa = build_and_audit_book(
        intro_pages, intro_source, batch_label="study_intro_complete", part="study_intro"
    )
    main_json, _main_md, main_qa = build_and_audit_book(
        main_pages, main_source, batch_label="main_and_indices_complete", part="main"
    )

    intro_secs = intro_json["sections"]
    main_text_secs = [s for s in main_json["sections"] if s.get("book_part") == "main_text"]
    index_secs = [s for s in main_json["sections"] if s.get("book_part") == "general_indices"]
    all_sections = intro_secs + main_text_secs + index_secs

    # Guarantee zero footnote ID collisions across all sections
    seen_fn_ids: set[str] = set()
    collisions: list[str] = []
    for sec in all_sections:
        for gid in sec["footnotes"]:
            if gid in seen_fn_ids:
                collisions.append(gid)
            seen_fn_ids.add(gid)

    def _part_manifest(
        part_name: str,
        label_ar: str,
        secs: list[dict[str, Any]],
        pdf_pages_count: int,
        pdf_range: list[int],
        source_file: str,
        marker_syntax: str,
    ) -> dict[str, Any]:
        fn_cnt = sum(len(s["footnotes"]) for s in secs)
        all_pp = [p for s in secs for p in s["printed_pages"]]
        return {
            "book_part": part_name,
            "title_ar": label_ar,
            "source_file": source_file,
            "pdf_pages_count": pdf_pages_count,
            "pdf_page_range": pdf_range,
            "printed_page_range": [min(all_pp), max(all_pp)] if all_pp else [],
            "sections_count": len(secs),
            "section_id_range": [secs[0]["id"], secs[-1]["id"]] if secs else [],
            "footnotes_count": fn_cnt,
            "interactive_marker_syntax": marker_syntax,
        }

    main_text_pdf_count = sum(1 for p in main_pages if int(p["pdf_page"]) <= 1202)
    indices_pdf_count = sum(1 for p in main_pages if int(p["pdf_page"]) > 1202)

    manifest = {
        "edition_total_pdf_pages": len(intro_pages) + len(main_pages),
        "total_sections": len(all_sections),
        "total_footnotes": intro_qa["total_footnotes"] + main_qa["total_footnotes"],
        "footnote_id_collisions": len(collisions),
        "parts": [
            _part_manifest(
                "study_intro",
                "القسم الدراسي ومقدمة التحقيق ومنهجه",
                intro_secs,
                len(intro_pages),
                [1, len(intro_pages)],
                intro_source,
                "[[fn:intro_p{printed_page}_{num}]]",
            ),
            _part_manifest(
                "main_text",
                "القسم التحقيقي (مقدمة المؤلف + القواعد 1–66 + الفوائد الثلاث)",
                main_text_secs,
                main_text_pdf_count,
                [1, 1202],
                main_source,
                "[[fn:p{printed_page}_{num}]]",
            ),
            _part_manifest(
                "general_indices",
                "الفهارس العامة (أ–ي)",
                index_secs,
                indices_pdf_count,
                [1203, 1412],
                main_source,
                "none",
            ),
        ],
    }

    unified_json = {
        "meta": {
            "title": "القواعد والفوائد الأصولية وما يتعلق بها من الأحكام الفرعية (طبعة مكتبة الرشد كاملة: الدراسة والتحقيق والفهارس)",
            "author": "أبو الحسن علاء الدين علي بن محمد بن عباس البعلي الحنبلي المعروف بابن اللحام (ت 803هـ)",
            "edition": "مكتبة الرشد – الرياض، الطبعة الأولى، 1423هـ / 2002م",
            "editors": "د. عايض بن عبد الله الشهراني (قسم الدراسة وق1–ق37)، وناصر بن عثمان الغامدي (ق38–آخر الكتاب)",
            "source_files": [intro_source, main_source],
            "pipeline": "local_geometric_extraction_with_vision_verification",
            "total_pages_processed": len(intro_pages) + len(main_pages),
            "total_sections": len(all_sections),
            "total_footnotes": intro_qa["total_footnotes"] + main_qa["total_footnotes"],
            "interactive_marker_syntax": {
                "study_intro": "[[fn:intro_p{printed_page}_{num}]]",
                "main_text": "[[fn:p{printed_page}_{num}]]",
            },
        },
        "manifest": manifest,
        "sections": all_sections,
    }

    # Unified Markdown with clear part dividers
    part_headers = {
        "study_intro": "# أولاً: مقدمة التحقيق وقسم الدراسة",
        "main_text": "# ثانياً: القسم التحقيقي — متن كتاب القواعد والفوائد الأصولية",
        "general_indices": "# ثالثاً: الفهارس العامة",
    }
    md_lines = [
        f"# {unified_json['meta']['title']}",
        f"**المؤلف:** {unified_json['meta']['author']}  ",
        f"**الطبعة المعتمدة:** {unified_json['meta']['edition']}  ",
        f"**التحقيق:** {unified_json['meta']['editors']}  ",
        f"**إجمالي الصفحات:** {unified_json['meta']['total_pages_processed']} صفحة "
        f"({len(intro_pages)} دراسة + {main_text_pdf_count} متن وحواشٍ + {indices_pdf_count} فهارس)  ",
        f"**إجمالي الأقسام:** {len(all_sections)} قسماً | **إجمالي الحواشي التفاعلية:** {unified_json['meta']['total_footnotes']} حاشية\n",
        "---\n",
    ]
    current_part = None
    for sec in all_sections:
        bp = sec.get("book_part")
        if bp != current_part:
            current_part = bp
            md_lines.append(f"{part_headers.get(bp, bp)}\n")
        md_lines.append(f"## {sec['title']}\n")
        for para in sec["paragraphs"]:
            md_lines.append(f"*(ص {para['printed_page']})* {para['text']}\n")
        if sec["footnotes"]:
            md_lines.append("### الحواشي:")
            for gid, fn in sec["footnotes"].items():
                md_lines.append(
                    f"- **[{gid}]** *(ص {fn['printed_page']}، حاشية {fn['num_in_page']})*: {fn['text']}"
                )
            md_lines.append("")
        md_lines.append("---\n")

    unified_qa: dict[str, Any] = {
        "batch": "unified_complete_rushd_edition",
        "total_pages_processed": len(intro_pages) + len(main_pages),
        "total_sections": len(all_sections),
        "total_footnotes": intro_qa["total_footnotes"] + main_qa["total_footnotes"],
        "cross_page_continuations_merged": (
            intro_qa["cross_page_continuations_merged"]
            + main_qa["cross_page_continuations_merged"]
        ),
        "orphan_continuations_count": (
            len(intro_qa["orphan_continuations"]) + len(main_qa["orphan_continuations"])
        ),
        "footnote_id_collisions": len(collisions),
        "gate1_footnote_parity": {
            "pages_with_footnote_mismatch": (
                intro_qa["gate1_footnote_parity"]["pages_with_footnote_mismatch"]
                + main_qa["gate1_footnote_parity"]["pages_with_footnote_mismatch"]
            ),
            "unconverted_markers_count": (
                intro_qa["gate1_footnote_parity"]["unconverted_markers_count"]
                + main_qa["gate1_footnote_parity"]["unconverted_markers_count"]
            ),
        },
        "gate2_quran_audit": {
            "quran_quotes_found": (
                intro_qa["gate2_quran_audit"]["quran_quotes_found"]
                + main_qa["gate2_quran_audit"]["quran_quotes_found"]
            ),
            "quran_issues_count": (
                intro_qa["gate2_quran_audit"]["quran_issues_count"]
                + main_qa["gate2_quran_audit"]["quran_issues_count"]
            ),
        },
        "gate3_ngram_and_lexical_audit": {
            "ngram_anomalies_count": (
                intro_qa["gate3_ngram_and_lexical_audit"]["ngram_anomalies_count"]
                + main_qa["gate3_ngram_and_lexical_audit"]["ngram_anomalies_count"]
            ),
            "surface_defects_count": (
                intro_qa["gate3_ngram_and_lexical_audit"]["surface_defects_count"]
                + main_qa["gate3_ngram_and_lexical_audit"]["surface_defects_count"]
            ),
        },
        "manifest": manifest,
        "parts_qa": {
            "study_intro": intro_qa,
            "main_and_indices": main_qa,
        },
        "pages_with_footnote_mismatch": (
            intro_qa["pages_with_footnote_mismatch"] + main_qa["pages_with_footnote_mismatch"]
        ),
        "issues": intro_qa["issues"] + main_qa["issues"],
    }
    return unified_json, "\n".join(md_lines), unified_qa, intro_json, intro_md, intro_qa


def load_checkpoint(jsonl_path: Path) -> dict[int, dict[str, Any]]:
    done: dict[int, dict[str, Any]] = {}
    if jsonl_path.exists():
        for line in jsonl_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            done[int(rec["pdf_page"])] = rec
    return done


def save_checkpoint(jsonl_path: Path, records: dict[int, dict[str, Any]]) -> None:
    ordered = [records[k] for k in sorted(records.keys())]
    jsonl_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in ordered) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="المسار المحلي الهندسي لتفريغ وتدقيق كتاب القواعد لابن اللحام (طبعة مكتبة الرشد)."
    )
    parser.add_argument("--pdf", required=True, help="مسار ملف PDF لطبعة مكتبة الرشد.")
    parser.add_argument(
        "--intro-pdf",
        default="/tmp/qawaid_lahham/muqaddima_qawaid_ibn_lahham.pdf",
        help="مسار ملف PDF لمقدمة التحقيق (يُستخدم مع --part unified).",
    )
    parser.add_argument(
        "--part",
        choices=["main", "study_intro", "unified"],
        default="main",
        help="الجزء المستهدف: main (المتن والفهارس) أو study_intro (مقدمة التحقيق 166 ص) أو unified (النسخة الموحدة 1,578 ص).",
    )
    parser.add_argument("--out-dir", default="data/qawaid_ibn_lahham", help="مجلد المخرجات.")
    parser.add_argument("--start-page", type=int, default=1, help="بداية الدفعة (1-indexed).")
    parser.add_argument("--end-page", type=int, default=50, help="نهاية الدفعة (0 = نهاية الملف).")
    parser.add_argument("--dpi", type=int, default=300, help="دقة تصيير الصور للـ OCR (الافتراضي 300).")
    parser.add_argument("--workers", type=int, default=4, help="عدد الأنوية المتوازية لـ Tesseract.")
    parser.add_argument("--batch-name", default="", help="اسم تقرير الدفعة الاختياري (مثل batch_01).")
    parser.add_argument(
        "--rebuild-only",
        action="store_true",
        help="إعادة بناء JSON وMarkdown وتقارير بوابات التدقيق فقط من ملف raw_pages.jsonl.",
    )
    parser.add_argument(
        "--render-review-dir",
        default="",
        help="تصدير صور الصفحات كـ PNG للمعاينة البصرية المباشرة عبر View.",
    )
    parser.add_argument(
        "--merge-verified-dir",
        default="",
        help="دمج ملفات JSON المدققة بصرياً (Vision) في مجلد داخل ملف checkpoint قبل البناء والتدقيق.",
    )
    args = parser.parse_args()

    pdf_path = Path(args.pdf)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.part == "unified":
        intro_done = load_checkpoint(out_dir / "intro_raw_pages.jsonl")
        main_done = load_checkpoint(out_dir / "raw_pages.jsonl")
        unified_json, unified_md, unified_qa, intro_json, intro_md, intro_qa = build_unified_book(
            list(intro_done.values()),
            list(main_done.values()),
            Path(args.intro_pdf).name,
            pdf_path.name,
        )
        (out_dir / "qawaid_rushd_intro.json").write_text(
            json.dumps(intro_json, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (out_dir / "qawaid_rushd_intro.md").write_text(intro_md, encoding="utf-8")
        (out_dir / "intro_qa_report.json").write_text(
            json.dumps(intro_qa, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (out_dir / "qawaid_rushd_full.json").write_text(
            json.dumps(unified_json, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (out_dir / "qawaid_rushd_full.md").write_text(unified_md, encoding="utf-8")
        (out_dir / "qa_report.json").write_text(
            json.dumps(unified_qa, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print("\n=== UNIFIED QA SUMMARY ===")
        print(f"- Total PDF pages: {unified_qa['total_pages_processed']} (intro={len(intro_done)}, main+idx={len(main_done)})")
        print(f"- Total sections: {unified_qa['total_sections']} | Total footnotes: {unified_qa['total_footnotes']}")
        print(f"- Footnote ID collisions: {unified_qa['footnote_id_collisions']}")
        print(f"- Cross-page continuations merged: {unified_qa['cross_page_continuations_merged']} (orphans={unified_qa['orphan_continuations_count']})")
        print(f"- Gate 1 footnote mismatches: {unified_qa['gate1_footnote_parity']['pages_with_footnote_mismatch']} | unconverted: {unified_qa['gate1_footnote_parity']['unconverted_markers_count']}")
        print(f"- Gate 2 Qur'an issues: {unified_qa['gate2_quran_audit']['quran_issues_count']} (quotes verified: {unified_qa['gate2_quran_audit']['quran_quotes_found']})")
        print(f"- Gate 3 N-gram anomalies: {unified_qa['gate3_ngram_and_lexical_audit']['ngram_anomalies_count']} | Surface defects: {unified_qa['gate3_ngram_and_lexical_audit']['surface_defects_count']}")
        return

    is_study_intro = args.part == "study_intro"
    jsonl_path = out_dir / ("intro_raw_pages.jsonl" if is_study_intro else "raw_pages.jsonl")
    out_json_name = "qawaid_rushd_intro.json" if is_study_intro else "qawaid_rushd_full.json"
    out_md_name = "qawaid_rushd_intro.md" if is_study_intro else "qawaid_rushd_full.md"
    out_qa_name = "intro_qa_report.json" if is_study_intro else "qa_report.json"

    done_pages = load_checkpoint(jsonl_path)

    if args.merge_verified_dir:
        vdir = Path(args.merge_verified_dir)
        merged_cnt = 0
        for jf in sorted(vdir.glob("*.json")):
            items = json.loads(jf.read_text(encoding="utf-8"))
            if isinstance(items, dict):
                items = [items]
            for rec in items:
                pno = int(rec["pdf_page"])
                if pno in done_pages and "geometry" in done_pages[pno] and "geometry" not in rec:
                    rec["geometry"] = done_pages[pno]["geometry"]
                rec.setdefault("source_method", "vision_verified")
                done_pages[pno] = rec
                merged_cnt += 1
        save_checkpoint(jsonl_path, done_pages)
        print(f"[merge-verified] Merged {merged_cnt} vision-verified pages from {vdir} -> {jsonl_path.name}", flush=True)

    if not args.rebuild_only:
        if not pdf_path.exists():
            raise FileNotFoundError(f"ملف PDF غير موجود: {pdf_path}")
        doc = pymupdf.open(pdf_path)
        total_pdf = len(doc)
        doc.close()
        end_page = min(args.end_page, total_pdf) if args.end_page > 0 else total_pdf
        tessdata_dir = resolve_tessdata_dir()

        pending = [p for p in range(args.start_page, end_page + 1) if p not in done_pages]
        print(
            f"[local-ocr] PDF={pdf_path.name} ({total_pdf}p) | Range={args.start_page}..{end_page} "
            f"| Cached={len(done_pages)} | Pending={len(pending)} | tessdata={tessdata_dir}",
            flush=True,
        )
        if pending:
            tasks = [(str(pdf_path), p, args.dpi, tessdata_dir) for p in pending]
            with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as ex:
                for rec in ex.map(ocr_single_page_local, tasks):
                    pno = int(rec["pdf_page"])
                    done_pages[pno] = rec
                    print(
                        f"  [OCR] pdf={pno:4d} printed={rec['printed_page']} fns={len(rec['footnotes'])} "
                        f"hdr={rec['running_header']!r}",
                        flush=True,
                    )
            save_checkpoint(jsonl_path, done_pages)

        if args.render_review_dir:
            rdir = Path(args.render_review_dir)
            rdir.mkdir(parents=True, exist_ok=True)
            doc = pymupdf.open(pdf_path)
            for pno in range(args.start_page, end_page + 1):
                out_png = rdir / f"p{pno:04d}.png"
                if not out_png.exists():
                    doc[pno - 1].get_pixmap(dpi=150).save(str(out_png))
            doc.close()

    all_pages = list(done_pages.values())
    book_json, book_md, qa_report = build_and_audit_book(
        all_pages, pdf_path.name, batch_label=args.batch_name or None, part=args.part
    )

    (out_dir / out_json_name).write_text(
        json.dumps(book_json, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / out_md_name).write_text(book_md, encoding="utf-8")
    (out_dir / out_qa_name).write_text(
        json.dumps(qa_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if args.batch_name:
        (out_dir / f"{args.batch_name}_qa_report.json").write_text(
            json.dumps(qa_report, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    print(f"\n=== QA SUMMARY ({args.part}) ===")
    print(f"- Pages processed: {qa_report['total_pages_processed']} {qa_report['page_range']}")
    print(f"- Sections: {qa_report['total_sections']} | Footnotes: {qa_report['total_footnotes']}")
    print(f"- Cross-page continuations merged: {qa_report['cross_page_continuations_merged']}")
    print(f"- Gate 1 footnote mismatches: {qa_report['gate1_footnote_parity']['pages_with_footnote_mismatch']}")
    print(f"- Gate 1 unconverted markers: {qa_report['gate1_footnote_parity']['unconverted_markers_count']}")
    print(f"- Gate 2 Qur'an issues: {qa_report['gate2_quran_audit']['quran_issues_count']} (quotes verified: {qa_report['gate2_quran_audit']['quran_quotes_found']})")
    print(f"- Gate 3 N-gram anomalies: {qa_report['gate3_ngram_and_lexical_audit']['ngram_anomalies_count']}")
    print(f"- Gate 3 Surface defects: {qa_report['gate3_ngram_and_lexical_audit']['surface_defects_count']}")
    print(f"- Visual review queue ({len(qa_report['visual_review_queue'])} pages): {qa_report['visual_review_queue']}")


if __name__ == "__main__":
    main()
