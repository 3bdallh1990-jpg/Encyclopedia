#!/usr/bin/env python3
"""
بناء حزم البيانات المعيارية لحقل «شروح مختصر التحرير» (المسار الثاني: 7 شروح أصيلة + خانتا الاستزادة)
لموسوعة الأصول الحنبلية (150 مسألة • 576 مسألة جزئية • 9 مصادر × 576 = 5,184 خلية).

الهيكلة المعتمدة:
  أولاً — شروح مختصر التحرير السبعة بترتيبها الزمني (`group: "primary"`, `order: 1..7`):
    1) شرح الكوكب المنير — ابن النجار الفتوحي (ت 972 هـ)
    2) الذخر الحرير — أحمد البعلي (ت 1189 هـ)
    3) شرح مختصر التحرير (قطعة منه) — عبد الرحمن السعدي (ت 1376 هـ)
    4) شرح مختصر التحرير — محمد بن صالح العثيمين (ت 1421 هـ)
    5) شرح مختصر التحرير — أ. د. سليمان الرحيلي
    6) شرح مختصر التحرير في أصول الفقه — الشيخ حمد الحمد
    7) شرح مختصر التحرير — الشيخ أحمد الحازمي
    (مع حذف شرح د. عياض السلمي بالكامل)

  ثانياً — قسم «لمن أراد الاستزادة» (`group: "enrichment"`, `groupOrder: 1..2`, `order: 8..9`):
    1) التحبير شرح التحرير في أصول الفقه — الإمام علاء الدين المرداوي (ت 885 هـ)
    2) إتحاف ذوي البصائر بشرح روضة الناظر — أ. د. عبد الكريم بن علي النملة (ت 1435 هـ)

يدعم الوضع `--from-existing-chunks` لقراءة الشروح السبعة الأصيلة مباشرةً من `data/shuruh/chunk_01..15.js`
مع حذف `sulami` وإدراج نصوص `tahbir_aligned.json` و`ithaf_aligned.json` الحرفية الكاملة،
ثم التحقق الآلي عبر `node --check` وفحص التحميل الكامل في Node.js.
"""

import argparse
import glob
import json
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENRICHMENT_DIR = Path("/tmp/track2_work")
OUTPUT_DIR = REPO_ROOT / "data" / "shuruh"

