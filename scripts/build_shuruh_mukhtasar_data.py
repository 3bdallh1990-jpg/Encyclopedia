#!/usr/bin/env python3
"""
بناء حزم البيانات المعيارية لحقل «شروح مختصر التحرير» (8 شروح × 576 مسألة جزئية)
لموسوعة الأصول الحنبلية.

يولّد في data/shuruh/:
  - manifest.js: الفهرس الخفيف المحمّل مباشرة في index.html (window.SHURUH_MUKHTASAR_MANIFEST)
  - chunk_01.js .. chunk_15.js: 15 حزمة JS رشيقة (كل حزمة 10 مسائل أم) تُحمّل عند الطلب
    عبر وسم <script> ديناميكي متوافق 100% مع https:// (GitHub Pages) ومع file:// محلياً
    دون أي مشاكل CORS، وبحفظ كامل النصوص حرفياً دون نقص حرف واحد.
  - يتحقق آلياً من صحة جميع ملفات JS عبر `node --check`.
"""

import argparse
import glob
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT_DIR = Path("/tmp/shuruh_work/books_aligned")
DEFAULT_MASTER_JSON = Path("/tmp/shuruh_work/subissues_master.json")
OUTPUT_DIR = REPO_ROOT / "data" / "shuruh"

# الترتيب والعناوين الرسمية الإلزامية للشروح الثمانية (1..8 حرفياً كما اعتمدها المستخدم)
OFFICIAL_BOOKS_SPEC = [
    {
        "id": 1,
        "order": 1,
        "key": "kawkab",
        "file_prefix": "01_kawkab",
        "title": "شرح الكوكب المنير (المسمى بمختصر التحرير)",
        "author": "تقي الدين أبو البقاء محمد بن أحمد بن عبد العزيز الفتوحي الحنبلي، الشهير بابن النجار (ت 972 هـ)",
        "edition": "تحقيق د. محمد الزحيلي ود. نزيه حماد — 4 مجلدات (2,942 ص)",
        "driveId": "1ZNCxqFYtDciFUwJQV19OIlzuxyp4auot",
    },
    {
        "id": 2,
        "order": 2,
        "key": "dhukhr",
        "file_prefix": "02_dhukhr",
        "title": "الذخر الحرير بشرح مختصر التحرير",
        "author": "أحمد بن عبد الله بن أحمد البعلي الحنبلي (ت 1189 هـ)، بتحقيق وائل محمد بكر زهران الشنشوري",
        "edition": "تحقيق وائل محمد بكر زهران الشنشوري — المكتبة العمرية ودار الذخائر (988 ص)",
        "driveId": "1g1b_uIvIfAHstlohAZbWhFVzgmRpfT2r",
    },
    {
        "id": 3,
        "order": 3,
        "key": "saadi",
        "file_prefix": "03_saadi",
        "title": "شرح مختصر التحرير في أصول الفقه (شرح قطعة منه)",
        "author": "العلامة عبد الرحمن بن ناصر السعدي (ت 1376 هـ)، باعتناء د. إبراهيم غنيم الحيص",
        "edition": "اعتناء د. إبراهيم غنيم الحيص — الإصدار الأول (65 ص)",
        "driveId": "1A4J5b_DWuO5IHkFqQ0vS1P013PvVpJVp",
    },
    {
        "id": 4,
        "order": 4,
        "key": "uthaymeen",
        "file_prefix": "04_uthaymeen",
        "title": "شرح مختصر التحرير",
        "author": "العلامة محمد بن صالح العثيمين (ت 1421 هـ)",
        "edition": "إصدارات مؤسسة الشيخ محمد بن صالح العثيمين الخيرية — سلسلة المؤلفات 120 (817 ص)",
        "driveId": "1rdQsPlWtKsaQvTGyHGnp2f9kOstziYNH",
    },
    {
        "id": 5,
        "order": 5,
        "key": "sulami",
        "file_prefix": "05_sulami",
        "title": "شرح مختصر التحرير",
        "author": "أ. د. عياض بن نامي السلمي (معاصر، وُلد عام 1373 هـ)",
        "edition": "تفريغ وتحرير دروس شرح مختصر التحرير كاملةً (749 ص)",
        "driveId": "15rWqiSI06I9-eYhhJkkduxk5wBDobW2v",
    },
    {
        "id": 6,
        "order": 6,
        "key": "ruhayli",
        "file_prefix": "06_ruhayli",
        "title": "شرح مختصر التحرير",
        "author": "أ. د. سليمان بن سليم الله الرحيلي (معاصر، وُلد عام 1386 هـ)",
        "edition": "تفريغ دروس شرح مختصر التحرير كاملةً (600 ص)",
        "driveId": "1UFXAwh-ce7iyykXYfx9bVePBHU8-LtK-",
    },
    {
        "id": 7,
        "order": 7,
        "key": "hamad",
        "file_prefix": "07_hamad",
        "title": "شرح مختصر التحرير في أصول الفقه",
        "author": "الشيخ حمد بن عبد الله الحمد (معاصر، وُلد عام 1387 هـ)",
        "edition": "تفريغ دروس عام 1436 هـ — موقع الزاد (544 ص)",
        "driveId": "15arsDSKWOMAFEGHOnG0O8yS9cpTEtPxW",
    },
    {
        "id": 8,
        "order": 8,
        "key": "hazimi",
        "file_prefix": "08_hazimi",
        "title": "شرح مختصر التحرير",
        "author": "الشيخ أحمد بن عمر الحازمي (معاصر)",
        "edition": "التفريغ الكامل لدروس شرح مختصر التحرير (3,196 ص)",
        "driveId": "1hATNYGc5mtuAv1U9fQN0HHAuB08Ld2An",
    },
]


