#!/usr/bin/env python3
"""Generate unified royal burgundy & metallic-gold covers (digital front 17x24 cm +
full print spreads with dynamic spine, 3mm bleed, and crop/fold marks) and merge them
safely into all 8 PDFs (tatawwur_pdf/) and 8 Word files (tatawwur_docx/).

Features:
- Authentic Arabic Thuluth calligraphy (assets/fonts/ae_Tholoth.ttf) + Amiri Naskh
- Flexible --custom-calligraphy PATH option (SVG or transparent PNG) to swap main title
- Dynamic spine width = (interior_pdf_pages / 2) * paper_thickness_mm (default 0.105 mm)
- Strict horizontal shelf alignment across all 8 spines (fixed Y-band for golden volume shield)
- Arabic RTL print spread order: Left = Front Cover, Center = Spine, Right = Back Cover
- Idempotent safe merging into tatawwur_pdf/ and tatawwur_docx/ without shifting interior pages

Usage:
  python3 scripts/generate_tatawwur_covers.py                          # Generate all 8 + merge + previews
  python3 scripts/generate_tatawwur_covers.py --no-merge --vols 0 8    # Fast design preview for vol 0 & 8
  python3 scripts/generate_tatawwur_covers.py --paper-thickness-mm 0.11
  python3 scripts/generate_tatawwur_covers.py --custom-calligraphy /path/to/title.svg
"""

import argparse
import base64
import glob
import html as html_lib
import json
import os
import subprocess
import sys
import time
from io import BytesIO

import pypdf
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject, TextStringObject
from PIL import Image, ImageDraw, ImageFont
import weasyprint
from docx import Document
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from tatawwur_print_common import (
    DOCX_DIR,
    PDF_DIR,
    REPO_DIR,
    VOL8_SPEC,
    VOL_SPECS,
    load_printed_plan,
    to_ar_num,
)

ASSETS_COVERS_DIR = os.path.join(REPO_DIR, "assets", "covers")
ASSETS_FONTS_DIR = os.path.join(REPO_DIR, "assets", "fonts")
COVERS_ROOT = os.path.join(REPO_DIR, "tatawwur_covers")
FRONT_DIR = os.path.join(COVERS_ROOT, "front_digital")
SPREADS_DIR = os.path.join(COVERS_ROOT, "print_spreads")
PREVIEWS_DIR = os.path.join(COVERS_ROOT, "previews")

TRIM_W_MM = 210.0
TRIM_H_MM = 297.0
BLEED_MM = 3.0
SLUG_MM = 10.0

MAIN_TITLE_LINE1 = "تَطَوُّرُ المَسَائِلِ الأُصُولِيَّةِ"
MAIN_TITLE_LINE2 = "عِنْدَ الحَنَابِلَةِ"
SUBTITLE_TEXT = "دراسة تاريخية تحليلية موثقة من أربعة وعشرين مصدراً حنبلياً"
ENCYCLOPEDIA_HDR = "موسوعة الأصول الحنبلية"
AUTHOR_LABEL = "إعداد"
AUTHOR_NAME = "عبدالله أحمد الحريتي"

VOLUME_COVER_META = {
    0: {
        "badge_title": "المجلد التمهيدي",
        "subject": "المقدمات والمباحث اللغوية",
        "scope": "المسائل (١–١٥) — ٧٣ مسألة جزئية",
        "spine_num": "التمهيدي",
        "spine_short_subj": "المقدمات والمباحث اللغوية",
        "back_blurb": (
            "يتناول هذا المجلد التمهيدي التطور التاريخي لمسائل المقدمات الأصولية والمباحث اللغوية "
            "وحروف المعاني في المذهب الحنبلي (المسائل ١–١٥؛ ٧٣ جزئية)، مستقرئاً نصوص أئمة المذهب "
            "عبر أطواره الثلاثة: من الإمام أحمد وأبي يعلى وأبي الخطاب وابن عقيل، إلى ابن قدامة وآل تيمية "
            "والطوفي وابن مفلح، وصولاً إلى ابن اللحام والمرداوي وابن النجار الفتوحي في «شرح الكوكب المنير»."
        ),
    },
    1: {
        "badge_title": "المجلد الأول",
        "subject": "الأحكام",
        "scope": "المسائل (١٦–٣٥) — ٦٢ مسألة جزئية",
        "spine_num": "١",
        "spine_short_subj": "الأحكام الشرعية",
        "back_blurb": (
            "يرصد هذا المجلد التطور التاريخي لمباحث الحكم الشرعي في المدرسة الأصولية الحنبلية "
            "(المسائل ١٦–٣٥؛ ٦٢ جزئية): التحسين والتقبيح، وأقسام الحكم التكليفي والوضعي، "
            "والحاكم والمحكوم فيه والمحكوم عليه وموانع التكليف، بتوثيق حرفي مقارن عبر ٢٤ مصدراً حنبلياً "
            "وتحليل رباعي يبرز تطور التحرير والأقوال والمؤثرات وما استقر عليه المذهب."
        ),
    },
    2: {
        "badge_title": "المجلد الثاني",
        "subject": "الكتاب والسنة والإجماع",
        "scope": "المسائل (٣٦–٦٢) — ٩٢ مسألة جزئية",
        "spine_num": "٢",
        "spine_short_subj": "الكتاب والسنة والإجماع",
        "back_blurb": (
            "يعرض هذا المجلد مسيرة التحرير الحنبلي في الأدلة الشرعية المتفق عليها: الكتاب العزيز "
            "وقراءاته ومحكمه ومتشابهه، والسنة النبوية وأفعال النبي ﷺ والتواتر والآحاد والجرح والتعديل "
            "ومراتب التحمل والأداء، والإجماع وحجيته وشروطه وأنواعه (المسائل ٣٦–٦٢؛ ٩٢ جزئية)، "
            "موثقاً بالنصوص التراثية المرتبة زمنياً من القرن الثالث إلى القرن العاشر الهجري."
        ),
    },
    3: {
        "badge_title": "المجلد الثالث",
        "subject": "الأمر والنهي والعام والتخصيص",
        "scope": "المسائل (٦٣–٨٩) — ١٠٩ مسائل جزئية",
        "spine_num": "٣",
        "spine_short_subj": "الأمر والنهي والعام والتخصيص",
        "back_blurb": (
            "يستقصي هذا المجلد تطور مباحث الأوامر والنواهي والعموم والمخصِّصات المتصلة والمنفصلة "
            "في المذهب الحنبلي (المسائل ٦٣–٨٩؛ ١٠٩ جزئيات): صيغ الأمر والنهي ومقتضياتهما، "
            "والفور والتكرار والإجزاء والفساد، وألفاظ العموم ودلالته، والاستثناء والشرط والصفة والغاية، "
            "والتخصيص بالكتاب والسنة والإجماع والقياس والعرف، في سياق تاريخي تحليلي جامع."
        ),
    },
    4: {
        "badge_title": "المجلد الرابع",
        "subject": "المطلق والمجمل والمفهوم والنسخ",
        "scope": "المسائل (٩٠–١٠٥) — ٨٢ مسألة جزئية",
        "spine_num": "٤",
        "spine_short_subj": "المطلق والمجمل والمفهوم والنسخ",
        "back_blurb": (
            "يتتبع هذا المجلد تطور مباحث دلالات الألفاظ والنسخ عند أصوليي الحنابلة (المسائل ٩٠–١٠٥؛ "
            "٨٢ جزئية): حمل المطلق على المقيد، والمجمل والمبين، والظاهر والمؤول، والمنطوق ومفهوم الموافقة "
            "ومفهوم المخالفة، وحقيقة النسخ وأقسامه وشروطه ونسخ الكتاب والسنة، من خلال استقراء النصوص "
            "الحرفية لأربعة وعشرين مصدراً حنبلياً أصيلاً."
        ),
    },
    5: {
        "badge_title": "المجلد الخامس",
        "subject": "القياس وقوادح العلة والجدل",
        "scope": "المسائل (١٠٦–١٢٨) — ٧٨ مسألة جزئية",
        "spine_num": "٥",
        "spine_short_subj": "القياس وقوادح العلة والجدل",
        "back_blurb": (
            "يُعنى هذا المجلد بتأصيل وتطور باب القياس ومسالك العلة وقوادحها والاعتراضات الجدلية "
            "في الأصول الحنبلية (المسائل ١٠٦–١٢٨؛ ٧٨ جزئية): حجية القياس وأركانه، والمناسبة والسبر "
            "والتقسيم والدوران والشبه والطرد، وقوادح النقض والكسر والقلب والقول بالموجب والفرق، "
            "بما يجلي عمق الصناعة الأصولية والجدلية لدى أئمة المذهب عبر سبعة قرون."
        ),
    },
    6: {
        "badge_title": "المجلد السادس",
        "subject": "الاستدلال والاجتهاد والتعارض والترجيح",
        "scope": "المسائل (١٢٩–١٥٠) — ٨٠ مسألة جزئية",
        "spine_num": "٦",
        "spine_short_subj": "الاستدلال والاجتهاد والترجيح",
        "back_blurb": (
            "يختم هذا المجلد متن السلسلة بتتبع تطور الأدلة المختلف فيها (شرع من قبلنا، وقول الصحابي، "
            "والاستصحاب، والاستحسان، والمصالح المرسلة، وسد الذرائع، والقواعد الفقهية الكبرى)، "
            "ومباحث الاجتهاد والتقليد والفتوى، والتعارض والترجيح بين النصوص والأقيسة "
            "(المسائل ١٢٩–١٥٠؛ ٨٠ جزئية)، وفق منهج التوثيق الزمني المقارن."
        ),
    },
    8: {
        "badge_title": "المجلد الثامن",
        "subject": "الكشافات العلمية الجامعة",
        "scope": "٦ كشافات علمية محققة — الثبت العام للمصادر الـ ٢٤",
        "spine_num": "٨",
        "spine_short_subj": "الكشافات العلمية الجامعة",
        "back_blurb": (
            "يمثّل هذا المجلد المفتاح العلمي الجامع للمجلدات السبعة من سلسلة «تطور المسائل الأصولية "
            "عند الحنابلة» (١٥٠ مسألة أم، ٥٧٦ مسألة جزئية، ٧٦١١ نصاً موثقاً)؛ ويشتمل على ستة كشافات "
            "محققة مطابقة لترقيم الصفحات الفعلي: الآيات القرآنية، والأحاديث والآثار، والأعلام والفرق، "
            "والكتب والمصنفات، والقواعد والضوابط الأصولية والفقهية، والكشاف الهجائي والموضوعي للمسائل، "
            "مذيلةً بالثبت العام للمصادر الـ ٢٤ على نمط شيكاغو."
        ),
    },
}


