#!/usr/bin/env python3
"""
Extract «نظام أصول فقه الحنابلة (قواعد أصول التحرير مع شرح التحبير للمرداوي)»
from its LibreOffice-exported PDF into data/nizam-usul-data.js.

Why custom PDF content-stream + StructTreeRoot extraction is required:
- LibreOffice 24.2 emits Arabic glyphs in visual LTR order while each glyph's
  /ToUnicode CMap entry (including multi-character ligatures like 'لح', 'شر',
  'في', 'لله') and /ActualText span is already in logical RTL order.
- Standard extractors (pdftotext, PyMuPDF get_text) reverse character-by-character
  and garble Arabic ligatures (e.g., 'في' -> 'يف').
- By parsing each page's content stream per BT..ET text object, keeping glyph
  units atomic, reversing RTL BT blocks (while preserving LTR runs like digits
  and Latin text in forward order), ignoring justification kashida glyphs that
  have no ToUnicode mapping, and assembling paragraphs from /StructTreeRoot
  semantic tags (/H1, /H2, /H3, /المادة - عنوان, /المادة - نص, /متن الشرح),
  we recover 100% lossless Arabic text, diacritics, punctuation, and hierarchy.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from pypdf import PdfReader
from pypdf.generic import ContentStream, TextStringObject

DEFAULT_PDF_FILENAME = "نظام_أصول_فقه_الحنابلة_قواعد_أصول_التحرير_مع_شرح_التحبير_للمرداوي.pdf"
DEFAULT_OUT_REL = "data/nizam-usul-data.js"

# Known unmapped justification kashida glyph codes in the embedded subsets
KNOWN_KASHIDA_BYTES = {
    ("/CAAAAA+_LotusLotfi", 0x1A),
    ("/BAAAAA+_LotusLotfi-Bold", 0x90),
}

HAS_LTR_RE = re.compile(r"[0-9٠-٩A-Za-z]")
HAS_ARABIC_RE = re.compile(r"[\u0600-\u065F\u066E-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]")
ARABIC_DIGITS_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def get_raw_bytes(obj: Any) -> bytes:
    """Return raw glyph-code bytes from a pypdf string object without PDFDocEncoding mangling."""
    if isinstance(obj, bytes):
        return obj
    if isinstance(obj, TextStringObject):
        return obj.get_original_bytes()
    return bytes(obj)


def parse_tounicode_cmap(font_obj: Any) -> dict[int, str]:
    """Parse a PDF font's /ToUnicode CMap stream into a code -> Unicode string dictionary."""
    cmap: dict[int, str] = {}
    if "/ToUnicode" not in font_obj:
        return cmap
    data = font_obj["/ToUnicode"].get_object().get_data().decode("latin1")

    for block in re.findall(r"beginbfchar(.*?)endbfchar", data, re.S):
        for src, dst in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            cmap[int(src, 16)] = bytes.fromhex(dst).decode("utf-16-be")

    for block in re.findall(r"beginbfrange(.*?)endbfrange", data, re.S):
        for line in block.strip().splitlines():
            m = re.match(r"\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", line)
            if m:
                start_code = int(m.group(1), 16)
                end_code = int(m.group(2), 16)
                dst_start = int(m.group(3), 16)
                for code in range(start_code, end_code + 1):
                    cmap[code] = chr(dst_start + (code - start_code))
                continue
            m2 = re.match(r"\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*\[(.*?)\]", line)
            if m2:
                start_code = int(m2.group(1), 16)
                vals = re.findall(r"<([0-9A-Fa-f]+)>", m2.group(3))
                for idx, val in enumerate(vals):
                    cmap[start_code + idx] = bytes.fromhex(val).decode("utf-16-be")
    return cmap


def decode_bt_units(units: list[str]) -> str:
    """Decode one BT..ET text object's glyph units into logical Unicode text."""
    fwd = "".join(units)
    if HAS_LTR_RE.search(fwd) and not HAS_ARABIC_RE.search(fwd):
        return fwd
    return "".join(reversed(units))


