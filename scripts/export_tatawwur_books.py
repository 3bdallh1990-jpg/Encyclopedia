#!/usr/bin/env python3
"""Export all 7 volumes (vol_0 to vol_6) of 'تطور المسائل الأصولية عند الحنابلة'
into publication-grade Arabic PDF (tatawwur_pdf/) and Word DOCX (tatawwur_docx/),
and emit an exact printed page map (page_map_7vols.json) for Volume 8 indexing.

Usage:
  python3 scripts/export_tatawwur_books.py                 # All 7 volumes (parallel)
  python3 scripts/export_tatawwur_books.py --vols 0        # Single volume test
  python3 scripts/export_tatawwur_books.py --workers 4     # Custom worker count
"""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import os
import re
import sys
import time
import weasyprint

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from tatawwur_print_common import (
    DOCX_DIR,
    PDF_DIR,
    REPO_DIR,
    VOL_SPECS,
    DocxBookBuilder,
    build_chicago_bib_html,
    build_cover_html,
    build_running_headers_html,
    esc,
    format_citation_pill_html,
    get_shared_css,
    load_vol_items,
    split_author_death,
    to_ar_num,
)

DEFAULT_PAGE_MAP_PATH = os.path.join(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "e3da3731-b5a1-4c37-b0d6-c74398ee37fd/scratch",
    "page_map_7vols.json",
)

ANALYSIS_AXES = [
    ("tahrir_evolution", "أولاً: تطور تحرير المسألة وصياغتها"),
    ("aqwal_evolution", "ثانياً: تطور الأقوال والروايات والتقاسيم"),
    ("influences", "ثالثاً: المؤثرات الأصولية والعلمية"),
    ("madhhab_stability", "رابعاً: خلاصة استقرار المذهب"),
]


def split_paragraphs(text: str) -> list[str]:
    """Split text on blank lines or single newlines without altering a single character."""
    raw = str(text or "")
    if "\n\n" in raw:
        blocks = [b.strip() for b in raw.split("\n\n") if b.strip()]
    else:
        blocks = [b.strip() for b in raw.split("\n") if b.strip()]
    return blocks or ([raw] if raw else [])


def load_canonical_parent_titles() -> dict[int, str]:
    """Load canonical 150 parent issue titles from index.html::ISSUES."""
    html_path = os.path.join(REPO_DIR, "index.html")
    raw = open(html_path, encoding="utf-8").read()
    m = re.search(r"const\s+ISSUES\s*=\s*", raw)
    if not m:
        return {}
    issues, _ = json.JSONDecoder().raw_decode(raw, m.end())
    return {int(x["id"]): str(x.get("title") or "").strip() for x in issues if "id" in x}