def esc(s: str) -> str:
    return html_lib.escape(str(s or ""), quote=True)


def get_interior_page_count(pdf_path: str) -> int:
    """Return actual interior page count (excluding outer cover if already merged)."""
    reader = pypdf.PdfReader(pdf_path)
    total = len(reader.pages)
    meta = reader.metadata or {}
    if meta.get("/TatawwurOuterCover") == "1":
        return max(1, total - 1)
    return total


def to_ar_decimal(val) -> str:
    """Convert numbers with decimal point cleanly to Arabic-Indic digits with Arabic decimal separator ٫."""
    return str(val).replace(".", "٫").translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))


def build_islamic_pattern_svg_defs(prefix: str = "p") -> str:
    """Reusable metallic gold gradients, royal burgundy gradient, and Islamic 8-fold rosette pattern."""
    return f"""
  <defs>
    <radialGradient id="{prefix}_bgGrad" cx="50%" cy="42%" r="72%" fx="50%" fy="40%">
      <stop offset="0%" stop-color="#641323"/>
      <stop offset="52%" stop-color="#4B0D19"/>
      <stop offset="100%" stop-color="#33060E"/>
    </radialGradient>

    <linearGradient id="{prefix}_goldV" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#F7E4A3"/>
      <stop offset="32%" stop-color="#D4AF37"/>
      <stop offset="68%" stop-color="#A67C1A"/>
      <stop offset="100%" stop-color="#EBD07A"/>
    </linearGradient>

    <linearGradient id="{prefix}_goldH" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#9E7618"/>
      <stop offset="22%" stop-color="#E6C667"/>
      <stop offset="50%" stop-color="#FAF0C3"/>
      <stop offset="78%" stop-color="#D4AF37"/>
      <stop offset="100%" stop-color="#9E7618"/>
    </linearGradient>

    <linearGradient id="{prefix}_goldDiag" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#F7E5A8"/>
      <stop offset="38%" stop-color="#D4AF37"/>
      <stop offset="72%" stop-color="#9E7618"/>
      <stop offset="100%" stop-color="#F2DA8B"/>
    </linearGradient>

    <radialGradient id="{prefix}_medallionBg" cx="50%" cy="50%" r="55%">
      <stop offset="0%" stop-color="#530E1C" stop-opacity="0.96"/>
      <stop offset="100%" stop-color="#2D050C" stop-opacity="0.98"/>
    </radialGradient>

    <radialGradient id="{prefix}_vignette" cx="50%" cy="50%" r="65%">
      <stop offset="0%" stop-color="#000000" stop-opacity="0"/>
      <stop offset="70%" stop-color="#1E0207" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#140104" stop-opacity="0.52"/>
    </radialGradient>

    <!-- Classical 8-fold Islamic geometric star lattice -->
    <pattern id="{prefix}_islamicGeo" width="24" height="24" patternUnits="userSpaceOnUse">
      <g fill="none" stroke="#E8C974" stroke-width="0.32" opacity="0.14">
        <polygon points="12,2.5 14.8,9.2 21.5,12 14.8,14.8 12,21.5 9.2,14.8 2.5,12 9.2,9.2"/>
        <polygon points="5.3,5.3 12,7.8 18.7,5.3 16.2,12 18.7,18.7 12,16.2 5.3,18.7 7.8,12"/>
        <path d="M0,12 L2.5,12 M21.5,12 L24,12 M12,0 L12,2.5 M12,21.5 L12,24"/>
        <path d="M0,0 L5.3,5.3 M24,0 L18.7,5.3 M0,24 L5.3,18.7 M24,24 L18.7,18.7"/>
        <circle cx="12" cy="12" r="2.2"/>
        <circle cx="0" cy="0" r="2.2"/>
        <circle cx="24" cy="0" r="2.2"/>
        <circle cx="0" cy="24" r="2.2"/>
        <circle cx="24" cy="24" r="2.2"/>
      </g>
    </pattern>
  </defs>
"""


def _corner_arabesque_paths() -> str:
    """Direct inline SVG corner ornament (no <use> gradient quirk in WeasyPrint)."""
    return """
      <path d="M0,0 L20,0 L16.2,3.0 L3.0,3.0 L3.0,16.2 L0,20 Z" fill="#D4AF37" opacity="0.92"/>
      <path d="M0,0 L12,0 L9.8,1.8 L1.8,1.8 L1.8,9.8 L0,12 Z" fill="#F5DF98" opacity="0.75"/>
      <path d="M4.2,4.2 C10.5,4.2 14.8,5.8 17.4,2.4 M4.2,4.2 C4.2,10.5 5.8,14.8 2.4,17.4"
            fill="none" stroke="#E8C974" stroke-width="0.65"/>
      <path d="M5.0,5.0 Q12.0,5.5 13.5,13.5 Q5.5,12.0 5.0,5.0 Z"
            fill="#3B0812" stroke="#D4AF37" stroke-width="0.65"/>
      <path d="M7.0,7.0 C10.2,7.3 11.2,10.2 11.2,11.2 C10.2,11.2 7.3,10.2 7.0,7.0 Z"
            fill="#E8C974" opacity="0.9"/>
      <circle cx="4.8" cy="4.8" r="1.15" fill="#FAF0C3"/>
      <circle cx="15.2" cy="4.8" r="0.65" fill="#F5DF98"/>
      <circle cx="4.8" cy="15.2" r="0.65" fill="#F5DF98"/>
      <circle cx="12.4" cy="12.4" r="0.7" fill="#F5DF98"/>
    """


def _finial_divider_svg(cx: float, y: float, half_w: float = 34.0) -> str:
    return f"""
    <g transform="translate({cx},{y})">
      <line x1="-{half_w}" y1="0" x2="-7.5" y2="0" stroke="#D4AF37" stroke-width="0.55"/>
      <line x1="7.5" y1="0" x2="{half_w}" y2="0" stroke="#D4AF37" stroke-width="0.55"/>
      <polygon points="0,-2.6 5.4,0 0,2.6 -5.4,0" fill="#E8C974"/>
      <circle cx="0" cy="0" r="0.95" fill="#3D0812"/>
      <circle cx="-9.2" cy="0" r="0.8" fill="#F5DF98"/>
      <circle cx="9.2" cy="0" r="0.8" fill="#F5DF98"/>
    </g>
    """


