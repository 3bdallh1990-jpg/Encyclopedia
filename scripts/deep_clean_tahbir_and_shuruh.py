#!/usr/bin/env python3
"""
Deep Precision Cleaner for Al-Tahbir Sharh Al-Tahrir & All 9 Commentaries in data/shuruh/chunk_01..15.js.

Fixes ALL remaining OCR numbers, leaked/bidi-reversed footnotes, manuscript margin folio fragments,
and broken/reversed/unclosed parentheses & brackets in BOTH main texts AND separated footnotes:

1. Leaked & bidi-reversed footnote lines in tahbir.text (including full-page continuation footnotes
   like [ج1 / ص 34], bidi-flipped ".١77ص( : ينظر: ... )١", bare-digit "١ في «الأصل»: ...",
   and inline-glued "١( انظر: ..."). Deduplicates against existing page footnotes or extracts
   genuinely missing footnotes into cell.footnotes with page citations.
2. Stray OCR superscript footnote digits & garbage clusters in tahbir.text (and uthaymeen/ruhayli):
   e.g. "20 9", "*2", "”27", "وقال220:", "(فصل290 00)", "الباقلاني20,", "0(", '("', ")(",
   "()", "(؟)", "[]", "[0]", "22 2 1ه 20 0", mid-sentence manuscript folio marks ("1/151",
   "ب/104/", "/ ١١/ب"), while strictly preserving:
   - Printed page headers: [ج1 / ص 33], [ص 86]
   - Unified footnote tokens: {{FN:n}}
   - Quranic verse citations: [البقرة: 282] (and repairing broken [التوبة:،]١17 -> [التوبة: 117])
   - Hijri/Gregorian years: 458هـ, سنة 241, عام 458
3. Broken, reversed, and unclosed parentheses/brackets in BOTH tahbir.text AND all 25,000+ footnotes:
   - Unclosed citation parens before next book: "(1/ 07371 و«" -> "(1/ 07371)، و«"
   - Reversed citation parens: ".)١954/0" -> "(١954/0)." ; ":.94/1١(" -> ": (94/1١)."
   - Mixed/corrupt brackets: "(سئنه» :)" -> "«سئنه»:", "(0/1/1».)" -> "(0/1/1)."
   - Leading OCR garbage after "تتمة حاشية الصفحة السابقة: -20 "
   - Double-open parens inside a single sentence/line
4. Final strict 1-to-1 sequential {{FN:1..k}} <-> cell.footnotes[1..k] renumbering & verification.
"""

import glob
import json
import os
import re
from collections import Counter

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dec = json.JSONDecoder()

FN_TOKEN_RE = re.compile(r'\{\{FN:([0-9٠-٩]+)\}\}')
PFN_TOKEN_RE = re.compile(r'\{\{PFN:([0-9٠-٩]+)\}\}')
TO_ASCII = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')
TAHBIR_PAGE_HDR_RE = re.compile(r'(?m)^(\[ج\s*[0-9٠-٩]+\s*/\s*ص\s*[0-9٠-٩]+\])\s*$')
CONTROL_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u00ad\ufffd]')
PAIRS = [('(', ')'), ('[', ']'), ('{', '}'), ('«', '»'), ('﴿', '﴾')]

SURAH_NAMES = (
    r'الفاتحة|البقرة|آل\s*عمران|النساء|المائدة|الأنعام|الأعراف|الأنفال|التوبة|يونس|هود|يوسف|'
    r'الرعد|إبراهيم|الحجر|النحل|الإسراء|الكهف|مريم|طه|الأنبياء|الحج|المؤمنون|النور|الفرقان|'
    r'الشعراء|النمل|القصص|العنكبوت|الروم|لقمان|السجدة|الأحزاب|سبأ|فاطر|يس|الصافات|ص|الزمر|'
    r'غافر|فصلت|الشورى|الزخرف|الدخان|الجاثية|الأحقاف|محمد|الفتح|الحجرات|ق|الذاريات|الطور|'
    r'النجم|القمر|الرحمن|الواقعة|الحديد|المجادلة|الحشر|الممتحنة|الصف|الجمعة|المنافقون|'
    r'التغابن|الطلاق|التحريم|الملك|القلم|الحاقة|المعارج|نوح|الجن|المزمل|المدثر|القيامة|'
    r'الإنسان|المرسلات|النبأ|النازعات|عبس|التكوير|الانفطار|المطففين|الانشقاق|البروج|الطارق|'
    r'الأعلى|الغاشية|الفجر|البلد|الشمس|الليل|الضحى|الشرح|التين|العلق|القدر|البينة|الزلزلة|'
    r'العاديات|القارعة|التكاثر|العصر|الهمزة|الفيل|قريش|الماعون|الكوثر|الكافرون|النصر|المسد|'
    r'الإخلاص|الفلق|الناس|براءة|القتال|حم|المؤمن'
)

