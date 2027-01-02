#!/usr/bin/env python3
"""
سكربت بناء صفحات SEO الثابتة وملفَي robots.txt و sitemap.xml
لموسوعة الأصول الحنبلية على الاستضافة المجانية (GitHub Pages وغيرها).

يقرأ رابط الموقع الأساسي (BASE_URL) من ملف الإعداد الواحد `site-config.json`
(أو عبر الخيار `--base-url`) لتسهيل تغييره من مكان واحد مستقبلاً، ويولّد:
  1. robots.txt
  2. صفحات HTML ثابتة وقابلة للفهرسة للأقسام الثمانية (sections/<slug>/index.html)
  3. نقاط دخول خفيفة ومفهرسة لمسائل «مختصر التحرير» الـ 810 موزعة على الأبواب الـ 12 (masail/book-01..12/index.html)
  4. نقاط دخول خفيفة ومفهرسة لمصطلحات «الجامع للمصطلحات الأصولية» الـ 500 موزعة على الأبواب الـ 11 (terms/<cat>/index.html)
  5. sitemap.xml محدثاً بجميع الصفحات المولّدة
  6. مزامنة روابط BASE_URL في index.html (canonical / og:url / og:image / JSON-LD) عند تغييره
"""

import argparse
import datetime
import html as html_lib
import json
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = REPO_ROOT / "site-config.json"

GLOSSARY_CAT_SLUGS = {
    "editorial": ("editorial", "اصطلاحات التصنيف والترجيح في الكتب الثلاثة"),
    "muqaddimat": ("muqaddimat", "المقدمة المنطقية ومبادئ الأصول"),
    "lughawiyat": ("lughawiyat", "مباحث اللغة والدلالة"),
    "ahkam_taklif": ("ahkam-taklif", "الأحكام الشرعية والتكليف والوضع"),
    "adillah_muttafaq": ("adillah-muttafaq", "الأدلة المتفق عليها (الكتاب والسنة والإجماع)"),
    "amr_nahy": ("amr-nahy", "الأمر والنهي"),
    "amm_takhsis": ("amm-takhsis", "العام والخاص والتخصيص"),
    "dalalat_naskh": ("dalalat-naskh", "المطلق والمقيد والمجمل والمبين والمنطوق والمفهوم والنسخ"),
    "qiyas_jadal": ("qiyas-jadal", "القياس ومباحث العلة والجدل"),
    "istidlal_ijtihad": ("istidlal-ijtihad", "الاستدلال والاجتهاد والتقليد والتعارض والترجيح"),
    "appendix_shared": ("appendix-shared", "ملحق المصطلحات الأصولية المشتركة"),
}


def esc(s) -> str:
    return html_lib.escape(str(s or ""), quote=True)


def clean_ws(s) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\{\{FN:[0-9٠-٩]+\}\}", "", str(s or ""))).strip()


def trunc(s: str, n: int) -> str:
    c = clean_ws(s)
    return c if len(c) <= n else c[: n - 1].rstrip() + "…"


def get_build_version() -> str:
    idx_txt = (REPO_ROOT / "index.html").read_text(encoding="utf-8")
    m = re.search(r"window\.APP_BUILD_VERSION\s*=\s*['\"]([^'\"]+)['\"]", idx_txt)
    return m.group(1) if m else "20261231.1"


def load_data() -> dict:
    node_code = r"""
global.window = {};
require('./data/mutairi_810/bundles/manifest.js');
require('./data/shuruh_810/manifest.js');
require('./data/tatawwur_810/manifest.js');
require('./data/usul-terms-data.js');
require('./data/nizam-usul-data.js');
require('./data/haqiba-nazm-data.js');
require('./data/tahbir-aalam-masadir-data.js');
process.stdout.write(JSON.stringify({
  mutairi: window.MUTAIRI_810_MANIFEST || {},
  shuruh: window.SHURUH_810_MANIFEST || {},
  tatawwur: window.TATAWWUR_810_MANIFEST || {},
  tatawwurLib: window.TATAWWUR_810_PRINTED_LIBRARY || [],
  terms: window.USUL_TERMS || [],
  nizam: window.NIZAM_USUL_DATA || {},
  haqiba: window.HAQIBA_NAZM_DATA || {},
  aalam: window.TAHBIR_AALAM_MASADIR_DATA || {},
}));
"""
    out = subprocess.run(
        ["node", "-e", node_code],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(out)


def render_page_shell(
    *,
    base_url: str,
    rel_path: str,
    title: str,
    description: str,
    h1: str,
    subtitle: str,
    badge: str,
    interactive_hash: str,
    interactive_cta: str,
    body_html: str,
    breadcrumbs: list,
    build_ver: str,
    site_name: str,
    author: str,
    og_image_path: str,
) -> str:
    depth = rel_path.count("/")
    rel_root = "../" * depth
    canonical = f"{base_url.rstrip('/')}/{rel_path.lstrip('/')}"
    if canonical.endswith("/index.html"):
        canonical = canonical[: -len("index.html")]
    og_image = f"{base_url.rstrip('/')}{og_image_path}?v={build_ver}"
    interactive_url = f"{rel_root}index.html#{interactive_hash}"

    crumb_items = []
    for pos, (label, crumb_url) in enumerate(breadcrumbs, 1):
        crumb_items.append({
            "@type": "ListItem",
            "position": pos,
            "name": label,
            "item": crumb_url,
        })

    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "CollectionPage",
                    "name": title,
                    "description": description,
                    "url": canonical,
                    "inLanguage": "ar",
                    "isPartOf": {
                        "@type": "WebSite",
                        "name": site_name,
                        "url": f"{base_url.rstrip('/')}/",
                    },
                    "author": {"@type": "Person", "name": author},
                },
                {
                    "@type": "BreadcrumbList",
                    "itemListElement": crumb_items,
                },
            ],
        },
        ensure_ascii=False,
        indent=2,
    )

    nav_links = [
        ("الرئيسية", f"{rel_root}index.html"),
        ("المشجرات", f"{rel_root}sections/roadmap/"),
        ("النظم الصغير", f"{rel_root}sections/haqiba/"),
        ("نظام الأصول", f"{rel_root}sections/nizam/"),
        ("الشرح الكبير", f"{rel_root}sections/sharh/"),
        ("الشروح التسعة", f"{rel_root}sections/shuruh/"),
        ("التخريج", f"{rel_root}takhrij/index.html"),
        ("تطور المسائل", f"{rel_root}sections/tatawwur/"),
        ("المصطلحات", f"{rel_root}sections/glossary/"),
        ("الأعلام والمصادر", f"{rel_root}sections/aalam/"),
    ]
    nav_html = "\n".join(
        f'<a href="{esc(href)}" class="px-2.5 py-1 rounded-lg bg-[var(--content)] border border-[var(--card-border)] hover:border-[var(--primary)] hover:text-[var(--primary)] text-xs font-semibold transition">{esc(lbl)}</a>'
        for lbl, href in nav_links
    )

    crumbs_ui = " <span class='text-[var(--muted-foreground)]'>/</span> ".join(
        f'<a href="{esc(u)}" class="hover:text-[var(--primary)] transition">{esc(l)}</a>'
        if idx < len(breadcrumbs) - 1
        else f'<span class="font-bold text-[var(--foreground)]">{esc(l)}</span>'
        for idx, (l, u) in enumerate(breadcrumbs)
    )

    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)}</title>
  <link rel="canonical" href="{esc(canonical)}" />
  <meta name="description" content="{esc(description)}" />
  <meta property="og:type" content="website" />
  <meta property="og:locale" content="ar_AR" />
  <meta property="og:site_name" content="{esc(site_name)}" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:url" content="{esc(canonical)}" />
  <meta property="og:image" content="{esc(og_image)}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc(title)}" />
  <meta name="twitter:description" content="{esc(description)}" />
  <meta name="twitter:image" content="{esc(og_image)}" />
  <meta name="theme-color" content="#FAF6EE" />
  <link rel="icon" href="{rel_root}favicon.ico?v={esc(build_ver)}" sizes="any" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=Noto+Naskh+Arabic:wght@400;600;700&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="{rel_root}assets/styles.min.css?v={esc(build_ver)}" />
  <script type="application/ld+json">
{json_ld}
  </script>
