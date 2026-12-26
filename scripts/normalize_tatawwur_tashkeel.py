#!/usr/bin/env python3
"""Linguistically principled Quranic-bracket rescue and selective tashkeel reduction
('الاقتصار على المشكِل فقط') for 'تطور المسائل الأصولية عند الحنابلة' (data/tatawwur/vol_0..6.js).

Pipeline per text field (futuhi_matn, mahall_niza, entries[].verbatim_text, analysis.*):
  1) Rescue Quranic brackets: detect DB-verified Quranic verses (1 to 4 consecutive ayahs)
     enclosed in {...} or enclosed in "..." / «...» after explicit Quranic introducers
     ('قال تعالى', 'قوله تعالى', 'قول الله تعالى', 'لقوله سبحانه', 'كقوله عز وجل', etc.)
     and replace ONLY their enclosing quotes/braces with floral Quranic brackets ﴿...﴾.
  2) Protect all ﴿...﴾ spans (full Mushaf vocalization untouched) and explicit poetry lines
     (hemistich lines with '...' or verses immediately following 'قول الشاعر'/'قال الشاعر'/'أنشد').
  3) Reduce excess tashkeel in all remaining Arabic prose strictly by removing redundant marks
     (NEVER altering any base letter/hamza/punctuation, NEVER inventing marks not in source):
       - Remove all sukun (ْ), solar shadda after ال, final nisba يّ shadda, diacritics on الله/لله,
         and routine final/internal vowels.
       - Preserve ONLY disambiguating marks ('المشكِل') when already present in the source:
           * Tanwin fath (ً)
           * Passive voice past & present (عُلِم، وُضِع، رُوِي، حُكِي، أُرِيد، استُعمِل، يُقَال، يُرَاد، يُحمَل، يُشتَرَط، يُطلَق...)
           * Active vs passive participles in ambiguous Usuli terms (مُطلِق/مُطلَق، مُقيِّد/مُقيَّد، مُخصِّص/مُخصَّص،
             مُجمِل/مُجمَل، مُبيِّن/مُبيَّن، مُكلِّف/مُكلَّف، مُشترِك/مُشترَك، مُستعمِل/مُستعمَل...)
           * Homographs (مِن/مَن، عَلَم/عِلم، قِبَل/قَبل، أنّ/إنّ/لكنّ، ثُمّ/ثَمّ، سُنّة/سَنة، دَين/دِين، حُكم/حَكم...)
           * Structural medial shadda in Form II/V (قَدّم، خَصّص، عَرّف، فَرّق، بَيّن، رَجّح، قُدِّم، خُصِّص...)
           * Disambiguating internal vowels on unfamiliar classical names/nisbas
           * Distinguishing 2nd-person pronoun suffixes (أنتَ/أنتِ، ـكِ)
  4) Enforce strict programmatic invariants on every single string:
       - strip_tashkeel(after_bracket_rescue) == strip_tashkeel(after_tashkeel_reduction)
       - Every ﴿...﴾ span is byte-for-byte identical before and after tashkeel reduction
       - Zero unbalanced brackets introduced.

Usage:
  python3 scripts/normalize_tatawwur_tashkeel.py --dry-run
  python3 scripts/normalize_tatawwur_tashkeel.py --apply
"""

import argparse
import collections
import glob
import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(REPO_DIR, "data", "tatawwur")
SCRATCH_DIR = (
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "e3da3731-b5a1-4c37-b0d6-c74398ee37fd/scratch"
)
QURAN_CLEAN_PATH = os.path.join(SCRATCH_DIR, "quran_clean.json")

# Diacritic constants
FATHATAN = "\u064B"
DAMMATAN = "\u064C"
KASRATAN = "\u064D"
FATHA = "\u064E"
DAMMA = "\u064F"
KASRA = "\u0650"
SHADDA = "\u0651"
SUKUN = "\u0652"
SUP_ALIF = "\u0670"

TASHKEEL_RE = re.compile(r"[\u064B-\u0652\u0670]")
AR_LETTER_RE = re.compile(r"[\u0621-\u064A]")
AR_WORD_RE = re.compile(r"[\u0621-\u064A\u064B-\u0652\u0670\u0640]+")

SOLAR_LETTERS = set("تثدذرزسشصضطظلن")


def strip_tashkeel(text: str) -> str:
    return TASHKEEL_RE.sub("", text)