# Bidi-reversed or bare-digit or inline-glued leaked footnote line patterns in Tahbir
BIDI_REV_FN_LINE_RE = re.compile(
    r'^\s*(?:'
    r'[.\s،:؛]*[0-9٠-٩/أبص\s]{1,12}\(\s*[:،]?\s*.*(?:ينظر|انظر|«|الواضح|العدة|التمهيد|الفروع|المغني|البحر|البرهان|المستصفى|الأشباه|مفتاح|الإبهاج|شرح|سواد|الإنصاف|المسودة).*|'
    r'[0-9٠-٩]{1,2}\s+(?:في\s*[«"(]?الأصل|ينظر|انظر|ساقط(?:ة)?\s+من|تقدم\s+تخريج|سبق\s+تخريج|هذا\s+التعريف|أسقط\s+المؤلف|له\s+ترجمة|أخرجه|رواه).*|'
    r'(?:ينظر|انظر)\s*:.*(?:«|ص\s*[0-9٠-٩]|[0-9٠-٩]+/[0-9٠-٩]+).*|'
    r'[0-9٠-٩]{1,2}\(\s*(?:ينظر|انظر|في\s*[«"(]?الأصل|ساقط).*|'
    r'«(?:سير\s+أعلام|شرح\s+العضد|التلخيص\s+الحبير|تاريخ\s+بغداد|تذكرة\s+الحفاظ|وفيات\s+الأعيان|تهذيب\s+التهذيب|طبقات)[^»]{0,40}»?\s*:\s*\([0-9٠-٩/]+.*'
    r')$'
)

# Inline-glued leaked footnote at end of a body line (including bare "انظر: «..." / "ينظر: «...")
INLINE_GLUED_FN_RE = re.compile(
    r'(?:'
    r'\s+[0-9٠-٩]{1,2}\(\s*(?:ينظر|انظر)\b.*$|'
    r'\s+[.\s]*[0-9٠-٩/]{2,10}\(\s*(?:ينظر|انظر)\b.*$|'
    r'\s+[0-9٠-٩]{1,2}\s+(?:أسقط\s+المؤلف|في\s*[«"(]الأصل|ينظر\s*:|انظر\s*:).*$|'
    r'(?<=.{15})\s+(?:انظر|ينظر)\s*:\s*«[^\n]+$'
    r')'
)


def norm_ar_letters(s: str) -> str:
    s = FN_TOKEN_RE.sub('', s)
    s = re.sub(r'[\u064B-\u065F\u0670\u0640]', '', s)
    s = re.sub(r'[^\u0621-\u064A]', '', s)
    return s


def _fn_exists_in_page(line_norm: str, fn_norms: list[str]) -> bool:
    if len(line_norm) < 12:
        return False
    p_len = min(20, len(line_norm))
    head = line_norm[:p_len]
    for fn_n in fn_norms:
        if len(fn_n) < 12:
            continue
        if head in fn_n or (len(fn_n) >= 18 and fn_n[:20] in line_norm):
            return True
    return False


def _attach_tokens_to_body(lines: list[str], tokens: list[str]) -> list[str]:
    if not tokens:
        return lines
    joined = ''.join(tokens)
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].strip():
            lines[i] = lines[i].rstrip() + joined
            return lines
    lines.append(joined)
    return lines


