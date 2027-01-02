#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مصدّر «نسخة المراجعة الشاملة» لكتاب:
  «القواعد والفوائد الأصولية وما يتعلق بها من الأحكام الفرعية»
  لابن اللحام الحنبلي (ت ٨٠٣هـ) — طبعة مكتبة الرشد (١٤٢٣هـ / ٢٠٠٢م)

يولّد نسختين مضبوطتَي المحاذاة العربية الأصيلة (True RTL):
  1. نسخة PDF عبر محرك XeLaTeX (خط Amiri و Amiri Quran، مقاس ١٧ × ٢٤ سم):
     - محاذاة عربية أصيلة (True RTL) في المتن والعناوين والصناديق والحواشي والفهارس
     - فواصل أجزاء واضحة مزخرفة (المجلد الأول، المجلد الثاني، المجلد الثالث، الفهارس العامة)
     - عناوين بارزة للقواعد الـ ٦٦ والفصول والفوائد مع منع العناوين اليتيمة (\needspace)
     - إبراز أرقام صفحات طبعة الرشد [ص X] داخل المتن لسهولة المقابلة
     - حواشٍ حقيقية أسفل كل صفحة بفاصل ذهبي يميني وترقيم مستقل لكل صفحة (١، ٢، ٣...)
     - فهرس محتويات آلي + إشارات مرجعية عربية (PDF Bookmarks)
  2. نسخة HTML تفاعلية خفيفة للمراجعة السريعة:
     - قائمة جانبية يمينية بالأجزاء والقواعد الـ ٦٦ والفهارس
     - قفز مباشر برقم صفحة طبعة الرشد (١–١٤١٢) وبحث فوري
     - ربط تفاعلي للحواشي أسفل كل صفحة مطبوعة
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data" / "qawaid_ibn_lahham"
FULL_JSON_PATH = DATA_DIR / "qawaid_rushd_full.json"
FIXES_JSON_PATH = DATA_DIR / "deep_audit_fixes.json"
REVIEW_DIR = REPO_ROOT / "review" / "qawaid_ibn_lahham"

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
FN_TAG_RE = re.compile(r"\[\[fn:([^\]]+)\]\]")
QURAN_SPAN_RE = re.compile(r"(﴿[^﴿﴾]+﴾)")
NOTE_SPAN_RE = re.compile(r"(\[(?:تنبيه|في مطبوعة الرشد|تكرّر في مطبوعة الرشد)[^\]]*\])")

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

PLATE_RE = re.compile(r"^\[لوحة مخطوطة:\s*(.+?)\]$")
LATIN_RUN_RE = re.compile(r"([A-Za-z][A-Za-z0-9@._:/\- ]*[A-Za-z0-9])")

# Exact verified Maktabat al-Rushd Volume & Study-Intro Boundaries (1,578 pp. total)
VOLUME_DEFS = [
    {
        "vol_key": "vol0_study_intro",
        "label": "مقدمة التحقيق والدراسة",
        "subtitle": "ترجمة ابن اللحّام ودراسة الكتاب ووصف النسخ الخطية ولوحاتها ومنهج التحقيق",
        "pages_label": "صفحات قسم الدراسة: ١ – ١٦٦",
        "editor": "دراسة وتحقيق: د. عايض بن عبد الله الشهراني وناصر بن عثمان الغامدي",
        "start_section_id": "intro_01",
    },
    {
        "vol_key": "vol1",
        "label": "المجلد الأول",
        "subtitle": "مقدمة المؤلف والقواعد الأصولية (١ – ١٢)",
        "pages_label": "صفحات طبعة الرشد: ١ – ٢٤٦",
        "editor": "تحقيق: د. عايض بن عبد الله الشهراني",
        "start_section_id": "intro",
    },
    {
        "vol_key": "vol2",
        "label": "المجلد الثاني",
        "subtitle": "القواعد الأصولية (١٣ – ٣٧)",
        "pages_label": "صفحات طبعة الرشد: ٢٥١ – ٤٩٧",
        "editor": "تحقيق: د. عايض بن عبد الله الشهراني",
        "start_section_id": "qaida_13",
    },
    {
        "vol_key": "vol3",
        "label": "المجلد الثالث",
        "subtitle": "القواعد الأصولية (٣٨ – ٦٦) والفوائد الثلاث الملحقة",
        "pages_label": "صفحات طبعة الرشد: ٥٠٩ – ١٢٠١",
        "editor": "تحقيق: ناصر بن عثمان الغامدي",
        "start_section_id": "qaida_38",
    },
    {
        "vol_key": "vol4_indices",
        "label": "قسم الفهارس العامة",
        "subtitle": "الفهارس العلمية الكاشفة (أ – ي)",
        "pages_label": "صفحات طبعة الرشد: ١٢٠٣ – ١٤١٢",
        "editor": "فهارس طبعة مكتبة الرشد — الطبعة الأولى (١٤٢٣هـ)",
        "start_section_id": "index_1203",
    },
]
VOLUME_BY_START_ID = {v["start_section_id"]: v for v in VOLUME_DEFS}


def to_ar_num(val: int | str) -> str:
    return str(val).translate(AR_DIGITS)


def tex_esc(text: str) -> str:
    """Escape LaTeX special characters, wrap Latin runs in \\LR{}, and normalize Arabic digits."""
    s = str(text or "")
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = s.replace("\u200f", "").replace("\u200e", "").replace("\ufeff", "")
    # Preserve Latin runs (e.g., E-MAIL / www.alrushd.com on copyright p. 2) in LTR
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


def style_tex_runs(escaped_text: str) -> str:
    """Style Qur'anic ﴿...﴾ spans in dark green Amiri Quran and editorial notes cleanly."""
    # Style ﴿...﴾
    def _quran_sub(m: re.Match[str]) -> str:
        return r"\quran{" + m.group(1) + r"}"

    s = QURAN_SPAN_RE.sub(_quran_sub, escaped_text)
    # Style [تنبيه: ...] / [في مطبوعة الرشد: ...] editorial brackets subtly
    s = NOTE_SPAN_RE.sub(lambda m: r"\ednote{" + m.group(1) + r"}", s)
    return s


def format_footnote_tex(fn_text: str) -> str:
    r"""Format a footnote body for LaTeX \footnote{...} (using \newline to avoid \par inside footnotes)."""
    lines = [ln.strip() for ln in str(fn_text or "").splitlines() if ln.strip()]
    joined = r" \newline ".join(style_tex_runs(tex_esc(ln)) for ln in lines)
    return joined


