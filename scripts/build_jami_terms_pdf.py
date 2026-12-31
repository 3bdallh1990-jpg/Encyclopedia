#!/usr/bin/env python3
r"""
Luxury Classical Arabic Print PDF Generator for:
  «الْجَامِعُ لِلْمُصْطَلَحَاتِ الأُصُولِيَّةِ»
  موسوعة الأصول الحنبلية — إعداد: عبد الله أحمد الحريتي

Design & Editorial Architecture (Publication Edition):
  1. Full-bleed 170 x 240 mm Royal Emerald + Antique Gold leather cover
     with balanced classical proportions (no oversized empty arch or competing bottom box):
       - assets/covers/jami_terms/cover_print.jpg  (2008x2835 px @ 300 DPI)
       - assets/covers/jami_terms/cover.webp       (680x960 px Retina web thumb)
       - assets/covers/jami_terms/cover.png        (680x960 px PNG fallback)
  2. Print-ready Classical Book PDF (17 x 24 cm Portrait, XeLaTeX + Amiri + TikZ + hyperref):
       - Single unified bottom-center page numbering matching PDF & index pages 100%
       - Generous top margin & non-clipping running header (no page number in header)
       - Structured Preface starting with Basmala -> «المقدمة» -> «أولاً: مصادر الكتاب» -> «ثانياً: منهج الكتاب»
       - Flowing classical scholarly book typography (no heavy nested web cards)
       - Real per-page RTL bottom-of-page footnotes (\footnote) citing exact sources & pages
       - All 485 pure Usul terms (10 core Babs = 427 terms + Concluding Shared Appendix = 58 terms)
       - PDF Bookmarks + Synonyms Index + Thematic Index + Alphabetical Index
"""

from __future__ import annotations

import html as html_lib
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import pymupdf
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
USUL_TERMS_JS = REPO_ROOT / "data" / "usul-terms-data.js"
JAMI_SUMMARY_JS = REPO_ROOT / "data" / "terms_jami_summary.js"
TERMS_SOURCES_JS = REPO_ROOT / "data" / "terms_sources.js"
COVER_DIR = REPO_ROOT / "assets" / "covers" / "jami_terms"
PDF_OUT_DIR = REPO_ROOT / "terms_pdf"
PDF_FILENAME = "al-jami-mustalahat.pdf"
PDF_OUT_PATH = PDF_OUT_DIR / PDF_FILENAME
MANIFEST_OUT_PATH = PDF_OUT_DIR / "manifest.json"

BOOK_TITLE_MAIN_VOC = "الْجَامِعُ لِلْمُصْطَلَحَاتِ الأُصُولِيَّةِ"
BOOK_TITLE_MAIN_LINE1_VOC = "الْجَامِعُ"
BOOK_TITLE_MAIN_LINE2_VOC = "لِلْمُصْطَلَحَاتِ"
BOOK_TITLE_MAIN_LINE3_VOC = "الأُصُولِيَّةِ"
BOOK_TITLE_PLAIN = "الجامع للمصطلحات الأصولية"
BOOK_SERIES = "موسوعة الأصول الحنبلية"
BOOK_SUBTITLE = "معجم محرّر لمصطلحات أصول الفقه"
BOOK_AUTHOR = "عبد الله أحمد الحريتي"
BOOK_DATE = "١٤٤٨ هـ — ٢٠٢٦ م"

AR_DIGIT_TABLE = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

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
    10: "الباب العاشر",
    11: "الملحق الختامي",
}

CATEGORY_DESCRIPTIONS = {
    "editorial": "يُعنى هذا الباب بتحرير الاصطلاحات المنهجية التي التزمها ابن النجار في خطبة «مختصر التحرير»، واصطلاحات التصحيح والترجيح وحكاية الروايات والأوجه في شروح المذهب الحنبلي الثلاثة: «التحبير»، و«شرح الكوكب المنير»، و«الذخر الحرير».",
    "muqaddimat": "يستوعب هذا الباب مبادئ علم أصول الفقه وتعريفه وموضوعه، وما يتصل بالمقدمة المنطقية الأصولية من مباحث الدليل والنظر والفكر والعلم والظن والشك والعقل والحدود والنسب بين الحقائق.",
    "lughawiyat": "يتناول هذا الباب المباحث اللغوية التأسيسية التي تنبني عليها دلالات النصوص الشرعية؛ من الوضع والاستعمال والحقيقة والمجاز والمشترك والمترادف والحروف والمعاني الإعرابية ذات الأثر الأصولي.",
    "ahkam_taklif": "يفصّل هذا الباب مصطلحات الحكم الشرعي التكليفي والوضعي؛ من الواجب والمندوب والمباح والمكروه والمحظور، والسبب والشرط والمانع والصحة والفساد والرخصة والعزيمة، وما يتصل بالمكلّف والأهلية وعوارضها.",
    "adillah_muttafaq": "يجمع هذا الباب المصطلحات الأصولية والحديثية المتصلة بالأدلة المتفق عليها: القرآن الكريم والقراءات، والسنة النبوية وأقسام الأخبار وطرق التحمل والأداء والجرح والتعديل، والإجماع وأنواعه ومستنده.",
    "amr_nahy": "يختص هذا الباب بمصطلحات الأمر والنهي؛ صيغهما ودلالاتهما ومقتضاهما في الفور والتراخي والتكرار والمرة، واقتضاء النهي الفساد، وما يتصل بهما من مباحث الطلب والكف.",
    "amm_takhsis": "يعرض هذا الباب مصطلحات العموم والخصوص؛ صيغ العموم وأحواله، والتخصيص بالمخصصات المتصلة كالاستثناء والشرط والصفة والغاية، والمخصصات المنفصلة من الحس والعقل والنص والقياس.",
    "dalalat_naskh": "يضم هذا الباب مصطلحات المطلق والمقيّد، والمجمل والمبيَّن، والظاهر والمؤوَّل، والمنطوق ودلالاته، ومفهوم الموافقة ومفهوم المخالفة وأنواعه، ثم مصطلحات النسخ وأقسامه وشروطه.",
    "qiyas_jadal": "يشمل هذا الباب مصطلحات القياس وأركانه وأقسامه، والعلة وشروطها ومسالك إثباتها، وقوادح العلة والاعتراضات الواردة عليها، وما يتصل بآداب الجدل والمناظرة الأصولية.",
    "istidlal_ijtihad": "يختتم هذا الباب مصطلحات المتن والشروح بمباحث الأدلة المختلف فيها كالاستصحاب والمصالح المرسلة والاستحسان وسدّ الذرائع وقول الصحابي، ثم مصطلحات الاجتهاد والتقليد والفتيا وترتيب الأدلة والتعارض والترجيح.",
    "appendix_shared": "ملحق علمي ختامي يضم المصطلحات الأصولية المشتركة التي اتفقت على إفرادها بمدخل تعريفي مستقل كتب المصطلحات الأصولية المعتمدة، ولم ترد ضمن مصطلحات متن «مختصر التحرير» الأصلية؛ حُرّرت على النسق المنهجي نفسه بالعناصر الثلاثة مع توثيق مصادرها في الحاشية وإحالتها إلى أقرب مسائل الشرح الكبير حيثما طابقت.",
}

BOOK_FOOTNOTE_NAMES = [
    ("shamil", "الشامل في حدود وتعريفات مصطلحات علم أصول الفقه للنملة"),
    ("sano", "معجم مصطلحات أصول الفقه لسانو"),
    ("nashaa", "المصطلحات الأصولية نشأتها وتسلسلها التاريخي"),
]

AR_LETTER_NAMES = {
    "أ": "حرف الألف",
    "ا": "حرف الألف",
    "ب": "حرف الباء",
    "ت": "حرف التاء",
    "ث": "حرف الثاء",
    "ج": "حرف الجيم",
    "ح": "حرف الحاء",
    "خ": "حرف الخاء",
    "د": "حرف الدال",
    "ذ": "حرف الذال",
    "ر": "حرف الراء",
    "ز": "حرف الزاي",
    "س": "حرف السين",
    "ش": "حرف الشين",
    "ص": "حرف الصاد",
    "ض": "حرف الضاد",
    "ط": "حرف الطاء",
    "ظ": "حرف الظاء",
    "ع": "حرف العين",
    "غ": "حرف الغين",
    "ف": "حرف الفاء",
    "ق": "حرف القاف",
    "ك": "حرف الكاف",
    "ل": "حرف اللام",
    "م": "حرف الميم",
    "ن": "حرف النون",
    "ه": "حرف الهاء",
    "و": "حرف الواو",
    "ي": "حرف الياء",
}

AR_ALPHA_RANK = {ch: idx for idx, ch in enumerate("ابتثجحخدذرزسشصضطظعغفقكلمنهوي")}
DIAC_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
FN_TOKEN_RE = re.compile(r"\[\[FN:[^\]]+\]\]")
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


def to_ar_num(n: int | str) -> str:
    return str(n).translate(AR_DIGIT_TABLE)


def strip_fn_tokens(text: str) -> str:
    return FN_TOKEN_RE.sub("", str(text or "")).strip()


def tex_esc(text: str) -> str:
    s = strip_fn_tokens(text)
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = s.replace("\u200f", "").replace("\u200e", "").replace("\ufeff", "")
    s = "".join(TEX_ESCAPE_MAP.get(ch, ch) for ch in s)
    s = s.translate(AR_DIGIT_TABLE)
    return s


def tex_inline(text: str) -> str:
    """Escape text and wrap Quranic ﴿...﴾ spans in Amiri Quran dark green."""
    s = tex_esc(text)
    s = re.sub(r"﴿([^﴿﴾]+)﴾", lambda m: r"\quran{﴿" + m.group(1) + r"﴾}", s)
    return s


def bookmark_esc(text: str) -> str:
    s = strip_fn_tokens(text)
    s = re.sub(r"\s+", " ", s).strip()
    s = s.replace("\\", "").replace("{", "(").replace("}", ")").replace("#", "").replace("%", "")
    return s.translate(AR_DIGIT_TABLE)


def alpha_sort_key(term: str) -> tuple[list[int], str]:
    clean = DIAC_RE.sub("", strip_fn_tokens(term))
    clean = re.sub(r"^[«»\"'\(\)\[\]\s]+", "", clean).strip()
    if clean.startswith("ال") and len(clean) > 3:
        clean = clean[2:]
    clean = clean.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    ranks = [AR_ALPHA_RANK.get(ch, 99) for ch in clean if ch in AR_ALPHA_RANK]
    return (ranks, clean)


