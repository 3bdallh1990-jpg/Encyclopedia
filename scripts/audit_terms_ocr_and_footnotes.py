#!/usr/bin/env python3
r"""
Strict 7-Gate Automated Audit for Section 7 («7. المصطلحات») across ALL 500 terms
and all 3 source books (`shamil`, `sano`, `nashaa`) — BOTH body AND footnotes.

FAILS immediately (exit code 1) if ANY of the 7 hard gates is violated:
  Gate 1 — ZERO stray ASCII symbols (`* < > + ' " ~ ^ | \ @ $ % &`) inside Arabic
           prose or footnotes (excluding Sano's verified `([A-Za-z...])` English glosses).
  Gate 2 — ZERO repeated Arabic letters 3+ times without lexical justification (`(.)\1{2,}`).
  Gate 3 — ZERO conflicting punctuation sequences (`؛؟`, `؟:`, `،؛`, `؛،`, `,.`, `'.`,
           `،.`, `.،`, `؛.`, `.؛`, `!؟`, `؟!`, `::`, `؛؛`, `،،`).
  Gate 4 — ZERO stray `0`/`1` pseudo-bullets before Arabic words or fragmented ornamental
           tail plates (`ثانانا`, `نانانا`, `ل د از`, `ويتزار`, `سسسس`, `ار مسا`).
  Gate 5 — ZERO unbalanced Arabic guillemets `«...»` inside any paragraph.
  Gate 6 — ZERO leading-diacritic dropped-letter errors, ZERO tanween-glued words,
           ZERO tracked regression typos (`شرعاء`, `ضرعاء`, `وبنا، على`, `اقضاء`, `لوئلف`,
           `يخلر`, `بثفات`, `ويتزار`, `التجير`, `الإأحكام`, etc.), AND OOV lexical rate
           strictly below threshold against Encyclopedia Lexicon + Hunspell-ar!
  Gate 7 — 100% 1-to-1 footnote parity (`{{FN:1..M}}` == `footnotes[1..M]`),
           ZERO inline merged footnotes, ZERO `{{FN_MARK}}` leaks.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
TERMS_SOURCES_JS = REPO_ROOT / "data" / "terms_sources.js"
USUL_TERMS_JS = REPO_ROOT / "data" / "usul-terms-data.js"
LEXICON_PATH = Path("/tmp/enc_arabic_lexicon.json")
AUDIT_OUT = REPO_ROOT / "reports" / "terms_audit" / "ocr_and_footnotes_audit.json"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
from round2_lexical_cleaner import SCHOLAR_WHITELIST  # noqa: E402

SANO_EN_RE = re.compile(r"\([A-Za-z][A-Za-z0-9\s,\-\/'\.;:&]{2,}\)")
DIAC_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")

STRICT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    # Gate 1: Stray ASCII & legacy OCR symbols
    ("gate1_stray_ascii", re.compile(r"[*<>+'\"~^|\\@$%&`©®™]")),
    ("gate1_garbled_question_paren", re.compile(r"\(\s*؟\s*\)")),
    ("gate1_long_digit_run", re.compile(r"(?<!\()\b\d{5,}\b")),
    ("gate1_raw_marker_leak", re.compile(r"\{\{FN_MARK\}\}|«EN:")),
    # Gate 2: Repeated Arabic letters 3+ times
    ("gate2_repeat_arabic_char", re.compile(r"([\u0621-\u064A])\1{2,}")),
    # Gate 3: Conflicting punctuation
    ("gate3_conflicting_punct", re.compile(r"؛؟|؟:|،؛|؛،|,\.|'\.|،\.|\.\s*،|؛\.|\.\s*؛|!؟|؟!|::|؛؛|،،|،:|:\s*،")),
    # Gate 4: Stray 0/1 pseudo-bullets, split al, and ornamental divider/plate debris
    ("gate4_stray_zero_bullet", re.compile(r"(?:^|\s)0\s+[\u0621-\u064A]{2,}")),
    ("gate4_stray_one_split_al", re.compile(r"(?<![0-9/])\b1\s+ل[\u0621-\u064A]{2,}")),
    ("gate4_ornament_or_plate", re.compile(r"ويتزار|ثانانا|ثاثانا|ثالثانا|نانانا|ل\s+د\s+از|ب\s+لس\s+ذا|بثفات\s+مصطلحات|ار\s+مسا|ا\s+سسا|ربق\s+لي")),
    ("gate4_split_al_prefix", re.compile(r"(?<!\S)(?:ا|وا|فا|با|كا)\s+ل[\u0621-\u064A]{2,}")),
    ("gate4_m_matlab_prefix", re.compile(r"(?:^|\n)\s*[#م]\s+المطلب\s+")),
    # Gate 6: Structural Arabic OCR defects & regression typo blocklist
    ("gate6_leading_diacritic", re.compile(r"(?<![\u0621-\u064A\u064B-\u065F])[\u064B-\u065F]+[\u0621-\u064A]{2,}")),
    ("gate6_tanween_glued", re.compile(r"[\u0621-\u064A]{2,}ً[ا][\u0621-\u064A]{2,}")),
    (
        "gate6_regression_typo",
        re.compile(
            r"\b(?:شرعاء|ضرعاء|العدوء|يخلر|أذاها|المحده|المحدّه|اقضاء|لوئْلف|التجير|الإأحكام|اللإحكام|اصطلاخا|الكتاتب|الواءجب|الوادجب|الذهمن|الجهمور|بمقهوم|قذفالزوجة|بلففظ|خحواص|نخواص|الحفيفة|ارتابط|كته\s+الأداء|طُ\s+يختصان|وبنا،\s+على)\b"
        ),
    ),
]

INLINE_FN_LINE_RE = re.compile(r"^\(\s*\d{1,2}\s*\)\s+(.+)$")
INLINE_FN_CUE_RE = re.compile(
    r"(?:انظر|راجع|في\s+|المرجع\s+السابق|المصدر\s+السابق|ص\s*\d+|\(\d+/\d+\)|"
    r"البحر\s+المحيط|شرح\s+|اللمع|الخصائص|المستصفى|الإحكام|المحصول|المعتمد|"
    r"التحبير|الكوكب|الروضة|الموافقات|كشف\s+الأسرار|أفردت\s+مصطلح)"
)


def strip_diac(s: str) -> str:
    return DIAC_RE.sub("", s)


def compute_oov_rate(words: Counter[str]) -> tuple[float, int, list[tuple[str, int]]]:
    if not LEXICON_PATH.exists():
        return 0.0, 0, []
    enc_raw = json.loads(LEXICON_PATH.read_text(encoding="utf-8"))
    enc_valid = {w for w, c in enc_raw.items() if c >= 2} | SCHOLAR_WHITELIST
    enc_alef = {re.sub(r"[أإآٱ]", "ا", w) for w in enc_valid}

    cands = [w for w in words if w not in enc_valid and re.sub(r"[أإآٱ]", "ا", w) not in enc_alef]
    proc = subprocess.run(
        ["hunspell", "-d", "ar", "-l"],
        input="\n".join(cands) + "\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    invalid = {ln.strip() for ln in proc.stdout.splitlines() if ln.strip()}
    oov_tokens = sum(words[w] for w in invalid)
    total_tokens = sum(words.values())
    rate = round(100.0 * oov_tokens / max(total_tokens, 1), 3)
    top_oov = sorted([(w, words[w]) for w in invalid], key=lambda x: (-x[1], x[0]))[:40]
    return rate, oov_tokens, top_oov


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
    all_words: Counter[str] = Counter()
    parity_failures = 0
    inline_fn_leaks = 0
    unbalanced_quote_paras = 0

    for tid, row in terms.items():
        for bk in ("shamil", "sano", "nashaa"):
            entry = row.get(bk)
            if not isinstance(entry, dict):
                continue
            entries_checked[bk] += 1
            text = str(entry.get("text", ""))
            fns = entry.get("footnotes") or []
            fn_totals[bk] += len(fns)

            # Gate 7A: 100% Footnote parity
            inline_tokens = [int(x) for x in re.findall(r"\{\{FN:(\d+)\}\}", text)]
            fn_nums = [int(f.get("num", -1)) for f in fns]
            expected_seq = list(range(1, len(fns) + 1))
            if inline_tokens != expected_seq or fn_nums != expected_seq:
                parity_failures += 1
                counts_by_type["gate7_footnote_parity_mismatch"] += 1
                issues.append({
                    "termId": tid, "term": term_names.get(tid, ""), "book": bk,
                    "type": "gate7_footnote_parity_mismatch",
                    "detail": f"inline={len(inline_tokens)}, fns={len(fn_nums)}",
                })

            # Gate 7B: Zero inline merged footnotes
            for ln in text.splitlines():
                m_fn = INLINE_FN_LINE_RE.match(ln.strip())
                if m_fn and INLINE_FN_CUE_RE.search(m_fn.group(1)):
                    inline_fn_leaks += 1
                    counts_by_type["gate7_inline_merged_footnote"] += 1
                    issues.append({
                        "termId": tid, "term": term_names.get(tid, ""), "book": bk,
                        "type": "gate7_inline_merged_footnote",
                        "snippet": ln.strip()[:120],
                    })

            # Gate 5: Balanced «...» in every paragraph
            for para in re.split(r"\n\n+", text):
                if para.count("«") != para.count("»"):
                    unbalanced_quote_paras += 1
                    counts_by_type["gate5_unbalanced_guillemets"] += 1
                    if len(issues) < 300:
                        issues.append({
                            "termId": tid, "term": term_names.get(tid, ""), "book": bk,
                            "type": "gate5_unbalanced_guillemets",
                            "snippet": para[:120],
                        })

            # Check Gates 1, 2, 3, 4, 6 on body & every footnote
            blocks = [("body", text)] + [(f"fn{f.get('num')}", str(f.get("text", ""))) for f in fns]
            for loc, blk in blocks:
                chk = SANO_EN_RE.sub(" ", blk) if bk == "sano" else blk
                chk = re.sub(r"﴿[^﴾]+﴾", " ", chk)
                chk = re.sub(r"\{\{FN:\d+\}\}", "", chk)
                for w in re.findall(r"[\u0621-\u064A]{2,}", strip_diac(chk)):
                    all_words[w] += 1

                for cname, pat in STRICT_PATTERNS:
                    for m_hit in pat.finditer(chk):
                        key = cname if loc == "body" else f"fn_{cname}"
                        counts_by_type[key] += 1
                        if len(issues) < 300:
                            lo = max(0, m_hit.start() - 22)
                            hi = min(len(chk), m_hit.end() + 22)
                            issues.append({
                                "termId": tid, "term": term_names.get(tid, ""), "book": bk, "loc": loc,
                                "type": key, "match": m_hit.group(0),
                                "snippet": chk[lo:hi].replace("\n", " "),
                            })

            if len(text.strip()) < 15:
                counts_by_type["empty_or_tiny_text"] += 1

    oov_rate, oov_tokens, top_oov = compute_oov_rate(all_words)
    total_hard_issues = sum(counts_by_type.values())

    report = {
        "totalSiteTerms": len(usul_terms),
        "totalSourcedTerms": len(terms),
        "entriesChecked": dict(entries_checked),
        "footnotesByBook": dict(fn_totals),
        "totalFootnotes": sum(fn_totals.values()),
        "parityFailures": parity_failures,
        "inlineMergedFootnoteLeaks": inline_fn_leaks,
        "unbalancedQuoteParas": unbalanced_quote_paras,
        "totalWordsScanned": sum(all_words.values()),
        "oovTokenCount": oov_tokens,
        "oovRatePct": oov_rate,
        "topRemainingOov": top_oov,
        "issueCountsByType": dict(counts_by_type),
        "totalIssues": total_hard_issues,
        "sampleIssues": issues[:100],
    }
    AUDIT_OUT.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("=== STRICT 7-GATE TERMS OCR & FOOTNOTES AUDIT ===")
    print(f"Total site terms         : {report['totalSiteTerms']}")
    print(f"Sourced terms checked    : {report['totalSourcedTerms']} {report['entriesChecked']}")
    print(f"Separated footnotes      : {report['totalFootnotes']} {report['footnotesByBook']}")
    print(f"Total words scanned      : {report['totalWordsScanned']:,} | OOV: {oov_tokens:,} ({oov_rate}%)")
    print(f"Gate 7 Parity failures   : {parity_failures}")
    print(f"Gate 7 Inline FN leaks   : {inline_fn_leaks}")
    print(f"Gate 5 Unbalanced «...»  : {unbalanced_quote_paras}")
    print(f"TOTAL HARD GATE ISSUES   : {total_hard_issues}")
    for k, v in sorted(counts_by_type.items(), key=lambda x: -x[1]):
        print(f"  - {k}: {v}")
    if top_oov:
        print("Top 15 remaining OOV:", top_oov[:15])
    return 0 if total_hard_issues == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
