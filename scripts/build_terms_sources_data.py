#!/usr/bin/env python3
"""
Phase 3: Build `data/terms_sources.js` (Lazy-loaded Usul al-Fiqh Sources Bundle)
================================================================================
Extracts the COMPLETE original entry text (without abridgement or paraphrasing,
cleaning only OCR/page-break artifacts) for each of the 435 site terms in
`index.html#USUL_TERMS` from the three extracted books in `sources/terms_texts/`:
  - `shamil`: الشامل في حدود ومصطلحات أصول الفقه — النملة
  - `sano`  : معجم مصطلحات أصول الفقه — سانو
  - `nashaa`: المصطلحات الأصولية نشأتها وتسلسلها التاريخي

Strict linking & boundary precision:
  - Book 1 (shamil): skips Preface (p1..14) and chapter outline pages, locks onto
    actual body definition headings (`تعريف ...`, `المبحث/المطلب/القسم/القادح`),
    and extracts the complete section up to the next equal/higher heading.
  - Book 2 (sano): detects every alphabetical entry start (including `(ر:` xrefs)
    across p19..478, prefers primary-term full definitions over cross-refs, and
    extracts exact entry-to-entry spans.
  - Book 3 (nashaa): locks every Mabhath onto its exact `المبحث` / `المطلب الأول`
    start line in the body and extracts the complete Mabhath up to the next Mabhath.
  - Strict zero-false-positive verification (homograph blocklist + body confirmation).

Outputs:
  - `data/terms_sources.js`  (sets `window.TERMS_SOURCES_DATA`)
  - `reports/terms_audit/terms_sources_build_summary.json`
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import audit_terms_coverage as atc  # noqa: E402

OUT_JS = REPO_ROOT / "data" / "terms_sources.js"
OUT_SUMMARY = REPO_ROOT / "reports" / "terms_audit" / "terms_sources_build_summary.json"

BOOKS_META = {
    "shamil": {
        "label": "الشامل في حدود ومصطلحات أصول الفقه — النملة",
        "fullTitle": "الشامل في حدود وتعريفات مصطلحات علم أصول الفقه (د. عبد الكريم النملة)",
    },
    "sano": {
        "label": "معجم مصطلحات أصول الفقه — سانو",
        "fullTitle": "معجم مصطلحات أصول الفقه (د. قطب مصطفى سانو)",
    },
    "nashaa": {
        "label": "المصطلحات الأصولية نشأتها وتسلسلها التاريخي",
        "fullTitle": "المصطلحات الأصولية نشأتها وتسلسلها التاريخي (1–2)",
    },
}

FALSE_HOMOGRAPH_PAIRS: set[tuple[str, str]] = {
    ("علم", "عام"),
    ("عالم", "عام"),
    ("عالم", "علم"),
    ("عالم", "عال"),
    ("مكره", "مكروه"),
    ("مره", "مكره"),
    ("متصل", "منفصل"),
    ("مخصص متصل", "مخصصات منفصله"),
    ("استثناء", "استفتاء"),
    ("توقيف", "توفيق"),
    ("الهام", "ايهام"),
    ("ترجيح", "ترجي"),
    ("عاده", "عباده"),
    ("حاكم", "حكم"),
    ("حكمه", "حكم"),
    ("صرفه", "صفه"),
    ("محكم", "محكوم"),
    ("مسند", "مستند"),
    ("موصول", "موول"),
    ("دال", "مال"),
    ("عقل", "عاقل"),
    ("امتنان", "امتناع"),
    ("ناسخ", "نسخ"),
    ("سكران", "شكر"),
    ("خطاب", "خطا"),
    ("مكاتبه", "مداهنه"),
    ("مستفيض", "مستور"),
    ("منقطع", "مقطع"),
    ("تابع", "تابعي"),
    ("نقل", "نفل"),
    ("منع", "مانع"),
    ("قياس خفي", "خفي"),
    ("دلاله", "قياس دلاله"),
    ("حكم اصل", "اصل"),
    ("مفهوم صفه", "صفه"),
    ("مفهوم تقسيم", "تقسيم"),
    ("مفهوم شرط", "شرط"),
    ("قياس شبه", "شبه"),
    ("قياس عكس", "عكس"),
    ("قياس طرد", "طرد"),
    ("اسم جنس", "جنس"),
    ("استثناء", "مفهوم استثناء"),
    ("غايه", "مفهوم غايه"),
    ("تقسيم", "مفهوم تقسيم"),
    ("اجتهاد", "استشهاد"),
    ("حكم", "محكم"),
    ("الهام", "دلاله الهام"),
}


def is_blocked_pair(q_al: str, e_al: str) -> bool:
    if (q_al, e_al) in FALSE_HOMOGRAPH_PAIRS or (e_al, q_al) in FALSE_HOMOGRAPH_PAIRS:
        return True
    opposites = [
        ("متصل", "منفصل"), ("متصله", "منفصله"), ("تام", "ناقص"), ("مطلق", "مقيد"),
        ("قطعي", "ظني"), ("جلي", "خفي"), ("موافقه", "مخالفه"), ("لفظي", "معنوي"),
        ("اصغر", "اكبر"), ("صحيح", "فاسد"), ("ملغي", "معتبر"), ("مرسل", "مقيد"),
        ("بسيط", "مركب"), ("عيني", "كفائي"), ("موسع", "مضيق"),
    ]
    qw = set(q_al.split())
    ew = set(e_al.split())
    for a, b in opposites:
        if (a in qw and b in ew and b not in qw) or (b in qw and a in ew and a not in qw):
            return True
    return False


# ---------------------------------------------------------------------------
# Strict Query Decomposition & Matching
# ---------------------------------------------------------------------------

def build_strict_queries(term_obj: dict[str, Any]) -> dict[str, Any]:
    raw = term_obj["term"].strip()
    cat = term_obj["category"]
    if cat == "editorial":
        return {"primary": [], "compound_parts": [], "is_editorial": True, "is_particle": False}

    primary_raw: list[str] = []
    compound_parts: list[str] = []

    m_paren = re.match(r"^(.+?)\s*\(([^)]+)\)\s*$", raw)
    if m_paren:
        main_part = m_paren.group(1).strip()
        paren_part = m_paren.group(2).strip()
        primary_raw.append(main_part)
        norm_p = atc.norm_ar(paren_part)
        is_qual = any(re.match(pat, norm_p) for pat in atc.CONTEXT_QUALIFIER_PATTERNS)
        if not is_qual:
            if " و" in paren_part and len(paren_part.split()) >= 2 and not re.search(
                r"^(?:خبر|نقل|قراءه|تكليف|دليل|مجهول|الحديث|المعني|البراءه|الغاء|القول)", norm_p
            ):
                for sub in re.split(r"\s+و", paren_part):
                    if sub.strip():
                        primary_raw.append(sub.strip())
            else:
                primary_raw.append(paren_part)
    else:
        primary_raw.append(raw)

    expanded: list[str] = []
    for p in primary_raw:
        if "/" in p:
            expanded.extend(part.strip() for part in p.split("/") if part.strip())
        else:
            expanded.append(p)
    primary_raw = expanded

    for p in list(primary_raw):
        np = atc.norm_ar(p)
        if np in atc.NORM_USUL_SYNONYMS:
            ex_syns, _ = atc.NORM_USUL_SYNONYMS[np]
            primary_raw.extend(ex_syns)

    COMPOUND_MAP: dict[str, list[str]] = {
        atc.norm_ar("الحسن والقبح"): ["الحسن", "القبح"],
        atc.norm_ar("البطلان والفساد"): ["البطلان", "الفساد", "الباطل", "الفاسد"],
        atc.norm_ar("التحمل والأداء"): ["التحمل", "الأداء"],
        atc.norm_ar("القياس القطعي والظني"): ["القياس القطعي", "القياس الظني"],
        atc.norm_ar("العلة المنصوصة والعلة المستنبطة"): ["العلة المنصوصة", "العلة المستنبطة"],
        atc.norm_ar("الضروري والحاجي والتحسيني"): ["الضروريات", "الحاجيات", "التحسينيات"],
        atc.norm_ar("السَّهْوُ وَالغَفْلَةُ وَالنِّسْيَانُ"): ["السهو", "النسيان", "الغفلة"],
        atc.norm_ar("المجاز اللغوي والعرفي والشرعي"): ["المجاز اللغوي", "المجاز الشرعي", "المجاز العرفي"],
        atc.norm_ar("مجاز الزيادة ومجاز النقص"): ["مجاز الزيادة", "مجاز النقصان", "مجاز النقص"],
        atc.norm_ar("التصويب والتخطئة"): ["المصوبة", "المخطئة"],
        atc.norm_ar("التمذهب وتتبع الرخص"): ["تتبع الرخص", "التمذهب"],
        atc.norm_ar("النسخ إلى بدل وإلى غير بدل"): ["النسخ إلى بدل", "النسخ إلى غير بدل", "النسخ لا إلى بدل"],
    }
    main_np = atc.norm_ar(primary_raw[0])
    if main_np in COMPOUND_MAP:
        compound_parts = COMPOUND_MAP[main_np]

    def dedup(lst: list[str]) -> list[tuple[str, str]]:
        seen: set[str] = set()
        out: list[tuple[str, str]] = []
        for x in lst:
            na = atc.norm_al(x)
            if na and na not in seen:
                seen.add(na)
                out.append((x, na))
        return out

    is_particle = (cat == "lughawiyat" and 95 <= term_obj["id"] <= 111)
    return {
        "primary": dedup(primary_raw),
        "compound_parts": dedup(compound_parts),
        "is_editorial": False,
        "is_particle": is_particle,
    }


def strict_match_entry(queries: dict[str, Any], ent_al: str, ent_title: str) -> tuple[bool, float, int]:
    """
    Return (is_match, score, query_priority_index) where priority_index == 0 means
    the main site term matched directly (preferred over secondary synonyms!).
    """
    if not ent_al:
        return False, 0.0, 99
    is_particle = queries["is_particle"]

    for q_idx, (_, qa) in enumerate(queries["primary"]):
        if is_blocked_pair(qa, ent_al):
            continue
        if is_particle:
            if ent_al == qa or ent_al == f"حرف {qa}" or ent_al == f"معاني {qa}":
                return True, 1.0, q_idx
            continue
        if ent_al == qa:
            return True, 1.0, q_idx
        if len(qa) >= 4:
            for pref in ("لفظ ", "اسم ", "حديث ", "خبر ", "مصطلح ", "تعريف "):
                if ent_al == pref + qa or qa == pref + ent_al:
                    return True, 0.98, q_idx
        if len(qa.split()) >= 2 and ent_al.startswith(qa + " ") and len(ent_al) <= len(qa) + 12:
            return True, 0.96, q_idx
        if len(qa.replace(" ", "")) >= 5 and len(ent_al.replace(" ", "")) >= 5:
            ok, sc = atc.fuzzy_term_match(qa, ent_al)
            if ok and sc >= 0.85:
                return True, sc, q_idx

    return False, 0.0, 99


# ---------------------------------------------------------------------------
# Typographic Cleanup (preserves 100% of original wording, strips OCR/page noise)
# ---------------------------------------------------------------------------

SHAMIL_HEADER_RE = re.compile(
    r"^(?:[\d٠-٩\.\-\s«»\"'©\*•\|]*)(?:الشامل|الشّامل|الامل|التامل|القامل|النامل|التّامل)[\s:؛،\.\-]*في\s+حدود\s+وتعري"
)
SANO_HEADER_RE = re.compile(r"^[\s\|:\.\-\d٠-٩'\"©«»]*أ?حرف\s+[\u0621-\u064A]{2,12}\b")
NASHAA_HEADER_RE = re.compile(
    r"المصطلحات\s+الأصولية\s+نشأتها\s+وتسلسلها\s+التاريخي|فهرس\s+أهم\s+المصادر"
)
PURE_NOISE_LINE_RE = re.compile(r"^[\s\d٠-٩\.\-،؛:«»\"'”“\*\+•©\|/\\\[\]\(\)_~<>=\?!#]+$")
SINGLE_STRAY_AR_RE = re.compile(r"^[\s\d٠-٩\.\-،؛:«»\"'\*©\|]*[\u0621-\u064A]{1,2}[\s\d٠-٩\.\-،؛:«»\"'\*©\|]*$")

PARAGRAPH_START_RE = re.compile(
    r"^(?:[©«•\*٠\-]|"
    r"(?:أولاً|ثانياً|ثالثاً|رابعاً|خامساً|سادساً|سابعاً|ثامناً|تاسعاً|عاشراً|"
    r"أولهما|ثانيهما|أولها|ثانيها|ثالثها|رابعها|خامسها|سادسها|"
    r"الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|"
    r"القسم|النوع|الفرع|المبحث|المطلب|الشرط|الوجه|الدليل|القادح|الضابط|القاعدة|"
    r"تنبيه|فائدة|مثال|مثاله|مثالها|قال|وقيل|الفرق|وهو|وهي|أما|وأما|وبناء|وخلاصة|والخلاصة|الحاصل)\b|"
    r"[\d٠-٩]+\s*[\-\.\)])"
)


def is_running_header_or_noise(line: str, book_key: str) -> bool:
    s = line.strip()
    if not s:
        return False
    if PURE_NOISE_LINE_RE.match(s):
        return True
    sd = atc.strip_diacritics(s)
    if book_key == "shamil":
        if SHAMIL_HEADER_RE.search(sd):
            return True
    elif book_key == "sano":
        if SANO_HEADER_RE.match(sd) and len(sd) < 42:
            return True
    elif book_key == "nashaa":
        if NASHAA_HEADER_RE.search(sd) and len(sd) < 95:
            return True
    if SINGLE_STRAY_AR_RE.match(sd) and not re.match(r"^(?:أ|ب|ج|د|ه|و)\s*[\-\)]", sd):
        return True
    return False


def reflow_cleaned_lines(lines: list[str], book_key: str) -> str:
    blocks: list[list[str]] = []
    cur: list[str] = []

    for raw in lines:
        s = raw.strip()
        if not s:
            if cur:
                blocks.append(cur)
                cur = []
            continue
        if is_running_header_or_noise(s, book_key):
            continue
        s = re.sub(r"^[\|\s]+(?=\S)", "", s)
        s = re.sub(r"(?<=\S)[\|\s]+$", "", s)
        s = s.strip()
        if not s or is_running_header_or_noise(s, book_key):
            continue

        sd = atc.strip_diacritics(s)
        if cur and PARAGRAPH_START_RE.match(sd):
            blocks.append(cur)
            cur = [s]
        else:
            cur.append(s)

    if cur:
        blocks.append(cur)

    paragraphs: list[str] = []
    for blk in blocks:
        joined = " ".join(blk)
        joined = re.sub(r"\s{2,}", " ", joined).strip()
        if not joined:
            continue
        if (
            paragraphs
            and not re.search(r"[\.\:\؛\؟\!\»\)\"]$", paragraphs[-1])
            and not PARAGRAPH_START_RE.match(atc.strip_diacritics(joined))
            and len(paragraphs[-1]) > 45
            and len(joined) > 25
        ):
            paragraphs[-1] = paragraphs[-1] + " " + joined
        else:
            paragraphs.append(joined)

    return "\n\n".join(paragraphs).strip()


def format_page_range(start_pg: int, end_pg: int) -> str:
    return f"ص {start_pg}" if start_pg == end_pg else f"ص {start_pg}–{end_pg}"


@dataclass
class SpanEntry:
    title: str
    norm_al: str
    start_page: int
    start_line: int
    end_page: int
    end_line: int
    full_text: str
    is_cross_ref: bool = False
    cross_ref_target: str = ""
    tier: str = "primary"


# ---------------------------------------------------------------------------
# Book 2 (Sano) Full-Entry Span Extractor
# ---------------------------------------------------------------------------

def _clean_sano_colon_gloss(head: str, line: str) -> str:
    """Keep clean Arabic gloss after ':' on Sano's first line, removing garbled English."""
    if ":" not in line:
        return head
    _, rhs = line.split(":", 1)
    # Cut at Latin/digit English gloss
    rhs = re.split(r"\s+[A-Za-z0-9©«\|/\\]{2,}", rhs)[0].strip()
    rhs = re.sub(r"[A-Za-z0-9©\|/\\]+", "", rhs).strip(" .،؛:-")
    # If rhs looks like garbled English transcribed as Arabic (unusual char combos or mostly 2-char nonsense)
    if re.search(r"(?:بغاعه|زدالا|ممط|مأكا|صمأ|علانت|لهناك|اقمن|لقمن|موأع|عصأب|ممتب|أقوز|أمعص|بناآ|عكنيق|عاق)", rhs):
        return head
    if len(atc.norm_ar(rhs)) < 4:
        return head
    return f"{head}: {rhs}"