def build_frame_svg_layer(w: float, h: float, prefix: str = "f", include_medallion: bool = True) -> str:
    """Build full SVG ornamental frame + background + optional arched Shamsah medallion & cartouche.
    Artwork is defined in 170x240 canonical design units and rendered cleanly to w x h mm (210x297mm A4).
    """
    vw, vh = 170.0, 240.0
    m1 = 8.5   # outer gold frame
    m2 = 11.8  # inner gold frame
    iw1, ih1 = vw - 2 * m1, vh - 2 * m1
    iw2, ih2 = vw - 2 * m2, vh - 2 * m2
    cx = vw / 2.0

    c_paths = _corner_arabesque_paths()
    corners = f"""
    <g transform="translate({m1},{m1})">{c_paths}</g>
    <g transform="translate({vw - m1},{m1}) scale(-1,1)">{c_paths}</g>
    <g transform="translate({m1},{vh - m1}) scale(1,-1)">{c_paths}</g>
    <g transform="translate({vw - m1},{vh - m1}) scale(-1,-1)">{c_paths}</g>
    """

    mid_orn = f"""
    <polygon points="{cx},{m1 - 1.6} {cx + 4.4},{m1} {cx},{m1 + 1.6} {cx - 4.4},{m1}" fill="#E8C974"/>
    <polygon points="{cx},{vh - m1 - 1.6} {cx + 4.4},{vh - m1} {cx},{vh - m1 + 1.6} {cx - 4.4},{vh - m1}" fill="#E8C974"/>
    <polygon points="{m1 - 1.5},{vh/2} {m1},{vh/2 - 3.8} {m1 + 1.5},{vh/2} {m1},{vh/2 + 3.8}" fill="#E8C974"/>
    <polygon points="{vw - m1 - 1.5},{vh/2} {vw - m1},{vh/2 - 3.8} {vw - m1 + 1.5},{vh/2} {vw - m1},{vh/2 + 3.8}" fill="#E8C974"/>
    """

    medallion_and_cartouche = ""
    if include_medallion:
        medallion_and_cartouche = f"""
    <!-- Top decorative side lines flanking Encyclopedia Title (y = 20.5) -->
    <line x1="25" y1="20.5" x2="52" y2="20.5" stroke="#D4AF37" stroke-width="0.45" opacity="0.85"/>
    <line x1="118" y1="20.5" x2="145" y2="20.5" stroke="#D4AF37" stroke-width="0.45" opacity="0.85"/>
    <circle cx="53.5" cy="20.5" r="0.85" fill="#F5DF98"/>
    <circle cx="116.5" cy="20.5" r="0.85" fill="#F5DF98"/>

    <!-- Gilded Arched Shamsah / Tughra Medallion cradling Main Thuluth Title (centered at y = 72) -->
    <g transform="translate({cx}, 72)">
      <ellipse cx="0" cy="0" rx="64" ry="38" fill="#D4AF37" opacity="0.06"/>
      <path d="M 0,-40 C 12,-35 28,-36 44,-31 C 57,-27 63,-16 63,0 C 63,16 57,27 44,31 C 28,36 12,35 0,40
               C -12,35 -28,36 -44,31 C -57,27 -63,16 -63,0 C -63,-16 -57,-27 -44,-31 C -28,-36 -12,-35 0,-40 Z"
            fill="url(#{prefix}_medallionBg)" stroke="url(#{prefix}_goldDiag)" stroke-width="1.4"/>
      <path d="M 0,-36.2 C 11,-31.8 26,-32.6 41.2,-28 C 53,-24.2 58.8,-14.5 58.8,0 C 58.8,14.5 53,24.2 41.2,28 C 26,32.6 11,31.8 0,36.2
               C -11,31.8 -26,32.6 -41.2,28 C -53,24.2 -58.8,14.5 -58.8,0 C -58.8,-14.5 -53,-24.2 -41.2,-28 C -26,-32.6 -11,-31.8 0,-36.2 Z"
            fill="none" stroke="#E6C667" stroke-width="0.55" stroke-dasharray="1.4,0.8" opacity="0.88"/>
      <!-- Crown finial (top) & pendant finial (bottom) -->
      <path d="M 0,-45.5 L 3.8,-40 L 0,-37.2 L -3.8,-40 Z" fill="#E8C974"/>
      <circle cx="0" cy="-46.8" r="1.05" fill="#FAF0C3"/>
      <path d="M 0,45.5 L 3.8,40 L 0,37.2 L -3.8,40 Z" fill="#E8C974"/>
      <circle cx="0" cy="46.8" r="1.05" fill="#FAF0C3"/>
      <!-- Left & right side finials -->
      <polygon points="-67.5,0 -63,-2.8 -60.5,0 -63,2.8" fill="#E8C974"/>
      <polygon points="67.5,0 63,-2.8 60.5,0 63,2.8" fill="#E8C974"/>
      <!-- Subtle calligraphic balance ornaments flanking line 2 -->
      <g fill="#E8C974" opacity="0.68">
        <path d="M -42,14 Q -39,11.5 -36,14 Q -39,16.5 -42,14 Z"/>
        <circle cx="-44.8" cy="14" r="0.7"/>
        <path d="M 42,14 Q 39,11.5 36,14 Q 39,16.5 42,14 Z"/>
        <circle cx="44.8" cy="14" r="0.7"/>
      </g>
    </g>

    <!-- Gilded Geometric Volume Cartouche (centered at y = 157) -->
    <g transform="translate({cx}, 157)">
      <path d="M -53,-20 L 53,-20 L 59.5,-12.5 L 59.5,12.5 L 53,20 L -53,20 L -59.5,12.5 L -59.5,-12.5 Z"
            fill="url(#{prefix}_medallionBg)" stroke="url(#{prefix}_goldDiag)" stroke-width="1.2"/>
      <path d="M -50.6,-17.3 L 50.6,-17.3 L 56.5,-10.8 L 56.5,10.8 L 50.6,17.3 L -50.6,17.3 L -56.5,10.8 L -56.5,-10.8 Z"
            fill="none" stroke="#E6C667" stroke-width="0.45" opacity="0.85"/>
      <polygon points="-64,0 -59.5,-3.2 -57.2,0 -59.5,3.2" fill="#E8C974"/>
      <polygon points="64,0 59.5,-3.2 57.2,0 59.5,3.2" fill="#E8C974"/>
      <polygon points="0,-22.4 3.5,-20 0,-17.6 -3.5,-20" fill="#E8C974"/>
      <polygon points="0,22.4 3.5,20 0,17.6 -3.5,20" fill="#E8C974"/>
    </g>

    {_finial_divider_svg(cx, 191.5, 34.0)}
    """
    else:
        medallion_and_cartouche = (
            _finial_divider_svg(cx, 54.0, 28.0) +
            _finial_divider_svg(cx, 194.0, 24.0)
        )

    return f"""
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vw} {vh}" width="{w}mm" height="{h}mm" preserveAspectRatio="none" class="cover-bg-svg">
  {build_islamic_pattern_svg_defs(prefix)}
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#{prefix}_bgGrad)"/>
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#{prefix}_islamicGeo)"/>
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#{prefix}_vignette)"/>

  <!-- Double Metallic Gold Frame -->
  <rect x="{m1}" y="{m1}" width="{iw1}" height="{ih1}" fill="none" stroke="url(#{prefix}_goldDiag)" stroke-width="1.45"/>
  <rect x="{m1 + 1.5}" y="{m1 + 1.5}" width="{iw1 - 3.0}" height="{ih1 - 3.0}" fill="none" stroke="#E6C667" stroke-width="0.38" opacity="0.72"/>
  <rect x="{m2}" y="{m2}" width="{iw2}" height="{ih2}" fill="none" stroke="url(#{prefix}_goldDiag)" stroke-width="0.75"/>

  {corners}
  {mid_orn}
  {medallion_and_cartouche}
</svg>
"""


def build_reusable_title_calligraphy_svg(out_path: str) -> None:
    """Save standalone vector SVG calligraphy asset for the main Thuluth title in assets/covers/."""
    font_uri = f"file://{os.path.abspath(os.path.join(ASSETS_FONTS_DIR, 'ae_Tholoth.ttf'))}"
    svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 210" width="520" height="210" direction="rtl">
  <defs>
    <style>
      @font-face {{
        font-family: "AETholothAsset";
        src: url("{font_uri}");
      }}
    </style>
    <linearGradient id="goldCallig" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#FFF7D6"/>
      <stop offset="45%" stop-color="#F5DF98"/>
      <stop offset="100%" stop-color="#D4AF37"/>
    </linearGradient>
  </defs>
  <text x="260" y="88" text-anchor="middle" font-family="AETholothAsset, Amiri, serif"
        font-size="56" fill="url(#goldCallig)">{MAIN_TITLE_LINE1}</text>
  <text x="260" y="168" text-anchor="middle" font-family="AETholothAsset, Amiri, serif"
        font-size="58" fill="url(#goldCallig)">{MAIN_TITLE_LINE2}</text>
</svg>
"""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(svg)


def get_custom_calligraphy_html(custom_path: str | None) -> str:
    """Return either custom SVG/PNG calligraphy block (if provided) or native Thuluth HTML."""
    if custom_path and os.path.exists(custom_path):
        ext = os.path.splitext(custom_path)[1].lower()
        raw = open(custom_path, "rb").read()
        mime = "image/svg+xml" if ext == ".svg" else "image/png"
        b64 = base64.b64encode(raw).decode("ascii")
        return f'<img class="custom-callig-img" src="data:{mime};base64,{b64}" alt="{esc(MAIN_TITLE_LINE1)}"/>'
    return (
        f'<div class="thuluth-line1">{esc(MAIN_TITLE_LINE1)}</div>'
        f'<div class="thuluth-line2">{esc(MAIN_TITLE_LINE2)}</div>'
    )


def get_cover_font_css() -> str:
    fdir = os.path.abspath(ASSETS_FONTS_DIR)
    return f"""
@font-face {{
  font-family: "CoverThuluth";
  src: url("file://{fdir}/ae_Tholoth.ttf");
  font-weight: 400;
  font-style: normal;
}}
@font-face {{
  font-family: "CoverAmiri";
  src: url("file://{fdir}/Amiri-Regular.ttf");
  font-weight: 400;
  font-style: normal;
}}
@font-face {{
  font-family: "CoverAmiri";
  src: url("file://{fdir}/Amiri-Bold.ttf");
  font-weight: 700;
  font-style: normal;
}}
"""


def build_front_panel_inner_html(vol_num: int, custom_calligraphy: str | None, svg_prefix: str = "fc") -> str:
    """Build the 170x240mm Front Cover content (using block/table-cell centering — ZERO RTL flex bugs!)."""
    meta = VOLUME_COVER_META[vol_num]
    callig_html = get_custom_calligraphy_html(custom_calligraphy)
    title_cls = "fc-title-wrap fc-title-custom" if (custom_calligraphy and os.path.exists(custom_calligraphy)) else "fc-title-wrap"
    bg_svg = build_frame_svg_layer(TRIM_W_MM, TRIM_H_MM, prefix=svg_prefix, include_medallion=True)
    return f"""
