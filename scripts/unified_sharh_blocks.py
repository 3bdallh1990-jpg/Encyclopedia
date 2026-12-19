#!/usr/bin/env python3
"""
Shared Verbatim Block & Inline Structural Parser for «الشرح الموحد»
used by both `generate_docx_subissues.py` (Word .docx) and `generate_pdf_subissues.py` (PDF .pdf).

Decomposes `\n`-paragraphized Unified Commentary text into structured blocks:
  - 'enum'     : separated enumeration item (`badge` + `runs`)
  - 'heading'  : extracted embedded sub-heading (`runs`)
  - 'citation' : standalone Quranic verse, Prophetic Hadith, or Maxim/Quote block (`cite_type` + `runs`)
  - 'para'     : standard paragraph (`runs`)

Every block's `runs` is a list of `(run_kind, text)` pairs whose exact concatenation
reconstructs the source line 100% character-for-character without altering a single letter,
diacritic, bracket, or punctuation mark.
"""

import re

DIAC_RX = re.compile(r'[\u064B-\u065F\u0670\u0640]')

INLINE_TOKEN_RX = re.compile(
    r'(\{\{FN:[0-9٠-٩]+\}\}|﴿[^﴾]{1,1200}﴾|«[^»]{1,900}»)'
)
AYAH_REF_AFTER_RX = re.compile(r'^(\s*)(\[[^\[\]]{2,48}\])')

HADITH_CUE_PLAIN_RX = re.compile(
    r'(?:ﷺ|صلى\s+الله\s+عليه\s+وسلم|النبي|رسول\s+الله|حديث|خبر|أثر|في\s+الصحيحين|في\s+مسلم|في\s+البخاري|رواه|أخرجه|مرفوعا|برواياته)\s*[:،]?\s*$'
)
QUOTE_CUE_PLAIN_RX = re.compile(
    r'(?:قاعد[ةه]|القاعد[ةه]|ضابط|الضابط|لقولهم|كقولهم|قولهم|قول\s+العرب|كلام\s+العرب|قول\s+الشاعر|الشاعر|المثل|بنص|قال\s+(?:الإمام|أحمد|المجد|ابن|شيخ|القاضي|أبو|الشافعي|مالك))\b[^.؛]{0,30}$'
)

ENUM_PAREN_NUM_RX = re.compile(
    r'^((?:(?:أ[\u064B-\u065F]*و|ث[\u064B-\u065F]*م[\u064B-\u065F]*|و[\u064B-\u065F]*)\s*)?\([0-9٠-٩]{1,2}\))\s+([\s\S]+)$'
)
ENUM_DASH_NUM_RX = re.compile(r'^([0-9٠-٩]{1,2}\s*[-–)])\s+([\s\S]+)$')
ENUM_ALPHA_RX = re.compile(r'^((?:و[\u064B-\u065F]*\s*)?(?:\([أابجدهوز]\)|[أابجدهوز]\s*[-–)]))\s+([\s\S]+)$')
CATALOG_LINE_RX = re.compile(r'^((?:[^:،؛.()«»﴿﴾\[\]]|\([^()]{1,25}\)){2,34}:)\s+([\s\S]+)$')

ENUM_PLAIN_PREFIX_RX = re.compile(
    r'^('
    r'و?(?:أولا|ثانيا|ثالثا|رابعا|خامسا|سادسا|سابعا|ثامنا|تاسعا|عاشرا)\s*:'
    r'|و?(?:الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|الأولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة|السابعة|الثامنة|التاسعة|العاشرة|أولهما|ثانيهما|ثالثهما|أولها|ثانيها|ثالثها|رابعها|خامسها|أحدهما|إحداهما|إحداها|ثانيتها|ثالثتها|والأخرى|والآخر)\s*:?'
    r'|(?:و?(?:في\s+)?)?(?:الوجه|الدليل|الاعتراض|الجواب|الرد|المسلك|الطريق|المأخذ|القول|المذهب|الرواية|القسم|النوع|الصورة|الحال|الحالة|المرتبة|المقام|المسألة|الفرع|الشرط|القيد|الأمر|البحث|الركن|الضابط|القاعدة|الفائدة|التنبيه|المانع|الفرق|الموطن|الموضع|الجهة|المرتكز)\s+(?:الأول|الأولى|الثاني|الثانية|الثالث|الثالثة|الرابع|الرابعة|الخامس|الخامسة|السادس|السادسة)\s*:?'
    r')\s+([\s\S]+)$'
)
ENUM_ELLIPTICAL_PLAIN_RX = re.compile(
    r'^(وفي\s+(?:الثاني|الثانية|الثالث|الثالثة|الرابع|الرابعة|الخامس|الخامسة|السادس|السادسة)\s*:?)\s+([\s\S]+)$'
)

