#!/usr/bin/env python3
"""Independent Zero-Loss & Consistency Verifier for Unified Issue Groups across:
  1. data/tatawwur_810/ (comparing against git `main` baseline via SHA-256)
  2. data/shuruh_810/   (comparing against git `main` baseline + full {{FN:n}} balance)
  3. data/mutairi_810/  (verifying 9/9 issues + SUG-20261219-7380 creedal fix)
  4. data/issue_groups_map.json <-> data/issue-groups-map.js parity & resolveKey routing
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FN_TOKEN_RX = re.compile(r"\{\{FN:([0-9٠-٩]+)\}\}")
AR_TO_ASCII = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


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


def verify_tatawwur(group: dict[str, Any]) -> None:
    book_idx = int(group["book_index"])
    rel = f"data/tatawwur_810/book_{book_idx:02d}.js"
    base_data = eval_js_string(git_show("main", rel))["TATAWWUR_810_DATA"]
    cur_data = eval_js_string((ROOT / rel).read_text(encoding="utf-8"))["TATAWWUR_810_DATA"]

    member_nums = [int(n) for n in group["issue_numbers"]]
    pre_hashes = []
    for n in member_nums:
        for e in base_data[str(n)].get("entries") or []:
            pre_hashes.append(sha256(e.get("verbatim_text", "")))

    primary = cur_data[str(group["primary_key"])]
    post_entries = primary.get("entries") or []
    post_hashes = [sha256(e.get("verbatim_text", "")) for e in post_entries]

    assert len(pre_hashes) == 69, f"Expected 69 baseline entries, got {len(pre_hashes)}"
    assert len(post_hashes) == 69, f"Expected 69 merged entries, got {len(post_hashes)}"
    assert sorted(pre_hashes) == sorted(post_hashes), "SHA-256 multiset mismatch in tatawwur_810!"

    axes = primary.get("axes") or []
    assert [a["entries_count"] for a in axes] == [15, 14, 21, 19], f"Unexpected axis counts: {[a['entries_count'] for a in axes]}"
    assert sum(a["entries_count"] for a in axes) == 69

    # Verify chronological order within each axis
    for ax in axes:
        ax_idx = ax["axis_index"]
        orders = [int(e.get("order") or 99) for e in post_entries if int(e.get("axis_index") or 0) == ax_idx]
        assert orders == sorted(orders), f"Entries in axis {ax_idx} are not sorted chronologically!"

    # Verify secondary keys [2..9] have zero duplicated entries and point to primary "1"
    for n in member_nums:
        if n == int(group["primary_issue"]):
            continue
        sec = cur_data[str(n)]
        assert sec.get("merged_into") == str(group["primary_key"])
        assert len(sec.get("entries") or []) == 0

    # Verify [10] and [11] remain independent with updated linked_witness_refs -> primary_key="1", axis 4
    for ext_n in (10, 11):
        ext = cur_data[str(ext_n)]
        assert not ext.get("merged_into"), f"Issue [{ext_n}] must remain independent!"
        assert len(ext.get("entries") or []) == len(base_data[str(ext_n)].get("entries") or [])
        refs = ext.get("linked_witness_refs") or []
        matching_refs = [r for r in refs if str(r.get("primary_key")) == "1" and int(r.get("primary_axis_index") or 0) == 4]
        assert matching_refs, f"Issue [{ext_n}] missing updated linked_witness_ref to [1-9] axis 4!"

    print("[PASS] tatawwur_810: 69/69 verbatim SHA-256 zero-loss, axes=[15,14,21,19], chronological per axis, [10]&[11] independent with axis-4 refs.")


def verify_shuruh(group: dict[str, Any]) -> None:
    book_idx = int(group["book_index"])
    rel = f"data/shuruh_810/book_{book_idx:02d}.js"
    base_data = eval_js_string(git_show("main", rel))["SHURUH_810_DATA"]
    cur_data = eval_js_string((ROOT / rel).read_text(encoding="utf-8"))["SHURUH_810_DATA"]

    member_nums = [int(n) for n in group["issue_numbers"]]
    book_keys = ["kawkab", "dhukhr", "saadi", "uthaymeen", "ruhayli", "hamad", "hazimi", "tahbir", "ithaf"]

    pre_seg_count = 0
    pre_fn_count = 0
    for n in member_nums:
        row = base_data[str(n)]
        for bk in book_keys:
            c = row.get(bk) or {}
            if c.get("available") and str(c.get("text") or "").strip():
                pre_seg_count += 1
                pre_fn_count += len(c.get("footnotes") or [])

    merged_row = cur_data[str(group["primary_key"])]
    avail_books = [bk for bk in book_keys if merged_row[bk].get("available")]
    assert len(avail_books) == 9, f"Expected 9/9 available commentaries, got {len(avail_books)}"

    post_seg_count = 0
    post_fn_defs = 0
    post_fn_tokens = 0
    for bk in book_keys:
        c = merged_row[bk]
        txt = str(c.get("text") or "")
        fns = c.get("footnotes") or []
        toks = FN_TOKEN_RX.findall(txt)
        fn_nums = {str(f.get("num", "")).translate(AR_TO_ASCII).strip() for f in fns}
        tok_nums = {t.translate(AR_TO_ASCII).strip() for t in toks}
        assert len(toks) == len(fns), f"Footnote count mismatch in {bk}: tokens={len(toks)}, defs={len(fns)}"
        assert tok_nums == fn_nums, f"Footnote number set mismatch in {bk}!"
        post_fn_defs += len(fns)
        post_fn_tokens += len(toks)

        for seg in c.get("axisSegments") or []:
            post_seg_count += len(seg.get("origin_issues") or [])
            stoks = FN_TOKEN_RX.findall(str(seg.get("text") or ""))
            sfns = seg.get("footnotes") or []
            assert len(stoks) == len(sfns), f"Axis segment footnote mismatch in {bk} axis {seg.get('axis_index')}"

    assert pre_seg_count == 65 and post_seg_count == 65, f"Segment count mismatch: pre={pre_seg_count}, post={post_seg_count}"
    assert pre_fn_count == 200 and post_fn_defs == 200 and post_fn_tokens == 200, (
        f"Footnote balance mismatch: pre={pre_fn_count}, defs={post_fn_defs}, tokens={post_fn_tokens}"
    )

    print("[PASS] shuruh_810: 65/65 commentary segments across 9/9 books, footnotes balanced 200/200 (global + per-axis).")


def verify_mutairi_and_creedal_fix(group: dict[str, Any]) -> None:
    b1 = eval_js_string((ROOT / "data/mutairi_810/bundles/book_01.js").read_text(encoding="utf-8"))["MUTAIRI_810_DATA"]
    for n in group["issue_numbers"]:
        rec = b1.get(str(n))
        assert rec and rec.get("sharh_status") == "complete", f"Missing/incomplete mutairi issue [{n}] in book_01.js"
        assert str(rec.get("matn_text") or "").strip(), f"Empty matn_text in issue [{n}]"

    # Verify SUG-20261219-7380 fix in both JSON and rebuilt bundles
    for rel in [
        "data/mutairi_810/issues/issue_141.json",
        "data/mutairi_810/bundles/book_03.js",
    ]:
        txt = (ROOT / rel).read_text(encoding="utf-8")
        assert "بعض أهل السنة يمنع تعليل أفعاله" not in txt, f"Old creedal phrasing still found in {rel}"
        assert "الأشاعرة والظاهرية" in txt, f"Updated creedal phrasing missing in {rel}"

    for rel in [
        "data/mutairi_810/issues/issue_594.json",
        "data/mutairi_810/bundles/book_09.js",
    ]:
        txt = (ROOT / rel).read_text(encoding="utf-8")
        assert "الأصل في تعليل أفعال الله بالحكمة بين أهل السنة والأشاعرة والمعتزلة" in txt, f"Missing creedal clarification in {rel}"

    print("[PASS] mutairi_810: 9/9 pilot issues intact in book_01.js + SUG-20261219-7380 verified fixed in JSON & bundles.")


def verify_groups_map_js() -> None:
    js_test = r"""
