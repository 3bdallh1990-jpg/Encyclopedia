#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
بناء ملفات التجزئة الخفيفة (Lazy-Loaded Web Chunks) لكتاب «القواعد والفوائد الأصولية»
لابن اللحّام الحنبلي (ت 803هـ) لقارئ موقع موسوعة الأصول الحنبلية.

الضوابط المعتمدة:
1. يقرأ data/qawaid_ibn_lahham/qawaid_rushd_full.json للقراءة فقط دون المساس بأي ملف خام.
2. يستبعد أقسام مقدمة التحقيق (study_intro) والفهارس الورقية (general_indices)؛ ليقتصر العرض
   على متن ابن اللحّام الأصيل (72 قسماً: مقدمة المؤلف + 66 قاعدة + فصلان وفوائد ملحقة).
3. ينقّي المتن والعناوين تماماً من شارات الصفحات [ص X] ومن معقوفات مقابلة النسخ الخطية [...]،
   وينقل التنبيهات التحريرية الخمسة إلى حواشٍ تفاعلية، ويدمج انقطاع الأسطر بين الصفحات بسلاسة.
4. يعيد ترقيم الحواشي ترقيماً تسلسلياً متصلاً لكل قسم/قاعدة (1، 2، 3...) دون أي إحالة لرقم
   صفحة مطبوعة، مع الحفاظ التام على أقواس الآيات القرآنية ﴿...﴾.
5. يصنّف الأقسام الـ 72 تصنيفاً موضوعياً أصولياً دقيقاً وفق ترتيب أبواب «مختصر التحرير»
   المعتمد في الموسوعة (data/unified/canonical_order.json).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
INPUT_JSON = REPO_ROOT / "data" / "qawaid_ibn_lahham" / "qawaid_rushd_full.json"
OUT_DIR = REPO_ROOT / "data" / "qawaid_ibn_lahham" / "web_chunks"

FN_TAG_RE = re.compile(r"\[\[fn:([^\]]+)\]\]")
DIACRITICS_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")

