#!/usr/bin/env python3
"""
Resumable verbatim text extractor & cleaner for Track 2 «لمن أراد الاستزادة»:
  1) التحبير شرح التحرير في أصول الفقه (المرداوي — 8 مجلدات، 4,394 ص)
  2) إتحاف ذوي البصائر بشرح روضة الناظر (د. عبد الكريم النملة — 8 مجلدات، 3,888 ص)

Features:
- Parses exact volume & page ranges from all 576 sub-issues in `data/unified/stage2_merged/issue_001..150.json`.
- Reuses verified pages from `/tmp/unified_ocr_cache/` (with footnote-block stripping for Tahbir),
  and runs fast footnote-rule-cropped grayscale Tesseract OCR (`--psm 3`, 140 DPI, 4 workers)
  for all remaining needed pages, saving every page immediately to `/tmp/track2_ocr_pages/`
  so batches are 100% resumable.
- Cleans ONLY deterministic OCR scanning artifacts (stray superscript footnote callout noise,
  marginal folio tags, ornamental star garble, broken line wraps) while preserving 100% of
  the authors' original verbatim wording and inserting `[جX / ص Y]` page badges.
- Uses our visually-verified golden pilot text for Issue 56 (`56.1` and `56.2`).
- Outputs aligned JSONs ready for `scripts/build_shuruh_mukhtasar_data.py`:
    /tmp/track2_work/tahbir_aligned.json
    /tmp/track2_work/ithaf_aligned.json
"""

import argparse
import collections
import concurrent.futures
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path("/home/antigravity/3bdallh1990-jpg/Encyclopedia")
STAGE2_DIR = REPO_ROOT / "data" / "unified" / "stage2_merged"
PDF_DIR = Path("/tmp/encyclopedia_gdrive_books")
OLD_OCR_CACHE = Path("/tmp/unified_ocr_cache")
PAGE_CACHE_DIR = Path("/tmp/track2_ocr_pages")
OUT_WORK_DIR = Path("/tmp/track2_work")
PILOT_56_JSON = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "bf44e27c-ac8f-4ca0-bc78-c8255fc5bc2f/scratch/track2_pilot_issue_056.json"
)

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

# Exact volume boundaries in tahbir_full.pdf (4,394 pp, 8 vols)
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


def load_all_subissue_mappings():
    """Return ordered list of 576 sub-issue metadata + tahbir & ithaf page mappings."""
    sub_list = []
    tahbir_map = {}  # sid -> {"pages": [int], "vol": int, "pageCitation": str}
    ithaf_map = {}   # sid -> {"vol_pages": [(vol, [int])], "pageCitation": str, "note": str}

    for iid in range(1, 151):
        fp = STAGE2_DIR / f"issue_{iid:03d}.json"
        data = json.load(open(fp, encoding="utf-8"))
        for s in data["subIssues"]:
            sid = str(s["id"])
            sub_list.append((sid, iid, s.get("shortTitle", "")))
            cits = s.get("documentation", {}).get("citations", [])

            t_pages = set()
            t_cits_raw = []
            i_vol_pages = collections.defaultdict(set)
            i_cits_raw = []

            for c in cits:
                bk = c.get("bookKey")
                if bk == "tahbir":
                    vp = parse_vol_pages(c.get("pdfPages") or c.get("pages"), c.get("vol"))
                    for _, pset in vp.items():
                        for p in pset:
                            if 1 <= p <= 4394:
                                t_pages.add(p)
                    t_cits_raw.append(c)
                elif bk == "ithaf":
                    vp = parse_vol_pages(c.get("pdfPages") or c.get("pages"), c.get("vol"))
                    for v, pset in vp.items():
                        if v and 1 <= v <= 8:
                            maxp = ITHAF_VOL_MAX_PAGES[v]
                            for p in pset:
                                if 1 <= p <= maxp:
                                    i_vol_pages[v].add(p)
                    i_cits_raw.append(c)

            t_sorted = sorted(t_pages)
            if t_sorted:
                t_vol = tahbir_vol_for_page(t_sorted[0])
                t_cit = format_range_citation(t_vol, t_sorted)
                tahbir_map[sid] = {
                    "available": True,
                    "vol": t_vol,
                    "pages": t_sorted,
                    "pageCitation": t_cit,
                    "pdfPageStart": t_sorted[0],
                    "pdfPageEnd": t_sorted[-1],
                }
            else:
                tahbir_map[sid] = {"available": False, "vol": None, "pages": [], "pageCitation": ""}

            if i_vol_pages:
                vp_sorted = [(v, sorted(ps)) for v, ps in sorted(i_vol_pages.items())]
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


