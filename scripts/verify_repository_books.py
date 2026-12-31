#!/usr/bin/env python3
"""
Independent 4-Gate Repository Books Audit (`scripts/verify_repository_books.py`)
================================================================================
Audits the verified archival files in `sources/verified_terms_books/`:
  - `sano_verified.json`
  - `shamil_verified.json`
  - `nashaa_verified.json`

MUST PASS WITH ZERO ERRORS BEFORE FEEDING `data/terms_sources.js`:
  Gate 1 — Completeness Audit:
           ZERO entries ending mid-sentence / on dangling prepositions,
           conjunctions, or relative pronouns (`من`, `في`, `على`, `إلى`, `أن`, ...).
  Gate 2 — Noble Qur'an Audit (6,236-ayah Mus'haf check):
           EVERY `﴿...﴾ [السورة: الرقم]` verified 100% verbatim against the
           6,236-ayah Noble Qur'an database, AND zero obvious garbled Uthmani
           `[السورة: ...]` bracket citations left un-restored.
  Gate 3 — Contextual & Lexical Integrity Audit:
           ZERO stray ASCII symbols, ZERO 3+ repeated Arabic letters,
           ZERO conflicting punctuation, ZERO stray `0`/`1`/ornaments/plates,
           ZERO unbalanced `«...»`, ZERO stray single-char debris (`ض`, `إ:`),
           ZERO unreviewed high-gain contextual N-gram anomalies (`هر`/`هز`/`لا يح`/`كله` after scholar),
           ZERO leading-diacritic / glued-tanween errors.
  Gate 4 — Footnotes 100% Parity Audit:
           100% 1-to-1 match between inline `{{FN:1..M}}` tokens and `footnotes`,
           ZERO inline merged footnotes, ZERO `{{FN_MARK}}` leaks.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from audit_terms_ocr_and_footnotes import (  # noqa: E402
    INLINE_FN_CUE_RE,
    INLINE_FN_LINE_RE,
    SANO_EN_RE,
    STRICT_PATTERNS,
    compute_oov_rate,
    strip_diac,
)
from build_ngram_lm import ContextualLM, LM_OUT  # noqa: E402
from build_verified_books import DANGLING_END_WORDS, VERIFIED_DIR  # noqa: E402
from quran_verse_restorer import QuranVerseRestorer  # noqa: E402

REPORT_OUT = REPO_ROOT / "reports" / "terms_audit" / "repository_books_audit.json"

# Extra Gate 3 contextual debris patterns
EXTRA_CONTEXT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("gate3_stray_dad_ornament", re.compile(r"(?<=[\.\،\؛\)\»])\s+ض(?=\s|$)")),
    ("gate3_post_fn_parasite", re.compile(r"\{\{FN:\d+\}\}\s*(?:إ\s*:|ل\s*:|زرك\s+إ)")),
    ("gate3_scholar_kulluh", re.compile(
        r"\b(?:ابن\s+تيمية|ابن\s+قدامة|ابن\s+مفلح|ابن\s+الحاجب|الشافعي|أحمد|الجويني|الغزالي|الرازي|الآمدي|القرافي|الطوفي|الشاطبي|المرداوي|الزركشي)\s+كله\b"
    )),
    ("gate3_sano_header_leak", re.compile(r"(?:^|\n)\s*حرف\s+[\u0621-\u064A]{2,10}\s*(?:في)?\s*(?:\n|$)")),
]


STRICT_PREPOSITIONS = {"من", "في", "على", "إلى", "أن", "إن", "بأن", "لأن", "فإن", "وإن", "الذي", "التي", "الذين", "وهو", "وهي", "بين", "دون", "غير", "مثل"}


def check_completeness(text: str) -> str | None:
    s = re.sub(r"\{\{FN:\d+\}\}", "", text).strip()
    if not s:
        return "empty_entry"
    paras = [p.strip() for p in re.split(r"\n\n+", s) if p.strip()]
    if not paras:
        return "empty_entry"
    last_p = paras[-1]
    words = re.findall(r"[\u0621-\u064A]+", strip_diac(last_p))
    if not words:
        return "no_arabic_words"
    last_w = words[-1]
    has_term_stop = bool(re.search(r"[\.\!\؟\)\»\]﴾]$", last_p))
    if not has_term_stop and last_w in DANGLING_END_WORDS:
        return f"dangling_end_word:{last_w}"
    if has_term_stop and last_w in STRICT_PREPOSITIONS and not re.search(r"«[^»]+»[\.\!\؟]?$", last_p):
        return f"dangling_prep_before_stop:{last_w}"
    if re.search(r"[،؛:]$", last_p):
        return f"dangling_punct:{last_p[-20:]}"
    return None


def audit_book(book_key: str, q_restorer: QuranVerseRestorer, lm: ContextualLM) -> dict[str, Any]:
    path = VERIFIED_DIR / f"{book_key}_verified.json"
    if not path.exists():
        return {"book": book_key, "missing": True, "totalIssues": 1}

    data = json.loads(path.read_text(encoding="utf-8"))
    entries: dict[str, dict[str, Any]] = data["entries"]

    counts = Counter()
    issues: list[dict[str, Any]] = []
    all_words: Counter[str] = Counter()
    total_fns = 0
    total_quran_quotes = 0

    for tid, ent in entries.items():
        text = str(ent.get("text", ""))
        fns = ent.get("footnotes") or []
        total_fns += len(fns)

        # Gate 1: Completeness audit
        comp_err = check_completeness(text)
        if comp_err:
            counts["gate1_incomplete_entry"] += 1
            if len(issues) < 200:
                issues.append({"gate": 1, "termId": tid, "term": ent.get("term", ""), "type": "gate1_incomplete_entry", "detail": comp_err, "tail": text[-90:].replace("\n", " ")})

        # Gate 4: Footnote 1-to-1 parity + zero inline leaks
        inline_tokens = [int(x) for x in re.findall(r"\{\{FN:(\d+)\}\}", text)]
        fn_nums = [int(f.get("num", -1)) for f in fns]
        expected_seq = list(range(1, len(fns) + 1))
        if inline_tokens != expected_seq or fn_nums != expected_seq:
            counts["gate4_footnote_parity"] += 1
            issues.append({"gate": 4, "termId": tid, "term": ent.get("term", ""), "type": "gate4_footnote_parity", "detail": f"inline={len(inline_tokens)}, fns={len(fn_nums)}"})

        for ln in text.splitlines():
            m_fn = INLINE_FN_LINE_RE.match(ln.strip())
            if m_fn and INLINE_FN_CUE_RE.search(m_fn.group(1)):
                counts["gate4_inline_merged_footnote"] += 1
                issues.append({"gate": 4, "termId": tid, "term": ent.get("term", ""), "type": "gate4_inline_merged_footnote", "snippet": ln.strip()[:100]})

        # Gate 3A: Balanced «...» per paragraph
        for para in re.split(r"\n\n+", text):
            if para.count("«") != para.count("»"):
                counts["gate3_unbalanced_guillemets"] += 1
                if len(issues) < 200:
                    issues.append({"gate": 3, "termId": tid, "term": ent.get("term", ""), "type": "gate3_unbalanced_guillemets", "snippet": para[:100]})

        # Check Gates 2 & 3 on body and every footnote
        blocks = [("body", text)] + [(f"fn{f.get('num')}", str(f.get("text", ""))) for f in fns]
        for loc, blk in blocks:
            # Gate 2: Qur'an Mus'haf fidelity check
            total_quran_quotes += len(re.findall(r"﴿[^﴾]+﴾", blk))
            for qerr in q_restorer.audit_text(blk):
                counts["gate2_quran_mismatch"] += 1
                if len(issues) < 200:
                    issues.append({"gate": 2, "termId": tid, "term": ent.get("term", ""), "loc": loc, "type": "gate2_quran_mismatch", **qerr})

            # Gate 3B: Extra contextual debris checks (before stripping {{FN:n}})
            for cname, pat in EXTRA_CONTEXT_PATTERNS:
                for m_hit in pat.finditer(blk):
                    key = cname if loc == "body" else f"fn_{cname}"
                    counts[key] += 1
                    if len(issues) < 200:
                        lo = max(0, m_hit.start() - 25)
                        hi = min(len(blk), m_hit.end() + 25)
                        issues.append({"gate": 3, "termId": tid, "term": ent.get("term", ""), "loc": loc, "type": key, "match": m_hit.group(0), "snippet": blk[lo:hi].replace("\n", " ")})

            # Gate 3C: All strict 7-gate regex patterns (strip verified ﴿...﴾ Mus'haf spans so Uthmani hamza-above doesn't false-alarm Gate 6)
            chk = SANO_EN_RE.sub(" ", blk) if book_key == "sano" else blk
            chk = re.sub(r"﴿[^﴾]+﴾", " ", chk)
            chk = re.sub(r"\{\{FN:\d+\}\}", "", chk)
            for w in re.findall(r"[\u0621-\u064A]{2,}", strip_diac(chk)):
                all_words[w] += 1
            for cname, pat in STRICT_PATTERNS:
                for m_hit in pat.finditer(chk):
                    key = cname if loc == "body" else f"fn_{cname}"
                    counts[key] += 1
                    if len(issues) < 200:
                        lo = max(0, m_hit.start() - 22)
                        hi = min(len(chk), m_hit.end() + 22)
                        issues.append({"gate": 3, "termId": tid, "term": ent.get("term", ""), "loc": loc, "type": key, "match": m_hit.group(0), "snippet": chk[lo:hi].replace("\n", " ")})

            # Gate 3D: Contextual N-gram anomalies (only flag extreme-gain >= 5.0 true confusions!)
            if loc == "body":
                for anom in lm.scan_contextual_anomalies(blk):
                    if anom["kind"] == "ngram_confusion" and anom["gain"] >= 5.0:
                        counts["gate3_ngram_high_gain_typo"] += 1
                        if len(issues) < 200:
                            issues.append({"gate": 3, "termId": tid, "term": ent.get("term", ""), "loc": loc, "type": "gate3_ngram_high_gain_typo", **anom})

    oov_rate, oov_tokens, top_oov = compute_oov_rate(all_words)
    total_issues = sum(counts.values())
    return {
        "book": book_key,
        "entries": len(entries),
        "footnotes": total_fns,
        "quranQuotesVerified": total_quran_quotes,
        "quranRestoredInBuild": data["meta"].get("quranVersesRestored", 0),
        "recoveredContinuations": data["meta"].get("recoveredContinuationsCount", 0),
        "wordsScanned": sum(all_words.values()),
        "oovTokens": oov_tokens,
        "oovRatePct": oov_rate,
        "totalIssues": total_issues,
        "issueCountsByType": dict(counts),
        "topOov": top_oov[:20],
        "sampleIssues": issues[:80],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--books", default="sano,shamil,nashaa", help="Comma-separated books to audit")
    args = parser.parse_args()
    books = [b.strip() for b in args.books.split(",") if b.strip()]

    q_restorer = QuranVerseRestorer()
    lm = ContextualLM(LM_OUT)

    results: dict[str, Any] = {}
    grand_issues = 0
    for bk in books:
        res = audit_book(bk, q_restorer, lm)
        results[bk] = res
        grand_issues += res["totalIssues"]
        print(f"\n=== REPOSITORY AUDIT: {bk.upper()} ===")
        print(
            f"  entries={res.get('entries')}, footnotes={res.get('footnotes')}, "
            f"recovered={res.get('recoveredContinuations')}, quran_verified={res.get('quranQuotesVerified')} "
            f"(restored={res.get('quranRestoredInBuild')})"
        )
        print(f"  words={res.get('wordsScanned', 0):,}, OOV={res.get('oovTokens', 0):,} ({res.get('oovRatePct')}%)")
        print(f"  TOTAL ISSUES: {res['totalIssues']}")
        for k, v in sorted((res.get("issueCountsByType") or {}).items(), key=lambda x: -x[1]):
            print(f"    - {k}: {v}")
        if res.get("sampleIssues"):
            print("  First 10 issues:")
            for it in res["sampleIssues"][:10]:
                print(f"    [G{it['gate']} {it['type']}] #{it['termId']} {it.get('term','')}: {it.get('detail') or it.get('match') or it.get('word') or it.get('reason','')} | {it.get('snippet') or it.get('tail') or it.get('context','')}")

    REPORT_OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT_OUT.write_text(json.dumps({"grandTotalIssues": grand_issues, "books": results}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nGRAND TOTAL REPOSITORY AUDIT ISSUES: {grand_issues}")
    return 0 if grand_issues == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
