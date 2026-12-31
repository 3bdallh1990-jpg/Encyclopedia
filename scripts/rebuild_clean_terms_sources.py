#!/usr/bin/env python3
"""
Rebuild `data/terms_sources.js` & `data/terms_sources/cat_*.js` from the clean
layout-aware re-extracted JSONL files (`sources/terms_texts/*_clean_pages.jsonl`).

Features:
1. Preserves all 417 curated term links across the 500 site terms, keeping exact
   entry start/end boundaries (including multi-range entries).
2. Applies deep Arabic orthographic & linguistic restoration (split-letter
   rejoining, guillemet/comma repair, Usul OCR typo corrections, Sano clean
   bilingual English headword formatting, Nashaa ornament removal).
3. Separates all footnotes strictly out of the body prose into Tahbir-compatible
   structure:
     - Body text uses sequential inline tokens: `{{FN:1}}`, `{{FN:2}}`, ...
     - Footnotes array: `[{"num": "1", "text": "...", "page": "ص 27"}, ...]`
   Enforces 100% 1-to-1 parity between inline `{{FN:n}}` tokens and `footnotes`.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
TERMS_SOURCES_JS = REPO_ROOT / "data" / "terms_sources.js"
USUL_TERMS_JS = REPO_ROOT / "data" / "usul-terms-data.js"
SOURCES_DIR = REPO_ROOT / "sources" / "terms_texts"
REPORT_JSON = REPO_ROOT / "reports" / "terms_audit" / "clean_rebuild_report.json"

JSONL_FILES = {
    "shamil": SOURCES_DIR / "shamil_clean_pages.jsonl",
    "sano": SOURCES_DIR / "sano_clean_pages.jsonl",
    "nashaa": SOURCES_DIR / "nashaa_clean_pages.jsonl",
}

DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
BIDI_CTRL_RE = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069\uFEFF]")
DIGIT_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
PERSIAN_TRANS = str.maketrans({"ک": "ك", "ی": "ي", "ۀ": "ة", "ھ": "ه"})

# Scholar/Book keyword mapping for contextual footnote anchoring when OCR missed a superscript
FOOTNOTE_CONTEXT_HINTS: list[tuple[str, list[str]]] = [
    ("الخصائص", ["ابن جني", "جني", "أغراضهم"]),
    ("مقدمة ابن خلدون", ["ابن خلدون", "خلدون", "اصطلاحاتهم"]),
    ("اللمع", ["الشيرازي", "أبو إسحاق", "اللغات"]),
    ("الكافية", ["إمام الحرمين", "الجويني"]),
    ("البرهان", ["إمام الحرمين", "الجويني"]),
    ("أصوله", ["ابن مفلح", "مفلح"]),
    ("كشف الأسرار", ["البخاري", "عبدالعزيز", "عبد العزيز", "البزدوي"]),
    ("ابن الحاجب", ["الأيجي", "الإيجي", "العضد", "عضد الدين", "ابن الحاجب"]),
    ("المستصفى", ["الغزالي", "أبو حامد"]),
    ("المعتمد", ["أبو الحسين", "البصري", "ابن العربي"]),
    ("الإحكام", ["الآمدي", "ابن حزم"]),
    ("شرح مختصر الروضة", ["الطوفي", "نجم الدين"]),
    ("جمع الجوامع", ["المحلي", "السبكي", "ابن السبكي"]),
    ("التقرير والتحرير", ["ابن أمير الحاج", "أمير الحاج"]),
    ("البحر المحيط", ["الزركشي"]),
    ("شرح تنقيح", ["القرافي", "الشوشاوي"]),
    ("رفع النقاب", ["الشوشاوي"]),
    ("الموافقات", ["الشاطبي"]),
    ("المحصول", ["الرازي", "الفخر"]),
    ("روضة الناظر", ["ابن قدامة", "الموفق"]),
    ("التحبير", ["المرداوي"]),
    ("الكوكب المنير", ["ابن النجار", "الفتوحي"]),
    ("المسودة", ["آل تيمية", "ابن تيمية"]),
    ("فواتح الرحموت", ["ابن نظام", "الأنصاري"]),
    ("مسلم الثبوت", ["ابن عبد الشكور"]),
    ("تيسير التحرير", ["أمير بادشاه"]),
    ("لسان العرب", ["ابن منظور"]),
    ("القاموس", ["الفيروزآبادي"]),
    ("تاج العروس", ["الزبيدي"]),
    ("مقاييس اللغة", ["ابن فارس"]),
    ("الصحاح", ["الجوهري"]),
    ("المصباح المنير", ["الفيومي"]),
    ("التعريفات", ["الجرجاني"]),
    ("الكليات", ["الكفوي"]),
    ("إيساغوجي", ["المناطقة", "الأبهري"]),
    ("الشمسية", ["الجرجاني", "الكاتبي"]),
]

# High-precision curated Arabic OCR typo replacements (whole-word or unambiguous phrase patterns)
EXACT_OCR_FIXES: list[tuple[re.Pattern[str], str]] = [
    # Split Arabic letters & particles (match after whitespace, quotes, or parens — any non-Arabic char)
    (re.compile(r"(?<![\u0621-\u064A])ا\s+ل([\u0621-\u064A]{2,})"), r"ال\1"),
    (re.compile(r"(?<![\u0621-\u064A])وا\s+ل([\u0621-\u064A]{2,})"), r"وال\1"),
    (re.compile(r"(?<![\u0621-\u064A])فا\s+ل([\u0621-\u064A]{2,})"), r"فال\1"),
    (re.compile(r"(?<![\u0621-\u064A])با\s+ل([\u0621-\u064A]{2,})"), r"بال\1"),
    (re.compile(r"(?<![\u0621-\u064A])كا\s+ل([\u0621-\u064A]{2,})"), r"كال\1"),
    (re.compile(r"(?<![\u0621-\u064A])إ\s+ل([\u0621-\u064A]{2,})"), r"ال\1"),
    (re.compile(r"(?<![\u0621-\u064A])ل\s+ل([\u0621-\u064A]{3,})"), r"ال\1"),
    (re.compile(r"(?<![\u0621-\u064A])با\s+له\b"), "بالله"),
    (re.compile(r"\bوقا\s+ل\b"), "وقال"),
    (re.compile(r"\bقا\s+ل\b"), "قال"),
    (re.compile(r"\bب\s*:\s*أنه\b"), "بأنه"),
    (re.compile(r"\bب\s+أنه\b"), "بأنه"),
    (re.compile(r"\bب\s+أنها\b"), "بأنها"),
    (re.compile(r"\bب\s+أن\b"), "بأن"),
    (re.compile(r"\bالقيا\s+س\b"), "القياس"),
    (re.compile(r"\bالمحدو\s+د\b"), "المحدود"),
    (re.compile(r"\bلإثبات\s+مثل\s+حكم"), "«إثبات مثل حكم"),
    (re.compile(r"\bلإثئبات\s+مثل\s+حكم"), "«إثبات مثل حكم"),
    (re.compile(r"\bلإنسان»"), "«الإنسان»"),
    (re.compile(r"\bب«"), "بـ«"),
    (re.compile(r"\bل«"), "لـ«"),
    # Specific verified Usul OCR word repairs
    (re.compile(r"\bالحفيفة\b"), "الحقيقة"),
    (re.compile(r"\bحفيقته\b"), "حقيقته"),
    (re.compile(r"\bارتابط\b"), "ارتباط"),
    (re.compile(r"\bبلففظ[\u064B-\u065F]*"), "بلفظٍ"),
    (re.compile(r"\bبلفف[\u064B-\u065F]*"), "بلفظٍ"),
    (re.compile(r"\bآض\b"), "آخر"),
    (re.compile(r"\bخحاص[\u064B-\u065F]*ة\b"), "خاصَّة"),
    (re.compile(r"\bخاض[\u064B-\u065F]*ة\b"), "خاصَّة"),
    (re.compile(r"\bخحواص[\u064B-\u065F]*"), "خواص"),
    (re.compile(r"\bخو\s+خواص[\u064B-\u065F]*"), "خواص"),
    (re.compile(r"\bخواصٌ\b|\bخواصٌ(?=\s)"), "خواص"),
    (re.compile(r"\bنخواص[\u064B-\u065F]*"), "خواص"),
    (re.compile(r"\bالإمان\b"), "الإيمان"),
    (re.compile(r"\bالإبمان\b"), "الإيمان"),
    (re.compile(r"\bالإجمان\b"), "الإيمان"),
    (re.compile(r"\bبذذكر\b"), "بذكر"),
    (re.compile(r"\bالقراقي\b"), "القرافي"),
    (re.compile(r"\bمظردًا\b"), "مطردًا"),
    (re.compile(r"\bمظرداً\b"), "مطرداً"),
    (re.compile(r"\bيظرد\b"), "يطرد"),
    (re.compile(r"\bمانًا\b"), "مانعًا"),
    (re.compile(r"\bماناً\b"), "مانعاً"),
    (re.compile(r"\bإثبان[ًّا]+\b"), "إثباتًا"),
    (re.compile(r"\bتنبيان\b"), "تنبيهان"),
    (re.compile(r"\bالتبيه\b"), "التنبيه"),
    (re.compile(r"\bصدكًا\b"), "صدقًا"),
    (re.compile(r"\bكدبًا\b"), "كذبًا"),
    (re.compile(r"\bاللعدُّ\b"), "التعدد"),
    (re.compile(r"\bالطلرد\b"), "الطرد"),
    (re.compile(r"\bالتلرد\b"), "الطرد"),
    (re.compile(r"\bالطكرد\b"), "الطرد"),
    (re.compile(r"\bاللرد\b"), "الطرد"),
    (re.compile(r"\bالشَّبر\s+والتقسيم\b"), "السَّبر والتقسيم"),
    (re.compile(r"\bالسير\s+والاختبار\b"), "السبر والاختبار"),
    (re.compile(r"\b[خح]ُ?[دذًّ]+\s+القياس\b"), "حدُّ القياس"),
    (re.compile(r"\bعشر\s+شرا\b"), "عشر شرطًا"),
    (re.compile(r"\bعشر\s+شرطا\b"), "عشر شرطًا"),
    (re.compile(r"\bالشي(?=\s|[،؛\.\:])"), "الشيء"),
    (re.compile(r"\bللشي(?=\s|[،؛\.\:])"), "للشيء"),
    (re.compile(r"\bالي(?=\s+[\u0621-\u064A])"), "التي"),
    (re.compile(r"\bالتى\b"), "التي"),
    (re.compile(r"\bالذى\b"), "الذي"),
    (re.compile(r"\bفى\b"), "في"),
    (re.compile(r"\bغاباً\b"), "غالباً"),
    (re.compile(r"\bتحريح\b"), "تجريح"),
    (re.compile(r"\bتحريخ\b"), "تجريح"),
    (re.compile(r"\bتجريحخ\b"), "تجريح"),
    (re.compile(r"\bأويمذهب\b"), "أو بمذهب"),
    (re.compile(r"\bالعمسك\b"), "التمسك"),
    (re.compile(r"\bيتقسم\s+إليها\b"), "ينقسم إليها"),
    (re.compile(r"\bيُعيّر\s+عنه\b"), "يُعبّر عنه"),
    (re.compile(r"\bيُستَى\b"), "يُسمَّى"),
    (re.compile(r"\bفقول\s*:"), "فنقول:"),
    (re.compile(r"\bأشبه\s+لفظ\s+[“\"']?مع\b"), "أشبه لفظ سَمِعَ"),
    (re.compile(r"\bأشبه\s+لفظ\s+سبع\b"), "أشبه لفظ سَمِعَ"),
    (re.compile(r"\bلفظ\s+سيمع\b"), "لفظ سَمِعَ"),
    (re.compile(r"\bمرادف\s+له\s+علوم\b"), "مرادف له، معلوم"),
    (re.compile(r"\bالغوية\s*:"), "«لغوية:"),
    (re.compile(r"\bاللغةه\b"), "اللغة»"),
    (re.compile(r"\bاللغةم\b"), "اللغة»"),
    (re.compile(r"\bبهاء\b"), "بها»"),
    (re.compile(r"\bالعُقّار\b"), "العُقار"),
    (re.compile(r"\bالعضَنفر\b"), "الغضنفر"),
    (re.compile(r"\bالغضتفر\b"), "الغضنفر"),
    (re.compile(r"\bالعْضفُرٌ\b"), "والغضنفر"),
    (re.compile(r"\bالفقار\s+والغضنفر\b"), "العقار والغضنفر"),
    (re.compile(r"\bالحْمْنُ\b"), "الخمر"),
    (re.compile(r"\bقلف\s+الخمر\b"), "فلفظ الخمر"),
    (re.compile(r"\bمرادض\b"), "مرادف"),
    (re.compile(r"\bدئّقت\b"), "دقّقت"),
    (re.compile(r"\bدثّقت\b"), "دقّقت"),
    (re.compile(r"\bيُوتي\b"), "يُؤتى"),
    (re.compile(r"\bصادفًا\b"), "صادقًا"),
    (re.compile(r"\bمصدذِّر\b"), "مصدَّر"),
    (re.compile(r"\bصذِّر\b"), "صُدِّر"),
    (re.compile(r"\bالأيجي\b"), "الإيجي"),
    (re.compile(r"\b١\.ه\."), "اهـ."),
    (re.compile(r"\bا\.ه\."), "اهـ."),
    (re.compile(r"\bاها»"), "اهـ،"),
    (re.compile(r"\b١هـ\b"), "اهـ"),
    (re.compile(r"\bبعضر,\b"), "بعض"),
    (re.compile(r"\bانتقى\s+المحدود\b"), "انتفى المحدود"),
    (re.compile(r"\bالشيرازي\s*\(47[17]\)"), "الشيرازي (476)"),
    (re.compile(r"\bابن\s+العربي\s*\((?:؟84|847|5947|547)\)"), "ابن العربي (543)"),
    (re.compile(r"\bالمحلي\s*\(874\)"), "المحلي (864)"),
    (re.compile(r"\bابن\s+أمير\s+الحاج\s*\((?:897/4|8974|8749)\)"), "ابن أمير الحاج (879)"),
    (re.compile(r"\bفي\s+شرح\s+اللمع\s*\(1/141\)"), "في شرح اللمع (1/146)"),
    (re.compile(r"\bفي\s+أصوله\s*\(1/44-44\)"), "في أصوله (1/43-44)"),
    (re.compile(r"\bتقيح\s+الفصول\b"), "تنقيح الفصول"),
    (re.compile(r"\bمنله\b"), "منه"),
    (re.compile(r"\bاها([،\.\s])"), r"اهـ\1"),
    (re.compile(r"\bحذ\s+وتعريف\b"), "حدّ وتعريف"),
    (re.compile(r"\bحل\s+وتعريف\b"), "حدّ وتعريف"),
    (re.compile(r"\bالح\s+وهو\b"), "الحدّ وهو"),
    (re.compile(r"\bكل\s+حدٌٍ\b"), "كل حدٍّ"),
    (re.compile(r"\bالحد[\u064B-\u0652]{2,}"), "الحدّ"),
    (re.compile(r"\bحد[\u064B-\u0652]{2,}"), "حدّ"),
    (re.compile(r"\bحُدٍّ\b"), "حُدَّ"),
    (re.compile(r"\bشرطاً\s*هي\b"), "شرطًا هي"),
    (re.compile(r"\bأحدها\s*:\s*"), "أحدها: "),
    # Rejoin single detached trailing non-word Arabic consonant after non-connecting letter (e.g. حيوا ن -> حيوان, القيا س -> القياس)
    (re.compile(r"([\u0621-\u064A]{2,}[اوذرزد])\s+([نتدرسعقيضطظحخذزشغ])(?=\s|[،؛\.\:\!\؟»]|$)"), r"\1\2"),
    # Remove impossible stacked tanween/diacritic OCR artifacts (e.g. ٌٍ -> ّ)
    (re.compile(r"[\u064B-\u064D]{2,}"), "ّ"),
    # Tanween-fath + alif + stray ء (Arabic comma misread as hamza: مانعًاء -> مانعًا،)
    (re.compile(r"([\u0621-\u064A]ًا)ء(?=\s|$)"), r"\1،"),
    (re.compile(r"([\u0621-\u064A]اً)ء(?=\s|$)"), r"\1،"),
    # Fix stray period+comma `.،` -> `.`
    (re.compile(r"\.\s*،"), "."),
    # Fix flipped footnote page refs `(ص )21` or `(ص،)866` -> `(ص 21)`
    (re.compile(r"\(\s*ص\s*[،,\.]?\s*\)\s*(\d{1,4})"), r"(ص \1)"),
    # Fix stray `ال البخاري` from margin noise
    (re.compile(r"\bال\s+(ال[\u0621-\u064A]{3,})"), r"\1"),
]

# Known pure Arabic running header / noise line patterns to drop
DROP_LINE_RE = re.compile(
    r"^(?:"
    r"[\s\d٠-٩۰-۹\.\-\،\؛\:\«\»\"'”“\*\+•©®™\|/\\\[\]\(\)_~<>=\?!#❖❧]+|"
    r"(?:قالانا|ناقانا|قانثانا|اانا|نالا|نالانا|فنا|احم|ال|زاب\s+مسا|نار\s+سسا|بيطاي.*|يشا\s+س#.*|رطا.*|كار\s+ا\s+سيا)|"
    r"(?:الشامل|التامل|الامل)[\s:؛،\.\-]*في\s+حدود\s+وتعري.*|"
    r"المصطلحات\s+الأصولية\s+نشأتها\s+وتسلسلها\s+التاريخي.*|"
    r"(?:[\d٠-٩\s\|'\"\.]*)حرف\s+[\u0621-\u064A]{2,12}\s*[\d٠-٩]*"
    r")$"
)


def norm_ar(s: str) -> str:
    s = DIACRITICS_RE.sub("", BIDI_CTRL_RE.sub("", str(s or "")))
    s = s.translate(PERSIAN_TRANS).translate(DIGIT_TRANS)
    s = re.sub(r"[أإآٱ]", "ا", s)
    s = s.replace("ة", "ه").replace("ى", "ي")
    s = re.sub(r"[^\u0621-\u064A0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_page_ranges(pages_str: str) -> list[tuple[int, int]]:
    """Parse strings like 'ص 26–37', 'ص 175–176، 326–327', 'ص 420 وص 72', 'ج2، ص 1077–1080'."""
    s = str(pages_str or "").translate(DIGIT_TRANS)
    # Strip volume prefix like 'ج2،' or 'ج 1،'
    s = re.sub(r"ج\s*\d+\s*[،,؛;]?\s*", "", s)
    ranges: list[tuple[int, int]] = []
    # Split on Arabic/Latin separators (؛ ، , و)
    parts = re.split(r"[؛،,]+|\s+و\s*", s)
    for part in parts:
        nums = [int(x) for x in re.findall(r"\d+", part)]
        if not nums:
            continue
        if len(nums) == 1:
            ranges.append((nums[0], nums[0]))
        else:
            lo, hi = nums[0], nums[1]
            if hi < lo:
                lo, hi = hi, lo
            if hi - lo > 60:
                ranges.append((nums[0], nums[0]))
                ranges.append((nums[1], nums[1]))
            else:
                ranges.append((lo, hi))
    return ranges


def load_clean_jsonl(path: Path) -> dict[int, dict[str, Any]]:
    data: dict[int, dict[str, Any]] = {}
    if not path.exists():
        return data
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            rec = json.loads(ln)
            data[int(rec["page"])] = rec
    return data


def _strip_old_trailing_footnotes(old_text: str) -> str:
    """Strip obvious old inline footnotes from legacy text to get clean end signature."""
    lines = [l.strip() for l in old_text.splitlines() if l.strip()]
    while lines and re.match(r"^(?:\(\s*[\d٠-٩؟©ه]{0,2}\s*\)|[\.\)]\s*[\d٠-٩]+/[\d٠-٩]+\(|انظر\s*:|المرجع\s+السابق)", lines[-1]):
        lines.pop()
    return "\n".join(lines)


def _token_overlap_score(sig_tokens: list[str], candidate_text: str) -> float:
    if not sig_tokens:
        return 0.0
    cand_set = set(norm_ar(candidate_text).split())
    if not cand_set:
        return 0.0
    hits = sum(1 for t in sig_tokens if t in cand_set)
    return hits / len(sig_tokens)


def find_slice_line_index(lines: list[str], sig_text: str, from_end: bool = False) -> int | None:
    """Find best matching line index in `lines` for a start or end text signature."""
    sig_words = [w for w in norm_ar(sig_text).split() if len(w) >= 2]
    if not sig_words:
        return None
    if from_end:
        sig_words = sig_words[-10:]
    else:
        sig_words = sig_words[:10]

    best_idx: int | None = None
    best_sc = 0.0
    n = len(lines)
    for i in range(n):
        # Evaluate a 3-line window around line i
        win = " ".join(lines[max(0, i - 1):min(n, i + 2)]) if from_end else " ".join(lines[i:min(n, i + 3)])
        sc = _token_overlap_score(sig_words, win)
        # Prefer exact match on line i itself
        sc_line = _token_overlap_score(sig_words[:4] if not from_end else sig_words[-4:], lines[i])
        total = sc * 0.7 + sc_line * 0.3
        if total > best_sc or (from_end and abs(total - best_sc) < 0.02 and total >= 0.35):
            best_sc = total
            best_idx = i
    if best_sc < 0.25:
        return None
    return best_idx


def _fix_unbalanced_guillemets_and_commas(text: str) -> str:
    """
    In Arabic printed books, OCR frequently misreads Arabic comma `،` as `»`
    or trailing `ء`. Fix `»»` -> `»،` and lone unbalanced `»` -> `،`.
    """
    # Fix double closing guillemets `»»` -> `»،`
    text = text.replace("»»", "»،")
    # Fix `««` -> `«`
    text = text.replace("««", "«")

    # Walk char-by-char to fix unbalanced closing » (only outside {{FN:...}} / {{FN_MARK}})
    out: list[str] = []
    depth = 0
    for ch in text:
        if ch == "«":
            depth += 1
            out.append(ch)
        elif ch == "»":
            if depth > 0:
                depth -= 1
                out.append(ch)
            else:
                out.append("،")
        else:
            out.append(ch)
    res = "".join(out)
    # Fix trailing `ء` misread for Arabic comma `،` after ha/na/ma/dha or consonants
    res = re.sub(r"(?:ها|نا|ما|ذا)ء(?=\s|$)", lambda m: m.group(0)[:-1] + "،", res)
    res = re.sub(
        r"([\u0621-\u064A]{2,})ء(?=\s|$)",
        lambda m: (m.group(1) + "،") if m.group(1)[-1] not in ("ا", "ي", "و", "ى", "أ", "إ", "آ") else m.group(0),
        res,
    )
    return res


def deep_clean_arabic_line(line: str, book_key: str) -> str:
    """Apply comprehensive OCR cleanup to a single line while preserving {{FN_MARK}} and «EN:...»."""
    s = BIDI_CTRL_RE.sub("", line).translate(PERSIAN_TRANS).strip()
    if not s:
        return ""

    # Temporarily protect clean English glosses in Sano: «EN:...»
    en_gloss = ""
    m_en = re.search(r"\s*«EN:([^»]+)»\s*$", s)
    if m_en:
        en_gloss = m_en.group(1).strip()
        s = s[:m_en.start()].strip()

    # Temporarily protect {{FN_MARK}} and {{FN:n}} tokens
    s = s.replace("{{FN_MARK}}", "\uE001")
    fn_saved: list[str] = []

    def _save_fn(m: re.Match[str]) -> str:
        fn_saved.append(m.group(0))
        return f"\uE002{len(fn_saved)-1}\uE003"

    s = re.sub(r"\{\{FN:\d+\}\}", _save_fn, s)

    # Drop pure noise / running header lines
    s_no_tok = s.replace("\uE001", "").strip()
    if not s_no_tok or DROP_LINE_RE.match(s_no_tok):
        return ""
    if len(re.findall(r"[\u0621-\u064A]", s_no_tok)) < 2 and not re.match(r"^[0-9٠-٩]{1,2}\s*[\-\)]", s_no_tok):
        return ""

    # Book-specific leading ornament cleanup
    if book_key == "nashaa":
        # Clean floral ornament & multi-word OCR margin noise before المطلب / المبحث
        s = re.sub(r"^(?:[^\u0621-\u064A]{0,6}|(?:رم\s+في|في|رم|م|حي|ع|ل|ن)\s+)+(المطلب\s+)", r"\1", s)
        s = re.sub(r"^(?:[^\u0621-\u064A]{0,6}|(?:ال|ل|م)\s+)+(المبحث\s+)", r"\1", s)
        s = re.sub(r"^(المبحث\s+[\u0621-\u064A]+)\s+[ل١1\|\[\]]+$", r"\1", s)
        # Normalize numbered list items at line start: `-١ ابن العربي` / `"- الآمدي` / `» - الطوفي` / `؛ - المحلي`
        s = re.sub(r"^[«»\"'؛،\.\-\s]*-\s*([١1])\s+", "1 - ", s)
        s = re.sub(r"^[\"']\s*-\s+", "2 - ", s)
        s = re.sub(r"^[»؛،]\s*-\s*", "- ", s)
        s = re.sub(r"^[؛]\s+(?=ابن\s+أمير|المحلي|الطوفي|الآمدي|ابن\s+العربي)", "- ", s)
    elif book_key == "sano":
        # Normalize Sano entry bullet points (©, «, », *, ه at start of definition lines)
        if re.match(r"^[©«»\*•]+\s+[\u0621-\u064A]", s):
            s = re.sub(r"^[©«»\*•]+\s+", "• ", s)
        # Strip any leftover garbled Latin/digit sequences inside Sano Arabic text (when not in en_gloss)
        s = re.sub(r"\b[0-9]{4,}\b", " ", s)
        s = re.sub(r"\b[A-Za-z0-9]{2,}[/\*][A-Za-z0-9]{1,}\b", " ", s)
        s = re.sub(r"(?<![A-Za-z])[A-Za-z]{2,}(?![A-Za-z])", " ", s)
    elif book_key == "shamil":
        s = re.sub(r"^\s*[©\*•]+\s*", "", s)

    # Universal OCR debris cleanup
    s = s.replace("©", "").replace("®", "").replace("™", "").replace("›", "،").replace("‹", "")
    s = re.sub(r"[|_~#]+", " ", s)
    # Remove stray ellipsis-digit artifacts like `...0`, `1-0`, `0-1`, `... -1:`
    s = re.sub(r"\.{2,}\s*0(?=\s|[\-\.\،\؛»]|$)", "...", s)
    s = re.sub(r"(?<=\s)[01]-[01](?=\s|$)", "", s)
    s = re.sub(r"\.\.\.\)\s*-1\s*:", "...» -:", s)
    # Remove stray 5+ digit OCR garbage runs outside citations
    s = re.sub(r"(?<!\()\b[0-9٠-٩]{5,}\b", " ", s)
    # Remove stray quote clusters & garbled superscript symbols after » (`»!"؟`, `»*`, `»!؟`, `!*`, `*!`)
    s = re.sub(r"»[”\"'“’!؟\*]+", "»", s)
    s = re.sub(r"[”\"'“’]{2,}", "", s)
    s = re.sub(r"[!؟]\*|\*[!؟]|!؟|؟!", "", s)
    s = re.sub(r"\(\s*[؟©]\s*\)", "", s)
    # Remove stray margin diacritic/letter noise right after a footnote mark (`\uE001 ّ إ:`)
    s = re.sub(r"\uE001\s+[\u064B-\u065F]+\s+[\u0621-\u064A][:؛\.]?(?=\s|$)", "\uE001.", s)
    # Remove stray isolated Latin letters/digits floating inside Arabic text
    if book_key != "sano":
        s = re.sub(r"(?<=\s)[A-Za-z]{1,4}(?=\s|$)", " ", s)
    # Remove stray isolated single Arabic-Indic/ASCII digits floating mid-sentence (not list numbers or dates)
    s = re.sub(r"(?<=[\u0621-\u064A])\s+[0٠]\s+(?=[\u0621-\u064A])", " ", s)
    s = re.sub(r"\s+,\s*", "، ", s)

    # Normalize Arabic-Indic digits to consistent clean ASCII digits inside citations/years
    s = s.translate(DIGIT_TRANS)

    # Apply curated high-precision Arabic OCR word/phrase fixes
    for pat, repl in EXACT_OCR_FIXES:
        s = pat.sub(repl, s)

    # Note: guillemet balancing runs at paragraph level in reflow_paragraphs so multi-line «...» quotes stay intact!
    s = re.sub(r"(?:ها|نا|ما|ذا)ء(?=\s|$)", lambda m: m.group(0)[:-1] + "،", s)

    # Normalize whitespace and punctuation spacing
    s = re.sub(r"\s+([،؛\.\:\!\؟])", r"\1", s)
    s = re.sub(r"([،؛])\s*([،؛])", r"\1", s)
    s = re.sub(r"\s{2,}", " ", s).strip()

    # Restore tokens
    s = s.replace("\uE001", "{{FN_MARK}}")
    for idx, tok in enumerate(fn_saved):
        s = s.replace(f"\uE002{idx}\uE003", tok)

    # Clean punctuation immediately before/after {{FN_MARK}}
    s = re.sub(r"\s+\{\{FN_MARK\}\}", "{{FN_MARK}}", s)
    s = re.sub(r"(\{\{FN_MARK\}\}){2,}", "{{FN_MARK}}", s)

    # Re-attach clean Sano English equivalent neatly on heading line
    if en_gloss:
        if ":" in s:
            head_part, rest_part = s.split(":", 1)
            head_part = head_part.strip()
            rest_part = rest_part.strip()
            if len(head_part) <= 45 and rest_part:
                s = f"{head_part} ({en_gloss}): {rest_part}"
            else:
                s = f"{s} ({en_gloss})"
        else:
            s = f"{s} ({en_gloss})"

    return s.strip()


def deep_clean_footnote_text(fn_text: str) -> str:
    """Clean OCR artifacts in a single separated footnote entry."""
    s = BIDI_CTRL_RE.sub("", fn_text).translate(PERSIAN_TRANS).translate(DIGIT_TRANS).strip()
    s = s.replace("©", "").replace("®", "").replace("™", "").replace("›", "،").replace("‹", "")
    s = re.sub(r"[|_~#]+", " ", s)
    s = re.sub(r"^\s*[\u0621-\u064A]?\s*\(\s*\d{0,2}\s*\)\s*", "", s)
    s = re.sub(r"^\s*0\d\s+(?=انظر|في|راجع)", "", s)
    # Fix flipped parentheses in footnote citations: `)16131/4(` -> `(4/16131)` and `/24( 133(` -> `(24/133)`
    s = re.sub(r"\)\s*(\d+)\s*/\s*(\d{1,2})\s*\(", r"(\2/\1)", s)
    s = re.sub(r"/(\d{1,2})\(\s*(\d{1,4})\(", r"(\1/\2)", s)
    s = re.sub(r"\)\s*(\d{1,6})\s*\(", r"(\1)", s)
    # Clean stray quotes/bang-star inside footnotes
    s = re.sub(r"»[”\"'“’!؟\*]+", "»", s)
    s = re.sub(r"[”\"'“’]{2,}", "", s)
    s = re.sub(r"[!؟]\*|\*[!؟]|!؟|؟!", "", s)
    s = re.sub(r"\(\s*[؟©]\s*\)", "", s)
    # Fix concatenated 5+ digit OCR page ranges in footnotes (e.g. `11161` -> `116`, `20260` -> `202–206`, `242454` -> `2424`)
    def _clean_fn_long_digits(m: re.Match[str]) -> str:
        d = m.group(0)
        # If 6 digits like 242454 or 123124 (two 3-digit pages glued without dash)
        if len(d) == 6:
            a, b = d[:3], d[3:]
            if int(b) >= int(a) and int(b) - int(a) <= 40:
                return f"{a}–{b}"
            # Doubled 2-digit prefix like 242454 -> 2424
            if d[:2] == d[2:4]:
                return d[:4]
            return f"{a}–{b}"
        if len(d) == 5:
            # Check 3+2 or 2+3 glued page range, else keep first 3-4 sensible digits
            a3, b2 = d[:3], d[3:]
            a2, b3 = d[:2], d[2:]
            if d.startswith("111") or d.startswith("11"):
                return d[-3:] if int(d[-3:]) <= 999 else d[:3]
            if int(a3) <= 999 and int(b2) > 0:
                return f"{a3}–{b2}"
            return f"{a2}–{b3}"
        # 7+ digits: OCR noise run, split cleanly or trim to first 4 digits
        return d[:4]

    s = re.sub(r"\b\d{5,}\b", _clean_fn_long_digits, s)
    for pat, repl in EXACT_OCR_FIXES:
        s = pat.sub(repl, s)
    s = _fix_unbalanced_guillemets_and_commas(s)
    # Fix stray leading punctuation
    s = re.sub(r"^[\.\،\؛\:\-\s]+", "", s)
    s = re.sub(r"\s+([،؛\.\:])", r"\1", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def extract_residual_inline_footnotes(lines: list[str]) -> tuple[list[str], list[dict[str, Any]]]:
    """
    Safety net: if a page had a faint/undetected horizontal rule so footnotes like
    `(1) ...` or `(2) ...` still appeared at the bottom of `lines`, peel them off
    so ZERO footnotes remain merged inline in the body!
    """
    body_lines: list[str] = []
    extra_fns: list[dict[str, Any]] = []

    # Scan from the bottom for contiguous footnote-looking lines
    fn_line_re = re.compile(
        r"^\(\s*(\d{1,2})\s*\)\s+(.+)$"
    )
    fn_cue_re = re.compile(
        r"(?:انظر|راجع|في\s+|المرجع\s+السابق|المصدر\s+السابق|ص\s*\d+|\(\d+/\d+\)|"
        r"البحر\s+المحيط|شرح\s+|اللمع|الخصائص|المستصفى|الإحكام|المحصول|المعتمد|"
        r"التحبير|الكوكب|الروضة|الموافقات|كشف\s+الأسرار|أفردت\s+مصطلح|سبق\s+تخريجه|أخرجه)"
    )

    # Check every line: any line starting with `(N) ` that matches a bibliographic/footnote cue
    # (and is NOT an enumerated prose point like `(1) أن يكون...` inside a list)
    for ln in lines:
        m = fn_line_re.match(ln.strip())
        if m and fn_cue_re.search(m.group(2)):
            extra_fns.append({"num": int(m.group(1)), "text": m.group(2).strip()})
        else:
            body_lines.append(ln)

    return body_lines, extra_fns


def align_page_footnotes(
    body_text: str,
    page_fns: list[dict[str, Any]],
    page_num: int,
    next_global_num: int,
) -> tuple[str, list[dict[str, Any]], int]:
    """
    Match `K = len(page_fns)` footnotes to `K` exact inline positions in `body_text`,
    replacing anchors with `{{FN:global_num}}` and returning `(new_body, fn_objs, new_next_num)`.
    Guarantees 100% 1-to-1 parity!
    """
    if not page_fns:
        return body_text.replace("{{FN_MARK}}", ""), [], next_global_num

    k = len(page_fns)
    marks = [m.start() for m in re.finditer(r"\{\{FN_MARK\}\}", body_text)]

    def score_mark_pos(pos: int) -> float:
        before = body_text[max(0, pos - 40):pos]
        sc = 0.0
        if before.endswith("»"):
            sc += 3.0
        elif before.endswith((".", ")", "».")):
            sc += 2.0
        # Prefer scholar/proper-noun endings
        if re.search(r"(?:الشيرازي|الغزالي|ابن\s+\S+|الإمام|الحرمين|البخاري|الإيجي|الأيجي|القرافي|الطوفي|الآمدي|المحلي|الزركشي|الرازي|الشاطبي|الشوشاوي|السبكي|المرداوي|العلماء)$", before.strip()):
            sc += 3.5
        # Penalize mid-dash or after colon
        if before.rstrip().endswith((":", "-", "،")):
            sc -= 2.0
        return sc

    if len(marks) == k:
        chosen_positions = marks
    elif len(marks) > k:
        # Pick top-k highest-scoring marks while preserving document order!
        scored = sorted(enumerate(marks), key=lambda pair: (-score_mark_pos(pair[1]), pair[0]))
        keep_indices = sorted(idx for idx, _ in scored[:k])
        chosen_positions = [marks[i] for i in keep_indices]
    else:
        # len(marks) < k: keep all existing marks, and find smart contextual positions for the remaining (k - len(marks))!
        chosen_positions = list(marks)
        clean_body = body_text.replace("{{FN_MARK}}", "")
        needed = k - len(marks)

        # Convert existing mark offsets into clean_body coordinates
        mark_len = len("{{FN_MARK}}")
        clean_chosen: list[int] = [p - i * mark_len for i, p in enumerate(marks)]

        # Try matching unmatched footnotes by scholar/book keyword hints!
        for fn_idx, fn in enumerate(page_fns):
            if needed <= 0:
                break
            fn_txt = fn["text"]
            found_pos: int | None = None
            for book_kw, body_kws in FOOTNOTE_CONTEXT_HINTS:
                if book_kw in fn_txt:
                    for bkw in body_kws:
                        m_kw = re.search(re.escape(bkw), clean_body)
                        if m_kw:
                            # Place at end of that quote (») or sentence (.) within next 160 chars, else right after bkw
                            after = clean_body[m_kw.end():m_kw.end() + 180]
                            m_q = re.search(r"»|\.(?:\s|$)", after)
                            cand = (m_kw.end() + m_q.end()) if m_q else m_kw.end()
                            if all(abs(cand - cp) > 15 for cp in clean_chosen):
                                found_pos = cand
                                break
                    if found_pos is not None:
                        break
            if found_pos is not None:
                clean_chosen.append(found_pos)
                needed -= 1

        # If still needed, place at the best available quote-end `»` or sentence-end `.`
        if needed > 0:
            sent_ends = [m.end() for m in re.finditer(r"»|\.(?=\s|$)", clean_body)]
            # Filter out positions too close to already chosen anchors
            avail = [p for p in sent_ends if all(abs(p - cp) > 12 for cp in clean_chosen)]
            while needed > 0 and avail:
                # Pick evenly spaced position from avail
                pick_i = min(len(avail) - 1, max(0, len(avail) // (needed + 1)))
                clean_chosen.append(avail.pop(pick_i))
                needed -= 1

        # Final fallback if body has no sentence endings at all: end of text
        while needed > 0:
            clean_chosen.append(len(clean_body))
            needed -= 1

        clean_chosen.sort()
        # Rebuild body_text inserting {{FN:n}} at clean_chosen
        out_parts: list[str] = []
        fn_objs: list[dict[str, Any]] = []
        prev = 0
        cur_num = next_global_num
        for pos, fn in zip(clean_chosen, page_fns):
            out_parts.append(clean_body[prev:pos])
            out_parts.append(f"{{{{FN:{cur_num}}}}}")
            fn_objs.append({
                "num": str(cur_num),
                "text": fn["text"],
                "page": f"ص {page_num}",
            })
            cur_num += 1
            prev = pos
        out_parts.append(clean_body[prev:])
        return "".join(out_parts), fn_objs, cur_num

    # Replace chosen_positions with {{FN:n}} and remove any unchosen {{FN_MARK}}
    chosen_set = set(chosen_positions)
    out_parts = []
    fn_objs = []
    cur_num = next_global_num
    last = 0
    mark_len = len("{{FN_MARK}}")
    fn_iter = iter(page_fns)
    for pos in marks:
        out_parts.append(body_text[last:pos])
        if pos in chosen_set:
            fn = next(fn_iter)
            out_parts.append(f"{{{{FN:{cur_num}}}}}")
            fn_objs.append({
                "num": str(cur_num),
                "text": fn["text"],
                "page": f"ص {page_num}",
            })
            cur_num += 1
        last = pos + mark_len
    out_parts.append(body_text[last:])
    return "".join(out_parts), fn_objs, cur_num


PARAGRAPH_START_RE = re.compile(
    r"^(?:[•\-]|"
    r"(?:أولاً|ثانياً|ثالثاً|رابعاً|خامساً|سادساً|سابعاً|ثامناً|تاسعاً|عاشراً|"
    r"أولًا|ثانيًا|ثالثًا|رابعًا|خامسًا|سادسًا|سابعًا|ثامنًا|تاسعًا|عاشرًا|"
    r"أولهما|ثانيهما|أولها|ثانيها|ثالثها|رابعها|خامسها|سادسها|"
    r"الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|"
    r"الباب|الفصل|المبحث|المطلب|الشرط|القسم|النوع|الفرع|الوجه|الدليل|القادح|الضابط|القاعدة|المذهب|"
    r"تنبيه|تنبيهان|التنبيه|فائدة|مثال|مثاله|مثالها|موقف|تعريف|والخلاصة|وخلاصة|الحاصل)\b|"
    r"\d{1,2}\s*[\-\)])"
)


def reflow_paragraphs(lines: list[str], book_key: str) -> str:
    """Join wrapped OCR lines into smooth, readable Arabic paragraphs."""
    blocks: list[list[str]] = []
    cur: list[str] = []

    for raw in lines:
        s = raw.strip()
        if not s:
            if cur:
                blocks.append(cur)
                cur = []
            continue
        sd = DIACRITICS_RE.sub("", s)
        # In Sano, headword lines containing ` (English)` always start a new paragraph!
        is_sano_head = book_key == "sano" and bool(re.search(r"\([A-Za-z][A-Za-z\s,\-/'\.;:&]{2,}\)", s))
        if cur and (is_sano_head or PARAGRAPH_START_RE.match(sd)):
            blocks.append(cur)
            cur = [s]
        else:
            cur.append(s)
    if cur:
        blocks.append(cur)

    paras: list[str] = []
    for blk in blocks:
        joined = re.sub(r"\s{2,}", " ", " ".join(blk)).strip()
        if not joined:
            continue
        # Merge across page-break splits when previous paragraph did not end a sentence
        prev_no_fn = re.sub(r"\{\{FN:\d+\}\}", "", paras[-1]).strip() if paras else ""
        if (
            paras
            and not re.search(r"[\.\:\؛\؟\!\»\)\"]$", prev_no_fn)
            and not PARAGRAPH_START_RE.match(DIACRITICS_RE.sub("", joined))
            and not (book_key == "sano" and re.search(r"\([A-Za-z][A-Za-z\s,\-/'\.;:&]{2,}\)", joined))
            and len(prev_no_fn) > 40
            and len(joined) > 20
        ):
            paras[-1] = paras[-1] + " " + joined
        else:
            paras.append(joined)

    # Fix inner OCR comma misread as » inside an open «...» quote (e.g. «... مقصوده» وتلك ... اصطلاحاتهم»)
    def _fix_inner_quote_comma(p: str) -> str:
        return re.sub(
            r"«([^«»]+)»(\s+(?:وتلك|أو|وهو|وهي|وأن|إذ|لأن|فإن|ولكن|كما|حيث)[^«»]+)»",
            r"«\1،\2»",
            p,
        )

    paras = [_fix_unbalanced_guillemets_and_commas(_fix_inner_quote_comma(p)) for p in paras]
    # Remove stray trailing isolated ` ا` at end of a paragraph (OCR margin artifact before next paragraph)
    paras = [re.sub(r"\s+ا\s*$", "", p).strip() for p in paras]
    # Remove leading `م المطلب` or `رم في` noise if it survived line reflow
    paras = [re.sub(r"^(?:رم\s+في\s+)?(?:م\s+)?(المطلب\s+)", r"\1", p) for p in paras]
    paras = [p for p in paras if p and p != "رم في"]

    out = "\n\n".join(paras).strip()
    # Final polish on paragraph joins (including diacritic-tolerant split-al cleanup)
    out = re.sub(r"(?<![\u0621-\u064A])(وا|فا|با|كا|ا)[\u064B-\u065F]*\s+ل([\u0621-\u064A]{2,})", lambda m: ("" if m.group(1) == "ا" and m.group(2) == "كن" else m.group(1)) + "ل" + m.group(2), out)
    out = re.sub(r"\s+([،؛\.\:])", r"\1", out)
    out = re.sub(r"»[!؟\*\"']+", "»", out)
    out = re.sub(r"\s+\{\{FN:(\d+)\}\}", r"{{FN:\1}}", out)
    return out


def rebuild_entry(
    book_key: str,
    old_entry: dict[str, Any],
    clean_pages: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    """Rebuild a single `(termId, bookKey)` entry cleanly with separated Tahbir footnotes."""
    pages_str = str(old_entry.get("pages", ""))
    heading = str(old_entry.get("heading", ""))
    old_text = str(old_entry.get("text", ""))

    ranges = parse_page_ranges(pages_str)
    if not ranges:
        cleaned_lines = [deep_clean_arabic_line(l, book_key) for l in old_text.splitlines()]
        cleaned_lines, extra_fns = extract_residual_inline_footnotes([l for l in cleaned_lines if l])
        body = reflow_paragraphs(cleaned_lines, book_key)
        fn_objs = []
        if extra_fns:
            body, fn_objs, _ = align_page_footnotes(body, [{"num": i+1, "text": deep_clean_footnote_text(f["text"])} for i, f in enumerate(extra_fns)], 0, 1)
        out = {"heading": deep_clean_heading(heading), "pages": pages_str, "text": body}
        if fn_objs:
            out["footnotes"] = fn_objs
        return out

    all_range_pages = [p for lo, hi in ranges for p in range(lo, hi + 1)]
    have_pages = [p for p in all_range_pages if p in clean_pages and clean_pages[p].get("body")]
    if not have_pages:
        cleaned_lines = [deep_clean_arabic_line(l, book_key) for l in old_text.splitlines()]
        cleaned_lines, extra_fns = extract_residual_inline_footnotes([l for l in cleaned_lines if l])
        body = reflow_paragraphs(cleaned_lines, book_key)
        fn_objs = []
        if extra_fns:
            body, fn_objs, _ = align_page_footnotes(body, [{"num": i+1, "text": deep_clean_footnote_text(f["text"])} for i, f in enumerate(extra_fns)], all_range_pages[0] if all_range_pages else 0, 1)
        out = {"heading": deep_clean_heading(heading), "pages": pages_str, "text": body}
        if fn_objs:
            out["footnotes"] = fn_objs
        return out

    old_clean_for_sig = _strip_old_trailing_footnotes(old_text)
    old_paras = [p.strip() for p in re.split(r"\n\n+", old_clean_for_sig) if p.strip()]
    start_sig = " ".join(old_paras[:2])[:260] if old_paras else heading
    end_sig = " ".join(old_paras[-2:])[-260:] if old_paras else ""

    all_rebuilt_lines: list[str] = []
    all_footnotes: list[dict[str, Any]] = []
    next_fn_num = 1

    for r_idx, (lo, hi) in enumerate(ranges):
        if r_idx > 0 and all_rebuilt_lines:
            all_rebuilt_lines.append("")
            all_rebuilt_lines.append("---")
            all_rebuilt_lines.append("")

        stopped_range = False
        for pg in range(lo, hi + 1):
            if stopped_range:
                break
            rec = clean_pages.get(pg)
            if not rec or not rec.get("body", "").strip():
                continue

            raw_lines = rec["body"].splitlines()
            s_idx = 0
            e_idx = len(raw_lines)

            # For Nashaa on subsequent pages (pg > lo), stop cleanly BEFORE any new Mabhath starts!
            if book_key == "nashaa" and pg > lo:
                for chk_i, chk_ln in enumerate(raw_lines):
                    n_ln = norm_ar(chk_ln)
                    if re.match(r"^(?:ال)?المبحث\s+", n_ln) or re.match(r"^المبحث\s+", n_ln):
                        # Only if this Mabhath is NOT our own heading
                        nxt_ctx = norm_ar(" ".join(raw_lines[chk_i:chk_i + 3]))
                        h_norm = norm_ar(heading)
                        if not h_norm or h_norm not in nxt_ctx:
                            e_idx = chk_i
                            stopped_range = True
                            break
                if e_idx == 0:
                    break

            if r_idx == 0 and pg == lo:
                found_s = find_slice_line_index(raw_lines, start_sig, from_end=False)
                if found_s is None and heading:
                    found_s = find_slice_line_index(raw_lines, heading, from_end=False)
                if found_s is not None:
                    # Step back up to 5 lines on Nashaa/Shamil to include Mabhath/Fasl + title line (and its {{FN_MARK}}!)
                    if book_key in ("shamil", "nashaa") and found_s > 0:
                        for back in range(found_s - 1, max(-1, found_s - 6), -1):
                            bl = norm_ar(raw_lines[back])
                            if any(k in bl for k in ("المبحث", "الفصل", "الباب")) or (heading and norm_ar(heading) in bl):
                                found_s = back
                    s_idx = found_s

            if not stopped_range and r_idx == len(ranges) - 1 and pg == hi:
                found_e = find_slice_line_index(raw_lines, end_sig, from_end=True)
                if found_e is not None and found_e >= s_idx:
                    e_idx = min(len(raw_lines), found_e + 1)
                    while e_idx < len(raw_lines) and raw_lines[e_idx].strip():
                        nxt_l = raw_lines[e_idx].strip()
                        if book_key == "sano" and "«EN:" in nxt_l:
                            break
                        if book_key == "nashaa" and re.search(r"المبحث\s+", norm_ar(nxt_l)):
                            break
                        if book_key == "shamil" and re.match(r"^(?:الفصل|المبحث|الباب)\s+", norm_ar(nxt_l)):
                            break
                        e_idx += 1

            # Sano bleed guard: stop before any «EN: headword whose Arabic title is absent from old_text
            if book_key == "sano":
                old_norm_full = norm_ar(old_text)
                guarded_e = e_idx
                for chk_i in range(s_idx + 1, e_idx):
                    chk_ln = raw_lines[chk_i]
                    if "«EN:" in chk_ln:
                        ar_head = norm_ar(chk_ln.split("«EN:", 1)[0].split(":", 1)[0])
                        head_words = [w for w in ar_head.split() if len(w) >= 3]
                        if head_words and not any(w in old_norm_full for w in head_words):
                            guarded_e = chk_i
                            break
                e_idx = guarded_e

            sliced_raw = raw_lines[s_idx:e_idx]
            cleaned_page_lines: list[str] = []
            for raw_ln in sliced_raw:
                if not raw_ln.strip():
                    cleaned_page_lines.append("")
                    continue
                cl = deep_clean_arabic_line(raw_ln, book_key)
                if cl:
                    cleaned_page_lines.append(cl)

            cleaned_page_lines, extra_fns = extract_residual_inline_footnotes(cleaned_page_lines)

            page_fns_raw = list(rec.get("footnotes") or []) + extra_fns
            cleaned_fns = []
            for f in page_fns_raw:
                ft = deep_clean_footnote_text(str(f.get("text", "")))
                if ft and len(re.findall(r"[\u0621-\u064A]", ft)) >= 2:
                    cleaned_fns.append({"num": int(f.get("num", len(cleaned_fns) + 1)), "text": ft})

            is_partial = (s_idx > 0) or (e_idx < len(raw_lines))
            if is_partial and cleaned_fns:
                before_marks = "\n".join(raw_lines[:s_idx]).count("{{FN_MARK}}")
                inside_marks = "\n".join(sliced_raw).count("{{FN_MARK}}")
                after_marks = "\n".join(raw_lines[e_idx:]).count("{{FN_MARK}}")
                total_marks = before_marks + inside_marks + after_marks
                if total_marks > 0 and inside_marks == 0:
                    cleaned_fns = []
                elif total_marks == len(cleaned_fns):
                    cleaned_fns = cleaned_fns[before_marks:before_marks + inside_marks]
                elif inside_marks > 0 and inside_marks < len(cleaned_fns):
                    start_fn_i = min(before_marks, max(0, len(cleaned_fns) - inside_marks))
                    cleaned_fns = cleaned_fns[start_fn_i:start_fn_i + inside_marks]

            page_body_joined = "\n".join(cleaned_page_lines)
            aligned_body, page_fn_objs, next_fn_num = align_page_footnotes(
                page_body_joined, cleaned_fns, pg, next_fn_num
            )
            all_footnotes.extend(page_fn_objs)
            all_rebuilt_lines.extend(aligned_body.splitlines())
            all_rebuilt_lines.append("")

    final_body = reflow_paragraphs(all_rebuilt_lines, book_key)
    final_body = final_body.replace("{{FN_MARK}}", "")

    # Verify 100% 1-to-1 parity between inline {{FN:n}} tokens and all_footnotes!
    found_nums = [int(x) for x in re.findall(r"\{\{FN:(\d+)\}\}", final_body)]
    fn_map = {int(f["num"]): f for f in all_footnotes}
    ordered_fns: list[dict[str, Any]] = []
    remap: dict[int, int] = {}
    for n in found_nums:
        if n in fn_map and n not in remap:
            new_n = len(ordered_fns) + 1
            remap[n] = new_n
            fobj = dict(fn_map[n])
            fobj["num"] = str(new_n)
            ordered_fns.append(fobj)

    def _remap_tok(m: re.Match[str]) -> str:
        old_n = int(m.group(1))
        if old_n in remap:
            return f"{{{{FN:{remap[old_n]}}}}}"
        return ""

    final_body = re.sub(r"\{\{FN:(\d+)\}\}", _remap_tok, final_body)
    seen_toks: set[str] = set()

    def _dedup_tok(m: re.Match[str]) -> str:
        n = m.group(1)
        if n in seen_toks:
            return ""
        seen_toks.add(n)
        return m.group(0)

    final_body = re.sub(r"\{\{FN:(\d+)\}\}", _dedup_tok, final_body)

    out_entry: dict[str, Any] = {
        "heading": deep_clean_heading(heading),
        "pages": pages_str,
        "text": final_body,
    }
    if ordered_fns:
        out_entry["footnotes"] = ordered_fns
    return out_entry


def compact_footnote_parity(text: str, footnotes: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Ensure 100% 1-to-1 sequential parity between inline {{FN:1..M}} tokens and footnotes."""
    if not footnotes:
        return re.sub(r"\{\{FN:\d+\}\}", "", text), []
    fn_map = {int(f["num"]): f for f in footnotes}
    found_nums = [int(x) for x in re.findall(r"\{\{FN:(\d+)\}\}", text)]
    ordered_fns: list[dict[str, Any]] = []
    remap: dict[int, int] = {}
    for n in found_nums:
        if n in fn_map and n not in remap:
            new_n = len(ordered_fns) + 1
            remap[n] = new_n
            fobj = dict(fn_map[n])
            fobj["num"] = str(new_n)
            ordered_fns.append(fobj)

    seen_toks: set[str] = set()

    def _remap_and_dedup(m: re.Match[str]) -> str:
        old_n = int(m.group(1))
        if old_n not in remap:
            return ""
        new_s = str(remap[old_n])
        if new_s in seen_toks:
            return ""
        seen_toks.add(new_s)
        return f"{{{{FN:{new_s}}}}}"

    clean_text = re.sub(r"\{\{FN:(\d+)\}\}", _remap_and_dedup, text)
    # Clean any punctuation collision across {{FN:n}} tokens after compaction
    clean_text = re.sub(r"([،؛:])(\{\{FN:\d+\}\})\s*\.", r".\2", clean_text)
    clean_text = re.sub(r"(\.)(\{\{FN:\d+\}\})\s*[،؛]", r".\2", clean_text)
    clean_text = re.sub(r"([،؛:])(\{\{FN:\d+\}\})\s*[،؛:]", r"\1\2", clean_text)
    return clean_text, ordered_fns


