#!/usr/bin/env python3
"""
Generate publication-grade Arabic RTL PDF edition of
موسوعة الأصول الحنبلية — الشرح الموحّد لمتن «مختصر التحرير» (المسار الأول)
covering all 150 parent issues divided into 576 verified sub-issues
synthesized strictly from Track 1 accredited sources under the Six-Element Methodology.

Architecture & Typography:
- Loads all 150 verified, paragraphized Stage 2 merged JSON files (`data/unified/stage2_merged/issue_001..150.json`).
- Decomposes every explanation field via `unified_sharh_blocks.parse_sharh_blocks` (100% verbatim-verified)
  into independent paragraphs, separated enumeration items, standalone extracted headings, and separated/highlighted
  citations (Quranic verses `﴿...﴾`, Prophetic Hadiths `«...»`, Usuli Qawa'id & Quotes, Matn lemmas, and bold lead keys).
- Uses spacious reading typography (`Noto Naskh Arabic` & `Amiri`, `line-height: 1.95`, generous paragraph margins,
  natural RTL right alignment preventing stretched gaps, and `direction: rtl; unicode-bidi: isolate`).
- Renders all 7 waves via Headless Chrome in parallel, measures exact starting pages of all 7 sections, 150 parent issues,
  and 576 sub-issues, builds Frontmatter (Cover + Methodology + Exact Table of Contents), stamps continuous page numbers,
  and embeds full 3-level clickable PDF Bookmarks (735 bookmarks).
"""

import concurrent.futures
import html
import json
import os
import re
import subprocess
import sys
import time

try:
    import pymupdf as fitz
except ImportError:
    import fitz

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from unified_sharh_blocks import parse_sharh_blocks

