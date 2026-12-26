#!/usr/bin/env python3
"""Repo-native build & validation script for 'تطور المسائل الأصولية عند الحنابلة' (data/tatawwur/*).

Modes:
  1) Default (repo-native): reads existing data/tatawwur/vol_*.js inside the repository,
     validates schema/integrity/matn alignment, and regenerates data/tatawwur/manifest.js.
     Usage: python3 scripts/build_tatawwur_data.py
  2) Import from consolidated JSON: splits a consolidated JSON array into vol_*.js + manifest.js.
     Usage: python3 scripts/build_tatawwur_data.py --from-json /path/to/evolution.json
  3) Validate only (no file writes):
     Usage: python3 scripts/build_tatawwur_data.py --validate-only

Future-ready: supports optional vol_0.js ('vol0_muqaddimat_lugha') for Issues 1–15
and seamlessly accommodates Sub-Issue 150.4 and additional sources (e.g. 'sharh_kawkab').
"""
import argparse
import collections
import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(REPO_DIR, "data", "tatawwur")
STAGE2_DIR = os.path.join(REPO_DIR, "data", "unified", "stage2_merged")

# Ordered registry of volumes (vol 0 is optional until Issues 1–15 are authored)
VOL_SPECS = [
    (
        0,
        "vol0_muqaddimat_lugha",
        "المجلد التمهيدي: المقدمات والمباحث اللغوية",
        "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_التمهيدي_المقدمات_والمباحث_اللغوية.pdf",
    ),
    (
        1,
        "vol1_ahkam",
        "المجلد الأول: الأحكام",
        "تطور_المسائل_الأصولية_عند_الحنابلة_باب_الأحكام.pdf",
    ),
    (
        2,
        "vol2_adillah",
        "المجلد الثاني: الكتاب والسنة والإجماع",
        "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الثاني_الكتاب_والسنة_والإجماع.pdf",
    ),
    (
        3,
        "vol3_amr_nahy_aam",
        "المجلد الثالث: الأمر والنهي والعام والتخصيص",
        "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الثالث_الأمر_والنهي_والعام_والتخصيص.pdf",
    ),
    (
        4,
        "vol4_dalalat_naskh",
        "المجلد الرابع: المطلق والمجمل والمفهوم والنسخ",
        "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الرابع_المطلق_والمجمل_والمفهوم_والنسخ.pdf",
    ),
    (
        5,
        "vol5_qiyas",
        "المجلد الخامس: القياس وقوادح العلة والجدل",
        "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الخامس_القياس_وقوادح_العلة_والجدل.pdf",
    ),
    (
        6,
        "vol6_istidlal_ijtihad",
        "المجلد السادس: الاستدلال والاجتهاد والتعارض والترجيح",
        "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_السادس_الاستدلال_والاجتهاد_والتعارض_والترجيح.pdf",
    ),
]

REQUIRED_ITEM_KEYS = {
    "sub_id",
    "parent_id",
    "category_label",
    "title",
    "mukhtasar_location",
    "futuhi_matn",
    "mahall_niza",
    "entries",
    "analysis",
    "volume_key",
}
REQUIRED_ENTRY_KEYS = {"order", "source_key", "author", "book", "citation", "verbatim_text"}
REQUIRED_ANALYSIS_KEYS = {"tahrir_evolution", "aqwal_evolution", "influences", "madhhab_stability"}
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u00ad\ufffd]")


def norm_ar(text: str) -> str:
    s = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", str(text or ""))
    s = re.sub(r"[أإآٱ]", "ا", s).replace("ى", "ي").replace("ة", "ه")
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def load_vol_js(vol_num: int, path: str) -> list:
    raw = open(path, encoding="utf-8").read().strip()
    prefix = f"window.TATAWWUR_REGISTER({vol_num},"
    if not raw.startswith(prefix) or not raw.endswith(");"):
        raise ValueError(f"Unexpected JS wrapper in {path}")
    return json.loads(raw[len(prefix):-2])


def write_vol_js(vol_num: int, items: list, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"window.TATAWWUR_REGISTER({vol_num},")
        json.dump(items, f, ensure_ascii=False, separators=(",", ":"))
        f.write(");\n")


SUBISSUES_DIR = os.path.join(REPO_DIR, "data", "subissues")


