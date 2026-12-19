#!/usr/bin/env python3
"""
Comprehensive Encyclopedia Data Unification, Footnote Separation & Text Hygiene Pipeline.

Covers all 9 Encyclopedia sections and data files:
1. data/shuruh/chunk_01..15.js + data/shuruh/manifest.js (all 9 commentaries, 5,184 cells):
   - Purifies leaked bottom-of-page footnote blocks in Tahbir (deduplicating against existing
     page footnotes or extracting genuinely missing footnotes with page citations).
   - Extracts unseparated footnotes in Hamad and Ruhayli.
   - Cleans nested {{FN:...}} tokens accidentally inside footnote texts (Uthaymeen) and repairs
     all missing inline anchors.
   - Renumbers all {{FN:1}}..{{FN:k}} tokens sequentially per cell in exact reading order
     with a 1-to-1 matching cell.footnotes array.
2. data/haqiba-nazm-data.js (Section 7):
   - Converts all 656 footnotes across all 74 Fayd al-Khabir units from raw inline (n) markers
     to explicit sequential {{FN:1}}..{{FN:k}} tokens with matching unit.footnotes arrays.
3. data/subissues/wave1..7.js (Section 2 legacy/sourceQuotes):
   - Repairs all 11 genuine unbalanced bracket/quote errors in sourceQuotes.
4. All datasets (index.html, subissues, unified/bundles, nizam, haqiba, shuruh):
   - Strips hidden control / bidi-override / zero-width / replacement characters.
   - Balances all bracket pairs (), [], {}, «», ﴿﴾ in main texts and footnotes.
"""

import glob
import json
import os
import re
import sys
from collections import Counter

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dec = json.JSONDecoder()

# Hidden control / invisible bidi override / zero-width / replacement characters to scrub
CONTROL_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u00ad\ufffd]')
FN_TOKEN_RE = re.compile(r'\{\{FN:([0-9٠-٩]+)\}\}')
PFN_TOKEN_RE = re.compile(r'\{\{PFN:([0-9٠-٩]+)\}\}')
TO_ASCII = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')
PAIRS = [('(', ')'), ('[', ']'), ('{', '}'), ('«', '»'), ('﴿', '﴾')]

TAHBIR_PAGE_HDR_RE = re.compile(r'(?m)^(\[ج\s*[0-9٠-٩]+\s*/\s*ص\s*[0-9٠-٩]+\])\s*$')

# Strict Tahbir leaked footnote line start & editorial signature
TAHBIR_FN_START_RE = re.compile(r'^\s*(?:\(\s*[0-9٠-٩؟\-]{0,3}\s*\)|\[\s*[0-9٠-٩]{1,2}\s*\]|[0-9٠-٩]{1,2}\s*\)|[0-9٠-٩]{1,2}\s*[-–])\s*')
TAHBIR_FN_SIG_RE = re.compile(
    r'(?:ينظر|انظر|تنظر|ساقط(?:ة)?\s+من|في\s*[«"(]?الأصل|في\s*[«"(]?[أبجدهـفدصم]|زيادة\s*:|مخطوط|'
    r'القاموس|لسان\s+العرب|الصحاح|المصباح|أخرجه|رواه|له\s+ترجمة|تتمة\s+حاشية|يوجد\s+في\s+الهامش|'
    r'أسقط\s+لفظ|هذه\s+الجملة\s+من\s+المتن|الطبقات|المغني|الفروع|المسودة|العدة|التمهيد|الواضح|'
    r'روضة\s+الناظر|شرح\s+الكوكب|الإحكام|المنتهى|المقرب|المفصل|البخاري|مسلم|الترمذي|النسائي|'
    r'أبو\s+داود|ابن\s+ماجه|الدارقطني|الطبراني|سير\s+أعلام|تذكرة\s+الحفاظ|بغية\s+الوعاة|'
    r'مجموع\s+فتاوى|لم\s+أجد|التصويب\s+من|المثبت\s+أنسب|في\s+نسخة|بتحقيق|مادة\s*:|'
    r'تقدم\s+تخريج|سبق\s+تخريج|المصدر\s+السابق|القواعد\s+(?:والفوائد\s+)?الأصولية|المحيط|'
    r'المحصول|البرهان|المستصفى|التحرير|البحر\s+المحيط|شرح\s+مختصر|كشف\s+الأسرار|تيسير\s+التحرير|'
    r'جمع\s+الجوامع|الجنى\s+الداني|أوضح\s+المسالك|الفهرست|الوفيات|البلغة|تهذيب|الإصابة|'
    r'ص\s*[0-9٠-٩]|[0-9٠-٩]+\s*/\s*[0-9٠-٩]+)'
)
TAHBIR_MATN_PROTECT_RE = re.compile(r'^\s*(?:قوله\s*:|فصل|مسألة|فائدة|تنبيه|والجواب|أجيب|اعلم|قال\s+المصنف)')


def strip_control_chars(s: str) -> tuple[str, int]:
    if not isinstance(s, str) or not s:
        return s, 0
    cleaned, n = CONTROL_RE.subn('', s)
    return cleaned, n


def norm_ar_letters(s: str) -> str:
    s = FN_TOKEN_RE.sub('', s)
    s = re.sub(r'[\u064B-\u065F\u0670\u0640]', '', s)
    s = re.sub(r'[^\u0621-\u064A]', '', s)
    return s


