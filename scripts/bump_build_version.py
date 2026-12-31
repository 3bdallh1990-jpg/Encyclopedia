#!/usr/bin/env python3
"""
أداة تحديث رقم الإصدار المركزي (APP_BUILD_VERSION) وكسر الذاكرة المؤقتة تلقائياً
لموسوعة الأصول الحنبلية.

الاستخدام:
  python3 scripts/bump_build_version.py              # يولّد إصداراً تلقائياً بتاريخ ووقت UTC
  python3 scripts/bump_build_version.py 20261218.2   # يضبط إصداراً محدداً يدوياً

يحدّث هذا السكربت:
  1. المتغير المركزي `window.APP_BUILD_VERSION = '...'` في index.html
  2. جميع معاملات `?v=...` الملحقة بملفات JS الثابتة وبطاقة المعاينة في index.html
  (أما الحزم الديناميكية في data/subissues/ و data/shuruh/ و nizam و haqiba
   فتقرأ window.APP_BUILD_VERSION تلقائياً عند التحميل).
"""

import argparse
import datetime
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INDEX_HTML = REPO_ROOT / "index.html"
SW_JS = REPO_ROOT / "sw.js"


def generate_version() -> str:
    now = datetime.datetime.now(datetime.timezone.utc)
    return now.strftime("%Y%m%d.%H%M")


def bump_version(new_version: str, dry_run: bool = False) -> None:
    if not INDEX_HTML.exists():
        print(f"ERROR: {INDEX_HTML} not found", file=sys.stderr)
        sys.exit(1)

    content = INDEX_HTML.read_text(encoding="utf-8")

    # 1. Update window.APP_BUILD_VERSION = '...';
    ver_re = re.compile(r"(window\.APP_BUILD_VERSION\s*=\s*['\"])([^'\"]+)(['\"])")
    m = ver_re.search(content)
    if not m:
        print("ERROR: window.APP_BUILD_VERSION not found in index.html", file=sys.stderr)
        sys.exit(1)

    old_version = m.group(2)
    updated, count_var = ver_re.subn(rf"\g<1>{new_version}\g<3>", content, count=1)

    # 2. Update all local script/asset ?v=... query parameters referencing the build version
    query_re = re.compile(r"(\.(?:js|css|jpg|png|svg|webp|ico|pdf)\?v=)([A-Za-z0-9._-]+)")
    updated, count_qs = query_re.subn(rf"\g<1>{new_version}", updated)

    # 3. Sync CACHE_NAME in sw.js with the same build version
    sw_updated = None
    old_cache = None
    new_cache = f"encyclopedia-v{new_version}"
    if SW_JS.exists():
        sw_content = SW_JS.read_text(encoding="utf-8")
        cache_re = re.compile(r"(const\s+CACHE_NAME\s*=\s*['\"])([^'\"]+)(['\"])")
        cm = cache_re.search(sw_content)
        if cm:
            old_cache = cm.group(2)
            sw_updated, _ = cache_re.subn(rf"\g<1>{new_cache}\g<3>", sw_content, count=1)

    if dry_run:
        print(
            f"[dry-run] {old_version} -> {new_version} "
            f"(var updates: {count_var}, query updates: {count_qs}, sw.js: {old_cache} -> {new_cache})"
        )
        return

    INDEX_HTML.write_text(updated, encoding="utf-8")
    if sw_updated is not None:
        SW_JS.write_text(sw_updated, encoding="utf-8")
        print(f"Updated sw.js CACHE_NAME: {old_cache} -> {new_cache}")
    print(f"Updated APP_BUILD_VERSION: {old_version} -> {new_version} ({count_qs} asset URLs updated in index.html)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Bump APP_BUILD_VERSION and cache-busting query strings in index.html")
    parser.add_argument("version", nargs="?", default=None, help="Explicit version string (default: UTC YYYYMMDD.HHMM)")
    parser.add_argument("--dry-run", action="store_true", help="Show changes without writing index.html")
    args = parser.parse_args()

    ver = args.version or generate_version()
    bump_version(ver, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
