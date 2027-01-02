#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
مصدّر الكتاب الإلكتروني الفاخر (PDF عبر XeLaTeX بمحاذاة عربية أصيلة True RTL):
  «ترتيب قواعد ابن اللحام»
  القواعد والفوائد الأصولية على ترتيب أبواب مختصر التحرير — النسخة المعتمدة في الموسوعة
  إعداد: عبد الله أحمد الحريتي

الضوابط المنهجية والإخراجية (الإصدار المنقّح المختصر الحواشي):
  1. يقرأ حصرياً من النسخة المنقّاة المعتمدة في الموسوعة (data/qawaid_ibn_lahham/web_chunks/)
     دون أي تعديل على ملفات القارئ التفاعلي أو الموقع أو sw.js.
  2. يستبعد تماماً: مقدمة المؤلف ابن اللحّام (intro)، ومقدمة دراسة المحققين، وفهارس طبعة الرشد.
  3. صفحة ١: غلاف كتاب خارجي ملون فاخر يملأ كامل الصفحة (Full-Bleed) بلا هوامش بيضاء
     بلوحة عنابية ملكية داكنة متدرجة (#3B151E) وزخرفة ذهبية هادئة (#C9A45C) خاصة بقسم التخريج،
     ودون أي تاريخ زائد أسفل اسم المُعِدّ.
  4. صفحة ٢: غلاف ورقي داخلي أبيض نظيف مطابق للبيانات بلا تاريخ زائد.
  5. صفحتا ٣–٤: «مقدمة العمل» (فقرات نثرية وعناصر مرقمة بمحاذاة اليمين دون أي جداول) تبيّن
     ترتيب ستٍّ وستّين قاعدة أصولية مع فصولها وفوائدها الملحقة على الأبواب التسعة لمختصر التحرير،
     ومنهج تجريد واختصار الحواشي مع الإحالة إلى النسخة التفاعلية الكاملة في الموسوعة أو أصل الكتاب
     المطبوع لمن أراد الهوامش الكاملة.
  6. متن القواعد على الأبواب التسعة:
     - ترويسة باب أنيقة في أعلى صفحة بداية كل باب (\thispagestyle{plain}) تليها القاعدة الأولى
       مباشرةً دون تكرار عنوان الباب في الصفحة التالية أو إهدار صفحات فارغة.
     - توسيط عناوين الأبواب والقواعد الرئيسة مع منع العناوين اليتيمة (\needspace)، ومحاذاة
       العناوين الفرعية والفروع والنصوص يميناً، وتمييز الآيات ﴿...﴾ بخط المصحف Amiri Quran.
  7. معالج التصفية والاختصار الصارم للحواشي (`filter_and_condense_footnotes`):
     - يحذف كلياً: فروق النسخ الخطية، وأرقام أوراق وألواح المخطوطات، والتنبيهات الطباعية على الرشد،
       وجميع تراجم الأعلام وتمييز المشتركين ومصادر التراجم، والشروح اللغوية والاستطرادات، مع
       إزالة أرقام الإحالة المحذوفة من المتن وتنظيف المسافات قبل علامات الترقيم.
     - يُبقي ويختصر: توثيق النصوص والآيات والأحاديث (مصدر أو مصدران باقتضاب)، وبيان الصحيح
       المعتمد في المذهب، وكتابين أو ثلاثة على الأكثر مع تقديم كتب المتأخرين المعتمدة عند
       الحنابلة في الفقه وكتب أصول الحنابلة في الأصول.
  8. آخر الكتاب: «فهرس الموضوعات» الهرمي المفصّل بأرقام الصفحات الدقيقة + PDF Bookmarks مطابقة
     مع `\XeTeXgenerateactualtext=1` لسلامة النسخ والبحث العربي في Google Drive.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CHUNKS_DIR = REPO_ROOT / "data" / "qawaid_ibn_lahham" / "web_chunks"
MANIFEST_PATH = CHUNKS_DIR / "manifest.json"
DEFAULT_OUT_PDF = REPO_ROOT / "exports" / "tartib_qawaid_ibn_lahham.pdf"

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
FN_TAG_RE = re.compile(r"\[\[fn:([^\]]+)\]\]")
QURAN_SPAN_RE = re.compile(r"(﴿[^﴿﴾]+﴾)")
LATIN_RUN_RE = re.compile(r"([A-Za-z][A-Za-z0-9@._:/\- ]*[A-Za-z0-9])")

TEX_ESCAPE_MAP = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "$": r"\$",
    "&": r"\&",
    "%": r"\%",
    "#": r"\#",
    "_": r"\_",
    "^": r"\textasciicircum{}",
    "~": r"\textasciitilde{}",
}

BAB_ORDINALS = {
    1: "الباب الأول",
    2: "الباب الثاني",
    3: "الباب الثالث",
    4: "الباب الرابع",
    5: "الباب الخامس",
    6: "الباب السادس",
    7: "الباب السابع",
    8: "الباب الثامن",
    9: "الباب التاسع",
}

SUBHEAD_RE = re.compile(
    r"^(?:"
    r"مسألة|مسائل\s+من\s+ذلك|فصل|تنبيه|تتمة|فرع|فائدة|فوائد\s+أصولية|"
    r"المسألة\s+(?:الأولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة|السابعة)|"
    r"الفرع\s+(?:الأول|الثاني|الثالث|الرابع|الخامس)|"
    r"حرف\s+\S+|\(حرف\s+\S+\)|"
    r"أولاً\s*[:：\-]|ثانياً\s*[:：\-]|ثالثاً\s*[:：\-]|رابعاً\s*[:：\-]|خامساً\s*[:：\-]|"
    r"وهذه\s+الفوائد\s+الملحقة"
    r")(?:\s*[:：\-]|$|\s)"
)

BRANCH_LEAD_RE = re.compile(
    r"^("
    r"[٠-٩0-9]{1,3}\s*[-–ـ]\s*(?:و?منها|فائدة|مسألة|فرع)?\s*:?"
    r"|\(\s*[أابجدهوزحطيكلمنسعفصقرشتثخذضظغـ]{1,2}\s*\)\s*(?:و?منها)?\s*:?"
    r")(\s+.*)$"
)

REDUNDANT_QAIDA_OPENER_RE = re.compile(
    r"^(?:القاعدة|المسألة)\s+\S+(?:\s+\S+){0,3}$"
)

# ---------------------------------------------------------------------------
# Strict Footnote Filtering & Condensation Engine (`filter_and_condense_footnotes`)
# ---------------------------------------------------------------------------

MS_FOLIO_PRINT_RE = re.compile(
    r"(?:"
    r"ما\s+بين\s+المعقوفتين\s+ليس\s+في|"
    r"ساقط(?:ة|)\s+من\s*\(?[دظسك]|"
    r"سقط(?:ت|)\s+من\s*\(?[دظسك]|"
    r"ليس(?:ت|)\s+في\s*\(?[دظسك]|"
    r"لم\s+ترد\s+(?:[^\.\n]{0,30})?في\s*\(?[دظسك]|"
    r"لم\s+يرد\s+(?:[^\.\n]{0,35})?في\s*\(?[دظسك]|"
    r"لا\s+وجود\s+لها\s+في\s*\(?[دظسك]|"
    r"زيادة\s+(?:في|من)\s*\(?[دظسك]|"
    r"زاد\s+في\s*\(?[دظسك]|"
    r"مطموس(?:ة|)\s+في\s*\(?[دظسك]|"
    r"بياض\s+في\s*\(?[دظسك]|"
    r"صحّ?حها\s+الناسخ|"
    r"(?:في|من)\s*\([دظسك]\)|"
    r"^\s*\([دظسك]\)\s*[:：]|"
    r"(?:في|من)\s+جميع\s+النسخ|"
    r"كبقيّ?ة\s+النسخ|"
    r"كذا\s+في\s+(?:النسخ|الأصل|المطبوع)|"
    r"هكذا\s+في\s+(?:جميع\s+)?(?:النسخ|الأصل)|"
    r"في\s+نسخة\s*\(?[دظسك]|"
    r"في\s+هامش\s*\(?[دظسك]|"
    r"في\s+مطبوعة\s+الرشد|"
    r"تنبيه\s+تحريري|"
    r"(?:نهاية|بداية)\s+(?:الورقة|ورقة|اللوح|لوح|\[?[صل]\s*[٠-٩0-9])|"
    r"ورقة\s*\(?[٠-٩0-9]+\)?\s*من\s*\([دظسك]\)|"
    r"\[(?:ل|ص)\s*[٠-٩0-9]+[^\]]*\]|"
    r"^\s*\(\*\)\s*|"
    r"تكرّ?رت\s+(?:في|الكلمة)|"
    r"تصحيف\s+في"
    r")"
)

BIO_SOURCES_RE = re.compile(
    r"(?:طبقات\s+الحنابلة|الذيل\s+على\s+طبقات|الذيل\s+على\s+الدر|سير\s+أعلام\s+النبلاء|السير\s+[٠-٩0-9]|"
    r"شذرات\s+الذهب|المقصد\s+الأرشد|المنهج\s+الأحمد|الدرر\s+الكامنة|الدر\s+المنضد|"
    r"تاريخ\s+بغداد|وفيات\s+الأعيان|الأعلام\s+[٠-٩0-9]|تهذيب\s+التهذيب|التهذيب\s+[٠-٩0-9]|"
    r"الإصابة\s+[٠-٩0-9]|الوافي\s+بالوفيات|طبقات\s+الشافعية|طبقات\s+الفقهاء|"
    r"طبقات\s+الحفاظ|تذكرة\s+الحفاظ|المنتظم\s+[٠-٩0-9]|العبر\s+[٠-٩0-9]|"
    r"مناقب\s+الإمام\s+أحمد|مفاتيح\s+الفقه\s+الحنبلي|المدخل\s+لابن\s+بدران|المدخل\s+[٠-٩0-9]|"
    r"الجواهر\s+المضية|الديباج\s+المذهب|بغية\s+الوعاة|هدية\s+العارفين|كشف\s+الظنون|"
    r"تاج\s+التراجم|الفوائد\s+البهية|معجم\s+المؤلفين|تاريخ\s+الإسلام|البداية\s+والنهاية|"
    r"التقريب\s+[٠-٩0-9]|تقريب\s+التهذيب|الجرح\s+والتعديل|ميزان\s+الاعتدال|لسان\s+الميزان|"
    r"أسد\s+الغابة|الاستيعاب\s+[٠-٩0-9]|حلية\s+الأولياء|الكاشف\s+[٠-٩0-9])"
)

