#!/usr/bin/env python3
"""
Phase 2 Production Pipeline — «موسوعة مصطلحات أصول الفقه عند المسلمين» (د. رفيق العجم)

Performs end-to-end:
  1. Official Alphabetical Index + Root Index parsing (Vol 2 pp. 1771–1832, 1950–2006)
     with OCR heading restoration, trailing OCR page-number stripping, and duplicate-head
     disambiguation.
  2. Segment-Homogeneity + Chronological-Reset Dynamic Programming restoration of all
     ~493 OCR-dropped light-gray headings across Vol 1 (PDF 41–1100 = printed 1–1060)
     and Vol 2 (PDF 1107–1768 = printed 1061–1722), with verified line-level anchor pins
     for all major pillars.
  3. Clean mapping onto the 498 terms of `data/usul-terms-data.js`:
     - All 389 Tier A & Tier B terms (100% resolved)
     - 6 verified Tier C direct sub-branch recoveries (#159, #228, #274, #295, #304, #395)
     - Strict exclusion of the 6 homograph traps (#74, #184, #357, #374, #399, #403)
       and the 12 editorial classification terms (#1–10, #416, #417).
  4. Systematic attachment of genuine Usul al-Fiqh sub-branches to their most specific
     parent term (`subEntries`), strict exclusion of all ~1,372 non-Usul entries
     (logic/philosophy/kalam/sects, grammar/particles, applied fiqh/ethics), and
     curation of standalone core Usul candidates.
  5. Trilingual (Ar/En/Fr) extraction from Vol 2 pp. 1833–1949 and Sigla dictionary
     (51 authors, 57 books) from Vol 1 pp. 31–37.
  6. Generation of lazy-loading category bundles in `data/terms_ajam/` (auto-split so
     every chunk stays <= 580 KB) plus `manifest.json`, `manifest.js`, `sigla.json`,
     and `sigla.js`.

STRICT READ-ONLY GUARANTEE:
  Never modifies `data/usul-terms-data.js`, `data/terms_jami_summary.js`,
  `data/terms_sources.js`, `terms_pdf/al-jami-mustalahat.pdf`, `index.html`, or `sw.js`.
"""

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
V1_PATH = REPO / "sources/terms_texts/موسوعة_مصطلحات_أصول_الفقه_عند_المسلمين_-_العجم_-_ج1.txt"
V2_PATH = REPO / "sources/terms_texts/موسوعة_مصطلحات_أصول_الفقه_عند_المسلمين_-_العجم_-_ج2.txt"
USUL_TERMS_PATH = REPO / "data/usul-terms-data.js"
OUT_DIR = REPO / "data/terms_ajam"
SCRATCH = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/dbd6a72f-125b-43a2-a15d-85e3ad448297/scratch")

ARABIC_LETTERS = list("ابتثجحخدذرزسشصضطظعغفقكلمنهوي")
LETTER_IDX = {c: i for i, c in enumerate(ARABIC_LETTERS)}
CONFUSABLE = {
    "ب": set("بتثني"), "ت": set("بتثني"), "ث": set("بتثني"), "ن": set("بتثني"), "ي": set("بتثني"),
    "ج": set("جحخ"), "ح": set("جحخ"), "خ": set("جحخ"),
    "د": set("دذر"), "ذ": set("دذز"), "ر": set("رزد"), "ز": set("رزذ"),
    "س": set("سش"), "ش": set("سش"),
    "ص": set("صضط"), "ض": set("صضظ"), "ط": set("طظص"), "ظ": set("طظض"),
    "ع": set("عغ"), "غ": set("عغ"),
    "ف": set("فق"), "ق": set("فق"),
    "ك": set("كل"), "ل": set("لكا"), "ا": set("ال"),
    "م": set("م"), "ه": set("هة"), "و": set("و"),
}

WORD_RE = re.compile(r"[\u0621-\u064A\u0671-\u06D30-9٠-٩A-Za-z]+")
AR_WORD_RE = re.compile(r"[\u0621-\u064A\u0671-\u06D3]+")
BULLET_RE = re.compile(r"^\s*(?:[|\[\].,،؛:•·°*٠-٩0-9]{0,3}\s*)?[-–—]\s*_?\s*\S")

# Strictly forbidden homograph traps & editorial terms (NEVER link!)
FORBIDDEN_HOMOGRAPH_IDS = {74, 184, 357, 374, 399, 403}
EDITORIAL_IDS = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 416, 417}
ALL_BLOCKED_IDS = FORBIDDEN_HOMOGRAPH_IDS | EDITORIAL_IDS

MAX_CHUNK_BYTES = 540_000  # Keep every chunk comfortably under 600 KB


def split_pages(txt):
    parts = re.split(r"^=== صفحة (\d+) ===\n?", txt, flags=re.M)
    return {int(parts[i]): parts[i + 1] for i in range(1, len(parts), 2)}


def strip_diac(s):
    return re.sub(r"[\u064b-\u065f\u0670\u0640]", "", s)


def norm_ar(s):
    s = re.sub(r"[أإآٱ]", "ا", strip_diac(s)).replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"\s+", " ", re.sub(r"[^\u0621-\u064a\s]", " ", s)).strip()


def strip_al_norm(s):
    toks = []
    for w in s.split():
        nd = strip_diac(w)
        if nd.startswith("ال") and len(nd) >= 4 and nd not in {"الله", "التي", "الذي", "الذين"}:
            nd = nd[2:]
        t = norm_ar(nd)
        if t:
            toks.append(t)
    return " ".join(toks)


def levenshtein(a, b):
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            curr.append(min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + (0 if ca == cb else 1)))
        prev = curr
    return prev[-1]


def pdf_to_printed(p):
    return (1, p - 40) if p <= 1100 else (2, p - 46)


def format_printed_pages(vol, ps, pe):
    return f"ج{vol}، ص {ps}" if ps == pe else f"ج{vol}، ص {ps}–{pe}"


# ---------------------------------------------------------------------------
# Chronological author rank detector (51 authors ordered strictly by death date)
# ---------------------------------------------------------------------------
AUTHOR_CHRONO_RANK = [
    (1,  "شف",  r"[(（«]\s*شف[ء»؛،,.\s]+رس|\bرس[؛،,.\s]+[0-9٠-٩]"),
    (2,  "شش",  r"[(（«]\s*(?:شش|فش|لشش)[ء»؛،,.\s]+ششا|ششا[؛،,.\s]"),
    (3,  "كل",  r"[(（«]\s*(?:كل|ذكل)[ء»؛،,.\s]+كف|كف[١٢12\s؛،,]"),
    (4,  "جص",  r"[(（«]\s*(?:جص|لجص|جضص)[ء»؛،,.\s]+(?:فص|قفص|نص)|فص[١-٤1-4\s؛،,]"),
    (5,  "بص",  r"[(（«]\s*بص[ء»؛،,.\s]+مع|مع[١٢12][؛،,.\s]"),
    (6,  "حز",  r"[(（«]\s*(?:حز|حن)[ء»؛،,.\s]+حكا|حكا[١-٨1-8\s؛،,]"),
    (7,  "بج",  r"[(（«]\s*بج[ء»؛،,.\s]+حكف|حكف[١٢12\s؛،,]"),
    (8,  "شي",  r"[(（«]\s*شي[ء»؛،,.\s]+(?:تبص|لمع|جا)|تبص[؛،,.\s]"),
    (9,  "جون", r"[(（«]\s*(?:جون|زجون)[ء»؛،,.\s]+جه|جهك[؛،,.\s]"),
    (10, "سر",  r"[(（«]\s*سر[ء»؛،,.\s]+صوس|صوس[١٢12\s؛،,]"),
    (11, "غز",  r"[(（«]\s*(?:غز|غن)[ء»؛،,.\s]+(?:مس|من)|مس[١٢12][؛،,.\s]"),
    (12, "كلو", r"[(（«]\s*(?:كلو|كلئ)[ء»؛،,.\s]+تم"),
    (13, "رز",  r"[(（«]\s*(?:رز|لرز|زن|ذرن)[ء»؛،,.\s]+(?:مح|أمح)|مح[١٢12][؛،,.\s]"),
    (14, "قد",  r"[(（«]\s*قد[ء»؛،,.\s]+روض|روض[؛،,.\s]"),
    (15, "أمد", r"[(（«]\s*(?:أمد|امد)[ء»؛،,.\s]+حكم|حكم[١-٤1-4][؛،,.\s]"),
    (16, "حا",  r"[(（«]\s*حا[ء»؛،,.\s]+تلو|تلو[١٢12\s؛،,]"),
    (17, "رم",  r"[(（«]\s*رم[ء»؛،,.\s]+تحص|تحص[١٢12\s؛،,]"),
    (18, "قر",  r"[(（«]\s*قر[ء»؛،,.\s]+نقح|نقح[؛،,.\s]"),
    (19, "دق",  r"[(（«]\s*دق[ء»؛،,.\s]+عمد|عمد[١٢12\s؛،,]"),
    (20, "نس",  r"[(（«]\s*نس[ء»؛،,.\s]+كشف|كشف[١٢12\s؛،,]"),
    (21, "تي",  r"[(（«]\s*تي[ء»؛،,.\s]+سود|سود[؛،,.\s]"),
    (22, "بخ",  r"[(（«]\s*(?:بخ|بيخ)[ء»؛،,.\s]+(?:بزد|برد)|بزد[١-٤1-4\s؛،,]"),
    (23, "حن",  r"[(（«]\s*حن[ء»؛،,.\s]+(?:قعد|تعد)"),
    (24, "جو",  r"[(（«]\s*جو[ء»؛،,.\s]+علم|علم[١-٤1-4][؛،,.\s]"),
    (25, "سب",  r"[(（«]\s*سب[ء»؛،,.\s]+عطر|عطر[١٢12\s؛،,]"),
    (26, "اس",  r"[(（«]\s*اس[ء»؛،,.\s]+(?:مهد|مهذ|مهس)|مه[دذس][١-٣1-3\s؛،,]"),
    (27, "نج",  r"[(（«]\s*(?:نج|ني)[ء»؛،,.\s]+(?:نظر|نظ)"),
    (28, "شط",  r"[(（«]\s*شط[ء»؛،,.\s]+(?:وفق|عصم|فقت)|(?:وفق|عصم)[١-٤1-4\s؛،,]"),
    (29, "تف",  r"[(（«]\s*(?:تف|تفاء)[ء»؛،,.\s]+(?:نهي|وضح)|(?:وضح|نهي)[١٢12\s؛،,]"),
    (30, "زر",  r"[(（«]\s*(?:زر|لزر)[ء»؛،,.\s]+بحر|بحر[١-٦1-6\s؛،,]"),
    (31, "أم",  r"[(（«]\s*(?:أم|ام)[ء»؛،,.\s]+قرر|قرر[١-٣1-3\s؛،,]"),
    (32, "مل",  r"[(（«]\s*مل[ء»؛،,.\s]+مرق|مرق[١٢12\s؛،,]"),
    (33, "سي",  r"[(（«]\s*سي[ء»؛،,.\s]+رد"),
    (34, "بد",  r"[(（«]\s*(?:بد|بذ)[ء»؛،,.\s]+بدخ|بدخ[١-٣1-3\s؛،,]"),
    (35, "نص",  r"[(（«]\s*نص[ء»؛،,.\s]+لب"),
    (36, "با",  r"[(（«]\s*(?:با|باء)[ء»؛،,.\s]+يسر|يسر[١-٤1-4\s؛،,]"),
    (37, "شو",  r"[(（«]\s*شو[ء»؛،,.\s]+فح"),
    (38, "عا",  r"[(（«]\s*عا[ء»؛،,.\s]+نسم|نسم[؛،,.\s]"),
    (39, "صد",  r"[(（«]\s*(?:صد|صده)[ء»؛،,.\s]+(?:أمل|امل)"),
    (40, "سو",  r"[(（«]\s*سو[ء»؛،,.\s]+حصل|حصل[؛،,.\s]"),
    (41, "خل",  r"[(（«]\s*(?:خل|دخل)[ء»؛،,.\s]+خلص|خلص[؛،,.\s]"),
    (42, "زه",  r"[(（«]\s*(?:زه|زى)[ء»؛،,.\s]+زهص|زهص[؛،,.\s]"),
    (43, "برد", r"[(（«]\s*برد[ء»؛،,.\s]+(?:برص|برضص)|برص[؛،,.\s]"),
    (44, "زرق", r"[(（«]\s*زرق[ء»؛،,.\s]+(?:صلح|صلخ)"),
    (45, "دري", r"[(（«]\s*دري[ء»؛،,.\s]+نهج|نهج[؛،,.\s]"),
    (46, "دوا", r"[(（«]\s*دوا[ء»؛،,.\s]+دخل"),
    (47, "مظ",  r"[(（«]\s*(?:مظ|مظا)[ء»؛،,.\s]+(?:مصف|مقف|مف)|مصف[١٢12\s؛،,]"),
    (48, "شل",  r"[(（«]\s*شل[ء»؛،,.\s]+شلص|شلص[؛،,.\s]"),
    (49, "عج",  r"[(（«]\s*عج[ء»؛،,.\s]+(?:أصل|اصل)"),
    (50, "ما",  r"[(（«]\s*ما[ء»؛،,.\s]+(?:ذر|قرا)"),
    (51, "ح",   r"[(（«]\s*(?:ح|وح)[ء»؛،,.\s]+مبا|مبا[؛،,.\s]"),
]
COMPILED_CHRONO = [(rank, code, re.compile(pat, re.S)) for rank, code, pat in AUTHOR_CHRONO_RANK]


def detect_author_rank(text):
    tail = text[-175:]
    for rank, code, rx in COMPILED_CHRONO:
        if rx.search(tail):
            return rank, code
    return None, None


PURE_BOOK_SIGLA = (
    r"فص|حكا|حكف|تبص|صوس|مس|تم|مح|روض|حكم|تلو|تحص|نقح|عمد|كشف|سود|بزد|قعد|"
    r"علم|عطر|مهد|مهذ|مهس|نظر|عصم|وفق|نهي|وضح|بحر|قرر|مرق|بدخ|يسر|فح|نسم|"
    r"أمل|امل|حصل|خلص|زهص|برص|صلح|نهج|دخل|مصف|شلص|ششا|كف|جهك|مبا|ذر|أصل|فقت|من|لب|رس|رد|لمع|مع|جه"
)
AUTHOR_SIGLA = (
    r"شف|شش|كل|ذكل|جص|بص|حز|بج|شي|جون|سر|غز|غن|كلو|رز|لرز|قد|أمد|امد|حا|رم|قر|دق|نس|"
    r"تي|بخ|بيخ|حن|جو|سب|اس|نج|شط|تف|زر|أم|ام|مل|سي|بد|نص|با|شو|عا|صد|سو|خل|زه|برد|زرق|دري|دوا|مظ|شل|عج|ما"
)
CITATION_PAIR_RE = re.compile(
    rf"(?:[(（«]\s*(?:{AUTHOR_SIGLA})[ء»؛،,.]?\s+(?:{PURE_BOOK_SIGLA})\b)|"
    rf"(?:(?:{AUTHOR_SIGLA})[؛،,»]+\s*(?:{PURE_BOOK_SIGLA})\b)|"
    rf"(?:(?:{PURE_BOOK_SIGLA})[١-٩0-9٠-٩؟؛،.,»]+\s*[0-9٠-٩])"
)
WRAPPED_CIT_RE = re.compile(
    rf"^\s*[|.,،؛:«»\"'()]*\s*(?:فص|حكا|مس|مح|تم|مرق|وفق|بحر|عصم|خلص|بزد|مصف|تحص|وضح|قرر|يسر|بدخ|مهد|مهس|عطر|ششا|كف|صوس|روض|نهج|دخل|أمل|حصل|لب|فح|رد)[١-٩0-9٠-٩؟؛،.,»\"'\s]+(?:[0-9٠-٩؟؛،.,»\"'()]+|[ء-ي]{{1,3}}\s*$)"
)
NON_TERM_2 = {
    "فص", "مس", "مح", "فح", "مل", "غز", "حز", "جص", "شط", "زر", "شو", "تي", "بخ", "اس", "نج", "تف", "سب",
    "با", "عا", "صد", "خل", "مظ", "عج", "كلو", "ذكل", "لرز", "بزد", "حكا", "مرق", "وفق", "عصم", "بحر",
    "تحص", "مصف", "خلص", "قرر", "بدخ", "يسر", "نسم", "مهد", "مهس", "عطر", "ششا", "صوس", "كف", "تم",
    "خم", "اد", "يم", "ني", "مت", "دده", "تل", "فم", "فخ", "غم", "ود", "ار", "ال", "ان", "بد",
    "لكت", "الاك", "اتيم", "اقيم", "لاقت", "افد", "اكيم", "لاب", "ادي", "لات", "از", "للا", "مم", "بات",
    "اعد", "اقم", "الخد", "لاء",
}


