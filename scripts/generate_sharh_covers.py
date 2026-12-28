#!/usr/bin/env python3
"""
Generate serene, natural luxury leather hardcover covers (Royal Emerald #163832
+ Antique Metallic Gold #C5A059/#D4AF37 + genuine hand-lettered Thuluth calligraphy
extracted from assets/sharh_muwahhad_cover.jpg) for all 7 printed volumes of:
  «الشَّرْحُ المُوَحَّدُ — الشرح الكبير على مختصر التحرير»

Design & Engine:
- Harmonized with «تطور المسائل الأصولية عند الحنابلة» (WeasyPrint + Pango/HarfBuzz
  shaping, classic arched medallion, serene chamfered volume cartouche, calm spacing).
- Authentic leather hardcover finish: subtle pebble leather grain, soft natural
  overhead lighting, and a realistic recessed vertical spine-hinge crease on the right.
- Zero detached/floating diacritics: uses the original master Thuluth calligraphy
  for «الشَّرْحُ المُوَحَّدُ» and calm, balanced Arabic typography for volume titles & chapters.

Outputs per volume (exact 17 × 24 cm aspect ratio):
  - assets/covers/sharh_muwahhad/vol_{n}_print.jpg  (2008×2835 px @ 300 DPI for XeLaTeX PDF Page 1)
  - assets/covers/sharh_muwahhad/vol_{n}.webp       (680×960 px Retina web thumbnail)
  - assets/covers/sharh_muwahhad/vol_{n}.png        (680×960 px PNG fallback)
"""

from __future__ import annotations

import base64
import html
import json
import pathlib
from io import BytesIO

import numpy as np
import pymupdf
import weasyprint
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLAN_PATH = ROOT / "data" / "mutairi_810" / "printed_volumes_plan.json"
PLAN_PATH_FALLBACK = ROOT / "data" / "unified" / "printed_volumes_plan.json"
ORIG_COVER = ROOT / "assets" / "sharh_muwahhad_cover.jpg"
OUT_DIR = ROOT / "assets" / "covers" / "sharh_muwahhad"
CALLIGRAPHY_PNG = OUT_DIR / "title_thuluth_gold.png"

# ---------------------------------------------------------------------------
# Book Title Configuration (Single Source of Truth)
# ---------------------------------------------------------------------------
# Flip BOOK_TITLE_USE_MAIN to False to render covers solely under
# «الشرح الكبير على مختصر التحرير».
BOOK_TITLE_USE_MAIN = True
BOOK_TITLE_MAIN_VOC = "الشَّرْحُ المُوَحَّدُ"
BOOK_TITLE_MAIN_PLAIN = "الشرح الموحّد"
BOOK_TITLE_CONJUNCTION = "أو"
BOOK_TITLE_SUB_VOC = "الشَّرْحُ الكَبِيرُ عَلَى مُخْتَصَرِ التَّحْرِيرِ"
BOOK_TITLE_SUB_PLAIN = "الشرح الكبير على مختصر التحرير"
BOOK_AUTHOR = "عبد الله أحمد الحريتي"

AMIRI_REG = pathlib.Path("/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Regular.ttf")
AMIRI_BOLD = pathlib.Path("/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Bold.ttf")

AR_TRANS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def to_ar(n) -> str:
    return str(n).translate(AR_TRANS)


