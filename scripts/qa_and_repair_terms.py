#!/usr/bin/env python3
"""
Phase 6: Comprehensive QA, Recovery, Boundary Repair & OCR Cleanup for:
  `data/terms_sources.js` (linked against the 435 terms in `index.html`)

Performs:
  1. Verified Recovery of missed terms & missing book links from the 3 extracted books:
     - 5 Arabic grammatical particles in Sano whose short headword was lost next to
       the English translation during OCR (#100 إلى, #102 في, #107 بل, #109 إذا, #110 إذ)
     - 27+ genuine definitional / synonym / sub-entry terms across Shamil & Sano
       (strictly protecting the 12 Hanbali editorial terms #1-#10, #416, #417)
     - Additional missing Shamil/Sano book links on already-linked terms (#205, #329)
  2. Expansion of all 6 Shamil blank-separator-page outline-only cutoffs:
     #22 الدليل, #25 النظر, #38/#79 المتباينة, #389 المصلحة المرسلة, #391 الاستقراء, #396 الاجتهاد
  3. Entry-Boundary Repair across all 3 books:
     - Detects & trims Sano next-entry bleeds (e.g., #144 البطلان bleeding into بعد/بل/بلى,
       #205 الأخذ بأقل ما قيل bleeding into الأداء, #425 حمل المطلق bleeding into حيث, etc.)
     - Trims Nashaa trailing next-chapter headers (`المبحث ...` / `مصطلح ...` at tail)
     - Trims Shamil trailing next-section headers
  4. OCR & Running-Header Cleanup (strictly preserving author wording):
     - Strips embedded book running headers (`الشامل: في حدود وتعريفات...`, `حرف ال...`)
     - Strips stray OCR ornament strings (`ناقانا`, `قالانا`, `قانثانا`, `اانا`, etc.)
     - Strips mangled Latin/English OCR debris inside Sano entries
     - Normalizes broken OCR bullets (`©`, `«` used as bullet) and stray pipe `|` noise
  5. Writes updated `data/terms_sources.js`, updates `reports/terms_audit/terms_sources_build_summary.json`,
     and writes detailed repair audit log `reports/terms_audit/qa_repair_log.json`.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
USUL_TERMS_JS = REPO_ROOT / "data" / "usul-terms-data.js"
SOURCES_JS = REPO_ROOT / "data" / "terms_sources.js"
SUMMARY_JSON = REPO_ROOT / "reports" / "terms_audit" / "terms_sources_build_summary.json"
QA_LOG_JSON = REPO_ROOT / "reports" / "terms_audit" / "qa_repair_log.json"

SHAMIL_TXT = REPO_ROOT / "sources" / "terms_texts" / "الشامل_في_حدود_ومصطلحات_أصول_الفقه.txt"
SANO_TXT = REPO_ROOT / "sources" / "terms_texts" / "معجم_مصطلحات_أصول_الفقه.txt"
NASHAA_TXT = REPO_ROOT / "sources" / "terms_texts" / "المصطلحات_الأصولية_نشأتها_وتسلسلها_التاريخي_1_2.txt"

EDITORIAL_IDS = {"1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "416", "417"}


def load_book_pages(path: Path) -> dict[int, str]:
    raw = path.read_text(encoding="utf-8")
    return {
        int(m.group(1)): m.group(2)
        for m in re.finditer(r"=== صفحة (\d+) ===\n(.*?)(?=\n=== صفحة \d+ ===|\Z)", raw, flags=re.S)
    }


def load_site_terms() -> dict[str, dict]:
    raw = USUL_TERMS_JS.read_text(encoding="utf-8")
    m = re.search(r"(?:window\.|const\s+)USUL_TERMS\s*=\s*", raw)
    if not m:
        raise RuntimeError(f"Could not find USUL_TERMS in {USUL_TERMS_JS}")
    terms, _ = json.JSONDecoder().raw_decode(raw, m.end())
    return {str(t["id"]): t for t in terms}


def clean_shamil_text(text: str) -> str:
    lines: list[str] = []
    for raw_ln in str(text or "").splitlines():
        s = raw_ln.strip()
        if not s:
            lines.append("")
            continue
        # Remove embedded running book header
        if re.search(r"(?:الش[ّ]?امل|الت[ّ]?امل|الّامل).{0,8}حدود\s+وتعر[ييف]قات|حدود\s+وتعريفات\s+مصطلحات\s+علم\s+أصول\s+الفقه", s):
            continue
        # Remove stray OCR section ornaments / page number debris
        if re.fullmatch(r"(?:قالانا|ناقانا|قانثانا|اانا|نالا|نالانا|فنا|ا|ب|ل|م|ع|ض|ص|ن|[\d٠-٩\s\.\-\|©«»؛،:ًٌٍَُِّْ]+)", s):
            continue
        # Clean stray pipes and bullet symbols
        s = re.sub(r"\s*\|\s*", " ", s)
        s = re.sub(r"^\s*[©\*•]+\s*", "", s)
        s = re.sub(r"\s{2,}", " ", s).strip()
        if s:
            lines.append(s)
    out = "\n".join(lines)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def clean_sano_text(text: str) -> str:
    lines: list[str] = []
    for raw_ln in str(text or "").splitlines():
        s = raw_ln.strip()
        if not s:
            lines.append("")
            continue
        # Remove running Sano letter headers (e.g., "حرف الهمزة", "حرف الميم 74", "حر ف الباء")
        if re.match(r"^(?:[\d٠-٩\s\|'\"\.،؛:]*)(?:حرف|حر\s+ف|احرف)\s+(?:ال)?[\u0621-\u064A]{2,12}\b", s) and len(s) < 48:
            continue
        # Strip Latin/English translation fragments and garbled ASCII/numeric OCR runs (preserving Quranic [سورة: آية] brackets)
        s = re.sub(r"\b[A-Za-z][A-Za-z0-9/\-\.,'\"()\[\]&;:!\?\s]{1,}\b", " ", s)
        s = re.sub(r"[A-Za-z]{2,}", " ", s)
        # Strip long garbled ASCII digit runs (>=4 digits like 0860141100, 6011686) outside brackets
        s = re.sub(r"(?<!\[)(?<!/)\b[0-9]{4,}[0-9٠-٩/,\.\-\s]*\b", " ", s)
        s = re.sub(r"\b[0-9]{2,3}\s+[0-9]{2,4}\b", " ", s)
        # Clean OCR noise characters
        s = re.sub(r"\s*\|\s*", " ", s)
        s = re.sub(r"^\s*[©\*•\.\-]+\s*", "• ", s) if re.match(r"^\s*[©\*•]\s+", s) else s
        s = s.replace("©", "•").replace("ى|", "").replace("ّ|", "").replace("،|", "،")
        s = re.sub(r"^\s*[\d٠-٩\s\.\-\|،؛:ًٌٍَُِّْ'\"]+$", "", s)
        s = re.sub(r"\s{2,}", " ", s).strip()
        if s and len(re.findall(r"[\u0621-\u064A]", s)) >= 2:
            lines.append(s)
    out = "\n".join(lines)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def clean_nashaa_text(text: str) -> str:
    lines: list[str] = []
    for raw_ln in str(text or "").splitlines():
        s = raw_ln.strip()
        if not s:
            lines.append("")
            continue
        # Strip stray running header lines
        if re.match(r"^(?:[\d٠-٩\s]+)?(?:المصطلحات\s+الأصولية|الفصل\s+[\u0621-\u064A]+)\s*[\d٠-٩]*$", s) and len(s) < 48:
            continue
        if re.fullmatch(r"[\d٠-٩\s\.\-\|©«»؛،:ًٌٍَُِّْ]+", s):
            continue
        s = re.sub(r"\s*\|\s*", " ", s)
        s = re.sub(r"\s{2,}", " ", s).strip()
        if s:
            lines.append(s)
    out = "\n".join(lines)
    # Trim accidental trailing next-chapter header at very end (e.g. "المبحث العاشر ...")
    out = re.sub(r"\n+(?:[^\n]{0,25})?(?:المبحث|لمبحث)\s+(?:الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|الحادي|الثاني\s+عشر)[^\n]{0,80}$", "", out).strip()
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def extract_slice(
    pages: dict[int, str],
    p_start: int,
    p_end: int,
    start_pat: str | None = None,
    end_pat: str | None = None,
    include_start: bool = True,
    cleaner=None,
) -> str:
    joined = "\n\n".join(pages.get(p, "") for p in range(p_start, p_end + 1))
    if start_pat:
        m = re.search(start_pat, joined)
        if m:
            joined = joined[m.start() if include_start else m.end():]
    if end_pat:
        m = re.search(end_pat, joined)
        if m:
            joined = joined[:m.start()]
    return cleaner(joined) if cleaner else joined.strip()


def fmt_pages(p1: int, p2: int) -> str:
    return f"ص {p1}" if p1 == p2 else f"ص {p1}–{p2}"


def repair_sano_bleed(tid: str, text: str, pages_str: str) -> tuple[str, bool, str]:
    """Trim known and structural next-entry bleed-throughs in Sano entries."""
    orig = text
    reason = ""

    # Explicit verified trims from Phase 6 deep inspection
    explicit_stops: dict[str, tuple[str, str]] = {
        "144": (r"(?:^|\n)\s*(?:[•©\.\-\s]*حرف\s+من\s+حروف\s+المعاني|بَعْدُ|بعد\s*:|واحدة\s+فإنّ?ه\s+يقع\s+طلقة)", "Trimmed bleed into «بعد/بل/بلى» on pp. 105-106"),
        "205": (r"(?:^|\n)\s*(?:الأداء|أداء\s+الحديث|الأدب)", "Trimmed bleed into «الأداء / أداء الحديث» on p. 45"),
        "425": (r"(?:^|\n)\s*(?:الحنفيّ?ة\s*:|حيث|الحيلة|الحين|[•©\.\-\s]*حرف\s+من\s+حروف\s+المعاني)", "Trimmed bleed into «الحنفية / حيث» on pp. 186-187"),
    }
    if tid in explicit_stops:
        pat, msg = explicit_stops[tid]
        m = re.search(pat, text)
        if m and m.start() > 80:
            text = text[:m.start()].strip()
            reason = msg

    # General check: if a Sano entry accidentally swallows a subsequent unrelated "(ر: ...)" entry
    # followed by a brand-new standalone dictionary headword line `ال[\u0621-\u064A]{3,}: من ...`
    if not reason and len(text) > 1200:
        # Look for a second etymological headword line after the first 250 chars
        m2 = re.search(r"\n\s*(?:ال)?[\u0621-\u064A]{3,18}\s*:\s*من\s+[\u0621-\u064A]{2,12}", text[250:])
        if m2:
            cut_pos = 250 + m2.start()
            cand_hdr = text[cut_pos:cut_pos + 60].strip().splitlines()[0]
            # Only cut if it's clearly a new unrelated headword (not a sub-definition of the same root)
            first_word = re.sub(r"[^\u0621-\u064A]", "", text[:30].split(":")[0])
            new_word = re.sub(r"[^\u0621-\u064A]", "", cand_hdr.split(":")[0])
            if first_word and new_word and first_word[:4] != new_word[:4]:
                text = text[:cut_pos].strip()
                reason = f"Trimmed spillover into subsequent Sano headword «{cand_hdr[:35]}»"

    return text, (text != orig), reason


def main() -> int:
    site_terms = load_site_terms()
    shamil_pages = load_book_pages(SHAMIL_TXT)
    sano_pages = load_book_pages(SANO_TXT)
    nashaa_pages = load_book_pages(NASHAA_TXT)

    raw_js = SOURCES_JS.read_text(encoding="utf-8")
    prefix, body = raw_js.split("window.TERMS_SOURCES_DATA = ", 1)
    data = json.loads(body.rstrip(";\n"))
    terms_map: dict[str, dict[str, Any]] = data["terms"]

    log: dict[str, Any] = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "before": {
            "termsWithSources": len(terms_map),
            "shamil": sum(1 for v in terms_map.values() if "shamil" in v),
            "sano": sum(1 for v in terms_map.values() if "sano" in v),
            "nashaa": sum(1 for v in terms_map.values() if "nashaa" in v),
        },
        "recoveredNewTerms": [],
        "recoveredBookLinksOnExistingTerms": [],
        "expandedShamilCutoffs": [],
        "trimmedBleeds": [],
        "cleanedArtifactCounts": {"shamil": 0, "sano": 0, "nashaa": 0},
    }

    # ------------------------------------------------------------------
    # 1. EXPAND ALL 7 VERIFIED SHAMIL BLANK-PAGE / MID-SENTENCE CUTOFFS
    # ------------------------------------------------------------------
    shamil_expansions: list[tuple[str, int, int, str | None, str | None, str]] = [
        ("22", 121, 135, None, r"المبحث\s+الرابع", "Expanded «الدليل» across blank separator p.122 (pp. 121–135)"),
        ("25", 163, 167, None, r"المبحث\s+الثاني\s+عش", "Expanded «النظر» across blank separator p.164 (pp. 163–167)"),
        ("38", 559, 560, r"القسم\s+الثان[ىي]\s*:\s*الألفاظ\s+المتباينة", r"القسم\s+الثالث\s*:\s*الألفاظ\s+المترادفة", "Expanded «الألفاظ المتباينة» across page break p.559–560"),
        ("79", 559, 560, r"القسم\s+الثان[ىي]\s*:\s*الألفاظ\s+المتباينة", r"القسم\s+الثالث\s*:\s*الألفاظ\s+المترادفة", "Expanded «المتباين» across page break p.559–560"),
        ("389", 771, 780, None, r"المبحث\s+السادس", "Expanded «المصلحة المرسلة» across blank separator p.772 (pp. 771–780)"),
        ("391", 797, 801, None, r"المبحث\s+التاسع", "Expanded «الاستقراء» across blank separator p.798 (pp. 797–801)"),
        ("396", 811, 815, r"المبحث\s+الأول", r"المبحث\s+الثاني", "Expanded «الاجتهاد» across blank separator p.810 (pp. 811–815)"),
    ]
    for tid, p1, p2, spat, epat, note in shamil_expansions:
        txt = extract_slice(shamil_pages, p1, p2, spat, epat, cleaner=clean_shamil_text)
        if tid in terms_map and "shamil" in terms_map[tid] and len(txt) > len(terms_map[tid]["shamil"]["text"]):
            old_len = len(terms_map[tid]["shamil"]["text"])
            terms_map[tid]["shamil"]["pages"] = fmt_pages(p1, p2)
            terms_map[tid]["shamil"]["text"] = txt
            log["expandedShamilCutoffs"].append({
                "id": int(tid),
                "term": site_terms[tid]["term"],
                "pages": fmt_pages(p1, p2),
                "oldChars": old_len,
                "newChars": len(txt),
                "note": note,
            })

    # ------------------------------------------------------------------
    # 2. RECOVER VERIFIED MISSING TERMS & MISSING BOOK LINKS
    #    (Strictly excluding the 12 editorial terms #1-#10, #416, #417)
    # ------------------------------------------------------------------
    # Spec tuple: (tid, book_key, heading, p1, p2, start_pat, end_pat, prefix_label, category_tag)
    recoveries: list[tuple[str, str, str, int, int, str | None, str | None, str, str]] = [
        # --- A. 5 Recovered Arabic Particles in Sano ---
        ("100", "sano", "إلى", 79, 80, r"حرف\s+من\s+حروف\s+المعاني\s+ز?هي\s+لمن?تهى", r"الال[عت]ماس", "إلى: ", "particle"),
        ("102", "sano", "في", 323, 324, r"حرف\s+من\s+حروف\s+المعان[يى].{0,25}موضوع", r"الفيء\s*:", "في: ", "particle"),
        ("107", "sano", "بل", 105, 106, r"حرف\s+من\s+حروف\s+المعاني\s+يستعمل\s+في\s+اللفظ\s+المفرد", r"حرف\s+من\s+حروف\s+المعان[يى][؛،]?\s+وحرف\s+من\s+أحرف\s+الجواب", "بل: ", "particle"),
        ("109", "sano", "إذا", 47, 47, r"حرف\s+من\s+حروف\s+المعاني\s*\.\s*ز?هي\s+ظرف\s+لزر?مان\s+مستقبل", None, "إذا: ", "particle"),
        ("110", "sano", "إذ", 47, 47, r"حرف\s+من\s+حروف\s+المعاني\.\s*وهي\s+ظرف\s+زمان\s+مَضَى", r"\n\s*[/0-9A-Za-z]|حرف\s+من\s+حروف\s+المعاني\s*\.\s*ز?هي\s+ظرف", "إذ: ", "particle"),

        # --- B. Verified Missing Definitional / Synonym / Sub-Entry Terms ---
        ("21", "shamil", "الدال (اشتقاقات الدليل)", 127, 127, r"المطلب\s+الثالث", None, "", "subentry"),
        ("24", "sano", "المستدل عليه", 405, 405, r"لمُستَدَلَ\s+عليه", r"المستف", "المُستَدَلّ عليه: ", "subentry"),
        ("40", "sano", "العموم والخصوص من وجه", 301, 301, r"العموم\s+والخصوص\s+من\s+وجه", r"\n\s*عند\b|حرف\s+من\s+حروف|العنعنة", "", "synonym"),
        ("53", "shamil", "الحد الحقيقي التام", 44, 44, r"أولهما\s*:\s*الحد", r"ثانيهما\s*:\s*الحد", "", "subentry"),
        ("53", "sano", "الحد التام", 167, 167, r"هو\s+ما\s+كان\s+تعريفاً\s+للشيء\s+بذكر\s+تمام\s+ذات", None, "الحد التام: ", "synonym"),
        ("54", "shamil", "الحد الحقيقي الناقص", 44, 45, r"ثانيهما\s*:\s*الحد", r"أما\s+الحد|ثانيا\s*:|ثانياً\s*:|القسم\s+الثاني", "", "subentry"),
        ("54", "sano", "الحد الناقص", 168, 168, r"الخد\s+الناقص", r"الحدْ?س\s*:", "", "synonym"),
        ("74", "sano", "العلم الشخصي", 293, 293, r"العلّ?م\s+الشخصي", r"علم\s+الخاص", "", "exact"),
        ("76", "sano", "علم الجنس", 293, 293, r"عَلَم\s+الجد?نس|عَلَم\s+الجدس", r"العلّ?م\s+الشخصي", "", "exact"),
        ("83", "sano", "الإيمان", 98, 98, r"الإي?مان\s*:", r"الإيهام\s*:", "", "exact"),
        ("86", "shamil", "المجاز العقلي (مجاز الإسناد)", 585, 586, r"القسم\s+الثاني\s*:\s*المجاز\s+العقلي|المجاز\s+العقلي|القسم\s+الثاني\s*:\s*مجاز\s+الإسناد|أشاب\s+الصغير", r"المطلب\s+السادس\s+والعشرون", "", "synonym"),
        ("94", "shamil", "الاسم المشتق", 555, 555, r"القسم\s+الثان[ىي]\s*:\s*ا\s*لاسم\s+المشتق", None, "", "subentry"),
        ("112", "sano", "الحسن والقبح", 175, 176, r"الحسل?ن\s*:\s*من\s+حَسنَ", r"الحسن\s+لذات|الحسن\s+لذائ|الحسنة\s*:", "", "exact"),
        ("114", "shamil", "دلالة الإلهام", 805, 805, r"المبحث\s+العاشر", r"المبحث\s+الحاد", "", "exact"),
        ("152", "sano", "السكر", 231, 231, r"السش?كر\s*:", r"السكوت\s*:", "", "synonym"),
        ("194", "sano", "المعنعن", 421, 421, r"لمعنع?م?َن\s*:", r"مَغْنى|المعن[يى]\s*:|اسم\s+يطلق\s+على\s+القياس|المعيار|المغالطة", "", "exact"),
        ("212", "sano", "الالتماس", 80, 80, r"الال[عت]ماس\s*:", r"الإلحاق\s*:", "", "exact"),
        ("231", "shamil", "النهي عن متعدد", 618, 619, r"أولها\s*:\s*أن\s+يكون\s+كل\s+فعل\s+بخصوصه|أقسام\s+النهي\s+عن\s+متعدد|تعريف\s+النهي\s+عن\s+متعدد", r"المطلب\s+الثالث\s+والثلاثون", "", "subentry"),
        ("243", "sano", "الجمع المنكر", 156, 156, r"الجمع\s+الم[بن]كر", r"الجملة|الجمع\s+المعرف|الجمهور|الجن", "", "exact"),
        ("248", "shamil", "المخصصات المتصلة", 634, 634, r"القسم\s+الثاني\s*:\s*من\s+أقسام\s+المخص", None, "", "subentry"),
        ("251", "sano", "الاستثناء المتصل", 49, 49, r"الاست[ثش]+اء\s+المتصل", r"الاست[ثش]+اء\s+المستغرق", "", "exact"),
        ("253", "sano", "الاستثناء المستغرق", 49, 49, r"الاست[ثش]+اء\s+المستغرق", r"الاست[ثش]+اء\s+المنقطع", "", "exact"),
        ("260", "sano", "العموم والخصوص من وجه", 301, 301, r"العموم\s+والخصوص\s+من\s+وجه", r"\n\s*عند\b|حرف\s+من\s+حروف|العنعنة", "", "exact"),
        ("269", "shamil", "التأويل القريب (الصحيح)", 597, 597, r"القسم\s+الأول\s*:\s*التأويل\s+القريب", r"القسم\s+الثاني\s*:\s*التأويل\s+البعيد", "", "synonym"),
        ("269", "sano", "التأويل القريب", 115, 115, r"التأويل\s+القريب", r"التبادر|التأويل\s+الفاسد|التباين|التبرع|التبع", "", "synonym"),
        ("272", "shamil", "التأويل البعيد", 597, 597, r"القسم\s+الثاني\s*:\s*التأويل\s+البعيد", None, "", "synonym"),
        ("272", "sano", "التأويل البعيد", 114, 114, r"التأويل\s+البعيد", r"التأويل\s+القريب|التأويل\s+الصحيح", "", "synonym"),
        ("294", "shamil", "حصر المبتدأ في الخبر", 654, 654, r"حصر\s+المبتدأ|النوع\s+الثاني\s+عشر|النوع\s+العاشر", None, "", "exact"),
        ("330", "shamil", "النص الظاهر على العلة", 703, 704, r"الطريق\s+الثاني\s*:\s*النص\s+الظاهر", r"الطريق\s+الثالث\s*:\s*الإجماع", "", "exact"),
        ("360", "shamil", "الكسر", 737, 737, r"القادح\s+الخامس\s+عشر\s*:\s*الكسر", r"القادح\s+السادس\s+عشر", "", "exact"),
        ("360", "sano", "الكسر", 360, 361, r"الكسر\s*:\s*الح?زء", r"الكسب|الكفاءة|الكفارة|الكلام", "", "exact"),
        ("361", "shamil", "الكسر (النقض المكسور)", 737, 737, r"القادح\s+الخامس\s+عشر\s*:\s*الكسر", r"القادح\s+السادس\s+عشر", "", "synonym"),
        ("361", "sano", "الكسر (النقض المكسور)", 360, 361, r"الكسر\s*:\s*الح?زء", r"الكسب|الكفاءة|الكفارة|الكلام", "", "synonym"),
        ("367", "sano", "الفرق", 314, 315, r"اْ?فَرقٌ?\s*:\s*خح?لاف", r"الفرقان\s*:", "", "exact"),
        ("374", "sano", "فرض في الدليل / الفرض والبناء", 313, 314, r"فرض\s+في\s+الدليل", r"الفرع\s*:", "", "exact"),
        ("398", "shamil", "المجتهد في المذهب", 663, 664, r"أولهما\s*:\s*المجتهد\s+في\s+المذهب", r"ثانيهما\s*:\s*المجتهد\s+في\s+الفتوى", "", "exact"),
        ("403", "sano", "التوقف", 150, 150, r"التوقف\s*:", r"التوقيت\s*:", "", "synonym"),
        ("406", "sano", "المفتي", 422, 422, r"العا\s*لي\s+الذي\s+تحققت", None, "المفتي: ", "exact"),
        ("407", "sano", "المستفتي", 405, 405, r"المستف", r"المستفيد\s*:", "المستفتي: ", "exact"),

        # --- C. Missing Individual Book Links on Already-Linked Terms ---
        ("205", "shamil", "الأخذ بأقل ما قيل", 802, 804, r"المبحث\s+التاسع", r"المبحث\s+العاشر", "", "missing_book_link"),
        ("329", "shamil", "النص الصريح على العلة", 703, 703, r"الطريق\s+الأول\s*:\s*النص\s+الصريح", r"الطريق\s+الثاني\s*:\s*النص\s+الظاهر", "", "missing_book_link"),
    ]

    # Cleanly slice Sano «القبح» (p.326) and «القبيح» (p.326-327) without adjacent entries
    qobh_part1 = extract_slice(
        sano_pages, 326, 326,
        r"(?:لفح|القبح)\s+الشناعة",
        r"القِبّ?لة",
        cleaner=clean_sano_text,
    )
    qobh_part1 = re.sub(r"^(?:لفح|القبح)\s+", "القُبْح: ", qobh_part1)
    qobh_part2 = extract_slice(
        sano_pages, 326, 327,
        r"«\s*ما\s+كان\s+منافراً\s+للط[بي]ع",
        r"الق[حت]ل\s*:",
        cleaner=clean_sano_text,
    )
    qobh_text = "\n\n".join(p for p in [qobh_part1, ("القبيح:\n" + qobh_part2) if qobh_part2 else ""] if p)

    page_map = {"shamil": shamil_pages, "sano": sano_pages, "nashaa": nashaa_pages}
    cleaner_map = {"shamil": clean_shamil_text, "sano": clean_sano_text, "nashaa": clean_nashaa_text}

    newly_recovered_tids: set[str] = set()
    for tid, bk, heading, p1, p2, spat, epat, pref, tag in recoveries:
        assert tid not in EDITORIAL_IDS, f"Refusing to link editorial term #{tid}"
        was_unlinked = tid not in terms_map
        txt = extract_slice(page_map[bk], p1, p2, spat, epat, cleaner=cleaner_map[bk])
        if pref and not txt.startswith(pref.strip()):
            txt = pref + txt
        if tid == "112" and bk == "sano" and qobh_text:
            txt = txt + "\n\n" + qobh_text
            pages_label = "ص 175–176، 326–327"
        else:
            pages_label = fmt_pages(p1, p2)

        if len(txt) < 40:
            print(f"SKIPPING short extraction #{tid} [{bk}] ({len(txt)} chars): {txt!r}")
            continue

        terms_map.setdefault(tid, {})
        terms_map[tid][bk] = {
            "heading": heading,
            "pages": pages_label,
            "text": txt,
        }
        rec_info = {
            "id": int(tid),
            "term": site_terms[tid]["term"],
            "book": bk,
            "heading": heading,
            "pages": pages_label,
            "chars": len(txt),
            "tag": tag,
        }
        if was_unlinked or tid in newly_recovered_tids:
            newly_recovered_tids.add(tid)
            log["recoveredNewTerms"].append(rec_info)
        else:
            log["recoveredBookLinksOnExistingTerms"].append(rec_info)

    # ------------------------------------------------------------------
    # 3. GLOBAL QA PASS: CLEAN OCR NOISE, HEADERS & BOUNDARY BLEEDS ON ALL ENTRIES
    # ------------------------------------------------------------------
    for tid in sorted(terms_map.keys(), key=int):
        if tid in EDITORIAL_IDS:
            del terms_map[tid]
            continue
        row = terms_map[tid]
        for bk in list(row.keys()):
            entry = row[bk]
            old_txt = entry["text"]
            new_txt = cleaner_map[bk](old_txt)
            if bk == "sano":
                new_txt, trimmed, reason = repair_sano_bleed(tid, new_txt, entry.get("pages", ""))
                if trimmed:
                    log["trimmedBleeds"].append({
                        "id": int(tid),
                        "term": site_terms[tid]["term"],
                        "book": bk,
                        "oldChars": len(old_txt),
                        "newChars": len(new_txt),
                        "reason": reason,
                    })
            if new_txt != old_txt:
                entry["text"] = new_txt
                log["cleanedArtifactCounts"][bk] += 1

    # Re-sort terms_map numerically by term ID and preserve book order shamil -> sano -> nashaa
    ordered_terms: dict[str, dict[str, Any]] = {}
    for tid in sorted(terms_map.keys(), key=int):
        row = terms_map[tid]
        ordered_row = {bk: row[bk] for bk in ("shamil", "sano", "nashaa") if bk in row and row[bk].get("text")}
        if ordered_row:
            ordered_terms[tid] = ordered_row

    # Update metadata
    s_cnt = sum(1 for v in ordered_terms.values() if "shamil" in v)
    n_cnt = sum(1 for v in ordered_terms.values() if "sano" in v)
    h_cnt = sum(1 for v in ordered_terms.values() if "nashaa" in v)
    c3 = sum(1 for v in ordered_terms.values() if len(v) == 3)
    c2 = sum(1 for v in ordered_terms.values() if len(v) == 2)
    c1 = sum(1 for v in ordered_terms.values() if len(v) == 1)
    c0 = len(site_terms) - len(ordered_terms)

    data["terms"] = ordered_terms
    data.setdefault("meta", {})
    data["meta"].update({
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "totalGlossaryTerms": len(site_terms),
        "termsWithSources": len(ordered_terms),
        "termsWithoutSources": c0,
        "countsByBook": {"shamil": s_cnt, "sano": n_cnt, "nashaa": h_cnt},
    })

    SOURCES_JS.write_text(
        prefix + "window.TERMS_SOURCES_DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )

    log["after"] = {
        "termsWithSources": len(ordered_terms),
        "termsWithoutSources": c0,
        "shamil": s_cnt,
        "sano": n_cnt,
        "nashaa": h_cnt,
        "distribution": {"3_sources": c3, "2_sources": c2, "1_source": c1, "0_sources": c0},
        "newlyRecoveredTermIds": sorted(newly_recovered_tids, key=int),
    }

    QA_LOG_JSON.parent.mkdir(parents=True, exist_ok=True)
    QA_LOG_JSON.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Sync build summary JSON
    rep = json.loads(SUMMARY_JSON.read_text(encoding="utf-8")) if SUMMARY_JSON.is_file() else {}
    rep.update({
        "totalGlossaryTerms": len(site_terms),
        "termsWithSources": len(ordered_terms),
        "termsWithoutSources": c0,
        "countsByBook": {"shamil": s_cnt, "sano": n_cnt, "nashaa": h_cnt},
        "distribution": {"3_sources": c3, "2_sources": c2, "1_source": c1, "0_sources": c0},
        "phase6RecoveredTermIds": sorted(newly_recovered_tids, key=int),
    })
    SUMMARY_JSON.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("=== PHASE 6 QA & RECOVERY SUMMARY ===")
    print(f"Terms linked: {log['before']['termsWithSources']} -> {len(ordered_terms)} (+{len(newly_recovered_tids)} recovered terms!)")
    print(f"By book: shamil {log['before']['shamil']}->{s_cnt}, sano {log['before']['sano']}->{n_cnt}, nashaa {log['before']['nashaa']}->{h_cnt}")
    print(f"Distribution: 3 books={c3}, 2 books={c2}, 1 book={c1}, 0 books={c0} (incl. 12 editorial)")
    print(f"Expanded Shamil cutoffs: {len(log['expandedShamilCutoffs'])}")
    print(f"Trimmed Sano bleeds: {len(log['trimmedBleeds'])}")
    print(f"Entries cleaned of headers/OCR noise: {log['cleanedArtifactCounts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