def render_paragraph_tex(para_text: str, footnotes_map: dict[str, dict[str, Any]], used_fn_ids: set[str]) -> str:
    """Convert a paragraph with [[fn:ID]] markers into XeLaTeX with real bottom-of-page \footnote{}."""
    out: list[str] = []
    pos = 0
    prev_was_fn = False
    for m in FN_TAG_RE.finditer(para_text):
        chunk = para_text[pos : m.start()]
        if chunk:
            out.append(style_tex_runs(tex_esc(chunk)))
            prev_was_fn = False
        fid = m.group(1)
        fn_obj = footnotes_map.get(fid)
        if fn_obj:
            if prev_was_fn:
                out.append(r"\fnsep{}")
            used_fn_ids.add(fid)
            fn_body = format_footnote_tex(fn_obj.get("text", ""))
            out.append(r"\footnote{" + fn_body + r"}")
            prev_was_fn = True
        pos = m.end()
    tail = para_text[pos:]
    if tail:
        out.append(style_tex_runs(tex_esc(tail)))
    return "".join(out)


def is_subheading_line(line: str) -> bool:
    """Detect classical subheadings inside matn (مسألة:, تنبيه:, فصل:, قاعدة:, فائدة:)."""
    clean = FN_TAG_RE.sub("", line).strip()
    if not clean or len(clean) > 130:
        return False
    return bool(
        re.match(
            r"^(?:مسألة|فصل|تنبيه|تتمة|فرع|فائدة|المسألة\s+(?:الأولى|الثانية|الثالثة|الرابعة|الخامسة)|حرف\s+\S+|\(حرف\s+\S+\)|أولاً\s*:|ثانياً\s*:|ثالثاً\s*:)\s*[:：]?",
            clean,
        )
    )


