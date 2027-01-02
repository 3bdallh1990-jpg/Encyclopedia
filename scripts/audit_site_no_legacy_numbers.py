#!/usr/bin/env python3
"""
Final Comprehensive Site-Wide Audit for «موسوعة الأصول الحنبلية»
Verifies:
1. ZERO legacy structural counters (150/١٥٠, 576/٥٧٦, 575/٥٧٥, 491/٤٩١, 135/١٣٥),
   legacy X.Y issue cross-references, or legacy deep links (#sharh/X.Y, #shuruh/X.Y, #tatawwur/X.Y)
   across index.html (incl. meta/OG/JSON-LD), sw.js, manifest.webmanifest, README.md,
   sitemap.xml (if present), active UI JS, active manifests, and active data bundles.
2. Strict Word (.docx) separation:
   - ZERO .docx links, buttons, cache rules, or references in published web files.
   - ALL 14 .docx files preserved intact inside the local repository.
3. Canonical [1]–[810] + 2,227 branches alignment across manifests and interactive indices
   (USUL_TERMS relatedIssues and tahbir-aalam-masadir-data.js sampleSubissues).
4. JavaScript syntax integrity (`node --check`) across all active UI scripts, sw.js, and data bundles.
"""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

ACTIVE_WEB_FILES = [
    "index.html",
    "sw.js",
    "manifest.webmanifest",
    "README.md",
    "data/mutairi-810-sharh-ui.js",
    "data/shuruh-mukhtasar-ui.js",
    "data/tatawwur-ui.js",
    "data/mushajjarat-ui.js",
    "data/haqiba-nazm-ui.js",
    "data/tahbir-aalam-masadir-ui.js",
    "data/tahbir-aalam-masadir-data.js",
    "data/intro-video-ui.js",
    "data/mutairi_810/bundles/manifest.js",
    "data/shuruh_810/manifest.js",
    "data/tatawwur_810/manifest.js",
    "data/mutairi_810/books_manifest.json",
    "data/tatawwur/printed_volumes_plan.json",
]

LEGACY_STRUCTURAL_PATTERNS = [
    ("legacy_count_150", re.compile(r"(?:(?<!\d)150(?!\d)|١٥٠)\s*(?:مسألة|مسائل|مَسْأَلَة)")),
    ("legacy_count_576", re.compile(r"(?:(?<!\d)576(?!\d)|٥٧٦)\s*(?:جزئية|جزئيات|مسألة|مسائل|تحليل)")),
    ("legacy_count_575", re.compile(r"(?:(?<!\d)575(?!\d)|٥٧٥)\s*(?:جزئية|جزئيات|مسألة|مسائل)")),
    ("legacy_count_491", re.compile(r"(?:(?<!\d)491(?!\d)|٤٩١)\s*(?:جزئية|جزئيات|مسألة|مسائل)")),
    ("legacy_count_135", re.compile(r"(?:(?<!\d)135(?!\d)|١٣٥)\s*(?:مسألة|مسائل|باب)")),
    ("legacy_18_babs", re.compile(r"(?:(?<!\d)18(?!\d)|١٨)\s*باب")),
    ("legacy_glossary_498", re.compile(r"(?:(?<!\d)498(?!\d)|٤٩٨)\s*(?:مصطلح|ملخص)")),
    ("legacy_glossary_485", re.compile(r"(?:(?<!\d)485(?!\d)|٤٨٥)\s*(?:مصطلح|ملخص)")),
    ("legacy_glossary_746", re.compile(r"(?:(?<!\d)746(?!\d)|٧٤٦)\s*(?:صفحة|ص\b)")),
    ("legacy_glossary_843", re.compile(r"(?:(?<!\d)843(?!\d)|٨٤٣)\s*(?:صفحة|ص\b)")),
    ("legacy_pdf_total_11955", re.compile(r"(?:11,955|11955|١١[٬،,]?٩٥٥)\s*صفحة")),
    ("legacy_pdf_total_12052", re.compile(r"(?:12,052|12052|١٢[٬،,]?٠٥٢)\s*صفحة")),
    ("legacy_hash_xy", re.compile(r"#(?:sharh|shuruh|tatawwur)/\d+\.\d+")),
    ("legacy_sub_chip", re.compile(r"(?:جزئية|الجزئية|المسألة\s+الجزئية)\s*\(?\s*\d+\.\d+")),
    ("legacy_subissues_loader", re.compile(r"data/subissues/(?:manifest|wave\d)")),
    ("legacy_parent_comment", re.compile(r"Parent Issues\s*\(150\)|Sub-Issues\s*\(576|150 UNIFIED SCHOLARLY")),
]