PIVOT_LEAD_PLAIN_RX = re.compile(
    r'^('
    r'(?:وأجيب|أجيب|وأجاب|أجاب)(?:\s+(?:عن\s+(?:ذلك|الأول|الثاني|الثالث|هذا|هذه\s+الاعتراضات)|بوجهين|بجوابين|بثلاثة\s+أوجه|بأن))?\s*:?'
    r'|(?:ويجاب|ويجيب|والجواب|فالجواب)(?:\s+عن\s+(?:ذلك|هذا|الاعتراض))?\s*:?'
    r'|(?:واعترض|اعترض|كما\s+اعترض)(?:\s+(?:المخالفون|المانعون|عليه|بأن))?\s*:?'
    r'|(?:ورد|ويرد|ونوقش|وتعقب)(?:\s+(?:عليه|بأن))?\s*:?'
    r'|(?:فإن\s+قيل|وإن\s+قيل|قلنا|فقلنا)\s*:?'
    r'|وعليه،?'
    r'|وبناء\s+(?:على\s+ذلك|عليه)،?'
    r'|وإنما\s+(?:يقع|وقع|جرى)\s+(?:الخلاف|النزاع|التنازع)(?:\s+(?:الحقيقي|الأصولي))?'
    r'|(?:ومحل|وتحرير\s+محل)\s+(?:النزاع|الخلاف|النظر)\s*:?'
    r'|(?:تنبيه|فائدة|فرع|تتمة|ضابط|قاعدة|خلاصة|والحاصل|وحاصل\s+المسألة)\s*:?'
    r'|(?:كما\s+ينبه(?:\s+اصطلاحا)?|وينبه\s+إلى|مع\s+التنبيه|ومع\s+التنبيه)'
    r')\s+([\s\S]+)$'
)

EXPO_LEAD_PLAIN_RX = re.compile(
    r'^('
    r'تحرير\s+(?:المسألة|محل\s+النزاع)\s*:'
    r'|القول\s+(?:الراجح|المعتمد|المختار)\s*:'
    r'|المعتمد\s+في\s+(?:المذهب(?:\s+الحنبلي)?|المتن)\s*:?'
    r'|وجه\s+الدلالة\s*:'
    r'|الجواب\s+عن\s+الاعتراض\s*:'
    r'|(?:ولغة|وشرعا|واصطلاحا|وفي\s+اللغة|وفي\s+الاصطلاح|وفي\s+الشرع)\s*:'
    r'|(?:وقوله|فقوله|وقول\s+المصنف|أما\s+قوله|وأما\s+قوله)(?:\s*:)?'
    r'|وعن\s+(?:الإمام\s+)?أحمد\s+رواية(?:\s+ثانية|\s+ثالثة|\s+أخرى)?'
    r')\s+([\s\S]+)$'
)

INLINE_KEY_RX = re.compile(
    r'(^|[\s.،؛:؟!])((?:والجواب|فالجواب|فإن\s+قيل|قلنا|ووجه\s+الدلالة|وجه\s+الدلالة|والمراد|ومعناه|وحاصله|تنبيه|فائدة)\s*:)'
)


def strip_diac(s: str) -> str:
    return DIAC_RX.sub('', str(s or ''))


def build_plain_map(s: str) -> tuple[str, list[int]]:
    chars = []
    idx_map = []
    for i, ch in enumerate(s):
        if DIAC_RX.match(ch):
            continue
        chars.append(ch)
        idx_map.append(i)
    idx_map.append(len(s))
    return ''.join(chars), idx_map


def match_plain_prefix(line: str, plain_rx: re.Pattern) -> tuple[str, str, str] | None:
    """
    Match `plain_rx` against diacritic-stripped `line` and return `(prefix, sep_ws, rest)`
    slicing `line` at exact original indices so `prefix + sep_ws + rest == line`.
    """
    plain, idx_map = build_plain_map(line)
    m = plain_rx.match(plain)
    if not m:
        return None
    plen = len(m.group(1))
    if plen == 0:
        return None
    last_base = idx_map[plen - 1]
    exact_end = last_base + 1
    while exact_end < len(line) and DIAC_RX.match(line[exact_end]):
        exact_end += 1
    rest_start = exact_end
    while rest_start < len(line) and line[rest_start].isspace():
        rest_start += 1
    if rest_start <= exact_end or rest_start >= len(line):
        return None
    return line[:exact_end], line[exact_end:rest_start], line[rest_start:]


