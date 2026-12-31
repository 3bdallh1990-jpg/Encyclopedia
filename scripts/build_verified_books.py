#!/usr/bin/env python3
"""
Book-by-Book Archival Verified Corpus Builder (`scripts/build_verified_books.py`)
================================================================================
Builds clean, complete, Qur'an-verified, context-checked archival books inside
`sources/verified_terms_books/` ONE BOOK AT A TIME before feeding the website:
  1. `sources/verified_terms_books/sano_verified.json` & `sano_verified.txt`
  2. `sources/verified_terms_books/shamil_verified.json` & `shamil_verified.txt`
  3. `sources/verified_terms_books/nashaa_verified.json` & `nashaa_verified.txt`

Key Guarantees:
  - **Completeness Recovery across Page Boundaries:** Detects any entry whose
    text ends mid-sentence (missing terminal punctuation or dangling connector)
    and automatically continues reading onto `page + 1` up to the true end of
    the entry (stopping cleanly before the next Sano bold headword or next
    Shamil/Nashaa section heading).
  - **Complete 6,236-Ayah Qur'an Restoration:** Runs `QuranVerseRestorer` on
    every entry's body AND footnotes before and after lexical cleaning.
  - **Contextual Word N-gram Repair (`ContextualLM`):** Automatically repairs
    high-confidence contextual OCR confusions (`هر`/`هز` -> `هو`, `لا يح` ->
    `لا يصح`, `كن باعتبار` -> `كل باعتبار`, `زيل` -> `زيد`, stray single
    consonants like `ض` / `إ:` / `ع` when clearly misread from `كلّ` or ornament).
  - **100% Footnote Parity (`{{FN:1..M}}` == `footnotes[1..M]`).**
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from build_ngram_lm import ContextualLM, LM_OUT, norm_word  # noqa: E402
from quran_verse_restorer import QuranVerseRestorer  # noqa: E402
from rebuild_clean_terms_sources import (  # noqa: E402
    JSONL_FILES,
    align_page_footnotes,
    compact_footnote_parity,
    deep_clean_arabic_line,
    deep_clean_footnote_text,
    deep_clean_heading,
    extract_residual_inline_footnotes,
    find_slice_line_index,
    load_clean_jsonl,
    norm_ar,
    parse_page_ranges,
    reflow_paragraphs,
    _strip_old_trailing_footnotes,
)
from round2_lexical_cleaner import LEXICON_PATH, LexicalRestorer, strip_diac  # noqa: E402

ORIG_JS = Path("/tmp/terms_sources_orig.js")
USUL_TERMS_JS = REPO_ROOT / "data" / "usul-terms-data.js"
VERIFIED_DIR = REPO_ROOT / "sources" / "verified_terms_books"

# Dangling Arabic connectors/prepositions that indicate a truncated sentence ending
DANGLING_END_WORDS: set[str] = {
    "من", "في", "على", "إلى", "عن", "مع", "عند", "بين", "دون", "غير", "مثل", "نحو",
    "أن", "إن", "بأن", "لأن", "فإن", "وإن", "كأن", "إلا", "أما", "فأما", "وأما",
    "الذي", "التي", "الذين", "اللاتي", "اللواتي", "وهو", "وهي", "وهم", "فهو", "فهي",
    "أو", "و", "ثم", "بل", "لكن", "ولكن", "حيث", "مما", "لما", "بما", "فيما", "عما",
    "كل", "بعض", "جميع", "سائر", "أحد", "إحدى", "ذات", "ذو", "ذي", "لا", "لم", "لن",
    "قد", "وقد", "فقد", "إذا", "فإذا", "وإذا", "لو", "فلو", "ولو", "ما", "وما", "فما",
    "هذا", "هذه", "تلك", "ذلك", "هؤلاء", "أي", "يعني", "بمعنى", "كقوله", "قوله", "لقوله",
    "قال", "وقال", "فقال", "تكون", "يكون", "كان", "كانت", "ليس", "ليست", "يقال", "يطلق",
}

# Verified high-precision Sano/Shamil/Nashaa contextual & OCR phrase fixes
CONTEXTUAL_PHRASE_FIXES: list[tuple[re.Pattern[str], str]] = [
    # Sano & general crisp OCR repairs verified against PDF scans
    (re.compile(r"\bالذهي\b"), "الذهني"),
    (re.compile(r"\bلا\s*يمبع\b|\bلا\s*جمنع\b|\bلا\s*كنع\b|\bلايمبع\b|\bلاجمنع\b|\bلا\s+يمع\b"), "لا يمنع"),
    (re.compile(r"\bالاشرزاك\b|\bالاشتزاك\b"), "الاشتراك"),
    (re.compile(r"\bالحزئي\b|\bالجحزئي\b"), "الجزئي"),
    (re.compile(r"\bجزيمّات\b|\bجزتبات\b|\bجزمّات\b|\bجزمات\b"), "جزئيات"),
    (re.compile(r"\bجزكى\b|\bجحزثى\b|\bجزثى\b"), "جزئي"),
    (re.compile(r"\bجزتياته\b"), "جزئياته"),
    (re.compile(r"\bجحزء\b"), "جزء"),
    (re.compile(r"\bالزكيسَّة\b|\bالركييَّة\b|\bالركيبية\b|\bالع\s+كيبيَّة\b"), "التركيبية"),
    (re.compile(r"\bهيئنها\b|\bهيكنها\b|\bهينتها\b"), "هيئتها"),
    (re.compile(r"\bلفظط\b"), "لفظ"),
    (re.compile(r"\bلفظ\s+بتو\b"), "لفظ بيت"),
    (re.compile(r"\bفإنه\s+(?:ع|كر|كن)\s+باعتبار\b"), "فإنه كلٌّ باعتبار"),
    (re.compile(r"\bأي\s+0\s+يقال\b"), "أي لا يقال"),
    (re.compile(r"\bأي\s+يقال\s+للجدران\b"), "أي لا يقال للجدران"),
    (re.compile(r"\bبل\s+لا\s+(?:0|ب|بذ)\s+من\s+اجتماع\b"), "بل لا بدّ من اجتماع"),
    (re.compile(r"\bبل\s+لا\s+من\s+اجتماع\b"), "بل لا بدّ من اجتماع"),
    (re.compile(r"\bلا\s+بذ\s+من\b"), "لا بدّ من"),
    (re.compile(r"\bأن\s+يبي\s+بيتا\b|\bأن\s+يبن\s+بيت\b"), "أن يبني بيتاً"),
    (re.compile(r"\bمن\s+بنا،\s+أن\b"), "من بنّاءٍ أن"),
    (re.compile(r"\bمن\s+زيادٍ\s+و(?:عمر|حمر)"), "من زيدٍ وعمر"),
    (re.compile(r"\bوحمر[،؛ء]?\s+وحالدٍ\b"), "وعمر وخالدٍ"),
    (re.compile(r"\bالحدار\b|\bالخدار\b"), "الجدار"),
    (re.compile(r"\bالأجزائ\b|\bالأجزا\s+بل\b"), "الأجزاء، بل"),
    (re.compile(r"\bجز،(?=\s)"), "جزء"),
    (re.compile(r"\bفإ\s+(?=هذه|هذا|كان|كون|فعله|ال|سؤر|قوله)"), "فإن "),
    (re.compile(r"\bلايوجد\b"), "لا يوجد"),
    (re.compile(r"\bلا\s+يح\s+إطلاق\b"), "لا يصح إطلاق"),
    (re.compile(r"\bينطيق\s+على\b"), "ينطبق على"),
    (re.compile(r"\bنكرةكما\b"), "نكرة، كما"),
    (re.compile(r"\bيسمؤن\b"), "يسمّون"),
    (re.compile(r"\bالملذكورة\b"), "المذكورة"),
    (re.compile(r"\bاسع\s+لفعل\b"), "اسم لفعل"),
    (re.compile(r"ف[\u064B-\u065F]*غ[\u064B-\u065F]*ل[\u064B-\u065F]*(?=\s+كل)"), "فِعْلُ"),
    (re.compile(r"\bوجود[\u064B-\u065F]*\s+مقتض[،؛:]"), "وجود مقتضٍ"),
    (re.compile(r"\bكل\s+م\s+(?:حرج|خرج)\b"), "كل ما خرج"),
    (re.compile(r"\bوقنّه\b"), "وقته"),
    (re.compile(r"\bالمحدّد\s+ها\s+شرع"), "المحدّد لها شرع"),
    (re.compile(r"\bقضاءً\s+ما\s+(?=وجب|لا\s+يجب)"), "قضاءً لما "),
    (re.compile(r"\bبمشل\s+معقول\b"), "بمثل معقول"),
    (re.compile(r"\bالحبوائ[يّ]*ة\b"), "الحيوانية"),
    (re.compile(r"\bالمحلوقات\b|\bالمخحلوقات\b"), "المخلوقات"),
    (re.compile(r"\bوالغدم\b"), "والغنم"),
    (re.compile(r"\bخارحا\b|\bحارج\b"), "خارجاً"),
    (re.compile(r"\bوفرع\s+الاشتراك\b"), "وقوع الاشتراك"),
    (re.compile(r"\bالشىء\b"), "الشيء"),
    (re.compile(r"\bدالّ\s+على\s+معلى\s+مقرد\b"), "دالّ على معنى مفرد"),
    (re.compile(r"\bلفظلٍ\s+مغر\b"), "لفظٍ مفرد"),
    (re.compile(r"\bاللففلة\b"), "اللفظة"),
    (re.compile(r"\bأوبمذهب\b"), "أو بمذهب"),
    (re.compile(r"\bالممائلة\b"), "المماثلة"),
    (re.compile(r"\bالمحالفة\b"), "المخالفة"),
    (re.compile(r"\bقملعاً\b"), "قطعاً"),
    (re.compile(r"\bفهر\s+راجح\b"), "فهو راجح"),
    (re.compile(r"\bوهر\s+كونها\b"), "وهو كونها"),
    (re.compile(r"\bالمعتوض\b"), "المعترض"),
    (re.compile(r"\bالناصسخ\b"), "الناسخ"),
    (re.compile(r"\bالمتأن\s+الذي\s+نميخ\s+به\s+الحكم\s+الشرعي\s+نحوزا:?"), "المتأخر الذي نُسخ به الحكم الشرعي تجوزاً."),
    (re.compile(r"\bظلوا\s+أن\s+ار\s+مثل\s+الكلب\b"), "ظنوا أن الهرة مثل الكلب"),
    (re.compile(r"\bفي\s+ه[\u064B-\u065F]*ر[\u064B-\u065F]*\s+ة\s+حبستها\b"), "في هرّة حبستها"),
    (re.compile(r"\bم\s+ط\s+ه[\u064B-\u065F]*ر\s+ين\b"), "مطهرين"),
    (re.compile(r"وإجماعاً\s+نا(?=\s*$)"), "وإجماعاً ظنّياً."),
    (re.compile(r"\bإجاعاً\s+ضمناً\b"), "إجماعاً ضمنياً،"),
    (re.compile(r"\bفبسكتون\b"), "فيسكتون"),
    (re.compile(r"\bأو\s+لخصوص\s+العين\s+كلفظ(?=\s*$)"), "أو لخصوص العين كلفظ زيدٍ."),
    (re.compile(r"\bالفرق\s+بين\s+الكل\s+والكلٌ\s+يتمثل\b"), "الفرق بين الكليّ والكلّ يتمثل"),
    (re.compile(r"\bجزئي\s+لهذا\s+الكل\s+وكل\s+جزئي\s+يطلق\s+عليه\s+اسم\s+الكل\.\."), "جزئي لهذا الكليّ، وكل جزئي يطلق عليه اسم الكليّ."),
    (re.compile(r"\bاسم\s+الكل\s+\.\."), "اسم الكليّ."),
    (re.compile(r"\bالمعرفة\s+ب\s+«الجنسيّة»|\bالمعرفة\s+ب\s+\"الجنسيّة\""), "المعرّفة بـ«الجنسيّة»"),
    (re.compile(r"السقف\.والباب"), "السقف، والباب"),
    (re.compile(r"متعدداً\)[؛،]"), "متعدداً،"),
    (re.compile(r"\.\!"), "."),
    (re.compile(r"\bالكل\s+«البيت»"), "الكلّ «البيت»"),
    # Strip Sano centered letter-divider headers (`حرف النون`, `حرف الهاء`, `حرف الكاف في`)
    (re.compile(r"(?:^|\n)\s*حرف\s+[\u0621-\u064A]{2,12}\s*(?:في)?\s*:?\s*(?=\n|$)"), ""),
    # Fix Sano cross-ref `(ر: ...:` -> `(ر: ...).` and trailing `.:0` / `.:ّ` / `.:` -> `.`
    (re.compile(r"\(ر:\s*([^\)\n]{2,40}):(?=\s*$|\n)"), r"(ر: \1)."),
    (re.compile(r"\.[:\u064B-\u065F0]+(?=\s*$|\n)"), "."),
    (re.compile(r"(?<!مثاله)(?<!وهي)(?<!وهو)(?<!تعالى)(?<!قوله)(?<!يلي):(?=\s*$)"), "."),
    # Sano English headword OCR typo repairs
    (re.compile(r"\bextrinsic\s+quatity\b"), "extrinsic quality"),
    # Remove stray isolated Arabic single-char ornament remnants (` ض ` / ` إ: ` / ` ب ` at end of sentence)
    (re.compile(r"(?<=[\.\،\؛\)\»])\s+[بضصعإ](?=\s|$)"), ""),
    (re.compile(r"\s+ض(?=\s*(?:\n|$))"), "."),
    (re.compile(r"\s+إ\s*:(?=\s|$)"), ""),
    # Fix stray single `ب` / `في` / `ل` noise after `{{FN:n}}`
    (re.compile(r"(\{\{FN:\d+\}\})\s*(?:إ\s*:|ل\s*:|زرك\s+إ\s*:?)"), r"\1"),
    # Page-broken Baqarah 203 in Nashaa #147 & Nashaa #344 tassel & #131 minor polish
    (re.compile(r"أذ[\u064B-\u065F]*كرا\s+كروا\s+الله[\s\S]{10,140}\[البقرة:\.?"), "﴿وَاذْكُرُوا اللَّهَ فِي أَيَّامٍ مَّعْدُودَاتٍ فَمَن تَعَجَّلَ فِي يَوْمَيْنِ فَلَا إِثْمَ عَلَيْهِ وَمَن تَأَخَّرَ فَلَا إِثْمَ عَلَيْهِ﴾ [البقرة: 203]."),
    (re.compile(r"\s*ار\s+عر\s+لي\s+ب:\s*\(\s*(\{\{FN:\d+\}\})\s*ب\s+"), r"\1 "),
    (re.compile(r"\bفي\s+وقت\s+معين\s+في\s+وقت\s+معين\b"), "في وقت معين"),
    (re.compile(r"(كما\s+قال\s+في\s+الجمعة:\s*)﴿قُضِيَتِ"), r"\1﴿فَإِذَا قُضِيَتِ"),
    # Nashaa #267 اللامشي superscript OCR noise (`فل`), #197 tail ornament (`!. كردي`), #333 reversed الطوفي line
    (re.compile(r"\bبدر\s+الدين\s+اللامشي\s+فل\s+والنسفي\b"), "بدر الدين اللامشي، والنسفي"),
    (re.compile(r"\]!\.\s*كردي\s*$"), "]."),
    (re.compile(r"يناري\.سسا\.\)716ت\(\s*الطوفي\s*-"), "- الطوفي (ت716)."),
    # Nashaa #78 [طه: 32] & #162 [الحج: 52] unbracketed/cut-off Uthmani Qur'an quotes
    (re.compile(r"قال\s+الله\s+جلّ\s+ثناؤه\s+في\s+قصة\s+موسى:[^\n]{5,60}\[له\.?"), "قال الله جلّ ثناؤه في قصة موسى: ﴿وَأَشْرِكْهُ فِي أَمْرِي﴾ [طه: 32]."),
    (re.compile(r"تعالى:\s*وم\s*7\s*2\s*بَلِكَ[\s\S]{10,160}حَكِمُ\s*ب\s*07"), "تعالى: ﴿وَمَا أَرْسَلْنَا مِن قَبْلِكَ مِن رَّسُولٍ وَلَا نَبِيٍّ إِلَّا إِذَا تَمَنَّى أَلْقَى الشَّيْطَانُ فِي أُمْنِيَّتِهِ فَيَنسَخُ اللَّهُ مَا يُلْقِي الشَّيْطَانُ ثُمَّ يُحْكِمُ اللَّهُ آيَاتِهِ وَاللَّهُ عَلِيمٌ حَكِيمٌ﴾ [الحج: 52]."),
]


NASHAA_ORNAMENT_PARA_RE = re.compile(
    r"(?:سسا|سساً|ليسا|مسا|سينا|سيا|مسيسسا|مسبسسا|مللببسسا|للمستنا|للمبسسا|سساسا|"
    r"زوبزار|بكار|يتزار|تزار|جزار|ال\s*:?\s*[صس]ال?$|ل\s+[صس]ا$|"
    r"بي\s*--\s*الب|بي\s*-\s*الأب|رب[قط]?\s*-?\s*(?:لي|الب)|ب\s*--\s*لي|"
    r"بي\s+لب|بي\s*--|ب\s+لب|^بي\.?ب$|^رم(?:\s+\d+)?$|^بو\s+\d+$|^7\s+الى$|^(?:لي|ري|حي|ّ?\s*الب)$)"
)


def strip_nashaa_ornament_paras(text: str) -> str:
    """Remove standalone decorative divider OCR lines (`سسا`/`مسا`/`ال سا`/`ربق لي`) while preserving any {{FN:n}} markers."""
    out: list[str] = []
    for para in re.split(r"\n\n+", text):
        p = para.strip()
        if not p:
            continue
        plain = re.sub(r"\{\{FN:\d+\}\}", "", p).strip()
        if (
            len(plain) <= 32
            and not re.search(r"(?:ابن\s+التلمساني|الطوفي|المطلب|المسألة|المبحث|قال|تعالى)", plain)
            and NASHAA_ORNAMENT_PARA_RE.search(plain)
        ):
            # Preserve any {{FN:n}} marker by attaching it to the preceding paragraph!
            fns = re.findall(r"\{\{FN:\d+\}\}", p)
            if fns and out:
                out[-1] = out[-1].rstrip() + "".join(fns)
            continue
        out.append(p)
    return "\n\n".join(out)


def is_text_truncated(text: str) -> tuple[bool, str]:
    """Check whether an entry's final sentence is incomplete or ends on a dangling connector."""
    s = re.sub(r"\{\{FN:\d+\}\}", "", text).strip()
    if not s:
        return True, "empty"
    last_para = [p.strip() for p in re.split(r"\n\n+", s) if p.strip()][-1]
    # Remove trailing punctuation for word inspection
    words = re.findall(r"[\u0621-\u064A]+", strip_diac(last_para))
    if not words:
        return True, "no_arabic_words"
    last_w = words[-1]
    if last_w in DANGLING_END_WORDS:
        return True, f"dangling_word:{last_w}"
    # Check ending punctuation
    if not re.search(r"[\.\!\؟\)\»\]﴾]$", last_para):
        # Allow short complete headings or `اهـ` / `والله أعلم` / `بإذن الله` / `إلخ`
        if re.search(r"(?:اهـ|إلخ|أعلم|تعالى|بإذن\s+الله|المذكور|السابق)$", strip_diac(last_para)):
            return False, ""
        return True, f"no_terminal_punct:{last_para[-25:]}"
    return False, ""


