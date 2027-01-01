#!/usr/bin/env python3
"""
Sync & validate `data/mutairi_810/section_intros.json` into:
  - `data/mutairi_810/books_manifest.json`
  - `data/mutairi_810/bundles/manifest.js`

Enforces the pedagogical rules strictly:
  1. Linguistic & terminological definition of «الفصل» appears ONLY at chapter 1.02
     (فصل في الدليل وما يتعلق به — first فصل in the book).
  2. Linguistic & terminological definition of «الباب» appears ONLY at chapter 4.02
     (باب في الدليل الأول القرآن — first باب in the book).
  3. Zero repetition of «الباب» or «الفصل» definitions anywhere else.
  4. Every one of the 12 books and 105 chapters carries 1–2 authentic thematic
     introduction paragraphs before its issues.
"""

from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MUTAIRI_DIR = ROOT / "data" / "mutairi_810"
INTROS_PATH = MUTAIRI_DIR / "section_intros.json"
MANIFEST_JSON_PATH = MUTAIRI_DIR / "books_manifest.json"
MANIFEST_JS_PATH = MUTAIRI_DIR / "bundles" / "manifest.js"

CLICHE_RE = re.compile(
    r"في عالم|من الجدير بالذكر|تجدر الإشارة|في الختام|بشكل شامل|في إطار|يعكس هذا|مما يبرز"
)
REPEAT_DEF_RE = re.compile(
    r"الباب\s*لغة|الفصل\s*لغة|باب\s*لغة|فصل\s*لغة|الحجز بين الشيئين|الفرجة في الساتر|اصطلاح المصن"
)
BAD_PUNCT_RE = re.compile(r"،؛|؛،|،\.|\.\،|،،|؛؛|(?<!\.)\.\.(?!\.)")


def validate_section_intros(manifest: dict, intros: dict) -> list[str]:
    errors: list[str] = []
    books_map = intros.get("books") or {}
    chapters_map = intros.get("chapters") or {}

    if len(books_map) != len(manifest.get("books", [])):
        errors.append(
            f"Book count mismatch: section_intros={len(books_map)}, manifest={len(manifest.get('books', []))}"
        )

    def check_prose(label: str, text: str, allow_def: bool = False) -> None:
        if not text or not text.strip():
            errors.append(f"{label}: empty text")
            return
        if text.count("«") != text.count("»"):
            errors.append(f"{label}: unbalanced «»")
        if text.count("﴿") != text.count("﴾"):
            errors.append(f"{label}: unbalanced ﴿﴾")
        if text.count("(") != text.count(")"):
            errors.append(f"{label}: unbalanced ()")
        if m := CLICHE_RE.search(text):
            errors.append(f"{label}: forbidden cliché '{m.group(0)}'")
        if m := BAD_PUNCT_RE.search(text):
            errors.append(f"{label}: malformed punctuation '{m.group(0)}'")
        if not allow_def and (m := REPEAT_DEF_RE.search(text)):
            errors.append(f"{label}: repeated bab/fasl definition '{m.group(0)}'")

    td_found: list[tuple[str, str]] = []
    expected_chapters = 0

    for b in manifest.get("books", []):
        bi = str(b["book_index"])
        b_intro = books_map.get(bi)
        if not b_intro:
            errors.append(f"Book {bi}: missing in section_intros.json")
            continue
        if b_intro.get("book_or_bab") != b["book_or_bab"]:
            errors.append(f"Book {bi}: title mismatch")
        b_paras = b_intro.get("paragraphs") or []
        if not (1 <= len(b_paras) <= 2):
            errors.append(f"Book {bi}: expected 1-2 paragraphs, got {len(b_paras)}")
        for pi, p in enumerate(b_paras, 1):
            check_prose(f"Book {bi} p{pi}", p, allow_def=False)

        for ci, ch in enumerate(b.get("chapters", []), 1):
            expected_chapters += 1
            ck = f"{b['book_index']}.{ci:02d}"
            c_intro = chapters_map.get(ck)
            if not c_intro:
                errors.append(f"Chapter {ck}: missing in section_intros.json")
                continue
            if c_intro.get("chapter_or_fasl") != ch["chapter_or_fasl"]:
                errors.append(f"Chapter {ck}: title mismatch")
            if (
                c_intro.get("start_issue") != ch["start_issue"]
                or c_intro.get("end_issue") != ch["end_issue"]
            ):
                errors.append(f"Chapter {ck}: issue range mismatch")
            c_paras = c_intro.get("paragraphs") or []
            if not (1 <= len(c_paras) <= 2):
                errors.append(f"Chapter {ck}: expected 1-2 paragraphs, got {len(c_paras)}")
            td = c_intro.get("term_definition")
            if td is not None:
                td_found.append((ck, str(td.get("term") or "")))
                check_prose(f"Chapter {ck} term_definition", str(td.get("text") or ""), allow_def=True)
            for pi, p in enumerate(c_paras, 1):
                check_prose(f"Chapter {ck} p{pi}", p, allow_def=False)

    if len(chapters_map) != expected_chapters:
        errors.append(
            f"Chapter count mismatch: section_intros={len(chapters_map)}, manifest={expected_chapters}"
        )

    if td_found != [("2.01", "الفصل"), ("5.02", "الباب")]:
        errors.append(
            f"Term definition uniqueness violated! Expected [('2.01', 'الفصل'), ('5.02', 'الباب')], got {td_found}"
        )

    return errors


def merge_intros_into_manifest(manifest: dict, intros: dict) -> dict:
    books_map = intros["books"]
    chapters_map = intros["chapters"]
    manifest["has_section_intros"] = True
    manifest["section_intros_methodology"] = intros.get("methodology", {})

    for b in manifest["books"]:
        bi = str(b["book_index"])
        b_intro = books_map[bi]
        b["section_intro"] = {
            "paragraphs": list(b_intro["paragraphs"]),
        }
        for ci, ch in enumerate(b["chapters"], 1):
            ck = f"{b['book_index']}.{ci:02d}"
            c_intro = chapters_map[ck]
            ch["chapter_key"] = ck
            ch["section_intro"] = {
                "term_definition": c_intro.get("term_definition"),
                "paragraphs": list(c_intro["paragraphs"]),
            }
    return manifest


def main() -> int:
    manifest = json.loads(MANIFEST_JSON_PATH.read_text(encoding="utf-8"))
    intros = json.loads(INTROS_PATH.read_text(encoding="utf-8"))

    errors = validate_section_intros(manifest, intros)
    if errors:
        print("VALIDATION FAILED:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    merged = merge_intros_into_manifest(manifest, intros)

    MANIFEST_JSON_PATH.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    MANIFEST_JS_PATH.write_text(
        "/* فهرس الشرح الموحد المعتمد — التسلسل الكامل [1]–[810] + مقدمة المتن وخاتمة الكتاب + تمهيدات الأبواب والفصول */\n"
        "window.MUTAIRI_810_MANIFEST = "
        + json.dumps(merged, ensure_ascii=False, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )

    print(
        f"✓ Synced {len(merged['books'])} book intros + {merged['total_chapters']} chapter intros (term_definition strictly at 2.01 & 5.02) "
        f"into {MANIFEST_JSON_PATH.name} and bundles/{MANIFEST_JS_PATH.name}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