BIO_CLAUSE_RE = re.compile(
    r"(?:"
    r"توفي\s+(?:سنة|عام)|المتوفى\s+(?:سنة|عام)|مات\s+(?:سنة|عام)|ولد\s+(?:سنة|عام)|"
    r"لم\s+تؤرخ\s+وفاته|لم\s+أقف\s+على\s+(?:تاريخ\s+)?وفاته|"
    r"(?:تقدمت|سبقت|سبق|تقدم)\s+(?:ترجمته|التعريف\s+ب)|"
    r"من\s+(?:كتبه|مؤلفاته|تصانيفه|مصنفاته)\s*[:：]|"
    r"تفقه\s+على|أحد\s+(?:أكابر|أذكياء|أئمة|فقهاء)|إمام\s+الحنابلة|شيخ\s+المذهب|"
    r"كان\s+من\s+(?:أصحاب|خاصة\s+أصحاب|جلة|أعيان|السابقين)|"
    r"برع\s+في\s+المذهب|روى\s+عن\s+(?:الإمام\s+)?أحمد|نقل\s+عن\s+أحمد\s+مسائل|"
    r"كنيته\s+أبو|يُ?كنى\s+بأبي|المشتركين\s+في\s+(?:الاسم|الكنية)|"
    r"(?:^|\s)و?[\u0621-\u064A\u064B-\u065F\u0670]+(?:\s+[\u0621-\u064A\u064B-\u065F\u0670]+){0,3}\s*[:：]?\s*هو\s*[:：]?\s*(?:أبو|أحمد|محمد|علي|عبد|الحسن|الحسين|إبراهيم|إسحاق|عمر|عثمان|سليمان|يحيى|يوسف|يعقوب|داود|صالح|خالد|سعيد|سعد|محمود|منصور|نصر|تقي|شمس|مجد|نجم|بدر|علاء|سيف|فخر|عز|عماد|جمال|كمال|جلال|بهاء|شهاب|موفق|زين|نور|أبو\s+بكر|الإمام|القاضي|الشيخ|الفقيه|الحافظ)|"
    r"^\s*هو\s*[:：]?\s*(?:أبو|أحمد|محمد|علي|عبد|الحسن|الحسين|إبراهيم|إسحاق|عمر|عثمان|سليمان|يحيى|يوسف|يعقوب|داود|صالح|حرب|عمّ?ار|معاذ|بلال|زيد|سعد|سعيد|جابر|أنس|الشيخ|الإمام|القاضي|الفقيه|تقي|شمس|مجد|نجم|بدر|علاء|سيف|فخر|عز|عماد|جمال|كمال|شهاب|موفق)|"
    r"وهناك\s+كتب\s+كثيرة\s+بهذا\s+الاسم|"
    r"وكتاب\s+[^\n\.]{2,35}\s+لعالمين\s+في\s+المذهب|"
    r"اسمه\s+[^\n\.]{2,45}\s*،\s*وهو\s+كتاب|"
    r"وهو\s+كتاب\s+(?:كبير|جامع|عظيم|جليل|نفيس|مشهور|مختصر)|"
    r"وأشار\s+مؤلفه\s+إلى\s+أنه\s+وسمه|لخصه\s+من\s+وجيز|"
    r"يقع\s+في\s+(?:أربعة|ثلاثة|خمسة|عشرة|عدة|نحو)\s+(?:أجزاء|مجلدات)|"
    r"نحو\s+مائة\s+جزء|طبع\s+منه\s+مجلد|لأبي\s+الوفاء\s+بن\s+عقيل|"
    r"نسبة\s+هذا\s+الكتاب\s+إلى|"
    r"في\s+الفقه\s+لعبد\s+الغني|في\s+فقه\s+الحنابلة\s*،\s*نحو"
    r")"
)

LEXICAL_RE = re.compile(
    r"(?:"
    r"في\s+اللغة\s*[:：]|لغةً\s*[:：]|لغة\s*[:：]|واصطلاحاً\s*[:：]|في\s+الاصطلاح\s*[:：]|"
    r"معجم\s+مقاييس\s+اللغة|القاموس\s+المحيط|لسان\s+العرب|مختار\s+الصحاح|الصحاح\s+للجوهري|"
    r"المعجم\s+الوسيط|المصباح\s+المنير|النهاية\s+في\s+غريب|تاج\s+العروس|"
    r"المطلع(?:\s+على\s+أبواب\s+المقنع)?|طلبة\s+الطلبة|طِلبة\s+الطلبة|الدر\s+النقي|"
    r"التعريفات\s+للجرجاني|الكليات\s+للكفوي|المفردات\s+للراغب|الزاهر\s+للأزهري|"
    r"تهذيب\s+اللغة|أساس\s+البلاغة|جمهرة\s+اللغة|المحيط\s+في\s+اللغة|"
    r"من\s+باب\s+(?:تعب|ضرب|نصر|فتح|كرم|علم|حسب)|"
    r"كشاف\s+اصطلاحات\s+الفنون"
    r")"
)

STALE_POINTER_RE = re.compile(
    r"^\s*(?:"
    r"(?:سبق|تقدم)\s+(?:توثيقه|تخريجه|ذكره|بيانه|الحديث\s+عنه|تخريج\s+هذا)|"
    r"انظر\s+(?:المراجع|المصادر)\s+(?:السابقة|في\s+الهامش)|"
    r"انظر\s+الهامش\s+(?:السابق|التالي|رقم)|"
    r"سيأتي\s+(?:تخريجه|توثيقه|بيانه|في\s+القاعدة)|"
    r"هذا\s+من\s+كلام\s+المؤلف"
    r")"
)

MUATAMAD_RE = re.compile(
    r"(?:"
    r"(?:هذا\s+)?(?:و?هو\s+)?الصحيح\s+(?:من|في)\s+المذهب|"
    r"(?:هذا\s+)?(?:و?هو\s+)?المعتمد\s+(?:في|عند)|"
    r"(?:هذا\s+)?(?:و?هو\s+)?المذهب(?:\s+المشهور|\s+المطلق|\s+عند\s+الأصحاب|\s+وعليه|\s+الذي|\s*[\.،:])|"
    r"^المذهب\s*[:：]|"
    r"وهي\s+الصحيحة\s+من\s+المذهب|"
    r"المشهور\s+(?:من|في)\s+المذهب|"
    r"قال\s+(?:المرداوي|في\s+الإنصاف)[^\.]{0,110}(?:الصحيح|المذهب|صحيح)|"
    r"صحّ?حه\s+(?:المرداوي|في\s+الإنصاف|المتأخرون|ابن\s+مفلح)|"
    r"على\s+الصحيح\s+من\s+المذهب|"
    r"اختاره\s+(?:الأكثرون|المتأخرون|الشيخ)"
    r")"
)

QURAN_RE = re.compile(r"سورة\s+[\u0621-\u064A\u064B-\u065F]+|الآي(?:ة|ات|تان)\s+[٠-٩0-9]|﴿[^﴾]+﴾")

HADITH_RE = re.compile(
    r"(?:أخرجه|رواه|روى\s+(?:البخاري|مسلم|أحمد|أبو\s+داود|الترمذي|النسائي|ابن\s+ماجه|البيهقي|الدارقطني|الحاكم|مالك|الطبراني|ابن\s+حبان|ابن\s+خزيمة|عبد\s+الرزاق|ابن\s+أبي\s+شيبة|الطيالسي|أبو\s+يعلى|البزار)|"
    r"متفق\s+عليه|صحيح\s+البخاري|صحيح\s+مسلم|سنن\s+أبي\s+داود|سنن\s+الترمذي|سنن\s+النسائي|سنن\s+ابن\s+ماجه|"
    r"مسند\s+(?:الإمام\s+)?أحمد|المسند\s+[٠-٩0-9]|صحيح\s+ابن\s+حبان|المستدرك\s+للحاكم|السنن\s+الكبرى|"
    r"إرواء\s+الغليل|سلسلة\s+الأحاديث|صحيح\s+الجامع|الحديث\s+(?:صحيح|حسن|ضعيف|موضوع|متفق))"
)

# Priority order: Late relied-upon Hanbali Fiqh books FIRST (strictly as specified)
FIQH_LATE_PRIORITY: list[tuple[int, str]] = [
    (1, r"شرح\s+(?:منتهى\s+الإرادات|المنتهى)|دقائق\s+أولي\s+النهى"),
    (2, r"كشاف\s+القناع|شرح\s+الإقناع"),
    (3, r"الإنصاف"),
    (4, r"منتهى\s+الإرادات|المنتهى"),
    (5, r"الإقناع"),
    (6, r"(?:حاشية\s+)?الروض\s+المربع"),
    (7, r"المبدع"),
    (8, r"(?:تصحيح\s+)?الفروع"),
]

# Early Hanbali Fiqh fallback (only used when late Hanbali books are absent or directly quoted)
FIQH_EARLY_FALLBACK: list[tuple[int, str]] = [
    (20, r"المغني"),
    (21, r"الكافي"),
    (22, r"الشرح\s+الكبير"),
    (23, r"المحرر"),
    (24, r"المقنع"),
    (25, r"شرح\s+الزركشي"),
    (26, r"القواعد\s+(?:الفقهية|لابن\s+رجب|في\s+الفقه)|قواعد\s+ابن\s+رجب"),
    (27, r"مختصر\s+ابن\s+تميم"),
    (28, r"المستوعب"),
    (29, r"الهداية(?!\s+للمرغيناني)"),
    (30, r"الروايتين\s+والوجهين"),
    (31, r"مجموع\s+(?:الفتاوى|فتاوى)|اختيارات\s+ابن\s+تيمية|الفتاوى\s+الكبرى|مختصر\s+الفتاوى"),
    (32, r"مسائل\s+(?:الإمام\s+)?أحمد|مسائل\s+(?:عبد\s+الله|صالح|إسحاق|أبي\s+داود|حرب|الكوسج|ابن\s+هانىء|ابن\s+هاني)"),
    (33, r"زاد\s+المعاد|إعلام\s+الموقعين|الطرق\s+الحكمية|أحكام\s+أهل\s+الذمة"),
    (34, r"النكت\s+والفوائد|النكت\s+[٠-٩0-9]|شرح\s+الخرقي|مختصر\s+الخرقي|الانتصار|الإفصاح|التلخيص|المذهب\s+الأحمد|التمام|الممتع|نيل\s+المآرب|دليل\s+الطالب|منار\s+السبيل|معونة\s+أولي\s+النهى|أخصر\s+المختصرات|التنقيح\s+المشبع|الرعاية|الوجيز|المنور|تذكرة\s+ابن\s+عبدوس|الفائق|التبصرة|الخلاف|الأحكام\s+السلطانية|المجرد|الغنية"),
]

# Priority order: Hanbali Usul books FIRST (strictly as specified)
USUL_HANBALI_PRIORITY: list[tuple[int, str]] = [
    (1, r"شرح\s+الكوكب\s+المنير"),
    (2, r"التحبير(?:\s+شرح\s+التحرير)?"),
    (3, r"مختصر\s+التحرير"),
    (4, r"المختصر\s+في\s+أصول\s+الفقه|مختصر\s+(?:ابن\s+اللحام|المؤلف)"),
    (5, r"روضة\s+الناظر"),
    (6, r"شرح\s+مختصر\s+الروضة"),
    (7, r"العدّ?ة(?:\s+في\s+أصول\s+الفقه)?"),
    (8, r"التمهيد\s+(?:لأبي\s+الخطاب|في\s+أصول\s+الفقه)(?!.*الإسنوي)"),
    (9, r"المسوّ?دة"),
    (10, r"أصول\s+(?:الفقه\s+)?(?:لابن\s+مفلح|ابن\s+مفلح)|الواضح(?:\s+في\s+أصول|\s+لابن\s+عقيل)|قواعد\s+الأصول|نزهة\s+الخاطر|البلبل|مختصر\s+الطوفي|شرح\s+الروضة"),
]

USUL_OTHER_FALLBACK: list[tuple[int, str]] = [
    (20, r"الإحكام\s+(?:للآمدي|لابن\s+حزم)|منتهى\s+السول"),
    (21, r"المستصفى|المنخول"),
    (22, r"المحصول|المعالم"),
    (23, r"البحر\s+المحيط|تشنيف\s+المسامع"),
    (24, r"جمع\s+الجوامع|شرح\s+المحلي|الإبهاج|نهاية\s+السول|التمهيد\s+للإسنوي"),
    (25, r"إرشاد\s+الفحول|تيسير\s+التحرير|فواتح\s+الرحموت|التقرير\s+والتحبير|مسلم\s+الثبوت"),
    (26, r"المعتمد(?:\s+لأبي\s+الحسين)?|إحكام\s+الفصول|البرهان|اللمع|التبصرة|قواطع\s+الأدلة|المنتهى\s+لابن\s+الحاجب|مختصر\s+ابن\s+الحاجب|شرح\s+العضد|شرح\s+تنقيح\s+الفصول|أصول\s+السرخسي|أصول\s+الشاشي|كشف\s+الأسرار|التوضيح|التلويح|بديع\s+النظام|الآيات\s+البينات|ميزان\s+الأصول|المنار|حاشية\s+البناني|حاشية\s+العطار|نشر\s+البنود|مذكرة\s+أصول|الكافية\s+في\s+الجدل|بيان\s+المختصر"),
]

