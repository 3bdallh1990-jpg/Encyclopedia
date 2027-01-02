#!/usr/bin/env python3
"""
المسار الأول: خط معالجة وبناء «الشرح الموحّد» وفق المنهجية السداسية التفصيلية
(Track 1: Unified Commentary Pipeline — 2-Stage Structured Extraction & Stylistic Synthesis)

المراحل:
  1. المرحلة الأولى (data/unified/stage1_tafrigh/issue_NNN.json):
     تفريغ منظم للمادة العلمية لكل مسألة (الأم + المسائل الفرعية المرتبطة بها) حصراً من:
       - التحبير شرح التحرير للمرداوي (tahbir)
       - إتحاف ذوي البصائر بشرح روضة الناظر للنملة (ithaf)
       - المصادر المعتمدة الموجودة سلفاً في ملفات الموسوعة
     مع حفظ العزو الدقيق (الكتاب، الجزء، الصفحة المطبوعة، صفحة PDF) لكل تفصيل.

  2. المرحلة الثانية (data/unified/stage2_merged/issue_NNN.json):
     دمج وصهر ملفات التفريغ في شرح موحد متماسك ومستقل، موزَّع بالتفصيل على العناصر الستة:
       1) فك العبارة وصورة المسألة والأمثلة (fakk_wa_surah)
       2) أقوال العلماء مع بيان المعتمد (aqwal_al_ulama)
       3) أدلة العلماء ومناقشة الأقوال مع إبراز «وجه الدلالة» (adillah_wa_munaqashah)
       4) سبب الخلاف (sabab_al_khilaf)
       5) ثمرة الخلاف (thamarat_al_khilaf)
       6) القيود والشروط (quyud_wa_shurut)
     دون إرفاق النصوص الخام المقتبسة في نهاية المسألة (فصلاً عن المسار الثاني: خانة الشروح التوسعية)،
     مع الاحتفاظ ببيانات العزو الدقيق في الحقل البرمجي `documentation`.

الاستخدام:
  python3 scripts/unified_sharh_pipeline.py inspect <issue_id>
  python3 scripts/unified_sharh_pipeline.py scaffold <issue_id> [--overwrite]
  python3 scripts/unified_sharh_pipeline.py scaffold-range <start> <end> [--overwrite]
  python3 scripts/unified_sharh_pipeline.py validate <issue_id>
  python3 scripts/unified_sharh_pipeline.py validate-range <start> <end>
  python3 scripts/unified_sharh_pipeline.py compile <issue_id> [--md-out <path>]
  python3 scripts/unified_sharh_pipeline.py compile-all [--strict-all]
  /usr/bin/python3 scripts/unified_sharh_pipeline.py ocr <pdf_path> <start_page> <end_page> --out <json_path>
  /usr/bin/python3 scripts/unified_sharh_pipeline.py ocr-issue <issue_id> [--max-pages 28] [--dpi 150]
"""

import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INDEX_HTML = REPO_ROOT / "index.html"
SUBISSUES_DIR = REPO_ROOT / "data" / "subissues"
SHURUH_DIR = REPO_ROOT / "data" / "shuruh"

UNIFIED_DIR = REPO_ROOT / "data" / "unified"
STAGE1_DIR = UNIFIED_DIR / "stage1_tafrigh"
STAGE2_DIR = UNIFIED_DIR / "stage2_merged"
BUNDLES_DIR = UNIFIED_DIR / "bundles"
CANONICAL_ORDER_PATH = UNIFIED_DIR / "canonical_order.json"

PDF_CACHE = Path(os.environ.get("GDRIVE_BOOKS_CACHE", "/tmp/encyclopedia_gdrive_books"))
OCR_CACHE = Path("/tmp/unified_ocr_cache")

PIPELINE_VERSION = "2.0.0-track1-six-pillars"

WAVES = [
    ("wave1_muqaddimat_lugha", "المقدمات والمباحث اللغوية", 1, 15),
    ("wave2_ahkam", "مقدمات الأحكام والأحكام التكليفية والوضعية", 16, 32),
    ("wave3_adillah", "الأدلة الثلاثة: الكتاب والسنة والإجماع", 33, 54),
    ("wave4_amr_nahy_aam", "الأمر والنهي والعام والخاص والتخصيص", 55, 85),
    ("wave5_dalalat_naskh", "المطلق والمجمل والظاهر والمفهوم والنسخ", 86, 107),
    ("wave6_qiyas", "القياس وقوادح العلة والجدل", 108, 128),
    ("wave7_istidlal_ijtihad", "الاستدلال والاجتهاد والتقليد والتعارض والترجيح", 129, 150),
]

# القيد الصارم لنطاق المصادر المعتمدة حصراً في المسار الأول
ALLOWED_SOURCES = {
    "tahbir": {
        "title": "التحبير شرح التحرير في أصول الفقه",
        "author": "علاء الدين أبو الحسن علي بن سليمان المرداوي الحنبلي (ت 885 هـ)",
        "tier": "primary_extraction",
    },
    "ithaf": {
        "title": "إتحاف ذوي البصائر بشرح روضة الناظر",
        "author": "أ.د. عبد الكريم بن علي النملة (ت 1435 هـ)",
        "tier": "primary_extraction",
    },
    "kawkab": {
        "title": "شرح الكوكب المنير (المختبر المبتكر شرح المختصر)",
        "author": "تقي الدين محمد بن أحمد بن النجار الفتوحي الحنبلي (ت 972 هـ)",
        "tier": "existing_encyclopedia",
    },
    "dhukhr": {
        "title": "الذخر الحرير بشرح مختصر التحرير",
        "author": "شهاب الدين أحمد بن عبد الله البعلي الحنبلي (ت 1189 هـ)",
        "tier": "existing_encyclopedia",
    },
    "uddah": {
        "title": "العدة في أصول الفقه",
        "author": "القاضي أبو يعلى محمد بن الحسين الفراء (ت 458 هـ)",
        "tier": "existing_six_sources",
    },
    "tamhid": {
        "title": "التمهيد في أصول الفقه",
        "author": "أبو الخطاب محفوظ بن أحمد الكلوذاني (ت 510 هـ)",
        "tier": "existing_six_sources",
    },
    "wadih": {
        "title": "الواضح في أصول الفقه",
        "author": "أبو الوفاء علي بن عقيل البغدادي (ت 513 هـ)",
        "tier": "existing_six_sources",
    },
    "musawwadah": {
        "title": "المسودة في أصول الفقه",
        "author": "آل تيمية (المجد، والشهاب، وشيخ الإسلام أحمد بن تيمية)",
        "tier": "existing_six_sources",
    },
    "tufi": {
        "title": "شرح مختصر الروضة",
        "author": "نجم الدين سليمان بن عبد القوي الطوفي (ت 716 هـ)",
        "tier": "existing_six_sources",
    },
    "ibn_muflih": {
        "title": "أصول الفقه لابن مفلح",
        "author": "شمس الدين محمد بن مفلح المقدسي (ت 763 هـ)",
        "tier": "existing_six_sources",
    },
}

SIX_ELEMENTS_ORDER = [
    ("fakk_wa_surah", "1. فك العبارة وصورة المسألة والأمثلة"),
    ("aqwal_al_ulama", "2. أقوال العلماء"),
    ("adillah_wa_munaqashah", "3. أدلة العلماء ومناقشة الأقوال"),
    ("sabab_al_khilaf", "4. سبب الخلاف"),
    ("thamarat_al_khilaf", "5. ثمرة الخلاف"),
    ("quyud_wa_shurut", "6. القيود والشروط"),
]