<div class="front-panel">
  {bg_svg}
  <div class="front-content">
    <div class="fc-top-enc">{esc(ENCYCLOPEDIA_HDR)}</div>

    <div class="{title_cls}"><div class="fc-title-cell">
      {callig_html}
    </div></div>

    <div class="fc-subtitle">{esc(SUBTITLE_TEXT)}</div>

    <div class="fc-cartouche-wrap"><div class="fc-cartouche-cell">
      <div class="fc-vol-badge">{esc(meta["badge_title"])}</div>
      <div class="fc-vol-subject">{esc(meta["subject"])}</div>
      <div class="fc-vol-scope">{esc(meta["scope"])}</div>
    </div></div>

    <div class="fc-author-block">
      <div class="fc-author-lbl">{esc(AUTHOR_LABEL)}</div>
      <div class="fc-author-name">{esc(AUTHOR_NAME)}</div>
    </div>
  </div>
</div>
"""


def get_front_panel_css() -> str:
    return """
.front-panel {
  position: relative;
  width: 210mm;
  height: 297mm;
  overflow: hidden;
  direction: rtl;
  font-family: "CoverAmiri", "Amiri", serif;
}
.cover-bg-svg {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  display: block;
}
.front-content {
  position: absolute;
  top: 0;
  left: 0;
  width: 210mm;
  height: 297mm;
  text-align: center;
  direction: rtl;
}
/* 1. Top encyclopedia label inside frame (aligned with SVG side lines at y = 25.4mm) */
.fc-top-enc {
  position: absolute;
  top: 19.6mm;
  left: 0;
  width: 210mm;
  text-align: center;
  font-family: "CoverAmiri", "Amiri", serif;
  font-size: 16pt;
  font-weight: 700;
  color: #F5DF98;
}

/* 2. Centerpiece Thuluth Title dead-center inside gilded Shamsah (center y = 89.1mm) */
.fc-title-wrap {
  position: absolute;
  top: 65mm;
  left: 27mm;
  width: 156mm;
  text-align: center;
}
.fc-title-wrap.fc-title-custom {
  top: 51.3mm;
  left: 29.6mm;
  width: 150.8mm;
}
.fc-title-cell {
  display: block;
  text-align: center;
}
.thuluth-line1 {
  font-family: "CoverThuluth", "CoverAmiri", serif;
  font-size: 34pt;
  line-height: 1.5;
  color: #FFF4CC;
  text-align: center;
}
.thuluth-line2 {
  font-family: "CoverThuluth", "CoverAmiri", serif;
  font-size: 37pt;
  line-height: 1.44;
  color: #F5DF98;
  margin-top: 2.5mm;
  text-align: center;
}
.custom-callig-img {
  width: 81.5mm;
  height: 75.5mm;
  object-fit: contain;
  display: inline-block;
}

/* 3. Concise descriptive subtitle directly below Shamsah */
.fc-subtitle {
  position: absolute;
  top: 151.6mm;
  left: 20mm;
  width: 170mm;
  text-align: center;
  font-family: "CoverAmiri", "Amiri", serif;
  font-size: 14pt;
  font-weight: 700;
  color: #EFE0AE;
  line-height: 1.45;
}

/* 4. Volume Cartouche Text dead-center inside SVG cartouche (center y = 194.3mm) */
.fc-cartouche-wrap {
  position: absolute;
  top: 177.6mm;
  left: 34.6mm;
  width: 140.8mm;
  text-align: center;
}
.fc-cartouche-cell {
  display: block;
  text-align: center;
}
.fc-vol-badge {
  font-family: "CoverThuluth", "CoverAmiri", serif;
  font-size: 22.8pt;
  line-height: 1.32;
  color: #F7E4A3;
  text-align: center;
}
.fc-vol-subject {
  font-family: "CoverAmiri", "Amiri", serif;
  font-size: 16pt;
  font-weight: 700;
  color: #FFF8E3;
  line-height: 1.38;
  margin-top: 0.8mm;
  text-align: center;
}
.fc-vol-scope {
  font-family: "CoverAmiri", "Amiri", serif;
  font-size: 12.4pt;
  color: #E7CC7C;
  line-height: 1.3;
  margin-top: 0.7mm;
  text-align: center;
}

/* 5. Bottom Author Block — ONLY إعداد + عبدالله أحمد الحريتي (NOTHING BELOW!) */
.fc-author-block {
  position: absolute;
  top: 243.2mm;
  left: 0;
  width: 210mm;
  text-align: center;
}
.fc-author-lbl {
  font-family: "CoverAmiri", "Amiri", serif;
  font-size: 13.8pt;
  color: #E8CC7B;
  line-height: 1.35;
  text-align: center;
}
.fc-author-name {
  font-family: "CoverAmiri", "Amiri", serif;
  font-size: 19.5pt;
  font-weight: 700;
  color: #FFF6DA;
  line-height: 1.45;
  margin-top: 0.6mm;
  text-align: center;
}
"""


def build_front_digital_html(vol_num: int, custom_calligraphy: str | None) -> str:
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<style>
{get_cover_font_css()}
@page {{
  size: 210mm 297mm;
  margin: 0;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ width: 210mm; height: 297mm; margin: 0; padding: 0; background: #380811; }}
{get_front_panel_css()}
</style>
</head><body>
{build_front_panel_inner_html(vol_num, custom_calligraphy, svg_prefix=f"fc{vol_num}")}
</body></html>"""


def build_back_panel_inner_html(vol_num: int, svg_prefix: str = "bc") -> str:
    """Build harmonious 170x240mm Back Cover with concise scholarly blurb."""
    meta = VOLUME_COVER_META[vol_num]
    bg_svg = build_frame_svg_layer(TRIM_W_MM, TRIM_H_MM, prefix=svg_prefix, include_medallion=False)
    return f"""
<div class="back-panel">
  {bg_svg}
  <div class="back-content">
    <div class="bc-header">
      <div class="bc-enc">{esc(ENCYCLOPEDIA_HDR)}</div>
      <div class="bc-series">{esc(MAIN_TITLE_LINE1)} {esc(MAIN_TITLE_LINE2)}</div>
      <div class="bc-vol">{esc(meta["badge_title"])} — {esc(meta["subject"])}</div>
    </div>

    <div class="bc-blurb-wrap"><div class="bc-blurb-cell">
      <div class="bc-blurb-box">
        <p class="bc-blurb">{esc(meta["back_blurb"])}</p>
      </div>
    </div></div>

    <div class="bc-footer">
      <div class="bc-foot-line">{esc(ENCYCLOPEDIA_HDR)} • {esc(AUTHOR_NAME)}</div>
      <div class="bc-foot-date">١٤٤٨ هـ / ٢٠٢٦ م</div>
    </div>
  </div>
</div>
"""


