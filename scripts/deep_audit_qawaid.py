#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
سكربت المسحة الثانية الشاملة (6 فحوص عميقة) لكتاب «القواعد والفوائد الأصولية» لابن اللحام
(طبعة مكتبة الرشد — 1,412 صفحة في raw_pages.jsonl وqawaid_rushd_full.json).

الفحوص الستة:
1. فحص السقط والاكتمال (كثافة الحبر وعدد الأسطر في صور PDF مقابل النص المستخرج + اتصال أواخر الصفحات وأوائلها).
2. فحص الآيات القرآنية الشامل (المؤطرة بـ ﴿...﴾ + غير المؤطرة بعد «قوله تعالى/قال تعالى...» + الأقواس الناقصة).
3. فحص الأقواس والرموز وعلامات الترقيم (توازن () [] ﴿﴾ «» ""، بقايا =، حروف لاتينية، وسوم [[fn:]] مكسورة، رموز النسخ).
4. فحص الكلمات والتصحيفات اللغوية (التصاق الكلمات، التكرار المتجاور، الشذوذ السياقي N-gram، وفحص مشدّد لص 1–50).
5. فحص الأجزاء والتقسيمات والتسلسل الرقمي (حدود المجلدات 1–3، القواعد 1–66، الفصول، الفوائد، الفهارس أ–ي، تسلسل الفروع).
6. فحص الحواشي التفاعلية وترتيبها التصاعدي وخلوها من التكرار أو الانقطاع.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pymupdf

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from build_ngram_lm import ContextualLM  # noqa: E402
from quran_verse_restorer import QuranVerseRestorer  # noqa: E402

DATA_DIR = REPO_ROOT / "data" / "qawaid_ibn_lahham"
RAW_JSONL = DATA_DIR / "raw_pages.jsonl"
INTRO_JSONL = DATA_DIR / "intro_raw_pages.jsonl"
FULL_JSON = DATA_DIR / "qawaid_rushd_full.json"
PDF_PATH = Path("/tmp/qawaid_lahham/qawaid_ibn_lahham.pdf")
INTRO_PDF_PATH = Path("/tmp/qawaid_lahham/muqaddima_qawaid_ibn_lahham.pdf")
QURAN_JSON = Path("/tmp/quran_6236.json")
LM_JSON = Path("/tmp/enc_ngram_lm.json")
LEX_JSON = Path("/tmp/enc_arabic_lexicon.json")
OUT_REPORT = DATA_DIR / "deep_audit_report.json"

DIGIT_TO_ASCII = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
DIAC_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
AR_WORD_RE = re.compile(r"[\u0621-\u064A]{2,}")
FN_TAG_RE = re.compile(r"\[\[fn:([a-zA-Z0-9_]+)\]\]")
BROKEN_FN_RE = re.compile(r"(?:\[\[(?!fn:\d+\]\])|(?<!\[\[)fn:\d+|(?<!fn:)\d+\]\])")
STRAY_ASCII_RE = re.compile(r"[A-Za-z@#%^&~_<>\\]")


