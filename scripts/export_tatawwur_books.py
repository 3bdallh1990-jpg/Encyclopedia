#!/usr/bin/env python3
"""Export 'تطور المسائل الأصولية عند الحنابلة' (150 parent issues, 576 sub-issues, 7,611 witnesses)
into balanced publication-grade A4 Arabic PDF (tatawwur_pdf/) and Word DOCX (tatawwur_docx/)
volumes targeting ~600 pages per volume using exact Dynamic Programming at parent_id boundaries.

Interactive web data (data/tatawwur/vol_0.js .. vol_6.js) remains untouched in its 7-volume layout.
Printed volumes are numbered sequentially: المجلد الأول .. المجلد K (content), followed by
المجلد (K+1): الكشافات العلمية الجامعة.

Outputs:
  - tatawwur_pdf/*.pdf and tatawwur_docx/*.docx (balanced volumes 1..K)
  - data/tatawwur/printed_volumes_plan.json (canonical metadata for vols 1..K+1)
  - scratch/page_map_balanced.json (exact printed page map for final Index volume)

Usage:
  python3 scripts/export_tatawwur_books.py                  # Measure -> DP balance -> clean old -> export all K vols
  python3 scripts/export_tatawwur_books.py --plan-only      # Measure & print DP balance plan without full export
  python3 scripts/export_tatawwur_books.py --vols 1 2       # Re-export specific balanced volumes from existing plan
  python3 scripts/export_tatawwur_books.py --target-pages 600 --workers 4
"""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import glob
import json
import math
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
    PRINTED_PLAN_PATH,
    REPO_DIR,
    DocxBookBuilder,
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
    load_all_items_continuous,
    split_author_death,
    to_ar_num,
)

SCRATCH_DIR = (
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "e3da3731-b5a1-4c37-b0d6-c74398ee37fd/scratch"
)
DEFAULT_PAGE_MAP_PATH = os.path.join(SCRATCH_DIR, "page_map_balanced.json")

ANALYSIS_AXES = [
    ("tahrir_evolution", "أولاً: تطور تحرير المسألة وصياغتها"),
    ("aqwal_evolution", "ثانياً: تطور الأقوال والروايات والتقاسيم"),
    ("influences", "ثالثاً: المؤثرات الأصولية والعلمية"),
    ("madhhab_stability", "رابعاً: خلاصة استقرار المذهب"),
]

# Short dignified names for categories when composing volume titles & filenames
CATEGORY_SHORT = {
    "المقدمات": "المقدمات",
    "المباحث اللغوية": "المباحث اللغوية",
    "مقدمات الأحكام": "مقدمات الأحكام",
    "الأحكام التكليفية": "الأحكام التكليفية",
    "الوضع والتكليف": "الوضع والتكليف",
    "الكتاب والسنة والإجماع": "الكتاب والسنة والإجماع",
    "الأمر والنهي": "الأمر والنهي",
    "العام والتخصيص": "العام والتخصيص",
    "الدلالات والنسخ": "الدلالات والنسخ",
    "القياس والجدل": "القياس والجدل",
    "الاستدلال والاجتهاد والتعارض": "الاستدلال والاجتهاد والتعارض",
}

CATEGORY_DESCRIPTIONS = {
    "المقدمات": "المقدمات الأصولية وحد أصول الفقه والعلم والنظر والحدود",
    "المباحث اللغوية": "المباحث اللغوية والحقيقة والمجاز والمشتق وحروف المعاني",
    "مقدمات الأحكام": "مقدمات الأحكام الشرعية والتحسين والتقبيح والحاكم",
    "الأحكام التكليفية": "الأحكام التكليفية الخمسة ومسائل الواجب والمندوب والمحرم والمكروه والمباح",
    "الوضع والتكليف": "الحكم الوضعي وأركان التكليف وشروط المكلف وموانعه",
    "الكتاب والسنة والإجماع": "الأدلة المتفق عليها من الكتاب العزيز والسنة النبوية وأخبار الآحاد والإجماع",
    "الأمر والنهي": "صيغ الأمر والنهي ومقتضياتهما ومسائل الفور والتكرار والإجزاء والفساد",
    "العام والتخصيص": "ألفاظ العموم ودلالته والمخصصات المتصلة والمنفصلة",
    "الدلالات والنسخ": "المطلق والمقيد والمجمل والمبين والظاهر والمؤول والمنطوق والمفهوم والنسخ",
    "القياس والجدل": "أركان القياس ومسالك العلة وقوادحها والاعتراضات الجدلية",
    "الاستدلال والاجتهاد والتعارض": "الأدلة المختلف فيها والاجتهاد والتقليد والفتوى والتعارض والترجيح",
}


def clean_cat_label(raw_cat: str) -> str:
    """Strip raw 'الباب N: ' numeric prefixes so chapter banners & titles read cleanly."""
    s = re.sub(r"^الباب\s*[0-9٠-٩]+\s*[:\-–—]\s*", "", str(raw_cat or "").strip())
    return to_ar_num(s.strip())