OTHER_MADHHAB_FIQH: list[tuple[int, str]] = [
    (40, r"المجموع|روضة\s+الطالبين|مغني\s+المحتاج|نهاية\s+المحتاج|تحفة\s+المحتاج|الأم\s+للشافعي|الحاوي\s+الكبير|المهذب|الوسيط|الوجيز\s+للغزالي|البيان\s+للعمراني|الأشباه\s+والنظائر|بدائع\s+الصنائع|رد\s+المحتار|حاشية\s+ابن\s+عابدين|الهداية\s+للمرغيناني|فتح\s+القدير|تبيين\s+الحقائق|البحر\s+الرائق|المبسوط|المدونة|الذخيرة|مواهب\s+الجليل|الشرح\s+الكبير\s+للدردير|الشرح\s+الصغير|بداية\s+المجتهد|التمهيد\s+لابن\s+عبد\s+البر|الاستذكار|المحلى|نيل\s+الأوطار|سبل\s+السلام|الفتح|فتح\s+الباري|شرح\s+النووي"),
]

ALL_FIQH_RULES = FIQH_LATE_PRIORITY + FIQH_EARLY_FALLBACK + OTHER_MADHHAB_FIQH
ALL_USUL_RULES = USUL_HANBALI_PRIORITY + USUL_OTHER_FALLBACK

CIT_LEAD_STRIP_RE = re.compile(
    r"^(?:و?انظر(?:ه|ها)?(?:\s+(?:هذا\s+الحد|شيئاً\s+من\s+ذلك|المسألة|لذلك|للمسألة|ذلك|هذه\s+المسألة|كذلك|أيضاً|القول|الخلاف|قول\s+[^:،]{1,35}|وغيره))*\s*(?:في)?\s*[:：]?\s*)+"
)


def to_ar_num(val: int | str) -> str:
    return str(val).translate(AR_DIGITS)


def tex_esc(text: str) -> str:
    """Escape LaTeX special characters, wrap any Latin run in \\LR{}, and use Arabic-Indic digits."""
    s = str(text or "")
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = s.replace("\u200f", "").replace("\u200e", "").replace("\ufeff", "")
    parts = LATIN_RUN_RE.split(s)
    out: list[str] = []
    for idx, seg in enumerate(parts):
        if not seg:
            continue
        esc = "".join(TEX_ESCAPE_MAP.get(ch, ch) for ch in seg)
        if idx % 2 == 1:
            out.append(r"\LR{" + esc + r"}")
        else:
            out.append(esc.translate(AR_DIGITS))
    return "".join(out)


def bookmark_esc(text: str) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    s = s.replace("\\", "").replace("{", "(").replace("}", ")").replace("#", "").replace("%", "")
    return s.translate(AR_DIGITS)


def style_quran(escaped_text: str) -> str:
    return QURAN_SPAN_RE.sub(lambda m: r"\quran{" + m.group(1) + r"}", escaped_text)


def tex_inline(text: str) -> str:
    return style_quran(tex_esc(text))


def _rank_citation_item(item: str, mode: str) -> tuple[int, bool]:
    if BIO_SOURCES_RE.search(item) or LEXICAL_RE.search(item):
        return (999, False)
    if mode == "usul":
        for r, pat in ALL_USUL_RULES:
            if re.search(pat, item):
                return (r, True)
        for r, pat in ALL_FIQH_RULES:
            if re.search(pat, item):
                return (r + 50, True)
    else:
        for r, pat in ALL_FIQH_RULES:
            if re.search(pat, item):
                return (r, True)
        for r, pat in ALL_USUL_RULES:
            if re.search(pat, item):
                return (r + 50, True)
    return (80, False)


def _is_citation_list_sentence(sent: str) -> bool:
    s = sent.strip()
    if re.match(r"^و?انظر(?:ه|ها)?(?:\s|[:：])", s):
        return True
    comma_parts = [p.strip() for p in re.split(r"[،؛]", s) if p.strip()]
    if len(comma_parts) >= 2:
        matched = sum(1 for p in comma_parts if re.search(r"[٠-٩0-9]", p) and _rank_citation_item(p, "fiqh")[0] < 80)
        if matched >= 2:
            return True
    return False


def _condense_citation_sentence(sent: str, max_books: int = 3) -> str:
    s = sent.strip().rstrip(".")
    had_unzur = bool(re.match(r"^و?انظر", s))
    body = CIT_LEAD_STRIP_RE.sub("", s).strip()
    body = re.sub(r"^(?:لذلك|في|هذا\s+الحد\s+في|شيئاً\s+من\s+ذلك\s+في)\s*[:：]?\s*", "", body).strip()
    if not body:
        return ""

    raw_items: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in body:
        if ch in "(«":
            depth += 1
        elif ch in ")»":
            depth = max(0, depth - 1)
        if ch in "،؛" and depth == 0:
            item = "".join(buf).strip()
            if item:
                raw_items.append(item)
            buf = []
        else:
            buf.append(ch)
    if buf:
        item = "".join(buf).strip()
        if item:
            raw_items.append(item)

    merged_items: list[str] = []
    for it in raw_items:
        it_clean = re.sub(r"^(?:و\s*)", "", it).strip()
        if merged_items and re.fullmatch(r"[٠-٩0-9\s\-–/،]+", it_clean):
            merged_items[-1] = merged_items[-1] + "، " + it_clean
            continue
        it_clean = re.sub(r"^(?:في|لذلك|هذا\s+الحد\s+في|شيئاً\s+من\s+ذلك\s+في)\s*[:：]?\s*", "", it_clean).strip()
        it_clean = re.sub(r"\s+(?:بتحقيق|تحقيق|طبعة|ط\s*[٠-٩0-9]|وغيرها|وغيره|وغيرهم|ونحوه).*$", "", it_clean).strip()
        if not it_clean or BIO_SOURCES_RE.search(it_clean) or LEXICAL_RE.search(it_clean) or MS_FOLIO_PRINT_RE.search(it_clean):
            continue
        merged_items.append(it_clean)

    if not merged_items:
        return ""

    usul_hits = sum(1 for it in merged_items if any(re.search(p, it) for _, p in ALL_USUL_RULES))
    fiqh_hits = sum(1 for it in merged_items if any(re.search(p, it) for _, p in ALL_FIQH_RULES))
    mode = "usul" if usul_hits > fiqh_hits else "fiqh"

    scored = []
    for idx, it in enumerate(merged_items):
        rk, _ = _rank_citation_item(it, mode)
        if rk >= 999:
            continue
        scored.append((rk, idx, it))

    if not scored:
        return ""

    if mode == "fiqh":
        late = [x for x in scored if x[0] <= 8]
        if late:
            late.sort(key=lambda x: (x[0], x[1]))
            chosen = late[:max_books]
        else:
            scored.sort(key=lambda x: (x[0], x[1]))
            chosen = scored[:max_books]
    else:
        hanbali_usul = [x for x in scored if x[0] <= 10]
        if len(hanbali_usul) >= 2:
            hanbali_usul.sort(key=lambda x: (x[0], x[1]))
            chosen = hanbali_usul[:max_books]
        else:
            scored.sort(key=lambda x: (x[0], x[1]))
            chosen = scored[:max_books]

    dedup: list[str] = []
    seen_keys: set[str] = set()
    for _, _, it in chosen:
        k = re.sub(r"[٠-٩0-9/\-\s:،\.]+", "", it)[:18]
        if k in seen_keys:
            continue
        seen_keys.add(k)
        dedup.append(it)

    if not dedup:
        return ""
    prefix = "انظر: " if had_unzur else ""
    return prefix + "، ".join(dedup) + "."


def _split_sentences_careful(para: str) -> list[str]:
    sents: list[str] = []
    buf: list[str] = []
    q_depth = 0
    p_depth = 0
    for ch in para:
        buf.append(ch)
        if ch == "«":
            q_depth += 1
        elif ch == "»":
            q_depth = max(0, q_depth - 1)
        elif ch == "(":
            p_depth += 1
        elif ch == ")":
            p_depth = max(0, p_depth - 1)
        if ch == "." and q_depth == 0 and p_depth == 0:
            prev_seg = "".join(buf[-5:])
            if not re.search(r"(?:^|\s)(?:د|ص|ت|ق|هـ|ط)\.$", prev_seg):
                seg = "".join(buf).strip()
                if seg:
                    sents.append(seg)
                buf = []
    rem = "".join(buf).strip()
    if rem:
        sents.append(rem)
    return sents


def _condense_hadith_text(text: str) -> str:
    s = re.sub(r"\([^)]*(?:طبقات|السير|الشذرات|الأعلام|تاريخ بغداد|التهذيب|الإصابة)[^)]*\)", "", text)
    sents = _split_sentences_careful(s)
    kept: list[str] = []
    grade_sent = ""
    for sent in sents:
        if MS_FOLIO_PRINT_RE.search(sent) or BIO_CLAUSE_RE.search(sent) or BIO_SOURCES_RE.search(sent) or LEXICAL_RE.search(sent):
            continue
        if re.match(r"^\s*قلت\s*[:：]", sent):
            continue
        if re.search(r"(?:صححه|ضعفه|حسّ?نه|متفق\s+عليه|إسناده\s+(?:صحيح|حسن|ضعيف)|الحديث\s+(?:صحيح|حسن|ضعيف))", sent) and len(sent) <= 130:
            if not grade_sent:
                grade_sent = sent
        if len(kept) < 2 and len(" ".join(kept)) < 170:
            seg = sent
            if len(seg) > 205:
                parts = re.split(r"(?<=[،؛\.])\s+(?=و?(?:أخرجه|رواه|روى|انظر))", seg)
                seg = " ".join(parts[:2]).strip()
                if len(seg) > 230:
                    seg = seg[:225].rsplit(" ", 1)[0].rstrip("،؛:«") + "."
            kept.append(seg)
    if grade_sent and grade_sent not in kept and len(" ".join(kept)) < 210:
        kept.append(grade_sent)
    res = " ".join(kept).strip()
    if len(res) > 265:
        res = res[:260].rsplit(" ", 1)[0].rstrip("،؛:«") + "."
    return res


