#!/usr/bin/env python3
"""
Google Drive Hanbali Usul Library registry & page-inspection helper for
موسوعة الأصول الحنبلية (Encyclopedia).

Provides direct access to the 17 reference PDFs linked in Google Drive
(15,459 pages total):
  1. إتحاف ذوي البصائر بشرح روضة الناظر (د. عبدالكريم النملة، دار العاصمة، 8 مجلدات — 3,888 ص)
  2. أصول الفقه لابن مفلح (ت د. فهد السدحان، مكتبة العبيكان، 4 أجزاء — 1,893 ص + 91 ص مقدمة التحقيق)
  3. التحبير شرح التحرير للمرداوي (ت الجبرين/القرني/السراح، مكتبة الرشد، 8 مجلدات — 4,394 ص + 168 ص قسم الدراسة)
  4. متن مختصر التحرير في أصول الفقه لابن النجار (ت د. عبدالرحمن بن حمود المطيري — 309 ص)
  5. شرح الكوكب المنير كاملاً لابن النجار (ت د. محمد الزحيلي ود. نزيه حماد، 4 مجلدات — 2,942 ص)
  6. الذخر الحرير بشرح مختصر التحرير للبعلي (ت وائل الشنشوري — 988 ص)
  7. شرح مختصر التحرير للشيخ أ.د. عياض بن نامي السلمي (749 ص)
  8. التشجير المختصر لمهمات مسائل كتاب مختصر التحرير (حذيفة خالد خليفة — 37 ص)

Usage:
  python3 scripts/gdrive_library_helper.py list
  python3 scripts/gdrive_library_helper.py toc <key>
  python3 scripts/gdrive_library_helper.py render <key> <start_page> [end_page] [dpi]
"""

import json
import os
import subprocess
import sys

CACHE_DIR = os.environ.get(
    "GDRIVE_BOOKS_CACHE",
    "/tmp/encyclopedia_gdrive_books",
)