def build_sano_spans(pages: dict[int, str]) -> list[SpanEntry]:
    SKIP_START_RE = re.compile(
        r"^(?:مثاله|مثال|انظر|راجع|قال|وهو|وهي|اي|ومن|ولذلك|فان|لان|كما|اما|حيث|وذلك|بمعني|مثل|ينقسم|وتنقسم|سمي|وسمي|اذا\s+كان|فالشارع|وقد|ولكن|غير|بانه|بها|فيه|فيها|علي\s+ان|الي\s+ان|من\s+ان|في\s+ان|عن\s+ان|لا\s+ي|لم\s+|لن\s+|ما\s+هو|هو\s+|هي\s+)\b"
    )
    COLON_GLOSS_RE = re.compile(
        r":\s*(?:الهمزه\s+|حرف\s+من|خرف\s+من|اداه|اسم\s+|لفظ\s+|مصدر|ضد\s+|خلاف\s+|صيروره|فعيله|من\s+|جمع\s+|ما\s+|هو\s+|هي\s+|اللعب|العاهه|المده|الوقوف|الرجوع|التقدير)"
    )
    PARTICLE_DEF_RE = re.compile(
        r"(?:حرف\s+من\s+(?:حروف|خروف|احرف|اخرف)|احرف\s+الجواب|ظرف\s+زمان|ظرف\s+مكان|اداه\s+من\s+ادوات)"
    )

    starts: list[tuple[int, int, str, str, bool]] = []

    for pg in range(19, 479):
        allowed = atc._sano_expected_letters(pg)
        lines = pages.get(pg, "").splitlines()
        for i, raw_line in enumerate(lines):
            if i == 0 and re.search(r"حرف\s+", raw_line):
                continue
            line = raw_line.strip()
            if not line:
                continue
            if re.match(r"^[©«•\*٠\.\-\d\(\[]", line):
                continue
            if re.match(r"^ه\s+", atc.strip_diacritics(line)):
                continue
            if "[" in line and "]" in line:
                continue

            prev_blank = (i == 0) or (i == 1 and re.search(r"حرف", lines[0])) or (not lines[i - 1].strip())
            nxt = ""
            for j in range(i + 1, min(i + 3, len(lines))):
                if lines[j].strip():
                    nxt = lines[j].strip()
                    break

            has_eng_gloss = bool(re.search(r"[A-Za-z0-9©]{3,}", line))
            has_inline_xref = bool(re.search(r"\(\s*ر\s*:", line)) and len(line) < 90
            has_colon_gloss = (
                bool(COLON_GLOSS_RE.search(atc.norm_ar(line.split(":", 1)[0]) + ":" + atc.norm_ar(line.split(":", 1)[1])))
                if ":" in line
                else False
            )
            nxt_is_particle = bool(PARTICLE_DEF_RE.search(atc.norm_ar(nxt)))
            same_is_particle = bool(PARTICLE_DEF_RE.search(atc.norm_ar(line)))
            nxt_is_def = bool(re.match(r"^[©«•\*٠\.]|^ه\s+|^\(ر:|^\(راجع|^(?:هو|هي|حكم|أن|ما\s+)", nxt)) or nxt_is_particle

            if not (prev_blank or has_eng_gloss or has_inline_xref or has_colon_gloss or nxt_is_def or same_is_particle):
                continue

            # For inline xref like "الدليل السمعي (ر: دليل شرعي).", extract headword before "("
            line_for_head = line.split("(", 1)[0] if has_inline_xref else line
            head = atc._clean_sano_headword(line_for_head)
            if not head:
                continue
            fl = atc._sano_first_letter(head)
            if not fl or fl not in allowed:
                continue

            if same_is_particle or nxt_is_particle:
                if len(head.split()) <= 2:
                    na = atc.norm_al(head)
                    if na:
                        starts.append((pg, i, head, na, True))
                    continue

            nh = atc.norm_ar(head)
            if SKIP_START_RE.match(nh):
                continue
            if not (1 <= len(head.split()) <= 6):
                continue
            if has_eng_gloss or has_inline_xref or has_colon_gloss or (prev_blank and nxt_is_def):
                na = atc.norm_al(head)
                if na and len(na) >= 2:
                    starts.append((pg, i, head, na, False))

    spans: list[SpanEntry] = []
    for idx, (pg, li, head, na, _) in enumerate(starts):
        if idx + 1 < len(starts):
            npg, nli = starts[idx + 1][0], starts[idx + 1][1]
        else:
            npg, nli = 478, len(pages.get(478, "").splitlines())

        if npg - pg > 6:
            npg = pg + 6
            nli = len(pages.get(npg, "").splitlines())

        collected: list[str] = []
        for cur_pg in range(pg, npg + 1):
            pg_lines = pages.get(cur_pg, "").splitlines()
            s_idx = li if cur_pg == pg else 0
            e_idx = nli if cur_pg == npg else len(pg_lines)
            for k in range(s_idx, min(e_idx, len(pg_lines))):
                ln = pg_lines[k]
                if cur_pg == pg and k == li:
                    ln = _clean_sano_colon_gloss(head, ln)
                collected.append(ln)

        full_text = reflow_cleaned_lines(collected, "sano")
        m_xref = re.search(r"\(\s*ر\s*:\s*([^\)]{2,40})\)", full_text)
        is_xref = bool(m_xref and len(full_text.split()) <= 16)
        xref_target = m_xref.group(1).strip() if is_xref and m_xref else ""

        spans.append(
            SpanEntry(
                title=head,
                norm_al=na,
                start_page=pg,
                start_line=li,
                end_page=npg if nli > 0 else max(pg, npg - 1),
                end_line=nli,
                full_text=full_text,
                is_cross_ref=is_xref,
                cross_ref_target=xref_target,
            )
        )

    return spans


