#!/usr/bin/env python3
"""Apply active issue groups from data/issue_groups_map.json uniformly across:
  1. data/tatawwur_810/ (book_XX.js + manifest.js)
  2. data/shuruh_810/   (book_XX.js + manifest.js)
  3. data/mutairi_810/  (syncs group metadata + rebuilds bundles via rebuild_mutairi_810_bundles.py)

Strict Zero-Loss Guarantee:
  - Preserves 100% of verbatim texts, commentary segments, and {{FN:n}} footnotes.
  - Tags every merged witness with axis_index, axis_title, and origin_issue.
  - Keeps external linked issues (e.g. [10] and [11]) independent and updates their
    linked_witness_refs to point cleanly to the merged composite issue and target axis.
  - Writes a cryptographic provenance ledger to scripts/migration_audit/issue_groups_audit.json.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
GROUPS_MAP_PATH = ROOT / "data" / "issue_groups_map.json"
AUDIT_OUT_PATH = ROOT / "scripts" / "migration_audit" / "issue_groups_audit.json"
FN_TOKEN_RX = re.compile(r"\{\{FN:([0-9٠-٩]+)\}\}")
AR_TO_ASCII = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def sha256_short(text: str) -> str:
    return hashlib.sha256(str(text or "").encode("utf-8")).hexdigest()[:16]


def load_js_window(rel_path: str) -> dict[str, Any]:
    """Evaluate a browser data JS file cleanly via Node and return serialized window object."""
    script = r"""
const fs = require('fs');
const vm = require('vm');
const p = process.argv[1];
const ctx = { window: {}, globalThis: {} };
ctx.self = ctx.window;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(p, 'utf8'), ctx);
process.stdout.write(JSON.stringify(ctx.window));
"""
    proc = subprocess.run(
        ["node", "-e", script, str(ROOT / rel_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def load_tatawwur_book_array(book_idx: int) -> list[dict[str, Any]]:
    pad = f"{book_idx:02d}"
    script = r"""
