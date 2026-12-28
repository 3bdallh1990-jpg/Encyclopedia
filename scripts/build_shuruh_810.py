#!/usr/bin/env python3
"""Build data/shuruh_810/ on the pure [1]–[810] + intro + outro Mutairi taxonomy.

Reads:
  - data/shuruh/manifest.js & chunk_01.js..chunk_15.js (576 sub-issues × 9 books, 25,828 {{FN:n}} footnotes)
  - data/unified/bundles/manifest.js (SHARH_ALIAS_MAP resolving all 85 merged sub-issues -> 491)
  - scripts/migration_audit/provenance_ledger.json (491 -> [1]..[810] + intro + outro)
  - data/mutairi_810/books_manifest.json & issues/issue_001.json..issue_810.json

Outputs:
  - data/shuruh_810/manifest.js (window.SHURUH_810_MANIFEST — 12 books, 105 chapters, 810 issues + intro + outro)
  - data/shuruh_810/book_01.js .. book_12.js (window.SHURUH_810_DATA[key][bookKey])
  - scripts/migration_audit/shuruh_810_provenance_ledger.json (100% zero-loss accounting)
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
OUT_DIR = REPO_ROOT / "data" / "shuruh_810"
AUDIT_DIR = REPO_ROOT / "scripts" / "migration_audit"

AR_TO_ASCII = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
DIAC_RX = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640\u200B-\u200F\u202A-\u202E\uFEFF]")
FN_TOKEN_RX = re.compile(r"\{\{FN:([0-9٠-٩]+)\}\}")
PAGE_HDR_RX = re.compile(r"^\s*\[(?:ج\s*[0-9٠-٩]+\s*/\s*)?ص\s*[0-9٠-٩]+[^\]]*\]\s*$")
LEGACY_XREF_RX = re.compile(r"\(?\s*المسألة\s*\(?(\d{1,3}\.\d{1,2})\)?(?:،\s*ص\s*\d+)?\s*\)?")

STOPWORDS = {
    "في", "من", "على", "إلى", "عن", "مع", "أو", "ثم", "بل", "لا", "ما", "إن", "أن",
    "هو", "هي", "هم", "هذا", "هذه", "ذلك", "تلك", "التي", "الذي", "الذين", "كان",
    "يكون", "عند", "بين", "كل", "بعض", "غير", "فإن", "ولم", "وإن", "وأن", "إذا",
    "إذ", "قد", "لقد", "لما", "حتى", "أي", "أنه", "أنها", "بها", "فيها", "منها",
    "عليه", "عليها", "إليه", "له", "لها", "به", "فيه", "منه", "ولو", "فلو", "قال",
    "قوله", "فصل", "باب", "مسألة", "تنبيه", "فائدة",
}


def norm_ar(s: str) -> str:
    t = DIAC_RX.sub("", str(s or ""))
    t = re.sub(r"[أإآٱ]", "ا", t).replace("ة", "ه").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064A0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def sha12(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


def load_legacy_shuruh_and_aliases() -> tuple[dict, dict, dict]:
    """Use Node to evaluate data/shuruh/manifest.js + chunk_01..15.js + SHARH_ALIAS_MAP cleanly."""
    js = r"""
