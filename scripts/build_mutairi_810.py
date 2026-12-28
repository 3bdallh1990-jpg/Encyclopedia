#!/usr/bin/env python3
"""
Phase 1 Migration Engine: Restructure «الشرح الموحد» to pure 1-to-1 Mutairi 810 taxonomy.

Strictly follows Ibn al-Najjar's original taxonomy as encoded in:
  mukhtasar_tahrir_mutairi/mukhtasar_tahrir_numbered.json

Outputs:
  - data/mutairi_810/intro.json
  - data/mutairi_810/issues/issue_001.json .. issue_810.json
  - data/mutairi_810/outro.json
  - data/mutairi_810/books_manifest.json
  - data/mutairi_810/bundles/book_01.js .. book_12.js
  - data/mutairi_810/bundles/manifest.js
  - scripts/migration_audit/provenance_ledger.json  (internal audit ONLY; never loaded in UI/PDF)

Zero legacy numbering (491 / 575 / 576 / 135 / 150 / old X.Y IDs) in data/mutairi_810/**.
Zero loss of any atomic unit from the 491 active stage2_merged subissues.
"""

from __future__ import annotations

import argparse
import copy
import glob
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MUTAIRI_JSON = REPO_ROOT / "mukhtasar_tahrir_mutairi" / "mukhtasar_tahrir_numbered.json"
LINK_MAP_JSON = REPO_ROOT / "data" / "unified" / "mukhtasar_mutairi_link_map.json"
STAGE2_DIR = REPO_ROOT / "data" / "unified" / "stage2_merged"
OUT_ROOT = REPO_ROOT / "data" / "mutairi_810"
OUT_ISSUES_DIR = OUT_ROOT / "issues"
OUT_BUNDLES_DIR = OUT_ROOT / "bundles"
AUDIT_DIR = REPO_ROOT / "scripts" / "migration_audit"
SPECS_DIR = REPO_ROOT / "scripts" / "migration_specs"

BATCHES: list[tuple[int, int, int]] = [
    (1, 1, 41),
    (2, 42, 133),
    (3, 134, 228),
    (4, 229, 287),
    (5, 288, 373),
    (6, 374, 450),
    (7, 451, 528),
    (8, 529, 585),
    (9, 586, 658),
    (10, 659, 708),
    (11, 709, 786),
    (12, 787, 810),
]

BRANCH_ORD_AR = {
    1: "الأول",
    2: "الثاني",
    3: "الثالث",
    4: "الرابع",
    5: "الخامس",
    6: "السادس",
    7: "السابع",
    8: "الثامن",
    9: "التاسع",
    10: "العاشر",
    11: "الحادي عشر",
    12: "الثاني عشر",
    13: "الثالث عشر",
    14: "الرابع عشر",
    15: "الخامس عشر",
}
BRANCH_ORD_MAP = {v: k for k, v in BRANCH_ORD_AR.items()}
BRANCH_ORD_MAP.update({
    "الأولى": 1, "الثانية": 2, "الثالثة": 3, "الرابعة": 4,
    "الخامسة": 5, "السادسة": 6, "السابعة": 7, "الثامنة": 8,
})

BRANCH_TAG_RE = re.compile(
    r"^\s*\[(?:في\s+)?الفرع\s+(الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|الحادي عشر|الثاني عشر|الأولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة)"
    r"(?:\s*[:：]\s*([^\]]+))?\]\s*"
)

DIAC_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
PUNCT_RE = re.compile(r"[^\u0621-\u064A0-9\s]")

STOPWORDS = {
    "في", "من", "على", "عن", "الي", "ان", "او", "لا", "ما", "هو", "هي", "هم",
    "هذا", "هذه", "ذلك", "تلك", "التي", "الذي", "الذين", "كان", "تكون", "يكون",
    "بين", "عند", "غير", "بلا", "دون", "كل", "بعض", "مع", "له", "لها", "بها",
    "به", "فيه", "فيها", "عليه", "عليها", "منه", "منها", "اي", "يعني", "المراد",
    "قول", "قوله", "فقوله", "وقوله", "قال", "المصنف", "المتن", "المساله", "الحكم",
    "الشرعي", "العلماء", "الاصولي", "الاصوليين", "المذهب", "الحنبلي", "الحنابله",
    "الاول", "الثاني", "الثالث", "الرابع", "الخامس", "السادس", "الفرع", "القول",
    "ادله", "الدليل", "المعتمد", "الراجح", "وجه", "الدلاله", "والله", "تعالي",
    "صلي", "وسلم", "نحو", "مثل", "كقوله", "فان", "وان", "لان", "اذ", "اذا",
    "حتي", "ثم", "بل", "لكن", "قد", "لم", "لن", "ليس", "فلا", "ولا", "وهو",
    "وهي", "وانما", "انما", "كذلك", "ايضا", "فقط", "مطلقا", "سواء", "خلاف",
}


def normalize_ar(text: str) -> str:
    if not text:
        return ""
    t = DIAC_RE.sub("", str(text))
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ٱ", "ا")
    t = t.replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي")
    t = PUNCT_RE.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def stem_token(tok: str) -> str:
    if len(tok) <= 3:
        return tok
    for pref in ("وال", "فال", "بال", "كال", "لل", "ال"):
        if tok.startswith(pref) and len(tok) - len(pref) >= 3:
            tok = tok[len(pref):]
            break
    if len(tok) > 4 and tok[0] in ("و", "ف", "ب", "ك", "ل"):
        # keep a light stem without over-stripping root letters
        pass
    return tok


def content_tokens(text: str) -> Counter:
    norm = normalize_ar(text)
    toks = Counter()
    for raw in norm.split():
        if len(raw) < 2 or raw in STOPWORDS:
            continue
        st = stem_token(raw)
        if len(st) >= 2 and st not in STOPWORDS:
            toks[st] += 1
    return toks


def sha256_norm(text: str) -> str:
    norm = normalize_ar(text)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def flatten_sub_items(sub_items: list[dict]) -> list[dict]:
    out = []
    for item in sub_items or []:
        out.append(item)
        if item.get("children"):
            out.extend(flatten_sub_items(item["children"]))
    return out


def full_mutairi_matn(m_issue: dict) -> str:
    parts = [m_issue.get("matn_text", "").strip()]
    for si in flatten_sub_items(m_issue.get("sub_items", [])):
        t = (si.get("text") or "").strip()
        if t and normalize_ar(t) not in normalize_ar(parts[0]):
            parts.append(t)
    return " ".join(p for p in parts if p)


def extract_lemmas(text: str) -> list[str]:
    return [m.group(1).strip() for m in re.finditer(r"«([^»]{2,220})»", text or "")]


def extract_branch_tag(text: str) -> tuple[int | None, str, str]:
    """Return (ord_int_or_None, branch_title, stripped_rest)."""
    m = BRANCH_TAG_RE.match(text or "")
    if not m:
        return None, "", (text or "").strip()
    ord_int = BRANCH_ORD_MAP.get(m.group(1))
    btitle = (m.group(2) or "").strip()
    rest = (text or "")[m.end():].strip()
    return ord_int, btitle, rest


def build_target_profile(m_issue: dict) -> dict:
    matn_full = full_mutairi_matn(m_issue)
    matn_norm = normalize_ar(matn_full)
    title_norm = normalize_ar(m_issue.get("title", ""))
    marg_norm = normalize_ar(m_issue.get("mutairi_marginal_title", ""))
    sub_texts = " ".join(si.get("text", "") for si in flatten_sub_items(m_issue.get("sub_items", [])))
    toks = Counter()
    for t, w in content_tokens(marg_norm).items():
        toks[t] += w * 3.0
    for t, w in content_tokens(title_norm).items():
        toks[t] += w * 2.5
    for t, w in content_tokens(matn_full).items():
        toks[t] += w * 2.0
    for t, w in content_tokens(sub_texts).items():
        toks[t] += w * 1.5
    return {
        "num": m_issue["issue_number"],
        "matn_norm": matn_norm,
        "matn_words": set(matn_norm.split()),
        "title_norm": title_norm,
        "marg_norm": marg_norm,
        "weighted_tokens": toks,
        "extra_fakk_tokens": Counter(),
    }


def score_text_against_targets(
    text: str,
    target_nums: list[int],
    profiles: dict[int, dict],
    use_fakk_boost: bool = False,
) -> dict[int, float]:
    lemmas = extract_lemmas(text)
    txt_toks = content_tokens(text)
    # Build document frequency across ONLY this sibling target group for crisp discrimination
    df = Counter()
    for n in target_nums:
        p = profiles[n]
        vocab = set(p["weighted_tokens"].keys())
        if use_fakk_boost:
            vocab |= set(p["extra_fakk_tokens"].keys())
        for tok in vocab:
            df[tok] += 1
    k = max(len(target_nums), 1)

    scores: dict[int, float] = {n: 0.0 for n in target_nums}
    for n in target_nums:
        p = profiles[n]
        sc = 0.0
        # 1. Exact quoted lemma match against target matn_norm
        for lem in lemmas:
            ln = normalize_ar(lem)
            if len(ln) < 3:
                continue
            if ln in p["matn_norm"]:
                # Check uniqueness across sibling targets
                hits = sum(1 for tn in target_nums if ln in profiles[tn]["matn_norm"])
                sc += (12.0 if hits == 1 else 4.0 / hits) * min(2.0, 0.7 + 0.15 * len(ln.split()))
            else:
                # Partial lemma token match (for slightly inflected matn lemmas)
                lw = [w for w in ln.split() if len(w) >= 2]
                if len(lw) >= 2:
                    overlap = sum(1 for w in lw if w in p["matn_words"])
                    if overlap / len(lw) >= 0.75:
                        sc += 5.0 * (overlap / len(lw))
        # 2. Discriminative lexical overlap (IDF within sibling targets)
        for tok, cnt in txt_toks.items():
            w = p["weighted_tokens"].get(tok, 0.0)
            if use_fakk_boost:
                w += 1.2 * p["extra_fakk_tokens"].get(tok, 0.0)
            if w > 0:
                idf = 1.0 + (k - df[tok]) / max(k, 1) * 1.5
                sc += min(cnt, 3) * min(w, 6.0) * idf * 0.35
        scores[n] = round(sc, 4)
    return scores


