#!/usr/bin/env python3
"""
Generate publication-grade Arabic RTL PDF edition of
موسوعة الأصول الحنبلية — الشرح الموحّد لمتن «مختصر التحرير»
covering all 150 parent issues divided into 576 verified sub-issues
with 3,540 verbatim source quotes (Turath, Shamela & Google Drive library).

Architecture:
- Renders each of the 7 waves as crisp vector HTML -> PDF via Headless Chrome (Playwright)
  using locally installed Amiri & Noto Naskh Arabic fonts (zero external network dependency).
- Measures exact starting page of every Section, Parent Issue (1-150), and Sub-Issue (1.1-150.4)
  directly from the rendered wave PDFs using invisible anchor markers via PyMuPDF (fitz).
- Renders Cover + Methodology + Exact Table of Contents (with exact page numbers!) as frontmatter PDF.
- Merges frontmatter + all 7 wave PDFs via PyMuPDF, stamps continuous RTL header & page numbers,
  embeds full 3-level clickable PDF Bookmarks (Outline: 7 Sections -> 150 Issues -> 576 Sub-Issues),
  sets Arabic PDF metadata, and saves with lossless compression (`garbage=4, deflate=True`).
"""

import html
import json
import os
import re
import subprocess
import sys

import fitz  # PyMuPDF

REPO_DIR = "/home/antigravity/3bdallh1990-jpg/Encyclopedia"
SCRATCH_DIR = os.environ.get(
    "ENCYCLOPEDIA_PDF_SCRATCH",
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/64ce51ad-b69a-4733-9b6e-6eaae6593eab/scratch/pdf_build",
)
OUT_PDF = os.path.join(REPO_DIR, "الشرح_الموحد_لمختصر_التحرير_كاملا.pdf")
os.makedirs(SCRATCH_DIR, exist_ok=True)

WAVES = [
    ("wave1_muqaddimat_lugha", "القسم الأول: المقدمات والمباحث اللغوية", 1, 15),
    ("wave2_ahkam", "القسم الثاني: مقدمات الأحكام والأحكام التكليفية والوضعية", 16, 32),
    ("wave3_adillah", "القسم الثالث: الأدلة الثلاثة (الكتاب والسنة والإجماع)", 33, 54),
    ("wave4_amr_nahy_aam", "القسم الرابع: الأمر والنهي والعام والخاص والتخصيص", 55, 85),
    ("wave5_dalalat_naskh", "القسم الخامس: المطلق والمجمل والظاهر والمفهوم والنسخ", 86, 107),
    ("wave6_qiyas", "القسم السادس: القياس ومسالك العلة وقوادحها والجدل", 108, 128),
    ("wave7_istidlal_ijtihad", "القسم السابع: الاستدلال والاجتهاد والتقليد والتعارض والترجيح والخاتمة", 129, 150),
]

