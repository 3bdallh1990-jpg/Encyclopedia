#!/usr/bin/env python3
r"""
Phase 5: Luxury Heritage Print PDF Generator for:
  «الجَامِعُ لِلمُصْطَلَحَاتِ الأُصُولِيَّةِ»
  موسوعة الأصول الحنبلية — إعداد: عبد الله أحمد الحريتي

Produces:
  1. Luxury leather hardcover art (Royal Emerald #163832 + Antique Gold #C5A059)
     matching «الشرح الموحّد» and «تطور المسائل الأصولية»:
       - assets/covers/jami_terms/cover_print.jpg  (2008x2835 px @ 300 DPI)
       - assets/covers/jami_terms/cover.webp       (680x960 px Retina web thumb)
       - assets/covers/jami_terms/cover.png        (680x960 px PNG fallback)
  2. Print-ready Heritage PDF (17 x 24 cm Portrait, XeLaTeX + Amiri + TikZ + hyperref):
       - terms_pdf/الجامع_للمصطلحات_الأصولية.pdf
       - terms_pdf/manifest.json
"""

from __future__ import annotations

import html as html_lib
import json
import os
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
INDEX_HTML = REPO_ROOT / "index.html"
JAMI_SUMMARY_JS = REPO_ROOT / "data" / "terms_jami_summary.js"
COVER_DIR = REPO_ROOT / "assets" / "covers" / "jami_terms"
PDF_OUT_DIR = REPO_ROOT / "terms_pdf"
PDF_FILENAME = "الجامع_للمصطلحات_الأصولية.pdf"
PDF_OUT_PATH = PDF_OUT_DIR / PDF_FILENAME
MANIFEST_OUT_PATH = PDF_OUT_DIR / "manifest.json"

BOOK_TITLE_MAIN_VOC = "الجَامِعُ لِلمُصْطَلَحَاتِ الأُصُولِيَّةِ"
BOOK_TITLE_MAIN_LINE1_VOC = "الجَامِعُ"
BOOK_TITLE_MAIN_LINE2_VOC = "لِلمُصْطَلَحَاتِ الأُصُولِيَّةِ"
BOOK_TITLE_PLAIN = "الجامع للمصطلحات الأصولية"
BOOK_SERIES = "موسوعة الأصول الحنبلية"
BOOK_SUBTITLE = "معجمٌ أصوليٌّ محرّرٌ لمصطلحات «مختصر التحرير» وشروحه وكتب المصطلحات"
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
    "appendix_shared": "ملحق علمي ختامي يضم المصطلحات الأصولية المشتركة التي اتفقت على إفرادها بمدخل تعريفي مستقل الكتب المصطلحية الثلاثة أو كتابان منها، ولم ترد ضمن مصطلحات متن «مختصر التحرير» الأصلية؛ حُرّرت على النسق المنهجي نفسه بالعناصر الثلاثة وإحالاتها إلى أقرب مسائل الشرح الكبير حيثما طابقت.",
}

