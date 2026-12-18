#!/usr/bin/env python3
"""
Generate publication-grade Arabic RTL PDF edition of
موسوعة الأصول الحنبلية — الشرح الموحّد لمتن «مختصر التحرير» (المسار الأول)
covering all 150 parent issues divided into 576 verified sub-issues
synthesized strictly from Track 1 accredited sources under the Six-Element Methodology.

Architecture:
- Loads all 150 verified Stage 2 merged JSON files (`data/unified/stage2_merged/issue_001..150.json`).
- Renders each of the 7 waves as crisp vector HTML -> PDF in parallel via Headless Chrome
  using locally installed Amiri & Noto Naskh Arabic fonts (zero external network dependency).
- Measures exact starting page of every Section, Parent Issue (1-150), and Sub-Issue (1.1-150.4)
  directly from the rendered wave PDFs via PyMuPDF (fitz).
- Renders Cover + Methodology + Exact Table of Contents (with exact page numbers!) as frontmatter PDF.
- Merges frontmatter + all 7 wave PDFs via PyMuPDF, stamps continuous page numbers,
  embeds full 3-level clickable PDF Bookmarks (Outline: 7 Sections -> 150 Issues -> 576 Sub-Issues),
  sets Arabic PDF metadata, and saves with lossless compression (`garbage=4, deflate=True`).
"""

import concurrent.futures
import html
import json
import os
import re
import subprocess
import sys

import fitz  # PyMuPDF

REPO_DIR = "/home/antigravity/3bdallh1990-jpg/Encyclopedia"
STAGE2_DIR = os.path.join(REPO_DIR, "data", "unified", "stage2_merged")
SCRATCH_DIR = os.environ.get("ENCYCLOPEDIA_PDF_SCRATCH", "/tmp/encyclopedia_pdf_build")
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
  font-size: 11.0pt;
  line-height: 1.66;
  margin: 0;
  padding: 0;
  background: #ffffff;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}
