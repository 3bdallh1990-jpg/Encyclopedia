#!/usr/bin/env python3
"""Export 'تطور المسائل الأصولية عند الحنابلة' on the pure [1]–[810] + intro + outro taxonomy
into balanced publication-grade A4 Arabic PDFs (tatawwur_pdf/) ONLY (never touches tatawwur_docx/).

Reads:
  - data/tatawwur_810/manifest.js & book_01.js..book_12.js

Outputs:
  - tatawwur_pdf/*.pdf (balanced content volumes 1..K)
  - data/tatawwur_810/printed_volumes_plan.json (canonical metadata for vols 1..K+1)
  - data/tatawwur/printed_volumes_plan.json (synced copy for generate_tatawwur_covers.py)
  - scripts/migration_audit/tatawwur_print_work/page_map_810.json (exact printed page map for final Index volume)
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import glob
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import weasyprint

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from tatawwur_print_common import (
    PDF_DIR,
    REPO_DIR,
    ar_vol_ordinal,
    build_chicago_bib_html,
    build_cover_html,
    build_project_intro_html,
    build_running_headers_html,
    build_volume_intro_html,
    esc,
    esc_with_quran,
    format_citation_pill_html,
    get_shared_css,
    split_author_death,
    to_ar_num,
)

DATA_810_DIR = os.path.join(REPO_DIR, "data", "tatawwur_810")
ISSUE_GROUPS_MAP_PATH = os.path.join(REPO_DIR, "data", "issue_groups_map.json")
WORK_DIR = os.path.join(REPO_DIR, "scripts", "migration_audit", "tatawwur_print_work")
PLAN_810_PATH = os.path.join(DATA_810_DIR, "printed_volumes_plan.json")
PLAN_LEGACY_PATH = os.path.join(REPO_DIR, "data", "tatawwur", "printed_volumes_plan.json")
DEFAULT_PAGE_MAP_PATH = os.path.join(WORK_DIR, "page_map_810.json")

AXIS_ORDINALS_AR = {
    1: "الأول",
    2: "الثاني",
    3: "الثالث",
    4: "الرابع",
    5: "الخامس",
    6: "السادس",
    7: "السابع",
    8: "الثامن",
    9: "التاسع",
    10: "العاشر",
    11: "الحادي عشر",
    12: "الثاني عشر",
}


def ar_axis_ordinal(n: int) -> str:
    return AXIS_ORDINALS_AR.get(int(n), to_ar_num(n))


def ar_axes_count_label(n: int, genitive: bool = False) -> str:
    n = int(n)
    if n == 1:
        return "محور واحد"
    if n == 2:
        return "محورين" if genitive else "محوران"
    if 3 <= n <= 10:
        return f"{to_ar_num(n)} محاور"
    return f"{to_ar_num(n)} محوراً"


def load_active_issue_groups() -> tuple[dict[str, dict], dict[str, tuple[dict, dict | None]]]:
    """Load active unified issue groups from data/issue_groups_map.json.
    Returns (groups_by_primary_key, member_to_group_axis).
    """
    if not os.path.exists(ISSUE_GROUPS_MAP_PATH):
        return {}, {}
    raw = json.load(open(ISSUE_GROUPS_MAP_PATH, encoding="utf-8"))
    by_primary: dict[str, dict] = {}
    member_lookup: dict[str, tuple[dict, dict | None]] = {}
    for g in raw.get("groups") or []:
        if g.get("status") != "active":
            continue
        pk = str(g["primary_key"])
        by_primary[pk] = g
        axis_by_issue: dict[int, dict] = {}
        for ax in g.get("axes") or []:
            for num in ax.get("issues") or []:
                axis_by_issue[int(num)] = ax
        for num in g.get("issue_numbers") or []:
            member_lookup[str(num)] = (g, axis_by_issue.get(int(num)))
    return by_primary, member_lookup


ANALYSIS_AXES = [
    ("tahrir_evolution", "أولاً: تطور تحرير المسألة وصياغتها"),
    ("aqwal_evolution", "ثانياً: تطور الأقوال والروايات والتقاسيم"),
    ("influences", "ثالثاً: المؤثرات الأصولية والعلمية"),
    ("madhhab_stability", "رابعاً: خلاصة استقرار المذهب"),
]

EXTRA_810_CSS = """
.chapter-banner { bookmark-level: 1; }
.parent-heading { bookmark-level: 2; }
.sub-card-title { bookmark-level: 3; }

