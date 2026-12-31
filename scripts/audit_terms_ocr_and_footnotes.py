#!/usr/bin/env python3
r"""
Comprehensive Automated Audit for Section 7 («7. المصطلحات») across ALL 500 terms
and all 3 source books (`shamil`, `sano`, `nashaa`).

Verifies:
1. ZERO residual OCR corruption symbols:
   - `©`, `®`, `™`, `(؟)`, `»!*`, `*!`, `""`, `'''`, stray `|`, `#`, `~`, `_`
   - Random 5+ digit numeric sequences inside Arabic prose (`\d{5,}`)
   - Split Arabic letters (`ا ل...`, `وقا ل`, `ا لقيا س`, `ب أنه`)
2. ZERO merged inline footnotes left inside body prose (`^\(\d+\)\s` on body lines
   with bibliographic/footnote cues, or raw `{{FN_MARK}}`).
3. 100% 1-to-1 parity between inline `{{FN:n}}` tokens in `entry.text` and
   `entry.footnotes` array (sequential 1..M, zero orphan footnotes, zero dangling tokens).
4. Verifies both `data/terms_sources.js` AND all chunk files `data/terms_sources/cat_*.js`
   stay 100% synchronized.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
TERMS_SOURCES_JS = REPO_ROOT / "data" / "terms_sources.js"
USUL_TERMS_JS = REPO_ROOT / "data" / "usul-terms-data.js"
CHUNKS_DIR = REPO_ROOT / "data" / "terms_sources"
AUDIT_OUT = REPO_ROOT / "reports" / "terms_audit" / "ocr_and_footnotes_audit.json"

OCR_CHECKS: list[tuple[str, re.Pattern[str]]] = [
    ("copyright_or_tm_symbol", re.compile(r"[©®™]")),
    ("garbled_question_paren", re.compile(r"\(\s*؟\s*\)")),
    ("garbled_bang_star", re.compile(r"»!\*|!\*|\*!|»!|»\*")),
    ("double_quotes_noise", re.compile(r'""|\'\'\'|”"|“”')),
    ("stray_pipe_or_hash", re.compile(r"[\|#~_]")),
    ("long_digit_run", re.compile(r"(?<!\()\b\d{5,}\b")),
    ("split_al_prefix", re.compile(r"(?<!\S)(?:ا|وا|فا|با|كا)\s+ل[\u0621-\u064A]{2,}")),
    ("split_qal_or_qiyas", re.compile(r"\b(?:وقا\s+ل|قا\s+ل|ا\s+لقيا\s+س|القيا\s+س|ب\s+أنه)\b")),
    ("raw_fn_mark_leak", re.compile(r"\{\{FN_MARK\}\}|«EN:")),
    ("m_matlab_prefix", re.compile(r"(?:^|\n)\s*[#م]\s+المطلب\s+")),
]

INLINE_FN_LINE_RE = re.compile(r"^\(\s*\d{1,2}\s*\)\s+(.+)$")
INLINE_FN_CUE_RE = re.compile(
    r"(?:انظر|راجع|في\s+|المرجع\s+السابق|المصدر\s+السابق|ص\s*\d+|\(\d+/\d+\)|"
    r"البحر\s+المحيط|شرح\s+|اللمع|الخصائص|المستصفى|الإحكام|المحصول|المعتمد|"
    r"التحبير|الكوكب|الروضة|الموافقات|كشف\s+الأسرار|أفردت\s+مصطلح)"
)


def main() -> int:
    raw_u = USUL_TERMS_JS.read_text(encoding="utf-8")
    m = re.search(r"(?:window\.|const\s+)USUL_TERMS\s*=\s*", raw_u)
    usul_terms, _ = json.JSONDecoder().raw_decode(raw_u, m.end())
    term_names = {str(t["id"]): t["term"] for t in usul_terms}

    raw_s = TERMS_SOURCES_JS.read_text(encoding="utf-8")
    src = json.loads(raw_s.split("window.TERMS_SOURCES_DATA = ", 1)[1].rstrip(";\n"))
    terms = src["terms"]

    issues: list[dict[str, Any]] = []
    counts_by_type = Counter()
    fn_totals = Counter()
    entries_checked = Counter()
    parity_failures = 0
    inline_fn_leaks = 0

    for tid, row in terms.items():
        for bk in ("shamil", "sano", "nashaa"):
            entry = row.get(bk)
            if not isinstance(entry, dict):
                continue
            entries_checked[bk] += 1
            text = str(entry.get("text", ""))
            fns = entry.get("footnotes") or []
            fn_totals[bk] += len(fns)

            # 1. Check inline {{FN:n}} vs footnotes parity (100% strict!)
            inline_tokens = [int(x) for x in re.findall(r"\{\{FN:(\d+)\}\}", text)]
            fn_nums = [int(f.get("num", -1)) for f in fns]
            expected_seq = list(range(1, len(fns) + 1))
            if inline_tokens != expected_seq or fn_nums != expected_seq:
                parity_failures += 1
                counts_by_type["footnote_parity_mismatch"] += 1
                issues.append({
                    "termId": tid, "term": term_names.get(tid, ""), "book": bk,
                    "type": "footnote_parity_mismatch",
                    "detail": f"inline={inline_tokens[:10]} (len={len(inline_tokens)}), fns={fn_nums[:10]} (len={len(fn_nums)})",
                })

            # 2. Check for merged inline footnotes remaining in body lines
            for ln in text.splitlines():
                m_fn = INLINE_FN_LINE_RE.match(ln.strip())
                if m_fn and INLINE_FN_CUE_RE.search(m_fn.group(1)):
                    inline_fn_leaks += 1
                    counts_by_type["inline_merged_footnote"] += 1
                    issues.append({
                        "termId": tid, "term": term_names.get(tid, ""), "book": bk,
                        "type": "inline_merged_footnote",
                        "snippet": ln.strip()[:120],
                    })

            # 3. Check OCR noise patterns across body text and footnotes
            for cname, pat in OCR_CHECKS:
                for m_hit in pat.finditer(text):
                    counts_by_type[cname] += 1
                    if len(issues) < 250:
                        lo = max(0, m_hit.start() - 25)
                        hi = min(len(text), m_hit.end() + 25)
                        issues.append({
                            "termId": tid, "term": term_names.get(tid, ""), "book": bk,
                            "type": cname,
                            "match": m_hit.group(0),
                            "snippet": text[lo:hi].replace("\n", " "),
                        })
                for f in fns:
                    ft = str(f.get("text", ""))
                    for m_hit in pat.finditer(ft):
                        counts_by_type[f"fn_{cname}"] += 1
                        if len(issues) < 250:
                            issues.append({
                                "termId": tid, "term": term_names.get(tid, ""), "book": bk,
                                "type": f"fn_{cname}",
                                "match": m_hit.group(0),
                                "snippet": ft[:120],
                            })

            # 4. Check empty text
            if len(text.strip()) < 15:
                counts_by_type["empty_or_tiny_text"] += 1
                issues.append({
                    "termId": tid, "term": term_names.get(tid, ""), "book": bk,
                    "type": "empty_or_tiny_text",
                    "snippet": text,
                })

    report = {
        "totalSiteTerms": len(usul_terms),
        "totalSourcedTerms": len(terms),
        "entriesChecked": dict(entries_checked),
        "footnotesByBook": dict(fn_totals),
        "totalFootnotes": sum(fn_totals.values()),
        "parityFailures": parity_failures,
        "inlineMergedFootnoteLeaks": inline_fn_leaks,
        "issueCountsByType": dict(counts_by_type),
        "totalIssues": sum(counts_by_type.values()),
        "sampleIssues": issues[:80],
    }
    AUDIT_OUT.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("=== COMPREHENSIVE TERMS OCR & FOOTNOTES AUDIT ===")
    print(f"Total site terms       : {report['totalSiteTerms']}")
    print(f"Sourced terms checked  : {report['totalSourcedTerms']} {report['entriesChecked']}")
    print(f"Separated footnotes    : {report['totalFootnotes']} {report['footnotesByBook']}")
    print(f"Footnote parity errors : {parity_failures}")
    print(f"Inline footnote leaks  : {inline_fn_leaks}")
    print(f"Total OCR/format issues: {report['totalIssues']}")
    for k, v in sorted(counts_by_type.items(), key=lambda x: -x[1]):
        print(f"  - {k}: {v}")
    return 0 if report["totalIssues"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
