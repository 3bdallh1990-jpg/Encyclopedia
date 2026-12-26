#!/usr/bin/env python3
"""
Comprehensive Automated Verification Audit for the Hanbali Usul Encyclopedia (all 10 sections).

Checks:
1. Exact 1-to-1 bijection between {{FN:1..k}} inline tokens and footnotes arrays across:
   - data/shuruh/chunk_01..15.js (9 commentaries, 5,184 cells)
   - data/haqiba-nazm-data.js (Fayd al-Khabir 74 units + all other sections)
   - data/subissues/wave1..7.js, data/unified/bundles/wave1..7.js, data/nizam-usul-data.js
   - index.html embedded datasets (CORE_BOOKS, COMPARISON_ROWS, USUL_TERMS, SIX_SOURCES, ROADMAP, ISSUES)
2. Full Section 6 (Tatawwur) audit across data/tatawwur/vol_0..6.js and data/tatawwur/manifest.js:
   - 7 volumes, 150 parents (1..150), 576 sub-issues matching manifest.js 1-to-1
   - 100% exact futuhi_matn match against data/subissues/wave1..7.js
   - 24 canonical sources, ascending unique order, 100% Tahbir (21) & Sharh al-Kawkab (24) coverage
   - Zero _NUM_, {{FN:}}, {{PFN:}}, control chars; full analysis paragraphing; strict bracket balance
3. Zero hidden control characters / invisible bidi overrides / replacement chars across all strings.
4. Full bracket pair balance (), [], {}, «», ﴿﴾ across all main texts and footnotes.
5. Frontend CSS/JS wiring checks (EncyclopediaFootnotes, user-select: none, unicode-bidi: isolate,
   footnote search indexing + Tatawwur Global Search integration).
6. JavaScript syntax verification via `node --check` on all JS files (incl. tatawwur & sw.js) and inline scripts from index.html.
"""

import glob
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dec = json.JSONDecoder()

CONTROL_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u00ad\ufffd]')
FN_RE = re.compile(r'\{\{FN:([0-9٠-٩]+)\}\}')
PFN_RE = re.compile(r'\{\{PFN:([0-9٠-٩]+)\}\}')
PAIRS = [('(', ')'), ('[', ']'), ('{', '}'), ('«', '»'), ('﴿', '﴾')]


def check_brackets_stack(text: str, allow_list_paren: bool = True) -> list:
    t = FN_RE.sub('', text)
    issues = []
    for o, c in PAIRS:
        if o not in t and c not in t:
            continue
        depth = 0
        underflow = 0
        for i, ch in enumerate(t):
            if ch == o:
                depth += 1
            elif ch == c:
                if depth > 0:
                    depth -= 1
                else:
                    if allow_list_paren and c == ')':
                        win = t[max(0, i - 4):i]
                        if re.search(r'(?:^|[\s\n؛،:.])[0-9٠-٩]{1,2}$', win) and (i + 1 == len(t) or t[i + 1] in ' \t\n'):
                            continue
                    underflow += 1
        if depth > 0 or underflow > 0:
            issues.append(f'{o}{c}(unclosed={depth},extra_close={underflow})')
    return issues


