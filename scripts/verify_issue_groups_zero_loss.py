#!/usr/bin/env python3
"""Independent Zero-Loss & Consistency Verifier for ALL Active Unified Issue Groups across:
  1. data/tatawwur_810/ (SHA-256 verbatim comparison against pre-merge git baselines + chronological ordering)
  2. data/shuruh_810/   (segment preservation + global & per-axis {{FN:n}} balance + external isReference integrity)
  3. data/mutairi_810/  (all grouped & independent issues intact + SUG-20261219-7380 creedal fix)
  4. data/issue_groups_map.json <-> data/issue-groups-map.js exact parity & resolveKey routing
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FN_TOKEN_RX = re.compile(r"\{\{FN:([0-9٠-٩]+)\}\}")
AR_TO_ASCII = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
BOOK_KEYS = ["kawkab", "dhukhr", "saadi", "uthaymeen", "ruhayli", "hamad", "hazimi", "tahbir", "ithaf"]

# Clean pre-merge git commits for exact SHA-256 baseline verification per batch
BATCH_BASELINES = {
    "2-a": "6717d02",
    "2-b": "c8f4d15",
    "3-a": "3ee9ff5",
    "3-b": "65cfa77",
    "4-a": "1bb60a0",
    "4-b": "7519b7b",
    "5": "df76b7b",
    "6": "f753587",
    "7-a": "81c2ef2",
    "7-b": "7ef32fc",
    "8-a": "3059df7",
    "8-b": "bc7cbe4",
    "9-a": "afe7891",
    "9-b": "4f1aaf4",
    "10": "517f701",
    "11": "5bf23d5",
    "12": "6b4fbed",
    "13": "c92cb6a",
}


def sha256(s: str) -> str:
    return hashlib.sha256(str(s or "").encode("utf-8")).hexdigest()


def eval_js_string(code: str) -> dict[str, Any]:
    script = r"""