# ---------------------------------------------------------------------------
# Book 3 (Nashaa) Exact Mabhath Boundary Extractor
# ---------------------------------------------------------------------------

MATLAB1_RE = re.compile(r"المطلب\s+الأول|المطلب\s+الاول|المعنى\s+اللغوي|المعني\s+اللغوي|التعريف\s+اللغوي")
MABHATH_HEAD_RE = re.compile(r"^(?:[٠-٩\d\.\-\s\|«»\"']*)المبحث\s+")


def _locate_nashaa_mabhath_start(
    pages: dict[int, str],
    titles: list[str],
    search_lo: int,
    chapter_lo: int,
    chapter_hi: int,
) -> tuple[int, int] | None:
    """
    Pinpoint the EXACT (page, line_idx) where a Mabhath starts inside its chapter,
    requiring a real Mabhath header OR `المطلب الأول: المعنى اللغوي` on the page
    so we NEVER land on a passing mention in the previous Mabhath!
    """
    target_als = [atc.norm_al(t) for t in titles if atc.norm_al(t)]
    if not target_als:
        return None

    for scan_lo, scan_hi in [(search_lo, chapter_hi), (chapter_lo, chapter_hi)]:
        # Pass A (strictest): page has `المبحث ...` or `المطلب الأول` AND the term name in top 14 lines
        for pg in range(scan_lo, scan_hi + 1):
            lines = pages.get(pg, "").splitlines()
            if not lines:
                continue
            # Skip chapter opener pages (which list 3+ المبحث lines with colons)
            colon_mbs = sum(1 for l in lines if re.match(r"^المبحث\s+[^:]+:", atc.strip_diacritics(l).strip()))
            if colon_mbs >= 3:
                continue

            page_text_d = atc.strip_diacritics("\n".join(lines))
            has_m1 = bool(MATLAB1_RE.search(page_text_d))
            has_mb = any(MABHATH_HEAD_RE.match(atc.strip_diacritics(l).strip()) for l in lines[:18])
            if not (has_m1 or has_mb):
                continue

            # Check if title appears in top 14 lines or right before المطلب الأول
            m1_idx = next((i for i, l in enumerate(lines) if MATLAB1_RE.search(atc.strip_diacritics(l))), len(lines))
            head_window = lines[: max(10, min(len(lines), m1_idx + 2))]
            matched_line: int | None = None
            for i, ln in enumerate(head_window):
                la = atc.norm_al(ln)
                if not la or len(la) > 75:
                    continue
                for ta in target_als:
                    if ta == "اصل" and "اصل واحد" in la:
                        continue
                    if ta in la or (len(ta) >= 4 and atc.fuzzy_term_match(ta, la)[0]):
                        matched_line = i
                        break
                if matched_line is not None:
                    break

            if matched_line is not None:
                # Step back to المبحث line if it sits just above matched_line
                start_li = matched_line
                for back in range(matched_line, max(-1, matched_line - 5), -1):
                    if MABHATH_HEAD_RE.match(atc.strip_diacritics(lines[back]).strip()):
                        start_li = back
                        break
                # Avoid line 0 running header if a real المبحث/المطلب الأول is lower down
                if start_li == 0 and m1_idx < len(lines) and m1_idx > 2:
                    for k in range(1, m1_idx + 1):
                        if MABHATH_HEAD_RE.match(atc.strip_diacritics(lines[k]).strip()) or any(ta in atc.norm_al(lines[k]) for ta in target_als):
                            start_li = k
                            break
                    else:
                        start_li = max(0, m1_idx - 2)
                return pg, start_li

        # Pass B: standalone term heading line (short line <= 40 chars) on a page without المطلب الأول
        for pg in range(scan_lo, scan_hi + 1):
            lines = pages.get(pg, "").splitlines()
            colon_mbs = sum(1 for l in lines if re.match(r"^المبحث\s+[^:]+:", atc.strip_diacritics(l).strip()))
            if colon_mbs >= 3:
                continue
            for i, ln in enumerate(lines[:14]):
                la = atc.norm_al(ln)
                if not la or len(la) > 45:
                    continue
                for ta in target_als:
                    if la == ta or (len(ta) >= 4 and atc.fuzzy_term_match(ta, la)[0]):
                        start_li = i
                        for back in range(i, max(-1, i - 4), -1):
                            if MABHATH_HEAD_RE.match(atc.strip_diacritics(lines[back]).strip()):
                                start_li = back
                                break
                        return pg, start_li

    return None