/* Cover */
.cover {
  min-height: 252mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  border: 2.5pt double #0f5132;
  border-radius: 10pt;
  padding: 16mm 13mm;
  background: linear-gradient(180deg, #f0fdf4 0%, #ffffff 30%, #ffffff 78%, #fefce8 100%);
  page-break-after: always;
}
.bismillah {
  text-align: center;
  font-size: 15pt;
  font-weight: 700;
  color: #0f5132;
  margin-bottom: 8mm;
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
  margin: 0 0 8mm 0;
}
.cover-card {
  background: #ffffff;
  border: 1pt solid #a7f3d0;
  border-right: 4pt solid #0f5132;
  border-radius: 8pt;
  padding: 5.5mm 6.5mm;
  font-size: 10.4pt;
  line-height: 1.68;
}
.cover-card p { margin: 0 0 2.8mm 0; }
.cover-card p:last-child { margin-bottom: 0; }
.cover-author {
  text-align: center;
  margin-top: 8mm;
}
.author-pill {
  display: inline-block;
  background: #0f5132;
  color: #ffffff;
  padding: 2.8mm 10mm;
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
  font-size: 16.5pt;
  color: #0f5132;
  border-bottom: 2pt solid #0f5132;
  padding-bottom: 2.2mm;
  margin: 0 0 5mm 0;
}
table.summary-tbl {
  width: 100%;
  border-collapse: collapse;
  font-size: 9.8pt;
  margin-bottom: 6mm;
}
table.summary-tbl th {
  background: #0f5132;
  color: #ffffff;
  padding: 2.4mm 2.8mm;
  border: 0.6pt solid #0f5132;
  text-align: right;
}
table.summary-tbl td {
  padding: 1.9mm 2.8mm;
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
  font-size: 11.2pt;
  font-weight: 700;
  color: #0f5132;
  background: #ecfdf5;
  border-right: 3pt solid #0f5132;
  padding: 1.4mm 3mm;
  margin: 4mm 0 2mm 0;
  break-after: avoid;
}
.toc-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 3mm;
  font-size: 9.5pt;
  line-height: 1.5;
  border-bottom: 0.4pt dotted #cbd5e1;
  padding: 0.7mm 0;
}
.toc-title { flex: 1; }
.toc-meta { color: #6b7280; font-size: 8.7pt; white-space: nowrap; }
.toc-pg { font-weight: 700; color: #0f5132; min-width: 10mm; text-align: left; }

/* Wave Divider */
.wave-divider {
  background: linear-gradient(135deg, #0f5132 0%, #14532d 100%);
  color: #ffffff;
  border-radius: 8pt;
  padding: 9mm 8mm;
  margin-bottom: 6mm;
  text-align: center;
}
.wave-divider h1 {
  margin: 0 0 2mm 0;
  font-size: 18.5pt;
  color: #ffffff;
}
.wave-divider p {
  margin: 0;
  font-size: 10.8pt;
  color: #d1fae5;
}

/* Parent Issue Header */
.parent-header {
  page-break-before: always;
  background: #eff6ff;
  border: 0.8pt solid #bfdbfe;
  border-right: 4pt solid #1e40af;
  border-radius: 6pt;
  padding: 3.2mm 4.8mm;
  margin: 0 0 4.5mm 0;
  break-after: avoid;
}
.parent-header.first-in-wave { page-break-before: auto; }
.parent-meta {
  font-size: 8.8pt;
  color: #1e40af;
  font-weight: 700;
  margin-bottom: 1mm;
}
.parent-header h2 {
  margin: 0;
  font-size: 13.2pt;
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
  padding: 2.2mm 3.8mm;
  margin: 0 0 3mm 0;
  break-after: avoid;
}
.sub-badge {
  display: inline-block;
  background: #0f5132;
  color: #ffffff;
  font-size: 8.6pt;
  font-weight: 700;
  padding: 0.4mm 2.2mm;
  border-radius: 10pt;
  margin-left: 2mm;
}
.sub-title-bar h3 {
  display: inline;
  font-size: 11.8pt;
  color: #0f5132;
  margin: 0;
}

/* Matn Box */
.matn-box {
  background: #ecfdf5;
  border: 0.8pt solid #a7f3d0;
  border-right: 3.5pt solid #0f5132;
  border-radius: 6pt;
  padding: 3mm 4.2mm;
  margin: 0 0 3mm 0;
  break-inside: avoid;
}
.matn-label {
  font-size: 8.6pt;
  font-weight: 700;
  color: #0f5132;
  margin-bottom: 1.2mm;
}
.matn-text {
  font-size: 12pt;
  font-weight: 700;
  color: #111827;
  line-height: 1.82;
  margin: 0 0 2.2mm 0;
}
.matn-sub-p {
  font-size: 10.2pt;
  color: #1f2937;
  border-top: 0.5pt solid #a7f3d0;
  padding-top: 1.8mm;
  margin: 1.8mm 0 0 0;
}

/* Pillars */
.pillar-h {
  font-size: 10.8pt;
  font-weight: 700;
  color: #0f5132;
  margin: 3.5mm 0 1.8mm 0;
  break-after: avoid;
}
.pillar-h.blue { color: #1e40af; }
.pillar-h.teal { color: #0f766e; }
.pillar-h.amber { color: #92400e; }
.pillar-h.purple { color: #5b21b6; }

.card {
  background: #fafafa;
  border: 0.6pt solid #e5e7eb;
  border-radius: 5pt;
  padding: 2.2mm 3.4mm;
  margin: 0 0 2mm 0;
  font-size: 10.1pt;
  break-inside: avoid;
}
.card.muatamad-card {
  background: #f0fdf4;
  border-color: #86efac;
  border-right: 3pt solid #15803d;
}
.card-head { font-weight: 700; color: #111827; margin-bottom: 0.7mm; }
.card-sub { font-size: 9.3pt; color: #4b5563; margin-bottom: 0.9mm; }
.card p { margin: 0 0 1.2mm 0; }
.card p:last-child { margin-bottom: 0; }

.badge {
  display: inline-block;
  font-size: 8.2pt;
  font-weight: 700;
  padding: 0.2mm 2mm;
  border-radius: 8pt;
  margin-left: 1.5mm;
}
.badge-green { background: #dcfce7; color: #166534; }
.badge-teal { background: #ccfbf1; color: #115e59; }
.badge-amber { background: #fef3c7; color: #92400e; }
.badge-purple { background: #f3e8ff; color: #6b21a8; }

.madhhab-box {
  background: #f0fdf4;
  border: 0.8pt solid #86efac;
  border-right: 3.5pt solid #15803d;
  border-radius: 5pt;
  padding: 2.4mm 3.6mm;
  margin: 0 0 2.2mm 0;
  font-size: 10.2pt;
  break-inside: avoid;
}
.opinion-group-h {
  font-size: 10.2pt;
  font-weight: 700;
  color: #1e40af;
  background: #eff6ff;
  border-right: 3pt solid #1e40af;
  padding: 1.4mm 3mm;
  border-radius: 4pt;
  margin: 2.4mm 0 1.8mm 0;
  break-after: avoid;
}
.proof-divider {
  margin-top: 1.2mm;
  padding-top: 1.2mm;
  border-top: 0.5pt solid #e5e7eb;
}
.sabab-box {
  background: #f0fdfa;
  border: 0.8pt solid #99f6e4;
  border-right: 3.5pt solid #0f766e;
  border-radius: 5pt;
  padding: 2.4mm 3.6mm;
  margin: 0 0 2.2mm 0;
  font-size: 10.1pt;
  break-inside: avoid;
}
.athar-box {
  background: #fffbeb;
  border: 0.8pt solid #fde68a;
  border-right: 3.5pt solid #b45309;
  border-radius: 5pt;
  padding: 2.4mm 3.6mm;
  margin: 0 0 2.2mm 0;
  font-size: 10.1pt;
  break-inside: avoid;
}
.sabab-item, .fruit-item {
  margin-top: 1.6mm;
  padding-top: 1.4mm;
  border-top: 0.4pt dashed #cbd5e1;
}
.quyud-list {
  margin: 0 0 2.2mm 0;
  padding: 0;
  list-style: none;
}
.quyud-list li {
  background: #faf5ff;
  border: 0.5pt solid #e9d5ff;
  border-radius: 4pt;
  padding: 1.8mm 3.2mm;
  margin-bottom: 1.5mm;
  font-size: 10pt;
  break-inside: avoid;
}
.refs-box {
  background: #f8fafc;
  border: 0.5pt solid #cbd5e1;
  border-radius: 4pt;
  padding: 1.8mm 3mm;
  font-size: 9pt;
  color: #475569;
  margin-top: 2mm;
  break-inside: avoid;
}
"""


def esc(s):
    return html.escape(str(s or ""))


def format_citation(c):
    book = c.get("book", "")
    vol = c.get("vol")
    pages = c.get("pages", "")
    parts = []
    if vol not in (None, "", 0):
        parts.append(f"ج{vol}")
    if pages:
        parts.append(f"ص {pages}")
    loc = "، ".join(parts)
    return f"{book} ({loc})" if loc else book


def load_stage2_data():
    issues_by_id = {}
    subs_by_parent = {}
    for iid in range(1, 151):
        path = os.path.join(STAGE2_DIR, f"issue_{iid:03d}.json")
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        issues_by_id[iid] = data["parentIssue"]
        subs_by_parent[iid] = data["subIssues"]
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
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    if res.returncode != 0 or not os.path.exists(pdf_path):
        raise RuntimeError(f"Chrome PDF failed for {html_path}: {res.stderr}")


def build_wave_html(wave_idx, wave_id, wlabel, s_id, e_id, issues_by_id, subs_by_parent) -> str:
    w_sub_cnt = sum(len(subs_by_parent[i]) for i in range(s_id, e_id + 1))
    parts = [
        f'<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>{COMMON_CSS}</style></head><body>',
        f'<div class="wave-divider"><h1>{esc(wlabel)}</h1><p>المسائل الأم ({s_id} إلى {e_id}) — مقسَّمة إلى ({w_sub_cnt}) مسألة جزئية محرّرة وفق المنهجية السداسية التفصيلية</p></div>',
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
            el = sub["elements"]
            e1 = el["fakk_wa_surah"]
            e2 = el["aqwal_al_ulama"]
            e3 = el["adillah_wa_munaqashah"]
            e4 = el["sabab_al_khilaf"]
            e5 = el["thamarat_al_khilaf"]
            e6 = el["quyud_wa_shurut"]

            parts.append('<div class="sub-block">')
            parts.append(
                f'<div class="sub-title-bar">'
                f'<span class="sub-badge">جزئية {esc(sub["id"])}</span>'
                f'<h3>{esc(sub["title"])}</h3>'
                f'</div>'
            )

            # 1. فك العبارة وصورة المسألة والأمثلة
            parts.append('<div class="pillar-h">1. فك العبارة وصورة المسألة والأمثلة</div>')
            parts.append(
                f'<div class="matn-box">'
                f'<div class="matn-label">قطعة متن «مختصر التحرير» — مشكولة ومطابقة حرفياً</div>'
                f'<p class="matn-text">{esc(e1["matn"])}</p>'
                f'<p class="matn-sub-p"><strong>فك العبارة:</strong> {esc(e1["fakk_al_ibarah"])}</p>'
                f'<p class="matn-sub-p"><strong>تحرير محل النزاع وصورة المسألة:</strong> {esc(e1["tahrir_mahall_al_niza"])}</p>'
                f'</div>'
            )
            for am in e1.get("amthilah", []):
                parts.append(
                    f'<div class="card">'
                    f'<div class="card-head" style="color:#1e40af;">▪ {esc(am["title"])}</div>'
                    f'<p>{esc(am["detail"])}</p>'
                    f'</div>'
                )

            # 2. أقوال العلماء
            parts.append('<div class="pillar-h">2. أقوال العلماء</div>')
            parts.append(f'<div class="madhhab-box"><strong>★ القول المعتمد في المذهب الحنبلي:</strong> {esc(e2["muatamad"])}</div>')
            for aq in e2.get("aqwal", []):
                is_m = bool(aq.get("is_muatamad"))
                m_cls = " muatamad-card" if is_m else ""
                m_badge = '<span class="badge badge-green">★ المعتمد</span>' if is_m else ""
                parts.append(
                    f'<div class="card{m_cls}">'
                    f'<div class="card-head">{m_badge}{esc(aq["label"])}: {esc(aq["title"])}</div>'
                    f'<div class="card-sub"><strong>القائلون به:</strong> {esc(aq["holders"])}</div>'
                    f'<p>{esc(aq["position"])}</p>'
                    f'</div>'
                )

            # 3. أدلة العلماء ومناقشة الأقوال
            parts.append('<div class="pillar-h blue">3. أدلة العلماء ومناقشة الأقوال</div>')
            for grp in e3:
                parts.append(f'<div class="opinion-group-h">◆ {esc(grp["opinion_label"])}</div>')
                for pr in grp.get("proofs", []):
                    parts.append(
                        f'<div class="card">'
                        f'<div class="card-head" style="color:#1e40af;">▸ {esc(pr["proof_title"])}</div>'
                        f'<p><strong>تقرير الدليل:</strong> {esc(pr["proof_statement"])}</p>'
                        f'<p class="proof-divider"><strong style="color:#0f5132;">وجه الدلالة:</strong> {esc(pr["wajh_al_dalalah"])}</p>'
                        f'<p class="proof-divider"><strong style="color:#92400e;">المناقشة والاعتراضات والردود:</strong> {esc(pr["objections_and_replies"])}</p>'
                        f'</div>'
                    )

            # 4. سبب الخلاف
            parts.append('<div class="pillar-h teal">4. سبب الخلاف</div>')
            sabab_items = []
            for r in e4.get("reasons", []):
                cat_b = f'<span class="badge badge-teal">{esc(r["category"])}</span>' if r.get("category") else ""
                sabab_items.append(
                    f'<div class="sabab-item">{cat_b}<strong>{esc(r["title"])}:</strong> {esc(r["detail"])}</div>'
                )
            parts.append(
                f'<div class="sabab-box">'
                f'<div>{esc(e4.get("summary", ""))}</div>'
                f'{"".join(sabab_items)}'
                f'</div>'
            )

            # 5. ثمرة الخلاف
            parts.append('<div class="pillar-h amber">5. ثمرة الخلاف</div>')
            fruit_items = []
            for fr in e5.get("fruits", []):
                dom_b = f'<span class="badge badge-amber">{esc(fr["domain"])}</span>' if fr.get("domain") else ""
                fruit_items.append(
                    f'<div class="fruit-item">{dom_b}<strong>{esc(fr["title"])}:</strong> {esc(fr["detail"])}</div>'
                )
            parts.append(
                f'<div class="athar-box">'
                f'<div>{esc(e5.get("summary", ""))}</div>'
                f'{"".join(fruit_items)}'
                f'</div>'
            )

            # 6. القيود والشروط
            parts.append('<div class="pillar-h purple">6. القيود والشروط</div>')
            parts.append('<ul class="quyud-list">')
            for qy in e6:
                t_b = f'<span class="badge badge-purple">{esc(qy["type"])}</span>' if qy.get("type") else ""
                parts.append(f'<li>{t_b}<strong>{esc(qy["title"])}:</strong> {esc(qy["detail"])}</li>')
            parts.append('</ul>')

            # Programmatic Citations (no raw quotes)
            cits = sub.get("documentation", {}).get("citations", [])
            if cits:
                cit_line = " — ".join(format_citation(c) for c in cits)
                parts.append(f'<div class="refs-box"><strong>العزو والتوثيق المرجعي:</strong> {esc(cit_line)}</div>')

            parts.append('</div>')

    parts.append("</body></html>")
    return "\n".join(parts)


def build_frontmatter_html(
    issues_by_id,
    subs_by_parent,
    total_subs,
    total_aqwal,
    total_proofs,
    total_citations,
    issue_page_map,
    wave_page_map,
    total_pages,
) -> str:
    rows_html = []
    for wi, (_, wlabel, s_id, e_id) in enumerate(WAVES, 1):
        w_subs_list = [s for i in range(s_id, e_id + 1) for s in subs_by_parent[i]]
        w_subs = len(w_subs_list)
        w_proofs = sum(len(g["proofs"]) for s in w_subs_list for g in s["elements"]["adillah_wa_munaqashah"])
        w_cits = sum(len(s.get("documentation", {}).get("citations", [])) for s in w_subs_list)
        pg = wave_page_map.get(wi, "")
        rows_html.append(
            f'<tr><td><strong>{esc(wlabel)}</strong></td><td style="text-align:center">{s_id} – {e_id}</td>'
            f'<td style="text-align:center">{w_subs}</td><td style="text-align:center">{w_proofs}</td>'
            f'<td style="text-align:center">{w_cits}</td>'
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
      <div class="cover-tagline">الطبعة المحرّرة وفق المنهجية السداسية التفصيلية — المسار الأول</div>
      <div class="cover-card">
        <p><strong>المتن المشروح:</strong> متن «مختصر التحرير» للعلامة تقي الدين ابن النجار الفتوحي الحنبلي (ت 972 هـ) — مراجَعاً على النسخة المحقّقة (ت د. عبدالرحمن بن حمود المطيري) ومطابقاً حرفياً وبالتشكيل التام بنسبة 100% من البسملة حتى خاتمة الكتاب.</p>
        <p><strong>نطاق المصادر الحصري المعتمد:</strong> استُخلصت المادة العلمية وصيغت حصراً من كتابَي <strong>«التحبير شرح التحرير في أصول الفقه» للمرداوي (8 مجلدات)</strong> و<strong>«إتحاف ذوي البصائر بشرح روضة الناظر» لعبد الكريم النملة (8 مجلدات)</strong>، إضافةً إلى المصادر الحنبلية المعتمدة في الموسوعة (<em>شرح الكوكب المنير، الذخر الحرير، أصول الفقه لابن مفلح، شرح مختصر الروضة للطوفي، العدة، التمهيد، الواضح، المسودة</em>).</p>
        <p><strong>الإحصاء الكلي:</strong> 150 مسألة أصولية مقسَّمة إلى <strong>{total_subs} مسألة جزئية محرّرة</strong>، تضم <strong>{total_aqwal:,} قولاً</strong> و<strong>{total_proofs:,} دليلاً</strong> ببيان وجه الدلالة والمناقشة، وموثَّقة بـ <strong>{total_citations:,} عزواً مرجعياً</strong> بالجزء والصفحة، في <strong>{total_pages:,} صفحة</strong>.</p>
        <p><strong>المنهجية السداسية التفصيلية في كل جزئية:</strong> (1) فك العبارة وصورة المسألة والأمثلة • (2) أقوال العلماء ومعتمد المذهب • (3) أدلة العلماء (ببيان وجه الدلالة) ومناقشة الأقوال • (4) سبب الخلاف • (5) ثمرة الخلاف • (6) القيود والشروط والضوابط والاستثناءات.</p>
        <p><strong>ضابط العرض والتوثيق:</strong> شُيد النص بأسلوب موحّد متماسك خالٍ من التكرار ومن إرفاق النصوص الخام المقتبسة؛ مع حفظ العزو المرجعي الدقيق في ذيل كل جزئية، وتخصيص خانة «الشروح التوسعية الثمانية» المستقلة على الموقع لمن أراد النصوص الأصلية الكاملة.</p>
      </div>
    </div>
    <div class="cover-author">
      <div class="author-pill">إعداد: عبدالله أحمد الحريتي</div>
      <div class="cover-foot">نسخة PDF مفهرَسة إلكترونياً (Bookmarks) للأقسام الـ 7 والمسائل الأم الـ 150 والجزئيات الـ {total_subs}</div>
    </div>
  </div>

  <h1 class="sec-title">ملخص أقسام الموسوعة وإحصاء الشرح الموحّد</h1>
  <table class="summary-tbl">
    <thead>
      <tr>
        <th>القسم</th>
        <th style="text-align:center">المسائل الأم</th>
        <th style="text-align:center">الجزئيات</th>
        <th style="text-align:center">الأدلة</th>
        <th style="text-align:center">العزو</th>
        <th style="text-align:center">الصفحة</th>
      </tr>
    </thead>
    <tbody>
      {"".join(rows_html)}
      <tr class="total-row">
        <td>الإجمالي العام لكامل «مختصر التحرير»</td>
        <td style="text-align:center">150 مسألة</td>
        <td style="text-align:center">{total_subs} جزئية</td>
        <td style="text-align:center">{total_proofs:,}</td>
        <td style="text-align:center">{total_citations:,}</td>
        <td style="text-align:center">{total_pages:,} ص</td>
      </tr>
    </tbody>
  </table>

  <h1 class="sec-title" style="margin-top:6mm;">الفهرس العام للمسائل الأم الـ 150 ومقابلاتها الجزئية</h1>
  {"".join(toc_html)}
</body></html>"""


def scan_anchors(pdf_path: str, s_id: int, e_id: int, subs_by_parent: dict):
    doc = fitz.open(pdf_path)
    anchors = {"WAVE": 0}
    n_pages = len(doc)
    page_texts = [doc[pno].get_text("text") for pno in range(n_pages)]
    doc.close()

    cur_p = 0
    for iid in range(s_id, e_id + 1):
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


def render_wave_job(args):
    wi, wave_id, wlabel, s_id, e_id, issues_by_id, subs_by_parent = args
    hpath = os.path.join(SCRATCH_DIR, f"{wave_id}.html")
    ppath = os.path.join(SCRATCH_DIR, f"{wave_id}.pdf")
    html_str = build_wave_html(wi, wave_id, wlabel, s_id, e_id, issues_by_id, subs_by_parent)
    with open(hpath, "w", encoding="utf-8") as f:
        f.write(html_str)
    render_html_to_pdf(hpath, ppath)
    n_pages, anchors = scan_anchors(ppath, s_id, e_id, subs_by_parent)
    print(f"[PDF Wave {wi}/7] {wave_id}: {n_pages} pages (first={anchors[f'ISSUE_{s_id}']+1}, last={anchors[f'ISSUE_{e_id}']+1})", flush=True)
    return (wi, wave_id, wlabel, s_id, e_id, ppath, n_pages, anchors)


def build_pdf():
    issues_by_id, subs_by_parent = load_stage2_data()
    all_subs = [s for i in range(1, 151) for s in subs_by_parent[i]]
    total_subs = len(all_subs)
    total_aqwal = sum(len(s["elements"]["aqwal_al_ulama"]["aqwal"]) for s in all_subs)
    total_proofs = sum(
        len(g["proofs"]) for s in all_subs for g in s["elements"]["adillah_wa_munaqashah"]
    )
    total_citations = sum(len(s.get("documentation", {}).get("citations", [])) for s in all_subs)

    # Step 1: Render each of the 7 waves in parallel via Headless Chrome
    jobs = [
        (wi, wave_id, wlabel, s_id, e_id, issues_by_id, subs_by_parent)
        for wi, (wave_id, wlabel, s_id, e_id) in enumerate(WAVES, 1)
    ]
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for res in ex.map(render_wave_job, jobs):
            results.append(res)
    results.sort(key=lambda x: x[0])

    wave_pdfs = [r[5] for r in results]
    wave_meta = [(r[0], r[1], r[2], r[3], r[4], r[6], r[7]) for r in results]

    # Step 2: Dry-run frontmatter to measure exact frontmatter page count
    dummy_issue_map = {i: 999 for i in range(1, 151)}
    dummy_wave_map = {wi: 999 for wi in range(1, 8)}
    fm_html_path = os.path.join(SCRATCH_DIR, "frontmatter.html")
    fm_pdf_path = os.path.join(SCRATCH_DIR, "frontmatter.pdf")
    with open(fm_html_path, "w", encoding="utf-8") as f:
        f.write(
            build_frontmatter_html(
                issues_by_id, subs_by_parent, total_subs, total_aqwal, total_proofs, total_citations,
                dummy_issue_map, dummy_wave_map, 9999,
            )
        )
    render_html_to_pdf(fm_html_path, fm_pdf_path)
    fm_pages = len(fitz.open(fm_pdf_path))
    print(f"[PDF Frontmatter] {fm_pages} pages (Cover + Summary + TOC)", flush=True)

    # Step 3: Compute exact 1-based global page numbers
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

    # Re-render frontmatter with EXACT page numbers
    with open(fm_html_path, "w", encoding="utf-8") as f:
        f.write(
            build_frontmatter_html(
                issues_by_id, subs_by_parent, total_subs, total_aqwal, total_proofs, total_citations,
                issue_page_map, wave_page_map, total_pages,
            )
        )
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
            f.write(
                build_frontmatter_html(
                    issues_by_id, subs_by_parent, total_subs, total_aqwal, total_proofs, total_citations,
                    issue_page_map, wave_page_map, total_pages,
                )
            )
        render_html_to_pdf(fm_html_path, fm_pdf_path)

    # Step 4: Merge frontmatter + 7 waves into one master PDF, stamp continuous page numbers
    master = fitz.open()
    fm_doc = fitz.open(fm_pdf_path)
    master.insert_pdf(fm_doc)
    fm_doc.close()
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
        [1, "الفهرس العام وإحصاء الشرح الموحّد", 2],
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
        "title": f"موسوعة الأصول الحنبلية — الشرح الموحّد لمتن مختصر التحرير (المنهجية السداسية • {total_subs} جزئية)",
        "author": "عبدالله أحمد الحريتي",
        "subject": f"أصول الفقه الحنبلي — الشرح الموحّد لمتن مختصر التحرير وفق المنهجية السداسية التفصيلية من التحبير وإتحاف ذوي البصائر والمصادر الحنبلية المعتمدة ({total_subs} مسألة جزئية • {total_proofs:,} دليلاً • {total_citations:,} عزواً)",
        "keywords": "أصول الفقه, الحنابلة, مختصر التحرير, التحبير, إتحاف ذوي البصائر, شرح الكوكب المنير, الذخر الحرير, ابن مفلح, المنهجية السداسية",
        "creator": "موسوعة الأصول الحنبلية",
    })
    master.save(OUT_PDF, garbage=4, deflate=True)
    master.close()

    sz_mb = os.path.getsize(OUT_PDF) / (1024 * 1024)
    print(f"SAVED PDF: {OUT_PDF} ({sz_mb:.2f} MB) | {total_pages} pages | {len(toc)} bookmarks", flush=True)


if __name__ == "__main__":
    build_pdf()
