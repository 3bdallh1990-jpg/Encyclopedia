#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
تجزئة كتاب «القواعد والفوائد الأصولية» لابن اللحام (طبعة مكتبة الرشد، 1,578 صفحة)
من ملف data/qawaid_ibn_lahham/qawaid_rushd_full.json إلى ملفات JSON خفيفة قابلة للتحميل الكسول (Lazy Loading):
  - data/qawaid_ibn_lahham/web_chunks/manifest.json       (فهرس خفيف للـ 102 قسم)
  - data/qawaid_ibn_lahham/web_chunks/section_001.json..section_102.json
  - data/qawaid_ibn_lahham/web_chunks/search_index.json   (فهرس بحث خفيف يُحمّل عند البحث فقط)
"""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_JSON = REPO_ROOT / "data" / "qawaid_ibn_lahham" / "qawaid_rushd_full.json"
OUT_DIR = REPO_ROOT / "data" / "qawaid_ibn_lahham" / "web_chunks"

DIAC_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
FN_TAG_RE = re.compile(r"\[\[fn:[^\]]+\]\]")
WS_RE = re.compile(r"\s+")

PART_LABELS = {
    "study_intro": "مقدمة التحقيق والدراسة",
    "main_text": "متن القواعد والفوائد الأصولية",
    "general_indices": "الفهارس العامة",
}

VOL_RANGES = [
    ("vol0_study", "مقدمة التحقيق والدراسة", "study_intro"),
    ("vol1", "المجلد الأول (ص ١–٢٤٦)", "main_text"),
    ("vol2", "المجلد الثاني (ص ٢٥١–٤٩٧)", "main_text"),
    ("vol3", "المجلد الثالث (ص ٥٠٩–١٢٠١)", "main_text"),
    ("vol4_idx", "الفهارس العامة (ص ١٢٠٣–١٤١٢)", "general_indices"),
]


def normalize_search(text: str) -> str:
    t = FN_TAG_RE.sub(" ", text or "")
    t = DIAC_RE.sub("", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ٱ", "ا")
    t = t.replace("ى", "ي").replace("ة", "ه")
    return WS_RE.sub(" ", t).strip()


def infer_volume_key(sec: dict) -> str:
    bp = sec.get("book_part", "main_text")
    if bp == "study_intro":
        return "vol0_study"
    if bp == "general_indices":
        return "vol4_idx"
    pp = sec.get("printed_pages") or []
    first_p = pp[0] if pp else 1
    if first_p <= 246:
        return "vol1"
    if first_p <= 500:
        return "vol2"
    return "vol3"


def main() -> None:
    book = json.loads(SRC_JSON.read_text(encoding="utf-8"))
    sections = book.get("sections") or []
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Clean stale section_*.json if any
    for old in OUT_DIR.glob("section_*.json"):
        old.unlink()

    manifest_sections = []
    search_entries = []
    total_fn = 0

    for idx, sec in enumerate(sections, start=1):
        chunk_name = f"section_{idx:03d}.json"
        bp = sec.get("book_part", "main_text")
        pp = sec.get("printed_pages") or []
        fns = sec.get("footnotes") or {}
        fn_count = len(fns)
        total_fn += fn_count
        vol_key = infer_volume_key(sec)

        prev_id = sections[idx - 2]["id"] if idx > 1 else None
        next_id = sections[idx]["id"] if idx < len(sections) else None

        chunk_payload = {
            "idx": idx,
            "id": sec["id"],
            "book_part": bp,
            "part_label": PART_LABELS.get(bp, bp),
            "volume_key": vol_key,
            "type": sec.get("type", ""),
            "number": sec.get("number"),
            "title": sec["title"],
            "printed_pages": pp,
            "prev_id": prev_id,
            "next_id": next_id,
            "paragraphs": [
                {
                    "printed_page": p.get("printed_page"),
                    "text": p.get("text") or "",
                }
                for p in (sec.get("paragraphs") or [])
            ],
            "footnotes": {
                fid: {
                    "id": fid,
                    "num_in_page": fobj.get("num_in_page"),
                    "printed_page": fobj.get("printed_page"),
                    "text": fobj.get("text") or "",
                }
                for fid, fobj in fns.items()
            },
        }
        (OUT_DIR / chunk_name).write_text(
            json.dumps(chunk_payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

        manifest_sections.append(
            {
                "idx": idx,
                "id": sec["id"],
                "book_part": bp,
                "part_label": PART_LABELS.get(bp, bp),
                "volume_key": vol_key,
                "type": sec.get("type", ""),
                "number": sec.get("number"),
                "title": sec["title"],
                "pages_start": pp[0] if pp else None,
                "pages_end": pp[-1] if pp else None,
                "page_count": len(pp),
                "footnote_count": fn_count,
                "chunk_file": chunk_name,
            }
        )

        # Build compact per-section search record (normalized title + matn + footnotes)
        matn_plain = " ".join(
            normalize_search(p.get("text") or "") for p in (sec.get("paragraphs") or [])
        )
        fn_plain = " ".join(normalize_search(fobj.get("text") or "") for fobj in fns.values())
        search_entries.append(
            {
                "idx": idx,
                "id": sec["id"],
                "bp": bp,
                "t": sec["title"],
                "tn": normalize_search(sec["title"]),
                "ps": pp[0] if pp else None,
                "pe": pp[-1] if pp else None,
                "m": matn_plain,
                "f": fn_plain,
            }
        )

    manifest = {
        "meta": {
            "title": "القواعد والفوائد الأصولية وما يتعلق بها من الأحكام الفرعية",
            "author": "أبو الحسن علاء الدين علي بن محمد بن عباس البعلي الحنبلي المعروف بابن اللحام (ت 803هـ)",
            "edition": "مكتبة الرشد – الرياض، الطبعة الأولى، 1423هـ / 2002م",
            "editors": "د. عايض بن عبد الله الشهراني (ق1–ق37)، وناصر بن عثمان الغامدي (ق38–آخر الكتاب)",
            "total_pages": 1578,
            "study_intro_pages": 166,
            "main_and_index_pages": 1412,
            "total_sections": len(manifest_sections),
            "total_footnotes": total_fn,
        },
        "parts": [
            {
                "key": "study_intro",
                "label": "مقدمة التحقيق والدراسة",
                "count": sum(1 for s in manifest_sections if s["book_part"] == "study_intro"),
                "pages": "١–١٦٦",
            },
            {
                "key": "main_text",
                "label": "متن القواعد والفوائد الأصولية",
                "count": sum(1 for s in manifest_sections if s["book_part"] == "main_text"),
                "pages": "١–١٢٠١",
            },
            {
                "key": "general_indices",
                "label": "الفهارس العامة",
                "count": sum(1 for s in manifest_sections if s["book_part"] == "general_indices"),
                "pages": "١٢٠٣–١٤١٢",
            },
        ],
        "sections": manifest_sections,
    }

    manifest_path = OUT_DIR / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    search_path = OUT_DIR / "search_index.json"
    search_path.write_text(
        json.dumps(search_entries, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    sizes = [p.stat().st_size for p in OUT_DIR.glob("section_*.json")]
    print(f"Built {len(sizes)} section chunks in {OUT_DIR}")
    print(f"  manifest.json:     {manifest_path.stat().st_size / 1024:.1f} KB")
    print(f"  search_index.json: {search_path.stat().st_size / 1024:.1f} KB (lazy-loaded on search)")
    print(f"  section_*.json:    avg {sum(sizes)/len(sizes)/1024:.1f} KB, max {max(sizes)/1024:.1f} KB")
    print(f"  Total footnotes:   {total_fn}")


if __name__ == "__main__":
    main()