def normalize_ar(text: str) -> str:
    t = DIAC_RE.sub("", text)
    t = t.replace("ٱ", "ا").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    t = t.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    t = re.sub(r"[^\u0621-\u064A\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def norm_lex(w: str) -> str:
    w = DIAC_RE.sub("", w)
    return w.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")


def load_raw_pages(path: Path = RAW_JSONL) -> list[dict[str, Any]]:
    pages = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            pages.append(json.loads(line))
    pages.sort(key=lambda r: int(r["pdf_page"]))
    return pages


def build_quran_lookup() -> tuple[list[tuple[str, int, int, str]], dict[str, list[tuple[int, int]]]]:
    """Build fast normalized n-gram index over all 6,236 ayahs to detect unbracketed Qur'anic quotes."""
    raw = json.loads(QURAN_JSON.read_text(encoding="utf-8"))
    ayahs: list[tuple[str, int, int, str]] = []
    trigram_idx: dict[str, list[tuple[int, int]]] = {}
    surahs = raw["surahs"]
    for s_key, s_obj in surahs.items():
        s_num = int(s_obj.get("num") or s_key)
        for a_key, a_obj in s_obj.get("ayahs", {}).items():
            a_num = int(a_key)
            uthmani = a_obj.get("u", "").lstrip("\ufeff")
            ntext = normalize_ar(a_obj.get("s") or a_obj.get("n") or uthmani)
            idx = len(ayahs)
            ayahs.append((ntext, s_num, a_num, uthmani))
            words = ntext.split()
            for i in range(max(0, len(words) - 2)):
                tri = " ".join(words[i : i + 3])
                trigram_idx.setdefault(tri, []).append((idx, i))
    return ayahs, trigram_idx


def audit_1_omission_and_continuity(pages: list[dict[str, Any]], pdf_path: Path = PDF_PATH, is_study_intro: bool = False) -> dict[str, Any]:
    """Audit 1: Compare PDF image ink/line density against extracted text + check page boundary continuity."""
    doc = pymupdf.open(pdf_path)
    low_density_suspects: list[dict[str, Any]] = []
    skipped_text_suspects: list[dict[str, Any]] = []
    continuity_suspects: list[dict[str, Any]] = []
    footnote_truncation_suspects: list[dict[str, Any]] = []

    by_pdf = {int(p["pdf_page"]): p for p in pages}

    for p in pages:
        pno = int(p["pdf_page"])
        sec_type = p.get("section_type", "qaida")
        matn = (p.get("matn_text") or "").strip()
        fns = p.get("footnotes") or []
        fn_chars = sum(len((f.get("text") or "").strip()) for f in fns)
        total_chars = len(matn) + fn_chars

        # Fast 72-DPI grayscale render of body box (skip top 11% header & bottom 9% page number, side 8% margins)
        page = doc.load_page(pno - 1)
        pix = page.get_pixmap(dpi=72, colorspace=pymupdf.csGRAY)
        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
        h, w = arr.shape
        body = arr[int(h * 0.11) : int(h * 0.90), int(w * 0.08) : int(w * 0.92)]
        dark = body < 180
        ink_ratio = float(dark.mean())
        row_ink = dark.mean(axis=1)
        # Count distinct horizontal text-line bands (runs where row_ink > 0.015)
        in_band = False
        band_start = 0
        line_bands = 0
        for r_idx, val in enumerate(row_ink):
            if val > 0.015 and not in_band:
                in_band = True
                band_start = r_idx
            elif val <= 0.015 and in_band:
                if r_idx - band_start >= 3:
                    line_bands += 1
                in_band = False
        if in_band and len(row_ink) - band_start >= 3:
            line_bands += 1

        # 1A: Page marked front_matter yet has substantial ink / text lines (could be accidentally skipped text!)
        if sec_type == "front_matter":
            if line_bands >= 9 and ink_ratio > 0.035:
                skipped_text_suspects.append(
                    {
                        "pdf_page": pno,
                        "printed_page": p.get("printed_page"),
                        "line_bands": line_bands,
                        "ink_ratio": round(ink_ratio, 4),
                        "note": "Marked front_matter but high visual text density",
                    }
                )
        else:
            # 1B: Content page with suspiciously few characters relative to visual text lines
            chars_per_band = total_chars / max(line_bands, 1)
            # Indices have shorter lines (entries + dots), so use stricter threshold only for prose
            thresh = 24.0 if sec_type != "index" else 14.0
            if line_bands >= 6 and (total_chars < 100 or chars_per_band < thresh):
                low_density_suspects.append(
                    {
                        "pdf_page": pno,
                        "printed_page": p.get("printed_page"),
                        "section_type": sec_type,
                        "line_bands": line_bands,
                        "ink_ratio": round(ink_ratio, 4),
                        "matn_chars": len(matn),
                        "fn_chars": fn_chars,
                        "total_chars": total_chars,
                        "chars_per_band": round(chars_per_band, 1),
                    }
                )

        # 1C: Check footnote truncation (last footnote ends with open punctuation/preposition without continues_to_next)
        if fns and sec_type != "index":
            last_fn = fns[-1]
            ftxt = (last_fn.get("text") or "").strip()
            cont = bool(last_fn.get("continues_to_next"))
            next_p = by_pdf.get(pno + 1)
            next_has_cont = bool(
                next_p and next_p.get("footnotes") and next_p["footnotes"][0].get("is_continuation_from_prev")
            )
            if cont and not next_has_cont:
                footnote_truncation_suspects.append(
                    {
                        "pdf_page": pno,
                        "kind": "continues_to_next_without_next_page_cont",
                        "fn_num": last_fn.get("num"),
                        "tail": ftxt[-80:],
                    }
                )
            elif (not cont) and next_has_cont:
                footnote_truncation_suspects.append(
                    {
                        "pdf_page": pno,
                        "kind": "next_page_has_cont_without_prev_flag",
                        "fn_num": last_fn.get("num"),
                        "tail": ftxt[-80:],
                    }
                )
            elif (not cont) and ftxt and not re.search(r"[\.؟!»﴾\)\]]$", ftxt):
                # Footnote doesn't end with period/quote/bracket -> check if truncated
                footnote_truncation_suspects.append(
                    {
                        "pdf_page": pno,
                        "kind": "footnote_no_terminal_punct",
                        "fn_num": last_fn.get("num"),
                        "tail": ftxt[-80:],
                    }
                )

        # 1D: Check duplicated boundary phrase between end of page p and start of page p+1
        next_p = by_pdf.get(pno + 1)
        if next_p and sec_type not in ("front_matter", "index") and next_p.get("section_type") not in ("front_matter", "index"):
            m1 = re.sub(r"\[\[fn:\d+\]\]", "", matn).strip()
            m2 = re.sub(r"\[\[fn:\d+\]\]", "", (next_p.get("matn_text") or "")).strip()
            w1 = [DIAC_RE.sub("", x) for x in m1.split()[-5:]]
            w2 = [DIAC_RE.sub("", x) for x in m2.split()[:5]]
            if len(w1) >= 3 and len(w2) >= 3 and w1[-3:] == w2[:3]:
                continuity_suspects.append(
                    {
                        "pdf_page": pno,
                        "next_pdf_page": pno + 1,
                        "kind": "duplicated_boundary_words",
                        "overlap": " ".join(w1[-3:]),
                    }
                )

    doc.close()
    return {
        "skipped_text_suspects_count": len(skipped_text_suspects),
        "skipped_text_suspects": skipped_text_suspects,
        "low_density_suspects_count": len(low_density_suspects),
        "low_density_suspects": low_density_suspects,
        "footnote_truncation_suspects_count": len(footnote_truncation_suspects),
        "footnote_truncation_suspects": footnote_truncation_suspects,
        "continuity_suspects_count": len(continuity_suspects),
        "continuity_suspects": continuity_suspects,
    }


def audit_2_quran_comprehensive(pages: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit 2: Full Qur'an check including unbracketed/misbracketed quotes after Qur'anic cues."""
    restorer = QuranVerseRestorer()
    ayahs, trigram_idx = build_quran_lookup()

    ornate_issues: list[dict[str, Any]] = []
    unpaired_ornate: list[dict[str, Any]] = []
    unbracketed_candidates: list[dict[str, Any]] = []

    cue_re = re.compile(
        r"(?:قوله\s+(?:تعالى|سبحانه|عز\s+وجل)|لقوله\s+تعالى|قال\s+(?:الله\s+)?(?:تعالى|سبحانه)|كقوله\s+تعالى|الآية\s*:)\s*[:：\-]?\s*([^\n]{8,220})"
    )

    for p in pages:
        pno = int(p["pdf_page"])
        if p.get("section_type") in ("front_matter", "index"):
            continue
        blocks = [("matn", p.get("matn_text") or "")] + [
            (f"fn:{fn.get('num')}", fn.get("text") or "") for fn in (p.get("footnotes") or [])
        ]
        for loc, raw_txt in blocks:
            txt = re.sub(r"\[\[fn:\d+\]\]", "", raw_txt)
            # 2A: Unpaired ﴿ or ﴾
            if txt.count("﴿") != txt.count("﴾"):
                unpaired_ornate.append(
                    {
                        "pdf_page": pno,
                        "loc": loc,
                        "open": txt.count("﴿"),
                        "close": txt.count("﴾"),
                        "snippet": txt[:140],
                    }
                )
            # 2B: Existing ﴿...﴾ verses
            for err in restorer.audit_text(txt):
                ornate_issues.append({"pdf_page": pno, "loc": loc, **err})

            # 2C: Unbracketed / misbracketed Qur'anic quotes after cues
            for m in cue_re.finditer(txt):
                after = m.group(1).strip()
                # If an ornate bracket starts within first 12 chars, it's already bracketed
                if "﴿" in after[:18]:
                    continue
                # Extract candidate span (either inside «...» / "..." / (...) or up to first sentence stop)
                cand = ""
                m_q = re.match(r"^[«\"\(]([^»\"\)\n]{6,180})[»\"\)]", after)
                if m_q:
                    cand = m_q.group(1)
                else:
                    cand = re.split(r"[\.\؟\!\n،؛]|\[|الآية", after)[0][:120]
                ncand = normalize_ar(cand)
                cwords = ncand.split()
                if len(cwords) < 3:
                    continue
                # Check trigram match against 6,236 ayahs
                matched_ayah = None
                for i in range(min(3, len(cwords) - 2)):
                    tri = " ".join(cwords[i : i + 3])
                    hits = trigram_idx.get(tri)
                    if hits:
                        for a_idx, _pos in hits:
                            ntext, sura, aya, uthmani = ayahs[a_idx]
                            # Check how many consecutive words match
                            if " ".join(cwords[: min(len(cwords), 4)]) in ntext or tri in ntext:
                                # Require >= 3 word match (or >= 4 words if very common phrase)
                                common_3 = {"يا ايها الذين", "ان الله لا", "ومن يتق الله", "ان الله على", "والله اعلم بما", "لا اله الا"}
                                if len(cwords) == 3 and tri in common_3:
                                    continue
                                matched_ayah = (sura, aya, uthmani)
                                break
                    if matched_ayah:
                        break
                if matched_ayah:
                    unbracketed_candidates.append(
                        {
                            "pdf_page": pno,
                            "loc": loc,
                            "cue_snippet": m.group(0)[:130],
                            "candidate": cand[:100],
                            "matched_ref": f"{matched_ayah[0]}:{matched_ayah[1]}",
                            "mushaf_snippet": matched_ayah[2][:100],
                        }
                    )

    return {
        "ornate_issues_count": len(ornate_issues),
        "ornate_issues": ornate_issues,
        "unpaired_ornate_count": len(unpaired_ornate),
        "unpaired_ornate": unpaired_ornate,
        "unbracketed_quran_candidates_count": len(unbracketed_candidates),
        "unbracketed_quran_candidates": unbracketed_candidates,
    }


def audit_3_brackets_and_symbols(pages: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit 3: Unbalanced/misnested brackets, leftover '=', broken [[fn:]], stray ASCII, sigla."""
    unbalanced_parens: list[dict[str, Any]] = []
    unbalanced_squares: list[dict[str, Any]] = []
    unbalanced_guillemets: list[dict[str, Any]] = []
    unbalanced_double_quotes: list[dict[str, Any]] = []
    leftover_equals: list[dict[str, Any]] = []
    broken_fn_tags: list[dict[str, Any]] = []
    stray_ascii: list[dict[str, Any]] = []

    for p in pages:
        pno = int(p["pdf_page"])
        sec_type = p.get("section_type", "qaida")
        if sec_type == "front_matter":
            continue
        is_idx = sec_type == "index"
        blocks = [("matn", p.get("matn_text") or "")] + [
            (f"fn:{fn.get('num')}", fn.get("text") or "") for fn in (p.get("footnotes") or [])
        ]
        for loc, raw_txt in blocks:
            # Strip valid [[fn:N]] first, then check for any malformed [[, ]], or fn: fragments
            txt = re.sub(r"\[\[fn:\d+\]\]", "", raw_txt)
            for m_bf in re.finditer(r"\[\[|\]\]|\bfn:", txt):
                broken_fn_tags.append(
                    {
                        "pdf_page": pno,
                        "loc": loc,
                        "match": m_bf.group(0),
                        "snippet": txt[max(0, m_bf.start() - 20) : m_bf.end() + 20],
                    }
                )
            # Check leftover '='
            if "=" in txt:
                leftover_equals.append(
                    {
                        "pdf_page": pno,
                        "loc": loc,
                        "snippet": txt[:140],
                    }
                )
            # Check parentheses balance (ignore index pages where entries occasionally wrap across pages)
            if txt.count("(") != txt.count(")"):
                unbalanced_parens.append(
                    {
                        "pdf_page": pno,
                        "loc": loc,
                        "open": txt.count("("),
                        "close": txt.count(")"),
                        "snippet": txt[:140],
                    }
                )
            # Check square brackets balance
            if txt.count("[") != txt.count("]"):
                unbalanced_squares.append(
                    {
                        "pdf_page": pno,
                        "loc": loc,
                        "open": txt.count("["),
                        "close": txt.count("]"),
                        "snippet": txt[:140],
                    }
                )
            # Check guillemets on individual footnotes (matn quotes can span pages; checked at section level too)
            if loc.startswith("fn:") and txt.count("«") != txt.count("»"):
                # Only if footnote doesn't continue across pages
                fn_num = int(loc.split(":")[1])
                fn_obj = next((f for f in p.get("footnotes", []) if int(f.get("num", -1)) == fn_num), None)
                if fn_obj and not fn_obj.get("is_continuation_from_prev") and not fn_obj.get("continues_to_next"):
                    unbalanced_guillemets.append(
                        {
                            "pdf_page": pno,
                            "loc": loc,
                            "open": txt.count("«"),
                            "close": txt.count("»"),
                            "snippet": txt[:140],
                        }
                    )
            if txt.count('"') % 2 != 0:
                unbalanced_double_quotes.append(
                    {"pdf_page": pno, "loc": loc, "count": txt.count('"'), "snippet": txt[:140]}
                )
            # Stray ASCII
            no_q = re.sub(r"﴿[^﴾]+﴾", " ", txt)
            if is_idx:
                no_q = no_q.replace("|", " ")
            for m_a in STRAY_ASCII_RE.finditer(no_q):
                stray_ascii.append(
                    {
                        "pdf_page": pno,
                        "loc": loc,
                        "match": m_a.group(0),
                        "snippet": no_q[max(0, m_a.start() - 20) : m_a.end() + 20],
                    }
                )

    return {
        "broken_fn_tags_count": len(broken_fn_tags),
        "broken_fn_tags": broken_fn_tags,
        "leftover_equals_count": len(leftover_equals),
        "leftover_equals": leftover_equals,
        "unbalanced_parens_count": len(unbalanced_parens),
        "unbalanced_parens": unbalanced_parens,
        "unbalanced_squares_count": len(unbalanced_squares),
        "unbalanced_squares": unbalanced_squares,
        "unbalanced_guillemets_count": len(unbalanced_guillemets),
        "unbalanced_guillemets": unbalanced_guillemets,
        "unbalanced_double_quotes_count": len(unbalanced_double_quotes),
        "unbalanced_double_quotes": unbalanced_double_quotes,
        "stray_ascii_count": len(stray_ascii),
        "stray_ascii": stray_ascii,
    }


def audit_4_words_and_linguistics(pages: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit 4: Glued words, adjacent duplicate words, N-gram anomalies, extra-deep pp. 1-50 OOV check."""
    lex_vocab: set[str] = set()
    if LEX_JSON.exists():
        raw_lex = json.loads(LEX_JSON.read_text(encoding="utf-8"))
        words = raw_lex["words"] if isinstance(raw_lex, dict) and "words" in raw_lex else raw_lex
        lex_vocab = set(words) | {norm_lex(w) for w in words}

    lm = ContextualLM(LM_JSON) if LM_JSON.exists() else None

    adjacent_dups: list[dict[str, Any]] = []
    glued_words: list[dict[str, Any]] = []
    ngram_hits: list[dict[str, Any]] = []
    early_pages_oov: list[dict[str, Any]] = []

    # Legitimate repeated-word fiqh examples (e.g. "طالق طالق", "عبدي عبدي", "أنت أنت")
    dup_re = re.compile(r"\b([\u0621-\u064A]{2,})\s+\1\b")
    glued_ta_re = re.compile(r"[\u0621-\u064A]+ة[\u0621-\u064A]+")
    glued_tanwin_re = re.compile(r"[\u0621-\u064A]+اً[\u0621-\u064A]+")

    for p in pages:
        pno = int(p["pdf_page"])
        sec_type = p.get("section_type", "qaida")
        if sec_type in ("front_matter", "index"):
            continue
        blocks = [("matn", p.get("matn_text") or "")] + [
            (f"fn:{fn.get('num')}", fn.get("text") or "") for fn in (p.get("footnotes") or [])
        ]
        for loc, raw_txt in blocks:
            txt = re.sub(r"\[\[fn:\d+\]\]", "", raw_txt)
            no_q = re.sub(r"﴿[^﴾]+﴾", " ", txt)

            # 4A: Glued words (internal ة or internal اً)
            for m_g in glued_ta_re.finditer(no_q):
                glued_words.append(
                    {
                        "pdf_page": pno,
                        "loc": loc,
                        "kind": "internal_taa_marbuta",
                        "word": m_g.group(0),
                        "context": no_q[max(0, m_g.start() - 25) : m_g.end() + 25],
                    }
                )
            for m_g in glued_tanwin_re.finditer(no_q):
                glued_words.append(
                    {
                        "pdf_page": pno,
                        "loc": loc,
                        "kind": "internal_tanwin_alif",
                        "word": m_g.group(0),
                        "context": no_q[max(0, m_g.start() - 25) : m_g.end() + 25],
                    }
                )

            plain = DIAC_RE.sub("", no_q)
            # 4B: Adjacent duplicate words
            for m_d in dup_re.finditer(plain):
                w = m_d.group(1)
                adjacent_dups.append(
                    {
                        "pdf_page": pno,
                        "loc": loc,
                        "word": w,
                        "context": plain[max(0, m_d.start() - 25) : m_d.end() + 25],
                    }
                )

            # 4C: Long glued tokens (>= 13 Arabic letters not in lexicon)
            if lex_vocab:
                for m_w in AR_WORD_RE.finditer(plain):
                    w = m_w.group(0)
                    if len(w) >= 13 and w not in lex_vocab and norm_lex(w) not in lex_vocab:
                        glued_words.append(
                            {
                                "pdf_page": pno,
                                "loc": loc,
                                "kind": "long_oov_token",
                                "word": w,
                                "context": plain[max(0, m_w.start() - 20) : m_w.end() + 20],
                            }
                        )

            # 4D: Contextual N-gram anomalies (confusion words only, skip sigla)
            if lm is not None:
                for anom in lm.scan_contextual_anomalies(no_q):
                    if anom["kind"] == "ngram_confusion":
                        ngram_hits.append({"pdf_page": pno, "loc": loc, **anom})

            # 4E: Extra-deep pp. 1-50 OOV check (words >= 5 chars not in 139K Encyclopedia lexicon)
            if pno <= 50 and lex_vocab:
                oov_here = []
                for w in AR_WORD_RE.findall(plain):
                    if len(w) >= 5 and w not in lex_vocab and norm_lex(w) not in lex_vocab:
                        oov_here.append(w)
                if oov_here:
                    early_pages_oov.append({"pdf_page": pno, "loc": loc, "oov": sorted(set(oov_here))})

    return {
        "glued_words_count": len(glued_words),
        "glued_words": glued_words,
        "adjacent_duplicates_count": len(adjacent_dups),
        "adjacent_duplicates": adjacent_dups,
        "ngram_confusions_count": len(ngram_hits),
        "ngram_confusions": ngram_hits,
        "early_pages_1_50_oov_blocks": len(early_pages_oov),
        "early_pages_1_50_oov": early_pages_oov,
    }


def audit_5_structure_and_sequences(pages: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit 5: Volumes 1-3 boundaries, Qaidas 1-66, Fasls/Fawaid/Indices, branch numbering sequences."""
    book = json.loads(FULL_JSON.read_text(encoding="utf-8"))
    main_secs = [s for s in book["sections"] if s.get("book_part") != "study_intro"]

    qaidas = [s for s in main_secs if s.get("number") is not None and int(s["number"]) >= 1]
    q_nums = [int(s["number"]) for s in qaidas]
    missing_qaidas = sorted(set(range(1, 67)) - set(q_nums))
    duplicate_qaidas = [n for n, c in Counter(q_nums).items() if c > 1]

    # Branch numbering audit inside each Qaida/Fasl/Fawaid
    branch_issues: list[dict[str, Any]] = []
    for sec in main_secs:
        if sec.get("type") in ("index", "intro_author"):
            continue
        branch_nums: list[tuple[int, int, str]] = []
        for para in sec["paragraphs"]:
            pno = int(para["pdf_page"])
            txt = para["text"]
            # Match top-level branch markers like `١ - ومنها:` / `١٠ - ومنها` / `١ - منها:`
            for m in re.finditer(r"(?:^|\n)\s*([٠-٩0-9]{1,3})\s*[-–—]\s*(?:و?منها|فرع|مسألة|الفرع|المسألة|فائدة)[^\n]{0,40}", txt):
                n = int(m.group(1).translate(DIGIT_TO_ASCII))
                branch_nums.append((pno, n, m.group(0).strip()[:50]))
        if branch_nums:
            gaps = []
            if branch_nums[0][1] != 1:
                gaps.append({"kind": "does_not_start_at_1", "first": branch_nums[0]})
            for i in range(1, len(branch_nums)):
                prev_p, prev_n, prev_s = branch_nums[i - 1]
                cur_p, cur_n, cur_s = branch_nums[i]
                if cur_n != prev_n + 1:
                    gaps.append(
                        {
                            "kind": "jump_or_reset",
                            "prev": [prev_p, prev_n, prev_s],
                            "curr": [cur_p, cur_n, cur_s],
                        }
                    )
            if gaps:
                branch_issues.append(
                    {
                        "section_id": sec["id"],
                        "title": sec["title"],
                        "branches_found": len(branch_nums),
                        "gaps": gaps,
                    }
                )

    # Check printed_page monotonicity & Volume transitions
    printed_jumps: list[dict[str, Any]] = []
    prev_pp = 0
    for p in pages:
        pno = int(p["pdf_page"])
        pp = p.get("printed_page")
        if pp is None:
            printed_jumps.append({"pdf_page": pno, "kind": "missing_printed_page"})
            continue
        if prev_pp and pp != prev_pp + 1:
            printed_jumps.append({"pdf_page": pno, "prev_printed": prev_pp, "curr_printed": pp})
        prev_pp = pp

    return {
        "total_main_and_index_sections": len(main_secs),
        "qaidas_count": len(qaidas),
        "missing_qaidas": missing_qaidas,
        "duplicate_qaidas": duplicate_qaidas,
        "branch_sequence_issues_count": len(branch_issues),
        "branch_sequence_issues": branch_issues,
        "printed_page_jumps": printed_jumps,
    }


def audit_6_footnotes_and_ordering(pages: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit 6: Footnote parity, monotonic numbering (1..N), duplicates, and missing references."""
    parity_errors: list[dict[str, Any]] = []
    order_errors: list[dict[str, Any]] = []
    dup_num_errors: list[dict[str, Any]] = []

    for p in pages:
        pno = int(p["pdf_page"])
        if p.get("section_type") in ("front_matter", "index"):
            continue
        matn = p.get("matn_text") or ""
        fns = p.get("footnotes") or []

        # Regular numbered footnotes (excluding 0 continuation and >= 900 asterisk folio markers)
        reg_nums = [int(f["num"]) for f in fns if 0 < int(f["num"]) < 900]
        all_defined = [int(f["num"]) for f in fns if not f.get("is_continuation_from_prev")]
        if len(all_defined) != len(set(all_defined)):
            dup_num_errors.append({"pdf_page": pno, "defined": all_defined})
        if reg_nums and reg_nums != list(range(1, len(reg_nums) + 1)):
            order_errors.append({"pdf_page": pno, "reg_nums": reg_nums})

        refs = {int(m.group(1)) for m in re.finditer(r"\[\[fn:(\d+)\]\]", matn)}
        defs = set(all_defined)
        if refs != defs:
            parity_errors.append(
                {
                    "pdf_page": pno,
                    "missing_in_footnotes": sorted(refs - defs),
                    "unreferenced_footnotes": sorted(defs - refs),
                }
            )

    return {
        "parity_errors_count": len(parity_errors),
        "parity_errors": parity_errors,
        "order_errors_count": len(order_errors),
        "order_errors": order_errors,
        "duplicate_fn_num_errors_count": len(dup_num_errors),
        "duplicate_fn_num_errors": dup_num_errors,
    }


def audit_study_intro() -> dict[str, Any]:
    """Run all 6 deep audit axes on study_intro (intro_raw_pages.jsonl, 166 pages)."""
    intro_pages = load_raw_pages(INTRO_JSONL)
    print(f"\nLoaded {len(intro_pages)} pages from {INTRO_JSONL.name}. Running 6 deep audits on study_intro...", flush=True)

    a1 = audit_1_omission_and_continuity(intro_pages, pdf_path=INTRO_PDF_PATH, is_study_intro=True)
    # Exclude intentional manuscript plate pages ([لوحة مخطوطة: ...]) from low-density suspects
    plate_pages = {int(p["pdf_page"]) for p in intro_pages if "[لوحة مخطوطة:" in (p.get("matn_text") or "")}
    a1["low_density_suspects"] = [x for x in a1["low_density_suspects"] if x["pdf_page"] not in plate_pages]
    a1["low_density_suspects_count"] = len(a1["low_density_suspects"])
    a1["manuscript_plate_pages_count"] = len(plate_pages)
    print(
        f"[Intro Audit 1] Skipped-text: {a1['skipped_text_suspects_count']} | Low-density: {a1['low_density_suspects_count']} "
        f"(plates={len(plate_pages)}) | Fn-truncation: {a1['footnote_truncation_suspects_count']} | Continuity: {a1['continuity_suspects_count']}",
        flush=True,
    )

    a2 = audit_2_quran_comprehensive(intro_pages)
    print(
        f"[Intro Audit 2] Ornate issues: {a2['ornate_issues_count']} | Unpaired ﴿/﴾: {a2['unpaired_ornate_count']} "
        f"| Unbracketed Quran candidates: {a2['unbracketed_quran_candidates_count']}",
        flush=True,
    )

    a3 = audit_3_brackets_and_symbols(intro_pages)
    # Also compute section-level & merged-footnote balances on study_intro in qawaid_rushd_full.json
    full_book = json.loads(FULL_JSON.read_text(encoding="utf-8"))
    intro_secs = [s for s in full_book.get("sections", []) if s.get("book_part") == "study_intro"]
    sec_imb: list[dict[str, Any]] = []
    fn_imb: list[dict[str, Any]] = []
    for sec in intro_secs:
        m = re.sub(r"\[\[fn:[^\]]+\]\]", "", "\n".join(p["text"] for p in sec.get("paragraphs", [])))
        for o, c in [("(", ")"), ("[", "]"), ("﴿", "﴾"), ("«", "»")]:
            if m.count(o) != m.count(c):
                sec_imb.append({"section_id": sec["id"], "pair": o + c, "open": m.count(o), "close": m.count(c)})
        for fid, fn in (sec.get("footnotes") or {}).items():
            t = fn.get("text") or ""
            for o, c in [("(", ")"), ("[", "]"), ("﴿", "﴾"), ("«", "»")]:
                if t.count(o) != t.count(c):
                    fn_imb.append({"printed_page": fn.get("printed_page"), "fn_id": fid, "pair": o + c, "open": t.count(o), "close": t.count(c), "snippet": t[:120]})
    a3["section_level_imbalances"] = sec_imb
    a3["merged_footnote_imbalances"] = fn_imb
    print(
        f"[Intro Audit 3] Broken [[fn:]]: {a3['broken_fn_tags_count']} | Leftover '=': {a3['leftover_equals_count']} "
        f"| Sec-level imb: {len(sec_imb)} | Merged-fn imb: {len(fn_imb)} | Quotes: {a3['unbalanced_double_quotes_count']} "
        f"| Stray ASCII: {a3['stray_ascii_count']}",
        flush=True,
    )

    a4 = audit_4_words_and_linguistics(intro_pages)
    print(
        f"[Intro Audit 4] Glued words: {a4['glued_words_count']} | Adjacent dups: {a4['adjacent_duplicates_count']} "
        f"| N-gram confusions: {a4['ngram_confusions_count']}",
        flush=True,
    )

    a5_intro = {
        "total_study_intro_sections": len(intro_secs),
        "expected_study_intro_sections": 17,
        "section_ids": [s["id"] for s in intro_secs],
        "total_footnotes": sum(len(s.get("footnotes") or {}) for s in intro_secs),
    }
    print(
        f"[Intro Audit 5] Sections: {a5_intro['total_study_intro_sections']}/17 | Footnotes: {a5_intro['total_footnotes']}",
        flush=True,
    )

    a6 = audit_6_footnotes_and_ordering(intro_pages)
    print(
        f"[Intro Audit 6] Parity errors: {a6['parity_errors_count']} | Order errors: {a6['order_errors_count']} "
        f"| Duplicate fn nums: {a6['duplicate_fn_num_errors_count']}",
        flush=True,
    )

    return {
        "total_pages_audited": len(intro_pages),
        "audit_1_omission_and_continuity": a1,
        "audit_2_quran_comprehensive": a2,
        "audit_3_brackets_and_symbols": a3,
        "audit_4_words_and_linguistics": a4,
        "audit_5_structure": a5_intro,
        "audit_6_footnotes_and_ordering": a6,
    }


def main() -> None:
    pages = load_raw_pages(RAW_JSONL)
    print(f"Loaded {len(pages)} pages from {RAW_JSONL.name}. Running 6 deep audits...", flush=True)

    a1 = audit_1_omission_and_continuity(pages, pdf_path=PDF_PATH, is_study_intro=False)
    print(
        f"[Audit 1] Skipped-text: {a1['skipped_text_suspects_count']} | Low-density: {a1['low_density_suspects_count']} "
        f"| Fn-truncation: {a1['footnote_truncation_suspects_count']} | Continuity: {a1['continuity_suspects_count']}",
        flush=True,
    )

    a2 = audit_2_quran_comprehensive(pages)
    print(
        f"[Audit 2] Ornate issues: {a2['ornate_issues_count']} | Unpaired ﴿/﴾: {a2['unpaired_ornate_count']} "
        f"| Unbracketed Quran candidates: {a2['unbracketed_quran_candidates_count']}",
        flush=True,
    )

    a3 = audit_3_brackets_and_symbols(pages)
    print(
        f"[Audit 3] Broken [[fn:]]: {a3['broken_fn_tags_count']} | Leftover '=': {a3['leftover_equals_count']} "
        f"| Parens: {a3['unbalanced_parens_count']} | Squares: {a3['unbalanced_squares_count']} "
        f"| Guillemets(fn): {a3['unbalanced_guillemets_count']} | Quotes: {a3['unbalanced_double_quotes_count']} "
        f"| Stray ASCII: {a3['stray_ascii_count']}",
        flush=True,
    )

    a4 = audit_4_words_and_linguistics(pages)
    print(
        f"[Audit 4] Glued words: {a4['glued_words_count']} | Adjacent dups: {a4['adjacent_duplicates_count']} "
        f"| N-gram confusions: {a4['ngram_confusions_count']} | Early pp.1-50 OOV blocks: {a4['early_pages_1_50_oov_blocks']}",
        flush=True,
    )

    a5 = audit_5_structure_and_sequences(pages)
    print(
        f"[Audit 5] Qaidas: {a5['qaidas_count']}/66 (missing={a5['missing_qaidas']}, dup={a5['duplicate_qaidas']}) "
        f"| Branch seq issues: {a5['branch_sequence_issues_count']} | Printed page jumps: {len(a5['printed_page_jumps'])}",
        flush=True,
    )

    a6 = audit_6_footnotes_and_ordering(pages)
    print(
        f"[Audit 6] Parity errors: {a6['parity_errors_count']} | Order errors: {a6['order_errors_count']} "
        f"| Duplicate fn nums: {a6['duplicate_fn_num_errors_count']}",
        flush=True,
    )

    intro_report = audit_study_intro() if INTRO_JSONL.exists() and INTRO_PDF_PATH.exists() else None

    report = {
        "total_pages_audited": len(pages) + (intro_report["total_pages_audited"] if intro_report else 0),
        "main_book_pages_audited": len(pages),
        "study_intro_pages_audited": intro_report["total_pages_audited"] if intro_report else 0,
        "audit_1_omission_and_continuity": a1,
        "audit_2_quran_comprehensive": a2,
        "audit_3_brackets_and_symbols": a3,
        "audit_4_words_and_linguistics": a4,
        "audit_5_structure_and_sequences": a5,
        "audit_6_footnotes_and_ordering": a6,
        "study_intro_audit": intro_report,
    }
    OUT_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved full deep audit report (1,578 pp.) -> {OUT_REPORT}", flush=True)


if __name__ == "__main__":
    main()
