#!/usr/bin/env python3
"""Strict 6-Gate Phase 2 Verification Suite for Mutairi [1]–[810] Migration:
  Gate 1: Zero loss & 100% {{FN:n}} footnote parity in data/shuruh_810/
  Gate 2: Zero loss & 0 legacy X.Y xrefs in data/tatawwur_810/
  Gate 3: Strict 1-to-1 bijection (intro + [1]..[810] + outro, 12 books, 105 chapters) in both datasets
  Gate 4: JS syntax & UI cleanliness (0 legacy 576/150/491/135 & 0 'المطيري' badges in Shuruh/Tatawwur UI)
  Gate 5: Playwright headless E2E smoke test on #tab-shuruh & #tab-tatawwur (0 errors, 0 404s)
  Gate 6: PyMuPDF audit of all rebuilt tatawwur_pdf/*.pdf volumes & Final 6-Index Volume
"""

from __future__ import annotations

import functools
import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import threading
from pathlib import Path

import fitz  # PyMuPDF

REPO_ROOT = Path(__file__).resolve().parent.parent
AUDIT_DIR = REPO_ROOT / "scripts" / "migration_audit"
MUTAIRI_BM = REPO_ROOT / "data" / "mutairi_810" / "books_manifest.json"
SHURUH_DIR = REPO_ROOT / "data" / "shuruh_810"
TATAWWUR_DIR = REPO_ROOT / "data" / "tatawwur_810"
PDF_DIR = REPO_ROOT / "tatawwur_pdf"

AR_TRANS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
FN_RX = re.compile(r"\{\{FN:([0-9٠-٩]+)\}\}")
# Strict legacy-counter regex: matches legacy counts/phrases (576 جزئية, 150 مسألة, 491 جزئية, 135 مسألة, 1-150)
# without false-matching legitimate Mutairi issue numbers [491], [575], [576] or page numbers like 576 in a 613p volume!
LEGACY_UI_RX = re.compile(
    r"(?:(?:576|٥٧٦|575|٥٧٥|491|٤٩١|150|١٥٠|135|١٣٥)\s*(?:مسألة|جزئية|وحدة)|"
    r"(?:1|١)\s*[–\-]\s*(?:150|١٥٠|576|٥٧٦|491|٤٩١|135|١٣٥)|"
    r"الـ\s*(?:150|١٥٠|576|٥٧٦|491|٤٩١|135|١٣٥))"
)
LEGACY_PDF_META_RX = re.compile(
    r"(?:(?:576|٥٧٦|575|٥٧٥|491|٤٩١|150|١٥٠|135|١٣٥)\s*(?:مسألة|جزئية|وحدة)|"
    r"(?:1|١)\s*[–\-]\s*(?:150|١٥٠|576|٥٧٦|491|٤٩١|135|١٣٥)|"
    r"الـ\s*(?:150|١٥٠|576|٥٧٦|491|٤٩١|135|١٣٥)|المطيري)"
)


def to_ar(n: int) -> str:
    return str(n).translate(AR_TRANS)


def load_js_with_node(files: list[Path], extract_expr: str) -> dict:
    paths_json = json.dumps([str(p) for p in files])
    js = f"""
const fs = require('fs');
const vm = require('vm');
const ctx = {{ window: {{}} }};
ctx.globalThis = ctx;
vm.createContext(ctx);
for (const p of {paths_json}) {{
  vm.runInContext(fs.readFileSync(p, 'utf8'), ctx);
}}
fs.writeFileSync('/tmp/_p2_verify_tmp.json', JSON.stringify({extract_expr}));
"""
    subprocess.run(["node", "-e", js], cwd=str(REPO_ROOT), check=True)
    out = json.loads(Path("/tmp/_p2_verify_tmp.json").read_text(encoding="utf-8"))
    Path("/tmp/_p2_verify_tmp.json").unlink(missing_ok=True)
    return out