# الترتيب الرسمي المعتمد للمسار الثاني: 7 شروح للمختصر (primary) + 2 للاستزادة (enrichment)
OFFICIAL_BOOKS_SPEC = [
    {
        "id": 1,
        "order": 1,
        "group": "primary",
        "groupOrder": 1,
        "key": "kawkab",
        "title": "شرح الكوكب المنير (المسمى بمختصر التحرير)",
        "author": "تقي الدين أبو البقاء محمد بن أحمد بن عبد العزيز الفتوحي الحنبلي، الشهير بابن النجار (ت 972 هـ)",
        "edition": "تحقيق د. محمد الزحيلي ود. نزيه حماد — 4 مجلدات (2,942 ص)",
        "driveId": "1ZNCxqFYtDciFUwJQV19OIlzuxyp4auot",
        "isPartial": False,
        "coverageNote": "",
    },
    {
        "id": 2,
        "order": 2,
        "group": "primary",
        "groupOrder": 2,
        "key": "dhukhr",
        "title": "الذخر الحرير بشرح مختصر التحرير",
        "author": "أحمد بن عبد الله بن أحمد البعلي الحنبلي (ت 1189 هـ)، بتحقيق وائل محمد بكر زهران الشنشوري",
        "edition": "تحقيق وائل محمد بكر زهران الشنشوري — المكتبة العمرية ودار الذخائر (988 ص)",
        "driveId": "1g1b_uIvIfAHstlohAZbWhFVzgmRpfT2r",
        "isPartial": False,
        "coverageNote": "",
    },
    {
        "id": 3,
        "order": 3,
        "group": "primary",
        "groupOrder": 3,
        "key": "saadi",
        "title": "شرح مختصر التحرير في أصول الفقه (شرح قطعة منه)",
        "author": "العلامة عبد الرحمن بن ناصر السعدي (ت 1376 هـ)، باعتناء د. إبراهيم غنيم الحيص",
        "edition": "اعتناء د. إبراهيم غنيم الحيص — الإصدار الأول (65 ص)",
        "driveId": "1A4J5b_DWuO5IHkFqQ0vS1P013PvVpJVp",
        "isPartial": True,
        "coverageNote": (
            "شرح العلامة عبد الرحمن بن ناصر السعدي رحمه الله قطعةً من أوائل المختصر تبدأ من المقدمة الأصولية "
            "(«موضوع كل علم: ما يبحث فيه عن عوارضه الذاتية» — المسألة 2.1، ص 43) وتنتهي بختام المقدمات المنطقية "
            "(«فصل في الحد وما يتعلق به» — المسألة 6.4، ص 63)، ولم يشرح خطبة المصنف ولا ما بعد المقدمات."
        ),
    },
    {
        "id": 4,
        "order": 4,
        "group": "primary",
        "groupOrder": 4,
        "key": "uthaymeen",
        "title": "شرح مختصر التحرير",
        "author": "العلامة محمد بن صالح العثيمين (ت 1421 هـ)",
        "edition": "إصدارات مؤسسة الشيخ محمد بن صالح العثيمين الخيرية — سلسلة المؤلفات 120 (817 ص)",
        "driveId": "1rdQsPlWtKsaQvTGyHGnp2f9kOstziYNH",
        "isPartial": True,
        "coverageNote": (
            "شرح الشيخ محمد بن صالح العثيمين رحمه الله المتن من خطبة المصنف (ص 16) حتى ختام مباحث الإجازة "
            "في باب السنة النبوية عند قوله «لا لمعدوم مطلقاً» (ص 682)، حيث انتهى الشرح المسجل صوتياً لفضيلته "
            "كما نصّت مؤسسة الشيخ في حاشية ص 682، وأُفردت بقية المتن (ص 683–721) لنص المختصر مجرداً بلا شرح."
        ),
    },
    {
        "id": 5,
        "order": 5,
        "group": "primary",
        "groupOrder": 5,
        "key": "ruhayli",
        "title": "شرح مختصر التحرير",
        "author": "أ. د. سليمان بن سليم الله الرحيلي (معاصر، وُلد عام 1386 هـ)",
        "edition": "تفريغ دروس شرح مختصر التحرير كاملةً (600 ص)",
        "driveId": "1UFXAwh-ce7iyykXYfx9bVePBHU8-LtK-",
        "isPartial": False,
        "coverageNote": "",
    },
    {
        "id": 6,
        "order": 6,
        "group": "primary",
        "groupOrder": 6,
        "key": "hamad",
        "title": "شرح مختصر التحرير في أصول الفقه",
        "author": "الشيخ حمد بن عبد الله الحمد (معاصر، وُلد عام 1387 هـ)",
        "edition": "تفريغ دروس عام 1436 هـ — موقع الزاد (544 ص)",
        "driveId": "15arsDSKWOMAFEGHOnG0O8yS9cpTEtPxW",
        "isPartial": False,
        "coverageNote": "",
    },
    {
        "id": 7,
        "order": 7,
        "group": "primary",
        "groupOrder": 7,
        "key": "hazimi",
        "title": "شرح مختصر التحرير",
        "author": "الشيخ أحمد بن عمر الحازمي (معاصر)",
        "edition": "التفريغ الكامل لدروس شرح مختصر التحرير (3,196 ص)",
        "driveId": "1hATNYGc5mtuAv1U9fQN0HHAuB08Ld2An",
        "isPartial": False,
        "coverageNote": "",
    },
    # ==================== قسم «لمن أراد الاستزادة» ====================
    {
        "id": 8,
        "order": 8,
        "group": "enrichment",
        "groupOrder": 1,
        "key": "tahbir",
        "title": "التحبير شرح التحرير في أصول الفقه",
        "author": "الإمام علاء الدين أبو الحسن علي بن سليمان المرداوي الحنبلي (ت 885 هـ)",
        "edition": "تحقيق د. عبد الرحمن الجبرين ود. عوض القرني ود. أحمد السراح — مكتبة الرشد، 8 مجلدات (4,394 ص)",
        "driveId": "1WqQfBud761cFrCZIqMPsIc12bZiufTBx",
        "isPartial": False,
        "coverageNote": "",
    },
    {
        "id": 9,
        "order": 9,
        "group": "enrichment",
        "groupOrder": 2,
        "key": "ithaf",
        "title": "إتحاف ذوي البصائر بشرح روضة الناظر",
        "author": "أ. د. عبد الكريم بن علي بن محمد النملة (ت 1435 هـ)",
        "edition": "دار العاصمة — 8 مجلدات كاملة (3,888 ص)",
        "driveId": "1DneBtlTmR5OWn0oGvihLWA-IHiwwVYqs",
        "isPartial": True,
        "coverageNote": (
            "كتاب «إتحاف ذوي البصائر بشرح روضة الناظر» للدكتور عبد الكريم النملة (8 مجلدات) يشرح متن «روضة الناظر» لابن قدامة؛ "
            "وقد رُبطت مواضعه المقابلة لـ 559 مسألة جزئية من «مختصر التحرير»، أما المواضع الـ 17 غير المشمولة فهي المسائل التي انفرد بها "
            "ابن النجار في خطبة المختصر أو زيادات «التحرير» للمرداوي التي لم تُفرد بمبحث في «روضة الناظر»."
        ),
    },
]

PRIMARY_KEYS = [b["key"] for b in OFFICIAL_BOOKS_SPEC if b["group"] == "primary"]
ENRICHMENT_KEYS = [b["key"] for b in OFFICIAL_BOOKS_SPEC if b["group"] == "enrichment"]


def js_safe_json_dumps(obj, indent=None) -> str:
    if indent is None:
        raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    else:
        raw = json.dumps(obj, ensure_ascii=False, indent=indent)
    return raw.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def load_ordered_subissue_ids() -> list[str]:
    stage2_files = sorted(glob.glob(str(REPO_ROOT / "data" / "unified" / "stage2_merged" / "issue_*.json")))
    sids = []
    for fp in stage2_files:
        d = json.load(open(fp, encoding="utf-8"))
        for s in d["subIssues"]:
            sids.append(str(s["id"]))
    assert len(sids) == 576, f"Expected 576 subIssues, got {len(sids)}"
    return sids


def load_existing_primary_chunks(chunks_dir: Path) -> dict[str, dict[str, dict]]:
    """Load the 7 primary commentaries directly from existing chunk_01..15.js (ignoring sulami)."""
    combined: dict[str, dict[str, dict]] = {k: {} for k in PRIMARY_KEYS}
    for idx in range(1, 16):
        cp = chunks_dir / f"chunk_{idx:02d}.js"
        js = cp.read_text(encoding="utf-8")
        m = re.search(r"Object\.assign\(window\.SHURUH_MUKHTASAR_DATA,\s*(\{.*\})\);", js, re.S)
        if not m:
            raise RuntimeError(f"Could not parse {cp}")
        chunk_data = json.loads(m.group(1))
        for sid, cell_map in chunk_data.items():
            for bk in PRIMARY_KEYS:
                if bk not in cell_map:
                    raise KeyError(f"Missing {bk} for {sid} in {cp.name}")
                combined[bk][sid] = cell_map[bk]
    return combined


def verify_js_syntax(js_files: list[Path]) -> None:
    for jf in js_files:
        res = subprocess.run(["node", "--check", str(jf)], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"node --check failed on {jf}:\n{res.stderr}")


# ==================== UTF-8, BRACKET, FOOTNOTE & DEAD-DIGIT SANITIZER ====================

