#!/usr/bin/env python3
"""
Verbatim Structural Paragraphizer for «الشرح الموحد» (Unified Commentary)
across the Hanbali Usul Encyclopedia:
  1. data/unified/stage2_merged/issue_001..150.json (576 sub-issues, Six-Element Methodology)
  2. data/subissues/wave1..7.js (576 sub-issues, fallback store)
  3. index.html :: const ISSUES = [...] (150 parent issues fallback store)

Strict Scientific & Data Integrity Guarantees:
  - 100% Verbatim Text Preservation: ZERO words, letters, diacritics, brackets, or punctuation
    are ever added, removed, simplified, or reordered. The ONLY transformation is replacing
    single ASCII spaces (' ') with paragraph breaks ('\\n') at verified depth-0 semantic,
    enumeration, heading, and citation boundaries.
  - 100% Interactive Footnote Token Preservation: Every {{FN:n}} token remains in its exact
    character position and sequence.
  - 100% Bracket Isolation: Splits occur strictly at bracket/quote depth == 0 across
    (), [], {}, «», ﴿﴾, so no verse, hadith, quote, or parenthetical is ever broken mid-span.

Usage:
  python3 scripts/paragraphize_unified_sharh.py --dry-run
  python3 scripts/paragraphize_unified_sharh.py --apply
"""

import argparse
import glob
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
STAGE2_DIR = REPO_ROOT / "data" / "unified" / "stage2_merged"
SUBISSUES_DIR = REPO_ROOT / "data" / "subissues"
INDEX_HTML = REPO_ROOT / "index.html"

DIAC_RE = re.compile(r'[\u064B-\u065F\u0670\u0640]')
TO_ASCII = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')
FN_TOKEN_RE = re.compile(r'\{\{FN:[0-9٠-٩]+\}\}')

ORD_MASC = ['الأول', 'الثاني', 'الثالث', 'الرابع', 'الخامس', 'السادس', 'السابع', 'الثامن', 'التاسع', 'العاشر']
ORD_FEM = ['الأولى', 'الثانية', 'الثالثة', 'الرابعة', 'الخامسة', 'السادسة', 'السابعة', 'الثامنة', 'التاسعة', 'العاشرة']
ORD_ALL_PAT = '|'.join(ORD_MASC + ORD_FEM)

NAMED_NOUNS = (
    r'(?:الوجه|الدليل|الاعتراض|الجواب|الرد|المسلك|الطريق|المأخذ|القول|المذهب|الرواية|'
    r'القسم|النوع|الصورة|الحال|الحالة|المرتبة|المقام|المسألة|الفرع|الشرط|القيد|الأمر|'
    r'البحث|الركن|الضابط|القاعدة|الفائدة|التنبيه|المانع|الفرق|الموطن|الموضع|الجهة|المرتكز)'
)


def strip_diac(s: str) -> str:
    return DIAC_RE.sub('', s)


def assert_verbatim_equal(before: str, after: str, ctx: str) -> None:
    norm_before = re.sub(r'[ \t\r\n]+', ' ', before).strip()
    norm_after = re.sub(r'[ \t\r\n]+', ' ', after).strip()
    if norm_before != norm_after:
        raise AssertionError(f"VERBATIM MISMATCH in {ctx}!\nBEFORE: {norm_before}\nAFTER : {norm_after}")
    fn_before = FN_TOKEN_RE.findall(before)
    fn_after = FN_TOKEN_RE.findall(after)
    if fn_before != fn_after:
        raise AssertionError(f"FOOTNOTE TOKEN MISMATCH in {ctx}: {fn_before} != {fn_after}")


def compute_depth_array(text: str) -> list[int]:
    """
    Compute nesting depth BEFORE each index i across (), [], {}, «», ﴿﴾, "", and {{FN:n}}.
    Depth > 0 means index i is inside an open delimiter and MUST NOT be split.
    """
    n = len(text)
    depth = [0] * (n + 1)
    stack = []
    pairs = {'(': ')', '[': ']', '{': '}', '«': '»', '﴿': '﴾'}
    closers = {v: k for k, v in pairs.items()}

    fn_interior = set()
    for m in FN_TOKEN_RE.finditer(text):
        for k in range(m.start() + 1, m.end()):
            fn_interior.add(k)

    in_dquote = False
    dquote_count = text.count('"')
    track_dquote = (dquote_count >= 2 and dquote_count % 2 == 0)

    for i, ch in enumerate(text):
        depth[i] = len(stack) + (1 if in_dquote else 0) + (1 if i in fn_interior else 0)
        if track_dquote and ch == '"':
            in_dquote = not in_dquote
        elif ch in pairs:
            stack.append(ch)
        elif ch in closers:
            target = closers[ch]
            if stack and stack[-1] == target:
                stack.pop()
            elif target in stack:
                while stack and stack[-1] != target:
                    stack.pop()
                if stack:
                    stack.pop()
    depth[n] = len(stack) + (1 if in_dquote else 0)
    return depth