def gate1_shuruh_zero_loss() -> tuple[bool, dict]:
    errors = []
    js_files = [SHURUH_DIR / "manifest.js"] + [SHURUH_DIR / f"book_{i:02d}.js" for i in range(1, 13)]
    for p in js_files:
        if not p.exists():
            errors.append(f"Missing {p}")
        else:
            subprocess.run(["node", "--check", str(p)], check=True)

    ledger = json.loads((AUDIT_DIR / "shuruh_810_provenance_ledger.json").read_text(encoding="utf-8"))
    d = load_js_with_node(js_files, "{manifest: ctx.window.SHURUH_810_MANIFEST, data: ctx.window.SHURUH_810_DATA}")
    data = d["data"]

    total_fn_tokens = 0
    total_fn_objs = 0
    fn_mismatch = 0
    primary_cells = 0
    ref_cells = 0
    broken_refs = 0

    for k, row in data.items():
        for bk, cell in row.items():
            if not cell or not cell.get("available"):
                continue
            if cell.get("isReference"):
                ref_cells += 1
                pk = str(cell.get("primaryIssueKey") or "")
                if pk not in data or not (data[pk].get(bk) or {}).get("available"):
                    broken_refs += 1
                continue
            primary_cells += 1
            toks = FN_RX.findall(str(cell.get("text") or ""))
            fns = cell.get("footnotes") or []
            total_fn_tokens += len(toks)
            total_fn_objs += len(fns)
            if len(toks) != len(fns):
                fn_mismatch += 1

    dedup_fns = int(ledger.get("stats", {}).get("merged_dedup_footnotes", 0))
    if total_fn_tokens != total_fn_objs:
        errors.append(f"FN token/obj mismatch: {total_fn_tokens} vs {total_fn_objs}")
    if fn_mismatch > 0:
        errors.append(f"Cells with FN mismatch: {fn_mismatch}")
    if broken_refs > 0:
        errors.append(f"Broken ref cells: {broken_refs}")
    if total_fn_objs + dedup_fns != 25828:
        errors.append(f"Footnote conservation failed: {total_fn_objs} + {dedup_fns} != 25828")

    return len(errors) == 0, {
        "primary_cells": primary_cells,
        "ref_cells": ref_cells,
        "footnotes_output": total_fn_objs,
        "footnotes_tokens": total_fn_tokens,
        "footnotes_deduped": dedup_fns,
        "footnotes_total_conserved": total_fn_objs + dedup_fns,
        "broken_refs": broken_refs,
        "errors": errors,
    }


def gate2_tatawwur_zero_loss() -> tuple[bool, dict]:
    errors = []
    js_files = [TATAWWUR_DIR / "manifest.js"] + [TATAWWUR_DIR / f"book_{i:02d}.js" for i in range(1, 13)]
    for p in js_files:
        if not p.exists():
            errors.append(f"Missing {p}")
        else:
            subprocess.run(["node", "--check", str(p)], check=True)

    ledger = json.loads((AUDIT_DIR / "tatawwur_810_provenance_ledger.json").read_text(encoding="utf-8"))
    out_sum = ledger["output_summary"]
    if out_sum["missing_source_entry_hashes"] != 0:
        errors.append(f"Missing source entry hashes: {out_sum['missing_source_entry_hashes']}")
    if out_sum["leftover_legacy_xy_refs"] != 0:
        errors.append(f"Leftover legacy X.Y refs: {out_sum['leftover_legacy_xy_refs']}")
    if ledger["source_summary"]["total_sub_issues"] != 576:
        errors.append(f"Expected 576 source sub-issues, got {ledger['source_summary']['total_sub_issues']}")

    d = load_js_with_node(js_files, "{manifest: ctx.window.TATAWWUR_810_MANIFEST, data: ctx.window.TATAWWUR_810_DATA}")
    data = d["data"]

    broken_lnk = 0
    broken_an = 0
    total_entries = 0
    for k, rec in data.items():
        total_entries += len(rec.get("entries") or [])
        for r in rec.get("linked_witness_refs") or []:
            if str(r.get("primary_key")) not in data:
                broken_lnk += 1
        sar = rec.get("shared_analysis_ref")
        if sar and (str(sar.get("primary_key")) not in data or not data[str(sar["primary_key"])].get("analysis")):
            broken_an += 1

    if broken_lnk > 0:
        errors.append(f"Broken linked_witness_refs: {broken_lnk}")
    if broken_an > 0:
        errors.append(f"Broken shared_analysis_ref: {broken_an}")

    return len(errors) == 0, {
        "source_sub_issues": ledger["source_summary"]["total_sub_issues"],
        "source_entries_accounted": f"{out_sum['accounted_source_entry_hashes']}/{ledger['source_summary']['unique_source_entry_hashes']}",
        "primary_entries_output": total_entries,
        "deduped_exact_entries": out_sum["deduped_exact_entries"],
        "xrefs_rewritten": out_sum["xrefs_rewritten"],
        "leftover_xy_refs": out_sum["leftover_legacy_xy_refs"],
        "broken_refs": broken_lnk + broken_an,
        "errors": errors,
    }