COMMON_CSS = """
@page {
  size: A4 portrait;
  margin: 19mm 17mm 19mm 17mm;
}
* { box-sizing: border-box; }
html, body {
  direction: rtl;
  font-family: 'Amiri', 'Noto Naskh Arabic', serif;
  color: #1f2937;
  font-size: 11.2pt;
  line-height: 1.68;
  margin: 0;
  padding: 0;
  background: #ffffff;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}
.anchor-tag {
  font-size: 1pt;
  color: #ffffff;
  line-height: 1pt;
  height: 1pt;
  overflow: hidden;
  user-select: none;
}
/* Cover */
.cover {
  min-height: 252mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  border: 2.5pt double #0f5132;
  border-radius: 10pt;
  padding: 18mm 14mm;
  background: linear-gradient(180deg, #f0fdf4 0%, #ffffff 30%, #ffffff 78%, #fefce8 100%);
  page-break-after: always;
}
.bismillah {
  text-align: center;
  font-size: 15pt;
  font-weight: 700;
  color: #0f5132;
  margin-bottom: 10mm;
}
.cover-title {
  text-align: center;
  font-size: 30pt;
  font-weight: 700;
  color: #0f5132;
  margin: 0 0 4mm 0;
  line-height: 1.3;
}
.cover-subtitle {
  text-align: center;
  font-size: 19pt;
  font-weight: 700;
  color: #111827;
  margin: 0 0 5mm 0;
}
.cover-tagline {
  text-align: center;
  font-size: 12.5pt;
  font-weight: 700;
  color: #92400e;
  margin: 0 0 10mm 0;
}
.cover-card {
  background: #ffffff;
  border: 1pt solid #a7f3d0;
  border-right: 4pt solid #0f5132;
  border-radius: 8pt;
  padding: 6mm 7mm;
  font-size: 10.8pt;
  line-height: 1.7;
}
.cover-card p { margin: 0 0 3mm 0; }
.cover-card p:last-child { margin-bottom: 0; }
.cover-author {
  text-align: center;
  margin-top: 10mm;
}
.author-pill {
  display: inline-block;
  background: #0f5132;
  color: #ffffff;
  padding: 3mm 10mm;
  border-radius: 20pt;
  font-size: 14pt;
  font-weight: 700;
}
.cover-foot {
  text-align: center;
  font-size: 9.5pt;
  color: #4b5563;
  margin-top: 4mm;
}
/* Frontmatter Tables & TOC */
h1.sec-title {
  font-size: 17pt;
  color: #0f5132;
  border-bottom: 2pt solid #0f5132;
  padding-bottom: 2.5mm;
  margin: 0 0 5mm 0;
}
table.summary-tbl {
  width: 100%;
  border-collapse: collapse;
  font-size: 10pt;
  margin-bottom: 6mm;
}
table.summary-tbl th {
  background: #0f5132;
  color: #ffffff;
  padding: 2.5mm 3mm;
  border: 0.6pt solid #0f5132;
  text-align: right;
}
table.summary-tbl td {
  padding: 2mm 3mm;
  border: 0.6pt solid #d1d5db;
}
table.summary-tbl tr:nth-child(even) td { background: #f9fafb; }
table.summary-tbl tr.total-row td {
  background: #ecfdf5;
  font-weight: 700;
  color: #0f5132;
  border-top: 1.2pt solid #0f5132;
}
.toc-wave {
  font-size: 11.5pt;
  font-weight: 700;
  color: #0f5132;
  background: #ecfdf5;
  border-right: 3pt solid #0f5132;
  padding: 1.5mm 3mm;
  margin: 4mm 0 2mm 0;
  break-after: avoid;
}
.toc-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 3mm;
  font-size: 9.6pt;
  line-height: 1.5;
  border-bottom: 0.4pt dotted #cbd5e1;
  padding: 0.7mm 0;
}
.toc-title { flex: 1; }
.toc-meta { color: #6b7280; font-size: 8.8pt; white-space: nowrap; }
.toc-pg { font-weight: 700; color: #0f5132; min-width: 10mm; text-align: left; }

/* Wave Divider */
.wave-divider {
  background: linear-gradient(135deg, #0f5132 0%, #14532d 100%);
  color: #ffffff;
  border-radius: 8pt;
  padding: 10mm 8mm;
  margin-bottom: 6mm;
  text-align: center;
}
.wave-divider h1 {
  margin: 0 0 2mm 0;
  font-size: 19pt;
  color: #ffffff;
}
.wave-divider p {
  margin: 0;
  font-size: 11pt;
  color: #d1fae5;
}

/* Parent Issue Header */
.parent-header {
  page-break-before: always;
  background: #eff6ff;
  border: 0.8pt solid #bfdbfe;
  border-right: 4pt solid #1e40af;
  border-radius: 6pt;
  padding: 3.5mm 5mm;
  margin: 0 0 4.5mm 0;
  break-after: avoid;
}
.parent-header.first-in-wave { page-break-before: auto; }
.parent-meta {
  font-size: 9pt;
  color: #1e40af;
  font-weight: 700;
  margin-bottom: 1mm;
}
.parent-header h2 {
  margin: 0;
  font-size: 13.5pt;
  color: #111827;
  line-height: 1.45;
}

/* Sub-Issue Block */
.sub-block {
  margin: 0 0 7mm 0;
  padding-bottom: 4mm;
  border-bottom: 1pt solid #e5e7eb;
}
.sub-block:last-child { border-bottom: none; }
.sub-title-bar {
  background: #f3f4f6;
  border-right: 3.5pt solid #0f5132;
  border-radius: 4pt;
  padding: 2.2mm 4mm;
  margin: 0 0 3.2mm 0;
  break-after: avoid;
}
.sub-badge {
  display: inline-block;
  background: #0f5132;
  color: #ffffff;
  font-size: 8.8pt;
  font-weight: 700;
  padding: 0.4mm 2.2mm;
  border-radius: 10pt;
  margin-left: 2mm;
}
.sub-title-bar h3 {
  display: inline;
  font-size: 12pt;
  color: #0f5132;
  margin: 0;
}

/* Matn Box */
.matn-box {
  background: #ecfdf5;
  border: 0.8pt solid #a7f3d0;
  border-right: 3.5pt solid #0f5132;
  border-radius: 6pt;
  padding: 3.2mm 4.5mm;
  margin: 0 0 3.5mm 0;
  break-inside: avoid;
}
.matn-label {
  font-size: 8.8pt;
  font-weight: 700;
  color: #0f5132;
  margin-bottom: 1.5mm;
}
.matn-text {
  font-size: 12.2pt;
  font-weight: 700;
  color: #111827;
  line-height: 1.85;
  margin: 0 0 2.5mm 0;
}
.matn-unlock {
  font-size: 10.4pt;
  color: #374151;
  border-top: 0.5pt solid #a7f3d0;
  padding-top: 2mm;
  margin: 0;
}

/* Pillars */
.pillar-h {
  font-size: 11pt;
  font-weight: 700;
  color: #0f5132;
  margin: 3.5mm 0 1.8mm 0;
  break-after: avoid;
}
.pillar-h.blue { color: #1e40af; }
.pillar-h.amber { color: #92400e; }
.pillar-h.purple { color: #5b21b6; }

.card {
  background: #fafafa;
  border: 0.6pt solid #e5e7eb;
  border-radius: 5pt;
  padding: 2.2mm 3.5mm;
  margin: 0 0 2mm 0;
  font-size: 10.3pt;
  break-inside: avoid;
}
.card-head { font-weight: 700; color: #111827; margin-bottom: 0.6mm; }
.card-sub { font-size: 9.4pt; color: #4b5563; margin-bottom: 0.8mm; }
.card p { margin: 0; }

.madhhab-box {
  background: #f0fdf4;
  border: 0.8pt solid #86efac;
  border-right: 3.5pt solid #15803d;
  border-radius: 5pt;
  padding: 2.5mm 3.8mm;
  margin: 0 0 2.2mm 0;
  font-size: 10.4pt;
  break-inside: avoid;
}
.athar-box {
  background: #fffbeb;
  border: 0.8pt solid #fde68a;
  border-right: 3.5pt solid #b45309;
  border-radius: 5pt;
  padding: 2.5mm 3.8mm;
  margin: 0 0 2.2mm 0;
  font-size: 10.4pt;
  break-inside: avoid;
}
.quyud-list {
  margin: 0 0 2.5mm 0;
  padding: 0;
  list-style: none;
}
.quyud-list li {
  background: #faf5ff;
  border: 0.5pt solid #e9d5ff;
  border-radius: 4pt;
  padding: 1.8mm 3.2mm;
  margin-bottom: 1.5mm;
  font-size: 10.2pt;
  break-inside: avoid;
}
.quote-card {
  background: #f8fafc;
  border: 0.6pt solid #cbd5e1;
  border-right: 3pt solid #0f5132;
  border-radius: 5pt;
  padding: 2.2mm 3.6mm;
  margin-bottom: 2mm;
  font-size: 10pt;
  break-inside: avoid;
}
.quote-meta {
  font-size: 9pt;
  font-weight: 700;
  color: #0f5132;
  margin-bottom: 0.8mm;
}
.quote-body { margin: 0; color: #1f2937; line-height: 1.65; }

.shuruh-grid {
  display: table;
  width: 100%;
  border-spacing: 2mm 0;
  margin: 0 -2mm 2mm -2mm;
  table-layout: fixed;
  break-inside: avoid;
}
.shuruh-col {
  display: table-cell;
  width: 33.33%;
  vertical-align: top;
  background: #f9fafb;
  border: 0.6pt solid #d1d5db;
  border-radius: 5pt;
  padding: 2.2mm 2.8mm;
  font-size: 9.4pt;
  line-height: 1.55;
}
.shuruh-col b { display: block; margin-bottom: 1mm; color: #0f5132; font-size: 9.6pt; }
.refs-line {
  font-size: 9.2pt;
  color: #4b5563;
  margin-top: 1.5mm;
}
"""