def split_paragraphs(text: str) -> list[str]:
    raw = str(text or "")
    if "\n\n" in raw:
        blocks = [b.strip() for b in raw.split("\n\n") if b.strip()]
    else:
        blocks = [b.strip() for b in raw.split("\n") if b.strip()]
    return blocks or ([raw] if raw else [])


def load_canonical_parent_titles() -> dict[int, str]:
    html_path = os.path.join(REPO_DIR, "index.html")
    raw = open(html_path, encoding="utf-8").read()
    m = re.search(r"const\s+ISSUES\s*=\s*", raw)
    if not m:
        return {}
    issues, _ = json.JSONDecoder().raw_decode(raw, m.end())
    return {int(x["id"]): str(x.get("title") or "").strip() for x in issues if "id" in x}


def _render_sub_issue_html(it: dict, cat: str, stitle: str, loc: str) -> str:
    """Render one sub-issue (Top Card + 4-Col RTL Witness Table + 4-Axis Analysis Card) to HTML."""
    sid = str(it["sub_id"])
    sid_ar = to_ar_num(sid)
    parts = [f'<section id="sub-{sid}" class="sub-section">']

    # 1. Unified Sub-Issue Top Card
    matn_raw = " ".join(split_paragraphs(it.get("futuhi_matn") or "")).strip()
    if matn_raw and not (matn_raw.startswith("«") and matn_raw.endswith("»")):
        matn_display = f"«{matn_raw}»"
    else:
        matn_display = matn_raw

    mahall_paras = split_paragraphs(it.get("mahall_niza") or "")
    niza_html_parts = []
    for mp_i, mp in enumerate(mahall_paras):
        if mp_i == 0:
            niza_html_parts.append(f'<p><strong>مراد المصنف وتحرير محل النزاع:</strong> {esc_with_quran(mp)}</p>')
        else:
            niza_html_parts.append(f'<p>{esc_with_quran(mp)}</p>')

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
        f'<p class="sub-card-matn-txt">{esc_with_quran(matn_display)}</p>'
        '</div>'
    )
    parts.append(f'<div class="sub-card-niza">{"".join(niza_html_parts)}</div>')
    parts.append('</div>')

    # 2. Chronological 4-Column RTL Witness Table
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
        vt_paras = "".join(f"<p>{esc_with_quran(vp)}</p>" for vp in split_paragraphs(raw_vt))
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

    # 3. 4-Axis Evolution Analysis Card
    ana = it.get("analysis") or {}
    ana_anchor = f"ana-{sid}"
    axis_blocks = []
    for ax_key, ax_label in ANALYSIS_AXES:
        ax_val = str(ana.get(ax_key) or "")
        if not ax_val.strip():
            continue
        cls = "axis-block axis-stability" if ax_key == "madhhab_stability" else "axis-block"
        ax_ps = "".join(f"<p>{esc_with_quran(ap)}</p>" for ap in split_paragraphs(ax_val))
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
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Phase 1: Exact Page Measurement per Parent Issue (1..150) + DP Balancing
# ---------------------------------------------------------------------------
def _measure_parent_chunk(chunk_parents: list[tuple[int, list[dict]]], canon_parents: dict[int, str]) -> dict[int, float]:
    """Render a contiguous slice of parent issues with exact production A4 CSS to measure
    each parent issue's true page weight accurately.
    """
    parts = [
        '<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">',
        f"<style>{get_shared_css()}</style>",
        "</head><body>",
    ]
    pids = []
    for pid, p_items in chunk_parents:
        pids.append(pid)
        raw_pt = str(p_items[0].get("parent_title") or "").strip() or canon_parents.get(pid, f"المسألة ({pid})")
        ptitle = to_ar_num(raw_pt)
        # Start each parent on a fresh page in measurement pass so exact page count per parent is crisp
        parts.append(f'<div id="mpar-{pid}" class="parent-heading" style="page-break-before:always;"><h2>{esc(ptitle)}</h2></div>')
        for it in p_items:
            cat = str(it.get("category_label") or "").strip()
            stitle = to_ar_num(str(it.get("title") or f"المسألة ({it['sub_id']})"))
            loc = to_ar_num(str(it.get("mukhtasar_location") or ""))
            parts.append(_render_sub_issue_html(it, cat, stitle, loc))
    parts.append("</body></html>")

    doc = weasyprint.HTML(string="\n".join(parts)).render()
    total_pgs = len(doc.pages)
    starts = {}
    for pg_idx, page in enumerate(doc.pages, 1):
        for anc in page.anchors.keys():
            if anc.startswith("mpar-") and anc not in starts:
                starts[anc] = pg_idx

    weights = {}
    for i, pid in enumerate(pids):
        sp = starts.get(f"mpar-{pid}", 1)
        ep = starts.get(f"mpar-{pids[i + 1]}", total_pgs + 1) - 1 if i + 1 < len(pids) else total_pgs
        # Subtract 0.45 page average tail slack caused by forced page-break-before in measurement pass
        raw_span = max(1, ep - sp + 1)
        weights[pid] = max(0.75, raw_span - 0.45)
    return weights


