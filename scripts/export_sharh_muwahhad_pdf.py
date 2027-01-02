#!/usr/bin/env python3
r"""
Multi-Volume Print-Ready PDF Exporter (XeLaTeX Arabic Publishing Engine) for:
  الشَّرْحُ المُوَحَّدُ أو الشَّرْحُ الكَبِيرُ عَلَى مُخْتَصَرِ التَّحْرِيرِ
  إعداد: عبد الله أحمد الحريتي

v4 (Complete 810 Mutairi Taxonomy — Four Usuli Classifications & Clean Heritage Print):
  Reads EXCLUSIVELY from `data/mutairi_810/` (`books_manifest.json`, `intro.json`,
  `issues/issue_001.json`..`issue_810.json`, `outro.json`).
  - Single-source-of-truth Book Title Configuration (`BOOK_TITLE_USE_MAIN`, etc.)
  - Natural usuli issue & chapter titles (zero mechanical `[N]` / `N.M` tags)
  - Full support for all 4 issue classifications (`fakk_only`, `merged_context`,
    `dispute_single`, `dispute_branched`) with dynamic pillar numbering
  - Mutairi-style multi-paragraph `matn_text` with RTL sub-level indentation
  - All 117 section/chapter intros + intro-matn intro + exactly 2 term definitions
    («الفصل» in Vol 1, «الباب» in Vol 3)
  - Optional `--dump-tex-dir` for linguistic & typographic auditing

Specifications (Heritage Print Layout Preserved 100%):
  - 17 x 24 cm Portrait, symmetric wide text area (textwidth = 13.4 cm)
  - Twin running header lines spanning exact 13.4 cm with star-cornered outer
    page-number box (odd: current section/bab; even: running book title)
  - Bottom-of-page footnotes restarting at (١) on EVERY page via perpage,
    with 3.35 cm right-aligned separator rule
  - High-contrast Matn font (\matnfont = Amiri Bold + FakeBold=1.35 in #5E1120)
  - Framed Bab Opener pages (double burgundy+gold border, Aref Ruqaa title)
  - Safe heading protection (\safeneedspace + \nopagebreak)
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
MUTAIRI_810_DIR = REPO_ROOT / "data" / "mutairi_810"
MANIFEST_PATH = MUTAIRI_810_DIR / "books_manifest.json"
ISSUES_DIR = MUTAIRI_810_DIR / "issues"
INTRO_JSON_PATH = MUTAIRI_810_DIR / "intro.json"
OUTRO_JSON_PATH = MUTAIRI_810_DIR / "outro.json"
PLAN_PATH_PRIMARY = MUTAIRI_810_DIR / "printed_volumes_plan.json"
PLAN_PATH_COMPAT = REPO_ROOT / "data" / "unified" / "printed_volumes_plan.json"
ISSUE_GROUPS_MAP_PATH = REPO_ROOT / "data" / "issue_groups_map.json"
COVER_IMAGE_PATH = REPO_ROOT / "assets" / "sharh_muwahhad_cover.jpg"
PDF_OUT_DIR = REPO_ROOT / "sharh_muwahhad_pdf"

AXIS_ORDINALS_AR = {
    1: "الأول", 2: "الثاني", 3: "الثالث", 4: "الرابع",
    5: "الخامس", 6: "السادس", 7: "السابع", 8: "الثامن",
    9: "التاسع", 10: "العاشر", 11: "الحادي عشر", 12: "الثاني عشر",
}


def ar_axis_ordinal(n: int) -> str:
    return AXIS_ORDINALS_AR.get(int(n), to_ar_num(n))


def load_active_issue_groups() -> tuple[list[dict], dict[int, dict]]:
    """Load active unified groups from data/issue_groups_map.json.
    Returns (active_groups_list, issue_num_to_group_map).
    """
    if not ISSUE_GROUPS_MAP_PATH.exists():
        return [], {}
    raw = json.loads(ISSUE_GROUPS_MAP_PATH.read_text(encoding="utf-8"))
    active_groups: list[dict] = []
    by_member: dict[int, dict] = {}
    for g in raw.get("groups") or []:
        if g.get("status") != "active":
            continue
        active_groups.append(g)
        for num in g.get("issue_numbers") or []:
            by_member[int(num)] = g
    return active_groups, by_member


# ---------------------------------------------------------------------------
# Book Title Configuration (Single Source of Truth)
# ---------------------------------------------------------------------------
# Official sole title: «الشرح الكبير على مختصر التحرير»
BOOK_TITLE_USE_MAIN = True
BOOK_TITLE_MAIN_LINE1_VOC = "الشَّرْحُ الكَبِيرُ"
BOOK_TITLE_MAIN_LINE2_VOC = "عَلَى مُخْتَصَرِ التَّحْرِيرِ"
BOOK_TITLE_MAIN_VOC = "الشَّرْحُ الكَبِيرُ عَلَى مُخْتَصَرِ التَّحْرِيرِ"
BOOK_TITLE_MAIN_PLAIN = "الشرح الكبير على مختصر التحرير"
BOOK_TITLE_CONJUNCTION = ""
BOOK_TITLE_SUB_VOC = ""
BOOK_TITLE_SUB_PLAIN = ""
BOOK_AUTHOR = "عبد الله أحمد الحريتي"

ALLOWED_TERM_DEF_CHAPTER_KEYS = {"2.01", "5.02"}

PILLAR_ORDINALS = [
    "أولاً",
    "ثانياً",
    "ثالثاً",
    "رابعاً",
    "خامساً",
    "سادساً",
    "سابعاً",
]

MATN_INTRO_SECTION_INTRO = {
    "paragraphs": [
        "يفتتح المصنّف رحمه الله متنه بمقدمةٍ موجزةٍ جامعةٍ يستهلّها بحمد الله تعالى والصلاة على نبيه ﷺ، ثم يبيّن فيها سبب تأليف «مختصر التحرير»، ومكانته من أصل القاضي علاء الدين المرداوي «التحرير»، والاصطلاحَ المنهجيَّ الدقيق الذي التزمه في الكتاب كله في حكاية المعتمد والأوجه والأقوال؛ مما يجعل إتقان هذه المقدمة مفتاحاً لفهم عبارات المتن في سائر أبوابه وفصوله."
    ]
}


def get_running_book_title() -> str:
    return BOOK_TITLE_MAIN_PLAIN


def get_book_pdf_title(vol_label_plain: str = "") -> str:
    base = get_running_book_title()
    return f"{base} — {vol_label_plain}" if vol_label_plain else base


def get_title_page_heading_tex() -> list[str]:
    if BOOK_TITLE_USE_MAIN:
        return [
            r"  {\ruqaafont\bfseries\fontsize{36pt}{50pt}\selectfont\textcolor{burgundy}{" + tex_esc(BOOK_TITLE_MAIN_LINE1_VOC) + r"}}\\[0.28cm]",
            r"  {\ruqaafont\bfseries\fontsize{27pt}{39pt}\selectfont\textcolor{burgundy}{" + tex_esc(BOOK_TITLE_MAIN_LINE2_VOC) + r"}}\\[0.70cm]",
        ]
    return [
        r"  {\ruqaafont\bfseries\fontsize{30pt}{44pt}\selectfont\textcolor{burgundy}{" + tex_esc(BOOK_TITLE_MAIN_VOC) + r"}}\\[0.55cm]",
    ]


# ---------------------------------------------------------------------------
# Arabic Numerals & Ordinals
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
}

BRANCH_ORD_AR = {
    1: "الأول", 2: "الثاني", 3: "الثالث", 4: "الرابع",
    5: "الخامس", 6: "السادس", 7: "السابع", 8: "الثامن",
    9: "التاسع", 10: "العاشر", 11: "الحادي عشر", 12: "الثاني عشر",
    13: "الثالث عشر", 14: "الرابع عشر", 15: "الخامس عشر",
}
BRANCH_ORD_MAP = {v: k for k, v in BRANCH_ORD_AR.items()}
BRANCH_ORD_MAP.update({
    "الأولى": 1, "الثانية": 2, "الثالثة": 3, "الرابعة": 4,
    "الخامسة": 5, "السادسة": 6, "السابعة": 7, "الثامنة": 8,
})
BRANCH_TAG_RE = re.compile(
    r"^\s*\[(?:في\s+)?الفرع\s+(الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|الحادي عشر|الثاني عشر|الثالث عشر|الرابع عشر|الخامس عشر|الأولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة)"
    r"(?:\s*[:：]\s*([^\]]+))?\]\s*"
)


def to_ar_num(val) -> str:
    return str(val).translate(AR_DIGIT_TABLE)


# ---------------------------------------------------------------------------
# Approved Introduction (Volume 1 ONLY — Zero legacy numbers, pure 810 alignment)
# ---------------------------------------------------------------------------
INTRO_TITLE = "المقدمة"
INTRO_BASMALAH = "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ"

INTRO_BLOCKS: list[tuple[str, str]] = [
    ("p", "الحمد لله الذي أنزل الكتاب تبياناً لكل شيء وهدىً ورحمةً للمؤمنين، وفقه في الدِّين مَن أراد به خيراً من عباده الصالحين، ورفع درجات أهل العلم المستنبطين لأحكام شرعه المبين، فقال جلَّ شأنه: ﴿يَرْفَعِ اللَّهُ الَّذِينَ آمَنُوا مِنْكُمْ وَالَّذِينَ أُوتُوا الْعِلْمَ دَرَجَاتٍ﴾ [المجادلة: ١١]، نحمده سبحانه على ما علَّم وهدى، ونشكره على ما أولى من النعم وأسدَى، إذ هو سبحانه كما أثنى على نفسه، لا يُحصي عبدٌ ثناءً على ربه."),
    ("p", "وأشهد أن لا إله إلا الله وحده لا شريك له، له الخلق والأمر، وله الحكم والشرع، وأشهد أن نبينا محمداً عبده ورسوله، بعثه الله بجوامع الكلم، وبيَّن بقوله وفعله وتقريره معاني التنزيل ومقاصد الأحكام، صلى الله وسلم وبارك عليه، وعلى آله وأصحابه أئمة الهدى وحملة الوحي، وأعلمِ الأمة بموارد النصوص ومآخذ الفقه، وعلى التابعين لهم بإحسان إلى يوم الدين."),
    ("p", "أما بعد:"),
    ("p", "فإن العلم بأحكام الشريعة من أجلِّ القربات وأشرفِ ما صُرفت فيه الأعمار والأوقات؛ إذ به تُعرف حدود الحلال والحرام، وتصح العبادات والمعاملات، وتستقيم أحوال الناس في معاشهم ومعادهم. ولما كانت نصوص الكتاب والسنة محصورة الألفاظ، وكانت الحوادث والنوازل متجددةً لا تقف عند حد، أودع الله عز وجل في خطابه الشرعي من المعاني الكلية والعلل الجامعة ما يفي بحكم كل واقعة إلى قيام الساعة، وردَّ الناس عند الاشتباه إلى أهل العلم والاستنباط، فقال تعالى: ﴿وَلَوْ رَدُّوهُ إِلَى الرَّسُولِ وَإِلَى أُولِي الْأَمْرِ مِنْهُمْ لَعَلِمَهُ الَّذِينَ يَسْتَنْبِطُونَهُ مِنْهُمْ﴾ [النساء: ٨٣]."),
    ("p", "ولا سبيل إلى صحة هذا الاستنباط وسلامته من الغلط إلا بعلم أصول الفقه؛ فهو العلم الذي تُعرف به أدلة الفقه الإجمالية، ووجوه دلالتها على الأحكام، وحال المستدل بها. فبه يميز الفقيه الصحيحَ من الفاسد في الاستدلال، ويعرف مراتب الأدلة من الكتاب والسنة والإجماع والقياس والاستدلال، ويفرِّق في دلالات الألفاظ بين النص والظاهر والمجمل والمبيَّن، وبين العام والخاص والمطلق والمقيد والمنطوق والمفهوم، ويهتدي إلى مسالك العلة الصحيحة وما يرد عليها من القوادح، ويعرف وجوه الجمع والترجيح عند تعارض الظواهر. وقد كانت هذه القواعد حاضرةً في نفوس الصحابة والتابعين رضي الله عنهم بالسليقة العربية ومشاهدة التنزيل؛ فلما اتسعت البلدان، وضعفت السليقة، وكثرت الأقوال والمناظرات، احتاج الأئمة إلى تدوين هذا العلم وضبط قواعده؛ حتى صار للفقيه كالميزان الذي يزن به الحجج، فلا يستغني عنه طالب فقهٍ يريد أن يعبد الله ويدعو إليه على بصيرة، كما قال تعالى: ﴿قُلْ هَذِهِ سَبِيلِي أَدْعُو إِلَى اللَّهِ عَلَى بَصِيرَةٍ أَنَا وَمَنِ اتَّبَعَنِي﴾ [يوسف: ١٠٨]."),
    ("p", "وقد كان لعلماء الحنابلة رحمهم الله عنايةٌ بالغة بهذا العلم، جروا فيها على أصول إمام المذهب أبي عبد الله أحمد بن محمد بن حنبل (ت ٢٤١هـ) في تعظيم نصوص الكتاب والسنة، وتقديمها على ما سواها، والأخذ بإجماع الصحابة وبقول الواحد منهم إذا لم يُعلم له مخالف، وإعمال القياس الصحيح عند الحاجة، ومراعاة المصالح الشرعية وسدِّ الذرائع المفضية إلى المحرمات، مع الورع في الفتيا والتوقف عند تكافؤ الأدلة. فابتدأ متقدمو الأصحاب باستخراج أصول الإمام أحمد من غضون مسائله ونصوصه، كما فعل أبو بكر الخلَّال (ت ٣١١هـ)، وأبو الحسن التميمي، وأبو عبد الله بن حامد (ت ٤٠٣هـ). ثم صُنِّفت الكتب المبسوطة في أصول المذهب، فوضع القاضي أبو يعلى محمد بن الحسين بن الفراء (ت ٤٥٨هـ) كتابه «العُدَّة في أصول الفقه» فجمع فيه روايات الإمام وأوجه الأصحاب وحججهم، وتبعه تلميذاه أبو الخطاب محفوظ بن أحمد الكَلْوَذَانِيّ (ت ٥١٠هـ) في كتابه «التمهيد»، وأبو الوفاء علي بن عقيل البغدادي (ت ٥١٣هـ) في كتابه الكبير «الواضح»."),
    ("p", "ثم جاء موفق الدين أبو محمد عبد الله بن أحمد بن قدامة المقدسي (ت ٦٢٠هـ) فصنَّف كتابه المشهور «روضة الناظر وجُنَّة المناظر»، فأقبل عليه طلبة المذهب وعلماؤه قراءةً وشرحاً واختصاراً، وكان من أجلِّ مَن خدمه نجم الدين سليمان بن عبد القوي الطُّوفِيّ (ت ٧١٦هـ) في مختصره وشرحه «شرح مختصر الروضة». وجمع آل تيمية الثلاثة — مجد الدين عبد السلام (ت ٦٥٢هـ)، وولده شهاب الدين عبد الحليم (ت ٦٨٢هـ)، وحفيده شيخ الإسلام تقي الدين أحمد بن تيمية (ت ٧٢٨هـ) — كتابهم الحافل «المسوَّدة في أصول الفقه»، مع ما بسطه شيخ الإسلام وتلميذه شمس الدين ابن قيم الجوزية (ت ٧٥١هـ) في مصنفاتهما من تحرير الموافقة بين صريح المعقول وصحيح المنقول، وتصفية مسائل الأصول من التكلفات الدخيلة عليها. ثم جمع شمس الدين محمد بن مفلح المقدسي (ت ٧٦٣هـ) خلاصة ما سبقه من كتب الأصحاب وغيرهم في كتابه الجامع «أصول الفقه»، وتلاه ابن قاضي الجبل (ت ٧٧١هـ) وابن اللَّحَّام (ت ٨٠٣هـ)، إلى أن انتهى تحرير المذهب في الفقه والأصول إلى القاضي علاء الدين أبي الحسن علي بن سليمان المَرْدَاوِيّ (ت ٨٨٥هـ)، فلخَّص مادة كتاب ابن مفلح وأصول الأصحاب في متنه «تحرير المنقول وتهذيب علم الأصول»، ثم شرحه شرحاً واسعاً في كتابه «التحبير شرح التحرير» حرَّر فيه النقول وصحَّح المعتمد في المذهب."),
    ("p", "ولما كان متن «تحرير المنقول» قد اشتمل على ذكر جملةٍ من الأقوال والخلافات، قصد العلامة تقي الدين محمد بن أحمد الفتوحي المصري المعروف بابن النَّجَّار (ت ٩٧٢هـ) — صاحب «منتهى الإرادات» في الفقه — إلى اختصاره في متنه المشهور «مختصر التحرير» المسمى «الكوكب المنير»، فاقتصر فيه على ما قدَّمه المرداوي أو كان عليه أكثر الأصحاب، وحذف منه القول الثاني وعزو الأقوال إلى قائليها إلا لفائدة تزيد على مجرد معرفة الخلاف، وجعل لنفسه اصطلاحاً دقيقاً التزمه في الكتاب كله؛ فمتى أطلق الحكم فهو المعتمد المقدم، ومتى قال «في وجه» فالمقدم غيره، ومتى قال «في قول» أو «على قول» فلقوة الخلاف أو اختلاف الترجيح أو إطلاق القولين بلا تصحيح وقف عليه. فجاء المتن على صغر حجمه حاوياً لأصول الفن وقواعده ومسائله في مقدمةٍ وأبوابٍ وفصولٍ متتابعةٍ تضمُّ ثمانمئةٍ وعشرَ مسائلَ أصوليةٍ وخاتمةً، وصار عمدة الدرس الأصولي عند متأخري الحنابلة كما صار كتابه «المنتهى» عمدتهم في الفقه."),
    ("p", "وبقدر ما حازه «مختصر التحرير» من الإيجاز وحُسن السبك، عظمت حاجة قارئه إلى شرحه وفكِّ عبارته؛ لأن مصنفه رحمه الله ضمَّن ألفاظه الموجزة قيوداً دقيقة ومحترزاتٍ مقصودة، وربما أشار بحرف عطفٍ أو ضميرٍ أو مثالٍ وجيز إلى مسألة كاملة أو فرعٍ فقهي ينبني عليها، فلا يتبين مراد المتن على وجهه إلا بشرحٍ يحلُّ ألفاظه، ويكشف عن محترزات حدوده، ويذكر أدلة مسائله، وينسب الأقوال المجردة إلى أصحابها. وقد تولى ابن النجار نفسه شرح متنه في كتابه الجليل «شرح الكوكب المنير» فبيَّن مقاصده وبسط مسائله، ثم شرحه بعده الشيخ شهاب الدين أحمد بن عبد الله البَعْلِيّ الدمشقي (ت ١١٨٩هـ) في شرحٍ لطيفٍ سمَّاه «الذُّخْر الحرير بشرح مختصر التحرير» اختصر فيه فوائد شرح المصنف بعبارة واضحة قريبة."),
    ("p", "غير أن المشتغل بهذا المتن يحتاج مع هذين الشرحين إلى الرجوع الدائم إلى أصل الكتاب وهو «التحبير» للمرداوي، وإلى كتاب ابن مفلح وأمهات كتب الأصحاب المتقدمة؛ لاستتمام الروايات والأوجه في المذهب، ومعرفة من قال بكل قول، والوقوف على تمام الحجج والاعتراضات والأجوبة عنها، وتحصيل الأمثلة الفقهية الموافقة لأصول الحنابلة. ومن هنا نشأت الرغبة في جمع هذا الكتاب الموسوم بـ«الشرح الكبير على مختصر التحرير»؛ ليجتمع فيه لطالب العلم والباحث فكُّ عبارة المتن، وتحرير المذهب، وحكاية الأقوال بعزوها، وبسط الأدلة ومناقشتها، على ترتيبٍ واحدٍ مطَّردٍ من أول الكتاب إلى خاتمته، باستيعاب مسائل المتن الثمانمئة والعشر كاملةً، مع جمع المباحث المترابطة في سياقٍ واحدٍ مقسَّمٍ إلى محاورَ متصلةٍ تصون وحدة المسألة وتُبقي نصوصها وشروحها حرفياً من غير اختصار."),
    ("h", "المصادر المعتمدة في الشرح"),
    ("p", "اعتمد هذا الشرح في مادته العلمية وتحرير مسائله وعزو أقواله وأدلته على عشرة مصادر من كتب أصول الحنابلة المعتمدة:"),
    ("p", "أولها وأخصُّها بالمتن شرحُ مؤلفه نفسه: «شرح الكوكب المنير» لابن النجار الفتوحي، ومعه شرح الشيخ أحمد بن عبد الله البعلي «الذخر الحرير بشرح مختصر التحرير»؛ وعليهما كان الاعتماد الأول في حلِّ ألفاظ المتن، وبيان قيوده وضمائره، ومعرفة مراد المصنف من تراكيبه وأمثلته."),
    ("p", "وثانيها أصل المختصر ومعدن نقوله: «التحبير شرح التحرير» للقاضي علاء الدين المرداوي، ومعه الكتاب الذي استمد منه المرداوي عامة مادته وهو «أصول الفقه» لشمس الدين ابن مفلح المقدسي؛ ومنهما استُوفي تحرير الصحيح المعتمد في المذهب، وتفصيل الروايات والأوجه عن الإمام أحمد وأصحابه، وتسمية القائلين بكل قول من علماء المذاهب."),
    ("p", "وثالثها أمهات كتب الأصحاب المتقدمة: «العُدَّة في أصول الفقه» للقاضي أبي يعلى، و«التمهيد في أصول الفقه» لأبي الخطاب الكلوذاني، و«الواضح في أصول الفقه» لأبي الوفاء ابن عقيل، و«شرح مختصر الروضة» لنجم الدين الطوفي، و«المسوَّدة في أصول الفقه» لآل تيمية مع مباحث شيخ الإسلام ابن تيمية وتلميذه ابن القيم فيما يتصل بموضوعات الكتاب؛ وبها استُكمل بسط الأدلة والمناقشات، وتحقيق المسائل الاعتقادية المبحوثة في مقدمات الأصول وأبوابها، وتصحيح الفروع الممثَّل بها على مذهب الحنابلة."),
    ("p", "ورابعها كتاب «إتحاف ذوي البصائر بشرح روضة الناظر» للشيخ عبد الكريم بن علي النملة (ت ١٤٣٥هـ) رحمه الله، حيثُ استُفيد منه في تقريب صور بعض المسائل وتوضيح أمثلتها، مع ردِّ الترجيح وتحرير المذهب في كل موضع إلى ما قرره المرداوي وابن النجار."),
    ("h", "منهج العمل في الشرح"),
    ("p", "سار العمل في هذا الشرح على خطة علمية محكمة التُزمت في جميع أبواب الكتاب وفصوله، وهي مبنية على الأمور الآتية:"),
    ("p", "الأول: متابعة متن «مختصر التحرير» على تبويبه الأصلي وترتيبه الحرفي من مقدمة المتن إلى خاتمته، واستيعاب جميع مسائله الثمانمئة والعشر كاملةً من غير إخلالٍ بحرفٍ من ألفاظ المتن، مع تفقير عباراته على نحوٍ يبرز تقسيماته وفروعه. وقد صُدِّر كل قسمٍ وبابٍ وفصلٍ — وكذا مقدمة المتن — بتمهيدٍ موجزٍ يعرّف القارئ بمضمونه ومحاوره ووجه ارتباط مسائله قبل الشروع في تفاصيلها، مع ذكر المعنى اللغوي والاصطلاحي لكلمة «الفصل» مرةً واحدةً عند أول فصلٍ في الكتاب، ومعنى كلمة «الباب» مرةً واحدةً عند أول بابٍ فيه دون تكرارٍ في سائر الأبواب والفصول."),
    ("p", "الثاني: مراعاة الطبيعة الأصولية لكل مسألةٍ في عرض أركان شرحها من غير تكلّفٍ ولا حشو؛ وذلك على أربعة أصناف منهجية منضبطة:"),
    ("li", "١. المسائل الاتفاقية والاصطلاحية والبيانية (التي لا خلاف فيها): تُعرض مباشرة كبيانٍ وتقريرٍ منهجيٍّ واحدٍ عبر إيراد المتن المشكول وفكِّ عبارته مصهوراً مع أمثلته وتطبيقاته، مع ذكر قيوده وضوابطه إن وُجدت، دون إقحام عناوين خلافٍ مصطنعة."),
    ("li", "٢. المسائل التابعة المتصلة بغيرها: يُورد متنها المشكول وفكُّ عبارتها مصهوراً مع الأمثلة، مع صندوقِ ربطٍ علميٍّ واضحٍ يحيل القارئ إلى المسألة المتكاملة التي يندرج تفصيلها في سياقها بعنوانها الأصولي الطبيعي."),
    ("li", "٣. المسائل الخلافية المفردة: يُستوفى الكلام فيها على نسقٍ محكم: فكُّ العبارة مصهوراً مع الأمثلة وتحرير محل النزاع، ثم أقوال العلماء مع التنصيص الواضح على المعتمد في مذهب الحنابلة، ثم الأدلة والمناقشة بإفراد كل قولٍ بأدلته ووجه الدلالة والاعتراضات والأجوبة، ثم سبب الخلاف، ثم ثمرة الخلاف، ثم القيود والشروط والضوابط."),
    ("li", "٤. المسائل الخلافية ذات الفروع: يُفكّ فيها المتن مصهوراً مع الأمثلة، ثم يُفرَد كل فرعٍ تحت «ثانياً: فروع المسألة» بتسلسلٍ واحدٍ محكم قبل الانتقال إلى الفرع التالي: عنوان الفرع وبيانه المباشر، ثم تحرير محل النزاع إن احتاج إليه، ثم أقوال العلماء للخلاف الحقيقي فقط، ثم الأدلة ومناقشتها، فسبب الخلاف، فثمرته، ثم تُختم المسألة بجمع قيودها وشروطها وضوابطها."),
    ("p", "الثالث: العناية بضبط النصوص وتوثيقها؛ فكُتبت الآيات القرآنية برسم المصحف الشريف وضبطه التام مع عزوها إلى سورها وأرقام آياتها، وشُكِّل من ألفاظ الشرح والأعلام ما يُخشى فيه اللبس أو التصحيف من غير إثقالٍ للنص، وحُرِّرت العبارة بلغة عربية واضحة تجري على أسلوب أهل العلم في شروحهم، مع توثيق مادة كل مسألة في الحواشي السفلية بعزوها إلى مصادرها بالجزء والصفحة."),
    ("p", "وأسأل الله الكريم ربَّ العرش العظيم أن يتقبل هذا العمل بقبولٍ حسن، وأن يجعله خالصاً لوجهه، نافعاً لمن قرأه أو نظر فيه من طلبة العلم والباحثين، وأن يغفر لي ولوالديَّ ولمشايخي ولعلماء الإسلام الذين حفظ الله بهم هذا الدين؛ فما كان فيه من صوابٍ فمن الله وحده وبفضله وتوفيقه، وما كان فيه من خطأ أو تقصيرٍ فمن نفسي والشيطان، والله ورسوله منه بريئان."),
    ("p", "وصلى الله وسلم وبارك على نبينا محمد، وعلى آله وصحبه أجمعين، والحمد لله رب العالمين."),
]
INTRO_SIG_LINE1 = "إعداد"
INTRO_SIG_LINE2 = BOOK_AUTHOR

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
    "^": r"\textasciicum{}",
    "~": r"\textasciitilde{}",
}
TEX_ESCAPE_MAP["^"] = r"\textasciicircum{}"
TEX_ESCAPE_RE = re.compile(r"([\\{}$&#%_^~])")
QURAN_RE = re.compile(r"(﴿[^﴾]+﴾)")
INLINE_TOKEN_RE = re.compile(r"(﴿[^﴾]+﴾|«[^»]+»)")
DIAC_RE = re.compile(r"[\u064B-\u065F\u0670]")
MATN_CUE_RE = re.compile(r"(?:^|[\s،؛:\.\(\)\-])(?:و|ف|ب|ل)?قوله\s*[:：]?\s*$")
NON_MATN_CUE_RE = re.compile(r"(?:تعالى|سبحانه|عز\s+وجل|ﷺ|صلى\s+الله\s+عليه\s+وسلم|النبي|رسول\s+الله|حديث|أثر|الشاعر)\s*[:：]?\s*$")


def tex_esc(s: str) -> str:
    txt = to_ar_num(str(s or ""))
    txt = txt.replace("\r", "").replace("\t", " ")
    out = TEX_ESCAPE_RE.sub(lambda m: TEX_ESCAPE_MAP[m.group(1)], txt)
    out = out.replace("←", r"$\leftarrow$").replace("→", r"$\rightarrow$").replace("↔", r"$\leftrightarrow$")
    return out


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
    txt = to_ar_num(str(s or "").strip())
    if not txt:
        return ""

    def _esc_nb(chunk: str) -> str:
        esc = tex_esc(chunk)
        return re.sub(
            r"\[([^\[\]\n]{2,32}?):\s*([٠-٩0-9]+(?:[–\-،,\s]*[٠-٩0-9]+)*)\]",
            lambda m: r"\mbox{[" + m.group(1) + ":~" + m.group(2) + "]}",
            esc,
        )

    def _format_with_quran(chunk: str, use_nb: bool = False) -> str:
        qparts = QURAN_RE.split(chunk)
        qout = []
        for qp in qparts:
            if not qp:
                continue
            if qp.startswith("﴿") and qp.endswith("﴾"):
                qout.append(r"\quran{" + tex_esc(qp) + "}")
            else:
                qout.append(_esc_nb(qp) if use_nb else tex_esc(qp))
        return "".join(qout)

    if not highlight_matn_quotes:
        return _format_with_quran(txt, use_nb=True)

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
            is_lemma = (not is_non_matn) and is_actual_matn_lemma(inner, norm_matn, matn_tokens)
            if is_lemma:
                out.append(r"\matnquote{" + _format_with_quran(seg, use_nb=False) + "}")
            else:
                out.append(_format_with_quran(seg, use_nb=True))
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
        parts = [x.strip() for x in re.split(r"[،,]+", p_txt) if x.strip()]
        if len(parts) <= 1:
            return r"\mbox{\RL{(\RL{" + tex_esc(v_txt) + r"}/~\RL{" + tex_esc(p_txt) + r"})}}"
        first = r"\mbox{\RL{(\RL{" + tex_esc(v_txt) + r"}/~\RL{" + tex_esc(parts[0]) + r"}،}}"
        mids = [r"\mbox{\RL{\RL{" + tex_esc(pt) + r"}،}}" for pt in parts[1:-1]]
        last = r"\mbox{\RL{\RL{" + tex_esc(parts[-1]) + r"})}}"
        return " ".join([first] + mids + [last])

    def _rl_p(p_txt: str) -> str:
        parts = [x.strip() for x in re.split(r"[،,]+", p_txt) if x.strip()]
        if len(parts) <= 1:
            return r"\mbox{\RL{(ص~\RL{" + tex_esc(p_txt) + r"})}}"
        first = r"\mbox{\RL{(ص~\RL{" + tex_esc(parts[0]) + r"}،}}"
        mids = [r"\mbox{\RL{\RL{" + tex_esc(pt) + r"}،}}" for pt in parts[1:-1]]
        last = r"\mbox{\RL{\RL{" + tex_esc(parts[-1]) + r"})}}"
        return " ".join([first] + mids + [last])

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
        return f"{base_tex}~{ref_tex}"
    return base_tex


AR_TO_ASCII_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
PAGE_RANGE_RE = re.compile(r"^([0-9]+)(?:\s*[–\-]\s*([0-9]+))?$")


def _extract_citation_parts(c: dict) -> tuple[str, str, str, str, str]:
    """Return (book_key, book_name, vol_norm_ar, pages_core_ar, note_suffix)."""
    bk = str(c.get("bookKey") or "").strip()
    raw_book = str(c.get("book") or "").strip()
    vol = c.get("vol")
    pages = str(c.get("pages") or "").strip()
    pages_ar = to_ar_num(pages)
    pages_norm = re.sub(r"ج\s*([٠-٩]+)\s*ص\s*([٠-٩]+(?:[–\-][٠-٩]+)?)", r"\1/\2", pages_ar)
    vol_str = str(vol).strip() if vol is not None else ""

    vol_ar = ""
    p_core = ""
    note_part = ""

    if vol_str:
        vol_ar = to_ar_num(vol_str)
        p_clean = re.sub(r"^ص\.?\s*", "", pages_norm).strip()
        m_note = re.match(r"^([^\(]+?)\s*(\(.+\))$", p_clean)
        if m_note:
            p_core = m_note.group(1).strip()
            note_part = m_note.group(2).strip()
        else:
            p_core = p_clean
    else:
        m_vp = re.match(r"^([٠-٩]+)\s*/\s*([^\(]+?)(?:\s*(\(.+\)))?$", pages_norm)
        if m_vp:
            vol_ar = m_vp.group(1).strip()
            p_core = m_vp.group(2).strip()
            note_part = (m_vp.group(3) or "").strip()
        else:
            p_clean = re.sub(r"^ص\.?\s*", "", pages_norm).strip()
            m_note = re.match(r"^([^\(]+?)\s*(\(.+\))$", p_clean)
            if m_note:
                p_core = m_note.group(1).strip()
                note_part = m_note.group(2).strip()
            else:
                p_core = p_clean

    return bk, raw_book, vol_ar, p_core, note_part


def _merge_page_specs(page_cores: list[str]) -> str:
    """Merge and consolidate numeric page numbers/ranges cleanly while preserving any non-numeric specs."""
    intervals: list[tuple[int, int]] = []
    extras: list[str] = []
    seen_extras: set[str] = set()

    for core in page_cores:
        for tok in re.split(r"[،,]+", core):
            t = tok.strip()
            if not t:
                continue
            t_ascii = t.translate(AR_TO_ASCII_DIGITS)
            m = PAGE_RANGE_RE.match(t_ascii)
            if m:
                s_i = int(m.group(1))
                e_i = int(m.group(2)) if m.group(2) is not None else s_i
                if e_i >= s_i:
                    intervals.append((s_i, e_i))
                    continue
            if t not in seen_extras:
                seen_extras.add(t)
                extras.append(t)

    merged_strs: list[str] = []
    if intervals:
        intervals.sort()
        cur_s, cur_e = intervals[0]
        for s_i, e_i in intervals[1:]:
            if s_i <= cur_e + 1:
                cur_e = max(cur_e, e_i)
            else:
                merged_strs.append(
                    f"{to_ar_num(cur_s)}–{to_ar_num(cur_e)}" if cur_e > cur_s else to_ar_num(cur_s)
                )
                cur_s, cur_e = s_i, e_i
        merged_strs.append(
            f"{to_ar_num(cur_s)}–{to_ar_num(cur_e)}" if cur_e > cur_s else to_ar_num(cur_s)
        )

    merged_strs.extend(extras)
    return "، ".join(merged_strs)


def merge_citations_by_book_vol(citations: list[dict]) -> list[dict]:
    """Consolidate citations sharing the same (bookKey/book, vol) into a single merged citation."""
    ordered_keys: list[tuple[str, str, str]] = []
    grouped: dict[tuple[str, str, str], dict] = {}

    for c in citations or []:
        if not isinstance(c, dict):
            continue
        bk, raw_book, vol_ar, p_core, note_part = _extract_citation_parts(c)
        if not bk and not raw_book:
            continue
        # Keep citations with distinct parenthetical notes separate if notes differ
        key = (bk or raw_book, vol_ar, note_part)
        if key not in grouped:
            ordered_keys.append(key)
            grouped[key] = {
                "bookKey": bk,
                "book": raw_book,
                "vol": vol_ar if vol_ar else None,
                "page_cores": [],
                "note": note_part,
            }
        if p_core:
            grouped[key]["page_cores"].append(p_core)

    merged_list: list[dict] = []
    for key in ordered_keys:
        g = grouped[key]
        p_merged = _merge_page_specs(g["page_cores"])
        pages_final = f"{p_merged} {g['note']}".strip() if (p_merged and g["note"]) else (p_merged or g["note"])
        merged_list.append({
            "bookKey": g["bookKey"],
            "book": g["book"],
            "vol": g["vol"],
            "pages": pages_final,
        })
    return merged_list


def split_citations_into_groups_tex(citations: list[dict]) -> dict[int, str]:
    merged_cits = merge_citations_by_book_vol(citations)
    buckets: dict[int, list[str]] = {1: [], 2: [], 3: []}
    seen: set[str] = set()
    for c in merged_cits:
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


def parse_branch_prefix(text: str) -> tuple[int | None, str, str]:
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
    ad_list = elements.get("adillah_wa_munaqashah") or []
    raw_branches = elements.get("branches")
    if isinstance(raw_branches, list) and raw_branches:
        agreed_adillah: list[dict] = []
        for g in ad_list:
            if not isinstance(g, dict):
                continue
            raw_ol = str(g.get("opinion_label") or "").strip()
            m_ag = AGREED_TAG_RE.match(raw_ol)
            if m_ag:
                g_clean = dict(g)
                g_clean["clean_opinion_label"] = raw_ol[m_ag.end():].strip()
                agreed_adillah.append(g_clean)
        structured: list[dict] = []
        for idx, b in enumerate(raw_branches, 1):
            if not isinstance(b, dict):
                continue
            b_ord = int(b.get("ord") or idx)
            is_disp = bool(b.get("is_disputed", True))
            aq_items = []
            if is_disp:
                for q in (b.get("aqwal") or []):
                    if isinstance(q, dict):
                        qc = dict(q)
                        qc.setdefault("clean_label", str(q.get("label") or "").strip())
                        aq_items.append(qc)
            ad_items = []
            for g in (b.get("adillah") or []):
                if isinstance(g, dict) and (g.get("proofs") or []):
                    gc = dict(g)
                    gc.setdefault("clean_opinion_label", str(g.get("opinion_label") or "").strip())
                    ad_items.append(gc)
            r_items = []
            if is_disp:
                for r in (b.get("sabab_al_khilaf") or []):
                    if isinstance(r, dict):
                        rc = dict(r)
                        rc.setdefault("clean_title", str(r.get("title") or "").strip())
                        r_items.append(rc)
            f_items = []
            if is_disp:
                for fr in (b.get("thamarat_al_khilaf") or []):
                    if isinstance(fr, dict):
                        fc = dict(fr)
                        fc.setdefault("clean_title", str(fr.get("title") or "").strip())
                        f_items.append(fc)
            structured.append({
                "ord": b_ord,
                "title": str(b.get("title") or "").strip(),
                "is_disputed": is_disp,
                "meaning": str(b.get("meaning") or "").strip(),
                "tahrir": str(b.get("tahrir_mahall_al_niza") or "").strip() if is_disp else "",
                "aqwal": aq_items,
                "adillah": ad_items,
                "reasons": r_items,
                "fruits": f_items,
            })
        return (structured if structured else None), agreed_adillah

    aq_list = (elements.get("aqwal_al_ulama") or {}).get("aqwal") or []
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
            "ord": b_ord, "title": "", "is_disputed": True, "meaning": "", "tahrir": "",
            "aqwal": [], "adillah": [], "reasons": [], "fruits": [],
        })
        if b_ttl and len(b_ttl) > len(entry["title"]):
            entry["title"] = b_ttl
        q_clean = dict(q)
        q_clean["clean_label"] = clean_lbl
        entry["aqwal"].append(q_clean)

    if len(branches) < 2:
        return None, []

    ordered_ords = sorted(branches.keys())
    agreed_adillah = []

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
            g_clean = dict(g)
            g_clean["clean_opinion_label"] = raw_ol
            agreed_adillah.append(g_clean)

    for idx, r in enumerate(reasons):
        if not isinstance(r, dict):
            continue
        b_ord, _, clean_ttl = parse_branch_prefix(r.get("title") or "")
        target = b_ord if b_ord in branches else ordered_ords[min(idx, len(ordered_ords) - 1)]
        r_clean = dict(r)
        r_clean["clean_title"] = clean_ttl or str(r.get("title") or "")
        branches[target]["reasons"].append(r_clean)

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
# Data Loading from data/mutairi_810/ (Pure 1..810 + intro + outro)
# ---------------------------------------------------------------------------
def load_mutairi_810_chapters() -> tuple[dict, list[dict], dict]:
    """
    Return (intro_doc, chapters_list, outro_doc).
    Each entry in `chapters_list` corresponds to one sequential `chapter_or_fasl`
    under its `book_or_bab`, carrying the full loaded issue JSON dicts for `[start..end]`.
    """
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    intro_doc = json.loads(INTRO_JSON_PATH.read_text(encoding="utf-8"))
    outro_doc = json.loads(OUTRO_JSON_PATH.read_text(encoding="utf-8"))

    chapters: list[dict] = []
    ch_seq = 0
    for b in manifest["books"]:
        b_idx = int(b["book_index"])
        b_title = b["book_or_bab"]
        b_intro = b.get("section_intro")
        for ch in b["chapters"]:
            ch_seq += 1
            ch_issues = []
            for it_meta in ch["issues"]:
                n = int(it_meta["issue_number"])
                ch_issues.append(json.loads((ISSUES_DIR / f"issue_{n:03d}.json").read_text(encoding="utf-8")))
            chapters.append({
                "ch_seq": ch_seq,
                "book_index": b_idx,
                "book_or_bab": b_title,
                "book_section_intro": b_intro,
                "chapter_key": ch.get("chapter_key", ""),
                "chapter_or_fasl": ch["chapter_or_fasl"],
                "chapter_section_intro": ch.get("section_intro"),
                "start_issue": int(ch["start_issue"]),
                "end_issue": int(ch["end_issue"]),
                "issues": ch_issues,
            })
    return intro_doc, chapters, outro_doc


# ---------------------------------------------------------------------------
# XeLaTeX Preamble (17x24cm, 13.4cm Text Width, Heritage Palette)
# ---------------------------------------------------------------------------
def build_tex_preamble(pdf_title: str, running_book_title: str | None = None) -> str:
    run_title = running_book_title if running_book_title is not None else get_running_book_title()
    return rf"""\documentclass[12pt,twoside]{{book}}
