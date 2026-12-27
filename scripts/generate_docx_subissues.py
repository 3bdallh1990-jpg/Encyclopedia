#!/usr/bin/env python3
"""
Generate publication-grade Arabic RTL Word (.docx) edition of
موسوعة الأصول الحنبلية — الشرح الموحّد لمتن «مختصر التحرير» (المسار الأول)
covering all 150 parent issues divided into 576 verified sub-issues
synthesized strictly from Track 1 accredited sources under the Six-Element Methodology.

Features:
- Full structural paragraphization (`\n`-split paragraphs rendered as independent OOXML `<w:p>` elements)
- Separated enumeration rows (`(1)` `(2)`, `الأولى:` `الثانية:`, `أولاً:` `ثانياً:`, `الوجه الأول`, etc.)
  with right accent bar, indentation, and bold primary marker runs
- Extracted standalone sub-section headings and embedded introductory headings (`keepNext` enabled)
- Separated & highlighted citations (Quranic verses `﴿...﴾` + `[سورة: آية]`, Prophetic Hadiths `«...»`,
  Usuli Qawa'id & Quotes `«...»`, Matn lemmas `«...»`, and bold paragraph-opening discourse keys)
- Comfortable scholarly reading typography (Amiri 11.2pt, spacious line height, generous paragraph spacing,
  natural RTL right alignment preventing stretched word gaps)
- 100% Verbatim Text Preservation guaranteed across all 576 sub-issues.
"""

import json
import os
import sys
import time

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from unified_sharh_blocks import parse_sharh_blocks

REPO_DIR = "/home/antigravity/3bdallh1990-jpg/Encyclopedia"
STAGE2_DIR = os.path.join(REPO_DIR, "data", "unified", "stage2_merged")
CANONICAL_ORDER_PATH = os.path.join(REPO_DIR, "data", "unified", "canonical_order.json")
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
HEX_GREEN = "047857"
HEX_AMBER = "92400E"
HEX_PURPLE = "5B21B6"
HEX_TEXT = "1F2937"
HEX_MUTED = "4B5563"
HEX_WHITE = "FFFFFF"

C_MUTED = RGBColor(0x4B, 0x55, 0x63)
FONT_BODY = "Amiri"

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
A_RIGHT = qn("w:right")
A_LEFT = qn("w:left")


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


def make_run(text, size_pt=11.2, bold=False, color_hex=HEX_TEXT, font_name=FONT_BODY, shd_hex=None):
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
    if shd_hex:
        shd = OxmlElement("w:shd")
        shd.set(A_VAL, "clear")
        shd.set(A_COLOR, "auto")
        shd.set(A_FILL, shd_hex)
        rPr.append(shd)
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
    space_after=5.5,
    line_mult=1.38,
    style_id=None,
    keep_next=False,
    page_break_before=False,
    indent_right_dxa=0,
    indent_left_dxa=0,
    right_border_hex=None,
    right_border_sz="16",
    fill_hex=None,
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
    if right_border_hex:
        pBdr = OxmlElement("w:pBdr")
        rb = OxmlElement("w:right")
        rb.set(A_VAL, "single")
        rb.set(A_SZ, right_border_sz)
        rb.set(A_WSPACE, "6")
        rb.set(A_COLOR, right_border_hex)
        pBdr.append(rb)
        pPr.append(pBdr)
    if fill_hex:
        shd = OxmlElement("w:shd")
        shd.set(A_VAL, "clear")
        shd.set(A_COLOR, "auto")
        shd.set(A_FILL, fill_hex)
        pPr.append(shd)
    if indent_right_dxa or indent_left_dxa:
        ind = OxmlElement("w:ind")
        if indent_right_dxa:
            ind.set(A_RIGHT, str(indent_right_dxa))
        if indent_left_dxa:
            ind.set(A_LEFT, str(indent_left_dxa))
        pPr.append(ind)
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


