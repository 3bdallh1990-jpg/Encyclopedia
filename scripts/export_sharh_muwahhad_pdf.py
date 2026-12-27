#!/usr/bin/env python3
r"""
Multi-Volume Print-Ready PDF Exporter (XeLaTeX Arabic Publishing Engine) for:
  «الشَّرْحُ المُوَحَّدُ — الشَّرْحُ الكَبِيرُ عَلَى مُخْتَصَرِ التَّحْرِيرِ»
  إعداد: عبد الله أحمد الحريتي

PDF ONLY — strictly does NOT generate or modify any .docx file and strictly
read-only on data/unified/stage2_merged/*.json.

Specifications (v2 Print & Structural Upgrade):
  - 17 x 24 cm Portrait, symmetric wide text area:
    top=2.5cm, bottom=2.0cm, right=1.8cm, left=1.8cm -> textwidth = 13.4cm
  - Twin running header lines spanning exact 13.4cm (black top, burgundy bottom)
    with star-cornered outer page-number box (left on odd, right on even)
    and Tajawal Bold burgundy Bab title on the opposite side; suppressed on
    Cover, Interior Title, and Bab Opener pages
  - Bottom-of-page footnotes restarting at (١) on EVERY page via perpage,
    with 3.35cm (quarter of 13.4cm) right-aligned separator rule
  - High-contrast Matn font (\matnfont = Amiri Bold + FakeBold=1.35 in #5E1120)
    applied to primary Matn box (15pt) AND automatically to all Matn lemmas/quotes
    inside فك العبارة
  - Logical pedagogical element order:
    Matn -> أولاً: فك العبارة -> الأمثلة -> تحرير محل النزاع ->
    ثانياً: المسائل الفرعية (each branch self-contained: أقوال + بيان المعتمد عقبه ->
    الأدلة والمناقشة -> سبب الخلاف -> ثمرة الخلاف) -> ثالثاً: القيود والشروط والضوابط
    (or single-branch: ثانياً: أقوال العلماء + بيان المعتمد عقبه -> ثالثاً: الأدلة ->
    رابعاً: سبب الخلاف -> خامساً: ثمرة الخلاف -> سادساً: القيود والشروط والضوابط)
  - No pre-summary المعتمد box before opinions; clear post-opinion المعتمد callout
  - Framed Bab Opener pages (double burgundy+gold border, 42pt Aref Ruqaa title,
    sequential numbered list ١-، ٢-، ٣-... of active parent issues in 14.5pt)
  - Safe heading protection (\safeneedspace{5\baselineskip} + \nopagebreak)
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pymupdf

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parent.parent
CANONICAL_ORDER_PATH = REPO_ROOT / "data" / "unified" / "canonical_order.json"
STAGE2_DIR = REPO_ROOT / "data" / "unified" / "stage2_merged"
PLAN_PATH = REPO_ROOT / "data" / "unified" / "printed_volumes_plan.json"
COVER_IMAGE_PATH = REPO_ROOT / "assets" / "sharh_muwahhad_cover.jpg"
PDF_OUT_DIR = REPO_ROOT / "sharh_muwahhad_pdf"

# ---------------------------------------------------------------------------
# Arabic Numerals & Ordinals (1..20)
# ---------------------------------------------------------------------------
AR_DIGIT_TABLE = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

VOL_ORDINALS_VOCALIZED = {
    1: "المُجَلَّدُ الأَوَّلُ",
    2: "المُجَلَّدُ الثَّانِي",
    3: "المُجَلَّدُ الثَّالِثُ",
    4: "المُجَلَّدُ الرَّابِعُ",
    5: "المُجَلَّدُ الخَامِسُ",
    6: "المُجَلَّدُ السَّادِسُ",
    7: "المُجَلَّدُ السَّابِعُ",
    8: "المُجَلَّدُ الثَّامِنُ",
    9: "المُجَلَّدُ التَّاسِعُ",
    10: "المُجَلَّدُ العَاشِرُ",
    11: "المُجَلَّدُ الحَادِيَ عَشَرَ",
    12: "المُجَلَّدُ الثَّانِيَ عَشَرَ",
    13: "المُجَلَّدُ الثَّالِثَ عَشَرَ",
    14: "المُجَلَّدُ الرَّابِعَ عَشَرَ",
    15: "المُجَلَّدُ الخَامِسَ عَشَرَ",
    16: "المُجَلَّدُ السَّادِسَ عَشَرَ",
    17: "المُجَلَّدُ السَّابِعَ عَشَرَ",
    18: "المُجَلَّدُ الثَّامِنَ عَشَرَ",
    19: "المُجَلَّدُ التَّاسِعَ عَشَرَ",
    20: "المُجَلَّدُ العِشْرُونَ",
}

VOL_ORDINALS_PLAIN = {
    1: "الأول",
    2: "الثاني",
    3: "الثالث",
    4: "الرابع",
    5: "الخامس",
    6: "السادس",
    7: "السابع",
    8: "الثامن",
    9: "التاسع",
    10: "العاشر",
    11: "الحادي_عشر",
    12: "الثاني_عشر",
    13: "الثالث_عشر",
    14: "الرابع_عشر",
    15: "الخامس_عشر",
    16: "السادس_عشر",
    17: "السابع_عشر",
    18: "الثامن_عشر",
    19: "التاسع_عشر",
    20: "العشرون",
}

BRANCH_ORD_AR = {
    1: "الأول", 2: "الثاني", 3: "الثالث", 4: "الرابع",
    5: "الخامس", 6: "السادس", 7: "السابع", 8: "الثامن",
}
BRANCH_ORD_MAP = {v: k for k, v in BRANCH_ORD_AR.items()}
BRANCH_ORD_MAP.update({"الأولى": 1, "الثانية": 2, "الثالثة": 3, "الرابعة": 4, "الخامسة": 5, "السادسة": 6})
BRANCH_TAG_RE = re.compile(
    r"^\s*\[(?:في\s+)?الفرع\s+(الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن)(?:\s*[:：]\s*([^\]]+))?\]\s*"
)


def to_ar_num(val) -> str:
    return str(val).translate(AR_DIGIT_TABLE)


# ---------------------------------------------------------------------------
# Approved Introduction (Volume 1 ONLY; items ١. & ٢. updated to match new order & branching)
# ---------------------------------------------------------------------------
INTRO_TITLE = "مقدمة الكتاب"
INTRO_BASMALAH = "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ"

INTRO_BLOCKS: list[tuple[str, str]] = [
    ("p", "الحمد لله الذي أنزل الكتاب تبياناً لكل شيء وهدىً ورحمةً للمؤمنين، وفقه في الدِّين مَن أراد به خيراً من عباده الصالحين، ورفع درجات أهل العلم المستنبطين لأحكام شرعه المبين، فقال جلَّ شأنه: ﴿يَرْفَعِ اللَّهُ الَّذِينَ آمَنُوا مِنْكُمْ وَالَّذِينَ أُوتُوا الْعِلْمَ دَرَجَاتٍ﴾ [المجادلة: ١١]، نحمده سبحانه على ما علَّم وهدى، ونشكره على ما أولى من النعم وأسدَى، إذ هو سبحانه كما أثنى على نفسه، لا يُحصي عبدٌ ثناءً على ربه."),
    ("p", "وأشهد أن لا إله إلا الله وحده لا شريك له، له الخلق والأمر، وله الحكم والشرع، وأشهد أن نبينا محمداً عبده ورسوله، بعثه الله بجوامع الكلم، وبيَّن بقوله وفعله وتقريره معاني التنزيل ومقاصد الأحكام، صلى الله وسلم وبارك عليه، وعلى آله وأصحابه أئمة الهدى وحملة الوحي، وأعلمِ الأمة بموارد النصوص ومآخذ الفقه، وعلى التابعين لهم بإحسان إلى يوم الدين."),
    ("p", "أما بعد:"),
    ("p", "فإن العلم بأحكام الشريعة من أجلِّ القربات وأشرفِ ما صُرفت فيه الأعمار والأوقات؛ إذ به تُعرف حدود الحلال والحرام، وتصح العبادات والمعاملات، وتستقيم أحوال الناس في معاشهم ومعادهم. ولما كانت نصوص الكتاب والسنة محصورة الألفاظ، وكانت الحوادث والنوازل متجددةً لا تقف عند حد، أودع الله عز وجل في خطابه الشرعي من المعاني الكلية والعلل الجامعة ما يفي بحكم كل واقعة إلى قيام الساعة، وردَّ الناس عند الاشتباه إلى أهل العلم والاستنباط، فقال تعالى: ﴿وَلَوْ رَدُّوهُ إِلَى الرَّسُولِ وَإِلَى أُولِي الْأَمْرِ مِنْهُمْ لَعَلِمَهُ الَّذِينَ يَسْتَنْبِطُونَهُ مِنْهُمْ﴾ [النساء: ٨٣]."),
    ("p", "ولا سبيل إلى صحة هذا الاستنباط وسلامته من الغلط إلا بعلم أصول الفقه؛ فهو العلم الذي تُعرف به أدلة الفقه الإجمالية، ووجوه دلالتها على الأحكام، وحال المستدل بها. فبه يميز الفقيه الصحيحَ من الفاسد في الاستدلال، ويعرف مراتب الأدلة من الكتاب والسنة والإجماع والقياس والاستدلال، ويفرِّق في دلالات الألفاظ بين النص والظاهر والمجمل والمبيَّن، وبين العام والخاص والمطلق والمقيد والمنطوق والمفهوم، ويهتدي إلى مسالك العلة الصحيحة وما يرد عليها من القوادح، ويعرف وجوه الجمع والترجيح عند تعارض الظواهر. وقد كانت هذه القواعد حاضرةً في نفوس الصحابة والتابعين رضي الله عنهم بالسليقة العربية ومشاهدة التنزيل؛ فلما اتسعت البلدان، وضعفت السليقة، وكثرت الأقوال والمناظرات، احتاج الأئمة إلى تدوين هذا العلم وضبط قواعده؛ حتى صار للفقيه كالميزان الذي يزن به الحجج، فلا يستغني عنه طالب فقهٍ يريد أن يعبد الله ويدعو إليه على بصيرة، كما قال تعالى: ﴿قُلْ هَذِهِ سَبِيلِي أَدْعُو إِلَى اللَّهِ عَلَى بَصِيرَةٍ أَنَا وَمَنِ اتَّبَعَنِي﴾ [يوسف: ١٠٨]."),
    ("p", "وقد كان لعلماء الحنابلة رحمهم الله عنايةٌ بالغة بهذا العلم، جروا فيها على أصول إمام المذهب أبي عبد الله أحمد بن محمد بن حنبل (ت ٢٤١هـ) في تعظيم نصوص الكتاب والسنة، وتقديمها على ما سواها، والأخذ بإجماع الصحابة وبقول الواحد منهم إذا لم يُعلم له مخالف، وإعمال القياس الصحيح عند الحاجة، ومراعاة المصالح الشرعية وسدِّ الذرائع المفضية إلى المحرمات، مع الورع في الفتيا والتوقف عند تكافؤ الأدلة. فابتدأ متقدمو الأصحاب باستخراج أصول الإمام أحمد من غضون مسائله ونصوصه، كما فعل أبو بكر الخلَّال (ت ٣١١هـ)، وأبو الحسن التميمي، وأبو عبد الله بن حامد (ت ٤٠٣هـ). ثم صُنِّفت الكتب المبسوطة في أصول المذهب، فوضع القاضي أبو يعلى محمد بن الحسين بن الفراء (ت ٤٥٨هـ) كتابه «العُدَّة في أصول الفقه» فجمع فيه روايات الإمام وأوجه الأصحاب وحججهم، وتبعه تلميذاه أبو الخطاب محفوظ بن أحمد الكَلْوَذَانِيّ (ت ٥١٠هـ) في كتابه «التمهيد»، وأبو الوفاء علي بن عقيل البغدادي (ت ٥١٣هـ) في كتابه الكبير «الواضح»."),
    ("p", "ثم جاء موفق الدين أبو محمد عبد الله بن أحمد بن قدامة المقدسي (ت ٦٢٠هـ) فصنَّف كتابه المشهور «روضة الناظر وجُنَّة المناظر»، فأقبل عليه طلبة المذهب وعلماؤه قراءةً وشرحاً واختصاراً، وكان من أجلِّ مَن خدمه نجم الدين سليمان بن عبد القوي الطُّوفِيّ (ت ٧١٦هـ) في مختصره وشرحه «شرح مختصر الروضة». وجمع آل تيمية الثلاثة — مجد الدين عبد السلام (ت ٦٥٢هـ)، وولده شهاب الدين عبد الحليم (ت ٦٨٢هـ)، وحفيده شيخ الإسلام تقي الدين أحمد بن تيمية (ت ٧٢٨هـ) — كتابهم الحافل «المسوَّدة في أصول الفقه»، مع ما بسطه شيخ الإسلام وتلميذه شمس الدين ابن قيم الجوزية (ت ٧٥١هـ) في مصنفاتهما من تحرير الموافقة بين صريح المعقول وصحيح المنقول، وتصفية مسائل الأصول من التكلفات الدخيلة عليها. ثم جمع شمس الدين محمد بن مفلح المقدسي (ت ٧٦٣هـ) خلاصة ما سبقه من كتب الأصحاب وغيرهم في كتابه الجامع «أصول الفقه»، وتلاه ابن قاضي الجبل (ت ٧٧١هـ) وابن اللَّحَّام (ت ٨٠٣هـ)، إلى أن انتهى تحرير المذهب في الفقه والأصول إلى القاضي علاء الدين أبي الحسن علي بن سليمان المَرْدَاوِيّ (ت ٨٨٥هـ)، فلخَّص مادة كتاب ابن مفلح وأصول الأصحاب في متنه «تحرير المنقول وتهذيب علم الأصول»، ثم شرحه شرحاً واسعاً في كتابه «التحبير شرح التحرير» حرَّر فيه النقول وصحَّح المعتمد في المذهب."),
    ("p", "ولما كان متن «تحرير المنقول» قد اشتمل على ذكر جملةٍ من الأقوال والخلافات، قصد العلامة تقي الدين محمد بن أحمد الفتوحي المصري المعروف بابن النَّجَّار (ت ٩٧٢هـ) — صاحب «منتهى الإرادات» في الفقه — إلى اختصاره في متنه المشهور «مختصر التحرير» المسمى «الكوكب المنير»، فاقتصر فيه على ما قدَّمه المرداوي أو كان عليه أكثر الأصحاب، وحذف منه القول الثاني وعزو الأقوال إلى قائليها إلا لفائدة تزيد على مجرد معرفة الخلاف، وجعل لنفسه اصطلاحاً دقيقاً التزمه في الكتاب كله؛ فمتى أطلق الحكم فهو المعتمد المقدم، ومتى قال «في وجه» فالمقدم غيره، ومتى قال «في قول» أو «على قول» فلقوة الخلاف أو اختلاف الترجيح أو إطلاق القولين بلا تصحيح وقف عليه. فجاء المتن على صغر حجمه حاوياً لأصول الفن وقواعده ومسائله في مقدمة وثمانية عشر باباً، وصار عمدة الدرس الأصولي عند متأخري الحنابلة كما صار كتابه «المنتهى» عمدتهم في الفقه."),
    ("p", "وبقدر ما حازه «مختصر التحرير» من الإيجاز وحُسن السبك، عظمت حاجة قارئه إلى شرحه وفكِّ عبارته؛ لأن مصنفه رحمه الله ضمَّن ألفاظه الموجزة قيوداً دقيقة ومحترزاتٍ مقصودة، وربما أشار بحرف عطفٍ أو ضميرٍ أو مثالٍ وجيز إلى مسألة كاملة أو فرعٍ فقهي ينبني عليها، فلا يتبين مراد المتن على وجهه إلا بشرحٍ يحلُّ ألفاظه، ويكشف عن محترزات حدوده، ويذكر أدلة مسائله، وينسب الأقوال المجردة إلى أصحابها. وقد تولى ابن النجار نفسه شرح متنه في كتابه الجليل «شرح الكوكب المنير» فبيَّن مقاصده وبسط مسائله، ثم شرحه بعده الشيخ شهاب الدين أحمد بن عبد الله البَعْلِيّ الدمشقي (ت ١١٨٩هـ) في شرحٍ لطيفٍ سمَّاه «الذُّخْر الحرير بشرح مختصر التحرير» اختصر فيه فوائد شرح المصنف بعبارة واضحة قريبة."),
    ("p", "غير أن المشتغل بهذا المتن يحتاج مع هذين الشرحين إلى الرجوع الدائم إلى أصل الكتاب وهو «التحبير» للمرداوي، وإلى كتاب ابن مفلح وأمهات كتب الأصحاب المتقدمة؛ لاستتمام الروايات والأوجه في المذهب، ومعرفة من قال بكل قول، والوقوف على تمام الحجج والاعتراضات والأجوبة عنها، وتحصيل الأمثلة الفقهية الموافقة لأصول الحنابلة. ومن هنا نشأت الرغبة في جمع هذا الكتاب الموسوم بـ«الشرح الموحَّد»، وجعلتُ له عنواناً آخر دالاً على مقصوده وهو «الشرح الكبير على مختصر التحرير»؛ ليجتمع فيه لطالب العلم والباحث فكُّ عبارة المتن، وتحرير المذهب، وحكاية الأقوال بعزوها، وبسط الأدلة ومناقشتها، على ترتيبٍ واحدٍ مطَّردٍ من أول الكتاب إلى خاتمته."),
    ("h", "المصادر المعتمدة في الشرح"),
    ("p", "اعتمد هذا الشرح في مادته العلمية وتحرير مسائله وعزو أقواله وأدلته على عشرة مصادر من كتب أصول الحنابلة المعتمدة:"),
    ("p", "أولها وأخصُّها بالمتن شرحُ مؤلفه نفسه: «شرح الكوكب المنير» لابن النجار الفتوحي، ومعه شرح الشيخ أحمد بن عبد الله البعلي «الذخر الحرير بشرح مختصر التحرير»؛ وعليهما كان الاعتماد الأول في حلِّ ألفاظ المتن، وبيان قيوده وضمائره، ومعرفة مراد المصنف من تراكيبه وأمثلته."),
    ("p", "وثانيها أصل المختصر ومعدن نقوله: «التحبير شرح التحرير» للقاضي علاء الدين المرداوي، ومعه الكتاب الذي استمد منه المرداوي عامة مادته وهو «أصول الفقه» لشمس الدين ابن مفلح المقدسي؛ ومنهما استُوفي تحرير الصحيح المعتمد في المذهب، وتفصيل الروايات والأوجه عن الإمام أحمد وأصحابه، وتسمية القائلين بكل قول من علماء المذاهب."),
    ("p", "وثالثها أمهات كتب الأصحاب المتقدمة: «العُدَّة في أصول الفقه» للقاضي أبي يعلى، و«التمهيد في أصول الفقه» لأبي الخطاب الكلوذاني، و«الواضح في أصول الفقه» لأبي الوفاء ابن عقيل، و«شرح مختصر الروضة» لنجم الدين الطوفي، و«المسوَّدة في أصول الفقه» لآل تيمية مع مباحث شيخ الإسلام ابن تيمية وتلميذه ابن القيم فيما يتصل بموضوعات الكتاب؛ وبها استُكمل بسط الأدلة والمناقشات، وتحقيق المسائل الاعتقادية المبحوثة في مقدمات الأصول وأبوابها، وتصحيح الفروع الممثَّل بها على مذهب الحنابلة."),
    ("p", "ورابعها كتاب «إتحاف ذوي البصائر بشرح روضة الناظر» للشيخ عبد الكريم بن علي النملة (ت ١٤٣٥هـ) رحمه الله، حيثُ استُفيد منه في تقريب صور بعض المسائل وتوضيح أمثلتها، مع ردِّ الترجيح وتحرير المذهب في كل موضع إلى ما قرره المرداوي وابن النجار."),
    ("h", "منهج العمل في الشرح"),
    ("p", "سار العمل في هذا الشرح على خطة ثابتة التُزمت في جميع أبواب الكتاب وفصوله، وهي مبنية على الأمور الآتية:"),
    ("p", "الأول: متابعة متن «مختصر التحرير» على ترتيبه الأصلي في مقدمته وأبوابه الثمانية عشر وما تخللها من الفصول والفوائد والتنابيه، وتقسيم المتن إلى مقاطع مناسبة بحسب المسائل، مع استيعاب ألفاظ المتن كلها من غير إخلالٍ بحرفٍ منها ولا تكرارٍ لمسائلها."),
    ("p", "الثاني: استيفاء الكلام على كل مسألة في ستة مباحث متتابعة على نسق واحد:"),
    ("li", "١. إيراد نص المتن مضبوطاً بالشكل ومميَّزاً بخطٍّ بارز، ثم فكُّ عبارته بتتبع ألفاظ المصنف كلمةً كلمةً مميَّزةً بين علامتي التنصيص « »، وبيان معانيها اللغوية والاصطلاحية وما احترز به المصنف بكل قيد، ثم إيراد الأمثلة الشرعية والفقهية واللغوية التي تتضح بها صورة المسألة، ثم تحرير محل النزاع بتمييز ما اتفق عليه العلماء عما اختلفوا فيه — فإن كان الموضع لبيان حدٍّ متفقٍ عليه أو اصطلاحٍ خاص بالمصنف بُيِّن وجه ضبطه من غير تكلف خلافٍ لا أصل له."),
    ("li", "٢. إفراد كل مسألةٍ فرعيةٍ — إذا تعددت فروع المقطع — كوحدة علمية مستقلة متكاملة بأقوالها وأدلتها وسبب خلافها وثمرته، وسرد أقوال أهل العلم في كل مسألةٍ أو فرعٍ مرتبةً ومنسوبةً إلى قائليها من الحنابلة وسائر المذاهب مع التحرز من إطلاق العزو المبهم ما وُجد السبيل إلى تسمية أصحاب القول من المصادر، والتنصيص الواضح عقب القول الراجح على أنه المعتمد في مذهب الحنابلة ومن صححه من أئمتهم."),
    ("li", "٣. إفراد كل قولٍ من الأقوال المذكورة بأدلته على حدة؛ فيُذكر الدليل من النقل أو العقل أو اللغة، ويُبيَّن وجه الدلالة منه، ثم يُذكر ما أُورد عليه من الاعتراض والمناقشة وما أُجيب به عنه، ليتبين للناظر مأخذ كل فريق ووجه الترجيح بين الحجج."),
    ("li", "٤. بيان سبب الخلاف والمدرك الذي نشأ عنه اختلاف الأقوال في المسألة، مع النص على انتفاء الخلاف في المواضع الاتفاقية."),
    ("li", "٥. ذكر ثمرة الخلاف وفائدة المسألة، بربط الأصل الأصولي بما يتفرع عليه من المسائل الفقهية أو المباحث العقدية والمنهجية."),
    ("li", "٦. خَتْم المسألة بجمع ما تقيَّد به الحكم في المتن والشرح من الشروط والقيود والموانع والاستثناءات؛ ليجتمع للدارس ضابط المسألة ومحترزاتها في موضع واحد."),
    ("p", "الثالث: العناية بضبط النصوص وتوثيقها؛ فكُتبت الآيات القرآنية برسم المصحف الشريف وضبطه التام مع عزوها إلى سورها وأرقام آياتها، وشُكِّل من ألفاظ الشرح والأعلام ما يُخشى فيه اللبس أو التصحيف من غير إثقالٍ للنص، وحُرِّرت العبارة بلغة عربية واضحة تجري على أسلوب أهل العلم في شروحهم، مع توثيق مادة كل مسألة في الحواشي السفلية بعزوها إلى مصادرها بالجزء والصفحة."),
    ("p", "وأسأل الله الكريم ربَّ العرش العظيم أن يتقبل هذا العمل بقبولٍ حسن، وأن يجعله خالصاً لوجهه، نافعاً لمن قرأه أو نظر فيه من طلبة العلم والباحثين، وأن يغفر لي ولوالديَّ ولمشايخي ولعلماء الإسلام الذين حفظ الله بهم هذا الدين؛ فما كان فيه من صوابٍ فمن الله وحده وبفضله وتوفيقه، وما كان فيه من خطأ أو تقصيرٍ فمن نفسي والشيطان، والله ورسوله منه بريئان."),
    ("p", "وصلى الله وسلم وبارك على نبينا محمد، وعلى آله وصحبه أجمعين، والحمد لله رب العالمين."),
]
INTRO_SIG_LINE1 = "إعداد"
INTRO_SIG_LINE2 = "عبد الله أحمد الحريتي"

# ---------------------------------------------------------------------------
# Section Display Metadata (25 sections in canonical_order.json)
# ---------------------------------------------------------------------------
SECTION_META: dict[str, dict[str, str]] = {
    "sec_01_muqaddimat": {"opener": "المُقَدِّمَاتُ", "header": "المقدمات", "toc": "المقدمات"},
    "sec_02_lughawiyat": {"opener": "المَبَاحِثُ اللُّغَوِيَّةُ", "header": "المباحث اللغوية", "toc": "المباحث اللغوية"},
    "sec_03_pre_ahkam": {"opener": "مُقَدِّمَاتُ الأَحْكَامِ", "header": "مقدمات الأحكام", "toc": "مقدمات الأحكام"},
    "sec_04_taklifi": {"opener": "الأَحْكَامُ التَّكْلِيفِيَّةُ", "header": "الأحكام التكليفية", "toc": "الأحكام التكليفية"},
    "sec_05_wadai": {"opener": "خِطَابُ الوَضْعِ وَالتَّكْلِيفِ", "header": "خطاب الوضع والتكليف", "toc": "خطاب الوضع والتكليف"},
    "sec_06_kitab": {"opener": "البَابُ الأَوَّلُ: الكِتَابُ", "header": "الباب الأول: الكتاب", "toc": "الباب الأول: الكتاب"},
    "sec_07_sunnah": {"opener": "البَابُ الثَّانِي: السُّنَّةُ النَّبَوِيَّةُ", "header": "الباب الثاني: السنة النبوية", "toc": "الباب الثاني: السنة النبوية"},
    "sec_08_ijma": {"opener": "البَابُ الثَّالِثُ: الإِجْمَاعُ", "header": "الباب الثالث: الإجماع", "toc": "الباب الثالث: الإجماع"},
    "sec_09_amr": {"opener": "البَابُ الرَّابِعُ: الأَمْرُ", "header": "الباب الرابع: الأمر", "toc": "الباب الرابع: الأمر"},
    "sec_10_nahy": {"opener": "البَابُ الخَامِسُ: النَّهْيُ", "header": "الباب الخامس: النهي", "toc": "الباب الخامس: النهي"},
    "sec_11_aam_khass": {"opener": "البَابُ السَّادِسُ: العَامُّ وَالخَاصُّ", "header": "الباب السادس: العام والخاص", "toc": "الباب السادس: العام والخاص"},
    "sec_12_takhsis": {"opener": "البَابُ السَّابِعُ: التَّخْصِيصُ", "header": "الباب السابع: التخصيص", "toc": "الباب السابع: التخصيص"},
    "sec_13_mutlaq": {"opener": "البَابُ الثَّامِنُ: المُطْلَقُ وَالمُقَيَّدُ", "header": "الباب الثامن: المطلق والمقيد", "toc": "الباب الثامن: المطلق والمقيد"},
    "sec_14_mujmal": {"opener": "البَابُ التَّاسِعُ: المُجْمَلُ", "header": "الباب التاسع: المجمل", "toc": "الباب التاسع: المجمل"},
    "sec_15_mubayyan": {"opener": "البَابُ العَاشِرُ: المُبَيَّنُ وَالبَيَانُ", "header": "الباب العاشر: المبيَّن والبيان", "toc": "الباب العاشر: المبيَّن والبيان"},
    "sec_16_zahir_tawil": {"opener": "البَابُ الحَادِيَ عَشَرَ: الظَّاهِرُ وَالتَّأْوِيلُ", "header": "الباب الحادي عشر: الظاهر والتأويل", "toc": "الباب الحادي عشر: الظاهر والتأويل"},
    "sec_17_mantuq_mafhum": {"opener": "البَابُ الثَّانِيَ عَشَرَ: المَنْطُوقُ وَالمَفْهُومُ", "header": "الباب الثاني عشر: المنطوق والمفهوم", "toc": "الباب الثاني عشر: المنطوق والمفهوم وصيغ الحصر"},
    "sec_18_naskh": {"opener": "البَابُ الثَّالِثَ عَشَرَ: النَّسْخُ", "header": "الباب الثالث عشر: النسخ", "toc": "الباب الثالث عشر: النسخ"},
    "sec_19_qiyas_core": {"opener": "البَابُ الرَّابِعَ عَشَرَ: القِيَاسُ", "header": "الباب الرابع عشر: القياس", "toc": "الباب الرابع عشر: القياس"},
    "sec_20_qawadih": {"opener": "قَوَادِحُ العِلَّةِ وَخَاتِمَتُهَا", "header": "الباب الرابع عشر: قوادح العلة", "toc": "تتمة الباب الرابع عشر: قوادح العلة الأربعة والعشرون"},
    "sec_21_jadal": {"opener": "فَصْلٌ فِي الجَدَلِ وَآدَابِ المُنَاظَرَةِ", "header": "فصل في الجدل وآداب المناظرة", "toc": "فصل في الجدل وآداب المناظرة وفوائد مصطلحاته"},
    "sec_22_istidlal": {"opener": "البَابُ الخَامِسَ عَشَرَ: الِاسْتِدْلَالُ", "header": "الباب الخامس عشر: الاستدلال", "toc": "الباب الخامس عشر: الاستدلال"},
    "sec_23_ijtihad": {"opener": "البَابُ السَّادِسَ عَشَرَ: الِاجْتِهَادُ", "header": "الباب السادس عشر: الاجتهاد", "toc": "الباب السادس عشر: الاجتهاد ومآخذ المذهب والتخريج"},
    "sec_24_taqlid": {"opener": "البَابُ السَّابِعَ عَشَرَ: التَّقْلِيدُ وَالإِفْتَاءُ", "header": "الباب السابع عشر: التقليد والإفتاء", "toc": "الباب السابع عشر: التقليد والإفتاء وآدابهما"},
    "sec_25_taarud_tarjih": {"opener": "البَابُ الثَّامِنَ عَشَرَ: تَرْتِيبُ الأَدِلَّةِ وَالتَّرْجِيحُ", "header": "الباب الثامن عشر: ترتيب الأدلة والترجيح", "toc": "الباب الثامن عشر: ترتيب الأدلة والتعارض والترجيح"},
}

# ---------------------------------------------------------------------------
# Citation Book Normalization & Thematic Grouping for Bottom-of-Page Footnotes
# ---------------------------------------------------------------------------
BOOK_DISPLAY: dict[str, tuple[str, str]] = {
    "kawkab": ("«شرح الكوكب المنير»", ""),
    "dhukhr": ("«الذخر الحرير بشرح مختصر التحرير»", ""),
    "tahbir": ("«التحبير شرح التحرير»", ""),
    "ibn_muflih": ("«أصول الفقه»", " لابن مفلح"),
    "uddah": ("«العُدَّة في أصول الفقه»", " للقاضي أبي يعلى"),
    "tamhid": ("«التمهيد في أصول الفقه»", " لأبي الخطاب"),
    "wadih": ("«الواضح في أصول الفقه»", " لابن عقيل"),
    "tufi": ("«شرح مختصر الروضة»", " للطوفي"),
    "musawwadah": ("«المسوَّدة في أصول الفقه»", " لآل تيمية"),
    "ithaf": ("«إتحاف ذوي البصائر بشرح روضة الناظر»", " للنملة"),
}

FOOTNOTE_GROUP_KEYS = {
    1: {"kawkab", "dhukhr"},
    2: {"tahbir", "ibn_muflih"},
    3: {"uddah", "tamhid", "wadih", "tufi", "musawwadah", "ithaf"},
}

# ---------------------------------------------------------------------------
# LaTeX Escaping, Matn Inline Lemma Detection, & Rich Text Formatting
# ---------------------------------------------------------------------------
TEX_ESCAPE_MAP = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "$": r"\$",
    "&": r"\&",
    "#": r"\#",
    "%": r"\%",
    "_": r"\_",
    "^": r"\textasciicircum{}",
    "~": r"\textasciitilde{}",
}
TEX_ESCAPE_RE = re.compile(r"([\\{}$&#%_^~])")
QURAN_RE = re.compile(r"(﴿[^﴾]+﴾)")
INLINE_TOKEN_RE = re.compile(r"(﴿[^﴾]+﴾|«[^»]+»)")
DIAC_RE = re.compile(r"[\u064B-\u065F\u0670]")
MATN_CUE_RE = re.compile(r"(?:^|[\s،؛:\.\(\)\-])(?:و|ف|ب|ل)?قوله\s*[:：]?\s*$")
NON_MATN_CUE_RE = re.compile(r"(?:تعالى|سبحانه|عز\s+وجل|ﷺ|صلى\s+الله\s+عليه\s+وسلم|النبي|رسول\s+الله|حديث|أثر|الشاعر)\s*[:：]?\s*$")


def tex_esc(s: str) -> str:
    txt = to_ar_num(str(s or ""))
    txt = txt.replace("\r", "").replace("\t", " ")
    return TEX_ESCAPE_RE.sub(lambda m: TEX_ESCAPE_MAP[m.group(1)], txt)


def normalize_for_matn_match(s: str) -> str:
    t = DIAC_RE.sub("", str(s or ""))
    t = re.sub(r"[أإآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    t = re.sub(r"[«»﴿﴾\"'()\[\]،؛.:؟!…—–\-]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _strip_ar_prefix(tok: str) -> str:
    t = tok
    if len(t) >= 4 and t[0] in "وفبلك":
        t = t[1:]
    if t.startswith("ال") and len(t) >= 5:
        t = t[2:]
    return t


def is_actual_matn_lemma(inner_text: str, norm_matn: str, matn_tokens: list[str]) -> bool:
    if not norm_matn:
        return False
    q = normalize_for_matn_match(inner_text)
    if not q or len(q) < 2 or len(q) > 120:
        return False
    q_words = q.split()
    if len(q_words) > 18:
        return False
    if len(q_words) > 1:
        if q in norm_matn:
            return True
        if len(q_words[0]) >= 4 and q_words[0][0] in "وفبل":
            trimmed = " ".join([q_words[0][1:]] + q_words[1:])
            if trimmed in norm_matn:
                return True
        # Match if >= 70% of meaningful words appear in matn
        q_stems = {_strip_ar_prefix(w) for w in q_words if len(w) >= 3}
        m_stems = {_strip_ar_prefix(w) for w in matn_tokens if len(w) >= 3}
        if q_stems and (len(q_stems & m_stems) / len(q_stems)) >= 0.72:
            return True
        return False
    if q in matn_tokens:
        return True
    qs = _strip_ar_prefix(q)
    if len(qs) >= 3:
        for tok in matn_tokens:
            if tok == qs or _strip_ar_prefix(tok) == qs:
                return True
    return False


def tex_inline(s: str, matn_text: str = "", highlight_matn_quotes: bool = False) -> str:
    r"""Escape text for XeLaTeX body, style Quranic verses, prevent awkward line breaks
    inside [السورة: الآية] references, and (when highlight_matn_quotes=True) render quoted
    Matn lemmas inside «...» with heavy burgundy \matnquote{...}.
    """
    txt = to_ar_num(str(s or "").strip())
    if not txt:
        return ""

    def _esc_nb(chunk: str) -> str:
        esc = tex_esc(chunk)
        # Keep [السورة: الآية] indivisible across lines
        return re.sub(
            r"\[([^\[\]\n]{2,32}?):\s*([٠-٩0-9]+(?:[–\-،,\s]*[٠-٩0-9]+)*)\]",
            lambda m: r"\mbox{[" + m.group(1) + ":~" + m.group(2) + "]}",
            esc,
        )

    if not highlight_matn_quotes:
        parts = QURAN_RE.split(txt)
        out = []
        for p in parts:
            if not p:
                continue
            if p.startswith("﴿") and p.endswith("﴾"):
                out.append(r"\quran{" + tex_esc(p) + "}")
            else:
                out.append(_esc_nb(p))
        return "".join(out)

    norm_matn = normalize_for_matn_match(matn_text)
    matn_tokens = norm_matn.split() if norm_matn else []

    segs = INLINE_TOKEN_RE.split(txt)
    out = []
    for idx, seg in enumerate(segs):
        if not seg:
            continue
        if seg.startswith("﴿") and seg.endswith("﴾"):
            out.append(r"\quran{" + tex_esc(seg) + "}")
        elif seg.startswith("«") and seg.endswith("»"):
            inner = seg[1:-1]
            before_raw = "".join(segs[max(0, idx - 2):idx])
            before_plain = DIAC_RE.sub("", before_raw).strip()
            is_non_matn = bool(NON_MATN_CUE_RE.search(before_plain))
            is_matn_cue = (not is_non_matn) and bool(MATN_CUE_RE.search(before_plain))
            is_lemma = (not is_non_matn) and is_actual_matn_lemma(inner, norm_matn, matn_tokens)
            if is_matn_cue or is_lemma:
                out.append(r"\matnquote{" + tex_esc(seg) + "}")
            else:
                out.append(_esc_nb(seg))
        else:
            out.append(_esc_nb(seg))
    return "".join(out)


def format_single_citation_tex(c: dict) -> str:
    bk = str(c.get("bookKey") or "").strip()
    if bk in BOOK_DISPLAY:
        btitle, bsuffix = BOOK_DISPLAY[bk]
    else:
        raw_book = str(c.get("book") or "").strip()
        btitle = f"«{raw_book}»" if raw_book and not raw_book.startswith("«") else raw_book
        bsuffix = ""

    vol = c.get("vol")
    pages = str(c.get("pages") or "").strip()
    pages_ar = to_ar_num(pages)

    def _rl_vp(v_txt: str, p_txt: str) -> str:
        # Strict RTL volume/page parenthetical indivisible across lines: (١/ ٥)
        return r"\mbox{\RL{(\RL{" + tex_esc(v_txt) + r"}/~\RL{" + tex_esc(p_txt) + r"})}}"

    def _rl_p(p_txt: str) -> str:
        return r"\mbox{\RL{(ص~\RL{" + tex_esc(p_txt) + r"})}}"

    pages_norm = re.sub(r"ج\s*([٠-٩]+)\s*ص\s*([٠-٩]+(?:[–\-][٠-٩]+)?)", r"\1/\2", pages_ar)
    vol_str = str(vol).strip() if vol is not None else ""
    ref_tex = ""
    if vol_str:
        vol_ar = to_ar_num(vol_str)
        p_clean = re.sub(r"^ص\.?\s*", "", pages_norm).strip()
        m_note = re.match(r"^([^\(]+?)\s*(\(.+\))$", p_clean)
        if m_note:
            ref_tex = _rl_vp(vol_ar, m_note.group(1).strip()) + " " + tex_esc(m_note.group(2).strip())
        elif p_clean:
            ref_tex = _rl_vp(vol_ar, p_clean)
    else:
        m_vp = re.match(r"^([٠-٩]+)\s*/\s*([^\(]+?)(?:\s*(\(.+\)))?$", pages_norm)
        if m_vp:
            note_part = (m_vp.group(3) or "").strip()
            ref_tex = _rl_vp(m_vp.group(1).strip(), m_vp.group(2).strip()) + ((" " + tex_esc(note_part)) if note_part else "")
        else:
            p_clean = re.sub(r"^ص\.?\s*", "", pages_norm).strip()
            m_note = re.match(r"^([^\(]+?)\s*(\(.+\))$", p_clean)
            if m_note:
                ref_tex = _rl_p(m_note.group(1).strip()) + " " + tex_esc(m_note.group(2).strip())
            elif p_clean:
                ref_tex = _rl_p(p_clean)

    base_tex = tex_esc(f"{btitle}{bsuffix}".strip())
    if ref_tex:
        # Bind citation parenthetical to last word of book/author so (١/ ٥) never starts a line orphaned
        return f"{base_tex}~{ref_tex}"
    return base_tex


def split_citations_into_groups_tex(citations: list[dict]) -> dict[int, str]:
    buckets: dict[int, list[str]] = {1: [], 2: [], 3: []}
    seen: set[str] = set()
    for c in citations or []:
        if not isinstance(c, dict):
            continue
        rendered = format_single_citation_tex(c)
        if not rendered or rendered in seen:
            continue
        seen.add(rendered)
        bk = str(c.get("bookKey") or "").strip()
        if bk in FOOTNOTE_GROUP_KEYS[1]:
            buckets[1].append(rendered)
        elif bk in FOOTNOTE_GROUP_KEYS[2]:
            buckets[2].append(rendered)
        else:
            buckets[3].append(rendered)

    out: dict[int, str] = {}
    for g in (1, 2, 3):
        if buckets[g]:
            out[g] = r"\RL{يُنظر: " + "، و".join(buckets[g]) + r".}"
    return out


def split_clean_paragraphs(text: str) -> list[str]:
    s = str(text or "").strip()
    if not s:
        return []
    return [ln.strip() for ln in re.split(r"\n+", s) if ln.strip()]


def strip_raw_issue_prefix(title: str) -> str:
    s = str(title or "").strip()
    s = re.sub(r"^المسألة\s*\([0-9٠-٩]+(?:[\.\-][0-9٠-٩]+)?\)\s*[:：\-—]?\s*", "", s)
    return s.strip()


# ---------------------------------------------------------------------------
# Branch Extraction & Grouping Helper (Exact Mirror of Web UI Logic)
# ---------------------------------------------------------------------------
def parse_branch_prefix(text: str) -> tuple[int | None, str, str]:
    """Extract (branch_ordinal, branch_title, clean_remainder) from '[في الفرع الأول: ...] ...'."""
    s = str(text or "").strip()
    m = BRANCH_TAG_RE.match(s)
    if not m:
        return None, "", s
    ord_num = BRANCH_ORD_MAP.get(m.group(1))
    b_title = (m.group(2) or "").strip()
    rest = s[m.end():].strip()
    return ord_num, b_title, rest


AGREED_TAG_RE = re.compile(
    r"^\s*\[(?:في\s+)?(?:المتفق\s+عليه|أصل\s+المسألة|القدر\s+المتفق\s+عليه)(?:\s*[:：]\s*([^\]]+))?\]\s*"
)


def group_sub_issue_branches(elements: dict) -> tuple[list[dict] | None, list[dict]]:
    """If the sub-issue has >= 2 distinct branch ordinals in aqwal, return:
      (ordered list of self-contained branch dicts, list of agreed-upon/general adillah groups).
    Proof groups tagged with [في المتفق عليه] (or untagged when branches exist) are placed in
    agreed_adillah so they render right after تحرير محل النزاع BEFORE ثانياً: المسائل الفرعية.
    Otherwise return (None, []).
    """
    aq_list = (elements.get("aqwal_al_ulama") or {}).get("aqwal") or []
    ad_list = elements.get("adillah_wa_munaqashah") or []
    reasons = (elements.get("sabab_al_khilaf") or {}).get("reasons") or []
    fruits = (elements.get("thamarat_al_khilaf") or {}).get("fruits") or []

    branches: dict[int, dict] = {}
    for q in aq_list:
        if not isinstance(q, dict):
            continue
        b_ord, b_ttl, clean_lbl = parse_branch_prefix(q.get("label") or "")
        if b_ord is None:
            continue
        entry = branches.setdefault(b_ord, {
            "ord": b_ord,
            "title": "",
            "aqwal": [],
            "adillah": [],
            "reasons": [],
            "fruits": [],
        })
        if b_ttl and len(b_ttl) > len(entry["title"]):
            entry["title"] = b_ttl
        q_clean = dict(q)
        q_clean["clean_label"] = clean_lbl
        entry["aqwal"].append(q_clean)

    if len(branches) < 2:
        return None, []

    ordered_ords = sorted(branches.keys())
    agreed_adillah: list[dict] = []

    # Separate agreed-upon / general proof groups from disputed branch proof groups
    for g in ad_list:
        if not isinstance(g, dict):
            continue
        raw_ol = str(g.get("opinion_label") or "").strip()
        m_ag = AGREED_TAG_RE.match(raw_ol)
        if m_ag:
            g_clean = dict(g)
            g_clean["clean_opinion_label"] = raw_ol[m_ag.end():].strip()
            agreed_adillah.append(g_clean)
            continue
        b_ord, b_ttl, clean_lbl = parse_branch_prefix(raw_ol)
        if b_ord in branches:
            if b_ttl and not branches[b_ord]["title"]:
                branches[b_ord]["title"] = b_ttl
            g_clean = dict(g)
            g_clean["clean_opinion_label"] = clean_lbl or raw_ol
            branches[b_ord]["adillah"].append(g_clean)
        else:
            # Untagged proof group belongs to the agreed-upon/general level, NEVER injected into Branch 1!
            g_clean = dict(g)
            g_clean["clean_opinion_label"] = raw_ol
            agreed_adillah.append(g_clean)

    # Assign reasons to branches
    for idx, r in enumerate(reasons):
        if not isinstance(r, dict):
            continue
        b_ord, _, clean_ttl = parse_branch_prefix(r.get("title") or "")
        target = b_ord if b_ord in branches else ordered_ords[min(idx, len(ordered_ords) - 1)]
        r_clean = dict(r)
        r_clean["clean_title"] = clean_ttl or str(r.get("title") or "")
        branches[target]["reasons"].append(r_clean)

    # Assign fruits to branches
    for idx, fr in enumerate(fruits):
        if not isinstance(fr, dict):
            continue
        b_ord, _, clean_ttl = parse_branch_prefix(fr.get("title") or "")
        target = b_ord if b_ord in branches else ordered_ords[min(idx, len(ordered_ords) - 1)]
        fr_clean = dict(fr)
        fr_clean["clean_title"] = clean_ttl or str(fr.get("title") or "")
        branches[target]["fruits"].append(fr_clean)

    return [branches[o] for o in ordered_ords], agreed_adillah


# ---------------------------------------------------------------------------
# Data Loading (Strictly Read-Only, Canonical Sequential Order, Merged Excluded)
# ---------------------------------------------------------------------------
def load_canonical_book_data() -> list[dict]:
    with open(CANONICAL_ORDER_PATH, encoding="utf-8") as f:
        co = json.load(f)

    parents_out: list[dict] = []
    seq_p = 0
    global_sub = 0

    for sec_idx, sec in enumerate(co["sections"], 1):
        sec_id = sec["id"]
        meta = SECTION_META[sec_id]
        for pid in sec["parentIds"]:
            fpath = STAGE2_DIR / f"issue_{pid:03d}.json"
            with open(fpath, encoding="utf-8") as f:
                data = json.load(f)
            raw_subs = data.get("subIssues") or []
            active_subs = [s for s in raw_subs if not s.get("mergedInto")]
            if not active_subs:
                continue

            seq_p += 1
            pi = data.get("parentIssue") or {}
            clean_ptitle = to_ar_num(strip_raw_issue_prefix(pi.get("title") or pi.get("shortTitle") or ""))

            formatted_subs = []
            for local_idx, s in enumerate(active_subs, 1):
                global_sub += 1
                clean_stitle = to_ar_num(strip_raw_issue_prefix(s.get("title") or s.get("shortTitle") or ""))
                formatted_subs.append({
                    "raw_id": str(s["id"]),
                    "seq_parent": seq_p,
                    "seq_local": local_idx,
                    "global_sub": global_sub,
                    "display_num": f"{to_ar_num(seq_p)}-{to_ar_num(local_idx)}",
                    "clean_title": clean_stitle,
                    "elements": s["elements"],
                    "citations": (s.get("documentation") or {}).get("citations") or [],
                })

            parents_out.append({
                "raw_parent_id": pid,
                "seq_parent": seq_p,
                "sec_idx": sec_idx,
                "sec_id": sec_id,
                "sec_opener": meta["opener"],
                "sec_header": meta["header"],
                "sec_toc": meta["toc"],
                "bab": to_ar_num(pi.get("bab") or ""),
                "clean_title": clean_ptitle,
                "subs": formatted_subs,
            })

    return parents_out


# ---------------------------------------------------------------------------
# XeLaTeX Preamble (17x24cm, 13.4cm Text Width, FakeBold Matn Font, Safe Headings)
# ---------------------------------------------------------------------------
def build_tex_preamble(pdf_title: str) -> str:
    return rf"""\documentclass[12pt,twoside]{{book}}