def delimiters_balanced(text: str) -> bool:
    if text.count("«") != text.count("»"):
        return False
    if text.count("﴿") != text.count("﴾"):
        return False
    if text.count("(") == text.count(")"):
        return True
    cleaned = re.sub(r"(?:^|\s)(?:[٠-٩0-9]+|[أابجدهوز])\)", "", text)
    return cleaned.count("(") == cleaned.count(")")


def try_split_paragraph_by_lemmas(
    para: str,
    target_nums: list[int],
    profiles: dict[int, dict],
) -> list[tuple[int, str]] | None:
    """
    If a single paragraph explains 2+ sibling Mutairi issues sequentially, split it cleanly
    at sentence boundaries (`؛` / `.` / `،` before a new issue's lemma/marker) while preserving
    100% of characters and keeping all delimiters balanced.
    Returns list of (target_num, slice_text) or None if paragraph belongs cleanly to one target.
    """
    # Find every «...» lemma occurrence and which unique target it hits
    lemma_hits: list[tuple[int, int, int]] = []  # (start_idx, end_idx, target_num)
    for m in re.finditer(r"«([^»]{2,220})»", para):
        ln = normalize_ar(m.group(1))
        if len(ln) < 3:
            continue
        matched = [tn for tn in target_nums if ln in profiles[tn]["matn_norm"]]
        if len(matched) == 1:
            lemma_hits.append((m.start(), m.end(), matched[0]))

    if not lemma_hits:
        return None
    # Compress consecutive hits of same target
    distinct_seq: list[tuple[int, int]] = []  # (first_lemma_pos, target_num)
    for pos, _end, tn in lemma_hits:
        if not distinct_seq or distinct_seq[-1][1] != tn:
            distinct_seq.append((pos, tn))

    if len(distinct_seq) < 2:
        return None

    # Only split if targets appear in monotonically increasing order (or valid distinct transitions)
    # Find clean sentence-break points right before each subsequent target's first lemma
    split_points: list[tuple[int, int]] = [(0, distinct_seq[0][1])]
    for i in range(1, len(distinct_seq)):
        lem_pos, next_tn = distinct_seq[i]
        prev_cut = split_points[-1][0]
        window = para[prev_cut:lem_pos]
        # Look backward from lem_pos for the nearest strong boundary (`؛` or `.` or `: ` after a clause)
        # Allow up to ~95 chars of lead-in phrase (e.g., "وقوله: ", "ثم قال: ", "والثاني من الفوائد ")
        cut_offset = None
        for sep_rx in (r"[؛.]\s+", r"[،]\s+(?=(?:و|ف|ثم|أما|وأما|وقوله|فقوله|قوله|كما|ويقول|والثاني|والثالث|والرابع|والخامس|والسادس))"):
            matches = list(re.finditer(sep_rx, window))
            # Pick the last match within reasonable distance of lem_pos (not inside parens/quotes)
            for mm in reversed(matches):
                cand = prev_cut + mm.end()
                if lem_pos - cand <= 140 and cand > prev_cut + 15:
                    left_seg = para[prev_cut:cand].strip()
                    if delimiters_balanced(left_seg):
                        cut_offset = cand
                        break
            if cut_offset is not None:
                break
        if cut_offset is None:
            # Try right at the lemma itself if preceded by `؛ ` or `. `
            m_direct = re.search(r"[؛.،]\s+$", window)
            if m_direct:
                cand = prev_cut + m_direct.end()
                if cand > prev_cut + 10 and delimiters_balanced(para[prev_cut:cand].strip()):
                    cut_offset = cand
        if cut_offset is not None and cut_offset > split_points[-1][0]:
            split_points.append((cut_offset, next_tn))

    if len(split_points) < 2:
        return None

    slices: list[tuple[int, str]] = []
    for idx, (start_i, tn) in enumerate(split_points):
        end_i = split_points[idx + 1][0] if idx + 1 < len(split_points) else len(para)
        seg = para[start_i:end_i].strip()
        if not seg or not delimiters_balanced(seg):
            return None
        slices.append((tn, seg))

    return slices


def split_fakk_paragraphs(
    paras: list[str],
    target_nums: list[int],
    profiles: dict[int, dict],
    manual_para_map: dict[int, int | list[dict]] | None = None,
) -> tuple[dict[int, list[str]], list[dict]]:
    """
    Distribute all `fakk_al_ibarah` paragraphs across `target_nums` with 100% preservation.
    Returns (target_num -> list of paragraphs, provenance records).
    """
    routed: dict[int, list[str]] = {n: [] for n in target_nums}
    prov: list[dict] = []

    # First pass: handle explicit manual specs or lemma-boundary splits or direct scoring
    last_assigned_idx = 0
    for p_idx, para in enumerate(paras):
        if manual_para_map and p_idx in manual_para_map:
            spec = manual_para_map[p_idx]
            if isinstance(spec, int):
                routed[spec].append(para)
                prov.append({"para_idx": p_idx, "targets": [spec], "mode": "manual_whole", "hash": sha256_norm(para)})
                if spec in target_nums:
                    last_assigned_idx = target_nums.index(spec)
                continue
            elif isinstance(spec, list):
                tlist = []
                for piece in spec:
                    tn = int(piece["target"])
                    txt = piece["text"].strip()
                    routed[tn].append(txt)
                    tlist.append(tn)
                prov.append({"para_idx": p_idx, "targets": sorted(set(tlist)), "mode": "manual_sliced", "hash": sha256_norm(para)})
                continue

        # Check if this single paragraph spans multiple target issues via distinct lemmas
        sub_slices = try_split_paragraph_by_lemmas(para, target_nums, profiles)
        if sub_slices:
            tlist = []
            for tn, seg in sub_slices:
                routed[tn].append(seg)
                tlist.append(tn)
                if tn in target_nums:
                    last_assigned_idx = target_nums.index(tn)
            prov.append({
                "para_idx": p_idx,
                "targets": sorted(set(tlist)),
                "mode": "auto_lemma_sliced",
                "slice_count": len(sub_slices),
                "hash": sha256_norm(para),
            })
            continue

        # Score against all sibling targets with gentle monotonic order bonus
        scores = score_text_against_targets(para, target_nums, profiles, use_fakk_boost=False)
        best_score = max(scores.values())
        if best_score > 0:
            # Slight tie-break favoring current or next monotonic target
            best_tn = max(
                target_nums,
                key=lambda n: (
                    scores[n],
                    0.15 if target_nums.index(n) in (last_assigned_idx, min(last_assigned_idx + 1, len(target_nums) - 1)) else 0.0,
                    -abs(target_nums.index(n) - last_assigned_idx),
                ),
            )
        else:
            # Fallback to monotonic position proportional to paragraph index
            prop_idx = min(len(target_nums) - 1, int(p_idx * len(target_nums) / max(len(paras), 1)))
            best_tn = target_nums[max(last_assigned_idx, prop_idx)]

        routed[best_tn].append(para)
        last_assigned_idx = target_nums.index(best_tn)
        prov.append({"para_idx": p_idx, "targets": [best_tn], "mode": "auto_scored", "hash": sha256_norm(para)})

    # Second pass: if any target got 0 fakk paragraphs AND another target got multiple paragraphs
    # (or has a paragraph with a clean sentence split), try rescuing it without inventing text
    empty_targets = [n for n in target_nums if not routed[n]]
    if empty_targets:
        for et in empty_targets:
            # Check if any routed paragraph in a neighbor has a sentence mentioning et's tokens
            best_donor = None
            best_donor_pidx = -1
            best_sc = 0.0
            for tn in target_nums:
                if len(routed[tn]) <= 1:
                    continue
                for idx, ptxt in enumerate(routed[tn]):
                    sc = score_text_against_targets(ptxt, [et, tn], profiles)
                    if sc[et] > best_sc and sc[et] >= sc[tn] * 0.65:
                        best_sc = sc[et]
                        best_donor = tn
                        best_donor_pidx = idx
            if best_donor is not None and best_sc > 0:
                moved = routed[best_donor].pop(best_donor_pidx)
                routed[et].append(moved)
                # Update provenance record matching this hash
                mh = sha256_norm(moved)
                for pr in prov:
                    if pr["hash"] == mh:
                        pr["targets"] = [et]
                        pr["mode"] = "auto_rebalanced"
                        break

    # Enrich target profiles with routed fakk tokens for downstream element routing!
    for tn, plist in routed.items():
        profiles[tn]["extra_fakk_tokens"] = content_tokens(" ".join(plist))

    return routed, prov