</head>
<body class="bg-[var(--background)] text-[var(--foreground)] antialiased m-0 p-0">
  <header class="sticky top-0 z-30 sticky-nav-bar border-b border-[var(--border)] shadow-sm">
    <div class="max-w-6xl mx-auto px-3 sm:px-6 py-2.5 space-y-2">
      <div class="flex items-center justify-between gap-2 flex-wrap">
        <a href="{rel_root}index.html" class="inline-flex items-center gap-2 text-sm sm:text-base font-extrabold text-[var(--primary)]">
          <img src="{rel_root}assets/logo-emblem.webp?v={esc(build_ver)}" alt="" width="30" height="30" decoding="async" />
          <span>{esc(site_name)}</span>
        </a>
        <a href="{esc(interactive_url)}" class="px-3.5 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] text-xs sm:text-sm font-bold hover:opacity-95 transition">
          {esc(interactive_cta)}
        </a>
      </div>
      <nav aria-label="الأقسام الثمانية" class="flex items-center gap-1.5 flex-wrap">
        {nav_html}
      </nav>
    </div>
  </header>

  <main class="max-w-6xl mx-auto px-3 sm:px-6 py-5 space-y-5">
    <nav aria-label="مسار التصفح" class="text-xs text-[var(--muted-foreground)] flex items-center gap-1.5 flex-wrap">
      {crumbs_ui}
    </nav>

    <section class="bg-[var(--card)] border border-[var(--border)] rounded-2xl p-5 sm:p-6 shadow-sm space-y-3">
      <div class="flex items-center gap-2 flex-wrap">
        <span class="px-2.5 py-0.5 rounded-full tint-primary border text-[var(--primary)] text-xs font-bold">{esc(badge)}</span>
        <span class="text-xs text-[var(--muted-foreground)]">إعداد: {esc(author)}</span>
      </div>
      <h1 class="hero-title text-2xl sm:text-3xl font-extrabold text-[var(--primary)] m-0">{esc(h1)}</h1>
      <p class="text-sm text-[var(--muted-foreground)] prose-ar m-0 leading-relaxed">{esc(subtitle)}</p>
      <div class="pt-2 flex flex-wrap gap-2">
        <a href="{esc(interactive_url)}" class="px-4 py-2 rounded-xl bg-[var(--primary)] text-[var(--primary-foreground)] text-xs sm:text-sm font-bold hover:opacity-95 transition">
          {esc(interactive_cta)}
        </a>
        <a href="{rel_root}index.html" class="px-4 py-2 rounded-xl bg-[var(--content)] border border-[var(--border)] text-xs sm:text-sm font-semibold hover:border-[var(--primary)] transition">
          الصفحة الرئيسية التفاعلية
        </a>
      </div>
    </section>

    {body_html}
  </main>

  <footer class="max-w-6xl mx-auto px-3 sm:px-6 py-4 mt-8 border-t border-[var(--border)] bg-[var(--card)]/75 rounded-t-2xl text-center text-xs text-[var(--muted-foreground)] space-y-1">
    <div class="font-bold text-[var(--foreground)]">{esc(site_name)} — إعداد: {esc(author)}</div>
    <div>جميع الروابط التفاعلية المبنية على <code>#</code> تعمل بكامل ميزاتها في <a href="{rel_root}index.html" class="text-[var(--link)] font-semibold hover:underline">النسخة التفاعلية</a>.</div>
  </footer>
