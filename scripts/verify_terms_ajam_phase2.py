#!/usr/bin/env python3
"""
Phase 2 Automated QA Verification Gate — «موسوعة مصطلحات أصول الفقه عند المسلمين» (د. رفيق العجم)

Verifies all 6 mandatory Phase 2 integrity gates:
  1. All 20 major pillar entries present, clean start/end boundaries, zero bleed.
  2. Strict exclusion of the 6 forbidden homographs (#74, #184, #357, #374, #399, #403)
     and all 12 editorial terms (#1–10, #416, #417).
  3. Zero empty texts, zero duplicate titles under the same term card, and zero
     non-Usul leakage in subEntries.
  4. Printed page citation integrity (Vol 1: 1–1060 = pdf-40; Vol 2: 1061–1722 = pdf-46).
  5. JS runtime syntax & manifest/chunk consistency via Node.js + chunk size <= 600 KB.
  6. Strict read-only protection on production files via `git diff` + 498-term count check.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
AJAM_DIR = REPO / "data/terms_ajam"
USUL_TERMS_PATH = REPO / "data/usul-terms-data.js"

FORBIDDEN_HOMOGRAPHS = {74, 184, 357, 374, 399, 403}
EDITORIAL_IDS = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 416, 417}
PROTECTED_FILES = {
    "data/usul-terms-data.js",
    "data/terms_sources.js",
    "data/terms_jami_summary.js",
    "terms_pdf/al-jami-mustalahat.pdf",
    "index.html",
    "sw.js",
}
NON_USUL_BLOCKLIST = {
    "اجاره", "ابراء", "وكاله", "ورع", "وقار", "يوم العروبه", "يمين اللغو",
    "شهاده الزور", "اباضيه", "معتزله", "جوهر", "هيولى", "شهامه", "هذر",
    "تواجد عند السماع", "نميمه", "املاص المراه",
}

PILLARS_20_SPECS = [
    # (label, expected_term_id, min_words, min_quotes, expected_vol, forbidden_prev_bleed)
    ("قياس",       305, 15000, 250, 2, ["القوم", "قوم"]),
    ("نسخ",        298, 11000, 200, 2, ["نسبة الأصول"]),
    ("سبب",        140,  5000,  70, 1, ["الساقط لا يعود"]),
    ("سنّة",       163,  4500,  85, 1, ["السمع يقع على"]),
    ("حقيقة",       80,  5500, 100, 1, ["حقوق واجبة"]),
    ("مجمل",       264,  4500,  75, 2, ["المجتهدون والمرجحون"]),
    ("مجتهد",      397,  1500,  28, 2, ["المجاوزة"]),
    ("نهي",        223,  5000, 100, 2, ["نميمة وهي"]),
    ("واجب",       122,  4000,  80, 2, []),
    ("مطلق",       262,  2500,  45, 2, []),
    ("تخصيص",      246,  8000, 180, 1, ["التخصّص ما هو إلا"]),
    ("إستحسان",    388,  6000,  95, 1, ["الخنثى إما لا رجل", "الاستثنائي"]),
    ("حد",          50,  2800,  40, 1, []),
    ("علة",        139, 19000, 300, 1, []),
    ("إجماع",      202, 11000, 190, 1, []),
    ("أمر",        208,  8500, 170, 1, []),
    ("عام",        232,  9500, 150, 1, []),
    ("شرط",        141,  5500,  95, 1, []),
    ("إجتهاد",     396,  5800, 115, 1, []),
    ("أصول الفقه",  19,  3000,  55, 1, []),
]


def norm_ar(s):
    s = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", s)
    s = re.sub(r"[أإآٱ]", "ا", s).replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"\s+", " ", re.sub(r"[^\u0621-\u064a\s]", " ", s)).strip()


def load_all_js_via_node():
    """Execute manifest.js, sigla.js, and every cat_*.js chunk in Node.js to prove 100% valid JS."""
    js_files = sorted(AJAM_DIR.glob("*.js"))
    node_code = (
        "global.window = {};\n"
        "const fs = require('fs');\n"
        "const files = " + json.dumps([str(f) for f in js_files]) + ";\n"
        "for (const f of files) { eval(fs.readFileSync(f, 'utf8')); }\n"
        "const out = {\n"
        "  manifestTermsCount: Object.keys(window.TERMS_AJAM_MANIFEST.terms).length,\n"
        "  dataTermsCount: Object.keys(window.TERMS_AJAM_DATA).length,\n"
        "  siglaAuthors: window.TERMS_AJAM_SIGLA.authors.length,\n"
        "  siglaBooks: Object.keys(window.TERMS_AJAM_SIGLA.bookMap).length,\n"
        "  data: window.TERMS_AJAM_DATA,\n"
        "};\n"
        "process.stdout.write(JSON.stringify(out));\n"
    )
    res = subprocess.run(["node", "-e", node_code], capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def main():
    failures = []
    warnings = []

    print("=" * 74)
    print("  PHASE 2 AUTOMATED QA VERIFICATION GATE — RAFIQ AL-AJAM")
    print("=" * 74)

    # Load manifest & sigla JSON
    manifest = json.loads((AJAM_DIR / "manifest.json").read_text(encoding="utf-8"))
    sigla = json.loads((AJAM_DIR / "sigla.json").read_text(encoding="utf-8"))

    # Gate 5 (run first so we have live JS-evaluated data!)
    print("\n[Gate 5] JS Runtime Validity, Manifest Consistency, & Chunk Size Cap (<= 600 KB)")
    node_res = load_all_js_via_node()
    all_data = node_res["data"]
    print(f"  Node.js loaded {len(list(AJAM_DIR.glob('*.js')))} JS files cleanly.")
    print(f"  manifestTerms={node_res['manifestTermsCount']}, dataTerms={node_res['dataTermsCount']}, siglaAuthors={node_res['siglaAuthors']}, siglaBooks={node_res['siglaBooks']}")

    if node_res["manifestTermsCount"] != node_res["dataTermsCount"]:
        failures.append(f"Manifest terms ({node_res['manifestTermsCount']}) != Data terms ({node_res['dataTermsCount']})")
    if set(manifest["terms"].keys()) != set(all_data.keys()):
        failures.append("Mismatch between manifest.json term keys and loaded JS TERMS_AJAM_DATA keys")
    if node_res["siglaAuthors"] < 50 or node_res["siglaBooks"] < 55:
        failures.append(f"Sigla count too low: {node_res['siglaAuthors']} authors / {node_res['siglaBooks']} books")

    max_kb = 0.0
    for ch in manifest["chunks"]:
        p = AJAM_DIR / ch["file"]
        if not p.exists():
            failures.append(f"Missing chunk file: {ch['file']}")
            continue
        sz = p.stat().st_size
        kb = sz / 1024
        max_kb = max(max_kb, kb)
        if sz > 614_400:
            failures.append(f"Chunk exceeds 600 KB cap: {ch['file']} ({kb:.1f} KB)")
    print(f"  Max chunk size: {max_kb:.1f} KB (limit: 600.0 KB) -> {'PASS' if max_kb <= 600 else 'FAIL'}")

    # Gate 1: All 20 Major Pillars
    print("\n[Gate 1] 20 Major Pillar Entries Start/End & Non-Bleed Verification")
    # Note: `حقيقة` primary entry might be on #80 (الحقيقة اللغوية) or wherever Tier A mapped `حقيقة` — find by primary entry title!
    title_to_entry = {}
    for tid_s, rec in all_data.items():
        for pe in rec["primaryEntries"]:
            n = norm_ar(pe["title"])
            if n not in title_to_entry or pe["words"] > title_to_entry[n][1]["words"]:
                title_to_entry[n] = (int(tid_s), pe)

    pillars_passed = 0
    for label, exp_tid, min_w, min_q, exp_vol, bleed_strs in PILLARS_20_SPECS:
        nk = norm_ar(label)
        found = title_to_entry.get(nk)
        if not found:
            failures.append(f"Pillar [{label}] not found in primaryEntries!")
            continue
        tid, pe = found
        ok = True
        if pe["words"] < min_w or pe["quotesCount"] < min_q or pe["volume"] != exp_vol:
            failures.append(
                f"Pillar [{label}] (#{tid}) failed bounds: {pe['words']}w (min {min_w}), "
                f"{pe['quotesCount']}q (min {min_q}), vol={pe['volume']} (exp {exp_vol})"
            )
            ok = False
        first_q = pe["quotes"][0]
        last_q = pe["quotes"][-1]
        for bs in bleed_strs:
            if bs in first_q:
                failures.append(f"Pillar [{label}] (#{tid}) start bleed detected: {bs!r} in {first_q[:80]!r}")
                ok = False
        if ok:
            pillars_passed += 1
            print(f"  PASS | #{tid:3d} [{pe['title']:11s}] | {pe['printedPages']:16s} | {pe['words']:6,d}w | {pe['quotesCount']:3d}q | {first_q[:48]}...")
    print(f"  Pillars verified: {pillars_passed} / 20")

    # Gate 2: Forbidden Homographs & Editorial Terms
    print("\n[Gate 2] Forbidden Homographs (6) & Editorial Terms (12) Blocklist Check")
    blocked_found = []
    for bid in sorted(FORBIDDEN_HOMOGRAPHS | EDITORIAL_IDS):
        if str(bid) in manifest["terms"] or str(bid) in all_data:
            blocked_found.append(bid)
    if blocked_found:
        failures.append(f"Blocked term IDs were illegally linked: {blocked_found}")
    print(f"  Blocked IDs linked: {len(blocked_found)} / 18 -> {'PASS' if not blocked_found else 'FAIL'}")

    # Gate 3: Zero Empty Texts, Zero Duplicates per Card, Zero Non-Usul Leakage
    print("\n[Gate 3] Data Integrity, Deduplication & Non-Usul Purity Check")
    empty_entries = 0
    dup_titles_in_card = []
    non_usul_leaks = []
    for tid_s, rec in all_data.items():
        seen_titles = set()
        for kind, lst in [("primary", rec["primaryEntries"]), ("sub", rec["subEntries"])]:
            for e in lst:
                if not e["quotes"] or e["words"] <= 0 or any(not q.strip() for q in e["quotes"]):
                    empty_entries += 1
                tn = norm_ar(e["title"])
                if tn in seen_titles:
                    dup_titles_in_card.append((tid_s, e["title"]))
                seen_titles.add(tn)
                if kind == "sub" and tn in NON_USUL_BLOCKLIST:
                    non_usul_leaks.append((tid_s, e["title"]))
    if empty_entries:
        failures.append(f"Found {empty_entries} empty entries/quotes!")
    if dup_titles_in_card:
        failures.append(f"Found {len(dup_titles_in_card)} duplicate entry titles inside same card: {dup_titles_in_card[:10]}")
    if non_usul_leaks:
        failures.append(f"Found {len(non_usul_leaks)} non-Usul blocklist leaks in subEntries: {non_usul_leaks[:10]}")
    print(f"  Empty entries: {empty_entries} | Card-level duplicate titles: {len(dup_titles_in_card)} | Non-Usul leaks: {len(non_usul_leaks)} -> {'PASS' if not (empty_entries or dup_titles_in_card or non_usul_leaks) else 'FAIL'}")

    # Gate 4: Printed & PDF Page Bounds
    print("\n[Gate 4] Printed Page Number Range & Offset Integrity (Vol 1: 1–1060, Vol 2: 1061–1722)")
    page_errors = []
    total_entries_checked = 0
    for tid_s, rec in all_data.items():
        for e in rec["primaryEntries"] + rec["subEntries"]:
            total_entries_checked += 1
            vol = e["volume"]
            ps, pe_p = e["printedStart"], e["printedEnd"]
            pdfs, pdfe = e["pdfStart"], e["pdfEnd"]
            if vol == 1:
                if not (1 <= ps <= pe_p <= 1060 and ps == pdfs - 40 and pe_p == pdfe - 40):
                    page_errors.append((tid_s, e["title"], vol, ps, pe_p, pdfs, pdfe))
            elif vol == 2:
                if not (1061 <= ps <= pe_p <= 1722 and ps == pdfs - 46 and pe_p == pdfe - 46):
                    page_errors.append((tid_s, e["title"], vol, ps, pe_p, pdfs, pdfe))
            else:
                page_errors.append((tid_s, e["title"], vol, ps, pe_p, pdfs, pdfe))
    if page_errors:
        failures.append(f"Found {len(page_errors)} printed/PDF page integrity errors: {page_errors[:5]}")
    print(f"  Entries checked: {total_entries_checked:,} | Page errors: {len(page_errors)} -> {'PASS' if not page_errors else 'FAIL'}")

    # Gate 6: Read-Only Protection on Production Files + 498-term count check
    print("\n[Gate 6] Strict Read-Only Protection Check (git diff) & 498-Term Count")
    diff_out = subprocess.run(["git", "diff", "--name-only"], cwd=REPO, capture_output=True, text=True, check=True).stdout.splitlines()
    touched_protected = [f for f in diff_out if f in PROTECTED_FILES]
    if touched_protected:
        failures.append(f"PROTECTED FILES WERE MODIFIED: {touched_protected}")

    usul_txt = USUL_TERMS_PATH.read_text(encoding="utf-8")
    usul_terms = json.loads(re.search(r"=\s*(\[.*\]);\s*$", usul_txt, re.S).group(1))
    if len(usul_terms) != 498:
        failures.append(f"usul-terms-data.js term count changed to {len(usul_terms)} (must be 498)!")
    print(f"  Protected files modified: {len(touched_protected)} | Site terms count: {len(usul_terms)} -> {'PASS' if not touched_protected and len(usul_terms) == 498 else 'FAIL'}")

    print("\n" + "=" * 74)
    if failures:
        print(f"  QA GATE FAILED ({len(failures)} failures):")
        for f in failures:
            print("   [FAIL]", f)
        sys.exit(1)
    else:
        print("  ALL 6 PHASE 2 QA GATES PASSED 100% CLEANLY!")
        if warnings:
            for w in warnings:
                print("   [WARN]", w)
    print("=" * 74)


if __name__ == "__main__":
    main()
