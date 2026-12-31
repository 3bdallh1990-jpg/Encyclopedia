#!/usr/bin/env python3
"""
Build Contextual Word N-gram Language Model (`/tmp/enc_ngram_lm.json`) from
the Encyclopedia's verified classical Usul corpus:
  - data/mutairi_810/
  - data/shuruh_810/
  - data/tatawwur_810/
  - data/terms_ajam/
  - data/usul-terms-data.js

Provides `ContextualLM` for detecting contextually anomalous words even when
valid standalone in Arabic (e.g. `هر`/`هز` -> `هو`, `لا يح` -> `لا يصح`,
`كن باعتبار` -> `كل باعتبار`, `زيل إن` -> `زيد فإنه`, `ابن تيمية كله` ->
`ابن تيمية رحمه الله`, stray `ض` / `ل` / `إ:`).
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LM_OUT = Path("/tmp/enc_ngram_lm.json")

DIAC_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
SENT_SPLIT_RE = re.compile(r"[\n\.\!\؟\؛\:\«\»﴿﴾\(\)\[\]]+")
WORD_RE = re.compile(r"[\u0621-\u064A]{1,}")

CORPUS_DIRS = [
    REPO_ROOT / "data" / "mutairi_810",
    REPO_ROOT / "data" / "shuruh_810",
    REPO_ROOT / "data" / "tatawwur_810",
    REPO_ROOT / "data" / "terms_ajam",
]
EXTRA_FILES = [
    REPO_ROOT / "data" / "usul-terms-data.js",
]


def norm_word(w: str) -> str:
    w = DIAC_RE.sub("", w)
    w = re.sub(r"[أإآٱ]", "ا", w)
    w = w.replace("ى", "ي").replace("ة", "ه")
    return w


def iter_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, list):
        for x in obj:
            yield from iter_strings(x)
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from iter_strings(v)


def extract_texts_from_file(p: Path):
    txt = p.read_text(encoding="utf-8", errors="ignore")
    if p.suffix == ".json":
        try:
            yield from iter_strings(json.loads(txt))
            return
        except Exception:
            pass
    # JS data file: strip ASCII identifiers/keys, yield Arabic spans
    yield txt


def build_lm() -> dict:
    unigrams: Counter[str] = Counter()
    bigrams: Counter[str] = Counter()
    trigrams: Counter[str] = Counter()
    files: list[Path] = []
    for d in CORPUS_DIRS:
        if d.exists():
            files.extend(sorted(d.rglob("*.json")))
            files.extend(sorted(d.rglob("*.js")))
    for f in EXTRA_FILES:
        if f.exists():
            files.append(f)

    print(f"[ngram-lm] Indexing {len(files)} verified Encyclopedia corpus files...")
    for f in files:
        for chunk in extract_texts_from_file(f):
            if not re.search(r"[\u0621-\u064A]{3}", chunk):
                continue
            for sent in SENT_SPLIT_RE.split(chunk):
                toks = [norm_word(w) for w in WORD_RE.findall(sent)]
                if len(toks) < 2:
                    continue
                for w in toks:
                    unigrams[w] += 1
                for i in range(len(toks) - 1):
                    bigrams[f"{toks[i]} {toks[i+1]}"] += 1
                for i in range(len(toks) - 2):
                    trigrams[f"{toks[i]} {toks[i+1]} {toks[i+2]}"] += 1

    total_toks = sum(unigrams.values())
    # Prune rare bigrams/trigrams to keep LM compact and super fast (< 25 MB)
    u_keep = {k: v for k, v in unigrams.items() if v >= 2}
    b_keep = {k: v for k, v in bigrams.items() if v >= 3}
    t_keep = {k: v for k, v in trigrams.items() if v >= 4}

    payload = {
        "totalTokens": total_toks,
        "unigramCount": len(u_keep),
        "bigramCount": len(b_keep),
        "trigramCount": len(t_keep),
        "unigrams": u_keep,
        "bigrams": b_keep,
        "trigrams": t_keep,
    }
    LM_OUT.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(
        f"[ngram-lm] Saved {LM_OUT} ({LM_OUT.stat().st_size/1e6:.1f} MB): "
        f"tokens={total_toks:,}, unigrams={len(u_keep):,}, bigrams={len(b_keep):,}, trigrams={len(t_keep):,}"
    )
    return payload


class ContextualLM:
    """Fast interpolated bigram/trigram scorer for detecting contextual OCR corruption."""

    # High-precision visual OCR confusion candidates for contextual disambiguation
    CONTEXT_CONFUSIONS: dict[str, list[str]] = {
        "هر": ["هو"],
        "هز": ["هو"],
        "هذ": ["هذا", "هو"],
        "يح": ["يصح"],
        "كن": ["كل"],
        "زيل": ["زيد"],
        "لى": ["على", "إلى", "في"],
        "ار": ["أو", "في"],
        "ض": ["في"],
        "فى": ["في"],
        "فىه": ["فيه"],
        "فل": ["فعل", "في"],
        "كله": ["رحمه الله"],
        "كلله": ["ﷺ", "رحمه الله"],
        "الذهي": ["الذهن", "الذهني"],
        "جزتبات": ["جزئيات"],
        "الركيبية": ["التركيبية"],
        "لكي": ["الكلي"],
        "جنع": ["يمنع"],
    }

    def __init__(self, lm_path: Path = LM_OUT) -> None:
        data = json.loads(lm_path.read_text(encoding="utf-8"))
        self.total = float(data["totalTokens"])
        self.u: dict[str, int] = data["unigrams"]
        self.b: dict[str, int] = data["bigrams"]
        self.t: dict[str, int] = data["trigrams"]

    def log_pair(self, w1: str, w2: str) -> float:
        c1 = self.u.get(w1, 0)
        c12 = self.b.get(f"{w1} {w2}", 0)
        c2 = self.u.get(w2, 0)
        p_bi = (c12 / c1) if c1 > 0 else 0.0
        p_uni = (c2 + 0.5) / (self.total + 1e5)
        return math.log(0.75 * p_bi + 0.25 * p_uni)

    def log_triple(self, w1: str, w2: str, w3: str) -> float:
        c12 = self.b.get(f"{w1} {w2}", 0)
        c123 = self.t.get(f"{w1} {w2} {w3}", 0)
        p_tri = (c123 / c12) if c12 > 0 else 0.0
        p_bi = math.exp(self.log_pair(w2, w3))
        return math.log(0.65 * p_tri + 0.35 * p_bi)

    def score_replacement(self, left: str | None, target: str, right: str | None) -> float:
        """Compute contextual log-likelihood of `target` between `left` and `right`."""
        sc = 0.0
        if left:
            sc += self.log_pair(left, target)
        if right:
            sc += self.log_pair(target, right)
        if left and right:
            sc += self.log_triple(left, target, right)
        return sc

    def scan_contextual_anomalies(self, text: str) -> list[dict]:
        """Flag contextually broken tokens (isolated 1-char junk, high-gain N-gram swaps, low-support chains)."""
        anomalies: list[dict] = []
        # Skip Qur'anic blocks
        cleaned = re.sub(r"﴿[^﴾]+﴾", " ", text)
        cleaned = re.sub(r"\{\{FN:\d+\}\}", " ", cleaned)
        cleaned = re.sub(r"\([A-Za-z][A-Za-z0-9\s,\-\/'\.;:&]{2,}\)", " ", cleaned)

        for sent in SENT_SPLIT_RE.split(cleaned):
            raw_toks = WORD_RE.findall(DIAC_RE.sub("", sent))
            if len(raw_toks) < 3:
                continue
            ntoks = [norm_word(w) for w in raw_toks]
            for i, (rw, nw) in enumerate(zip(raw_toks, ntoks)):
                left = ntoks[i - 1] if i > 0 else None
                right = ntoks[i + 1] if i + 1 < len(ntoks) else None
                # 1. Stray single-letter Arabic junk mid-sentence (excluding valid و، ب، ف، ل، أ، م، ص، ق، هـ، ج)
                if len(nw) == 1 and nw not in ("و", "م", "ص", "ج", "ق", "ه", "ا"):
                    anomalies.append({
                        "kind": "stray_single_char",
                        "word": rw,
                        "context": " ".join(raw_toks[max(0, i - 2):min(len(raw_toks), i + 3)]),
                    })
                    continue
                # 2. Known contextual OCR confusion check via N-gram gain
                cands = self.CONTEXT_CONFUSIONS.get(nw)
                if cands:
                    cur_sc = self.score_replacement(left, nw, right)
                    best_c = None
                    best_gain = 0.0
                    for cand in cands:
                        c_norm = norm_word(cand.split()[0])
                        cand_sc = self.score_replacement(left, c_norm, right)
                        gain = cand_sc - cur_sc
                        if gain > best_gain:
                            best_gain = gain
                            best_c = cand
                    if best_c and best_gain >= 3.2:
                        anomalies.append({
                            "kind": "ngram_confusion",
                            "word": rw,
                            "suggest": best_c,
                            "gain": round(best_gain, 2),
                            "context": " ".join(raw_toks[max(0, i - 2):min(len(raw_toks), i + 3)]),
                        })
        return anomalies


if __name__ == "__main__":
    build_lm()