def build_spine_html(vol_num: int, spine_mm: float, svg_prefix: str = "sp") -> str:
    """Build dynamically sized Spine panel (width = spine_mm, height = 297mm A4) with
    FIXED Y-coordinates across all volumes for unified library-shelf alignment!
    Includes clean proportional ultra-slim scaling for thin index volumes (< 15 mm).
    """
    meta = VOLUME_COVER_META[vol_num]
    cx = spine_mm / 2.0
    is_narrow = spine_mm < 40.0
    is_ultra_slim = spine_mm < 15.0
    side_pad = 0.85 if is_ultra_slim else 2.2
    if is_ultra_slim:
        shield_rx = max(2.8, min(4.2, spine_mm * 0.36))
        shield_ry = 13.5
        inner_dx = 0.9
        inner_dy = 1.6
        stroke_outer = "0.85"
        stroke_inner = "0.38"
    else:
        shield_rx = min(15.0, max(7.5, spine_mm * 0.36))
        shield_ry = 17.5
        inner_dx = 2.0
        inner_dy = 2.4
        stroke_outer = "1.3"
        stroke_inner = "0.52"

    spine_svg = f"""
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {spine_mm:.2f} 297" width="{spine_mm:.2f}mm" height="297mm" preserveAspectRatio="none" class="cover-bg-svg">
  {build_islamic_pattern_svg_defs(svg_prefix)}
  <rect x="0" y="0" width="{spine_mm:.2f}" height="297" fill="url(#{svg_prefix}_bgGrad)"/>
  <rect x="0" y="0" width="{spine_mm:.2f}" height="297" fill="url(#{svg_prefix}_islamicGeo)"/>

  <!-- Subtle vertical side framing lines -->
  <line x1="{side_pad:.2f}" y1="10.5" x2="{side_pad:.2f}" y2="286.5" stroke="url(#{svg_prefix}_goldV)" stroke-width="0.45" opacity="0.72"/>
  <line x1="{spine_mm - side_pad:.2f}" y1="10.5" x2="{spine_mm - side_pad:.2f}" y2="286.5" stroke="url(#{svg_prefix}_goldV)" stroke-width="0.45" opacity="0.72"/>

  <!-- FIXED TOP DECORATIVE BAND (y = 14..30mm across all volumes — uniform gold!) -->
  <rect x="0" y="14.2" width="{spine_mm:.2f}" height="1.8" fill="#DFBB52"/>
  <rect x="0" y="14.2" width="{spine_mm:.2f}" height="0.45" fill="#FAF0C3" opacity="0.85"/>
  <rect x="0" y="17.3" width="{spine_mm:.2f}" height="9.2" fill="#2E050C" opacity="0.78"/>
  <rect x="0" y="27.8" width="{spine_mm:.2f}" height="1.8" fill="#DFBB52"/>
  <rect x="0" y="27.8" width="{spine_mm:.2f}" height="0.45" fill="#FAF0C3" opacity="0.85"/>

  <!-- FIXED VOLUME SHIELD BAND (centered at y = 216.5mm across all volumes!) -->
  <rect x="0" y="193.5" width="{spine_mm:.2f}" height="1.15" fill="#E6C667"/>
  <rect x="0" y="238.8" width="{spine_mm:.2f}" height="1.15" fill="#E6C667"/>
  <path d="M {cx:.2f},{216.5 - shield_ry:.2f}
           L {cx + shield_rx:.2f},{216.5 - shield_ry * 0.45:.2f}
           L {cx + shield_rx:.2f},{216.5 + shield_ry * 0.45:.2f}
           L {cx:.2f},{216.5 + shield_ry:.2f}
           L {cx - shield_rx:.2f},{216.5 + shield_ry * 0.45:.2f}
           L {cx - shield_rx:.2f},{216.5 - shield_ry * 0.45:.2f} Z"
        fill="url(#{svg_prefix}_medallionBg)" stroke="#E4C158" stroke-width="{stroke_outer}"/>
  <path d="M {cx:.2f},{216.5 - shield_ry + inner_dy:.2f}
           L {cx + shield_rx - inner_dx:.2f},{216.5 - shield_ry * 0.45 + inner_dy * 0.5:.2f}
           L {cx + shield_rx - inner_dx:.2f},{216.5 + shield_ry * 0.45 - inner_dy * 0.5:.2f}
           L {cx:.2f},{216.5 + shield_ry - inner_dy:.2f}
           L {cx - shield_rx + inner_dx:.2f},{216.5 + shield_ry * 0.45 - inner_dy * 0.5:.2f}
           L {cx - shield_rx + inner_dx:.2f},{216.5 - shield_ry * 0.45 + inner_dy * 0.5:.2f} Z"
        fill="none" stroke="#F5DF98" stroke-width="{stroke_inner}" opacity="0.88"/>

  <!-- FIXED BOTTOM DECORATIVE BAND (y = 267..283mm across all volumes — uniform gold!) -->
  <rect x="0" y="267.3" width="{spine_mm:.2f}" height="1.65" fill="#DFBB52"/>
  <rect x="0" y="267.3" width="{spine_mm:.2f}" height="0.42" fill="#FAF0C3" opacity="0.85"/>
  <rect x="0" y="281.3" width="{spine_mm:.2f}" height="1.65" fill="#DFBB52"/>
  <rect x="0" y="281.3" width="{spine_mm:.2f}" height="0.42" fill="#FAF0C3" opacity="0.85"/>
</svg>
"""

    if is_ultra_slim:
        title_block = f"""
    <div class="sp-title-vertical" style="width:{spine_mm:.2f}mm;">
      <div class="sp-v-main" style="font-size:11.5pt;">{esc(MAIN_TITLE_LINE1)} {esc(MAIN_TITLE_LINE2)}</div>
    </div>
"""
        top_txt = "الموسوعة"
        top_style = f"width:{spine_mm:.2f}mm;font-size:5.8pt;"
        badge_font = "9pt"
        author_block = (
            f'<div class="sp-author" style="width:{spine_mm:.2f}mm;font-size:4.7pt;line-height:1.35;'
            f'top:270.4mm;height:10mm;white-space:normal;">عبدالله أحمد<br>الحريتي</div>'
        )
    elif is_narrow:
        title_block = f"""
    <div class="sp-title-vertical" style="width:{spine_mm:.2f}mm;">
      <div class="sp-v-main">{esc(MAIN_TITLE_LINE1)} {esc(MAIN_TITLE_LINE2)}</div>
    </div>
"""
        top_txt = "الموسوعة"
        top_style = f"width:{spine_mm:.2f}mm;"
        badge_font = "14pt" if len(meta["spine_num"]) <= 2 else "9.5pt"
        author_block = f'<div class="sp-author" style="width:{spine_mm:.2f}mm;font-size:7.5pt;">{esc(AUTHOR_NAME)}</div>'
    else:
        t_size = min(24.0, max(12.5, spine_mm * 0.22))
        s_size = min(14.0, max(9.5, spine_mm * 0.14))
        title_block = f"""
    <div class="sp-title-horiz-wrap" style="left:3.5mm;width:{spine_mm - 7.0:.2f}mm;"><div class="sp-title-horiz-cell">
      <div class="sp-h-line1" style="font-size:{t_size:.1f}pt">{esc(MAIN_TITLE_LINE1)}</div>
      <div class="sp-h-line2" style="font-size:{t_size:.1f}pt">{esc(MAIN_TITLE_LINE2)}</div>
      <div class="sp-h-subj" style="font-size:{s_size:.1f}pt">{esc(meta["spine_short_subj"])}</div>
    </div></div>
"""
        top_txt = ENCYCLOPEDIA_HDR
        top_style = f"width:{spine_mm:.2f}mm;"
        auth_font = f"{min(12.0, max(8.5, spine_mm * 0.13)):.1f}pt"
        badge_font = "18pt" if len(meta["spine_num"]) <= 2 else "12pt"
        author_block = f'<div class="sp-author" style="width:{spine_mm:.2f}mm;font-size:{auth_font};">{esc(AUTHOR_NAME)}</div>'

    return f"""
<div class="spine-panel" style="width:{spine_mm:.2f}mm;">
  {spine_svg}
  <div class="sp-top-lbl" style="{top_style}">{esc(top_txt)}</div>
  {title_block}
  <div class="sp-shield-txt" style="width:{spine_mm:.2f}mm;font-size:{badge_font};">{esc(meta["spine_num"])}</div>
  {author_block}
</div>
"""