_PARENTS_CACHE = None
_SUBISSUES_CACHE = None


def load_parent_issues() -> dict[int, dict]:
    global _PARENTS_CACHE
    if _PARENTS_CACHE is not None:
        return _PARENTS_CACHE
    text = INDEX_HTML.read_text(encoding="utf-8")
    marker = "const ISSUES = "
    start = text.find(marker)
    if start < 0:
        raise RuntimeError("Could not find `const ISSUES = ` in index.html")
    issues, _ = json.JSONDecoder().raw_decode(text, start + len(marker))
    _PARENTS_CACHE = {int(item["id"]): item for item in issues}
    return _PARENTS_CACHE


def load_all_existing_subissues() -> dict[int, list[dict]]:
    global _SUBISSUES_CACHE
    if _SUBISSUES_CACHE is not None:
        return _SUBISSUES_CACHE
    out = {}
    for wf in sorted(glob.glob(str(SUBISSUES_DIR / "wave*.js"))):
        txt = Path(wf).read_text(encoding="utf-8")
        marker = "Object.assign(window.SUB_ISSUES_BY_PARENT, "
        pos = txt.find(marker)
        if pos < 0:
            continue
        data, _ = json.JSONDecoder().raw_decode(txt, pos + len(marker))
        for k, v in data.items():
            out[int(k)] = v
    _SUBISSUES_CACHE = out
    return out


def load_existing_subissues(issue_id: int) -> list[dict]:
    all_subs = load_all_existing_subissues()
    if issue_id not in all_subs:
        raise KeyError(f"Issue {issue_id} not found in data/subissues/wave*.js")
    return all_subs[issue_id]


def load_existing_kawkab_dhukhr(sub_ids: list[str]) -> dict[str, dict]:
    manifest_txt = (SHURUH_DIR / "manifest.js").read_text(encoding="utf-8")
    mpos = manifest_txt.find("window.SHURUH_MUKHTASAR_MANIFEST = ")
    manifest, _ = json.JSONDecoder().raw_decode(
        manifest_txt, mpos + len("window.SHURUH_MUKHTASAR_MANIFEST = ")
    )
    parent_id = str(int(sub_ids[0].split(".")[0]))
    chunk_file = manifest["issueToChunk"].get(parent_id)
    if not chunk_file:
        return {}
    ctxt = (SHURUH_DIR / chunk_file).read_text(encoding="utf-8")
    cpos = ctxt.find("Object.assign(window.SHURUH_MUKHTASAR_DATA, ")
    cdata, _ = json.JSONDecoder().raw_decode(
        ctxt, cpos + len("Object.assign(window.SHURUH_MUKHTASAR_DATA, ")
    )
    out = {}
    for sid in sub_ids:
        entry = cdata.get(sid, {})
        out[sid] = {k: entry.get(k) for k in ("kawkab", "dhukhr") if k in entry}
    return out


def normalize_matn(s: str) -> str:
    s = s.replace("«", " ").replace("»", " ").replace("—", " ").replace("–", " ")
    s = re.sub(r"[،؛\.:\-\(\)\[\]\"'؟!…]", " ", s)
    s = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def map_book_name_to_key(book_name: str) -> str | None:
    if "التحبير" in book_name:
        return "tahbir"
    if "إتحاف" in book_name or "اتحاف" in book_name:
        return "ithaf"
    if "الكوكب" in book_name:
        return "kawkab"
    if "الذخر" in book_name:
        return "dhukhr"
    if "العدة" in book_name:
        return "uddah"
    if "التمهيد" in book_name:
        return "tamhid"
    if "الواضح" in book_name:
        return "wadih"
    if "المسودة" in book_name:
        return "musawwadah"
    if "الروضة" in book_name or "الطوفي" in book_name:
        return "tufi"
    if "ابن مفلح" in book_name:
        return "ibn_muflih"
    return None


def parse_vol_page_spans(ref_str: str) -> list[tuple[int, int, int]]:
    """Parse (vol, start_page, end_page) tuples from Arabic citation strings."""
    spans = []
    # Match patterns like 5/2225–2231 or 1/117-118, 125
    for m in re.finditer(r"(\d+)\s*/\s*(\d+)(?:\s*[–\-]\s*(\d+))?", ref_str):
        v, p1 = int(m.group(1)), int(m.group(2))
        p2 = int(m.group(3)) if m.group(3) else p1
        spans.append((v, p1, p2))
    if not spans:
        for m in re.finditer(r"ج\s*(\d+)\s*[،,]?\s*ص\s*(\d+)(?:\s*[–\-]\s*(\d+))?", ref_str):
            v, p1 = int(m.group(1)), int(m.group(2))
            p2 = int(m.group(3)) if m.group(3) else p1
            spans.append((v, p1, p2))
    return spans


def cmd_inspect(issue_id: int) -> None:
    parents = load_parent_issues()
    parent = parents[issue_id]
    subs = load_existing_subissues(issue_id)
    print(f"=== المسألة الأم ({issue_id}) ===")
    print(f"العنوان: {parent['title']}")
    print(f"الباب: {parent.get('bab') or parent.get('categoryLabel')}")
    print(f"المتن ({len(parent['matn'])} حرفاً): {parent['matn']}")
    print(f"عدد المسائل الفرعية: {len(subs)}")
    for s in subs:
        print(f"  - [{s['id']}] {s['title']}")
        print(f"      المتن: {s['matn']}")
        print(f"      المراجع الحالية: {', '.join(s.get('refs', []))}")