def load_reference_matn() -> dict:
    matn_by_sub = {}
    if not os.path.isdir(SUBISSUES_DIR):
        return matn_by_sub
    for fn in sorted(os.listdir(SUBISSUES_DIR)):
        if not (fn.startswith("wave") and fn.endswith(".js")):
            continue
        txt = open(os.path.join(SUBISSUES_DIR, fn), encoding="utf-8").read()
        idx = txt.find("Object.assign(window.SUB_ISSUES_BY_PARENT,")
        if idx == -1:
            continue
        obj = json.loads(txt[txt.find("{", idx):txt.rfind("}") + 1])
        for _pid, subs in obj.items():
            for sub in subs:
                sid = str(sub["id"])
                matn_by_sub[sid] = (sub.get("matn") or "").strip()
    return matn_by_sub


def load_from_repo() -> dict:
    by_key = {}
    for vol_num, key, _label, _pdf in VOL_SPECS:
        vol_path = os.path.join(DATA_DIR, f"vol_{vol_num}.js")
        if os.path.exists(vol_path):
            items = load_vol_js(vol_num, vol_path)
            if items:
                by_key[key] = items
    return by_key


def load_from_json(json_path: str) -> dict:
    data = json.load(open(json_path, encoding="utf-8"))
    by_key = collections.defaultdict(list)
    valid_keys = {spec[1] for spec in VOL_SPECS}
    for item in data:
        vk = item.get("volume_key")
        if vk not in valid_keys:
            raise ValueError(f"Unknown volume_key {vk!r} for sub_id={item.get('sub_id')}")
        by_key[vk].append(item)
    return dict(by_key)


def validate_dataset(by_key: dict) -> tuple[list, dict]:
    errors = []
    seen_subs = set()
    seen_parents = set()
    unique_sources = set()
    total_entries = 0
    stage2_matn = load_reference_matn()

    for vol_num, key, _label, _pdf in VOL_SPECS:
        items = by_key.get(key) or []
        for idx, item in enumerate(items):
            sid = str(item.get("sub_id", ""))
            if not sid:
                errors.append(f"{key}[{idx}]: missing sub_id")
                continue
            if sid in seen_subs:
                errors.append(f"{sid}: duplicate sub_id")
            seen_subs.add(sid)
            seen_parents.add(int(item["parent_id"]))

            missing_keys = REQUIRED_ITEM_KEYS - set(item.keys())
            if missing_keys:
                errors.append(f"{sid}: missing item keys {sorted(missing_keys)}")

            analysis = item.get("analysis") or {}
            missing_ax = REQUIRED_ANALYSIS_KEYS - set(analysis.keys())
            if missing_ax:
                errors.append(f"{sid}: missing analysis keys {sorted(missing_ax)}")
            for ak in REQUIRED_ANALYSIS_KEYS:
                val = str(analysis.get(ak) or "")
                if not val.strip():
                    errors.append(f"{sid}: empty analysis.{ak}")
                if CONTROL_RE.search(val):
                    errors.append(f"{sid}: control char in analysis.{ak}")

            if sid in stage2_matn and stage2_matn[sid]:
                if norm_ar(item.get("futuhi_matn", "")) != norm_ar(stage2_matn[sid]):
                    errors.append(f"{sid}: futuhi_matn differs from stage2_merged")

            entries = item.get("entries") or []
            if not entries:
                errors.append(f"{sid}: empty entries list")
            seen_sk = set()
            for e in entries:
                total_entries += 1
                ek_miss = REQUIRED_ENTRY_KEYS - set(e.keys())
                if ek_miss:
                    errors.append(f"{sid}: entry missing keys {sorted(ek_miss)}")
                sk = e.get("source_key", "")
                if sk in seen_sk:
                    errors.append(f"{sid}: duplicate source_key {sk!r}")
                seen_sk.add(sk)
                unique_sources.add(sk)
                vt = str(e.get("verbatim_text") or "")
                if not vt.strip():
                    errors.append(f"{sid}[{sk}]: empty verbatim_text")
                if "_NUM_" in vt:
                    errors.append(f"{sid}[{sk}]: unresolved _NUM_ token")
                if CONTROL_RE.search(vt):
                    errors.append(f"{sid}[{sk}]: control character found")
                auth = str(e.get("author") or "")
                if "(ت 652 / 682 / 728 هـ)" in auth and "(ت 652 هـ)" in auth:
                    errors.append(f"{sid}[{sk}]: duplicated death date in author")

    summary = {
        "volumes": len(by_key),
        "parents": len(seen_parents),
        "sub_issues": len(seen_subs),
        "entries": total_entries,
        "unique_sources": len(unique_sources),
        "source_keys": sorted(unique_sources),
    }
    return errors, summary