def gate3_bijection_1_to_810() -> tuple[bool, dict]:
    errors = []
    bm = json.loads(MUTAIRI_BM.read_text(encoding="utf-8"))
    expected_keys = ["intro"] + [str(i) for i in range(1, 811)] + ["outro"]
    expected_books = len(bm["books"])
    expected_chaps = sum(len(b["chapters"]) for b in bm["books"])

    s_man = load_js_with_node([SHURUH_DIR / "manifest.js"], "ctx.window.SHURUH_810_MANIFEST")
    t_man = load_js_with_node([TATAWWUR_DIR / "manifest.js"], "ctx.window.TATAWWUR_810_MANIFEST")

    s_keys = [str(it["key"]) for it in s_man.get("items", [])] if "items" in s_man else list(
        load_js_with_node([SHURUH_DIR / "manifest.js"] + [SHURUH_DIR / f"book_{i:02d}.js" for i in range(1, 13)], "Object.keys(ctx.window.SHURUH_810_DATA)")
    )
    t_keys = [str(it["k"]) for it in t_man.get("items", [])]

    if set(s_keys) != set(expected_keys) or len(s_keys) != 812:
        errors.append(f"Shuruh keys mismatch: len={len(s_keys)}")
    if t_keys != expected_keys:
        errors.append(f"Tatawwur keys mismatch: len={len(t_keys)}")

    t_cov = sum(1 for it in t_man["items"] if it["kind"] == "issue" and it["st"] == "covered")
    t_pend = sum(1 for it in t_man["items"] if it["kind"] == "issue" and it["st"] == "pending")
    if (t_cov, t_pend) != (640, 170):
        errors.append(f"Tatawwur covered/pending mismatch: {t_cov}/{t_pend}")

    t_books = len(t_man.get("books", []))
    t_chaps = sum(len(b.get("chapters", [])) for b in t_man.get("books", []))
    if t_books != expected_books or t_chaps != expected_chaps:
        errors.append(f"Tatawwur taxonomy mismatch: {t_books} books / {t_chaps} chapters")

    return len(errors) == 0, {
        "expected_records": 812,
        "shuruh_records": len(s_keys),
        "tatawwur_records": len(t_keys),
        "books": t_books,
        "chapters": t_chaps,
        "covered_issues": t_cov,
        "pending_issues": t_pend,
        "errors": errors,
    }