def norm_spaces(text: str) -> str:
    """Collapse internal horizontal whitespace and strip edges."""
    return re.sub(r"[ \t]+", " ", text).strip()


def parse_font_widths(font_obj: Any) -> dict[int, float]:
    """Parse a PDF font's /Widths table into a glyph_code -> width (1/1000 em) dictionary."""
    first = int(font_obj.get("/FirstChar", 0))
    widths = font_obj.get("/Widths")
    if not widths:
        return {}
    return {first + i: float(w) for i, w in enumerate(widths.get_object())}


def extract_all_pages(
    reader: PdfReader,
) -> tuple[dict[int, dict[int, str]], dict[int, str], Counter[tuple[str, int]]]:
    """
    Parse every page's content stream.
    Returns:
      - page_mcids: {pdf_page_1based: {mcid: decoded_text}}
      - footer_pages: {pdf_page_1based: footer_text}
      - unexpected_unmapped: Counter of (base_font, byte_code) outside KNOWN_KASHIDA_BYTES
    """
    font_cmaps: dict[int, dict[int, str]] = {}
    font_widths: dict[int, dict[int, float]] = {}
    font_names: dict[int, str] = {}
    page_mcids: dict[int, dict[int, str]] = {}
    footer_pages: dict[int, str] = {}
    unexpected_unmapped: Counter[tuple[str, int]] = Counter()

    for pno, page in enumerate(reader.pages, 1):
        res = page.get("/Resources") or {}
        fonts = res.get("/Font") or {}
        local_cmaps: dict[str, dict[int, str]] = {}
        local_widths: dict[str, dict[int, float]] = {}
        local_fnames: dict[str, str] = {}

        for key, ref in fonts.items():
            idnum = ref.indirect_reference.idnum
            if idnum not in font_cmaps:
                fobj = ref.get_object()
                font_cmaps[idnum] = parse_tounicode_cmap(fobj)
                font_widths[idnum] = parse_font_widths(fobj)
                font_names[idnum] = str(fobj.get("/BaseFont", ""))
            local_cmaps[str(key)] = font_cmaps[idnum]
            local_widths[str(key)] = font_widths[idnum]
            local_fnames[str(key)] = font_names[idnum]

        cs = ContentStream(page.get_contents(), reader)
        stack: list[tuple[str, Any]] = []
        cur_font: str | None = None
        cur_size = 12.0
        in_bt = False
        cur_x = 0.0
        bt_segments: list[list[Any]] = []
        seg_seq = 0
        mcid_parts: dict[int, list[str]] = defaultdict(list)
        footer_parts: list[str] = []

        def start_segment() -> None:
            nonlocal seg_seq
            seg_seq += 1
            bt_segments.append([cur_x, seg_seq, []])

        def active_mcid() -> int | None:
            for kind, val in reversed(stack):
                if kind == "MCID":
                    return val
            return None

        def in_actual_text() -> bool:
            return any(kind == "ActualText" for kind, _ in stack)

        def active_artifact_subtype() -> str | None:
            for kind, val in reversed(stack):
                if kind == "Artifact":
                    return val
            return None

        for operands, op in cs.operations:
            if op == b"Tf":
                cur_font = str(operands[0])
                cur_size = float(operands[1])
            elif op == b"BT":
                in_bt = True
                cur_x = 0.0
                bt_segments = []
            elif op == b"Td" and in_bt:
                cur_x += float(operands[0])
                start_segment()
            elif op == b"Tm" and in_bt:
                cur_x = float(operands[4])
                start_segment()
            elif op == b"ET":
                non_empty = [seg for seg in bt_segments if seg[2]]
                if non_empty:
                    # Sort segments left-to-right by x so fallback-font glyphs painted via Tm
                    # back into a TJ kerning gap are placed at their true visual position.
                    non_empty.sort(key=lambda seg: (seg[0], seg[1]))
                    flat_units = [u for seg in non_empty for u in seg[2]]
                    mid = active_mcid()
                    if mid is not None:
                        mcid_parts[mid].append(decode_bt_units(flat_units))
                    elif active_artifact_subtype() == "/Footer":
                        footer_parts.append(decode_bt_units(flat_units))
                in_bt = False
                bt_segments = []
            elif op == b"BDC":
                tag = str(operands[0])
                props = operands[1]
                if isinstance(props, dict) and "/ActualText" in props:
                    if not in_actual_text() and in_bt:
                        if not bt_segments:
                            start_segment()
                        bt_segments[-1][2].append(str(props["/ActualText"]))
                    stack.append(("ActualText", str(props["/ActualText"])))
                elif isinstance(props, dict) and "/MCID" in props:
                    stack.append(("MCID", int(props["/MCID"])))
                elif tag == "/Artifact":
                    subtype = str(props.get("/Subtype", "")) if isinstance(props, dict) else ""
                    stack.append(("Artifact", subtype))
                else:
                    stack.append(("Other", tag))
            elif op == b"BMC":
                tag = str(operands[0])
                if tag == "/Artifact":
                    stack.append(("Artifact", ""))
                else:
                    stack.append(("Other", tag))
            elif op == b"EMC":
                if stack:
                    stack.pop()
            elif op in (b"Tj", b"TJ") and in_bt:
                in_act = in_actual_text()
                cmap = local_cmaps.get(cur_font or "", {})
                wmap = local_widths.get(cur_font or "", {})
                fname = local_fnames.get(cur_font or "", "")
                raw_items = [operands[0]] if op == b"Tj" else list(operands[0])
                for item in raw_items:
                    if isinstance(item, (bytes, str)):
                        for b in get_raw_bytes(item):
                            if not in_act:
                                if b in cmap:
                                    if not bt_segments:
                                        start_segment()
                                    bt_segments[-1][2].append(cmap[b])
                                elif (fname, b) not in KNOWN_KASHIDA_BYTES:
                                    unexpected_unmapped[(fname, b)] += 1
                            cur_x += (wmap.get(b, 0.0) / 1000.0) * cur_size
                    else:
                        adj = float(item)
                        cur_x -= (adj / 1000.0) * cur_size
                        if adj <= -250:
                            start_segment()

        page_mcids[pno] = {mid: "".join(parts) for mid, parts in mcid_parts.items()}
        if footer_parts:
            footer_pages[pno] = "".join(footer_parts).strip()

    return page_mcids, footer_pages, unexpected_unmapped


