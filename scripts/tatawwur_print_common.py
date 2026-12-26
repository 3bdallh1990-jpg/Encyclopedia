#!/usr/bin/env python3
"""Shared Arabic print typography, Chicago bibliography, and PDF/DOCX helpers
for 'تطور المسائل الأصولية عند الحنابلة' (Volumes 0–6 and Volume 8 Indexes).

Print standards (strictly portrait 17 × 24 cm):
- Page: 17 cm × 24 cm portrait (no wide tables, no rotated pages)
- Margins: top 4.2 cm, bottom 3.5 cm, inner (binding) 3.0 cm, outer 4.0 cm (text width = 10.0 cm)
- Typography: Amiri 14 pt body, 12 pt citations/footnotes, 0.5 cm first-line indent, justify, RTL
- Running header: burgundy (#800020) chapter title above twin parallel lines (black top, burgundy bottom)
  with rectangular page-number box cutting both lines on outer edge (left on odd, right on even)
- Numerals: Eastern Arabic-Indic (٠١٢٣٤٥٦٧٨٩)
"""

import html as html_lib
import json
import os
import re
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(REPO_DIR, "data", "tatawwur")
PDF_DIR = os.path.join(REPO_DIR, "tatawwur_pdf")
DOCX_DIR = os.path.join(REPO_DIR, "tatawwur_docx")

BURGUNDY_HEX = "800020"
BURGUNDY_RGB = RGBColor(0x80, 0x00, 0x20)
QURAN_HEX = "14532D"
QURAN_RGB = RGBColor(0x14, 0x53, 0x2D)
DARK_RGB = RGBColor(0x1A, 0x1A, 0x1A)
MUTED_RGB = RGBColor(0x4A, 0x4A, 0x4A)

PRINTED_PLAN_PATH = os.path.join(DATA_DIR, "printed_volumes_plan.json")

AUTHOR_LINE = "إعداد: عبدالله أحمد الحريتي"
AUTHOR_NAME_PLAIN = "عبدالله أحمد الحريتي"
DATE_LINE = "١٤٤٨ هـ / ٢٠٢٦ م"
ENCYCLOPEDIA_TITLE = "موسوعة الأصول الحنبلية"
SERIES_TITLE = "تطور المسائل الأصولية عند الحنابلة"

AR_ORDINALS = {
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
    11: "الحادي عشر",
    12: "الثاني عشر",
    13: "الثالث عشر",
    14: "الرابع عشر",
    15: "الخامس عشر",
    16: "السادس عشر",
    17: "السابع عشر",
    18: "الثامن عشر",
    19: "التاسع عشر",
    20: "العشرون",
}


def ar_vol_ordinal(n: int) -> str:
    return AR_ORDINALS.get(int(n), to_ar_num(n))


def load_printed_plan(path: str = PRINTED_PLAN_PATH) -> dict | None:
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    return None

VOL_SPECS = [
    {
        "vol": 0,
        "key": "vol0_muqaddimat_lugha",
        "short_sym": "تمهيدي",
        "vol_label": "المجلد التمهيدي",
        "title": "المجلد التمهيدي: المقدمات والمباحث اللغوية",
        "subtitle": "المسائل (١–١٥) • باب المقدمات والمباحث اللغوية وحروف المعاني",
        "base_name": "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_التمهيدي_المقدمات_والمباحث_اللغوية",
    },
    {
        "vol": 1,
        "key": "vol1_ahkam",
        "short_sym": "مج١",
        "vol_label": "المجلد الأول",
        "title": "المجلد الأول: الأحكام",
        "subtitle": "المسائل (١٦–٣٥) • باب الحكم التكليفي والحكم الوضعي والحاكم والمحكوم فيه وعليه",
        "base_name": "تطور_المسائل_الأصولية_عند_الحنابلة_باب_الأحكام",
    },
    {
        "vol": 2,
        "key": "vol2_adillah",
        "short_sym": "مج٢",
        "vol_label": "المجلد الثاني",
        "title": "المجلد الثاني: الكتاب والسنة والإجماع",
        "subtitle": "المسائل (٣٦–٦٢) • أدلة الأحكام المتفق عليها: القرآن والسنة والإجماع",
        "base_name": "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الثاني_الكتاب_والسنة_والإجماع",
    },
    {
        "vol": 3,
        "key": "vol3_amr_nahy_aam",
        "short_sym": "مج٣",
        "vol_label": "المجلد الثالث",
        "title": "المجلد الثالث: الأمر والنهي والعام والتخصيص",
        "subtitle": "المسائل (٦٣–٨٩) • مباحث الأوامر والنواهي والعموم والمخصِّصات المتصلة والمنفصلة",
        "base_name": "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الثالث_الأمر_والنهي_والعام_والتخصيص",
    },
    {
        "vol": 4,
        "key": "vol4_dalalat_naskh",
        "short_sym": "مج٤",
        "vol_label": "المجلد الرابع",
        "title": "المجلد الرابع: المطلق والمجمل والمفهوم والنسخ",
        "subtitle": "المسائل (٩٠–١٠٥) • المطلق والمقيد والمجمل والمبين والظاهر والمؤول والمنطوق والمفهوم والنسخ",
        "base_name": "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الرابع_المطلق_والمجمل_والمفهوم_والنسخ",
    },
    {
        "vol": 5,
        "key": "vol5_qiyas",
        "short_sym": "مج٥",
        "vol_label": "المجلد الخامس",
        "title": "المجلد الخامس: القياس وقوادح العلة والجدل",
        "subtitle": "المسائل (١٠٦–١٢٨) • أركان القياس ومسالك العلة وقوادحها والاعتراضات والجدل الأصولي",
        "base_name": "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الخامس_القياس_وقوادح_العلة_والجدل",
    },
    {
        "vol": 6,
        "key": "vol6_istidlal_ijtihad",
        "short_sym": "مج٦",
        "vol_label": "المجلد السادس",
        "title": "المجلد السادس: الاستدلال والاجتهاد والتعارض والترجيح",
        "subtitle": "المسائل (١٢٩–١٥٠) • الأدلة المختلف فيها والاجتهاد والتقليد والفتوى والتعارض والترجيح",
        "base_name": "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_السادس_الاستدلال_والاجتهاد_والتعارض_والترجيح",
    },
]

VOL8_SPEC = {
    "vol": 8,
    "key": "vol8_indexes",
    "vol_label": "المجلد الثامن",
    "title": "المجلد الثامن: الكشافات العلمية الجامعة",
    "subtitle": "كشاف الآيات القرآنية • الأحاديث والآثار • الأعلام والفرق • الكتب • القواعد والضوابط • المسائل الأصولية • الثبت العام",
    "base_name": "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الثامن_الكشافات_العلمية_الجامعة",
}

_AR_TRANS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def to_ar_num(val) -> str:
    """Convert ASCII digits 0-9 to Eastern Arabic-Indic digits ٠-٩.
    Replaces issue-ID dots like 14.3 -> ١٤-٣ so Amiri's dot never resembles zero (٠).
    """
    s = re.sub(r"(?<=\d)\.(?=\d)", "-", str(val))
    return s.translate(_AR_TRANS)


QURAN_SPLIT_RE = re.compile(r"(﴿[^﴾]+﴾)")


def esc(val: str) -> str:
    return html_lib.escape(str(val or ""), quote=True)


def esc_with_quran(val: str) -> str:
    """Escape HTML and style ﴿...﴾ Quranic spans with dignified Quranic typography & color."""
    s = str(val or "")
    if "﴿" not in s:
        return esc(s)
    parts = QURAN_SPLIT_RE.split(s)
    out = []
    for seg in parts:
        if seg.startswith("﴿") and seg.endswith("﴾"):
            out.append(f'<span class="quran-ayah">{esc(seg)}</span>')
        else:
            out.append(esc(seg))
    return "".join(out)