BOOK_KEY_LABELS_PDF = [
    ("shamil", "الشامل — النملة"),
    ("sano", "معجم سانو"),
    ("nashaa", "المصطلحات الأصولية التاريخية"),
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

AR_ALPHA_ORDER = "اببتثجحخدذرزسشصضطظعغفقكلمنهوي"
AR_ALPHA_RANK = {ch: idx for idx, ch in enumerate("ابتثجحخدذرزسشصضطظعغفقكلمنهوي")}

DIAC_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
FN_TOKEN_RE = re.compile(r"\[\[FN:[^\]]+\]\]")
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


def to_ar_num(n: Any) -> str:
    return str(n).translate(AR_DIGIT_TABLE)


def strip_fn_tokens(s: str) -> str:
    return FN_TOKEN_RE.sub("", str(s or "")).strip()


def normalize_for_alpha(term: str) -> str:
    s = strip_fn_tokens(term)
    s = DIAC_RE.sub("", s)
    s = re.sub(r"[«»\"'()\[\]،؛.:؟!…—–\-/]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    if s.startswith("ال") and len(s) > 3:
        s = s[2:]
    s = re.sub(r"[أإآٱ]", "ا", s).replace("ة", "ه").replace("ى", "ي")
    return s.strip()


def alpha_sort_key(term: str) -> tuple:
    norm = normalize_for_alpha(term)
    return tuple(AR_ALPHA_RANK.get(ch, 99) for ch in norm if ch != " ")


def alpha_bucket_letter(term: str) -> str:
    norm = normalize_for_alpha(term)
    if not norm:
        return "أ"
    ch = norm[0]
    if ch == "ا":
        return "أ"
    return ch if ch in AR_LETTER_NAMES else "أ"


def tex_esc(s: str) -> str:
    txt = to_ar_num(strip_fn_tokens(s))
    txt = txt.replace("\r", "").replace("\t", " ")
    out = TEX_ESCAPE_RE.sub(lambda m: TEX_ESCAPE_MAP[m.group(1)], txt)
    out = out.replace("←", r"$\leftarrow$").replace("→", r"$\rightarrow$").replace("↔", r"$\leftrightarrow$")
    return out


def tex_inline(s: str) -> str:
    txt = to_ar_num(strip_fn_tokens(s))
    if not txt:
        return ""
    parts = QURAN_RE.split(txt)
    out: list[str] = []
    for p in parts:
        if not p:
            continue
        if p.startswith("﴿") and p.endswith("﴾"):
            out.append(r"\quran{" + tex_esc(p) + "}")
        else:
            esc = tex_esc(p)
            esc = re.sub(
                r"\[([^\[\]\n]{2,32}?):\s*([٠-٩0-9]+(?:[–\-،,\s]*[٠-٩0-9]+)*)\]",
                lambda m: r"\mbox{[" + m.group(1) + ":~" + m.group(2) + "]}",
                esc,
            )
            out.append(esc)
    return "".join(out)


def bookmark_esc(s: str) -> str:
    txt = to_ar_num(strip_fn_tokens(s))
    txt = re.sub(r"\s+", " ", txt).strip()
    return TEX_ESCAPE_RE.sub(lambda m: TEX_ESCAPE_MAP[m.group(1)], txt)


def load_data() -> tuple[list[dict], dict[str, dict]]:
    html_text = INDEX_HTML.read_text(encoding="utf-8")
    m = re.search(r"const USUL_TERMS = (\[.*?\]);", html_text, flags=re.S)
    if not m:
        raise RuntimeError("Could not locate USUL_TERMS array in index.html")
    terms: list[dict] = json.loads(m.group(1))

    jami_raw = JAMI_SUMMARY_JS.read_text(encoding="utf-8")
    jami_data = json.loads(jami_raw.split("window.TERMS_JAMI_SUMMARY_DATA = ", 1)[1].rstrip(";\n"))
    jami_terms: dict[str, dict] = jami_data["terms"]
    return terms, jami_terms


# ---------------------------------------------------------------------------
# 1. Luxury Leather Hardcover Generator (Playwright Chromium -> 300 DPI + WebP/PNG)
# ---------------------------------------------------------------------------
def _corner_arabesque_paths() -> str:
    return """
      <path d="M0,0 L19.5,0 L15.8,2.9 L2.9,2.9 L2.9,15.8 L0,19.5 Z" fill="#C9A452" opacity="0.92"/>
      <path d="M0,0 L11.5,0 L9.4,1.7 L1.7,1.7 L1.7,9.4 L0,11.5 Z" fill="#F2DC9B" opacity="0.72"/>
      <path d="M4.1,4.1 C10.2,4.1 14.4,5.6 17.0,2.3 M4.1,4.1 C4.1,10.2 5.6,14.4 2.3,17.0"
            fill="none" stroke="#DFC070" stroke-width="0.6"/>
      <path d="M4.9,4.9 Q11.6,5.4 13.0,13.0 Q5.4,11.6 4.9,4.9 Z"
            fill="#0F2A25" stroke="#C5A059" stroke-width="0.6"/>
      <path d="M6.8,6.8 C9.8,7.1 10.8,9.8 10.8,10.8 C9.8,10.8 7.1,9.8 6.8,6.8 Z"
            fill="#E2C374" opacity="0.88"/>
      <circle cx="4.7" cy="4.7" r="1.05" fill="#FAF0C3"/>
      <circle cx="14.8" cy="4.7" r="0.6" fill="#F2DC9B"/>
      <circle cx="4.7" cy="14.8" r="0.6" fill="#F2DC9B"/>
    """


def _build_cover_svg_layer() -> str:
    vw, vh = 170.0, 240.0
    cx = 83.2
    m_left = 8.2
    m_right = 11.4
    m_top = 8.5
    m_bot = 8.5
    iw1 = vw - m_left - m_right
    ih1 = vh - m_top - m_bot
    m2_off = 3.1
    iw2 = iw1 - 2 * m2_off
    ih2 = ih1 - 2 * m2_off

    c_paths = _corner_arabesque_paths()
    corners = f"""
      <g transform="translate({m_left},{m_top})">{c_paths}</g>
      <g transform="translate({vw - m_right},{m_top}) scale(-1,1)">{c_paths}</g>
      <g transform="translate({m_left},{vh - m_bot}) scale(1,-1)">{c_paths}</g>
      <g transform="translate({vw - m_right},{vh - m_bot}) scale(-1,-1)">{c_paths}</g>
    """
    mid_orn = f"""
      <polygon points="{cx},{m_top - 1.4} {cx + 4.0},{m_top} {cx},{m_top + 1.4} {cx - 4.0},{m_top}" fill="#E4C678"/>
      <polygon points="{cx},{vh - m_bot - 1.4} {cx + 4.0},{vh - m_bot} {cx},{vh - m_bot + 1.4} {cx - 4.0},{vh - m_bot}" fill="#E4C678"/>
      <polygon points="{m_left - 1.3},{vh/2} {m_left},{vh/2 - 3.5} {m_left + 1.3},{vh/2} {m_left},{vh/2 + 3.5}" fill="#E4C678"/>
      <polygon points="{vw - m_right - 1.3},{vh/2} {vw - m_right},{vh/2 - 3.5} {vw - m_right + 1.3},{vh/2} {vw - m_right},{vh/2 + 3.5}" fill="#E4C678"/>
    """

    return f"""
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vw} {vh}" width="170mm" height="240mm" class="cover-bg-svg">
  <defs>
    <radialGradient id="leatherBg" cx="46%" cy="38%" r="74%" fx="44%" fy="34%">
      <stop offset="0%" stop-color="#214E46"/>
      <stop offset="48%" stop-color="#163832"/>
      <stop offset="84%" stop-color="#0F2924"/>
      <stop offset="100%" stop-color="#0A1D19"/>
    </radialGradient>
    <radialGradient id="bookVignette" cx="48%" cy="46%" r="68%">
      <stop offset="0%" stop-color="#000000" stop-opacity="0"/>
      <stop offset="72%" stop-color="#061411" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#030D0B" stop-opacity="0.46"/>
    </radialGradient>
    <linearGradient id="spineHinge" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#000000" stop-opacity="0"/>
      <stop offset="16%" stop-color="#E8D299" stop-opacity="0.08"/>
      <stop offset="32%" stop-color="#030C0A" stop-opacity="0.52"/>
      <stop offset="46%" stop-color="#061613" stop-opacity="0.18"/>
      <stop offset="60%" stop-color="#F2DFAC" stop-opacity="0.11"/>
      <stop offset="82%" stop-color="#081A17" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#030B09" stop-opacity="0.56"/>
    </linearGradient>
    <linearGradient id="foreEdgeLight" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#020A08" stop-opacity="0.42"/>
      <stop offset="40%" stop-color="#E6CFA0" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="goldDiag" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#F5E3A6"/>
      <stop offset="36%" stop-color="#D4AF37"/>
      <stop offset="70%" stop-color="#B08932"/>
      <stop offset="100%" stop-color="#EAD28B"/>
    </linearGradient>
    <linearGradient id="goldH" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#9E7928"/>
      <stop offset="25%" stop-color="#E3C46D"/>
      <stop offset="50%" stop-color="#F8ECC0"/>
      <stop offset="75%" stop-color="#C9A24B"/>
      <stop offset="100%" stop-color="#9E7928"/>
    </linearGradient>
    <radialGradient id="medallionBg" cx="50%" cy="46%" r="58%">
      <stop offset="0%" stop-color="#193F38" stop-opacity="0.96"/>
      <stop offset="100%" stop-color="#0B211D" stop-opacity="0.98"/>
    </radialGradient>
    <pattern id="islamicBlindTool" width="24" height="24" patternUnits="userSpaceOnUse">
      <g fill="none" stroke="#DFC070" stroke-width="0.28" opacity="0.10">
        <polygon points="12,2.5 14.8,9.2 21.5,12 14.8,14.8 12,21.5 9.2,14.8 2.5,12 9.2,9.2"/>
        <polygon points="5.3,5.3 12,7.8 18.7,5.3 16.2,12 18.7,18.7 12,16.2 5.3,18.7 7.8,12"/>
        <path d="M0,12 L2.5,12 M21.5,12 L24,12 M12,0 L12,2.5 M12,21.5 L12,24"/>
        <circle cx="12" cy="12" r="2.1"/>
      </g>
    </pattern>
    <pattern id="leatherGrain" width="6" height="6" patternUnits="userSpaceOnUse">
      <circle cx="1.2" cy="1.4" r="0.45" fill="#071613" opacity="0.22"/>
      <circle cx="4.3" cy="2.1" r="0.38" fill="#2A5E54" opacity="0.14"/>
      <circle cx="2.8" cy="4.6" r="0.42" fill="#071613" opacity="0.18"/>
      <circle cx="5.2" cy="5.1" r="0.35" fill="#2A5E54" opacity="0.12"/>
    </pattern>
  </defs>

  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#leatherBg)"/>
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#islamicBlindTool)"/>
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#leatherGrain)"/>
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#bookVignette)"/>
  <rect x="0" y="0" width="4.5" height="{vh}" fill="url(#foreEdgeLight)"/>
  <rect x="{vw - 11.2}" y="0" width="11.2" height="{vh}" fill="url(#spineHinge)"/>

  <rect x="{m_left}" y="{m_top}" width="{iw1}" height="{ih1}" fill="none" stroke="url(#goldDiag)" stroke-width="1.25"/>
  <rect x="{m_left + m2_off}" y="{m_top + m2_off}" width="{iw2}" height="{ih2}" fill="none" stroke="#C9A452" stroke-width="0.48" opacity="0.88"/>
  {corners}
  {mid_orn}

  <line x1="23.5" y1="22.0" x2="50.5" y2="22.0" stroke="#C9A452" stroke-width="0.45" opacity="0.85"/>
  <line x1="116.0" y1="22.0" x2="143.0" y2="22.0" stroke="#C9A452" stroke-width="0.45" opacity="0.85"/>
  <circle cx="52.0" cy="22.0" r="0.8" fill="#F2DC9B"/>
  <circle cx="114.5" cy="22.0" r="0.8" fill="#F2DC9B"/>

  <g transform="translate({cx}, 76)">
    <ellipse cx="0" cy="0" rx="63" ry="38.5" fill="#D4AF37" opacity="0.05"/>
    <path d="M 0,-40.5 C 12,-35.5 28,-36.5 44,-31.5 C 57,-27.5 62.5,-16.2 62.5,0 C 62.5,16.2 57,27.5 44,31.5 C 28,36.5 12,35.5 0,40.5
             C -12,35.5 -28,36.5 -44,31.5 C -57,27.5 -62.5,16.2 -62.5,0 C -62.5,-16.2 -57,-27.5 -44,-31.5 C -28,-36.5 -12,-35.5 0,-40.5 Z"
          fill="url(#medallionBg)" stroke="url(#goldDiag)" stroke-width="1.35"/>
    <path d="M 0,-36.8 C 11,-32.2 26,-33.0 41,-28.3 C 52.8,-24.5 58.3,-14.7 58.3,0 C 58.3,14.7 52.8,24.5 41,28.3 C 26,33.0 11,32.2 0,36.8
             C -11,32.2 -26,33.0 -41,28.3 C -52.8,24.5 -58.3,14.7 -58.3,0 C -58.3,-14.7 -52.8,-24.5 -41,-28.3 C -26,-33.0 -11,-32.2 0,-36.8 Z"
          fill="none" stroke="#DFC070" stroke-width="0.52" stroke-dasharray="1.4,0.85" opacity="0.86"/>
    <path d="M 0,-46.0 L 3.7,-40.5 L 0,-37.7 L -3.7,-40.5 Z" fill="#E4C678"/>
    <circle cx="0" cy="-47.3" r="1.0" fill="#FAF0C3"/>
    <path d="M 0,46.0 L 3.7,40.5 L 0,37.7 L -3.7,40.5 Z" fill="#E4C678"/>
    <circle cx="0" cy="47.3" r="1.0" fill="#FAF0C3"/>
    <polygon points="-66.8,0 -62.5,-2.7 -60.0,0 -62.5,2.7" fill="#E4C678"/>
    <polygon points="66.8,0 62.5,-2.7 60.0,0 62.5,2.7" fill="#E4C678"/>
    <line x1="-38" y1="12.5" x2="-4.8" y2="12.5" stroke="url(#goldH)" stroke-width="0.48" opacity="0.88"/>
    <line x1="4.8" y1="12.5" x2="38" y2="12.5" stroke="url(#goldH)" stroke-width="0.48" opacity="0.88"/>
    <polygon points="0,10.2 3.4,12.5 0,14.8 -3.4,12.5" fill="#EED58B"/>
    <circle cx="0" cy="12.5" r="0.7" fill="#0F2A25"/>
  </g>

  <g transform="translate({cx}, 160)">
    <path d="M -53.5,-22.5 L 53.5,-22.5 L 60.2,-14.2 L 60.2,14.2 L 53.5,22.5 L -53.5,22.5 L -60.2,14.2 L -60.2,-14.2 Z"
          fill="url(#medallionBg)" stroke="url(#goldDiag)" stroke-width="1.15"/>
    <path d="M -51.0,-19.7 L 51.0,-19.7 L 57.2,-12.4 L 57.2,12.4 L 51.0,19.7 L -51.0,19.7 L -57.2,12.4 L -57.2,-12.4 Z"
          fill="none" stroke="#DFC070" stroke-width="0.44" opacity="0.84"/>
    <polygon points="-64.4,0 -60.2,-3.0 -57.8,0 -60.2,3.0" fill="#E4C678"/>
    <polygon points="64.4,0 60.2,-3.0 57.8,0 60.2,3.0" fill="#E4C678"/>
    <polygon points="0,-24.8 3.4,-22.5 0,-20.2 -3.4,-22.5" fill="#E4C678"/>
    <polygon points="0,24.8 3.4,22.5 0,20.2 -3.4,22.5" fill="#E4C678"/>
  </g>

  <g transform="translate({cx}, 196.5)">
    <line x1="-33" y1="0" x2="-7.2" y2="0" stroke="#C9A452" stroke-width="0.52"/>
    <line x1="7.2" y1="0" x2="33" y2="0" stroke="#C9A452" stroke-width="0.52"/>
    <polygon points="0,-2.4 5.0,0 0,2.4 -5.0,0" fill="#E4C678"/>
    <circle cx="0" cy="0" r="0.9" fill="#0F2A25"/>
    <circle cx="-8.8" cy="0" r="0.75" fill="#F2DC9B"/>
    <circle cx="8.8" cy="0" r="0.75" fill="#F2DC9B"/>
  </g>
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


def generate_cover_assets(terms_count: int, jami_count: int) -> Path:
    """Render 170x240mm luxury leather hardcover via Playwright Chromium -> 300 DPI JPG + WebP + PNG."""
    from playwright.sync_api import sync_playwright

    COVER_DIR.mkdir(parents=True, exist_ok=True)
    amiri_reg, amiri_bold = find_amiri_fonts()
    svg_bg = _build_cover_svg_layer()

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
    background: #163832;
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
    top: 16.5mm; left: 0; width: 166.4mm;
    text-align: center;
    font-size: 12.2pt; font-weight: 700;
    color: #F4DFA2;
  }}
  .medallion-main-wrap {{
    position: absolute;
    top: 47.0mm; left: 22mm; width: 122.4mm;
    text-align: center;
  }}
  .medallion-main-l1 {{
    font-size: 31pt; font-weight: 700; line-height: 1.24;
    color: #F6E2A4;
    text-shadow: 0 0.5mm 1.1mm rgba(2, 10, 8, 0.78);
  }}
  .medallion-main-l2 {{
    font-size: 21pt; font-weight: 700; line-height: 1.32;
    margin-top: 3.2mm;
    color: #F2DA96;
    text-shadow: 0 0.45mm 0.95mm rgba(2, 10, 8, 0.76);
  }}
  .medallion-sub {{
    position: absolute;
    top: 93.0mm; left: 26mm; width: 114.4mm;
    text-align: center;
    font-size: 12.5pt; font-weight: 700;
    color: #FAF0D1;
    text-shadow: 0 0.35mm 0.8mm rgba(2, 10, 8, 0.75);
  }}
  .desc-line {{
    position: absolute;
    top: 123.5mm; left: 16mm; width: 134.4mm;
    text-align: center;
    font-size: 10.6pt; font-weight: 400; line-height: 1.55;
    color: #EADBB8;
  }}
  .vol-box {{
    position: absolute;
    top: 147.5mm; left: 29mm; width: 108.4mm;
    text-align: center;
  }}
  .vol-num {{
    font-size: 19pt; font-weight: 700; line-height: 1.3;
    color: #F6E2A4;
    margin-bottom: 2.2mm;
  }}
  .vol-chapters {{
    font-size: 11.2pt; font-weight: 700; line-height: 1.58;
    color: #FAF4E3;
  }}
  .author-block {{
    position: absolute;
    top: 201.5mm; left: 0; width: 166.4mm;
    text-align: center;
  }}
  .author-lbl {{ font-size: 10pt; font-weight: 400; color: #DBC383; line-height: 1.25; }}
  .author-name {{ font-size: 15.5pt; font-weight: 700; color: #FAF3DF; line-height: 1.4; margin-top: 0.4mm; }}
  .author-date {{ font-size: 9.8pt; font-weight: 400; color: #D7BD79; line-height: 1.3; margin-top: 0.8mm; }}
</style>
</head>
<body>
  <div class="page">
    {svg_bg}
    <div class="series-top">{html_lib.escape(BOOK_SERIES)}</div>
    <div class="medallion-main-wrap">
      <div class="medallion-main-l1">{html_lib.escape(BOOK_TITLE_MAIN_LINE1_VOC)}</div>
      <div class="medallion-main-l2">{html_lib.escape(BOOK_TITLE_MAIN_LINE2_VOC)}</div>
    </div>
    <div class="medallion-sub">مُعْجَمٌ مُحَرَّرٌ لِمُصْطَلَحَاتِ أُصُولِ الفِقْهِ</div>
    <div class="desc-line">يجمع مصطلحات «مختصر التحرير» وتوضيحها، والملخص العلمي الموحّد من كتب المصطلحات الثلاثة والتحبير والشروح التسعة، مع الملحق المشترك</div>
    <div class="vol-box">
      <div class="vol-num">المُجَلَّدُ الجَامِعُ</div>
      <div class="vol-chapters">{to_ar_num(terms_count)} مصطلحاً أصولياً • ١٠ أبواب وملحق ختامي<br/>{to_ar_num(jami_count)} ملخصاً موحّداً • فهرس موضوعي وكشّاف هجائي</div>
    </div>
    <div class="author-block">
      <div class="author-lbl">إعداد</div>
      <div class="author-name">{html_lib.escape(BOOK_AUTHOR)}</div>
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
# 2. XeLaTeX Book Generator (17 x 24 cm Heritage Print Layout)
# ---------------------------------------------------------------------------
def build_tex_preamble(pdf_title: str, running_title: str) -> str:
    return rf"""\documentclass[12pt,twoside]{{book}}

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
\usepackage{{needspace}}
\usepackage{{multicol}}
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

% Heritage palette (identical to الشرح الموحد وتطور المسائل)
\definecolor{{burgundy}}{{HTML}}{{6B1426}}
\definecolor{{darkburgundy}}{{HTML}}{{5E1120}}
\definecolor{{emerald}}{{HTML}}{{163832}}
\definecolor{{gold}}{{HTML}}{{B88A2E}}
\definecolor{{darkgold}}{{HTML}}{{8A6620}}
\definecolor{{matnbg}}{{HTML}}{{FAF6F0}}
\definecolor{{jamibg}}{{HTML}}{{FBF8F1}}
\definecolor{{termhdrbg}}{{HTML}}{{F6EFE6}}
\definecolor{{qurangreen}}{{HTML}}{{14532D}}
\definecolor{{inkblack}}{{HTML}}{{141414}}
\definecolor{{mutedgray}}{{HTML}}{{4A4A4A}}
\definecolor{{rulegray}}{{HTML}}{{D4C5B2}}

\usepackage{{polyglossia}}
\setdefaultlanguage[numerals=mashriq]{{arabic}}
\setotherlanguage{{english}}

\newfontfamily\arabicfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Amiri}}
\newfontfamily\matnfont[Script=Arabic,Scale=1.0,FakeBold=1.25,Color=5E1120,Mapping=arabicdigits]{{Amiri Bold}}
\newfontfamily\quranfont[Script=Arabic,Scale=1.0,Color=14532D,Mapping=arabicdigits]{{Amiri Quran}}
\newfontfamily\titlefont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Amiri Bold}}
\newfontfamily\hdrfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Amiri}}