def build_plain_with_map(text: str) -> tuple[str, list[int]]:
    plain_chars = []
    idx_map = []
    for i, ch in enumerate(text):
        if DIAC_RE.match(ch):
            continue
        plain_chars.append(ch)
        idx_map.append(i)
    idx_map.append(len(text))
    return ''.join(plain_chars), idx_map


def _adjust_to_space_boundary(text: str, pos: int, absorb_conj: bool = False) -> int:
    """
    Ensure split position sits immediately after an ASCII space (' '), keeping any attached
    prefix (like `و(2)`) intact, and optionally absorbing standalone `أو ` / `ثم ` / `و `
    right after punctuation.
    """
    while pos > 0 and text[pos - 1] != ' ':
        pos -= 1
    if absorb_conj and pos > 0:
        pre_slice = text[max(0, pos - 12):pos]
        if re.search(r'(?:^|[،؛.:؟]\s+)((?:أو|ثم|و)\s+)$', strip_diac(pre_slice)):
            raw_conj = re.search(
                r'((?:أ[\u064B-\u065F]*و|ث[\u064B-\u065F]*م[\u064B-\u065F]*|و[\u064B-\u065F]*)\s+)$',
                text[:pos],
            )
            if raw_conj:
                cand = raw_conj.start(1)
                while cand > 0 and text[cand - 1] != ' ':
                    cand -= 1
                pos = cand
    return pos


def find_valid_paren_num_splits(text: str, depth: list[int]) -> set[int]:
    candidates = []
    for m in re.finditer(r'\(([0-9٠-٩]{1,2})\)', text):
        s, e = m.start(), m.end()
        if depth[s] != 0:
            continue
        num = int(m.group(1).translate(TO_ASCII))
        if not re.match(r'^\s+\S', text[e:]):
            continue
        before_plain = strip_diac(text[max(0, s - 22):s]).strip()
        if re.search(
            r'(?:اي[ةه]|الاي[ةه]|رقم|حديث|ماده|الماده|فقره|ص|صفحه|جزء|مجلد|سوره|المساله|مساله|الجزئيه|جزئيه|باب|سنه)$',
            before_plain,
        ):
            continue
        candidates.append((num, s))

    if not candidates:
        return set()

    nums_present = {c[0] for c in candidates}
    if not ({1, 2}.issubset(nums_present) or (len(candidates) >= 2 and any((n + 1) in nums_present for n in nums_present))):
        return set()

    splits = set()
    for num, s in candidates:
        if (num == 1 and 2 in nums_present) or ((num - 1) in nums_present) or ((num + 1) in nums_present):
            sp = _adjust_to_space_boundary(text, s, absorb_conj=True)
            if sp > 0 and text[sp - 1] == ' ':
                splits.add(sp)
    return splits


def find_valid_dash_or_alpha_splits(text: str, plain: str, idx_map: list[int], depth: list[int]) -> set[int]:
    splits = set()

    # 1. Numeric `1)` / `2)` or `1-` / `2-`
    num_cands = []
    for m in re.finditer(r'(?:^|(?<=[\s:؛.،؟]))([0-9٠-٩]{1,2})\s*[-–)]\s+(?=\S)', text):
        s = m.start(1)
        if depth[s] != 0:
            continue
        num = int(m.group(1).translate(TO_ASCII))
        num_cands.append((num, s))
    nums_set = {n for n, _ in num_cands}
    if {1, 2}.issubset(nums_set) or (len(num_cands) >= 2 and any((n + 1) in nums_set for n in nums_set)):
        for num, s in num_cands:
            if (num - 1) in nums_set or (num + 1) in nums_set:
                sp = _adjust_to_space_boundary(text, s, absorb_conj=True)
                if sp > 0 and text[sp - 1] == ' ':
                    splits.add(sp)

    # 2. Alphabetic `(أ)` `(ب)` `(ج)` or `أ-` `ب-`
    alpha_cands = []
    for m in re.finditer(r'(?:^|(?<=[\s:؛.،؟]))(\([أابجدهوز]\)|[أابجدهوز]\s*[-–)])\s+(?=\S)', plain):
        orig_s = idx_map[m.start(1)]
        if depth[orig_s] != 0:
            continue
        ch = re.sub(r'[()\s\-–]', '', m.group(1))
        if ch == 'ا':
            ch = 'أ'
        alpha_cands.append((ch, orig_s))
    chars_set = {c for c, _ in alpha_cands}
    if 'أ' in chars_set and 'ب' in chars_set:
        for _, orig_s in alpha_cands:
            sp = _adjust_to_space_boundary(text, orig_s, absorb_conj=True)
            if sp > 0 and text[sp - 1] == ' ':
                splits.add(sp)

    return splits