def clean_heading_raw(s):
    s = s.strip()
    s = re.sub(r"^[|\s.,،؛:٠-٩0-9«»\"'*°•\-_ـ/\\#+=~!©“”()]+", "", s)
    s = re.sub(r"[|\s.,،؛:٠-٩0-9«»\"'*°•\-_ـ/\\#+=~!©“”()]+$", "", s)
    s = re.sub(r"\s*[:؛،.]+\s*[0-9٠-٩|.,،؛:«»\"'*°•\-_ء-ي]{0,5}$", "", s)
    s = re.sub(r"^[اإأ]\s+(?=[أإآابتثجحخدذرزسشصضطظعغفقكلمنهوي]{3})", "", s)
    return s.strip()


def is_heading_line(raw):
    s = raw.strip()
    if not s or BULLET_RE.match(s):
        return False
    if any(ch in s for ch in ["(", ")", "（", "）", "«", "»", "؟", "؛"]):
        return False
    if CITATION_PAIR_RE.search(s) or WRAPPED_CIT_RE.match(s):
        return False
    s_core = re.sub(r"^[|\s.,،؛:٠-٩0-9\"'*°•\-_!]+", "", s)
    s_core = re.sub(r"(?:\s*[:.,،؛]?\s*[0-9٠-٩|.,،؛:\"'*°•\-_]{1,4}\s*[اأإ]?)\s*$", "", s_core)
    if re.search(r"[0-9٠-٩]", s_core):
        return False
    if re.search(r"[2-9٢-٩]", s) or re.search(r"[0-9٠-٩]{2}", s):
        return False
    if "." in s_core or "،" in s_core or ":" in s_core or "!" in s_core:
        return False
    c = clean_heading_raw(s)
    ar = re.sub(r"[^ء-ي]", "", c)
    if len(ar) < 2 or len(c) > 68 or len(c.split()) > 9:
        return False
    if norm_ar(c) in NON_TERM_2:
        return False
    return True


def clean_bullet_text(raw_text):
    cleaned_lines = []
    for ln in raw_text.split("\n"):
        s = re.sub(r"^\s*[|ٍْ،؛]+\s*", "", ln)
        s = re.sub(r"\s+", " ", s).strip()
        if s:
            cleaned_lines.append(s)
    joined = " ".join(cleaned_lines)
    joined = re.sub(r"^(?:[.,،؛:•·°*٠-٩0-9]{0,3}\s*)?[-–—]\s*_?\s*", "", joined).strip()
    return joined


# ---------------------------------------------------------------------------
# OCR Title Cleaner (repairs all OCR typos + strips trailing page-number tails)
# ---------------------------------------------------------------------------
INDEX_OCR_EXACT_REPAIRS = {
    "تخلء": "نهي",
    "خَيْض": "حَيْض",
    "مشعّك": "مشكّك",
    "إستتباط": "إستنباط",
    "لتزام": "إلتزام",
    "غاكئب": "غائب",
    "ميتدع": "مبتدع",
    "موائع": "موانع",
    "إيراء": "إبراء",
    "إيتهال": "إبتهال",
    "إيداء مناسبة العلة للحكم": "إبداء مناسبة العلة للحكم",
    "إبطال الإجمال": "إبطال الإجماع",
    "مقدّمة الواحب": "مقدمة الواجب",
    "تحديل مبهم": "تعديل مبهم",
    "نض إجمالي": "نقض إجمالي",
    "أخضصش": "أخصّ",
    "خاصض": "خاص",
    "مائع": "مانع",
    "يشمن": "يقين",
    "يمين اللخو": "يمين اللغو",
    "مطلقيق": "مطلق",
    "واب": "واجب",
    "سنة لال": "سنّة",
    "تخصيص لم": "تخصيص",
    "مخصّص مم": "مخصّص",
    "مخصّص منفصل يد": "مخصّص منفصل",
    "تقسيم ما": "تقسيم",
    "حتى خرف": "حتى",
    "بطلان بل": "بطلان",
    "ضبط فح": "ضبط",
    "ضد حم": "ضد",
    "عادة فم": "عادة",
    "صيغة النهي مم": "صيغة النهي",
    "أحاديث قدسية سب": "أحاديث قدسية",
    "حصر الخبر في المبتداً داه": "حصر الخبر في المبتدأ",
    "بدل البعض من الكل ري": "بدل البعض من الكل",
    "عام مراد به الخصورص": "عام مراد به الخصوص",
    "عوارض مكتسية": "عوارض مكتسبة",
    "تخصيص بالفاية": "تخصيص بالغاية",
    "شروط الاستقتاء": "شروط الاستفتاء",
    "إشتقاق كبير لاخر": "إشتقاق كبير",
    "حكم بالحسن والقبح مأ": "حكم بالحسن والقبح",
    "إسناد لا": "إسناد",
    "ترك أرق": "ترك",
    "ساقط لا يعود بولا": "ساقط لا يعود",
    "تخريج المناط اله": "تخريج المناط",
    "سبر وتقسيع كف": "سبر وتقسيم",
    "أشاعرة اه": "أشاعرة",
    "أشعري لا": "أشعري",
    "إرادة المعنى رن": "إرادة المعنى",
    "برهان الاستدلال طرف": "برهان الاستدلال",
    "برهان إِنّي ولتي ذا": "برهان إِنّي ولمّي",
    "برهان علة يح": "برهان علة",
    "بيان التفسير ني": "بيان التفسير",
    "بيان تفسير ره": "بيان تفسير",
    "بيان وتفسير رد": "بيان وتفسير",
    "تعارض بين الإشتراك والمجاز لاف": "تعارض بين الاشتراك والمجاز",
    "مجاز في التركيب لأ": "مجاز في التركيب",
    "تحسينى با": "تحسيني",
    "تحسينيات لحل": "تحسينيات",
    "مصالح تحسينات رق": "مصالح تحسينات",
    "صفة العلة لام": "صفة العلة",
    "صفة الكمال لام": "صفة الكمال",
    "صفة المجتهد بام": "صفة المجتهد",
    "تقييد بالغاية بعد الجمل بدلة": "تقييد بالغاية بعد الجمل",
    "معلول فم": "معلول",
    "معلولة شاهدة ©": "معلولة شاهدة",
    "أمر معلّق بالفاء قم": "أمر معلّق بالفاء",
    "معلق بشرط اد": "معلّق بشرط",
    "عرف عام ٍ": "عرف عام",
    "عرف خاص اد": "عرف خاص",
    "واقف مح": "واقف",
    "واقفية مح": "واقفية",
    "حكم الدليل العقلي ٍّ": "حكم الدليل العقلي",
    "ترجيح بين الأقيسة الع": "ترجيح بين الأقيسة العقلية",
    "قراءآت سبع": "قراءات سبع",
    # Additional verified OCR repairs from Phase 2 audit
    "حقيقة لغوية الع": "حقيقة لغوية",
    "تحريم إلا": "تحريم",
    "تحريم حقيقي لإلا": "تحريم حقيقي",
    "تكليف ةا": "تكليف",
    "محكوم عليه مم": "محكوم عليه",
    "سكران ابا": "سكران",
    "تقرير لال": "تقرير",
    "دعاء بحث": "دعاء",
    "بيان بان": "بيان",
    "بيان الإشارة الا": "بيان الإشارة",
    "معدول به عن سنن القياس ني": "معدول به عن سنن القياس",
    "تقدير لال": "تقدير",
    "تقديرات لإلا": "تقديرات",
    "مدلول ادل": "مدلول",
    "واجب مضي": "واجب مضيّق",
    "مناسنب مؤثّر": "مناسب مؤثّر",
    "مناسنب مؤثّر ف": "مناسب مؤثّر",
    "إستثاء ممتصل": "إستثناء متّصل",
    "إسطناءات متعدّدة": "إستثناءات متعدّدة",
    "إستثتاء من العدد جائز": "إستثناء من العدد جائز",
    "إستثناء من النقى": "إستثناء من النفي",
    "إستثنائي قل": "إستثنائي",
    "إستحسان بالمصلحة ©": "إستحسان بالمصلحة",
    "إستحسان ثابت باللص": "إستحسان ثابت بالنص",
    "إستحسان الستّة نفد": "إستحسان السنّة",
    "إستحسان عند الحنفية رده": "إستحسان عند الحنفية",
    "تخصيص بالأدلة المنقصلة": "تخصيص بالأدلة المنفصلة",
    "أعذار مسقطة للتكليف احق": "أعذار مسقطة للتكليف",
    "دلالة الالتزام حجة اقكة": "دلالة الالتزام حجة",
    "دلالة العام و مل": "دلالة العام",
    "دلالة مفهوم المخالفة سي": "دلالة مفهوم المخالفة",
    "مطلق الأمر ل لاقل": "مطلق الأمر",
    "أمر بالأمر بالشيء بم": "أمر بالأمر بالشيء",
    "أمر بعد استكذان بم": "أمر بعد استئذان",
    "أمر مجرّد عن القرائن درل": "أمر مجرّد عن القرائن",
    "حكم التخصيص ا أحكة": "حكم التخصيص",
    "مسا ل الأمر": "مسائل الأمر",
    "أدلة مخسّصة مم": "أدلة مخصّصة",
    "أدلة منفصلة لا تخّص مم": "أدلة منفصلة لا تخصّص",
    "غير واضح الدلالة من النصورص لا": "غير واضح الدلالة من النصوص",
    "خبر مستخنٍ عن الإضمار نا": "خبر مستغنٍ عن الإضمار",
    "قرينة عقلية برد": "قرينة عقلية",
    "قراءة الآخذ على المحدّث اد": "قراءة الآخذ على المحدّث",
    "قرآن اليد": "قرآن",
    "قِسَمم": "قِسَم",
    "أحكام التعليف": "أحكام التكليف",
    "إجتهاد بعد الي": "إجتهاد بعد النبي",
    "نسخ الرسم والتلاوة افد": "نسخ الرسم والتلاوة",
    "نسخ رسم القرآن بذ": "نسخ رسم القرآن",
    "عام بعد التخصيص وني": "عام بعد التخصيص",
    "عموم مخصورصضص": "عموم مخصوص",
    "إعتراضات واردة على القياس لإا": "إعتراضات واردة على القياس",
    "عام من فعل الرسول هل": "عام من فعل الرسول",
    "سنن هل": "سنن",
}

TRAILING_OCR_JUNK_TOKENS = {
    "مم", "لال", "ول", "عل", "لف", "عم", "قل", "ذا", "ني", "مل", "يل", "كه", "با", "لل",
    "بم", "فم", "لأ", "ده", "لإ", "نض", "ري", "ره", "وي", "يا", "اا", "اذ", "ةا", "زف",
    "اد", "نفد", "رده", "سي", "نا", "درل", "برد", "احا", "حخكا", "لاقل", "لست", "اقكة",
    "احق", "ادل", "ابا", "بان", "الا", "لإلا", "الع", "داه", "بولا", "لاخر", "مأ", "اه",
    "رن", "يح", "لاف", "لحـل", "لحل", "رق", "لام", "بام", "قم", "مح", "حك", "بم", "كف",
    "اله", "سب", "بل", "فح", "حم", "يد", "خرف", "أرق", "بدلة", "طرف",
    "افد", "بذ", "نكم", "وني", "لكت", "الاك", "اتيم", "اقيم", "لإا",
}

VALID_SHORT_END_WORDS = {
    "لا", "ما", "به", "له", "في", "من", "عن", "أو", "كل", "يد", "أب", "أخ", "حد", "حق",
    "شر", "ظن", "شك", "نص", "بد", "رد", "سد", "عد", "مد", "ال", "أم", "إن", "أن", "إذ",
    "لو", "لم", "لن", "قد", "بل", "ثم", "هو", "هي", "هم", "أق", "ذم", "عز", "بر", "فم",
}


def clean_canonical_title(t):
    t = re.sub(r"^[|\s.,،؛:٠-٩0-9«»\"'*°•\-_ـ/\\#+=~!©“”()\u064b-\u065f]+", "", t).strip()
    t = re.sub(r"[|\s.,،؛:٠-٩0-9«»\"'*°•\-_ـ/\\#+=~!©“”()\u064b-\u065f]+$", "", t).strip()
    if t in INDEX_OCR_EXACT_REPAIRS:
        t = INDEX_OCR_EXACT_REPAIRS[t]
    # Word-level OCR typo fixes
    t = re.sub(r"^إيراء\b", "إبراء", t)
    t = re.sub(r"^إيتهال\b", "إبتهال", t)
    t = re.sub(r"\bالستد\b", "السند", t)
    t = re.sub(r"\bالسيب\b", "السبب", t)
    t = re.sub(r"\bاللص\b", "النص", t)
    t = re.sub(r"\bباللص\b", "بالنص", t)
    t = re.sub(r"\bالسئة\b", "السنّة", t)
    t = re.sub(r"\bالستّة\b", "السنّة", t)
    t = re.sub(r"\bالمعلى\b", "المعنى", t)
    t = re.sub(r"\bالمرآد\b", "المراد", t)
    t = re.sub(r"\bالأثمة\b", "الأئمة", t)
    t = re.sub(r"\bالمديئة\b", "المدينة", t)
    t = re.sub(r"\bمبايئة\b", "مباينة", t)
    t = re.sub(r"\bمتبائن\b", "متباين", t)
    t = re.sub(r"\bالمنقصلة\b", "المنفصلة", t)
    t = re.sub(r"\bالنصورص\b", "النصوص", t)
    t = re.sub(r"\bمخسّصة\b", "مخصّصة", t)
    t = re.sub(r"\bإستثتاء\b", "إستثناء", t)
    t = re.sub(r"\bإستثاء\b", "إستثناء", t)
    t = re.sub(r"\bإسطناءات\b", "إستثناءات", t)
    t = re.sub(r"\bمناسنب\b", "مناسب", t)
    t = re.sub(r"\bاستكذان\b", "استئذان", t)
    t = re.sub(r"\bمستخنٍ\b", "مستغنٍ", t)
    t = re.sub(r"\bقراءآت\b", "قراءات", t)
    # Strip trailing OCR page-number patterns like ` ا احا`, ` د لي`, ` ل لاقل`, ` و مل`
    t = re.sub(r"\s+[ادول]\s+[^\s]{1,5}$", "", t).strip()
    # Strip known trailing 1-3 char OCR page-number junk token
    toks = t.split()
    while len(toks) >= 2 and (
        toks[-1] in TRAILING_OCR_JUNK_TOKENS
        or (len(re.sub(r"[\u064b-\u065f]", "", toks[-1])) == 1 and toks[-1] not in {"و"})
    ):
        if toks[-1] in VALID_SHORT_END_WORDS and toks[-1] not in {"بل", "فم", "يد"}:
            break
        toks.pop()
    t = " ".join(toks).strip()
    t = re.sub(r"[\s\u064b-\u065f©“”().,،؛:]+$", "", t).strip()
    return t