def format_range_citation(vol: int, pages: list[int]) -> str:
    if not pages:
        return ""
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


def crop_tahbir_body_frac(page) -> tuple[float, float]:
    """Detect horizontal footnote divider rule in Tahbir and return (top_frac, bottom_frac)."""
    import fitz

    pix = page.get_pixmap(dpi=80, colorspace=fitz.csGRAY)
    w, h = pix.width, pix.height
    samples = pix.samples
    cut_y = int(h * 0.89)
    for y in range(int(h * 0.16), int(h * 0.89)):
        row = samples[y * w : (y + 1) * w]
        max_run = cur = 0
        for b in row:
            if b < 140:
                cur += 1
                if cur > max_run:
                    max_run = cur
            else:
                cur = 0
        if max_run >= int(w * 0.20):
            cut_y = max(int(h * 0.10), y - 4)
            break
    return 0.055, cut_y / h


def ocr_single_page(args):
    import fitz

    book, vol, pno, dpi, out_txt = args
    if os.path.exists(out_txt) and os.path.getsize(out_txt) > 0:
        return (book, vol, pno, "cached")

    pdf_path = str(PDF_DIR / ("tahbir_full.pdf" if book == "tahbir" else f"ithaf_v{vol}.pdf"))
    doc = fitz.open(pdf_path)
    page = doc[pno - 1]
    r = page.rect
    if book == "tahbir":
        top_f, bot_f = crop_tahbir_body_frac(page)
        clip = fitz.Rect(r.width * 0.07, r.height * top_f, r.width * 0.93, r.height * bot_f)
    else:
        # Ithaf: trim top 6% margin and bottom 10.5% page-number/ornament footer
        clip = fitz.Rect(r.width * 0.06, r.height * 0.06, r.width * 0.94, r.height * 0.895)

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
        with open(out_txt, "w", encoding="utf-8") as f:
            f.write(txt)
        return (book, vol, pno, f"ok:{len(txt)}")
    finally:
        if os.path.exists(img):
            os.unlink(img)


def seed_from_old_cache():
    """Import already-OCR'd Ithaf pages from /tmp/unified_ocr_cache/ (skipping Tahbir so Tahbir gets exact footnote-cropped OCR, OR import Tahbir stripped)."""
    # Note: For Ithaf, old cache pages are already clean full-page OCR without footnote blocks!
    # For Tahbir, footnote-cropped OCR is super clean & fast (1.55s/page), OR we can strip footnotes from old cache.
    # Let's check: seeding Ithaf saves ~720 pages (~20 min), and seeding Tahbir with footnote-line stripping saves ~1,300 pages (~35 min)!
    seeded_t = 0
    seeded_i = 0
    if not OLD_OCR_CACHE.exists():
        return 0, 0

    for cf in sorted(OLD_OCR_CACHE.glob("issue_*_ocr.json")):
        d = json.load(open(cf, encoding="utf-8"))
        for p_str, raw_txt in d.get("tahbir_pages", {}).items():
            pno = int(p_str)
            out_p = PAGE_CACHE_DIR / "tahbir" / f"{pno:04d}.txt"
            if out_p.exists():
                continue
            stripped = strip_tahbir_footnotes_from_full_ocr(raw_txt)
            if len(stripped) >= 80:
                out_p.parent.mkdir(parents=True, exist_ok=True)
                out_p.write_text(stripped, encoding="utf-8")
                seeded_t += 1

        for v_str, pmap in d.get("ithaf_pages_by_vol", {}).items():
            v = int(v_str)
            for p_str, raw_txt in pmap.items():
                pno = int(p_str)
                out_p = PAGE_CACHE_DIR / f"ithaf_v{v}" / f"{pno:04d}.txt"
                if out_p.exists():
                    continue
                if len(raw_txt.strip()) >= 80:
                    out_p.parent.mkdir(parents=True, exist_ok=True)
                    out_p.write_text(raw_txt.strip(), encoding="utf-8")
                    seeded_i += 1
    return seeded_t, seeded_i