\XeTeXgenerateactualtext=1

% Exact 17 x 24 cm Portrait with expanded symmetrical text width (13.4 cm)
\usepackage[
  paperwidth=17cm,
  paperheight=24cm,
  top=2.5cm,
  bottom=2.15cm,
  right=1.8cm,
  left=1.8cm,
  headheight=1.0cm,
  headsep=0.38cm,
  footskip=0.55cm
]{{geometry}}

\usepackage{{xcolor}}
\usepackage{{graphicx}}
\usepackage{{tikz}}
\usepackage{{fancyhdr}}
\usepackage{{perpage}}
\usepackage[bottom,hang,flushmargin]{{footmisc}}
\usepackage{{needspace}}
\usepackage[many]{{tcolorbox}}
\usepackage{{tocloft}}
\usepackage[
  unicode,
  hidelinks,
  hyperfootnotes=false,
  bookmarks=true,
  bookmarksnumbered=false,
  bookmarksopen=true,
  bookmarksopenlevel=1,
  pdftitle={{{tex_esc(pdf_title)}}},
  pdfauthor={{{tex_esc(BOOK_AUTHOR)}}},
  pdfsubject={{أصول الفقه الحنبلي — {tex_esc(BOOK_TITLE_MAIN_PLAIN)}}}
]{{hyperref}}
\usepackage{{bookmark}}