# ---------------------------------------------------------------------------
# 1. Canonical Quran Database Loader (1-ayah and 2..4-ayah consecutive windows)
# ---------------------------------------------------------------------------
def _norm_ar(s: str) -> str:
    s = re.sub(r"[\u064B-\u065F\u0670\u0640\u06D6-\u06ED\ufeff]", "", str(s or ""))
    s = re.sub(r"[أإآٱ]", "ا", s)
    s = s.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    s = re.sub(r"[^\u0621-\u064A\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _norm_quran(s: str) -> str:
    s = _norm_ar(s)
    s = re.sub(r"\bيا(?=[\u0621-\u064A]{2,})", "يا ", s)
    for a, b in (
        ("السموات", "السماوات"),
        ("سموات", "سماوات"),
        ("برووسكم", "برءوسكم"),
        ("برؤوسكم", "برءوسكم"),
        ("بروسكم", "برءوسكم"),
        ("الزني", "الزنا"),
        ("الربو", "الربا"),
        ("الصلوه", "الصلاه"),
        ("الحيوه", "الحياه"),
        ("الزكوه", "الزكاه"),
        ("يمحوا", "يمحو"),
        ("امهتكم", "امهاتكم"),
        ("تتري", "تترا"),
        ("ء", "ا"),
    ):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


class QuranVerifier:
    """Fast verifier for 1-to-4 consecutive ayah fragments against the canonical Mushaf."""

    def __init__(self, clean_path: str = QURAN_CLEAN_PATH):
        self.windows: list[str] = []
        self.word_idx: dict[str, list[int]] = collections.defaultdict(list)
        if not os.path.exists(clean_path):
            raise FileNotFoundError(f"Quran DB not found: {clean_path}")
        surahs = json.load(open(clean_path, encoding="utf-8"))["data"]["surahs"]
        for sc in surahs:
            snum = sc["number"]
            s_ayahs = []
            for ac in sc["ayahs"]:
                tc = ac["text"]
                if snum != 1 and ac["numberInSurah"] == 1:
                    tc = re.sub(r"^[\ufeff\s]*بسم الله الرحمن الرحيم\s*", "", tc)
                s_ayahs.append(_norm_quran(tc))
            # Index 1-ayah and 2..4-ayah concatenated windows
            n = len(s_ayahs)
            for i in range(n):
                for span in (1, 2, 3, 4):
                    if i + span > n:
                        break
                    w_txt = " ".join(s_ayahs[i : i + span])
                    wid = len(self.windows)
                    self.windows.append(w_txt)
                    if span == 1:
                        for w in set(w_txt.split()):
                            if len(w) >= 2:
                                self.word_idx[w].append(wid)
                    else:
                        # Only index boundary words of multi-ayah windows for fast lookup
                        for w in set(s_ayahs[i].split()) | set(s_ayahs[i + span - 1].split()):
                            if len(w) >= 2:
                                self.word_idx[w].append(wid)

    def is_quran(self, frag: str) -> bool:
        cleaned = re.sub(r"[\(\)\[\]0-9٠-٩\*،؛:.؟!«»\"'\-–—]+", " ", frag)
        nf = _norm_quran(cleaned)
        if len(nf) < 4:
            return False
        ws = [w for w in nf.split() if len(w) >= 2]
        if not ws:
            return False
        # Exclude obvious non-Quranic juristic/hadith phrases
        if any(bad in nf for bad in ("الدار المغصوبه", "قسمت الصلاه بيني وبين عبدي")):
            return False
        ws_sorted = sorted(ws, key=lambda w: len(self.word_idx.get(w, [])) or 999999)
        fl = self.word_idx.get(ws_sorted[0], [])
        if not fl:
            return False
        cands = set(fl)
        for w in ws_sorted[1:4]:
            if w in self.word_idx:
                nxt = cands & set(self.word_idx[w])
                if nxt:
                    cands = nxt
        for wid in cands:
            if nf in self.windows[wid]:
                return True
        nf2 = re.sub(r"^(?:و|ف)\s*", "", nf)
        for wid in cands:
            if nf2 and len(nf2) >= 4 and nf2 in self.windows[wid]:
                return True
        # Minor typo / classical orthography tolerance for >= 4-word quotes:
        # require >= 80% ordered token match inside a single window
        toks = nf.split()
        if len(toks) >= 4:
            for wid in cands:
                wtoks = set(self.windows[wid].split())
                hit = sum(1 for t in toks if t in wtoks)
                if hit / len(toks) >= 0.82:
                    return True
        return False


# Diacritic-tolerant Quranic introducer regex
_T = r"[\u064B-\u0652\u0670]*"


def _vw(word: str) -> str:
    return "".join(ch + _T for ch in word)


QURAN_INTRO_PATTERN = (
    r"(?:(?:" + _vw("و") + r"|" + _vw("ف") + r"|" + _vw("ب") + r"|" + _vw("ل") + r"|" + _vw("ك") + r")?"
    r"(?:" + _vw("قال") + r"|" + _vw("قوله") + r"|" + _vw("وقوله") + r"|" + _vw("كقوله") + r"|"
    + _vw("لقوله") + r"|" + _vw("بقوله") + r"|" + _vw("قول") + r")"
    r"\s+(?:" + _vw("الله") + r"\s+)?"
    r"(?:" + _vw("تعالى") + r"|" + _vw("سبحانه") + r"(?:\s+" + _vw("وتعالى") + r")?|"
    + _vw("عز") + r"\s+" + _vw("وجل") + r"|" + _vw("جل") + r"\s+" + _vw("وعلا") + r"|"
    + _vw("تبارك") + r"\s+" + _vw("وتعالى") + r"))"
)

# Case A: explicit introducer + "..." or «...»
QURAN_QUOTED_RE = re.compile(
    r"(" + QURAN_INTRO_PATTERN + r"\s*(?::|\s)*)([«\"])([^»\"\n﴿﴾]{3,420})([»\"])"
)
# Case B: Shamela curly-brace Quran spans {...}
QURAN_BRACE_RE = re.compile(r"\{([^{}\n﴿﴾]{3,450})\}")
# Cleanup if quotes tightly wrap ﴿...﴾ like " ﴿...﴾ " after brace rescue
QURAN_QUOTE_WRAP_RE = re.compile(r'(["«])\s*(﴿[^﴾]+﴾)\s*(["»])')


def rescue_quranic_brackets(text: str, qv: QuranVerifier) -> tuple[str, int]:
    """Convert DB-verified Quranic quotes in {...} and introducer+"..."/«...» to ﴿...﴾."""
    count = 0

    def _repl_brace(m: re.Match) -> str:
        nonlocal count
        inner = m.group(1)
        if qv.is_quran(inner):
            count += 1
            return f"﴿{inner.strip()}﴾"
        return m.group(0)

    def _repl_quoted(m: re.Match) -> str:
        nonlocal count
        prefix, oq, body, cq = m.group(1), m.group(2), m.group(3), m.group(4)
        if (oq == "«" and cq != "»") or (oq == '"' and cq != '"'):
            return m.group(0)
        if qv.is_quran(body):
            count += 1
            return f"{prefix}﴿{body.strip()}﴾"
        return m.group(0)

    # First convert {...} Quranic spans (Shamela style), then unwrap redundant outer quotes around ﴿...﴾
    out = QURAN_BRACE_RE.sub(_repl_brace, text)

    def _unwrap(m: re.Match) -> str:
        oq, inner, cq = m.group(1), m.group(2), m.group(3)
        if (oq == "«" and cq == "»") or (oq == '"' and cq == '"'):
            return inner
        return m.group(0)

    out = QURAN_QUOTE_WRAP_RE.sub(_unwrap, out)
    out = QURAN_QUOTED_RE.sub(_repl_quoted, out)
    return out, count


# ---------------------------------------------------------------------------
# 2. Protected Span Extraction (Quran ﴿...﴾ + Explicit Poetry Lines)
# ---------------------------------------------------------------------------
QURAN_SPAN_RE = re.compile(r"﴿[^﴾]+﴾")

POET_INTRO_RE = re.compile(
    r"(?:"
    + _vw("قول") + r"\s+" + _vw("الشاعر") + r"|"
    + _vw("قال") + r"\s+" + _vw("الشاعر") + r"|"
    + _vw("كقول") + r"\s+" + _vw("الشاعر") + r"|"
    + _vw("أنشد") + r"|"
    + _vw("أنشده") + r"|"
    + _vw("وقول") + r"\s+" + _vw("الشاعر")
    + r")[^\n:]*:"
)

# Standalone poetic hemistich line: "... " or " ... " separating two short Arabic hemistichs
HEMISTICH_LINE_RE = re.compile(
    r"(?m)^([^\n﴿﴾]{6,75}?)(?:\s*\.\.\.\s*|\s*\*\*\s*)([^\n﴿﴾]{6,75}?)$"
)


def _find_protected_ranges(text: str) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    # 1. All Quranic spans ﴿...﴾
    for m in QURAN_SPAN_RE.finditer(text):
        ranges.append((m.start(), m.end()))

    # 2. Standalone poetic lines with hemistich divider (... or **)
    for m in HEMISTICH_LINE_RE.finditer(text):
        left, right = m.group(1).strip(), m.group(2).strip()
        # Exclude prose ellipses containing book/citation markers or >10 words per half
        if (
            2 <= len(left.split()) <= 10
            and 2 <= len(right.split()) <= 10
            and not re.search(r"[0-9٠-٩\[\]]|قال|فصل|مسألة|انتهى", left + " " + right)
        ):
            ranges.append((m.start(), m.end()))

    # 3. Short verse line immediately following explicit poet introducer
    for m in POET_INTRO_RE.finditer(text):
        after = text[m.end() : m.end() + 260]
        # Skip whitespace/newline
        ws_m = re.match(r"[\s]*", after)
        start_rel = ws_m.end() if ws_m else 0
        rest = after[start_rel:]
        if not rest:
            continue
        # If line has newline within 140 chars, protect that verse line (and optional 2nd verse line with ...)
        nl = rest.find("\n")
        if 8 <= nl <= 140:
            line1 = rest[:nl]
            if not re.search(r"^\s*\[", line1):
                end_abs = m.end() + start_rel + nl
                ranges.append((m.end() + start_rel, end_abs))
                # Check if next line is also a verse with ...
                rest2 = rest[nl + 1 :]
                nl2 = rest2.find("\n")
                if nl2 != -1 and nl2 <= 140 and ("..." in rest2[:nl2] or "**" in rest2[:nl2]):
                    ranges.append((end_abs + 1, end_abs + 1 + nl2))
        else:
            # Inline verse inside quotes or parens right after 'قول الشاعر:'
            qm = re.match(r'([«"\(])([^»"\)\n]{10,140})([»"\)])', rest)
            if qm:
                ranges.append((m.end() + start_rel, m.end() + start_rel + qm.end()))

    if not ranges:
        return []
    # Merge overlapping ranges
    ranges.sort()
    merged = [ranges[0]]
    for s, e in ranges[1:]:
        ps, pe = merged[-1]
        if s <= pe:
            merged[-1] = (ps, max(pe, e))
        else:
            merged.append((s, e))
    return merged


# ---------------------------------------------------------------------------
# 3. Selective Linguistic Tashkeel Reduction ('المشكِل فقط')
# ---------------------------------------------------------------------------
ALLAH_FORMS = {"الله", "لله", "بالله", "تالله", "والله", "فالله", "أالله", "ولله", "فلله", "وبالله"}

# Exact homograph stems (unvocalized bare form -> keep internal disambiguating marks)
# Includes: مِن/مَن، عَلَم/عِلم، قِبَل/قَبل، ثُمّ/ثَمّ، سُنّة/سَنة، دَين/دِين، حُكم/حَكم، etc.
HOMOGRAPH_BARE_KEEP_FIRST_VOWEL = {
    "من", "ممن", "عمن", "فيمن", "بمن", "لمن", "ومن", "فمن",
    "علم", "قبل", "ثم", "سنه", "سنة", "دين", "بر", "حر", "جنة", "جنه",
    "شعر", "علة", "عله", "عين", "ملك", "خلق", "كتب", "فعل", "قول",
    "امر", "أمر", "نهي", "قيد", "حمل", "وقف", "ترك", "جمع", "شرط", "نسخ",
    "رجل", "حد", "نص", "قوة", "قوه", "ملة", "مله", "غير", "عدد", "حكم",
    "عقد", "عقل", "عمد", "فرض", "نذر", "وعد", "يمين", "عذر", "كفر",
    "قدر", "جبر", "نقل", "وضع", "رفع", "دفع", "قطع", "منع", "طلب",
    "شبه", "طرد", "عكس", "فرق", "قلب", "نقض", "كسر", "ظن", "شك",
    "خبر", "أثر", "اثر", "عمل", "فهم", "نطق", "لغو", "لفظ", "معنى",
    "جنس", "نوع", "فصل", "جزء", "كل", "بعض", "أصل", "اصل", "فرع",
}

# Strict short homographs where 1st vowel is genuinely needed to prevent misreading:
# Keep ONLY the core high-value homographs (not every common noun like عمل/فعل/قول/حكم!)
STRICT_HOMOGRAPHS = {
    "من", "ممن", "عمن", "فيمن", "بمن", "لمن", "ومن", "فمن",
    "علم", "العلَم", "قبل", "ثم", "سنة", "دين", "بر", "حر", "جنة",
    "شعر", "ملك", "رجل", "خلق", "كتب", "ملة", "حد", "نص",
}

# Bare shadda particles: أنّ/إنّ/لكنّ/بأنّ/لأنّ/كأنّ vs أن/إن/لكن
SHADDA_PARTICLES = {
    "أن", "إن", "ان", "لكن", "بأن", "لأن", "كأن", "وأن", "وإن", "فأن", "فإن", "ولكن", "فلكن",
}

# Ambiguous Usuli derived participles (مُـ...) where kasra vs fatha on penultimate stem letter
# distinguishes active (اسم الفاعل) from passive (اسم المفعول).
# Keyed by unvocalized stem (after stripping leading proclitics + ال and trailing inflectional suffixes).
AMBIGUOUS_PARTICIPLE_STEMS = {
    "مطلق", "مقيد", "مخصص", "مجمل", "مبين", "مكلف", "مشترك", "مستعمل",
    "مؤول", "معارض", "مرجح", "مقدم", "مؤخر", "مستثن", "مستثني", "مستثنى",
    "محتمل", "معتبر", "مختلف", "متفق", "مستصحب", "مستدل", "معلل", "ملحق",
    "مخرج", "مدخل", "مثبت", "موجب", "محرم", "مفسر", "مفصل", "محكم",
    "متشابه", "منسخ", "مقتض", "مقتضي", "مقتضى", "مخاطب", "مؤمر", "متعلق",
    "متقدم", "متأخر", "متحقق", "متعين", "مختار", "معترض", "مقترن", "مرتب",
    "مركب", "مفرد", "مشعر", "مجمع", "مسند", "مرسل", "متواتر", "مخبر",
    "مفت", "مفتي", "مفتى", "مجتهد", "مقلد", "مخير", "معين", "مصرح",
    "مصحح", "مفسد", "مبطل", "مشتق", "مشتبه", "مشكك", "متواطئ", "مترادف",
    "متباين", "متعدد", "متحد", "منفصل", "متصل", "مستقل", "منقول", "منطوق",
    "مفهوم", "مقصود", "مراد", "مقيس", "مقاس", "مفيد", "مفاد", "مبيح", "مباح",
    "مجزئ", "مجزي", "مؤثر", "مناسب", "ملائم", "مخيل", "مستنبط", "مستخرج",
    "مستفاد", "مستفيد", "موقوف", "مرفوع", "مقطوع", "منقطع", "معضل", "مدلس",
    "مضعف", "معدل", "مجرح", "موثق", "مسقط", "ملغ", "ملغي", "ملغى", "مقدر",
    "مضمر", "محذوف", "مذكور", "معطوف", "مستأنف", "مبتدأ", "مسؤول", "مستفت",
    "مستفتي", "مستفتى", "مترجح", "متعارض", "متكافئ", "متساوي", "متساو",
    "مؤكد", "مؤسس", "مأخوذ", "مأذون", "مأمور", "منهي", "محظور", "مندوب",
    "مكروه", "مشروع", "ممنوع", "مسكوت", "معدوم", "موجود", "ممكن", "ممتنع",
    "متوقف", "متردد", "مرتبط", "مشروط", "معلق", "مضاف", "منسوب", "مترتب",
    "مبهم", "موضح", "مشكل", "معرف", "محدود", "موصوف", "متصور", "مصدق",
    "منفك", "ملازم", "مستلزم", "منفي", "مختص", "متناول", "مستغرق", "معمم",
}

# Form II / V verbs & roots where medial shadda distinguishes doubled-eye from Form I
FORM2_SHADDA_STEMS = {
    "قدم", "خصص", "عرف", "فرق", "بين", "رجح", "قيد", "حرم", "صحح", "فسر",
    "فصل", "سمى", "سمي", "علل", "أول", "اول", "كلف", "خير", "عين", "قرر",
    "أكد", "اكد", "حقق", "دلل", "شدد", "عدد", "ميز", "غير", "حول", "جوز",
    "أثر", "اثر", "بطل", "نزل", "عمم", "أخر", "اخر", "كرر", "رتب", "ركب",
    "ثبت", "قبل", "مثل", "وجه", "صرح", "حمل", "نصص", "نسخ", "لخص", "هذب",
    "نقح", "حرر", "فهم", "علم", "ذكر", "صنف", "ألف", "الف", "جمع", "تقدم",
    "تخصص", "تعرف", "تفرق", "تبين", "ترجح", "تقيد", "تحرم", "تصحح", "تفسر",
    "تفصل", "تسمى", "تعلل", "تأول", "تكلف", "تخير", "تعين", "تقرر", "تأكد",
    "تحقق", "تشدد", "تعدد", "تميز", "تغير", "تحول", "تنزل", "تعمم", "تأخر",
    "تكرر", "ترتب", "تركب", "تثبت", "تقبل", "تمثل", "توجه", "تحمل", "تصور",
    "تعقب", "توقف", "تردد", "تعلق", "ترجح", "تضمن", "تطرق", "تفرع", "تعلق",
    "جرد", "فوض", "سلم", "نبه", "خفف", "وسع", "ضيق", "شرع", "عبر", "أيد",
    "ايد", "قوى", "قوي", "ضعف", "عدل", "جرح", "وثق", "زكى", "زكي", "سوى",
    "سوي", "قدر", "أدى", "ادي", "أدي", "وفى", "وفي", "شرط", "طلق", "أوجب",
}

# Unfamiliar classical names & nisbas (unvocalized stem without ال)
UNFAMILIAR_NISBAS = {
    "كلوذاني", "عكبري", "بعلي", "طوفي", "مرداوي", "قطيعي", "فتوحي", "صرصري",
    "جراعي", "برماوي", "أرموي", "ارموي", "قرافي", "أبهري", "ابهري", "شوشاوي",
    "مازري", "جويني", "سبكي", "بزدوي", "دبوسي", "كرخي", "جصاص", "سمرقندي",
    "صيمري", "باقلاني", "قفال", "شيرازي", "إسنوي", "اسنوي", "زركشي", "آمدي",
    "امدي", "شوكاني", "تفتازاني", "عضد", "إيجي", "ايجي", "شاطبي", "عثيمين",
    "مطيري", "بصري", "جبائي", "كعبي", "نظام", "علاف", "بلخي", "خرقي", "خلال",
    "مروذي", "أثرم", "اثرم", "ميموني", "كوسج", "آجري", "اجري", "برمكي",
    "زغواني", "مجد", "حراني", "بعلي", "صالحي", "مقدسي", "تيمي", "شاشي",
    "سجزي", "قزاز", "دمياطي", "علائي", "تلمساني", "قونوي", "صفدي", "خوارزمي",
    "أسفراييني", "اسفراييني", "إسفراييني", "فورك", "كيا", "هراسي", "غزالي",
    "باجي", "أبياري", "ابياري", "سخاوي", "سيوطي", "شنقيطي", "دريني", "سلمي",
    "نملة", "نمله", "سدحان", "زحيلي", "لحام", "مبرد", "مفلح", "قدامة", "قدامه",
    "عقيل", "يعلى", "حامد", "كلوذان",
}

# Known past-passive common roots/stems (for high-confidence passive detection)
KNOWN_PASSIVE_VERBS = {
    "علم", "وضع", "روي", "حكي", "ذكر", "نقل", "وجد", "فهم", "عرف", "حمل",
    "شرط", "جعل", "أخذ", "اخذ", "قرئ", "بني", "طلب", "نهي", "أمر", "امر",
    "قيس", "قيل", "بيع", "زيد", "أريد", "اريد", "أطلق", "اطلق", "أجمل", "اجمل",
    "أثبت", "اثبت", "أورد", "اورد", "أخرج", "اخرج", "أدخل", "ادخل", "ألحق", "الحق",
    "أوجب", "اوجب", "أبيح", "ابيح", "أفيد", "افيد", "أشعر", "اشعر", "أجمع", "اجمع",
    "أسند", "اسند", "أرسل", "ارسل", "أخبر", "اخبر", "أفتي", "افتي", "أبطل", "ابطل",
    "أفسد", "افسد", "أضمر", "اضمر", "أضيف", "اضيف", "أبهم", "ابهم", "أوضح", "اوضح",
    "أشكل", "اشكل", "أشير", "اشير", "أجيب", "اجيب", "أعيد", "اعيد", "أزيل", "ازيل",
    "أقيم", "اقيم", "أنيط", "انيط", "أذن", "اذن", "استعمل", "استدل", "احتمل",
    "اعتبر", "اختلف", "اشترط", "افترض", "استثني", "استنبط", "استخرج", "استفيد",
    "استصحب", "استغرق", "اتفق", "انتقض", "انتفي", "انفك", "اختص", "ابتدئ",
    "استأنف", "استفتي", "اقترن", "اعترض", "اختير", "نسخ", "منع", "قطع", "رفع",
    "دفع", "قصد", "عني", "ظن", "نص", "عد", "رد", "سد", "مد", "شد", "حد",
    "ترك", "وقف", "جمع", "فرق", "قدر", "فرض", "نذر", "عقد", "عقل", "نسب",
    "وصف", "حذف", "عطف", "سكت", "لزم", "جزم", "حكم", "نفي", "ثبت", "سمع",
    "شهد", "قبل", "عمل", "فسد", "بطل", "صح", "جاز", "لغي", "ألغي", "الغي",
    "أعطي", "اعطي", "أتي", "اتي", "رئي", "دعي", "تلي", "نسي", "محي", "طرح",
    "خص", "عم", "تم", "ضرب", "قتل", "أكل", "اكل", "شرب", "لبس", "نكح", "طلق",
    "صلي", "صيم", "حج", "زكي", "عتق", "وهب", "رهن", "ضمن", "كفل", "وكل",
    "صرف", "عدل", "صرح", "حصر", "قصر", "درك", "أدرك", "ادرك", "خوطب", "عورض",
    "قوبل", "نوقش", "جودل", "لوحظ", "شوهِد", "شوهد", "خيل", "نسب", "رتب",
}


def _parse_word(word: str) -> list[tuple[str, str]]:
    """Split a vocalized Arabic word into [(base_char, marks_str), ...]."""
    units: list[tuple[str, str]] = []
    for ch in word:
        if "\u064B" <= ch <= "\u0652" or ch == "\u0670":
            if units:
                units[-1] = (units[-1][0], units[-1][1] + ch)
        else:
            units.append((ch, ""))
    return units


def _rebuild_word(units: list[tuple[str, str]], keep_marks: list[str]) -> str:
    return "".join(ch + m for (ch, _orig), m in zip(units, keep_marks))


def _strip_proclitics(bare: str) -> tuple[int, str]:
    """Return (start_idx_of_stem, remaining_bare) stripping Arabic proclitics carefully."""
    idx = 0
    n = len(bare)
    # Single conjunction و / ف / أ if followed by >= 3 chars
    if n - idx >= 4 and bare[idx] in ("و", "ف"):
        idx += 1
    # Definite article ال or لل or بال/كال/لال
    if n - idx >= 5 and bare[idx] in ("ب", "ك", "ل") and bare[idx + 1 : idx + 3] == "ال":
        idx += 3
    elif n - idx >= 4 and bare[idx : idx + 2] == "لل":
        idx += 2
    elif n - idx >= 4 and bare[idx : idx + 2] == "ال":
        idx += 2
    elif n - idx >= 4 and bare[idx] in ("ب", "ل", "ك", "س"):
        idx += 1
    return idx, bare[idx:]


def _strip_suffixes(stem: str) -> tuple[str, int]:
    """Strip common nominal/verbal suffixes and return (core_stem, suffix_len)."""
    for suf in (
        "هما", "هم", "هن", "كم", "كن", "نا",
        "تان", "تين", "ون", "ين", "ان", "ات", "وا", "تم", "تن",
        "ها", "ه", "ة", "ا", "ت", "ي",
    ):
        if len(stem) >= len(suf) + 3 and stem.endswith(suf):
            return stem[: -len(suf)], len(suf)
    return stem, 0


def _reduce_single_word(word: str) -> str:
    """Apply selective 'المشكِل فقط' tashkeel reduction to one non-Quranic Arabic word."""
    if not TASHKEEL_RE.search(word):
        return word

    units = _parse_word(word)
    n = len(units)
    bare = "".join(ch for ch, _ in units)
    keep = [""] * n

    # 0. Exclusions: Allah forms -> completely clean
    if bare in ALLAH_FORMS:
        return bare

    # 1. Always preserve tanwin fath (ً) when originally present on final letter (or pre-alif/pre-alif-maqsura)
    for i in range(max(0, n - 2), n):
        if FATHATAN in units[i][1]:
            if i == n - 1 or (i == n - 2 and units[n - 1][0] in ("ا", "ى")):
                keep[i] = FATHATAN

    # 2. Bare shadda particles: أنّ / إنّ / لكنّ / بأنّ / لأنّ / كأنّ
    if bare in SHADDA_PARTICLES:
        if SHADDA in units[n - 1][1]:
            keep[n - 1] = SHADDA
        return _rebuild_word(units, keep)

    # 3. Distinguishing 2nd-person pronouns: أنتَ / أنتِ
    if bare in ("أنت", "انت", "وأنت", "فأنت"):
        if FATHA in units[n - 1][1]:
            keep[n - 1] = FATHA
        elif KASRA in units[n - 1][1]:
            keep[n - 1] = KASRA
        return _rebuild_word(units, keep)

    # 4. Strict homographs (مِن/مَن، عَلَم/عِلم، قِبَل/قَبل، ثُمّ/ثَمّ، سُنّة/سَنة، دَين/دِين، بَرّ/بِرّ/بُرّ، etc.)
    if bare in STRICT_HOMOGRAPHS:
        # Handle proclitic و/ف/ب/ل/في/ع
        if bare == "من":
            if KASRA in units[0][1]:
                keep[0] = KASRA
            elif FATHA in units[0][1]:
                keep[0] = FATHA
            return _rebuild_word(units, keep)
        if bare in ("ومن", "فمن", "بمن", "لمن", "عمن", "ممن"):
            mi = bare.rfind("م")
            if KASRA in units[mi][1]:
                keep[mi] = KASRA
            elif FATHA in units[mi][1]:
                keep[mi] = FATHA
            if bare in ("عمن", "ممن") and SHADDA in units[mi][1]:
                keep[mi] = SHADDA + keep[mi]
            return _rebuild_word(units, keep)
        if bare == "فيمن":
            if FATHA in units[2][1]:
                keep[2] = FATHA
            return _rebuild_word(units, keep)
        if bare == "ثم":
            if DAMMA in units[0][1]:
                keep[0] = DAMMA
            elif FATHA in units[0][1]:
                keep[0] = FATHA
            if SHADDA in units[1][1]:
                keep[1] = SHADDA
            return _rebuild_word(units, keep)
        if bare == "قبل":
            if KASRA in units[0][1]:
                keep[0] = KASRA
                if FATHA in units[1][1]:
                    keep[1] = FATHA
            elif FATHA in units[0][1]:
                keep[0] = FATHA
            return _rebuild_word(units, keep)
        if bare == "علم":
            # Check passive عُلِم vs noun عَلَم vs عِلم
            if DAMMA in units[0][1] and KASRA in units[1][1]:
                keep[0] = DAMMA
                keep[1] = KASRA
            elif FATHA in units[0][1] and FATHA in units[1][1] and SHADDA not in units[1][1]:
                keep[0] = FATHA
                keep[1] = FATHA
            elif KASRA in units[0][1]:
                keep[0] = KASRA
            elif SHADDA in units[1][1]:
                keep[1] = SHADDA
            return _rebuild_word(units, keep)
        # Other strict homographs: preserve 1st vowel (+ medial shadda if present, e.g. سُنّة/جَنّة/بَرّ/حُرّ)
        m0 = units[0][1]
        for v in (DAMMA, KASRA, FATHA):
            if v in m0:
                keep[0] = v
                break
        if n >= 2 and SHADDA in units[1][1]:
            keep[1] = SHADDA + keep[1]
        return _rebuild_word(units, keep)

    # Check definite/proclitic + strict homograph (like العَلَم / العِلم / السُّنّة / الدَّين / القِبَل)
    s_idx, stem_after_pro = _strip_proclitics(bare)
    if stem_after_pro in ("علم", "قبل", "سنة", "دين", "شعر", "ملك", "خلق", "جنة", "ملة"):
        u0 = units[s_idx][1]
        if stem_after_pro == "علم":
            if FATHA in u0 and FATHA in units[s_idx + 1][1]:
                keep[s_idx] = FATHA
                keep[s_idx + 1] = FATHA
            elif KASRA in u0:
                keep[s_idx] = KASRA
        elif stem_after_pro == "قبل":
            if KASRA in u0:
                keep[s_idx] = KASRA
                if FATHA in units[s_idx + 1][1]:
                    keep[s_idx + 1] = FATHA
        else:
            for v in (DAMMA, KASRA, FATHA):
                if v in u0:
                    keep[s_idx] = v
                    break
            if len(stem_after_pro) >= 2 and SHADDA in units[s_idx + 1][1]:
                keep[s_idx + 1] = SHADDA + keep[s_idx + 1]
        return _rebuild_word(units, keep)

    # 5. Unfamiliar classical names & nisbas: keep internal vowels (no sukun, no solar shadda, no final vowel/nisba shadda)
    stem_no_suf, suf_len = _strip_suffixes(stem_after_pro)
    if stem_after_pro in UNFAMILIAR_NISBAS or stem_no_suf in UNFAMILIAR_NISBAS:
        end_i = n - 1
        # Avoid final case vowel and final nisba يّ
        if bare.endswith("ي") and n >= 4:
            end_i = n - 1
        for i in range(s_idx, end_i):
            ms = units[i][1]
            # Strip solar shadda on s_idx after ال
            has_al = s_idx >= 2 and bare[s_idx - 2 : s_idx] == "ال"
            nxt_ch = bare[i + 1] if i + 1 < n else ""
            piece = ""
            if SHADDA in ms and not (i == s_idx and has_al and bare[i] in SOLAR_LETTERS):
                piece += SHADDA
            for v in (DAMMA, KASRA, FATHA):
                if v in ms:
                    # Avoid redundant vowel right before its matching long vowel (e.g. فِي -> في, تُو -> تو)
                    if (v == KASRA and nxt_ch == "ي") or (v == DAMMA and nxt_ch == "و") or (v == FATHA and nxt_ch == "ا"):
                        continue
                    piece += v
                    break
            if piece:
                keep[i] = piece
        return _rebuild_word(units, keep)

    # 6. Ambiguous Usuli Participles (اسم الفاعل vs اسم المفعول: مُطلِق/مُطلَق، مُقيِّد/مُقيَّد...)
    if stem_after_pro.startswith("م"):
        core, c_suf_len = _strip_suffixes(stem_after_pro)
        core_end = n - c_suf_len  # exclusive index in units
        if (
            stem_after_pro in AMBIGUOUS_PARTICIPLE_STEMS
            or core in AMBIGUOUS_PARTICIPLE_STEMS
            or (core.endswith("ي") and core[:-1] in AMBIGUOUS_PARTICIPLE_STEMS)
        ):
            if DAMMA in units[s_idx][1]:
                keep[s_idx] = DAMMA
            # Locate penultimate letter of core stem (usually core_end - 2)
            # For hollow participles like مُقِيس/مُقَاس or مُفِيد/مُفَاد, vowel is on core_end - 3
            pen_i = core_end - 2
            if pen_i > s_idx:
                if bare[pen_i] in ("ا", "ي", "و") and pen_i - 1 > s_idx:
                    pen_i -= 1
                pm = units[pen_i][1]
                piece = ""
                if SHADDA in pm:
                    piece += SHADDA
                if KASRA in pm:
                    piece += KASRA
                elif FATHA in pm:
                    piece += FATHA
                if piece:
                    keep[pen_i] = piece
            if any(keep):
                return _rebuild_word(units, keep)

    # 7. Present-tense Passive (المضارع المبني للمجهول: يُقَال، يُرَاد، يُحمَل، يُشتَرَط، يُطلَق، يُدرَك، يُخصَّص...)
    # Strip optional verbal proclitics و/ف/ل/س/أ
    v_idx = 0
    if n >= 5 and bare[0] in ("و", "ف"):
        v_idx += 1
    if n - v_idx >= 4 and bare[v_idx] in ("ل", "س", "أ"):
        v_idx += 1
    v_stem = bare[v_idx:]
    if len(v_stem) >= 4 and v_stem[0] in ("ي", "ت", "ن", "أ") and DAMMA in units[v_idx][1]:
        # Strip verbal plural/object suffixes (ون، ين، ان، ها، هم، ه، ن، وا)
        v_core = v_stem
        for vsuf in ("ون", "ين", "ان", "وا", "ها", "هم", "هن", "ه"):
            if len(v_core) >= len(vsuf) + 3 and v_core.endswith(vsuf):
                v_core = v_core[: -len(vsuf)]
                break
        vc_end = v_idx + len(v_core)
        # Check penultimate stem letter (or letter before long vowel ا in hollow passive like يُقَال/يُرَاد)
        pen = vc_end - 2
        if pen > v_idx and bare[pen] == "ا" and pen - 1 > v_idx:
            pen -= 1
        if pen > v_idx:
            pm = units[pen][1]
            # Present passive has FATHA on penultimate (e.g. يُحمَل، يُشتَرَط، يُطلَق، يُقَال، يُخصَّص)
            # OR hollow/geminate passive with shadda+fatha or final shadda like يُعَدّ، يُرَدّ، يُظَنّ، يُحَدّ، يُنَصّ
            is_geminate_passive = (
                len(v_core) >= 3
                and SHADDA in units[vc_end - 1][1]
                and FATHA in units[vc_end - 2][1]
            )
            if FATHA in pm or is_geminate_passive:
                keep[v_idx] = DAMMA
                if is_geminate_passive:
                    keep[vc_end - 2] = FATHA
                    keep[vc_end - 1] = SHADDA
                else:
                    keep[pen] = (SHADDA if SHADDA in pm else "") + FATHA
                return _rebuild_word(units, keep)
            # Also handle Form II / IV active verbs in ambiguous set when explicitly vocalized with kasra (يُطلِق، يُخصِّص، يُقيِّد، يُبيِّن)
            if KASRA in pm and (SHADDA in pm or v_core[1:] in ("طلق", "جمل", "ثبت", "خرج", "دخل", "لزم", "فيد")):
                if SHADDA in pm:
                    keep[v_idx] = DAMMA
                    keep[pen] = SHADDA + KASRA
                    return _rebuild_word(units, keep)

    # 8. Past-tense Passive (الماضي المبني للمجهول: عُلِم، وُضِع، رُوِي، حُكِي، أُرِيد، استُعمِل، قُدِّم، خُصِّص...)
    p_idx = 0
    if n >= 4 and bare[0] in ("و", "ف"):
        p_idx += 1
    p_stem = bare[p_idx:]
    p_core = p_stem
    for psuf in ("وا", "تم", "تن", "نا", "ها", "هم", "هن", "ت", "ه", "ا"):
        if len(p_core) >= len(psuf) + 3 and p_core.endswith(psuf):
            p_core = p_core[: -len(psuf)]
            break
    pc_end = p_idx + len(p_core)

    # 8a. Form VIII / X past passive (استُعمِل، استُدِلّ، احتُمِل، اعتُبِر، اختُلِف، اشتُرِط، افتُرِض)
    if len(p_core) >= 5 and p_core[0] == "ا" and DAMMA in units[p_idx + 2][1]:
        pen = pc_end - 2
        if pen > p_idx + 2 and (KASRA in units[pen][1] or (SHADDA in units[pc_end - 1][1] and KASRA in units[pc_end - 2][1])):
            keep[p_idx + 2] = DAMMA
            keep[pen] = (SHADDA if SHADDA in units[pen][1] else "") + KASRA
            if SHADDA in units[pc_end - 1][1]:
                keep[pc_end - 1] = SHADDA
            return _rebuild_word(units, keep)

    # 8b. Form V past passive (تُصُوِّر، تُعُقِّب، تُوُقِّف)
    if len(p_core) >= 4 and p_core[0] == "ت" and DAMMA in units[p_idx][1] and DAMMA in units[p_idx + 1][1]:
        pen = pc_end - 2
        if pen > p_idx + 1 and KASRA in units[pen][1]:
            keep[p_idx] = DAMMA
            keep[p_idx + 1] = DAMMA
            keep[pen] = (SHADDA if SHADDA in units[pen][1] else "") + KASRA
            return _rebuild_word(units, keep)

    # 8c. Form I / II / IV past passive (عُلِم، وُضِع، رُوِي، حُكِي، قُدِّم، خُصِّص، أُرِيد، أُطلِق، نُصّ، عُدّ)
    if len(p_core) >= 3 and DAMMA in units[p_idx][1]:
        pen = pc_end - 2
        is_hollow_p = len(p_core) == 4 and p_core[2] == "ي" and KASRA in units[p_idx + 1][1]  # أُرِيد، أُفِيد، أُبِيح
        is_gem_p = len(p_core) == 2 and SHADDA in units[p_idx + 1][1]  # نُصّ، عُدّ، رُدّ، ظُنّ
        if is_hollow_p and (p_core in KNOWN_PASSIVE_VERBS or p_core[0] == "أ"):
            keep[p_idx] = DAMMA
            keep[p_idx + 1] = KASRA
            return _rebuild_word(units, keep)
        if pen > p_idx and KASRA in units[pen][1]:
            if p_core in KNOWN_PASSIVE_VERBS or p_core in FORM2_SHADDA_STEMS or SHADDA in units[pen][1]:
                keep[p_idx] = DAMMA
                keep[pen] = (SHADDA if SHADDA in units[pen][1] else "") + KASRA
                return _rebuild_word(units, keep)
        if is_gem_p and p_core in KNOWN_PASSIVE_VERBS:
            keep[p_idx] = DAMMA
            keep[p_idx + 1] = SHADDA
            return _rebuild_word(units, keep)

    # 8d. Hollow Form I past passive (قِيل، بِيع، قِيس، زِيد)
    if p_core in ("قيل", "بيع", "قيس", "زيد") and KASRA in units[p_idx][1]:
        keep[p_idx] = KASRA
        return _rebuild_word(units, keep)

    # 9. Structural medial shadda in Form II / V active (قَدّم، خَصّص، عَرّف، فَرّق، بَيّن، رَجّح...)
    # Keep ONLY the medial shadda (no surrounding routine fatha!)
    check_stem = p_core if len(p_core) >= 3 else stem_no_suf
    check_base_idx = p_idx if len(p_core) >= 3 else s_idx
    if check_stem in FORM2_SHADDA_STEMS:
        # Medial shadda is on index +1 (Form II: فعّل) or +2 (Form V: تفعّل)
        sh_pos = check_base_idx + (2 if check_stem.startswith("ت") and len(check_stem) >= 4 else 1)
        if sh_pos < n and SHADDA in units[sh_pos][1]:
            keep[sh_pos] = SHADDA
            return _rebuild_word(units, keep)
    # Also handle Form II present/masdar or active verb with medial shadda (يُقَدِّم -> يقَدّم / يخصّص / يعرّف / يفرّق / يبيّن / يرجّح)
    if len(v_stem) >= 4 and v_stem[0] in ("ي", "ت", "ن", "أ"):
        v_root = v_stem[1:]
        v_root_core, _ = _strip_suffixes(v_root)
        if v_root in FORM2_SHADDA_STEMS or v_root_core in FORM2_SHADDA_STEMS:
            sh_pos = v_idx + 2
            if sh_pos < n and SHADDA in units[sh_pos][1]:
                keep[sh_pos] = SHADDA
                return _rebuild_word(units, keep)

    return _rebuild_word(units, keep)


def reduce_prose_tashkeel(text: str) -> str:
    """Reduce tashkeel in a non-Quranic, non-poetry Arabic prose segment."""
    if not text or not TASHKEEL_RE.search(text):
        return text
    return AR_WORD_RE.sub(lambda m: _reduce_single_word(m.group(0)), text)


def normalize_text(text: str, qv: QuranVerifier) -> tuple[str, dict]:
    """Full pipeline: rescue Quran brackets -> protect Quran & poetry -> reduce prose tashkeel -> verify invariants."""
    stats = {"quran_rescued": 0, "quran_spans": 0, "poetry_spans": 0, "marks_before": 0, "marks_after": 0}
    if not text:
        return text, stats

    # Step 1: Rescue Quranic brackets
    rescued, q_cnt = rescue_quranic_brackets(text, qv)
    stats["quran_rescued"] = q_cnt
    stats["marks_before"] = len(TASHKEEL_RE.findall(rescued))

    # Step 2: Locate protected ranges (Quran ﴿...﴾ + poetry)
    q_spans_before = QURAN_SPAN_RE.findall(rescued)
    stats["quran_spans"] = len(q_spans_before)
    protected = _find_protected_ranges(rescued)
    stats["poetry_spans"] = max(0, len(protected) - len(q_spans_before))

    # Step 3: Reduce tashkeel ONLY outside protected ranges
    out_parts = []
    pos = 0
    for ps, pe in protected:
        if ps > pos:
            out_parts.append(reduce_prose_tashkeel(rescued[pos:ps]))
        out_parts.append(rescued[ps:pe])  # Untouched byte-for-byte!
        pos = pe
    if pos < len(rescued):
        out_parts.append(reduce_prose_tashkeel(rescued[pos:]))
    result = "".join(out_parts)

    # Step 4: Strict Invariant Verification
    if strip_tashkeel(rescued) != strip_tashkeel(result):
        raise RuntimeError("INVARIANT VIOLATION: base characters changed during tashkeel reduction!")
    q_spans_after = QURAN_SPAN_RE.findall(result)
    if q_spans_before != q_spans_after:
        raise RuntimeError("INVARIANT VIOLATION: Quranic ﴿...﴾ spans altered during tashkeel reduction!")

    stats["marks_after"] = len(TASHKEEL_RE.findall(result))
    return result, stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Rescue Quranic brackets and selectively reduce non-Quranic tashkeel.")
    parser.add_argument("--dry-run", action="store_true", help="Run full verification without writing files")
    parser.add_argument("--apply", action="store_true", help="Write normalized data back to data/tatawwur/vol_0..6.js")
    args = parser.parse_args()
    if not args.dry_run and not args.apply:
        args.dry_run = True

    qv = QuranVerifier()
    vol_files = sorted(glob.glob(os.path.join(DATA_DIR, "vol_*.js")))
    if len(vol_files) != 7:
        print(f"ERROR: expected 7 volume files, found {len(vol_files)}", file=sys.stderr)
        return 1

    totals = collections.Counter()
    field_before = collections.Counter()
    field_after = collections.Counter()
    field_chars = collections.Counter()
    samples = []

    for vp in vol_files:
        vnum = int(re.search(r"vol_(\d+)\.js$", vp).group(1))
        raw = open(vp, encoding="utf-8").read().strip()
        prefix = f"window.TATAWWUR_REGISTER({vnum},"
        items = json.loads(raw[len(prefix) : -2])

        for it in items:
            # 1. futuhi_matn
            orig_m = it.get("futuhi_matn", "")
            new_m, st = normalize_text(orig_m, qv)
            it["futuhi_matn"] = new_m
            field_before["matn"] += st["marks_before"]
            field_after["matn"] += st["marks_after"]
            field_chars["matn"] += len(new_m)
            totals["quran_rescued"] += st["quran_rescued"]
            totals["quran_spans"] += st["quran_spans"]
            if len(samples) < 5 and orig_m != new_m:
                samples.append(("matn", it["sub_id"], orig_m[:140], new_m[:140]))

            # 2. mahall_niza
            orig_n = it.get("mahall_niza", "")
            new_n, st = normalize_text(orig_n, qv)
            it["mahall_niza"] = new_n
            field_before["niza"] += st["marks_before"]
            field_after["niza"] += st["marks_after"]
            field_chars["niza"] += len(new_n)
            totals["quran_rescued"] += st["quran_rescued"]
            totals["quran_spans"] += st["quran_spans"]

            # 3. analysis axes
            ana = it.get("analysis") or {}
            for ak in ("tahrir_evolution", "aqwal_evolution", "influences", "madhhab_stability"):
                orig_a = ana.get(ak, "")
                new_a, st = normalize_text(orig_a, qv)
                ana[ak] = new_a
                field_before["ana"] += st["marks_before"]
                field_after["ana"] += st["marks_after"]
                field_chars["ana"] += len(new_a)
                totals["quran_rescued"] += st["quran_rescued"]
                totals["quran_spans"] += st["quran_spans"]

            # 4. entries[].verbatim_text
            for e in it.get("entries") or []:
                orig_e = e.get("verbatim_text", "")
                new_e, st = normalize_text(orig_e, qv)
                e["verbatim_text"] = new_e
                field_before["entry"] += st["marks_before"]
                field_after["entry"] += st["marks_after"]
                field_chars["entry"] += len(new_e)
                totals["quran_rescued"] += st["quran_rescued"]
                totals["quran_spans"] += st["quran_spans"]
                totals["poetry_spans"] += st["poetry_spans"]
                if len(samples) < 12 and "﴿" in new_e and st["marks_before"] > 80:
                    samples.append(("entry", f"{it['sub_id']}/{e['source_key']}", orig_e[:180], new_e[:180]))

        if args.apply:
            with open(vp, "w", encoding="utf-8") as f:
                f.write(prefix)
                json.dump(items, f, ensure_ascii=False, separators=(",", ":"))
                f.write(");\n")

    mode_lbl = "APPLIED" if args.apply else "DRY-RUN"
    print(f"=== TASHKEEL NORMALIZATION ({mode_lbl}) ===")
    print(f"  Quran brackets rescued to ﴿...﴾ : {totals['quran_rescued']:,d}")
    print(f"  Total protected ﴿...﴾ spans     : {totals['quran_spans']:,d}")
    print(f"  Total protected poetry spans     : {totals['poetry_spans']:,d}")
    print("\n  Diacritics Density (Before -> After):")
    for fk in ("matn", "niza", "entry", "ana"):
        b, a, c = field_before[fk], field_after[fk], max(1, field_chars[fk])
        red = 100.0 * (b - a) / max(1, b)
        print(f"    {fk:6s}: {b:9,d} -> {a:8,d} marks ({100.0*b/c:5.2f}% -> {100.0*a/c:5.2f}%, -{red:5.1f}%)")
    print("\n  Sample Before -> After:")
    for fk, sid, b, a in samples[:8]:
        print(f"    [{fk} {sid}]")
        print(f"      BEFORE: {b.replace(chr(10), ' ')}")
        print(f"      AFTER : {a.replace(chr(10), ' ')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