# ---------------------------------------------------------------------------
# 1. العناوين العلمية المنقّحة لجميع أقسام متن ابن اللحّام (72 قسماً)
# ---------------------------------------------------------------------------
CLEAN_TITLES: Dict[str, str] = {
    "intro": "مقدمة المؤلف",
    "qaida_01": "القاعدة الأولى: حدّ الفقه وأقسامه",
    "qaida_02": "القاعدة الثانية: شرط المكلف (الصبي والمجنون)",
    "qaida_03": "القاعدة الثالثة: تكليف الناسي حال نسيانه",
    "qaida_04": "القاعدة الرابعة: تكليف المغمى عليه",
    "qaida_05": "القاعدة الخامسة: تكليف السكران",
    "qaida_06": "القاعدة السادسة: تكليف المكرَه",
    "qaida_07": "القاعدة السابعة: خطاب الكفار بفروع الإسلام",
    "qaida_08": "القاعدة الثامنة: اشتراط علم المكلف بما كُلّف به (تكليف الغافل)",
    "qaida_09": "القاعدة التاسعة: الترك هل هو من قسم الأفعال أم لا؟",
    "qaida_10": "القاعدة العاشرة: الفرض والواجب هل هما مترادفان؟",
    "qaida_11": "القاعدة الحادية عشرة: الواجب المعيّن والواجب المخيّر",
    "qaida_12": "القاعدة الثانية عشرة: تحريم واحدٍ لا بعينه",
    "qaida_13": "القاعدة الثالثة عشرة: الواجب المضيّق والواجب الموسّع",
    "qaida_14": "القاعدة الرابعة عشرة: استقرار الوجوب في العبادة الموسّعة بدخول الوقت",
    "qaida_15": "القاعدة الخامسة عشرة: موت المكلف في الأمر على التراخي بعد التمكن",
    "qaida_16": "القاعدة السادسة عشرة: تضيّق العبادة الموسّعة بغلبة ظن عدم البقاء",
    "qaida_17": "القاعدة السابعة عشرة: ما لا يتمّ الواجب إلا به",
    "qaida_18": "القاعدة الثامنة عشرة: الزيادة على الواجب إذا تميّزت أو لم تتميّز",
    "qaida_19": "القاعدة التاسعة عشرة: الأمر المطلق لا يتناول المكروه",
    "qaida_20": "القاعدة العشرون: حكم الأعيان المنتفع بها قبل ورود الشرع",
    "qaida_21": "القاعدة الحادية والعشرون: البطلان والفساد هل هما مترادفان؟",
    "qaida_22": "القاعدة الثانية والعشرون: العزيمة والرخصة",
    "qaida_23": "القاعدة الثالثة والعشرون: ثبوت اللغة قياساً",
    "qaida_24": "القاعدة الرابعة والعشرون: من أنواع المجاز إطلاق البعض على الكل وعكسه",
    "qaida_25": "القاعدة الخامسة والعشرون: تعارض الحقيقة المرجوحة والمجاز الراجح",
    "qaida_26": "القاعدة السادسة والعشرون: تعارض مجاز الزيادة ومجاز النقصان",
    "qaida_27": "القاعدة السابعة والعشرون: تعارض المجاز والإضمار",
    "qaida_28": "القاعدة الثامنة والعشرون: إطلاق المشتق باعتبار الحال أو غيره",
    "qaida_29": "القاعدة التاسعة والعشرون: الواو العاطفة هل تفيد الترتيب أم لا؟",
    "qaida_30": "القاعدة الثلاثون: الفاء العاطفة ومقتضاها (الترتيب والتعقيب)",
    "qaida_31": "القاعدة الحادية والثلاثون: حرف «ثمّ» ومقتضاه (الترتيب والتراخي)",
    "qaida_32": "القاعدة الثانية والثلاثون: «إنّما» وإفادتها الحصر",
    "qaida_33": "القاعدة الثالثة والثلاثون: الباء ومعانيها (الإلصاق والتبعيض)",
    "qaida_34": "القاعدة الرابعة والثلاثون: «حتى» ومعانيها في الغاية",
    "qaida_35": "القاعدة الخامسة والثلاثون: «إلى» لانتهاء الغاية ودخول ما بعدها",
    "qaida_36": "القاعدة السادسة والثلاثون: «في» للظرفية الحقيقية والتقديرية والمجازية",
    "qaida_37": "القاعدة السابعة والثلاثون: «مِن» ومعانيها (التبعيض والتبيين وابتداء الغاية)",
    "qaida_38": "القاعدة الثامنة والثلاثون: إطلاق الكلام والقول والكلمة على الحروف ومدلولها",
    "qaida_39": "القاعدة التاسعة والثلاثون: هل يُشترط في الكلام أن يكون من ناطق واحد؟",
    "qaida_40": "القاعدة الأربعون: القراءة الشاذة هل هي حجة أم لا؟",
    "qaida_41": "القاعدة الحادية والأربعون: لزوم حكم الناسخ للمكلف قبل علمه به",
    "qaida_42": "القاعدة الثانية والأربعون: لفظة «أمر» حقيقة في القول ومجاز في الفعل",
    "qaida_43": "القاعدة الثالثة والأربعون: الأمر المجرد عن قرينة هل يقتضي الوجوب؟",
    "qaida_44": "القاعدة الرابعة والأربعون: الأمر الوارد بعد حظر ماذا يقتضي؟",
    "qaida_45": "القاعدة الخامسة والأربعون: الأمر الوارد بعد استئذان ماذا يقتضي؟",
    "qaida_46": "القاعدة السادسة والأربعون: الأمر المطلق هل يقتضي المرة أم التكرار؟",
    "qaida_47": "القاعدة السابعة والأربعون: الأمر المطلق هل يقتضي الفور أم التراخي؟",
    "qaida_48": "القاعدة الثامنة والأربعون: الأمر بالشيء نهي عن أضداده وعكسه",
    "qaida_49": "القاعدة التاسعة والأربعون: فرض العين وفرض الكفاية",
    "qaida_50": "القاعدة الخمسون: أمر الله المكلف بما يعلم أنه لا يفعله",
    "qaida_51": "القاعدة الحادية والخمسون: النهي ومقتضاه واقتضاؤه الفساد",
    "qaida_705": "فصل: العموم والخصوص",
    "qaida_52": "القاعدة الثانية والخمسون: المفرد المحلّى بالألف واللام يقتضي العموم",
    "qaida_53": "القاعدة الثالثة والخمسون: المفرد المضاف يعمّ",
    "qaida_54": "القاعدة الرابعة والخمسون: النكرة في سياق النفي تعمّ",
    "qaida_55": "القاعدة الخامسة والخمسون: النكرة في سياق الإثبات للامتنان تعمّ",
    "qaida_56": "القاعدة السادسة والخمسون: النكرة في سياق الشرط تعمّ",
    "qaida_57": "القاعدة السابعة والخمسون: دخول المتكلم في عموم خطابه",
    "qaida_58": "القاعدة الثامنة والخمسون: دخول المخاطَب في العمومات الواقعة معه",
    "qaida_59": "القاعدة التاسعة والخمسون: دخول العبيد في مطلق الخطاب",
    "qaida_871": "فوائد أصولية في العام",
    "qaida_60": "القاعدة الستون: ألفاظ الجموع المنكرة هل تفيد العموم؟",
    "qaida_61": "القاعدة الحادية والستون: العبرة بعموم اللفظ لا بخصوص السبب",
    "qaida_62": "القاعدة الثانية والستون: الاستثناء وشروطه وأحكامه",
    "qaida_63": "القاعدة الثالثة والستون: إذا بطل الخصوص هل يبطل العموم؟",
    "qaida_64": "القاعدة الرابعة والستون: المطلق والمقيد",
    "qaida_65": "القاعدة الخامسة والستون: المفهوم (الموافقة والمخالفة)",
    "qaida_66": "القاعدة السادسة والستون: إجماع الخلفاء الأربعة مع مخالفة مجتهد صحابي",
    "fawaid_1161": "الفائدة الأولى: القائف هل هو كحاكم أو شاهد؟",
    "fawaid_1165": "الفائدة الثانية: غصب الجارية ووطؤها ومهرها وتخريجها",
    "fawaid_1190": "الفائدة الثالثة: مسألة الظفر بالحق وتخريجها",
}