def build_nashaa_spans(pages: dict[int, str]) -> list[SpanEntry]:
    """
    Build exact Mabhath spans across all 12 chapters of Book 3 using ordered
    chapter opener lists + cleaned TOCs, locked to exact `المبحث`/`المطلب الأول` starts.
    """
    spans: list[SpanEntry] = []

    # Collect cleaned TOC items per volume as supplement when an opener page has OCR column splits (e.g., p60)
    vol_toc_items: dict[int, list[tuple[int, list[str]]]] = {1: [], 2: []}
    for toc_pg in list(range(605, 610)) + list(range(1163, 1167)):
        vol = 1 if toc_pg < 610 else 2
        for line in pages.get(toc_pg, "").splitlines():
            m = re.match(r"^المبحث\s+[^:]+:\s*(.+)$", atc.strip_diacritics(line.strip()))
            if m:
                ts = atc._clean_book3_mabhath_title(m.group(1).strip())
                if ts:
                    vol_toc_items[vol].append((toc_pg, ts))

    seen_global_al: set[str] = set()

    for ch_name, opener_pages, body_start, body_end in atc.BOOK3_CHAPTERS:
        ch_mabahith: list[list[str]] = []
        for opg in opener_pages:
            for line in pages.get(opg, "").splitlines():
                m = re.match(r"^المبحث\s+[^:]+:\s*(.+)$", atc.strip_diacritics(line.strip()))
                if m and m.group(1).strip():
                    ts = atc._clean_book3_mabhath_title(m.group(1).strip())
                    if ts:
                        ch_mabahith.append(ts)

        # Locate each Mabhath strictly in sequential order
        located: list[tuple[list[str], int, int]] = []
        cursor = body_start
        for ts in ch_mabahith:
            pos = _locate_nashaa_mabhath_start(pages, ts, cursor, body_start, body_end)
            if pos is not None:
                located.append((ts, pos[0], pos[1]))
                cursor = max(cursor, pos[0])

        # Only Chapter 3 (الحكم التكليفي, p60) had OCR column split on opener lines 11-18; supplement ONLY there
        if ch_name == "الحكم التكليفي":
            ch_seen = {atc.norm_al(t) for ts, _, _ in located for t in ts}
            for _, ts in vol_toc_items[1]:
                t0_al = atc.norm_al(ts[0])
                if not t0_al or t0_al in ch_seen or t0_al in seen_global_al:
                    continue
                if any(atc.fuzzy_term_match(t0_al, existing)[0] for existing in ch_seen):
                    continue
                pos = _locate_nashaa_mabhath_start(pages, ts, body_start, body_start, body_end)
                if pos is not None:
                    located.append((ts, pos[0], pos[1]))
                    ch_seen.add(t0_al)

        located.sort(key=lambda x: (x[1], x[2]))

        for idx, (ts, spg, sli) in enumerate(located):
            # Next distinct start position
            j = idx + 1
            while j < len(located) and (located[j][1] < spg or (located[j][1] == spg and located[j][2] <= sli)):
                j += 1
            if j < len(located):
                epg, eli = located[j][1], located[j][2]
            else:
                epg, eli = body_end, len(pages.get(body_end, "").splitlines())

            if epg - spg > 18:
                epg = spg + 18
                eli = len(pages.get(epg, "").splitlines())

            collected: list[str] = []
            for cur_pg in range(spg, epg + 1):
                pg_lines = pages.get(cur_pg, "").splitlines()
                a = sli if cur_pg == spg else 0
                b = eli if cur_pg == epg else len(pg_lines)
                collected.extend(pg_lines[a:min(b, len(pg_lines))])

            full_text = reflow_cleaned_lines(collected, "nashaa")
            actual_end_pg = epg if eli > 0 else max(spg, epg - 1)
            for t_str in ts:
                na = atc.norm_al(t_str)
                if not na or na in seen_global_al:
                    continue
                seen_global_al.add(na)
                spans.append(
                    SpanEntry(
                        title=t_str,
                        norm_al=na,
                        start_page=spg,
                        start_line=sli,
                        end_page=actual_end_pg,
                        end_line=eli,
                        full_text=full_text,
                    )
                )

    return spans


