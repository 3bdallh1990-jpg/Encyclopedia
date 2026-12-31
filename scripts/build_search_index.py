#!/usr/bin/env python3
"""
بناء فهرس البحث الشامل الخفيف والمضغوط (data/global-search-index.js)
لموسوعة الأصول الحنبلية.

يجمع العناوين والكلمات المفتاحية والمعرّفات فقط من جميع الأقسام الثمانية
ليُحمَّل عند البحث فقط، مع تأجيل تحميل النصوص الكاملة حتى اختيار النتيجة.
"""

import json
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_FILE = REPO_ROOT / "data" / "global-search-index.js"


def strip_fn_tokens(text: str) -> str:
    return re.sub(r"\{\{FN:[0-9٠-٩]+\}\}", "", str(text or "")).strip()


def clean_ws(text: str) -> str:
    return re.sub(r"\s+", " ", strip_fn_tokens(text)).strip()


def strip_diacritics(text: str) -> str:
    return re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]", "", clean_ws(text))


def trunc(text: str, limit: int, plain: bool = False) -> str:
    s = strip_diacritics(text) if plain else clean_ws(text)
    if len(s) <= limit:
        return s
    return s[: limit - 1].rstrip() + "…"


def load_js_globals() -> dict:
    """Load the source JS data files via Node to extract structured JSON reliably."""
    node_code = r"""
global.window = {};
require('./data/mutairi_810/bundles/manifest.js');
require('./data/shuruh_810/manifest.js');
require('./data/tatawwur_810/manifest.js');
require('./data/usul-terms-data.js');
require('./data/nizam-usul-data.js');
require('./data/haqiba-nazm-data.js');
require('./data/tahbir-aalam-masadir-data.js');
const payload = {
  mutairi: window.MUTAIRI_810_MANIFEST || null,
  shuruh: window.SHURUH_810_MANIFEST || null,
  tatawwur: window.TATAWWUR_810_MANIFEST || null,
  terms: window.USUL_TERMS || [],
  termAliases: window.USUL_TERM_ALIASES || {},
  nizam: window.NIZAM_USUL_DATA || null,
  haqiba: window.HAQIBA_NAZM_DATA || null,
  aalam: window.TAHBIR_AALAM_MASADIR_DATA || null,
};
process.stdout.write(JSON.stringify(payload));
"""
    raw = subprocess.run(
        ["node", "-e", node_code],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(raw)


def build_index() -> dict:
    src = load_js_globals()

    # 1. Unified Issues index [intro, 1..810, outro] shared by Sharh, Shuruh, and Tatawwur
    books_lookup = []
    chapters_lookup = []
    book_id_to_idx = {}
    chap_key_to_idx = {}

    shuruh_avail = {}
    shuruh_m = src.get("shuruh") or {}
    if shuruh_m.get("intro"):
        shuruh_avail["intro"] = int(shuruh_m["intro"].get("available_count", 1) or 1)
    if shuruh_m.get("outro"):
        shuruh_avail["outro"] = int(shuruh_m["outro"].get("available_count", 1) or 1)
    for b in shuruh_m.get("books", []):
        for ch in b.get("chapters", []):
            for iss in ch.get("issues", []):
                k = str(iss.get("issue_number") or iss.get("key") or "")
                if k:
                    shuruh_avail[k] = int(iss.get("available_count", 0) or 0)

    tatawwur_meta = {}
    tw_m = src.get("tatawwur") or {}
    for rec in tw_m.get("issues", []) or tw_m.get("records", []) or []:
        k = str(rec.get("key") or rec.get("issue_number") or "")
        if k:
            tatawwur_meta[k] = (
                1 if rec.get("covered") or rec.get("entries_count", 0) else 0,
                int(rec.get("entries_count", 0) or 0),
            )
    for b in tw_m.get("books", []):
        for ch in b.get("chapters", []):
            for iss in ch.get("issues", []):
                k = str(iss.get("key") or iss.get("issue_number") or "")
                if k:
                    cnt = int(iss.get("entries_count", iss.get("primary_entries_count", 0)) or 0)
                    tatawwur_meta[k] = (1 if (cnt > 0 or iss.get("covered")) else 0, cnt)

    issues = []
    mut = src.get("mutairi") or {}

    def get_book_idx(name: str) -> int:
        n = clean_ws(name)
        if n not in book_id_to_idx:
            book_id_to_idx[n] = len(books_lookup)
            books_lookup.append(n)
        return book_id_to_idx[n]

    def get_chap_idx(name: str) -> int:
        n = clean_ws(name)
        if n not in chap_key_to_idx:
            chap_key_to_idx[n] = len(chapters_lookup)
            chapters_lookup.append(n)
        return chap_key_to_idx[n]

    if mut.get("intro"):
        intro = mut["intro"]
        bi = get_book_idx("مقدمة المتن")
        ci = get_chap_idx("خطبة مختصر التحرير")
        tw_c, tw_n = tatawwur_meta.get("intro", (1, 0))
        issues.append([
            "intro",
            clean_ws(intro.get("title") or "مقدمة المتن: خطبة مختصر التحرير"),
            bi,
            ci,
            "",
            shuruh_avail.get("intro", 1),
            tw_c,
            tw_n,
        ])

    for b in mut.get("books", []):
        b_name = b.get("book_or_bab") or b.get("book_title") or f"الباب {b.get('book_index', '')}"
        bi = get_book_idx(b_name)
        for ch in b.get("chapters", []):
            ch_name = ch.get("chapter_or_fasl") or ch.get("chapter_title") or ""
            ci = get_chap_idx(ch_name)
            for iss in ch.get("issues", []):
                k = str(iss.get("issue_number"))
                title = clean_ws(iss.get("title") or f"المسألة [{k}]")
                marginal = clean_ws(iss.get("mutairi_marginal_title") or "")
                if marginal == title:
                    marginal = ""
                tw_c, tw_n = tatawwur_meta.get(k, (0, 0))
                issues.append([
                    k,
                    title,
                    bi,
                    ci,
                    trunc(marginal, 70) if marginal else "",
                    shuruh_avail.get(k, 0),
                    tw_c,
                    tw_n,
                ])

    if mut.get("outro"):
        outro = mut["outro"]
        bi = get_book_idx("خاتمة الكتاب")
        ci = get_chap_idx("خاتمة مختصر التحرير")
        tw_c, tw_n = tatawwur_meta.get("outro", (1, 0))
        issues.append([
            "outro",
            clean_ws(outro.get("title") or "خاتمة الكتاب"),
            bi,
            ci,
            "",
            shuruh_avail.get("outro", 1),
            tw_c,
            tw_n,
        ])

    # 2. Glossary Terms (485 terms: [id, term, catIdx, short keyword snippet, synonyms[]])
    raw_aliases = src.get("termAliases") or {}
    retired_by_target = {}
    compact_aliases = {}
    for old_id, info in raw_aliases.items():
        if not isinstance(info, dict):
            continue
        target_id = info.get("redirectTo")
        retired_title = clean_ws(info.get("retiredTitle") or "")
        compact_aliases[str(old_id)] = {
            "redirectTo": int(target_id) if target_id is not None else None,
            "archived": bool(info.get("archived")),
            "retiredTitle": retired_title,
            "targetTitle": clean_ws(info.get("targetTitle") or ""),
        }
        if target_id is not None and retired_title:
            retired_by_target.setdefault(int(target_id), []).append(retired_title)

    term_cats = []
    term_cat_map = {}
    terms_list = []
    for t in src.get("terms", []):
        cat_label = clean_ws(t.get("categoryLabel") or "")
        if cat_label not in term_cat_map:
            term_cat_map[cat_label] = len(term_cats)
            term_cats.append(cat_label)
        kw = trunc(t.get("definition") or t.get("bookText") or "", 70, plain=True)
        tid = int(t["id"])
        syns = []
        seen_syn = set()
        for s in (t.get("synonyms") or []):
            lbl = clean_ws(s.get("label") if isinstance(s, dict) else s)
            k_norm = strip_diacritics(lbl)
            if lbl and k_norm not in seen_syn:
                seen_syn.add(k_norm)
                syns.append(lbl)
        for r_lbl in retired_by_target.get(tid, []):
            k_norm = strip_diacritics(r_lbl)
            if r_lbl and k_norm not in seen_syn:
                seen_syn.add(k_norm)
                syns.append(r_lbl)
        terms_list.append([tid, clean_ws(t.get("term") or ""), term_cat_map[cat_label], kw, syns])

    # 3. Nizam Articles (784 articles: id, short text snippet)
    nizam_list = []
    for a in (src.get("nizam") or {}).get("articles", []):
        nizam_list.append([int(a["id"]), trunc(a.get("text") or "", 85, plain=True)])

    # 4. Haqiba (verses, lessons, fayd units, hashiya topics)
    hq_sec = (src.get("haqiba") or {}).get("sections", {})
    hq_axes = []
    hq_axis_map = {}
    hq_verses = []
    for v in (hq_sec.get("nazm") or {}).get("verses", []):
        ax = clean_ws(v.get("axis") or "النظم الصغير")
        if ax not in hq_axis_map:
            hq_axis_map[ax] = len(hq_axes)
            hq_axes.append(ax)
        hq_verses.append([int(v["num"]), clean_ws(v.get("sadr") or ""), clean_ws(v.get("ajuz") or ""), hq_axis_map[ax]])

    hq_lessons = []
    for l in (hq_sec.get("sharh_mazji") or {}).get("lessons", []):
        heads = " • ".join(
            clean_ws(s.get("sideHeading") or "")
            for s in (l.get("segments") or [])
            if clean_ws(s.get("sideHeading") or "")
        )
        hq_lessons.append([
            int(l["lessonNum"]),
            clean_ws(l.get("lessonTitle") or ""),
            clean_ws(l.get("topicTitle") or ""),
            trunc(heads, 80, plain=True),
        ])

    hq_fayd = []
    for u in (hq_sec.get("fayd_alkhabir") or {}).get("units", []):
        hq_fayd.append([
            int(u["id"]),
            clean_ws(u.get("title") or ""),
            str(u.get("bookPageStart") or ""),
        ])

    hq_hashiya = []
    for e in (hq_sec.get("hashiya") or {}).get("entries", []):
        hq_hashiya.append([
            int(e.get("lessonNum") or 0),
            trunc(e.get("targetPhrase") or e.get("usulTopic") or f"حاشية #{e.get('id')}", 75, plain=True),
            clean_ws(e.get("lessonTitle") or ""),
            trunc(e.get("usulTopic") or "", 50, plain=True),
        ])

    # 5. Aalam & Masadir (104 scholars + 33 sources)
    aalam_list = []
    aa = src.get("aalam") or {}
    for s in aa.get("scholars", []):
        aliases = " ".join(s.get("aliases") or [])
        sub = clean_ws(f"{s.get('era') or ''} {s.get('deathHijri') or ''}")
        aalam_list.append([
            0,  # scholar
            str(s.get("id") or ""),
            clean_ws(s.get("indexName") or s.get("name") or ""),
            trunc(sub or clean_ws(s.get("fullName") or ""), 75),
            trunc(f"{s.get('fullName') or ''} {aliases}", 85, plain=True),
        ])
    for b in aa.get("sources", []):
        shorts = " ".join(b.get("tahbirShortNames") or [])
        sub = clean_ws(f"مصدر أصولي حنبلي ({b.get('status') or ''}) — {b.get('authorDisplay') or ''}")
        aalam_list.append([
            1,  # source
            str(b.get("id") or ""),
            clean_ws(b.get("indexName") or b.get("fullTitle") or ""),
            trunc(sub, 85),
            trunc(f"{b.get('fullTitle') or ''} {shorts} {b.get('authorDisplay') or ''}", 85, plain=True),
        ])

    return {
        "v": 2,
        "books": books_lookup,
        "chapters": chapters_lookup,
        "issues": issues,
        "termCats": term_cats,
        "terms": terms_list,
        "termAliases": compact_aliases,
        "nizam": nizam_list,
        "hqAxes": hq_axes,
        "hqVerses": hq_verses,
        "hqLessons": hq_lessons,
        "hqFayd": hq_fayd,
        "hqHashiya": hq_hashiya,
        "aalam": aalam_list,
    }


def main() -> None:
    idx = build_index()
    payload = json.dumps(idx, ensure_ascii=False, separators=(",", ":"))
    OUT_FILE.write_text(
        f"/* فهرس البحث الشامل الخفيف — يولّد تلقائياً عبر scripts/build_search_index.py */\nwindow.GLOBAL_SEARCH_INDEX={payload};\n",
        encoding="utf-8",
    )
    sz = OUT_FILE.stat().st_size
    print(
        f"Built {OUT_FILE.relative_to(REPO_ROOT)}: {sz/1024:.1f} KB | "
        f"issues={len(idx['issues'])}, terms={len(idx['terms'])}, nizam={len(idx['nizam'])}, "
        f"hq_verses={len(idx['hqVerses'])}, hq_lessons={len(idx['hqLessons'])}, "
        f"hq_fayd={len(idx['hqFayd'])}, hq_hashiya={len(idx['hqHashiya'])}, aalam={len(idx['aalam'])}"
    )


if __name__ == "__main__":
    main()