def build_print_spread_html(
    vol_num: int,
    interior_pages: int,
    paper_thickness_mm: float,
    custom_calligraphy: str | None,
) -> tuple[str, float, float, float]:
    """Build complete Print Spread PDF HTML (Arabic RTL: Left=Front, Center=Spine, Right=Back)
    for A4 (210x297mm) with 3mm bleed on all 4 sides + 10mm slug zone containing exact crop & spine-fold marks.
    """
    spine_mm = round((interior_pages / 2.0) * paper_thickness_mm, 2)
    trim_w = round(TRIM_W_MM + spine_mm + TRIM_W_MM, 2)
    trim_h = TRIM_H_MM
    bleed_w = round(trim_w + 2 * BLEED_MM, 2)
    bleed_h = round(trim_h + 2 * BLEED_MM, 2)
    sheet_w = round(bleed_w + 2 * SLUG_MM, 2)
    sheet_h = round(bleed_h + 2 * SLUG_MM, 2)

    x_bleed_l = SLUG_MM
    y_bleed_t = SLUG_MM
    x_trim_l = SLUG_MM + BLEED_MM
    x_trim_r = x_trim_l + trim_w
    y_trim_t = SLUG_MM + BLEED_MM
    y_trim_b = y_trim_t + trim_h
    x_fold1 = x_trim_l + TRIM_W_MM
    x_fold2 = x_fold1 + spine_mm

    mk_len = 5.5
    gap = 1.5
    crop_svg = f"""
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {sheet_w:.2f} {sheet_h:.2f}"
     width="{sheet_w:.2f}mm" height="{sheet_h:.2f}mm" class="marks-svg">
  <g stroke="#111111" stroke-width="0.25" fill="none">
    <line x1="{x_trim_l:.2f}" y1="{y_bleed_t - gap - mk_len:.2f}" x2="{x_trim_l:.2f}" y2="{y_bleed_t - gap:.2f}"/>
    <line x1="{x_bleed_l - gap - mk_len:.2f}" y1="{y_trim_t:.2f}" x2="{x_bleed_l - gap:.2f}" y2="{y_trim_t:.2f}"/>
    <line x1="{x_trim_r:.2f}" y1="{y_bleed_t - gap - mk_len:.2f}" x2="{x_trim_r:.2f}" y2="{y_bleed_t - gap:.2f}"/>
    <line x1="{x_bleed_l + bleed_w + gap:.2f}" y1="{y_trim_t:.2f}" x2="{x_bleed_l + bleed_w + gap + mk_len:.2f}" y2="{y_trim_t:.2f}"/>
    <line x1="{x_trim_l:.2f}" y1="{y_bleed_t + bleed_h + gap:.2f}" x2="{x_trim_l:.2f}" y2="{y_bleed_t + bleed_h + gap + mk_len:.2f}"/>
    <line x1="{x_bleed_l - gap - mk_len:.2f}" y1="{y_trim_b:.2f}" x2="{x_bleed_l - gap:.2f}" y2="{y_trim_b:.2f}"/>
    <line x1="{x_trim_r:.2f}" y1="{y_bleed_t + bleed_h + gap:.2f}" x2="{x_trim_r:.2f}" y2="{y_bleed_t + bleed_h + gap + mk_len:.2f}"/>
    <line x1="{x_bleed_l + bleed_w + gap:.2f}" y1="{y_trim_b:.2f}" x2="{x_bleed_l + bleed_w + gap + mk_len:.2f}" y2="{y_trim_b:.2f}"/>
  </g>
  <g stroke="#800020" stroke-width="0.3" stroke-dasharray="1.2,0.8" fill="none">
    <line x1="{x_fold1:.2f}" y1="{y_bleed_t - gap - mk_len:.2f}" x2="{x_fold1:.2f}" y2="{y_bleed_t - gap:.2f}"/>
    <line x1="{x_fold2:.2f}" y1="{y_bleed_t - gap - mk_len:.2f}" x2="{x_fold2:.2f}" y2="{y_bleed_t - gap:.2f}"/>
    <line x1="{x_fold1:.2f}" y1="{y_bleed_t + bleed_h + gap:.2f}" x2="{x_fold1:.2f}" y2="{y_bleed_t + bleed_h + gap + mk_len:.2f}"/>
    <line x1="{x_fold2:.2f}" y1="{y_bleed_t + bleed_h + gap:.2f}" x2="{x_fold2:.2f}" y2="{y_bleed_t + bleed_h + gap + mk_len:.2f}"/>
  </g>
</svg>
"""

    meta = VOLUME_COVER_META[vol_num]
    slug_info = (
        f"{meta['badge_title']} — المقاس الصافي: {to_ar_decimal(f'{trim_w:.1f}')} × ٢٩٧ مم (A4) "
        f"| الكعب: {to_ar_decimal(f'{spine_mm:.2f}')} مم ({to_ar_decimal(interior_pages)} صفحة × {to_ar_decimal(paper_thickness_mm)} مم) "
        f"| هامش القص: ٣ مم"
    )

    front_html = build_front_panel_inner_html(vol_num, custom_calligraphy, svg_prefix=f"sf{vol_num}")
    spine_html = build_spine_html(vol_num, spine_mm, svg_prefix=f"ss{vol_num}")
    back_html = build_back_panel_inner_html(vol_num, svg_prefix=f"sb{vol_num}")

    html_str = f"""<!DOCTYPE html>
<html lang="ar" dir="ltr"><head><meta charset="utf-8">
<style>
{get_cover_font_css()}
@page {{
  size: {sheet_w:.2f}mm {sheet_h:.2f}mm;
  margin: 0;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: {sheet_w:.2f}mm;
  height: {sheet_h:.2f}mm;
  position: relative;
  background: #ffffff;
  font-family: "CoverAmiri", "Amiri", serif;
}}
.bleed-box {{
  position: absolute;
  left: {x_bleed_l:.2f}mm;
  top: {y_bleed_t:.2f}mm;
  width: {bleed_w:.2f}mm;
  height: {bleed_h:.2f}mm;
  background: #35070F;
}}
/* Arabic RTL open flat cover: LEFT = Front Cover (210mm), CENTER = Spine, RIGHT = Back Cover (210mm) */
.trim-spread {{
  position: absolute;
  left: {x_trim_l:.2f}mm;
  top: {y_trim_t:.2f}mm;
  width: {trim_w:.2f}mm;
  height: {trim_h:.2f}mm;
  display: flex;
  flex-direction: row;
  direction: ltr;
}}
{get_front_panel_css()}

/* Back Cover Styles (A4 210x297mm) */
.back-panel {{
  position: relative;
  width: 210mm;
  height: 297mm;
  overflow: hidden;
  direction: rtl;
  font-family: "CoverAmiri", "Amiri", serif;
}}
.back-content {{
  position: absolute;
  top: 0;
  left: 0;
  width: 210mm;
  height: 297mm;
  direction: rtl;
  text-align: center;
}}
.bc-header {{
  position: absolute;
  top: 26mm;
  left: 22mm;
  width: 166mm;
  text-align: center;
}}
.bc-enc {{
  font-size: 14.8pt;
  font-weight: 700;
  color: #EBD07E;
  text-align: center;
}}
.bc-series {{
  font-family: "CoverThuluth", "CoverAmiri", serif;
  font-size: 24pt;
  color: #FFF4CC;
  line-height: 1.5;
  margin-top: 2.5mm;
  text-align: center;
}}
.bc-vol {{
  font-size: 16pt;
  font-weight: 700;
  color: #F5DF98;
  margin-top: 18mm;
  text-align: center;
}}
.bc-blurb-wrap {{
  position: absolute;
  top: 106mm;
  left: 24.5mm;
  width: 161mm;
}}
.bc-blurb-cell {{
  display: block;
}}
.bc-blurb-box {{
  padding: 10mm 9mm;
  border-top: 0.5mm solid rgba(212, 175, 55, 0.58);
  border-bottom: 0.5mm solid rgba(212, 175, 55, 0.58);
  background: rgba(34, 4, 10, 0.42);
}}
.bc-blurb {{
  font-size: 14.5pt;
  line-height: 1.85;
  color: #F8ECCF;
  text-align: justify;
  text-align-last: center;
}}
.bc-footer {{
  position: absolute;
  top: 248.5mm;
  left: 22mm;
  width: 166mm;
  text-align: center;
}}
.bc-foot-line {{
  font-size: 13pt;
  color: #EBD07E;
  text-align: center;
}}
.bc-foot-date {{
  font-size: 12.4pt;
  color: #D4AF37;
  margin-top: 1.2mm;
  text-align: center;
}}

/* Spine Styles (Fixed Y bands across all 8 A4 volumes — height 297mm) */
.spine-panel {{
  position: relative;
  height: 297mm;
  overflow: hidden;
  direction: rtl;
  font-family: "CoverAmiri", "Amiri", serif;
  text-align: center;
}}
.sp-top-lbl {{
  position: absolute;
  top: 17.8mm;
  left: 0;
  height: 8.5mm;
  line-height: 8.5mm;
  font-size: 9.5pt;
  font-weight: 700;
  color: #F5DF98;
  text-align: center;
  white-space: nowrap;
  overflow: hidden;
}}
.sp-title-horiz-wrap {{
  position: absolute;
  top: 82mm;
  text-align: center;
}}
.sp-title-horiz-cell {{
  display: block;
  text-align: center;
}}
.sp-h-line1, .sp-h-line2 {{
  font-family: "CoverThuluth", "CoverAmiri", serif;
  color: #FFF4CC;
  line-height: 1.5;
  text-align: center;
}}
.sp-h-subj {{
  font-family: "CoverAmiri", "Amiri", serif;
  font-weight: 700;
  color: #F5DF98;
  line-height: 1.5;
  margin-top: 6mm;
  padding-top: 4mm;
  border-top: 0.5mm solid rgba(232, 201, 116, 0.65);
  text-align: center;
}}
.sp-title-vertical {{
  position: absolute;
  top: 40mm;
  left: 0;
  height: 142mm;
  display: flex;
  align-items: center;
  justify-content: center;
  direction: ltr;
}}
.sp-v-main {{
  transform: rotate(90deg);
  white-space: nowrap;
  font-family: "CoverThuluth", "CoverAmiri", serif;
  font-size: 18pt;
  color: #FFF4CC;
  direction: rtl;
}}
.sp-shield-txt {{
  position: absolute;
  top: 201mm;
  left: 0;
  height: 31mm;
  line-height: 31mm;
  font-family: "CoverAmiri", "Amiri", serif;
  font-weight: 700;
  color: #FFF4CC;
  text-align: center;
}}
.sp-author {{
  position: absolute;
  top: 269.2mm;
  left: 0;
  height: 11.5mm;
  line-height: 11.5mm;
  font-weight: 700;
  color: #F5DF98;
  text-align: center;
  white-space: nowrap;
  overflow: hidden;
}}

.marks-svg {{
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}}
.slug-caption {{
  position: absolute;
  top: 2.2mm;
  left: {x_trim_l + 4:.2f}mm;
  width: {TRIM_W_MM - 8:.2f}mm;
  font-size: 6.8pt;
  color: #444444;
  direction: rtl;
  text-align: right;
}}
</style>
</head><body>
  <div class="bleed-box"></div>
  <div class="trim-spread">
    {front_html}
    {spine_html}
    {back_html}
  </div>
  {crop_svg}
  <div class="slug-caption">{esc(slug_info)}</div>
</body></html>"""
    return html_str, spine_mm, trim_w, sheet_w


