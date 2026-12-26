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
DARK_RGB = RGBColor(0x1A, 0x1A, 0x1A)
MUTED_RGB = RGBColor(0x4A, 0x4A, 0x4A)

AUTHOR_LINE = "إعداد: عبدالله أحمد الحريتي"
DATE_LINE = "١٤٤٨ هـ / ٢٠٢٦ م"
ENCYCLOPEDIA_TITLE = "موسوعة الأصول الحنبلية"
SERIES_TITLE = "تطور المسائل الأصولية عند الحنابلة"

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


def esc(val: str) -> str:
    return html_lib.escape(str(val or ""), quote=True)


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


def get_shared_css() -> str:
    """Return WeasyPrint CSS strictly enforcing 17x24 cm Arabic print specifications."""
    return """
@page {
  size: 17cm 24cm;
  margin-top: 4.2cm;
  margin-bottom: 3.5cm;
}
/* In RTL documents in WeasyPrint, :left = odd pages (1, 3, 5, ...), :right = even pages (2, 4, 6, ...).
   Odd pages: inner binding RIGHT = 3cm, outer LEFT = 4cm, page-number box on LEFT outer edge.
   Even pages: inner binding LEFT = 3cm, outer RIGHT = 4cm, page-number box on RIGHT outer edge. */
@page :left {
  margin-right: 3.0cm;
  margin-left: 4.0cm;
  @top-center {
    content: element(hdr-odd);
    width: 100%;
    vertical-align: bottom;
    padding-bottom: 0.55cm;
  }
}
@page :right {
  margin-right: 4.0cm;
  margin-left: 3.0cm;
  @top-center {
    content: element(hdr-even);
    width: 100%;
    vertical-align: bottom;
    padding-bottom: 0.55cm;
  }
}
@page cover {
  margin: 1.8cm;
  @top-center { content: none; }
}
@page blank_no_hdr {
  margin-top: 4.2cm;
  margin-bottom: 3.5cm;
  @top-center { content: none; }
}

* {
  box-sizing: border-box;
}

body {
  font-family: "Amiri", serif;
  font-size: 14pt;
  line-height: 1.72;
  color: #141414;
  direction: rtl;
  text-align: justify;
  margin: 0;
  padding: 0;
  orphans: 2;
  widows: 2;
}

/* Running headers */
.hdr-odd { position: running(hdr-odd); }
.hdr-even { position: running(hdr-even); }

.hdr-box {
  width: 10.0cm;
  position: relative;
  direction: rtl;
  font-family: "Amiri", serif;
}
.hdr-title {
  color: #800020;
  font-size: 10.5pt;
  font-weight: 700;
  line-height: 1.25;
  margin-bottom: 4pt;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.hdr-odd .hdr-title { text-align: right; padding-left: 34pt; }
.hdr-even .hdr-title { text-align: left; padding-right: 34pt; }
.hdr-title::after { content: string(chap); }

.hdr-lines {
  position: relative;
  height: 4.5pt;
  border-top: 0.9pt solid #1a1a1a;
  border-bottom: 1.35pt solid #800020;
}
.hdr-pg {
  position: absolute;
  top: -6.5pt;
  height: 16.5pt;
  min-width: 24pt;
  padding: 0 5pt;
  background: #ffffff;
  border: 0.9pt solid #800020;
  text-align: center;
  font-size: 10.5pt;
  font-weight: 700;
  color: #1a1a1a;
  line-height: 15pt;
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

/* Cover page */
.cover-page {
  page: cover;
  page-break-after: always;
  width: 100%;
  height: 20.3cm;
  border: 2.2pt solid #800020;
  padding: 5pt;
  display: flex;
  flex-direction: column;
}
.cover-inner {
  flex: 1;
  border: 0.8pt solid #1a1a1a;
  padding: 1.4cm 1.0cm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  text-align: center;
}
.cover-top-badge {
  font-size: 14pt;
  font-weight: 700;
  color: #800020;
  letter-spacing: 0.5pt;
  padding-bottom: 8pt;
  border-bottom: 1.2pt solid #800020;
  display: inline-block;
  margin: 0 auto 0.6cm auto;
}
.cover-series {
  font-size: 19pt;
  font-weight: 700;
  color: #141414;
  line-height: 1.5;
  margin: 0.4cm 0 0.5cm 0;
}
.cover-divider-wrap {
  padding: 0 2.2cm;
  margin: 0.35cm 0;
}
.cover-divider {
  width: 100%;
  border-top: 1pt solid #1a1a1a;
  border-bottom: 1.5pt solid #800020;
  height: 4.5pt;
}
.cover-vol-title {
  font-size: 17pt;
  font-weight: 700;
  color: #800020;
  line-height: 1.55;
  margin: 0.5cm 0 0.35cm 0;
}
.cover-subtitle {
  font-size: 12pt;
  color: #333333;
  line-height: 1.65;
  margin: 0.25cm 0;
}
.cover-stats {
  font-size: 11.5pt;
  color: #444444;
  margin-top: 0.6cm;
  padding: 6pt 10pt;
  border-top: 0.6pt solid #cccccc;
  border-bottom: 0.6pt solid #cccccc;
  line-height: 1.6;
}
.cover-footer {
  margin-top: 1.0cm;
}
.cover-author {
  font-size: 14pt;
  font-weight: 700;
  color: #141414;
  margin-bottom: 6pt;
}
.cover-date {
  font-size: 12.5pt;
  font-weight: 700;
  color: #800020;
}

/* Headings & Sections */
.chapter-banner {
  page-break-before: always;
  text-align: center;
  margin: 0 0 0.7cm 0;
  padding: 0.45cm 0.3cm;
  border-top: 1.6pt solid #800020;
  border-bottom: 1.6pt solid #800020;
  background: #faf6f7;
  string-set: chap attr(data-chap);
}
.chapter-banner h1 {
  font-size: 16pt;
  font-weight: 700;
  color: #800020;
  margin: 0;
  line-height: 1.45;
  text-align: center;
}
.chapter-banner .chapter-sub {
  font-size: 11.5pt;
  color: #444444;
  margin-top: 4pt;
  text-align: center;
}

.parent-heading {
  margin: 0.65cm 0 0.35cm 0;
  padding: 5pt 8pt;
  border-right: 3pt solid #800020;
  background: #f8f5f6;
  page-break-after: avoid;
}
.parent-heading h2 {
  font-size: 14.5pt;
  font-weight: 700;
  color: #800020;
  margin: 0;
  line-height: 1.5;
  text-align: right;
}

.sub-section {
  margin-top: 0.45cm;
  margin-bottom: 0.55cm;
}
.sub-heading {
  margin: 0 0 0.2cm 0;
  padding-bottom: 3pt;
  border-bottom: 0.8pt solid #c9a7b0;
  page-break-after: avoid;
}
.sub-heading h3 {
  font-size: 14pt;
  font-weight: 700;
  color: #141414;
  margin: 0;
  line-height: 1.5;
  text-align: right;
}
.sub-loc {
  font-size: 11.5pt;
  color: #555555;
  margin: 2pt 0 0 0;
  text-align: right;
  text-indent: 0;
}

.matn-box {
  margin: 0.25cm 0 0.3cm 0;
  padding: 6pt 9pt;
  border-right: 2.2pt solid #800020;
  background: #fbf8f9;
}
.matn-label {
  font-size: 11.5pt;
  font-weight: 700;
  color: #800020;
  margin: 0 0 2pt 0;
  text-indent: 0;
  text-align: right;
}
.matn-text {
  font-size: 14pt;
  font-weight: 700;
  color: #141414;
  margin: 0;
  text-indent: 0.5cm;
  line-height: 1.72;
}

.block-label {
  font-size: 13pt;
  font-weight: 700;
  color: #800020;
  margin: 0.35cm 0 0.15cm 0;
  text-indent: 0;
  text-align: right;
  page-break-after: avoid;
}

p.body-p {
  font-size: 14pt;
  line-height: 1.72;
  text-indent: 0.5cm;
  margin: 0 0 5pt 0;
  text-align: justify;
}

/* Chronological witness entry */
.witness-item {
  margin: 0.22cm 0 0.3cm 0;
}
.witness-hdr {
  font-size: 12pt;
  line-height: 1.5;
  color: #222222;
  margin: 0 0 3pt 0;
  padding: 2pt 6pt;
  border-right: 1.8pt solid #1a1a1a;
  background: #f5f5f5;
  text-indent: 0;
  text-align: right;
  page-break-after: avoid;
}
.witness-hdr .w-book {
  color: #800020;
  font-weight: 700;
}
.witness-hdr .w-cit {
  color: #555555;
  font-size: 11.5pt;
}
.witness-text p {
  font-size: 14pt;
  line-height: 1.72;
  text-indent: 0.5cm;
  margin: 0 0 4pt 0;
  text-align: justify;
}

/* Analysis axes */
.axis-title {
  font-size: 13pt;
  font-weight: 700;
  color: #1a1a1a;
  margin: 0.25cm 0 0.12cm 0;
  text-indent: 0;
  text-align: right;
  page-break-after: avoid;
}

/* Preface & Bibliography */
.bib-item {
  font-size: 12pt;
  line-height: 1.65;
  margin: 0 0 6pt 0;
  padding-right: 0.6cm;
  text-indent: -0.6cm;
  text-align: justify;
}
.bib-title {
  font-weight: 700;
  color: #800020;
}

/* Table of Contents (exact 2-pass WeasyPrint target-counter) */
.toc-list {
  margin-top: 0.3cm;
}
.toc-entry {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 4pt;
  font-size: 12pt;
  line-height: 1.55;
  margin: 0 0 3pt 0;
  text-decoration: none;
  color: #141414;
}
.toc-entry.toc-lvl1 {
  font-size: 13pt;
  font-weight: 700;
  color: #800020;
  margin-top: 7pt;
  border-bottom: 0.5pt dotted #c8a2ac;
  padding-bottom: 1.5pt;
}
.toc-entry.toc-lvl2 {
  font-weight: 700;
  padding-right: 0.35cm;
  margin-top: 3pt;
}
.toc-entry.toc-lvl3 {
  font-size: 11.5pt;
  color: #2b2b2b;
  padding-right: 0.75cm;
}
.toc-entry .toc-txt {
  flex: 1;
  text-align: right;
}
.toc-entry .toc-pg {
  flex: none;
  font-weight: 700;
  color: #800020;
  white-space: nowrap;
  text-decoration: none;
}
.toc-entry .toc-pg::after {
  content: target-counter(attr(href), page, arabic-indic);
}

/* Volume 8 Index Styles (Hanging indent, burgundy headword, unbreakable citations) */
.idx-section-intro {
  font-size: 12.5pt;
  color: #333333;
  line-height: 1.65;
  margin: 0 0 0.4cm 0;
  text-indent: 0.5cm;
  text-align: justify;
}
.idx-subchap {
  font-size: 14pt;
  font-weight: 700;
  color: #800020;
  margin: 0.5cm 0 0.25cm 0;
  padding: 4pt 7pt;
  border-right: 2.5pt solid #800020;
  background: #faf6f7;
  text-align: right;
  page-break-after: avoid;
}
.idx-letter-hdr {
  font-size: 13.5pt;
  font-weight: 700;
  color: #800020;
  text-align: center;
  margin: 0.4cm 0 0.2cm 0;
  padding: 2pt 0;
  border-top: 0.7pt solid #800020;
  border-bottom: 0.7pt solid #800020;
  background: #fcf9fa;
  page-break-after: avoid;
}
.idx-entry {
  font-size: 12pt;
  line-height: 1.62;
  margin: 0 0 4.5pt 0;
  padding-right: 0.55cm;
  text-indent: -0.55cm;
  text-align: justify;
}
.idx-head {
  font-weight: 700;
  color: #800020;
}
.idx-meta {
  color: #444444;
  font-size: 11.5pt;
}
.idx-refs {
  color: #1a1a1a;
  font-size: 11.5pt;
}
.idx-ref-unit {
  white-space: nowrap;
}
.idx-quran-ayah {
  font-family: "Amiri Quran", "Amiri", serif;
  font-size: 12.5pt;
  color: #141414;
}
.idx-surah-hdr {
  font-size: 13pt;
  font-weight: 700;
  color: #800020;
  margin: 0.35cm 0 0.15cm 0;
  padding-bottom: 2pt;
  border-bottom: 0.7pt solid #c8a2ac;
  text-align: right;
  page-break-after: avoid;
}
.outline-chap {
  font-size: 13pt;
  font-weight: 700;
  color: #800020;
  margin: 0.35cm 0 0.15cm 0;
  text-align: right;
  page-break-after: avoid;
}
.outline-parent {
  font-size: 12pt;
  font-weight: 700;
  color: #141414;
  margin: 0.18cm 0 0.08cm 0;
  padding-right: 0.35cm;
  text-align: right;
  page-break-after: avoid;
}
.outline-sub {
  font-size: 11.5pt;
  line-height: 1.55;
  margin: 0 0 2.5pt 0;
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


def build_chicago_bib_html(section_id: str = "sec-bib") -> str:
    parts = [
        f'<div id="{section_id}" class="chapter-banner" data-chap="ثبت المصادر والمراجع">'
        '<h1>ثبت المصادر والمراجع المعتمدة</h1>'
        '<div class="chapter-sub">أربعة وعشرون مصدراً حنبلياً تراثياً مرتّبة هجائياً بحسب عنوان الكتاب (على نمط شيكاغو)</div>'
        '</div>'
    ]
    for i, (title, entry) in enumerate(CHICAGO_BIBLIOGRAPHY_24, 1):
        # Highlight title inside entry
        highlighted = esc(entry)
        t_esc = esc(title.split(" (")[0])
        if t_esc in highlighted:
            highlighted = highlighted.replace(t_esc, f'<span class="bib-title">{t_esc}</span>', 1)
        parts.append(f'<p class="bib-item"><strong>{to_ar_num(i)}-</strong> {highlighted}</p>')
    return "\n".join(parts)


# ===================== Word (DOCX) Builder =====================

def _set_run_amiri(run, size_pt: float, bold: bool = False, color: RGBColor = DARK_RGB):
    run.font.name = "Amiri"
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), "Amiri")
    rFonts.set(qn("w:hAnsi"), "Amiri")
    rFonts.set(qn("w:cs"), "Amiri")
    rFonts.set(qn("w:eastAsia"), "Amiri")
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


def _build_docx_running_header(header, header_title: str, is_odd: bool):
    """Build twin-line running header (black top, burgundy bottom) with page number on outer edge."""
    header.is_linked_to_previous = False
    p = header.paragraphs[0]
    p.text = ""
    _set_para_rtl(p)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2)
    # Create a sleek 2-column borderless table (10cm total) with twin bottom border
    tbl = header.add_table(rows=1, cols=2, width=Cm(10.0))
    tblPr = tbl._tbl.tblPr
    bidiVis = OxmlElement("w:bidiVisual")
    tblPr.append(bidiVis)
    # Remove default borders
    tblBorders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none"/><w:left w:val="none"/><w:right w:val="none"/>'
        '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'<w:bottom w:val="double" w:sz="8" w:space="0" w:color="{BURGUNDY_HEX}"/>'
        '</w:tblBorders>'
    )
    tblPr.append(tblBorders)

    # In RTL table (bidiVisual): col 0 is RIGHT, col 1 is LEFT.
    # Odd page: page box on LEFT (col 1), title on RIGHT (col 0).
    # Even page: page box on RIGHT (col 0), title on LEFT (col 1).
    if is_odd:
        title_cell, pg_cell = tbl.cell(0, 0), tbl.cell(0, 1)
        title_cell.width, pg_cell.width = Cm(8.6), Cm(1.4)
        title_align = WD_ALIGN_PARAGRAPH.RIGHT
    else:
        pg_cell, title_cell = tbl.cell(0, 0), tbl.cell(0, 1)
        pg_cell.width, title_cell.width = Cm(1.4), Cm(8.6)
        title_align = WD_ALIGN_PARAGRAPH.LEFT

    tp = title_cell.paragraphs[0]
    _set_para_rtl(tp)
    tp.alignment = title_align
    tp.paragraph_format.space_before = Pt(0)
    tp.paragraph_format.space_after = Pt(2)
    tr = tp.add_run(header_title)
    _set_run_amiri(tr, 10.5, bold=True, color=BURGUNDY_RGB)

    # Box border around page number cell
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
    _add_page_field_run(pp, 10.5)


class DocxBookBuilder:
    """Standardized 17×24 cm Arabic RTL Word document builder matching the PDF specs."""

    def __init__(self, vol_title: str, subtitle: str, stats_line: str, running_title: str):
        self.doc = Document()
        self.vol_title = vol_title
        self.running_title = running_title

        # Document-level settings: mirrorMargins, evenAndOddHeaders, updateFields
        settings = self.doc.settings.element
        for tag in ("w:mirrorMargins", "w:evenAndOddHeaders"):
            if settings.find(qn(tag)) is None:
                settings.append(OxmlElement(tag))
        uf = settings.find(qn("w:updateFields"))
        if uf is None:
            uf = OxmlElement("w:updateFields")
            uf.set(qn("w:val"), "true")
            settings.append(uf)

        # Default Normal style = Amiri 14pt RTL
        normal = self.doc.styles["Normal"]
        normal.font.name = "Amiri"
        normal.font.size = Pt(14)
        normal.font.color.rgb = DARK_RGB

        # Configure Section 0 (17x24 cm, mirrored margins)
        sec = self.doc.sections[0]
        sec.page_width = Cm(17.0)
        sec.page_height = Cm(24.0)
        sec.top_margin = Cm(4.2)
        sec.bottom_margin = Cm(3.5)
        sec.right_margin = Cm(3.0)
        sec.left_margin = Cm(4.0)
        sec.header_distance = Cm(2.5)
        sec.footer_distance = Cm(1.5)
        sec.different_first_page_header_footer = True

        # Configure odd & even running headers
        _build_docx_running_header(sec.header, running_title, is_odd=True)
        _build_docx_running_header(sec.even_page_header, running_title, is_odd=False)

        # Build Cover Page on page 1
        self._build_cover(vol_title, subtitle, stats_line)

    def _build_cover(self, vol_title: str, subtitle: str, stats_line: str):
        p0 = self.doc.add_paragraph()
        _set_para_rtl(p0)
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p0.paragraph_format.space_before = Pt(36)
        p0.paragraph_format.space_after = Pt(18)
        r0 = p0.add_run(ENCYCLOPEDIA_TITLE)
        _set_run_amiri(r0, 15, bold=True, color=BURGUNDY_RGB)

        p1 = self.doc.add_paragraph()
        _set_para_rtl(p1)
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p1.paragraph_format.space_after = Pt(16)
        r1 = p1.add_run(SERIES_TITLE)
        _set_run_amiri(r1, 20, bold=True, color=DARK_RGB)

        p2 = self.doc.add_paragraph()
        _set_para_rtl(p2)
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.space_before = Pt(24)
        p2.paragraph_format.space_after = Pt(14)
        r2 = p2.add_run(vol_title)
        _set_run_amiri(r2, 17, bold=True, color=BURGUNDY_RGB)

        p3 = self.doc.add_paragraph()
        _set_para_rtl(p3)
        p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p3.paragraph_format.space_after = Pt(14)
        r3 = p3.add_run(subtitle)
        _set_run_amiri(r3, 12.5, bold=False, color=MUTED_RGB)

        p4 = self.doc.add_paragraph()
        _set_para_rtl(p4)
        p4.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p4.paragraph_format.space_after = Pt(72)
        r4 = p4.add_run(stats_line)
        _set_run_amiri(r4, 12, bold=False, color=MUTED_RGB)

        p5 = self.doc.add_paragraph()
        _set_para_rtl(p5)
        p5.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p5.paragraph_format.space_after = Pt(6)
        r5 = p5.add_run(AUTHOR_LINE)
        _set_run_amiri(r5, 14, bold=True, color=DARK_RGB)

        p6 = self.doc.add_paragraph()
        _set_para_rtl(p6)
        p6.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r6 = p6.add_run(DATE_LINE)
        _set_run_amiri(r6, 13, bold=True, color=BURGUNDY_RGB)

        self.doc.add_page_break()

    def add_chapter_heading(self, title: str, subtitle: str = "", page_break: bool = True):
        if page_break:
            self.doc.add_page_break()
        p = self.doc.add_paragraph(style="Heading 1")
        _set_para_rtl(p)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        _set_run_amiri(r, 16, bold=True, color=BURGUNDY_RGB)
        if subtitle:
            ps = self.doc.add_paragraph()
            _set_para_rtl(ps)
            ps.alignment = WD_ALIGN_PARAGRAPH.CENTER
            ps.paragraph_format.space_after = Pt(10)
            rs = ps.add_run(subtitle)
            _set_run_amiri(rs, 12, bold=False, color=MUTED_RGB)

    def add_parent_heading(self, title: str):
        p = self.doc.add_paragraph(style="Heading 2")
        _set_para_rtl(p)
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        _set_run_amiri(r, 14.5, bold=True, color=BURGUNDY_RGB)

    def add_sub_heading(self, title: str, loc: str = ""):
        p = self.doc.add_paragraph(style="Heading 3")
        _set_para_rtl(p)
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        _set_run_amiri(r, 14, bold=True, color=DARK_RGB)
        if loc:
            pl = self.doc.add_paragraph()
            _set_para_rtl(pl)
            pl.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            pl.paragraph_format.space_after = Pt(4)
            pl.paragraph_format.keep_with_next = True
            rl = pl.add_run(loc)
            _set_run_amiri(rl, 12, bold=False, color=MUTED_RGB)

    def add_label(self, text: str, burgundy: bool = True):
        p = self.doc.add_paragraph()
        _set_para_rtl(p)
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        _set_run_amiri(r, 13, bold=True, color=BURGUNDY_RGB if burgundy else DARK_RGB)

    def add_body_paragraph(self, text: str, bold: bool = False, indent_cm: float = 0.5, size_pt: float = 14):
        p = self.doc.add_paragraph()
        _set_para_rtl(p)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.first_line_indent = Cm(indent_cm)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.45
        r = p.add_run(text)
        _set_run_amiri(r, size_pt, bold=bold, color=DARK_RGB)

    def add_witness_header(self, idx_ar: str, book: str, author: str, citation: str):
        p = self.doc.add_paragraph()
        _set_para_rtl(p)
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        r1 = p.add_run(f"[{idx_ar}] {book}")
        _set_run_amiri(r1, 12, bold=True, color=BURGUNDY_RGB)
        r2 = p.add_run(f" — {author}")
        _set_run_amiri(r2, 12, bold=False, color=DARK_RGB)
        if citation:
            r3 = p.add_run(f" ({citation})")
            _set_run_amiri(r3, 12, bold=False, color=MUTED_RGB)

    def add_hanging_entry(self, head: str, meta: str, refs: str):
        p = self.doc.add_paragraph()
        _set_para_rtl(p)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Cm(0)
        p.paragraph_format.right_indent = Cm(0.55)
        p.paragraph_format.first_line_indent = Cm(-0.55)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3.5)
        p.paragraph_format.line_spacing = 1.38
        r1 = p.add_run(head)
        _set_run_amiri(r1, 12, bold=True, color=BURGUNDY_RGB)
        if meta:
            r2 = p.add_run(f" {meta}")
            _set_run_amiri(r2, 12, bold=False, color=MUTED_RGB)
        if refs:
            r3 = p.add_run(f": {refs}")
            _set_run_amiri(r3, 12, bold=False, color=DARK_RGB)

    def add_chicago_bibliography(self):
        self.add_chapter_heading(
            "ثبت المصادر والمراجع المعتمدة",
            "أربعة وعشرون مصدراً حنبلياً تراثياً مرتّبة هجائياً بحسب عنوان الكتاب (على نمط شيكاغو)",
            page_break=True,
        )
        for i, (_title, entry) in enumerate(CHICAGO_BIBLIOGRAPHY_24, 1):
            p = self.doc.add_paragraph()
            _set_para_rtl(p)
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.right_indent = Cm(0.6)
            p.paragraph_format.first_line_indent = Cm(-0.6)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.line_spacing = 1.38
            r_num = p.add_run(f"{to_ar_num(i)}- ")
            _set_run_amiri(r_num, 12, bold=True, color=BURGUNDY_RGB)
            r_txt = p.add_run(entry)
            _set_run_amiri(r_txt, 12, bold=False, color=DARK_RGB)

    def add_toc_section(self, toc_title: str = "فهرس الموضوعات", toc_rows: list = None):
        """Add native Word TOC field + printed-edition page reference table-free listing."""
        self.add_chapter_heading(toc_title, "فهرس آلي متوافق مع ترقيم النسخة المطبوعة", page_break=True)
        # Native Word TOC field
        p = self.doc.add_paragraph()
        _set_para_rtl(p)
        fldSimple = OxmlElement("w:fldSimple")
        fldSimple.set(qn("w:instr"), 'TOC \\o "1-3" \\h \\z \\u')
        p._p.append(fldSimple)
        # Also include clean printed-page index lines if provided (so non-Word viewers show exact pages)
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
                    12.5 if lvl == 1 else 12,
                    bold=(lvl <= 2),
                    color=BURGUNDY_RGB if lvl == 1 else DARK_RGB,
                )

    def save(self, path: str):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.doc.save(path)