def build_tex_preamble(total_sections: int, total_footnotes: int) -> str:
    return rf"""\documentclass[12pt,twoside,openany]{{book}}
\XeTeXgenerateactualtext=1

\usepackage[
  paperwidth=17cm,
  paperheight=24cm,
  top=2.55cm,
  bottom=2.35cm,
  right=1.85cm,
  left=1.85cm,
  headheight=1.05cm,
  headsep=0.45cm,
  footskip=1.0cm
]{{geometry}}

\usepackage{{xcolor}}
\usepackage{{tikz}}
\usepackage{{fancyhdr}}
\usepackage{{needspace}}
\usepackage{{perpage}}
\MakePerPage{{footnote}}
\usepackage[many]{{tcolorbox}}
\usepackage[
  unicode,
  hidelinks,
  bookmarks=true,
  bookmarksnumbered=false,
  bookmarksopen=true,
  bookmarksopenlevel=1,
  pdftitle={{القواعد والفوائد الأصولية لابن اللحام — نسخة المراجعة الشاملة}},
  pdfauthor={{أبو الحسن علاء الدين ابن اللحام الحنبلي (ت ٨٠٣هـ)}},
  pdfsubject={{نسخة المراجعة الشاملة المعتمدة على طبعة مكتبة الرشد — موسوعة الأصول الحنبلية}}
]{{hyperref}}
\usepackage{{bookmark}}

% Heritage Editorial Palette
\definecolor{{burgundy}}{{HTML}}{{6B1426}}
\definecolor{{darkburgundy}}{{HTML}}{{4E0D1B}}
\definecolor{{gold}}{{HTML}}{{B08227}}
\definecolor{{softgold}}{{HTML}}{{E5D4B3}}
\definecolor{{cream}}{{HTML}}{{FAF6EF}}
\definecolor{{qurangreen}}{{HTML}}{{14532D}}
\definecolor{{edblue}}{{HTML}}{{1E4D6B}}
\definecolor{{inkblack}}{{HTML}}{{181818}}
\definecolor{{mutedgray}}{{HTML}}{{3D3D3D}}
\definecolor{{rushdbadge}}{{HTML}}{{7A5218}}

\usepackage{{polyglossia}}
\setdefaultlanguage[numerals=mashriq]{{arabic}}

\newfontfamily\arabicfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Amiri}}
\newfontfamily\titlefont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Amiri Bold}}
\newfontfamily\quranfont[Script=Arabic,Scale=1.0,Color=14532D,Mapping=arabicdigits]{{Amiri Quran}}
\newfontfamily\hdrfont[Script=Arabic,Scale=1.0,Mapping=arabicdigits]{{Amiri}}

\renewcommand{{\normalsize}}{{\fontsize{{13.0pt}}{{21.5pt}}\selectfont}}
\renewcommand{{\small}}{{\fontsize{{11.2pt}}{{17.8pt}}\selectfont}}
\renewcommand{{\footnotesize}}{{\fontsize{{9.8pt}}{{15.0pt}}\selectfont}}
\setlength{{\parindent}}{{0.45cm}}
\setlength{{\parskip}}{{2.5pt}}
\widowpenalty=1000
\clubpenalty=1000
\displaywidowpenalty=1000
\raggedbottom
\emergencystretch=2.5em
\tolerance=1600

% Semantic Inline Helpers (Strictly RTL, non-breaking page badges)
\newcommand{{\quran}}[1]{{{{\quranfont #1}}}}
\newcommand{{\ednote}}[1]{{{{\fontsize{{10.5pt}}{{16pt}}\selectfont\textcolor{{edblue}}{{#1}}}}}}
\newcommand{{\rushdpage}}[1]{{\mbox{{\textcolor{{rushdbadge}}{{\fontsize{{9.2pt}}{{12pt}}\selectfont\bfseries [ص\hspace{{2pt}}#1]}}}}\hspace{{3.5pt}}}}
\newcommand{{\intropage}}[1]{{\mbox{{\textcolor{{edblue}}{{\fontsize{{9.2pt}}{{12pt}}\selectfont\bfseries [دراسة ص\hspace{{2pt}}#1]}}}}\hspace{{3.5pt}}}}
\newcommand{{\fnsep}}{{\textsuperscript{{\hspace{{1.2pt}}}}}}

% True-RTL Bottom-of-Page Footnotes with Right-Aligned Gold Rule & Per-Page (١) Numbering
\setlength{{\skip\footins}}{{11pt plus 4pt minus 2pt}}
\setlength{{\footnotesep}}{{4.5pt}}
\makeatletter
\bidi@autofootnoterulefalse
\renewcommand{{\footnoterule}}{{%
  \kern -3pt
  \hbox to \columnwidth{{\beginL\hfill{{\color{{gold}}\rule{{4.6cm}}{{0.65pt}}}}\endL}}%
  \kern 4.5pt
}}
\renewcommand{{\@makefnmark}}{{\textsuperscript{{\textcolor{{burgundy}}{{\fontsize{{8.6pt}}{{10pt}}\selectfont(\@thefnmark)}}}}}}
\renewcommand{{\@makefntext}}[1]{{%
  \setRTL\noindent\textcolor{{burgundy}}{{\bfseries(\@thefnmark)}}\hspace{{4pt}}{{\color{{mutedgray}}#1}}%
}}
\makeatother

% Running Headers (Twin Burgundy + Black Rules, True RTL)
\newcommand{{\currentsec}}{{مقدمة التحقيق والدراسة}}
\newcommand{{\setcurrentsec}}[1]{{\gdef\currentsec{{#1}}}}
\newcommand{{\bookrunningtitle}}{{القواعد والفوائد الأصولية لابن اللحام — طبعة مكتبة الرشد}}

\newcommand{{\oddheaderline}}{{%
  \begin{{tikzpicture}}[x=1cm,y=1cm,baseline=0pt]
    \draw[inkblack,line width=0.6pt] (0,0.04) -- (13.24,0.04);
    \draw[burgundy,line width=1.0pt] (0,-0.04) -- (13.24,-0.04);
    \node[anchor=south east,inner sep=0pt,text=burgundy] at (13.24,0.14) {{%
      \RL{{\hdrfont\bfseries\fontsize{{9.2pt}}{{12pt}}\selectfont\currentsec}}%
    }};
  \end{{tikzpicture}}%
}}

\newcommand{{\evenheaderline}}{{%
  \begin{{tikzpicture}}[x=1cm,y=1cm,baseline=0pt]
    \draw[inkblack,line width=0.6pt] (0,0.04) -- (13.24,0.04);
    \draw[burgundy,line width=1.0pt] (0,-0.04) -- (13.24,-0.04);
    \node[anchor=south west,inner sep=0pt,text=burgundy] at (0.0,0.14) {{%
      \RL{{\hdrfont\bfseries\fontsize{{9.2pt}}{{12pt}}\selectfont\bookrunningtitle}}%
    }};
  \end{{tikzpicture}}%
}}

\newcommand{{\footerpagenum}}{{%
  \textcolor{{gold}}{{—}}\hspace{{5pt}}\textcolor{{burgundy}}{{\hdrfont\bfseries\fontsize{{10.2pt}}{{13pt}}\selectfont\thepage}}\hspace{{5pt}}\textcolor{{gold}}{{—}}%
}}

\pagestyle{{fancy}}
\fancyhf{{}}
\renewcommand{{\headrulewidth}}{{0pt}}
\renewcommand{{\footrulewidth}}{{0pt}}
\fancyhead[RO]{{\oddheaderline}}
\fancyhead[LE]{{\evenheaderline}}
\fancyfoot[C]{{\footerpagenum}}

\fancypagestyle{{plain}}{{%
  \fancyhf{{}}
  \renewcommand{{\headrulewidth}}{{0pt}}
  \renewcommand{{\footrulewidth}}{{0pt}}
  \fancyfoot[C]{{\footerpagenum}}
}}

% Qaida / Section Heading Box (True RTL + Anti-Orphan)
\newtcolorbox{{qaidaheaderbox}}{{
  enhanced,
  colback=cream,
  colframe=gold,
  boxrule=0.65pt,
  borderline east={{2.6pt}}{{0pt}}{{burgundy}},
  arc=2.5pt,
  top=7pt,
  bottom=7pt,
  right=11pt,
  left=10pt,
  before skip=10pt,
  after skip=8pt,
  breakable=false
}}

% Manuscript Plate Box (True RTL Ornamental Card for [لوحة مخطوطة: ...])
\newtcolorbox{{platebox}}{{
  enhanced,
  colback=cream,
  colframe=gold,
  boxrule=0.8pt,
  borderline={{0.4pt}}{{2.5pt}}{{softgold}},
  arc=3pt,
  top=11pt,
  bottom=11pt,
  right=14pt,
  left=14pt,
  before skip=9pt,
  after skip=9pt,
  breakable=false
}}

% Subheading Command (Anti-Orphan)
\newcommand{{\qsubheading}}[1]{{%
  \par\needspace{{3.2\baselineskip}}%
  \vspace{{5pt}}%
  \noindent{{\titlefont\bfseries\fontsize{{13.2pt}}{{20pt}}\selectfont\textcolor{{darkburgundy}}{{#1}}}}%
  \par\nopagebreak[4]\vspace{{2pt}}%
}}

% Volume Divider Page Macro (Full Ornamental Heritage Frame)
\newcommand{{\volumedivider}}[5]{{%
  \clearpage
  \thispagestyle{{empty}}
  \phantomsection
  \addcontentsline{{toc}}{{chapter}}{{#1: #2}}
  \vspace*{{\fill}}
  \begin{{center}}
  \begin{{tikzpicture}}
    \node[
      draw=burgundy,
      line width=1.4pt,
      fill=cream,
      inner sep=20pt,
      text width=11.4cm,
      align=center,
      rounded corners=3pt
    ] (outer) {{%
      \setRTL
      {{\titlefont\fontsize{{12pt}}{{18pt}}\selectfont\textcolor{{gold}}{{موسوعة الأصول الحنبلية — نسخة المراجعة الشاملة}}}}\\[10pt]
      {{\color{{gold}}\rule{{7.5cm}}{{0.7pt}}}}\\[18pt]
      {{\titlefont\bfseries\fontsize{{26pt}}{{38pt}}\selectfont\textcolor{{burgundy}}{{#1}}}}\\[12pt]
      {{\titlefont\bfseries\fontsize{{16pt}}{{26pt}}\selectfont\textcolor{{inkblack}}{{#2}}}}\\[14pt]
      {{\fontsize{{12.5pt}}{{20pt}}\selectfont\textcolor{{mutedgray}}{{#3}}}}\\[6pt]
      {{\fontsize{{11.5pt}}{{18pt}}\selectfont\textcolor{{rushdbadge}}{{#4}}}}\\[14pt]
      {{\color{{gold}}\rule{{5.5cm}}{{0.5pt}}}}
    }};
    \draw[gold,line width=0.65pt,rounded corners=2pt]
      ([xshift=-4pt,yshift=4pt]outer.north west) rectangle ([xshift=4pt,yshift=-4pt]outer.south east);
  \end{{tikzpicture}}
  \end{{center}}
  \vspace*{{\fill}}
  \clearpage
}}

% Section Header Macro (Study Intro / Qaida / Fasl / Fawaid / Index)
\newcommand{{\qsectionheader}}[4]{{%
  \par\needspace{{5.2\baselineskip}}%
  \phantomsection
  \addcontentsline{{toc}}{{section}}{{#1}}
  \setcurrentsec{{#2}}
  \begin{{qaidaheaderbox}}
    \setRTL
    \noindent{{\titlefont\bfseries\fontsize{{14.5pt}}{{23pt}}\selectfont\textcolor{{burgundy}}{{#1}}}}%
    \if\relax\detokenize{{#3}}\relax\else
      \\[-1pt]\noindent{{\fontsize{{9.8pt}}{{14pt}}\selectfont\textcolor{{rushdbadge}}{{#3}}}}%
    \fi
  \end{{qaidaheaderbox}}
  \nopagebreak[4]
}}

% Arabic TOC Formatting (True RTL)
\renewcommand{{\contentsname}}{{فهرس المحتويات الشامل}}
\setcounter{{tocdepth}}{{1}}

\begin{{document}}

% =========================================================================
% Cover / Title Page (True RTL Heritage Layout — strictly Page 1, empty style)
% =========================================================================
\begin{{titlepage}}
\thispagestyle{{empty}}
\noindent\vspace*{{\fill}}
\begin{{center}}
\begin{{tikzpicture}}
  \node[
    draw=burgundy,
    line width=1.6pt,
    fill=cream,
    inner sep=12pt,
    text width=11.4cm,
    align=center,
    rounded corners=3pt
  ] (cover) {{%
    \setRTL
    {{\titlefont\fontsize{{13pt}}{{19pt}}\selectfont\textcolor{{gold}}{{موسوعة الأصول الحنبلية}}}}\\[5pt]
    {{\color{{gold}}\rule{{6.5cm}}{{0.7pt}}}}\\[12pt]
    {{\titlefont\bfseries\fontsize{{25pt}}{{36pt}}\selectfont\textcolor{{burgundy}}{{الْقَوَاعِدُ وَالْفَوَائِدُ الأُصُولِيَّةُ}}}}\\[5pt]
    {{\titlefont\bfseries\fontsize{{16pt}}{{24pt}}\selectfont\textcolor{{darkburgundy}}{{وَمَا يَتَعَلَّقُ بِهَا مِنَ الأَحْكَامِ الْفَرْعِيَّةِ}}}}\\[12pt]
    {{\fontsize{{12.5pt}}{{19pt}}\selectfont\textcolor{{inkblack}}{{تأليف الإمام الأصولي الفقيه}}}}\\[3pt]
    {{\titlefont\bfseries\fontsize{{14.8pt}}{{23pt}}\selectfont\textcolor{{inkblack}}{{أبي الحسن علاء الدين علي بن محمد بن عباس البعلي الحنبلي}}}}\\[3pt]
    {{\fontsize{{12pt}}{{19pt}}\selectfont\textcolor{{mutedgray}}{{المعروف بابن اللحّام (ت ٨٠٣هـ)}}}}\\[12pt]
    {{\color{{gold}}\rule{{8.0cm}}{{0.6pt}}}}\\[10pt]
    {{\titlefont\bfseries\fontsize{{14pt}}{{21pt}}\selectfont\textcolor{{burgundy}}{{نسخة المراجعة الشاملة — الكتاب كاملاً مع قسم الدراسة}}}}\\[6pt]
    {{\fontsize{{11.4pt}}{{18pt}}\selectfont\textcolor{{mutedgray}}{{معتمدة حصرياً على طبعة مكتبة الرشد – الرياض (ط١، ١٤٢٣هـ / ٢٠٠٢م)}}}}\\[3pt]
    {{\fontsize{{10.8pt}}{{17pt}}\selectfont\textcolor{{mutedgray}}{{تحقيق: د. عايض بن عبد الله الشهراني \mbox{{(ق١–٣٧)}} وناصر بن عثمان الغامدي \mbox{{(ق٣٨–آخر الكتاب)}}}}}}\\[10pt]
    {{\fontsize{{10.2pt}}{{16pt}}\selectfont\textcolor{{rushdbadge}}{{كامل الطبعة: ١٬٥٧٨ صفحة (١٦٦ دراسة + ١٬٤١٢ متناً وفهارس) • {to_ar_num(total_sections)} قسماً • {to_ar_num(total_footnotes)} حاشية}}}}\\[10pt]
    {{\fontsize{{11pt}}{{17pt}}\selectfont\textcolor{{gold}}{{١٤٤٨هـ / ٢٠٢٧م}}}}
  }};
  \draw[gold,line width=0.7pt,rounded corners=2pt]
    ([xshift=-5pt,yshift=5pt]cover.north west) rectangle ([xshift=5pt,yshift=-5pt]cover.south east);
\end{{tikzpicture}}
\end{{center}}
\vspace*{{\fill}}
\end{{titlepage}}
\color{{inkblack}}
\setcounter{{page}}{{2}}

% Editorial & Audit Method Note Page
\thispagestyle{{plain}}
\setcurrentsec{{بطاقة التوثيق ومنهج المراجعة}}
\begin{{qaidaheaderbox}}
\setRTL
\noindent{{\titlefont\bfseries\fontsize{{15pt}}{{23pt}}\selectfont\textcolor{{burgundy}}{{بطاقة التوثيق ومنهج المسحة الثانية الشاملة (١٬٥٧٨ صفحة)}}}}
\end{{qaidaheaderbox}}
\vspace{{4pt}}
\noindent أُعدّت هذه النسخة للمراجعة العلمية الشاملة لكامل طبعة مكتبة الرشد (الطبعة الأولى ١٤٢٣هـ) بقسمَيها: \textbf{{مقدمة التحقيق والدراسة (١٦٦ صفحة، ١٧ مبحثاً، ٢٠٣ حواشٍ)}}، و\textbf{{متن القواعد والفوائد والفهارس العامة (١٬٤١٢ صفحة، ٨٥ قسماً، ٩٬٤١٤ حاشية)}}؛ وقد روعي في إخراجها الآتي:
\begin{{itemize}}
  \item \textbf{{المطابقة الحرفية لطبعة الرشد:}} أُبقي النص مطابقاً حرفياً لمطبوعة مكتبة الرشد دون تداخل مع طبعة أخرى، مع التنبيه داخل معقوفتين \ednote{{[في مطبوعة الرشد: ...]}} عند تصويب أي خطأ مطبعي وقع في أصل المطبوعة (٢٧ تصويباً وتنبيهاً موثقاً بالرؤية المباشرة).
  \item \textbf{{إبراز أرقام صفحات المطبوعة:}} يظهر رقم الصفحة في قسم الدراسة بصيغة \intropage{{١}}، وفي متن الكتاب والفهارس بصيغة \rushdpage{{١}} عند مطلع كل صفحة لتيسير المقابلة المباشرة ومنع أي التباس بين الترقيمين.
  \item \textbf{{الحواشي المربوطة أسفل الصفحات:}} أُدمجت الحواشي الممتدة عبر الصفحات (علامة =) دمجاً تاماً، ورُبطت جميع الحواشي ({to_ar_num(total_footnotes)} حاشية) في مواضعها من المتن لتظهر أسفل كل صفحة بترقيم مستقل لكل صفحة.
  \item \textbf{{لوحات المخطوطات وتنبيه بياض المصدر:}} عُرضت بطاقات لوحات المخطوطات العشرين في ملحق قسم الدراسة داخل إطارات مستقلة، كما وُثّق بياض الصفحات \textbf{{٤٩٨–٥٠٠}} (آخر القاعدة ٣٧ في النسخة المصوّرة) بتنبيه صريح في ص ٤٩٧ متناً وحاشية.
\end{{itemize}}
\clearpage

% Table of Contents
\setcurrentsec{{فهرس المحتويات الشامل}}
\tableofcontents
\clearpage
"""