REPO_DIR = "/home/antigravity/3bdallh1990-jpg/Encyclopedia"
STAGE2_DIR = os.path.join(REPO_DIR, "data", "unified", "stage2_merged")
CANONICAL_ORDER_PATH = os.path.join(REPO_DIR, "data", "unified", "canonical_order.json")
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
  margin: 18mm 16.5mm 18.5mm 16.5mm;
}
* { box-sizing: border-box; }
html, body {
  direction: rtl;
  unicode-bidi: isolate;
  font-family: 'Noto Naskh Arabic', 'Amiri', serif;
  color: #1e293b;
  font-size: 10.6pt;
  line-height: 1.94;
  text-align: right;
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
  padding: 15mm 13mm;
  background: linear-gradient(180deg, #f0fdf4 0%, #ffffff 30%, #ffffff 78%, #fefce8 100%);
  page-break-after: always;
}
.bismillah {
  font-family: 'Amiri', serif;
  text-align: center;
  font-size: 15.5pt;
  font-weight: 700;
  color: #0f5132;
  margin-bottom: 7mm;
}
.cover-title {
  font-family: 'Amiri', serif;
  text-align: center;
  font-size: 30pt;
  font-weight: 700;
  color: #0f5132;
  margin: 0 0 3.5mm 0;
  line-height: 1.32;
}
.cover-subtitle {
  font-family: 'Amiri', serif;
  text-align: center;
  font-size: 19pt;
  font-weight: 700;
  color: #111827;
  margin: 0 0 4.5mm 0;
}
.cover-tagline {
  text-align: center;
  font-size: 12pt;
  font-weight: 700;
  color: #92400e;
  margin: 0 0 7mm 0;
}
.cover-card {
  background: #ffffff;
  border: 1pt solid #a7f3d0;
  border-right: 4pt solid #0f5132;
  border-radius: 8pt;
  padding: 5mm 6mm;
  font-size: 10.1pt;
  line-height: 1.82;
}
.cover-card p { margin: 0 0 2.6mm 0; }
.cover-card p:last-child { margin-bottom: 0; }
.cover-author {
  text-align: center;
  margin-top: 7mm;
}
.author-pill {
  display: inline-block;
  background: #0f5132;
  color: #ffffff;
  padding: 2.6mm 10mm;
  border-radius: 20pt;
  font-size: 13.5pt;
  font-weight: 700;
}
.cover-foot {
  text-align: center;
  font-size: 9.2pt;
  color: #4b5563;
  margin-top: 3.5mm;
}
/* Frontmatter Tables & TOC */
h1.sec-title {
  font-family: 'Amiri', serif;
  font-size: 16pt;
  color: #0f5132;
  border-bottom: 2pt solid #0f5132;
  padding-bottom: 2mm;
  margin: 0 0 4.5mm 0;
}
table.summary-tbl {
  width: 100%;
  border-collapse: collapse;
  font-size: 9.6pt;
  line-height: 1.55;
  margin-bottom: 6mm;
}
table.summary-tbl th {
  background: #0f5132;
  color: #ffffff;
  padding: 2.2mm 2.6mm;
  border: 0.6pt solid #0f5132;
  text-align: right;
}
table.summary-tbl td {
  padding: 1.8mm 2.6mm;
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
  font-size: 10.8pt;
  font-weight: 700;
  color: #0f5132;
  background: #ecfdf5;
  border-right: 3pt solid #0f5132;
  padding: 1.3mm 3mm;
  margin: 3.8mm 0 1.8mm 0;
  break-after: avoid;
}
.toc-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 3mm;
  font-size: 9.4pt;
  line-height: 1.52;
  border-bottom: 0.4pt dotted #cbd5e1;
  padding: 0.65mm 0;
}
.toc-title { flex: 1; }
.toc-meta { color: #6b7280; font-size: 8.6pt; white-space: nowrap; }
.toc-pg { font-weight: 700; color: #0f5132; min-width: 10mm; text-align: left; }

/* Wave Divider */
.wave-divider {
  background: linear-gradient(135deg, #0f5132 0%, #14532d 100%);
  color: #ffffff;
  border-radius: 8pt;
  padding: 8.5mm 8mm;
  margin-bottom: 6mm;
  text-align: center;
}
.wave-divider h1 {
  font-family: 'Amiri', serif;
  margin: 0 0 2mm 0;
  font-size: 18.5pt;
  color: #ffffff;
}
.wave-divider p {
  margin: 0;
  font-size: 10.5pt;
  color: #d1fae5;
}

/* Parent Issue Header */
.parent-header {
  page-break-before: always;
  background: #eff6ff;
  border: 0.8pt solid #bfdbfe;
  border-right: 4pt solid #1e40af;
  border-radius: 6pt;
  padding: 3.4mm 4.8mm;
  margin: 0 0 4.5mm 0;
  break-after: avoid;
}
.parent-header.first-in-wave { page-break-before: auto; }
.parent-meta {
  font-size: 8.8pt;
  color: #1e40af;
  font-weight: 700;
  line-height: 1.5;
  margin-bottom: 1mm;
}
.parent-header h2 {
  font-family: 'Amiri', serif;
  margin: 0;
  font-size: 13.6pt;
  color: #0f172a;
  line-height: 1.55;
}

/* Sub-Issue Block */
.sub-block {
  margin: 0 0 7.5mm 0;
  padding-bottom: 4.5mm;
  border-bottom: 1pt solid #e2e8f0;
}
.sub-block:last-child { border-bottom: none; }
.sub-title-bar {
  background: #f1f5f9;
  border: 0.6pt solid #cbd5e1;
  border-right: 3.8pt solid #0f5132;
  border-radius: 5pt;
  padding: 2.5mm 4mm;
  margin: 0 0 3.2mm 0;
  break-after: avoid;
}
.sub-badge {
  display: inline-block;
  background: #0f5132;
  color: #ffffff;
  font-size: 8.5pt;
  font-weight: 700;
  line-height: 1.4;
  padding: 0.4mm 2.4mm;
  border-radius: 10pt;
  margin-left: 2mm;
}
.sub-title-bar h3 {
  font-family: 'Amiri', serif;
  display: inline;
  font-size: 12.2pt;
  color: #0f5132;
  margin: 0;
}

/* Matn Box */
.matn-box {
  background: #ecfdf5;
  border: 0.8pt solid #a7f3d0;
  border-right: 3.8pt solid #0f5132;
  border-radius: 6pt;
  padding: 3.4mm 4.6mm;
  margin: 0 0 3.5mm 0;
  break-inside: avoid;
}
.matn-label {
  font-size: 8.6pt;
  font-weight: 700;
  color: #0f5132;
  line-height: 1.45;
  margin-bottom: 1.4mm;
}
.matn-text {
  font-family: 'Amiri', serif;
  font-size: 12.4pt;
  font-weight: 700;
  color: #0f172a;
  line-height: 1.98;
  margin: 0;
}

/* Pillars & Standalone Sub-Headings */
.pillar-h {
  font-family: 'Amiri', serif;
  font-size: 12pt;
  font-weight: 700;
  color: #0f5132;
  border-bottom: 1pt solid #cbd5e1;
  padding-bottom: 1.1mm;
  margin: 4.2mm 0 2.5mm 0;
  break-after: avoid;
}
.pillar-h.blue { color: #1e40af; border-bottom-color: #bfdbfe; }
.pillar-h.teal { color: #0f766e; border-bottom-color: #99f6e4; }
.pillar-h.amber { color: #92400e; border-bottom-color: #fde68a; }
.pillar-h.purple { color: #5b21b6; border-bottom-color: #ddd6fe; }

.reading-surface {
  background: #fcfbf8;
  border: 0.6pt solid #e2e8f0;
  border-radius: 6pt;
  padding: 3.2mm 4.4mm;
  margin: 0 0 2.8mm 0;
}
.reading-surface.muatamad-surface {
  background: #f0fdf4;
  border-color: #86efac;
  border-right: 3.4pt solid #15803d;
}
.reading-surface.sabab-surface {
  background: #f0fdfa;
  border-color: #99f6e4;
  border-right: 3.4pt solid #0f766e;
}
.reading-surface.athar-surface {
  background: #fffbeb;
  border-color: #fde68a;
  border-right: 3.4pt solid #b45309;
}

.sec-sub-h {
  font-size: 10.1pt;
  font-weight: 700;
  line-height: 1.55;
  color: #0f5132;
  background: #ecfdf5;
  border-right: 2.8pt solid #0f5132;
  padding: 1.1mm 2.8mm;
  border-radius: 3.5pt;
  margin: 0 0 2.2mm 0;
  break-after: avoid;
}
.sec-sub-h.blue {
  color: #1e40af;
  background: #eff6ff;
  border-right-color: #1e40af;
}
.sec-sub-h.amber {
  color: #92400e;
  background: #fef3c7;
  border-right-color: #d97706;
}
.sec-sub-h.green {
  color: #166534;
  background: #dcfce7;
  border-right-color: #15803d;
}
.sec-sub-h.muted {
  color: #334155;
  background: #f1f5f9;
  border-right-color: #64748b;
  font-size: 9.6pt;
}

.sec-divider {
  margin-top: 3mm;
  padding-top: 2.8mm;
  border-top: 0.6pt solid #e2e8f0;
}

/* Paragraphized Flow Blocks */
.sharh-flow,
.sharh-para,
.embedded-h,
.enum-item,
.enum-body,
.citation-block {
  direction: rtl;
  unicode-bidi: isolate;
  text-align: right;
  overflow-wrap: break-word;
}
.sharh-flow > *:last-child {
  margin-bottom: 0 !important;
}
.sharh-para {
  margin: 0 0 2.35mm 0;
  line-height: 1.95;
}
.embedded-h {
  font-family: 'Noto Naskh Arabic', 'Amiri', serif;
  font-size: 10.4pt;
  font-weight: 700;
  line-height: 1.75;
  color: #0f5132;
  background: #f0fdfa;
  border: 0.5pt solid #ccfbf1;
  border-right: 2.8pt solid #0f766e;
  padding: 1.3mm 2.8mm;
  border-radius: 3.5pt;
  margin: 1mm 0 2.2mm 0;
  break-after: avoid;
}
.enum-item {
  display: flex;
  align-items: flex-start;
  gap: 2.2mm;
  margin: 0 0 1.95mm 0;
  padding: 1.6mm 2.8mm 1.6mm 2.4mm;
  background: #f8fafc;
  border: 0.5pt solid #e2e8f0;
  border-right: 2.4pt solid #0f766e;
  border-radius: 4pt;
  break-inside: avoid;
}
.enum-badge {
  display: inline-block;
  flex-shrink: 0;
  font-size: 9.2pt;
  font-weight: 700;
  line-height: 1.5;
  color: #0f5132;
  background: #ecfdf5;
  border: 0.5pt solid #a7f3d0;
  padding: 0.3mm 1.9mm;
  border-radius: 3pt;
  margin-top: 0.45mm;
  max-width: 48mm;
}
.enum-body {
  flex: 1;
  min-width: 0;
  line-height: 1.94;
}
.citation-block {
  margin: 0.8mm 0 2.4mm 0;
  padding: 2mm 3.2mm;
  border-radius: 4.5pt;
  border: 0.5pt solid #e2e8f0;
  border-right: 3pt solid #0f5132;
  background: #f8fafc;
  line-height: 1.98;
  break-inside: avoid;
}
.citation-block.cite-ayah {
  background: #f0fdf4;
  border-color: #bbf7d0;
  border-right-color: #047857;
}
.citation-block.cite-hadith {
  background: #fffbeb;
  border-color: #fde68a;
  border-right-color: #b45309;
}
.citation-block.cite-quote {
  background: #eff6ff;
  border-color: #bfdbfe;
  border-right-color: #1e40af;
}

/* Inline Highlighted Spans */
.lead-key {
  font-weight: 700;
  color: #1e40af;
  background: #eff6ff;
  border-right: 2pt solid #1e40af;
  padding: 0.1mm 1.4mm;
  border-radius: 2.5pt;
}
.lead-key-pivot {
  font-weight: 700;
  color: #92400e;
  background: #fef3c7;
  border-right: 2pt solid #d97706;
  padding: 0.1mm 1.4mm;
  border-radius: 2.5pt;
}
.inline-key {
  font-weight: 700;
  color: #1e40af;
}
.inline-key-pivot {
  font-weight: 700;
  color: #92400e;
}
.ayah-span {
  font-family: 'Amiri', serif;
  font-weight: 700;
  font-size: 1.05em;
  color: #047857;
  background: #ecfdf5;
  padding: 0.1mm 1.2mm;
  border-radius: 2.5pt;
}
.ayah-ref {
  font-size: 0.85em;
  font-weight: 700;
  color: #0f766e;
  white-space: nowrap;
}
.hadith-span {
  font-family: 'Amiri', serif;
  font-weight: 700;
  font-size: 1.03em;
  color: #92400e;
  background: #fef3c7;
  padding: 0.1mm 1.1mm;
  border-radius: 2.5pt;
}
.quote-span {
  font-family: 'Amiri', serif;
  font-weight: 700;
  font-size: 1.02em;
  color: #1e40af;
  background: #eff6ff;
  padding: 0.1mm 1.1mm;
  border-radius: 2.5pt;
}
.matn-span {
  font-family: 'Amiri', serif;
  font-weight: 700;
  font-size: 1.03em;
  color: #0f5132;
  background: #ecfdf5;
  padding: 0.1mm 1.1mm;
  border-radius: 2.5pt;
}

.card-head {
  font-size: 10.5pt;
  font-weight: 700;
  line-height: 1.6;
  color: #0f172a;
  padding-bottom: 1.1mm;
  margin-bottom: 2mm;
  border-bottom: 0.5pt solid #e2e8f0;
  break-after: avoid;
}
.badge {
  display: inline-block;
  font-size: 8.3pt;
  font-weight: 700;
  line-height: 1.4;
  padding: 0.2mm 2mm;
  border-radius: 8pt;
  margin-left: 1.5mm;
}
.badge-green { background: #dcfce7; color: #166534; }
.badge-teal { background: #ccfbf1; color: #115e59; }
.badge-amber { background: #fef3c7; color: #92400e; }
.badge-purple { background: #f3e8ff; color: #6b21a8; }

.opinion-group-h {
  font-size: 10.5pt;
  font-weight: 700;
  line-height: 1.6;
  color: #1e40af;
  background: #eff6ff;
  border: 0.6pt solid #bfdbfe;
  border-right: 3.4pt solid #1e40af;
  padding: 1.6mm 3.2mm;
  border-radius: 4.5pt;
  margin: 2.8mm 0 2.2mm 0;
  break-after: avoid;
}
.sub-item-card {
  background: #ffffff;
  border: 0.5pt solid #e2e8f0;
  border-radius: 4.5pt;
  padding: 2.4mm 3.4mm;
  margin-top: 2.2mm;
}
.quyud-list {
  margin: 0 0 2.5mm 0;
  padding: 0;
  list-style: none;
}
.quyud-list li {
  background: #faf5ff;
  border: 0.6pt solid #e9d5ff;
  border-right: 2.8pt solid #7c3aed;
  border-radius: 5pt;
  padding: 2.4mm 3.6mm;
  margin-bottom: 2mm;
}
.refs-box {
  background: #f8fafc;
  border: 0.5pt solid #cbd5e1;
  border-radius: 4.5pt;
  padding: 2mm 3.2mm;
  font-size: 9.1pt;
  line-height: 1.65;
  color: #475569;
  margin-top: 2.5mm;
  break-inside: avoid;
}
"""


def esc(s):
    return html.escape(str(s or ""))


def render_inline_runs_html(parsed_runs) -> str:
    parts = []
    for kind, txt in parsed_runs:
        if not txt:
            continue
        safe = esc(txt)
        if kind == "lead_pivot":
            parts.append(f'<span class="lead-key-pivot">{safe}</span>')
        elif kind == "lead_expo":
            parts.append(f'<span class="lead-key">{safe}</span>')
        elif kind == "inline_pivot":
            parts.append(f'<span class="inline-key-pivot">{safe}</span>')
        elif kind == "inline_expo":
            parts.append(f'<span class="inline-key">{safe}</span>')
        elif kind == "ayah":
            parts.append(f'<span class="ayah-span">{safe}</span>')
        elif kind == "ayah_ref":
            parts.append(f'<span class="ayah-ref">{safe}</span>')
        elif kind == "hadith":
            parts.append(f'<span class="hadith-span">{safe}</span>')
        elif kind == "quote":
            parts.append(f'<span class="quote-span">{safe}</span>')
        elif kind == "matn":
            parts.append(f'<span class="matn-span">{safe}</span>')
        else:
            parts.append(safe)
    return "".join(parts)


def render_sharh_flow_html(raw_text: str, field_kind: str = "general") -> str:
    blocks = parse_sharh_blocks(raw_text, field_kind=field_kind)
    if not blocks:
        return ""
    out = []
    for blk in blocks:
        bkind = blk["kind"]
        if bkind == "enum":
            out.append(
                f'<div class="enum-item">'
                f'<span class="enum-badge">{esc(blk["badge"])}</span>'
                f'{esc(blk["sep"])}'
                f'<div class="enum-body">{render_inline_runs_html(blk["runs"])}</div>'
                f'</div>'
            )
        elif bkind == "heading":
            out.append(f'<div class="embedded-h">{render_inline_runs_html(blk["runs"])}</div>')
        elif bkind == "citation":
            ct = blk["cite_type"]
            out.append(f'<div class="citation-block cite-{ct}">{render_inline_runs_html(blk["runs"])}</div>')
        else:
            out.append(f'<p class="sharh-para">{render_inline_runs_html(blk["runs"])}</p>')
    return f'<div class="sharh-flow">' + "\n".join(out) + "</div>"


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
    """Load Stage 2 merged JSONs in canonical reading order, hiding mergedInto sub-issues and empty parents."""
    issues_by_id = {}
    subs_by_parent = {}
    sub_overrides = {}

    canonical_cfg = None
    if os.path.exists(CANONICAL_ORDER_PATH):
        with open(CANONICAL_ORDER_PATH, "r", encoding="utf-8") as f:
            canonical_cfg = json.load(f)
        sub_overrides = canonical_cfg.get("subIssueOverrides", {}) or {}

    for fname in sorted(os.listdir(STAGE2_DIR)):
        if not (fname.startswith("issue_") and fname.endswith(".json")):
            continue
        path = os.path.join(STAGE2_DIR, fname)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        iid = int(data["parentIssue"]["id"])
        active_subs = [s for s in data.get("subIssues", []) if not s.get("mergedInto")]
        custom = sub_overrides.get(str(iid))
        if isinstance(custom, list) and custom:
            by_sid = {str(s["id"]): s for s in active_subs}
            ordered = [by_sid.pop(str(sid)) for sid in custom if str(sid) in by_sid]
            ordered.extend(by_sid.values())
            active_subs = ordered
        if not active_subs:
            continue
        issues_by_id[iid] = data["parentIssue"]
        subs_by_parent[iid] = active_subs

    ordered_waves = []
    if canonical_cfg and canonical_cfg.get("waves") and canonical_cfg.get("sections"):
        sec_by_id = {s["id"]: s for s in canonical_cfg["sections"]}
        used = set()
        for w in canonical_cfg["waves"]:
            pids = []
            for sec_id in w.get("sections", []):
                sec = sec_by_id.get(sec_id, {})
                for pid in sec.get("parentIds", []):
                    pid_int = int(pid)
                    if pid_int in issues_by_id and pid_int not in used:
                        pids.append(pid_int)
                        used.add(pid_int)
            if pids:
                ordered_waves.append((w["id"], w["label"], pids))
        leftover = [iid for iid in sorted(issues_by_id.keys()) if iid not in used]
        if leftover:
            ordered_waves.append(("wave_extra", "مسائل إضافية", leftover))
    else:
        for wid, wlabel, s_id, e_id in WAVES:
            pids = [iid for iid in range(s_id, e_id + 1) if iid in issues_by_id]
            if pids:
                ordered_waves.append((wid, wlabel, pids))

    ordered_parent_ids = [pid for _, _, pids in ordered_waves for pid in pids]
    display_num_by_parent = {pid: idx for idx, pid in enumerate(ordered_parent_ids, 1)}
    return issues_by_id, subs_by_parent, ordered_waves, ordered_parent_ids, display_num_by_parent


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
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if res.returncode != 0 or not os.path.exists(pdf_path):
        raise RuntimeError(f"Chrome PDF failed for {html_path}: {res.stderr}")


def build_wave_html(
    wave_idx,
    wave_id,
    wlabel,
    w_pids,
    issues_by_id,
    subs_by_parent,
    display_num_by_parent,
    total_parents,
) -> str:
    w_sub_cnt = sum(len(subs_by_parent[pid]) for pid in w_pids)
    d_first = display_num_by_parent[w_pids[0]]
    d_last = display_num_by_parent[w_pids[-1]]
    parts = [
        f'<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>{COMMON_CSS}</style></head><body>',
        f'<div class="wave-divider"><h1>{esc(wlabel)}</h1><p>المسائل الأم ({d_first} إلى {d_last}) — مقسَّمة إلى ({w_sub_cnt}) مسألة جزئية محرّرة وفق المنهجية السداسية التفصيلية</p></div>',
    ]

    for pos_in_wave, iid in enumerate(w_pids):
        parent = issues_by_id[iid]
        subs = subs_by_parent[iid]
        dnum = display_num_by_parent[iid]
        first_cls = " first-in-wave" if pos_in_wave == 0 else ""
        parts.append(
            f'<div class="parent-header{first_cls}">'
            f'<div class="parent-meta">{esc(parent.get("categoryLabel", ""))} • مسألة {dnum} من {total_parents} • مقسّمة إلى {len(subs)} مسائل جزئية (المعرّف المرجعي: {iid} • {subs[0]["id"]} – {subs[-1]["id"]})</div>'
            f'<h2>{esc(parent["title"])}</h2>'
            f'</div>'
        )
        for s_idx, sub in enumerate(subs, 1):
            el = sub["elements"]
            e1 = el["fakk_wa_surah"]
            e2 = el["aqwal_al_ulama"]
            e3 = el["adillah_wa_munaqashah"]
            e4 = el["sabab_al_khilaf"]
            e5 = el["thamarat_al_khilaf"]
            e6 = el["quyud_wa_shurut"]
            sub_disp = f"{dnum}.{s_idx}"

            parts.append('<div class="sub-block">')
            parts.append(
                f'<div class="sub-title-bar">'
                f'<span class="sub-badge">جزئية {esc(sub_disp)}</span>'
                f'<h3>{esc(sub["title"])}</h3>'
                f'</div>'
            )

            # Matn Box (isolated cleanly from commentary paragraphs)
            parts.append(
                f'<div class="matn-box">'
                f'<div class="matn-label">قطعة متن «مختصر التحرير» — المسألة الجزئية ({esc(sub_disp)} • مرجع {esc(sub["id"])}) • مشكولة ومطابقة حرفياً</div>'
                f'<p class="matn-text">{esc(e1["matn"])}</p>'
                f'</div>'
            )

            # 1. فك العبارة وصورة المسألة والأمثلة
            parts.append('<div class="pillar-h">1. فك العبارة وصورة المسألة والأمثلة</div>')
            parts.append(
                f'<div class="reading-surface">'
                f'<div class="sec-sub-h">فك العبارة وشرح ألفاظ المتن</div>'
                f'{render_sharh_flow_html(e1["fakk_al_ibarah"], "fakk")}'
                f'<div class="sec-divider">'
                f'<div class="sec-sub-h blue">تصوير المسألة وتحرير محل النزاع</div>'
                f'{render_sharh_flow_html(e1["tahrir_mahall_al_niza"], "tahrir")}'
                f'</div>'
                f'</div>'
            )
            amthilah = e1.get("amthilah", [])
            if amthilah:
                parts.append(f'<div class="sec-sub-h">الأمثلة التوضيحية والتطبيقية ({len(amthilah)})</div>')
                for am in amthilah:
                    parts.append(
                        f'<div class="reading-surface">'
                        f'<div class="card-head" style="color:#0f5132;">◆ {esc(am["title"])}</div>'
                        f'{render_sharh_flow_html(am["detail"], "mithal")}'
                        f'</div>'
                    )

            # 2. أقوال العلماء ومعتمد المذهب
            parts.append('<div class="pillar-h">2. أقوال العلماء ومعتمد المذهب</div>')
            parts.append(
                f'<div class="reading-surface muatamad-surface">'
                f'<div class="sec-sub-h green">★ القول المعتمد في المذهب الحنبلي</div>'
                f'{render_sharh_flow_html(e2["muatamad"], "muatamad")}'
                f'</div>'
            )
            for aq in e2.get("aqwal", []):
                is_m = bool(aq.get("is_muatamad"))
                m_cls = " muatamad-surface" if is_m else ""
                m_badge = '<span class="badge badge-green">★ المعتمد</span>' if is_m else ""
                parts.append(
                    f'<div class="reading-surface{m_cls}">'
                    f'<div class="card-head">{m_badge}{esc(aq["label"])} — {esc(aq["title"])}</div>'
                    f'<div class="sec-sub-h muted">القائلون به وأصحابه</div>'
                    f'{render_sharh_flow_html(aq["holders"], "holders")}'
                    f'<div class="sec-divider">'
                    f'<div class="sec-sub-h">تقرير القول وتحريره</div>'
                    f'{render_sharh_flow_html(aq["position"], "position")}'
                    f'</div>'
                    f'</div>'
                )

            # 3. أدلة العلماء ومناقشة الأقوال
            parts.append('<div class="pillar-h blue">3. أدلة العلماء ومناقشة الأقوال</div>')
            _proof_ord_rx = re.compile(
                r"^\s*(?:(?:ال(?:دّ?ليل|وجه|حُ?جّ?ة|بُ?رهان|مسلك))\s+"
                r"(?:الأوّ?ل|الأولى|الثاني|الثانية|الثالث|الثالثة|الرابع|الرابعة|الخامس|الخامسة|السادس|السادسة|السابع|السابعة|الثامن|الثامنة|التاسع|التاسعة|العاشر|العاشرة)"
                r"\s*(?:[:：\-–]\s*)?|(?:أوّ?لًا|أوّ?لاً|أوّ?لا|ثانيًا|ثانياً|ثانيا|ثالثًا|ثالثاً|ثالثا|رابعًا|رابعاً|رابعا|خامسًا|خامساً|خامسا)\s*[:：\-–]\s*|\(?[0-9٠-٩]{1,2}\)?\s*[-–\.\)]\s*)"
            )
            for grp in e3:
                parts.append(f'<div class="opinion-group-h">◆ {esc(grp["opinion_label"])}</div>')
                proofs_list = grp.get("proofs", [])
                for p_idx, pr in enumerate(proofs_list, 1):
                    raw_pt = str(pr.get("proof_title", "")).strip()
                    if len(proofs_list) <= 1:
                        p_heading = _proof_ord_rx.sub("", raw_pt, count=1).strip() or raw_pt
                    elif _proof_ord_rx.match(raw_pt):
                        p_heading = raw_pt
                    else:
                        p_heading = f"{p_idx}- {raw_pt}"
                    parts.append(
                        f'<div class="reading-surface">'
                        f'<div class="card-head" style="color:#1e40af;">{esc(p_heading)}</div>'
                        f'{render_sharh_flow_html(pr["proof_statement"], "proof")}'
                        f'<div class="sec-divider">'
                        f'<div class="sec-sub-h">وجه الدلالة</div>'
                        f'{render_sharh_flow_html(pr["wajh_al_dalalah"], "wajh")}'
                        f'</div>'
                        f'<div class="sec-divider">'
                        f'<div class="sec-sub-h amber">المناقشة والاعتراضات والردود</div>'
                        f'{render_sharh_flow_html(pr["objections_and_replies"], "obj")}'
                        f'</div>'
                        f'</div>'
                    )

            # 4. سبب الخلاف
            parts.append('<div class="pillar-h teal">4. سبب الخلاف</div>')
            sabab_items = []
            for r in e4.get("reasons", []):
                cat_b = f'<span class="badge badge-teal">{esc(r["category"])}</span>' if r.get("category") else ""
                sabab_items.append(
                    f'<div class="sub-item-card">'
                    f'<div class="card-head">{cat_b}{esc(r["title"])}</div>'
                    f'{render_sharh_flow_html(r["detail"], "sabab_det")}'
                    f'</div>'
                )
            parts.append(
                f'<div class="reading-surface sabab-surface">'
                f'{render_sharh_flow_html(e4.get("summary", ""), "sabab_sum")}'
                f'{"".join(sabab_items)}'
                f'</div>'
            )

            # 5. ثمرة الخلاف
            parts.append('<div class="pillar-h amber">5. ثمرة الخلاف</div>')
            fruit_items = []
            for fr in e5.get("fruits", []):
                dom_b = f'<span class="badge badge-amber">{esc(fr["domain"])}</span>' if fr.get("domain") else ""
                fruit_items.append(
                    f'<div class="sub-item-card">'
                    f'<div class="card-head">{dom_b}{esc(fr["title"])}</div>'
                    f'{render_sharh_flow_html(fr["detail"], "tham_det")}'
                    f'</div>'
                )
            parts.append(
                f'<div class="reading-surface athar-surface">'
                f'{render_sharh_flow_html(e5.get("summary", ""), "tham_sum")}'
                f'{"".join(fruit_items)}'
                f'</div>'
            )

            # 6. القيود والشروط
            parts.append('<div class="pillar-h purple">6. القيود والشروط</div>')
            parts.append('<ul class="quyud-list">')
            for qy in e6:
                t_b = f'<span class="badge badge-purple">{esc(qy["type"])}</span>' if qy.get("type") else ""
                parts.append(
                    f'<li>'
                    f'<div class="card-head">{t_b}{esc(qy["title"])}</div>'
                    f'{render_sharh_flow_html(qy["detail"], "qayd_det")}'
                    f'</li>'
                )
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
    ordered_waves,
    display_num_by_parent,
    total_parents,
    total_subs,
    total_aqwal,
    total_proofs,
    total_citations,
    issue_page_map,
    wave_page_map,
    total_pages,
) -> str:
    rows_html = []
    for wi, (_, wlabel, w_pids) in enumerate(ordered_waves, 1):
        w_subs_list = [s for pid in w_pids for s in subs_by_parent[pid]]
        w_subs = len(w_subs_list)
        w_proofs = sum(len(g["proofs"]) for s in w_subs_list for g in s["elements"]["adillah_wa_munaqashah"])
        w_cits = sum(len(s.get("documentation", {}).get("citations", [])) for s in w_subs_list)
        d_first = display_num_by_parent[w_pids[0]]
        d_last = display_num_by_parent[w_pids[-1]]
        pg = wave_page_map.get(wi, "")
        rows_html.append(
            f'<tr><td><strong>{esc(wlabel)}</strong></td><td style="text-align:center">{d_first} – {d_last}</td>'
            f'<td style="text-align:center">{w_subs}</td><td style="text-align:center">{w_proofs}</td>'
            f'<td style="text-align:center">{w_cits}</td>'
            f'<td style="text-align:center;font-weight:700;color:#0f5132">{pg}</td></tr>'
        )

    toc_html = []
    for wi, (_, wlabel, w_pids) in enumerate(ordered_waves, 1):
        wpg = wave_page_map.get(wi, "")
        toc_html.append(f'<div class="toc-wave">{esc(wlabel)} <span style="float:left;">ص {wpg}</span></div>')
        for iid in w_pids:
            p = issues_by_id[iid]
            subs = subs_by_parent[iid]
            dnum = display_num_by_parent[iid]
            ipg = issue_page_map.get(iid, "")
            toc_html.append(
                f'<div class="toc-row">'
                f'<span class="toc-title"><strong>{dnum}.</strong> {esc(p["shortTitle"])}</span>'
                f'<span class="toc-meta">({dnum}.1–{dnum}.{len(subs)} • {len(subs)} جزئيات • مرجع {iid})</span>'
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
      <div class="cover-tagline">الطبعة المحرّرة المفقّرة وفق المنهجية السداسية التفصيلية — المسار الأول</div>
      <div class="cover-card">
        <p><strong>المتن المشروح:</strong> متن «مختصر التحرير» للعلامة تقي الدين ابن النجار الفتوحي الحنبلي (ت 972 هـ) — مراجَعاً على النسخة المحقّقة (ت د. عبدالرحمن بن حمود المطيري) ومطابقاً حرفياً وبالتشكيل التام بنسبة 100% من البسملة حتى خاتمة الكتاب.</p>
        <p><strong>نطاق المصادر الحصري المعتمد:</strong> استُخلصت المادة العلمية وصيغت حصراً من كتابَي <strong>«التحبير شرح التحرير في أصول الفقه» للمرداوي (8 مجلدات)</strong> و<strong>«إتحاف ذوي البصائر بشرح روضة الناظر» لعبد الكريم النملة (8 مجلدات)</strong>، إضافةً إلى المصادر الحنبلية المعتمدة في الموسوعة (<em>شرح الكوكب المنير، الذخر الحرير، أصول الفقه لابن مفلح، شرح مختصر الروضة للطوفي، العدة، التمهيد، الواضح، المسودة</em>).</p>
        <p><strong>الإحصاء الكلي:</strong> {total_parents} مسألة أصولية مرتَّبة تسلسلياً وفق متن «مختصر التحرير» ومقسَّمة إلى <strong>{total_subs} مسألة جزئية محرّرة</strong>، تضم <strong>{total_aqwal:,} قولاً</strong> و<strong>{total_proofs:,} دليلاً</strong> ببيان وجه الدلالة والمناقشة، وموثَّقة بـ <strong>{total_citations:,} عزواً مرجعياً</strong> بالجزء والصفحة، في <strong>{total_pages:,} صفحة</strong>.</p>
        <p><strong>المنهجية السداسية التفصيلية في كل جزئية:</strong> (1) فك العبارة وصورة المسألة والأمثلة • (2) أقوال العلماء ومعتمد المذهب • (3) أدلة العلماء (ببيان وجه الدلالة) ومناقشة الأقوال • (4) سبب الخلاف • (5) ثمرة الخلاف • (6) القيود والشروط والضوابط والاستثناءات.</p>
        <p><strong>التفقير الهيكلي والتايبوغرافيا:</strong> قُسّمت المادة العلمية تفقيرياً عند كل انتقال معنوي أو علمي مع إفراد التعدادات والعناوين الفرعية وإبراز الآيات القرآنية والأحاديث والقواعد والمفاتيح اللفظية، دون مساس بحرف واحد من النص العلمي.</p>
      </div>
    </div>
    <div class="cover-author">
      <div class="author-pill">إعداد: عبدالله أحمد الحريتي</div>
      <div class="cover-foot">نسخة PDF مفهرَسة إلكترونياً (Bookmarks) للأقسام الـ {len(ordered_waves)} والمسائل الأم الـ {total_parents} والجزئيات الـ {total_subs}</div>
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
        <td style="text-align:center">{total_parents} مسألة</td>
        <td style="text-align:center">{total_subs} جزئية</td>
        <td style="text-align:center">{total_proofs:,}</td>
        <td style="text-align:center">{total_citations:,}</td>
        <td style="text-align:center">{total_pages:,} ص</td>
      </tr>
    </tbody>
  </table>

  <h1 class="sec-title" style="margin-top:6mm;">الفهرس العام للمسائل الأم الـ {total_parents} ومقابلاتها الجزئية</h1>
  {"".join(toc_html)}
</body></html>"""


def scan_anchors(pdf_path: str, w_pids: list[int], subs_by_parent: dict, display_num_by_parent: dict, total_parents: int):
    doc = fitz.open(pdf_path)
    anchors = {"WAVE": 0}
    n_pages = len(doc)
    page_texts = [doc[pno].get_text("text") for pno in range(n_pages)]
    doc.close()

    cur_p = 0
    for iid in w_pids:
        dnum = display_num_by_parent[iid]
        pat_issue = re.compile(
            rf"(?:مسألة\s+{dnum}\s+من\s+{total_parents}|{total_parents}\s+من\s+{dnum}\s+مسألة|المسألة\s*\(\s*{dnum}\s*\)|المعرّف\s+المرجعي:\s*{iid}\b)"
        )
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
        for s_idx, sub in enumerate(subs_by_parent[iid], 1):
            sid = sub["id"]
            sub_disp = f"{dnum}.{s_idx}"
            esc_sid = re.escape(sid)
            esc_disp = re.escape(sub_disp)
            pat_sub = re.compile(
                rf"(?:جزئية\s+{esc_disp}|{esc_disp}\s+جزئية|مرجع\s+{esc_sid}|جزئية\s+{esc_sid}|\(\s*{esc_sid}\s*\))"
            )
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
    wi, wave_id, wlabel, w_pids, issues_by_id, subs_by_parent, display_num_by_parent, total_parents, total_waves = args
    hpath = os.path.join(SCRATCH_DIR, f"{wave_id}.html")
    ppath = os.path.join(SCRATCH_DIR, f"{wave_id}.pdf")
    html_str = build_wave_html(
        wi, wave_id, wlabel, w_pids, issues_by_id, subs_by_parent, display_num_by_parent, total_parents
    )
    with open(hpath, "w", encoding="utf-8") as f:
        f.write(html_str)
    render_html_to_pdf(hpath, ppath)
    n_pages, anchors = scan_anchors(ppath, w_pids, subs_by_parent, display_num_by_parent, total_parents)
    print(
        f"[PDF Wave {wi}/{total_waves}] {wave_id}: {n_pages} pages "
        f"(first={anchors[f'ISSUE_{w_pids[0]}']+1}, last={anchors[f'ISSUE_{w_pids[-1]}']+1})",
        flush=True,
    )
    return (wi, wave_id, wlabel, w_pids, ppath, n_pages, anchors)


def build_pdf():
    t0 = time.time()
    issues_by_id, subs_by_parent, ordered_waves, ordered_parent_ids, display_num_by_parent = load_stage2_data()
    total_parents = len(ordered_parent_ids)
    total_waves = len(ordered_waves)
    all_subs = [s for pid in ordered_parent_ids for s in subs_by_parent[pid]]
    total_subs = len(all_subs)
    total_aqwal = sum(len(s["elements"]["aqwal_al_ulama"]["aqwal"]) for s in all_subs)
    total_proofs = sum(
        len(g["proofs"]) for s in all_subs for g in s["elements"]["adillah_wa_munaqashah"]
    )
    total_citations = sum(len(s.get("documentation", {}).get("citations", [])) for s in all_subs)

    # Step 1: Render each wave in parallel via Headless Chrome
    jobs = [
        (wi, wave_id, wlabel, w_pids, issues_by_id, subs_by_parent, display_num_by_parent, total_parents, total_waves)
        for wi, (wave_id, wlabel, w_pids) in enumerate(ordered_waves, 1)
    ]
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for res in ex.map(render_wave_job, jobs):
            results.append(res)
    results.sort(key=lambda x: x[0])

    wave_pdfs = [r[4] for r in results]
    wave_meta = [(r[0], r[1], r[2], r[3], r[5], r[6]) for r in results]

    # Step 2: Dry-run frontmatter to measure exact frontmatter page count
    dummy_issue_map = {pid: 999 for pid in ordered_parent_ids}
    dummy_wave_map = {wi: 999 for wi in range(1, total_waves + 1)}
    fm_html_path = os.path.join(SCRATCH_DIR, "frontmatter.html")
    fm_pdf_path = os.path.join(SCRATCH_DIR, "frontmatter.pdf")
    with open(fm_html_path, "w", encoding="utf-8") as f:
        f.write(
            build_frontmatter_html(
                issues_by_id, subs_by_parent, ordered_waves, display_num_by_parent,
                total_parents, total_subs, total_aqwal, total_proofs, total_citations,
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
    for wi, wave_id, wlabel, w_pids, n_pages, anchors in wave_meta:
        wave_page_map[wi] = cursor + 1
        for iid in w_pids:
            issue_page_map[iid] = cursor + anchors[f"ISSUE_{iid}"] + 1
            for sub in subs_by_parent[iid]:
                sub_page_map[sub["id"]] = cursor + anchors[f"SUB_{sub['id']}"] + 1
        cursor += n_pages
    total_pages = cursor

    # Re-render frontmatter with EXACT page numbers
    with open(fm_html_path, "w", encoding="utf-8") as f:
        f.write(
            build_frontmatter_html(
                issues_by_id, subs_by_parent, ordered_waves, display_num_by_parent,
                total_parents, total_subs, total_aqwal, total_proofs, total_citations,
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
                    issues_by_id, subs_by_parent, ordered_waves, display_num_by_parent,
                    total_parents, total_subs, total_aqwal, total_proofs, total_citations,
                    issue_page_map, wave_page_map, total_pages,
                )
            )
        render_html_to_pdf(fm_html_path, fm_pdf_path)

    # Step 4: Merge frontmatter + waves into one master PDF, stamp continuous page numbers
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
        page.draw_line(fitz.Point(48, 34), fitz.Point(rect.width - 48, 34), color=(0.82, 0.85, 0.88), width=0.5)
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
    for wi, (_, wlabel, w_pids) in enumerate(ordered_waves, 1):
        toc.append([1, wlabel, wave_page_map[wi]])
        for iid in w_pids:
            p = issues_by_id[iid]
            dnum = display_num_by_parent[iid]
            toc.append([2, f"المسألة ({dnum}): {p['shortTitle']}", issue_page_map[iid]])
            for s_idx, sub in enumerate(subs_by_parent[iid], 1):
                toc.append([3, f"{dnum}.{s_idx} — {sub['shortTitle']}", sub_page_map[sub["id"]]])

    master.set_toc(toc)
    master.set_metadata({
        "title": f"موسوعة الأصول الحنبلية — الشرح الموحّد لمتن مختصر التحرير (المنهجية السداسية • {total_subs} جزئية)",
        "author": "عبدالله أحمد الحريتي",
        "subject": f"أصول الفقه الحنبلي — الشرح الموحّد لمتن مختصر التحرير وفق المنهجية السداسية التفصيلية من التحبير وإتحاف ذوي البصائر والمصادر الحنبلية المعتمدة ({total_parents} مسألة • {total_subs} مسألة جزئية • {total_proofs:,} دليلاً • {total_citations:,} عزواً)",
        "keywords": "أصول الفقه, الحنابلة, مختصر التحرير, التحبير, إتحاف ذوي البصائر, شرح الكوكب المنير, الذخر الحرير, ابن مفلح, المنهجية السداسية",
        "creator": "موسوعة الأصول الحنبلية",
    })
    master.save(OUT_PDF, garbage=4, clean=True, deflate=True, deflate_fonts=True, use_objstms=1)
    master.close()

    sz_mb = os.path.getsize(OUT_PDF) / (1024 * 1024)
    print(f"SAVED PDF: {OUT_PDF} ({sz_mb:.2f} MB) | {total_parents} issues | {total_pages} pages | {len(toc)} bookmarks | {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    build_pdf()