def measure_all_parent_weights(grouped_parents: list[tuple[int, list[dict]]], canon_parents: dict[int, str], workers: int = 4) -> list[float]:
    """Measure exact A4 page weight for all 150 parent issues in parallel."""
    t0 = time.time()
    n = len(grouped_parents)
    num_chunks = min(max(workers * 2, 8), n)
    chunk_size = math.ceil(n / num_chunks)
    chunks = [grouped_parents[i : i + chunk_size] for i in range(0, n, chunk_size)]

    weights_by_pid = {}
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_measure_parent_chunk, ch, canon_parents) for ch in chunks]
        for f in as_completed(futs):
            weights_by_pid.update(f.result())

    ordered_weights = [weights_by_pid[pid] for pid, _ in grouped_parents]
    print(
        f"Measured exact A4 weights for {n} parents in {time.time() - t0:.1f}s "
        f"(estimated pure content pages = {sum(ordered_weights):.1f})",
        flush=True,
    )
    return ordered_weights


def dp_balance_parents(
    grouped_parents: list[tuple[int, list[dict]]],
    parent_weights: list[float],
    target_pages: int = 600,
) -> tuple[int, list[tuple[int, int]]]:
    """Choose K = round(total_est / target_pages) and split 150 parent issues into K contiguous
    ranges [start_idx, end_idx) minimizing sum((vol_pages_i - mean)^2) strictly at parent boundaries.
    """
    n = len(grouped_parents)
    # Per-parent metadata for accurate overhead estimation
    p_subs = [len(items) for _, items in grouped_parents]
    p_cats = [str(items[0].get("category_label") or "").strip() for _, items in grouped_parents]

    # Prefix sums for O(1) range queries
    pref_w = [0.0] * (n + 1)
    pref_s = [0] * (n + 1)
    for i in range(n):
        pref_w[i + 1] = pref_w[i] + parent_weights[i]
        pref_s[i + 1] = pref_s[i] + p_subs[i]

    def range_est_pages(l: int, r: int) -> float:
        # Interior pages: cover(1) + intro(1) + content + chapter page-break slack + bib(2) + TOC
        content = pref_w[r] - pref_w[l]
        subs_cnt = pref_s[r] - pref_s[l]
        # Count distinct consecutive category transitions inside [l, r)
        cat_breaks = 1
        for idx in range(l + 1, r):
            if p_cats[idx] != p_cats[idx - 1]:
                cat_breaks += 1
        toc_pgs = max(1.0, (subs_cnt + (r - l) + cat_breaks + 3) / 30.0)
        # Note: +1 for outer cover merged later
        overhead = 1.0 + 1.0 + 2.0 + toc_pgs + 0.55 * cat_breaks + 1.0
        return content + overhead

    # Compute optimal K so average pages per volume is closest to target_pages (~600)
    raw_content = pref_w[n]
    est_k_init = max(1, round((raw_content + 10 * 9) / target_pages))
    total_est = raw_content + est_k_init * 8.5
    K = max(1, round(total_est / target_pages))
    mean_pg = total_est / K

    # DP[k][i] = min sum of squared deviations partitioning parents[0..i) into k volumes
    INF = 1e18
    dp = [[INF] * (n + 1) for _ in range(K + 1)]
    parent_ptr = [[-1] * (n + 1) for _ in range(K + 1)]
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
            parent_ptr[k][i] = best_j

    # Backtrack ranges
    ranges = []
    cur = n
    for k in range(K, 0, -1):
        prev = parent_ptr[k][cur]
        ranges.append((prev, cur))
        cur = prev
    ranges.reverse()
    return K, ranges


def _sanitize_slug(text: str) -> str:
    s = re.sub(r"[^\u0621-\u064A0-9٠-٩\s]", "", text)
    s = re.sub(r"\s+", "_", s.strip())
    return s[:72].strip("_")