% Heritage palette
\definecolor{{burgundy}}{{HTML}}{{6B1426}}
\definecolor{{darkburgundy}}{{HTML}}{{5E1120}}
\definecolor{{gold}}{{HTML}}{{B88A2E}}
\definecolor{{darkgold}}{{HTML}}{{8A6620}}
\definecolor{{coverivory}}{{HTML}}{{F2E4C9}}
\definecolor{{matnbg}}{{HTML}}{{FAF6F0}}
\definecolor{{muatamadbg}}{{HTML}}{{FBF8F1}}
\definecolor{{branchbg}}{{HTML}}{{F7F1E8}}
\definecolor{{mergedbg}}{{HTML}}{{FBF7EE}}
\definecolor{{pendingbg}}{{HTML}}{{F8F5EE}}
\definecolor{{qurangreen}}{{HTML}}{{14532D}}
\definecolor{{inkblack}}{{HTML}}{{141414}}
\definecolor{{mutedgray}}{{HTML}}{{444444}}
\definecolor{{rulegray}}{{HTML}}{{D4C5B2}}

% Polyglossia Arabic RTL + Eastern Arabic-Indic numerals everywhere
\usepackage{{polyglossia}}
\setdefaultlanguage[numerals=mashriq]{{arabic}}
\setotherlanguage{{english}}

\newfontfamily\arabicfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Amiri}}
\newfontfamily\matnfont[Script=Arabic,Scale=1.0,FakeBold=1.35,Color=5E1120,Mapping=arabicdigits]{{Amiri Bold}}
\newfontfamily\quranfont[Script=Arabic,Scale=1.0,Color=14532D,Mapping=arabicdigits]{{Amiri Quran}}
\newfontfamily\leadfont[Script=Arabic,Scale=1.0,Color=6B1426,Mapping=arabicdigits]{{Amiri Bold}}
\newfontfamily\ruqaafont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Aref Ruqaa}}
\newfontfamily\hdrfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Tajawal}}

% Per-page resetting footnotes (restarts at ١ on EVERY page!)
\MakePerPage{{footnote}}

\renewcommand{{\normalsize}}{{\fontsize{{14pt}}{{22.2pt}}\selectfont}}
\renewcommand{{\footnotesize}}{{\fontsize{{12pt}}{{17.2pt}}\selectfont}}
\setlength{{\parindent}}{{0.5cm}}
\setlength{{\parskip}}{{2.5pt}}
\widowpenalty=3000
\clubpenalty=10000
\displaywidowpenalty=10000
\interfootnotelinepenalty=10000
\raggedbottom
\setlength{{\skip\footins}}{{9pt plus 3pt minus 2pt}}
\setlength{{\footnotesep}}{{3.5pt}}
\emergencystretch=1.8em
\tolerance=1200

% Footnote rule: 3.35 cm (exact quarter of 13.4 cm text width) aligned on the RIGHT
\makeatletter
\renewcommand{{\rightfootnoterule}}{{%
  \kern-2\p@
  \hbox to \textwidth{{\hfil\color{{inkblack}}\vrule width 3.35cm height 0.55\p@}}%
  \kern 2.5\p@
}}
\let\footnoterule\rightfootnoterule

\renewcommand{{\@makefnmark}}{{%
  \hbox{{\textsuperscript{{\textcolor{{burgundy}}{{\fontsize{{8.5pt}}{{10pt}}\selectfont(\@thefnmark)}}}}}}%
}}
\renewcommand{{\@makefntext}}[1]{{%
  \parindent 0pt\noindent
  \fontsize{{12pt}}{{17.2pt}}\selectfont
  #1%
}}