def ar_sort_key(text: str) -> str:
    """Normalize Arabic string for alphabetical sorting (strip diacritics & leading ال)."""
    s = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", str(text or ""))
    s = re.sub(r"[«»\"'()\[\]{}﴿﴾.,،؛:؟!ـ\-–—]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    # Strip leading ال for sorting
    if s.startswith("ال") and len(s) > 3:
        s = s[2:]
    elif s.startswith("الإ") or s.startswith("الأ") or s.startswith("الآ"):
        s = s[2:]
    s = re.sub(r"[أإآٱ]", "ا", s)
    s = s.replace("ة", "ه").replace("ى", "ي")
    return s.strip()


def load_vol_items(vol_num: int) -> list:
    path = os.path.join(DATA_DIR, f"vol_{vol_num}.js")
    raw = open(path, encoding="utf-8").read().strip()
    prefix = f"window.TATAWWUR_REGISTER({vol_num},"
    if not raw.startswith(prefix) or not raw.endswith(");"):
        raise ValueError(f"Unexpected wrapper in {path}")
    return json.loads(raw[len(prefix):-2])


def load_all_items_continuous() -> list:
    """Load all 576 sub-issues across vol_0..vol_6 ordered strictly by (parent_id, sub_num)."""
    all_items = []
    for vn in range(7):
        all_items.extend(load_vol_items(vn))

    def _key(it):
        parts = [int(p) for p in str(it.get("sub_id", "0.0")).split(".")]
        return (int(it.get("parent_id", parts[0])), parts[1] if len(parts) > 1 else 0)

    all_items.sort(key=_key)
    return all_items


# Canonical 24 classical Hanbali sources in Chicago Style,
# sorted alphabetically by book title (ignoring leading ال).
CHICAGO_BIBLIOGRAPHY_24 = [
    (
        "أصول الفقه",
        "ابن مفلح، شمس الدين أبو عبد الله محمد بن مفلح المقدسي (ت ٧٦٣ هـ). "
        "أصول الفقه. تحقيق فهد بن محمد السدحان. ٤ مجلدات. الطبعة الأولى. "
        "الرياض: مكتبة العبيكان، ١٤٢٠ هـ / ١٩٩٩ م.",
    ),
    (
        "إعلام الموقعين عن رب العالمين",
        "ابن قيم الجوزية، شمس الدين أبو عبد الله محمد بن أبي بكر (ت ٧٥١ هـ). "
        "إعلام الموقعين عن رب العالمين. تحقيق محمد أجمل الإصلاحي ومشهور حسن آل سلمان. "
        "٦ مجلدات. الرياض: دار ابن الجوزي / عطاءات العلم، ١٤٤٠ هـ / ٢٠١٩ م.",
    ),
    (
        "البلبل في أصول الفقه (مختصر الروضة)",
        "الطوفي، نجم الدين أبو الربيع سليمان بن عبد القوي الصرصري (ت ٧١٦ هـ). "
        "البلبل في أصول الفقه (مختصر الروضة). الطبعة الثانية. "
        "الرياض: مؤسسة النور للطباعة والنشر، ١٤١٠ هـ / ١٩٨٩ م.",
    ),
    (
        "التحبير شرح التحرير في أصول الفقه",
        "المرداوي، علاء الدين أبو الحسن علي بن سليمان الحنبلي (ت ٨٨٥ هـ). "
        "التحبير شرح التحرير في أصول الفقه. تحقيق عبد الرحمن بن عبد الله الجبرين، "
        "وعوض بن محمد القرني، وأحمد بن محمد السراح. ٨ مجلدات. الطبعة الأولى. "
        "الرياض: مكتبة الرشد، ١٤٢١ هـ / ٢٠٠٠ م.",
    ),
    (
        "تحرير المنقول وتهذيب علم الأصول",
        "المرداوي، علاء الدين أبو الحسن علي بن سليمان الحنبلي (ت ٨٨٥ هـ). "
        "تحرير المنقول وتهذيب علم الأصول. تحقيق عبد الله هاشم وهشام العربي. "
        "الطبعة الأولى. القاهرة: دار البصائر / وزارة الأوقاف القطرية، ١٤٣٤ هـ / ٢٠١٣ م.",
    ),
    (
        "تقرير القواعد وتحرير الفوائد (قواعد ابن رجب)",
        "ابن رجب، الحافظ زين الدين أبو الفرج عبد الرحمن بن أحمد البغدادي (ت ٧٩٥ هـ). "
        "تقرير القواعد وتحرير الفوائد (قواعد ابن رجب). تحقيق مشهور حسن آل سلمان. "
        "٤ مجلدات. الطبعة الأولى. الرياض: دار ابن عفان / ركائز، ١٤١٩ هـ / ١٩٩٨ م.",
    ),
    (
        "التمهيد في أصول الفقه",
        "أبو الخطاب، محفوظ بن أحمد بن الحسن الكلوذاني الحنبلي (ت ٥١٠ هـ). "
        "التمهيد في أصول الفقه. تحقيق مفيد محمد أبو عمشة ومحمد بن علي بن إبراهيم. "
        "٤ مجلدات. الطبعة الأولى. مكة المكرمة: مركز البحث العلمي وإحياء التراث الإسلامي "
        "بجامعة أم القرى، دار المدني، ١٤٠٦ هـ / ١٩٨٥ م.",
    ),
    (
        "تهذيب الأجوبة",
        "ابن حامد، أبو عبد الله الحسن بن حامد بن علي الوراق الحنبلي (ت ٤٠٣ هـ). "
        "تهذيب الأجوبة. تحقيق صبحي السامرائي. الطبعة الأولى. "
        "بيروت: عالم الكتب ومكتبة النهضة العربية، ١٤٠٨ هـ / ١٩٨٨ م.",
    ),
    (
        "الجامع لعلوم الإمام أحمد — أصول الفقه",
        "ابن حنبل، الإمام أبو عبد الله أحمد بن محمد الشيباني (ت ٢٤١ هـ). "
        "الجامع لعلوم الإمام أحمد — أصول الفقه. جمع وترتيب خالد الرباط وسيد عزت عيد. "
        "الطبعة الأولى. الفيوم: دار الفلاح للبحث العلمي وتحقيق التراث، ١٤٣٠ هـ / ٢٠٠٩ م.",
    ),
    (
        "رسالة في أصول الفقه",
        "العكبري، أبو علي الحسن بن شهاب بن الحسن الحنبلي (ت ٤٢٨ هـ). "
        "رسالة العكبري في أصول الفقه. تحقيق بدر بن ناصر بن مشرع السبيعي. "
        "الطبعة الأولى. الكويت وعمان: لطائف وأروقة للدراسات والنشر، ١٤٣٥ هـ / ٢٠١٤ م.",
    ),
    (
        "روضة الناظر وجنة المناظر في أصول الفقه",
        "ابن قدامة، موفق الدين أبو محمد عبد الله بن أحمد المقدسي (ت ٦٢٠ هـ). "
        "روضة الناظر وجنة المناظر في أصول الفقه على مذهب الإمام أحمد بن حنبل. "
        "تحقيق شعبان محمد إسماعيل. مجلدان. الطبعة الثانية. "
        "بيروت: مؤسسة الريان للطباعة والنشر، ١٤٢٣ هـ / ٢٠٠٢ م.",
    ),
    (
        "شرح الكوكب المنير (المختبر المبتكر شرح المختصر)",
        "ابن النجار، تقي الدين أبو البقاء محمد بن أحمد بن عبد العزيز الفتوحي (ت ٩٧٢ هـ). "
        "شرح الكوكب المنير المسمى بمختصر التحرير أو المختبر المبتكر شرح المختصر في أصول الفقه. "
        "تحقيق محمد الزحيلي ونزيه حماد. ٤ مجلدات. الطبعة الثانية. "
        "الرياض: مكتبة العبيكان، ١٤١٨ هـ / ١٩٩٧ م.",
    ),
    (
        "شرح مختصر أصول الفقه",
        "الجراعي، تقي الدين أبو بكر بن زيد بن أبي بكر المقدسي الحنبلي (ت ٨٨٣ هـ). "
        "شرح مختصر أصول الفقه. تحقيق عبد العزيز القايدي وعبد الرحمن الحطاب ومحمد رواس. "
        "٣ مجلدات. الطبعة الأولى. الكويت: لطائف لنشر الكتب والرسائل العلمية، ١٤٣٣ هـ / ٢٠١٢ م.",
    ),
    (
        "شرح مختصر الروضة",
        "الطوفي، نجم الدين أبو الربيع سليمان بن عبد القوي الصرصري (ت ٧١٦ هـ). "
        "شرح مختصر الروضة. تحقيق عبد الله بن عبد المحسن التركي. ٣ مجلدات. "
        "الطبعة الأولى. بيروت: مؤسسة الرسالة، ١٤٠٧ هـ / ١٩٨٧ م.",
    ),
    (
        "العدة في أصول الفقه",
        "أبو يعلى، القاضي محمد بن الحسين بن محمد ابن الفراء الحنبلي (ت ٤٥٨ هـ). "
        "العدة في أصول الفقه. تحقيق أحمد بن علي سير المباركي. ٥ مجلدات. "
        "الطبعة الثانية. الرياض: تحقيق خاص، ١٤١٠ هـ / ١٩٩٠ م.",
    ),
    (
        "غاية السول إلى علم الأصول",
        "ابن المبرد، جمال الدين أبو المحاسن يوسف بن حسن بن عبد الهادي الصالحي (ت ٩٠٩ هـ). "
        "غاية السول إلى علم الأصول. تحقيق بدر بن ناصر بن مشرع السبيعي. "
        "الطبعة الأولى. الكويت: غراس للنشر والتوزيع، ١٤٣٣ هـ / ٢٠١٢ م.",
    ),
    (
        "قواعد أصول الفقه التي يعلم منها حاله (مجمع الأصول)",
        "ابن المبرد، جمال الدين أبو المحاسن يوسف بن حسن بن عبد الهادي الصالحي (ت ٩٠٩ هـ). "
        "قواعد أصول الفقه التي يعلم منها حاله (المطبوع قديماً باسم مجمع الأصول). "
        "تحقيق عبد السلام بن محمد الشويعر. الطبعة الأولى. "
        "الرياض: دار التوحيد للنشر، ١٤٣٥ هـ / ٢٠١٤ م.",
    ),
    (
        "قواعد الأصول ومعاقد الفصول",
        "البغدادي، صفي الدين عبد المؤمن بن عبد الحق القطيعي الحنبلي (ت ٧٣٩ هـ). "
        "قواعد الأصول ومعاقد الفصول. تحقيق أنس بن عادل اليتامى وعبد العزيز العيدان. "
        "الطبعة الأولى. الكويت: ركائز للنشر والتوزيع، ١٤٣٩ هـ / ٢٠١٨ م.",
    ),
    (
        "القواعد والفوائد الأصولية وما يتبعها من الأحكام الفرعية",
        "ابن اللحام، علاء الدين أبو الحسن علي بن محمد بن عباس البعلي (ت ٨٠٣ هـ). "
        "القواعد والفوائد الأصولية وما يتبعها من الأحكام الفرعية. تحقيق عبد الكريم الفضيلي. "
        "الطبعة الثانية. بيروت: المكتبة العصرية، ١٤٢٠ هـ / ١٩٩٩ م.",
    ),
    (
        "مجموع الفتاوى",
        "ابن تيمية، شيخ الإسلام تقي الدين أبو العباس أحمد بن عبد الحليم (ت ٧٢٨ هـ). "
        "مجموع الفتاوى. جمع وترتيب عبد الرحمن بن محمد بن قاسم وابنه محمد. ٣٧ مجلداً. "
        "المدينة المنورة: مجمع الملك فهد لطباعة المصحف الشريف، ١٤٢٥ هـ / ٢٠٠٤ م.",
    ),
    (
        "المختصر في أصول الفقه على مذهب الإمام أحمد بن حنبل",
        "ابن اللحام، علاء الدين أبو الحسن علي بن محمد بن عباس البعلي (ت ٨٠٣ هـ). "
        "المختصر في أصول الفقه على مذهب الإمام أحمد بن حنبل. تحقيق محمد مظهر بقا. "
        "الطبعة الأولى. مكة المكرمة: جامعة الملك عبد العزيز / دار الفكر، ١٤٠٠ هـ / ١٩٨٠ م.",
    ),
    (
        "المسائل الأصولية من كتاب الروايتين والوجهين",
        "أبو يعلى، القاضي محمد بن الحسين بن محمد ابن الفراء الحنبلي (ت ٤٥٨ هـ). "
        "المسائل الأصولية من كتاب الروايتين والوجهين. تحقيق عبد الكريم بن محمد اللاحم. "
        "الطبعة الأولى. الرياض: مكتبة المعارف، ١٤٠٥ هـ / ١٩٨٥ م.",
    ),
    (
        "المسودة في أصول الفقه",
        "آل تيمية: مجد الدين عبد السلام (ت ٦٥٢ هـ)، وشهاب الدين عبد الحليم (ت ٦٨٢ هـ)، "
        "وتقي الدين أحمد (ت ٧٢٨ هـ). المسودة في أصول الفقه. جمع وتبييض أحمد بن محمد "
        "الحراني (ت ٧٤٥ هـ). تحقيق محمد محيي الدين عبد الحميد. "
        "القاهرة: مطبعة المدني، ١٣٨٤ هـ / ١٩٦٤ م.",
    ),
    (
        "الواضح في أصول الفقه",
        "ابن عقيل، أبو الوفاء علي بن عقيل بن محمد البغدادي الظفري (ت ٥١٣ هـ). "
        "الواضح في أصول الفقه. تحقيق عبد الله بن عبد المحسن التركي. ٥ مجلدات. "
        "الطبعة الأولى. بيروت: مؤسسة الرسالة، ١٤٢٠ هـ / ١٩٩٩ م.",
    ),
]
# Guarantee strict alphabetical order by book title (ignoring leading ال)
CHICAGO_BIBLIOGRAPHY_24.sort(key=lambda pair: ar_sort_key(pair[0]))

SOURCE_KEY_TO_BIB_TITLE = {
    "usul_ibn_muflih": "أصول الفقه",
    "ilam_muwaqqiin": "إعلام الموقعين عن رب العالمين",
    "bulbul": "البلبل في أصول الفقه (مختصر الروضة)",
    "tahbir": "التحبير شرح التحرير في أصول الفقه",
    "tahrir_manqul": "تحرير المنقول وتهذيب علم الأصول",
    "qawaid_ibn_rajab": "تقرير القواعد وتحرير الفوائد (قواعد ابن رجب)",
    "tamhid": "التمهيد في أصول الفقه",
    "tahdhib_ajwibah": "تهذيب الأجوبة",
    "jami_ahmad": "الجامع لعلوم الإمام أحمد — أصول الفقه",
    "risalat_ukbari": "رسالة في أصول الفقه",
    "rawdah": "روضة الناظر وجنة المناظر في أصول الفقه",
    "sharh_kawkab": "شرح الكوكب المنير (المختبر المبتكر شرح المختصر)",
    "sharh_jarai": "شرح مختصر أصول الفقه",
    "sharh_rawdah": "شرح مختصر الروضة",
    "uddah": "العدة في أصول الفقه",
    "ghayat_sul": "غاية السول إلى علم الأصول",
    "majma_usul": "قواعد أصول الفقه التي يعلم منها حاله (مجمع الأصول)",
    "qawaid_baghdadi": "قواعد الأصول ومعاقد الفصول",
    "qawaid_lahham": "القواعد والفوائد الأصولية وما يتبعها من الأحكام الفرعية",
    "majmu_fatawa": "مجموع الفتاوى",
    "mukhtasar_lahham": "المختصر في أصول الفقه على مذهب الإمام أحمد بن حنبل",
    "riwayatayn": "المسائل الأصولية من كتاب الروايتين والوجهين",
    "musawwadah": "المسودة في أصول الفقه",
    "wadih": "الواضح في أصول الفقه",
}


def get_chicago_bib_entries(used_source_keys: set[str] | None = None) -> list[tuple[str, str]]:
    """Return Chicago-style bibliography entries sorted alphabetically by title,
    filtered to used_source_keys when provided (or all 24 when None).
    """
    if not used_source_keys:
        return list(CHICAGO_BIBLIOGRAPHY_24)
    allowed_titles = {SOURCE_KEY_TO_BIB_TITLE[k] for k in used_source_keys if k in SOURCE_KEY_TO_BIB_TITLE}
    if not allowed_titles:
        return list(CHICAGO_BIBLIOGRAPHY_24)
    return [pair for pair in CHICAGO_BIBLIOGRAPHY_24 if pair[0] in allowed_titles]


def split_author_death(author_str: str) -> tuple[str, str]:
    """Split classical author string into (display_name, death_year_line) cleanly for Col 2."""
    s = str(author_str or "").strip()
    if not s:
        return "", ""
    # Multi-author Al Taymiyyah entry
    if s.startswith("آل تيمية"):
        return "آل تيمية (المجد والشهاب وتقي الدين)", to_ar_num("(ت 652 / 682 / 728 هـ)")
    m = re.match(r"^(.*?)\s*(\(ت\s*[0-9٠-٩]+\s*هـ\))\s*$", s)
    if m:
        return m.group(1).strip(), to_ar_num(m.group(2).strip())
    return to_ar_num(s), ""


def format_citation_pill_html(citation: str) -> str:
    """Format citation into a clean capsule that keeps 'ج N' and 'ص N' bound with NBSP
    while allowing long multi-page lists to wrap cleanly inside the 18% column.
    """
    c = to_ar_num(str(citation or "").strip())
    if not c:
        return ""
    segs = [seg.strip() for seg in re.split(r"[؛;]", c) if seg.strip()]
    if not segs:
        return ""
    formatted = []
    for seg in segs:
        # Keep 'ج ١' and 'ص ٥٣' glued together via NBSP so pairs never break across lines
        s_nb = re.sub(r"(ج|ص)\s+([٠-٩])", "\\1\u00A0\\2", seg)
        formatted.append(f'<span class="wt-cit-seg">{esc(s_nb)}</span>')
    inner = "<br>".join(formatted)
    return f'<div class="wt-cit-pill">{inner}</div>'


def get_shared_css() -> str:
    """Return WeasyPrint CSS for A4 Portrait (210x297mm) with narrow balanced side margins
    (1.3cm right/left -> full 18.4cm content width), sleek running header, sub-issue card,
    4-column chronological RTL witness table, and 4-axis analysis block.
    """
    return """
@page {
  size: 210mm 297mm;
  margin-top: 1.75cm;
  margin-bottom: 1.45cm;
  margin-right: 1.3cm;
  margin-left: 1.3cm;
}
/* In RTL documents in WeasyPrint, :left = odd pages (1, 3, 5, ...), :right = even pages (2, 4, 6, ...).
   Narrow balanced 1.3cm side margins give a generous 18.4cm printable width for the 4-column table! */
@page :left {
  @top-center {
    content: element(hdr-odd);
    width: 100%;
    vertical-align: bottom;
    padding-bottom: 0.22cm;
  }
}
@page :right {
  @top-center {
    content: element(hdr-even);
    width: 100%;
    vertical-align: bottom;
    padding-bottom: 0.22cm;
  }
}
@page cover {
  margin: 1.4cm;
  @top-center { content: none; }
}
@page blank_no_hdr {
  margin-top: 1.75cm;
  margin-bottom: 1.45cm;
  @top-center { content: none; }
}

* {
  box-sizing: border-box;
}

body {
  font-family: "Amiri", serif;
  font-size: 12pt;
  line-height: 1.7;
  color: #141414;
  direction: rtl;
  text-align: justify;
  margin: 0;
  padding: 0;
  orphans: 2;
  widows: 2;
}

/* Sleek full-width running headers (18.4 cm) */
.hdr-odd { position: running(hdr-odd); }
.hdr-even { position: running(hdr-even); }

.hdr-box {
  width: 18.4cm;
  position: relative;
  direction: rtl;
  font-family: "Amiri", serif;
}
.hdr-title {
  color: #6B1426;
  font-size: 9.5pt;
  font-weight: 700;
  line-height: 1.25;
  margin-bottom: 3pt;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.hdr-odd .hdr-title { text-align: right; padding-left: 34pt; }
.hdr-even .hdr-title { text-align: left; padding-right: 34pt; }
.hdr-title::after { content: string(chap); }

.hdr-lines {
  position: relative;
  height: 3.5pt;
  border-top: 0.75pt solid #C59B27;
  border-bottom: 1.1pt solid #6B1426;
}
.hdr-pg {
  position: absolute;
  top: -6pt;
  height: 15pt;
  min-width: 24pt;
  padding: 0 5pt;
  background: #ffffff;
  border: 0.85pt solid #6B1426;
  border-radius: 2.5pt;
  text-align: center;
  font-size: 9.5pt;
  font-weight: 700;
  color: #1a1a1a;
  line-height: 13.5pt;
}
.hdr-odd .hdr-pg { left: 0; }
.hdr-even .hdr-pg { right: 0; }
.hdr-pg::after { content: counter(page, arabic-indic); }

.chap-mark {
  string-set: chap attr(data-chap);
  height: 0;
  margin: 0;
  padding: 0;
}

/* Internal Title / Cover Page (A4 proportions) */
.cover-page {
  page: cover;
  page-break-after: always;
  width: 100%;
  height: 26.8cm;
  border: 2.2pt solid #6B1426;
  padding: 5pt;
  display: flex;
  flex-direction: column;
}
.cover-inner {
  flex: 1;
  border: 0.9pt solid #C59B27;
  padding: 1.8cm 1.4cm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  text-align: center;
}
.cover-top-badge {
  font-size: 15pt;
  font-weight: 700;
  color: #6B1426;
  letter-spacing: 0.4pt;
  padding-bottom: 8pt;
  border-bottom: 1.4pt solid #C59B27;
  display: inline-block;
  margin: 0 auto 0.6cm auto;
}
.cover-series {
  font-size: 24pt;
  font-weight: 700;
  color: #141414;
  line-height: 1.5;
  margin: 0.5cm 0 0.6cm 0;
}
.cover-divider-wrap {
  padding: 0 3.2cm;
  margin: 0.4cm 0;
}
.cover-divider {
  width: 100%;
  border-top: 1pt solid #C59B27;
  border-bottom: 1.6pt solid #6B1426;
  height: 4.5pt;
}
.cover-vol-title {
  font-size: 20pt;
  font-weight: 700;
  color: #6B1426;
  line-height: 1.55;
  margin: 0.6cm 0 0.4cm 0;
}
.cover-subtitle {
  font-size: 13pt;
  color: #333333;
  line-height: 1.65;
  margin: 0.25cm 0;
}
.cover-stats {
  font-size: 12pt;
  color: #444444;
  margin-top: 0.7cm;
  padding: 8pt 14pt;
  border-top: 0.7pt solid #d8c8cc;
  border-bottom: 0.7pt solid #d8c8cc;
  background: #faf6f7;
  line-height: 1.6;
}
.cover-footer {
  margin-top: 1.2cm;
}
.cover-author {
  font-size: 15pt;
  font-weight: 700;
  color: #141414;
  margin-bottom: 6pt;
}
.cover-date {
  font-size: 13pt;
  font-weight: 700;
  color: #6B1426;
}

/* Chapter & Parent Banners (Full 100% width, burgundy & gold identity) */
.chapter-banner {
  page-break-before: always;
  width: 100%;
  text-align: right;
  margin: 0 0 0.45cm 0;
  padding: 10pt 14pt;
  border-radius: 6pt;
  border-right: 5pt solid #D4AF37;
  background: linear-gradient(135deg, #5E1120 0%, #3E0913 100%);
  string-set: chap attr(data-chap);
}
.chapter-banner h1 {
  font-size: 15.5pt;
  font-weight: 700;
  color: #FFFFFF;
  margin: 0;
  line-height: 1.45;
  text-align: right;
}
.chapter-banner .chapter-sub {
  font-size: 10.5pt;
  color: #F2D88B;
  margin-top: 3pt;
  text-align: right;
}

.parent-heading {
  width: 100%;
  margin: 0.45cm 0 0.28cm 0;
  padding: 6pt 12pt;
  border: 0.75pt solid #DFC4CA;
  border-right: 4pt solid #6B1426;
  border-radius: 5pt;
  background: #FBF4F5;
  page-break-after: avoid;
}
.parent-heading h2 {
  font-size: 13pt;
  font-weight: 700;
  color: #5E1120;
  margin: 0;
  line-height: 1.48;
  text-align: right;
}

/* ================= Sub-Issue Top Card (Unified Rounded Frame, 100% Width) ================= */
.sub-section {
  width: 100%;
  margin-top: 0.25cm;
  margin-bottom: 0.5cm;
}
.sub-card {
  width: 100%;
  border: 0.9pt solid #C8ABB2;
  border-radius: 6pt;
  overflow: hidden;
  margin: 0 0 0.28cm 0;
  background: #FFFFFF;
}
.sub-card-hdr {
  background: linear-gradient(135deg, #5A101E 0%, #3F0A14 100%);
  color: #FFFFFF;
  padding: 7.5pt 12pt 8pt 12pt;
  page-break-after: avoid;
}
.sub-card-meta {
  display: flex;
  align-items: center;
  gap: 8pt;
  margin-bottom: 4pt;
}
.sub-card-badge {
  display: inline-block;
  background: #DFB13E;
  color: #24050B;
  font-size: 9.5pt;
  font-weight: 700;
  padding: 1.5pt 8pt;
  border-radius: 3.5pt;
  line-height: 1.35;
}
.sub-card-cat {
  font-size: 9.5pt;
  font-weight: 700;
  color: #F3DA92;
}
.sub-card-title {
  font-size: 13pt;
  font-weight: 700;
  color: #FFFFFF;
  margin: 0;
  line-height: 1.5;
  text-align: right;
}
.sub-card-loc {
  background: #F8F2F3;
  border-bottom: 0.6pt solid #E4D2D6;
  padding: 4.5pt 12pt;
  font-size: 10pt;
  color: #3D2E32;
  line-height: 1.5;
  text-align: right;
}
.sub-card-loc strong {
  color: #6B1426;
}
.sub-card-matn {
  background: #FDFAF0;
  border-bottom: 0.6pt solid #E8DEC2;
  padding: 7pt 14pt 8pt 14pt;
}
.sub-card-matn-lbl {
  font-size: 9.8pt;
  font-weight: 700;
  color: #8C5E14;
  margin: 0 0 3pt 0;
  text-align: right;
}
.sub-card-matn-txt {
  font-size: 13.5pt;
  font-weight: 700;
  color: #141414;
  margin: 0;
  line-height: 1.75;
  text-align: center;
}
.sub-card-niza {
  background: #FFFFFF;
  padding: 7pt 12pt;
  font-size: 11pt;
  line-height: 1.68;
  color: #1A1A1A;
  text-align: justify;
}
.sub-card-niza p {
  margin: 0 0 4pt 0;
  text-indent: 0;
}
.sub-card-niza p:last-child {
  margin-bottom: 0;
}
.sub-card-niza strong {
  color: #6B1426;
}

/* ================= 4-Column Chronological RTL Witness Table (100% Width) ================= */
.witness-table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
  direction: rtl;
  margin: 0 0 0.3cm 0;
  border: 0.8pt solid #BFA4AA;
}
.witness-table thead {
  display: table-header-group;
}
.witness-table thead th {
  background: #4E0E1B;
  color: #FFFFFF;
  font-size: 10pt;
  font-weight: 700;
  padding: 5.5pt 6pt;
  border: 0.5pt solid #7A2B3C;
  text-align: center;
  vertical-align: middle;
  line-height: 1.4;
}
.witness-table thead th.th-text {
  text-align: right;
  padding-right: 9pt;
}
.witness-table tbody tr {
  page-break-inside: auto;
  break-inside: auto;
}
.witness-table tbody tr.wt-row-short {
  page-break-inside: avoid;
  break-inside: avoid;
}
.witness-table tbody tr:nth-child(even) td {
  background: #FAF7F8;
}
.witness-table tbody td {
  border: 0.5pt solid #D4C5C8;
  padding: 6pt 7pt;
  vertical-align: top;
}
.witness-table td.wt-num {
  text-align: center;
  font-size: 10.5pt;
  font-weight: 700;
  color: #6B1426;
  padding-left: 3pt;
  padding-right: 3pt;
}
.witness-table td.wt-author {
  text-align: center;
  font-size: 10pt;
  line-height: 1.48;
}
.wt-author-name {
  display: block;
  font-weight: 700;
  color: #141414;
}
.wt-author-death {
  display: block;
  font-size: 9pt;
  font-weight: 700;
  color: #8C5E14;
  margin-top: 2pt;
  white-space: nowrap;
}
.witness-table td.wt-source {
  text-align: center;
  font-size: 9.8pt;
  line-height: 1.46;
}
.wt-book-name {
  display: block;
  font-weight: 700;
  color: #6B1426;
  margin-bottom: 3.5pt;
}
.wt-cit-pill {
  display: inline-block;
  max-width: 100%;
  background: #FBF4E4;
  border: 0.6pt solid #D9BE7B;
  border-radius: 3.5pt;
  padding: 1.5pt 4pt;
  font-size: 8.4pt;
  font-weight: 700;
  color: #5E1120;
  line-height: 1.42;
  text-align: center;
  word-wrap: break-word;
}
.wt-cit-seg {
  display: inline;
  white-space: normal;
}
.witness-table td.wt-text {
  text-align: justify;
  font-size: 11pt;
  line-height: 1.72;
  color: #141414;
  padding: 6pt 9pt;
}
.witness-table td.wt-text p {
  margin: 0 0 4pt 0;
  text-indent: 0;
}
.witness-table td.wt-text p:last-child {
  margin-bottom: 0;
}

/* ================= 4-Axis Evolution Analysis Card (100% Width) ================= */
.analysis-card {
  width: 100%;
  border: 0.85pt solid #D4C5C8;
  border-radius: 6pt;
  padding: 9pt 12pt;
  margin: 0.15cm 0 0.4cm 0;
  background: #FFFFFF;
}
.analysis-hdr {
  font-size: 11.5pt;
  font-weight: 700;
  color: #5E1120;
  padding-bottom: 4pt;
  margin: 0 0 7pt 0;
  border-bottom: 1pt solid #E5D4D8;
  text-align: right;
  page-break-after: avoid;
}
.axis-block {
  margin: 0 0 7pt 0;
  padding-right: 8pt;
  border-right: 2.5pt solid #6B1426;
}
.axis-block:last-child {
  margin-bottom: 0;
}
.axis-block.axis-stability {
  margin: 7pt 0 0 0;
  padding: 7pt 10pt;
  background: #FDFAF0;
  border: 0.65pt solid #E6D39A;
  border-right: 3.2pt solid #C59B27;
  border-radius: 4pt;
}
.axis-title {
  font-size: 11pt;
  font-weight: 700;
  color: #6B1426;
  margin: 0 0 3pt 0;
  text-indent: 0;
  text-align: right;
  page-break-after: avoid;
}
.axis-block.axis-stability .axis-title {
  color: #8C5E14;
}
.axis-body p {
  font-size: 10.8pt;
  line-height: 1.7;
  margin: 0 0 3.5pt 0;
  text-align: justify;
  text-indent: 0;
}
.axis-body p:last-child {
  margin-bottom: 0;
}

/* Dignified Quranic verse styling (full Mushaf vocalization stands out clearly) */
.quran-ayah {
  font-family: "Amiri Quran", "Amiri", serif;
  color: #14532D;
  font-weight: 400;
}

/* Formatted Justified Volume Introduction & Author Signature */
.intro-section {
  width: 100%;
  string-set: chap attr(data-chap);
  padding: 0.25cm 0.1cm 0.2cm 0.1cm;
}
.intro-title {
  font-size: 17pt;
  font-weight: 700;
  color: #6B1426;
  text-align: center;
  margin: 0 0 0.25cm 0;
  padding-bottom: 6pt;
  border-bottom: 1.4pt solid #C59B27;
  line-height: 1.45;
  page-break-after: avoid;
}
.intro-basmala {
  font-family: "Amiri Quran", "Amiri", serif;
  font-size: 15pt;
  color: #14532D;
  text-align: center;
  margin: 0.35cm 0 0.45cm 0;
  line-height: 1.8;
  page-break-after: avoid;
}
.intro-subhead {
  font-size: 13.5pt;
  font-weight: 700;
  color: #6B1426;
  text-align: right;
  margin: 0.45cm 0 0.2cm 0;
  padding: 2pt 8pt 2pt 0;
  border-right: 3pt solid #C59B27;
  line-height: 1.5;
  page-break-after: avoid;
}
p.intro-p {
  direction: rtl;
  font-size: 12.2pt;
  text-align: justify;
  text-align-last: right;
  text-indent: 0.6cm;
  line-height: 1.85;
  margin: 0 0 10pt 0;
  color: #141414;
}
.intro-tail {
  page-break-inside: avoid;
  break-inside: avoid;
}
.intro-signature-wrap {
  margin-top: 0.65cm;
  display: flex;
  justify-content: flex-end;
  direction: rtl;
  page-break-inside: avoid;
  break-inside: avoid;
}
.intro-signature {
  display: inline-block;
  text-align: center;
  min-width: 5.8cm;
  padding-top: 6pt;
  border-top: 0.85pt solid #C59B27;
}
.intro-sig-role {
  font-size: 12.2pt;
  font-weight: 700;
  color: #6B1426;
  line-height: 1.6;
  margin: 0;
  text-align: center;
}
.intro-sig-name {
  font-size: 13.5pt;
  font-weight: 700;
  color: #141414;
  line-height: 1.65;
  margin: 2pt 0 0 0;
  text-align: center;
}

/* Preface body paragraphs */
p.body-p {
  font-size: 12pt;
  line-height: 1.72;
  text-indent: 0.5cm;
  margin: 0 0 5pt 0;
  text-align: justify;
  text-align-last: right;
}

/* Bibliography */
.bib-item {
  font-size: 11.2pt;
  line-height: 1.65;
  margin: 0 0 5.5pt 0;
  padding-right: 0.6cm;
  text-indent: -0.6cm;
  text-align: justify;
}
.bib-title {
  font-weight: 700;
  color: #6B1426;
}

/* Table of Contents (exact 2-pass WeasyPrint target-counter) */
.toc-list {
  width: 100%;
  margin-top: 0.25cm;
}
.toc-entry {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 6pt;
  font-size: 11pt;
  line-height: 1.55;
  margin: 0 0 2.5pt 0;
  text-decoration: none;
  color: #141414;
}
.toc-entry.toc-lvl1 {
  font-size: 12pt;
  font-weight: 700;
  color: #5E1120;
  margin-top: 7pt;
  padding: 2pt 6pt;
  background: #FBF4F5;
  border-right: 3pt solid #6B1426;
  border-bottom: 0.6pt solid #DEC4CA;
}
.toc-entry.toc-lvl2 {
  font-weight: 700;
  color: #3A0A14;
  padding-right: 0.35cm;
  margin-top: 3pt;
}
.toc-entry.toc-lvl3 {
  font-size: 10.5pt;
  color: #2b2b2b;
  padding-right: 0.75cm;
  border-bottom: 0.4pt dotted #E2D6D9;
  padding-bottom: 1.5pt;
}
.toc-entry .toc-txt {
  flex: 1;
  text-align: right;
}
.toc-entry .toc-pg {
  flex: none;
  font-weight: 700;
  color: #6B1426;
  white-space: nowrap;
  text-decoration: none;
}
.toc-entry .toc-pg::after {
  content: "ص " target-counter(attr(href), page, arabic-indic);
}

/* Volume Index Styles (Full 18.4cm width, clean hanging indent) */
.idx-section-intro {
  font-size: 11.5pt;
  color: #333333;
  line-height: 1.65;
  margin: 0 0 0.35cm 0;
  text-indent: 0.5cm;
  text-align: justify;
}
.idx-subchap {
  font-size: 12.8pt;
  font-weight: 700;
  color: #5E1120;
  margin: 0.4cm 0 0.22cm 0;
  padding: 4.5pt 9pt;
  border-right: 3pt solid #6B1426;
  background: #FBF4F5;
  border-radius: 3pt;
  text-align: right;
  page-break-after: avoid;
}
.idx-letter-hdr {
  font-size: 12pt;
  font-weight: 700;
  color: #5E1120;
  text-align: center;
  margin: 0.32cm 0 0.16cm 0;
  padding: 2pt 0;
  border-top: 0.7pt solid #C59B27;
  border-bottom: 0.7pt solid #6B1426;
  background: #FCF9FA;
  page-break-after: avoid;
}
.idx-entry {
  font-size: 11pt;
  line-height: 1.6;
  margin: 0 0 3.5pt 0;
  padding-right: 0.55cm;
  text-indent: -0.55cm;
  text-align: justify;
}
.idx-head {
  font-weight: 700;
  color: #6B1426;
}
.idx-meta {
  color: #555555;
  font-size: 10.5pt;
}
.idx-refs {
  color: #1a1a1a;
  font-size: 10.5pt;
}
.idx-ref-unit {
  white-space: nowrap;
}
.idx-quran-ayah {
  font-family: "Amiri Quran", "Amiri", serif;
  font-size: 11.5pt;
  color: #14532D;
}
.idx-surah-hdr {
  font-size: 12pt;
  font-weight: 700;
  color: #5E1120;
  margin: 0.3cm 0 0.14cm 0;
  padding-bottom: 2pt;
  border-bottom: 0.7pt solid #D4B4BC;
  text-align: right;
  page-break-after: avoid;
}
.outline-chap {
  font-size: 12pt;
  font-weight: 700;
  color: #5E1120;
  margin: 0.3cm 0 0.12cm 0;
  text-align: right;
  page-break-after: avoid;
}
.outline-parent {
  font-size: 11.2pt;
  font-weight: 700;
  color: #141414;
  margin: 0.16cm 0 0.06cm 0;
  padding-right: 0.35cm;
  text-align: right;
  page-break-after: avoid;
}
.outline-sub {
  font-size: 10.6pt;
  line-height: 1.52;
  margin: 0 0 2pt 0;
  padding-right: 0.75cm;
  text-indent: -0.35cm;
  text-align: justify;
}
"""


def build_running_headers_html() -> str:
    return (
        '<div class="hdr-odd"><div class="hdr-box">'
        '<div class="hdr-title"></div>'
        '<div class="hdr-lines"><span class="hdr-pg"></span></div>'
        '</div></div>'
        '<div class="hdr-even"><div class="hdr-box">'
        '<div class="hdr-title"></div>'
        '<div class="hdr-lines"><span class="hdr-pg"></span></div>'
        '</div></div>'
    )


def build_cover_html(vol_title: str, subtitle: str, stats_line: str) -> str:
    return f"""
<div class="cover-page">
  <div class="cover-inner">
    <div>
      <div class="cover-top-badge">{esc(ENCYCLOPEDIA_TITLE)}</div>
      <div class="cover-series">{esc(SERIES_TITLE)}</div>
      <div class="cover-divider-wrap"><div class="cover-divider"></div></div>
    </div>
    <div>
      <div class="cover-vol-title">{esc(vol_title)}</div>
      <div class="cover-subtitle">{esc(subtitle)}</div>
      <div class="cover-stats">{esc(stats_line)}</div>
    </div>
    <div class="cover-footer">
      <div class="cover-divider-wrap"><div class="cover-divider"></div></div>
      <div class="cover-author">{esc(AUTHOR_LINE)}</div>
      <div class="cover-date">{esc(DATE_LINE)}</div>
    </div>
  </div>
</div>
"""


def build_volume_intro_html(
    section_id: str,
    heading_title: str,
    chap_hdr: str,
    paragraphs: list[str],
) -> str:
    """Build formatted justified volume introduction with centered burgundy heading,
    standalone Quranic Basmala, 4-5 justified RTL paragraphs, and left-aligned signature
    ('إعداد' / 'عبدالله أحمد الحريتي') bound to the closing paragraph.
    """
    lead_ps = paragraphs[:-1] if len(paragraphs) > 1 else []
    last_p = paragraphs[-1] if paragraphs else ""
    lead_html = "\n".join(f'  <p class="intro-p">{esc_with_quran(p)}</p>' for p in lead_ps)
    return f"""
<section id="{esc(section_id)}" class="intro-section" data-chap="{esc(chap_hdr)}">
  <h1 class="intro-title">{esc(heading_title)}</h1>
  <div class="intro-basmala">بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ</div>
{lead_html}
  <div class="intro-tail">
    <p class="intro-p">{esc_with_quran(last_p)}</p>
    <div class="intro-signature-wrap">
      <div class="intro-signature">
        <p class="intro-sig-role">إعداد</p>
        <p class="intro-sig-name">{esc(AUTHOR_NAME_PLAIN)}</p>
      </div>
    </div>
  </div>
</section>
"""


def build_project_intro_html(section_id: str, intro_data: dict) -> str:
    """Build Volume 1 structured 'مقدمة المشروع ومنهج العمل' (4-5 pages) with centered burgundy title,
    standalone Basmala, opening paragraphs, 5 serene subheadings with justified RTL paragraphs,
    and bottom-left closing signature ('إعداد' / 'عبدالله أحمد الحريتي') bound to the closing paragraph.
    """
    title = intro_data["title"]
    chap_hdr = intro_data.get("chap_hdr", title)
    basmala = intro_data.get("basmala", "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ")
    opening = intro_data.get("opening_paragraphs", [])
    sections = intro_data.get("sections", [])

    body_parts = []
    for p in opening:
        body_parts.append(f'  <p class="intro-p">{esc_with_quran(p)}</p>')

    for si, sec in enumerate(sections):
        is_last_sec = si == len(sections) - 1
        body_parts.append(f'  <h2 class="intro-subhead">{esc(sec["heading"])}</h2>')
        ps = sec.get("paragraphs", [])
        if not is_last_sec:
            for p in ps:
                body_parts.append(f'  <p class="intro-p">{esc_with_quran(p)}</p>')
        else:
            for p in ps[:-1]:
                body_parts.append(f'  <p class="intro-p">{esc_with_quran(p)}</p>')
            last_p = ps[-1] if ps else ""
            body_parts.append(
                '  <div class="intro-tail">\n'
                f'    <p class="intro-p">{esc_with_quran(last_p)}</p>\n'
                '    <div class="intro-signature-wrap">\n'
                '      <div class="intro-signature">\n'
                '        <p class="intro-sig-role">إعداد</p>\n'
                f'        <p class="intro-sig-name">{esc(AUTHOR_NAME_PLAIN)}</p>\n'
                '      </div>\n'
                '    </div>\n'
                '  </div>'
            )

    return (
        f'<section id="{esc(section_id)}" class="intro-section" data-chap="{esc(chap_hdr)}">\n'
        f'  <h1 class="intro-title">{esc(title)}</h1>\n'
        f'  <div class="intro-basmala">{esc(basmala)}</div>\n'
        + "\n".join(body_parts)
        + "\n</section>\n"
    )


def build_chicago_bib_html(section_id: str = "sec-bib", used_source_keys: set[str] | None = None) -> str:
    entries = get_chicago_bib_entries(used_source_keys)
    sub_lbl = (
        f"مصادر هذا المجلد التراثية ({to_ar_num(len(entries))} مصدراً حنبلياً) مرتبة هجائياً بحسب عنوان الكتاب (على نمط شيكاغو)"
        if used_source_keys
        else "أربعة وعشرون مصدراً حنبلياً تراثياً مرتبة هجائياً بحسب عنوان الكتاب (على نمط شيكاغو)"
    )
    parts = [
        f'<div id="{section_id}" class="chapter-banner" data-chap="ثبت المصادر والمراجع">'
        '<h1>ثبت المصادر والمراجع المعتمدة</h1>'
        f'<div class="chapter-sub">{esc(sub_lbl)}</div>'
        '</div>'
    ]
    for i, (title, entry) in enumerate(entries, 1):
        highlighted = esc(entry)
        t_esc = esc(title.split(" (")[0])
        if t_esc in highlighted:
            highlighted = highlighted.replace(t_esc, f'<span class="bib-title">{t_esc}</span>', 1)
        parts.append(f'<p class="bib-item"><strong>{to_ar_num(i)}-</strong> {highlighted}</p>')
    return "\n".join(parts)


# ===================== Word (DOCX) Builder =====================

def _set_run_amiri(run, size_pt: float, bold: bool = False, color: RGBColor = DARK_RGB, font_name: str = "Amiri"):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    rFonts.set(qn("w:cs"), font_name)
    rFonts.set(qn("w:eastAsia"), font_name)
    # Set complex script font size & bold so RTL Arabic renders at exact size in Word
    szCs = rPr.find(qn("w:szCs"))
    if szCs is None:
        szCs = OxmlElement("w:szCs")
        rPr.append(szCs)
    szCs.set(qn("w:val"), str(int(size_pt * 2)))
    if bold:
        bCs = rPr.find(qn("w:bCs"))
        if bCs is None:
            bCs = OxmlElement("w:bCs")
            rPr.append(bCs)
    rtl = rPr.find(qn("w:rtl"))
    if rtl is None:
        rtl = OxmlElement("w:rtl")
        rPr.append(rtl)


def _set_para_rtl(p):
    pPr = p._p.get_or_add_pPr()
    bidi = pPr.find(qn("w:bidi"))
    if bidi is None:
        bidi = OxmlElement("w:bidi")
        pPr.append(bidi)


def _set_para_justify_rtl(p):
    """Set RTL bidi and explicit OOXML justified alignment (<w:jc w:val='both'/>)."""
    _set_para_rtl(p)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pPr = p._p.get_or_add_pPr()
    jc = pPr.find(qn("w:jc"))
    if jc is None:
        jc = OxmlElement("w:jc")
        pPr.append(jc)
    jc.set(qn("w:val"), "both")


def _add_runs_with_quran(p, text: str, size_pt: float, bold: bool = False, color: RGBColor = DARK_RGB):
    """Add text runs to paragraph p, rendering ﴿...﴾ spans in dignified Quranic emerald & Amiri Quran."""
    s = str(text or "")
    if "﴿" not in s:
        r = p.add_run(s)
        _set_run_amiri(r, size_pt, bold=bold, color=color)
        return
    for seg in QURAN_SPLIT_RE.split(s):
        if not seg:
            continue
        r = p.add_run(seg)
        if seg.startswith("﴿") and seg.endswith("﴾"):
            _set_run_amiri(r, size_pt, bold=False, color=QURAN_RGB, font_name="Amiri Quran")
        else:
            _set_run_amiri(r, size_pt, bold=bold, color=color)


def _add_page_field_run(p, size_pt: float = 10.5):
    fldSimple = OxmlElement("w:fldSimple")
    fldSimple.set(qn("w:instr"), r"PAGE \* Arabic \* MERGEFORMAT")
    r = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rFonts = OxmlElement("w:rFonts")
    for attr in ("ascii", "hAnsi", "cs"):
        rFonts.set(qn(f"w:{attr}"), "Amiri")
    rPr.append(rFonts)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(size_pt * 2)))
    szCs = OxmlElement("w:szCs")
    szCs.set(qn("w:val"), str(int(size_pt * 2)))
    rPr.append(sz)
    rPr.append(szCs)
    b = OxmlElement("w:b")
    bCs = OxmlElement("w:bCs")
    rPr.append(b)
    rPr.append(bCs)
    r.append(rPr)
    t = OxmlElement("w:t")
    t.text = "١"
    r.append(t)
    fldSimple.append(r)
    p._p.append(fldSimple)