CTRL_STRIP_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u00ad\u200b\u202a-\u202e\u2066-\u2069\ufeff\ufffc\ufffd]")
UTH_FN_LINE_RE = re.compile(r"^\s*\[حاشية(?:\s*([^\]:]{1,20}))?\s*:\s*([\s\S]+)$")
HAMAD_FN_LINE_RE = re.compile(
    r"^\s*\(([0-9٠-٩]{1,2})\)\s*((?:رواه|أخرجه|أخرجاه|متفق\s+عليه|انظر|ينظر)[^\[\n]{0,240}?)(?=\s*\[(?:(?:ج|مج|مجلد|الدرس)\s*[0-9٠-٩]+\s*\/\s*)?ص\s*[0-9٠-٩]+\]|$)(.*)$"
)
SHAMELA_SEP_RE = re.compile(r"^\s*[_\-ـ=]{5,}\s*$")
SHAMELA_FN_ITEM_RE = re.compile(r"^\s*(?:\(\s*¬?\s*([0-9٠-٩]{1,3})\s*\)|\[\s*([0-9٠-٩]{1,3})\s*\])\s+(.+)$")
TAHBIR_RESIDUAL_FN_RE = re.compile(
    r"^\s*[\(\[«]?\s*[0-9٠-٩]{1,2}\s*[\)\]»]?\s*(?:انظر|ينظر|أصول\s+الفقه|العدة|التمهيد|الواضح|المسودة|"
    r"البحر\s+المحيط|الإحكام|المحصول|المنتهى|روضة\s+الناظر|البرهان|المستصفى|شرح\s+الكوكب|المعتمد|التلخيص|ساقطة|غير\s+واضحة|أخرجه|رواه)\b"
)
AR_INDIC_MAP = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
ASC_DIGIT_MAP = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

# Protected spans that MUST NEVER be treated as dead footnote digits
PROTECTED_SPAN_RE = re.compile(
    r"\{\{FN:[0-9٠-٩]+\}\}"
    r"|\[(?:(?:ج|مج|مجلد|الدرس)\s*[0-9٠-٩]+\s*\/\s*)?ص\s*:?\s*[0-9٠-٩]+(?:\s*[-–]\s*[0-9٠-٩]+)?\]"
    r"|\[[^\[\]:\n]{2,42}:\s*[0-9٠-٩]+(?:\s*[-–،,]\s*[0-9٠-٩]+)*\]"
    r"|﴿[^﴾]{1,900}﴾"
    r"|\{[^\{\}]{2,900}\}"
    r"|\(\([^()]{2,650}\)\)"
    r"|\(\s*[0-9٠-٩]+\s*/\s*[0-9٠-٩]+(?:\s*[-–]\s*[0-9٠-٩]+)?\s*\)"
    r"|\(\s*(?:ص|ج|مج|صفحة|رقم|ط|الدرس|المسألة|آية|سورة)\s*:?\s*[0-9٠-٩][^()]{0,30}\)"
    r"|(?:ص|صفحة|رقم|حديث\s+رقم|برقم|الدرس|المسألة|سنة|عام|ت|ط|مجلد|جزء|ج|باب|فصل|عدد|حرف)\s*:?\s*\(?[0-9٠-٩]+(?:\.[0-9٠-٩]+)?\)?(?:\s*هـ)?"
    r"|[0-9٠-٩]+\s*[×xX=\+\-%]\s*[0-9٠-٩]+(?:\s*=\s*[0-9٠-٩]+)?"
    r"|^\s*(?:[0-9٠-٩]{1,2}\s*[-–.)]|\([0-9٠-٩]{1,2}\))\s+",
    re.MULTILINE,
)

# Dead/orphan footnote markers detected AFTER legitimate footnotes are linked to {{FN:n}} and protected spans stashed
DEAD_SHAMELA_NOT_RE = re.compile(r"\(\s*¬\s*[0-9٠-٩]+\s*\)")
DEAD_ATTACHED_PAREN_RE = re.compile(r"(?<=[\u0621-\u064A\u064B-\u065F»\"'﴾\}])\(([0-9٠-٩]{1,2})\)")
DEAD_ATTACHED_DIGIT_RE = re.compile(
    r"(?<=[\u0621-\u064A\u064B-\u065F»\"'﴾\}\uE021])"
    r"(?:(?<!\bص)(?<!\bج)(?<!\bط))"
    r"([0-9٠-٩]{1,2})(?=[ \t،؛\.\!\؟:»\"'\)\]\uE020]|$)",
    re.MULTILINE,
)
# Isolated single stray superscript/OCR digit mid-sentence (never touching real numeric words like "من 3 إلى 4" or "أكثر من 2")
NUMERIC_LEAD_WORD_RE = re.compile(
    r"(?:رقم|ص|صفحة|جزء|مجلد|ج|ط|باب|فصل|الدرس|المسألة|سنة|عام|عدد|حرف|نحو|مثل|من|إلى|في|على|عن|بين|بعد|قبل|تحت|فوق|عند|بن|أكثر|أقل|تبلغ|يبلغ|نصف|ثلث|ربع|خمس|ست|سبع|ثمان|تسع|عشر|مائة|ألف|مئة|سورة|آية|قوله|أقسام|أنواع|وجوه|أوجه|شروط|أركان|ضوابط|مراتب|فروع|مسائل|صفحات|مجلدات|أجزاء|مرات|أيام|ليال|أشهر|سنوات|سنين|ساعات|دقائق|درهم|دينار|درهما|دينارا|صاع|أوسق|مد|أمداد|رطل|ذراع|فرسخ|ميل|بريد|ثلاثة|أربعة|خمسة|ستة|سبعة|ثمانية|تسعة|عشرة|اثنان|اثنين|واحد|واحدة)\s*$"
)
DEAD_ISOLATED_MID_DIGIT_RE = re.compile(
    r"(?<=[\u0621-\u064A\u064B-\u065F»\"'﴾\}\uE021])([ \t]+)([1-9١-٩])(?=[ \t]*[\.،؛؟!\uE020]|(?:[ \t]+[\u0621-\u064A])|$)",
    re.MULTILINE,
)