VOL8_INDEX_SPEC = {
    "vol": 8,
    "key": "vol8_indexes",
    "label": "المجلد الثامن: الكشافات العلمية الجامعة",
    "subtitle": "٦ كشافات علمية محققة + الثبت العام",
    "pdf_name": "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الثامن_الكشافات_العلمية_الجامعة.pdf",
    "docx_name": "تطور_المسائل_الأصولية_عند_الحنابلة_المجلد_الثامن_الكشافات_العلمية_الجامعة.docx",
}


def build_manifest(by_key: dict) -> list:
    manifest = []
    for vol_num, key, label, pdf_name in VOL_SPECS:
        items = by_key.get(key)
        if not items:
            continue
        pdf_rel = "tatawwur_pdf/" + pdf_name
        pdf_exists = os.path.exists(os.path.join(REPO_DIR, pdf_rel))
        docx_name = re.sub(r"\.pdf$", ".docx", pdf_name)
        docx_rel = "tatawwur_docx/" + docx_name
        docx_exists = os.path.exists(os.path.join(REPO_DIR, docx_rel))
        manifest.append(
            {
                "vol": vol_num,
                "key": key,
                "label": label,
                "pdf": pdf_rel if pdf_exists else "",
                "docx": docx_rel if docx_exists else "",
                "items": [
                    {
                        "id": str(x["sub_id"]),
                        "p": int(x["parent_id"]),
                        "pt": x.get("parent_title", ""),
                        "c": x.get("category_label", ""),
                        "t": x.get("title", ""),
                        "n": len(x.get("entries", [])),
                    }
                    for x in items
                ],
            }
        )
    return manifest


PRINTED_PLAN_PATH = os.path.join(DATA_DIR, "printed_volumes_plan.json")


def _load_printed_plan() -> dict | None:
    if os.path.exists(PRINTED_PLAN_PATH):
        return json.load(open(PRINTED_PLAN_PATH, encoding="utf-8"))
    return None


def build_index_vol_meta() -> dict:
    plan = _load_printed_plan()
    if plan and plan.get("volumes"):
        iv = next((v for v in plan["volumes"] if v.get("is_index_volume")), None)
        if iv:
            pdf_rel = "tatawwur_pdf/" + iv["base_name"] + ".pdf"
            docx_rel = "tatawwur_docx/" + iv["base_name"] + ".docx"
            return {
                "vol": int(iv["vol"]),
                "key": iv["key"],
                "label": iv["title"],
                "subtitle": "٦ كشافات علمية محققة + الثبت العام",
                "pdf": pdf_rel if os.path.exists(os.path.join(REPO_DIR, pdf_rel)) else "",
                "docx": docx_rel if os.path.exists(os.path.join(REPO_DIR, docx_rel)) else "",
            }
    pdf_rel = "tatawwur_pdf/" + VOL8_INDEX_SPEC["pdf_name"]
    docx_rel = "tatawwur_docx/" + VOL8_INDEX_SPEC["docx_name"]
    return {
        "vol": VOL8_INDEX_SPEC["vol"],
        "key": VOL8_INDEX_SPEC["key"],
        "label": VOL8_INDEX_SPEC["label"],
        "subtitle": VOL8_INDEX_SPEC["subtitle"],
        "pdf": pdf_rel if os.path.exists(os.path.join(REPO_DIR, pdf_rel)) else "",
        "docx": docx_rel if os.path.exists(os.path.join(REPO_DIR, docx_rel)) else "",
    }


def _pdf_page_count(abs_path: str) -> int:
    if not os.path.exists(abs_path):
        return 0
    try:
        import pypdf
        return len(pypdf.PdfReader(abs_path).pages)
    except Exception:
        return 0


def _file_mb(abs_path: str) -> float:
    if not os.path.exists(abs_path):
        return 0.0
    return round(os.path.getsize(abs_path) / (1024 * 1024), 2)


