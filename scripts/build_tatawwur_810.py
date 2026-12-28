#!/usr/bin/env python3
"""Build data/tatawwur_810/ on the pure [1]–[810] + intro + outro Mutairi taxonomy.

Reads:
  - data/tatawwur/manifest.js & vol_0.js..vol_6.js (576 sub-issues, 7,611 chronological witnesses, 576 4-axis analyses)
  - data/unified/bundles/manifest.js (SHARH_ALIAS_MAP resolving all 85 merged sub-issues -> 491)
  - scripts/migration_audit/provenance_ledger.json (491 -> intro / [1]..[810] / outro)
  - data/mutairi_810/books_manifest.json, intro.json, outro.json, issues/issue_001.json..issue_810.json

Outputs:
  - data/tatawwur_810/manifest.js (window.TATAWWUR_810_MANIFEST — 12 books, 105 chapters, 810 issues + intro + outro)
  - data/tatawwur_810/book_01.js .. book_12.js (window.TATAWWUR_810_REGISTER(bookIdx, items))
  - scripts/migration_audit/tatawwur_810_provenance_ledger.json (100% zero-loss accounting)
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MUTAIRI_ROOT = REPO_ROOT / "data" / "mutairi_810"
OUT_DIR = REPO_ROOT / "data" / "tatawwur_810"
AUDIT_DIR = REPO_ROOT / "scripts" / "migration_audit"

AR_TO_ASCII = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
DIAC_RX = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640\u200B-\u200F\u202A-\u202E\uFEFF]")

STOPWORDS = {
    "في", "من", "على", "إلى", "عن", "مع", "أو", "ثم", "بل", "لا", "ما", "إن", "أن",
    "هو", "هي", "هم", "هذا", "هذه", "ذلك", "تلك", "التي", "الذي", "الذين", "كان",
    "يكون", "عند", "بين", "كل", "بعض", "غير", "فإن", "ولم", "وإن", "وأن", "إذا",
    "إذ", "قد", "لقد", "لما", "حتى", "أي", "أنه", "أنها", "بها", "فيها", "منها",
    "عليه", "عليها", "إليه", "له", "لها", "به", "فيه", "منه", "ولو", "فلو", "قال",
    "قوله", "فصل", "باب", "مسألة", "تنبيه", "فائدة", "وهو", "وهي", "فلا", "ولا",
    "كما", "لأن", "أنه", "منه", "عنه", "إلا", "لكن", "وإذا", "فإذا", "ولكن",
}

ANALYSIS_AXES = (
    "tahrir_evolution",
    "aqwal_evolution",
    "influences",
    "madhhab_stability",
)


def norm_ar(s: str) -> str:
    t = DIAC_RX.sub("", str(s or ""))
    t = re.sub(r"[أإآٱ]", "ا", t).replace("ة", "ه").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064A0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def sha12(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


def load_legacy_tatawwur_and_aliases() -> tuple[list[dict], list[dict], dict]:
    """Use Node to evaluate data/tatawwur/manifest.js + vol_0..6.js + SHARH_ALIAS_MAP cleanly."""
    js = r"""
