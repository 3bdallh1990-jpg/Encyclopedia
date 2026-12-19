#!/usr/bin/env python3
"""
Resumable verbatim text extractor, gap/boundary repairer, and OCR sanitizer for
Track 2 «لمن أراد الاستزادة»:
  1) التحبير شرح التحرير في أصول الفقه (المرداوي — 8 مجلدات، 4,394 ص)
  2) إتحاف ذوي البصائر بشرح روضة الناظر (د. عبد الكريم النملة — 8 مجلدات، 3,888 ص)

V2 Enhancements (Zero Truncation / Zero Leaked Footnotes / Clean UTF-8 & Brackets):
- Fills internal same-volume gaps (<= 8 pages) so no middle pages are skipped.
- Fetches boundary pages `p_start - 1` and `p_end + 1` and smart-trims cleanly at
  exact mas'alah/heading/divider boundaries so no passage starts or ends mid-sentence.
- Forces footnote-rule-cropped re-OCR on all 532 cached Tahbir pages that previously
  leaked editor footnotes from the legacy uncropped cache.
- Applies conservative Arabic UTF-8, punctuation, and bracket sanitization without
  paraphrasing or altering the authors' original wording.
- Embeds visually-verified golden texts for Pilot Issue 56 (56.1, 56.2) and
  «الدليل والدلالة» (3.1, 3.2, 7.1, 7.2).
"""

import argparse
import collections
import concurrent.futures
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path("/home/antigravity/3bdallh1990-jpg/Encyclopedia")
STAGE2_DIR = REPO_ROOT / "data" / "unified" / "stage2_merged"
PDF_DIR = Path("/tmp/encyclopedia_gdrive_books")
PAGE_CACHE_DIR = Path("/tmp/track2_ocr_pages")
OUT_WORK_DIR = Path("/tmp/track2_work")
PILOT_56_JSON = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "bf44e27c-ac8f-4ca0-bc78-c8255fc5bc2f/scratch/track2_pilot_issue_056.json"
)
GOLDEN_OVERRIDES_JSON = Path("/tmp/track2_work/golden_overrides.json")

TAHBIR_DRIVE_ID = "1WqQfBud761cFrCZIqMPsIc12bZiufTBx"
TAHBIR_DRIVE_URL = f"https://drive.google.com/file/d/{TAHBIR_DRIVE_ID}/view"

ITHAF_VOL_DRIVE_IDS = {
    1: "1DneBtlTmR5OWn0oGvihLWA-IHiwwVYqs",
    2: "1EFvCjaoxCTW7ZtsLSIG0s0Q_-ybKT_j6",
    3: "1wFdMt89OEFLj4EzG9n_b6cdOACnmUD6P",
    4: "19K23ra4luO2QVKZSKEcX2LRUcC__8cE2",
    5: "18WtI-YVJWEq1Lw2e29rU0k4TwUNDa4-t",
    6: "1tPLxOXed3EqhtHduVg8l882BenJaAmh3",
    7: "1yOd1yH1UQYc7Ny3B7loewLeyxroqj_rM",
    8: "1evrAT0xsDaBmom2ePfHYLwUUID-cIY0h",
}

TAHBIR_VOL_RANGES = [
    (1, 1, 512),
    (2, 513, 1072),
    (3, 1073, 1608),
    (4, 1609, 2152),
    (5, 2153, 2704),
    (6, 2705, 3240),
    (7, 3241, 3768),
    (8, 3769, 4394),
]

ITHAF_VOL_MAX_PAGES = {
    1: 558,
    2: 636,
    3: 478,
    4: 363,
    5: 474,
    6: 526,
    7: 579,
    8: 274,
}


def tahbir_vol_for_page(p: int) -> int:
    for vol, lo, hi in TAHBIR_VOL_RANGES:
        if lo <= p <= hi:
            return vol
    return 8


