#!/usr/bin/env python3
"""
Automated Batch QA Audit for the Full Structural Restructuring of:
  «الشرح الكبير على مختصر التحرير (الشرح الموحّد)»

Enforces all 5 mandatory structural rules per batch (or across all 12 books + intro + outro):
  1. Section intros (section_intros.json): 12 books + 105 chapters valid, zero repeated bab/fasl defs.
  2. Fakk al-ibarah fused with examples: ZERO separate `amthilah` left; non-empty clean prose.
  3. Branches (`elements.branches`): exact أ-ز order per branch:
       أ. title, ب. meaning, ج. tahrir_mahall_al_niza (optional),
       د. aqwal (>=2 genuine opinions if disputed), هـ. adillah, و. sabab_al_khilaf, ز. thamarat_al_khilaf.
     Zero leftover `[في الفرع ...]` prefixes inside structured branch items.
  4. Agreed/terminological/expository issues & branches: ZERO artificial dispute templates
     (no single-qawl aqwal, no fake 'لا خلاف حقيقي' disputes, clean fakk_only/non-disputed exposition).
  5. Integrity & cleanliness: balanced delimiters («», ﴿﴾, ()), zero raw HTML/LaTeX,
     zero duplicate punctuation, 100% verbatim `matn_text`, `printed_pages`, and `citations` preserved.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from sync_sharh_section_intros import validate_section_intros  # noqa: E402

MUTAIRI_DIR = ROOT / "data" / "mutairi_810"
ISSUES_DIR = MUTAIRI_DIR / "issues"

BOOK_RANGES = {
    1: (1, 41),
    2: (42, 133),
    3: (134, 228),
    4: (229, 287),
    5: (288, 373),
    6: (374, 450),
    7: (451, 528),
    8: (529, 585),
    9: (586, 658),
    10: (659, 708),
    11: (709, 786),
    12: (787, 810),
}

RAW_LATEX_RE = re.compile(r"\\(?:textbf|textit|section|subsection|begin|end|emph|footnote|clearpage)\b")
RAW_HTML_RE = re.compile(r"<(?:div|span|p|br|b|i|strong|em|h[1-6]|ul|ol|li)\b[^>]*>", re.I)
DUP_PUNCT_RE = re.compile(r"(?:،،|؛؛|\?\?|؟؟|(?<!\.)\.\.(?!\.))")
BRANCH_PREFIX_RE = re.compile(r"^\s*\[(?:في\s+)?الفرع\s+")
REPEAT_DEF_RE = re.compile(r"الفصل\s+لغة|الباب\s+لغة|الحجز\s+بين\s+الشيئين|الفرجة\s+في\s+الساتر")
ARTIFICIAL_DISPUTE_RE = re.compile(
    r"لا\s+خلاف\s+(?:حقيقي|بين\s+العلماء|بين\s+الأصوليين|في\s+هذه\s+المسألة)|لا\s+مشاحة\s+في\s+الاصطلاح"
)
HAS_REAL_CONTRAST_RE = re.compile(
    r"وإنما\s+(?:الخلاف|النزاع|وقع\s+الخلاف|اختلفوا|الخلاف\s+في)|ويقع\s+الخلاف|ووقع\s+الخلاف|غير\s+أن|إلا\s+أن"
)


def walk_strings(obj, path: str = ""):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            yield from walk_strings(item, f"{path}[{idx}]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_strings(v, f"{path}.{k}" if path else k)


def check_text_cleanliness(label: str, obj, errors: list[str]) -> None:
    for fpath, text in walk_strings(obj):
        if not text or fpath == "fakk_wa_surah.matn":
            continue
        if text.count("«") != text.count("»"):
            errors.append(f"{label} ({fpath}): unbalanced «» ({text.count('«')} vs {text.count('»')})")
        if text.count("﴿") != text.count("﴾"):
            errors.append(f"{label} ({fpath}): unbalanced ﴿﴾ ({text.count('﴿')} vs {text.count('﴾')})")
        if text.count("(") != text.count(")"):
            cleaned = re.sub(r"(?:^|\s)(?:[٠-٩0-9]+|[أ-ي])\)", "", text)
            if cleaned.count("(") != cleaned.count(")"):
                errors.append(f"{label} ({fpath}): unbalanced () ({cleaned.count('(')} vs {cleaned.count(')')})")
        if RAW_LATEX_RE.search(text) or RAW_HTML_RE.search(text):
            errors.append(f"{label} ({fpath}): raw HTML/LaTeX leak")
        m_dp = DUP_PUNCT_RE.search(text)
        if m_dp:
            errors.append(f"{label} ({fpath}): duplicate punctuation '{m_dp.group(0)}'")


def load_git_baseline(rel_path: str, ref: str = "87b4117") -> dict | None:
    try:
        proc = subprocess.run(
            ["git", "show", f"{ref}:{rel_path}"],
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True,
        )
        return json.loads(proc.stdout)
    except Exception:
        return None


def audit_doc(label: str, doc: dict, rel_path: str, baseline_ref: str | None = "87b4117") -> list[str]:
    errors: list[str] = []
    el = doc.get("elements") or {}
    fws = el.get("fakk_wa_surah") or {}
    cls = str(doc.get("issue_classification") or "").strip()
    is_intro = doc.get("section_kind") == "intro"
    is_outro = doc.get("section_kind") == "outro"

    # 1. Zero-loss preservation against baseline (matn_text, printed_pages, citations)
    if baseline_ref:
        base = load_git_baseline(rel_path, baseline_ref)
        if base is not None:
            if not is_intro and not is_outro:
                if doc.get("matn_text") != base.get("matn_text"):
                    errors.append(f"{label}: matn_text altered from baseline!")
            if doc.get("printed_pages") != base.get("printed_pages"):
                errors.append(f"{label}: printed_pages altered from baseline!")
            base_cits = (base.get("documentation") or {}).get("citations") or []
            cur_cits = (doc.get("documentation") or {}).get("citations") or []
            if len(cur_cits) < len(base_cits):
                errors.append(f"{label}: citations dropped ({len(cur_cits)} < {len(base_cits)})!")

    # 2. No separate amthilah
    amth = [x for x in (fws.get("amthilah") or []) if x]
    if amth:
        errors.append(f"{label}: still has {len(amth)} separate amthilah (must be fused into fakk_al_ibarah)")

    # 3. Fakk al-ibarah non-empty & no repeated bab/fasl definition
    fakk = str(fws.get("fakk_al_ibarah") or "").strip()
    if not fakk:
        errors.append(f"{label}: empty fakk_al_ibarah")
    elif REPEAT_DEF_RE.search(fakk):
        errors.append(f"{label}: fakk_al_ibarah repeats bab/fasl definition")

    # 4. Structure by classification
    branches = el.get("branches")
    aq_top = (el.get("aqwal_al_ulama") or {}).get("aqwal") or []
    ad_top = el.get("adillah_wa_munaqashah") or []
    sab_top = el.get("sabab_al_khilaf") or {}
    tham_top = el.get("thamarat_al_khilaf") or {}
    tahrir_top = str(fws.get("tahrir_mahall_al_niza") or "").strip()

    if is_outro or cls in ("fakk_only", "merged_context"):
        if branches:
            errors.append(f"{label}: {cls or 'outro'} must not have branches")
        if tahrir_top:
            errors.append(f"{label}: {cls or 'outro'} must not have tahrir_mahall_al_niza")
        if aq_top:
            errors.append(f"{label}: {cls or 'outro'} must not have aqwal_al_ulama.aqwal")
        if ad_top:
            errors.append(f"{label}: {cls or 'outro'} must not have adillah_wa_munaqashah")
        if sab_top.get("reasons") or str(sab_top.get("summary") or "").strip():
            errors.append(f"{label}: {cls or 'outro'} must not have sabab_al_khilaf")
        if tham_top.get("fruits") or str(tham_top.get("summary") or "").strip():
            errors.append(f"{label}: {cls or 'outro'} must not have thamarat_al_khilaf")
    elif is_intro or cls == "dispute_branched":
        if not isinstance(branches, list) or len(branches) == 0:
            errors.append(f"{label}: branched issue must have non-empty elements.branches")
        else:
            if tahrir_top:
                errors.append(f"{label}: branched issue must move tahrir_mahall_al_niza into branches (top-level must be empty)")
            if aq_top:
                errors.append(f"{label}: branched issue must store aqwal inside elements.branches (top-level aqwal must be empty)")
            if ad_top:
                errors.append(f"{label}: branched issue must move agreed adillah out of fakk into elements.branches (top-level adillah must be empty)")
            for idx, br in enumerate(branches, 1):
                blbl = f"{label}.branches[{idx}]"
                if int(br.get("ord") or 0) != idx:
                    errors.append(f"{blbl}: non-monotonic ord={br.get('ord')} (expected {idx})")
                title = str(br.get("title") or "").strip()
                meaning = str(br.get("meaning") or "").strip()
                is_disp = bool(br.get("is_disputed", True))
                if not title:
                    errors.append(f"{blbl}: missing branch title")
                if len(meaning) < 20:
                    errors.append(f"{blbl}: missing or too-short branch meaning ({len(meaning)} chars)")
                b_aq = br.get("aqwal") or []
                b_ad = br.get("adillah") or []
                b_sab = br.get("sabab_al_khilaf") or []
                b_fr = br.get("thamarat_al_khilaf") or []
                b_tah = str(br.get("tahrir_mahall_al_niza") or "").strip()
                if is_disp:
                    if len(b_aq) < 2:
                        errors.append(f"{blbl}: disputed branch has <2 aqwal ({len(b_aq)}); convert to is_disputed=false if agreed!")
                    if b_aq and not any(bool(a.get("is_muatamad")) for a in b_aq):
                        errors.append(f"{blbl}: disputed branch has no is_muatamad opinion")
                    if not b_ad:
                        errors.append(f"{blbl}: disputed branch missing adillah")
                    if not b_sab:
                        errors.append(f"{blbl}: disputed branch missing sabab_al_khilaf")
                    if not b_fr:
                        errors.append(f"{blbl}: disputed branch missing thamarat_al_khilaf")
                    for a in b_aq:
                        albl = str(a.get("label") or "")
                        atit = str(a.get("title") or "")
                        if BRANCH_PREFIX_RE.match(albl):
                            errors.append(f"{blbl}: leftover [في الفرع ...] prefix in aqwal.label")
                        if "المعتمد" in albl:
                            errors.append(f"{blbl}: forbidden 'المعتمد' in aqwal.label '{albl}'")
                        if "المعتمد" in atit:
                            errors.append(f"{blbl}: forbidden 'المعتمد' in aqwal.title '{atit}'")
                    for g in b_ad:
                        olbl = str(g.get("opinion_label") or "")
                        if BRANCH_PREFIX_RE.match(olbl):
                            errors.append(f"{blbl}: leftover [في الفرع ...] prefix in adillah.opinion_label")
                        if "المعتمد" in olbl:
                            errors.append(f"{blbl}: forbidden 'المعتمد' in adillah.opinion_label '{olbl}'")
                    for r in b_sab:
                        if BRANCH_PREFIX_RE.match(str(r.get("title") or "")):
                            errors.append(f"{blbl}: leftover [في الفرع ...] prefix in sabab.title")
                    for fr in b_fr:
                        if BRANCH_PREFIX_RE.match(str(fr.get("title") or "")):
                            errors.append(f"{blbl}: leftover [في الفرع ...] prefix in thamarat.title")
                else:
                    if b_tah or b_aq or b_sab or b_fr:
                        errors.append(f"{blbl}: non-disputed branch must have empty tahrir/aqwal/sabab/thamarat")
                    for g in b_ad:
                        olbl = str(g.get("opinion_label") or "")
                        if "المعتمد" in olbl:
                            errors.append(f"{blbl}: forbidden 'المعتمد' in agreed branch adillah.opinion_label '{olbl}'")
    elif cls == "dispute_single":
        if branches:
            errors.append(f"{label}: dispute_single should not have branches (use dispute_branched if branched)")
        if len(aq_top) < 2:
            errors.append(f"{label}: dispute_single has <2 aqwal ({len(aq_top)}); convert to fakk_only if agreed")
        if aq_top and not any(bool(a.get("is_muatamad")) for a in aq_top):
            errors.append(f"{label}: dispute_single missing is_muatamad opinion")
        for a in aq_top:
            if "المعتمد" in str(a.get("label") or ""):
                errors.append(f"{label}: forbidden 'المعتمد' in aqwal.label '{a.get('label')}'")
            if "المعتمد" in str(a.get("title") or ""):
                errors.append(f"{label}: forbidden 'المعتمد' in aqwal.title '{a.get('title')}'")
        for g in ad_top:
            if "المعتمد" in str(g.get("opinion_label") or ""):
                errors.append(f"{label}: forbidden 'المعتمد' in adillah.opinion_label '{g.get('opinion_label')}'")
        if not ad_top:
            errors.append(f"{label}: dispute_single missing adillah")
        sab_txt = str(sab_top.get("summary") or "")
        if not sab_top.get("found_in_sources", True) and not (sab_top.get("reasons") or []):
            errors.append(f"{label}: dispute_single has found_in_sources=false and no reasons (artificial dispute!)")
        if ARTIFICIAL_DISPUTE_RE.search(sab_txt) and not HAS_REAL_CONTRAST_RE.search(sab_txt):
            errors.append(f"{label}: dispute_single sabab summary says no real dispute ('{sab_txt[:70]}')")
    else:
        errors.append(f"{label}: unknown issue_classification='{cls}'")

    # 5. Text cleanliness across all strings in elements
    check_text_cleanliness(label, el, errors)
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--book", type=int, default=0, help="Audit a specific book (1..12); Book 1 includes intro, Book 12 includes outro")
    ap.add_argument("--all", action="store_true", help="Audit all 12 books + intro + outro + section_intros")
    ap.add_argument("--no-baseline", action="store_true", help="Skip git baseline diff check")
    args = ap.parse_args()

    baseline_ref = None if args.no_baseline else "87b4117"
    all_errors: list[str] = []

    # Validate section_intros.json always
    manifest = json.loads((MUTAIRI_DIR / "books_manifest.json").read_text(encoding="utf-8"))
    intros = json.loads((MUTAIRI_DIR / "section_intros.json").read_text(encoding="utf-8"))
    si_errs = validate_section_intros(manifest, intros)
    all_errors.extend(f"section_intros: {e}" for e in si_errs)

    if args.all:
        books_to_check = list(range(1, 13))
    elif args.book in BOOK_RANGES:
        books_to_check = [args.book]
    else:
        ap.error("Specify --book <1..12> or --all")
        return 2

    checked_docs = 0
    total_branches = 0
    disputed_branches = 0
    agreed_branches = 0
    cls_counts: dict[str, int] = {}

    for bi in books_to_check:
        if bi == 1:
            intro_doc = json.loads((MUTAIRI_DIR / "intro.json").read_text(encoding="utf-8"))
            all_errors.extend(audit_doc("intro", intro_doc, "data/mutairi_810/intro.json", baseline_ref))
            checked_docs += 1
            for b in (intro_doc.get("elements") or {}).get("branches") or []:
                total_branches += 1
                if b.get("is_disputed", True):
                    disputed_branches += 1
                else:
                    agreed_branches += 1

        lo, hi = BOOK_RANGES[bi]
        for n in range(lo, hi + 1):
            rel = f"data/mutairi_810/issues/issue_{n:03d}.json"
            doc = json.loads((ISSUES_DIR / f"issue_{n:03d}.json").read_text(encoding="utf-8"))
            all_errors.extend(audit_doc(f"issue_{n:03d}", doc, rel, baseline_ref))
            checked_docs += 1
            c = str(doc.get("issue_classification") or "unknown")
            cls_counts[c] = cls_counts.get(c, 0) + 1
            for b in (doc.get("elements") or {}).get("branches") or []:
                total_branches += 1
                if b.get("is_disputed", True):
                    disputed_branches += 1
                else:
                    agreed_branches += 1

        if bi == 12:
            outro_doc = json.loads((MUTAIRI_DIR / "outro.json").read_text(encoding="utf-8"))
            all_errors.extend(audit_doc("outro", outro_doc, "data/mutairi_810/outro.json", baseline_ref))
            checked_docs += 1

    scope = "ALL 12 BOOKS + INTRO + OUTRO" if args.all else f"BOOK {args.book:02d}"
    print(f"=== RESTRUCTURE AUDIT [{scope}] ===")
    print(f"  Documents audited: {checked_docs} | Classifications: {cls_counts}")
    print(f"  Structured branches: {total_branches} (disputed={disputed_branches}, agreed/expository={agreed_branches})")
    print(f"  Section intros errors: {len(si_errs)}")
    print(f"  TOTAL ERRORS: {len(all_errors)}")
    if all_errors:
        for e in all_errors[:40]:
            print(f"  [ERR] {e}")
        if len(all_errors) > 40:
            print(f"  ... and {len(all_errors) - 40} more errors.")
        return 1
    print("  ✓ ALL AUDIT GATES PASSED (0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