def _parse_prose_inline_keys(prose: str) -> list[tuple[str, str]]:
    if not prose:
        return []
    runs = []
    last = 0
    for m in INLINE_KEY_RX.finditer(prose):
        bound = m.group(1) or ''
        key_txt = m.group(2) or ''
        if m.start() > last:
            runs.append(('plain', prose[last:m.start()]))
        if bound:
            runs.append(('plain', bound))
        is_piv = bool(re.match(r'^(?:والجواب|فالجواب|فإن|قلنا|تنبيه|فائدة)', strip_diac(key_txt)))
        runs.append(('inline_pivot' if is_piv else 'inline_expo', key_txt))
        last = m.end()
    if last < len(prose):
        runs.append(('plain', prose[last:]))
    return runs


def parse_inline_runs(line: str, allow_lead: bool = True, field_kind: str = 'general') -> list[tuple[str, str]]:
    runs: list[tuple[str, str]] = []
    rest = line
    lead_consumed_len = 0

    if allow_lead:
        pm = match_plain_prefix(rest, PIVOT_LEAD_PLAIN_RX)
        if pm:
            runs.append(('lead_pivot', pm[0]))
            runs.append(('plain', pm[1]))
            lead_consumed_len = len(pm[0]) + len(pm[1])
            rest = pm[2]
        else:
            em = match_plain_prefix(rest, EXPO_LEAD_PLAIN_RX)
            if em:
                runs.append(('lead_expo', em[0]))
                runs.append(('plain', em[1]))
                lead_consumed_len = len(em[0]) + len(em[1])
                rest = em[2]
            else:
                gm = re.match(r'^([^:،؛.()«»﴿﴾\[\]]{2,34}:)(\s+)([\s\S]+)$', rest)
                if gm and not re.match(r'^و?(?:قوله|قول|قال|لقوله|كقوله)\b', strip_diac(gm.group(1))):
                    runs.append(('lead_expo', gm.group(1)))
                    runs.append(('plain', gm.group(2)))
                    lead_consumed_len = len(gm.group(1)) + len(gm.group(2))
                    rest = gm.group(3)

    segments = INLINE_TOKEN_RX.split(rest)
    prev_was_ayah = False
    prev_quote_kind = ''

    for idx, seg in enumerate(segments):
        if not seg:
            continue
        if idx % 2 == 0:
            prose = seg
            if prev_was_ayah:
                rm = AYAH_REF_AFTER_RX.match(prose)
                if rm:
                    if rm.group(1):
                        runs.append(('plain', rm.group(1)))
                    runs.append(('ayah_ref', rm.group(2)))
                    prose = prose[rm.end():]
                if not re.match(r'^[\s،,و]*$', prose):
                    prev_was_ayah = False
            if not re.match(r'^[\s،,و]*$', prose):
                prev_quote_kind = ''
            runs.extend(_parse_prose_inline_keys(prose))
            continue

        # Odd index: atomic token
        if seg.startswith('{{FN:') and seg.endswith('}}'):
            runs.append(('fn_token', seg))
            continue

        if seg.startswith('﴿') and seg.endswith('﴾'):
            prev_was_ayah = True
            prev_quote_kind = 'ayah'
            runs.append(('ayah', seg))
            continue

        if seg.startswith('«') and seg.endswith('»'):
            prev_was_ayah = False
            if not re.search(r'[\u0621-\u064A]', seg):
                runs.append(('plain', seg))
                continue
            before_raw = (line[:lead_consumed_len] if lead_consumed_len else '') + ''.join(segments[max(0, idx - 3):idx])
            before_ctx = strip_diac(before_raw)[-65:]
            if HADITH_CUE_PLAIN_RX.search(before_ctx) or (
                prev_quote_kind == 'hadith' and re.match(r'^[\s،,و]*$', segments[idx - 1] if idx > 0 else '')
            ):
                runs.append(('hadith', seg))
                prev_quote_kind = 'hadith'
            elif '*' in seg or QUOTE_CUE_PLAIN_RX.search(before_ctx) or (field_kind != 'fakk' and len(seg) >= 52):
                runs.append(('quote', seg))
                prev_quote_kind = 'quote'
            else:
                runs.append(('matn', seg))
                prev_quote_kind = 'matn'
            continue

        runs.append(('plain', seg))

    return runs


def _match_enum_line(line: str, total_lines: int, is_catalog: bool, has_named_first: bool) -> tuple[str, str, str] | None:
    for rx in (ENUM_PAREN_NUM_RX, ENUM_DASH_NUM_RX, ENUM_ALPHA_RX):
        m = rx.match(line)
        if m:
            badge = m.group(1)
            rest = m.group(2)
            sep = line[len(badge):len(line) - len(rest)]
            return badge, sep, rest

    if total_lines >= 2:
        pm = match_plain_prefix(line, ENUM_PLAIN_PREFIX_RX)
        if pm:
            return pm
        if has_named_first:
            em = match_plain_prefix(line, ENUM_ELLIPTICAL_PLAIN_RX)
            if em:
                return em

    if is_catalog:
        cm = CATALOG_LINE_RX.match(line)
        if cm:
            badge = cm.group(1)
            rest = cm.group(2)
            sep = line[len(badge):len(line) - len(rest)]
            return badge, sep, rest

    return None


