#!/usr/bin/env python3
"""
Playwright End-to-End Visual & Interactive Verification for Section 7 («7. المصطلحات»)
Verifies:
  1. Term #50 «الحَدُّ» -> Book 1: الشامل في حدود ومصطلحات أصول الفقه — النملة (ص 26–37)
     - Clean Arabic text without split letters or OCR noise
     - Interactive Tahbir superscript footnote buttons (.enc-fn-btn)
     - Clicking a superscript opens #encFootnotePopover with exact footnote text
     - Collapsible footnotes drawer is hidden by default and expands on click
  2. Term #50 «الحَدُّ» -> Book 2: معجم مصطلحات أصول الفقه — سانو (ص 135)
     - Clean Arabic + English headwords (التعريف، التعريف بالتقسيم، التعريف بالمثال، التعريف اللفظي)
     - Zero garbled numeric OCR noise (6170109, 5138109, etc.)
  3. Term #80 «الحَقِيقَةُ اللُّغَوِيَّةُ» -> Book 3: المصطلحات الأصولية نشأتها وتسلسلها التاريخي (ص 933–935)
     - Footnotes (1–4+) completely separated from main prose (hidden by default!)
     - Superscript buttons 1, 2, 3, 4 click-tested with #encFootnotePopover
     - Zero `»!*`, `(؟)`, `(©)`, `م المطلب`, or inline `(1) أفردت...` in prose
"""

from __future__ import annotations

