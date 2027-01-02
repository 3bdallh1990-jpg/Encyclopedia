#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
مصدّر الكتاب الإلكتروني الفاخر (PDF عبر XeLaTeX بمحاذاة عربية أصيلة True RTL):
  «ترتيب قواعد ابن اللحام»
  القواعد والفوائد الأصولية على ترتيب أبواب مختصر التحرير — النسخة المعتمدة في موسوعة الأصول الحنبلية
  إعداد: عبد الله أحمد الحريتي

الضوابط المنهجية والإخراجية:
  1. يقرأ حصرياً من النسخة المنقّاة المعتمدة في الموسوعة (data/qawaid_ibn_lahham/web_chunks/)
     دون أي تعديل على ملفات الموقع أو واجهته التفاعلية أو sw.js.
  2. يستبعد تماماً: مقدمة المؤلف ابن اللحّام (intro)، ومقدمة دراسة المحققين، وفهارس طبعة الرشد.
  3. صفحة ١: غلاف عربي فاخر بهوية «موسوعة الأصول الحنبلية» (دون أي صفحة فارغة سابقة).
  4. صفحة ٢ وما يليها: «مقدمة العمل» (فقرات نثرية وعناصر مرقمة بمحاذاة اليمين دون أي جداول).
  5. متن القواعد والفصول والفوائد مرتّباً على الأبواب الموضوعية التسعة وفق «مختصر التحرير» (٧١ قسماً):
     - فواصل أبواب مؤطّرة أنيقة للأبواب التسعة.
     - توسيط عناوين الأبواب وعناوين القواعد الرئيسة مع منع العناوين اليتيمة (\needspace).
     - محاذاة العناوين الفرعية والفروع والنصوص يميناً.
     - خلوّ تام من شارات [ص X] وأقواس مقابلة المخطوط [...] وسطر أرقام صفحات الطبعة السابقة.
     - تمييز الآيات القرآنية ﴿...﴾ بخط المصحف (Amiri Quran) ولون أخضر تراثي هادئ.
     - حواشٍ علمية مضبوطة الاتجاه أسفل كل صفحة بترقيم نظيف متجدد لكل صفحة (١، ٢، ٣...).
  6. آخر الكتاب: «فهرس الموضوعات» الهرمي المفصّل بأرقام الصفحات الصحيحة + PDF Bookmarks مطابقة.
  7. ثلاث تمريرات XeLaTeX مستقرة (٠ مراجع غير معرّفة، ٠ تحذيرات اتجاه RTL) وتنظيف تلقائي للملفات المؤقتة.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CHUNKS_DIR = REPO_ROOT / "data" / "qawaid_ibn_lahham" / "web_chunks"
MANIFEST_PATH = CHUNKS_DIR / "manifest.json"
DEFAULT_OUT_PDF = REPO_ROOT / "exports" / "tartib_qawaid_ibn_lahham.pdf"

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
FN_TAG_RE = re.compile(r"\[\[fn:([^\]]+)\]\]")
QURAN_SPAN_RE = re.compile(r"(﴿[^﴿﴾]+﴾)")
LATIN_RUN_RE = re.compile(r"([A-Za-z][A-Za-z0-9@._:/\- ]*[A-Za-z0-9])")

TEX_ESCAPE_MAP = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "$": r"\$",
    "&": r"\&",
    "%": r"\%",
    "#": r"\#",
    "_": r"\_",
    "^": r"\textasciicircum{}",
    "~": r"\textasciitilde{}",
}

BAB_ORDINALS = {
    1: "الباب الأول",
    2: "الباب الثاني",
    3: "الباب الثالث",
    4: "الباب الرابع",
    5: "الباب الخامس",
    6: "الباب السادس",
    7: "الباب السابع",
    8: "الباب الثامن",
    9: "الباب التاسع",
}

# العناوين الفرعية القصيرة داخل المتن (تُحاذى يميناً بتمييز واضح مع منع اليتم)
SUBHEAD_RE = re.compile(
    r"^(?:"
    r"مسألة|مسائل\s+من\s+ذلك|فصل|تنبيه|تتمة|فرع|فائدة|فوائد\s+أصولية|"
    r"المسألة\s+(?:الأولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة|السابعة)|"
    r"الفرع\s+(?:الأول|الثاني|الثالث|الرابع|الخامس)|"
    r"حرف\s+\S+|\(حرف\s+\S+\)|"
    r"أولاً\s*[:：\-]|ثانياً\s*[:：\-]|ثالثاً\s*[:：\-]|رابعاً\s*[:：\-]|خامساً\s*[:：\-]|"
    r"وهذه\s+الفوائد\s+الملحقة"
    r")(?:\s*[:：\-]|$|\s)"
)

# مطالع الفروع والمسائل المرقّمة داخل القاعدة (تُبرز مقدمتها بوضوح مع محاذاة يمينية أصيلة)
BRANCH_LEAD_RE = re.compile(
    r"^("
    r"[٠-٩0-9]{1,3}\s*[-–ـ]\s*(?:و?منها|فائدة|مسألة|فرع)?\s*:?"
    r"|\(\s*[أابجدهوزحطيكلمنسعفصقرشتثخذضظغـ]{1,2}\s*\)\s*(?:و?منها)?\s*:?"
    r")(\s+.*)$"
)

# السطر الافتتاحي المكرر الصرف لعنوان القاعدة (مثل «القاعدة الثانية» قبل نص القاعدة)
REDUNDANT_QAIDA_OPENER_RE = re.compile(
    r"^(?:القاعدة|المسألة)\s+\S+(?:\s+\S+){0,3}$"
)

# حواشي معقوفتي العنوان التي لا معنى لبقائها بعد إزالة معقوفات النسخ
BRACKET_ONLY_FN_RE = re.compile(r"^\s*ما\s+بين\s+المعقوفتين\s+ليس\s+في\s+أي\s+من\s+النسخ\s+المخطوطة")


def to_ar_num(val: int | str) -> str:
    return str(val).translate(AR_DIGITS)


def tex_esc(text: str) -> str:
    """Escape LaTeX special characters, wrap any Latin run in \\LR{}, and use Arabic-Indic digits."""
    s = str(text or "")
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = s.replace("\u200f", "").replace("\u200e", "").replace("\ufeff", "")
    parts = LATIN_RUN_RE.split(s)
    out: list[str] = []
    for idx, seg in enumerate(parts):
        if not seg:
            continue
        esc = "".join(TEX_ESCAPE_MAP.get(ch, ch) for ch in seg)
        if idx % 2 == 1:
            out.append(r"\LR{" + esc + r"}")
        else:
            out.append(esc.translate(AR_DIGITS))
    return "".join(out)


def bookmark_esc(text: str) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    s = s.replace("\\", "").replace("{", "(").replace("}", ")").replace("#", "").replace("%", "")
    return s.translate(AR_DIGITS)


def style_quran(escaped_text: str) -> str:
    """Style Qur'anic ﴿...﴾ spans in Amiri Quran dark heritage green."""
    return QURAN_SPAN_RE.sub(lambda m: r"\quran{" + m.group(1) + r"}", escaped_text)


def tex_inline(text: str) -> str:
    return style_quran(tex_esc(text))


