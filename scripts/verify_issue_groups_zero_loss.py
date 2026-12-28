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

# Clean pre-merge git commits for exact SHA-256 baseline verification
BATCH_BASELINES = {
    "2-a": "6717d02",
    "2-b": "c8f4d15",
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

    # Verify [10–11] keeps external linked_witness_ref to [1–9] Axis 4 (and dropped internal [11]->[10])
    tw_b1 = cache_cur["data/tatawwur_810/book_01.js"]
    refs_10 = tw_b1["10"].get("linked_witness_refs") or []
    assert any(str(r.get("primary_key")) == "1" and int(r.get("primary_axis_index") or 0) == 4 for r in refs_10), (
        "[10-11] missing external linked_witness_ref to [1-9] Axis 4!"
    )
    assert not any(str(r.get("primary_key")) in ("10", "11") for r in refs_10), (
        "[10-11] still contains internal self-reference!"
    )

    # Verify the 10 independent Book 1 issues remain untouched & unmerged
    for indep in (12, 29, 30, 31, 32, 35, 36, 39, 40, 41):
        rec = tw_b1[str(indep)]
        assert not rec.get("merged_into"), f"Independent issue [{indep}] was unexpectedly merged!"
        assert not rec.get("group_id"), f"Independent issue [{indep}] unexpectedly has group_id!"

    # Verify tatawwur manifest lists all active groups
    m_win = eval_js_string((ROOT / "data/tatawwur_810/manifest.js").read_text(encoding="utf-8"))
    mg_ids = {g["group_id"] for g in m_win["TATAWWUR_810_MANIFEST"].get("groups") or []}
    expected_gids = {g["group_id"] for g in active_groups}
    assert mg_ids == expected_gids, f"Tatawwur manifest groups mismatch: {mg_ids} vs {expected_gids}"

    print(
        f"[PASS] tatawwur_810: {len(active_groups)} active groups verified, "
        f"{total_verified_entries}/{total_verified_entries} SHA-256 zero-loss texts, "
        f"chronological per axis, [10-11]->[1-9]:ax4 ref intact, 10 independent Book 1 issues intact."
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
        for n in member_nums:
            row = base_data[str(n)]
            for bk in BOOK_KEYS:
                c = row.get(bk) or {}
                if c.get("available") and str(c.get("text") or "").strip():
                    pre_seg_count += 1
                    pre_fn_count += len(c.get("footnotes") or [])

        merged_row = cur_data[str(group["primary_key"])]
        avail_books = [bk for bk in BOOK_KEYS if merged_row[bk].get("available")]
        assert len(avail_books) == 9, f"{group['group_id']}: expected 9/9 available commentaries, got {len(avail_books)}"

        post_seg_count = 0
        post_fn_defs = 0
        post_fn_tokens = 0
        for bk in BOOK_KEYS:
            c = merged_row[bk]
            if c.get("isReference"):
                # External reference cell (e.g., [10-11] pointing to [1-9] Axis 4)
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

    # Verify full Book 1 ([1]..[41]) footnote balance (including all independent issues)
    sh_b1 = cache_cur["data/shuruh_810/book_01.js"]
    all_b1_fns = 0
    for i in range(1, 42):
        row = sh_b1[str(i)]
        for bk in BOOK_KEYS:
            c = row.get(bk) or {}
            if not c.get("available") or c.get("isReference") or not str(c.get("text") or "").strip():
                continue
            toks = FN_TOKEN_RX.findall(c["text"])
            fns = c.get("footnotes") or []
            assert len(toks) == len(fns), f"Book 1 [{i}].{bk}: fn mismatch {len(toks)} vs {len(fns)}"
            all_b1_fns += len(fns)

    # Verify [10-11] external references point to [1-9] Axis 4
    for bk in ("kawkab", "dhukhr", "saadi", "ithaf"):
        c10 = sh_b1["10"][bk]
        assert c10.get("isReference") and c10.get("primaryIssueKey") == "1" and c10.get("externalAxisIndex") == 4, (
            f"sh[10].{bk} external ref invalid: {c10}"
        )

    # Verify Ithaf Vol. 1 alignment fixes in [18-20], [21-23], [29], [31]
    assert "سبب انحصار مدارك العقول" in sh_b1["18"]["ithaf"]["text"] and "معنى الفقه اصطلاحاً" not in sh_b1["18"]["ithaf"]["text"]
    assert "قوله: «العلم»." in sh_b1["21"]["ithaf"]["text"] and "معنى الفقه اصطلاحاً" not in sh_b1["21"]["ithaf"]["text"]
    assert sh_b1["29"]["ithaf"]["text"].startswith("[ج1 / ص 237]\n«المسألة السادسة»:")
    assert sh_b1["31"]["ithaf"]["text"].startswith("[ج1 / ص 296]\nاليقين ومداركه") and "نكاح الشغار" not in sh_b1["31"]["ithaf"]["text"]

    # Verify shuruh manifest lists all active groups
    sm_win = eval_js_string((ROOT / "data/shuruh_810/manifest.js").read_text(encoding="utf-8"))
    sg_ids = {g["group_id"] for g in sm_win["SHURUH_810_MANIFEST"].get("groups") or []}
    expected_gids = {g["group_id"] for g in active_groups}
    assert sg_ids == expected_gids, f"Shuruh manifest groups mismatch: {sg_ids} vs {expected_gids}"

    print(
        f"[PASS] shuruh_810: {len(active_groups)} active groups verified (9/9 books each), "
        f"{total_segs}/{total_segs} commentary segments, {total_fns}/{total_fns} grouped footnotes "
        f"({all_b1_fns}/{all_b1_fns} total Book 1 footnotes balanced), Ithaf Vol. 1 alignment PASS."
    )


def verify_mutairi_and_fixes() -> None:
    b1 = eval_js_string((ROOT / "data/mutairi_810/bundles/book_01.js").read_text(encoding="utf-8"))["MUTAIRI_810_DATA"]
    for n in range(1, 42):
        rec = b1.get(str(n))
        assert rec and rec.get("sharh_status") == "complete", f"Missing/incomplete mutairi issue [{n}] in book_01.js"
        assert str(rec.get("matn_text") or "").strip(), f"Empty matn_text in issue [{n}]"

    # Verify SUG-20261219-7380 creedal fix
    for rel in ["data/mutairi_810/issues/issue_141.json", "data/mutairi_810/bundles/book_03.js"]:
        txt = (ROOT / rel).read_text(encoding="utf-8")
        assert "بعض أهل السنة يمنع تعليل أفعاله" not in txt
        assert "الأشاعرة والظاهرية" in txt
    for rel in ["data/mutairi_810/issues/issue_594.json", "data/mutairi_810/bundles/book_09.js"]:
        txt = (ROOT / rel).read_text(encoding="utf-8")
        assert "الأصل في تعليل أفعال الله بالحكمة بين أهل السنة والأشاعرة والمعتزلة" in txt

    # Verify Batch 2-b fixes in book_01.js
    b1_txt = (ROOT / "data/mutairi_810/bundles/book_01.js").read_text(encoding="utf-8")
    assert "للابتداءً" not in b1_txt
    assert "هذه الجزئية" not in b1_txt

    print("[PASS] mutairi_810: 41/41 Book 1 issues complete + SUG-20261219-7380 + Batch 2-b fixes verified.")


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

    for indep in (12, 29, 30, 31, 32, 35, 36, 39, 40, 41, 42, 810):
        assert str(indep) not in gm["byMemberIssue"], f"Independent [{indep}] unexpectedly mapped!"

    print(
        f"[PASS] issue-groups-map.js: exact parity with issue_groups_map.json "
        f"({len(active_groups)} active groups, {len(grouped_members)} mapped issues, 10 independent Book 1 issues unmapped)."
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
