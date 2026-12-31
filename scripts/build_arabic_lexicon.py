#!/usr/bin/env python3
"""
Build a verified Arabic Reference Whitelist Lexicon from:
  1. All curated & verified Encyclopedia JS/JSON data bundles:
     - data/mutairi_810/
     - data/shuruh_810/
     - data/tatawwur_810/
     - data/usul-terms-data.js
     - data/terms_ajam/
     - data/nizam-usul-data.js
     - data/haqiba-nazm-data.js
     - data/terms_jami_summary.js
  2. Hunspell Arabic dictionary (`hunspell -d ar` morphological verification).

Also performs a comprehensive Round-2 diagnostic scan across all 766 book entries
and 4,941 footnotes in `data/terms_sources.js`, outputting:
  - `/tmp/enc_arabic_lexicon.json` (word frequency map from verified Encyclopedia corpus)
  - `reports/terms_audit/round2_diagnostic_report.json` (full counts + top OOV/anomalous tokens)
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
LEXICON_OUT = Path("/tmp/enc_arabic_lexicon.json")
DIAG_OUT = REPO_ROOT / "reports" / "terms_audit" / "round2_diagnostic_report.json"

DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
AR_WORD_RE = re.compile(r"[\u0621-\u064A]{2,}")
AR_WORD_RAW_RE = re.compile(r"[\u0621-\u064A\u064B-\u065F\u0670]{2,}")


def strip_diac(s: str) -> str:
    return DIACRITICS_RE.sub("", s)


def norm_alef(s: str) -> str:
    return re.sub(r"[أإآٱ]", "ا", strip_diac(s))


def build_encyclopedia_lexicon() -> Counter[str]:
    """Harvest verified Arabic vocabulary from the Encyclopedia's clean digital sources."""
    counts: Counter[str] = Counter()
    targets: list[Path] = []
    for sub in ("mutairi_810", "shuruh_810", "tatawwur_810", "terms_ajam"):
        d = DATA_DIR / sub
        if d.exists():
            targets.extend(d.rglob("*.js"))
            targets.extend(d.rglob("*.json"))
    for fname in (
        "usul-terms-data.js",
        "nizam-usul-data.js",
        "haqiba-nazm-data.js",
        "terms_jami_summary.js",
        "tahbir-aalam-masadir-data.js",
    ):
        p = DATA_DIR / fname
        if p.exists():
            targets.append(p)

    print(f"Harvesting verified Arabic lexicon from {len(targets)} Encyclopedia files...")
    for path in targets:
        try:
            txt = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        txt_plain = strip_diac(txt)
        for w in AR_WORD_RE.findall(txt_plain):
            counts[w] += 1
    print(f"  Harvested {len(counts):,} unique Arabic word forms ({sum(counts.values()):,} total tokens).")
    return counts