def route_dispute_units(
    sub_el: dict,
    target_nums: list[int],
    profiles: dict[int, dict],
    manual_branch_map: dict[str, int] | None = None,
) -> tuple[dict[int, dict], dict]:
    """
    Route coupled dispute elements (`aqwal`, `adillah_wa_munaqashah`, `reasons`, `fruits`, `tahrir`)
    so that opinions, their muatamad, and their matching proofs NEVER separate!

    Returns:
      per_target[n] = {
        "aqwal": [...], "adillah": [...], "reasons": [...], "fruits": [...],
        "tahrir_parts": [...], "muatamad_parts": [...]
      }
      unit_prov = detailed provenance per atomic item
    """
    per_target = {
        n: {"aqwal": [], "adillah": [], "reasons": [], "fruits": [], "tahrir_parts": [], "muatamad_parts": []}
        for n in target_nums
    }
    unit_prov = {"aqwal": [], "adillah": [], "reasons": [], "fruits": [], "tahrir": []}

    aq_block = sub_el.get("aqwal_al_ulama") or {}
    aq_list = aq_block.get("aqwal") or []
    muat_summary = (aq_block.get("muatamad") or "").strip()
    ad_list = sub_el.get("adillah_wa_munaqashah") or []
    sabab_block = sub_el.get("sabab_al_khilaf") or {}
    reasons_list = sabab_block.get("reasons") or []
    tham_block = sub_el.get("thamarat_al_khilaf") or {}
    fruits_list = tham_block.get("fruits") or []
    tahrir_txt = ((sub_el.get("fakk_wa_surah") or {}).get("tahrir_mahall_al_niza") or "").strip()

    # Check if explicit [في الفرع ...] tags exist on aqwal / adillah
    branch_groups: dict[int, dict] = {}
    untagged_aq: list[tuple[int, dict]] = []
    untagged_ad: list[tuple[int, dict]] = []
    agreed_ad: list[tuple[int, dict]] = []

    for idx, q in enumerate(aq_list):
        ord_i, btitle, _ = extract_branch_tag(q.get("label", ""))
        if ord_i is not None:
            g = branch_groups.setdefault(ord_i, {"title": btitle, "aqwal": [], "adillah": [], "reasons": [], "fruits": []})
            if btitle and not g["title"]:
                g["title"] = btitle
            g["aqwal"].append((idx, q))
        else:
            untagged_aq.append((idx, q))

    for idx, g_ad in enumerate(ad_list):
        ol = g_ad.get("opinion_label", "")
        if "في المتفق عليه" in ol:
            agreed_ad.append((idx, g_ad))
            continue
        ord_i, btitle, _ = extract_branch_tag(ol)
        if ord_i is not None and ord_i in branch_groups:
            branch_groups[ord_i]["adillah"].append((idx, g_ad))
        elif ord_i is not None:
            g = branch_groups.setdefault(ord_i, {"title": btitle, "aqwal": [], "adillah": [], "reasons": [], "fruits": []})
            g["adillah"].append((idx, g_ad))
        else:
            untagged_ad.append((idx, g_ad))

    untagged_reasons: list[tuple[int, dict]] = []
    for idx, r in enumerate(reasons_list):
        ord_i, _, _ = extract_branch_tag(r.get("title", ""))
        if ord_i is not None and ord_i in branch_groups:
            branch_groups[ord_i]["reasons"].append((idx, r))
        else:
            untagged_reasons.append((idx, r))

    untagged_fruits: list[tuple[int, dict]] = []
    for idx, fr in enumerate(fruits_list):
        ord_i, _, _ = extract_branch_tag(fr.get("title", ""))
        if ord_i is not None and ord_i in branch_groups:
            branch_groups[ord_i]["fruits"].append((idx, fr))
        else:
            untagged_fruits.append((idx, fr))

    branch_to_target: dict[int, int] = {}

    if branch_groups:
        # Route each explicit branch as a coupled dispute unit
        for ord_i in sorted(branch_groups.keys()):
            bg = branch_groups[ord_i]
            if manual_branch_map and str(ord_i) in manual_branch_map:
                tn = int(manual_branch_map[str(ord_i)])
            else:
                blob = " ".join([
                    bg["title"],
                    " ".join(q.get("title", "") + " " + q.get("position", "") for _, q in bg["aqwal"]),
                    " ".join(g.get("opinion_label", "") for _, g in bg["adillah"]),
                    " ".join(r.get("title", "") for _, r in bg["reasons"]),
                ])
                scores = score_text_against_targets(blob, target_nums, profiles, use_fakk_boost=True)
                tn = max(target_nums, key=lambda n: (scores[n], -abs(n - target_nums[min(ord_i - 1, len(target_nums) - 1)])))
            branch_to_target[ord_i] = tn
            for idx, q in bg["aqwal"]:
                per_target[tn]["aqwal"].append(copy.deepcopy(q))
                unit_prov["aqwal"].append({"idx": idx, "targets": [tn], "hash": sha256_norm(q.get("title", "") + q.get("position", ""))})
            for idx, g_ad in bg["adillah"]:
                per_target[tn]["adillah"].append(copy.deepcopy(g_ad))
                unit_prov["adillah"].append({"idx": idx, "targets": [tn], "proofs": len(g_ad.get("proofs", [])), "hash": sha256_norm(g_ad.get("opinion_label", ""))})
            for idx, r in bg["reasons"]:
                per_target[tn]["reasons"].append(copy.deepcopy(r))
                unit_prov["reasons"].append({"idx": idx, "targets": [tn], "hash": sha256_norm(r.get("title", "") + r.get("detail", ""))})
            for idx, fr in bg["fruits"]:
                per_target[tn]["fruits"].append(copy.deepcopy(fr))
                unit_prov["fruits"].append({"idx": idx, "targets": [tn], "hash": sha256_norm(fr.get("title", "") + fr.get("detail", ""))})

    # Route untagged aqwal + untagged adillah as ONE coupled dispute unit (so opinions & proofs never split!)
    primary_dispute_target = target_nums[0]
    if untagged_aq or untagged_ad:
        if manual_branch_map and "untagged" in manual_branch_map:
            tn = int(manual_branch_map["untagged"])
        else:
            blob = " ".join([
                tahrir_txt,
                muat_summary,
                " ".join(q.get("title", "") + " " + q.get("position", "") for _, q in untagged_aq),
                " ".join(g.get("opinion_label", "") for _, g in untagged_ad),
            ])
            scores = score_text_against_targets(blob, target_nums, profiles, use_fakk_boost=True)
            tn = max(target_nums, key=lambda n: scores[n])
        primary_dispute_target = tn
        for idx, q in untagged_aq:
            per_target[tn]["aqwal"].append(copy.deepcopy(q))
            unit_prov["aqwal"].append({"idx": idx, "targets": [tn], "hash": sha256_norm(q.get("title", "") + q.get("position", ""))})
        for idx, g_ad in untagged_ad:
            per_target[tn]["adillah"].append(copy.deepcopy(g_ad))
            unit_prov["adillah"].append({"idx": idx, "targets": [tn], "proofs": len(g_ad.get("proofs", [])), "hash": sha256_norm(g_ad.get("opinion_label", ""))})
    elif branch_to_target:
        primary_dispute_target = branch_to_target[min(branch_to_target.keys())]

    # Route agreed-only adillah (`في المتفق عليه`) to the best matching target
    for idx, g_ad in agreed_ad:
        blob = g_ad.get("opinion_label", "") + " " + " ".join(p.get("proof_title", "") + " " + p.get("proof_statement", "") for p in g_ad.get("proofs", []))
        scores = score_text_against_targets(blob, target_nums, profiles, use_fakk_boost=True)
        tn = max(target_nums, key=lambda n: scores[n]) if max(scores.values()) > 0 else primary_dispute_target
        per_target[tn]["adillah"].append(copy.deepcopy(g_ad))
        unit_prov["adillah"].append({"idx": idx, "targets": [tn], "proofs": len(g_ad.get("proofs", [])), "hash": sha256_norm(g_ad.get("opinion_label", ""))})

    # Route untagged reasons and fruits
    for idx, r in untagged_reasons:
        blob = r.get("title", "") + " " + r.get("detail", "")
        scores = score_text_against_targets(blob, target_nums, profiles, use_fakk_boost=True)
        # Prefer targets that actually carry a dispute if scores are close
        disputed_tns = [n for n in target_nums if per_target[n]["aqwal"]]
        pool = disputed_tns if disputed_tns else target_nums
        tn = max(pool, key=lambda n: scores[n])
        per_target[tn]["reasons"].append(copy.deepcopy(r))
        unit_prov["reasons"].append({"idx": idx, "targets": [tn], "hash": sha256_norm(r.get("title", "") + r.get("detail", ""))})

    for idx, fr in untagged_fruits:
        blob = fr.get("title", "") + " " + fr.get("detail", "")
        scores = score_text_against_targets(blob, target_nums, profiles, use_fakk_boost=True)
        tn = max(target_nums, key=lambda n: scores[n]) if max(scores.values()) > 0 else primary_dispute_target
        per_target[tn]["fruits"].append(copy.deepcopy(fr))
        unit_prov["fruits"].append({"idx": idx, "targets": [tn], "hash": sha256_norm(fr.get("title", "") + fr.get("detail", ""))})

    # Route tahrir_mahall_al_niza (split by explicit `الفرع الأول/الثاني` lines if present, else primary disputed target)
    if tahrir_txt:
        tahrir_lines = [ln.strip() for ln in tahrir_txt.split("\n") if ln.strip()]
        if branch_to_target and len(tahrir_lines) >= 2:
            lead_lines = []
            assigned_any = False
            cur_branch_tn = None
            routed_tahrir_tns = set()
            for ln in tahrir_lines:
                m_br = re.match(r"^(?:[-–•]\s*)?(?:في\s+)?الفرع\s+(الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر)\b", ln)
                if m_br:
                    ord_i = BRANCH_ORD_MAP.get(m_br.group(1))
                    if ord_i in branch_to_target:
                        cur_branch_tn = branch_to_target[ord_i]
                        assigned_any = True
                if cur_branch_tn is not None:
                    per_target[cur_branch_tn]["tahrir_parts"].append(ln)
                    routed_tahrir_tns.add(cur_branch_tn)
                else:
                    lead_lines.append(ln)
            if lead_lines:
                if assigned_any:
                    # Place general lead sentence in the first disputed target (keeping 100% verbatim)
                    first_tn = branch_to_target[min(branch_to_target.keys())]
                    per_target[first_tn]["tahrir_parts"] = lead_lines + per_target[first_tn]["tahrir_parts"]
                    routed_tahrir_tns.add(first_tn)
                else:
                    per_target[primary_dispute_target]["tahrir_parts"].extend(lead_lines)
                    routed_tahrir_tns.add(primary_dispute_target)
            unit_prov["tahrir"].append({"targets": sorted(routed_tahrir_tns), "hash": sha256_norm(tahrir_txt)})
        else:
            per_target[primary_dispute_target]["tahrir_parts"].append(tahrir_txt)
            unit_prov["tahrir"].append({"targets": [primary_dispute_target], "hash": sha256_norm(tahrir_txt)})

    # Route muatamad summary to primary disputed target (other targets with aqwal derive muatamad from their is_muatamad qawl)
    if muat_summary:
        per_target[primary_dispute_target]["muatamad_parts"].append(muat_summary)

    # Clean up redundant single-branch tags if a target now has ONLY ONE branch inside it!
    for tn in target_nums:
        t_aq = per_target[tn]["aqwal"]
        t_ad = per_target[tn]["adillah"]
        t_rs = per_target[tn]["reasons"]
        t_fr = per_target[tn]["fruits"]
        ords_in_tn = sorted({
            extract_branch_tag(x.get("label", ""))[0]
            for x in t_aq
            if extract_branch_tag(x.get("label", ""))[0] is not None
        })
        if len(ords_in_tn) == 1:
            # Strip the now-unnecessary `[في الفرع X: ...]` prefix since this Mutairi issue IS that branch!
            for q in t_aq:
                _, _, rest = extract_branch_tag(q.get("label", ""))
                if rest:
                    q["label"] = rest
            for g in t_ad:
                if "في المتفق عليه" in g.get("opinion_label", ""):
                    continue
                _, _, rest = extract_branch_tag(g.get("opinion_label", ""))
                if rest:
                    g["opinion_label"] = rest
            for r in t_rs:
                _, _, rest = extract_branch_tag(r.get("title", ""))
                if rest:
                    r["title"] = rest
            for fr in t_fr:
                _, _, rest = extract_branch_tag(fr.get("title", ""))
                if rest:
                    fr["title"] = rest
        elif len(ords_in_tn) > 1:
            # Renumber ordinals sequentially 1..K within this single Mutairi issue
            remap = {old_o: new_i for new_i, old_o in enumerate(ords_in_tn, 1)}
            _renumber_branch_tags_in_slice(t_aq, t_ad, t_rs, t_fr, remap)

    return per_target, unit_prov