def filter_and_condense_footnote(raw_text: str) -> str | None:
    """
    Filter and condense a single footnote strictly per editorial policy:
      - Deletes all manuscript variants, folio/plate numbers, Rushd print alerts,
        biographies/name disambiguations & biography sources, lexical glosses, and digressions.
      - Separates composite footnotes to strip bio/lexical/MS parts while keeping concise
        mu'tamad statements, concise Quran/Hadith/direct-quote documentation, and at most
        2-3 prioritized late Hanbali Fiqh or Hanbali Usul sources.
    Returns None if the footnote should be completely dropped (and its matn marker removed).
    """
    t = str(raw_text or "").strip()
    if not t:
        return None
    if STALE_POINTER_RE.match(t) and not MUATAMAD_RE.search(t):
        return None

    paras = [p.strip() for p in t.splitlines() if p.strip()]
    kept_parts: list[str] = []
    citation_buckets: list[str] = []

    for p in paras:
        if p.startswith("(") and BIO_SOURCES_RE.search(p):
            continue
        if re.match(
            r"^(?:قلت\s*[:：]|وهناك\s+كتب|وكتاب\s+[^\n:]{2,35}\s+لعالمين|أولهما\s*[:：]|ثانيهما\s*[:：]|ثالثهما\s*[:：]|"
            r"والفنون\s+لأبي|والروضة\s*[:：]|والانتصار\s*[:：]|والمقنع\s*[:：]|ومن\s+هذه\s+المسائل|اختلف\s+العلماء\s+في\s+حد|بأن\s+يقال\s*[:：])",
            p,
        ):
            continue

        sents = _split_sentences_careful(p)
        bio_started = False
        for sent in sents:
            s = sent.strip()
            if not s:
                continue

            if bio_started:
                if MUATAMAD_RE.search(s) or _is_citation_list_sentence(s):
                    bio_started = False
                else:
                    continue

            if STALE_POINTER_RE.match(s) and not MUATAMAD_RE.search(s):
                continue

            if MS_FOLIO_PRINT_RE.search(s):
                if MUATAMAD_RE.search(s):
                    m_mu = MUATAMAD_RE.search(s)
                    s = s[m_mu.start():].strip()
                    if MS_FOLIO_PRINT_RE.search(s):
                        continue
                else:
                    continue

            if BIO_CLAUSE_RE.search(s) or BIO_SOURCES_RE.search(s):
                m_bio = BIO_CLAUSE_RE.search(s)
                if m_bio and m_bio.start() > 15:
                    prefix_part = s[:m_bio.start()].strip().rstrip("،؛:")
                    if prefix_part and not BIO_SOURCES_RE.search(prefix_part) and not MS_FOLIO_PRINT_RE.search(prefix_part):
                        s = prefix_part + "."
                        bio_started = True
                    else:
                        bio_started = True
                        continue
                else:
                    bio_started = True
                    continue

            if LEXICAL_RE.search(s):
                continue

            if re.match(r"^(?:قلت\s*[:：]|أقول\s*[:：]|أظن\s+المؤلف|ففي\s+توكيل|وهذا\s+فيه\s+إشارة|لعله\s+يقصد|أي\s*[:：])", s):
                if not MUATAMAD_RE.search(s) and not re.search(r"ونص|بنصه|نصّ?ه", s):
                    continue

            if QURAN_RE.search(s) and len(s) <= 180:
                if not MS_FOLIO_PRINT_RE.search(s):
                    kept_parts.append(s if s.endswith(".") else s + ".")
                continue

            if HADITH_RE.search(s):
                c_had = _condense_hadith_text(s)
                if c_had:
                    kept_parts.append(c_had if c_had.endswith(".") else c_had + ".")
                continue

            if MUATAMAD_RE.search(s):
                m_see = re.search(r"\s+(?:و?انظر(?:ه|ها)?(?:\s+المسألة|\s+لذلك|\s+للمسألة|\s+في)?\s*[:：]?\s*)", s)
                if m_see:
                    mu_part = s[:m_see.start()].strip().rstrip("،؛")
                    cit_part = s[m_see.start():].strip()
                    if mu_part:
                        kept_parts.append(mu_part if mu_part.endswith(".") else mu_part + ".")
                    if cit_part:
                        citation_buckets.append(cit_part)
                else:
                    if len(s) <= 210:
                        kept_parts.append(s if s.endswith(".") else s + ".")
                    else:
                        kept_parts.append(s[:205].rsplit(" ", 1)[0].rstrip("،؛:") + ".")
                continue

            if _is_citation_list_sentence(s):
                citation_buckets.append(s)
                continue

            if re.search(r"[٠-٩0-9]", s) and (
                _rank_citation_item(s, "fiqh")[0] < 80
                or _rank_citation_item(s, "usul")[0] < 80
                or re.search(r"بنصه|ونصه|نص\s+ما\s+في|نص\s+هذه\s+الرواية|اختيارات|مختصر\s+ابن|الفتاوى|مسائل\s+أحمد|الإرشاد|الغنية|أحكام\s+أهل", s)
            ):
                if len(s) <= 170:
                    s_clean = re.sub(r"\s+(?:بتحقيق|تحقيق|طبعة)\s+[^\.،]+", "", s).strip()
                    if s_clean:
                        kept_parts.append(s_clean if s_clean.endswith(".") else s_clean + ".")
                else:
                    m_q = re.search(r"[:：]\s*[«\(]", s)
                    if m_q and m_q.start() <= 115:
                        ref_only = s[:m_q.start()].strip()
                        ref_only = re.sub(r"\s+(?:بتحقيق|تحقيق|طبعة)\s+[^\.،]+", "", ref_only).strip()
                        ref_only = re.sub(r"(?:[،؛\s]+(?:ما\s+نصّ?ه|و?نصّ?ه(?:\s+فيها|\s+فيه)?|بنصّ?ه|حيث\s+قال))+\s*$", "", ref_only).strip()
                        ref_only = re.sub(r"^(?:الذي\s+وجدته\s+في\s+|نص\s+هذه\s+الرواية\s+(?:عن\s+الإمام\s+أحمد\s+(?:رحمه\s+الله\s+)?)?في\s+)", "انظر: ", ref_only).strip()
                        if ref_only:
                            kept_parts.append(ref_only.rstrip("،؛:") + ".")
                    else:
                        c_short = _condense_citation_sentence(s, max_books=3)
                        if c_short:
                            citation_buckets.append(c_short)
                continue

    if citation_buckets:
        combined_cit = "، ".join(
            CIT_LEAD_STRIP_RE.sub("", b).strip().rstrip(".")
            for b in citation_buckets
        )
        condensed_cit = _condense_citation_sentence("انظر: " + combined_cit, max_books=3)
        if condensed_cit:
            kept_parts.append(condensed_cit)

    if not kept_parts:
        return None

    # Keep result tight (at most ~280 chars if multi-sentence)
    if len(kept_parts) > 2:
        merged_cap: list[str] = []
        for kp in kept_parts:
            if not merged_cap or len(" ".join(merged_cap)) + len(kp) <= 275:
                merged_cap.append(kp)
        kept_parts = merged_cap

    result = " ".join(kept_parts)
    result = re.sub(r"\s{2,}", " ", result).strip()
    result = re.sub(r"\s*و?انظر\s*[:：]?\s*المراجع\s+السابقة\.?", "", result).strip()
    result = re.sub(r"\s*و?انظر\s*[:：]?\s*رقم\s*\([٠-٩0-9]+\)\s*من\s+هذه\s+القاعدة\.?", "", result).strip()
    result = re.sub(r"\.{2,}", ".", result).strip()
    if not result or result in (".", "انظر:", "انظر:."):
        return None
    return result


def filter_and_condense_footnotes(
    sections_by_id: dict[str, dict[str, Any]],
) -> dict[str, int]:
    """
    Apply `filter_and_condense_footnote` across all loaded sections in memory,
    removing deleted footnote tags from the matn and cleaning any stray whitespace
    around punctuation. Returns exact before/after statistics.
    """
    raw_total = 0
    kept_total = 0
    raw_chars = 0
    kept_chars = 0

    for sec in sections_by_id.values():
        old_fns = sec.get("footnotes") or {}
        new_fns: dict[str, dict[str, Any]] = {}
        for fid, fn_obj in old_fns.items():
            raw_txt = str(fn_obj.get("text", "")).strip()
            raw_total += 1
            raw_chars += len(raw_txt)
            condensed = filter_and_condense_footnote(raw_txt)
            if condensed is not None:
                kept_total += 1
                kept_chars += len(condensed)
                new_fns[fid] = {"num": fn_obj.get("num"), "text": condensed}
        sec["footnotes"] = new_fns

        # Remove dropped [[fn:ID]] markers from paragraphs and clean punctuation spacing cleanly
        cleaned_paras: list[str] = []
        for para in sec.get("paragraphs") or []:
            lines_out: list[str] = []
            for ln in str(para or "").splitlines():
                def _keep_or_drop(m: re.Match[str]) -> str:
                    return m.group(0) if m.group(1) in new_fns else ""

                s = FN_TAG_RE.sub(_keep_or_drop, ln)
                # Clean stray spaces left behind when a footnote tag is removed
                s = re.sub(r"[ \t]{2,}", " ", s)
                s = re.sub(r"[ \t]+([،؛\.\!\؟:»\)])", r"\1", s)
                s = re.sub(r"([«\(])[ \t]+", r"\1", s)
                s = re.sub(r"[ \t]+(\[\[fn:)", r"\1", s)
                s = s.strip()
                if s:
                    lines_out.append(s)
            if lines_out:
                cleaned_paras.append("\n".join(lines_out))
        sec["paragraphs"] = cleaned_paras

    return {
        "raw_footnotes": raw_total,
        "kept_footnotes": kept_total,
        "raw_chars": raw_chars,
        "kept_chars": kept_chars,
    }


def load_purified_themes_and_sections() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """
    Load the 9 Mukhtasar al-Tahrir themes and their purified sections from web_chunks,
    strictly EXCLUDING `intro` (مقدمة المؤلف ابن اللحام), study_intro, and Rushd indices.
    """
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(f"لم يُعثر على فهرس النسخة المنقّاة: {MANIFEST_PATH}")

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    sec_meta_by_id = {s["id"]: s for s in manifest.get("sections", [])}

    sections_by_id: dict[str, dict[str, Any]] = {}
    for sid, meta in sec_meta_by_id.items():
        if sid == "intro":
            continue
        chunk_path = CHUNKS_DIR / meta["chunk_file"]
        chunk = json.loads(chunk_path.read_text(encoding="utf-8"))
        sections_by_id[sid] = {
            "id": chunk["id"],
            "title": chunk["title"],
            "type": chunk.get("type", "qaida"),
            "number": chunk.get("number"),
            "theme_id": chunk["theme_id"],
            "theme_order": chunk["theme_order"],
            "theme_title": chunk["theme_title"],
            "paragraphs": list(chunk.get("paragraphs") or []),
            "footnotes": {k: dict(v) for k, v in (chunk.get("footnotes") or {}).items()},
        }

    # In-memory boundary continuity repair for the 3 concluding Fawaid (zero edits to web_chunks)
    def _transfer_leading_paras(src_id: str, dst_id: str, count: int, join_first: bool = False) -> None:
        if src_id not in sections_by_id or dst_id not in sections_by_id:
            return
        src = sections_by_id[src_id]
        dst = sections_by_id[dst_id]
        if len(src["paragraphs"]) <= count:
            return
        moved = src["paragraphs"][:count]
        src["paragraphs"] = src["paragraphs"][count:]

        next_dst_num = max((int(k) for k in dst["footnotes"] if k.isdigit()), default=0) + 1
        key_map: dict[str, str] = {}

        def _remap(m: re.Match[str]) -> str:
            nonlocal next_dst_num
            old_k = m.group(1)
            if old_k not in key_map:
                if old_k in src["footnotes"]:
                    new_k = str(next_dst_num)
                    next_dst_num += 1
                    dst["footnotes"][new_k] = dict(src["footnotes"][old_k])
                    dst["footnotes"][new_k]["num"] = int(new_k)
                    key_map[old_k] = new_k
                else:
                    return ""
            return f"[[fn:{key_map[old_k]}]]"

        remapped = [FN_TAG_RE.sub(_remap, p) for p in moved]
        if join_first and dst["paragraphs"] and remapped:
            dst["paragraphs"][-1] = dst["paragraphs"][-1].rstrip() + " " + remapped[0].lstrip()
            dst["paragraphs"].extend(remapped[1:])
        else:
            dst["paragraphs"].extend(remapped)

    if (
        "fawaid_1165" in sections_by_id
        and sections_by_id["fawaid_1165"]["paragraphs"]
        and sections_by_id["fawaid_1165"]["paragraphs"][0].lstrip().startswith("(جـ)")
        and len(sections_by_id["fawaid_1165"]["paragraphs"]) > 1
        and "٢ - فائدة" in sections_by_id["fawaid_1165"]["paragraphs"][1]
    ):
        _transfer_leading_paras("fawaid_1165", "fawaid_1161", 1, join_first=False)

    if (
        "fawaid_1190" in sections_by_id
        and len(sections_by_id["fawaid_1190"]["paragraphs"]) > 5
        and sections_by_id["fawaid_1190"]["paragraphs"][5].strip().startswith("٣ - فائدة")
    ):
        _transfer_leading_paras("fawaid_1190", "fawaid_1165", 5, join_first=True)

    themes: list[dict[str, Any]] = []
    for th in manifest.get("themes", []):
        filtered_ids = [sid for sid in th.get("section_ids", []) if sid != "intro" and sid in sections_by_id]
        themes.append({
            "id": th["id"],
            "order": int(th["order"]),
            "title": th["title"],
            "subtitle": th.get("subtitle", ""),
            "section_ids": filtered_ids,
        })

    return themes, sections_by_id