def collect_mcids(node: Any, page_map: dict[int, int], parent_pno: int | None = None) -> list[tuple[int, int]]:
    """Recursively collect ordered (pdf_page_1based, mcid) pairs from a StructTreeRoot element."""
    obj = node.get_object() if hasattr(node, "get_object") else node
    if isinstance(obj, int):
        return [(parent_pno, obj)] if parent_pno is not None else []
    if isinstance(obj, dict):
        pg = obj.get("/Pg")
        pno = (
            page_map.get(pg.indirect_reference.idnum)
            if pg is not None and hasattr(pg, "indirect_reference")
            else parent_pno
        )
        if "/MCID" in obj:
            return [(pno, int(obj["/MCID"]))] if pno is not None else []
        res: list[tuple[int, int]] = []
        kids = obj.get("/K")
        if isinstance(kids, list):
            for child in kids:
                res.extend(collect_mcids(child, page_map, pno))
        elif kids is not None:
            res.extend(collect_mcids(kids, page_map, pno))
        return res
    return []


def parse_table_rows(
    table_obj: Any,
    page_map: dict[int, int],
    page_mcids: dict[int, dict[int, str]],
) -> list[list[str]]:
    """Extract cell strings for every row of a StructTreeRoot /Table element."""
    rows_out: list[list[str]] = []
    rows = table_obj.get("/K", [])
    if not isinstance(rows, list):
        rows = [rows]
    for rref in rows:
        robj = rref.get_object()
        cells = robj.get("/K", [])
        if not isinstance(cells, list):
            cells = [cells]
        vals = []
        for cref in cells:
            mcids = collect_mcids(cref, page_map)
            txt = "".join(page_mcids[p].get(m, "") for p, m in mcids if p in page_mcids)
            vals.append(norm_spaces(txt))
        rows_out.append(vals)
    return rows_out