def build_volume_html_and_structure(spec: dict, items: list) -> tuple[str, list]:
    """Build complete A4 wide-margin HTML with Sub-Issue Cards, 4-Column RTL Witness Tables,
    and 4-Axis Evolution Analysis Cards. Returns (html, toc_entries_meta).
    """
    vol_num = spec["vol"]
    canon_parents = load_canonical_parent_titles()
    parents_set = []
    seen_p = set()
    total_entries = 0
    unique_sources = set()
    for it in items:
        pid = int(it["parent_id"])
        if pid not in seen_p:
            seen_p.add(pid)
            parents_set.append(pid)
        for e in it.get("entries") or []:
            total_entries += 1
            unique_sources.add(e.get("source_key"))

    stats_line = (
        f"يشتمل هذا المجلد على {to_ar_num(len(parents_set))} مسألة أم • "
        f"{to_ar_num(len(items))} مسألة جزئية • "
        f"{to_ar_num(total_entries)} نصاً حرفياً موثقاً من {to_ar_num(len(unique_sources))} مصدراً حنبلياً"
    )

    parts = [
        '<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">',
        f"<title>{esc(spec['title'])}</title>",
        f"<style>{get_shared_css()}</style>",
        "</head><body>",
        build_cover_html(spec["title"], spec["subtitle"], stats_line),
        build_running_headers_html(),
    ]

    toc_meta = []

    # Brief editorial preface for the volume
    parts.append(
        f'<div id="sec-preface" class="chapter-banner" data-chap="{esc(spec["vol_label"])}">'
        f'<h1>تصدير {esc(spec["vol_label"])} ومنهج العرض</h1>'
        f'<div class="chapter-sub">{esc(spec["title"])}</div>'
        '</div>'
    )
    toc_meta.append((1, "sec-preface", f"تصدير {spec['vol_label']} ومنهج العرض"))

    parts.append(
        '<p class="body-p">الحمد لله رب العالمين، والصلاة والسلام على نبينا محمد وعلى آله وصحبه أجمعين. '
        'أمّا بعد: فهذا مجلدٌ من مصفوفة «تطور المسائل الأصولية عند الحنابلة» ضمن «موسوعة الأصول الحنبلية»، '
        'رتّبت فيه المسائل الأصولية على ترتيب متن «مختصر التحرير» للإمام تقي الدين ابن النجار الفتوحي (ت ٩٧٢ هـ) '
        'وأقسام الشرح الموحّد للموسوعة.</p>'
    )
    parts.append(
        '<p class="body-p">يسلك العرض في كل مسألة جزئية منهجاً استقرائياً تاريخياً موحّداً: يفتتح ببطاقة المسألة '
        'المشتملة على نص متن الفتوحي وتحرير محل النزاع، ثم يعرض جدولاً زمنياً رباعي الأعمدة يسوق النصوص الحرفية '
        'الموثقة لأئمة المذهب الحنبلي مرتبةً تاريخياً عبر الأطوار الثلاثة — طور التأسيس (من الإمام أحمد إلى ابن عقيل)، '
        'وطور التوسط والتنقيح (من ابن قدامة إلى ابن رجب)، وطور الاستقرار (من ابن اللحام والمرداوي إلى ابن النجار) — '
        'ويُردفها بدراسة رباعية المحاور ترصد تطور التحرير، وتطور الأقوال والروايات، والمؤثرات العلمية، وخلاصة استقرار المذهب.</p>'
    )
    parts.append(
        f'<p class="body-p">ويغطّي هذا المجلد ({esc(spec["subtitle"])})، ويضمّ {to_ar_num(len(parents_set))} مسألة أم، '
        f'تتفرع عنها {to_ar_num(len(items))} مسألة جزئية، موثقةً بـ {to_ar_num(total_entries)} شاهداً نصياً حرفياً '
        f'مستخرجاً من {to_ar_num(len(unique_sources))} مصدراً حنبلياً أصيلاً.</p>'
    )

    current_cat = None
    current_parent = None
    cat_counter = 0

    for it in items:
        sid = str(it["sub_id"])
        sid_ar = to_ar_num(sid)
        pid = int(it["parent_id"])
        cat = str(it.get("category_label") or "").strip()
        raw_pt = str(it.get("parent_title") or "").strip() or canon_parents.get(pid, f"المسألة ({pid})")
        ptitle = to_ar_num(raw_pt)
        stitle = to_ar_num(str(it.get("title") or f"المسألة ({sid})"))
        loc = to_ar_num(str(it.get("mukhtasar_location") or ""))

        if cat != current_cat:
            current_cat = cat
            cat_counter += 1
            cat_id = f"cat-{vol_num}-{cat_counter}"
            chap_hdr = f"{spec['vol_label']} — {cat}"
            parts.append(
                f'<div id="{cat_id}" class="chapter-banner" data-chap="{esc(chap_hdr)}">'
                f'<h1>باب: {esc(cat)}</h1>'
                f'<div class="chapter-sub">{esc(spec["title"])}</div>'
                '</div>'
            )
            toc_meta.append((1, cat_id, f"باب: {cat}"))

        if pid != current_parent:
            current_parent = pid
            par_id = f"par-{pid}"
            parts.append(
                f'<div id="{par_id}" class="parent-heading">'
                f'<h2>{esc(ptitle)}</h2>'
                '</div>'
            )
            toc_meta.append((2, par_id, ptitle))

        sub_anchor = f"sub-{sid}"
        parts.append(f'<section id="{sub_anchor}" class="sub-section">')
        toc_meta.append((3, sub_anchor, stitle))

        # 1. Unified Sub-Issue Top Card (Dark burgundy header + gold badge + location + cream Matn + Mahall al-Niza)
        matn_raw = " ".join(split_paragraphs(it.get("futuhi_matn") or "")).strip()
        if matn_raw and not (matn_raw.startswith("«") and matn_raw.endswith("»")):
            matn_display = f"«{matn_raw}»"
        else:
            matn_display = matn_raw

        mahall_paras = split_paragraphs(it.get("mahall_niza") or "")
        niza_html_parts = []
        for mp_i, mp in enumerate(mahall_paras):
            if mp_i == 0:
                niza_html_parts.append(f'<p><strong>مراد المصنف وتحرير محل النزاع:</strong> {esc(mp)}</p>')
            else:
                niza_html_parts.append(f'<p>{esc(mp)}</p>')

        parts.append('<div class="sub-card">')
        parts.append(
            '<div class="sub-card-hdr">'
            '<div class="sub-card-meta">'
            f'<span class="sub-card-badge">المسألة الجزئية ({esc(sid_ar)})</span>'
            + (f'<span class="sub-card-cat">{esc(cat)}</span>' if cat else '')
            + '</div>'
            f'<h3 class="sub-card-title">{esc(stitle)}</h3>'
            '</div>'
        )
        if loc:
            parts.append(f'<div class="sub-card-loc"><strong>موضع المسألة في مختصر التحرير وشرحه:</strong> {esc(loc)}</div>')
        parts.append(
            '<div class="sub-card-matn">'
            '<p class="sub-card-matn-lbl">نص عبارة ابن النجار الفتوحي (ت ٩٧٢ هـ) في «مختصر التحرير»:</p>'
            f'<p class="sub-card-matn-txt">{esc(matn_display)}</p>'
            '</div>'
        )
        parts.append(f'<div class="sub-card-niza">{"".join(niza_html_parts)}</div>')
        parts.append('</div>')

        # 2. Chronological 4-Column RTL Witness Table (100% width, repeating thead)
        entries = it.get("entries") or []
        parts.append(
            '<table class="witness-table">'
            '<colgroup>'
            '<col style="width:5%;">'
            '<col style="width:17%;">'
            '<col style="width:18%;">'
            '<col style="width:60%;">'
            '</colgroup>'
            '<thead><tr>'
            '<th>م</th>'
            '<th>الإمام وسنة الوفاة</th>'
            '<th>المصدر والتوثيق</th>'
            '<th class="th-text">النص الحنبلي المقابل (كاملاً في محل المسألة)</th>'
            '</tr></thead>'
            '<tbody>'
        )
        for idx_e, e in enumerate(entries, 1):
            sk = str(e.get("source_key") or f"src{idx_e}")
            ent_anchor = f"ent-{sid}-{sk}"
            book = to_ar_num(str(e.get("book") or ""))
            author_name, author_death = split_author_death(str(e.get("author") or ""))
            cit_pill = format_citation_pill_html(str(e.get("citation") or ""))
            raw_vt = str(e.get("verbatim_text") or "")
            vt_paras = "".join(f"<p>{esc(vp)}</p>" for vp in split_paragraphs(raw_vt))
            row_cls = ' class="wt-row-short"' if len(raw_vt) < 700 else ''

            parts.append(
                f'<tr{row_cls}>'
                f'<td id="{ent_anchor}" class="wt-num">{to_ar_num(idx_e)}</td>'
                f'<td class="wt-author">'
                f'<span class="wt-author-name">{esc(author_name)}</span>'
                + (f'<span class="wt-author-death">{esc(author_death)}</span>' if author_death else '')
                + '</td>'
                f'<td class="wt-source">'
                f'<span class="wt-book-name">{esc(book)}</span>'
                f'{cit_pill}'
                '</td>'
                f'<td class="wt-text">{vt_paras}</td>'
                '</tr>'
            )
        parts.append('</tbody></table>')

        # 3. 4-Axis Evolution Analysis Card (100% width, gold-cream callout on Axis 4)
        ana = it.get("analysis") or {}
        ana_anchor = f"ana-{sid}"
        axis_blocks = []
        for ax_key, ax_label in ANALYSIS_AXES:
            ax_val = str(ana.get(ax_key) or "")
            if not ax_val.strip():
                continue
            cls = "axis-block axis-stability" if ax_key == "madhhab_stability" else "axis-block"
            ax_ps = "".join(f"<p>{esc(ap)}</p>" for ap in split_paragraphs(ax_val))
            axis_blocks.append(
                f'<div class="{cls}">'
                f'<p class="axis-title">{esc(ax_label)}</p>'
                f'<div class="axis-body">{ax_ps}</div>'
                '</div>'
            )
        if axis_blocks:
            parts.append(
                f'<div id="{ana_anchor}" class="analysis-card">'
                '<div class="analysis-hdr">دراسة تطور المسألة الأصولية (المحاور الأربعة)</div>'
                f'{"".join(axis_blocks)}'
                '</div>'
            )

        parts.append('</section>')

    # Chicago Style Bibliography
    parts.append(build_chicago_bib_html("sec-bib"))
    toc_meta.append((1, "sec-bib", "ثبت المصادر والمراجع المعتمدة"))

    # Exact 2-pass Table of Contents via WeasyPrint target-counter
    parts.append(
        f'<div id="sec-toc" class="chapter-banner" data-chap="فهرس الموضوعات — {esc(spec["vol_label"])}">'
        '<h1>فهرس الموضوعات</h1>'
        f'<div class="chapter-sub">{esc(spec["title"])}</div>'
        '</div>'
    )
    parts.append('<div class="toc-list">')
    for lvl, anc_id, label in toc_meta:
        parts.append(
            f'<div class="toc-entry toc-lvl{lvl}">'
            f'<span class="toc-txt">{esc(label)}</span>'
            f'<a class="toc-pg" href="#{anc_id}"></a>'
            '</div>'
        )
    parts.append(
        '<div class="toc-entry toc-lvl1">'
        '<span class="toc-txt">فهرس الموضوعات</span>'
        '<a class="toc-pg" href="#sec-toc"></a>'
        '</div>'
    )
    parts.append('</div>')

    parts.append("</body></html>")
    return "\n".join(parts), toc_meta