</body>
</html>
"""


def write_page(rel_path: str, content: str) -> None:
    target = REPO_ROOT / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def sync_index_base_url(base_url: str) -> None:
    """Keep BASE_URL synchronized in index.html canonical, og:url, og:image, twitter:image, JSON-LD."""
    p = REPO_ROOT / "index.html"
    txt = p.read_text(encoding="utf-8")
    clean_base = base_url.rstrip("/")
    # Replace canonical, og:url, og:image, twitter:image, and JSON-LD url referencing github.io/Encyclopedia or previous base
    cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    old_base = cfg.get("BASE_URL", "").rstrip("/")
    if old_base and old_base != clean_base:
        txt = txt.replace(old_base, clean_base)
        p.write_text(txt, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build static SEO pages, robots.txt, and sitemap.xml")
    parser.add_argument("--base-url", default=None, help="Override BASE_URL from site-config.json")
    args = parser.parse_args()

    cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    base_url = (args.base_url or cfg["BASE_URL"]).rstrip("/")
    if args.base_url and args.base_url.rstrip("/") != cfg.get("BASE_URL", "").rstrip("/"):
        sync_index_base_url(base_url)
        cfg["BASE_URL"] = base_url
        CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    site_name = cfg.get("SITE_NAME", "موسوعة الأصول الحنبلية")
    author = cfg.get("AUTHOR", "عبد الله أحمد الحريتي")
    og_image_path = cfg.get("OG_IMAGE_PATH", "/assets/og-preview.jpg")
    build_ver = get_build_version()
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

    data = load_data()
    mutairi = data["mutairi"]
    books = mutairi.get("books", [])
    terms = data["terms"]
    nizam = data["nizam"]
    haqiba = data["haqiba"]
    aalam = data["aalam"]
    tw_lib = data["tatawwurLib"]

    sitemap_urls = [(f"{base_url}/", "1.0", "weekly")]

    def add_url(rel_dir: str, priority: str, changefreq: str = "monthly"):
        sitemap_urls.append((f"{base_url}/{rel_dir.strip('/')}/", priority, changefreq))

    # ==================== 1. THE 8 SECTION PAGES ====================

    # 1.1 Roadmap (مشجرات مختصر التحرير)
    roadmap_cards = "\n".join(
        f"""<article class="p-4 rounded-xl bg-[var(--card)] border border-[var(--border)] space-y-2">
          <div class="flex items-center justify-between gap-2">
            <span class="text-xs font-bold text-[var(--primary)]">الباب {b['book_index']}</span>
            <span class="text-[11px] text-[var(--muted-foreground)]">المسائل [{b['start_issue']}]–[{b['end_issue']}] • {len(b.get('chapters', []))} فصول</span>
          </div>
          <h2 class="text-sm sm:text-base font-bold m-0">{esc(b.get('book_or_bab') or '')}</h2>
          <div class="flex flex-wrap gap-2 pt-1 text-xs">
            <a href="../../index.html#roadmap/book_{b['book_index']}" class="text-[var(--link)] font-bold hover:underline">افتح المشجرة التفاعلية ←</a>
            <a href="../../masail/book-{b['book_index']:02d}/" class="text-[var(--muted-foreground)] hover:text-[var(--primary)]">فهرس مسائل الباب</a>
          </div>
        </article>"""
        for b in books
    )
    write_page(
        "sections/roadmap/index.html",
        render_page_shell(
            base_url=base_url,
            rel_path="sections/roadmap/index.html",
            title=f"مشجرات مختصر التحرير ({len(books)} قسماً وباباً • 105 فصول • 810 مسائل) — {site_name}",
            description=f"مشجّرات وخرائط ذهنية بصرية تفاعلية تستوعب هيكل متن مختصر التحرير لابن النجار الفتوحي كاملاً في {len(books)} قسماً وباباً و105 فصول و810 مسائل و2,227 فرعاً مع ربط مباشر بالشروح.",
            h1="1. مشجرات مختصر التحرير التفاعلية",
            subtitle=f"خرائط ذهنية بصرية هرمية تستوعب هيكل متن «مختصر التحرير» للإمام ابن النجار الفتوحي كاملاً: {len(books)} قسماً وباباً، 105 فصول، 810 مسائل [1]–[810]، و2,227 فرعاً، مع ربط مباشر بالشروح والتطور.",
            badge=f"القسم الأول • {len(books)} قسماً وباباً • 105 فصول • 810 مسائل",
            interactive_hash="roadmap",
            interactive_cta="افتح المشجرات التفاعلية ←",
            body_html=f'<section class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">{roadmap_cards}</section>',
            breadcrumbs=[("الرئيسية", f"{base_url}/"), ("مشجرات مختصر التحرير", f"{base_url}/sections/roadmap/")],
            build_ver=build_ver,
            site_name=site_name,
            author=author,
            og_image_path=og_image_path,
        ),
    )
    add_url("sections/roadmap", "0.9", "monthly")

    # 1.2 Haqiba (حقيبة النظم الصغير)
    hq_lessons = ((haqiba.get("sections") or {}).get("sharh_mazji") or {}).get("lessons", [])
    hq_lessons_html = "\n".join(
        f"""<li class="p-3 rounded-xl bg-[var(--card)] border border-[var(--card-border)] flex items-center justify-between gap-2 text-xs sm:text-sm">
          <span><strong>{esc(l.get('lessonTitle'))}:</strong> {esc(l.get('topicTitle'))}</span>
          <a href="../../index.html#haqiba/sharh_mazji/{l.get('lessonNum')}" class="text-[var(--link)] font-bold shrink-0 hover:underline">افتح الدرس ←</a>
        </li>"""
        for l in hq_lessons
    )
    write_page(
        "sections/haqiba/index.html",
        render_page_shell(
            base_url=base_url,
            rel_path="sections/haqiba/index.html",
            title=f"النظم الصغير (حقيبة النظم الصغير من مختصر التحرير — 90 بيتاً • 26 درساً) — {site_name}",
            description="حقيبة النظم الصغير من مختصر التحرير إعداد د. عامر بن محمد فداء بهجت في 8 أقسام فرعية و90 بيتاً و26 درساً، ومعها فيض الخبير على النظم الصغير والصوتيات والتدريب ونسخة PDF.",
            h1="2. النظم الصغير (حقيبة النظم الصغير من مختصر التحرير)",
            subtitle="حقيبة تعليمية وتدريبية متكاملة في 8 أقسام فرعية تضم 90 بيتاً و26 درساً (إعداد د. عامر بن محمد فداء بهجت)، ومعها «فيض الخبير على النظم الصغير» للشيخ محمد بن عبد الله الملحم، والخدمات التفاعلية ونسخة PDF (438 صفحة).",
            badge="القسم الثاني • 8 أقسام فرعية • 90 بيتاً • 26 درساً",
            interactive_hash="haqiba",
            interactive_cta="افتح حقيبة النظم الصغير ←",
            body_html=f"""<section class="space-y-3">
              <h2 class="text-base sm:text-lg font-extrabold m-0">فهرس الدروس الـ 26 في الشرح المزجي</h2>
              <ul class="grid grid-cols-1 md:grid-cols-2 gap-2 list-none p-0 m-0">{hq_lessons_html}</ul>
            </section>""",
            breadcrumbs=[("الرئيسية", f"{base_url}/"), ("حقيبة النظم الصغير", f"{base_url}/sections/haqiba/")],
            build_ver=build_ver,
            site_name=site_name,
            author=author,
            og_image_path=og_image_path,
        ),
    )
    add_url("sections/haqiba", "0.9", "monthly")

    # 1.3 Nizam (نظام الأصول — 784 مادة)
    nz_cats = nizam.get("categories") or []
    nz_secs = nizam.get("sections") or []
    nz_cards = "\n".join(
        f"""<article class="p-3.5 rounded-xl bg-[var(--card)] border border-[var(--border)] space-y-1.5">
          <h2 class="text-sm font-bold m-0">{esc(s.get('title') or s.get('label') or '')}</h2>
          <div class="text-xs text-[var(--muted-foreground)]">المواد: {s.get('articleStart', '')}–{s.get('articleEnd', '')}</div>
          <a href="../../index.html#nizam/{esc(s.get('id') or '')}" class="inline-block text-xs text-[var(--link)] font-bold hover:underline">تصفح القسم ←</a>
        </article>"""
        for s in (nz_secs[:42] if nz_secs else nz_cats)
    )
    write_page(
        "sections/nizam/index.html",
        render_page_shell(
            base_url=base_url,
            rel_path="sections/nizam/index.html",
            title=f"نظام أصول فقه الحنابلة (784 مادة أصولية) — {site_name}",
            description="صياغة نظامية متسلسلة لقواعد أصول الفقه الحنبلي في 784 مادة أصولية منتزعة من متن التحرير ومشروحة من التحبير للمرداوي، جمع ومراجعة أ.د. عبد الرحمن بن علي الحطاب مع نسخة PDF.",
            h1="3. نظام أصول فقه الحنابلة (784 مادة)",
            subtitle="صياغة نظاميّة متسلسلة لقواعد أصول الفقه الحنبلي في 784 مادة أصولية منتزعة من متن «التحرير» ومشروحة من «التحبير» للمرداوي، جمع ومراجعة أ.د. عبد الرحمن بن علي الحطّاب، مع فهرس شجري تفاعلي ونسخة PDF (400 صفحة).",
            badge="القسم الثالث • 784 مادة أصولية",
            interactive_hash="nizam",
            interactive_cta="افتح نظام الأصول التفاعلي ←",
            body_html=f"""<section class="space-y-3">
              <h2 class="text-base sm:text-lg font-extrabold m-0">عناوين وأقسام نظام أصول فقه الحنابلة</h2>
              <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">{nz_cards}</div>
            </section>""",
            breadcrumbs=[("الرئيسية", f"{base_url}/"), ("نظام الأصول", f"{base_url}/sections/nizam/")],
            build_ver=build_ver,
            site_name=site_name,
            author=author,
            og_image_path=og_image_path,
        ),
    )
    add_url("sections/nizam", "0.9", "monthly")

    # 1.4 Sharh (الشرح الكبير على مختصر التحرير — 810/810)
    sharh_plan_path = REPO_ROOT / "data" / "mutairi_810" / "printed_volumes_plan.json"
    sharh_total_pages = 4442
    sharh_volumes = []
    if sharh_plan_path.exists():
        try:
            sharh_plan = json.loads(sharh_plan_path.read_text(encoding="utf-8"))
            sharh_total_pages = int(sharh_plan.get("total_actual_pages") or sharh_total_pages)
            sharh_volumes = sharh_plan.get("volumes") or []
        except Exception:
            pass
    sharh_pages_fmt = f"{sharh_total_pages:,}"

    SHARH_DOWNLOAD_NAMES = {
        1: "الشرح_الكبير_على_مختصر_التحرير_المجلد_الأول.pdf",
        2: "الشرح_الكبير_على_مختصر_التحرير_المجلد_الثاني.pdf",
        3: "الشرح_الكبير_على_مختصر_التحرير_المجلد_الثالث.pdf",
        4: "الشرح_الكبير_على_مختصر_التحرير_المجلد_الرابع.pdf",
        5: "الشرح_الكبير_على_مختصر_التحرير_المجلد_الخامس.pdf",
        6: "الشرح_الكبير_على_مختصر_التحرير_المجلد_السادس.pdf",
        7: "الشرح_الكبير_على_مختصر_التحرير_المجلد_السابع.pdf",
    }

    sharh_vols_html = "\n".join(
        f"""<article class="p-4 rounded-xl bg-[var(--card)] border border-[var(--border)] space-y-2">
          <div class="flex items-center justify-between gap-2">
            <span class="text-xs font-bold text-[var(--primary)]">{esc(v.get('vol_label_plain') or f"المجلد {v['vol']}")}</span>
            <span class="text-[11px] text-[var(--muted-foreground)]">{v.get('actual_pages', 0)} صفحة • {v.get('file_size_mb', 0):.2f} م.ب</span>
          </div>
          <p class="text-xs text-[var(--muted-foreground)] m-0 leading-relaxed">{esc(' • '.join(('تتمة ' + bk['title']) if bk.get('is_continuation') else bk['title'] for bk in (v.get('books') or [])))}</p>
          <div class="flex flex-wrap gap-2 text-xs pt-1">
            <a href="../../sharh_muwahhad_pdf/{esc(SHARH_DOWNLOAD_NAMES.get(int(v['vol']), v['filename']))}" target="_blank" rel="noopener" class="text-[var(--primary)] font-bold hover:underline">عرض / تصفح PDF ↗</a>
            <span class="text-[var(--border)]">|</span>
            <a href="../../sharh_muwahhad_pdf/{esc(SHARH_DOWNLOAD_NAMES.get(int(v['vol']), v['filename']))}" download="{esc(SHARH_DOWNLOAD_NAMES.get(int(v['vol']), v['filename']))}" class="text-[var(--link)] font-bold hover:underline">تحميل PDF ↓</a>
          </div>
        </article>"""
        for v in sharh_volumes
    )

    sharh_books_html = "\n".join(
        f"""<article class="p-4 rounded-xl bg-[var(--card)] border border-[var(--border)] space-y-2">
          <div class="flex items-center justify-between gap-2">
            <span class="text-xs font-bold text-[var(--primary)]">الباب {b['book_index']}</span>
            <span class="text-[11px] text-[var(--muted-foreground)]">{b.get('issue_count', b.get('total_issues', 0))} مسألة</span>
          </div>
          <h2 class="text-sm sm:text-base font-bold m-0">{esc(b.get('book_or_bab') or '')}</h2>
          <div class="flex flex-wrap gap-2 text-xs pt-1">
            <a href="../../masail/book-{b['book_index']:02d}/" class="text-[var(--link)] font-bold hover:underline">فهرس المسائل الثابت ←</a>
            <a href="../../index.html#sharh/{b['start_issue']}" class="text-[var(--muted-foreground)] hover:text-[var(--primary)]">ابدأ القراءة التفاعلية</a>
          </div>
        </article>"""
        for b in books
    )
    write_page(
        "sections/sharh/index.html",
        render_page_shell(
            base_url=base_url,
            rel_path="sections/sharh/index.html",
            title=f"الشرح الكبير على مختصر التحرير (مكتمل 810/810 مسائل • 7 مجلدات PDF) — {site_name}",
            description=f"الشرح الكبير على مختصر التحرير على متن مختصر التحرير لابن النجار الفتوحي: 810/810 مسائل مشروحة بالكامل على المنهجية السداسية مع المقدمة والخاتمة، ونسخة طباعية تفاعلية محققة في 7 مجلدات PDF ({sharh_pages_fmt} صفحة).",
            h1="4. الشرح الكبير على مختصر التحرير",
            subtitle=f"شرح أصولي محرّر ومكتمل بالكامل (810/810 مسائل + مقدمة المتن وخاتمة الكتاب) وفق المنهجية السداسية المنضبطة (فك العبارة، الأقوال، الأدلة والمناقشات، سبب الخلاف، ثمرته، القيود والشروط)، مع طبعة محقّقة تفاعلية الحواشي في 7 مجلدات PDF بإجمالي {sharh_pages_fmt} صفحة.",
            badge=f"القسم الرابع • مكتمل 810/810 • 7 مجلدات PDF ({sharh_pages_fmt} ص)",
            interactive_hash="sharh",
            interactive_cta="افتح الشرح الكبير التفاعلي ←",
            body_html=f"""<section class="space-y-3">
              <h2 class="text-base sm:text-lg font-extrabold m-0">المكتبة المطبوعة: المجلدات السبعة التفاعلية (PDF — {sharh_pages_fmt} صفحة)</h2>
              <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">{sharh_vols_html}</div>
            </section>
            <section class="space-y-3">
              <h2 class="text-base sm:text-lg font-extrabold m-0">أقسام وأبواب الشرح الكبير الثلاثة عشر (810 مسائل)</h2>
              <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">{sharh_books_html}</div>
            </section>""",
            breadcrumbs=[("الرئيسية", f"{base_url}/"), ("الشرح الكبير على مختصر التحرير", f"{base_url}/sections/sharh/")],
            build_ver=build_ver,
            site_name=site_name,
            author=author,
            og_image_path=og_image_path,
        ),
    )
    add_url("sections/sharh", "0.9", "weekly")

    # 1.5 Shuruh (الشروح التسعة)
    commentaries = [
        ("شرح الكوكب المنير", "للإمام ابن النجار الفتوحي (ت 972 هـ) — شرح المؤلف على متنه"),
        ("الذخر الحرير بشرح مختصر التحرير", "للشيخ محمد بن بدر الدين البعلي (ت 1185 هـ)"),
        ("شرح الشيخ عبد الرحمن السعدي", "تعليقات وشرح مختصر للعلامة السعدي (ت 1376 هـ)"),
        ("شرح الشيخ محمد بن صالح العثيمين", "الشرح الصوتي المفرّغ للعلامة ابن عثيمين (ت 1421 هـ)"),
        ("شرح أ.د. سليمان الرحيلي", "شرح معاصر محرّر على مختصر التحرير"),
        ("شرح الشيخ حمد بن عبد الله الحمد", "شرح تدريسي معمّق للمسائل الأصولية"),
        ("شرح الشيخ أحمد بن عمر الحازمي", "شرح موسّع لمتن مختصر التحرير"),
        ("التحبير شرح التحرير (للاستزادة)", "للإمام علاء الدين المرداوي (ت 885 هـ) مع ربط تفاعلي للأعلام والمصادر"),
        ("إتحاف ذوي البصائر بشرح روضة الناظر (للاستزادة)", "للشيخ أ.د. عبد الكريم النملة رحمه الله"),
    ]
    sh_list_html = "\n".join(
        f'<li class="p-3.5 rounded-xl bg-[var(--card)] border border-[var(--border)]"><strong class="text-[var(--primary)]">{esc(n)}</strong><div class="text-xs text-[var(--muted-foreground)] mt-1">{esc(d)}</div></li>'
        for n, d in commentaries
    )
    write_page(
        "sections/shuruh/index.html",
        render_page_shell(
            base_url=base_url,
            rel_path="sections/shuruh/index.html",
            title=f"شروح مختصر التحرير التسعة (21,758 حاشية محرّرة) — {site_name}",
            description="عرض متقابل للنصوص الحرفية الكاملة لسبعة شروح أصيلة على مختصر التحرير بالإضافة إلى التحبير للمرداوي وإتحاف ذوي البصائر للنملة، على تسلسل المسائل [1]–[810] مع 21,758 حاشية محرّرة.",
            h1="5. شروح مختصر التحرير التسعة",
            subtitle="جمعٌ حرفيٌّ موثّق لسبعة شروح أصيلة على «مختصر التحرير» بالإضافة إلى خانتَي الاستزادة (التحبير وإتحاف ذوي البصائر)، مرتّبة على التسلسل الصافي [1]–[810] مع 21,758 حاشية محرّرة وبحث معمّق في النصوص والحواشي.",
            badge="القسم الخامس • 9 شروح • 21,758 حاشية محرّرة",
            interactive_hash="shuruh",
            interactive_cta="افتح الشروح التسعة التفاعلية ←",
            body_html=f"""<section class="space-y-3">
              <h2 class="text-base sm:text-lg font-extrabold m-0">قائمة الشروح التسعة المعتمدة</h2>
              <ul class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 list-none p-0 m-0">{sh_list_html}</ul>
            </section>""",
            breadcrumbs=[("الرئيسية", f"{base_url}/"), ("الشروح التسعة", f"{base_url}/sections/shuruh/")],
            build_ver=build_ver,
            site_name=site_name,
            author=author,
            og_image_path=og_image_path,
        ),
    )
    add_url("sections/shuruh", "0.9", "monthly")

    # 1.6 Tatawwur (تطور المسائل الأصولية — 12 مجلداً / 6,855 صفحة)
    tw_vols_html = "\n".join(
        f"""<article class="p-3.5 rounded-xl bg-[var(--card)] border border-[var(--border)] space-y-1">
          <div class="flex items-center justify-between gap-2 text-xs">
            <span class="font-bold text-[var(--primary)]">{esc(v.get('vol_label') or f"المجلد {v.get('vol')}")}</span>
            <span class="text-[var(--muted-foreground)]">{v.get('pages', 0)} صفحة</span>
          </div>
          <h2 class="text-sm font-bold m-0">{esc(v.get('subject') or v.get('title') or '')}</h2>
          <p class="text-xs text-[var(--muted-foreground)] m-0">{esc(v.get('subtitle') or '')}</p>
        </article>"""
        for v in tw_lib
    )
    write_page(
        "sections/tatawwur/index.html",
        render_page_shell(
            base_url=base_url,
            rel_path="sections/tatawwur/index.html",
            title=f"تطور المسائل الأصولية عند الحنابلة (24 مصدراً • 12 مجلداً PDF / 6,855 صفحة) — {site_name}",
            description="دراسة تاريخية استقرائية مقارنة لتطور المسائل الأصولية عند الحنابلة عبر 24 مصدراً حنبلياً و8,038 شاهداً نصياً موثقاً، مع طبعة تراثية في 12 مجلداً PDF بإجمالي 6,855 صفحة.",
            h1="6. تطور المسائل الأصولية عند الحنابلة",
            subtitle="دراسة تاريخية استقرائية مقارنة عبر 24 مصدراً حنبلياً أصيلاً من الإمام أحمد (ت 241 هـ) إلى ابن النجار الفتوحي (ت 972 هـ)، تضم 8,038 شاهداً نصياً موثقاً وتحليلاً رباعي المحاور، وطبعة تراثية في 12 مجلداً PDF بإجمالي 6,855 صفحة.",
            badge="القسم السادس • 24 مصدراً • 12 مجلداً PDF (6,855 ص)",
            interactive_hash="tatawwur",
            interactive_cta="افتح تطور المسائل التفاعلي ←",
            body_html=f"""<section class="space-y-3">
              <h2 class="text-base sm:text-lg font-extrabold m-0">المجلدات الاثنا عشر المطبوعة (PDF — 6,855 صفحة)</h2>
              <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">{tw_vols_html}</div>
            </section>""",
            breadcrumbs=[("الرئيسية", f"{base_url}/"), ("تطور المسائل الأصولية", f"{base_url}/sections/tatawwur/")],
            build_ver=build_ver,
            site_name=site_name,
            author=author,
            og_image_path=og_image_path,
        ),
    )
    add_url("sections/tatawwur", "0.9", "monthly")

    # 1.7 Glossary (معجم المصطلحات — dynamic from USUL_TERMS & terms_pdf/manifest.json)
    pdf_manifest_path = REPO_ROOT / "terms_pdf" / "manifest.json"
    pdf_manifest = json.loads(pdf_manifest_path.read_text(encoding="utf-8")) if pdf_manifest_path.exists() else {}
    terms_pdf_pages = int(pdf_manifest.get("pages") or 878)
    total_terms = len(terms)
    core_terms_count = sum(1 for t in terms if t.get("category") != "appendix_shared")
    appendix_terms_count = sum(1 for t in terms if t.get("category") == "appendix_shared")
    terms_by_id = {int(t["id"]): t for t in terms}

    terms_by_cat = {}
    for t in terms:
        c = t.get("category") or "editorial"
        terms_by_cat.setdefault(c, []).append(t)

    cat_cards = []
    for cat_key, (slug, label) in GLOSSARY_CAT_SLUGS.items():
        lst = terms_by_cat.get(cat_key, [])
        cat_cards.append(
            f"""<article class="p-4 rounded-xl bg-[var(--card)] border border-[var(--border)] space-y-1.5">
              <div class="flex items-center justify-between gap-2 text-xs">
                <span class="font-bold text-[var(--primary)]">{len(lst)} مصطلحاً</span>
                <a href="../../terms/{slug}/" class="text-[var(--link)] font-bold hover:underline">تصفح الباب ←</a>
              </div>
              <h2 class="text-sm sm:text-base font-bold m-0">{esc(label)}</h2>
            </article>"""
        )
    write_page(
        "sections/glossary/index.html",
        render_page_shell(
            base_url=base_url,
            rel_path="sections/glossary/index.html",
            title=f"الجامع للمصطلحات الأصولية — معجم المصطلحات الأصولية ({total_terms} مصطلحاً • {terms_pdf_pages} صفحة PDF) — {site_name}",
            description=f"معجم المصطلحات الأصولية في موسوعة الأصول الحنبلية: {total_terms} مصطلحاً أصولياً خالصاً ({core_terms_count} من مختصر التحرير وشروحه + {appendix_terms_count} في الملحق) مقترنة بـ {total_terms} ملخصاً موحّداً والمرادفات والفروق وكتاب PDF فاخر في {terms_pdf_pages} صفحة.",
            h1=f"7. المصطلحات — الجامع للمصطلحات الأصولية ({total_terms} مصطلحاً)",
            subtitle=f"استقصاء محقّق لـ {core_terms_count} مصطلحاً من متن «مختصر التحرير» وشروحه في عشرة أبواب + ملحق المصطلحات الأصولية المشتركة ({appendix_terms_count} مصطلحاً)، مقترناً بـ {total_terms} ملخصاً علمياً موحّداً وسجل المرادفات والألقاب وتحرير الفروق الدقيقة وطبعة PDF في مجلد واحد ({terms_pdf_pages} صفحة مع كشّاف المرادفات).",
            badge=f"القسم السابع • {total_terms} مصطلحاً • كتاب PDF ({terms_pdf_pages} ص)",
            interactive_hash="glossary",
            interactive_cta="افتح معجم المصطلحات التفاعلي ←",
            body_html=f"""<section class="space-y-3">
              <h2 class="text-base sm:text-lg font-extrabold m-0">أبواب معجم المصطلحات الأصولية (11 قسماً)</h2>
              <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">{''.join(cat_cards)}</div>
            </section>""",
            breadcrumbs=[("الرئيسية", f"{base_url}/"), ("معجم المصطلحات الأصولية", f"{base_url}/sections/glossary/")],
            build_ver=build_ver,
            site_name=site_name,
            author=author,
            og_image_path=og_image_path,
        ),
    )
    add_url("sections/glossary", "0.9", "monthly")

    # 1.8 Aalam & Masadir (104 أعلام • 33 مصدراً)
    scholars = aalam.get("scholars", [])
    sources = aalam.get("sources", [])
    scholars_html = "\n".join(
        f"""<li class="p-2.5 rounded-lg bg-[var(--card)] border border-[var(--card-border)] flex items-center justify-between gap-2 text-xs">
          <span><strong>{esc(s.get('indexName') or s.get('name'))}</strong> <span class="text-[var(--muted-foreground)]">{esc(s.get('deathHijri') or '')}</span></span>
          <a href="../../index.html#aalam/scholar/{esc(s.get('id'))}" class="text-[var(--link)] font-bold shrink-0 hover:underline">البطاقة ←</a>
        </li>"""
        for s in scholars
    )
    sources_html = "\n".join(
        f"""<li class="p-2.5 rounded-lg bg-[var(--card)] border border-[var(--card-border)] flex items-center justify-between gap-2 text-xs">
          <span><strong>{esc(b.get('indexName') or b.get('fullTitle'))}</strong> <span class="text-[var(--muted-foreground)]">— {esc(b.get('authorDisplay') or '')}</span></span>
          <a href="../../index.html#aalam/source/{esc(b.get('id'))}" class="text-[var(--link)] font-bold shrink-0 hover:underline">البطاقة ←</a>
        </li>"""
        for b in sources
    )
    write_page(
        "sections/aalam/index.html",
        render_page_shell(
            base_url=base_url,
            rel_path="sections/aalam/index.html",
            title=f"الأعلام والمصادر الأصولية الحنبلية (104 أعلام • 33 مصدراً) — {site_name}",
            description="جرد استقرائي لـ 104 أعلام أصوليين حنابلة و33 مصدراً أصولياً من كتاب التحبير شرح التحرير للمرداوي، مرتبطة مباشرة بمسائل مختصر التحرير [1]–[810].",
            h1="8. الأعلام والمصادر الأصولية الحنبلية",
            subtitle="جرد استقرائي موثّق لكتاب «التحبير شرح التحرير» للإمام علاء الدين المرداوي (ت 885 هـ) يضم 104 أعلام أصوليين حنابلة و33 مصدراً أصولياً (إجمالي 137 بطاقة) مرتبطة مباشرة بمسائل [1]–[810].",
            badge="القسم الثامن • 104 أعلام • 33 مصدراً",
            interactive_hash="aalam",
            interactive_cta="افتح فهرس الأعلام والمصادر ←",
            body_html=f"""<section class="space-y-4">
              <div class="space-y-2">
                <h2 class="text-base sm:text-lg font-extrabold m-0">المصادر الأصولية الحنبلية ({len(sources)} مصدراً)</h2>
                <ul class="grid grid-cols-1 md:grid-cols-2 gap-2 list-none p-0 m-0">{sources_html}</ul>
              </div>
              <div class="space-y-2">
                <h2 class="text-base sm:text-lg font-extrabold m-0">الأعلام الأصوليون الحنابلة ({len(scholars)} علماً)</h2>
                <ul class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 list-none p-0 m-0">{scholars_html}</ul>
              </div>
            </section>""",
            breadcrumbs=[("الرئيسية", f"{base_url}/"), ("الأعلام والمصادر", f"{base_url}/sections/aalam/")],
            build_ver=build_ver,
            site_name=site_name,
            author=author,
            og_image_path=og_image_path,
        ),
    )
    add_url("sections/aalam", "0.9", "monthly")

    # ==================== 2. LIGHTWEIGHT MASAIL ENTRY POINTS (12 BOOKS COVERING ALL 810 ISSUES) ====================
    for b in books:
        bi = int(b["book_index"])
        b_title = clean_ws(b.get("book_or_bab") or f"الباب {bi}")
        s_iss, e_iss = b.get("start_issue", ""), b.get("end_issue", "")
        chapters_blocks = []
        for ch in b.get("chapters", []):
            ch_title = clean_ws(ch.get("chapter_or_fasl") or "")
            iss_rows = []
            for iss in ch.get("issues", []):
                num = iss.get("issue_number")
                ititle = clean_ws(iss.get("title") or f"المسألة [{num}]")
                iss_rows.append(
                    f"""<li class="p-2.5 rounded-lg bg-[var(--content)]/60 border border-[var(--card-border)] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1.5 text-xs">
                      <span><strong class="text-[var(--primary)]">[{num}]</strong> {esc(ititle)}</span>
                      <span class="flex items-center gap-2 shrink-0 font-semibold">
                        <a href="../../index.html#sharh/{num}" class="text-[var(--link)] hover:underline">الشرح الكبير</a>
                        <span class="text-[var(--border)]">|</span>
                        <a href="../../index.html#shuruh/{num}" class="text-[var(--chart-1)] hover:underline">الشروح التسعة</a>
                        <span class="text-[var(--border)]">|</span>
                        <a href="../../index.html#tatawwur/{num}" class="text-[var(--chart-3)] hover:underline">التطور</a>
                      </span>
                    </li>"""
                )
            chapters_blocks.append(
                f"""<section class="bg-[var(--card)] border border-[var(--border)] rounded-2xl p-4 space-y-2.5">
                  <h2 class="text-sm sm:text-base font-extrabold text-[var(--foreground)] m-0">{esc(ch_title)}</h2>
                  <ul class="space-y-1.5 list-none p-0 m-0">{''.join(iss_rows)}</ul>
                </section>"""
            )

        b_issue_cnt = b.get("issue_count", b.get("total_issues", 0))
        rel_p = f"masail/book-{bi:02d}/index.html"
        write_page(
            rel_p,
            render_page_shell(
                base_url=base_url,
                rel_path=rel_p,
                title=f"الباب {bi}: {b_title} — {site_name}",
                description=f"فهرس مسائل الباب {bi} ({b_title}) من متن مختصر التحرير ({b_issue_cnt} مسألة) بروابط مباشرة إلى الشرح الكبير على مختصر التحرير والشروح التسعة وتطور المسائل الأصولية.",
                h1=f"الباب {bi}: {b_title}",
                subtitle=f"فهرس مفهرس لجميع مسائل هذا الباب ({b_issue_cnt} مسألة في {len(b.get('chapters', []))} فصول)، مع دخول مباشر لكل مسألة في الشرح الكبير على مختصر التحرير والشروح التسعة وتطور المسائل.",
                badge=f"مسائل مختصر التحرير • {b_issue_cnt} مسألة",
                interactive_hash=f"sharh/{s_iss}",
                interactive_cta=f"اقرأ الباب {bi} في الشرح الكبير ←",
                body_html="\n".join(chapters_blocks),
                breadcrumbs=[
                    ("الرئيسية", f"{base_url}/"),
                    ("الشرح الكبير على مختصر التحرير", f"{base_url}/sections/sharh/"),
                    (f"الباب {bi}: {b_title}", f"{base_url}/masail/book-{bi:02d}/"),
                ],
                build_ver=build_ver,
                site_name=site_name,
                author=author,
                og_image_path=og_image_path,
            ),
        )
        add_url(f"masail/book-{bi:02d}", "0.8", "monthly")

    # ==================== 3. LIGHTWEIGHT GLOSSARY ENTRY POINTS (11 CATEGORIES COVERING ALL 500 TERMS) ====================
    for cat_key, (slug, label) in GLOSSARY_CAT_SLUGS.items():
        lst = terms_by_cat.get(cat_key, [])
        term_articles = []
        for t in lst:
            tid = int(t["id"])
            syns = []
            for s in (t.get("synonyms") or []):
                lbl = clean_ws(s.get("label") if isinstance(s, dict) else s)
                sch = clean_ws(s.get("school") or "") if isinstance(s, dict) else ""
                if lbl:
                    syns.append(f"{lbl} ({sch})" if sch else lbl)
            syn_block = (
                f'<div class="text-[11px] text-[var(--primary)] font-semibold">يُطلق عليه أيضاً: {esc(" • ".join(syns))}</div>'
                if syns else ""
            )
            dist = clean_ws(t.get("distinctionNote") or "")
            dist_block = (
                f'<p class="text-[11px] text-[var(--foreground)] bg-[var(--content)] rounded-lg px-2.5 py-1.5 prose-ar m-0"><strong>تحرير الفرق:</strong> {esc(trunc(dist, 220))}</p>'
                if dist else ""
            )
            see_refs = [
                int(x) for x in (t.get("seeAlso") or [])
                if str(x).isdigit() and int(x) in terms_by_id and int(x) != tid
            ]
            see_block = (
                '<div class="flex items-center gap-1.5 flex-wrap text-[11px] pt-1"><span class="text-[var(--muted-foreground)] font-semibold">انظر أيضاً:</span> '
                + " ".join(
                    f'<a href="../../index.html#glossary/{rid}" class="text-[var(--link)] font-bold hover:underline">#{rid} {esc(clean_ws(terms_by_id[rid].get("term")))}</a>'
                    for rid in see_refs
                )
                + "</div>"
                if see_refs else ""
            )
            term_articles.append(
                f"""<article id="term-{tid}" class="p-3.5 rounded-xl bg-[var(--card)] border border-[var(--border)] space-y-1.5">
              <div class="flex items-center justify-between gap-2">
                <h2 class="text-sm sm:text-base font-bold text-[var(--foreground)] m-0">#{tid} — {esc(t.get('term'))}</h2>
                <a href="../../index.html#glossary/{tid}" class="text-xs text-[var(--link)] font-bold shrink-0 hover:underline">افتح البطاقة ←</a>
              </div>
              {syn_block}
              <p class="text-xs text-[var(--muted-foreground)] prose-ar m-0">{esc(trunc(t.get('definition') or t.get('bookText') or '', 220))}</p>
              {dist_block}
              {see_block}
            </article>"""
            )
        items_html = "\n".join(term_articles)
        rel_p = f"terms/{slug}/index.html"
        write_page(
            rel_p,
            render_page_shell(
                base_url=base_url,
                rel_path=rel_p,
                title=f"مصطلحات {label} ({len(lst)} مصطلحاً) — الجامع للمصطلحات الأصولية — {site_name}",
                description=f"فهرس وتعريفات ومرادفات {len(lst)} مصطلحاً أصولياً في باب «{label}» ضمن الجامع للمصطلحات الأصولية في موسوعة الأصول الحنبلية.",
                h1=f"مصطلحات {label}",
                subtitle=f"يضم هذا الباب {len(lst)} مصطلحاً أصولياً محرّراً من متن «مختصر التحرير» وشروحه والكتب المصطلحية، مع المرادفات والألقاب وتحرير الفروق وربط مباشر ببطاقة كل مصطلح وملخصه الموحّد ومصادره في النسخة التفاعلية.",
                badge=f"الجامع للمصطلحات الأصولية • {len(lst)} مصطلحاً",
                interactive_hash="glossary",
                interactive_cta="افتح معجم المصطلحات التفاعلي ←",
                body_html=f'<section class="grid grid-cols-1 md:grid-cols-2 gap-3">{items_html}</section>',
                breadcrumbs=[
                    ("الرئيسية", f"{base_url}/"),
                    ("معجم المصطلحات الأصولية", f"{base_url}/sections/glossary/"),
                    (label, f"{base_url}/terms/{slug}/"),
                ],
                build_ver=build_ver,
                site_name=site_name,
                author=author,
                og_image_path=og_image_path,
            ),
        )
        add_url(f"terms/{slug}", "0.8", "monthly")

    # ==================== 4. ROBOTS.TXT ====================
    robots_txt = f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n"
    (REPO_ROOT / "robots.txt").write_text(robots_txt, encoding="utf-8")

    # ==================== 5. SITEMAP.XML ====================
    url_nodes = "\n".join(
        f"""  <url>
    <loc>{esc(loc)}</loc>
    <lastmod>{today}</lastmod>
    <changefreq>{freq}</changefreq>
    <priority>{prio}</priority>
  </url>"""
        for loc, prio, freq in sitemap_urls
    )
    sitemap_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{url_nodes}
</urlset>
"""
    (REPO_ROOT / "sitemap.xml").write_text(sitemap_xml, encoding="utf-8")

    print(
        f"SEO build complete for BASE_URL={base_url}\n"
        f"  - robots.txt written\n"
        f"  - 8 section pages in sections/\n"
        f"  - {len(books)} masail entry pages in masail/\n"
        f"  - {len(GLOSSARY_CAT_SLUGS)} glossary category pages in terms/\n"
        f"  - sitemap.xml updated with {len(sitemap_urls)} URLs"
    )


if __name__ == "__main__":
    main()