def ar_items_count_label(n: int, theme_order: int) -> str:
    if theme_order == 9:
        if n == 3:
            return "يضم ثلاث فوائد فقهية وتخريجية ملحقة"
        return f"يضم {to_ar_num(n)} فوائد ملحقة"
    if n == 1:
        return "يضم قاعدةً أصوليةً واحدة"
    if n == 2:
        return "يضم قاعدتَين أصوليتَين"
    if 3 <= n <= 10:
        return f"يضم {to_ar_num(n)} قواعد أصولية"
    if theme_order == 7:
        return f"يضم {to_ar_num(n)} قسماً (فصلاً واثنتي عشرة قاعدةً وفوائدَ أصولية)"
    return f"يضم {to_ar_num(n)} قاعدةً أصولية"


def load_purified_themes_and_sections() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """
    Load the 9 Mukhtasar al-Tahrir themes and their purified sections from web_chunks,
    strictly EXCLUDING `intro` (مقدمة المؤلف ابن اللحام), study_intro, and Rushd indices.
    Also repairs in-memory the two page-split boundaries between the three concluding Fawaid
    so each Faida begins cleanly at its own heading without touching any website files.
    """
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(f"لم يُعثر على فهرس النسخة المنقّاة: {MANIFEST_PATH}")

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    sec_meta_by_id = {s["id"]: s for s in manifest.get("sections", [])}

    sections_by_id: dict[str, dict[str, Any]] = {}
    for sid, meta in sec_meta_by_id.items():
        if sid == "intro":
            continue
        chunk_path = CHUNKS_DIR / meta["chunk_file"]
        chunk = json.loads(chunk_path.read_text(encoding="utf-8"))
        # Deep-copy mutable structures for safe in-memory normalization
        sections_by_id[sid] = {
            "id": chunk["id"],
            "title": chunk["title"],
            "type": chunk.get("type", "qaida"),
            "number": chunk.get("number"),
            "theme_id": chunk["theme_id"],
            "theme_order": chunk["theme_order"],
            "theme_title": chunk["theme_title"],
            "paragraphs": list(chunk.get("paragraphs") or []),
            "footnotes": {k: dict(v) for k, v in (chunk.get("footnotes") or {}).items()},
        }

    # In-memory boundary continuity repair for the 3 concluding Fawaid (zero edits to web_chunks):
    # 1) fawaid_1165.paragraphs[0] is item (جـ) continuing fawaid_1161 before «٢ - فائدة:»
    # 2) fawaid_1190.paragraphs[:5] continues fawaid_1165's closing sentence before «٣ - فائدة:»
    def _transfer_leading_paras(src_id: str, dst_id: str, count: int, join_first: bool = False) -> None:
        if src_id not in sections_by_id or dst_id not in sections_by_id:
            return
        src = sections_by_id[src_id]
        dst = sections_by_id[dst_id]
        if len(src["paragraphs"]) <= count:
            return
        moved = src["paragraphs"][:count]
        src["paragraphs"] = src["paragraphs"][count:]

        # Remap footnote keys for moved paragraphs cleanly onto dst["footnotes"]
        next_dst_num = max((int(k) for k in dst["footnotes"] if k.isdigit()), default=0) + 1
        key_map: dict[str, str] = {}

        def _remap(m: re.Match[str]) -> str:
            nonlocal next_dst_num
            old_k = m.group(1)
            if old_k not in key_map:
                if old_k in src["footnotes"]:
                    new_k = str(next_dst_num)
                    next_dst_num += 1
                    dst["footnotes"][new_k] = dict(src["footnotes"][old_k])
                    dst["footnotes"][new_k]["num"] = int(new_k)
                    key_map[old_k] = new_k
                else:
                    return ""
            return f"[[fn:{key_map[old_k]}]]"

        remapped = [FN_TAG_RE.sub(_remap, p) for p in moved]
        if join_first and dst["paragraphs"] and remapped:
            dst["paragraphs"][-1] = dst["paragraphs"][-1].rstrip() + " " + remapped[0].lstrip()
            dst["paragraphs"].extend(remapped[1:])
        else:
            dst["paragraphs"].extend(remapped)

    if (
        "fawaid_1165" in sections_by_id
        and sections_by_id["fawaid_1165"]["paragraphs"]
        and sections_by_id["fawaid_1165"]["paragraphs"][0].lstrip().startswith("(جـ)")
        and len(sections_by_id["fawaid_1165"]["paragraphs"]) > 1
        and "٢ - فائدة" in sections_by_id["fawaid_1165"]["paragraphs"][1]
    ):
        _transfer_leading_paras("fawaid_1165", "fawaid_1161", 1, join_first=False)

    if (
        "fawaid_1190" in sections_by_id
        and len(sections_by_id["fawaid_1190"]["paragraphs"]) > 5
        and sections_by_id["fawaid_1190"]["paragraphs"][5].strip().startswith("٣ - فائدة")
    ):
        _transfer_leading_paras("fawaid_1190", "fawaid_1165", 5, join_first=True)

    themes: list[dict[str, Any]] = []
    for th in manifest.get("themes", []):
        filtered_ids = [sid for sid in th.get("section_ids", []) if sid != "intro" and sid in sections_by_id]
        themes.append({
            "id": th["id"],
            "order": int(th["order"]),
            "title": th["title"],
            "subtitle": th.get("subtitle", ""),
            "section_ids": filtered_ids,
        })

    return themes, sections_by_id


def format_footnote_tex(fn_text: str) -> str:
    r"""Format a footnote body cleanly for XeLaTeX \footnote{...} (True RTL)."""
    lines = [ln.strip() for ln in str(fn_text or "").splitlines() if ln.strip()]
    return r" \newline ".join(tex_inline(ln) for ln in lines)


def deduplicate_section_fn_tags(lines_list: list[str]) -> list[str]:
    """
    Ensure each footnote ID in a section triggers \\footnote{} only ONCE
    (keeping the LAST occurrence within the same line for bracket-span footnotes,
    or the FIRST occurrence across separate lines), preventing repeated identical
    footnote blocks at the bottom of a printed page.
    """
    # Step 1: within each line, if the same fn_id appears multiple times, keep only its last occurrence
    cleaned_lines: list[str] = []
    for ln in lines_list:
        tags = list(FN_TAG_RE.finditer(ln))
        if len(tags) > 1:
            last_pos: dict[str, int] = {}
            for m in tags:
                last_pos[m.group(1)] = m.start()
            parts: list[str] = []
            cur = 0
            for m in tags:
                fid = m.group(1)
                if m.start() != last_pos[fid]:
                    parts.append(ln[cur : m.start()])
                    cur = m.end()
            parts.append(ln[cur:])
            ln = "".join(parts)
        cleaned_lines.append(ln)

    # Step 2: across lines of the same section, keep only the first occurrence of any repeated fn_id
    seen: set[str] = set()
    final_lines: list[str] = []
    for ln in cleaned_lines:
        def _keep_first(m: re.Match[str]) -> str:
            fid = m.group(1)
            if fid in seen:
                return ""
            seen.add(fid)
            return m.group(0)

        final_lines.append(FN_TAG_RE.sub(_keep_first, ln))
    return final_lines


