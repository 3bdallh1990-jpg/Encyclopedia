#!/usr/bin/env python3
"""
Turath & Shamela verbatim source fetcher and issue dossier builder for
موسوعة الأصول الحنبلية (Encyclopedia).

Provides direct cached access to the 3 primary commentaries and 6 supporting
Hanbali Usul sources via api.turath.io (which mirrors Shamela editions with
exact printed volume & page mappings).
"""

import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

REPO_DIR = "/home/antigravity/3bdallh1990-jpg/Encyclopedia"
SCRATCH_DIR = os.environ.get(
    "ENCYCLOPEDIA_SCRATCH",
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/64ce51ad-b69a-4733-9b6e-6eaae6593eab/scratch",
)
CACHE_DIR = os.path.join(SCRATCH_DIR, "turath_cache")
DOSSIER_DIR = os.path.join(SCRATCH_DIR, "dossiers")
os.makedirs(CACHE_DIR, exist_ok=True)
os.makedirs(DOSSIER_DIR, exist_ok=True)

BOOKS = {
    "kawkab": {"id": 12019, "name": "شرح الكوكب المنير", "author": "ابن النجار الفتوحي"},
    "tahbir": {"id": 6336, "name": "التحبير شرح التحرير", "author": "علاء الدين المرداوي"},
    "dhukhr": {"id": 250, "name": "الذخر الحرير بشرح مختصر التحرير", "author": "أحمد بن عبدالله البعلي"},
    "tahrir": {"id": 16983, "name": "تحرير المنقول وتهذيب علم الأصول", "author": "علاء الدين المرداوي"},
    "uddah": {"id": 22793, "name": "العدة في أصول الفقه", "author": "القاضي أبو يعلى"},
    "tamhid": {"id": 14103, "name": "التمهيد في أصول الفقه", "author": "أبو الخطاب الكلوذاني"},
    "wadih": {"id": 122232, "name": "الواضح في أصول الفقه", "author": "أبو الوفاء ابن عقيل"},
    "musawwadah": {"id": 11814, "name": "المسودة في أصول الفقه", "author": "آل تيمية"},
    "ibn_muflih": {"id": 122256, "name": "أصول الفقه لابن مفلح", "author": "شمس الدين محمد بن مفلح المقدسي"},
    "tufi": {"id": 10781, "name": "شرح مختصر الروضة", "author": "نجم الدين الطوفي"},
    "muhadhdhab": {"id": 21529, "name": "المهذب في علم أصول الفقه المقارن", "author": "عبدالكريم النملة"},
}

HEADERS = {"User-Agent": "Mozilla/5.0 (Encyclopedia-Usul-Research/1.0)"}


import threading

_RATE_LOCK = threading.Lock()
_LAST_REQ_TS = 0.0


def _http_get_text(url: str, timeout: int = 12) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def _http_get_json(url: str, retries: int = 2, timeout: int = 10) -> dict:
    global _LAST_REQ_TS
    last_err = None
    for attempt in range(retries):
        try:
            with _RATE_LOCK:
                now = time.time()
                wait = 0.25 - (now - _LAST_REQ_TS)
                if wait > 0:
                    time.sleep(wait)
                _LAST_REQ_TS = time.time()
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            last_err = e
            if "429" in str(e):
                time.sleep(1.5 * (attempt + 1))
            else:
                time.sleep(0.4)
    raise RuntimeError(f"Failed GET {url}: {last_err}")