# ---------------------------------------------------------------------------
# 2. التصنيف الموضوعي الأصولي على ترتيب أبواب «مختصر التحرير»
#    (مطابق لتسلسل data/unified/canonical_order.json)
# ---------------------------------------------------------------------------
MUKHTASAR_THEMES: List[dict] = [
    {
        "id": "th_01_muqaddimat",
        "order": 1,
        "title": "المقدمات الأصولية وحدّ الفقه",
        "subtitle": "مقابل: المقدمات في مختصر التحرير",
        "section_ids": ["intro", "qaida_01"],
    },
    {
        "id": "th_02_lughawiyat",
        "order": 2,
        "title": "المباحث اللغوية وتفسير الحروف",
        "subtitle": "مقابل: المباحث اللغوية (ثبوت اللغة قياساً، الحقيقة والمجاز، المشتق، الكلام، وتفسير الحروف)",
        "section_ids": [
            "qaida_23", "qaida_24", "qaida_25", "qaida_26", "qaida_27", "qaida_28",
            "qaida_38", "qaida_39",
            "qaida_29", "qaida_30", "qaida_31", "qaida_32", "qaida_33",
            "qaida_34", "qaida_35", "qaida_36", "qaida_37",
        ],
    },
    {
        "id": "th_03_taklif_awarid",
        "order": 3,
        "title": "مقدمات الأحكام والتكليف وعوارض الأهلية",
        "subtitle": "مقابل: مقدمات الأحكام وخطاب التكليف وموانعه (حكم الأعيان، الصبي والمجنون، الناسي، المغمى عليه، السكران، المكرَه، الكفار، الغافل، الترك)",
        "section_ids": [
            "qaida_20",
            "qaida_02", "qaida_03", "qaida_04", "qaida_05",
            "qaida_06", "qaida_07", "qaida_08", "qaida_09",
        ],
    },
    {
        "id": "th_04_ahkam_taklifi_wadai",
        "order": 4,
        "title": "الأحكام التكليفية والوضعية",
        "subtitle": "مقابل: الأحكام التكليفية وخطاب الوضع (الفرض والواجب، المخيّر والموسّع والمضيّق، ما لا يتم الواجب إلا به، المكروه، البطلان والفساد، العزيمة والرخصة)",
        "section_ids": [
            "qaida_10", "qaida_11", "qaida_12", "qaida_13", "qaida_14",
            "qaida_15", "qaida_16", "qaida_17", "qaida_18", "qaida_19",
            "qaida_21", "qaida_22",
        ],
    },
    {
        "id": "th_05_adillah",
        "order": 5,
        "title": "الأدلة الشرعية: الكتاب والإجماع",
        "subtitle": "مقابل: باب الكتاب (القراءة الشاذة) وباب الإجماع (إجماع الخلفاء الأربعة)",
        "section_ids": ["qaida_40", "qaida_66"],
    },
    {
        "id": "th_06_amr_nahy",
        "order": 6,
        "title": "الأمر والنهي",
        "subtitle": "مقابل: باب الأمر وباب النهي (صيغة الأمر، الأمر بعد الحظر والاستئذان، المرة والتكرار، الفور، الضد، فرض الكفاية، النهي)",
        "section_ids": [
            "qaida_42", "qaida_43", "qaida_44", "qaida_45", "qaida_46",
            "qaida_47", "qaida_48", "qaida_49", "qaida_50", "qaida_51",
        ],
    },
    {
        "id": "th_07_amm_takhsis",
        "order": 7,
        "title": "العام والخاص والتخصيص والاستثناء",
        "subtitle": "مقابل: باب العام والخاص وباب التخصيص (صيغ العموم، النكرة، دخول المتكلم والمخاطَب والعبيد، عموم اللفظ، الاستثناء)",
        "section_ids": [
            "qaida_705",
            "qaida_52", "qaida_53", "qaida_54", "qaida_55", "qaida_56",
            "qaida_57", "qaida_58", "qaida_59", "qaida_871",
            "qaida_60", "qaida_61", "qaida_62", "qaida_63",
        ],
    },
    {
        "id": "th_08_dalalat_naskh",
        "order": 8,
        "title": "المطلق والمقيد والمفهوم والنسخ",
        "subtitle": "مقابل: باب المطلق والمقيد وباب المنطوق والمفهوم وباب النسخ",
        "section_ids": ["qaida_64", "qaida_65", "qaida_41"],
    },
    {
        "id": "th_09_fawaid",
        "order": 9,
        "title": "الفوائد الفقهية والتخريجية الملحقة",
        "subtitle": "ملحق الكتاب: مسائل فقهية وأصولية ملحقة بآخر القواعد",
        "section_ids": ["fawaid_1161", "fawaid_1165", "fawaid_1190"],
    },
]