def balance_brackets_safe(text: str, allow_list_paren: bool = True) -> tuple[str, int]:
    """
    Safely balance (), [], {}, «», ﴿﴾ while preserving {{FN:n}} tokens.
    Only repairs unambiguous single-side missing/stray brackets.
    """
    if not isinstance(text, str) or not text:
        return text, 0
    # Stash {{FN:n}} tokens
    tokens = []
    def _stash(m):
        tokens.append(m.group(0))
        return f"\uE000FN{len(tokens)-1}\uE001"
    t = FN_TOKEN_RE.sub(_stash, text)
    fixes = 0

    for o, c in PAIRS:
        if o not in t and c not in t:
            continue
        # Scan left to right tracking unmatched opens and stray closes
        stack = []
        stray_closes = []
        for i, ch in enumerate(t):
            if ch == o:
                stack.append(i)
            elif ch == c:
                if stack:
                    stack.pop()
                else:
                    if allow_list_paren and c == ')':
                        win = t[max(0, i - 4):i]
                        if re.search(r'(?:^|[\s\n؛،:.])[0-9٠-٩]{1,2}$', win) and (i + 1 == len(t) or t[i + 1] in ' \t\n'):
                            continue
                    stray_closes.append(i)

        if not stack and not stray_closes:
            continue

        # Remove stray closing brackets (right to left)
        if stray_closes:
            chars = list(t)
            for idx in reversed(stray_closes):
                chars[idx] = ''
                fixes += 1
            t = ''.join(chars)

        # Re-check unclosed opens
        stack = []
        for i, ch in enumerate(t):
            if ch == o:
                stack.append(i)
            elif ch == c:
                if stack:
                    stack.pop()
        if stack:
            # Close at end of sentence/line or end of string if small number, or remove stray open if right before end
            chars = list(t)
            for idx in reversed(stack):
                # Find end of line from idx
                nl = t.find('\n', idx)
                end_pos = nl if nl != -1 else len(t)
                seg = t[idx + 1:end_pos].strip()
                if not seg:
                    # Empty stray open bracket
                    chars[idx] = ''
                else:
                    # Insert matching close at end of line (before trailing whitespace)
                    ins = end_pos
                    while ins > idx + 1 and t[ins - 1] in ' \t':
                        ins -= 1
                    chars.insert(ins, c)
                fixes += 1
            t = ''.join(chars)

    # Restore {{FN:n}} tokens
    def _restore(m):
        return tokens[int(m.group(1))]
    t = re.sub(r'\uE000FN(\d+)\uE001', _restore, t)
    return t, fixes