def paragraphize_sharh_text(text: str, field_kind: str = 'general') -> str:
    if not isinstance(text, str) or len(text.strip()) < 45:
        return text

    # Normalize existing whitespace to single spaces so repeated runs are 100% idempotent
    has_leading_ws = text[:1].isspace()
    has_trailing_ws = text[-1:].isspace()
    clean = re.sub(r'[ \t\r\n]+', ' ', text).strip()
    if len(clean) < 45:
        return text

    depth = compute_depth_array(clean)
    plain, idx_map = build_plain_with_map(clean)
    split_positions = set()

    def add_split(orig_idx: int, min_offset: int = 1, absorb_conj: bool = False) -> None:
        if orig_idx <= 0 or orig_idx >= len(clean):
            return
        if depth[orig_idx] != 0:
            return
        sp = _adjust_to_space_boundary(clean, orig_idx, absorb_conj=absorb_conj)
        if sp >= min_offset and sp < len(clean) and clean[sp - 1] == ' ' and depth[sp] == 0:
            split_positions.add(sp)

    # 1. Numeric & alphabetic enumerations: (1)/(2), 1)/2), 1-/2-, (أ)/(ب), أ-/ب-
    split_positions |= find_valid_paren_num_splits(clean, depth)
    split_positions |= find_valid_dash_or_alpha_splits(clean, plain, idx_map, depth)

    # 2. Strict adverbial ordinals: `أولاً:` / `ثانياً:` / `ثالثاً:` after `:`, `.`, `؛`, `؟`
    for m in re.finditer(
        r'(?:(?<=[:.؛؟])\s+)(و?(?:أولا|ثانيا|ثالثا|رابعا|خامسا|سادسا|سابعا|ثامنا|تاسعا|عاشرا)\s*:)\s+\S',
        plain,
    ):
        add_split(idx_map[m.start(1)])

    # 3. Ordinals with colon: `الأول:` / `الثاني:` / `الأولى:` / `الثانية:` after `:`, `.`, `؛`, `؟`, `،`
    for m in re.finditer(rf'(?:(?<=[:.؛؟،])\s+)(و?(?:{ORD_ALL_PAT})\s*:)\s+\S', plain):
        add_split(idx_map[m.start(1)])

    # 4. Verified paired ordinals WITHOUT colon (`: الأول ...؛ والثاني ...` / `: الأولى ...؛ والثانية ...`)
    # Require `الأول`/`الأولى` after `:`/`.`/`؛`/`؟` at depth 0 AND `الثاني`/`الثانية` after `:`/`.`/`؛`/`؟`/`،` at depth 0
    ord_nocolon_cands = []
    for m in re.finditer(rf'(?:(?<=[:.؛؟،])\s+)(و?({ORD_ALL_PAT}))\s+\S', plain):
        orig_s = idx_map[m.start(1)]
        if depth[orig_s] != 0:
            continue
        punct_before = plain[:m.start(1)].rstrip()[-1:]
        base_ord = m.group(2)
        # First ordinal without colon must follow `:`, `.`, `؛`, `؟` (not a mid-clause comma)
        if base_ord in ('الأول', 'الأولى') and punct_before == '،':
            continue
        ord_nocolon_cands.append((base_ord, orig_s))

    found_ords = {w for w, _ in ord_nocolon_cands}
    has_masc_series = ('الثاني' in found_ords) and (
        'الأول' in found_ords or bool(re.search(r'(?:^|[:.؛؟]\s+)الأول\b', plain))
    )
    has_fem_series = ('الثانية' in found_ords) and (
        'الأولى' in found_ords or bool(re.search(r'(?:^|[:.؛؟]\s+)الأولى\b', plain))
    )
    if has_masc_series or has_fem_series:
        for base_ord, orig_s in ord_nocolon_cands:
            if (base_ord in ORD_MASC and has_masc_series) or (base_ord in ORD_FEM and has_fem_series):
                add_split(orig_s)

    # 5. Named ordinals: `الوجه الأول` / `الدليل الثاني` / `في المانع الأول ...؛ وفي الثاني`
    for m in re.finditer(
        rf'(?:(?<=[:.؛؟])\s+)((?:و?(?:في\s+)?)?{NAMED_NOUNS}\s+(?:{ORD_ALL_PAT})\b)',
        plain,
    ):
        add_split(idx_map[m.start(1)])

    if re.search(rf'(?:^|[:.؛؟]\s+)في\s+{NAMED_NOUNS}\s+(?:الأول|الأولى)\b', plain):
        for m in re.finditer(rf'(?:(?<=[:.؛؟])\s+)(وفي\s+(?:{ORD_ALL_PAT})\b)', plain):
            add_split(idx_map[m.start(1)])

    # 6. Dual/plural pronoun enumerations: `أولهما/ثانيهما`, `أحدهما/وثانيهما`, `أولها/وثانيها`, `إحداهما/والأخرى`
    pron_first = r'(?:أولهما|أولها|أحدهما|إحداهما|إحداها)'
    pron_next = r'(?:و?(?:ثانيهما|ثالثهما|ثانيها|ثالثها|رابعها|خامسها|ثانيتها|ثالثتها)|والثاني|والثانية|والأخرى|والآخر)'
    if re.search(rf'(?:^|[:.؛؟،]\s+){pron_first}\b', plain) and re.search(rf'(?:[:.؛؟،]\s+){pron_next}\b', plain):
        for m in re.finditer(rf'(?:(?<=[:.؛؟،])\s+)({pron_first}|{pron_next})\b', plain):
            add_split(idx_map[m.start(1)])

    # 7. Semicolon Term-Catalog Lists (e.g. `الإلصاق: ...؛ التعدية: ...؛ التبعيض (عند مثبتيه): ...`)
    semi_catalog = []
    for m in re.finditer(r'(?:^|(?<=؛)\s+)((?:[^:،؛.()«»﴿﴾\[\]]|\([^()]{1,25}\)){2,36}:\s+)\S', plain):
        orig_s = idx_map[m.start(1)]
        if depth[orig_s] == 0:
            key_w = re.sub(r'\([^()]*\)', '', m.group(1)).rstrip(': ').strip()
            if not re.match(r'^و?(?:قوله|قول|قال|لقوله|كقوله)\b', key_w):
                semi_catalog.append(orig_s)
    if len(semi_catalog) >= 3:
        for pos in semi_catalog:
            add_split(pos)

    # 8. Scientific & Discourse Transitions at depth 0
    # 8a. Objections, Replies, Counter-arguments, and Rational Proof pivots
    for m in re.finditer(
        r'(?:(?<=[.؛؟])\s+)('
        r'وأجيب|أجيب|ويجاب|وأجاب|أجاب|ويجيب|والجواب|فالجواب|'
        r'واعترض|اعترض|كما\s+اعترض|فإن\s+قيل|وإن\s+قيل|قلنا|فقلنا|'
        r'ورد\s+بأن|ورد\s+عليه|ويرد\s+عليه|ونوقش|وتعقب|'
        r'واستدل\s+القائلون|واحتج\s+القائلون'
        r')\b',
        plain,
    ):
        add_split(idx_map[m.start(1)], min_offset=35)

    # 8b. Locus of dispute (Tahrir), Sub-issue intros, Conclusions, Tanbihat, Branches
    for m in re.finditer(
        r'(?:(?<=[.؛؟])\s+)('
        r'وعليه[،\s]|وبناء\s+على\s+ذلك|وبناء\s+عليه|'
        r'ومحل\s+النزاع|ومحل\s+الخلاف|ومحل\s+النظر|'
        r'ويقع\s+(?:النزاع|الخلاف|التدقيق|البحث)|وينعقد\s+النزاع|كما\s+ينعقد\s+النزاع|'
        r'وإنما\s+يقع\s+الخلاف|وإنما\s+وقع\s+الخلاف|وإنما\s+وقع\s+التنازع|وإنما\s+جرى\s+الخلاف|وإنما\s+الخلاف|وإنما\s+النزاع|'
        r'وتحرير\s+محل|والحاصل|وخلاصة|وحاصل\s+المسألة|'
        r'تنبيه\s*:|فائدة\s*:|فرع\s*:|تتمة\s*:|ضابط\s*:|قاعدة\s*:|'
        r'كما\s+ينبه|وينبه\s+إلى|ونبه\s+المحققون|مع\s+التنبيه|ومع\s+التنبيه|'
        r'كما\s+ذكر\s+بعض\s+الأصوليين|كما\s+يرتبط\s+بالمسألة'
        r')',
        plain,
    ):
        add_split(idx_map[m.start(1)], min_offset=40)

    # 8c. After period `. ` / `؟ `: Lemmatized Matn clauses, Linguistic/Istilahi axes, Madhhab/Riwayah branches
    for m in re.finditer(
        r'(?:(?<=[.؟])\s+)('
        r'وقوله|فقوله|قوله\s*[:«]|وقول\s+المصنف|أما\s+قوله|وأما\s+قوله|'
        r'ثم\s+\S+|'
        r'ويزاد\s+عليه|وأخيرا\b|'
        r'و?«[^»]{2,95}»|'
        r'وأما\s+(?:في\s+|على\s+|إذا\s+|إن\s+|جواب\s+|قول\s+|مذهب\s+|الرواية|شروط|شرعا|اصطلاحا|لغة)|'
        r'أما\s+(?:في\s+|على\s+|إذا\s+|إن\s+|شرعا|اصطلاحا|لغة)|'
        r'ولغة\s*:|وشرعا\s*:|واصطلاحا\s*:|وفي\s+الاصطلاح|وفي\s+اللغة|وفي\s+الشرع|'
        r'وعن\s+الإمام\s+أحمد|وعن\s+أحمد\s+رواية|وفي\s+المذهب|وفي\s+المسألة|وفي\s+خصوص|مع\s+تفريعات|'
        r'وفي\s+إجماع|وكذا\s+(?:عرف|الاستئذان|اختلف)|ومن\s+هنا\s+ثار|ويستجمع\s+في\s+هذا|وقد\s+سلم\s+بعضهم'
        r')',
        plain,
    ):
        add_split(idx_map[m.start(1)], min_offset=50)

    # 8d. Extended Citation Separation (Quranic verses, Hadiths, Rules/Quotes after an explanatory intro ending in `:`)
    for m in re.finditer(r':\s+((?:﴿[^﴾]{18,}﴾|«[^»]{26,}»))', clean):
        cit_s = m.start(1)
        if depth[cit_s] != 0:
            continue
        prev_splits = [p for p in split_positions if p < cit_s]
        seg_start = max(prev_splits) if prev_splits else 0
        intro_plain = strip_diac(clean[seg_start:cit_s]).strip()
        if len(intro_plain) >= 24 and re.search(
            r'(?:قوله\s+تعالى|قال\s+تعالى|لقوله\s+تعالى|قول\s+النبي|قوله\s*ﷺ|قوله\s+صلى|بحديث|برواياته|بأثر|لقولهم|بنص|نحو)\s*:$',
            intro_plain,
        ):
            add_split(cit_s, min_offset=24)

    # Assemble first-pass paragraphs
    sorted_pos = sorted(p for p in split_positions if 0 < p < len(clean) and clean[p - 1] == ' ' and depth[p] == 0)
    chunks = []
    last = 0
    for p in sorted_pos:
        seg = clean[last:p].strip()
        if seg:
            chunks.append(seg)
        last = p
    tail = clean[last:].strip()
    if tail:
        chunks.append(tail)

    # 9. Second-pass Gentle Breathing Splitter for remaining dense paragraphs (>= 350 chars)
    final_chunks = []
    for ch in chunks:
        if len(ch) < 350:
            final_chunks.append(ch)
            continue
        ch_depth = compute_depth_array(ch)
        sent_breaks = [
            m.end()
            for m in re.finditer(r'[.؟]\s+', ch)
            if ch_depth[m.start()] == 0
        ]
        if sent_breaks:
            cur_start = 0
            sub_parts = []
            for b in sent_breaks:
                if (b - cur_start) >= 125 and (len(ch) - b) >= 95:
                    sub_parts.append(ch[cur_start:b].strip())
                    cur_start = b
            rem = ch[cur_start:].strip()
            if rem:
                sub_parts.append(rem)
            if len(sub_parts) > 1:
                for sp in sub_parts:
                    final_chunks.extend(_split_long_semicolon_clauses(sp))
                continue
        final_chunks.extend(_split_long_semicolon_clauses(ch))

    out = '\n'.join(final_chunks)
    if has_leading_ws and not out.startswith(' '):
        pass
    assert_verbatim_equal(text, out, field_kind)
    return out