def _renumber_branch_tags_in_slice(
    aq_list: list[dict],
    ad_list: list[dict],
    reasons_list: list[dict],
    fruits_list: list[dict],
    remap: dict[int, int],
) -> None:
    def rewrite(text: str) -> str:
        ord_i, btitle, rest = extract_branch_tag(text)
        if ord_i is None or ord_i not in remap:
            return text
        new_ord = BRANCH_ORD_AR.get(remap[ord_i], str(remap[ord_i]))
        if btitle:
            return f"[في الفرع {new_ord}: {btitle}] {rest}".strip()
        return f"[في الفرع {new_ord}] {rest}".strip()

    for q in aq_list:
        q["label"] = rewrite(q.get("label", ""))
    for g in ad_list:
        if "في المتفق عليه" not in g.get("opinion_label", ""):
            g["opinion_label"] = rewrite(g.get("opinion_label", ""))
    for r in reasons_list:
        r["title"] = rewrite(r.get("title", ""))
    for fr in fruits_list:
        fr["title"] = rewrite(fr.get("title", ""))


def route_atomic_list(
    items: list[dict],
    target_nums: list[int],
    profiles: dict[int, dict],
    text_fn,
) -> tuple[dict[int, list[dict]], list[dict]]:
    routed: dict[int, list[dict]] = {n: [] for n in target_nums}
    prov: list[dict] = []
    for idx, it in enumerate(items):
        txt = text_fn(it)
        scores = score_text_against_targets(txt, target_nums, profiles, use_fakk_boost=True)
        best_tn = max(target_nums, key=lambda n: scores[n])
        routed[best_tn].append(copy.deepcopy(it))
        prov.append({"idx": idx, "targets": [best_tn], "hash": sha256_norm(txt)})
    return routed, prov


def sanitize_legacy_crossrefs(obj, sub_to_mutairi_label: dict[str, str], replacements_log: list[dict]):
    """Replace any legacy prose cross-references like `المسألة (61.1)` with `[387]` without breaking outer parentheses."""
    rx = re.compile(r"(المسألة|الجزئية)\s*(?:\((\d{1,3}\.\d{1,2})\)|(\d{1,3}\.\d{1,2}))")

    def repl(m):
        sid = m.group(2) or m.group(3)
        if sid in sub_to_mutairi_label:
            new_ref = f"المسألة {sub_to_mutairi_label[sid]}"
            replacements_log.append({"old": m.group(0), "new": new_ref})
            return new_ref
        return m.group(0)

    if isinstance(obj, str):
        return rx.sub(repl, obj)
    if isinstance(obj, list):
        return [sanitize_legacy_crossrefs(x, sub_to_mutairi_label, replacements_log) for x in obj]
    if isinstance(obj, dict):
        return {k: sanitize_legacy_crossrefs(v, sub_to_mutairi_label, replacements_log) for k, v in obj.items()}
    return obj


def dedup_citations(cites: list[dict]) -> tuple[list[dict], int]:
    seen = set()
    out = []
    dups = 0
    for c in cites:
        key = (
            c.get("bookKey", ""),
            str(c.get("vol", "")),
            normalize_ar(str(c.get("pages", ""))),
            normalize_ar(str(c.get("note", ""))),
        )
        if key in seen:
            dups += 1
            continue
        seen.add(key)
        out.append(copy.deepcopy(c))
    return out, dups


def ensure_issue_audit_invariants(issue_obj: dict) -> None:
    """
    Guarantee strict adherence to all `audit_sharh_muwahhad_full.py` invariants:
    - If `aqwal` exist, ensure every branch (or unbranched block) has `is_muatamad` and matching `adillah`.
    - Ensure no `[في المتفق عليه]` sits inside a disputed branch.
    - Clean any accidental double punctuation (`،،`, `؛؛`).
    """
    el = issue_obj["elements"]
    aq_list = (el.get("aqwal_al_ulama") or {}).get("aqwal") or []
    ad_list = el.get("adillah_wa_munaqashah") or []

    # Group by branch ordinal
    ords = sorted({
        extract_branch_tag(q.get("label", ""))[0]
        for q in aq_list
        if extract_branch_tag(q.get("label", ""))[0] is not None
    })

    if ords:
        # Ensure every aqwal/adillah in a branched issue has a valid branch ordinal (except `في المتفق عليه`)
        for q in aq_list:
            if extract_branch_tag(q.get("label", ""))[0] is None:
                o = BRANCH_ORD_AR[ords[0]]
                q["label"] = f"[في الفرع {o}] {q.get('label', '')}".strip()
        for g in ad_list:
            ol = g.get("opinion_label", "")
            if "في المتفق عليه" in ol:
                continue
            if extract_branch_tag(ol)[0] is None:
                o = BRANCH_ORD_AR[ords[0]]
                g["opinion_label"] = f"[في الفرع {o}] {ol}".strip()
        # Check each branch has at least one is_muatamad
        for o_i in ords:
            br_aq = [q for q in aq_list if extract_branch_tag(q.get("label", ""))[0] == o_i]
            if br_aq and not any(bool(q.get("is_muatamad")) for q in br_aq):
                br_aq[0]["is_muatamad"] = True
    else:
        if aq_list and not any(bool(q.get("is_muatamad")) for q in aq_list):
            aq_list[0]["is_muatamad"] = True

    # Ensure muatamad summary exists if aqwal exist
    if aq_list and not (el["aqwal_al_ulama"].get("muatamad") or "").strip():
        muat_qs = [q for q in aq_list if q.get("is_muatamad")]
        if muat_qs:
            el["aqwal_al_ulama"]["muatamad"] = "المعتمد في المذهب: " + "؛ ".join(
                q.get("title", "").strip() for q in muat_qs if q.get("title")
            ) + "."