def format_footnote_tex(fn_text: str) -> str:
    lines = [ln.strip() for ln in str(fn_text or "").splitlines() if ln.strip()]
    return r" \newline ".join(tex_inline(ln) for ln in lines)


def deduplicate_section_fn_tags(lines_list: list[str]) -> list[str]:
    cleaned_lines: list[str] = []
    for ln in lines_list:
        tags = list(FN_TAG_RE.finditer(ln))
        if len(tags) > 1:
            last_pos: dict[str, int] = {}
            for m in tags:
                last_pos[m.group(1)] = m.start()
            parts: list[str] = []
            cur = 0
            for m in tags:
                fid = m.group(1)
                if m.start() != last_pos[fid]:
                    parts.append(ln[cur : m.start()])
                    cur = m.end()
            parts.append(ln[cur:])
            ln = "".join(parts)
        cleaned_lines.append(ln)

    seen: set[str] = set()
    final_lines: list[str] = []
    for ln in cleaned_lines:
        def _keep_first(m: re.Match[str]) -> str:
            fid = m.group(1)
            if fid in seen:
                return ""
            seen.add(fid)
            return m.group(0)

        final_lines.append(FN_TAG_RE.sub(_keep_first, ln))
    return final_lines


def render_inline_with_footnotes(
    text: str,
    footnotes_map: dict[str, dict[str, Any]],
    emitted_fns: set[str],
) -> str:
    out: list[str] = []
    pos = 0
    prev_was_fn = False
    for m in FN_TAG_RE.finditer(text):
        chunk = text[pos : m.start()]
        if chunk:
            chunk_clean = chunk.replace("[", "").replace("]", "")
            out.append(tex_inline(chunk_clean))
            prev_was_fn = False
        fid = m.group(1)
        fn_obj = footnotes_map.get(fid)
        if fn_obj and fid not in emitted_fns:
            if prev_was_fn:
                out.append(r"\fnsep{}")
            emitted_fns.add(fid)
            fn_body = format_footnote_tex(fn_obj.get("text", ""))
            if fn_body:
                out.append(r"\footnote{" + fn_body + r"}")
                prev_was_fn = True
        pos = m.end()
    tail = text[pos:]
    if tail:
        tail_clean = tail.replace("[", "").replace("]", "")
        out.append(tex_inline(tail_clean))
    return "".join(out)


def is_subheading_line(line: str) -> bool:
    clean = FN_TAG_RE.sub("", line).strip()
    if not clean or len(clean) > 115:
        return False
    if clean.endswith(".") and len(clean) > 65:
        return False
    return bool(SUBHEAD_RE.match(clean))


def strip_redundant_qaida_opener(raw_lines: list[str]) -> list[str]:
    """Remove redundant standalone heading lines like «القاعدة الثانية» directly beneath the Qaida banner."""
    if not raw_lines:
        return raw_lines
    first_plain = FN_TAG_RE.sub("", raw_lines[0]).strip()
    if REDUNDANT_QAIDA_OPENER_RE.match(first_plain):
        return raw_lines[1:]
    return raw_lines


def render_section_tex(
    sec: dict[str, Any],
    is_first_in_bab: bool,
    emitted_counter: list[int],
) -> list[str]:
    sid = sec["id"]
    label_id = "sec-" + re.sub(r"[^a-zA-Z0-9_-]", "-", sid)
    title = sec["title"]
    footnotes_map = sec.get("footnotes") or {}

    raw_lines: list[str] = []
    for blk in sec.get("paragraphs") or []:
        for ln in str(blk or "").splitlines():
            s = ln.strip()
            if s:
                raw_lines.append(s)

    raw_lines = strip_redundant_qaida_opener(raw_lines)
    raw_lines = deduplicate_section_fn_tags(raw_lines)

    emitted_fns: set[str] = set()
    out: list[str] = []

    if not is_first_in_bab:
        out.append(r"\secdivider")
        out.append(r"\needspace{6.5\baselineskip}")

    out.append(r"\phantomsection")
    out.append(rf"\label{{{label_id}}}")
    out.append(rf"\pdfbookmark[1]{{{bookmark_esc(title)}}}{{bm-{label_id}}}")

    out.append(r"\begin{qaidaheaderbox}")
    out.append(r"  \setRTL\centering")
    out.append(
        r"  {\titlefont\bfseries\fontsize{14.4pt}{22.5pt}\selectfont\textcolor{burgundy}{"
        + tex_inline(title)
        + r"}}"
    )
    out.append(r"\end{qaidaheaderbox}")
    out.append(r"\nopagebreak[4]")

    for ln in raw_lines:
        if re.fullmatch(r"[\*\sـ\-]+", ln) and "*" in ln:
            out.append(r"\par\vspace{4pt}\begin{center}\textcolor{gold}{* \quad * \quad *}\end{center}\vspace{4pt}\par")
            continue

        if is_subheading_line(ln):
            rendered = render_inline_with_footnotes(ln, footnotes_map, emitted_fns)
            out.append(
                r"\par\needspace{3.5\baselineskip}\vspace{5pt}"
                r"{\setRTL\raggedleft\setlength{\parindent}{0pt}\noindent"
                r"{\titlefont\bfseries\fontsize{13.4pt}{20.5pt}\selectfont\textcolor{darkburgundy}{"
                + rendered
                + r"}}\par}\nopagebreak[4]\vspace{2pt}"
            )
            continue

        m_br = BRANCH_LEAD_RE.match(ln)
        if m_br:
            lead_raw, rest_raw = m_br.group(1), m_br.group(2)
            lead_tex = render_inline_with_footnotes(lead_raw, footnotes_map, emitted_fns)
            rest_tex = render_inline_with_footnotes(rest_raw, footnotes_map, emitted_fns)
            out.append(
                r"\par\needspace{2.2\baselineskip}\noindent\hspace*{0.22cm}"
                r"{\bfseries\textcolor{burgundy}{" + lead_tex + r"}}" + rest_tex + "\n"
            )
            continue

        rendered = render_inline_with_footnotes(ln, footnotes_map, emitted_fns)
        out.append(rendered + "\n")

    emitted_counter[0] += len(emitted_fns)
    return out