def build_balanced_plan(
    grouped_parents: list[tuple[int, list[dict]]],
    ranges: list[tuple[int, int]],
    canon_parents: dict[int, str],
) -> dict:
    """Construct complete canonical metadata for all K balanced content volumes + Volume (K+1) Indexes."""
    K = len(ranges)

    # First pass: count how many volumes each category appears in, to label continuations cleanly
    vol_cats_list = []
    cat_vol_occurrences = {}
    for vi, (l, r) in enumerate(ranges, 1):
        cats = []
        for idx in range(l, r):
            for it in grouped_parents[idx][1]:
                c = str(it.get("category_label") or "").strip()
                if c and (not cats or cats[-1] != c):
                    if c not in cats:
                        cats.append(c)
        vol_cats_list.append(cats)
        for c in cats:
            cat_vol_occurrences.setdefault(c, []).append(vi)

    volumes = []
    for vi, ((l, r), cats) in enumerate(zip(ranges, vol_cats_list), 1):
        v_items = [it for idx in range(l, r) for it in grouped_parents[idx][1]]
        p_ids = [grouped_parents[idx][0] for idx in range(l, r)]
        p_start, p_end = p_ids[0], p_ids[-1]
        sub_ids = [str(it["sub_id"]) for it in v_items]
        entries_cnt = sum(len(it.get("entries") or []) for it in v_items)
        sources_set = sorted({e.get("source_key") for it in v_items for e in (it.get("entries") or [])})

        vol_ord = ar_vol_ordinal(vi)
        vol_label = f"المجلد {vol_ord}"
        short_sym = f"مج{to_ar_num(vi)}"

        # Build concise subject from the volume's chapters
        short_cats = [CATEGORY_SHORT.get(c, c) for c in cats]
        if len(short_cats) == 1:
            c0 = cats[0]
            occ = cat_vol_occurrences[c0]
            if len(occ) > 1:
                part_idx = occ.index(vi) + 1
                subject = f"{short_cats[0]} (القسم {ar_vol_ordinal(part_idx)})"
            else:
                subject = short_cats[0]
        elif len(short_cats) == 2:
            subject = f"{short_cats[0]} و{short_cats[1]}"
        else:
            subject = f"{short_cats[0]} إلى {short_cats[-1]}"

        # Trim subject for narrow spine
        spine_short = subject if len(subject) <= 30 else short_cats[0]

        title = f"{vol_label}: {subject}"
        cats_joined = " • ".join(cats)
        subtitle = f"المسائل ({to_ar_num(p_start)}–{to_ar_num(p_end)}) • {cats_joined}"
        slug = _sanitize_slug(subject)
        base_name = f"تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_{vol_ord.replace(' ', '_')}_{slug}"

        # Concise scholarly back-cover blurb (lightly vocalized — المشكِل فقط)
        cats_desc_list = [CATEGORY_DESCRIPTIONS.get(c, c) for c in cats]
        if len(cats_desc_list) == 1:
            topic_prose = cats_desc_list[0]
        elif len(cats_desc_list) == 2:
            topic_prose = f"{cats_desc_list[0]}، و{cats_desc_list[1]}"
        else:
            topic_prose = "، و".join(cats_desc_list)

        back_blurb = (
            f"يرصد هذا {vol_label} من سلسلة «تطور المسائل الأصولية عند الحنابلة» المسار التاريخي والتحريري "
            f"لمباحث {topic_prose} (المسائل {to_ar_num(p_start)}–{to_ar_num(p_end)}؛ {to_ar_num(len(v_items))} مسألة جزئية)، "
            f"عبر استقراء {to_ar_num(entries_cnt)} نصاً حرفياً موثقاً من {to_ar_num(len(sources_set))} مصدراً حنبلياً أصيلاً "
            f"مرتبةً زمنياً عبر الأطوار الثلاثة للمذهب، متبوعةً بدراسة تحليلية رباعية المحاور تبرز تطور الصياغة والأقوال والمؤثرات واستقرار المذهب."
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
            "categories": cats,
            "parent_start": p_start,
            "parent_end": p_end,
            "parent_ids": p_ids,
            "first_sub_id": sub_ids[0],
            "last_sub_id": sub_ids[-1],
            "sub_count": len(v_items),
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
        "subtitle": "كشاف الآيات القرآنية • الأحاديث والآثار • الأعلام والفرق • الكتب • القواعد والضوابط • المسائل الأصولية • الثبت العام",
        "base_name": f"تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_{idx_ord.replace(' ', '_')}_الكشافات_العلمية_الجامعة",
        "categories": ["الكشافات العلمية الجامعة"],
        "parent_start": 1,
        "parent_end": 150,
        "parent_ids": [],
        "first_sub_id": "",
        "last_sub_id": "",
        "sub_count": 0,
        "entries_count": 0,
        "sources_count": 24,
        "source_keys": [],
        "is_index_volume": True,
        "back_blurb": (
            f"يمثل هذا {idx_label} المفتاح العلمي الجامع لمجلدات المتن الـ {to_ar_num(K)} من سلسلة "
            f"«تطور المسائل الأصولية عند الحنابلة» (١٥٠ مسألة أم، ٥٧٦ مسألة جزئية، ٧٦١١ نصاً موثقاً)؛ "
            f"ويشتمل على ستة كشافات محققة مطابقة لترقيم الصفحات الفعلي: الآيات القرآنية، والأحاديث والآثار، "
            f"والأعلام والفرق، والكتب والمصنفات، والقواعد والضوابط الأصولية والفقهية، والكشاف الهجائي والموضوعي "
            f"للمسائل، مذيلةً بالثبت العام للمصادر الـ ٢٤ على نمط شيكاغو."
        ),
    })

    return {
        "content_volumes_count": K,
        "total_volumes_count": idx_vol,
        "index_vol_num": idx_vol,
        "volumes": volumes,
    }