GDRIVE_LIBRARY = {
    "matn_mukhtasar_tahrir": {
        "drive_id": "1o2tzm-pd1qXSQwPKMswQ1idMsSDrsyL-",
        "title": "كتاب مختصر التحرير في أصول الفقه على مذهب الإمام أحمد بن حنبل لابن النجار",
        "edition": "تحقيق د. عبدالرحمن بن حمود المطيري (نسخة محقّقة مع تقسيم مسائلها وعنونتها)",
        "pages": 309,
        "chapters": [
            ("مقدمة المحقق وترجمة المصنف والنسخ الخطية", 7),
            ("مقدمة المتن", 26),
            ("المقدمة المنطقية والمباحث اللغوية", 27),
            ("الأحكام والأدلة والدلالات والقياس والاجتهاد والترجيح", 56),
            ("خاتمة الكتاب", 295),
            ("الفهرس", 298),
        ],
    },
    "kawkab_munir_full": {
        "drive_id": "1ZNCxqFYtDciFUwJQV19OIlzuxyp4auot",
        "title": "شرح الكوكب المنير (المختبر المبتكر شرح المختصر) لابن النجار الفتوحي — 4 مجلدات كاملة",
        "edition": "تحقيق د. محمد الزحيلي ود. نزيه حماد — وزارة الشؤون الإسلامية / مكتبة العبيكان",
        "pages": 2942,
        "shamela_id": 12019,
        "chapters": [
            ("المجلد الأول", 1),
            ("المجلد الثاني", 660),
            ("المجلد الثالث", 1360),
            ("المجلد الرابع", 2050),
        ],
    },
    "dhukhr_harir": {
        "drive_id": "1g1b_uIvIfAHstlohAZbWhFVzgmRpfT2r",
        "title": "الذخر الحرير بشرح مختصر التحرير لأحمد بن عبدالله البعلي الحنبلي (ت 1189 هـ)",
        "edition": "تحقيق وائل محمد بكر زهران الشنشوري — المكتبة العمرية ودار الذخائر",
        "pages": 988,
        "shamela_id": 250,
        "chapters": [
            ("متن الشرح", 1),
            ("الفهارس العامة", 895),
        ],
    },
    "sharh_mukhtasar_tahrir": {
        "drive_id": "15rWqiSI06I9-eYhhJkkduxk5wBDobW2v",
        "title": "شرح مختصر التحرير للشيخ الأستاذ الدكتور عياض بن نامي السلمي",
        "edition": "تفريغ وتحرير شرح فضيلة الشيخ د. عياض بن نامي السلمي (نسخة كاملة من أول المتن إلى آخره)",
        "pages": 749,
        "chapters": [
            ("المقدمات والمباحث اللغوية", 3),
            ("الأحكام والأدلة والأمر والنهي والعام والدلالات والنسخ", 130),
            ("القياس والاجتهاد والتقليد والتعارض والترجيح", 520),
        ],
    },
    "tashjir_mukhtasar_tahrir": {
        "drive_id": "1mJQOFxvNRduMipSmlikGNPa_5ijHk-mg",
        "title": "التشجير المختصر لمهمّات مسائل كتاب مختصر التحرير في أصول فقه السادة الحنابلة",
        "edition": "إعداد حذيفة خالد خليفة",
        "pages": 37,
        "chapters": [("التشجيرات الكاملة لمسائل المتن", 1)],
    },
    "ibn_muflih_intro": {
        "drive_id": "15_NLnriFl52zgDmHSlX8e7OAW3Mw6AGf",
        "title": "مقدمة محقق أصول الفقه لابن مفلح (د. فهد السدحان)",
        "edition": "مكتبة العبيكان، الرياض، 1420 هـ",
        "pages": 91,
        "shamela_id": 122256,
        "chapters": [("مقدمة التحقيق", 1), ("فهرس المقدمة", 89)],
    },
    "ibn_muflih_usul": {
        "drive_id": "1QbumbNvGW2XPCxPfQZk6OhVFsJ2tg4Oz",
        "title": "أصول الفقه لشمس الدين محمد بن مفلح المقدسي (ت 763 هـ)",
        "edition": "ت د. فهد بن محمد السدحان، مكتبة العبيكان، 4 أجزاء",
        "pages": 1893,
        "shamela_id": 122256,
        "chapters": [
            ("الجزء الأول", 1),
            ("الجزء الثاني", 365),
            ("الجزء الثالث", 880),
            ("الجزء الرابع", 1429),
            ("فهارس الكتاب", 1631),
            ("فهرس الموضوعات", 1797),
            ("قائمة المراجع", 1841),
        ],
    },
    "ithaf_v1": {
        "drive_id": "1DneBtlTmR5OWn0oGvihLWA-IHiwwVYqs",
        "title": "إتحاف ذوي البصائر بشرح روضة الناظر — المجلد الأول",
        "edition": "د. عبدالكريم النملة، دار العاصمة، الرياض",
        "pages": 558,
        "chapters": [
            ("المقدمة والديباجة", 7),
            ("المقدمة المنطقية", 129),
            ("الحكم الشرعي وأقسامه", 321),
            ("الواجب وأقسامه", 349),
            ("المندوب", 485),
            ("الفهرس", 525),
        ],
    },
    "ithaf_v2": {
        "drive_id": "1EFvCjaoxCTW7ZtsLSIG0s0Q_-ybKT_j6",
        "title": "إتحاف ذوي البصائر بشرح روضة الناظر — المجلد الثاني",
        "edition": "د. عبدالكريم النملة، دار العاصمة، الرياض",
        "pages": 636,
        "chapters": [
            ("المباح والمكروه والحرام", 7),
            ("التكليف وشروطه", 105),
            ("الحكم الوضعي وأقسامه", 189),
            ("القضاء والأداء والإعادة", 248),
            ("العزيمة والرخصة", 264),
            ("الكتاب (القرآن)", 295),
            ("النسخ وما يتعلق به", 353),
            ("الفهرس", 577),
        ],
    },
    "ithaf_v3": {
        "drive_id": "1wFdMt89OEFLj4EzG9n_b6cdOACnmUD6P",
        "title": "إتحاف ذوي البصائر بشرح روضة الناظر — المجلد الثالث",
        "edition": "د. عبدالكريم النملة، دار العاصمة، الرياض",
        "pages": 478,
        "chapters": [
            ("السنة النبوية", 7),
            ("الأخبار (المتواتر والآحاد)", 58),
            ("الجرح والتعديل وعدالة الصحابة", 259),
            ("الرواية بالمعنى وخبر الواحد", 367),
            ("الفهرس", 441),
        ],
    },
    "ithaf_v4": {
        "drive_id": "19K23ra4luO2QVKZSKEcX2LRUcC__8cE2",
        "title": "إتحاف ذوي البصائر بشرح روضة الناظر — المجلد الرابع",
        "edition": "د. عبدالكريم النملة، دار العاصمة، الرياض",
        "pages": 363,
        "chapters": [
            ("الإجماع", 7),
            ("الاستصحاب ودليل العقل", 189),
            ("شرع من قبلنا", 229),
            ("قول الصحابي", 258),
            ("الاستحسان", 284),
            ("الاستصلاح (المصالح المرسلة)", 305),
            ("الفهرس", 341),
        ],
    },
    "ithaf_v5": {
        "drive_id": "18WtI-YVJWEq1Lw2e29rU0k4TwUNDa4-t",
        "title": "إتحاف ذوي البصائر بشرح روضة الناظر — المجلد الخامس",
        "edition": "د. عبدالكريم النملة، دار العاصمة، الرياض",
        "pages": 474,
        "chapters": [
            ("تقاسيم الكلام والأسماء (الحقيقة والمجاز والمشترك والحروف)", 7),
            ("باب الأمر", 179),
            ("باب النهي", 398),
            ("الفهرس", 441),
        ],
    },
    "ithaf_v6": {
        "drive_id": "1tPLxOXed3EqhtHduVg8l882BenJaAmh3",
        "title": "إتحاف ذوي البصائر بشرح روضة الناظر — المجلد السادس",
        "edition": "د. عبدالكريم النملة، دار العاصمة، الرياض",
        "pages": 526,
        "chapters": [
            ("باب العموم", 7),
            ("باب التخصيص", 209),
            ("باب المطلق والمقيد", 343),
            ("المنطوق والمفهوم (فحوى الخطاب ودليله)", 367),
            ("الفهرس", 495),
        ],
    },
    "ithaf_v7": {
        "drive_id": "1yOd1yH1UQYc7Ny3B7loewLeyxroqj_rM",
        "title": "إتحاف ذوي البصائر بشرح روضة الناظر — المجلد السابع",
        "edition": "د. عبدالكريم النملة، دار العاصمة، الرياض",
        "pages": 579,
        "chapters": [
            ("باب القياس", 5),
            ("قوادح القياس والأسئلة الواردة عليه", 444),
            ("الفهرس", 543),
        ],
    },
    "ithaf_v8": {
        "drive_id": "1evrAT0xsDaBmom2ePfHYLwUUID-cIY0h",
        "title": "إتحاف ذوي البصائر بشرح روضة الناظر — المجلد الثامن",
        "edition": "د. عبدالكريم النملة، دار العاصمة، الرياض",
        "pages": 274,
        "chapters": [
            ("الاجتهاد ومسائله", 7),
            ("التقليد ومسائله", 169),
            ("التعارض والترجيح", 203),
            ("الفهرس", 259),
        ],
    },
    "tahbir_intro": {
        "drive_id": "16QMdys3IG-HCA9dW1j0HFpP8mKiTj-5K",
        "title": "مقدمة التحبير شرح التحرير في أصول الفقه الحنبلي (قسم الدراسة)",
        "edition": "دراسة وتحقيق: د. الجبرين، د. القرني، د. السراح — مكتبة الرشد، الرياض",
        "pages": 168,
        "chapters": [("المقدمة والدراسة", 1), ("فهرس مراجع قسم الدراسة", 163)],
    },
    "tahbir_full": {
        "drive_id": "1WqQfBud761cFrCZIqMPsIc12bZiufTBx",
        "title": "التحبير شرح التحرير في أصول الفقه للمرداوي (8 مجلدات كاملة)",
        "edition": "ت الجبرين والقرني والسراح — مكتبة الرشد، الرياض",
        "pages": 4394,
        "shamela_id": 6336,
        "chapters": [
            ("المجلد الأول", 1),
            ("المجلد الثاني", 457),
            ("المجلد الثالث", 1004),
            ("المجلد الرابع", 1518),
            ("المجلد الخامس", 2011),
            ("المجلد السادس", 2506),
            ("المجلد السابع", 3113),
            ("المجلد الثامن", 3737),
            ("الفهارس العامة", 4275),
        ],
    },
    "haqibat_nazm_saghir": {
        "drive_id": "1-Un94Anh-wNuAKgQjiM6RMm5va470OmA",
        "title": "حقيبة النظم الصغير من مختصر التحرير (النظم، وتفقيره، وشرحه المزجي، وحاشيته التطبيقية، وتشجيره، وتمارينه النظرية والتطبيقية، وفيض الخبير لمحمد الملحم)",
        "edition": "إعداد د. عامر بن محمد فداء بهجت — فقهاء للتدريب والاستشارات ودار طيبة الخضراء، ط1، 1445 هـ / 2024 م",
        "pages": 439,
        "chapters": [
            ("مقدمة الحقيبة ومنظومة المقدمة والخدمات الإلكترونية", 6),
            ("القسم الأول: النظم الصغير مضبوطاً بالشكل (90 بيتاً)", 14),
            ("كتابة النظم مفقّراً", 20),
            ("القسم الثاني: الشرح المزجي والحاشية التطبيقية والتشجير والتمارين (26 درساً)", 38),
            ("القسم الثالث: فيض الخبير على النظم الصغير للشيخ محمد الملحم", 196),
            ("منظومتا إجازة النظم الصغير للطلاب والطالبات", 431),
            ("فهرس المحتويات", 437),
        ],
    },
}


