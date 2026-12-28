#!/usr/bin/env python3
"""
7-Gate Verification Suite for the Mutairi 810 1-to-1 Restructuring.

Usage:
  python3 scripts/verify_mutairi_810_migration.py --batch 1
  python3 scripts/verify_mutairi_810_migration.py --all
  python3 scripts/verify_mutairi_810_migration.py --all --strict-ui-pdf
"""

from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from build_mutairi_810 import (  # noqa: E402
    AUDIT_DIR,
    BATCHES,
    LINK_MAP_JSON,
    MUTAIRI_JSON,
    OUT_BUNDLES_DIR,
    OUT_ISSUES_DIR,
    OUT_ROOT,
    STAGE2_DIR,
    delimiters_balanced,
    extract_branch_tag,
    extract_lemmas,
    flatten_sub_items,
    full_mutairi_matn,
    normalize_ar,
    sha256_norm,
)

LEGACY_KEYS = {
    "parent_id", "parentId", "sub_id", "subId", "stage1Ref", "wave_id", "waveId",
    "activeParentIssues", "activeSubIssues", "totalParentIssues", "totalSubIssues",
    "completedParentIssues", "completedSubIssues", "mergedSubIssuesCount", "mergedInto",
}
LEGACY_NUM_RX = re.compile(r"(?<!\d)(491|575|576|135|150)(?!\d)")
LEGACY_XREF_RX = re.compile(r"(?:المسألة|الجزئية)\s*\(?\d{1,3}\.\d{1,2}\)?")
RAW_LATEX_RX = re.compile(r"\\(?:textbf|textit|section|subsection|begin|end|emph|footnote|clearpage)\b")
RAW_HTML_RX = re.compile(r"<(?:div|span|p|br|b|i|strong|em|h[1-6]|ul|ol|li)\b[^>]*>", re.I)
DUP_PUNCT_RX = re.compile(r"(?:،،|؛؛|\?\?|؟؟|(?<!\.)\.\.(?!\.))")