% Exact 17 x 24 cm Portrait with expanded symmetrical text width (13.4 cm)
\usepackage[
  paperwidth=17cm,
  paperheight=24cm,
  top=2.5cm,
  bottom=2.0cm,
  right=1.8cm,
  left=1.8cm,
  headheight=1.0cm,
  headsep=0.38cm,
  footskip=0.6cm
]{{geometry}}

\usepackage{{xcolor}}
\usepackage{{graphicx}}
\usepackage{{tikz}}
\usepackage{{fancyhdr}}
\usepackage{{perpage}}
\usepackage{{needspace}}
\usepackage[many]{{tcolorbox}}
\usepackage{{tocloft}}
\usepackage[
  unicode,
  hidelinks,
  bookmarks=true,
  bookmarksnumbered=false,
  bookmarksopen=true,
  bookmarksopenlevel=1,
  pdftitle={{{tex_esc(pdf_title)}}},
  pdfauthor={{عبد الله أحمد الحريتي}},
  pdfsubject={{أصول الفقه الحنبلي — الشرح الكبير على مختصر التحرير}}
]{{hyperref}}
\usepackage{{bookmark}}

% Color palette aligned with official cover identity
\definecolor{{burgundy}}{{HTML}}{{6B1426}}
\definecolor{{darkburgundy}}{{HTML}}{{5E1120}}
\definecolor{{gold}}{{HTML}}{{B88A2E}}
\definecolor{{coverivory}}{{HTML}}{{F2E4C9}}
\definecolor{{matnbg}}{{HTML}}{{FAF6F0}}
\definecolor{{muatamadbg}}{{HTML}}{{FBF8F1}}
\definecolor{{branchbg}}{{HTML}}{{F7F1E8}}
\definecolor{{qurangreen}}{{HTML}}{{14532D}}
\definecolor{{inkblack}}{{HTML}}{{141414}}
\definecolor{{mutedgray}}{{HTML}}{{444444}}
\definecolor{{rulegray}}{{HTML}}{{D4C5B2}}