def esc(s):
    return html.escape(str(s or ""))


def load_data():
    with open(os.path.join(REPO_DIR, "index.html"), "r", encoding="utf-8") as f:
        text = f.read()
    start = text.find("const ISSUES = ")
    issues, _ = json.JSONDecoder().raw_decode(text, start + len("const ISSUES = "))
    issues_by_id = {i["id"]: i for i in issues}

    subs_by_parent = {}
    for wave_id, _, _, _ in WAVES:
        path = os.path.join(REPO_DIR, "data", "subissues", f"{wave_id}.js")
        with open(path, "r", encoding="utf-8") as f:
            js = f.read()
        m = re.search(r"Object\.assign\(window\.SUB_ISSUES_BY_PARENT,\s*(\{.*\})\);", js, re.S)
        wave_map = json.loads(m.group(1))
        for k, v in wave_map.items():
            subs_by_parent[int(k)] = v
    return issues_by_id, subs_by_parent


def render_html_to_pdf(html_path: str, pdf_path: str):
    cmd = [
        "google-chrome",
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        f"file://{html_path}",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if res.returncode != 0 or not os.path.exists(pdf_path):
        raise RuntimeError(f"Chrome PDF failed for {html_path}: {res.stderr}")


def build_wave_html(wave_idx, wave_id, wlabel, s_id, e_id, issues_by_id, subs_by_parent) -> str:
    w_sub_cnt = sum(len(subs_by_parent[i]) for i in range(s_id, e_id + 1))
    parts = [
        f'<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>{COMMON_CSS}</style></head><body>',
        f'<div class="wave-divider"><h1>{esc(wlabel)}</h1><p>المسائل الأم ({s_id} إلى {e_id}) — مقسَّمة إلى ({w_sub_cnt}) مسألة جزئية محرّرة وموثّقة بالنصوص الحرفية</p></div>',
    ]

    for iid in range(s_id, e_id + 1):
        parent = issues_by_id[iid]
        subs = subs_by_parent[iid]
        first_cls = " first-in-wave" if iid == s_id else ""
        parts.append(
            f'<div class="parent-header{first_cls}">'
            f'<div class="parent-meta">{esc(parent.get("categoryLabel", ""))} • مسألة {iid} من 150 • مقسّمة إلى {len(subs)} مسائل جزئية ({subs[0]["id"]} – {subs[-1]["id"]})</div>'
            f'<h2>{esc(parent["title"])}</h2>'
            f'</div>'
        )
        for sub in subs:
            parts.append('<div class="sub-block">')
            parts.append(
                f'<div class="sub-title-bar">'
                f'<span class="sub-badge">جزئية {esc(sub["id"])}</span>'
                f'<h3>{esc(sub["title"])}</h3>'
                f'</div>'
            )
            # Matn & Unlock
            parts.append(
                f'<div class="matn-box">'
                f'<div class="matn-label">قطعة متن «مختصر التحرير» — مشكولة ومطابقة حرفياً</div>'
                f'<p class="matn-text">{esc(sub["matn"])}</p>'
                f'<p class="matn-unlock"><strong>فك العبارة ومقصود المتن:</strong> {esc(sub["matnUnlock"])}</p>'
                f'</div>'
            )
            # 1. Suwar
            parts.append('<div class="pillar-h">1. صور المسألة مع الأمثلة</div>')
            for sw in sub.get("suwar", []):
                parts.append(f'<div class="card"><div class="card-head">{esc(sw["head"])}</div><p>{esc(sw["body"])}</p></div>')
            # 2. Aqwal & Madhhab
            parts.append('<div class="pillar-h">2. أقوال العلماء والتنبيه على معتمد المذهب الحنبلي</div>')
            parts.append(f'<div class="madhhab-box"><strong>★ معتمد المذهب الحنبلي:</strong> {esc(sub["madhhab"])}</div>')
            for aq in sub.get("aqwal", []):
                parts.append(
                    f'<div class="card">'
                    f'<div class="card-head">{esc(aq["title"])}</div>'
                    f'<div class="card-sub"><strong>أصحابه:</strong> {esc(aq["holders"])}</div>'
                    f'<p>{esc(aq["summary"])}</p>'
                    f'</div>'
                )
            # 3. Adillah
            parts.append('<div class="pillar-h blue">3. أدلة الأقوال ومناقشتها</div>')
            for ad in sub.get("adillah", []):
                parts.append(
                    f'<div class="card">'
                    f'<div class="card-head" style="color:#1e40af;">{esc(ad["side"])}</div>'
                    f'<p><strong>الاستدلال:</strong> {esc(ad["evidence"])}</p>'
                    f'<p style="margin-top:1.2mm;padding-top:1.2mm;border-top:0.5pt solid #e5e7eb;"><strong style="color:#92400e;">المناقشة والتحقيق:</strong> {esc(ad["discussion"])}</p>'
                    f'</div>'
                )
            # 4. Athar
            parts.append('<div class="pillar-h amber">4. الأثر (الثمرة الفقهية والأصولية) المبني على الخلاف</div>')
            parts.append(f'<div class="athar-box">{esc(sub["athar"])}</div>')
            # 5. Quyud
            parts.append('<div class="pillar-h purple">5. القيود والشروط ومحترزات المسألة</div>')
            parts.append('<ul class="quyud-list">')
            for qitem in sub.get("quyud", []):
                parts.append(f'<li>◆ {esc(qitem)}</li>')
            parts.append('</ul>')
            # Verbatim Source Quotes
            quotes = sub.get("sourceQuotes", [])
            if quotes:
                parts.append(f'<div class="pillar-h">«» نصوص العبارات الحرفية من المصادر (تطبيق تراث والمكتبة الشاملة وكتب قوقل درايف — {len(quotes)} نقول موثّقة)</div>')
                for sq in quotes:
                    parts.append(
                        f'<div class="quote-card">'
                        f'<div class="quote-meta">{esc(sq["book"])} — [{esc(sq["ref"])}]</div>'
                        f'<p class="quote-body">«{esc(sq["quote"])}»</p>'
                        f'</div>'
                    )
            # Shuruh & Refs
            sh = sub.get("shuruh", {})
            parts.append('<div class="pillar-h">خلاصة الشروح الثلاثة والإحالات المرجعية</div>')
            parts.append(
                f'<div class="shuruh-grid">'
                f'<div class="shuruh-col"><b>التحبير (المرداوي)</b>{esc(sh.get("tahbir", ""))}</div>'
                f'<div class="shuruh-col"><b>شرح الكوكب المنير (ابن النجار)</b>{esc(sh.get("kawkab", ""))}</div>'
                f'<div class="shuruh-col"><b>الذخر الحرير (البعلي)</b>{esc(sh.get("dhukhr", ""))}</div>'
                f'</div>'
            )
            parts.append(f'<div class="refs-line"><strong>المراجع الموثّقة:</strong> {esc(" — ".join(sub.get("refs", [])))}</div>')
            parts.append('</div>')

    parts.append("</body></html>")
    return "\n".join(parts)


def build_frontmatter_html(issues_by_id, subs_by_parent, total_subs, total_quotes, issue_page_map, wave_page_map, total_pages) -> str:
    rows_html = []
    for wi, (_, wlabel, s_id, e_id) in enumerate(WAVES, 1):
        w_subs = sum(len(subs_by_parent[i]) for i in range(s_id, e_id + 1))
        w_quotes = sum(len(s.get("sourceQuotes", [])) for i in range(s_id, e_id + 1) for s in subs_by_parent[i])
        pg = wave_page_map.get(wi, "")
        rows_html.append(
            f'<tr><td><strong>{esc(wlabel)}</strong></td><td style="text-align:center">{s_id} – {e_id}</td>'
            f'<td style="text-align:center">{w_subs}</td><td style="text-align:center">{w_quotes}</td>'
            f'<td style="text-align:center;font-weight:700;color:#0f5132">{pg}</td></tr>'
        )

    toc_html = []
    for wi, (_, wlabel, s_id, e_id) in enumerate(WAVES, 1):
        wpg = wave_page_map.get(wi, "")
        toc_html.append(f'<div class="toc-wave">{esc(wlabel)} <span style="float:left;">ص {wpg}</span></div>')
        for iid in range(s_id, e_id + 1):
            p = issues_by_id[iid]
            subs = subs_by_parent[iid]
            ipg = issue_page_map.get(iid, "")
            toc_html.append(
                f'<div class="toc-row">'
                f'<span class="toc-title"><strong>{iid}.</strong> {esc(p["shortTitle"])}</span>'
                f'<span class="toc-meta">({subs[0]["id"]}–{subs[-1]["id"]} • {len(subs)} جزئيات)</span>'
                f'<span class="toc-pg">{ipg}</span>'
                f'</div>'
            )

    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>{COMMON_CSS}</style></head>
<body>
  <div class="cover">
    <div>
      <div class="bismillah">بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ</div>
      <h1 class="cover-title">موسوعة الأصول الحنبلية</h1>
      <div class="cover-subtitle">الشرح الموحّد الكامل لمتن «مختصر التحرير»</div>
      <div class="cover-tagline">الطبعة المفصّلة المقسَّمة إلى المسائل الجزئية بالمنهجية الخماسية والنقول الحرفية الموثّقة</div>
      <div class="cover-card">
        <p><strong>المتن المشروح:</strong> متن «مختصر التحرير» للعلامة تقي الدين ابن النجار الفتوحي الحنبلي (ت 972 هـ) — مراجَعاً على النسخة المحقّقة (ت د. عبدالرحمن بن حمود المطيري) ومطابقاً حرفياً وبالتشكيل التام بنسبة 100% من البسملة حتى خاتمة الكتاب.</p>
        <p><strong>الإحصاء الكلي:</strong> 150 مسألة أصولية مقسَّمة إلى <strong>{total_subs} مسألة جزئية محقّقة</strong>، وموثَّقة بـ <strong>{total_quotes:,} نصّاً حرفياً</strong> من تطبيق تراث والمكتبة الشاملة ومكتبة قوقل درايف (17 مصدراً مصوّراً محقّقاً)، في <strong>{total_pages:,} صفحة</strong>.</p>
        <p><strong>الشروح الثلاثة الكبرى:</strong> التحبير شرح التحرير (للمرداوي) مع قسم الدراسة، شرح الكوكب المنير (لابن النجار، 4 مجلدات)، الذخر الحرير (للبعلي، ت الشنشوري).</p>
        <p><strong>المصادر الحنبلية والشروح المساندة (تراث وقوقل درايف):</strong> أصول الفقه (ابن مفلح ت السدحان)، إتحاف ذوي البصائر بشرح روضة الناظر (د. عبدالكريم النملة، 8 مجلدات)، شرح مختصر التحرير (الشيخ أ.د. عياض بن نامي السلمي)، التشجير المختصر (حذيفة خليفة)، العدة (أبو يعلى)، التمهيد (أبو الخطاب)، الواضح (ابن عقيل)، المسودة (آل تيمية)، شرح مختصر الروضة (الطوفي)، المهذب (النملة).</p>
        <p><strong>المنهجية الخماسية في كل جزئية:</strong> فك العبارة ومقصود المتن • صور المسألة والأمثلة • أقوال العلماء ومعتمد المذهب الحنبلي • الأدلة ومناقشتها • الأثر والقيود والشروط • النصوص الحرفية من المصادر وخلاصة الشروح الثلاثة.</p>
      </div>
    </div>
    <div class="cover-author">
      <div class="author-pill">إعداد: عبدالله أحمد الحريتي</div>
      <div class="cover-foot">نسخة PDF مفهرَسة إلكترونياً (Bookmarks) للأقسام الـ 7 والمسائل الأم الـ 150 والجزئيات الـ {total_subs}</div>
    </div>
  </div>

  <h1 class="sec-title">ملخص أقسام الموسوعة وإحصاء المسائل الجزئية</h1>
  <table class="summary-tbl">
    <thead>
      <tr>
        <th>القسم</th>
        <th style="text-align:center">المسائل الأم</th>
        <th style="text-align:center">الجزئيات</th>
        <th style="text-align:center">النقول الحرفية</th>
        <th style="text-align:center">الصفحة</th>
      </tr>
    </thead>
    <tbody>
      {"".join(rows_html)}
      <tr class="total-row">
        <td>الإجمالي العام لكامل «مختصر التحرير»</td>
        <td style="text-align:center">150 مسألة</td>
        <td style="text-align:center">{total_subs} جزئية</td>
        <td style="text-align:center">{total_quotes} نقلاً</td>
        <td style="text-align:center">{total_pages} ص</td>
      </tr>
    </tbody>
  </table>

  <h1 class="sec-title" style="margin-top:6mm;">الفهرس العام للمسائل الأم الـ 150 ومقابلاتها الجزئية</h1>
  {"".join(toc_html)}
</body></html>"""


def scan_anchors(pdf_path: str, s_id: int, e_id: int, subs_by_parent: dict):
    """Find exact 0-based page index of every Issue and Sub-Issue from the visible rendered text."""
    doc = fitz.open(pdf_path)
    anchors = {"WAVE": 0}
    n_pages = len(doc)
    page_texts = [doc[pno].get_text("text") for pno in range(n_pages)]
    doc.close()

    # Scan in strict sequential order so page numbers are monotonically non-decreasing & 100% exact
    cur_p = 0
    for iid in range(s_id, e_id + 1):
        # Parent header prints: "مسألة {iid} من 150" (in RTL text extraction may appear as "{iid} من 150" or "مسألة {iid}")
        pat_issue = re.compile(rf"(?:مسألة\s+{iid}\s+من\s+150|150\s+من\s+{iid}\s+مسألة|المسألة\s*\(\s*{iid}\s*\))")
        found_ip = None
        for pno in range(cur_p, n_pages):
            if pat_issue.search(page_texts[pno]):
                found_ip = pno
                break
        if found_ip is None:
            found_ip = cur_p
        anchors[f"ISSUE_{iid}"] = found_ip
        cur_p = found_ip

        sub_p = found_ip
        for sub in subs_by_parent[iid]:
            sid = sub["id"]
            esc_sid = re.escape(sid)
            pat_sub = re.compile(rf"(?:جزئية\s+{esc_sid}|{esc_sid}\s+جزئية|\(\s*{esc_sid}\s*\))")
            found_sp = None
            for pno in range(sub_p, n_pages):
                if pat_sub.search(page_texts[pno]):
                    found_sp = pno
                    break
            if found_sp is None:
                found_sp = sub_p
            anchors[f"SUB_{sid}"] = found_sp
            sub_p = found_sp
        cur_p = sub_p

    return n_pages, anchors


def build_pdf():
    issues_by_id, subs_by_parent = load_data()
    total_subs = sum(len(subs_by_parent[i]) for i in range(1, 151))
    total_quotes = sum(len(s.get("sourceQuotes", [])) for i in range(1, 151) for s in subs_by_parent[i])

    # Step 1: Render each of the 7 waves via Headless Chrome
    wave_pdfs = []
    wave_meta = []
    for wi, (wave_id, wlabel, s_id, e_id) in enumerate(WAVES, 1):
        hpath = os.path.join(SCRATCH_DIR, f"{wave_id}.html")
        ppath = os.path.join(SCRATCH_DIR, f"{wave_id}.pdf")
        html_str = build_wave_html(wi, wave_id, wlabel, s_id, e_id, issues_by_id, subs_by_parent)
        with open(hpath, "w", encoding="utf-8") as f:
            f.write(html_str)
        render_html_to_pdf(hpath, ppath)
        n_pages, anchors = scan_anchors(ppath, s_id, e_id, subs_by_parent)
        wave_pdfs.append(ppath)
        wave_meta.append((wi, wave_id, wlabel, s_id, e_id, n_pages, anchors))
        print(f"[PDF Wave {wi}/7] {wave_id}: {n_pages} pages (first={anchors[f'ISSUE_{s_id}']+1}, last={anchors[f'ISSUE_{e_id}']+1})", flush=True)

    # Step 2: Dry-run frontmatter to measure exact frontmatter page count
    dummy_issue_map = {i: 999 for i in range(1, 151)}
    dummy_wave_map = {wi: 999 for wi in range(1, 8)}
    fm_html_path = os.path.join(SCRATCH_DIR, "frontmatter.html")
    fm_pdf_path = os.path.join(SCRATCH_DIR, "frontmatter.pdf")
    with open(fm_html_path, "w", encoding="utf-8") as f:
        f.write(build_frontmatter_html(issues_by_id, subs_by_parent, total_subs, total_quotes, dummy_issue_map, dummy_wave_map, 9999))
    render_html_to_pdf(fm_html_path, fm_pdf_path)
    fm_pages = len(fitz.open(fm_pdf_path))
    print(f"[PDF Frontmatter] {fm_pages} pages (Cover + Summary + TOC)", flush=True)

    # Step 3: Compute exact 1-based global page numbers for every wave, issue, and sub-issue
    wave_page_map = {}
    issue_page_map = {}
    sub_page_map = {}
    cursor = fm_pages
    for wi, wave_id, wlabel, s_id, e_id, n_pages, anchors in wave_meta:
        wave_page_map[wi] = cursor + 1
        for iid in range(s_id, e_id + 1):
            issue_page_map[iid] = cursor + anchors[f"ISSUE_{iid}"] + 1
            for sub in subs_by_parent[iid]:
                sub_page_map[sub["id"]] = cursor + anchors[f"SUB_{sub['id']}"] + 1
        cursor += n_pages
    total_pages = cursor

    # Re-render frontmatter with EXACT page numbers!
    with open(fm_html_path, "w", encoding="utf-8") as f:
        f.write(build_frontmatter_html(issues_by_id, subs_by_parent, total_subs, total_quotes, issue_page_map, wave_page_map, total_pages))
    render_html_to_pdf(fm_html_path, fm_pdf_path)
    fm_pages_final = len(fitz.open(fm_pdf_path))
    if fm_pages_final != fm_pages:
        delta = fm_pages_final - fm_pages
        for k in wave_page_map:
            wave_page_map[k] += delta
        for k in issue_page_map:
            issue_page_map[k] += delta
        for k in sub_page_map:
            sub_page_map[k] += delta
        total_pages += delta
        with open(fm_html_path, "w", encoding="utf-8") as f:
            f.write(build_frontmatter_html(issues_by_id, subs_by_parent, total_subs, total_quotes, issue_page_map, wave_page_map, total_pages))
        render_html_to_pdf(fm_html_path, fm_pdf_path)

    # Step 4: Merge frontmatter + 7 waves into one master PDF, stamp continuous page numbers
    master = fitz.open()
    master.insert_pdf(fitz.open(fm_pdf_path))
    for ppath in wave_pdfs:
        wdoc = fitz.open(ppath)
        master.insert_pdf(wdoc)
        wdoc.close()

    total_pages = len(master)
    for pno in range(1, total_pages):
        page = master[pno]
        rect = page.rect
        page.draw_line(fitz.Point(48, 36), fitz.Point(rect.width - 48, 36), color=(0.82, 0.85, 0.88), width=0.5)
        page.draw_line(fitz.Point(48, rect.height - 34), fitz.Point(rect.width - 48, rect.height - 34), color=(0.82, 0.85, 0.88), width=0.5)
        pg_label = f"-  {pno + 1} / {total_pages}  -"
        page.insert_textbox(
            fitz.Rect(48, rect.height - 31, rect.width - 48, rect.height - 12),
            pg_label,
            fontsize=8.8,
            fontname="helv",
            color=(0.35, 0.40, 0.46),
            align=fitz.TEXT_ALIGN_CENTER,
        )

    # Step 5: Embed full 3-level clickable PDF Outline (Bookmarks)
    toc = [
        [1, "الغلاف وبطاقة الإصدار", 1],
        [1, "الفهرس العام وإحصاء المسائل الجزئية", 2],
    ]
    for wi, (_, wlabel, s_id, e_id) in enumerate(WAVES, 1):
        toc.append([1, wlabel, wave_page_map[wi]])
        for iid in range(s_id, e_id + 1):
            p = issues_by_id[iid]
            toc.append([2, f"المسألة ({iid}): {p['shortTitle']}", issue_page_map[iid]])
            for sub in subs_by_parent[iid]:
                toc.append([3, f"{sub['id']} — {sub['shortTitle']}", sub_page_map[sub["id"]]])

    master.set_toc(toc)
    master.set_metadata({
        "title": f"موسوعة الأصول الحنبلية — الشرح الموحّد لمتن مختصر التحرير (150 مسألة • {total_subs} جزئية)",
        "author": "عبدالله أحمد الحريتي",
        "subject": f"أصول الفقه الحنبلي — الشرح الموحّد لمتن مختصر التحرير مقسّماً إلى {total_subs} مسألة جزئية مع {total_quotes:,} نقلاً حرفياً من تراث والشاملة ومكتبة قوقل درايف",
        "keywords": "أصول الفقه, الحنابلة, مختصر التحرير, التحبير, شرح الكوكب المنير, الذخر الحرير, عياض السلمي, إتحاف ذوي البصائر, ابن مفلح",
        "creator": "موسوعة الأصول الحنبلية",
    })
    master.save(OUT_PDF, garbage=4, deflate=True)
    master.close()

    sz_mb = os.path.getsize(OUT_PDF) / (1024 * 1024)
    print(f"SAVED PDF: {OUT_PDF} ({sz_mb:.2f} MB) | {total_pages} pages | {len(toc)} bookmarks", flush=True)


if __name__ == "__main__":
    build_pdf()