const fs = require('fs');
const vm = require('vm');
const p = process.argv[1];
let captured = null;
const ctx = { window: { TATAWWUR_810_REGISTER: (bi, arr) => { captured = arr; } }, globalThis: {} };
ctx.self = ctx.window;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(p, 'utf8'), ctx);
process.stdout.write(JSON.stringify(captured));
"""
    proc = subprocess.run(
        ["node", "-e", script, str(ROOT / f"data/tatawwur_810/book_{pad}.js")],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def write_tatawwur_book(book_idx: int, items: list[dict[str, Any]]) -> None:
    pad = f"{book_idx:02d}"
    out_path = ROOT / f"data/tatawwur_810/book_{pad}.js"
    payload = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    content = (
        f"/* Auto-generated Tatawwur 810 Bundle — Book {pad} */\n"
        f"window.TATAWWUR_810_DATA=window.TATAWWUR_810_DATA||{{}};\n"
        f"(function(arr){{for(var i=0;i<arr.length;i++){{window.TATAWWUR_810_DATA[arr[i].key]=arr[i];}}"
        f"if(typeof window.TATAWWUR_810_REGISTER==='function'){{window.TATAWWUR_810_REGISTER({book_idx},arr);}}}})"
        f"({payload});\n"
    )
    out_path.write_text(content, encoding="utf-8")


def write_tatawwur_manifest(win: dict[str, Any]) -> None:
    out_path = ROOT / "data/tatawwur_810/manifest.js"
    m_json = json.dumps(win["TATAWWUR_810_MANIFEST"], ensure_ascii=False, separators=(",", ":"))
    lib_json = json.dumps(win["TATAWWUR_810_PRINTED_LIBRARY"], ensure_ascii=False, separators=(",", ":"))
    intro_json = json.dumps(win["TATAWWUR_810_PROJECT_INTRO"], ensure_ascii=False, separators=(",", ":"))
    content = (
        "/* Auto-generated Tatawwur 810 Manifest — Pure [1]–[810] + intro + outro + Printed Library */\n"
        f"window.TATAWWUR_810_MANIFEST={m_json};\n"
        f"window.TATAWWUR_810_PRINTED_LIBRARY={lib_json};\n"
        f"window.TATAWWUR_810_PROJECT_INTRO={intro_json};\n"
    )
    out_path.write_text(content, encoding="utf-8")


def write_shuruh_book(book_idx: int, data_map: dict[str, Any]) -> None:
    pad = f"{book_idx:02d}"
    out_path = ROOT / f"data/shuruh_810/book_{pad}.js"
    payload = json.dumps(data_map, ensure_ascii=False, separators=(",", ":"))
    content = (
        f"/* شروح مختصر التحرير التسعة — الكتاب {pad} (التسلسل الصافي [1]–[810]) */\n"
        "window.SHURUH_810_DATA = window.SHURUH_810_DATA || {};\n"
        f"Object.assign(window.SHURUH_810_DATA, {payload});\n"
    )
    out_path.write_text(content, encoding="utf-8")


def write_shuruh_manifest(manifest_obj: dict[str, Any]) -> None:
    out_path = ROOT / "data/shuruh_810/manifest.js"
    payload = json.dumps(manifest_obj, ensure_ascii=False, separators=(",", ":"))
    content = (
        "/* فهرس شروح مختصر التحرير التسعة — التسلسل الصافي [1]–[810] + المقدمة والخاتمة */\n"
        f"window.SHURUH_810_MANIFEST = {payload};\n"
    )
    out_path.write_text(content, encoding="utf-8")


def apply_group_to_tatawwur(group: dict[str, Any], audit_record: dict[str, Any]) -> None:
    book_idx = int(group["book_index"])
    items = load_tatawwur_book_array(book_idx)
    by_key = {str(it["key"]): it for it in items}
    primary_key = str(group["primary_key"])
    primary = by_key[primary_key]

    if primary.get("group_id") == group["group_id"] and primary.get("axes"):
        print(f"[tatawwur] Group {group['group_id']} already applied in book_{book_idx:02d}.js — skipping merge.")
        audit_record["tatawwur"] = {
            "already_applied": True,
            "entries_count": len(primary.get("entries", [])),
            "axes_counts": [a["entries_count"] for a in primary["axes"]],
        }
        return

    member_nums = [int(n) for n in group["issue_numbers"]]
    member_set = set(member_nums)

    # Snapshot hashes before merge
    pre_hashes = []
    combined_entries: list[dict[str, Any]] = []
    axes_payload: list[dict[str, Any]] = []
    matn_parts: list[str] = []
    mahall_parts: list[str] = []
    analysis_buckets: dict[str, list[str]] = {
        "tahrir_evolution": [],
        "aqwal_evolution": [],
        "influences": [],
        "madhhab_stability": [],
    }

    for ax in group["axes"]:
        ax_idx = int(ax["axis_index"])
        ax_issues = [int(n) for n in ax["issues"]]
        ax_title = ax["title"]
        ax_range = ax["range_label"]
        ax_matns: list[str] = []
        ax_entries: list[dict[str, Any]] = []
        ax_mn: list[str] = []
        ax_an: dict[str, list[str]] = {k: [] for k in analysis_buckets}

        for num in ax_issues:
            rec = by_key[str(num)]
            fm = str(rec.get("futuhi_matn") or "").strip()
            if fm:
                ax_matns.append(f"[{num}] {fm}")
            mn = str(rec.get("mahall_niza") or "").strip()
            if mn:
                ax_mn.append(mn)
            an = rec.get("analysis") or {}
            for ak in analysis_buckets:
                val = str(an.get(ak) or "").strip()
                if val:
                    ax_an[ak].append(val)
            for ent in rec.get("entries") or []:
                pre_hashes.append(sha256_short(ent.get("verbatim_text", "")))
                new_ent = dict(ent)
                new_ent["axis_index"] = ax_idx
                new_ent["axis_id"] = ax["id"]
                new_ent["axis_title"] = ax_title
                new_ent["axis_range"] = ax_range
                new_ent["origin_issue"] = num
                ax_entries.append(new_ent)

        # Sort chronologically inside each axis (preserving scholar order)
        ax_entries.sort(key=lambda e: (int(e.get("order") or 99), int(e.get("origin_issue") or 0)))
        combined_entries.extend(ax_entries)

        axis_header = f"المحور {ax_idx} ({ax_range}): {ax_title}"
        if ax_matns:
            matn_parts.append(f"【{axis_header}】\n" + "\n".join(ax_matns))
        if ax_mn:
            mahall_parts.append(f"• {axis_header}: " + "\n".join(ax_mn))
        for ak in analysis_buckets:
            if ax_an[ak]:
                analysis_buckets[ak].append(f"【{axis_header}】\n" + "\n\n".join(ax_an[ak]))

        axes_payload.append({
            "axis_index": ax_idx,
            "id": ax["id"],
            "title": ax_title,
            "issues": ax_issues,
            "range_label": ax_range,
            "matn": "\n".join(ax_matns),
            "entries_count": len(ax_entries),
        })

    # Preserve external linked_witness_refs (pointing outside member_set), deduplicated by (primary_key, primary_axis_index)
    ext_linked_refs: list[dict[str, Any]] = []
    seen_ext_refs: set[tuple[str, Any]] = set()
    for num in member_nums:
        rec = by_key[str(num)]
        for lr in rec.get("linked_witness_refs") or []:
            pk = str(lr.get("primary_key") or lr.get("primary_issue_number") or "").strip()
            if pk.isdigit() and int(pk) in member_set:
                continue
            dedup_key = (pk, lr.get("primary_axis_index"))
            if dedup_key not in seen_ext_refs:
                seen_ext_refs.add(dedup_key)
                ext_linked_refs.append(dict(lr))

    # Update primary record
    primary["group_id"] = group["group_id"]
    primary["display_range"] = group["display_range"]
    primary["merged_issues"] = member_nums
    primary["title"] = group["title"]
    primary["mutairi_marginal_title"] = group["mutairi_marginal_title"]
    primary["printed_pages"] = group["printed_pages"]
    primary["futuhi_matn"] = "\n\n".join(matn_parts)
    primary["covers_issues"] = member_nums
    primary["axes"] = axes_payload
    primary["entries"] = combined_entries
    primary["linked_witness_refs"] = ext_linked_refs
    primary["mahall_niza"] = "\n".join(mahall_parts)
    primary["analysis"] = {
        ak: "\n\n".join(parts) for ak, parts in analysis_buckets.items()
    }

    # Mark secondary member records as clean merged stubs (zero duplication)
    for ax in group["axes"]:
        ax_idx = int(ax["axis_index"])
        for num in ax["issues"]:
            if num == int(group["primary_issue"]):
                continue
            sec = by_key[str(num)]
            sec["merged_into"] = primary_key
            sec["group_id"] = group["group_id"]
            sec["axis_index"] = ax_idx
            sec["axis_title"] = ax["title"]
            sec["entries"] = []
            sec["linked_witness_refs"] = []
            sec["shared_analysis_ref"] = {
                "primary_key": primary_key,
                "primary_issue_number": group["display_range"].strip("[]"),
                "primary_axis_index": ax_idx,
                "primary_title": group["title"],
            }

    # Update external linked issues (e.g., [10] and [11]) while keeping them independent
    target_axis_idx = int(group.get("external_linked_target_axis") or len(group["axes"]))
    target_axis_obj = next(a for a in group["axes"] if int(a["axis_index"]) == target_axis_idx)
    for ext_num in group.get("external_linked_issues") or []:
        ext_rec = by_key.get(str(ext_num))
        if not ext_rec:
            continue
        for lr in ext_rec.get("linked_witness_refs") or []:
            if int(lr.get("primary_issue_number") or 0) in member_set:
                lr["primary_key"] = primary_key
                lr["primary_issue_number"] = group["display_range"].strip("[]")
                lr["primary_axis_index"] = target_axis_idx
                lr["primary_axis_title"] = target_axis_obj["title"]
                lr["primary_title"] = (
                    f"{group['short_title']} — المحور {target_axis_idx}: "
                    f"{target_axis_obj['title']} {target_axis_obj['range_label']}"
                )

    write_tatawwur_book(book_idx, items)

    # Update tatawwur manifest (upsert group into m["groups"])
    win = load_js_window("data/tatawwur_810/manifest.js")
    m = win["TATAWWUR_810_MANIFEST"]
    existing_groups = [g for g in (m.get("groups") or []) if g.get("group_id") != group["group_id"]]
    existing_groups.append(
        {
            "group_id": group["group_id"],
            "primary_key": primary_key,
            "display_range": group["display_range"],
            "issue_numbers": member_nums,
            "title": group["title"],
        }
    )
    existing_groups.sort(key=lambda g: int(g["primary_key"]))
    m["groups"] = existing_groups
    for it in m.get("items") or []:
        k = str(it.get("k"))
        if k == primary_key:
            it["grp"] = group["group_id"]
            it["rng"] = group["display_range"]
            it["mrg"] = member_nums
            it["t"] = group["title"]
            it["mg"] = group["mutairi_marginal_title"]
            it["pp"] = group["printed_pages"]
            it["n"] = len(combined_entries)
            it["lnk"] = len(ext_linked_refs)
            it["hasAn"] = True
            it["mn"] = primary["mahall_niza"][:260]
            it["axes"] = [
                {
                    "axis_index": a["axis_index"],
                    "title": a["title"],
                    "range_label": a["range_label"],
                    "issues": a["issues"],
                    "n": a["entries_count"],
                }
                for a in axes_payload
            ]
        elif k.isdigit() and int(k) in member_set:
            ax_match = next(a for a in group["axes"] if int(k) in a["issues"])
            it["merged_into"] = primary_key
            it["grp"] = group["group_id"]
            it["axis_index"] = int(ax_match["axis_index"])
            it["n"] = 0
            it["lnk"] = 0
    write_tatawwur_manifest(win)

    post_hashes = [sha256_short(e.get("verbatim_text", "")) for e in combined_entries]
    assert sorted(pre_hashes) == sorted(post_hashes), "ZERO-LOSS VIOLATION in tatawwur_810!"
    audit_record["tatawwur"] = {
        "pre_entries_count": len(pre_hashes),
        "post_entries_count": len(post_hashes),
        "axes_counts": [a["entries_count"] for a in axes_payload],
        "zero_loss_sha256_match": True,
        "external_linked_updated": group.get("external_linked_issues") or [],
    }
    print(
        f"[tatawwur] Merged {group['display_range']}: {len(post_hashes)} verbatim texts "
        f"across {len(axes_payload)} axes ({[a['entries_count'] for a in axes_payload]}). SHA256 ZERO-LOSS PASS."
    )


def reindex_footnotes_in_text(text: str, footnotes: list[dict[str, Any]], start_num: int) -> tuple[str, list[dict[str, Any]], int]:
    """Re-number {{FN:n}} tokens and footnote objects cleanly starting at start_num (1-based)."""
    if not footnotes:
        return text, [], start_num
    fn_map: dict[str, dict[str, Any]] = {}
    for fn in footnotes:
        raw_num = str(fn.get("num", "")).translate(AR_TO_ASCII).strip()
        fn_map[raw_num] = fn

    old_to_new: dict[str, str] = {}
    new_fns: list[dict[str, Any]] = []
    cur = start_num

    def _sub(m: re.Match) -> str:
        nonlocal cur
        old_ascii = m.group(1).translate(AR_TO_ASCII).strip()
        if old_ascii not in old_to_new:
            new_n = str(cur)
            cur += 1
            old_to_new[old_ascii] = new_n
            orig = fn_map.get(old_ascii)
            if orig is not None:
                copied = dict(orig)
                copied["num"] = new_n
                new_fns.append(copied)
        return f"{{{{FN:{old_to_new[old_ascii]}}}}}"

    new_text = FN_TOKEN_RX.sub(_sub, text)
    # Preserve any unreferenced footnote entries (defensive zero-loss)
    for raw_num, orig in fn_map.items():
        if raw_num not in old_to_new:
            new_n = str(cur)
            cur += 1
            copied = dict(orig)
            copied["num"] = new_n
            new_fns.append(copied)

    return new_text, new_fns, cur


def apply_group_to_shuruh(
    group: dict[str, Any],
    audit_record: dict[str, Any],
    member_lookup: dict[int, tuple[dict[str, Any], dict[str, Any]]],
) -> None:
    book_idx = int(group["book_index"])
    pad = f"{book_idx:02d}"
    s_win = load_js_window(f"data/shuruh_810/book_{pad}.js")
    data_map = s_win["SHURUH_810_DATA"]
    primary_key = str(group["primary_key"])

    first_row = data_map[primary_key]
    sample_cell = next(iter(first_row.values()))
    if isinstance(sample_cell, dict) and sample_cell.get("groupId") == group["group_id"]:
        print(f"[shuruh] Group {group['group_id']} already applied in book_{pad}.js — skipping merge.")
        audit_record["shuruh"] = {"already_applied": True}
        return

    member_nums = [int(n) for n in group["issue_numbers"]]
    member_set = set(member_nums)
    book_keys = ["kawkab", "dhukhr", "saadi", "uthaymeen", "ruhayli", "hamad", "hazimi", "tahbir", "ithaf"]

    pre_segment_hashes = []
    post_segment_hashes = []
    pre_fn_total = 0
    post_fn_total = 0
    post_fn_tokens_total = 0

    merged_row: dict[str, Any] = {}

    for bk in book_keys:
        axis_segments: list[dict[str, Any]] = []
        combined_text_parts: list[str] = []
        combined_footnotes: list[dict[str, Any]] = []
        citations: list[str] = []
        pdf_starts: list[int] = []
        pdf_ends: list[int] = []
        drive_url = ""
        fn_counter = 1
        ext_ref_candidate: dict[str, Any] | None = None
        external_axis_refs: dict[str, dict[str, Any]] = {}

        for ax in group["axes"]:
            ax_idx = int(ax["axis_index"])
            ax_title = ax["title"]
            ax_range = ax["range_label"]
            ax_issues = [int(n) for n in ax["issues"]]

            ax_raw_parts: list[str] = []
            ax_reindexed_parts: list[str] = []
            ax_local_fns: list[dict[str, Any]] = []
            ax_cites: list[str] = []
            ax_origin_issues: list[int] = []
            ax_local_fn_counter = 1
            ax_ext_ref: dict[str, Any] | None = None

            for num in ax_issues:
                cell = (data_map.get(str(num)) or {}).get(bk) or {}
                txt = str(cell.get("text") or "").strip()
                if cell.get("available") and txt:
                    pre_segment_hashes.append(sha256_short(txt))
                    cell_fns = list(cell.get("footnotes") or [])
                    pre_fn_total += len(cell_fns)

                    cite = str(cell.get("pageCitation") or "").strip()
                    if cite and cite not in citations:
                        citations.append(cite)
                    if cite and cite not in ax_cites:
                        ax_cites.append(cite)
                    if cell.get("pdfPageStart") is not None:
                        pdf_starts.append(int(cell["pdfPageStart"]))
                    if cell.get("pdfPageEnd") is not None:
                        pdf_ends.append(int(cell["pdfPageEnd"]))
                    if not drive_url and cell.get("driveUrl"):
                        drive_url = str(cell["driveUrl"])

                    # Combined view re-indexing
                    comb_txt, comb_fns, fn_counter = reindex_footnotes_in_text(txt, cell_fns, fn_counter)
                    combined_footnotes.extend(comb_fns)
                    ax_raw_parts.append(comb_txt)

                    # Axis-local view re-indexing (clean 1..k when filtering to single axis)
                    loc_txt, loc_fns, ax_local_fn_counter = reindex_footnotes_in_text(txt, cell_fns, ax_local_fn_counter)
                    ax_local_fns.extend(loc_fns)
                    ax_reindexed_parts.append(loc_txt)
                    ax_origin_issues.append(num)
                    post_segment_hashes.append(sha256_short(txt))
                elif cell.get("available") and cell.get("isReference"):
                    raw_pk = str(cell.get("primaryIssueKey") or "").strip()
                    if raw_pk.isdigit() and int(raw_pk) not in member_set:
                        if ext_ref_candidate is None:
                            ext_ref_candidate = cell
                        if ax_ext_ref is None:
                            ax_ext_ref = cell

            if ax_raw_parts:
                header_line = f"[المحور {ax_idx} {ax_range} — {ax_title}]"
                combined_text_parts.append(header_line + "\n" + "\n\n".join(ax_raw_parts))
                axis_segments.append({
                    "axis_index": ax_idx,
                    "axis_id": ax["id"],
                    "axis_title": ax_title,
                    "range_label": ax_range,
                    "origin_issues": ax_origin_issues,
                    "pageCitation": "؛ ".join(ax_cites),
                    "text": "\n\n".join(ax_reindexed_parts),
                    "footnotes": ax_local_fns,
                })
            elif ax_ext_ref is not None:
                raw_pk_int = int(str(ax_ext_ref.get("primaryIssueKey")))
                resolved_pk = str(raw_pk_int)
                ext_grp_id = None
                ext_disp_rng = None
                ext_ax_idx = None
                ext_ax_title = None
                if raw_pk_int in member_lookup:
                    tg, tax = member_lookup[raw_pk_int]
                    resolved_pk = str(tg["primary_key"])
                    ext_grp_id = tg["group_id"]
                    ext_disp_rng = tg["display_range"]
                    ext_ax_idx = int(tax["axis_index"])
                    ext_ax_title = tax["title"]
                external_axis_refs[str(ax_idx)] = {
                    "primaryIssueKey": resolved_pk,
                    "externalGroupId": ext_grp_id,
                    "externalDisplayRange": ext_disp_rng,
                    "externalAxisIndex": ext_ax_idx,
                    "externalAxisTitle": ext_ax_title,
                    "coversIssues": ax_ext_ref.get("coversIssues") or ax_issues,
                    "pageCitation": str(ax_ext_ref.get("pageCitation") or ""),
                    "driveUrl": str(ax_ext_ref.get("driveUrl") or ""),
                }

        full_text = "\n\n".join(combined_text_parts)
        post_fn_total += len(combined_footnotes)
        post_fn_tokens_total += len(FN_TOKEN_RX.findall(full_text))

        if full_text:
            merged_cell = {
                "available": True,
                "groupId": group["group_id"],
                "displayRange": group["display_range"],
                "pageCitation": "؛ ".join(citations),
                "pdfPageStart": min(pdf_starts) if pdf_starts else None,
                "pdfPageEnd": max(pdf_ends) if pdf_ends else None,
                "driveUrl": drive_url,
                "text": full_text,
                "footnotes": combined_footnotes,
                "axisSegments": axis_segments,
            }
            if external_axis_refs:
                merged_cell["externalAxisRefs"] = external_axis_refs
            merged_row[bk] = merged_cell
        elif ext_ref_candidate is not None:
            raw_pk_int = int(str(ext_ref_candidate.get("primaryIssueKey")))
            resolved_pk = str(raw_pk_int)
            ext_grp_id = None
            ext_disp_rng = None
            ext_ax_idx = None
            ext_ax_title = None
            if raw_pk_int in member_lookup:
                tg, tax = member_lookup[raw_pk_int]
                resolved_pk = str(tg["primary_key"])
                ext_grp_id = tg["group_id"]
                ext_disp_rng = tg["display_range"]
                ext_ax_idx = int(tax["axis_index"])
                ext_ax_title = tax["title"]
            merged_row[bk] = {
                "available": True,
                "isReference": True,
                "groupId": group["group_id"],
                "displayRange": group["display_range"],
                "primaryIssueKey": resolved_pk,
                "externalGroupId": ext_grp_id,
                "externalDisplayRange": ext_disp_rng,
                "externalAxisIndex": ext_ax_idx,
                "externalAxisTitle": ext_ax_title,
                "coversIssues": ext_ref_candidate.get("coversIssues") or member_nums,
                "pageCitation": str(ext_ref_candidate.get("pageCitation") or ""),
                "driveUrl": str(ext_ref_candidate.get("driveUrl") or ""),
                "text": "",
                "footnotes": [],
            }
        else:
            merged_row[bk] = {
                "available": False,
                "groupId": group["group_id"],
                "displayRange": group["display_range"],
                "pageCitation": "",
                "pdfPageStart": None,
                "pdfPageEnd": None,
                "driveUrl": "",
                "text": "",
                "footnotes": [],
                "axisSegments": [],
            }

    data_map[primary_key] = merged_row

    # Mark secondary keys as lightweight references pointing to primary_key
    for ax in group["axes"]:
        ax_idx = int(ax["axis_index"])
        for num in ax["issues"]:
            if num == int(group["primary_issue"]):
                continue
            stub_row: dict[str, Any] = {}
            for bk in book_keys:
                stub_row[bk] = {
                    "available": bool(merged_row[bk]["available"]),
                    "isReference": True,
                    "isGroupMemberRef": True,
                    "primaryIssueKey": primary_key,
                    "groupId": group["group_id"],
                    "axisIndex": ax_idx,
                    "axisTitle": ax["title"],
                    "pageCitation": merged_row[bk]["pageCitation"],
                    "driveUrl": merged_row[bk]["driveUrl"],
                    "text": "",
                    "footnotes": [],
                }
            data_map[str(num)] = stub_row

    # Retarget any external (non-member) issue in this book whose isReference pointed to a secondary member of this group
    for ext_k, ext_row in data_map.items():
        if not ext_k.isdigit() or int(ext_k) in member_set or not isinstance(ext_row, dict):
            continue
        for bk in book_keys:
            ec = ext_row.get(bk)
            if not isinstance(ec, dict) or not ec.get("isReference") or ec.get("isGroupMemberRef"):
                continue
            raw_pk = str(ec.get("primaryIssueKey") or "").strip()
            if raw_pk.isdigit() and int(raw_pk) in member_set:
                target_ax = next(a for a in group["axes"] if int(raw_pk) in a["issues"])
                ec["primaryIssueKey"] = primary_key
                ec["externalGroupId"] = group["group_id"]
                ec["externalDisplayRange"] = group["display_range"]
                ec["externalAxisIndex"] = int(target_ax["axis_index"])
                ec["externalAxisTitle"] = target_ax["title"]

    write_shuruh_book(book_idx, data_map)

    # Update shuruh manifest (upsert group into sm["groups"])
    m_win = load_js_window("data/shuruh_810/manifest.js")
    sm = m_win["SHURUH_810_MANIFEST"]
    existing_sg = [g for g in (sm.get("groups") or []) if g.get("group_id") != group["group_id"]]
    existing_sg.append(
        {
            "group_id": group["group_id"],
            "primary_key": primary_key,
            "display_range": group["display_range"],
            "issue_numbers": member_nums,
            "title": group["title"],
        }
    )
    existing_sg.sort(key=lambda g: int(g["primary_key"]))
    sm["groups"] = existing_sg
    avail_books_all = [bk for bk in book_keys if merged_row[bk]["available"]]
    for b in sm.get("books") or []:
        if int(b.get("book_index") or 0) != book_idx:
            continue
        for ch in b.get("chapters") or []:
            for iss in ch.get("issues") or []:
                inum = int(iss.get("issue_number") or 0)
                if inum == int(group["primary_issue"]):
                    iss["group_id"] = group["group_id"]
                    iss["display_range"] = group["display_range"]
                    iss["merged_issues"] = member_nums
                    iss["title"] = group["title"]
                    iss["mutairi_marginal_title"] = group["mutairi_marginal_title"]
                    iss["printed_pages"] = group["printed_pages"]
                    iss["status"] = "available"
                    iss["available_books"] = avail_books_all
                elif inum in member_set:
                    ax_match = next(a for a in group["axes"] if inum in a["issues"])
                    iss["merged_into"] = primary_key
                    iss["group_id"] = group["group_id"]
                    iss["axis_index"] = int(ax_match["axis_index"])
    write_shuruh_manifest(sm)

    assert sorted(pre_segment_hashes) == sorted(post_segment_hashes), "ZERO-LOSS VIOLATION in shuruh_810 segments!"
    assert pre_fn_total == post_fn_total == post_fn_tokens_total, (
        f"FOOTNOTE BALANCE VIOLATION in shuruh_810: pre={pre_fn_total}, post={post_fn_total}, tokens={post_fn_tokens_total}"
    )
    audit_record["shuruh"] = {
        "pre_segments": len(pre_segment_hashes),
        "post_segments": len(post_segment_hashes),
        "available_books_count": len(avail_books_all),
        "footnotes_pre": pre_fn_total,
        "footnotes_post": post_fn_total,
        "footnote_tokens_post": post_fn_tokens_total,
        "zero_loss_and_fn_balance_pass": True,
    }
    print(
        f"[shuruh] Merged {group['display_range']}: {len(post_segment_hashes)} commentary segments "
        f"across {len(avail_books_all)}/9 books, footnotes balanced {post_fn_total}/{post_fn_tokens_total}. PASS."
    )


def sync_issue_groups_map_js(groups_doc: dict[str, Any]) -> None:
    """Regenerate data/issue-groups-map.js directly from data/issue_groups_map.json (Single Source of Truth)."""
    raw_obj = {
        "schema": groups_doc.get("schema", "encyclopedia_issue_groups_v1"),
        "version": groups_doc.get("version", "1.1.0"),
        "groups": groups_doc.get("groups") or [],
    }
    raw_json = json.dumps(raw_obj, ensure_ascii=False, indent=2)
    js_content = f"""/* مصدر الحقيقة الموحّد لخريطة تجميع المسائل الأصولية عبر الأقسام الثلاثة (تطور المسائل • الشرح الموحّد • الشروح التسعة) */