def merge_cover_into_pdf(front_pdf_path: str, target_pdf_path: str) -> tuple[int, float]:
    """Idempotently prepend A4 (210x297mm) Front Cover PDF as Page 1 without altering any interior page,
    keeping interior PageLabels aligned with printed page numbers (1, 2, 3...).
    """
    cov_reader = pypdf.PdfReader(front_pdf_path)
    tgt_reader = pypdf.PdfReader(target_pdf_path)

    already_merged = (tgt_reader.metadata or {}).get("/TatawwurOuterCover") == "1"
    start_idx = 1 if already_merged else 0

    writer = pypdf.PdfWriter()
    writer.add_page(cov_reader.pages[0])
    # Append all interior pages intact (preserves mediabox, text, fonts, odd/even headers!)
    writer.append(tgt_reader, pages=(start_idx, len(tgt_reader.pages)))

    # Set PageLabels: page 0 = "Cover", page 1+ = decimal starting at 1 (matches printed numbers!)
    nums = ArrayObject([
        NumberObject(0),
        DictionaryObject({NameObject("/P"): TextStringObject("Cover")}),
        NumberObject(1),
        DictionaryObject({NameObject("/S"): NameObject("/D"), NameObject("/St"): NumberObject(1)}),
    ])
    writer._root_object[NameObject("/PageLabels")] = DictionaryObject({NameObject("/Nums"): nums})
    writer._root_object[NameObject("/PageLayout")] = NameObject("/TwoPageRight")
    writer.add_metadata({"/TatawwurOuterCover": "1"})

    tmp_path = target_pdf_path + ".tmp_merge.pdf"
    with open(tmp_path, "wb") as f:
        writer.write(f)
    os.replace(tmp_path, target_pdf_path)

    final_pages = len(writer.pages)
    final_mb = round(os.path.getsize(target_pdf_path) / (1024 * 1024), 2)
    return final_pages, final_mb


def merge_cover_into_docx(front_png_path: str, target_docx_path: str) -> float:
    """Idempotently prepend full-bleed A4 (21.0x29.7cm) Front Cover page as independent Section 0
    (zero margins, zero header/footer, zero unintended blank page) to target DOCX.
    """
    doc = Document(target_docx_path)
    body = doc.element.body

    if len(body) > 0:
        first_xml = body[0].xml
        if "TatawwurOuterCoverImg" in first_xml:
            body.remove(body[0])

    rId, _image_obj = doc.part.get_or_add_image(front_png_path)

    # Exact A4 (21.0 x 29.7 cm) in EMUs (1 cm = 360,000 EMU)
    cx_emu = int(21.0 * 360000)
    cy_emu = int(29.7 * 360000)
    # 21.0 cm = 11906 twips, 29.7 cm = 16838 twips
    w_tw = 11906
    h_tw = 16838

    # Build a single self-contained cover paragraph holding BOTH:
    # 1) Full-page anchored image at page (0,0) -> never pushes overflow blank page!
    # 2) <w:sectPr> with 0 margins & nextPage break -> jumps directly to inner cover!
    cover_p_xml = f"""
<w:p {nsdecls("w", "r", "wp", "a", "pic")}>
  <w:pPr>
    <w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>
    <w:sectPr>
      <w:type w:val="nextPage"/>
      <w:pgSz w:w="{w_tw}" w:h="{h_tw}"/>
      <w:pgMar w:top="0" w:right="0" w:bottom="0" w:left="0" w:header="0" w:footer="0" w:gutter="0"/>
      <w:titlePg/>
    </w:sectPr>
  </w:pPr>
  <w:r>
    <w:drawing>
      <wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="251658240"
                 behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">
        <wp:simplePos x="0" y="0"/>
        <wp:positionH relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionH>
        <wp:positionV relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionV>
        <wp:extent cx="{cx_emu}" cy="{cy_emu}"/>
        <wp:effectExtent l="0" t="0" r="0" b="0"/>
        <wp:wrapNone/>
        <wp:docPr id="99901" name="TatawwurOuterCoverImg"/>
        <wp:cNvGraphicFramePr>
          <a:graphicFrameLocks noChangeAspect="1"/>
        </wp:cNvGraphicFramePr>
        <a:graphic>
          <a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">
            <pic:pic>
              <pic:nvPicPr>
                <pic:cNvPr id="99902" name="TatawwurOuterCoverImg"/>
                <pic:cNvPicPr/>
              </pic:nvPicPr>
              <pic:blipFill>
                <a:blip r:embed="{rId}"/>
                <a:stretch><a:fillRect/></a:stretch>
              </pic:blipFill>
              <pic:spPr>
                <a:xfrm>
                  <a:off x="0" y="0"/>
                  <a:ext cx="{cx_emu}" cy="{cy_emu}"/>
                </a:xfrm>
                <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
              </pic:spPr>
            </pic:pic>
          </a:graphicData>
        </a:graphic>
      </wp:anchor>
    </w:drawing>
  </w:r>
</w:p>
"""
    cover_p = parse_xml(cover_p_xml)
    body.insert(0, cover_p)

    # Ensure inner Section 1 (now sections[1]) explicitly keeps its own header/footer unlinked
    if len(doc.sections) >= 2:
        sec_cov = doc.sections[0]
        sec_cov.different_first_page_header_footer = True
        sec_inner = doc.sections[1]
        sec_inner.header.is_linked_to_previous = False
        sec_inner.even_page_header.is_linked_to_previous = False
        sec_inner.first_page_header.is_linked_to_previous = False

    tmp_path = target_docx_path + ".tmp_merge.docx"
    doc.save(tmp_path)
    os.replace(tmp_path, target_docx_path)
    return round(os.path.getsize(target_docx_path) / (1024 * 1024), 2)


def render_pdf_to_png(pdf_path: str, out_png_path: str, dpi: int = 300, page_num: int = 1) -> None:
    """Render a single page of a PDF to PNG using PyMuPDF (no external poppler required)."""
    import fitz
    doc = fitz.open(pdf_path)
    try:
        pg = doc[max(0, page_num - 1)]
        pix = pg.get_pixmap(dpi=dpi, alpha=False)
        pix.save(out_png_path)
    finally:
        doc.close()


def build_previews(results: list[dict]) -> None:
    """Create composite visual preview sheets in tatawwur_covers/previews/:
    1. all_front_covers_grid.png (RTL grid of all front covers in exact A4 aspect ratio)
    2. all_spines_shelf_preview.png (library-shelf alignment lineup of all spines)
    3. sample_print_spread_vol1.png & sample_print_spread_index.png (full spreads with bleed & marks)
    """
    os.makedirs(PREVIEWS_DIR, exist_ok=True)
    n_vols = len(results)

    # 1. Composite grid of all available front covers (RTL reading order: right-to-left per row!)
    if n_vols >= 2:
        thumb_w, thumb_h = 460, int(round(460 * TRIM_H_MM / TRIM_W_MM))
        cols = 4 if n_vols >= 8 else min(4, n_vols)
        rows = (n_vols + cols - 1) // cols
        pad = 32
        canvas_w = cols * thumb_w + (cols + 1) * pad
        canvas_h = rows * thumb_h + (rows + 1) * pad
        grid = Image.new("RGB", (canvas_w, canvas_h), (242, 237, 232))

        for idx, rec in enumerate(results):
            img = Image.open(rec["front_png"]).convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
            r = idx // cols
            # RTL column placement: first volume on the RIGHT!
            c = (cols - 1) - (idx % cols)
            x = pad + c * (thumb_w + pad)
            y = pad + r * (thumb_h + pad)
            shadow = Image.new("RGB", (thumb_w + 10, thumb_h + 10), (195, 188, 182))
            grid.paste(shadow, (x - 2, y + 4))
            grid.paste(img, (x, y))

        grid_path = os.path.join(PREVIEWS_DIR, "all_front_covers_grid.png")
        grid.save(grid_path, optimize=True)
        print(f"Saved preview grid ({n_vols} covers): {grid_path}", flush=True)

    # 2. Sample full print spreads (first content vol + final index vol)
    for idx_i, rec in enumerate(results):
        if idx_i == 0 or idx_i == len(results) - 1:
            out_sp = os.path.join(PREVIEWS_DIR, f"sample_print_spread_vol{rec['vol']}.png")
            render_pdf_to_png(rec["spread_pdf"], out_sp, dpi=140, page_num=1)
            print(f"Saved spread preview: {out_sp}", flush=True)

    # 3. Library-shelf spine alignment preview across all generated volumes
    if n_vols >= 2:
        spine_crops = []
        dpi_sp = 110
        mm_to_px = dpi_sp / 25.4
        for rec in results:
            tmp_sp = os.path.join(PREVIEWS_DIR, f"_tmp_sp_{rec['vol']}.png")
            render_pdf_to_png(rec["spread_pdf"], tmp_sp, dpi=dpi_sp, page_num=1)
            im = Image.open(tmp_sp).convert("RGB")
            x1 = int((SLUG_MM + BLEED_MM + TRIM_W_MM) * mm_to_px)
            x2 = int((SLUG_MM + BLEED_MM + TRIM_W_MM + rec["spine_mm"]) * mm_to_px)
            y1 = int((SLUG_MM + BLEED_MM) * mm_to_px)
            y2 = int((SLUG_MM + BLEED_MM + TRIM_H_MM) * mm_to_px)
            crop = im.crop((x1, y1, x2, y2))
            spine_crops.append(crop)
            os.remove(tmp_sp)

        gap_px = 6
        pad_px = 36
        h_max = max(c.height for c in spine_crops)
        w_tot = sum(c.width for c in spine_crops) + gap_px * (len(spine_crops) - 1) + 2 * pad_px
        shelf = Image.new("RGB", (w_tot, h_max + 2 * pad_px), (240, 235, 229))
        cur_x = w_tot - pad_px
        for crop in spine_crops:
            cur_x -= crop.width
            shelf.paste(crop, (cur_x, pad_px))
            cur_x -= gap_px
        shelf_path = os.path.join(PREVIEWS_DIR, "all_spines_shelf_preview.png")
        shelf.save(shelf_path, optimize=True)
        print(f"Saved {n_vols}-spine shelf lineup: {shelf_path}", flush=True)