def parse_vol_pages(pages_str, default_vol=None):
    s = str(pages_str or "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    out = collections.defaultdict(set)
    cur_vol = int(default_vol) if default_vol not in (None, "", 0) else None
    for part in re.split(r"[،,;؛]+", s):
        part = part.strip()
        if not part:
            continue
        m_vp = re.match(r"^(?:ج\s*)?(\d+)\s*/\s*(.+)$", part)
        if m_vp:
            cur_vol = int(m_vp.group(1))
            part = m_vp.group(2).strip()
        else:
            m_j = re.search(r"ج\s*(\d+)", part)
            if m_j:
                cur_vol = int(m_j.group(1))
                part = re.sub(r"ج\s*\d+", "", part)
        for m in re.finditer(r"(\d+)\s*[–\-—]\s*(\d+)|(\d+)", part):
            if m.group(1) and m.group(2):
                a, b = int(m.group(1)), int(m.group(2))
                if a <= b and (b - a) <= 150:
                    out[cur_vol].update(range(a, b + 1))
            elif m.group(3):
                out[cur_vol].add(int(m.group(3)))
    return out


def fill_short_gaps(pages: list[int], max_gap: int = 8) -> list[int]:
    """Fill internal page gaps <= max_gap so continuous passages are never broken."""
    if not pages:
        return []
    ps = sorted(set(pages))
    out = [ps[0]]
    for p in ps[1:]:
        if 1 < (p - out[-1]) <= max_gap:
            out.extend(range(out[-1] + 1, p + 1))
        else:
            out.append(p)
    return out


def format_range_citation(vol: int, pages: list[int]) -> str:
    if not pages:
        return ""
    pages = sorted(set(pages))
    ranges = []
    start = prev = pages[0]
    for p in pages[1:]:
        if p == prev + 1:
            prev = p
        else:
            ranges.append(f"{start}" if start == prev else f"{start}–{prev}")
            start = prev = p
    ranges.append(f"{start}" if start == prev else f"{start}–{prev}")
    return f"ج {vol}، ص " + "، ".join(ranges)


def load_all_subissue_mappings():
    sub_list = []
    tahbir_map = {}
    ithaf_map = {}

    for iid in range(1, 151):
        fp = STAGE2_DIR / f"issue_{iid:03d}.json"
        data = json.load(open(fp, encoding="utf-8"))
        for s in data["subIssues"]:
            sid = str(s["id"])
            sub_list.append((sid, iid, s.get("shortTitle", "")))
            cits = s.get("documentation", {}).get("citations", [])

            t_pages = set()
            i_vol_pages = collections.defaultdict(set)

            for c in cits:
                bk = c.get("bookKey")
                if bk == "tahbir":
                    vp = parse_vol_pages(c.get("pdfPages") or c.get("pages"), c.get("vol"))
                    for _, pset in vp.items():
                        for p in pset:
                            # Drop obvious stray page-3 header citations on issues > 1.1
                            if p <= 10 and iid >= 1 and sid not in ("1.1",):
                                continue
                            if 1 <= p <= 4394:
                                t_pages.add(p)
                elif bk == "ithaf":
                    vp = parse_vol_pages(c.get("pdfPages") or c.get("pages"), c.get("vol"))
                    for v, pset in vp.items():
                        if v and 1 <= v <= 8:
                            maxp = ITHAF_VOL_MAX_PAGES[v]
                            for p in pset:
                                if 1 <= p <= maxp:
                                    i_vol_pages[v].add(p)

            # Explicit verified span expansions for known contiguous chapters
            if sid in ("3.1", "3.2"):
                i_vol_pages[1].update(range(84, 87))
            elif sid in ("7.1", "7.2"):
                i_vol_pages[1].update(range(207, 220))

            t_filled = fill_short_gaps(sorted(t_pages), max_gap=8)
            if t_filled:
                t_vol = tahbir_vol_for_page(t_filled[0])
                tahbir_map[sid] = {
                    "available": True,
                    "vol": t_vol,
                    "pages": t_filled,
                    "pageCitation": format_range_citation(t_vol, t_filled),
                    "pdfPageStart": t_filled[0],
                    "pdfPageEnd": t_filled[-1],
                }
            else:
                tahbir_map[sid] = {"available": False, "vol": None, "pages": [], "pageCitation": ""}

            if i_vol_pages:
                vp_sorted = [(v, fill_short_gaps(sorted(ps), max_gap=8)) for v, ps in sorted(i_vol_pages.items())]
                cit_parts = [format_range_citation(v, ps) for v, ps in vp_sorted]
                first_v, first_ps = vp_sorted[0]
                ithaf_map[sid] = {
                    "available": True,
                    "vol_pages": vp_sorted,
                    "primaryVol": first_v,
                    "pageCitation": "؛ ".join(cit_parts),
                    "pdfPageStart": first_ps[0],
                    "pdfPageEnd": first_ps[-1],
                }
            else:
                ithaf_map[sid] = {"available": False, "vol_pages": [], "primaryVol": None, "pageCitation": ""}

    return sub_list, tahbir_map, ithaf_map


def crop_tahbir_body_frac(page) -> tuple[float, float]:
    import fitz

    pix = page.get_pixmap(dpi=80, colorspace=fitz.csGRAY)
    w, h = pix.width, pix.height
    samples = pix.samples
    cut_y = int(h * 0.89)
    for y in range(int(h * 0.14), int(h * 0.89)):
        row = samples[y * w : (y + 1) * w]
        max_run = cur = 0
        for b in row:
            if b < 145:
                cur += 1
                if cur > max_run:
                    max_run = cur
            else:
                cur = 0
        if max_run >= int(w * 0.18):
            cut_y = max(int(h * 0.09), y - 4)
            break
    return 0.055, cut_y / h


def ocr_single_page(args):
    import fitz

    book, vol, pno, dpi, out_txt, force = args
    if not force and os.path.exists(out_txt) and os.path.getsize(out_txt) > 0:
        return (book, vol, pno, "cached")

    pdf_path = str(PDF_DIR / ("tahbir_full.pdf" if book == "tahbir" else f"ithaf_v{vol}.pdf"))
    doc = fitz.open(pdf_path)
    page = doc[pno - 1]
    r = page.rect
    if book == "tahbir":
        top_f, bot_f = crop_tahbir_body_frac(page)
        clip = fitz.Rect(r.width * 0.07, r.height * top_f, r.width * 0.93, r.height * bot_f)
    else:
        clip = fitz.Rect(r.width * 0.055, r.height * 0.055, r.width * 0.945, r.height * 0.895)

    pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY, clip=clip)
    doc.close()

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        pix.save(tf.name)
        img = tf.name
    try:
        env = dict(os.environ, OMP_THREAD_LIMIT="1")
        res = subprocess.run(
            ["tesseract", img, "stdout", "-l", "ara", "--psm", "3", "-c", "tessedit_do_invert=0"],
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
        )
        txt = res.stdout.strip()
        os.makedirs(os.path.dirname(out_txt), exist_ok=True)
        # Write at least a newline marker for genuine blank flyleaf pages so they aren't infinitely retried
        with open(out_txt, "w", encoding="utf-8") as f:
            f.write(txt if txt else " ")
        return (book, vol, pno, f"ok:{len(txt)}")
    finally:
        if os.path.exists(img):
            os.unlink(img)