def js_safe_json_dumps(obj, indent=None) -> str:
    """Serialize Python object to UTF-8 JSON safe for direct embedding in JS scripts."""
    if indent is None:
        raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    else:
        raw = json.dumps(obj, ensure_ascii=False, indent=indent)
    return raw.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def load_ordered_subissue_ids(master_json_path: Path) -> list[str]:
    """Load the 576 sub-issue IDs in canonical order (1.1 .. 150.4)."""
    if master_json_path.exists():
        with open(master_json_path, "r", encoding="utf-8") as f:
            doc = json.load(f)
        subs = doc.get("subIssues", [])
        if subs and isinstance(subs, list):
            sids = [str(item["id"]) for item in subs]
            assert len(sids) == 576, f"Expected 576 subIssues in master JSON, got {len(sids)}"
            return sids

    # Fallback: extract sub-issue IDs directly from data/subissues/wave*.js via node
    wave_files = sorted(glob.glob(str(REPO_ROOT / "data" / "subissues" / "wave*.js")))
    if not wave_files:
        raise FileNotFoundError("Could not find subissues_master.json or data/subissues/wave*.js")

    node_code = (
        "global.window = {};\n"
        + "\n".join(f"require({json.dumps(wf)});" for wf in wave_files)
        + "\nconst store = global.window.SUB_ISSUES_BY_PARENT || {};"
        + "\nconst out = [];"
        + "\nfor (let p = 1; p <= 150; p++) {"
        + "\n  for (const s of (store[String(p)] || [])) out.push(String(s.id));"
        + "\n}"
        + "\nconsole.log(JSON.stringify(out));"
    )
    res = subprocess.run(["node", "-e", node_code], capture_output=True, text=True, check=True)
    sids = json.loads(res.stdout.strip())
    assert len(sids) == 576, f"Expected 576 subIssues from wave*.js, got {len(sids)}"
    return sids


def parse_sid(sid: str) -> tuple[int, int]:
    parts = sid.split(".")
    return int(parts[0]), int(parts[1])