def render_inline_with_footnotes(
    text: str,
    footnotes_map: dict[str, dict[str, Any]],
    emitted_fns: set[str],
) -> str:
    """Convert a purified matn string with [[fn:N]] markers into XeLaTeX with real \\footnote{}."""
    # Safety net: strip any residual [ص X] or stray brackets from matn (already 0 in web_chunks)
    out: list[str] = []
    pos = 0
    prev_was_fn = False
    for m in FN_TAG_RE.finditer(text):
        chunk = text[pos : m.start()]
        if chunk:
            chunk_clean = chunk.replace("[", "").replace("]", "")
            out.append(tex_inline(chunk_clean))
            prev_was_fn = False
        fid = m.group(1)
        fn_obj = footnotes_map.get(fid)
        if fn_obj and fid not in emitted_fns:
            if prev_was_fn:
                out.append(r"\fnsep{}")
            emitted_fns.add(fid)
            fn_body = format_footnote_tex(fn_obj.get("text", ""))
            if fn_body:
                out.append(r"\footnote{" + fn_body + r"}")
                prev_was_fn = True
        pos = m.end()
    tail = text[pos:]
    if tail:
        tail_clean = tail.replace("[", "").replace("]", "")
        out.append(tex_inline(tail_clean))
    return "".join(out)


def is_subheading_line(line: str) -> bool:
    clean = FN_TAG_RE.sub("", line).strip()
    if not clean or len(clean) > 115:
        return False
    # Exclude full sentences that merely begin with a keyword and run on as prose
    if clean.endswith(".") and len(clean) > 65:
        return False
    return bool(SUBHEAD_RE.match(clean))


def extract_redundant_opener_notes(
    raw_lines: list[str],
    footnotes_map: dict[str, dict[str, Any]],
) -> tuple[list[str], list[str]]:
    """
    If the very first line of a section is merely a redundant short heading like
    «القاعدة الثانية[[fn:1]]» (duplicated beneath the centered Qaida title banner),
    remove the redundant line, drop purely manuscript-bracket notes
    («ما بين المعقوفتين ليس في أي من النسخ المخطوطة»), and return any substantive
    scholarly footnote IDs so they can be preserved cleanly on the title banner.
    """
    if not raw_lines:
        return raw_lines, []
    first = raw_lines[0].strip()
    first_plain = FN_TAG_RE.sub("", first).strip()
    if not REDUNDANT_QAIDA_OPENER_RE.match(first_plain):
        return raw_lines, []

    fn_ids = [m.group(1) for m in FN_TAG_RE.finditer(first)]
    substantive_ids: list[str] = []
    seen_local: set[str] = set()
    for fid in fn_ids:
        if fid in seen_local:
            continue
        seen_local.add(fid)
        fn_obj = footnotes_map.get(fid)
        if not fn_obj:
            continue
        txt = str(fn_obj.get("text", "")).strip()
        if BRACKET_ONLY_FN_RE.match(txt):
            continue
        substantive_ids.append(fid)

    return raw_lines[1:], substantive_ids


def render_section_tex(
    sec: dict[str, Any],
    is_first_in_bab: bool,
) -> list[str]:
    """Render one Qaida / Fasl / Fawaid section into True-RTL XeLaTeX."""
    sid = sec["id"]
    label_id = "sec-" + re.sub(r"[^a-zA-Z0-9_-]", "-", sid)
    title = sec["title"]
    footnotes_map = sec.get("footnotes") or {}

    # Flatten paragraph blocks into clean individual lines (preserving paragraph breaks)
    raw_lines: list[str] = []
    for blk in sec.get("paragraphs") or []:
        for ln in str(blk or "").splitlines():
            s = ln.strip()
            if s:
                raw_lines.append(s)

    raw_lines, title_fn_ids = extract_redundant_opener_notes(raw_lines, footnotes_map)
    raw_lines = deduplicate_section_fn_tags(raw_lines)

    emitted_fns: set[str] = set()
    out: list[str] = []

    if not is_first_in_bab:
        out.append(r"\secdivider")

    # Anti-orphan MUST precede \phantomsection\label\pdfbookmark so bookmark & index page match 100%
    out.append(r"\needspace{6.8\baselineskip}")
    out.append(r"\phantomsection")
    out.append(rf"\label{{{label_id}}}")
    out.append(rf"\pdfbookmark[1]{{{bookmark_esc(title)}}}{{bm-{label_id}}}")

    # Centered main Qaida heading banner (with any substantive title footnotes attached cleanly outside box)
    title_fn_marks = ""
    title_fn_texts: list[str] = []
    for idx_fn, fid in enumerate(title_fn_ids):
        fn_obj = footnotes_map.get(fid)
        if fn_obj and fid not in emitted_fns:
            emitted_fns.add(fid)
            fn_body = format_footnote_tex(fn_obj.get("text", ""))
            if fn_body:
                if idx_fn > 0:
                    title_fn_marks += r"\fnsep{}"
                title_fn_marks += r"\footnotemark{}"
                title_fn_texts.append(r"\footnotetext{" + fn_body + r"}")

    out.append(r"\begin{qaidaheaderbox}")
    out.append(r"  \setRTL\centering")
    out.append(
        r"  {\titlefont\bfseries\fontsize{14.6pt}{23pt}\selectfont\textcolor{burgundy}{"
        + tex_inline(title)
        + r"}}"
        + title_fn_marks
    )
    out.append(r"\end{qaidaheaderbox}")
    out.append(r"\nopagebreak[4]")
    for ft in title_fn_texts:
        out.append(ft)

    for ln in raw_lines:
        # Ornamental divider line "* * *"
        if re.fullmatch(r"[\*\sـ\-]+", ln) and "*" in ln:
            out.append(r"\par\vspace{4pt}\begin{center}\textcolor{gold}{* \quad * \quad *}\end{center}\vspace{4pt}\par")
            continue

        # Right-aligned subheading with anti-orphan protection
        if is_subheading_line(ln):
            rendered = render_inline_with_footnotes(ln, footnotes_map, emitted_fns)
            out.append(
                r"\par\needspace{3.5\baselineskip}\vspace{5pt}"
                r"{\setRTL\raggedleft\setlength{\parindent}{0pt}\noindent"
                r"{\titlefont\bfseries\fontsize{13.4pt}{20.5pt}\selectfont\textcolor{darkburgundy}{"
                + rendered
                + r"}}\par}\nopagebreak[4]\vspace{2pt}"
            )
            continue

        # Right-aligned numbered branch / mas'alah lead-in (e.g., «١ - منها: ...», «( أ ) منها: ...»)
        m_br = BRANCH_LEAD_RE.match(ln)
        if m_br:
            lead_raw, rest_raw = m_br.group(1), m_br.group(2)
            lead_tex = render_inline_with_footnotes(lead_raw, footnotes_map, emitted_fns)
            rest_tex = render_inline_with_footnotes(rest_raw, footnotes_map, emitted_fns)
            out.append(
                r"\par\needspace{2.2\baselineskip}\noindent\hspace*{0.22cm}"
                r"{\bfseries\textcolor{burgundy}{" + lead_tex + r"}}" + rest_tex + "\n"
            )
            continue

        # Standard right-to-left justified scholarly paragraph
        rendered = render_inline_with_footnotes(ln, footnotes_map, emitted_fns)
        out.append(rendered + "\n")

    return out