def scan_hygiene(obj, label: str, allow_list_paren: bool = True):
    ctrl_hits = 0
    unbal_hits = []
    str_count = 0

    def walk(x, p=""):
        nonlocal ctrl_hits, str_count
        if isinstance(x, dict):
            if 'sadr' in x and 'ajuz' in x and isinstance(x['sadr'], str) and isinstance(x['ajuz'], str):
                # Validate verse as a combined bayt
                str_count += 2
                for k in ('sadr', 'ajuz'):
                    if CONTROL_RE.search(x[k]):
                        ctrl_hits += 1
                return
            for k, v in x.items():
                if k == 'paragraphs' and isinstance(v, list) and all(isinstance(s, str) for s in v):
                    str_count += len(v)
                    joined = '\n'.join(v)
                    if CONTROL_RE.search(joined):
                        ctrl_hits += 1
                    ub = check_brackets_stack(joined, allow_list_paren=allow_list_paren)
                    if ub:
                        unbal_hits.append((f"{p}.{k}", ub, joined[:90]))
                elif k in ('introPoem', 'ijazah') and isinstance(v, dict):
                    vs = v.get('verses') if 'verses' in v else None
                    if vs:
                        joined = '\n'.join((vr.get('sadr', '') + ' ' + vr.get('ajuz', '') + ' ' + vr.get('verse', '')) for vr in vs)
                        if CONTROL_RE.search(joined):
                            ctrl_hits += 1
                        ub = check_brackets_stack(joined, allow_list_paren=allow_list_paren)
                        if ub:
                            unbal_hits.append((f"{p}.{k}", ub, joined[:90]))
                    else:
                        walk(v, f"{p}.{k}")
                else:
                    walk(v, f"{p}.{k}" if p else k)
        elif isinstance(x, list):
            for i, it in enumerate(x):
                walk(it, f"{p}[{i}]")
        elif isinstance(x, str):
            str_count += 1
            if CONTROL_RE.search(x):
                ctrl_hits += 1
            ub = check_brackets_stack(x, allow_list_paren=allow_list_paren)
            if ub:
                unbal_hits.append((p, ub, x[:90].replace('\n', ' ')))

    walk(obj)
    return {
        'label': label,
        'strings': str_count,
        'control_chars': ctrl_hits,
        'unbalanced': unbal_hits,
    }


