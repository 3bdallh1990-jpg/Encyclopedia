#!/usr/bin/env python3
"""
تجزئة نصوص المعاجم الثلاثة (data/terms_sources.js) إلى فهرس خفيف (manifest.js)
وحزم فرعية حسب الأبواب (data/terms_sources/cat_*.js) للتحميل عند الطلب،
أسوةً بحزم موسوعة د. رفيق العجم (data/terms_ajam/)، مع إبقاء data/terms_sources.js
سليماً لاستخدام سكربتات البناء والتدقيق والـ PDF.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
USUL_TERMS_JS = REPO_ROOT / "data" / "usul-terms-data.js"
TERMS_SOURCES_JS = REPO_ROOT / "data" / "terms_sources.js"
OUT_DIR = REPO_ROOT / "data" / "terms_sources"


def load_usul_terms() -> list[dict]:
    txt = USUL_TERMS_JS.read_text(encoding="utf-8")
    m = re.search(r"(?:window\.|const\s+)USUL_TERMS\s*=\s*", txt)
    if not m:
        raise RuntimeError("USUL_TERMS not found in data/usul-terms-data.js")
    terms, _ = json.JSONDecoder().raw_decode(txt, m.end())
    return terms


def load_terms_sources() -> dict:
    txt = TERMS_SOURCES_JS.read_text(encoding="utf-8")
    return json.loads(txt.split("window.TERMS_SOURCES_DATA = ", 1)[1].rstrip(";\n"))


def main() -> None:
    terms = load_usul_terms()
    src_data = load_terms_sources()
    src_terms = src_data.get("terms") or {}
    meta = src_data.get("meta") or {}

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old_f in OUT_DIR.glob("cat_*.js"):
        old_f.unlink()

    cat_by_id = {str(t["id"]): str(t["category"]) for t in terms}
    chunks_by_cat: dict[str, dict[str, dict]] = {}
    manifest_terms: dict[str, dict] = {}

    for tid_s, row in src_terms.items():
        if not isinstance(row, dict):
            continue
        cat = cat_by_id.get(tid_s)
        if not cat:
            continue
        books_summary = {}
        for bk in ("shamil", "sano", "nashaa"):
            entry = row.get(bk)
            if isinstance(entry, dict) and (entry.get("text") or "").strip():
                bmeta = {
                    "pages": (entry.get("pages") or "").strip(),
                    "heading": (entry.get("heading") or "").strip(),
                }
                fns = entry.get("footnotes")
                if isinstance(fns, list) and len(fns) > 0:
                    bmeta["footnotesCount"] = len(fns)
                books_summary[bk] = bmeta
        if not books_summary:
            continue
        chunk_file = f"cat_{cat}.js"
        manifest_terms[tid_s] = {
            "chunk": chunk_file,
            "books": books_summary,
        }
        chunks_by_cat.setdefault(cat, {})[tid_s] = row

    chunk_sizes = {}
    total_bytes = 0
    for cat, payload in sorted(chunks_by_cat.items()):
        fname = f"cat_{cat}.js"
        fpath = OUT_DIR / fname
        js = (
            f"/* حزمة نصوص المعاجم الثلاثة لباب {cat} — تُحمَّل عند الطلب */\n"
            f"(function(){{window.TERMS_SOURCES_DATA=window.TERMS_SOURCES_DATA||{{meta:{{}},terms:{{}}}};"
            f"window.TERMS_SOURCES_DATA.terms=window.TERMS_SOURCES_DATA.terms||{{}};"
            f"Object.assign(window.TERMS_SOURCES_DATA.terms,{json.dumps(payload, ensure_ascii=False, separators=(',', ':'))});"
            f"}})();\n"
        )
        fpath.write_text(js, encoding="utf-8")
        sz = fpath.stat().st_size
        chunk_sizes[fname] = {"terms": len(payload), "bytes": sz}
        total_bytes += sz

    manifest_obj = {
        "meta": {
            **meta,
            "chunksCount": len(chunk_sizes),
            "totalChunksBytes": total_bytes,
            "chunkSizes": chunk_sizes,
        },
        "terms": manifest_terms,
    }
    manifest_js = (
        "/* فهرس حزم المعاجم الثلاثة الخفيف — يولّد تلقائياً عبر scripts/build_terms_sources_chunks.py */\n"
        f"window.TERMS_SOURCES_MANIFEST={json.dumps(manifest_obj, ensure_ascii=False, separators=(',', ':'))};\n"
    )
    (OUT_DIR / "manifest.js").write_text(manifest_js, encoding="utf-8")
    m_sz = (OUT_DIR / "manifest.js").stat().st_size
    print(
        f"Built data/terms_sources/manifest.js ({m_sz/1024:.1f} KB) + {len(chunk_sizes)} chunks "
        f"({total_bytes/1024:.1f} KB total across {len(manifest_terms)} sourced terms)"
    )


if __name__ == "__main__":
    main()