def build_preamble_tex() -> str:
    return r"""\documentclass[12pt,twoside,openany]{book}
\XeTeXgenerateactualtext=1

% Standard Encyclopedia Heritage Format: 17 x 24 cm Portrait
\usepackage[
  paperwidth=17cm,
  paperheight=24cm,
  top=2.45cm,
  bottom=2.30cm,
  right=1.85cm,
  left=1.85cm,
  headheight=1.05cm,
  headsep=0.45cm,
  footskip=0.95cm
]{geometry}

\usepackage{xcolor}
\usepackage{tikz}
\usepackage{fancyhdr}
\usepackage{needspace}
\usepackage{perpage}
\MakePerPage{footnote}
\usepackage[many]{tcolorbox}
\usepackage[
  unicode,
  hidelinks,
  hyperfootnotes=false,
  bookmarks=true,
  bookmarksnumbered=false,
  bookmarksopen=true,
  bookmarksopenlevel=1,
  pdftitle={ترتيب قواعد ابن اللحام — القواعد والفوائد الأصولية على ترتيب أبواب مختصر التحرير},
  pdfauthor={إعداد: عبد الله أحمد الحريتي — أصل الكتاب: الإمام ابن اللحام الحنبلي (ت ٨٠٣هـ)},
  pdfsubject={النسخة المعتمدة في قسم تخريج الفروع من الأصول — موسوعة الأصول الحنبلية}
]{hyperref}
\usepackage{bookmark}

% Encyclopedia Heritage Palette
\definecolor{burgundy}{HTML}{6B1426}
\definecolor{darkburgundy}{HTML}{4E0D1B}
\definecolor{gold}{HTML}{B08227}
\definecolor{darkgold}{HTML}{845E18}
\definecolor{softgold}{HTML}{E3D0AC}
\definecolor{cream}{HTML}{FAF6EF}
\definecolor{coverbg}{HTML}{FCF9F2}
\definecolor{qurangreen}{HTML}{14532D}
\definecolor{inkblack}{HTML}{181818}
\definecolor{mutedgray}{HTML}{3D3D3D}
\definecolor{rulegray}{HTML}{CBBBA0}

% True RTL Arabic Engine + Mashriq Numerals Everywhere
\usepackage{polyglossia}
\setdefaultlanguage[numerals=mashriq]{arabic}

\newfontfamily\arabicfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{Amiri}
\newfontfamily\titlefont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{Amiri Bold}
\newfontfamily\quranfont[Script=Arabic,Scale=1.0,Color=14532D,Mapping=arabicdigits]{Amiri Quran}
\newfontfamily\hdrfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{Amiri}

% Balanced Heritage Book Typography
\renewcommand{\normalsize}{\fontsize{13.0pt}{21.5pt}\selectfont}
\renewcommand{\small}{\fontsize{11.2pt}{17.8pt}\selectfont}
\renewcommand{\footnotesize}{\fontsize{9.8pt}{15.0pt}\selectfont}
\setlength{\parindent}{0.45cm}
\setlength{\parskip}{2.6pt}
\widowpenalty=2500
\clubpenalty=2500
\displaywidowpenalty=2500
\interfootnotelinepenalty=8000
\raggedbottom
\emergencystretch=2.2em
\tolerance=1600

% Inline Helpers
\newcommand{\quran}[1]{{\quranfont #1}}
\newcommand{\fnsep}{\textsuperscript{\hspace{1.2pt}}}

% True-RTL Bottom-of-Page Footnotes with Right-Aligned Gold Rule & Clean Per-Page Numbering (١، ٢، ٣...)
\setlength{\skip\footins}{10.5pt plus 4pt minus 2pt}
\setlength{\footnotesep}{4.2pt}
\makeatletter
\bidi@autofootnoterulefalse
\renewcommand{\footnoterule}{%
  \kern -3pt
  \hbox to \columnwidth{\beginL\hfill{\color{gold}\rule{4.6cm}{0.65pt}}\endL}%
  \kern 4.5pt
}
\renewcommand{\@makefnmark}{%
  \textsuperscript{\textcolor{burgundy}{\fontsize{8.5pt}{10pt}\selectfont(\@thefnmark)}}%
}
\renewcommand{\@makefntext}[1]{%
  \setRTL\noindent\textcolor{burgundy}{\bfseries(\@thefnmark)}\hspace{4pt}{\color{mutedgray}#1}%
}
\makeatother

% Running Headers (Twin Burgundy + Gold Rules, Strictly True RTL, TextWidth = 13.3 cm)
\newcommand{\currentbab}{مقدمة العمل}
\newcommand{\setcurrentbab}[1]{\gdef\currentbab{#1}}
\newcommand{\bookrunningtitle}{ترتيب قواعد ابن اللحام — موسوعة الأصول الحنبلية}

\newcommand{\oddheaderline}{%
  \begin{tikzpicture}[x=1cm,y=1cm,baseline=0pt]
    \draw[gold,line width=0.65pt] (0,0.045) -- (13.3,0.045);
    \draw[burgundy,line width=1.05pt] (0,-0.045) -- (13.3,-0.045);
    \node[anchor=south east,inner sep=0pt,text=burgundy] at (13.3,0.14) {%
      \RL{\hdrfont\bfseries\fontsize{9.2pt}{12pt}\selectfont\currentbab}%
    };
  \end{tikzpicture}%
}

\newcommand{\evenheaderline}{%
  \begin{tikzpicture}[x=1cm,y=1cm,baseline=0pt]
    \draw[gold,line width=0.65pt] (0,0.045) -- (13.3,0.045);
    \draw[burgundy,line width=1.05pt] (0,-0.045) -- (13.3,-0.045);
    \node[anchor=south west,inner sep=0pt,text=burgundy] at (0.0,0.14) {%
      \RL{\hdrfont\bfseries\fontsize{9.2pt}{12pt}\selectfont\bookrunningtitle}%
    };
  \end{tikzpicture}%
}

\newcommand{\footerpagenum}{%
  \textcolor{gold}{—}\hspace{5pt}\textcolor{burgundy}{\hdrfont\bfseries\fontsize{10.2pt}{13pt}\selectfont\thepage}\hspace{5pt}\textcolor{gold}{—}%
}

\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0pt}
\renewcommand{\footrulewidth}{0pt}
\fancyhead[CO]{\oddheaderline}
\fancyhead[CE]{\evenheaderline}
\fancyfoot[C]{\footerpagenum}

\fancypagestyle{plain}{%
  \fancyhf{}
  \renewcommand{\headrulewidth}{0pt}
  \renewcommand{\footrulewidth}{0pt}
  \fancyfoot[C]{\footerpagenum}
}

% Centered Main Qaida Heading Box (Anti-Orphan, Heritage Double Side Accent)
\newtcolorbox{qaidaheaderbox}{
  enhanced,
  colback=cream,
  colframe=gold,
  boxrule=0.6pt,
  borderline east={2.8pt}{0pt}{burgundy},
  borderline west={2.8pt}{0pt}{burgundy},
  arc=2.5pt,
  top=7.5pt,
  bottom=7.5pt,
  right=11pt,
  left=11pt,
  before skip=8pt,
  after skip=8pt,
  breakable=false
}

% Subtle Ornamental Divider Between Consecutive Qaidas Inside the Same Bab
\newcommand{\secdivider}{%
  \par
  \ifdim\pagegoal<\maxdimen
    \ifdim\pagetotal>2.8cm
      \ifdim\dimexpr\pagegoal-\pagetotal\relax>3.6cm
        \vspace{7pt}\begin{center}%
          \begin{tikzpicture}[x=1cm,y=1cm]
            \draw[gold,line width=0.55pt] (-2.3,0) -- (-0.45,0);
            \draw[gold,line width=0.55pt] (0.45,0) -- (2.3,0);
            \fill[burgundy] (0,0.085) -- (0.085,0) -- (0,-0.085) -- (-0.085,0) -- cycle;
            \fill[gold] (-0.25,0.055) -- (-0.195,0) -- (-0.25,-0.055) -- (-0.305,0) -- cycle;
            \fill[gold] (0.25,0.055) -- (0.305,0) -- (0.25,-0.055) -- (0.195,0) -- cycle;
          \end{tikzpicture}%
        \end{center}\vspace{4pt}%
      \fi
    \fi
  \fi
}

% End-of-Book Hierarchical Index Helpers (True RTL Dotted Leaders, Clickable Links)
\newcommand{\tocmainrow}[2]{%
  \par\needspace{3.2\baselineskip}\vspace{6pt}%
  {\setRTL\setlength{\parindent}{0pt}\noindent
    \hyperref[#1]{\titlefont\bfseries\fontsize{12.6pt}{19.5pt}\selectfont\textcolor{burgundy}{#2}}%
    \nobreak\hspace{5pt}\textcolor{gold}{\dotfill}\nobreak\hspace{5pt}%
    \mbox{\hyperref[#1]{\titlefont\bfseries\fontsize{12.0pt}{19.5pt}\selectfont\textcolor{burgundy}{\pageref{#1}}}}%
    \par}\nopagebreak[4]\vspace{2.5pt}%
}

\newcommand{\tocsubrow}[2]{%
  {\setRTL\interlinepenalty=10000\clubpenalty=10000\widowpenalty=10000
    \setlength{\parindent}{0pt}\setlength{\rightskip}{0.55cm}\noindent
    \hyperref[#1]{\fontsize{10.9pt}{17.2pt}\selectfont\textcolor{inkblack}{#2}}%
    \nobreak\hspace{4pt}\textcolor{rulegray}{\dotfill}\nobreak\hspace{4pt}%
    \mbox{\hyperref[#1]{\bfseries\fontsize{10.8pt}{17.2pt}\selectfont\textcolor{burgundy}{\pageref{#1}}}}%
    \par}\vspace{1.6pt}%
}
"""