% Two-way interactive PDF footnote:
%   #1 = unique anchor id (e.g. 1-13-1 -> fnref-1-13-1 <-> fn-1-13-1)
%   #2 = footnote body TeX
% Preserves classical heritage print aesthetics (zero blue boxes/underlines) with comfortable click targets.
\newcommand{{\sharhfn}}[2]{{%
  \stepcounter{{footnote}}%
  \edef\sharh@curfnmark{{\thefootnote}}%
  \Hy@raisedlink{{\hypertarget{{fnref-#1}}{{}}}}%
  \hyperlink{{fn-#1}}{{\mbox{{\kern0.8pt\textsuperscript{{\textcolor{{burgundy}}{{\fontsize{{8.5pt}}{{10pt}}\selectfont(\sharh@curfnmark)}}}}\kern0.8pt}}}}%
  \footnotetext[\value{{footnote}}]{{%
    \Hy@raisedlink{{\hypertarget{{fn-#1}}{{}}}}%
    \hyperlink{{fnref-#1}}{{\mbox{{\kern0.6pt\textcolor{{inkblack}}{{(\@thefnmark)}}\kern0.6pt}}}}\hspace{{4pt}}#2%
  }}%
}}

% Clean TOC styling (end-of-volume فهرس الموضوعات)
\setcounter{{tocdepth}}{{2}}
\renewcommand{{\cftchapfont}}{{\bfseries\fontsize{{13pt}}{{20pt}}\selectfont\color{{burgundy}}}}
\renewcommand{{\cftchappagefont}}{{\bfseries\fontsize{{12.5pt}}{{20pt}}\selectfont\color{{burgundy}}}}
\renewcommand{{\cftsecfont}}{{\bfseries\fontsize{{11.8pt}}{{18pt}}\selectfont\color{{inkblack}}}}
\renewcommand{{\cftsecpagefont}}{{\bfseries\fontsize{{11.8pt}}{{18pt}}\selectfont\color{{burgundy}}}}
\renewcommand{{\cftsubsecfont}}{{\fontsize{{10.5pt}}{{16pt}}\selectfont\color{{mutedgray}}}}
\renewcommand{{\cftsubsecpagefont}}{{\fontsize{{10.5pt}}{{16pt}}\selectfont\color{{burgundy}}}}
\renewcommand{{\cftchapleader}}{{\cftdotfill{{\cftdotsep}}}}
\renewcommand{{\cftsecleader}}{{\cftdotfill{{\cftdotsep}}}}
\renewcommand{{\cftsubsecleader}}{{\cftdotfill{{\cftdotsep}}}}
\setlength{{\cftbeforechapskip}}{{6pt}}
\setlength{{\cftbeforesecskip}}{{3pt}}
\setlength{{\cftbeforesubsecskip}}{{0.8pt}}
\setlength{{\cftchapindent}}{{0pt}}
\setlength{{\cftsecindent}}{{0.4cm}}
\setlength{{\cftsubsecindent}}{{0.85cm}}
\makeatother

% Running Header (Exact 13.4 cm twin lines + star-cornered outer page-number box)
\newcommand{{\currentbab}}{{}}
\newcommand{{\setbab}}[1]{{\gdef\currentbab{{#1}}}}
\newcommand{{\bookrunningtitle}}{{{tex_esc(run_title)}}}

\newcommand{{\drawstar}}[2]{{%
  \fill[burgundy] (#1,#2) ++(0,0.095) -- ++(0.028,-0.067) -- ++(0.067,-0.028) -- ++(-0.067,-0.028) -- ++(-0.028,-0.067) -- ++(-0.028,0.067) -- ++(-0.067,0.028) -- ++(0.067,0.028) -- cycle;
}}

\newcommand{{\oddheaderbox}}{{%
  \begin{{tikzpicture}}[x=1cm,y=1cm,baseline=0pt]
    \draw[inkblack,line width=0.8pt] (0,0.055) -- (13.4,0.055);
    \draw[burgundy,line width=1.15pt] (0,-0.055) -- (13.4,-0.055);
    \node[anchor=south east,inner sep=0pt,text=burgundy] at (13.4,0.16) {{%
      \RL{{\hdrfont\bfseries\fontsize{{8.8pt}}{{11pt}}\selectfont\currentbab}}%
    }};
    \filldraw[fill=white,draw=burgundy,line width=0.85pt] (0,-0.25) rectangle (1.15,0.25);
    \node[anchor=center,inner sep=0pt,text=inkblack] at (0.575,0) {{%
      \RL{{\hdrfont\bfseries\fontsize{{9.3pt}}{{11pt}}\selectfont\thepage}}%
    }};
    \drawstar{{1.15}}{{0.25}}
    \drawstar{{0.0}}{{-0.25}}
  \end{{tikzpicture}}%
}}

\newcommand{{\evenheaderbox}}{{%
  \begin{{tikzpicture}}[x=1cm,y=1cm,baseline=0pt]
    \draw[inkblack,line width=0.8pt] (0,0.055) -- (13.4,0.055);
    \draw[burgundy,line width=1.15pt] (0,-0.055) -- (13.4,-0.055);
    \node[anchor=south west,inner sep=0pt,text=burgundy] at (0.0,0.16) {{%
      \RL{{\hdrfont\bfseries\fontsize{{8.8pt}}{{11pt}}\selectfont\bookrunningtitle}}%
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

\newtcolorbox{{matnbox}}{{
  enhanced,
  breakable,
  colback=matnbg,
  colframe=matnbg,
  colupper=darkburgundy,
  boxrule=0pt,
  borderline east={{2.6pt}}{{0pt}}{{burgundy}},
  left=3.5mm, right=3.5mm, top=5.5pt, bottom=5.5pt,
  before skip=5pt, after skip=7pt,
  before upper={{\setRTL\raggedleft\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}\setlength{{\parskip}}{{3pt}}}},
  fontupper=\matnfont\fontsize{{15pt}}{{25.5pt}}\selectfont
}}

\newtcolorbox{{matnboxsolid}}{{
  enhanced,
  breakable=false,
  colback=matnbg,
  colframe=matnbg,
  colupper=darkburgundy,
  boxrule=0pt,
  borderline east={{2.6pt}}{{0pt}}{{burgundy}},
  left=3.5mm, right=3.5mm, top=5.5pt, bottom=5.5pt,
  before skip=4pt, after skip=7pt,
  before upper={{\setRTL\raggedleft\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}\setlength{{\parskip}}{{3pt}}}},
  fontupper=\matnfont\fontsize{{15pt}}{{25.5pt}}\selectfont
}}

\newtcolorbox{{parentbox}}{{
  enhanced,
  colback=matnbg,
  colframe=matnbg,
  boxrule=0pt,
  borderline east={{3.2pt}}{{0pt}}{{burgundy}},
  borderline west={{3.2pt}}{{0pt}}{{burgundy}},
  borderline south={{0.7pt}}{{0pt}}{{rulegray}},
  left=3.5mm, right=3.5mm, top=6pt, bottom=6pt,
  before skip=0pt, after skip=7pt,
  after=\par\nobreak\kern 2pt\nobreak,
  before upper={{\setRTL\centering\setlength{{\parindent}}{{0pt}}}},
  fontupper=\color{{burgundy}}\bfseries\fontsize{{15.2pt}}{{23pt}}\selectfont
}}

\newtcolorbox{{sectionbox}}{{
  enhanced,
  colback=matnbg,
  colframe=matnbg,
  boxrule=0pt,
  borderline east={{3.2pt}}{{0pt}}{{burgundy}},
  borderline south={{0.7pt}}{{0pt}}{{rulegray}},
  left=3.5mm, right=3.5mm, top=6pt, bottom=6pt,
  before skip=0pt, after skip=7pt,
  after=\par\nobreak\kern 2pt\nobreak,
  before upper={{\setRTL\raggedleft\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}}},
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
  before upper={{\setRTL\raggedleft\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}}},
  fontupper=\color{{burgundy}}\bfseries\fontsize{{14.5pt}}{{22pt}}\selectfont
}}

\newtcolorbox{{mergedbox}}{{
  enhanced,
  breakable,
  colback=mergedbg,
  colframe=gold!65!rulegray,
  boxrule=0.55pt,
  borderline east={{2.8pt}}{{0pt}}{{gold}},
  left=3.5mm, right=3.5mm, top=5pt, bottom=5pt,
  before skip=4pt, after skip=6pt,
  before upper={{\setRTL\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}}},
  fontupper=\color{{inkblack}}\fontsize{{13pt}}{{20.2pt}}\selectfont
}}

\newtcolorbox{{pendingbox}}{{
  enhanced,
  colback=pendingbg,
  colframe=rulegray,
  boxrule=0.55pt,
  borderline east={{2.4pt}}{{0pt}}{{gold}},
  left=3.5mm, right=3.5mm, top=4.5pt, bottom=4.5pt,
  before skip=4pt, after skip=6pt,
  before upper={{\setRTL\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}}},
  fontupper=\color{{mutedgray}}\fontsize{{12.5pt}}{{19pt}}\selectfont
}}

\newtcolorbox{{termdefbox}}{{
  enhanced,
  breakable,
  colback=matnbg,
  colframe=rulegray,
  boxrule=0.45pt,
  borderline east={{2.6pt}}{{0pt}}{{burgundy}},
  left=3.5mm, right=3.5mm, top=5pt, bottom=5pt,
  before skip=4pt, after skip=5pt,
  before upper={{\setRTL\setlength{{\parindent}}{{0pt}}}},
  fontupper=\color{{inkblack}}\fontsize{{13.2pt}}{{21pt}}\selectfont
}}

\newtcolorbox{{sectionintrobox}}{{
  enhanced,
  breakable,
  colback=muatamadbg,
  colframe=rulegray,
  boxrule=0.45pt,
  borderline east={{2.6pt}}{{0pt}}{{gold}},
  left=3.5mm, right=3.5mm, top=5.5pt, bottom=5.5pt,
  before skip=4pt, after skip=8pt,
  before upper={{\setRTL\setlength{{\parindent}}{{0.4cm}}\setlength{{\parskip}}{{3pt}}}},
  fontupper=\color{{inkblack}}\fontsize{{13.5pt}}{{21.5pt}}\selectfont
}}

\newtcolorbox{{groupaxisbox}}{{
  enhanced,
  colback=branchbg,
  colframe=gold!70!rulegray,
  boxrule=0.5pt,
  borderline east={{3.0pt}}{{0pt}}{{burgundy}},
  left=3.5mm, right=3.5mm, top=4.5pt, bottom=4.5pt,
  before skip=7pt, after skip=4pt,
  after=\par\nobreak\kern 2pt\nobreak,
  before upper={{\setRTL\raggedleft\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}}},
  fontupper=\color{{darkburgundy}}\bfseries\fontsize{{14.2pt}}{{21.5pt}}\selectfont
}}

\newcommand{{\memberhdr}}[1]{{%
  \safeneedspace{{4.2\baselineskip}}\par\vspace{{5pt}}%
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{21pt}}\selectfont}}{{inkblack}}{{#1}}%
}}

\newcommand{{\issuemark}}{{%
  \tikz[x=1cm,y=1cm,baseline=-0.06cm]\fill[burgundy] (0,0.095) -- (0.095,0) -- (0,-0.095) -- (-0.095,0) -- cycle;%
}}
\newcommand{{\quran}}[1]{{{{\quranfont #1}}}}
\newcommand{{\matnquote}}[1]{{{{\matnfont #1}}}}
\newcommand{{\leadlbl}}[1]{{{{\leadfont #1}}}}

\newcommand{{\flushrighthdr}}[3]{{%
  {{\setRTL\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}%
  \leavevmode{{#1\textcolor{{#2}}{{#3}}}}\par\nobreak\kern 3pt\nobreak}}%
}}

\newcommand{{\elemh}}[1]{{%
  \safeneedspace{{4.2\baselineskip}}\par\vspace{{6pt}}%
  \flushrighthdr{{\bfseries\fontsize{{14.2pt}}{{21.5pt}}\selectfont}}{{burgundy}}{{#1}}%
}}
\newcommand{{\elemsubhwide}}[1]{{%
  \safeneedspace{{4.0\baselineskip}}\par\vspace{{5pt}}%
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{20.5pt}}\selectfont}}{{inkblack}}{{#1}}%
}}
\newcommand{{\elemsubhfirst}}[1]{{%
  \par\nobreak\kern 2pt\nobreak
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{20.5pt}}\selectfont}}{{inkblack}}{{#1}}%
}}
\newcommand{{\elemsubh}}[1]{{%
  \safeneedspace{{3.5\baselineskip}}\par\vspace{{4.5pt}}%
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{20.5pt}}\selectfont}}{{inkblack}}{{#1}}%
}}
\newcommand{{\qawlhdr}}[1]{{%
  \safeneedspace{{3.5\baselineskip}}\par\vspace{{4.5pt}}%
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{21pt}}\selectfont}}{{inkblack}}{{#1}}%
}}
\newcommand{{\qawlhdrfirst}}[1]{{%
  \par\nobreak\kern 2pt\nobreak
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{21pt}}\selectfont}}{{inkblack}}{{#1}}%
}}
\newcommand{{\proofgrph}}[1]{{%
  \safeneedspace{{3.5\baselineskip}}\par\vspace{{5pt}}%
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{21pt}}\selectfont}}{{darkburgundy}}{{#1}}%
}}
\newcommand{{\proofgrphfirst}}[1]{{%
  \par\nobreak\kern 2pt\nobreak
  \flushrighthdr{{\bfseries\fontsize{{13.8pt}}{{21pt}}\selectfont}}{{darkburgundy}}{{#1}}%
}}
\newcommand{{\subdivider}}{{%
  \par
  \ifdim\pagegoal<\maxdimen
    \ifdim\pagetotal>2.4cm
      \ifdim\dimexpr\pagegoal-\pagetotal\relax>3.5cm
        \vspace{{5pt}}\begin{{center}}%
          \begin{{tikzpicture}}[x=1cm,y=1cm]
            \draw[gold,line width=0.5pt] (-2.0,0) -- (-0.42,0);
            \draw[gold,line width=0.5pt] (0.42,0) -- (2.0,0);
            \foreach \dx in {{-0.24,0,0.24}} {{
              \fill[gold] (\dx,0.075) -- (\dx+0.075,0) -- (\dx,-0.075) -- (\dx-0.075,0) -- cycle;
            }}
          \end{{tikzpicture}}%
        \end{{center}}\vspace{{3pt}}%
      \fi
    \fi
  \fi
}}
"""


# ---------------------------------------------------------------------------
# Opinions & Adillah Renderers
# ---------------------------------------------------------------------------
def _render_opinions_block_tex(aq_list: list[dict], fn2_tex: str) -> list[str]:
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
            if p_idx > 1:
                out.append(r"\safeneedspace{2.8\baselineskip}")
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


# ---------------------------------------------------------------------------
# Mutairi-Style Multi-Paragraph Matn Box Renderer (RTL Sub-Level Indentation)
# ---------------------------------------------------------------------------
MATN_INDENT_1_RE = re.compile(r"^\([0-9٠-٩]+(?:-[0-9٠-٩]+)?\)(?:\s|$)")
MATN_INDENT_2_RE = re.compile(r"^(?:[0-9٠-٩]+\)|[أ-ي]\))(?:\s|$)")
MATN_INDENT_3_RE = re.compile(r"^[0-9٠-٩]+-(?:\s|$)")
MATN_INDENT_4_RE = re.compile(r"^[0-9٠-٩]+\.(?:\s|$)")
MATN_EQ_RE = re.compile(r"^=(?:\s|$)")


def _detect_matn_line_indent(line: str) -> tuple[str, bool]:
    """Return (rightskip_dim, is_eq_line) for a Mutairi-formatted matn line."""
    s = line.strip()
    if MATN_INDENT_1_RE.match(s):
        return "0.55cm", False
    if MATN_INDENT_2_RE.match(s):
        return "1.10cm", False
    if MATN_INDENT_3_RE.match(s):
        return "1.65cm", False
    if MATN_INDENT_4_RE.match(s):
        return "2.20cm", False
    if MATN_EQ_RE.match(s):
        return "0.25cm", True
    return "0pt", False


def _estimate_matn_lines(matn_raw: str) -> int:
    cleaned = str(matn_raw or "").strip().replace("\r\n", "\n").replace("\r", "\n")
    if not cleaned:
        return 0
    lines = [ln.strip() for ln in re.split(r"\n+", cleaned) if ln.strip()]
    total = 0
    for ln in lines:
        # Strip diacritics when estimating visual width (~44 base chars per line at 15pt in 12.7cm)
        base_len = len(DIAC_RE.sub("", ln))
        total += max(1, math.ceil(base_len / 42))
    return total


def render_matn_box_tex(matn_raw: str) -> list[str]:
    cleaned = str(matn_raw or "").strip().replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[،؛]\s*(»)?$", lambda m: "." + (m.group(1) or ""), cleaned)
    if not cleaned:
        return []
    lines = [ln.strip() for ln in re.split(r"\n+", cleaned) if ln.strip()]
    if not lines:
        return []

    est_lines = _estimate_matn_lines(cleaned)
    box_env = "matnboxsolid" if est_lines <= 10 else "matnbox"
    out = [rf"\begin{{{box_env}}}"]
    for idx, ln in enumerate(lines):
        indent_dim, is_eq = _detect_matn_line_indent(ln)
        body = tex_inline(ln)
        if idx > 0 and is_eq:
            out.append(r"\vspace{2pt}")
        if indent_dim != "0pt":
            out.append(rf"{{\setlength{{\rightskip}}{{{indent_dim}}}\noindent {body}\par}}")
        else:
            out.append(rf"{{\noindent {body}\par}}")
    out.append(rf"\end{{{box_env}}}")
    return out


def _combine_remaining_footnotes_tex(
    citations: list[dict],
    fn_groups: dict[int, str],
    placed: dict[int, bool],
    make_fn,
) -> str:
    """Combine any unplaced citation groups into a single clean interactive footnote."""
    unplaced_groups = [g for g in (1, 2, 3) if g in fn_groups and not placed[g]]
    if not unplaced_groups:
        return ""
    if len(unplaced_groups) == 1:
        g = unplaced_groups[0]
        placed[g] = True
        return make_fn(fn_groups[g])

    # Merge all unplaced citations by (bookKey, vol) in canonical order
    allowed_keys: set[str] = set()
    include_other = 3 in unplaced_groups
    for g in unplaced_groups:
        allowed_keys |= FOOTNOTE_GROUP_KEYS[g]
        placed[g] = True

    filtered_cits = []
    for c in citations or []:
        if not isinstance(c, dict):
            continue
        bk = str(c.get("bookKey") or "").strip()
        in_unplaced = (bk in allowed_keys) or (include_other and bk not in FOOTNOTE_GROUP_KEYS[1] and bk not in FOOTNOTE_GROUP_KEYS[2])
        if in_unplaced:
            filtered_cits.append(c)

    merged_items: list[str] = []
    seen: set[str] = set()
    for c in merge_citations_by_book_vol(filtered_cits):
        rendered = format_single_citation_tex(c)
        if rendered and rendered not in seen:
            seen.add(rendered)
            merged_items.append(rendered)
    if not merged_items:
        return ""
    return make_fn(r"\RL{يُنظر: " + "، و".join(merged_items) + r".}")


# ---------------------------------------------------------------------------
# Four-Classification Body Renderer (Shared by [1]..[810], intro, and outro)
# ---------------------------------------------------------------------------
def _render_six_pillars_tex(
    elements: dict,
    citations: list[dict],
    matn_raw: str,
    classification: str = "",
    merged_with_title: str = "",
    fn_ctx: tuple[int, str] = (0, "0"),
) -> list[str]:
    fws = elements.get("fakk_wa_surah") or {}
    aq = elements.get("aqwal_al_ulama") or {}
    adillah = elements.get("adillah_wa_munaqashah") or []
    sabab = elements.get("sabab_al_khilaf") or {}
    thamarat = elements.get("thamarat_al_khilaf") or {}
    quyud = [q for q in (elements.get("quyud_wa_shurut") or []) if isinstance(q, dict)]

    is_fakk_or_merged = classification in ("fakk_only", "merged_context")

    fn_groups = split_citations_into_groups_tex(citations)
    placed = {1: False, 2: False, 3: False}
    fn_vol, fn_issue = fn_ctx
    fn_seq = 0

    def make_fn(body_tex: str) -> str:
        nonlocal fn_seq
        fn_seq += 1
        uid = f"{fn_vol}-{fn_issue}-{fn_seq}"
        return r"\sharhfn{" + uid + "}{" + body_tex + "}"

    def pop_fn(g: int) -> str:
        if g in fn_groups and not placed[g]:
            placed[g] = True
            return make_fn(fn_groups[g])
        return ""

    out: list[str] = []

    # Merged-context callout box right after matnbox (natural usuli title, zero issue numbers)
    if classification == "merged_context" and merged_with_title:
        clean_merged_title = merged_with_title.replace("«", "").replace("»", "").strip()
        out.append(
            r"\begin{mergedbox}"
            r"\textcolor{burgundy}{\bfseries سياقٌ علميٌّ متّصل:} "
            + tex_esc("تندرج هذه المسألة في سياق مسألة: ")
            + r"{\bfseries «" + tex_inline(clean_merged_title) + r"»}."
            + r"\end{mergedbox}"
        )

    fakk_paras = split_clean_paragraphs(fws.get("fakk_al_ibarah") or "")

    if is_fakk_or_merged:
        branches, agreed_adillah = None, []
        tahrir_paras: list[str] = []
        aqwal_list: list[dict] = []
        full_muatamad = ""
        active_adillah: list[dict] = []
        sabab_sum: list[str] = []
        reasons: list[dict] = []
        tham_sum: list[str] = []
        fruits: list[dict] = []
    else:
        branches, agreed_adillah = group_sub_issue_branches(elements)
        tahrir_paras = [] if branches else split_clean_paragraphs(fws.get("tahrir_mahall_al_niza") or "")
        aqwal_list = [] if branches else [q for q in (aq.get("aqwal") or []) if isinstance(q, dict)]
        full_muatamad = "" if branches else str(aq.get("muatamad") or "").strip()
        active_adillah = [] if branches else [g for g in adillah if isinstance(g, dict) and (g.get("proofs") or [])]
        sabab_sum = [] if branches else split_clean_paragraphs(sabab.get("summary") or "")
        reasons = [] if branches else [r for r in (sabab.get("reasons") or []) if isinstance(r, dict)]
        tham_sum = [] if branches else split_clean_paragraphs(thamarat.get("summary") or "")
        fruits = [] if branches else [fr for fr in (thamarat.get("fruits") or []) if isinstance(fr, dict)]

    # Determine which pillars will actually be rendered so ordinals never skip
    has_p1 = bool(fakk_paras or tahrir_paras or agreed_adillah)
    if branches:
        present_pillars = [
            k for k, cond in (
                ("p1", has_p1),
                ("branches", True),
                ("quyud", bool(quyud)),
            ) if cond
        ]
    else:
        present_pillars = [
            k for k, cond in (
                ("p1", has_p1),
                ("aqwal", bool(aqwal_list or full_muatamad)),
                ("adillah", bool(active_adillah)),
                ("sabab", bool(sabab_sum or reasons)),
                ("thamarat", bool(tham_sum or fruits)),
                ("quyud", bool(quyud)),
            ) if cond
        ]

    use_ordinals = (len(present_pillars) >= 2)
    pillar_idx = 0

    def next_elemh(base_title: str) -> str:
        nonlocal pillar_idx
        if use_ordinals:
            ord_txt = PILLAR_ORDINALS[pillar_idx] if pillar_idx < len(PILLAR_ORDINALS) else to_ar_num(pillar_idx + 1)
            pillar_idx += 1
            return rf"\elemh{{{ord_txt}: {base_title}}}"
        pillar_idx += 1
        return rf"\elemh{{{base_title}}}"

    # --- Pillar 1: Fakk (with examples melted inside) + Tahrir (single-dispute only) ---
    if has_p1:
        p1_title = "فكُّ العبارة وتحرير محل النزاع" if tahrir_paras else "فكُّ العبارة"
        out.append(next_elemh(p1_title))

        show_fakk_subh = bool(tahrir_paras)
        has_later_text_for_fns = bool(
            tahrir_paras or agreed_adillah or branches
            or aqwal_list or full_muatamad or active_adillah
            or sabab_sum or reasons or tham_sum or fruits or quyud
        )
        if fakk_paras:
            if show_fakk_subh:
                out.append(r"\elemsubhfirst{فكُّ العبارة:}")
            for idx, fp in enumerate(fakk_paras):
                if idx == len(fakk_paras) - 1:
                    suffix = (
                        pop_fn(1)
                        if has_later_text_for_fns
                        else _combine_remaining_footnotes_tex(citations, fn_groups, placed, make_fn)
                    )
                else:
                    suffix = ""
                out.append(tex_inline(fp, matn_text=matn_raw, highlight_matn_quotes=True) + suffix + "\n")

        if tahrir_paras:
            out.append(r"\elemsubh{تحرير محل النزاع:}" if fakk_paras else r"\elemsubhfirst{تحرير محل النزاع:}")
            for tp in tahrir_paras:
                out.append(tex_inline(tp) + "\n")

        if agreed_adillah:
            out.append(r"\elemsubhwide{أدلة المسألة المتفق عليها:}")
            out.extend(_render_adillah_block_tex(agreed_adillah))

    # --- Dispute Pillars (Branched or Single) ---
    if branches:
        out.append(r"\safeneedspace{4.5\baselineskip}")
        out.append(next_elemh("فروع المسألة"))
        disputed_indices = [
            i for i, b in enumerate(branches)
            if b.get("is_disputed", True) and (b.get("aqwal") or b.get("adillah"))
        ]
        first_disp_idx = disputed_indices[0] if disputed_indices else -1
        last_disp_idx = disputed_indices[-1] if disputed_indices else -1

        for b_idx, br in enumerate(branches):
            b_ord = br["ord"]
            ord_lbl = BRANCH_ORD_AR.get(b_ord, to_ar_num(b_ord))
            b_hdr = f"الفرع {ord_lbl}: {br['title']}" if br["title"] else f"الفرع {ord_lbl}"
            if b_idx > 0:
                out.append(r"\safeneedspace{4.5\baselineskip}")
            out.append(r"\begin{branchbox}" + tex_inline(b_hdr) + r"\end{branchbox}")

            is_disp = bool(br.get("is_disputed", True)) and bool(br.get("aqwal"))
            meaning_paras = split_clean_paragraphs(br.get("meaning") or "")
            br_tahrir_paras = split_clean_paragraphs(br.get("tahrir") or "") if is_disp else []
            had_sub_in_branch = False

            # شرح الفرع مباشرةً تحت عنوان الفرع دون ترويسة «معنى الفرع:»
            if meaning_paras:
                for mp in meaning_paras:
                    out.append(tex_inline(mp, matn_text=matn_raw, highlight_matn_quotes=True) + "\n")
                had_sub_in_branch = True

            if not is_disp:
                if br["adillah"]:
                    out.append(r"\elemsubhwide{الأدلة والمناقشة:}" if had_sub_in_branch else r"\elemsubhfirst{الأدلة والمناقشة:}")
                    out.extend(_render_adillah_block_tex(br["adillah"], ""))
                continue

            # ج. تحرير محل النزاع (إن احتاج إليه الفرع)
            if br_tahrir_paras:
                out.append(r"\elemsubh{تحرير محل النزاع:}" if had_sub_in_branch else r"\elemsubhfirst{تحرير محل النزاع:}")
                for tp in br_tahrir_paras:
                    out.append(tex_inline(tp) + "\n")
                had_sub_in_branch = True

            # د. أقوال العلماء في هذا الفرع (للخلاف الحقيقي فقط)
            if br["aqwal"]:
                out.append(r"\elemsubh{أقوال العلماء:}" if had_sub_in_branch else r"\elemsubhfirst{أقوال العلماء:}")
                fn2 = pop_fn(2) if b_idx == first_disp_idx else ""
                out.extend(_render_opinions_block_tex(br["aqwal"], fn2))
                had_sub_in_branch = True

            # هـ. أدلة العلماء في هذا الفرع مع مناقشتها
            if br["adillah"]:
                out.append(r"\elemsubhwide{الأدلة والمناقشة:}")
                fn3 = pop_fn(3) if b_idx == last_disp_idx else ""
                out.extend(_render_adillah_block_tex(br["adillah"], fn3))
                had_sub_in_branch = True

            # و. سبب الخلاف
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

            # ز. ثمرة الخلاف
            if br["fruits"]:
                out.append(r"\elemsubh{ثمرة الخلاف:}")
                multi_f = len(br["fruits"]) > 1
                for f_idx, fr in enumerate(br["fruits"], 1):
                    ttl = tex_inline(fr.get("clean_title") or fr.get("title") or "")
                    det = tex_inline(fr.get("detail") or "")
                    prefix = f"{to_ar_num(f_idx)}- " if multi_f else ""
                    head = f"{prefix}{ttl}"
                    out.append(rf"\leadlbl{{{head}:}} {det}" + "\n")
    elif not is_fakk_or_merged:
        if aqwal_list or full_muatamad:
            out.append(next_elemh("أقوال العلماء"))
            if aqwal_list:
                out.extend(_render_opinions_block_tex(aqwal_list, pop_fn(2)))
            elif full_muatamad:
                out.append(tex_inline(full_muatamad) + pop_fn(2) + "\n")

        if active_adillah:
            out.append(next_elemh("الأدلة والمناقشة"))
            out.extend(_render_adillah_block_tex(active_adillah, pop_fn(3)))

        if sabab_sum or reasons:
            out.append(next_elemh("سبب الخلاف"))
            for sp in sabab_sum:
                out.append(tex_inline(sp) + "\n")
            multi_r = len(reasons) > 1
            for r_idx, r in enumerate(reasons, 1):
                cat = tex_inline(r.get("category") or "")
                ttl = tex_inline(r.get("title") or "")
                det = tex_inline(r.get("detail") or "")
                prefix = f"{to_ar_num(r_idx)}- " if multi_r else ""
                head = f"{prefix}{ttl}" + (f" ({cat})" if cat else "")
                out.append(rf"\leadlbl{{{head}:}} {det}" + "\n")

        if tham_sum or fruits:
            out.append(next_elemh("ثمرة الخلاف"))
            for tp in tham_sum:
                out.append(tex_inline(tp) + "\n")
            multi_f = len(fruits) > 1
            for f_idx, fr in enumerate(fruits, 1):
                ttl = tex_inline(fr.get("title") or "")
                det = tex_inline(fr.get("detail") or "")
                prefix = f"{to_ar_num(f_idx)}- " if multi_f else ""
                head = f"{prefix}{ttl}"
                out.append(rf"\leadlbl{{{head}:}} {det}" + "\n")

    # --- Quyud wa Shurut + Any Remaining Citations (Single Merged Footnote) ---
    rem_fns = _combine_remaining_footnotes_tex(citations, fn_groups, placed, make_fn)
    if quyud:
        out.append(next_elemh("القيود والشروط والضوابط"))
        for q_idx, q in enumerate(quyud, 1):
            qtype = tex_inline(q.get("type") or "")
            ttl = tex_inline(q.get("title") or "")
            det = tex_inline(q.get("detail") or "")
            head = f"{to_ar_num(q_idx)}- {qtype} — {ttl}" if (qtype and ttl) else f"{to_ar_num(q_idx)}- {ttl or qtype}"
            suffix = rem_fns if q_idx == len(quyud) else ""
            out.append(rf"\leadlbl{{{head}:}} {det}{suffix}" + "\n")
        rem_fns = ""

    if rem_fns:
        skip_prefixes = (
            "\\elemh", "\\elemsubh", "\\qawlhdr", "\\proofgrph",
            "\\begin", "\\end", "\\safeneedspace",
        )
        for i in range(len(out) - 1, -1, -1):
            if out[i].endswith("\n") and not out[i].startswith(skip_prefixes):
                out[i] = out[i][:-1] + rem_fns + "\n"
                break

    return out


def format_pages_tag(pages: list[int]) -> str:
    return ""


def format_pages_tag_tex(pages: list[int]) -> str:
    # Mutairi edition matn page tags are excluded from printed output (preserved in JSON data only)
    return ""


def _issue_title_matn_need_lines(title: str, matn_raw: str) -> float:
    title_lines = max(1, math.ceil(len(title) / 42))
    matn_lines = _estimate_matn_lines(matn_raw)
    if matn_lines <= 10:
        # Keep title + full unbreakable matn box together on one page
        return min(13.5, title_lines + matn_lines * 1.18 + 2.2)
    return min(8.0, title_lines + 4.5)


def render_issue_810_tex(
    issue: dict,
    include_toc: bool = True,
    is_first_in_chapter: bool = False,
    is_last_in_chapter: bool = False,
    vol_num: int = 0,
) -> str:
    title = str(issue.get("title") or "").strip()
    pg_tag_tex = format_pages_tag_tex(issue.get("printed_pages") or [])
    classification = str(issue.get("issue_classification") or "").strip()
    merged_with_title = str(issue.get("merged_with_title") or "").strip()
    matn_raw = str(issue.get("matn_text") or "").strip()
    iss_num_str = str(issue.get("issue_number") or "0")

    out: list[str] = []
    need_bl = _issue_title_matn_need_lines(title, matn_raw)
    if is_first_in_chapter:
        out.append(rf"\safeneedspace{{{need_bl:.1f}\baselineskip}}\par\vspace{{2pt}}")
    else:
        out.append(rf"\safeneedspace{{{need_bl:.1f}\baselineskip}}\par\vspace{{6pt}}")

    # Natural usuli issue title in TOC & bookmarks (zero mechanical [N] prefix)
    if include_toc:
        out.append(r"\phantomsection")
        out.append(r"\addcontentsline{toc}{subsection}{" + tex_esc(title) + "}")

    meta_suffix = ""
    if pg_tag_tex:
        meta_suffix = r" {\fontsize{10pt}{14pt}\selectfont\textcolor{mutedgray}{" + pg_tag_tex + r"}}"

    out.append(
        r"\flushrighthdr{\bfseries\fontsize{14.6pt}{22pt}\selectfont}{darkburgundy}{"
        r"\issuemark\hspace{5pt}" + tex_inline(title) + meta_suffix + r"}"
    )

    if matn_raw:
        out.append(r"\nopagebreak[4]")
        out.extend(render_matn_box_tex(matn_raw))

    el = issue.get("elements") or {}
    cits = (issue.get("documentation") or {}).get("citations") or []
    out.extend(
        _render_six_pillars_tex(
            el,
            cits,
            matn_raw,
            classification=classification,
            merged_with_title=merged_with_title,
            fn_ctx=(vol_num, iss_num_str),
        )
    )

    if not is_last_in_chapter:
        out.append(r"\subdivider")
    return "\n".join(out)


def _bookmark_esc(s: str) -> str:
    txt = to_ar_num(str(s or "")).replace("\r", "").replace("\n", " ").replace("\t", " ")
    txt = txt.replace("←", " - ").replace("→", " - ").replace("↔", " - ")
    return TEX_ESCAPE_RE.sub(lambda m: TEX_ESCAPE_MAP[m.group(1)], txt).strip()


def group_chapter_issues(ch_issues: list[dict], group_by_member: dict[int, dict]) -> list[dict]:
    """Partition a chapter's sequential issues into unified group units and independent issue units
    with guaranteed 100% member preservation.
    """
    units: list[dict] = []
    seen_groups: set[str] = set()
    by_num = {int(iss["issue_number"]): iss for iss in ch_issues}

    for iss in ch_issues:
        num = int(iss["issue_number"])
        grp = group_by_member.get(num)
        if grp is not None:
            gid = str(grp["group_id"])
            if gid in seen_groups:
                continue
            seen_groups.add(gid)
            members_by_num = {int(m): by_num[int(m)] for m in grp["issue_numbers"] if int(m) in by_num}
            units.append({
                "is_group": True,
                "group": grp,
                "members_by_num": members_by_num,
            })
        else:
            units.append({
                "is_group": False,
                "issue": iss,
            })

    total_out = sum(len(u["members_by_num"]) if u["is_group"] else 1 for u in units)
    if total_out != len(ch_issues):
        raise RuntimeError(f"Zero-loss violation in group_chapter_issues: {total_out} != {len(ch_issues)}")
    return units


def render_unified_group_810_tex(
    grp: dict,
    members_by_num: dict[int, dict],
    include_toc: bool = True,
    is_first_in_chapter: bool = False,
    is_last_in_chapter: bool = False,
    vol_num: int = 0,
) -> str:
    """Render one unified issue group (e.g. [1–9] across 4 axes) preserving 100% of every member's
    matn_text, commentary pillars, and per-page resetting footnotes verbatim.
    """
    title = str(grp.get("title") or "").strip()
    axes = grp.get("axes") or []
    gid_slug = re.sub(r"[^a-zA-Z0-9_-]", "", str(grp.get("group_id") or "grp"))
    pages_all = sorted({
        int(p)
        for m in members_by_num.values()
        for p in (m.get("printed_pages") or [])
    }) or list(grp.get("printed_pages") or [])
    pg_tag_tex = format_pages_tag_tex(pages_all)

    def _axis_first_member_need(ax_obj: dict) -> float:
        ax_iss_nums = [int(n) for n in (ax_obj.get("issues") or []) if int(n) in members_by_num]
        if not ax_iss_nums:
            return 3.0
        first_iss = members_by_num[ax_iss_nums[0]]
        f_title = str(first_iss.get("title") or "").strip()
        f_matn = str(first_iss.get("matn_text") or "").strip()
        ax_t = str(ax_obj.get("title") or "").strip()
        show_hdr = (len(ax_iss_nums) > 1) or (normalize_for_matn_match(f_title) and normalize_for_matn_match(f_title) != normalize_for_matn_match(ax_t))
        if show_hdr and f_title:
            return _issue_title_matn_need_lines(f_title, f_matn)
        m_lines = _estimate_matn_lines(f_matn)
        return min(10.5, m_lines * 1.18 + 1.5) if m_lines <= 10 else 4.5

    first_ax_need = _axis_first_member_need(axes[0]) if axes else 4.0
    grp_title_lines = max(1, math.ceil((len(title) + 22) / 40))
    grp_need = min(14.8, grp_title_lines + 2.6 + first_ax_need)

    out: list[str] = []
    if is_first_in_chapter:
        out.append(rf"\safeneedspace{{{grp_need:.1f}\baselineskip}}\par\vspace{{2pt}}")
    else:
        out.append(rf"\safeneedspace{{{grp_need:.1f}\baselineskip}}\par\vspace{{6pt}}")

    if include_toc:
        out.append(r"\phantomsection")
        out.append(r"\addcontentsline{toc}{subsection}{" + _bookmark_esc(title) + "}")

    n_ax = len(axes)
    if n_ax == 1:
        ax_phrase = "في محورٍ واحد"
    elif n_ax == 2:
        ax_phrase = "في محورَين"
    elif 3 <= n_ax <= 10:
        ax_phrase = f"في {to_ar_num(n_ax)}~محاور"
    else:
        ax_phrase = f"في {to_ar_num(n_ax)}~محوراً"
    grp_tag = rf"\mbox{{\RL{{(مسألة موحّدة {ax_phrase})}}}}"
    meta_parts = []
    if pg_tag_tex:
        meta_parts.append(pg_tag_tex)
    meta_parts.append(grp_tag)
    meta_suffix = r" {\fontsize{10pt}{14pt}\selectfont\textcolor{mutedgray}{" + " ".join(meta_parts) + r"}}"

    out.append(
        r"\flushrighthdr{\bfseries\fontsize{14.8pt}{22.5pt}\selectfont}{darkburgundy}{"
        r"\issuemark\hspace{5pt}" + tex_inline(title) + meta_suffix + r"}"
    )

    rendered_nums: set[int] = set()
    for ax_pos, ax in enumerate(axes):
        ax_idx = int(ax.get("axis_index") or (ax_pos + 1))
        ax_title = str(ax.get("title") or "").strip()
        ax_hdr = f"المحور {ar_axis_ordinal(ax_idx)}: {ax_title}" if ax_title else f"المحور {ar_axis_ordinal(ax_idx)}"
        ax_issues = [int(n) for n in (ax.get("issues") or []) if int(n) in members_by_num]
        if not ax_issues:
            continue

        if ax_pos > 0:
            ax_need = min(13.5, 2.6 + _axis_first_member_need(ax))
            out.append(rf"\safeneedspace{{{ax_need:.1f}\baselineskip}}\par\vspace{{4pt}}")
        else:
            out.append(r"\nopagebreak[4]")

        if include_toc:
            out.append(r"\phantomsection")
            out.append(rf"\pdfbookmark[3]{{{_bookmark_esc(ax_hdr)}}}{{bm-{gid_slug}-ax-{ax_idx}}}")

        out.append(r"\begin{groupaxisbox}" + tex_inline(ax_hdr) + r"\end{groupaxisbox}")

        norm_ax_title = normalize_for_matn_match(ax_title)
        grp_issue_set = set(members_by_num.keys())
        visible_ax_issues = [
            n for n in ax_issues
            if not members_by_num[n].get("merged_inline_into_parent")
        ]
        for n in ax_issues:
            if members_by_num[n].get("merged_inline_into_parent"):
                rendered_nums.add(n)

        for m_pos, m_num in enumerate(visible_ax_issues):
            rendered_nums.add(m_num)
            iss = members_by_num[m_num]
            m_title = str(iss.get("title") or "").strip()
            m_pg_tex = format_pages_tag_tex(iss.get("printed_pages") or [])
            classification = str(iss.get("issue_classification") or "").strip()
            merged_target = int(iss.get("merged_with_issue") or 0)
            is_same_group_sibling = merged_target > 0 and merged_target in grp_issue_set
            merged_with_title = "" if is_same_group_sibling else str(iss.get("merged_with_title") or "").strip()
            inline_children = [
                members_by_num[c_num]
                for c_num in ax_issues
                if members_by_num[c_num].get("merged_inline_into_parent")
                and int(members_by_num[c_num].get("merged_with_issue") or 0) == m_num
            ]
            matn_parts = [str(iss.get("matn_text") or "").strip()] + [
                str(ch_iss.get("matn_text") or "").strip() for ch_iss in inline_children
            ]
            matn_raw = "\n".join(p for p in matn_parts if p)

            norm_m_title = normalize_for_matn_match(m_title)
            show_member_hdr = (len(visible_ax_issues) > 1) or (norm_m_title and norm_m_title != norm_ax_title)
            if show_member_hdr and m_title:
                m_meta = (
                    r" {\fontsize{9.8pt}{14pt}\selectfont\textcolor{mutedgray}{" + m_pg_tex + r"}}"
                    if m_pg_tex
                    else ""
                )
                if m_pos == 0:
                    out.append(
                        r"\nopagebreak[4]\par\vspace{3pt}"
                        r"\flushrighthdr{\bfseries\fontsize{13.8pt}{21pt}\selectfont}{inkblack}{"
                        + tex_inline(m_title) + m_meta + "}"
                    )
                else:
                    need_bl = _issue_title_matn_need_lines(m_title, matn_raw)
                    out.append(
                        rf"\safeneedspace{{{need_bl:.1f}\baselineskip}}\par\vspace{{5pt}}"
                        r"\flushrighthdr{\bfseries\fontsize{13.8pt}{21pt}\selectfont}{inkblack}{"
                        + tex_inline(m_title) + m_meta + "}"
                    )
            elif matn_raw:
                matn_need = min(11.5, _estimate_matn_lines(matn_raw) * 1.18 + 1.5)
                if m_pos > 0:
                    out.append(rf"\safeneedspace{{{matn_need:.1f}\baselineskip}}")

            if matn_raw:
                out.append(r"\nopagebreak[4]")
                out.extend(render_matn_box_tex(matn_raw))

            el = iss.get("elements") or {}
            cits = (iss.get("documentation") or {}).get("citations") or []
            out.extend(
                _render_six_pillars_tex(
                    el,
                    cits,
                    matn_raw,
                    classification=classification,
                    merged_with_title=merged_with_title,
                    fn_ctx=(vol_num, str(m_num)),
                )
            )

    # Zero-loss safety fallback for any member issue not listed under an axis
    for m_num in sorted(members_by_num.keys()):
        if m_num in rendered_nums:
            continue
        iss = members_by_num[m_num]
        out.append(render_issue_810_tex(iss, include_toc=False, is_first_in_chapter=False, is_last_in_chapter=True, vol_num=vol_num))

    if not is_last_in_chapter:
        out.append(r"\subdivider")
    return "\n".join(out)


def _strip_tahrir_bracket_hdr(p: str) -> str:
    return re.sub(r"^\s*\[الفقرة\s+[^\]]+\]\s*\n?", "", str(p or "")).strip()


def _retag_branch_label(txt: str, mapping: dict[str, str]) -> str:
    s = str(txt or "")
    for old_ord, new_ord in mapping.items():
        s = re.sub(
            rf"^(\s*\[(?:في\s+)?الفرع\s+){re.escape(old_ord)}(\b)",
            rf"\1{new_ord}\2",
            s,
        )
    return s


def render_matn_intro_three_sections_tex(
    intro_doc: dict,
    usul_intro_chapter: dict | None,
) -> str:
    """Render مقدمة المتن cleanly divided into 3 structured sections:
    (أ) البسملة والحمدلة وما يتعلق بهما
    (ب) مختصر التحرير واصطلاحه (تقرير منهجي مباشر دون قالب خلاف مصطنع)
    (ج) مقدمة وتعريف أصول الفقه (issues 1-12)
    """
    parts_list = intro_doc.get("parts") or []
    el = intro_doc.get("elements") or {}
    fws = el.get("fakk_wa_surah") or {}
    adillah = el.get("adillah_wa_munaqashah") or []
    quyud = el.get("quyud_wa_shurut") or []
    cits = (intro_doc.get("documentation") or {}).get("citations") or []

    matn_sec1 = str(parts_list[0].get("text") or "").strip() if len(parts_list) >= 1 else ""
    matn_sec2 = "\n".join(
        str(p.get("text") or "").strip() for p in parts_list[1:] if str(p.get("text") or "").strip()
    )

    fakk_all = split_clean_paragraphs(fws.get("fakk_al_ibarah") or "")
    split_fakk_idx = next(
        (i for i, p in enumerate(fakk_all) if "«فَهَذَا»" in p or "«فهذا»" in p),
        min(15, len(fakk_all)),
    )
    fakk_1, fakk_2 = fakk_all[:split_fakk_idx], fakk_all[split_fakk_idx:]

    if any(isinstance(q, dict) and q.get("section") in (1, 2) for q in quyud):
        quyud_1 = [q for q in quyud if isinstance(q, dict) and q.get("section") != 2]
        quyud_2 = [q for q in quyud if isinstance(q, dict) and q.get("section") == 2]
    else:
        sec1_q_idxs = {0, 1, 2, 3, 4, 5, 6, 7, 10}
        quyud_1 = [q for idx, q in enumerate(quyud) if idx in sec1_q_idxs]
        quyud_2 = [q for idx, q in enumerate(quyud) if idx not in sec1_q_idxs]

    structured_branches = el.get("branches")
    if isinstance(structured_branches, list) and structured_branches:
        # Restructured intro.json: all branches (including agreed-proof branches moved out of fakk)
        # belong to Section 1; Section 2 (مختصر التحرير واصطلاحه) is pure methodological exposition.
        branches_1 = list(structured_branches)
        agreed_ad = [
            g for g in adillah
            if isinstance(g, dict) and AGREED_TAG_RE.match(str(g.get("opinion_label") or "").strip())
        ]
        el_sec1 = {
            "fakk_wa_surah": {
                "matn": matn_sec1,
                "fakk_al_ibarah": "\n\n".join(fakk_1),
                "amthilah": [],
                "tahrir_mahall_al_niza": "",
            },
            "branches": branches_1,
            "aqwal_al_ulama": {"muatamad": "", "aqwal": []},
            "adillah_wa_munaqashah": agreed_ad,
            "sabab_al_khilaf": {"found_in_sources": False, "summary": "", "reasons": []},
            "thamarat_al_khilaf": {"summary": "", "fruits": []},
            "quyud_wa_shurut": quyud_1,
        }
        el_sec2 = {
            "fakk_wa_surah": {
                "matn": matn_sec2,
                "fakk_al_ibarah": "\n\n".join(fakk_2),
                "amthilah": [],
                "tahrir_mahall_al_niza": "",
            },
            "aqwal_al_ulama": {"muatamad": "", "aqwal": []},
            "adillah_wa_munaqashah": [],
            "sabab_al_khilaf": {"found_in_sources": False, "summary": "", "reasons": []},
            "thamarat_al_khilaf": {"summary": "", "fruits": []},
            "quyud_wa_shurut": quyud_2,
        }
        sec2_cls = "fakk_only"
    else:
        aq = el.get("aqwal_al_ulama") or {}
        sabab = el.get("sabab_al_khilaf") or {}
        thamarat = el.get("thamarat_al_khilaf") or {}
        tahrir_all = split_clean_paragraphs(fws.get("tahrir_mahall_al_niza") or "")
        split_tahrir_idx = next(
            (i for i, p in enumerate(tahrir_all) if "الفقرة الثالثة" in p or "التعريف بالمختصر" in p),
            min(2, len(tahrir_all)),
        )
        tahrir_1 = "\n\n".join(_strip_tahrir_bracket_hdr(p) for p in tahrir_all[:split_tahrir_idx] if _strip_tahrir_bracket_hdr(p))
        sec2_branch_ords = {"العاشر", "الحادي عشر"}

        def _is_sec2_tagged(s: str) -> bool:
            m = BRANCH_TAG_RE.match(str(s or ""))
            return bool(m and m.group(1) in sec2_branch_ords)

        aq_list = [q for q in (aq.get("aqwal") or []) if isinstance(q, dict)]
        aq_1 = [q for q in aq_list if not _is_sec2_tagged(q.get("label") or "")]
        ad_1 = [d for d in adillah if isinstance(d, dict) and not _is_sec2_tagged(d.get("opinion_label") or "")]
        r_1 = [r for r in (sabab.get("reasons") or []) if isinstance(r, dict) and not _is_sec2_tagged(r.get("title") or "")]
        fr_1 = [fr for fr in (thamarat.get("fruits") or []) if isinstance(fr, dict) and not _is_sec2_tagged(fr.get("title") or "")]

        el_sec1 = {
            "fakk_wa_surah": {"matn": matn_sec1, "fakk_al_ibarah": "\n\n".join(fakk_1), "amthilah": [], "tahrir_mahall_al_niza": tahrir_1},
            "aqwal_al_ulama": {"muatamad": "", "aqwal": aq_1},
            "adillah_wa_munaqashah": ad_1,
            "sabab_al_khilaf": {"found_in_sources": bool(r_1), "summary": "", "reasons": r_1},
            "thamarat_al_khilaf": {"summary": "", "fruits": fr_1},
            "quyud_wa_shurut": quyud_1,
        }
        el_sec2 = {
            "fakk_wa_surah": {"matn": matn_sec2, "fakk_al_ibarah": "\n\n".join(fakk_2), "amthilah": [], "tahrir_mahall_al_niza": ""},
            "aqwal_al_ulama": {"muatamad": "", "aqwal": []},
            "adillah_wa_munaqashah": [],
            "sabab_al_khilaf": {"found_in_sources": False, "summary": "", "reasons": []},
            "thamarat_al_khilaf": {"summary": "", "fruits": []},
            "quyud_wa_shurut": quyud_2,
        }
        sec2_cls = "fakk_only"

    intro_opener_chapters = [
        {"chapter_or_fasl": "القسم الأول: البسملة والحمدلة وما يتعلق بهما"},
        {"chapter_or_fasl": "القسم الثاني: مختصر التحرير واصطلاحه"},
        {"chapter_or_fasl": "القسم الثالث: تعريف أصول الفقه"},
    ]

    out: list[str] = []
    out.extend(build_bab_opener_tex("مقدمة المتن", "مقدمة المتن", "مقدمة المتن", intro_opener_chapters))

    matn_intro_box = render_section_intro_tex(
        MATN_INTRO_SECTION_INTRO,
        "تمهيد مقدمة المتن",
        allow_term_def=False,
    )
    if matn_intro_box:
        out.append(matn_intro_box)

    # --- Section 1: البسملة والحمدلة وما يتعلق بهما ---
    out.extend([
        r"\setbab{مقدمة المتن — البسملة والحمدلة}",
        r"\phantomsection",
        r"\addcontentsline{toc}{section}{القسم الأول: البسملة والحمدلة وما يتعلق بهما}",
        r"\begin{sectionbox}القسم الأول: البسملة والحمدلة وما يتعلق بهما\end{sectionbox}",
    ])
    if matn_sec1:
        out.extend(render_matn_box_tex(matn_sec1))
    out.extend(_render_six_pillars_tex(el_sec1, cits, matn_sec1, fn_ctx=(1, "intro1")))

    # --- Section 2: مختصر التحرير واصطلاحه ---
    out.extend([
        r"\clearpage",
        r"\setbab{مقدمة المتن — مختصر التحرير واصطلاحه}",
        r"\phantomsection",
        r"\addcontentsline{toc}{section}{القسم الثاني: مختصر التحرير واصطلاحه}",
        r"\begin{sectionbox}القسم الثاني: مختصر التحرير واصطلاحه\end{sectionbox}",
    ])
    if matn_sec2:
        out.extend(render_matn_box_tex(matn_sec2))
    out.extend(_render_six_pillars_tex(el_sec2, cits, matn_sec2, classification=sec2_cls, fn_ctx=(1, "intro2")))

    # --- Section 3: تعريف أصول الفقه (Chapter 1.01, Issues 1..12) ---
    if usul_intro_chapter:
        out.extend([
            r"\clearpage",
            r"\setbab{مقدمة المتن — تعريف أصول الفقه ومبادئه}",
            r"\phantomsection",
            r"\addcontentsline{toc}{section}{القسم الثالث: تعريف أصول الفقه}",
            r"\begin{sectionbox}القسم الثالث: تعريف أصول الفقه\end{sectionbox}",
        ])
        ch_intro_tex = render_section_intro_tex(
            usul_intro_chapter.get("chapter_section_intro"),
            "",
            allow_term_def=False,
        )
        if ch_intro_tex:
            out.append(ch_intro_tex)
        _active_groups, group_by_member = load_active_issue_groups()
        units = group_chapter_issues(usul_intro_chapter["issues"], group_by_member)
        for u_idx, unit in enumerate(units):
            if unit["is_group"]:
                out.append(
                    render_unified_group_810_tex(
                        unit["group"],
                        unit["members_by_num"],
                        include_toc=True,
                        is_first_in_chapter=(u_idx == 0),
                        is_last_in_chapter=(u_idx == len(units) - 1),
                        vol_num=1,
                    )
                )
            else:
                out.append(
                    render_issue_810_tex(
                        unit["issue"],
                        include_toc=True,
                        is_first_in_chapter=(u_idx == 0),
                        is_last_in_chapter=(u_idx == len(units) - 1),
                        vol_num=1,
                    )
                )
    return "\n".join(out)


def render_special_section_tex(doc: dict, sec_label: str, vol_num: int = 7, issue_slug: str = "outro") -> str:
    title = str(doc.get("title") or sec_label).strip()
    matn_raw = str((doc.get("elements") or {}).get("fakk_wa_surah", {}).get("matn") or doc.get("text") or "").strip()
    cits = (doc.get("documentation") or {}).get("citations") or []
    classification = str(doc.get("issue_classification") or "").strip()

    parent_hdr = tex_inline(title)
    out = [
        r"\clearpage",
        r"\setbab{" + tex_esc(title) + "}",
        r"\phantomsection",
        r"\addcontentsline{toc}{chapter}{" + tex_esc(title) + "}",
        r"\begin{sectionbox}" + parent_hdr + r"\end{sectionbox}",
    ]
    if matn_raw:
        out.extend(render_matn_box_tex(matn_raw))
    out.extend(_render_six_pillars_tex(doc.get("elements") or {}, cits, matn_raw, classification=classification, fn_ctx=(vol_num, issue_slug)))
    return "\n".join(out)


def build_intro_tex() -> str:
    out = [
        r"\setbab{" + tex_esc(INTRO_TITLE) + "}",
        r"\phantomsection",
        r"\addcontentsline{toc}{chapter}{" + tex_esc(INTRO_TITLE) + "}",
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
    book_chapters: list[dict],
) -> list[str]:
    est_item_lines = sum(max(1, math.ceil((len(ch["chapter_or_fasl"]) + 6) / 44)) for ch in book_chapters)
    title_fs, title_lh = ("32pt", "45pt") if len(opener_title) > 26 else ("38pt", "52pt")
    title_extra = 3 if len(opener_title) > 26 else 0
    total_load = est_item_lines + title_extra

    if total_load <= 11:
        item_fs, item_lh, item_gap, top_sp, mid_sp = "14.2pt", "22pt", "5pt", "0.45cm", "0.48cm"
    elif total_load <= 15:
        item_fs, item_lh, item_gap, top_sp, mid_sp = "13.2pt", "19.5pt", "3.2pt", "0.3cm", "0.38cm"
    elif total_load <= 20:
        item_fs, item_lh, item_gap, top_sp, mid_sp = "12pt", "17.5pt", "2pt", "0.18cm", "0.28cm"
    else:
        item_fs, item_lh, item_gap, top_sp, mid_sp = "11pt", "15.5pt", "1.2pt", "0.10cm", "0.20cm"

    items_tex = []
    for idx, ch in enumerate(book_chapters, 1):
        num_ar = to_ar_num(idx)
        items_tex.append(
            rf"\noindent\textcolor{{burgundy}}{{\bfseries {num_ar}-}} "
            + tex_inline(ch["chapter_or_fasl"])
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


def _chapter_intro_label(title: str) -> str:
    t = str(title or "").strip()
    if "— فصل" in t or t.startswith("فصل"):
        return "تمهيد الفصل"
    if t.startswith("باب"):
        return "تمهيد الباب"
    if t.startswith("مقدمة"):
        return "المقدمة"
    if t.startswith("خاتمة"):
        return "تمهيد الخاتمة"
    if t.startswith("تنبيه"):
        return "تمهيد التنبيه"
    if t.startswith("مسالك"):
        return "تمهيد المسلك"
    if t.startswith("فائدة") or t.startswith("فوائد"):
        return "تمهيد الفائدة"
    return "تمهيد المبحث"


def _is_matn_bab_or_fasl(title: str) -> bool:
    """Return True strictly for literal كتاب/باب/فصل headings from Mukhtasar al-Tahrir."""
    t = str(title or "").strip()
    if re.search(r"—\s*(?:فائدة|فوائد|خاتمة)\b", t):
        return False
    return bool(re.match(r"^(?:كتاب|باب|فصل)\b", t))


def render_section_intro_tex(
    section_intro: dict | None,
    heading_label: str,
    allow_term_def: bool = False,
) -> str:
    if not section_intro:
        return ""
    paras = [str(p).strip() for p in (section_intro.get("paragraphs") or []) if str(p).strip()]
    td = section_intro.get("term_definition") if allow_term_def else None
    has_td = isinstance(td, dict) and bool(str(td.get("text") or "").strip())
    if not paras and not has_td:
        return ""
    out: list[str] = [r"\begin{sectionintrobox}"]
    lbl = str(heading_label or "").strip()
    if has_td:
        td_title = str(td.get("title") or f"معنى «{td.get('term', '')}» لغةً واصطلاحاً").strip()
        if lbl:
            out.append(r"\noindent\textcolor{burgundy}{\bfseries " + tex_inline(lbl) + r"}\par\vspace{3pt}")
        out.append(
            r"\leadlbl{" + tex_inline(td_title) + r":} "
            + tex_inline(str(td["text"]).strip())
            + "\n"
        )
    elif lbl:
        out.append(r"\noindent\textcolor{burgundy}{\bfseries " + tex_inline(lbl) + r"}\par\vspace{3pt}")
    for p in paras:
        out.append(tex_inline(p) + "\n")
    out.append(r"\end{sectionintrobox}")
    return "\n".join(out)


def build_volume_tex(
    vol_spec: dict,
    vol_chapters: list[dict],
    intro_doc: dict | None,
    outro_doc: dict | None,
) -> str:
    vol_num = int(vol_spec["vol"])
    per_vol_cover = COVER_IMAGE_PATH.parent / "covers" / "sharh_muwahhad" / f"vol_{vol_num}_print.jpg"
    cover_abs = str((per_vol_cover if per_vol_cover.exists() else COVER_IMAGE_PATH).resolve())
    vol_voc = vol_spec["vol_label_vocalized"]
    pdf_title = get_book_pdf_title(vol_spec["vol_label_plain"])
    running_book_title = get_running_book_title()

    book_names = [
        ("تتمة " + b["title"]) if b.get("is_continuation") else b["title"]
        for b in vol_spec["books"]
    ]
    scope_tex = r"\\[4pt]".join(tex_esc(x) for x in book_names)

    parts = [
        build_tex_preamble(pdf_title, running_book_title),
        r"\begin{document}",
        r"\normalsize",
        # PAGE 1: FULL-BLEED HERITAGE COVER
        r"\thispagestyle{empty}",
        r"\pdfbookmark[0]{الغلاف}{bm-cover}",
        r"\begin{tikzpicture}[remember picture,overlay]",
        r"  \fill[black!85!green] (current page.south west) rectangle (current page.north east);",
        r"  \node[anchor=center,inner sep=0pt] at (current page.center) {%",
        rf"    \includegraphics[width=\paperwidth,height=\paperheight]{{{cover_abs}}}%",
        r"  };",
        r"\end{tikzpicture}",
        r"\mbox{}\clearpage",
        # PAGE 2: INTERIOR TITLE PAGE (3-line title without parentheses)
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
        *get_title_page_heading_tex(),
        r"  \begin{tikzpicture}",
        r"    \draw[inkblack,line width=0.8pt] (0,0.06) -- (6.5,0.06);",
        r"    \draw[burgundy,line width=1.2pt] (0,-0.06) -- (6.5,-0.06);",
        r"  \end{tikzpicture}\\[0.65cm]",
        r"  {\ruqaafont\bfseries\fontsize{25pt}{36pt}\selectfont\textcolor{burgundy}{" + tex_esc(vol_voc) + r"}}\\[0.45cm]",
        r"  {\fontsize{13.5pt}{22pt}\selectfont\textcolor{mutedgray}{" + scope_tex + r"}}",
        r"  \vfill",
        r"  \begin{tikzpicture}",
        r"    \draw[gold,line width=0.85pt] (0,0) -- (7.5,0);",
        r"  \end{tikzpicture}\\[0.3cm]",
        r"  {\bfseries\fontsize{15pt}{20pt}\selectfont\textcolor{inkblack}{إعداد: " + tex_esc(BOOK_AUTHOR) + r"}}",
        r"\end{center}",
        r"\clearpage",
        r"\restoregeometry",
    ]

    if vol_spec.get("has_introduction"):
        parts.append(build_intro_tex())

    # Separate Chapter 1.01 (مقدمة: مبادئ علم أصول الفقه, issues 1-12) into Section 3 of مقدمة المتن
    # so المقدمة المنطقية starts cleanly with its 6 pure logic chapters (zero overlap on Page 52)
    usul_intro_chapter: dict | None = None
    remaining_chapters: list[dict] = list(vol_chapters)
    if vol_spec.get("has_matn_intro") and intro_doc:
        for ch in vol_chapters:
            if str(ch.get("chapter_key") or "").strip() == "1.01":
                usul_intro_chapter = ch
                break
        if usul_intro_chapter is not None:
            remaining_chapters = [ch for ch in vol_chapters if ch is not usul_intro_chapter]
        parts.append(render_matn_intro_three_sections_tex(intro_doc, usul_intro_chapter))

    cont_map = {b["book_index"]: bool(b.get("is_continuation")) for b in vol_spec["books"]}

    # Group consecutive chapters by book_index
    book_groups: list[tuple[int, str, list[dict]]] = []
    for ch in remaining_chapters:
        bi = ch["book_index"]
        if not book_groups or book_groups[-1][0] != bi:
            book_groups.append((bi, ch["book_or_bab"], [ch]))
        else:
            book_groups[-1][2].append(ch)

    for bg_idx, (bi, b_title, ch_list) in enumerate(book_groups):
        if bg_idx > 0 or vol_spec.get("has_matn_intro"):
            parts.append(r"\clearpage")
        is_cont = cont_map.get(bi, False)
        opener_title = b_title + (" (تتمة)" if is_cont else "")
        hdr_title = b_title + (" (تتمة)" if is_cont else "")
        toc_title = b_title + (" (تتمة)" if is_cont else "")
        parts.extend(build_bab_opener_tex(opener_title, hdr_title, toc_title, ch_list))

        first_ch_key = str(ch_list[0].get("chapter_key") or "").strip() if ch_list else ""
        merge_logic_first = (bi == 2 and not is_cont and first_ch_key == "2.01")

        if not is_cont and ch_list and not merge_logic_first:
            book_intro_tex = render_section_intro_tex(
                ch_list[0].get("book_section_intro"),
                f"تمهيد القسم: {b_title}",
                allow_term_def=False,
            )
            if book_intro_tex:
                parts.append(book_intro_tex)

        for ch_idx, ch in enumerate(ch_list):
            if ch_idx > 0:
                parts.append(r"\clearpage")
            ch_title = ch["chapter_or_fasl"]
            ch_key = str(ch.get("chapter_key") or "").strip()
            ch_box_env = "parentbox" if _is_matn_bab_or_fasl(ch_title) else "sectionbox"
            parts.append(r"\phantomsection")
            parts.append(r"\addcontentsline{toc}{section}{" + tex_esc(ch_title) + "}")
            parts.append(rf"\begin{{{ch_box_env}}}" + tex_inline(ch_title) + rf"\end{{{ch_box_env}}}")

            if merge_logic_first and ch_key == "2.01":
                base_ch_intro = dict(ch.get("chapter_section_intro") or {})
                base_ch_intro["paragraphs"] = [
                    "بعد الفراغ من مقدمة المتن ومبادئ تعريف علم أصول الفقه، يشرع المصنّف رحمه الله في المقدمة المنطقية التي تضم ستة فصولٍ تأسيسيةٍ مترابطة (الدليل والنظر، والعلم وأقسامه، وأحوال المعلوم والنسب بين الحقائق، ومراتب الإدراك الحكمي وما يقابلها، والعقل، والحدّ) لضبط الآلة المعرفية التي يُبنى عليها سائر أبواب الكتاب.",
                    "ويستهلّها بهذا الفصل في بيان حقيقة «الدليل» وما يتصل به من مصطلحات الاستدلال؛ فيعرّف الدالّ والدليل لغةً وشرعاً، ويحرّر وقت حصول المطلوب بالنظر، ويبيّن معنى المستدلّ وقواعد الإسلام الأربع وإطلاقات المستدَلّ، ثم يختم الفصل بتعريف النظر والفكر وتقسيم الإدراك إلى تصوّر وتصديق تمهيداً للانتقال إلى فصل العلم.",
                ]
                ch_intro_tex = render_section_intro_tex(
                    base_ch_intro,
                    "تمهيد",
                    allow_term_def=True,
                )
            else:
                ch_intro_tex = render_section_intro_tex(
                    ch.get("chapter_section_intro"),
                    _chapter_intro_label(ch_title),
                    allow_term_def=(ch_key in ALLOWED_TERM_DEF_CHAPTER_KEYS),
                )
            if ch_intro_tex:
                parts.append(ch_intro_tex)

            _active_groups, group_by_member = load_active_issue_groups()
            units = group_chapter_issues(ch["issues"], group_by_member)
            for u_idx, unit in enumerate(units):
                if unit["is_group"]:
                    parts.append(
                        render_unified_group_810_tex(
                            unit["group"],
                            unit["members_by_num"],
                            include_toc=True,
                            is_first_in_chapter=(u_idx == 0),
                            is_last_in_chapter=(u_idx == len(units) - 1),
                            vol_num=vol_num,
                        )
                    )
                else:
                    parts.append(
                        render_issue_810_tex(
                            unit["issue"],
                            include_toc=True,
                            is_first_in_chapter=(u_idx == 0),
                            is_last_in_chapter=(u_idx == len(units) - 1),
                            vol_num=vol_num,
                        )
                    )

    if vol_spec.get("has_outro") and outro_doc:
        parts.append(render_special_section_tex(outro_doc, "خاتمة الكتاب", vol_num=vol_num, issue_slug="outro"))

    # END-OF-VOLUME TABLE OF CONTENTS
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
# Phase 1: Fast Parallel XeLaTeX Chapter Measurement + DP 7-Volume Balancer
# ---------------------------------------------------------------------------
def _measure_chapter_chunk(chunk: list[dict]) -> dict[int, float]:
    _active_groups, group_by_member = load_active_issue_groups()
    parts = [build_tex_preamble("measure"), r"\begin{document}\normalsize"]
    for ch in chunk:
        cs = ch["ch_seq"]
        ch_key = str(ch.get("chapter_key") or "").strip()
        ch_box_env = "parentbox" if _is_matn_bab_or_fasl(ch["chapter_or_fasl"]) else "sectionbox"
        parts.append(r"\clearpage")
        parts.append(r"\setbab{" + tex_esc(ch["book_or_bab"]) + "}")
        parts.append(rf"\label{{mch-{cs}}}")
        parts.append(rf"\begin{{{ch_box_env}}}" + tex_inline(ch["chapter_or_fasl"]) + rf"\end{{{ch_box_env}}}")
        ch_intro_tex = render_section_intro_tex(
            ch.get("chapter_section_intro"),
            _chapter_intro_label(ch["chapter_or_fasl"]),
            allow_term_def=(ch_key in ALLOWED_TERM_DEF_CHAPTER_KEYS),
        )
        if ch_intro_tex:
            parts.append(ch_intro_tex)
        units = group_chapter_issues(ch["issues"], group_by_member)
        for u_idx, unit in enumerate(units):
            if unit["is_group"]:
                parts.append(
                    render_unified_group_810_tex(
                        unit["group"],
                        unit["members_by_num"],
                        include_toc=False,
                        is_first_in_chapter=(u_idx == 0),
                        is_last_in_chapter=(u_idx == len(units) - 1),
                    )
                )
            else:
                parts.append(
                    render_issue_810_tex(
                        unit["issue"],
                        include_toc=False,
                        is_first_in_chapter=(u_idx == 0),
                        is_last_in_chapter=(u_idx == len(units) - 1),
                    )
                )
    parts.append(r"\end{document}")

    with tempfile.TemporaryDirectory(prefix="xe_m810_") as tmpdir:
        tex_file = Path(tmpdir) / "meas.tex"
        tex_file.write_text("\n".join(parts), encoding="utf-8")
        proc = subprocess.run(
            ["xelatex", "-interaction=nonstopmode", "-output-directory", tmpdir, str(tex_file)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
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
        for m in re.finditer(r"\\newlabel\{mch-(\d+)\}\{\{[^}]*\}\{([^}]+)\}", aux_txt):
            cid = int(m.group(1))
            pg_str = re.sub(r"[^0-9]", "", m.group(2).translate(mashriq_to_ascii))
            if pg_str:
                starts[cid] = int(pg_str)

    weights: dict[int, float] = {}
    seqs = [ch["ch_seq"] for ch in chunk]
    for i, cs in enumerate(seqs):
        s_pg = starts.get(cs, 1)
        e_pg = starts.get(seqs[i + 1], total_pgs + 1) - 1 if i + 1 < len(seqs) else total_pgs
        weights[cs] = max(0.8, (e_pg - s_pg + 1) - 0.35)
    return weights


def measure_all_chapters(chapters: list[dict], workers: int = 4) -> list[float]:
    t0 = time.time()
    n = len(chapters)
    num_chunks = min(max(workers * 3, 12), n)
    chunk_size = math.ceil(n / num_chunks)
    chunks = [chapters[i : i + chunk_size] for i in range(0, n, chunk_size)]

    weights_by_seq: dict[int, float] = {}
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_measure_chapter_chunk, ch) for ch in chunks]
        for fut in as_completed(futs):
            weights_by_seq.update(fut.result())

    ordered = [weights_by_seq[ch["ch_seq"]] for ch in chapters]
    print(f"Measured exact XeLaTeX weights for {n} chapters (810 issues) in {time.time() - t0:.1f}s (content sum ≈ {sum(ordered):.1f} pages)", flush=True)
    return ordered


def compute_balanced_volume_plan(chapters: list[dict], weights: list[float], num_volumes: int = 7) -> dict:
    active_groups, group_by_member = load_active_issue_groups()
    n = len(chapters)
    pref_w = [0.0] * (n + 1)
    pref_i = [0] * (n + 1)
    for i in range(n):
        pref_w[i + 1] = pref_w[i] + weights[i]
        pref_i[i + 1] = pref_i[i] + len(group_chapter_issues(chapters[i]["issues"], group_by_member))

    intro_overhead = 22.0  # مقدمة الكتاب (7p) + مقدمة المتن (~15p)
    outro_overhead = 5.0   # خاتمة الكتاب

    def est_vol_pages(l: int, r: int, is_first: bool, is_last: bool) -> float:
        content = pref_w[r] - pref_w[l]
        iss_cnt = pref_i[r] - pref_i[l]
        books = 1
        for idx in range(l + 1, r):
            if chapters[idx]["book_index"] != chapters[idx - 1]["book_index"]:
                books += 1
        toc_entries = iss_cnt + (r - l) + books + (2 if is_first else 1)
        toc_pgs = max(3.0, toc_entries / 20.0)
        overhead = 2.0 + (intro_overhead if is_first else 0.0) + (outro_overhead if is_last else 0.0) + books * 1.4 + toc_pgs
        return content + overhead

    K = num_volumes
    approx_total = pref_w[n] + 12 * 1.4 + intro_overhead + outro_overhead + 48.0 + 2.0 * K
    mean_pg = approx_total / K
    print(f"Estimated total pages ≈ {approx_total:.0f} → K = {K} balanced volumes (mean ≈ {mean_pg:.1f} pages/vol)", flush=True)

    INF = 1e18
    dp = [[INF] * (n + 1) for _ in range(K + 1)]
    ptr = [[-1] * (n + 1) for _ in range(K + 1)]
    dp[0][0] = 0.0

    for k in range(1, K + 1):
        for i in range(k, n - (K - k) + 1):
            best_cost = INF
            best_j = -1
            mid_book_pen = 1600.0 if (i < n and chapters[i]["book_index"] == chapters[i - 1]["book_index"]) else 0.0
            for j in range(k - 1, i):
                if dp[k - 1][j] >= INF:
                    continue
                est = est_vol_pages(j, i, is_first=(k == 1), is_last=(k == K))
                diff = est - mean_pg
                cost = dp[k - 1][j] + diff * diff + mid_book_pen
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

    book_vol_map: dict[int, list[int]] = {}
    for vi, (l, r) in enumerate(ranges, 1):
        seen_b = []
        for idx in range(l, r):
            bi = chapters[idx]["book_index"]
            if bi not in seen_b:
                seen_b.append(bi)
                book_vol_map.setdefault(bi, []).append(vi)

    volumes = []
    for vi, (l, r) in enumerate(ranges, 1):
        v_chs = chapters[l:r]
        books_in_vol = []
        for ch in v_chs:
            bi = ch["book_index"]
            if not books_in_vol or books_in_vol[-1]["book_index"] != bi:
                books_in_vol.append({
                    "book_index": bi,
                    "title": ch["book_or_bab"],
                    "is_continuation": (len(book_vol_map[bi]) > 1 and book_vol_map[bi][0] != vi),
                })

        i_start = v_chs[0]["start_issue"]
        i_end = v_chs[-1]["end_issue"]
        i_cnt = sum(len(ch["issues"]) for ch in v_chs)
        v_grp_cnt = sum(
            1
            for ch in v_chs
            for u in group_chapter_issues(ch["issues"], group_by_member)
            if u["is_group"]
        )
        est_pg = round(est_vol_pages(l, r, is_first=(vi == 1), is_last=(vi == K)))

        ord_plain = VOL_ORDINALS_PLAIN.get(vi, to_ar_num(vi))
        filename = f"الشرح_الكبير_على_مختصر_التحرير_المجلد_{ord_plain}.pdf"

        volumes.append({
            "vol": vi,
            "vol_label_vocalized": VOL_ORDINALS_VOCALIZED.get(vi, f"المُجَلَّدُ {to_ar_num(vi)}"),
            "vol_label_plain": f"المجلد {ord_plain.replace('_', ' ')}",
            "filename": filename,
            "has_introduction": (vi == 1),
            "has_matn_intro": (vi == 1),
            "has_outro": (vi == K),
            "chapter_seq_start": v_chs[0]["ch_seq"],
            "chapter_seq_end": v_chs[-1]["ch_seq"],
            "chapter_count": len(v_chs),
            "issue_start": i_start,
            "issue_end": i_end,
            "issue_count": i_cnt,
            "unified_groups_count": v_grp_cnt,
            "books": books_in_vol,
            "estimated_pages": est_pg,
            "actual_pages": None,
            "file_size_mb": None,
            "bookmarks_count": None,
        })

    return {
        "schema": "sharh_muwahhad_mutairi_810_volumes_v5_unified_groups",
        "engine": "XeLaTeX + polyglossia/bidi + perpage + tikz + hyperref",
        "book_title_use_main": BOOK_TITLE_USE_MAIN,
        "book_title": BOOK_TITLE_MAIN_VOC if BOOK_TITLE_USE_MAIN else BOOK_TITLE_SUB_VOC,
        "book_title_plain": BOOK_TITLE_MAIN_PLAIN if BOOK_TITLE_USE_MAIN else BOOK_TITLE_SUB_PLAIN,
        "book_conjunction": BOOK_TITLE_CONJUNCTION if BOOK_TITLE_USE_MAIN else "",
        "book_subtitle": BOOK_TITLE_SUB_VOC if BOOK_TITLE_USE_MAIN else "",
        "book_subtitle_plain": BOOK_TITLE_SUB_PLAIN if BOOK_TITLE_USE_MAIN else "",
        "book_full_title": get_running_book_title(),
        "author": BOOK_AUTHOR,
        "page_size_cm": "17x24",
        "margins_cm": {"top": 2.5, "right": 1.8, "bottom": 2.0, "left": 1.8, "text_width": 13.4},
        "fonts": {
            "body": "Amiri 14pt",
            "matn": "Amiri Bold + FakeBold=1.35 (15pt matn box & inline fakk quotes in #5E1120)",
            "footnotes": "Amiri 12pt (per-page resetting via perpage, 3.35cm right rule)",
            "quran": "Amiri Quran",
            "major_titles": "Aref Ruqaa",
            "running_header": "Tajawal Bold",
        },
        "cover_image": "assets/sharh_muwahhad_cover.jpg",
        "total_books": len({ch["book_index"] for ch in chapters}),
        "total_chapters": len(chapters),
        "total_issues": 810,
        "unified_groups_total": len(active_groups),
        "has_intro": True,
        "has_outro": True,
        "total_volumes": K,
        "volumes": volumes,
    }


# ---------------------------------------------------------------------------
# Phase 2: Compile One Complete Volume PDF (3 XeLaTeX Passes)
# ---------------------------------------------------------------------------
def export_one_volume(
    vol_spec: dict,
    vol_chapters: list[dict],
    intro_doc: dict | None,
    outro_doc: dict | None,
    dump_tex_dir: Path | None = None,
) -> dict:
    t0 = time.time()
    vi = vol_spec["vol"]
    PDF_OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_pdf = PDF_OUT_DIR / vol_spec["filename"]

    tex_src = build_volume_tex(vol_spec, vol_chapters, intro_doc, outro_doc)

    if dump_tex_dir is not None:
        dump_tex_dir.mkdir(parents=True, exist_ok=True)
        (dump_tex_dir / f"vol_{vi:02d}.tex").write_text(tex_src, encoding="utf-8")

    with tempfile.TemporaryDirectory(prefix=f"xe810_v{vi}_") as tmpdir:
        tex_file = Path(tmpdir) / f"vol_{vi:02d}.tex"
        tex_file.write_text(tex_src, encoding="utf-8")

        last_out = ""
        for p_num in (1, 2, 3):
            proc = subprocess.run(
                ["xelatex", "-interaction=nonstopmode", "-output-directory", tmpdir, str(tex_file)],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            last_out = proc.stdout
            if p_num == 3 and proc.returncode != 0:
                err_lines = [ln for ln in last_out.splitlines() if ln.startswith("!") or "Error" in ln][:10]
                print(f"  [Vol {vi}] WARNING exit={proc.returncode}: {err_lines[:4]}", flush=True)

        if dump_tex_dir is not None:
            log_file = Path(tmpdir) / f"vol_{vi:02d}.log"
            if log_file.exists():
                (dump_tex_dir / f"vol_{vi:02d}.log").write_text(
                    log_file.read_text(encoding="utf-8", errors="ignore"),
                    encoding="utf-8",
                )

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
    print(f"✓ [Vol {vi:2d}] {vol_spec['filename']} — {total_pages} pages, {size_mb:.2f} MB ({len(toc)} bookmarks) in {elapsed:.1f}s", flush=True)
    return {
        "vol": vi,
        "actual_pages": total_pages,
        "file_size_mb": size_mb,
        "bookmarks_count": len(toc),
    }


def _export_vol_worker(args: tuple) -> dict:
    return export_one_volume(*args)


def main() -> None:
    parser = argparse.ArgumentParser(description="Export الشرح الكبير على مختصر التحرير (810 issues + 159 unified groups) multi-volume PDFs via XeLaTeX (v5)")
    parser.add_argument("--measure-only", action="store_true")
    parser.add_argument("--use-existing-plan", action="store_true")
    parser.add_argument("--volumes", type=str, default="")
    parser.add_argument("--num-volumes", type=int, default=7)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--dump-tex-dir", type=str, default="", help="Optional directory to save generated vol_XX.tex and .log files")
    parser.add_argument("--pilot-chapters", type=str, default="", help="Comma-separated chapter_keys (e.g. 2.01,5.02) to compile a fast pilot PDF")
    parser.add_argument("--pilot-out", type=str, default="", help="Output path for pilot PDF when --pilot-chapters is set")
    args = parser.parse_args()

    dump_tex_dir = Path(args.dump_tex_dir).resolve() if args.dump_tex_dir.strip() else None

    intro_doc, chapters, outro_doc = load_mutairi_810_chapters()
    active_groups, group_by_member = load_active_issue_groups()
    print(
        f"Loaded data/mutairi_810/: intro + {len(chapters)} chapters + 810 issues "
        f"({len(active_groups)} active unified groups) + outro",
        flush=True,
    )

    if args.pilot_chapters.strip():
        want_keys = [x.strip() for x in args.pilot_chapters.split(",") if x.strip()]
        pilot_chs = [ch for ch in chapters if str(ch.get("chapter_key") or "").strip() in want_keys]
        if not pilot_chs:
            raise SystemExit(f"No chapters matched --pilot-chapters={want_keys}")
        pilot_spec = {
            "vol": 1,
            "vol_label_vocalized": "عَيِّنَةٌ تَجْرِيبِيَّةٌ",
            "vol_label_plain": "عينة تجريبية",
            "filename": "pilot_sample.pdf",
            "has_introduction": False,
            "has_matn_intro": False,
            "has_outro": False,
            "books": [
                {"book_index": ch["book_index"], "title": ch["book_or_bab"], "is_continuation": False}
                for ch in pilot_chs
            ],
        }
        tex_src = build_volume_tex(pilot_spec, pilot_chs, None, None)
        out_path = Path(args.pilot_out).resolve() if args.pilot_out.strip() else (REPO_ROOT / "pilot_sample.pdf")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="xe810_pilot_") as tmpdir:
            tex_file = Path(tmpdir) / "pilot.tex"
            tex_file.write_text(tex_src, encoding="utf-8")
            last_out = ""
            for p_num in (1, 2, 3):
                proc = subprocess.run(
                    ["xelatex", "-interaction=nonstopmode", "-output-directory", tmpdir, str(tex_file)],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                )
                last_out = proc.stdout
            built_pdf = Path(tmpdir) / "pilot.pdf"
            if not built_pdf.exists():
                raise RuntimeError(f"Pilot PDF failed!\n{last_out[-2500:]}")
            pdf = pymupdf.open(str(built_pdf))
            pdf.save(str(out_path), garbage=3, deflate=True)
            print(f"✓ Pilot PDF built: {out_path} ({len(pdf)} pages, {len(pdf.get_toc())} bookmarks)", flush=True)
            pdf.close()
        return

    ch_by_seq = {ch["ch_seq"]: ch for ch in chapters}

    if args.use_existing_plan and PLAN_PATH_PRIMARY.exists():
        plan = json.loads(PLAN_PATH_PRIMARY.read_text(encoding="utf-8"))
        # Keep title & unified-groups metadata synced with Single Source of Truth
        plan["schema"] = "sharh_muwahhad_mutairi_810_volumes_v5_unified_groups"
        plan["book_title_use_main"] = BOOK_TITLE_USE_MAIN
        plan["book_title"] = BOOK_TITLE_MAIN_VOC if BOOK_TITLE_USE_MAIN else BOOK_TITLE_SUB_VOC
        plan["book_title_plain"] = BOOK_TITLE_MAIN_PLAIN if BOOK_TITLE_USE_MAIN else BOOK_TITLE_SUB_PLAIN
        plan["book_conjunction"] = BOOK_TITLE_CONJUNCTION if BOOK_TITLE_USE_MAIN else ""
        plan["book_subtitle"] = BOOK_TITLE_SUB_VOC if BOOK_TITLE_USE_MAIN else ""
        plan["book_subtitle_plain"] = BOOK_TITLE_SUB_PLAIN if BOOK_TITLE_USE_MAIN else ""
        plan["book_full_title"] = get_running_book_title()
        plan["unified_groups_total"] = len(active_groups)
        for v in plan["volumes"]:
            ord_plain = VOL_ORDINALS_PLAIN.get(int(v["vol"]), to_ar_num(int(v["vol"])))
            v["filename"] = f"الشرح_الكبير_على_مختصر_التحرير_المجلد_{ord_plain}.pdf"
            v_chs = [ch_by_seq[s] for s in range(v["chapter_seq_start"], v["chapter_seq_end"] + 1)]
            v["unified_groups_count"] = sum(
                1
                for ch in v_chs
                for u in group_chapter_issues(ch["issues"], group_by_member)
                if u["is_group"]
            )
        print(f"Loaded existing volume plan ({plan['total_volumes']} volumes, {len(active_groups)} unified groups)", flush=True)
    else:
        weights = measure_all_chapters(chapters, workers=args.workers)
        plan = compute_balanced_volume_plan(chapters, weights, num_volumes=args.num_volumes)
        for pth in (PLAN_PATH_PRIMARY, PLAN_PATH_COMPAT):
            pth.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Saved v5 volume plan to {PLAN_PATH_PRIMARY} & {PLAN_PATH_COMPAT}", flush=True)

    print("\n=== VOLUME PLAN SUMMARY (v5 — 810 ISSUES / 159 UNIFIED GROUPS) ===", flush=True)
    for v in plan["volumes"]:
        b_str = " | ".join((("تتمة " + b["title"]) if b.get("is_continuation") else b["title"]) for b in v["books"])
        print(
            f"  Vol {v['vol']:2d}: {v['filename']:38s} | est={v['estimated_pages']:4d}p | "
            f"chapters={v['chapter_seq_start']:3d}..{v['chapter_seq_end']:3d} ({v['chapter_count']:2d}) | "
            f"issues={v['issue_start']:3d}..{v['issue_end']:3d} ({v['issue_count']:3d}, {v.get('unified_groups_count', 0):2d} groups) | {b_str}",
            flush=True,
        )

    if args.measure_only:
        return

    selected_vols = {int(x.strip()) for x in args.volumes.split(",") if x.strip()} if args.volumes.strip() else None

    tasks = []
    for v in plan["volumes"]:
        if selected_vols and v["vol"] not in selected_vols:
            continue
        v_chs = [ch_by_seq[s] for s in range(v["chapter_seq_start"], v["chapter_seq_end"] + 1)]
        tasks.append((v, v_chs, intro_doc if v.get("has_matn_intro") else None, outro_doc if v.get("has_outro") else None, dump_tex_dir))

    t_all = time.time()
    results_by_vol: dict[int, dict] = {}
    max_w = min(args.workers, len(tasks))
    if max_w <= 1:
        for t in tasks:
            r = export_one_volume(*t)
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

    plan["total_actual_pages"] = sum(int(v.get("actual_pages") or 0) for v in plan["volumes"])
    for pth in (PLAN_PATH_PRIMARY, PLAN_PATH_COMPAT):
        pth.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nAll selected volumes exported in {time.time() - t_all:.1f}s (total pages = {plan['total_actual_pages']}).", flush=True)


if __name__ == "__main__":
    main()