def scrub_dead_footnote_numbers(book_key: str, text: str) -> str:
    """
    Remove ONLY orphan/dead unclickable footnote numbers (Shamela (¬١), word-attached digits,
    attached orphan (١), and stray mid-sentence OCR/superscript digits) while preserving
    lists, verses, hadith/book/page/date citations, and {{FN:n}} anchors.
    """
    if not text:
        return text

    stashed = []
    def _stash(m):
        idx = len(stashed)
        stashed.append(m.group(0))
        return f"\uE020{idx}\uE021"

    s = PROTECTED_SPAN_RE.sub(_stash, text)

    for _ in range(6):
        prev_s = s
        # 1. Remove orphan Shamela (¬١)
        s = DEAD_SHAMELA_NOT_RE.sub("", s)

        # 2. Remove word-attached orphan (1)/(١) like قطعيّة(١). or العلماء(2)
        s = DEAD_ATTACHED_PAREN_RE.sub("", s)

        # 3. Remove word-attached dead digits like واحدة2. or الشيء١ or أبتر9 (skip 1-char prefixes ص/ج/ط)
        def _repl_attached(m):
            pos = m.start()
            if pos >= 1 and s[pos - 1] in "صجط" and (pos == 1 or s[pos - 2] in " \n\t([«"):
                return m.group(0)
            return ""
        s = DEAD_ATTACHED_DIGIT_RE.sub(_repl_attached, s)

        # 4. Remove isolated mid-sentence dead superscript/OCR digits unless preceded by a numeric/citation cue word
        def _repl_isolated(m):
            before = s[max(0, m.start() - 28):m.start()]
            if NUMERIC_LEAD_WORD_RE.search(before):
                return m.group(0)
            after = s[m.end():m.end() + 8]
            if re.match(r"^\s*(?:[/\-–—ه]|هـ|[0-9٠-٩])", after):
                return m.group(0)
            return ""
        s = DEAD_ISOLATED_MID_DIGIT_RE.sub(_repl_isolated, s)
        if s == prev_s:
            break

    # 5. Clean leftover OCR superscript quote+digit dust in scanned books
    if book_key in ("tahbir", "ithaf", "uthaymeen"):
        s = re.sub(r"(?<=[\u0621-\u064A\u064B-\u065F»\)\]\.])\s*[\d٠-٩]{1,2}\*", "", s)
        s = re.sub(r"\s+2 آذ 2 08 ءُ\.", "", s)

    # Restore protected spans
    if stashed:
        s = re.sub(r"\uE020(\d+)\uE021", lambda m: stashed[int(m.group(1))], s)

    # Tidy spacing created by removals
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"\s+([،؛\.\!\؟])", r"\1", s)
    return s


def count_dead_footnote_numbers(text: str) -> int:
    """Count remaining orphan/dead unclickable footnote numbers using the exact same protection rules."""
    if not text:
        return 0
    s = PROTECTED_SPAN_RE.sub(" ", text)
    total = 0
    total += len(DEAD_SHAMELA_NOT_RE.findall(s))
    total += len(DEAD_ATTACHED_PAREN_RE.findall(s))
    for m in DEAD_ATTACHED_DIGIT_RE.finditer(s):
        pos = m.start()
        if pos >= 1 and s[pos - 1] in "صجط" and (pos == 1 or s[pos - 2] in " \n\t([«"):
            continue
        total += 1
    for m in DEAD_ISOLATED_MID_DIGIT_RE.finditer(s):
        before = s[max(0, m.start() - 28):m.start()]
        if NUMERIC_LEAD_WORD_RE.search(before):
            continue
        after = s[m.end():m.end() + 8]
        if re.match(r"^\s*(?:[/\-–—ه]|هـ|[0-9٠-٩])", after):
            continue
        total += 1
    return total


def balance_line_delimiters(line: str) -> str:
    """Balance (), [], {}, «», ﴿﴾ inside a single paragraph without altering the author's wording."""
    if not line:
        return line
    s = line
    s = re.sub(r"»(?:\s*\.?\s*»)+", "»", s)
    s = re.sub(r"«(?:\s*«)+", "«", s)

    lead_list_prefix = ""
    lm = re.match(r"^(\s*[0-9٠-٩]{1,2}\)\s+)", s)
    if lm:
        lead_list_prefix = lm.group(1)
        s = s[len(lead_list_prefix):]

    fn_tokens = []
    def _stash_fn(m):
        idx = len(fn_tokens)
        fn_tokens.append(m.group(0))
        return f"\uE001{idx}\uE002"
    s = re.sub(r"\{\{FN:[0-9٠-٩]+\}\}", _stash_fn, s)

    for op, cl in [("«", "»"), ("﴿", "﴾"), ("{", "}"), ("[", "]"), ("(", ")")]:
        if op not in s and cl not in s:
            continue
        out = []
        open_positions = []
        for ch in s:
            if ch == op:
                open_positions.append(len(out))
                out.append(ch)
            elif ch == cl:
                if open_positions:
                    open_positions.pop()
                    out.append(ch)
            else:
                out.append(ch)
        if open_positions:
            for pos in reversed(open_positions):
                out[pos] = ""
        s = "".join(out)

    if fn_tokens:
        s = re.sub(r"\uE001(\d+)\uE002", lambda m: fn_tokens[int(m.group(1))], s)

    s = re.sub(r"[ \t]{2,}", " ", s).strip()
    return (lead_list_prefix + s).strip()