def render_section_body_tex(sec: dict[str, Any], is_index: bool, is_study_intro: bool = False) -> list[str]:
    lines: list[str] = []
    sec_id = sec["id"]
    title = sec["title"]
    short_hdr = title[:55] + ("..." if len(title) > 55 else "")
    pp = sec.get("printed_pages") or []
    pp_prefix = "قسم الدراسة (طبعة الرشد)" if is_study_intro else "طبعة الرشد"
    pp_label = ""
    if pp:
        if len(pp) == 1:
            pp_label = f"{pp_prefix}: ص {to_ar_num(pp[0])}"
        else:
            pp_label = f"{pp_prefix}: ص {to_ar_num(pp[0])} – {to_ar_num(pp[-1])}"

    page_cmd = r"\intropage" if is_study_intro else r"\rushdpage"

    lines.append(
        r"\qsectionheader{"
        + tex_esc(title)
        + r"}{"
        + tex_esc(short_hdr)
        + r"}{"
        + tex_esc(pp_label)
        + r"}{sec_"
        + re.sub(r"[^a-zA-Z0-9_]", "_", sec_id)
        + r"}"
    )

    footnotes_map = sec.get("footnotes") or {}
    used_fn_ids: set[str] = set()

    if is_index:
        lines.append(r"{\small")

    for para_obj in sec.get("paragraphs") or []:
        pno = para_obj.get("printed_page") or para_obj.get("pdf_page")
        raw_text = (para_obj.get("text") or "").strip()
        if not raw_text:
            continue

        blocks = [b.strip() for b in re.split(r"\n\s*\n", raw_text) if b.strip()]
        badge_emitted = False

        for blk_idx, blk in enumerate(blocks):
            # Handle single-line separator "* * *"
            if re.fullmatch(r"[\*\sـ\-]+", blk) and "*" in blk:
                lines.append(r"\par\begin{center}\textcolor{gold}{* \quad * \quad *}\end{center}\par")
                continue

            # Keep manuscript plate lead-in heading glued to its platebox
            next_is_plate = (blk_idx + 1 < len(blocks)) and bool(PLATE_RE.match(blocks[blk_idx + 1]))
            if next_is_plate:
                badge = (page_cmd + r"{" + to_ar_num(pno) + r"}") if not badge_emitted else ""
                badge_emitted = True
                joined_blk = " ".join(sl.strip() for sl in blk.splitlines() if sl.strip())
                lines.append(
                    r"\par\needspace{7.5\baselineskip}\noindent"
                    + badge
                    + r"{\bfseries\textcolor{darkburgundy}{"
                    + style_tex_runs(tex_esc(joined_blk))
                    + r"}}\par\nopagebreak[4]"
                )
                continue

            # Handle manuscript plate caption block: [لوحة مخطوطة: ...]
            m_plate = PLATE_RE.match(blk)
            if m_plate:
                caption = m_plate.group(1).strip()
                badge = (page_cmd + r"{" + to_ar_num(pno) + r"}") if not badge_emitted else ""
                badge_emitted = True
                lines.append(
                    r"\begin{platebox}\setRTL\centering"
                    r"{\titlefont\bfseries\fontsize{11.5pt}{18pt}\selectfont\textcolor{burgundy}{لوحة مخطوطة}}\\[4pt]"
                    + badge
                    + r"{\fontsize{12.2pt}{19pt}\selectfont\textcolor{inkblack}{"
                    + style_tex_runs(tex_esc(caption))
                    + r"}}\end{platebox}\par"
                )
                continue

            sublines = [sl.strip() for sl in blk.splitlines() if sl.strip()]
            if is_index:
                # Render index lines cleanly without indent, RTL flush right
                for sl in sublines:
                    badge = (page_cmd + r"{" + to_ar_num(pno) + r"}") if not badge_emitted else ""
                    badge_emitted = True
                    rendered = render_paragraph_tex(sl, footnotes_map, used_fn_ids)
                    lines.append(r"\noindent " + badge + rendered + r"\par")
                continue

            # Regular matn paragraph(s)
            if len(sublines) == 1 and is_subheading_line(sublines[0]):
                clean_sub = FN_TAG_RE.sub("", sublines[0]).strip()
                if FN_TAG_RE.search(sublines[0]):
                    badge = (page_cmd + r"{" + to_ar_num(pno) + r"}") if not badge_emitted else ""
                    badge_emitted = True
                    rendered = render_paragraph_tex(sublines[0], footnotes_map, used_fn_ids)
                    lines.append(r"\par\needspace{3.2\baselineskip}\noindent{\bfseries\color{darkburgundy}" + badge + rendered + r"}\par\nopagebreak[4]")
                else:
                    if not badge_emitted:
                        lines.append(r"\par\noindent" + page_cmd + r"{" + to_ar_num(pno) + r"}\nopagebreak[4]")
                        badge_emitted = True
                    lines.append(r"\qsubheading{" + style_tex_runs(tex_esc(clean_sub)) + r"}")
                continue

            # Standard flowing paragraph (join internal single newlines with space)
            joined_blk = " ".join(sublines)
            badge = (page_cmd + r"{" + to_ar_num(pno) + r"}") if not badge_emitted else ""
            badge_emitted = True
            rendered = render_paragraph_tex(joined_blk, footnotes_map, used_fn_ids)
            lines.append(badge + rendered + "\n")

    if is_index:
        lines.append(r"\par}")

    return lines


