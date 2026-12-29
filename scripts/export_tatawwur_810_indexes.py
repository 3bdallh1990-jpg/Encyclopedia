#!/usr/bin/env python3
"""Build and export the Final Master Scholarly Indexes Volume (PDF-ONLY)
for 'تطور المسائل الأصولية عند الحنابلة' on the pure [1]–[810] + intro + outro taxonomy.

Builds all 6 Scientific Indexes + Master Chicago Bibliography (24 sources):
  1. كشاف الآيات القرآنية الكريمة (Mushaf order)
  2. كشاف الأحاديث النبوية والآثار
  3. كشاف الأعلام والمذاهب والفرق
  4. كشاف الكتب والمصنفات
  5. كشاف القواعد والضوابط الأصولية والفقهية
  6. الكشاف الجامع لمسائل «مختصر التحرير» [١]–[٨١٠] (هجائياً وموضوعياً على أبواب ابن النجار الـ ١٢ وفصوله الـ ١٠٥)
  7. الثبت العام للمصادر الـ ٢٤ على نمط شيكاغو
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

import weasyprint

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from export_tatawwur_810_pdfs import (
    DEFAULT_PAGE_MAP_PATH,
    PLAN_810_PATH,
    PLAN_LEGACY_PATH,
    WORK_DIR,
    ar_axes_count_label,
    ar_axis_ordinal,
    format_key_short_ar,
    get_810_css,
    is_primary_group_item,
    load_tatawwur_810_all,
)
from export_tatawwur_vol8_indexes import (
    NBSP,
    first_arabic_letter,
    fold_pages,
    is_valid_quoted_hadith,
    load_tahbir_scholars,
    match_quran_fragment,
    norm_ar,
    norm_quran,
)
from tatawwur_print_common import (
    PDF_DIR,
    ar_sort_key,
    build_chicago_bib_html,
    build_cover_html,
    build_running_headers_html,
    build_volume_intro_html,
    esc,
    to_ar_num,
)
from vol8_dictionaries import (
    CANONICAL_ATHAR,
    CANONICAL_BOOKS,
    CANONICAL_HADITHS,
    CANONICAL_MAXIMS,
    SECTS_AND_SCHOOLS,
)

QURAN_CLEAN_PATH = os.path.join(WORK_DIR, "quran_clean.json")
QURAN_SIMPLE_PATH = os.path.join(WORK_DIR, "quran_simple.json")

VOL_SYM: dict[int, str] = {}


def load_quran_db_810() -> tuple[list, dict]:
    os.makedirs(WORK_DIR, exist_ok=True)
    for path, url in [
        (QURAN_CLEAN_PATH, "https://api.alquran.cloud/v1/quran/quran-simple-clean"),
        (QURAN_SIMPLE_PATH, "https://api.alquran.cloud/v1/quran/quran-simple"),
    ]:
        if not os.path.exists(path):
            print(f"Downloading {os.path.basename(path)}...", flush=True)
            urllib.request.urlretrieve(url, path)

    q_clean = json.load(open(QURAN_CLEAN_PATH, encoding="utf-8"))["data"]["surahs"]
    q_simp = json.load(open(QURAN_SIMPLE_PATH, encoding="utf-8"))["data"]["surahs"]

    ayahs = []
    for sc, ss in zip(q_clean, q_simp):
        snum = sc["number"]
        sname = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", sc["name"]).replace("سورة ", "").strip()
        for ac, as_ in zip(sc["ayahs"], ss["ayahs"]):
            anum = ac["numberInSurah"]
            tc = ac["text"]
            ts = as_["text"]
            if snum != 1 and anum == 1:
                tc = re.sub(r"^[\ufeff\s]*بسم الله الرحمن الرحيم\s*", "", tc)
                ts = re.sub(r"^[\ufeff\s]*بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ\s*", "", ts)
            nt = norm_quran(tc)
            ayahs.append((snum, sname, anum, nt, ts.strip()))

    word_idx = collections.defaultdict(list)
    for i, (_sn, _nm, _an, nt, _ts) in enumerate(ayahs):
        for w in set(nt.split()):
            if len(w) >= 2:
                word_idx[w].append(i)
    return ayahs, word_idx


def format_refs_html(vol_pages: dict[int, set[int]], max_ranges_per_vol: int = 14) -> str:
    chunks = []
    total_distinct = sum(len(ps) for ps in vol_pages.values())
    compact_mode = total_distinct > 90
    for v in sorted(vol_pages.keys()):
        ps = sorted(p for p in vol_pages[v] if p > 0)
        if not ps:
            continue
        sym = VOL_SYM.get(v, f"مج{to_ar_num(v)}")
        folded = fold_pages(ps)
        if compact_mode and len(folded) > max_ranges_per_vol:
            shown = folded[:8] + ["..."] + folded[-2:]
            pg_str = "، ".join(shown) + f" (في {to_ar_num(len(ps))} صفحة)"
        else:
            pg_str = "، ".join(folded)
        parts = pg_str.split("، ")
        first_unit = f'<span class="idx-ref-unit">{esc(sym)}/{NBSP}ص{NBSP}{esc(parts[0])}</span>'
        if len(parts) > 1:
            rest = "، ".join(parts[1:])
            chunks.append(f"{first_unit}، {esc(rest)}")
        else:
            chunks.append(first_unit)
    return "؛ ".join(chunks)


def build_all_indexes_810(page_map: dict, all_items: list[dict]) -> dict:
    t0 = time.time()
    ayahs, q_word_idx = load_quran_db_810()
    scholars_reg = load_tahbir_scholars()

    AR_BOUND_L = r"(?<![\u0621-\u064A])"
    AR_BOUND_R = r"(?![\u0621-\u064A])"

    compiled_scholars = [
        (name, death, re.compile(AR_BOUND_L + "(?:" + "|".join(f"(?:{p})" for p in pats) + ")" + AR_BOUND_R))
        for name, death, pats in scholars_reg
    ]
    compiled_sects = [
        (name, re.compile(AR_BOUND_L + "(?:" + "|".join(f"(?:{p})" for p in pats) + ")" + AR_BOUND_R))
        for name, pats in SECTS_AND_SCHOOLS
    ]
    compiled_books = []
    book_by_sk = {}
    for title, author, sk, pats in CANONICAL_BOOKS:
        pat_str = "|".join(f"(?:{p})" for p in pats)
        compiled_books.append((title, author, sk, re.compile(AR_BOUND_L + f"(?:{pat_str})" + AR_BOUND_R)))
        if sk:
            book_by_sk[sk] = (title, author)

    hadith_canon_norm = [(canon, [norm_ar(p) for p in pats]) for canon, pats in CANONICAL_HADITHS if pats]
    athar_canon_norm = [(canon, [norm_ar(p) for p in pats]) for canon, pats in CANONICAL_ATHAR if pats]
    maxim_canon_norm = [(canon, [norm_ar(p) for p in pats]) for canon, pats in CANONICAL_MAXIMS if pats]

    quran_index = {}
    quran_matched_occ = 0
    hadith_index = collections.defaultdict(lambda: collections.defaultdict(set))
    athar_index = collections.defaultdict(lambda: collections.defaultdict(set))
    scholar_index = {}
    sect_index = collections.defaultdict(lambda: collections.defaultdict(set))
    book_index = {}
    maxim_index = collections.defaultdict(lambda: collections.defaultdict(set))

    all_vols_data = collections.defaultdict(list)
    issue_map = page_map["issues"]
    witness_map = page_map["witnesses"]

    QURAN_RE = re.compile(r"﴿([^﴾]+)﴾")
    QUOTED_HADITH_RE = re.compile(
        r"(?:حديث|لقوله\s+(?:صلى الله عليه وسلم|عليه السلام|ﷺ)|قوله\s+(?:صلى الله عليه وسلم|عليه السلام|ﷺ)|"
        r"قال\s+(?:النبي|رسول الله)\s+(?:صلى الله عليه وسلم|ﷺ))\s*[:،]?\s*«([^»]{12,130})»"
    )
    QUOTED_AHMAD_RE = re.compile(
        r"(?:نص\s+الإمام\s+أحمد|قال\s+الإمام\s+أحمد|قال\s+أحمد)\s*(?:في\s+رواية\s+[\u0621-\u064A\s]{2,20})?[:،]?\s*«([^»]{10,120})»"
    )

    for it in all_items:
        if it.get("merged_into"):
            continue
        key = str(it["key"])
        iinfo = issue_map.get(key) or {"vol": 1, "start_page": 1, "analysis_page": 1}
        vn = int(iinfo["vol"])
        all_vols_data[vn].append(it)
        start_pg = int(iinfo["start_page"])
        ana_pg = int(iinfo.get("analysis_page", start_pg))
        short_lbl_ar = format_key_short_ar(it)

        segments = [
            (str(it.get("futuhi_matn") or ""), start_pg, None),
            (str(it.get("mahall_niza") or ""), start_pg, None),
        ]
        for idx_e, e in enumerate(it.get("entries") or [], 1):
            sk = str(e.get("source_key") or f"src{idx_e}")
            w_rec = witness_map.get(f"{key}|{idx_e}|{sk}") or {}
            w_pg = int(w_rec.get("page", start_pg))
            segments.append((str(e.get("verbatim_text") or ""), w_pg, sk))
            if sk in book_by_sk:
                btitle, bauth = book_by_sk[sk]
                rec = book_index.setdefault(btitle, {"author": bauth, "refs": collections.defaultdict(set)})
                rec["refs"][vn].add(w_pg)

        ana = it.get("analysis") or {}
        if ana:
            ana_blob = "\n".join(str(ana.get(k) or "") for k in ("tahrir_evolution", "aqwal_evolution", "influences", "madhhab_stability"))
            segments.append((ana_blob, ana_pg, None))

        for seg_text, pg, _sk in segments:
            if not seg_text:
                continue
            seg_norm = norm_ar(seg_text)

            for qm in QURAN_RE.finditer(seg_text):
                matched = match_quran_fragment(qm.group(1).strip(), ayahs, q_word_idx)
                if matched:
                    quran_matched_occ += 1
                    snum, sname, anum, _nt, simp_txt = matched
                    qkey = (snum, anum)
                    qrec = quran_index.get(qkey)
                    if qrec is None:
                        qrec = {
                            "surah_num": snum,
                            "surah_name": sname,
                            "ayah_num": anum,
                            "text": simp_txt,
                            "refs": collections.defaultdict(set),
                            "keys": set(),
                        }
                        quran_index[qkey] = qrec
                    qrec["refs"][vn].add(pg)
                    if it["kind"] == "issue":
                        qrec["keys"].add((int(it["issue_number"]), short_lbl_ar))

            for canon, npats in hadith_canon_norm:
                for np in npats:
                    if np in seg_norm:
                        hadith_index[canon][vn].add(pg)
                        break

            for hm in QUOTED_HADITH_RE.finditer(seg_text):
                cand = hm.group(1).strip()
                if not is_valid_quoted_hadith(cand):
                    continue
                cn = norm_ar(cand)
                if any(np in cn or cn in np for _c, nps in hadith_canon_norm for np in nps):
                    continue
                hadith_index[cand.strip(" .،؛:")][vn].add(pg)

            for canon, npats in athar_canon_norm:
                for np in npats:
                    if np in seg_norm:
                        athar_index[canon][vn].add(pg)
                        break
            for am in QUOTED_AHMAD_RE.finditer(seg_text):
                qtxt = am.group(1).strip(" .،؛:")
                if len(qtxt) >= 12 and not re.search(r"(?:ص\s|ج\s|المرداوي|ابن\s+مفلح)", qtxt):
                    qn = norm_ar(qtxt)
                    if not any(np in qn or qn in np for _c, nps in athar_canon_norm for np in nps):
                        athar_index[f"أثر الإمام أحمد بن حنبل رحمه الله: «{qtxt}»"][vn].add(pg)

            for sname, sdeath, srx in compiled_scholars:
                if srx.search(seg_text):
                    srec = scholar_index.get(sname)
                    if srec is None:
                        srec = {"death": sdeath, "refs": collections.defaultdict(set)}
                        scholar_index[sname] = srec
                    srec["refs"][vn].add(pg)

            for sect_name, srx in compiled_sects:
                if srx.search(seg_text):
                    sect_index[sect_name][vn].add(pg)

            for btitle, bauth, _bsk, brx in compiled_books:
                if brx.search(seg_text):
                    brec = book_index.get(btitle)
                    if brec is None:
                        brec = {"author": bauth, "refs": collections.defaultdict(set)}
                        book_index[btitle] = brec
                    brec["refs"][vn].add(pg)

            for mcanon, mpats in maxim_canon_norm:
                for mp in mpats:
                    if mp in seg_norm:
                        maxim_index[mcanon][vn].add(pg)
                        break

    cleaned_hadiths = {k: vmap for k, vmap in hadith_index.items() if vmap}
    elapsed = round(time.time() - t0, 1)
    print(
        f"Indexed all {len(all_vols_data)} balanced [1]–[810] content volumes in {elapsed}s:\n"
        f"  1. Quranic ayahs   : {len(quran_index)} unique ayahs (matched {quran_matched_occ})\n"
        f"  2A. Prophetic hadith: {len(cleaned_hadiths)} entries\n"
        f"  2B. Athar & Ahmad  : {len(athar_index)} entries\n"
        f"  3A. Scholars       : {len(scholar_index)} entries\n"
        f"  3B. Sects/Schools  : {len(sect_index)} entries\n"
        f"  4. Books           : {len(book_index)} entries\n"
        f"  5. Maxims/Rules    : {len(maxim_index)} entries",
        flush=True,
    )
    return {
        "quran": quran_index,
        "hadiths": cleaned_hadiths,
        "athar": athar_index,
        "scholars": scholar_index,
        "sects": sect_index,
        "books": book_index,
        "maxims": maxim_index,
        "all_vols_data": all_vols_data,
        "all_items": all_items,
        "page_map": page_map,
    }


def build_index_volume_preface_810(content_specs: list[dict], unified_groups_total: int = 159) -> list[str]:
    k_ar = to_ar_num(len(content_specs))
    g_ar = to_ar_num(unified_groups_total)
    return [
        (
            "الحمد لله رب العالمين، والصلاة والسلام على أشرف الأنبياء والمرسلين، نبينا محمد وعلى آله وصحبه أجمعين. "
            "أما بعد: فهذا هو المجلد الختامي من سلسلة «تطور المسائل الأصولية عند الحنابلة»، أُفرد ليكون المفتاح العلمي "
            f"الجامع لمجلدات المتن الـ {k_ar} المرتبة على التسلسل الصافي لمسائل «مختصر التحرير» من المسألة [١] إلى المسألة [٨١٠] "
            f"ومقدمة المتن وخاتمته، تحت أبواب الإمام ابن النجار الفتوحي الاثني عشر وفصوله المئة والخمسة، "
            f"وفق قاعدة منع التقطيع الزائد وتوحيد المباحث المترابطة ({g_ar} مسألة موحّدة مقسَّمة إلى محاور داخلية تحفظ النصوص حرفياً)."
        ),
        (
            "وقد اشتمل هذا المجلد على ستة كشافات علمية محققة، مطابقة لترقيم الصفحات الفعلي في المجلدات المطبوعة: "
            "أولها كشاف الآيات القرآنية الكريمة مرتباً على سور المصحف الشريف وآياته؛ "
            "وثانيها كشاف الأحاديث النبوية المرفوعة والآثار الموقوفة وروايات الإمام أحمد؛ "
            "وثالثها كشاف الأعلام والفرق والمذاهب؛ "
            "ورابعها كشاف الكتب والمصنفات؛ "
            "وخامسها كشاف القواعد والضوابط الأصولية والفقهية؛ "
            "وسادسها الكشاف الجامع لمسائل «مختصر التحرير» [١]–[٨١٠] ومحاورها الموحّدة (هجائياً وموضوعياً على الأبواب والفصول)."
        ),
        (
            "وخُتم المجلد بالثبت العام للمصادر الحنبلية الأربعة والعشرين المعتمدة في استقراء نصوص السلسلة، "
            "مرتباً هجائياً وموثقاً على نمط شيكاغو، ليكتمل بذلك بناء الموسوعة علماً وتوثيقاً وتيسيراً للباحثين."
        ),
    ]


def build_indexes_html_810(data: dict, plan: dict) -> tuple[str, list]:
    quran_idx = data["quran"]
    hadiths_idx = data["hadiths"]
    athar_idx = data["athar"]
    scholars_idx = data["scholars"]
    sects_idx = data["sects"]
    books_idx = data["books"]
    maxims_idx = data["maxims"]
    all_vols = data["all_vols_data"]
    pmap = data["page_map"]

    content_specs = [v for v in plan["volumes"] if not v.get("is_index_volume")]
    idx_spec = next(v for v in plan["volumes"] if v.get("is_index_volume"))
    K = len(content_specs)
    idx_label = idx_spec["vol_label"]
    idx_title = idx_spec["title"]
    idx_sub = idx_spec["subtitle"]
    unified_groups_total = int(plan.get("unified_groups_total") or idx_spec.get("unified_groups_count") or 0)

    total_pages_content = sum(v["total_pages"] for v in pmap["volumes"].values())
    stats_line = (
        f"كشافات جامعة لمجلدات المتن الـ {to_ar_num(K)} ({to_ar_num(total_pages_content)} صفحة مطبوعة) • "
        f"{to_ar_num(len(quran_idx))} آية قرآنية • "
        f"{to_ar_num(len(hadiths_idx) + len(athar_idx))} حديثاً وأثراً • "
        f"{to_ar_num(len(scholars_idx))} علماً • "
        f"{to_ar_num(len(books_idx))} مصنفاً • "
        f"{to_ar_num(len(maxims_idx))} قاعدة وضابطاً • ٨١٠ مسائل ({to_ar_num(unified_groups_total)} موحّدة)"
    )

    parts = [
        '<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">',
        f"<title>{esc(idx_title)}</title>",
        f"<style>{get_810_css()}</style>",
        "</head><body>",
        build_cover_html(idx_title, idx_sub, stats_line),
        build_running_headers_html(),
    ]

    toc_meta = []

    intro_heading = f"مقدمة {idx_label}"
    intro_paras = build_index_volume_preface_810(content_specs, unified_groups_total)
    parts.append(build_volume_intro_html("idx-intro", intro_heading, intro_heading, intro_paras))
    toc_meta.append((1, "idx-intro", intro_heading))

    # 1. Quranic Verses
    parts.append(
        '<div id="idx-b1" class="chapter-banner" data-chap="الباب الأول: كشاف الآيات القرآنية">'
        '<h1>الباب الأول: كشاف الآيات القرآنية</h1>'
        f'<div class="chapter-sub">مرتباً حسب ترتيب سور المصحف الشريف وآياته ({to_ar_num(len(quran_idx))} آية)</div>'
        '</div>'
    )
    toc_meta.append((1, "idx-b1", "الباب الأول: كشاف الآيات القرآنية"))

    by_surah = collections.defaultdict(list)
    for (snum, _anum), rec in sorted(quran_idx.items()):
        by_surah[(snum, rec["surah_name"])].append(rec)

    for (snum, sname), recs in sorted(by_surah.items()):
        parts.append(f'<div class="idx-surah-hdr">{esc(f"سورة {sname} ({to_ar_num(snum)})")}</div>')
        for rec in recs:
            atxt = rec["text"]
            if len(atxt) > 190:
                atxt = atxt[:187].rsplit(" ", 1)[0] + "..."
            anum_ar = to_ar_num(rec["ayah_num"])
            refs_html = format_refs_html(rec["refs"])
            iss_note = ""
            if rec["keys"] and len(rec["keys"]) <= 4:
                klist = sorted(rec["keys"], key=lambda x: x[0] if isinstance(x, tuple) else int(x))
                labels = [x[1] if isinstance(x, tuple) else f"[{to_ar_num(x)}]" for x in klist]
                iss_note = f" ({'، '.join(labels)})"
            parts.append(
                f'<p class="idx-entry">'
                f'<span class="idx-quran-ayah">﴿{esc(atxt)}﴾</span> '
                f'<span class="idx-head">[{anum_ar}]</span>: '
                f'<span class="idx-refs">{refs_html}{esc(iss_note)}</span>'
                '</p>'
            )

    # 2. Hadiths & Athar
    parts.append(
        '<div id="idx-b2" class="chapter-banner" data-chap="الباب الثاني: كشاف الأحاديث النبوية والآثار">'
        '<h1>الباب الثاني: كشاف الأحاديث النبوية والآثار</h1>'
        f'<div class="chapter-sub">{to_ar_num(len(hadiths_idx))} حديثاً مرفوعاً و{to_ar_num(len(athar_idx))} أثراً ورواية</div>'
        '</div>'
    )
    toc_meta.append((1, "idx-b2", "الباب الثاني: كشاف الأحاديث النبوية والآثار"))

    parts.append('<div id="idx-b2-1" class="idx-subchap">الفصل الأول: الأحاديث النبوية المرفوعة القولية والفعلية</div>')
    toc_meta.append((2, "idx-b2-1", "الفصل الأول: الأحاديث النبوية المرفوعة القولية والفعلية"))

    cur_letter = None
    for htxt, vmap in sorted(hadiths_idx.items(), key=lambda kv: ar_sort_key(kv[0])):
        ltr = first_arabic_letter(htxt)
        if ltr != cur_letter:
            cur_letter = ltr
            parts.append(f'<div class="idx-letter-hdr">حرف {esc(ltr)}</div>')
        parts.append(
            f'<p class="idx-entry"><span class="idx-head">«{esc(htxt)}»</span>: '
            f'<span class="idx-refs">{format_refs_html(vmap)}</span></p>'
        )

    parts.append('<div id="idx-b2-2" class="idx-subchap">الفصل الثاني: الآثار الموقوفة على الصحابة والتابعين وروايات الإمام أحمد</div>')
    toc_meta.append((2, "idx-b2-2", "الفصل الثاني: الآثار الموقوفة وروايات الإمام أحمد"))
    for atxt, vmap in sorted(athar_idx.items(), key=lambda kv: ar_sort_key(kv[0])):
        parts.append(
            f'<p class="idx-entry"><span class="idx-head">{esc(atxt)}</span>: '
            f'<span class="idx-refs">{format_refs_html(vmap)}</span></p>'
        )

    # 3. Scholars & Sects
    parts.append(
        '<div id="idx-b3" class="chapter-banner" data-chap="الباب الثالث: كشاف الأعلام والمذاهب والفرق">'
        '<h1>الباب الثالث: كشاف الأعلام والمذاهب والفرق</h1>'
        f'<div class="chapter-sub">{to_ar_num(len(scholars_idx))} علماً و{to_ar_num(len(sects_idx))} مذهباً وفرقة ومدرسة</div>'
        '</div>'
    )
    toc_meta.append((1, "idx-b3", "الباب الثالث: كشاف الأعلام والمذاهب والفرق"))

    parts.append('<div id="idx-b3-1" class="idx-subchap">الفصل الأول: الأعلام (الصحابة والأئمة وأصوليو الحنابلة وسائر العلماء)</div>')
    toc_meta.append((2, "idx-b3-1", "الفصل الأول: الأعلام"))

    cur_letter = None
    for sname, srec in sorted(scholars_idx.items(), key=lambda kv: ar_sort_key(kv[0])):
        ltr = first_arabic_letter(sname)
        if ltr != cur_letter:
            cur_letter = ltr
            parts.append(f'<div class="idx-letter-hdr">حرف {esc(ltr)}</div>')
        death_str = f"(ت {srec['death']})" if srec.get("death") else ""
        meta_html = f' <span class="idx-meta">{esc(death_str)}</span>' if death_str else ""
        parts.append(
            f'<p class="idx-entry"><span class="idx-head">{esc(sname)}</span>{meta_html}: '
            f'<span class="idx-refs">{format_refs_html(srec["refs"])}</span></p>'
        )

    parts.append('<div id="idx-b3-2" class="idx-subchap">الفصل الثاني: الفرق والطوائف والمدارس الأصولية والكلامية والنحوية</div>')
    toc_meta.append((2, "idx-b3-2", "الفصل الثاني: الفرق والطوائف والمدارس"))
    for sect_name, vmap in sorted(sects_idx.items(), key=lambda kv: ar_sort_key(kv[0])):
        parts.append(
            f'<p class="idx-entry"><span class="idx-head">{esc(sect_name)}</span>: '
            f'<span class="idx-refs">{format_refs_html(vmap)}</span></p>'
        )

    # 4. Books
    parts.append(
        '<div id="idx-b4" class="chapter-banner" data-chap="الباب الرابع: كشاف الكتب والمصنفات">'
        '<h1>الباب الرابع: كشاف الكتب والمصنفات</h1>'
        f'<div class="chapter-sub">المصادر الحنبلية الـ ٢٤ وسائر المصنفات الأصولية والفقهية واللغوية ({to_ar_num(len(books_idx))} كتاباً)</div>'
        '</div>'
    )
    toc_meta.append((1, "idx-b4", "الباب الرابع: كشاف الكتب والمصنفات"))

    cur_letter = None
    for btitle, brec in sorted(books_idx.items(), key=lambda kv: ar_sort_key(kv[0])):
        ltr = first_arabic_letter(btitle)
        if ltr != cur_letter:
            cur_letter = ltr
            parts.append(f'<div class="idx-letter-hdr">حرف {esc(ltr)}</div>')
        auth_str = f"— {brec['author']}" if brec.get("author") else ""
        meta_html = f' <span class="idx-meta">{esc(auth_str)}</span>' if auth_str else ""
        parts.append(
            f'<p class="idx-entry"><span class="idx-head">{esc(btitle)}</span>{meta_html}: '
            f'<span class="idx-refs">{format_refs_html(brec["refs"])}</span></p>'
        )

    # 5. Maxims & Rules
    parts.append(
        '<div id="idx-b5" class="chapter-banner" data-chap="الباب الخامس: كشاف القواعد والضوابط الأصولية والفقهية">'
        '<h1>الباب الخامس: كشاف القواعد والضوابط الأصولية والفقهية</h1>'
        f'<div class="chapter-sub">{to_ar_num(len(maxims_idx))} قاعدة وضابطاً مرتبة هجائياً</div>'
        '</div>'
    )
    toc_meta.append((1, "idx-b5", "الباب الخامس: كشاف القواعد والضوابط الأصولية والفقهية"))

    cur_letter = None
    for mtxt, vmap in sorted(maxims_idx.items(), key=lambda kv: ar_sort_key(kv[0])):
        ltr = first_arabic_letter(mtxt)
        if ltr != cur_letter:
            cur_letter = ltr
            parts.append(f'<div class="idx-letter-hdr">حرف {esc(ltr)}</div>')
        parts.append(
            f'<p class="idx-entry"><span class="idx-head">{esc(mtxt)}</span>: '
            f'<span class="idx-refs">{format_refs_html(vmap)}</span></p>'
        )

    # 6. Master Issues Index ([١]–[٨١٠] + 159 unified groups + مقدمة المتن + خاتمة الكتاب)
    parts.append(
        '<div id="idx-b6" class="chapter-banner" data-chap="الباب السادس: الفهرس التفصيلي لمسائل مختصر التحرير [١]–[٨١٠]">'
        '<h1>الباب السادس: الفهرس التفصيلي لمسائل «مختصر التحرير»</h1>'
        f'<div class="chapter-sub">مقدمة المتن • المسائل [١]–[٨١٠] ({to_ar_num(unified_groups_total)} مسألة موحّدة المحاور) • خاتمة الكتاب عبر مجلدات المتن الـ {to_ar_num(K)}</div>'
        '</div>'
    )
    toc_meta.append((1, "idx-b6", "الباب السادس: الفهرس التفصيلي لمسائل «مختصر التحرير» [١]–[٨١٠]"))

    # 6.1 Alphabetical index of all unified groups, their internal axes, and all independent issues
    parts.append('<div id="idx-b6-1" class="idx-subchap">الفصل الأول: الفهرس الهجائي لمسائل «مختصر التحرير» ومحاورها [١]–[٨١٠]</div>')
    toc_meta.append((2, "idx-b6-1", "الفصل الأول: الفهرس الهجائي للمسائل والمحاور [١]–[٨١٠]"))

    alpha_issues = []
    for spec in content_specs:
        vn = spec["vol"]
        sym = spec["short_sym"]
        for it in all_vols.get(vn, []):
            key = str(it["key"])
            iinfo = pmap["issues"].get(key, {})
            start_pg = int(iinfo.get("start_page", 1))
            clean_t = to_ar_num(str(it.get("title") or ""))
            short_lbl = format_key_short_ar(it)
            alpha_issues.append((clean_t, short_lbl, vn, sym, start_pg))
            if is_primary_group_item(it):
                axes_pgs = iinfo.get("axes_pages") or {}
                for ax in it.get("axes") or []:
                    ax_idx = int(ax["axis_index"])
                    ax_t = to_ar_num(str(ax.get("title") or "")).strip()
                    if not ax_t or ax_t == clean_t:
                        continue
                    ax_rng = to_ar_num(str(ax.get("range_label") or ""))
                    ax_pg = int(axes_pgs.get(str(ax_idx), start_pg))
                    ax_meta = f"{ax_rng} — ضمن {short_lbl}" if ax_rng else f"ضمن {short_lbl}"
                    alpha_issues.append((ax_t, ax_meta, vn, sym, ax_pg))

    alpha_issues.sort(key=lambda t: (ar_sort_key(t[0]), t[2], t[4]))
    cur_letter = None
    for clean_t, short_lbl, _vn, sym, pg in alpha_issues:
        ltr = first_arabic_letter(clean_t)
        if ltr != cur_letter:
            cur_letter = ltr
            parts.append(f'<div class="idx-letter-hdr">حرف {esc(ltr)}</div>')
        ref_html = f'<span class="idx-ref-unit">{esc(sym)}/{NBSP}ص{NBSP}{to_ar_num(pg)}</span>'
        parts.append(
            f'<p class="idx-entry"><span class="idx-head">{esc(clean_t)}</span> '
            f'<span class="idx-meta">{esc(short_lbl)}</span>: '
            f'<span class="idx-refs">{ref_html}</span></p>'
        )

    # 6.2 Thematic outline following Ibn al-Najjar's literal 12 books / 105 chapters (unified groups + axes)
    parts.append('<div id="idx-b6-2" class="idx-subchap">الفصل الثاني: الثبت الموضوعي الشامل على أبواب «مختصر التحرير» (مقدمة المتن ← [١]–[٨١٠] ← خاتمة الكتاب)</div>')
    toc_meta.append((2, "idx-b6-2", "الفصل الثاني: الثبت الموضوعي الشامل [١]–[٨١٠]"))

    for spec in content_specs:
        vn = spec["vol"]
        sym = spec["short_sym"]
        vinfo = pmap["volumes"].get(str(vn), {})
        vhdr = f"{spec['title']} — المسائل [{to_ar_num(spec['issue_start'])}]–[{to_ar_num(spec['issue_end'])}] ({to_ar_num(vinfo.get('total_pages', 0))} صفحة)"
        parts.append(f'<div class="idx-surah-hdr">{esc(vhdr)}</div>')

        cur_book = None
        cur_chap = None
        for it in all_vols.get(vn, []):
            key = str(it["key"])
            bt = to_ar_num(str(it.get("book_title") or ""))
            ct = to_ar_num(str(it.get("chapter_title") or ""))
            iinfo = pmap["issues"].get(key, {})
            pg = int(iinfo.get("start_page", 1))
            if bt and bt != cur_book:
                cur_book = bt
                cur_chap = None
                parts.append(f'<div class="outline-chap">{esc(bt)}</div>')
            if it["kind"] == "issue" and ct and ct != cur_chap:
                cur_chap = ct
                parts.append(f'<div class="outline-parent">{esc(ct)}</div>')
            short_lbl = format_key_short_ar(it)
            stitle = to_ar_num(str(it.get("title") or ""))
            pend_tag = " (بانتظار الشواهد)" if it.get("status") == "pending" else ""
            spg = f"{sym}/{NBSP}ص{NBSP}{to_ar_num(pg)}"
            if is_primary_group_item(it):
                axes = it.get("axes") or []
                axes_pgs = iinfo.get("axes_pages") or {}
                parts.append(
                    f'<p class="outline-sub"><strong>• {esc(short_lbl)} {esc(stitle)}</strong> '
                    f'<span style="color:#6B5335;font-size:9.5pt;">(موحّدة: {esc(ar_axes_count_label(len(axes)))})</span> — '
                    f'<span class="idx-ref-unit" style="color:#800020;font-weight:700;">{esc(spg)}</span></p>'
                )
                for ax in axes:
                    ax_idx = int(ax["axis_index"])
                    ax_rng = to_ar_num(str(ax.get("range_label") or ""))
                    ax_t = to_ar_num(str(ax.get("title") or ""))
                    ax_pg = int(axes_pgs.get(str(ax_idx), pg))
                    ax_spg = f"{sym}/{NBSP}ص{NBSP}{to_ar_num(ax_pg)}"
                    parts.append(
                        f'<p class="outline-sub" style="padding-right:16px;font-size:10.2pt;color:#44392F;">'
                        f'– المحور {esc(ar_axis_ordinal(ax_idx))} {esc(ax_rng)}: {esc(ax_t)} — '
                        f'<span class="idx-ref-unit" style="color:#800020;">{esc(ax_spg)}</span></p>'
                    )
            else:
                disp_lbl = stitle if short_lbl == stitle else f"{short_lbl} {stitle}"
                parts.append(
                    f'<p class="outline-sub">• {esc(disp_lbl)}{esc(pend_tag)} — '
                    f'<span class="idx-ref-unit" style="color:#800020;font-weight:700;">{esc(spg)}</span></p>'
                )

    # 7. Master Chicago Bibliography + TOC
    parts.append(build_chicago_bib_html("idx-bib"))
    toc_meta.append((1, "idx-bib", "الثبت العام للمصادر والمراجع المعتمدة (٢٤ مصدراً)"))

    toc_title = f"فهرس {idx_label}"
    parts.append(
        f'<div id="idx-toc" class="chapter-banner" data-chap="{esc(toc_title)}">'
        f'<h1>{esc(toc_title)}</h1>'
        '<div class="chapter-sub">الكشافات العلمية الجامعة</div>'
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
        f'<span class="toc-txt">{esc(toc_title)}</span>'
        '<a class="toc-pg" href="#idx-toc"></a>'
        '</div>'
    )
    parts.append('</div>')
    parts.append("</body></html>")
    return "\n".join(parts), toc_meta


def main() -> int:
    parser = argparse.ArgumentParser(description="Build & export Final Master Scholarly Indexes Volume (PDF-only).")
    parser.add_argument("--page-map", default=DEFAULT_PAGE_MAP_PATH)
    args = parser.parse_args()

    if not os.path.exists(PLAN_810_PATH):
        raise SystemExit(f"ERROR: Missing {PLAN_810_PATH}. Run export_tatawwur_810_pdfs.py first.")
    if not os.path.exists(args.page_map):
        raise SystemExit(f"ERROR: Missing {args.page_map}. Run export_tatawwur_810_pdfs.py first.")

    plan = json.load(open(PLAN_810_PATH, encoding="utf-8"))
    VOL_SYM.clear()
    for v in plan["volumes"]:
        VOL_SYM[int(v["vol"])] = v["short_sym"]

    idx_spec = next(v for v in plan["volumes"] if v.get("is_index_volume"))
    page_map = json.load(open(args.page_map, encoding="utf-8"))
    _manifest, all_items = load_tatawwur_810_all()

    t0 = time.time()
    data = build_all_indexes_810(page_map, all_items)
    html_str, toc_meta = build_indexes_html_810(data, plan)

    os.makedirs(PDF_DIR, exist_ok=True)
    pdf_path = os.path.join(PDF_DIR, idx_spec["base_name"] + ".pdf")
    print(f"Rendering {idx_spec['vol_label']} PDF with WeasyPrint...", flush=True)
    doc = weasyprint.HTML(string=html_str).render()
    total_pages = len(doc.pages)
    anchor_pages = {}
    for pg_idx, page in enumerate(doc.pages, 1):
        for anc in page.anchors.keys():
            if anc not in anchor_pages:
                anchor_pages[anc] = pg_idx
    doc.write_pdf(pdf_path)
    pdf_mb = round(os.path.getsize(pdf_path) / (1024 * 1024), 2)

    unified_groups_cnt = sum(1 for it in all_items if is_primary_group_item(it))
    grouped_issues_cnt = sum(len(it.get("merged_issues") or []) for it in all_items if is_primary_group_item(it))
    independent_issues_cnt = 810 - grouped_issues_cnt

    idx_spec["interior_pages"] = total_pages
    idx_spec["pdf_mb"] = pdf_mb
    idx_spec["index_counts"] = {
        "quran_ayahs": len(data["quran"]),
        "hadiths_marfu": len(data["hadiths"]),
        "athar_mawquf_ahmad": len(data["athar"]),
        "scholars": len(data["scholars"]),
        "sects_schools": len(data["sects"]),
        "books": len(data["books"]),
        "maxims": len(data["maxims"]),
        "issues_total": 810,
        "issues_covered": 640,
        "issues_pending": 170,
        "unified_groups": unified_groups_cnt,
        "grouped_issues": grouped_issues_cnt,
        "independent_issues": independent_issues_cnt,
        "bibliography_sources": 24,
    }

    for pth in (PLAN_810_PATH, PLAN_LEGACY_PATH):
        with open(pth, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)

    meta_out = os.path.join(WORK_DIR, "vol_index_summary_810.json")
    with open(meta_out, "w", encoding="utf-8") as f:
        json.dump(
            {
                "index_vol_num": idx_spec["vol"],
                "title": idx_spec["title"],
                "total_pages": total_pages,
                "pdf_mb": pdf_mb,
                "counts": idx_spec["index_counts"],
                "section_pages": {anc: anchor_pages.get(anc) for _lvl, anc, _lbl in toc_meta} | {"idx-toc": anchor_pages.get("idx-toc")},
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    print(
        f"\nDONE {idx_spec['title']} in {time.time() - t0:.1f}s! {total_pages}p | PDF {pdf_mb:.2f} MB",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