WEB_THUMBS_DIR = os.path.join(ASSETS_COVERS_DIR, "tatawwur")


def export_web_thumbnail(front_png_path: str, vol_num: int) -> tuple[str, str, float, float]:
    """Generate lightweight 480x678 (A4 ratio) WebP (<90 KB) and PNG fallback in assets/covers/tatawwur/."""
    os.makedirs(WEB_THUMBS_DIR, exist_ok=True)
    webp_path = os.path.join(WEB_THUMBS_DIR, f"vol_{vol_num}.webp")
    png_path = os.path.join(WEB_THUMBS_DIR, f"vol_{vol_num}.png")
    im = Image.open(front_png_path).convert("RGB").resize((480, 678), Image.Resampling.LANCZOS)
    for q in (84, 78, 72, 66):
        im.save(webp_path, format="WEBP", quality=q, method=6)
        if os.path.getsize(webp_path) <= 88 * 1024:
            break
    im.quantize(colors=256, method=Image.Quantize.MEDIANCUT).save(png_path, format="PNG", optimize=True)
    return (
        webp_path,
        png_path,
        round(os.path.getsize(webp_path) / 1024, 1),
        round(os.path.getsize(png_path) / 1024, 1),
    )


def load_dynamic_cover_specs() -> list[dict]:
    """Load specs from printed_volumes_plan.json if present and populate VOLUME_COVER_META dynamically."""
    plan = load_printed_plan()
    if not plan or not plan.get("volumes"):
        return VOL_SPECS + [VOL8_SPEC]

    VOLUME_COVER_META.clear()
    specs = []
    for v in plan["volumes"]:
        vn = int(v["vol"])
        if v.get("is_index_volume"):
            scope = "٦ كشافات علمية محققة — الفهرس التفصيلي [١]–[٨١٠] والثبت العام"
        elif "issue_start" in v and "issue_end" in v:
            scope = f"المسائل [{to_ar_num(v['issue_start'])}]–[{to_ar_num(v['issue_end'])}] — {to_ar_num(v['issue_count'])} مسألة"
        else:
            scope = f"المسائل ({to_ar_num(v['parent_start'])}–{to_ar_num(v['parent_end'])}) — {to_ar_num(v['sub_count'])} مسألة جزئية"
        VOLUME_COVER_META[vn] = {
            "badge_title": v["vol_label"],
            "subject": v["subject"],
            "scope": scope,
            "spine_num": v.get("spine_num", to_ar_num(vn)),
            "spine_short_subj": v.get("spine_short_subj", v["subject"]),
            "back_blurb": v.get("back_blurb", ""),
        }
        specs.append({
            "vol": vn,
            "title": v["title"],
            "base_name": v["base_name"],
        })
    return specs


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate royal burgundy & gold A4 covers for all balanced Tatawwur volumes.")
    parser.add_argument("--vols", nargs="*", type=int, help="Optional subset of volumes")
    parser.add_argument("--paper-thickness-mm", type=float, default=0.105, help="Single sheet thickness in mm (default: 0.105 for 80gsm chamois)")
    parser.add_argument("--custom-calligraphy", default=None, help="Optional path to custom SVG or transparent PNG for main title")
    parser.add_argument("--no-merge", action="store_true", help="Generate covers & spreads only without merging into PDF/DOCX")
    parser.add_argument("--pdf-only", action="store_true", help="Merge covers into PDFs only (do not touch tatawwur_docx/)")
    args = parser.parse_args()

    os.makedirs(ASSETS_COVERS_DIR, exist_ok=True)
    os.makedirs(WEB_THUMBS_DIR, exist_ok=True)
    os.makedirs(FRONT_DIR, exist_ok=True)
    os.makedirs(SPREADS_DIR, exist_ok=True)
    os.makedirs(PREVIEWS_DIR, exist_ok=True)

    # Save reusable standalone SVG calligraphy asset in assets/covers/
    callig_asset = os.path.join(ASSETS_COVERS_DIR, "title_thuluth.svg")
    build_reusable_title_calligraphy_svg(callig_asset)

    all_specs = load_dynamic_cover_specs()
    target_specs = [s for s in all_specs if (not args.vols or s["vol"] in args.vols)]

    # Clean stale cover outputs on full regeneration
    if not args.vols:
        for folder, pat in (
            (FRONT_DIR, "*.pdf"), (FRONT_DIR, "*.png"),
            (SPREADS_DIR, "*.pdf"),
            (WEB_THUMBS_DIR, "*.webp"), (WEB_THUMBS_DIR, "*.png"),
        ):
            for fp in glob.glob(os.path.join(folder, pat)):
                os.remove(fp)

    results = []
    t0 = time.time()

    for spec in target_specs:
        vn = spec["vol"]
        base = spec["base_name"]
        target_pdf = os.path.join(PDF_DIR, base + ".pdf")
        target_docx = os.path.join(DOCX_DIR, base + ".docx")

        interior_pages = get_interior_page_count(target_pdf)

        # 1. Digital Front Cover (PDF A4 210x297mm + PNG 300 DPI)
        front_pdf = os.path.join(FRONT_DIR, f"cover_front_vol_{vn:02d}_{base}.pdf")
        front_png = os.path.join(FRONT_DIR, f"cover_front_vol_{vn:02d}_{base}.png")
        front_html = build_front_digital_html(vn, args.custom_calligraphy)
        weasyprint.HTML(string=front_html).write_pdf(front_pdf)
        render_pdf_to_png(front_pdf, front_png, dpi=300, page_num=1)

        # 1b. Lightweight 480x678 WebP (<90KB) + PNG web thumbnails in assets/covers/tatawwur/
        thumb_webp, thumb_png, thumb_webp_kb, thumb_png_kb = export_web_thumbnail(front_png, vn)

        # 2. Full Print Spread PDF (Front + Dynamic Spine + Back + 3mm Bleed + Crop/Fold Marks)
        spread_pdf = os.path.join(SPREADS_DIR, f"cover_spread_vol_{vn:02d}_{base}.pdf")
        spread_html, spine_mm, trim_w, sheet_w = build_print_spread_html(
            vn, interior_pages, args.paper_thickness_mm, args.custom_calligraphy
        )
        weasyprint.HTML(string=spread_html).write_pdf(spread_pdf)

        # 3. Safe Merge into PDF (and optionally DOCX)
        merged_pdf_pages = interior_pages + 1
        merged_pdf_mb = round(os.path.getsize(target_pdf) / (1024 * 1024), 2)
        merged_docx_mb = round(os.path.getsize(target_docx) / (1024 * 1024), 2) if (not args.pdf_only and os.path.exists(target_docx)) else 0.0
        if not args.no_merge:
            merged_pdf_pages, merged_pdf_mb = merge_cover_into_pdf(front_pdf, target_pdf)
            if not args.pdf_only and os.path.exists(target_docx):
                merged_docx_mb = merge_cover_into_docx(front_png, target_docx)

        rec = {
            "vol": vn,
            "title": spec["title"],
            "interior_pages": interior_pages,
            "merged_pdf_pages": merged_pdf_pages,
            "spine_mm": spine_mm,
            "trim_w_mm": trim_w,
            "sheet_w_mm": sheet_w,
            "front_pdf": front_pdf,
            "front_png": front_png,
            "spread_pdf": spread_pdf,
            "thumb_webp": os.path.relpath(thumb_webp, REPO_DIR),
            "thumb_png": os.path.relpath(thumb_png, REPO_DIR),
            "thumb_webp_kb": thumb_webp_kb,
            "thumb_png_kb": thumb_png_kb,
            "front_pdf_kb": round(os.path.getsize(front_pdf) / 1024, 1),
            "front_png_mb": round(os.path.getsize(front_png) / (1024 * 1024), 2),
            "spread_pdf_kb": round(os.path.getsize(spread_pdf) / 1024, 1),
            "merged_pdf_mb": merged_pdf_mb,
            "merged_docx_mb": merged_docx_mb,
        }
        results.append(rec)
        print(
            f"  [vol_{vn:02d}] interior={interior_pages:4d}p | spine={spine_mm:5.2f}mm | "
            f"thumb={thumb_webp_kb}KB(webp)/{thumb_png_kb}KB(png) | "
            f"merged_pdf={merged_pdf_mb}MB ({merged_pdf_pages}p)",
            flush=True,
        )

    build_previews(results)

    manifest_out = os.path.join(ASSETS_COVERS_DIR, "covers_manifest.json")
    with open(manifest_out, "w", encoding="utf-8") as f:
        json.dump(
            {
                "paper_thickness_mm": args.paper_thickness_mm,
                "bleed_mm": BLEED_MM,
                "trim_mm": [TRIM_W_MM, TRIM_H_MM],
                "custom_calligraphy": args.custom_calligraphy,
                "volumes": results,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    print(f"\nDONE in {time.time() - t0:.1f}s! Manifest saved to {manifest_out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