def build_volume_docx(spec: dict, items: list, anchor_pages: dict, toc_meta: list, out_path: str) -> None:
    """Export matching A4 wide-margin Arabic RTL Word DOCX with Sub-Issue Cards,
    4-Column Chronological Witness Tables (with tblHeader), and 4-Axis Analysis Cards.
    """
    parents_set = {int(it["parent_id"]) for it in items}
    total_entries = sum(len(it.get("entries") or []) for it in items)
    unique_sources = {e.get("source_key") for it in items for e in (it.get("entries") or [])}
    stats_line = (
        f"يشتمل هذا المجلد على {to_ar_num(len(parents_set))} مسألة أم • "
        f"{to_ar_num(len(items))} مسألة جزئية • "
        f"{to_ar_num(total_entries)} نصاً حرفياً موثقاً من {to_ar_num(len(unique_sources))} مصدراً حنبلياً"
    )

    builder = DocxBookBuilder(
        vol_title=spec["title"],
        subtitle=spec["subtitle"],
        stats_line=stats_line,
        running_title=spec["title"],
    )

    # Preface
    builder.add_chapter_heading(
        f"تصدير {spec['vol_label']} ومنهج العرض",
        spec["title"],
        page_break=False,
    )
    builder.add_body_paragraph(
        "الحمد لله رب العالمين، والصلاة والسلام على نبينا محمد وعلى آله وصحبه أجمعين. "
        "أمّا بعد: فهذا مجلدٌ من مصفوفة «تطور المسائل الأصولية عند الحنابلة» ضمن «موسوعة الأصول الحنبلية»، "
        "رتّبت فيه المسائل الأصولية على ترتيب متن «مختصر التحرير» للإمام تقي الدين ابن النجار الفتوحي (ت ٩٧٢ هـ) "
        "وأقسام الشرح الموحّد للموسوعة."
    )
    builder.add_body_paragraph(
        "يسلك العرض في كل مسألة جزئية منهجاً استقرائياً تاريخياً موحّداً: يفتتح ببطاقة المسألة المشتملة على "
        "نص متن الفتوحي وتحرير محل النزاع، ثم يعرض جدولاً زمنياً رباعي الأعمدة يسوق النصوص الحرفية الموثقة "
        "لأئمة المذهب الحنبلي مرتبةً تاريخياً عبر الأطوار الثلاثة، ويُردفها بدراسة رباعية المحاور ترصد "
        "تطور التحرير، وتطور الأقوال والروايات، والمؤثرات العلمية، وخلاصة استقرار المذهب."
    )
    builder.add_body_paragraph(
        f"ويغطّي هذا المجلد ({spec['subtitle']})، ويضمّ {to_ar_num(len(parents_set))} مسألة أم، "
        f"تتفرع عنها {to_ar_num(len(items))} مسألة جزئية، موثقةً بـ {to_ar_num(total_entries)} شاهداً نصياً حرفياً "
        f"مستخرجاً من {to_ar_num(len(unique_sources))} مصدراً حنبلياً أصيلاً."
    )

    canon_parents = load_canonical_parent_titles()
    current_cat = None
    current_parent = None
    for it in items:
        sid = str(it["sub_id"])
        sid_ar = to_ar_num(sid)
        pid = int(it["parent_id"])
        cat = str(it.get("category_label") or "").strip()
        raw_pt = str(it.get("parent_title") or "").strip() or canon_parents.get(pid, f"المسألة ({pid})")
        ptitle = to_ar_num(raw_pt)
        stitle = to_ar_num(str(it.get("title") or f"المسألة ({sid})"))
        loc = to_ar_num(str(it.get("mukhtasar_location") or ""))

        if cat != current_cat:
            current_cat = cat
            builder.add_chapter_heading(f"باب: {cat}", spec["title"], page_break=True)

        if pid != current_parent:
            current_parent = pid
            builder.add_parent_heading(ptitle)

        # 1. Sub-Issue Card
        builder.add_sub_issue_card(
            sid_ar=sid_ar,
            cat=cat,
            title=stitle,
            loc=loc,
            matn_paras=split_paragraphs(it.get("futuhi_matn") or ""),
            mahall_paras=split_paragraphs(it.get("mahall_niza") or ""),
        )

        # 2. 4-Column Chronological RTL Witness Table
        entries = it.get("entries") or []
        rows_data = []
        for idx_e, e in enumerate(entries, 1):
            a_name, a_death = split_author_death(str(e.get("author") or ""))
            rows_data.append({
                "idx_ar": to_ar_num(idx_e),
                "author_name": a_name,
                "author_death": a_death,
                "book": to_ar_num(str(e.get("book") or "")),
                "citation": to_ar_num(str(e.get("citation") or "")),
                "paras": split_paragraphs(e.get("verbatim_text") or ""),
            })
        builder.add_witness_table(rows_data)

        # 3. 4-Axis Evolution Analysis Card
        ana = it.get("analysis") or {}
        axes_items = []
        for ax_key, ax_label in ANALYSIS_AXES:
            ax_val = str(ana.get(ax_key) or "")
            if ax_val.strip():
                axes_items.append((ax_key, ax_label, split_paragraphs(ax_val)))
        builder.add_analysis_card(axes_items)

    builder.add_chicago_bibliography()

    toc_rows = [
        (lvl, label, to_ar_num(anchor_pages.get(anc_id, "")))
        for lvl, anc_id, label in toc_meta
    ]
    toc_rows.append((1, "فهرس الموضوعات", to_ar_num(anchor_pages.get("sec-toc", ""))))
    builder.add_toc_section("فهرس الموضوعات", toc_rows)
    builder.save(out_path)