def build_content_volume_intro_paragraphs(spec: dict, total_content_vols: int) -> list[str]:
    """Generate 5 balanced, scholarly, lightly-vocalized (المشكِل فقط) introduction paragraphs
    tailored specifically to each balanced content volume.
    """
    vol_label = spec["vol_label"]
    cats = [clean_cat_label(c) for c in spec["categories"]]
    cats_desc_list = []
    for c in cats:
        d = CATEGORY_DESCRIPTIONS.get(c, c)
        if d not in cats_desc_list:
            cats_desc_list.append(d)
    if spec.get("topic_prose"):
        topic_prose = spec["topic_prose"]
    elif len(cats_desc_list) == 1:
        topic_prose = cats_desc_list[0]
    elif len(cats_desc_list) == 2:
        topic_prose = f"{cats_desc_list[0]}، و{cats_desc_list[1]}"
    else:
        topic_prose = "، و".join(cats_desc_list[:5])

    p_start_ar = to_ar_num(spec["parent_start"])
    p_end_ar = to_ar_num(spec["parent_end"])
    p_cnt_ar = to_ar_num(len(spec["parent_ids"]))
    s_cnt_ar = to_ar_num(spec["sub_count"])
    e_cnt_ar = to_ar_num(spec["entries_count"])
    src_cnt_ar = to_ar_num(spec["sources_count"])
    k_ar = to_ar_num(total_content_vols)

    return [
        (
            f"الحمد لله رب العالمين، والصلاة والسلام على أشرف الأنبياء والمرسلين، نبينا محمد وعلى آله وصحبه أجمعين. "
            f"أما بعد: فهذا هو {vol_label} من سلسلة «تطور المسائل الأصولية عند الحنابلة» ضمن «موسوعة الأصول الحنبلية»، "
            f"التي استقرأت مسائل علم أصول الفقه في المدرسة الحنبلية عبر {k_ar} مجلداً متوازناً للمتن ومجلداً ختامياً "
            f"للكشافات العلمية الجامعة، مرتبةً على نسق متن «مختصر التحرير» للإمام تقي الدين ابن النجار الفتوحي (ت ٩٧٢ هـ) "
            f"وأقسام الشرح الموحّد للموسوعة."
        ),
        (
            f"يختص هذا المجلد بدراسة المسار التاريخي والتحريري لمباحث {topic_prose}؛ وهي مباحث أصولية محورية "
            f"تتصل اتصالاً وثيقاً ببناء القواعد الاستنباطية وتحرير دلالات النصوص وتوجيه الروايات الفقهية في المذهب الحنبلي، "
            f"وقد حظيت بعناية بالغة وتنقيح متتابع لدى أئمة المذهب من لدن الإمام أحمد بن حنبل إلى متأخري المحققين."
        ),
        (
            f"يغطي هذا المجلد المسائل الأم من المسألة ({p_start_ar}) إلى المسألة ({p_end_ar})، بمجموع {p_cnt_ar} مسألة أم، "
            f"تتفرع عنها {s_cnt_ar} مسألة جزئية، موثقةً بـ {e_cnt_ar} نصاً حرفياً مستخرجاً من {src_cnt_ar} مصدراً حنبلياً أصيلاً "
            f"تنتظم الأطوار التاريخية الثلاثة للمذهب: طور التأسيس (من الإمام أحمد والقاضي أبي يعلى وأبي الخطاب وابن عقيل)، "
            f"وطور التوسط والتنقيح (من ابن قدامة وآل تيمية والطوفي وابن مفلح وابن رجب)، وطور الاستقرار والتحرير "
            f"(من ابن اللحام والجراعي والمرداوي وابن المبرد وصولاً إلى ابن النجار الفتوحي)."
        ),
        (
            f"وقد التزمنا في عرض كل مسألة جزئية نسقاً علمياً موحّداً: يفتتح ببطاقة تأصيلية تضم عبارة «مختصر التحرير» "
            f"وموضعها وتحرير محل النزاع، يليها جدول زمني رباعي الأعمدة يسوق النقولات الحنبلية كاملةً في محل المسألة "
            f"معزوةً إلى طبعاتها المعتمدة، وتُردف بدراسة تطورية رباعية المحاور ترصد تطور التحرير، وتطور الأقوال والروايات، "
            f"والمؤثرات الأصولية، وخلاصة استقرار المذهب. كما رُوعي في الضبط الطباعي إبقاء التشكيل المصحفي الكامل "
            f"للآيات القرآنية الكريمة وتمييزها بلون وقور وخط نسخي واضح، مع تخفيف التشكيل في غير القرآن ليقتصر على "
            f"المشكِل الفارق تيسيراً للقراءة، وختم المجلد بثبت مصادره على نمط شيكاغو وفهرس موضوعاته."
        ),
        (
            f"نسأل الله تعالى أن يبارك في هذا العمل، وأن يجعله نافعاً للباحثين وطلاب العلم، خالصاً لوجهه الكريم، "
            f"وما كان فيه من صواب فمن توفيق الله وفضله، وما كان من خطأ أو سهو فمن النفس والشيطان، ونرحب بكل ملحوظة "
            f"علمية أو استدراك نافع يسهم في تجويد الموسوعة وتقويمها. وصلى الله وسلم على نبينا محمد وعلى آله وصحبه أجمعين."
        ),
    ]