def build_preamble_tex() -> str:
    return r"""\documentclass[12pt,twoside,openany]{book}
\XeTeXgenerateactualtext=1

% Standard Encyclopedia Heritage Format: 17 x 24 cm Portrait
\usepackage[
  paperwidth=17cm,
  paperheight=24cm,
  top=2.45cm,
  bottom=2.30cm,
  right=1.85cm,
  left=1.85cm,
  headheight=1.05cm,
  headsep=0.45cm,
  footskip=0.95cm
]{geometry}

\usepackage{xcolor}
\usepackage{tikz}
\usetikzlibrary{shadings}
\usepackage{fancyhdr}
\usepackage{needspace}
\usepackage{perpage}
\MakePerPage{footnote}
\usepackage[many]{tcolorbox}
\usepackage[
  unicode,
  hidelinks,
  hyperfootnotes=false,
  bookmarks=true,
  bookmarksnumbered=false,
  bookmarksopen=true,
  bookmarksopenlevel=1,
  pdftitle={ترتيب قواعد ابن اللحام — القواعد والفوائد الأصولية على ترتيب أبواب مختصر التحرير},
  pdfauthor={إعداد: عبد الله أحمد الحريتي — أصل الكتاب: الإمام ابن اللحام الحنبلي (ت ٨٠٣هـ)},
  pdfsubject={النسخة المعتمدة في قسم تخريج الفروع من الأصول — موسوعة الأصول الحنبلية}
]{hyperref}
\usepackage{bookmark}

% Takhrij Edition Royal Burgundy & Antique Gold Palette
\definecolor{royalburgundy}{HTML}{3B151E}
\definecolor{deepburgundy}{HTML}{240B11}
\definecolor{midburgundy}{HTML}{4E1C28}
\definecolor{burgundy}{HTML}{6B1426}
\definecolor{darkburgundy}{HTML}{4E0D1B}
\definecolor{gold}{HTML}{C9A45C}
\definecolor{darkgold}{HTML}{8A6623}
\definecolor{champagne}{HTML}{EFE0BE}
\definecolor{softgold}{HTML}{E3D0AC}
\definecolor{ivory}{HTML}{FDF9F0}
\definecolor{cream}{HTML}{FAF6EF}
\definecolor{qurangreen}{HTML}{14532D}
\definecolor{inkblack}{HTML}{181818}
\definecolor{mutedgray}{HTML}{3D3D3D}
\definecolor{rulegray}{HTML}{CBBBA0}

% True RTL Arabic Engine + Mashriq Numerals Everywhere
\usepackage{polyglossia}
\setdefaultlanguage[numerals=mashriq]{arabic}

\newfontfamily\arabicfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{Amiri}
\newfontfamily\titlefont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{Amiri Bold}
\newfontfamily\quranfont[Script=Arabic,Scale=1.0,Color=14532D,Mapping=arabicdigits]{Amiri Quran}
\newfontfamily\hdrfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{Amiri}

% Balanced Heritage Book Typography
\renewcommand{\normalsize}{\fontsize{13.0pt}{21.5pt}\selectfont}
\renewcommand{\small}{\fontsize{11.2pt}{17.8pt}\selectfont}
\renewcommand{\footnotesize}{\fontsize{9.8pt}{15.0pt}\selectfont}
\setlength{\parindent}{0.45cm}
\setlength{\parskip}{2.5pt}
\widowpenalty=2500
\clubpenalty=2500
\displaywidowpenalty=2500
\interfootnotelinepenalty=8000
\raggedbottom
\emergencystretch=2.2em
\tolerance=1600

% Inline Helpers
\newcommand{\quran}[1]{{\quranfont #1}}
\newcommand{\fnsep}{\textsuperscript{\hspace{1.2pt}}}

% True-RTL Bottom-of-Page Footnotes with Right-Aligned Gold Rule & Per-Page Numbering (١، ٢، ٣...)
\setlength{\skip\footins}{10.5pt plus 4pt minus 2pt}
\setlength{\footnotesep}{4.0pt}
\makeatletter
\bidi@autofootnoterulefalse
\renewcommand{\footnoterule}{%
  \kern -3pt
  \hbox to \columnwidth{\beginL\hfill{\color{gold}\rule{4.6cm}{0.65pt}}\endL}%
  \kern 4.5pt
}
\renewcommand{\@makefnmark}{%
  \textsuperscript{\textcolor{burgundy}{\fontsize{8.5pt}{10pt}\selectfont(\@thefnmark)}}%
}
\renewcommand{\@makefntext}[1]{%
  \setRTL\noindent\textcolor{burgundy}{\bfseries(\@thefnmark)}\hspace{4pt}{\color{mutedgray}#1}%
}
\makeatother

% Running Headers (Twin Burgundy + Gold Rules, Strictly True RTL, TextWidth = 13.3 cm)
\newcommand{\currentbab}{مقدمة العمل}
\newcommand{\setcurrentbab}[1]{\gdef\currentbab{#1}}
\newcommand{\bookrunningtitle}{ترتيب قواعد ابن اللحام — موسوعة الأصول الحنبلية}

\newcommand{\oddheaderline}{%
  \begin{tikzpicture}[x=1cm,y=1cm,baseline=0pt]
    \draw[gold,line width=0.65pt] (0,0.045) -- (13.3,0.045);
    \draw[burgundy,line width=1.05pt] (0,-0.045) -- (13.3,-0.045);
    \node[anchor=south east,inner sep=0pt,text=burgundy] at (13.3,0.14) {%
      \RL{\hdrfont\bfseries\fontsize{9.2pt}{12pt}\selectfont\currentbab}%
    };
  \end{tikzpicture}%
}

\newcommand{\evenheaderline}{%
  \begin{tikzpicture}[x=1cm,y=1cm,baseline=0pt]
    \draw[gold,line width=0.65pt] (0,0.045) -- (13.3,0.045);
    \draw[burgundy,line width=1.05pt] (0,-0.045) -- (13.3,-0.045);
    \node[anchor=south west,inner sep=0pt,text=burgundy] at (0.0,0.14) {%
      \RL{\hdrfont\bfseries\fontsize{9.2pt}{12pt}\selectfont\bookrunningtitle}%
    };
  \end{tikzpicture}%
}

\newcommand{\footerpagenum}{%
  \textcolor{gold}{—}\hspace{5pt}\textcolor{burgundy}{\hdrfont\bfseries\fontsize{10.2pt}{13pt}\selectfont\thepage}\hspace{5pt}\textcolor{gold}{—}%
}

\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0pt}
\renewcommand{\footrulewidth}{0pt}
\fancyhead[CO]{\oddheaderline}
\fancyhead[CE]{\evenheaderline}
\fancyfoot[C]{\footerpagenum}

\fancypagestyle{plain}{%
  \fancyhf{}
  \renewcommand{\headrulewidth}{0pt}
  \renewcommand{\footrulewidth}{0pt}
  \fancyfoot[C]{\footerpagenum}
}

% Compact Distinguished Bab Header Banner (No Wasted Divider Page, No Repeated Header Above Qaida 1)
\newtcolorbox{babheaderbox}{
  enhanced,
  colback=royalburgundy,
  colframe=gold,
  boxrule=0.9pt,
  borderline={0.45pt}{2.4pt}{gold!70!white},
  arc=3pt,
  top=10pt,
  bottom=10pt,
  right=12pt,
  left=12pt,
  before skip=0pt,
  after skip=10pt,
  breakable=false
}

% Centered Main Qaida Heading Box (Anti-Orphan, Heritage Double Side Accent)
\newtcolorbox{qaidaheaderbox}{
  enhanced,
  colback=cream,
  colframe=gold,
  boxrule=0.6pt,
  borderline east={2.8pt}{0pt}{burgundy},
  borderline west={2.8pt}{0pt}{burgundy},
  arc=2.5pt,
  top=7pt,
  bottom=7pt,
  right=11pt,
  left=11pt,
  before skip=6pt,
  after skip=8pt,
  breakable=false
}

% Subtle Ornamental Divider Between Consecutive Qaidas Inside the Same Bab
\newcommand{\secdivider}{%
  \par
  \ifdim\pagegoal<\maxdimen
    \ifdim\pagetotal>2.8cm
      \ifdim\dimexpr\pagegoal-\pagetotal\relax>3.6cm
        \vspace{7pt}\begin{center}%
          \begin{tikzpicture}[x=1cm,y=1cm]
            \draw[gold,line width=0.55pt] (-2.3,0) -- (-0.45,0);
            \draw[gold,line width=0.55pt] (0.45,0) -- (2.3,0);
            \fill[burgundy] (0,0.085) -- (0.085,0) -- (0,-0.085) -- (-0.085,0) -- cycle;
            \fill[gold] (-0.25,0.055) -- (-0.195,0) -- (-0.25,-0.055) -- (-0.305,0) -- cycle;
            \fill[gold] (0.25,0.055) -- (0.305,0) -- (0.25,-0.055) -- (0.195,0) -- cycle;
          \end{tikzpicture}%
        \end{center}\vspace{4pt}%
      \fi
    \fi
  \fi
}

% End-of-Book Hierarchical Index Helpers (True RTL Dotted Leaders, Clickable Links)
\newcommand{\tocmainrow}[2]{%
  \par\needspace{3.2\baselineskip}\vspace{6pt}%
  {\setRTL\setlength{\parindent}{0pt}\noindent
    \hyperref[#1]{\titlefont\bfseries\fontsize{12.6pt}{19.5pt}\selectfont\textcolor{burgundy}{#2}}%
    \nobreak\hspace{5pt}\textcolor{gold}{\dotfill}\nobreak\hspace{5pt}%
    \mbox{\hyperref[#1]{\titlefont\bfseries\fontsize{12.0pt}{19.5pt}\selectfont\textcolor{burgundy}{\pageref{#1}}}}%
    \par}\nopagebreak[4]\vspace{2.5pt}%
}

\newcommand{\tocsubrow}[2]{%
  {\setRTL\interlinepenalty=10000\clubpenalty=10000\widowpenalty=10000
    \setlength{\parindent}{0pt}\setlength{\rightskip}{0.55cm}\noindent
    \hyperref[#1]{\fontsize{10.9pt}{17.2pt}\selectfont\textcolor{inkblack}{#2}}%
    \nobreak\hspace{4pt}\textcolor{rulegray}{\dotfill}\nobreak\hspace{4pt}%
    \mbox{\hyperref[#1]{\bfseries\fontsize{10.8pt}{17.2pt}\selectfont\textcolor{burgundy}{\pageref{#1}}}}%
    \par}\vspace{1.6pt}%
}
"""


def build_covers_tex() -> list[str]:
    """
    Page 1: Full-Bleed Royal Burgundy & Gold Colored Outer Book Cover (zero white margins, zero date).
    Page 2: Clean White Interior Title Page matching metadata (zero date).
    """
    return [
        r"\begin{document}",
        r"\normalsize",
        r"\color{inkblack}",
        # =====================================================================
        # PAGE 1: FULL-BLEED ROYAL BURGUNDY & GOLD OUTER COVER (NO WHITE MARGINS)
        # =====================================================================
        r"\newgeometry{top=2.1cm,bottom=2.1cm,left=2.1cm,right=2.1cm}",
        r"\thispagestyle{empty}",
        r"\pdfbookmark[0]{الغلاف}{bm-cover}",
        r"\begin{tikzpicture}[remember picture,overlay]",
        r"  % Full-Bleed Royal Dark Burgundy Gradient (#3B151E -> #240B11) across entire paper",
        r"  \shade[top color=midburgundy,bottom color=deepburgundy,middle color=royalburgundy]"
        r"    (current page.south west) rectangle (current page.north east);",
        r"  % Subtle Central Radial Halo behind Main Title",
        r"  \fill[midburgundy,opacity=0.35] ([yshift=1.4cm]current page.center) ellipse (6.2cm and 4.2cm);",
        r"  % Outer Antique Gold Geometric Frame (#C9A45C)",
        r"  \draw[gold,line width=1.9pt,rounded corners=3pt]"
        r"    ([xshift=0.95cm,yshift=0.95cm]current page.south west) rectangle ([xshift=-0.95cm,yshift=-0.95cm]current page.north east);",
        r"  % Inner Double Gold Filigree Hairline",
        r"  \draw[gold!75!white,line width=0.65pt,rounded corners=2pt]"
        r"    ([xshift=1.18cm,yshift=1.18cm]current page.south west) rectangle ([xshift=-1.18cm,yshift=-1.18cm]current page.north east);",
        r"  \draw[gold!40!royalburgundy,line width=0.45pt]"
        r"    ([xshift=1.35cm,yshift=1.35cm]current page.south west) rectangle ([xshift=-1.35cm,yshift=-1.35cm]current page.north east);",
        r"  % Serene Geometric Corner Medallions",
        r"  \foreach \corner/\dx/\dy in {south west/1.18cm/1.18cm, south east/-1.18cm/1.18cm, north west/1.18cm/-1.18cm, north east/-1.18cm/-1.18cm} {",
        r"    \draw[gold,line width=0.8pt,fill=royalburgundy] ([xshift=\dx,yshift=\dy]current page.\corner) ++(0,0.28cm) -- ++(0.28cm,-0.28cm) -- ++(-0.28cm,-0.28cm) -- ++(-0.28cm,0.28cm) -- cycle;",
        r"    \fill[gold] ([xshift=\dx,yshift=\dy]current page.\corner) ++(0,0.12cm) -- ++(0.12cm,-0.12cm) -- ++(-0.12cm,-0.12cm) -- ++(-0.12cm,0.12cm) -- cycle;",
        r"  }",
        r"  % Top and Bottom Center Crest Diamonds",
        r"  \foreach \side/\dy in {north/-1.18cm, south/1.18cm} {",
        r"    \fill[gold] ([yshift=\dy]current page.\side) ++(0,0.17cm) -- ++(0.17cm,-0.17cm) -- ++(-0.17cm,-0.17cm) -- ++(-0.17cm,0.17cm) -- cycle;",
        r"    \fill[gold!75!white] ([xshift=-0.42cm,yshift=\dy]current page.\side) ++(0,0.08cm) -- ++(0.08cm,-0.08cm) -- ++(-0.08cm,-0.08cm) -- ++(-0.08cm,0.08cm) -- cycle;",
        r"    \fill[gold!75!white] ([xshift=0.42cm,yshift=\dy]current page.\side) ++(0,0.08cm) -- ++(0.08cm,-0.08cm) -- ++(-0.08cm,-0.08cm) -- ++(-0.08cm,0.08cm) -- cycle;",
        r"  }",
        r"\end{tikzpicture}",
        r"\begin{center}",
        r"  \vspace*{0.85cm}",
        r"  \begin{minipage}{11.8cm}\setRTL\centering",
        r"    {\titlefont\bfseries\fontsize{13.0pt}{21pt}\selectfont\textcolor{champagne}{موسوعة الأصول الحنبلية — قسم تخريج الفروع من الأصول}}",
        r"  \end{minipage}\par",
        r"  \vspace{12pt}",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[gold,line width=0.8pt] (-3.8,0) -- (-0.40,0);",
        r"    \draw[gold,line width=0.8pt] (0.40,0) -- (3.8,0);",
        r"    \fill[gold] (0,0.11) -- (0.11,0) -- (0,-0.11) -- (-0.11,0) -- cycle;",
        r"  \end{tikzpicture}\par",
        r"  \vspace{3.1cm}",
        r"  {\titlefont\bfseries\fontsize{35pt}{50pt}\selectfont\textcolor{ivory}{ترتيب قواعد ابن اللحام}}\par",
        r"  \vspace{18pt}",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[gold,line width=1.15pt] (-4.6,0.06) -- (4.6,0.06);",
        r"    \draw[champagne!70!gold,line width=0.55pt] (-4.6,-0.06) -- (4.6,-0.06);",
        r"  \end{tikzpicture}\par",
        r"  \vspace{20pt}",
        r"  \begin{minipage}{11.4cm}\setRTL\centering",
        r"    {\titlefont\bfseries\fontsize{15.2pt}{26pt}\selectfont\textcolor{champagne}{القواعد والفوائد الأصولية على ترتيب أبواب مختصر التحرير — النسخة المعتمدة في الموسوعة}}",
        r"  \end{minipage}\par",
        r"  \vfill",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[gold,line width=0.75pt] (-3.6,0) -- (-0.28,0);",
        r"    \draw[gold,line width=0.75pt] (0.28,0) -- (3.6,0);",
        r"    \fill[gold] (0,0.085) -- (0.085,0) -- (0,-0.085) -- (-0.085,0) -- cycle;",
        r"  \end{tikzpicture}\par",
        r"  \vspace{14pt}",
        r"  {\titlefont\bfseries\fontsize{16.0pt}{24pt}\selectfont\textcolor{ivory}{إعداد: عبد الله أحمد الحريتي}}\par",
        r"  \vspace*{0.95cm}",
        r"\end{center}",
        r"\clearpage",
        # =====================================================================
        # PAGE 2: CLEAN WHITE INTERIOR TITLE PAGE (الغلاف الورقي الداخلي — NO DATE)
        # =====================================================================
        r"\thispagestyle{empty}",
        r"\pdfbookmark[0]{صفحة العنوان}{bm-title}",
        r"\begin{tikzpicture}[remember picture,overlay]",
        r"  \draw[royalburgundy,line width=1.6pt,rounded corners=2.5pt]"
        r"    ([xshift=1.20cm,yshift=1.20cm]current page.south west) rectangle ([xshift=-1.20cm,yshift=-1.20cm]current page.north east);",
        r"  \draw[gold,line width=0.75pt,rounded corners=1.8pt]"
        r"    ([xshift=1.38cm,yshift=1.38cm]current page.south west) rectangle ([xshift=-1.38cm,yshift=-1.38cm]current page.north east);",
        r"\end{tikzpicture}",
        r"\begin{center}",
        r"  \vspace*{0.85cm}",
        r"  \begin{minipage}{11.8cm}\setRTL\centering",
        r"    {\titlefont\bfseries\fontsize{12.8pt}{20pt}\selectfont\textcolor{royalburgundy}{موسوعة الأصول الحنبلية — قسم تخريج الفروع من الأصول}}",
        r"  \end{minipage}\par",
        r"  \vspace{10pt}",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[gold,line width=0.75pt] (-3.4,0) -- (-0.34,0);",
        r"    \draw[gold,line width=0.75pt] (0.34,0) -- (3.4,0);",
        r"    \fill[royalburgundy] (0,0.095) -- (0.095,0) -- (0,-0.095) -- (-0.095,0) -- cycle;",
        r"  \end{tikzpicture}\par",
        r"  \vspace{2.35cm}",
        r"  {\titlefont\bfseries\fontsize{32pt}{46pt}\selectfont\textcolor{royalburgundy}{ترتيب قواعد ابن اللحام}}\par",
        r"  \vspace{16pt}",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[royalburgundy,line width=1.1pt] (-4.4,0.055) -- (4.4,0.055);",
        r"    \draw[gold,line width=0.75pt] (-4.4,-0.055) -- (4.4,-0.055);",
        r"  \end{tikzpicture}\par",
        r"  \vspace{18pt}",
        r"  \begin{minipage}{11.4cm}\setRTL\centering",
        r"    {\titlefont\bfseries\fontsize{14.8pt}{25pt}\selectfont\textcolor{darkburgundy}{القواعد والفوائد الأصولية على ترتيب أبواب مختصر التحرير — النسخة المعتمدة في الموسوعة}}",
        r"  \end{minipage}\par",
        r"  \vspace{1.65cm}",
        r"  \begin{minipage}{11.0cm}\setRTL\centering",
        r"    {\fontsize{12.2pt}{20pt}\selectfont\textcolor{mutedgray}{أصل الكتاب للإمام الأصولي الفقيه}}\\[4pt]",
        r"    {\titlefont\bfseries\fontsize{13.8pt}{22pt}\selectfont\textcolor{inkblack}{أبي الحسن علاء الدين علي بن محمد بن عباس البعلي الحنبلي}}\\[3pt]",
        r"    {\fontsize{12.0pt}{19pt}\selectfont\textcolor{mutedgray}{المعروف بابن اللحّام (ت ٨٠٣هـ)}}",
        r"  \end{minipage}\par",
        r"  \vfill",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[gold,line width=0.7pt] (-3.4,0) -- (3.4,0);",
        r"  \end{tikzpicture}\par",
        r"  \vspace{12pt}",
        r"  {\titlefont\bfseries\fontsize{15.5pt}{23pt}\selectfont\textcolor{inkblack}{إعداد: عبد الله أحمد الحريتي}}\par",
        r"  \vspace*{0.85cm}",
        r"\end{center}",
        r"\clearpage",
        r"\restoregeometry",
    ]


