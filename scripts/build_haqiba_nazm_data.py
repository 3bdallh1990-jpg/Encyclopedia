#!/usr/bin/env python3
"""
Assemble and validate data/haqiba-nazm-data.js for «حقيبة النظم الصغير من مختصر التحرير»
(إعداد د. عامر بن محمد فداء بهجت، ومعه «فيض الخبير على النظم الصغير» للشيخ محمد الملحم)
from the 8 verified sub-section datasets and electronic services registry.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path


SRC_DIR = Path("/tmp/haqiba_json")
REPO_DIR = Path("/home/antigravity/3bdallh1990-jpg/Encyclopedia")
OUT_JS = REPO_DIR / "data" / "haqiba-nazm-data.js"


def norm_q_prefix(text: str) -> str:
    return re.sub(r"[\s\u064B-\u065F\u0670:؟?،.\-()«»\"]+", "", text or "")[:28]


def merge_fayd_parts(p1: dict, p2: dict, p3: dict) -> dict:
    """Merge the 3 consecutive parts of فيض الخبير على النظم الصغير seamlessly across page boundaries."""
    units1 = [dict(u) for u in p1["units"]]
    units2 = [dict(u) for u in p2["units"]]
    units3 = [dict(u) for u in p3["units"]]

    # Join Boundary 1 -> 2 (end of bookPage 274 -> start of bookPage 275, Verse 41)
    u1_last = dict(units1[-1])
    u2_first = dict(units2[0])
    p1_paras = list(u1_last["paragraphs"])
    p2_paras = list(u2_first["paragraphs"])
    if p1_paras and p2_paras:
        p1_paras[-1] = p1_paras[-1].rstrip() + " " + p2_paras[0].lstrip()
        u1_last["paragraphs"] = p1_paras + p2_paras[1:]
    u1_last["footnotes"] = list(u1_last.get("footnotes", [])) + list(u2_first.get("footnotes", []))
    u1_last["bookPageEnd"] = u2_first["bookPageEnd"]
    u1_last["pdfPageEnd"] = u2_first["pdfPageEnd"]
    u1_last["verseNums"] = sorted(set(u1_last.get("verseNums", [])) | set(u2_first.get("verseNums", [])))
    u1_last["title"] = "شرح البيتين الأربعين والحادي والأربعين: أركان القياس الأربعة وشروط الأصل"
    u1_last.pop("continuesOnNextPage", None)
    units1[-1] = u1_last
    units2 = units2[1:]

    # Join Boundary 2 -> 3 (end of bookPage 334 -> start of bookPage 335, Verse 59)
    u2_last = dict(units2[-1])
    u3_first = dict(units3[0])
    p2l_paras = list(u2_last["paragraphs"])
    p3f_paras = list(u3_first["paragraphs"])
    if p2l_paras and p3f_paras:
        p2l_paras[-1] = p2l_paras[-1].rstrip() + " " + p3f_paras[0].lstrip()
        u2_last["paragraphs"] = p2l_paras + p3f_paras[1:]
    u2_last["footnotes"] = list(u2_last.get("footnotes", [])) + list(u3_first.get("footnotes", []))
    u2_last["bookPageEnd"] = u3_first["bookPageEnd"]
    u2_last["pdfPageEnd"] = u3_first["pdfPageEnd"]
    u2_last["verseNums"] = sorted(set(u2_last.get("verseNums", [])) | set(u3_first.get("verseNums", [])))
    u2_last["title"] = "شرح البيت التاسع والخمسين: دلالة الأمر المطلق على الفورية وعلى الوجوب وصوارفه"
    u2_last.pop("continuesOnNextPage", None)
    u2_last.pop("continuesFromPreviousPage", None)
    units2[-1] = u2_last
    units3 = units3[1:]

    merged_units = []
    for idx, u in enumerate(units1 + units2 + units3, 1):
        clean_u = {
            "id": idx,
            "title": u["title"],
            "verseNums": u.get("verseNums", []),
            "bookPageStart": u["bookPageStart"],
            "bookPageEnd": u["bookPageEnd"],
            "pdfPageStart": u["pdfPageStart"],
            "pdfPageEnd": u["pdfPageEnd"],
            "paragraphs": u["paragraphs"],
            "footnotes": u.get("footnotes", []),
        }
        merged_units.append(clean_u)

    total_paras = len(p1["sharhIntro"]["paragraphs"]) + sum(len(u["paragraphs"]) for u in merged_units)
    total_fns = sum(len(u["footnotes"]) for u in merged_units)

    return {
        "sectionId": 8,
        "sectionTitle": "فيض الخبير بشرح النظم الصغير",
        "authorDescription": "فيض الخبير بشرح النظم الصغير، وهو شرح مبسوط للنظم كتبه أخي الشيخ الفاضل: محمد الملحم، وفقه الله ونفع به.",
        "commentator": "الشيخ محمد بن عبد الله بن أحمد الملحم",
        "bookPageStart": 195,
        "bookPageEnd": 429,
        "pdfPageStart": 196,
        "pdfPageEnd": 430,
        "totalUnits": len(merged_units),
        "totalParagraphs": total_paras,
        "totalFootnotes": total_fns,
        "sharhIntro": p1["sharhIntro"],
        "units": merged_units,
        "colophon": p3["colophon"],
    }


def make_qr_svg(url: str) -> str:
    """Generate a compact, theme-aware SVG QR code using currentColor."""
    import qrcode

    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=1, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    n = len(matrix)
    cmds = []
    for y, row in enumerate(matrix):
        for x, cell in enumerate(row):
            if cell:
                cmds.append(f"M{x},{y}h1v1h-1z")
    d_attr = "".join(cmds)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges" class="w-full h-full"><path d="{d_attr}" fill="currentColor"/></svg>'


def main() -> None:
    sec1 = json.loads((SRC_DIR / "sec1_nazm.json").read_text(encoding="utf-8"))
    sec2 = json.loads((SRC_DIR / "sec2_tafqir.json").read_text(encoding="utf-8"))
    sec3 = json.loads((SRC_DIR / "sec3_sharh_mazji.json").read_text(encoding="utf-8"))
    sec4 = json.loads((SRC_DIR / "sec4_hashiya.json").read_text(encoding="utf-8"))
    sec5 = json.loads((SRC_DIR / "sec5_tashjir.json").read_text(encoding="utf-8"))
    sec6 = json.loads((SRC_DIR / "sec6_theoretical_questions.json").read_text(encoding="utf-8"))
    sec7 = json.loads((SRC_DIR / "sec7_applied_questions.json").read_text(encoding="utf-8"))
    fayd1 = json.loads((SRC_DIR / "sec8_fayd_part1.json").read_text(encoding="utf-8"))
    fayd2 = json.loads((SRC_DIR / "sec8_fayd_part2.json").read_text(encoding="utf-8"))
    fayd3 = json.loads((SRC_DIR / "sec8_fayd_part3.json").read_text(encoding="utf-8"))
    eservices = json.loads((SRC_DIR / "electronic_services.json").read_text(encoding="utf-8"))

    for srv in eservices.get("services", []):
        if srv.get("qrShortUrl"):
            srv["qrSvg"] = make_qr_svg(srv["qrShortUrl"])
        for hf in srv.get("helperFiles", []):
            if hf.get("id") == "printed_haqiba_full_book_pdf":
                hf["pageCount"] = 439
                hf["bookPageCount"] = 438
    for hf in eservices.get("helperFiles", []):
        if hf.get("id") == "printed_haqiba_full_book_pdf":
            hf["pageCount"] = 439
            hf["bookPageCount"] = 438

    # Deduplicate the 3 borderline printed questions so S6 and S7 partition the 93 printed questions cleanly:
    # Keep "ما العلة المنضبطة..." in S6 (theoretical definition), and keep the 2 applied ones in S7.
    keep_in_s7_norms = {
        norm_q_prefix("مثل لعلة عادت على أصلها بالإبطال."),
        norm_q_prefix("هل لـ (إنما الأعمال بالنيات) مفهوم؟"),
    }
    keep_in_s6_norms = {
        norm_q_prefix("ما العلة المنضبطة؟ واذكر مثالا لحكم علته غير منضبطة."),
    }

    s6_questions = []
    for q in sec6["questions"]:
        if q["source"] == "الحقيبة المطبوعة" and norm_q_prefix(q["question"]) in keep_in_s7_norms:
            continue
        q_copy = dict(q)
        q_copy["id"] = len(s6_questions) + 1
        s6_questions.append(q_copy)

    s7_questions = []
    for q in sec7["questions"]:
        if q["source"] == "الحقيبة المطبوعة" and norm_q_prefix(q["question"]) in keep_in_s6_norms:
            continue
        q_copy = dict(q)
        q_copy["id"] = len(s7_questions) + 1
        s7_questions.append(q_copy)

    sec6_clean = {
        "sectionId": 6,
        "sectionTitle": "الأسئلة النظرية",
        "authorDescription": sec6["authorDescription"],
        "totalQuestions": len(s6_questions),
        "printedCount": sum(1 for q in s6_questions if q["source"] == "الحقيبة المطبوعة"),
        "mcqCount": sum(1 for q in s6_questions if q.get("choices")),
        "questions": s6_questions,
    }

    sec7_clean = {
        "sectionId": 7,
        "sectionTitle": "الأسئلة التطبيقية",
        "authorDescription": sec7["authorDescription"],
        "totalQuestions": len(s7_questions),
        "printedCount": sum(1 for q in s7_questions if q["source"] == "الحقيبة المطبوعة"),
        "totalSubCases": sum(len(q.get("subCases") or []) or 1 for q in s7_questions),
        "questions": s7_questions,
    }

    sec8_clean = merge_fayd_parts(fayd1, fayd2, fayd3)

    # Validate core counts
    assert len(sec1["verses"]) == 90, f"Expected 90 verses, got {len(sec1['verses'])}"
    assert len(sec2["blocks"]) == 76, f"Expected 76 tafqir blocks, got {len(sec2['blocks'])}"
    assert len(sec3["lessons"]) == 26, f"Expected 26 lessons, got {len(sec3['lessons'])}"
    assert len(sec4["entries"]) == 198, f"Expected 198 hashiya entries, got {len(sec4['entries'])}"
    assert len(sec5["trees"]) == 28, f"Expected 28 tashjir trees, got {len(sec5['trees'])}"
    assert sec6_clean["printedCount"] + sec7_clean["printedCount"] == 93, (
        f"Expected 93 printed questions partitioned cleanly, got {sec6_clean['printedCount']} + {sec7_clean['printedCount']}"
    )

    # Build lesson index (1..26) for instant cross-section filtering & navigation
    lessons_index = [
        {
            "lessonNum": l["lessonNum"],
            "lessonTitle": l["lessonTitle"],
            "topicTitle": l["topicTitle"],
            "axis": l["axis"],
            "verseNums": l["verseNums"],
            "bookPageStart": l["bookPageStart"],
            "bookPageEnd": l["bookPageEnd"],
        }
        for l in sec3["lessons"]
    ]

    eight_sections_meta = [
        {
            "id": 1,
            "key": "nazm",
            "shortTitle": "١. نص النظم مضبوطاً بالشكل",
            "title": "القسم الأول: نص النظم مضبوطاً بالشكل",
            "authorQuote": "نص النظم مضبوطًا بالشكل.",
            "badge": "٩٠ بيتاً + المقدمة والإجازتان",
            "pagesLabel": "ص ٩–١٨، ٤٣٠–٤٣٥",
        },
        {
            "id": 2,
            "key": "tafqir",
            "shortTitle": "٢. كتابة النظم مفقّراً",
            "title": "القسم الثاني: كتابة النظم مفقّراً",
            "authorQuote": "كتابة النظم مفقرًا على وجه يجعل النظم يشرح نفسه.",
            "badge": "٧٦ فقرة مفكّكة",
            "pagesLabel": "ص ١٩–٣٥",
        },
        {
            "id": 3,
            "key": "sharh_mazji",
            "shortTitle": "٣. الشرح المزجي المختصر",
            "title": "القسم الثالث: الشرح المزجي المختصر",
            "authorQuote": "شرح مزجي مختصر يقتصر على حل العبارة.",
            "badge": "٢٦ درساً • ٤٣ مقطعاً",
            "pagesLabel": "ص ٣٩–١٩٣",
        },
        {
            "id": 4,
            "key": "hashiya",
            "shortTitle": "٤. الحاشية التطبيقية",
            "title": "القسم الرابع: الحاشية التطبيقية",
            "authorQuote": "حاشية تعنى بالتمثيل على مسائل النظم وتطبيقاتها.",
            "badge": "١٩٩ حاشية وتطبيقاً",
            "pagesLabel": "ص ٤١–١٩٢",
        },
        {
            "id": 5,
            "key": "tashjir",
            "shortTitle": "٥. تشجير مسائل النظم",
            "title": "القسم الخامس: تشجير مسائل النظم",
            "authorQuote": "تشجير مسائل النظم ليساعد على تصورها.",
            "badge": "٢٨ لوحة • ٣٣٤ عقدة",
            "pagesLabel": "ص ٤٠–١٨٩",
        },
        {
            "id": 6,
            "key": "theoretical_qs",
            "shortTitle": "٦. الأسئلة النظرية",
            "title": "القسم السادس: الأسئلة النظرية",
            "authorQuote": "أسئلة نظرية على مسائل النظم تختبر استحضار الطالب للمسائل وتقيس أصل الفهم.",
            "badge": f"{str(sec6_clean['totalQuestions']).translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩'))} سؤالاً نظرياً",
            "pagesLabel": "ص ٤٤–١٩٤ + الملاحق",
        },
        {
            "id": 7,
            "key": "applied_qs",
            "shortTitle": "٧. الأسئلة التطبيقية",
            "title": "القسم السابع: الأسئلة التطبيقية",
            "authorQuote": "أسئلة تطبيقية على مسائل النظم تساعد على تنمية ملكة ربط الفروع بالأصول.",
            "badge": f"{str(sec7_clean['totalQuestions']).translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩'))} تمريناً • {str(sec7_clean['totalSubCases']).translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩'))} فرعاً",
            "pagesLabel": "ص ٥١–١٩٤ + مثار التفكير",
        },
        {
            "id": 8,
            "key": "fayd_alkhabir",
            "shortTitle": "٨. فيض الخبير بشرح النظم الصغير",
            "title": "القسم الثامن: فيض الخبير بشرح النظم الصغير",
            "authorQuote": "فيض الخبير بشرح النظم الصغير، وهو شرح مبسوط للنظم كتبه أخي الشيخ الفاضل: محمد الملحم، وفقه الله ونفع به.",
            "badge": f"{str(sec8_clean['totalUnits']).translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩'))} مبحثاً • {str(sec8_clean['totalFootnotes']).translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩'))} حاشية",
            "pagesLabel": "ص ١٩٥–٤٢٩",
        },
    ]

    bundle = {
        "meta": {
            "title": "حقيبة النظم الصغير من مختصر التحرير",
            "subtitle": "حقيبة تعليمية تحتوي على النظم الصغير في أصول الفقه مع حاشيته التطبيقية، وشرحيه، وتفقيره وتشجيره وتمارينه",
            "authorRole": "إعداد",
            "author": "د. عامر بن محمد فداء بهجت",
            "faydAuthorRole": "صاحب الشرح المبسوط (فيض الخبير)",
            "faydAuthor": "الشيخ محمد بن عبد الله بن أحمد الملحم",
            "publishers": "فقهاء للتدريب والاستشارات • دار طيبة الخضراء للنشر والتوزيع",
            "edition": "الطبعة الأولى (١٤٤٥هـ – ٢٠٢٤م)",
            "isbn": "978-603-04-5958-2",
            "depositNumber": "1444/12517",
            "totalBookPages": 438,
            "totalPdfPages": 439,
            "totalVerses": 90,
            "totalLessons": 26,
            "pdfFile": "./حقيبة_النظم_الصغير_من_مختصر_التحرير_إعداد_عامر_محمد_فداء_بهجت.pdf",
            "driveFileId": "1-Un94Anh-wNuAKgQjiM6RMm5va470OmA",
            "driveUrl": "https://drive.google.com/file/d/1-Un94Anh-wNuAKgQjiM6RMm5va470OmA/view",
            "introProse": sec1["authorIntroProse"],
        },
        "eightSectionsMeta": eight_sections_meta,
        "lessonsIndex": lessons_index,
        "sections": {
            "nazm": {
                "introPoem": sec1["introPoem"],
                "verses": sec1["verses"],
                "ijazah": sec1["ijazah"],
            },
            "tafqir": {
                "bookPageStart": sec2["bookPageStart"],
                "bookPageEnd": sec2["bookPageEnd"],
                "blocks": sec2["blocks"],
            },
            "sharh_mazji": {
                "lessons": sec3["lessons"],
            },
            "hashiya": {
                "methodologyIntro": sec4["methodologyIntro"],
                "entries": sec4["entries"],
            },
            "tashjir": {
                "trees": sec5["trees"],
            },
            "theoretical_qs": sec6_clean,
            "applied_qs": sec7_clean,
            "fayd_alkhabir": sec8_clean,
        },
        "electronicServices": eservices,
    }

    OUT_JS.parent.mkdir(parents=True, exist_ok=True)
    js_payload = "window.HAQIBA_NAZM_DATA = " + json.dumps(bundle, ensure_ascii=False, separators=(",", ":")) + ";\n"
    OUT_JS.write_text(js_payload, encoding="utf-8")

    print(f"Successfully built {OUT_JS} ({OUT_JS.stat().st_size:,} bytes)")
    print("Summary:")
    print(f"  1. Nazm verses: {len(sec1['verses'])} (+ {len(sec1['introPoem']['verses'])} intro + {len(sec1['ijazah']['male']['verses'])*2} ijazah)")
    print(f"  2. Tafqir blocks: {len(sec2['blocks'])}")
    print(f"  3. Sharh Mazji lessons: {len(sec3['lessons'])}")
    print(f"  4. Hashiya entries: 1 intro + {len(sec4['entries'])} entries = {1 + len(sec4['entries'])}")
    print(f"  5. Tashjir trees: {len(sec5['trees'])}")
    print(f"  6. Theoretical questions: {sec6_clean['totalQuestions']} ({sec6_clean['printedCount']} printed, {sec6_clean['mcqCount']} MCQs)")
    print(f"  7. Applied questions: {sec7_clean['totalQuestions']} ({sec7_clean['printedCount']} printed, {sec7_clean['totalSubCases']} sub-cases)")
    print(f"  8. Fayd al-Khabir units: {sec8_clean['totalUnits']} ({sec8_clean['totalParagraphs']} paragraphs, {sec8_clean['totalFootnotes']} footnotes)")
    print(f"  + Electronic services: {len(eservices['services'])} main QR services, {len(eservices['interactiveUnits'])} multimedia units, {len(eservices['quizzesIndex'])} online quizzes")


if __name__ == "__main__":
    main()