def clean_turath_html(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"<span[^>]*class=\"hamesh\"[^>]*>.*?</span>", "", text, flags=re.S)
    text = re.sub(r"<p[^>]*class=\"hamesh\"[^>]*>.*?</p>", "", text, flags=re.S)
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"</p>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def get_book_index(book_key: str) -> dict:
    bid = BOOKS[book_key]["id"]
    path = os.path.join(CACHE_DIR, f"index_{bid}.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    data = _http_get_json(f"https://api.turath.io/book?id={bid}&include=indexes&ver=3", retries=4, timeout=20)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return data


def _fetch_shamela_page(bid: int, pg: int) -> str:
    try:
        raw = _http_get_text(f"https://shamela.ws/book/{bid}/{pg}", timeout=10)
        m = re.search(r"<div[^>]*class=\"nass[^\"]*\"[^>]*>(.*?)</div>\s*<div", raw, re.S)
        if not m:
            m = re.search(r"<div[^>]*class=\"nass[^\"]*\"[^>]*>(.*?)</div>", raw, re.S)
        if m:
            return clean_turath_html(m.group(1))
    except Exception:
        pass
    return ""


def get_page_by_pg(book_key: str, pg: int, vol_hint: str = "1", page_hint: str = "") -> dict:
    bid = BOOKS[book_key]["id"]
    pdir = os.path.join(CACHE_DIR, f"pages_{bid}")
    os.makedirs(pdir, exist_ok=True)
    path = os.path.join(pdir, f"{pg}.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    # 1. Fast Cloudflare-cached Shamela page first (zero 429s)
    text = _fetch_shamela_page(bid, pg)
    vol, page_str, headings = str(vol_hint), str(page_hint), []

    # 2. Fallback to Turath API if Shamela returned empty
    if not text:
        try:
            data = _http_get_json(f"https://api.turath.io/page?book_id={bid}&pg={pg}&ver=3", retries=2, timeout=10)
            meta = json.loads(data["meta"]) if isinstance(data.get("meta"), str) else (data.get("meta") or {})
            vol = str(meta.get("vol", vol_hint))
            page_str = str(meta.get("page", page_hint))
            headings = meta.get("headings", [])
            text = clean_turath_html(data.get("text", ""))
        except Exception:
            return None

    if not text:
        return None
    out = {
        "pg": pg,
        "vol": vol,
        "page": page_str,
        "headings": headings,
        "text": text,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    return out


def get_printed_page(book_key: str, vol: str, page: int):
    idx = get_book_index(book_key).get("indexes", {})
    p2p = idx.get("print_pg_to_pg", {})
    pg = p2p.get(f"{vol},{page}")
    if pg is None and vol == "1":
        pg = p2p.get(f",{page}")
    if pg is None:
        return None
    return get_page_by_pg(book_key, int(pg), vol_hint=str(vol), page_hint=str(page))


def search_book(book_key: str, query: str, limit: int = 3) -> list:
    bid = BOOKS[book_key]["id"]
    q = urllib.parse.quote(query)
    try:
        res = _http_get_json(f"https://api.turath.io/search?q={q}&book_id={bid}&ver=3", retries=1, timeout=8)
    except Exception:
        return []
    hits = []
    for item in res.get("data", [])[:limit]:
        meta = json.loads(item["meta"]) if isinstance(item.get("meta"), str) else (item.get("meta") or {})
        hits.append({
            "book": BOOKS[book_key]["name"],
            "vol": meta.get("vol", "1"),
            "page": meta.get("page", ""),
            "headings": meta.get("headings", []),
            "text": clean_turath_html(item.get("text", "")),
        })
    return hits


def load_all_issues() -> list:
    with open(os.path.join(REPO_DIR, "index.html"), "r", encoding="utf-8") as f:
        text = f.read()
    start = text.find("const ISSUES = ")
    issues, _ = json.JSONDecoder().raw_decode(text, start + len("const ISSUES = "))
    return issues


def strip_diacritics(s: str) -> str:
    return re.sub(r"[\u064B-\u065F\u0670\u0640]", "", s)


def parse_ref_pages(ref_str: str):
    """Extract (book_key, [(vol, start_p, end_p), ...]) from a ref string."""
    key = None
    if "شرح الكوكب المنير" in ref_str:
        key = "kawkab"
    elif "التحبير" in ref_str:
        key = "tahbir"
    elif "الذخر الحرير" in ref_str:
        key = "dhukhr"
    elif "العدة" in ref_str:
        key = "uddah"
    elif "التمهيد" in ref_str:
        key = "tamhid"
    elif "الواضح" in ref_str:
        key = "wadih"
    elif "المسودة" in ref_str:
        key = "musawwadah"
    elif "شرح مختصر الروضة" in ref_str:
        key = "tufi"
    elif "المهذب" in ref_str:
        key = "muhadhdhab"
    if not key:
        return None, []

    ranges = []
    # 1. Match direct ج3 ص1455–1505 or ج2، ص187–206
    for m in re.finditer(r"ج\s*(\d+)\s*[،,]?\s*ص\s*(\d+)(?:\s*[–\-]\s*(\d+))?", ref_str):
        v, p1, p2 = m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))
        ranges.append((v, p1, p2))
    # 2. Match vol/start-end or vol/page (e.g. 3/1455–1505)
    if not ranges:
        for m in re.finditer(r"(\d+)\s*/\s*(\d+)(?:\s*[–\-]\s*(\d+))?", ref_str):
            v, p1, p2 = m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))
            ranges.append((v, p1, p2))
    # 3. Match ص Y-Z (using جX if present earlier in ref_str, else vol "1")
    if not ranges:
        vol_m = re.search(r"ج\s*(\d+)", ref_str)
        vol_hint = vol_m.group(1) if vol_m else "1"
        for m in re.finditer(r"ص\s*(\d+)(?:\s*[–\-]\s*(\d+))?", ref_str):
            p1, p2 = int(m.group(1)), int(m.group(2) or m.group(1))
            ranges.append((vol_hint, p1, p2))
    return key, ranges