def extract_master_thuluth_gold() -> pathlib.Path:
    """Extract the master hand-lettered Thuluth «الشَّرْحُ المُوَحَّدُ» from the original
    cover cleanly (zero border specks, smooth anti-aliased alpha, embossed antique gold).
    """
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    im = Image.open(ORIG_COVER).convert("RGB")
    arr = np.array(im, dtype=np.float32)

    # Interior ivory region strictly inside the original cartouche
    roi = arr[552:782, 392:1108]
    cr, cg, cb = roi[:, :, 0], roi[:, :, 1], roi[:, :, 2]

    # Burgundy ink distance from warm ivory background (~250, 246, 236)
    dist_bg = np.sqrt(((250 - cr) * 0.45) ** 2 + ((246 - cg) * 1.0) ** 2 + ((236 - cb) * 0.95) ** 2)
    alpha = np.clip((dist_bg - 18.0) / 162.0, 0.0, 1.0)

    # Mask extreme 22×22 corner triangles so no cartouche curve speck can ever enter
    rh, rw = alpha.shape
    yy, xx = np.ogrid[:rh, :rw]
    corner_cut = (
        (xx + yy < 28)
        | ((rw - 1 - xx) + yy < 28)
        | (xx + (rh - 1 - yy) < 28)
        | ((rw - 1 - xx) + (rh - 1 - yy) < 28)
    )
    alpha = np.where(corner_cut, 0.0, alpha)

    # Trim tightly with clean 10px margin
    ys, xs = np.where(alpha > 0.12)
    y0, y1 = max(0, int(ys.min()) - 8), min(rh, int(ys.max()) + 8)
    x0, x1 = max(0, int(xs.min()) - 10), min(rw, int(xs.max()) + 10)
    alpha = alpha[y0:y1, x0:x1]
    alpha_u8 = (np.clip(alpha, 0.0, 1.0) * 255).astype(np.uint8)

    H, W = alpha_u8.shape
    y_grad = np.linspace(0.0, 1.0, H)[:, None]
    # Luminous antique champagne-gold vertical foil sheen
    gold_r = np.interp(y_grad, [0.0, 0.34, 0.72, 1.0], [250, 228, 198, 242])
    gold_g = np.interp(y_grad, [0.0, 0.34, 0.72, 1.0], [240, 194, 158, 218])
    gold_b = np.interp(y_grad, [0.0, 0.34, 0.72, 1.0], [198, 110, 72, 142])

    out = np.zeros((H, W, 4), dtype=np.uint8)
    out[:, :, 0] = np.broadcast_to(gold_r, (H, W)).astype(np.uint8)
    out[:, :, 1] = np.broadcast_to(gold_g, (H, W)).astype(np.uint8)
    out[:, :, 2] = np.broadcast_to(gold_b, (H, W)).astype(np.uint8)
    out[:, :, 3] = alpha_u8

    Image.fromarray(out, "RGBA").save(CALLIGRAPHY_PNG)
    return CALLIGRAPHY_PNG


def _format_volume_chapters(vol_spec: dict) -> str:
    """Extract clean, balanced book/section scope directly from printed_volumes_plan.json."""
    items = vol_spec.get("books") or vol_spec.get("sections") or []
    parts: list[str] = []
    many = len(items) >= 4
    for s in items:
        hdr = str(s.get("header") or s.get("title") or "").strip()
        is_cont = bool(s.get("is_continuation"))
        short = hdr.split(":", 1)[1].strip() if (many and ":" in hdr) else hdr
        if is_cont:
            base = hdr.split(":", 1)[1].strip() if ":" in hdr else hdr
            parts.append(f"تتمة {base}")
        else:
            parts.append(short)
    return " • ".join(parts)