def _classify_citation_block(line: str, prev_line: str) -> str:
    plain = strip_diac(line).strip()
    prev_plain = strip_diac(prev_line).strip() if prev_line else ''

    ayah_chars = sum(len(x) for x in re.findall(r'﴿[^﴾]+﴾', line)) + sum(
        len(x) for x in re.findall(r'\[[^\[\]]{2,45}\]', line)
    )
    guil_chars = sum(len(x) for x in re.findall(r'«[^»]+»', line))

    if (
        (line.startswith('﴿') or re.match(r'^و?(?:قوله|لقوله|بقوله|قال(?:\s+الله)?)\s+تعالى\b', plain))
        and ayah_chars > 0
        and ((ayah_chars + guil_chars) / max(1, len(line))) >= 0.42
    ):
        return 'ayah'

    if guil_chars > 0 and ((guil_chars + ayah_chars) / max(1, len(line))) >= 0.45:
        if (line.startswith('«') and HADITH_CUE_PLAIN_RX.search(prev_plain)) or re.match(
            r'^(?:و?(?:قوله|لقوله|بقوله|قال)\s*(?:النبي\s*|رسول\s+الله\s*)?(?:ﷺ|صلى\s+الله\s+عليه\s+وسلم)|حديث\b|أثر\b)',
            plain,
        ):
            return 'hadith'
        if line.startswith('«') and prev_plain.endswith(':') and QUOTE_CUE_PLAIN_RX.search(prev_plain):
            return 'quote'

    return ''


def parse_sharh_blocks(raw_text: str, field_kind: str = 'general') -> list[dict]:
    s = str(raw_text or '').strip()
    if not s:
        return []
    lines = [ln.strip() for ln in re.split(r'\n+', s) if ln.strip()]
    if not lines:
        return []

    catalog_cnt = 0
    for ln in lines:
        cm = CATALOG_LINE_RX.match(ln)
        if cm and not re.match(r'^و?(?:قوله|قول|قال|لقوله|كقوله)\b', strip_diac(cm.group(1))):
            catalog_cnt += 1
    is_catalog = len(lines) >= 3 and catalog_cnt >= 3
    has_named_first = any(re.match(r'^في\s+\S+\s+(?:الأول|الأولى)\b', strip_diac(ln)) for ln in lines)

    blocks = []
    reconstructed_lines = []

    for idx, line in enumerate(lines):
        prev_line = lines[idx - 1] if idx > 0 else ''

        enum_m = _match_enum_line(line, len(lines), is_catalog, has_named_first)
        if enum_m:
            badge, sep, rest = enum_m
            body_runs = parse_inline_runs(rest, allow_lead=True, field_kind=field_kind)
            blocks.append({
                'kind': 'enum',
                'badge': badge,
                'sep': sep or ' ',
                'runs': body_runs,
            })
            reconstructed_lines.append(badge + (sep or ' ') + ''.join(t for _, t in body_runs))
            continue

        if idx + 1 < len(lines) and line.endswith(':') and len(line) <= 135 and '.' not in line[:-1]:
            h_runs = parse_inline_runs(line, allow_lead=False, field_kind=field_kind)
            blocks.append({'kind': 'heading', 'runs': h_runs})
            reconstructed_lines.append(''.join(t for _, t in h_runs))
            continue

        cit_type = _classify_citation_block(line, prev_line)
        if cit_type:
            c_runs = parse_inline_runs(line, allow_lead=True, field_kind=field_kind)
            blocks.append({'kind': 'citation', 'cite_type': cit_type, 'runs': c_runs})
            reconstructed_lines.append(''.join(t for _, t in c_runs))
            continue

        p_runs = parse_inline_runs(line, allow_lead=True, field_kind=field_kind)
        blocks.append({'kind': 'para', 'runs': p_runs})
        reconstructed_lines.append(''.join(t for _, t in p_runs))

    norm_in = re.sub(r'\s+', ' ', s).strip()
    norm_out = re.sub(r'\s+', ' ', ' '.join(reconstructed_lines)).strip()
    if norm_in != norm_out:
        raise AssertionError(f"Block parser verbatim mismatch in {field_kind}!\nIN : {norm_in}\nOUT: {norm_out}")

    return blocks