def apply_ngram_contextual_fixes(text: str, lm: ContextualLM, stats: Counter[str], book_key: str) -> str:
    """Apply high-precision N-gram verified contextual swaps (e.g. هر/هز->هو, لا يح->لا يصح, زيل->زيد)."""
    # Protect Qur'anic blocks, {{FN:n}}, and Sano English
    saved: list[str] = []

    def _sv(m: re.Match[str]) -> str:
        saved.append(m.group(0))
        return f"\uE200{len(saved)-1}\uE201"

    p = re.sub(r"﴿[^﴾]+﴾(?:\s*\[[^\[\]]+:\s*\d+(?:–\d+)?\])?", _sv, text)
    p = re.sub(r"\{\{FN:\d+\}\}", _sv, p)
    if book_key == "sano":
        p = re.sub(r"\([A-Za-z][A-Za-z0-9\s,\-\/'\.;:&]{2,}\)", _sv, p)

    # Targeted high-confidence contextual patterns verified with LM
    SAFE_SWAPS: dict[str, list[str]] = {
        "هر": ["هو"],
        "هز": ["هو"],
        "يح": ["يصح"],
        "زيل": ["زيد"],
        "كن": ["كل"],
    }

    tok_re = re.compile(r"[\u0621-\u064A\u064B-\u065F]+")
    matches = list(tok_re.finditer(p))
    if not matches:
        for i, tok in enumerate(saved):
            p = p.replace(f"\uE200{i}\uE201", tok)
        return p

    norm_toks = [norm_word(m.group(0)) for m in matches]
    replacements: list[tuple[int, int, str]] = []
    for i, m in enumerate(matches):
        nw = norm_toks[i]
        cands = SAFE_SWAPS.get(nw)
        if not cands:
            continue
        left = norm_toks[i - 1] if i > 0 and (m.start() - matches[i - 1].end()) <= 3 else None
        right = norm_toks[i + 1] if i + 1 < len(matches) and (matches[i + 1].start() - m.end()) <= 3 else None
        if not left and not right:
            continue
        cur_sc = lm.score_replacement(left, nw, right)
        best_c = None
        best_gain = 0.0
        for cand in cands:
            gain = lm.score_replacement(left, norm_word(cand), right) - cur_sc
            if gain > best_gain:
                best_gain = gain
                best_c = cand
        # Strict high-precision gain threshold (>= 4.0 log-likelihood ratio!)
        if best_c and best_gain >= 4.0:
            replacements.append((m.start(), m.end(), best_c))
            stats[f"{book_key}_ngram_contextual_fixed"] += 1

    if replacements:
        out_parts: list[str] = []
        pos = 0
        for s_i, e_i, rep in replacements:
            out_parts.append(p[pos:s_i])
            out_parts.append(rep)
            pos = e_i
        out_parts.append(p[pos:])
        p = "".join(out_parts)

    for i, tok in enumerate(saved):
        p = p.replace(f"\uE200{i}\uE201", tok)
    return p


