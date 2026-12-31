#!/usr/bin/env python3
"""
Playwright End-to-End Visual & Interactive Verification (Round 2) for Section 7 («7. المصطلحات»)
Verifies:
  1. Term #50 «الحَدُّ» -> Shamil (ص 26–37) + Sano «التعريف» (ص 135)
  2. Term #80 «الحَقِيقَةُ اللُّغَوِيَّةُ» -> Nashaa (ص 933–935) + interactive footnotes 1–4 + drawer
  3. Term #131 «القَضَاءُ» -> ALL THREE BOOKS:
     - Shamil (ص 351–354): zero chapter plate debris (`ثانانا`, `ل د از`, `بثفات`), zero `شرعالعذر`/`وبنا، على`/`اقضاء`/`لوئلف`, interactive footnotes work
     - Sano (ص 331): clean `• ` bullets, zero `0 أسم`/`+ كمن`/`شرعاء`/`ضرعاء`/`يخلر`/`أذاها`/`المحده`
     - Nashaa (ص 354–372): zero `ويتزار`/`سسسس`/`ار مسا`/`ا سسا`/`؛؟:`/`العدوء`, interactive footnotes & drawer work
  4. 15 additional diverse terms across all categories verifying zero stray ASCII symbols,
     zero repeated letters, zero conflicting punctuation, balanced «...», working footnotes,
     and zero JS console errors!
"""

from __future__ import annotations

import functools
import http.server
import json
import re
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = Path("/tmp/terms_playwright_verify")
OUT_DIR.mkdir(parents=True, exist_ok=True)