.sub-card-pending {
  border: 1px solid #C59B27;
  border-right: 4px solid #800020;
  background: #FCF9F2;
  border-radius: 5px;
  padding: 9px 12px;
  margin: 8px 0 12px 0;
  page-break-inside: avoid;
}
.sub-card-pending-hdr {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 5px;
}
.sub-card-pending .sub-card-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: nowrap;
}
.sub-card-pending .sub-card-badge,
.sub-card-pending .page-pill,
.sub-card-pending .pending-pill {
  white-space: nowrap;
}
.sub-card-pending .sub-card-title {
  color: #5E1120 !important;
  font-size: 13pt;
  font-weight: 700;
  margin: 4px 0 3px 0;
  line-height: 1.5;
}
.pending-pill {
  display: inline-block;
  padding: 1px 8px;
  border-radius: 3px;
  font-size: 9.5pt;
  font-weight: 700;
  color: #7A4B00;
  background: #FBF0D9;
  border: 0.6pt solid #D4A94E;
}
.covers-pill {
  display: inline-block;
  padding: 1px 7px;
  border-radius: 3px;
  font-size: 9pt;
  font-weight: 700;
  color: #5E1120;
  background: #F8ECEE;
  border: 0.6pt solid #C99AA4;
}
.group-pill {
  display: inline-block;
  padding: 1px 8px;
  border-radius: 3px;
  font-size: 9pt;
  font-weight: 700;
  color: #5E1120;
  background: #FBF3E4;
  border: 0.7pt solid #C59B27;
}
.page-pill {
  display: inline-block;
  padding: 1px 6px;
  border-radius: 3px;
  font-size: 9pt;
  color: #4A4A4A;
  background: #F4EFE6;
  border: 0.5pt solid #D5C8B3;
}
.group-axis-banner {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
  background: #FAF3E8;
  border: 0.7pt solid #D4B886;
  border-right: 3.5pt solid #800020;
  border-radius: 4px;
  padding: 5px 10px;
  margin: 10px 0 4px 0;
  page-break-after: avoid;
  break-after: avoid;
}
.group-axis-title {
  font-size: 11.5pt;
  font-weight: 700;
  color: #5E1120;
  line-height: 1.5;
}
.group-axis-count {
  font-size: 9pt;
  font-weight: 700;
  color: #6B5335;
  white-space: nowrap;
}
.matn-axis-hdr {
  font-size: 10.5pt;
  font-weight: 700;
  color: #800020;
  margin: 6px 0 2px 0;
  padding-top: 3px;
  border-top: 0.4pt dashed #D8C7AE;
  text-indent: 0 !important;
}
.matn-axis-hdr:first-of-type {
  border-top: none;
  padding-top: 0;
}
.analysis-axis-subhdr {
  font-size: 11.2pt;
  font-weight: 700;
  color: #5E1120;
  margin: 7px 0 2px 0;
  padding: 2px 7px;
  border-right: 2.5pt solid #C59B27;
  background: #FBF7EF;
  text-indent: 0 !important;
  page-break-after: avoid;
  break-after: avoid;
}
.linked-ref-box {
  border: 0.8pt solid #C9A66B;
  border-right: 3.5pt solid #800020;
  background: #FAF6EE;
  border-radius: 4px;
  padding: 8px 11px;
  margin: 7px 0 11px 0;
  font-size: 11.5pt;
  line-height: 1.75;
  color: #2B2420;
  page-break-inside: avoid;
}
.linked-ref-box strong {
  color: #800020;
}
"""


def get_810_css() -> str:
    return get_shared_css() + "\n" + EXTRA_810_CSS


def split_paragraphs(text: str) -> list[str]:
    raw = str(text or "")
    if "\n\n" in raw:
        blocks = [b.strip() for b in raw.split("\n\n") if b.strip()]
    else:
        blocks = [b.strip() for b in raw.split("\n") if b.strip()]
    return blocks or ([raw] if raw else [])


def load_tatawwur_810_all() -> tuple[dict, list[dict]]:
    """Load manifest and all 812 records (intro + [1]..[810] + outro) from data/tatawwur_810/."""
    m_raw = Path(DATA_810_DIR, "manifest.js").read_text(encoding="utf-8")
    m_match = re.search(r"window\.TATAWWUR_810_MANIFEST\s*=\s*", m_raw)
    if not m_match:
        raise RuntimeError("Could not parse window.TATAWWUR_810_MANIFEST")
    manifest, _ = json.JSONDecoder().raw_decode(m_raw, m_match.end())

    items: list[dict] = []
    for bi in range(1, 13):
        p = Path(DATA_810_DIR, f"book_{bi:02d}.js")
        raw = p.read_text(encoding="utf-8")
        bm = re.search(r"\}\)\((\[.*\])\);\s*$", raw, re.S)
        if not bm:
            raise RuntimeError(f"Could not parse {p}")
        items.extend(json.loads(bm.group(1)))
    return manifest, items


def format_pages_ar(pages: list[int]) -> str:
    if not pages:
        return ""
    if len(pages) == 1:
        return f"ص {to_ar_num(pages[0])}"
    return f"ص {to_ar_num(pages[0])}–{to_ar_num(pages[-1])}"


def is_primary_group_item(it: dict) -> bool:
    return bool(it.get("group_id") and it.get("axes") and not it.get("merged_into"))


def format_key_badge_ar(it: dict) -> str:
    if it["kind"] == "intro":
        return "مقدمة المتن"
    if it["kind"] == "outro":
        return "خاتمة الكتاب"
    if is_primary_group_item(it) and it.get("display_range"):
        return f"المسائل {to_ar_num(it['display_range'])}"
    return f"المسألة [{to_ar_num(it['issue_number'])}]"


def format_key_short_ar(it: dict) -> str:
    if it["kind"] == "intro":
        return "مقدمة المتن"
    if it["kind"] == "outro":
        return "خاتمة الكتاب"
    if is_primary_group_item(it) and it.get("display_range"):
        return to_ar_num(it["display_range"])
    return f"[{to_ar_num(it['issue_number'])}]"


def format_covers_ar(nums: list[int]) -> str:
    if not nums or len(nums) <= 1:
        return ""
    s = sorted(nums)
    if s[-1] - s[0] + 1 == len(s):
        return f"يشمل المسائل [{to_ar_num(s[0])}]–[{to_ar_num(s[-1])}]"
    return "يشمل المسائل " + "، ".join(f"[{to_ar_num(n)}]" for n in s)


def _format_witness_table_html(key: str, indexed_entries: list[tuple[int, dict]]) -> str:
    """Render chronological 4-column RTL witness table for a list of (global_idx_1based, entry) pairs."""
    if not indexed_entries:
        return ""
    rows = [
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
    ]
    for idx_e, e in indexed_entries:
        sk = str(e.get("source_key") or f"src{idx_e}")
        ent_anchor = f"ent-{key}-{idx_e}-{sk}"
        book = to_ar_num(str(e.get("book") or ""))
        author_name, author_death = split_author_death(str(e.get("author") or ""))
        cit_pill = format_citation_pill_html(str(e.get("citation") or ""))
        raw_vt = str(e.get("verbatim_text") or "")
        vt_paras = "".join(f"<p>{esc_with_quran(vp)}</p>" for vp in split_paragraphs(raw_vt))
        row_cls = ' class="wt-row-short"' if len(raw_vt) < 700 else ''

        rows.append(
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
    rows.append('</tbody></table>')
    return "".join(rows)


def _format_ref_target_label(
    ref_obj: dict,
    member_lookup: dict[str, tuple[dict, dict | None]] | None = None,
) -> str:
    """Resolve linked_witness_refs / shared_analysis_ref target cleanly against active unified groups."""
    pkey = str(ref_obj.get("primary_key") or ref_obj.get("primary_issue_number") or "").strip()
    if member_lookup and pkey in member_lookup:
        grp, ax = member_lookup[pkey]
        dr = to_ar_num(grp["display_range"])
        gt = to_ar_num(str(grp.get("title") or ""))
        # If reference already specified primary_axis_index, honor it; else use member's axis
        ax_idx = ref_obj.get("primary_axis_index")
        ax_title = str(ref_obj.get("primary_axis_title") or "").strip()
        if ax_idx and not ax_title:
            for a in grp.get("axes") or []:
                if int(a["axis_index"]) == int(ax_idx):
                    ax_title = str(a.get("title") or "")
                    break
        elif not ax_idx and ax is not None:
            ax_idx = ax.get("axis_index")
            ax_title = str(ax.get("title") or "")
        if ax_idx and ax_title:
            return f"المسائل {dr}: {gt} — المحور {ar_axis_ordinal(int(ax_idx))}: {to_ar_num(ax_title)}"
        return f"المسائل {dr}: {gt}"

    raw_num = str(ref_obj.get("primary_issue_number") or pkey).strip()
    pk_ar = to_ar_num(raw_num)
    pt = to_ar_num(str(ref_obj.get("primary_title") or ""))
    noun = "المسائل" if ("–" in pk_ar or "-" in pk_ar) else "المسألة"
    bracketed = pk_ar if pk_ar.startswith("[") else f"[{pk_ar}]"
    return f"{noun} {bracketed}: {pt}" if pt else f"{noun} {bracketed}"


def _render_matn_body_html(matn_text: str, is_group: bool) -> str:
    """Render futuhi_matn cleanly; for unified groups, format 【المحور ...】 headings elegantly."""
    raw = str(matn_text or "").strip()
    if not raw:
        return ""
    if is_group and "【" in raw:
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        out: list[str] = []
        for ln in lines:
            m = re.match(r"^【(.+)】$", ln)
            if m:
                out.append(f'<p class="matn-axis-hdr">{esc(to_ar_num(m.group(1).strip()))}</p>')
            else:
                out.append(f'<p class="sub-card-matn-txt">{esc_with_quran(to_ar_num(ln))}</p>')
        return "".join(out)
    matn_flat = " ".join(split_paragraphs(raw)).strip()
    if matn_flat and not (matn_flat.startswith("«") and matn_flat.endswith("»")):
        matn_flat = f"«{matn_flat}»"
    return f'<p class="sub-card-matn-txt">{esc_with_quran(matn_flat)}</p>'


def _render_issue_html(
    it: dict,
    member_lookup: dict[str, tuple[dict, dict | None]] | None = None,
) -> str:
    """Render one canonical record (intro / unified group / independent issue / outro) to publication-grade HTML."""
    key = str(it["key"])
    is_group = is_primary_group_item(it)
    badge_ar = format_key_badge_ar(it)
    short_ar = format_key_short_ar(it)
    title_ar = to_ar_num(str(it.get("title") or badge_ar))
    bm_title = f"{short_ar} {title_ar}" if it["kind"] == "issue" else title_ar
    chap_ar = to_ar_num(str(it.get("chapter_title") or ""))
    pages_ar = format_pages_ar(it.get("printed_pages") or [])
    matn_html = _render_matn_body_html(it.get("futuhi_matn") or "", is_group=is_group)

    # Pending issue (170 issues without historical witnesses yet)
    if it.get("status") == "pending":
        marginal = to_ar_num(str(it.get("mutairi_marginal_title") or "").strip())
        parts = [
            f'<section id="iss-{key}" class="sub-section">',
            '<div class="sub-card-pending">',
            '<div class="sub-card-pending-hdr">',
            '<div class="sub-card-meta">'
            f'<span class="sub-card-badge">{esc(badge_ar)}</span>'
            + (f'<span class="page-pill">{esc(pages_ar)}</span>' if pages_ar else '')
            + '</div>'
            '<span class="pending-pill">بانتظار استكمال شواهد التطور والتحليل</span>'
            '</div>',
            f'<h3 class="sub-card-title">{esc(bm_title)}</h3>',
            (f'<div style="font-size:10pt;color:#5A4B3C;margin-bottom:4px;"><strong>العنوان الجانبي:</strong> {esc(marginal)}</div>' if marginal and marginal != title_ar else ''),
            '<div class="sub-card-matn" style="margin-top:5px;">'
            '<p class="sub-card-matn-lbl">نص عبارة ابن النجار الفتوحي (ت ٩٧٢ هـ) في «مختصر التحرير»:</p>'
            f'{matn_html}'
            '</div>',
            '</div>',
            '</section>',
        ]
        return "\n".join(p for p in parts if p)

    # Covered issue (intro, outro, unified group, or independent covered issue)
    parts = [f'<section id="iss-{key}" class="sub-section">']
    entries = it.get("entries") or []
    axes = it.get("axes") or []
    covers_lbl = "" if is_group else format_covers_ar(it.get("covers_issues") or [])
    group_pill = (
        f"مسألة موحّدة • {ar_axes_count_label(len(axes))} • {to_ar_num(len(entries))} شاهداً"
        if is_group
        else ""
    )
    loc = to_ar_num(str(it.get("mukhtasar_location") or ""))

    parts.append('<div class="sub-card">')
    parts.append(
        '<div class="sub-card-hdr">'
        '<div class="sub-card-meta">'
        f'<span class="sub-card-badge">{esc(badge_ar)}</span>'
        + (f'<span class="page-pill">{esc(pages_ar)}</span>' if pages_ar else '')
        + (f'<span class="group-pill">{esc(group_pill)}</span>' if group_pill else '')
        + (f'<span class="covers-pill">{esc(covers_lbl)}</span>' if covers_lbl else '')
        + (f'<span class="sub-card-cat">{esc(chap_ar)}</span>' if chap_ar else '')
        + '</div>'
        f'<h3 class="sub-card-title">{esc(bm_title)}</h3>'
        '</div>'
    )
    if loc:
        parts.append(f'<div class="sub-card-loc"><strong>الموضع من المتن:</strong> {esc(loc)}</div>')
    if matn_html:
        parts.append(
            '<div class="sub-card-matn">'
            '<p class="sub-card-matn-lbl">نص عبارة ابن النجار الفتوحي (ت ٩٧٢ هـ) في «مختصر التحرير»:</p>'
            f'{matn_html}'
            '</div>'
        )

    mahall_paras = split_paragraphs(it.get("mahall_niza") or "")
    if mahall_paras:
        niza_html = []
        for mp_i, mp in enumerate(mahall_paras):
            mp_ar = to_ar_num(mp)
            m_ax = re.match(r"^[•\-]\s*(المحور\s+[^:]+:)\s*(.*)$", mp_ar)
            if mp_i == 0 and not m_ax:
                niza_html.append(f'<p><strong>مراد المصنف وتحرير محل النزاع:</strong> {esc_with_quran(mp_ar)}</p>')
            elif m_ax:
                if mp_i == 0:
                    niza_html.append('<p style="page-break-after:avoid;break-after:avoid;"><strong>مراد المصنف وتحرير محل النزاع:</strong></p>')
                niza_html.append(f'<p>• <strong>{esc(m_ax.group(1))}</strong> {esc_with_quran(m_ax.group(2))}</p>')
            else:
                niza_html.append(f'<p>{esc_with_quran(mp_ar)}</p>')
        parts.append(f'<div class="sub-card-niza">{"".join(niza_html)}</div>')
    parts.append('</div>')

    # Chronological 4-Column RTL Witness Table (divided by axes for unified groups)
    if entries:
        if is_group and axes:
            by_axis: dict[int, list[tuple[int, dict]]] = {}
            unassigned: list[tuple[int, dict]] = []
            valid_axis_ids = {int(ax["axis_index"]) for ax in axes}
            for idx_e, e in enumerate(entries, 1):
                ax_i = e.get("axis_index")
                if ax_i is not None and int(ax_i) in valid_axis_ids:
                    by_axis.setdefault(int(ax_i), []).append((idx_e, e))
                else:
                    unassigned.append((idx_e, e))
            for ax in axes:
                ax_idx = int(ax["axis_index"])
                ax_entries = by_axis.get(ax_idx, [])
                ax_range = to_ar_num(str(ax.get("range_label") or ""))
                ax_title = to_ar_num(str(ax.get("title") or ""))
                ax_hdr = f"المحور {ar_axis_ordinal(ax_idx)}" + (f" ({ax_range})" if ax_range else "") + (f": {ax_title}" if ax_title else "")
                parts.append(
                    f'<div id="iss-{key}-ax-{ax_idx}" class="group-axis-banner">'
                    f'<span class="group-axis-title">{esc(ax_hdr)}</span>'
                    f'<span class="group-axis-count">{to_ar_num(len(ax_entries))} شاهداً</span>'
                    '</div>'
                )
                if ax_entries:
                    parts.append(_format_witness_table_html(key, ax_entries))
            if unassigned:
                parts.append(_format_witness_table_html(key, unassigned))
        else:
            parts.append(_format_witness_table_html(key, list(enumerate(entries, 1))))

    # Lightweight scholarly cross-reference box for indivisible shared passages
    linked_refs = it.get("linked_witness_refs") or []
    if linked_refs:
        ref_lines = []
        for lr in linked_refs:
            target_lbl = _format_ref_target_label(lr, member_lookup)
            cnt = to_ar_num(lr.get("count") or 0)
            books_sample = "، ".join(to_ar_num(b) for b in (lr.get("books") or [])[:6])
            more_cnt = max(0, len(lr.get("books") or []) - 6)
            more_str = f" وغيرها ({to_ar_num(more_cnt)} مصادر أخرى)" if more_cnt else ""
            ref_lines.append(
                f'<div><strong>إحالة إلى الشواهد التراثية المتصلة:</strong> '
                f'تُراجع الشواهد النصية المتصلة بهذه المسألة ({esc(cnt)} شاهداً) بتمامها بلا بتر في '
                f'<strong>{esc(target_lbl)}</strong>'
                + (f' — ومن مصادرها: {esc(books_sample)}{esc(more_str)}.' if books_sample else '.')
                + '</div>'
            )
        parts.append(f'<div class="linked-ref-box">{"".join(ref_lines)}</div>')

    # 4-Axis Evolution Analysis Card (or shared analysis reference)
    ana = it.get("analysis") or {}
    ana_anchor = f"ana-{key}"
    axis_blocks = []
    for ax_key, ax_label in ANALYSIS_AXES:
        ax_val = str(ana.get(ax_key) or "")
        if not ax_val.strip():
            continue
        cls = "axis-block axis-stability" if ax_key == "madhhab_stability" else "axis-block"
        ax_ps_list = []
        for ap in split_paragraphs(ax_val):
            sub_lines = [ln.strip() for ln in ap.splitlines() if ln.strip()] if "【" in ap else [ap.strip()]
            for sl in sub_lines:
                m_hdr = re.match(r"^【(.+?)】\s*(.*)$", sl)
                if m_hdr:
                    ax_ps_list.append(f'<p class="analysis-axis-subhdr">{esc(to_ar_num(m_hdr.group(1).strip()))}</p>')
                    if m_hdr.group(2).strip():
                        ax_ps_list.append(f'<p>{esc_with_quran(to_ar_num(m_hdr.group(2).strip()))}</p>')
                else:
                    ax_ps_list.append(f'<p>{esc_with_quran(to_ar_num(sl))}</p>')
        axis_blocks.append(
            f'<div class="{cls}">'
            f'<p class="axis-title">{esc(ax_label)}</p>'
            f'<div class="axis-body">{"".join(ax_ps_list)}</div>'
            '</div>'
        )
    if axis_blocks:
        parts.append(
            f'<div id="{ana_anchor}" class="analysis-card">'
            '<div class="analysis-hdr">دراسة تطور المسألة الأصولية (المحاور الأربعة)</div>'
            f'{"".join(axis_blocks)}'
            '</div>'
        )
    elif it.get("shared_analysis_ref"):
        sar = it["shared_analysis_ref"]
        target_lbl = _format_ref_target_label(sar, member_lookup)
        parts.append(
            f'<div id="{ana_anchor}" class="linked-ref-box">'
            f'<strong>دراسة التطور (المحاور الأربعة):</strong> '
            f'حُرِّرَت دراسة التطور المقارنة وتحرير محل النزاع لهذا المبحث بتمامها في '
            f'<strong>{esc(target_lbl)}</strong>؛ صوناً لوحدة السياق ومنعاً للتكرار.'
            '</div>'
        )

    parts.append('</section>')
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Phase 1: Exact Page Measurement per Chapter Unit + DP Balancing
# ---------------------------------------------------------------------------
def build_chapter_units(items: list[dict]) -> list[dict]:
    """Group all 812 records strictly by (book_index, chapter_index) preserving literal Ibn al-Najjar order.
    intro attaches to the first chapter unit; outro attaches to the last chapter unit.
    `render_items` excludes secondary `merged_into` stubs so unified groups render once without duplication.
    """
    units: list[dict] = []
    by_pair: dict[tuple[int, int], dict] = {}
    for it in items:
        if it["kind"] == "intro":
            # Attach to Book 1 Chapter 1
            pair = (1, 1)
        elif it["kind"] == "outro":
            # Attach to last chapter of the final book (Book 13)
            last_bi = max(u["book_index"] for u in units)
            pair = (last_bi, max(u["chapter_index"] for u in units if u["book_index"] == last_bi))
        else:
            pair = (int(it["book_index"]), int(it["chapter_index"]))

        if pair not in by_pair:
            unit = {
                "unit_id": f"b{pair[0]:02d}_c{pair[1]:02d}",
                "book_index": pair[0],
                "book_title": it["book_title"],
                "chapter_index": pair[1],
                "chapter_title": it["chapter_title"] if it["kind"] == "issue" else "",
                "items": [],
                "render_items": [],
            }
            by_pair[pair] = unit
            units.append(unit)
        u = by_pair[pair]
        if it["kind"] == "issue" and not u["chapter_title"]:
            u["chapter_title"] = it["chapter_title"]
        u["items"].append(it)
        if not it.get("merged_into"):
            u["render_items"].append(it)
    return units


def _measure_unit_chunk(chunk_units: list[dict]) -> dict[str, float]:
    _by_primary, member_lookup = load_active_issue_groups()
    parts = [
        '<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">',
        f"<style>{get_810_css()}</style>",
        "</head><body>",
    ]
    uids = []
    for u in chunk_units:
        uid = u["unit_id"]
        uids.append(uid)
        parts.append(f'<div id="mu-{uid}" class="parent-heading" style="page-break-before:always;"><h2>{esc(to_ar_num(u["chapter_title"]))}</h2></div>')
        for it in u["render_items"]:
            parts.append(_render_issue_html(it, member_lookup=member_lookup))
    parts.append("</body></html>")

    doc = weasyprint.HTML(string="\n".join(parts)).render()
    total_pgs = len(doc.pages)
    starts = {}
    for pg_idx, page in enumerate(doc.pages, 1):
        for anc in page.anchors.keys():
            if anc.startswith("mu-") and anc not in starts:
                starts[anc] = pg_idx

    weights = {}
    for i, uid in enumerate(uids):
        sp = starts.get(f"mu-{uid}", 1)
        ep = starts.get(f"mu-{uids[i + 1]}", total_pgs + 1) - 1 if i + 1 < len(uids) else total_pgs
        raw_span = max(1, ep - sp + 1)
        weights[uid] = max(0.75, raw_span - 0.45)
    return weights


def measure_all_unit_weights(units: list[dict], workers: int = 4) -> list[float]:
    t0 = time.time()
    n = len(units)
    num_chunks = min(max(workers * 2, 8), n)
    chunk_size = math.ceil(n / num_chunks)
    chunks = [units[i : i + chunk_size] for i in range(0, n, chunk_size)]

    weights_by_id = {}
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_measure_unit_chunk, ch) for ch in chunks]
        for f in as_completed(futs):
            weights_by_id.update(f.result())

    ordered = [weights_by_id[u["unit_id"]] for u in units]
    print(
        f"Measured exact A4 weights for {n} chapter units in {time.time() - t0:.1f}s "
        f"(estimated pure content pages = {sum(ordered):.1f})",
        flush=True,
    )
    return ordered


def dp_balance_units(
    units: list[dict],
    unit_weights: list[float],
    target_pages: int = 600,
    fixed_k: int | None = None,
) -> tuple[int, list[tuple[int, int]]]:
    n = len(units)
    u_items = [len(u["render_items"]) for u in units]
    u_books = [u["book_index"] for u in units]

    pref_w = [0.0] * (n + 1)
    pref_i = [0] * (n + 1)
    for i in range(n):
        pref_w[i + 1] = pref_w[i] + unit_weights[i]
        pref_i[i + 1] = pref_i[i] + u_items[i]

    def range_est_pages(l: int, r: int) -> float:
        content = pref_w[r] - pref_w[l]
        cnt = pref_i[r] - pref_i[l]
        book_breaks = 1
        for idx in range(l + 1, r):
            if u_books[idx] != u_books[idx - 1]:
                book_breaks += 1
        toc_pgs = max(1.5, (cnt + (r - l) + book_breaks + 3) / 30.0)
        overhead = 1.0 + 1.0 + 2.0 + toc_pgs + 0.55 * book_breaks + 1.0
        return content + overhead

    raw_content = pref_w[n]
    est_k_init = max(1, round((raw_content + 11 * 10) / target_pages))
    total_est = raw_content + est_k_init * 10.0
    K = fixed_k if fixed_k else max(1, round(total_est / target_pages))
    mean_pg = total_est / K

    INF = 1e18
    dp = [[INF] * (n + 1) for _ in range(K + 1)]
    ptr = [[-1] * (n + 1) for _ in range(K + 1)]
    dp[0][0] = 0.0

    for k in range(1, K + 1):
        for i in range(k, n - (K - k) + 1):
            best_cost = INF
            best_j = -1
            for j in range(k - 1, i):
                if dp[k - 1][j] >= INF:
                    continue
                est = range_est_pages(j, i)
                diff = est - mean_pg
                cost = dp[k - 1][j] + diff * diff
                if cost < best_cost:
                    best_cost = cost
                    best_j = j
            dp[k][i] = best_cost
            ptr[k][i] = best_j

    ranges = []
    cur = n
    for k in range(K, 0, -1):
        prev = ptr[k][cur]
        ranges.append((prev, cur))
        cur = prev
    ranges.reverse()
    return K, ranges


def _sanitize_slug(text: str) -> str:
    s = re.sub(r"[^\u0621-\u064A0-9٠-٩\s]", "", text)
    s = re.sub(r"\s+", "_", s.strip())
    return s[:64].strip("_")


def shorten_book_title(bt: str) -> str:
    s = re.sub(r"^(?:كتاب|باب)\s+", "", str(bt or "").strip())
    s = re.sub(r"\s*\([^)]*\)", "", s).strip()
    return s


def build_balanced_plan(units: list[dict], ranges: list[tuple[int, int]]) -> dict:
    K = len(ranges)
    vol_books_list = []
    book_vol_occ: dict[str, list[int]] = {}
    for vi, (l, r) in enumerate(ranges, 1):
        bnames = []
        for idx in range(l, r):
            bt = units[idx]["book_title"]
            if bt and bt not in bnames:
                bnames.append(bt)
        vol_books_list.append(bnames)
        for bt in bnames:
            book_vol_occ.setdefault(bt, []).append(vi)

    volumes = []
    total_all_entries = 0
    total_groups = 0
    for vi, ((l, r), bnames) in enumerate(zip(ranges, vol_books_list), 1):
        v_items = [it for idx in range(l, r) for it in units[idx]["items"]]
        v_render_items = [it for idx in range(l, r) for it in units[idx]["render_items"]]
        num_issues = [int(it["issue_number"]) for it in v_items if it["kind"] == "issue"]
        iss_start, iss_end = num_issues[0], num_issues[-1]
        cov_cnt = sum(1 for it in v_items if it["kind"] == "issue" and it["status"] == "covered")
        pend_cnt = sum(1 for it in v_items if it["kind"] == "issue" and it["status"] == "pending")
        grp_cnt = sum(1 for it in v_render_items if is_primary_group_item(it))
        total_groups += grp_cnt
        entries_cnt = sum(len(it.get("entries") or []) for it in v_render_items)
        total_all_entries += entries_cnt
        sources_set = sorted({e.get("source_key") for it in v_render_items for e in (it.get("entries") or []) if e.get("source_key")})

        vol_ord = ar_vol_ordinal(vi)
        vol_label = f"المجلد {vol_ord}"
        short_sym = f"مج{to_ar_num(vi)}"

        short_books = [shorten_book_title(b) for b in bnames]
        if len(short_books) == 1:
            occ = book_vol_occ[bnames[0]]
            if len(occ) > 1:
                part_idx = occ.index(vi) + 1
                subject = f"{short_books[0]} (القسم {ar_vol_ordinal(part_idx)})"
            else:
                subject = short_books[0]
        elif len(short_books) == 2:
            subject = f"{short_books[0]} و{short_books[1]}"
        else:
            subject = f"{short_books[0]} إلى {short_books[-1]}"

        spine_short = subject if len(subject) <= 28 else short_books[0][:28]
        title = f"{vol_label}: {subject}"
        scope_prefix = "مقدمة المتن • " if any(it["kind"] == "intro" for it in v_items) else ""
        scope_suffix = " • خاتمة الكتاب" if any(it["kind"] == "outro" for it in v_items) else ""
        subtitle = f"{scope_prefix}المسائل [{to_ar_num(iss_start)}]–[{to_ar_num(iss_end)}]{scope_suffix} • {' • '.join(short_books[:3])}"
        slug = _sanitize_slug(subject)
        base_name = f"تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_{vol_ord.replace(' ', '_')}_{slug}"

        grp_clause = f" — ومنها {to_ar_num(grp_cnt)} مسألة موحّدة المحاور" if grp_cnt > 0 else ""
        back_blurb = (
            f"يرصد هذا {vol_label} من سلسلة «تطور المسائل الأصولية عند الحنابلة» المسار التاريخي والتحريري "
            f"لمسائل «مختصر التحرير» [{to_ar_num(iss_start)}]–[{to_ar_num(iss_end)}] "
            f"({to_ar_num(len(num_issues))} مسألة: {to_ar_num(cov_cnt)} مشمولة بالشواهد والتحليل، "
            f"و{to_ar_num(pend_cnt)} بانتظار استكمال الشواهد{grp_clause})، "
            f"عبر استقراء {to_ar_num(entries_cnt)} شاهداً نصياً موثقاً من {to_ar_num(len(sources_set))} مصدراً حنبلياً أصيلاً "
            f"مرتبةً زمنياً عبر الأطوار الثلاثة للمذهب، متبوعةً بدراسة تحليلية رباعية المحاور."
        )

        volumes.append({
            "vol": vi,
            "key": f"printed_vol_{vi:02d}",
            "vol_label": vol_label,
            "short_sym": short_sym,
            "subject": subject,
            "spine_num": to_ar_num(vi),
            "spine_short_subj": spine_short,
            "title": title,
            "subtitle": subtitle,
            "base_name": base_name,
            "books": bnames,
            "unit_ids": [units[idx]["unit_id"] for idx in range(l, r)],
            "issue_start": iss_start,
            "issue_end": iss_end,
            "first_key": v_render_items[0]["key"],
            "last_key": v_items[-1]["key"],
            "issue_count": len(num_issues),
            "covered_count": cov_cnt,
            "pending_count": pend_cnt,
            "unified_groups_count": grp_cnt,
            "rendered_units_count": len(v_render_items),
            "entries_count": entries_cnt,
            "sources_count": len(sources_set),
            "source_keys": sources_set,
            "is_index_volume": False,
            "back_blurb": back_blurb,
        })

    # Final Index Volume: K + 1
    idx_vol = K + 1
    idx_ord = ar_vol_ordinal(idx_vol)
    idx_label = f"المجلد {idx_ord}"
    volumes.append({
        "vol": idx_vol,
        "key": f"printed_vol_{idx_vol:02d}_indexes",
        "vol_label": idx_label,
        "short_sym": f"مج{to_ar_num(idx_vol)}",
        "subject": "الكشافات العلمية الجامعة",
        "spine_num": to_ar_num(idx_vol),
        "spine_short_subj": "الكشافات العلمية الجامعة",
        "title": f"{idx_label}: الكشافات العلمية الجامعة",
        "subtitle": "كشاف الآيات القرآنية • الأحاديث والآثار • الأعلام والفرق • الكتب • القواعد والضوابط • الفهرس التفصيلي [١]–[٨١٠] • الثبت العام",
        "base_name": f"تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_{idx_ord.replace(' ', '_')}_الكشافات_العلمية_الجامعة",
        "books": ["الكشافات العلمية الجامعة"],
        "unit_ids": [],
        "issue_start": 1,
        "issue_end": 810,
        "first_key": "",
        "last_key": "",
        "issue_count": 810,
        "covered_count": 640,
        "pending_count": 170,
        "unified_groups_count": total_groups,
        "entries_count": 0,
        "sources_count": 24,
        "source_keys": [],
        "is_index_volume": True,
        "back_blurb": (
            f"يمثل هذا {idx_label} المفتاح العلمي الجامع لمجلدات المتن الـ {to_ar_num(K)} من سلسلة "
            f"«تطور المسائل الأصولية عند الحنابلة» (مسائل «مختصر التحرير» [١]–[٨١٠] ومقدمة المتن وخاتمته، "
            f"بما فيها {to_ar_num(total_groups)} مسألة موحّدة المحاور و{to_ar_num(total_all_entries)} شاهداً نصياً موثقاً)؛ "
            f"ويشتمل على ستة كشافات محققة مطابقة لترقيم الصفحات الفعلي: الآيات القرآنية، والأحاديث والآثار، "
            f"والأعلام والفرق، والكتب والمصنفات، والقواعد والضوابط الأصولية والفقهية، والفهرس الهجائي والموضوعي "
            f"الشامل للمسائل الـ ٨١٠، مذيلةً بالثبت العام للمصادر الـ ٢٤ على نمط شيكاغو."
        ),
    })

    return {
        "schema": "tatawwur_mutairi_810_volumes_v4_unified_groups",
        "content_volumes_count": K,
        "total_volumes_count": idx_vol,
        "index_vol_num": idx_vol,
        "unified_groups_total": total_groups,
        "volumes": volumes,
    }


def build_volume_intro_paragraphs_810(spec: dict, total_content_vols: int) -> list[str]:
    vol_label = spec["vol_label"]
    i_start = to_ar_num(spec["issue_start"])
    i_end = to_ar_num(spec["issue_end"])
    i_cnt = to_ar_num(spec["issue_count"])
    c_cnt = to_ar_num(spec["covered_count"])
    p_cnt = to_ar_num(spec["pending_count"])
    e_cnt = to_ar_num(spec["entries_count"])
    s_cnt = to_ar_num(spec["sources_count"])
    k_ar = to_ar_num(total_content_vols)
    books_joined = "، و".join(spec["books"][:4])

    pending_clause = (
        f" (منها {c_cnt} مسألةً مشمولةً بالشواهد التراثية والتحليل الرباعي، و{p_cnt} مسألةً أُثبت متنها المشكول "
        f"في موضعها الرقمي بانتظار استكمال شواهدها)"
        if spec["pending_count"] > 0
        else " مشمولةً جميعُها بالشواهد التراثية والتحليل الرباعي"
    )

    return [
        (
            f"الحمد لله رب العالمين، والصلاة والسلام على أشرف الأنبياء والمرسلين، نبينا محمد وعلى آله وصحبه أجمعين. "
            f"أما بعد: فهذا هو {vol_label} من سلسلة «تطور المسائل الأصولية عند الحنابلة» ضمن «موسوعة الأصول الحنبلية»، "
            f"المرتَّبة على التبويب الحرفي لمتن «مختصر التحرير» للإمام تقي الدين ابن النجار الفتوحي (ت ٩٧٢ هـ) "
            f"وتسلسله الصافي من المسألة [١] إلى المسألة [٨١٠] عبر {k_ar} مجلداً متوازناً للمتن ومجلداً ختامياً للكشافات العلمية الجامعة."
        ),
        (
            f"يختص هذا المجلد برصد المسار التاريخي والتحريري لمباحث: {books_joined}؛ "
            f"ويغطي المسائل من المسألة [{i_start}] إلى المسألة [{i_end}] بمجموع {i_cnt} مسألةً{pending_clause}، "
            f"موثقةً بـ {e_cnt} شاهداً نصياً حرفياً مستخرجاً من {s_cnt} مصدراً حنبلياً أصيلاً عبر أطوار المذهب الثلاثة: "
            f"التأسيس، والتوسط والتنقيح، والاستقرار والتحرير."
        ),
        (
            "وقد التزمنا في عرض المباحث قاعدة منع التقطيع الزائد؛ فجُمعت المسائل الفرعية المتصلة في مسألة موحّدة "
            "مقسَّمةٍ داخلياً إلى محاورَ مترابطة تحفظ النصوص والنقولات حرفياً وترتّب أقوال الأئمة زمنياً داخل كل محور، "
            "متبوعةً بدراسة تطورية رباعية المحاور ترصد الصياغة والأقوال والمؤثرات واستقرار المذهب، مع الحفاظ الكامل "
            "على الترقيم التراكمي لمسائل «مختصر التحرير» [١]–[٨١٠] وإحالاته."
        ),
        (
            "نسأل الله تعالى أن يبارك في هذا العمل وأن ينفع به طلبة العلم والباحثين، "
            "وصلى الله وسلم على نبينا محمد وعلى آله وصحبه أجمعين."
        ),
    ]


# ---------------------------------------------------------------------------
# Phase 2: Render Each Balanced Volume to PDF (PDF-ONLY)
# ---------------------------------------------------------------------------
def build_volume_html_810(
    spec: dict,
    items: list[dict],
    total_content_vols: int,
    member_lookup: dict[str, tuple[dict, dict | None]] | None = None,
) -> tuple[str, list]:
    vol_num = spec["vol"]
    used_sources = set(spec["source_keys"])
    grp_cnt = int(spec.get("unified_groups_count") or 0)
    grp_part = f" ({to_ar_num(grp_cnt)} موحّدة)" if grp_cnt > 0 else ""

    stats_line = (
        f"المسائل [{to_ar_num(spec['issue_start'])}]–[{to_ar_num(spec['issue_end'])}] • "
        f"{to_ar_num(spec['issue_count'])} مسألة{grp_part} • "
        f"{to_ar_num(spec['entries_count'])} شاهداً نصياً موثقاً من {to_ar_num(len(used_sources))} مصدراً حنبلياً"
    )

    parts = [
        '<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">',
        f"<title>{esc(spec['title'])}</title>",
        f"<style>{get_810_css()}</style>",
        "</head><body>",
        build_cover_html(spec["title"], spec["subtitle"], stats_line),
        build_running_headers_html(),
    ]

    toc_meta = []

    from tatawwur_intros import PROJECT_INTRO
    if vol_num == 1:
        parts.append(build_project_intro_html("sec-preface", PROJECT_INTRO))
        toc_meta.append((1, "sec-preface", PROJECT_INTRO["title"]))
    else:
        intro_heading = f"مقدمة {spec['vol_label']}"
        intro_paras = build_volume_intro_paragraphs_810(spec, total_content_vols)
        parts.append(build_volume_intro_html("sec-preface", intro_heading, intro_heading, intro_paras))
        toc_meta.append((1, "sec-preface", intro_heading))

    current_book = None
    current_chap = None
    book_counter = 0
    chap_counter = 0

    for it in items:
        if it.get("merged_into"):
            continue
        key = str(it["key"])
        bt = to_ar_num(str(it.get("book_title") or ""))
        ct = to_ar_num(str(it.get("chapter_title") or ""))
        short_ar = format_key_short_ar(it)
        title_ar = to_ar_num(str(it.get("title") or short_ar))
        toc_label = f"{short_ar} {title_ar}" if it["kind"] == "issue" else title_ar

        if it["kind"] == "intro":
            # Place Book 1 banner first, then مقدمة المتن directly
            if bt != current_book:
                current_book = bt
                book_counter += 1
                bk_id = f"bk-{vol_num}-{book_counter}"
                chap_hdr = f"{spec['vol_label']} — {bt}"
                parts.append(
                    f'<div id="{bk_id}" class="chapter-banner" data-chap="{esc(chap_hdr)}">'
                    f'<h1>{esc(bt)}</h1>'
                    f'<div class="chapter-sub">{esc(spec["title"])}</div>'
                    '</div>'
                )
                toc_meta.append((1, bk_id, bt))
            toc_meta.append((2, f"iss-{key}", toc_label))
            parts.append(_render_issue_html(it, member_lookup=member_lookup))
            continue

        if it["kind"] == "outro":
            toc_meta.append((2, f"iss-{key}", toc_label))
            parts.append(_render_issue_html(it, member_lookup=member_lookup))
            continue

        if bt != current_book:
            current_book = bt
            current_chap = None
            book_counter += 1
            bk_id = f"bk-{vol_num}-{book_counter}"
            chap_hdr = f"{spec['vol_label']} — {bt}"
            parts.append(
                f'<div id="{bk_id}" class="chapter-banner" data-chap="{esc(chap_hdr)}">'
                f'<h1>{esc(bt)}</h1>'
                f'<div class="chapter-sub">{esc(spec["title"])}</div>'
                '</div>'
            )
            toc_meta.append((1, bk_id, bt))

        if ct and ct != current_chap:
            current_chap = ct
            chap_counter += 1
            ch_id = f"ch-{vol_num}-{chap_counter}"
            parts.append(
                f'<div id="{ch_id}" class="parent-heading">'
                f'<h2>{esc(ct)}</h2>'
                '</div>'
            )
            toc_meta.append((2, ch_id, ct))

        toc_meta.append((3, f"iss-{key}", toc_label))
        parts.append(_render_issue_html(it, member_lookup=member_lookup))

    # Per-volume Chicago Style Bibliography
    parts.append(build_chicago_bib_html("sec-bib", used_source_keys=used_sources))
    toc_meta.append((1, "sec-bib", "ثبت المصادر والمراجع المعتمدة"))

    # Exact 2-pass Table of Contents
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


def export_single_volume_pdf(spec: dict, items: list[dict], total_content_vols: int) -> dict:
    t0 = time.time()
    vol_num = spec["vol"]
    _by_primary, member_lookup = load_active_issue_groups()

    html_str, _toc_meta = build_volume_html_810(spec, items, total_content_vols, member_lookup=member_lookup)
    os.makedirs(PDF_DIR, exist_ok=True)
    pdf_path = os.path.join(PDF_DIR, spec["base_name"] + ".pdf")

    doc = weasyprint.HTML(string=html_str).render()
    total_pages = len(doc.pages)
    anchor_pages = {}
    for pg_idx, page in enumerate(doc.pages, 1):
        for anc in page.anchors.keys():
            if anc not in anchor_pages:
                anchor_pages[anc] = pg_idx

    doc.write_pdf(pdf_path)
    pdf_mb = os.path.getsize(pdf_path) / (1024 * 1024)

    bib_page = anchor_pages.get("sec-bib", total_pages)
    render_items = [it for it in items if not it.get("merged_into")]
    ordered_render_keys = [str(it["key"]) for it in render_items]

    issue_map = {}
    witness_map = {}

    for idx_i, it in enumerate(render_items):
        key = str(it["key"])
        start_pg = anchor_pages.get(f"iss-{key}", 1)
        if idx_i + 1 < len(ordered_render_keys):
            next_start = anchor_pages.get(f"iss-{ordered_render_keys[idx_i + 1]}", bib_page)
            end_pg = max(start_pg, next_start)
        else:
            end_pg = max(start_pg, bib_page - 1)
        ana_pg = anchor_pages.get(f"ana-{key}", start_pg)

        is_grp = is_primary_group_item(it)
        axes_pages: dict[str, int] = {}
        if is_grp:
            for ax in it.get("axes") or []:
                ax_idx = int(ax["axis_index"])
                axes_pages[str(ax_idx)] = anchor_pages.get(f"iss-{key}-ax-{ax_idx}", start_pg)

        issue_map[key] = {
            "vol": vol_num,
            "start_page": start_pg,
            "end_page": end_pg,
            "analysis_page": ana_pg,
            "kind": it["kind"],
            "issue_number": it["issue_number"],
            "book_index": it["book_index"],
            "book_title": it["book_title"],
            "chapter_index": it["chapter_index"],
            "chapter_title": it["chapter_title"],
            "title": it["title"],
            "status": it["status"],
            "is_group": is_grp,
            "group_id": it.get("group_id"),
            "display_range": it.get("display_range"),
            "merged_issues": it.get("merged_issues"),
            "axes_pages": axes_pages if is_grp else None,
        }

        for idx_e, e in enumerate(it.get("entries") or [], 1):
            sk = str(e.get("source_key") or f"src{idx_e}")
            w_pg = anchor_pages.get(f"ent-{key}-{idx_e}-{sk}", start_pg)
            witness_map[f"{key}|{idx_e}|{sk}"] = {
                "vol": vol_num,
                "page": w_pg,
                "key": key,
                "source_key": sk,
            }

    # Map every secondary stub key (229 stubs) to its exact printed axis page inside its host unified group
    for it in items:
        pkey = it.get("merged_into")
        if not pkey:
            continue
        key = str(it["key"])
        pinfo = issue_map.get(str(pkey)) or {"start_page": 1, "end_page": 1, "analysis_page": 1}
        ax_idx = it.get("axis_index")
        p_axes_pages = pinfo.get("axes_pages") or {}
        ax_pg = p_axes_pages.get(str(ax_idx), pinfo["start_page"]) if ax_idx is not None else pinfo["start_page"]
        issue_map[key] = {
            "vol": vol_num,
            "start_page": ax_pg,
            "end_page": pinfo["end_page"],
            "analysis_page": pinfo["analysis_page"],
            "kind": it["kind"],
            "issue_number": it["issue_number"],
            "book_index": it["book_index"],
            "book_title": it["book_title"],
            "chapter_index": it["chapter_index"],
            "chapter_title": it["chapter_title"],
            "title": it["title"],
            "status": it["status"],
            "is_group": False,
            "merged_into": str(pkey),
            "group_id": it.get("group_id"),
            "display_range": pinfo.get("display_range"),
            "axis_index": ax_idx,
            "axis_title": it.get("axis_title"),
        }

    elapsed = round(time.time() - t0, 1)
    print(
        f"  [vol_{vol_num:02d}] {spec['title']} | [{spec['issue_start']}]–[{spec['issue_end']}] | "
        f"{total_pages}p | PDF {pdf_mb:.2f} MB | {elapsed}s",
        flush=True,
    )

    return {
        "vol": vol_num,
        "title": spec["title"],
        "base_name": spec["base_name"],
        "total_pages": total_pages,
        "pdf_mb": round(pdf_mb, 2),
        "bib_page": bib_page,
        "toc_page": anchor_pages.get("sec-toc", total_pages),
        "issue_count": spec["issue_count"],
        "witness_count": len(witness_map),
        "issues": issue_map,
        "witnesses": witness_map,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Export balanced A4 Tatawwur [1]–[810] PDFs (PDF-only).")
    parser.add_argument("--target-pages", type=int, default=600)
    parser.add_argument("--fixed-k", type=int, default=None, help="Optional fixed number of content volumes")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--vols", nargs="*", type=int)
    parser.add_argument("--page-map-out", default=DEFAULT_PAGE_MAP_PATH)
    args = parser.parse_args()

    t_all = time.time()
    os.makedirs(WORK_DIR, exist_ok=True)
    _manifest, all_items = load_tatawwur_810_all()
    units = build_chapter_units(all_items)
    units_by_id = {u["unit_id"]: u for u in units}
    render_cnt = sum(len(u["render_items"]) for u in units)
    grp_cnt = sum(1 for u in units for it in u["render_items"] if is_primary_group_item(it))
    print(
        f"Loaded {len(all_items)} records ({render_cnt} rendered units incl. {grp_cnt} unified groups) "
        f"grouped into {len(units)} chapter units across 12 books.",
        flush=True,
    )

    if args.vols and os.path.exists(PLAN_810_PATH):
        plan = json.load(open(PLAN_810_PATH, encoding="utf-8"))
    else:
        weights = measure_all_unit_weights(units, workers=args.workers)
        K, ranges = dp_balance_units(units, weights, target_pages=args.target_pages, fixed_k=args.fixed_k)
        plan = build_balanced_plan(units, ranges)
        for pth in (PLAN_810_PATH, PLAN_LEGACY_PATH):
            os.makedirs(os.path.dirname(pth), exist_ok=True)
            with open(pth, "w", encoding="utf-8") as f:
                json.dump(plan, f, ensure_ascii=False, indent=2)
        print(f"\nSaved DP balanced plan: {K} content vols + 1 index vol = {K + 1} total", flush=True)
        for v in plan["volumes"]:
            if not v["is_index_volume"]:
                est_w = sum(weights[units.index(units_by_id[uid])] for uid in v["unit_ids"])
                print(
                    f"  Vol {v['vol']:2d} ({v['vol_label']}): [{v['issue_start']:3d}]–[{v['issue_end']:3d}] "
                    f"({v['issue_count']:3d} issues, {v['covered_count']:3d} cov, {v['pending_count']:2d} pend, {v['entries_count']:4d} entries) "
                    f"| est ~{est_w + 10.0:.0f}p | {v['subject']}",
                    flush=True,
                )

    if args.plan_only:
        return 0

    content_specs = [v for v in plan["volumes"] if not v["is_index_volume"]]
    target_specs = [v for v in content_specs if (not args.vols or v["vol"] in args.vols)]
    total_content_vols = plan["content_volumes_count"]

    # Clean ONLY old PDFs in tatawwur_pdf/ (NEVER touch tatawwur_docx/!)
    if not args.vols and os.path.isdir(PDF_DIR):
        removed = 0
        for fp in glob.glob(os.path.join(PDF_DIR, "*.pdf")):
            os.remove(fp)
            removed += 1
        print(f"Cleaned {removed} legacy PDFs in {PDF_DIR} (tatawwur_docx/ untouched).", flush=True)

    print(f"\nExporting {len(target_specs)} balanced [1]–[810] PDF volumes with {args.workers} workers...", flush=True)
    results = []
    with ProcessPoolExecutor(max_workers=min(args.workers, len(target_specs))) as ex:
        futs = {}
        for spec in target_specs:
            v_items = [it for uid in spec["unit_ids"] for it in units_by_id[uid]["items"]]
            futs[ex.submit(export_single_volume_pdf, spec, v_items, total_content_vols)] = spec["vol"]
        for fut in as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda r: r["vol"])

    if args.vols and os.path.exists(args.page_map_out):
        merged = json.load(open(args.page_map_out, encoding="utf-8"))
    else:
        merged = {
            "schema": "tatawwur_810_page_map_v1",
            "content_volumes_count": total_content_vols,
            "index_vol_num": plan["index_vol_num"],
            "volumes": {},
            "issues": {},
            "witnesses": {},
        }

    for r in results:
        vn = r["vol"]
        merged["volumes"][str(vn)] = {
            "vol": vn,
            "title": r["title"],
            "base_name": r["base_name"],
            "total_pages": r["total_pages"],
            "pdf_mb": r["pdf_mb"],
            "bib_page": r["bib_page"],
            "toc_page": r["toc_page"],
            "issue_count": r["issue_count"],
            "witness_count": r["witness_count"],
        }
        merged["issues"].update(r["issues"])
        merged["witnesses"].update(r["witnesses"])
        for pv in plan["volumes"]:
            if pv["vol"] == vn:
                pv["interior_pages"] = r["total_pages"]
                pv["pdf_mb"] = r["pdf_mb"]

    for pth in (PLAN_810_PATH, PLAN_LEGACY_PATH):
        with open(pth, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)

    with open(args.page_map_out, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)

    pg_list = [merged["volumes"][str(v["vol"])]["total_pages"] for v in content_specs if str(v["vol"]) in merged["volumes"]]
    print(
        f"\nDONE in {time.time() - t_all:.1f}s! Page map saved to {args.page_map_out}\n"
        f"  Content volumes: {len(pg_list)} | Total interior pages: {sum(pg_list):,d} | "
        f"Min={min(pg_list) if pg_list else 0}p, Max={max(pg_list) if pg_list else 0}p, "
        f"Mean={sum(pg_list)/max(1,len(pg_list)):.1f}p\n"
        f"  Indexed: {len(merged['issues'])} issues (intro + 1..810 + outro), {len(merged['witnesses'])} witnesses",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