WHITE_RGB = RGBColor(0xFF, 0xFF, 0xFF)
GOLD_TEXT_RGB = RGBColor(0x8C, 0x5E, 0x14)
GOLD_LIGHT_RGB = RGBColor(0xF3, 0xDA, 0x92)
DARK_BURGUNDY_HEX = "4E0E1B"


def _set_cell_shading(cell, hex_color: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)


def _set_cell_margins(cell, top_dxa: int = 85, bottom_dxa: int = 85, right_dxa: int = 120, left_dxa: int = 120):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top_dxa}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom_dxa}" w:type="dxa"/>'
        f'<w:right w:w="{right_dxa}" w:type="dxa"/>'
        f'<w:left w:w="{left_dxa}" w:type="dxa"/>'
        '</w:tcMar>'
    )
    tcPr.append(tcMar)


def _set_cell_width_dxa(cell, twips: int):
    tcPr = cell._tc.get_or_add_tcPr()
    tcW = tcPr.find(qn("w:tcW"))
    if tcW is None:
        tcW = OxmlElement("w:tcW")
        tcPr.append(tcW)
    tcW.set(qn("w:w"), str(twips))
    tcW.set(qn("w:type"), "dxa")


def _configure_rtl_fixed_table(tbl, col_widths_cm: list[float], border_color: str = "C8ABB2"):
    """Configure an OOXML table as full-width RTL fixed-layout with clean thin borders."""
    tblPr = tbl._tbl.tblPr
    tblPr.append(OxmlElement("w:bidiVisual"))
    total_twips = int(round(sum(col_widths_cm) * 566.929))
    tblW = tblPr.find(qn("w:tblW"))
    if tblW is None:
        tblW = OxmlElement("w:tblW")
        tblPr.append(tblW)
    tblW.set(qn("w:w"), str(total_twips))
    tblW.set(qn("w:type"), "dxa")

    tblLayout = OxmlElement("w:tblLayout")
    tblLayout.set(qn("w:type"), "fixed")
    tblPr.append(tblLayout)

    tblBorders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:color="{border_color}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:color="{border_color}"/>'
        f'<w:left w:val="single" w:sz="6" w:color="{border_color}"/>'
        f'<w:right w:val="single" w:sz="6" w:color="{border_color}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:color="D4C5C8"/>'
        f'<w:insideV w:val="single" w:sz="4" w:color="D4C5C8"/>'
        '</w:tblBorders>'
    )
    tblPr.append(tblBorders)

    # Set exact gridCol widths
    tblGrid = tbl._tbl.tblGrid
    if tblGrid is not None:
        for gc in list(tblGrid):
            tblGrid.remove(gc)
        for w_cm in col_widths_cm:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(int(round(w_cm * 566.929))))
            tblGrid.append(gc)