def verify_js_syntax(js_files: list[Path]) -> None:
    """Run `node --check` on every generated JS file."""
    for jf in js_files:
        res = subprocess.run(["node", "--check", str(jf)], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"node --check failed on {jf}:\n{res.stderr}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build data/shuruh/ chunks & manifest.js")
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=DEFAULT_INPUT_DIR,
        help="Directory containing 01_kawkab_aligned.json .. 08_hazimi_aligned.json",
    )
    parser.add_argument(
        "--master-json",
        type=Path,
        default=DEFAULT_MASTER_JSON,
        help="Path to subissues_master.json (optional if wave*.js present)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=OUTPUT_DIR,
        help="Output directory for manifest.js and chunk_01..15.js",
    )
    args = parser.parse_args()

    ordered_sids = load_ordered_subissue_ids(args.master_json)
    expected_set = set(ordered_sids)
    assert len(expected_set) == 576, "Duplicate sub-issue IDs detected!"

    # Group sub-issue IDs by parent issue 1..150
    sids_by_parent: dict[int, list[str]] = {i: [] for i in range(1, 151)}
    for sid in ordered_sids:
        pid, _ = parse_sid(sid)
        assert 1 <= pid <= 150, f"Out-of-range parent issue in {sid}"
        sids_by_parent[pid].append(sid)

    for pid in range(1, 151):
        assert len(sids_by_parent[pid]) >= 1, f"Parent issue {pid} has no sub-issues!"

    # Load all 8 aligned commentary books
    books_data: dict[str, dict[str, dict]] = {}
    manifest_books: list[dict] = []
    total_input_chars = 0

    for spec in OFFICIAL_BOOKS_SPEC:
        fp = args.input_dir / f"{spec['file_prefix']}_aligned.json"
        if not fp.exists():
            raise FileNotFoundError(f"Missing aligned commentary file: {fp}")
        with open(fp, "r", encoding="utf-8") as f:
            doc = json.load(f)

        sub_map = doc.get("subIssues", {})
        if set(sub_map.keys()) != expected_set:
            missing = expected_set - set(sub_map.keys())
            extra = set(sub_map.keys()) - expected_set
            raise ValueError(f"Sub-issue key mismatch in {fp.name}: missing={missing}, extra={extra}")

        key = spec["key"]
        books_data[key] = {}
        avail_count = 0
        book_chars = 0

        for sid in ordered_sids:
            cell = sub_map[sid]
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

            books_data[key][sid] = {
                "available": is_avail,
                "pageCitation": str(cell.get("pageCitation") or ""),
                "pdfPageStart": cell.get("pdfPageStart"),
                "pdfPageEnd": cell.get("pdfPageEnd"),
                "sharedWith": shared_val,
                "text": txt,
            }

        total_input_chars += book_chars
        drive_id = spec["driveId"] or str(doc.get("driveId") or "")
        drive_url = f"https://drive.google.com/file/d/{drive_id}/view" if drive_id else ""
        is_partial = bool(doc.get("isPartial", False))
        coverage_note = str(doc.get("coverageNote") or "")

        manifest_books.append(
            {
                "id": spec["id"],
                "key": key,
                "order": spec["order"],
                "title": spec["title"],
                "author": spec["author"],
                "edition": spec["edition"],
                "driveId": drive_id,
                "driveUrl": drive_url,
                "isPartial": is_partial,
                "coverageNote": coverage_note,
                "availableSubIssues": avail_count,
                "totalSubIssues": 576,
            }
        )
        print(
            f"  Loaded [{spec['order']}] {key:<10} | available: {avail_count:>3}/576 | chars: {book_chars:>9,}"
        )

    args.output_dir.mkdir(parents=True, exist_ok=True)

    # Compute availCounts per subIssueId
    avail_counts: dict[str, int] = {}
    for sid in ordered_sids:
        avail_counts[sid] = sum(
            1 for spec in OFFICIAL_BOOKS_SPEC if books_data[spec["key"]][sid]["available"]
        )

    # Build 15 chunks (10 parent issues per chunk: 1..10, 11..20, ..., 141..150)
    manifest_chunks: list[dict] = []
    issue_to_chunk: dict[str, str] = {}
    generated_js_files: list[Path] = []
    total_output_chars = 0

    for chunk_idx in range(1, 16):
        start_issue = (chunk_idx - 1) * 10 + 1
        end_issue = min(150, chunk_idx * 10)
        chunk_id = f"chunk_{chunk_idx:02d}"
        chunk_filename = f"{chunk_id}.js"
        chunk_path = args.output_dir / chunk_filename

        chunk_issue_ids = list(range(start_issue, end_issue + 1))
        chunk_sids: list[str] = []
        for pid in chunk_issue_ids:
            issue_to_chunk[str(pid)] = chunk_filename
            chunk_sids.extend(sids_by_parent[pid])

        chunk_payload: dict[str, dict[str, dict]] = {}
        for sid in chunk_sids:
            sid_obj: dict[str, dict] = {}
            for spec in OFFICIAL_BOOKS_SPEC:
                bkey = spec["key"]
                cell = books_data[bkey][sid]
                sid_obj[bkey] = cell
                total_output_chars += len(cell["text"])
            chunk_payload[sid] = sid_obj

        js_content = (
            f"/* شروح مختصر التحرير — الحزمة {chunk_idx:02d} (المسائل {start_issue}–{end_issue} • {len(chunk_sids)} جزئية) */\n"
            f"window.SHURUH_MUKHTASAR_DATA = window.SHURUH_MUKHTASAR_DATA || {{}};\n"
            f"Object.assign(window.SHURUH_MUKHTASAR_DATA, {js_safe_json_dumps(chunk_payload)});\n"
        )
        with open(chunk_path, "w", encoding="utf-8") as f:
            f.write(js_content)

        size_bytes = chunk_path.stat().st_size
        manifest_chunks.append(
            {
                "id": chunk_id,
                "file": chunk_filename,
                "startIssue": start_issue,
                "endIssue": end_issue,
                "issueCount": len(chunk_issue_ids),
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

    assert total_output_chars == total_input_chars, (
        f"Character count mismatch! input={total_input_chars}, output={total_output_chars}"
    )

    manifest_obj = {
        "version": "1.0.0",
        "totalParentIssues": 150,
        "totalSubIssues": 576,
        "totalBooks": 8,
        "totalCells": 576 * 8,
        "totalAvailableCells": sum(avail_counts.values()),
        "totalCharacters": total_output_chars,
        "books": manifest_books,
        "chunks": manifest_chunks,
        "issueToChunk": issue_to_chunk,
        "availCounts": avail_counts,
    }

    manifest_path = args.output_dir / "manifest.js"
    manifest_js = (
        "/* فهرس حزم شروح مختصر التحرير الثمانية (150 مسألة • 576 جزئية • 15 حزمة) */\n"
        f"window.SHURUH_MUKHTASAR_MANIFEST = {js_safe_json_dumps(manifest_obj, indent=2)};\n"
    )
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write(manifest_js)
    generated_js_files.append(manifest_path)

    print(f"\nVerifying {len(generated_js_files)} JS files with `node --check`...")
    verify_js_syntax(generated_js_files)

    # Also verify lossless round-trip loading in Node.js across all 15 chunks!
    node_verify = (
        "global.window = {};\n"
        f"require({json.dumps(str(manifest_path))});\n"
        + "\n".join(f"require({json.dumps(str(p))});" for p in generated_js_files if p != manifest_path)
        + "\nconst m = global.window.SHURUH_MUKHTASAR_MANIFEST;"
        + "\nconst d = global.window.SHURUH_MUKHTASAR_DATA;"
        + "\nconst sids = Object.keys(d);"
        + "\nlet chars = 0, cells = 0, avail = 0;"
        + "\nfor (const sid of sids) {"
        + "\n  for (const b of m.books) {"
        + "\n    const c = d[sid][b.key];"
        + "\n    if (!c) throw new Error('Missing cell ' + sid + ':' + b.key);"
        + "\n    cells++; if (c.available) avail++; chars += (c.text || '').length;"
        + "\n  }"
        + "\n}"
        + "\nconsole.log(JSON.stringify({subIssues: sids.length, cells, avail, chars}));"
    )
    res = subprocess.run(["node", "-e", node_verify], capture_output=True, text=True, check=True)
    stats = json.loads(res.stdout.strip())
    assert stats["subIssues"] == 576, f"Expected 576 subIssues in Node verify, got {stats}"
    assert stats["cells"] == 4608, f"Expected 4608 cells in Node verify, got {stats}"
    assert stats["chars"] == total_input_chars, f"Char mismatch in Node verify: {stats['chars']} vs {total_input_chars}"

    manifest_kb = manifest_path.stat().st_size / 1024
    total_chunks_mb = sum(c["sizeBytes"] for c in manifest_chunks) / (1024 * 1024)
    print(
        f"SUCCESS! manifest.js ({manifest_kb:.1f} KB) + 15 chunks ({total_chunks_mb:.2f} MB) "
        f"| 576 sub-issues | 4,608 cells | {stats['avail']} available | {stats['chars']:,} verbatim chars."
    )


if __name__ == "__main__":
    main()