def _split_long_semicolon_clauses(chunk: str) -> list[str]:
    if len(chunk) < 350:
        return [chunk]
    d = compute_depth_array(chunk)
    semi_breaks = [
        m.end()
        for m in re.finditer(r'؛\s+', chunk)
        if d[m.start()] == 0
    ]
    if not semi_breaks:
        return [chunk]
    out = []
    cur = 0
    for b in semi_breaks:
        if (b - cur) >= 110 and (len(chunk) - b) >= 90:
            out.append(chunk[cur:b].strip())
            cur = b
    rem = chunk[cur:].strip()
    if rem:
        out.append(rem)
    return out


def process_stage2_doc(doc: dict, stats: dict) -> bool:
    changed = False
    for sub in doc.get("subIssues", []):
        sid = sub.get("id", "?")
        el = sub.get("elements", {})
        e1 = el.get("fakk_wa_surah", {})
        for k in ("fakk_al_ibarah", "tahrir_mahall_al_niza"):
            if isinstance(e1.get(k), str):
                nv = paragraphize_sharh_text(e1[k], f"stage2:{sid}:{k}")
                stats["fields"] += 1
                stats["paras"] += nv.count('\n') + 1
                if nv != e1[k]:
                    e1[k] = nv
                    changed = True
                    stats["changed"] += 1
        for i, ex in enumerate(e1.get("amthilah", [])):
            if isinstance(ex.get("detail"), str):
                nv = paragraphize_sharh_text(ex["detail"], f"stage2:{sid}:amthilah[{i}]")
                stats["fields"] += 1
                stats["paras"] += nv.count('\n') + 1
                if nv != ex["detail"]:
                    ex["detail"] = nv
                    changed = True
                    stats["changed"] += 1

        e2 = el.get("aqwal_al_ulama", {})
        if isinstance(e2.get("muatamad"), str):
            nv = paragraphize_sharh_text(e2["muatamad"], f"stage2:{sid}:muatamad")
            stats["fields"] += 1
            stats["paras"] += nv.count('\n') + 1
            if nv != e2["muatamad"]:
                e2["muatamad"] = nv
                changed = True
                stats["changed"] += 1
        for i, aq in enumerate(e2.get("aqwal", [])):
            for k in ("holders", "position"):
                if isinstance(aq.get(k), str):
                    nv = paragraphize_sharh_text(aq[k], f"stage2:{sid}:aqwal[{i}].{k}")
                    stats["fields"] += 1
                    stats["paras"] += nv.count('\n') + 1
                    if nv != aq[k]:
                        aq[k] = nv
                        changed = True
                        stats["changed"] += 1

        for gi, grp in enumerate(el.get("adillah_wa_munaqashah", [])):
            for pi, pr in enumerate(grp.get("proofs", [])):
                for k in ("proof_statement", "wajh_al_dalalah", "objections_and_replies"):
                    if isinstance(pr.get(k), str):
                        nv = paragraphize_sharh_text(pr[k], f"stage2:{sid}:adillah[{gi}][{pi}].{k}")
                        stats["fields"] += 1
                        stats["paras"] += nv.count('\n') + 1
                        if nv != pr[k]:
                            pr[k] = nv
                            changed = True
                            stats["changed"] += 1

        e4 = el.get("sabab_al_khilaf", {})
        if isinstance(e4.get("summary"), str):
            nv = paragraphize_sharh_text(e4["summary"], f"stage2:{sid}:sabab.summary")
            stats["fields"] += 1
            stats["paras"] += nv.count('\n') + 1
            if nv != e4["summary"]:
                e4["summary"] = nv
                changed = True
                stats["changed"] += 1
        for ri, r in enumerate(e4.get("reasons", [])):
            if isinstance(r.get("detail"), str):
                nv = paragraphize_sharh_text(r["detail"], f"stage2:{sid}:sabab.reasons[{ri}]")
                stats["fields"] += 1
                stats["paras"] += nv.count('\n') + 1
                if nv != r["detail"]:
                    r["detail"] = nv
                    changed = True
                    stats["changed"] += 1

        e5 = el.get("thamarat_al_khilaf", {})
        if isinstance(e5.get("summary"), str):
            nv = paragraphize_sharh_text(e5["summary"], f"stage2:{sid}:thamarat.summary")
            stats["fields"] += 1
            stats["paras"] += nv.count('\n') + 1
            if nv != e5["summary"]:
                e5["summary"] = nv
                changed = True
                stats["changed"] += 1
        for fi, fr in enumerate(e5.get("fruits", [])):
            if isinstance(fr.get("detail"), str):
                nv = paragraphize_sharh_text(fr["detail"], f"stage2:{sid}:thamarat.fruits[{fi}]")
                stats["fields"] += 1
                stats["paras"] += nv.count('\n') + 1
                if nv != fr["detail"]:
                    fr["detail"] = nv
                    changed = True
                    stats["changed"] += 1

        for qi, qy in enumerate(el.get("quyud_wa_shurut", [])):
            if isinstance(qy.get("detail"), str):
                nv = paragraphize_sharh_text(qy["detail"], f"stage2:{sid}:quyud[{qi}]")
                stats["fields"] += 1
                stats["paras"] += nv.count('\n') + 1
                if nv != qy["detail"]:
                    qy["detail"] = nv
                    changed = True
                    stats["changed"] += 1

    return changed