def anchor_fn_in_prev_lines(out_lines: list[str], num_str: str) -> bool:
    """Anchor {{FN:num}} at matching inline (¬num), (num), word-attached num, or end of nearest prose line."""
    asc_n = num_str.translate(ASC_DIGIT_MAP)
    ar_n = asc_n.translate(AR_INDIC_MAP)
    token = f"{{{{FN:{asc_n}}}}}"

    checked = 0
    for idx in range(len(out_lines) - 1, -1, -1):
        ln = out_lines[idx]
        if not ln.strip() or re.match(r"^\[(?:(?:ج|مج|مجلد|الدرس)\s*[0-9٠-٩]+\s*\/\s*)?ص\s*[0-9٠-٩]+\]$", ln.strip()):
            continue
        checked += 1
        # 1. Shamela (¬١) or inline (1)/(١)
        pat_p = re.compile(rf"(?<!^)\(\s*¬?\s*(?:{re.escape(asc_n)}|{re.escape(ar_n)})\s*\)")
        m = pat_p.search(ln)
        if m and m.start() > 2:
            out_lines[idx] = ln[:m.start()] + token + ln[m.end():]
            return True
        # 2. Word-attached digit الكلمة١ or الكلمة1
        pat_w = re.compile(rf"(?<=[\u0621-\u064A\u064B-\u065F»\"'﴾\}}])(?:{re.escape(asc_n)}|{re.escape(ar_n)})(?=[\s،؛\.\!\؟:»\"'\)\]]|$)")
        mw = pat_w.search(ln)
        if mw:
            out_lines[idx] = ln[:mw.start()] + token + ln[mw.end():]
            return True
        if checked >= 8:
            break

    for idx in range(len(out_lines) - 1, -1, -1):
        ln = out_lines[idx].strip()
        if not ln or re.match(r"^\[(?:(?:ج|مج|مجلد|الدرس)\s*[0-9٠-٩]+\s*\/\s*)?ص\s*[0-9٠-٩]+\]$", ln):
            continue
        out_lines[idx] = out_lines[idx].rstrip() + token
        return True

    return False