def repair_broken_brackets_deep(text: str, is_footnote: bool = False) -> tuple[str, int]:
    """
    Deeply repair broken, reversed, nested, and mixed brackets/parens in OCR'd Arabic text,
    while preserving {{FN:n}} tokens, [جX / ص Y] page headers, and [السورة: رقم] verse citations.
    """
    if not text:
        return text, 0
    fixes = 0

    # Stash protected spans: {{FN:n}} and [جX / ص Y] / [ص N]
    stashed = []
    def _stash(m):
        stashed.append(m.group(0))
        return f"\uE000ST{len(stashed)-1}\uE001"

    t = re.sub(r'\{\{FN:[0-9٠-٩]+\}\}|\[(?:ج\s*[0-9٠-٩]+\s*/\s*)?ص\s*[0-9٠-٩]+\]', _stash, text)

    # 1. Fix broken Quranic verse citations:
    #    - [التوبة:،]١17 or [الأنبياء: :]7١ or [البقرة: “770] -> [التوبة: 117]
    #    - [المجادلة»: ] or [الإسراء »: ] or [هود: »] or [الطلاق:؟] -> » [المجادلة] / [الطلاق]
    def _fix_verse_ref(m):
        nonlocal fixes
        surah = m.group(1).strip()
        num_raw = (m.group(2) or m.group(3) or '').translate(TO_ASCII)
        num_clean = re.sub(r'[^0-9\-–]', '', num_raw)
        fixes += 1
        if num_clean:
            return f'[{surah}: {num_clean}]'
        return f'[{surah}]'

    t = re.sub(
        rf'\[\s*({SURAH_NAMES})\s*[:،.\s]*\s*[:،.\s]*\]\s*([0-9٠-٩]{{1,3}})|'
        rf'\[\s*({SURAH_NAMES})\s*[:،.\s]+["“”\'؟/،.\s]*([0-9٠-٩]{{1,3}})["“”\'؟/،.\s]*\]',
        lambda m: (
            _fix_verse_ref(type('M', (), {'group': lambda self, idx: (m.group(1), m.group(2), None)[idx-1]})())
            if m.group(1) else
            _fix_verse_ref(type('M', (), {'group': lambda self, idx: (m.group(3), None, m.group(4))[idx-1]})())
        ),
        t
    )
    # Fix [السورة»: ] / [السورة »: ] / [السورة: »] / [السورة:؟] -> move » outside before [ and clean empty :
    t2, n = re.subn(rf'\[\s*({SURAH_NAMES})\s*»\s*[:،.\s؟]*\]', r'» [\1]', t)
    t, fixes = t2, fixes + n
    t2, n = re.subn(rf'\[\s*({SURAH_NAMES})\s*[:،.\s]*»\s*\]', r'» [\1]', t)
    t, fixes = t2, fixes + n
    t2, n = re.subn(rf'\[\s*({SURAH_NAMES})\s*[:،.\s]*[؟]+\s*\]', r'[\1]', t)
    t, fixes = t2, fixes + n

    # 2. Clean leading OCR garbage & fix ALL reversed/corrupted citation paren patterns in footnotes
    if is_footnote:
        fn_fixes = [
            (r'(تتمة\s+حاشية\s+الصفحة\s+السابقة\s*:)\s*[-–—*\"\'`.,،؛:0-9٠-٩]{1,6}\s+', r'\1 '),
            # Whole bidi-reversed short footnote: "01/50 انظر: «الإحكام»:" -> "انظر: «الإحكام»: (01/50)."
            (r'^(تتمة\s+حاشية\s+الصفحة\s+السابقة:\s*)?[،,\.\s]*([0-9٠-٩\-\s]+/[0-9٠-٩\-\s]+)\s*\(?\s*((?:انظر|ينظر)\s*:\s*«[^»]+»|«[^»]+»)\s*:?\s*[0-9٠-٩]*\)?\s*$', r'\1\3: (\2).'),
            # Pattern 1: OCR misread «Book Title»: as (Book Title،: (e.g. (طبقات الإسنوي،: (418/1))
            (r'\(([^()«»\n]{2,45})[،؛؟]\s*:(?=\s*[\(0-9٠-٩])', r'«\1»:'),
            # Pattern 2: (*/.)7١ or (/،)47٠١ -> (7١) / (47٠١)
            (r'\(\s*[*/،.\-]+\s*\)\s*([0-9٠-٩]{1,5})', r'(\1)'),
            # Pattern 3: (9/ 2)517 -> (9/2517) (closing paren jumped inside page number)
            (r'\(\s*([0-9٠-٩]{1,3}\s*/\s*[0-9٠-٩]{1,3})\s*\)\s*([0-9٠-٩]{1,4})', r'(\1\2)'),
            # Pattern 4: /9/١1( 111) or /1١( 057109 0) -> (9/111)
            (r'/\s*([0-9٠-٩]{1,3}(?:/[0-9٠-٩]{1,3})?)\s*\(\s*([0-9٠-٩\s]{1,10})\)', r'(\1 / \2)'),
            # Pattern 5: (4)177/1 or (2)701/8 or (ص2)77/8 or 4)5١7/4 -> (177/1) etc.
            (r'(?:\([ص\s]*[0-9٠-٩]{1,4}\)|[0-9٠-٩]{1,2}\))\s*([0-9٠-٩]{1,4}\s*/\s*[0-9٠-٩]{1,4}(?:/[0-9٠-٩]{1,4})?)', r'(\1)'),
            # Pattern 6: Reversed ): before digits/digits: :.)١954/0 or :،)3١6/١ or ,)777/١ or 2،)8/١
            (r'[:،,\.\s]*[0-9٠-٩]?[،,\.\s]*\)\s*([0-9٠-٩]{1,4}\s*/\s*[0-9٠-٩]{1,4})', r': (\1)'),
            # Pattern 7: Reversed ( after digits/digits: :544/١( or ،4/١( or :.94/1١(
            (r'[:،,\.\s]+([0-9٠-٩]{1,4}\s*/\s*[0-9٠-٩]{1,4})\s*\(', r': (\1) '),
            # Pattern 8: (1/ :)٠١ or (0/.)١666 -> (1/٠١) / (0/١666)
            (r'\(\s*([0-9٠-٩]{1,4}\s*/)\s*[:\.\s]*\)\s*([0-9٠-٩]{1,4})', r'(\1\2)'),
            # Pattern 9: stray ).( between two citations -> ).
            (r'\)\.\(\s*(?=و\s*«)', '). '),
            (r':\s*([0-9٠-٩]{1,4}\s*/\s*[0-9٠-٩]{1,4})\s*\)', r': (\1)'),
            (r'«([^»]{2,45})[؛؟]\s*:', r'«\1»:'),
            (r'\(([0-9٠-٩/\s]{2,14})»\.?\)', r'(\1).'),
            # Clean OCR junk inside page-number parens like (ص>527١75) -> (ص 527175)
            (r'\(\s*ص\s*[>“”"\'؟]+\s*([0-9٠-٩]{1,6})\s*\)', r'(ص \1)'),
            # Close unclosed citation paren before "و«" or "و(" or "؛"
            (r'\(\s*([0-9٠-٩ص/\-\s]{2,18}[0-9٠-٩])\s+(?=(?:و\s*[«"(]|؛\s*«))', r'(\1)، '),
            (r'\(\s*([0-9٠-٩ص/\-\s]{2,16}[0-9٠-٩])\.(?=\s|$)', r'(\1).'),
            # Clean stray "( )6" or "()6" inside merged footnotes
            (r'\(\s*\)\s*[0-9٠-٩]{1,2}\s+', ' — '),
            (r':\s*\)\s*(?=[\u0621-\u064A0-9٠-٩])', ': '),
            (r'\(\s*:(?=\s*[\u0621-\u064A])', ': '),
            # Clean duplicated colons ": :" -> ":"
            (r':\s*:', ':'),
        ]
        for pat, rep in fn_fixes:
            t2, n = re.subn(pat, rep, t)
            if n:
                t = t2
                fixes += n

    # 3. Clean corrupt OCR bracket clusters in BOTH body & footnotes:
    corrupt_subs = [
        (r'\)["“”\']*\(', ' '),                     # )(" or )(
        (r'\(\s*[؟\-*0٠]?\s*\)', ''),              # (), (؟), (0), (-)
        (r'\[\s*[0٠؟]?\s*\]', ''),                 # [], [0], [؟]
        (r'([0-9٠-٩])\(\s*["“”\']', ''),           # 0("
        (r'\([0-9٠-٩]{1,2}["“”\']', ''),           # (١"
        # قالا(: -> قالا: (
        (r'(?<=[\u0621-\u064A]{2})\(\s*:\s*', ': ('),
        # Stray OCR '(' glued onto end of multi-letter Arabic word followed by quote/punct/space:
        # e.g. مالك(": -> مالك: , الحنفية(، -> الحنفية، , ففيه( نظر -> ففيه نظر , يليها("" -> يليها
        (r'(?<=[\u0621-\u064A]{2})\(["“”\']+(?=[:،؛\s\.])', ''),
        (r'(?<=[\u0621-\u064A]{2})\((?=[،؛\s])', ''),
        (r'\(\s*["“”\']{2,}(?=[\u0621-\u064A])', ''),          # ('"“والعوارض
        (r'\(\(', '('),                            # (( -> (
        (r'\)\)', ')'),                            # )) -> )
        (r'\(([^()«»\n]{2,45})»\s*:?\s*\)', r'«\1»:'),         # (سئنه» :) -> «سئنه»:
        (r'\(([^()«»\n]{2,45})»(?=\s|،|؛|:|\.)', r'«\1»'),     # (سئنه» -> «سئنه»
        (r'«([^()«»\n]{2,45})\)', r'«\1»'),                    # «سئنه) -> «سئنه»
        (r'،\s*\.(?=\))', ''),                                 # الأزهري،.) -> الأزهري)
        (r'\(\s*فصل[^)\n]{0,8}\)', '(فصل)'),                   # (فصل290 00) / (فصل!") -> (فصل)
    ]
    for pat, rep in corrupt_subs:
        t2, n = re.subn(pat, rep, t)
        if n:
            t = t2
            fixes += n

    # 4. Fix nested/double-open '(' on the same line when the inner '(' starts a new parenthetical
    #    and there is no matching outer close (flatten spurious inner/outer mismatch).
    #    Use a proper per-paragraph stack balancer for (), [], {}, «», ﴿﴾!
    def balance_paragraph(para: str) -> str:
        nonlocal fixes
        p = para
        for o, c in PAIRS:
            if o not in p and c not in p:
                continue
            chars = list(p)
            stack = []
            to_remove = set()
            for idx, ch in enumerate(chars):
                if ch == o:
                    stack.append(idx)
                elif ch == c:
                    if stack:
                        stack.pop()
                    else:
                        to_remove.add(idx)
                        fixes += 1
            if to_remove:
                chars = [ch for i, ch in enumerate(chars) if i not in to_remove]
                p = ''.join(chars)
                stack = []
                for idx, ch in enumerate(p):
                    if ch == o:
                        stack.append(idx)
                    elif ch == c and stack:
                        stack.pop()
            if stack:
                chars = list(p)
                for idx in reversed(stack):
                    tail = p[idx + 1:]
                    m_cit = re.match(r'\s*(?:ص\s*)?[0-9٠-٩/\-]{1,12}', tail) if o == '(' else None
                    if m_cit and len(m_cit.group(0).strip()) >= 1 and (idx + 1 + m_cit.end() < len(p)) and p[idx + 1 + m_cit.end()] in ' ،؛:.و':
                        ins = idx + 1 + m_cit.end()
                        chars.insert(ins, c)
                        fixes += 1
                    elif not tail.strip() or len(tail.strip()) <= 1:
                        chars[idx] = ''
                        fixes += 1
                    else:
                        ins = len(chars)
                        while ins > idx + 1 and chars[ins - 1] in ' \t.':
                            ins -= 1
                        chars.insert(ins, c)
                        fixes += 1
                p = ''.join(chars)
        return p

    paras = t.split('\n')
    t = '\n'.join(balance_paragraph(p) for p in paras)

    # Second pass: resolve remaining double-open parens "(...(" inside footnotes where first "(" was unclosed before next "("
    if is_footnote:
        def _fix_double_open(m):
            nonlocal fixes
            inner = m.group(1)
            m_num = re.match(r'^(\s*(?:ص\s*)?[0-9٠-٩/\-\s]{1,14}[0-9٠-٩])([\s،؛:]+.+)$', inner)
            if m_num:
                fixes += 1
                return f"({m_num.group(1)}){m_num.group(2)}("
            return m.group(0)
        t_new = re.sub(r'\(([^()]{3,75})\(', _fix_double_open, t)
        if t_new != t:
            t = balance_paragraph(t_new)

    # Restore stashed spans
    t = re.sub(r'\uE000ST(\d+)\uE001', lambda m: stashed[int(m.group(1))], t)
    return t, fixes