const vm = require('vm');
let buf = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', d => buf += d);
process.stdin.on('end', () => {
  const ctx = { window: {}, globalThis: {} };
  ctx.self = ctx.window;
  vm.createContext(ctx);
  vm.runInContext(buf, ctx);
  process.stdout.write(JSON.stringify(ctx.window));
});
"""
    proc = subprocess.run(["node", "-e", script], input=code, capture_output=True, text=True, check=True)
    return json.loads(proc.stdout)


def git_show(ref: str, rel_path: str) -> str:
    proc = subprocess.run(
        ["git", "show", f"{ref}:{rel_path}"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def verify_tatawwur_groups(active_groups: list[dict[str, Any]]) -> None:
    cache_base: dict[tuple[str, str], dict[str, Any]] = {}
    cache_cur: dict[str, dict[str, Any]] = {}

    total_verified_entries = 0
    for group in active_groups:
        book_idx = int(group["book_index"])
        rel = f"data/tatawwur_810/book_{book_idx:02d}.js"
        base_ref = BATCH_BASELINES.get(str(group.get("batch") or "2-a"), "main")

        if (base_ref, rel) not in cache_base:
            cache_base[(base_ref, rel)] = eval_js_string(git_show(base_ref, rel))["TATAWWUR_810_DATA"]
        if rel not in cache_cur:
            cache_cur[rel] = eval_js_string((ROOT / rel).read_text(encoding="utf-8"))["TATAWWUR_810_DATA"]

        base_data = cache_base[(base_ref, rel)]
        cur_data = cache_cur[rel]

        member_nums = [int(n) for n in group["issue_numbers"]]
        pre_hashes = []
        for n in member_nums:
            for e in base_data[str(n)].get("entries") or []:
                pre_hashes.append(sha256(e.get("verbatim_text", "")))

        primary = cur_data[str(group["primary_key"])]
        post_entries = primary.get("entries") or []
        post_hashes = [sha256(e.get("verbatim_text", "")) for e in post_entries]

        expected_axes = [int(a["expected_tatawwur_entries"]) for a in group["axes"]]
        expected_total = sum(expected_axes)

        assert len(pre_hashes) == expected_total, (
            f"{group['group_id']}: expected {expected_total} baseline entries, got {len(pre_hashes)}"
        )
        assert len(post_hashes) == expected_total, (
            f"{group['group_id']}: expected {expected_total} merged entries, got {len(post_hashes)}"
        )
        assert sorted(pre_hashes) == sorted(post_hashes), f"SHA-256 multiset mismatch in {group['group_id']}!"

        axes = primary.get("axes") or []
        actual_axes = [int(a["entries_count"]) for a in axes]
        assert actual_axes == expected_axes, f"{group['group_id']}: axis counts {actual_axes} != {expected_axes}"

        # Chronological scholar order within every axis
        for ax in axes:
            ax_idx = int(ax["axis_index"])
            orders = [int(e.get("order") or 99) for e in post_entries if int(e.get("axis_index") or 0) == ax_idx]
            assert orders == sorted(orders), f"{group['group_id']} axis {ax_idx} not sorted chronologically!"

        # Secondary stubs have 0 duplicated entries
        for n in member_nums:
            if n == int(group["primary_issue"]):
                continue
            sec = cur_data[str(n)]
            assert sec.get("merged_into") == str(group["primary_key"]), f"[{n}] bad merged_into"
            assert len(sec.get("entries") or []) == 0, f"[{n}] still has duplicated entries"

        total_verified_entries += len(post_hashes)

    # Book 1 invariants: [10-11] -> [1-9] Axis 4 + 10 independent issues
    tw_b1 = cache_cur["data/tatawwur_810/book_01.js"]
    refs_10 = tw_b1["10"].get("linked_witness_refs") or []
    assert any(str(r.get("primary_key")) == "1" and int(r.get("primary_axis_index") or 0) == 4 for r in refs_10)
    assert not any(str(r.get("primary_key")) in ("10", "11") for r in refs_10)
    for indep in (12, 29, 30, 31, 32, 35, 36, 39, 40, 41):
        assert not tw_b1[str(indep)].get("merged_into") and not tw_b1[str(indep)].get("group_id")

    # Book 2 Batch 3-a & 3-b invariants: [42..56] pending & unmerged + independent issues + [102]->[99-100]:ax1
    if "data/tatawwur_810/book_02.js" in cache_cur:
        tw_b2 = cache_cur["data/tatawwur_810/book_02.js"]
        for pend in range(42, 57):
            assert not tw_b2[str(pend)].get("merged_into") and not tw_b2[str(pend)].get("group_id")
        for indep in (63, 64, 68, 73, 77, 92, 101, 102, 107, 108, 109, 117, 121, 129, 133):
            assert not tw_b2[str(indep)].get("merged_into") and not tw_b2[str(indep)].get("group_id")
        refs_102 = tw_b2["102"].get("linked_witness_refs") or []
        assert any(str(r.get("primary_key")) == "99" and int(r.get("primary_axis_index") or 0) == 1 for r in refs_102), (
            f"tt[102] external ref not updated to [99-100]:ax1: {refs_102}"
        )

    # Book 3 Batch 4-a & 4-b invariants: 25 pending & 29 independent issues untouched + [217]->[215-216]:ax1
    if "data/tatawwur_810/book_03.js" in cache_cur:
        tw_b3 = cache_cur["data/tatawwur_810/book_03.js"]
        for pend in (
            135, 136, 137, 139, 140, 154, 159, 167, 168, 169, 172, 173, 174, 176,
            197, 203, 207, 210, 211, 212, 220, 221, 223, 226, 228,
        ):
            assert not tw_b3[str(pend)].get("merged_into") and not tw_b3[str(pend)].get("group_id")
        for indep in (
            134, 138, 141, 144, 147, 148, 149, 150, 153, 157, 158, 166, 175, 177, 180,
            189, 196, 204, 205, 206, 208, 209, 213, 214, 217, 218, 219, 222, 227,
        ):
            assert not tw_b3[str(indep)].get("merged_into") and not tw_b3[str(indep)].get("group_id")
        refs_217 = tw_b3["217"].get("linked_witness_refs") or []
        assert any(str(r.get("primary_key")) == "215" and int(r.get("primary_axis_index") or 0) == 1 for r in refs_217), (
            f"tt[217] external ref not updated to [215-216]:ax1: {refs_217}"
        )

    # Book 4 Batch 5 invariants: 10 pending & 27 independent issues untouched (incl. [267] & [268] Option A)
    if "data/tatawwur_810/book_04.js" in cache_cur:
        tw_b4 = cache_cur["data/tatawwur_810/book_04.js"]
        for pend in (252, 253, 260, 269, 272, 283, 284, 285, 286, 287):
            assert not tw_b4[str(pend)].get("merged_into") and not tw_b4[str(pend)].get("group_id")
        for indep in (
            229, 234, 238, 242, 245, 248, 249, 256, 257, 258, 259, 261, 262, 263,
            266, 267, 268, 270, 271, 273, 274, 275, 276, 277, 278, 279, 282,
        ):
            assert not tw_b4[str(indep)].get("merged_into") and not tw_b4[str(indep)].get("group_id")

    # Book 5 Batch 6 invariants: 41 pending & 21 independent issues untouched + [310]->[308-309] & [356]->[353-354] refs
    if "data/tatawwur_810/book_05.js" in cache_cur:
        tw_b5 = cache_cur["data/tatawwur_810/book_05.js"]
        for pend in (
            288, 290, 291, 292, 293, 294, 295, 296, 297, 299, 301, 304, 305, 307,
            313, 317, 318, 320, 321, 322, 325, 327, 332, 333, 334, 338, 339, 341,
            345, 346, 347, 348, 349, 350, 352, 355, 357, 358, 359, 364, 366,
        ):
            assert not tw_b5[str(pend)].get("merged_into") and not tw_b5[str(pend)].get("group_id")
        for indep in (
            289, 298, 300, 302, 303, 306, 314, 319, 326, 340, 344, 351, 356, 360,
            361, 362, 363, 365, 369, 370, 373,
        ):
            assert not tw_b5[str(indep)].get("merged_into") and not tw_b5[str(indep)].get("group_id")
        refs_356 = tw_b5["356"].get("linked_witness_refs") or []
        assert any(str(r.get("primary_key")) == "353" for r in refs_356), f"tt[356] missing ref to [353-354]: {refs_356}"
        refs_310 = tw_b5["310"].get("linked_witness_refs") or []
        assert any(str(r.get("primary_key")) == "308" for r in refs_310), f"tt[310] missing ref to [308-309]: {refs_310}"

    # Book 6 Batch 7-a & 7-b invariants: 9 pending & 21 independent issues untouched
    if "data/tatawwur_810/book_06.js" in cache_cur:
        tw_b6 = cache_cur["data/tatawwur_810/book_06.js"]
        for pend in (405, 406, 411, 418, 423, 428, 429, 447, 448):
            assert not tw_b6[str(pend)].get("merged_into") and not tw_b6[str(pend)].get("group_id")
        for indep in (
            381, 382, 383, 384, 391, 392, 393, 398, 401,
            409, 410, 412, 417, 419, 420, 424, 425, 430, 434, 435, 446,
        ):
            assert not tw_b6[str(indep)].get("merged_into") and not tw_b6[str(indep)].get("group_id")

    # Book 7 Batch 8-a & 8-b invariants: 5 pending & 22 independent issues untouched
    if "data/tatawwur_810/book_07.js" in cache_cur:
        tw_b7 = cache_cur["data/tatawwur_810/book_07.js"]
        for pend in (454, 466, 483, 484, 485):
            assert not tw_b7[str(pend)].get("merged_into") and not tw_b7[str(pend)].get("group_id")
        for indep in (
            462, 463, 464, 465, 467, 468, 477, 482, 486, 489, 490, 491, 492, 493,
            498, 499, 502, 506, 507, 520, 521, 528,
        ):
            assert not tw_b7[str(indep)].get("merged_into") and not tw_b7[str(indep)].get("group_id")

    # Book 8 Batch 9-a & 9-b invariants: 1 pending [542] & 17 independent issues untouched
    if "data/tatawwur_810/book_08.js" in cache_cur:
        tw_b8 = cache_cur["data/tatawwur_810/book_08.js"]
        assert not tw_b8["542"].get("merged_into") and not tw_b8["542"].get("group_id")
        for indep in (
            529, 530, 535, 536, 537, 556, 559,
            565, 570, 573, 574, 578, 579, 580, 581, 582, 583,
        ):
            assert not tw_b8[str(indep)].get("merged_into") and not tw_b8[str(indep)].get("group_id")

    # Book 10 Batch 11 invariants: 11 pending & 27 independent issues untouched
    if "data/tatawwur_810/book_10.js" in cache_cur:
        tw_b10 = cache_cur["data/tatawwur_810/book_10.js"]
        for pend in (694, 695, 696, 699, 700, 701, 702, 703, 704, 706, 707):
            assert not tw_b10[str(pend)].get("merged_into") and not tw_b10[str(pend)].get("group_id")
        for indep in (
            661, 662, 663, 664, 665, 666, 667, 668, 669, 670, 671, 672, 673, 674,
            679, 680, 681, 682, 683, 684, 685, 686, 687, 688, 689, 705, 708,
        ):
            assert not tw_b10[str(indep)].get("merged_into") and not tw_b10[str(indep)].get("group_id")

    # Book 11 Batch 12 invariants: 25 pending & 27 independent issues untouched
    if "data/tatawwur_810/book_11.js" in cache_cur:
        tw_b11 = cache_cur["data/tatawwur_810/book_11.js"]
        for pend in (
            711, 728, 729, 730, 731, 734, 743, 744, 745, 747, 748, 750, 751, 754,
            761, 762, 763, 764, 765, 766, 767, 768, 769, 771, 786,
        ):
            assert not tw_b11[str(pend)].get("merged_into") and not tw_b11[str(pend)].get("group_id")
        for indep in (
            712, 713, 714, 715, 716, 717, 718, 719, 720, 721, 722, 723, 724, 725,
            726, 727, 735, 736, 746, 749, 752, 753, 770, 775, 778, 784, 785,
        ):
            assert not tw_b11[str(indep)].get("merged_into") and not tw_b11[str(indep)].get("group_id")

    # Verify tatawwur manifest lists all active groups
    m_win = eval_js_string((ROOT / "data/tatawwur_810/manifest.js").read_text(encoding="utf-8"))
    mg_ids = {g["group_id"] for g in m_win["TATAWWUR_810_MANIFEST"].get("groups") or []}
    expected_gids = {g["group_id"] for g in active_groups}
    assert mg_ids == expected_gids, f"Tatawwur manifest groups mismatch: {mg_ids} vs {expected_gids}"

    print(
        f"[PASS] tatawwur_810: {len(active_groups)} active groups verified, "
        f"{total_verified_entries}/{total_verified_entries} SHA-256 zero-loss texts, "
        f"chronological per axis, all independent & pending issues untouched."
    )


def verify_shuruh_groups(active_groups: list[dict[str, Any]]) -> None:
    cache_base: dict[tuple[str, str], dict[str, Any]] = {}
    cache_cur: dict[str, dict[str, Any]] = {}

    total_segs = 0
    total_fns = 0
    for group in active_groups:
        book_idx = int(group["book_index"])
        rel = f"data/shuruh_810/book_{book_idx:02d}.js"
        base_ref = BATCH_BASELINES.get(str(group.get("batch") or "2-a"), "main")

        if (base_ref, rel) not in cache_base:
            cache_base[(base_ref, rel)] = eval_js_string(git_show(base_ref, rel))["SHURUH_810_DATA"]
        if rel not in cache_cur:
            cache_cur[rel] = eval_js_string((ROOT / rel).read_text(encoding="utf-8"))["SHURUH_810_DATA"]

        base_data = cache_base[(base_ref, rel)]
        cur_data = cache_cur[rel]
        member_nums = [int(n) for n in group["issue_numbers"]]

        pre_seg_count = 0
        pre_fn_count = 0
        pre_avail_books: set[str] = set()
        for n in member_nums:
            row = base_data[str(n)]
            for bk in BOOK_KEYS:
                c = row.get(bk) or {}
                if c.get("available"):
                    pre_avail_books.add(bk)
                if c.get("available") and str(c.get("text") or "").strip():
                    pre_seg_count += 1
                    pre_fn_count += len(c.get("footnotes") or [])

        merged_row = cur_data[str(group["primary_key"])]
        avail_books = {bk for bk in BOOK_KEYS if merged_row[bk].get("available")}
        assert avail_books == pre_avail_books, (
            f"{group['group_id']}: available books {avail_books} != pre {pre_avail_books}"
        )

        post_seg_count = 0
        post_fn_defs = 0
        post_fn_tokens = 0
        for bk in BOOK_KEYS:
            c = merged_row[bk]
            if not c.get("available"):
                continue
            if c.get("isReference"):
                assert c.get("primaryIssueKey"), f"{group['group_id']}.{bk}: isReference missing primaryIssueKey"
                continue
            txt = str(c.get("text") or "")
            fns = c.get("footnotes") or []
            toks = FN_TOKEN_RX.findall(txt)
            fn_nums = {str(f.get("num", "")).translate(AR_TO_ASCII).strip() for f in fns}
            tok_nums = {t.translate(AR_TO_ASCII).strip() for t in toks}
            assert len(toks) == len(fns), f"{group['group_id']}.{bk}: fn tokens={len(toks)} != defs={len(fns)}"
            assert tok_nums == fn_nums, f"{group['group_id']}.{bk}: fn number set mismatch!"
            post_fn_defs += len(fns)
            post_fn_tokens += len(toks)

            for seg in c.get("axisSegments") or []:
                post_seg_count += len(seg.get("origin_issues") or [])
                stoks = FN_TOKEN_RX.findall(str(seg.get("text") or ""))
                sfns = seg.get("footnotes") or []
                assert len(stoks) == len(sfns), f"{group['group_id']}.{bk} axis {seg.get('axis_index')} fn mismatch"

        assert pre_seg_count == post_seg_count, f"{group['group_id']}: segs pre={pre_seg_count} != post={post_seg_count}"
        assert pre_fn_count == post_fn_defs == post_fn_tokens, (
            f"{group['group_id']}: fn mismatch pre={pre_fn_count}, defs={post_fn_defs}, tokens={post_fn_tokens}"
        )
        total_segs += post_seg_count
        total_fns += post_fn_defs

    # Full footnote balance across Book 1 ([1..41]) and Book 2 ([42..133])
    def check_book_footnotes(book_map: dict[str, Any], start_i: int, end_i: int) -> int:
        cnt = 0
        for i in range(start_i, end_i + 1):
            row = book_map[str(i)]
            for bk in BOOK_KEYS:
                c = row.get(bk) or {}
                if not c.get("available") or c.get("isReference") or not str(c.get("text") or "").strip():
                    continue
                toks = FN_TOKEN_RX.findall(c["text"])
                fns = c.get("footnotes") or []
                assert len(toks) == len(fns), f"[{i}].{bk}: fn mismatch {len(toks)} vs {len(fns)}"
                cnt += len(fns)
        return cnt

    sh_b1 = cache_cur["data/shuruh_810/book_01.js"]
    b1_fns = check_book_footnotes(sh_b1, 1, 41)
    for bk in ("kawkab", "dhukhr", "saadi", "ithaf"):
        c10 = sh_b1["10"][bk]
        assert c10.get("isReference") and c10.get("primaryIssueKey") == "1" and c10.get("externalAxisIndex") == 4
    assert "سبب انحصار مدارك العقول" in sh_b1["18"]["ithaf"]["text"] and "معنى الفقه اصطلاحاً" not in sh_b1["18"]["ithaf"]["text"]
    assert "قوله: «العلم»." in sh_b1["21"]["ithaf"]["text"] and "معنى الفقه اصطلاحاً" not in sh_b1["21"]["ithaf"]["text"]
    assert sh_b1["29"]["ithaf"]["text"].startswith("[ج1 / ص 237]\n«المسألة السادسة»:")
    assert sh_b1["31"]["ithaf"]["text"].startswith("[ج1 / ص 296]\nاليقين ومداركه") and "نكاح الشغار" not in sh_b1["31"]["ithaf"]["text"]

    b2_msg = ""
    if "data/shuruh_810/book_02.js" in cache_cur:
        sh_b2 = cache_cur["data/shuruh_810/book_02.js"]
        b2_fns = check_book_footnotes(sh_b2, 42, 133)
        # Verify [68].ithaf retargeted cleanly to [65-67] Axis 3
        c68 = sh_b2["68"]["ithaf"]
        assert c68.get("isReference") and c68.get("primaryIssueKey") == "65" and c68.get("externalAxisIndex") == 3, (
            f"sh[68].ithaf external ref not retargeted cleanly: {c68}"
        )
        # Verify [69-70].ithaf trimmed p.218 'تنبيه: في معنى الأس'
        t69 = sh_b2["69"]["ithaf"]["text"]
        assert "تنبيه: في معنى «الأس»" not in t69 and "تقسيم اللفظ باعتبار عموم المعنى وخصوصه" in t69
        # Verify Batch 3-b: [102] external refs retargeted cleanly to [99-100] Axes 1 & 2
        for bk, exp_ax in (("uthaymeen", 1), ("ruhayli", 1), ("ithaf", 1), ("hamad", 2), ("tahbir", 2)):
            c102 = sh_b2["102"][bk]
            assert c102.get("isReference") and c102.get("primaryIssueKey") == "99" and c102.get("externalAxisIndex") == exp_ax, (
                f"sh[102].{bk} external ref not retargeted cleanly: {c102}"
            )
        # Verify externalAxisRefs preserved on mixed text+ref groups
        for bk in ("kawkab", "uthaymeen"):
            ear = (sh_b2["105"][bk].get("externalAxisRefs") or {}).get("1") or {}
            assert ear.get("primaryIssueKey") == "101", f"sh[105].{bk} missing externalAxisRefs[1]->101"
        for bk in ("kawkab", "dhukhr", "ruhayli", "hazimi", "tahbir", "ithaf"):
            ear = (sh_b2["118"][bk].get("externalAxisRefs") or {}).get("2") or {}
            assert ear.get("primaryIssueKey") == "117", f"sh[118].{bk} missing externalAxisRefs[2]->117"
        for bk in ("dhukhr", "ruhayli"):
            ear = (sh_b2["124"][bk].get("externalAxisRefs") or {}).get("1") or {}
            assert ear.get("primaryIssueKey") == "121", f"sh[124].{bk} missing externalAxisRefs[1]->121"
        # Verify [130-132].ithaf trimmed p.295 'نكاح الشغار' and updated citation
        t130 = sh_b2["130"]["ithaf"]["text"]
        assert "نكاح الشغار" not in t130 and "[ج1 / ص 296]\nاليقين ومداركه" in t130
        assert sh_b2["130"]["ithaf"]["pageCitation"] == "ج 1، ص 296–297؛ ج 5، ص 7–8"
        b2_msg = (
            f", Book 2 footnotes balanced {b2_fns}/{b2_fns}, "
            f"[68]/[102] external refs + externalAxisRefs + [69]/[130].ithaf trims PASS"
        )

    b3_msg = ""
    if "data/shuruh_810/book_03.js" in cache_cur:
        sh_b3 = cache_cur["data/shuruh_810/book_03.js"]
        b3_fns = check_book_footnotes(sh_b3, 134, 228)
        assert b3_fns == 2762, f"Expected 2762 Book 3 footnotes, got {b3_fns}"
        t170 = sh_b3["170"]["tahbir"]["text"]
        assert "لو كنى الشارع" not in t170 and "[ج2 / ص 946]\nقوله: (فصل) (الحرام: ضد الواجب)." in t170
        assert sh_b3["170"]["tahbir"]["pageCitation"].startswith("ج 2، ص 946–948")
        t218 = sh_b3["218"]["tahbir"]["text"]
        assert "الجائز لغة العابر" not in t218 and t218.startswith("[ج3 / ص 1129]\nقوله: (فصل{{FN:1}})")
        assert sh_b3["218"]["tahbir"]["pageCitation"] == "ج 3، ص 1129–1130"
        assert len(sh_b3["218"]["tahbir"].get("footnotes") or []) == 8
        for k_az in ("213", "217"):
            t_az = sh_b3[k_az]["ithaf"]["text"]
            assert "الإعادة فعل الشيء" not in t_az and t_az.startswith("[ج2 / ص 264]\nالعزيمة والرخصة")
        t209 = sh_b3["209"]["ithaf"]["text"]
        assert "المحكم والمتشابه" not in t209 and "حقو قالطيع" not in t209
        assert sh_b3["209"]["ithaf"]["pageCitation"] == "ج 2، ص 234–243؛ ج 5، ص 332–336"
        b3_msg = f", Book 3 footnotes balanced {b3_fns}/{b3_fns}, [170]/[218].tahbir + [209]/[213]/[217].ithaf trims PASS"

    b4_msg = ""
    if "data/shuruh_810/book_04.js" in cache_cur:
        sh_b4 = cache_cur["data/shuruh_810/book_04.js"]
        b4_fns = check_book_footnotes(sh_b4, 229, 287)
        assert b4_fns == 2015, f"Expected 2015 Book 4 footnotes, got {b4_fns}"
        # Tahbir swap [256]/[258]/[259]
        t256 = sh_b4["256"]["tahbir"]
        assert t256["pageCitation"] == "ج 3، ص 1491–1494" and len(t256.get("footnotes") or []) == 22
        assert t256["text"].startswith("[ج3 / ص 1491]") and "إذا تعارض قوله وفعله" not in t256["text"]
        t258 = sh_b4["258"]["tahbir"]
        assert t258["pageCitation"] == "ج 3، ص 1495–1498" and len(t258.get("footnotes") or []) == 16
        assert t258["text"].startswith("[ج3 / ص 1495]") and "(فعلاه ﷺ" in t258["text"]
        t259 = sh_b4["259"]["tahbir"]
        assert t259["pageCitation"] == "ج 3، ص 1499–1514" and len(t259.get("footnotes") or []) == 100
        assert t259["text"].startswith("[ج3 / ص 1499]") and "[ج3 / ص 1514]" in t259["text"]
        # Tahbir & Ithaf reorder/dedup [280], [282]
        t280 = sh_b4["280"]["tahbir"]
        assert t280["pageCitation"].startswith("ج 4، ص 1652–1660") and len(t280.get("footnotes") or []) == 65
        assert t280["axisSegments"][0]["text"].startswith("[ج4 / ص 1652]") and "[ج4 / ص 1651]" not in t280["text"]
        t282 = sh_b4["282"]["tahbir"]
        assert t282["pageCitation"] == "ج 4، ص 1658–1664" and len(t282.get("footnotes") or []) == 47
        assert t282["text"].startswith("[ج4 / ص 1658]") and t282["text"].count("[ج4 / ص 1659]") == 1
        i282 = sh_b4["282"]["ithaf"]
        assert i282["pageCitation"] == "ج 4، ص 109–117" and i282["text"].startswith("[ج4 / ص 109]")
        # Ithaf trims [254], [271], [275], [276]
        i254 = sh_b4["254"]["ithaf"]
        assert i254["axisSegments"][0]["text"].startswith("[ج3 / ص 433]\nأفعال الرسول ﷺ") and "القسامة" not in i254["text"] and "[ج3 / ص 432]" not in i254["text"]
        i271 = sh_b4["271"]["ithaf"]
        assert i271["text"].startswith("[ج4 / ص 101]\nانقراض العصر هل هو شرط في صحة الإجماع؟") and "اتفاق الخلفاء الأربعة" not in i271["text"]
        i275 = sh_b4["275"]["ithaf"]
        assert i275["text"].startswith("[ج4 / ص 171]\nمستند الإجماع") and "[ج4 / ص 170]" not in i275["text"] and "[ج4 / ص 185]" not in i275["text"] and "الأخذ بأقل ما قيل" not in i275["text"]
        i276 = sh_b4["276"]["ithaf"]
        assert i276["text"].startswith("[ج4 / ص 171]\nمستند الإجماع") and "[ج4 / ص 170]" not in i276["text"]
        b4_msg = f", Book 4 footnotes balanced {b4_fns}/{b4_fns}, Tahbir [256]/[258]/[259]/[280]/[282] + Ithaf [254]/[271]/[275]/[276]/[282] alignments PASS"

    b5_msg = ""
    if "data/shuruh_810/book_05.js" in cache_cur:
        sh_b5 = cache_cur["data/shuruh_810/book_05.js"]
        b5_fns = check_book_footnotes(sh_b5, 288, 373)
        assert b5_fns == 2978, f"Expected 2978 Book 5 footnotes, got {b5_fns}"
        # Verify all 13 Drive-checked alignments in Book 5
        t315 = sh_b5["315"]["tahbir"]
        assert t315["pageCitation"] == "ج 4، ص 1829–1846" and len(t315.get("footnotes") or []) == 129
        assert t315["text"].count("[ج4 / ص 1832]") == 1 and t315["axisSegments"][0]["text"].startswith("[ج4 / ص 1829]")
        i315 = sh_b5["315"]["ithaf"]
        assert i315["pageCitation"] == "ج 3، ص 143–144، 147–155، 412–413"
        assert i315["text"].index("[ج3 / ص 147]") < i315["text"].index("[ج3 / ص 153]")
        t328 = sh_b5["328"]["tahbir"]
        assert t328["pageCitation"] == "ج 4، ص 1896–1911" and len(t328.get("footnotes") or []) == 106
        assert t328["axisSegments"][0]["text"].startswith("[ج4 / ص 1896]")
        i328 = sh_b5["328"]["ithaf"]
        assert i328["pageCitation"] == "ج 3، ص 224–227، 249–258"
        assert i328["text"].index("[ج3 / ص 226]") < i328["text"].index("[ج3 / ص 249]")
        i335 = sh_b5["335"]["ithaf"]
        assert i335["pageCitation"] == "ج 3، ص 271–273، 283–286"
        assert i335["text"].index("[ج3 / ص 272]") < i335["text"].index("[ج3 / ص 283]") < i335["text"].index("[ج3 / ص 284]")
        t367 = sh_b5["367"]["tahbir"]
        assert t367["pageCitation"] == "ج 4، ص 2123–2129" and len(t367.get("footnotes") or []) == 41 and t367["text"].count("[ج4 / ص 2125]") == 1
        t369 = sh_b5["369"]["tahbir"]
        assert t369["pageCitation"] == "ج 4، ص 2128–2135" and len(t369.get("footnotes") or []) == 53 and "[ج4 / ص 1836]" not in t369["text"] and "[ج4 / ص 1838]" not in t369["text"]
        i303 = sh_b5["303"]["ithaf"]
        assert i303["pageCitation"] == "ج 3، ص 91–92، 102–104" and "[ج3 / ص 102]\nالقول الثامن" in i303["text"]
        t340 = sh_b5["340"]["tahbir"]
        assert t340["pageCitation"] == "ج 4، ص 1966–1974" and len(t340.get("footnotes") or []) == 60 and "[ج4 / ص 1965]" not in t340["text"] and t340["text"].startswith("[ج4 / ص 1966]\nقوله: (فصل){{FN:1}}")
        assert sh_b5["344"]["ithaf"].get("available") is False
        i367 = sh_b5["367"]["ithaf"]
        assert i367["pageCitation"] == "ج 3، ص 56–58" and "[ج3 / ص 59]" not in i367["text"]
        i361 = sh_b5["361"]["ithaf"]
        assert i361["pageCitation"] == "ج 3، ص 367–369" and i361["text"].startswith("[ج3 / ص 367]\nحكم رواية الحديث بالمعنى")
        i363 = sh_b5["363"]["ithaf"]
        assert i363["pageCitation"] == "ج 3، ص 355–367" and i363["text"].startswith("[ج3 / ص 355]\nانفراد الثقة بزيادة في الحديث فإنها تقبل") and "حكم رواية الحديث بالمعنى" not in i363["text"]
        i365 = sh_b5["365"]["ithaf"]
        assert i365["pageCitation"] == "ج 3، ص 355–363" and "[ج3 / ص 354]" not in i365["text"] and "[ج3 / ص 364]" not in i365["text"]
        i371 = sh_b5["371"]["ithaf"]
        assert i371["pageCitation"] == "ج 3، ص 381–398" and i371["axisSegments"][0]["text"].startswith("[ج3 / ص 381]\nمراسيل الصحابة") and "[ج3 / ص 380]" not in i371["text"]
        # Verify external ref redirection [356] -> [353-354]
        for bk in ("dhukhr", "uthaymeen", "tahbir", "ithaf"):
            c356 = sh_b5["356"][bk]
            assert c356.get("isReference") and c356.get("primaryIssueKey") == "353", f"sh[356].{bk} bad ref: {c356}"
        b5_msg = f", Book 5 footnotes balanced {b5_fns}/{b5_fns}, all 13 Tahbir/Ithaf alignments + [356]->[353-354] refs PASS"

    b6_msg = ""
    if "data/shuruh_810/book_06.js" in cache_cur:
        sh_b6 = cache_cur["data/shuruh_810/book_06.js"]
        b6_fns = check_book_footnotes(sh_b6, 374, 450)
        assert b6_fns == 2202, f"Expected 2202 Book 6 footnotes, got {b6_fns}"
        # Batch 7-a Drive alignments
        assert sh_b6["381"]["tahbir"]["pageCitation"] == "ج 5، ص 2182–2201" and len(sh_b6["381"]["tahbir"].get("footnotes") or []) == 122
        assert sh_b6["383"]["kawkab"]["pageCitation"] == "ج 3، ص 39–49"
        assert sh_b6["383"]["tahbir"]["pageCitation"] == "ج 5، ص 2202–2210، 2212–2231" and len(sh_b6["383"]["tahbir"].get("footnotes") or []) == 235
        assert sh_b6["385"]["tahbir"]["pageCitation"] == "ج 5، ص 2232–2242" and len(sh_b6["385"]["tahbir"].get("footnotes") or []) == 77
        assert sh_b6["385"]["ithaf"]["pageCitation"] == "ج 2، ص 94–104؛ ج 5، ص 406–407" and "[ج2 / ص 1]" not in sh_b6["385"]["ithaf"]["text"]
        assert sh_b6["391"]["tahbir"]["pageCitation"] == "ج 5، ص 2265–2267" and len(sh_b6["391"]["tahbir"].get("footnotes") or []) == 20
        assert sh_b6["391"]["ithaf"].get("available") is False
        assert sh_b6["393"]["tahbir"]["pageCitation"] == "ج 5، ص 2271–2274" and len(sh_b6["393"]["tahbir"].get("footnotes") or []) == 21
        assert sh_b6["399"]["tahbir"]["pageCitation"] == "ج 5، ص 2302–2304؛ ج 5، ص 2304–2305" and len(sh_b6["399"]["tahbir"].get("footnotes") or []) == 20
        assert sh_b6["401"]["ithaf"]["pageCitation"] == "ج 2، ص 92–94؛ ج 5، ص 408–409"
        # Batch 7-b Drive alignments
        assert sh_b6["402"]["tahbir"]["pageCitation"] == "ج 5، ص 2311–2315" and "[ج5 / ص 2367]" not in sh_b6["402"]["tahbir"]["text"]
        assert sh_b6["412"]["tahbir"]["pageCitation"] == "ج 5، ص 2345–2366" and sh_b6["412"]["ithaf"]["pageCitation"] == "ج 6، ص 32–43"
        assert sh_b6["421"]["tahbir"]["pageCitation"].startswith("ج 5، ص 2385–2390، 2392–2400")
        assert sh_b6["424"]["tahbir"]["pageCitation"] == "ج 5، ص 2401–2419" and sh_b6["424"]["ithaf"].get("available") is False
        assert sh_b6["425"]["tahbir"]["pageCitation"] == "ج 5، ص 2422–2428"
        assert sh_b6["430"]["tahbir"]["pageCitation"] == "ج 5، ص 2445–2449" and "[ج6 / ص 2990]" not in sh_b6["430"]["tahbir"]["text"]
        assert sh_b6["431"]["ithaf"].get("available") is False
        assert sh_b6["434"]["ithaf"]["pageCitation"] == "ج 5، ص 352–361؛ ج 6، ص 189–193"
        assert sh_b6["441"]["tahbir"]["pageCitation"] == "ج 5، ص 2485–2491"
        assert sh_b6["444"]["tahbir"]["pageCitation"] == "ج 5، ص 2491–2495"
        assert sh_b6["446"]["tahbir"]["pageCitation"] == "ج 5، ص 2496–2499" and sh_b6["446"]["ithaf"]["pageCitation"] == "ج 6، ص 183–189"
        b6_msg = f", Book 6 footnotes balanced {b6_fns}/{b6_fns}, all 38 Batch 7-a+7-b Drive alignments PASS"

    # Full Book 7 footnote balance + Batch 8-a Drive alignments
    b7_msg = ""
    if any(int(g["book_index"]) == 7 for g in active_groups):
        sh_b7 = eval_js_string((ROOT / "data/shuruh_810/book_07.js").read_text(encoding="utf-8"))["SHURUH_810_DATA"]
        b7_fns = 0
        for n in range(451, 529):
            rec = sh_b7.get(str(n)) or {}
            if rec.get("mergedInto"):
                continue
            for bk in BOOK_KEYS:
                cell = rec.get(bk) or {}
                if not cell.get("available") or cell.get("isReference"):
                    continue
                toks = FN_TOKEN_RX.findall(cell.get("text") or "")
                fns = cell.get("footnotes") or []
                assert len(toks) == len(fns), f"Book 7 [{n}].{bk} FN imbalance: {len(toks)} vs {len(fns)}"
                b7_fns += len(fns)
        # Batch 8-a Drive alignments (19 verified)
        assert sh_b7["451"]["ithaf"]["pageCitation"] == "ج 6، ص 179–182، 211–215"
        assert sh_b7["455"]["tahbir"]["pageCitation"].startswith("ج 5، ص 2526–2545") and "[ج5 / ص 2558]" not in sh_b7["455"]["tahbir"]["text"]
        assert sh_b7["458"]["ithaf"]["pageCitation"] == "ج 6، ص 295–305"
        assert sh_b7["460"]["ithaf"]["pageCitation"] == "ج 6، ص 286–295، 306–320" and "[ج6 / ص 321]" not in sh_b7["460"]["ithaf"]["text"]
        assert sh_b7["464"]["ithaf"].get("available") is False
        assert sh_b7["465"]["tahbir"]["pageCitation"] == "ج 5، ص 2591–2604، 2608–2613"
        assert sh_b7["465"]["ithaf"]["pageCitation"] == "ج 6، ص 320–332، 448–453"
        assert sh_b7["468"]["ithaf"].get("available") is False
        assert sh_b7["482"]["tahbir"]["pageCitation"] == "ج 5، ص 2529–2532، 2634–2637"
        assert sh_b7["486"]["kawkab"]["pageCitation"] == "ج 3، ص 359–377"
        assert sh_b7["486"]["tahbir"]["pageCitation"] == "ج 5، ص 2643–2667، 2669–2683"
        assert sh_b7["486"]["ithaf"]["pageCitation"] == "ج 6، ص 222–236، 246–256"
        assert sh_b7["489"]["ithaf"]["pageCitation"] == "ج 6، ص 224–244، 272–273"
        assert sh_b7["491"]["ithaf"].get("available") is False and sh_b7["492"]["ithaf"].get("available") is False
        assert sh_b7["493"]["tahbir"]["pageCitation"] == "ج 5، ص 2700–2708" and sh_b7["493"]["ithaf"]["pageCitation"] == "ج 6، ص 127–131"
        # Batch 8-b Drive alignments (9 verified)
        assert sh_b7["498"]["ithaf"]["pageCitation"] == "ج 6، ص 351–366"
        assert sh_b7["500"]["ithaf"]["pageCitation"].startswith("ج 5، ص 157؛ ج 6، ص 356")
        assert sh_b7["502"]["ithaf"]["pageCitation"] == "ج 6، ص 345–355"
        assert sh_b7["507"]["ithaf"]["pageCitation"] == "ج 5، ص 118–137"
        assert sh_b7["517"]["tahbir"]["pageCitation"].startswith("ج 6، ص 2809–2816")
        assert sh_b7["517"]["ithaf"]["pageCitation"].startswith("ج 5، ص 154–156")
        assert sh_b7["524"]["tahbir"]["pageCitation"].startswith("ج 6، ص 2847–2852")
        assert sh_b7["528"]["tahbir"]["pageCitation"] == "ج 6، ص 2850–2864" and sh_b7["528"]["ithaf"]["pageCitation"] == "ج 5، ص 91–107"
        b7_msg = f", Book 7 footnotes balanced {b7_fns}/{b7_fns}, all 28 Batch 8-a+8-b Drive alignments PASS"

    # Full Book 8 footnote balance + Batch 9-a Drive alignments
    b8_msg = ""
    if any(int(g["book_index"]) == 8 for g in active_groups):
        sh_b8 = eval_js_string((ROOT / "data/shuruh_810/book_08.js").read_text(encoding="utf-8"))["SHURUH_810_DATA"]
        b8_fns = 0
        for n in range(529, 586):
            rec = sh_b8.get(str(n)) or {}
            if rec.get("mergedInto"):
                continue
            for bk in BOOK_KEYS:
                cell = rec.get(bk) or {}
                if not cell.get("available") or cell.get("isReference"):
                    continue
                toks = FN_TOKEN_RX.findall(cell.get("text") or "")
                fns = cell.get("footnotes") or []
                assert len(toks) == len(fns), f"Book 8 [{n}].{bk} FN imbalance: {len(toks)} vs {len(fns)}"
                b8_fns += len(fns)
        # Batch 9-a Drive alignments (22 verified)
        assert sh_b8["529"]["ithaf"]["pageCitation"] == "ج 6، ص 369–380، 446–447" and "[ج6 / ص 381]" not in sh_b8["529"]["ithaf"]["text"]
        assert sh_b8["530"]["tahbir"]["pageCitation"] == "ج 6، ص 2873–2875" and sh_b8["530"]["ithaf"]["pageCitation"] == "ج 5، ص 74–80"
        assert "لكن قال الكوراني عن هذا القول" in sh_b8["533"]["tahbir"]["text"]
        assert sh_b8["535"]["tahbir"]["pageCitation"] == "ج 6، ص 2890–2893"
        assert sh_b8["536"]["tahbir"]["pageCitation"] == "ج 6، ص 2893–2905" and sh_b8["536"]["ithaf"]["pageCitation"] == "ج 6، ص 404–410"
        assert sh_b8["537"]["tahbir"].get("isReference") is True and sh_b8["537"]["ithaf"]["pageCitation"] == "ج 6، ص 463–464"
        assert sh_b8["552"]["ithaf"].get("available") is False and sh_b8["554"]["ithaf"].get("available") is False
        assert sh_b8["556"]["tahbir"]["pageCitation"] == "ج 6، ص 2952–2963" and sh_b8["556"]["ithaf"]["pageCitation"] == "ج 6، ص 454–463"
        assert sh_b8["559"]["tahbir"]["pageCitation"] == "ج 6، ص 2968" and sh_b8["559"]["ithaf"]["pageCitation"] == "ج 6، ص 447–448"
        # Batch 9-b (Book 8B) Drive-verified alignments & Ruhayli boundaries
        assert sh_b8["560"]["ithaf"]["pageCitation"] == "ج 2، ص 355–366" and "[ج2 / ص 367]" not in sh_b8["560"]["ithaf"]["text"]
        assert "ج 6، ص 2994–2995" in sh_b8["563"]["tahbir"]["pageCitation"] and "فائدة: للنسخ شروط" in sh_b8["563"]["tahbir"]["text"]
        assert sh_b8["563"]["ithaf"]["pageCitation"] == "ج 2، ص 367" and "[ج2 / ص 506]" not in sh_b8["563"]["ithaf"]["text"]
        assert sh_b8["565"]["tahbir"]["pageCitation"] == "ج 6، ص 2997–3004" and sh_b8["565"]["ithaf"]["pageCitation"] == "ج 2، ص 428–433"
        assert "ج 6، ص 2993–2994" in sh_b8["568"]["tahbir"]["pageCitation"] and "بيان الغاية المجهولة" in sh_b8["568"]["tahbir"]["text"]
        assert sh_b8["570"]["tahbir"]["pageCitation"] == "ج 6، ص 3008–3015" and sh_b8["570"]["ithaf"]["pageCitation"] == "ج 2، ص 390–391"
        assert sh_b8["571"]["ithaf"]["pageCitation"] == "ج 2، ص 486–495" and "[ج2 / ص 485]" not in sh_b8["571"]["ithaf"]["text"]
        assert sh_b8["573"]["tahbir"]["pageCitation"] == "ج 6، ص 3029–3038" and sh_b8["573"]["ithaf"]["pageCitation"] == "ج 2، ص 418–428"
        assert sh_b8["574"]["ithaf"]["pageCitation"] == "ج 2، ص 511–534"
        assert sh_b8["575"]["ithaf"]["pageCitation"] == "ج 2، ص 566–575" and "[ج2 / ص 576]" not in sh_b8["575"]["ithaf"]["text"]
        assert sh_b8["578"]["tahbir"]["pageCitation"] == "ج 6، ص 3063–3077" and sh_b8["578"]["ithaf"]["pageCitation"] == "ج 2، ص 543–555"
        assert "وَلَا يُنْسَخُ إجْمَاعٌ وَلَا يُنْسَخُ بِهِ" in sh_b8["578"]["ruhayli"]["text"]
        assert sh_b8["580"]["ithaf"]["pageCitation"] == "ج 2، ص 555–565" and sh_b8["581"]["ithaf"]["pageCitation"] == "ج 2، ص 505–511"
        assert sh_b8["582"]["tahbir"]["pageCitation"] == "ج 6، ص 3093–3104" and sh_b8["582"]["ithaf"]["pageCitation"] == "ج 2، ص 458–480"
        assert sh_b8["583"]["ithaf"]["pageCitation"] == "ج 2، ص 480–486"
        assert "باب، القياس لغة" not in sh_b8["584"]["ruhayli"]["text"]
        b8_msg = f", Book 8 footnotes balanced {b8_fns}/{b8_fns}, 45 Batch 9-a/9-b Drive alignments PASS"

    # Full Book 10 footnote balance + Batch 11 Drive alignments
    b10_msg = ""
    if any(int(g["book_index"]) == 10 for g in active_groups):
        sh_b10 = eval_js_string((ROOT / "data/shuruh_810/book_10.js").read_text(encoding="utf-8"))["SHURUH_810_DATA"]
        b10_fns = 0
        for n in range(659, 709):
            rec = sh_b10.get(str(n)) or {}
            if rec.get("mergedInto"):
                continue
            for bk in BOOK_KEYS:
                cell = rec.get(bk) or {}
                if not cell.get("available") or cell.get("isReference"):
                    continue
                toks = FN_TOKEN_RX.findall(cell.get("text") or "")
                fns = cell.get("footnotes") or []
                assert len(toks) == len(fns), f"Book 10 [{n}].{bk} FN imbalance: {len(toks)} vs {len(fns)}"
                b10_fns += len(fns)
        assert b10_fns == 670, f"Expected 670 Book 10 footnotes, got {b10_fns}"
        assert sh_b10["659"]["tahbir"]["pageCitation"] == "ج 7، ص 3544–3552" and sh_b10["659"]["ithaf"]["pageCitation"] == "ج 7، ص 445–449"
        assert sh_b10["661"]["tahbir"]["pageCitation"] == "ج 7، ص 3553–3561" and sh_b10["661"]["ithaf"]["pageCitation"] == "ج 7، ص 449–453"
        assert sh_b10["674"]["tahbir"]["pageCitation"] == "ج 7، ص 3626–3638" and sh_b10["674"]["ithaf"]["pageCitation"] == "ج 7، ص 504–514"
        assert sh_b10["675"]["tahbir"]["pageCitation"] == "ج 7، ص 3600–3601"
        assert sh_b10["680"]["ithaf"].get("available") is False and sh_b10["684"]["ithaf"].get("available") is False
        assert sh_b10["689"]["tahbir"]["pageCitation"] == "ج 7، ص 3683–3693" and "فهرس موضوعات المجلد السابع" not in sh_b10["689"]["ithaf"]["text"]
        for k_j in ("690", "697", "705", "708"):
            assert sh_b10[k_j]["ithaf"].get("available") is False, f"sh[{k_j}].ithaf should be unavailable (no Jadal in Rawdah)"
        assert sh_b10["690"]["tahbir"]["pageCitation"] == "ج 7، ص 3694–3705"
        assert sh_b10["697"]["tahbir"]["pageCitation"] == "ج 7، ص 3707–3708؛ ج 7، ص 3705"
        assert sh_b10["705"]["tahbir"]["pageCitation"] == "ج 7، ص 3714–3718"
        b10_msg = f", Book 10 footnotes balanced {b10_fns}/{b10_fns}, 16 Batch 11 Drive alignments PASS"

    # Full Book 11 footnote balance + Batch 12 Drive alignments & verbatim restorations
    b11_msg = ""
    if any(int(g["book_index"]) == 11 for g in active_groups):
        sh_b11 = eval_js_string((ROOT / "data/shuruh_810/book_11.js").read_text(encoding="utf-8"))["SHURUH_810_DATA"]
        b11_fns = 0
        for n in range(709, 787):
            rec = sh_b11.get(str(n)) or {}
            if rec.get("mergedInto"):
                continue
            for bk in BOOK_KEYS:
                cell = rec.get(bk) or {}
                if not cell.get("available") or cell.get("isReference"):
                    continue
                toks = FN_TOKEN_RX.findall(cell.get("text") or "")
                fns = cell.get("footnotes") or []
                assert len(toks) == len(fns), f"Book 11 [{n}].{bk} FN imbalance: {len(toks)} vs {len(fns)}"
                b11_fns += len(fns)
        assert b11_fns == 1344, f"Expected 1344 Book 11 footnotes, got {b11_fns}"
        assert sh_b11["709"]["tahbir"]["pageCitation"] == "ج 8، ص 3739–3752" and sh_b11["709"]["ithaf"].get("available") is False
        assert sh_b11["712"]["tahbir"]["pageCitation"] == "ج 8، ص 3753–3766" and "الاستصحاب: التمسك بدليل عقلي" in sh_b11["712"]["tahbir"]["text"]
        assert sh_b11["713"]["tahbir"]["pageCitation"] == "ج 8، ص 3767–3787" and sh_b11["713"]["ithaf"]["pageCitation"] == "ج 4، ص 229–257"
        assert sh_b11["718"]["tahbir"]["pageCitation"] == "ج 8، ص 3818–3831" and "[ج8 / ص 3823]" in sh_b11["718"]["tahbir"]["text"]
        assert sh_b11["721"]["tahbir"]["pageCitation"] == "ج 2، ص 780–786؛ ج 8، ص 3835–3861" and "حرام بن محيصة الأنصاري" in sh_b11["721"]["tahbir"]["text"]
        assert sh_b11["727"]["ithaf"]["pageCitation"] == "ج 8، ص 36–52، 64–65"
        assert sh_b11["735"]["tahbir"]["pageCitation"] == "ج 8، ص 3953–3954" and "[ج8 / ص 3953]" in sh_b11["735"]["tahbir"]["text"]
        assert "ج 8، ص 3963–3967" in sh_b11["737"]["tahbir"]["pageCitation"] and "مذهب أحمد ونحوه" in sh_b11["737"]["tahbir"]["text"]
        assert sh_b11["741"]["tahbir"]["pageCitation"] == "ج 8، ص 3971–3973" and "[ج8 / ص 3972]" in sh_b11["741"]["tahbir"]["text"]
        assert sh_b11["757"]["tahbir"]["pageCitation"] == "ج 8، ص 4017–4025" and "وذهب المعتزلة إلى وجوب النظر" in sh_b11["757"]["tahbir"]["text"]
        assert sh_b11["770"]["tahbir"]["pageCitation"] == "ج 8، ص 4055" and "ومن عدم مفتياً فله حكم ما قبل الشرع" in sh_b11["770"]["tahbir"]["text"]
        assert "ج 8، ص 4059–4079" in sh_b11["772"]["tahbir"]["pageCitation"] and "ج 8، ص 143–144، 183–184" in sh_b11["772"]["ithaf"]["pageCitation"]
        assert "ج 8، ص 4100–4106" in sh_b11["781"]["tahbir"]["pageCitation"] and sh_b11["781"]["ithaf"].get("available") is False
        b11_msg = f", Book 11 footnotes balanced {b11_fns}/{b11_fns}, 57 Batch 12 Drive alignments/restorations PASS"

    # Book 12 Batch 13 invariants: footnote balance across [787]..[810] + outro + 35 Drive alignments/restorations
    b12_msg = ""
    if "data/shuruh_810/book_12.js" in cache_cur:
        sh_b12 = cache_cur["data/shuruh_810/book_12.js"]
        b12_fns = 0
        for k_str in [str(n) for n in range(787, 811)] + ["outro"]:
            row = sh_b12[k_str]
            for bk in BOOK_KEYS:
                cell = row.get(bk) or {}
                if not cell.get("available") or cell.get("isReference"):
                    continue
                toks = FN_TOKEN_RX.findall(cell.get("text") or "")
                fns = cell.get("footnotes") or []
                assert len(toks) == len(fns), f"Book 12 [{k_str}].{bk} FN imbalance: {len(toks)} vs {len(fns)}"
                b12_fns += len(fns)
        assert b12_fns == 616, f"Expected 616 Book 12 footnotes, got {b12_fns}"
        assert "ج 8، ص 4119–4121" in sh_b12["787"]["tahbir"]["pageCitation"] and "ج 8، ص 4121–4125" in sh_b12["787"]["tahbir"]["pageCitation"]
        assert "ج 8، ص 4126–4128" in sh_b12["789"]["tahbir"]["pageCitation"] and "ج 8، ص 4130–4141" in sh_b12["789"]["tahbir"]["pageCitation"]
        assert sh_b12["792"]["tahbir"]["pageCitation"] == "ج 8، ص 4142–4151" and sh_b12["792"]["ithaf"]["pageCitation"] == "ج 8، ص 212–213"
        assert sh_b12["798"]["tahbir"]["pageCitation"] == "ج 8، ص 4152–4165" and "[ج8 / ص 4153]" in sh_b12["798"]["tahbir"]["text"]
        assert sh_b12["798"]["ithaf"]["pageCitation"] == "ج 8، ص 214–224"
        assert sh_b12["799"]["tahbir"]["pageCitation"] == "ج 8، ص 4166–4177" and sh_b12["799"]["ithaf"]["pageCitation"] == "ج 8، ص 224–227"
        assert sh_b12["800"]["ithaf"]["pageCitation"] == "ج 8، ص 228–230" and "هل يرجح الخبر المسقط للحد" in sh_b12["800"]["ithaf"]["text"]
        assert sh_b12["801"]["ithaf"]["pageCitation"] == "ج 8، ص 230–231"
        assert sh_b12["804"]["tahbir"]["pageCitation"] == "ج 8، ص 4226–4261" and sh_b12["804"]["ithaf"]["pageCitation"] == "ج 8، ص 242–255"
        assert sh_b12["805"]["ithaf"].get("available") is False
        assert "ج 8، ص 4264–4266" in sh_b12["806"]["tahbir"]["pageCitation"] and "يقوي بعضها بعضاً" in sh_b12["806"]["tahbir"]["text"]
        assert sh_b12["808"]["ithaf"]["pageCitation"] == "ج 3، ص 417–421"
        assert sh_b12["809"]["tahbir"]["pageCitation"] == "ج 8، ص 4268–4271" and sh_b12["809"]["ithaf"].get("available") is False
        assert sh_b12["810"]["tahbir"]["pageCitation"] == "ج 8، ص 4271–4272" and sh_b12["810"]["ithaf"]["pageCitation"] == "ج 8، ص 255–256"
        assert sh_b12["outro"]["tahbir"]["pageCitation"] == "ج 8، ص 4272–4273" and "وهذا آخر ما قصدنا من هذا الشرح" in sh_b12["outro"]["tahbir"]["text"]
        assert sh_b12["outro"]["ithaf"]["pageCitation"] == "ج 8، ص 256–257"
        b12_msg = f", Book 12 footnotes balanced {b12_fns}/{b12_fns}, 35 Batch 13 Drive alignments/restorations PASS"

    # Verify shuruh manifest lists all active groups
    sm_win = eval_js_string((ROOT / "data/shuruh_810/manifest.js").read_text(encoding="utf-8"))
    sg_ids = {g["group_id"] for g in sm_win["SHURUH_810_MANIFEST"].get("groups") or []}
    expected_gids = {g["group_id"] for g in active_groups}
    assert sg_ids == expected_gids, f"Shuruh manifest groups mismatch: {sg_ids} vs {expected_gids}"

    print(
        f"[PASS] shuruh_810: {len(active_groups)} active groups verified, "
        f"{total_segs}/{total_segs} commentary segments, {total_fns}/{total_fns} grouped footnotes "
        f"(Book 1 footnotes {b1_fns}/{b1_fns}{b2_msg}{b3_msg}{b4_msg}{b5_msg}{b6_msg}{b7_msg}{b8_msg}{b10_msg}{b11_msg}{b12_msg})."
    )


def verify_mutairi_and_fixes() -> None:
    b1 = eval_js_string((ROOT / "data/mutairi_810/bundles/book_01.js").read_text(encoding="utf-8"))["MUTAIRI_810_DATA"]
    for n in range(1, 42):
        rec = b1.get(str(n))
        assert rec and rec.get("sharh_status") == "complete" and str(rec.get("matn_text") or "").strip()

    b2 = eval_js_string((ROOT / "data/mutairi_810/bundles/book_02.js").read_text(encoding="utf-8"))["MUTAIRI_810_DATA"]
    for n in range(42, 134):
        rec = b2.get(str(n))
        assert rec and rec.get("sharh_status") == "complete" and str(rec.get("matn_text") or "").strip()

    b3_txt = (ROOT / "data/mutairi_810/bundles/book_03.js").read_text(encoding="utf-8")
    b3 = eval_js_string(b3_txt)["MUTAIRI_810_DATA"]
    for n in range(134, 229):
        rec = b3.get(str(n))
        assert rec and rec.get("sharh_status") == "complete" and str(rec.get("matn_text") or "").strip()
    assert "هذه الجزئية" not in b3_txt

    b4_txt = (ROOT / "data/mutairi_810/bundles/book_04.js").read_text(encoding="utf-8")
    b4 = eval_js_string(b4_txt)["MUTAIRI_810_DATA"]
    for n in range(229, 288):
        rec = b4.get(str(n))
        assert rec and rec.get("sharh_status") == "complete" and str(rec.get("matn_text") or "").strip()
    assert "الجزئية التالية" not in b4_txt

    b5_txt = (ROOT / "data/mutairi_810/bundles/book_05.js").read_text(encoding="utf-8")
    b5 = eval_js_string(b5_txt)["MUTAIRI_810_DATA"]
    for n in range(288, 374):
        rec = b5.get(str(n))
        assert rec and rec.get("sharh_status") == "complete" and str(rec.get("matn_text") or "").strip()

    b6_txt = (ROOT / "data/mutairi_810/bundles/book_06.js").read_text(encoding="utf-8")
    b6 = eval_js_string(b6_txt)["MUTAIRI_810_DATA"]
    for n in range(374, 451):
        rec = b6.get(str(n))
        assert rec and rec.get("sharh_status") == "complete" and str(rec.get("matn_text") or "").strip()
        jtxt = json.dumps(rec, ensure_ascii=False)
        assert "هذه الجزئية" not in jtxt and "الجزئية التالية" not in jtxt

    b7_txt = (ROOT / "data/mutairi_810/bundles/book_07.js").read_text(encoding="utf-8")
    b7 = eval_js_string(b7_txt)["MUTAIRI_810_DATA"]
    for n in range(451, 529):
        rec = b7.get(str(n))
        assert rec and rec.get("sharh_status") == "complete" and str(rec.get("matn_text") or "").strip()
        jtxt = json.dumps(rec, ensure_ascii=False)
        assert "هذه الجزئية" not in jtxt and "الجزئية التالية" not in jtxt

    b8_txt = (ROOT / "data/mutairi_810/bundles/book_08.js").read_text(encoding="utf-8")
    b8 = eval_js_string(b8_txt)["MUTAIRI_810_DATA"]
    for n in range(529, 586):
        rec = b8.get(str(n))
        assert rec and rec.get("sharh_status") == "complete" and str(rec.get("matn_text") or "").strip()
        jtxt = json.dumps(rec, ensure_ascii=False)
        assert "هذه الجزئية" not in jtxt and "الجزئية التالية" not in jtxt

    b9_txt = (ROOT / "data/mutairi_810/bundles/book_09.js").read_text(encoding="utf-8")
    b9 = eval_js_string(b9_txt)["MUTAIRI_810_DATA"]
    for n in range(586, 659):
        rec = b9.get(str(n))
        assert rec and rec.get("sharh_status") == "complete" and str(rec.get("matn_text") or "").strip()
        jtxt = json.dumps(rec, ensure_ascii=False)
        assert "هذه الجزئية" not in jtxt and "الجزئية التالية" not in jtxt

    b10_txt = (ROOT / "data/mutairi_810/bundles/book_10.js").read_text(encoding="utf-8")
    b10 = eval_js_string(b10_txt)["MUTAIRI_810_DATA"]
    for n in range(659, 709):
        rec = b10.get(str(n))
        assert rec and rec.get("sharh_status") == "complete" and str(rec.get("matn_text") or "").strip()
        jtxt = json.dumps(rec, ensure_ascii=False)
        assert "هذه الجزئية" not in jtxt and "الجزئية التالية" not in jtxt

    b11_txt = (ROOT / "data/mutairi_810/bundles/book_11.js").read_text(encoding="utf-8")
    b11 = eval_js_string(b11_txt)["MUTAIRI_810_DATA"]
    for n in range(709, 787):
        rec = b11.get(str(n))
        assert rec and rec.get("sharh_status") == "complete" and str(rec.get("matn_text") or "").strip()
        jtxt = json.dumps(rec, ensure_ascii=False)
        assert "هذه الجزئية" not in jtxt and "الجزئية التالية" not in jtxt

    b12_txt = (ROOT / "data/mutairi_810/bundles/book_12.js").read_text(encoding="utf-8")
    b12 = eval_js_string(b12_txt)["MUTAIRI_810_DATA"]
    for n in range(787, 811):
        rec = b12.get(str(n))
        assert rec and rec.get("sharh_status") == "complete" and str(rec.get("matn_text") or "").strip()
        jtxt = json.dumps(rec, ensure_ascii=False)
        assert "هذه الجزئية" not in jtxt and "الجزئية التالية" not in jtxt

    for rel in ["data/mutairi_810/issues/issue_141.json", "data/mutairi_810/bundles/book_03.js"]:
        txt = (ROOT / rel).read_text(encoding="utf-8")
        assert "بعض أهل السنة يمنع تعليل أفعاله" not in txt and "الأشاعرة والظاهرية" in txt
    for rel in ["data/mutairi_810/issues/issue_594.json", "data/mutairi_810/bundles/book_09.js"]:
        txt = (ROOT / rel).read_text(encoding="utf-8")
        assert "الأصل في تعليل أفعال الله بالحكمة بين أهل السنة والأشاعرة والمعتزلة" in txt

    b1_txt = (ROOT / "data/mutairi_810/bundles/book_01.js").read_text(encoding="utf-8")
    assert "للابتداءً" not in b1_txt and "هذه الجزئية" not in b1_txt

    print("[PASS] mutairi_810: ALL 810/810 issues complete (B1..B12: 41+92+95+59+86+77+78+57+73+50+78+24=810) + SUG-20261219-7380 verified.")


def verify_groups_map_js(active_groups: list[dict[str, Any]]) -> None:
    js_win = eval_js_string((ROOT / "data/issue-groups-map.js").read_text(encoding="utf-8"))
    gm = js_win["ISSUE_GROUPS_MAP"]
    assert len(gm["groups"]) == len(active_groups), "issue-groups-map.js group count mismatch!"

    grouped_members: set[int] = set()
    for g in active_groups:
        for ax in g["axes"]:
            for n in ax["issues"]:
                grouped_members.add(int(n))
                hit = gm["byMemberIssue"].get(str(n))
                assert hit and str(hit["group"]["primary_key"]) == str(g["primary_key"]), f"Bad map for [{n}]"
                assert int(hit["axisIndex"]) == int(ax["axis_index"]), f"Bad axisIndex for [{n}]"

    for indep in (
        12, 29, 30, 31, 32, 35, 36, 39, 40, 41,
        42, 56, 63, 64, 68, 73, 77,
        92, 101, 102, 107, 108, 109, 117, 121, 129, 133,
        134, 135, 138, 141, 144, 147, 148, 149, 150, 153, 154, 157, 158, 166, 175, 177, 180,
        189, 196, 197, 203, 204, 205, 206, 207, 208, 209, 210, 213, 214, 217, 218, 219, 222, 227, 228,
        229, 234, 238, 242, 245, 248, 249, 252, 253, 256, 257, 258, 259, 260, 261, 262, 263,
        266, 267, 268, 269, 270, 271, 272, 273, 274, 275, 276, 277, 278, 279, 282, 283, 287,
        288, 289, 298, 300, 302, 303, 306, 313, 314, 319, 326, 340, 341, 344, 347, 351, 355, 356,
        360, 361, 362, 363, 364, 365, 366, 369, 370, 373,
        381, 382, 383, 384, 391, 392, 393, 398, 401,
        405, 406, 409, 410, 411, 412, 417, 418, 419, 420, 423, 424, 425, 428, 429, 430, 434, 435, 446, 447, 448,
        454, 462, 463, 464, 465, 466, 467, 468, 477, 482, 483, 484, 485, 486, 489, 490, 491, 492, 493,
        498, 499, 502, 506, 507, 520, 521, 528,
        529, 530, 535, 536, 537, 542, 556, 559,
        565, 570, 573, 574, 578, 579, 580, 581, 582, 583,
        586, 587, 588, 589, 590, 591, 599, 600, 601, 604, 605, 606, 607, 608, 609, 610, 616,
        619, 622, 623, 624, 625, 631, 636, 639, 640, 641, 645, 649, 650, 651, 652, 658,
        661, 662, 663, 664, 665, 666, 667, 668, 669, 670, 671, 672, 673, 674,
        679, 680, 681, 682, 683, 684, 685, 686, 687, 688, 689,
        694, 695, 696, 699, 705, 708,
        711, 712, 713, 714, 715, 716, 717, 718, 719, 720, 721, 722, 723, 724, 725, 726, 727,
        728, 734, 735, 736, 743, 746, 749, 752, 753, 754, 761, 770, 771, 775, 778, 784, 785, 786,
        792, 793, 798, 799, 800, 801, 804, 805, 808, 809, 810,
    ):
        assert str(indep) not in gm["byMemberIssue"], f"Independent/pending [{indep}] unexpectedly mapped!"

    print(
        f"[PASS] issue-groups-map.js: exact parity with issue_groups_map.json "
        f"({len(active_groups)} active groups, {len(grouped_members)} mapped issues, all independent & pending unmapped)."
    )


def main() -> int:
    groups_doc = json.loads((ROOT / "data/issue_groups_map.json").read_text(encoding="utf-8"))
    active_groups = [g for g in groups_doc.get("groups") or [] if g.get("status") == "active"]
    verify_groups_map_js(active_groups)
    verify_tatawwur_groups(active_groups)
    verify_shuruh_groups(active_groups)
    verify_mutairi_and_fixes()
    print("\nALL ZERO-LOSS & CONSISTENCY CHECKS PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