# ---------------------------------------------------------------------------
# Book 1 (Shamil) Direct Body Definition Heading Indexer & Section Extractor
# ---------------------------------------------------------------------------

SHAMIL_LEVEL_PATTERNS = [
    (1, re.compile(r"^(?:[ه٠•\*\+\-#\d\.\s\[\]\(\)\|]*)(?:الباب)\b")),
    (2, re.compile(r"^(?:[ه٠•\*\+\-#\d\.\s\[\]\(\)\|]*)(?:الفصل)\b")),
    (3, re.compile(r"^(?:[ه٠•\*\+\-#\d\.\s\[\]\(\)\|]*)(?:المبحث)\b")),
    (4, re.compile(r"^(?:[ه٠•\*\+\-#\d\.\s\[\]\(\)\|]*)(?:المطلب)\b")),
    (5, re.compile(r"^(?:[ه٠•\*\+\-#\d\.\s\[\]\(\)\|]*)(?:القادح|القسم|النوع|الفرع)\s+")),
    (6, re.compile(r"^(?:[ه٠•\*\+\-#\d\.\s\[\]\(\)\|]*)(?:أولاً|ثانياً|ثالثاً|رابعاً|خامساً|سادساً|سابعاً|ثامناً|تاسعاً|عاشراً|اولا|ثانيا|ثالثا|رابعا|خامسا|سادسا|سابعا|ثامنا|أولهما|ثانيهما|أولها|ثانيها|ثالثها)\s*[:؛]")),
]