def _corner_arabesque_paths() -> str:
    """Classic slender gilded corner ornament harmonized with Tatawwur covers."""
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
    """Natural emerald leather cover SVG (170×240 mm) with realistic right spine-hinge
    crease, calm Islamic geometric blind-tooling, slender classic border, arched medallion,
    and serene chamfered volume cartouche.
    """
    vw, vh = 170.0, 240.0
    # Shift visual artwork slightly left by 1.8mm to naturally respect the right binding hinge crease
    cx = 83.2
    m_left = 8.2
    m_right = 11.4  # extra room on right for the realistic recessed spine-hinge groove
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
    <!-- Soft natural overhead studio light on deep royal emerald leather -->
    <radialGradient id="leatherBg" cx="46%" cy="38%" r="74%" fx="44%" fy="34%">
      <stop offset="0%" stop-color="#214E46"/>
      <stop offset="48%" stop-color="#163832"/>
      <stop offset="84%" stop-color="#0F2924"/>
      <stop offset="100%" stop-color="#0A1D19"/>
    </radialGradient>

    <!-- Realistic soft ambient bookbinding vignette -->
    <radialGradient id="bookVignette" cx="48%" cy="46%" r="68%">
      <stop offset="0%" stop-color="#000000" stop-opacity="0"/>
      <stop offset="72%" stop-color="#061411" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#030D0B" stop-opacity="0.46"/>
    </radialGradient>

    <!-- Realistic recessed right spine-hinge groove (حزّ الكعب الجانبي للكتاب العربي) -->
    <linearGradient id="spineHinge" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#000000" stop-opacity="0"/>
      <stop offset="16%" stop-color="#E8D299" stop-opacity="0.08"/>
      <stop offset="32%" stop-color="#030C0A" stop-opacity="0.52"/>
      <stop offset="46%" stop-color="#061613" stop-opacity="0.18"/>
      <stop offset="60%" stop-color="#F2DFAC" stop-opacity="0.11"/>
      <stop offset="82%" stop-color="#081A17" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#030B09" stop-opacity="0.56"/>
    </linearGradient>

    <!-- Subtle left fore-edge board bevel light -->
    <linearGradient id="foreEdgeLight" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#020A08" stop-opacity="0.42"/>
      <stop offset="40%" stop-color="#E6CFA0" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
    </linearGradient>

    <!-- Metallic Antique Gold Gradients -->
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

    <!-- Calm debossed deep emerald medallion fill -->
    <radialGradient id="medallionBg" cx="50%" cy="46%" r="58%">
      <stop offset="0%" stop-color="#193F38" stop-opacity="0.96"/>
      <stop offset="100%" stop-color="#0B211D" stop-opacity="0.98"/>
    </radialGradient>

    <!-- Subtle blind-tooled classical 8-fold Islamic star lattice -->
    <pattern id="islamicBlindTool" width="24" height="24" patternUnits="userSpaceOnUse">
      <g fill="none" stroke="#DFC070" stroke-width="0.28" opacity="0.10">
        <polygon points="12,2.5 14.8,9.2 21.5,12 14.8,14.8 12,21.5 9.2,14.8 2.5,12 9.2,9.2"/>
        <polygon points="5.3,5.3 12,7.8 18.7,5.3 16.2,12 18.7,18.7 12,16.2 5.3,18.7 7.8,12"/>
        <path d="M0,12 L2.5,12 M21.5,12 L24,12 M12,0 L12,2.5 M12,21.5 L12,24"/>
        <circle cx="12" cy="12" r="2.1"/>
      </g>
    </pattern>

    <!-- Organic fine leather grain stipple pattern -->
    <pattern id="leatherGrain" width="6" height="6" patternUnits="userSpaceOnUse">
      <circle cx="1.2" cy="1.4" r="0.45" fill="#071613" opacity="0.22"/>
      <circle cx="4.3" cy="2.1" r="0.38" fill="#2A5E54" opacity="0.14"/>
      <circle cx="2.8" cy="4.6" r="0.42" fill="#071613" opacity="0.18"/>
      <circle cx="5.2" cy="5.1" r="0.35" fill="#2A5E54" opacity="0.12"/>
    </pattern>
  </defs>

  <!-- Leather cover surface layers -->
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#leatherBg)"/>
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#islamicBlindTool)"/>
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#leatherGrain)"/>
  <rect x="0" y="0" width="{vw}" height="{vh}" fill="url(#bookVignette)"/>

  <!-- Realistic bookbinding edge bevel & recessed right spine hinge crease -->
  <rect x="0" y="0" width="4.5" height="{vh}" fill="url(#foreEdgeLight)"/>
  <rect x="{vw - 11.2}" y="0" width="11.2" height="{vh}" fill="url(#spineHinge)"/>

  <!-- Classic slender double metallic-gold perimeter frame -->
  <rect x="{m_left}" y="{m_top}" width="{iw1}" height="{ih1}" fill="none" stroke="url(#goldDiag)" stroke-width="1.25"/>
  <rect x="{m_left + m2_off}" y="{m_top + m2_off}" width="{iw2}" height="{ih2}" fill="none" stroke="#C9A452" stroke-width="0.48" opacity="0.88"/>
  {corners}
  {mid_orn}

  <!-- Top flanking hairlines for Encyclopedia series title (y = 22.0) -->
  <line x1="23.5" y1="22.0" x2="50.5" y2="22.0" stroke="#C9A452" stroke-width="0.45" opacity="0.85"/>
  <line x1="116.0" y1="22.0" x2="143.0" y2="22.0" stroke="#C9A452" stroke-width="0.45" opacity="0.85"/>
  <circle cx="52.0" cy="22.0" r="0.8" fill="#F2DC9B"/>
  <circle cx="114.5" cy="22.0" r="0.8" fill="#F2DC9B"/>

  <!-- Serene Gilded Arched Shamsah / Tughra Medallion cradling Master Thuluth Title (centered at y = 76) -->
  <g transform="translate({cx}, 76)">
    <ellipse cx="0" cy="0" rx="63" ry="38.5" fill="#D4AF37" opacity="0.05"/>
    <path d="M 0,-40.5 C 12,-35.5 28,-36.5 44,-31.5 C 57,-27.5 62.5,-16.2 62.5,0 C 62.5,16.2 57,27.5 44,31.5 C 28,36.5 12,35.5 0,40.5
             C -12,35.5 -28,36.5 -44,31.5 C -57,27.5 -62.5,16.2 -62.5,0 C -62.5,-16.2 -57,-27.5 -44,-31.5 C -28,-36.5 -12,-35.5 0,-40.5 Z"
          fill="url(#medallionBg)" stroke="url(#goldDiag)" stroke-width="1.35"/>
    <path d="M 0,-36.8 C 11,-32.2 26,-33.0 41,-28.3 C 52.8,-24.5 58.3,-14.7 58.3,0 C 58.3,14.7 52.8,24.5 41,28.3 C 26,33.0 11,32.2 0,36.8
             C -11,32.2 -26,33.0 -41,28.3 C -52.8,24.5 -58.3,14.7 -58.3,0 C -58.3,-14.7 -52.8,-24.5 -41,-28.3 C -26,-33.0 -11,-32.2 0,-36.8 Z"
          fill="none" stroke="#DFC070" stroke-width="0.52" stroke-dasharray="1.4,0.85" opacity="0.86"/>
    <!-- Crown & pendant finials -->
    <path d="M 0,-46.0 L 3.7,-40.5 L 0,-37.7 L -3.7,-40.5 Z" fill="#E4C678"/>
    <circle cx="0" cy="-47.3" r="1.0" fill="#FAF0C3"/>
    <path d="M 0,46.0 L 3.7,40.5 L 0,37.7 L -3.7,40.5 Z" fill="#E4C678"/>
    <circle cx="0" cy="47.3" r="1.0" fill="#FAF0C3"/>
    <!-- Left & right side finials -->
    <polygon points="-66.8,0 -62.5,-2.7 -60.0,0 -62.5,2.7" fill="#E4C678"/>
    <polygon points="66.8,0 62.5,-2.7 60.0,0 62.5,2.7" fill="#E4C678"/>
    {"" if not BOOK_TITLE_USE_MAIN else '''<!-- Flanking fine hairlines cradling the conjunction «أو» inside medallion -->
    <line x1="-36" y1="8.5" x2="-9.5" y2="8.5" stroke="url(#goldH)" stroke-width="0.45" opacity="0.82"/>
    <line x1="9.5" y1="8.5" x2="36" y2="8.5" stroke="url(#goldH)" stroke-width="0.45" opacity="0.82"/>
    <circle cx="-8.0" cy="8.5" r="0.65" fill="#F2DC9B"/>
    <circle cx="8.0" cy="8.5" r="0.65" fill="#F2DC9B"/>'''}
  </g>

  <!-- Serene Chamfered-Corner Volume Cartouche (centered at y = 160) -->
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

  <!-- Lower Finial Divider above Author (y = 196.5) -->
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