def gate4_ui_cleanliness() -> tuple[bool, dict]:
    errors = []
    for js_rel in ("data/shuruh-mukhtasar-ui.js", "data/tatawwur-ui.js", "sw.js"):
        subprocess.run(["node", "--check", str(REPO_ROOT / js_rel)], check=True)

    # Scan JS files for legacy numbers & 'المطيري' display text
    hits = []
    for js_rel in ("data/shuruh-mukhtasar-ui.js", "data/tatawwur-ui.js"):
        txt = (REPO_ROOT / js_rel).read_text(encoding="utf-8")
        # Ignore internal JSON property name mutairi_marginal_title / mutairi_810
        cleaned = re.sub(r"mutairi_[a-z0-9_]+|MUTAIRI_810[A-Z0-9_]*", "", txt)
        for m in LEGACY_UI_RX.finditer(cleaned):
            hits.append(f"{js_rel}: '{m.group(0)}'")
        if "المطيري" in cleaned:
            hits.append(f"{js_rel}: contains 'المطيري'")

    # Scan #tab-shuruh and #tab-tatawwur sections in index.html
    html = (REPO_ROOT / "index.html").read_text(encoding="utf-8")
    for sec_id in ("tab-shuruh", "tab-tatawwur"):
        m = re.search(rf'<section\s+id="{sec_id}"[\s\S]*?</section>', html)
        if not m:
            errors.append(f"Missing #{sec_id} in index.html")
            continue
        sec_txt = m.group(0)
        for lm in LEGACY_UI_RX.finditer(sec_txt):
            hits.append(f"index.html#{sec_id}: '{lm.group(0)}'")
        if "المطيري" in sec_txt:
            hits.append(f"index.html#{sec_id}: contains 'المطيري'")

    if hits:
        errors.extend(hits[:15])

    return len(errors) == 0, {
        "js_syntax_checked": 3,
        "legacy_hits": len(hits),
        "errors": errors,
    }


def gate5_playwright_e2e() -> tuple[bool, dict]:
    from playwright.sync_api import sync_playwright

    errors = []
    console_errors = []
    page_errors = []
    failed_reqs = []

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(REPO_ROOT))
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(REPO_ROOT), **kwargs)
        def log_message(self, format, *args):
            pass

    httpd = socketserver.TCPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()

    metrics = {}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("response", lambda resp: failed_reqs.append(f"{resp.status} {resp.url}") if resp.status >= 400 and f"127.0.0.1:{port}" in resp.url else None)

            # 1. Test #shuruh/1/kawkab
            page.goto(f"http://127.0.0.1:{port}/index.html#shuruh/1/kawkab", wait_until="networkidle", timeout=30000)
            page.wait_for_selector("#tab-shuruh:not(.hidden)", timeout=10000)
            page.wait_for_selector("#shuruhDetail", timeout=10000)
            page.wait_for_timeout(800)
            shuruh_text = page.inner_text("#tab-shuruh")
            metrics["shuruh_detail_len"] = len(shuruh_text)
            if LEGACY_UI_RX.search(shuruh_text):
                errors.append(f"Legacy counter visible in #tab-shuruh: {LEGACY_UI_RX.findall(shuruh_text)[:5]}")
            if "المطيري" in shuruh_text:
                errors.append("Visible 'المطيري' in #tab-shuruh")

            # Click a footnote button inside #shuruhDetail if present
            fn_btns = page.locator("#shuruhDetail button.enc-fn-btn")
            metrics["shuruh_fn_buttons"] = fn_btns.count()
            if fn_btns.count() > 0:
                fn_btns.first.click()
                page.wait_for_timeout(200)

            # 2. Test #tatawwur/1
            page.goto(f"http://127.0.0.1:{port}/index.html#tatawwur/1", wait_until="networkidle", timeout=30000)
            page.wait_for_selector("#tab-tatawwur:not(.hidden)", timeout=10000)
            page.wait_for_selector("#twDetail .tw-text-accordion", timeout=10000)
            page.wait_for_timeout(600)
            tw_text = page.inner_text("#tab-tatawwur")
            metrics["tatawwur_detail_len"] = len(tw_text)
            metrics["tatawwur_spines"] = page.locator("#twInlineShowcaseHost [data-tw-inline-spine]").count()
            if LEGACY_UI_RX.search(tw_text):
                errors.append(f"Legacy counter visible in #tab-tatawwur: {LEGACY_UI_RX.findall(tw_text)[:5]}")
            if "المطيري" in tw_text:
                errors.append("Visible 'المطيري' in #tab-tatawwur")

            # Switch to analysis subtab
            page.locator('#twDetail [data-tw-subtab="analysis"]').click()
            page.wait_for_timeout(300)
            metrics["tatawwur_analysis_axes"] = page.locator("#twDetail .tw-axis-accordion").count()

            # Open Printed Library modal & close it
            page.locator("#twOpenLibBtn").click()
            page.wait_for_selector("#twPrintedLibDialog[open]", timeout=5000)
            metrics["printed_lib_cards"] = page.locator("#twPrintedLibDialog .tw-lib-card").count()
            page.locator("#twPrintedLibClose").click()

            # Open Project Intro modal & close it
            page.locator("#twOpenIntroBtn").click()
            page.wait_for_selector("#twProjectIntroDialog[open]", timeout=5000)
            page.locator("#twProjectIntroClose").click()

            # Test a pending issue via coverage filter
            page.locator('#twCoverageFilters [data-tw-cov="pending"]').click()
            page.wait_for_timeout(500)
            pend_text = page.inner_text("#twDetail")
            metrics["pending_issue_verified"] = "بانتظار استكمال" in pend_text
            if not metrics["pending_issue_verified"]:
                errors.append("Pending issue card did not display expected notice")

            browser.close()
    finally:
        httpd.shutdown()

    if console_errors:
        errors.append(f"Console errors: {console_errors[:5]}")
    if page_errors:
        errors.append(f"Page errors: {page_errors[:5]}")
    if failed_reqs:
        errors.append(f"Failed local requests: {failed_reqs[:5]}")

    metrics["console_errors"] = len(console_errors)
    metrics["page_errors"] = len(page_errors)
    metrics["failed_local_requests"] = len(failed_reqs)
    metrics["errors"] = errors
    return len(errors) == 0, metrics


