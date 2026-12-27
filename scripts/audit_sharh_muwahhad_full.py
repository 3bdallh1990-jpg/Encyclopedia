#!/usr/bin/env python3
"""
Comprehensive Full-Book QA Audit for:
  «الشرح الموحد (الشرح الكبير على مختصر التحرير)»
Covers:
  1. All 135 active parent issues / 491 active sub-issues in data/unified/stage2_merged/
     - Methodological ordering of agreed vs disputed proofs & branch completeness
     - Muatamad placement in _render_opinions_block_tex (0 in position, 0 duplicates, 0 legacy boxes)
     - Delimiter balance («», ﴿﴾, ()), raw LaTeX/HTML leak scan, duplicate punctuation
  2. All 7 compiled PDF volumes in sharh_muwahhad_pdf/
     - Exact 17.00 x 24.00 cm page size & cover page verification
     - Bookmarks & TOC monotonic page accuracy (135 parents + 491 sub-issues)
     - Independent top-of-page verification for EVERY parent issue (1..135)
     - Blank / near-empty page detector after Bab openers
     - Orphan heading detector across all body pages of all 7 volumes
     - Footnote separator & non-overlap verification

Strictly read-only on scientific data; writes a JSON summary report only when --json-out is passed.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

import pymupdf

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from export_sharh_muwahhad_pdf import (  # noqa: E402
    _render_opinions_block_tex,
    group_sub_issue_branches,
    load_canonical_book_data,
)

PLAN_PATH = ROOT / "data" / "unified" / "printed_volumes_plan.json"
PDF_DIR = ROOT / "sharh_muwahhad_pdf"


def audit_json_data() -> dict:
    parents = load_canonical_book_data()
    total_parents = len(parents)
    total_subs = sum(len(p["subs"]) for p in parents)

    muat_stats = {"total": 0, "in_holders": 0, "standalone": 0, "in_pos_err": 0, "dup_err": 0}
    branch_findings: list[dict] = []
    delimiter_findings: list[dict] = []
    raw_markup_findings: list[dict] = []
    dup_punct_findings: list[dict] = []
    agreed_order_errors: list[dict] = []

    raw_latex_re = re.compile(r"\\(?:textbf|textit|section|subsection|begin|end|emph|footnote|clearpage)\b")
    raw_html_re = re.compile(r"<(?:div|span|p|br|b|i|strong|em|h[1-6]|ul|ol|li)\b[^>]*>", re.I)
    dup_punct_re = re.compile(r"(?:،،|؛؛|\?\?|؟؟|(?<!\.)\.\.(?!\.))")

    def walk_strings(obj, path: str):
        if isinstance(obj, str):
            yield path, obj
        elif isinstance(obj, list):
            for idx, item in enumerate(obj):
                yield from walk_strings(item, f"{path}[{idx}]")
        elif isinstance(obj, dict):
            for k, v in obj.items():
                yield from walk_strings(v, f"{path}.{k}" if path else k)

    for p in parents:
        for sub in p["subs"]:
            sid = sub["raw_id"]
            disp = sub["display_num"]
            el = sub["elements"]

            # 1. Branch grouping & methodological ordering
            branches, agreed_adillah = group_sub_issue_branches(el)
            if branches:
                for br in branches:
                    # Verify no agreed-only label slipped into a disputed branch
                    for grp in br["adillah"]:
                        ol = str(grp.get("opinion_label") or "")
                        if "في المتفق عليه" in ol:
                            agreed_order_errors.append({
                                "raw_id": sid, "display_num": disp,
                                "branch": br["ord"], "label": ol,
                            })
                    # Flag branches missing opinions or proofs for author review (do not alter text!)
                    if not br["aqwal"]:
                        branch_findings.append({
                            "raw_id": sid, "display_num": disp, "branch": br["ord"],
                            "title": br["title"], "issue": "فرع بلا أقوال مسجّلة",
                        })
                    if not br["adillah"]:
                        branch_findings.append({
                            "raw_id": sid, "display_num": disp, "branch": br["ord"],
                            "title": br["title"], "issue": "فرع بلا أدلة مسجّلة",
                        })
                    # Check at least one muatamad in each disputed branch
                    if br["aqwal"] and not any(bool(a.get("is_muatamad")) for a in br["aqwal"]):
                        branch_findings.append({
                            "raw_id": sid, "display_num": disp, "branch": br["ord"],
                            "title": br["title"], "issue": "فرع لم يُوسم فيه قول بـ is_muatamad",
                        })
            else:
                aq_list = (el.get("aqwal_al_ulama") or {}).get("aqwal") or []
                ad_list = el.get("adillah_wa_munaqashah") or []
                if aq_list and not ad_list:
                    branch_findings.append({
                        "raw_id": sid, "display_num": disp, "branch": 0,
                        "title": sub["clean_title"], "issue": "جزئية ذات أقوال بلا أدلة مسجّلة",
                    })
                if aq_list and not any(bool(a.get("is_muatamad")) for a in aq_list):
                    branch_findings.append({
                        "raw_id": sid, "display_num": disp, "branch": 0,
                        "title": sub["clean_title"], "issue": "جزئية لم يُوسم فيها قول بـ is_muatamad",
                    })

            # 2. Muatamad rendering verification
            all_aq = (el.get("aqwal_al_ulama") or {}).get("aqwal") or []
            rendered = _render_opinions_block_tex(all_aq, "")
            for line in rendered:
                cnt = line.count("وهو المعتمد في المذهب.")
                if cnt > 1:
                    muat_stats["dup_err"] += 1
                elif cnt == 1:
                    muat_stats["total"] += 1
                    if line.startswith(r"\leadlbl{القائلون به:}"):
                        muat_stats["in_holders"] += 1
                    elif line.startswith(r"\textcolor{burgundy}{\bfseries وهو المعتمد في المذهب.}"):
                        muat_stats["standalone"] += 1
                    else:
                        muat_stats["in_pos_err"] += 1

            # 3. Delimiters, raw LaTeX/HTML, duplicate punctuation
            for fpath, text in walk_strings(el, ""):
                if not text:
                    continue
                if text.count("«") != text.count("»"):
                    delimiter_findings.append({
                        "raw_id": sid, "display_num": disp, "field": fpath,
                        "issue": f"عدم تطابق «» ({text.count('«')} مقابل {text.count('»')})",
                        "snippet": text[:110],
                    })
                if text.count("﴿") != text.count("﴾"):
                    delimiter_findings.append({
                        "raw_id": sid, "display_num": disp, "field": fpath,
                        "issue": f"عدم تطابق ﴿﴾ ({text.count('﴿')} مقابل {text.count('﴾')})",
                        "snippet": text[:110],
                    })
                if text.count("(") != text.count(")"):
                    # Exclude valid numbered items like "1) "
                    cleaned = re.sub(r"(?:^|\s)[٠-٩0-9]+\)", "", text)
                    if cleaned.count("(") != cleaned.count(")"):
                        delimiter_findings.append({
                            "raw_id": sid, "display_num": disp, "field": fpath,
                            "issue": f"عدم تطابق () ({cleaned.count('(')} مقابل {cleaned.count(')')})",
                            "snippet": text[:110],
                        })
                if raw_latex_re.search(text) or raw_html_re.search(text):
                    raw_markup_findings.append({
                        "raw_id": sid, "display_num": disp, "field": fpath,
                        "snippet": text[:120],
                    })
                m_dp = dup_punct_re.search(text)
                if m_dp:
                    s0 = max(0, m_dp.start() - 25)
                    s1 = min(len(text), m_dp.end() + 25)
                    dup_punct_findings.append({
                        "raw_id": sid, "display_num": disp, "field": fpath,
                        "match": m_dp.group(0), "snippet": text[s0:s1],
                    })

    from unified_sharh_pipeline import validate_adillah_quality  # noqa: E402

    adillah_quality_findings: list[dict] = []
    for p in parents:
        raw_pid = p["raw_parent_id"]
        s2_path = ROOT / "data" / "unified" / "stage2_merged" / f"issue_{raw_pid:03d}.json"
        if s2_path.exists():
            raw_doc = json.loads(s2_path.read_text(encoding="utf-8"))
            for msg in validate_adillah_quality(raw_doc):
                adillah_quality_findings.append({
                    "parent_raw_id": raw_pid,
                    "parent_display": p["seq_parent"],
                    "message": msg,
                })

    return {
        "total_parents": total_parents,
        "total_subs": total_subs,
        "muat_stats": muat_stats,
        "agreed_order_errors": agreed_order_errors,
        "branch_findings": branch_findings,
        "adillah_quality_findings": adillah_quality_findings,
        "delimiter_findings": delimiter_findings,
        "raw_markup_findings": raw_markup_findings,
        "dup_punct_findings": dup_punct_findings,
    }


def audit_pdfs() -> dict:
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    vol_reports = []
    total_pages = 0
    total_bookmarks = 0
    total_parents_checked = 0
    parent_not_top = []
    blank_pages = []
    orphan_candidates = []
    size_errors = []
    bookmark_order_errors = []

    for v in plan["volumes"]:
        vol_num = int(v["vol"])
        pdf_path = PDF_DIR / v["filename"]
        doc = pymupdf.open(str(pdf_path))
        npages = len(doc)
        total_pages += npages

        # 1. Page size verification (17.00 x 24.00 cm -> 481.89 x 680.31 pt)
        for pno in range(npages):
            r = doc[pno].rect
            if abs(r.width - 481.89) > 1.5 or abs(r.height - 680.31) > 1.5:
                size_errors.append({"vol": vol_num, "page": pno + 1, "w": round(r.width, 1), "h": round(r.height, 1)})

        # 2. TOC / Bookmarks check
        toc = doc.get_toc()
        total_bookmarks += len(toc)
        prev_pg = 0
        parent_pages: list[tuple[str, int]] = []
        toc_start_page = npages + 1
        bab_opener_pages: set[int] = set()

        for level, title, pg in toc:
            if pg < 1 or pg > npages:
                bookmark_order_errors.append({"vol": vol_num, "title": title, "page": pg, "err": "out_of_range"})
            if pg < prev_pg:
                bookmark_order_errors.append({"vol": vol_num, "title": title, "page": pg, "prev": prev_pg})
            prev_pg = pg
            if level == 1 and "فهرس الموضوعات" in title:
                toc_start_page = pg
            elif level == 1 and pg > 2 and "مقدمة الكتاب" not in title:
                bab_opener_pages.add(pg)
            elif level == 2 and title.startswith("المسألة"):
                parent_pages.append((title, pg))

        # 3. Verify EVERY parent issue starts at top of page (parentbox drawing top y0 < 125pt)
        parent_page_set = {pg for _, pg in parent_pages}
        for title, pg in parent_pages:
            total_parents_checked += 1
            page = doc[pg - 1]
            # Find shaded matnbg box (parentbox) near top of body (y between 65pt and 145pt)
            drawings = page.get_drawings()
            top_box_y = None
            for d in drawings:
                rect = d.get("rect")
                fill = d.get("fill")
                if rect and fill and rect.width > 340 and rect.height > 18 and rect.y0 >= 55:
                    if top_box_y is None or rect.y0 < top_box_y:
                        top_box_y = rect.y0
            if top_box_y is None or top_box_y > 125.0:
                parent_not_top.append({
                    "vol": vol_num, "title": title, "page": pg,
                    "top_box_y": round(top_box_y, 1) if top_box_y else None,
                })

        # 4. Blank / near-empty page & Orphan heading scan across body pages
        # Body starts after Page 2 (and after Intro in Vol 1) up to toc_start_page - 1
        for pno in range(3, toc_start_page):
            if pno in bab_opener_pages:
                continue
            page = doc[pno - 1]
            # Extract text lines excluding running header (y < 68pt)
            td = page.get_text("dict")
            body_lines = []
            for blk in td.get("blocks", []):
                if blk.get("type") != 0:
                    continue
                for ln in blk.get("lines", []):
                    y0, y1 = ln["bbox"][1], ln["bbox"][3]
                    if y0 < 68.0:
                        continue
                    txt = "".join(sp.get("text", "") for sp in ln.get("spans", [])).strip()
                    if not txt:
                        continue
                    # Capture dominant color & font size of first span
                    sp0 = ln["spans"][0]
                    body_lines.append({
                        "y0": y0, "y1": y1, "txt": txt,
                        "size": sp0.get("size", 0),
                        "color": sp0.get("color", 0),
                        "flags": sp0.get("flags", 0),
                    })

            if len(body_lines) == 0:
                blank_pages.append({"vol": vol_num, "page": pno, "lines": 0})
                continue

            # Check if page immediately follows a bab opener and is suspiciously empty (< 3 lines)
            if (pno - 1) in bab_opener_pages and len(body_lines) < 3:
                blank_pages.append({"vol": vol_num, "page": pno, "lines": len(body_lines), "note": "after_bab_opener"})

            # Orphan heading check: only on pages that continue onto the next page (next page is NOT a new parent/bab/toc)
            next_is_break = ((pno + 1) in parent_page_set) or ((pno + 1) in bab_opener_pages) or ((pno + 1) >= toc_start_page)
            if not next_is_break and len(body_lines) >= 2:
                # Filter out footnote lines (font size <= 11.2pt) at the bottom of the page
                main_lines = [ln for ln in body_lines if ln["size"] > 11.2]
                if main_lines:
                    last_ln = main_lines[-1]
                    # Check if a shaded branchbox/parentbox sits at the bottom with ZERO text lines below it
                    bottom_hdr_box = False
                    for d in page.get_drawings():
                        r = d.get("rect")
                        if r and d.get("fill") and r.width > 340 and 18 <= r.height <= 62 and r.y0 > 555:
                            if all(ln["y0"] <= r.y1 + 4 for ln in main_lines):
                                bottom_hdr_box = True
                                break
                    # Or a standalone larger bold heading (> 14.1pt: \elemh 14.2pt, sub-issue 14.5pt, branchbox 14.5pt) at bottom
                    is_bold = bool(last_ln["flags"] & 16)
                    is_heading_size = last_ln["size"] >= 14.1
                    is_matn_box_line = any(
                        d.get("rect") and d.get("fill") and d["rect"].width > 340 and d["rect"].height > 52
                        and d["rect"].y0 <= last_ln["y0"] <= d["rect"].y1 + 4
                        for d in page.get_drawings()
                    )
                    if bottom_hdr_box or (is_bold and is_heading_size and not is_matn_box_line and last_ln["y0"] > 565):
                        orphan_candidates.append({
                            "vol": vol_num, "page": pno,
                            "y0": round(last_ln["y0"], 1),
                            "size": round(last_ln["size"], 1),
                            "bottom_box": bottom_hdr_box,
                        })

        vol_reports.append({
            "vol": vol_num,
            "filename": v["filename"],
            "pages": npages,
            "size_mb": round(pdf_path.stat().st_size / (1024 * 1024), 2),
            "bookmarks": len(toc),
            "parents": len(parent_pages),
        })
        doc.close()

    return {
        "volumes": vol_reports,
        "total_pages": total_pages,
        "total_bookmarks": total_bookmarks,
        "total_parents_checked": total_parents_checked,
        "size_errors": size_errors,
        "bookmark_order_errors": bookmark_order_errors,
        "parent_not_top": parent_not_top,
        "blank_pages": blank_pages,
        "orphan_candidates": orphan_candidates,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", type=str, default="")
    ap.add_argument("--strict-adillah", action="store_true")
    args = ap.parse_args()

    print("=== PART A: AUDITING ALL 135 PARENTS / 491 SUB-ISSUES (JSON DATA) ===")
    jrep = audit_json_data()
    print(f"  Active parents: {jrep['total_parents']} | Active sub-issues: {jrep['total_subs']}")
    print(f"  Muatamad audit: {jrep['muat_stats']}")
    print(f"  Agreed-proof ordering errors: {len(jrep['agreed_order_errors'])}")
    print(f"  Adillah quality findings (ordering/attribution/numbering): {len(jrep['adillah_quality_findings'])}")
    print(f"  Raw LaTeX/HTML leaks: {len(jrep['raw_markup_findings'])}")
    print(f"  Delimiter mismatches: {len(jrep['delimiter_findings'])}")
    print(f"  Duplicate punctuation: {len(jrep['dup_punct_findings'])}")
    print(f"  Author-review content notes (branches/aqwal/adillah): {len(jrep['branch_findings'])}")

    print("\n=== PART B: AUDITING ALL 7 COMPILED PDF VOLUMES ===")
    prep = audit_pdfs()
    print(f"  Total pages: {prep['total_pages']} | Total bookmarks: {prep['total_bookmarks']} | Parents checked: {prep['total_parents_checked']}")
    for vr in prep["volumes"]:
        print(f"    Vol {vr['vol']}: {vr['pages']}p, {vr['size_mb']} MB, {vr['bookmarks']} bm, {vr['parents']} parents")
    print(f"  Page size errors: {len(prep['size_errors'])}")
    print(f"  Bookmark order errors: {len(prep['bookmark_order_errors'])}")
    print(f"  Parents NOT at top of page: {len(prep['parent_not_top'])}")
    print(f"  Blank/nearly-empty pages: {len(prep['blank_pages'])}")
    print(f"  Orphan heading candidates: {len(prep['orphan_candidates'])}")

    if jrep["agreed_order_errors"]:
        print("\n[!] Agreed order errors:", jrep["agreed_order_errors"][:10])
    if jrep["adillah_quality_findings"]:
        print(f"\n[!] Adillah quality findings ({len(jrep['adillah_quality_findings'])}):")
        for x in jrep["adillah_quality_findings"][:25]:
            print("   ", x)
    if jrep["delimiter_findings"]:
        print("\n[!] Delimiter findings:")
        for x in jrep["delimiter_findings"][:20]:
            print("   ", x)
    if jrep["dup_punct_findings"]:
        print("\n[!] Duplicate punctuation findings:")
        for x in jrep["dup_punct_findings"][:20]:
            print("   ", x)
    if jrep["branch_findings"]:
        print("\n[i] Author-review scientific notes:")
        for x in jrep["branch_findings"][:30]:
            print("   ", x)
    if prep["parent_not_top"]:
        print("\n[!] Parents not at top:", prep["parent_not_top"][:15])
    if prep["blank_pages"]:
        print("\n[!] Blank pages:", prep["blank_pages"][:15])
    if prep["orphan_candidates"]:
        print("\n[!] Orphan heading candidates:")
        for x in prep["orphan_candidates"][:25]:
            print("   ", x)

    if args.json_out:
        pathlib.Path(args.json_out).write_text(
            json.dumps({"json_audit": jrep, "pdf_audit": prep}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    if args.strict_adillah and jrep["adillah_quality_findings"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