# التنبيهات التحريرية الخمسة في المتن التي تُنقل إلى حواشٍ تفاعلية ليصفو نص المؤلف تماماً
EDITORIAL_TO_FOOTNOTE: List[Tuple[str, str]] = [
    (
        "[في مطبوعة الرشد: ٨ - ومنها]",
        "تنبيه تحريري: ورد الترقيم في المطبوع «٨ - ومنها» سهواً، والصواب التسلسلي المثبت في المتن «٢٨ - ومنها».",
    ),
    (
        "[في مطبوعة الرشد: هذ]",
        "تنبيه تحريري: سقطت الألف من كلمة «هذا» في الأصل المطبوع فطُبعت «هذ»، وأُثبت الصواب في المتن.",
    ),
    (
        "[تنبيه: انقطع الكلام هنا لبياض الصفحات ٤٩٨–٥٠٠ في النسخة المصوّرة من طبعة الرشد]",
        "تنبيه تحريري: انقطع الكلام في هذا الموضع لبياض ثلاث صفحات في النسخة المصوّرة من الأصل المطبوع.",
    ),
    (
        "[في مطبوعة الرشد: أنه أنه]",
        "تنبيه تحريري: تكررت كلمة «أنه» خطأً في الأصل المطبوع، واكتُفي بالصواب في المتن.",
    ),
    (
        "[في مطبوعة الرشد: مراخيض]",
        "تنبيه تحريري: طُبعت الكلمة في الأصل المطبوع «مراخيض» بالخاء سهواً، والصواب المثبت في المتن «مراحيض».",
    ),
]