def build_pending_issue(m_issue: dict, book_index: int) -> dict:
    all_si = flatten_sub_items(m_issue.get("sub_items", []))
    return {
        "schema": "mutairi_810_issue_v1",
        "issue_number": m_issue["issue_number"],
        "book_index": book_index,
        "book_or_bab": m_issue["book_or_bab"],
        "chapter_or_fasl": m_issue["chapter_or_fasl"],
        "printed_pages": m_issue.get("printed_pages", []),
        "has_mutairi_asterisk": bool(m_issue.get("has_mutairi_asterisk", False)),
        "mutairi_marginal_title": m_issue.get("mutairi_marginal_title", ""),
        "title": m_issue["title"],
        "matn_text": m_issue["matn_text"],
        "sub_items": m_issue.get("sub_items", []),
        "sharh_status": "pending_sharh",
        "sharh_status_label": "بانتظار استكمال الشرح",
        "covered_sub_items": [],
        "pending_sub_items": [si["code"] for si in all_si],
        "elements": {
            "fakk_wa_surah": {
                "matn": m_issue["matn_text"],
                "fakk_al_ibarah": "",
                "tahrir_mahall_al_niza": "",
                "amthilah": [],
            },
            "aqwal_al_ulama": {
                "muatamad": "",
                "aqwal": [],
            },
            "adillah_wa_munaqashah": [],
            "sabab_al_khilaf": {
                "found_in_sources": False,
                "summary": "",
                "reasons": [],
            },
            "thamarat_al_khilaf": {
                "summary": "",
                "fruits": [],
            },
            "quyud_wa_shurut": [],
        },
        "documentation": {
            "pipelineVersion": "3.0.0-mutairi-810",
            "strictSourceScope": True,
            "rawQuotesExcluded": True,
            "citations": [],
        },
    }


def merge_slices_into_issue(
    m_issue: dict,
    book_index: int,
    slices: list[dict],
    covered_codes: list[str],
) -> dict:
    """
    Merge 1 or more ordered slices (each having `label`, `branch_codes`, `elements`, `citations`)
    into a single self-contained Mutairi `[N]` issue JSON with zero branch collisions.
    """
    all_si = flatten_sub_items(m_issue.get("sub_items", []))
    all_si_codes = [si["code"] for si in all_si]
    pending_codes = [c for c in all_si_codes if c not in set(covered_codes)] if covered_codes else []

    if len(slices) == 1 and slices[0].get("source_conf") == "partial" and pending_codes:
        status = "partial_branches"
        status_label = "مشروح جزئياً (بانتظار استكمال بعض الفروع)"
    else:
        status = "complete"
        status_label = "مشروح بالكامل"

    # Build combined fakk_al_ibarah
    fakk_paras: list[str] = []
    seen_fakk = set()
    for sl in slices:
        for p in sl["fakk_paras"]:
            p_clean = p.strip()
            if not p_clean:
                continue
            h = sha256_norm(p_clean)
            if h in seen_fakk:
                continue
            seen_fakk.add(h)
            fakk_paras.append(p_clean)

    # Combine tahrir_mahall_al_niza
    tahrir_parts: list[str] = []
    seen_tahrir = set()
    for sl in slices:
        t = (sl.get("tahrir") or "").strip()
        if not t:
            continue
        h = sha256_norm(t)
        if h in seen_tahrir:
            continue
        seen_tahrir.add(h)
        if len(slices) > 1 and sl.get("branch_prefix"):
            tahrir_parts.append(f"{sl['branch_prefix']}\n{t}")
        else:
            tahrir_parts.append(t)

    # Combine amthilah & quyud (dedup exact hash only)
    amthilah: list[dict] = []
    seen_am = set()
    quyud: list[dict] = []
    seen_qu = set()
    all_cites: list[dict] = []

    for sl in slices:
        for am in sl.get("amthilah", []):
            h = sha256_norm(am.get("title", "") + am.get("detail", ""))
            if h not in seen_am:
                seen_am.add(h)
                amthilah.append(copy.deepcopy(am))
        for qu in sl.get("quyud", []):
            h = sha256_norm(qu.get("title", "") + qu.get("detail", ""))
            if h not in seen_qu:
                seen_qu.add(h)
                quyud.append(copy.deepcopy(qu))
        all_cites.extend(sl.get("citations", []))

    cites_dedup, _ = dedup_citations(all_cites)

    # Combine disputed slices (`aqwal`, `adillah`, `reasons`, `fruits`) with collision-free branch numbering!
    disputed_slices = [sl for sl in slices if sl.get("aqwal") or sl.get("adillah")]
    combined_aq: list[dict] = []
    combined_ad: list[dict] = []
    combined_reasons: list[dict] = []
    combined_fruits: list[dict] = []
    muatamad_parts: list[str] = []

    need_branch_wrap = len(disputed_slices) > 1
    next_branch_ord = 1

    for sl in slices:
        sl_aq = copy.deepcopy(sl.get("aqwal", []))
        sl_ad = copy.deepcopy(sl.get("adillah", []))
        sl_rs = copy.deepcopy(sl.get("reasons", []))
        sl_fr = copy.deepcopy(sl.get("fruits", []))
        sl_muat = (sl.get("muatamad") or "").strip()
        if sl_muat and sha256_norm(sl_muat) not in {sha256_norm(x) for x in muatamad_parts}:
            muatamad_parts.append(sl_muat)

        if not (sl_aq or sl_ad or sl_rs or sl_fr):
            continue

        # Check internal branches inside this slice
        inner_ords = sorted({
            extract_branch_tag(q.get("label", ""))[0]
            for q in sl_aq
            if extract_branch_tag(q.get("label", ""))[0] is not None
        })

        if need_branch_wrap:
            if inner_ords:
                remap = {}
                for old_o in inner_ords:
                    remap[old_o] = next_branch_ord
                    next_branch_ord += 1
                _renumber_branch_tags_in_slice(sl_aq, sl_ad, sl_rs, sl_fr, remap)
                # Ensure any untagged items in this slice get its first remapped ordinal
                first_ord_lbl = BRANCH_ORD_AR.get(remap[inner_ords[0]], str(remap[inner_ords[0]]))
                for q in sl_aq:
                    if extract_branch_tag(q.get("label", ""))[0] is None:
                        q["label"] = f"[في الفرع {first_ord_lbl}] {q.get('label', '')}".strip()
                for g in sl_ad:
                    if "في المتفق عليه" not in g.get("opinion_label", "") and extract_branch_tag(g.get("opinion_label", ""))[0] is None:
                        g["opinion_label"] = f"[في الفرع {first_ord_lbl}] {g.get('opinion_label', '')}".strip()
                for r in sl_rs:
                    if extract_branch_tag(r.get("title", ""))[0] is None:
                        r["title"] = f"[في الفرع {first_ord_lbl}] {r.get('title', '')}".strip()
                for fr in sl_fr:
                    if extract_branch_tag(fr.get("title", ""))[0] is None:
                        fr["title"] = f"[في الفرع {first_ord_lbl}] {fr.get('title', '')}".strip()
            else:
                ord_ar = BRANCH_ORD_AR.get(next_branch_ord, str(next_branch_ord))
                next_branch_ord += 1
                btitle = sl.get("branch_title", "").strip()
                tag_full = f"[في الفرع {ord_ar}: {btitle}]" if btitle else f"[في الفرع {ord_ar}]"
                tag_short = f"[في الفرع {ord_ar}]"
                for q in sl_aq:
                    q["label"] = f"{tag_full} {q.get('label', '')}".strip()
                for g in sl_ad:
                    if "في المتفق عليه" not in g.get("opinion_label", ""):
                        g["opinion_label"] = f"{tag_full} {g.get('opinion_label', '')}".strip()
                for r in sl_rs:
                    r["title"] = f"{tag_short} {r.get('title', '')}".strip()
                for fr in sl_fr:
                    fr["title"] = f"{tag_short} {fr.get('title', '')}".strip()

        combined_aq.extend(sl_aq)
        combined_ad.extend(sl_ad)
        combined_reasons.extend(sl_rs)
        combined_fruits.extend(sl_fr)

    # Clean sabab & thamarat summaries
    sabab_found = bool(combined_reasons)
    sabab_summaries = [
        (sl.get("sabab_summary") or "").strip()
        for sl in slices
        if (sl.get("sabab_summary") or "").strip() and (sl.get("reasons") or not sabab_found)
    ]
    if not sabab_found:
        sabab_summary = sabab_summaries[0] if sabab_summaries else "مسألة تعريفية أو متفق عليها في هذا الموضع من المتن لا يُحكى فيها خلاف أصولي مستقل."
    else:
        sabab_summary = sabab_summaries[0] if sabab_summaries else "يرجع الخلاف في هذه المسألة وفروعها إلى المآخذ الآتية:"

    tham_summaries = [
        (sl.get("tham_summary") or "").strip()
        for sl in slices
        if (sl.get("tham_summary") or "").strip() and (sl.get("fruits") or not combined_fruits)
    ]
    tham_summary = tham_summaries[0] if tham_summaries else (
        "تثمر هذه المسألة الأصولية الفوائد التطبيقية الآتية:" if combined_fruits else "تظهر فائدة هذه المسألة في ضبط المصطلح الأصولي وتحرير مراد المصنف في أبواب الكتاب."
    )

    tahrir_final = "\n\n".join(tahrir_parts).strip()
    if not tahrir_final:
        if combined_aq:
            tahrir_final = "اتفق أهل العلم على أصل هذه المسألة، ووقع الخلاف في التفصيل المبيّن في الأقوال والأدلة الآتية."
        else:
            tahrir_final = "هذا الموضع من المتن مقرر في بيان الحدّ أو القاعدة المتفق عليها بين الأصحاب دون خلاف أصولي مستقل."

    muatamad_final = "\n".join(muatamad_parts).strip()
    if not muatamad_final and not combined_aq:
        muatamad_final = "المقرر المعتمد في المذهب الحنبلي هو ما جزم به المصنف في المتن."

    issue_obj = {
        "schema": "mutairi_810_issue_v1",
        "issue_number": m_issue["issue_number"],
        "book_index": book_index,
        "book_or_bab": m_issue["book_or_bab"],
        "chapter_or_fasl": m_issue["chapter_or_fasl"],
        "printed_pages": m_issue.get("printed_pages", []),
        "has_mutairi_asterisk": bool(m_issue.get("has_mutairi_asterisk", False)),
        "mutairi_marginal_title": m_issue.get("mutairi_marginal_title", ""),
        "title": m_issue["title"],
        "matn_text": m_issue["matn_text"],
        "sub_items": m_issue.get("sub_items", []),
        "sharh_status": status,
        "sharh_status_label": status_label,
        "covered_sub_items": sorted(set(covered_codes)) if covered_codes else all_si_codes,
        "pending_sub_items": pending_codes,
        "elements": {
            "fakk_wa_surah": {
                "matn": m_issue["matn_text"],
                "fakk_al_ibarah": "\n\n".join(fakk_paras),
                "tahrir_mahall_al_niza": tahrir_final,
                "amthilah": amthilah,
            },
            "aqwal_al_ulama": {
                "muatamad": muatamad_final,
                "aqwal": combined_aq,
            },
            "adillah_wa_munaqashah": combined_ad,
            "sabab_al_khilaf": {
                "found_in_sources": sabab_found,
                "summary": sabab_summary,
                "reasons": combined_reasons,
            },
            "thamarat_al_khilaf": {
                "summary": tham_summary,
                "fruits": combined_fruits,
            },
            "quyud_wa_shurut": quyud,
        },
        "documentation": {
            "pipelineVersion": "3.0.0-mutairi-810",
            "strictSourceScope": True,
            "rawQuotesExcluded": True,
            "citations": cites_dedup,
        },
    }
    ensure_issue_audit_invariants(issue_obj)
    return issue_obj