def build_cover_tex() -> list[str]:
    """Luxury Page 1 Cover — strictly page 1, zero preceding blank page, Encyclopedia heritage identity."""
    return [
        r"\begin{document}",
        r"\normalsize",
        r"\color{inkblack}",
        # Page 1: Luxury Heritage Cover (No titlepage env that could reset page counter unexpectedly)
        r"\newgeometry{top=2.1cm,bottom=2.1cm,left=2.1cm,right=2.1cm}",
        r"\thispagestyle{empty}",
        r"\pdfbookmark[0]{الغلاف}{bm-cover}",
        # Serene Heritage Double Frame + Corner Diamonds (Full-Page Overlay, Zero Overlap)
        r"\begin{tikzpicture}[remember picture,overlay]",
        r"  \fill[coverbg] (current page.south west) rectangle (current page.north east);",
        r"  % Outer Burgundy Frame",
        r"  \draw[burgundy,line width=2.0pt,rounded corners=3pt]"
        r"    ([xshift=1.15cm,yshift=1.15cm]current page.south west) rectangle ([xshift=-1.15cm,yshift=-1.15cm]current page.north east);",
        r"  % Inner Gold Frame",
        r"  \draw[gold,line width=0.85pt,rounded corners=2pt]"
        r"    ([xshift=1.36cm,yshift=1.36cm]current page.south west) rectangle ([xshift=-1.36cm,yshift=-1.36cm]current page.north east);",
        r"  % Delicate Innermost Hairline",
        r"  \draw[softgold,line width=0.45pt]"
        r"    ([xshift=1.52cm,yshift=1.52cm]current page.south west) rectangle ([xshift=-1.52cm,yshift=-1.52cm]current page.north east);",
        r"  % Subtle Corner Rosette Diamonds",
        r"  \foreach \corner/\dx/\dy in {south west/1.52cm/1.52cm, south east/-1.52cm/1.52cm, north west/1.52cm/-1.52cm, north east/-1.52cm/-1.52cm} {",
        r"    \fill[burgundy] ([xshift=\dx,yshift=\dy]current page.\corner) ++(0,0.16cm) -- ++(0.16cm,-0.16cm) -- ++(-0.16cm,-0.16cm) -- ++(-0.16cm,0.16cm) -- cycle;",
        r"    \fill[gold] ([xshift=\dx,yshift=\dy]current page.\corner) ++(0,0.08cm) -- ++(0.08cm,-0.08cm) -- ++(-0.08cm,-0.08cm) -- ++(-0.08cm,0.08cm) -- cycle;",
        r"  }",
        r"  % Top and Bottom Center Crest Diamonds on Inner Frame",
        r"  \fill[gold] ([yshift=-1.36cm]current page.north) ++(0,0.13cm) -- ++(0.13cm,-0.13cm) -- ++(-0.13cm,-0.13cm) -- ++(-0.13cm,0.13cm) -- cycle;",
        r"  \fill[gold] ([yshift=1.36cm]current page.south) ++(0,0.13cm) -- ++(0.13cm,-0.13cm) -- ++(-0.13cm,-0.13cm) -- ++(-0.13cm,0.13cm) -- cycle;",
        r"\end{tikzpicture}",
        r"\begin{center}",
        r"  \vspace*{0.6cm}",
        r"  {\titlefont\bfseries\fontsize{15.5pt}{22pt}\selectfont\textcolor{burgundy}{موسوعة الأصول الحنبلية}}\\[6pt]",
        r"  {\fontsize{11.5pt}{17pt}\selectfont\textcolor{darkgold}{قسم تخريج الفروع من الأصول}}\par",
        r"  \vspace{10pt}",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[gold,line width=0.75pt] (-3.2,0) -- (-0.35,0);",
        r"    \draw[gold,line width=0.75pt] (0.35,0) -- (3.2,0);",
        r"    \fill[burgundy] (0,0.10) -- (0.10,0) -- (0,-0.10) -- (-0.10,0) -- cycle;",
        r"  \end{tikzpicture}\par",
        r"  \vspace{1.95cm}",
        r"  {\titlefont\bfseries\fontsize{32pt}{46pt}\selectfont\textcolor{burgundy}{ترتيب قواعد ابن اللحام}}\par",
        r"  \vspace{16pt}",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[burgundy,line width=1.15pt] (-4.4,0.055) -- (4.4,0.055);",
        r"    \draw[gold,line width=0.75pt] (-4.4,-0.055) -- (4.4,-0.055);",
        r"  \end{tikzpicture}\par",
        r"  \vspace{18pt}",
        r"  \begin{minipage}{11.4cm}\setRTL\centering",
        r"    {\titlefont\bfseries\fontsize{15.0pt}{26pt}\selectfont\textcolor{darkburgundy}{القواعد والفوائد الأصولية على ترتيب أبواب مختصر التحرير — النسخة المعتمدة في موسوعة الأصول الحنبلية}}",
        r"  \end{minipage}\par",
        r"  \vspace{1.65cm}",
        r"  \begin{minipage}{11.0cm}\setRTL\centering",
        r"    {\fontsize{12.2pt}{20pt}\selectfont\textcolor{mutedgray}{أصل الكتاب للإمام الأصولي الفقيه}}\\[5pt]",
        r"    {\titlefont\bfseries\fontsize{14.0pt}{22pt}\selectfont\textcolor{inkblack}{أبي الحسن علاء الدين علي بن محمد بن عباس البعلي الحنبلي}}\\[4pt]",
        r"    {\fontsize{12.2pt}{19pt}\selectfont\textcolor{mutedgray}{المعروف بابن اللحّام (ت ٨٠٣هـ)}}",
        r"  \end{minipage}\par",
        r"  \vfill",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[gold,line width=0.7pt] (-3.5,0) -- (3.5,0);",
        r"  \end{tikzpicture}\par",
        r"  \vspace{12pt}",
        r"  {\titlefont\bfseries\fontsize{15.5pt}{23pt}\selectfont\textcolor{inkblack}{إعداد: عبد الله أحمد الحريتي}}\\[6pt]",
        r"  {\fontsize{11.0pt}{16pt}\selectfont\textcolor{darkgold}{١٤٤٨هـ / ٢٠٢٧م}}",
        r"  \vspace*{0.45cm}",
        r"\end{center}",
        r"\clearpage",
        r"\restoregeometry",
    ]