DOCX_WEB_PATTERN = re.compile(r"\.docx\b|tatawwur_docx|نسخة\s+PDF\s+أو\s+Word|ونسختَي\s+PDF\s+وWord|tw-lib-btn-word", re.I)

BUNDLE_LEGACY_PATTERNS = [
    ("bundle_legacy_count", re.compile(r"(?:(?<!\d)(?:150|491|575|576|135)(?!\d)|١٥٠|٤٩١|٥٧٥|٥٧٦|١٣٥)\s*(?:جزئية|مسألة أم)")),
    ("bundle_legacy_hash", re.compile(r"#(?:sharh|shuruh|tatawwur)/\d+\.\d+")),
    ("bundle_legacy_prose_ref", re.compile(r"(?:راجع|انظر|سبق\s+في|تقدم\s+في)\s+(?:المسألة|جزئية)\s+\d+\.\d+")),
]


def audit_web_files() -> dict:
    legacy_hits = []
    docx_hits = []
    sitemap_present = (ROOT / "sitemap.xml").exists()
    files_to_scan = list(ACTIVE_WEB_FILES)
    if sitemap_present:
        files_to_scan.append("sitemap.xml")

    for rel in files_to_scan:
        path = ROOT / rel
        if not path.exists():
            legacy_hits.append({"file": rel, "line": 0, "rule": "missing_file", "snippet": "File missing"})
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        for idx, line in enumerate(lines, 1):
            for rule_name, rx in LEGACY_STRUCTURAL_PATTERNS:
                if rx.search(line):
                    legacy_hits.append({
                        "file": rel,
                        "line": idx,
                        "rule": rule_name,
                        "snippet": line.strip()[:160],
                    })
            if DOCX_WEB_PATTERN.search(line):
                docx_hits.append({
                    "file": rel,
                    "line": idx,
                    "snippet": line.strip()[:160],
                })

    return {
        "files_scanned": len(files_to_scan),
        "sitemap_present": sitemap_present,
        "legacy_hits": legacy_hits,
        "docx_hits": docx_hits,
    }


def audit_active_bundles() -> dict:
    bundle_files = sorted(
        list((ROOT / "data/mutairi_810/bundles").glob("book_*.js"))
        + list((ROOT / "data/shuruh_810").glob("book_*.js"))
        + list((ROOT / "data/tatawwur_810").glob("book_*.js"))
    )
    hits = []
    docx_hits = []
    for bf in bundle_files:
        rel = str(bf.relative_to(ROOT))
        txt = bf.read_text(encoding="utf-8")
        for rule_name, rx in BUNDLE_LEGACY_PATTERNS:
            m = rx.search(txt)
            if m:
                hits.append({"file": rel, "rule": rule_name, "match": m.group(0)})
        if re.search(r"\.docx\b|tatawwur_docx", txt, re.I):
            docx_hits.append({"file": rel, "match": ".docx"})
    return {
        "bundles_scanned": len(bundle_files),
        "legacy_hits": hits,
        "docx_hits": docx_hits,
    }