def build_work_intro_tex() -> list[str]:
    """
    «مقدمة العمل» directly following the interior title page (Pages 3-4):
    Centered title, sober scholarly prose + right-aligned numbered points (ZERO tables).
    """
    out = [
        r"\setcurrentbab{مقدمة العمل}",
        r"\thispagestyle{plain}",
        r"\phantomsection",
        r"\label{sec-work-intro}",
        r"\pdfbookmark[0]{مقدمة العمل}{bm-work-intro}",
        r"{\fontsize{12.3pt}{19.6pt}\selectfont\setlength{\parskip}{1.8pt}",
        r"\vspace*{0.05cm}",
        r"\begin{center}",
        r"  {\titlefont\bfseries\fontsize{21pt}{30pt}\selectfont\textcolor{burgundy}{مقدمة العمل}}\par",
        r"  \vspace{6pt}",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[gold,line width=0.75pt] (-3.0,0) -- (-0.32,0);",
        r"    \draw[gold,line width=0.75pt] (0.32,0) -- (3.0,0);",
        r"    \fill[burgundy] (0,0.09) -- (0.09,0) -- (0,-0.09) -- (-0.09,0) -- cycle;",
        r"  \end{tikzpicture}",
        r"\end{center}",
        r"\vspace{0.20cm}",
    ]

    opening_paras = [
        "الحمد لله ربِّ العالمين، الذي أحكم أصول شريعته، ويسَّر لطالب الفقه سبيل الاستنباط والتخريج، والصلاة والسلام على نبينا محمدٍ المبعوث بجوامع الكلم، وعلى آله وأصحابه أئمة الهدى ومصابيح الدجى، ومن تبعهم بإحسانٍ إلى يوم الدين.",
        "أما بعد؛ فإنّ من أجلِّ ما يُثمرُ في نفس المشتغل بأصول الفقه الحنبلي أن يرى القاعدة الأصولية حيّةً جاريةً في فروع المذهب وتطبيقاته الفقهية، وقد كان كتاب «القواعد والفوائد الأصولية وما يتعلق بها من الأحكام الفرعية» للإمام الأصولي الفقيه أبي الحسن علاء الدين علي بن محمد بن عباس البعلي الحنبلي المعروف بابن اللحّام (ت ٨٠٣هـ) رحمه الله، من أنفس ما صُنِّف في هذا الباب وأجمعِه لربط الأصول الحنبلية بفروعها المذهبية.",
        "وهذه النسخة الموسومة بـ«ترتيب قواعد ابن اللحام» هي النسخة المعتمدة في قسم «تخريج الفروع من الأصول» ضمن «موسوعة الأصول الحنبلية»؛ أُخرجت لتكون مرجعاً مقروءاً ومطبوعاً يجمع بين أمانة النص العلمي وسهولة الوصول الموضوعي إلى كل قاعدةٍ في بابها الأصولي.",
    ]
    for p in opening_paras:
        out.append(tex_inline(p) + "\n")

    out.append(
        r"\par\needspace{4\baselineskip}\vspace{4pt}"
        r"{\setRTL\raggedleft\setlength{\parindent}{0pt}\noindent"
        r"{\titlefont\bfseries\fontsize{13.8pt}{20.5pt}\selectfont\textcolor{burgundy}{منهج العمل في هذه النسخة}}\par}\nopagebreak[4]\vspace{2pt}"
    )

    out.append(tex_inline("قام إعداد هذه النسخة وإخراجها على أربعة ضوابط منهجية واضحة:") + "\n")

    numbered_items = [
        (
            "١ - الترتيب الموضوعي على أبواب «مختصر التحرير»:",
            "أُعيد ترتيب مادة الكتاب — وهي ستٌّ وستّون قاعدةً أصوليةً مع فصولها وفوائدها الملحقة — ترتيباً موضوعياً منضبطاً على الأبواب التسعة لمتن «مختصر التحرير» للإمام تقي الدين ابن النجار الفتوحي الحنبلي (ت ٩٧٢هـ) المعتمد في «موسوعة الأصول الحنبلية»؛ فتبدأ بالمقدمات الأصولية وحدّ الفقه، ثم المباحث اللغوية وتفسير الحروف، ثم مقدمات الأحكام والتكليف وعوارض الأهلية، ثم الأحكام التكليفية والوضعية، ثم الأدلة الشرعية من الكتاب والإجماع، ثم الأمر والنهي، ثم العام والخاص والتخصيص والاستثناء، ثم المطلق والمقيد والمفهوم والنسخ، وتُختم بالفوائد الفقهية والتخريجية الملحقة؛ ليسهل استحضار كل قاعدةٍ وتخريجاتها الفقهية في بابها الأصولي مباشرةً.",
        ),
        (
            "٢ - تجريد الإصدار لمتن القواعد والفوائد وتنقية النص:",
            "قُصر هذا الإصدار على متن القواعد والفصول والفوائد الملحقة؛ فاستُبعدت منه مقدمة المؤلف ابن اللحّام، ومقدمة دراسة المحققين، وفهارس الطبعة الورقية؛ كما نُقّي النص تنقيةً تامةً من شواغل أرقام الصفحات الجانبية المطبوعة ومن رموز ومعقوفات مقابلات النسخ الخطية، مع تمييز الآيات القرآنية الكريمة بخطِّ المصحف ولونٍ هادئٍ يريح النظر.",
        ),
        (
            "٣ - منهج اختصار الحواشي العلمية:",
            "اختُصرت الحواشي في هذه النسخة اختصاراً منهجياً مقصوداً تيسيراً للمطالعة وتخفيفاً لحجم الكتاب؛ فاقتُصر فيها على توثيق النصوص المنقولة والآيات وتخريج الأحاديث باقتضاب، وبيان الصحيح المعتمد في المذهب، والاكتفاء بكتابين أو ثلاثةٍ على الأكثر من المصادر الأصولية المعتمدة عند الحنابلة ومن كتب المتأخرين المعتمدة في الفقه الحنبلي (كشرح منتهى الإرادات وكشاف القناع والإنصاف)، مع حذف فروق النسخ الخطية وأرقام أوراق المخطوطات وتراجم الأعلام والشروح اللغوية والاستطرادات، وترقيم الحواشي المتبقية أسفل كل صفحة ترقيماً متجدداً نظيفاً. ومن أراد الهوامش الكاملة (بما فيها فروق النسخ الخطية وتراجم الأعلام واستيعاب المصادر) فليرجع إلى النسخة التفاعلية الكاملة في موقع «موسوعة الأصول الحنبلية» أو إلى أصل الكتاب المطبوع.",
        ),
        (
            "٤ - الفهرس الختامي والإشارات المرجعية:",
            "ذُيِّل الكتاب في آخره بفهرس موضوعاتٍ هرميٍّ مفصّل يجمع مقدمة العمل والأبواب الموضوعية التسعة وقواعد كل باب وفوائده بأرقام صفحاتها الدقيقة في هذه النسخة، مقروناً بإشاراتٍ مرجعية إلكترونية مطابقة لتيسير التصفح والمراجعة.",
        ),
    ]

    for lead, body in numbered_items:
        out.append(
            r"\par\needspace{3\baselineskip}\vspace{1.2pt}"
            r"{\setRTL\setlength{\parindent}{0pt}\setlength{\rightskip}{0.28cm}\noindent"
            r"{\titlefont\bfseries\textcolor{burgundy}{" + tex_inline(lead) + r"}} "
            + tex_inline(body)
            + r"\par}"
        )

    closing_para = (
        "ونسأل الله العليّ القدير أن يجعل هذا العمل خالصاً لوجهه الكريم، وأن ينفع به طلبة العلم والباحثين في أصول الفقه الحنبلي وتخريج الفروع على الأصول، وأن يجزي الإمام ابن اللحّام وعلماء المذهب خير الجزاء؛ وصلى الله وسلم وبارك على نبينا محمد وعلى آله وصحبه أجمعين."
    )
    out.append(r"\par\vspace{4pt}" + tex_inline(closing_para) + "\n")

    out.extend([
        r"\par\vspace{0.32cm}\noindent\hfill"
        r"\begin{minipage}{5.8cm}\setRTL\centering",
        r"  {\fontsize{11.5pt}{16.5pt}\selectfont\textcolor{mutedgray}{إعداد}}\\[1pt]",
        r"  {\titlefont\bfseries\fontsize{13.8pt}{19.5pt}\selectfont\textcolor{burgundy}{عبد الله أحمد الحريتي}}\\[1pt]",
        r"  {\fontsize{10.5pt}{15pt}\selectfont\textcolor{darkgold}{موسوعة الأصول الحنبلية}}",
        r"\end{minipage}\par",
        r"}",
        r"\clearpage",
    ])
    return out


