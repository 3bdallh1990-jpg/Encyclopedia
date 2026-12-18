#!/usr/bin/env python3
"""
Generate publication-grade Arabic RTL Word (.docx) edition of
موسوعة الأصول الحنبلية — الشرح الموحّد لمتن «مختصر التحرير» (المسار الأول)
covering all 150 parent issues divided into 576 verified sub-issues
synthesized strictly from Track 1 accredited sources under the Six-Element Methodology.

Uses O(N) direct lxml OOXML element construction inside a python-docx Document container
so all 150 issues (576 sub-issues) generate in ~3-5 seconds with full RTL bidi,
Heading 1/2/3 Navigation Pane bookmarks, shaded callout cards, and exact attribution.
"""

import json
import os
import time

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

REPO_DIR = "/home/antigravity/3bdallh1990-jpg/Encyclopedia"
STAGE2_DIR = os.path.join(REPO_DIR, "data", "unified", "stage2_merged")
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

# Hex palette matching the Encyclopedia web theme
HEX_PRIMARY = "0F5132"
HEX_ACCENT = "1E40AF"
HEX_TEAL = "0F766E"
HEX_AMBER = "92400E"
HEX_PURPLE = "5B21B6"
HEX_TEXT = "1F2937"
HEX_MUTED = "4B5563"
HEX_WHITE = "FFFFFF"

C_MUTED = RGBColor(0x4B, 0x55, 0x63)
FONT_BODY = "Amiri"

# Precomputed XML tag names (fast O(1) lookups)
T_P = qn("w:p")
T_PPR = qn("w:pPr")
T_PSTYLE = qn("w:pStyle")
T_BIDI = qn("w:bidi")
T_JC = qn("w:jc")
T_SPACING = qn("w:spacing")
T_KEEWNEXT = qn("w:keepNext")
T_PAGEBREAK = qn("w:pageBreakBefore")
T_R = qn("w:r")
T_RPR = qn("w:rPr")
T_RFONTS = qn("w:rFonts")
T_B = qn("w:b")
T_BCS = qn("w:bCs")
T_COLOR = qn("w:color")
T_SZ = qn("w:sz")
T_SZCS = qn("w:szCs")
T_RTL = qn("w:rtl")
T_T = qn("w:t")
T_TBL = qn("w:tbl")
T_TBLPR = qn("w:tblPr")
T_TBLW = qn("w:tblW")
T_TBLJC = qn("w:jc")
T_BIDIVISUAL = qn("w:bidiVisual")
T_TBLLAYOUT = qn("w:tblLayout")
T_TBLGRID = qn("w:tblGrid")
T_GRIDCOL = qn("w:gridCol")
T_TR = qn("w:tr")
T_TC = qn("w:tc")
T_TCPR = qn("w:tcPr")
T_TCW = qn("w:tcW")
T_SHD = qn("w:shd")
T_TCBORDERS = qn("w:tcBorders")
T_TCMAR = qn("w:tcMar")
T_TOP = qn("w:top")
T_LEFT = qn("w:left")
T_BOTTOM = qn("w:bottom")
T_RIGHT = qn("w:right")
A_VAL = qn("w:val")
A_SPACE = qn("xml:space")
A_W = qn("w:w")
A_TYPE = qn("w:type")
A_FILL = qn("w:fill")
A_SZ = qn("w:sz")
A_COLOR = qn("w:color")
A_WSPACE = qn("w:space")
A_BEFORE = qn("w:before")
A_AFTER = qn("w:after")
A_LINE = qn("w:line")
A_LINERULE = qn("w:lineRule")
A_ASCII = qn("w:ascii")
A_HANSI = qn("w:hAnsi")
A_CS = qn("w:cs")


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


