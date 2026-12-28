#!/usr/bin/env python3
"""Merge all numbered batches into unified JSON, Markdown (no tables), DOCX (RTL, no tables), and progress.json."""

from __future__ import annotations

import glob
import json
from datetime import datetime, timezone
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

BASE_DIR = Path(__file__).resolve().parent.parent
BATCHES_DIR = BASE_DIR / "batches"
JSON_OUT = BASE_DIR / "mukhtasar_tahrir_numbered.json"
MD_OUT = BASE_DIR / "mukhtasar_tahrir_numbered.md"
DOCX_OUT = BASE_DIR / "mukhtasar_tahrir_numbered.docx"
PROGRESS_OUT = BASE_DIR / "progress.json"


def set_paragraph_rtl(paragraph) -> None:
    pPr = paragraph._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi")
    bidi.set(qn("w:val"), "1")
    pPr.append(bidi)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT


def set_run_rtl(run, font_name: str = "Traditional Arabic", size_pt: float = 14, bold: bool = False, color: tuple[int, int, int] | None = None) -> None:
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = RGBColor(*color)
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:cs"), font_name)
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    szCs = OxmlElement("w:szCs")
    szCs.set(qn("w:val"), str(int(size_pt * 2)))
    rPr.append(szCs)
    rtl = OxmlElement("w:rtl")
    rtl.set(qn("w:val"), "1")
    rPr.append(rtl)


def format_pages(pages: list[int]) -> str:
    if not pages:
        return ""
    if len(pages) == 1:
        return f"ص {pages[0]}"
    return f"ص {pages[0]}–{pages[-1]}"


def render_sub_items_md(sub_items: list[dict], indent: int = 0) -> list[str]:
    lines: list[str] = []
    prefix = "  " * indent
    for item in sub_items:
        code = item["code"]
        text = item["text"]
        lines.append(f"{prefix}- **{code}:** {text}")
        children = item.get("children") or []
        if children:
            lines.extend(render_sub_items_md(children, indent + 1))
    return lines


def render_sub_items_docx(doc: Document, sub_items: list[dict], level: int = 0) -> None:
    for item in sub_items:
        p = doc.add_paragraph()
        set_paragraph_rtl(p)
        p.paragraph_format.right_indent = Pt(18 * (level + 1))
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(2)
        r_code = p.add_run(f"• {item['code']}: ")
        set_run_rtl(r_code, size_pt=13, bold=True, color=(30, 64, 110))
        r_text = p.add_run(item["text"])
        set_run_rtl(r_text, size_pt=13, bold=False, color=(30, 30, 30))
        children = item.get("children") or []
        if children:
            render_sub_items_docx(doc, children, level + 1)