const fs = require('fs');
const vm = require('vm');
const ctx = { window: {} };
ctx.globalThis = ctx;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync('data/unified/bundles/manifest.js', 'utf8'), ctx);
vm.runInContext(fs.readFileSync('data/shuruh/manifest.js', 'utf8'), ctx);
for (let i = 1; i <= 15; i++) {
  vm.runInContext(fs.readFileSync(`data/shuruh/chunk_${String(i).padStart(2, '0')}.js`, 'utf8'), ctx);
}
const out = {
  manifest: ctx.window.SHURUH_MUKHTASAR_MANIFEST,
  data: ctx.window.SHURUH_MUKHTASAR_DATA,
  aliases: ctx.window.SHARH_ALIAS_MAP || {},
};
fs.writeFileSync('/tmp/_shuruh_dump.json', JSON.stringify(out));
"""
    subprocess.run(["node", "-e", js], cwd=str(REPO_ROOT), check=True)
    d = json.loads(Path("/tmp/_shuruh_dump.json").read_text(encoding="utf-8"))
    Path("/tmp/_shuruh_dump.json").unlink(missing_ok=True)
    return d["manifest"], d["data"], d["aliases"]


def parse_cell_into_bound_blocks(cell: dict) -> list[dict]:
    """Split cell.text into paragraph blocks, binding each {{FN:k}} token directly to its footnote object.

    Each block = {"text": str (with {{FN_OBJ:idx}} placeholders), "page_hdr": str|None, "fn_objs": [dict,...]}.
    """
    raw_text = str(cell.get("text") or "")
    fns = cell.get("footnotes") if isinstance(cell.get("footnotes"), list) else []
    fn_by_num: dict[str, dict] = {}
    for f in fns:
        if not isinstance(f, dict):
            continue
        k_raw = str(f.get("num") or "").strip()
        k_asc = k_raw.translate(AR_TO_ASCII)
        if k_raw:
            fn_by_num[k_raw] = f
        if k_asc:
            fn_by_num[k_asc] = f

    lines = raw_text.split("\n")
    blocks: list[dict] = []
    pending_hdr: str | None = None
    active_hdr: str | None = None

    for ln in lines:
        if not ln.strip():
            continue
        if PAGE_HDR_RX.match(ln):
            pending_hdr = ln.strip()
            active_hdr = pending_hdr
            continue

        bound_fns: list[dict] = []

        def _bind(m: re.Match) -> str:
            tok_num = m.group(1)
            tok_asc = tok_num.translate(AR_TO_ASCII)
            fobj = fn_by_num.get(tok_num) or fn_by_num.get(tok_asc)
            if fobj is None:
                # Preserve gracefully if an edge-case orphan token ever existed
                fobj = {"num": tok_asc, "text": "", "page": active_hdr or ""}
            idx = len(bound_fns)
            bound_fns.append({
                "text": str(fobj.get("text") or ""),
                "page": str(fobj.get("page") or ""),
                "orig_num": str(fobj.get("num") or tok_asc),
            })
            return f"{{{{FN_LOCAL:{idx}}}}}"

        bound_text = FN_TOKEN_RX.sub(_bind, ln)
        blocks.append({
            "page_hdr": pending_hdr,
            "active_hdr": active_hdr,
            "text": bound_text,
            "fn_objs": bound_fns,
        })
        pending_hdr = None

    # In case cell had ONLY a page header or trailing header
    if pending_hdr and not blocks:
        blocks.append({"page_hdr": pending_hdr, "active_hdr": pending_hdr, "text": "", "fn_objs": []})

    return blocks


def render_blocks_to_cell(
    blocks: list[dict],
    base_meta: dict,
    *,
    covers_issues: list[int] | None = None,
) -> dict:
    """Reassemble bound blocks into clean text + sequentially numbered {{FN:1}}..{{FN:K}} + footnotes array."""
    out_lines: list[str] = []
    out_fns: list[dict] = []
    last_emitted_hdr: str | None = None

    for b_idx, blk in enumerate(blocks):
        hdr = blk.get("page_hdr")
        if b_idx == 0 and not hdr and blk.get("active_hdr"):
            hdr = blk["active_hdr"]
        if hdr and hdr != last_emitted_hdr:
            if out_lines:
                out_lines.append("")
            out_lines.append(hdr)
            last_emitted_hdr = hdr

        local_fns = blk.get("fn_objs") or []

        def _emit(m: re.Match) -> str:
            li = int(m.group(1))
            fobj = local_fns[li]
            new_num = str(len(out_fns) + 1)
            out_fns.append({
                "num": new_num,
                "text": fobj["text"],
                "page": fobj["page"],
            })
            return f"{{{{FN:{new_num}}}}}"

        txt = re.sub(r"\{\{FN_LOCAL:(\d+)\}\}", _emit, blk.get("text") or "")
        if txt:
            out_lines.append(txt)

    res = {
        "available": True,
        "pageCitation": base_meta.get("pageCitation") or "",
        "pdfPageStart": base_meta.get("pdfPageStart"),
        "pdfPageEnd": base_meta.get("pdfPageEnd"),
        "driveUrl": base_meta.get("driveUrl") or "",
        "text": "\n".join(out_lines).strip(),
        "footnotes": out_fns,
    }
    if covers_issues and len(covers_issues) > 1:
        res["coversIssues"] = covers_issues
    return res


def extract_matn_anchors(matn: str, title: str, marginal: str) -> list[str]:
    """Build ordered anchor phrases (most distinctive first) for matching a Mutairi issue inside a commentary."""
    anchors: list[str] = []
    nm = norm_ar(matn)
    m_words = [w for w in nm.split() if len(w) >= 2]
    # 1) Opening 4, 3, 2 words of matn (commentators literally quote `قوله: <opening>`!)
    for k in (4, 3, 2):
        if len(m_words) >= k:
            anchors.append(" ".join(m_words[:k]))
    # 2) Any distinctive 3-word / 2-word content phrase inside matn
    content_words = [w for w in m_words if len(w) >= 3 and w not in STOPWORDS]
    if len(content_words) >= 2:
        anchors.append(" ".join(content_words[:2]))
    # 3) Marginal title / title content words
    for extra in (marginal, title):
        ew = [w for w in norm_ar(extra).split() if len(w) >= 3 and w not in STOPWORDS]
        if len(ew) >= 2:
            anchors.append(" ".join(ew[:2]))
    # Deduplicate preserving order
    seen = set()
    uniq = []
    for a in anchors:
        if a and a not in seen:
            seen.add(a)
            uniq.append(a)
    return uniq


def slice_multi_blocks(
    blocks: list[dict],
    target_keys: list[str],
    issue_anchors: dict[str, list[str]],
    book_key: str,
) -> tuple[dict[str, list[dict]], dict[str, list[int]], str]:
    """Attempt strictly monotonic paragraph-boundary slicing across ordered target_keys.

    Returns:
      - slices_by_key: {primary_key: [blocks]}
      - covers_by_primary: {primary_key: [int issue numbers covered by this primary slice]}
      - mode: "sliced_full" | "sliced_partial" | "indivisible_primary"
    """
    n_blks = len(blocks)
    num_targets = [int(k) for k in target_keys]
    if n_blks < 2 or len(target_keys) < 2:
        return {target_keys[0]: blocks}, {target_keys[0]: num_targets}, "indivisible_primary"

    norm_blks = [norm_ar(re.sub(r"\{\{FN_LOCAL:\d+\}\}", "", b["text"])) for b in blocks]

    # Locate earliest clean boundary index for each target j >= 1 (target 0 always starts at 0)
    # Prefer paragraphs containing explicit lemma cues (`قوله` or `«`) or strong opening-phrase matches
    matched_starts: dict[int, int] = {0: 0}
    min_pos = 1

    for t_idx in range(1, len(target_keys)):
        tk = target_keys[t_idx]
        anchors = issue_anchors.get(tk, [])
        if not anchors:
            continue

        found_pos = None
        # Pass 1: exact opening phrase (first 3 anchors) with lemma cue OR strong phrase match
        for bi in range(min_pos, n_blks):
            nb = norm_blks[bi]
            raw_b = blocks[bi]["text"]
            has_cue = ("قوله" in nb[:45]) or ("«" in raw_b[:45]) or ("(" in raw_b[:25]) or ("\"" in raw_b[:25])
            # Strongest: 4-word or 3-word opening matn phrase anywhere in paragraph
            if any(len(a.split()) >= 3 and a in nb for a in anchors[:2]):
                found_pos = bi
                break
            # Next: 2-word opening phrase with lemma cue (for direct commentaries especially)
            if has_cue and any(a in nb for a in anchors[:3]):
                found_pos = bi
                break

        # Pass 2 (for direct commentaries on Mukhtasar al-Tahrir): allow 2-word matn opening without `قوله`
        if found_pos is None and book_key in ("kawkab", "dhukhr", "saadi", "uthaymeen", "ruhayli", "hamad", "hazimi"):
            for bi in range(min_pos, n_blks):
                nb = norm_blks[bi]
                if any(a in nb for a in anchors[:3]):
                    found_pos = bi
                    break

        if found_pos is not None and found_pos >= min_pos:
            matched_starts[t_idx] = found_pos
            min_pos = found_pos + 1

    # If only target 0 matched (no split boundary found), treat as indivisible primary passage
    if len(matched_starts) < 2:
        return {target_keys[0]: blocks}, {target_keys[0]: num_targets}, "indivisible_primary"

    sorted_matched = sorted(matched_starts.items())  # [(t_idx, start_blk), ...]
    slices_by_key: dict[str, list[dict]] = {}
    covers_by_primary: dict[str, list[int]] = {}

    for idx_in_m, (t_idx, start_blk) in enumerate(sorted_matched):
        end_blk = sorted_matched[idx_in_m + 1][1] if idx_in_m + 1 < len(sorted_matched) else n_blks
        next_t_idx = sorted_matched[idx_in_m + 1][0] if idx_in_m + 1 < len(sorted_matched) else len(target_keys)
        pk = target_keys[t_idx]
        slices_by_key[pk] = blocks[start_blk:end_blk]
        covers_by_primary[pk] = [int(target_keys[j]) for j in range(t_idx, next_t_idx)]

    mode = "sliced_full" if len(sorted_matched) == len(target_keys) else "sliced_partial"
    return slices_by_key, covers_by_primary, mode


def merge_block_lists(existing: list[dict], incoming: list[dict]) -> tuple[list[dict], int, int]:
    """Append incoming blocks to existing, deduplicating exact normalized paragraph duplicates.

    Returns (merged_blocks, deduped_blocks_count, deduped_fns_count).
    """
    seen_hashes = {
        sha12(norm_ar(re.sub(r"\{\{FN_LOCAL:\d+\}\}", "", b["text"])))
        for b in existing
        if norm_ar(re.sub(r"\{\{FN_LOCAL:\d+\}\}", "", b["text"]))
    }
    merged = list(existing)
    dedup_blks = 0
    dedup_fns = 0
    for b in incoming:
        nt = norm_ar(re.sub(r"\{\{FN_LOCAL:\d+\}\}", "", b["text"]))
        h = sha12(nt) if nt else ""
        if h and h in seen_hashes:
            dedup_blks += 1
            dedup_fns += len(b.get("fn_objs") or [])
            continue
        if h:
            seen_hashes.add(h)
        merged.append(b)
    return merged, dedup_blks, dedup_fns


def clean_unavailable_note(text: str, sid_to_primary_target: dict[str, str]) -> str:
    """Rewrite legacy `(المسألة X.Y، ص Z)` references inside unavailable notes to `[N]`."""
    def _repl(m: re.Match) -> str:
        old_sid = m.group(1)
        tgt = sid_to_primary_target.get(old_sid)
        if tgt and tgt.isdigit():
            return f"المسألة [{tgt}]"
        if tgt == "intro":
            return "مقدمة المتن"
        if tgt == "outro":
            return "خاتمة الكتاب"
        return ""
    out = LEGACY_XREF_RX.sub(_repl, str(text or ""))
    out = re.sub(r"\(\s*\)", "", out)
    out = re.sub(r"\s{2,}", " ", out).strip()
    return out


def clean_book_coverage_note(book: dict, avail_count: int, total_issues: int = 810) -> dict:
    """Return a clean book metadata object without legacy 576 / 150 / 135 / 491 counts."""
    b = dict(book)
    b["availableIssues"] = avail_count
    b["totalIssues"] = total_issues
    b.pop("availableSubIssues", None)
    b.pop("totalSubIssues", None)

    bk = b.get("key")
    if bk == "saadi":
        b["coverageNote"] = (
            "لم يتم الشيخ عبد الرحمن بن ناصر السعدي رحمه الله شرح «مختصر التحرير» كاملاً، "
            "وإنما شرح قطعةً من أوله (في المقدمات الأصولية وبداية المباحث اللغوية)، وقد أُدرجت مواضع شرحه "
            f"على أرقام مسائلها المقابلة ({avail_count} مسألة ضمن التسلسل [1]–[810])."
        )
    elif bk == "uthaymeen":
        b["coverageNote"] = (
            "شرح فضيلة الشيخ محمد بن صالح العثيمين رحمه الله قسماً واسعاً من «مختصر التحرير» "
            f"وقد رُبطت مواضعه المقابلة على التسلسل الصافي [1]–[810] ({avail_count} مسألة متاحة)."
        )
    elif bk == "ithaf":
        b["coverageNote"] = (
            "كتاب «إتحاف ذوي البصائر بشرح روضة الناظر» للدكتور عبد الكريم النملة (8 مجلدات) يشرح متن «روضة الناظر» لابن قدامة؛ "
            f"وقد رُبطت مواضعه المقابلة على التسلسل الصافي [1]–[810] ({avail_count} مسألة متاحة)، "
            "مع إحالة المقاطع التراثية المتصلة إلى مسائلها الرئيسة بلا بتر ولا تكرار."
        )
    else:
        # Remove any legacy 576/150 from coverageNote if present
        note = str(b.get("coverageNote") or "")
        note = re.sub(r"\b(?:576|150|491|135|575)\b", "810", note)
        b["coverageNote"] = note
    return b


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)

    print("1) Loading legacy data/shuruh/ (576 sub-issues × 9 books) & aliases...")
    old_manifest, old_data, alias_map = load_legacy_shuruh_and_aliases()
    book_specs = old_manifest["books"]
    book_keys = [b["key"] for b in book_specs]

    print("2) Loading Phase-1 Mutairi 810 manifest, issue Matn texts, and provenance_ledger...")
    m810_manifest = json.loads((MUTAIRI_ROOT / "books_manifest.json").read_text(encoding="utf-8"))
    ledger = json.loads((AUDIT_DIR / "provenance_ledger.json").read_text(encoding="utf-8"))

    u_targets_by_sid: dict[str, list[str]] = {}
    for e in ledger["entries"]:
        u_targets_by_sid[e["source_sub_id"]] = [str(t) for t in e["targets"]]

    # Resolve ALL 576 sub-issues -> ordered Mutairi target keys
    sid_to_targets: dict[str, list[str]] = {}
    sid_to_primary_target: dict[str, str] = {}
    for sid in old_data.keys():
        cur = sid
        for _ in range(6):
            if cur in u_targets_by_sid:
                break
            if cur in alias_map:
                cur = alias_map[cur]
            else:
                break
        assert cur in u_targets_by_sid, f"Unresolved sub-issue: {sid} -> {cur}"
        tgts = u_targets_by_sid[cur]
        sid_to_targets[sid] = tgts
        sid_to_primary_target[sid] = tgts[0]

    # Build ordered issue anchors for slicing
    issue_anchors: dict[str, list[str]] = {}
    key_to_book_idx: dict[str, int] = {"intro": 1, "outro": 12}
    all_keys = ["intro"] + [str(i) for i in range(1, 811)] + ["outro"]

    for book in m810_manifest["books"]:
        bi = int(book["book_index"])
        for ch in book["chapters"]:
            for it in ch["issues"]:
                key_to_book_idx[str(it["issue_number"])] = bi

    for i in range(1, 811):
        d = json.loads((MUTAIRI_ROOT / "issues" / f"issue_{i:03d}.json").read_text(encoding="utf-8"))
        issue_anchors[str(i)] = extract_matn_anchors(
            d.get("matn_text") or "",
            d.get("title") or "",
            d.get("mutairi_marginal_title") or "",
        )

    # Order the 576 old sub-issues deterministically: 491 canonical first (numeric order), then 85 aliased
    def sid_sort_key(s: str) -> tuple[int, int, int]:
        is_alias = 0 if s in u_targets_by_sid else 1
        a, b = s.split(".")
        return (is_alias, int(a), int(b))

    ordered_576 = sorted(old_data.keys(), key=sid_sort_key)

    # Accumulators per (target_key, book_key)
    # primary_blocks[(tk, bk)] = {"blocks": [...], "meta": {...}, "covers": set(), "sources": [...]}
    primary_store: dict[tuple[str, str], dict] = {}
    # ref_store[(tk, bk)] = {"primaryIssueKey": pk, "coversIssues": [...], "meta": {...}}
    ref_store: dict[tuple[str, str], dict] = {}
    # unavail_notes[(tk, bk)] = str
    unavail_notes: dict[tuple[str, str], str] = {}

    # Ledger stats
    stats = {
        "source_sub_issues": len(ordered_576),
        "source_available_cells": 0,
        "source_total_blocks": 0,
        "source_total_footnotes": 0,
        "multi_cells_sliced_full": 0,
        "multi_cells_sliced_partial": 0,
        "multi_cells_indivisible_primary": 0,
        "merged_dedup_blocks": 0,
        "merged_dedup_footnotes": 0,
        "output_primary_cells": 0,
        "output_reference_cells": 0,
        "output_total_footnotes": 0,
        "output_total_fn_tokens": 0,
    }
    ledger_cells: list[dict] = []

    print("3) Distributing 576 sub-issues × 9 books onto intro + [1]..[810] + outro...")
    for sid in ordered_576:
        tgts = sid_to_targets[sid]
        is_alias = sid not in u_targets_by_sid
        row = old_data[sid]

        for bk in book_keys:
            cell = row.get(bk)
            if not cell:
                continue
            if not cell.get("available"):
                note = clean_unavailable_note(cell.get("text") or "", sid_to_primary_target)
                if note:
                    for tk in tgts:
                        unavail_notes.setdefault((tk, bk), note)
                continue

            stats["source_available_cells"] += 1
            blocks = parse_cell_into_bound_blocks(cell)
            src_fn_cnt = sum(len(b["fn_objs"]) for b in blocks)
            stats["source_total_blocks"] += len(blocks)
            stats["source_total_footnotes"] += src_fn_cnt

            base_meta = {
                "pageCitation": cell.get("pageCitation") or "",
                "pdfPageStart": cell.get("pdfPageStart"),
                "pdfPageEnd": cell.get("pdfPageEnd"),
                "driveUrl": cell.get("driveUrl") or "",
            }

            numeric_tgts = [t for t in tgts if t.isdigit()]
            if len(numeric_tgts) > 1:
                slices_by_key, covers_by_primary, mode = slice_multi_blocks(blocks, numeric_tgts, issue_anchors, bk)
                if mode == "sliced_full":
                    stats["multi_cells_sliced_full"] += 1
                elif mode == "sliced_partial":
                    stats["multi_cells_sliced_partial"] += 1
                else:
                    stats["multi_cells_indivisible_primary"] += 1

                routed_targets = []
                for pk, sl_blocks in slices_by_key.items():
                    cov_nums = covers_by_primary[pk]
                    key_pair = (pk, bk)
                    if key_pair not in primary_store:
                        primary_store[key_pair] = {
                            "blocks": list(sl_blocks),
                            "meta": dict(base_meta),
                            "covers": set(cov_nums),
                            "sources": [sid],
                        }
                    else:
                        merged_b, d_blk, d_fn = merge_block_lists(primary_store[key_pair]["blocks"], sl_blocks)
                        primary_store[key_pair]["blocks"] = merged_b
                        primary_store[key_pair]["covers"].update(cov_nums)
                        primary_store[key_pair]["sources"].append(sid)
                        if base_meta["pageCitation"] and base_meta["pageCitation"] not in primary_store[key_pair]["meta"]["pageCitation"]:
                            primary_store[key_pair]["meta"]["pageCitation"] = (
                                primary_store[key_pair]["meta"]["pageCitation"] + "؛ " + base_meta["pageCitation"]
                            ).strip("؛ ")
                        stats["merged_dedup_blocks"] += d_blk
                        stats["merged_dedup_footnotes"] += d_fn
                    routed_targets.append(pk)

                    # Register reference pointers for accompanying issues in this cluster
                    for cov_num in cov_nums:
                        cov_k = str(cov_num)
                        if cov_k != pk and (cov_k, bk) not in primary_store:
                            ref_store[(cov_k, bk)] = {
                                "primaryIssueKey": pk,
                                "coversIssues": sorted(cov_nums),
                                "meta": dict(base_meta),
                            }

                ledger_cells.append({
                    "source_sub_id": sid,
                    "is_alias": is_alias,
                    "book": bk,
                    "mode": mode,
                    "targets": tgts,
                    "primary_targets": routed_targets,
                    "src_blocks": len(blocks),
                    "src_fns": src_fn_cnt,
                    "text_hash": sha12(norm_ar(FN_TOKEN_RX.sub("", cell.get("text") or ""))),
                })
            else:
                # Single target (exact, partial, intro, or outro)
                tk = tgts[0]
                key_pair = (tk, bk)
                if key_pair not in primary_store:
                    primary_store[key_pair] = {
                        "blocks": list(blocks),
                        "meta": dict(base_meta),
                        "covers": {int(tk)} if tk.isdigit() else set(),
                        "sources": [sid],
                    }
                else:
                    merged_b, d_blk, d_fn = merge_block_lists(primary_store[key_pair]["blocks"], blocks)
                    primary_store[key_pair]["blocks"] = merged_b
                    primary_store[key_pair]["sources"].append(sid)
                    if base_meta["pageCitation"] and base_meta["pageCitation"] not in primary_store[key_pair]["meta"]["pageCitation"]:
                        primary_store[key_pair]["meta"]["pageCitation"] = (
                            primary_store[key_pair]["meta"]["pageCitation"] + "؛ " + base_meta["pageCitation"]
                        ).strip("؛ ")
                    stats["merged_dedup_blocks"] += d_blk
                    stats["merged_dedup_footnotes"] += d_fn

                ledger_cells.append({
                    "source_sub_id": sid,
                    "is_alias": is_alias,
                    "book": bk,
                    "mode": "direct_or_merge",
                    "targets": tgts,
                    "primary_targets": [tk],
                    "src_blocks": len(blocks),
                    "src_fns": src_fn_cnt,
                    "text_hash": sha12(norm_ar(FN_TOKEN_RX.sub("", cell.get("text") or ""))),
                })

    print("4) Assembling final per-key cells & writing 12 book bundles (data/shuruh_810/book_01..12.js)...")
    # Remove any ref_store entry if that (tk, bk) also received primary blocks
    for kp in list(ref_store.keys()):
        if kp in primary_store:
            del ref_store[kp]

    # Build final bundles grouped by book_index (1..12)
    bundles: dict[int, dict[str, dict]] = {bi: {} for bi in range(1, 13)}
    book_avail_counts = {bk: 0 for bk in book_keys}
    covered_issues_set: set[str] = set()
    per_key_avail_books: dict[str, list[str]] = {}

    for tk in all_keys:
        bi = key_to_book_idx[tk]
        row_out: dict[str, dict] = {}
        avail_here: list[str] = []

        for bk in book_keys:
            kp = (tk, bk)
            if kp in primary_store:
                entry = primary_store[kp]
                cov_sorted = sorted(entry["covers"]) if len(entry["covers"]) > 1 else None
                cell_out = render_blocks_to_cell(entry["blocks"], entry["meta"], covers_issues=cov_sorted)
                # Strict token <-> footnote parity assertion right at build time
                toks = FN_TOKEN_RX.findall(cell_out["text"])
                assert len(toks) == len(cell_out["footnotes"]), (
                    f"FN parity mismatch at ({tk}, {bk}): tokens={len(toks)} vs footnotes={len(cell_out['footnotes'])}"
                )
                stats["output_primary_cells"] += 1
                stats["output_total_footnotes"] += len(cell_out["footnotes"])
                stats["output_total_fn_tokens"] += len(toks)
                row_out[bk] = cell_out
                avail_here.append(bk)
                if tk.isdigit():
                    book_avail_counts[bk] += 1
            elif kp in ref_store:
                r = ref_store[kp]
                row_out[bk] = {
                    "available": True,
                    "isReference": True,
                    "primaryIssueKey": r["primaryIssueKey"],
                    "coversIssues": r["coversIssues"],
                    "pageCitation": r["meta"].get("pageCitation") or "",
                    "driveUrl": r["meta"].get("driveUrl") or "",
                    "text": "",
                    "footnotes": [],
                }
                stats["output_reference_cells"] += 1
                avail_here.append(bk)
                if tk.isdigit():
                    book_avail_counts[bk] += 1
            else:
                note = unavail_notes.get(kp, "")
                row_out[bk] = {
                    "available": False,
                    "pageCitation": "",
                    "pdfPageStart": None,
                    "pdfPageEnd": None,
                    "text": note,
                    "footnotes": [],
                }

        bundles[bi][tk] = row_out
        per_key_avail_books[tk] = avail_here
        if tk.isdigit() and avail_here:
            covered_issues_set.add(tk)

    # Write book_01.js .. book_12.js
    bundle_meta_list = []
    for bi in range(1, 13):
        bfile = f"book_{bi:02d}.js"
        payload = json.dumps(bundles[bi], ensure_ascii=False, separators=(",", ":"))
        header = f"/* شروح مختصر التحرير التسعة — الكتاب {bi:02d} (التسلسل الصافي [1]–[810]) */\n"
        js_code = header + "window.SHURUH_810_DATA = window.SHURUH_810_DATA || {};\nObject.assign(window.SHURUH_810_DATA, " + payload + ");\n"
        out_path = OUT_DIR / bfile
        out_path.write_text(js_code, encoding="utf-8")
        bundle_meta_list.append({
            "book_index": bi,
            "file": bfile,
            "keys_count": len(bundles[bi]),
            "size_bytes": out_path.stat().st_size,
        })

    # Write manifest.js
    cleaned_books = [clean_book_coverage_note(b, book_avail_counts[b["key"]], 810) for b in book_specs]
    # Build lightweight issue availability map inside manifest for instant filtering/badges
    manifest_books = []
    for book in m810_manifest["books"]:
        bi = int(book["book_index"])
        chs_out = []
        b_cov = 0
        b_pend = 0
        for ch_idx, ch in enumerate(book["chapters"], 1):
            iss_out = []
            for it in ch["issues"]:
                k = str(it["issue_number"])
                av = per_key_avail_books.get(k, [])
                st = "available" if av else "pending"
                if av:
                    b_cov += 1
                else:
                    b_pend += 1
                iss_out.append({
                    "issue_number": it["issue_number"],
                    "title": it["title"],
                    "mutairi_marginal_title": it.get("mutairi_marginal_title") or "",
                    "printed_pages": it.get("printed_pages") or [],
                    "status": st,
                    "available_books": av,
                })
            chs_out.append({
                "chapter_index": ch_idx,
                "chapter_or_fasl": ch["chapter_or_fasl"],
                "start_issue": ch["start_issue"],
                "end_issue": ch["end_issue"],
                "issue_count": ch["issue_count"],
                "issues": iss_out,
            })
        manifest_books.append({
            "book_index": bi,
            "book_or_bab": book["book_or_bab"],
            "bundle_file": f"book_{bi:02d}.js",
            "start_issue": book["start_issue"],
            "end_issue": book["end_issue"],
            "issue_count": book["issue_count"],
            "chapters_count": len(chs_out),
            "printed_pages_range": book["printed_pages_range"],
            "covered_count": b_cov,
            "pending_count": b_pend,
            "chapters": chs_out,
        })

    manifest_obj = {
        "schema": "shuruh_mutairi_810_v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_books": 12,
        "total_chapters": m810_manifest["total_chapters"],
        "total_issues": 810,
        "covered_issues": len(covered_issues_set),
        "pending_issues": 810 - len(covered_issues_set),
        "total_commentaries": len(cleaned_books),
        "primary_commentaries_count": 7,
        "enrichment_commentaries_count": 2,
        "total_footnotes": stats["output_total_footnotes"],
        "intro": {
            "key": "intro",
            "title": m810_manifest["intro"]["title"],
            "printed_pages": m810_manifest["intro"]["printed_pages"],
            "bundle_file": "book_01.js",
            "available_books": per_key_avail_books.get("intro", []),
        },
        "outro": {
            "key": "outro",
            "title": m810_manifest["outro"]["title"],
            "printed_pages": m810_manifest["outro"]["printed_pages"],
            "bundle_file": "book_12.js",
            "available_books": per_key_avail_books.get("outro", []),
        },
        "commentaries": cleaned_books,
        "bundles": bundle_meta_list,
        "books": manifest_books,
    }
    mf_js = (
        "/* فهرس شروح مختصر التحرير التسعة — التسلسل الصافي [1]–[810] + المقدمة والخاتمة */\n"
        "window.SHURUH_810_MANIFEST = "
        + json.dumps(manifest_obj, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    (OUT_DIR / "manifest.js").write_text(mf_js, encoding="utf-8")

    # Write provenance ledger
    ledger_out = {
        "schema": "shuruh_810_provenance_ledger_v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "stats": stats,
        "per_book_available_issues": book_avail_counts,
        "cells": ledger_cells,
    }
    (AUDIT_DIR / "shuruh_810_provenance_ledger.json").write_text(
        json.dumps(ledger_out, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("\n=== SHURUH_810 BUILD SUMMARY ===")
    for k, v in stats.items():
        print(f"  {k}: {v:,}" if isinstance(v, int) else f"  {k}: {v}")
    print(f"  covered_issues: {len(covered_issues_set)} | pending_issues: {810 - len(covered_issues_set)}")
    print("  Per-commentary available issues (out of 810):", book_avail_counts)
    total_mb = sum(b["size_bytes"] for b in bundle_meta_list) / (1024 * 1024)
    print(f"  Total 12 bundle files size: {total_mb:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