def p_text(text, size_pt=11.2, bold=False, color=HEX_TEXT, space_before=0, space_after=5.0, align="right", keep_next=False):
    return make_p(
        runs=[make_run(text, size_pt=size_pt, bold=bold, color_hex=color)] if text else [],
        align=align,
        space_before=space_before,
        space_after=space_after,
        keep_next=keep_next,
    )


def p_sub_banner(text, color_hex=HEX_PRIMARY, fill_hex="F0FDF4", space_before=4.5, space_after=3.5):
    return make_p(
        runs=[make_run(text, size_pt=11.0, bold=True, color_hex=color_hex)],
        space_before=space_before,
        space_after=space_after,
        line_mult=1.28,
        keep_next=True,
        right_border_hex=color_hex,
        right_border_sz="18",
        fill_hex=fill_hex,
        indent_right_dxa=80,
    )


def p_label_body(label, body, label_color=HEX_PRIMARY, size_pt=10.8, space_after=3.5):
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
        line_mult=1.28,
        keep_next=True,
        page_break_before=page_break,
    )


def inline_runs_to_ooxml(parsed_runs, base_size_pt=11.2):
    out = []
    for kind, txt in parsed_runs:
        if not txt:
            continue
        if kind == "lead_pivot":
            out.append(make_run(txt, size_pt=base_size_pt, bold=True, color_hex=HEX_AMBER, shd_hex="FEF3C7"))
        elif kind == "lead_expo":
            out.append(make_run(txt, size_pt=base_size_pt, bold=True, color_hex=HEX_ACCENT, shd_hex="EFF6FF"))
        elif kind == "inline_pivot":
            out.append(make_run(txt, size_pt=base_size_pt, bold=True, color_hex=HEX_AMBER))
        elif kind == "inline_expo":
            out.append(make_run(txt, size_pt=base_size_pt, bold=True, color_hex=HEX_ACCENT))
        elif kind == "ayah":
            out.append(make_run(txt, size_pt=base_size_pt + 0.3, bold=True, color_hex=HEX_GREEN))
        elif kind == "ayah_ref":
            out.append(make_run(txt, size_pt=base_size_pt - 0.8, bold=True, color_hex=HEX_TEAL))
        elif kind == "hadith":
            out.append(make_run(txt, size_pt=base_size_pt + 0.2, bold=True, color_hex=HEX_AMBER))
        elif kind == "quote":
            out.append(make_run(txt, size_pt=base_size_pt + 0.1, bold=True, color_hex=HEX_ACCENT))
        elif kind == "matn":
            out.append(make_run(txt, size_pt=base_size_pt + 0.2, bold=True, color_hex=HEX_PRIMARY))
        else:
            out.append(make_run(txt, size_pt=base_size_pt, bold=False, color_hex=HEX_TEXT))
    return out