# ---------------------------------------------------------------------------
# Phase 2: Build HTML & DOCX for One Balanced Content Volume
# ---------------------------------------------------------------------------
def build_volume_html_and_structure(spec: dict, items: list, total_content_vols: int, canon_parents: dict[int, str]) -> tuple[str, list]:
    vol_num = spec["vol"]
    used_sources = set(spec["source_keys"])

    stats_line = (
        f"يشتمل هذا المجلد على {to_ar_num(len(spec['parent_ids']))} مسألة أم • "
        f"{to_ar_num(len(items))} مسألة جزئية • "
        f"{to_ar_num(spec['entries_count'])} نصاً حرفياً موثقاً من {to_ar_num(len(used_sources))} مصدراً حنبلياً"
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

    # Authentic introductions from scripts/tatawwur_intros.py (4-5p Project Intro for Vol 1; concise 4-para prefaces for Vols 2-11)
    from tatawwur_intros import PROJECT_INTRO, VOLUME_PREFACES
    if vol_num == 1:
        parts.append(build_project_intro_html("sec-preface", PROJECT_INTRO))
        toc_meta.append((1, "sec-preface", PROJECT_INTRO["title"]))
    else:
        intro_heading = f"مقدمة {spec['vol_label']}"
        intro_paras = VOLUME_PREFACES.get(vol_num) or build_content_volume_intro_paragraphs(spec, total_content_vols)
        parts.append(build_volume_intro_html("sec-preface", intro_heading, intro_heading, intro_paras))
        toc_meta.append((1, "sec-preface", intro_heading))

    current_cat = None
    current_parent = None
    cat_counter = 0

    for it in items:
        sid = str(it["sub_id"])
        pid = int(it["parent_id"])
        cat = clean_cat_label(it.get("category_label") or "")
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

        toc_meta.append((3, f"sub-{sid}", stitle))
        parts.append(_render_sub_issue_html(it, cat, stitle, loc))

    # Per-volume Chicago Style Bibliography (only sources cited in this volume, sorted alphabetically)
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


def build_volume_docx(
    spec: dict,
    items: list,
    anchor_pages: dict,
    toc_meta: list,
    out_path: str,
    total_content_vols: int,
    canon_parents: dict[int, str],
) -> None:
    vol_num = spec["vol"]
    used_sources = set(spec["source_keys"])
    stats_line = (
        f"يشتمل هذا المجلد على {to_ar_num(len(spec['parent_ids']))} مسألة أم • "
        f"{to_ar_num(len(items))} مسألة جزئية • "
        f"{to_ar_num(spec['entries_count'])} نصاً حرفياً موثقاً من {to_ar_num(len(used_sources))} مصدراً حنبلياً"
    )

    builder = DocxBookBuilder(
        vol_title=spec["title"],
        subtitle=spec["subtitle"],
        stats_line=stats_line,
        running_title=spec["title"],
    )

    from tatawwur_intros import PROJECT_INTRO, VOLUME_PREFACES
    if vol_num == 1:
        builder.add_project_introduction(PROJECT_INTRO)
    else:
        intro_heading = f"مقدمة {spec['vol_label']}"
        intro_paras = VOLUME_PREFACES.get(vol_num) or build_content_volume_intro_paragraphs(spec, total_content_vols)
        builder.add_volume_introduction(intro_heading, intro_paras)

    current_cat = None
    current_parent = None
    for it in items:
        sid = str(it["sub_id"])
        sid_ar = to_ar_num(sid)
        pid = int(it["parent_id"])
        cat = clean_cat_label(it.get("category_label") or "")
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

        builder.add_sub_issue_card(
            sid_ar=sid_ar,
            cat=cat,
            title=stitle,
            loc=loc,
            matn_paras=split_paragraphs(it.get("futuhi_matn") or ""),
            mahall_paras=split_paragraphs(it.get("mahall_niza") or ""),
        )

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

        ana = it.get("analysis") or {}
        axes_items = []
        for ax_key, ax_label in ANALYSIS_AXES:
            ax_val = str(ana.get(ax_key) or "")
            if ax_val.strip():
                axes_items.append((ax_key, ax_label, split_paragraphs(ax_val)))
        builder.add_analysis_card(axes_items)

    builder.add_chicago_bibliography(used_source_keys=used_sources)

    toc_rows = [
        (lvl, label, to_ar_num(anchor_pages.get(anc_id, "")))
        for lvl, anc_id, label in toc_meta
    ]
    toc_rows.append((1, "فهرس الموضوعات", to_ar_num(anchor_pages.get("sec-toc", ""))))
    builder.add_toc_section("فهرس الموضوعات", toc_rows)
    builder.save(out_path)


def export_single_balanced_volume(spec: dict, items: list, total_content_vols: int, canon_parents: dict[int, str]) -> dict:
    t0 = time.time()
    vol_num = spec["vol"]

    html_str, toc_meta = build_volume_html_and_structure(spec, items, total_content_vols, canon_parents)

    os.makedirs(PDF_DIR, exist_ok=True)
    os.makedirs(DOCX_DIR, exist_ok=True)
    pdf_path = os.path.join(PDF_DIR, spec["base_name"] + ".pdf")
    docx_path = os.path.join(DOCX_DIR, spec["base_name"] + ".docx")

    doc = weasyprint.HTML(string=html_str).render()
    total_pages = len(doc.pages)
    anchor_pages = {}
    for pg_idx, page in enumerate(doc.pages, 1):
        for anc in page.anchors.keys():
            if anc not in anchor_pages:
                anchor_pages[anc] = pg_idx

    doc.write_pdf(pdf_path)
    pdf_mb = os.path.getsize(pdf_path) / (1024 * 1024)

    build_volume_docx(spec, items, anchor_pages, toc_meta, docx_path, total_content_vols, canon_parents)
    docx_mb = os.path.getsize(docx_path) / (1024 * 1024)

    # Assemble exact page map for this balanced volume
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
            witness_map[f"{sid}|{sk}"] = {
                "vol": vol_num,
                "page": w_pg,
                "sub_id": sid,
                "source_key": sk,
            }

    seen_cats = []
    for it in items:
        c = clean_cat_label(it.get("category_label") or "")
        if not seen_cats or seen_cats[-1] != c:
            seen_cats.append(c)
    for ci, cname in enumerate(seen_cats, 1):
        c_start = anchor_pages.get(f"cat-{vol_num}-{ci}", 1)
        c_end = (
            anchor_pages.get(f"cat-{vol_num}-{ci + 1}", bib_page) - 1
            if ci < len(seen_cats)
            else bib_page - 1
        )
        category_map.append({
            "vol": vol_num,
            "category": cname,
            "start_page": c_start,
            "end_page": max(c_start, c_end),
        })

    elapsed = round(time.time() - t0, 1)
    print(
        f"  [vol_{vol_num:02d}] {spec['title']} | {total_pages}p | "
        f"PDF {pdf_mb:.2f} MB | DOCX {docx_mb:.2f} MB | {elapsed}s",
        flush=True,
    )

    return {
        "vol": vol_num,
        "title": spec["title"],
        "base_name": spec["base_name"],
        "total_pages": total_pages,
        "pdf_mb": round(pdf_mb, 2),
        "docx_mb": round(docx_mb, 2),
        "bib_page": bib_page,
        "toc_page": anchor_pages.get("sec-toc", total_pages),
        "sub_count": len(items),
        "witness_count": len(witness_map),
        "subs": sub_map,
        "parents": parent_map,
        "witnesses": witness_map,
        "categories": category_map,
    }


def clean_old_printed_outputs() -> None:
    """Remove old unbalanced PDFs, DOCXs, and cover thumbnails prior to writing balanced set."""
    for folder, pattern in (
        (PDF_DIR, "*.pdf"),
        (DOCX_DIR, "*.docx"),
        (os.path.join(REPO_DIR, "assets", "covers", "tatawwur"), "*.webp"),
        (os.path.join(REPO_DIR, "assets", "covers", "tatawwur"), "*.png"),
    ):
        if os.path.isdir(folder):
            for fp in glob.glob(os.path.join(folder, pattern)):
                os.remove(fp)


def main() -> int:
    parser = argparse.ArgumentParser(description="Export balanced (~600p) A4 Tatawwur volumes (PDF & DOCX).")
    parser.add_argument("--target-pages", type=int, default=600, help="Target page count per content volume (default: 600)")
    parser.add_argument("--workers", type=int, default=4, help="Parallel worker processes")
    parser.add_argument("--plan-only", action="store_true", help="Compute & save DP balance plan without exporting full books")
    parser.add_argument("--vols", nargs="*", type=int, help="Optional subset of balanced volume numbers (1..K) using existing plan")
    parser.add_argument("--page-map-out", default=DEFAULT_PAGE_MAP_PATH, help="Output JSON path for balanced page map")
    parser.add_argument("--keep-old", action="store_true", help="Do not delete old files before exporting")
    args = parser.parse_args()

    t_all = time.time()
    all_items = load_all_items_continuous()
    canon_parents = load_canonical_parent_titles()

    # Group strictly by parent_id 1..150
    by_parent = {}
    for it in all_items:
        pid = int(it["parent_id"])
        by_parent.setdefault(pid, []).append(it)
    grouped_parents = [(pid, by_parent[pid]) for pid in sorted(by_parent.keys())]

    if args.vols and os.path.exists(PRINTED_PLAN_PATH):
        plan = json.load(open(PRINTED_PLAN_PATH, encoding="utf-8"))
        print(f"Loaded existing balanced plan ({plan['content_volumes_count']} content vols + 1 index vol).", flush=True)
    else:
        weights = measure_all_parent_weights(grouped_parents, canon_parents, workers=args.workers)
        K, ranges = dp_balance_parents(grouped_parents, weights, target_pages=args.target_pages)
        plan = build_balanced_plan(grouped_parents, ranges, canon_parents)
        os.makedirs(os.path.dirname(PRINTED_PLAN_PATH), exist_ok=True)
        with open(PRINTED_PLAN_PATH, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)
        print(f"\nSaved DP balanced plan to {PRINTED_PLAN_PATH}: {K} content volumes + 1 index volume = {K+1} total", flush=True)
        for v in plan["volumes"]:
            if not v["is_index_volume"]:
                est_w = sum(weights[grouped_parents.index((pid, by_parent[pid]))] for pid in v["parent_ids"])
                print(
                    f"  Vol {v['vol']:2d} ({v['vol_label']}): parents {v['parent_start']:3d}–{v['parent_end']:3d} "
                    f"({len(v['parent_ids']):2d}p, {v['sub_count']:2d} subs, {v['entries_count']:4d} entries) "
                    f"| est ~{est_w + 8.5:.0f}p | {v['subject']}",
                    flush=True,
                )

    if args.plan_only:
        return 0

    content_specs = [v for v in plan["volumes"] if not v["is_index_volume"]]
    target_specs = [v for v in content_specs if (not args.vols or v["vol"] in args.vols)]
    total_content_vols = plan["content_volumes_count"]

    if not args.vols and not args.keep_old:
        clean_old_printed_outputs()
        print("Cleaned old unbalanced PDFs, DOCXs, and cover thumbnails.", flush=True)

    print(f"\nExporting {len(target_specs)} balanced volumes with {args.workers} workers...", flush=True)
    results = []
    with ProcessPoolExecutor(max_workers=min(args.workers, len(target_specs))) as ex:
        futs = {}
        for spec in target_specs:
            p_set = set(spec["parent_ids"])
            v_items = [it for it in all_items if int(it["parent_id"]) in p_set]
            futs[ex.submit(export_single_balanced_volume, spec, v_items, total_content_vols, canon_parents)] = spec["vol"]
        for fut in as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda r: r["vol"])

    # Merge with existing page map if partial re-export
    if args.vols and os.path.exists(args.page_map_out):
        merged = json.load(open(args.page_map_out, encoding="utf-8"))
    else:
        merged = {
            "content_volumes_count": total_content_vols,
            "index_vol_num": plan["index_vol_num"],
            "volumes": {},
            "subs": {},
            "parents": {},
            "witnesses": {},
            "categories": [],
        }

    for r in results:
        vn = r["vol"]
        merged["volumes"][str(vn)] = {
            "vol": vn,
            "title": r["title"],
            "base_name": r["base_name"],
            "total_pages": r["total_pages"],
            "pdf_mb": r["pdf_mb"],
            "docx_mb": r["docx_mb"],
            "bib_page": r["bib_page"],
            "toc_page": r["toc_page"],
            "sub_count": r["sub_count"],
            "witness_count": r["witness_count"],
        }
        merged["subs"].update(r["subs"])
        merged["parents"].update(r["parents"])
        merged["witnesses"].update(r["witnesses"])
        merged["categories"] = [c for c in merged["categories"] if c["vol"] != vn] + r["categories"]

        # Update interior_pages inside plan JSON
        for pv in plan["volumes"]:
            if pv["vol"] == vn:
                pv["interior_pages"] = r["total_pages"]

    merged["categories"].sort(key=lambda c: (c["vol"], c["start_page"]))

    with open(PRINTED_PLAN_PATH, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)

    os.makedirs(os.path.dirname(args.page_map_out), exist_ok=True)
    with open(args.page_map_out, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)

    pg_list = [merged["volumes"][str(v["vol"])]["total_pages"] for v in content_specs if str(v["vol"]) in merged["volumes"]]
    print(
        f"\nDONE in {time.time() - t_all:.1f}s! Page map saved to {args.page_map_out}\n"
        f"  Content volumes: {len(pg_list)} | Total interior pages: {sum(pg_list):,d} | "
        f"Min={min(pg_list) if pg_list else 0}p, Max={max(pg_list) if pg_list else 0}p, "
        f"Mean={sum(pg_list)/max(1,len(pg_list)):.1f}p\n"
        f"  Indexed: {len(merged['subs'])} subs, {len(merged['parents'])} parents, {len(merged['witnesses'])} witnesses",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