def make_run(text, size_pt=11.0, bold=False, color_hex=HEX_TEXT, font_name=FONT_BODY):
    r = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rFonts = OxmlElement("w:rFonts")
    rFonts.set(A_ASCII, font_name)
    rFonts.set(A_HANSI, font_name)
    rFonts.set(A_CS, font_name)
    rPr.append(rFonts)
    if bold:
        b = OxmlElement("w:b")
        b.set(A_VAL, "1")
        rPr.append(b)
        bCs = OxmlElement("w:bCs")
        bCs.set(A_VAL, "1")
        rPr.append(bCs)
    if color_hex:
        col = OxmlElement("w:color")
        col.set(A_VAL, color_hex)
        rPr.append(col)
    hpt = str(int(round(size_pt * 2)))
    sz = OxmlElement("w:sz")
    sz.set(A_VAL, hpt)
    rPr.append(sz)
    szCs = OxmlElement("w:szCs")
    szCs.set(A_VAL, hpt)
    rPr.append(szCs)
    rtl = OxmlElement("w:rtl")
    rtl.set(A_VAL, "1")
    rPr.append(rtl)
    r.append(rPr)
    t = OxmlElement("w:t")
    t.set(A_SPACE, "preserve")
    t.text = text or ""
    r.append(t)
    return r


def make_p(
    runs=None,
    align="right",
    space_before=0,
    space_after=3.5,
    line_mult=1.22,
    style_id=None,
    keep_next=False,
    page_break_before=False,
):
    p = OxmlElement("w:p")
    pPr = OxmlElement("w:pPr")
    if style_id:
        ps = OxmlElement("w:pStyle")
        ps.set(A_VAL, style_id)
        pPr.append(ps)
    if keep_next:
        pPr.append(OxmlElement("w:keepNext"))
    if page_break_before:
        pPr.append(OxmlElement("w:pageBreakBefore"))
    bidi = OxmlElement("w:bidi")
    bidi.set(A_VAL, "1")
    pPr.append(bidi)
    sp = OxmlElement("w:spacing")
    sp.set(A_BEFORE, str(int(round(space_before * 20))))
    sp.set(A_AFTER, str(int(round(space_after * 20))))
    sp.set(A_LINE, str(int(round(line_mult * 240))))
    sp.set(A_LINERULE, "auto")
    pPr.append(sp)
    jc = OxmlElement("w:jc")
    jc.set(A_VAL, align)
    pPr.append(jc)
    p.append(pPr)
    if runs:
        for r in runs:
            p.append(r)
    return p


def p_text(text, size_pt=11.0, bold=False, color=HEX_TEXT, space_before=0, space_after=3.5, align="right"):
    return make_p(
        runs=[make_run(text, size_pt=size_pt, bold=bold, color_hex=color)] if text else [],
        align=align,
        space_before=space_before,
        space_after=space_after,
    )


def p_label_body(label, body, label_color=HEX_PRIMARY, size_pt=10.6, space_after=3.0):
    return make_p(
        runs=[
            make_run(label, size_pt=size_pt, bold=True, color_hex=label_color),
            make_run(body, size_pt=size_pt, bold=False, color_hex=HEX_TEXT),
        ],
        space_before=1.0,
        space_after=space_after,
    )


def p_heading(text, level, size_pt, color, space_before=10, space_after=4, page_break=False):
    return make_p(
        runs=[make_run(text, size_pt=size_pt, bold=True, color_hex=color)],
        style_id=f"Heading{level}",
        space_before=space_before,
        space_after=space_after,
        keep_next=True,
        page_break_before=page_break,
    )


def make_cell(width_dxa, fill_hex, border_hex, right_bar_hex, pad_lr, pad_tb, paragraphs):
    tc = OxmlElement("w:tc")
    tcPr = OxmlElement("w:tcPr")
    tcW = OxmlElement("w:tcW")
    tcW.set(A_W, str(width_dxa))
    tcW.set(A_TYPE, "dxa")
    tcPr.append(tcW)

    borders = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        b = OxmlElement(f"w:{side}")
        b.set(A_VAL, "single")
        if side == "right" and right_bar_hex:
            b.set(A_SZ, "24")
            b.set(A_COLOR, right_bar_hex)
        else:
            b.set(A_SZ, "4")
            b.set(A_COLOR, border_hex)
        b.set(A_WSPACE, "0")
        borders.append(b)
    tcPr.append(borders)

    shd = OxmlElement("w:shd")
    shd.set(A_VAL, "clear")
    shd.set(A_COLOR, "auto")
    shd.set(A_FILL, fill_hex)
    tcPr.append(shd)

    mar = OxmlElement("w:tcMar")
    for side, val in (("top", pad_tb), ("bottom", pad_tb), ("left", pad_lr), ("right", pad_lr)):
        m = OxmlElement(f"w:{side}")
        m.set(A_W, str(val))
        m.set(A_TYPE, "dxa")
        mar.append(m)
    tcPr.append(mar)
    tc.append(tcPr)
    for p in paragraphs:
        tc.append(p)
    return tc