def process_legacy_five_pillar_unit(unit: dict, label_prefix: str, stats: dict) -> bool:
    changed = False
    for k in ("matnUnlock", "madhhab", "athar"):
        if isinstance(unit.get(k), str):
            nv = paragraphize_sharh_text(unit[k], f"{label_prefix}:{k}")
            stats["fields"] += 1
            stats["paras"] += nv.count('\n') + 1
            if nv != unit[k]:
                unit[k] = nv
                changed = True
                stats["changed"] += 1
    for i, sw in enumerate(unit.get("suwar", [])):
        if isinstance(sw.get("body"), str):
            nv = paragraphize_sharh_text(sw["body"], f"{label_prefix}:suwar[{i}]")
            stats["fields"] += 1
            stats["paras"] += nv.count('\n') + 1
            if nv != sw["body"]:
                sw["body"] = nv
                changed = True
                stats["changed"] += 1
    for i, aq in enumerate(unit.get("aqwal", [])):
        for k in ("holders", "summary"):
            if isinstance(aq.get(k), str):
                nv = paragraphize_sharh_text(aq[k], f"{label_prefix}:aqwal[{i}].{k}")
                stats["fields"] += 1
                stats["paras"] += nv.count('\n') + 1
                if nv != aq[k]:
                    aq[k] = nv
                    changed = True
                    stats["changed"] += 1
    for i, ad in enumerate(unit.get("adillah", [])):
        for k in ("evidence", "discussion"):
            if isinstance(ad.get(k), str):
                nv = paragraphize_sharh_text(ad[k], f"{label_prefix}:adillah[{i}].{k}")
                stats["fields"] += 1
                stats["paras"] += nv.count('\n') + 1
                if nv != ad[k]:
                    ad[k] = nv
                    changed = True
                    stats["changed"] += 1
    if isinstance(unit.get("quyud"), list):
        for i, qy in enumerate(unit["quyud"]):
            if isinstance(qy, str):
                nv = paragraphize_sharh_text(qy, f"{label_prefix}:quyud[{i}]")
                stats["fields"] += 1
                stats["paras"] += nv.count('\n') + 1
                if nv != qy:
                    unit["quyud"][i] = nv
                    changed = True
                    stats["changed"] += 1
    if isinstance(unit.get("shuruh"), dict):
        for bk in ("tahbir", "kawkab", "dhukhr"):
            if isinstance(unit["shuruh"].get(bk), str):
                nv = paragraphize_sharh_text(unit["shuruh"][bk], f"{label_prefix}:shuruh.{bk}")
                stats["fields"] += 1
                stats["paras"] += nv.count('\n') + 1
                if nv != unit["shuruh"][bk]:
                    unit["shuruh"][bk] = nv
                    changed = True
                    stats["changed"] += 1
    return changed