def export_single_volume(vol_num: int) -> dict:
    """Render one volume to PDF + DOCX and return its exact page map & stats."""
    t0 = time.time()
    spec = next(s for s in VOL_SPECS if s["vol"] == vol_num)
    items = load_vol_items(vol_num)

    html_str, toc_meta = build_volume_html_and_structure(spec, items)

    os.makedirs(PDF_DIR, exist_ok=True)
    os.makedirs(DOCX_DIR, exist_ok=True)
    pdf_path = os.path.join(PDF_DIR, spec["base_name"] + ".pdf")
    docx_path = os.path.join(DOCX_DIR, spec["base_name"] + ".docx")

    # Render PDF with WeasyPrint and extract exact page number of every anchor
    doc = weasyprint.HTML(string=html_str).render()
    total_pages = len(doc.pages)
    anchor_pages = {}
    for pg_idx, page in enumerate(doc.pages, 1):
        for anc in page.anchors.keys():
            if anc not in anchor_pages:
                anchor_pages[anc] = pg_idx

    doc.write_pdf(pdf_path)
    pdf_mb = os.path.getsize(pdf_path) / (1024 * 1024)

    # Build matching DOCX
    build_volume_docx(spec, items, anchor_pages, toc_meta, docx_path)
    docx_mb = os.path.getsize(docx_path) / (1024 * 1024)

    # Assemble structured page map for this volume
    sub_map = {}
    witness_map = {}
    parent_map = {}
    category_map = []

    bib_page = anchor_pages.get("sec-bib", total_pages)
    ordered_sids = [str(it["sub_id"]) for it in items]

    for idx_i, it in enumerate(items):
        sid = str(it["sub_id"])
        pid = str(int(it["parent_id"]))
        start_pg = anchor_pages.get(f"sub-{sid}", 0)
        if idx_i + 1 < len(ordered_sids):
            next_start = anchor_pages.get(f"sub-{ordered_sids[idx_i + 1]}", bib_page)
            end_pg = max(start_pg, next_start)
        else:
            end_pg = max(start_pg, bib_page - 1)

        ana_pg = anchor_pages.get(f"ana-{sid}", start_pg)
        sub_map[sid] = {
            "vol": vol_num,
            "start_page": start_pg,
            "end_page": end_pg,
            "analysis_page": ana_pg,
            "parent_id": int(it["parent_id"]),
            "category_label": it.get("category_label", ""),
            "title": it.get("title", ""),
        }
        if pid not in parent_map:
            parent_map[pid] = {
                "vol": vol_num,
                "start_page": anchor_pages.get(f"par-{pid}", start_pg),
                "end_page": end_pg,
                "title": it.get("parent_title", ""),
                "category_label": it.get("category_label", ""),
            }
        else:
            parent_map[pid]["end_page"] = max(parent_map[pid]["end_page"], end_pg)

        entries = it.get("entries") or []
        for idx_e, e in enumerate(entries):
            sk = str(e.get("source_key") or f"src{idx_e + 1}")
            w_pg = anchor_pages.get(f"ent-{sid}-{sk}", start_pg)
            witness_map[f"{sid}::{sk}"] = {
                "vol": vol_num,
                "page": w_pg,
            }

    # Category ranges
    cat_order = []
    for it in items:
        c = str(it.get("category_label") or "").strip()
        if not cat_order or cat_order[-1] != c:
            cat_order.append(c)
    for c_idx, cname in enumerate(cat_order, 1):
        c_subs = [sub_map[str(it["sub_id"])] for it in items if str(it.get("category_label") or "").strip() == cname]
        category_map.append({
            "vol": vol_num,
            "category": cname,
            "start_page": anchor_pages.get(f"cat-{vol_num}-{c_idx}", c_subs[0]["start_page"]),
            "end_page": max(s["end_page"] for s in c_subs),
            "sub_count": len(c_subs),
        })

    elapsed = time.time() - t0
    return {
        "vol": vol_num,
        "key": spec["key"],
        "title": spec["title"],
        "pdf_path": pdf_path,
        "docx_path": docx_path,
        "total_pages": total_pages,
        "pdf_mb": round(pdf_mb, 2),
        "docx_mb": round(docx_mb, 2),
        "sub_count": len(items),
        "witness_count": len(witness_map),
        "elapsed_sec": round(elapsed, 1),
        "subs": sub_map,
        "witnesses": witness_map,
        "parents": parent_map,
        "categories": category_map,
    }