% Polyglossia Arabic RTL + Eastern Arabic-Indic numerals everywhere
\usepackage{{polyglossia}}
\setdefaultlanguage[numerals=mashriq]{{arabic}}
\setotherlanguage{{english}}

\newfontfamily\arabicfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Amiri}}
\newfontfamily\matnfont[Script=Arabic,Scale=1.0,FakeBold=1.35,Mapping=arabicdigits]{{Amiri Bold}}
\newfontfamily\quranfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Amiri Quran}}
\newfontfamily\ruqaafont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Aref Ruqaa}}
\newfontfamily\hdrfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Tajawal}}

% Per-page resetting footnotes (restarts at ١ on EVERY page!)
\MakePerPage{{footnote}}

% Typography: 14pt body, 12pt footnotes, 0.5cm indent, Knuth-Plass justification
\renewcommand{{\normalsize}}{{\fontsize{{14pt}}{{22.2pt}}\selectfont}}
\renewcommand{{\footnotesize}}{{\fontsize{{12pt}}{{17.2pt}}\selectfont}}
\setlength{{\parindent}}{{0.5cm}}
\setlength{{\parskip}}{{2.5pt}}
\widowpenalty=10000
\clubpenalty=10000
\interfootnotelinepenalty=10000
\setlength{{\skip\footins}}{{11pt plus 4pt minus 2pt}}
\emergencystretch=1.8em
\tolerance=1200