def gate6_pdf_audit() -> tuple[bool, dict]:
    errors = []
    plan = json.loads((TATAWWUR_DIR / "printed_volumes_plan.json").read_text(encoding="utf-8"))
    vols = plan["volumes"]

    actual_pdfs = sorted(p.name for p in PDF_DIR.glob("*.pdf"))
    expected_pdfs = sorted(f"{v['base_name']}.pdf" for v in vols)
    if actual_pdfs != expected_pdfs:
        errors.append(f"PDF dir mismatch: actual={len(actual_pdfs)}, expected={len(expected_pdfs)}")

    total_pages = 0
    total_mb = 0.0
    found_issue_bookmarks: set[int] = set()
    found_intro_bm = False
    found_outro_bm = False
    meta_legacy_hits = []
    vol_summary = []

    iss_bm_rx = re.compile(r"\[([٠-٩0-9]{1,3})\]")
    ar_to_asc = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

    for v in vols:
        pdf_path = PDF_DIR / f"{v['base_name']}.pdf"
        if not pdf_path.exists():
            errors.append(f"Missing PDF: {pdf_path.name}")
            continue
        doc = fitz.open(str(pdf_path))
        n_pg = len(doc)
        sz_mb = round(pdf_path.stat().st_size / (1024 * 1024), 2)
        total_pages += n_pg
        total_mb += sz_mb
        toc = doc.get_toc()

        # Check front pages (cover + title + intro) and last 3 TOC pages for legacy numbers
        check_pages = list(range(min(6, n_pg))) + list(range(max(0, n_pg - 3), n_pg))
        for pi in sorted(set(check_pages)):
            txt = doc[pi].get_text("text")
            for m in LEGACY_PDF_META_RX.finditer(txt):
                meta_legacy_hits.append(f"Vol {v['vol']} p.{pi+1}: '{m.group(0)}'")

        for _lvl, title, _pg in toc:
            if LEGACY_PDF_META_RX.search(title):
                meta_legacy_hits.append(f"Vol {v['vol']} BM: '{title}'")
            if not v.get("is_index_volume"):
                if "مقدمة" in title and ("مختصر" in title or "المتن" in title or "خطبة" in title):
                    found_intro_bm = True
                if "خاتمة" in title:
                    found_outro_bm = True
                m = iss_bm_rx.search(title)
                if m:
                    num = int(m.group(1).translate(ar_to_asc))
                    if 1 <= num <= 810:
                        found_issue_bookmarks.add(num)

        if v.get("is_index_volume"):
            # Verify all 6 Scientific Indexes exist in bookmarks
            bm_joined = "\n".join(t for _l, t, _p in toc)
            required_bms = [
                "الباب الأول: كشاف الآيات القرآنية",
                "الباب الثاني: كشاف الأحاديث النبوية والآثار",
                "الباب الثالث: كشاف الأعلام والمذاهب والفرق",
                "الباب الرابع: كشاف الكتب والمصنفات",
                "الباب الخامس: كشاف القواعد والضوابط الأصولية والفقهية",
                "الباب السادس: الفهرس التفصيلي",
            ]
            for req in required_bms:
                if req not in bm_joined:
                    errors.append(f"Index volume missing bookmark: {req}")

        vol_summary.append({
            "vol": v["vol"],
            "title": v["title"],
            "range": "الكشافات الستة" if v.get("is_index_volume") else f"[{v['issue_start']}]–[{v['issue_end']}]",
            "pages": n_pg,
            "mb": sz_mb,
            "bookmarks": len(toc),
        })
        doc.close()

    missing_issues = sorted(set(range(1, 811)) - found_issue_bookmarks)
    if missing_issues:
        errors.append(f"Missing {len(missing_issues)} issue bookmarks in PDFs (first 10: {missing_issues[:10]})")
    if not found_intro_bm:
        errors.append("Missing intro bookmark in PDFs")
    if not found_outro_bm:
        errors.append("Missing outro bookmark in PDFs")
    if meta_legacy_hits:
        errors.append(f"Legacy counter hits in PDF metadata/covers/TOCs: {meta_legacy_hits[:10]}")

    return len(errors) == 0, {
        "volumes_count": len(vols),
        "total_pages": total_pages,
        "total_mb": round(total_mb, 2),
        "issue_bookmarks_found": f"{len(found_issue_bookmarks)}/810",
        "intro_bookmark": found_intro_bm,
        "outro_bookmark": found_outro_bm,
        "meta_legacy_hits": len(meta_legacy_hits),
        "volumes": vol_summary,
        "errors": errors,
    }