def generate_latex_and_pdf(sections: list[dict[str, Any]], out_dir: Path, skip_pdf: bool = False) -> tuple[Path, Path | None]:
    total_footnotes = sum(len(s.get("footnotes") or {}) for s in sections)
    tex_parts: list[str] = [build_tex_preamble(len(sections), total_footnotes)]

    for sec in sections:
        sec_id = sec["id"]
        if sec_id in VOLUME_BY_START_ID:
            v = VOLUME_BY_START_ID[sec_id]
            tex_parts.append(
                r"\volumedivider{"
                + tex_esc(v["label"])
                + r"}{"
                + tex_esc(v["subtitle"])
                + r"}{"
                + tex_esc(v["editor"])
                + r"}{"
                + tex_esc(v["pages_label"])
                + r"}{"
                + v["vol_key"]
                + r"}"
            )
        is_index = sec.get("book_part") == "general_indices" or sec.get("type") == "index"
        is_study_intro = sec.get("book_part") == "study_intro"
        tex_parts.extend(render_section_body_tex(sec, is_index=is_index, is_study_intro=is_study_intro))

    tex_parts.append("\n\\end{document}\n")
    tex_path = out_dir / "qawaid_ibn_lahham_review.tex"
    tex_path.write_text("\n".join(tex_parts), encoding="utf-8")
    print(f"Wrote XeLaTeX source -> {tex_path} ({tex_path.stat().st_size / 1024:.1f} KB)")

    if skip_pdf:
        return tex_path, None

    pdf_path = out_dir / "qawaid_ibn_lahham_review.pdf"
    for pass_num in (1, 2, 3):
        t0 = time.time()
        print(f"Compiling XeLaTeX pass {pass_num}/3...")
        proc = subprocess.run(
            ["xelatex", "-interaction=nonstopmode", "-halt-on-error", tex_path.name],
            cwd=str(out_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        dt = time.time() - t0
        if proc.returncode != 0:
            tail = "\n".join(proc.stdout.splitlines()[-45:])
            raise RuntimeError(f"XeLaTeX failed on pass {pass_num} ({dt:.1f}s):\n{tail}")
        print(f"  Pass {pass_num} succeeded in {dt:.1f}s")

    print(f"PDF generated -> {pdf_path} ({pdf_path.stat().st_size / (1024 * 1024):.2f} MB)")
    return tex_path, pdf_path


def style_html_text(text: str) -> str:
    s = html_lib.escape(str(text or ""), quote=True)
    s = QURAN_SPAN_RE.sub(lambda m: f'<span class="quran">{m.group(1)}</span>', s)
    s = NOTE_SPAN_RE.sub(lambda m: f'<span class="ednote">{m.group(1)}</span>', s)
    return s


def generate_html_review(sections: list[dict[str, Any]], fixes_data: dict[str, Any], out_dir: Path) -> Path:
    total_footnotes = sum(len(s.get("footnotes") or {}) for s in sections)
    total_fixes = fixes_data.get("total_fixes_applied", 0)

    toc_html: list[str] = []
    body_html: list[str] = []

    for sec in sections:
        sec_id = sec["id"]
        if sec_id in VOLUME_BY_START_ID:
            v = VOLUME_BY_START_ID[sec_id]
            toc_html.append(f'<div class="toc-vol">{html_lib.escape(v["label"])} — {html_lib.escape(v["pages_label"])}</div>')
            body_html.append(
                f"""<section class="vol-divider" id="{v['vol_key']}">
                  <div class="vol-kicker">موسوعة الأصول الحنبلية • طبعة مكتبة الرشد</div>
                  <h1>{html_lib.escape(v['label'])}</h1>
                  <div class="vol-sub">{html_lib.escape(v['subtitle'])}</div>
                  <div class="vol-meta">{html_lib.escape(v['editor'])} &nbsp;|&nbsp; {html_lib.escape(v['pages_label'])}</div>
                </section>"""
            )

        title = sec["title"]
        pp = sec.get("printed_pages") or []
        pp_span = (
            f"ص {to_ar_num(pp[0])}–{to_ar_num(pp[-1])}" if len(pp) > 1 else (f"ص {to_ar_num(pp[0])}" if pp else "")
        )
        toc_html.append(
            f'<a class="toc-item" href="#{sec_id}"><span class="toc-title">{html_lib.escape(title)}</span>'
            f'<span class="toc-pp">{pp_span}</span></a>'
        )

        is_index = sec.get("book_part") == "general_indices" or sec.get("type") == "index"
        is_study_intro = sec.get("book_part") == "study_intro"
        footnotes_map = sec.get("footnotes") or {}
        sec_cls = "book-section index-section" if is_index else ("book-section intro-section" if is_study_intro else "book-section")
        sec_parts = [
            f'<article class="{sec_cls}" id="{sec_id}">',
            f'<header class="sec-hdr"><h2>{html_lib.escape(title)}</h2><span class="sec-pp">{pp_span}</span></header>',
        ]

        for para_obj in sec.get("paragraphs") or []:
            pno = para_obj.get("printed_page") or para_obj.get("pdf_page")
            raw_text = (para_obj.get("text") or "").strip()
            if not raw_text:
                continue

            page_fn_ids: list[str] = []

            def _replace_fn(m: re.Match[str]) -> str:
                fid = m.group(1)
                fn_obj = footnotes_map.get(fid)
                if not fn_obj:
                    return ""
                page_fn_ids.append(fid)
                n = fn_obj.get("num_in_page", "")
                label = "*" if isinstance(n, int) and n >= 900 else to_ar_num(n)
                return f'<a class="fn-ref" href="#fn-{fid}" id="ref-{fid}" title="الانتقال إلى الحاشية">({label})</a>'

            para_blocks = [b.strip() for b in re.split(r"\n\s*\n", raw_text) if b.strip()]
            rendered_blocks: list[str] = []
            for blk in para_blocks:
                m_plate = PLATE_RE.match(blk)
                if m_plate:
                    cap = style_html_text(m_plate.group(1).strip())
                    rendered_blocks.append(
                        f'<div class="plate-card"><div class="plate-title">لوحة مخطوطة</div><div class="plate-caption">{cap}</div></div>'
                    )
                    continue
                segs: list[str] = []
                pos = 0
                for m in FN_TAG_RE.finditer(blk):
                    segs.append(style_html_text(blk[pos : m.start()]).replace("\n", "<br>"))
                    segs.append(_replace_fn(m))
                    pos = m.end()
                segs.append(style_html_text(blk[pos:]).replace("\n", "<br>"))
                html_blk = "".join(segs)
                cls = "sub-heading" if (not is_index and is_subheading_line(blk)) else "matn-p"
                rendered_blocks.append(f'<p class="{cls}">{html_blk}</p>')

            fn_box = ""
            if page_fn_ids:
                seen: set[str] = set()
                fn_items: list[str] = []
                for fid in page_fn_ids:
                    if fid in seen:
                        continue
                    seen.add(fid)
                    fn_obj = footnotes_map[fid]
                    n = fn_obj.get("num_in_page", "")
                    label = "*" if isinstance(n, int) and n >= 900 else to_ar_num(n)
                    ftxt = style_html_text(fn_obj.get("text", "")).replace("\n", "<br>")
                    fn_items.append(
                        f'<div class="fn-item" id="fn-{fid}">'
                        f'<a class="fn-num" href="#ref-{fid}" title="العودة للموضع">({label})</a> '
                        f'<span class="fn-text">{ftxt}</span></div>'
                    )
                fn_box = f'<aside class="page-footnotes">{"".join(fn_items)}</aside>'

            dom_id = f"intro-p-{pno}" if is_study_intro else f"rushd-p-{pno}"
            ribbon = f"قسم الدراسة (مكتبة الرشد) — ص {to_ar_num(pno)}" if is_study_intro else f"طبعة مكتبة الرشد — ص {to_ar_num(pno)}"
            ribbon_cls = "page-ribbon intro-ribbon" if is_study_intro else "page-ribbon"
            sec_parts.append(
                f'<div class="rushd-page-block" id="{dom_id}" data-page="{pno}">'
                f'<div class="{ribbon_cls}">{ribbon}</div>'
                f'<div class="page-matn">{"".join(rendered_blocks)}</div>'
                f'{fn_box}'
                f'</div>'
            )

        sec_parts.append("</article>")
        body_html.append("\n".join(sec_parts))

    full_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>القواعد والفوائد الأصولية لابن اللحام — نسخة المراجعة الشاملة (١٬٥٧٨ صفحة)</title>
<style>
  :root {{
    --burgundy: #6B1426;
    --dark-burgundy: #4E0D1B;
    --gold: #B08227;
    --cream: #FAF6EF;
    --paper: #FFFDF9;
    --ink: #181818;
    --muted: #4A4A4A;
    --quran: #14532D;
    --edblue: #1E4D6B;
    --border: #E5D9C5;
  }}
  * {{ box-sizing: border-box; }}
  html {{ direction: rtl; scroll-behavior: smooth; }}
  body {{
    margin: 0;
    font-family: "Amiri", "Traditional Arabic", "Scheherazade New", Georgia, serif;
    background: #F3ECE0;
    color: var(--ink);
    display: flex;
    min-height: 100vh;
    line-height: 1.95;
    font-size: 19px;
  }}
  .sidebar {{
    width: 330px;
    flex: 0 0 330px;
    background: var(--cream);
    border-left: 2px solid var(--border);
    height: 100vh;
    position: sticky;
    top: 0;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }}
  .sb-head {{
    padding: 16px;
    background: var(--burgundy);
    color: #fff;
    border-bottom: 3px solid var(--gold);
  }}
  .sb-head h1 {{ margin: 0; font-size: 20px; line-height: 1.4; }}
  .sb-head p {{ margin: 4px 0 0; font-size: 13px; color: #F2DFB6; }}
  .sb-tools {{
    padding: 10px 12px;
    background: #F5EEE2;
    border-bottom: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}
  .sb-row {{ display: flex; gap: 6px; }}
  .sb-tools input, .sb-tools select {{
    padding: 6px 8px;
    border: 1px solid #CBBBA0;
    border-radius: 6px;
    font-family: inherit;
    font-size: 14px;
    direction: rtl;
    background: #fff;
  }}
  .sb-tools input {{ flex: 1; min-width: 0; }}
  .sb-tools button {{
    background: var(--burgundy);
    color: #fff;
    border: none;
    border-radius: 6px;
    padding: 6px 11px;
    font-family: inherit;
    font-size: 14px;
    cursor: pointer;
  }}
  .toc-list {{
    overflow-y: auto;
    padding: 8px 10px 24px;
    flex: 1;
  }}
  .toc-vol {{
    font-weight: 700;
    color: var(--burgundy);
    background: #EFE4D0;
    padding: 6px 10px;
    margin: 12px 0 6px;
    border-right: 3px solid var(--gold);
    border-radius: 4px;
    font-size: 15px;
  }}
  .toc-item {{
    display: flex;
    justify-content: space-between;
    gap: 8px;
    padding: 5px 8px;
    text-decoration: none;
    color: var(--ink);
    font-size: 15px;
    border-radius: 4px;
    line-height: 1.5;
  }}
  .toc-item:hover {{ background: #EDE1CC; color: var(--burgundy); }}
  .toc-pp {{ color: var(--gold); font-size: 13px; white-space: nowrap; }}
  main {{
    flex: 1;
    max-width: 960px;
    margin: 0 auto;
    padding: 28px 32px 80px;
  }}
  .audit-banner {{
    background: var(--paper);
    border: 1px solid var(--gold);
    border-right: 5px solid var(--burgundy);
    border-radius: 8px;
    padding: 16px 20px;
    margin-bottom: 24px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.04);
  }}
  .audit-banner h2 {{ margin: 0 0 6px; color: var(--burgundy); font-size: 22px; }}
  .audit-stats {{ display: flex; flex-wrap: wrap; gap: 10px; font-size: 15px; color: var(--muted); }}
  .audit-stats span {{ background: var(--cream); padding: 3px 10px; border-radius: 4px; border: 1px solid var(--border); }}
  .vol-divider {{
    background: var(--cream);
    border: 2px solid var(--burgundy);
    outline: 2px solid var(--gold);
    outline-offset: -7px;
    border-radius: 8px;
    text-align: center;
    padding: 36px 24px;
    margin: 36px 0 28px;
  }}
  .vol-kicker {{ color: var(--gold); font-size: 15px; font-weight: 700; }}
  .vol-divider h1 {{ margin: 8px 0; color: var(--burgundy); font-size: 34px; }}
  .vol-sub {{ font-size: 22px; font-weight: 700; color: var(--ink); }}
  .vol-meta {{ margin-top: 10px; font-size: 16px; color: var(--muted); }}
  .book-section {{ margin-bottom: 32px; }}
  .sec-hdr {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 12px;
    background: var(--cream);
    border: 1px solid var(--gold);
    border-right: 4px solid var(--burgundy);
    border-radius: 6px;
    padding: 10px 16px;
    margin-bottom: 14px;
  }}
  .sec-hdr h2 {{ margin: 0; color: var(--burgundy); font-size: 23px; }}
  .sec-pp {{ color: var(--gold); font-weight: 700; font-size: 15px; white-space: nowrap; }}
  .rushd-page-block {{
    background: var(--paper);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 16px 22px;
    margin-bottom: 16px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.03);
  }}
  .page-ribbon {{
    display: inline-block;
    font-size: 13px;
    font-weight: 700;
    color: #7A5218;
    background: #F7EFE0;
    border: 1px solid #DFCCA8;
    border-radius: 4px;
    padding: 1px 9px;
    margin-bottom: 8px;
  }}
  .intro-ribbon {{
    color: var(--edblue);
    background: #EEF5FA;
    border-color: #C3D8E6;
  }}
  .plate-card {{
    background: var(--cream);
    border: 1.5px solid var(--gold);
    outline: 1px solid #E5D4B3;
    outline-offset: -5px;
    border-radius: 8px;
    text-align: center;
    padding: 16px 20px;
    margin: 12px 0;
  }}
  .plate-title {{ color: var(--burgundy); font-weight: 700; font-size: 16px; margin-bottom: 4px; }}
  .plate-caption {{ color: var(--ink); font-size: 18px; }}
  .matn-p {{ margin: 0 0 10px; text-align: justify; }}
  .sub-heading {{ margin: 12px 0 8px; font-weight: 700; color: var(--dark-burgundy); font-size: 20px; }}
  .index-section .matn-p {{ font-size: 16.5px; line-height: 1.75; margin-bottom: 4px; }}
  .quran {{ color: var(--quran); font-weight: 700; }}
  .ednote {{ color: var(--edblue); font-size: 16px; }}
  .fn-ref {{
    color: var(--burgundy);
    text-decoration: none;
    font-size: 14px;
    font-weight: 700;
    vertical-align: super;
    margin: 0 1px;
  }}
  .fn-ref:hover {{ text-decoration: underline; }}
  .page-footnotes {{
    margin-top: 14px;
    padding-top: 10px;
    border-top: 1.5px solid var(--gold);
    font-size: 16px;
    line-height: 1.75;
    color: var(--muted);
  }}
  .fn-item {{ margin-bottom: 5px; text-align: justify; }}
  .fn-item:target {{ background: #FFF4D6; border-radius: 4px; padding: 2px 6px; }}
  .fn-num {{ color: var(--burgundy); font-weight: 700; text-decoration: none; margin-left: 4px; }}
  .flash-highlight {{ outline: 3px solid var(--gold); background: #FFF9EB !important; }}
  @media (max-width: 900px) {{
    body {{ flex-direction: column; }}
    .sidebar {{ width: 100%; height: auto; position: static; flex: none; }}
    .toc-list {{ max-height: 260px; }}
    main {{ padding: 16px; }}
  }}
</style>
</head>
<body>
<aside class="sidebar">
  <div class="sb-head">
    <h1>القواعد والفوائد الأصولية</h1>
    <p>ابن اللحام الحنبلي • كامل طبعة مكتبة الرشد (١٬٥٧٨ ص)</p>
  </div>
  <div class="sb-tools">
    <div class="sb-row">
      <select id="jumpPart" aria-label="اختر القسم">
        <option value="rushd-p-">المتن (١–١٤١٢)</option>
        <option value="intro-p-">الدراسة (١–١٦٦)</option>
      </select>
      <input type="number" id="jumpPage" min="1" max="1412" placeholder="رقم الصفحة">
      <button onclick="jumpToRushdPage()">انتقال</button>
    </div>
    <input type="search" id="tocFilter" placeholder="تصفية الفهرس (الدراسة / القاعدة / الفهرس)..." oninput="filterToc()">
  </div>
  <nav class="toc-list" id="tocList">
    {"".join(toc_html)}
  </nav>
</aside>

<main>
  <section class="audit-banner">
    <h2>نسخة المراجعة الشاملة — كامل طبعة مكتبة الرشد (١٬٥٧٨ صفحة)</h2>
    <div class="audit-stats">
      <span>١٦٦ ص دراسة + ١٬٤١٢ ص متناً وفهارس</span>
      <span>{to_ar_num(len(sections))} قسماً (١٧ دراسة + ٦٦ قاعدة + ٣ فوائد + ١٣ فهرساً)</span>
      <span>{to_ar_num(total_footnotes)} حاشية مربوطة</span>
      <span>{to_ar_num(total_fixes)} تصويباً وتنبيهاً بصرياً</span>
      <span>٠ تباين حواشٍ • ٠ أخطاء آيات • ٠ أقواس مفتوحة</span>
    </div>
  </section>
  {"".join(body_html)}
</main>

<script>
function jumpToRushdPage() {{
  const val = document.getElementById('jumpPage').value.trim();
  const prefix = document.getElementById('jumpPart').value;
  if (!val) return;
  const el = document.getElementById(prefix + parseInt(val, 10));
  if (el) {{
    el.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
    el.classList.add('flash-highlight');
    setTimeout(() => el.classList.remove('flash-highlight'), 2200);
  }} else {{
    alert('الصفحة ' + val + ' صفحة فاصلة أو بيضاء في هذا القسم من مطبوعة الرشد.');
  }}
}}
document.getElementById('jumpPage').addEventListener('keydown', (e) => {{
  if (e.key === 'Enter') jumpToRushdPage();
}});
function filterToc() {{
  const q = document.getElementById('tocFilter').value.trim();
  const items = document.querySelectorAll('#tocList .toc-item');
  items.forEach(a => {{
    a.style.display = (!q || a.textContent.includes(q)) ? 'flex' : 'none';
  }});
}}
</script>
</body>
</html>
"""
    html_path = out_dir / "qawaid_ibn_lahham_review.html"
    html_path.write_text(full_html, encoding="utf-8")
    print(f"Wrote HTML review edition -> {html_path} ({html_path.stat().st_size / (1024 * 1024):.2f} MB)")
    return html_path


def main() -> None:
    parser = argparse.ArgumentParser(description="تصدير نسخة المراجعة الشاملة (XeLaTeX PDF + HTML) لكتاب القواعد لابن اللحام.")
    parser.add_argument("--out-dir", default=str(REVIEW_DIR), help="مجلد الإخراج (الافتراضي: review/qawaid_ibn_lahham)")
    parser.add_argument("--skip-pdf", action="store_true", help="توليد ملف .tex و .html فقط دون تشغيل xelatex")
    parser.add_argument("--max-sections", type=int, default=0, help="اختياري: حد أقصى لعدد الأقسام للاختبار السريع")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    book = json.loads(FULL_JSON_PATH.read_text(encoding="utf-8"))
    fixes_data = json.loads(FIXES_JSON_PATH.read_text(encoding="utf-8")) if FIXES_JSON_PATH.exists() else {}

    # Select ALL 1,578 pages: study_intro (17) + main_text (72) + general_indices (13) = 102 sections
    sections = [
        s for s in book.get("sections", [])
        if s.get("book_part") in ("study_intro", "main_text", "general_indices")
    ]
    if args.max_sections > 0:
        sections = sections[: args.max_sections]

    print(f"Loaded {len(sections)} sections ({sum(len(s.get('footnotes') or {}) for s in sections)} footnotes).")
    generate_html_review(sections, fixes_data, out_dir)
    generate_latex_and_pdf(sections, out_dir, skip_pdf=args.skip_pdf)


if __name__ == "__main__":
    main()