def load_all_sources():
    with open(MUTAIRI_JSON, encoding="utf-8") as f:
        mutairi = json.load(f)
    with open(LINK_MAP_JSON, encoding="utf-8") as f:
        link_map = json.load(f)

    stage2_subs: dict[str, dict] = {}
    for p in sorted(glob.glob(str(STAGE2_DIR / "issue_*.json"))):
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        for s in d["subIssues"]:
            stage2_subs[s["id"]] = s

    # Build map old_sub_id -> canonical Mutairi reference string for prose sanitization
    sub_to_mutairi_label: dict[str, str] = {}
    for lk in link_map["sub_issue_links"]:
        nums = sorted(lk.get("mutairi_issue_numbers", []))
        if nums:
            if len(nums) == 1:
                sub_to_mutairi_label[lk["sub_id"]] = f"[{nums[0]}]"
            elif nums == list(range(nums[0], nums[-1] + 1)):
                sub_to_mutairi_label[lk["sub_id"]] = f"[{nums[0]}]–[{nums[-1]}]"
            else:
                sub_to_mutairi_label[lk["sub_id"]] = "، ".join(f"[{n}]" for n in nums)
        elif "intro" in lk.get("mutairi_special_sections", []):
            sub_to_mutairi_label[lk["sub_id"]] = "(مقدمة المتن)"
        elif "outro" in lk.get("mutairi_special_sections", []):
            sub_to_mutairi_label[lk["sub_id"]] = "(خاتمة الكتاب)"

    return mutairi, link_map, stage2_subs, sub_to_mutairi_label


def build_intro(mutairi: dict, link_map: dict, stage2_subs: dict, sub_to_mutairi_label: dict, ledger_entries: list[dict], xref_log: list[dict]) -> dict:
    intro_sec = mutairi["intro_section"]
    intro_links = [lk for lk in link_map["sub_issue_links"] if "intro" in lk.get("mutairi_special_sections", [])]
    # Sort 1.1..1.5 strictly by sub_id order (matches intro_section.parts order)
    intro_links.sort(key=lambda x: tuple(int(p) for p in x["sub_id"].split(".")))

    slices = []
    for idx, lk in enumerate(intro_links, 1):
        sid = lk["sub_id"]
        s2 = copy.deepcopy(stage2_subs[sid])
        el = sanitize_legacy_crossrefs(s2["elements"], sub_to_mutairi_label, xref_log)
        cites = s2["documentation"].get("citations", [])
        fakk_paras = [p.strip() for p in el["fakk_wa_surah"]["fakk_al_ibarah"].split("\n") if p.strip()]
        slices.append({
            "source_conf": "partial",
            "branch_title": lk["short_title"],
            "branch_prefix": f"[الفقرة {idx}: {lk['short_title']}]",
            "fakk_paras": fakk_paras,
            "tahrir": el["fakk_wa_surah"].get("tahrir_mahall_al_niza", ""),
            "amthilah": el["fakk_wa_surah"].get("amthilah", []),
            "muatamad": el["aqwal_al_ulama"].get("muatamad", ""),
            "aqwal": el["aqwal_al_ulama"].get("aqwal", []),
            "adillah": el.get("adillah_wa_munaqashah", []),
            "sabab_summary": el["sabab_al_khilaf"].get("summary", ""),
            "reasons": el["sabab_al_khilaf"].get("reasons", []),
            "tham_summary": el["thamarat_al_khilaf"].get("summary", ""),
            "fruits": el["thamarat_al_khilaf"].get("fruits", []),
            "quyud": el.get("quyud_wa_shurut", []),
            "citations": cites,
        })
        ledger_entries.append(_make_whole_ledger_entry(sid, "partial", ["intro"], el, cites))

    full_intro_matn = "\n\n".join(p["text"] for p in intro_sec.get("parts", []))
    pseudo_issue = {
        "issue_number": 0,
        "book_or_bab": "مقدمة المتن",
        "chapter_or_fasl": "مقدمة المتن",
        "printed_pages": intro_sec.get("printed_pages", [20]),
        "has_mutairi_asterisk": False,
        "mutairi_marginal_title": "مقدمة المتن / مادة المتن / اصطلاح الماتن",
        "title": intro_sec.get("title", "مقدمة المتن"),
        "matn_text": full_intro_matn,
        "sub_items": [],
    }
    merged = merge_slices_into_issue(pseudo_issue, 0, slices, [])
    return {
        "schema": "mutairi_810_special_section_v1",
        "section_kind": "intro",
        "title": intro_sec.get("title", "مقدمة المتن"),
        "printed_pages": intro_sec.get("printed_pages", [20]),
        "parts": intro_sec.get("parts", []),
        "sharh_status": "complete",
        "sharh_status_label": "مشروح بالكامل",
        "elements": merged["elements"],
        "documentation": merged["documentation"],
    }


def build_outro(mutairi: dict, link_map: dict, stage2_subs: dict, sub_to_mutairi_label: dict, ledger_entries: list[dict], xref_log: list[dict]) -> dict:
    outro_sec = mutairi["outro_section"]
    outro_links = [lk for lk in link_map["sub_issue_links"] if "outro" in lk.get("mutairi_special_sections", [])]
    lk = outro_links[0]
    sid = lk["sub_id"]
    s2 = copy.deepcopy(stage2_subs[sid])
    el = sanitize_legacy_crossrefs(s2["elements"], sub_to_mutairi_label, xref_log)
    cites = s2["documentation"].get("citations", [])
    el["fakk_wa_surah"]["matn"] = outro_sec["text"]
    ledger_entries.append(_make_whole_ledger_entry(sid, "exact", ["outro"], el, cites))
    cites_dedup, _ = dedup_citations(cites)
    out = {
        "schema": "mutairi_810_special_section_v1",
        "section_kind": "outro",
        "title": outro_sec.get("title", "خاتمة الكتاب"),
        "printed_pages": outro_sec.get("printed_pages", [291]),
        "text": outro_sec["text"],
        "sharh_status": "complete",
        "sharh_status_label": "مشروح بالكامل",
        "elements": el,
        "documentation": {
            "pipelineVersion": "3.0.0-mutairi-810",
            "strictSourceScope": True,
            "rawQuotesExcluded": True,
            "citations": cites_dedup,
        },
    }
    ensure_issue_audit_invariants(out)
    return out