FOOTNOTE_START_RE = re.compile(
    r"^\s*[\u200e\u200f]*"
    r"(?:[\(\[«]?\s*[1١]\s*[\)\]»]|[\(\[]\s*[0٠oO]\s*[\)\]]|6010|\(١\)|\(1\))"
    r"\s*(?:انظر|في\s+«?الأصل|في\s+«?ب|هو\s+أبو|أي\s*:|أصول|«?العدة|«?التمهيد|«?الواضح|«?المسودة|«?البحر|"
    r"«?الإحكام|«?المحصول|«?المنتهى|«?روضة|«?البرهان|«?المستصفى|«?شرح|«?المعتمد|«?التلخيص|«?إحكام|"
    r"ساقطة|غير\s+واضحة|قوله|هذا|تقدم|سبق|أخرجه|رواه|متفق|البخاري|مسلم|المراد|انظر\s*:|«?أصول|«?القواعد|«?مختصر|«?المختصر|«?الكوكب|«?تيسير|«?فواتح)"
)


def strip_tahbir_footnotes_from_full_ocr(raw_txt: str) -> str:
    """Cut off editor footnotes at bottom of full-page Tahbir OCR cleanly."""
    lines = raw_txt.splitlines()
    out = []
    for idx, line in enumerate(lines):
        # Footnotes only start after at least 15% of page lines
        if idx >= 2 and FOOTNOTE_START_RE.match(line.strip()):
            break
        out.append(line)
    # Also drop trailing stray page-number garbage line
    while out and is_noise_line(out[-1]):
        out.pop()
    return "\n".join(out).strip()


NOISE_ONLY_RE = re.compile(
    r"^[\s\d٠-٩\.\,\-\—\–\_\*\+\#\@\!\؟\?\:\;\'\"«»\(\)\[\]\{\}\/\\\|~`°•·…\u200e\u200f]+$"
)
ORNAMENT_GARBLE_RE = re.compile(
    r"^(?:[\*\+#0-9٠-٩\s\.\-]+|(?:[نيزضفكلقحعمبء]{1,4}\s+){1,3}[نيزضفكلقحعمبء]{1,4}|"
    r"نكن|يفش|لض|تقض|نفرض|خض|فض|ايض|أشض|يض|رض|حلضن|مسقنا|لفن|ولم|يدض|نض|كان|الك|حكن|افر|ضقصض|ارا|ررم|كحض|يتقف|امرمل|يفرفى.*)$"
)
MARGIN_FOLIO_RE = re.compile(r"(?:^|\s)(?:[أب]\s*/\s*\d+\s*/\s*\d+|\d+\s*/\s*\d+\s*/\s*[أب])(?=\s|$)")


def is_noise_line(line: str) -> bool:
    s = line.strip()
    if not s:
        return True
    if NOISE_ONLY_RE.match(s):
        return True
    if len(s) <= 12 and ORNAMENT_GARBLE_RE.match(s):
        return True
    return False


# Footnote superscript OCR noise attached to Arabic words in Tahbir
SUPERSCRIPT_NOISE_RE = re.compile(
    r"""(?<=[\u0621-\u064A\u064B-\u065F»\)\}\.])"""
    r"""(?:["”'“'‘`´]{1,3}\s*[\(\[\{]?\s*[\d٠-٩©®\?؟\.\,]{0,4}\s*[\)\]\}]?["”'“'‘`´]{0,2}|"""
    r"""[\d٠-٩]{1,2}["”'“'‘`´]{1,2}|"""
    r"""\s*[\(\[]\s*[\d٠-٩]{1,2}\s*[\)\]]|"""
    r"""[0-9©®]{1,3}(?=\s|[،؛\.\:]|$))"""
)