def rebuild_sano_entry_complete(
    old_entry: dict[str, Any],
    clean_pages: dict[int, dict[str, Any]],
) -> tuple[dict[str, Any], bool]:
    """
    Reconstruct a Sano entry cleanly from `sano_clean_pages.jsonl` WITH full
    cross-page completion up to the next bold Sano headword (`«EN:...»`),
    eliminating premature mid-sentence truncation!
    """
    pages_str = str(old_entry.get("pages", ""))
    heading = str(old_entry.get("heading", ""))
    old_text = str(old_entry.get("text", ""))
    old_norm_full = norm_ar(old_text)
    ranges = parse_page_ranges(pages_str)

    if not ranges:
        cleaned = [deep_clean_arabic_line(l, "sano") for l in old_text.splitlines()]
        return {"heading": deep_clean_heading(heading), "pages": pages_str, "text": reflow_paragraphs([l for l in cleaned if l], "sano")}, False

    old_paras = [p.strip() for p in re.split(r"\n\n+", old_text) if p.strip()]
    start_sig = " ".join(old_paras[:2])[:240] if old_paras else heading
    h_norm = norm_ar(heading)

    all_rebuilt_lines: list[str] = []
    recovered_continuation = False
    actual_max_page = 0

    for r_idx, (lo, hi) in enumerate(ranges):
        if r_idx > 0 and all_rebuilt_lines:
            all_rebuilt_lines.extend(["", "---", ""])

        # Allow extending to `hi + 1` if entry continues across the page break!
        max_scan_page = min(482, hi + 1)
        stopped = False

        for pg in range(lo, max_scan_page + 1):
            if stopped:
                break
            rec = clean_pages.get(pg)
            if not rec or not rec.get("body", "").strip():
                continue

            raw_lines = rec["body"].splitlines()
            s_idx = 0
            e_idx = len(raw_lines)

            # On start page `lo`, locate the exact bold headword line for this entry
            if pg == lo:
                # First try exact match on a line containing `«EN:` whose Arabic headword matches `heading`
                found_s = None
                if h_norm:
                    h_words = [w for w in h_norm.split() if len(w) >= 2]
                    for li, ln in enumerate(raw_lines):
                        if "«EN:" in ln:
                            ar_head = norm_ar(ln.split("«EN:", 1)[0].split(":", 1)[0])
                            if ar_head == h_norm or (h_words and all(w in ar_head for w in h_words) and len(ar_head) <= len(h_norm) + 8):
                                found_s = li
                                break
                if found_s is None:
                    found_s = find_slice_line_index(raw_lines, start_sig, from_end=False)
                if found_s is None and heading:
                    found_s = find_slice_line_index(raw_lines, heading, from_end=False)
                if found_s is not None:
                    s_idx = found_s

            # On continuation page `pg == hi + 1`: ONLY include lines BEFORE the first `«EN:` headword
            # if either (a) we haven't hit a new headword yet AND the previous page ended mid-entry!
            if pg > hi:
                # Check if lines so far already ended cleanly at a next headword on page `hi`
                prev_joined = reflow_paragraphs(all_rebuilt_lines, "sano")
                trunc, _ = is_text_truncated(prev_joined)
                if not trunc:
                    # Also check if page `hi + 1` starts with prose BEFORE any `«EN:` headword —
                    # if `raw_lines[0]` is NOT a headword (`«EN:` not in first non-empty line), it belongs to the preceding entry on `hi`!
                    first_nonempty = next((l.strip() for l in raw_lines if l.strip()), "")
                    if "«EN:" in first_nonempty:
                        break
                    # Check if the previous page `hi` ALREADY ended at a different entry (so `pg` belongs to that other entry)
                    # We know we are still at the bottom of `hi` iff `stopped` is False!
                    # Double check: on `hi`, did we reach `len(raw_lines)`? Yes, because `stopped` is False!
                    # Wait: if `trunc` is False AND `raw_lines[0]` starts a new `• ` bullet (not a headword), it ALSO belongs to our entry!
                # Stop strictly before the FIRST `«EN:` headword on `hi + 1`
                first_en = None
                for chk_i, chk_ln in enumerate(raw_lines):
                    if "«EN:" in chk_ln:
                        first_en = chk_i
                        break
                if first_en == 0:
                    break
                if first_en is not None:
                    e_idx = first_en
                    stopped = True
                if e_idx > 0:
                    recovered_continuation = True

            # Scan from `s_idx + (1 if pg == lo else 0)` for the NEXT bold headword (`«EN:`) OR letter divider (`حرف ...`)
            scan_start = (s_idx + 1) if pg == lo else 0
            for chk_i in range(scan_start, e_idx):
                chk_ln = raw_lines[chk_i]
                if re.match(r"^\s*حرف\s+[\u0621-\u064A]{2,12}\s*:?\s*$", norm_ar(chk_ln)):
                    e_idx = chk_i
                    stopped = True
                    break
                if "«EN:" in chk_ln:
                    ar_head = norm_ar(chk_ln.split("«EN:", 1)[0].split(":", 1)[0])
                    head_words = [w for w in ar_head.split() if len(w) >= 3]
                    if not head_words or not all(w in old_norm_full for w in head_words) or (h_norm and ar_head != h_norm and ar_head not in old_norm_full):
                        e_idx = chk_i
                        stopped = True
                        break
                # Guard against un-translated standalone Sano headwords (`الحوقلة: قول لا حول...`)
                m_col = re.match(r"^\s*([\u0621-\u064A]{3,16}(?:\s+[\u0621-\u064A]{3,14})?)\s*:\s+", strip_diac(chk_ln))
                if m_col and not re.match(r"^(?:مثال|مثاله|مثالها|وهو|وهي|أي|يعني|الأول|الثاني|الثالث|أنواعه|قوله|قال)", strip_diac(m_col.group(1))):
                    cand_h = norm_ar(m_col.group(1))
                    if cand_h and cand_h not in old_norm_full and (not h_norm or cand_h != h_norm):
                        # Only treat as new entry boundary if preceded by blank line or end-of-sentence
                        if chk_i > scan_start and (not raw_lines[chk_i - 1].strip() or re.search(r"[\.\)\»]$", raw_lines[chk_i - 1].strip())):
                            e_idx = chk_i
                            stopped = True
                            break

            # On `pg == hi`, if we did NOT hit a next headword (`not stopped`), check if we extended past `old_text`'s premature end
            if pg == hi and not stopped:
                # We naturally read to the bottom of page `hi`; if `old_text` stopped early on `hi`, mark recovered!
                if e_idx == len(raw_lines):
                    old_tail = norm_ar(old_text[-80:])
                    new_tail = norm_ar(" ".join(raw_lines[max(s_idx, e_idx - 2):e_idx]))
                    if new_tail and old_tail and new_tail not in old_tail:
                        recovered_continuation = True

            sliced = raw_lines[s_idx:e_idx]
            for raw_ln in sliced:
                if not raw_ln.strip():
                    all_rebuilt_lines.append("")
                    continue
                cl = deep_clean_arabic_line(raw_ln, "sano")
                if cl:
                    all_rebuilt_lines.append(cl)
            if sliced:
                actual_max_page = max(actual_max_page, pg)
            all_rebuilt_lines.append("")

    final_body = reflow_paragraphs(all_rebuilt_lines, "sano")
    # Update pages_str if we genuinely extended onto `hi + 1`
    updated_pages = pages_str
    if len(ranges) == 1 and actual_max_page > ranges[0][1]:
        updated_pages = f"ص {ranges[0][0]}–{actual_max_page}"

    return {
        "heading": deep_clean_heading(heading),
        "pages": updated_pages,
        "text": final_body,
    }, recovered_continuation