\renewcommand{{\normalsize}}{{\fontsize{{13.5pt}}{{21.5pt}}\selectfont}}
\renewcommand{{\small}}{{\fontsize{{11.8pt}}{{18.2pt}}\selectfont}}
\setlength{{\parindent}}{{0.45cm}}
\setlength{{\parskip}}{{2.5pt}}
\widowpenalty=400
\clubpenalty=400
\displaywidowpenalty=400
\raggedbottom
\emergencystretch=2.0em
\tolerance=1400

% Running Header (Exact 13.4 cm twin lines + star-cornered outer page-number box)
\newcommand{{\currentbab}}{{}}
\newcommand{{\setbab}}[1]{{\gdef\currentbab{{#1}}}}
\newcommand{{\bookrunningtitle}}{{{tex_esc(running_title)}}}

\newcommand{{\drawstar}}[2]{{%
  \fill[burgundy] (#1,#2) ++(0,0.095) -- ++(0.028,-0.067) -- ++(0.067,-0.028) -- ++(-0.067,-0.028) -- ++(-0.028,-0.067) -- ++(-0.028,0.067) -- ++(-0.067,0.028) -- ++(0.067,0.028) -- cycle;
}}

\newcommand{{\oddheaderbox}}{{%
  \begin{{tikzpicture}}[x=1cm,y=1cm,baseline=0pt]
    \draw[inkblack,line width=0.8pt] (0,0.055) -- (13.4,0.055);
    \draw[burgundy,line width=1.15pt] (0,-0.055) -- (13.4,-0.055);
    \node[anchor=south east,inner sep=0pt,text=burgundy] at (13.4,0.16) {{%
      \RL{{\hdrfont\bfseries\fontsize{{9.2pt}}{{11.5pt}}\selectfont\currentbab}}%
    }};
    \filldraw[fill=white,draw=burgundy,line width=0.85pt] (0,-0.25) rectangle (1.15,0.25);
    \node[anchor=center,inner sep=0pt,text=inkblack] at (0.575,0) {{%
      \RL{{\hdrfont\bfseries\fontsize{{9.5pt}}{{11.5pt}}\selectfont\thepage}}%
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
      \RL{{\hdrfont\bfseries\fontsize{{9.2pt}}{{11.5pt}}\selectfont\bookrunningtitle}}%
    }};
    \filldraw[fill=white,draw=burgundy,line width=0.85pt] (12.25,-0.25) rectangle (13.4,0.25);
    \node[anchor=center,inner sep=0pt,text=inkblack] at (12.825,0) {{%
      \RL{{\hdrfont\bfseries\fontsize{{9.5pt}}{{11.5pt}}\selectfont\thepage}}%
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

% Term Title Banner (non-breakable; prevents orphan heading via \safeneedspace + \nobreak)
\newtcolorbox{{termtitlebox}}{{
  enhanced,
  breakable=false,
  colback=termhdrbg,
  colframe=termhdrbg,
  boxrule=0pt,
  borderline east={{3.0pt}}{{0pt}}{{burgundy}},
  borderline south={{0.65pt}}{{0pt}}{{gold!75!rulegray}},
  left=3.2mm, right=3.5mm, top=4.5pt, bottom=4.5pt,
  before skip=4pt, after skip=4pt,
  after=\par\nobreak\kern 1pt\nobreak,
  before upper={{\setRTL\raggedleft\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}}},
  fontupper=\color{{burgundy}}\bfseries\fontsize{{14.5pt}}{{21.5pt}}\selectfont
}}

% Book Matn Quote Box
\newtcolorbox{{matnquotebox}}{{
  enhanced,
  breakable,
  colback=matnbg,
  colframe=matnbg,
  colupper=darkburgundy,
  boxrule=0pt,
  borderline east={{2.4pt}}{{0pt}}{{burgundy!80}},
  left=3.2mm, right=3.2mm, top=4.5pt, bottom=4.5pt,
  before skip=2pt, after skip=4.5pt,
  before upper={{\setRTL\setlength{{\parindent}}{{0pt}}\setlength{{\parskip}}{{2pt}}}},
  fontupper=\fontsize{{13.2pt}}{{21pt}}\selectfont
}}

% Unified Jami Summary Box (breakable cleanly across pages, emerald+gold identity)
\newtcolorbox{{jamibox}}{{
  enhanced,
  breakable,
  colback=jamibg,
  colframe=gold!55!rulegray,
  boxrule=0.45pt,
  borderline east={{2.8pt}}{{0pt}}{{emerald}},
  left=3.5mm, right=3.8mm, top=5.5pt, bottom=5.5pt,
  before skip=4pt, after skip=5pt,
  before upper={{\setRTL\setlength{{\parindent}}{{0pt}}\setlength{{\parskip}}{{3.5pt}}}},
  fontupper=\color{{inkblack}}\fontsize{{13pt}}{{20.8pt}}\selectfont
}}

\newcommand{{\jamititlehdr}}[1]{{%
  {{\setRTL\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}%
  \leavevmode\textcolor{{emerald}}{{\bfseries\fontsize{{13.4pt}}{{20pt}}\selectfont #1}}\par\nobreak\vspace{{2.5pt}}}}%
  {{\color{{gold!75!rulegray}}\hrule height 0.5pt}}\nobreak\vspace{{4.5pt}}%
}}

\newcommand{{\jamisechdr}}[2]{{%
  {{\setRTL\setlength{{\parindent}}{{0pt}}\setlength{{\rightskip}}{{0pt}}\setlength{{\leftskip}}{{0pt plus 1fill}}\setlength{{\parfillskip}}{{0pt}}%
  \leavevmode\textcolor{{burgundy}}{{\bfseries\mbox{{#1}}\mbox{{.}}\hspace{{4pt}}#2}}\par\nobreak\vspace{{1.5pt}}}}%
}}

% Bab Intro Box
\newtcolorbox{{babintrobox}}{{
  enhanced,
  breakable,
  colback=jamibg,
  colframe=rulegray,
  boxrule=0.45pt,
  borderline east={{2.6pt}}{{0pt}}{{gold}},
  left=3.5mm, right=3.5mm, top=5.5pt, bottom=5.5pt,
  before skip=4pt, after skip=8pt,
  before upper={{\setRTL\setlength{{\parindent}}{{0.4cm}}\setlength{{\parskip}}{{3pt}}}},
  fontupper=\color{{inkblack}}\fontsize{{13.2pt}}{{21pt}}\selectfont
}}

% Ornamental Divider between terms
\newcommand{{\termdivider}}{{%
  \par
  \ifdim\pagegoal<\maxdimen
    \ifdim\pagetotal>2.2cm
      \ifdim\dimexpr\pagegoal-\pagetotal\relax>3.2cm
        \vspace{{4pt}}\begin{{center}}%
          \begin{{tikzpicture}}[x=1cm,y=1cm]
            \draw[gold,line width=0.48pt] (-1.9,0) -- (-0.42,0);
            \draw[gold,line width=0.48pt] (0.42,0) -- (1.9,0);
            \foreach \dx in {{-0.22,0,0.22}} {{
              \fill[gold] (\dx,0.068) -- (\dx+0.068,0) -- (\dx,-0.068) -- (\dx-0.068,0) -- cycle;
            }}
          \end{{tikzpicture}}%
        \end{{center}}\vspace{{3pt}}%
      \fi
    \fi
  \fi
}}

% Dotted leader line for Thematic & Alphabetical Indexes (100% prose, zero tables)
\newcommand{{\idxentry}}[3]{{%
  \noindent\hyperref[#1]{{\color{{inkblack}}#2}}\nobreak\hspace{{4pt}}\textcolor{{rulegray}}{{\dotfill}}\hspace{{4pt}}\hyperref[#1]{{\textcolor{{burgundy}}{{\bfseries\pageref{{#1}}}}}}\par\vspace{{#3}}%
}}

\newcommand{{\idxbabentry}}[2]{{%
  \safeneedspace{{3.2\baselineskip}}\par\vspace{{6pt}}%
  \noindent\hyperref[#1]{{\textcolor{{burgundy}}{{\bfseries\fontsize{{13.2pt}}{{19.5pt}}\selectfont #2}}}}\nobreak\hspace{{4pt}}\textcolor{{gold}}{{\dotfill}}\hspace{{4pt}}\hyperref[#1]{{\textcolor{{burgundy}}{{\bfseries\pageref{{#1}}}}}}\par\nobreak\vspace{{3pt}}%
}}

\newcommand{{\alphaletterhdr}}[1]{{%
  \safeneedspace{{3.5\baselineskip}}\par\vspace{{7pt}}%
  \noindent\colorbox{{termhdrbg}}{{\makebox[\dimexpr\linewidth-2\fboxsep\relax][r]{{\textcolor{{burgundy}}{{\bfseries\fontsize{{12.5pt}}{{18pt}}\selectfont #1}}}}}}\par\nobreak\vspace{{3pt}}%
}}
"""


def build_intro_tex(terms_count: int, jami_count: int) -> list[str]:
    paras = [
        "الحمد لله الذي علّم بالقلم، وهدى أهل العلم إلى ضبط الحدود وتحرير المصطلحات وفهم مقاصد الشرع، والصلاة والسلام على نبينا محمد المبعوث بجوامع الكلم، وعلى آله وصحبه ومن تبعهم بإحسان إلى يوم الدين.",
        "أما بعد:",
        f"فإن تحرير المصطلحات العلمية وضبط حدودها هو المفتاح الأول لإتقان كل فنّ، ولا سيما علم أصول الفقه الذي تنبني مسائله وأحكامه على دقة الدلالات وتمييز القيود والمحترزات. ومن هذا المنطلق يأتي هذا الكتاب الموسوم بـ«{BOOK_TITLE_PLAIN}» ضمن إصدارات «{BOOK_SERIES}»، ليكون مرجعاً مصطلحياً محرّراً ومطبوعاً يجمع مصطلحات متن «مختصر التحرير» وشروحه الأصولية المعتمدة، مقترنةً بالملخص العلمي الموحّد من أبرز كتب المصطلحات الأصولية المعاصرة، وبالتحبير والشروح التسعة فيما انفرد به المتن.",
        f"وقد استوعب الكتاب جميع مصطلحات المعجم الأصولي في الموسوعة والبالغة {to_ar_num(terms_count)} مصطلحاً: منها أربعمئة وخمسة وثلاثون مصطلحاً من متن «مختصر التحرير» وشروحه مرتبةً على أبوابها الموضوعية العشرة؛ بدءاً باصطلاحات التصنيف والترجيح في خطبة المتن، ومروراً بالمقدمات والمنطق الأصولي، والمباحث اللغوية، والأحكام التكليفية والوضعية، والأدلة المتفق عليها، والأمر والنهي، والعام والخاص، والمطلق والمجمل والظاهر والمفهوم والنسخ، والقياس والجدل، والاستدلال والاجتهاد والتقليد والتعارض والترجيح؛ ثم أُردف ذلك بملحق ختامي مستقل يضم ثلاثة وستين مصطلحاً أصولياً مشتركاً اتفقت كتب المصطلحات الثلاثة أو كتابان منها على إفرادها بمدخل تعريفي مستقل.",
        f"وسار العمل في كل مصطلحٍ على نسقٍ علميٍّ واضحٍ مطّردٍ: إثبات عنوان المصطلح ورقمه، ثم «نصّ المصطلح في الكتاب» بلفظ متن «مختصر التحرير» متى وُجد، ثم «التوضيح» الموجز المحرّر، ثم مادة «{BOOK_TITLE_PLAIN}» كاملةً لجميع المصطلحات ({to_ar_num(jami_count)} مصطلحاً)؛ مستخلصةً من الكتب المصطلحية الثلاثة المفرّغة («الشامل» للدكتور عبد الكريم النملة، و«معجم مصطلحات أصول الفقه» للدكتور قطب مصطفى سانو، و«المصطلحات الأصولية: نشأتها وتسلسلها التاريخي») حيثما وردت فيها، ومحرّرةً من «التحبير شرح التحرير» و«الشروح التسعة» للمصطلحات الأربعة والثمانين التي لم يرد لها مدخل في الملفات الثلاثة، وذلك في ثلاثة عناصر ثابتة: تعريف المصطلح لغةً واصطلاحاً، والمعنى الإجمالي مع الأمثلة، وإطلاقات المصطلح، يليها سطر توثيقي لطيف يبيّن مصدر التحرير وما لم يرد فيه المصطلح من الملفات الثلاثة، ثم الإحالة المباشرة إلى موضع مسألته في «الشرح الكبير على مختصر التحرير (الشرح الموحّد)».",
        "كما ذُيّل الكتاب بفهرسٍ موضوعيٍّ مفصّلٍ بحسب الأبواب العشرة والملحق الختامي، وكشّافٍ هجائيٍّ شاملٍ لجميع المصطلحات مرتّبةً على حروف المعجم بأرقام صفحاتها، مع فهارس إلكترونية جانبية تفاعلية لتيسير البحث والمراجعة لطالب العلم والباحث.",
        "ونسأل الله تعالى أن يجعل هذا العمل خالصاً لوجهه الكريم، نافعاً لطلبة العلم والباحثين في أصول الفقه، وصلى الله وسلم على نبينا محمد وعلى آله وصحبه أجمعين.",
    ]
    out = [
        r"\clearpage",
        r"\setbab{المقدمة ومنهج الكتاب}",
        r"\phantomsection",
        r"\label{sec-intro}",
        r"\pdfbookmark[0]{المقدمة ومنهج الكتاب}{bm-intro}",
        r"\begin{center}",
        r"  {\titlefont\fontsize{24pt}{34pt}\selectfont\textcolor{burgundy}{المُقَدِّمَةُ وَمَنْهَجُ الكِتَابِ}}\\[0.25cm]",
        r"  \begin{tikzpicture}",
        r"    \draw[inkblack,line width=0.8pt] (0,0.06) -- (5.8,0.06);",
        r"    \draw[burgundy,line width=1.15pt] (0,-0.06) -- (5.8,-0.06);",
        r"  \end{tikzpicture}\\[0.35cm]",
        r"  {\fontsize{14pt}{20pt}\selectfont\textcolor{burgundy}{بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ}}",
        r"\end{center}",
        r"\vspace{0.25cm}",
    ]
    for p in paras:
        out.append(tex_inline(p) + "\n")
    out.extend([
        r"\vspace{0.5cm}",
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


def build_source_doc_line(jami_entry: dict | None) -> str:
    if not jami_entry:
        return ""
    present_keys = [k for k in (jami_entry.get("sources") or []) if k in ("shamil", "sano", "nashaa")]
    present_labels = [lbl for k, lbl in BOOK_KEY_LABELS_PDF if k in present_keys]
    absent_labels = [lbl for k, lbl in BOOK_KEY_LABELS_PDF if k not in present_keys]
    if not present_labels:
        return (
            "مصدر التحرير: حُرِّرت مادة «الجامع» من التحبير والشروح التسعة؛ "
            "ولم يرد هذا المصطلح في الملفات الثلاثة المفرّغة (الشامل • معجم سانو • المصطلحات الأصولية التاريخية)."
        )
    if not absent_labels:
        return f"مصادر التحرير: {' • '.join(present_labels)}."
    return (
        f"مصادر التحرير: {' • '.join(present_labels)} — "
        f"ولم يرد له مدخل مستقل في: {' • '.join(absent_labels)}."
    )


def render_term_tex(t: dict, jami_entry: dict | None, is_last_in_bab: bool) -> str:
    tid = int(t["id"])
    term_title = strip_fn_tokens(t["term"])
    book_text = strip_fn_tokens(t.get("bookText") or "")
    definition = strip_fn_tokens(t.get("definition") or "")
    note = strip_fn_tokens(t.get("note") or "")
    related_issues = [int(x) for x in (t.get("relatedIssues") or []) if str(x).isdigit()]

    # Keep title firmly attached to the start of its body
    out = [
        r"\safeneedspace{7.5\baselineskip}",
        r"\phantomsection",
        rf"\label{{term-{tid}}}",
        rf"\pdfbookmark[1]{{{bookmark_esc(f'{tid}. {term_title}')}}}{{bm-term-{tid}}}",
        r"\begin{termtitlebox}",
        rf"\textcolor{{darkgold}}{{\fontsize{{12pt}}{{18pt}}\selectfont [{to_ar_num(tid)}]}} \hspace{{3pt}} " + tex_inline(term_title),
        r"\end{termtitlebox}",
    ]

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
        sec_defs = [
            ("١", "تعريف المصطلح لغةً واصطلاحاً:", jami_entry.get("def") or ""),
            ("٢", "المعنى الإجمالي للمصطلح (مع الأمثلة):", jami_entry.get("meaning") or ""),
            ("٣", "إطلاقات المصطلح:", jami_entry.get("usages") or ""),
        ]
        out.append(r"\begin{jamibox}")
        out.append(r"\jamititlehdr{" + tex_esc(BOOK_TITLE_PLAIN) + "}")
        for num_ar, lbl, body in sec_defs:
            body_clean = strip_fn_tokens(body)
            if not body_clean:
                continue
            paras = [p.strip() for p in re.split(r"\n{2,}", body_clean) if p.strip()]
            out.append(rf"\jamisechdr{{{num_ar}}}{{{tex_esc(lbl)}}}")
            for p_idx, para in enumerate(paras):
                indent_cmd = r"\noindent " if p_idx == 0 else r"\hspace*{0.35cm}"
                out.append(indent_cmd + tex_inline(para) + r"\par\vspace{2pt}")
        out.append(r"\end{jamibox}")

    doc_line = build_source_doc_line(jami_entry)
    if doc_line:
        out.append(
            r"\noindent{\fontsize{10.2pt}{15.5pt}\selectfont\textcolor{mutedgray}{"
            + tex_inline(doc_line) + r"}}\par\vspace{2pt}"
        )

    if related_issues:
        if len(related_issues) == 1:
            ref_txt = f"مسألة [{to_ar_num(related_issues[0])}]"
        else:
            joined = "، ".join(to_ar_num(x) for x in related_issues)
            ref_txt = f"المسائل [{joined}]"
        out.append(
            r"\noindent{\fontsize{11.4pt}{17pt}\selectfont\textcolor{mutedgray}{\bfseries انظر المسألة في الشرح الكبير:} "
            + r"\textcolor{burgundy}{\bfseries " + tex_esc(ref_txt) + r"}}\par"
        )

    if not is_last_in_bab:
        out.append(r"\termdivider")
    else:
        out.append(r"\vspace{4pt}")

    return "\n".join(out)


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
    ]
    for bab_num, _cat_key, cat_label, cat_terms in babs:
        bab_ord = BAB_ORDINALS.get(bab_num, f"الباب {to_ar_num(bab_num)}")
        out.append(rf"\idxbabentry{{bab-{bab_num}}}{{{tex_esc(f'{bab_ord}: {cat_label} ({len(cat_terms)} مصطلحاً)')}}}")
        for t in cat_terms:
            tid = int(t["id"])
            title = strip_fn_tokens(t["term"])
            out.append(rf"\hspace*{{0.4cm}}\idxentry{{term-{tid}}}{{\textcolor{{darkgold}}{{[{to_ar_num(tid)}]}} {tex_esc(title)}}}{{1.2pt}}")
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


def build_full_tex(terms: list[dict], jami_terms: dict[str, dict], cover_jpg: Path) -> str:
    # Group 435 terms into canonical 10 Babs in their site order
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
        # PAGE 1: FULL-BLEED HERITAGE COVER
        r"\thispagestyle{empty}",
        r"\pdfbookmark[0]{الغلاف}{bm-cover}",
        r"\begin{tikzpicture}[remember picture,overlay]",
        r"  \fill[emerald] (current page.south west) rectangle (current page.north east);",
        r"  \node[anchor=center,inner sep=0pt] at (current page.center) {%",
        rf"    \includegraphics[width=\paperwidth,height=\paperheight]{{{cover_abs}}}%",
        r"  };",
        r"\end{tikzpicture}",
        r"\mbox{}\clearpage",
        # PAGE 2: INTERIOR TITLE PAGE
        r"\newgeometry{top=2.3cm,bottom=2.3cm,left=2.1cm,right=2.1cm}",
        r"\thispagestyle{empty}",
        r"\pdfbookmark[0]{صفحة العنوان}{bm-title}",
        r"\begin{tikzpicture}[remember picture,overlay]",
        r"  \draw[burgundy,line width=2pt] ([xshift=1.35cm,yshift=1.35cm]current page.south west) rectangle ([xshift=-1.35cm,yshift=-1.35cm]current page.north east);",
        r"  \draw[gold,line width=0.9pt] ([xshift=1.52cm,yshift=1.52cm]current page.south west) rectangle ([xshift=-1.52cm,yshift=-1.52cm]current page.north east);",
        r"\end{tikzpicture}",
        r"\begin{center}",
        r"  {\fontsize{14pt}{20pt}\selectfont\textcolor{burgundy}{بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ}}\\[0.45cm]",
        r"  {\fontsize{13pt}{19pt}\selectfont\textcolor{darkgold}{\bfseries " + tex_esc(BOOK_SERIES) + r"}}",
        r"  \vfill",
        r"  {\titlefont\fontsize{30pt}{44pt}\selectfont\textcolor{burgundy}{" + tex_esc(BOOK_TITLE_MAIN_VOC) + r"}}\\[0.45cm]",
        r"  {\fontsize{14.5pt}{22pt}\selectfont\textcolor{emerald}{\bfseries " + tex_esc(BOOK_SUBTITLE) + r"}}\\[0.55cm]",
        r"  \begin{tikzpicture}",
        r"    \draw[inkblack,line width=0.8pt] (0,0.06) -- (6.5,0.06);",
        r"    \draw[burgundy,line width=1.2pt] (0,-0.06) -- (6.5,-0.06);",
        r"  \end{tikzpicture}\\[0.65cm]",
        r"  {\fontsize{13pt}{22pt}\selectfont\textcolor{mutedgray}{يستوعب " + tex_esc(f"{len(terms)} مصطلحاً أصولياً في ١٠ أبواب وملحق ختامي") + r"\\[3pt]"
        + tex_esc(f"مع الملخص العلمي الموحّد ({len(jami_terms)} مصطلحاً) وفهرس موضوعي وكشّاف هجائي") + r"}}",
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

    # Introduction
    parts.extend(build_intro_tex(len(terms), len(jami_terms)))

    # 10 Babs + 435 terms
    for bab_num, cat_key, cat_label, cat_terms in babs:
        parts.extend(build_bab_opener_tex(bab_num, cat_key, cat_label, cat_terms))
        for idx, t in enumerate(cat_terms):
            je = jami_terms.get(str(t["id"]))
            parts.append(render_term_tex(t, je, is_last_in_bab=(idx == len(cat_terms) - 1)))

    # End-of-book Indexes (Thematic + Alphabetical)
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
        # Two passes so \pageref, bookmarks, and both end-of-book indexes are 100% resolved
        for pass_num in (1, 2):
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
    terms, jami_terms = load_data()
    print(f"Loaded {len(terms)} glossary terms and {len(jami_terms)} Jami summaries.")

    cover_jpg = generate_cover_assets(len(terms), len(jami_terms))
    tex_src = build_full_tex(terms, jami_terms, cover_jpg)
    compile_xelatex(tex_src, PDF_OUT_PATH)

    doc = pymupdf.open(str(PDF_OUT_PATH))
    total_pages = len(doc)
    toc = doc.get_toc()
    rect = doc[0].rect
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
        "coverWebp": "assets/covers/jami_terms/cover.webp",
        "coverPng": "assets/covers/jami_terms/cover.png",
        "coverPrintJpg": "assets/covers/jami_terms/cover_print.jpg",
        "pages": total_pages,
        "pdfSizeBytes": size_bytes,
        "pdfSizeMB": size_mb,
        "termsCount": len(terms),
        "jamiSummarizedCount": len(jami_terms),
        "categoriesCount": len({str(t["category"]) for t in terms}),
        "bookmarksCount": len(toc),
        "pageDimensionsPt": [round(rect.width, 2), round(rect.height, 2)],
        "engine": "XeLaTeX + polyglossia/bidi + tikz + tcolorbox + hyperref",
    }
    MANIFEST_OUT_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        f"\nSUCCESS: Built {PDF_OUT_PATH}\n"
        f"  Pages: {total_pages} | Size: {size_mb:.2f} MB ({size_bytes:,} bytes) | "
        f"Bookmarks: {len(toc)} | Total time: {time.time() - t_start:.1f}s"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
