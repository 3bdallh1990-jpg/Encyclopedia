#!/usr/bin/env python3
"""Programmatic verification script for Mukhtasar al-Tahrir numbered extraction."""

from __future__ import annotations

import glob
import json
import re
import sys
from pathlib import Path

from docx import Document

BASE_DIR = Path(__file__).resolve().parent.parent
BATCHES_DIR = BASE_DIR / "batches"
JSON_OUT = BASE_DIR / "mukhtasar_tahrir_numbered.json"
MD_OUT = BASE_DIR / "mukhtasar_tahrir_numbered.md"
DOCX_OUT = BASE_DIR / "mukhtasar_tahrir_numbered.docx"
PROGRESS_OUT = BASE_DIR / "progress.json"


def check_sub_items(sub_items: list[dict], parent_prefix: str, errors: list[str]) -> int:
    count = 0
    for idx, item in enumerate(sub_items, start=1):
        expected_code = f"{parent_prefix}.{idx}"
        actual_code = item.get("code", "")
        if actual_code != expected_code:
            errors.append(f"Sub-item code mismatch: expected '{expected_code}', got '{actual_code}'")
        if not item.get("text", "").strip():
            errors.append(f"Empty sub-item text at '{actual_code}'")
        count += 1
        children = item.get("children") or []
        if children:
            count += check_sub_items(children, expected_code, errors)
    return count


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    batch_files = sorted(glob.glob(str(BATCHES_DIR / "batch_*.json")))
    if not batch_files:
        print("FAIL: No batch_*.json files found.")
        return 1

    batches = [json.loads(Path(f).read_text(encoding="utf-8")) for f in batch_files]
    batches.sort(key=lambda b: b["batch_number"])

    # Check batch numbering continuity
    for idx, b in enumerate(batches, start=1):
        if b["batch_number"] != idx:
            errors.append(f"Batch sequence gap/mismatch: expected batch {idx}, got {b['batch_number']}")

    # Check unified JSON exists and matches batches
    if not JSON_OUT.exists():
        errors.append(f"Missing unified JSON: {JSON_OUT}")
        unified = {"issues": []}
    else:
        unified = json.loads(JSON_OUT.read_text(encoding="utf-8"))

    batch_issues: list[dict] = []
    covered_pages: set[int] = set()
    expected_pages: set[int] = set()

    for b in batches:
        p_start = b["printed_pages"]["start"]
        p_end = b["printed_pages"]["end"]
        expected_pages.update(range(p_start, p_end + 1))
        if b.get("intro_section"):
            covered_pages.update(b["intro_section"].get("printed_pages", []))
        if b.get("outro_section"):
            covered_pages.update(b["outro_section"].get("printed_pages", []))
        for issue in b.get("issues", []):
            batch_issues.append(issue)
            covered_pages.update(issue.get("printed_pages", []))

    unified_issues = unified.get("issues", [])
    if len(batch_issues) != len(unified_issues):
        errors.append(f"Issue count mismatch between batches ({len(batch_issues)}) and unified JSON ({len(unified_issues)})")

    # Check strict sequential issue numbering: 1..N with zero gaps, zero duplicates
    seen_nums: set[int] = set()
    total_sub_items = 0
    review_items: list[tuple[int, str]] = []
    prev_page = 0

    for expected_num, issue in enumerate(unified_issues, start=1):
        num = issue.get("issue_number")
        if num in seen_nums:
            errors.append(f"Duplicate issue_number detected: [{num}]")
        seen_nums.add(num)
        if num != expected_num:
            errors.append(f"Sequence gap/mismatch at index {expected_num}: expected [{expected_num}], got [{num}]")

        # Required fields
        for field in ("book_or_bab", "chapter_or_fasl", "title", "matn_text"):
            if not isinstance(issue.get(field), str) or not issue[field].strip():
                errors.append(f"Issue [{num}] missing or empty required field '{field}'")

        pages = issue.get("printed_pages")
        if not isinstance(pages, list) or not pages:
            errors.append(f"Issue [{num}] missing 'printed_pages'")
        else:
            if pages[0] < prev_page:
                errors.append(f"Issue [{num}] page regression: starts at p.{pages[0]} after p.{prev_page}")
            prev_page = pages[-1]

        # Sub-item code verification
        sub_items = issue.get("sub_items") or []
        if sub_items:
            total_sub_items += check_sub_items(sub_items, str(num), errors)

        # Check review markers
        raw_blob = json.dumps(issue, ensure_ascii=False)
        if issue.get("needs_review") or "[يحتاج مراجعة]" in raw_blob:
            review_items.append((num, issue.get("title", "")))

    # Page coverage check
    missing_pages = sorted(expected_pages - covered_pages)
    if missing_pages:
        errors.append(f"Uncovered printed pages across completed batches: {missing_pages}")

    # Check Markdown output exists, contains all [1]..[N] headings, and has ZERO tables
    if not MD_OUT.exists():
        errors.append(f"Missing Markdown output: {MD_OUT}")
    else:
        md_text = MD_OUT.read_text(encoding="utf-8")
        md_nums = [int(m) for m in re.findall(r"^#### \[(\d+)\]", md_text, flags=re.MULTILINE)]
        expected_list = list(range(1, len(unified_issues) + 1))
        if md_nums != expected_list:
            errors.append(f"Markdown issue sequence mismatch: found {len(md_nums)} headings vs expected {len(expected_list)}")
        if re.search(r"^\s*\|[-:\s|]+\|\s*$", md_text, flags=re.MULTILINE):
            errors.append("Markdown output contains a forbidden Markdown table!")

    # Check DOCX output exists and has ZERO tables
    if not DOCX_OUT.exists():
        errors.append(f"Missing DOCX output: {DOCX_OUT}")
    else:
        doc = Document(str(DOCX_OUT))
        if len(doc.tables) != 0:
            errors.append(f"DOCX output contains {len(doc.tables)} forbidden table(s)!")

    # Check progress.json consistency
    if not PROGRESS_OUT.exists():
        errors.append(f"Missing progress file: {PROGRESS_OUT}")
    else:
        prog = json.loads(PROGRESS_OUT.read_text(encoding="utf-8"))
        if prog.get("last_issue_number") != len(unified_issues):
            errors.append(
                f"progress.json last_issue_number ({prog.get('last_issue_number')}) != total issues ({len(unified_issues)})"
            )
        if prog.get("next_issue_number") != len(unified_issues) + 1:
            errors.append(
                f"progress.json next_issue_number ({prog.get('next_issue_number')}) != {len(unified_issues) + 1}"
            )

    # Print structured verification report
    print("=" * 64)
    print("VERIFICATION REPORT — مختصر التحرير (طبعة د. عبد الرحمن المطيري)")
    print("=" * 64)
    print(f"Completed batches:        {len(batches)} / 12")
    print(f"Printed pages covered:    {min(expected_pages)}–{max(expected_pages)} ({len(covered_pages)}/{len(expected_pages)} pages)")
    print(f"Total numbered issues:    {len(unified_issues)} ([1] .. [{len(unified_issues)}])")
    print(f"Total sub-items:          {total_sub_items}")
    print(f"Duplicate issue numbers:  0" if not any("Duplicate" in e for e in errors) else "Duplicate issue numbers:  FOUND")
    print(f"Sequence gaps:            0" if not any("Sequence gap" in e for e in errors) else "Sequence gaps:            FOUND")
    print(f"Markdown/DOCX tables:     0" if not any("table" in e.lower() for e in errors) else "Markdown/DOCX tables:     FOUND")
    print(f"Items [يحتاج مراجعة]:     {len(review_items)}")
    for rnum, rtitle in review_items:
        print(f"  - [{rnum}] {rtitle}")

    if warnings:
        print("\nWARNINGS:")
        for w in warnings:
            print(f"  ! {w}")

    if errors:
        print("\nFAIL — ERRORS DETECTED:")
        for e in errors:
            print(f"  ✗ {e}")
        return 1

    print("\nPASS — ALL CHECKS SUCCEEDED WITH ZERO ERRORS.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
