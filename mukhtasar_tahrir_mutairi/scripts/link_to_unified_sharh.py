#!/usr/bin/env python3
"""Link numbered Mukhtasar al-Tahrir (al-Mutairi edition) to Unified Sharh (135 active parents / 491 active sub-issues).

Generates:
  1. data/unified/mukhtasar_mutairi_link_map.json
  2. mukhtasar_tahrir_mutairi/linking_report.md (Markdown without tables)

Read-only with respect to PDFs, unified_sharh_pipeline.py, bundles, and index.html.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
MUTAIRI_JSON = REPO_ROOT / "mukhtasar_tahrir_mutairi" / "mukhtasar_tahrir_numbered.json"
CANONICAL_ORDER_JSON = REPO_ROOT / "data" / "unified" / "canonical_order.json"
BUNDLES_DIR = REPO_ROOT / "data" / "unified" / "bundles"
OUT_LINK_MAP = REPO_ROOT / "data" / "unified" / "mukhtasar_mutairi_link_map.json"
OUT_LINK_MAP_JS = REPO_ROOT / "data" / "unified" / "mukhtasar_mutairi_link_map.js"
OUT_REPORT_MD = REPO_ROOT / "mukhtasar_tahrir_mutairi" / "linking_report.md"

# Diacritics, tatweel, Quranic annotation marks, zero-width chars
ARABIC_DIACRITICS_RE = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640\u200c-\u200f\ufeff]")
# Structural markers in Mutairi matn_text like (1), (9-16), 1), 1-, 1., [مطبوعة في الأصل (2)]
STRUCT_MARKERS_RE = re.compile(
    r"\[[^\]]*\]|\(\d+(?:\s*[-–]\s*\d+)?\)|\b\d+\s*[)\-.]|[=«»\"'“”‘’﴿﴾()\[\]{}،؛:.؟!…/\\—–\-*•]+"
)
# Common non-content editorial labels sometimes prepended in Sharh matn excerpts
PREFIX_HEADERS_RE = re.compile(
    r"^(?:مقدمه|فصل|باب|تنبيه|فايده|فوايد|خاتمه|مساله|الحروف|الاحكام|المنطوق والمفهوم|الاستدلال|ترتيب الادله والتعادل والتعارض والترجيح)\s+"
)


def normalize_arabic(text: str) -> str:
    """Normalize Arabic text for comparison only (never mutates original stored text)."""
    if not text:
        return ""
    t = ARABIC_DIACRITICS_RE.sub("", text)
    # Remove structural numbering & punctuation
    t = STRUCT_MARKERS_RE.sub(" ", t)
    # Normalize orthographic variants
    t = (
        t.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ٱ", "ا")
        .replace("ى", "ي")
        .replace("ة", "ه")
        .replace("ؤ", "و")
        .replace("ئ", "ي")
        .replace("كـ", "ك")
    )
    # Keep Arabic letters and spaces only
    t = re.sub(r"[^\u0621-\u064a\s]", " ", t)
    # Normalize common compound spellings (لا بد <-> لابد, ان لا <-> الا)
    t = re.sub(r"\bلا\s+بد\b", "لابد", t)
    t = re.sub(r"\bو\s+لا\b", "ولا", t)
    t = re.sub(r"\bك\s+(?=\S)", "ك", t)
    t = re.sub(r"\bو\s+(?=\S)", "و", t)
    t = re.sub(r"\bف\s+(?=\S)", "ف", t)
    t = re.sub(r"\bب\s+(?=\S)", "ب", t)
    t = re.sub(r"\bل\s+(?=\S)", "ل", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def stem_light(tok: str) -> str:
    """Very light clitic stripping (leading و/ف/ال) for robust fuzzy token matching."""
    t = tok
    if len(t) > 3 and t[0] in ("و", "ف"):
        t = t[1:]
    if len(t) > 4 and t.startswith("ال"):
        t = t[2:]
    return t


def tokenize(text: str) -> list[str]:
    norm = normalize_arabic(text)
    if not norm:
        return []
    return norm.split()


def flatten_sub_items(sub_items: list[dict]) -> list[dict]:
    out = []
    for item in sub_items:
        out.append({"code": item["code"], "text": item["text"]})
        children = item.get("children") or []
        if children:
            out.extend(flatten_sub_items(children))
    return out


def load_mutairi_units() -> tuple[dict, list[dict], list[dict]]:
    """Load Mutairi database and build ordered units (intro + 810 issues + outro) plus global token stream."""
    data = json.loads(MUTAIRI_JSON.read_text(encoding="utf-8"))
    units: list[dict] = []

    # Intro section (p. 20)
    intro = data.get("intro_section")
    if intro:
        intro_text = " ".join(p["text"] for p in intro.get("parts", []))
        units.append({
            "unit_id": "intro",
            "kind": "intro",
            "issue_number": None,
            "book_or_bab": "مقدمة المتن",
            "chapter_or_fasl": "مقدمة المتن",
            "title": intro["title"],
            "mutairi_marginal_title": "مقدمة المتن / مادة المتن / اصطلاح الماتن",
            "printed_pages": intro["printed_pages"],
            "matn_text": intro_text,
            "norm_text": normalize_arabic(intro_text),
            "tokens": tokenize(intro_text),
            "stems": [stem_light(w) for w in tokenize(intro_text)],
            "sub_items_flat": [
                {"code": f"intro.{idx}", "text": p["text"], "tokens": tokenize(p["text"]), "stems": [stem_light(w) for w in tokenize(p["text"])]}
                for idx, p in enumerate(intro.get("parts", []), start=1)
            ],
        })

    # Numbered issues 1..810
    for iss in data["issues"]:
        toks = tokenize(iss["matn_text"])
        flat_subs = []
        for si in flatten_sub_items(iss.get("sub_items") or []):
            stoks = tokenize(si["text"])
            flat_subs.append({
                "code": si["code"],
                "text": si["text"],
                "tokens": stoks,
                "stems": [stem_light(w) for w in stoks],
            })
        units.append({
            "unit_id": str(iss["issue_number"]),
            "kind": "issue",
            "issue_number": iss["issue_number"],
            "book_or_bab": iss["book_or_bab"],
            "chapter_or_fasl": iss["chapter_or_fasl"],
            "title": iss["title"],
            "mutairi_marginal_title": iss.get("mutairi_marginal_title", ""),
            "printed_pages": iss["printed_pages"],
            "matn_text": iss["matn_text"],
            "norm_text": normalize_arabic(iss["matn_text"]),
            "tokens": toks,
            "stems": [stem_light(w) for w in toks],
            "sub_items_flat": flat_subs,
        })

    # Outro section (p. 291)
    outro = data.get("outro_section")
    if outro:
        otoks = tokenize(outro["text"])
        units.append({
            "unit_id": "outro",
            "kind": "outro",
            "issue_number": None,
            "book_or_bab": "خاتمة الكتاب",
            "chapter_or_fasl": "خاتمة الكتاب",
            "title": outro["title"],
            "mutairi_marginal_title": "الخاتمة",
            "printed_pages": outro["printed_pages"],
            "matn_text": outro["text"],
            "norm_text": normalize_arabic(outro["text"]),
            "tokens": otoks,
            "stems": [stem_light(w) for w in otoks],
            "sub_items_flat": [],
        })

    # Build global token stream mapping every token index -> unit index
    stream: list[dict] = []
    for u_idx, u in enumerate(units):
        u["stream_start"] = len(stream)
        for local_i, (tok, st) in enumerate(zip(u["tokens"], u["stems"])):
            stream.append({"tok": tok, "stem": st, "u_idx": u_idx, "local_i": local_i})
        u["stream_end"] = len(stream)

    return data, units, stream


def load_unified_sharh_active() -> tuple[dict, list[dict]]:
    """Load all 135 active parent issues and 491 active sub-issues in canonical order."""
    co = json.loads(CANONICAL_ORDER_JSON.read_text(encoding="utf-8"))
    section_by_parent: dict[int, dict] = {}
    for sec in co["sections"]:
        for pid in sec["parentIds"]:
            section_by_parent[pid] = sec

    parents_raw: dict[int, dict] = {}
    for wf in sorted(BUNDLES_DIR.glob("wave*.js")):
        txt = wf.read_text(encoding="utf-8")
        m = re.search(r"Object\.assign\(window\.UNIFIED_SHARH_V2,\s*(\{.*\})\)\s*;?\s*$", txt, flags=re.S)
        if not m:
            raise RuntimeError(f"Could not parse bundle: {wf}")
        obj = json.loads(m.group(1))
        for pid_str, pdata in obj.items():
            parents_raw[int(pid_str)] = pdata

    active_subs: list[dict] = []
    active_parent_ids: set[int] = set()

    for order_idx, pid in enumerate(co["parentOrder"]):
        pdata = parents_raw[pid]
        pinfo = pdata["parentIssue"]
        sec = section_by_parent.get(pid, {})
        for s in pdata.get("subIssues", []):
            if s.get("mergedInto"):
                continue
            active_parent_ids.add(pid)
            matn = ((s.get("elements") or {}).get("fakk_wa_surah") or {}).get("matn", "")
            active_subs.append({
                "canonical_index": len(active_subs) + 1,
                "parent_order_pos": order_idx,
                "wave_id": sec.get("waveId", ""),
                "section_id": sec.get("id", ""),
                "section_title": sec.get("title", ""),
                "parent_id": pid,
                "parent_bab": pinfo.get("bab", ""),
                "parent_short_title": pinfo.get("shortTitle", ""),
                "parent_title": pinfo.get("title", ""),
                "sub_id": s["id"],
                "sub_index": s.get("index"),
                "short_title": s.get("shortTitle", ""),
                "title": s.get("title", ""),
                "matn": matn,
            })

    meta = {
        "total_parents": len(parents_raw),
        "active_parents": len(active_parent_ids),
        "active_sub_issues": len(active_subs),
    }
    return meta, active_subs


def build_ngram_index(stream: list[dict], n: int = 3) -> dict[tuple[str, ...], list[int]]:
    idx: dict[tuple[str, ...], list[int]] = defaultdict(list)
    stems = [x["stem"] for x in stream]
    for i in range(len(stems) - n + 1):
        idx[tuple(stems[i : i + n])].append(i)
    return idx


def split_matn_clauses(raw_matn: str) -> list[str]:
    """Split a Sharh matn excerpt on ellipsis (... / …) or spaced dashes (— / – / -)."""
    parts = re.split(r"(?:\.{3,}|…|\s+[—–\-]\s+)", raw_matn)
    cleaned = []
    for p in parts:
        toks = tokenize(p)
        if toks:
            cleaned.append(p)
    return cleaned if cleaned else [raw_matn]


def split_subclauses_for_stitched(clause: str) -> list[str]:
    """Split a stitched multi-sentence clause on Arabic punctuation (؛ ، . :) grouping tiny pieces."""
    raw_parts = re.split(r"[؛،.]+", clause)
    merged: list[str] = []
    buf: list[str] = []
    buf_toks = 0
    for p in raw_parts:
        t = tokenize(p)
        if not t:
            continue
        buf.append(p.strip())
        buf_toks += len(t)
        if buf_toks >= 5:
            merged.append(" ".join(buf))
            buf = []
            buf_toks = 0
    if buf:
        if merged and buf_toks < 3:
            merged[-1] = merged[-1] + " " + " ".join(buf)
        else:
            merged.append(" ".join(buf))
    return merged


def align_clause_to_stream(
    clause_stems: list[str],
    stream_stems: list[str],
    tri_idx: dict[tuple[str, ...], list[int]],
    bi_idx: dict[tuple[str, ...], list[int]],
    expected_pos: int | None = None,
) -> tuple[int, int, float, int]:
    """Find best contiguous span [s_start, s_end) in stream matching clause_stems.

    Returns (s_start, s_end, score_recall, matched_count).
    """
    L = len(clause_stems)
    if L == 0:
        return (0, 0, 0.0, 0)

    # Strip leading single header token if it's purely a section label (e.g. 'فصل', 'باب', 'مقدمه', 'خاتمه')
    work = clause_stems
    if L >= 3 and work[0] in ("فصل", "باب", "مقدمه", "خاتمه", "تنبيه", "فايده"):
        work = work[1:]
    Lw = len(work)

    # Gather candidate start positions using trigrams (then bigrams for short clauses or fallback)
    diag_votes: dict[int, int] = defaultdict(int)
    if Lw >= 3:
        for i in range(Lw - 2):
            key = (work[i], work[i + 1], work[i + 2])
            hits = tri_idx.get(key)
            if hits and len(hits) <= 50:
                for h in hits:
                    b = (h - i) // 4 * 4
                    diag_votes[b] += 3
    if not diag_votes or Lw < 5:
        for i in range(max(0, Lw - 1)):
            if i + 1 < Lw:
                key = (work[i], work[i + 1])
                hits = bi_idx.get(key)
                if hits and len(hits) <= 80:
                    for h in hits:
                        b = (h - i) // 4 * 4
                        diag_votes[b] += 1

    # Fallback: search single stems near expected_pos
    if not diag_votes:
        if expected_pos is not None:
            lo = max(0, expected_pos - 500)
            hi = min(len(stream_stems), expected_pos + 500)
        else:
            lo, hi = 0, len(stream_stems)
        for i, st in enumerate(work):
            for pos in range(lo, hi):
                if stream_stems[pos] == st:
                    b = (pos - i) // 4 * 4
                    diag_votes[b] += 1

    if not diag_votes:
        return (0, 0, 0.0, 0)

    # Evaluate top 30 candidate anchor buckets with exact SequenceMatcher
    top_buckets = sorted(
        diag_votes.items(),
        key=lambda kv: (kv[1], -(abs(kv[0] - expected_pos) if expected_pos is not None else 0)),
        reverse=True,
    )[:30]

    best = (0, 0, 0.0, 0, -1e9)  # (start, end, recall, matched, composite)
    total_len = len(stream_stems)

    for bucket_start, _votes in top_buckets:
        pad = max(14, int(Lw * 0.55))
        win_start = max(0, bucket_start - pad)
        win_end = min(total_len, bucket_start + Lw + pad + 16)
        window = stream_stems[win_start:win_end]

        sm = SequenceMatcher(None, work, window, autojunk=False)
        blocks = [b for b in sm.get_matching_blocks() if b.size > 0]
        if not blocks:
            continue

        if len(blocks) > 1:
            best_sub = None
            for i in range(len(blocks)):
                m_sum = 0
                for j in range(i, len(blocks)):
                    m_sum += blocks[j].size
                    span_w = (blocks[j].b + blocks[j].size) - blocks[i].b
                    span_q = (blocks[j].a + blocks[j].size) - blocks[i].a
                    extra = max(0, span_w - span_q - 8)
                    val = m_sum - 0.20 * extra
                    if best_sub is None or val > best_sub[0]:
                        best_sub = (val, i, j, m_sum)
            _, bi_i, bi_j, matched = best_sub
            core_blocks = blocks[bi_i : bi_j + 1]
        else:
            core_blocks = blocks
            matched = sum(b.size for b in core_blocks)

        s_start = win_start + core_blocks[0].b
        s_end = win_start + core_blocks[-1].b + core_blocks[-1].size
        recall = matched / Lw
        span_len = max(1, s_end - s_start)
        precision = matched / span_len

        prox_bonus = 0.0
        if expected_pos is not None:
            dist = abs(s_start - expected_pos)
            if dist < 350:
                prox_bonus = 0.07 * (1.0 - dist / 350.0)
            elif dist < 1500:
                prox_bonus = 0.025 * (1.0 - dist / 1500.0)

        composite = 0.65 * recall + 0.35 * precision + prox_bonus
        if composite > best[4]:
            best = (s_start, s_end, recall, matched, composite)

    return (best[0], best[1], best[2], best[3])


def align_matn_to_stream(
    raw_matn: str,
    stream_stems: list[str],
    tri_idx: dict[tuple[str, ...], list[int]],
    bi_idx: dict[tuple[str, ...], list[int]],
    expected_pos: int | None,
) -> tuple[list[str], list[tuple[int, int, float, int, list[str]]], int, int]:
    """Align a Sharh matn excerpt (including multi-clause & stitched excerpts) against stream_stems."""
    clauses = split_matn_clauses(raw_matn)
    all_clause_stems: list[str] = []
    clause_spans: list[tuple[int, int, float, int, list[str]]] = []
    total_q_tokens = 0
    total_matched = 0

    cur_expected = expected_pos
    for cl in clauses:
        stems = [stem_light(w) for w in tokenize(cl)]
        if not stems:
            continue
        all_clause_stems.extend(stems)
        s_start, s_end, recall, matched = align_clause_to_stream(
            stems, stream_stems, tri_idx, bi_idx, expected_pos=cur_expected
        )
        eff_len = len(stems) - (
            1 if len(stems) >= 3 and stems[0] in ("فصل", "باب", "مقدمه", "خاتمه", "تنبيه", "فايده") else 0
        )

        # If a long clause scored < 0.72, it may stitch non-contiguous sentences (skipping examples/branches);
        # try splitting into sub-clauses and aligning each!
        if recall < 0.72 and len(stems) >= 9:
            subclauses = split_subclauses_for_stitched(cl)
            if len(subclauses) >= 2:
                sc_spans = []
                sc_q = 0
                sc_m = 0
                sc_exp = cur_expected
                for sc in subclauses:
                    sc_stems = [stem_light(w) for w in tokenize(sc)]
                    if not sc_stems:
                        continue
                    ss, se, srec, smat = align_clause_to_stream(
                        sc_stems, stream_stems, tri_idx, bi_idx, expected_pos=sc_exp
                    )
                    sc_eff = len(sc_stems) - (
                        1 if len(sc_stems) >= 3 and sc_stems[0] in ("فصل", "باب", "مقدمه", "خاتمه", "تنبيه", "فايده") else 0
                    )
                    sc_q += max(1, sc_eff)
                    if (srec >= 0.55 and smat >= 2) or (len(sc_stems) <= 3 and srec >= 0.66 and smat >= 2):
                        sc_spans.append((ss, se, srec, smat, sc_stems))
                        sc_m += smat
                        sc_exp = se
                if sc_spans and (sc_m / max(1, sc_q)) > recall + 0.08:
                    total_q_tokens += sc_q
                    total_matched += sc_m
                    clause_spans.extend(sc_spans)
                    cur_expected = sc_spans[-1][1]
                    continue

        total_q_tokens += max(1, eff_len)
        if (recall >= 0.40 and matched >= 2) or (len(stems) <= 3 and recall >= 0.66 and matched >= 1):
            clause_spans.append((s_start, s_end, recall, matched, stems))
            total_matched += matched
            cur_expected = s_end

    return all_clause_stems, clause_spans, total_q_tokens, total_matched


def match_sub_items_in_unit(clause_stems_all: list[str], unit: dict) -> list[str]:
    """Identify which specific sub-item codes inside a Mutairi unit are matched by clause_stems_all."""
    subs = unit.get("sub_items_flat") or []
    if not subs:
        return []
    q_set = set(clause_stems_all)
    q_str = " ".join(clause_stems_all)
    matched_codes: list[str] = []
    for si in subs:
        stems = si["stems"]
        if not stems:
            continue
        s_str = " ".join(stems)
        if len(stems) >= 2 and s_str in q_str:
            matched_codes.append(si["code"])
            continue
        overlap = sum(1 for w in stems if w in q_set)
        ratio = overlap / len(stems)
        if (len(stems) >= 3 and ratio >= 0.70) or (len(stems) <= 2 and ratio == 1.0):
            matched_codes.append(si["code"])
    return matched_codes


def main() -> None:
    mutairi_data, units, stream = load_mutairi_units()
    sharh_meta, active_subs = load_unified_sharh_active()

    stream_stems = [x["stem"] for x in stream]
    tri_idx = build_ngram_index(stream, n=3)
    bi_idx = build_ngram_index(stream, n=2)

    total_stream_len = len(stream_stems)
    total_subs = len(active_subs)

    # Pass 1: initial global alignment (with gentle linear expected position)
    prelim_results = []
    for idx, sub in enumerate(active_subs):
        expected_pos = int((idx / max(1, total_subs)) * total_stream_len)
        all_clause_stems, clause_spans, total_q_tokens, total_matched = align_matn_to_stream(
            sub["matn"], stream_stems, tri_idx, bi_idx, expected_pos=expected_pos
        )
        prelim_results.append((sub, all_clause_stems, clause_spans, total_q_tokens, total_matched))

    # Pass 2: refine any lower-scoring match using actual neighbor anchor positions!
    anchors: list[int | None] = []
    for _sub, _stems, spans, q_tot, m_tot in prelim_results:
        if spans and (m_tot / max(1, q_tot)) >= 0.72:
            anchors.append(spans[0][0])
        else:
            anchors.append(None)

    refined_results = []
    for idx, (sub, all_clause_stems, clause_spans, total_q_tokens, total_matched) in enumerate(prelim_results):
        cov_sharh = total_matched / max(1, total_q_tokens)
        if cov_sharh < 0.78:
            left_a = next((anchors[j] for j in range(idx - 1, -1, -1) if anchors[j] is not None), None)
            right_a = next((anchors[j] for j in range(idx + 1, len(anchors)) if anchors[j] is not None), None)
            if left_a is not None and right_a is not None and left_a <= right_a:
                exp = (left_a + right_a) // 2
            elif left_a is not None:
                exp = left_a + 30
            elif right_a is not None:
                exp = max(0, right_a - 30)
            else:
                exp = None
            if exp is not None:
                new_stems, new_spans, new_q, new_m = align_matn_to_stream(
                    sub["matn"], stream_stems, tri_idx, bi_idx, expected_pos=exp
                )
                if (new_m / max(1, new_q)) > cov_sharh:
                    all_clause_stems, clause_spans, total_q_tokens, total_matched = new_stems, new_spans, new_q, new_m

        refined_results.append((sub, all_clause_stems, clause_spans, total_q_tokens, total_matched))

    # Map matched spans to Mutairi units + sub-items and determine confidence
    sub_links: list[dict] = []
    unit_to_sub_ids: dict[str, list[str]] = defaultdict(list)

    for sub, all_clause_stems, clause_spans, total_q_tokens, total_matched in refined_results:
        cov_sharh = round(total_matched / max(1, total_q_tokens), 4)

        # Count matched stream positions per Mutairi unit (deduplicated by stream pos)
        matched_positions: set[int] = set()
        for s_start, s_end, _rec, _m, cl_stems in clause_spans:
            win = stream_stems[s_start:s_end]
            work = (
                cl_stems[1:]
                if (len(cl_stems) > 3 and cl_stems[0] in ("فصل", "باب", "مقدمه", "خاتمه", "تنبيه", "فايده"))
                else cl_stems
            )
            sm = SequenceMatcher(None, work, win, autojunk=False)
            for blk in sm.get_matching_blocks():
                if blk.size == 0:
                    continue
                for offset in range(blk.size):
                    matched_positions.add(s_start + blk.b + offset)

        unit_token_hits: dict[int, int] = defaultdict(int)
        for pos in matched_positions:
            unit_token_hits[stream[pos]["u_idx"]] += 1

        # Filter out incidental 1-2 token bleed-over at edges of adjacent Mutairi units,
        # while always accepting short verbatim Sharh sub-issues that match cleanly inside a longer Mutairi unit!
        matched_units: list[dict] = []
        for u_idx in sorted(unit_token_hits.keys()):
            u = units[u_idx]
            hits = unit_token_hits[u_idx]
            u_len = max(1, len(u["tokens"]))
            u_cov = hits / u_len
            q_share = hits / max(1, total_q_tokens)
            if (
                u_cov >= 0.35
                or hits >= 5
                or (u_len <= 4 and hits >= 2)
                or (hits >= 2 and q_share >= 0.45)
            ):
                matched_units.append({
                    "u_idx": u_idx,
                    "unit": u,
                    "hits": hits,
                    "unit_coverage": round(u_cov, 4),
                })

        # Sort matched units in book order
        matched_units.sort(key=lambda x: x["u_idx"])

        # Collect Mutairi issue numbers, sub-items, pages, and titles
        mutairi_issue_numbers: list[int] = []
        mutairi_special_sections: list[str] = []
        mutairi_sub_item_codes: list[str] = []
        printed_pages_set: set[int] = set()
        mutairi_details: list[dict] = []

        for mu in matched_units:
            u = mu["unit"]
            if u["kind"] == "issue":
                mutairi_issue_numbers.append(u["issue_number"])
            else:
                mutairi_special_sections.append(u["kind"])
            printed_pages_set.update(u["printed_pages"])

            # Find matched sub-items when unit is only partially covered (or always helpful for long units)
            sub_codes = match_sub_items_in_unit(all_clause_stems, u) if mu["unit_coverage"] < 0.85 else []
            mutairi_sub_item_codes.extend(sub_codes)

            mutairi_details.append({
                "unit_id": u["unit_id"],
                "kind": u["kind"],
                "issue_number": u["issue_number"],
                "title": u["title"],
                "mutairi_marginal_title": u["mutairi_marginal_title"],
                "printed_pages": u["printed_pages"],
                "unit_coverage": mu["unit_coverage"],
                "matched_sub_items": sub_codes,
            })

        printed_pages = sorted(printed_pages_set)

        # Preliminary confidence classification (will refine exact vs partial after checking shared units!)
        if not matched_units or cov_sharh < 0.60:
            confidence = "needs_review"
            review_reason = (
                "لم يتم العثور على مطابقة نصية كافية في طبعة المطيري"
                if not matched_units
                else f"انخفاض نسبة التطابق النصي ({cov_sharh:.0%}) مما يستوجب مراجعة بشرية"
            )
        else:
            review_reason = ""
            if len(matched_units) > 1:
                confidence = "multi"
            else:
                # Single Mutairi unit matched
                u_cov = matched_units[0]["unit_coverage"]
                if cov_sharh >= 0.72 and u_cov >= 0.65:
                    confidence = "exact"
                else:
                    confidence = "partial"

        entry = {
            "sub_id": sub["sub_id"],
            "parent_id": sub["parent_id"],
            "wave_id": sub["wave_id"],
            "section_id": sub["section_id"],
            "section_title": sub["section_title"],
            "parent_bab": sub["parent_bab"],
            "short_title": sub["short_title"],
            "title": sub["title"],
            "sharh_matn_excerpt": sub["matn"],
            "mutairi_issue_numbers": mutairi_issue_numbers,
            "mutairi_special_sections": mutairi_special_sections,
            "mutairi_sub_item_codes": mutairi_sub_item_codes,
            "mutairi_printed_pages": printed_pages,
            "confidence": confidence,
            "sharh_matn_coverage": cov_sharh,
            "review_reason": review_reason,
            "matched_units": mutairi_details,
        }
        sub_links.append(entry)

        if confidence != "needs_review":
            for mu in matched_units:
                unit_to_sub_ids[mu["unit"]["unit_id"]].append(sub["sub_id"])

    # Pass 3: If multiple Sharh sub-issues map to the SAME single Mutairi unit (e.g. 1.1..1.5 -> intro, or 150.1 & 150.2 -> 809),
    # mark those single-unit matches as 'partial' (unless the Sharh sub-issue covers >= 90% of the entire Mutairi unit!).
    for entry in sub_links:
        if entry["confidence"] == "exact" and len(entry["matched_units"]) == 1:
            uid = entry["matched_units"][0]["unit_id"]
            ucov = entry["matched_units"][0]["unit_coverage"]
            if len(unit_to_sub_ids.get(uid, [])) > 1 and ucov < 0.85:
                entry["confidence"] = "partial"

    # Roll up to active parent issues (135 active parents)
    parents_rollup: list[dict] = []
    subs_by_parent: dict[int, list[dict]] = defaultdict(list)
    for entry in sub_links:
        subs_by_parent[entry["parent_id"]].append(entry)

    co = json.loads(CANONICAL_ORDER_JSON.read_text(encoding="utf-8"))
    for pid in co["parentOrder"]:
        psubs = subs_by_parent.get(pid)
        if not psubs:
            continue
        p_issues = sorted({n for s in psubs for n in s["mutairi_issue_numbers"]})
        p_special = sorted({sp for s in psubs for sp in s["mutairi_special_sections"]})
        p_pages = sorted({pg for s in psubs for pg in s["mutairi_printed_pages"]})
        confs = [s["confidence"] for s in psubs]
        if any(c == "needs_review" for c in confs):
            p_conf = "needs_review"
        elif len(p_issues) > 1 or any(c == "multi" for c in confs):
            p_conf = "multi"
        elif any(c == "partial" for c in confs):
            p_conf = "partial"
        else:
            p_conf = "exact"

        parents_rollup.append({
            "parent_id": pid,
            "wave_id": psubs[0]["wave_id"],
            "section_id": psubs[0]["section_id"],
            "parent_bab": psubs[0]["parent_bab"],
            "active_sub_ids": [s["sub_id"] for s in psubs],
            "mutairi_issue_numbers": p_issues,
            "mutairi_special_sections": p_special,
            "mutairi_printed_pages": p_pages,
            "confidence": p_conf,
        })

    # Reverse index: Mutairi issue [1..810] -> Unified Sharh sub-issues
    mutairi_reverse_index: dict[str, dict] = {}
    unlinked_mutairi_issues: list[dict] = []
    for u in units:
        if u["kind"] != "issue":
            continue
        uid = u["unit_id"]
        linked = unit_to_sub_ids.get(uid, [])
        mutairi_reverse_index[uid] = {
            "issue_number": u["issue_number"],
            "title": u["title"],
            "book_or_bab": u["book_or_bab"],
            "chapter_or_fasl": u["chapter_or_fasl"],
            "printed_pages": u["printed_pages"],
            "linked_sharh_sub_ids": linked,
        }
        if not linked:
            unlinked_mutairi_issues.append({
                "issue_number": u["issue_number"],
                "title": u["title"],
                "book_or_bab": u["book_or_bab"],
                "chapter_or_fasl": u["chapter_or_fasl"],
                "printed_pages": u["printed_pages"],
                "matn_text": u["matn_text"],
            })

    # Summary statistics
    counts = defaultdict(int)
    for s in sub_links:
        counts[s["confidence"]] += 1

    linked_mutairi_count = 810 - len(unlinked_mutairi_issues)

    output_payload = {
        "schema": "mukhtasar_mutairi_unified_sharh_link_map_v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": {
            "mutairi_db": "mukhtasar_tahrir_mutairi/mukhtasar_tahrir_numbered.json",
            "unified_sharh_bundles": "data/unified/bundles/",
            "canonical_order": "data/unified/canonical_order.json",
        },
        "summary": {
            "active_parent_issues": sharh_meta["active_parents"],
            "active_sub_issues": sharh_meta["active_sub_issues"],
            "mutairi_total_issues": 810,
            "mutairi_linked_issues": linked_mutairi_count,
            "mutairi_unlinked_issues": len(unlinked_mutairi_issues),
            "sub_issues_by_confidence": {
                "exact": counts["exact"],
                "multi": counts["multi"],
                "partial": counts["partial"],
                "needs_review": counts["needs_review"],
            },
        },
        "sub_issue_links": sub_links,
        "parent_issue_links": parents_rollup,
        "mutairi_reverse_index": mutairi_reverse_index,
        "unlinked_mutairi_issues": unlinked_mutairi_issues,
    }

    OUT_LINK_MAP.write_text(json.dumps(output_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Build compact frontend JS bundle (bySub, byParent, byMutairiNum with concise matn for unlinked issues)
    write_compact_js_bundle(output_payload, units)

    # Build Markdown report (strictly NO tables!)
    write_markdown_report(output_payload)

    print("=" * 68)
    print("LINKING SUMMARY — مختصر التحرير (المطيري) ↔ الشرح الموحد")
    print("=" * 68)
    print(f"Active Unified Sharh parents:    {sharh_meta['active_parents']}")
    print(f"Active Unified Sharh sub-issues: {sharh_meta['active_sub_issues']}")
    print(f"  - exact:        {counts['exact']}")
    print(f"  - multi:        {counts['multi']}")
    print(f"  - partial:      {counts['partial']}")
    print(f"  - needs_review: {counts['needs_review']}")
    print(f"Mutairi issues linked:           {linked_mutairi_count} / 810 ({linked_mutairi_count/810:.1%})")
    print(f"Mutairi issues unlinked:         {len(unlinked_mutairi_issues)} / 810")
    print(f"Link map written: {OUT_LINK_MAP}")
    print(f"JS bundle written:{OUT_LINK_MAP_JS}")
    print(f"Report written:   {OUT_REPORT_MD}")


def write_compact_js_bundle(payload: dict, units: list[dict]) -> None:
    """Write lightweight JS bundle exposing window.MUKHTASAR_MUTAIRI_LINKS for index.html."""
    sub_by_id = {s["sub_id"]: s for s in payload["sub_issue_links"]}
    unit_by_num = {u["issue_number"]: u for u in units if u["kind"] == "issue"}

    by_sub: dict[str, dict] = {}
    for s in payload["sub_issue_links"]:
        entry: dict = {
            "n": s["mutairi_issue_numbers"],
            "p": s["mutairi_printed_pages"],
            "c": s["confidence"],
        }
        if s["mutairi_special_sections"]:
            entry["sp"] = s["mutairi_special_sections"]
        if s["mutairi_sub_item_codes"]:
            entry["s"] = s["mutairi_sub_item_codes"]
        marginals = [
            mu["mutairi_marginal_title"]
            for mu in s.get("matched_units", [])
            if mu.get("mutairi_marginal_title")
        ]
        if marginals:
            entry["mg"] = " / ".join(dict.fromkeys(marginals))[:160]
        by_sub[s["sub_id"]] = entry

    by_parent: dict[str, dict] = {}
    for p in payload["parent_issue_links"]:
        p_entry: dict = {
            "n": p["mutairi_issue_numbers"],
            "p": p["mutairi_printed_pages"],
        }
        if p["mutairi_special_sections"]:
            p_entry["sp"] = p["mutairi_special_sections"]
        by_parent[str(p["parent_id"])] = p_entry

    by_mutairi_num: dict[str, dict] = {}
    for num_str, rev in payload["mutairi_reverse_index"].items():
        num = int(num_str)
        u = unit_by_num[num]
        linked_subs = []
        for sid in rev["linked_sharh_sub_ids"]:
            sobj = sub_by_id.get(sid)
            if sobj:
                linked_subs.append({
                    "sid": sid,
                    "pid": sobj["parent_id"],
                    "st": sobj["short_title"],
                })
        item: dict = {
            "p": rev["printed_pages"],
            "t": rev["title"],
            "ch": rev["chapter_or_fasl"],
            "subs": linked_subs,
        }
        if not linked_subs:
            # Include concise vocalized matn & marginal title for unlinked issues
            mt = u["matn_text"]
            item["mt"] = (mt[:360] + "…") if len(mt) > 360 else mt
            if u.get("mutairi_marginal_title"):
                item["mg"] = u["mutairi_marginal_title"]
        by_mutairi_num[num_str] = item

    bundle_obj = {
        "schema": "mukhtasar_mutairi_links_compact_v1",
        "generatedAt": payload["generated_at"],
        "totalIssues": 810,
        "linkedIssues": payload["summary"]["mutairi_linked_issues"],
        "unlinkedIssues": payload["summary"]["mutairi_unlinked_issues"],
        "bySub": by_sub,
        "byParent": by_parent,
        "byMutairiNum": by_mutairi_num,
    }

    js_text = (
        "// Auto-generated compact link map between Mukhtasar al-Tahrir numbered issues (1..810) and Unified Sharh.\n"
        "window.MUKHTASAR_MUTAIRI_LINKS = "
        + json.dumps(bundle_obj, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
        "if (typeof window.__onMutairiLinksLoaded === 'function') { window.__onMutairiLinksLoaded(); }\n"
    )
    OUT_LINK_MAP_JS.write_text(js_text, encoding="utf-8")


def format_pages(pages: list[int]) -> str:
    if not pages:
        return "غير محدد"
    if len(pages) == 1:
        return f"ص {pages[0]}"
    return f"ص {pages[0]}–{pages[-1]}"


def format_mutairi_refs(entry: dict) -> str:
    parts = []
    if entry["mutairi_special_sections"]:
        for sp in entry["mutairi_special_sections"]:
            parts.append("مقدمة المتن" if sp == "intro" else "خاتمة الكتاب")
    if entry["mutairi_issue_numbers"]:
        nums = entry["mutairi_issue_numbers"]
        if len(nums) == 1:
            parts.append(f"[{nums[0]}]")
        elif nums == list(range(nums[0], nums[-1] + 1)):
            parts.append(f"[{nums[0]}]–[{nums[-1]}]")
        else:
            parts.append("، ".join(f"[{n}]" for n in nums))
    if entry["mutairi_sub_item_codes"]:
        codes = entry["mutairi_sub_item_codes"][:8]
        more = f" (+{len(entry['mutairi_sub_item_codes']) - 8})" if len(entry["mutairi_sub_item_codes"]) > 8 else ""
        parts.append(f"(فروع: {', '.join(codes)}{more})")
    return " ".join(parts) if parts else "لا يوجد"


def write_markdown_report(payload: dict) -> None:
    s = payload["summary"]
    c = s["sub_issues_by_confidence"]
    sub_links = payload["sub_issue_links"]
    unlinked = payload["unlinked_mutairi_issues"]

    exact_items = [x for x in sub_links if x["confidence"] == "exact"]
    multi_items = [x for x in sub_links if x["confidence"] == "multi"]
    partial_items = [x for x in sub_links if x["confidence"] == "partial"]
    review_items = [x for x in sub_links if x["confidence"] == "needs_review"]

    total_linked_subs = c["exact"] + c["multi"] + c["partial"]

    lines: list[str] = [
        "# تقرير ربط متن «مختصر التحرير» المرقّم (طبعة د. المطيري) بمسائل «الشرح الموحد»",
        "",
        "## أولاً: الملخص الإحصائي العام",
        "",
        f"- **إجمالي المسائل الرئيسية النشطة في الشرح الموحد:** {s['active_parent_issues']} مسألة رئيسية.",
        f"- **إجمالي المسائل الفرعية النشطة في الشرح الموحد:** {s['active_sub_issues']} مسألة فرعية.",
        f"- **المسائل الفرعية المربوطة بنجاح (إجمالي `exact` + `multi` + `partial`):** {total_linked_subs} من أصل {s['active_sub_issues']} ({total_linked_subs / s['active_sub_issues']:.1%}).",
        f"  - **مطابقة تامة أحادية (`exact`):** {c['exact']} مسألة فرعية.",
        f"  - **مطابقة متعددة (`multi` — مسألة في الشرح الموحد تقابل أكثر من رقم في المتن):** {c['multi']} مسألة فرعية.",
        f"  - **مطابقة جزئية (`partial` — مسألة في الشرح الموحد تقابل فرعاً أو جزءاً من مسألة في المتن):** {c['partial']} مسألة فرعية.",
        f"- **المسائل الفرعية غير المربوطة أو التي تحتاج مراجعة (`needs_review`):** {c['needs_review']} مسألة فرعية.",
        f"- **تغطية مسائل متن طبعة د. المطيري (من أصل 810 مسألة مرقّمة):**",
        f"  - **مسائل مربوطة بمسألة واحدة أو أكثر في الشرح الموحد:** {s['mutairi_linked_issues']} / 810 ({s['mutairi_linked_issues'] / 810:.1%}).",
        f"  - **مسائل في المتن لا تقابلها مسألة مباشرة في الشرح الموحد:** {s['mutairi_unlinked_issues']} / 810.",
        "",
        "---",
        "",
        f"## ثانياً: المسائل الفرعية التي تحتاج مراجعة بشرية (`needs_review` — العدد: {len(review_items)})",
        "",
    ]

    if not review_items:
        lines.append("لا توجد أي مسائل فرعية مصنّفة ضمن `needs_review`.")
        lines.append("")
    else:
        for item in review_items:
            refs = format_mutairi_refs(item)
            pages = format_pages(item["mutairi_printed_pages"])
            lines.append(
                f"- **المسألة الفرعية `{item['sub_id']}`** ({item['parent_bab']}): {item['short_title']}"
            )
            lines.append(
                f"  - نسبة التطابق النصي: {item['sharh_matn_coverage']:.0%} — السبب: {item['review_reason']}."
            )
            lines.append(f"  - أقرب مرشح في طبعة المطيري: {refs} ({pages}).")
            lines.append(f"  - مقتطف المتن في الشرح الموحد: {item['sharh_matn_excerpt'][:180]}")
        lines.append("")

    lines.extend([
        "---",
        "",
        f"## ثالثاً: المسائل المربوطة بمطابقة تامة أحادية (`exact` — العدد: {len(exact_items)})",
        "",
    ])
    for item in exact_items:
        refs = format_mutairi_refs(item)
        pages = format_pages(item["mutairi_printed_pages"])
        lines.append(
            f"- **`{item['sub_id']}`** ← {refs} ({pages} | تطابق {item['sharh_matn_coverage']:.0%}): {item['short_title']}"
        )
    lines.append("")

    lines.extend([
        "---",
        "",
        f"## رابعاً: المسائل المربوطة بمطابقة متعددة (`multi` — العدد: {len(multi_items)})",
        "",
    ])
    for item in multi_items:
        refs = format_mutairi_refs(item)
        pages = format_pages(item["mutairi_printed_pages"])
        lines.append(
            f"- **`{item['sub_id']}`** ← {refs} ({pages} | تطابق {item['sharh_matn_coverage']:.0%}): {item['short_title']}"
        )
    lines.append("")

    lines.extend([
        "---",
        "",
        f"## خامساً: المسائل المربوطة بمطابقة جزئية (`partial` — العدد: {len(partial_items)})",
        "",
    ])
    for item in partial_items:
        refs = format_mutairi_refs(item)
        pages = format_pages(item["mutairi_printed_pages"])
        lines.append(
            f"- **`{item['sub_id']}`** ← {refs} ({pages} | تطابق {item['sharh_matn_coverage']:.0%}): {item['short_title']}"
        )
    lines.append("")

    lines.extend([
        "---",
        "",
        f"## سادساً: مسائل متن طبعة د. المطيري التي لا تقابلها مسألة مباشرة في الشرح الموحد (العدد: {len(unlinked)})",
        "",
    ])
    if not unlinked:
        lines.append("جميع مسائل المتن الـ 810 مربوطة بمسألة واحدة على الأقل في الشرح الموحد.")
        lines.append("")
    else:
        for u in unlinked:
            pages = format_pages(u["printed_pages"])
            lines.append(
                f"- **[{u['issue_number']}]** ({u['chapter_or_fasl']} — {pages}): {u['title']} — النص: «{u['matn_text'][:140]}»"
            )
        lines.append("")

    OUT_REPORT_MD.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