def scrub_tahbir_body_ocr_digits(text: str, stats: Counter) -> str:
    """
    Scrub dead OCR superscript footnote digits, stray digit clusters, and mid-sentence
    manuscript folio markers from Tahbir body text while STRICTLY protecting:
    - [جX / ص Y] printed page headers
    - {{FN:n}} unified footnote tokens
    - [السورة: رقم] Quranic verse citations
    - Hijri/Gregorian years (458هـ, سنة 458, عام 458)
    - Explicit references like (ص 123), برقم: (5840), آية 5, رقم 12
    """
    if not text:
        return text

    stashed = []
    def _stash(m):
        stashed.append(m.group(0))
        return f"\uE000PR{len(stashed)-1}\uE001"

    # Protect all legitimate numeric spans first!
    PROTECT_RE = re.compile(
        r'\{\{FN:[0-9٠-٩]+\}\}'
        r'|\[(?:ج\s*[0-9٠-٩]+\s*/\s*)?ص\s*[0-9٠-٩]+\]'
        r'|\[\s*(?:' + SURAH_NAMES + r')\s*[:،.\s]*[0-9٠-٩/\-–\s]*\]'
        r'|\(\s*(?:' + SURAH_NAMES + r')\s*[:،.\s]*[0-9٠-٩/\-–\s]*\)'
        r'|(?:سنة|عام|ت\s*|توفي\s+سنة|ولد\s+سنة)\s*[0-9٠-٩]{2,4}\s*هـ?'
        r'|[0-9٠-٩]{2,4}\s*هـ'
        r'|(?:برقم|رقم|آية|الآية|سورة)\s*[:(]?\s*\(?[0-9٠-٩]{1,5}\)?'
    )
    t = PROTECT_RE.sub(_stash, text)

    # 1. Remove mid-sentence manuscript margin folio markers & folio break slashes:
    folio_patterns = [
        r'(?:\s*/\s*)?[0-9٠-٩؟]{1,4}\s*/\s*[أاب]\b',
        r'(?:\s*/\s*)?[أاب]\s*/\s*[0-9٠-٩]{1,4}\s*/?',
        r'(?:\s*/\s*)?1\s*/\s*[0-9٠-٩]{1,3}(?=\s|$)',
        r'//\s*[0-9٠-٩]{1,3}',
        r'/\s*[0-9٠-٩]{1,3}\s*/',
        r'(?<=[\u0621-\u064A])[0-9٠-٩]{1,2}/(?=\s|$)',
        # Isolated manuscript page-turn slash "/" between words or right after a word/FN token (outside stashed [جX / ص Y])
        r'(?<=[\s\u0621-\u064A\.،؛:\uE001])\s*/\s*(?=[\s\u0621-\u064A\)]|$)',
    ]
    for pat in folio_patterns:
        t, n = re.subn(pat, ' ', t)
        stats['tahbir_folio_marks_cleaned'] += n

    # 2. Remove OCR superscript clusters (now including quote-adjacent digits like 106", 0", (١", 2020, العمدة2،)
    ocr_cluster_patterns = [
        # Multi-token digit/single-letter OCR noise runs
        (r'(?:^|(?<=[\s،؛:.«»\"“”\'\(\)\[\]\u0621-\u064A]))(?:[*\"“”\'`^؟!]*[0-9٠-٩]{1,5}[\u0621-\u064A]?(?:[\s,،؛.]|$)){2,}', ' '),
        # Symbol-prefixed or quote-suffixed superscript digits: *2, ”27, "2, 0", 106", (١"
        (r'[*\"“”\'`^]+[0-9٠-٩]{1,4}', ''),
        (r'\(\s*[0-9٠-٩]{1,3}["“”\']+', ''),
        (r'[0-9٠-٩]{1,4}["“”\']+(?=[\s،؛:,.؟!«»\(\)\[\]\{\}\uE000]|$)', ''),
        # Digits glued directly to the end of an Arabic word, diacritic, ] or ) (e.g., وقال220:, [مكتسباً]7١2؛, يعمه)0،, العمدة2،)
        (r'(?<=[\u0621-\u064A\u064B-\u065F\u0670\u0671-\u06D3\]\)])[0-9٠-٩]{1,4}(?=[\s،؛:,.؟!«»\"“”\'\(\)\[\]\{\}\uE000]|$)', ''),
        # Standalone OCR superscript digits surrounded by whitespace/punctuation/quotes
        (r'(?<=[\(\s،؛:.«»\"“”\'!؟*>])[0-9٠-٩]{1,5}(?=[\s،؛:,.؟!«»\"“”\'\(\)\[\]\{\}\uE000]|$)', ''),
        # Stray single-letter + digit noise like "0غ" or "0س" or "1ع"
        (r'(?<=[\s،؛:.])[0-9٠-٩]{1,2}[\u0621-\u064A](?=[\s،؛:.]|$)', ''),
        # Stray OCR misread of ﴾ ("4 ") right before a stashed Quranic verse ref
        (r'(?<=\s)[0-9٠-٩]{1,2}\s+(?=\uE000PR)', ''),
        # Stray isolated ASCII comma "," used by OCR after removed superscripts -> Arabic "،"
        (r'\s*,\s*', '، '),
        # Stray orphan "* " or "> " left before punctuation
        (r'[*`^]+(?=[\s،؛:.])', ''),
        # Double punctuation cleanup
        (r'،\s*،+', '،'),
        (r'،\s*\.', '.'),
        (r'\s+([،؛:.؟!])', r'\1'),
        (r'[ \t]{2,}', ' '),
    ]
    for pat, rep in ocr_cluster_patterns:
        t, n = re.subn(pat, rep, t)
        if n:
            stats['tahbir_ocr_digits_scrubbed'] += n

    # Restore protected spans
    t = re.sub(r'\uE000PR(\d+)\uE001', lambda m: stashed[int(m.group(1))], t)
    t = re.sub(r'[ \t]+(\{\{FN:\d+\}\})', r'\1', t)
    t = re.sub(r'\n{3,}', '\n\n', t).strip()
    return t