const fs = require('fs'), vm = require('vm');
const ctx = { window: {}, globalThis: {} };
ctx.self = ctx.window;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync('data/issue-groups-map.js', 'utf8'), ctx);
const M = ctx.window.ISSUE_GROUPS_MAP;
const expectedAxes = {1:1, 2:1, 3:1, 4:2, 5:2, 6:3, 7:3, 8:4, 9:4};
for (let i = 1; i <= 9; i++) {
  const r = M.resolveKey(String(i));
  if (!r.isGrouped || r.key !== '1' || r.axisIndex !== expectedAxes[i]) {
    throw new Error(`Bad resolveKey(${i}): ${JSON.stringify(r)}`);
  }
}
for (const u of [10, 11, 42, 810]) {
  const r = M.resolveKey(String(u));
  if (r.isGrouped || r.key !== String(u)) {
    throw new Error(`Unexpected grouping for ${u}: ${JSON.stringify(r)}`);
  }
}
console.log('[PASS] issue-groups-map.js: resolveKey([1]..[9]) -> primary "1" + axes [1,1,1,2,2,3,3,4,4], [10],[11] independent.');
"""
    subprocess.run(["node", "-e", js_test], cwd=str(ROOT), check=True)


def main() -> int:
    groups_doc = json.loads((ROOT / "data/issue_groups_map.json").read_text(encoding="utf-8"))
    pilot = groups_doc["groups"][0]
    verify_groups_map_js()
    verify_tatawwur(pilot)
    verify_shuruh(pilot)
    verify_mutairi_and_creedal_fix(pilot)
    print("\nALL ZERO-LOSS & CONSISTENCY CHECKS PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