def build_cover_html(vol_spec: dict, callig_b64: str) -> str:
    vol_plain = html.escape(str(vol_spec.get("vol_label_plain") or ""))
    chapters_raw = _format_volume_chapters(vol_spec)
    chapters = html.escape(chapters_raw)

    chap_len = len(chapters_raw)
    if chap_len > 75:
        chap_fs = "10.3pt"
        vol_top = "147.2mm"
    elif chap_len > 48:
        chap_fs = "11.2pt"
        vol_top = "147.8mm"
    else:
        chap_fs = "12.5pt"
        vol_top = "150.5mm"

    svg_bg = _build_cover_svg_layer()

    if BOOK_TITLE_USE_MAIN:
        medallion_title_html = f"""    <div class="callig-wrap">
      <img class="callig-img" src="data:image/png;base64,{callig_b64}" alt="{html.escape(BOOK_TITLE_MAIN_PLAIN)}"/>
    </div>
    <div class="medallion-conj">{html.escape(BOOK_TITLE_CONJUNCTION)}</div>
    <div class="medallion-sub">{html.escape(BOOK_TITLE_SUB_PLAIN)}</div>"""
    else:
        medallion_title_html = f"""    <div class="medallion-solo-wrap">
      <div class="medallion-solo-inner">{html.escape(BOOK_TITLE_SUB_VOC)}</div>
    </div>"""

    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8"/>