def extract_dataset(pdf_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Extract meta, toc, and all 784 articles from the PDF and return (dataset, diagnostics)."""
    reader = PdfReader(str(pdf_path))
    total_pages = len(reader.pages)
    page_map = {p.indirect_reference.idnum: i + 1 for i, p in enumerate(reader.pages)}

    page_mcids, footer_pages, unexpected_unmapped = extract_all_pages(reader)

    # Verify page numbering offset (book_page = pdf_page - 2 for pages 3..total_pages)
    page_offset_mismatches = []
    for pno in range(3, total_pages + 1):
        raw_footer = footer_pages.get(pno, "")
        try:
            book_p = int(raw_footer.translate(ARABIC_DIGITS_TRANS))
        except ValueError:
            book_p = -1
        if book_p != pno - 2:
            page_offset_mismatches.append((pno, raw_footer, book_p))

    st = reader.trailer["/Root"]["/StructTreeRoot"].get_object()
    doc_elem = st["/K"]
    doc_elem = doc_elem[0].get_object() if isinstance(doc_elem, list) else doc_elem.get_object()
    children = doc_elem["/K"]
    if not isinstance(children, list):
        children = [children]

    def elem_text(mcids: list[tuple[int, int]]) -> str:
        return norm_spaces("".join(page_mcids[p].get(m, "") for p, m in mcids if p in page_mcids))

    intro_paragraphs: list[str] = []
    toc: list[dict[str, Any]] = []
    toc_by_id: dict[str, dict[str, Any]] = {}
    articles: list[dict[str, Any]] = []

    active_by_level: dict[int, dict[str, Any]] = {}
    cur_section: dict[str, Any] | None = None
    cur_article: dict[str, Any] | None = None

    tables: list[tuple[int, Any]] = []

    for ref in children:
        obj = ref.get_object()
        stype = str(obj.get("/S", ""))

        if stype == "/Table":
            t_mcids = collect_mcids(obj, page_map)
            first_p = t_mcids[0][0] if t_mcids else 0
            tables.append((first_p, obj))
            continue

        mcids = collect_mcids(obj, page_map)
        if not mcids:
            continue
        pno = mcids[0][0]
        book_page = pno - 2
        txt = elem_text(mcids)

        # Pages 3-4: Author introduction (مقدمة)
        if pno in (3, 4):
            if stype == "/Standard" and txt == "بسم الله الرحمن الرحيم":
                intro_paragraphs.append(txt)
            elif stype == "/متن الشرح" and txt:
                intro_paragraphs.append(txt)
            continue

        # Stop before back-matter indexes (pages 360+)
        if pno < 5 or pno >= 360:
            continue

        # Headings: /H1, /H2, /H3
        if stype in ("/H1", "/H2", "/H3"):
            level = int(stype[2])
            sec_id = f"sec-{len(toc) + 1}"
            parent_id = active_by_level[level - 1]["id"] if level > 1 and (level - 1) in active_by_level else None
            entry = {
                "id": sec_id,
                "level": level,
                "title": txt,
                "parentId": parent_id,
                "page": book_page,
                "startArticle": None,
                "endArticle": None,
                "directCount": 0,
                "totalCount": 0,
            }
            toc.append(entry)
            toc_by_id[sec_id] = entry
            active_by_level[level] = entry
            for deeper in list(active_by_level.keys()):
                if deeper > level:
                    del active_by_level[deeper]
            cur_section = entry
            continue

        # Article header: /المادة - عنوان
        if stype == "/المادة - عنوان":
            if cur_article is not None:
                articles.append(cur_article)
            assert cur_section is not None, f"Article on page {pno} appeared before any heading"

            # Build breadcrumb from active heading chain
            breadcrumb: list[str] = []
            node = cur_section
            while node is not None:
                breadcrumb.append(node["title"])
                node = toc_by_id.get(node["parentId"]) if node["parentId"] else None
            breadcrumb.reverse()

            chapter_node = cur_section
            while chapter_node["parentId"] is not None:
                chapter_node = toc_by_id[chapter_node["parentId"]]

            # Handle merged label + rule text (e.g. Article 333 where rule text was in /المادة - عنوان)
            if ":" in txt and txt.split(":", 1)[1].strip():
                lbl_part, text_part = txt.split(":", 1)
                label = lbl_part.strip()
                rule_text = text_part.strip()
            else:
                label = txt.rstrip(":").strip()
                rule_text = ""

            cur_article = {
                "id": len(articles) + 1,
                "label": label,
                "text": rule_text,
                "sharh_paragraphs": [],
                "sectionId": cur_section["id"],
                "chapterId": chapter_node["id"],
                "breadcrumb": breadcrumb,
                "page": book_page,
            }
            continue

        # Article rule text: /المادة - نص
        if stype == "/المادة - نص":
            assert cur_article is not None, f"/المادة - نص on page {pno} without active article"
            cur_article["text"] = (cur_article["text"] + " " + txt).strip() if cur_article["text"] else txt
            continue

        # Explanation paragraph: /متن الشرح
        if stype == "/متن الشرح":
            assert cur_article is not None, f"/متن الشرح on page {pno} without active article"
            if txt:
                cur_article["sharh_paragraphs"].append(txt)
            continue

    if cur_article is not None:
        articles.append(cur_article)

    # Finalize sharh strings and compute direct & hierarchical TOC counts/ranges
    for art in articles:
        art["sharh"] = "\n\n".join(art.pop("sharh_paragraphs"))
        sec = toc_by_id[art["sectionId"]]
        sec["directCount"] += 1
        # Propagate totalCount and start/end article range up to all ancestors
        node: dict[str, Any] | None = sec
        while node is not None:
            node["totalCount"] += 1
            if node["startArticle"] is None or art["id"] < node["startArticle"]:
                node["startArticle"] = art["id"]
            if node["endArticle"] is None or art["id"] > node["endArticle"]:
                node["endArticle"] = art["id"]
            node = toc_by_id.get(node["parentId"]) if node["parentId"] else None

    # Parse back-matter index tables for cross-verification
    toc_table_rows = parse_table_rows(tables[0][1], page_map, page_mcids) if len(tables) >= 1 else []
    articles_index_rows = parse_table_rows(tables[1][1], page_map, page_mcids) if len(tables) >= 2 else []

    dataset = {
        "meta": {
            "title": "نظام أصول فقه الحنابلة",
            "subtitle": "قواعد أصول التحرير مع شرح التحبير للمرداوي",
            "authorRole": "جمع ومراجعة",
            "author": "أ.د. عبدالرحمن بن علي الحطّاب",
            "authorAffiliation": "عضو هيئة التدريس بالجامعة الإسلامية",
            "totalArticles": len(articles),
            "totalPages": total_pages,
            "pdfFile": f"./{DEFAULT_PDF_FILENAME}",
            "introTitle": "مقدمة المؤلف",
            "intro": "\n\n".join(intro_paragraphs),
        },
        "toc": toc,
        "articles": articles,
    }

    diagnostics = {
        "unexpected_unmapped": unexpected_unmapped,
        "page_offset_mismatches": page_offset_mismatches,
        "toc_table_rows": toc_table_rows,
        "articles_index_rows": articles_index_rows,
    }
    return dataset, diagnostics


def verify_dataset(dataset: dict[str, Any], diagnostics: dict[str, Any]) -> list[str]:
    """Run strict assertions and anomaly scans on the extracted dataset."""
    meta = dataset["meta"]
    toc = dataset["toc"]
    articles = dataset["articles"]
    toc_by_id = {entry["id"]: entry for entry in toc}
    anomalies: list[str] = []

    # 1. Core structural assertions
    assert len(articles) == 784, f"Expected 784 articles, got {len(articles)}"
    assert meta["totalArticles"] == 784
    assert meta["totalPages"] == 400
    assert meta["intro"].strip(), "meta.intro is empty"

    for idx, art in enumerate(articles, 1):
        assert art["id"] == idx, f"Non-sequential id at index {idx}: {art['id']}"
        assert art["label"].strip(), f"Empty label on article #{idx}"
        assert art["label"].startswith("المادة "), f"Unexpected label on article #{idx}: {art['label']!r}"
        assert not art["label"].endswith(":"), f"Trailing colon in label on article #{idx}"
        assert art["text"].strip(), f"Empty text on article #{idx}"
        assert art["sharh"].strip(), f"Empty sharh on article #{idx}"
        assert art["sectionId"] in toc_by_id, f"Invalid sectionId on article #{idx}"
        assert art["chapterId"] in toc_by_id, f"Invalid chapterId on article #{idx}"
        assert toc_by_id[art["chapterId"]]["level"] == 1, f"chapterId is not level-1 on article #{idx}"
        assert art["breadcrumb"], f"Empty breadcrumb on article #{idx}"

    # 2. TOC integrity assertions
    level1_sum = sum(entry["totalCount"] for entry in toc if entry["level"] == 1)
    assert level1_sum == 784, f"Sum of level-1 totalCount is {level1_sum}, expected 784"
    direct_sum = sum(entry["directCount"] for entry in toc)
    assert direct_sum == 784, f"Sum of directCount is {direct_sum}, expected 784"
    for entry in toc:
        assert entry["startArticle"] is not None and entry["endArticle"] is not None, (
            f"TOC entry {entry['id']} ({entry['title']}) has no articles"
        )
        span = entry["endArticle"] - entry["startArticle"] + 1
        assert span == entry["totalCount"], (
            f"TOC entry {entry['id']} span {span} != totalCount {entry['totalCount']}"
        )

    # 3. Cross-check against فهرس المواد (pages 363-400)
    idx_rows = [r for r in diagnostics["articles_index_rows"] if r and r[0] != "م"]
    assert len(idx_rows) == 784, f"Expected 784 rows in فهرس المواد, got {len(idx_rows)}"
    page_mismatches = 0
    text_mismatches = []
    for art, row in zip(articles, idx_rows):
        idx_num = int(row[0].translate(ARABIC_DIGITS_TRANS))
        idx_text = row[1]
        idx_page = int(row[2].translate(ARABIC_DIGITS_TRANS))
        assert idx_num == art["id"], f"Index row number mismatch: {idx_num} vs {art['id']}"
        if idx_page != art["page"]:
            page_mismatches += 1
            anomalies.append(f"Art #{art['id']} page mismatch vs index: body={art['page']} index={idx_page}")
        if idx_text and idx_text != art["text"]:
            text_mismatches.append((art["id"], art["text"], idx_text))
    assert page_mismatches == 0, f"Found {page_mismatches} page mismatches vs فهرس المواد"
    assert not text_mismatches, f"Found {len(text_mismatches)} text mismatches vs فهرس المواد: {text_mismatches[:3]}"

    # 4. Cross-check TOC pages against فهرس الموضوعات (pages 360-362)
    toc_rows = [r for r in diagnostics["toc_table_rows"] if r and r[0] not in ("الموضوع", "مقدمة")]
    assert len(toc_rows) == len(toc), f"TOC table rows ({len(toc_rows)}) != extracted TOC ({len(toc)})"
    for entry, row in zip(toc, toc_rows):
        idx_page = int(row[1].translate(ARABIC_DIGITS_TRANS))
        assert idx_page == entry["page"], (
            f"TOC {entry['id']} ({entry['title']}) page mismatch: body={entry['page']} index={idx_page}"
        )

    # 5. Unmapped glyphs & footer offset checks
    if diagnostics["unexpected_unmapped"]:
        anomalies.append(f"Unexpected unmapped bytes: {dict(diagnostics['unexpected_unmapped'])}")
    if diagnostics["page_offset_mismatches"]:
        anomalies.append(f"Footer page offset mismatches: {diagnostics['page_offset_mismatches'][:5]}")

    # 6. Text quality scans (orphan combining marks, unbalanced brackets/quotes, unexpected ASCII)
    pairs = [("(", ")"), ("«", "»"), ("﴿", "﴾"), ("[", "]"), ("{", "}")]
    for label_scope, txt in [("meta.intro", meta["intro"])] + [
        (f"art#{a['id']}.{f}", a[f]) for a in articles for f in ("label", "text", "sharh")
    ]:
        # Orphan combining mark check
        for i, ch in enumerate(txt):
            if unicodedata.category(ch) == "Mn":
                prev = txt[i - 1] if i > 0 else ""
                if not prev or unicodedata.category(prev) not in ("Lo", "Mn"):
                    anomalies.append(f"Orphan combining mark in {label_scope}: {txt[max(0,i-6):i+6]!r}")
                    break
        # Bracket balance check
        for op_ch, cl_ch in pairs:
            if txt.count(op_ch) != txt.count(cl_ch):
                anomalies.append(
                    f"Unbalanced {op_ch}{cl_ch} in {label_scope} ({txt.count(op_ch)} vs {txt.count(cl_ch)})"
                )
        # Unexpected Latin / ASCII digits outside meta.intro
        if label_scope != "meta.intro":
            m_lat = re.search(r"[A-Za-z0-9٠-٩]", txt)
            if m_lat:
                anomalies.append(f"ASCII/digit {m_lat.group(0)!r} in {label_scope}: {txt[:80]!r}")

    return anomalies


def write_js_output(dataset: dict[str, Any], out_path: Path) -> None:
    """Write window.NIZAM_USUL_DATA = {...}; UTF-8 JS file."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(dataset, ensure_ascii=False, indent=2)
    out_path.write_text(f"window.NIZAM_USUL_DATA = {payload};\n", encoding="utf-8")


def print_report(dataset: dict[str, Any], anomalies: list[str], out_path: Path) -> None:
    meta = dataset["meta"]
    toc = dataset["toc"]
    articles = dataset["articles"]

    print("=" * 72)
    print(f"EXTRACTION COMPLETE -> {out_path} ({out_path.stat().st_size:,} bytes)")
    print("=" * 72)
    print(f"Title       : {meta['title']} — {meta['subtitle']}")
    print(f"Author      : {meta['authorRole']}: {meta['author']} ({meta['authorAffiliation']})")
    print(f"Totals      : {meta['totalArticles']} articles | {meta['totalPages']} PDF pages | {len(toc)} TOC sections")
    print(f"Level-1 sum : {sum(e['totalCount'] for e in toc if e['level'] == 1)} | Direct sum: {sum(e['directCount'] for e in toc)}")
    print(f"Anomalies   : {len(anomalies)}")
    for a in anomalies:
        print(f"  [!] {a}")

    print("\n--- meta.intro ---")
    print(meta["intro"])

    print("\n--- TOC (all entries) ---")
    for e in toc:
        indent = "  " * (e["level"] - 1)
        print(
            f"  {e['id']:6s} L{e['level']} p.{e['page']:3d} "
            f"[{e['startArticle']:3d}-{e['endArticle']:3d}] "
            f"(direct={e['directCount']:2d}, total={e['totalCount']:3d}) "
            f"{indent}{e['title']}"
        )

    print("\n--- Sample Articles ---")
    for sample_id in (1, 3, 4, 50, 250, 333, 500, 784):
        art = articles[sample_id - 1]
        print(f"\n[#{art['id']}] {art['label']} (p.{art['page']}, {art['sectionId']} / {art['chapterId']}, {' > '.join(art['breadcrumb'])})")
        print(f"  TEXT : {art['text']}")
        print(f"  SHARH: {art['sharh']}")


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Extract Nizam Usul Fiqh al-Hanabilah PDF to JS data.")
    parser.add_argument("--pdf", type=Path, default=repo_root / DEFAULT_PDF_FILENAME, help="Source PDF path")
    parser.add_argument("--out", type=Path, default=repo_root / DEFAULT_OUT_REL, help="Output JS file path")
    args = parser.parse_args()

    if not args.pdf.exists():
        print(f"ERROR: PDF not found at {args.pdf}", file=sys.stderr)
        return 1

    dataset, diagnostics = extract_dataset(args.pdf)
    anomalies = verify_dataset(dataset, diagnostics)
    write_js_output(dataset, args.out)
    print_report(dataset, anomalies, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