def build_work_intro_tex(total_sections: int, total_footnotes: int) -> list[str]:
    """
    «مقدمة العمل» directly following the cover (Pages 2-3):
    Centered title, sober scholarly prose + right-aligned numbered items (ZERO tables).
    """
    out = [
        r"\setcurrentbab{مقدمة العمل}",
        r"\thispagestyle{plain}",
        r"\phantomsection",
        r"\label{sec-work-intro}",
        r"\pdfbookmark[0]{مقدمة العمل}{bm-work-intro}",
        r"{\fontsize{12.4pt}{19.8pt}\selectfont\setlength{\parskip}{1.8pt}",
        r"\vspace*{0.05cm}",
        r"\begin{center}",
        r"  {\titlefont\bfseries\fontsize{21pt}{30pt}\selectfont\textcolor{burgundy}{مقدمة العمل}}\par",
        r"  \vspace{6pt}",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[gold,line width=0.75pt] (-3.0,0) -- (-0.32,0);",
        r"    \draw[gold,line width=0.75pt] (0.32,0) -- (3.0,0);",
        r"    \fill[burgundy] (0,0.09) -- (0.09,0) -- (0,-0.09) -- (-0.09,0) -- cycle;",
        r"  \end{tikzpicture}",
        r"\end{center}",
        r"\vspace{0.20cm}",
    ]

    opening_paras = [
        "الحمد لله ربِّ العالمين، الذي أحكم أصول شريعته، ويسَّر لطالب الفقه سبيل الاستنباط والتخريج، والصلاة والسلام على نبينا محمدٍ المبعوث بجوامع الكلم، وعلى آله وأصحابه أئمة الهدى ومصابيح الدجى، ومن تبعهم بإحسانٍ إلى يوم الدين.",
        "أما بعد؛ فإنّ من أجلِّ ما يُثمرُ في نفس المشتغل بأصول الفقه الحنبلي أن يرى القاعدة الأصولية حيّةً جاريةً في فروع المذهب وتطبيقاته الفقهية، وقد كان كتاب «القواعد والفوائد الأصولية وما يتعلق بها من الأحكام الفرعية» للإمام الأصولي الفقيه أبي الحسن علاء الدين علي بن محمد بن عباس البعلي الحنبلي المعروف بابن اللحّام (ت ٨٠٣هـ) رحمه الله، من أنفس ما صُنِّف في هذا الباب وأجمعِه لربط الأصول الحنبلية بفروعها المذهبية.",
        "وهذه النسخة الموسومة بـ«ترتيب قواعد ابن اللحام» هي النسخة المعتمدة في قسم «تخريج الفروع من الأصول» ضمن «موسوعة الأصول الحنبلية»؛ أُخرجت لتكون مرجعاً مقروءاً ومطبوعاً يجمع بين أمانة النص العلمي وسهولة الوصول الموضوعي إلى كل قاعدةٍ في بابها الأصولي.",
    ]
    for p in opening_paras:
        out.append(tex_inline(p) + "\n")

    out.append(
        r"\par\needspace{4\baselineskip}\vspace{4pt}"
        r"{\setRTL\raggedleft\setlength{\parindent}{0pt}\noindent"
        r"{\titlefont\bfseries\fontsize{13.8pt}{20.5pt}\selectfont\textcolor{burgundy}{منهج العمل في هذه النسخة}}\par}\nopagebreak[4]\vspace{2pt}"
    )

    out.append(tex_inline("قام إعداد هذه النسخة وإخراجها على أربعة ضوابط منهجية واضحة:") + "\n")

    numbered_items = [
        (
            "١ - الترتيب الموضوعي على أبواب «مختصر التحرير»:",
            f"أُعيد ترتيب قواعد الإمام ابن اللحّام الستّ والستّين وما تبعها من فصول وفوائد ملحقة ({to_ar_num(total_sections)} قسماً في الجملة) ترتيباً موضوعياً منضبطاً على وفق تسلسل أبواب متن «مختصر التحرير» للإمام تقي الدين ابن النجار الفتوحي الحنبلي (ت ٩٧٢هـ) المعتمد في «موسوعة الأصول الحنبلية»؛ فانتظمت في تسعة أبواب موضوعية تبدأ بالمقدمات الأصولية وحدّ الفقه، ثم المباحث اللغوية وتفسير الحروف، ثم مقدمات الأحكام والتكليف وعوارض الأهلية، ثم الأحكام التكليفية والوضعية، ثم الأدلة الشرعية من الكتاب والإجماع، ثم الأمر والنهي، ثم العام والخاص والتخصيص والاستثناء، ثم المطلق والمقيد والمفهوم والنسخ، وتُختم بالفوائد الفقهية والتخريجية الملحقة. وبذلك يسهل على الباحث استحضار القاعدة الأصولية وتخريجاتها الفقهية مباشرةً في بابها الأصولي المقابل لمتن المختصر وشروحه.",
        ),
        (
            "٢ - تجريد الإصدار لمتن القواعد والفوائد:",
            "قُصر هذا الإصدار على متن القواعد والفصول والفوائد الملحقة وحواشيها العلمية؛ فاستُبعدت منه مقدمة المؤلف ابن اللحّام، ومقدمة دراسة المحققين، وفهارس الطبعة الورقية؛ ليشرع القارئ بعد هذه المقدمة مباشرةً في الباب الأول وأولى قواعده دون إطالةٍ أو فاصل.",
        ),
        (
            "٣ - تنقية النص مع الحفاظ التام على المتن والحواشي:",
            "نُقّي نص القواعد وعناوينها تنقيةً كاملةً من شواغل أرقام الصفحات الجانبية المطبوعة ومن رموز ومعقوفات مقابلات النسخ الخطية التي تعوق سلاسة القراءة العلمية، مع الإبقاء التام على متن القواعد والفروع والتخريجات الفقهية، وإثبات حواشيها العلمية مضبوطة الاتجاه أسفل كل صفحة بترقيمٍ نظيفٍ متجددٍ لكل صفحة، وتمييز الآيات القرآنية الكريمة بخطِّ المصحف ولونٍ هادئٍ يريح النظر.",
        ),
        (
            "٤ - التوثيق البنائي والفهرس الختامي الشامل:",
            "وُضعت فواصل تعريفية أنيقة لكل بابٍ من الأبواب الموضوعية التسعة تبيّن موضعه من «مختصر التحرير» وتجمل القواعد المندرجة فيه، وذُيِّل الكتاب في آخره بفهرس موضوعاتٍ هرميٍّ مفصّل يجمع مقدمة العمل والأبواب التسعة وقواعد كل باب بأرقام صفحاتها الدقيقة في هذه النسخة، مقروناً بإشاراتٍ مرجعية إلكترونية مطابقة لتيسير التصفح والمراجعة.",
        ),
    ]

    for lead, body in numbered_items:
        out.append(
            r"\par\needspace{3\baselineskip}\vspace{1.2pt}"
            r"{\setRTL\setlength{\parindent}{0pt}\setlength{\rightskip}{0.28cm}\noindent"
            r"{\titlefont\bfseries\textcolor{burgundy}{" + tex_inline(lead) + r"}} "
            + tex_inline(body)
            + r"\par}"
        )

    closing_para = (
        "ونسأل الله العليّ القدير أن يجعل هذا العمل خالصاً لوجهه الكريم، وأن ينفع به طلبة العلم والباحثين في أصول الفقه الحنبلي وتخريج الفروع على الأصول، وأن يجزي الإمام ابن اللحّام وعلماء المذهب خير الجزاء؛ وصلى الله وسلم وبارك على نبينا محمد وعلى آله وصحبه أجمعين."
    )
    out.append(r"\par\vspace{4pt}" + tex_inline(closing_para) + "\n")

    out.extend([
        r"\par\vspace{0.35cm}\noindent\hfill"
        r"\begin{minipage}{5.8cm}\setRTL\centering",
        r"  {\fontsize{11.5pt}{16.5pt}\selectfont\textcolor{mutedgray}{إعداد}}\\[1pt]",
        r"  {\titlefont\bfseries\fontsize{13.8pt}{19.5pt}\selectfont\textcolor{burgundy}{عبد الله أحمد الحريتي}}\\[1pt]",
        r"  {\fontsize{10.5pt}{15pt}\selectfont\textcolor{darkgold}{موسوعة الأصول الحنبلية}}",
        r"\end{minipage}\par",
        r"}",
        r"\clearpage",
    ])
    return out