def walk_strings(obj, path=""):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_strings(v, f"{path}[{i}]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_strings(v, f"{path}.{k}" if path else k)


def walk_keys(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}" if path else k
            yield p, k
            yield from walk_keys(v, p)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_keys(v, f"{path}[{i}]")


def load_target_doc(key) -> dict:
    if key == "intro":
        return json.loads((OUT_ROOT / "intro.json").read_text(encoding="utf-8"))
    if key == "outro":
        return json.loads((OUT_ROOT / "outro.json").read_text(encoding="utf-8"))
    return json.loads((OUT_ISSUES_DIR / f"issue_{int(key):03d}.json").read_text(encoding="utf-8"))


def verify_scope(batch_num: int | None, strict_ui_pdf: bool = False) -> dict:
    mutairi = json.loads(MUTAIRI_JSON.read_text(encoding="utf-8"))
    link_map = json.loads(LINK_MAP_JSON.read_text(encoding="utf-8"))
    mutairi_by_num = {it["issue_number"]: it for it in mutairi["issues"]}

    stage2_subs = {}
    for p in sorted(glob.glob(str(STAGE2_DIR / "issue_*.json"))):
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        for s in d["subIssues"]:
            stage2_subs[s["id"]] = s

    if batch_num is not None:
        _, lo, hi = BATCHES[batch_num - 1]
        issue_range = list(range(lo, hi + 1))
        check_intro = batch_num == 1
        check_outro = batch_num == 12
        scope_links = [
            lk for lk in link_map["sub_issue_links"]
            if any(lo <= n <= hi for n in lk.get("mutairi_issue_numbers", []))
            or (check_intro and "intro" in lk.get("mutairi_special_sections", []))
            or (check_outro and "outro" in lk.get("mutairi_special_sections", []))
        ]
    else:
        issue_range = list(range(1, 811))
        check_intro = True
        check_outro = True
        scope_links = link_map["sub_issue_links"]

    report = {"scope": f"batch_{batch_num:02d}" if batch_num else "all_810", "gates": {}}

    # =========================================================================
    # GATE 1: Zero-Loss Atomic Verification (Direct check against target files!)
    # =========================================================================
    g1_errors = []
    g1_totals = Counter()
    g1_verified = Counter()

    # Preload target normalized text pools for fast exact verification
    target_docs: dict = {}
    if check_intro and (OUT_ROOT / "intro.json").exists():
        target_docs["intro"] = load_target_doc("intro")
    if check_outro and (OUT_ROOT / "outro.json").exists():
        target_docs["outro"] = load_target_doc("outro")
    for n in issue_range:
        p = OUT_ISSUES_DIR / f"issue_{n:03d}.json"
        if p.exists():
            target_docs[n] = json.loads(p.read_text(encoding="utf-8"))

    # Pre-index normalized strings per target doc
    target_pools = {}
    for tk, doc in target_docs.items():
        el = doc["elements"]
        fs = el["fakk_wa_surah"]
        target_pools[tk] = {
            "fakk_full": normalize_ar(fs.get("fakk_al_ibarah", "")),
            "tahrir_full": normalize_ar(fs.get("tahrir_mahall_al_niza", "")),
            "amthilah": {sha256_norm(a.get("title", "") + a.get("detail", "")) for a in fs.get("amthilah", [])},
            "aqwal": {sha256_norm(q.get("title", "") + q.get("position", "")) for q in el["aqwal_al_ulama"].get("aqwal", [])},
            "proofs": {sha256_norm(pr.get("proof_title", "") + pr.get("proof_statement", "")) for g in el.get("adillah_wa_munaqashah", []) for pr in g.get("proofs", [])},
            "reasons": {sha256_norm(r.get("title", "") + r.get("detail", "")) for r in el["sabab_al_khilaf"].get("reasons", [])},
            "fruits": {sha256_norm(fr.get("title", "") + fr.get("detail", "")) for fr in el["thamarat_al_khilaf"].get("fruits", [])},
            "quyud": {sha256_norm(qu.get("title", "") + qu.get("detail", "")) for qu in el.get("quyud_wa_shurut", [])},
            "citations": {
                (c.get("bookKey", ""), str(c.get("vol", "")), normalize_ar(str(c.get("pages", ""))))
                for c in doc.get("documentation", {}).get("citations", [])
            },
        }

    # Build sanitized reference replacer so rewritten X.Y prose refs still match!
    sub_to_lbl = {}
    for lk in link_map["sub_issue_links"]:
        nums = sorted(lk.get("mutairi_issue_numbers", []))
        if nums:
            if len(nums) == 1:
                sub_to_lbl[lk["sub_id"]] = f"[{nums[0]}]"
            elif nums == list(range(nums[0], nums[-1] + 1)):
                sub_to_lbl[lk["sub_id"]] = f"[{nums[0]}]–[{nums[-1]}]"
            else:
                sub_to_lbl[lk["sub_id"]] = "، ".join(f"[{n}]" for n in nums)

    def sanitize_str(s: str) -> str:
        return re.sub(
            r"(المسألة|الجزئية)\s*(?:\((\d{1,3}\.\d{1,2})\)|(\d{1,3}\.\d{1,2}))",
            lambda m: f"المسألة {sub_to_lbl[m.group(2) or m.group(3)]}" if (m.group(2) or m.group(3)) in sub_to_lbl else m.group(0),
            s or "",
        )

    for lk in scope_links:
        sid = lk["sub_id"]
        tkeys = list(lk.get("mutairi_issue_numbers", [])) + list(lk.get("mutairi_special_sections", []))
        s2 = stage2_subs[sid]
        el = s2["elements"]
        fs = el["fakk_wa_surah"]

        combined_fakk_pool = " ".join(target_pools[tk]["fakk_full"] for tk in tkeys if tk in target_pools)
        combined_tahrir_pool = " ".join(target_pools[tk]["tahrir_full"] for tk in tkeys if tk in target_pools)

        # 1. fakk_paras
        for pidx, para in enumerate([p.strip() for p in fs.get("fakk_al_ibarah", "").split("\n") if p.strip()]):
            g1_totals["fakk_paras"] += 1
            np = normalize_ar(sanitize_str(para))
            # Either whole para is in one target, or its word chunks (>=5 words) are all covered across targets
            if any(np in target_pools[tk]["fakk_full"] for tk in tkeys if tk in target_pools):
                g1_verified["fakk_paras"] += 1
            else:
                # Verify 100% of every sentence/clause of the sliced paragraph exists verbatim in targets
                clauses = [normalize_ar(c) for c in re.split(r"[.؛:،]", sanitize_str(para)) if normalize_ar(c)]
                ok = bool(clauses) and all(c in combined_fakk_pool for c in clauses)
                if ok:
                    g1_verified["fakk_paras"] += 1
                else:
                    g1_errors.append(f"MISSING fakk_para {sid}[{pidx}] in targets {tkeys}: {para[:70]}")

        # 2. tahrir
        tahrir = (fs.get("tahrir_mahall_al_niza") or "").strip()
        if tahrir:
            g1_totals["tahrir"] += 1
            t_lines = [ln.strip() for ln in tahrir.split("\n") if ln.strip()]
            ok = all(normalize_ar(sanitize_str(ln)) in combined_tahrir_pool for ln in t_lines)
            if ok:
                g1_verified["tahrir"] += 1
            else:
                g1_errors.append(f"MISSING tahrir {sid} in targets {tkeys}")

        # 3. amthilah
        for i, a in enumerate(fs.get("amthilah", [])):
            g1_totals["amthilah"] += 1
            h = sha256_norm(sanitize_str(a.get("title", "")) + sanitize_str(a.get("detail", "")))
            if any(h in target_pools[tk]["amthilah"] for tk in tkeys if tk in target_pools):
                g1_verified["amthilah"] += 1
            else:
                g1_errors.append(f"MISSING mithal {sid}[{i}] in targets {tkeys}")

        # 4. aqwal
        for i, q in enumerate(el["aqwal_al_ulama"].get("aqwal", [])):
            g1_totals["aqwal"] += 1
            h = sha256_norm(sanitize_str(q.get("title", "")) + sanitize_str(q.get("position", "")))
            if any(h in target_pools[tk]["aqwal"] for tk in tkeys if tk in target_pools):
                g1_verified["aqwal"] += 1
            else:
                g1_errors.append(f"MISSING qawl {sid}[{i}] in targets {tkeys}")

        # 5. proofs
        for gi, g in enumerate(el.get("adillah_wa_munaqashah", [])):
            for pi, pr in enumerate(g.get("proofs", [])):
                g1_totals["proofs"] += 1
                h = sha256_norm(sanitize_str(pr.get("proof_title", "")) + sanitize_str(pr.get("proof_statement", "")))
                if any(h in target_pools[tk]["proofs"] for tk in tkeys if tk in target_pools):
                    g1_verified["proofs"] += 1
                else:
                    g1_errors.append(f"MISSING proof {sid}[{gi}.{pi}] in targets {tkeys}")

        # 6. reasons
        for i, r in enumerate(el["sabab_al_khilaf"].get("reasons", [])):
            g1_totals["reasons"] += 1
            # Note: branch prefix `[في الفرع X]` may have been stripped or renumbered; compare stripped title + detail!
            _, _, r_rest = extract_branch_tag(sanitize_str(r.get("title", "")))
            r_det = sanitize_str(r.get("detail", ""))
            found = False
            for tk in tkeys:
                if tk not in target_docs:
                    continue
                for tr in target_docs[tk]["elements"]["sabab_al_khilaf"].get("reasons", []):
                    _, _, tr_rest = extract_branch_tag(tr.get("title", ""))
                    if normalize_ar(r_rest) == normalize_ar(tr_rest) and normalize_ar(r_det) == normalize_ar(tr.get("detail", "")):
                        found = True
                        break
                if found:
                    break
            if found:
                g1_verified["reasons"] += 1
            else:
                g1_errors.append(f"MISSING reason {sid}[{i}] in targets {tkeys}")

        # 7. fruits
        for i, fr in enumerate(el["thamarat_al_khilaf"].get("fruits", [])):
            g1_totals["fruits"] += 1
            _, _, f_rest = extract_branch_tag(sanitize_str(fr.get("title", "")))
            f_det = sanitize_str(fr.get("detail", ""))
            found = False
            for tk in tkeys:
                if tk not in target_docs:
                    continue
                for tfr in target_docs[tk]["elements"]["thamarat_al_khilaf"].get("fruits", []):
                    _, _, tfr_rest = extract_branch_tag(tfr.get("title", ""))
                    if normalize_ar(f_rest) == normalize_ar(tfr_rest) and normalize_ar(f_det) == normalize_ar(tfr.get("detail", "")):
                        found = True
                        break
                if found:
                    break
            if found:
                g1_verified["fruits"] += 1
            else:
                g1_errors.append(f"MISSING fruit {sid}[{i}] in targets {tkeys}")

        # 8. quyud
        for i, qu in enumerate(el.get("quyud_wa_shurut", [])):
            g1_totals["quyud"] += 1
            h = sha256_norm(sanitize_str(qu.get("title", "")) + sanitize_str(qu.get("detail", "")))
            if any(h in target_pools[tk]["quyud"] for tk in tkeys if tk in target_pools):
                g1_verified["quyud"] += 1
            else:
                g1_errors.append(f"MISSING qayd {sid}[{i}] in targets {tkeys}")

        # 9. citations
        for i, c in enumerate(s2["documentation"].get("citations", [])):
            g1_totals["citations"] += 1
            ckey = (c.get("bookKey", ""), str(c.get("vol", "")), normalize_ar(str(c.get("pages", ""))))
            if any(ckey in target_pools[tk]["citations"] for tk in tkeys if tk in target_pools):
                g1_verified["citations"] += 1
            else:
                g1_errors.append(f"MISSING citation {sid}[{i}] {ckey} in targets {tkeys}")

    report["gates"]["gate1_zero_loss"] = {
        "passed": len(g1_errors) == 0,
        "totals": dict(g1_totals),
        "verified": dict(g1_verified),
        "error_count": len(g1_errors),
        "sample_errors": g1_errors[:15],
    }

    # =========================================================================
    # GATE 2: Strict 1..810 Bijection & Exact Ibn al-Najjar Taxonomy Match
    # =========================================================================
    g2_errors = []
    expected_unlinked = {u["issue_number"] for u in link_map["unlinked_mutairi_issues"]}
    sub_items_verified = 0

    if check_intro and "intro" not in target_docs:
        g2_errors.append("Missing intro.json")
    if check_outro and "outro" not in target_docs:
        g2_errors.append("Missing outro.json")

    for n in issue_range:
        if n not in target_docs:
            g2_errors.append(f"Missing issue_{n:03d}.json")
            continue
        doc = target_docs[n]
        ref = mutairi_by_num[n]
        for fld in ("issue_number", "book_or_bab", "chapter_or_fasl", "title", "mutairi_marginal_title", "matn_text", "printed_pages"):
            if doc.get(fld) != ref.get(fld):
                g2_errors.append(f"Issue [{n}] mismatch on `{fld}`")
        if doc.get("sub_items") != ref.get("sub_items"):
            g2_errors.append(f"Issue [{n}] mismatch on `sub_items`")
        else:
            sub_items_verified += len(flatten_sub_items(doc.get("sub_items", [])))
        if n in expected_unlinked:
            if doc.get("sharh_status") != "pending_sharh" or doc.get("sharh_status_label") != "بانتظار استكمال الشرح":
                g2_errors.append(f"Unlinked issue [{n}] not properly tagged pending_sharh")
        else:
            if doc.get("sharh_status") not in ("complete", "partial_branches"):
                g2_errors.append(f"Linked issue [{n}] unexpected status {doc.get('sharh_status')}")

    report["gates"]["gate2_bijection_taxonomy"] = {
        "passed": len(g2_errors) == 0,
        "issues_checked": len(issue_range),
        "sub_items_verified": sub_items_verified,
        "error_count": len(g2_errors),
        "sample_errors": g2_errors[:15],
    }

    # =========================================================================
    # GATE 3: Coverage & Semantic Boundary Check (Zero empty explained issues)
    # =========================================================================
    g3_errors = []
    g3_warnings = []
    for n in issue_range:
        if n not in target_docs:
            continue
        doc = target_docs[n]
        if doc["sharh_status"] == "pending_sharh":
            continue
        fakk = (doc["elements"]["fakk_wa_surah"].get("fakk_al_ibarah") or "").strip()
        if not fakk:
            g3_errors.append(f"Issue [{n}] ({doc['title'][:45]}) has EMPTY fakk_al_ibarah!")
        # Check for unique sibling lemma bleed (informational warning if found)
        my_matn = normalize_ar(full_mutairi_matn(mutairi_by_num[n]))
        for lem in extract_lemmas(fakk):
            ln = normalize_ar(lem)
            if len(ln.split()) >= 3 and ln not in my_matn:
                for adj in (n - 1, n + 1):
                    if adj in mutairi_by_num and ln in normalize_ar(full_mutairi_matn(mutairi_by_num[adj])):
                        g3_warnings.append(f"Issue [{n}] quotes «{lem[:40]}» matching neighbor [{adj}]")
                        break

    report["gates"]["gate3_boundaries"] = {
        "passed": len(g3_errors) == 0,
        "error_count": len(g3_errors),
        "warning_count": len(g3_warnings),
        "sample_errors": g3_errors[:15],
        "sample_warnings": g3_warnings[:15],
    }

    # =========================================================================
    # GATE 4: Strict Scholarly & Audit Invariants (adillah, muatamad, delimiters)
    # =========================================================================
    g4_errors = []
    for tk, doc in target_docs.items():
        if doc.get("sharh_status") == "pending_sharh":
            continue
        el = doc["elements"]
        aq_list = (el.get("aqwal_al_ulama") or {}).get("aqwal") or []
        ad_list = el.get("adillah_wa_munaqashah") or []

        # Branch checks
        ords = sorted({extract_branch_tag(q.get("label", ""))[0] for q in aq_list if extract_branch_tag(q.get("label", ""))[0] is not None})
        if ords:
            for o_i in ords:
                b_aq = [q for q in aq_list if extract_branch_tag(q.get("label", ""))[0] == o_i]
                b_ad = [g for g in ad_list if extract_branch_tag(g.get("opinion_label", ""))[0] == o_i]
                if not b_aq:
                    g4_errors.append(f"[{tk}] branch {o_i}: missing aqwal")
                if not b_ad:
                    g4_errors.append(f"[{tk}] branch {o_i}: missing adillah")
                if b_aq and not any(bool(q.get("is_muatamad")) for q in b_aq):
                    g4_errors.append(f"[{tk}] branch {o_i}: missing is_muatamad")
                for g in b_ad:
                    if "في المتفق عليه" in (g.get("opinion_label") or ""):
                        g4_errors.append(f"[{tk}] branch {o_i}: agreed adillah leaked into disputed branch")
        else:
            if aq_list and not ad_list:
                g4_errors.append(f"[{tk}]: aqwal without adillah")
            if aq_list and not any(bool(q.get("is_muatamad")) for q in aq_list):
                g4_errors.append(f"[{tk}]: aqwal without is_muatamad")

        # String invariants
        for fpath, txt in walk_strings(el):
            if not txt:
                continue
            if fpath != "fakk_wa_surah.matn" and not delimiters_balanced(txt):
                g4_errors.append(f"[{tk}] {fpath}: unbalanced delimiters: {txt[:70]}")
            if RAW_LATEX_RX.search(txt) or RAW_HTML_RX.search(txt):
                g4_errors.append(f"[{tk}] {fpath}: raw markup leak")
            if DUP_PUNCT_RX.search(txt):
                g4_errors.append(f"[{tk}] {fpath}: duplicate punctuation")
            if LEGACY_XREF_RX.search(txt):
                g4_errors.append(f"[{tk}] {fpath}: legacy X.Y crossref: {LEGACY_XREF_RX.search(txt).group(0)}")

    report["gates"]["gate4_scholarly_audit"] = {
        "passed": len(g4_errors) == 0,
        "error_count": len(g4_errors),
        "sample_errors": g4_errors[:15],
    }

    # =========================================================================
    # GATE 5: Data Cleanliness — ZERO Legacy Keys or Numbers in data/mutairi_810/
    # =========================================================================
    g5_errors = []
    for tk, doc in target_docs.items():
        for kpath, kname in walk_keys(doc):
            if kname in LEGACY_KEYS:
                g5_errors.append(f"[{tk}] legacy key `{kpath}`")
        # Scan prose (excluding documentation.citations and issue_number itself) for legacy counters
        for fpath, txt in walk_strings(doc["elements"]):
            for m in LEGACY_NUM_RX.finditer(txt):
                # Allow legitimate Quranic verse ref like `[الأنعام: 150]` or Mutairi issue ref `[150]`
                ctx = txt[max(0, m.start() - 25):m.end() + 10]
                if re.search(r"\[[^\]]*:\s*" + m.group(1) + r"\s*\]", ctx) or f"[{m.group(1)}]" in ctx:
                    continue
                g5_errors.append(f"[{tk}] {fpath}: unexpected legacy number {m.group(1)} in `{ctx}`")

    if batch_num is None:
        # Also verify manifest & bundles exist and contain zero legacy keys
        mf_path = OUT_ROOT / "books_manifest.json"
        if not mf_path.exists():
            g5_errors.append("Missing data/mutairi_810/books_manifest.json")
        else:
            mf = json.loads(mf_path.read_text(encoding="utf-8"))
            for kpath, kname in walk_keys(mf):
                if kname in LEGACY_KEYS:
                    g5_errors.append(f"books_manifest.json legacy key `{kpath}`")
            if mf.get("total_issues") != 810 or mf.get("total_books") != 12:
                g5_errors.append("books_manifest.json wrong total_issues/total_books")
        for bi in range(1, 13):
            if not (OUT_BUNDLES_DIR / f"book_{bi:02d}.js").exists():
                g5_errors.append(f"Missing bundles/book_{bi:02d}.js")
        if not (OUT_BUNDLES_DIR / "manifest.js").exists():
            g5_errors.append("Missing bundles/manifest.js")
        if not (AUDIT_DIR / "provenance_ledger.json").exists():
            g5_errors.append("Missing scripts/migration_audit/provenance_ledger.json")

    report["gates"]["gate5_data_cleanliness"] = {
        "passed": len(g5_errors) == 0,
        "error_count": len(g5_errors),
        "sample_errors": g5_errors[:15],
    }

    # =========================================================================
    # GATE 6: UI (index.html + data/mutairi-810-sharh-ui.js) Strict Audit
    # =========================================================================
    import subprocess, tempfile
    html_txt = (REPO_ROOT / "index.html").read_text(encoding="utf-8")
    ui_js_path = REPO_ROOT / "data" / "mutairi-810-sharh-ui.js"
    ui_js_txt = ui_js_path.read_text(encoding="utf-8") if ui_js_path.exists() else ""

    g6_errors = []
    uses_mutairi_bundles = (
        "data/mutairi_810/bundles/manifest.js" in html_txt
        and "data/mutairi-810-sharh-ui.js" in html_txt
    )
    if not uses_mutairi_bundles:
        g6_errors.append("index.html does not load data/mutairi_810/bundles/manifest.js and data/mutairi-810-sharh-ui.js")

    for forbidden_src in (
        "data/unified/bundles/manifest.js",
        "data/unified/bundles/wave",
        "data/unified/mukhtasar_mutairi_link_map.js",
    ):
        if forbidden_src in html_txt:
            g6_errors.append(f"index.html still references legacy bundle/map `{forbidden_src}`")

    # Verify all 4 status filter buttons in tab-sharh
    tab_sharh_m = re.search(r'<section[^>]*id="tab-sharh".*?</section>', html_txt, flags=re.S)
    tab_home_m = re.search(r'<section[^>]*id="tab-home".*?</section>', html_txt, flags=re.S)
    hero_m = re.search(r'<header[^>]*id="homeHeroHeader".*?</header>', html_txt, flags=re.S)
    modals_m = re.search(r"const SHARH_PRINTED_VOLUMES = \[.*?function renderFivePillarsBody", html_txt, flags=re.S)

    if not tab_sharh_m:
        g6_errors.append("Missing #tab-sharh section in index.html")
    else:
        ts = tab_sharh_m.group(0)
        for st_val, st_cnt in (("all", "810"), ("complete", "619"), ("partial_branches", "21"), ("pending_sharh", "170")):
            if f'data-sharh-status="{st_val}"' not in ts or st_cnt not in ts:
                g6_errors.append(f"Missing status filter `{st_val}` ({st_cnt}) in #tab-sharh")

    # Scan Phase-1 UI scopes for legacy ASCII & Arabic-Indic counters + unwanted 'المطيري' badge text
    ui_legacy_rx = re.compile(r"(?<!\d)(491|575|576|135|150|٤٩١|٥٧٥|٥٧٦|١٣٥|١٥٠)(?!\d)|المطيري")
    ui_scopes = {
        "homeHeroHeader": hero_m.group(0) if hero_m else "",
        "tab-home": tab_home_m.group(0) if tab_home_m else "",
        "tab-sharh": tab_sharh_m.group(0) if tab_sharh_m else "",
        "sharh_modals": modals_m.group(0) if modals_m else "",
        "mutairi-810-sharh-ui.js": ui_js_txt,
    }
    ui_legacy_hits = {}
    for scope_name, scope_txt in ui_scopes.items():
        hits = []
        for m in ui_legacy_rx.finditer(scope_txt):
            ctx = scope_txt[max(0, m.start() - 25):m.end() + 25].replace("\n", " ")
            if re.search(r"(deg|ms|px|duration-150|#[0-9A-Fa-f]{6}|data/mutairi_810)", ctx):
                continue
            hits.append(f"{m.group(0)} in `{ctx}`")
        ui_legacy_hits[scope_name] = len(hits)
        for h in hits[:5]:
            g6_errors.append(f"UI [{scope_name}] forbidden token: {h}")

    # Syntax check mutairi-810-sharh-ui.js & inline scripts in index.html
    if strict_ui_pdf:
        if not ui_js_path.exists():
            g6_errors.append("Missing data/mutairi-810-sharh-ui.js")
        else:
            r = subprocess.run(["node", "--check", str(ui_js_path)], capture_output=True, text=True)
            if r.returncode != 0:
                g6_errors.append(f"Syntax error in data/mutairi-810-sharh-ui.js: {r.stderr.strip()[:200]}")
        for idx_sc, sc in enumerate(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html_txt, flags=re.S), 1):
            if not sc.strip():
                continue
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
                tf.write(sc)
                tpath = Path(tf.name)
            r = subprocess.run(["node", "--check", str(tpath)], capture_output=True, text=True)
            tpath.unlink(missing_ok=True)
            if r.returncode != 0:
                g6_errors.append(f"Syntax error in index.html inline script #{idx_sc}: {r.stderr.strip()[:200]}")

    report["gates"]["gate6_ui_readiness"] = {
        "passed": (len(g6_errors) == 0) if strict_ui_pdf else True,
        "status": "VERIFIED" if len(g6_errors) == 0 else ("FAILED" if strict_ui_pdf else "READY_FOR_UI_UPDATE_PHASE"),
        "error_count": len(g6_errors),
        "uses_mutairi_810_bundles": uses_mutairi_bundles,
        "legacy_hits_by_ui_scope": ui_legacy_hits,
        "sample_errors": g6_errors[:15],
    }

    # =========================================================================
    # GATE 7: PDF (sharh_muwahhad_pdf/*.pdf + printed_volumes_plan.json) Strict Audit
    # =========================================================================
    g7_errors = []
    plan_mutairi_path = OUT_ROOT / "printed_volumes_plan.json"
    plan_unified_path = REPO_ROOT / "data" / "unified" / "printed_volumes_plan.json"
    pdf_dir = REPO_ROOT / "sharh_muwahhad_pdf"
    pdf_summary = {"volumes": [], "total_pages": 0, "total_bookmarks": 0, "unique_issue_bookmarks": 0}

    if not plan_mutairi_path.exists():
        g7_errors.append("Missing data/mutairi_810/printed_volumes_plan.json")
        pdf_plan = {}
    else:
        pdf_plan = json.loads(plan_mutairi_path.read_text(encoding="utf-8"))

    if not plan_unified_path.exists():
        g7_errors.append("Missing data/unified/printed_volumes_plan.json")
    else:
        up = json.loads(plan_unified_path.read_text(encoding="utf-8"))
        if up.get("schema") != "sharh_muwahhad_mutairi_810_volumes_v3":
            g7_errors.append(f"data/unified/printed_volumes_plan.json has stale schema `{up.get('schema')}`")

    if pdf_plan.get("schema") != "sharh_muwahhad_mutairi_810_volumes_v3":
        g7_errors.append(f"Invalid PDF plan schema: `{pdf_plan.get('schema')}`")
    if pdf_plan.get("total_issues") != 810:
        g7_errors.append(f"PDF plan total_issues != 810 ({pdf_plan.get('total_issues')})")

    if strict_ui_pdf and pdf_plan.get("volumes"):
        try:
            import pymupdf as fitz
        except ImportError:
            g7_errors.append("PyMuPDF (fitz) not installed for strict PDF audit")
            fitz = None

        if fitz is not None:
            ar_to_ascii = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
            seen_issue_nums = []
            has_book_intro_bm = False
            has_matn_intro_bm = False
            has_outro_bm = False
            # Legacy counter phrases forbidden in front matter, headers, TOC, and bookmarks
            legacy_counter_rx = re.compile(
                r"(?:(?<!\d)(?:491|575|576|135|150|٤٩١|٥٧٥|٥٧٦|١٣٥|١٥٠)(?!\d)\s*(?:جزئية|مسألة|فصلا?|مبحث))|"
                r"(?:(?:جزئية|مسألة|المسائل)\s*(?:رقم\s*)?\(?(?:491|575|576|135|150|٤٩١|٥٧٥|٥٧٦|١٣٥|١٥٠)\)?)|"
                r"المطيري"
            )

            for vinfo in pdf_plan["volumes"]:
                vnum = vinfo["vol"]
                pdf_path = pdf_dir / vinfo["filename"]
                if not pdf_path.exists():
                    g7_errors.append(f"Vol {vnum}: missing PDF `{pdf_path.name}`")
                    continue
                doc = fitz.open(str(pdf_path))
                pages = doc.page_count
                toc = doc.get_toc()
                pdf_summary["total_pages"] += pages
                pdf_summary["total_bookmarks"] += len(toc)

                if pages != vinfo.get("actual_pages"):
                    g7_errors.append(f"Vol {vnum}: actual_pages mismatch ({pages} != {vinfo.get('actual_pages')})")

                # Check 17 x 24 cm geometry on sample pages (first content page, middle, last)
                for p_idx in sorted({min(1, pages - 1), pages // 2, pages - 1}):
                    rect = doc[p_idx].rect
                    w_cm = rect.width * 2.54 / 72.0
                    h_cm = rect.height * 2.54 / 72.0
                    if abs(w_cm - 17.0) > 0.2 or abs(h_cm - 24.0) > 0.2:
                        g7_errors.append(f"Vol {vnum} p.{p_idx+1}: bad page size {w_cm:.2f}x{h_cm:.2f}cm (expected 17x24cm)")

                # Inspect bookmarks
                vol_issues = []
                for lvl, title, pno in toc:
                    t_norm = title.translate(ar_to_ascii)
                    if "مقدمة الكتاب" in title:
                        has_book_intro_bm = True
                    if "مقدمة المتن" in title:
                        has_matn_intro_bm = True
                    if "خاتمة الكتاب" in title:
                        has_outro_bm = True
                    m_iss = re.match(r"^\s*\[(\d{1,3})\]", t_norm)
                    if m_iss:
                        n_val = int(m_iss.group(1))
                        vol_issues.append(n_val)
                        seen_issue_nums.append(n_val)
                    if "المطيري" in title:
                        g7_errors.append(f"Vol {vnum} bookmark contains 'المطيري': {title}")

                expected_vol_issues = list(range(vinfo["issue_start"], vinfo["issue_end"] + 1))
                if vol_issues != expected_vol_issues:
                    g7_errors.append(
                        f"Vol {vnum}: bookmark issue sequence mismatch (got {len(vol_issues)} issues, "
                        f"expected {vinfo['issue_start']}..{vinfo['issue_end']})"
                    )

                # Scan front matter (pages 1..10 of Vol 1, pages 1..3 of other vols) + TOC (last 10 pages) for legacy counters
                front_limit = min(12, pages) if vnum == 1 else min(4, pages)
                scan_pages = list(range(0, front_limit)) + list(range(max(front_limit, pages - 10), pages))
                for p_idx in scan_pages:
                    ptxt = doc[p_idx].get_text("text")
                    for m in legacy_counter_rx.finditer(ptxt):
                        ctx = ptxt[max(0, m.start() - 20):m.end() + 20].replace("\n", " ")
                        # Allow literal Mutairi issue heading like "[١٣٥]" or "[١٥٠]"
                        if re.search(r"\[[١-٩٠0-9]{1,3}\]", ctx) and "المطيري" not in m.group(0):
                            continue
                        g7_errors.append(f"Vol {vnum} p.{p_idx+1}: legacy counter/badge `{m.group(0)}` in `{ctx}`")

                pdf_summary["volumes"].append({
                    "vol": vnum,
                    "filename": vinfo["filename"],
                    "pages": pages,
                    "issues": f"[{vinfo['issue_start']}]–[{vinfo['issue_end']}]",
                    "issue_count": len(vol_issues),
                    "bookmarks": len(toc),
                })
                doc.close()

            pdf_summary["unique_issue_bookmarks"] = len(set(seen_issue_nums))
            if not has_book_intro_bm:
                g7_errors.append("Missing bookmark 'مقدمة الكتاب' in Vol 1")
            if not has_matn_intro_bm:
                g7_errors.append("Missing bookmark 'مقدمة المتن' in Vol 1")
            if not has_outro_bm:
                g7_errors.append("Missing bookmark 'خاتمة الكتاب' in Vol 7")
            if seen_issue_nums != list(range(1, 811)):
                missing = sorted(set(range(1, 811)) - set(seen_issue_nums))
                g7_errors.append(f"Global PDF issue bookmark sequence != 1..810 (count={len(seen_issue_nums)}, missing={missing[:10]})")

    report["gates"]["gate7_pdf_readiness"] = {
        "passed": (len(g7_errors) == 0) if strict_ui_pdf else True,
        "status": "VERIFIED" if (len(g7_errors) == 0 and pdf_plan.get("schema") == "sharh_muwahhad_mutairi_810_volumes_v3") else ("FAILED" if strict_ui_pdf else "READY_FOR_PDF_REBUILD_PHASE"),
        "error_count": len(g7_errors),
        "pdf_plan_schema": pdf_plan.get("schema"),
        "summary": pdf_summary,
        "sample_errors": g7_errors[:15],
    }

    report["all_passed"] = all(g["passed"] for g in report["gates"].values())
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Mutairi 810 Migration across all 7 Gates")
    parser.add_argument("--batch", type=int, choices=range(1, 13))
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--strict-ui-pdf", action="store_true")
    parser.add_argument("--json-out", type=str)
    args = parser.parse_args()

    if not args.batch and not args.all:
        parser.error("Specify --batch N or --all")

    rep = verify_scope(args.batch, strict_ui_pdf=args.strict_ui_pdf)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"=== VERIFICATION REPORT ({rep['scope']}) | ALL_PASSED={rep['all_passed']} ===")
    for gname, gdata in rep["gates"].items():
        status_str = "PASS" if gdata["passed"] else "FAIL"
        extra = ""
        if "error_count" in gdata:
            extra += f" errors={gdata['error_count']}"
        if "warning_count" in gdata:
            extra += f" warnings={gdata['warning_count']}"
        if "status" in gdata:
            extra += f" status={gdata['status']}"
        print(f"  [{status_str}] {gname}:{extra}")
        for err in gdata.get("sample_errors", [])[:5]:
            print(f"      ! {err}")
    return 0 if rep["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