def cmd_scaffold(issue_id: int, overwrite: bool = False) -> Path:
    STAGE1_DIR.mkdir(parents=True, exist_ok=True)
    out_path = STAGE1_DIR / f"issue_{issue_id:03d}.json"
    if out_path.exists() and not overwrite:
        print(f"SKIP existing {out_path}")
        return out_path

    parents = load_parent_issues()
    parent = parents[issue_id]
    subs = load_existing_subissues(issue_id)
    kd_map = load_existing_kawkab_dhukhr([s["id"] for s in subs])

    sub_records = []
    for s in subs:
        sid = s["id"]
        filtered_existing_refs = []
        for q in s.get("sourceQuotes", []):
            bkey = map_book_name_to_key(q.get("book", ""))
            if bkey and bkey in ALLOWED_SOURCES:
                filtered_existing_refs.append({
                    "bookKey": bkey,
                    "book": ALLOWED_SOURCES[bkey]["title"],
                    "ref": q.get("ref", ""),
                    "excerpt_for_stage1_only": q.get("quote", ""),
                })
        sub_records.append({
            "id": sid,
            "issueId": issue_id,
            "index": s["index"],
            "shortTitle": s["shortTitle"],
            "title": s["title"],
            "matn": s["matn"],
            "extractions": {
                "tahbir": {
                    "bookKey": "tahbir",
                    "book": ALLOWED_SOURCES["tahbir"]["title"],
                    "citations": [],
                    "elements": {k: [] for k, _ in SIX_ELEMENTS_ORDER},
                },
                "ithaf": {
                    "bookKey": "ithaf",
                    "book": ALLOWED_SOURCES["ithaf"]["title"],
                    "citations": [],
                    "elements": {k: [] for k, _ in SIX_ELEMENTS_ORDER},
                },
                "existing_encyclopedia_sources": {
                    "allowedKeys": [
                        k for k, v in ALLOWED_SOURCES.items() if v["tier"] != "primary_extraction"
                    ],
                    "kawkab_pageCitation": (kd_map.get(sid, {}).get("kawkab") or {}).get("pageCitation", ""),
                    "dhukhr_pageCitation": (kd_map.get(sid, {}).get("dhukhr") or {}).get("pageCitation", ""),
                    "verified_records": filtered_existing_refs,
                    "elements": {k: [] for k, _ in SIX_ELEMENTS_ORDER},
                },
            },
        })

    stage1_doc = {
        "schema": "unified_sharh_stage1_tafrigh",
        "pipelineVersion": PIPELINE_VERSION,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "strictSourceScope": list(ALLOWED_SOURCES.keys()),
        "parentIssue": {
            "id": issue_id,
            "category": parent.get("category"),
            "categoryLabel": parent.get("categoryLabel"),
            "bab": parent.get("bab"),
            "shortTitle": parent["shortTitle"],
            "title": parent["title"],
            "matn": parent["matn"],
        },
        "subIssues": sub_records,
    }
    out_path.write_text(json.dumps(stage1_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Scaffolded Stage 1: {out_path}")
    return out_path


def validate_stage1(issue_id: int) -> list[str]:
    errors = []
    s1_path = STAGE1_DIR / f"issue_{issue_id:03d}.json"
    if not s1_path.exists():
        return [f"Missing Stage 1 file: {s1_path}"]

    doc = json.loads(s1_path.read_text(encoding="utf-8"))
    if doc.get("schema") != "unified_sharh_stage1_tafrigh":
        errors.append(f"Stage 1 ({issue_id}): invalid schema identifier")

    parents = load_parent_issues()
    parent = parents[issue_id]
    subs = doc.get("subIssues", [])
    if not subs:
        errors.append(f"Stage 1 ({issue_id}): empty subIssues")
        return errors

    p_norm = normalize_matn(parent["matn"])
    j_norm = normalize_matn(" ".join(s.get("matn", "") for s in subs))
    if p_norm != j_norm:
        errors.append(f"Stage 1 Issue {issue_id}: matn mismatch against parent matn")

    for sub in subs:
        sid = sub.get("id", "?")
        ext = sub.get("extractions", {})
        for req_src in ("tahbir", "ithaf"):
            src_obj = ext.get(req_src)
            if not isinstance(src_obj, dict):
                errors.append(f"Stage 1 ({sid}): missing '{req_src}' extraction block")
                continue
            if src_obj.get("bookKey") != req_src:
                errors.append(f"Stage 1 ({sid}): invalid bookKey for '{req_src}'")
            # Allow explicit covered=false ONLY for ithaf when genuinely absent from Rawdat al-Nazir
            if req_src == "ithaf" and src_obj.get("covered") is False:
                if not src_obj.get("note") or len(str(src_obj.get("note", "")).strip()) < 15:
                    errors.append(f"Stage 1 ({sid}): ithaf covered=false requires explanatory note")
                continue
            cits = src_obj.get("citations", [])
            if not cits:
                errors.append(f"Stage 1 ({sid}): '{req_src}' missing exact volume/page citations")
            for ci, c in enumerate(cits):
                if not c.get("vol") or not c.get("pages"):
                    errors.append(f"Stage 1 ({sid}): '{req_src}'.citations[{ci}] missing vol or pages")
            elems = src_obj.get("elements", {})
            non_empty = sum(1 for k, _ in SIX_ELEMENTS_ORDER if elems.get(k))
            if non_empty < 1:
                errors.append(f"Stage 1 ({sid}): '{req_src}' has no populated elements")
            for elem_key, _ in SIX_ELEMENTS_ORDER:
                for item_i, item in enumerate(elems.get(elem_key, [])):
                    if not isinstance(item, dict) or not item.get("vol") or not item.get("page") or not item.get("detail"):
                        errors.append(
                            f"Stage 1 ({sid}): {req_src}.elements.{elem_key}[{item_i}] must have vol, page, detail"
                        )

        ex_src = ext.get("existing_encyclopedia_sources", {})
        for elem_key, _ in SIX_ELEMENTS_ORDER:
            for item_i, item in enumerate(ex_src.get("elements", {}).get(elem_key, [])):
                bkey = item.get("bookKey")
                if bkey not in ALLOWED_SOURCES:
                    errors.append(
                        f"Stage 1 ({sid}): unauthorized bookKey '{bkey}' in existing_encyclopedia_sources.{elem_key}[{item_i}]"
                    )
                if not item.get("ref") or not item.get("detail"):
                    errors.append(
                        f"Stage 1 ({sid}): existing_encyclopedia_sources.{elem_key}[{item_i}] missing ref or detail"
                    )

    return errors


def validate_stage2(issue_id: int) -> list[str]:
    errors = []
    s2_path = STAGE2_DIR / f"issue_{issue_id:03d}.json"
    if not s2_path.exists():
        return [f"Missing Stage 2 file: {s2_path}"]

    doc = json.loads(s2_path.read_text(encoding="utf-8"))
    if doc.get("schema") != "unified_sharh_stage2_merged":
        errors.append(f"Stage 2 ({issue_id}): invalid schema identifier")

    parents = load_parent_issues()
    parent = parents[issue_id]
    subs = doc.get("subIssues", [])
    if not subs:
        errors.append(f"Stage 2 ({issue_id}): empty subIssues")
        return errors

    p_norm = normalize_matn(parent["matn"])
    j_norm = normalize_matn(
        " ".join(s.get("elements", {}).get("fakk_wa_surah", {}).get("matn", "") for s in subs)
    )
    if p_norm != j_norm:
        pw = p_norm.split()
        jw = j_norm.split()
        diff_idx = next((idx for idx, (a, b) in enumerate(zip(pw, jw)) if a != b), min(len(pw), len(jw)))
        errors.append(
            f"Stage 2 Issue {issue_id}: matn mismatch at word {diff_idx} "
            f"(parent='{' '.join(pw[max(0,diff_idx-2):diff_idx+4])}' vs joined='{' '.join(jw[max(0,diff_idx-2):diff_idx+4])}')"
        )

    if "sourceQuotes" in doc:
        errors.append(f"Stage 2 ({issue_id}): forbidden top-level 'sourceQuotes' present")

    for sub in subs:
        sid = sub.get("id", "?")
        if "sourceQuotes" in sub:
            errors.append(f"Stage 2 ({sid}): forbidden 'sourceQuotes' present")
        if "shuruh" in sub:
            errors.append(f"Stage 2 ({sid}): forbidden separate 'shuruh' breakdown present")
        if "mergedInto" in sub and sub["mergedInto"] is not None:
            m_target = sub["mergedInto"]
            if not isinstance(m_target, str) or not re.fullmatch(r"\d+\.\d+", m_target.strip()):
                errors.append(f"Stage 2 ({sid}): invalid 'mergedInto' value '{m_target}' (expected 'X.Y')")
            elif m_target.strip() == str(sid):
                errors.append(f"Stage 2 ({sid}): 'mergedInto' cannot reference itself")

        elems = sub.get("elements")
        if not isinstance(elems, dict):
            errors.append(f"Stage 2 ({sid}): missing 'elements' object")
            continue

        expected_keys = [k for k, _ in SIX_ELEMENTS_ORDER]
        if list(elems.keys()) != expected_keys:
            errors.append(
                f"Stage 2 ({sid}): elements keys must match {expected_keys}, got {list(elems.keys())}"
            )

        # 1. فك العبارة وصورة المسألة والأمثلة
        e1 = elems.get("fakk_wa_surah", {})
        for req in ("matn", "fakk_al_ibarah", "tahrir_mahall_al_niza"):
            min_len = 5 if req == "matn" else 25
            if not isinstance(e1.get(req), str) or len(e1[req].strip()) < min_len:
                errors.append(f"Stage 2 ({sid}): fakk_wa_surah.{req} missing or too short")
        amthilah = e1.get("amthilah", [])
        if not isinstance(amthilah, list) or len(amthilah) < 1:
            errors.append(f"Stage 2 ({sid}): fakk_wa_surah.amthilah must contain >= 1 example")
        else:
            for ai, ex in enumerate(amthilah):
                if not ex.get("title") or not ex.get("detail"):
                    errors.append(f"Stage 2 ({sid}): amthilah[{ai}] missing title/detail")

        # 2. أقوال العلماء
        e2 = elems.get("aqwal_al_ulama", {})
        if not isinstance(e2.get("muatamad"), str) or len(e2["muatamad"].strip()) < 25:
            errors.append(f"Stage 2 ({sid}): aqwal_al_ulama.muatamad missing or too short")
        aqwal = e2.get("aqwal", [])
        if not isinstance(aqwal, list) or len(aqwal) < 1:
            errors.append(f"Stage 2 ({sid}): aqwal_al_ulama.aqwal must have >= 1 scholarly position")
        else:
            if not any(bool(a.get("is_muatamad")) for a in aqwal):
                errors.append(f"Stage 2 ({sid}): aqwal_al_ulama.aqwal must mark at least one opinion with is_muatamad=true")
            for qi, q in enumerate(aqwal):
                for rf in ("label", "title", "holders", "position"):
                    if not q.get(rf):
                        errors.append(f"Stage 2 ({sid}): aqwal[{qi}] missing '{rf}'")

        # 3. أدلة العلماء ومناقشة الأقوال (مع اشتراط وجه الدلالة لكل دليل!)
        e3 = elems.get("adillah_wa_munaqashah", [])
        if not isinstance(e3, list) or len(e3) < 1:
            errors.append(f"Stage 2 ({sid}): adillah_wa_munaqashah must cover >= 1 position")
        else:
            for gi, grp in enumerate(e3):
                if not grp.get("opinion_label") or not isinstance(grp.get("proofs"), list) or len(grp["proofs"]) < 1:
                    errors.append(f"Stage 2 ({sid}): adillah_wa_munaqashah[{gi}] missing opinion_label or proofs")
                    continue
                for pi, pr in enumerate(grp["proofs"]):
                    for rf in ("proof_title", "proof_statement", "wajh_al_dalalah", "objections_and_replies"):
                        if not isinstance(pr.get(rf), str) or len(pr[rf].strip()) < 15:
                            errors.append(
                                f"Stage 2 ({sid}): adillah[{gi}].proofs[{pi}] missing or too short '{rf}'"
                            )

        # 4. سبب الخلاف
        e4 = elems.get("sabab_al_khilaf", {})
        if not isinstance(e4, dict) or not isinstance(e4.get("found_in_sources"), bool):
            errors.append(f"Stage 2 ({sid}): sabab_al_khilaf missing boolean found_in_sources")
        if not isinstance(e4.get("summary"), str) or len(e4["summary"].strip()) < 20:
            errors.append(f"Stage 2 ({sid}): sabab_al_khilaf.summary missing or too short")
        if e4.get("found_in_sources") and (not isinstance(e4.get("reasons"), list) or len(e4["reasons"]) < 1):
            errors.append(f"Stage 2 ({sid}): sabab_al_khilaf.found_in_sources=true requires >= 1 reason item")

        # 5. ثمرة الخلاف
        e5 = elems.get("thamarat_al_khilaf", {})
        if not isinstance(e5, dict) or not isinstance(e5.get("summary"), str) or len(e5["summary"].strip()) < 20:
            errors.append(f"Stage 2 ({sid}): thamarat_al_khilaf.summary missing or too short")
        fruits = e5.get("fruits", [])
        if not isinstance(fruits, list) or len(fruits) < 1:
            errors.append(f"Stage 2 ({sid}): thamarat_al_khilaf.fruits must have >= 1 item")
        else:
            for fi, fr in enumerate(fruits):
                for rf in ("domain", "title", "detail"):
                    if not fr.get(rf):
                        errors.append(f"Stage 2 ({sid}): thamarat_al_khilaf.fruits[{fi}] missing '{rf}'")

        # 6. القيود والشروط
        e6 = elems.get("quyud_wa_shurut", [])
        if not isinstance(e6, list) or len(e6) < 1:
            errors.append(f"Stage 2 ({sid}): quyud_wa_shurut must have >= 1 item")
        else:
            for ki, k in enumerate(e6):
                for rf in ("type", "title", "detail"):
                    if not k.get(rf):
                        errors.append(f"Stage 2 ({sid}): quyud_wa_shurut[{ki}] missing '{rf}'")

        # التوثيق البرمجي
        docu = sub.get("documentation", {})
        if docu.get("rawQuotesExcluded") is not True:
            errors.append(f"Stage 2 ({sid}): documentation.rawQuotesExcluded must be true")
        cits = docu.get("citations", [])
        if not isinstance(cits, list) or len(cits) < 2:
            errors.append(f"Stage 2 ({sid}): documentation.citations must have >= 2 citations")
        else:
            seen_keys = set()
            for ci, c in enumerate(cits):
                bk = c.get("bookKey")
                seen_keys.add(bk)
                if bk not in ALLOWED_SOURCES:
                    errors.append(f"Stage 2 ({sid}): unauthorized source bookKey '{bk}' in documentation.citations[{ci}]")
                if not c.get("book") or not c.get("pages"):
                    errors.append(f"Stage 2 ({sid}): documentation.citations[{ci}] missing book or pages")
            if "tahbir" not in seen_keys:
                errors.append(f"Stage 2 ({sid}): documentation.citations must include 'tahbir'")

        # فحص الصهر الأسلوبي
        merged_blob = json.dumps(elems, ensure_ascii=False)
        for bad_pat in (r"قال المرداوي في التحبير", r"وقال النملة في إتحاف", r"نصوص العبارات الحرفية"):
            if re.search(bad_pat, merged_blob):
                errors.append(f"Stage 2 ({sid}): stylistic melt violation — matched '{bad_pat}'")

    return errors


_ADILLAH_DIAC_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_ADILLAH_ORD_WORDS = {
    "الأول": 1, "الأولى": 1, "الثاني": 2, "الثانية": 2,
    "الثالث": 3, "الثالثة": 3, "الرابع": 4, "الرابعة": 4,
    "الخامس": 5, "الخامسة": 5, "السادس": 6, "السادسة": 6,
    "السابع": 7, "السابعة": 7, "الثامن": 8, "الثامنة": 8,
    "التاسع": 9, "التاسعة": 9, "العاشر": 10, "العاشرة": 10,
}
_ADILLAH_BRANCH_TAG_RE = re.compile(
    r"^\s*\[(?:في\s+)?الفرع\s+(الأول|الأولى|الثاني|الثانية|الثالث|الثالثة|الرابع|الرابعة|الخامس|الخامسة|السادس|السادسة|السابع|السابعة|الثامن|الثامنة)(?:\s*[:：]\s*([^\]]+))?\]\s*"
)
_ADILLAH_AGREED_TAG_RE = re.compile(
    r"^\s*\[(?:في\s+)?(?:المتفق\s+عليه|أصل\s+المسألة|القدر\s+المتفق\s+عليه)(?:\s*[:：]\s*([^\]]+))?\]\s*"
)
_PROOF_ORDINAL_PREFIX_RE = re.compile(
    r"^\s*(?:"
    r"(?:ال(?:دّ?ليل|وجه|حُ?جّ?ة|بُ?رهان|مسلك))\s+"
    r"(?:الأوّ?ل|الأولى|الثاني|الثانية|الثالث|الثالثة|الرابع|الرابعة|الخامس|الخامسة|السادس|السادسة|السابع|السابعة|الثامن|الثامنة|التاسع|التاسعة|العاشر|العاشرة)"
    r"\s*(?:[:：\-–]\s*)?"
    r"|(?:أوّ?لًا|أوّ?لاً|أوّ?لا|ثانيًا|ثانياً|ثانيا|ثالثًا|ثالثاً|ثالثا|رابعًا|رابعاً|رابعا|خامسًا|خامساً|خامسا)\s*[:：\-–]\s*"
    r"|\(?[0-9٠-٩]{1,2}\)?\s*[-–\.\)]\s*"
    r")"
)


def _strip_diac(text: str) -> str:
    return _ADILLAH_DIAC_RE.sub("", str(text or ""))


def _extract_opinion_ordinal(label: str) -> int | None:
    s = _strip_diac(label)
    m = re.search(
        r"(?:القول|الرأي|المذهب|الاتجاه|المسلك|العبارة)\s+(الأول|الأولى|الثاني|الثانية|الثالث|الثالثة|الرابع|الرابعة|الخامس|الخامسة|السادس|السادسة|السابع|السابعة|الثامن|الثامنة|التاسع|التاسعة|العاشر|العاشرة)\b",
        s,
    )
    if m:
        return _ADILLAH_ORD_WORDS.get(m.group(1))
    m2 = re.search(r"القول\s*\(?([1-9١-٩])\)?", s)
    if m2:
        return int(m2.group(1).translate(str.maketrans("١٢٣٤٥٦٧٨٩", "123456789")))
    return None


def _extract_proof_title_ordinal(title: str) -> tuple[str | None, int | None]:
    s = _strip_diac(title).strip()
    m = re.match(
        r"^(?:الدليل|الوجه|الحجة|البرهان|المسلك)\s+(الأول|الأولى|الثاني|الثانية|الثالث|الثالثة|الرابع|الرابعة|الخامس|الخامسة|السادس|السادسة|السابع|السابعة|الثامن|الثامنة|التاسع|التاسعة|العاشر|العاشرة)\b",
        s,
    )
    if m:
        return m.group(0), _ADILLAH_ORD_WORDS.get(m.group(1))
    m2 = re.match(r"^(أولا|ثانيا|ثالثا|رابعا|خامسا)\s*[:：\-]", s)
    if m2:
        amap = {"أولا": 1, "ثانيا": 2, "ثالثا": 3, "رابعا": 4, "خامسا": 5}
        return m2.group(0), amap.get(m2.group(1))
    m3 = re.match(r"^\(?([1-9١-٩])\)?\s*[-–\.\)]\s*", s)
    if m3:
        return m3.group(0).strip(), int(m3.group(1).translate(str.maketrans("١٢٣٤٥٦٧٨٩", "123456789")))
    return None, None


def validate_adillah_quality(doc: dict) -> list[str]:
    """Audit active sub-issues for evidence ordering, opinion attribution, and proof-title numbering defects."""
    issues: list[str] = []
    for sub in doc.get("subIssues", []):
        if sub.get("mergedInto"):
            continue
        sid = str(sub.get("id", "?"))
        el = sub.get("elements") or {}
        aq_list = (el.get("aqwal_al_ulama") or {}).get("aqwal") or []
        ad_list = el.get("adillah_wa_munaqashah") or []

        # Group by branch when >= 2 branches exist in aqwal
        branches: dict[int, dict] = {}
        for a in aq_list:
            m_b = _ADILLAH_BRANCH_TAG_RE.match(str(a.get("label") or "").strip())
            if m_b:
                b_ord = _ADILLAH_ORD_WORDS.get(m_b.group(1))
                if b_ord is not None:
                    branches.setdefault(b_ord, {"aqwal": [], "adillah": []})["aqwal"].append(a)

        if len(branches) >= 2:
            for g in ad_list:
                raw_ol = str(g.get("opinion_label") or "").strip()
                if _ADILLAH_AGREED_TAG_RE.match(raw_ol):
                    continue
                m_b = _ADILLAH_BRANCH_TAG_RE.match(raw_ol)
                b_ord = _ADILLAH_ORD_WORDS.get(m_b.group(1)) if m_b else None
                if b_ord in branches:
                    clean_ol = raw_ol[m_b.end():].strip() if m_b else raw_ol
                    branches[b_ord]["adillah"].append((clean_ol, g))
            units = [(f" [فرع {b}]", branches[b]["aqwal"], branches[b]["adillah"]) for b in sorted(branches)]
        else:
            units = [("", aq_list, [(str(g.get("opinion_label") or "").strip(), g) for g in ad_list])]

        # Unit-level opinion attribution & ordering checks
        for btag, u_aq, u_ad in units:
            ords_present: list[tuple[int, int, str]] = []
            for gi, (clean_ol, _) in enumerate(u_ad, 1):
                o = _extract_opinion_ordinal(clean_ol)
                if o is None:
                    issues.append(
                        f"Adillah ({sid}{btag}): group #{gi} missing explicit opinion ordinal in opinion_label ('{clean_ol[:60]}')"
                    )
                else:
                    ords_present.append((gi, o, clean_ol))
            pos_mismatch = [(pos, o) for pos, o, _ in ords_present if pos != o]
            non_mono = any(
                ords_present[i][1] >= ords_present[i + 1][1]
                for i in range(len(ords_present) - 1)
            )
            if pos_mismatch or non_mono:
                issues.append(
                    f"Adillah ({sid}{btag}): opinion ordinal order mismatch in adillah_wa_munaqashah "
                    f"(pairs={[(pos, o) for pos, o, _ in ords_present]}, aqwal_count={len(u_aq)})"
                )

        # Proof-level single-ordinal and broken-sequence checks
        for gi, grp in enumerate(ad_list):
            proofs = grp.get("proofs") or []
            if len(proofs) == 1:
                pttl = str(proofs[0].get("proof_title") or "").strip()
                pref, p_ord = _extract_proof_title_ordinal(pttl)
                if p_ord is not None:
                    issues.append(
                        f"Adillah ({sid}): adillah[{gi}] single-proof group uses ordinal prefix '{pref}' in proof_title ('{pttl[:65]}')"
                    )
            elif len(proofs) > 1:
                p_ords = [_extract_proof_title_ordinal(str(pr.get("proof_title") or ""))[1] for pr in proofs]
                if any(o is not None for o in p_ords):
                    expected = list(range(1, len(proofs) + 1))
                    if p_ords != expected:
                        issues.append(
                            f"Adillah ({sid}): adillah[{gi}] broken proof ordinal sequence {p_ords} (expected {expected})"
                        )
    return issues


def validate_stage2_adillah(issue_id: int) -> list[str]:
    s2_path = STAGE2_DIR / f"issue_{issue_id:03d}.json"
    if not s2_path.exists():
        return []
    doc = json.loads(s2_path.read_text(encoding="utf-8"))
    return validate_adillah_quality(doc)


def render_markdown_report(stage2_doc: dict) -> str:
    p = stage2_doc["parentIssue"]
    lines = [
        f"# {p['title']}",
        "",
        f"> **الباب:** {p.get('bab') or p.get('categoryLabel')} | **المسار:** المسار الأول (خدمة الشرح الموحد — المنهجية السداسية التفصيلية)",
        "",
        "## المتن الكامل للمسألة الأم (مختصر التحرير)",
        f"> {p['matn']}",
        "",
        "---",
        "",
    ]
    for sub in stage2_doc["subIssues"]:
        el = sub["elements"]
        e1 = el["fakk_wa_surah"]
        e2 = el["aqwal_al_ulama"]
        e3 = el["adillah_wa_munaqashah"]
        e4 = el["sabab_al_khilaf"]
        e5 = el["thamarat_al_khilaf"]
        e6 = el["quyud_wa_shurut"]

        lines.append(f"## {sub['title']} (`{sub['id']}`)")
        lines.append("")
        lines.append(f"> **قطعة المتن:** {e1['matn']}")
        lines.append("")
        lines.append("### أولاً: فك العبارة وصورة المسألة والأمثلة")
        lines.append(f"- **فك العبارة:** {e1['fakk_al_ibarah']}")
        lines.append(f"- **تصوير المسألة وتحرير محل النزاع:** {e1['tahrir_mahall_al_niza']}")
        lines.append("- **الأمثلة التوضيحية:**")
        for ex in e1["amthilah"]:
            lines.append(f"  - **{ex['title']}:** {ex['detail']}")
        lines.append("")
        lines.append("### ثانياً: أقوال العلماء")
        lines.append(f"- **القول المعتمد:** {e2['muatamad']}")
        for aq in e2["aqwal"]:
            badge = " *(المعتمد)*" if aq.get("is_muatamad") else ""
            lines.append(f"- **{aq['label']} — {aq['title']}{badge}:**")
            lines.append(f"  - **أصحابه:** {aq['holders']}")
            lines.append(f"  - **تقرير القول:** {aq['position']}")
        lines.append("")
        lines.append("### ثالثاً: أدلة العلماء ومناقشة الأقوال")
        for grp in e3:
            lines.append(f"#### {grp['opinion_label']}")
            proofs_list = grp.get("proofs", [])
            for idx, pr in enumerate(proofs_list, 1):
                raw_pt = str(pr.get("proof_title", "")).strip()
                if len(proofs_list) <= 1:
                    p_head = _PROOF_ORDINAL_PREFIX_RE.sub("", raw_pt, count=1).strip() or raw_pt
                    lines.append(f"- **{p_head}:** {pr['proof_statement']}")
                elif _PROOF_ORDINAL_PREFIX_RE.match(raw_pt):
                    lines.append(f"- **{raw_pt}:** {pr['proof_statement']}")
                else:
                    lines.append(f"{idx}. **{raw_pt}:** {pr['proof_statement']}")
                lines.append(f"   - **وجه الدلالة:** {pr['wajh_al_dalalah']}")
                lines.append(f"   - **المناقشة والاعتراضات والردود:** {pr['objections_and_replies']}")
            lines.append("")
        lines.append("### رابعاً: سبب الخلاف")
        lines.append(e4["summary"])
        for r in e4.get("reasons", []):
            lines.append(f"- **[{r['category']}] {r['title']}:** {r['detail']}")
        lines.append("")
        lines.append("### خامساً: ثمرة الخلاف")
        lines.append(e5["summary"])
        for fr in e5.get("fruits", []):
            lines.append(f"- **({fr['domain']}) {fr['title']}:** {fr['detail']}")
        lines.append("")
        lines.append("### سادساً: القيود والشروط")
        for q in e6:
            lines.append(f"- **[{q['type']}] {q['title']}:** {q['detail']}")
        lines.append("")
        lines.append("### التوثيق البرمجي والعزو المرجعي (دون نصوص خام)")
        for c in sub["documentation"]["citations"]:
            vol_str = f"ج{c['vol']}، " if c.get("vol") else ""
            lines.append(f"- **{c['book']}** ({vol_str}ص {c['pages']})")
        lines.append("")
        lines.append("---")
        lines.append("")
    return "\n".join(lines)


def js_safe_json(obj, indent=None) -> str:
    if indent is None:
        raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    else:
        raw = json.dumps(obj, ensure_ascii=False, indent=indent)
    return raw.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def cmd_compile(issue_id: int, md_out: str | None = None, strict_adillah: bool = False) -> None:
    s1_errs = validate_stage1(issue_id)
    s2_errs = validate_stage2(issue_id)
    ad_warns = validate_stage2_adillah(issue_id)
    if strict_adillah:
        s2_errs = s2_errs + ad_warns
        ad_warns = []
    if s1_errs or s2_errs:
        for e in s1_errs + s2_errs:
            print("ERROR:", e)
        sys.exit(1)
    if ad_warns:
        print(f"ADILLAH WARNINGS ({len(ad_warns)}) for Issue {issue_id:03d}:")
        for w in ad_warns[:20]:
            print("  WARN:", w)

    s2_path = STAGE2_DIR / f"issue_{issue_id:03d}.json"
    doc = json.loads(s2_path.read_text(encoding="utf-8"))

    BUNDLES_DIR.mkdir(parents=True, exist_ok=True)
    js_path = BUNDLES_DIR / f"issue_{issue_id:03d}_unified.js"
    payload = {str(issue_id): doc}
    js_content = (
        f"// Auto-generated Track 1 Unified Commentary (Six-Pillar Methodology) — Issue {issue_id}\n"
        f"window.UNIFIED_SHARH_V2 = window.UNIFIED_SHARH_V2 || {{}};\n"
        f"Object.assign(window.UNIFIED_SHARH_V2, "
        + js_safe_json(payload)
        + ");\n"
    )
    js_path.write_text(js_content, encoding="utf-8")

    chk = subprocess.run(["node", "--check", str(js_path)], capture_output=True, text=True)
    if chk.returncode != 0:
        print("JS SYNTAX ERROR:", chk.stderr)
        sys.exit(1)

    print(f"OK Compiled & verified JS bundle: {js_path} ({js_path.stat().st_size:,} bytes)")
    if md_out:
        md_path = Path(md_out)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(render_markdown_report(doc), encoding="utf-8")
        print(f"OK Generated Markdown review preview: {md_path}")


def load_and_validate_canonical_order(valid_parent_ids: set[int]) -> tuple[dict | None, list[str]]:
    errors = []
    if not CANONICAL_ORDER_PATH.exists():
        return None, [f"Missing canonical order config: {CANONICAL_ORDER_PATH}"]
    try:
        cfg = json.loads(CANONICAL_ORDER_PATH.read_text(encoding="utf-8"))
    except Exception as exc:
        return None, [f"Failed to parse {CANONICAL_ORDER_PATH}: {exc}"]

    parent_order = cfg.get("parentOrder")
    if not isinstance(parent_order, list) or not parent_order:
        errors.append("canonical_order.json: 'parentOrder' must be a non-empty list")
        return cfg, errors

    int_order = [int(x) for x in parent_order]
    if len(int_order) != len(set(int_order)):
        errors.append("canonical_order.json: duplicate parent IDs in 'parentOrder'")
    missing = sorted(valid_parent_ids - set(int_order))
    extra = sorted(set(int_order) - valid_parent_ids)
    if missing:
        errors.append(f"canonical_order.json: missing parent IDs in 'parentOrder': {missing[:10]}")
    if extra:
        errors.append(f"canonical_order.json: unknown parent IDs in 'parentOrder': {extra[:10]}")

    sections = cfg.get("sections", [])
    sec_ids_flat = []
    for sec in sections:
        sec_ids_flat.extend(int(x) for x in sec.get("parentIds", []))
    if sec_ids_flat != int_order:
        errors.append("canonical_order.json: flattened sections[].parentIds does not match parentOrder")

    return cfg, errors


def cmd_compile_all(strict_all: bool = False, strict_adillah: bool = False) -> None:
    BUNDLES_DIR.mkdir(parents=True, exist_ok=True)
    all_errors = []
    all_adillah_warnings = []
    manifest_waves = []
    total_issues_done = 0
    total_subs_done = 0
    active_issues_count = 0
    active_subs_count = 0
    all_sub_ids: set[str] = set()
    alias_map: dict[str, str] = {}
    fully_merged_parents: list[int] = []

    for wave_id, wave_label, s_id, e_id in WAVES:
        wave_map = {}
        wave_sub_count = 0
        wave_active_sub_count = 0
        wave_active_parent_count = 0
        for iid in range(s_id, e_id + 1):
            s2_path = STAGE2_DIR / f"issue_{iid:03d}.json"
            if not s2_path.exists():
                if strict_all:
                    all_errors.append(f"Missing Stage 2 JSON for Issue {iid:03d}")
                continue
            errs = validate_stage1(iid) + validate_stage2(iid)
            ad_warns = validate_stage2_adillah(iid)
            if strict_adillah:
                errs.extend(ad_warns)
            else:
                all_adillah_warnings.extend(ad_warns)
            if errs:
                all_errors.extend(errs)
                continue
            doc = json.loads(s2_path.read_text(encoding="utf-8"))
            wave_map[str(iid)] = doc
            subs = doc["subIssues"]
            wave_sub_count += len(subs)
            total_issues_done += 1
            total_subs_done += len(subs)

            parent_active_subs = 0
            for sub in subs:
                sid = str(sub["id"])
                all_sub_ids.add(sid)
                merged_into = sub.get("mergedInto")
                if merged_into:
                    alias_map[sid] = str(merged_into).strip()
                else:
                    parent_active_subs += 1
            if parent_active_subs > 0:
                wave_active_parent_count += 1
                active_issues_count += 1
            elif len(subs) > 0:
                fully_merged_parents.append(iid)
            wave_active_sub_count += parent_active_subs
            active_subs_count += parent_active_subs

        out_js = BUNDLES_DIR / f"{wave_id}.js"
        js_content = (
            f"// Auto-generated Track 1 Unified Commentary Wave: {wave_label} ({s_id}-{e_id})\n"
            f"window.UNIFIED_SHARH_V2 = window.UNIFIED_SHARH_V2 || {{}};\n"
            f"Object.assign(window.UNIFIED_SHARH_V2, "
            + js_safe_json(wave_map)
            + ");\n"
        )
        out_js.write_text(js_content, encoding="utf-8")
        chk = subprocess.run(["node", "--check", str(out_js)], capture_output=True, text=True)
        if chk.returncode != 0:
            all_errors.append(f"JS syntax error in {out_js}: {chk.stderr}")

        manifest_waves.append({
            "id": wave_id,
            "file": f"{wave_id}.js",
            "label": wave_label,
            "startIssue": s_id,
            "endIssue": e_id,
            "completedIssues": len(wave_map),
            "totalIssues": e_id - s_id + 1,
            "activeIssues": wave_active_parent_count,
            "completedSubIssues": wave_sub_count,
            "activeSubIssues": wave_active_sub_count,
            "sizeBytes": out_js.stat().st_size,
        })

    # Validate mergedInto targets (existence + no chains/cycles)
    for src_id, dst_id in alias_map.items():
        if dst_id not in all_sub_ids:
            all_errors.append(f"mergedInto target '{dst_id}' (from '{src_id}') does not exist")
        elif dst_id in alias_map:
            all_errors.append(f"mergedInto chain/cycle detected: '{src_id}' -> '{dst_id}' -> '{alias_map[dst_id]}'")

    parents_all = load_parent_issues()
    canonical_cfg, canonical_errs = load_and_validate_canonical_order(set(parents_all.keys()))
    all_errors.extend(canonical_errs)

    manifest_obj = {
        "pipelineVersion": PIPELINE_VERSION,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "completedParentIssues": total_issues_done,
        "totalParentIssues": len(parents_all),
        "activeParentIssues": active_issues_count,
        "completedSubIssues": total_subs_done,
        "totalSubIssues": total_subs_done,
        "activeSubIssues": active_subs_count,
        "mergedSubIssuesCount": len(alias_map),
        "fullyMergedParents": sorted(fully_merged_parents),
        "waves": manifest_waves,
    }
    manifest_js = BUNDLES_DIR / "manifest.js"
    manifest_parts = [
        "window.UNIFIED_SHARH_V2_MANIFEST = " + js_safe_json(manifest_obj, indent=2) + ";",
        "window.SHARH_ALIAS_MAP = " + js_safe_json(alias_map, indent=2) + ";",
    ]
    if canonical_cfg is not None:
        manifest_parts.append(
            "window.SHARH_CANONICAL_ORDER = " + js_safe_json(canonical_cfg, indent=2) + ";"
        )
    manifest_js.write_text("\n".join(manifest_parts) + "\n", encoding="utf-8")
    chk = subprocess.run(["node", "--check", str(manifest_js)], capture_output=True, text=True)
    if chk.returncode != 0:
        all_errors.append(f"JS syntax error in {manifest_js}: {chk.stderr}")

    print(
        f"Compiled Track 1 Unified Commentary: {total_issues_done}/{len(parents_all)} parent issues "
        f"(active={active_issues_count}), {total_subs_done} sub-issues "
        f"(active={active_subs_count}, merged={len(alias_map)})"
    )
    for w in manifest_waves:
        print(f"  - {w['id']}: {w['completedIssues']}/{w['totalIssues']} issues ({w['completedSubIssues']} subs, active={w['activeSubIssues']}, {w['sizeBytes']:,} B)")

    if all_adillah_warnings:
        print(f"\nADILLAH QUALITY WARNINGS ({len(all_adillah_warnings)}) [pass --strict-adillah to enforce]:")
        for w in all_adillah_warnings[:15]:
            print("  WARN:", w)
        if len(all_adillah_warnings) > 15:
            print(f"  ... and {len(all_adillah_warnings) - 15} more warnings.")

    if all_errors:
        print(f"\nERRORS ({len(all_errors)}):")
        for e in all_errors[:40]:
            print("  ERROR:", e)
        sys.exit(1)
    else:
        print("\nALL COMPILED WAVE BUNDLES VALIDATED 100%!")


def ocr_pdf_pages(pdf_path: str, page_list: list[int], dpi: int = 155) -> dict[str, str]:
    import fitz

    doc = fitz.open(pdf_path)
    max_p = len(doc)
    valid_pages = sorted({p for p in page_list if 1 <= p <= max_p})
    if not valid_pages:
        doc.close()
        return {}
    tmpdir = tempfile.mkdtemp()
    pngs = []
    for p in valid_pages:
        fp = os.path.join(tmpdir, f"p{p:04d}.png")
        doc[p - 1].get_pixmap(dpi=dpi).save(fp)
        pngs.append((p, fp))
    doc.close()

    def _worker(item):
        p, fp = item
        env = os.environ.copy()
        env["OMP_THREAD_LIMIT"] = "1"
        res = subprocess.run(
            ["tesseract", fp, "stdout", "-l", "ara", "--psm", "6"],
            capture_output=True,
            text=True,
            env=env,
        )
        os.unlink(fp)
        return p, res.stdout.strip()

    pages = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        for p, txt in ex.map(_worker, pngs):
            pages[str(p)] = txt
    os.rmdir(tmpdir)
    return pages


def cmd_ocr(pdf_path: str, start_p: int, end_p: int, out_json: str, dpi: int = 160) -> None:
    pages = ocr_pdf_pages(pdf_path, list(range(start_p, end_p + 1)), dpi=dpi)
    Path(out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(out_json).write_text(json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK Extracted OCR for {len(pages)} pages -> {out_json}")


def cmd_ocr_issue(issue_id: int, max_pages_per_book: int = 10, dpi: int = 125, force: bool = False) -> None:
    """Auto-extract OCR pages from Tahbir and Ithaf for an issue based on its existing refs."""
    OCR_CACHE.mkdir(parents=True, exist_ok=True)
    out_path = OCR_CACHE / f"issue_{issue_id:03d}_ocr.json"
    if out_path.exists() and not force:
        print(f"CACHED Issue {issue_id:03d} OCR -> {out_path}")
        return

    subs = load_existing_subissues(issue_id)
    tahbir_pages = set()
    ithaf_pages_by_vol: dict[int, set[int]] = {}

    for s in subs:
        for r in s.get("refs", []):
            if "التحبير" in r:
                for v, p1, p2 in parse_vol_page_spans(r):
                    span = list(range(p1, min(p2, p1 + 14) + 1))
                    tahbir_pages.update(span)
            elif "إتحاف" in r or "اتحاف" in r:
                for v, p1, p2 in parse_vol_page_spans(r):
                    if 1 <= v <= 8:
                        ithaf_pages_by_vol.setdefault(v, set()).update(
                            range(p1, min(p2, p1 + 14) + 1)
                        )

    # Sample evenly if too many pages
    def cap_pages(pset: set[int], cap: int) -> list[int]:
        arr = sorted(pset)
        if len(arr) <= cap:
            return arr
        step = len(arr) / cap
        return sorted({arr[int(i * step)] for i in range(cap)} | {arr[0], arr[-1]})

    t_list = cap_pages(tahbir_pages, max_pages_per_book)
    tahbir_ocr = ocr_pdf_pages(str(PDF_CACHE / "tahbir_full.pdf"), t_list, dpi=dpi) if t_list else {}

    ithaf_ocr = {}
    for v, pset in sorted(ithaf_pages_by_vol.items()):
        v_list = cap_pages(pset, max_pages_per_book)
        v_pdf = PDF_CACHE / f"ithaf_v{v}.pdf"
        if v_pdf.exists() and v_list:
            ithaf_ocr[str(v)] = ocr_pdf_pages(str(v_pdf), v_list, dpi=dpi)

    res = {
        "issueId": issue_id,
        "tahbir_pages": tahbir_ocr,
        "ithaf_pages_by_vol": ithaf_ocr,
    }
    out_path.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"OK Issue {issue_id:03d} OCR cached -> {out_path} "
        f"(tahbir={len(tahbir_ocr)} pp, ithaf={sum(len(v) for v in ithaf_ocr.values())} pp)"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Track 1 Unified Commentary Pipeline (Six-Pillar Methodology)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect")
    p_ins.add_argument("issue_id", type=int)

    p_scf = sub.add_parser("scaffold")
    p_scf.add_argument("issue_id", type=int)
    p_scf.add_argument("--overwrite", action="store_true")

    p_scfr = sub.add_parser("scaffold-range")
    p_scfr.add_argument("start_id", type=int)
    p_scfr.add_argument("end_id", type=int)
    p_scfr.add_argument("--overwrite", action="store_true")

    p_val = sub.add_parser("validate")
    p_val.add_argument("issue_id", type=int)
    p_val.add_argument("--strict-adillah", action="store_true")

    p_valr = sub.add_parser("validate-range")
    p_valr.add_argument("start_id", type=int)
    p_valr.add_argument("end_id", type=int)
    p_valr.add_argument("--strict-adillah", action="store_true")

    p_cmp = sub.add_parser("compile")
    p_cmp.add_argument("issue_id", type=int)
    p_cmp.add_argument("--md-out", default=None)
    p_cmp.add_argument("--strict-adillah", action="store_true")

    p_cmpa = sub.add_parser("compile-all")
    p_cmpa.add_argument("--strict-all", action="store_true")
    p_cmpa.add_argument("--strict-adillah", action="store_true")

    p_ocr = sub.add_parser("ocr")
    p_ocr.add_argument("pdf_path")
    p_ocr.add_argument("start_page", type=int)
    p_ocr.add_argument("end_page", type=int)
    p_ocr.add_argument("--out", required=True)
    p_ocr.add_argument("--dpi", type=int, default=160)

    p_ocri = sub.add_parser("ocr-issue")
    p_ocri.add_argument("issue_id", type=int)
    p_ocri.add_argument("--max-pages", type=int, default=24)
    p_ocri.add_argument("--dpi", type=int, default=150)

    args = parser.parse_args()
    if args.cmd == "inspect":
        cmd_inspect(args.issue_id)
    elif args.cmd == "scaffold":
        cmd_scaffold(args.issue_id, overwrite=args.overwrite)
    elif args.cmd == "scaffold-range":
        for iid in range(args.start_id, args.end_id + 1):
            cmd_scaffold(iid, overwrite=args.overwrite)
    elif args.cmd == "validate":
        e1 = validate_stage1(args.issue_id)
        e2 = validate_stage2(args.issue_id)
        ad_warns = validate_stage2_adillah(args.issue_id)
        if args.strict_adillah:
            e2 = e2 + ad_warns
            ad_warns = []
        if e1 or e2:
            for e in e1 + e2:
                print("ERROR:", e)
            sys.exit(1)
        if ad_warns:
            print(f"ADILLAH WARNINGS ({len(ad_warns)}) for Issue {args.issue_id:03d}:")
            for w in ad_warns:
                print("  WARN:", w)
        print(f"OK Issue {args.issue_id:03d}: Stage 1 + Stage 2 passed 100%!")
    elif args.cmd == "validate-range":
        errs = []
        warns = []
        for iid in range(args.start_id, args.end_id + 1):
            ie = validate_stage1(iid) + validate_stage2(iid)
            aw = validate_stage2_adillah(iid)
            if args.strict_adillah:
                ie.extend(aw)
            else:
                warns.extend(aw)
            if ie:
                errs.extend(ie)
            else:
                print(f"  OK Issue {iid:03d}")
        if warns:
            print(f"\nADILLAH WARNINGS ({len(warns)}) [pass --strict-adillah to enforce]:")
            for w in warns[:25]:
                print("  WARN:", w)
        if errs:
            print(f"\nERRORS ({len(errs)}):")
            for e in errs[:40]:
                print("  ERROR:", e)
            sys.exit(1)
        print(f"ALL ISSUES {args.start_id}..{args.end_id} VALIDATED 100%!")
    elif args.cmd == "compile":
        cmd_compile(args.issue_id, md_out=args.md_out, strict_adillah=args.strict_adillah)
    elif args.cmd == "compile-all":
        cmd_compile_all(strict_all=args.strict_all, strict_adillah=args.strict_adillah)
    elif args.cmd == "ocr":
        cmd_ocr(args.pdf_path, args.start_page, args.end_page, args.out, dpi=args.dpi)
    elif args.cmd == "ocr-issue":
        cmd_ocr_issue(args.issue_id, max_pages_per_book=args.max_pages, dpi=args.dpi)


if __name__ == "__main__":
    main()