def alpha_bucket_letter(term: str) -> str:
    clean = DIAC_RE.sub("", strip_fn_tokens(term))
    clean = re.sub(r"^[«»\"'\(\)\[\]\s]+", "", clean).strip()
    if clean.startswith("ال") and len(clean) > 3:
        clean = clean[2:]
    ch = clean[0] if clean else "أ"
    if ch in ("ا", "أ", "إ", "آ"):
        return "أ"
    if ch == "ة":
        return "ه"
    if ch == "ى":
        return "ي"
    return ch


def load_data() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    usul_src = USUL_TERMS_JS.read_text(encoding="utf-8")
    m = re.search(r"(?:window\.|const\s+)USUL_TERMS\s*=\s*", usul_src)
    if not m:
        raise RuntimeError(f"Could not locate USUL_TERMS in {USUL_TERMS_JS}")
    terms, _ = json.JSONDecoder().raw_decode(usul_src, m.end())

    aliases: dict[str, dict[str, Any]] = {}
    ma = re.search(r"(?:window\.|const\s+)USUL_TERM_ALIASES\s*=\s*", usul_src)
    if ma:
        aliases, _ = json.JSONDecoder().raw_decode(usul_src, ma.end())

    j_raw = JAMI_SUMMARY_JS.read_text(encoding="utf-8")
    j_data = json.loads(j_raw.split("window.TERMS_JAMI_SUMMARY_DATA = ", 1)[1].rstrip(";\n"))
    jami_terms: dict[str, dict[str, Any]] = j_data["terms"]

    s_raw = TERMS_SOURCES_JS.read_text(encoding="utf-8")
    s_data = json.loads(s_raw.split("window.TERMS_SOURCES_DATA = ", 1)[1].rstrip(";\n"))
    src_terms: dict[str, dict[str, Any]] = s_data["terms"]

    return terms, jami_terms, src_terms, aliases


# ---------------------------------------------------------------------------
# 1. Luxury Full-Bleed Leather Hardcover Art (170 x 240 mm, Balanced Classical)
# ---------------------------------------------------------------------------
def _corner_arabesque_paths() -> str:
    return """
      <g fill="none" stroke="#D9B65C" stroke-width="0.62" stroke-linecap="round" stroke-linejoin="round">
        <path d="M 0,0 L 14,0 L 14,3.0 C 8.5,3.0 3.0,8.5 3.0,14 L 0,14 Z" fill="#0B1C35" stroke="#DFC070" stroke-width="0.72"/>
        <path d="M 2.3,2.3 C 7.2,2.3 10.6,5.8 11.4,11.4 C 5.8,10.6 2.3,7.2 2.3,2.3 Z" fill="#C9A34E" fill-opacity="0.22" stroke="#E4C678" stroke-width="0.5"/>
        <path d="M 0.8,14 C 0.8,7.2 7.2,0.8 14,0.8" stroke="#EED488" stroke-width="0.45"/>
        <circle cx="5.2" cy="5.2" r="1.25" fill="#E4C678" stroke="none"/>
      </g>
    """


def _build_cover_svg_layer() -> str:
    """Contemporary deep royal-navy depth gradient full-bleed 170x240mm cover with refined gold geometry."""
    vw, vh = 170.0, 240.0
    cx = 85.0
    m = 9.0
    iw1 = vw - 2 * m
    ih1 = vh - 2 * m
    m2_off = 2.6
    iw2 = iw1 - 2 * m2_off
    ih2 = ih1 - 2 * m2_off

    c_paths = _corner_arabesque_paths()
    corners = f"""
      <g transform="translate({m},{m})">{c_paths}</g>
      <g transform="translate({vw - m},{m}) scale(-1,1)">{c_paths}</g>
      <g transform="translate({m},{vh - m}) scale(1,-1)">{c_paths}</g>
      <g transform="translate({vw - m},{vh - m}) scale(-1,-1)">{c_paths}</g>
    """

    def modern_divider(y: float, half_w: float = 46.0) -> str:
        return f"""
          <g transform="translate({cx}, {y})">
            <!-- Sleek outer gold hairlines -->
            <line x1="-{half_w}" y1="0" x2="-13.5" y2="0" stroke="#D8BC72" stroke-width="0.5" opacity="0.88"/>
            <line x1="13.5" y1="0" x2="{half_w}" y2="0" stroke="#D8BC72" stroke-width="0.5" opacity="0.88"/>
            <!-- Delicate flanking micro-bars -->
            <line x1="-22.0" y1="-0.85" x2="-14.5" y2="-0.85" stroke="#EAD28B" stroke-width="0.28" opacity="0.72"/>
            <line x1="-22.0" y1="0.85" x2="-14.5" y2="0.85" stroke="#EAD28B" stroke-width="0.28" opacity="0.72"/>
            <line x1="14.5" y1="-0.85" x2="22.0" y2="-0.85" stroke="#EAD28B" stroke-width="0.28" opacity="0.72"/>
            <line x1="14.5" y1="0.85" x2="22.0" y2="0.85" stroke="#EAD28B" stroke-width="0.28" opacity="0.72"/>
            <!-- Accent diamond dots -->
            <polygon points="-10.5,-1.05 -9.3,0 -10.5,1.05 -11.7,0" fill="#F2DC9B"/>
            <polygon points="10.5,-1.05 11.7,0 10.5,1.05 9.3,0" fill="#F2DC9B"/>
            <!-- Central 4-diamond filigree lattice -->
            <polygon points="0,-3.4 2.4,-1.4 0,0.6 -2.4,-1.4" fill="#E8CA78"/>
            <polygon points="0,-0.6 2.4,1.4 0,3.4 -2.4,1.4" fill="#E8CA78"/>
            <polygon points="-3.6,-1.4 -1.4,0 -3.6,1.4 -5.8,0" fill="#D5B259"/>
            <polygon points="3.6,-1.4 5.8,0 3.6,1.4 1.4,0" fill="#D5B259"/>
            <polygon points="0,-1.3 1.4,0 0,1.3 -1.4,0" fill="#0F233E"/>
            <circle cx="0" cy="0" r="0.55" fill="#F8E8B8"/>
          </g>
        """

    return f"""
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vw} {vh}" width="170mm" height="240mm" class="cover-bg-svg">
  <defs>
    <!-- Contemporary Royal Navy Depth Gradient -->
    <radialGradient id="navyDepthBg" cx="50%" cy="40%" r="76%" fx="50%" fy="36%">
      <stop offset="0%" stop-color="#19365E"/>
      <stop offset="42%" stop-color="#112645"/>
      <stop offset="78%" stop-color="#0B1A31"/>
      <stop offset="100%" stop-color="#071122"/>
    </radialGradient>
    <!-- Soft studio ambient halo behind title -->
    <radialGradient id="centerGlow" cx="50%" cy="44%" r="42%">
      <stop offset="0%" stop-color="#285085" stop-opacity="0.34"/>
      <stop offset="65%" stop-color="#132B4C" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#071122" stop-opacity="0"/>
    </radialGradient>
    <!-- Subtle outer charcoal vignette for modern depth -->
    <radialGradient id="edgeVignette" cx="50%" cy="48%" r="72%">
      <stop offset="0%" stop-color="#000000" stop-opacity="0"/>
      <stop offset="74%" stop-color="#040B16" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#02060E" stop-opacity="0.46"/>
    </radialGradient>
    <!-- Champagne metallic gold frame gradient -->
    <linearGradient id="goldDiag" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#F7E7B4"/>
      <stop offset="32%" stop-color="#D7B458"/>
      <stop offset="68%" stop-color="#B68F37"/>
      <stop offset="100%" stop-color="#EED68F"/>
    </linearGradient>
    <!-- Delicate low-contrast geometric 8-point star pattern -->
    <pattern id="navyGeometric" width="24" height="24" patternUnits="userSpaceOnUse">
      <g fill="none" stroke="#89AEDD" stroke-width="0.26" opacity="0.082">
        <polygon points="12,2.4 14.8,9.2 21.6,12 14.8,14.8 12,21.6 9.2,14.8 2.4,12 9.2,9.2"/>
        <polygon points="5.2,5.2 12,7.8 18.8,5.2 16.2,12 18.8,18.8 12,16.2 5.2,18.8 7.8,12"/>
        <path d="M0,12 L2.4,12 M21.6,12 L24,12 M12,0 L12,2.4 M12,21.6 L12,24"/>
        <circle cx="12" cy="12" r="2.0"/>
      </g>
    </pattern>
    <!-- Tactile fine-art matte grain -->
    <pattern id="matteGrain" width="6" height="6" patternUnits="userSpaceOnUse">
      <circle cx="1.2" cy="1.4" r="0.38" fill="#040B16" opacity="0.16"/>
      <circle cx="4.3" cy="2.1" r="0.32" fill="#2E5485" opacity="0.09"/>
      <circle cx="2.8" cy="4.6" r="0.36" fill="#040B16" opacity="0.14"/>
      <circle cx="5.2" cy="5.1" r="0.30" fill="#2E5485" opacity="0.08"/>
    </pattern>
  </defs>

  <!-- Full-bleed royal navy depth canvas -->
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#navyDepthBg)"/>
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#centerGlow)"/>
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#navyGeometric)"/>
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#matteGrain)"/>
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#edgeVignette)"/>

  <!-- Sleek double champagne-gold perimeter frame -->
  <rect x="{m}" y="{m}" width="{iw1}" height="{ih1}" fill="none" stroke="url(#goldDiag)" stroke-width="1.2"/>
  <rect x="{m + m2_off}" y="{m + m2_off}" width="{iw2}" height="{ih2}" fill="none" stroke="#C8A759" stroke-width="0.44" opacity="0.86"/>
  {corners}

  <!-- Subtle mid-border metallic gold diamonds -->
  <polygon points="{cx},{m - 1.25} {cx + 3.8},{m} {cx},{m + 1.25} {cx - 3.8},{m}" fill="#E8CA7A"/>
  <polygon points="{cx},{vh - m - 1.25} {cx + 3.8},{vh - m} {cx},{vh - m + 1.25} {cx - 3.8},{vh - m}" fill="#E8CA7A"/>
  <polygon points="{m - 1.15},{vh/2} {m},{vh/2 - 3.2} {m + 1.15},{vh/2} {m},{vh/2 + 3.2}" fill="#E8CA7A"/>
  <polygon points="{vw - m - 1.15},{vh/2} {vw - m},{vh/2 - 3.2} {vw - m + 1.15},{vh/2} {vw - m},{vh/2 + 3.2}" fill="#E8CA7A"/>

  <!-- Top series hairline flanks with refined diamonds -->
  <line x1="23.5" y1="29.0" x2="51.0" y2="29.0" stroke="#C9A85B" stroke-width="0.44" opacity="0.85"/>
  <line x1="119.0" y1="29.0" x2="146.5" y2="29.0" stroke="#C9A85B" stroke-width="0.44" opacity="0.85"/>
  <polygon points="53.6,27.9 54.8,29.0 53.6,30.1 52.4,29.0" fill="#F2DC9B"/>
  <polygon points="116.4,27.9 117.6,29.0 116.4,30.1 115.2,29.0" fill="#F2DC9B"/>

  <!-- Upper & lower contemporary filigree dividers framing the title stack & subtitle -->
  {modern_divider(56.5, 46.5)}
  {modern_divider(168.0, 46.5)}
</svg>
"""