<style>
  @page {{
    size: 170mm 240mm;
    margin: 0;
  }}
  @font-face {{
    font-family: 'AmiriCover';
    src: url('file://{AMIRI_REG}') format('truetype');
    font-weight: 400;
    font-style: normal;
  }}
  @font-face {{
    font-family: 'AmiriCover';
    src: url('file://{AMIRI_BOLD}') format('truetype');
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
    top: 0;
    left: 0;
    width: 170mm;
    height: 240mm;
    display: block;
  }}

  /* Text layers centered cleanly on visual center cx = 83.2mm (accounting for right spine hinge) */
  .series-top {{
    position: absolute;
    top: 16.8mm;
    left: 0;
    width: 166.4mm;
    text-align: center;
    font-size: 12.2pt;
    font-weight: 700;
    color: #F4DFA2;
    letter-spacing: 0.2px;
  }}

  /* Master Thuluth Calligraphy + «أو» + Subtitle inside Arched Medallion */
  .callig-wrap {{
    position: absolute;
    top: 47.0mm;
    left: 0;
    width: 166.4mm;
    text-align: center;
  }}
  .callig-img {{
    width: 90mm;
    height: auto;
    display: inline-block;
    filter: drop-shadow(0 0.7mm 1.1mm rgba(2, 10, 8, 0.72));
  }}
  .medallion-conj {{
    position: absolute;
    top: 80.3mm;
    left: 0;
    width: 166.4mm;
    text-align: center;
    font-size: 13.5pt;
    font-weight: 700;
    line-height: 8.4mm;
    color: #EED58B;
    text-shadow: 0 0.3mm 0.7mm rgba(2, 10, 8, 0.75);
  }}
  .medallion-sub {{
    position: absolute;
    top: 91.5mm;
    left: 0;
    width: 166.4mm;
    text-align: center;
    font-size: 14.2pt;
    font-weight: 700;
    color: #FAF0D1;
    text-shadow: 0 0.35mm 0.8mm rgba(2, 10, 8, 0.75);
  }}
  .medallion-solo-wrap {{
    position: absolute;
    top: 51mm;
    left: 26mm;
    width: 114.4mm;
    height: 50mm;
    display: table;
  }}
  .medallion-solo-inner {{
    display: table-cell;
    vertical-align: middle;
    text-align: center;
    font-size: 22pt;
    font-weight: 700;
    line-height: 1.65;
    color: #F6E2A4;
    text-shadow: 0 0.45mm 0.9mm rgba(2, 10, 8, 0.75);
  }}

  /* Quiet descriptive line beneath the medallion */
  .desc-line {{
    position: absolute;
    top: 125.0mm;
    left: 14mm;
    width: 138.4mm;
    text-align: center;
    font-size: 10.6pt;
    font-weight: 400;
    line-height: 1.55;
    color: #EADBB8;
  }}

  /* Serene Volume Panel Text (centered dead-center inside lower cartouche at cx = 83.2mm, cy = 160mm) */
  .vol-box {{
    position: absolute;
    top: {vol_top};
    left: 30.0mm;
    width: 106.4mm;
    text-align: center;
  }}
  .vol-box-inner {{
    width: 100%;
    text-align: center;
    padding: 0 2.0mm;
  }}
  .vol-num {{
    font-size: 22pt;
    font-weight: 700;
    line-height: 1.25;
    color: #F6E2A4;
    margin-bottom: 2.4mm;
  }}
  .vol-chapters {{
    font-size: {chap_fs};
    font-weight: 700;
    line-height: 1.56;
    color: #FAF4E3;
  }}

  /* Bottom Author & Date Signature */
  .author-block {{
    position: absolute;
    top: 201.8mm;
    left: 0;
    width: 166.4mm;
    text-align: center;
  }}
  .author-lbl {{
    font-size: 10pt;
    font-weight: 400;
    color: #DBC383;
    line-height: 1.25;
  }}
  .author-name {{
    font-size: 15.5pt;
    font-weight: 700;
    color: #FAF3DF;
    line-height: 1.4;
    margin-top: 0.4mm;
  }}
  .author-date {{
    font-size: 9.8pt;
    font-weight: 400;
    color: #D7BD79;
    line-height: 1.3;
    margin-top: 0.8mm;
    letter-spacing: 0.4px;
  }}