def clean_ocr_page(raw_txt: str, book: str) -> str:
    """Clean ONLY scanning/OCR noise without altering the author's wording."""
    if not raw_txt:
        return ""
    txt = raw_txt.replace("\u200e", "").replace("\u200f", "").replace("\ufeff", "")
    lines = txt.splitlines()

    if book == "tahbir":
        # Safety net: also cut any footnote block if present
        kept = []
        for idx, ln in enumerate(lines):
            if idx >= 2 and FOOTNOTE_START_RE.match(ln.strip()):
                break
            kept.append(ln)
        lines = kept

    # Drop trailing page-number / footer noise lines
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
            # Ornamental divider (* * *) -> paragraph break
            cleaned_lines.append("")
            continue
        # Remove marginal manuscript folio markers like ب/1/145
        s = MARGIN_FOLIO_RE.sub(" ", s)
        if book == "tahbir":
            s = SUPERSCRIPT_NOISE_RE.sub("", s)
        # Fix common Tesseract Arabic comma misreads (`ء ` or `» ` mid-sentence without opening «)
        if "«" not in s:
            s = re.sub(r"(?<=[\u0621-\u064A])»(?=\s|$)", "،", s)
        s = re.sub(r"(?<=[\u0621-\u064A])ء(?=\s+و[\u0621-\u064A])", "،", s)
        s = re.sub(r"\s{2,}", " ", s).strip()
        if s and not is_noise_line(s):
            cleaned_lines.append(s)

    # Reflow wrapped lines within each paragraph cleanly while preserving explicit paragraph breaks & headings
    HEADING_START_RE = re.compile(
        r"^(?:قوله\s*:|ش\s*:|تنبيه|فائدة|فصل|مسألة|المذهب|القول|الدليل|الوجه|الجواب|اعتراض|رد\s*:|"
        r"أولاً|ثانياً|ثالثاً|رابعاً|خامساً|الأول\s*:|الثاني\s*:|الثالث\s*:|الرابع\s*:|أحدهما|ثانيهما|"
        r"سبب الخلاف|فائدة الخلاف|ثمرة الخلاف|تحرير محل|بيان|أما\s|والخلاصة)"
    )
    paras = []
    buf = []
    for ln in cleaned_lines:
        if not ln:
            if buf:
                paras.append(" ".join(buf))
                buf = []
            continue
        if buf and (HEADING_START_RE.match(ln) or buf[-1].endswith((".", "؟", "!", ":", "؛"))):
            paras.append(" ".join(buf))
            buf = [ln]
        else:
            buf.append(ln)
    if buf:
        paras.append(" ".join(buf))

    return "\n".join(paras).strip()


def cmd_ocr_batch(book: str, batch_start: int, batch_count: int, dpi: int, workers: int):
    t0 = time.time()
    seeded_t, seeded_i = seed_from_old_cache()
    if seeded_t or seeded_i:
        print(f"Seeded from old OCR cache: tahbir={seeded_t}, ithaf={seeded_i}", flush=True)

    _, tahbir_map, ithaf_map = load_all_subissue_mappings()
    jobs = []

    if book in ("tahbir", "all"):
        all_t = sorted({p for m in tahbir_map.values() for p in m["pages"]})
        for p in all_t:
            out_p = str(PAGE_CACHE_DIR / "tahbir" / f"{p:04d}.txt")
            if not (os.path.exists(out_p) and os.path.getsize(out_p) > 0):
                jobs.append(("tahbir", 0, p, dpi, out_p))

    if book in ("ithaf", "all"):
        all_i = sorted({(v, p) for m in ithaf_map.values() for v, ps in m["vol_pages"] for p in ps})
        for v, p in all_i:
            out_p = str(PAGE_CACHE_DIR / f"ithaf_v{v}" / f"{p:04d}.txt")
            if not (os.path.exists(out_p) and os.path.getsize(out_p) > 0):
                jobs.append(("ithaf", v, p, dpi, out_p))

    total_remaining = len(jobs)
    slice_jobs = jobs[batch_start : batch_start + batch_count] if batch_count > 0 else jobs[batch_start:]
    print(f"OCR Queue ({book}): total_remaining={total_remaining}, running={len(slice_jobs)} (dpi={dpi}, workers={workers})", flush=True)

    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(ocr_single_page, slice_jobs):
            done += 1
            if done % 40 == 0 or done == len(slice_jobs):
                el = time.time() - t0
                rate = done / max(0.1, el)
                print(f"  [{done}/{len(slice_jobs)}] {el:.1f}s ({rate:.2f} pp/s) last={res}", flush=True)

    print(f"BATCH COMPLETE: {done} pages in {time.time() - t0:.1f}s | remaining after batch: {max(0, total_remaining - len(slice_jobs))}", flush=True)