def find_amiri_fonts() -> tuple[Path, Path]:
    candidates_reg = [
        Path("/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Regular.ttf"),
        Path("/usr/share/fonts/truetype/amiri/Amiri-Regular.ttf"),
    ]
    candidates_bold = [
        Path("/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Bold.ttf"),
        Path("/usr/share/fonts/truetype/amiri/Amiri-Bold.ttf"),
    ]
    reg = next((p for p in candidates_reg if p.is_file()), None)
    bold = next((p for p in candidates_bold if p.is_file()), None)
    if not reg or not bold:
        out = subprocess.check_output(["fc-list", ":file"], text=True)
        for ln in out.splitlines():
            p = Path(ln.split(":", 1)[0].strip())
            if p.name == "Amiri-Regular.ttf":
                reg = p
            elif p.name == "Amiri-Bold.ttf":
                bold = p
    if not reg or not bold:
        raise RuntimeError("Amiri fonts not found on system; install fonts-hosny-amiri.")
    return reg, bold


def generate_cover_assets(terms_count: int) -> Path:
    """Render full-bleed 170x240mm contemporary royal-navy cover via Playwright -> 300 DPI JPG + WebP + PNG."""
    from playwright.sync_api import sync_playwright

    COVER_DIR.mkdir(parents=True, exist_ok=True)
    amiri_reg, amiri_bold = find_amiri_fonts()
    svg_bg = _build_cover_svg_layer()

    rosette_svg = (
        '<svg class="sub-rosette" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">'
        '<g fill="none" stroke="#DFC072" stroke-width="1.25">'
        '<polygon points="12,2.5 14.8,9.2 21.5,12 14.8,14.8 12,21.5 9.2,14.8 2.5,12 9.2,9.2" fill="rgba(223,192,114,0.16)"/>'
        '<circle cx="12" cy="12" r="2.2" fill="#F2DC9B" stroke="none"/>'
        '</g></svg>'
    )

    cover_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8"/>
<style>
  @font-face {{
    font-family: 'AmiriCover';
    src: url('file://{amiri_reg}') format('truetype');
    font-weight: 400;
    font-style: normal;
  }}
  @font-face {{
    font-family: 'AmiriCover';
    src: url('file://{amiri_bold}') format('truetype');
    font-weight: 700;
    font-style: normal;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 170mm;
    height: 240mm;
    overflow: hidden;
    font-family: 'AmiriCover', 'Amiri', serif;
    direction: rtl;
    background: #0D1E35;
  }}
  .page {{
    position: relative;
    width: 170mm;
    height: 240mm;
    overflow: hidden;
  }}
  .cover-bg-svg {{
    position: absolute;
    top: 0; left: 0;
    width: 170mm; height: 240mm;
    display: block;
  }}
  .series-top {{
    position: absolute;
    top: 24.3mm; left: 0; width: 170mm;
    text-align: center;
    font-size: 13.4pt; font-weight: 700;
    color: #F0DA9A;
    letter-spacing: 0.25px;
    text-shadow: 0 0.3mm 0.8mm rgba(3, 9, 20, 0.55);
  }}
  .center-hero {{
    position: absolute;
    top: 61.5mm; left: 16mm; width: 138mm;
    text-align: center;
  }}
  .gold-title {{
    display: block;
    font-weight: 700;
    background: linear-gradient(180deg, #FCF3CE 0%, #E8C76E 48%, #C49A3B 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    filter: drop-shadow(0 0.75mm 1.45mm rgba(2, 7, 16, 0.76));
    padding: 1.8mm 2mm;
  }}
  .title-l1 {{
    font-size: 46pt;
    line-height: 1.28;
  }}
  .title-l2 {{
    font-size: 40pt;
    line-height: 1.34;
    margin-top: 1.6mm;
  }}
  .title-l3 {{
    font-size: 42pt;
    line-height: 1.34;
    margin-top: 1.0mm;
  }}
  .subtitle-row {{
    margin-top: 6.2mm;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 3.4mm;
  }}
  .sub-rosette {{
    flex: 0 0 auto;
    width: 4.8mm;
    height: 4.8mm;
    opacity: 0.92;
  }}
  .subtitle {{
    font-size: 14.5pt;
    font-weight: 700;
    line-height: 1.5;
    color: #F4EFE2;
    text-shadow: 0 0.35mm 0.9mm rgba(2, 7, 16, 0.6);
  }}
  .author-block {{
    position: absolute;
    top: 181.5mm; left: 18mm; width: 134mm;
    text-align: center;
  }}
  .author-line {{
    font-size: 17.5pt; font-weight: 700; color: #F7F2E6; line-height: 1.5;
    text-shadow: 0 0.4mm 0.9mm rgba(2, 7, 16, 0.65);
  }}
  .author-prefix {{
    font-size: 14.5pt; font-weight: 400; color: #DFC37A;
  }}
  .author-date {{
    margin-top: 7.0mm;
    font-size: 12pt; font-weight: 400; color: #C5A864; line-height: 1.4;
    letter-spacing: 0.4px;
  }}
</style>
</head>
<body>
  <div class="page">
    {svg_bg}
    <div class="series-top">{html_lib.escape(BOOK_SERIES)}</div>
    <div class="center-hero">
      <div class="gold-title title-l1">{html_lib.escape(BOOK_TITLE_MAIN_LINE1_VOC)}</div>
      <div class="gold-title title-l2">{html_lib.escape(BOOK_TITLE_MAIN_LINE2_VOC)}</div>
      <div class="gold-title title-l3">{html_lib.escape(BOOK_TITLE_MAIN_LINE3_VOC)}</div>
      <div class="subtitle-row">
        {rosette_svg}
        <div class="subtitle">{html_lib.escape(BOOK_SUBTITLE)}</div>
        {rosette_svg}
      </div>
    </div>
    <div class="author-block">
      <div class="author-line"><span class="author-prefix">إعداد: </span>{html_lib.escape(BOOK_AUTHOR)}</div>
      <div class="author-date">{html_lib.escape(BOOK_DATE)}</div>
    </div>
  </div>
</body>
</html>"""

    with tempfile.TemporaryDirectory() as tmpd:
        html_file = Path(tmpd) / "cover.html"
        pdf_file = Path(tmpd) / "cover.pdf"
        html_file.write_text(cover_html, encoding="utf-8")

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(f"file://{html_file}", wait_until="networkidle")
            page.evaluate("() => document.fonts.ready")
            page.pdf(
                path=str(pdf_file),
                width="170mm",
                height="240mm",
                margin={"top": "0mm", "right": "0mm", "bottom": "0mm", "left": "0mm"},
                print_background=True,
                prefer_css_page_size=True,
            )
            browser.close()

        doc = pymupdf.open(str(pdf_file))
        pix = doc[0].get_pixmap(dpi=300, alpha=False)
        im_full = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        doc.close()

    print_jpg = COVER_DIR / "cover_print.jpg"
    im_full.save(print_jpg, format="JPEG", quality=94, optimize=True, subsampling=0, dpi=(300, 300))

    im_web = im_full.resize((680, 960), Image.Resampling.LANCZOS)
    web_webp = COVER_DIR / "cover.webp"
    web_png = COVER_DIR / "cover.png"
    im_web.save(web_webp, format="WEBP", quality=88, method=6)
    im_web.save(web_png, format="PNG", optimize=True)

    print(
        f"✓ Cover generated: print={print_jpg.stat().st_size/1024:.0f} KB ({im_full.size[0]}x{im_full.size[1]}), "
        f"webp={web_webp.stat().st_size/1024:.0f} KB, png={web_png.stat().st_size/1024:.0f} KB"
    )
    return print_jpg


# ---------------------------------------------------------------------------
# 2. XeLaTeX Classical Arabic Book Generator (17 x 24 cm Portrait)
# ---------------------------------------------------------------------------
def build_tex_preamble(pdf_title: str, running_title: str) -> str:
    return rf"""\documentclass[12pt,twoside]{{book}}
\XeTeXgenerateactualtext=1

\usepackage[
  paperwidth=17cm,
  paperheight=24cm,
  top=2.75cm,
  bottom=2.45cm,
  right=1.85cm,
  left=1.85cm,
  headheight=1.1cm,
  headsep=0.48cm,
  footskip=1.05cm
]{{geometry}}

\usepackage{{xcolor}}
\usepackage{{graphicx}}
\usepackage{{tikz}}
\usepackage{{fancyhdr}}
\usepackage{{needspace}}
\usepackage{{multicol}}
\usepackage{{perpage}}
\MakePerPage{{footnote}}
\usepackage[many]{{tcolorbox}}
\usepackage[
  unicode,
  hidelinks,
  bookmarks=true,
  bookmarksnumbered=false,
  bookmarksopen=true,
  bookmarksopenlevel=1,
  pdftitle={{{bookmark_esc(pdf_title)}}},
  pdfauthor={{{bookmark_esc(BOOK_AUTHOR)}}},
  pdfsubject={{موسوعة الأصول الحنبلية — {bookmark_esc(BOOK_TITLE_PLAIN)}}}
]{{hyperref}}
\usepackage{{bookmark}}

% Heritage palette
\definecolor{{burgundy}}{{HTML}}{{6B1426}}
\definecolor{{darkburgundy}}{{HTML}}{{5E1120}}
\definecolor{{emerald}}{{HTML}}{{163832}}
\definecolor{{distbg}}{{HTML}}{{F3F7F6}}
\definecolor{{gold}}{{HTML}}{{B88A2E}}
\definecolor{{darkgold}}{{HTML}}{{8A6620}}
\definecolor{{matnbg}}{{HTML}}{{FAF6F0}}
\definecolor{{termhdrbg}}{{HTML}}{{F7F1E8}}
\definecolor{{qurangreen}}{{HTML}}{{14532D}}
\definecolor{{inkblack}}{{HTML}}{{141414}}
\definecolor{{mutedgray}}{{HTML}}{{4A4A4A}}
\definecolor{{rulegray}}{{HTML}}{{D4C5B2}}

\usepackage{{polyglossia}}
\setdefaultlanguage[numerals=mashriq]{{arabic}}
\setotherlanguage{{english}}

\newfontfamily\arabicfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Amiri}}
\newfontfamily\matnfont[Script=Arabic,Scale=1.0,FakeBold=1.22,Color=5E1120,Mapping=arabicdigits]{{Amiri Bold}}
\newfontfamily\quranfont[Script=Arabic,Scale=1.0,Color=14532D,Mapping=arabicdigits]{{Amiri Quran}}
\newfontfamily\titlefont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Amiri Bold}}
\newfontfamily\hdrfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Amiri}}