def main() -> int:
    gates = [
        ("Gate 1: Shuruh Nine Zero-Loss & {{FN:n}} Parity", gate1_shuruh_zero_loss),
        ("Gate 2: Tatawwur Zero-Loss & Zero X.Y Cross-Refs", gate2_tatawwur_zero_loss),
        ("Gate 3: 1-to-1 Bijection [1]–[810] + Intro/Outro", gate3_bijection_1_to_810),
        ("Gate 4: UI, HTML & JS Cleanliness", gate4_ui_cleanliness),
        ("Gate 5: Playwright Headless E2E Smoke Test", gate5_playwright_e2e),
        ("Gate 6: PyMuPDF Audit of Rebuilt tatawwur_pdf/ & 6 Indexes", gate6_pdf_audit),
    ]

    all_pass = True
    report = {}
    for name, fn in gates:
        ok, info = fn()
        status = "PASS" if ok else "FAIL"
        if not ok:
            all_pass = False
        report[name] = {"status": status, "details": info}
        print(f"[{status}] {name}")
        for k, v in info.items():
            if k == "volumes":
                continue
            print(f"    {k}: {v}")

    out_path = AUDIT_DIR / "phase2_verification_report.json"
    out_path.write_text(json.dumps({"overall": "PASS" if all_pass else "FAIL", "gates": report}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nOVERALL PHASE 2 VERIFICATION: {'PASS (6/6 GATES)' if all_pass else 'FAIL'}")
    print(f"Report saved to: {out_path}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