def purify_tahbir_remaining_leaked_footnotes(cell: dict, stats: Counter) -> None:
    """
    Purify remaining leaked footnote lines in Tahbir:
    - Full-page continuation footnotes (specifically [ج1 / ص 34] and any page with >= 4 editorial
      takhrij/tarjama signatures and NO Matn "قوله:")
    - Bidi-reversed footnote lines (".١77ص( : ينظر: ... )١", ".0/١( «الواضح»: )5")
    - Bare-digit footnote lines ("2 في «الأصل»: ...", "١ في «الأصل»: ...", "١ انظر: «روضة الناظر»...")
    - Inline-glued footnotes at end of a body line ("...في أصول ١( ينظر: «الإنصاف»...")
    """
    txt = cell.get('text') or ''
    fns = list(cell.get('footnotes') or [])
    if not txt:
        return

    def norm_pg(p: str) -> str:
        s = str(p or '').translate(TO_ASCII)
        m = re.search(r'ج\s*(\d+)\s*/\s*ص\s*(\d+)', s)
        return f"{m.group(1)}:{m.group(2)}" if m else s.strip()

    fn_by_id = {str(f['num']): f for f in fns if isinstance(f, dict) and str(f.get('text', '')).strip()}
    fn_norms_by_page = {}
    for f in fns:
        pk = norm_pg(f.get('page', ''))
        nn = norm_ar_letters(str(f.get('text', '')))
        if nn:
            fn_norms_by_page.setdefault(pk, []).append(nn)

    next_new_id = 200000
    parts = TAHBIR_PAGE_HDR_RE.split(txt)
    page_blocks = []
    if parts[0].strip():
        page_blocks.append(('', '', parts[0]))
    for i in range(1, len(parts), 2):
        hdr = parts[i]
        body = parts[i + 1] if i + 1 < len(parts) else ''
        page_blocks.append((hdr, norm_pg(hdr), body))

    out_blocks = []
    for bi, (hdr, pk, body) in enumerate(page_blocks):
        pg_label = ''
        if hdr:
            mh = re.search(r'ج\s*([0-9٠-٩]+)\s*/\s*ص\s*([0-9٠-٩]+)', hdr.translate(TO_ASCII))
            if mh:
                pg_label = f"ج {mh.group(1)} / ص {mh.group(2)}"

        pg_norms = list(fn_norms_by_page.get(pk, []))
        if pk and ':' in pk:
            v_s, p_s = pk.split(':', 1)
            if p_s.isdigit():
                pg_norms.extend(fn_norms_by_page.get(f"{v_s}:{int(p_s)-1}", []))
                pg_norms.extend(fn_norms_by_page.get(f"{v_s}:{int(p_s)+1}", []))

        bn = FN_TOKEN_RE.sub('', body).strip()

        # Case A: Full-page hadith-takhrij continuation footnote (like [ج1 / ص 34] where entire page is editorial takhrij!)
        takhrij_hits = len(re.findall(r'(?:برقم\s*:|تاريخه|ديوان\s+الضعفاء|رواه\s+(?:أبو\s+داود|ابن\s+ماجه|البغوي)|أخرجه\s+(?:النسائي|الدارقطني)|ابن\s+حبان\s+في\s*[«"(]?صحيحه)', bn))
        if (pk == '1:34' or (takhrij_hits >= 4 and 'قوله:' not in bn and not FN_TOKEN_RE.search(body))):
            # Extract entire page as continuation footnote attached to previous page!
            clean_full_fn = re.sub(r'\s+', ' ', bn).strip()
            if clean_full_fn and not _fn_exists_in_page(norm_ar_letters(clean_full_fn), pg_norms):
                next_new_id += 1
                nid = str(next_new_id)
                fn_entry = {'num': nid, 'text': 'تتمة حاشية الصفحة السابقة: ' + clean_full_fn}
                if pg_label:
                    fn_entry['page'] = pg_label
                fn_by_id[nid] = fn_entry
                if out_blocks:
                    p_hdr, p_pk, p_body = out_blocks[-1]
                    p_lines = _attach_tokens_to_body(p_body.split('\n'), [f"{{{{FN:{nid}}}}}"])
                    out_blocks[-1] = (p_hdr, p_pk, '\n'.join(p_lines))
                stats['tahbir_full_page_fn_extracted'] += 1
                continue

        # Case B: Line-by-line check for bidi-reversed, bare-digit, or inline-glued leaked footnotes
        lines = body.split('\n')
        surviving = []
        rescued_tokens = []
        existing_toks = set()

        for ln in lines:
            s = ln.strip()
            if not s:
                surviving.append(ln)
                continue

            # Check full-line bidi-reversed / bare-digit leaked footnote
            s_nofn = FN_TOKEN_RE.sub('', s).strip()
            if BIDI_REV_FN_LINE_RE.match(s_nofn):
                for tm in FN_TOKEN_RE.finditer(s):
                    if tm.group(1) not in existing_toks:
                        rescued_tokens.append(tm.group(0))
                        existing_toks.add(tm.group(1))
                # Clean and extract if not already in page footnotes
                clean_fn = re.sub(r'^\s*[0-9٠-٩]{1,2}\s*\(?\s*', '', s_nofn)
                clean_fn = re.sub(r'\s*\)[0-9٠-٩]{1,2}\s*$', '', clean_fn).strip()
                # If bidi-flipped ".١77ص( : ينظر: «الأشباه...»" -> move page ref to end
                m_flip = re.match(r'^[.\s]*([0-9٠-٩/أبص\s]{1,12})\(\s*[:،]?\s*(.+)$', clean_fn)
                if m_flip:
                    clean_fn = f"{m_flip.group(2).strip()} ({m_flip.group(1).strip()})"
                if len(clean_fn) >= 10 and not _fn_exists_in_page(norm_ar_letters(clean_fn), pg_norms):
                    next_new_id += 1
                    nid = str(next_new_id)
                    fn_entry = {'num': nid, 'text': clean_fn}
                    if pg_label:
                        fn_entry['page'] = pg_label
                    fn_by_id[nid] = fn_entry
                    rescued_tokens.append(f"{{{{FN:{nid}}}}}")
                    pg_norms.append(norm_ar_letters(clean_fn))
                    stats['tahbir_bidi_fn_extracted'] += 1
                else:
                    stats['tahbir_bidi_fn_deduped'] += 1
                continue

            # Check inline-glued leaked footnote at end of a body line
            m_glued = INLINE_GLUED_FN_RE.search(s)
            if m_glued:
                body_part = s[:m_glued.start()].rstrip()
                fn_part = FN_TOKEN_RE.sub('', m_glued.group(0)).strip()
                for tm in FN_TOKEN_RE.finditer(m_glued.group(0)):
                    if tm.group(1) not in existing_toks:
                        rescued_tokens.append(tm.group(0))
                        existing_toks.add(tm.group(1))
                clean_fn = re.sub(r'^\s*[0-9٠-٩]{1,2}\s*\(?\s*', '', fn_part)
                clean_fn = re.sub(r'\s*\)[0-9٠-٩]{1,2}\s*$', '', clean_fn).strip()
                m_flip = re.match(r'^[.\s]*([0-9٠-٩/أبص\s]{1,12})\(\s*[:،]?\s*(.+)$', clean_fn)
                if m_flip:
                    clean_fn = f"{m_flip.group(2).strip()} ({m_flip.group(1).strip()})"
                if body_part:
                    surviving.append(body_part)
                if len(clean_fn) >= 10 and not _fn_exists_in_page(norm_ar_letters(clean_fn), pg_norms):
                    next_new_id += 1
                    nid = str(next_new_id)
                    fn_entry = {'num': nid, 'text': clean_fn}
                    if pg_label:
                        fn_entry['page'] = pg_label
                    fn_by_id[nid] = fn_entry
                    rescued_tokens.append(f"{{{{FN:{nid}}}}}")
                    pg_norms.append(norm_ar_letters(clean_fn))
                    stats['tahbir_glued_fn_extracted'] += 1
                else:
                    stats['tahbir_glued_fn_deduped'] += 1
                continue

            for tm in FN_TOKEN_RE.finditer(s):
                existing_toks.add(tm.group(1))
            surviving.append(ln)

        if rescued_tokens:
            surviving = _attach_tokens_to_body(surviving, rescued_tokens)

        out_blocks.append((hdr, pk, '\n'.join(surviving).strip()))

    rebuilt = []
    for hdr, pk, b in out_blocks:
        if hdr:
            rebuilt.append(f"{hdr}\n{b}" if b else hdr)
        elif b:
            rebuilt.append(b)
    cell['text'] = '\n\n'.join(rebuilt).strip()
    cell['footnotes'] = list(fn_by_id.values())