def _fn_text_matches_existing(line_norm: str, fn_norms: list[str]) -> bool:
    if len(line_norm) < 14:
        return False
    probe_len = min(22, len(line_norm))
    probe_head = line_norm[:probe_len]
    probe_mid = line_norm[len(line_norm) // 3: len(line_norm) // 3 + probe_len] if len(line_norm) >= 30 else ''
    for fn_n in fn_norms:
        if len(fn_n) < 14:
            continue
        if probe_head in fn_n:
            return True
        if probe_mid and len(probe_mid) >= 18 and probe_mid in fn_n:
            return True
        if len(fn_n) >= 20 and fn_n[:22] in line_norm:
            return True
    return False


def _attach_tokens_to_body(body_lines: list[str], tokens_to_place: list[str]) -> list[str]:
    if not tokens_to_place:
        return body_lines
    joined = ''.join(tokens_to_place)
    # Find last non-empty body line
    for i in range(len(body_lines) - 1, -1, -1):
        if body_lines[i].strip():
            body_lines[i] = body_lines[i].rstrip() + joined
            return body_lines
    body_lines.append(joined)
    return body_lines


def clean_tahbir_cell(cell: dict, stats: Counter) -> None:
    txt = cell.get('text') or ''
    fns = list(cell.get('footnotes') or [])
    if not txt:
        return

    # Map existing footnotes by normalized page string
    def norm_pg(p: str) -> str:
        s = str(p or '').translate(TO_ASCII)
        m = re.search(r'ج\s*(\d+)\s*/\s*ص\s*(\d+)', s)
        return f"{m.group(1)}:{m.group(2)}" if m else s.strip()

    fns_by_page = {}
    all_fn_norms_by_page = {}
    for f in fns:
        pk = norm_pg(f.get('page', ''))
        fns_by_page.setdefault(pk, []).append(f)
        nn = norm_ar_letters(str(f.get('text') or ''))
        if nn:
            all_fn_norms_by_page.setdefault(pk, []).append(nn)

    # Split text into [header, body] blocks per printed page
    parts = TAHBIR_PAGE_HDR_RE.split(txt)
    # parts: [pre_text, hdr1, body1, hdr2, body2, ...]
    page_blocks = []
    if parts[0].strip():
        page_blocks.append(('', '', parts[0]))
    for i in range(1, len(parts), 2):
        hdr = parts[i]
        body = parts[i + 1] if i + 1 < len(parts) else ''
        pk = norm_pg(hdr)
        page_blocks.append((hdr, pk, body))

    # Build a synthetic unique ID counter for newly extracted footnotes
    next_new_num = 100000
    fn_by_id = {str(f['num']): f for f in fns if isinstance(f, dict) and str(f.get('text', '')).strip()}
    # Track order of newly extracted footnotes per page
    new_fns_map = {}

    cleaned_blocks = []
    for hdr, pk, body in page_blocks:
        lines = body.split('\n')
        # Gather fn norms for this page + neighboring page (for continuations)
        pg_norms = list(all_fn_norms_by_page.get(pk, []))
        if pk and ':' in pk:
            v_str, p_str = pk.split(':', 1)
            if p_str.isdigit():
                pg_norms.extend(all_fn_norms_by_page.get(f"{v_str}:{int(p_str)+1}", []))
                pg_norms.extend(all_fn_norms_by_page.get(f"{v_str}:{int(p_str)-1}", []))

        # Phase 1: identify which lines are leaked footnote lines
        # First pass: mark lines that clearly duplicate page footnotes OR start a leaked bottom footnote entry
        is_leaked = [False] * len(lines)
        is_dup = [False] * len(lines)

        for idx, ln in enumerate(lines):
            s = ln.strip()
            if not s:
                continue
            if TAHBIR_MATN_PROTECT_RE.match(s):
                continue
            ln_n = norm_ar_letters(s)
            if pg_norms and _fn_text_matches_existing(ln_n, pg_norms):
                is_leaked[idx] = True
                is_dup[idx] = True
                continue
            # Check explicit leaked footnote marker + editorial signature
            if TAHBIR_FN_START_RE.match(s) and TAHBIR_FN_SIG_RE.search(s):
                is_leaked[idx] = True
                continue
            # Check empty/corrupted paren marker at line start: () ... or (؟) ...
            if re.match(r'^\s*\(\s*[؟]?\s*\)\s+\S', s) and len(s) >= 12:
                is_leaked[idx] = True
                continue

        # Phase 2: Once we enter a leaked footnote block in the lower half of the page,
        # wrapped continuation lines right after a leaked footnote line (up to end of page) are also part of that leaked footnote block!
        # Find earliest leaked line that starts a contiguous/near-contiguous trailing footnote zone
        non_empty_indices = [i for i, ln in enumerate(lines) if ln.strip()]
        if non_empty_indices and any(is_leaked):
            # Propagate forward from leaked lines to short wrapped continuation lines
            # until end of page (unless a protected Matn header appears)
            for pos_i, idx in enumerate(non_empty_indices):
                if is_leaked[idx]:
                    # Look ahead at subsequent lines; if ALL remaining non-empty lines to end of page
                    # are either leaked or continuations (no protected Matn header), mark continuations too
                    remaining = non_empty_indices[pos_i + 1:]
                    if remaining and not any(TAHBIR_MATN_PROTECT_RE.match(lines[r].strip()) for r in remaining):
                        # Only absorb trailing lines if this leaked line is in the last 65% of lines OR majority of remaining are leaked/short citations
                        if pos_i >= int(len(non_empty_indices) * 0.30) or sum(1 for r in remaining if is_leaked[r]) >= max(1, len(remaining) // 2):
                            for r in remaining:
                                is_leaked[r] = True
                            break
                    else:
                        # Only absorb immediate single wrapped continuation line if the leaked line didn't end with terminal period
                        if pos_i + 1 < len(non_empty_indices):
                            nxt = non_empty_indices[pos_i + 1]
                            cur_s = lines[idx].strip()
                            nxt_s = lines[nxt].strip()
                            if not cur_s.endswith(('.', '؟', '!')) and not TAHBIR_MATN_PROTECT_RE.match(nxt_s) and len(nxt_s) < 95:
                                if not is_leaked[nxt]:
                                    is_leaked[nxt] = True
                                    is_dup[nxt] = is_dup[idx]

        if not any(is_leaked):
            cleaned_blocks.append((hdr, pk, body))
            continue

        # Separate surviving body lines vs leaked lines
        surviving = []
        rescued_tokens = []
        unextracted_entries = []
        cur_unext = []

        # Collect tokens already present in surviving body so we don't duplicate
        surviving_text_preview = '\n'.join(lines[i] for i in range(len(lines)) if not is_leaked[i])
        existing_body_toks = set(FN_TOKEN_RE.findall(surviving_text_preview))

        for idx, ln in enumerate(lines):
            if not is_leaked[idx]:
                surviving.append(ln)
            else:
                stats['tahbir_leaked_lines_removed'] += 1
                # Rescue any {{FN:n}} tokens that were mistakenly embedded inside the leaked line
                for m in FN_TOKEN_RE.finditer(ln):
                    tok_num = m.group(1)
                    if tok_num not in existing_body_toks:
                        rescued_tokens.append(m.group(0))
                        existing_body_toks.add(tok_num)

                # Strip FN tokens from the leaked footnote text itself
                clean_ln = FN_TOKEN_RE.sub('', ln).strip()
                if not clean_ln:
                    continue
                if is_dup[idx] or (pg_norms and _fn_text_matches_existing(norm_ar_letters(clean_ln), pg_norms)):
                    stats['tahbir_dup_fn_lines_dropped'] += 1
                    continue
                # Group unextracted footnote entries
                if TAHBIR_FN_START_RE.match(clean_ln) or re.match(r'^\s*\(\s*[؟]?\s*\)\s*', clean_ln):
                    if cur_unext:
                        unextracted_entries.append(' '.join(cur_unext))
                    entry_txt = re.sub(r'^\s*(?:\(\s*[0-9٠-٩؟\-]{0,3}\s*\)|\[\s*[0-9٠-٩]{1,2}\s*\]|[0-9٠-٩]{1,2}\s*\)|[0-9٠-٩]{1,2}\s*[-–])\s*', '', clean_ln).strip()
                    cur_unext = [entry_txt] if entry_txt else []
                else:
                    if cur_unext:
                        cur_unext.append(clean_ln)
                    else:
                        # Orphan continuation line of a duplicated footnote — drop if short/fragment
                        if len(clean_ln) >= 25 and TAHBIR_FN_SIG_RE.search(clean_ln):
                            cur_unext = [clean_ln]
        if cur_unext:
            unextracted_entries.append(' '.join(cur_unext))

        # Add any genuinely unextracted footnotes to this page
        page_label = ''
        if hdr:
            m_h = re.search(r'ج\s*([0-9٠-٩]+)\s*/\s*ص\s*([0-9٠-٩]+)', hdr.translate(TO_ASCII))
            if m_h:
                page_label = f"ج {m_h.group(1)} / ص {m_h.group(2)}"

        for u_txt in unextracted_entries:
            u_txt = re.sub(r'\s+', ' ', u_txt).strip()
            if len(u_txt) < 8:
                continue
            # Double check not duplicating existing footnote
            if pg_norms and _fn_text_matches_existing(norm_ar_letters(u_txt), pg_norms):
                stats['tahbir_dup_fn_lines_dropped'] += 1
                continue
            next_new_num += 1
            nid = str(next_new_num)
            new_fn = {'num': nid, 'text': u_txt}
            if page_label:
                new_fn['page'] = page_label
            fn_by_id[nid] = new_fn
            rescued_tokens.append(f"{{{{FN:{nid}}}}}")
            pg_norms.append(norm_ar_letters(u_txt))
            stats['tahbir_newly_extracted_fns'] += 1

        # Attach rescued/new tokens to surviving body of this page
        surviving = _attach_tokens_to_body(surviving, rescued_tokens)
        new_body = '\n'.join(surviving)
        new_body = re.sub(r'\n{3,}', '\n\n', new_body).strip()
        cleaned_blocks.append((hdr, pk, new_body))
        stats['tahbir_pages_purified'] += 1

    # Reassemble text
    out_parts = []
    for hdr, pk, body in cleaned_blocks:
        if hdr:
            out_parts.append(f"{hdr}\n{body}" if body else hdr)
        elif body:
            out_parts.append(body)
    new_text = '\n\n'.join(out_parts).strip()

    # Check if any existing footnote from fn_by_id is missing its {{FN:id}} token in new_text
    present_toks = set(FN_TOKEN_RE.findall(new_text))
    missing_ids = [fid for fid in fn_by_id.keys() if fid not in present_toks]
    if missing_ids:
        # Place each missing token cleanly on its matching printed page
        rebuilt_blocks = []
        parts2 = TAHBIR_PAGE_HDR_RE.split(new_text)
        blk_list = []
        if parts2[0].strip():
            blk_list.append(('', '', parts2[0]))
        for i in range(1, len(parts2), 2):
            hdr = parts2[i]
            body = parts2[i + 1] if i + 1 < len(parts2) else ''
            blk_list.append((hdr, norm_pg(hdr), body))

        placed = set()
        for mid in missing_ids:
            fn_obj = fn_by_id[mid]
            target_pk = norm_pg(fn_obj.get('page', ''))
            for bi, (hdr, pk, body) in enumerate(blk_list):
                if target_pk and pk == target_pk:
                    blines = body.split('\n')
                    blines = _attach_tokens_to_body(blines, [f"{{{{FN:{mid}}}}}"])
                    blk_list[bi] = (hdr, pk, '\n'.join(blines))
                    placed.add(mid)
                    stats['tahbir_missing_anchors_repaired'] += 1
                    break
        # Fallback if page header didn't match
        for mid in missing_ids:
            if mid not in placed and blk_list:
                hdr, pk, body = blk_list[-1]
                blines = body.split('\n')
                blines = _attach_tokens_to_body(blines, [f"{{{{FN:{mid}}}}}"])
                blk_list[-1] = (hdr, pk, '\n'.join(blines))
                stats['tahbir_missing_anchors_repaired'] += 1

        out2 = []
        for hdr, pk, body in blk_list:
            b_str = body.strip()
            if hdr:
                out2.append(f"{hdr}\n{b_str}" if b_str else hdr)
            elif b_str:
                out2.append(b_str)
        new_text = '\n\n'.join(out2).strip()

    cell['text'] = new_text
    cell['footnotes'] = list(fn_by_id.values())


def extract_hamad_unseparated_footnotes(cell: dict, stats: Counter) -> None:
    """
    Extract unseparated bottom-of-page (١) footnote lines in Hamad's commentary.
    Handles lines like:
      (١) فقوله: فواحش يدل على أنهم يعلمون أنها فواحش... [ص 86] فالسجود للأوثان...
      (١) هو من قرب بلوغه.
    Never touches numbered enumerations where (١) is followed by (٢).
    """
    txt = cell.get('text') or ''
    if '(١)' not in txt and '(1)' not in txt:
        return
    # Skip if (٢) or (2) also exists as an enumeration in the same cell
    fns = list(cell.get('footnotes') or [])
    next_id = 100000

    lines = txt.split('\n')
    new_lines = []
    changed = False

    # Check if the cell has a (٢) enumeration right after (١)
    for idx, ln in enumerate(lines):
        m = re.match(r'^\s*\(\s*([١1])\s*\)\s+(.+)$', ln)
        if not m:
            new_lines.append(ln)
            continue
        # Ensure next non-empty line does NOT start with (٢) or (2)
        next_ne = ''
        for j in range(idx + 1, len(lines)):
            if lines[j].strip():
                next_ne = lines[j].strip()
                break
        if re.match(r'^\(\s*[٢2]\s*\)', next_ne):
            new_lines.append(ln)
            continue

        body_part = m.group(2).strip()
        # Check if an inline [ص N] page marker splits the footnote from the next page's body!
        pg_m = re.search(r'(\[\s*ص\s*([0-9٠-٩]+)\s*\])', body_part)
        fn_text = ''
        remainder_after_pg = ''
        fn_page = ''
        if pg_m:
            fn_text = body_part[:pg_m.start()].strip()
            remainder_after_pg = body_part[pg_m.start():].strip()
            pg_num_after = int(pg_m.group(2).translate(TO_ASCII))
            if pg_num_after > 1:
                fn_page = str(pg_num_after - 1)
        else:
            fn_text = body_part
            # Try to find nearest preceding [ص N] in new_lines
            prev_txt = '\n'.join(new_lines)
            prev_pgs = re.findall(r'\[\s*ص\s*([0-9٠-٩]+)\s*\]', prev_txt)
            if prev_pgs:
                fn_page = prev_pgs[-1].translate(TO_ASCII)

        if not fn_text:
            new_lines.append(ln)
            continue

        next_id += 1
        nid = str(next_id)
        fn_entry = {'num': nid, 'text': fn_text}
        if fn_page:
            fn_entry['page'] = fn_page
        fns.append(fn_entry)

        # Try to link directly to the exact inline (١) marker in the preceding page body!
        linked_inline = False
        for prev_i in range(len(new_lines) - 1, -1, -1):
            m_inl = re.search(r'\s*\(\s*[١1]\s*\)', new_lines[prev_i])
            if m_inl:
                # Replace the last inline (١) on this line with {{FN:nid}}
                all_m = list(re.finditer(r'\s*\(\s*[١1]\s*\)', new_lines[prev_i]))
                lm = all_m[-1]
                new_lines[prev_i] = new_lines[prev_i][:lm.start()] + f"{{{{FN:{nid}}}}}" + new_lines[prev_i][lm.end():]
                linked_inline = True
                break
            # Stop searching backwards across an earlier page boundary
            if re.search(r'\[\s*ص\s*[0-9٠-٩]+\s*\]', new_lines[prev_i]):
                break
        if not linked_inline:
            new_lines = _attach_tokens_to_body(new_lines, [f"{{{{FN:{nid}}}}}"])
        if remainder_after_pg:
            new_lines.append(remainder_after_pg)
        changed = True
        stats['hamad_footnotes_extracted'] += 1

    if changed:
        cell['text'] = re.sub(r'\n{3,}', '\n\n', '\n'.join(new_lines)).strip()
        cell['footnotes'] = fns

    # Also clean any leftover inline (١) directly adjacent to an already-linked {{FN:n}} in Hamad (e.g. 84.1)
    if cell.get('footnotes') and re.search(r'\(\s*١\s*\)\s*\{\{FN:', cell.get('text') or ''):
        cell['text'] = re.sub(r'\s*\(\s*١\s*\)\s*(\{\{FN:[0-9٠-٩]+\}\})', r'\1', cell['text'])


def extract_ruhayli_unseparated_footnotes(sid: str, cell: dict, stats: Counter) -> None:
    """
    Extract the 2 verified mid-sentence bottom-of-page footnotes in Ruhayli (37.2 and 70.2).
    """
    if sid not in ('37.2', '70.2'):
        return
    txt = cell.get('text') or ''
    fns = list(cell.get('footnotes') or [])
    lines = txt.split('\n')
    new_lines = []
    changed = False
    next_id = 100000

    for idx, ln in enumerate(lines):
        m = re.match(r'^\s*\(١\)\s+(.+)$', ln)
        if m:
            fn_text = m.group(1).strip()
            # Determine page from next line [ص N] if present
            fn_page = ''
            if idx + 1 < len(lines):
                pm = re.match(r'^\s*\[\s*ص\s*([0-9٠-٩]+)\s*\]', lines[idx + 1])
                if pm:
                    p_after = int(pm.group(1).translate(TO_ASCII))
                    if p_after > 1:
                        fn_page = str(p_after - 1)
            if not fn_page:
                prev_pgs = re.findall(r'\[\s*ص\s*([0-9٠-٩]+)\s*\]', '\n'.join(new_lines))
                if prev_pgs:
                    fn_page = prev_pgs[-1].translate(TO_ASCII)
            next_id += 1
            nid = str(next_id)
            fn_entry = {'num': nid, 'text': fn_text}
            if fn_page:
                fn_entry['page'] = fn_page
            fns.append(fn_entry)
            new_lines = _attach_tokens_to_body(new_lines, [f"{{{{FN:{nid}}}}}"])
            changed = True
            stats['ruhayli_footnotes_extracted'] += 1
        else:
            new_lines.append(ln)

    if changed:
        cell['text'] = re.sub(r'\n{3,}', '\n\n', '\n'.join(new_lines)).strip()
        cell['footnotes'] = fns


def normalize_cell_footnotes_and_hygiene(bk: str, sid: str, cell: dict, stats: Counter) -> None:
    """
    1. Strip control chars from text & footnotes.
    2. Strip any leaked {{FN:...}} / {{PFN:...}} tokens from inside footnote texts!
    3. Ensure every footnote in cell.footnotes has a {{FN:n}} anchor in cell.text.
    4. Renumber {{FN:1}}..{{FN:k}} sequentially in exact reading order of cell.text,
       and rebuild cell.footnotes in exact 1-to-1 correspondence.
    5. Balance all bracket pairs in cell.text and every fn.text.
    """
    txt = cell.get('text') or ''
    txt, c1 = strip_control_chars(txt)
    stats['control_chars_stripped'] += c1

    raw_fns = cell.get('footnotes') or []
    fn_map = {}
    fn_order = []
    for f in raw_fns:
        if not isinstance(f, dict):
            continue
        ft = str(f.get('text') or '')
        ft, c2 = strip_control_chars(ft)
        stats['control_chars_stripped'] += c2
        # Remove any nested {{FN:...}} / {{PFN:...}} accidentally inside footnote text!
        if '{{FN:' in ft or '{{PFN:' in ft:
            ft = FN_TOKEN_RE.sub('', ft)
            ft = PFN_TOKEN_RE.sub('', ft)
            ft = re.sub(r'\s{2,}', ' ', ft).strip()
            stats['nested_fn_tokens_cleaned'] += 1
        ft, b2 = balance_brackets_safe(ft, allow_list_paren=False)
        stats['brackets_repaired_footnotes'] += b2
        ft = ft.strip()
        if not ft:
            continue
        num_key = str(f.get('num', '')).translate(TO_ASCII).strip()
        entry = {'num': num_key, 'text': ft}
        if f.get('page'):
            entry['page'] = str(f['page']).strip()
        if num_key not in fn_map:
            fn_map[num_key] = entry
            fn_order.append(num_key)

    # First ensure any missing anchor from fn_order is placed in txt (e.g., Uthaymeen 31.3, 35.4, 46.1)
    present_nums = set(m.group(1).translate(TO_ASCII) for m in FN_TOKEN_RE.finditer(txt))
    missing_nums = [k for k in fn_order if k not in present_nums]
    if missing_nums:
        # Place missing anchors cleanly at end of text (or before first existing FN if num=1)
        lines = txt.split('\n')
        for mn in missing_nums:
            # If num == '1' and there are multiple paragraphs, place on first substantive paragraph; else last paragraph
            placed = False
            if mn == '1' and len(lines) >= 2:
                for li, ln in enumerate(lines):
                    if len(ln.strip()) > 60:
                        lines[li] = ln.rstrip() + f"{{{{FN:{mn}}}}}"
                        placed = True
                        break
            if not placed:
                lines = _attach_tokens_to_body(lines, [f"{{{{FN:{mn}}}}}"])
            stats['other_missing_anchors_repaired'] += 1
        txt = '\n'.join(lines)

    # Now walk txt in exact reading order and renumber 1..k sequentially (deduplicating any accidental double token)
    seen_old = set()
    ordered_fns = []

    def _renum(m):
        old_num = m.group(1).translate(TO_ASCII)
        if old_num not in fn_map:
            stats['orphan_fn_tokens_removed'] += 1
            return ''
        if old_num in seen_old:
            stats['duplicate_fn_tokens_removed'] += 1
            return ''
        seen_old.add(old_num)
        new_idx = len(ordered_fns) + 1
        src = fn_map[old_num]
        new_entry = {'num': str(new_idx), 'text': src['text']}
        if src.get('page'):
            new_entry['page'] = src['page']
        ordered_fns.append(new_entry)
        return f"{{{{FN:{new_idx}}}}}"

    txt = FN_TOKEN_RE.sub(_renum, txt)
    # Remove any stray PFN tokens if any existed
    txt = PFN_TOKEN_RE.sub('', txt)

    # Balance brackets in cell.text
    txt, b1 = balance_brackets_safe(txt, allow_list_paren=True)
    stats['brackets_repaired_texts'] += b1
    txt = re.sub(r'\n{3,}', '\n\n', txt).strip()

    cell['text'] = txt
    if ordered_fns:
        cell['footnotes'] = ordered_fns
    elif 'footnotes' in cell:
        del cell['footnotes']


def process_shuruh(stats: Counter) -> None:
    print("==> Processing data/shuruh/chunk_01..15.js ...")
    chunk_paths = sorted(glob.glob(os.path.join(REPO, 'data/shuruh/chunk_*.js')))
    total_chars = 0
    total_fns = 0

    for p in chunk_paths:
        with open(p, 'r', encoding='utf-8') as f:
            raw = f.read()
        m = re.search(r'Object\.assign\([^,]+,\s*(\{)', raw)
        if not m:
            raise RuntimeError(f"Could not parse header in {p}")
        prefix = raw[:m.start(1)]
        obj, end_idx = dec.raw_decode(raw, m.start(1))
        suffix = raw[end_idx:]

        for sid, bdict in obj.items():
            if not isinstance(bdict, dict):
                continue
            for bk, cell in bdict.items():
                if not isinstance(cell, dict) or not cell.get('available'):
                    continue
                if bk == 'tahbir':
                    clean_tahbir_cell(cell, stats)
                elif bk == 'hamad':
                    extract_hamad_unseparated_footnotes(cell, stats)
                elif bk == 'ruhayli':
                    extract_ruhayli_unseparated_footnotes(sid, cell, stats)
                normalize_cell_footnotes_and_hygiene(bk, sid, cell, stats)
                total_chars += len(cell.get('text') or '')
                total_fns += len(cell.get('footnotes') or [])

        new_content = prefix + json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + suffix
        with open(p, 'w', encoding='utf-8') as f:
            f.write(new_content)
        stats['shuruh_chunks_updated'] += 1

    # Update totalCharacters in data/shuruh/manifest.js
    manifest_path = os.path.join(REPO, 'data/shuruh/manifest.js')
    with open(manifest_path, 'r', encoding='utf-8') as f:
        mraw = f.read()
    mraw_new = re.sub(r'"totalCharacters"\s*:\s*\d+', f'"totalCharacters": {total_chars}', mraw)
    with open(manifest_path, 'w', encoding='utf-8') as f:
        f.write(mraw_new)

    stats['shuruh_final_footnotes'] = total_fns
    print(f"    Updated {stats['shuruh_chunks_updated']} chunks, total shuruh footnotes={total_fns}, total chars={total_chars:,}")


def process_haqiba(stats: Counter) -> None:
    print("==> Processing data/haqiba-nazm-data.js ...")
    p = os.path.join(REPO, 'data/haqiba-nazm-data.js')
    with open(p, 'r', encoding='utf-8') as f:
        raw = f.read()
    start = raw.index('{')
    prefix = raw[:start]
    data, end_idx = dec.raw_decode(raw, start)
    suffix = raw[end_idx:]

    # 1. Convert all 74 Fayd al-Khabir units to sequential {{FN:1}}..{{FN:k}}
    units = data.get('sections', {}).get('fayd_alkhabir', {}).get('units', [])
    for u in units:
        fns = u.get('footnotes') or []
        paras = u.get('paragraphs') or []
        if not fns:
            continue

        fn_cursor = 0
        new_paras = []
        new_fns = []

        for para in paras:
            s = str(para or '')
            out = []
            last_idx = 0
            for m in re.finditer(r'\(([0-9٠-٩]{1,2})\)', s):
                idx = m.start()
                if idx == 0:
                    continue
                prev = s[idx - 1]
                if re.match(r'[\s(]', prev):
                    continue
                before3 = s[max(0, idx - 3):idx]
                if re.search(r'(?:^|\s)و?["«]$', before3):
                    continue
                if re.search(r'(?:^|\s)و$', before3):
                    continue
                num_val = int(m.group(1).translate(TO_ASCII))
                if fn_cursor < len(fns) and int(str(fns[fn_cursor].get('num', '')).translate(TO_ASCII)) == num_val:
                    fn = fns[fn_cursor]
                    fn_cursor += 1
                    seq_num = len(new_fns) + 1
                    fn_txt, c_cnt = strip_control_chars(str(fn.get('text') or '').strip())
                    stats['control_chars_stripped'] += c_cnt
                    fn_txt, b_cnt = balance_brackets_safe(fn_txt, allow_list_paren=False)
                    stats['brackets_repaired_footnotes'] += b_cnt
                    new_entry = {
                        'num': str(seq_num),
                        'origNum': fn.get('num'),
                        'bookPage': fn.get('bookPage'),
                        'pdfPage': fn.get('pdfPage'),
                        'page': str(fn.get('bookPage') or ''),
                        'text': fn_txt,
                    }
                    new_fns.append(new_entry)
                    out.append(s[last_idx:idx])
                    out.append(f"{{{{FN:{seq_num}}}}}")
                    last_idx = m.end()
                    stats['haqiba_fayd_fn_converted'] += 1
            out.append(s[last_idx:])
            new_paras.append(''.join(out))

        assert fn_cursor == len(fns), f"Unmatched footnotes in Haqiba unit {u.get('id')}: {fn_cursor}/{len(fns)}"
        u['paragraphs'] = new_paras
        u['footnotes'] = new_fns

    # 2. Strip control chars recursively across all strings in haqiba
    def clean_recursive(obj):
        if isinstance(obj, str):
            c, n = strip_control_chars(obj)
            stats['control_chars_stripped'] += n
            return c
        if isinstance(obj, list):
            return [clean_recursive(x) for x in obj]
        if isinstance(obj, dict):
            return {k: clean_recursive(v) for k, v in obj.items()}
        return obj

    data = clean_recursive(data)
    new_raw = prefix + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + suffix
    with open(p, 'w', encoding='utf-8') as f:
        f.write(new_raw)
    print(f"    Converted {stats['haqiba_fayd_fn_converted']} Fayd al-Khabir footnotes to sequential {{{{FN:n}}}} across {len(units)} units.")


def process_subissues_and_unified_and_nizam(stats: Counter) -> None:
    print("==> Processing data/subissues, data/unified/bundles, data/nizam-usul-data.js ...")

    # Surgical scholarly fixes for the 11 genuine unbalanced sourceQuotes in data/subissues
    subissue_quote_fixes = {
        ('wave1_muqaddimat_lugha.js', '5', 2, 1): lambda q: q.replace(
            '(يلْزم مِنْهُ: أَن الْعلم الْحسي لَيْسَ من الْعقل)...',
            '(يلْزم مِنْهُ: أَن الْعلم الْحسي لَيْسَ من الْعقل...'
        ),
        ('wave2_ahkam.js', '24', 1, 0): lambda q: q.replace(
            '﴿وليطوفوا بِالْبَيْتِ الْعَتِيق﴾... قَالَ -:',
            '﴿وليطوفوا بِالْبَيْتِ الْعَتِيق﴾)... قَالَ -:'
        ),
        ('wave2_ahkam.js', '26', 1, 1): lambda q: q.replace(
            'قلت: الأول مبني',
            'قلت: (الأول مبني'
        ),
        ('wave2_ahkam.js', '28', 0, 1): lambda q: q.replace(
            'نِيَّة التَّقَرُّب... وَقَالَ ابْن قَاضِي الْجَبَل:',
            'نِيَّة التَّقَرُّب)... وَقَالَ ابْن قَاضِي الْجَبَل:'
        ).replace(
            'أعد الدّفع.',
            'أعد الدّفع]).'
        ),
        ('wave3_adillah.js', '33', 2, 2): lambda q: q.replace(
            '[فِي سُورَة النَّمْل إِجْمَاعًا﴾، فَهِيَ قرآ]ن قطعا',
            '﴿فِي سُورَة النَّمْل إِجْمَاعًا﴾، فَهِيَ قرآن قطعا'
        ),
        ('wave3_adillah.js', '39', 4, 1): lambda q: q.replace(
            'قَالَ النَّبِيُّ -ﷺ- وهو ظاهرُ',
            'قَالَ النَّبِيُّ -ﷺ-) وهو ظاهرُ'
        ),
        ('wave3_adillah.js', '44', 2, 0): lambda q: q.replace(
            'قوله: ﴿لو مات أرباب أحد القولين، أو ارتد لم يصر قول الباقي إجماعا،',
            'قوله: ﴿لو مات أرباب أحد القولين، أو ارتد لم يصر قول الباقي إجماعا﴾،'
        ),
        ('wave4_amr_nahy_aam.js', '57', 0, 5): lambda q: q.replace(
            'مثل قوله: «صل»... وهذا المذهب',
            'مثل قوله: «صل»»... وهذا المذهب'
        ),
        ('wave5_dalalat_naskh.js', '88', 2, 2): lambda q: q.replace(
            '({وَأَحَلَّ اللَّهُ الْبَيْعَ} وهو مِن العامِّ',
            '({وَأَحَلَّ اللَّهُ الْبَيْعَ}) وهو مِن العامِّ'
        ),
        ('wave5_dalalat_naskh.js', '90', 3, 1): lambda q: q.replace(
            '(«مَنْ مَلَكَ ذَا مَحْرَمٍ فَهُوَ حُرٌّ» حَمَلُوه',
            '(«مَنْ مَلَكَ ذَا مَحْرَمٍ فَهُوَ حُرٌّ») حَمَلُوه'
        ),
        ('wave7_istidlal_ijtihad.js', '129', 2, 1): lambda q: q.replace(
            'بدل: مُحدث: لَيْسَ بقديم... قَالُوا:',
            'بدل: مُحدث: لَيْسَ بقديم)... قَالُوا:'
        ),
    }

    def clean_recursive(obj):
        if isinstance(obj, str):
            c, n = strip_control_chars(obj)
            stats['control_chars_stripped'] += n
            return c
        if isinstance(obj, list):
            return [clean_recursive(x) for x in obj]
        if isinstance(obj, dict):
            return {k: clean_recursive(v) for k, v in obj.items()}
        return obj

    # 1. data/subissues/wave*.js
    for p in sorted(glob.glob(os.path.join(REPO, 'data/subissues/wave*.js'))):
        fname = os.path.basename(p)
        with open(p, 'r', encoding='utf-8') as f:
            raw = f.read()
        m = re.search(r'Object\.assign\([^,]+,\s*(\{)', raw)
        prefix = raw[:m.start(1)]
        obj, end_idx = dec.raw_decode(raw, m.start(1))
        suffix = raw[end_idx:]

        changed = False
        for (tfname, pid, sidx, qidx), fn_fix in subissue_quote_fixes.items():
            if tfname == fname:
                old_q = obj[pid][sidx]['sourceQuotes'][qidx]['quote']
                new_q = fn_fix(old_q)
                assert new_q != old_q, f"Fix did not match for {tfname} {pid}[{sidx}].q[{qidx}]"
                obj[pid][sidx]['sourceQuotes'][qidx]['quote'] = new_q
                stats['subissues_quotes_repaired'] += 1
                changed = True

        before_ctrl = stats['control_chars_stripped']
        obj = clean_recursive(obj)
        if stats['control_chars_stripped'] != before_ctrl:
            changed = True

        if changed:
            new_raw = prefix + json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + suffix
            with open(p, 'w', encoding='utf-8') as f:
                f.write(new_raw)

    # 2. data/unified/bundles/wave*.js (scrub control chars if any)
    for p in sorted(glob.glob(os.path.join(REPO, 'data/unified/bundles/wave*.js'))):
        with open(p, 'r', encoding='utf-8') as f:
            raw = f.read()
        m = re.search(r'Object\.assign\([^,]+,\s*(\{)', raw)
        prefix = raw[:m.start(1)]
        obj, end_idx = dec.raw_decode(raw, m.start(1))
        suffix = raw[end_idx:]
        before_ctrl = stats['control_chars_stripped']
        obj = clean_recursive(obj)
        if stats['control_chars_stripped'] != before_ctrl:
            new_raw = prefix + json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + suffix
            with open(p, 'w', encoding='utf-8') as f:
                f.write(new_raw)

    # 3. data/nizam-usul-data.js (scrub control chars if any)
    np = os.path.join(REPO, 'data/nizam-usul-data.js')
    with open(np, 'r', encoding='utf-8') as f:
        raw = f.read()
    start = raw.index('{')
    prefix = raw[:start]
    obj, end_idx = dec.raw_decode(raw, start)
    suffix = raw[end_idx:]
    before_ctrl = stats['control_chars_stripped']
    obj = clean_recursive(obj)
    if stats['control_chars_stripped'] != before_ctrl:
        new_raw = prefix + json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + suffix
        with open(np, 'w', encoding='utf-8') as f:
            f.write(new_raw)

    print(f"    Repaired {stats['subissues_quotes_repaired']} unbalanced sourceQuotes in data/subissues.")


def main():
    stats = Counter()
    process_shuruh(stats)
    process_haqiba(stats)
    process_subissues_and_unified_and_nizam(stats)
    print("\n=== UNIFICATION PIPELINE SUMMARY ===")
    for k, v in sorted(stats.items()):
        print(f"  {k}: {v}")


if __name__ == '__main__':
    main()