def ensure_pdf(key: str) -> str:
    if key not in GDRIVE_LIBRARY:
        raise KeyError(f"Unknown book key: {key}")
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, f"{key}.pdf")
    if not os.path.exists(path):
        fid = GDRIVE_LIBRARY[key]["drive_id"]
        subprocess.run(["gdrive", "readonly", "download", fid, "--out", path], check=True)
    return path


def render_pages(key: str, start_p: int, end_p: int, dpi: int = 150) -> list:
    import fitz

    pdf_path = ensure_pdf(key)
    out_dir = os.path.join(CACHE_DIR, "rendered", key)
    os.makedirs(out_dir, exist_ok=True)
    doc = fitz.open(pdf_path)
    out_files = []
    for pno in range(max(1, start_p), min(len(doc), end_p) + 1):
        img_path = os.path.join(out_dir, f"{key}_p{pno:04d}.png")
        doc[pno - 1].get_pixmap(dpi=dpi).save(img_path)
        out_files.append(img_path)
    doc.close()
    return out_files


def main():
    if len(sys.argv) < 2 or sys.argv[1] == "list":
        for k, meta in GDRIVE_LIBRARY.items():
            print(f"{k:18s} | {meta['pages']:4d} pp | {meta['title']}")
        return
    cmd = sys.argv[1]
    if cmd == "toc":
        key = sys.argv[2]
        print(json.dumps(GDRIVE_LIBRARY[key], ensure_ascii=False, indent=2))
    elif cmd == "render":
        key = sys.argv[2]
        p1 = int(sys.argv[3])
        p2 = int(sys.argv[4]) if len(sys.argv) > 4 else p1
        dpi = int(sys.argv[5]) if len(sys.argv) > 5 else 150
        for fp in render_pages(key, p1, p2, dpi):
            print(fp)
    else:
        print("Commands: list | toc <key> | render <key> <p1> [p2] [dpi]")
        sys.exit(1)


if __name__ == "__main__":
    main()