const fs = require('fs');
const vm = require('vm');
const vols = {};
const ctx = {
  window: {
    TATAWWUR_REGISTER: function(vIdx, arr) { vols[vIdx] = arr; }
  }
};
ctx.globalThis = ctx;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync('data/unified/bundles/manifest.js', 'utf8'), ctx);
vm.runInContext(fs.readFileSync('data/tatawwur/manifest.js', 'utf8'), ctx);
for (let i = 0; i <= 6; i++) {
  vm.runInContext(fs.readFileSync(`data/tatawwur/vol_${i}.js`, 'utf8'), ctx);
}
const allItems = [];
for (let i = 0; i <= 6; i++) {
  if (Array.isArray(vols[i])) allItems.push(...vols[i]);
}
const out = {
  manifest: ctx.window.TATAWWUR_MANIFEST || [],
  items: allItems,
  aliases: ctx.window.SHARH_ALIAS_MAP || {},
};
fs.writeFileSync('/tmp/_tatawwur_dump.json', JSON.stringify(out));
"""
    subprocess.run(["node", "-e", js], cwd=str(REPO_ROOT), check=True)
    d = json.loads(Path("/tmp/_tatawwur_dump.json").read_text(encoding="utf-8"))
    Path("/tmp/_tatawwur_dump.json").unlink(missing_ok=True)
    return d["manifest"], d["items"], d["aliases"]


def load_mutairi_skeleton() -> tuple[dict, dict[str, dict], list[str]]:
    """Load Mutairi 810 books_manifest, intro, outro, and issue_001..issue_810."""
    bm = json.loads((MUTAIRI_ROOT / "books_manifest.json").read_text(encoding="utf-8"))
    records: dict[str, dict] = {}
    ordered_keys: list[str] = ["intro"] + [str(i) for i in range(1, 811)] + ["outro"]

    intro = json.loads((MUTAIRI_ROOT / "intro.json").read_text(encoding="utf-8"))
    outro = json.loads((MUTAIRI_ROOT / "outro.json").read_text(encoding="utf-8"))

    # Build chapter metadata by issue number
    issue_book_map: dict[int, dict] = {}
    for book in bm["books"]:
        bi = int(book["book_index"])
        bt = book["book_or_bab"]
        for ch_idx, ch in enumerate(book["chapters"], 1):
            ch_t = ch["chapter_or_fasl"]
            for num in range(int(ch["start_issue"]), int(ch["end_issue"]) + 1):
                issue_book_map[num] = {
                    "book_index": bi,
                    "book_title": bt,
                    "chapter_index": ch_idx,
                    "chapter_title": ch_t,
                }

    first_book = bm["books"][0]
    last_book = bm["books"][-1]

    records["intro"] = {
        "key": "intro",
        "kind": "intro",
        "issue_number": None,
        "book_index": int(first_book["book_index"]),
        "book_title": first_book["book_or_bab"],
        "chapter_index": 0,
        "chapter_title": "مقدمة المتن",
        "title": intro.get("title") or "مقدمة «مختصر التحرير» (خطبة الكتاب)",
        "mutairi_marginal_title": intro.get("mutairi_marginal_title") or "خطبة الكتاب",
        "printed_pages": intro.get("printed_pages") or [19, 20],
        "matn_text": intro.get("matn_text") or intro.get("text") or "",
    }

    for i in range(1, 811):
        iss = json.loads((MUTAIRI_ROOT / "issues" / f"issue_{i:03d}.json").read_text(encoding="utf-8"))
        loc = issue_book_map[i]
        records[str(i)] = {
            "key": str(i),
            "kind": "issue",
            "issue_number": i,
            "book_index": loc["book_index"],
            "book_title": loc["book_title"],
            "chapter_index": loc["chapter_index"],
            "chapter_title": loc["chapter_title"],
            "title": iss.get("title") or iss.get("mutairi_marginal_title") or f"المسألة [{i}]",
            "mutairi_marginal_title": iss.get("mutairi_marginal_title") or "",
            "printed_pages": iss.get("printed_pages") or [],
            "matn_text": iss.get("matn_text") or "",
        }

    records["outro"] = {
        "key": "outro",
        "kind": "outro",
        "issue_number": None,
        "book_index": int(last_book["book_index"]),
        "book_title": last_book["book_or_bab"],
        "chapter_index": len(last_book["chapters"]) + 1,
        "chapter_title": "خاتمة الكتاب",
        "title": outro.get("title") or "خاتمة «مختصر التحرير»",
        "mutairi_marginal_title": outro.get("mutairi_marginal_title") or "خاتمة الكتاب",
        "printed_pages": outro.get("printed_pages") or [291],
        "matn_text": outro.get("matn_text") or outro.get("text") or "",
    }

    return bm, records, ordered_keys


def extract_issue_anchors(rec: dict) -> dict:
    """Build weighted anchor phrases & distinctive tokens for scoring a witness/paragraph against an issue."""
    matn = rec.get("matn_text") or ""
    title = rec.get("title") or ""
    marginal = rec.get("mutairi_marginal_title") or ""

    nm = norm_ar(matn)
    m_words = [w for w in nm.split() if len(w) >= 2]
    strong_phrases: list[str] = []
    # Opening 4, 3, 2 words of matn
    for k in (4, 3, 2):
        if len(m_words) >= k:
            strong_phrases.append(" ".join(m_words[:k]))
    # Sliding 2-word and 3-word content phrases from matn
    c_words = [w for w in m_words if len(w) >= 3 and w not in STOPWORDS]
    for i in range(max(0, len(c_words) - 2)):
        strong_phrases.append(" ".join(c_words[i : i + 3]))
    for i in range(max(0, len(c_words) - 1)):
        strong_phrases.append(" ".join(c_words[i : i + 2]))

    # Marginal / title phrases
    title_phrases: list[str] = []
    for extra in (marginal, title):
        ew = [w for w in norm_ar(extra).split() if len(w) >= 3 and w not in STOPWORDS]
        for i in range(max(0, len(ew) - 1)):
            title_phrases.append(" ".join(ew[i : i + 2]))

    tokens = set(c_words)
    for extra in (marginal, title):
        for w in norm_ar(extra).split():
            if len(w) >= 3 and w not in STOPWORDS:
                tokens.add(w)

    return {
        "strong_phrases": list(dict.fromkeys(strong_phrases))[:14],
        "title_phrases": list(dict.fromkeys(title_phrases))[:10],
        "tokens": tokens,
    }


def score_text_against_anchors(norm_txt: str, anchors: dict) -> float:
    if not norm_txt:
        return 0.0
    score = 0.0
    for idx, ph in enumerate(anchors["strong_phrases"]):
        if ph in norm_txt:
            score += 6.0 if idx < 3 else 3.5
    for ph in anchors["title_phrases"]:
        if ph in norm_txt:
            score += 2.5
    txt_words = set(norm_txt.split())
    overlap = len(txt_words & anchors["tokens"])
    score += min(overlap, 8) * 0.7
    return score


def format_issue_range_label(target_keys: list[str]) -> str:
    if not target_keys:
        return ""
    if target_keys == ["intro"]:
        return "مقدمة المتن"
    if target_keys == ["outro"]:
        return "خاتمة الكتاب"
    nums = sorted(int(k) for k in target_keys if k.isdigit())
    if not nums:
        return "، ".join(target_keys)
    if len(nums) == 1:
        return f"[{nums[0]}]"
    if nums[-1] - nums[0] + 1 == len(nums):
        return f"[{nums[0]}]–[{nums[-1]}]"
    return "، ".join(f"[{n}]" for n in nums)


def build_xref_rewriter(sid_to_targets: dict[str, list[str]]):
    """Return a function that rewrites every legacy X.Y sub-issue reference to pure [N]."""
    known_sids = set(sid_to_targets.keys())

    # Range pattern like 149.1–149.2 or 149.1-149.2
    range_rx = re.compile(r"(\d{1,3}\.\d{1,2})\s*[–\-−—]\s*(\d{1,3}\.\d{1,2})")
    # Single X.Y (avoiding decimals preceded/followed by digits)
    single_rx = re.compile(r"(?<![\d.])(\d{1,3}\.\d{1,2})(?![\d.])")

    def _rewrite(text: str) -> tuple[str, int]:
        if not text:
            return text, 0
        count = 0

        def _rep_range(m: re.Match) -> str:
            nonlocal count
            a, b = m.group(1), m.group(2)
            if a in known_sids and b in known_sids:
                nums = sorted(
                    {int(k) for k in sid_to_targets[a] + sid_to_targets[b] if k.isdigit()}
                )
                count += 1
                if nums:
                    if len(nums) == 1:
                        return f"[{nums[0]}]"
                    return f"[{nums[0]}]–[{nums[-1]}]"
                return format_issue_range_label(sid_to_targets[a])
            return m.group(0)

        out = range_rx.sub(_rep_range, text)

        def _rep_single(m: re.Match) -> str:
            nonlocal count
            sid = m.group(1)
            if sid in known_sids:
                count += 1
                return format_issue_range_label(sid_to_targets[sid])
            return m.group(0)

        out = single_rx.sub(_rep_single, out)

        # Polish phrasing: `الجزئية ([N])` or `جزئية ([N])` -> `المسألة [N]`; `([N])` -> `[N]`
        out = re.sub(r"\(\s*(\[\d+(?:\]–\[\d+)?\])\s*\)", r"\1", out)
        out = re.sub(r"المسألة\s*\(\s*المسألة\s*(\[\d+)", r"المسألة \1", out)
        out = re.sub(r"الجزئية\s+(\[\d+)", r"المسألة \1", out)
        out = re.sub(r"جزئية\s+(\[\d+)", r"مسألة \1", out)
        out = re.sub(r"\(\s*المسألة\s+(\[\d+(?:\]–\[\d+)?\])\s*\)", r"(المسألة \1)", out)
        return out, count

    return _rewrite


def split_paragraphs(text: str) -> list[str]:
    if not text:
        return []
    raw = [p.strip() for p in re.split(r"\n\s*\n+", text.strip()) if p.strip()]
    if len(raw) == 1 and "\n" in raw[0]:
        lines = [ln.strip() for ln in raw[0].split("\n") if ln.strip()]
        if len(lines) >= 2:
            return lines
    return raw


def try_slice_witness_entry(
    entry: dict,
    target_keys: list[str],
    anchors_by_key: dict[str, dict],
) -> tuple[str, list[tuple[str, dict, list[int]]]]:
    """Route a single witness entry inside a multi-target sub-issue.

    Returns (mode, [(dest_key, entry_copy, covers_issues_ints), ...]):
      - "sliced_paragraphs": witness had multiple paragraphs cleanly split across >=2 targets
      - "assigned_single": witness clearly pertains to one specific target issue
      - "indivisible_primary": classical quote spans multiple issues -> anchored once in primary [N1]
    """
    num_targets = [int(k) for k in target_keys]
    vt = str(entry.get("verbatim_text") or "").strip()
    paras = split_paragraphs(vt)

    # Compute overall scores per target
    norm_full = norm_ar(vt)
    full_scores = [score_text_against_anchors(norm_full, anchors_by_key[k]) for k in target_keys]

    # Case 1: Multi-paragraph witness -> check if monotonic paragraph slicing separates targets cleanly
    if len(paras) >= 2 and len(target_keys) >= 2:
        norm_paras = [norm_ar(p) for p in paras]
        para_best: list[tuple[int, float]] = []
        for np in norm_paras:
            sc = [score_text_against_anchors(np, anchors_by_key[k]) for k in target_keys]
            best_i = max(range(len(sc)), key=lambda i: sc[i])
            sorted_sc = sorted(sc, reverse=True)
            margin = sorted_sc[0] - (sorted_sc[1] if len(sorted_sc) > 1 else 0.0)
            if sorted_sc[0] >= 3.5 and margin >= 1.8:
                para_best.append((best_i, sorted_sc[0]))
            else:
                para_best.append((-1, sorted_sc[0]))

        # Find strictly monotonic starts for distinct targets
        starts: dict[int, int] = {}
        last_t = -1
        for p_idx, (t_i, _sc) in enumerate(para_best):
            if t_i > last_t and t_i not in starts:
                starts[t_i] = p_idx
                last_t = t_i

        if len(starts) >= 2:
            # Ensure target 0 or earliest matched starts at 0
            ordered_t = sorted(starts.keys())
            starts[ordered_t[0]] = 0
            out_items: list[tuple[str, dict, list[int]]] = []
            for idx_pos, t_i in enumerate(ordered_t):
                p_start = starts[t_i]
                p_end = starts[ordered_t[idx_pos + 1]] if idx_pos + 1 < len(ordered_t) else len(paras)
                chunk_text = "\n\n".join(paras[p_start:p_end]).strip()
                if not chunk_text:
                    continue
                if idx_pos + 1 < len(ordered_t):
                    next_t = ordered_t[idx_pos + 1]
                    covered_ints = num_targets[t_i:next_t]
                else:
                    covered_ints = num_targets[t_i:]
                e_copy = dict(entry)
                e_copy["verbatim_text"] = chunk_text
                if len(covered_ints) > 1:
                    e_copy["covers_issues"] = covered_ints
                out_items.append((target_keys[t_i], e_copy, covered_ints))
            if len(out_items) >= 2:
                return "sliced_paragraphs", out_items

    # Case 2: Single-issue strong match inside multi cluster
    ranked = sorted(enumerate(full_scores), key=lambda x: x[1], reverse=True)
    top_idx, top_sc = ranked[0]
    sec_sc = ranked[1][1] if len(ranked) > 1 else 0.0
    if top_sc >= 5.0 and (top_sc - sec_sc) >= 2.8:
        e_copy = dict(entry)
        return "assigned_single", [(target_keys[top_idx], e_copy, [num_targets[top_idx]])]

    # Case 3: Indivisible classical passage covering the cluster -> anchor ONCE in primary [N1]
    e_copy = dict(entry)
    e_copy["covers_issues"] = num_targets
    return "indivisible_primary", [(target_keys[0], e_copy, num_targets)]


def merge_unique_paragraphs(existing: str, addition: str) -> str:
    if not addition or not addition.strip():
        return existing or ""
    if not existing or not existing.strip():
        return addition.strip()
    ex_paras = split_paragraphs(existing)
    seen = {norm_ar(p) for p in ex_paras}
    out = list(ex_paras)
    for p in split_paragraphs(addition):
        np = norm_ar(p)
        if np and np not in seen:
            seen.add(np)
            out.append(p)
    return "\n\n".join(out)


def dedup_and_sort_entries(entries: list[dict]) -> tuple[list[dict], list[dict]]:
    """Deduplicate exact (source_key, norm(citation), norm(verbatim_text)) entries & sort by order."""
    seen: dict[tuple[str, str, str], int] = {}
    kept: list[dict] = []
    dups: list[dict] = []
    for e in entries:
        fp = (
            str(e.get("source_key") or ""),
            norm_ar(e.get("citation") or ""),
            norm_ar(e.get("verbatim_text") or ""),
        )
        if fp in seen:
            # Merge covers_issues if any
            prev = kept[seen[fp]]
            if e.get("covers_issues"):
                merged = sorted(set((prev.get("covers_issues") or []) + list(e["covers_issues"])))
                if len(merged) > 1:
                    prev["covers_issues"] = merged
            dups.append(e)
            continue
        seen[fp] = len(kept)
        kept.append(e)

    kept.sort(key=lambda x: (int(x.get("order") or 99), str(x.get("source_key") or "")))
    return kept, dups


def format_pages_label(pages: list[int]) -> str:
    if not pages:
        return ""
    if len(pages) == 1:
        return f"ص {pages[0]}"
    return f"ص {pages[0]}–{pages[-1]}"


def main() -> None:
    print("Loading Mutairi 810 skeleton...")
    bm, mutairi_recs, ordered_keys = load_mutairi_skeleton()
    anchors_by_key = {k: extract_issue_anchors(mutairi_recs[k]) for k in ordered_keys}

    print("Loading legacy Tatawwur (576 sub-issues) and SHARH_ALIAS_MAP...")
    _legacy_manifest, legacy_items, alias_map = load_legacy_tatawwur_and_aliases()
    print(f"  Loaded {len(legacy_items)} legacy sub-issues.")

    print("Loading Phase 1 provenance_ledger.json...")
    p1_ledger = json.loads((AUDIT_DIR / "provenance_ledger.json").read_text(encoding="utf-8"))
    # Map canonical 491 sid -> ordered list of Mutairi target keys
    canonical_map: dict[str, list[str]] = {}
    for entry in p1_ledger["entries"]:
        sid = str(entry["source_sub_id"])
        targets = [str(t) for t in entry.get("targets") or []]
        if targets:
            canonical_map[sid] = targets

    # Resolve ALL 576 sub-issues -> Mutairi target keys
    sid_to_targets: dict[str, list[str]] = {}
    unresolved = []
    for it in legacy_items:
        sid = str(it["sub_id"])
        cur = sid
        for _ in range(6):
            if cur in canonical_map:
                break
            if cur in alias_map:
                cur = str(alias_map[cur])
            else:
                break
        if cur in canonical_map:
            sid_to_targets[sid] = canonical_map[cur]
        else:
            unresolved.append(sid)
    if unresolved:
        raise RuntimeError(f"Unresolved sub-issues: {unresolved}")

    rewrite_xrefs = build_xref_rewriter(sid_to_targets)

    # Collect canonical list of 24 sources from legacy items
    sources_by_key: dict[str, dict] = {}
    for it in legacy_items:
        for e in it.get("entries") or []:
            sk = e.get("source_key")
            if sk and sk not in sources_by_key:
                sources_by_key[sk] = {
                    "order": int(e.get("order") or 99),
                    "source_key": sk,
                    "book": e.get("book") or "",
                    "author": e.get("author") or "",
                    "death_hijri": e.get("death_hijri") or "",
                    "era": e.get("era") or "",
                }
    sources_list = sorted(sources_by_key.values(), key=lambda x: x["order"])

    # Per-target accumulators
    bucket: dict[str, dict] = {}
    for k in ordered_keys:
        rec = mutairi_recs[k]
        bucket[k] = {
            "key": k,
            "kind": rec["kind"],
            "issue_number": rec["issue_number"],
            "book_index": rec["book_index"],
            "book_title": rec["book_title"],
            "chapter_index": rec["chapter_index"],
            "chapter_title": rec["chapter_title"],
            "title": rec["title"],
            "mutairi_marginal_title": rec["mutairi_marginal_title"],
            "printed_pages": rec["printed_pages"],
            "mukhtasar_location": (
                f"{rec['book_title']} — {rec['chapter_title']}"
                + (f" ({format_pages_label(rec['printed_pages'])})" if rec["printed_pages"] else "")
            ),
            "futuhi_matn": rec["matn_text"],
            "status": "pending",
            "mahall_niza": "",
            "entries": [],
            "linked_witness_refs": [],
            "analysis": {ax: "" for ax in ANALYSIS_AXES},
            "shared_analysis_ref": None,
            "_source_sids": [],
        }

    # Ledger stats
    total_source_entries = 0
    total_xrefs_rewritten = 0
    routing_stats = {
        "exact_sids": 0,
        "partial_or_aliased_sids": 0,
        "multi_sids": 0,
        "intro_outro_sids": 0,
        "entries_direct": 0,
        "entries_multi_sliced_paragraphs": 0,
        "entries_multi_assigned_single": 0,
        "entries_multi_indivisible_primary": 0,
        "entries_output_from_slices": 0,
        "linked_witness_ref_pointers": 0,
    }

    # Pre-count how many source sids point to each single target (to distinguish exact vs partial)
    single_target_counts = defaultdict(int)
    for sid, tks in sid_to_targets.items():
        if len(tks) == 1 and tks[0].isdigit():
            single_target_counts[tks[0]] += 1

    # Track linked references to add after primary pass: (dest_key, primary_key) -> {covers_issues, source_books, count}
    linked_ref_acc: dict[tuple[str, str], dict] = {}
    sid_ledger_records: list[dict] = []

    for it in legacy_items:
        sid = str(it["sub_id"])
        targets = sid_to_targets[sid]
        raw_entries = it.get("entries") or []
        total_source_entries += len(raw_entries)

        # Rewrite legacy X.Y xrefs in mahall_niza and analysis
        mn_clean, c1 = rewrite_xrefs(str(it.get("mahall_niza") or "").strip())
        total_xrefs_rewritten += c1
        an_raw = it.get("analysis") or {}
        an_clean: dict[str, str] = {}
        for ax in ANALYSIS_AXES:
            txt_c, cx = rewrite_xrefs(str(an_raw.get(ax) or "").strip())
            total_xrefs_rewritten += cx
            an_clean[ax] = txt_c

        if targets == ["intro"] or targets == ["outro"]:
            routing_stats["intro_outro_sids"] += 1
            tk = targets[0]
            b = bucket[tk]
            b["status"] = "covered"
            b["_source_sids"].append(sid)
            b["mahall_niza"] = merge_unique_paragraphs(b["mahall_niza"], mn_clean)
            for ax in ANALYSIS_AXES:
                b["analysis"][ax] = merge_unique_paragraphs(b["analysis"][ax], an_clean[ax])
            for e in raw_entries:
                ec = dict(e)
                ec["_src_sid"] = sid
                ec["_src_hash"] = sha12(f"{sid}|{e.get('source_key')}|{e.get('citation')}|{e.get('verbatim_text')}")
                b["entries"].append(ec)
                routing_stats["entries_direct"] += 1
            sid_ledger_records.append({
                "sub_id": sid,
                "mode": "intro_outro",
                "targets": targets,
                "source_entries": len(raw_entries),
                "has_mahall_niza": bool(mn_clean),
                "has_analysis": any(bool(an_clean[ax]) for ax in ANALYSIS_AXES),
            })
            continue

        if len(targets) == 1:
            tk = targets[0]
            mode = "exact" if single_target_counts[tk] == 1 else "partial"
            if mode == "exact":
                routing_stats["exact_sids"] += 1
            else:
                routing_stats["partial_or_aliased_sids"] += 1
            b = bucket[tk]
            b["status"] = "covered"
            b["_source_sids"].append(sid)
            b["mahall_niza"] = merge_unique_paragraphs(b["mahall_niza"], mn_clean)
            for ax in ANALYSIS_AXES:
                b["analysis"][ax] = merge_unique_paragraphs(b["analysis"][ax], an_clean[ax])
            for e in raw_entries:
                ec = dict(e)
                ec["_src_sid"] = sid
                ec["_src_hash"] = sha12(f"{sid}|{e.get('source_key')}|{e.get('citation')}|{e.get('verbatim_text')}")
                b["entries"].append(ec)
                routing_stats["entries_direct"] += 1
            sid_ledger_records.append({
                "sub_id": sid,
                "mode": mode,
                "targets": targets,
                "source_entries": len(raw_entries),
                "has_mahall_niza": bool(mn_clean),
                "has_analysis": any(bool(an_clean[ax]) for ax in ANALYSIS_AXES),
            })
            continue

        # Multi-target (1 -> M numeric targets)
        routing_stats["multi_sids"] += 1
        num_targets = [int(k) for k in targets]
        primary_key = targets[0]

        for tk in targets:
            bucket[tk]["status"] = "covered"
            bucket[tk]["_source_sids"].append(sid)

        # Route each witness entry cleanly
        sid_entry_modes = defaultdict(int)
        for e in raw_entries:
            e_hash = sha12(f"{sid}|{e.get('source_key')}|{e.get('citation')}|{e.get('verbatim_text')}")
            mode, routed_list = try_slice_witness_entry(e, targets, anchors_by_key)
            sid_entry_modes[mode] += 1
            if mode == "sliced_paragraphs":
                routing_stats["entries_multi_sliced_paragraphs"] += 1
                routing_stats["entries_output_from_slices"] += len(routed_list)
            elif mode == "assigned_single":
                routing_stats["entries_multi_assigned_single"] += 1
                routing_stats["entries_output_from_slices"] += 1
            else:
                routing_stats["entries_multi_indivisible_primary"] += 1
                routing_stats["entries_output_from_slices"] += 1

            for dest_k, e_obj, cov_ints in routed_list:
                e_obj["_src_sid"] = sid
                e_obj["_src_hash"] = e_hash
                bucket[dest_k]["entries"].append(e_obj)
                # Add lightweight structured cross-reference pointer in sibling issues covered by this passage
                if len(cov_ints) > 1:
                    for sib_num in cov_ints:
                        sib_k = str(sib_num)
                        if sib_k == dest_k:
                            continue
                        pair = (sib_k, dest_k)
                        if pair not in linked_ref_acc:
                            linked_ref_acc[pair] = {
                                "primary_key": dest_k,
                                "primary_issue_number": int(dest_k),
                                "primary_title": mutairi_recs[dest_k]["title"],
                                "covers_issues": sorted(set(cov_ints)),
                                "books": [],
                                "count": 0,
                            }
                        else:
                            linked_ref_acc[pair]["covers_issues"] = sorted(
                                set(linked_ref_acc[pair]["covers_issues"] + cov_ints)
                            )
                        bk_name = str(e_obj.get("book") or "")
                        if bk_name and bk_name not in linked_ref_acc[pair]["books"]:
                            linked_ref_acc[pair]["books"].append(bk_name)
                        linked_ref_acc[pair]["count"] += 1

        # Route mahall_niza and 4-axis analysis: keep full synthesis intact in primary_key
        # and point sibling issues cleanly via shared_analysis_ref (avoiding verbatim duplication bloat)
        bp = bucket[primary_key]
        bp["mahall_niza"] = merge_unique_paragraphs(bp["mahall_niza"], mn_clean)
        for ax in ANALYSIS_AXES:
            bp["analysis"][ax] = merge_unique_paragraphs(bp["analysis"][ax], an_clean[ax])
        if len(num_targets) > 1:
            existing_cov = bp.get("covers_issues") or []
            bp["covers_issues"] = sorted(set(existing_cov + num_targets))

        for sib_k in targets[1:]:
            bs = bucket[sib_k]
            if not bs["shared_analysis_ref"]:
                bs["shared_analysis_ref"] = {
                    "primary_key": primary_key,
                    "primary_issue_number": int(primary_key),
                    "primary_title": mutairi_recs[primary_key]["title"],
                    "covers_issues": num_targets,
                }

        sid_ledger_records.append({
            "sub_id": sid,
            "mode": "multi",
            "targets": targets,
            "source_entries": len(raw_entries),
            "entry_modes": dict(sid_entry_modes),
            "has_mahall_niza": bool(mn_clean),
            "has_analysis": any(bool(an_clean[ax]) for ax in ANALYSIS_AXES),
        })

    # Attach linked_witness_refs sorted by primary_issue_number
    for (sib_k, _prim_k), ref_obj in sorted(
        linked_ref_acc.items(), key=lambda x: (int(x[0][0]) if x[0][0].isdigit() else 0, int(x[1]["primary_issue_number"]))
    ):
        bucket[sib_k]["linked_witness_refs"].append(ref_obj)
        routing_stats["linked_witness_ref_pointers"] += 1

    # Deduplicate entries per target & finalize records
    total_kept_entries = 0
    total_deduped_entries = 0
    unique_src_hashes_kept: set[str] = set()
    deduped_src_hashes: set[str] = set()
    covered_issues_count = 0
    pending_issues_count = 0
    analysis_records_count = 0
    leftover_xy_hits: list[tuple[str, str, str]] = []
    xy_check_rx = re.compile(r"(?<![\d.])(\d{1,3}\.\d{1,2})(?![\d.])")
    known_sids_set = set(sid_to_targets.keys())

    final_by_book: dict[int, list[dict]] = defaultdict(list)

    for k in ordered_keys:
        b = bucket[k]
        kept, dups = dedup_and_sort_entries(b["entries"])
        for e in kept:
            if "_src_hash" in e:
                unique_src_hashes_kept.add(e["_src_hash"])
        for e in dups:
            if "_src_hash" in e:
                deduped_src_hashes.add(e["_src_hash"])

        # Strip internal tracking keys before serializing
        clean_entries = []
        for e in kept:
            ce = {kk: vv for kk, vv in e.items() if not kk.startswith("_")}
            clean_entries.append(ce)

        total_kept_entries += len(clean_entries)
        total_deduped_entries += len(dups)

        has_an = any(bool(b["analysis"][ax].strip()) for ax in ANALYSIS_AXES)
        if has_an:
            analysis_records_count += 1
        final_analysis = b["analysis"] if has_an else None

        # Verify zero leftover legacy X.Y references in mahall_niza or analysis
        for m in xy_check_rx.findall(b["mahall_niza"] or ""):
            if m in known_sids_set:
                leftover_xy_hits.append((k, "mahall_niza", m))
        if final_analysis:
            for ax in ANALYSIS_AXES:
                for m in xy_check_rx.findall(final_analysis[ax] or ""):
                    if m in known_sids_set:
                        leftover_xy_hits.append((k, f"analysis.{ax}", m))

        if b["kind"] == "issue":
            if b["status"] == "covered":
                covered_issues_count += 1
            else:
                pending_issues_count += 1

        out_rec = {
            "key": b["key"],
            "kind": b["kind"],
            "issue_number": b["issue_number"],
            "book_index": b["book_index"],
            "book_title": b["book_title"],
            "chapter_index": b["chapter_index"],
            "chapter_title": b["chapter_title"],
            "title": b["title"],
            "mutairi_marginal_title": b["mutairi_marginal_title"],
            "printed_pages": b["printed_pages"],
            "mukhtasar_location": b["mukhtasar_location"],
            "futuhi_matn": b["futuhi_matn"],
            "status": b["status"],
            "mahall_niza": b["mahall_niza"],
            "entries": clean_entries,
            "linked_witness_refs": b["linked_witness_refs"],
            "analysis": final_analysis,
        }
        if b.get("covers_issues") and len(b["covers_issues"]) > 1:
            out_rec["covers_issues"] = b["covers_issues"]
        if b.get("shared_analysis_ref") and not has_an:
            out_rec["shared_analysis_ref"] = b["shared_analysis_ref"]

        final_by_book[int(b["book_index"])].append(out_rec)

    if leftover_xy_hits:
        raise RuntimeError(f"Leftover legacy X.Y references detected: {leftover_xy_hits[:10]}")

    # Write output bundles: data/tatawwur_810/book_01.js .. book_12.js + manifest.js
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    books_manifest_out: list[dict] = []
    manifest_items_out: list[dict] = []

    for book in bm["books"]:
        bi = int(book["book_index"])
        items_in_book = final_by_book[bi]
        rel_file = f"data/tatawwur_810/book_{bi:02d}.js"
        out_path = REPO_ROOT / rel_file

        payload_json = json.dumps(items_in_book, ensure_ascii=False, separators=(",", ":"))
        js_code = (
            f"/* Auto-generated Tatawwur 810 Bundle — Book {bi:02d} */\n"
            f"window.TATAWWUR_810_DATA=window.TATAWWUR_810_DATA||{{}};\n"
            f"(function(arr){{"
            f"for(var i=0;i<arr.length;i++){{window.TATAWWUR_810_DATA[arr[i].key]=arr[i];}}"
            f"if(typeof window.TATAWWUR_810_REGISTER==='function'){{window.TATAWWUR_810_REGISTER({bi},arr);}}"
            f"}})({payload_json});\n"
        )
        out_path.write_text(js_code, encoding="utf-8")

        b_issues = [x for x in items_in_book if x["kind"] == "issue"]
        b_cov = sum(1 for x in b_issues if x["status"] == "covered")
        b_pend = sum(1 for x in b_issues if x["status"] == "pending")
        b_entries = sum(len(x["entries"]) for x in items_in_book)

        books_manifest_out.append({
            "book_index": bi,
            "file": rel_file,
            "title": book["book_or_bab"],
            "issue_start": int(book["start_issue"]),
            "issue_end": int(book["end_issue"]),
            "total_issues": len(b_issues),
            "covered_issues": b_cov,
            "pending_issues": b_pend,
            "entries_count": b_entries,
            "chapters": [
                {
                    "chapter_index": ci,
                    "chapter_title": ch["chapter_or_fasl"],
                    "issue_start": int(ch["start_issue"]),
                    "issue_end": int(ch["end_issue"]),
                }
                for ci, ch in enumerate(book["chapters"], 1)
            ],
        })

        for x in items_in_book:
            lnk_count = sum(int(r.get("count") or 0) for r in x.get("linked_witness_refs") or [])
            manifest_items_out.append({
                "k": x["key"],
                "kind": x["kind"],
                "num": x["issue_number"],
                "b": bi,
                "ch": x["chapter_index"],
                "chT": x["chapter_title"],
                "t": x["title"],
                "mg": x["mutairi_marginal_title"],
                "pp": x["printed_pages"],
                "st": x["status"],
                "n": len(x["entries"]),
                "lnk": lnk_count,
                "hasAn": bool(x["analysis"] or x.get("shared_analysis_ref")),
                "mn": (x["mahall_niza"] or "")[:220],
            })

    manifest_obj = {
        "schema": "tatawwur_mutairi_810_v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "stats": {
            "total_issues": 810,
            "covered_issues": covered_issues_count,
            "pending_issues": pending_issues_count,
            "total_records": len(manifest_items_out),
            "total_books": len(books_manifest_out),
            "total_chapters": sum(len(b["chapters"]) for b in books_manifest_out),
            "total_sources": len(sources_list),
            "source_entries_total": total_source_entries,
            "primary_entries_total": total_kept_entries,
            "deduped_exact_entries": total_deduped_entries,
            "linked_witness_ref_pointers": routing_stats["linked_witness_ref_pointers"],
            "analysis_records_count": analysis_records_count,
            "xrefs_rewritten": total_xrefs_rewritten,
        },
        "sources": sources_list,
        "books": books_manifest_out,
        "items": manifest_items_out,
    }

    manifest_path = OUT_DIR / "manifest.js"
    manifest_js = (
        "/* Auto-generated Tatawwur 810 Manifest — Pure [1]–[810] + intro + outro */\n"
        f"window.TATAWWUR_810_MANIFEST={json.dumps(manifest_obj, ensure_ascii=False, separators=(',', ':'))};\n"
    )
    manifest_path.write_text(manifest_js, encoding="utf-8")

    # Write provenance ledger
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    ledger_path = AUDIT_DIR / "tatawwur_810_provenance_ledger.json"
    # Verify 100% source entry hash coverage
    all_source_hashes = set()
    for it in legacy_items:
        sid = str(it["sub_id"])
        for e in it.get("entries") or []:
            all_source_hashes.add(sha12(f"{sid}|{e.get('source_key')}|{e.get('citation')}|{e.get('verbatim_text')}"))
    accounted_hashes = unique_src_hashes_kept | deduped_src_hashes
    missing_hashes = all_source_hashes - accounted_hashes

    ledger_obj = {
        "schema": "tatawwur_810_provenance_ledger_v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_summary": {
            "total_sub_issues": len(legacy_items),
            "total_source_entries": total_source_entries,
            "unique_source_entry_hashes": len(all_source_hashes),
        },
        "output_summary": {
            "total_records": len(manifest_items_out),
            "total_issues": 810,
            "covered_issues": covered_issues_count,
            "pending_issues": pending_issues_count,
            "primary_entries_kept": total_kept_entries,
            "deduped_exact_entries": total_deduped_entries,
            "accounted_source_entry_hashes": len(accounted_hashes),
            "missing_source_entry_hashes": len(missing_hashes),
            "analysis_records_with_full_text": analysis_records_count,
            "xrefs_rewritten": total_xrefs_rewritten,
            "leftover_legacy_xy_refs": len(leftover_xy_hits),
        },
        "routing_stats": routing_stats,
        "sub_issues": sid_ledger_records,
    }
    ledger_path.write_text(json.dumps(ledger_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    # Syntax-check all 13 generated JS files with node --check
    for js_file in [manifest_path] + [OUT_DIR / f"book_{i:02d}.js" for i in range(1, 13)]:
        subprocess.run(["node", "--check", str(js_file)], check=True)

    total_mb = sum(p.stat().st_size for p in OUT_DIR.glob("*.js")) / (1024 * 1024)
    print("\n=== TATAWWUR 810 BUILD COMPLETE ===")
    print(f"  Output dir: {OUT_DIR} ({total_mb:.2f} MB across 13 JS files, all node --check PASS)")
    print(f"  Records: {len(manifest_items_out)} (intro + 810 issues + outro)")
    print(f"  Covered issues: {covered_issues_count} | Pending issues: {pending_issues_count}")
    print(f"  Source entries: {total_source_entries} | Kept: {total_kept_entries} | Deduped exact: {total_deduped_entries}")
    print(f"  Unique source hashes accounted: {len(accounted_hashes)}/{len(all_source_hashes)} (missing: {len(missing_hashes)})")
    print(f"  Routing breakdown: {routing_stats}")
    print(f"  Legacy X.Y xrefs rewritten: {total_xrefs_rewritten} | Leftover: {len(leftover_xy_hits)}")
    print(f"  Ledger saved to: {ledger_path}")
    if missing_hashes:
        raise RuntimeError(f"Missing {len(missing_hashes)} source entry hashes!")


if __name__ == "__main__":
    main()