def extract_map_from_pdfs(target_vols: list[int]) -> dict:
    """Extract 100% exact page map directly from WeasyPrint PDF named destinations using pypdf."""
    import pypdf

    merged_map = {"volumes": {}, "subs": {}, "witnesses": {}, "parents": {}, "categories": []}
    for vol_num in target_vols:
        spec = next(s for s in VOL_SPECS if s["vol"] == vol_num)
        items = load_vol_items(vol_num)
        pdf_path = os.path.join(PDF_DIR, spec["base_name"] + ".pdf")
        docx_path = os.path.join(DOCX_DIR, spec["base_name"] + ".docx")
        reader = pypdf.PdfReader(pdf_path)
        total_pages = len(reader.pages)
        anchor_pages = {}
        for k, dest in reader.named_destinations.items():
            name = str(k).lstrip("/")
            pg = reader.get_destination_page_number(dest)
            if pg is not None:
                anchor_pages[name] = pg + 1

        pdf_mb = round(os.path.getsize(pdf_path) / (1024 * 1024), 2)
        docx_mb = round(os.path.getsize(docx_path) / (1024 * 1024), 2) if os.path.exists(docx_path) else 0.0
        bib_page = anchor_pages.get("sec-bib", total_pages)
        ordered_sids = [str(it["sub_id"]) for it in items]

        sub_map, witness_map, parent_map = {}, {}, {}
        for idx_i, it in enumerate(items):
            sid = str(it["sub_id"])
            pid = str(int(it["parent_id"]))
            start_pg = anchor_pages.get(f"sub-{sid}", 1)
            end_pg = max(start_pg, anchor_pages.get(f"sub-{ordered_sids[idx_i + 1]}", bib_page)) if idx_i + 1 < len(ordered_sids) else max(start_pg, bib_page - 1)
            ana_pg = anchor_pages.get(f"ana-{sid}", start_pg)
            sub_map[sid] = {
                "vol": vol_num,
                "start_page": start_pg,
                "end_page": end_pg,
                "analysis_page": ana_pg,
                "parent_id": int(it["parent_id"]),
                "category_label": it.get("category_label", ""),
                "title": it.get("title", ""),
            }
            if pid not in parent_map:
                parent_map[pid] = {
                    "vol": vol_num,
                    "start_page": anchor_pages.get(f"par-{pid}", start_pg),
                    "end_page": end_pg,
                    "title": it.get("parent_title", ""),
                    "category_label": it.get("category_label", ""),
                }
            else:
                parent_map[pid]["end_page"] = max(parent_map[pid]["end_page"], end_pg)
            for idx_e, e in enumerate(it.get("entries") or []):
                sk = str(e.get("source_key") or f"src{idx_e + 1}")
                witness_map[f"{sid}::{sk}"] = {"vol": vol_num, "page": anchor_pages.get(f"ent-{sid}-{sk}", start_pg)}

        cat_order = []
        for it in items:
            c = str(it.get("category_label") or "").strip()
            if not cat_order or cat_order[-1] != c:
                cat_order.append(c)
        for c_idx, cname in enumerate(cat_order, 1):
            c_subs = [sub_map[str(it["sub_id"])] for it in items if str(it.get("category_label") or "").strip() == cname]
            merged_map["categories"].append({
                "vol": vol_num,
                "category": cname,
                "start_page": anchor_pages.get(f"cat-{vol_num}-{c_idx}", c_subs[0]["start_page"]),
                "end_page": max(s["end_page"] for s in c_subs),
                "sub_count": len(c_subs),
            })

        merged_map["volumes"][str(vol_num)] = {
            "vol": vol_num,
            "key": spec["key"],
            "title": spec["title"],
            "total_pages": total_pages,
            "pdf_mb": pdf_mb,
            "docx_mb": docx_mb,
            "sub_count": len(items),
            "witness_count": len(witness_map),
        }
        merged_map["subs"].update(sub_map)
        merged_map["witnesses"].update(witness_map)
        merged_map["parents"].update(parent_map)
        print(f"  [extract vol_{vol_num}] {total_pages} pages | PDF {pdf_mb} MB | DOCX {docx_mb} MB | {len(sub_map)} subs | {len(witness_map)} witnesses", flush=True)

    merged_map["categories"].sort(key=lambda c: (c["vol"], c["start_page"]))
    return merged_map