def rebuild_shamil_or_nashaa_complete(
    book_key: str,
    old_entry: dict[str, Any],
    clean_pages: dict[int, dict[str, Any]],
) -> tuple[dict[str, Any], bool]:
    """
    Reconstruct a Shamil or Nashaa entry cleanly with separated Tahbir footnotes,
    extending to the natural sentence end (without stopping mid-sentence!) while
    stopping strictly before any new section (`المبحث` / `الفصل` / `الباب`).
    """
    pages_str = str(old_entry.get("pages", ""))
    heading = str(old_entry.get("heading", ""))
    old_text = str(old_entry.get("text", ""))
    ranges = parse_page_ranges(pages_str)

    if not ranges:
        cleaned_lines = [deep_clean_arabic_line(l, book_key) for l in old_text.splitlines()]
        cleaned_lines, extra_fns = extract_residual_inline_footnotes([l for l in cleaned_lines if l])
        body = reflow_paragraphs(cleaned_lines, book_key)
        fn_objs = []
        if extra_fns:
            body, fn_objs, _ = align_page_footnotes(
                body,
                [{"num": i + 1, "text": deep_clean_footnote_text(f["text"])} for i, f in enumerate(extra_fns)],
                0, 1,
            )
        out = {"heading": deep_clean_heading(heading), "pages": pages_str, "text": body}
        if fn_objs:
            out["footnotes"] = fn_objs
        return out, False

    old_clean_for_sig = _strip_old_trailing_footnotes(old_text)
    old_paras = [p.strip() for p in re.split(r"\n\n+", old_clean_for_sig) if p.strip()]
    start_sig = " ".join(old_paras[:2])[:260] if old_paras else heading
    end_sig = " ".join(old_paras[-2:])[-260:] if old_paras else ""

    all_rebuilt_lines: list[str] = []
    all_footnotes: list[dict[str, Any]] = []
    next_fn_num = 1
    recovered_continuation = False

    for r_idx, (lo, hi) in enumerate(ranges):
        if r_idx > 0 and all_rebuilt_lines:
            all_rebuilt_lines.extend(["", "---", ""])

        stopped_range = False
        for pg in range(lo, hi + 1):
            if stopped_range:
                break
            rec = clean_pages.get(pg)
            if not rec or not rec.get("body", "").strip():
                continue

            raw_lines = rec["body"].splitlines()
            s_idx = 0
            e_idx = len(raw_lines)

            if book_key == "nashaa" and pg > lo:
                for chk_i, chk_ln in enumerate(raw_lines):
                    n_ln = norm_ar(chk_ln)
                    if re.match(r"^(?:ال)?المبحث\s+", n_ln):
                        nxt_ctx = norm_ar(" ".join(raw_lines[chk_i:chk_i + 3]))
                        h_norm = norm_ar(heading)
                        if not h_norm or h_norm not in nxt_ctx:
                            e_idx = chk_i
                            stopped_range = True
                            break
                if e_idx == 0:
                    break

            if r_idx == 0 and pg == lo:
                found_s = find_slice_line_index(raw_lines, start_sig, from_end=False)
                if found_s is None and heading:
                    found_s = find_slice_line_index(raw_lines, heading, from_end=False)
                if found_s is not None:
                    if found_s > 0:
                        for back in range(found_s - 1, max(-1, found_s - 6), -1):
                            bl = norm_ar(raw_lines[back])
                            if any(k in bl for k in ("المبحث", "الفصل", "الباب")) or (heading and norm_ar(heading) in bl):
                                found_s = back
                    s_idx = found_s

            if not stopped_range and r_idx == len(ranges) - 1 and pg == hi:
                found_e = find_slice_line_index(raw_lines, end_sig, from_end=True)
                if found_e is not None and found_e >= s_idx:
                    e_idx = min(len(raw_lines), found_e + 1)
                    # Continue to the end of the current paragraph AND complete any unfinished sentence!
                    while e_idx < len(raw_lines):
                        nxt_l = raw_lines[e_idx].strip()
                        if not nxt_l:
                            # Check if current accumulated text ends mid-sentence before stopping at blank line
                            cur_tail = " ".join(l.strip() for l in raw_lines[max(s_idx, e_idx - 2):e_idx] if l.strip())
                            trunc, _ = is_text_truncated(cur_tail)
                            if not trunc:
                                break
                            e_idx += 1
                            continue
                        n_nxt = norm_ar(nxt_l)
                        if book_key == "nashaa" and re.search(r"^المبحث\s+", n_nxt):
                            break
                        if book_key == "shamil" and re.match(r"^(?:الفصل|المبحث|الباب|ثانياً|أولاً|ثالثاً)\s+", n_nxt):
                            break
                        e_idx += 1
                        # Stop right after completing the sentence if we passed a blank line
                        if re.search(r"[\.\!\؟\»\)]$", nxt_l) and e_idx > found_e + 2:
                            recovered_continuation = True
                            break

            sliced_raw = raw_lines[s_idx:e_idx]
            cleaned_page_lines: list[str] = []
            for raw_ln in sliced_raw:
                if not raw_ln.strip():
                    cleaned_page_lines.append("")
                    continue
                cl = deep_clean_arabic_line(raw_ln, book_key)
                if cl:
                    cleaned_page_lines.append(cl)

            cleaned_page_lines, extra_fns = extract_residual_inline_footnotes(cleaned_page_lines)

            page_fns_raw = list(rec.get("footnotes") or []) + extra_fns
            cleaned_fns = []
            for f in page_fns_raw:
                ft = deep_clean_footnote_text(str(f.get("text", "")))
                if ft and len(re.findall(r"[\u0621-\u064A]", ft)) >= 2:
                    cleaned_fns.append({"num": int(f.get("num", len(cleaned_fns) + 1)), "text": ft})

            is_partial = (s_idx > 0) or (e_idx < len(raw_lines))
            if is_partial and cleaned_fns:
                before_marks = "\n".join(raw_lines[:s_idx]).count("{{FN_MARK}}")
                inside_marks = "\n".join(sliced_raw).count("{{FN_MARK}}")
                after_marks = "\n".join(raw_lines[e_idx:]).count("{{FN_MARK}}")
                total_marks = before_marks + inside_marks + after_marks
                if total_marks > 0 and inside_marks == 0:
                    cleaned_fns = []
                elif total_marks == len(cleaned_fns):
                    cleaned_fns = cleaned_fns[before_marks:before_marks + inside_marks]
                elif inside_marks > 0 and inside_marks < len(cleaned_fns):
                    start_fn_i = min(before_marks, max(0, len(cleaned_fns) - inside_marks))
                    cleaned_fns = cleaned_fns[start_fn_i:start_fn_i + inside_marks]

            page_body_joined = "\n".join(cleaned_page_lines)
            aligned_body, page_fn_objs, next_fn_num = align_page_footnotes(
                page_body_joined, cleaned_fns, pg, next_fn_num
            )
            all_footnotes.extend(page_fn_objs)
            all_rebuilt_lines.extend(aligned_body.splitlines())
            all_rebuilt_lines.append("")

        # Cross-page sentence completion for Shamil & Nashaa: if the entry ended mid-sentence at the bottom
        # of page `hi` (dangling word or comma/semicolon), read the finishing paragraph from page `hi + 1`!
        if not stopped_range and r_idx == len(ranges) - 1:
            cur_body_preview = reflow_paragraphs(all_rebuilt_lines, book_key)
            cur_clean = re.sub(r"\{\{FN:\d+\}\}", "", cur_body_preview).strip()
            last_p = [p.strip() for p in re.split(r"\n\n+", cur_clean) if p.strip()][-1] if cur_clean else ""
            last_ws = re.findall(r"[\u0621-\u064A]+", strip_diac(last_p))
            needs_next_page = bool(
                last_p and (
                    re.search(r"[،؛:]$", last_p)
                    or (not re.search(r"[\.\!\؟\)\»\]﴾]$", last_p) and last_ws and last_ws[-1] in DANGLING_END_WORDS)
                )
            )
            nxt_rec = clean_pages.get(hi + 1) if needs_next_page else None
            if nxt_rec and nxt_rec.get("body", "").strip():
                nxt_lines = nxt_rec["body"].splitlines()
                # Take lines strictly from the opening continuation paragraph of `hi + 1` (stop before blank line or new section!)
                cont_raw: list[str] = []
                for nl in nxt_lines:
                    ns = nl.strip()
                    if not ns:
                        if cont_raw:
                            break
                        continue
                    # Skip tiny page-top ornament/tassel lines (`مما`, `ار سيا`, `اا`) before the real continuation starts
                    if not cont_raw and len(strip_diac(ns)) <= 12 and not re.search(r"[\.\!\؟]$", ns):
                        continue
                    n_norm = norm_ar(ns)
                    if re.match(r"^(?:المبحث|الفصل|الباب|المطلب|ثانياً|أولاً|ثالثاً|التعريف\s+الثاني|الدليل\s+الثاني|النوع\s+الثاني|القسم\s+الثاني)\b", n_norm):
                        break
                    cont_raw.append(ns)
                    if re.search(r"[\.\!\؟\»]$", ns) and len(" ".join(cont_raw)) >= 35:
                        break
                if cont_raw:
                    cont_clean = [deep_clean_arabic_line(l, book_key) for l in cont_raw]
                    cont_clean = [l for l in cont_clean if l]
                    if cont_clean:
                        # Strip {{FN_MARK}} on borrowed continuation snippet (avoid orphan footnotes from next page)
                        cont_clean = [l.replace("{{FN_MARK}}", "") for l in cont_clean]
                        # Trim last blank line from all_rebuilt_lines so continuation joins smoothly onto the broken sentence!
                        while all_rebuilt_lines and not all_rebuilt_lines[-1].strip():
                            all_rebuilt_lines.pop()
                        all_rebuilt_lines.extend(cont_clean)
                        all_rebuilt_lines.append("")
                        recovered_continuation = True

    final_body = reflow_paragraphs(all_rebuilt_lines, book_key)
    final_body = final_body.replace("{{FN_MARK}}", "")
    final_body, ordered_fns = compact_footnote_parity(final_body, all_footnotes)

    out_entry: dict[str, Any] = {
        "heading": deep_clean_heading(heading),
        "pages": pages_str,
        "text": final_body,
    }
    if ordered_fns:
        out_entry["footnotes"] = ordered_fns
    return out_entry, recovered_continuation