def make_table(col_widths_dxa, rows_cells):
    tbl = OxmlElement("w:tbl")
    tblPr = OxmlElement("w:tblPr")
    tblW = OxmlElement("w:tblW")
    tblW.set(A_W, str(sum(col_widths_dxa)))
    tblW.set(A_TYPE, "dxa")
    tblPr.append(tblW)
    jc = OxmlElement("w:jc")
    jc.set(A_VAL, "center")
    tblPr.append(jc)
    tblPr.append(OxmlElement("w:bidiVisual"))
    layout = OxmlElement("w:tblLayout")
    layout.set(A_TYPE, "fixed")
    tblPr.append(layout)
    tbl.append(tblPr)

    grid = OxmlElement("w:tblGrid")
    for w in col_widths_dxa:
        gc = OxmlElement("w:gridCol")
        gc.set(A_W, str(w))
        grid.append(gc)
    tbl.append(grid)

    for cells in rows_cells:
        tr = OxmlElement("w:tr")
        for c in cells:
            tr.append(c)
        tbl.append(tr)
    return tbl


def make_callout(fill_hex, border_hex, right_bar_hex, header_text, header_color, body_paragraphs):
    # 16.6 cm = 9411 dxa
    width_dxa = 9411
    header_p = p_text(header_text, size_pt=10.5, bold=True, color=header_color, space_before=0, space_after=3)
    cell = make_cell(width_dxa, fill_hex, border_hex, right_bar_hex, 160, 105, [header_p] + body_paragraphs)
    return make_table([width_dxa], [[cell]])


def add_header_footer_field(p, field_name):
    run = p.add_run()
    run.font.name = FONT_BODY
    run.font.size = Pt(9.0)
    run.font.color.rgb = C_MUTED
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(A_SPACE, "preserve")
    instr.text = f" {field_name} "
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "separate")
    fld3 = OxmlElement("w:fldChar")
    fld3.set(qn("w:fldCharType"), "end")
    run._r.append(fld1)
    run._r.append(instr)
    run._r.append(fld2)
    run._r.append(fld3)