# بداية فقرة/عنوان مستقل لا يندمج مع آخر الصفحة السابقة
NEW_BLOCK_START_RE = re.compile(
    r"^(?:[٠-٩0-9]+\s*[-–ـ\.]|\([أابجدهوزحطيكلمنسعفصقرشتثخذضظغ]\)|"
    r"فصل|مسألة|تنبيه|تتمة|فرع|فائدة|فوائد|قاعدة|القاعدة|المسألة|"
    r"أحدها|أحدهما|إحداهما|الثاني|الثانية|الثالث|الثالثة|الرابع|الرابعة|الخامس|الخامسة|"
    r"أولاً|ثانياً|ثالثاً|رابعاً|خامساً|وأما|أما|فأما|فإن\s+قيل|فإن\s+قلت|قلت|قال\s+المؤلف|\*)"
)

# نهاية جملة مكتملة
SENTENCE_END_RE = re.compile(r"(?:[\.\؟\?!:»﴾]|\-\s*والله أعلم\s*\-)\s*$")

# بادئة كلمة مقطوعة بمعقوفتين يتلوها وسم حاشية وسط الكلمة مثل [الـ][[fn:p4_1]]قاعدة أو [و][[fn:p258_3]]أما
MIDWORD_BRACKET_FN_RE = re.compile(
    r"\[([\u0621-\u064A\u064B-\u065F\u0670]+?)(?:ـ)?\](\[\[fn:[^\]]+\]\])([\u0621-\u064A\u064B-\u065F\u0670]+)"
)
# بادئة كلمة مقطوعة بتطويل بدون حاشية مثل [الـ]قاعدة
TATWEEL_BRACKET_RE = re.compile(
    r"\[([\u0621-\u064A\u064B-\u065F\u0670]+?)ـ\]([\u0621-\u064A\u064B-\u065F\u0670]+)"
)


def normalize_ar(text: str) -> str:
    s = FN_TAG_RE.sub(" ", text)
    s = DIACRITICS_RE.sub("", s)
    s = re.sub(r"[أإآٱ]", "ا", s)
    s = s.replace("ى", "ي").replace("ة", "ه")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def purify_block_text(text: str, extra_footnotes: Dict[str, dict], sec_id: str, ed_counter: List[int]) -> str:
    """ينقّي نص الفقرة من معقوفات النسخ الخطية والتنبيهات المطبوعة مع إبقاء وسوم الحواشي والآيات."""
    s = text

    # 1) معالجة التنبيهات التحريرية الخمسة: حذف تنبيهات الطباعة الأربعة واستبقاء تنبيه بياض القاعدة ٣٧ الجوهري
    for needle, note_text in EDITORIAL_TO_FOOTNOTE:
        if needle in s:
            if "بياض" in needle or "بياض" in note_text:
                ed_counter[0] += 1
                ed_id = f"ed_{sec_id}_{ed_counter[0]}"
                extra_footnotes[ed_id] = {
                    "text": "تنبيه: انقطع الكلام في هذا الموضع لبياض ثلاث صفحات في النسخة المصوّرة من الأصل المطبوع."
                }
                s = s.replace(" " + needle, f"[[fn:{ed_id}]]")
                s = s.replace(needle, f"[[fn:{ed_id}]]")
            else:
                s = s.replace(" " + needle, "")
                s = s.replace(needle, "")

    # 2) معالجة تقطيع الكلمة مثل [الـ][[fn:p194_1]]قاعدة أو [و][[fn:p258_3]]أما
    s = MIDWORD_BRACKET_FN_RE.sub(r"\1\3\2", s)
    s = TATWEEL_BRACKET_RE.sub(r"\1\2", s)

    # 3) حماية وسوم [[fn:...]] مؤقتاً قبل إزالة أي [ أو ] متبقية من مقابلة المخطوطات
    placeholders: List[str] = []

    def _hold(m: re.Match) -> str:
        idx = len(placeholders)
        placeholders.append(m.group(0))
        return f"\uE000FN{idx}\uE001"

    s = FN_TAG_RE.sub(_hold, s)

    # إزالة جميع المعقوفات [ ] الخاصة بمقابلة المخطوطات (مع الحفاظ التام على ﴿...﴾)
    s = s.replace("[", "").replace("]", "")

    # استعادة وسوم الحواشي
    for idx, tag in enumerate(placeholders):
        s = s.replace(f"\uE000FN{idx}\uE001", tag)

    # 4) إزالة تكرار نفس رقم الحاشية في سطر عنوان القاعدة مثل: القاعدة[[fn:p4_1]] الأولى[[fn:p4_1]]
    s = re.sub(
        r"^(القاعدة|المسألة)(\[\[fn:([^\]]+)\]\])(\s+[^\n]{2,45}?)(\[\[fn:\3\]\])",
        r"\1\4\5",
        s,
    )
    # إزالة أي تكرار متلاصق تماماً لنفس وسم الحاشية
    s = re.sub(r"(\[\[fn:([^\]]+)\]\])(?:\s*\[\[fn:\2\]\])+", r"\1", s)

    # 5) تنظيف المسافات الزائدة حول علامات الترقيم ووسوم الحواشي دون الإضرار بالأسطر الجديدة
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"[ \t]+([،؛\.\!\؟:»\)])", r"\1", s)
    s = re.sub(r"([«\(])[ \t]+", r"\1", s)
    s = re.sub(r"[ \t]+(\[\[fn:)", r"\1", s)
    return s.strip()