def build_bab_opener_tex(
    th: dict[str, Any],
    bab_sections: list[dict[str, Any]],
) -> list[str]:
    """Full-page Heritage Bab Divider (always guaranteed to fit cleanly on 1 single page)."""
    order = th["order"]
    bab_ord = BAB_ORDINALS.get(order, f"الباب {to_ar_num(order)}")
    bab_title = th["title"]
    bab_sub = th.get("subtitle", "")
    full_label = f"{bab_ord}: {bab_title}"
    bab_lbl = f"bab-{order}"

    # Adaptive typography for the right-aligned list of Qaidas inside the Bab opener frame
    est_lines = sum(max(1, math.ceil((len(s["title"]) + 5) / 50)) for s in bab_sections)
    if est_lines <= 6:
        item_fs, item_lh, item_gap, top_sp, mid_sp = "13.0pt", "21.0pt", "5.5pt", "1.1cm", "0.55cm"
    elif est_lines <= 12:
        item_fs, item_lh, item_gap, top_sp, mid_sp = "11.8pt", "18.5pt", "3.6pt", "0.55cm", "0.42cm"
    elif est_lines <= 18:
        item_fs, item_lh, item_gap, top_sp, mid_sp = "10.8pt", "16.2pt", "2.4pt", "0.35cm", "0.32cm"
    else:
        item_fs, item_lh, item_gap, top_sp, mid_sp = "10.0pt", "14.6pt", "1.5pt", "0.22cm", "0.24cm"

    items_tex: list[str] = []
    for idx, s in enumerate(bab_sections, 1):
        items_tex.append(
            rf"\noindent\textcolor{{burgundy}}{{\bfseries {to_ar_num(idx)} - }} "
            + tex_inline(s["title"])
            + rf"\par\vspace{{{item_gap}}}"
        )

    out = [
        r"\clearpage",
        r"\newgeometry{top=2.0cm,bottom=2.0cm,left=2.1cm,right=2.1cm}",
        r"\thispagestyle{empty}",
        r"\setcurrentbab{" + tex_esc(full_label) + r"}",
        r"\phantomsection",
        rf"\label{{{bab_lbl}}}",
        rf"\pdfbookmark[0]{{{bookmark_esc(full_label)}}}{{bm-{bab_lbl}}}",
        r"\begin{tikzpicture}[remember picture,overlay]",
        r"  \fill[coverbg] (current page.south west) rectangle (current page.north east);",
        r"  \draw[burgundy,line width=1.8pt,rounded corners=3pt]"
        r"    ([xshift=1.25cm,yshift=1.25cm]current page.south west) rectangle ([xshift=-1.25cm,yshift=-1.25cm]current page.north east);",
        r"  \draw[gold,line width=0.8pt,rounded corners=2pt]"
        r"    ([xshift=1.44cm,yshift=1.44cm]current page.south west) rectangle ([xshift=-1.44cm,yshift=-1.44cm]current page.north east);",
        r"\end{tikzpicture}",
        rf"\vspace*{{{top_sp}}}",
        r"\begin{center}",
        r"  {\titlefont\bfseries\fontsize{13.5pt}{20pt}\selectfont\textcolor{darkgold}{" + tex_esc(bab_ord) + r"}}\\[6pt]",
        r"  {\titlefont\bfseries\fontsize{22.5pt}{34pt}\selectfont\textcolor{burgundy}{" + tex_esc(bab_title) + r"}}\\[10pt]",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[burgundy,line width=1.1pt] (-3.5,0.05) -- (3.5,0.05);",
        r"    \draw[gold,line width=0.7pt] (-3.5,-0.05) -- (3.5,-0.05);",
        r"  \end{tikzpicture}\\[8pt]",
    ]
    if bab_sub:
        out.append(
            r"  \begin{minipage}{11.4cm}\setRTL\centering"
            r"    {\fontsize{11.0pt}{17.5pt}\selectfont\textcolor{mutedgray}{" + tex_inline(bab_sub) + r"}}"
            r"  \end{minipage}\\[8pt]"
        )
    out.append(
        r"  {\fontsize{11.2pt}{17pt}\selectfont\textcolor{darkgold}{\bfseries "
        + tex_esc(ar_items_count_label(len(bab_sections), order))
        + r"}}"
    )
    out.append(r"\end{center}")
    out.append(rf"\vspace{{{mid_sp}}}")
    out.append(
        rf"{{\setRTL\raggedleft\setlength{{\parindent}}{{0pt}}\fontsize{{{item_fs}}}{{{item_lh}}}\selectfont\color{{inkblack}}"
    )
    out.extend(items_tex)
    out.append(r"}")
    out.append(r"\vfill")
    out.append(r"\clearpage")
    out.append(r"\restoregeometry")
    return out