</style>
</head>
<body>
  <div class="page">
    {svg_bg}
    <div class="series-top">موسوعة الأصول الحنبلية</div>
{medallion_title_html}
    <div class="desc-line">شرح تأصيلي جامع ومحرّر من عشرة شروح ومصادر أصولية حنبلية معتمدة</div>
    <div class="vol-box">
      <div class="vol-box-inner">
        <div class="vol-num">{vol_plain}</div>
        <div class="vol-chapters">{chapters}</div>
      </div>
    </div>
    <div class="author-block">
      <div class="author-lbl">إعداد</div>
      <div class="author-name">{html.escape(BOOK_AUTHOR)}</div>
      <div class="author-date">١٤٤٨ هـ — ٢٠٢٦ م</div>
    </div>
  </div>
</body>
</html>
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    extract_master_thuluth_gold()
    callig_b64 = base64.b64encode(CALLIGRAPHY_PNG.read_bytes()).decode("ascii")

    plan_file = PLAN_PATH if PLAN_PATH.exists() else PLAN_PATH_FALLBACK
    plan = json.loads(plan_file.read_text(encoding="utf-8"))
    for vol_spec in plan["volumes"]:
        vol_num = int(vol_spec["vol"])
        html_src = build_cover_html(vol_spec, callig_b64)
        pdf_bytes = weasyprint.HTML(string=html_src, base_url=str(ROOT)).write_pdf()

        # Rasterize exact 300 DPI (2008×2835 px) for XeLaTeX PDF Page 1
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        pix = doc[0].get_pixmap(dpi=300, alpha=False)
        im_full = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        doc.close()

        print_jpg = OUT_DIR / f"vol_{vol_num}_print.jpg"
        im_full.save(
            print_jpg,
            format="JPEG",
            quality=94,
            optimize=True,
            subsampling=0,
            dpi=(300, 300),
        )

        # Retina web thumbnails (680×960 px — exact 17:24 ratio)
        im_web = im_full.resize((680, 960), Image.Resampling.LANCZOS)
        web_webp = OUT_DIR / f"vol_{vol_num}.webp"
        web_png = OUT_DIR / f"vol_{vol_num}.png"
        im_web.save(web_webp, format="WEBP", quality=88, method=6)
        im_web.save(web_png, format="PNG", optimize=True)

        print(
            f"✓ Vol {vol_num}: print={print_jpg.stat().st_size/1024:.0f} KB "
            f"({im_full.size[0]}x{im_full.size[1]}), "
            f"webp={web_webp.stat().st_size/1024:.0f} KB, "
            f"png={web_png.stat().st_size/1024:.0f} KB | "
            f"chapters={_format_volume_chapters(vol_spec)}"
        )


if __name__ == "__main__":
    main()
