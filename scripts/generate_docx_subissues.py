#!/usr/bin/env python3
"""
Generate publication-grade Arabic RTL Word (.docx) edition of
موسوعة الأصول الحنبلية — الشرح الموحّد لمتن «مختصر التحرير»
covering all 150 parent issues divided into 576 verified sub-issues
with 3,540 verbatim source quotes (Turath, Shamela & Google Drive library).
"""

import json
import os
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

REPO_DIR = "/home/antigravity/3bdallh1990-jpg/Encyclopedia"
OUT_DOCX = os.path.join(REPO_DIR, "الشرح_الموحد_لمختصر_التحرير_كاملا.docx")

WAVES = [
    ("wave1_muqaddimat_lugha", "القسم الأول: المقدمات والمباحث اللغوية", 1, 15),
    ("wave2_ahkam", "القسم الثاني: مقدمات الأحكام والأحكام التكليفية والوضعية", 16, 32),
    ("wave3_adillah", "القسم الثالث: الأدلة الثلاثة (الكتاب والسنة والإجماع)", 33, 54),
    ("wave4_amr_nahy_aam", "القسم الرابع: الأمر والنهي والعام والخاص والتخصيص", 55, 85),
    ("wave5_dalalat_naskh", "القسم الخامس: المطلق والمجمل والظاهر والمفهوم والنسخ", 86, 107),
    ("wave6_qiyas", "القسم السادس: القياس ومسالك العلة وقوادحها والجدل", 108, 128),
    ("wave7_istidlal_ijtihad", "القسم السابع: الاستدلال والاجتهاد والتقليد والتعارض والترجيح والخاتمة", 129, 150),
]

# Palette matching the Encyclopedia web theme (classic emerald, slate, amber, crimson)
C_PRIMARY = RGBColor(0x0F, 0x51, 0x32)    # Deep Islamic Emerald
C_ACCENT = RGBColor(0x1E, 0x40, 0xAF)     # Deep Royal Blue
C_AMBER = RGBColor(0x92, 0x40, 0x0E)      # Rich Amber/Gold-brown
C_PURPLE = RGBColor(0x5B, 0x21, 0xB6)     # Deep Plum
C_TEXT = RGBColor(0x1F, 0x29, 0x37)       # Dark Charcoal
C_MUTED = RGBColor(0x4B, 0x55, 0x63)      # Slate Gray

FONT_BODY = "Amiri"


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
        if not m:
            raise RuntimeError(f"Could not parse {path}")
        wave_map = json.loads(m.group(1))
        for k, v in wave_map.items():
            subs_by_parent[int(k)] = v
    return issues_by_id, subs_by_parent


def set_rtl_paragraph(p):
    pPr = p._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi")
    bidi.set(qn("w:val"), "1")
    pPr.append(bidi)
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT


def set_rtl_run(run, font_name=FONT_BODY, size_pt=11.5, bold=False, color=C_TEXT):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    if color:
        run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    rFonts.set(qn("w:cs"), font_name)
    szCs = OxmlElement("w:szCs")
    szCs.set(qn("w:val"), str(int(size_pt * 2)))
    rPr.append(szCs)
    if bold:
        bCs = OxmlElement("w:bCs")
        bCs.set(qn("w:val"), "1")
        rPr.append(bCs)
    rtl = OxmlElement("w:rtl")
    rtl.set(qn("w:val"), "1")
    rPr.append(rtl)


def set_table_rtl(table):
    tblPr = table._tbl.tblPr
    bidiVisual = OxmlElement("w:bidiVisual")
    tblPr.append(bidiVisual)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER


def set_cell_shading_and_borders(cell, fill_hex, border_hex="D1D5DB", right_bar_hex=None, pad_lr=160, pad_tb=110):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)
    right_spec = f'w:val="single" w:sz="24" w:space="0" w:color="{right_bar_hex}"' if right_bar_hex else f'w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"'
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f'  <w:left w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f'  <w:bottom w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f'  <w:right {right_spec}/>'
        f'</w:tcBorders>'
    )
    tcPr.append(borders)
    mar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'  <w:top w:w="{pad_tb}" w:type="dxa"/>'
        f'  <w:bottom w:w="{pad_tb}" w:type="dxa"/>'
        f'  <w:left w:w="{pad_lr}" w:type="dxa"/>'
        f'  <w:right w:w="{pad_lr}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(mar)


