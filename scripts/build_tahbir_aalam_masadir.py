#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Builds data/tahbir-aalam-masadir-data.js from:
  - scripts/tahbir_aalam_catalog.py
  - scripts/tahbir_masadir_catalog.py
  - Full inductive occurrence scan across data/shuruh/chunk_01..15.js (bookKey='tahbir')

Enforces:
  1. Zero duplicate IDs or index names
  2. Exact Arabic alphabetical index sorting (ignoring leading 'ال' التعريف)
  3. Cross-linking between scholars and their Usul sources
  4. Verified occurrence counts, printed volume/page citations, and subissue jump targets
  5. Safe, ambiguity-guarded link rules for interactive linking inside Al-Tahbir text
"""

import glob
import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, SCRIPT_DIR)

from tahbir_aalam_catalog import SCHOLARS
from tahbir_masadir_catalog import SOURCES

ARABIC_LETTERS = [
    "أ", "ب", "ت", "ث", "ج", "ح", "خ", "د", "ذ", "ر", "ز",
    "س", "ش", "ص", "ض", "ط", "ظ", "ع", "غ", "ف", "ق", "ك",
    "ل", "م", "ن", "ه", "و", "ي",
]
LETTER_RANK = {ch: idx for idx, ch in enumerate(ARABIC_LETTERS)}

DIACRITICS_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")


def normalize_for_sort(text: str) -> str:
    """Normalize Arabic heading for standard bibliographic alphabetical sorting.
    - Strips diacritics and tatweel
    - Strips leading 'ال' التعريف (unless the whole word is shorter than 4 chars)
    - Unifies hamzas (أ إ آ ٱ -> أ) for primary bucket, ة -> ه, ى -> ي
    """
    s = DIACRITICS_RE.sub("", text).strip()
    # Remove punctuation/quotes at start
    s = re.sub(r'^[«»"\'()\[\]\s]+', "", s)
    # Strip leading ال التعريف from the first word if it is a definite article
    if s.startswith("ال") and len(s) > 4:
        # Keep words like الإمام? Wait: in Arabic indexing, ال التعريف is ALWAYS ignored,
        # e.g., الإمام أحمد -> أ (Wait: indexName is "أحمد بن حنبل (الإمام)", not "الإمام أحمد"!)
        # And "التحبير" -> "تحبير" (ت), "العدة" -> "عدة" (ع), "التمهيد" -> "تمهيد" (ت),
        # "الروضة" -> "روضة" (ر), "الواضح" -> "واضح" (و), "المسودة" -> "مسودة" (م),
        # "القاضي أبو يعلى" -> "قاضي أبو يعلى" (ق), "الخلال" -> "خلال" (خ), "الطوفي" -> "طوفي" (ط).
        # EXCEPT words starting with genuine ال (like "الشيخ" -> ignore ال -> ش, "الوزير" -> و, "الحافظ" -> ح).
        s = s[2:]
    # Normalize hamza forms & alef maqsura & ta marbuta
    s = (
        s.replace("آ", "أ")
        .replace("إ", "أ")
        .replace("ا", "أ")
        .replace("ٱ", "أ")
        .replace("ة", "ه")
        .replace("ى", "ي")
        .replace("ؤ", "و")
        .replace("ئ", "ي")
    )
    return s


def get_letter_bucket(index_name: str) -> str:
    norm = normalize_for_sort(index_name)
    for ch in norm:
        if ch in LETTER_RANK:
            return ch
    return "أ"


def arabic_sort_key(index_name: str):
    norm = normalize_for_sort(index_name)
    ranks = []
    for ch in norm:
        if ch in LETTER_RANK:
            ranks.append(LETTER_RANK[ch])
        elif ch == " ":
            ranks.append(-1)
    return (ranks, norm)


def load_all_tahbir_subissues():
    """Load all 576 subissues of Tahbir from data/shuruh/chunk_*.js."""
    subissues = []  # list of (sid, text, pageCitation)
    chunk_files = sorted(glob.glob(os.path.join(REPO_DIR, "data", "shuruh", "chunk_*.js")))
    for cf in chunk_files:
        with open(cf, "r", encoding="utf-8") as f:
            raw = f.read()
        idx = raw.find("Object.assign(window.SHURUH_MUKHTASAR_DATA,")
        start = raw.find("{", idx)
        end = raw.rfind("}")
        chunk_data = json.loads(raw[start : end + 1])
        for sid, entry in chunk_data.items():
            books = entry.get("books", entry)
            t = books.get("tahbir")
            if t and t.get("text"):
                subissues.append((sid, t["text"], t.get("pageCitation", "")))

    # Sort subissues numerically by (parent, sub)
    def sid_key(item):
        parts = item[0].split(".")
        return (int(parts[0]), int(parts[1]) if len(parts) > 1 else 0)

    subissues.sort(key=sid_key)
    return subissues


def extract_page_at_pos(text: str, pos: int) -> str:
    """Find nearest preceding [جX / ص Y] marker in text."""
    nearest = None
    for m in re.finditer(r"\[ج\s*(\d+)\s*/\s*ص\s*(\d+)\]", text[: pos + 40]):
        nearest = f"ج{m.group(1)} / ص {m.group(2)}"
    return nearest or ""


SCAN_NEG_BEFORE = {
    "al_tamhid_abu_al_khattab": ["ابن عبد البر", "عبد البر", "الإسنوي", "الأسنوي"],
    "al_uddah_abu_yala": ["ابن الصباغ", "الصباغ"],
    "al_kifayah_abu_yala": ["الخطيب"],
    "rawdat_al_nazir": ["النووي", "روضة الفقه", "روضة فقهنا"],
    "yusuf_ibn_al_jawzi": ["ابن الجوزي", "أبي الفرج"],
}
SCAN_NEG_AFTER = {
    "qadi_abu_yala": ["أبو بكر", "أبي بكر", "عبد الجبار", "أبو الطيب", "أبي الطيب", "عياض", "يعقوب", "حسين", "أبو الحسين", "أبي الحسين"],
}


def scan_occurrences(items, subissues):
    """Count verified mentions and collect unique subissue IDs & printed page citations."""
    for item in items:
        pats = item.get("searchPatterns") or item.get("linkPatterns") or []
        if not pats:
            item["mentionsCount"] = 0
            item["subissueCount"] = 0
            item["sampleSubissues"] = []
            item["sampleCitations"] = list(item.get("introPages", []))
            continue

        combined = re.compile("|".join(re.escape(p) for p in sorted(pats, key=len, reverse=True)))
        neg_b = SCAN_NEG_BEFORE.get(item["id"], [])
        neg_a = SCAN_NEG_AFTER.get(item["id"], [])
        seen_texts = set()
        total_mentions = 0
        matched_sids = []
        citations = list(item.get("introPages", []))
        seen_cits = set(citations)

        for sid, txt, page_cit in subissues:
            raw_matches = list(combined.finditer(txt))
            if not raw_matches:
                continue
            matches = []
            for m in raw_matches:
                b_win = txt[max(0, m.start() - 32) : m.start()]
                a_win = txt[m.end() : min(len(txt), m.end() + 28)]
                if neg_b and any(nb in b_win for nb in neg_b):
                    continue
                if neg_a and any(a_win.lstrip().startswith(na) for na in neg_a):
                    continue
                matches.append(m)
            if not matches:
                continue
            matched_sids.append(sid)
            if txt not in seen_texts:
                seen_texts.add(txt)
                total_mentions += len(matches)
                for m in matches[:3]:
                    pg = extract_page_at_pos(txt, m.start())
                    if pg and pg not in seen_cits and len(citations) < 8:
                        seen_cits.add(pg)
                        citations.append(pg)

        item["mentionsCount"] = total_mentions
        item["subissueCount"] = len(matched_sids)
        # Keep up to 18 representative subissue IDs spread across the book for quick navigation
        if len(matched_sids) <= 18:
            item["sampleSubissues"] = matched_sids
        else:
            step = len(matched_sids) / 18.0
            item["sampleSubissues"] = [matched_sids[int(i * step)] for i in range(18)]
        item["sampleCitations"] = citations


def validate_no_duplicates(items, label):
    ids = set()
    names = set()
    for it in items:
        if it["id"] in ids:
            raise ValueError(f"Duplicate {label} ID: {it['id']}")
        ids.add(it["id"])
        n = normalize_for_sort(it["indexName"])
        if n in names:
            raise ValueError(f"Duplicate {label} indexName: {it['indexName']}")
        names.add(n)


def build_link_rules(scholars, sources):
    """Build ambiguity-guarded link rules for interactive linking in Al-Tahbir text."""
    # Optional negative lookbehind / lookahead guards (expressed as plain JS-safe strings)
    SCHOLAR_GUARDS = {
        "القاضي": {
            "notAfter": [
                "أبو بكر", "أبي بكر", "عبد الجبار", "أبو الطيب", "أبي الطيب",
                "عياض", "حسين", "أبو الحسين", "أبي الحسين", "يعقوب", "شريح",
                "أبو حازم", "أبو خازم", "بدر الدين", "تاج الدين", "جلال الدين",
                "شمس الدين", "ناصر الدين", "عضد الدين", "أبو يوسف", "أبو الوليد",
                "أبو محمد", "أبو المحاسن", "أبو الفرج", "البويطي", "ابن كج",
                "الروياني", "الماوردي", "الباقلاني", "البيضاوي",
            ],
            "notBefore": ["قاله ", "حكاه "] if False else [],
        },
        "الجوزي": {
            "notBefore": ["ابن ", "بن ", "أبو الفرج ", "أبي الفرج ", "التيمي "],
        },
        "التميمي": {
            "notBefore": ["أبو علي ", "أبي علي ", "أبو محمد ", "أبي محمد ", "أبو الفضل ", "أبي الفضل ", "رزق الله ", "المازري ", "أبو نصر ", "العطاردي ", "المجاشعي ", "السعدي "],
        },
        "ابن شهاب": {
            "notAfter": ["الزهري"],
        },
        "الشارح": {
            "skip": True,  # too ambiguous in prose; link only ابن أبي عمر
        },
        "البعلي": {
            "notBefore": ["أبو بكر بن قندس ", "ابن قندس ", "ابن أبي الفتح ", "ابن عبيدان ", "شيخنا "],
        },
        "أبو الحارث": {
            "notBefore": ["الليث ", "أحمد بن "],
        },
        "مهنا": {
            "notBefore": ["ال"],
        },
    }

    SOURCE_GUARDS = {
        "التمهيد": {
            "notBefore": ["ابن عبد البر في «", "عبد البر في «", "الإسنوي في «", "الأسنوي في «"],
        },
        "«التمهيد»": {
            "notBefore": ["ابن عبد البر في ", "عبد البر في ", "الإسنوي في ", "الأسنوي في "],
        },
        "«العدة»": {
            "notBefore": ["ابن الصباغ في ", "الصباغ في "],
        },
        "في «الكفاية»": {
            "notBefore": ["الخطيب ", "الخطيب البغدادي "],
        },
        "«الروضة»": {
            "notBefore": ["النووي في ", "مختصر ", "شرح ", "تلخيص ", "صاحب "],
            "notAfter": [" في الفقه"],
        },
    }

    rules = []
    seen_patterns = set()

    # Sources first for specific book phrases (e.g., "أصول ابن مفلح", "القاضي في «الكفاية»")
    for src in sources:
        for pat in src.get("linkPatterns", []):
            p = pat.strip()
            if not p or p in seen_patterns:
                continue
            guard = SOURCE_GUARDS.get(p, {})
            if guard.get("skip"):
                continue
            seen_patterns.add(p)
            rule = {"p": p, "t": "source", "id": src["id"]}
            if guard.get("notBefore"):
                rule["nb"] = guard["notBefore"]
            if guard.get("notAfter"):
                rule["na"] = guard["notAfter"]
            rules.append(rule)

    for sch in scholars:
        for pat in sch.get("linkPatterns", []):
            p = pat.strip()
            if not p or p in seen_patterns:
                continue
            guard = SCHOLAR_GUARDS.get(p, {})
            if guard.get("skip"):
                continue
            seen_patterns.add(p)
            rule = {"p": p, "t": "scholar", "id": sch["id"]}
            if guard.get("notBefore"):
                rule["nb"] = guard["notBefore"]
            if guard.get("notAfter"):
                rule["na"] = guard["notAfter"]
            rules.append(rule)

    # Sort longest pattern first so more specific phrases always match before shorter ones
    rules.sort(key=lambda r: (-len(r["p"]), r["t"] != "source", r["p"]))
    return rules


def main():
    validate_no_duplicates(SCHOLARS, "scholar")
    validate_no_duplicates(SOURCES, "source")

    scholar_ids = {s["id"] for s in SCHOLARS}
    for src in SOURCES:
        for aid in src["authorIds"]:
            if aid not in scholar_ids:
                raise ValueError(f"Source {src['id']} references unknown scholar {aid}")

    subissues = load_all_tahbir_subissues()
    print(f"Loaded {len(subissues)} Tahbir subissues across 15 chunks.")

    # Deep copy lists so we can enrich cleanly
    scholars = [dict(s) for s in SCHOLARS]
    sources = [dict(s) for s in SOURCES]

    # Attach reverse links (scholar -> usulBookIds)
    author_to_books = {}
    for src in sources:
        for aid in src["authorIds"]:
            author_to_books.setdefault(aid, []).append(src["id"])

    for sch in scholars:
        sch["letter"] = get_letter_bucket(sch["indexName"])
        sch["sortKey"] = normalize_for_sort(sch["indexName"])
        sch["usulBookIds"] = author_to_books.get(sch["id"], [])

    for src in sources:
        src["letter"] = get_letter_bucket(src["indexName"])
        src["sortKey"] = normalize_for_sort(src["indexName"])

    # Scan occurrences in Al-Tahbir text
    scan_occurrences(scholars, subissues)
    scan_occurrences(sources, subissues)

    # Sort both lists in strict Arabic alphabetical index order
    scholars.sort(key=lambda x: arabic_sort_key(x["indexName"]))
    sources.sort(key=lambda x: arabic_sort_key(x["indexName"]))

    # Build interactive link rules
    link_rules = build_link_rules(scholars, sources)

    # Strip internal searchPatterns from final JS payload to keep it lightweight
    clean_scholars = []
    for s in scholars:
        obj = {
            "id": s["id"],
            "indexName": s["indexName"],
            "fullName": s["fullName"],
            "kunya": s["kunya"],
            "laqab": s["laqab"],
            "deathHijri": s["deathHijri"],
            "deathYear": s["deathYear"],
            "era": s["era"],
            "letter": s["letter"],
            "tahbirAliases": s["tahbirAliases"],
            "bio": s["bio"],
            "usulWorks": s["usulWorks"],
            "usulBookIds": s["usulBookIds"],
            "mentionsCount": s["mentionsCount"],
            "subissueCount": s["subissueCount"],
            "sampleSubissues": s["sampleSubissues"],
            "sampleCitations": s["sampleCitations"],
        }
        clean_scholars.append(obj)

    clean_sources = []
    optional_source_fields = [
        "sourceScope",
        "coreBadge",
        "lineageBadge",
        "lineageNote",
        "encyclopediaRole",
        "studyIntro",
        "strengths",
        "limitations",
        "comparativeProfile",
    ]
    for src in sources:
        obj = {
            "id": src["id"],
            "indexName": src["indexName"],
            "fullTitle": src["fullTitle"],
            "tahbirShortNames": src["tahbirShortNames"],
            "authorIds": src["authorIds"],
            "authorDisplay": src["authorDisplay"],
            "letter": src["letter"],
            "subjectMethodology": src["subjectMethodology"],
            "stature": src["stature"],
            "status": src["status"],
            "statusDetails": src["statusDetails"],
            "mentionsCount": src["mentionsCount"],
            "subissueCount": src["subissueCount"],
            "sampleSubissues": src["sampleSubissues"],
            "sampleCitations": src["sampleCitations"],
        }
        for key in optional_source_fields:
            if src.get(key):
                obj[key] = src[key]
        clean_sources.append(obj)

    payload = {
        "version": "1.0.0",
        "title": "الأعلام والمصادر الأصولية الحنبلية",
        "sourceBook": "التحبير شرح التحرير في أصول الفقه للإمام علاء الدين المرداوي (ت 885 هـ)",
        "stats": {
            "scholarsCount": len(clean_scholars),
            "sourcesCount": len(clean_sources),
            "totalEntries": len(clean_scholars) + len(clean_sources),
            "printedSources": sum(1 for x in clean_sources if x["status"] == "مطبوع"),
            "manuscriptSources": sum(1 for x in clean_sources if "مخطوط" in x["status"]),
            "lostSources": sum(1 for x in clean_sources if x["status"] == "مفقود"),
            "totalMentionsIndexed": sum(x["mentionsCount"] for x in clean_scholars)
            + sum(x["mentionsCount"] for x in clean_sources),
            "linkRulesCount": len(link_rules),
        },
        "arabicLetters": ARABIC_LETTERS,
        "eras": [
            "الإمام وأصحابه",
            "المتقدمون",
            "طبقة التأسيس الأصولي",
            "المتوسطون",
            "المتأخرون (طبقة التحرير)",
            "طبقة المرداوي وشيوخه",
        ],
        "scholars": clean_scholars,
        "sources": clean_sources,
        "linkRules": link_rules,
    }

    out_path = os.path.join(REPO_DIR, "data", "tahbir-aalam-masadir-data.js")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(
            "/* فهرس الأعلام والمصادر الأصولية الحنبلية في «التحبير شرح التحرير» للمرداوي — "
            f"{len(clean_scholars)} علماً حنبلياً • {len(clean_sources)} مصدراً أصولياً حنبلياً */\n"
        )
        f.write("window.TAHBIR_AALAM_MASADIR_DATA = ")
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write(";\n")

    size_kb = os.path.getsize(out_path) / 1024
    print(f"\nGenerated {out_path} ({size_kb:.1f} KB)")
    print("Stats:", json.dumps(payload["stats"], ensure_ascii=False, indent=2))
    print("\nAlphabetical check (first 10 scholars):")
    for s in clean_scholars[:10]:
        print(f"  [{s['letter']}] {s['indexName']} ({s['deathHijri']}) — {s['mentionsCount']} mentions / {s['subissueCount']} subissues")
    print("\nAlphabetical check (all sources):")
    for src in clean_sources:
        print(f"  [{src['letter']}] {src['indexName']} [{src['status']}] — {src['mentionsCount']} mentions / {src['subissueCount']} subissues")


if __name__ == "__main__":
    main()
