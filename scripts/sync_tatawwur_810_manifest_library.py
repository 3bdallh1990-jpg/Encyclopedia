#!/usr/bin/env python3
"""Append TATAWWUR_810_PRINTED_LIBRARY and TATAWWUR_810_PROJECT_INTRO into data/tatawwur_810/manifest.js
after PDFs, 6 Scientific Indexes, and covers have been built & merged.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import fitz  # PyMuPDF

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from tatawwur_intros import PROJECT_INTRO
from tatawwur_print_common import PDF_DIR, REPO_DIR

DATA_810_DIR = Path(REPO_DIR) / "data" / "tatawwur_810"
PLAN_PATH = DATA_810_DIR / "printed_volumes_plan.json"
MANIFEST_PATH = DATA_810_DIR / "manifest.js"


def main() -> int:
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    printed_lib = []
    for v in plan["volumes"]:
        vn = int(v["vol"])
        pdf_rel = f"tatawwur_pdf/{v['base_name']}.pdf"
        pdf_abs = Path(REPO_DIR) / pdf_rel
        if not pdf_abs.exists():
            raise FileNotFoundError(f"Missing PDF: {pdf_abs}")
        doc = fitz.open(str(pdf_abs))
        pages = len(doc)
        doc.close()
        size_mb = round(pdf_abs.stat().st_size / (1024 * 1024), 2)
        v["merged_pages"] = pages
        v["pdf_mb"] = size_mb
        v["pdf_path"] = pdf_rel

        printed_lib.append({
            "vol": vn,
            "key": v["key"],
            "badge": v["vol_label"],
            "title": v["title"],
            "subject": v["subject"],
            "spineShort": v.get("spine_short_subj") or v["subject"],
            "issueStart": int(v["issue_start"]),
            "issueEnd": int(v["issue_end"]),
            "issueCount": int(v["issue_count"]),
            "coveredCount": int(v.get("covered_count") or 0),
            "pendingCount": int(v.get("pending_count") or 0),
            "entriesCount": int(v.get("entries_count") or 0),
            "pages": pages,
            "pdf": pdf_rel,
            "pdfSizeMB": size_mb,
            "coverWebp": f"assets/covers/tatawwur/vol_{vn}.webp",
            "coverPng": f"assets/covers/tatawwur/vol_{vn}.png",
            "firstKey": v.get("first_key") or "",
            "isIndexVolume": bool(v.get("is_index_volume")),
        })

    # Update both plan JSONs with exact final merged page counts
    PLAN_PATH.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    (Path(REPO_DIR) / "data" / "tatawwur" / "printed_volumes_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Rewrite manifest.js cleanly preserving window.TATAWWUR_810_MANIFEST line
    raw = MANIFEST_PATH.read_text(encoding="utf-8")
    m = re.search(r"(window\.TATAWWUR_810_MANIFEST=\{.*?\};)", raw, re.S)
    if not m:
        raise RuntimeError("Could not locate window.TATAWWUR_810_MANIFEST in manifest.js")
    base_line = m.group(1)

    new_js = (
        "/* Auto-generated Tatawwur 810 Manifest — Pure [1]–[810] + intro + outro + Printed Library */\n"
        f"{base_line}\n"
        f"window.TATAWWUR_810_PRINTED_LIBRARY={json.dumps(printed_lib, ensure_ascii=False, separators=(',', ':'))};\n"
        f"window.TATAWWUR_810_PROJECT_INTRO={json.dumps(PROJECT_INTRO, ensure_ascii=False, separators=(',', ':'))};\n"
    )
    MANIFEST_PATH.write_text(new_js, encoding="utf-8")
    subprocess.run(["node", "--check", str(MANIFEST_PATH)], check=True)
    total_pgs = sum(x["pages"] for x in printed_lib)
    total_mb = sum(x["pdfSizeMB"] for x in printed_lib)
    print(f"Synced {len(printed_lib)} printed volumes into {MANIFEST_PATH} ({total_pgs:,d} pages, {total_mb:.2f} MB) — node --check PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