def build_docx():
    t0 = time.time()
    issues_by_id, subs_by_parent = load_stage2_data()
    all_subs = [s for i in range(1, 151) for s in subs_by_parent[i]]
    total_subs = len(all_subs)
    total_aqwal = sum(len(s["elements"]["aqwal_al_ulama"]["aqwal"]) for s in all_subs)
    total_proofs = sum(len(g["proofs"]) for s in all_subs for g in s["elements"]["adillah_wa_munaqashah"])
    total_citations = sum(len(s.get("documentation", {}).get("citations", [])) for s in all_subs)

    doc = Document()

    # Ensure Heading 1/2/3 styles exist in the styles part (touch once, then clear empty paragraphs)
    for lvl in (1, 2, 3):
        doc.add_heading("", level=lvl)

    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)
    section.different_first_page_header_footer = True
    section._sectPr.append(OxmlElement("w:bidi"))

    # Running Header & Footer (pages 2+)
    hdr_p = section.header.paragraphs[0]
    hdr_p._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hr = hdr_p.add_run(f"موسوعة الأصول الحنبلية — الشرح الموحّد لمتن «مختصر التحرير» (المنهجية السداسية • {total_subs} جزئية)")
    hr.font.name = FONT_BODY
    hr.font.size = Pt(9.0)
    hr.font.color.rgb = C_MUTED

    ftr_p = section.footer.paragraphs[0]
    ftr_p._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
    ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr1 = ftr_p.add_run("إعداد: عبدالله أحمد الحريتي  |  صفحة ")
    fr1.font.name = FONT_BODY
    fr1.font.size = Pt(9.0)
    fr1.font.color.rgb = C_MUTED
    add_header_footer_field(ftr_p, "PAGE")
    fr2 = ftr_p.add_run(" من ")
    fr2.font.name = FONT_BODY
    fr2.font.size = Pt(9.0)
    fr2.font.color.rgb = C_MUTED
    add_header_footer_field(ftr_p, "NUMPAGES")

    # Detach sectPr and clear dummy heading paragraphs so all appends are O(1)
    body = doc._body._body
    sectPr = body.find(qn("w:sectPr"))
    for child in list(body):
        body.remove(child)

    def add(el):
        body.append(el)

    def spacer(pt=3.0):
        body.append(make_p(runs=[], space_before=0, space_after=pt, line_mult=1.0))

    # ==================== COVER PAGE ====================
    add(p_text("بسم الله الرحمن الرحيم", size_pt=14, bold=True, color=HEX_PRIMARY, space_before=30, space_after=20, align="center"))
    add(p_text("موسوعة الأصول الحنبلية", size_pt=28, bold=True, color=HEX_PRIMARY, space_before=10, space_after=8, align="center"))
    add(p_text("الشرح الموحّد الكامل لمتن «مختصر التحرير»", size_pt=20, bold=True, color=HEX_TEXT, space_before=4, space_after=8, align="center"))
    add(p_text("النسخة المحرّرة وفق المنهجية السداسية التفصيلية (المسار الأول)", size_pt=13.5, bold=True, color=HEX_AMBER, space_before=2, space_after=20, align="center"))

    add(make_callout(
        "ECFDF5", "A7F3D0", HEX_PRIMARY,
        "بطاقة الإصدار والضوابط المنهجية والعلمية", HEX_PRIMARY,
        [
            p_label_body("المتن المشروح: ", "متن «مختصر التحرير» للإمام تقي الدين ابن النجار الفتوحي الحنبلي (ت 972 هـ) — مراجَعاً على النسخة المحقّقة (ت د. عبدالرحمن بن حمود المطيري) ومطابقاً حرفياً وبالتشكيل التام بنسبة 100% من البسملة حتى خاتمة الكتاب.", label_color=HEX_PRIMARY, size_pt=10.8),
            p_label_body("نطاق المصادر الحصري المعتمد: ", "صيغ هذا الشرح الموحّد واستُخلصت مادته حصراً من كتابَي «التحبير شرح التحرير في أصول الفقه» للمرداوي (8 مجلدات) و«إتحاف ذوي البصائر بشرح روضة الناظر» لعبد الكريم النملة (8 مجلدات)، مدمجاً مع المصادر الحنبلية المعتمدة في الموسوعة (شرح الكوكب المنير، الذخر الحرير، أصول الفقه لابن مفلح، شرح مختصر الروضة للطوفي، العدة، التمهيد، الواضح، المسودة).", label_color=HEX_PRIMARY, size_pt=10.8),
            p_label_body("الإحصاء الكلي: ", f"150 مسألة أصولية مقسَّمة إلى {total_subs} مسألة جزئية محرّرة، تضم {total_aqwal:,} قولاً أصولياً و{total_proofs:,} دليلاً ببيان وجه الدلالة والمناقشة والردود، وموثَّقة بـ {total_citations:,} عزواً مرجعياً دقيقاً بالجزء والصفحة.", label_color=HEX_PRIMARY, size_pt=10.8),
            p_label_body("المنهجية السداسية التفصيلية لكل جزئية: ", "1) فك العبارة وصورة المسألة والأمثلة — 2) أقوال العلماء ومعتمد المذهب — 3) أدلة العلماء (مع بيان وجه الدلالة) ومناقشة الأقوال — 4) سبب الخلاف — 5) ثمرة الخلاف — 6) القيود والشروط والضوابط والاستثناءات.", label_color=HEX_PRIMARY, size_pt=10.8),
            p_label_body("ضابط العرض والتوثيق: ", "الشرح مصوغ بأسلوب موحّد متماسك خالٍ من التكرار ومن إرفاق النصوص الخام المقتبسة؛ مع حفظ بيانات العزو الدقيق بالجزء والصفحة في ذيل كل جزئية، وتخصيص خانة «الشروح التوسعية الثمانية» المستقلة على الموقع لمن أراد النصوص الأصلية الكاملة.", label_color=HEX_PRIMARY, size_pt=10.8, space_after=2),
        ],
    ))
    add(p_text("إعداد: عبدالله أحمد الحريتي", size_pt=16, bold=True, color=HEX_PRIMARY, space_before=24, space_after=6, align="center"))
    add(p_text("نسخة Word المحقّقة — مخرجة آلياً من قاعدة بيانات المسار الأول المدقّقة 100%", size_pt=10.5, color=HEX_MUTED, space_before=4, space_after=8, align="center"))

    # ==================== OVERVIEW TABLE & INDEX ====================
    add(p_heading("ملخص أقسام الموسوعة وإحصاء الشرح الموحّد", 1, 16, HEX_PRIMARY, space_before=4, space_after=8, page_break=True))

    col_w = [4422, 1247, 1134, 1304, 1304]  # total 9411 dxa = 16.6 cm
    headers = ["القسم", "المسائل الأم", "الجزئيات", "الأدلة المحرّرة", "العزو الموثّق"]
    rows_cells = []
    hdr_row = []
    for ci, htxt in enumerate(headers):
        al = "center" if ci > 0 else "right"
        hdr_row.append(make_cell(col_w[ci], HEX_PRIMARY, HEX_PRIMARY, None, 90, 80, [
            p_text(htxt, size_pt=10.2, bold=True, color=HEX_WHITE, space_after=0, align=al)
        ]))
    rows_cells.append(hdr_row)

    for wi, (_, wlabel, s_id, e_id) in enumerate(WAVES, 1):
        w_subs_list = [s for i in range(s_id, e_id + 1) for s in subs_by_parent[i]]
        w_subs = len(w_subs_list)
        w_proofs = sum(len(g["proofs"]) for s in w_subs_list for g in s["elements"]["adillah_wa_munaqashah"])
        w_cits = sum(len(s.get("documentation", {}).get("citations", [])) for s in w_subs_list)
        vals = [wlabel, f"{s_id} – {e_id}", str(w_subs), str(w_proofs), str(w_cits)]
        fill = "F9FAFB" if wi % 2 == 1 else HEX_WHITE
        row_c = []
        for ci, val in enumerate(vals):
            al = "center" if ci > 0 else "right"
            row_c.append(make_cell(col_w[ci], fill, "D1D5DB", None, 90, 65, [
                p_text(val, size_pt=9.8, bold=(ci == 0), color=HEX_TEXT, space_after=0, align=al)
            ]))
        rows_cells.append(row_c)

    tot_vals = ["الإجمالي العام لكامل «مختصر التحرير»", "150 مسألة", f"{total_subs}", f"{total_proofs:,}", f"{total_citations:,}"]
    tot_row = []
    for ci, val in enumerate(tot_vals):
        al = "center" if ci > 0 else "right"
        tot_row.append(make_cell(col_w[ci], "ECFDF5", HEX_PRIMARY, None, 90, 80, [
            p_text(val, size_pt=10.2, bold=True, color=HEX_PRIMARY, space_after=0, align=al)
        ]))
    rows_cells.append(tot_row)
    add(make_table(col_w, rows_cells))

    add(p_text(
        f"تنبيه: يمكنك استخدام جزء التنقل في Microsoft Word (Navigation Pane) للانتقال الفوري إلى أي قسم من الأقسام السبعة أو أي مسألة من الـ 150 أو أي مسألة جزئية من الـ {total_subs}.",
        size_pt=10.0, color=HEX_MUTED, space_before=10, space_after=8,
    ))

    add(p_heading("فهرس المسائل الأم الـ 150 ومقابلاتها من المسائل الجزئية", 1, 15, HEX_PRIMARY, space_before=12, space_after=6))
    for _, wlabel, s_id, e_id in WAVES:
        add(p_text(wlabel, size_pt=11.5, bold=True, color=HEX_PRIMARY, space_before=8, space_after=3))
        for iid in range(s_id, e_id + 1):
            parent = issues_by_id[iid]
            subs = subs_by_parent[iid]
            rng = f"({subs[0]['id']} – {subs[-1]['id']}، {len(subs)} جزئيات)"
            add(p_label_body(f"• المسألة ({iid}): ", f"{parent['shortTitle']}  {rng}", label_color=HEX_TEXT, size_pt=10.0, space_after=1.5))

    # ==================== MAIN CONTENT: ALL 7 WAVES / 150 ISSUES / 576 SUB-ISSUES ====================
    for _, wlabel, s_id, e_id in WAVES:
        add(p_heading(wlabel, 1, 18, HEX_PRIMARY, space_before=6, space_after=8, page_break=True))
        w_sub_cnt = sum(len(subs_by_parent[i]) for i in range(s_id, e_id + 1))
        add(p_text(
            f"يضم هذا القسم المسائل الأم ({s_id} إلى {e_id})، مقسَّمة إلى ({w_sub_cnt}) مسألة جزئية محرّرة وفق المنهجية السداسية التفصيلية.",
            size_pt=10.5, color=HEX_MUTED, space_before=0, space_after=10,
        ))

        for iid in range(s_id, e_id + 1):
            parent = issues_by_id[iid]
            subs = subs_by_parent[iid]
            add(p_heading(
                f"{parent['title']}  [{len(subs)} مسائل جزئية]",
                2, 14, HEX_ACCENT, space_before=12, space_after=4, page_break=(iid != s_id),
            ))
            add(p_text(
                f"الباب/التصنيف: {parent.get('categoryLabel', '')}  |  نطاق الجزئيات: {subs[0]['id']} إلى {subs[-1]['id']}",
                size_pt=9.5, color=HEX_MUTED, space_before=0, space_after=6,
            ))

            for sub in subs:
                el = sub["elements"]
                e1 = el["fakk_wa_surah"]
                e2 = el["aqwal_al_ulama"]
                e3 = el["adillah_wa_munaqashah"]
                e4 = el["sabab_al_khilaf"]
                e5 = el["thamarat_al_khilaf"]
                e6 = el["quyud_wa_shurut"]

                add(p_heading(sub["title"], 3, 12.5, HEX_PRIMARY, space_before=10, space_after=4))

                # 1. فك العبارة وصورة المسألة والأمثلة
                add(p_text("1. فك العبارة وصورة المسألة والأمثلة", size_pt=11.5, bold=True, color=HEX_PRIMARY, space_before=3, space_after=3))
                add(make_callout(
                    "ECFDF5", "A7F3D0", HEX_PRIMARY,
                    f"قطعة متن «مختصر التحرير» — الجزئية ({sub['id']}) [مشكولاً ومطابقاً حرفياً]", HEX_PRIMARY,
                    [
                        p_text(e1["matn"], size_pt=12.2, bold=True, color=HEX_TEXT, space_after=4.5),
                        p_label_body("فك العبارة: ", e1["fakk_al_ibarah"], label_color=HEX_PRIMARY, size_pt=10.8, space_after=3.5),
                        p_label_body("تحرير محل النزاع وصورة المسألة: ", e1["tahrir_mahall_al_niza"], label_color=HEX_ACCENT, size_pt=10.8, space_after=2),
                    ],
                ))
                spacer()
                for am in e1.get("amthilah", []):
                    add(p_label_body(f"▪ {am['title']}: ", am["detail"], label_color=HEX_ACCENT, size_pt=10.6, space_after=2.5))

                # 2. أقوال العلماء
                add(p_text("2. أقوال العلماء", size_pt=11.5, bold=True, color=HEX_PRIMARY, space_before=5, space_after=3))
                add(make_callout(
                    "F0FDF4", "BBF7D0", "15803D",
                    "★ القول المعتمد في المذهب الحنبلي", HEX_PRIMARY,
                    [p_text(e2["muatamad"], size_pt=10.8, color=HEX_TEXT, space_after=2)],
                ))
                spacer()
                for aq in e2.get("aqwal", []):
                    is_m = bool(aq.get("is_muatamad"))
                    star = " ★ [المعتمد]" if is_m else ""
                    add(p_text(f"• {aq['label']}: {aq['title']}{star}", size_pt=10.8, bold=True, color=HEX_PRIMARY if is_m else HEX_TEXT, space_before=2, space_after=1))
                    add(p_label_body("القائلون به: ", aq["holders"], label_color=HEX_MUTED, size_pt=10.5, space_after=1.5))
                    add(p_label_body("تقرير القول: ", aq["position"], label_color=HEX_TEXT, size_pt=10.6, space_after=3))

                # 3. أدلة العلماء ومناقشة الأقوال
                add(p_text("3. أدلة العلماء ومناقشة الأقوال", size_pt=11.5, bold=True, color=HEX_ACCENT, space_before=5, space_after=2))
                for grp in e3:
                    add(p_text(f"◆ {grp['opinion_label']}", size_pt=11.0, bold=True, color=HEX_ACCENT, space_before=3, space_after=1.5))
                    for pr in grp.get("proofs", []):
                        add(p_text(f"▸ {pr['proof_title']}", size_pt=10.6, bold=True, color=HEX_TEXT, space_before=1.5, space_after=1))
                        add(p_label_body("تقرير الدليل: ", pr["proof_statement"], label_color=HEX_TEXT, size_pt=10.5, space_after=1.5))
                        add(p_label_body("وجه الدلالة: ", pr["wajh_al_dalalah"], label_color=HEX_PRIMARY, size_pt=10.5, space_after=1.5))
                        add(p_label_body("المناقشة والاعتراضات والردود: ", pr["objections_and_replies"], label_color=HEX_AMBER, size_pt=10.5, space_after=3.5))

                # 4. سبب الخلاف
                add(p_text("4. سبب الخلاف", size_pt=11.5, bold=True, color=HEX_TEAL, space_before=4, space_after=2))
                sabab_ps = [p_text(e4.get("summary", ""), size_pt=10.6, color=HEX_TEXT, space_after=2.5)]
                for r in e4.get("reasons", []):
                    cat = f"[{r['category']}] " if r.get("category") else ""
                    sabab_ps.append(p_label_body(f"• {cat}{r['title']}: ", r["detail"], label_color=HEX_TEAL, size_pt=10.5, space_after=2.5))
                add(make_callout("F0FDFA", "99F6E4", HEX_TEAL, "المأخذ الأصولي أو اللغوي أو العقلي للخلاف", HEX_TEAL, sabab_ps))
                spacer()

                # 5. ثمرة الخلاف
                add(p_text("5. ثمرة الخلاف", size_pt=11.5, bold=True, color=HEX_AMBER, space_before=4, space_after=2))
                fruit_ps = [p_text(e5.get("summary", ""), size_pt=10.6, color=HEX_TEXT, space_after=2.5)]
                for fr in e5.get("fruits", []):
                    dom = f"[{fr['domain']}] " if fr.get("domain") else ""
                    fruit_ps.append(p_label_body(f"• {dom}{fr['title']}: ", fr["detail"], label_color=HEX_AMBER, size_pt=10.5, space_after=2.5))
                add(make_callout("FFFBEB", "FDE68A", "B45309", "الثمرات والفروع المبنية على الخلاف", HEX_AMBER, fruit_ps))
                spacer()

                # 6. القيود والشروط
                add(p_text("6. القيود والشروط", size_pt=11.5, bold=True, color=HEX_PURPLE, space_before=4, space_after=2))
                for qy in e6:
                    qtype = f"[{qy['type']}] " if qy.get("type") else ""
                    add(p_label_body(f"◆ {qtype}{qy['title']}: ", qy["detail"], label_color=HEX_PURPLE, size_pt=10.5, space_after=2.5))

                # Compact Programmatic Attribution (No raw quotes)
                cits = sub.get("documentation", {}).get("citations", [])
                if cits:
                    cit_text = " — ".join(format_citation(c) for c in cits)
                    add(p_label_body("العزو والتوثيق المرجعي: ", cit_text, label_color=HEX_MUTED, size_pt=9.6, space_after=8))

        print(f"[DOCX] Completed {wlabel} ({s_id}-{e_id}) [{time.time() - t0:.1f}s]", flush=True)

    # Re-attach sectPr at end of body
    body.append(sectPr)

    doc.save(OUT_DOCX)
    sz_mb = os.path.getsize(OUT_DOCX) / (1024 * 1024)
    print(f"SAVED DOCX: {OUT_DOCX} ({sz_mb:.2f} MB) | {total_subs} sub-issues | {total_proofs} proofs | {total_citations} citations | {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    build_docx()