% Footnote rule: 3.35 cm (exact quarter of 13.4 cm text width) aligned on the RIGHT
\makeatletter
\renewcommand{{\rightfootnoterule}}{{%
  \kern-3\p@
  \hbox to \textwidth{{\hfil\color{{inkblack}}\vrule width 3.35cm height 0.55\p@}}%
  \kern 3.5\p@
}}
\let\footnoterule\rightfootnoterule

% Footnote call in body: smaller superscript in parentheses (١)
\renewcommand{{\@makefnmark}}{{%
  \hbox{{\textsuperscript{{\textcolor{{burgundy}}{{\fontsize{{8.5pt}}{{10pt}}\selectfont(\@thefnmark)}}}}}}%
}}
% Footnote text at bottom: baseline (١)
\renewcommand{{\@makefntext}}[1]{{%
  \parindent 0pt\noindent
  \fontsize{{12pt}}{{17.2pt}}\selectfont
  \textcolor{{inkblack}}{{(\@thefnmark)}}\hspace{{4pt}}#1%
}}

% Clean TOC styling (end-of-volume فهرس الموضوعات)
\setcounter{{tocdepth}}{{2}}
\renewcommand{{\cftchapfont}}{{\bfseries\fontsize{{13pt}}{{20pt}}\selectfont\color{{burgundy}}}}
\renewcommand{{\cftchappagefont}}{{\bfseries\fontsize{{12.5pt}}{{20pt}}\selectfont\color{{burgundy}}}}
\renewcommand{{\cftsecfont}}{{\bfseries\fontsize{{11.8pt}}{{18pt}}\selectfont\color{{inkblack}}}}
\renewcommand{{\cftsecpagefont}}{{\bfseries\fontsize{{11.8pt}}{{18pt}}\selectfont\color{{burgundy}}}}
\renewcommand{{\cftsubsecfont}}{{\fontsize{{10.8pt}}{{16.5pt}}\selectfont\color{{mutedgray}}}}
\renewcommand{{\cftsubsecpagefont}}{{\fontsize{{10.8pt}}{{16.5pt}}\selectfont\color{{burgundy}}}}
\renewcommand{{\cftchapleader}}{{\cftdotfill{{\cftdotsep}}}}
\renewcommand{{\cftsecleader}}{{\cftdotfill{{\cftdotsep}}}}
\renewcommand{{\cftsubsecleader}}{{\cftdotfill{{\cftdotsep}}}}
\setlength{{\cftbeforechapskip}}{{6pt}}
\setlength{{\cftbeforesecskip}}{{3pt}}
\setlength{{\cftbeforesubsecskip}}{{1pt}}
\setlength{{\cftchapindent}}{{0pt}}
\setlength{{\cftsecindent}}{{0.4cm}}
\setlength{{\cftsubsecindent}}{{0.85cm}}
\makeatother