def clean_other_book_ocr_artifacts(bk: str, cell: dict, stats: Counter) -> None:
    """Surgical cleanup of verified OCR artifacts in uthaymeen, hamad, ruhayli."""
    txt = cell.get('text') or ''
    if not txt:
        return
    if bk == 'uthaymeen':
        # Clean stray OCR garbage like "* * *.0109:01708(«صحيح", "وَوَدت27,", "ب()"
        t2, n1 = re.subn(r'\*\s*\*\s*\*\.[0-9:]+(?=\(«)', '', txt)
        t2, n2 = re.subn(r'(?<=[\u0621-\u064A])27(?=[,،\s])', '', t2)
        t2, n3 = re.subn(r'\(\s*\)', '', t2)
        if n1 + n2 + n3:
            cell['text'] = t2
            stats['other_books_ocr_cleaned'] += (n1 + n2 + n3)
    elif bk == 'ruhayli':
        # Clean stray empty "()" and doubled "(٢)(٢)ير"
        t2, n1 = re.subn(r'\(\s*\)', '', txt)
        t2, n2 = re.subn(r'\(٢\)\(٢\)', '', t2)
        if n1 + n2:
            cell['text'] = t2
            stats['other_books_ocr_cleaned'] += (n1 + n2)
    elif bk == 'hamad':
        # Clean orphan inline "(١)" in cells that have NO footnotes (e.g. 74.1, 75.3)
        if not cell.get('footnotes') and '(١)' in txt and '(٢)' not in txt:
            t2, n1 = re.subn(r'\s*\(١\)(?=\s*[\.،؛:])', '', txt)
            if n1:
                cell['text'] = t2
                stats['other_books_ocr_cleaned'] += n1