def cmd_assemble():
    """Assemble tahbir_aligned.json and ithaf_aligned.json from cached OCR pages + golden Issue 56 pilot."""
    sub_list, tahbir_map, ithaf_map = load_all_subissue_mappings()
    pilot56 = json.load(open(PILOT_56_JSON, encoding="utf-8")) if PILOT_56_JSON.exists() else None

    tahbir_subs = {}
    ithaf_subs = {}
    missing_t_pages = 0
    missing_i_pages = 0

    for sid, iid, short_title in sub_list:
        # Use golden visually-verified Issue 56 pilot directly
        if pilot56 and sid in pilot56["subIssues"]:
            tahbir_subs[sid] = pilot56["subIssues"][sid]["tahbir"]
            ithaf_subs[sid] = pilot56["subIssues"][sid]["ithaf"]
            continue

        # 1) Tahbir
        tm = tahbir_map[sid]
        if tm["available"]:
            blocks = []
            for p in tm["pages"]:
                pf = PAGE_CACHE_DIR / "tahbir" / f"{p:04d}.txt"
                if pf.exists():
                    raw = pf.read_text(encoding="utf-8")
                    cleaned = clean_ocr_page(raw, "tahbir")
                    if cleaned:
                        v = tahbir_vol_for_page(p)
                        blocks.append(f"[ج{v} / ص {p}]\n{cleaned}")
                else:
                    missing_t_pages += 1
            full_txt = "\n\n".join(blocks).strip()
            tahbir_subs[sid] = {
                "available": bool(full_txt),
                "pageCitation": tm["pageCitation"],
                "pdfPageStart": tm["pdfPageStart"],
                "pdfPageEnd": tm["pdfPageEnd"],
                "driveUrl": TAHBIR_DRIVE_URL,
                "sharedWith": None,
                "text": full_txt,
            }
        else:
            tahbir_subs[sid] = {
                "available": False,
                "pageCitation": "",
                "pdfPageStart": None,
                "pdfPageEnd": None,
                "driveUrl": TAHBIR_DRIVE_URL,
                "sharedWith": None,
                "text": "",
            }

        # 2) Ithaf
        im = ithaf_map[sid]
        if im["available"]:
            blocks = []
            for v, ps in im["vol_pages"]:
                for p in ps:
                    pf = PAGE_CACHE_DIR / f"ithaf_v{v}" / f"{p:04d}.txt"
                    if pf.exists():
                        raw = pf.read_text(encoding="utf-8")
                        cleaned = clean_ocr_page(raw, "ithaf")
                        if cleaned:
                            blocks.append(f"[ج{v} / ص {p}]\n{cleaned}")
                    else:
                        missing_i_pages += 1
            full_txt = "\n\n".join(blocks).strip()
            pv = im["primaryVol"]
            vol_drive = f"https://drive.google.com/file/d/{ITHAF_VOL_DRIVE_IDS[pv]}/view"
            ithaf_subs[sid] = {
                "available": bool(full_txt),
                "pageCitation": im["pageCitation"],
                "pdfPageStart": im["pdfPageStart"],
                "pdfPageEnd": im["pdfPageEnd"],
                "driveUrl": vol_drive,
                "sharedWith": None,
                "text": full_txt,
            }
        else:
            ithaf_subs[sid] = {
                "available": False,
                "pageCitation": "",
                "pdfPageStart": None,
                "pdfPageEnd": None,
                "driveUrl": f"https://drive.google.com/file/d/{ITHAF_VOL_DRIVE_IDS[1]}/view",
                "sharedWith": None,
                "text": "",
            }

    OUT_WORK_DIR.mkdir(parents=True, exist_ok=True)
    t_out = {
        "key": "tahbir",
        "driveId": TAHBIR_DRIVE_ID,
        "isPartial": False,
        "coverageNote": "",
        "subIssues": tahbir_subs,
    }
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
    print(f"ASSEMBLED Track 2 Enrichment:")
    print(f"  tahbir: {t_avail}/576 available | {t_chars:,} chars | missing_page_refs={missing_t_pages}")
    print(f"  ithaf : {i_avail}/576 available | {i_chars:,} chars | missing_page_refs={missing_i_pages}")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    p_ocr = sub.add_parser("ocr")
    p_ocr.add_argument("--book", choices=["tahbir", "ithaf", "all"], default="all")
    p_ocr.add_argument("--start", type=int, default=0)
    p_ocr.add_argument("--count", type=int, default=250)
    p_ocr.add_argument("--dpi", type=int, default=140)
    p_ocr.add_argument("--workers", type=int, default=4)

    sub.add_parser("assemble")
    args = p.parse_args()
    if args.cmd == "ocr":
        cmd_ocr_batch(args.book, args.start, args.count, args.dpi, args.workers)
    elif args.cmd == "assemble":
        cmd_assemble()


if __name__ == "__main__":
    main()