def find_matn_pages_in_book(book_key: str, matn: str, max_hits: int = 5) -> list:
    """Search Turath using distinctive phrases from the matn to locate exact commentary pages."""
    clean = strip_diacritics(matn)
    clean = re.sub(r"[«»\"'\(\)\[\]،؛\.:\-—؟!]", " ", clean)
    words = [w for w in clean.split() if len(w) >= 3]
    if not words:
        return []
    anchors = []
    n = len(words)
    for pos in [0, n // 3, (2 * n) // 3]:
        chunk = " ".join(words[pos:pos + 4])
        if chunk and chunk not in anchors:
            anchors.append(chunk)
    seen_pages = set()
    results = []
    for a in anchors:
        for h in search_book(book_key, a, limit=2):
            sig = (h["vol"], h["page"])
            if sig not in seen_pages:
                seen_pages.add(sig)
                results.append(h)
                if len(results) >= max_hits:
                    return results
    return results


def build_issue_dossier(issue: dict, force: bool = False) -> dict:
    iid = issue["id"]
    out_path = os.path.join(DOSSIER_DIR, f"issue_{iid:03d}.json")
    if os.path.exists(out_path) and not force:
        with open(out_path, "r", encoding="utf-8") as f:
            return json.load(f)

    dossier = {
        "issueId": iid,
        "title": issue["title"],
        "shortTitle": issue["shortTitle"],
        "matn": issue["matn"],
        "refs": issue.get("refs", []),
        "kawkab_pages": [],
        "tahbir_pages": [],
        "dhukhr_pages": [],
        "supporting_hits": [],
    }

    # 1. Fetch referenced pages for BOTH primary commentaries and supporting Hanbali books via fast Shamela cache
    seen_support = set()
    for ref in issue.get("refs", []):
        bkey, ranges = parse_ref_pages(ref)
        if not bkey or not ranges:
            continue
        is_primary = bkey in ("kawkab", "tahbir", "dhukhr")
        max_sample = 5 if is_primary else 2
        target_list = dossier[f"{bkey}_pages"] if is_primary else dossier["supporting_hits"]
        seen = {(str(p["vol"]), str(p["page"])) for p in target_list} if is_primary else seen_support
        for vol, p1, p2 in ranges:
            span = p2 - p1 + 1
            if span <= max_sample:
                pages_to_fetch = list(range(p1, p2 + 1))
            else:
                step = max(1, span // (max_sample - 1)) if max_sample > 1 else 1
                pages_to_fetch = list(range(p1, p2 + 1, step))[:max_sample - 1]
                if p2 not in pages_to_fetch:
                    pages_to_fetch.append(p2)
            for pnum in pages_to_fetch:
                sig = (bkey, str(vol), str(pnum)) if not is_primary else (str(vol), str(pnum))
                if sig in seen:
                    continue
                pg_obj = get_printed_page(bkey, vol, pnum)
                if pg_obj and pg_obj.get("text"):
                    seen.add(sig)
                    if is_primary:
                        target_list.append({
                            "vol": pg_obj["vol"],
                            "page": pg_obj["page"],
                            "text": pg_obj["text"][:2200],
                        })
                    else:
                        target_list.append({
                            "book": BOOKS[bkey]["name"],
                            "vol": pg_obj["vol"],
                            "page": pg_obj["page"],
                            "text": pg_obj["text"][:1500],
                        })

    # 2. Matn-anchored hits only if ref lookup yielded < 2 pages for a primary commentary
    for bkey in ("kawkab", "tahbir", "dhukhr"):
        target_list = dossier[f"{bkey}_pages"]
        if len(target_list) >= 2:
            continue
        seen = {(str(p["vol"]), str(p["page"])) for p in target_list}
        for h in find_matn_pages_in_book(bkey, issue["matn"], max_hits=2):
            sig = (str(h["vol"]), str(h["page"]))
            if sig not in seen:
                seen.add(sig)
                target_list.append({
                    "vol": h["vol"],
                    "page": h["page"],
                    "text": h["text"][:1800],
                })

    # 3. Search supporting Hanbali Usul books only if direct ref fetch yielded < 2 supporting hits
    if len(dossier["supporting_hits"]) < 2:
        clean_title = strip_diacritics(issue["shortTitle"])
        clean_title = re.sub(r"[\(\)«»،؛\.:\-—]", " ", clean_title)
        stopwords = {"حكم", "حقيقة", "أقسام", "فصل", "باب", "بيان", "تتمة", "مسألة", "معاني", "شروط", "أحكام"}
        terms = [w for w in clean_title.split() if len(w) >= 3 and w not in stopwords]
        kw = " ".join(terms[:2]) if terms else " ".join(clean_title.split()[:2])
        if kw:
            for bkey in ("uddah", "tamhid", "musawwadah", "tufi"):
                hits = search_book(bkey, kw, limit=1)
                for h in hits:
                    dossier["supporting_hits"].append({
                        "book": h["book"],
                        "vol": h["vol"],
                        "page": h["page"],
                        "text": h["text"][:1200],
                    })

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(dossier, f, ensure_ascii=False, indent=2)
    return dossier


def main():
    if len(sys.argv) < 2:
        print("Usage:")
        print("  turath_helper.py dossier <start_id> <end_id>")
        print("  turath_helper.py page <book_key> <vol> <page>")
        print("  turath_helper.py search <book_key> <query> [limit]")
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "dossier":
        s_id = int(sys.argv[2])
        e_id = int(sys.argv[3]) if len(sys.argv) > 3 else s_id
        for k in ("kawkab", "tahbir", "dhukhr"):
            get_book_index(k)
        issues = [i for i in load_all_issues() if s_id <= i["id"] <= e_id]
        with ThreadPoolExecutor(max_workers=3) as ex:
            futs = {ex.submit(build_issue_dossier, iss): iss["id"] for iss in issues}
            done = 0
            for fut in as_completed(futs):
                iid = futs[fut]
                d = fut.result()
                done += 1
                print(
                    f"[{done}/{len(issues)}] Issue {iid:03d}: "
                    f"kawkab={len(d['kawkab_pages'])}, tahbir={len(d['tahbir_pages'])}, "
                    f"dhukhr={len(d['dhukhr_pages'])}, support={len(d['supporting_hits'])}",
                    flush=True,
                )
    elif cmd == "page":
        bkey, vol, pg = sys.argv[2], sys.argv[3], int(sys.argv[4])
        res = get_printed_page(bkey, vol, pg)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif cmd == "search":
        bkey = sys.argv[2]
        q = sys.argv[3]
        lim = int(sys.argv[4]) if len(sys.argv) > 4 else 3
        res = search_book(bkey, q, limit=lim)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()