def audit_seo_and_indices() -> dict:
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    issues = []

    # 1. Check JSON-LD valid & clean
    ld_match = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    jsonld_ok = False
    if not ld_match:
        issues.append("Missing JSON-LD script block in index.html")
    else:
        try:
            ld = json.loads(ld_match.group(1))
            desc = str(ld.get("description", ""))
            if "[1]–[810]" in desc and "2,227" in desc and "500" in desc:
                jsonld_ok = True
            else:
                issues.append("JSON-LD description missing [1]–[810], 2,227, or 500")
        except Exception as exc:
            issues.append(f"Invalid JSON-LD: {exc}")

    # 2. Check USUL_TERMS count (500) & relatedIssues are all in 1..810 (loaded from data/usul-terms-data.js)
    usul_js = (ROOT / "data/usul-terms-data.js").read_text(encoding="utf-8")
    term_match = re.search(r"(?:window\.|const\s+)USUL_TERMS\s*=\s*", usul_js)
    terms_checked = 0
    bad_related = []
    if not term_match:
        issues.append("USUL_TERMS not found in data/usul-terms-data.js")
    else:
        terms, _ = json.JSONDecoder().raw_decode(usul_js, term_match.end())
        terms_checked = len(terms)
        if terms_checked != 500:
            issues.append(f"Expected 500 USUL_TERMS, found {terms_checked}")
        for t in terms:
            for rid in t.get("relatedIssues") or []:
                if not (isinstance(rid, int) and 1 <= rid <= 810):
                    bad_related.append((t.get("id"), rid))
        if bad_related:
            issues.append(f"Invalid USUL_TERMS relatedIssues: {bad_related[:5]}")

    # 2b. Check terms_pdf/manifest.json & unified 20-volume PDF total pages
    tm_path = ROOT / "terms_pdf/manifest.json"
    if not tm_path.exists():
        issues.append("Missing terms_pdf/manifest.json")
    else:
        tm = json.loads(tm_path.read_text(encoding="utf-8"))
        pdf_pages = int(tm.get("pages", 0))
        sharh_plan_p = ROOT / "data/mutairi_810/printed_volumes_plan.json"
        sharh_pages = int(json.loads(sharh_plan_p.read_text(encoding="utf-8")).get("total_actual_pages", 4442)) if sharh_plan_p.exists() else 4442
        expected_total_20 = sharh_pages + 6855 + pdf_pages
        expected_total_str = f"{expected_total_20:,}"
        if int(tm.get("termsCount", 0)) != terms_checked:
            issues.append(f"terms_pdf/manifest.json termsCount={tm.get('termsCount')} != {terms_checked}")
        if str(pdf_pages) not in html or expected_total_str not in html:
            issues.append(f"index.html missing synchronized PDF page counts ({pdf_pages} / {expected_total_str})")
        if str(pdf_pages) not in readme or expected_total_str not in readme:
            issues.append(f"README.md missing synchronized PDF page counts ({pdf_pages} / {expected_total_str})")

    # 3. Check tahbir-aalam-masadir-data.js sampleSubissues contain ZERO X.Y keys
    aalam_txt = (ROOT / "data/tahbir-aalam-masadir-data.js").read_text(encoding="utf-8")
    xy_samples = re.findall(r'"sampleSubissues"\s*:\s*\[[^\]]*"\d+\.\d+"', aalam_txt)
    if xy_samples:
        issues.append(f"Found {len(xy_samples)} legacy X.Y sampleSubissues in tahbir-aalam-masadir-data.js")

    # 4. Check Mutairi books_manifest alignment (13 sections: intro + 12 books, 105 chapters, 810 issues, 2,227 branches)
    bm = json.loads((ROOT / "data/mutairi_810/books_manifest.json").read_text(encoding="utf-8"))
    books = bm.get("books", [])
    total_chapters = sum(len(b.get("chapters", [])) for b in books)
    total_issues = sum(int(b.get("issue_count", 0)) for b in books)
    total_branches = sum(
        int(iss.get("sub_items_count", 0))
        for b in books
        for ch in b.get("chapters", [])
        for iss in ch.get("issues", [])
    )
    if len(books) != 13 or total_chapters != 105 or total_issues != 810 or total_branches != 2227:
        issues.append(
            f"Manifest count mismatch: books={len(books)}, chapters={total_chapters}, "
            f"issues={total_issues}, branches={total_branches}"
        )

    return {
        "jsonld_ok": jsonld_ok,
        "terms_checked": terms_checked,
        "aalam_xy_samples": len(xy_samples),
        "books": len(books),
        "chapters": total_chapters,
        "issues_count": total_issues,
        "branches_count": total_branches,
        "issues": issues,
    }


def audit_docx_in_repo() -> dict:
    docx_files = sorted(ROOT.rglob("*.docx"))
    records = []
    for p in docx_files:
        rel = str(p.relative_to(ROOT))
        size_bytes = p.stat().st_size
        records.append({"path": rel, "size_mb": round(size_bytes / (1024 * 1024), 2), "size_bytes": size_bytes})
    ok = len(records) == 14 and all(r["size_bytes"] > 10_000 for r in records)
    return {
        "count": len(records),
        "expected_count": 14,
        "all_non_empty": all(r["size_bytes"] > 10_000 for r in records),
        "pass": ok,
        "files": records,
    }


