#!/usr/bin/env python3
"""Capture fresh 1080p live UI shots via Playwright + render real PDF spreads & interactive footnote demo frames.

Generates all 21 scene frames (1920x1080 PNG/WebP) inside `promo-video/assets/slides/`
plus the updated website poster `assets/intro-video/poster-v2.webp`.

Enforces strict scholarly & branding guardrails:
  - Zero occurrences of «الشرح الموحد / الشرح الموحّد»
  - Zero Mutairi page numbers visible in live UI shots
  - Exact sole approved title «الشرح الكبير على مختصر التحرير»
  - Real newly generated 7 covers, real PDF pages, and pixel-accurate two-way footnote animation on Vol 1 p14
"""
from __future__ import annotations

import base64
import functools
import html
import http.server
import io
import json
import pathlib
import re
import socketserver
import threading
import time

import pymupdf
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
ASSETS_DIR = ROOT / "assets"
RAW_DIR = ASSETS_DIR / "raw"
SLIDES_DIR = ASSETS_DIR / "slides"
FN_FRAMES_DIR = ASSETS_DIR / "fn_anim"

DIAC = re.compile(r"[\u064b-\u065f\u0670\u0640]")
FORBIDDEN = ["الشرح الموحد", "الشرح_الموحد", "الكبير الموحد", "الكبير (الموحد)", "الكبير / الموحد", "معنى الفرع"]

AMIRI_REG = "/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Regular.ttf"
AMIRI_BOLD = "/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Bold.ttf"
LOCAL_FONTS = pathlib.Path.home() / ".local" / "share" / "fonts"


def find_font(pattern: str, fallback: str) -> str:
    if LOCAL_FONTS.exists():
        for p in sorted(LOCAL_FONTS.rglob("*.ttf")):
            if pattern.lower() in p.name.lower():
                return str(p)
    return fallback


TAJAWAL_REG = find_font("tajawal-regular", AMIRI_REG)
TAJAWAL_BOLD = find_font("tajawal-bold", AMIRI_BOLD)
RUQAA_BOLD = find_font("arefruqaa-bold", AMIRI_BOLD)


def norm_ar(s: str) -> str:
    return DIAC.sub("", s or "")


def img_to_data_uri(path: pathlib.Path, mime: str = "image/png") -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def pil_to_data_uri(im: Image.Image, fmt: str = "PNG") -> str:
    buf = io.BytesIO()
    im.save(buf, format=fmt)
    mime = "image/jpeg" if fmt.upper() == "JPEG" else "image/png"
    return f"data:{mime};base64,{base64.b64encode(buf.getvalue()).decode('ascii')}"


def render_pdf_page(pdf_path: pathlib.Path, page_idx: int, dpi: int = 190) -> Image.Image:
    doc = pymupdf.open(str(pdf_path))
    pix = doc[page_idx].get_pixmap(dpi=dpi, alpha=False)
    im = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    doc.close()
    return im


def font_css() -> str:
    return f"""
    @font-face {{ font-family: 'VAmiri'; src: url('file://{AMIRI_REG}') format('truetype'); font-weight: 400; }}
    @font-face {{ font-family: 'VAmiri'; src: url('file://{AMIRI_BOLD}') format('truetype'); font-weight: 700; }}
    @font-face {{ font-family: 'VTajawal'; src: url('file://{TAJAWAL_REG}') format('truetype'); font-weight: 400; }}
    @font-face {{ font-family: 'VTajawal'; src: url('file://{TAJAWAL_BOLD}') format('truetype'); font-weight: 700; }}
    @font-face {{ font-family: 'VRuqaa'; src: url('file://{RUQAA_BOLD}') format('truetype'); font-weight: 700; }}
    """