def deep_clean_heading(heading: str) -> str:
    h = BIDI_CTRL_RE.sub("", str(heading or "")).translate(PERSIAN_TRANS).strip()
    h = re.sub(r"\s+(?:متانمعل|لاط|019|6170109)\b.*$", "", h).strip()
    h = re.sub(r"[*<>+'\"~^|\\@$%&`©®™#_]+", "", h)
    for pat, repl in EXACT_OCR_FIXES:
        h = pat.sub(repl, h)
    h = re.sub(r"\s{2,}", " ", h).strip(" :،؛.")
    return h


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--orig", type=str, default="", help="Optional original terms_sources.js path for deterministic boundary alignment")
    parser.add_argument("--skip-round2", action="store_true", help="Skip Round-2 LexicalRestorer pass")
    args = parser.parse_args()

    print("Loading clean re-extracted JSONL pages...")
    clean_by_book = {bk: load_clean_jsonl(p) for bk, p in JSONL_FILES.items()}
    for bk, d in clean_by_book.items():
        print(f"  {bk:8s}: {len(d)} clean pages loaded")

    orig_path = Path(args.orig) if args.orig else TERMS_SOURCES_JS
    print(f"Loading reference boundaries from {orig_path}...")
    raw_js = orig_path.read_text(encoding="utf-8")
    src = json.loads(raw_js.split("window.TERMS_SOURCES_DATA = ", 1)[1].rstrip(";\n"))
    old_terms: dict[str, dict[str, Any]] = src["terms"]

    new_terms: dict[str, dict[str, Any]] = {}
    stats = Counter()

    for tid, row in old_terms.items():
        new_row: dict[str, Any] = {}
        for bk in ("shamil", "sano", "nashaa"):
            if bk not in row or not isinstance(row[bk], dict):
                continue
            rebuilt = rebuild_entry(bk, row[bk], clean_by_book[bk])
            new_row[bk] = rebuilt
            stats[bk] += 1
        if new_row:
            new_terms[tid] = new_row

    # Round-2 Deep Structural, Punctuation & Lexicon-Guided OCR Restoration Pass
    r2_summary: dict[str, Any] = {}
    if not args.skip_round2:
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        from round2_lexical_cleaner import LEXICON_PATH, LexicalRestorer, strip_diac

        if LEXICON_PATH.exists():
            print("Running Round-2 LexicalRestorer (Encyclopedia Lexicon + Hunspell-ar)...")
            restorer = LexicalRestorer(LEXICON_PATH)
            # Preload Hunspell in one fast batch over all unique Arabic words across all entries & footnotes
            all_unique_words: set[str] = set()
            for row in new_terms.values():
                for bk in ("shamil", "sano", "nashaa"):
                    ent = row.get(bk)
                    if not isinstance(ent, dict):
                        continue
                    for w in re.findall(r"[\u0621-\u064A]{2,}", strip_diac(ent.get("text", ""))):
                        all_unique_words.add(w)
                    for fn in ent.get("footnotes") or []:
                        for w in re.findall(r"[\u0621-\u064A]{2,}", strip_diac(fn.get("text", ""))):
                            all_unique_words.add(w)
            print(f"  Preloading Hunspell-ar on {len(all_unique_words):,} unique Arabic words...")
            restorer.preload_hunspell(all_unique_words)

            for tid, row in new_terms.items():
                for bk in ("shamil", "sano", "nashaa"):
                    ent = row.get(bk)
                    if not isinstance(ent, dict):
                        continue
                    cleaned_body = restorer.clean_text(ent.get("text", ""), bk, is_footnote=False)
                    fns = ent.get("footnotes") or []
                    cleaned_fns: list[dict[str, Any]] = []
                    for fn in fns:
                        fn_clean = restorer.clean_text(str(fn.get("text", "")), bk, is_footnote=True)
                        if fn_clean:
                            fcopy = dict(fn)
                            fcopy["text"] = fn_clean
                            cleaned_fns.append(fcopy)
                    cleaned_body, cleaned_fns = compact_footnote_parity(cleaned_body, cleaned_fns)
                    ent["text"] = cleaned_body
                    if cleaned_fns:
                        ent["footnotes"] = cleaned_fns
                    elif "footnotes" in ent:
                        del ent["footnotes"]

            r2_summary = {
                "stats": dict(restorer.stats),
                "totalLexiconAutoFixes": sum(restorer.auto_fixes.values()),
                "uniqueLexiconAutoFixes": len(restorer.auto_fixes),
                "topAutoFixes": restorer.auto_fixes.most_common(60),
            }
            r2_report_path = REPO_ROOT / "reports" / "terms_audit" / "round2_cleanup_report.json"
            r2_report_path.parent.mkdir(parents=True, exist_ok=True)
            r2_report_path.write_text(json.dumps(r2_summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"  Round-2 stats: {dict(restorer.stats)}")
        else:
            print(f"[warn] {LEXICON_PATH} not found; skipping Round-2 LexicalRestorer pass.")

    fn_stats = Counter()
    entries_with_fn = Counter()
    for row in new_terms.values():
        for bk in ("shamil", "sano", "nashaa"):
            ent = row.get(bk)
            if not isinstance(ent, dict):
                continue
            n_fn = len(ent.get("footnotes") or [])
            fn_stats[bk] += n_fn
            if n_fn > 0:
                entries_with_fn[bk] += 1

    src["meta"]["generatedAt"] = datetime.now(timezone.utc).isoformat()
    src["meta"]["footnotesSeparated"] = True
    src["meta"]["round2Cleaned"] = not args.skip_round2
    src["meta"]["footnotesByBook"] = {
        bk: {"totalFootnotes": fn_stats[bk], "entriesWithFootnotes": entries_with_fn[bk], "totalEntries": stats[bk]}
        for bk in ("shamil", "sano", "nashaa")
    }
    src["terms"] = new_terms

    out_js = (
        "/* Auto-generated by scripts/rebuild_clean_terms_sources.py — Clean Usul terms sources with interactive Tahbir footnotes */\n"
        "window.TERMS_SOURCES_DATA = "
        + json.dumps(src, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    TERMS_SOURCES_JS.write_text(out_js, encoding="utf-8")

    report = {
        "generatedAt": src["meta"]["generatedAt"],
        "totalSourcedTerms": len(new_terms),
        "books": src["meta"]["footnotesByBook"],
        "totalFootnotes": sum(fn_stats.values()),
        "round2": r2_summary.get("stats", {}),
    }
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n=== CLEAN REBUILD SUMMARY ===")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