def add_rtl_p(container, text="", size_pt=11.5, bold=False, color=C_TEXT, space_before=0, space_after=4, align=WD_ALIGN_PARAGRAPH.RIGHT, line_spacing=1.22):
    p = container.add_paragraph()
    set_rtl_paragraph(p)
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing
    if text:
        r = p.add_run(text)
        set_rtl_run(r, size_pt=size_pt, bold=bold, color=color)
    return p


def add_label_body_p(container, label, body, label_color=C_PRIMARY, size_pt=11.0, space_after=4):
    p = container.add_paragraph()
    set_rtl_paragraph(p)
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.22
    r1 = p.add_run(label)
    set_rtl_run(r1, size_pt=size_pt, bold=True, color=label_color)
    r2 = p.add_run(body)
    set_rtl_run(r2, size_pt=size_pt, bold=False, color=C_TEXT)
    return p


def add_callout_box(doc, fill_hex, border_hex, right_bar_hex, header_text, header_color, paragraphs_spec):
    """Add a clean 1x1 RTL shaded callout box."""
    tbl = doc.add_table(rows=1, cols=1)
    set_table_rtl(tbl)
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.6)
    set_cell_shading_and_borders(cell, fill_hex, border_hex=border_hex, right_bar_hex=right_bar_hex)
    # Remove default empty paragraph cleanly by using it for header
    p0 = cell.paragraphs[0]
    set_rtl_paragraph(p0)
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(3)
    p0.paragraph_format.line_spacing = 1.2
    r0 = p0.add_run(header_text)
    set_rtl_run(r0, size_pt=10.5, bold=True, color=header_color)

    for spec in paragraphs_spec:
        if "label" in spec:
            add_label_body_p(cell, spec["label"], spec["body"], label_color=spec.get("label_color", C_TEXT), size_pt=spec.get("size", 11.0), space_after=spec.get("after", 3))
        else:
            add_rtl_p(cell, spec["text"], size_pt=spec.get("size", 11.5), bold=spec.get("bold", False), color=spec.get("color", C_TEXT), space_after=spec.get("after", 3))

    # Tiny spacer after table
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def add_field(p, field_name):
    run = p.add_run()
    set_rtl_run(run, size_pt=9.5, color=C_MUTED)
    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = f" {field_name} "
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "separate")
    fldChar3 = OxmlElement("w:fldChar")
    fldChar3.set(qn("w:fldCharType"), "end")
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def add_heading_rtl(doc, text, level, size_pt, color, space_before=10, space_after=5, page_break=False):
    if page_break:
        doc.add_page_break()
    h = doc.add_heading(level=level)
    set_rtl_paragraph(h)
    h.paragraph_format.space_before = Pt(space_before)
    h.paragraph_format.space_after = Pt(space_after)
    h.paragraph_format.keep_with_next = True
    r = h.add_run(text)
    set_rtl_run(r, size_pt=size_pt, bold=True, color=color)
    return h