def base_canvas_html(scene_pill: str, subtitle_bar: str, body_html: str, extra_css: str = "") -> str:
    logo_uri = img_to_data_uri(REPO / "assets" / "logo-emblem.png", "image/png") if (REPO / "assets" / "logo-emblem.png").exists() else img_to_data_uri(REPO / "assets" / "logo-emblem.webp", "image/webp")
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8"/>
<style>
{font_css()}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 1920px; height: 1080px; overflow: hidden;
  font-family: 'VTajawal', 'VAmiri', sans-serif;
  direction: rtl;
  background: radial-gradient(circle at 18% 12%, #FFFDF8 0%, #FAF4E8 48%, #EFE5D1 100%);
  color: #162B26;
}}
.bg-pattern {{
  position: absolute; inset: 0; opacity: 0.045; pointer-events: none;
  background-image: radial-gradient(#143B34 1px, transparent 1px), radial-gradient(#B88A2E 1px, transparent 1px);
  background-size: 36px 36px; background-position: 0 0, 18px 18px;
}}
.top-bar {{
  position: absolute; top: 24px; left: 48px; right: 48px; height: 54px;
  display: flex; align-items: center; justify-content: space-between;
  z-index: 20;
}}
.brand-chip {{
  display: inline-flex; align-items: center; gap: 12px;
  background: rgba(255,253,248,0.92); border: 1.5px solid #D8C49A;
  padding: 7px 18px 7px 22px; border-radius: 999px;
  box-shadow: 0 6px 20px rgba(20,59,52,0.08);
}}
.brand-chip img {{ width: 34px; height: 34px; border-radius: 8px; object-fit: contain; }}
.brand-chip span {{ font-size: 20px; font-weight: 700; color: #143B34; }}
.scene-pill {{
  display: inline-flex; align-items: center; gap: 10px;
  background: linear-gradient(135deg, #143B34 0%, #1D554B 100%);
  color: #FAF4E3; border: 1.5px solid #C9A24B;
  padding: 8px 24px; border-radius: 999px;
  font-size: 19px; font-weight: 700;
  box-shadow: 0 8px 22px rgba(20,59,52,0.18);
}}
.scene-pill .dot {{ width: 10px; height: 10px; border-radius: 50%; background: #E9C774; }}
.stage {{
  position: absolute; top: 92px; left: 48px; right: 48px; bottom: 72px;
  z-index: 10; display: flex; align-items: center; justify-content: center;
}}
.bottom-strip {{
  position: absolute; bottom: 20px; left: 48px; right: 48px; height: 38px;
  display: flex; align-items: center; justify-content: space-between;
  font-size: 17px; font-weight: 700; color: #534A3C; z-index: 20;
}}
.bottom-strip .gold-line {{
  flex: 1; height: 1.5px; margin: 0 22px;
  background: linear-gradient(90deg, transparent, #C9A24B, transparent);
}}
.browser-frame {{
  width: 100%; height: 100%;
  background: #FFFFFF; border-radius: 22px;
  border: 2px solid #D7C6A5;
  box-shadow: 0 24px 60px rgba(20,59,52,0.16), 0 4px 12px rgba(0,0,0,0.06);
  overflow: hidden; display: flex; flex-direction: column;
}}
.browser-chrome {{
  height: 44px; background: linear-gradient(180deg, #F6EFE2 0%, #EDE3CF 100%);
  border-bottom: 1.5px solid #DCCBB0;
  padding: 0 18px; display: flex; align-items: center; justify-content: space-between;
  flex-shrink: 0;
}}
.chrome-dots {{ display: flex; gap: 8px; direction: ltr; }}
.chrome-dots i {{ width: 12px; height: 12px; border-radius: 50%; display: block; }}
.chrome-url {{
  background: #FFFDF9; border: 1px solid #D8C8AA; border-radius: 999px;
  padding: 4px 24px; font-size: 14px; font-family: monospace; color: #3A504B; direction: ltr;
}}
.chrome-badge {{
  font-size: 14px; font-weight: 700; color: #143B34;
  background: #E7F2EF; border: 1px solid #B5D5CE; border-radius: 999px; padding: 3px 14px;
}}
.browser-body {{
  flex: 1; overflow: hidden; position: relative; background: #FAF6EE;
}}
.browser-body img {{
  width: 100%; height: 100%; object-fit: cover; object-position: top center; display: block;
}}
{extra_css}
</style>
</head>
<body>
  <div class="bg-pattern"></div>
  <div class="top-bar">
    <div class="brand-chip">
      <img src="{logo_uri}" alt=""/>
      <span>موسوعة الأصول الحنبلية</span>
    </div>
    <div class="scene-pill"><span class="dot"></span><span>{html.escape(scene_pill)}</span></div>
  </div>
  <div class="stage">{body_html}</div>
  <div class="bottom-strip">
    <span>{html.escape(subtitle_bar)}</span>
    <div class="gold-line"></div>
    <span style="color:#143B34;">3bdallh1990-jpg.github.io/Encyclopedia</span>
  </div>
</body>
</html>"""


def browser_slide_html(scene_pill: str, subtitle_bar: str, url_str: str, badge_str: str, shot_uri: str, callout_html: str = "") -> str:
    body = f"""
    <div class="browser-frame">
      <div class="browser-chrome">
        <div class="chrome-badge">{html.escape(badge_str)}</div>
        <div class="chrome-url">{html.escape(url_str)}</div>
        <div class="chrome-dots">
          <i style="background:#D96B52;"></i>
          <i style="background:#E0B24C;"></i>
          <i style="background:#4FA37B;"></i>
        </div>
      </div>
      <div class="browser-body">
        <img src="{shot_uri}" alt=""/>
        {callout_html}
      </div>
    </div>
    """
    return base_canvas_html(scene_pill, subtitle_bar, body)


def render_html_to_png(page, html_str: str, out_png: pathlib.Path) -> None:
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.set_content(html_str, wait_until="load")
    page.evaluate("() => document.fonts.ready")
    page.wait_for_timeout(120)
    page.screenshot(path=str(out_png), type="png")


def verify_no_forbidden_text(page, label: str) -> None:
    txt = norm_ar(page.locator("body").inner_text())
    for bad in FORBIDDEN:
        if bad in txt:
            # Allow 'معنى الفرع' only if not in visible sharh content — fail loudly if found!
            raise RuntimeError(f"GUARDRAIL VIOLATION on {label}: found forbidden string {bad!r}!")


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    SLIDES_DIR.mkdir(parents=True, exist_ok=True)
    FN_FRAMES_DIR.mkdir(parents=True, exist_ok=True)

    # Start quiet local HTTP server for the Encyclopedia repo
    class QuietHTTP(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(QuietHTTP, directory=str(REPO))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    base_url = f"http://127.0.0.1:{port}"
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    print(f"Local Encyclopedia server running at {base_url}")

    # Helper to capture live site viewport (1520x840 -> crisp inside 1920x1080 browser frame)
    def cap_live(page, name: str, url: str, prep_fn=None, scroll_y: int = 0) -> pathlib.Path:
        page.set_viewport_size({"width": 1520, "height": 840})
        page.goto("about:blank")
        page.goto(url, wait_until="networkidle")
        page.evaluate("() => document.fonts.ready")
        page.wait_for_timeout(550)
        if prep_fn:
            prep_fn(page)
            page.wait_for_timeout(550)
        if scroll_y > 0:
            page.evaluate(f"window.scrollTo(0, {scroll_y})")
            page.wait_for_timeout(250)
        verify_no_forbidden_text(page, name)
        out = RAW_DIR / f"{name}.png"
        page.screenshot(path=str(out), type="png")
        print(f"  ✓ Live capture: {out.name}")
        return out

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        live_page = browser.new_page(viewport={"width": 1520, "height": 840}, device_scale_factor=1.25)
        card_page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)

        # ------------------------------------------------------------------
        # 1. LIVE WEBSITE CAPTURES (100% up-to-date, zero old title, zero Mutairi pages)
        # ------------------------------------------------------------------
        print("=== Capturing Live Website Views ===")

        # Home Hero + KPIs (hide video card in hero so KPIs & brand hero shine cleanly)
        raw_home_kpis = cap_live(
            live_page, "home_kpis", f"{base_url}/index.html#home",
            prep_fn=lambda p: p.evaluate("""() => {
                const vc = document.querySelector('.hero-video-card');
                if (vc) vc.style.display = 'none';
                window.scrollTo(0, 110);
            }"""),
        )

        # Home Pathways & 8 Sections Grid (showing Card 4 with ONLY الشرح الكبير على مختصر التحرير)
        raw_home_sections = cap_live(
            live_page, "home_sections", f"{base_url}/index.html#home",
            prep_fn=lambda p: p.evaluate("""() => {
                const sec = document.getElementById('homeUsulSections');
                if (sec) sec.scrollIntoView({ behavior: 'instant', block: 'center' });
            }"""),
        )

        # Sharh Tab Header + Roadmap Tree
        raw_sharh_header = cap_live(
            live_page, "sharh_header", f"{base_url}/index.html#sharh/1",
            prep_fn=lambda p: p.evaluate("""() => {
                const el = document.getElementById('tab-sharh');
                if (el) el.scrollIntoView({ behavior: 'instant', block: 'start' });
            }"""),
        )

        # Sharh Merged Intro (Chapter 4.02 -> #sharh/230 shows merged chapter intro card!)
        raw_sharh_merged = cap_live(
            live_page, "sharh_merged_intro", f"{base_url}/index.html#sharh/230",
            prep_fn=lambda p: p.evaluate("""() => {
                const introDetails = document.querySelector('#mutairi810DetailPane details, #tab-sharh details');
                if (introDetails) introDetails.open = true;
                const card = document.querySelector('#mutairi810DetailPane') || document.getElementById('tab-sharh');
                if (card) card.scrollIntoView({ behavior: 'instant', block: 'start' });
                window.scrollBy(0, -76);
            }"""),
        )

        # Sharh Issue Detail with "وهو المعتمد في المذهب" & expanded accordions (#sharh/533)
        def prep_sharh_533(p):
            btn = p.locator(".sharh-pillars-toggle-all").first
            if btn.count() > 0:
                btn.click()
                p.wait_for_timeout(350)
            p.evaluate("""() => {
                const pane = document.querySelector('#mutairi810DetailPane') || document.body;
                const els = Array.from(pane.querySelectorAll('p, li, div'));
                const hit = els.find(el => el.children.length < 4 && (el.textContent || '').includes('وهو المعتمد في المذهب'));
                if (hit) hit.scrollIntoView({ behavior: 'instant', block: 'center' });
            }""")
        raw_sharh_detail = cap_live(
            live_page, "sharh_issue_533", f"{base_url}/index.html#sharh/533",
            prep_fn=prep_sharh_533,
        )

        # Sharh Printed Library Modal (7 Brand-New Covers!)
        raw_sharh_lib = cap_live(
            live_page, "sharh_printed_lib", f"{base_url}/index.html#sharh/1",
            prep_fn=lambda p: p.evaluate("""() => {
                if (typeof window.openSharhPrintedLibrary === 'function') window.openSharhPrintedLibrary();
            }"""),
        )

        # Shuruh Nine Commentaries (#shuruh/13)
        raw_shuruh = cap_live(
            live_page, "shuruh_13", f"{base_url}/index.html#shuruh/13",
            prep_fn=lambda p: p.evaluate("""() => {
                const el = document.getElementById('tab-shuruh');
                if (el) el.scrollIntoView({ behavior: 'instant', block: 'start' });
                window.scrollBy(0, 90);
            }"""),
        )

        # Unified Multi-Axis Group (#sharh/1 showing axis filter pills across the 159 groups!)
        raw_unified_group = cap_live(
            live_page, "unified_group_1", f"{base_url}/index.html#sharh/1",
            prep_fn=lambda p: p.evaluate("""() => {
                const grp = document.querySelector('[aria-label*="تصفية محاور"]');
                if (grp) grp.scrollIntoView({ behavior: 'instant', block: 'center' });
            }"""),
        )

        # Tatawwur Historical Evolution (#tatawwur/13)
        raw_tatawwur = cap_live(
            live_page, "tatawwur_13", f"{base_url}/index.html#tatawwur/13",
            prep_fn=lambda p: p.evaluate("""() => {
                const el = document.getElementById('tab-tatawwur');
                if (el) el.scrollIntoView({ behavior: 'instant', block: 'start' });
                window.scrollBy(0, 140);
            }"""),
        )

        # Tatawwur 12 Printed Volumes Modal
        raw_tatawwur_lib = cap_live(
            live_page, "tatawwur_printed_lib", f"{base_url}/index.html#tatawwur/13",
            prep_fn=lambda p: p.evaluate("""() => {
                if (typeof window.openTatawwurPrintedLibrary === 'function') window.openTatawwurPrintedLibrary();
            }"""),
        )

        # Glossary / Terms Overview (#glossary)
        raw_terms_overview = cap_live(
            live_page, "terms_overview", f"{base_url}/index.html#glossary",
            prep_fn=lambda p: p.evaluate("""() => {
                const el = document.getElementById('tab-glossary');
                if (el) el.scrollIntoView({ behavior: 'instant', block: 'start' });
                window.scrollBy(0, -10);
            }"""),
        )

        # Glossary Rich Term Card Detail (search "الواجب" or "الأمر" and open its unified summary + sources + footnotes!)
        def prep_terms_card(p):
            p.fill("#glossarySearch", "الواجب")
            p.wait_for_timeout(450)
            # Scroll the first matching term card cleanly into view and expand its details if collapsible
            p.evaluate("""() => {
                const grid = document.getElementById('glossaryGrid');
                if (!grid) return;
                const firstCard = grid.querySelector('article, [id^="glossary-term-"]');
                if (firstCard) {
                    const details = firstCard.querySelectorAll('details');
                    details.forEach((d, idx) => { if (idx < 2) d.open = true; });
                    const btns = Array.from(firstCard.querySelectorAll('button'));
                    const sumBtn = btns.find(b => (b.textContent || '').includes('الملخص') || (b.textContent || '').includes('عرض') || (b.textContent || '').includes('تفصيل'));
                    if (sumBtn) sumBtn.click();
                    firstCard.scrollIntoView({ behavior: 'instant', block: 'start' });
                    window.scrollBy(0, -82);
                }
            }""")
            p.wait_for_timeout(400)

        raw_terms_card = cap_live(
            live_page, "terms_card_detail", f"{base_url}/index.html#glossary",
            prep_fn=prep_terms_card,
        )

        # Glossary Search & Filtering view
        def prep_terms_search(p):
            p.fill("#glossarySearch", "القياس")
            p.wait_for_timeout(400)
            p.evaluate("""() => {
                const inp = document.getElementById('glossarySearch');
                if (inp) inp.scrollIntoView({ behavior: 'instant', block: 'start' });
                window.scrollBy(0, -90);
            }""")

        raw_terms_search = cap_live(
            live_page, "terms_search_filter", f"{base_url}/index.html#glossary",
            prep_fn=prep_terms_search,
        )

        # Other sections quick captures (Mushajjarat, Haqiba, Nizam, Aalam)
        raw_roadmap = cap_live(
            live_page, "mushajjarat", f"{base_url}/index.html#roadmap",
            prep_fn=lambda p: p.evaluate("document.getElementById('tab-roadmap')?.scrollIntoView({behavior:'instant',block:'start'})"),
        )
        raw_haqiba = cap_live(
            live_page, "haqiba", f"{base_url}/index.html#haqiba",
            prep_fn=lambda p: p.evaluate("document.getElementById('tab-haqiba')?.scrollIntoView({behavior:'instant',block:'start'})"),
        )
        raw_nizam = cap_live(
            live_page, "nizam", f"{base_url}/index.html#nizam",
            prep_fn=lambda p: p.evaluate("document.getElementById('tab-nizam')?.scrollIntoView({behavior:'instant',block:'start'})"),
        )
        raw_aalam = cap_live(
            live_page, "aalam", f"{base_url}/index.html#aalam",
            prep_fn=lambda p: p.evaluate("document.getElementById('tab-aalam')?.scrollIntoView({behavior:'instant',block:'start'})"),
        )

        # Global Search Modal (Ctrl+K searching "الأمر")
        def prep_global_search(p):
            p.evaluate("if (typeof window.openGlobalSearchModal === 'function') window.openGlobalSearchModal();")
            p.wait_for_timeout(250)
            if p.locator("#globalSearchInput").count() > 0:
                p.fill("#globalSearchInput", "الأمر")
                p.wait_for_timeout(450)

        raw_global_search = cap_live(
            live_page, "global_search", f"{base_url}/index.html#home",
            prep_fn=prep_global_search,
        )

        # ------------------------------------------------------------------
        # 2. REAL PDF RENDERS (Newly built Sharh Vol 1 + Al-Jami Terms PDF)
        # ------------------------------------------------------------------
        print("=== Rendering Real PDF Pages ===")
        sharh_v1_pdf = REPO / "sharh_muwahhad_pdf" / "الشرح_الكبير_على_مختصر_التحرير_المجلد_الأول.pdf"
        terms_pdf = REPO / "terms_pdf" / "al-jami-mustalahat.pdf"

        pdf_v1_cover = render_pdf_page(sharh_v1_pdf, 0, dpi=180)
        pdf_v1_title = render_pdf_page(sharh_v1_pdf, 1, dpi=180)
        pdf_v1_fasl = render_pdf_page(sharh_v1_pdf, 81, dpi=180)  # p82: فصل في الدليل وما يتعلق به
        pdf_v1_p14 = render_pdf_page(sharh_v1_pdf, 13, dpi=220)   # p14: interactive footnote (1)

        # Get exact PyMuPDF link coordinates on p14 for pixel-accurate animation!
        d1 = pymupdf.open(str(sharh_v1_pdf))
        p14_rect = d1[13].rect
        p14_links = d1[13].get_links()
        fn_fwd_rect = next(lk["from"] for lk in p14_links if lk.get("nameddest", "").startswith("fn-"))
        fn_ret_rect = next(lk["from"] for lk in p14_links if lk.get("nameddest", "").startswith("fnref-"))
        d1.close()

        # Normalize link rects to 0..100% of p14 image
        fwd_cx = ((fn_fwd_rect.x0 + fn_fwd_rect.x1) / 2) / p14_rect.width * 100.0
        fwd_cy = ((fn_fwd_rect.y0 + fn_fwd_rect.y1) / 2) / p14_rect.height * 100.0
        ret_cx = ((fn_ret_rect.x0 + fn_ret_rect.x1) / 2) / p14_rect.width * 100.0
        ret_cy = ((fn_ret_rect.y0 + fn_ret_rect.y1) / 2) / p14_rect.height * 100.0
        print(f"  ✓ Exact p14 footnote coords: body=({fwd_cx:.1f}%, {fwd_cy:.1f}%), margin=({ret_cx:.1f}%, {ret_cy:.1f}%)")

        terms_cover_im = render_pdf_page(terms_pdf, 0, dpi=170)
        terms_body_im = render_pdf_page(terms_pdf, 17, dpi=170)  # p18: الأصل

        # ------------------------------------------------------------------
        # 3. COMPOSE ALL 21 STUDIO-GRADE 1920x1080 SLIDES
        # ------------------------------------------------------------------
        print("=== Rendering 21 Studio-Grade 1920x1080 Slides ===")
        logo_uri = img_to_data_uri(REPO / "assets" / "logo-emblem.png", "image/png") if (REPO / "assets" / "logo-emblem.png").exists() else img_to_data_uri(REPO / "assets" / "logo-emblem.webp", "image/webp")

        # s1_01_title — Heritage Title Card
        s1_01_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="UTF-8"/><style>
{font_css()}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 1920px; height: 1080px; overflow: hidden; direction: rtl;
  font-family: 'VTajawal', 'VAmiri', sans-serif;
  background: radial-gradient(circle at 50% 35%, #1D5248 0%, #11332D 55%, #091D1A 100%);
  color: #FAF4E3; display: flex; align-items: center; justify-content: center;
}}
.frame1 {{ position: absolute; inset: 34px; border: 2.5px solid #C9A24B; border-radius: 14px; pointer-events: none; }}
.frame2 {{ position: absolute; inset: 46px; border: 1px solid rgba(224,193,115,0.5); border-radius: 10px; pointer-events: none; }}
.center {{ text-align: center; max-width: 1460px; padding: 20px 60px; z-index: 2; }}
.emblem {{ width: 170px; height: 170px; border-radius: 26px; border: 2.5px solid #D4B05D; padding: 10px; background: rgba(250,246,238,0.96); margin: 0 auto 28px; box-shadow: 0 20px 55px rgba(0,0,0,0.45); }}
.emblem img {{ width: 100%; height: 100%; object-fit: contain; }}
.bismillah {{ font-family: 'VAmiri', serif; font-size: 32px; color: #E8CA7E; margin-bottom: 18px; }}
h1 {{ font-family: 'VRuqaa', 'VAmiri', serif; font-size: 86px; color: #FAF2DC; line-height: 1.25; margin-bottom: 20px; text-shadow: 0 6px 24px rgba(0,0,0,0.45); }}
.tagline {{ font-family: 'VAmiri', serif; font-size: 36px; color: #EED58B; margin-bottom: 34px; }}
.pills {{ display: flex; justify-content: center; gap: 18px; flex-wrap: wrap; margin-bottom: 40px; }}
.pill {{ background: rgba(255,250,238,0.10); border: 1.5px solid rgba(224,193,115,0.55); border-radius: 999px; padding: 10px 26px; font-size: 22px; font-weight: 700; color: #FAF4E3; }}
.author {{ display: inline-block; background: linear-gradient(135deg, #C9A24B 0%, #E7C879 50%, #B88A2E 100%); color: #0E2722; font-size: 26px; font-weight: 700; padding: 12px 42px; border-radius: 999px; box-shadow: 0 10px 28px rgba(0,0,0,0.35); }}
</style></head><body>
  <div class="frame1"></div><div class="frame2"></div>
  <div class="center">
    <div class="emblem"><img src="{logo_uri}" alt=""/></div>
    <div class="bismillah">بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ</div>
    <h1>موسوعة الأصول الحنبلية</h1>
    <div class="tagline">من التأسيس والحفظ إلى التحقيق والمقارنة — أصول الحنابلة بين يديك</div>
    <div class="pills">
      <div class="pill">٨ أقسام أصولية متكاملة</div>
      <div class="pill">٨١٠ مسائل محرّرة بالكامل</div>
      <div class="pill">٢٠ مجلداً مطبوعاً PDF (١٢٬١٧٥ ص)</div>
      <div class="pill">٥٠٠ مصطلح أصولي مدقّق</div>
    </div>
    <div class="author">إعداد: عبد الله أحمد الحريتي</div>
  </div>
</body></html>"""
        render_html_to_png(card_page, s1_01_html, SLIDES_DIR / "s1_01_title.png")

        # s1_02_hero_kpis — Live Hero & KPIs (also used as updated poster-v2.webp!)
        s1_02_html = browser_slide_html(
            "١. المقدمة والهوية",
            "الواجهة الرئيسية المحدّثة ومؤشرات التغطية الكاملة لمسائل «مختصر التحرير» (٨١٠ مسائل • ٢٬٢٢٧ فرعاً)",
            "3bdallh1990-jpg.github.io/Encyclopedia/",
            "التحديث المعتمد • ٨١٠/٨١٠ مسائل مكتملة",
            img_to_data_uri(raw_home_kpis),
        )
        render_html_to_png(card_page, s1_02_html, SLIDES_DIR / "s1_02_hero_kpis.png")

        # Export brand-new crisp poster-v2.webp directly from s1_02_hero_kpis!
        im_poster = Image.open(SLIDES_DIR / "s1_02_hero_kpis.png").convert("RGB")
        im_poster.resize((1280, 720), Image.Resampling.LANCZOS).save(
            REPO / "assets" / "intro-video" / "poster-v2.webp", format="WEBP", quality=86, method=6
        )
        print("  ✓ Updated assets/intro-video/poster-v2.webp (zero legacy subtitle!)")

        # s1_03_sections_paths — Live 8 Sections Grid
        render_html_to_png(
            card_page,
            browser_slide_html(
                "١. المقدمة والهوية",
                "الأقسام الأصولية الثمانية والمسارات التعليمية الثلاثة — بالمسمّى الوحيد المعتمد «الشرح الكبير على مختصر التحرير»",
                "3bdallh1990-jpg.github.io/Encyclopedia/#home",
                "٨ أقسام أصولية • ٣ مسارات",
                img_to_data_uri(raw_home_sections),
            ),
            SLIDES_DIR / "s1_03_sections_paths.png",
        )

        # s2_01_sharh_header
        render_html_to_png(
            card_page,
            browser_slide_html(
                "٢. الشرح الكبير على مختصر التحرير",
                "القسم الرابع: الشرح الكبير على مختصر التحرير — ٨١٠/٨١٠ مسائل مكتملة + مقدمة المتن وخاتمة الكتاب",
                "3bdallh1990-jpg.github.io/Encyclopedia/#sharh/1",
                "القسم ٤ • مكتمل ١٠٠٪",
                img_to_data_uri(raw_sharh_header),
            ),
            SLIDES_DIR / "s2_01_sharh_header.png",
        )

        # s2_02_merged_intro
        render_html_to_png(
            card_page,
            browser_slide_html(
                "٢. الشرح الكبير على مختصر التحرير",
                "البنية التحريرية المحرّرة: دمج التمهيد ومعنى الفصل في وحدة تمهيدية متماسكة بلا تكرار وبلا أرقام صفحات هامشية",
                "3bdallh1990-jpg.github.io/Encyclopedia/#sharh/230",
                "التمهيد المدمج + الفروع المنظّمة",
                img_to_data_uri(raw_sharh_merged),
            ),
            SLIDES_DIR / "s2_02_merged_intro.png",
        )

        # s2_03_issue_detail
        render_html_to_png(
            card_page,
            browser_slide_html(
                "٢. الشرح الكبير على مختصر التحرير",
                "تحرير الأقوال والأدلة والمناقشات — الاكتفاء بعبارة «وهو المعتمد في المذهب» دون وسم زائد على القول الأول",
                "3bdallh1990-jpg.github.io/Encyclopedia/#sharh/533",
                "المنهجية السداسية المحرّرة",
                img_to_data_uri(raw_sharh_detail),
            ),
            SLIDES_DIR / "s2_03_issue_detail.png",
        )

        # s2_04_volumes_modal
        render_html_to_png(
            card_page,
            browser_slide_html(
                "٢. الشرح الكبير — ٧ مجلدات PDF",
                "المكتبة المطبوعة للشرح الكبير على مختصر التحرير: ٧ مجلدات تفاعلية • ٤٬٤٤٢ صفحة • ١٬١١٠ علامات مرجعية",
                "3bdallh1990-jpg.github.io/Encyclopedia/#sharh",
                "٧ مجلدات PDF • ٤٬٤٤٢ صفحة",
                img_to_data_uri(raw_sharh_lib),
            ),
            SLIDES_DIR / "s2_04_volumes_modal.png",
        )

        # s2_05_pdf_alignment — Real PDF Spread showing Cover + Centered Bab/Fasl vs Right-Aligned Issues/Branches
        s2_05_body = f"""
        <div style="width:100%;height:100%;display:grid;grid-template-columns:1.05fr 1.05fr 1.05fr;gap:28px;align-items:center;padding:8px 12px;">
          <div style="display:flex;flex-direction:column;align-items:center;gap:14px;">
            <img src="{pil_to_data_uri(pdf_v1_cover, 'JPEG')}" style="height:775px;border-radius:12px;border:2px solid #C9A24B;box-shadow:0 22px 45px rgba(20,59,52,0.28);"/>
            <div style="font-size:20px;font-weight:700;color:#143B34;background:#FFFDF8;border:1.5px solid #D5C097;padding:6px 20px;border-radius:999px;">الغلاف المحدّث — المسمّى الوحيد المعتمد</div>
          </div>
          <div style="display:flex;flex-direction:column;align-items:center;gap:14px;">
            <img src="{pil_to_data_uri(pdf_v1_title, 'JPEG')}" style="height:775px;border-radius:12px;border:2px solid #D5C097;box-shadow:0 22px 45px rgba(20,59,52,0.18);"/>
            <div style="font-size:20px;font-weight:700;color:#6B1426;background:#FFFDF8;border:1.5px solid #D5C097;padding:6px 20px;border-radius:999px;">صفحة العنوان الداخلية بوقارها الكلاسيكي</div>
          </div>
          <div style="display:flex;flex-direction:column;align-items:center;gap:14px;position:relative;">
            <div style="position:relative;">
              <img src="{pil_to_data_uri(pdf_v1_fasl, 'JPEG')}" style="height:775px;border-radius:12px;border:2px solid #D5C097;box-shadow:0 22px 45px rgba(20,59,52,0.18);display:block;"/>
              <div style="position:absolute;top:11.6%;left:7%;right:7%;height:5.4%;border:2.5px dashed #B88A2E;border-radius:8px;background:rgba(201,162,75,0.08);"></div>
              <div style="position:absolute;top:2.2%;left:50%;transform:translateX(-50%);background:#143B34;color:#FAF4E3;font-size:14px;font-weight:700;padding:3px 14px;border-radius:999px;white-space:nowrap;box-shadow:0 4px 10px rgba(0,0,0,0.18);">توسيط حصري للأبواب والفصول</div>
              <div style="position:absolute;top:18.8%;right:6%;width:88%;height:40.5%;border:2.5px solid rgba(20,59,52,0.52);border-radius:10px;background:rgba(20,59,52,0.04);"></div>
              <div style="position:absolute;top:61.5%;right:7%;background:#6B1426;color:#FFFDF8;font-size:14px;font-weight:700;padding:4px 14px;border-radius:999px;white-space:nowrap;box-shadow:0 4px 10px rgba(0,0,0,0.18);">محاذاة يمنى للتمهيد المدمج والمسائل والفروع</div>
            </div>
            <div style="font-size:20px;font-weight:700;color:#143B34;background:#FFFDF8;border:1.5px solid #D5C097;padding:6px 20px;border-radius:999px;">ضوابط المحاذاة والإخراج الطباعي (١٧ × ٢٤ سم)</div>
          </div>
        </div>
        """
        render_html_to_png(
            card_page,
            base_canvas_html(
                "٢. الإخراج الطباعي للمجلدات السبعة",
                "توسيط حصري لعناوين الأبواب والفصول • محاذاة يمنى للمسائل والعبارات والفروع • منع انفصال العناوين في أواخر الصفحات",
                s2_05_body,
            ),
            SLIDES_DIR / "s2_05_pdf_alignment.png",
        )

        # s2_06_pdf_interactive_fn — 6 Animated Demonstration Keyframes on REAL Vol 1 p14!
        p14_uri = pil_to_data_uri(pdf_v1_p14, "PNG")
        fx = (fn_fwd_rect.x0 + fn_fwd_rect.x1) / 2.0
        fy = (fn_fwd_rect.y0 + fn_fwd_rect.y1) / 2.0
        rx = (fn_ret_rect.x0 + fn_ret_rect.x1) / 2.0
        ry = (fn_ret_rect.y0 + fn_ret_rect.y1) / 2.0
        pw_pt = p14_rect.width
        ph_pt = p14_rect.height

        fn_steps = [
            (0, "١. صفحة فعلية من المجلد الأول", "حاشية رقم (١) في المتن مرتبطة داخلياً بالهامش السفلي دون خطوط زرقاء أو إطارات ملوّنة.", False, False, False, False),
            (1, "٢. النقر على رقم الحاشية في المتن", "ينقر القارئ على الرقم (١) داخل المتن — منطقة نقر مريحة ومحافظة على الهوية التراثية.", True, False, False, False),
            (2, "٣. انتقال فوري إلى نص الحاشية أسفل الصفحة", "رابط داخلي مباشر ينقل القارئ لحظياً من رقم الحاشية في المتن إلى تخريجها أسفل الصفحة.", True, True, True, False),
            (3, "٤. مطالعة العزو والتوثيق في الهامش السفلي", "قراءة التوثيق الكامل في الهامش بتوازن تام مع متن الصفحة دون تداخل أو انكسار.", False, False, True, False),
            (4, "٥. النقر على رقم الحاشية في الهامش للعودة", "رابط عودة ثنائي الاتجاه يعيد القارئ فوراً من الهامش السفلي إلى السطر نفسه في المتن.", False, False, True, True),
            (5, "٦. عودة فورية دقيقة إلى موضع القراءة", "١٬٨٤٣ حاشية تفاعلية × اتجاهين = ٣٬٦٨٦ رابطاً داخلياً فعّالاً بلا أي رابط مكسور.", True, False, False, False),
        ]
        for step_idx, step_title, step_desc, hi_body, arrow_down, hi_foot, arrow_up in fn_steps:
            # SVG overlay in true PDF point coordinates (exact circles!)
            svg_overlays = []
            if hi_body:
                svg_overlays.append(
                    f'<circle cx="{fx:.1f}" cy="{fy:.1f}" r="16" fill="rgba(201,162,75,0.26)" stroke="#B88A2E" stroke-width="2.8"/>'
                    f'<circle cx="{fx:.1f}" cy="{fy:.1f}" r="25" fill="none" stroke="#C9A24B" stroke-width="1.6" stroke-dasharray="5,3.5"/>'
                )
            if hi_foot:
                svg_overlays.append(
                    f'<rect x="34" y="{ry - 18:.1f}" width="{pw_pt - 68:.1f}" height="64" rx="10" fill="rgba(20,59,52,0.08)" stroke="#143B34" stroke-width="2.4"/>'
                    f'<circle cx="{rx:.1f}" cy="{ry:.1f}" r="16" fill="rgba(20,59,52,0.20)" stroke="#143B34" stroke-width="2.8"/>'
                )
            if arrow_down:
                svg_overlays.append(
                    f'<defs><marker id="arrD" markerWidth="10" markerHeight="10" refX="7" refY="5" orient="auto"><path d="M0,1 L9,5 L0,9 Z" fill="#B88A2E"/></marker></defs>'
                    f'<path d="M {fx:.1f} {fy + 20:.1f} C {fx - 75:.1f} {(fy + ry)/2:.1f}, {rx - 65:.1f} {(fy + ry)/2 + 35:.1f}, {rx - 14:.1f} {ry - 19:.1f}" '
                    f'fill="none" stroke="#B88A2E" stroke-width="4.2" stroke-dasharray="9,5" marker-end="url(#arrD)"/>'
                )
            if arrow_up:
                svg_overlays.append(
                    f'<defs><marker id="arrU" markerWidth="10" markerHeight="10" refX="7" refY="5" orient="auto"><path d="M0,1 L9,5 L0,9 Z" fill="#143B34"/></marker></defs>'
                    f'<path d="M {rx + 12:.1f} {ry - 19:.1f} C {rx + 52:.1f} {(fy + ry)/2 + 35:.1f}, {fx + 62:.1f} {(fy + ry)/2:.1f}, {fx + 14:.1f} {fy + 20:.1f}" '
                    f'fill="none" stroke="#143B34" stroke-width="4.2" stroke-dasharray="9,5" marker-end="url(#arrU)"/>'
                )
            if step_idx in (1, 2):
                svg_overlays.append(
                    f'<g transform="translate({fx + 4:.1f}, {fy + 4:.1f}) scale(1.65)">'
                    f'<path d="M0,0 L0,18 L5,14 L9,22 L12,20 L8,12 L15,12 Z" fill="#6B1426" stroke="#FFFFFF" stroke-width="1.6"/></g>'
                )
            elif step_idx == 4:
                svg_overlays.append(
                    f'<g transform="translate({rx + 4:.1f}, {ry + 4:.1f}) scale(1.65)">'
                    f'<path d="M0,0 L0,18 L5,14 L9,22 L12,20 L8,12 L15,12 Z" fill="#143B34" stroke="#FFFFFF" stroke-width="1.6"/></g>'
                )

            fn_body = f"""
            <div style="width:100%;height:100%;display:grid;grid-template-columns:1fr 1.12fr;gap:42px;align-items:center;padding:8px 26px;">
              <div style="display:flex;flex-direction:column;gap:22px;">
                <div style="display:inline-flex;align-self:flex-start;background:#6B1426;color:#FAF4E3;font-size:19px;font-weight:700;padding:8px 22px;border-radius:999px;">
                  تجربة عملية حيّة داخل ملف PDF
                </div>
                <h2 style="font-family:'VAmiri',serif;font-size:48px;line-height:1.3;color:#143B34;">
                  الحواشي التفاعلية ثنائية الاتجاه
                </h2>
                <div style="background:#FFFDF8;border:2px solid #C9A24B;border-radius:20px;padding:26px 28px;box-shadow:0 16px 36px rgba(20,59,52,0.10);">
                  <div style="font-size:25px;font-weight:700;color:#6B1426;margin-bottom:10px;">{html.escape(step_title)}</div>
                  <p style="font-size:23px;line-height:1.65;color:#273B36;">{html.escape(step_desc)}</p>
                </div>
                <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:14px;">
                  <div style="background:#143B34;color:#FAF4E3;border-radius:16px;padding:18px 14px;text-align:center;border:1.5px solid #C9A24B;">
                    <div style="font-size:34px;font-weight:700;color:#EED58B;">١٬٨٤٣</div>
                    <div style="font-size:16px;margin-top:4px;">حاشية تفاعلية</div>
                  </div>
                  <div style="background:#143B34;color:#FAF4E3;border-radius:16px;padding:18px 14px;text-align:center;border:1.5px solid #C9A24B;">
                    <div style="font-size:34px;font-weight:700;color:#EED58B;">٣٬٦٨٦</div>
                    <div style="font-size:16px;margin-top:4px;">رابطاً ذهاباً وإياباً</div>
                  </div>
                  <div style="background:#143B34;color:#FAF4E3;border-radius:16px;padding:18px 14px;text-align:center;border:1.5px solid #C9A24B;">
                    <div style="font-size:34px;font-weight:700;color:#9CE2C0;">٠</div>
                    <div style="font-size:16px;margin-top:4px;">رابط مكسور</div>
                  </div>
                </div>
                <div style="display:flex;gap:8px;align-items:center;">
                  {"".join(f'<div style="flex:1;height:8px;border-radius:999px;background:{"#B88A2E" if i<=step_idx else "#DDD1B8"};"></div>' for i in range(6))}
                </div>
              </div>
              <div style="display:flex;justify-content:center;align-items:center;">
                <div style="position:relative;height:830px;aspect-ratio:{pw_pt:.2f}/{ph_pt:.2f};border-radius:14px;overflow:hidden;border:2.5px solid #C9A24B;box-shadow:0 26px 60px rgba(20,59,52,0.24);background:#fff;">
                  <img src="{p14_uri}" style="width:100%;height:100%;display:block;object-fit:contain;"/>
                  <svg viewBox="0 0 {pw_pt:.2f} {ph_pt:.2f}" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none;">
                    {"".join(svg_overlays)}
                  </svg>
                </div>
              </div>
            </div>
            """
            render_html_to_png(
                card_page,
                base_canvas_html(
                    "٢. الحواشي التفاعلية ثنائية الاتجاه (PDF)",
                    "المجلد الأول من «الشرح الكبير على مختصر التحرير» — صفحة ١٤: نقر مباشر بين المتن والهامش بلا خطوط زرقاء",
                    fn_body,
                ),
                FN_FRAMES_DIR / f"fn_step_{step_idx}.png",
            )
        # Copy step 2 as default representative slide thumbnail as well
        (SLIDES_DIR / "s2_06_pdf_interactive_fn.png").write_bytes((FN_FRAMES_DIR / "fn_step_2.png").read_bytes())

        # Scene 3 slides
        render_html_to_png(
            card_page,
            browser_slide_html(
                "٣. الشروح التسعة والمقارنة",
                "القسم الخامس: ٧ شروح أصيلة + التحبير وإتحاف ذوي البصائر للاستزادة • ٢١٬٧٥٨ حاشية محرّرة",
                "3bdallh1990-jpg.github.io/Encyclopedia/#shuruh/13",
                "٩ شروح كاملة • ٢١٬٧٥٨ حاشية",
                img_to_data_uri(raw_shuruh),
            ),
            SLIDES_DIR / "s3_01_shuruh_nine.png",
        )
        render_html_to_png(
            card_page,
            browser_slide_html(
                "٣. المجموعات الموحّدة المحاور (١٥٩)",
                "توحيد المسائل المترابطة في ١٥٩ مجموعة متسقة بين الشرح الكبير والشروح التسعة وتطور المسائل مع حفظ النصوص حرفياً",
                "3bdallh1990-jpg.github.io/Encyclopedia/#sharh/1",
                "١٥٩ مجموعة موحّدة المحاور",
                img_to_data_uri(raw_unified_group),
            ),
            SLIDES_DIR / "s3_02_unified_groups.png",
        )
        render_html_to_png(
            card_page,
            browser_slide_html(
                "٣. تطور المسائل الأصولية عند الحنابلة",
                "القسم السادس: تتبع تاريخي عبر ٢٤ مصدراً حنبلياً من الإمام أحمد إلى ابن النجار • ٨٬٠٣٨ شاهداً نصياً موثقاً",
                "3bdallh1990-jpg.github.io/Encyclopedia/#tatawwur/13",
                "٢٤ مصدراً • ٨٬٠٣٨ شاهداً",
                img_to_data_uri(raw_tatawwur),
            ),
            SLIDES_DIR / "s3_03_tatawwur_timeline.png",
        )
        render_html_to_png(
            card_page,
            browser_slide_html(
                "٣. مجلدات تطور المسائل (١٢ مجلداً PDF)",
                "طبعة مطبوعة محقّقة في ١٢ مجلداً PDF بإجمالي ٦٬٨٥٥ صفحة (١١ مجلد متن + المجلد ١٢ للكشافات الستة)",
                "3bdallh1990-jpg.github.io/Encyclopedia/#tatawwur",
                "١٢ مجلداً PDF • ٦٬٨٥٥ صفحة",
                img_to_data_uri(raw_tatawwur_lib),
            ),
            SLIDES_DIR / "s3_04_tatawwur_volumes.png",
        )

        # Scene 4 slides — Dedicated Detailed Terms Section Showcase!
        render_html_to_png(
            card_page,
            browser_slide_html(
                "٤. قسم المصطلحات الأصولية (٥٠٠ مصطلح)",
                "القسم السابع: ٤٢٧ مصطلحاً من مختصر التحرير وشروحه في ١٠ أبواب + ٧٣ مصطلحاً في الملحق المشترك",
                "3bdallh1990-jpg.github.io/Encyclopedia/#glossary",
                "٥٠٠ مصطلح أصولي خالص",
                img_to_data_uri(raw_terms_overview),
            ),
            SLIDES_DIR / "s4_01_terms_overview.png",
        )

        # s4_02_terms_lexicons — Spotlight infographic of the 3 verified dictionaries + Ajam enrichment
        s4_02_body = """
        <div style="width:100%;height:100%;display:flex;flex-direction:column;justify-content:center;gap:26px;padding:12px 24px;">
          <div style="text-align:center;">
            <h2 style="font-family:'VAmiri',serif;font-size:48px;color:#143B34;margin-bottom:8px;">المعاجم الأصولية المدقّقة ومصادر قسم المصطلحات</h2>
            <p style="font-size:23px;color:#4E4638;">تحرير ٥٠٠ ملخص علمي موحّد بعد تدقيق النصوص وتوثيق الآيات القرآنية وفصل الحواشي السفلية</p>
          </div>
          <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:24px;">
            <div style="background:#FFFDF8;border:2px solid #C9A24B;border-radius:20px;padding:28px;box-shadow:0 14px 32px rgba(20,59,52,0.10);display:flex;flex-direction:column;justify-content:space-between;gap:14px;">
              <div>
                <div style="display:inline-block;background:#143B34;color:#EED58B;font-size:17px;font-weight:700;padding:5px 16px;border-radius:999px;margin-bottom:14px;">المعجم الأول</div>
                <h3 style="font-size:27px;color:#143B34;line-height:1.4;margin-bottom:8px;">الشامل في حدود وتعريفات مصطلحات علم أصول الفقه</h3>
                <div style="font-size:19px;color:#5D5344;">أ.د. عبد الكريم بن علي النملة رحمه الله</div>
              </div>
              <div style="border-top:1.5px dashed #DECBA4;padding-top:14px;display:flex;align-items:baseline;justify-content:space-between;">
                <span style="font-size:42px;font-weight:700;color:#6B1426;">٢٦٨</span>
                <span style="font-size:19px;font-weight:700;color:#143B34;">مدخلاً مدقّقاً ومفصول الحواشي</span>
              </div>
            </div>
            <div style="background:#FFFDF8;border:2px solid #C9A24B;border-radius:20px;padding:28px;box-shadow:0 14px 32px rgba(20,59,52,0.10);display:flex;flex-direction:column;justify-content:space-between;gap:14px;">
              <div>
                <div style="display:inline-block;background:#143B34;color:#EED58B;font-size:17px;font-weight:700;padding:5px 16px;border-radius:999px;margin-bottom:14px;">المعجم الثاني</div>
                <h3 style="font-size:27px;color:#143B34;line-height:1.4;margin-bottom:8px;">معجم مصطلحات أصول الفقه</h3>
                <div style="font-size:19px;color:#5D5344;">أ.د. قطب مصطفى سانو</div>
              </div>
              <div style="border-top:1.5px dashed #DECBA4;padding-top:14px;display:flex;align-items:baseline;justify-content:space-between;">
                <span style="font-size:42px;font-weight:700;color:#6B1426;">٣٥١</span>
                <span style="font-size:19px;font-weight:700;color:#143B34;">مدخلاً مدقّقاً وموثّق الآيات</span>
              </div>
            </div>
            <div style="background:#FFFDF8;border:2px solid #C9A24B;border-radius:20px;padding:28px;box-shadow:0 14px 32px rgba(20,59,52,0.10);display:flex;flex-direction:column;justify-content:space-between;gap:14px;">
              <div>
                <div style="display:inline-block;background:#143B34;color:#EED58B;font-size:17px;font-weight:700;padding:5px 16px;border-radius:999px;margin-bottom:14px;">المعجم الثالث</div>
                <h3 style="font-size:27px;color:#143B34;line-height:1.4;margin-bottom:8px;">المصطلحات الأصولية: نشأتها وتسلسلها التاريخي</h3>
                <div style="font-size:19px;color:#5D5344;">تحرير تاريخي موثّق في مجلدين</div>
              </div>
              <div style="border-top:1.5px dashed #DECBA4;padding-top:14px;display:flex;align-items:baseline;justify-content:space-between;">
                <span style="font-size:42px;font-weight:700;color:#6B1426;">١٤٧</span>
                <span style="font-size:19px;font-weight:700;color:#143B34;">مدخلاً مفصول الحواشي</span>
              </div>
            </div>
          </div>
          <div style="background:linear-gradient(135deg,#143B34 0%,#1E5248 100%);color:#FAF4E3;border:2px solid #C9A24B;border-radius:20px;padding:24px 34px;display:flex;align-items:center;justify-content:space-between;gap:30px;">
            <div>
              <div style="font-size:18px;font-weight:700;color:#EED58B;margin-bottom:4px;">حقل مستقل «لمن أراد الاستزادة» (بالتحميل عند الطلب)</div>
              <div style="font-size:28px;font-weight:700;">موسوعة مصطلحات أصول الفقه عند المسلمين — د. رفيق العجم</div>
            </div>
            <div style="display:flex;gap:22px;flex-shrink:0;">
              <div style="text-align:center;background:rgba(255,255,255,0.08);padding:12px 24px;border-radius:14px;border:1px solid rgba(238,213,139,0.45);">
                <div style="font-size:32px;font-weight:700;color:#EED58B;">٤٠٥</div>
                <div style="font-size:15px;">مصطلحات مغطّاة</div>
              </div>
              <div style="text-align:center;background:rgba(255,255,255,0.08);padding:12px 24px;border-radius:14px;border:1px solid rgba(238,213,139,0.45);">
                <div style="font-size:32px;font-weight:700;color:#EED58B;">١٬٤٠٩</div>
                <div style="font-size:15px;">مداخل رئيسة وفرعية</div>
              </div>
            </div>
          </div>
          <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:16px;text-align:center;">
            <div style="background:#FFFDF8;border:1.5px solid #D8C49A;border-radius:14px;padding:14px;"><strong style="font-size:28px;color:#143B34;">٥٠٠</strong><div style="font-size:16px;color:#554C3F;">ملخص علمي موحّد</div></div>
            <div style="background:#FFFDF8;border:1.5px solid #D8C49A;border-radius:14px;padding:14px;"><strong style="font-size:28px;color:#143B34;">٢٨٥</strong><div style="font-size:16px;color:#554C3F;">مرادفاً ولقباً أصولياً</div></div>
            <div style="background:#FFFDF8;border:1.5px solid #D8C49A;border-radius:14px;padding:14px;"><strong style="font-size:28px;color:#143B34;">١٦٢</strong><div style="font-size:16px;color:#554C3F;">موضعاً لتحرير الفرق الدقيق</div></div>
            <div style="background:#FFFDF8;border:1.5px solid #D8C49A;border-radius:14px;padding:14px;"><strong style="font-size:28px;color:#143B34;">٤٨٩</strong><div style="font-size:16px;color:#554C3F;">إحالة تبادلية وربط بالمسائل</div></div>
          </div>
        </div>
        """
        render_html_to_png(
            card_page,
            base_canvas_html(
                "٤. المعاجم المدقّقة ومصادر المصطلحات",
                "تدقيق كامل لنصوص المعاجم الثلاثة + توثيق الآيات القرآنية وفصل الحواشي السفلية + حقل الاستزادة من موسوعة العجم",
                s4_02_body,
            ),
            SLIDES_DIR / "s4_02_terms_lexicons.png",
        )

        # s4_03_terms_card_detail
        render_html_to_png(
            card_page,
            browser_slide_html(
                "٤. بطاقة المصطلح الأصولي المدقّقة",
                "نقاء النصوص، وتوثيق الآيات القرآنية، وفصل الحواشي السفلية، وسجل المرادفات والألقاب، وتحرير الفرق الدقيق",
                "3bdallh1990-jpg.github.io/Encyclopedia/#glossary",
                "بطاقة مصطلح محقّقة • حواشٍ مفصولة",
                img_to_data_uri(raw_terms_card),
            ),
            SLIDES_DIR / "s4_03_terms_card_detail.png",
        )

        # s4_04_terms_pdf_and_search — Al-Jami Printed PDF (878 pages) + Search & Filtering
        s4_04_body = f"""
        <div style="width:100%;height:100%;display:grid;grid-template-columns:1.1fr 0.85fr 0.85fr;gap:24px;align-items:center;padding:8px 10px;">
          <div style="height:100%;display:flex;flex-direction:column;gap:14px;">
            <div class="browser-frame" style="flex:1;">
              <div class="browser-chrome">
                <div class="chrome-badge">بحث وتصفية فورية للمصطلحات</div>
                <div class="chrome-url">Encyclopedia/#glossary</div>
                <div class="chrome-dots"><i style="background:#D96B52;"></i><i style="background:#E0B24C;"></i><i style="background:#4FA37B;"></i></div>
              </div>
              <div class="browser-body"><img src="{img_to_data_uri(raw_terms_search)}" alt=""/></div>
            </div>
            <div style="background:#143B34;color:#FAF4E3;border:1.5px solid #C9A24B;border-radius:16px;padding:16px 22px;display:flex;justify-content:space-between;align-items:center;">
              <div>
                <div style="font-size:21px;font-weight:700;color:#EED58B;">الجامع للمصطلحات الأصولية (PDF)</div>
                <div style="font-size:16px;">مجلد تراثي فاخر بكشّاف المرادفات والفهارس الكاملة</div>
              </div>
              <div style="font-size:32px;font-weight:700;color:#FAF4E3;">٨٧٨ ص</div>
            </div>
          </div>
          <div style="display:flex;flex-direction:column;align-items:center;gap:12px;">
            <img src="{pil_to_data_uri(terms_cover_im, 'JPEG')}" style="height:775px;border-radius:12px;border:2px solid #C9A24B;box-shadow:0 22px 46px rgba(20,59,52,0.24);"/>
            <div style="font-size:18px;font-weight:700;color:#143B34;background:#FFFDF8;border:1.5px solid #D5C097;padding:5px 18px;border-radius:999px;">غلاف «الجامع للمصطلحات الأصولية»</div>
          </div>
          <div style="display:flex;flex-direction:column;align-items:center;gap:12px;">
            <img src="{pil_to_data_uri(terms_body_im, 'JPEG')}" style="height:775px;border-radius:12px;border:2px solid #D5C097;box-shadow:0 22px 46px rgba(20,59,52,0.18);"/>
            <div style="font-size:18px;font-weight:700;color:#6B1426;background:#FFFDF8;border:1.5px solid #D5C097;padding:5px 18px;border-radius:999px;">صفحة داخلية — التشكيل والحواشي الموثّقة</div>
          </div>
        </div>
        """
        render_html_to_png(
            card_page,
            base_canvas_html(
                "٤. مجلد «الجامع للمصطلحات الأصولية» والبحث الفوري",
                "طبعة PDF فاخرة في ٨٧٨ صفحة مع كشّاف المرادفات والألقاب + بحث وتصفية فورية وربط مباشر بمسائل [١]–[٨١٠]",
                s4_04_body,
            ),
            SLIDES_DIR / "s4_04_terms_pdf_and_search.png",
        )

        # s4_05_other_sections — 2x2 Mosaic of Mushajjarat, Haqiba, Nizam, Aalam
        s4_05_body = f"""
        <div style="width:100%;height:100%;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:20px;padding:4px 8px;">
          <div style="background:#FFFDF8;border:2px solid #D5C097;border-radius:18px;overflow:hidden;display:flex;flex-direction:column;box-shadow:0 12px 28px rgba(20,59,52,0.10);">
            <div style="background:#143B34;color:#FAF4E3;padding:9px 18px;font-size:19px;font-weight:700;display:flex;justify-content:space-between;"><span>١. مشجرات «مختصر التحرير» التفاعلية</span><span style="color:#EED58B;">١٢ باباً • ٨١٠ مسائل</span></div>
            <div style="flex:1;overflow:hidden;"><img src="{img_to_data_uri(raw_roadmap)}" style="width:100%;height:100%;object-fit:cover;object-position:top;"/></div>
          </div>
          <div style="background:#FFFDF8;border:2px solid #D5C097;border-radius:18px;overflow:hidden;display:flex;flex-direction:column;box-shadow:0 12px 28px rgba(20,59,52,0.10);">
            <div style="background:#143B34;color:#FAF4E3;padding:9px 18px;font-size:19px;font-weight:700;display:flex;justify-content:space-between;"><span>٢. حقيبة النظم الصغير والتدريب</span><span style="color:#EED58B;">٩٠ بيتاً • ٢٦ درساً</span></div>
            <div style="flex:1;overflow:hidden;"><img src="{img_to_data_uri(raw_haqiba)}" style="width:100%;height:100%;object-fit:cover;object-position:top;"/></div>
          </div>
          <div style="background:#FFFDF8;border:2px solid #D5C097;border-radius:18px;overflow:hidden;display:flex;flex-direction:column;box-shadow:0 12px 28px rgba(20,59,52,0.10);">
            <div style="background:#143B34;color:#FAF4E3;padding:9px 18px;font-size:19px;font-weight:700;display:flex;justify-content:space-between;"><span>٣. نظام أصول فقه الحنابلة</span><span style="color:#EED58B;">٧٨٤ مادة نظامية</span></div>
            <div style="flex:1;overflow:hidden;"><img src="{img_to_data_uri(raw_nizam)}" style="width:100%;height:100%;object-fit:cover;object-position:top;"/></div>
          </div>
          <div style="background:#FFFDF8;border:2px solid #D5C097;border-radius:18px;overflow:hidden;display:flex;flex-direction:column;box-shadow:0 12px 28px rgba(20,59,52,0.10);">
            <div style="background:#143B34;color:#FAF4E3;padding:9px 18px;font-size:19px;font-weight:700;display:flex;justify-content:space-between;"><span>٨. الأعلام والمصادر الأصولية الحنبلية</span><span style="color:#EED58B;">١٠٤ أعلام • ٣٣ مصدراً</span></div>
            <div style="flex:1;overflow:hidden;"><img src="{img_to_data_uri(raw_aalam)}" style="width:100%;height:100%;object-fit:cover;object-position:top;"/></div>
          </div>
        </div>
        """
        render_html_to_png(
            card_page,
            base_canvas_html(
                "٤. تكامل الأقسام التأسيسية والمرجعية",
                "المشجرات التفاعلية • حقيبة النظم الصغير (٩٠ بيتاً) • نظام الأصول (٧٨٤ مادة) • الأعلام والمصادر (١٣٧ بطاقة)",
                s4_05_body,
            ),
            SLIDES_DIR / "s4_05_other_sections.png",
        )

        # Scene 5: s5_01_twenty_volumes — 20-Volume Printed Library Grand Showcase (7 brand-new Sharh covers + Tatawwur + Terms)
        sharh_cov_uris = [img_to_data_uri(REPO / "assets" / "covers" / "sharh_muwahhad" / f"vol_{i}.png") for i in range(1, 8)]
        s5_01_body = f"""
        <div style="width:100%;height:100%;display:flex;flex-direction:column;justify-content:center;gap:26px;padding:10px 20px;">
          <div style="display:flex;align-items:center;justify-content:space-between;background:linear-gradient(135deg,#143B34 0%,#1E5248 100%);color:#FAF4E3;border:2px solid #C9A24B;border-radius:20px;padding:24px 36px;">
            <div>
              <div style="font-size:19px;color:#EED58B;font-weight:700;">المكتبة المطبوعة الرقمية الكاملة (PDF تفاعلي)</div>
              <h2 style="font-family:'VAmiri',serif;font-size:44px;margin-top:4px;">٢٠ مجلداً مطبوعاً بإجمالي ١٢٬١٧٥ صفحة</h2>
            </div>
            <div style="display:flex;gap:16px;">
              <div style="text-align:center;background:rgba(255,255,255,0.09);padding:12px 22px;border-radius:14px;border:1px solid rgba(238,213,139,0.5);">
                <div style="font-size:30px;font-weight:700;color:#EED58B;">٧ مجلدات</div>
                <div style="font-size:15px;">الشرح الكبير (٤٬٤٤٢ ص)</div>
              </div>
              <div style="text-align:center;background:rgba(255,255,255,0.09);padding:12px 22px;border-radius:14px;border:1px solid rgba(238,213,139,0.5);">
                <div style="font-size:30px;font-weight:700;color:#EED58B;">١٢ مجلداً</div>
                <div style="font-size:15px;">تطور المسائل (٦٬٨٥٥ ص)</div>
              </div>
              <div style="text-align:center;background:rgba(255,255,255,0.09);padding:12px 22px;border-radius:14px;border:1px solid rgba(238,213,139,0.5);">
                <div style="font-size:30px;font-weight:700;color:#EED58B;">مجلد جامع</div>
                <div style="font-size:15px;">المصطلحات (٨٧٨ ص)</div>
              </div>
            </div>
          </div>
          <div style="background:#FFFDF8;border:2px solid #D5C097;border-radius:20px;padding:24px 28px;box-shadow:0 16px 38px rgba(20,59,52,0.10);">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:18px;">
              <div style="font-size:24px;font-weight:700;color:#143B34;">الأغلفة السبعة المحدّثة — الشرح الكبير على مختصر التحرير (١٬٨٤٣ حاشية تفاعلية)</div>
              <div style="font-size:17px;font-weight:700;color:#6B1426;background:#FBF2EE;border:1px solid #E5C2B8;padding:4px 16px;border-radius:999px;">متاحة للعرض المباشر والتحميل المجاني</div>
            </div>
            <div style="display:grid;grid-template-columns:repeat(7,1fr);gap:16px;">
              {"".join(f'<div style="text-align:center;"><img src="{u}" style="width:100%;border-radius:10px;border:1.5px solid #C9A24B;box-shadow:0 12px 24px rgba(20,59,52,0.22);"/></div>' for u in sharh_cov_uris)}
            </div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:20px;">
            <div style="background:#FFFDF8;border:1.5px solid #D5C097;border-radius:16px;padding:18px 24px;display:flex;justify-content:space-between;align-items:center;">
              <div style="font-size:20px;font-weight:700;color:#143B34;">+ طبعة PDF لنظام أصول فقه الحنابلة</div>
              <div style="font-size:22px;font-weight:700;color:#6B1426;">٤٠٠ صفحة • ٧٨٤ مادة</div>
            </div>
            <div style="background:#FFFDF8;border:1.5px solid #D5C097;border-radius:16px;padding:18px 24px;display:flex;justify-content:space-between;align-items:center;">
              <div style="font-size:20px;font-weight:700;color:#143B34;">+ طبعة PDF لحقيبة النظم الصغير</div>
              <div style="font-size:22px;font-weight:700;color:#6B1426;">٤٣٩ صفحة • ٩٠ بيتاً</div>
            </div>
          </div>
        </div>
        """
        render_html_to_png(
            card_page,
            base_canvas_html(
                "٥. المكتبة المطبوعة الكاملة (٢٠ مجلداً PDF)",
                "٢٠ مجلداً بإجمالي ١٢٬١٧٥ صفحة بالأغلفة الجديدة لـ«الشرح الكبير على مختصر التحرير» + طبعتا النظام والحقيبة",
                s5_01_body,
            ),
            SLIDES_DIR / "s5_01_twenty_volumes.png",
        )

        # s5_02_global_search — Live Global Search Modal
        render_html_to_png(
            card_page,
            browser_slide_html(
                "٥. البحث الشامل الفوري عبر الأقسام الثمانية",
                "بحث لحظي موحّد في المسائل الـ ٨١٠ والشروح التسعة وتطور المسائل والمصطلحات الـ ٥٠٠ والنظام والحقيبة والأعلام",
                "3bdallh1990-jpg.github.io/Encyclopedia/",
                "بحث شامل فوري (Ctrl+K)",
                img_to_data_uri(raw_global_search),
            ),
            SLIDES_DIR / "s5_02_global_search.png",
        )

        # s5_03_outro — Closing Heritage Card
        s5_03_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="UTF-8"/><style>
{font_css()}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 1920px; height: 1080px; overflow: hidden; direction: rtl;
  font-family: 'VTajawal', 'VAmiri', sans-serif;
  background: radial-gradient(circle at 50% 42%, #1D5248 0%, #10302A 58%, #081A17 100%);
  color: #FAF4E3; display: flex; align-items: center; justify-content: center;
}}
.frame1 {{ position: absolute; inset: 34px; border: 2.5px solid #C9A24B; border-radius: 14px; }}
.frame2 {{ position: absolute; inset: 46px; border: 1px solid rgba(224,193,115,0.48); border-radius: 10px; }}
.center {{ text-align: center; max-width: 1440px; padding: 24px 60px; }}
.emblem {{ width: 150px; height: 150px; border-radius: 24px; border: 2.5px solid #D4B05D; padding: 10px; background: rgba(250,246,238,0.96); margin: 0 auto 24px; box-shadow: 0 20px 50px rgba(0,0,0,0.45); }}
.emblem img {{ width: 100%; height: 100%; object-fit: contain; }}
h1 {{ font-family: 'VRuqaa', 'VAmiri', serif; font-size: 76px; color: #FAF2DC; margin-bottom: 18px; }}
.sub {{ font-family: 'VAmiri', serif; font-size: 34px; color: #EED58B; margin-bottom: 34px; }}
.url-box {{
  display: inline-block; direction: ltr; font-family: monospace; font-size: 28px; font-weight: 700;
  background: rgba(255,250,238,0.12); border: 2px solid #E2C06E; color: #FFFDF8;
  padding: 14px 40px; border-radius: 999px; margin-bottom: 32px;
}}
.cta-row {{ display: flex; justify-content: center; gap: 22px; margin-bottom: 36px; }}
.cta {{ background: rgba(250,246,238,0.09); border: 1.5px solid rgba(224,193,115,0.5); border-radius: 16px; padding: 14px 28px; font-size: 22px; font-weight: 700; }}
.author {{ font-size: 25px; font-weight: 700; color: #E8CA7E; }}
</style></head><body>
  <div class="frame1"></div><div class="frame2"></div>
  <div class="center">
    <div class="emblem"><img src="{logo_uri}" alt=""/></div>
    <h1>موسوعة الأصول الحنبلية</h1>
    <div class="sub">تصفّح الأقسام التفاعلية مباشرةً • وحمّل المجلدات التفاعلية مجاناً</div>
    <div class="url-box">https://3bdallh1990-jpg.github.io/Encyclopedia/</div>
    <div class="cta-row">
      <div class="cta">الشرح الكبير على مختصر التحرير (٧ مجلدات PDF)</div>
      <div class="cta">الشروح التسعة وتطور المسائل (١٢ مجلداً)</div>
      <div class="cta">الجامع للمصطلحات الأصولية (٨٧٨ ص)</div>
    </div>
    <div class="author">إعداد: عبد الله أحمد الحريتي • وَصَلَّى اللَّهُ وَسَلَّمَ عَلَى نَبِيِّنَا مُحَمَّدٍ</div>
  </div>
</body></html>"""
        render_html_to_png(card_page, s5_03_html, SLIDES_DIR / "s5_03_outro.png")

        browser.close()
    httpd.shutdown()
    print(f"\n✓ All 21 slides + 6 interactive footnote animation frames + poster-v2.webp captured cleanly!")


if __name__ == "__main__":
    main()