def split_volume_for_print(vol_num: int, max_pages: int = 700) -> list[dict]:
    """Split a large volume cleanly at parent-issue boundaries for commercial print binding
    into tatawwur_pdf/print_split/ when its interior page count exceeds max_pages.
    """
    spec = next(s for s in VOL_SPECS if s["vol"] == vol_num)
    items = load_vol_items(vol_num)
    # Group items by parent_id while preserving order
    parent_groups = []
    cur_pid = None
    for it in items:
        pid = int(it["parent_id"])
        if pid != cur_pid:
            cur_pid = pid
            parent_groups.append([it])
        else:
            parent_groups[-1].append(it)

    # Estimate character weight per parent group to balance splits evenly
    weights = [
        sum(
            len(str(x.get("futuhi_matn") or ""))
            + len(str(x.get("mahall_niza") or ""))
            + sum(len(str(e.get("verbatim_text") or "")) for e in (x.get("entries") or []))
            + sum(len(str(v or "")) for v in (x.get("analysis") or {}).values())
            for x in grp
        )
        for grp in parent_groups
    ]
    total_w = sum(weights) or 1
    # Check full PDF page count if present
    full_pdf = os.path.join(PDF_DIR, spec["base_name"] + ".pdf")
    if os.path.exists(full_pdf):
        import pypdf
        est_pages = len(pypdf.PdfReader(full_pdf).pages)
    else:
        est_pages = max(1, total_w // 2800)

    n_parts = max(1, (est_pages + max_pages - 1) // max_pages)
    if n_parts <= 1:
        return []

    target_w = total_w / n_parts
    buckets = [[] for _ in range(n_parts)]
    cur_b = 0
    acc_w = 0.0
    for grp, w in zip(parent_groups, weights):
        if cur_b + 1 < n_parts and buckets[cur_b] and (acc_w + w * 0.5) > target_w:
            cur_b += 1
            acc_w = 0.0
        buckets[cur_b].extend(grp)
        acc_w += w

    out_dir = os.path.join(PDF_DIR, "print_split")
    os.makedirs(out_dir, exist_ok=True)
    ord_ar = ["الأول", "الثاني", "الثالث", "الرابع"]
    parts_meta = []
    for pi, b_items in enumerate(buckets):
        if not b_items:
            continue
        p_lbl = ord_ar[pi] if pi < len(ord_ar) else str(pi + 1)
        p_spec = dict(spec)
        p_spec["title"] = f"{spec['title']} — القسم {p_lbl}"
        p_spec["vol_label"] = f"{spec['vol_label']} (القسم {p_lbl})"
        html_s, _ = build_volume_html_and_structure(p_spec, b_items)
        doc = weasyprint.HTML(string=html_s).render()
        out_pdf = os.path.join(out_dir, f"{spec['base_name']}_القسم_{p_lbl}.pdf")
        doc.write_pdf(out_pdf)
        parts_meta.append({
            "vol": vol_num,
            "part": pi + 1,
            "path": out_pdf,
            "pages": len(doc.pages),
            "subs": len(b_items),
        })
        print(f"  [split vol_{vol_num} part {pi+1}/{len(buckets)}] {len(doc.pages)} pages | {len(b_items)} subs -> {os.path.basename(out_pdf)}", flush=True)
    return parts_meta


def main() -> int:
    parser = argparse.ArgumentParser(description="Export Tatawwur Volumes 0-6 to PDF and Word DOCX (A4 Tabular Layout).")
    parser.add_argument("--vols", nargs="*", type=int, help="Optional subset of volume numbers (0..6)")
    parser.add_argument("--workers", type=int, default=4, help="Number of parallel workers (default: 4)")
    parser.add_argument("--page-map", default=DEFAULT_PAGE_MAP_PATH, help="Output JSON path for exact page map")
    parser.add_argument("--extract-map-only", action="store_true", help="Rebuild page map from existing PDFs via named destinations")
    parser.add_argument("--split-for-print", action="store_true", help="Also emit balanced commercial-print split PDFs for volumes exceeding --max-print-pages")
    parser.add_argument("--max-print-pages", type=int, default=700, help="Page threshold per print-split part (default: 700)")
    args = parser.parse_args()

    target_vols = args.vols if args.vols else [s["vol"] for s in VOL_SPECS]
    if args.extract_map_only:
        merged_map = extract_map_from_pdfs(target_vols)
        os.makedirs(os.path.dirname(args.page_map), exist_ok=True)
        with open(args.page_map, "w", encoding="utf-8") as f:
            json.dump(merged_map, f, ensure_ascii=False, indent=1)
        print(f"\nEXTRACTED exact page map to {args.page_map} ({len(merged_map['subs'])} subs, {len(merged_map['witnesses'])} witnesses).")
        return 0

    print(f"Exporting volumes {target_vols} with {args.workers} workers...", flush=True)

    # Load existing page map if running a partial subset
    merged_map = {"volumes": {}, "subs": {}, "witnesses": {}, "parents": {}, "categories": []}
    if args.vols and os.path.exists(args.page_map):
        try:
            merged_map = json.load(open(args.page_map, encoding="utf-8"))
        except Exception:
            pass

    results = []
    if len(target_vols) == 1 or args.workers <= 1:
        for vn in target_vols:
            res = export_single_volume(vn)
            results.append(res)
            print(
                f"  [vol_{vn}] {res['total_pages']} pages | PDF {res['pdf_mb']} MB | "
                f"DOCX {res['docx_mb']} MB | {res['sub_count']} subs | "
                f"{res['witness_count']} witnesses | {res['elapsed_sec']}s",
                flush=True,
            )
    else:
        with ProcessPoolExecutor(max_workers=min(args.workers, len(target_vols))) as ex:
            futs = {ex.submit(export_single_volume, vn): vn for vn in target_vols}
            for fut in as_completed(futs):
                res = fut.result()
                results.append(res)
                print(
                    f"  [vol_{res['vol']}] {res['total_pages']} pages | PDF {res['pdf_mb']} MB | "
                    f"DOCX {res['docx_mb']} MB | {res['sub_count']} subs | "
                    f"{res['witness_count']} witnesses | {res['elapsed_sec']}s",
                    flush=True,
                )

    results.sort(key=lambda r: r["vol"])
    if not args.vols:
        merged_map = {"volumes": {}, "subs": {}, "witnesses": {}, "parents": {}, "categories": []}

    for r in results:
        vstr = str(r["vol"])
        merged_map["volumes"][vstr] = {
            "vol": r["vol"],
            "key": r["key"],
            "title": r["title"],
            "total_pages": r["total_pages"],
            "pdf_mb": r["pdf_mb"],
            "docx_mb": r["docx_mb"],
            "sub_count": r["sub_count"],
            "witness_count": r["witness_count"],
        }
        merged_map["subs"].update(r["subs"])
        merged_map["witnesses"].update(r["witnesses"])
        merged_map["parents"].update(r["parents"])
        # Replace categories for this volume
        merged_map["categories"] = [
            c for c in merged_map.get("categories", []) if c.get("vol") != r["vol"]
        ] + r["categories"]

    merged_map["categories"].sort(key=lambda c: (c["vol"], c["start_page"]))
    os.makedirs(os.path.dirname(args.page_map), exist_ok=True)
    with open(args.page_map, "w", encoding="utf-8") as f:
        json.dump(merged_map, f, ensure_ascii=False, indent=1)

    if args.split_for_print:
        print(f"\nGenerating commercial-print splits (threshold={args.max_print_pages} pages)...", flush=True)
        for vn in target_vols:
            split_volume_for_print(vn, max_pages=args.max_print_pages)

    print(
        f"\nDONE! Saved exact page map to {args.page_map} "
        f"({len(merged_map['subs'])} subs, {len(merged_map['witnesses'])} witnesses).",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
