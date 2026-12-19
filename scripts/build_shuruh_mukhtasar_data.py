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

    # 3. Normalize cells & build manifest book metadata
    manifest_books = []
    total_input_chars = 0
    for spec in OFFICIAL_BOOKS_SPEC:
        key = spec["key"]
        avail_count = 0
        book_chars = 0
        norm_map = {}
        for sid in ordered_sids:
            cell = books_data[key][sid]
            is_avail = bool(cell.get("available"))
            txt = cell.get("text") if cell.get("text") is not None else ""
            if is_avail:
                avail_count += 1
            book_chars += len(txt)
            shared_raw = cell.get("sharedWith")
            if isinstance(shared_raw, list) and len(shared_raw) > 0:
                shared_clean = [str(x) for x in shared_raw if str(x) != sid]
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
            if cell.get("driveUrl"):
                out_cell["driveUrl"] = cell["driveUrl"]
            norm_map[sid] = out_cell
        books_data[key] = norm_map
        total_input_chars += book_chars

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
            f"  [{spec['order']}] ({grp_lbl} {spec['groupOrder']}) {key:<10} | available: {avail_count:>3}/576 | chars: {book_chars:>9,}"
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


if __name__ == "__main__":
    main()