def main() -> None:
    batch_files = sorted(glob.glob(str(BATCHES_DIR / "batch_*.json")))
    if not batch_files:
        raise SystemExit("No batch_*.json files found.")

    batches = [json.loads(Path(f).read_text(encoding="utf-8")) for f in batch_files]
    batches.sort(key=lambda b: b["batch_number"])

    intro_section = None
    outro_section = None
    all_issues: list[dict] = []
    batch_summaries: list[dict] = []

    for b in batches:
        if b.get("intro_section"):
            intro_section = b["intro_section"]
        if b.get("outro_section"):
            outro_section = b["outro_section"]
        issues = b.get("issues", [])
        all_issues.extend(issues)
        nums = [i["issue_number"] for i in issues]
        review_nums = [i["issue_number"] for i in issues if i.get("needs_review") or "[يحتاج مراجعة]" in json.dumps(i, ensure_ascii=False)]
        batch_summaries.append({
            "batch_number": b["batch_number"],
            "batch_title": b["batch_title"],
            "printed_pages": b["printed_pages"],
            "pdf_pages": b["pdf_pages"],
            "issue_count": len(issues),
            "first_issue": nums[0] if nums else None,
            "last_issue": nums[-1] if nums else None,
            "needs_review_issues": review_nums,
        })

    # 1. Unified JSON
    unified = {
        "book_title": "مختصر التحرير في أصول الفقه على مذهب الإمام المبجل أحمد بن حنبل",
        "author": "الإمام تقي الدين محمد بن أحمد بن عبد العزيز الفتوحي الحنبلي الشهير بابن النجار (ت 972هـ)",
        "edition": "تحقيق د. عبد الرحمن بن حمود المطيري (نسخة محققة مع تفقير مسائلها وعنونتها)",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "completed_batches": len(batches),
        "total_planned_batches": 12,
        "total_issues_extracted": len(all_issues),
        "intro_section": intro_section,
        "issues": all_issues,
        "outro_section": outro_section,
    }
    JSON_OUT.write_text(json.dumps(unified, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 2. Markdown (strictly NO tables; paragraphs and sequential bullet points only)
    md_lines: list[str] = [
        "# متن «مختصر التحرير» للإمام ابن النجار الفتوحي — مفككاً ومرقماً",
        "",
        "- **المصنف:** الإمام محمد بن أحمد بن عبد العزيز الفتوحي الحنبلي الشهير بابن النجار (ت 972هـ).",
        "- **الطبعة المعتمدة:** تحقيق د. عبد الرحمن بن حمود المطيري (نسخة محققة مع تفقير مسائلها وعنونتها).",
        f"- **الدفعات المنجزة:** {len(batches)} من أصل 12 دفعة.",
        f"- **إجمالي المسائل المرقّمة حتى الآن:** {len(all_issues)} مسألة.",
        "",
        "---",
        "",
    ]

    if intro_section:
        md_lines.append(f"## القسم التمهيدي: {intro_section['title']} ({format_pages(intro_section['printed_pages'])})")
        md_lines.append("")
        for part in intro_section.get("parts", []):
            md_lines.append(f"### {part['label']}")
            md_lines.append("")
            for para in part["text"].split("\n"):
                if para.strip():
                    md_lines.append(para.strip())
                    md_lines.append("")
        md_lines.append("---")
        md_lines.append("")

    current_bab = None
    current_fasl = None
    for issue in all_issues:
        bab = issue.get("book_or_bab", "")
        fasl = issue.get("chapter_or_fasl", "")
        if bab and bab != current_bab:
            md_lines.append(f"## {bab}")
            md_lines.append("")
            current_bab = bab
            current_fasl = None
        if fasl and fasl != current_fasl:
            md_lines.append(f"### {fasl}")
            md_lines.append("")
            current_fasl = fasl

        num = issue["issue_number"]
        pages_str = format_pages(issue.get("printed_pages", []))
        marginal = issue.get("mutairi_marginal_title", "")
        md_lines.append(f"#### [{num}] {issue['title']}")
        md_lines.append("")
        meta_parts = [f"الموضع في طبعة المطيري: {pages_str}"]
        if marginal:
            meta_parts.append(f"العنوان الجانبي للمحقق: «{marginal}»")
        md_lines.append(f"- **البيانات المرجعية:** {' — '.join(meta_parts)}.")
        md_lines.append(f"- **نص المسألة في المتن:** {issue['matn_text']}")
        sub_items = issue.get("sub_items") or []
        if sub_items:
            md_lines.append("- **التفريعات والأقوال:**")
            md_lines.extend(render_sub_items_md(sub_items, indent=1))
        if issue.get("needs_review"):
            md_lines.append("- **تنبيه مراجعة:** [يحتاج مراجعة]")
        md_lines.append("")

    if outro_section:
        md_lines.append("---")
        md_lines.append(f"## {outro_section['title']} ({format_pages(outro_section.get('printed_pages', []))})")
        md_lines.append("")
        md_lines.append(outro_section["text"])
        md_lines.append("")

    MD_OUT.write_text("\n".join(md_lines), encoding="utf-8")

    # 3. DOCX (RTL Arabic, paragraphs & bullet lists only, ZERO tables)
    doc = Document()
    section = doc.sections[0]
    sectPr = section._sectPr
    bidi_sect = OxmlElement("w:bidi")
    sectPr.append(bidi_sect)

    title_p = doc.add_paragraph()
    set_paragraph_rtl(title_p)
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_title = title_p.add_run("متن «مختصر التحرير» للإمام ابن النجار الفتوحي — مفككاً ومرقماً")
    set_run_rtl(r_title, size_pt=20, bold=True, color=(20, 48, 88))

    sub_p = doc.add_paragraph()
    set_paragraph_rtl(sub_p)
    sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_sub = sub_p.add_run(
        f"وفق طبعة د. عبد الرحمن بن حمود المطيري — الدفعات المنجزة: {len(batches)}/12 — إجمالي المسائل: {len(all_issues)}"
    )
    set_run_rtl(r_sub, size_pt=13, bold=False, color=(80, 80, 80))

    if intro_section:
        h = doc.add_paragraph()
        set_paragraph_rtl(h)
        h.paragraph_format.space_before = Pt(12)
        r = h.add_run(f"القسم التمهيدي: {intro_section['title']} ({format_pages(intro_section['printed_pages'])})")
        set_run_rtl(r, size_pt=17, bold=True, color=(15, 70, 50))
        for part in intro_section.get("parts", []):
            hp = doc.add_paragraph()
            set_paragraph_rtl(hp)
            hp.paragraph_format.space_before = Pt(6)
            rh = hp.add_run(part["label"])
            set_run_rtl(rh, size_pt=15, bold=True, color=(30, 64, 110))
            for para in part["text"].split("\n"):
                if para.strip():
                    bp = doc.add_paragraph()
                    set_paragraph_rtl(bp)
                    rb = bp.add_run(para.strip())
                    set_run_rtl(rb, size_pt=14, bold=False, color=(20, 20, 20))

    current_bab = None
    current_fasl = None
    for issue in all_issues:
        bab = issue.get("book_or_bab", "")
        fasl = issue.get("chapter_or_fasl", "")
        if bab and bab != current_bab:
            hb = doc.add_paragraph()
            set_paragraph_rtl(hb)
            hb.paragraph_format.space_before = Pt(14)
            rb = hb.add_run(bab)
            set_run_rtl(rb, size_pt=18, bold=True, color=(15, 70, 50))
            current_bab = bab
            current_fasl = None
        if fasl and fasl != current_fasl:
            hf = doc.add_paragraph()
            set_paragraph_rtl(hf)
            hf.paragraph_format.space_before = Pt(10)
            rf = hf.add_run(fasl)
            set_run_rtl(rf, size_pt=16, bold=True, color=(120, 50, 20))
            current_fasl = fasl

        hi = doc.add_paragraph()
        set_paragraph_rtl(hi)
        hi.paragraph_format.space_before = Pt(8)
        hi.paragraph_format.space_after = Pt(2)
        ri_num = hi.add_run(f"[{issue['issue_number']}] ")
        set_run_rtl(ri_num, size_pt=15, bold=True, color=(140, 30, 30))
        ri_title = hi.add_run(issue["title"])
        set_run_rtl(ri_title, size_pt=15, bold=True, color=(20, 48, 88))

        pm = doc.add_paragraph()
        set_paragraph_rtl(pm)
        pm.paragraph_format.space_after = Pt(2)
        pages_str = format_pages(issue.get("printed_pages", []))
        marginal = issue.get("mutairi_marginal_title", "")
        meta_txt = f"الموضع: {pages_str}" + (f" — العنوان الجانبي للمحقق: «{marginal}»" if marginal else "")
        rm = pm.add_run(meta_txt)
        set_run_rtl(rm, size_pt=11.5, bold=False, color=(100, 100, 100))

        pt = doc.add_paragraph()
        set_paragraph_rtl(pt)
        pt.paragraph_format.space_after = Pt(3)
        rt_lbl = pt.add_run("نص المتن: ")
        set_run_rtl(rt_lbl, size_pt=14, bold=True, color=(20, 20, 20))
        rt_val = pt.add_run(issue["matn_text"])
        set_run_rtl(rt_val, size_pt=14, bold=False, color=(0, 0, 0))

        sub_items = issue.get("sub_items") or []
        if sub_items:
            ps = doc.add_paragraph()
            set_paragraph_rtl(ps)
            ps.paragraph_format.space_after = Pt(1)
            rs = ps.add_run("التفريعات والأقوال:")
            set_run_rtl(rs, size_pt=13.5, bold=True, color=(30, 64, 110))
            render_sub_items_docx(doc, sub_items, level=0)

    if outro_section:
        ho = doc.add_paragraph()
        set_paragraph_rtl(ho)
        ho.paragraph_format.space_before = Pt(14)
        ro = ho.add_run(f"{outro_section['title']} ({format_pages(outro_section.get('printed_pages', []))})")
        set_run_rtl(ro, size_pt=17, bold=True, color=(15, 70, 50))
        po = doc.add_paragraph()
        set_paragraph_rtl(po)
        rpo = po.add_run(outro_section["text"])
        set_run_rtl(rpo, size_pt=14, bold=False, color=(20, 20, 20))

    doc.save(str(DOCX_OUT))

    # 4. progress.json
    last_batch = batch_summaries[-1]
    progress = {
        "edition": "تحقيق د. عبد الرحمن بن حمود المطيري",
        "total_planned_batches": 12,
        "completed_batches_count": len(batches),
        "last_completed_batch": last_batch["batch_number"],
        "last_printed_page": last_batch["printed_pages"]["end"],
        "last_issue_number": all_issues[-1]["issue_number"] if all_issues else 0,
        "next_issue_number": (all_issues[-1]["issue_number"] + 1) if all_issues else 1,
        "total_issues_extracted": len(all_issues),
        "needs_review_total": sum(len(b["needs_review_issues"]) for b in batch_summaries),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "batches": batch_summaries,
    }
    PROGRESS_OUT.write_text(json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Built outputs successfully: {len(batches)} batch(es), {len(all_issues)} issues.")
    print(f"  JSON:     {JSON_OUT}")
    print(f"  Markdown: {MD_OUT}")
    print(f"  DOCX:     {DOCX_OUT}")
    print(f"  Progress: {PROGRESS_OUT}")


if __name__ == "__main__":
    main()