def build_printed_library(by_key: dict) -> list:
    """Build TATAWWUR_PRINTED_LIBRARY metadata array dynamically from printed_volumes_plan.json
    (balanced ~600-page volumes 1..K + Index volume K+1).
    """
    plan = _load_printed_plan()
    if not plan or not plan.get("volumes"):
        return []

    lib = []
    for v in plan["volumes"]:
        vn = int(v["vol"])
        is_idx = bool(v.get("is_index_volume"))
        base = v["base_name"]
        pdf_rel = "tatawwur_pdf/" + base + ".pdf"
        pdf_abs = os.path.join(REPO_DIR, pdf_rel)
        docx_rel = "tatawwur_docx/" + base + ".docx"
        docx_abs = os.path.join(REPO_DIR, docx_rel)
        cover_webp = f"assets/covers/tatawwur/vol_{vn}.webp"
        cover_png = f"assets/covers/tatawwur/vol_{vn}.png"
        issue_range = (
            "٦ كشافات + الثبت العام"
            if is_idx
            else f"{v['first_sub_id']}–{v['last_sub_id']}"
        )
        lib.append(
            {
                "vol": vn,
                "key": v["key"],
                "badge": v["vol_label"],
                "title": v["title"],
                "subject": v["subject"],
                "categories": v.get("categories", []),
                "parentStart": int(v.get("parent_start", 1)),
                "parentEnd": int(v.get("parent_end", 150)),
                "issueRange": issue_range,
                "subCount": int(v.get("sub_count", 0)),
                "entriesCount": int(v.get("entries_count", 0)),
                "pages": _pdf_page_count(pdf_abs),
                "pdf": pdf_rel if os.path.exists(pdf_abs) else "",
                "pdfSizeMB": _file_mb(pdf_abs),
                "docx": docx_rel if os.path.exists(docx_abs) else "",
                "docxSizeMB": _file_mb(docx_abs),
                "coverWebp": cover_webp if os.path.exists(os.path.join(REPO_DIR, cover_webp)) else "",
                "coverPng": cover_png if os.path.exists(os.path.join(REPO_DIR, cover_png)) else "",
                "firstSubId": str(v.get("first_sub_id", "")),
                "isIndexVolume": is_idx,
            }
        )
    return lib


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and validate data/tatawwur/* from repo files or external JSON.")
    parser.add_argument("--from-json", dest="from_json", help="Optional consolidated JSON file path to split into vol_*.js")
    parser.add_argument("--validate-only", action="store_true", help="Validate existing repo files without writing")
    args = parser.parse_args()

    os.makedirs(DATA_DIR, exist_ok=True)
    if args.from_json:
        by_key = load_from_json(args.from_json)
    else:
        by_key = load_from_repo()

    if not by_key:
        print("ERROR: No tatawwur volume data found.", file=sys.stderr)
        return 1

    errors, summary = validate_dataset(by_key)
    if errors:
        print(f"VALIDATION FAILED ({len(errors)} issues):", file=sys.stderr)
        for err in errors[:30]:
            print(f"  - {err}", file=sys.stderr)
        if len(errors) > 30:
            print(f"  ... and {len(errors) - 30} more", file=sys.stderr)
        return 2

    if not args.validate_only:
        if args.from_json:
            for vol_num, key, _label, _pdf in VOL_SPECS:
                if key in by_key:
                    write_vol_js(vol_num, by_key[key], os.path.join(DATA_DIR, f"vol_{vol_num}.js"))

        manifest = build_manifest(by_key)
        index_vol = build_index_vol_meta()
        printed_library = build_printed_library(by_key)
        script_dir = os.path.dirname(os.path.abspath(__file__))
        if script_dir not in sys.path:
            sys.path.insert(0, script_dir)
        from tatawwur_intros import PROJECT_INTRO

        manifest_path = os.path.join(DATA_DIR, "manifest.js")
        with open(manifest_path, "w", encoding="utf-8") as f:
            f.write("window.TATAWWUR_MANIFEST=")
            json.dump(manifest, f, ensure_ascii=False, separators=(",", ":"))
            f.write(";\nwindow.TATAWWUR_INDEX_VOL=")
            json.dump(index_vol, f, ensure_ascii=False, separators=(",", ":"))
            f.write(";\nwindow.TATAWWUR_PRINTED_LIBRARY=")
            json.dump(printed_library, f, ensure_ascii=False, separators=(",", ":"))
            f.write(";\nwindow.TATAWWUR_PROJECT_INTRO=")
            json.dump(PROJECT_INTRO, f, ensure_ascii=False, separators=(",", ":"))
            f.write(";\n")
        print(
            f"OK: Built manifest.js | {summary['volumes']} volumes | {summary['parents']} parents | "
            f"{summary['sub_issues']} sub-issues | {summary['entries']} entries | {summary['unique_sources']} sources | "
            f"{len(printed_library)} printed volumes | project intro included"
        )
    else:
        print(
            f"VALID: {summary['volumes']} volumes | {summary['parents']} parents | "
            f"{summary['sub_issues']} sub-issues | {summary['entries']} entries | {summary['unique_sources']} sources"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