def merge_and_renumber_section(sec: dict, clean_title: str) -> Tuple[List[str], Dict[str, dict]]:
    """
    يدمج فقرات الصفحات المنفصلة في فقرات قرائية طبيعية خالية من فواصل [ص X]،
    ويطبّق محرك التصفية والاختصار الموحّد للحواشي، ثم يعيد ترقيم الحواشي المتبقية
    تسلسلياً متصلاً (1، 2، 3...) داخل القسم مع تنظيف المسافات حول علامات الترقيم.
    """
    from qawaid_footnotes_cleaner import filter_and_condense_footnote

    orig_fns: Dict[str, dict] = sec.get("footnotes", {}) or {}
    extra_fns: Dict[str, dict] = {}
    ed_counter = [0]

    # استخراج جميع الفقرات النظيفة من الصفحات مع دمج الجمل المقطوعة عند حدود الصفحات
    merged_blocks: List[str] = []
    for para in sec.get("paragraphs", []):
        raw = str(para.get("text", "")).strip()
        if not raw:
            continue
        sub_blocks = [b.strip() for b in re.split(r"\n\s*\n", raw) if b.strip()]
        for b_idx, blk in enumerate(sub_blocks):
            clean_blk = purify_block_text(blk, extra_fns, sec["id"], ed_counter)
            if not clean_blk:
                continue

            if merged_blocks and b_idx == 0:
                prev_plain = FN_TAG_RE.sub("", merged_blocks[-1]).strip()
                cur_plain = FN_TAG_RE.sub("", clean_blk).strip()
                if (
                    prev_plain
                    and not SENTENCE_END_RE.search(prev_plain)
                    and not NEW_BLOCK_START_RE.match(cur_plain)
                    and len(prev_plain) > 25
                ):
                    merged_blocks[-1] = merged_blocks[-1].rstrip() + " " + clean_blk.lstrip()
                    continue

            merged_blocks.append(clean_blk)

    # تصفية واختصار الحواشي بالمحرك الموحّد قبل إعادة الترقيم
    all_source_fns: Dict[str, dict] = {}
    all_source_fns.update(orig_fns)
    all_source_fns.update(extra_fns)

    filtered_source_fns: Dict[str, str] = {}
    for fid, fobj in all_source_fns.items():
        condensed = filter_and_condense_footnote(str(fobj.get("text", "")))
        if condensed:
            filtered_source_fns[fid] = condensed

    # إزالة أرقام الحواشي المحذوفة وتنظيف المسافات حول علامات الترقيم في كل سطر
    cleaned_blocks: List[str] = []
    for blk in merged_blocks:
        lines_out: List[str] = []
        for ln in blk.splitlines():
            ln_clean = FN_TAG_RE.sub(
                lambda m: m.group(0) if m.group(1) in filtered_source_fns else "",
                ln,
            )
            ln_clean = re.sub(r"[ \t]{2,}", " ", ln_clean)
            ln_clean = re.sub(r"[ \t]+([،؛\.\!\؟:»\)])", r"\1", ln_clean)
            ln_clean = re.sub(r"([«\(])[ \t]+", r"\1", ln_clean)
            ln_clean = re.sub(r"[ \t]+(\[\[fn:)", r"\1", ln_clean)
            ln_clean = ln_clean.strip()
            if ln_clean:
                lines_out.append(ln_clean)
        if lines_out:
            cleaned_blocks.append("\n".join(lines_out))

    # إزالة السطر الافتتاحي الصرف المكرر للعنوان بعد التصفية (مثل «القاعدة الثانية»)
    if cleaned_blocks:
        first_lines = cleaned_blocks[0].splitlines()
        fp0 = FN_TAG_RE.sub("", first_lines[0]).strip()
        if not FN_TAG_RE.search(first_lines[0]) and (
            fp0 == clean_title
            or (
                len(fp0) <= 45
                and re.match(r"^(?:القاعدة|المسألة)\s+\S+(?:\s+\S+){0,3}$", fp0)
                and ":" not in fp0
            )
        ):
            if len(first_lines) > 1:
                cleaned_blocks[0] = "\n".join(first_lines[1:]).strip()
            else:
                cleaned_blocks.pop(0)

    # إعادة ترقيم الحواشي المتبقية تسلسلياً (1، 2، 3...) حسب ترتيب ظهورها الفعلي في القسم
    old_to_seq: Dict[str, int] = {}
    seq_footnotes: Dict[str, dict] = {}
    next_num = 1

    def _renumber_match(m: re.Match) -> str:
        nonlocal next_num
        old_id = m.group(1)
        fn_text = filtered_source_fns.get(old_id)
        if not fn_text:
            return ""
        if old_id not in old_to_seq:
            seq_num = next_num
            next_num += 1
            old_to_seq[old_id] = seq_num
            seq_footnotes[str(seq_num)] = {
                "num": seq_num,
                "text": fn_text,
            }
        return f"[[fn:{old_to_seq[old_id]}]]"

    final_blocks: List[str] = []
    for blk in cleaned_blocks:
        rewritten = FN_TAG_RE.sub(_renumber_match, blk).strip()
        if rewritten:
            final_blocks.append(rewritten)

    return final_blocks, seq_footnotes


