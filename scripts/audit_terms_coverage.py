#!/usr/bin/env python3
"""
Phase 2 — Step 1: Comprehensive Terms Audit & Coverage Matcher
==============================================================
Compares the current Encyclopedia site glossary (`USUL_TERMS` in `index.html`,
435 terms) against the three extracted Usul al-Fiqh terminology texts in
`sources/terms_texts/`:
  1. الشامل_في_حدود_ومصطلحات_أصول_الفقه.txt  (د. عبد الكريم النملة)
  2. معجم_مصطلحات_أصول_الفقه.txt              (د. قطب مصطفى سانو)
  3. المصطلحات_الأصولية_نشأتها_وتسلسلها_التاريخي_1_2.txt

Outputs (inside `reports/terms_audit/`):
  - `terms_coverage_data.json`
  - `تقرير_إحصاء_واستيعاب_المصطلحات.md`

Does NOT modify `index.html` or any live site files.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
USUL_TERMS_JS = REPO_ROOT / "data" / "usul-terms-data.js"
TEXTS_DIR = REPO_ROOT / "sources" / "terms_texts"
OUT_DIR = REPO_ROOT / "reports" / "terms_audit"

BOOK_FILES = {
    "shamil": TEXTS_DIR / "الشامل_في_حدود_ومصطلحات_أصول_الفقه.txt",
    "mujam": TEXTS_DIR / "معجم_مصطلحات_أصول_الفقه.txt",
    "mustalahat": TEXTS_DIR / "المصطلحات_الأصولية_نشأتها_وتسلسلها_التاريخي_1_2.txt",
}

BOOK_LABELS = {
    "shamil": "الشامل في حدود وتعريفات مصطلحات علم أصول الفقه (النملة)",
    "mujam": "معجم مصطلحات أصول الفقه (قطب سانو)",
    "mustalahat": "المصطلحات الأصولية نشأتها وتسلسلها التاريخي (1–2)",
}

# ---------------------------------------------------------------------------
# Arabic normalization & OCR-tolerant comparison utilities
# ---------------------------------------------------------------------------

DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
NON_ARABIC_SPACE_RE = re.compile(r"[^\u0621-\u064A\s]+")
PAGE_SEP_RE = re.compile(r"^=== صفحة (\d+) ===$", re.M)

OCR_CONFUSION_GROUPS = [
    set("دذ"),
    set("رز"),
    set("سش"),
    set("صض"),
    set("طظ"),
    set("عغ"),
    set("فق"),
    set("جحخ"),
    set("بتثن"),
    set("تةه"),
    set("اأإآىيل"),
    set("ويئؤ"),
    set("كدم"),
]


def _are_ocr_confusable(c1: str, c2: str) -> bool:
    for grp in OCR_CONFUSION_GROUPS:
        if c1 in grp and c2 in grp:
            return True
    return False


def strip_diacritics(text: str) -> str:
    return DIACRITICS_RE.sub("", text)


def norm_ar(text: str) -> str:
    """Strict Arabic normalization: strip diacritics/punctuation, unify alef/ta/ya/hamza carriers."""
    s = unicodedata.normalize("NFC", text)
    s = DIACRITICS_RE.sub("", s)
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ٱ", "ا")
    s = s.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    s = NON_ARABIC_SPACE_RE.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def strip_al_word(w: str) -> str:
    if len(w) >= 4 and w.startswith("ال"):
        return w[2:]
    return w


def norm_al(text: str) -> str:
    """Normalize Arabic and strip definite article 'ال' from every word."""
    s = norm_ar(text)
    if not s:
        return ""
    return " ".join(strip_al_word(w) for w in s.split())


def ocr_weighted_distance(a: str, b: str, max_cost: float = 2.5) -> float:
    """Weighted Levenshtein distance giving low cost (0.35) to common Arabic OCR confusions."""
    if a == b:
        return 0.0
    la, lb = len(a), len(b)
    if abs(la - lb) > int(max_cost) + 1:
        return max_cost + 1.0
    prev = [float(j) for j in range(lb + 1)]
    for i in range(1, la + 1):
        curr = [float(i)] + [0.0] * lb
        ca = a[i - 1]
        row_min = curr[0]
        for j in range(1, lb + 1):
            cb = b[j - 1]
            if ca == cb:
                sub = 0.0
            elif _are_ocr_confusable(ca, cb):
                sub = 0.35
            else:
                sub = 1.0
            v = min(prev[j] + 0.85, curr[j - 1] + 0.85, prev[j - 1] + sub)
            curr[j] = v
            if v < row_min:
                row_min = v
        if row_min > max_cost:
            return max_cost + 1.0
        prev = curr
    return prev[lb]


def fuzzy_term_match(q_norm: str, target_norm: str) -> tuple[bool, float]:
    """Compare two `norm_al`-normalized terms with strict OCR-aware guardrails."""
    if not q_norm or not target_norm:
        return False, 0.0
    if q_norm == target_norm:
        return True, 1.0

    q_ns = q_norm.replace(" ", "")
    t_ns = target_norm.replace(" ", "")
    if q_ns == t_ns and len(q_ns) >= 3:
        return True, 0.99

    max_len = max(len(q_ns), len(t_ns))
    min_len = min(len(q_ns), len(t_ns))
    if min_len < 3:
        return False, 0.0

    if max_len <= 3:
        d = ocr_weighted_distance(q_ns, t_ns, max_cost=0.5)
        return (d <= 0.4), max(0.0, 1.0 - d / max_len)

    if max_len <= 5:
        d = ocr_weighted_distance(q_ns, t_ns, max_cost=0.9)
        return (d <= 0.85), max(0.0, 1.0 - d / max_len)

    if max_len <= 9:
        d = ocr_weighted_distance(q_ns, t_ns, max_cost=1.4)
        return (d <= 1.35 and (1.0 - d / max_len) >= 0.80), max(0.0, 1.0 - d / max_len)

    budget = min(2.4, max_len * 0.18)
    d = ocr_weighted_distance(q_ns, t_ns, max_cost=budget + 0.1)
    sim = 1.0 - d / max_len
    return (d <= budget and sim >= 0.83), max(0.0, sim)


# ---------------------------------------------------------------------------
# Load site glossary (`USUL_TERMS` from `index.html`) & extracted texts
# ---------------------------------------------------------------------------

def load_site_terms() -> list[dict[str, Any]]:
    raw = USUL_TERMS_JS.read_text(encoding="utf-8")
    m = re.search(r"(?:window\.|const\s+)USUL_TERMS\s*=\s*", raw)
    if not m:
        raise RuntimeError(f"Could not locate USUL_TERMS in {USUL_TERMS_JS}")
    terms, _ = json.JSONDecoder().raw_decode(raw, m.end())
    return terms


def load_book_pages(path: Path) -> dict[int, str]:
    raw = path.read_text(encoding="utf-8")
    ms = list(PAGE_SEP_RE.finditer(raw))
    pages: dict[int, str] = {}
    for i, m in enumerate(ms):
        start = m.end()
        end = ms[i + 1].start() if i + 1 < len(ms) else len(raw)
        pages[int(m.group(1))] = raw[start:end].strip()
    return pages


# ---------------------------------------------------------------------------
# Scholarly Usul al-Fiqh Synonyms & Term Equivalences (keys auto-normalized!)
# ---------------------------------------------------------------------------

CONTEXT_QUALIFIER_PATTERNS = [
    r"^في\s+",
    r"^خاتمه\s+",
    r"^القول\s+الثاني",
    r"^العامه\s+والخاصه$",
    r"^ما\s+عنه\s+",
    r"^مسلك\s+العله$",
]

# Raw dictionary: keys are normalized with `norm_ar()` into NORM_USUL_SYNONYMS below!
_RAW_USUL_SYNONYMS: dict[str, tuple[list[str], list[str]]] = {
    "موضوع العلم": (["موضوع علم أصول الفقه", "موضوع أصول الفقه"], []),
    "أصول الفقه": (["علم أصول الفقه"], []),
    "الأصولي": (["الأصوليون"], []),
    "الصحب": (["الصحابي", "الصحابة"], []),
    "الذكر الحكمي": ([], ["الإدراك", "مراتب الإدراك"]),
    "المطرد": (["الاطراد", "المانع", "الطرد"], ["شروط الحد", "الحد"]),
    "المنعكس": (["الانعكاس", "الجامع", "العكس"], ["شروط الحد", "الحد"]),
    "الحد الحقيقي التام": (["الحد التام", "الحد الحقيقي"], ["أقسام الحد"]),
    "الحد الحقيقي الناقص": (["الحد الناقص"], ["أقسام الحد"]),
    "الحد الرسمي التام": (["الرسم التام", "الرسم"], ["أقسام الحد"]),
    "الحد الرسمي الناقص": (["الرسم الناقص"], ["أقسام الحد"]),
    "الحد اللفظي": (["التعريف اللفظي"], ["أقسام الحد"]),
    "المتساويتان": (["المتساويان", "التساوي"], []),
    "المتباينتان": (["المتباينان", "التباين", "الألفاظ المتباينة"], []),
    "الأعم والأخص مطلقا": (["العموم والخصوص المطلق", "العموم والخصوص مطلقا", "الأعم مطلقا"], []),
    "الأعم والأخص من وجه": (["العموم والخصوص من وجه", "العموم من وجه"], []),
    "السهو والغفلة والنسيان": (["السهو", "النسيان", "الغفلة"], []),
    "الدلالة اللفظية الوضعية": (["الدلالة الوضعية", "الدلالة اللفظية"], ["الدلالة"]),
    "المطابقة": (["دلالة المطابقة"], []),
    "التضمن": (["دلالة التضمن"], []),
    "الالتزام": (["دلالة الالتزام"], ["اللزوم", "اللازم"]),
    "الدلالة باللفظ": (["دلالة اللفظ", "دلالات الألفاظ"], ["الدلالة"]),
    "الملازمة": (["اللزوم", "التلازم"], ["اللازم", "دلالة الالتزام"]),
    "التوقيف": (["التوقيف في اللغات", "توقيفية اللغة"], ["اللغة", "الوضع"]),
    "المشكك": (["الاسم الكلي المشكك", "الكلي المشكك", "التشكيك"], []),
    "المتواطئ": (["الاسم الكلي المتواطئ", "الكلي المتواطئ", "التواطؤ", "المتواطي"], []),
    "الكلي": (["الاسم الكلي", "اللفظ الكلي"], []),
    "الجزئي": (["الاسم الجزئي", "اللفظ الجزئي"], []),
    "الجزئي الإضافي": (["الجزئي"], ["الجزئي"]),
    "المترادف": (["الترادف", "الألفاظ المترادفة", "المرادف"], []),
    "التابع": (["التوكيد", "التأكيد"], ["الترادف"]),
    "المؤكد": (["التوكيد", "التأكيد"], ["الترادف"]),
    "العلم": (["اسم العلم"], []),
    "اسم الجنس": (["اسم الجنس الكلي"], []),
    "المشترك": (["اللفظ المشترك", "الاشتراك", "الألفاظ المشتركة"], []),
    "المتباينة": (["الألفاظ المتباينة", "التباين", "المتباين", "المتباينان"], []),
    "الحقيقة العرفية": (["الحقيقة العرفية العامة", "الحقيقة العرفية الخاصة", "العرفية"], ["الحقيقة"]),
    "المجاز اللغوي والعرفي والشرعي": (["المجاز اللغوي", "المجاز الشرعي", "المجاز العرفي"], ["المجاز"]),
    "مجاز الزيادة ومجاز النقص": (["مجاز الزيادة", "مجاز النقصان", "مجاز النقص", "المجاز بالزيادة", "المجاز بالنقص"], ["المجاز"]),
    "الاشتقاق الأصغر": (["اشتقاق الأصغر", "الاشتقاق الصغير"], ["الاشتقاق"]),
    "الاشتقاق الأوسط": (["الاشتقاق الكبير"], ["الاشتقاق"]),
    "الاشتقاق الأكبر": (["الاشتقاق الكبار"], ["الاشتقاق"]),
    "المشتق": (["اسم المشتق", "الاسم المشتق", "الاسم المشتق الكلي"], ["الاشتقاق"]),
    # Particles: map letter names <-> single letter forms used in Sano
    "الواو": (["و"], []),
    "الفاء": (["ف"], []),
    "الباء": (["ب"], []),
    "اللام": (["ل"], []),
    "الحسن والقبح": (["التحسين والتقبيح", "الحسن", "القبح"], []),
    "الخطاب": (["خطاب الشرع", "الخطاب الشرعي"], ["الحكم الشرعي"]),
    "الحرام": (["المحظور", "المحرم", "التحريم"], []),
    "المندوب": (["السنة", "المستحب", "التطوع", "النافلة", "الندب"], []),
    "المباح": (["الحلال", "الطلق", "الجائز", "الإباحة"], []),
    "مقدمة الواجب": ([], ["ما لا يتم الواجب إلا به", "الواجب"]),
    "الواجب المضيق": (["المضيق", "الواجب المعيار"], ["الواجب المؤقت"]),
    "الواجب الموسع": (["الموسع"], ["الواجب المؤقت"]),
    "فرض الكفاية": (["الواجب الكفائي", "الفرض الكفائي", "واجب الكفاية", "الكفائي"], []),
    "فرض العين": (["الواجب العيني", "الفرض العيني", "واجب العين", "العيني"], []),
    "الواجب المخير": (["المخير", "الواجب المبهم"], []),
    "ترك الأولى": (["خلاف الأولى"], ["المكروه"]),
    "خطاب الوضع": (["الحكم الوضعي"], []),
    "البطلان والفساد": (["البطلان", "الفساد", "الباطل", "الفاسد"], []),
    "الصحة": (["الصحيح"], []),
    "المحكوم به": (["المحكوم فيه"], []),
    "المحكوم عليه": (["المكلف"], []),
    "المكره": (["الإكراه"], ["عوارض الأهلية"]),
    "السكران": (["السكر"], ["عوارض الأهلية"]),
    "موانع التكليف": (["عوارض الأهلية", "موانع الأهلية"], ["التكليف", "الأهلية"]),
    "الأعيان المنتفع بها قبل الشرع": (["الإباحة الأصلية", "حكم الأشياء قبل الشرع", "حكم الأفعال قبل ورود الشرع"], ["الإباحة"]),
    "التكليف بالمحال": (["تكليف ما لا يطاق", "تكليف المحال"], ["التكليف"]),
    "الكتاب": (["القرآن", "القرآن الكريم"], []),
    "الكلام النفسي": (["المعنى النفسي"], ["الكلام"]),
    "القراءة المتواترة": (["المتواترة", "القراءات المتواترة"], ["القراءات", "القرآن"]),
    "القراءة الشاذة": (["الشاذة", "القراءات الشاذة", "القراءة غير المتواترة"], ["القراءات", "القرآن"]),
    "الفعل الجبلي": (["الأفعال الجبلية", "الفعل الطبيعي", "الجبلي"], ["السنة الفعلية", "أفعال النبي"]),
    "التقرير": (["الإقرار", "السنة التقريرية"], ["السنة"]),
    "التواتر": (["الخبر المتواتر", "المتواتر", "الحديث المتواتر"], []),
    "التواتر اللفظي": (["المتواتر اللفظي"], ["المتواتر"]),
    "التواتر المعنوي": (["المتواتر المعنوي"], ["المتواتر"]),
    "الآحاد": (["خبر الواحد", "خبر الآحاد", "أخبار الآحاد", "الحديث الآحاد"], []),
    "المستفيض": (["المشهور", "الخبر المشهور", "الحديث المشهور", "الخبر المستفيض"], []),
    "الضعيف": (["الحديث الضعيف", "الخبر الضعيف"], []),
    "التحمل والأداء": (["التحمل", "الأداء", "تحمل الحديث"], []),
    "مجهول العين": (["المجهول"], ["الجهالة"]),
    "المستور": (["مجهول الحال"], ["الجهالة", "المجهول"]),
    "السماع": (["قراءة الشيخ", "السماع من لفظ الشيخ"], ["طرق التحمل"]),
    "العرض": (["القراءة على الشيخ"], ["طرق التحمل"]),
    "الوصية بالكتب": (["الوصية", "الإيصاء"], ["طرق التحمل"]),
    "الرواية بالمعنى": (["نقل الحديث بالمعنى"], ["الرواية"]),
    "التدليس": (["المدلس", "تدليس الإسناد", "تدليس الشيوخ"], []),
    "تدليس المتن": (["المدرج", "الإدراج"], ["التدليس"]),
    "المسند": (["الموصول", "المتصل", "الحديث المسند"], []),
    "مرسل الصحابي": (["المرسل الصحابي"], ["المرسل"]),
    "الأخذ بأقل ما قيل": (["أقل ما قيل"], ["الإجماع"]),
    "صيغة افعل": (["صيغ الأمر", "صيغة الأمر"], ["الأمر"]),
    "صيغة لا تفعل": (["صيغ النهي", "صيغة النهي"], ["النهي"]),
    "الفساد والبطلان عند النهي": (["اقتضاء النهي الفساد"], ["النهي", "الفساد"]),
    "النهي لعينه": (["النهي لذاته"], ["النهي"]),
    "النهي لوصفه": (["النهي عن الشيء لوصفه"], ["النهي"]),
    "النهي لمعنى في غيره": (["النهي لغيره", "النهي لأمر خارج"], ["النهي"]),
    "الأمر بعد الحظر": (["الأمر الوارد بعد الحظر"], ["الأمر"]),
    "الأمر بالشيء نهي عن ضده": (["الأمر بالشيء هل هو نهي عن ضده"], ["الأمر"]),
    "العام": (["اللفظ العام", "العموم"], []),
    "الخاص": (["اللفظ الخاص", "الخصوص"], []),
    "صيغ العموم": (["ألفاظ العموم"], ["العام", "العموم"]),
    "العام المخصوص": (["العام المخصوص منه البعض"], ["العام", "التخصيص"]),
    "العام الذي أريد به الخصوص": (["العام المراد به الخصوص"], ["العام", "التخصيص"]),
    "دلالة الاقتران": (["الاقتران"], []),
    "المخصص المتصل": (["المخصصات المتصلة", "التخصيص المتصل"], ["المخصص", "التخصيص"]),
    "المخصص المنفصل": (["المخصصات المنفصلة", "التخصيص المنفصل"], ["المخصص", "التخصيص"]),
    "الشرط اللغوي": (["الشرط", "التخصيص بالشرط"], ["المخصص المتصل"]),
    "الصفة": (["التخصيص بالصفة"], ["المخصص المتصل"]),
    "الغاية": (["التخصيص بالغاية"], ["المخصص المتصل"]),
    "بدل البعض": (["بدل البعض من الكل", "البدل", "التخصيص بالبدل"], ["المخصص المتصل"]),
    "قضايا الأعيان": (["وقائع الأعيان", "حكايات الأحوال"], ["العام"]),
    "العموم والخصوص من وجه": (["الأعم والأخص من وجه", "العموم من وجه"], []),
    "المنطوق": (["عبارة النص", "دلالة العبارة"], []),
    "المنطوق الصريح": (["المنطوق"], ["المنطوق"]),
    "المنطوق غير الصريح": (["دلالة غير الصريح"], ["المنطوق"]),
    "دلالة الاقتضاء": (["اقتضاء النص", "الاقتضاء"], ["المنطوق غير الصريح"]),
    "دلالة الإشارة": (["إشارة النص", "الإشارة"], ["المنطوق غير الصريح"]),
    "دلالة التنبيه والإيماء": (["دلالة الإيماء", "الإيماء والتنبيه", "التنبيه والإيماء", "دلالة التنبيه"], []),
    "مفهوم الموافقة": (["فحوى الخطاب", "لحن الخطاب", "القياس الجلي"], ["المفهوم"]),
    "فحوى الخطاب": (["مفهوم الموافقة", "المفهوم بالأولى"], ["مفهوم الموافقة"]),
    "لحن الخطاب": (["مفهوم الموافقة", "المفهوم المساوي"], ["مفهوم الموافقة"]),
    "مفهوم المخالفة": (["دليل الخطاب"], ["المفهوم"]),
    "الحصر": (["مفهوم الحصر", "القصر"], []),
    "إنما": (["مفهوم الحصر", "الحصر بإنما"], ["الحصر"]),
    "حمل المطلق على المقيد": (["تقييد المطلق"], ["المطلق", "المقيد"]),
    "النسخ إلى بدل وإلى غير بدل": (["النسخ إلى بدل", "النسخ إلى غير بدل", "النسخ بلا بدل"], ["النسخ"]),
    "نسخ التلاوة دون الحكم": (["نسخ التلاوة وبقاء الحكم", "نسخ اللفظ دون الحكم"], ["النسخ"]),
    "نسخ الحكم دون التلاوة": (["نسخ الحكم وبقاء التلاوة"], ["النسخ"]),
    "نسخ التلاوة والحكم معا": (["نسخ اللفظ والحكم", "نسخ الحكم والتلاوة معا"], ["النسخ"]),
    "القياس في معنى الأصل": (["إلغاء الفارق", "نفي الفارق", "قياس نفي الفارق", "القياس الجلي"], ["القياس"]),
    "القياس القطعي والظني": (["القياس القطعي", "القياس الظني"], ["القياس"]),
    "الإيماء والتنبيه": (["التنبيه والإيماء", "الإيماء", "دلالة الإيماء"], ["مسالك العلة"]),
    "المناسبة": (["الإخالة", "المناسب", "الوصف المناسب"], ["مسالك العلة"]),
    "المناسب المؤثر": (["المؤثر", "الوصف المؤثر"], ["المناسبة"]),
    "المناسب الملائم": (["الملائم", "الوصف الملائم"], ["المناسبة"]),
    "المناسب الغريب": (["الغريب", "الوصف الغريب"], ["المناسبة"]),
    "المناسب المرسل": (["المرسل", "الوصف المرسل", "المصلحة المرسلة"], ["المناسبة"]),
    "المناسب الملغى": (["الملغى", "الوصف الملغى"], ["المناسبة"]),
    "الضروري والحاجي والتحسيني": (["الضروريات", "الحاجيات", "التحسينيات", "الضروري", "الحاجي", "التحسيني"], ["المقاصد", "المصلحة"]),
    "الشبه": (["قياس الشبه"], ["مسالك العلة"]),
    "قوادح العلة": (["الاعتراضات على القياس", "قوادح القياس", "القوادح", "الاعتراضات"], ["القياس"]),
    "منع وجود المدعى علة في الأصل": (["منع وجود الوصف في الأصل", "المنع"], ["قوادح العلة"]),
    "منع وجود الوصف في الفرع": (["منع وجود العلة في الفرع", "المنع"], ["قوادح العلة"]),
    "القدح في المناسبة": (["المطالبة بتصحيح العلة", "عدم المناسبة"], ["قوادح العلة"]),
    "المعارضة في الأصل": (["المعارضة"], ["قوادح العلة"]),
    "المعارضة في الفرع": (["المعارضة"], ["قوادح العلة"]),
    "العلة المنصوصة والعلة المستنبطة": (["العلة المنصوصة", "العلة المستنبطة"], ["العلة"]),
    "المصالح المرسلة": (["المصلحة المرسلة", "الاستصلاح"], []),
    "سد الذرائع": (["الذرائع", "الذريعة", "فتح الذرائع"], []),
    "الفتيا": (["الفتوى", "الإفتاء"], []),
    "المجتهد المطلق": (["المجتهد المستقل", "الاجتهاد المطلق"], ["المجتهد", "الاجتهاد"]),
    "المجتهد في مذهب إمامه": (["مجتهد المذهب", "المجتهد المقيد", "المجتهد المنتسب"], ["المجتهد", "الاجتهاد"]),
    "التصويب والتخطئة": (["المصوبة", "المخطئة", "التصويب", "التخطئة"], ["الاجتهاد"]),
    "الوقف عند التعارض": (["التوقف", "الوقف"], ["التعارض"]),
    "الجمع": (["الجمع والتوفيق"], ["التعارض"]),
    "استصحاب العدم الأصلي": (["البراءة الأصلية", "استصحاب البراءة الأصلية", "العدم الأصلي"], ["الاستصحاب"]),
    "استصحاب حكم الإجماع في محل الخلاف": (["استصحاب حال الإجماع", "استصحاب الإجماع"], ["الاستصحاب"]),
    "تجزؤ الاجتهاد": (["التجزؤ", "تجزئة الاجتهاد", "الاجتهاد الجزئي"], ["الاجتهاد"]),
    "خلو العصر عن مجتهد": (["خلو الزمان عن مجتهد"], ["الاجتهاد"]),
    "التمذهب وتتبع الرخص": (["تتبع الرخص", "التمذهب", "التلفيق"], ["التقليد"]),
    "الترجيح بين المنقولين والمعقولين والمنقول والقياس": (["الترجيح بين الأدلة", "مرجحات القياس", "الترجيح بين الأخبار"], ["الترجيح"]),
    "تحكيم العادة": (["العادة", "العرف", "العادة محكمة"], []),
    "العادة القولية والفعلية": (["العرف القولي", "العرف الفعلي", "العادة"], ["العرف", "التخصيص بالعرف"]),
    "عرف المتكلم": (["العرف", "العرف الخاص"], ["العرف"]),
}

NORM_USUL_SYNONYMS: dict[str, tuple[list[str], list[str]]] = {
    norm_ar(k): v for k, v in _RAW_USUL_SYNONYMS.items()
}


@dataclass
class BookEntry:
    book_id: str
    title: str
    norm_title: str
    norm_al_title: str
    page: int
    tier: str  # "primary" or "sub"
    source_kind: str
    toc_page: int | None = None
    snippet: str = ""


# ---------------------------------------------------------------------------
# Book 1 Indexer: الشامل (النملة) — Body (1..465, 510..833) + TOC (467..504, 857..891)
# ---------------------------------------------------------------------------

SHAMIL_META_SKIP_RE = re.compile(
    r"^(?:بيان\s+(?:التعريف|اصح|اسباب|الفرق|ان\s+|عدم|وجه|شروط|صحه|بطلان|حكم|امثله|اقسام|انواع|نوعي|المراد|انه|انها)|"
    r"اسباب\s+ضعف|ادله\s+|مذهب\s+|المذهب\s+|الراي\s+|الشامل\s+في\s+حدود|"
    r"الدليل\s+|القول\s+الاول|القول\s+الثاني|الامر\s+الاول|الامر\s+الثاني|الشرط\s+الاول|الشرط\s+الثاني|"
    r"الوجه\s+الاول|الوجه\s+الثاني|الاعتراض\s+|الجواب\s+|الفرق\s+بين|"
    r"المساله\s+|خاتمه|مقدمه|المقدمه|تمهيد|فهرس|بيان\s+بعناوين|هل\s+|"
    r"ابن\s+|ابي\s+|ابو\s+|الامام\s+|الاستاذ\s+|القاضي\s+|الشيخ\s+|الشافعي|الغزالي|الامدي|الرازي|"
    r"البزدوي|السبكي|الباجي|الجويني|الحنفيه|الشافعيه|الحنابله|المالكيه|الجمهور|المتكلمين|بعضهم|غيرهم|كل\s+من|ما\s+قاله)"
)

ORDINAL_WORDS = (
    r"الاول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|"
    r"الحادي\s+عشر|الثاني\s+عشر|الثالث\s+عشر|الرابع\s+عشر|الخامس\s+عشر|"
    r"السادس\s+عشر|السابع\s+عشر|الثامن\s+عشر|التاسع\s+عشر|العشرون|"
    r"الحادي\s+والعشرون|الثاني\s+والعشرون|الثالث\s+والعشرون|الرابع\s+والعشرون|الخامس\s+والعشرون|"
    r"اولا|ثانيا|ثالثا|رابعا|خامسا|سادسا|سابعا|ثامنا|تاسعا|عاشرا|"
    r"اولهما|ثانيهما|ثالثهما|اولها|ثانيها|ثالثها|رابعها|خامسها|سادسها|سابعها|ثامنها|تاسعها|عاشرها"
)

SHAMIL_HEADING_PREFIX_RE = re.compile(
    rf"^(?:الباب|الفصل|المبحث|المطلب|القسم|النوع|الفرع|الصنف|الضرب|القادح|تنبيه|{ORDINAL_WORDS})\b"
)


def _clean_shamil_term_phrase(raw_phrase: str) -> list[str]:
    """Extract clean term name(s) from a Shamil TOC or body heading line."""
    s = strip_diacritics(raw_phrase).strip()
    # Cut dot leaders / page numbers / trailing OCR garbage
    s = re.sub(r"\.{2,}.*$", "", s)
    s = re.sub(r"\s+(?:[اأإآلصمتسعقفكري٠-٩0-9/\\\-«»\"'\*#©]+(?:\s+|$)){2,}$", "", s)
    s = re.sub(r"[\.،؛\s]+[٠-٩0-9]+\s*$", "", s)

    # Strip leading structural label up to first colon
    s_no_prefix = re.sub(
        r"^(?:[^\u0621-\u064A]*)(?:الباب|الفصل|المبحث|المطلب|القسم|النوع|الفرع|القادح|تنبيه|"
        r"أولاً|ثانياً|ثالثاً|رابعاً|خامساً|سادساً|سابعاً|ثامناً|تاسعاً|عاشراً|"
        r"اولا|ثانيا|ثالثا|رابعا|خامسا|سادسا|سابعا|ثامنا|تاسعا|عاشرا|"
        r"أولهما|ثانيهما|أولها|ثانيها|ثالثها|رابعها|خامسها|سادسها|سابعها|ثامنها|"
        r"(?:الحادي|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع)\s+عشر|"
        r"الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|العشرون)[^:]*:\s*",
        "",
        s,
    ).strip()

    # Extract explicit guillemet-quoted terms first (e.g., «التعارض» و«الجمع» و«الترجيح»)
    quoted = re.findall(r"«([^»]{2,45})»", s_no_prefix)
    candidates: list[str] = []
    for q in quoted:
        qc = re.sub(r"[^\u0621-\u064A\s]+", " ", strip_diacritics(q)).strip()
        qc = re.sub(r"\s+", " ", qc)
        if 2 <= len(qc) <= 45 and len(qc.split()) <= 6:
            candidates.append(qc)

    # Also clean the phrase itself
    cleaned = s_no_prefix
    cleaned = re.split(
        r"[؛،”“,+\?؟]|(?:\s+(?:تعريفه[ا]?|تعريفها|تعريف\s+به|بالأمثلة|بالامثلة|بالمثال|وبيانه[ا]?|وبيان\s+|"
        r"وما\s+يتعلق|وما\s+ستعلق|وهو\b|وهي\b|من\s+حيث\b|لغةً?|اصطلاحاً?|شرعاً?|كعلم|عند\s+|أمثلته|الصحيح\b|مثال\b))",
        cleaned,
    )[0].strip()
    cleaned = re.sub(r"^(?:في\s+)?(?:حدود\s+وتعريفات|حدود\s+و?تعريف|تعريفات\s+أقسام|تعريفات\s+أنواع|تعريفات|تعريف\s+ب?)\s*", "", cleaned)
    cleaned = re.sub(r"^(?:مصطلحات\s+|مصطلح\s+|أقسام\s+|أنواع\s+)", "", cleaned)
    cleaned = re.sub(r"[«»\"'”“\?\؟\+\,\(\)\[\]©•\*،؛:\.\-\d]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    toks = cleaned.split()
    while toks and len(toks[-1]) <= 1:
        toks.pop()
    cleaned = " ".join(toks)

    if cleaned and 2 <= len(cleaned) <= 50 and len(cleaned.split()) <= 6:
        if not SHAMIL_META_SKIP_RE.match(norm_ar(cleaned)):
            candidates.append(cleaned)

    seen: set[str] = set()
    out: list[str] = []
    for c in candidates:
        nc = norm_ar(c)
        if nc and nc not in seen and len(nc) >= 2 and not SHAMIL_META_SKIP_RE.match(nc):
            seen.add(nc)
            out.append(c)
    return out


def _find_best_body_page_for_phrase(
    phrase_al: str,
    body_pages: dict[int, str],
    body_norm_al: dict[int, str],
    page_range: tuple[int, int],
) -> int | None:
    lo, hi = page_range
    if not phrase_al or len(phrase_al) < 2:
        return None
    best_any_pg: int | None = None
    for pg in range(lo, hi + 1):
        txt_al = body_norm_al.get(pg, "")
        if not txt_al:
            continue
        if phrase_al in txt_al:
            if best_any_pg is None:
                best_any_pg = pg
            for line in body_pages[pg].splitlines():
                la = norm_al(line)
                if phrase_al in la:
                    if (
                        len(la) <= len(phrase_al) + 38
                        or any(k in la for k in ("تعريف", "وهو", "وهي", "اصطلاح", "قسم", "نوع", "مبحث", "مطلب", "قادح"))
                    ):
                        return pg
    return best_any_pg


def index_shamil(pages: dict[int, str]) -> tuple[list[BookEntry], dict[int, str]]:
    """Index Book 1 (الشامل) from Vol 1 & Vol 2 TOCs + body definition & qadih headings."""
    body_ranges = [(1, 465), (510, 833)]
    toc_ranges = [
        (467, 504, (1, 465)),
        (857, 891, (510, 833)),
    ]

    body_norm_al: dict[int, str] = {}
    for lo, hi in body_ranges:
        for pg in range(lo, hi + 1):
            body_norm_al[pg] = norm_al(pages.get(pg, ""))

    entries: list[BookEntry] = []
    seen_keys: dict[tuple[str, int], BookEntry] = {}

    def add_entry(title: str, pg: int, tier: str, source_kind: str, toc_pg: int | None = None, snippet: str = "") -> None:
        na = norm_al(title)
        if not na or len(na) < 2 or len(na.split()) > 6:
            return
        if SHAMIL_META_SKIP_RE.match(norm_ar(title)):
            return
        key = (na, pg)
        if key in seen_keys:
            if tier == "primary" and seen_keys[key].tier != "primary":
                seen_keys[key].tier = "primary"
            return
        ent = BookEntry(
            book_id="shamil",
            title=title,
            norm_title=norm_ar(title),
            norm_al_title=na,
            page=pg,
            tier=tier,
            source_kind=source_kind,
            toc_page=toc_pg,
            snippet=snippet[:160],
        )
        seen_keys[key] = ent
        entries.append(ent)

    # 1. Extract from Vol 1 & Vol 2 TOCs and resolve to body PDF pages
    for toc_lo, toc_hi, body_rng in toc_ranges:
        for toc_pg in range(toc_lo, toc_hi + 1):
            lines = [l.strip() for l in pages.get(toc_pg, "").splitlines() if l.strip()]
            for line in lines:
                if "الشامل" in line and "مصطلحات علم" in line:
                    continue
                if len(line) < 5:
                    continue
                nline = norm_ar(line)
                is_primary_struct = bool(
                    re.search(
                        r"(?:الباب|الفصل|المبحث|المطلب|تعريف\s|القسم|النوع|القادح|(?:الحادي|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع)\s+عشر\s*:)",
                        nline,
                    )
                )
                is_sub_struct = bool(SHAMIL_HEADING_PREFIX_RE.match(nline))
                if not (is_primary_struct or is_sub_struct):
                    continue
                for term_str in _clean_shamil_term_phrase(line):
                    na = norm_al(term_str)
                    body_pg = _find_best_body_page_for_phrase(na, pages, body_norm_al, body_rng)
                    tier = "primary" if is_primary_struct else "sub"
                    add_entry(
                        title=term_str,
                        pg=body_pg if body_pg is not None else toc_pg,
                        tier=tier,
                        source_kind="toc+body" if body_pg is not None else "toc_only",
                        toc_pg=toc_pg,
                        snippet=line,
                    )

    # 2. Direct body heading, قوادح القياس, & explicit named definitions (pages 1..465 and 510..833)
    body_def_re = re.compile(
        r"^(?:[ه٠•\*\+\-#\d\.\s\[\]\(\)\|]+)?(?:"
        r"تعريف\s+[«\"]?([^»\":\n]{2,45})[»\"]?|"
        r"(?:القسم|النوع|الفرع|القادح)\s+[^:؛،\n]{2,22}\s*[:؛،]\s*([^؛،:\n]{2,45})|"
        r"(?:أولاً|ثانياً|ثالثاً|رابعاً|خامساً|سادساً|سابعاً|ثامناً|أولهما|ثانيهما|أولها|ثانيها|ثالثها|"
        r"الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|"
        r"(?:الحادي|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع)\s+عشر)\s*[:؛]\s*(?:تعريف\s+)?([^؛،:\n]{2,45})(?:\s*[؛،]\s*وهو|\s*وهو|\s*[:؛]))"
    )
    named_inline_re = re.compile(r"(?:المعروف\s+باسم|يسمى|تسمى)\s*[:؛]?\s*«([^»]{3,40})»")

    for lo, hi in body_ranges:
        for pg in range(lo, hi + 1):
            for line in pages.get(pg, "").splitlines():
                s = line.strip()
                if not s or ("الشامل" in s and "مصطلحات علم" in s):
                    continue
                sd = strip_diacritics(s)
                m = body_def_re.match(sd)
                if m:
                    cand = next((g for g in m.groups() if g), "")
                    for term_str in _clean_shamil_term_phrase(cand):
                        tier = "primary" if (
                            "تعريف" in sd[:20] or re.search(r"^(?:القسم|النوع|القادح)", sd)
                        ) else "sub"
                        add_entry(term_str, pg, tier=tier, source_kind="body_heading", snippet=s)
                for m2 in named_inline_re.finditer(sd):
                    for term_str in _clean_shamil_term_phrase(m2.group(1)):
                        add_entry(term_str, pg, tier="sub", source_kind="body_named_term", snippet=s)

    return entries, body_norm_al


# ---------------------------------------------------------------------------
# Book 2 Indexer: معجم مصطلحات أصول الفقه (قطب سانو) — Alphabetical p19..478
# ---------------------------------------------------------------------------

SANO_LETTER_RANGES = [
    (19, 98, "اأإآ"), (99, 112, "ب"), (113, 150, "تث"), (151, 153, "ثت"),
    (154, 161, "جحخ"), (162, 189, "حجخ"), (190, 197, "خحج"), (198, 209, "دذ"),
    (210, 212, "ذد"), (213, 223, "رز"), (224, 226, "زر"), (227, 238, "سش"),
    (239, 250, "شس"), (251, 260, "صض"), (261, 266, "ضص"), (267, 269, "طظ"),
    (270, 272, "ظط"), (273, 303, "عغ"), (304, 306, "غع"), (307, 325, "فق"),
    (326, 357, "قف"), (358, 368, "ك"), (369, 376, "ل"), (377, 454, "م"),
    (455, 462, "ن"), (463, 463, "ه"), (464, 477, "و"), (478, 478, "ي"),
]

SANO_PARTICLE_HEADS = {"أ", "ب", "ف", "ل", "و", "إذ", "إذا", "إلى", "أو", "بل", "في", "على", "لو", "لولا", "من", "ثم", "حتى", "لكن"}


def _sano_expected_letters(pg: int) -> str:
    for a, b, ltrs in SANO_LETTER_RANGES:
        if a <= pg <= b:
            return ltrs
    return ""


def _sano_first_letter(head: str) -> str:
    s = strip_diacritics(head).strip()
    s = re.sub(r"^ال", "", s)
    m = re.search(r"[\u0621-\u064A]", s)
    return m.group(0) if m else ""


def _clean_sano_headword(line: str) -> str:
    """Strip OCR-garbled English gloss & punctuation from a Sano headword line."""
    s = re.split(r"[:\[\]]", line)[0]
    s = re.split(r"\s+(?:[A-Za-z0-9©«\|/\\]{2,}|[0-9©\|])", s)[0]
    tokens = s.split()
    clean_tokens: list[str] = []
    for tok in tokens:
        t_clean = re.sub(r"^['\"«»\(\)\-\.,؛،\*•©]+|['\"«»\(\)\-\.,؛،\*•©]+$", "", tok)
        if not t_clean:
            continue
        if re.search(r"[A-Za-z0-9٠-٩]", t_clean):
            break
        bare = strip_diacritics(t_clean)
        if clean_tokens and len(bare) <= 1 and bare not in {"و", "ف", "ب", "ل"}:
            break
        if clean_tokens and re.search(r"(?:ممط|مأكا|صمأ|علانت|لهناك|اقمن|لقمن|موأع|عصأب|ممتب|أقوز|أمعص|بناآ|بأتلان|تعيلا)", bare):
            break
        clean_tokens.append(t_clean)

    while len(clean_tokens) > 1 and len(strip_diacritics(clean_tokens[-1])) <= 1:
        clean_tokens.pop()

    return re.sub(r"\s+", " ", " ".join(clean_tokens)).strip()


def index_mujam(pages: dict[int, str]) -> tuple[list[BookEntry], dict[int, str]]:
    """Index Book 2 (معجم مصطلحات أصول الفقه لقطب سانو), pages 19..478."""
    body_norm_al: dict[int, str] = {}
    for pg in range(19, 479):
        body_norm_al[pg] = norm_al(pages.get(pg, ""))

    entries: list[BookEntry] = []
    seen_keys: set[tuple[str, int]] = set()

    def add_entry(head: str, pg: int, tier: str, source_kind: str, snippet: str, allow_single: bool = False) -> None:
        na = norm_al(head)
        min_len = 1 if allow_single else 2
        if not na or len(na) < min_len or len(na.split()) > 6:
            return
        key = (na, pg)
        if key in seen_keys:
            return
        seen_keys.add(key)
        entries.append(
            BookEntry(
                book_id="mujam",
                title=head,
                norm_title=norm_ar(head),
                norm_al_title=na,
                page=pg,
                tier=tier,
                source_kind=source_kind,
                snippet=snippet[:160],
            )
        )

    SKIP_START_RE = re.compile(
        r"^(?:مثاله|مثال|انظر|راجع|قال|وهو|وهي|اي|ومن|ولذلك|فان|لان|كما|اما|حيث|وذلك|بمعني|مثل|ينقسم|وتنقسم|سمي|وسمي|اذا\s+كان|فالشارع|وقد|ولكن|غير|بانه|بها|فيه|فيها|علي\s+ان|الي\s+ان|من\s+ان|في\s+ان|عن\s+ان|لا\s+ي|لم\s+|لن\s+|ما\s+هو|هو\s+|هي\s+)\b"
    )
    COLON_GLOSS_RE = re.compile(
        r":\s*(?:الهمزه\s+|حرف\s+من|خرف\s+من|اداه|اسم\s+|لفظ\s+|مصدر|ضد\s+|خلاف\s+|صيروره|فعيله|من\s+|جمع\s+|ما\s+|هو\s+|هي\s+|اللعب|العاهه|المده|الوقوف|الرجوع|التقدير)"
    )
    PARTICLE_DEF_RE = re.compile(r"(?:حرف\s+من\s+(?:حروف|خروف|احرف|اخرف)|احرف\s+الجواب|ظرف\s+زمان|ظرف\s+مكان|اداه\s+من\s+ادوات)")

    for pg in range(19, 479):
        allowed = _sano_expected_letters(pg)
        lines = pages.get(pg, "").splitlines()
        for i, raw_line in enumerate(lines):
            if i == 0 and re.search(r"حرف\s+", raw_line):
                continue
            line = raw_line.strip()
            if not line:
                continue

            # Sub-entry bullets inside a parent entry
            m_sub = re.match(
                r"^[©«•\*٠ه]\s+([^؛،:\.\n]{2,45})[؛،:]\s*(?:هو|هي|وهو|وهي|ويراد|المراد|ما\s+|الذي|التي|أن|كون)",
                strip_diacritics(line),
            )
            if m_sub:
                sub_head = _clean_sano_headword(m_sub.group(1))
                if sub_head and 1 <= len(sub_head.split()) <= 5 and not SKIP_START_RE.match(norm_ar(sub_head)):
                    add_entry(sub_head, pg, tier="sub", source_kind="sub_bullet", snippet=line)
                continue

            if re.match(r"^[©«•\*٠\.\-\d\(\[]", line):
                continue
            if re.match(r"^ه\s+", strip_diacritics(line)):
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
            has_colon_gloss = bool(COLON_GLOSS_RE.search(norm_ar(line.split(":", 1)[0]) + ":" + norm_ar(line.split(":", 1)[1]))) if ":" in line else False
            nxt_is_particle_def = bool(PARTICLE_DEF_RE.search(norm_ar(nxt)))
            nxt_is_def = bool(re.match(r"^[©«•\*٠\.]|^ه\s+|^\(ر:|^\(راجع|^(?:هو|هي|حكم|أن|ما\s+)", nxt)) or nxt_is_particle_def
            same_is_particle_def = bool(PARTICLE_DEF_RE.search(norm_ar(line)))

            if not (prev_blank or has_eng_gloss or has_colon_gloss or nxt_is_def or same_is_particle_def):
                continue

            head = _clean_sano_headword(line)
            if not head:
                continue
            nh = norm_ar(head)
            fl = _sano_first_letter(head)
            if not fl or fl not in allowed:
                continue

            # Explicit particle entry (e.g., "ف: حرف من حروف المعاني", "إذ", "إلى", "على", "في", "بل", "لو", "لولا", "من", "ثم", "حتى", "الواو", "الباء")
            if same_is_particle_def or nxt_is_particle_def:
                if len(head.split()) <= 2:
                    add_entry(head, pg, tier="primary", source_kind="dict_particle", snippet=line, allow_single=True)
                    continue

            if SKIP_START_RE.match(nh):
                continue
            words = head.split()
            if not (1 <= len(words) <= 6):
                continue
            if has_eng_gloss or has_colon_gloss or (prev_blank and nxt_is_def):
                add_entry(head, pg, tier="primary", source_kind="dict_entry", snippet=line)

    return entries, body_norm_al


# ---------------------------------------------------------------------------
# Book 3 Indexer: المصطلحات الأصولية نشأتها وتسلسلها التاريخي (1–2)
# ---------------------------------------------------------------------------

BOOK3_CHAPTERS = [
    ("التمهيد", [14], 15, 37),
    ("الحكم الشرعي", [38], 39, 59),
    ("الحكم التكليفي", [60, 61], 62, 269),
    ("الحكم الوضعي", [270], 271, 385),
    ("التكليف", [386], 387, 423),
    ("القرآن الكريم", [424], 425, 475),
    ("السنة النبوية", [476], 477, 604),
    ("الإجماع", [615], 616, 662),
    ("القياس", [663, 664], 665, 852),
    ("الأدلة المختلف فيها", [853], 854, 908),
    ("دلالات الألفاظ", [909, 910], 911, 1090),
    ("الاجتهاد والتقليد والتعارض", [1091], 1092, 1141),
]

# Detect OCR dot-leader tokens in Book 3 TOC (e.g., لمميسسس, ميتي, لبمس, سسا, ااا, لتتتت, مهسي, لمسشسسسس, صصص)
BOOK3_DOT_LEADER_TOKEN_RE = re.compile(
    r"(?:^ا{2,}$|^ص{2,}$|^س{2,}$|^ل{2,}$|سس|شس|تتت|ميتي|لممي|لمست|سمللا|المسس|لبمس|مهسي|ممتيه|لتسس|قلع|لاع|لاا|الال|غلا|اقلع|لالع|الالا|يتيس|يشيع|ليمي|الغل|آله|افم|افق|الفع|القغ|آلا|قلا)"
)


def _clean_book3_mabhath_title(raw: str) -> list[str]:
    """Extract clean term title(s) from a Book 3 المبحث line, stripping OCR dot-leader noise."""
    s = strip_diacritics(raw).strip()
    s = re.sub(r"[\.،؛]+.*$", "", s)
    s = re.sub(r"^(?:مصطلح\s+)", "", s).strip()

    # Cut at first OCR dot-leader or numeric token (for TOC lines)
    toks = s.split()
    clean_toks: list[str] = []
    for tok in toks:
        bare = re.sub(r"[«»\"'\(\)\[\]\.:،؛\-\*\#©]+", "", tok)
        if not bare:
            continue
        if re.search(r"[0-9٠-٩A-Za-z/\\]", bare):
            break
        if BOOK3_DOT_LEADER_TOKEN_RE.search(bare):
            break
        # Stop at isolated single-letter leader fragments once we have at least 1 word
        if clean_toks and len(bare) == 1 and bare not in {"و"}:
            break
        # Stop at classic 2-letter OCR leader endings like "ات", "ال", "ص", "د", "ب", "م", "اي", "لت", "يا" after a term
        if clean_toks and bare in {"ات", "ال", "اي", "لت", "يا", "مس", "سا", "تا", "لا", "با", "اف", "فم", "اق", "قح", "را", "مح", "حلا", "لها", "الي", "بيت"}:
            break
        clean_toks.append(tok)

    s = " ".join(clean_toks).strip()
    s = re.sub(r"^[«»\"'\(\)\[\]\s]+|[«»\"'\(\)\[\]\s\.:،؛]+$", "", s)
    if not s:
        return []

    parts: list[str] = []
    m_q = re.match(r"^([^«\(]+?)\s*[«\(]([^»\)]+)[»\)]", s)
    if m_q:
        for g in (m_q.group(1), m_q.group(2)):
            gc = re.sub(r"[^\u0621-\u064A\s]+", " ", g).strip()
            gc = re.sub(r"\s+", " ", gc)
            if 2 <= len(gc) <= 45:
                parts.append(gc)
    elif " أو " in s:
        for g in s.split(" أو "):
            gc = re.sub(r"[^\u0621-\u064A\s]+", " ", g).strip()
            gc = re.sub(r"\s+", " ", gc)
            if 2 <= len(gc) <= 45:
                parts.append(gc)
    else:
        gc = re.sub(r"[^\u0621-\u064A\s]+", " ", s).strip()
        gc = re.sub(r"\s+", " ", gc)
        if 2 <= len(gc) <= 50:
            parts.append(gc)
    return parts


def index_mustalahat(pages: dict[int, str]) -> tuple[list[BookEntry], dict[int, str]]:
    """Index Book 3 (المصطلحات الأصولية) cleanly from chapter openers + cleaned TOCs + body page resolution."""
    body_norm_al: dict[int, str] = {}
    for pg in list(range(1, 605)) + list(range(610, 1142)):
        body_norm_al[pg] = norm_al(pages.get(pg, ""))

    entries: list[BookEntry] = []
    seen_al: set[str] = set()

    # 1. Extract from the 12 clean chapter openers and resolve to exact body PDF page
    for ch_name, opener_pages, body_start, body_end in BOOK3_CHAPTERS:
        raw_items: list[tuple[int, str]] = []
        for opg in opener_pages:
            for line in pages.get(opg, "").splitlines():
                s = line.strip()
                m = re.match(r"^المبحث\s+[^:]+:\s*(.*)$", strip_diacritics(s))
                if m and m.group(1).strip():
                    raw_items.append((opg, m.group(1).strip()))

        search_cursor = body_start
        for opg, rhs in raw_items:
            titles = _clean_book3_mabhath_title(rhs)
            if not titles:
                continue
            primary_al = norm_al(titles[0])
            found_pg: int | None = None
            for scan_lo, scan_hi in [(search_cursor, body_end), (body_start, body_end)]:
                for pg in range(scan_lo, scan_hi + 1):
                    lines_pg = [l.strip() for l in pages.get(pg, "").splitlines() if l.strip()]
                    top_al = norm_al(" ".join(lines_pg[:6]))
                    if primary_al in top_al or any(fuzzy_term_match(primary_al, norm_al(l))[0] for l in lines_pg[:6]):
                        found_pg = pg
                        break
                if found_pg is not None:
                    break
            if found_pg is None:
                found_pg = _find_best_body_page_for_phrase(primary_al, pages, body_norm_al, (body_start, body_end)) or opg
            else:
                search_cursor = max(search_cursor, found_pg)

            for idx_t, t_str in enumerate(titles):
                na = norm_al(t_str)
                if not na or na in seen_al:
                    continue
                seen_al.add(na)
                entries.append(
                    BookEntry(
                        book_id="mustalahat",
                        title=t_str,
                        norm_title=norm_ar(t_str),
                        norm_al_title=na,
                        page=found_pg,
                        tier="primary",
                        source_kind="chapter_opener+body" if idx_t == 0 else "chapter_opener_alias",
                        toc_page=opg,
                        snippet=f"[{ch_name}] {rhs[:120]}",
                    )
                )

    # 2. Supplement from cleaned Vol 1 & Vol 2 TOCs (only for entries missing from openers like p60 col-split)
    for toc_pg in list(range(605, 610)) + list(range(1163, 1167)):
        vol_rng = (15, 604) if toc_pg < 610 else (615, 1141)
        for line in pages.get(toc_pg, "").splitlines():
            s = line.strip()
            m = re.match(r"^المبحث\s+[^:]+:\s*(.+)$", strip_diacritics(s))
            if not m:
                continue
            for t_str in _clean_book3_mabhath_title(m.group(1).strip()):
                na = norm_al(t_str)
                if not na or len(na) < 3 or na in seen_al:
                    continue
                if any(fuzzy_term_match(na, e.norm_al_title)[0] for e in entries):
                    continue
                found_pg = None
                for pg in range(vol_rng[0], vol_rng[1] + 1):
                    lines_pg = [l.strip() for l in pages.get(pg, "").splitlines() if l.strip()]
                    top_al = norm_al(" ".join(lines_pg[:5]))
                    if na in top_al:
                        found_pg = pg
                        break
                if found_pg is None:
                    found_pg = _find_best_body_page_for_phrase(na, pages, body_norm_al, vol_rng)
                if found_pg is None:
                    continue  # Skip OCR-garbled TOC lines that don't resolve to real body pages
                seen_al.add(na)
                entries.append(
                    BookEntry(
                        book_id="mustalahat",
                        title=t_str,
                        norm_title=norm_ar(t_str),
                        norm_al_title=na,
                        page=found_pg,
                        tier="primary",
                        source_kind="toc+body",
                        toc_page=toc_pg,
                        snippet=s[:120],
                    )
                )

    return entries, body_norm_al


# ---------------------------------------------------------------------------
# Query Decomposition & Book Matching
# ---------------------------------------------------------------------------

def build_term_queries(term_obj: dict[str, Any]) -> dict[str, Any]:
    raw = term_obj["term"].strip()
    cat = term_obj["category"]
    is_editorial = (cat == "editorial")

    primary_raw: list[str] = []
    variant_raw: list[str] = []

    m_paren = re.match(r"^(.+?)\s*\(([^)]+)\)\s*$", raw)
    if m_paren:
        main_part = m_paren.group(1).strip()
        paren_part = m_paren.group(2).strip()
        primary_raw.append(main_part)
        norm_p = norm_ar(paren_part)
        is_qual = any(re.match(pat, norm_p) for pat in CONTEXT_QUALIFIER_PATTERNS)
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

    expanded_primary: list[str] = []
    for p in primary_raw:
        if "/" in p:
            for part in p.split("/"):
                if part.strip():
                    expanded_primary.append(part.strip())
        else:
            expanded_primary.append(p)
    primary_raw = expanded_primary

    if not is_editorial:
        for p in list(primary_raw):
            np = norm_ar(p)
            if np in NORM_USUL_SYNONYMS:
                ex_syns, var_syns = NORM_USUL_SYNONYMS[np]
                primary_raw.extend(ex_syns)
                variant_raw.extend(var_syns)

        main_norm = norm_ar(primary_raw[0])
        if " و" in main_norm and len(main_norm.split()) <= 5 and main_norm not in NORM_USUL_SYNONYMS:
            parts = [pt.strip() for pt in re.split(r"\s+و", main_norm) if len(pt.strip()) >= 3]
            if len(parts) >= 2:
                variant_raw.extend(parts)

    def dedup(lst: list[str]) -> list[tuple[str, str]]:
        seen: set[str] = set()
        out: list[tuple[str, str]] = []
        for x in lst:
            na = norm_al(x)
            if na and na not in seen:
                seen.add(na)
                out.append((x, na))
        return out

    prim = dedup(primary_raw)
    prim_set = {na for _, na in prim}
    vars_clean = [(x, na) for x, na in dedup(variant_raw) if na not in prim_set]

    return {
        "primary": prim,
        "variants": vars_clean,
        "is_editorial": is_editorial,
    }


def match_term_in_book(
    term_obj: dict[str, Any],
    queries: dict[str, Any],
    book_id: str,
    entries: list[BookEntry],
    body_norm_al: dict[int, str],
) -> dict[str, Any]:
    term_id = term_obj["id"]
    is_editorial = queries["is_editorial"]

    if is_editorial:
        editorial_strict_phrases = [
            norm_al(x) for x, _ in queries["primary"]
            if len(norm_al(x).split()) >= 2
        ]
        ctx_pages: list[int] = []
        for ep in editorial_strict_phrases:
            if len(ep) < 6:
                continue
            for pg, txt_al in body_norm_al.items():
                if ep in txt_al:
                    ctx_pages.append(pg)
                    if len(ctx_pages) >= 5:
                        break
            if ctx_pages:
                break
        if ctx_pages:
            return {
                "status": "contextual_mention",
                "matched_entries": [],
                "pages": sorted(set(ctx_pages))[:8],
                "note": "ورود سياقي لعبارة اصطلاحية مذهبية دون مدخل مستقل",
            }
        return {
            "status": "missing",
            "matched_entries": [],
            "pages": [],
            "note": "اصطلاح خاص بالتصنيف والترجيح الحنبلي في مختصر التحرير وشروحه",
        }

    is_particle = (term_obj["category"] == "lughawiyat" and 95 <= term_id <= 111)
    exact_matches: list[tuple[float, BookEntry]] = []
    sub_matches: list[tuple[float, BookEntry]] = []

    for ent in entries:
        ea = ent.norm_al_title
        if not ea:
            continue

        matched_prim = False
        for _, qa in queries["primary"]:
            if is_particle:
                if ea == qa or ea == f"حرف {qa}" or ea == f"معاني {qa}":
                    if ent.tier == "primary":
                        exact_matches.append((1.0, ent))
                    else:
                        sub_matches.append((1.0, ent))
                    matched_prim = True
                    break
                continue

            ok, sc = fuzzy_term_match(qa, ea)
            if ok:
                if ent.tier == "primary":
                    exact_matches.append((sc, ent))
                else:
                    sub_matches.append((sc, ent))
                matched_prim = True
                break

            if len(qa) >= 4:
                for pref in ("لفظ ", "اسم ", "حديث ", "خبر ", "حكم ", "دلاله ", "مفهوم ", "قياس "):
                    if ea == pref + qa or qa == pref + ea:
                        if ent.tier == "primary":
                            exact_matches.append((0.95, ent))
                        else:
                            sub_matches.append((0.95, ent))
                        matched_prim = True
                        break
                if matched_prim:
                    break

        if matched_prim or is_particle:
            continue

        for _, va in queries["variants"]:
            ok, sc = fuzzy_term_match(va, ea)
            if ok:
                sub_matches.append((sc * 0.9, ent))
                break

        for _, qa in queries["primary"]:
            if len(qa.split()) >= 2 and len(qa) >= 8:
                if qa in ea and len(ea) <= len(qa) + 22:
                    sub_matches.append((0.88, ent))
                    break

    def pack_entries(lst: list[tuple[float, BookEntry]]) -> list[dict[str, Any]]:
        lst.sort(key=lambda x: (-x[0], x[1].page))
        seen_p: set[tuple[str, int]] = set()
        out: list[dict[str, Any]] = []
        for sc, e in lst:
            k = (e.norm_al_title, e.page)
            if k in seen_p:
                continue
            seen_p.add(k)
            out.append({
                "title": e.title,
                "page": e.page,
                "tier": e.tier,
                "source_kind": e.source_kind,
                "score": round(sc, 3),
            })
            if len(out) >= 5:
                break
        return out

    if exact_matches:
        packed = pack_entries(exact_matches)
        return {
            "status": "exact_entry",
            "matched_entries": packed,
            "pages": sorted({m["page"] for m in packed}),
            "note": "",
        }

    if sub_matches:
        packed = pack_entries(sub_matches)
        return {
            "status": "variant_or_subentry",
            "matched_entries": packed,
            "pages": sorted({m["page"] for m in packed}),
            "note": "",
        }

    # Contextual mention check
    ctx_pages: list[int] = []
    raw_main_al = queries["primary"][0][1]
    search_queries = [qa for _, qa in queries["primary"]] + [va for _, va in queries["variants"]]
    if is_particle:
        particle_patterns = [
            re.compile(rf"(?:حرف|معني|معاني|لفظ)\s+{re.escape(raw_main_al)}\b")
        ]
        for pg, txt_al in body_norm_al.items():
            if any(pat.search(txt_al) for pat in particle_patterns):
                ctx_pages.append(pg)
                if len(ctx_pages) >= 8:
                    break
    else:
        compiled = [
            re.compile(rf"(?:^|\s){re.escape(sq)}(?:\s|$)")
            for sq in search_queries
            if len(sq) >= 3
        ]
        for pg, txt_al in body_norm_al.items():
            if any(pat.search(txt_al) for pat in compiled):
                ctx_pages.append(pg)
                if len(ctx_pages) >= 10:
                    break

    if ctx_pages:
        return {
            "status": "contextual_mention",
            "matched_entries": [],
            "pages": sorted(set(ctx_pages))[:8],
            "note": "ورد المصطلح في ثنايا الشرح دون مدخل مستقل مرصود",
        }

    return {
        "status": "missing",
        "matched_entries": [],
        "pages": [],
        "note": "",
    }


# ---------------------------------------------------------------------------
# Extra Independent Entries in the 3 Books Not in Site Glossary
# ---------------------------------------------------------------------------

EXTRA_NOISE_RE = re.compile(
    r"^(?:معني|نشاه|اهميه|خصائص|ضوابط|المراحل|بيان|اسباب|شروط|ادله|اقسام|انواع|فوائد|الفرق|مقدمه|تمهيد|خاتمه|"
    r"هل\s+|ما\s+|لا\s+ي|ان\s+|في\s+|من\s+|الي\s+|علي\s+|عن\s+|هو\s+|هي\s+|التعريف|تعريف|مصطلح|مصطلحات|"
    r"الحكم\s+ب|القول\s+ب|المذهب\s+|القسم\s+|النوع\s+|الفرع\s+|الشرط\s+|الدليل\s+|الوجه\s+|المساله\s+|"
    r"حرف\s+|باب\s+|فصل\s+|مبحث\s+|مطلب\s+|طرق\s+التاليف|ماده\s+علم|استمداد|المبحث|المطلب|الفصل)"
)


def is_clean_extra_headword(entry: BookEntry) -> bool:
    if entry.tier != "primary":
        return False
    na = entry.norm_al_title
    nr = entry.norm_title
    words = na.split()
    if not (1 <= len(words) <= 5):
        return False
    if len(na) < 3 or len(na) > 38:
        return False
    if EXTRA_NOISE_RE.match(nr) or EXTRA_NOISE_RE.match(na):
        return False
    if re.search(r"[A-Za-z0-9٠-٩©\|/\\\[\]\*\#،؛:\.\(\)«»\"”“؟\?,+!]", entry.title):
        return False
    if BOOK3_DOT_LEADER_TOKEN_RE.search(nr):
        return False
    if any(len(w) == 1 and w not in {"و"} for w in words):
        return False
    if any(bad in nr for bad in (
        "بالامثله", "بالمثال", "اصطلاحا", "لغه", "التاليف", "الفصل", "المبحث", "المطلب", "الباب",
        "موضوعات", "المراجع", "من حيث", "وهو", "وهي", "المصطلحات", "برائتص", "لقممت", "انام ليت",
        "ملحوظ", "ومنه الحديث", "الذي قال", "المكروه كراهه"
    )):
        if nr != "المكروه كراهه تحريميه" and nr != "المكروه كراهه تنزيهيه" and nr != "المكروه كراهه ارشاد":
            return False
    if entry.book_id == "mustalahat" and entry.page <= 37:
        return False
    return True


def collect_extra_terms(
    all_entries_by_book: dict[str, list[BookEntry]],
    matched_entry_keys_by_book: dict[str, set[tuple[str, int]]],
    all_site_norm_als: set[str],
) -> list[dict[str, Any]]:
    per_book_unique: dict[str, dict[str, BookEntry]] = {b: {} for b in BOOK_FILES}

    for bid, ents in all_entries_by_book.items():
        matched_set = matched_entry_keys_by_book[bid]
        for e in ents:
            if not is_clean_extra_headword(e):
                continue
            if (e.norm_al_title, e.page) in matched_set:
                continue
            if e.norm_al_title in all_site_norm_als:
                continue
            if any(
                fuzzy_term_match(e.norm_al_title, sa)[0]
                for sa in all_site_norm_als
                if abs(len(sa) - len(e.norm_al_title)) <= 2
            ):
                continue
            if e.norm_al_title not in per_book_unique[bid]:
                per_book_unique[bid][e.norm_al_title] = e

    clusters: list[dict[str, Any]] = []
    key_to_cluster: dict[str, int] = {}

    for bid in ("mustalahat", "shamil", "mujam"):
        for na, ent in per_book_unique[bid].items():
            cid = key_to_cluster.get(na)
            if cid is None:
                for existing_key, existing_cid in key_to_cluster.items():
                    if abs(len(existing_key) - len(na)) <= 2:
                        ok, sc = fuzzy_term_match(na, existing_key)
                        if ok and sc >= 0.88:
                            cid = existing_cid
                            break
            if cid is None:
                cid = len(clusters)
                clusters.append({
                    "canonical_term": ent.title,
                    "norm_al": na,
                    "books": {},
                })
                key_to_cluster[na] = cid
            if bid not in clusters[cid]["books"]:
                clusters[cid]["books"][bid] = {
                    "title": ent.title,
                    "page": ent.page,
                }
                if bid == "mustalahat":
                    clusters[cid]["canonical_term"] = ent.title

    for c in clusters:
        c["books_count"] = len(c["books"])

    clusters.sort(key=lambda x: (-x["books_count"], x["norm_al"]))
    return clusters


# ---------------------------------------------------------------------------
# Generate Comprehensive Arabic Markdown Report
# ---------------------------------------------------------------------------

def pct(num: int, den: int) -> str:
    return "0.0%" if den == 0 else f"{(num / den) * 100:.1f}%"


def generate_markdown_report(data: dict[str, Any]) -> str:
    s = data["summary"]
    total = s["total_site_terms"]
    lines: list[str] = []

    lines.append("# تقرير إحصاء ومطابقة واستيعاب المصطلحات الأصولية (المرحلة الثانية — الخطوة 1)")
    lines.append("")
    lines.append(f"- **تاريخ التوليد:** `{data['generated_at']}`")
    lines.append(f"- **مصدر مصطلحات الموقع الحالي:** `USUL_TERMS` في `index.html` (**{total}** مصطلحاً موزعاً على **{len(data['by_category'])}** أبواب)")
    lines.append("- **المصادر الثلاثة المفحوصة (`sources/terms_texts/`):**")
    lines.append("  1. **الشامل في حدود وتعريفات مصطلحات علم أصول الفقه** — د. عبد الكريم النملة (894 صفحة).")
    lines.append("  2. **معجم مصطلحات أصول الفقه** — د. قطب مصطفى سانو (482 صفحة).")
    lines.append("  3. **المصطلحات الأصولية نشأتها وتسلسلها التاريخي (1–2)** (1,167 صفحة).")
    lines.append("")
    lines.append("> **ملاحظة منهجية:** يفرّق هذا الإحصاء بين **الاستيعاب كمدخل تعريفي** (مطابقة تامة كمدخل مستقل `exact_entry` أو مطابقة فرعية/مرادفة `variant_or_subentry`) وبين **الورود السياقي فقط** (`contextual_mention`) أو **عدم الرصد** (`missing`). وأرقام الصفحات المذكورة مطابقة لفواصل `=== صفحة [X] ===` في النصوص المفرغة.")
    lines.append("")

    # --- Section 1 ---
    lines.append("## أولاً: الملخص الإحصائي العام")
    lines.append("")
    lines.append(f"- **إجمالي مصطلحات الموقع الحالية:** **{total}** مصطلحاً.")
    lines.append(f"- **إجمالي ما استوعبته الكتب الثلاثة مجتمعةً كمدخل (تام أو فرعي/مرادف في كتاب واحد على الأقل):** **{s['covered_as_entry_any']}** مصطلحاً (**{pct(s['covered_as_entry_any'], total)}**).")
    lines.append(f"- **إجمالي ما له مدخل تام مستقل (`exact_entry`) في كتاب واحد على الأقل:** **{s['exact_in_any_book']}** مصطلحاً (**{pct(s['exact_in_any_book'], total)}**).")
    lines.append(f"- **إجمالي ما ورد في كتاب واحد على الأقل (بما يشمل الورود السياقي):** **{s['covered_including_contextual_any']}** مصطلحاً (**{pct(s['covered_including_contextual_any'], total)}**).")
    lines.append("")
    lines.append("### توزيع التغطية المشتركة بين الكتب الثلاثة (كمدخل تام أو فرعي/مرادف)")
    lines.append("")
    lines.append("| مستوى التغطية كمدخل | عدد المصطلحات | النسبة من إجمالي الموقع |")
    lines.append("|---|---:|---:|")
    lines.append(f"| تغطية كلية في **الكتب الثلاثة معاً (3 كتب)** | **{s['entry_in_3_books']}** | {pct(s['entry_in_3_books'], total)} |")
    lines.append(f"| تغطية في **كتابين فقط (2 كتاب)** | **{s['entry_in_2_books']}** | {pct(s['entry_in_2_books'], total)} |")
    lines.append(f"| تغطية في **كتاب واحد فقط (1 كتاب)** | **{s['entry_in_1_book']}** | {pct(s['entry_in_1_book'], total)} |")
    lines.append(f"| **لم يرد كمدخل** في أيٍّ من الكتب الثلاثة (ورود سياقي فقط) | **{s['contextual_only_all_books']}** | {pct(s['contextual_only_all_books'], total)} |")
    lines.append(f"| **غير مرصود إطلاقاً** في الكتب الثلاثة | **{s['missing_all_books']}** | {pct(s['missing_all_books'], total)} |")
    lines.append(f"| **الإجمالي** | **{total}** | **100.0%** |")
    lines.append("")
    lines.append("### توزيع التغطية المشتركة بالمدخل التام المستقل فقط (`exact_entry`)")
    lines.append("")
    lines.append(f"- مدخل تام مستقل في **3 كتب معاً:** **{s['exact_in_3_books']}** ({pct(s['exact_in_3_books'], total)})")
    lines.append(f"- مدخل تام مستقل في **كتابين:** **{s['exact_in_2_books']}** ({pct(s['exact_in_2_books'], total)})")
    lines.append(f"- مدخل تام مستقل في **كتاب واحد:** **{s['exact_in_1_book']}** ({pct(s['exact_in_1_book'], total)})")
    lines.append("")

    # --- Section 2 ---
    lines.append("## ثانياً: إحصاء الاستيعاب لكل كتاب على حدة")
    lines.append("")
    lines.append("| الكتاب | مدخل تام مستقل (`exact`) | فرعي / مرادف (`variant`) | إجمالي المداخل | ورود سياقي فقط (`contextual`) | غير مرصود (`missing`) | إجمالي المداخل المفهرسة بالكتاب |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for bid in ("shamil", "mujam", "mustalahat"):
        bs = data["per_book_stats"][bid]
        ent_tot = bs["exact_entry"] + bs["variant_or_subentry"]
        lines.append(
            f"| **{BOOK_LABELS[bid]}** | {bs['exact_entry']} ({pct(bs['exact_entry'], total)}) | "
            f"{bs['variant_or_subentry']} ({pct(bs['variant_or_subentry'], total)}) | "
            f"**{ent_tot} ({pct(ent_tot, total)})** | "
            f"{bs['contextual_mention']} ({pct(bs['contextual_mention'], total)}) | "
            f"{bs['missing']} ({pct(bs['missing'], total)}) | {bs['indexed_entries_count']:,} |"
        )
    lines.append("")

    # --- Section 3 ---
    lines.append("## ثالثاً: توزيع التغطية بحسب أبواب أصول الفقه في الموسوعة")
    lines.append("")
    lines.append("| الباب / التصنيف | عدد المصطلحات | مستوعب كمدخل (في ≥ كتاب) | النسبة | الشامل (مدخل) | معجم سانو (مدخل) | المصطلحات التاريخية (مدخل) | غير مستوعب كمدخل |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for cat in data["by_category"]:
        ct = cat["total"]
        cov = cat["covered_as_entry_any"]
        uncov = ct - cov
        lines.append(
            f"| **{cat['categoryLabel']}** (`{cat['category']}`) | {ct} | **{cov}** | **{pct(cov, ct)}** | "
            f"{cat['shamil_entry']} | {cat['mujam_entry']} | {cat['mustalahat_entry']} | {uncov} |"
        )
    lines.append("")
    lines.append("### قراءة تحليلية لتوزيع الأبواب")
    lines.append("")
    lines.append("- **اصطلاحات التصنيف والترجيح في الكتب الثلاثة (`editorial` — 12 مصطلحاً):** غيابها الكامل (0%) عن المداخل المستقلة في المعاجم الأصولية الثلاثة أمر طبيعي ومتوقّع تماماً؛ لأنها مصطلحات مذهبية وتصنيفية خاصة بابن النجار في خطبة «مختصر التحرير» والمرداوي في «التحبير» والبعلي في «الذخر الحرير» (مثل: `فِي وَجْهٍ`، `فِي قَوْلٍ / عَلَى قَوْلٍ`، `عَنْهُ / فِي أَصَحِّ الرِّوَايَتَيْنِ`، `الأَصْحَابُ`، `الشَّيْخُ`، `الرِّوَايَةُ (في اصطلاح المذهب)`، `الوَجْهُ (في اصطلاح المذهب)`).")
    lines.append("- **باستثناء اصطلاحات التصنيف الحنبلية الـ 12 (أي من أصل 423 مصطلحاً أصولياً خالصاً):** ترتفع نسبة الاستيعاب كمدخل في الكتب الثلاثة إلى **"
                 f"{pct(s['covered_as_entry_any'], total - 12)}** ({s['covered_as_entry_any']}/{total - 12})!")
    lines.append("- **الأبواب الأعلى تغطية:** «الأحكام التكليفية والوضعية والتكليف»، و«الكتاب والسنة والإجماع»، و«المباحث اللغوية ودلالات الألفاظ»، و«العام والخاص والتخصيص»، و«المطلق والمجمل والظاهر والمفهوم والنسخ»، و«المقدمات والمنطق الأصولي».")
    lines.append("- **مكامن النقص المحدود:** تتركز في بعض التفريعات الجزئية الخاصة بترتيب «مختصر التحرير» (مثل بعض قوادح العلة الفرعية ومسائل الجدل وبعض مسائل النهي وتفاصيل الحصر النحوي والترجيح بين الحدود السمعية).")
    lines.append("")

    # --- Section 4 ---
    uncovered_terms = [t for t in data["site_terms"] if t["entry_books_count"] == 0]
    ctx_only = [t for t in uncovered_terms if t["overall_status"] == "contextual_only"]
    totally_missing = [t for t in uncovered_terms if t["overall_status"] == "missing_all"]

    lines.append("## رابعاً: قائمة مصطلحات الموقع غير المستوعبة كمدخل مستقل في الكتب الثلاثة")
    lines.append("")
    lines.append(f"بلغ مجموع مصطلحات الموقع التي لم يُعثر لها على مدخل مستقل أو فرعي صريح في أي من الكتب الثلاثة **{len(uncovered_terms)}** مصطلحاً ({pct(len(uncovered_terms), total)})، مقسّمةً إلى:")
    lines.append(f"- **أ) {len(ctx_only)} مصطلحاً وردت سياقياً فقط** في ثنايا الشرح دون عقد عنوان مستقل مرصود (تُعرض مع صفحات ورودها للمراجعة اليدوية).")
    lines.append(f"- **ب) {len(totally_missing)} مصطلحاً غير مرصودة إطلاقاً** في الكتب الثلاثة (منها 9 من اصطلاحات التصنيف والترجيح الحنبلي).")
    lines.append("")
    lines.append("> **تنبيه فني مهم من فحص الـ OCR:** تبيّن بالمراجعة اليدوية أن بعض حروف المعاني القصيرة ذات الحرفين (مثل: `إذ` و`إذا` ص47، و`إلى` ص79، و`بل` ص105، و`في` ص323 في «معجم سانو») قد تضمّن المتن تعريفها بوضوح بوصفها «حرفاً من حروف المعاني»، إلا أن رأس المدخل القصير المطبوع بجوار الترجمة الإنجليزية تأثّر بالـ OCR ولم يُقرأ كسطر عنوان مستقل؛ ولذا صُنّفت ضمن الورود السياقي لإبرازها للمراجعة اليدوية بدقة.")
    lines.append("")

    if ctx_only:
        lines.append(f"### أ) مصطلحات وردت سياقياً فقط وتحتاج مراجعة يدوية ({len(ctx_only)} مصطلحاً)")
        lines.append("")
        lines.append("| # | المصطلح | الباب | صفحات الشامل | صفحات معجم سانو | صفحات المصطلحات التاريخية |")
        lines.append("|---:|---|---|---|---|---|")
        for t in ctx_only:
            p_sh = "، ".join(str(p) for p in t["books"]["shamil"]["pages"][:5]) or "—"
            p_mu = "، ".join(str(p) for p in t["books"]["mujam"]["pages"][:5]) or "—"
            p_ms = "، ".join(str(p) for p in t["books"]["mustalahat"]["pages"][:5]) or "—"
            lines.append(f"| {t['id']} | **{t['term']}** | {t['categoryLabel']} | {p_sh} | {p_mu} | {p_ms} |")
        lines.append("")

    if totally_missing:
        lines.append(f"### ب) مصطلحات غير مرصودة إطلاقاً في الكتب الثلاثة ({len(totally_missing)} مصطلحاً)")
        lines.append("")
        lines.append("| # | المصطلح | الباب | التصنيف التفسيري |")
        lines.append("|---:|---|---|---|")
        for t in totally_missing:
            note = "اصطلاح حنبلي خاص بالتصنيف والترجيح" if t["category"] == "editorial" else "مصطلح تفريعي/جزئي في مختصر التحرير"
            lines.append(f"| {t['id']} | **{t['term']}** | {t['categoryLabel']} | {note} |")
        lines.append("")

    # --- Section 5 ---
    extras = data["extra_terms_in_books"]
    ex3 = [e for e in extras if e["books_count"] == 3]
    ex2 = [e for e in extras if e["books_count"] == 2]
    ex1 = [e for e in extras if e["books_count"] == 1]

    lines.append("## خامساً: رصد المصطلحات الإضافية المستقلة في الكتب الثلاثة (غير المدرجة حالياً في الموقع)")
    lines.append("")
    lines.append(f"رُصد في الكتب الثلاثة إجمالي **{len(extras)}** مدخلاً مستقلاً نظيفاً غير مدرج حالياً في معجم الموقع، مصنّفةً بحسب عدد الكتب التي اتفقت على إيرادها:")
    lines.append(f"- **متفق عليها في الكتب الثلاثة معاً (3 كتب):** **{len(ex3)}** مصطلحاً (الأولوية القصوى للنظر في الضم).")
    lines.append(f"- **واردة في كتابين من الثلاثة (كتابان):** **{len(ex2)}** مصطلحاً (أولوية متوسطة–عالية).")
    lines.append(f"- **منفردة في كتاب واحد فقط (1 كتاب):** **{len(ex1)}** مصطلحاً (القائمة الكاملة محفوظة في `terms_coverage_data.json`).")
    lines.append("")

    if ex3:
        lines.append(f"### 1. مصطلحات إضافية اتفقت عليها الكتب الثلاثة معاً ({len(ex3)} مصطلحاً)")
        lines.append("")
        lines.append("| # | المصطلح | الشامل (ص) | معجم سانو (ص) | المصطلحات التاريخية (ص) |")
        lines.append("|---:|---|---:|---:|---:|")
        for idx, e in enumerate(ex3, 1):
            b = e["books"]
            lines.append(f"| {idx} | **{e['canonical_term']}** | {b['shamil']['page']} | {b['mujam']['page']} | {b['mustalahat']['page']} |")
        lines.append("")

    if ex2:
        lines.append(f"### 2. مصطلحات إضافية وردت في كتابين من الثلاثة ({len(ex2)} مصطلحاً)")
        lines.append("")
        lines.append("| # | المصطلح | الشامل (ص) | معجم سانو (ص) | المصطلحات التاريخية (ص) |")
        lines.append("|---:|---|---:|---:|---:|")
        for idx, e in enumerate(ex2, 1):
            b = e["books"]
            p1 = str(b["shamil"]["page"]) if "shamil" in b else "—"
            p2 = str(b["mujam"]["page"]) if "mujam" in b else "—"
            p3 = str(b["mustalahat"]["page"]) if "mustalahat" in b else "—"
            lines.append(f"| {idx} | **{e['canonical_term']}** | {p1} | {p2} | {p3} |")
        lines.append("")

    if ex1:
        by_b1 = Counter(next(iter(e["books"].keys())) for e in ex1)
        lines.append(f"### 3. المصطلحات الإضافية المنفردة في كتاب واحد ({len(ex1)} مصطلحاً)")
        lines.append("")
        lines.append(f"- منفردة في **الشامل (النملة):** **{by_b1['shamil']}** مصطلحاً.")
        lines.append(f"- منفردة في **معجم مصطلحات أصول الفقه (سانو):** **{by_b1['mujam']}** مصطلحاً.")
        lines.append(f"- منفردة في **المصطلحات الأصولية نشأتها وتسلسلها التاريخي:** **{by_b1['mustalahat']}** مصطلحاً.")
        lines.append("")

        ms_only = [e for e in ex1 if "mustalahat" in e["books"]]
        if ms_only:
            lines.append(f"#### المنفردات في «المصطلحات الأصولية نشأتها وتسلسلها التاريخي» ({len(ms_only)} مصطلحاً)")
            lines.append("")
            lines.append("، ".join(f"**{e['canonical_term']}** (ص{e['books']['mustalahat']['page']})" for e in ms_only))
            lines.append("")

        sh_only = [e for e in ex1 if "shamil" in e["books"]]
        if sh_only:
            lines.append(f"#### عينة من المنفردات في «الشامل» (أول 60 من أصل {len(sh_only)} — الكل في JSON)")
            lines.append("")
            lines.append("، ".join(f"**{e['canonical_term']}** (ص{e['books']['shamil']['page']})" for e in sh_only[:60]))
            lines.append("")

        mu_only = [e for e in ex1 if "mujam" in e["books"]]
        if mu_only:
            lines.append(f"#### عينة من المنفردات في «معجم سانو» (أول 80 من أصل {len(mu_only)} — الكل في JSON)")
            lines.append("")
            lines.append("، ".join(f"**{e['canonical_term']}** (ص{e['books']['mujam']['page']})" for e in mu_only[:80]))
            lines.append("")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------

def main() -> int:
    print("Loading site terms from index.html...")
    site_terms = load_site_terms()
    print(f"  Loaded {len(site_terms)} terms.")

    print("Loading and indexing the 3 extracted books...")
    shamil_pages = load_book_pages(BOOK_FILES["shamil"])
    mujam_pages = load_book_pages(BOOK_FILES["mujam"])
    mustalahat_pages = load_book_pages(BOOK_FILES["mustalahat"])

    shamil_entries, shamil_body = index_shamil(shamil_pages)
    mujam_entries, mujam_body = index_mujam(mujam_pages)
    mustalahat_entries, mustalahat_body = index_mustalahat(mustalahat_pages)

    print(f"  Indexed shamil     : {len(shamil_entries)} entries ({sum(1 for e in shamil_entries if e.tier=='primary')} primary)")
    print(f"  Indexed mujam      : {len(mujam_entries)} entries ({sum(1 for e in mujam_entries if e.tier=='primary')} primary)")
    print(f"  Indexed mustalahat : {len(mustalahat_entries)} entries ({sum(1 for e in mustalahat_entries if e.tier=='primary')} primary)")

    all_entries = {
        "shamil": shamil_entries,
        "mujam": mujam_entries,
        "mustalahat": mustalahat_entries,
    }
    all_bodies = {
        "shamil": shamil_body,
        "mujam": mujam_body,
        "mustalahat": mustalahat_body,
    }

    matched_entry_keys: dict[str, set[tuple[str, int]]] = {b: set() for b in BOOK_FILES}
    all_site_norm_als: set[str] = set()

    results: list[dict[str, Any]] = []
    for t in site_terms:
        q = build_term_queries(t)
        for _, qa in q["primary"]:
            all_site_norm_als.add(qa)
        for _, va in q["variants"]:
            all_site_norm_als.add(va)

        book_res: dict[str, Any] = {}
        for bid in ("shamil", "mujam", "mustalahat"):
            r = match_term_in_book(t, q, bid, all_entries[bid], all_bodies[bid])
            book_res[bid] = r
            for me in r["matched_entries"]:
                matched_entry_keys[bid].add((norm_al(me["title"]), me["page"]))

        entry_books_count = sum(
            1 for bid in ("shamil", "mujam", "mustalahat")
            if book_res[bid]["status"] in ("exact_entry", "variant_or_subentry")
        )
        exact_books_count = sum(
            1 for bid in ("shamil", "mujam", "mustalahat")
            if book_res[bid]["status"] == "exact_entry"
        )
        any_mention_count = sum(
            1 for bid in ("shamil", "mujam", "mustalahat")
            if book_res[bid]["status"] != "missing"
        )

        if entry_books_count > 0:
            overall = "covered_as_entry"
        elif any_mention_count > 0:
            overall = "contextual_only"
        else:
            overall = "missing_all"

        results.append({
            "id": t["id"],
            "term": t["term"],
            "category": t["category"],
            "categoryLabel": t["categoryLabel"],
            "definition": t.get("definition", ""),
            "bookText": t.get("bookText", ""),
            "note": t.get("note", ""),
            "sources": t.get("sources", {}),
            "relatedIssues": t.get("relatedIssues", []),
            "entry_books_count": entry_books_count,
            "exact_books_count": exact_books_count,
            "any_mention_books_count": any_mention_count,
            "overall_status": overall,
            "books": book_res,
        })

    per_book_stats: dict[str, dict[str, int]] = {}
    for bid in ("shamil", "mujam", "mustalahat"):
        cnt = Counter(r["books"][bid]["status"] for r in results)
        per_book_stats[bid] = {
            "exact_entry": cnt["exact_entry"],
            "variant_or_subentry": cnt["variant_or_subentry"],
            "contextual_mention": cnt["contextual_mention"],
            "missing": cnt["missing"],
            "indexed_entries_count": len(all_entries[bid]),
            "indexed_primary_count": sum(1 for e in all_entries[bid] if e.tier == "primary"),
        }

    cat_order: list[tuple[str, str]] = []
    for t in site_terms:
        pair = (t["category"], t["categoryLabel"])
        if pair not in cat_order:
            cat_order.append(pair)

    by_category: list[dict[str, Any]] = []
    for cat_key, cat_lbl in cat_order:
        subset = [r for r in results if r["category"] == cat_key]
        by_category.append({
            "category": cat_key,
            "categoryLabel": cat_lbl,
            "total": len(subset),
            "covered_as_entry_any": sum(1 for r in subset if r["entry_books_count"] > 0),
            "exact_any": sum(1 for r in subset if r["exact_books_count"] > 0),
            "contextual_only": sum(1 for r in subset if r["overall_status"] == "contextual_only"),
            "missing_all": sum(1 for r in subset if r["overall_status"] == "missing_all"),
            "shamil_entry": sum(1 for r in subset if r["books"]["shamil"]["status"] in ("exact_entry", "variant_or_subentry")),
            "mujam_entry": sum(1 for r in subset if r["books"]["mujam"]["status"] in ("exact_entry", "variant_or_subentry")),
            "mustalahat_entry": sum(1 for r in subset if r["books"]["mustalahat"]["status"] in ("exact_entry", "variant_or_subentry")),
        })

    extra_terms = collect_extra_terms(all_entries, matched_entry_keys, all_site_norm_als)

    summary = {
        "total_site_terms": len(results),
        "covered_as_entry_any": sum(1 for r in results if r["entry_books_count"] > 0),
        "covered_including_contextual_any": sum(1 for r in results if r["any_mention_books_count"] > 0),
        "entry_in_3_books": sum(1 for r in results if r["entry_books_count"] == 3),
        "entry_in_2_books": sum(1 for r in results if r["entry_books_count"] == 2),
        "entry_in_1_book": sum(1 for r in results if r["entry_books_count"] == 1),
        "contextual_only_all_books": sum(1 for r in results if r["overall_status"] == "contextual_only"),
        "missing_all_books": sum(1 for r in results if r["overall_status"] == "missing_all"),
        "exact_in_3_books": sum(1 for r in results if r["exact_books_count"] == 3),
        "exact_in_2_books": sum(1 for r in results if r["exact_books_count"] == 2),
        "exact_in_1_book": sum(1 for r in results if r["exact_books_count"] == 1),
        "exact_in_any_book": sum(1 for r in results if r["exact_books_count"] > 0),
        "extra_terms_total": len(extra_terms),
        "extra_terms_in_3_books": sum(1 for e in extra_terms if e["books_count"] == 3),
        "extra_terms_in_2_books": sum(1 for e in extra_terms if e["books_count"] == 2),
        "extra_terms_in_1_book": sum(1 for e in extra_terms if e["books_count"] == 1),
    }

    output_data = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "site_source": "index.html#USUL_TERMS",
        "books_meta": {
            bid: {
                "label": BOOK_LABELS[bid],
                "source_txt": str(BOOK_FILES[bid].relative_to(REPO_ROOT)),
            }
            for bid in ("shamil", "mujam", "mustalahat")
        },
        "summary": summary,
        "per_book_stats": per_book_stats,
        "by_category": by_category,
        "site_terms": results,
        "extra_terms_in_books": extra_terms,
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUT_DIR / "terms_coverage_data.json"
    md_path = OUT_DIR / "تقرير_إحصاء_واستيعاب_المصطلحات.md"

    json_path.write_text(json.dumps(output_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(generate_markdown_report(output_data), encoding="utf-8")

    print("\n=== SUMMARY ===")
    for k, v in summary.items():
        print(f"  {k:34s}: {v}")
    print("\n=== PER BOOK ===")
    for bid, bs in per_book_stats.items():
        print(f"  {bid:12s}: {bs}")
    print(f"\nWrote:\n  - {json_path}\n  - {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