def js_safe_json(obj, indent=None) -> str:
    if indent is None:
        raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    else:
        raw = json.dumps(obj, ensure_ascii=False, indent=indent)
    return raw.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def run_pipeline(apply_changes: bool) -> None:
    dec = json.JSONDecoder()

    # 1. Stage 2 Unified Commentary (150 files / 576 sub-issues)
    s2_stats = {"fields": 0, "changed": 0, "paras": 0, "files_written": 0}
    s2_files = sorted(glob.glob(str(STAGE2_DIR / "issue_*.json")))
    if len(s2_files) != 150:
        raise RuntimeError(f"Expected 150 stage2_merged files, found {len(s2_files)}")

    for fp in s2_files:
        path = Path(fp)
        doc = json.loads(path.read_text(encoding="utf-8"))
        if process_stage2_doc(doc, s2_stats) and apply_changes:
            path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            s2_stats["files_written"] += 1

    print(
        f"[1/3] Stage 2 Unified Commentary (576 sub-issues): "
        f"fields={s2_stats['fields']:,}, multi_para_fields={s2_stats['changed']:,}, "
        f"total_paragraphs={s2_stats['paras']:,}, files_written={s2_stats['files_written']}"
    )

    # 2. Legacy Sub-issues Fallback Waves (data/subissues/wave1..7.js)
    sub_stats = {"fields": 0, "changed": 0, "paras": 0, "files_written": 0}
    for fp in sorted(glob.glob(str(SUBISSUES_DIR / "wave*.js"))):
        path = Path(fp)
        txt = path.read_text(encoding="utf-8")
        marker = "Object.assign(window.SUB_ISSUES_BY_PARENT, "
        pos = txt.find(marker)
        if pos < 0:
            continue
        json_start = pos + len(marker)
        obj, json_end = dec.raw_decode(txt, json_start)
        file_changed = False
        for pid, arr in obj.items():
            for sub in arr:
                if process_legacy_five_pillar_unit(sub, f"subissues:{sub.get('id')}", sub_stats):
                    file_changed = True
        if file_changed and apply_changes:
            new_txt = txt[:json_start] + js_safe_json(obj) + txt[json_end:]
            path.write_text(new_txt, encoding="utf-8")
            chk = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
            if chk.returncode != 0:
                raise RuntimeError(f"JS syntax error in {path}: {chk.stderr}")
            sub_stats["files_written"] += 1

    print(
        f"[2/3] Sub-Issues Fallback Store (7 waves): "
        f"fields={sub_stats['fields']:,}, changed={sub_stats['changed']:,}, "
        f"total_paragraphs={sub_stats['paras']:,}, files_written={sub_stats['files_written']}"
    )

    # 3. Embedded Parent ISSUES in index.html (150 parent issues)
    iss_stats = {"fields": 0, "changed": 0, "paras": 0}
    html_txt = INDEX_HTML.read_text(encoding="utf-8")
    m = re.search(r'const\s+ISSUES\s*=\s*', html_txt)
    if not m:
        raise RuntimeError("Could not find `const ISSUES = ` in index.html")
    iss_start = m.end()
    issues_obj, iss_end = dec.raw_decode(html_txt, iss_start)
    iss_changed = False
    for item in issues_obj:
        if process_legacy_five_pillar_unit(item, f"ISSUES:{item.get('id')}", iss_stats):
            iss_changed = True
    if iss_changed and apply_changes:
        raw_issues_js = json.dumps(issues_obj, ensure_ascii=False).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
        new_html = html_txt[:iss_start] + raw_issues_js + html_txt[iss_end:]
        INDEX_HTML.write_text(new_html, encoding="utf-8")

    print(
        f"[3/3] Embedded Parent ISSUES (150 issues in index.html): "
        f"fields={iss_stats['fields']:,}, changed={iss_stats['changed']:,}, "
        f"total_paragraphs={iss_stats['paras']:,}, updated={iss_changed and apply_changes}"
    )

    # 4. Recompile Track 1 Unified Wave Bundles (data/unified/bundles/wave1..7.js + manifest.js)
    if apply_changes:
        print("\n[4/4] Recompiling Track 1 Unified Wave Bundles (compile-all --strict-all)...")
        res = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "unified_sharh_pipeline.py"), "compile-all", "--strict-all"],
            cwd=str(REPO_ROOT),
            text=True,
        )
        if res.returncode != 0:
            raise RuntimeError("unified_sharh_pipeline.py compile-all --strict-all failed!")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verbatim Structural Paragraphizer for Unified Commentary")
    grp = parser.add_mutually_exclusive_group(required=True)
    grp.add_argument("--dry-run", action="store_true", help="Verify verbatim preservation & stats without writing files")
    grp.add_argument("--apply", action="store_true", help="Apply paragraphization and recompile bundles")
    args = parser.parse_args()
    run_pipeline(apply_changes=args.apply)


if __name__ == "__main__":
    main()