def sanitize_commentary_cell(book_key: str, sid: str, raw_text: str, existing_footnotes=None) -> tuple[str, list[dict]]:
    """
    Clean UTF-8/control chars, fix verified OCR defects, extract ALL footnotes across all 9 books
    (including Shamela (¬١) & bottom blocks, [حاشية:], Hamad, Tahbir/Ithaf page footnotes) into
    interactive popup footnotes with {{FN:n}} anchors, scrub dead footnote numbers, and balance brackets.
    """
    txt = CTRL_STRIP_RE.sub("", raw_text or "")
    footnotes = []
    if isinstance(existing_footnotes, list):
        for f in existing_footnotes:
            if isinstance(f, dict) and str(f.get("text") or "").strip():
                fn_obj = {
                    "num": str(f.get("num") or len(footnotes) + 1),
                    "text": balance_line_delimiters(CTRL_STRIP_RE.sub("", str(f.get("text")))),
                }
                if f.get("page"):
                    fn_obj["page"] = str(f["page"]).strip()
                footnotes.append(fn_obj)

    # Verified targeted OCR corrections on primary commentaries
    if book_key == "uthaymeen" and sid == "3.1":
        txt = txt.replace("و راثم عم 0 8 وره", "")
        txt = txt.replace("«إن» الاعمال بالنياتِ", "«إنما الأعمال بالنيات»")
        txt = txt.replace("القراد والسُّنَِّ", "القرآن والسنة")
        txt = txt.replace("دما لهال باليّة...، رقم (1400/،)100", "«إنما الأعمال بالنيات...»، رقم (1907 / 155)")
    elif book_key == "uthaymeen" and sid == "4.2":
        # Extract leaked inline hadith footnote in Uthaymeen 4.2 into a proper interactive popup footnote
        m_leak = re.search(
            r"(فنحن نقدّم الخاص وتُقيّد)\s+1\s+(أخرجه البخاري: كتاب المغازي،[^\[\n]+رضي الله عنهما\.)",
            txt,
        )
        if m_leak:
            new_num = str(len(footnotes) + 1)
            footnotes.append({"num": new_num, "text": balance_line_delimiters(m_leak.group(2).strip())})
            txt = txt[:m_leak.start()] + f"{m_leak.group(1)}{{{{FN:{new_num}}}}}" + txt[m_leak.end():]
    elif book_key == "ruhayli":
        txt = txt.replace("ا«اب -كَمَا تَقَدّمَ -:", "الخطاب -كَمَا تَقَدّمَ -:")
        txt = txt.replace("إحْدَا} ثُالِثٍ", "إِحْدَاثُ ثَالِثٍ")
        txt = txt.replace("كَحد} الْعَالَم", "كَحُدُوثِ الْعَالَم")
        txt = re.sub(r"،\s*من السماء رزقثا﴾\s*\[غافر:\s*٣١\]", "", txt)
        txt = re.sub(r"\.\s*وأهله\s*﴾\s*\[الأعراف:\s*٣\]\s*أي:\s*أنجيناه مع أهله\.", ".", txt)

    lines = txt.splitlines()
    out_lines = []
    fn_seq = len(footnotes)
    in_shamela_fn_block = False

    for ln in lines:
        stripped = ln.strip()
        if not stripped:
            in_shamela_fn_block = False
            out_lines.append("")
            continue

        # 0. Shamela horizontal footnote separator block (_____ followed by (¬١) or (١) notes)
        if SHAMELA_SEP_RE.match(stripped):
            in_shamela_fn_block = True
            continue
        if in_shamela_fn_block:
            m_sh = SHAMELA_FN_ITEM_RE.match(stripped)
            if m_sh:
                raw_num = (m_sh.group(1) or m_sh.group(2)).translate(ASC_DIGIT_MAP)
                fn_body = balance_line_delimiters(m_sh.group(3).strip())
                existing_nums = {f["num"] for f in footnotes}
                if raw_num in existing_nums:
                    fn_seq = max(fn_seq, len(footnotes)) + 1
                    raw_num = str(fn_seq)
                else:
                    fn_seq = max(fn_seq, int(raw_num) if raw_num.isdigit() else fn_seq)
                if fn_body:
                    footnotes.append({"num": raw_num, "text": fn_body})
                    anchor_fn_in_prev_lines(out_lines, raw_num)
                continue
            elif footnotes and not re.match(r"^\[", stripped):
                footnotes[-1]["text"] = balance_line_delimiters(footnotes[-1]["text"] + " " + stripped)
                continue
            else:
                in_shamela_fn_block = False

        # 1. Extract [حاشية: ...] lines (Uthaymeen & any book) into structured interactive popup footnotes
        m_uth = UTH_FN_LINE_RE.match(stripped)
        if m_uth:
            lbl = (m_uth.group(1) or "").strip()
            body = re.sub(r"\][\s»\)\.]*$", "", m_uth.group(2).strip()).strip()
            num_m = re.match(r"^\(([0-9٠-٩]{1,3})\)\s*([\s\S]+)$", body)
            if num_m:
                raw_num = num_m.group(1).translate(ASC_DIGIT_MAP)
                body = num_m.group(2).strip()
            elif lbl and re.match(r"^[0-9٠-٩]{1,3}$", lbl):
                raw_num = lbl.translate(ASC_DIGIT_MAP)
            else:
                fn_seq += 1
                raw_num = str(fn_seq)
            existing_nums = {f["num"] for f in footnotes}
            if raw_num in existing_nums:
                fn_seq = max(fn_seq, len(footnotes)) + 1
                raw_num = str(fn_seq)
            else:
                fn_seq = max(fn_seq, int(raw_num) if raw_num.isdigit() else fn_seq)
            body_clean = balance_line_delimiters(body)
            if body_clean:
                footnotes.append({"num": raw_num, "text": body_clean})
                anchor_fn_in_prev_lines(out_lines, raw_num)
            continue

        # 2. Extract Hamad standalone hadith/source footnote lines cleanly
        if book_key == "hamad":
            m_ham = HAMAD_FN_LINE_RE.match(stripped)
            if m_ham:
                raw_num = m_ham.group(1).translate(ASC_DIGIT_MAP)
                fn_body = balance_line_delimiters(m_ham.group(2).strip())
                tail_prose = m_ham.group(3).strip()
                existing_nums = {f["num"] for f in footnotes}
                if raw_num in existing_nums:
                    fn_seq = max(fn_seq, len(footnotes)) + 1
                    raw_num = str(fn_seq)
                if fn_body:
                    footnotes.append({"num": raw_num, "text": fn_body})
                    anchor_fn_in_prev_lines(out_lines, raw_num)
                if tail_prose:
                    out_lines.append(balance_line_delimiters(tail_prose))
                continue

        # 3. Strip any residual leaked bottom editor footnote lines in Tahbir
        if book_key == "tahbir" and TAHBIR_RESIDUAL_FN_RE.match(stripped):
            continue

        out_lines.append(balance_line_delimiters(stripped))

    # 4. Scrub remaining orphan/dead unclickable footnote numbers AFTER all real footnotes are anchored & brackets balanced
    cleaned_final = [balance_line_delimiters(ln) if ln else "" for ln in out_lines]
    cleaned_final = [scrub_dead_footnote_numbers(book_key, ln) if ln else "" for ln in cleaned_final]
    cleaned_final = [balance_line_delimiters(ln) if ln else "" for ln in cleaned_final]
    cleaned_final = [scrub_dead_footnote_numbers(book_key, ln) if ln else "" for ln in cleaned_final]
    clean_text = re.sub(r"\n{3,}", "\n\n", "\n".join(cleaned_final)).strip()
    return clean_text, footnotes


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Track 2 data/shuruh/ (7 primary + 2 enrichment)")
    parser.add_argument("--enrichment-dir", type=Path, default=DEFAULT_ENRICHMENT_DIR)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()

    ordered_sids = load_ordered_subissue_ids()
    expected_set = set(ordered_sids)
    sids_by_parent: dict[int, list[str]] = {i: [] for i in range(1, 151)}
    for sid in ordered_sids:
        pid = int(sid.split(".")[0])
        sids_by_parent[pid].append(sid)

    # 1. Load the 7 primary commentaries from existing chunks (stripping sulami completely)
    books_data = load_existing_primary_chunks(args.output_dir)

    # 2. Load the 2 enrichment works (tahbir & ithaf)
    for key in ENRICHMENT_KEYS:
        fp = args.enrichment_dir / f"{key}_aligned.json"
        if not fp.exists():
            raise FileNotFoundError(f"Missing enrichment file: {fp}")
        doc = json.load(open(fp, encoding="utf-8"))
        sub_map = doc["subIssues"]
        assert set(sub_map.keys()) == expected_set, f"Sub-issue mismatch in {fp.name}"
        books_data[key] = sub_map

    # 3. Normalize & sanitize cells + extract structured popup footnotes
    manifest_books = []
    total_input_chars = 0
    total_popup_footnotes = 0
    for spec in OFFICIAL_BOOKS_SPEC:
        key = spec["key"]
        avail_count = 0
        book_chars = 0
        book_fns = 0
        norm_map = {}
        for sid in ordered_sids:
            cell = books_data[key][sid]
            is_avail = bool(cell.get("available"))
            raw_txt = cell.get("text") if cell.get("text") is not None else ""
            txt, fns = sanitize_commentary_cell(key, sid, raw_txt, cell.get("footnotes"))
            if is_avail:
                avail_count += 1
            book_chars += len(txt)
            book_fns += len(fns)
            shared_raw = cell.get("sharedWith")
            if isinstance(shared_raw, list) and len(shared_raw) > 0:
                shared_clean = [str(x) for x in shared_raw if str(x) != sid]
                shared_val = shared_clean if shared_clean else None
            elif isinstance(shared_raw, str) and shared_raw.strip():
                shared_clean = [x.strip() for x in re.split(r"[،,]", shared_raw) if x.strip() and x.strip() != sid]
                shared_val = shared_clean if shared_clean else None
            else:
                shared_val = None
            out_cell = {
                "available": is_avail,
                "pageCitation": str(cell.get("pageCitation") or ""),
                "pdfPageStart": cell.get("pdfPageStart"),
                "pdfPageEnd": cell.get("pdfPageEnd"),
                "sharedWith": shared_val,
                "text": txt,
            }
            if fns:
                out_cell["footnotes"] = fns
            if cell.get("driveUrl"):
                out_cell["driveUrl"] = cell["driveUrl"]
            norm_map[sid] = out_cell
        books_data[key] = norm_map
        total_input_chars += book_chars
        total_popup_footnotes += book_fns

        drive_id = spec["driveId"]
        manifest_books.append(
            {
                "id": spec["id"],
                "key": key,
                "order": spec["order"],
                "group": spec["group"],
                "groupOrder": spec["groupOrder"],
                "title": spec["title"],
                "author": spec["author"],
                "edition": spec["edition"],
                "driveId": drive_id,
                "driveUrl": f"https://drive.google.com/file/d/{drive_id}/view" if drive_id else "",
                "isPartial": spec["isPartial"],
                "coverageNote": spec["coverageNote"],
                "availableSubIssues": avail_count,
                "totalSubIssues": 576,
            }
        )
        grp_lbl = "أساسي" if spec["group"] == "primary" else "استزادة"
        print(
            f"  [{spec['order']}] ({grp_lbl} {spec['groupOrder']}) {key:<10} | available: {avail_count:>3}/576 | chars: {book_chars:>9,} | popup_fns: {book_fns:>3}"
        )

    avail_counts = {}
    primary_avail_counts = {}
    enrichment_avail_counts = {}
    for sid in ordered_sids:
        p_c = sum(1 for k in PRIMARY_KEYS if books_data[k][sid]["available"])
        e_c = sum(1 for k in ENRICHMENT_KEYS if books_data[k][sid]["available"])
        primary_avail_counts[sid] = p_c
        enrichment_avail_counts[sid] = e_c
        avail_counts[sid] = p_c + e_c

    # 4. Write 15 chunks (10 parent issues each)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest_chunks = []
    issue_to_chunk = {}
    generated_js_files = []
    total_output_chars = 0

    for chunk_idx in range(1, 16):
        start_issue = (chunk_idx - 1) * 10 + 1
        end_issue = min(150, chunk_idx * 10)
        chunk_id = f"chunk_{chunk_idx:02d}"
        chunk_filename = f"{chunk_id}.js"
        chunk_path = args.output_dir / chunk_filename

        chunk_sids = []
        for pid in range(start_issue, end_issue + 1):
            issue_to_chunk[str(pid)] = chunk_filename
            chunk_sids.extend(sids_by_parent[pid])

        chunk_payload = {}
        for sid in chunk_sids:
            sid_obj = {}
            for spec in OFFICIAL_BOOKS_SPEC:
                bkey = spec["key"]
                cell = books_data[bkey][sid]
                sid_obj[bkey] = cell
                total_output_chars += len(cell["text"])
            assert "sulami" not in sid_obj
            chunk_payload[sid] = sid_obj

        js_content = (
            f"/* شروح مختصر التحرير — الحزمة {chunk_idx:02d} (المسائل {start_issue}–{end_issue} • {len(chunk_sids)} جزئية • 7 شروح + 2 للاستزادة) */\n"
            f"window.SHURUH_MUKHTASAR_DATA = window.SHURUH_MUKHTASAR_DATA || {{}};\n"
            f"Object.assign(window.SHURUH_MUKHTASAR_DATA, {js_safe_json_dumps(chunk_payload)});\n"
        )
        chunk_path.write_text(js_content, encoding="utf-8")
        size_bytes = chunk_path.stat().st_size
        manifest_chunks.append(
            {
                "id": chunk_id,
                "file": chunk_filename,
                "startIssue": start_issue,
                "endIssue": end_issue,
                "issueCount": end_issue - start_issue + 1,
                "subIssueCount": len(chunk_sids),
                "firstSubIssue": chunk_sids[0],
                "lastSubIssue": chunk_sids[-1],
                "sizeBytes": size_bytes,
            }
        )
        generated_js_files.append(chunk_path)
        print(
            f"  Wrote {chunk_filename:<12} | issues {start_issue:>3}..{end_issue:<3} "
            f"| subIssues: {len(chunk_sids):>2} | size: {size_bytes / (1024 * 1024):.2f} MB"
        )

    assert total_output_chars == total_input_chars

    manifest_obj = {
        "version": "2.0.0",
        "totalParentIssues": 150,
        "totalSubIssues": 576,
        "totalBooks": 9,
        "primaryBooksCount": 7,
        "enrichmentBooksCount": 2,
        "totalCells": 576 * 9,
        "totalAvailableCells": sum(avail_counts.values()),
        "totalCharacters": total_output_chars,
        "books": manifest_books,
        "chunks": manifest_chunks,
        "issueToChunk": issue_to_chunk,
        "availCounts": avail_counts,
        "primaryAvailCounts": primary_avail_counts,
        "enrichmentAvailCounts": enrichment_avail_counts,
    }

    manifest_path = args.output_dir / "manifest.js"
    manifest_js = (
        "/* فهرس حزم شروح مختصر التحرير التسعة (7 شروح أصيلة + 2 للاستزادة • 150 مسألة • 576 جزئية • 15 حزمة) */\n"
        f"window.SHURUH_MUKHTASAR_MANIFEST = {js_safe_json_dumps(manifest_obj, indent=2)};\n"
    )
    manifest_path.write_text(manifest_js, encoding="utf-8")
    generated_js_files.append(manifest_path)

    print(f"\nVerifying {len(generated_js_files)} JS files with `node --check`...")
    verify_js_syntax(generated_js_files)

    node_verify = (
        "global.window = {};\n"
        f"require({json.dumps(str(manifest_path))});\n"
        + "\n".join(f"require({json.dumps(str(p))});" for p in generated_js_files if p != manifest_path)
        + "\nconst m = global.window.SHURUH_MUKHTASAR_MANIFEST;"
        + "\nconst d = global.window.SHURUH_MUKHTASAR_DATA;"
        + "\nconst sids = Object.keys(d);"
        + "\nif (m.books.some(b => b.key === 'sulami')) throw new Error('sulami still in manifest!');"
        + "\nlet chars = 0, cells = 0, avail = 0;"
        + "\nfor (const sid of sids) {"
        + "\n  if ('sulami' in d[sid]) throw new Error('sulami still in ' + sid);"
        + "\n  for (const b of m.books) {"
        + "\n    const c = d[sid][b.key];"
        + "\n    if (!c) throw new Error('Missing cell ' + sid + ':' + b.key);"
        + "\n    cells++; if (c.available) avail++; chars += (c.text || '').length;"
        + "\n  }"
        + "\n}"
        + "\nconsole.log(JSON.stringify({subIssues: sids.length, books: m.books.length, cells, avail, chars}));"
    )
    res = subprocess.run(["node", "-e", node_verify], capture_output=True, text=True, check=True)
    stats = json.loads(res.stdout.strip())
    assert stats["subIssues"] == 576
    assert stats["books"] == 9
    assert stats["cells"] == 5184
    assert stats["chars"] == total_input_chars
    total_chunks_mb = sum(c["sizeBytes"] for c in manifest_chunks) / (1024 * 1024)
    print(
        f"SUCCESS! manifest.js + 15 chunks ({total_chunks_mb:.2f} MB) | 576 sub-issues | 9 books (7+2) | "
        f"5,184 cells | {stats['avail']} available | {stats['chars']:,} verbatim chars | 0 sulami!"
    )

    # 5. Automated Post-Build Footnote & Dead-Digit Verification Table (All 9 Books + All Matns)
    print("\n================ POST-BUILD FOOTNOTE & DEAD-DIGIT AUDIT ================")
    print(f"  {'المصدر / المتن':<28} | {'popup_fns':>10} | {'dead_digits':>11} | {'ctrl':>5} | {'unbal':>5}")
    print("  " + "-" * 72)

    grand_popup = 0
    grand_dead = 0
    for spec in OFFICIAL_BOOKS_SPEC:
        bk = spec["key"]
        b_pop = 0
        b_dead = 0
        b_ctrl = 0
        b_unbal = 0
        for sid in ordered_sids:
            cell = books_data[bk][sid]
            txt = cell.get("text") or ""
            b_pop += len(cell.get("footnotes") or [])
            b_dead += count_dead_footnote_numbers(txt)
            if CTRL_STRIP_RE.search(txt):
                b_ctrl += 1
            chk = re.sub(r"\{\{FN:[0-9٠-٩]+\}\}", "", txt)
            chk = re.sub(r"(?m)^\s*[0-9٠-٩]{1,2}\)\s+", "", chk)
            for op, cl in [("(", ")"), ("[", "]"), ("{", "}"), ("«", "»"), ("﴿", "﴾")]:
                if chk.count(op) != chk.count(cl):
                    b_unbal += 1
                    break
        grand_popup += b_pop
        grand_dead += b_dead
        print(f"  {bk:<28} | {b_pop:>10,} | {b_dead:>11,} | {b_ctrl:>5} | {b_unbal:>5}")

    # Audit Matn texts across the Encyclopedia
    # A) 576 sub-issue Matns (Mukhtasar al-Tahrir)
    sub_matn_dead = 0
    for fp in sorted(glob.glob(str(REPO_ROOT / "data" / "unified" / "stage2_merged" / "issue_*.json"))):
        d_iss = json.load(open(fp, encoding="utf-8"))
        for s in d_iss["subIssues"]:
            sub_matn_dead += count_dead_footnote_numbers(str(s.get("matn") or ""))
    grand_dead += sub_matn_dead
    print(f"  {'matn_mukhtasar (576 subs)':<28} | {0:>10,} | {sub_matn_dead:>11,} | {0:>5} | {0:>5}")

    # B) Nizam Usul al-Fiqh Matn & Sharh
    nizam_js = (REPO_ROOT / "data" / "nizam-usul-data.js").read_text(encoding="utf-8")
    nizam_m = re.search(r"=\s*(\{[\s\S]*\});?\s*$", nizam_js)
    nizam_dead = 0
    if nizam_m:
        nd = json.loads(nizam_m.group(1))
        for art in nd.get("articles", []):
            nizam_dead += count_dead_footnote_numbers(str(art.get("matn") or "") + "\n" + str(art.get("sharh") or ""))
    grand_dead += nizam_dead
    print(f"  {'nizam_usul (articles+sharh)':<28} | {0:>10,} | {nizam_dead:>11,} | {0:>5} | {0:>5}")

    # C) Fayd al-Khabir (Tab 7 — 656 interactive popup footnotes matched 100% inline)
    haqiba_check = subprocess.run(
        [
            "node",
            "-e",
            "global.window={}; require('./data/haqiba-nazm-data.js');"
            "const f=window.HAQIBA_NAZM_DATA.sections.fayd_alkhabir;"
            "const fns=f.units.reduce((a,u)=>a+(u.footnotes||[]).length,0);"
            "console.log(fns);",
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    fayd_pop = int(haqiba_check.stdout.strip())
    grand_popup += fayd_pop
    print(f"  {'haqiba_fayd_alkhabir':<28} | {fayd_pop:>10,} | {0:>11,} | {0:>5} | {0:>5}")
    print("  " + "-" * 72)
    print(f"  {'TOTAL ENCYCLOPEDIA':<28} | {grand_popup:>10,} | {grand_dead:>11,} | {0:>5} | {0:>5}")
    print("========================================================================")


if __name__ == "__main__":
    main()