def build_bab_header_tex(th: dict[str, Any]) -> list[str]:
    """
    Distinguished Compact Bab Opening Banner at top of a clean new page (\thispagestyle{plain}),
    followed immediately by the first Qaida of that Bab on the SAME page — zero wasted divider
    pages and zero repeated Bab title above the first Qaida!
    """
    order = th["order"]
    bab_ord = BAB_ORDINALS.get(order, f"الباب {to_ar_num(order)}")
    bab_title = th["title"]
    bab_sub = th.get("subtitle", "")
    full_label = f"{bab_ord}: {bab_title}"
    bab_lbl = f"bab-{order}"

    out = [
        r"\clearpage",
        r"\thispagestyle{plain}",
        r"\setcurrentbab{" + tex_esc(full_label) + r"}",
        r"\phantomsection",
        rf"\label{{{bab_lbl}}}",
        rf"\pdfbookmark[0]{{{bookmark_esc(full_label)}}}{{bm-{bab_lbl}}}",
        r"\begin{babheaderbox}",
        r"  \setRTL\centering",
        r"  {\titlefont\bfseries\fontsize{11.5pt}{17pt}\selectfont\textcolor{gold}{" + tex_esc(bab_ord) + r"}}\\[3pt]",
        r"  {\titlefont\bfseries\fontsize{18.5pt}{28pt}\selectfont\textcolor{ivory}{" + tex_esc(bab_title) + r"}}",
    ]
    if bab_sub:
        out.append(
            r"\\[4pt]{\fontsize{10.2pt}{15.5pt}\selectfont\textcolor{champagne}{" + tex_inline(bab_sub) + r"}}"
        )
    out.append(r"\end{babheaderbox}")
    out.append(r"\nopagebreak[4]")
    return out


def build_end_toc_tex(
    themes: list[dict[str, Any]],
    sections_by_id: dict[str, dict[str, Any]],
) -> list[str]:
    out = [
        r"\clearpage",
        r"\setcurrentbab{فهرس الموضوعات}",
        r"\thispagestyle{plain}",
        r"\phantomsection",
        r"\label{sec-end-toc}",
        r"\pdfbookmark[0]{فهرس الموضوعات}{bm-end-toc}",
        r"\vspace*{0.1cm}",
        r"\begin{center}",
        r"  {\titlefont\bfseries\fontsize{22pt}{32pt}\selectfont\textcolor{burgundy}{فهرس الموضوعات}}\par",
        r"  \vspace{6pt}",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[gold,line width=0.75pt] (-3.2,0) -- (-0.32,0);",
        r"    \draw[gold,line width=0.75pt] (0.32,0) -- (3.2,0);",
        r"    \fill[burgundy] (0,0.09) -- (0.09,0) -- (0,-0.09) -- (-0.09,0) -- cycle;",
        r"  \end{tikzpicture}",
        r"\end{center}",
        r"\vspace{0.35cm}",
        r"\tocmainrow{sec-work-intro}{مقدمة العمل}",
    ]

    for th in themes:
        order = th["order"]
        bab_ord = BAB_ORDINALS.get(order, f"الباب {to_ar_num(order)}")
        full_label = f"{bab_ord}: {th['title']}"
        out.append(rf"\tocmainrow{{bab-{order}}}{{{tex_esc(full_label)}}}")
        for sid in th["section_ids"]:
            sec = sections_by_id[sid]
            label_id = "sec-" + re.sub(r"[^a-zA-Z0-9_-]", "-", sid)
            out.append(rf"\tocsubrow{{{label_id}}}{{{tex_esc(sec['title'])}}}")

    out.append(r"\end{document}")
    return out


def analyze_xelatex_log(log_text: str) -> dict[str, Any]:
    undef_refs = re.findall(r"(?i)LaTeX Warning:.*(?:undefined|Reference `.*' on page.*undefined|There were undefined references)", log_text)
    rerun_warns = re.findall(r"(?i)LaTeX Warning:.*Rerun to get.*", log_text)
    rtl_warns = re.findall(r"(?i)(?:bidi|polyglossia).*Warning.*|.*direction.*Warning.*", log_text)
    missing_chars = re.findall(r"Missing character:.*", log_text)
    return {
        "undefined_refs": undef_refs,
        "rerun_warnings": rerun_warns,
        "rtl_warnings": rtl_warns,
        "missing_chars": missing_chars,
    }


def compile_pdf(tex_source: str, out_pdf: Path, keep_temp_dir: Path | None = None) -> dict[str, Any]:
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    tmp_ctx = None
    if keep_temp_dir is not None:
        keep_temp_dir.mkdir(parents=True, exist_ok=True)
        work_dir = keep_temp_dir
    else:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="tartib_lahham_xe_")
        work_dir = Path(tmp_ctx.name)

    try:
        tex_name = "tartib_qawaid_ibn_lahham.tex"
        tex_path = work_dir / tex_name
        tex_path.write_text(tex_source, encoding="utf-8")
        print(f"Wrote XeLaTeX source -> {tex_path} ({tex_path.stat().st_size / 1024:.1f} KB)")

        last_log = ""
        diag: dict[str, Any] = {}
        max_passes = 4
        for pass_num in range(1, max_passes + 1):
            t0 = time.time()
            print(f"Compiling XeLaTeX pass {pass_num} (min 3, max {max_passes})...")
            proc = subprocess.run(
                ["xelatex", "-interaction=nonstopmode", "-halt-on-error", tex_name],
                cwd=str(work_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            dt = time.time() - t0
            if proc.returncode != 0:
                tail = "\n".join(proc.stdout.splitlines()[-50:])
                raise RuntimeError(f"XeLaTeX failed on pass {pass_num} ({dt:.1f}s):\n{tail}")
            log_file = work_dir / "tartib_qawaid_ibn_lahham.log"
            last_log = log_file.read_text(encoding="utf-8", errors="replace") if log_file.exists() else proc.stdout
            diag = analyze_xelatex_log(last_log)
            print(
                f"  Pass {pass_num} succeeded in {dt:.1f}s "
                f"(undef={len(diag['undefined_refs'])}, rerun={len(diag['rerun_warnings'])}, rtl={len(diag['rtl_warnings'])})"
            )
            if pass_num >= 3 and not diag["undefined_refs"] and not diag["rerun_warnings"]:
                break

        built_pdf = work_dir / "tartib_qawaid_ibn_lahham.pdf"
        if not built_pdf.exists():
            raise RuntimeError("XeLaTeX completed but produced no PDF file.")

        shutil.copy2(built_pdf, out_pdf)

        page_count = None
        if shutil.which("pdfinfo"):
            info = subprocess.run(
                ["pdfinfo", str(out_pdf)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            m_pg = re.search(r"^Pages:\s+(\d+)", info.stdout, re.MULTILINE)
            if m_pg:
                page_count = int(m_pg.group(1))

        size_mb = out_pdf.stat().st_size / (1024 * 1024)
        print(f"PDF exported -> {out_pdf} ({size_mb:.2f} MB, pages={page_count})")
        print(
            f"Final pass diagnostics: undefined_refs={len(diag['undefined_refs'])}, "
            f"rerun_warnings={len(diag['rerun_warnings'])}, "
            f"rtl_warnings={len(diag['rtl_warnings'])}, "
            f"missing_chars={len(diag['missing_chars'])}"
        )
        return {"pages": page_count, "size_mb": size_mb, **diag}
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="تصدير كتاب «ترتيب قواعد ابن اللحام» بصيغة PDF عبر XeLaTeX بمحاذاة عربية أصيلة."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT_PDF,
        help=f"مسار ملف PDF الناتج (الافتراضي: {DEFAULT_OUT_PDF})",
    )
    parser.add_argument(
        "--keep-temp-dir",
        type=Path,
        default=None,
        help="اختياري: حفظ ملفات LaTeX المؤقتة في مجلد محدد لأغراض الفحص.",
    )
    args = parser.parse_args()

    themes, sections_by_id = load_purified_themes_and_sections()
    fn_stats = filter_and_condense_footnotes(sections_by_id)
    ordered_sids = [sid for th in themes for sid in th["section_ids"]]

    print(
        f"Loaded purified Qawaid Ibn al-Lahham (excl. author intro): "
        f"{len(themes)} themes, {len(ordered_sids)} sections."
    )
    print(
        f"Footnote condensation: {fn_stats['raw_footnotes']} -> {fn_stats['kept_footnotes']} footnotes "
        f"(-{(1 - fn_stats['kept_footnotes'] / max(1, fn_stats['raw_footnotes'])) * 100:.1f}%) | "
        f"{fn_stats['raw_chars']:,} -> {fn_stats['kept_chars']:,} chars "
        f"(-{(1 - fn_stats['kept_chars'] / max(1, fn_stats['raw_chars'])) * 100:.1f}%)"
    )

    parts: list[str] = [build_preamble_tex()]
    parts.extend(build_covers_tex())
    parts.extend(build_work_intro_tex())

    emitted_counter = [0]
    for th in themes:
        parts.extend(build_bab_header_tex(th))
        bab_secs = [sections_by_id[sid] for sid in th["section_ids"]]
        for idx, sec in enumerate(bab_secs):
            parts.extend(render_section_tex(sec, is_first_in_bab=(idx == 0), emitted_counter=emitted_counter))

    parts.extend(build_end_toc_tex(themes, sections_by_id))

    print(f"Emitted footnotes in TeX (after deduplication): {emitted_counter[0]}")
    tex_source = "\n".join(parts) + "\n"
    diag = compile_pdf(tex_source, args.out.resolve(), keep_temp_dir=args.keep_temp_dir)

    if diag["undefined_refs"] or diag["rtl_warnings"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