def hunspell_check_batch(words: list[str]) -> set[str]:
    """Return subset of `words` that are INVALID according to hunspell -d ar."""
    if not words:
        return set()
    proc = subprocess.run(
        ["hunspell", "-d", "ar", "-l"],
        input="\n".join(words) + "\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return {ln.strip() for ln in proc.stdout.splitlines() if ln.strip()}


def run_diagnostic(enc_lex: Counter[str]) -> None:
    raw = (DATA_DIR / "terms_sources.js").read_text(encoding="utf-8")
    src = json.loads(raw.split("window.TERMS_SOURCES_DATA = ", 1)[1].rstrip(";\n"))
    terms = src["terms"]

    # Normalized alef lookup for Encyclopedia words with freq >= 2
    enc_valid = {w for w, c in enc_lex.items() if c >= 2}
    enc_alef = {norm_alef(w) for w in enc_valid}

    # Diagnostic counters
    stats = Counter()
    all_words: Counter[str] = Counter()
    word_examples: dict[str, list[str]] = {}
    leading_diac_words: Counter[str] = Counter()
    tanween_glued_words: Counter[str] = Counter()
    hamza_comma_suspects: Counter[str] = Counter()
    bad_ascii_examples: list[dict] = []
    repeat_char_examples: list[dict] = []
    conflict_punct_examples: list[dict] = []
    stray_zero_one_examples: list[dict] = []
    unbalanced_quote_examples: list[dict] = []
    short_garble_lines: list[dict] = []

    STRAY_ASCII_RE = re.compile(r"[*<>+'\"~^|\\@$%&]")
    REPEAT_AR_RE = re.compile(r"([\u0621-\u064A])\1{2,}")
    CONFLICT_PUNCT_RE = re.compile(r"؛؟|؟:|،؛|؛،|,\.|'\.|،\.|\.;|;\.|!؟|؟!|::|؛؛|،،")
    STRAY_BULLET_ZERO_RE = re.compile(r"(?:^|\s)[01]\s+[\u0621-\u064A]{2,}")
    LEAD_DIAC_RE = re.compile(r"(?<![\u0621-\u064A\u064B-\u065F])[\u064B-\u065F]+[\u0621-\u064A]{2,}")
    TANWEEN_GLUED_RE = re.compile(r"[\u0621-\u064A]+ًا[\u0621-\u064A]{2,}")
    HAMZA_COMMA_RE = re.compile(r"[\u0621-\u064A]{2,}اء(?=\s|$)")

    for tid, row in terms.items():
        for bk in ("shamil", "sano", "nashaa"):
            entry = row.get(bk)
            if not isinstance(entry, dict):
                continue
            texts = [("body", str(entry.get("text", "")))]
            for fn in entry.get("footnotes") or []:
                texts.append((f"fn{fn.get('num')}", str(fn.get("text", ""))))

            for loc, txt in texts:
                # Mask clean Sano parenthesized English before scanning ASCII symbols
                txt_ar = re.sub(r"\([A-Za-z][A-Za-z0-9\s,\-\/'\.;:&]{2,}\)", " ", txt) if bk == "sano" else txt
                txt_ar = re.sub(r"\{\{FN:\d+\}\}", "", txt_ar)

                for m in STRAY_ASCII_RE.finditer(txt_ar):
                    stats[f"{bk}_stray_ascii"] += 1
                    stats["total_stray_ascii"] += 1
                    if len(bad_ascii_examples) < 30:
                        bad_ascii_examples.append({"tid": tid, "bk": bk, "loc": loc, "ch": m.group(0), "ctx": txt_ar[max(0, m.start()-20):m.end()+20].replace("\n", " ")})

                for m in REPEAT_AR_RE.finditer(txt_ar):
                    stats[f"{bk}_repeat_ar"] += 1
                    stats["total_repeat_ar"] += 1
                    if len(repeat_char_examples) < 30:
                        repeat_char_examples.append({"tid": tid, "bk": bk, "loc": loc, "m": m.group(0), "ctx": txt_ar[max(0, m.start()-20):m.end()+20].replace("\n", " ")})

                for m in CONFLICT_PUNCT_RE.finditer(txt_ar):
                    stats[f"{bk}_conflict_punct"] += 1
                    stats["total_conflict_punct"] += 1
                    if len(conflict_punct_examples) < 30:
                        conflict_punct_examples.append({"tid": tid, "bk": bk, "loc": loc, "m": m.group(0), "ctx": txt_ar[max(0, m.start()-20):m.end()+20].replace("\n", " ")})

                if loc == "body":
                    for m in STRAY_BULLET_ZERO_RE.finditer(txt_ar):
                        # Ignore numbered lists like "1 - " or dates
                        if not re.match(r"^\s*1\s*[\-\)]", m.group(0)):
                            stats[f"{bk}_stray_01"] += 1
                            stats["total_stray_01"] += 1
                            if len(stray_zero_one_examples) < 30:
                                stray_zero_one_examples.append({"tid": tid, "bk": bk, "m": m.group(0), "ctx": txt_ar[max(0, m.start()-15):m.end()+25].replace("\n", " ")})

                    for p in re.split(r"\n\n+", txt_ar):
                        if p.count("«") != p.count("»"):
                            stats[f"{bk}_unbalanced_quotes"] += 1
                            stats["total_unbalanced_quotes"] += 1
                            if len(unbalanced_quote_examples) < 25:
                                unbalanced_quote_examples.append({"tid": tid, "bk": bk, "open": p.count("«"), "close": p.count("»"), "ctx": p[:120]})
                        # Check short fragmented garble paragraphs (3+ 1-2 char tokens, or short non-lexicon lines)
                        toks = p.strip().split()
                        if 1 <= len(toks) <= 6 and len(p.strip()) <= 35:
                            short_ar = sum(1 for t in toks if len(strip_diac(t)) <= 2 and re.search(r"[\u0621-\u064A]", t))
                            if short_ar >= 3 or (len(toks) == 1 and strip_diac(toks[0]) not in enc_valid and len(strip_diac(toks[0])) <= 7):
                                stats[f"{bk}_short_garble_para"] += 1
                                if len(short_garble_lines) < 35:
                                    short_garble_lines.append({"tid": tid, "bk": bk, "p": p.strip()})

                for m in LEAD_DIAC_RE.finditer(txt_ar):
                    leading_diac_words[m.group(0)] += 1
                for m in TANWEEN_GLUED_RE.finditer(txt_ar):
                    tanween_glued_words[m.group(0)] += 1
                for m in HAMZA_COMMA_RE.finditer(strip_diac(txt_ar)):
                    w = m.group(0)
                    if w not in enc_valid and norm_alef(w) not in enc_alef:
                        hamza_comma_suspects[w] += 1

                for w in AR_WORD_RE.findall(strip_diac(txt_ar)):
                    all_words[w] += 1
                    if w not in word_examples and w not in enc_valid:
                        word_examples[w] = [f"#{tid}:{bk}:{loc}"]

    # Find OOV words: not in Encyclopedia lexicon AND rejected by Hunspell-ar!
    cand_oov = [w for w in all_words if w not in enc_valid and norm_alef(w) not in enc_alef]
    hunspell_invalid = hunspell_check_batch(cand_oov)
    oov_ranked = sorted(
        [(w, all_words[w], word_examples.get(w, [])[:2]) for w in hunspell_invalid],
        key=lambda x: (-x[1], x[0]),
    )

    total_tokens = sum(all_words.values())
    oov_tokens = sum(c for _, c, _ in oov_ranked)

    report = {
        "totalWordsScanned": total_tokens,
        "uniqueWordsScanned": len(all_words),
        "encLexiconSize": len(enc_valid),
        "oovUniqueCount": len(oov_ranked),
        "oovTokenCount": oov_tokens,
        "oovRatePct": round(100.0 * oov_tokens / max(total_tokens, 1), 3),
        "stats": dict(stats),
        "leadingDiacriticCount": sum(leading_diac_words.values()),
        "topLeadingDiacritic": leading_diac_words.most_common(40),
        "tanweenGluedCount": sum(tanween_glued_words.values()),
        "topTanweenGlued": tanween_glued_words.most_common(40),
        "hamzaCommaSuspectsCount": sum(hamza_comma_suspects.values()),
        "topHamzaCommaSuspects": hamza_comma_suspects.most_common(50),
        "topOovWords": oov_ranked[:200],
        "sampleBadAscii": bad_ascii_examples[:20],
        "sampleRepeatAr": repeat_char_examples[:20],
        "sampleConflictPunct": conflict_punct_examples[:20],
        "sampleStray01": stray_zero_one_examples[:20],
        "sampleUnbalancedQuotes": unbalanced_quote_examples[:15],
        "sampleShortGarbleLines": short_garble_lines[:25],
    }

    LEXICON_OUT.write_text(json.dumps(dict(enc_lex), ensure_ascii=False), encoding="utf-8")
    DIAG_OUT.parent.mkdir(parents=True, exist_ok=True)
    DIAG_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n=== ROUND 2 COMPREHENSIVE DIAGNOSTIC REPORT ===")
    print(f"Total words scanned   : {total_tokens:,} ({len(all_words):,} unique)")
    print(f"OOV words (Enc+Hun)   : {oov_tokens:,} tokens ({len(oov_ranked):,} unique, {report['oovRatePct']}%)")
    print(f"Stray ASCII symbols   : {stats['total_stray_ascii']} (shamil={stats['shamil_stray_ascii']}, sano={stats['sano_stray_ascii']}, nashaa={stats['nashaa_stray_ascii']})")
    print(f"Repeated Arabic chars : {stats['total_repeat_ar']}")
    print(f"Conflicting punct     : {stats['total_conflict_punct']}")
    print(f"Stray 0/1 bullets     : {stats['total_stray_01']} (shamil={stats['shamil_stray_01']}, sano={stats['sano_stray_01']}, nashaa={stats['nashaa_stray_01']})")
    print(f"Unbalanced «...» paras: {stats['total_unbalanced_quotes']}")
    print(f"Leading-diacritic errs: {report['leadingDiacriticCount']} ({len(leading_diac_words)} unique)")
    print(f"Tanween-glued words   : {report['tanweenGluedCount']} ({len(tanween_glued_words)} unique)")
    print(f"Hamza-comma suspects  : {report['hamzaCommaSuspectsCount']} ({len(hamza_comma_suspects)} unique)")
    print("Top 30 OOV words:", [(w, c) for w, c, _ in oov_ranked[:30]])
    print("Top 20 Hamza-comma suspects:", hamza_comma_suspects.most_common(20))
    print("Top 20 Leading-diacritic:", leading_diac_words.most_common(20))


def main() -> int:
    enc_lex = build_encyclopedia_lexicon()
    run_diagnostic(enc_lex)
    return 0


if __name__ == "__main__":
    sys.exit(main())