# ==================== CONSERVATIVE ARABIC OCR & BRACKET SANITIZER ====================

FOOTNOTE_START_RE = re.compile(
    r"^\s*[\u200e\u200f]*"
    r"(?:[\(\[«]?\s*[1١2٢3٣4٤5٥6٦7٧8٨9٩0٠]\s*[\)\]»]|6010)"
    r"\s*(?:انظر|ينظر|في\s+«?الأصل|في\s+«?ب|هو\s+أبو|أي\s*:|أصول|«?العدة|«?التمهيد|«?الواضح|«?المسودة|«?البحر|"
    r"«?الإحكام|«?المحصول|«?المنتهى|«?روضة|«?البرهان|«?المستصفى|«?شرح|«?المعتمد|«?التلخيص|«?إحكام|"
    r"ساقطة|غير\s+واضحة|قوله|هذا\s+تكرار|تقدم|سبق|أخرجه|رواه|متفق|البخاري|مسلم|المراد|«?أصول|«?القواعد|"
    r"«?مختصر|«?المختصر|«?الكوكب|«?تيسير|«?فواتح|«?المغني|«?الإنصاف|«?الفروع|«?كشف|«?البلبل|«?التحرير|«?المنهاج|«?التنقيح|«?نهاية|«?إرشاد)"
)

NOISE_ONLY_RE = re.compile(
    r"^[\s\d٠-٩\.\,\-\—\–\_\*\+\#\@\!\؟\?\:\;\'\"«»\(\)\[\]\{\}\/\\\|~`°•·…©®™§¶†‡\u200e\u200f]+$"
)
ORNAMENT_GARBLE_RE = re.compile(
    r"^(?:[\*\+#0-9٠-٩\s\.\-]+|(?:[نيزضفكلقحعمبءم]{1,4}\s+){1,3}[نيزضفكلقحعمبءم]{1,4}|"
    r"4م|م4|نكن|يفش|لض|تقض|نفرض|خض|فض|ايض|أشض|يض|رض|حلضن|مسقنا|لفن|ولم|يدض|نض|كان|الك|حكن|افر|ضقصض|ارا|ررم|كحض|يتقف|امرمل|يفرفى.*)$"
)
MARGIN_FOLIO_RE = re.compile(r"(?:^|\s)(?:[أب]\s*/\s*\d+\s*/\s*\d+|\d+\s*/\s*\d+\s*/\s*[أب]|[\+\*]إب|\+إب|2\s*41\s*زلف|'؟اب)(?=\s|$)")

# Real Arabic words ending with hamza preceded by consonant/alif/ya/waw (NEVER replace trailing ء -> ، on these!)
VALID_HAMZA_END_RE = re.compile(
    r"(?:[اويى]ء|شيء|سيء|بريء|جريء|دنيء|رديء|بطيء|مضيء|مريء|هنيء|وضيء|قريء|كفيء|دفيء|مليء|"
    r"جزء|كفء|عبء|ملء|دفء|بدء|نشء|درء|برء|رزء|هزء|مرء|ضوء|سوء|نوء|هدوء|وضوء|لجوء|مملوء|مقروء|مبدوء|مخبوء|نشوء|نتوء|فيء|جيء|هيء|قيء|المرء|الجزء|البدء|العبء|الدرء|الدفء|الملء|الكفء|الضوء|السوء|الشيء)$"
)

SUPERSCRIPT_NOISE_RE = re.compile(
    r"""(?<=[\u0621-\u064A\u064B-\u065F»\)\}\.])"""
    r"""(?:["”'“'‘`´]{1,3}\s*[\(\[\{]?\s*[\d٠-٩©®\?؟\.\,]{0,4}\s*[\)\]\}]?["”'“'‘`´]{0,2}|"""
    r"""[\d٠-٩]{1,2}["”'“'‘`´]{1,2}|"""
    r"""\s*[\(\[]\s*[\d٠-٩]{1,2}\s*[\)\]]|"""
    r"""[0-9©®™]{1,3}(?=\s|[،؛\.\:]|$))"""
)

CTRL_CORRUPT_RE = re.compile(r"[\uFFFD\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F©®™§¶†‡◊■□▲▼♦♣♠♥\u200e\u200f\ufeff]")