def _shamil_heading_level(line: str) -> int | None:
    sd = atc.strip_diacritics(line).strip()
    if not sd or len(sd) > 115:
        return None
    if SHAMIL_HEADER_RE.search(sd):
        return None
    for lvl, pat in SHAMIL_LEVEL_PATTERNS:
        if pat.match(sd):
            return lvl
    return None


def _is_shamil_outline_page(pg_lines: list[str]) -> bool:
    """Detect Shamil chapter/section opener outline pages."""
    joined = atc.strip_diacritics("\n".join(pg_lines[:22]))
    if re.search(r"وفيه\s+[\u0621-\u064A\s]{2,25}(?:فصول|فصل|مباحث|مبحث|مطالب|مطلب)", joined):
        return True
    mb_cnt = sum(1 for l in pg_lines if re.match(r"^(?:[ه٠•\*\+\-#\d\.\s\[\]\(\)\|]*)(?:المبحث|المطلب)\s+[^:]+:", atc.strip_diacritics(l).strip()))
    if mb_cnt >= 3:
        return True
    def_cnt = sum(1 for l in pg_lines if re.search(r"تعريف\s+[«\"]?[\u0621-\u064A]", atc.strip_diacritics(l)))
    if def_cnt >= 3 and len(joined) < 800:
        return True
    return False


def _find_shamil_real_body_start(
    pages: dict[int, str],
    body_norm_al: dict[int, str],
    term_al: str,
    vol_range: tuple[int, int],
) -> tuple[int, int, int] | None:
    """
    Locate the ACTUAL body definition heading (page, line_idx, heading_level) for `term_al`
    inside `vol_range` (NEVER Preface p1..14, NEVER outline pages, NEVER footnotes/cross-mentions).
    """
    lo, hi = max(15, vol_range[0]), vol_range[1]
    best_cand: tuple[int, int, int, int] | None = None  # (priority, pg, line_idx, lvl)

    for pg in range(lo, hi + 1):
        txt_al = body_norm_al.get(pg, "")
        if not txt_al or term_al not in txt_al:
            continue
        pg_lines = pages.get(pg, "").splitlines()
        if _is_shamil_outline_page(pg_lines):
            continue

        for i, ln in enumerate(pg_lines):
            if is_running_header_or_noise(ln, "shamil"):
                continue
            s_strip = ln.strip()
            # Skip footnotes & forward/backward cross-references like ")١( سيأتي ذكر تعريف القياس..."
            if re.match(r"^[\(\)\d٠-٩©]+\s*(?:سيأتي|سبق|راجع|انظر|قد\s+سبق)", atc.strip_diacritics(s_strip)):
                continue
            if "سيأتي ذكر" in s_strip or "سبق ذكر" in s_strip or "في هامش" in s_strip or "من هذا الكتاب" in s_strip:
                continue
            la = atc.norm_al(ln)
            if term_al not in la:
                continue
            if la.startswith("تخصيص ") and not term_al.startswith("تخصيص"):
                continue

            lvl = _shamil_heading_level(ln)
            back_li = i
            if lvl is None:
                for back in range(i - 1, max(-1, i - 4), -1):
                    bln = pg_lines[back].strip()
                    if not bln or is_running_header_or_noise(bln, "shamil"):
                        continue
                    blvl = _shamil_heading_level(bln)
                    if blvl is not None:
                        lvl = blvl
                        back_li = back
                        break

            # Priority 1: explicit "تعريف <term>" heading (short line)
            if re.search(rf"تعريف\s+(?:مصطلح\s+|لفظ\s+)?{re.escape(term_al)}\b", la) and len(la) <= len(term_al) + 45:
                return pg, back_li, (lvl if lvl is not None else 4)

            # Priority 2: explicit heading level 2..5 whose subject is `term_al`
            if lvl is not None and lvl <= 5 and len(la) <= len(term_al) + 48:
                cand = (2, pg, back_li, lvl)
                if best_cand is None or cand[0] < best_cand[0]:
                    best_cand = cand
                continue

            # Priority 3: "القادح ...: <term> وهو" or "القسم ...: <term>" or "<term> اصطلاحا:"
            if (
                re.search(rf"(?:^|[:؛]\s*){re.escape(term_al)}\s+(?:اصطلاح|لغه|وهو|وهي)\b", la)
                or (lvl == 6 and len(la) <= len(term_al) + 55)
            ):
                cand = (3, pg, back_li, lvl if lvl is not None else 5)
                if best_cand is None or cand[0] < best_cand[0]:
                    best_cand = cand

    if best_cand is not None:
        return best_cand[1], best_cand[2], best_cand[3]
    return None


def extract_shamil_section_from_pos(
    pages: dict[int, str],
    best_pg: int,
    best_li: int,
    best_lvl: int,
) -> tuple[str, int, int]:
    vol_end = 465 if best_pg <= 465 else 833
    collected: list[str] = []
    max_pages = 12 if best_lvl <= 3 else (8 if best_lvl == 4 else 4)
    end_pg = best_pg
    non_empty_seen = 0
    stopped = False

    for cur_pg in range(best_pg, min(vol_end + 1, best_pg + max_pages)):
        pg_lines = pages.get(cur_pg, "").splitlines()
        if cur_pg > best_pg and _is_shamil_outline_page(pg_lines):
            # New chapter/section opener page -> stop before it!
            break
        s_i = best_li if cur_pg == best_pg else 0
        for i in range(s_i, len(pg_lines)):
            ln = pg_lines[i]
            if not ln.strip():
                collected.append("")
                continue
            if is_running_header_or_noise(ln, "shamil"):
                continue
            if non_empty_seen >= 3:
                lvl = _shamil_heading_level(ln)
                if lvl is not None and lvl <= best_lvl:
                    stopped = True
                    break
            collected.append(ln)
            non_empty_seen += 1
            end_pg = cur_pg
        if stopped:
            break

    return reflow_cleaned_lines(collected, "shamil"), best_pg, end_pg


# ---------------------------------------------------------------------------
# Body Confirmation for Fuzzy Matches
# ---------------------------------------------------------------------------

def body_confirms_term(queries: dict[str, Any], full_text: str) -> bool:
    body_al = atc.norm_al(full_text[:1800])
    for _, qa in queries["primary"]:
        if qa in body_al:
            return True
        words = [w for w in qa.split() if len(w) >= 3]
        if len(words) >= 2 and all(w in body_al for w in words):
            return True
    return False


# ---------------------------------------------------------------------------
# Main Builder
# ---------------------------------------------------------------------------