\renewcommand{{\normalsize}}{{\fontsize{{13.2pt}}{{21.2pt}}\selectfont}}
\renewcommand{{\small}}{{\fontsize{{11.5pt}}{{18pt}}\selectfont}}
\renewcommand{{\footnotesize}}{{\fontsize{{10.0pt}}{{15.2pt}}\selectfont}}
\setlength{{\parindent}}{{0.42cm}}
\setlength{{\parskip}}{{2.2pt}}
\widowpenalty=500
\clubpenalty=500
\displaywidowpenalty=500
\raggedbottom
\emergencystretch=2.0em
\tolerance=1400

% Real RTL bottom-of-page footnotes: crisp right-aligned hairline + (١) marks
\setlength{{\skip\footins}}{{12pt plus 4pt minus 2pt}}
\setlength{{\footnotesep}}{{5pt}}
\makeatletter
\bidi@autofootnoterulefalse
\renewcommand{{\footnoterule}}{{%
  \kern -3pt
  \hbox to \columnwidth{{\beginL\hfill{{\color{{gold}}\rule{{4.6cm}}{{0.65pt}}}}\endL}}%
  \kern 4.5pt
}}
\renewcommand{{\@makefnmark}}{{\textsuperscript{{\textcolor{{burgundy}}{{\fontsize{{8.8pt}}{{10pt}}\selectfont(\@thefnmark)}}}}}}
\renewcommand{{\@makefntext}}[1]{{%
  \setRTL\noindent\textcolor{{burgundy}}{{\bfseries(\@thefnmark)}}\hspace{{4pt}}\textcolor{{mutedgray}}{{#1}}%
}}
\makeatother

% Clean Non-Clipping Running Header (NO page number in header)
\newcommand{{\currentbab}}{{}}
\newcommand{{\setbab}}[1]{{\gdef\currentbab{{#1}}}}
\newcommand{{\bookrunningtitle}}{{{tex_esc(running_title)}}}

\newcommand{{\oddheaderline}}{{%
  \begin{{tikzpicture}}[x=1cm,y=1cm,baseline=0pt]
    \draw[inkblack,line width=0.65pt] (0,0.04) -- (13.3,0.04);
    \draw[burgundy,line width=1.05pt] (0,-0.04) -- (13.3,-0.04);
    \node[anchor=south east,inner sep=0pt,text=burgundy] at (13.3,0.16) {{%
      \RL{{\hdrfont\bfseries\fontsize{{9.4pt}}{{12pt}}\selectfont\currentbab}}%
    }};
  \end{{tikzpicture}}%
}}

\newcommand{{\evenheaderline}}{{%
  \begin{{tikzpicture}}[x=1cm,y=1cm,baseline=0pt]
    \draw[inkblack,line width=0.65pt] (0,0.04) -- (13.3,0.04);
    \draw[burgundy,line width=1.05pt] (0,-0.04) -- (13.3,-0.04);
    \node[anchor=south west,inner sep=0pt,text=burgundy] at (0.0,0.16) {{%
      \RL{{\hdrfont\bfseries\fontsize{{9.4pt}}{{12pt}}\selectfont\bookrunningtitle}}%
    }};
  \end{{tikzpicture}}%
}}

% Single Unified Bottom-Center Page Number (matches PDF & Index 100%)
\newcommand{{\footerpagenum}}{{%
  \textcolor{{gold}}{{—}}\hspace{{5pt}}\textcolor{{burgundy}}{{\hdrfont\bfseries\fontsize{{10.5pt}}{{13pt}}\selectfont\thepage}}\hspace{{5pt}}\textcolor{{gold}}{{—}}%
}}

\pagestyle{{fancy}}
\fancyhf{{}}
\renewcommand{{\headrulewidth}}{{0pt}}
\renewcommand{{\footrulewidth}}{{0pt}}
\fancyhead[CO]{{\oddheaderline}}
\fancyhead[CE]{{\evenheaderline}}
\fancyfoot[C]{{\footerpagenum}}

\newcommand{{\safeneedspace}}[1]{{%
  \par
  \ifdim\pagegoal<\maxdimen
    \ifdim\pagetotal>2.2cm
      \ifdim\dimexpr\pagegoal-\pagetotal\relax>0pt
        \ifdim\dimexpr\pagegoal-\pagetotal\relax<#1\relax
          \newpage
        \fi
      \fi
    \fi
  \fi
}}

\newcommand{{\quran}}[1]{{{{\quranfont #1}}}}

% Classical Term Heading Strip (\safeneedspace is invoked BEFORE \phantomsection\label\pdfbookmark)
\newcommand{{\termheading}}[2]{{%
  \par\vspace{{6pt}}%
  \noindent\colorbox{{termhdrbg}}{{\makebox[\dimexpr\linewidth-2\fboxsep\relax][r]{{%
    \hspace{{3pt}}\textcolor{{darkgold}}{{\bfseries\fontsize{{12.2pt}}{{18pt}}\selectfont [#1]}}\hspace{{5pt}}%
    \textcolor{{burgundy}}{{\titlefont\fontsize{{14.5pt}}{{21pt}}\selectfont #2}}%
  }}}}\par\nobreak\vspace{{1.5pt}}%
  {{\color{{gold!80!rulegray}}\hrule height 0.75pt}}\par\nobreak\vspace{{5pt}}%
}}

% Refined Matn Quote Accent (vertical bar only — no heavy box)
\newtcolorbox{{matnquotebox}}{{
  enhanced,
  breakable,
  colback=matnbg,
  colframe=matnbg,
  colupper=darkburgundy,
  boxrule=0pt,
  borderline east={{2.5pt}}{{0pt}}{{burgundy!85}},
  left=3mm, right=3.2mm, top=4pt, bottom=4pt,
  before skip=2pt, after skip=4pt,
  before upper={{\setRTL\setlength{{\parindent}}{{0pt}}\setlength{{\parskip}}{{2pt}}}},
  fontupper=\fontsize{{13pt}}{{20.5pt}}\selectfont
}}

% Refined Distinction Callout Box (تحرير الفرق الدقيق)
\newtcolorbox{{distinctionbox}}{{
  enhanced,
  breakable,
  colback=distbg,
  colframe=rulegray!70,
  colupper=inkblack,
  boxrule=0.35pt,
  borderline east={{2.4pt}}{{0pt}}{{emerald}},
  left=3mm, right=3.2mm, top=4pt, bottom=4pt,
  before skip=3pt, after skip=4.5pt,
  before upper={{\setRTL\setlength{{\parindent}}{{0pt}}\setlength{{\parskip}}{{2pt}}}},
  fontupper=\fontsize{{12.2pt}}{{19.2pt}}\selectfont
}}

% Clean inline section subheadings for classical book body (4.2 baselineskip prevents near-orphans)
\newcommand{{\jamisechdr}}[2]{{%
  \safeneedspace{{4.2\baselineskip}}%
  \par\vspace{{3.5pt}}%
  \noindent\textcolor{{burgundy}}{{\bfseries\fontsize{{12.8pt}}{{19.5pt}}\selectfont\mbox{{#1}}\mbox{{.}}\hspace{{4pt}}#2}}\par\nobreak\vspace{{1.5pt}}%
}}

% Bab Intro Box
\newtcolorbox{{babintrobox}}{{
  enhanced,
  breakable,
  colback=matnbg,
  colframe=rulegray,
  boxrule=0.4pt,
  borderline east={{2.6pt}}{{0pt}}{{gold}},
  left=3.5mm, right=3.5mm, top=5.5pt, bottom=5.5pt,
  before skip=4pt, after skip=8pt,
  before upper={{\setRTL\setlength{{\parindent}}{{0.4cm}}\setlength{{\parskip}}{{3pt}}}},
  fontupper=\color{{inkblack}}\fontsize{{13pt}}{{20.8pt}}\selectfont
}}

% Ornamental Divider between terms
\newcommand{{\termdivider}}{{%
  \par
  \ifdim\pagegoal<\maxdimen
    \ifdim\pagetotal>2.2cm
      \ifdim\dimexpr\pagegoal-\pagetotal\relax>3.0cm
        \vspace{{5pt}}\begin{{center}}%
          \begin{{tikzpicture}}[x=1cm,y=1cm]
            \draw[gold,line width=0.48pt] (-1.9,0) -- (-0.42,0);
            \draw[gold,line width=0.48pt] (0.42,0) -- (1.9,0);
            \foreach \dx in {{-0.22,0,0.22}} {{
              \fill[gold] (\dx,0.065) -- (\dx+0.065,0) -- (\dx,-0.065) -- (\dx-0.065,0) -- cycle;
            }}
          \end{{tikzpicture}}%
        \end{{center}}\vspace{{4pt}}%
      \fi
    \fi
  \fi
}}

% Dotted leader line for Thematic & Alphabetical Indexes (100% prose, zero tables)
\newcommand{{\idxentry}}[3]{{%
  {{\interlinepenalty=10000\clubpenalty=10000\widowpenalty=10000\noindent\hyperref[#1]{{\color{{inkblack}}#2}}\nobreak\hspace{{4pt}}\textcolor{{rulegray}}{{\dotfill}}\nobreak\hspace{{4pt}}\mbox{{\hyperref[#1]{{\textcolor{{burgundy}}{{\bfseries\pageref{{#1}}}}}}}}\par}}\vspace{{#3}}%
}}

\newcommand{{\synentry}}[4]{{%
  {{\interlinepenalty=10000\clubpenalty=10000\widowpenalty=10000\noindent\textbf{{\color{{inkblack}}#2}}\;\textcolor{{darkgold}}{{\LR{{$\leftarrow$}}}}\;\hyperref[#1]{{\textcolor{{burgundy}}{{انظر: #3}}\;\textcolor{{mutedgray}}{{[#4]}}}}\nobreak\hspace{{3pt}}\textcolor{{rulegray}}{{\dotfill}}\nobreak\hspace{{3pt}}\mbox{{\hyperref[#1]{{\textcolor{{burgundy}}{{\bfseries ص\;\pageref{{#1}}}}}}}}\par}}\vspace{{2pt}}%
}}

\newcommand{{\idxbabentry}}[2]{{%
  \safeneedspace{{3.2\baselineskip}}\par\vspace{{6pt}}%
  \noindent\hyperref[#1]{{\textcolor{{burgundy}}{{\bfseries\fontsize{{13pt}}{{19pt}}\selectfont #2}}}}\nobreak\hspace{{4pt}}\textcolor{{gold}}{{\dotfill}}\hspace{{4pt}}\hyperref[#1]{{\textcolor{{burgundy}}{{\bfseries\pageref{{#1}}}}}}\par\nobreak\vspace{{3pt}}%
}}

\newcommand{{\alphaletterhdr}}[1]{{%
  \safeneedspace{{4.5\baselineskip}}\par\vspace{{7pt}}%
  \noindent\colorbox{{termhdrbg}}{{\makebox[\dimexpr\linewidth-2\fboxsep\relax][r]{{\textcolor{{burgundy}}{{\bfseries\fontsize{{12.4pt}}{{18pt}}\selectfont #1}}}}}}\par\nobreak\vspace{{3pt}}%
}}
"""


def build_intro_tex(
    terms: list[dict[str, Any]],
    jami_terms: dict[str, dict[str, Any]],
    src_terms: dict[str, dict[str, Any]],
) -> list[str]:
    """Structured Preface with 100% dynamically computed counts matching index.html."""
    total_count = len(terms)
    core_count = sum(1 for t in terms if str(t.get("category")) != "appendix_shared")
    appendix_count = sum(1 for t in terms if str(t.get("category")) == "appendix_shared")
    sourced_count = sum(
        1
        for t in terms
        if str(t["id"]) in src_terms
        and any((src_terms[str(t["id"])].get(k) or {}).get("text") for k in ("shamil", "sano", "nashaa"))
    )
    unsourced_count = total_count - sourced_count
    syn_terms_count = sum(1 for t in terms if t.get("synonyms"))
    distinction_count = sum(1 for t in terms if (t.get("distinctionNote") or "").strip())

    opening_paras = [
        "الحمد لله الذي علّم بالقلم، وهدى أهل العلم إلى ضبط الحدود وتحرير المصطلحات وفهم مقاصد الشرع، والصلاة والسلام على نبينا محمد المبعوث بجوامع الكلم، وعلى آله وصحبه ومن تبعهم بإحسان إلى يوم الدين.",
        "أما بعد؛ فإن تحرير المصطلحات العلمية وضبط حدودها هو المفتاح الأول لإتقان كل فنّ، ولا سيما علم أصول الفقه الذي تنبني مسائله وأحكامه على دقة الدلالات وتمييز القيود والمحترزات. ومن هذا المنطلق يأتي هذا الكتاب الموسوم بـ«الجامع للمصطلحات الأصولية» ضمن إصدارات «موسوعة الأصول الحنبلية»، ليكون مرجعاً مصطلحياً محرّراً ومطبوعاً يجمع مصطلحات متن «مختصر التحرير» وشروحه وكتب المصطلحات الأصولية في صياغة علمية موجزة ومنضبطة.",
    ]
    sources_paras = [
        "قام هذا الكتاب في مادته العلمية على ثلاثة روافد أصولية متكاملة:",
        f"الأول: متن «مختصر التحرير في أصول الفقه» للإمام تقي الدين ابن النجار الفتوحي الحنبلي (ت ٩٧٢ هـ)، حيث جُردت مصطلحاته الأصولية واصطلاحات التصنيف والترجيح الواردة في خطبته وأبوابه جرداً استقرائياً محقّقاً بلغ ({to_ar_num(core_count)}) مصطلحاً بعد دمج المترادفات التامة وتنقيح التداخلات، مع إثبات نص المتن حيثما ورد تعريف المصطلح فيه.",
        f"الثاني: ثلاثة كتب متخصصة في المصطلحات الأصولية جُمعت مداخلها وقُورنت وحُرّر منها الملخص الموحّد لـ ({to_ar_num(sourced_count)}) مصطلحاً، وهي: «الشامل في حدود وتعريفات مصطلحات علم أصول الفقه» للأستاذ الدكتور عبد الكريم بن علي النملة، و«معجم مصطلحات أصول الفقه» للأستاذ الدكتور قطب مصطفى سانو، وكتاب «المصطلحات الأصولية: نشأتها وتسلسلها التاريخي»؛ كما استُخلص منها ({to_ar_num(appendix_count)}) مصطلحاً أصولياً مشتركاً أُفردت في الملحق الختامي للكتاب.",
        f"الثالث: «التحبير شرح التحرير» للقاضي علاء الدين المرداوي (ت ٨٨٥ هـ) وشروح «مختصر التحرير» التسعة المعتمدة في الموسوعة (شرح الكوكب المنير، والذخر الحرير، وشرح السعدي، وشرح العثيمين، وشرح الرحيلي، وشرح حمد الحمد، وشرح الحازمي، بالإضافة إلى التحبير وإتحاف ذوي البصائر)، وقد اعتُمدت هذه الشروح في تحرير المصطلحات الـ ({to_ar_num(unsourced_count)}) التي انفرد بها متن «مختصر التحرير» وخطبته ولم يُفرد لها مدخل مستقل في كتب المصطلحات الثلاثة.",
    ]
    method_paras = [
        f"انتظم الكتاب في ({to_ar_num(total_count)}) مصطلحاً أصولياً خالصاً موزّعةً على عشرة أبواب موضوعية تستوعب مصطلحات «مختصر التحرير» وشروحه ({to_ar_num(core_count)} مصطلحاً)، يبدأ أولها باصطلاحات التصنيف والترجيح، ثم المقدمات والمنطق الأصولي، والمباحث اللغوية، والأحكام التكليفية والوضعية، والأدلة المتفق عليها، والأمر والنهي، والعام والخاص، والمطلق والمجمل والظاهر والمفهوم والنسخ، والقياس والجدل، والاستدلال والاجتهاد والتقليد والتعارض والترجيح؛ ثم يُختم بملحق مستقل يضم «ملحق المصطلحات الأصولية المشتركة» ({to_ar_num(appendix_count)} مصطلحاً).",
        f"وسار التحرير في كل مصطلح على هيكل علمي ثابت ومطّرد: عنوان المصطلح المضبوط بالشكل التام ورقمه، ثم «المرادفات والألقاب الأصولية» في ({to_ar_num(syn_terms_count)}) مصطلحاً بنسبتها إلى مدارسها الأصولية، ثم «نصّ المصطلح في الكتاب» بلفظ متن «مختصر التحرير» متى وُجد، ثم «التوضيح» الموجز، ثم التحرير الموحّد في ثلاثة عناصر تقريرية مباشرة: أولاً: تعريف المصطلح لغةً واصطلاحاً مع وجه المناسبة، وثانياً: المعنى الإجمالي للمصطلح مع الأمثلة، وثالثاً: إطلاقات المصطلح على نسق واحد منضبط، مردَفاً بصندوق «تحرير الفرق الدقيق» عند التقارب المصطلحي ({to_ar_num(distinction_count)} موضعاً) والإحالات التبادلية «انظر أيضاً» بأرقام صفحاتها.",
        "وقد جُرّد صلب المتن من الإحالات الوصفية إلى الكتب ونُقل توثيق المصادر جميعاً إلى الحاشية السفلية أسفل كل صفحة بأرقام متتابعة، مع ذكر أرقام الصفحات في كتب المصطلحات الثلاثة، أو الإحالة إلى التحبير والشروح المعتمدة مع التنبيه على عدم إفراد مدخل له في الكتب الثلاثة؛ ثم يُختم المصطلح بإحالة داخلية موجزة إلى موضع مسألته في «الشرح الكبير على مختصر التحرير (الشرح الموحّد)» حيثما وافقت مسألةً في المتن.",
        "وذُيّل الكتاب في آخره بـ«كشّاف المرادفات والألقاب والإحالات الأصولية»، ثم بفهرس موضوعي مفصّل بحسب الأبواب العشرة والملحق الختامي، وبكشّاف هجائي شامل لجميع المصطلحات مرتّبةً على حروف المعجم بعد تجريد «ال» التعريف، مع فهارس إلكترونية جانبية تفاعلية لتيسير البحث والمراجعة.",
        "ونسأل الله تعالى أن يجعل هذا العمل خالصاً لوجهه الكريم، نافعاً لطلبة العلم والباحثين في أصول الفقه، وصلى الله وسلم على نبينا محمد وعلى آله وصحبه أجمعين.",
    ]

    out = [
        r"\clearpage",
        r"\setbab{المقدمة}",
        r"\phantomsection",
        r"\label{sec-intro}",
        r"\pdfbookmark[0]{المقدمة}{bm-intro}",
        r"\vspace*{0.15cm}",
        r"\begin{center}",
        r"  {\titlefont\fontsize{17.5pt}{26pt}\selectfont\textcolor{burgundy}{بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ}}",
        r"\end{center}",
        r"\vspace{0.55cm}",
    ]
    for p in opening_paras:
        out.append(tex_inline(p) + "\n")

    out.append(r"\safeneedspace{4\baselineskip}\par\vspace{6pt}")
    out.append(r"\noindent{\titlefont\fontsize{14.2pt}{21pt}\selectfont\textcolor{burgundy}{أولاً: مصادر الكتاب}}\par\nobreak\vspace{3pt}")
    for p in sources_paras:
        out.append(tex_inline(p) + "\n")

    out.append(r"\safeneedspace{4\baselineskip}\par\vspace{6pt}")
    out.append(r"\noindent{\titlefont\fontsize{14.2pt}{21pt}\selectfont\textcolor{burgundy}{ثانياً: منهج الكتاب}}\par\nobreak\vspace{3pt}")
    for p in method_paras:
        out.append(tex_inline(p) + "\n")

    out.extend([
        r"\vspace{0.45cm}",
        r"\begin{flushleft}",
        r"  {\fontsize{12.5pt}{19pt}\selectfont\textcolor{mutedgray}{إعداد}}\\",
        r"  {\titlefont\fontsize{14.5pt}{21pt}\selectfont\textcolor{burgundy}{" + tex_esc(BOOK_AUTHOR) + r"}}\\",
        r"  {\fontsize{11.5pt}{17pt}\selectfont\textcolor{darkgold}{" + tex_esc(BOOK_DATE) + r"}}",
        r"\end{flushleft}",
    ])
    return out


def build_bab_opener_tex(bab_num: int, cat_key: str, cat_label: str, cat_terms: list[dict]) -> list[str]:
    bab_ord = BAB_ORDINALS.get(bab_num, f"الباب {to_ar_num(bab_num)}")
    full_title = f"{bab_ord}: {cat_label}"
    desc = CATEGORY_DESCRIPTIONS.get(cat_key, "")
    sample_terms = " • ".join(strip_fn_tokens(t["term"]) for t in cat_terms[:10])
    if len(cat_terms) > 10:
        sample_terms += " ..."
    return [
        r"\clearpage",
        r"\newgeometry{top=2.2cm,bottom=2.2cm,left=2.1cm,right=2.1cm}",
        r"\thispagestyle{empty}",
        r"\setbab{" + tex_esc(full_title) + "}",
        r"\phantomsection",
        rf"\label{{bab-{bab_num}}}",
        rf"\pdfbookmark[0]{{{bookmark_esc(full_title)}}}{{bm-bab-{bab_num}}}",
        r"\begin{tikzpicture}[remember picture,overlay]",
        r"  \draw[burgundy,line width=2pt] ([xshift=1.35cm,yshift=1.35cm]current page.south west) rectangle ([xshift=-1.35cm,yshift=-1.35cm]current page.north east);",
        r"  \draw[gold,line width=0.9pt] ([xshift=1.52cm,yshift=1.52cm]current page.south west) rectangle ([xshift=-1.52cm,yshift=-1.52cm]current page.north east);",
        r"\end{tikzpicture}",
        r"\vspace*{1.6cm}",
        r"\begin{center}",
        r"  {\fontsize{14pt}{20pt}\selectfont\textcolor{darkgold}{\bfseries " + tex_esc(bab_ord) + r"}}\\[0.35cm]",
        r"  {\titlefont\fontsize{24pt}{36pt}\selectfont\textcolor{burgundy}{" + tex_esc(cat_label) + r"}}\\[0.45cm]",
        r"  \begin{tikzpicture}",
        r"    \draw[inkblack,line width=0.9pt] (0,0.065) -- (6.8,0.065);",
        r"    \draw[burgundy,line width=1.3pt] (0,-0.065) -- (6.8,-0.065);",
        r"  \end{tikzpicture}\\[0.55cm]",
        r"  {\fontsize{12.8pt}{20pt}\selectfont\textcolor{emerald}{\bfseries يضم " + tex_esc(f"{len(cat_terms)} مصطلحاً أصولياً") + r"}}",
        r"\end{center}",
        r"\vspace{0.55cm}",
        r"\begin{babintrobox}",
        tex_inline(desc),
        r"\end{babintrobox}",
        r"\vspace{0.35cm}",
        r"\noindent{\fontsize{11.5pt}{18.5pt}\selectfont\textcolor{mutedgray}{\bfseries من أبرز مصطلحات هذا الباب: } " + tex_inline(sample_terms) + r"}",
        r"\vfill",
        r"\clearpage",
        r"\restoregeometry",
    ]


def build_term_footnote(t: dict, src_row: dict[str, Any] | None) -> str:
    """Build real bottom-of-page footnote text documenting sources & exact pages."""
    if src_row:
        parts = []
        for bk, full_name in BOOK_FOOTNOTE_NAMES:
            if bk in src_row and src_row[bk].get("text"):
                pgs = (src_row[bk].get("pages") or "").strip()
                parts.append(f"{full_name} ({pgs})" if pgs else full_name)
        if parts:
            return "ينظر: " + "، و".join(parts) + "."

    # Authored from Tahbir & the 9 Shuruh (not in the 3 books)
    rels = [int(x) for x in (t.get("relatedIssues") or []) if str(x).isdigit()]
    src_obj = t.get("sources") or {}
    tahbir_ref = (src_obj.get("tahbir") or "").strip()
    issue_part = ""
    if len(rels) == 1:
        issue_part = f" عند المسألة رقم ({rels[0]})"
    elif len(rels) > 1:
        joined = "، ".join(str(x) for x in rels)
        issue_part = f" عند المسائل ({joined})"
    if tahbir_ref:
        return (
            f"ينظر: {tahbir_ref}، وشروح «مختصر التحرير» المعتمدة{issue_part}؛ "
            "ولم يُفرد له مدخل مستقل في كتب المصطلحات الثلاثة."
        )
    return (
        f"ينظر: التحبير شرح التحرير للمرداوي، وشروح «مختصر التحرير» المعتمدة{issue_part}؛ "
        "ولم يُفرد له مدخل مستقل في كتب المصطلحات الثلاثة."
    )


def format_usages_tex(usages_raw: str, footnote_tex: str) -> list[str]:
    """Render standardized Element 3 (single or multi-usage) cleanly as classical prose + attach footnote."""
    clean = strip_fn_tokens(usages_raw)
    lines = [ln.strip() for ln in clean.splitlines() if ln.strip()]
    out: list[str] = []
    label_re = re.compile(r"^(الإطلاق\s+(?:الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع)\s*:)\s*(.*)$")

    for i, ln in enumerate(lines):
        is_last = (i == len(lines) - 1)
        fn_suffix = rf"\footnote{{{tex_inline(footnote_tex)}}}" if is_last and footnote_tex else ""
        m = label_re.match(ln)
        if m:
            lbl, rest = m.group(1), m.group(2)
            out.append(
                r"\hspace*{0.35cm}\textcolor{burgundy}{\bfseries " + tex_esc(lbl) + r"} "
                + tex_inline(rest) + fn_suffix + r"\par\vspace{1.8pt}"
            )
        else:
            indent = r"\noindent " if i == 0 else r"\hspace*{0.35cm}"
            out.append(indent + tex_inline(ln) + fn_suffix + r"\par\vspace{1.8pt}")
    return out


def render_term_tex(
    t: dict,
    jami_entry: dict | None,
    src_row: dict[str, Any] | None,
    terms_by_id: dict[int, dict[str, Any]],
    is_last_in_bab: bool,
) -> str:
    tid = int(t["id"])
    term_title = strip_fn_tokens(t["term"])
    book_text = strip_fn_tokens(t.get("bookText") or "")
    definition = strip_fn_tokens(t.get("definition") or "")
    note = strip_fn_tokens(t.get("note") or "")
    distinction = strip_fn_tokens(t.get("distinctionNote") or "")
    synonyms = t.get("synonyms") or []
    see_also = [int(x) for x in (t.get("seeAlso") or []) if str(x).isdigit() and int(x) in terms_by_id and int(x) != tid]
    related_issues = [int(x) for x in (t.get("relatedIssues") or []) if str(x).isdigit()]
    footnote_text = build_term_footnote(t, src_row)

    # PDF-CRIT-1 FIX: \safeneedspace MUST run BEFORE \phantomsection\label\pdfbookmark
    # so the label and PDF bookmark land on the exact page where the term heading prints!
    out = [
        r"\safeneedspace{7.8\baselineskip}",
        r"\phantomsection",
        rf"\label{{term-{tid}}}",
        rf"\pdfbookmark[1]{{{bookmark_esc(f'{tid}. {term_title}')}}}{{bm-term-{tid}}}",
        rf"\termheading{{{to_ar_num(tid)}}}{{{tex_inline(term_title)}}}",
    ]

    if synonyms:
        syn_parts = []
        for s in synonyms:
            if isinstance(s, dict):
                lbl = strip_fn_tokens(s.get("label") or "")
                sch = strip_fn_tokens(s.get("school") or "")
                if lbl:
                    syn_parts.append(f"{lbl} ({sch})" if sch else lbl)
            else:
                lbl = strip_fn_tokens(str(s))
                if lbl:
                    syn_parts.append(lbl)
        if syn_parts:
            syn_line = " • ".join(syn_parts)
            out.append(
                r"\noindent{\fontsize{11.4pt}{17.5pt}\selectfont\textcolor{darkgold}{\bfseries المرادفات والألقاب الأصولية:} "
                + r"\textcolor{inkblack}{" + tex_inline(syn_line) + r"}}\par\vspace{3pt}"
            )

    if book_text:
        out.extend([
            r"\begin{matnquotebox}",
            r"\textcolor{burgundy}{\bfseries نصّ المصطلح في الكتاب:} {\matnfont " + tex_inline(book_text) + r"}",
            r"\end{matnquotebox}",
        ])

    if definition:
        out.append(
            r"\noindent\textcolor{burgundy}{\bfseries التوضيح:} " + tex_inline(definition) + r"\par\vspace{3pt}"
        )

    if note:
        out.append(
            r"\noindent\textcolor{darkgold}{\bfseries تنبيه:} " + tex_inline(note) + r"\par\vspace{3pt}"
        )

    if jami_entry:
        p1 = strip_fn_tokens(jami_entry.get("def") or "")
        p2 = strip_fn_tokens(jami_entry.get("meaning") or "")
        p3 = strip_fn_tokens(jami_entry.get("usages") or "")

        if p1:
            out.append(r"\jamisechdr{١}{تعريف المصطلح لغةً واصطلاحاً:}")
            for p_idx, para in enumerate([p.strip() for p in re.split(r"\n{2,}", p1) if p.strip()]):
                indent_cmd = r"\noindent " if p_idx == 0 else r"\hspace*{0.35cm}"
                out.append(indent_cmd + tex_inline(para) + r"\par\vspace{2pt}")

        if p2:
            out.append(r"\jamisechdr{٢}{المعنى الإجمالي للمصطلح (مع الأمثلة):}")
            for p_idx, para in enumerate([p.strip() for p in re.split(r"\n{2,}", p2) if p.strip()]):
                indent_cmd = r"\noindent " if p_idx == 0 else r"\hspace*{0.35cm}"
                out.append(indent_cmd + tex_inline(para) + r"\par\vspace{2pt}")

        if p3:
            out.append(r"\jamisechdr{٣}{إطلاقات المصطلح:}")
            out.extend(format_usages_tex(p3, footnote_text))

    if distinction:
        out.extend([
            r"\begin{distinctionbox}",
            r"\textcolor{emerald}{\bfseries تحرير الفرق الدقيق:} " + tex_inline(distinction),
            r"\end{distinctionbox}",
        ])

    if see_also:
        ref_chips = []
        for rid in see_also:
            rt = strip_fn_tokens(terms_by_id[rid]["term"])
            ref_chips.append(
                rf"\hyperref[term-{rid}]{{\textcolor{{emerald}}{{\bfseries {tex_esc(rt)}}} "
                rf"\textcolor{{mutedgray}}{{[{to_ar_num(rid)}، ص\;\pageref{{term-{rid}}}]}}}}"
            )
        out.append(
            r"\vspace{1.5pt}\noindent{\fontsize{11.2pt}{16.8pt}\selectfont\textcolor{darkgold}{\bfseries انظر أيضاً:} "
            + r" \textcolor{rulegray}{•} ".join(ref_chips)
            + r"}\par"
        )

    if related_issues:
        if len(related_issues) == 1:
            ref_txt = f"مسألة [{to_ar_num(related_issues[0])}]"
        else:
            joined = "، ".join(to_ar_num(x) for x in related_issues)
            ref_txt = f"المسائل [{joined}]"
        out.append(
            r"\vspace{2pt}\noindent{\fontsize{11.2pt}{16.5pt}\selectfont\textcolor{mutedgray}{\bfseries انظر المسألة في الشرح الكبير:} "
            + r"\textcolor{burgundy}{\bfseries " + tex_esc(ref_txt) + r"}}\par"
        )

    if not is_last_in_bab:
        out.append(r"\termdivider")
    else:
        out.append(r"\vspace{4pt}")

    return "\n".join(out)


def build_synonyms_index_tex(
    all_terms: list[dict[str, Any]],
    aliases: dict[str, dict[str, Any]],
) -> list[str]:
    """Two-column Arabic alphabetical Synonyms, Epithets & Cross-References Index."""
    terms_by_id = {int(t["id"]): t for t in all_terms}

    def norm_key(s: str) -> str:
        c = DIAC_RE.sub("", strip_fn_tokens(s))
        c = re.sub(r"[\s«»\"'\(\)\[\]،؛:\.\-]+", " ", c).strip()
        return c.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")

    entries: list[tuple[str, int, str]] = []
    seen_pairs: set[tuple[str, int]] = set()

    for t in all_terms:
        tid = int(t["id"])
        canon_title = strip_fn_tokens(t["term"])
        canon_norm = norm_key(canon_title)
        for s in (t.get("synonyms") or []):
            lbl = strip_fn_tokens(s.get("label") if isinstance(s, dict) else str(s))
            if not lbl:
                continue
            nk = norm_key(lbl)
            if not nk or nk == canon_norm or (nk, tid) in seen_pairs:
                continue
            seen_pairs.add((nk, tid))
            entries.append((lbl, tid, canon_title))

    for _old_id, info in (aliases or {}).items():
        if not isinstance(info, dict) or info.get("archived"):
            continue
        target_id = info.get("redirectTo")
        if target_id is None or int(target_id) not in terms_by_id:
            continue
        tid = int(target_id)
        lbl = strip_fn_tokens(info.get("retiredTitle") or "")
        canon_title = strip_fn_tokens(terms_by_id[tid]["term"])
        nk = norm_key(lbl)
        if not nk or nk == norm_key(canon_title) or (nk, tid) in seen_pairs:
            continue
        seen_pairs.add((nk, tid))
        entries.append((lbl, tid, canon_title))

    entries.sort(key=lambda item: (alpha_sort_key(item[0]), item[1]))
    buckets: dict[str, list[tuple[str, int, str]]] = {}
    bucket_order: list[str] = []
    for item in entries:
        b = alpha_bucket_letter(item[0])
        if b not in buckets:
            buckets[b] = []
            bucket_order.append(b)
        buckets[b].append(item)

    out = [
        r"\clearpage",
        r"\setbab{كشّاف المرادفات والألقاب والإحالات الأصولية}",
        r"\phantomsection",
        r"\label{idx-synonyms}",
        r"\pdfbookmark[0]{كشّاف المرادفات والألقاب والإحالات الأصولية}{bm-idx-synonyms}",
        r"\begin{center}",
        r"  {\titlefont\fontsize{21pt}{31pt}\selectfont\textcolor{burgundy}{كَشَّافُ المُرَادِفَاتِ وَالأَلْقَابِ وَالإِحَالَاتِ الأُصُولِيَّةِ}}\\[0.18cm]",
        r"  {\fontsize{11pt}{16pt}\selectfont\textcolor{mutedgray}{مرتّبةً على حروف المعجم بعد تجريد «ال» التعريف (" + tex_esc(f"{len(entries)} إحالة ومرادفاً") + r")}}\\[0.22cm]",
        r"  \begin{tikzpicture}",
        r"    \draw[inkblack,line width=0.8pt] (0,0.06) -- (6.2,0.06);",
        r"    \draw[burgundy,line width=1.15pt] (0,-0.06) -- (6.2,-0.06);",
        r"  \end{tikzpicture}",
        r"\end{center}",
        r"\vspace{0.2cm}",
        r"\setlength{\columnsep}{0.6cm}",
        r"\begin{multicols}{2}",
        r"{\fontsize{9.9pt}{15.4pt}\selectfont",
    ]
    for letter in bucket_order:
        hdr = AR_LETTER_NAMES.get(letter, f"حرف {letter}")
        out.append(rf"\alphaletterhdr{{{tex_esc(hdr)}}}")
        for syn_lbl, tid, canon_title in buckets[letter]:
            out.append(
                rf"\synentry{{term-{tid}}}{{{tex_esc(syn_lbl)}}}{{{tex_esc(canon_title)}}}{{{to_ar_num(tid)}}}"
            )
    out.extend([
        "}",
        r"\end{multicols}",
    ])
    return out


def build_thematic_index_tex(babs: list[tuple[int, str, str, list[dict]]]) -> list[str]:
    out = [
        r"\clearpage",
        r"\setbab{الفهرس الموضوعي بالأبواب}",
        r"\phantomsection",
        r"\label{idx-thematic}",
        r"\pdfbookmark[0]{الفهرس الموضوعي بالأبواب}{bm-idx-thematic}",
        r"\begin{center}",
        r"  {\titlefont\fontsize{23pt}{33pt}\selectfont\textcolor{burgundy}{الفِهْرِسُ المَوْضُوعِيُّ بِالأَبْوَابِ}}\\[0.22cm]",
        r"  \begin{tikzpicture}",
        r"    \draw[inkblack,line width=0.8pt] (0,0.06) -- (6.2,0.06);",
        r"    \draw[burgundy,line width=1.15pt] (0,-0.06) -- (6.2,-0.06);",
        r"  \end{tikzpicture}",
        r"\end{center}",
        r"\vspace{0.25cm}",
        r"{\fontsize{11.2pt}{17.2pt}\selectfont",
        r"\idxbabentry{sec-intro}{المقدمة}",
    ]
    for bab_num, _cat_key, cat_label, cat_terms in babs:
        bab_ord = BAB_ORDINALS.get(bab_num, f"الباب {to_ar_num(bab_num)}")
        out.append(rf"\idxbabentry{{bab-{bab_num}}}{{{tex_esc(f'{bab_ord}: {cat_label} ({len(cat_terms)} مصطلحاً)')}}}")
        for t in cat_terms:
            tid = int(t["id"])
            title = strip_fn_tokens(t["term"])
            out.append(rf"\hspace*{{0.4cm}}\idxentry{{term-{tid}}}{{\textcolor{{darkgold}}{{[{to_ar_num(tid)}]}} {tex_esc(title)}}}{{1.2pt}}")
    out.append(r"\idxbabentry{idx-synonyms}{كشّاف المرادفات والألقاب والإحالات الأصولية}")
    out.append(r"\idxbabentry{idx-alpha}{الكشّاف الهجائي للمصطلحات}")
    out.append("}")
    return out


def build_alphabetical_index_tex(all_terms: list[dict]) -> list[str]:
    sorted_terms = sorted(all_terms, key=lambda t: (alpha_sort_key(t["term"]), int(t["id"])))
    buckets: dict[str, list[dict]] = {}
    bucket_order: list[str] = []
    for t in sorted_terms:
        b = alpha_bucket_letter(t["term"])
        if b not in buckets:
            buckets[b] = []
            bucket_order.append(b)
        buckets[b].append(t)

    out = [
        r"\clearpage",
        r"\setbab{الكشّاف الهجائي للمصطلحات}",
        r"\phantomsection",
        r"\label{idx-alpha}",
        r"\pdfbookmark[0]{الكشّاف الهجائي للمصطلحات}{bm-idx-alpha}",
        r"\begin{center}",
        r"  {\titlefont\fontsize{23pt}{33pt}\selectfont\textcolor{burgundy}{الكَشَّافُ الهِجَائِيُّ لِلمُصْطَلَحَاتِ}}\\[0.18cm]",
        r"  {\fontsize{11pt}{16pt}\selectfont\textcolor{mutedgray}{مرتّبةً على حروف المعجم بعد تجريد «ال» التعريف}}\\[0.22cm]",
        r"  \begin{tikzpicture}",
        r"    \draw[inkblack,line width=0.8pt] (0,0.06) -- (6.2,0.06);",
        r"    \draw[burgundy,line width=1.15pt] (0,-0.06) -- (6.2,-0.06);",
        r"  \end{tikzpicture}",
        r"\end{center}",
        r"\vspace{0.2cm}",
        r"\setlength{\columnsep}{0.65cm}",
        r"\begin{multicols}{2}",
        r"{\fontsize{10.5pt}{16pt}\selectfont",
    ]
    for letter in bucket_order:
        hdr = AR_LETTER_NAMES.get(letter, f"حرف {letter}")
        out.append(rf"\alphaletterhdr{{{tex_esc(hdr)}}}")
        for t in buckets[letter]:
            tid = int(t["id"])
            title = strip_fn_tokens(t["term"])
            out.append(rf"\idxentry{{term-{tid}}}{{{tex_esc(title)}}}{{1.1pt}}")
    out.extend([
        "}",
        r"\end{multicols}",
    ])
    return out


def build_full_tex(
    terms: list[dict],
    jami_terms: dict[str, dict],
    src_terms: dict[str, dict],
    aliases: dict[str, dict],
    cover_jpg: Path,
) -> str:
    terms_by_id = {int(t["id"]): t for t in terms}
    babs_map: dict[str, list[dict]] = {}
    babs_labels: dict[str, str] = {}
    bab_keys_order: list[str] = []
    for t in terms:
        ck = str(t["category"])
        if ck not in babs_map:
            babs_map[ck] = []
            babs_labels[ck] = str(t["categoryLabel"])
            bab_keys_order.append(ck)
        babs_map[ck].append(t)

    babs: list[tuple[int, str, str, list[dict]]] = []
    for idx, ck in enumerate(bab_keys_order, 1):
        babs.append((idx, ck, babs_labels[ck], babs_map[ck]))

    cover_abs = str(cover_jpg.resolve())
    running_title = f"{BOOK_TITLE_PLAIN} — {BOOK_SERIES}"
    pdf_title = f"{BOOK_TITLE_PLAIN} — {BOOK_SERIES}"

    parts: list[str] = [
        build_tex_preamble(pdf_title, running_title),
        r"\begin{document}",
        r"\normalsize",
        # PAGE 1: TRUE FULL-BLEED HERITAGE COVER (exact 17x24cm, unnumbered)
        r"\thispagestyle{empty}",
        r"\pdfbookmark[0]{الغلاف}{bm-cover}",
        r"\begin{tikzpicture}[remember picture,overlay]",
        r"  \node[anchor=center,inner sep=0pt] at (current page.center) {%",
        rf"    \includegraphics[width=\paperwidth,height=\paperheight]{{{cover_abs}}}%",
        r"  };",
        r"\end{tikzpicture}",
        r"\mbox{}\clearpage",
        # PAGE 2: INTERIOR TITLE PAGE (unnumbered)
        r"\newgeometry{top=2.3cm,bottom=2.3cm,left=2.1cm,right=2.1cm}",
        r"\thispagestyle{empty}",
        r"\pdfbookmark[0]{صفحة العنوان}{bm-title}",
        r"\begin{tikzpicture}[remember picture,overlay]",
        r"  \draw[burgundy,line width=2pt] ([xshift=1.35cm,yshift=1.35cm]current page.south west) rectangle ([xshift=-1.35cm,yshift=-1.35cm]current page.north east);",
        r"  \draw[gold,line width=0.9pt] ([xshift=1.52cm,yshift=1.52cm]current page.south west) rectangle ([xshift=-1.52cm,yshift=-1.52cm]current page.north east);",
        r"\end{tikzpicture}",
        r"\begin{center}",
        r"  {\fontsize{14pt}{20pt}\selectfont\textcolor{burgundy}{بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ}}\\[0.45cm]",
        r"  {\fontsize{13pt}{19pt}\selectfont\textcolor{darkgold}{\bfseries " + tex_esc(BOOK_SERIES) + r"}}",
        r"  \vfill",
        r"  {\titlefont\fontsize{30pt}{44pt}\selectfont\textcolor{burgundy}{" + tex_esc(BOOK_TITLE_MAIN_VOC) + r"}}\\[0.45cm]",
        r"  {\fontsize{14.2pt}{22pt}\selectfont\textcolor{emerald}{\bfseries " + tex_esc(BOOK_SUBTITLE) + r"}}\\[0.55cm]",
        r"  \begin{tikzpicture}",
        r"    \draw[inkblack,line width=0.8pt] (0,0.06) -- (6.5,0.06);",
        r"    \draw[burgundy,line width=1.2pt] (0,-0.06) -- (6.5,-0.06);",
        r"  \end{tikzpicture}\\[0.65cm]",
        r"  {\fontsize{13pt}{22pt}\selectfont\textcolor{mutedgray}{يستوعب " + tex_esc(f"{len(terms)} مصطلحاً أصولياً خالصاً في ١٠ أبواب وملحق ختامي") + r"\\[3pt]"
        + tex_esc("مع المرادفات والفروق وتوثيق الحاشية وكشّاف المرادفات والفهارس الكاملة") + r"}}",
        r"  \vfill",
        r"  \begin{tikzpicture}",
        r"    \draw[gold,line width=0.85pt] (0,0) -- (7.5,0);",
        r"  \end{tikzpicture}\\[0.35cm]",
        r"  {\titlefont\fontsize{15pt}{21pt}\selectfont\textcolor{inkblack}{إعداد: " + tex_esc(BOOK_AUTHOR) + r"}}\\[0.2cm]",
        r"  {\fontsize{12pt}{18pt}\selectfont\textcolor{darkgold}{" + tex_esc(BOOK_DATE) + r"}}",
        r"\end{center}",
        r"\clearpage",
        r"\restoregeometry",
    ]

    # Structured Preface (dynamic counts)
    parts.extend(build_intro_tex(terms, jami_terms, src_terms))

    # 10 Babs + Concluding Shared Appendix (485 pure Usul terms)
    for bab_num, cat_key, cat_label, cat_terms in babs:
        parts.extend(build_bab_opener_tex(bab_num, cat_key, cat_label, cat_terms))
        for idx, t in enumerate(cat_terms):
            tid_s = str(t["id"])
            parts.append(
                render_term_tex(
                    t,
                    jami_terms.get(tid_s),
                    src_terms.get(tid_s),
                    terms_by_id,
                    is_last_in_bab=(idx == len(cat_terms) - 1),
                )
            )

    # End-of-book Indexes: Synonyms & Epithets Index -> Thematic Index -> Alphabetical Index
    parts.extend(build_synonyms_index_tex(terms, aliases))
    parts.extend(build_thematic_index_tex(babs))
    parts.extend(build_alphabetical_index_tex(terms))
    parts.append(r"\end{document}")
    return "\n".join(parts)


def compile_xelatex(tex_content: str, out_pdf: Path) -> None:
    PDF_OUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpd:
        tmp_path = Path(tmpd)
        tex_file = tmp_path / "jami_terms.tex"
        tex_file.write_text(tex_content, encoding="utf-8")

        cmd = [
            "xelatex",
            "-interaction=nonstopmode",
            "-halt-on-error",
            "-file-line-error",
            str(tex_file.name),
        ]
        # Three passes guarantee perpage footnotes + \pageref indexes + bookmarks settle 100%
        for pass_num in (1, 2, 3):
            t0 = time.time()
            proc = subprocess.run(
                cmd,
                cwd=str(tmp_path),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            dt = time.time() - t0
            if proc.returncode != 0:
                tail = "\n".join(proc.stdout.splitlines()[-60:])
                raise RuntimeError(f"XeLaTeX pass {pass_num} failed ({dt:.1f}s):\n{tail}")
            print(f"✓ XeLaTeX pass {pass_num} completed in {dt:.1f}s", flush=True)

        built_pdf = tmp_path / "jami_terms.pdf"
        out_pdf.write_bytes(built_pdf.read_bytes())


def main() -> int:
    t_start = time.time()
    terms, jami_terms, src_terms, aliases = load_data()
    print(f"Loaded {len(terms)} glossary terms, {len(jami_terms)} Jami summaries, {len(src_terms)} source rows, {len(aliases)} aliases.")

    existing_cover = COVER_DIR / "cover_print.jpg"
    if existing_cover.is_file() and "--regen-cover" not in sys.argv:
        cover_jpg = existing_cover
        print(f"✓ Reusing existing print cover: {cover_jpg.relative_to(REPO_ROOT)}")
    else:
        cover_jpg = generate_cover_assets(len(terms))

    tex_src = build_full_tex(terms, jami_terms, src_terms, aliases, cover_jpg)
    compile_xelatex(tex_src, PDF_OUT_PATH)

    doc = pymupdf.open(str(PDF_OUT_PATH))
    total_pages = len(doc)
    toc = doc.get_toc()
    rect = doc[0].rect

    # Locate exact start pages for bookmarks / quick jumps
    toc_pages = {}
    for _lvl, title, pg in toc:
        if "المقدمة" in title and "intro" not in toc_pages:
            toc_pages["intro"] = pg
        elif "الباب الأول" in title and "firstBab" not in toc_pages:
            toc_pages["firstBab"] = pg
        elif "كشّاف المرادفات" in title:
            toc_pages["synonymsIndex"] = pg
        elif "الفهرس الموضوعي" in title:
            toc_pages["thematicIndex"] = pg
        elif "الكشّاف الهجائي" in title:
            toc_pages["alphaIndex"] = pg
    doc.close()

    size_bytes = PDF_OUT_PATH.stat().st_size
    size_mb = round(size_bytes / (1024 * 1024), 2)

    manifest = {
        "title": BOOK_TITLE_PLAIN,
        "titleVocalized": BOOK_TITLE_MAIN_VOC,
        "series": BOOK_SERIES,
        "subtitle": BOOK_SUBTITLE,
        "author": BOOK_AUTHOR,
        "date": BOOK_DATE,
        "pdf": f"terms_pdf/{PDF_FILENAME}",
        "downloadName": f"{BOOK_TITLE_PLAIN}.pdf",
        "coverWebp": "assets/covers/jami_terms/cover.webp",
        "coverPng": "assets/covers/jami_terms/cover.png",
        "coverPrintJpg": "assets/covers/jami_terms/cover_print.jpg",
        "pages": total_pages,
        "pdfSizeBytes": size_bytes,
        "pdfSizeMB": size_mb,
        "termsCount": len(terms),
        "coreTermsCount": sum(1 for t in terms if str(t.get("category")) != "appendix_shared"),
        "appendixTermsCount": sum(1 for t in terms if str(t.get("category")) == "appendix_shared"),
        "jamiSummarizedCount": len(jami_terms),
        "categoriesCount": len({str(t["category"]) for t in terms}),
        "bookmarksCount": len(toc),
        "indexPages": toc_pages,
        "pageDimensionsPt": [round(rect.width, 2), round(rect.height, 2)],
        "engine": "XeLaTeX (XeTeXgenerateactualtext=1) + polyglossia/bidi + tikz + perpage footnotes + hyperref",
    }
    MANIFEST_OUT_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        f"\nSUCCESS: Built {PDF_OUT_PATH}\n"
        f"  Pages: {total_pages} | Size: {size_mb:.2f} MB ({size_bytes:,} bytes) | "
        f"Bookmarks: {len(toc)} | Index pages: {toc_pages} | Total time: {time.time() - t_start:.1f}s"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