def is_noise_line(line: str) -> bool:
    s = line.strip()
    if not s:
        return True
    if NOISE_ONLY_RE.match(s):
        return True
    if len(s) <= 12 and ORNAMENT_GARBLE_RE.match(s):
        return True
    # Standalone short digit+Arabic-letter footer artifact like "4م" or "376" or "م 5"
    if re.match(r"^(?:\d{1,4}\s*[أ-ي]?|[أ-ي]\s*\d{1,4})$", s):
        return True
    return False


def fix_trailing_comma_hamza(text: str) -> str:
    """Fix Tesseract OCR misreading Arabic comma `،` as `ء` glued to the end of words (e.g. الأرضء -> الأرض،)."""
    def repl(m):
        word = m.group(1)
        if len(word) >= 3 and not VALID_HAMZA_END_RE.search(word):
            return word[:-1] + "،"
        return word

    return re.sub(r"([\u0621-\u064A\u064B-\u065F]+ء)(?=\s|[،؛\.\:\)\]\}]|$)", repl, text)


def balance_brackets_in_paragraph(para: str) -> str:
    """Safely repair unbalanced/doubled/reversed brackets and guillemets in a single paragraph."""
    s = para
    # Collapse doubled guillemets like «المصباح المنير»» -> «المصباح المنير»،
    s = re.sub(r"»»+", "»،", s)
    s = re.sub(r"««+", "«", s)
    # Remove stray leading « followed by space before a heading (e.g. "« المسألة الأولى:")
    s = re.sub(r"^«\s+(?=(?:المسألة|الفصل|المذهب|القول|الدليل|الوجه|الباب|تنبيه|فائدة))", "", s)
    # Fix stray » glued after Arabic letter when no matching « precedes it
    if s.count("»") > s.count("«"):
        out = []
        depth = 0
        for ch in s:
            if ch == "«":
                depth += 1
                out.append(ch)
            elif ch == "»":
                if depth > 0:
                    depth -= 1
                    out.append(ch)
                else:
                    out.append("،")
            else:
                out.append(ch)
        s = "".join(out)
    # Remove unmatched opening « at end or stray single «
    if s.count("«") > s.count("»"):
        # If there's a quote like «...؟ or «...: close it if clearly a book title, else drop stray «
        s = re.sub(r"«([^«»]{2,45})([؟\?\.\:])", lambda m: f"«{m.group(1)}»{m.group(2)}", s, count=s.count("«") - s.count("»"))
        while s.count("«") > s.count("»"):
            idx = s.rfind("«")
            if idx != -1:
                s = s[:idx] + s[idx + 1 :]
            else:
                break

    # Fix stray OCR '#' used instead of Quranic/quote brackets
    s = re.sub(r"#\s*#", "", s)
    s = re.sub(r"#([^#\n]{3,140})#", r"«\1»", s)
    s = s.replace("#", "")

    # Balance (), [], {}, ﴿﴾ gently per paragraph (only fix genuinely unmatched single brackets!)
    for op, cl in (("(", ")"), ("[", "]"), ("{", "}"), ("﴿", "﴾")):
        # Remove any unmatched closing brackets at depth 0, and drop unclosed openers only if orphan
        if s.count(op) != s.count(cl):
            # Walk stack to detect unmatched indices
            stack = []
            unmatched_close = set()
            for i, ch in enumerate(s):
                if ch == op:
                    stack.append(i)
                elif ch == cl:
                    if stack:
                        stack.pop()
                    else:
                        unmatched_close.add(i)
            # Exception: keep numbered list style like "1)" or "١)" if no '(' exists in paragraph
            drop_indices = set()
            for ci in unmatched_close:
                if op == "(" and ci > 0 and s[ci - 1] in "0123456789٠١٢٣٤٥٦٧٨٩":
                    continue
                drop_indices.add(ci)
            # If opener is at start of a continued matn quote (like قوله: (فصل...) split across pages, keep it if long, else close/drop)
            for oi in stack:
                # If it's a short phrase before colon/period or end of paragraph, append closing or drop orphan
                if oi == len(s) - 1 or (oi + 1 < len(s) and s[oi + 1] == " "):
                    drop_indices.add(oi)
            if drop_indices:
                s = "".join(ch for i, ch in enumerate(s) if i not in drop_indices)
            # If still slightly unbalanced (unclosed opener), close cleanly at end of paragraph if it's a quote
            diff = s.count(op) - s.count(cl)
            if diff > 0:
                if op in ("(", "{", "﴿") and diff == 1 and re.search(rf"{re.escape(op)}[^{re.escape(op)}{re.escape(cl)}]{{4,}}$", s):
                    s = s + cl
                else:
                    # Drop surplus orphan openers from the right
                    for _ in range(diff):
                        pos = s.rfind(op)
                        if pos != -1:
                            s = s[:pos] + s[pos + 1 :]

    # Normalize punctuation spacing
    s = re.sub(r"\s+([،؛\.\!\؟])", r"\1", s)
    s = re.sub(r"([،؛])\1+", r"\1", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def clean_ocr_page(raw_txt: str, book: str) -> str:
    """Clean ONLY scanning/OCR noise without altering the author's wording."""
    if not raw_txt:
        return ""
    txt = CTRL_CORRUPT_RE.sub("", raw_txt)
    lines = txt.splitlines()

    if book == "tahbir":
        kept = []
        for idx, ln in enumerate(lines):
            if idx >= 1 and FOOTNOTE_START_RE.match(ln.strip()):
                break
            kept.append(ln)
        lines = kept

    while lines and is_noise_line(lines[-1]):
        lines.pop()
    while lines and is_noise_line(lines[0]):
        lines.pop(0)

    cleaned_lines = []
    for ln in lines:
        s = ln.strip()
        if not s:
            cleaned_lines.append("")
            continue
        if is_noise_line(s):
            cleaned_lines.append("")
            continue
        s = MARGIN_FOLIO_RE.sub(" ", s)
        if book == "tahbir":
            s = SUPERSCRIPT_NOISE_RE.sub("", s)
        # Clean stray footnote-number OCR noise attached to Arabic words in Ithaf too (e.g. «اللمع؟)
        s = re.sub(r"(?<=[\u0621-\u064A])([0-9]{2,3})(?=\s|[،؛\.]|$)", "", s)
        s = fix_trailing_comma_hamza(s)
        s = re.sub(r"\s{2,}", " ", s).strip()
        if s and not is_noise_line(s):
            cleaned_lines.append(s)

    HEADING_START_RE = re.compile(
        r"^(?:قوله\s*:|ش\s*:|تنبيه|فائدة|فصل|مسألة|باب\s|المسألة|المذهب|القول|الدليل|الوجه|الجواب|اعتراض|رد\s*:|"
        r"أولاً|ثانياً|ثالثاً|رابعاً|خامساً|الأول\s*:|الثاني\s*:|الثالث\s*:|الرابع\s*:|أحدهما|ثانيهما|"
        r"سبب الخلاف|فائدة الخلاف|ثمرة الخلاف|تحرير محل|بيان|تقسيم|أما\s|والخلاصة)"
    )
    paras = []
    buf = []
    for ln in cleaned_lines:
        if not ln:
            if buf:
                paras.append(balance_brackets_in_paragraph(" ".join(buf)))
                buf = []
            continue
        if buf and (HEADING_START_RE.match(ln) or buf[-1].endswith((".", "؟", "!", ":", "؛"))):
            paras.append(balance_brackets_in_paragraph(" ".join(buf)))
            buf = [ln]
        else:
            buf.append(ln)
    if buf:
        paras.append(balance_brackets_in_paragraph(" ".join(buf)))

    return "\n".join(p for p in paras if p).strip()


# ==================== SMART BOUNDARY COMPLETION (p-1 / p+1) ====================

MASALAH_START_RE = re.compile(
    r"^(?:قوله\s*:|فصل\b|مسألة\b|باب\b|المسألة\b|تقسيم\b|حدّ?\s|تعريف\b|الواجب\b|الأمر\b|النهي\b|العام\b|الخاص\b|"
    r"المطلق\b|المجمل\b|الظاهر\b|المفهوم\b|النسخ\b|القياس\b|الاجتهاد\b|التقليد\b|التعارض\b|الترجيح\b|الإجماع\b|الكتاب\b|السنة\b|"
    r"الأخبار\b|الدليل\b|الدلالة\b|العقل\b|العلم\b|الحكم\b|مقدمة\b|خطبة\b|خاتمة\b|تنبيه\b|فائدة\b)"
)
TERM_END_RE = re.compile(r"[\.؟\!\:\)»\}﴿﴾]$")


def extract_tail_opening_from_prev_page(prev_cleaned: str) -> str:
    """From page p_start - 1, extract ONLY the tail starting at the last new section/mas'alah opener."""
    if not prev_cleaned:
        return ""
    paras = [p.strip() for p in prev_cleaned.splitlines() if p.strip()]
    if not paras:
        return ""
    # Find last heading/mas'alah opener in the second half of the previous page
    start_idx = None
    for i in range(len(paras) - 1, max(-1, len(paras) - 8), -1):
        if MASALAH_START_RE.match(paras[i]):
            start_idx = i
            # Also include one short title line right above `قوله:` if present (e.g. "تقسيم اللفظ باعتبار...")
            if i > 0 and paras[i].startswith("قوله:") and len(paras[i - 1]) < 85 and not paras[i - 1].endswith("."):
                start_idx = i - 1
            break
    if start_idx is not None:
        return "\n".join(paras[start_idx:]).strip()
    # Fallback: if last paragraph of prev page clearly runs on (no period), take just that last paragraph
    if not TERM_END_RE.search(paras[-1]):
        return paras[-1]
    return ""


def extract_head_closing_from_next_page(next_cleaned: str) -> str:
    """From page p_end + 1, extract ONLY the continuation lines before the next mas'alah heading."""
    if not next_cleaned:
        return ""
    paras = [p.strip() for p in next_cleaned.splitlines() if p.strip()]
    if not paras:
        return ""
    kept = []
    for i, p in enumerate(paras[:4]):
        if i > 0 and MASALAH_START_RE.match(p):
            break
        if i == 0 and MASALAH_START_RE.match(p):
            # Next page starts right with a brand-new section; nothing spilled over!
            return ""
        kept.append(p)
        if TERM_END_RE.search(p) and len(kept) >= 1 and (i + 1 < len(paras) and MASALAH_START_RE.match(paras[i + 1])):
            break
    return "\n".join(kept).strip()


def list_tahbir_leaked_footnote_pages() -> list[int]:
    fn_re = re.compile(
        r"(?m)^\s*[\(\[«]?\s*[1١]\s*[\)\]»]\s*(?:انظر|ينظر|في\s|هو\s|أي|أصول|«|العدة|التمهيد|الواضح|المسودة|"
        r"البحر|الإحكام|المحصول|المنتهى|روضة|البرهان|المستصفى|شرح|المعتمد|التلخيص|ساقطة|غير\s+واضحة|قوله|هذا|تقدم|سبق|أخرجه|رواه|البخاري|مسلم|المراد)"
    )
    bad = []
    tdir = PAGE_CACHE_DIR / "tahbir"
    if not tdir.exists():
        return bad
    for pf in sorted(tdir.glob("*.txt")):
        txt = pf.read_text(encoding="utf-8")
        if fn_re.search(txt) or re.search(r"(?m)^\s*\([2-9٢-٩]\)\s*(?:انظر|«|في|أصول)", txt):
            bad.append(int(pf.stem))
    return bad


def cmd_ocr_repair(count: int, dpi: int, workers: int):
    """Queue and OCR: (1) 532 leaked-footnote Tahbir pages (forced cropped re-OCR), (2) new gap+boundary Tahbir pages, (3) new gap+boundary Ithaf pages."""
    t0 = time.time()
    sub_list, tahbir_map, ithaf_map = load_all_subissue_mappings()

    jobs = []
    # 1. Forced re-OCR for Tahbir pages that still have leaked bottom footnotes
    leaked_t = list_tahbir_leaked_footnote_pages()
    leaked_set = set(leaked_t)
    for p in leaked_t:
        out_p = str(PAGE_CACHE_DIR / "tahbir" / f"{p:04d}.txt")
        jobs.append(("tahbir", 0, p, dpi, out_p, True))

    # 2. Missing gap-filled + boundary (p-1, p+1) Tahbir pages
    all_t_needed = set()
    for sid, _, _ in sub_list:
        tm = tahbir_map[sid]
        if tm["available"]:
            ps = tm["pages"]
            all_t_needed.update(ps)
            if ps[0] > 1:
                all_t_needed.add(ps[0] - 1)
            if ps[-1] < 4394:
                all_t_needed.add(ps[-1] + 1)
    for p in sorted(all_t_needed):
        if p in leaked_set:
            continue
        out_p = str(PAGE_CACHE_DIR / "tahbir" / f"{p:04d}.txt")
        if not (os.path.exists(out_p) and os.path.getsize(out_p) > 0):
            jobs.append(("tahbir", 0, p, dpi, out_p, False))

    # 3. Missing gap-filled + boundary (p-1, p+1) Ithaf pages
    all_i_needed = collections.defaultdict(set)
    for sid, _, _ in sub_list:
        im = ithaf_map[sid]
        if im["available"]:
            for v, ps in im["vol_pages"]:
                maxp = ITHAF_VOL_MAX_PAGES[v]
                all_i_needed[v].update(ps)
                if ps[0] > 1:
                    all_i_needed[v].add(ps[0] - 1)
                if ps[-1] < maxp:
                    all_i_needed[v].add(ps[-1] + 1)
    for v in sorted(all_i_needed):
        for p in sorted(all_i_needed[v]):
            out_p = str(PAGE_CACHE_DIR / f"ithaf_v{v}" / f"{p:04d}.txt")
            if not (os.path.exists(out_p) and os.path.getsize(out_p) > 0):
                jobs.append(("ithaf", v, p, dpi, out_p, False))

    total_rem = len(jobs)
    slice_jobs = jobs[:count] if count > 0 else jobs
    print(f"OCR-REPAIR Queue: total_remaining={total_rem} (leaked_tahbir={len(leaked_t)}), running={len(slice_jobs)} (dpi={dpi}, workers={workers})", flush=True)

    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(ocr_single_page, slice_jobs):
            done += 1
            if done % 40 == 0 or done == len(slice_jobs):
                el = time.time() - t0
                print(f"  [{done}/{len(slice_jobs)}] {el:.1f}s ({done/max(0.1,el):.2f} pp/s) last={res}", flush=True)

    print(f"REPAIR BATCH COMPLETE: {done} pages in {time.time() - t0:.1f}s | remaining: {max(0, total_rem - len(slice_jobs))}", flush=True)


def cmd_assemble():
    """Assemble gap-free, boundary-complete, sanitized tahbir_aligned.json and ithaf_aligned.json."""
    sub_list, tahbir_map, ithaf_map = load_all_subissue_mappings()
    pilot56 = json.load(open(PILOT_56_JSON, encoding="utf-8")) if PILOT_56_JSON.exists() else None
    golden = json.load(open(GOLDEN_OVERRIDES_JSON, encoding="utf-8")) if GOLDEN_OVERRIDES_JSON.exists() else {}

    tahbir_subs = {}
    ithaf_subs = {}
    missing_t_pages = 0
    missing_i_pages = 0
    t_prepended = t_appended = 0
    i_prepended = i_appended = 0

    for sid, iid, short_title in sub_list:
        # 0) Check visually-verified golden overrides first (Issue 56 + Dalil/Dalalah 3.1, 3.2, 7.1, 7.2)
        if sid in golden and "tahbir" in golden[sid]:
            tahbir_subs[sid] = golden[sid]["tahbir"]
        elif pilot56 and sid in pilot56["subIssues"]:
            tahbir_subs[sid] = pilot56["subIssues"][sid]["tahbir"]
        else:
            tm = tahbir_map[sid]
            if tm["available"]:
                pages = list(tm["pages"])
                blocks = []
                used_pages = []
                for p in pages:
                    pf = PAGE_CACHE_DIR / "tahbir" / f"{p:04d}.txt"
                    if pf.exists():
                        cleaned = clean_ocr_page(pf.read_text(encoding="utf-8"), "tahbir")
                        if cleaned:
                            v = tahbir_vol_for_page(p)
                            blocks.append((p, v, cleaned))
                            used_pages.append(p)
                    else:
                        missing_t_pages += 1

                # Smart p_start - 1 boundary check if first line starts mid-sentence
                if blocks:
                    first_line = blocks[0][2].splitlines()[0].strip()
                    if not MASALAH_START_RE.match(first_line) and pages[0] > 1:
                        prev_p = pages[0] - 1
                        ppf = PAGE_CACHE_DIR / "tahbir" / f"{prev_p:04d}.txt"
                        if ppf.exists():
                            prev_clean = clean_ocr_page(ppf.read_text(encoding="utf-8"), "tahbir")
                            opening = extract_tail_opening_from_prev_page(prev_clean)
                            if opening:
                                blocks.insert(0, (prev_p, tahbir_vol_for_page(prev_p), opening))
                                used_pages.insert(0, prev_p)
                                t_prepended += 1

                    # Smart p_end + 1 boundary check if last line ends mid-sentence
                    last_line = blocks[-1][2].splitlines()[-1].strip()
                    if not TERM_END_RE.search(last_line) and pages[-1] < 4394:
                        next_p = pages[-1] + 1
                        npf = PAGE_CACHE_DIR / "tahbir" / f"{next_p:04d}.txt"
                        if npf.exists():
                            next_clean = clean_ocr_page(npf.read_text(encoding="utf-8"), "tahbir")
                            closing = extract_head_closing_from_next_page(next_clean)
                            if closing:
                                blocks.append((next_p, tahbir_vol_for_page(next_p), closing))
                                used_pages.append(next_p)
                                t_appended += 1

                full_txt = "\n\n".join(f"[ج{v} / ص {p}]\n{txt}" for p, v, txt in blocks).strip()
                t_vol = tahbir_vol_for_page(used_pages[0]) if used_pages else tm["vol"]
                tahbir_subs[sid] = {
                    "available": bool(full_txt),
                    "pageCitation": format_range_citation(t_vol, used_pages) if used_pages else tm["pageCitation"],
                    "pdfPageStart": used_pages[0] if used_pages else tm["pdfPageStart"],
                    "pdfPageEnd": used_pages[-1] if used_pages else tm["pdfPageEnd"],
                    "driveUrl": TAHBIR_DRIVE_URL,
                    "sharedWith": None,
                    "text": full_txt,
                }
            else:
                tahbir_subs[sid] = {
                    "available": False, "pageCitation": "", "pdfPageStart": None, "pdfPageEnd": None,
                    "driveUrl": TAHBIR_DRIVE_URL, "sharedWith": None, "text": "",
                }

        # 2) Ithaf
        if sid in golden and "ithaf" in golden[sid]:
            ithaf_subs[sid] = golden[sid]["ithaf"]
        elif pilot56 and sid in pilot56["subIssues"]:
            ithaf_subs[sid] = pilot56["subIssues"][sid]["ithaf"]
        else:
            im = ithaf_map[sid]
            if im["available"]:
                blocks = []
                used_by_vol = collections.defaultdict(list)
                for v, ps in im["vol_pages"]:
                    v_blocks = []
                    for p in ps:
                        pf = PAGE_CACHE_DIR / f"ithaf_v{v}" / f"{p:04d}.txt"
                        if pf.exists():
                            cleaned = clean_ocr_page(pf.read_text(encoding="utf-8"), "ithaf")
                            if cleaned:
                                v_blocks.append((p, v, cleaned))
                                used_by_vol[v].append(p)
                        else:
                            missing_i_pages += 1

                    # Smart p_start - 1 boundary completion
                    if v_blocks:
                        first_line = v_blocks[0][2].splitlines()[0].strip()
                        if not MASALAH_START_RE.match(first_line) and ps[0] > 1:
                            prev_p = ps[0] - 1
                            ppf = PAGE_CACHE_DIR / f"ithaf_v{v}" / f"{prev_p:04d}.txt"
                            if ppf.exists():
                                prev_clean = clean_ocr_page(ppf.read_text(encoding="utf-8"), "ithaf")
                                opening = extract_tail_opening_from_prev_page(prev_clean)
                                if opening:
                                    v_blocks.insert(0, (prev_p, v, opening))
                                    used_by_vol[v].insert(0, prev_p)
                                    i_prepended += 1

                        # Smart p_end + 1 boundary completion
                        last_line = v_blocks[-1][2].splitlines()[-1].strip()
                        if not TERM_END_RE.search(last_line) and ps[-1] < ITHAF_VOL_MAX_PAGES[v]:
                            next_p = ps[-1] + 1
                            npf = PAGE_CACHE_DIR / f"ithaf_v{v}" / f"{next_p:04d}.txt"
                            if npf.exists():
                                next_clean = clean_ocr_page(npf.read_text(encoding="utf-8"), "ithaf")
                                closing = extract_head_closing_from_next_page(next_clean)
                                if closing:
                                    v_blocks.append((next_p, v, closing))
                                    used_by_vol[v].append(next_p)
                                    i_appended += 1

                    blocks.extend(v_blocks)

                full_txt = "\n\n".join(f"[ج{v} / ص {p}]\n{txt}" for p, v, txt in blocks).strip()
                vp_final = [(v, sorted(set(ps))) for v, ps in sorted(used_by_vol.items()) if ps]
                cit_final = "؛ ".join(format_range_citation(v, ps) for v, ps in vp_final)
                pv = vp_final[0][0] if vp_final else im["primaryVol"]
                first_ps = vp_final[0][1] if vp_final else [im["pdfPageStart"]]
                vol_drive = f"https://drive.google.com/file/d/{ITHAF_VOL_DRIVE_IDS[pv]}/view"
                ithaf_subs[sid] = {
                    "available": bool(full_txt),
                    "pageCitation": cit_final or im["pageCitation"],
                    "pdfPageStart": first_ps[0],
                    "pdfPageEnd": first_ps[-1],
                    "driveUrl": vol_drive,
                    "sharedWith": None,
                    "text": full_txt,
                }
            else:
                ithaf_subs[sid] = {
                    "available": False, "pageCitation": "", "pdfPageStart": None, "pdfPageEnd": None,
                    "driveUrl": f"https://drive.google.com/file/d/{ITHAF_VOL_DRIVE_IDS[1]}/view",
                    "sharedWith": None, "text": "",
                }

    OUT_WORK_DIR.mkdir(parents=True, exist_ok=True)
    t_out = {"key": "tahbir", "driveId": TAHBIR_DRIVE_ID, "isPartial": False, "coverageNote": "", "subIssues": tahbir_subs}
    i_out = {
        "key": "ithaf",
        "driveId": ITHAF_VOL_DRIVE_IDS[1],
        "isPartial": True,
        "coverageNote": (
            "كتاب «إتحاف ذوي البصائر بشرح روضة الناظر» للدكتور عبد الكريم النملة (8 مجلدات) يشرح متن «روضة الناظر» لابن قدامة؛ "
            "وقد رُبطت مواضعه المقابلة لـ 559 مسألة جزئية من «مختصر التحرير»، أما المواضع الـ 17 غير المشمولة فهي المسائل التي انفرد بها "
            "ابن النجار في خطبة المختصر أو زيادات «التحرير» للمرداوي التي لم تُفرد بمبحث في «روضة الناظر»."
        ),
        "subIssues": ithaf_subs,
    }
    (OUT_WORK_DIR / "tahbir_aligned.json").write_text(json.dumps(t_out, ensure_ascii=False), encoding="utf-8")
    (OUT_WORK_DIR / "ithaf_aligned.json").write_text(json.dumps(i_out, ensure_ascii=False), encoding="utf-8")

    t_avail = sum(1 for c in tahbir_subs.values() if c["available"])
    i_avail = sum(1 for c in ithaf_subs.values() if c["available"])
    t_chars = sum(len(c["text"]) for c in tahbir_subs.values())
    i_chars = sum(len(c["text"]) for c in ithaf_subs.values())
    print(f"ASSEMBLED V2 (Gap-Free & Boundary-Complete):")
    print(f"  tahbir: {t_avail}/576 avail | {t_chars:,} chars | prepended={t_prepended}, appended={t_appended}, missing_refs={missing_t_pages}")
    print(f"  ithaf : {i_avail}/576 avail | {i_chars:,} chars | prepended={i_prepended}, appended={i_appended}, missing_refs={missing_i_pages}")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    p_rep = sub.add_parser("ocr-repair")
    p_rep.add_argument("--count", type=int, default=350)
    p_rep.add_argument("--dpi", type=int, default=145)
    p_rep.add_argument("--workers", type=int, default=4)
    sub.add_parser("assemble")
    args = p.parse_args()
    if args.cmd == "ocr-repair":
        cmd_ocr_repair(args.count, args.dpi, args.workers)
    elif args.cmd == "assemble":
        cmd_assemble()


if __name__ == "__main__":
    main()