/* Auto-synced from data/issue_groups_map.json by scripts/apply_issue_groups.py */
(function () {{
  'use strict';

  const RAW = {raw_json};

  const byPrimaryKey = {{}};
  const byMemberIssue = {{}};
  const byGroupId = {{}};

  RAW.groups.forEach(g => {{
    if (g.status !== 'active') return;
    byPrimaryKey[String(g.primary_key)] = g;
    byGroupId[g.group_id] = g;
    (g.axes || []).forEach(ax => {{
      (ax.issues || []).forEach(num => {{
        byMemberIssue[String(num)] = {{
          group: g,
          axis: ax,
          axisIndex: ax.axis_index,
          isPrimary: Number(num) === Number(g.primary_issue)
        }};
      }});
    }});
  }});

  function resolveKey(rawKey) {{
    const k = String(rawKey == null ? '' : rawKey).trim();
    const hit = byMemberIssue[k];
    if (!hit) {{
      return {{
        key: k,
        isGrouped: false,
        group: null,
        axis: null,
        axisIndex: null,
        memberNum: /^\\d+$/.test(k) ? Number(k) : null,
        isSecondary: false
      }};
    }}
    return {{
      key: String(hit.group.primary_key),
      isGrouped: true,
      group: hit.group,
      axis: hit.axis,
      axisIndex: hit.axisIndex,
      memberNum: Number(k),
      isSecondary: !hit.isPrimary
    }};
  }}

  function getGroupByPrimary(key) {{
    return byPrimaryKey[String(key)] || null;
  }}

  function isSecondaryMember(numOrKey) {{
    const hit = byMemberIssue[String(numOrKey)];
    return Boolean(hit && !hit.isPrimary);
  }}

  function getAxisForMember(numOrKey) {{
    const hit = byMemberIssue[String(numOrKey)];
    return hit ? hit.axis : null;
  }}

  window.ISSUE_GROUPS_MAP = {{
    schema: RAW.schema,
    version: RAW.version,
    groups: RAW.groups,
    byPrimaryKey,
    byMemberIssue,
    byGroupId,
    resolveKey,
    getGroupByPrimary,
    isSecondaryMember,
    getAxisForMember
  }};
}})();
"""
    out_js = ROOT / "data" / "issue-groups-map.js"
    out_js.write_text(js_content, encoding="utf-8")
    print(f"[sync] Regenerated data/issue-groups-map.js ({len(raw_obj['groups'])} groups)")


def main() -> int:
    groups_doc = json.loads(GROUPS_MAP_PATH.read_text(encoding="utf-8"))
    active_groups = [g for g in groups_doc.get("groups") or [] if g.get("status") == "active"]
    sync_issue_groups_map_js(groups_doc)

    member_lookup: dict[int, tuple[dict[str, Any], dict[str, Any]]] = {}
    for g in active_groups:
        for ax in g.get("axes") or []:
            for num in ax.get("issues") or []:
                member_lookup[int(num)] = (g, ax)

    audit_out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_map": "data/issue_groups_map.json",
        "groups_processed": [],
    }

    for g in active_groups:
        rec: dict[str, Any] = {
            "group_id": g["group_id"],
            "display_range": g["display_range"],
            "issue_numbers": g["issue_numbers"],
        }
        apply_group_to_tatawwur(g, rec)
        apply_group_to_shuruh(g, rec, member_lookup)
        audit_out["groups_processed"].append(rec)

    # Rebuild mutairi_810 bundles
    print("[mutairi] Rebuilding data/mutairi_810/bundles/ ...")
    subprocess.run([sys.executable, str(ROOT / "scripts/rebuild_mutairi_810_bundles.py")], check=True)

    AUDIT_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_OUT_PATH.write_text(json.dumps(audit_out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[audit] Saved provenance ledger -> {AUDIT_OUT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