def build_docx():
    issues_by_id, subs_by_parent = load_data()
    total_subs = sum(len(subs_by_parent[i]) for i in range(1, 151))
    total_quotes = sum(len(s.get("sourceQuotes", [])) for i in range(1, 151) for s in subs_by_parent[i])

    doc = Document()

    # Page setup: A4, clean margins, RTL section
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)
    section.different_first_page_header_footer = True

    sectPr = section._sectPr
    sectPr.append(OxmlElement("w:bidi"))

    # Running header & footer (for pages 2+)
    hdr_p = section.header.paragraphs[0]
    set_rtl_paragraph(hdr_p)
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hr = hdr_p.add_run(f"موسوعة الأصول الحنبلية — الشرح الموحّد لمتن «مختصر التحرير» (150 مسألة • {total_subs} مسألة جزئية)")
    set_rtl_run(hr, size_pt=9.0, color=C_MUTED)

    ftr_p = section.footer.paragraphs[0]
    set_rtl_paragraph(ftr_p)
    ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr1 = ftr_p.add_run("إعداد: عبدالله أحمد الحريتي  |  صفحة ")
    set_rtl_run(fr1, size_pt=9.0, color=C_MUTED)
    add_field(ftr_p, "PAGE")
    fr2 = ftr_p.add_run(" من ")
    set_rtl_run(fr2, size_pt=9.0, color=C_MUTED)
    add_field(ftr_p, "NUMPAGES")

    # ==================== COVER PAGE ====================
    add_rtl_p(doc, "بسم الله الرحمن الرحيم", size_pt=14, bold=True, color=C_PRIMARY, space_before=36, space_after=24, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_rtl_p(doc, "موسوعة الأصول الحنبلية", size_pt=28, bold=True, color=C_PRIMARY, space_before=12, space_after=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_rtl_p(doc, "الشرح الموحّد الكامل لمتن «مختصر التحرير»", size_pt=20, bold=True, color=C_TEXT, space_before=4, space_after=8, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_rtl_p(doc, "النسخة المفصّلة المقسَّمة إلى المسائل الجزئية بالمنهجية الخماسية والنقول الحرفية الموثّقة", size_pt=13.5, bold=True, color=C_AMBER, space_before=2, space_after=26, align=WD_ALIGN_PARAGRAPH.CENTER)

    add_callout_box(
        doc,
        fill_hex="ECFDF5",
        border_hex="A7F3D0",
        right_bar_hex="0F5132",
        header_text="بطاقة الإصدار والتوثيق العلمي",
        header_color=C_PRIMARY,
        paragraphs_spec=[
            {"label": "المتن المشروح: ", "body": "متن «مختصر التحرير» للإمام تقي الدين ابن النجار الفتوحي الحنبلي (ت 972 هـ) — مراجَعاً على النسخة المحقّقة (ت د. عبدالرحمن بن حمود المطيري) ومطابقاً حرفياً وبالتشكيل بنسبة 100% من البسملة حتى خاتمة الكتاب."},
            {"label": "النطاق والإحصاء: ", "body": f"150 مسألة أصولية مقسَّمة إلى {total_subs} مسألة جزئية محقّقة، موثّقة بـ {total_quotes:,} نصّاً حرفياً من تطبيق تراث والمكتبة الشاملة ومكتبة قوقل درايف (17 مصدراً مصوّراً محقّقاً)."},
            {"label": "الشروح الثلاثة الكبرى: ", "body": "التحبير شرح التحرير (للمرداوي) مع قسم الدراسة، شرح الكوكب المنير (لابن النجار، 4 مجلدات)، والذخر الحرير (للبعلي، ت الشنشوري)."},
            {"label": "المصادر الحنبلية والشروح المساندة (تراث وقوقل درايف): ", "body": "أصول الفقه (ابن مفلح ت السدحان)، إتحاف ذوي البصائر بشرح روضة الناظر (د. عبدالكريم النملة، 8 مجلدات)، شرح مختصر التحرير (الشيخ أ.د. عياض بن نامي السلمي)، التشجير المختصر (حذيفة خليفة)، العدة (أبو يعلى)، التمهيد (أبو الخطاب)، الواضح (ابن عقيل)، المسودة (آل تيمية)، شرح مختصر الروضة (الطوفي)، المهذب (النملة)."},
            {"label": "المنهجية الخماسية لكل جزئية: ", "body": "1) فك العبارة ومقصود المتن — 2) صور المسألة والأمثلة — 3) أقوال العلماء ومعتمد المذهب الحنبلي — 4) الأدلة ومناقشتها — 5) الأثر والقيود والشروط + النصوص الحرفية وخلاصة الشروح الثلاثة."},
        ],
    )

    add_rtl_p(doc, "إعداد: عبدالله أحمد الحريتي", size_pt=16, bold=True, color=C_PRIMARY, space_before=30, space_after=8, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_rtl_p(doc, "نسخة Word المحقّقة والمدقّقة — مخرجة آلياً من قاعدة بيانات الموسوعة المدقّقة 100%", size_pt=10.5, color=C_MUTED, space_before=4, space_after=10, align=WD_ALIGN_PARAGRAPH.CENTER)

    # ==================== OVERVIEW TABLE & SUMMARY INDEX ====================
    add_heading_rtl(doc, "ملخص أقسام الموسوعة وإحصاء المسائل الجزئية", level=1, size_pt=16, color=C_PRIMARY, space_before=4, space_after=8, page_break=True)

    tbl = doc.add_table(rows=len(WAVES) + 2, cols=4)
    set_table_rtl(tbl)
    headers = ["القسم", "المسائل الأم", "عدد الجزئيات", "النقول الحرفية"]
    col_widths = [Cm(9.2), Cm(2.6), Cm(2.4), Cm(2.4)]
    for ci, htxt in enumerate(headers):
        cell = tbl.rows[0].cells[ci]
        cell.width = col_widths[ci]
        set_cell_shading_and_borders(cell, "0F5132", border_hex="0F5132", pad_lr=100, pad_tb=80)
        p = cell.paragraphs[0]
        set_rtl_paragraph(p)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci > 0 else WD_ALIGN_PARAGRAPH.RIGHT
        r = p.add_run(htxt)
        set_rtl_run(r, size_pt=10.5, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))

    for wi, (_, wlabel, s_id, e_id) in enumerate(WAVES, 1):
        w_subs = sum(len(subs_by_parent[i]) for i in range(s_id, e_id + 1))
        w_quotes = sum(len(s.get("sourceQuotes", [])) for i in range(s_id, e_id + 1) for s in subs_by_parent[i])
        vals = [wlabel, f"{s_id} – {e_id}", str(w_subs), str(w_quotes)]
        fill = "F9FAFB" if wi % 2 == 1 else "FFFFFF"
        for ci, val in enumerate(vals):
            cell = tbl.rows[wi].cells[ci]
            cell.width = col_widths[ci]
            set_cell_shading_and_borders(cell, fill, border_hex="D1D5DB", pad_lr=100, pad_tb=65)
            p = cell.paragraphs[0]
            set_rtl_paragraph(p)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci > 0 else WD_ALIGN_PARAGRAPH.RIGHT
            r = p.add_run(val)
            set_rtl_run(r, size_pt=10.0, bold=(ci == 0), color=C_TEXT)

    tot_vals = ["الإجمالي العام لكامل «مختصر التحرير»", "150 مسألة", f"{total_subs} جزئية", f"{total_quotes:,} نقلاً"]
    for ci, val in enumerate(tot_vals):
        cell = tbl.rows[len(WAVES) + 1].cells[ci]
        cell.width = col_widths[ci]
        set_cell_shading_and_borders(cell, "ECFDF5", border_hex="0F5132", pad_lr=100, pad_tb=80)
        p = cell.paragraphs[0]
        set_rtl_paragraph(p)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci > 0 else WD_ALIGN_PARAGRAPH.RIGHT
        r = p.add_run(val)
        set_rtl_run(r, size_pt=10.5, bold=True, color=C_PRIMARY)

    add_rtl_p(doc, f"تنبيه: يمكنك استخدام جزء التنقل في Microsoft Word (Navigation Pane) للانتقال الفوري إلى أي قسم أو أي مسألة من الـ 150 أو أي مسألة جزئية من الـ {total_subs}.", size_pt=10.0, color=C_MUTED, space_before=10, space_after=8)

    # Compact Master Index of all 150 Parent Issues
    add_heading_rtl(doc, "فهرس المسائل الأم الـ 150 ومقابلاتها من المسائل الجزئية", level=1, size_pt=15, color=C_PRIMARY, space_before=12, space_after=6)
    for _, wlabel, s_id, e_id in WAVES:
        add_rtl_p(doc, wlabel, size_pt=11.5, bold=True, color=C_PRIMARY, space_before=8, space_after=3)
        for iid in range(s_id, e_id + 1):
            parent = issues_by_id[iid]
            subs = subs_by_parent[iid]
            rng = f"({subs[0]['id']} – {subs[-1]['id']}، {len(subs)} جزئيات)"
            add_label_body_p(doc, f"• المسألة ({iid}): ", f"{parent['shortTitle']}  {rng}", label_color=C_TEXT, size_pt=10.0, space_after=1.5)

    # ==================== MAIN CONTENT: ALL 7 WAVES / 150 ISSUES / ALL SUB-ISSUES ====================
    for w_idx, (_, wlabel, s_id, e_id) in enumerate(WAVES, 1):
        add_heading_rtl(doc, wlabel, level=1, size_pt=18, color=C_PRIMARY, space_before=6, space_after=8, page_break=True)
        w_sub_cnt = sum(len(subs_by_parent[i]) for i in range(s_id, e_id + 1))
        add_rtl_p(doc, f"يضم هذا القسم المسائل الأم ({s_id} إلى {e_id})، مقسَّمة إلى ({w_sub_cnt}) مسألة جزئية محرّرة وموثّقة بالنصوص الحرفية.", size_pt=10.5, color=C_MUTED, space_before=0, space_after=10)

        for iid in range(s_id, e_id + 1):
            parent = issues_by_id[iid]
            subs = subs_by_parent[iid]

            add_heading_rtl(
                doc,
                f"{parent['title']}  [{len(subs)} مسائل جزئية]",
                level=2,
                size_pt=14,
                color=C_ACCENT,
                space_before=12,
                space_after=4,
                page_break=(iid != s_id),
            )
            add_rtl_p(doc, f"الباب/التصنيف: {parent.get('categoryLabel', '')}  |  نطاق الجزئيات: {subs[0]['id']} إلى {subs[-1]['id']}", size_pt=9.5, color=C_MUTED, space_before=0, space_after=6)

            for sub in subs:
                add_heading_rtl(doc, sub["title"], level=3, size_pt=12.5, color=C_PRIMARY, space_before=10, space_after=4)

                # Matn + MatnUnlock Box
                add_callout_box(
                    doc,
                    fill_hex="ECFDF5",
                    border_hex="A7F3D0",
                    right_bar_hex="0F5132",
                    header_text=f"قطعة متن «مختصر التحرير» — الجزئية ({sub['id']}) [مشكولاً ومطابقاً حرفياً]",
                    header_color=C_PRIMARY,
                    paragraphs_spec=[
                        {"text": sub["matn"], "size": 12.5, "bold": True, "color": C_TEXT, "after": 5},
                        {"label": "فك العبارة ومقصود المتن: ", "body": sub["matnUnlock"], "label_color": C_PRIMARY, "size": 11.0, "after": 2},
                    ],
                )

                # Pillar 1: Suwar
                add_rtl_p(doc, "1. صور المسألة مع الأمثلة", size_pt=11.5, bold=True, color=C_PRIMARY, space_before=4, space_after=2)
                for sw in sub.get("suwar", []):
                    add_label_body_p(doc, f"▪ {sw['head']}: ", sw["body"], label_color=C_ACCENT, size_pt=10.8, space_after=3)

                # Pillar 2: Aqwal & Madhhab
                add_rtl_p(doc, "2. أقوال العلماء والتنبيه على معتمد المذهب الحنبلي", size_pt=11.5, bold=True, color=C_PRIMARY, space_before=5, space_after=3)
                add_callout_box(
                    doc,
                    fill_hex="F0FDF4",
                    border_hex="BBF7D0",
                    right_bar_hex="15803D",
                    header_text="★ معتمد المذهب الحنبلي",
                    header_color=C_PRIMARY,
                    paragraphs_spec=[{"text": sub["madhhab"], "size": 11.0, "bold": False, "color": C_TEXT, "after": 2}],
                )
                for aq in sub.get("aqwal", []):
                    add_label_body_p(doc, f"• {aq['title']} ({aq['holders']}): ", aq["summary"], label_color=C_TEXT, size_pt=10.8, space_after=3)

                # Pillar 3: Adillah
                add_rtl_p(doc, "3. أدلة الأقوال ومناقشتها", size_pt=11.5, bold=True, color=C_ACCENT, space_before=5, space_after=2)
                for ad in sub.get("adillah", []):
                    add_rtl_p(doc, f"◆ {ad['side']}", size_pt=11.0, bold=True, color=C_ACCENT, space_before=2, space_after=1)
                    add_label_body_p(doc, "الاستدلال: ", ad["evidence"], label_color=C_TEXT, size_pt=10.8, space_after=2)
                    add_label_body_p(doc, "المناقشة والتحقيق: ", ad["discussion"], label_color=C_AMBER, size_pt=10.8, space_after=4)

                # Pillar 4: Athar
                add_rtl_p(doc, "4. الأثر (الثمرة الفقهية والأصولية) المبني على الخلاف", size_pt=11.5, bold=True, color=C_AMBER, space_before=4, space_after=2)
                add_callout_box(
                    doc,
                    fill_hex="FFFBEB",
                    border_hex="FDE68A",
                    right_bar_hex="B45309",
                    header_text="الثمرة الفقهية والأصولية",
                    header_color=C_AMBER,
                    paragraphs_spec=[{"text": sub["athar"], "size": 10.8, "color": C_TEXT, "after": 2}],
                )

                # Pillar 5: Quyud
                add_rtl_p(doc, "5. القيود والشروط ومحترزات المسألة", size_pt=11.5, bold=True, color=C_PURPLE, space_before=4, space_after=2)
                for qitem in sub.get("quyud", []):
                    add_label_body_p(doc, "◆ ", qitem, label_color=C_PURPLE, size_pt=10.8, space_after=2.5)

                # Verbatim Source Quotes
                quotes = sub.get("sourceQuotes", [])
                if quotes:
                    add_rtl_p(doc, f"نصوص العبارات الحرفية من المصادر (تطبيق تراث والمكتبة الشاملة وكتب قوقل درايف — {len(quotes)} نقول موثّقة)", size_pt=11.0, bold=True, color=C_PRIMARY, space_before=5, space_after=3)
                    q_specs = []
                    for sq in quotes:
                        q_specs.append({
                            "label": f"[{sq['book']} — {sq['ref']}]: ",
                            "body": f"«{sq['quote']}»",
                            "label_color": C_PRIMARY,
                            "size": 10.5,
                            "after": 3.5,
                        })
                    add_callout_box(
                        doc,
                        fill_hex="F8FAFC",
                        border_hex="CBD5E1",
                        right_bar_hex="0F5132",
                        header_text="النصوص الحرفية الموثّقة",
                        header_color=C_PRIMARY,
                        paragraphs_spec=q_specs,
                    )

                # Shuruh & Refs
                sh = sub.get("shuruh", {})
                add_rtl_p(doc, "خلاصة ما تميّزت به الشروح الثلاثة والإحالات المرجعية", size_pt=11.0, bold=True, color=C_TEXT, space_before=4, space_after=2)
                add_label_body_p(doc, "• التحبير (المرداوي): ", sh.get("tahbir", ""), label_color=C_ACCENT, size_pt=10.5, space_after=2)
                add_label_body_p(doc, "• شرح الكوكب المنير (ابن النجار): ", sh.get("kawkab", ""), label_color=C_PRIMARY, size_pt=10.5, space_after=2)
                add_label_body_p(doc, "• الذخر الحرير (البعلي): ", sh.get("dhukhr", ""), label_color=C_PURPLE, size_pt=10.5, space_after=2)
                add_label_body_p(doc, "المراجع الموثّقة: ", " — ".join(sub.get("refs", [])), label_color=C_MUTED, size_pt=10.0, space_after=8)

        print(f"[DOCX] Completed {wlabel} ({s_id}-{e_id})", flush=True)

    doc.save(OUT_DOCX)
    sz_mb = os.path.getsize(OUT_DOCX) / (1024 * 1024)
    print(f"SAVED DOCX: {OUT_DOCX} ({sz_mb:.2f} MB) | {total_subs} sub-issues | {total_quotes} quotes", flush=True)


if __name__ == "__main__":
    build_docx()