def build_end_toc_tex(
    themes: list[dict[str, Any]],
    sections_by_id: dict[str, dict[str, Any]],
) -> list[str]:
    """Hierarchical End-of-Book «فهرس الموضوعات» with exact verified PDF page numbers."""
    out = [
        r"\clearpage",
        r"\setcurrentbab{فهرس الموضوعات}",
        r"\phantomsection",
        r"\label{sec-end-toc}",
        r"\pdfbookmark[0]{فهرس الموضوعات}{bm-end-toc}",
        r"\vspace*{0.1cm}",
        r"\begin{center}",
        r"  {\titlefont\bfseries\fontsize{22pt}{32pt}\selectfont\textcolor{burgundy}{فهرس الموضوعات}}\\[8pt]",
        r"  \begin{tikzpicture}[x=1cm,y=1cm]",
        r"    \draw[gold,line width=0.75pt] (-3.2,0) -- (-0.32,0);",
        r"    \draw[gold,line width=0.75pt] (0.32,0) -- (3.2,0);",
        r"    \fill[burgundy] (0,0.09) -- (0.09,0) -- (0,-0.09) -- (-0.09,0) -- cycle;",
        r"  \end{tikzpicture}",
        r"\end{center}",
        r"\vspace{0.35cm}",
        r"\tocmainrow{sec-work-intro}{مقدمة العمل}",
    ]

    for th in themes:
        order = th["order"]
        bab_ord = BAB_ORDINALS.get(order, f"الباب {to_ar_num(order)}")
        full_label = f"{bab_ord}: {th['title']}"
        out.append(rf"\tocmainrow{{bab-{order}}}{{{tex_esc(full_label)}}}")
        for sid in th["section_ids"]:
            sec = sections_by_id[sid]
            label_id = "sec-" + re.sub(r"[^a-zA-Z0-9_-]", "-", sid)
            out.append(rf"\tocsubrow{{{label_id}}}{{{tex_esc(sec['title'])}}}")

    out.append(r"\end{document}")
    return out


def analyze_xelatex_log(log_text: str) -> dict[str, Any]:
    undef_refs = re.findall(r"(?i)LaTeX Warning:.*(?:undefined|Reference `.*' on page.*undefined|There were undefined references)", log_text)
    rerun_warns = re.findall(r"(?i)LaTeX Warning:.*Rerun to get.*", log_text)
    rtl_warns = re.findall(r"(?i)(?:bidi|polyglossia).*Warning.*|.*direction.*Warning.*", log_text)
    missing_chars = re.findall(r"Missing character:.*", log_text)
    return {
        "undefined_refs": undef_refs,
        "rerun_warnings": rerun_warns,
        "rtl_warnings": rtl_warns,
        "missing_chars": missing_chars,
    }


def compile_pdf(tex_source: str, out_pdf: Path, keep_temp_dir: Path | None = None) -> dict[str, Any]:
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    tmp_ctx = None
    if keep_temp_dir is not None:
        keep_temp_dir.mkdir(parents=True, exist_ok=True)
        work_dir = keep_temp_dir
    else:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="tartib_lahham_xe_")
        work_dir = Path(tmp_ctx.name)

    try:
        tex_name = "tartib_qawaid_ibn_lahham.tex"
        tex_path = work_dir / tex_name
        tex_path.write_text(tex_source, encoding="utf-8")
        print(f"Wrote XeLaTeX source -> {tex_path} ({tex_path.stat().st_size / 1024:.1f} KB)")

        last_log = ""
        diag: dict[str, Any] = {}
        max_passes = 5
        for pass_num in range(1, max_passes + 1):
            t0 = time.time()
            print(f"Compiling XeLaTeX pass {pass_num} (min 3, max {max_passes})...")
            proc = subprocess.run(
                ["xelatex", "-interaction=nonstopmode", "-halt-on-error", tex_name],
                cwd=str(work_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            dt = time.time() - t0
            if proc.returncode != 0:
                tail = "\n".join(proc.stdout.splitlines()[-50:])
                raise RuntimeError(f"XeLaTeX failed on pass {pass_num} ({dt:.1f}s):\n{tail}")
            log_file = work_dir / "tartib_qawaid_ibn_lahham.log"
            last_log = log_file.read_text(encoding="utf-8", errors="replace") if log_file.exists() else proc.stdout
            diag = analyze_xelatex_log(last_log)
            print(
                f"  Pass {pass_num} succeeded in {dt:.1f}s "
                f"(undef={len(diag['undefined_refs'])}, rerun={len(diag['rerun_warnings'])}, rtl={len(diag['rtl_warnings'])})"
            )
            if pass_num >= 3 and not diag["undefined_refs"] and not diag["rerun_warnings"]:
                break

        built_pdf = work_dir / "tartib_qawaid_ibn_lahham.pdf"
        if not built_pdf.exists():
            raise RuntimeError("XeLaTeX completed but produced no PDF file.")

        shutil.copy2(built_pdf, out_pdf)

        # Read final PDF page count via pdfinfo if available
        page_count = None
        if shutil.which("pdfinfo"):
            info = subprocess.run(
                ["pdfinfo", str(out_pdf)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            m_pg = re.search(r"^Pages:\s+(\d+)", info.stdout, re.MULTILINE)
            if m_pg:
                page_count = int(m_pg.group(1))

        size_mb = out_pdf.stat().st_size / (1024 * 1024)
        print(f"PDF exported -> {out_pdf} ({size_mb:.2f} MB, pages={page_count})")
        print(
            f"Pass-3 diagnostics: undefined_refs={len(diag['undefined_refs'])}, "
            f"rerun_warnings={len(diag['rerun_warnings'])}, "
            f"rtl_warnings={len(diag['rtl_warnings'])}, "
            f"missing_chars={len(diag['missing_chars'])}"
        )
        if diag["undefined_refs"]:
            print("  UNDEFINED REFS:", diag["undefined_refs"][:10])
        if diag["rerun_warnings"]:
            print("  RERUN WARNINGS:", diag["rerun_warnings"][:10])
        if diag["rtl_warnings"]:
            print("  RTL WARNINGS:", diag["rtl_warnings"][:10])
        if diag["missing_chars"]:
            print("  MISSING CHARS (sample):", diag["missing_chars"][:10])

        return {"pages": page_count, "size_mb": size_mb, **diag}
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="تصدير كتاب «ترتيب قواعد ابن اللحام» بصيغة PDF عبر XeLaTeX بمحاذاة عربية أصيلة."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT_PDF,
        help=f"مسار ملف PDF الناتج (الافتراضي: {DEFAULT_OUT_PDF})",
    )
    parser.add_argument(
        "--keep-temp-dir",
        type=Path,
        default=None,
        help="اختياري: حفظ ملفات LaTeX المؤقتة في مجلد محدد لأغراض الفحص.",
    )
    args = parser.parse_args()

    themes, sections_by_id = load_purified_themes_and_sections()
    ordered_sids = [sid for th in themes for sid in th["section_ids"]]
    total_sections = len(ordered_sids)
    total_footnotes = sum(len(sections_by_id[sid].get("footnotes") or {}) for sid in ordered_sids)

    print(
        f"Loaded purified Qawaid Ibn al-Lahham (excl. author intro): "
        f"{len(themes)} themes, {total_sections} sections, {total_footnotes} footnotes."
    )

    parts: list[str] = [build_preamble_tex()]
    parts.extend(build_cover_tex())
    parts.extend(build_work_intro_tex(total_sections, total_footnotes))

    for th in themes:
        bab_secs = [sections_by_id[sid] for sid in th["section_ids"]]
        parts.extend(build_bab_opener_tex(th, bab_secs))
        for idx, sec in enumerate(bab_secs):
            parts.extend(render_section_tex(sec, is_first_in_bab=(idx == 0)))

    parts.extend(build_end_toc_tex(themes, sections_by_id))

    tex_source = "\n".join(parts) + "\n"
    diag = compile_pdf(tex_source, args.out.resolve(), keep_temp_dir=args.keep_temp_dir)

    if diag["undefined_refs"] or diag["rtl_warnings"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