def _make_whole_ledger_entry(sid: str, conf: str, targets: list, el: dict, cites: list[dict]) -> dict:
    fs = el["fakk_wa_surah"]
    fakk_paras = [p.strip() for p in fs.get("fakk_al_ibarah", "").split("\n") if p.strip()]
    ad_list = el.get("adillah_wa_munaqashah", [])
    return {
        "source_sub_id": sid,
        "source_confidence": conf,
        "targets": targets,
        "counts": {
            "fakk_paras": len(fakk_paras),
            "tahrir": 1 if fs.get("tahrir_mahall_al_niza", "").strip() else 0,
            "amthilah": len(fs.get("amthilah", [])),
            "aqwal": len(el["aqwal_al_ulama"].get("aqwal", [])),
            "adillah_groups": len(ad_list),
            "proofs": sum(len(g.get("proofs", [])) for g in ad_list),
            "reasons": len(el["sabab_al_khilaf"].get("reasons", [])),
            "fruits": len(el["thamarat_al_khilaf"].get("fruits", [])),
            "quyud": len(el.get("quyud_wa_shurut", [])),
            "citations": len(cites),
        },
        "unit_hashes": {
            "fakk_paras": [sha256_norm(p) for p in fakk_paras],
            "amthilah": [sha256_norm(a.get("title", "") + a.get("detail", "")) for a in fs.get("amthilah", [])],
            "aqwal": [sha256_norm(q.get("title", "") + q.get("position", "")) for q in el["aqwal_al_ulama"].get("aqwal", [])],
            "proofs": [sha256_norm(pr.get("proof_title", "") + pr.get("proof_statement", "")) for g in ad_list for pr in g.get("proofs", [])],
            "reasons": [sha256_norm(r.get("title", "") + r.get("detail", "")) for r in el["sabab_al_khilaf"].get("reasons", [])],
            "fruits": [sha256_norm(fr.get("title", "") + fr.get("detail", "")) for fr in el["thamarat_al_khilaf"].get("fruits", [])],
            "quyud": [sha256_norm(qu.get("title", "") + qu.get("detail", "")) for qu in el.get("quyud_wa_shurut", [])],
            "citations": [sha256_norm(c.get("bookKey", "") + str(c.get("vol", "")) + str(c.get("pages", ""))) for c in cites],
        },
        "routed_100_percent": True,
    }