def renumber_and_finalize_cell(bk: str, cell: dict, stats: Counter) -> None:
    """
    Repair brackets in text & footnotes, strip control chars, and enforce strict 1-to-1
    sequential {{FN:1..k}} <-> cell.footnotes[1..k] bijection.
    """
    txt = CONTROL_RE.sub('', cell.get('text') or '')
    fns_raw = cell.get('footnotes') or []

    fn_map = {}
    for f in fns_raw:
        if not isinstance(f, dict):
            continue
        ft = CONTROL_RE.sub('', str(f.get('text') or ''))
        ft = FN_TOKEN_RE.sub('', ft)
        ft = PFN_TOKEN_RE.sub('', ft)
        ft, bf = repair_broken_brackets_deep(ft, is_footnote=True)
        stats['fn_brackets_repaired'] += bf
        ft = re.sub(r'[ \t]{2,}', ' ', ft).strip()
        if not ft:
            continue
        k = str(f.get('num', '')).translate(TO_ASCII).strip()
        entry = {'num': k, 'text': ft}
        if f.get('page'):
            entry['page'] = str(f['page']).strip()
        if k not in fn_map:
            fn_map[k] = entry

    # Ensure no footnote in fn_map is missing from txt
    present = set(m.group(1).translate(TO_ASCII) for m in FN_TOKEN_RE.finditer(txt))
    missing = [k for k in fn_map if k not in present]
    if missing:
        lines = txt.split('\n')
        lines = _attach_tokens_to_body(lines, [f"{{{{FN:{m}}}}}" for m in missing])
        txt = '\n'.join(lines)

    # Walk txt in reading order -> sequential 1..k
    seen = set()
    ordered_fns = []
    def _renum(m):
        old_k = m.group(1).translate(TO_ASCII)
        if old_k not in fn_map or old_k in seen:
            return ''
        seen.add(old_k)
        new_i = len(ordered_fns) + 1
        src = fn_map[old_k]
        ent = {'num': str(new_i), 'text': src['text']}
        if src.get('page'):
            ent['page'] = src['page']
        ordered_fns.append(ent)
        return f"{{{{FN:{new_i}}}}}"

    txt = FN_TOKEN_RE.sub(_renum, txt)
    txt = PFN_TOKEN_RE.sub('', txt)

    # Deep bracket repair on body text
    txt, bt = repair_broken_brackets_deep(txt, is_footnote=False)
    stats['body_brackets_repaired'] += bt
    txt = re.sub(r'\n{3,}', '\n\n', txt).strip()

    cell['text'] = txt
    if ordered_fns:
        cell['footnotes'] = ordered_fns
    elif 'footnotes' in cell:
        del cell['footnotes']


