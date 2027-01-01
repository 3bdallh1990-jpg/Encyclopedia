#!/usr/bin/env python3
"""
Rebuild `data/mutairi_810/bundles/book_01.js`..`book_12.js`, `books_manifest.json`,
and `bundles/manifest.js` directly from the edited `data/mutairi_810/issues/issue_*.json`
files while preserving `data/mutairi_810/section_intros.json` (12 books + 105 chapters).
"""

from __future__ import annotations

import json
import pathlib
import sys
from collections import Counter
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from sync_sharh_section_intros import merge_intros_into_manifest, validate_section_intros

OUT_ROOT = ROOT / "data" / "mutairi_810"
OUT_ISSUES_DIR = OUT_ROOT / "issues"
OUT_BUNDLES_DIR = OUT_ROOT / "bundles"
INTROS_PATH = OUT_ROOT / "section_intros.json"

# (book_index, start_issue, end_issue, physical_bundle_num)
BATCHES = [
    (1, 1, 12, 1),
    (2, 13, 41, 1),
    (3, 42, 133, 2),
    (4, 134, 228, 3),
    (5, 229, 287, 4),
    (6, 288, 373, 5),
    (7, 374, 450, 6),
    (8, 451, 528, 7),
    (9, 529, 585, 8),
    (10, 586, 658, 9),
    (11, 659, 708, 10),
    (12, 709, 786, 11),
    (13, 787, 810, 12),
]


def flatten_sub_items(sub_items: list[dict]) -> list[dict]:
    out = []
    for si in sub_items or []:
        out.append(si)
        if si.get("children"):
            out.extend(flatten_sub_items(si["children"]))
    return out


def main() -> int:
    OUT_BUNDLES_DIR.mkdir(parents=True, exist_ok=True)
    prev_manifest = json.loads((OUT_ROOT / "books_manifest.json").read_text(encoding="utf-8"))
    intro_obj = json.loads((OUT_ROOT / "intro.json").read_text(encoding="utf-8"))
    outro_obj = json.loads((OUT_ROOT / "outro.json").read_text(encoding="utf-8"))
    intros_obj = json.loads(INTROS_PATH.read_text(encoding="utf-8"))

    books_manifest = []
    status_totals = Counter()
    bundles_by_num: dict[int, dict] = {}
    bundle_meta_by_num: dict[int, dict] = {}

    for bi, lo, hi, bundle_num in BATCHES:
        bundle_data = bundles_by_num.setdefault(bundle_num, {})
        bmeta = bundle_meta_by_num.setdefault(bundle_num, {"titles": [], "lo": lo, "hi": hi})
        bmeta["lo"] = min(bmeta["lo"], lo)
        bmeta["hi"] = max(bmeta["hi"], hi)

        if bundle_num == 1 and "intro" not in bundle_data:
            bundle_data["intro"] = intro_obj
        chapters: list[dict] = []
        book_title = ""
        pages_set: set[int] = set()
        book_status = Counter()

        for n in range(lo, hi + 1):
            issue_obj = json.loads((OUT_ISSUES_DIR / f"issue_{n:03d}.json").read_text(encoding="utf-8"))
            bundle_data[str(n)] = issue_obj
            if not book_title:
                book_title = issue_obj["book_or_bab"]
            pages_set.update(issue_obj.get("printed_pages", []))
            st = issue_obj["sharh_status"]
            book_status[st] += 1
            status_totals[st] += 1

            ch_name = issue_obj["chapter_or_fasl"]
            if not chapters or chapters[-1]["chapter_or_fasl"] != ch_name:
                chapters.append({
                    "chapter_or_fasl": ch_name,
                    "start_issue": n,
                    "end_issue": n,
                    "issue_count": 0,
                    "issues": [],
                })
            ch = chapters[-1]
            ch["end_issue"] = n
            ch["issue_count"] += 1
            issue_meta = {
                "issue_number": n,
                "title": issue_obj["title"],
                "mutairi_marginal_title": issue_obj["mutairi_marginal_title"],
                "printed_pages": issue_obj["printed_pages"],
                "sharh_status": st,
                "sharh_status_label": issue_obj["sharh_status_label"],
                "sub_items_count": len(flatten_sub_items(issue_obj.get("sub_items", []))),
            }
            for opt_key in (
                "issue_classification",
                "merged_with_issue",
                "merged_with_title",
                "merged_direction",
            ):
                if issue_obj.get(opt_key) is not None:
                    issue_meta[opt_key] = issue_obj[opt_key]
            ch["issues"].append(issue_meta)

        if book_title and book_title not in bmeta["titles"]:
            bmeta["titles"].append(book_title)

        if bundle_num == 12:
            bundle_data["outro"] = outro_obj

        bundle_file = f"book_{bundle_num:02d}.js"
        books_manifest.append({
            "book_index": bi,
            "book_or_bab": book_title,
            "bundle_file": bundle_file,
            "start_issue": lo,
            "end_issue": hi,
            "issue_count": hi - lo + 1,
            "printed_pages_range": [min(pages_set), max(pages_set)] if pages_set else [],
            "status_counts": dict(book_status),
            "chapters_count": len(chapters),
            "chapters": chapters,
        })

    for bundle_num in sorted(bundles_by_num):
        bundle_file = f"book_{bundle_num:02d}.js"
        bmeta = bundle_meta_by_num[bundle_num]
        titles_label = " + ".join(bmeta["titles"])
        js_body = (
            f"/* حزمة الكتاب ({bundle_num}): {titles_label} — المسائل [{bmeta['lo']}] إلى [{bmeta['hi']}] */\n"
            f"window.MUTAIRI_810_DATA = window.MUTAIRI_810_DATA || {{}};\n"
            f"Object.assign(window.MUTAIRI_810_DATA, "
            + json.dumps(bundles_by_num[bundle_num], ensure_ascii=False, separators=(",", ":"))
            + ");\n"
        )
        (OUT_BUNDLES_DIR / bundle_file).write_text(js_body, encoding="utf-8")

    manifest = {
        "schema": "mutairi_810_manifest_v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "book_title": prev_manifest["book_title"],
        "author": prev_manifest["author"],
        "edition": prev_manifest["edition"],
        "total_issues": 810,
        "total_books": len(books_manifest),
        "total_chapters": sum(b["chapters_count"] for b in books_manifest),
        "status_totals": dict(status_totals),
        "has_intro": True,
        "has_outro": True,
        "intro": prev_manifest["intro"],
        "outro": prev_manifest["outro"],
        "books": books_manifest,
    }

    errors = validate_section_intros(manifest, intros_obj)
    if errors:
        print("SECTION INTROS VALIDATION FAILED:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    merged = merge_intros_into_manifest(manifest, intros_obj)
    (OUT_ROOT / "books_manifest.json").write_text(
        json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (OUT_BUNDLES_DIR / "manifest.js").write_text(
        "/* فهرس الشرح الموحد المعتمد — التسلسل الكامل [1]–[810] + مقدمة المتن وخاتمة الكتاب + تمهيدات الأبواب والفصول */\n"
        "window.MUTAIRI_810_MANIFEST = "
        + json.dumps(merged, ensure_ascii=False, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )
    print(f"✓ Rebuilt all {len(bundles_by_num)} book bundles ({len(books_manifest)} sections, {manifest['total_chapters']} chapters) + books_manifest.json + manifest.js (status={dict(status_totals)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