def build_verified_book(book_key: str) -> dict[str, Any]:
    raw_u = USUL_TERMS_JS.read_text(encoding="utf-8")
    m = re.search(r"(?:window\.|const\s+)USUL_TERMS\s*=\s*", raw_u)
    usul_terms, _ = json.JSONDecoder().raw_decode(raw_u, m.end())
    term_names = {str(t["id"]): t["term"] for t in usul_terms}

    raw_orig = ORIG_JS.read_text(encoding="utf-8")
    orig_src = json.loads(raw_orig.split("window.TERMS_SOURCES_DATA = ", 1)[1].rstrip(";\n"))
    old_terms: dict[str, dict[str, Any]] = orig_src["terms"]

    clean_pages = load_clean_jsonl(JSONL_FILES[book_key])
    print(f"[{book_key}] Loaded {len(clean_pages)} extracted pages from {JSONL_FILES[book_key].name}", flush=True)

    q_restorer = QuranVerseRestorer()
    lex_restorer = LexicalRestorer(LEXICON_PATH)
    lm = ContextualLM(LM_OUT)

    # Step 1: Reconstruct all entries with cross-page completeness recovery
    entries: dict[str, dict[str, Any]] = {}
    recovered_ids: list[str] = []
    for tid, row in old_terms.items():
        if book_key not in row or not isinstance(row[book_key], dict):
            continue
        if book_key == "sano":
            ent, rec_flag = rebuild_sano_entry_complete(row[book_key], clean_pages)
        else:
            ent, rec_flag = rebuild_shamil_or_nashaa_complete(book_key, row[book_key], clean_pages)
        ent["termId"] = tid
        ent["term"] = term_names.get(tid, "")
        ent["recoveredContinuation"] = rec_flag
        if rec_flag:
            recovered_ids.append(tid)
        entries[tid] = ent

    # Preload Hunspell on all unique Arabic words across this book
    all_words: set[str] = set()
    for ent in entries.values():
        for w in re.findall(r"[\u0621-\u064A]{2,}", strip_diac(ent.get("text", ""))):
            all_words.add(w)
        for fn in ent.get("footnotes") or []:
            for w in re.findall(r"[\u0621-\u064A]{2,}", strip_diac(fn.get("text", ""))):
                all_words.add(w)
    print(f"[{book_key}] Preloading Hunspell-ar on {len(all_words):,} unique words...", flush=True)
    lex_restorer.preload_hunspell(all_words)

    # Step 2: Apply Qur'an Verse Restorer + Contextual Phrase Fixes + N-gram LM + LexicalRestorer + Footnote Parity
    ctx_stats: Counter[str] = Counter()
    for tid, ent in entries.items():
        body = ent.get("text", "")
        # Pre-pass Qur'an restoration (catches raw bracketed Uthmani OCR before symbols are stripped)
        body = q_restorer.restore_text(body)
        # Curated contextual phrase repairs
        for pat, repl in CONTEXTUAL_PHRASE_FIXES:
            body = pat.sub(repl, body)
        # Round-2 LexicalRestorer (protects ﴿...﴾, {{FN:n}}, and Sano English!)
        body = lex_restorer.clean_text(body, book_key, is_footnote=False)
        # Post-pass Qur'an restoration (catches any verse whose brackets/quotes normalized after Round-2!)
        body = q_restorer.restore_text(body)
        # Contextual N-gram disambiguation
        body = apply_ngram_contextual_fixes(body, lm, ctx_stats, book_key)
        # Final curated phrase pass & guaranteed per-paragraph guillemet balance after Qur'an restoration!
        for pat, repl in CONTEXTUAL_PHRASE_FIXES:
            body = pat.sub(repl, body)
        if book_key == "nashaa":
            body = strip_nashaa_ornament_paras(body)
        balanced_paras = []
        for para in re.split(r"\n\n+", body):
            para = para.strip()
            if para:
                if para.count("«") != para.count("»"):
                    para = lex_restorer._balance_paragraph_guillemets(para)
                balanced_paras.append(re.sub(r"[ \t]{2,}", " ", para).strip())
        body = "\n\n".join(balanced_paras).strip()

        cleaned_fns: list[dict[str, Any]] = []
        for fn in ent.get("footnotes") or []:
            ft = str(fn.get("text", ""))
            ft = q_restorer.restore_text(ft)
            for pat, repl in CONTEXTUAL_PHRASE_FIXES:
                ft = pat.sub(repl, ft)
            ft = lex_restorer.clean_text(ft, book_key, is_footnote=True)
            ft = q_restorer.restore_text(ft)
            ft = apply_ngram_contextual_fixes(ft, lm, ctx_stats, book_key)
            if ft.strip():
                fcopy = dict(fn)
                fcopy["text"] = ft.strip()
                cleaned_fns.append(fcopy)

        body, cleaned_fns = compact_footnote_parity(body, cleaned_fns)
        ent["text"] = body
        if cleaned_fns:
            ent["footnotes"] = cleaned_fns
        elif "footnotes" in ent:
            del ent["footnotes"]

    # Step 3: Save archival JSON + human-readable TXT in `sources/verified_terms_books/`
    VERIFIED_DIR.mkdir(parents=True, exist_ok=True)
    book_meta = orig_src["meta"]["books"].get(book_key, {})
    total_fns = sum(len(e.get("footnotes") or []) for e in entries.values())
    trunc_remaining = []
    for tid, ent in entries.items():
        tr, reason = is_text_truncated(ent["text"])
        if tr:
            trunc_remaining.append({"termId": tid, "term": ent["term"], "pages": ent["pages"], "reason": reason})

    payload = {
        "meta": {
            "bookKey": book_key,
            "title": book_meta.get("title", book_key),
            "author": book_meta.get("author", ""),
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "totalEntries": len(entries),
            "totalFootnotes": total_fns,
            "recoveredContinuationsCount": len(recovered_ids),
            "recoveredTermIds": recovered_ids,
            "quranVersesRestored": q_restorer.restored_count,
            "lexicalStats": dict(lex_restorer.stats),
            "contextualStats": dict(ctx_stats),
            "truncatedRemainingCount": len(trunc_remaining),
        },
        "entries": entries,
    }

    out_json = VERIFIED_DIR / f"{book_key}_verified.json"
    out_txt = VERIFIED_DIR / f"{book_key}_verified.txt"
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    txt_lines: list[str] = [
        f"# {payload['meta']['title']} — {payload['meta']['author']}",
        f"# إجمالي المداخل: {len(entries)} | إجمالي الحواشي المفصولة: {total_fns} | الآيات المصححة: {q_restorer.restored_count}",
        "=" * 72,
        "",
    ]
    for tid in sorted(entries, key=lambda x: int(x)):
        ent = entries[tid]
        txt_lines.append(f"## [{tid}] {ent['term']} — ({ent['heading']}) [{ent['pages']}]")
        txt_lines.append(ent["text"])
        if ent.get("footnotes"):
            txt_lines.append("  --- الحواشي ---")
            for fn in ent["footnotes"]:
                txt_lines.append(f"  ({fn['num']}) [{fn.get('page', '')}] {fn['text']}")
        txt_lines.append("")
    out_txt.write_text("\n".join(txt_lines), encoding="utf-8")

    print(
        f"[{book_key}] SAVED {out_json.name} ({out_json.stat().st_size/1024:.1f} KB) + {out_txt.name}\n"
        f"  entries={len(entries)}, footnotes={total_fns}, recovered_continuations={len(recovered_ids)}, "
        f"quran_restored={q_restorer.restored_count}, ngram_fixes={dict(ctx_stats)}, "
        f"truncated_remaining={len(trunc_remaining)}"
    )
    if trunc_remaining:
        print(f"  Sample remaining truncated ({len(trunc_remaining)}):")
        for tr in trunc_remaining[:12]:
            print(f"    #{tr['termId']} {tr['term']} ({tr['pages']}): {tr['reason']}")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--book", required=True, choices=["sano", "shamil", "nashaa", "all"])
    args = parser.parse_args()
    books = ["sano", "shamil", "nashaa"] if args.book == "all" else [args.book]
    for bk in books:
        build_verified_book(bk)
    return 0


if __name__ == "__main__":
    sys.exit(main())