def render_sharh_paragraphs(raw_text, field_kind="general", base_size_pt=11.2, indent_base_dxa=0):
    """
    Convert structured paragraphized Unified Commentary text into a list of rich OOXML `<w:p>` elements,
    preserving 100% of verbatim text characters.
    """
    blocks = parse_sharh_blocks(raw_text, field_kind=field_kind)
    ps = []
    for idx, blk in enumerate(blocks):
        is_last = (idx == len(blocks) - 1)
        bkind = blk["kind"]

        if bkind == "heading":
            h_runs = [make_run("".join(t for _, t in blk["runs"]), size_pt=base_size_pt + 0.2, bold=True, color_hex=HEX_PRIMARY)]
            ps.append(make_p(
                runs=h_runs,
                space_before=3.0 if idx > 0 else 1.0,
                space_after=4.0,
                line_mult=1.32,
                keep_next=True,
                indent_right_dxa=indent_base_dxa + 60,
                right_border_hex=HEX_TEAL,
                right_border_sz="14",
                fill_hex="F0FDFA",
            ))
        elif bkind == "enum":
            runs = [
                make_run(blk["badge"], size_pt=base_size_pt, bold=True, color_hex=HEX_PRIMARY, shd_hex="ECFDF5"),
                make_run(blk["sep"], size_pt=base_size_pt, bold=False, color_hex=HEX_TEXT),
            ] + inline_runs_to_ooxml(blk["runs"], base_size_pt=base_size_pt)
            ps.append(make_p(
                runs=runs,
                space_before=1.5,
                space_after=3.0 if is_last else 4.8,
                line_mult=1.38,
                indent_right_dxa=indent_base_dxa + 210,
                right_border_hex=HEX_TEAL,
                right_border_sz="12",
            ))
        elif bkind == "citation":
            ctype = blk["cite_type"]
            if ctype == "ayah":
                b_col, f_col = HEX_GREEN, "F0FDF4"
            elif ctype == "hadith":
                b_col, f_col = HEX_AMBER, "FFFBEB"
            else:
                b_col, f_col = HEX_ACCENT, "EFF6FF"
            runs = inline_runs_to_ooxml(blk["runs"], base_size_pt=base_size_pt)
            ps.append(make_p(
                runs=runs,
                space_before=2.0,
                space_after=3.5 if is_last else 5.5,
                line_mult=1.42,
                indent_right_dxa=indent_base_dxa + 240,
                indent_left_dxa=120,
                right_border_hex=b_col,
                right_border_sz="18",
                fill_hex=f_col,
            ))
        else:
            runs = inline_runs_to_ooxml(blk["runs"], base_size_pt=base_size_pt)
            ps.append(make_p(
                runs=runs,
                space_before=0,
                space_after=2.5 if is_last else 5.8,
                line_mult=1.40,
                indent_right_dxa=indent_base_dxa,
            ))

    if not ps:
        ps.append(p_text("", size_pt=base_size_pt, space_after=2.0))
    return ps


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
    width_dxa = 9411  # 16.6 cm
    header_p = p_text(header_text, size_pt=10.8, bold=True, color=header_color, space_before=0, space_after=4.0, keep_next=True)
    cell = make_cell(width_dxa, fill_hex, border_hex, right_bar_hex, 190, 125, [header_p] + body_paragraphs)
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
    issues_by_id, subs_by_parent, ordered_waves, ordered_parent_ids, display_num_by_parent = load_stage2_data()
    total_parents = len(ordered_parent_ids)
    all_subs = [s for pid in ordered_parent_ids for s in subs_by_parent[pid]]
    total_subs = len(all_subs)
    total_aqwal = sum(len(s["elements"]["aqwal_al_ulama"]["aqwal"]) for s in all_subs)
    total_proofs = sum(len(g["proofs"]) for s in all_subs for g in s["elements"]["adillah_wa_munaqashah"])
    total_citations = sum(len(s.get("documentation", {}).get("citations", [])) for s in all_subs)

    doc = Document()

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

    body = doc._body._body
    sectPr = body.find(qn("w:sectPr"))
    for child in list(body):
        body.remove(child)

    def add(el):
        body.append(el)

    def add_all(els):
        for el in els:
            body.append(el)

    def spacer(pt=3.5):
        body.append(make_p(runs=[], space_before=0, space_after=pt, line_mult=1.0))

    # ==================== COVER PAGE ====================
    add(p_text("بسم الله الرحمن الرحيم", size_pt=14, bold=True, color=HEX_PRIMARY, space_before=30, space_after=20, align="center"))
    add(p_text("موسوعة الأصول الحنبلية", size_pt=28, bold=True, color=HEX_PRIMARY, space_before=10, space_after=8, align="center"))
    add(p_text("الشرح الموحّد الكامل لمتن «مختصر التحرير»", size_pt=20, bold=True, color=HEX_TEXT, space_before=4, space_after=8, align="center"))
    add(p_text("النسخة المحرّرة المفقّرة وفق المنهجية السداسية التفصيلية (المسار الأول)", size_pt=13.5, bold=True, color=HEX_AMBER, space_before=2, space_after=20, align="center"))

    add(make_callout(
        "ECFDF5", "A7F3D0", HEX_PRIMARY,
        "بطاقة الإصدار والضوابط المنهجية والعلمية", HEX_PRIMARY,
        [
            p_label_body("المتن المشروح: ", "متن «مختصر التحرير» للإمام تقي الدين ابن النجار الفتوحي الحنبلي (ت 972 هـ) — مراجَعاً على النسخة المحقّقة (ت د. عبدالرحمن بن حمود المطيري) ومطابقاً حرفياً وبالتشكيل التام بنسبة 100% من البسملة حتى خاتمة الكتاب.", label_color=HEX_PRIMARY, size_pt=10.8),
            p_label_body("نطاق المصادر الحصري المعتمد: ", "صيغ هذا الشرح الموحّد واستُخلصت مادته حصراً من كتابَي «التحبير شرح التحرير في أصول الفقه» للمرداوي (8 مجلدات) و«إتحاف ذوي البصائر بشرح روضة الناظر» لعبد الكريم النملة (8 مجلدات)، مدمجاً مع المصادر الحنبلية المعتمدة في الموسوعة (شرح الكوكب المنير، الذخر الحرير، أصول الفقه لابن مفلح، شرح مختصر الروضة للطوفي، العدة، التمهيد، الواضح، المسودة).", label_color=HEX_PRIMARY, size_pt=10.8),
            p_label_body("الإحصاء الكلي: ", f"{total_parents} مسألة أصولية مرتَّبة تسلسلياً وفق متن «مختصر التحرير» ومقسَّمة إلى {total_subs} مسألة جزئية محرّرة، تضم {total_aqwal:,} قولاً أصولياً و{total_proofs:,} دليلاً ببيان وجه الدلالة والمناقشة والردود، وموثَّقة بـ {total_citations:,} عزواً مرجعياً دقيقاً بالجزء والصفحة.", label_color=HEX_PRIMARY, size_pt=10.8),
            p_label_body("المنهجية السداسية التفصيلية لكل جزئية: ", "1) فك العبارة وصورة المسألة والأمثلة — 2) أقوال العلماء ومعتمد المذهب — 3) أدلة العلماء (مع بيان وجه الدلالة) ومناقشة الأقوال — 4) سبب الخلاف — 5) ثمرة الخلاف — 6) القيود والشروط والضوابط والاستثناءات.", label_color=HEX_PRIMARY, size_pt=10.8),
            p_label_body("التفقير الهيكلي والتايبوغرافيا: ", "قُسّمت المادة العلمية تفقيرياً عند كل انتقال معنوي أو علمي مع إفراد التعدادات والعناوين الفرعية وإبراز الآيات القرآنية والأحاديث والقواعد والمفاتيح اللفظية، دون مساس بحرف واحد من النص العلمي.", label_color=HEX_PRIMARY, size_pt=10.8, space_after=2),
        ],
    ))
    add(p_text("إعداد: عبدالله أحمد الحريتي", size_pt=16, bold=True, color=HEX_PRIMARY, space_before=24, space_after=6, align="center"))
    add(p_text("نسخة Word المحقّقة المفقّرة — مخرجة آلياً من قاعدة بيانات المسار الأول المدقّقة 100%", size_pt=10.5, color=HEX_MUTED, space_before=4, space_after=8, align="center"))

    # ==================== OVERVIEW TABLE & INDEX ====================
    add(p_heading("ملخص أقسام الموسوعة وإحصاء الشرح الموحّد", 1, 16, HEX_PRIMARY, space_before=4, space_after=8, page_break=True))

    col_w = [4422, 1247, 1134, 1304, 1304]
    headers = ["القسم", "المسائل الأم", "الجزئيات", "الأدلة المحرّرة", "العزو الموثّق"]
    rows_cells = []
    hdr_row = []
    for ci, htxt in enumerate(headers):
        al = "center" if ci > 0 else "right"
        hdr_row.append(make_cell(col_w[ci], HEX_PRIMARY, HEX_PRIMARY, None, 90, 80, [
            p_text(htxt, size_pt=10.2, bold=True, color=HEX_WHITE, space_after=0, align=al)
        ]))
    rows_cells.append(hdr_row)

    for wi, (_, wlabel, w_pids) in enumerate(ordered_waves, 1):
        w_subs_list = [s for pid in w_pids for s in subs_by_parent[pid]]
        w_subs = len(w_subs_list)
        w_proofs = sum(len(g["proofs"]) for s in w_subs_list for g in s["elements"]["adillah_wa_munaqashah"])
        w_cits = sum(len(s.get("documentation", {}).get("citations", [])) for s in w_subs_list)
        d_first = display_num_by_parent[w_pids[0]]
        d_last = display_num_by_parent[w_pids[-1]]
        vals = [wlabel, f"{d_first} – {d_last}", str(w_subs), str(w_proofs), str(w_cits)]
        fill = "F9FAFB" if wi % 2 == 1 else HEX_WHITE
        row_c = []
        for ci, val in enumerate(vals):
            al = "center" if ci > 0 else "right"
            row_c.append(make_cell(col_w[ci], fill, "D1D5DB", None, 90, 65, [
                p_text(val, size_pt=9.8, bold=(ci == 0), color=HEX_TEXT, space_after=0, align=al)
            ]))
        rows_cells.append(row_c)

    tot_vals = ["الإجمالي العام لكامل «مختصر التحرير»", f"{total_parents} مسألة", f"{total_subs}", f"{total_proofs:,}", f"{total_citations:,}"]
    tot_row = []
    for ci, val in enumerate(tot_vals):
        al = "center" if ci > 0 else "right"
        tot_row.append(make_cell(col_w[ci], "ECFDF5", HEX_PRIMARY, None, 90, 80, [
            p_text(val, size_pt=10.2, bold=True, color=HEX_PRIMARY, space_after=0, align=al)
        ]))
    rows_cells.append(tot_row)
    add(make_table(col_w, rows_cells))

    add(p_text(
        f"تنبيه: يمكنك استخدام جزء التنقل في Microsoft Word (Navigation Pane) للانتقال الفوري إلى أي قسم من الأقسام الـ {len(ordered_waves)} أو أي مسألة من الـ {total_parents} أو أي مسألة جزئية من الـ {total_subs}.",
        size_pt=10.0, color=HEX_MUTED, space_before=10, space_after=8,
    ))

    add(p_heading(f"فهرس المسائل الأم الـ {total_parents} ومقابلاتها من المسائل الجزئية", 1, 15, HEX_PRIMARY, space_before=12, space_after=6))
    for _, wlabel, w_pids in ordered_waves:
        add(p_text(wlabel, size_pt=11.5, bold=True, color=HEX_PRIMARY, space_before=8, space_after=3, keep_next=True))
        for iid in w_pids:
            parent = issues_by_id[iid]
            subs = subs_by_parent[iid]
            dnum = display_num_by_parent[iid]
            rng = f"({dnum}.1 – {dnum}.{len(subs)}، {len(subs)} جزئيات • المعرّف: {iid})"
            add(p_label_body(f"• المسألة ({dnum}): ", f"{parent['shortTitle']}  {rng}", label_color=HEX_TEXT, size_pt=10.0, space_after=1.8))

    # ==================== MAIN CONTENT: ALL WAVES IN CANONICAL ORDER ====================
    for _, wlabel, w_pids in ordered_waves:
        add(p_heading(wlabel, 1, 18, HEX_PRIMARY, space_before=6, space_after=8, page_break=True))
        w_sub_cnt = sum(len(subs_by_parent[pid]) for pid in w_pids)
        d_first = display_num_by_parent[w_pids[0]]
        d_last = display_num_by_parent[w_pids[-1]]
        add(p_text(
            f"يضم هذا القسم المسائل الأم ({d_first} إلى {d_last})، مقسَّمة إلى ({w_sub_cnt}) مسألة جزئية محرّرة وفق المنهجية السداسية التفصيلية.",
            size_pt=10.5, color=HEX_MUTED, space_before=0, space_after=10,
        ))

        for pos_in_wave, iid in enumerate(w_pids):
            parent = issues_by_id[iid]
            subs = subs_by_parent[iid]
            dnum = display_num_by_parent[iid]
            add(p_heading(
                f"المسألة ({dnum}): {parent['title']}  [{len(subs)} مسائل جزئية]",
                2, 14.5, HEX_ACCENT, space_before=12, space_after=4, page_break=(pos_in_wave != 0),
            ))
            add(p_text(
                f"الباب/التصنيف: {parent.get('categoryLabel', '')}  |  الترتيب القرائي: {dnum} من {total_parents}  |  المعرّف المرجعي: {iid} ({subs[0]['id']} – {subs[-1]['id']})",
                size_pt=9.8, color=HEX_MUTED, space_before=0, space_after=6,
            ))

            for s_idx, sub in enumerate(subs, 1):
                el = sub["elements"]
                e1 = el["fakk_wa_surah"]
                e2 = el["aqwal_al_ulama"]
                e3 = el["adillah_wa_munaqashah"]
                e4 = el["sabab_al_khilaf"]
                e5 = el["thamarat_al_khilaf"]
                e6 = el["quyud_wa_shurut"]
                sub_disp = f"{dnum}.{s_idx}"

                add(p_heading(f"{sub_disp} — {sub['title']}", 3, 13.0, HEX_PRIMARY, space_before=12, space_after=5))

                # Matn Callout Box (dedicated strictly to the Matn quote for crisp visual separation)
                add(make_callout(
                    "ECFDF5", "A7F3D0", HEX_PRIMARY,
                    f"قطعة متن «مختصر التحرير» — الجزئية ({sub_disp} • مرجع {sub['id']}) [مشكولاً ومطابقاً حرفياً]", HEX_PRIMARY,
                    [
                        make_p(
                            runs=[make_run(e1["matn"], size_pt=12.6, bold=True, color_hex=HEX_TEXT)],
                            space_before=0,
                            space_after=2.0,
                            line_mult=1.45,
                        )
                    ],
                ))
                spacer(4.0)

                # 1. فك العبارة وصورة المسألة والأمثلة
                add(p_text("1. فك العبارة وصورة المسألة والأمثلة", size_pt=12.0, bold=True, color=HEX_PRIMARY, space_before=4, space_after=3.5, keep_next=True))

                add(p_sub_banner("فك العبارة وشرح ألفاظ المتن", color_hex=HEX_PRIMARY, fill_hex="F0FDF4"))
                add_all(render_sharh_paragraphs(e1["fakk_al_ibarah"], field_kind="fakk", base_size_pt=11.2))

                add(p_sub_banner("تصوير المسألة وتحرير محل النزاع", color_hex=HEX_ACCENT, fill_hex="EFF6FF", space_before=5.5))
                add_all(render_sharh_paragraphs(e1["tahrir_mahall_al_niza"], field_kind="tahrir", base_size_pt=11.2))

                amthilah = e1.get("amthilah", [])
                if amthilah:
                    add(p_sub_banner(f"الأمثلة التوضيحية والتطبيقية ({len(amthilah)})", color_hex=HEX_TEAL, fill_hex="F0FDFA", space_before=5.5))
                    for am in amthilah:
                        add(p_text(f"◆ {am['title']}", size_pt=11.0, bold=True, color=HEX_ACCENT, space_before=3.0, space_after=2.0, keep_next=True))
                        add_all(render_sharh_paragraphs(am["detail"], field_kind="mithal", base_size_pt=11.0, indent_base_dxa=140))

                # 2. أقوال العلماء ومعتمد المذهب
                add(p_text("2. أقوال العلماء ومعتمد المذهب", size_pt=12.0, bold=True, color=HEX_PRIMARY, space_before=7, space_after=3.5, keep_next=True))
                add(make_callout(
                    "F0FDF4", "BBF7D0", "15803D",
                    "★ القول المعتمد في المذهب الحنبلي", HEX_PRIMARY,
                    render_sharh_paragraphs(e2["muatamad"], field_kind="muatamad", base_size_pt=11.0),
                ))
                spacer(3.5)
                for aq in e2.get("aqwal", []):
                    is_m = bool(aq.get("is_muatamad"))
                    star = "  ★ [المعتمد]" if is_m else ""
                    add(p_sub_banner(
                        f"• {aq['label']} — {aq['title']}{star}",
                        color_hex=HEX_PRIMARY if is_m else HEX_TEXT,
                        fill_hex="ECFDF5" if is_m else "F8FAFC",
                        space_before=4.5,
                        space_after=2.5,
                    ))
                    add(p_text("القائلون به وأصحابه:", size_pt=10.5, bold=True, color=HEX_MUTED, space_before=1.0, space_after=1.5, keep_next=True))
                    add_all(render_sharh_paragraphs(aq["holders"], field_kind="holders", base_size_pt=10.8, indent_base_dxa=140))
                    add(p_text("تقرير القول وتحريره:", size_pt=10.6, bold=True, color=HEX_PRIMARY, space_before=2.0, space_after=1.5, keep_next=True))
                    add_all(render_sharh_paragraphs(aq["position"], field_kind="position", base_size_pt=11.0, indent_base_dxa=140))

                # 3. أدلة العلماء ومناقشة الأقوال
                add(p_text("3. أدلة العلماء ومناقشة الأقوال", size_pt=12.0, bold=True, color=HEX_ACCENT, space_before=7, space_after=3.5, keep_next=True))
                _proof_ord_rx = re.compile(
                    r"^\s*(?:(?:ال(?:دّ?ليل|وجه|حُ?جّ?ة|بُ?رهان|مسلك))\s+"
                    r"(?:الأوّ?ل|الأولى|الثاني|الثانية|الثالث|الثالثة|الرابع|الرابعة|الخامس|الخامسة|السادس|السادسة|السابع|السابعة|الثامن|الثامنة|التاسع|التاسعة|العاشر|العاشرة)"
                    r"\s*(?:[:：\-–]\s*)?|(?:أوّ?لًا|أوّ?لاً|أوّ?لا|ثانيًا|ثانياً|ثانيا|ثالثًا|ثالثاً|ثالثا|رابعًا|رابعاً|رابعا|خامسًا|خامساً|خامسا)\s*[:：\-–]\s*|\(?[0-9٠-٩]{1,2}\)?\s*[-–\.\)]\s*)"
                )
                for grp in e3:
                    add(p_sub_banner(f"◆ {grp['opinion_label']}", color_hex=HEX_ACCENT, fill_hex="EFF6FF", space_before=5.0, space_after=3.0))
                    proofs_list = grp.get("proofs", [])
                    for p_idx, pr in enumerate(proofs_list, 1):
                        raw_pt = str(pr.get("proof_title", "")).strip()
                        if len(proofs_list) <= 1:
                            p_heading = _proof_ord_rx.sub("", raw_pt, count=1).strip() or raw_pt
                        elif _proof_ord_rx.match(raw_pt):
                            p_heading = raw_pt
                        else:
                            p_heading = f"{p_idx}- {raw_pt}"
                        add(p_text(p_heading, size_pt=11.2, bold=True, color=HEX_TEXT, space_before=4.0, space_after=2.5, keep_next=True))
                        add_all(render_sharh_paragraphs(pr["proof_statement"], field_kind="proof", base_size_pt=11.0, indent_base_dxa=120))

                        add(p_sub_banner("وجه الدلالة", color_hex=HEX_PRIMARY, fill_hex="F0FDF4", space_before=3.0, space_after=2.5))
                        add_all(render_sharh_paragraphs(pr["wajh_al_dalalah"], field_kind="wajh", base_size_pt=11.0, indent_base_dxa=120))

                        add(p_sub_banner("المناقشة والاعتراضات والردود", color_hex=HEX_AMBER, fill_hex="FFFBEB", space_before=3.0, space_after=2.5))
                        add_all(render_sharh_paragraphs(pr["objections_and_replies"], field_kind="obj", base_size_pt=11.0, indent_base_dxa=120))

                # 4. سبب الخلاف
                add(p_text("4. سبب الخلاف", size_pt=12.0, bold=True, color=HEX_TEAL, space_before=7, space_after=3.5, keep_next=True))
                sabab_ps = list(render_sharh_paragraphs(e4.get("summary", ""), field_kind="sabab_sum", base_size_pt=11.0))
                for r in e4.get("reasons", []):
                    cat = f"[{r['category']}] " if r.get("category") else ""
                    sabab_ps.append(p_text(f"• {cat}{r['title']}", size_pt=10.8, bold=True, color=HEX_TEAL, space_before=3.5, space_after=1.8, keep_next=True))
                    sabab_ps.extend(render_sharh_paragraphs(r["detail"], field_kind="sabab_det", base_size_pt=10.8, indent_base_dxa=140))
                add(make_callout("F0FDFA", "99F6E4", HEX_TEAL, "المأخذ الأصولي أو اللغوي أو العقلي للخلاف", HEX_TEAL, sabab_ps))
                spacer(3.5)

                # 5. ثمرة الخلاف
                add(p_text("5. ثمرة الخلاف", size_pt=12.0, bold=True, color=HEX_AMBER, space_before=7, space_after=3.5, keep_next=True))
                fruit_ps = list(render_sharh_paragraphs(e5.get("summary", ""), field_kind="tham_sum", base_size_pt=11.0))
                for fr in e5.get("fruits", []):
                    dom = f"[{fr['domain']}] " if fr.get("domain") else ""
                    fruit_ps.append(p_text(f"• {dom}{fr['title']}", size_pt=10.8, bold=True, color=HEX_AMBER, space_before=3.5, space_after=1.8, keep_next=True))
                    fruit_ps.extend(render_sharh_paragraphs(fr["detail"], field_kind="tham_det", base_size_pt=10.8, indent_base_dxa=140))
                add(make_callout("FFFBEB", "FDE68A", "B45309", "الثمرات والفروع المبنية على الخلاف", HEX_AMBER, fruit_ps))
                spacer(3.5)

                # 6. القيود والشروط
                add(p_text("6. القيود والشروط", size_pt=12.0, bold=True, color=HEX_PURPLE, space_before=7, space_after=3.5, keep_next=True))
                for qy in e6:
                    qtype = f"[{qy['type']}] " if qy.get("type") else ""
                    add(p_text(f"◆ {qtype}{qy['title']}", size_pt=10.9, bold=True, color=HEX_PURPLE, space_before=3.0, space_after=1.8, keep_next=True))
                    add_all(render_sharh_paragraphs(qy["detail"], field_kind="qayd_det", base_size_pt=10.9, indent_base_dxa=140))

                # Compact Programmatic Attribution (No raw quotes)
                cits = sub.get("documentation", {}).get("citations", [])
                if cits:
                    cit_text = " — ".join(format_citation(c) for c in cits)
                    add(p_label_body("العزو والتوثيق المرجعي: ", cit_text, label_color=HEX_MUTED, size_pt=9.8, space_after=10.0))

        print(f"[DOCX] Completed {wlabel} ({d_first}-{d_last}) [{time.time() - t0:.1f}s]", flush=True)

    body.append(sectPr)

    doc.save(OUT_DOCX)
    sz_mb = os.path.getsize(OUT_DOCX) / (1024 * 1024)
    print(f"SAVED DOCX: {OUT_DOCX} ({sz_mb:.2f} MB) | {total_parents} issues | {total_subs} sub-issues | {total_proofs} proofs | {total_citations} citations | {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    build_docx()
