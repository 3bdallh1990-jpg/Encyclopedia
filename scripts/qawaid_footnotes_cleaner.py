#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
محرك تصفية واختصار الحواشي الموحّد لكتاب «القواعد والفوائد الأصولية» لابن اللحّام (ت ٨٠٣هـ)
— مُشترَك بين القارئ التفاعلي في الموقع (web_chunks) ونسخة الكتاب المطبوعة (PDF).

الضوابط المعتمدة:
1. الحذف الكامل:
   - جميع فروق ومقابلات النسخ الخطية وأرقام أوراق وألواح المخطوطات والتنبيهات الطباعية على الرشد
     (مع استبقاء التنبيه الجوهري الوحيد على بياض الصفحات في آخر القاعدة ٣٧).
   - جميع تراجم الأعلام ومصادر التراجم والتعريفات بالكتب (اكتفاءً بقسم «الأعلام والمصادر» في الموسوعة).
   - جميع تعريفات المصطلحات الأصولية والكلامية والمداخل اللغوية المعجمية والاستطرادات العامة
     (اكتفاءً بقسم «المصطلحات» في الموسوعة).
2. الإبقاء الموجز والاختصار المركّز:
   - عزو الآيات القرآنية والقراءات المؤثرة، والعزو المباشر للنصوص المقتبسة بحروفها في المتن،
     والتنبيه الجوهري على انقطاع آخر القاعدة ٣٧ في الأصل المصور.
   - تحرير المعتمد في المذهب («الصحيح من المذهب / المعتمد») مع اختصار المصادر الفقهية في كتابين أو
     ثلاثة على الأكثر بتقديم كتب المتأخرين المعتمدة عند الحنابلة:
     (شرح منتهى الإرادات، كشاف القناع، الإنصاف، ثم منتهى الإرادات، الإقناع، الروض المربع، المبدع، الفروع).
   - توثيق المسائل الأصولية في كتابين أو ثلاثة من أمهات أصول الحنابلة أولاً:
     (شرح الكوكب المنير، التحبير، مختصر التحرير، مختصر ابن اللحام، روضة الناظر، شرح مختصر الروضة،
      العدة، التمهيد، المسودة) مع توثيق القول المنسوب لعالم من غير الحنابلة من مصدره المباشر.
   - تخريج الأحاديث والآثار في مصدر أو مصدرين أصليين مع بيان الدرجة باقتضاب.
   - فكّ الأسماء والكنى المشتركة عند اللبس فقط (مثل: أبو بكر، إسحاق، أبو الفرج) بعبارة تعيين خاطفة
     لا تتجاوز أربع كلمات دون ترجمة ولا مصادر.
"""

from __future__ import annotations

import re

# التنبيه الجوهري الوحيد المستثنى من حذف التنبيهات الطباعية (انقطاع آخر القاعدة ٣٧)
QAIDA37_GAP_NOTICE_RE = re.compile(r"بياض\s+(?:ثلاث\s+صفحات|الصفحات\s+٤٩٨)")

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
    r"(?:تقدمت|سبقت|سبق|تقدم)\s+(?:ترجمته|التعريف\s+ب)|المتقدمة\s+ترجمته|"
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

# Priority order: Late relied-upon Hanbali Fiqh books FIRST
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

# Priority order: Hanbali Usul books FIRST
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

# فكّ الأسماء والكنى المشتركة عند اللبس فقط بعبارة تعيين خاطفة (≤ ٤ كلمات، بلا ترجمة ولا مصادر)
AMBIGUOUS_NAME_HEAD_RE = re.compile(r"^(?:أبو\s+بكر|إسحاق|أبو\s+الفرج)\s*[:：]\s*(.+)$", re.DOTALL)


def _disambiguate_shared_kunya(text: str) -> str | None:
    """Return a concise <=4-word disambiguation ONLY for genuinely ambiguous bare kunyas/names."""
    m = AMBIGUOUS_NAME_HEAD_RE.match(text.strip())
    if not m:
        return None
    body = m.group(1)
    if "الباقلاني" in body:
        return "المراد به هنا: القاضي الباقلاني."
    if "غلام الخلال" in body or "عبد العزيز بن جعفر" in body:
        return "المراد به هنا: غلام الخلال."
    if "راهويه" in body or "مخلد" in body:
        return "المراد به هنا: إسحاق بن راهويه."
    if "الكوسج" in body or "إسحاق بن منصور" in body:
        return "المراد به هنا: إسحاق الكوسج."
    if "هانئ" in body or "هانىء" in body:
        return "المراد به هنا: إسحاق بن هانئ."
    if "الشيرازي" in body:
        return "المراد به هنا: أبو الفرج الشيرازي."
    if "ابن الجوزي" in body:
        return "المراد به هنا: ابن الجوزي."
    if "بن أبي عمر" in body:
        return "المراد به هنا: ابن أبي عمر."
    if "المالكي" in body:
        return "المراد به هنا: أبو الفرج المالكي."
    return None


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
        if re.match(r"^\s*(?:قلت|أقول)\s*[:：]", sent):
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
    Unified footnote cleaner & condenser shared by both the interactive web chunks
    and the printed PDF book. Idempotent if run more than once.
    """
    t = str(raw_text or "").strip()
    if not t:
        return None

    # 1. Preserve the essential Qaida 37 blank-pages notice verbatim
    if QAIDA37_GAP_NOTICE_RE.search(t):
        return "تنبيه: انقطع الكلام في هذا الموضع لبياض ثلاث صفحات في النسخة المصوّرة من الأصل المطبوع."

    # 2. Preserve already-condensed short shared-kunya disambiguation (idempotency)
    if t.startswith("المراد به هنا:") and len(t) <= 60:
        return t

    # 3. Disambiguate bare shared kunya/name (<= 4 words, zero biography)
    disambig = _disambiguate_shared_kunya(t)
    if disambig:
        return disambig

    # 4. Drop pure stale pointers
    if STALE_POINTER_RE.match(t) and not MUATAMAD_RE.search(t):
        return None

    paras = [p.strip() for p in t.splitlines() if p.strip()]
    kept_parts: list[str] = []
    citation_buckets: list[str] = []

    for p in paras:
        if p.startswith("(") and BIO_SOURCES_RE.search(p):
            continue
        if re.match(
            r"^(?:قلت\s*[:：]|أقول\s*[:：]|أظن\s+المؤلف|وهناك\s+كتب|وكتاب\s+[^\n:]{2,35}\s+لعالمين|"
            r"أولهما\s*[:：]|ثانيهما\s*[:：]|ثالثهما\s*[:：]|والفنون\s+لأبي|والروضة\s*[:：]|والانتصار\s*[:：]|"
            r"والمقنع\s*[:：]|ومن\s+هذه\s+المسائل|اختلف\s+العلماء\s+في\s+حد|بأن\s+يقال\s*[:：])",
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

            # Preserve concise branch clarification when preventing ambiguity (e.g. "المقصود بهذه المسألة: ...")
            if re.match(r"^المقصود\s+بهذه\s+المسألة\s*[:：]", s) and len(s) <= 220:
                kept_parts.append(s if s.endswith(".") else s + ".")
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