% Running Header (Exact 13.4 cm twin lines + star-cornered outer page-number box)
\newcommand{{\currentbab}}{{}}
\newcommand{{\setbab}}[1]{{\gdef\currentbab{{#1}}}}

\newcommand{{\drawstar}}[2]{{%
  \fill[burgundy] (#1,#2) ++(0,0.095) -- ++(0.028,-0.067) -- ++(0.067,-0.028) -- ++(-0.067,-0.028) -- ++(-0.028,-0.067) -- ++(-0.028,0.067) -- ++(-0.067,0.028) -- ++(0.067,0.028) -- cycle;
}}

% Odd page: page number on LEFT outer edge (0..1.15cm), Bab title on RIGHT (13.4cm)
\newcommand{{\oddheaderbox}}{{%
  \begin{{tikzpicture}}[x=1cm,y=1cm,baseline=0pt]
    \draw[inkblack,line width=0.8pt] (0,0.055) -- (13.4,0.055);
    \draw[burgundy,line width=1.15pt] (0,-0.055) -- (13.4,-0.055);
    \node[anchor=south east,inner sep=0pt,text=burgundy] at (13.4,0.16) {{%
      \RL{{\hdrfont\bfseries\fontsize{{9pt}}{{11pt}}\selectfont\currentbab}}%
    }};
    \filldraw[fill=white,draw=burgundy,line width=0.85pt] (0,-0.25) rectangle (1.15,0.25);
    \node[anchor=center,inner sep=0pt,text=inkblack] at (0.575,0) {{%
      \RL{{\hdrfont\bfseries\fontsize{{9.3pt}}{{11pt}}\selectfont\thepage}}%
    }};
    \drawstar{{1.15}}{{0.25}}
    \drawstar{{0.0}}{{-0.25}}
  \end{{tikzpicture}}%
}}

% Even page: page number on RIGHT outer edge (12.25..13.4cm), Bab title on LEFT (0cm)
\newcommand{{\evenheaderbox}}{{%
  \begin{{tikzpicture}}[x=1cm,y=1cm,baseline=0pt]
    \draw[inkblack,line width=0.8pt] (0,0.055) -- (13.4,0.055);
    \draw[burgundy,line width=1.15pt] (0,-0.055) -- (13.4,-0.055);
    \node[anchor=south west,inner sep=0pt,text=burgundy] at (0.0,0.16) {{%
      \RL{{\hdrfont\bfseries\fontsize{{9pt}}{{11pt}}\selectfont\currentbab}}%
    }};
    \filldraw[fill=white,draw=burgundy,line width=0.85pt] (12.25,-0.25) rectangle (13.4,0.25);
    \node[anchor=center,inner sep=0pt,text=inkblack] at (12.825,0) {{%
      \RL{{\hdrfont\bfseries\fontsize{{9.3pt}}{{11pt}}\selectfont\thepage}}%
    }};
    \drawstar{{13.4}}{{0.25}}
    \drawstar{{12.25}}{{-0.25}}
  \end{{tikzpicture}}%
}}

\pagestyle{{fancy}}
\fancyhf{{}}
\renewcommand{{\headrulewidth}}{{0pt}}
\renewcommand{{\footrulewidth}}{{0pt}}
\fancyhead[CO]{{\oddheaderbox}}
\fancyhead[CE]{{\evenheaderbox}}

% Exact remaining-space check: guards against negative (pagegoal - pagetotal) when a paragraph just crossed onto a fresh page
\newcommand{{\safeneedspace}}[1]{{%
  \par
  \ifdim\pagegoal<\maxdimen
    \ifdim\pagetotal>2.4cm
      \ifdim\dimexpr\pagegoal-\pagetotal\relax>0pt
        \ifdim\dimexpr\pagegoal-\pagetotal\relax<#1\relax
          \newpage
        \fi
      \fi
    \fi
  \fi
}}

% Styled Boxes — Strict Physical Flush-Right Alignment in XeLaTeX RTL (3.5mm inner padding, zero indent)
\newtcolorbox{{matnbox}}{{
  enhanced,
  breakable,
  colback=matnbg,
  colframe=matnbg,
  boxrule=0pt,
  borderline east={{2.6pt}}{{0pt}}{{burgundy}},
  left=3.5mm, right=3.5mm, top=5.5pt, bottom=5.5pt,
  before skip=5pt, after skip=7pt,
  before upper={{\setRTL\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}}},
  fontupper=\matnfont\color{{darkburgundy}}\fontsize{{15pt}}{{25.5pt}}\selectfont
}}

\newtcolorbox{{parentbox}}{{
  enhanced,
  colback=matnbg,
  colframe=matnbg,
  boxrule=0pt,
  borderline east={{3.2pt}}{{0pt}}{{burgundy}},
  borderline south={{0.7pt}}{{0pt}}{{rulegray}},
  left=3.5mm, right=3.5mm, top=5.5pt, bottom=5.5pt,
  before skip=0pt, after skip=7pt,
  after=\par\nobreak\kern 2pt\nobreak,
  before upper={{\setRTL\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}}},
  fontupper=\color{{burgundy}}\bfseries\fontsize{{15.2pt}}{{23pt}}\selectfont
}}

\newtcolorbox{{branchbox}}{{
  enhanced,
  colback=branchbg,
  colframe=branchbg,
  boxrule=0pt,
  borderline east={{2.8pt}}{{0pt}}{{gold}},
  borderline south={{0.5pt}}{{0pt}}{{rulegray}},
  left=3.5mm, right=3.5mm, top=4.5pt, bottom=4.5pt,
  before skip=8pt, after skip=5pt,
  after=\par\nobreak\kern 2pt\nobreak,
  before upper={{\setRTL\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}}},
  fontupper=\color{{burgundy}}\bfseries\fontsize{{14.5pt}}{{22pt}}\selectfont
}}

% Semantic inline & strictly flush-right unbreakable heading macros (NEVER \vspace after a heading!)
\newcommand{{\quran}}[1]{{{{\quranfont\textcolor{{qurangreen}}{{#1}}}}}}
\newcommand{{\matnquote}}[1]{{{{\matnfont\textcolor{{darkburgundy}}{{#1}}}}}}
\newcommand{{\leadlbl}}[1]{{{{\bfseries\textcolor{{burgundy}}{{#1}}}}}}

\newcommand{{\flushrighthdr}}[3]{{%
  {{\setRTL\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}%
  \leavevmode{{#1\textcolor{{#2}}{{#3}}}}\par\nobreak\kern 3pt\nobreak}}%
}}

\newcommand{{\elemh}}[1]{{%
  \safeneedspace{{8\baselineskip}}\par\vspace{{6pt}}%
  \flushrighthdr{{\bfseries\fontsize{{14.2pt}}{{21.5pt}}\selectfont}}{{burgundy}}{{#1}}%
}}
\newcommand{{\elemsubhwide}}[1]{{%
  \safeneedspace{{8.5\baselineskip}}\par\vspace{{5pt}}%
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{20.5pt}}\selectfont}}{{inkblack}}{{#1}}%
}}
\newcommand{{\elemsubhfirst}}[1]{{%
  \par\nobreak\kern 2pt\nobreak
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{20.5pt}}\selectfont}}{{inkblack}}{{#1}}%
}}
\newcommand{{\elemsubh}}[1]{{%
  \safeneedspace{{6\baselineskip}}\par\vspace{{4.5pt}}%
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{20.5pt}}\selectfont}}{{inkblack}}{{#1}}%
}}
\newcommand{{\qawlhdr}}[1]{{%
  \safeneedspace{{5.5\baselineskip}}\par\vspace{{4.5pt}}%
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{21pt}}\selectfont}}{{inkblack}}{{#1}}%
}}
\newcommand{{\qawlhdrfirst}}[1]{{%
  \par\nobreak\kern 2pt\nobreak
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{21pt}}\selectfont}}{{inkblack}}{{#1}}%
}}
\newcommand{{\proofgrph}}[1]{{%
  \safeneedspace{{5.5\baselineskip}}\par\vspace{{5pt}}%
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{21pt}}\selectfont}}{{darkburgundy}}{{#1}}%
}}
\newcommand{{\proofgrphfirst}}[1]{{%
  \par\nobreak\kern 2pt\nobreak
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{21pt}}\selectfont}}{{darkburgundy}}{{#1}}%
}}
\newcommand{{\subdivider}}{{%
  \par\vspace{{5pt}}\begin{{center}}%
    \begin{{tikzpicture}}[x=1cm,y=1cm]
      \draw[gold,line width=0.5pt] (-2.0,0) -- (-0.42,0);
      \draw[gold,line width=0.5pt] (0.42,0) -- (2.0,0);
      \foreach \dx in {{-0.24,0,0.24}} {{
        \fill[gold] (\dx,0.075) -- (\dx+0.075,0) -- (\dx,-0.075) -- (\dx-0.075,0) -- cycle;
      }}
    \end{{tikzpicture}}%
  \end{{center}}\vspace{{3pt}}%
}}
"""


# ---------------------------------------------------------------------------
# Sub-Issue LaTeX Renderer (New Pedagogical Order + Branch Units + Post-Opinion Muatamad)
# ---------------------------------------------------------------------------
def _render_opinions_block_tex(
    aq_list: list[dict],
    fn2_tex: str,
) -> list[str]:
    """Render opinions sequentially without any separate/repetitive المعتمد box.
    For each adopted (is_muatamad=True) opinion, place the concise bold burgundy phrase
    «وهو المعتمد في المذهب.» at the end of the «القائلون به» line (before the explanation
    paragraphs), or directly after the opinion heading when holders is empty.
    """
    out: list[str] = []
    muat_after_holders = r"، \textcolor{burgundy}{\bfseries وهو المعتمد في المذهب.}"
    muat_standalone = r"\textcolor{burgundy}{\bfseries وهو المعتمد في المذهب.}"

    q_idx = 0
    for q in aq_list:
        if not isinstance(q, dict):
            continue
        raw_lbl = q.get("clean_label") if "clean_label" in q else str(q.get("label") or "")
        lbl = tex_inline(raw_lbl)
        ttl = tex_inline(q.get("title") or "")
        raw_hld = str(q.get("holders") or "").strip()
        pos = split_clean_paragraphs(q.get("position") or "")
        is_muat = bool(q.get("is_muatamad"))
        hdr_txt = f"{lbl}: {ttl}" if (lbl and ttl) else (lbl or ttl)
        if hdr_txt:
            macro = r"\qawlhdrfirst{" if q_idx == 0 else r"\qawlhdr{"
            out.append(macro + hdr_txt + "}")
        q_idx += 1
        if raw_hld:
            if is_muat:
                clean_hld = re.sub(
                    r"(?:[،؛\s]*\(?\s*(?:و\s*هو\s+|و\s*)?المعتمد\s+في\s+المذهب(?:\s+الحنبلي)?\s*\)?)?[.،؛\s]*$",
                    "",
                    raw_hld,
                )
                if clean_hld:
                    out.append(r"\leadlbl{القائلون به:} " + tex_inline(clean_hld) + muat_after_holders + "\n")
                else:
                    out.append(muat_standalone + "\n")
            else:
                out.append(r"\leadlbl{القائلون به:} " + tex_inline(raw_hld) + "\n")
        elif is_muat:
            out.append(muat_standalone + "\n")
        for pp in pos:
            out.append(tex_inline(pp) + "\n")

    if fn2_tex:
        for i in range(len(out) - 1, -1, -1):
            if out[i].endswith("\n") and not out[i].startswith("\\qawlhdr"):
                out[i] = out[i][:-1] + fn2_tex + "\n"
                break

    return out


PROOF_ORDINAL_PREFIX_RE = re.compile(
    r"^\s*(?:"
    r"(?:ال(?:دّ?ليل|وجه|حُ?جّ?ة|بُ?رهان|مسلك))\s+"
    r"(?:الأوّ?ل|الأولى|الثاني|الثانية|الثالث|الثالثة|الرابع|الرابعة|الخامس|الخامسة|السادس|السادسة|السابع|السابعة|الثامن|الثامنة|التاسع|التاسعة|العاشر|العاشرة)"
    r"\s*(?:[:：\-–]\s*)?"
    r"|(?:أوّ?لًا|أوّ?لاً|أوّ?لا|ثانيًا|ثانياً|ثانيا|ثالثًا|ثالثاً|ثالثا|رابعًا|رابعاً|رابعا|خامسًا|خامساً|خامسا)\s*[:：\-–]\s*"
    r"|\(?[0-9٠-٩]{1,2}\)?\s*[-–\.\)]\s*"
    r")"
)


def _strip_proof_ordinal_prefix(raw_title: str) -> str:
    s = str(raw_title or "").strip()
    cleaned = PROOF_ORDINAL_PREFIX_RE.sub("", s, count=1).strip()
    return cleaned or s


def _render_adillah_block_tex(ad_list: list[dict], fn3_tex: str = "") -> list[str]:
    out: list[str] = []
    total_grps = len(ad_list)
    for g_idx, grp in enumerate(ad_list):
        if not isinstance(grp, dict):
            continue
        raw_ol = grp.get("clean_opinion_label") if "clean_opinion_label" in grp else str(grp.get("opinion_label") or "")
        olbl = tex_inline(raw_ol)
        if olbl:
            macro = r"\proofgrphfirst{" if g_idx == 0 else r"\proofgrph{"
            out.append(macro + olbl + ":}")
        proofs = grp.get("proofs") or []
        is_single = len(proofs) <= 1
        for p_idx, pr in enumerate(proofs, 1):
            if not isinstance(pr, dict):
                continue
            is_last_proof = (g_idx == total_grps - 1 and p_idx == len(proofs))
            raw_pttl = str(pr.get("proof_title") or "").strip()
            disp_raw_pttl = _strip_proof_ordinal_prefix(raw_pttl) if is_single else raw_pttl
            pttl = tex_inline(disp_raw_pttl)
            pstmt = tex_inline(pr.get("proof_statement") or "")
            pwajh = tex_inline(pr.get("wajh_al_dalalah") or "")
            pobj = tex_inline(pr.get("objections_and_replies") or "")
            num_ar = to_ar_num(p_idx)
            fn3 = fn3_tex if is_last_proof else ""
            has_ord = bool(PROOF_ORDINAL_PREFIX_RE.match(disp_raw_pttl))

            if pttl and pstmt:
                if is_single or has_ord:
                    lead_p = rf"\leadlbl{{{pttl}:}} {pstmt}"
                else:
                    lead_p = rf"\leadlbl{{{num_ar}- {pttl}:}} {pstmt}"
            elif pttl or pstmt:
                if is_single or has_ord:
                    lead_p = rf"\leadlbl{{{pttl or pstmt}}}"
                else:
                    lead_p = rf"\leadlbl{{{num_ar}-}} {pttl or pstmt}"
            else:
                lead_p = ""

            if pobj:
                if lead_p:
                    out.append(lead_p + "\n")
                if pwajh:
                    out.append(r"\leadlbl{وجه الدلالة:} " + pwajh + "\n")
                out.append(r"\leadlbl{المناقشة والجواب:} " + pobj + fn3 + "\n")
            elif pwajh:
                if lead_p:
                    out.append(lead_p + "\n")
                out.append(r"\leadlbl{وجه الدلالة:} " + pwajh + fn3 + "\n")
            elif lead_p:
                out.append(lead_p + fn3 + "\n")
    return out


def render_sub_issue_tex(sub: dict, include_toc: bool = True, is_last_in_parent: bool = False) -> str:
    el = sub["elements"]
    fws = el.get("fakk_wa_surah") or {}
    aq = el.get("aqwal_al_ulama") or {}
    adillah = el.get("adillah_wa_munaqashah") or []
    sabab = el.get("sabab_al_khilaf") or {}
    thamarat = el.get("thamarat_al_khilaf") or {}
    quyud = el.get("quyud_wa_shurut") or []

    fn_groups = split_citations_into_groups_tex(sub.get("citations") or [])
    placed = {1: False, 2: False, 3: False}

    def pop_fn(g: int) -> str:
        if g in fn_groups and not placed[g]:
            placed[g] = True
            return r"\footnote{" + fn_groups[g] + "}"
        return ""

    out: list[str] = []

    # Sub-issue heading (strictly flush-right, protected from splitting) + TOC/Bookmark entry
    toc_sub_disp = f"({sub['display_num']}) {sub['clean_title']}"
    if sub["seq_local"] > 1:
        out.append(r"\safeneedspace{9\baselineskip}\par\vspace{6pt}")
    else:
        out.append(r"\par\nobreak\kern 2pt\nobreak")
    if include_toc:
        out.append(r"\phantomsection")
        out.append(r"\addcontentsline{toc}{subsection}{" + tex_esc(toc_sub_disp) + "}")
    out.append(
        r"\flushrighthdr{\bfseries\fontsize{14.5pt}{22pt}\selectfont}{inkblack}{"
        r"\textcolor{burgundy}{المسألة (" + tex_esc(sub["display_num"]) + r"):} "
        + tex_inline(sub["clean_title"]) + r"}"
    )

    # 1. Vocalized Matn in bold high-contrast dark burgundy (15pt \matnfont), ending cleanly with period
    matn_raw = str(fws.get("matn") or "").strip()
    matn = re.sub(r"[،؛]\s*(»)?$", lambda m: "." + (m.group(1) or ""), matn_raw)
    if matn:
        out.append(r"\begin{matnbox}")
        out.append(tex_inline(matn))
        out.append(r"\end{matnbox}")

    # 2. أولاً: فكُّ العبارة والأمثلة وتحرير محل النزاع (NEW PEDAGOGICAL ORDER!)
    fakk_paras = split_clean_paragraphs(fws.get("fakk_al_ibarah") or "")
    amthilah = fws.get("amthilah") or []
    tahrir_paras = split_clean_paragraphs(fws.get("tahrir_mahall_al_niza") or "")

    if fakk_paras or amthilah or tahrir_paras:
        out.append(r"\elemh{أولاً: فكُّ العبارة والأمثلة وتحرير محل النزاع}")

    # 2a. فكُّ العبارة (with bold dark-burgundy matn lemmas!)
    if fakk_paras:
        out.append(r"\elemsubhfirst{فكُّ العبارة:}")
        for idx, fp in enumerate(fakk_paras):
            suffix = pop_fn(1) if idx == len(fakk_paras) - 1 else ""
            out.append(tex_inline(fp, matn_text=matn_raw, highlight_matn_quotes=True) + suffix + "\n")

    # 2b. الأمثلة (IMMEDIATELY after فك العبارة!)
    if amthilah:
        out.append(r"\elemsubh{الأمثلة:}")
        for idx, ex in enumerate(amthilah, 1):
            num_ar = to_ar_num(idx)
            if isinstance(ex, dict):
                t = tex_inline(ex.get("title") or "")
                d = tex_inline(ex.get("detail") or "")
                if t and d:
                    out.append(rf"\leadlbl{{{num_ar}- {t}:}} {d}" + "\n")
                elif t or d:
                    out.append(rf"\leadlbl{{{num_ar}-}} {t or d}" + "\n")
            elif str(ex).strip():
                out.append(rf"\leadlbl{{{num_ar}-}} {tex_inline(str(ex))}" + "\n")

    # 2c. تحرير محل النزاع (AFTER الأمثلة, leading directly into branches / opinions!)
    if tahrir_paras:
        out.append(r"\elemsubh{تحرير محل النزاع:}")
        for tp in tahrir_paras:
            out.append(tex_inline(tp) + "\n")

    # 3. Multi-Branch vs Single-Branch Rendering
    branches, agreed_adillah = group_sub_issue_branches(el)
    full_muatamad = str(aq.get("muatamad") or "").strip()

    # 2d. أدلة المسألة المتفق عليها (immediately after تحرير محل النزاع, BEFORE disputed branches!)
    if agreed_adillah:
        out.append(r"\elemsubhwide{أدلة المسألة المتفق عليها:}")
        out.extend(_render_adillah_block_tex(agreed_adillah))

    if branches:
        # ==================== MULTI-BRANCH MODE ====================
        out.append(r"\safeneedspace{11.5\baselineskip}")
        out.append(r"\elemh{ثانياً: المسائل الفرعية}")
        for b_idx, br in enumerate(branches):
            b_ord = br["ord"]
            ord_lbl = BRANCH_ORD_AR.get(b_ord, to_ar_num(b_ord))
            b_hdr = f"الفرع {ord_lbl}: {br['title']}" if br["title"] else f"الفرع {ord_lbl}"
            if b_idx > 0:
                out.append(r"\safeneedspace{10\baselineskip}")
            out.append(r"\begin{branchbox}" + tex_inline(b_hdr) + r"\end{branchbox}")

            # (1) أقوال العلماء (مع عبارة «وهو المعتمد في المذهب.» مختصرة باللون العنابي)
            if br["aqwal"]:
                out.append(r"\elemsubhfirst{أقوال العلماء:}")
                fn2 = pop_fn(2) if b_idx == 0 else ""
                out.extend(_render_opinions_block_tex(br["aqwal"], fn2))

            # (2) الأدلة والمناقشة (أدلة هذا الفرع فقط — متصلة بأقواله بلا فاصل أجنبي)
            if br["adillah"]:
                out.append(r"\elemsubhwide{الأدلة والمناقشة:}")
                fn3 = pop_fn(3) if b_idx == len(branches) - 1 else ""
                out.extend(_render_adillah_block_tex(br["adillah"], fn3))

            # (3) سبب الخلاف (this branch only — omit '١-' when single item!)
            if br["reasons"]:
                out.append(r"\elemsubh{سبب الخلاف:}")
                multi_r = len(br["reasons"]) > 1
                for r_idx, r in enumerate(br["reasons"], 1):
                    cat = tex_inline(r.get("category") or "")
                    ttl = tex_inline(r.get("clean_title") or r.get("title") or "")
                    det = tex_inline(r.get("detail") or "")
                    prefix = f"{to_ar_num(r_idx)}- " if multi_r else ""
                    head = f"{prefix}{ttl}" + (f" ({cat})" if cat else "")
                    out.append(rf"\leadlbl{{{head}:}} {det}" + "\n")

            # (4) ثمرة الخلاف (this branch only — omit '١-' when single item!)
            if br["fruits"]:
                out.append(r"\elemsubh{ثمرة الخلاف:}")
                multi_f = len(br["fruits"]) > 1
                for f_idx, fr in enumerate(br["fruits"], 1):
                    dom = tex_inline(fr.get("domain") or "")
                    ttl = tex_inline(fr.get("clean_title") or fr.get("title") or "")
                    det = tex_inline(fr.get("detail") or "")
                    prefix = f"{to_ar_num(f_idx)}- " if multi_f else ""
                    head = f"{prefix}{ttl}" + (f" [{dom}]" if dom else "")
                    out.append(rf"\leadlbl{{{head}:}} {det}" + "\n")

        # ثالثاً: القيود والشروط والضوابط
        quyud_heading = r"\elemh{ثالثاً: القيود والشروط والضوابط}"
    else:
        # ==================== SINGLE-BRANCH MODE ====================
        aqwal_list = aq.get("aqwal") or []
        if aqwal_list or full_muatamad:
            out.append(r"\elemh{ثانياً: أقوال العلماء}")
            if aqwal_list:
                out.extend(_render_opinions_block_tex(aqwal_list, pop_fn(2)))
            elif full_muatamad:
                out.append(tex_inline(full_muatamad) + r" \textcolor{burgundy}{\bfseries وهو المعتمد في المذهب.}" + "\n")

        if adillah:
            out.append(r"\elemh{ثالثاً: الأدلة والمناقشة}")
            out.extend(_render_adillah_block_tex(adillah, pop_fn(3)))

        sabab_sum = split_clean_paragraphs(sabab.get("summary") or "")
        reasons = sabab.get("reasons") or []
        if sabab_sum or reasons:
            out.append(r"\elemh{رابعاً: سبب الخلاف}")
            for sp in sabab_sum:
                out.append(tex_inline(sp) + "\n")
            multi_r = len(reasons) > 1
            for r_idx, r in enumerate(reasons, 1):
                if isinstance(r, dict):
                    cat = tex_inline(r.get("category") or "")
                    ttl = tex_inline(r.get("title") or "")
                    det = tex_inline(r.get("detail") or "")
                    prefix = f"{to_ar_num(r_idx)}- " if multi_r else ""
                    head = f"{prefix}{ttl}" + (f" ({cat})" if cat else "")
                    out.append(rf"\leadlbl{{{head}:}} {det}" + "\n")

        tham_sum = split_clean_paragraphs(thamarat.get("summary") or "")
        fruits = thamarat.get("fruits") or []
        if tham_sum or fruits:
            out.append(r"\elemh{خامساً: ثمرة الخلاف}")
            for tp in tham_sum:
                out.append(tex_inline(tp) + "\n")
            multi_f = len(fruits) > 1
            for f_idx, fr in enumerate(fruits, 1):
                if isinstance(fr, dict):
                    dom = tex_inline(fr.get("domain") or "")
                    ttl = tex_inline(fr.get("title") or "")
                    det = tex_inline(fr.get("detail") or "")
                    prefix = f"{to_ar_num(f_idx)}- " if multi_f else ""
                    head = f"{prefix}{ttl}" + (f" [{dom}]" if dom else "")
                    out.append(rf"\leadlbl{{{head}:}} {det}" + "\n")

        quyud_heading = r"\elemh{سادساً: القيود والشروط والضوابط}"

    # Final Pillar: القيود والشروط والضوابط (flush any remaining footnotes)
    rem_fns = "".join(pop_fn(g) for g in (1, 2, 3))
    if quyud:
        out.append(quyud_heading)
        for q_idx, q in enumerate(quyud, 1):
            if isinstance(q, dict):
                qtype = tex_inline(q.get("type") or "")
                ttl = tex_inline(q.get("title") or "")
                det = tex_inline(q.get("detail") or "")
                head = f"{to_ar_num(q_idx)}- {qtype} — {ttl}" if (qtype and ttl) else f"{to_ar_num(q_idx)}- {ttl or qtype}"
                suffix = rem_fns if q_idx == len(quyud) else ""
                out.append(rf"\leadlbl{{{head}:}} {det}{suffix}" + "\n")
        rem_fns = ""

    if rem_fns:
        for i in range(len(out) - 1, -1, -1):
            if out[i].endswith("\n") and not out[i].startswith("\\"):
                out[i] = out[i][:-1] + rem_fns + "\n"
                break

    if not is_last_in_parent:
        out.append(r"\subdivider")
    return "\n".join(out)


def build_intro_tex() -> str:
    """Updated approved Introduction for Volume 1 ONLY."""
    out = [
        r"\setbab{مقدمة الكتاب}",
        r"\phantomsection",
        r"\addcontentsline{toc}{chapter}{مقدمة الكتاب}",
        r"\begin{center}",
        r"  {\ruqaafont\bfseries\fontsize{26pt}{38pt}\selectfont\textcolor{burgundy}{" + tex_esc(INTRO_TITLE) + r"}}\\[0.35cm]",
        r"  {\bfseries\fontsize{15pt}{22pt}\selectfont\textcolor{burgundy}{" + tex_esc(INTRO_BASMALAH) + r"}}",
        r"\end{center}",
        r"\vspace{0.2cm}",
    ]
    for kind, txt in INTRO_BLOCKS:
        if kind == "h":
            out.append(
                r"\safeneedspace{5\baselineskip}\vspace{8pt}"
                r"\noindent\begin{minipage}[t]{\textwidth}\raggedleft"
                r"{\bfseries\fontsize{15.5pt}{23pt}\selectfont\textcolor{burgundy}{"
                + tex_esc(txt) + r"}}\end{minipage}\par\nopagebreak[4]\vspace{3pt}"
            )
        elif kind == "li":
            out.append(r"{\setlength{\parindent}{0pt}\leftskip=0pt\rightskip=0.5cm\noindent " + tex_inline(txt) + r"\par}")
        elif txt == "أما بعد:":
            out.append(r"\safeneedspace{4\baselineskip}" + tex_inline(txt) + r"\par\nopagebreak[4]")
        else:
            out.append(tex_inline(txt) + "\n")

    out.append(r"\par\vspace{0.55cm}\safeneedspace{3.5\baselineskip}")
    out.append(r"\begin{flushleft}")
    out.append(r"\begin{minipage}{5.2cm}\centering")
    out.append(r"{\bfseries\fontsize{14.5pt}{24pt}\selectfont\textcolor{burgundy}{" + tex_esc(INTRO_SIG_LINE1) + r"\\" + tex_esc(INTRO_SIG_LINE2) + r"}}")
    out.append(r"\end{minipage}")
    out.append(r"\end{flushleft}")
    out.append(r"\clearpage")
    return "\n".join(out)


def build_bab_opener_tex(
    opener_title: str,
    hdr_title: str,
    toc_title: str,
    sec_parents: list[dict],
) -> list[str]:
    """Build a framed Bab Opener page with double burgundy+gold border, 42pt Ruqaa title,
    and sequential numbered list (١-، ٢-، ٣-...) of active parent issues in this Bab.
    """
    est_item_lines = sum(max(1, math.ceil((len(p["clean_title"]) + 5) / 42)) for p in sec_parents)
    title_fs, title_lh = ("34pt", "48pt") if len(opener_title) > 22 else ("40pt", "54pt")
    title_extra = 3 if len(opener_title) > 22 else 0
    total_load = est_item_lines + title_extra

    # Adaptive comfortable sizing so all parent titles ALWAYS fit gracefully inside the ornate frame on 1 page
    if total_load <= 11:
        item_fs, item_lh, item_gap, top_sp, mid_sp = "14.5pt", "22.5pt", "5.5pt", "0.45cm", "0.5cm"
    elif total_load <= 15:
        item_fs, item_lh, item_gap, top_sp, mid_sp = "13.5pt", "20pt", "3.5pt", "0.3cm", "0.4cm"
    elif total_load <= 19:
        item_fs, item_lh, item_gap, top_sp, mid_sp = "12.5pt", "18pt", "2.2pt", "0.18cm", "0.3cm"
    else:
        item_fs, item_lh, item_gap, top_sp, mid_sp = "11.5pt", "16.2pt", "1.4pt", "0.10cm", "0.22cm"

    items_tex = []
    for idx, p in enumerate(sec_parents, 1):
        num_ar = to_ar_num(idx)
        items_tex.append(
            rf"\noindent\textcolor{{burgundy}}{{\bfseries {num_ar}-}} "
            + tex_inline(p["clean_title"])
            + rf"\par\vspace{{{item_gap}}}"
        )

    return [
        r"\newgeometry{top=2.0cm,bottom=2.0cm,left=2.15cm,right=2.15cm}",
        r"\thispagestyle{empty}",
        r"\setbab{" + tex_esc(hdr_title) + "}",
        r"\phantomsection",
        r"\addcontentsline{toc}{chapter}{" + tex_esc(toc_title) + "}",
        r"\begin{tikzpicture}[remember picture,overlay]",
        r"  \draw[burgundy,line width=2pt] ([xshift=1.35cm,yshift=1.35cm]current page.south west) rectangle ([xshift=-1.35cm,yshift=-1.35cm]current page.north east);",
        r"  \draw[gold,line width=0.9pt] ([xshift=1.52cm,yshift=1.52cm]current page.south west) rectangle ([xshift=-1.52cm,yshift=-1.52cm]current page.north east);",
        r"\end{tikzpicture}",
        rf"\vspace*{{{top_sp}}}",
        r"\begin{center}",
        rf"  {{\ruqaafont\bfseries\fontsize{{{title_fs}}}{{{title_lh}}}\selectfont\textcolor{{burgundy}}{{" + tex_esc(opener_title) + r"}}\\[0.35cm]",
        r"  \begin{tikzpicture}",
        r"    \draw[inkblack,line width=0.9pt] (0,0.065) -- (7.0,0.065);",
        r"    \draw[burgundy,line width=1.3pt] (0,-0.065) -- (7.0,-0.065);",
        r"  \end{tikzpicture}",
        r"\end{center}",
        rf"\vspace{{{mid_sp}}}",
        rf"{{\fontsize{{{item_fs}}}{{{item_lh}}}\selectfont\color{{inkblack}}\raggedleft",
        *items_tex,
        r"}",
        r"\vfill",
        r"\clearpage",
        r"\restoregeometry",
    ]


def build_volume_tex(vol_spec: dict, vol_parents: list[dict]) -> str:
    vol_num = int(vol_spec["vol"])
    per_vol_cover = COVER_IMAGE_PATH.parent / "covers" / "sharh_muwahhad" / f"vol_{vol_num}_print.jpg"
    cover_abs = str((per_vol_cover if per_vol_cover.exists() else COVER_IMAGE_PATH).resolve())
    vol_voc = vol_spec["vol_label_vocalized"]
    pdf_title = f"الشرح الموحد — الشرح الكبير على مختصر التحرير ({vol_spec['vol_label_plain']})"

    sec_names = [
        s["header"] + (" (تتمة)" if s.get("is_continuation") else "")
        for s in vol_spec["sections"]
    ]
    if len(sec_names) <= 4:
        scope_tex = " • ".join(tex_esc(x) for x in sec_names)
    else:
        scope_tex = f"من {tex_esc(sec_names[0])}\\\\[3pt] إلى {tex_esc(sec_names[-1])}"

    p_range_txt = (
        f"المسائل ({to_ar_num(vol_spec['seq_parent_start'])} – {to_ar_num(vol_spec['seq_parent_end'])}) — "
        f"{to_ar_num(vol_spec['sub_count'])} مسألة جزئية"
    )

    parts = [
        build_tex_preamble(pdf_title),
        r"\begin{document}",
        r"\normalsize",
        # ==================== PAGE 1: FULL-BLEED OFFICIAL HERITAGE COVER ====================
        r"\thispagestyle{empty}",
        r"\pdfbookmark[0]{الغلاف}{bm-cover}",
        r"\begin{tikzpicture}[remember picture,overlay]",
        r"  \fill[black!85!green] (current page.south west) rectangle (current page.north east);",
        r"  \node[anchor=center,inner sep=0pt] at (current page.center) {%",
        rf"    \includegraphics[width=\paperwidth,height=\paperheight]{{{cover_abs}}}%",
        r"  };",
        r"\end{tikzpicture}",
        r"\mbox{}\clearpage",
        # ==================== PAGE 2: INTERIOR TITLE PAGE ====================
        r"\newgeometry{top=2.3cm,bottom=2.3cm,left=2.1cm,right=2.1cm}",
        r"\thispagestyle{empty}",
        r"\pdfbookmark[0]{صفحة العنوان}{bm-title}",
        r"\begin{tikzpicture}[remember picture,overlay]",
        r"  \draw[burgundy,line width=2pt] ([xshift=1.35cm,yshift=1.35cm]current page.south west) rectangle ([xshift=-1.35cm,yshift=-1.35cm]current page.north east);",
        r"  \draw[gold,line width=0.9pt] ([xshift=1.52cm,yshift=1.52cm]current page.south west) rectangle ([xshift=-1.52cm,yshift=-1.52cm]current page.north east);",
        r"\end{tikzpicture}",
        r"\begin{center}",
        r"  {\fontsize{14pt}{20pt}\selectfont\textcolor{burgundy}{بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ}}",
        r"  \vfill",
        r"  {\ruqaafont\bfseries\fontsize{38pt}{52pt}\selectfont\textcolor{burgundy}{الشَّرْحُ المُوَحَّدُ}}\\[0.5cm]",
        r"  {\bfseries\fontsize{18pt}{28pt}\selectfont\textcolor{inkblack}{الشَّرْحُ الكَبِيرُ عَلَى مُخْتَصَرِ التَّحْرِيرِ}}\\[0.55cm]",
        r"  \begin{tikzpicture}",
        r"    \draw[inkblack,line width=0.8pt] (0,0.06) -- (6.5,0.06);",
        r"    \draw[burgundy,line width=1.2pt] (0,-0.06) -- (6.5,-0.06);",
        r"  \end{tikzpicture}\\[0.65cm]",
        r"  {\ruqaafont\bfseries\fontsize{25pt}{36pt}\selectfont\textcolor{burgundy}{" + tex_esc(vol_voc) + r"}}\\[0.45cm]",
        r"  {\fontsize{13.5pt}{22pt}\selectfont\textcolor{mutedgray}{" + scope_tex + r"\\[5pt]" + tex_esc(p_range_txt) + r"}}",
        r"  \vfill",
        r"  \begin{tikzpicture}",
        r"    \draw[gold,line width=0.85pt] (0,0) -- (7.5,0);",
        r"  \end{tikzpicture}\\[0.3cm]",
        r"  {\bfseries\fontsize{15pt}{20pt}\selectfont\textcolor{inkblack}{إعداد: عبد الله أحمد الحريتي}}",
        r"\end{center}",
        r"\clearpage",
        r"\restoregeometry",
    ]

    # Volume 1 ONLY: Updated Approved Introduction
    if vol_spec["has_introduction"]:
        parts.append(build_intro_tex())

    cont_map = {s["sec_id"]: bool(s.get("is_continuation")) for s in vol_spec["sections"]}

    # Group consecutive parents by sec_id so each Bab Opener lists its exact numbered parents!
    sec_groups: list[tuple[str, list[dict]]] = []
    for p in vol_parents:
        sid = p["sec_id"]
        if not sec_groups or sec_groups[-1][0] != sid:
            sec_groups.append((sid, [p]))
        else:
            sec_groups[-1][1].append(p)

    for sg_idx, (sid, sp_list) in enumerate(sec_groups):
        if sg_idx > 0:
            parts.append(r"\clearpage")
        first_p = sp_list[0]
        is_cont = cont_map.get(sid, False)
        opener_title = first_p["sec_opener"] + (" (تَتِمَّةٌ)" if is_cont else "")
        hdr_title = first_p["sec_header"] + (" (تتمة)" if is_cont else "")
        toc_title = first_p["sec_toc"] + (" (تتمة)" if is_cont else "")

        parts.extend(build_bab_opener_tex(opener_title, hdr_title, toc_title, sp_list))

        for p_idx, p in enumerate(sp_list):
            if p_idx > 0:
                parts.append(r"\clearpage")
            par_label = f"المسألة ({to_ar_num(p['seq_parent'])}): {p['clean_title']}"
            parts.append(r"\phantomsection")
            parts.append(r"\addcontentsline{toc}{section}{" + tex_esc(par_label) + "}")
            parts.append(r"\begin{parentbox}" + tex_inline(par_label) + r"\end{parentbox}")

            subs_list = p["subs"]
            for s_idx, sub in enumerate(subs_list):
                parts.append(
                    render_sub_issue_tex(
                        sub,
                        include_toc=True,
                        is_last_in_parent=(s_idx == len(subs_list) - 1),
                    )
                )

    # ==================== END-OF-VOLUME TABLE OF CONTENTS ====================
    toc_hdr = f"فهرس الموضوعات: {vol_spec['vol_label_plain']}"
    parts.extend([
        r"\clearpage",
        r"\setbab{" + tex_esc(toc_hdr) + "}",
        r"\phantomsection",
        r"\addcontentsline{toc}{chapter}{فهرس الموضوعات}",
        r"\begin{center}",
        r"  {\ruqaafont\bfseries\fontsize{26pt}{36pt}\selectfont\textcolor{burgundy}{فهرس الموضوعات}}",
        r"\end{center}",
        r"\vspace{0.25cm}",
        r"\makeatletter\@starttoc{toc}\makeatother",
        r"\end{document}",
    ])
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Phase 1: Parallel XeLaTeX Measurement of All 135 Active Parents + DP Plan
# ---------------------------------------------------------------------------
def _measure_chunk_xelatex(chunk: list[dict]) -> dict[int, float]:
    parts = [
        build_tex_preamble("measure"),
        r"\begin{document}\normalsize",
    ]
    for p in chunk:
        sp = p["seq_parent"]
        parts.append(r"\clearpage")
        parts.append(r"\setbab{" + tex_esc(p["sec_header"]) + "}")
        parts.append(rf"\label{{mpar-{sp}}}")
        par_label = f"المسألة ({to_ar_num(sp)}): {p['clean_title']}"
        parts.append(r"\begin{parentbox}" + tex_inline(par_label) + r"\end{parentbox}")
        for sub in p["subs"]:
            parts.append(render_sub_issue_tex(sub, include_toc=False))
    parts.append(r"\end{document}")

    with tempfile.TemporaryDirectory(prefix="xe_meas_") as tmpdir:
        tex_file = Path(tmpdir) / "meas.tex"
        tex_file.write_text("\n".join(parts), encoding="utf-8")
        proc = subprocess.run(
            ["xelatex", "-interaction=nonstopmode", "-output-directory", tmpdir, str(tex_file)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        pdf_file = Path(tmpdir) / "meas.pdf"
        aux_file = Path(tmpdir) / "meas.aux"
        if not pdf_file.exists():
            raise RuntimeError(f"XeLaTeX measurement failed:\n{proc.stdout[-1500:]}")
        pdf = pymupdf.open(str(pdf_file))
        total_pgs = len(pdf)
        pdf.close()

        aux_txt = aux_file.read_text(encoding="utf-8", errors="ignore") if aux_file.exists() else ""
        mashriq_to_ascii = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
        starts: dict[int, int] = {}
        for m in re.finditer(r"\\newlabel\{mpar-(\d+)\}\{\{[^}]*\}\{([^}]+)\}", aux_txt):
            pid = int(m.group(1))
            pg_str = re.sub(r"[^0-9]", "", m.group(2).translate(mashriq_to_ascii))
            if pg_str:
                starts[pid] = int(pg_str)

    weights: dict[int, float] = {}
    seqs = [p["seq_parent"] for p in chunk]
    for i, sp in enumerate(seqs):
        s_pg = starts.get(sp, 1)
        e_pg = starts.get(seqs[i + 1], total_pgs + 1) - 1 if i + 1 < len(seqs) else total_pgs
        weights[sp] = max(0.8, (e_pg - s_pg + 1) - 0.42)
    return weights


def measure_all_parents(parents: list[dict], workers: int = 4) -> list[float]:
    t0 = time.time()
    n = len(parents)
    num_chunks = min(max(workers * 3, 12), n)
    chunk_size = math.ceil(n / num_chunks)
    chunks = [parents[i : i + chunk_size] for i in range(0, n, chunk_size)]

    weights_by_seq: dict[int, float] = {}
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_measure_chunk_xelatex, ch) for ch in chunks]
        for fut in as_completed(futs):
            weights_by_seq.update(fut.result())

    ordered = [weights_by_seq[p["seq_parent"]] for p in parents]
    print(
        f"Measured exact XeLaTeX 17x24cm (13.4cm textwidth) weights for {n} active parents in {time.time() - t0:.1f}s "
        f"(pure content sum = {sum(ordered):.1f} pages)",
        flush=True,
    )
    return ordered


def compute_balanced_volume_plan(
    parents: list[dict],
    weights: list[float],
    target_pages: int = 600,
) -> dict:
    n = len(parents)
    pref_w = [0.0] * (n + 1)
    pref_s = [0] * (n + 1)
    for i in range(n):
        pref_w[i + 1] = pref_w[i] + weights[i]
        pref_s[i + 1] = pref_s[i] + len(parents[i]["subs"])

    intro_pages = 7.0

    def est_vol_pages(l: int, r: int, is_vol1: bool) -> float:
        content = pref_w[r] - pref_w[l]
        subs_cnt = pref_s[r] - pref_s[l]
        secs = 1
        for idx in range(l + 1, r):
            if parents[idx]["sec_id"] != parents[idx - 1]["sec_id"]:
                secs += 1
        toc_entries = subs_cnt + (r - l) + secs + (2 if is_vol1 else 1)
        toc_pgs = max(2.0, toc_entries / 22.0)
        overhead = 2.0 + (intro_pages if is_vol1 else 0.0) + secs * 1.45 + toc_pgs
        return content + overhead

    raw_content = pref_w[n]
    approx_total = raw_content + 25 * 1.45 + intro_pages + 32.0
    K = max(1, round((approx_total + 12.0) / target_pages))
    total_with_covers = approx_total + 2.0 * K
    mean_pg = total_with_covers / K
    print(f"Estimated total pages ≈ {total_with_covers:.0f} → K = {K} volumes (target mean ≈ {mean_pg:.1f} pages/vol)", flush=True)

    INF = 1e18
    dp = [[INF] * (n + 1) for _ in range(K + 1)]
    ptr = [[-1] * (n + 1) for _ in range(K + 1)]
    dp[0][0] = 0.0

    for k in range(1, K + 1):
        for i in range(k, n - (K - k) + 1):
            best_cost = INF
            best_j = -1
            mid_sec_penalty = 1800.0 if (i < n and parents[i]["sec_id"] == parents[i - 1]["sec_id"]) else 0.0
            for j in range(k - 1, i):
                if dp[k - 1][j] >= INF:
                    continue
                est = est_vol_pages(j, i, is_vol1=(k == 1))
                diff = est - mean_pg
                cost = dp[k - 1][j] + diff * diff + mid_sec_penalty
                if cost < best_cost:
                    best_cost = cost
                    best_j = j
            dp[k][i] = best_cost
            ptr[k][i] = best_j

    ranges: list[tuple[int, int]] = []
    cur = n
    for k in range(K, 0, -1):
        prev = ptr[k][cur]
        ranges.append((prev, cur))
        cur = prev
    ranges.reverse()

    sec_vol_map: dict[str, list[int]] = {}
    for vi, (l, r) in enumerate(ranges, 1):
        seen_s = []
        for idx in range(l, r):
            sid = parents[idx]["sec_id"]
            if sid not in seen_s:
                seen_s.append(sid)
                sec_vol_map.setdefault(sid, []).append(vi)

    volumes = []
    for vi, (l, r) in enumerate(ranges, 1):
        v_parents = parents[l:r]
        secs_in_vol = []
        for p in v_parents:
            if not secs_in_vol or secs_in_vol[-1]["sec_id"] != p["sec_id"]:
                secs_in_vol.append({
                    "sec_id": p["sec_id"],
                    "title": p["sec_toc"],
                    "header": p["sec_header"],
                    "is_continuation": (len(sec_vol_map[p["sec_id"]]) > 1 and sec_vol_map[p["sec_id"]][0] != vi),
                })

        p_start = v_parents[0]["seq_parent"]
        p_end = v_parents[-1]["seq_parent"]
        s_start = v_parents[0]["subs"][0]["global_sub"]
        s_end = v_parents[-1]["subs"][-1]["global_sub"]
        sub_cnt = sum(len(p["subs"]) for p in v_parents)
        est_pg = round(est_vol_pages(l, r, is_vol1=(vi == 1)))

        ord_plain = VOL_ORDINALS_PLAIN.get(vi, to_ar_num(vi))
        filename = f"الشرح_الموحد_المجلد_{ord_plain}.pdf"

        volumes.append({
            "vol": vi,
            "vol_label_vocalized": VOL_ORDINALS_VOCALIZED.get(vi, f"المُجَلَّدُ {to_ar_num(vi)}"),
            "vol_label_plain": f"المجلد {ord_plain.replace('_', ' ')}",
            "filename": filename,
            "has_introduction": (vi == 1),
            "seq_parent_start": p_start,
            "seq_parent_end": p_end,
            "parent_count": len(v_parents),
            "raw_parent_ids": [p["raw_parent_id"] for p in v_parents],
            "global_sub_start": s_start,
            "global_sub_end": s_end,
            "sub_count": sub_cnt,
            "sections": secs_in_vol,
            "estimated_pages": est_pg,
            "actual_pages": None,
            "file_size_mb": None,
        })

    return {
        "schema": "sharh_muwahhad_printed_volumes_plan_v2",
        "engine": "XeLaTeX (TeX Live 2023) + polyglossia/bidi + perpage + tikz + hyperref",
        "book_title": "الشَّرْحُ المُوَحَّدُ",
        "book_subtitle": "الشَّرْحُ الكَبِيرُ عَلَى مُخْتَصَرِ التَّحْرِيرِ",
        "author": "عبد الله أحمد الحريتي",
        "page_size_cm": "17x24",
        "margins_cm": {"top": 2.5, "right": 1.8, "bottom": 2.0, "left": 1.8, "text_width": 13.4},
        "fonts": {
            "body": "Amiri 14pt (closest open print Naskh fallback for proprietary Lotus Linotype)",
            "matn": "Amiri Bold + FakeBold=1.35 (15pt matn box & inline fakk quotes in #5E1120)",
            "footnotes": "Amiri 12pt (per-page resetting via perpage, 3.35cm right rule)",
            "quran": "Amiri Quran",
            "major_titles": "Aref Ruqaa (42pt framed Bab openers)",
            "running_header": "Tajawal Bold",
        },
        "cover_image": "assets/sharh_muwahhad_cover.jpg",
        "target_pages_per_volume": target_pages,
        "total_active_parents": len(parents),
        "total_active_subs": sum(len(p["subs"]) for p in parents),
        "total_volumes": K,
        "volumes": volumes,
    }


# ---------------------------------------------------------------------------
# Phase 2: Compile One Complete Volume PDF (3 XeLaTeX Passes)
# ---------------------------------------------------------------------------
def export_one_volume(vol_spec: dict, vol_parents: list[dict]) -> dict:
    t0 = time.time()
    vi = vol_spec["vol"]
    PDF_OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_pdf = PDF_OUT_DIR / vol_spec["filename"]

    tex_src = build_volume_tex(vol_spec, vol_parents)

    with tempfile.TemporaryDirectory(prefix=f"xe_vol{vi}_") as tmpdir:
        tex_file = Path(tmpdir) / f"vol_{vi:02d}.tex"
        tex_file.write_text(tex_src, encoding="utf-8")

        last_out = ""
        for p_num in (1, 2, 3):
            proc = subprocess.run(
                ["xelatex", "-interaction=nonstopmode", "-output-directory", tmpdir, str(tex_file)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            last_out = proc.stdout
            if p_num == 3 and proc.returncode != 0:
                err_lines = [ln for ln in last_out.splitlines() if ln.startswith("!") or "Error" in ln][:20]
                print(f"  [Vol {vi}] WARNING exit={proc.returncode}: {err_lines[:6]}", flush=True)

        built_pdf = Path(tmpdir) / f"vol_{vi:02d}.pdf"
        if not built_pdf.exists():
            raise RuntimeError(f"Vol {vi} PDF not produced!\n{last_out[-2000:]}")

        pdf = pymupdf.open(str(built_pdf))
        total_pages = len(pdf)
        toc = pdf.get_toc()
        pdf.save(str(out_pdf), garbage=3, deflate=True)
        pdf.close()

    size_mb = round(out_pdf.stat().st_size / (1024 * 1024), 2)
    elapsed = time.time() - t0
    print(
        f"✓ [Vol {vi:2d}] {vol_spec['filename']} — {total_pages} pages, {size_mb:.2f} MB "
        f"({len(toc)} bookmarks) in {elapsed:.1f}s",
        flush=True,
    )
    return {
        "vol": vi,
        "actual_pages": total_pages,
        "file_size_mb": size_mb,
        "bookmarks_count": len(toc),
    }


def _export_vol_worker(args: tuple[dict, list[dict]]) -> dict:
    return export_one_volume(args[0], args[1])


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="Export الشرح الموحد multi-volume print-ready PDFs via XeLaTeX (v2)")
    parser.add_argument("--measure-only", action="store_true", help="Measure weights and save volume plan only")
    parser.add_argument("--use-existing-plan", action="store_true", help="Build from existing printed_volumes_plan.json")
    parser.add_argument("--volumes", type=str, default="", help="Comma-separated volume numbers to build")
    parser.add_argument("--target-pages", type=int, default=600, help="Target page count per volume (default: 600)")
    parser.add_argument("--workers", type=int, default=4, help="Parallel worker processes")
    args = parser.parse_args()

    if not COVER_IMAGE_PATH.exists():
        print(f"ERROR: Cover image not found at {COVER_IMAGE_PATH}", file=sys.stderr)
        sys.exit(1)

    parents = load_canonical_book_data()
    print(
        f"Loaded {len(parents)} active parent issues, "
        f"{sum(len(p['subs']) for p in parents)} active sub-issues from canonical_order.json",
        flush=True,
    )

    if args.use_existing_plan and PLAN_PATH.exists():
        with open(PLAN_PATH, encoding="utf-8") as f:
            plan = json.load(f)
        print(f"Loaded existing volume plan ({plan['total_volumes']} volumes) from {PLAN_PATH}", flush=True)
    else:
        weights = measure_all_parents(parents, workers=args.workers)
        plan = compute_balanced_volume_plan(parents, weights, target_pages=args.target_pages)
        with open(PLAN_PATH, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)
        print(f"Saved volume plan to {PLAN_PATH}", flush=True)

    print("\n=== VOLUME PLAN SUMMARY ===", flush=True)
    for v in plan["volumes"]:
        secs_str = " | ".join(s["header"] + (" (تتمة)" if s.get("is_continuation") else "") for s in v["sections"])
        print(
            f"  Vol {v['vol']:2d}: {v['filename']:40s} | est={v['estimated_pages']:4d}p | "
            f"parents={v['seq_parent_start']:3d}-{v['seq_parent_end']:3d} ({v['parent_count']:2d}) | "
            f"subs={v['sub_count']:3d} | intro={v['has_introduction']} | {secs_str}",
            flush=True,
        )

    if args.measure_only:
        return

    by_raw = {p["raw_parent_id"]: p for p in parents}
    selected_vols = None
    if args.volumes.strip():
        selected_vols = {int(x.strip()) for x in args.volumes.split(",") if x.strip()}

    tasks = []
    for v in plan["volumes"]:
        if selected_vols and v["vol"] not in selected_vols:
            continue
        v_parents = [by_raw[rid] for rid in v["raw_parent_ids"]]
        tasks.append((v, v_parents))

    t_all = time.time()
    results_by_vol: dict[int, dict] = {}
    max_w = min(args.workers, len(tasks))
    if max_w <= 1:
        for t in tasks:
            r = export_one_volume(t[0], t[1])
            results_by_vol[r["vol"]] = r
    else:
        with ProcessPoolExecutor(max_workers=max_w) as ex:
            futs = [ex.submit(_export_vol_worker, t) for t in tasks]
            for fut in as_completed(futs):
                r = fut.result()
                results_by_vol[r["vol"]] = r

    for v in plan["volumes"]:
        r = results_by_vol.get(v["vol"])
        if r:
            v["actual_pages"] = r["actual_pages"]
            v["file_size_mb"] = r["file_size_mb"]
            v["bookmarks_count"] = r["bookmarks_count"]

    with open(PLAN_PATH, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)

    print(f"\nAll selected volumes exported in {time.time() - t_all:.1f}s. Updated {PLAN_PATH}.", flush=True)


if __name__ == "__main__":
    main()