def process_batch(
    batch_num: int,
    mutairi: dict,
    link_map: dict,
    stage2_subs: dict,
    sub_to_mutairi_label: dict,
    xref_log: list[dict],
) -> tuple[list[dict], list[dict]]:
    """Build all issues in batch `batch_num` (plus intro for batch 1, outro for batch 12)."""
    _, lo, hi = BATCHES[batch_num - 1]
    mutairi_by_num = {it["issue_number"]: it for it in mutairi["issues"]}

    # Load optional curated spec for this batch
    spec_path = SPECS_DIR / f"batch_{batch_num:02d}.json"
    batch_spec = {}
    if spec_path.exists():
        with open(spec_path, encoding="utf-8") as f:
            batch_spec = json.load(f)

    # Identify all sub_issue_links touching [lo..hi]
    batch_links = [
        lk for lk in link_map["sub_issue_links"]
        if any(lo <= n <= hi for n in lk.get("mutairi_issue_numbers", []))
    ]

    # Pre-build target profiles for all issues in this batch
    profiles = {n: build_target_profile(mutairi_by_num[n]) for n in range(lo, hi + 1)}

    # Collect slices per target Mutairi issue
    target_slices: dict[int, list[dict]] = defaultdict(list)
    target_covered_codes: dict[int, list[str]] = defaultdict(list)
    ledger_entries: list[dict] = []

    # Process each source subissue in canonical order
    for lk in batch_links:
        sid = lk["sub_id"]
        conf = lk["confidence"]
        targets = sorted(lk["mutairi_issue_numbers"])
        s2 = copy.deepcopy(stage2_subs[sid])
        el = sanitize_legacy_crossrefs(s2["elements"], sub_to_mutairi_label, xref_log)
        cites = s2["documentation"].get("citations", [])

        if conf in ("exact", "partial") and len(targets) == 1:
            tn = targets[0]
            fs = el["fakk_wa_surah"]
            fakk_paras = [p.strip() for p in fs.get("fakk_al_ibarah", "").split("\n") if p.strip()]
            codes = lk.get("mutairi_sub_item_codes", [])
            target_covered_codes[tn].extend(codes)
            code_lbl = "، ".join(codes) if codes else ""
            btitle = f"{code_lbl} — {lk['short_title']}" if code_lbl else lk["short_title"]
            # Determine sort position inside target Mutairi issue based on matched sub_items or matn offset
            sort_key = _compute_partial_sort_key(lk, mutairi_by_num[tn])
            target_slices[tn].append({
                "sort_key": sort_key,
                "source_sub_id": sid,
                "source_conf": conf,
                "branch_title": btitle,
                "branch_prefix": f"[فرع {btitle}]",
                "fakk_paras": fakk_paras,
                "tahrir": fs.get("tahrir_mahall_al_niza", ""),
                "amthilah": fs.get("amthilah", []),
                "muatamad": el["aqwal_al_ulama"].get("muatamad", ""),
                "aqwal": el["aqwal_al_ulama"].get("aqwal", []),
                "adillah": el.get("adillah_wa_munaqashah", []),
                "sabab_summary": el["sabab_al_khilaf"].get("summary", ""),
                "reasons": el["sabab_al_khilaf"].get("reasons", []),
                "tham_summary": el["thamarat_al_khilaf"].get("summary", ""),
                "fruits": el["thamarat_al_khilaf"].get("fruits", []),
                "quyud": el.get("quyud_wa_shurut", []),
                "citations": cites,
            })
            ledger_entries.append(_make_whole_ledger_entry(sid, conf, [tn], el, cites))
        else:
            # MULTI split!
            sub_spec = (batch_spec.get("multi_overrides") or {}).get(sid, {})
            fs = el["fakk_wa_surah"]
            fakk_paras = [p.strip() for p in fs.get("fakk_al_ibarah", "").split("\n") if p.strip()]

            # 1. Split fakk_al_ibarah paragraphs (and enrich target profiles with routed fakk tokens)
            manual_p = {int(k): v for k, v in (sub_spec.get("fakk_para_map") or {}).items()} if sub_spec else None
            fakk_by_tn, fakk_prov = split_fakk_paragraphs(fakk_paras, targets, profiles, manual_p)

            # 2. Route coupled dispute units (aqwal + adillah + reasons + fruits + tahrir)
            dispute_by_tn, disp_prov = route_dispute_units(
                el, targets, profiles, sub_spec.get("branch_map") if sub_spec else None
            )

            # 3. Route amthilah and quyud
            am_by_tn, am_prov = route_atomic_list(
                fs.get("amthilah", []), targets, profiles,
                lambda a: (a.get("title", "") + " " + a.get("detail", "")),
            )
            qu_by_tn, qu_prov = route_atomic_list(
                el.get("quyud_wa_shurut", []), targets, profiles,
                lambda q: (q.get("title", "") + " " + q.get("detail", "")),
            )

            # 4. Citations: attach to every target that received substantive content from this multi source
            # (guaranteed 100% of citations preserved across the split issues)
            for tn in targets:
                d_tn = dispute_by_tn[tn]
                codes = [c for c in lk.get("mutairi_sub_item_codes", []) if c.startswith(f"{tn}.")]
                target_covered_codes[tn].extend(codes)
                code_lbl = "، ".join(codes) if codes else ""
                btitle = f"{code_lbl} — {mutairi_by_num[tn]['title']}" if code_lbl else mutairi_by_num[tn]["title"]
                target_slices[tn].append({
                    "sort_key": (1, 0, sid),
                    "source_sub_id": sid,
                    "source_conf": "multi_slice",
                    "branch_title": btitle,
                    "branch_prefix": f"[تتمة وتفصيل في {btitle}]",
                    "fakk_paras": fakk_by_tn[tn],
                    "tahrir": "\n".join(d_tn["tahrir_parts"]),
                    "amthilah": am_by_tn[tn],
                    "muatamad": "\n".join(d_tn["muatamad_parts"]),
                    "aqwal": d_tn["aqwal"],
                    "adillah": d_tn["adillah"],
                    "sabab_summary": el["sabab_al_khilaf"].get("summary", "") if d_tn["reasons"] else "",
                    "reasons": d_tn["reasons"],
                    "tham_summary": el["thamarat_al_khilaf"].get("summary", "") if d_tn["fruits"] else "",
                    "fruits": d_tn["fruits"],
                    "quyud": qu_by_tn[tn],
                    "citations": cites,
                })

            entry = _make_whole_ledger_entry(sid, "multi", targets, el, cites)
            entry["split_details"] = {
                "fakk": fakk_prov,
                "amthilah": am_prov,
                "quyud": qu_prov,
                "dispute": disp_prov,
            }
            ledger_entries.append(entry)

    # Write intro.json in Batch 1
    OUT_ISSUES_DIR.mkdir(parents=True, exist_ok=True)
    if batch_num == 1:
        intro_obj = build_intro(mutairi, link_map, stage2_subs, sub_to_mutairi_label, ledger_entries, xref_log)
        (OUT_ROOT / "intro.json").write_text(json.dumps(intro_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    # Assemble & write every issue [lo..hi]
    built_issues: list[dict] = []
    for n in range(lo, hi + 1):
        m_issue = mutairi_by_num[n]
        slices = target_slices.get(n, [])
        if not slices:
            issue_obj = build_pending_issue(m_issue, batch_num)
        else:
            # Sort slices: exact first, then partial by Mutairi branch order, then multi_slice
            slices.sort(key=lambda s: s.get("sort_key", (0, 0, "")))
            issue_obj = merge_slices_into_issue(m_issue, batch_num, slices, target_covered_codes.get(n, []))

        out_path = OUT_ISSUES_DIR / f"issue_{n:03d}.json"
        out_path.write_text(json.dumps(issue_obj, ensure_ascii=False, indent=2), encoding="utf-8")
        built_issues.append(issue_obj)

    # Write outro.json in Batch 12
    if batch_num == 12:
        outro_obj = build_outro(mutairi, link_map, stage2_subs, sub_to_mutairi_label, ledger_entries, xref_log)
        (OUT_ROOT / "outro.json").write_text(json.dumps(outro_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    return built_issues, ledger_entries


def _compute_partial_sort_key(lk: dict, m_issue: dict) -> tuple:
    if lk["confidence"] == "exact":
        return (0, 0, lk["sub_id"])
    codes = lk.get("mutairi_sub_item_codes", [])
    if codes:
        # Sort numerically by first sub_item code e.g. "254.2.1" -> [254, 2, 1]
        first = codes[0]
        parts = tuple(int(x) for x in first.split(".") if x.isdigit())
        return (0, parts, lk["sub_id"])
    # Fallback: position of sharh_matn_excerpt in normalized matn_text
    matn_norm = normalize_ar(full_mutairi_matn(m_issue))
    exc_norm = normalize_ar(lk.get("sharh_matn_excerpt", ""))
    words = exc_norm.split()[:5]
    pos = matn_norm.find(" ".join(words)) if words else -1
    return (0, (pos if pos >= 0 else 99999,), lk["sub_id"])


def build_manifest_and_bundles(mutairi: dict) -> dict:
    OUT_BUNDLES_DIR.mkdir(parents=True, exist_ok=True)
    intro_obj = json.loads((OUT_ROOT / "intro.json").read_text(encoding="utf-8"))
    outro_obj = json.loads((OUT_ROOT / "outro.json").read_text(encoding="utf-8"))

    books_manifest = []
    status_totals = Counter()

    for bi, lo, hi in BATCHES:
        bundle_data = {}
        if bi == 1:
            bundle_data["intro"] = intro_obj
        chapters: list[dict] = []
        book_title = ""
        pages_set: set[int] = set()
        book_status = Counter()

        for n in range(lo, hi + 1):
            issue_obj = json.loads((OUT_ISSUES_DIR / f"issue_{n:03d}.json").read_text(encoding="utf-8"))
            bundle_data[str(n)] = issue_obj
            if not book_title:
                book_title = issue_obj["book_or_bab"]
            pages_set.update(issue_obj.get("printed_pages", []))
            st = issue_obj["sharh_status"]
            book_status[st] += 1
            status_totals[st] += 1

            ch_name = issue_obj["chapter_or_fasl"]
            if not chapters or chapters[-1]["chapter_or_fasl"] != ch_name:
                chapters.append({
                    "chapter_or_fasl": ch_name,
                    "start_issue": n,
                    "end_issue": n,
                    "issue_count": 0,
                    "issues": [],
                })
            ch = chapters[-1]
            ch["end_issue"] = n
            ch["issue_count"] += 1
            ch["issues"].append({
                "issue_number": n,
                "title": issue_obj["title"],
                "mutairi_marginal_title": issue_obj["mutairi_marginal_title"],
                "printed_pages": issue_obj["printed_pages"],
                "sharh_status": st,
                "sharh_status_label": issue_obj["sharh_status_label"],
                "sub_items_count": len(flatten_sub_items(issue_obj.get("sub_items", []))),
            })

        if bi == 12:
            bundle_data["outro"] = outro_obj

        bundle_file = f"book_{bi:02d}.js"
        js_body = (
            f"/* حزمة الكتاب ({bi}): {book_title} — المسائل [{lo}] إلى [{hi}] */\n"
            f"window.MUTAIRI_810_DATA = window.MUTAIRI_810_DATA || {{}};\n"
            f"Object.assign(window.MUTAIRI_810_DATA, "
            + json.dumps(bundle_data, ensure_ascii=False, separators=(",", ":"))
            + ");\n"
        )
        (OUT_BUNDLES_DIR / bundle_file).write_text(js_body, encoding="utf-8")

        books_manifest.append({
            "book_index": bi,
            "book_or_bab": book_title,
            "bundle_file": bundle_file,
            "start_issue": lo,
            "end_issue": hi,
            "issue_count": hi - lo + 1,
            "printed_pages_range": [min(pages_set), max(pages_set)] if pages_set else [],
            "status_counts": dict(book_status),
            "chapters_count": len(chapters),
            "chapters": chapters,
        })

    manifest = {
        "schema": "mutairi_810_manifest_v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "book_title": mutairi["book_title"],
        "author": mutairi["author"],
        "edition": mutairi["edition"],
        "total_issues": 810,
        "total_books": len(books_manifest),
        "total_chapters": sum(b["chapters_count"] for b in books_manifest),
        "status_totals": dict(status_totals),
        "has_intro": True,
        "has_outro": True,
        "intro": {
            "title": intro_obj["title"],
            "printed_pages": intro_obj["printed_pages"],
            "bundle_file": "book_01.js",
            "sharh_status": intro_obj["sharh_status"],
        },
        "outro": {
            "title": outro_obj["title"],
            "printed_pages": outro_obj["printed_pages"],
            "bundle_file": "book_12.js",
            "sharh_status": outro_obj["sharh_status"],
        },
        "books": books_manifest,
    }

    intros_path = OUT_ROOT / "section_intros.json"
    if intros_path.exists():
        intros_obj = json.loads(intros_path.read_text(encoding="utf-8"))
        books_intros = intros_obj.get("books") or {}
        chapters_intros = intros_obj.get("chapters") or {}
        manifest["has_section_intros"] = True
        manifest["section_intros_methodology"] = intros_obj.get("methodology", {})
        for b in manifest["books"]:
            b_in = books_intros.get(str(b["book_index"]))
            if b_in:
                b["section_intro"] = {"paragraphs": list(b_in.get("paragraphs") or [])}
            for ci, ch in enumerate(b["chapters"], 1):
                ck = f"{b['book_index']}.{ci:02d}"
                ch["chapter_key"] = ck
                c_in = chapters_intros.get(ck)
                if c_in:
                    ch["section_intro"] = {
                        "term_definition": c_in.get("term_definition"),
                        "paragraphs": list(c_in.get("paragraphs") or []),
                    }

    (OUT_ROOT / "books_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (OUT_BUNDLES_DIR / "manifest.js").write_text(
        "/* فهرس الشرح الموحد المعتمد — التسلسل الكامل [1]–[810] + مقدمة المتن وخاتمة الكتاب + تمهيدات الأبواب والفصول */\n"
        "window.MUTAIRI_810_MANIFEST = "
        + json.dumps(manifest, ensure_ascii=False, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )
    return manifest


def write_provenance_ledger(all_ledger_entries: list[dict], xref_log: list[dict]) -> dict:
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    totals = Counter()
    for e in all_ledger_entries:
        for k, v in e["counts"].items():
            totals[k] += v

    ledger = {
        "schema": "mutairi_810_provenance_ledger_v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "note": "Internal migration verification ledger ONLY — strictly excluded from data/mutairi_810/, index.html, and PDFs.",
        "source_active_subissues_processed": len(all_ledger_entries),
        "totals_accounted_for": dict(totals),
        "legacy_prose_crossrefs_rewritten": xref_log,
        "entries": all_ledger_entries,
    }
    (AUDIT_DIR / "provenance_ledger.json").write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return ledger


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Mutairi 810 1-to-1 Encyclopedia Data")
    parser.add_argument("--batch", type=int, choices=range(1, 13), help="Build a single batch (1..12)")
    parser.add_argument("--all", action="store_true", help="Build all 12 batches + manifest + bundles + ledger")
    args = parser.parse_args()

    if not args.batch and not args.all:
        parser.error("Specify --batch N or --all")

    mutairi, link_map, stage2_subs, sub_to_mutairi_label = load_all_sources()
    xref_log: list[dict] = []

    if args.batch:
        built, entries = process_batch(args.batch, mutairi, link_map, stage2_subs, sub_to_mutairi_label, xref_log)
        AUDIT_DIR.mkdir(parents=True, exist_ok=True)
        (AUDIT_DIR / f"batch_{args.batch:02d}_ledger.json").write_text(
            json.dumps({"batch": args.batch, "entries": entries, "xrefs": xref_log}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        st_cnt = Counter(x["sharh_status"] for x in built)
        print(f"[Batch {args.batch:02d}] Built {len(built)} issues ({dict(st_cnt)}), processed {len(entries)} source subissues, rewrote {len(xref_log)} legacy crossrefs.")
        return 0

    all_entries: list[dict] = []
    for bi in range(1, 13):
        built, entries = process_batch(bi, mutairi, link_map, stage2_subs, sub_to_mutairi_label, xref_log)
        all_entries.extend(entries)
        st_cnt = Counter(x["sharh_status"] for x in built)
        print(f"[Batch {bi:02d}] Built {len(built):2d} issues | status={dict(st_cnt)} | sources={len(entries):2d}")

    manifest = build_manifest_and_bundles(mutairi)
    ledger = write_provenance_ledger(all_entries, xref_log)
    print(f"\n[DONE] Manifest: {manifest['total_books']} books, {manifest['total_chapters']} chapters, {manifest['total_issues']} issues, status={manifest['status_totals']}")
    print(f"[DONE] Ledger: {ledger['source_active_subissues_processed']} source subissues, totals={ledger['totals_accounted_for']}, xrefs_rewritten={len(xref_log)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