def main() -> int:
    print("Loading site terms from data/usul-terms-data.js...")
    site_terms = atc.load_site_terms()
    print(f"  Loaded {len(site_terms)} terms.")

    print("Loading extracted texts...")
    shamil_pages = atc.load_book_pages(atc.BOOK_FILES["shamil"])
    sano_pages = atc.load_book_pages(atc.BOOK_FILES["mujam"])
    nashaa_pages = atc.load_book_pages(atc.BOOK_FILES["mustalahat"])

    print("Indexing Book 1 (الشامل)...")
    shamil_entries, shamil_body_al = atc.index_shamil(shamil_pages)
    # Keep entries from both TOC and body (we will lock each matched term onto its exact real body heading!)
    shamil_valid_entries = [e for e in shamil_entries if not (1 <= e.page <= 14)]
    print(f"  Shamil candidate entries: {len(shamil_valid_entries)}")

    print("Building Book 2 (معجم سانو) full entry spans...")
    sano_spans = build_sano_spans(sano_pages)
    sano_by_norm: dict[str, list[SpanEntry]] = {}
    for sp in sano_spans:
        sano_by_norm.setdefault(sp.norm_al, []).append(sp)
    print(f"  Sano entry spans: {len(sano_spans)}")

    print("Building Book 3 (المصطلحات الأصولية) exact Mabhath spans...")
    nashaa_spans = build_nashaa_spans(nashaa_pages)
    print(f"  Nashaa Mabhath spans: {len(nashaa_spans)}")

    terms_output: dict[str, dict[str, Any]] = {}
    audit_records: list[dict[str, Any]] = []
    counts = Counter()

    def resolve_shamil_entry(ent: atc.BookEntry) -> tuple[str, int, int] | None:
        # Determine volume range (Vol 1: 15..465, Vol 2: 510..833)
        vol_rng = (15, 465) if (ent.page <= 504) else (510, 833)
        pos = _find_shamil_real_body_start(shamil_pages, shamil_body_al, ent.norm_al_title, vol_rng)
        if pos is None:
            # Try the other volume just in case
            other_rng = (510, 833) if vol_rng == (15, 465) else (15, 465)
            pos = _find_shamil_real_body_start(shamil_pages, shamil_body_al, ent.norm_al_title, other_rng)
        if pos is None:
            return None
        return extract_shamil_section_from_pos(shamil_pages, pos[0], pos[1], pos[2])

    for t in site_terms:
        tid = t["id"]
        q = build_strict_queries(t)
        if q["is_editorial"]:
            continue

        entry_bundle: dict[str, Any] = {}
        audit_row: dict[str, Any] = {
            "id": tid,
            "term": t["term"],
            "category": t["category"],
            "linked": {},
        }

        # --- 1. Book 1 (shamil) ---
        sh_candidates: list[tuple[float, int, atc.BookEntry]] = []
        for e in shamil_valid_entries:
            ok, sc, q_prio = strict_match_entry(q, e.norm_al_title, e.title)
            if ok:
                rank = sc + (0.05 if e.tier == "primary" else 0.0) - (0.015 * q_prio)
                sh_candidates.append((rank, q_prio, e))
        if not sh_candidates and q["compound_parts"]:
            matched_parts: list[atc.BookEntry] = []
            for _, pa in q["compound_parts"]:
                part_best = None
                for e in shamil_valid_entries:
                    if e.norm_al_title == pa or (
                        len(pa) >= 5 and atc.fuzzy_term_match(pa, e.norm_al_title)[0] and not is_blocked_pair(pa, e.norm_al_title)
                    ):
                        if part_best is None or (e.tier == "primary" and part_best.tier != "primary"):
                            part_best = e
                if part_best:
                    matched_parts.append(part_best)
            if matched_parts:
                seen_pgs: set[int] = set()
                texts, headings, pgs_all = [], [], []
                for pe in matched_parts:
                    res = resolve_shamil_entry(pe)
                    if not res:
                        continue
                    txt, spg, epg = res
                    if spg in seen_pgs or len(txt) < 60:
                        continue
                    seen_pgs.add(spg)
                    texts.append(txt)
                    pgs_all.extend([spg, epg])
                    headings.append(pe.title)
                if texts:
                    entry_bundle["shamil"] = {
                        "heading": " / ".join(headings),
                        "pages": format_page_range(min(pgs_all), max(pgs_all)),
                        "text": "\n\n---\n\n".join(texts),
                    }
                    audit_row["linked"]["shamil"] = {
                        "heading": " / ".join(headings),
                        "pages": entry_bundle["shamil"]["pages"],
                        "chars": len(entry_bundle["shamil"]["text"]),
                        "score": 0.95,
                    }
        elif sh_candidates:
            sh_candidates.sort(key=lambda x: (-x[0], x[1], x[2].page))
            seen_na: set[str] = set()
            for rank, q_prio, best_e in sh_candidates[:8]:
                if best_e.norm_al_title in seen_na:
                    continue
                seen_na.add(best_e.norm_al_title)
                raw_sc = rank - (0.05 if best_e.tier == "primary" else 0.0) + (0.015 * q_prio)
                res = resolve_shamil_entry(best_e)
                if not res:
                    continue
                txt, spg, epg = res
                if len(txt) < 80:
                    continue
                if raw_sc < 0.98 and not body_confirms_term(q, txt):
                    continue
                entry_bundle["shamil"] = {
                    "heading": best_e.title,
                    "pages": format_page_range(spg, epg),
                    "text": txt,
                }
                audit_row["linked"]["shamil"] = {
                    "heading": best_e.title,
                    "pages": entry_bundle["shamil"]["pages"],
                    "chars": len(txt),
                    "score": round(raw_sc, 3),
                }
                break

        # --- 2. Book 2 (sano) ---
        sa_candidates: list[tuple[float, int, SpanEntry]] = []
        main_norm_ar = atc.norm_ar(q["primary"][0][0]) if q["primary"] else ""
        for sp in sano_spans:
            ok, sc, q_prio = strict_match_entry(q, sp.norm_al, sp.title)
            if ok:
                # Prefer primary site term name + exact definite form + non-xref entry + richer text
                exact_ar_bonus = 0.08 if atc.norm_ar(sp.title) == main_norm_ar else 0.0
                len_bonus = min(0.04, len(sp.full_text) / 15000.0)
                rank = sc + (0.0 if sp.is_cross_ref else 0.15) - (0.03 * q_prio) + exact_ar_bonus + len_bonus
                sa_candidates.append((rank, q_prio, sp))
        if not sa_candidates and q["compound_parts"]:
            matched_sps: list[SpanEntry] = []
            for _, pa in q["compound_parts"]:
                for sp in sano_spans:
                    if not sp.is_cross_ref and sp.norm_al == pa and len(sp.full_text) >= 40:
                        matched_sps.append(sp)
                        break
            if matched_sps:
                seen_p: set[tuple[int, int]] = set()
                texts, headings, pgs = [], [], []
                for sp in matched_sps:
                    if (sp.start_page, sp.start_line) in seen_p:
                        continue
                    seen_p.add((sp.start_page, sp.start_line))
                    texts.append(sp.full_text)
                    headings.append(sp.title)
                    pgs.extend([sp.start_page, sp.end_page])
                if texts:
                    entry_bundle["sano"] = {
                        "heading": " / ".join(headings),
                        "pages": format_page_range(min(pgs), max(pgs)),
                        "text": "\n\n---\n\n".join(texts),
                    }
                    audit_row["linked"]["sano"] = {
                        "heading": " / ".join(headings),
                        "pages": entry_bundle["sano"]["pages"],
                        "chars": len(entry_bundle["sano"]["text"]),
                        "score": 0.95,
                    }
        elif sa_candidates:
            sa_candidates.sort(key=lambda x: (-x[0], x[1], x[2].start_page))
            for rank, q_prio, best_sp in sa_candidates[:5]:
                exact_ar_bonus = 0.08 if atc.norm_ar(best_sp.title) == main_norm_ar else 0.0
                len_bonus = min(0.04, len(best_sp.full_text) / 15000.0)
                raw_sc = rank - (0.0 if best_sp.is_cross_ref else 0.15) + (0.03 * q_prio) - exact_ar_bonus - len_bonus
                target_sp = best_sp
                if best_sp.is_cross_ref and best_sp.cross_ref_target:
                    xref_al = atc.norm_al(best_sp.cross_ref_target)
                    for xsp in sano_by_norm.get(xref_al, []):
                        if not xsp.is_cross_ref and len(xsp.full_text) >= 40:
                            target_sp = xsp
                            break
                txt = target_sp.full_text
                if len(txt) < 35:
                    continue
                if raw_sc < 0.98 and not body_confirms_term(q, txt):
                    continue
                entry_bundle["sano"] = {
                    "heading": target_sp.title,
                    "pages": format_page_range(target_sp.start_page, target_sp.end_page),
                    "text": txt,
                }
                audit_row["linked"]["sano"] = {
                    "heading": target_sp.title,
                    "pages": entry_bundle["sano"]["pages"],
                    "chars": len(txt),
                    "score": round(raw_sc, 3),
                }
                break

        # --- 3. Book 3 (nashaa) ---
        na_candidates: list[tuple[float, int, SpanEntry]] = []
        for sp in nashaa_spans:
            if sp.start_page <= 37:
                continue
            ok, sc, q_prio = strict_match_entry(q, sp.norm_al, sp.title)
            if ok:
                rank = sc - (0.02 * q_prio)
                na_candidates.append((rank, q_prio, sp))
        if not na_candidates and q["compound_parts"]:
            matched_sps = []
            for _, pa in q["compound_parts"]:
                for sp in nashaa_spans:
                    if sp.start_page > 37 and sp.norm_al == pa and len(sp.full_text) >= 80:
                        matched_sps.append(sp)
                        break
            if matched_sps:
                seen_p = set()
                texts, headings, pgs = [], [], []
                for sp in matched_sps:
                    if (sp.start_page, sp.start_line) in seen_p:
                        continue
                    seen_p.add((sp.start_page, sp.start_line))
                    texts.append(sp.full_text)
                    headings.append(sp.title)
                    pgs.extend([sp.start_page, sp.end_page])
                if texts:
                    entry_bundle["nashaa"] = {
                        "heading": " / ".join(headings),
                        "pages": format_page_range(min(pgs), max(pgs)),
                        "text": "\n\n---\n\n".join(texts),
                    }
                    audit_row["linked"]["nashaa"] = {
                        "heading": " / ".join(headings),
                        "pages": entry_bundle["nashaa"]["pages"],
                        "chars": len(entry_bundle["nashaa"]["text"]),
                        "score": 0.95,
                    }
        elif na_candidates:
            na_candidates.sort(key=lambda x: (-x[0], x[1], x[2].start_page))
            for rank, q_prio, best_sp in na_candidates[:3]:
                raw_sc = rank + (0.02 * q_prio)
                txt = best_sp.full_text
                if len(txt) < 80:
                    continue
                if raw_sc < 0.98 and not body_confirms_term(q, txt):
                    continue
                entry_bundle["nashaa"] = {
                    "heading": best_sp.title,
                    "pages": format_page_range(best_sp.start_page, best_sp.end_page),
                    "text": txt,
                }
                audit_row["linked"]["nashaa"] = {
                    "heading": best_sp.title,
                    "pages": entry_bundle["nashaa"]["pages"],
                    "chars": len(txt),
                    "score": round(raw_sc, 3),
                }
                break

        if entry_bundle:
            terms_output[str(tid)] = entry_bundle
            counts["any"] += 1
            counts[f"k_{len(entry_bundle)}"] += 1
            for bk in entry_bundle:
                counts[bk] += 1
            audit_records.append(audit_row)

    summary = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "totalSiteTerms": len(site_terms),
        "termsWithAnySource": counts["any"],
        "termsWith3Sources": counts["k_3"],
        "termsWith2Sources": counts["k_2"],
        "termsWith1Source": counts["k_1"],
        "termsWith0Sources": len(site_terms) - counts["any"],
        "shamil": counts["shamil"],
        "sano": counts["sano"],
        "nashaa": counts["nashaa"],
    }

    payload = {
        "meta": {
            "generatedAt": summary["generatedAt"],
            "books": BOOKS_META,
            "counts": summary,
        },
        "terms": terms_output,
    }

    js_content = (
        "/* Auto-generated by scripts/build_terms_sources_data.py — Lazy-loaded Usul terms sources */\n"
        "window.TERMS_SOURCES_DATA = "
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    OUT_JS.parent.mkdir(parents=True, exist_ok=True)
    OUT_JS.write_text(js_content, encoding="utf-8")

    OUT_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.write_text(
        json.dumps({"summary": summary, "records": audit_records}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("\n=== BUILD SUMMARY ===")
    for k, v in summary.items():
        print(f"  {k:24s}: {v}")
    print(f"Output JS size: {OUT_JS.stat().st_size:,} bytes ({OUT_JS.stat().st_size / (1024*1024):.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