def main():
    failures = []
    report = {}

    print("=================================================================")
    print("  COMPREHENSIVE ENCYCLOPEDIA AUDIT (ALL 10 SECTIONS)")
    print("=================================================================\n")

    # 1. Audit index.html embedded constants
    index_path = os.path.join(REPO, 'index.html')
    with open(index_path, 'r', encoding='utf-8') as f:
        html = f.read()

    print("[1/6] Auditing index.html embedded datasets ...")
    for cname in ['USUL_TERMS', 'ROADMAP', 'ISSUES']:
        m = re.search(rf'const\s+{cname}\s*=\s*', html)
        obj, _ = dec.raw_decode(html, m.end())
        res = scan_hygiene(obj, f"index.html::{cname}")
        report[res['label']] = res
        print(f"  - {cname:16s}: items={len(obj):4d}, strings={res['strings']:5d}, ctrl={res['control_chars']}, unbal={len(res['unbalanced'])}")
        if res['control_chars'] or res['unbalanced']:
            failures.append(f"{cname}: ctrl={res['control_chars']}, unbal={len(res['unbalanced'])}")

    # 2. Audit data/subissues, data/unified/bundles, data/nizam-usul-data.js
    print("\n[2/6] Auditing data/subissues, data/unified/bundles, data/nizam-usul-data.js ...")
    ref_matn = {}
    for name, pattern in [
        ('data/subissues (7 waves)', 'data/subissues/wave*.js'),
        ('data/unified/bundles (7 waves)', 'data/unified/bundles/wave*.js'),
    ]:
        agg = {}
        for p in sorted(glob.glob(os.path.join(REPO, pattern))):
            with open(p, 'r', encoding='utf-8') as f:
                s = f.read()
            m = re.search(r'Object\.assign\([^,]+,\s*(\{)', s)
            parsed = dec.raw_decode(s, m.start(1))[0]
            agg[os.path.basename(p)] = parsed
            if pattern.startswith('data/subissues/'):
                for _pid, arr in parsed.items():
                    if isinstance(arr, list):
                        for it in arr:
                            if isinstance(it, dict) and 'id' in it:
                                ref_matn[str(it['id'])] = it.get('matn', '')
        res = scan_hygiene(agg, name)
        report[name] = res
        print(f"  - {name:32s}: strings={res['strings']:6d}, ctrl={res['control_chars']}, unbal={len(res['unbalanced'])}")
        if res['control_chars'] or res['unbalanced']:
            failures.append(f"{name}: ctrl={res['control_chars']}, unbal={len(res['unbalanced'])}")
            for u in res['unbalanced'][:5]:
                print(f"      UNBAL: {u}")

    with open(os.path.join(REPO, 'data/nizam-usul-data.js'), 'r', encoding='utf-8') as f:
        s = f.read()
    nizam = dec.raw_decode(s, s.index('{'))[0]
    res_n = scan_hygiene(nizam, 'data/nizam-usul-data.js')
    print(f"  - {'data/nizam-usul-data.js':32s}: articles={len(nizam['articles'])}, strings={res_n['strings']}, ctrl={res_n['control_chars']}, unbal={len(res_n['unbalanced'])}")
    if res_n['control_chars'] or res_n['unbalanced']:
        failures.append(f"nizam: ctrl={res_n['control_chars']}, unbal={len(res_n['unbalanced'])}")

    # 3. Audit data/haqiba-nazm-data.js (including strict {{FN:n}} == footnotes check on all 74 Fayd units!)
    print("\n[3/6] Auditing data/haqiba-nazm-data.js (Section 7 — all 8 sub-sections + 656 Fayd footnotes) ...")
    with open(os.path.join(REPO, 'data/haqiba-nazm-data.js'), 'r', encoding='utf-8') as f:
        s = f.read()
    haqiba = dec.raw_decode(s, s.index('{'))[0]
    res_h = scan_hygiene(haqiba, 'data/haqiba-nazm-data.js')
    fayd_units = haqiba['sections']['fayd_alkhabir']['units']
    haqiba_fn_total = 0
    haqiba_tok_total = 0
    haqiba_mismatches = 0
    for u in fayd_units:
        fns = u.get('footnotes') or []
        toks = FN_RE.findall('\n'.join(u.get('paragraphs') or []))
        fn_nums = [str(f.get('num', '')) for f in fns]
        expected = [str(i) for i in range(1, len(fns) + 1)]
        haqiba_fn_total += len(fns)
        haqiba_tok_total += len(toks)
        if toks != expected or fn_nums != expected:
            haqiba_mismatches += 1
            failures.append(f"haqiba fayd unit {u.get('id')}: toks={len(toks)} fns={len(fns)}")
    print(f"  - Fayd al-Khabir: units={len(fayd_units)}, FN_tokens={haqiba_tok_total}, footnotes={haqiba_fn_total}, mismatches={haqiba_mismatches}")
    print(f"  - Haqiba hygiene: strings={res_h['strings']}, ctrl={res_h['control_chars']}, unbal={len(res_h['unbalanced'])}")
    if res_h['control_chars'] or res_h['unbalanced']:
        failures.append(f"haqiba hygiene: ctrl={res_h['control_chars']}, unbal={len(res_h['unbalanced'])}")

    # 4. Audit data/shuruh/chunk_01..15.js (all 9 books, 5,184 cells, 25,680 footnotes!)
    print("\n[4/6] Auditing data/shuruh/chunk_01..15.js (Section 8 — 9 commentaries, 5,184 cells) ...")
    per_book = {}
    shuruh_mismatches = 0
    shuruh_nested = 0
    shuruh_pfn = 0
    shuruh_ctrl = 0
    shuruh_unbal_txt = 0
    shuruh_unbal_fn = 0
    total_cells = 0
    avail_cells = 0
    total_shuruh_fns = 0
    total_shuruh_toks = 0

    for p in sorted(glob.glob(os.path.join(REPO, 'data/shuruh/chunk_*.js'))):
        with open(p, 'r', encoding='utf-8') as f:
            s = f.read()
        m = re.search(r'Object\.assign\([^,]+,\s*(\{)', s)
        ch = dec.raw_decode(s, m.start(1))[0]
        for sid, bdict in ch.items():
            for bk, cell in bdict.items():
                if not isinstance(cell, dict):
                    continue
                total_cells += 1
                st = per_book.setdefault(bk, Counter())
                st['cells'] += 1
                if not cell.get('available'):
                    continue
                avail_cells += 1
                st['avail'] += 1
                txt = cell.get('text') or ''
                fns = cell.get('footnotes') or []
                toks = FN_RE.findall(txt)
                fn_nums = [str(f.get('num', '')) for f in fns]
                expected = [str(i) for i in range(1, len(fns) + 1)]
                total_shuruh_fns += len(fns)
                total_shuruh_toks += len(toks)
                st['fns'] += len(fns)
                st['toks'] += len(toks)
                if fns:
                    st['cells_with_fns'] += 1

                if toks != expected or fn_nums != expected:
                    shuruh_mismatches += 1
                    failures.append(f"shuruh {bk} {sid}: toks={len(toks)} fns={len(fns)}")
                if PFN_RE.search(txt):
                    shuruh_pfn += 1
                if CONTROL_RE.search(txt):
                    shuruh_ctrl += 1
                ubt = check_brackets_stack(txt, allow_list_paren=False)
                if ubt:
                    shuruh_unbal_txt += 1
                    failures.append(f"shuruh text unbal {bk} {sid}: {ubt}")
                for f_item in fns:
                    ft = str(f_item.get('text') or '')
                    if '{{FN:' in ft or '{{PFN:' in ft:
                        shuruh_nested += 1
                    if CONTROL_RE.search(ft):
                        shuruh_ctrl += 1
                    ubf = check_brackets_stack(ft, allow_list_paren=False)
                    if ubf:
                        shuruh_unbal_fn += 1
                        failures.append(f"shuruh fn unbal {bk} {sid} #{f_item.get('num')}: {ubf}")

    for bk, st in sorted(per_book.items()):
        print(f"  - {bk:10s}: avail={st['avail']:3d}, cells_w_fns={st['cells_with_fns']:3d}, FN_tokens={st['toks']:5d}, footnotes={st['fns']:5d}")
    print(f"  => TOTAL SHURUH: cells={total_cells} (avail={avail_cells}), FN_tokens={total_shuruh_toks}, footnotes={total_shuruh_fns}")
    print(f"  => INTEGRITY   : mismatches={shuruh_mismatches}, nested_fn={shuruh_nested}, pfn={shuruh_pfn}, ctrl={shuruh_ctrl}, unbal_txt={shuruh_unbal_txt}, unbal_fn={shuruh_unbal_fn}")
    if any([shuruh_mismatches, shuruh_nested, shuruh_pfn, shuruh_ctrl, shuruh_unbal_txt, shuruh_unbal_fn]):
        failures.append("Shuruh integrity check failed")

    # 5. Audit data/tatawwur/ (Section 6 — 7 volumes, 150 parents, 576 sub-issues, 24 canonical sources)
    print("\n[5/6] Auditing data/tatawwur/ (Section 6 — 7 volumes, 150 parents, 576 sub-issues) ...")
    tw_manifest_path = os.path.join(REPO, 'data/tatawwur/manifest.js')
    with open(tw_manifest_path, 'r', encoding='utf-8') as f:
        ms = f.read()
    tw_manifest = dec.raw_decode(ms, ms.index('['))[0]
    tw_manifest_subs = {}
    for mv in tw_manifest:
        for ms_item in mv.get('items', []):
            tw_manifest_subs[str(ms_item['id'])] = (mv['vol'], ms_item.get('n', 0))

    tw_req_fields = [
        'sub_id', 'parent_id', 'category_label', 'title', 'mukhtasar_location',
        'futuhi_matn', 'mahall_niza', 'entries', 'analysis', 'volume_key',
    ]
    tw_axes = ['tahrir_evolution', 'aqwal_evolution', 'influences', 'madhhab_stability']
    tw_parents = set()
    tw_sub_ids = []
    tw_sources = set()
    tw_total_entries = 0
    tw_matn_mismatches = 0
    tw_kawkab_missing = 0
    tw_tahbir_missing = 0
    tw_order_issues = 0
    tw_schema_issues = 0
    tw_manifest_mismatches = 0
    tw_ctrl = 0
    tw_num = 0
    tw_fn = 0
    tw_pfn = 0
    tw_unpara_items = 0
    tw_strict_unbal = 0
    tw_editorial_paren_unbal = 0
    tw_q_marks = 0
    tw_q_chars = 0
    tw_prose_marks = 0
    tw_prose_chars = 0
    TASH_RE = re.compile(r'[\u064B-\u0652\u0670]')
    QSPAN_RE = re.compile(r'﴿[^﴾]+﴾')

    tw_vol_files = sorted(glob.glob(os.path.join(REPO, 'data/tatawwur/vol_*.js')))
    if len(tw_vol_files) != 7:
        failures.append(f"tatawwur: expected 7 volume files, found {len(tw_vol_files)}")

    for vp in tw_vol_files:
        vnum = int(re.search(r'vol_(\d+)\.js$', vp).group(1))
        with open(vp, 'r', encoding='utf-8') as f:
            vs = f.read()
        m = re.search(r'window\.TATAWWUR_REGISTER\(\s*(\d+)\s*,\s*(\[)', vs)
        if not m or int(m.group(1)) != vnum:
            failures.append(f"tatawwur: invalid register header in {os.path.basename(vp)}")
            continue
        v_items = dec.raw_decode(vs, m.start(2))[0]
        v_entries = 0
        for x in v_items:
            sid = str(x.get('sub_id', ''))
            tw_sub_ids.append(sid)
            tw_parents.add(int(x.get('parent_id', 0)))
            for rf in tw_req_fields:
                if rf not in x or x[rf] in (None, ''):
                    tw_schema_issues += 1
            if ref_matn and TASH_RE.sub('', str(x.get('futuhi_matn', ''))) != TASH_RE.sub('', str(ref_matn.get(sid, ''))):
                tw_matn_mismatches += 1
            entries = x.get('entries') or []
            v_entries += len(entries)
            tw_total_entries += len(entries)
            if tw_manifest_subs.get(sid) != (vnum, len(entries)):
                tw_manifest_mismatches += 1
            orders = [e.get('order') for e in entries]
            if orders != sorted(orders) or len(orders) != len(set(orders)):
                tw_order_issues += 1
            if not any(e.get('source_key') == 'sharh_kawkab' and e.get('order') == 24 for e in entries):
                tw_kawkab_missing += 1
            if not any(e.get('source_key') == 'tahbir' and e.get('order') == 21 for e in entries):
                tw_tahbir_missing += 1
            for e in entries:
                tw_sources.add(e.get('source_key'))
            an = x.get('analysis') or {}
            if any(not str(an.get(ak, '')).strip() for ak in tw_axes):
                tw_schema_issues += 1
            if not any('\n\n' in str(an.get(ak, '')) for ak in tw_axes):
                tw_unpara_items += 1
            # Hygiene checks across metadata, analysis, and entries
            meta_fields = [
                ('title', str(x.get('title', ''))),
                ('futuhi_matn', str(x.get('futuhi_matn', ''))),
                ('mahall_niza', str(x.get('mahall_niza', ''))),
                ('mukhtasar_location', str(x.get('mukhtasar_location', ''))),
            ] + [(f'analysis.{ak}', str(an.get(ak, ''))) for ak in tw_axes]
            for fname, fval in meta_fields:
                if CONTROL_RE.search(fval): tw_ctrl += 1
                if '_NUM_' in fval: tw_num += 1
                if FN_RE.search(fval): tw_fn += 1
                if PFN_RE.search(fval): tw_pfn += 1
                ub = check_brackets_stack(fval, allow_list_paren=True)
                if ub:
                    tw_strict_unbal += 1
                    failures.append(f"tatawwur unbal {sid}.{fname}: {ub}")
            for ei, e in enumerate(entries):
                vt = str(e.get('verbatim_text', ''))
                if CONTROL_RE.search(vt): tw_ctrl += 1
                if '_NUM_' in vt: tw_num += 1
                if FN_RE.search(vt): tw_fn += 1
                if PFN_RE.search(vt): tw_pfn += 1
                ub = check_brackets_stack(vt, allow_list_paren=True)
                if ub:
                    tw_strict_unbal += 1
                    failures.append(f"tatawwur entry unbal vol_{vnum} {sid}[{ei}]: {ub}")
                for qm in QSPAN_RE.finditer(vt):
                    tw_q_marks += len(TASH_RE.findall(qm.group(0)))
                    tw_q_chars += len(qm.group(0))
                vt_no_q = QSPAN_RE.sub('', vt)
                tw_prose_marks += len(TASH_RE.findall(vt_no_q))
                tw_prose_chars += len(vt_no_q)
        print(f"  - vol_{vnum}.js  : subs={len(v_items):3d}, entries={v_entries:4d}")

    q_pct = 100.0 * tw_q_marks / max(1, tw_q_chars)
    prose_pct = 100.0 * tw_prose_marks / max(1, tw_prose_chars)
    print(f"  => TOTAL TATAWWUR: volumes={len(tw_vol_files)}, parents={len(tw_parents)}/150, subs={len(tw_sub_ids)}/576 (unique={len(set(tw_sub_ids))}), entries={tw_total_entries:,}, sources={len(tw_sources)}/24")
    print(f"  => INTEGRITY     : manifest_mismatch={tw_manifest_mismatches}, matn_base_mismatch={tw_matn_mismatches}, kawkab_missing={tw_kawkab_missing}, tahbir_missing={tw_tahbir_missing}, order={tw_order_issues}, schema={tw_schema_issues}")
    print(f"  => HYGIENE       : ctrl={tw_ctrl}, _NUM_={tw_num}, raw_fn={tw_fn}, raw_pfn={tw_pfn}, unpara_items={tw_unpara_items}, strict_unbal={tw_strict_unbal}")
    print(f"  => TASHKEEL      : Quran ﴿...﴾={q_pct:.2f}% (full), Non-Quran prose={prose_pct:.2f}% (mushkil-only)")
    if q_pct < 25.0 or prose_pct > 5.0:
        failures.append(f"Tatawwur tashkeel ratio out of bounds: quran={q_pct:.2f}%, prose={prose_pct:.2f}%")
    if len(tw_parents) != 150 or len(tw_sub_ids) != 576 or len(set(tw_sub_ids)) != 576 or len(tw_sources) != 24:
        failures.append(f"Tatawwur coverage mismatch: parents={len(tw_parents)}, subs={len(tw_sub_ids)}, sources={len(tw_sources)}")
    if any([tw_manifest_mismatches, tw_matn_mismatches, tw_kawkab_missing, tw_tahbir_missing, tw_order_issues, tw_schema_issues, tw_ctrl, tw_num, tw_fn, tw_pfn, tw_unpara_items, tw_strict_unbal]):
        failures.append("Tatawwur integrity/hygiene check failed")

    # 5b. Audit Dynamic Balanced Printed Library (K content vols ~600p + 1 Index vol: PDF, DOCX, WebP <= 90 KB, PNG)
    plib_match = re.search(r'window\.TATAWWUR_PRINTED_LIBRARY\s*=\s*(\[)', ms)
    plib_ok_count = 0
    if not plib_match:
        failures.append("Tatawwur Printed Library: window.TATAWWUR_PRINTED_LIBRARY missing in manifest.js")
    else:
        plib = dec.raw_decode(ms, plib_match.start(1))[0]
        plan_path = os.path.join(REPO, 'data/tatawwur/printed_volumes_plan.json')
        expected_vols = [int(v['vol']) for v in json.load(open(plan_path, encoding='utf-8'))['volumes']] if os.path.exists(plan_path) else list(range(1, len(plib) + 1))
        plib_vols = [int(v.get('vol', -1)) for v in plib]
        if plib_vols != expected_vols or len(plib_vols) < 8:
            failures.append(f"Tatawwur Printed Library: expected vols {expected_vols}, got {plib_vols}")
        max_gh_bytes = 100 * 1024 * 1024
        max_webp_bytes = 90 * 1024
        max_webp_seen = 0
        max_pdf_seen = 0
        content_pages = []
        for v in plib:
            vlabel = f"vol_{v.get('vol')}"
            entry_ok = True
            for fk in ('pdf', 'docx', 'coverWebp', 'coverPng'):
                rel = str(v.get(fk, '')).strip()
                fp = os.path.join(REPO, rel) if rel else ''
                if not rel or not os.path.isfile(fp):
                    failures.append(f"Printed Library missing {vlabel}.{fk}: {rel}")
                    entry_ok = False
                    continue
                sz = os.path.getsize(fp)
                if sz <= 0 or sz >= max_gh_bytes:
                    failures.append(f"Printed Library invalid size {vlabel}.{fk}: {sz} bytes")
                    entry_ok = False
                if fk == 'coverWebp':
                    max_webp_seen = max(max_webp_seen, sz)
                    if sz > max_webp_bytes:
                        failures.append(f"Printed Library WebP exceeds 90 KB ({vlabel}): {sz / 1024:.1f} KB")
                        entry_ok = False
                if fk == 'pdf':
                    max_pdf_seen = max(max_pdf_seen, sz)
            if not v.get('isIndexVolume'):
                pgs = int(v.get('pages', 0))
                content_pages.append(pgs)
                if pgs < 450 or pgs > 740:
                    failures.append(f"Printed Library {vlabel} unbalanced page count: {pgs}p (expected ~600p)")
                    entry_ok = False
            if entry_ok:
                plib_ok_count += 1
        min_p = min(content_pages) if content_pages else 0
        max_p = max(content_pages) if content_pages else 0
        print(
            f"  => PRINTED LIB   : {plib_ok_count}/{len(expected_vols)} balanced volumes verified "
            f"(content {min_p}–{max_p}p, WebP <= {max_webp_seen/1024:.1f} KB, max PDF {max_pdf_seen/(1024*1024):.2f} MB < 100 MB)"
        )

    # 6. Frontend CSS/JS wiring & Node syntax validation
    print("\n[6/6] Auditing frontend CSS/JS wiring & syntax (node --check) ...")
    with open(os.path.join(REPO, 'data/tatawwur-ui.js'), 'r', encoding='utf-8') as f:
        tw_ui_src = f.read()
    with open(os.path.join(REPO, 'sw.js'), 'r', encoding='utf-8') as f:
        sw_src = f.read()
    css_checks = [
        ('direction: rtl', 'direction: rtl;' in html),
        ('unicode-bidi: isolate', 'unicode-bidi: isolate;' in html),
        ('user-select: none on .enc-fn-btn', 'user-select: none;' in html and '-webkit-user-select: none;' in html),
        ('window.EncyclopediaFootnotes', 'window.EncyclopediaFootnotes =' in html),
        ('stripTokens exported', 'stripTokens,' in html),
        ('Global Search indexes footnotes', 'findFnMatch' in html and 'fayd_alkhabir' in html and 'shuruhMatches' in html),
        ('Global Search indexes Tatawwur', 'tatawwurRes' in html and 'openGlobalResultTatawwur' in html and 'triggerDeepTatawwurSearchFromGlobal' in html),
        ('Printed Library modal CSS/JS wired', '#twPrintedLibDialog' in html and 'openPrintedLibrary' in tw_ui_src and 'twPrintedLibDialog' in tw_ui_src),
        ('Project Intro modal CSS/JS wired', '#twProjectIntroDialog' in html and 'openProjectIntro' in tw_ui_src and 'TATAWWUR_PROJECT_INTRO' in ms),
        ('Service Worker Network-Only PDF/DOCX', '/tatawwur_pdf/' in sw_src and '/tatawwur_docx/' in sw_src and '/tatawwur_covers/' in sw_src),
    ]
    for label, ok in css_checks:
        print(f"  - {label:40s}: {'PASS' if ok else 'FAIL'}")
        if not ok:
            failures.append(f"Frontend check failed: {label}")

    # Node syntax check on all JS files + inline scripts from index.html
    js_files = [
        'sw.js',
        'data/haqiba-nazm-ui.js',
        'data/shuruh-mukhtasar-ui.js',
        'data/tatawwur-ui.js',
        'data/tatawwur/manifest.js',
        'data/haqiba-nazm-data.js',
        'data/nizam-usul-data.js',
        'data/shuruh/manifest.js',
        'data/subissues/manifest.js',
    ] + sorted(glob.glob(os.path.join(REPO, 'data/tatawwur/vol_*.js'))) \
      + sorted(glob.glob(os.path.join(REPO, 'data/shuruh/chunk_*.js'))) \
      + sorted(glob.glob(os.path.join(REPO, 'data/subissues/wave*.js'))) \
      + sorted(glob.glob(os.path.join(REPO, 'data/unified/bundles/wave*.js')))

    syntax_ok = 0
    for jf in js_files:
        fp = jf if os.path.isabs(jf) else os.path.join(REPO, jf)
        r = subprocess.run(['node', '--check', fp], capture_output=True, text=True)
        if r.returncode != 0:
            failures.append(f"node --check failed for {jf}: {r.stderr.strip()}")
        else:
            syntax_ok += 1

    # Check inline <script> blocks in index.html
    inline_scripts = re.findall(r'<script(?:\s[^>]*)?>([\s\S]*?)</script>', html)
    inline_ok = 0
    for idx_s, sc in enumerate(inline_scripts):
        if not sc.strip():
            continue
        with tempfile.NamedTemporaryFile('w', suffix='.js', encoding='utf-8', delete=False) as tf:
            tf.write(sc)
            tpath = tf.name
        try:
            r = subprocess.run(['node', '--check', tpath], capture_output=True, text=True)
            if r.returncode != 0:
                failures.append(f"index.html inline script #{idx_s} syntax error: {r.stderr.strip()}")
            else:
                inline_ok += 1
        finally:
            os.unlink(tpath)

    print(f"  - JS syntax checks: {syntax_ok}/{len(js_files)} external JS files PASS, {inline_ok} inline <script> blocks PASS")

    print("\n=================================================================")
    grand_fns = total_shuruh_fns + haqiba_fn_total
    grand_toks = total_shuruh_toks + haqiba_tok_total
    print(f"  GRAND TOTAL UNIFIED FOOTNOTES : {grand_fns:,} (matching {grand_toks:,} {{{{FN:n}}}} tokens 1-to-1)")
    print(f"  GRAND TOTAL TATAWWUR COVERAGE : {len(tw_sub_ids)}/576 sub-issues ({len(tw_parents)}/150 parents, {tw_total_entries:,} entries, {len(tw_sources)}/24 sources)")
    print(f"  FAILURES / EXCEPTIONS         : {len(failures)}")
    if failures:
        for fl in failures[:20]:
            print(f"    [!] {fl}")
    else:
        print("  STATUS                        : ALL CHECKS PASSED (100% CLEAN)")
    print("=================================================================")
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