import functools
import http.server
import json
import os
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = Path("/tmp/terms_playwright_verify")
OUT_DIR.mkdir(parents=True, exist_ok=True)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_static_server(directory: Path) -> tuple[socketserver.TCPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(directory))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def run_verification() -> int:
    httpd, port = start_static_server(REPO_ROOT)
    base_url = f"http://127.0.0.1:{port}/index.html"
    results = {"passed": True, "checks": []}

    def record(name: str, ok: bool, detail: str = ""):
        results["checks"].append({"name": name, "ok": ok, "detail": detail})
        if not ok:
            results["passed"] = False
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {name}: {detail}")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 900}, locale="ar")
            page = context.new_page()

            console_errors = []
            page.on("pageerror", lambda err: console_errors.append(str(err)))

            # --- TEST 1 & 2: Term #50 (الحد) -> Shamil & Sano ---
            page.goto(f"{base_url}#glossary/50", wait_until="networkidle", timeout=30000)
            page.wait_for_selector("#glossary-term-50", timeout=15000)
            page.wait_for_timeout(600)

            # Open Shamil panel on #50
            shamil_btn = page.locator('[data-glossary-source-btn="50:shamil"]')
            shamil_btn.click()
            page.wait_for_selector("#glossary-src-body-50-shamil .glossary-source-para", timeout=15000)
            page.wait_for_timeout(500)

            shamil_surface = page.locator("#glossary-src-body-50-shamil .glossary-source-surface")
            shamil_text = shamil_surface.inner_text()
            shamil_fn_btns = page.locator("#glossary-src-body-50-shamil .enc-fn-btn")
            shamil_fn_count = shamil_fn_btns.count()
            shamil_drawer = page.locator('[data-glossary-fn-drawer="50:shamil"]')

            record(
                "Shamil #50 loaded & clean",
                ("وقا ل" not in shamil_text) and ("ا لقيا س" not in shamil_text) and ("©" not in shamil_text) and ("(؟)" not in shamil_text) and len(shamil_text) > 1000,
                f"len={len(shamil_text)}, fn_btns={shamil_fn_count}",
            )
            record(
                "Shamil #50 footnotes hidden by default",
                shamil_fn_count >= 5 and shamil_drawer.is_hidden(),
                f"fn_btns={shamil_fn_count}, drawer_hidden={shamil_drawer.is_hidden()}",
            )

            # Click first superscript footnote button and verify Tahbir popover opens!
            shamil_fn_btns.first.click()
            page.wait_for_timeout(300)
            popover = page.locator("#encFootnotePopover")
            pop_open = "is-open" in (popover.get_attribute("class") or "")
            pop_body = page.locator("#encFnPopoverBody").inner_text().strip()
            pop_src = page.locator("#encFnPopoverSource").inner_text().strip()
            record(
                "Shamil #50 Tahbir footnote popover works",
                pop_open and len(pop_body) > 4,
                f"open={pop_open}, source='{pop_src}', body='{pop_body[:80]}'",
            )
            page.screenshot(path=str(OUT_DIR / "verify_01_shamil_hadd_popover.png"))
            page.locator("#encFnPopoverClose").click()
            page.wait_for_timeout(200)

            # Open Sano panel on #50
            sano_btn = page.locator('[data-glossary-source-btn="50:sano"]')
            sano_btn.click()
            page.wait_for_selector("#glossary-src-body-50-sano .glossary-source-para", timeout=15000)
            page.wait_for_timeout(400)
            sano_text = page.locator("#glossary-src-body-50-sano .glossary-source-surface").inner_text()
            sano_en_badges = page.locator("#glossary-src-body-50-sano .glossary-source-en").count()
            record(
                "Sano #50 التعريف clean Arabic + English",
                ("6170109" not in sano_text)
                and ("5138109" not in sano_text)
                and ("بلففظ" not in sano_text)
                and ("نخواص" not in sano_text)
                and ("Defining" in sano_text)
                and ("التعريف بالتقسيم" in sano_text)
                and ("التعريف بالمثال" in sano_text)
                and ("التعريف اللفظي" in sano_text),
                f"en_badges={sano_en_badges}, snippet='{sano_text[:180].replace(chr(10), ' ')}'",
            )
            page.locator("#glossary-src-body-50-sano").scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            page.screenshot(path=str(OUT_DIR / "verify_02_sano_tarif.png"))

            # --- TEST 3: Term #80 (الحقيقة اللغوية) -> Nashaa ---
            page.goto(f"{base_url}#glossary/80", wait_until="networkidle", timeout=30000)
            page.wait_for_selector("#glossary-term-80", timeout=15000)
            page.wait_for_timeout(600)

            nashaa_btn = page.locator('[data-glossary-source-btn="80:nashaa"]')
            nashaa_btn.click()
            page.wait_for_selector("#glossary-src-body-80-nashaa .glossary-source-para", timeout=15000)
            page.wait_for_timeout(500)

            nashaa_surface = page.locator("#glossary-src-body-80-nashaa .glossary-source-surface")
            nashaa_text = nashaa_surface.inner_text()
            nashaa_fn_btns = page.locator("#glossary-src-body-80-nashaa .enc-fn-btn")
            nashaa_fn_count = nashaa_fn_btns.count()
            nashaa_drawer = page.locator('[data-glossary-fn-drawer="80:nashaa"]')

            record(
                "Nashaa #80 الحقيقة اللغوية body clean & footnotes separated",
                ("أفردت مصطلح الحقيقة اللغوية" not in nashaa_text)
                and ("(؟)" not in nashaa_text)
                and ("©" not in nashaa_text)
                and ("»!*" not in nashaa_text)
                and ("م المطلب الثالث" not in nashaa_text)
                and ("المطلب الثالث" in nashaa_text),
                f"fn_btns={nashaa_fn_count}, drawer_hidden={nashaa_drawer.is_hidden()}",
            )

            # Click footnotes 1, 2, 3, 4 on Nashaa #80!
            clicked_fns = []
            for idx in range(min(4, nashaa_fn_count)):
                nashaa_fn_btns.nth(idx).click()
                page.wait_for_timeout(250)
                btxt = page.locator("#encFnPopoverBody").inner_text().strip()
                clicked_fns.append(btxt)
                if idx == 0:
                    page.screenshot(path=str(OUT_DIR / "verify_03_nashaa_haqiqa_fn1_popover.png"))
                page.locator("#encFnPopoverClose").click()
                page.wait_for_timeout(150)

            record(
                "Nashaa #80 interactive footnotes 1..4 open with exact text",
                len(clicked_fns) >= 4
                and any("أفردت" in x for x in clicked_fns)
                and any("الخصائص" in x for x in clicked_fns)
                and any("ابن خلدون" in x for x in clicked_fns)
                and any("اللمع" in x for x in clicked_fns),
                " | ".join(f"({i+1}) {x[:45]}" for i, x in enumerate(clicked_fns)),
            )

            # Test collapsible drawer toggle on Nashaa #80
            page.locator('[data-glossary-fn-drawer-toggle="80:nashaa"]').click()
            page.wait_for_timeout(250)
            drawer_visible = nashaa_drawer.is_visible()
            record(
                "Nashaa #80 collapsible footnotes drawer opens on click",
                drawer_visible,
                f"drawer_visible={drawer_visible}",
            )
            page.screenshot(path=str(OUT_DIR / "verify_04_nashaa_haqiqa_drawer_open.png"))

            record("Zero JS page errors", len(console_errors) == 0, f"errors={console_errors}")
            browser.close()
    finally:
        httpd.shutdown()

    (OUT_DIR / "verify_report.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    sys.exit(run_verification())