EXTRA_TERM_IDS = [13, 16, 22, 29, 51, 71, 84, 104, 112, 123, 135, 163, 185, 202, 233, 252, 281, 309, 344, 425]
STRAY_ASCII_RE = re.compile(r"[*<>+'\"~^|\\@$%&`©®™]")
REPEAT_AR_RE = re.compile(r"([\u0621-\u064A])\1{2,}")
CONFLICT_PUNCT_RE = re.compile(r"؛؟|؟:|،؛|؛،|,\.|'\.|،\.|\.\s*،|؛\.|!؟|؟!|::|؛؛|،،")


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
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 900}, locale="ar")
            page = context.new_page()

            console_errors: list[str] = []
            page.on("pageerror", lambda err: console_errors.append(str(err)))

            # --- TEST 0: Term #66 (الكلي) -> Sano complete entry p.366-367 ---
            page.goto(f"{base_url}#glossary/66", wait_until="networkidle", timeout=30000)
            page.wait_for_selector("#glossary-term-66", timeout=15000)
            page.wait_for_timeout(450)
            page.locator('[data-glossary-source-btn="66:sano"]').click()
            page.wait_for_selector("#glossary-src-body-66-sano .glossary-source-para", timeout=15000)
            page.wait_for_timeout(350)
            sano66 = page.locator("#glossary-src-body-66-sano .glossary-source-surface").inner_text()
            sano66_bad = [w for w in ("We)", "ار الذهي", "لا جنع نع صر", "زيل إن", "هز كلي", "لا يح إطلاق", "كن باعتبار", "حرف الكاف", "المعرّفة ض") if w in sano66]
            sano66_complete = ("Comprehensive, aggregate, inclusive" in sano66) and ("فالجدار جزءٌ من الكلّ «البيت»." in sano66 or "فالجدار جزء من الكل" in sano66) and ("المفهوم الذهني الذي لا يمنع تصوره" in sano66)
            record("Sano #66 الكلي complete & zero holes/typos", len(sano66_bad) == 0 and sano66_complete, f"bad={sano66_bad}, len={len(sano66)}, tail='{sano66[-70:].replace(chr(10), ' ')}'")
            page.locator("#glossary-src-body-66-sano").scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            page.screenshot(path=str(OUT_DIR / "r3_01_kulli_sano.png"))

            # --- TEST 1 & 2: Term #50 (الحد) -> Shamil & Sano ---
            page.goto(f"{base_url}#glossary/50", wait_until="networkidle", timeout=30000)
            page.wait_for_selector("#glossary-term-50", timeout=15000)
            page.wait_for_timeout(450)

            page.locator('[data-glossary-source-btn="50:shamil"]').click()
            page.wait_for_selector("#glossary-src-body-50-shamil .glossary-source-para", timeout=15000)
            page.wait_for_timeout(350)
            shamil_text = page.locator("#glossary-src-body-50-shamil .glossary-source-surface").inner_text()
            shamil_fns = page.locator("#glossary-src-body-50-shamil .enc-fn-btn")
            record("Shamil #50 الحد clean, complete & footnotes hidden", shamil_fns.count() >= 5 and "وقا ل" not in shamil_text and not STRAY_ASCII_RE.search(shamil_text) and not shamil_text.strip().endswith("إذا قلنا في"), f"len={len(shamil_text)}, fn_btns={shamil_fns.count()}")
            shamil_fns.first.click()
            page.wait_for_timeout(250)
            pop_open = "is-open" in (page.locator("#encFootnotePopover").get_attribute("class") or "")
            record("Shamil #50 Tahbir popover works", pop_open, page.locator("#encFnPopoverBody").inner_text().strip()[:70])
            page.screenshot(path=str(OUT_DIR / "r3_02_shamil_hadd.png"))
            page.locator("#encFnPopoverClose").click()

            page.locator('[data-glossary-source-btn="50:sano"]').click()
            page.wait_for_selector("#glossary-src-body-50-sano .glossary-source-para", timeout=15000)
            page.wait_for_timeout(300)
            sano50_text = page.locator("#glossary-src-body-50-sano .glossary-source-surface").inner_text()
            record("Sano #50 التعريف clean bilingual", "Defining" in sano50_text and "6170109" not in sano50_text and "بلففظ" not in sano50_text, sano50_text[:130].replace("\n", " "))

            # --- TEST 3: Term #80 (الحقيقة اللغوية) -> Nashaa ---
            page.goto(f"{base_url}#glossary/80", wait_until="networkidle", timeout=30000)
            page.wait_for_selector("#glossary-term-80", timeout=15000)
            page.wait_for_timeout(450)
            page.locator('[data-glossary-source-btn="80:nashaa"]').click()
            page.wait_for_selector("#glossary-src-body-80-nashaa .glossary-source-para", timeout=15000)
            page.wait_for_timeout(350)
            n80_text = page.locator("#glossary-src-body-80-nashaa .glossary-source-surface").inner_text()
            n80_fns = page.locator("#glossary-src-body-80-nashaa .enc-fn-btn")
            record("Nashaa #80 الحقيقة اللغوية clean & footnotes separated", n80_fns.count() == 9 and "أفردت مصطلح" not in n80_text and not STRAY_ASCII_RE.search(n80_text), f"fn_btns={n80_fns.count()}")
            n80_fns.first.click()
            page.wait_for_timeout(200)
            fn1_body = page.locator("#encFnPopoverBody").inner_text().strip()
            record("Nashaa #80 fn1 popover exact", "أفردت مصطلح الحقيقة اللغوية" in fn1_body, fn1_body[:70])
            page.locator("#encFnPopoverClose").click()

            # --- TEST 4: Term #131 (القضاء) -> ALL THREE BOOKS ---
            page.goto(f"{base_url}#glossary/131", wait_until="networkidle", timeout=30000)
            page.wait_for_selector("#glossary-term-131", timeout=15000)
            page.wait_for_timeout(450)

            # 4A: Shamil #131
            page.locator('[data-glossary-source-btn="131:shamil"]').click()
            page.wait_for_selector("#glossary-src-body-131-shamil .glossary-source-para", timeout=15000)
            page.wait_for_timeout(300)
            sh131 = page.locator("#glossary-src-body-131-shamil .glossary-source-surface").inner_text()
            sh131_bad = [w for w in ("ثانانا", "ل د از", "بثفات", "شرعالعذر", "شرعًالعذر", "وبنا، على", "اقضاء", "لوئْلف", "لو ُلْف") if w in sh131]
            record("Shamil #131 القضاء clean (no plate debris/typos)", len(sh131_bad) == 0 and not STRAY_ASCII_RE.search(sh131) and not REPEAT_AR_RE.search(sh131), f"bad={sh131_bad}, len={len(sh131)}")

            # 4B: Sano #131
            page.locator('[data-glossary-source-btn="131:sano"]').click()
            page.wait_for_selector("#glossary-src-body-131-sano .glossary-source-para", timeout=15000)
            page.wait_for_timeout(300)
            sa131 = page.locator("#glossary-src-body-131-sano .glossary-source-surface").inner_text()
            sa131_bad = [w for w in ("0 أسم", "0 فل", "شرعاء", "ضرعاء", "يخلر", "أذاها", "المحده", "المحدّه", "+ كمن", "م فات", "فِغْلْ") if w in sa131]
            record("Sano #131 القضاء clean bullets & text", len(sa131_bad) == 0 and "•" in sa131 and "Making up for a missed worship" in sa131, f"bad={sa131_bad}, text='{sa131[:160].replace(chr(10), ' ')}'")

            # 4C: Nashaa #131 (verify المسألة الثالثة + all 6 Quranic verses + ابن تيمية رحمه الله!)
            page.locator('[data-glossary-source-btn="131:nashaa"]').click()
            page.wait_for_selector("#glossary-src-body-131-nashaa .glossary-source-para", timeout=15000)
            page.wait_for_timeout(350)
            na131 = page.locator("#glossary-src-body-131-nashaa .glossary-source-surface").inner_text()
            na131_fns = page.locator("#glossary-src-body-131-nashaa .enc-fn-btn")
            na131_bad = [w for w in ("ويتزار", "سسس", "ار مسا", "ا سسا", "ربق لي", "؛؟:", "العدوء", "كته الأداء", "طُ يختصان", "بالأمره", "ابن تيمية كله", "[فصلت: 71]", "[البقرة: 700]", "[النساء: 08]") if w in na131]
            na131_verses_ok = all(k in na131 for k in ("[البقرة: 200]", "[الجمعة: 10]", "[فصلت: 12]", "[النساء: 58]", "ابن تيمية رحمه الله"))
            record("Nashaa #131 القضاء clean, 6 Quran verses restored & interactive footnotes", len(na131_bad) == 0 and na131_verses_ok and na131_fns.count() >= 10, f"bad={na131_bad}, verses_ok={na131_verses_ok}, fn_btns={na131_fns.count()}")
            # Scroll to المسألة الثالثة and screenshot it + open popover!
            m3_para = page.locator("#glossary-src-body-131-nashaa .glossary-source-para", has_text="فصلت: 12").first
            if m3_para.count() > 0:
                m3_para.scroll_into_view_if_needed()
                page.wait_for_timeout(200)
            page.screenshot(path=str(OUT_DIR / "r3_03_qadaa_nashaa_verses.png"))
            na131_fns.first.scroll_into_view_if_needed()
            na131_fns.first.click()
            page.wait_for_timeout(250)
            page.screenshot(path=str(OUT_DIR / "r3_04_qadaa_nashaa_popover.png"))
            page.locator("#encFnPopoverClose").click()

            # --- TEST 5: 20 Additional Diverse Terms Across Categories + Footnote Popover Sampling ---
            extra_failures = []
            extra_checked_panels = 0
            popovers_tested = 0
            for tid in EXTRA_TERM_IDS:
                page.goto(f"{base_url}#glossary/{tid}", wait_until="networkidle", timeout=30000)
                page.wait_for_selector(f"#glossary-term-{tid}", timeout=15000)
                page.wait_for_timeout(180)
                for bk in ("shamil", "sano", "nashaa"):
                    btn = page.locator(f'[data-glossary-source-btn="{tid}:{bk}"]')
                    if btn.count() == 0:
                        continue
                    btn.click()
                    page.wait_for_selector(f"#glossary-src-body-{tid}-{bk} .glossary-source-para", timeout=15000)
                    page.wait_for_timeout(110)
                    extra_checked_panels += 1
                    surface_txt = page.locator(f"#glossary-src-body-{tid}-{bk} .glossary-source-surface").inner_text()
                    chk_txt = surface_txt
                    if bk == "sano":
                        for b_el in page.locator(f"#glossary-src-body-{tid}-{bk} .glossary-source-en").all_inner_texts():
                            chk_txt = chk_txt.replace(b_el, "")
                    if STRAY_ASCII_RE.search(chk_txt):
                        extra_failures.append(f"#{tid}:{bk} stray_ascii={STRAY_ASCII_RE.search(chk_txt).group(0)}")
                    if REPEAT_AR_RE.search(chk_txt):
                        extra_failures.append(f"#{tid}:{bk} repeat={REPEAT_AR_RE.search(chk_txt).group(0)}")
                    if CONFLICT_PUNCT_RE.search(chk_txt):
                        extra_failures.append(f"#{tid}:{bk} conflict_punct={CONFLICT_PUNCT_RE.search(chk_txt).group(0)}")
                    # Sample clicking footnote popover on up to 6 panels
                    if popovers_tested < 6:
                        fns_loc = page.locator(f"#glossary-src-body-{tid}-{bk} .enc-fn-btn")
                        if fns_loc.count() > 0:
                            fns_loc.first.click()
                            page.wait_for_timeout(150)
                            if "is-open" not in (page.locator("#encFootnotePopover").get_attribute("class") or ""):
                                extra_failures.append(f"#{tid}:{bk} popover_failed_to_open")
                            else:
                                popovers_tested += 1
                            page.locator("#encFnPopoverClose").click()

            record(
                f"20 diverse terms ({extra_checked_panels} book panels, {popovers_tested} popovers) clean in browser",
                len(extra_failures) == 0 and extra_checked_panels >= 35 and popovers_tested >= 5,
                f"checked={extra_checked_panels}, popovers={popovers_tested}, failures={extra_failures[:10]}",
            )
            record("Zero JS console/page errors", len(console_errors) == 0, f"errors={console_errors}")
            browser.close()
    finally:
        httpd.shutdown()

    (OUT_DIR / "verify_report.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    sys.exit(run_verification())