def main() -> None:
    if not INPUT_JSON.exists():
        raise FileNotFoundError(f"لم يُعثر على الملف المصدر: {INPUT_JSON}")

    data = json.loads(INPUT_JSON.read_text(encoding="utf-8"))
    all_sections = data.get("sections", [])
    main_sections = [s for s in all_sections if s.get("book_part") == "main_text"]

    # تحقق من تطابق التصنيف الموضوعي مع كافة أقسام المتن الـ 72
    sec_map = {s["id"]: s for s in main_sections}
    classified_ids: List[str] = []
    theme_by_sec_id: Dict[str, dict] = {}
    for th in MUKHTASAR_THEMES:
        for sid in th["section_ids"]:
            if sid not in sec_map:
                raise ValueError(f"معرّف قسم غير موجود في main_text: {sid}")
            if sid in theme_by_sec_id:
                raise ValueError(f"تكرار القسم في التصنيف الموضوعي: {sid}")
            classified_ids.append(sid)
            theme_by_sec_id[sid] = th

    missing = set(sec_map.keys()) - set(classified_ids)
    if missing:
        raise ValueError(f"أقسام لم تُصنّف موضوعياً: {sorted(missing)}")

    # تنظيف مجلد الإخراج من أي ملفات قديمة (مثل section_073..102 الخاصة بالدراسة والفهارس)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old_file in OUT_DIR.glob("section_*.json"):
        old_file.unlink()

    # بناء ترتيب القراءة الموضوعي الافتراضي (وفق أبواب مختصر التحرير) والترتيب الرقمي الأصلي
    thematic_order_ids = list(classified_ids)
    numerical_order_ids = [s["id"] for s in main_sections]

    thematic_idx = {sid: i for i, sid in enumerate(thematic_order_ids)}
    numerical_idx = {sid: i for i, sid in enumerate(numerical_order_ids)}

    manifest_sections = []
    search_entries = []
    total_footnotes = 0
    total_paragraphs = 0

    for idx, sec in enumerate(main_sections, start=1):
        sid = sec["id"]
        clean_title = CLEAN_TITLES.get(sid, sec.get("title", "").replace("[", "").replace("]", "").strip())
        th = theme_by_sec_id[sid]
        chunk_file = f"section_{idx:03d}.json"

        blocks, seq_footnotes = merge_and_renumber_section(sec, clean_title)
        total_footnotes += len(seq_footnotes)
        total_paragraphs += len(blocks)

        t_pos = thematic_idx[sid]
        n_pos = numerical_idx[sid]

        chunk_payload = {
            "id": sid,
            "order_index": idx,
            "type": sec.get("type", "qaida"),
            "number": sec.get("number"),
            "title": clean_title,
            "theme_id": th["id"],
            "theme_order": th["order"],
            "theme_title": th["title"],
            "prev_thematic_id": thematic_order_ids[t_pos - 1] if t_pos > 0 else None,
            "next_thematic_id": thematic_order_ids[t_pos + 1] if t_pos + 1 < len(thematic_order_ids) else None,
            "prev_numerical_id": numerical_order_ids[n_pos - 1] if n_pos > 0 else None,
            "next_numerical_id": numerical_order_ids[n_pos + 1] if n_pos + 1 < len(numerical_order_ids) else None,
            "paragraphs": blocks,
            "footnotes": seq_footnotes,
            "footnote_count": len(seq_footnotes),
        }

        (OUT_DIR / chunk_file).write_text(
            json.dumps(chunk_payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

        manifest_sections.append({
            "id": sid,
            "order_index": idx,
            "type": sec.get("type", "qaida"),
            "number": sec.get("number"),
            "title": clean_title,
            "theme_id": th["id"],
            "theme_order": th["order"],
            "theme_title": th["title"],
            "footnote_count": len(seq_footnotes),
            "chunk_file": chunk_file,
        })

        matn_norm = normalize_ar(" ".join(blocks))
        fn_norm = normalize_ar(" ".join(fn["text"] for fn in seq_footnotes.values()))
        search_entries.append({
            "id": sid,
            "th": th["id"],
            "t": clean_title,
            "tn": normalize_ar(clean_title),
            "m": matn_norm,
            "f": fn_norm,
        })

    manifest = {
        "schema": "qawaid_ibn_lahham_web_chunks_v2_pure",
        "meta": {
            "title": "القواعد والفوائد الأصولية وما يتعلق بها من الأحكام الفرعية",
            "author": "أبو الحسن علاء الدين علي بن محمد بن عباس البعلي الحنبلي المعروف بابن اللحّام (ت 803هـ)",
            "total_sections": len(manifest_sections),
            "total_qaidas": sum(1 for s in manifest_sections if s["number"] and 1 <= s["number"] <= 66),
            "total_themes": len(MUKHTASAR_THEMES),
            "total_footnotes": total_footnotes,
            "total_paragraphs": total_paragraphs,
        },
        "themes": [
            {
                "id": th["id"],
                "order": th["order"],
                "title": th["title"],
                "subtitle": th["subtitle"],
                "section_ids": th["section_ids"],
                "section_count": len(th["section_ids"]),
            }
            for th in MUKHTASAR_THEMES
        ],
        "numerical_order_ids": numerical_order_ids,
        "sections": manifest_sections,
    }

    manifest_path = OUT_DIR / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    search_path = OUT_DIR / "search_index.json"
    search_path.write_text(
        json.dumps(search_entries, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    chunk_sizes = [p.stat().st_size for p in OUT_DIR.glob("section_*.json")]
    print(f"تم توليد {len(chunk_sizes)} قسماً نقياً (متن ابن اللحّام فقط) في {OUT_DIR}:")
    print(f"  - عدد الأبواب الموضوعية (على ترتيب مختصر التحرير): {len(MUKHTASAR_THEMES)}")
    print(f"  - إجمالي الحواشي التفاعلية المعاد ترقيمها: {total_footnotes}")
    print(f"  - manifest.json: {manifest_path.stat().st_size / 1024:.1f} KB")
    print(f"  - search_index.json: {search_path.stat().st_size / 1024:.1f} KB")
    print(f"  - متوسط حجم القسم: {sum(chunk_sizes)/len(chunk_sizes)/1024:.1f} KB | الأقصى: {max(chunk_sizes)/1024:.1f} KB")


if __name__ == "__main__":
    main()