def extract_printed_page_hint(raw_s):
    m = re.search(r"([0-9٠-٩]{1,4})\s*[|\s.,،؛:«»\"'*°•\-_]*$", raw_s)
    if not m:
        return None
    val = int(m.group(1).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")))
    return val if 1 <= val <= 1722 else None


# ---------------------------------------------------------------------------
# Load & Restore the Full Ajam Corpus
# ---------------------------------------------------------------------------
def build_restored_corpus():
    p1 = split_pages(V1_PATH.read_text(encoding="utf-8"))
    p2 = split_pages(V2_PATH.read_text(encoding="utf-8"))
    pages = {**p1, **p2}

    body_pages = list(range(41, 1101)) + list(range(1107, 1769))
    lines_all = []
    for p in body_pages:
        for li, ln in enumerate(pages[p].split("\n")):
            lines_all.append((p, li, ln))

    bullet_starts = [
        i for i, (p, li, ln) in enumerate(lines_all)
        if BULLET_RE.match(ln) or (p == 1070 and ln.strip().startswith("أ لعلم الضروري"))
    ]
    bullets = []
    for bi, start_li in enumerate(bullet_starts):
        h_text = None
        h_start_li = start_li
        j = start_li - 1
        prev_lim = bullet_starts[bi - 1] + 1 if bi > 0 else 0
        while j >= prev_lim and (not lines_all[j][2].strip() or re.fullmatch(r"[0-9٠-٩\s.,،؛:|]+", lines_all[j][2].strip())):
            j -= 1
        if j >= prev_lim and is_heading_line(lines_all[j][2]):
            h_text = clean_heading_raw(lines_all[j][2])
            h_start_li = j
            if j > prev_lim and lines_all[j - 1][0] == lines_all[j][0] and is_heading_line(lines_all[j - 1][2]):
                prev2 = lines_all[j - 2][2].strip() if j >= 2 else ""
                if (
                    (not prev2)
                    or any(ch in prev2 for ch in [")", "(", "»"])
                    or re.search(r"[0-9٠-٩]", prev2)
                    or CITATION_PAIR_RE.search(prev2)
                ):
                    h_text = clean_heading_raw(lines_all[j - 1][2]) + " " + h_text
                    h_start_li = j - 1
        bullets.append({
            "bi": bi,
            "start_li": start_li,
            "h_start_li": h_start_li,
            "page": lines_all[start_li][0],
            "pre_heading": h_text,
            "pre_norm": norm_ar(h_text) if h_text else "",
        })

    for bi, b in enumerate(bullets):
        real_end = bullets[bi + 1]["h_start_li"] if bi + 1 < len(bullets) else len(lines_all)
        slice_lines = lines_all[b["start_li"]:real_end]
        while len(slice_lines) > 1 and (
            not slice_lines[-1][2].strip()
            or norm_ar(clean_heading_raw(slice_lines[-1][2])) in NON_TERM_2
        ):
            slice_lines.pop()
        raw_txt = "\n".join(x[2] for x in slice_lines).strip()
        b["end_page"] = slice_lines[-1][0] if slice_lines else b["page"]
        b["raw_text"] = raw_txt
        b["text"] = clean_bullet_text(raw_txt)
        rk, cd = detect_author_rank(raw_txt)
        b["rank"] = rk
        b["author"] = cd
        first_words = " ".join(AR_WORD_RE.findall(b["text"])[:18])
        b["lead_norm"] = strip_al_norm(first_words)
        b["words"] = len(WORD_RE.findall(b["text"]))

    # Load cleaned Official Index
    clean_cat = json.loads((SCRATCH / "ajam_clean_catalog.json").read_text(encoding="utf-8"))
    letter_page_ranges = {row["letter"]: (row["pdf_start"], row["pdf_end"]) for row in clean_cat["letter_summary"]}

    GENUINE_CONSECUTIVE_HOMOGRAPHS = {"ال", "ان", "انما", "اي", "ايمان", "مال", "محرم", "اماره"}
    canon_raw = []
    for e in clean_cat["official_index"]:
        ct = clean_canonical_title(e["term"])
        cn = norm_ar(ct)
        if (
            canon_raw
            and canon_raw[-1]["norm"] == cn
            and canon_raw[-1]["letter"] == e["letter"]
            and cn not in GENUINE_CONSECUTIVE_HOMOGRAPHS
            and not (cn == "قراءه" and len(canon_raw) >= 1)
        ):
            continue
        canon_raw.append({
            "letter": e["letter"],
            "title": ct,
            "norm": cn,
            "no_al": strip_al_norm(ct),
            "idx_page": e["idx_page"],
            "printed_hint": extract_printed_page_hint(e.get("raw", "")),
        })

    by_L_idx = defaultdict(list)
    for c in canon_raw:
        by_L_idx[c["letter"]].append(c)

    # Helper to find exact bullet index by PDF page & substring
    def find_bullet(pdf_page, substr, heading_match=None):
        for b in bullets:
            if b["page"] == pdf_page:
                if heading_match and b["pre_heading"] and heading_match in norm_ar(b["pre_heading"]):
                    return b["bi"]
                if substr and substr in b["text"]:
                    return b["bi"]
        for b in bullets:
            if abs(b["page"] - pdf_page) <= 1 and substr and substr in b["text"]:
                return b["bi"]
        return None

    EXPLICIT_BULLET_PINS = {}  # (letter, norm) -> bullet_idx

    pin_specs = [
        # Pillars & critical splits
        ("ت", "تخصص",         424, "التخصّص ما هو إلا بيان", None),
        ("ت", "تخصيص",        424, "التخصيص لا يجوز إلا بدلالة", None),
        ("ا", "استحسان",      156, "بالاستحسان", None),
        ("ق", "قران",        1179, "ليس من كتاب الله شيء", None),
        # Injected verified body entries
        ("ا", "التزام",       279, None, "التزام"),
        ("ح", "حيض",          670, "الحيض في الشريعة", None),
        ("د", "دال",          724, "الدال - هو المعر", None),
        ("س", "سفر",          812, None, "سفر"),
        ("ص", "صحابي",        876, None, "صحابي"),
        ("ص", "صفه",          884, None, "صفه"),
        ("ع", "عالم",         931, None, "عالم"),
        ("ع", "عقل",          985, None, "عقل"),
        ("ع", "علم ضروري",   1070, "العلم الضروري عند المتكلمين", "علم ضروري"),
        ("ف", "فرق",         1133, "حقيقة الفرق هي الفصل", None),
        ("ق", "قراءه شاذه",  1179, "القراءة الشاد", "قراءه شاذه"),
        ("م", "المستفتي",    1459, None, "المستفتي"),
        ("م", "المفتي",      1538, None, "المفتي"),
        ("م", "مناسب موثر",  1606, None, "مناسب"),
        ("و", "واجب موسع",   1739, "الواجب الموسع وهو", None),
    ]
    for L, nm, pg, sub, hm in pin_specs:
        bi = find_bullet(pg, sub, hm)
        if bi is not None:
            EXPLICIT_BULLET_PINS[(L, nm)] = bi
        else:
            print(f"  [WARN] Could not resolve explicit pin for ({L}, {nm}) on PDF p.{pg}")

    # Fix `قراءة` immediately preceding `قرآن` -> `قِران`
    for idx_i, item in enumerate(by_L_idx["ق"]):
        if item["title"] == "قرآن" and idx_i > 0 and by_L_idx["ق"][idx_i - 1]["norm"] == "قراءه":
            by_L_idx["ق"][idx_i - 1]["title"] = "قِران"
            by_L_idx["ق"][idx_i - 1]["norm"] = "قران"
            by_L_idx["ق"][idx_i - 1]["no_al"] = "قران"
            qiran_bi = find_bullet(1179, "الاستدلال بالقر", None)
            if qiran_bi is not None:
                EXPLICIT_BULLET_PINS[("ق", "قِران_exact")] = qiran_bi

    # Letter bullet boundaries
    letter_bullet_bounds = {}
    cur_b = 0
    for L_i, L in enumerate(ARABIC_LETTERS):
        p_lo, _ = letter_page_ranges[L]
        if L_i == 0:
            b_start = 0
        else:
            b_start = cur_b
            for bi in range(max(0, cur_b - 5), len(bullets)):
                if bullets[bi]["page"] >= p_lo:
                    if bullets[bi]["pre_heading"]:
                        fl = norm_ar(bullets[bi]["pre_heading"])[:1]
                        if fl == L or fl in CONFUSABLE[L]:
                            b_start = bi
                            break
                    if bullets[bi]["page"] > p_lo:
                        b_start = bi
                        break
        letter_bullet_bounds[L] = [b_start, len(bullets)]
        if L_i > 0:
            letter_bullet_bounds[ARABIC_LETTERS[L_i - 1]][1] = b_start
        cur_b = b_start + 1

    GARBLED_HEAD_TO_CANON = {
        "تخلء": "نميمه",
        "واب": "واجب",
        "مطلقيق": "مطلق",
        "يشمن": "يقين",
        "حادب": "حد",
        "باس": "ياس",
        "مائع": "مانع",
        "خاصض": "خاص",
        "يمين اللخو": "يمين اللغو",
        "تحديل مبهم": "تعديل مبهم",
        "نض اجمالي": "نقض اجمالي",
        "مقدمه الواحب": "مقدمه الواجب",
        "اخضصش": "اخص",
        "مجتهد قي": "مجتهد فيه",
        "مجتهد مطلقي": "مجتهد مطلق",
        "مجتهد مفيد": "مجتهد مقيد",
        "مجمل احقه بيان تفسيري": "مجمل لحقه بيان تفسيري",
        "مجمل موول": "مجمل موول",
        "نهي عن التصزفات": "نهي عن التصرفات",
        "نهي عن التصزفات الشرعيه": "نهي عن التصرفات الشرعيه",
        "تهي التحريم": "نهي التحريم",
        "تهي عن الافعال": "نهي عن الافعال",
        "واجب مصطيق": "واجب مضيق",
        "واحجبب مطلق ا ا ا": "واجب مطلق",
        "واجب مفيد": "واجب مقيد",
        "واجب مهد": "واجب محدد",
        "واحجب مخير": "واجب مخير",
        "واحجب مشروط": "واجب مشروط",
        "وجب كفاني": "واجب كفائي",
        "و احجاب كيني": "واجب عيني",
        "وجب تغيهيري": "واجب تخييري",
        "واجب تعميني": "واجب تعييني",
        "ونجب على الكفايه": "واجب على الكفايه",
        "واب موقت": "واجب موقت",
        "قاء": "فاء",
        "متم": "مال",
        "مناسب موذر": "مناسب موثر",
        "التزام المذهشب": "التزام المذهب",
    }

    def bullet_pre_norm(b):
        pn = b["pre_norm"]
        return GARBLED_HEAD_TO_CANON.get(pn, pn) if pn else ""

    def heading_sim(a, b):
        if not a or not b:
            return 0.0
        if a == b:
            return 1.0
        return 1.0 - levenshtein(a, b) / max(len(a), len(b), 1)

    def run_lcs_anchors(c_list, b_lo_L, b_hi_L):
        headed_bis = [bi for bi in range(b_lo_L, b_hi_L) if bullets[bi]["pre_heading"]]
        Mc, Mb = len(c_list), len(headed_bis)
        matches_for_c = []
        for ci, ce in enumerate(c_list):
            cn = ce["norm"]
            m_list = []
            for hi_idx, bi in enumerate(headed_bis):
                bpn = bullet_pre_norm(bullets[bi])
                if not bpn:
                    continue
                if cn == bpn:
                    m_list.append((hi_idx, 10.0))
                elif abs(len(cn) - len(bpn)) <= max(3, int(0.35 * max(len(cn), len(bpn)))):
                    sim = heading_sim(cn, bpn)
                    if sim >= 0.72:
                        m_list.append((hi_idx, 6.0 * sim))
            matches_for_c.append(m_list)

        best_by_hi = [(0.0, -1, -1)] * (Mb + 1)
        back = {}
        for ci in range(Mc):
            updates = []
            for hi_idx, sc in matches_for_c[ci]:
                prev_sc, prev_ci, prev_hi = best_by_hi[hi_idx]
                updates.append((hi_idx, prev_sc + sc, prev_ci, prev_hi))
            for hi_idx, new_sc, prev_ci, prev_hi in updates:
                back[(ci, hi_idx)] = (prev_ci, prev_hi)
                for k in range(hi_idx + 1, Mb + 1):
                    if new_sc > best_by_hi[k][0]:
                        best_by_hi[k] = (new_sc, ci, hi_idx)
                    else:
                        break
        anchors = {}
        _, cur_ci, cur_hi = best_by_hi[Mb]
        while cur_ci != -1:
            anchors[cur_ci] = headed_bis[cur_hi]
            cur_ci, cur_hi = back[(cur_ci, cur_hi)]
        return anchors

    # Inject verified missing body entries into exact monotonic slot using initial LCS anchors!
    INJECT_BY_LETTER = defaultdict(list)
    for L, title, p_hint in [
        ("ا", "إلتزام", 239),
        ("ح", "حيض", 630),
        ("د", "دال", 684),
        ("س", "سفر", 772),
        ("ص", "صحابي", 836),
        ("ص", "صفة", 844),
        ("ع", "عالِم", 891),
        ("ع", "عقل", 945),
        ("ع", "علم ضروري", 1030),
        ("ف", "فرق", 1087),
        ("ق", "قراءة شاذة", 1133),
        ("م", "المستفتي", 1413),
        ("م", "المفتي", 1492),
        ("م", "مناسب مؤثّر", 1560),
        ("و", "واجب موسّع", 1693),
    ]:
        INJECT_BY_LETTER[L].append((title, p_hint))

    for L, specs in INJECT_BY_LETTER.items():
        b_lo_L, b_hi_L = letter_bullet_bounds[L]
        # Process in reverse pin_bi order or re-anchor cleanly per insertion
        for title, p_hint in sorted(specs, key=lambda x: EXPLICIT_BULLET_PINS.get((L, norm_ar(x[0])), 0)):
            nm = norm_ar(title)
            na = strip_al_norm(title)
            if any(c["norm"] == nm or c["no_al"] == na for c in by_L_idx[L]):
                continue
            pin_bi = EXPLICIT_BULLET_PINS.get((L, nm))
            if pin_bi is None:
                continue
            init_anc = run_lcs_anchors(by_L_idx[L], b_lo_L, b_hi_L)
            # Find exact monotonic bracket [left_ci .. right_ci] around pin_bi
            left_ci = -1
            right_ci = len(by_L_idx[L])
            for aci, abi in sorted(init_anc.items()):
                if abi < pin_bi:
                    left_ci = aci
                elif abi > pin_bi:
                    right_ci = aci
                    break
            # Inside (left_ci + 1 .. right_ci), insert at Arabic lexical position (comparing no_al)
            insert_pos = right_ci
            for pos in range(left_ci + 1, right_ci):
                if by_L_idx[L][pos]["no_al"] > na:
                    insert_pos = pos
                    break
            by_L_idx[L].insert(insert_pos, {
                "letter": L,
                "title": title,
                "norm": nm,
                "no_al": na,
                "idx_page": 0,
                "printed_hint": p_hint,
            })

    # Assign sequential canonical IDs (cid)
    canon_idx = []
    for L in ARABIC_LETTERS:
        for item in by_L_idx[L]:
            item["cid"] = len(canon_idx)
            canon_idx.append(item)

    # Precompute chronological cliffs
    cliff_at = [0.0] * len(bullets)
    for bi in range(1, len(bullets)):
        r_prev = bullets[bi - 1]["rank"]
        r_curr = bullets[bi]["rank"]
        if r_curr is None and bi + 1 < len(bullets):
            r_curr = bullets[bi + 1]["rank"]
        if r_prev is not None and r_curr is not None and r_curr < r_prev:
            jump = r_prev - r_curr
            cliff_at[bi] = min(18.0, 6.0 + jump * 0.35) if jump >= 4 else 3.0

    major_cliff_prefix = [0] * (len(bullets) + 1)
    for bi in range(len(bullets)):
        major_cliff_prefix[bi + 1] = major_cliff_prefix[bi] + (1 if cliff_at[bi] >= 10.0 else 0)

    def segment_cliff_penalty(b_lo, b_hi_excl):
        if b_hi_excl - b_lo <= 1:
            return 0.0
        cnt = major_cliff_prefix[b_hi_excl] - major_cliff_prefix[b_lo + 1]
        return -22.0 * cnt

    def subject_match_score(ce, bullet):
        score = 0.0
        cn = ce["no_al"]
        lead = bullet["lead_norm"]
        lead_toks = lead.split()
        head_toks = cn.split()

        bpn = bullet_pre_norm(bullet)
        if bpn:
            sim = heading_sim(ce["norm"], bpn)
            if sim >= 0.85:
                score += 28.0
            elif sim >= 0.65:
                score += 15.0

        if cn and len(cn) >= 2:
            if lead.startswith(cn):
                score += 14.0
            elif cn in " ".join(lead_toks[:8]):
                score += 10.0
            elif cn in lead:
                score += 6.0
            elif len(head_toks) >= 2:
                hits = sum(1 for t in head_toks if len(t) >= 2 and any(t in lt or lt in t for lt in lead_toks[:12]))
                if hits == len(head_toks):
                    score += 11.0
                elif hits >= max(1, len(head_toks) - 1):
                    score += 5.0
            elif len(cn) >= 3:
                best_w = max(
                    (1.0 - levenshtein(cn, lt) / max(len(cn), len(lt), 1) for lt in lead_toks[:8] if len(lt) >= 2),
                    default=0.0,
                )
                if best_w >= 0.70:
                    score += 9.0 * best_w

        ph = ce.get("printed_hint")
        if ph is not None:
            _, b_printed = pdf_to_printed(bullet["page"])
            if abs(b_printed - ph) <= 1:
                score += 6.0
            elif abs(b_printed - ph) <= 3:
                score += 2.0
            elif abs(b_printed - ph) > 12:
                score -= 8.0
        return score

    entry_spans = {}
    stats = Counter()

    for L in ARABIC_LETTERS:
        c_list = by_L_idx[L]
        b_lo_L, b_hi_L = letter_bullet_bounds[L]
        if not c_list or b_lo_L >= b_hi_L:
            continue

        Mc = len(c_list)
        anchors = run_lcs_anchors(c_list, b_lo_L, b_hi_L)

        # Enforce explicit verified anchor pins (maintaining strict monotonicity!)
        pinned_cis = set()
        for ci, ce in enumerate(c_list):
            pin_key = (L, "قِران_exact") if ce["title"] == "قِران" else (L, ce["norm"])
            if pin_key in EXPLICIT_BULLET_PINS:
                p_bi = EXPLICIT_BULLET_PINS[pin_key]
                if b_lo_L <= p_bi < b_hi_L:
                    for other_ci in list(anchors.keys()):
                        if other_ci in pinned_cis:
                            continue
                        if (other_ci < ci and anchors[other_ci] >= p_bi) or (other_ci > ci and anchors[other_ci] <= p_bi):
                            del anchors[other_ci]
                    anchors[ci] = p_bi
                    pinned_cis.add(ci)

        first_is_synthetic = False
        if 0 not in anchors:
            anchors[0] = b_lo_L
            first_is_synthetic = True
        stats["anchored"] += len(anchors) - (1 if first_is_synthetic else 0)

        sorted_cis = sorted(anchors.keys())
        gap_pairs = list(zip(sorted_cis, sorted_cis[1:] + [Mc]))

        final_starts = dict(anchors)
        methods = {}
        for ci in anchors:
            if ci in pinned_cis:
                methods[ci] = "verified_pin"
            elif ci == 0 and first_is_synthetic:
                methods[ci] = "letter_start"
            else:
                methods[ci] = "anchored_exact_or_fuzzy"

        for ci_a, ci_b in gap_pairs:
            if ci_b == ci_a + 1:
                continue
            missing_cis = list(range(ci_a + 1, ci_b))
            b_start = anchors[ci_a]
            b_end = anchors[ci_b] if ci_b < Mc else b_hi_L
            avail_bullets = list(range(b_start + 1, b_end))
            K = len(missing_cis)

            if len(avail_bullets) < K:
                for k_i, mci in enumerate(missing_cis):
                    if k_i < len(avail_bullets):
                        final_starts[mci] = avail_bullets[k_i]
                        methods[mci] = "dp_tight"
                        stats["dp_recovered"] += 1
                    else:
                        stats["unassignable"] += 1
                continue

            M_av = len(avail_bullets)
            NEG = -1e12
            dp = [[NEG] * M_av for _ in range(K)]
            par = [[-1] * M_av for _ in range(K)]

            for k in range(K):
                mci = missing_cis[k]
                ce = c_list[mci]
                for pos in range(k, M_av - (K - 1 - k)):
                    bi = avail_bullets[pos]
                    node_sc = subject_match_score(ce, bullets[bi]) + cliff_at[bi]
                    if (
                        cliff_at[bi] == 0.0
                        and bullets[bi - 1]["rank"] is not None
                        and bullets[bi]["rank"] is not None
                        and bullets[bi]["rank"] >= bullets[bi - 1]["rank"]
                    ):
                        node_sc -= 4.0
                    if k == 0:
                        dp[0][pos] = node_sc + segment_cliff_penalty(b_start, bi)
                    else:
                        best_prev = NEG
                        best_p = -1
                        for p_prev in range(k - 1, pos):
                            cand = dp[k - 1][p_prev] + segment_cliff_penalty(avail_bullets[p_prev], bi)
                            if cand > best_prev:
                                best_prev = cand
                                best_p = p_prev
                        dp[k][pos] = best_prev + node_sc
                        par[k][pos] = best_p

            best_last_pos = max(
                range(K - 1, M_av),
                key=lambda pos: dp[K - 1][pos] + 0.15 * segment_cliff_penalty(avail_bullets[pos], b_end),
            )
            chosen = [0] * K
            cur_p = best_last_pos
            for k in range(K - 1, -1, -1):
                chosen[k] = avail_bullets[cur_p]
                cur_p = par[k][cur_p]
            for mci, bi in zip(missing_cis, chosen):
                final_starts[mci] = bi
                methods[mci] = "dp_chrono_recovered"
                stats["dp_recovered"] += 1

        assigned_cis = sorted(final_starts.keys())
        for idx_pos, ci in enumerate(assigned_cis):
            b_s = final_starts[ci]
            b_e = final_starts[assigned_cis[idx_pos + 1]] if idx_pos + 1 < len(assigned_cis) else b_hi_L
            entry_spans[c_list[ci]["cid"]] = (b_s, b_e, methods[ci])

    # Materialize entries & disambiguate duplicate short index heads whose 2nd word was OCR-dropped
    restored = []
    for ce in canon_idx:
        cid = ce["cid"]
        if cid not in entry_spans:
            continue
        b_s, b_e, meth = entry_spans[cid]
        b_slice = bullets[b_s:b_e]
        if not b_slice:
            continue
        p_start, p_end = b_slice[0]["page"], b_slice[-1]["end_page"]
        vol_s, pr_s = pdf_to_printed(p_start)
        _, pr_e = pdf_to_printed(p_end)

        title = ce["title"]
        first_txt = b_slice[0]["text"]
        # Disambiguate sub-entries whose 2nd word was dropped in Official Index
        if norm_ar(title) == "نسخ" and pr_s >= 1624 and "نسخ التلاوة والحكم" in first_txt:
            title = "نسخ التلاوة والحكم"
        elif norm_ar(title) == "واجب" and pr_s >= 1688 and "الواجب المحد" in first_txt:
            title = "واجب محدّد"
        elif norm_ar(title) == "عله" and pr_s >= 1005 and "المتعد" in first_txt:
            title = "علة متعدّية"
        elif norm_ar(title) == "فرض" and pr_s >= 1078 and "فرض الكفاية" in first_txt:
            title = "فرض كفاية"
        elif norm_ar(title) == "مجمل" and pr_s >= 1375 and "المجمل المؤو" in first_txt:
            title = "مجمل مؤوّل"
        elif norm_ar(title) == "عام" and pr_s >= 914 and "العام المخص" in first_txt:
            title = "عام مخصّص"
        elif norm_ar(title) == "قلب" and pr_s >= 1148 and "قلب العلة" in first_txt:
            title = "قلب العلة"
        elif norm_ar(title) == "قياس" and pr_s >= 1191 and "أنواع القياس" in first_txt:
            title = "أنواع القياس (قياس أدون)"
        elif norm_ar(title) == "ني" and "النيّة" in first_txt:
            title = "نيّة"
        elif norm_ar(title) == "ني" and "نيّة القلب" in first_txt:
            title = "نيّة القلب"
        elif norm_ar(title) == "شروط" and "شروط الاستفتاء" in first_txt:
            title = "شروط الاستفتاء"
        elif norm_ar(title) == "صحه" and pr_s >= 839 and "الصحة مطلق" in first_txt:
            title = "صحة مطلقة"
        elif norm_ar(title) == "بدع" and pr_s >= 329 and "البدع المحر" in first_txt:
            title = "بدع محرّمة"
        elif norm_ar(title) == "لغه" and pr_s >= 1262 and "لغة معر" in first_txt:
            title = "لغة معرّبة"

        restored.append({
            "cid": cid,
            "letter": ce["letter"],
            "title": title,
            "norm": norm_ar(title),
            "no_al": strip_al_norm(title),
            "method": meth,
            "volume": vol_s,
            "pdf_start": p_start,
            "pdf_end": p_end,
            "printed_start": pr_s,
            "printed_end": pr_e,
            "printed_pages": format_printed_pages(vol_s, pr_s, pr_e),
            "quotes_count": len(b_slice),
            "words": sum(b["words"] for b in b_slice),
            "first_author": b_slice[0]["author"],
            "last_author": b_slice[-1]["author"],
            "quotes": [b["text"] for b in b_slice],
        })

    stats["canonical"] = len(canon_idx)
    stats["materialized"] = len(restored)
    return restored, dict(stats)


# ---------------------------------------------------------------------------
# Non-Usul Exclusion Filters & Standalone Core Usul Candidates
# ---------------------------------------------------------------------------
LOGIC_KALAM_PAT = re.compile(
    r"^(?:جوهر|عرض|اعراض|هيول|ماهيه|ماهي|انيه|هويه|مقولات|مقوله|جنس|فصل|نوع|خاصه|كليات|جزئيات|قضيه|قضايا|"
    r"موجبه|سالبه|محمول|موضوع|مقدمات البرهان|مقدمه|شكل اول|شكل ثان|شكل ثالث|شكل رابع|قياس اقتراني|قياس استثنائي|"
    r"حد اوسط|حد وسط|حد اكبر|حد اصغر|هيئه الحد|وهميات|مشهورات|مسلمات|مقبولات|مظنونات|مخيلات|بديهيات|ضروريات عقليه|"
    r"اوائل|اوليات|فطريات|تجربيات|حدسيات|برهان|سفسطه|مغالطه|شغبيه|خطابه|شعر|تناقض|عكس مستوي|عكس نقيض|"
    r"لزوم|تلازم|ملازمه|عليه|معلول|دور|تسلسل|محال|ممتنع|ممكن|واجب الوجود|قديم|حادث|حدوث|عدم|وجود|كون|حركه|سكون|"
    r"زمان|مكان|جسم|اجسام|ذات|ذاتي|صفات|توحيد|الهيات|نبوه|معجزه|كرامه|لطف|اصلح|صلاح|توليد|كسب|جبر|قدر|قدريه|"
    r"اختيار|اراده|مشيئه|خلق الافعال|تكليف ما لا يطاق|عوض|الم|لذه|وعد|وعيد|ايمان|كفر|فسق|نفاق|توبه|شفاعه|امامه|"
    r"خلافه|عصمه|بداء|تقيه|غيب|وحي|الهام|رؤيا|فطره|نفس|روح|قلب|ذهن|خيال|حس|حواس|مدركات|معلومات|تصديقات|تصورات|"
    r"معقولات|محسوسات|موجود|معدوم|شخص|تشخص|طبيعه|طبع|مطلب هل|مطلب ما|مطلب اي|ما صدق|لازم الماهيه|مبدا|مبادئ|"
    r"اباضيه|اشعري|اشاعره|معتزله|جهميه|خوارج|شيعه|اماميه|زيديه|ظاهريه|مرجئه|واقفه|واقفيه|باطنيه|كراميه|ماتريديه|"
    r"حنفيه|شافعيه|مالكيه|حنابله|احناف|بغداديون|بصريون|كوفيون|متكلمون|فلاسفه|حكماء|صوفيه|عجارده|نجدات|صفريه|ازارقه|"
    r"مذهب شافعي|مذهب حنفي|مذهب مالكي|مذهب ظاهري|ابتداع|اثبات|اسئله|استخبار|افهام|ادراكات|اعتبار|اقدم|توليد|قدره الله)"
)

GRAMMAR_LANG_PAT = re.compile(
    r"^(?:اسم|اسماء|فعل|افعال|حرف|حروف|مبتدا|خبر|فاعل|مفعول|مبني للمفعول|مضارع|ماض|مصدر|مشتق|جامد|نكره|معرفه|"
    r"ضمير|ضمائر|مفرد|مثنى|جمع|جموع|مذكر|مؤنث|اعراب|بناء|نحو|صرف|تصريف|بلاغه|فصاحه|بيان|بديع|معاني|"
    r"استعاره|كنايه|تشبيه|تمثيل|توريه|طباق|جناس|سجع|ايجاز|اطناب|مساواه|تقديم|تاخير|حذف|اضمار|تقدير|التفات|"
    r"استفهام|نداء|تمني|ترجي|تعجب|قسم|جواب|عطف|توكيد|تاكيد|بدل|نعت|حال|تمييز|ظرف|جار ومجرور|"
    r"الف|باء|تاء|ثاء|جيم|حاء|خاء|دال|ذال|راء|زاي|سين|شين|صاد|ضاد|طاء|ظاء|عين|غين|فاء|قاف|كاف|لام|ميم|نون|هاء|واو|ياء|"
    r"همزه|يا|هل|اين|متى|كيف|كم|اي|ان|انما|لكن|بل|او|ام|ثم|حتى|من|الى|عن|على|في|رب|كي|لعل|كان|ليت|لو|لولا|لا|لم|لن|ما|اذ|اذا|قد|سوف|كل|بعض|غير|سوى|عند|مع|بين|قبل|بعد|دون|فوق|تحت|ال|الفاظ|لفظ|كلمه|كلام|جمله|عباره|لغه|لغوي|وضع الكلام|صوت|نطق|مخارج|اجناس|ابانه|نعت)"
)

FIQH_ETHICS_PAT = re.compile(
    r"^(?:ابراء|اجاره|بيع|ربا|قرض|رهن|ضمان|كفاله|حواله|وكاله|وكيل|شركه|مضاربه|قراض|مساقاه|مزارعه|وديعه|عاريه|غصب|"
    r"شفعه|وقف|هبه|وصيه|وصايا|وصي|ميراث|مواريث|فرائض|وارث|ارث|عتق|عتاق|ولاء|نكاح|زواج|طلاق|خلع|ظهار|ايلاء|لعان|عده|"
    r"رضاع|نفقه|حضانه|صداق|مهر|صلاه|زكاه|صوم|صيام|حج|عمره|طهاره|وضوء|غسل|تيمم|نجاسه|حيض|نفاس|جهاد|سير|غنائم|فيء|جزيه|خراج|"
    r"حدود|قصاص|ديه|ديات|قسامه|تعزير|جنايه|جنايات|سرقه|زنا|قذف|شرب|بغي|رده|مرتد|قضاء|قاضي|دعوى|بينه|بينات|شهاده|شهادات|اقرار|يمين|ايمان|نذر|كفاره|"
    r"مال|اموال|ملك|ملكيه|تملك|عقد|عقود|خيار|فسخ|اقاله|تبرع|معاوضه|معاملات|عبادات|عادات|"
    r"ورع|وقار|تقوى|زهد|صبر|شكر|رضا|توكل|اخلاص|رياء|كبر|حسد|غضب|حلم|عدل|ظلم|احسان|بر|اثم|معصيه|ذنب|طاعه|قربه|"
    r"ياس|طمع|خوف|رجاء|محبه|حزن|فرح|امل|اجل|موت|حياه|دنيا|اخره|جنه|نار|ثواب|عقاب|ابتلاء|ابتهال|اتعاظ|استعاذه|دعاء|تضرع|"
    r"يوم العروبه|هجره|شهامه|هذر|امانه|امانات|وفاء|خيانه|صدق|كذب|غيبه|نميمه|بهتان|مؤامره|استشاره|ولايه|اماره|سلطان|رعيه|"
    r"ابراد|اذان|اقامه|جمعه|عيد|مسجد|قبله|كعبه|احرام|اضحيه|عقيقه|ذبيحه|صيد|اطعمه|اشربه|لباس|زينه|طب|تداوي|سفر|مرض|مريض|"
    r"صبي|طفل|مجنون|معتوه|سفيه|عبد|رقيق|حر|ذمي|كافر|مسلم|مؤمن|فاسق|عادل|صالح|ولي|نبي|رسول|صحابه|تابعون|علماء|فقهاء|ناس|قوم|انسان|رجل|امراه|"
    r"اذن|ابتداء|اتصال|اثر|اثنان|اجتماع|احتقار|اذاعه|ارهاب|استئذان|استثمار|استدراج|استسلام|استشهاد|استعمال|استغلال|ازهاء|تواجد|املاص|بخل|جزع|تابير)"
)

# Explicit non-Usul guard list (never allowed inside any subEntries)
NON_USUL_SUB_BLOCKLIST = {
    "اجاره", "ابراء", "وكاله", "ورع", "وقار", "يوم العروبه", "يمين اللغو",
    "شهاده الزور", "اباضيه", "معتزله", "جوهر", "هيولى", "شهامه", "هذر",
    "بيع فاسد وصحيح", "وقف", "تفويض", "عرض", "خفاء", "فرض", "علم",
    "استثنائي", "استثناء من العدد جائز", "تواجد عند السماع", "نميمه",
    "املاص المراه", "حكم الجهل", "حكم الزنا", "حكم اللقيط", "حكم المرتد",
    "حكم اليمين", "حكم البيع", "حكم النكاح", "حكم الطلاق", "حكم القذف",
    "شروط الصلاه", "شروط الزكاه", "شروط البيع", "شروط النكاح", "شروط الشهاده",
    "اسباب الميراث", "اسباب النكاح", "اسباب الطلاق", "اسباب الملك",
    "موانع الارث", "موانع النكاح", "موانع الشهاده", "موانع القصاص",
}

# Curated standalone core Usul candidates (for `reports/ajam_standalone_candidates_phase2.md`)
# Keys are raw Arabic strings; normalized via strip_al_norm() at runtime!
# Format: raw_title -> (theme_label, optional_parent_term_name_in_498_or_None)
STANDALONE_CORE_USUL_RAW = {
    # 1. مقاصد الشريعة والمصلحة والمآلات
    "مقاصد": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مقاصد الشريعة": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مقاصد الأحكام": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مقاصد أصلية": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مقاصد تبعية": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مقاصد المكلف": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مصلحة": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مصالح": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مصلحة معتبرة": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مصلحة ملغاة": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مصلحة عامة": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مصلحة خاصة": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مصالح ضرورية": ("مقاصد الشريعة والمصلحة والمآلات", "الضروري والحاجي والتحسيني"),
    "مصالح حاجية": ("مقاصد الشريعة والمصلحة والمآلات", "الضروري والحاجي والتحسيني"),
    "مصالح تحسينية": ("مقاصد الشريعة والمصلحة والمآلات", "الضروري والحاجي والتحسيني"),
    "مفسدة": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مفاسد": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مآلات الأعمال": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مآل التطبيق": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مآل": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "حيلة": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "حيل": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "نفي الحرج": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "رفع الحرج": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "حرج": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "مشقة": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "تيسير": ("مقاصد الشريعة والمصلحة والمآلات", None),
    "حكمة التشريع": ("مقاصد الشريعة والمصلحة والمآلات", "الحكمة"),
    "غاية مقصودة من علم أصول الفقه": ("مقاصد الشريعة والمصلحة والمآلات", "أصول الفقه"),
    "ضرورة": ("مقاصد الشريعة والمصلحة والمآلات", "الضروري والحاجي والتحسيني"),
    "ضرورات": ("مقاصد الشريعة والمصلحة والمآلات", "الضروري والحاجي والتحسيني"),
    "حاجة": ("مقاصد الشريعة والمصلحة والمآلات", "الضروري والحاجي والتحسيني"),
    "حاجيات": ("مقاصد الشريعة والمصلحة والمآلات", "الضروري والحاجي والتحسيني"),
    "تحسينيات": ("مقاصد الشريعة والمصلحة والمآلات", "الضروري والحاجي والتحسيني"),
    "تكميليات": ("مقاصد الشريعة والمصلحة والمآلات", "الضروري والحاجي والتحسيني"),
    "درء المفاسد": ("مقاصد الشريعة والمصلحة والمآلات", None),

    # 2. دلالات الألفاظ عند الحنفية (تُحفظ مستقلةً وتُلحق الأربع ببطاقتَي المنطوق والدلالة للاستزادة!)
    "عبارة النص": ("دلالات الألفاظ عند الحنفية", "المنطوق"),
    "إشارة النص": ("دلالات الألفاظ عند الحنفية", "المنطوق"),
    "دلالة النص": ("دلالات الألفاظ عند الحنفية", "المنطوق"),
    "اقتضاء النص": ("دلالات الألفاظ عند الحنفية", "المنطوق"),
    "خفي": ("دلالات الألفاظ عند الحنفية", "الدلالة"),
    "خفى": ("دلالات الألفاظ عند الحنفية", "الدلالة"),
    "مشكل": ("دلالات الألفاظ عند الحنفية", "الدلالة"),
    "دلالة السياق": ("دلالات الألفاظ عند الحنفية", "الدلالة"),
    "دلالة الاقتران": ("دلالات الألفاظ عند الحنفية", "الدلالة"),
    "قوة الوضوح": ("دلالات الألفاظ عند الحنفية", "الدلالة"),
    "تفسير": ("دلالات الألفاظ عند الحنفية", None),
    "تفسير النصوص": ("دلالات الألفاظ عند الحنفية", None),
    "تفسير تشريعي": ("دلالات الألفاظ عند الحنفية", None),
    "تفسير فقهي": ("دلالات الألفاظ عند الحنفية", None),
    "تفسير قضائي": ("دلالات الألفاظ عند الحنفية", None),
    "معنى النص": ("دلالات الألفاظ عند الحنفية", "المنطوق"),
    "مقتضى النص": ("دلالات الألفاظ عند الحنفية", "المنطوق"),
    "دليل الخطاب": ("دلالات الألفاظ عند الحنفية", "مفهوم المخالفة"),

    # 3. الاستدلال والأصول العملية والحجية
    "إستنباط": ("الاستدلال والأصول العملية والحجية", None),
    "حجية": ("الاستدلال والأصول العملية والحجية", None),
    "حجية القياس": ("الاستدلال والأصول العملية والحجية", "القياس"),
    "حجية السنة": ("الاستدلال والأصول العملية والحجية", "السنة"),
    "حجية خبر الواحد": ("الاستدلال والأصول العملية والحجية", "الآحاد"),
    "حجية الظواهر": ("الاستدلال والأصول العملية والحجية", "الظاهر"),
    "أصالة البراءة": ("الاستدلال والأصول العملية والحجية", "استصحاب العدم الأصلي"),
    "براءة أصلية": ("الاستدلال والأصول العملية والحجية", "استصحاب العدم الأصلي"),
    "براءة الذمة": ("الاستدلال والأصول العملية والحجية", "استصحاب العدم الأصلي"),
    "إباحة أصلية": ("الاستدلال والأصول العملية والحجية", "استصحاب العدم الأصلي"),
    "أصالة الاحتياط": ("الاستدلال والأصول العملية والحجية", "الاحتياط"),
    "أصالة الاستصحاب": ("الاستدلال والأصول العملية والحجية", "الاستصحاب"),
    "أصالة الإباحة": ("الاستدلال والأصول العملية والحجية", "استصحاب العدم الأصلي"),
    "أصالة التخيير": ("الاستدلال والأصول العملية والحجية", "التخيير"),
    "أصول عملية": ("الاستدلال والأصول العملية والحجية", None),
    "أصول لفظية": ("الاستدلال والأصول العملية والحجية", None),
    "قرينة": ("الاستدلال والأصول العملية والحجية", None),
    "قرائن": ("الاستدلال والأصول العملية والحجية", None),
    "عمل أهل المدينة": ("الاستدلال والأصول العملية والحجية", "إجماع أهل المدينة"),
    "إجماع العترة": ("الاستدلال والأصول العملية والحجية", "الإجماع"),
    "إجماع منقول": ("الاستدلال والأصول العملية والحجية", "الإجماع"),
    "إجماع الصحابة": ("الاستدلال والأصول العملية والحجية", "الإجماع"),
    "إجماع احادي": ("الاستدلال والأصول العملية والحجية", "الإجماع"),
    "سنة تشريعية": ("الاستدلال والأصول العملية والحجية", "السنة"),
    "سنة غير تشريعية": ("الاستدلال والأصول العملية والحجية", "السنة"),
    "سنة تقريرية": ("الاستدلال والأصول العملية والحجية", "السنة"),
    "سنة قولية": ("الاستدلال والأصول العملية والحجية", "السنة"),
    "سنة فعلية": ("الاستدلال والأصول العملية والحجية", "السنة"),
    "دليل عقلي": ("الاستدلال والأصول العملية والحجية", "الدليل"),
    "دليل نقلي": ("الاستدلال والأصول العملية والحجية", "الدليل"),
    "دليل شرعي": ("الاستدلال والأصول العملية والحجية", "الدليل"),
    "دليل قطعي": ("الاستدلال والأصول العملية والحجية", "الدليل"),
    "دليل ظني": ("الاستدلال والأصول العملية والحجية", "الدليل"),
    "دليل إجمالي": ("الاستدلال والأصول العملية والحجية", "الدليل"),
    "دليل تفصيلي": ("الاستدلال والأصول العملية والحجية", "الدليل"),
    "خبر مستفيض": ("الاستدلال والأصول العملية والحجية", "المستفيض"),

    # 4. القياس والعلة ومسالكها
    "إخالة": ("القياس والعلة ومسالكها", "المناسبة"),
    "علة غائية": ("القياس والعلة ومسالكها", "العلة (في القياس)"),
    "علة باعثة": ("القياس والعلة ومسالكها", "العلة (في القياس)"),
    "علة مؤثرة": ("القياس والعلة ومسالكها", "العلة (في القياس)"),
    "علة جامعة": ("القياس والعلة ومسالكها", "العلة (في القياس)"),
    "قياس الأولى": ("القياس والعلة ومسالكها", "القياس"),
    "قياس الأولوية": ("القياس والعلة ومسالكها", "القياس"),
    "قياس التمثيل": ("القياس والعلة ومسالكها", "القياس"),
    "قياس العكس": ("القياس والعلة ومسالكها", "القياس"),
    "قياس الإطراد": ("القياس والعلة ومسالكها", "القياس"),
    "قياس السبر": ("القياس والعلة ومسالكها", "القياس"),
    "قياس فاسد": ("القياس والعلة ومسالكها", "القياس"),
    "قياس في اللغات": ("القياس والعلة ومسالكها", "القياس"),
    "مسلك": ("القياس والعلة ومسالكها", "مسالك العلة"),

    # 5. الأحكام والتكليف والقواعد
    "حكم وضعي": ("الأحكام والتكليف والقواعد", "الحكم الشرعي"),
    "أهلية": ("الأحكام والتكليف والقواعد", None),
    "عوارض الأهلية": ("الأحكام والتكليف والقواعد", "العوارض السماوية"),
    "عوارض مكتسبة": ("الأحكام والتكليف والقواعد", "العوارض السماوية"),
    "أحكام تكليفية": ("الأحكام والتكليف والقواعد", "الحكم التكليفي"),
    "أحكام وضعية": ("الأحكام والتكليف والقواعد", "الحكم الشرعي"),
    "واجب نفسي": ("الأحكام والتكليف والقواعد", "الواجب"),
    "واجب غيري": ("الأحكام والتكليف والقواعد", "الواجب"),
    "وجوب الأداء": ("الأحكام والتكليف والقواعد", "الإيجاب"),
    "وجوب شرعي": ("الأحكام والتكليف والقواعد", "الإيجاب"),
    "إلزام": ("الأحكام والتكليف والقواعد", None),
    "تشريع": ("الأحكام والتكليف والقواعد", None),
    "مشروعية": ("الأحكام والتكليف والقواعد", None),
    "تأسيس": ("الأحكام والتكليف والقواعد", None),
    "تخريج": ("الأحكام والتكليف والقواعد", None),
    "تخريج الفروع على الأصول": ("الأحكام والتكليف والقواعد", None),
    "قواعد أصولية": ("الأحكام والتكليف والقواعد", None),
    "قواعد فقهية": ("الأحكام والتكليف والقواعد", None),
    "قواعد لغوية للاستنباط": ("الأحكام والتكليف والقواعد", None),
    "قاعدة كلية": ("الأحكام والتكليف والقواعد", None),
    "قاعدة الذرائع": ("الأحكام والتكليف والقواعد", "سد الذرائع"),
    "إجزاء": ("الأحكام والتكليف والقواعد", None),
    "بدعة": ("الأحكام والتكليف والقواعد", None),
    "بدع": ("الأحكام والتكليف والقواعد", None),
    "تدرج في التشريع": ("الأحكام والتكليف والقواعد", None),
    "عزائم": ("الأحكام والتكليف والقواعد", "العزيمة"),

    # 6. الاجتهاد والتقليد والتعارض والنسخ
    "إجتهاد بياني": ("الاجتهاد والتعارض والنسخ", "الاجتهاد"),
    "إجتهاد قياسي": ("الاجتهاد والتعارض والنسخ", "الاجتهاد"),
    "إجتهاد استصلاحي": ("الاجتهاد والتعارض والنسخ", "الاجتهاد"),
    "إجتهاد مطلق": ("الاجتهاد والتعارض والنسخ", "الاجتهاد"),
    "إجتهاد مقيد": ("الاجتهاد والتعارض والنسخ", "الاجتهاد"),
    "إجتهاد لا ينقض باجتهاد": ("الاجتهاد والتعارض والنسخ", "الاجتهاد"),
    "مجتهد مقيد": ("الاجتهاد والتعارض والنسخ", "المجتهد المطلق"),
    "مجتهد مستقل": ("الاجتهاد والتعارض والنسخ", "المجتهد المطلق"),
    "مجتهدون منتسبون": ("الاجتهاد والتعارض والنسخ", "المجتهد في مذهب إمامه"),
    "نسخ جزئي": ("الاجتهاد والتعارض والنسخ", "النسخ"),
    "نسخ كلي": ("الاجتهاد والتعارض والنسخ", "النسخ"),
    "نسخ صريح": ("الاجتهاد والتعارض والنسخ", "النسخ"),
    "نسخ ضمني": ("الاجتهاد والتعارض والنسخ", "النسخ"),
    "نكرة في سياق النفي": ("الاجتهاد والتعارض والنسخ", "العام"),
    "مذهب الصحابي": ("الاجتهاد والتعارض والنسخ", "قول الصحابي"),
    "شرائع من قبلنا": ("الاجتهاد والتعارض والنسخ", "شرع من قبلنا"),
    "إحتمال": ("الاجتهاد والتعارض والنسخ", None),
    "إختلاف": ("الاجتهاد والتعارض والنسخ", None),
    "قصر": ("الاجتهاد والتعارض والنسخ", None),
    "تبديل": ("الاجتهاد والتعارض والنسخ", None),
}
STANDALONE_CORE_USUL = {strip_al_norm(k): v for k, v in STANDALONE_CORE_USUL_RAW.items()}

# Direct Tier C semantic sub-branch recoveries (6 verified terms)
TIER_C_DIRECT_RECOVERIES = {
    159: ["قراءات سبع", "قراءة السبعة"],
    228: ["نهي عنه لوصف لازم"],
    274: ["نص قطعي"],
    295: ["إلا أداة حصر بعد النفي"],
    304: ["نسخ التلاوة والحكم", "نسخ الرسم والتلاوة"],
    395: ["عرف خاص", "عرف عام وخاص"],
}

# Override refined Tier B primary targets to avoid duplicating parent entries across sibling cards
TIER_B_TARGET_OVERRIDES = {
    339: ["ضروري", "حاجي", "تحسيني"],
    392: ["إستقراء بالجزئي على الكلي"],
    393: ["إستقراء فقهي"],
    394: ["تخصيص بالعادة", "عادة وعرف"],
    434: ["ترجيح بين الأقيسة العقلية", "ترجيح بين حدود سمعية"],
    473: ["عدم التأثير في الأصل", "عدم التأثير في الحكم", "عدم التأثير في الوصف"],
    486: ["محرّم", "محرّم لغيره"],
    13:  ["صحابي"],
    21:  ["دال"],
    49:  ["عقل"],
    62:  ["إلتزام"],
    332: ["سبر وتقسيم"],
    343: ["تخريج المناط"],
    406: ["المفتي"],
    407: ["المستفتي"],
    458: ["حيض"],
    80:  ["حقيقة لغوية", "حقيقة"],
    397: ["مجتهد مطلق", "مجتهد"],
}


def load_usul_terms():
    txt = USUL_TERMS_PATH.read_text(encoding="utf-8")
    m = re.search(r"(?:window\.|const\s+)USUL_TERMS\s*=\s*", txt)
    if not m:
        raise RuntimeError(f"Could not locate USUL_TERMS in {USUL_TERMS_PATH}")
    terms, _ = json.JSONDecoder().raw_decode(txt, m.end())
    return terms


# ---------------------------------------------------------------------------
# Sub-branch Parent Resolver (100% Dynamic Name->ID Lookup — Zero Hardcoded IDs!)
# ---------------------------------------------------------------------------
PREFIX_TO_PARENT_NAME = [
    # Multi-word specific prefixes first
    ("اصول الفقه", "أصول الفقه"),
    ("علم اصول الفقه", "أصول الفقه"),
    ("مفهوم المخالفه", "مفهوم المخالفة"),
    ("مفهوم الموافقه", "مفهوم الموافقة"),
    ("دلاله مفهوم", "مفهوم المخالفة"),
    ("دلاله الالفاظ", "الدلالة"),
    ("دلاله اللفظ", "الدلالة"),
    ("دلاله المطابقه", "المطابقة"),
    ("دلاله التضمن", "التضمن"),
    ("دلاله الالتزام", "الالتزام"),
    ("دلاله التزام", "الالتزام"),
    ("دلاله التزاميه", "الالتزام"),
    ("دلاله الاشاره", "دلالة الإشارة"),
    ("دلاله الاقتضاء", "دلالة الاقتضاء"),
    ("دلاله التنبيه", "دلالة التنبيه والإيماء"),
    ("دلاله الايماء", "دلالة التنبيه والإيماء"),
    ("دلاله الامر", "الأمر"),
    ("دلاله النهي", "النهي"),
    ("دلاله العام", "العام"),
    ("دلاله الخاص", "الخاص"),
    ("دلاله النص", "المنطوق"),
    ("دلاله السياق", "الدلالة"),
    ("دلاله الاقتران", "الدلالة"),
    ("عباره النص", "المنطوق"),
    ("اشاره النص", "المنطوق"),
    ("اقتضاء النص", "المنطوق"),
    ("مقتضى النص", "المنطوق"),
    ("فحوى الخطاب", "فحوى الخطاب"),
    ("لحن الخطاب", "لحن الخطاب"),
    ("دليل الخطاب", "مفهوم المخالفة"),
    ("خبر الواحد", "الآحاد"),
    ("اخبار الاحاد", "الآحاد"),
    ("خبر احاد", "الآحاد"),
    ("خبر الاحاد", "الآحاد"),
    ("سنه الاحاد", "الآحاد"),
    ("خبر متواتر", "التواتر"),
    ("خبر مشهور", "المستفيض"),
    ("خبر مستفيض", "المستفيض"),
    ("سنه مشهوره", "السنة"),
    ("خبر مرسل", "المرسل"),
    ("حديث مرسل", "المرسل"),
    ("حديث منقطع", "المنقطع"),
    ("حديث متواتر", "التواتر"),
    ("حديث احاد", "الآحاد"),
    ("حديث مشهور", "المستفيض"),
    ("اجماع سكوتي", "الإجماع السكوتي"),
    ("اجماع صريح", "الإجماع"),
    ("اجماع اهل المدينه", "إجماع أهل المدينة"),
    ("تخريج المناط", "تخريج المناط"),
    ("تخريج مناط", "تخريج المناط"),
    ("تنقيح المناط", "تنقيح المناط"),
    ("تحقيق المناط", "تحقيق المناط"),
    ("عدم التاثير", "عدم التأثير"),
    ("فساد الاعتبار", "فساد الاعتبار"),
    ("فساد الوضع", "فساد الوضع"),
    ("فرض كفايه", "فرض الكفاية"),
    ("فرض كفائي", "فرض الكفاية"),
    ("فرض عين", "فرض العين"),
    ("واجب كفائي", "فرض الكفاية"),
    ("واجب على الكفايه", "فرض الكفاية"),
    ("واجب عيني", "فرض العين"),
    ("واجب مخير", "الواجب المخير"),
    ("واجب تخييري", "الواجب المخير"),
    ("واجب معين", "الواجب"),
    ("واجب تعييني", "الواجب"),
    ("واجب مضيق", "الواجب المضيق"),
    ("واجب موسع", "الواجب الموسع"),
    ("واجب موقت", "الواجب"),
    ("واجب مطلق", "الواجب"),
    ("واجب مقيد", "الواجب"),
    ("واجب محدد", "الواجب المحدد"),
    ("حقيقه شرعيه", "الحقيقة الشرعية"),
    ("حقيقه عرفيه", "الحقيقة العرفية"),
    ("حقيقه لغويه", "الحقيقة اللغوية"),
    ("مجاز عقلي", "مجاز الإسناد"),
    ("مجاز لغوي", "المجاز"),
    ("قياس الشبه", "قياس الشبه"),
    ("قياس العله", "قياس العلة"),
    ("قياس الدلاله", "قياس الدلالة"),
    ("قياس في معنى الاصل", "القياس في معنى الأصل"),
    ("عله متعديه", "العلة المتعدية"),
    ("عله قاصره", "العلة القاصرة"),
    ("عله مركبه", "العلة المركبة"),
    ("عله شرعيه", "العلة الشرعية"),
    ("تعارض الادله", "التعارض"),
    ("تعارض الدليلين", "التعارض"),
    ("تعارض الاقيسه", "التعارض"),
    ("ترجيح بين الاقيسه", "الترجيح"),
    ("ترجيح باعتبار", "الترجيح"),
    ("ترجيح بحسب", "الترجيح"),
    ("شروط العله", "العلة (في القياس)"),
    ("شروط القياس", "القياس"),
    ("شروط الاجتهاد", "الاجتهاد"),
    ("شروط المجتهد", "المجتهد المطلق"),
    ("شروط النسخ", "النسخ"),
    ("شروط التكليف", "التكليف"),
    ("شروط الاستفتاء", "المستفتي"),
    ("شروط الترجيح", "الترجيح"),
    ("شروط الاستثناء", "الاستثناء"),
    ("شروط الامر", "الأمر"),
    ("شروط التخصيص", "التخصيص"),
    ("شروط التواتر", "التواتر"),
    ("شروط الراوي", "العدالة"),
    ("شروط الاجماع", "الإجماع"),
    ("مسالك العله", "مسالك العلة"),
    ("تخصيص العله", "تخصيص العلة"),
    ("تخصيص العام", "التخصيص"),
    ("تخصيص عموم", "التخصيص"),
    ("تخصيص الكتاب", "التخصيص"),
    ("تخصيص السنه", "التخصيص"),
    ("تخصيص القران", "التخصيص"),
    ("استصحاب حال", "الاستصحاب"),
    ("استصحاب حكم", "الاستصحاب"),
    ("استصحاب الحكم", "الاستصحاب"),
    ("استصحاب العدم", "استصحاب العدم الأصلي"),
    ("استصحاب البراءه", "استصحاب العدم الأصلي"),
    ("استصحاب الكلي", "الاستصحاب"),
    ("مطلق الامر", "الأمر"),
    ("صيغه الامر", "الأمر"),
    ("صيغه النهي", "صيغة «لا تفعل»"),
    ("مقدمه الواجب", "مقدمة الواجب"),
    ("مقدمه الوجوب", "مقدمة الواجب"),
    ("ما لا يتم الواجب", "مقدمة الواجب"),
    ("قراءه", "القراءة المتواترة"),
    ("قراءات", "القراءة المتواترة"),
    # Single-word core Usul family prefixes (strictly Usul!)
    ("تخصيص", "التخصيص"),
    ("مخصص", "المخصص"),
    ("مخصصات", "المخصص"),
    ("استثناء", "الاستثناء"),
    ("استثناءات", "الاستثناء"),
    ("قياس", "القياس"),
    ("اقيسه", "القياس"),
    ("مقيس", "القياس"),
    ("عله", "العلة (في القياس)"),
    ("علل", "العلة (في القياس)"),
    ("تعليل", "العلة (في القياس)"),
    ("اجماع", "الإجماع"),
    ("نسخ", "النسخ"),
    ("ناسخ", "الناسخ"),
    ("منسوخ", "المنسوخ"),
    ("استحسان", "الاستحسان"),
    ("استصحاب", "الاستصحاب"),
    ("استقراء", "الاستقراء"),
    ("استدلال", "الاستدلال"),
    ("اجتهاد", "الاجتهاد"),
    ("مجتهد", "المجتهد المطلق"),
    ("مجتهدون", "المجتهد المطلق"),
    ("تقليد", "التقليد"),
    ("فتوى", "الفتيا"),
    ("افتاء", "الفتيا"),
    ("ترجيح", "الترجيح"),
    ("ترجيحات", "الترجيح"),
    ("تعارض", "التعارض"),
    ("دلاله", "الدلالة"),
    ("دليل", "الدليل"),
    ("ادله", "الدليل"),
    ("امر", "الأمر"),
    ("اوامر", "الأمر"),
    ("نهي", "النهي"),
    ("نواهي", "النهي"),
    ("عام", "العام"),
    ("عموم", "العام"),
    ("خاص", "الخاص"),
    ("خصوص", "الخاص"),
    ("مطلق", "المطلق"),
    ("اطلاق", "المطلق"),
    ("مقيد", "المقيد"),
    ("تقييد", "المقيد"),
    ("مجمل", "المجمل"),
    ("اجمال", "المجمل"),
    ("بيان", "البيان"),
    ("مبين", "المبين"),
    ("ظاهر", "الظاهر"),
    ("تاويل", "التأويل"),
    ("مؤول", "التأويل"),
    ("نص", "النص"),
    ("مفهوم", "المفهوم"),
    ("منطوق", "المنطوق"),
    ("محكم", "المحكم"),
    ("متشابه", "المتشابه"),
    ("مفسر", "المفسر"),
    ("واجب", "الواجب"),
    ("وجوب", "الإيجاب"),
    ("مندوب", "المندوب"),
    ("ندب", "الندب"),
    ("محرم", "الحرام"),
    ("حرام", "الحرام"),
    ("تحريم", "التحريم"),
    ("حرمه", "التحريم"),
    ("مكروه", "المكروه"),
    ("كراهه", "الكراهة"),
    ("مباح", "المباح"),
    ("اباحه", "الإباحة"),
    ("رخصه", "الرخصة"),
    ("رخص", "الرخصة"),
    ("عزيمه", "العزيمة"),
    ("عزائم", "العزيمة"),
    ("سبب", "السبب"),
    ("اسباب", "السبب"),
    ("شرط", "الشرط"),
    ("شروط", "الشرط"),
    ("مانع", "المانع"),
    ("موانع", "المانع"),
    ("صحه", "الصحة"),
    ("صحيح", "الصحة"),
    ("بطلان", "البطلان والفساد"),
    ("باطل", "البطلان والفساد"),
    ("فساد", "البطلان والفساد"),
    ("فاسد", "البطلان والفساد"),
    ("اداء", "الأداء"),
    ("قضاء", "القضاء"),
    ("اعاده", "الإعادة"),
    ("تكليف", "التكليف"),
    ("مكلف", "المحكوم عليه"),
    ("حكم", "الحكم الشرعي"),
    ("احكام", "الحكم الشرعي"),
    ("حقيقه", "الحقيقة اللغوية"),
    ("مجاز", "المجاز"),
    ("مشترك", "المشترك"),
    ("اشتراك", "المشترك"),
    ("مترادف", "المترادف"),
    ("ترادف", "المترادف"),
    ("متباين", "المتباينتان"),
    ("متواطئ", "المتواطئ"),
    ("مشكك", "المشكك"),
    ("سنه", "السنة"),
    ("سنن", "السنة"),
    ("حديث", "الحديث"),
    ("خبر", "الخبر"),
    ("اخبار", "الخبر"),
    ("تواتر", "التواتر"),
    ("متواتر", "التواتر"),
    ("راوي", "العدالة"),
    ("روايه", "الخبر"),
    ("جرح", "الجرح"),
    ("تعديل", "التعديل"),
    ("عداله", "العدالة"),
    ("سند", "الخبر"),
    ("اسناد", "الخبر"),
    ("تدليس", "التدليس"),
    ("نقض", "النقض"),
    ("كسر", "الكسر"),
    ("قلب", "القلب"),
    ("معارضه", "المعارضة في الأصل"),
    ("مناقضه", "المناقضة"),
    ("طرد", "الطرد"),
    ("دوران", "الدوران"),
    ("سبر", "السبر والتقسيم"),
    ("مناسب", "المناسبة"),
    ("مناسبه", "المناسبة"),
    ("شبه", "الشبه"),
    ("عرف", "تحكيم العادة"),
    ("عاده", "العادة القولية والفعلية"),
    ("مصلحه", "المصالح المرسلة"),
    ("مصالح", "المصالح المرسلة"),
    ("ذريعه", "سد الذرائع"),
    ("ذرائع", "سد الذرائع"),
    ("استصلاح", "المصالح المرسلة"),
    ("اصل", "الأصل"),
    ("اصول", "أصول الفقه"),
    ("عوارض", "العوارض السماوية"),
    ("حد", "الحد"),
    ("رسم", "الحد الرسمي التام"),
    ("تعريف", "الحد"),
    ("علم", "العلم"),
    ("ظن", "الظن"),
    ("شك", "الشك"),
    ("يقين", "العلم"),
    ("وهم", "الوهم"),
    ("جهل", "الجهل"),
    ("نظر", "النظر"),
    ("جدل", "الجدل"),
    ("اكراه", "المكره"),
    ("قران", "الكتاب"),
    ("كتاب", "الكتاب"),
    ("الفاظ", "الدلالة"),
    ("حجه", "الدليل"),
    ("حجيه", "الدليل"),
    ("مناط", "تنقيح المناط"),
]

SECONDARY_KW_TO_PARENT_NAME = [
    ("القياس", "القياس"), ("العله", "العلة (في القياس)"), ("الاجماع", "الإجماع"),
    ("التخصيص", "التخصيص"), ("النسخ", "النسخ"), ("الامر", "الأمر"),
    ("النهي", "النهي"), ("الاستثناء", "الاستثناء"), ("الاستصحاب", "الاستصحاب"),
    ("الاستحسان", "الاستحسان"), ("الاجتهاد", "الاجتهاد"), ("التقليد", "التقليد"),
    ("المجتهد", "المجتهد المطلق"), ("المفهوم", "المفهوم"), ("المنطوق", "المنطوق"),
    ("المطلق", "المطلق"), ("المقيد", "المقيد"), ("المجمل", "المجمل"),
    ("التاويل", "التأويل"), ("التعارض", "التعارض"), ("الترجيح", "الترجيح"),
    ("الواجب", "الواجب"), ("الحكم الشرعي", "الحكم الشرعي"), ("خبر الواحد", "الآحاد"),
    ("المتواتر", "التواتر"), ("الدلاله", "الدلالة"), ("المصلحه", "المصالح المرسلة"),
    ("العرف", "تحكيم العادة"), ("الذرائع", "سد الذرائع"), ("اصول الفقه", "أصول الفقه"),
]

# Context filter for ambiguous heads
AMBIGUOUS_USUL_HEADS = {"حكم", "احكام", "علم", "حد", "سبب", "اسباب", "شرط", "شروط", "مانع", "موانع", "اصل", "اصول", "عقل", "نظر", "قلب", "جمع", "فرق", "قول", "فعل", "خبر", "الفاظ", "مصلحه", "مصالح"}
NON_USUL_MODIFIER_RE = re.compile(
    r"زنا|سرقه|قذف|شرب|خمر|قصاص|ديه|طلاق|نكاح|بيع|ربا|اجاره|وقف|وصيه|ميراث|ارث|فرائض|صلاه|زكاه|صوم|حج|طهاره|"
    r"لقيط|مرتد|كافر|ذمي|عبد|رقيق|حربي|ميت|جنين|حيوان|شعر|نحو|صرف|بلاغه|عروض|طب|هندسه|فلك|منطق|فلسف|الهي|"
    r"كلامي|نحوي|صرفي|طبيعي|رياضي|جنائي|جنائيه|مدني|دولي|سياسي|مالي|اداري|تجاري|قانون|معتزله|اشاعره|خوارج|شيعه|"
    r"حنبلي|شافعي|حنفي|مالكي|ظاهري|صوفي|ادب|تفسير القران|تاريخ|جغراف|موسيق|شهاده|يمين|نذر|كفاره|ضمان|رهن|كفاله|وكاله|"
    r"شفعه|غصب|وديعه|عاريه|شركه|مضاربه|عقد|عقود|جنايات|جنايه|مملوك|صبيان|المراه|المرأه|الرجال|النساء"
)
USUL_POSITIVE_TEXT_RE = re.compile(
    r"أصول الفقه|الأصولي|القياس|التخصيص|العام|الخاص|النسخ|الإجماع|المجتهد|الاجتهاد|العلة|الحكم الشرعي|التكليف|"
    r"الخطاب|الدلالة|الاستدلال|الاستصحاب|الاستحسان|المصلحة|المقاصد|المطلق|المقيد|المجمل|الظاهر|المفهوم|المنطوق|"
    r"خبر الواحد|المتواتر|الأمر|النهي|الواجب|الندب|التحريم|الكراهة|الإباحة|السبب|الشرط|المانع|الصحة|البطلان|الفساد"
)


def is_non_usul_entry(entry):
    """Returns category string ('B1'/'B2'/'B3') if entry is non-Usul, else None."""
    n = entry["no_al"]
    n_full = entry["norm"]
    if n in NON_USUL_SUB_BLOCKLIST or n_full in NON_USUL_SUB_BLOCKLIST:
        return "B3"
    if n in STANDALONE_CORE_USUL:
        if entry["title"] == "مال":
            return "B3"
        return None
    if re.match(r"^(?:خبر الواحد|خبر احاد|خبر متواتر|خبر مشهور|خبر مرسل|اخبار الاحاد|الفاظ العموم|الفاظ الجموع|بدل البعض|حصر الخبر|مقدمه الواجب|مقدمه الوجوب|قضاء|اداء|اعاده|حد|رسم|دال|مدلول|فرض كفايه|فرض عين|استثناء|حكم|احكام|عله|علل|شرط|شروط|مانع|موانع|سبب|اسباب|اصل|اصول|قلب|فرق|جمع|عقل|علم|نظر|فعل|افعال النبي|قول الصحابي|تقدير|تقرير|ترك|دعاء|صفه|سفر|حيض|موت|نفاس|هزل|سكران|صيغه|بيان|مبين|تقييد|مقيد|مطلق|مفسر|مؤول|ظاهر|نص|مجمل|محكم|متشابه|منطوق|مفهوم|دلاله|دليل|ادله|حقيقه|مجاز|مشترك|مترادف|متباين|متواطئ|مشكك|ترادف|اشتراك|اطلاق|تخصيص|مخصص|نسخ|ناسخ|منسوخ|امر|اوامر|نهي|نواهي|واجب|وجوب|مندوب|ندب|حرام|تحريم|محرم|مكروه|كراهه|مباح|اباحه|رخصه|عزيمه|صحه|صحيح|بطلان|باطل|فساد|فاسد|تكليف|مكلف|سنه|سنن|حديث|تواتر|متواتر|راوي|روايه|جرح|تعديل|عداله|سند|اسناد|تدليس|اجماع|قياس|مقيس|اقيسه|نقض|كسر|معارضه|مناقضه|طرد|دوران|سبر|مناسب|شبه|مناط|تخريج|تنقيح|تحقيق|جدل|مناظره|استصحاب|استحسان|استقراء|استدلال|اجتهاد|مجتهد|تقليد|فتوى|افتاء|مفتي|مستفتي|تعارض|ترجيح|عرف|عاده|ذريعه|ذرائع|استصلاح|مصلحه|مصالح|مقاصد|اكراه|نسيان|سهو|جهل|وهم|شك|ظن|يقين|قراءه|قراءات|قران|كتاب|ايه|صحابي|عوارض|اهليه|نيه)", n):
        first = n.split()[0]
        if first in AMBIGUOUS_USUL_HEADS and NON_USUL_MODIFIER_RE.search(n):
            return "B3"
        return None
    if LOGIC_KALAM_PAT.match(n):
        return "B1"
    if FIQH_ETHICS_PAT.match(n):
        return "B3"
    if GRAMMAR_LANG_PAT.match(n):
        return "B2"
    return None


def main():
    print("Step 1: Restoring full Ajam corpus with verified pins & OCR cleaning...")
    restored, restore_stats = build_restored_corpus()
    print(f"  Restored: {restore_stats}")

    PILLARS_20 = [
        "قياس", "نسخ", "سبب", "سنه", "حقيقه", "مجمل", "مجتهد", "نهي", "واجب", "مطلق",
        "تخصيص", "استحسان", "حد", "عله", "اجماع", "امر", "عام", "شرط", "اجتهاد", "اصول الفقه",
    ]
    by_norm = defaultdict(list)
    by_noal = defaultdict(list)
    for e in restored:
        by_norm[e["norm"]].append(e)
        by_noal[e["no_al"]].append(e)

    print("\n=== 20 MAJOR PILLARS CHECK ===")
    for pk in PILLARS_20:
        cands = by_norm.get(pk) or by_noal.get(pk)
        h = max(cands, key=lambda x: x["words"])
        print(
            f"  [{h['title']:12s}] ({h['method']:22s}) | {h['printed_pages']:15s} | "
            f"{h['words']:6,d}w | {h['quotes_count']:3d}q | {h['quotes'][0][:55]}"
        )

    # Step 2: Load 498 terms + Tier A/B matching + Trilingual + Sigla
    print("\nStep 2: Mapping 498 Usul terms (Tier A/B + 6 Tier C direct sub-branch recoveries)...")
    usul_terms = load_usul_terms()
    assert len(usul_terms) == 498, f"Expected 498 terms, got {len(usul_terms)}"

    m498_data = json.loads((SCRATCH / "matching_498_final.json").read_text(encoding="utf-8"))
    m498_by_id = {r["id"]: r for r in m498_data["records"]}
    sigla_data = json.loads((SCRATCH / "sigla_clean.json").read_text(encoding="utf-8"))
    trilingual_map = json.loads((SCRATCH / "trilingual_clean.json").read_text(encoding="utf-8"))

    def resolve_ajam_entry(target_str):
        t_clean = clean_canonical_title(target_str)
        tn = norm_ar(t_clean)
        tna = strip_al_norm(t_clean)
        cands = by_norm.get(tn) or by_noal.get(tna)
        if not cands:
            return None
        if t_clean in {"قرآن", "القرآن"}:
            q_cands = [c for c in cands if c["title"] == "قرآن"]
            if q_cands:
                return max(q_cands, key=lambda x: x["words"])
        if t_clean == "مآل":
            m_cands = [c for c in cands if c["title"] == "مآل"]
            if m_cands:
                return m_cands[0]
        return max(cands, key=lambda x: x["words"])

    def lookup_trilingual(titles):
        for t in titles:
            for k in (norm_ar(t), strip_al_norm(t)):
                if k in trilingual_map:
                    tr = trilingual_map[k]
                    return {"en": tr["en"], "fr": tr["fr"]}
        return None

    term_records = {}
    assigned_primary_cids = set()
    unresolved_primary = []

    for ut in usul_terms:
        tid = ut["id"]
        if tid in ALL_BLOCKED_IDS:
            continue

        mrec = m498_by_id[tid]
        tier = mrec["tier"]
        target_list = None
        final_tier = None

        if tid in TIER_C_DIRECT_RECOVERIES:
            target_list = TIER_C_DIRECT_RECOVERIES[tid]
            final_tier = "C_sub"
        elif tier in ("A", "B"):
            final_tier = tier
            if tid in TIER_B_TARGET_OVERRIDES:
                target_list = TIER_B_TARGET_OVERRIDES[tid]
            else:
                raw_at = re.sub(r"\([^)]*\)", "", mrec["ajam_term"])
                target_list = [p.strip() for p in re.split(r"\s*/\s*", raw_at) if p.strip()]
        else:
            continue

        prim_entries = []
        seen_cids = set()
        for tgt in target_list:
            e = resolve_ajam_entry(tgt)
            if e and e["cid"] not in seen_cids:
                seen_cids.add(e["cid"])
                assigned_primary_cids.add(e["cid"])
                prim_entries.append(e)
            elif not e:
                unresolved_primary.append((tid, ut["term"], tgt))

        if not prim_entries:
            unresolved_primary.append((tid, ut["term"], str(target_list)))
            continue

        tril = lookup_trilingual([e["title"] for e in prim_entries] + [ut["term"]])
        term_records[tid] = {
            "termId": tid,
            "term": ut["term"],
            "category": ut["category"],
            "categoryLabel": ut.get("categoryLabel", ""),
            "matchTier": final_tier,
            "trilingual": tril,
            "primaryEntries": prim_entries,
            "subEntries": [],
            "_seenCids": set(seen_cids),
            "_seenTitleNorms": {norm_ar(e["title"]) for e in prim_entries},
        }

    print(f"  Covered terms: {len(term_records)} / 498 (Unresolved targets: {len(unresolved_primary)})")
    if unresolved_primary:
        for u in unresolved_primary:
            print("    [UNRESOLVED]", u)

    # Build 100% verified Name -> Covered termId map (NEVER allows a wrong numeric ID!)
    name_to_tid = {}
    for tid, rec in term_records.items():
        clean_t = strip_diac(rec["term"]).strip()
        name_to_tid[clean_t] = tid
        name_to_tid[norm_ar(clean_t)] = tid

    def resolve_parent_tid(term_name):
        if term_name is None:
            return None
        tid = name_to_tid.get(term_name) or name_to_tid.get(norm_ar(term_name))
        assert tid is not None, f"BUG: Parent term name {term_name!r} did not resolve to any covered termId!"
        return tid

    PREFIX_TO_PARENT_ID = [(strip_al_norm(pref), resolve_parent_tid(pname)) for pref, pname in PREFIX_TO_PARENT_NAME]
    SECONDARY_KW_TO_PARENT_ID = [(norm_ar(kw), resolve_parent_tid(pname)) for kw, pname in SECONDARY_KW_TO_PARENT_NAME]
    STANDALONE_RESOLVED = {
        k: (theme, resolve_parent_tid(pname))
        for k, (theme, pname) in STANDALONE_CORE_USUL.items()
    }

    def find_sub_parent(entry):
        if entry["title"] == "قِران":
            return resolve_parent_tid("الدلالة")
        n = entry["no_al"]
        if n in NON_USUL_SUB_BLOCKLIST or entry["norm"] in NON_USUL_SUB_BLOCKLIST:
            return None
        if n in STANDALONE_RESOLVED:
            if entry["title"] == "مال":
                return None
            return STANDALONE_RESOLVED[n][1]
        if is_non_usul_entry(entry) is not None:
            return None
        if NON_USUL_MODIFIER_RE.search(n):
            return None
        for pref, pid in PREFIX_TO_PARENT_ID:
            if n == pref or n.startswith(pref + " "):
                first = n.split()[0]
                if first in AMBIGUOUS_USUL_HEADS:
                    joined_sample = " ".join(entry["quotes"][:3])
                    if not USUL_POSITIVE_TEXT_RE.search(joined_sample):
                        return None
                return pid
        n_full = entry["norm"]
        for kw, pid in SECONDARY_KW_TO_PARENT_ID:
            if kw in n_full:
                joined_sample = " ".join(entry["quotes"][:3])
                if USUL_POSITIVE_TEXT_RE.search(joined_sample):
                    return pid
        return None

    # Step 3: Attach Usul sub-branches & classify all remaining entries
    print("\nStep 3: Attaching genuine Usul sub-branches and classifying remaining entries...")
    attached_sub_count = 0
    excluded_counts = Counter()
    standalone_found = []

    for e in restored:
        if e["cid"] in assigned_primary_cids:
            continue

        n = e["no_al"]
        is_standalone = False
        if n in STANDALONE_RESOLVED and e["title"] != "مال":
            is_standalone = True
            theme, att_pid = STANDALONE_RESOLVED[n]
            standalone_found.append({
                "cid": e["cid"],
                "title": e["title"],
                "theme": theme,
                "also_attached_to": att_pid,
                "also_attached_term": term_records[att_pid]["term"] if att_pid else None,
                "volume": e["volume"],
                "printed_pages": e["printed_pages"],
                "quotes_count": e["quotes_count"],
                "words": e["words"],
                "trilingual": lookup_trilingual([e["title"]]),
            })

        non_usul = is_non_usul_entry(e)
        if non_usul is not None:
            excluded_counts[non_usul] += 1
            continue

        pid = find_sub_parent(e)
        if pid is not None:
            rec = term_records[pid]
            tn_e = norm_ar(e["title"])
            if e["cid"] not in rec["_seenCids"] and tn_e not in rec["_seenTitleNorms"]:
                rec["_seenCids"].add(e["cid"])
                rec["_seenTitleNorms"].add(tn_e)
                rec["subEntries"].append(e)
                attached_sub_count += 1
        elif not is_standalone:
            joined = " ".join(e["quotes"][:2])
            if re.search(r"مذهب|فرقة|طائفة|فلسف|منطق|كلام|جوهر|عرض", joined):
                excluded_counts["B1"] += 1
            elif re.search(r"نحو|صرف|بلاغة|حرف|عربية|سيبويه|مبتدأ", joined):
                excluded_counts["B2"] += 1
            else:
                excluded_counts["B3"] += 1

    print(f"  Attached Usul sub-branches: {attached_sub_count:,}")
    print(f"  Excluded non-Usul entries : {sum(excluded_counts.values()):,} ({dict(excluded_counts)})")
    print(f"  Standalone Usul candidates: {len(standalone_found):,}")

    # Step 4: Serialize clean lazy-loading bundles in data/terms_ajam/
    print("\nStep 4: Generating balanced lazy-loading bundles in data/terms_ajam/...")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old_f in OUT_DIR.glob("*"):
        if old_f.is_file():
            old_f.unlink()

    def serialize_entry(e):
        obj = {
            "title": e["title"],
            "volume": e["volume"],
            "printedStart": e["printed_start"],
            "printedEnd": e["printed_end"],
            "printedPages": e["printed_pages"],
            "pdfStart": e["pdf_start"],
            "pdfEnd": e["pdf_end"],
            "quotesCount": e["quotes_count"],
            "words": e["words"],
            "quotes": e["quotes"],
        }
        tr = lookup_trilingual([e["title"]])
        if tr:
            obj["trilingual"] = tr
        return obj

    def serialize_term_record(rec):
        prims = [serialize_entry(e) for e in rec["primaryEntries"]]
        subs = [serialize_entry(e) for e in rec["subEntries"]]
        tot_q = sum(x["quotesCount"] for x in prims) + sum(x["quotesCount"] for x in subs)
        tot_w = sum(x["words"] for x in prims) + sum(x["words"] for x in subs)
        out = {
            "termId": rec["termId"],
            "term": rec["term"],
            "category": rec["category"],
            "matchTier": rec["matchTier"],
            "primaryEntries": prims,
            "subEntries": subs,
            "totalQuotes": tot_q,
            "totalWords": tot_w,
        }
        if rec["trilingual"]:
            out["trilingual"] = rec["trilingual"]
        return out

    by_cat = defaultdict(list)
    for tid in sorted(term_records.keys()):
        rec = term_records[tid]
        by_cat[rec["category"]].append((tid, serialize_term_record(rec)))

    CATEGORY_ORDER = [
        "muqaddimat",
        "lughawiyat",
        "ahkam_taklif",
        "adillah_muttafaq",
        "amr_nahy",
        "amm_takhsis",
        "dalalat_naskh",
        "qiyas_jadal",
        "istidlal_ijtihad",
        "appendix_shared",
    ]

    BALANCED_MAX_BYTES = 565_000  # Strictly < 600 KB (614,400 B) including JS wrapper
    chunk_meta_list = []
    manifest_terms = {}
    total_chunk_bytes = 0

    for cat in CATEGORY_ORDER:
        items = by_cat.get(cat, [])
        if not items:
            continue

        item_sizes = [
            (tid, payload, len(json.dumps({str(tid): payload}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")))
            for tid, payload in items
        ]
        cat_total_bytes = sum(x[2] for x in item_sizes)

        if cat_total_bytes + 512 <= BALANCED_MAX_BYTES:
            parts = [items]
        else:
            # Balanced N-way split: find minimum N so every contiguous partition stays <= BALANCED_MAX_BYTES
            import math
            n_parts = max(2, math.ceil((cat_total_bytes + 1024) / (BALANCED_MAX_BYTES - 25_000)))
            while True:
                target_per_part = cat_total_bytes / n_parts
                parts = []
                cur = []
                cur_b = 0
                ok = True
                for idx_i, (tid, payload, sb) in enumerate(item_sizes):
                    remaining_parts = n_parts - len(parts)
                    if cur and (cur_b + sb > BALANCED_MAX_BYTES - 1024 or (remaining_parts > 1 and cur_b >= target_per_part * 0.92)):
                        parts.append(cur)
                        cur = []
                        cur_b = 0
                    cur.append((tid, payload))
                    cur_b += sb
                if cur:
                    parts.append(cur)
                if all(
                    sum(len(json.dumps({str(t): p}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) for t, p in pt) + 512 <= BALANCED_MAX_BYTES
                    for pt in parts
                ):
                    break
                n_parts += 1

        for p_idx, part_items in enumerate(parts, 1):
            fname = f"cat_{cat}.js" if len(parts) == 1 else f"cat_{cat}_part{p_idx}.js"
            chunk_dict = {str(tid): payload for tid, payload in part_items}
            js_content = (
                "/* موسوعة مصطلحات أصول الفقه عند المسلمين (د. رفيق العجم) — حزمة تحميل كسول */\n"
                "window.TERMS_AJAM_DATA = window.TERMS_AJAM_DATA || {};\n"
                "Object.assign(window.TERMS_AJAM_DATA, "
                + json.dumps(chunk_dict, ensure_ascii=False, separators=(",", ":"))
                + ");\n"
            )
            out_path = OUT_DIR / fname
            out_path.write_text(js_content, encoding="utf-8")
            fsize = out_path.stat().st_size
            total_chunk_bytes += fsize

            chunk_meta_list.append({
                "file": fname,
                "category": cat,
                "part": p_idx if len(parts) > 1 else None,
                "termsCount": len(part_items),
                "sizeBytes": fsize,
                "sizeKB": round(fsize / 1024, 1),
                "termIds": [tid for tid, _ in part_items],
            })

            for tid, payload in part_items:
                p0 = payload["primaryEntries"][0]
                manifest_terms[str(tid)] = {
                    "chunk": fname,
                    "category": cat,
                    "matchTier": payload["matchTier"],
                    "primaryTitles": [x["title"] for x in payload["primaryEntries"]],
                    "volume": p0["volume"],
                    "printedPages": p0["printedPages"] if len(payload["primaryEntries"]) == 1 else " ؛ ".join(x["printedPages"] for x in payload["primaryEntries"]),
                    "pdfPages": f"{p0['pdfStart']}–{p0['pdfEnd']}" if p0["pdfStart"] != p0["pdfEnd"] else str(p0["pdfStart"]),
                    "primaryQuotesCount": sum(x["quotesCount"] for x in payload["primaryEntries"]),
                    "primaryWordsCount": sum(x["words"] for x in payload["primaryEntries"]),
                    "subEntriesCount": len(payload["subEntries"]),
                    "subEntryTitles": [x["title"] for x in payload["subEntries"]],
                    "totalQuotes": payload["totalQuotes"],
                    "totalWords": payload["totalWords"],
                    **({"trilingual": payload["trilingual"]} if payload.get("trilingual") else {}),
                }

    # Write sigla.json + sigla.js
    (OUT_DIR / "sigla.json").write_text(json.dumps(sigla_data, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_DIR / "sigla.js").write_text(
        "/* مفتاح رموز مؤلفي وكتب موسوعة مصطلحات أصول الفقه (د. رفيق العجم) */\n"
        "window.TERMS_AJAM_SIGLA = "
        + json.dumps(sigla_data, ensure_ascii=False, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )

    # Aggregate manifest meta
    tier_counts = Counter(v["matchTier"] for v in manifest_terms.values())
    total_prim_entries = sum(len(v["primaryTitles"]) for v in manifest_terms.values())
    total_sub_entries = sum(v["subEntriesCount"] for v in manifest_terms.values())
    total_quotes_all = sum(v["totalQuotes"] for v in manifest_terms.values())
    total_words_all = sum(v["totalWords"] for v in manifest_terms.values())
    trilingual_covered = sum(1 for v in manifest_terms.values() if v.get("trilingual"))

    manifest_obj = {
        "meta": {
            "sourceTitle": "موسوعة مصطلحات أصول الفقه عند المسلمين",
            "author": "د. رفيق العجم",
            "publisher": "مكتبة لبنان ناشرون — بيروت (1998م، مجلدان)",
            "fieldRole": "لمن أراد الاستزادة (حقل إثرائي مستقل خارج الحقول الأربعة)",
            "totalSiteTerms": 498,
            "coveredTerms": len(manifest_terms),
            "uncoveredTerms": 498 - len(manifest_terms),
            "tierACount": tier_counts["A"],
            "tierBCount": tier_counts["B"],
            "tierCSubRecoveredCount": tier_counts["C_sub"],
            "totalPrimaryEntries": total_prim_entries,
            "totalSubEntries": total_sub_entries,
            "totalAttachedEntries": total_prim_entries + total_sub_entries,
            "totalQuotes": total_quotes_all,
            "totalWords": total_words_all,
            "trilingualCoveredTerms": trilingual_covered,
            "siglaAuthorsCount": len(sigla_data["authors"]),
            "siglaBooksCount": len(sigla_data["bookMap"]),
            "chunksCount": len(chunk_meta_list),
            "totalChunksSizeBytes": total_chunk_bytes,
            "totalChunksSizeMB": round(total_chunk_bytes / (1024 * 1024), 2),
        },
        "chunks": chunk_meta_list,
        "terms": manifest_terms,
    }

    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest_obj, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_DIR / "manifest.js").write_text(
        "/* فهرس حزم التحميل الكسول لموسوعة رفيق العجم — لمن أراد الاستزادة */\n"
        "window.TERMS_AJAM_MANIFEST = "
        + json.dumps(manifest_obj, ensure_ascii=False, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )

    # Save rich build diagnostics to scratch for report generation
    build_diag = {
        "restore_stats": restore_stats,
        "manifest_meta": manifest_obj["meta"],
        "chunks": chunk_meta_list,
        "excluded_counts": dict(excluded_counts),
        "standalone_candidates": standalone_found,
        "unresolved_primary": unresolved_primary,
        "pillars_20": [
            {
                "key": pk,
                **{
                    k: v
                    for k, v in max(by_norm.get(pk) or by_noal.get(pk), key=lambda x: x["words"]).items()
                    if k in ("cid", "title", "method", "volume", "printed_start", "printed_end", "printed_pages", "pdf_start", "pdf_end", "quotes_count", "words", "first_author", "last_author")
                },
                "first_preview": max(by_norm.get(pk) or by_noal.get(pk), key=lambda x: x["words"])["quotes"][0][:110],
                "last_preview": max(by_norm.get(pk) or by_noal.get(pk), key=lambda x: x["words"])["quotes"][-1][-95:],
            }
            for pk in PILLARS_20
        ],
        "top_parents_by_subs": sorted(
            [
                {
                    "termId": tid,
                    "term": term_records[tid]["term"],
                    "category": term_records[tid]["category"],
                    "primaryTitles": [x["title"] for x in term_records[tid]["primaryEntries"]],
                    "subCount": len(term_records[tid]["subEntries"]),
                    "subTitles": [x["title"] for x in term_records[tid]["subEntries"]],
                    "totalWords": manifest_terms[str(tid)]["totalWords"],
                    "totalQuotes": manifest_terms[str(tid)]["totalQuotes"],
                }
                for tid in term_records
            ],
            key=lambda x: -x["subCount"],
        ),
        "tier_c_recovered": [
            {
                "termId": tid,
                "term": term_records[tid]["term"],
                "category": term_records[tid]["category"],
                "primaryTitles": [x["title"] for x in term_records[tid]["primaryEntries"]],
                "printedPages": manifest_terms[str(tid)]["printedPages"],
                "words": manifest_terms[str(tid)]["totalWords"],
                "quotes": manifest_terms[str(tid)]["totalQuotes"],
            }
            for tid in sorted(TIER_C_DIRECT_RECOVERIES.keys())
            if tid in term_records
        ],
        "uncovered_terms": [
            {
                "termId": ut["id"],
                "term": ut["term"],
                "category": ut["category"],
                "reason": (
                    "اصطلاح تصنيف/ترجيح حنبلي (editorial)" if ut["id"] in EDITORIAL_IDS
                    else ("مصيدة اشتراك لفظي محظورة" if ut["id"] in FORBIDDEN_HOMOGRAPH_IDS
                          else "غائب عن موسوعة العجم")
                ),
            }
            for ut in usul_terms
            if ut["id"] not in term_records
        ],
    }
    (SCRATCH / "phase2_build_diag.json").write_text(json.dumps(build_diag, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== CHUNK INVENTORY ===")
    for ch in chunk_meta_list:
        flag = " [WARN > 600KB]" if ch["sizeBytes"] > 614_400 else ""
        print(f"  {ch['file']:32s} | {ch['termsCount']:3d} terms | {ch['sizeKB']:6.1f} KB{flag}")
    print(f"  TOTAL: {len(chunk_meta_list)} chunks, {manifest_obj['meta']['totalChunksSizeMB']} MB")
    print(f"  Manifest: {(OUT_DIR / 'manifest.json').stat().st_size / 1024:.1f} KB (JSON), {(OUT_DIR / 'manifest.js').stat().st_size / 1024:.1f} KB (JS)")
    print(f"  Sigla   : {(OUT_DIR / 'sigla.json').stat().st_size / 1024:.1f} KB (JSON), {(OUT_DIR / 'sigla.js').stat().st_size / 1024:.1f} KB (JS)")


if __name__ == "__main__":
    main()
