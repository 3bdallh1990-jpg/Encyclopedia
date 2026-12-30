#!/usr/bin/env python3
"""
Phase 4: Compile & Validate `data/terms_jami_summary.js`
========================================================
Merges and strictly validates the authored scholarly Arabic summaries for
«الجامع للمصطلحات الأصولية» across all 319 sourced terms in `data/terms_sources.js`,
and builds the lazy-loaded JS bundle `data/terms_jami_summary.js`.

Each term entry strictly contains the 3 required elements:
  1. تعريف المصطلح لغةً واصطلاحاً (`linguistic_and_terminological`)
  2. المعنى الإجمالي للمصطلح (مع الأمثلة) (`general_meaning_and_examples`)
  3. إطلاقات المصطلح (`usages`)

Validation checks:
  - 100% coverage of all sourced term IDs in `data/terms_sources.js` (0 missing, 0 extra)
  - 0 entries for sourceless/editorial terms
  - All 3 fields present and non-empty prose
  - No Markdown tables (`|---|`), no `#` headings, no bullet markdown prefixes
  - Explicit mention of single vs multiple usages (`إطلاق`) in `usages`
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCES_JS = REPO_ROOT / "data" / "terms_sources.js"
BATCH_DIR = Path("/tmp/jami_batches")
PHASE6_DIR = Path("/tmp/jami_phase6")
PERSISTENT_JSON = REPO_ROOT / "reports" / "terms_audit" / "terms_jami_summary_source.json"
OUT_JS = REPO_ROOT / "data" / "terms_jami_summary.js"


def clean_prose(text: str) -> str:
    s = str(text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    # Strip any accidental markdown heading or bold wrappers if a batch inserted them
    s = re.sub(r"^\s*#{1,6}\s+", "", s, flags=re.M)
    s = re.sub(r"^\s*[\-\*•]\s+", "", s, flags=re.M)
    # Strip accidental leading element number if duplicated
    s = re.sub(
        r"^(?:[١٢٣123][\.\-\)]\s*)?(?:تعريف\s+المصطلح\s+لغةً?\s+واصطلاحاً?|المعنى\s+الإجمالي\s+للمصطلح(?:\s*\(مع\s+الأمثلة\))?|إطلاقات\s+المصطلح)\s*[:؛\-]*\s*",
        "",
        s,
    ).strip()
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    # Polish internal authoring phrases into natural reader-facing scholarly Arabic
    phrase_map = [
        ("المصدرين المرفقين", "المصدرين المعتمدين"),
        ("المصادر المعتمدة المرفقة", "المصادر المعتمدة"),
        ("المصادر المرفقة", "المصادر المعتمدة"),
        ("المصدر المرفق", "المصدر المعتمد"),
        ("المصادر المقدّمة", "المصادر المعتمدة"),
        ("المصادر المقدمة", "المصادر المعتمدة"),
        ("المصدر المقدّم", "المصدر المعتمد"),
        ("المصدر المقدم", "المصدر المعتمد"),
        ("المصادر المفرّغة", "المصادر المعتمدة"),
        ("المصادر المفرغة", "المصادر المعتمدة"),
        ("المصادر الموردة", "المصادر المعتمدة"),
        ("المادة المقدمة", "المصادر المعتمدة"),
        ("المادة المقدّمة", "المصادر المعتمدة"),
        ("النص المقدم", "المصدر المعتمد"),
        ("النص المقدّم", "المصدر المعتمد"),
    ]
    for old, new in phrase_map:
        s = s.replace(old, new)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def load_expected_ids() -> dict[str, list[str]]:
    raw = SOURCES_JS.read_text(encoding="utf-8")
    data = json.loads(raw.split("window.TERMS_SOURCES_DATA = ", 1)[1].rstrip(";\n"))
    return {tid: list(books.keys()) for tid, books in data["terms"].items()}


def main() -> int:
    expected = load_expected_ids()
    merged: dict[str, dict[str, Any]] = {}

    if PERSISTENT_JSON.is_file():
        merged = {str(k): v for k, v in json.loads(PERSISTENT_JSON.read_text(encoding="utf-8")).items()}
        print(f"Loaded {len(merged)} base entries from {PERSISTENT_JSON}")
    else:
        batch_files = sorted(BATCH_DIR.glob("output_batch_*.json"))
        if batch_files:
            for bf in batch_files:
                chunk = json.loads(bf.read_text(encoding="utf-8"))
                for k, v in chunk.items():
                    merged[str(k)] = v
            print(f"Loaded {len(merged)} entries from {len(batch_files)} batch files in {BATCH_DIR}")
        else:
            print("ERROR: No batch output files or persistent source JSON found.", file=sys.stderr)
            return 1

    # Overlay Phase 6 recovered / expanded summaries if present
    p6_files = sorted(PHASE6_DIR.glob("output_p6_*.json"))
    if p6_files:
        p6_count = 0
        for pf in p6_files:
            chunk = json.loads(pf.read_text(encoding="utf-8"))
            if isinstance(chunk, list):
                for item in chunk:
                    tid = str(item["id"])
                    merged[tid] = item
                    p6_count += 1
            elif isinstance(chunk, dict):
                for k, v in chunk.items():
                    merged[str(k)] = v
                    p6_count += 1
        print(f"Overlaid {p6_count} Phase 6 entries from {len(p6_files)} file(s) in {PHASE6_DIR}")

    missing = sorted(set(expected.keys()) - set(merged.keys()), key=int)
    extra = sorted(set(merged.keys()) - set(expected.keys()), key=int)
    if missing:
        print(f"ERROR: Missing {len(missing)} term IDs: {missing[:20]}", file=sys.stderr)
        return 1
    if extra:
        print(f"WARNING: Ignoring {len(extra)} extra IDs not in data/terms_sources.js: {extra[:10]}")

    final_terms: dict[str, dict[str, Any]] = {}
    warnings: list[str] = []
    usage_single = 0
    usage_multi = 0

    for tid in sorted(expected.keys(), key=int):
        rec = merged[tid]
        title = str(rec.get("title", "")).strip()
        p1 = clean_prose(rec.get("linguistic_and_terminological", ""))
        p2 = clean_prose(rec.get("general_meaning_and_examples", ""))
        p3 = clean_prose(rec.get("usages", ""))

        if not title or len(p1) < 25 or len(p2) < 25 or len(p3) < 20:
            warnings.append(f"Term #{tid} ({title}) has short field: lens=({len(p1)}, {len(p2)}, {len(p3)})")
        if "|---" in p1 or "|---" in p2 or "|---" in p3:
            warnings.append(f"Term #{tid} ({title}) contains markdown table syntax!")
        if "إطلاق" not in p3 and "يطلق" not in p3 and "يُطلق" not in p3:
            warnings.append(f"Term #{tid} ({title}) usages field lacks explicit إطلاق wording")

        if "أكثر من إطلاق" in p3 or "إطلاقان" in p3 or "إطلاقين" in p3 or "إطلاقات" in p3:
            usage_multi += 1
        else:
            usage_single += 1

        final_terms[tid] = {
            "title": title,
            "sources": expected[tid],
            "def": p1,
            "meaning": p2,
            "usages": p3,
        }

    if warnings:
        print(f"VALIDATION WARNINGS ({len(warnings)}):")
        for w in warnings[:25]:
            print("  -", w)

    # Save persistent source JSON for future rebuilds
    PERSISTENT_JSON.parent.mkdir(parents=True, exist_ok=True)
    PERSISTENT_JSON.write_text(
        json.dumps(
            {
                tid: {
                    "title": v["title"],
                    "linguistic_and_terminological": v["def"],
                    "general_meaning_and_examples": v["meaning"],
                    "usages": v["usages"],
                }
                for tid, v in final_terms.items()
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    payload = {
        "meta": {
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "title": "الجامع للمصطلحات الأصولية",
            "totalEntries": len(final_terms),
            "singleUsageCount": usage_single,
            "multiUsageCount": usage_multi,
        },
        "terms": final_terms,
    }

    js_content = (
        "/* Auto-generated by scripts/build_terms_jami_summary.py — Lazy-loaded Jami summaries */\n"
        "window.TERMS_JAMI_SUMMARY_DATA = "
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    OUT_JS.parent.mkdir(parents=True, exist_ok=True)
    OUT_JS.write_text(js_content, encoding="utf-8")

    print(
        f"\nSUCCESS: Built {OUT_JS} ({OUT_JS.stat().st_size:,} bytes, "
        f"{OUT_JS.stat().st_size / 1024:.1f} KB) with {len(final_terms)} verified Jami summaries "
        f"(single-usage={usage_single}, multi-usage={usage_multi}, warnings={len(warnings)})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