def _build_docx_running_header(header, header_title: str, is_odd: bool):
    """Build sleek full-width (18.4 cm) running header with burgundy-gold bottom rule and page box."""
    header.is_linked_to_previous = False
    p = header.paragraphs[0]
    p.text = ""
    _set_para_rtl(p)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2)
    tbl = header.add_table(rows=1, cols=2, width=Cm(18.4))
    tblPr = tbl._tbl.tblPr
    tblPr.append(OxmlElement("w:bidiVisual"))
    tblBorders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none"/><w:left w:val="none"/><w:right w:val="none"/>'
        '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'<w:bottom w:val="double" w:sz="6" w:space="0" w:color="{BURGUNDY_HEX}"/>'
        '</w:tblBorders>'
    )
    tblPr.append(tblBorders)

    # In RTL table (bidiVisual): col 0 is RIGHT, col 1 is LEFT.
    if is_odd:
        title_cell, pg_cell = tbl.cell(0, 0), tbl.cell(0, 1)
        title_cell.width, pg_cell.width = Cm(16.8), Cm(1.6)
        title_align = WD_ALIGN_PARAGRAPH.RIGHT
    else:
        pg_cell, title_cell = tbl.cell(0, 0), tbl.cell(0, 1)
        pg_cell.width, title_cell.width = Cm(1.6), Cm(16.8)
        title_align = WD_ALIGN_PARAGRAPH.LEFT

    tp = title_cell.paragraphs[0]
    _set_para_rtl(tp)
    tp.alignment = title_align
    tp.paragraph_format.space_before = Pt(0)
    tp.paragraph_format.space_after = Pt(2)
    tr = tp.add_run(header_title)
    _set_run_amiri(tr, 9.5, bold=True, color=BURGUNDY_RGB)

    tcPr = pg_cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:color="{BURGUNDY_HEX}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:color="{BURGUNDY_HEX}"/>'
        f'<w:left w:val="single" w:sz="6" w:color="{BURGUNDY_HEX}"/>'
        f'<w:right w:val="single" w:sz="6" w:color="{BURGUNDY_HEX}"/>'
        '</w:tcBorders>'
    )
    tcPr.append(tcBorders)
    pp = pg_cell.paragraphs[0]
    _set_para_rtl(pp)
    pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pp.paragraph_format.space_before = Pt(0)
    pp.paragraph_format.space_after = Pt(0)
    _add_page_field_run(pp, 9.5)