def audit_js_syntax() -> dict:
    js_files = [
        ROOT / "sw.js",
        ROOT / "suggestions-config.js",
        ROOT / "analytics-config.js",
        ROOT / "data/global-search-index.js",
        ROOT / "data/usul-terms-data.js",
        ROOT / "data/terms_jami_summary.js",
        ROOT / "data/terms_sources/manifest.js",
        ROOT / "data/terms_ajam/manifest.js",
        ROOT / "data/terms_ajam/sigla.js",
        ROOT / "data/terms_ajam/ajam-ui.js",
        ROOT / "data/mutairi-810-sharh-ui.js",
        ROOT / "data/shuruh-mukhtasar-ui.js",
        ROOT / "data/tatawwur-ui.js",
        ROOT / "data/mushajjarat-ui.js",
        ROOT / "data/haqiba-nazm-ui.js",
        ROOT / "data/haqiba-nazm-data.js",
        ROOT / "data/nizam-usul-data.js",
        ROOT / "data/tahbir-aalam-masadir-ui.js",
        ROOT / "data/tahbir-aalam-masadir-data.js",
        ROOT / "data/intro-video-ui.js",
        ROOT / "data/mutairi_810/bundles/manifest.js",
        ROOT / "data/shuruh_810/manifest.js",
        ROOT / "data/tatawwur_810/manifest.js",
    ]
    js_files += sorted((ROOT / "data/terms_sources").glob("cat_*.js"))
    js_files += sorted((ROOT / "data/terms_ajam").glob("cat_*.js"))
    js_files += sorted((ROOT / "data/mutairi_810/bundles").glob("book_*.js"))
    js_files += sorted((ROOT / "data/shuruh_810").glob("book_*.js"))
    js_files += sorted((ROOT / "data/tatawwur_810").glob("book_*.js"))

    failures = []
    checked = 0
    for f in js_files:
        if not f.exists():
            failures.append({"file": str(f.relative_to(ROOT)), "error": "missing"})
            continue
        checked += 1
        proc = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
        if proc.returncode != 0:
            failures.append({"file": str(f.relative_to(ROOT)), "error": (proc.stderr or proc.stdout).strip()[:300]})
    return {"checked": checked, "failures": failures, "pass": len(failures) == 0}


def main() -> int:
    web = audit_web_files()
    bundles = audit_active_bundles()
    seo = audit_seo_and_indices()
    docx_repo = audit_docx_in_repo()
    js_syntax = audit_js_syntax()

    gates = {
        "gate_1_zero_legacy_web_files": len(web["legacy_hits"]) == 0,
        "gate_2_zero_legacy_active_bundles": len(bundles["legacy_hits"]) == 0,
        "gate_3_zero_docx_in_published_web": len(web["docx_hits"]) == 0 and len(bundles["docx_hits"]) == 0,
        "gate_4_all_14_docx_preserved_in_repo": docx_repo["pass"],
        "gate_5_seo_jsonld_and_810_alignment": len(seo["issues"]) == 0 and seo["jsonld_ok"],
        "gate_6_js_syntax_node_check": js_syntax["pass"],
    }
    overall_pass = all(gates.values())

    report = {
        "overall_pass": overall_pass,
        "gates": gates,
        "web_files_audit": web,
        "active_bundles_audit": bundles,
        "seo_and_indices_audit": seo,
        "docx_in_repo": docx_repo,
        "js_syntax_audit": js_syntax,
    }

    out_path = ROOT / "scripts/migration_audit/final_site_audit_report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("=" * 70)
    print("FINAL SITE-WIDE AUDIT — ENCYCLOPEDIA OF HANBALI USUL ([1]–[810])")
    print("=" * 70)
    for k, v in gates.items():
        print(f"  [{'PASS' if v else 'FAIL'}] {k}")
    print("-" * 70)
    print(f"Web files scanned: {web['files_scanned']} (sitemap.xml present: {web['sitemap_present']})")
    print(f"  Legacy structural hits: {len(web['legacy_hits'])}")
    for h in web["legacy_hits"][:15]:
        print("   !", h)
    print(f"  Published .docx/Word hits: {len(web['docx_hits'])}")
    for h in web["docx_hits"][:15]:
        print("   !", h)
    print(f"Active bundles scanned: {bundles['bundles_scanned']}")
    print(f"  Bundle legacy hits: {len(bundles['legacy_hits'])} | Bundle .docx hits: {len(bundles['docx_hits'])}")
    print(f"SEO & Index Alignment: JSON-LD={seo['jsonld_ok']}, terms={seo['terms_checked']}, "
          f"books={seo['books']}, chapters={seo['chapters']}, issues={seo['issues_count']}, branches={seo['branches_count']}")
    if seo["issues"]:
        for iss in seo["issues"]:
            print("   !", iss)
    print(f"Preserved .docx in local repo: {docx_repo['count']}/{docx_repo['expected_count']} (all_non_empty={docx_repo['all_non_empty']})")
    print(f"JS syntax checked (`node --check`): {js_syntax['checked']} files, failures={len(js_syntax['failures'])}")
    for fail in js_syntax["failures"][:10]:
        print("   !", fail)
    print("=" * 70)
    print(f"OVERALL: {'PASS' if overall_pass else 'FAIL'} (report -> {out_path.relative_to(ROOT)})")
    return 0 if overall_pass else 1


if __name__ == "__main__":
    sys.exit(main())