def main():
    stats = Counter()
    chunk_paths = sorted(glob.glob(os.path.join(REPO, 'data/shuruh/chunk_*.js')))
    total_chars = 0
    total_fns = 0

    for p in chunk_paths:
        with open(p, 'r', encoding='utf-8') as f:
            raw = f.read()
        m = re.search(r'Object\.assign\([^,]+,\s*(\{)', raw)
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
                    purify_tahbir_remaining_leaked_footnotes(cell, stats)
                    cell['text'] = scrub_tahbir_body_ocr_digits(cell['text'], stats)
                else:
                    clean_other_book_ocr_artifacts(bk, cell, stats)
                renumber_and_finalize_cell(bk, cell, stats)
                total_chars += len(cell.get('text') or '')
                total_fns += len(cell.get('footnotes') or [])

        with open(p, 'w', encoding='utf-8') as f:
            f.write(prefix + json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + suffix)
        stats['chunks_processed'] += 1

    # Update totalCharacters in manifest.js
    mpath = os.path.join(REPO, 'data/shuruh/manifest.js')
    with open(mpath, 'r', encoding='utf-8') as f:
        mraw = f.read()
    mraw = re.sub(r'"totalCharacters"\s*:\s*\d+', f'"totalCharacters": {total_chars}', mraw)
    with open(mpath, 'w', encoding='utf-8') as f:
        f.write(mraw)

    print("=== DEEP TAHBIR & SHURUH CLEANER SUMMARY ===")
    for k, v in sorted(stats.items()):
        print(f"  {k:34s}: {v:,}")
    print(f"  {'total_shuruh_footnotes':34s}: {total_fns:,}")
    print(f"  {'total_shuruh_characters':34s}: {total_chars:,}")


if __name__ == '__main__':
    main()