class DocxBookBuilder:
    """Standardized A4 (21.0×29.7 cm) Arabic RTL Word document builder matching the PDF specs
    (balanced 1.3cm right/left margins -> 18.4cm content width, issue cards, and 4-column witness tables).
    """

    def __init__(self, vol_title: str, subtitle: str, stats_line: str, running_title: str):
        self.doc = Document()
        self.vol_title = vol_title
        self.running_title = running_title

        settings = self.doc.settings.element
        for tag in ("w:evenAndOddHeaders",):
            if settings.find(qn(tag)) is None:
                settings.append(OxmlElement(tag))
        uf = settings.find(qn("w:updateFields"))
        if uf is None:
            uf = OxmlElement("w:updateFields")
            uf.set(qn("w:val"), "true")
            settings.append(uf)

        normal = self.doc.styles["Normal"]
        normal.font.name = "Amiri"
        normal.font.size = Pt(11.5)
        normal.font.color.rgb = DARK_RGB

        # Configure Section 0: A4 portrait with narrow balanced side margins (1.3 cm L/R -> 18.4 cm width)
        sec = self.doc.sections[0]
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(1.75)
        sec.bottom_margin = Cm(1.45)
        sec.right_margin = Cm(1.3)
        sec.left_margin = Cm(1.3)
        sec.header_distance = Cm(0.65)
        sec.footer_distance = Cm(0.6)
        sec.different_first_page_header_footer = True

        _build_docx_running_header(sec.header, running_title, is_odd=True)
        _build_docx_running_header(sec.even_page_header, running_title, is_odd=False)

        self._build_cover(vol_title, subtitle, stats_line)

    def _build_cover(self, vol_title: str, subtitle: str, stats_line: str):
        p0 = self.doc.add_paragraph()
        _set_para_rtl(p0)
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p0.paragraph_format.space_before = Pt(48)
        p0.paragraph_format.space_after = Pt(18)
        r0 = p0.add_run(ENCYCLOPEDIA_TITLE)
        _set_run_amiri(r0, 16, bold=True, color=BURGUNDY_RGB)

        p1 = self.doc.add_paragraph()
        _set_para_rtl(p1)
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p1.paragraph_format.space_after = Pt(18)
        r1 = p1.add_run(SERIES_TITLE)
        _set_run_amiri(r1, 24, bold=True, color=DARK_RGB)

        p2 = self.doc.add_paragraph()
        _set_para_rtl(p2)
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.space_before = Pt(28)
        p2.paragraph_format.space_after = Pt(14)
        r2 = p2.add_run(vol_title)
        _set_run_amiri(r2, 20, bold=True, color=BURGUNDY_RGB)

        p3 = self.doc.add_paragraph()
        _set_para_rtl(p3)
        p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p3.paragraph_format.space_after = Pt(16)
        r3 = p3.add_run(subtitle)
        _set_run_amiri(r3, 13, bold=False, color=MUTED_RGB)

        p4 = self.doc.add_paragraph()
        _set_para_rtl(p4)
        p4.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p4.paragraph_format.space_after = Pt(96)
        r4 = p4.add_run(stats_line)
        _set_run_amiri(r4, 12, bold=False, color=MUTED_RGB)

        p5 = self.doc.add_paragraph()
        _set_para_rtl(p5)
        p5.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p5.paragraph_format.space_after = Pt(6)
        r5 = p5.add_run(AUTHOR_LINE)
        _set_run_amiri(r5, 15, bold=True, color=DARK_RGB)

        p6 = self.doc.add_paragraph()
        _set_para_rtl(p6)
        p6.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r6 = p6.add_run(DATE_LINE)
        _set_run_amiri(r6, 13, bold=True, color=BURGUNDY_RGB)

        self.doc.add_page_break()

    def add_chapter_heading(self, title: str, subtitle: str = "", page_break: bool = True):
        if page_break:
            self.doc.add_page_break()
        tbl = self.doc.add_table(rows=1, cols=1)
        _configure_rtl_fixed_table(tbl, [18.4], border_color=DARK_BURGUNDY_HEX)
        cell = tbl.cell(0, 0)
        _set_cell_width_dxa(cell, int(round(18.4 * 566.929)))
        _set_cell_shading(cell, DARK_BURGUNDY_HEX)
        _set_cell_margins(cell, top_dxa=120, bottom_dxa=120, right_dxa=180, left_dxa=160)
        # Thick gold right accent border
        tcPr = cell._tc.get_or_add_tcPr()
        tcPr.append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            '<w:right w:val="single" w:sz="36" w:color="D4AF37"/>'
            '</w:tcBorders>'
        ))
        p = cell.paragraphs[0]
        p.style = self.doc.styles["Heading 1"]
        _set_para_rtl(p)
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2 if subtitle else 0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        _set_run_amiri(r, 15.5, bold=True, color=WHITE_RGB)
        if subtitle:
            ps = cell.add_paragraph()
            _set_para_rtl(ps)
            ps.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            ps.paragraph_format.space_before = Pt(0)
            ps.paragraph_format.space_after = Pt(0)
            rs = ps.add_run(subtitle)
            _set_run_amiri(rs, 10.5, bold=False, color=GOLD_LIGHT_RGB)
        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(4)

    def add_parent_heading(self, title: str):
        tbl = self.doc.add_table(rows=1, cols=1)
        _configure_rtl_fixed_table(tbl, [18.4], border_color="DFC4CA")
        cell = tbl.cell(0, 0)
        _set_cell_width_dxa(cell, int(round(18.4 * 566.929)))
        _set_cell_shading(cell, "FBF4F5")
        _set_cell_margins(cell, top_dxa=75, bottom_dxa=75, right_dxa=150, left_dxa=120)
        tcPr = cell._tc.get_or_add_tcPr()
        tcPr.append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            '<w:right w:val="single" w:sz="24" w:color="6B1426"/>'
            '</w:tcBorders>'
        ))
        p = cell.paragraphs[0]
        p.style = self.doc.styles["Heading 2"]
        _set_para_rtl(p)
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        _set_run_amiri(r, 13, bold=True, color=BURGUNDY_RGB)
        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(3)

    def add_sub_issue_card(
        self,
        sid_ar: str,
        cat: str,
        title: str,
        loc: str,
        matn_paras: list[str],
        mahall_paras: list[str],
    ):
        """Render unified full-width (18.4cm) sub-issue top card matching the PDF layout."""
        rows_count = 4 if loc else 3
        tbl = self.doc.add_table(rows=rows_count, cols=1)
        _configure_rtl_fixed_table(tbl, [18.4], border_color="C8ABB2")
        w_dxa = int(round(18.4 * 566.929))

        row_idx = 0
        # Row 0: Dark burgundy header strip with golden badge + category + white title
        c_hdr = tbl.cell(row_idx, 0)
        _set_cell_width_dxa(c_hdr, w_dxa)
        _set_cell_shading(c_hdr, DARK_BURGUNDY_HEX)
        _set_cell_margins(c_hdr, top_dxa=90, bottom_dxa=95, right_dxa=160, left_dxa=140)
        p_meta = c_hdr.paragraphs[0]
        _set_para_rtl(p_meta)
        p_meta.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p_meta.paragraph_format.space_before = Pt(0)
        p_meta.paragraph_format.space_after = Pt(3)
        p_meta.paragraph_format.keep_with_next = True
        r_badge = p_meta.add_run(f"المسألة الجزئية ({sid_ar})")
        _set_run_amiri(r_badge, 9.5, bold=True, color=GOLD_LIGHT_RGB)
        if cat:
            r_cat = p_meta.add_run(f"   •   {cat}")
            _set_run_amiri(r_cat, 9.5, bold=True, color=GOLD_LIGHT_RGB)
        p_title = c_hdr.add_paragraph(style="Heading 3")
        _set_para_rtl(p_title)
        p_title.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p_title.paragraph_format.space_before = Pt(0)
        p_title.paragraph_format.space_after = Pt(0)
        p_title.paragraph_format.keep_with_next = True
        r_title = p_title.add_run(title)
        _set_run_amiri(r_title, 13, bold=True, color=WHITE_RGB)
        row_idx += 1

        # Row 1 (optional): Location in Mukhtasar al-Tahrir
        if loc:
            c_loc = tbl.cell(row_idx, 0)
            _set_cell_width_dxa(c_loc, w_dxa)
            _set_cell_shading(c_loc, "F8F2F3")
            _set_cell_margins(c_loc, top_dxa=55, bottom_dxa=55, right_dxa=160, left_dxa=140)
            pl = c_loc.paragraphs[0]
            _set_para_rtl(pl)
            pl.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            pl.paragraph_format.space_before = Pt(0)
            pl.paragraph_format.space_after = Pt(0)
            rl1 = pl.add_run("موضع المسألة في مختصر التحرير وشرحه: ")
            _set_run_amiri(rl1, 10, bold=True, color=BURGUNDY_RGB)
            rl2 = pl.add_run(loc)
            _set_run_amiri(rl2, 10, bold=False, color=MUTED_RGB)
            row_idx += 1

        # Row 2: Matn warm cream box (#FDFAF0)
        c_matn = tbl.cell(row_idx, 0)
        _set_cell_width_dxa(c_matn, w_dxa)
        _set_cell_shading(c_matn, "FDFAF0")
        _set_cell_margins(c_matn, top_dxa=85, bottom_dxa=95, right_dxa=180, left_dxa=180)
        pm_lbl = c_matn.paragraphs[0]
        _set_para_rtl(pm_lbl)
        pm_lbl.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        pm_lbl.paragraph_format.space_before = Pt(0)
        pm_lbl.paragraph_format.space_after = Pt(3)
        rm_lbl = pm_lbl.add_run("نص عبارة ابن النجار الفتوحي (ت ٩٧٢ هـ) في «مختصر التحرير»:")
        _set_run_amiri(rm_lbl, 9.8, bold=True, color=GOLD_TEXT_RGB)
        matn_joined = " ".join(matn_paras).strip()
        if matn_joined and not (matn_joined.startswith("«") and matn_joined.endswith("»")):
            matn_joined = f"«{matn_joined}»"
        pm_txt = c_matn.add_paragraph()
        _set_para_rtl(pm_txt)
        pm_txt.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pm_txt.paragraph_format.space_before = Pt(0)
        pm_txt.paragraph_format.space_after = Pt(0)
        pm_txt.paragraph_format.line_spacing = 1.45
        _add_runs_with_quran(pm_txt, matn_joined, 13.5, bold=True, color=DARK_RGB)
        row_idx += 1

        # Row 3: Mahall al-Niza
        c_niza = tbl.cell(row_idx, 0)
        _set_cell_width_dxa(c_niza, w_dxa)
        _set_cell_shading(c_niza, "FFFFFF")
        _set_cell_margins(c_niza, top_dxa=80, bottom_dxa=85, right_dxa=160, left_dxa=140)
        for idx_p, mp in enumerate(mahall_paras or [""]):
            pn = c_niza.paragraphs[0] if idx_p == 0 else c_niza.add_paragraph()
            _set_para_justify_rtl(pn)
            pn.paragraph_format.space_before = Pt(0)
            pn.paragraph_format.space_after = Pt(3 if idx_p + 1 < len(mahall_paras) else 0)
            pn.paragraph_format.line_spacing = 1.4
            if idx_p == 0:
                rn_lbl = pn.add_run("مراد المصنف وتحرير محل النزاع: ")
                _set_run_amiri(rn_lbl, 11, bold=True, color=BURGUNDY_RGB)
            _add_runs_with_quran(pn, mp, 11, bold=False, color=DARK_RGB)

        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(3)

    def add_witness_table(self, rows_data: list[dict]):
        """Render full-width (18.4 cm) 4-column chronological RTL witness table with repeating header."""
        # Column widths: 5% (0.92cm), 17% (3.13cm), 18% (3.31cm), 60% (11.04cm) = 18.40cm
        col_widths_cm = [0.92, 3.13, 3.31, 11.04]
        col_widths_dxa = [int(round(w * 566.929)) for w in col_widths_cm]

        tbl = self.doc.add_table(rows=1 + len(rows_data), cols=4)
        _configure_rtl_fixed_table(tbl, col_widths_cm, border_color="BFA4AA")

        # Header Row (repeats automatically across pages via <w:tblHeader/>)
        hdr_row = tbl.rows[0]
        trPr = hdr_row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:tblHeader"))
        trPr.append(OxmlElement("w:cantSplit"))
        headers = [
            ("م", WD_ALIGN_PARAGRAPH.CENTER),
            ("الإمام وسنة الوفاة", WD_ALIGN_PARAGRAPH.CENTER),
            ("المصدر والتوثيق", WD_ALIGN_PARAGRAPH.CENTER),
            ("النص الحنبلي المقابل (كاملاً في محل المسألة)", WD_ALIGN_PARAGRAPH.RIGHT),
        ]
        for ci, (htxt, halign) in enumerate(headers):
            c = hdr_row.cells[ci]
            _set_cell_width_dxa(c, col_widths_dxa[ci])
            _set_cell_shading(c, DARK_BURGUNDY_HEX)
            _set_cell_margins(c, top_dxa=75, bottom_dxa=75, right_dxa=85, left_dxa=85)
            p = c.paragraphs[0]
            _set_para_rtl(p)
            p.alignment = halign
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(htxt)
            _set_run_amiri(r, 10, bold=True, color=WHITE_RGB)

        # Data Rows (allow natural page flow on long rows — NO cantSplit!)
        for ri, rdata in enumerate(rows_data, 1):
            row = tbl.rows[ri]
            bg_hex = "FAF7F8" if (ri % 2 == 0) else "FFFFFF"

            # Col 0: Number
            c0 = row.cells[0]
            _set_cell_width_dxa(c0, col_widths_dxa[0])
            _set_cell_shading(c0, bg_hex)
            _set_cell_margins(c0, top_dxa=75, bottom_dxa=75, right_dxa=40, left_dxa=40)
            p0 = c0.paragraphs[0]
            _set_para_rtl(p0)
            p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p0.paragraph_format.space_before = Pt(0)
            p0.paragraph_format.space_after = Pt(0)
            r0 = p0.add_run(rdata["idx_ar"])
            _set_run_amiri(r0, 10.5, bold=True, color=BURGUNDY_RGB)

            # Col 1: Scholar + Death Year
            c1 = row.cells[1]
            _set_cell_width_dxa(c1, col_widths_dxa[1])
            _set_cell_shading(c1, bg_hex)
            _set_cell_margins(c1, top_dxa=75, bottom_dxa=75, right_dxa=70, left_dxa=70)
            p1 = c1.paragraphs[0]
            _set_para_rtl(p1)
            p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p1.paragraph_format.space_before = Pt(0)
            p1.paragraph_format.space_after = Pt(2)
            p1.paragraph_format.line_spacing = 1.25
            r1a = p1.add_run(rdata["author_name"])
            _set_run_amiri(r1a, 10, bold=True, color=DARK_RGB)
            if rdata["author_death"]:
                p1b = c1.add_paragraph()
                _set_para_rtl(p1b)
                p1b.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p1b.paragraph_format.space_before = Pt(0)
                p1b.paragraph_format.space_after = Pt(0)
                r1b = p1b.add_run(rdata["author_death"])
                _set_run_amiri(r1b, 9, bold=True, color=GOLD_TEXT_RGB)

            # Col 2: Source Book + Citation
            c2 = row.cells[2]
            _set_cell_width_dxa(c2, col_widths_dxa[2])
            _set_cell_shading(c2, bg_hex)
            _set_cell_margins(c2, top_dxa=75, bottom_dxa=75, right_dxa=70, left_dxa=70)
            p2 = c2.paragraphs[0]
            _set_para_rtl(p2)
            p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p2.paragraph_format.space_before = Pt(0)
            p2.paragraph_format.space_after = Pt(3)
            p2.paragraph_format.line_spacing = 1.25
            r2a = p2.add_run(rdata["book"])
            _set_run_amiri(r2a, 9.8, bold=True, color=BURGUNDY_RGB)
            if rdata["citation"]:
                p2b = c2.add_paragraph()
                _set_para_rtl(p2b)
                p2b.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p2b.paragraph_format.space_before = Pt(0)
                p2b.paragraph_format.space_after = Pt(0)
                p2b._p.get_or_add_pPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="FBF4E4"/>'))
                r2b = p2b.add_run(rdata["citation"])
                _set_run_amiri(r2b, 8.8, bold=True, color=BURGUNDY_RGB)

            # Col 3: Full Verbatim Text (60% wide)
            c3 = row.cells[3]
            _set_cell_width_dxa(c3, col_widths_dxa[3])
            _set_cell_shading(c3, bg_hex)
            _set_cell_margins(c3, top_dxa=75, bottom_dxa=75, right_dxa=110, left_dxa=100)
            paras = rdata["paras"] or [""]
            for pi, ptxt in enumerate(paras):
                p3 = c3.paragraphs[0] if pi == 0 else c3.add_paragraph()
                _set_para_justify_rtl(p3)
                p3.paragraph_format.space_before = Pt(0)
                p3.paragraph_format.space_after = Pt(3.5 if pi + 1 < len(paras) else 0)
                p3.paragraph_format.line_spacing = 1.4
                _add_runs_with_quran(p3, ptxt, 11, bold=False, color=DARK_RGB)

        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(4)

    def add_analysis_card(self, axes_items: list[tuple[str, str, list[str]]]):
        """Render full-width (18.4 cm) 4-axis evolution analysis block (with Axis 4 gold-cream highlight)."""
        if not axes_items:
            return
        tbl = self.doc.add_table(rows=1 + len(axes_items), cols=1)
        _configure_rtl_fixed_table(tbl, [18.4], border_color="D4C5C8")
        w_dxa = int(round(18.4 * 566.929))

        # Top header bar of analysis block
        ch = tbl.cell(0, 0)
        _set_cell_width_dxa(ch, w_dxa)
        _set_cell_shading(ch, "F8F2F3")
        _set_cell_margins(ch, top_dxa=70, bottom_dxa=70, right_dxa=150, left_dxa=140)
        ph = ch.paragraphs[0]
        _set_para_rtl(ph)
        ph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        ph.paragraph_format.space_before = Pt(0)
        ph.paragraph_format.space_after = Pt(0)
        ph.paragraph_format.keep_with_next = True
        rh = ph.add_run("دراسة تطور المسألة الأصولية (المحاور الأربعة)")
        _set_run_amiri(rh, 11.5, bold=True, color=BURGUNDY_RGB)

        for idx_a, (ax_key, ax_label, ax_paras) in enumerate(axes_items, 1):
            is_stab = ax_key == "madhhab_stability"
            c = tbl.cell(idx_a, 0)
            _set_cell_width_dxa(c, w_dxa)
            _set_cell_shading(c, "FDFAF0" if is_stab else "FFFFFF")
            _set_cell_margins(c, top_dxa=75, bottom_dxa=80, right_dxa=150, left_dxa=140)
            tcPr = c._tc.get_or_add_tcPr()
            accent_col = "C59B27" if is_stab else "6B1426"
            tcPr.append(parse_xml(
                f'<w:tcBorders {nsdecls("w")}>'
                f'<w:right w:val="single" w:sz="20" w:color="{accent_col}"/>'
                '</w:tcBorders>'
            ))
            pt = c.paragraphs[0]
            _set_para_rtl(pt)
            pt.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            pt.paragraph_format.space_before = Pt(0)
            pt.paragraph_format.space_after = Pt(3)
            pt.paragraph_format.keep_with_next = True
            rt = pt.add_run(ax_label)
            _set_run_amiri(rt, 11, bold=True, color=GOLD_TEXT_RGB if is_stab else BURGUNDY_RGB)

            for pi, ap in enumerate(ax_paras):
                pa = c.add_paragraph()
                _set_para_justify_rtl(pa)
                pa.paragraph_format.space_before = Pt(0)
                pa.paragraph_format.space_after = Pt(3 if pi + 1 < len(ax_paras) else 0)
                pa.paragraph_format.line_spacing = 1.4
                _add_runs_with_quran(pa, ap, 10.8, bold=False, color=DARK_RGB)

        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(6)

    def add_volume_introduction(self, heading_title: str, paragraphs: list[str]):
        """Render formatted, justified Arabic RTL volume introduction with centered burgundy title,
        centered Quranic Basmala, 4-5 justified indented paragraphs, and bottom-left signature
        ('إعداد' / 'عبدالله أحمد الحريتي') bound to the last paragraph via keep_with_next.
        """
        ph = self.doc.add_paragraph(style="Heading 1")
        _set_para_rtl(ph)
        ph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ph.paragraph_format.space_before = Pt(6)
        ph.paragraph_format.space_after = Pt(8)
        ph.paragraph_format.keep_with_next = True
        pPr = ph._p.get_or_add_pPr()
        pPr.append(parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            '<w:bottom w:val="single" w:sz="10" w:space="6" w:color="C59B27"/>'
            '</w:pBdr>'
        ))
        rh = ph.add_run(heading_title)
        _set_run_amiri(rh, 17, bold=True, color=BURGUNDY_RGB)

        pb = self.doc.add_paragraph()
        _set_para_rtl(pb)
        pb.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pb.paragraph_format.space_before = Pt(8)
        pb.paragraph_format.space_after = Pt(14)
        pb.paragraph_format.keep_with_next = True
        rb = pb.add_run("بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ")
        _set_run_amiri(rb, 15, bold=False, color=QURAN_RGB, font_name="Amiri Quran")

        for idx_p, ptxt in enumerate(paragraphs):
            is_last = idx_p == len(paragraphs) - 1
            p = self.doc.add_paragraph()
            _set_para_justify_rtl(p)
            p.paragraph_format.first_line_indent = Cm(0.6)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(14 if is_last else 10)
            p.paragraph_format.line_spacing = 1.55
            if is_last:
                p.paragraph_format.keep_with_next = True
            _add_runs_with_quran(p, ptxt, 12.2, bold=False, color=DARK_RGB)

        self._add_intro_signature()

    def _add_intro_signature(self):
        # Left-aligned 2-line signature table (keeps lines centered inside left block & never splits)
        sig_tbl = self.doc.add_table(rows=1, cols=2)
        _configure_rtl_fixed_table(sig_tbl, [12.4, 6.0], border_color="FFFFFF")
        tblPr = sig_tbl._tbl.tblPr
        old_bdr = tblPr.find(qn("w:tblBorders"))
        if old_bdr is not None:
            tblPr.remove(old_bdr)
        tblPr.append(parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="none"/><w:bottom w:val="none"/><w:left w:val="none"/>'
            '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
            '</w:tblBorders>'
        ))
        trPr = sig_tbl.rows[0]._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))

        _set_cell_width_dxa(sig_tbl.cell(0, 0), int(round(12.4 * 566.929)))
        c_sig = sig_tbl.cell(0, 1)
        _set_cell_width_dxa(c_sig, int(round(6.0 * 566.929)))
        _set_cell_margins(c_sig, top_dxa=90, bottom_dxa=40, right_dxa=60, left_dxa=60)
        c_sig._tc.get_or_add_tcPr().append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            '<w:top w:val="single" w:sz="6" w:color="C59B27"/>'
            '</w:tcBorders>'
        ))
        ps1 = c_sig.paragraphs[0]
        _set_para_rtl(ps1)
        ps1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ps1.paragraph_format.space_before = Pt(0)
        ps1.paragraph_format.space_after = Pt(2)
        ps1.paragraph_format.keep_with_next = True
        rs1 = ps1.add_run("إعداد")
        _set_run_amiri(rs1, 12.2, bold=True, color=BURGUNDY_RGB)

        ps2 = c_sig.add_paragraph()
        _set_para_rtl(ps2)
        ps2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ps2.paragraph_format.space_before = Pt(0)
        ps2.paragraph_format.space_after = Pt(0)
        rs2 = ps2.add_run(AUTHOR_NAME_PLAIN)
        _set_run_amiri(rs2, 13.5, bold=True, color=DARK_RGB)

    def add_project_introduction(self, intro_data: dict):
        """Render Volume 1 structured 'مقدمة المشروع ومنهج العمل' (4-5 pages) in DOCX."""
        ph = self.doc.add_paragraph(style="Heading 1")
        _set_para_rtl(ph)
        ph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ph.paragraph_format.space_before = Pt(6)
        ph.paragraph_format.space_after = Pt(8)
        ph.paragraph_format.keep_with_next = True
        ph._p.get_or_add_pPr().append(parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            '<w:bottom w:val="single" w:sz="10" w:space="6" w:color="C59B27"/>'
            '</w:pBdr>'
        ))
        rh = ph.add_run(intro_data["title"])
        _set_run_amiri(rh, 17, bold=True, color=BURGUNDY_RGB)

        pb = self.doc.add_paragraph()
        _set_para_rtl(pb)
        pb.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pb.paragraph_format.space_before = Pt(8)
        pb.paragraph_format.space_after = Pt(14)
        pb.paragraph_format.keep_with_next = True
        rb = pb.add_run(intro_data.get("basmala", "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ"))
        _set_run_amiri(rb, 15, bold=False, color=QURAN_RGB, font_name="Amiri Quran")

        for ptxt in intro_data.get("opening_paragraphs", []):
            p = self.doc.add_paragraph()
            _set_para_justify_rtl(p)
            p.paragraph_format.first_line_indent = Cm(0.6)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(10)
            p.paragraph_format.line_spacing = 1.55
            _add_runs_with_quran(p, ptxt, 12.2, bold=False, color=DARK_RGB)

        sections = intro_data.get("sections", [])
        for si, sec in enumerate(sections):
            is_last_sec = si == len(sections) - 1
            ps = self.doc.add_paragraph(style="Heading 2")
            _set_para_rtl(ps)
            ps.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            ps.paragraph_format.space_before = Pt(12)
            ps.paragraph_format.space_after = Pt(6)
            ps.paragraph_format.keep_with_next = True
            ps._p.get_or_add_pPr().append(parse_xml(
                f'<w:pBdr {nsdecls("w")}>'
                '<w:right w:val="single" w:sz="18" w:space="6" w:color="C59B27"/>'
                '</w:pBdr>'
            ))
            rs = ps.add_run(sec["heading"])
            _set_run_amiri(rs, 13.5, bold=True, color=BURGUNDY_RGB)

            plist = sec.get("paragraphs", [])
            for pi, ptxt in enumerate(plist):
                is_final_p = is_last_sec and (pi == len(plist) - 1)
                p = self.doc.add_paragraph()
                _set_para_justify_rtl(p)
                p.paragraph_format.first_line_indent = Cm(0.6)
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(14 if is_final_p else 10)
                p.paragraph_format.line_spacing = 1.55
                if is_final_p:
                    p.paragraph_format.keep_with_next = True
                _add_runs_with_quran(p, ptxt, 12.2, bold=False, color=DARK_RGB)

        self._add_intro_signature()

    def add_sub_heading(self, title: str, loc: str = ""):
        p = self.doc.add_paragraph(style="Heading 3")
        _set_para_rtl(p)
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        _set_run_amiri(r, 13, bold=True, color=DARK_RGB)
        if loc:
            pl = self.doc.add_paragraph()
            _set_para_rtl(pl)
            pl.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            pl.paragraph_format.space_after = Pt(4)
            pl.paragraph_format.keep_with_next = True
            rl = pl.add_run(loc)
            _set_run_amiri(rl, 11, bold=False, color=MUTED_RGB)

    def add_label(self, text: str, burgundy: bool = True):
        p = self.doc.add_paragraph()
        _set_para_rtl(p)
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        _set_run_amiri(r, 12, bold=True, color=BURGUNDY_RGB if burgundy else DARK_RGB)

    def add_body_paragraph(self, text: str, bold: bool = False, indent_cm: float = 0.5, size_pt: float = 12):
        p = self.doc.add_paragraph()
        _set_para_justify_rtl(p)
        p.paragraph_format.first_line_indent = Cm(indent_cm)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.42
        _add_runs_with_quran(p, text, size_pt, bold=bold, color=DARK_RGB)

    def add_witness_header(self, idx_ar: str, book: str, author: str, citation: str):
        p = self.doc.add_paragraph()
        _set_para_rtl(p)
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        r1 = p.add_run(f"[{idx_ar}] {book}")
        _set_run_amiri(r1, 11.5, bold=True, color=BURGUNDY_RGB)
        r2 = p.add_run(f" — {author}")
        _set_run_amiri(r2, 11.5, bold=False, color=DARK_RGB)
        if citation:
            r3 = p.add_run(f" ({citation})")
            _set_run_amiri(r3, 11.5, bold=False, color=MUTED_RGB)

    def add_hanging_entry(self, head: str, meta: str, refs: str, head_quran: bool = False):
        p = self.doc.add_paragraph()
        _set_para_justify_rtl(p)
        p.paragraph_format.left_indent = Cm(0)
        p.paragraph_format.right_indent = Cm(0.55)
        p.paragraph_format.first_line_indent = Cm(-0.55)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.35
        if head_quran:
            _add_runs_with_quran(p, head, 11.2, bold=False, color=BURGUNDY_RGB)
        else:
            r1 = p.add_run(head)
            _set_run_amiri(r1, 11, bold=True, color=BURGUNDY_RGB)
        if meta:
            r2 = p.add_run(f" {meta}")
            _set_run_amiri(r2, 11, bold=False, color=MUTED_RGB)
        if refs:
            r3 = p.add_run(f": {refs}")
            _set_run_amiri(r3, 11, bold=False, color=DARK_RGB)

    def add_chicago_bibliography(self, used_source_keys: set[str] | None = None):
        entries = get_chicago_bib_entries(used_source_keys)
        sub_lbl = (
            f"مصادر هذا المجلد التراثية ({to_ar_num(len(entries))} مصدراً حنبلياً) مرتبة هجائياً بحسب عنوان الكتاب (على نمط شيكاغو)"
            if used_source_keys
            else "أربعة وعشرون مصدراً حنبلياً تراثياً مرتبة هجائياً بحسب عنوان الكتاب (على نمط شيكاغو)"
        )
        self.add_chapter_heading(
            "ثبت المصادر والمراجع المعتمدة",
            sub_lbl,
            page_break=True,
        )
        for i, (_title, entry) in enumerate(entries, 1):
            p = self.doc.add_paragraph()
            _set_para_justify_rtl(p)
            p.paragraph_format.right_indent = Cm(0.6)
            p.paragraph_format.first_line_indent = Cm(-0.6)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.line_spacing = 1.38
            r_num = p.add_run(f"{to_ar_num(i)}- ")
            _set_run_amiri(r_num, 11.2, bold=True, color=BURGUNDY_RGB)
            r_txt = p.add_run(entry)
            _set_run_amiri(r_txt, 11.2, bold=False, color=DARK_RGB)

    def add_toc_section(self, toc_title: str = "فهرس الموضوعات", toc_rows: list = None):
        """Add native Word TOC field + printed-edition page reference listing."""
        self.add_chapter_heading(toc_title, "فهرس آلي متوافق مع ترقيم النسخة المطبوعة", page_break=True)
        p = self.doc.add_paragraph()
        _set_para_rtl(p)
        fldSimple = OxmlElement("w:fldSimple")
        fldSimple.set(qn("w:instr"), 'TOC \\o "1-3" \\h \\z \\u')
        p._p.append(fldSimple)
        if toc_rows:
            for lvl, label, pg_ar in toc_rows:
                pt = self.doc.add_paragraph()
                _set_para_rtl(pt)
                pt.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                indent = 0.0 if lvl == 1 else (0.35 if lvl == 2 else 0.7)
                pt.paragraph_format.right_indent = Cm(indent)
                pt.paragraph_format.space_after = Pt(2)
                rt = pt.add_run(f"{label} — ص {pg_ar}")
                _set_run_amiri(
                    rt,
                    12 if lvl == 1 else 11,
                    bold=(lvl <= 2),
                    color=BURGUNDY_RGB if lvl == 1 else DARK_RGB,
                )

    def save(self, path: str):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.doc.save(path)
