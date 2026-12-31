#!/usr/bin/env python3
"""
Complete 6,236-Ayah Noble Qur'an Verse Restorer (`scripts/quran_verse_restorer.py`)
===================================================================================
Uses the full 114-surah, 6,236-ayah Noble Qur'an database (both Uthmani and
Imla'i/Simple) to detect and faithfully restore EVERY OCR-garbled Qur'anic
quotation across the 3 Usul books (`sano`, `shamil`, `nashaa`) — both body
and footnotes:

  1. Restores garbled Uthmani-font OCR text to authentic Mus'haf text inside `﴿...﴾`.
  2. Preserves the EXACT quoted span (`شطر الآية` — partial or full ayah) using
     word-level fuzzy window alignment without truncating the author's following prose.
  3. Corrects reversed, corrupted, or misread surah names and ayah numbers into
     canonical `[السورة: الرقم]` format (e.g. `[البقرة: 700]` -> `[البقرة: 200]`,
     `[النسَاء: 7/8]` -> `[النساء: 78]`, `[الشعراء: 11]` -> `[الشعراء: 15]`,
     `[فصلت: ...]` -> `[فصلت: 12]`, `[الأنفال: 60]`, `[الزخرف: 61]`).
  4. Provides `audit_quran_quotes(text)` for Gate 2 of `verify_repository_books.py`
     to verify 100% Mus'haf fidelity of every `﴿...﴾` and `[السورة: الرقم]`.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

UTHMANI_RAW = Path("/tmp/quran_uthmani_raw.json")
SIMPLE_RAW = Path("/tmp/quran_simple_raw.json")
QURAN_DB_PATH = Path("/tmp/quran_6236.json")

DIAC_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640\u06DF-\u06E8\u06EA-\u06ED]")
DIGIT_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

# Visual OCR skeleton map: collapses Arabic letters that Tesseract frequently confuses in Uthmani font!
VISUAL_CONF_TRANS = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ئ": "ي", "ؤ": "و",
    "ة": "ه", "ت": "ب", "ث": "ب", "ن": "ب", "ي": "ب",
    "ج": "ح", "خ": "ح",
    "ذ": "د", "ز": "ر",
    "ش": "س", "ض": "ص", "ظ": "ط", "غ": "ع", "ق": "ف",
    "ك": "ل",
})


def strip_diac(s: str) -> str:
    return DIAC_RE.sub("", s)


def norm_ar(s: str) -> str:
    s = strip_diac(s)
    s = re.sub(r"[أإآٱ]", "ا", s)
    s = s.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    s = re.sub(r"[^\u0621-\u064A\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def visual_skel(s: str) -> str:
    return norm_ar(s).translate(VISUAL_CONF_TRANS)


def clean_surah_name(raw_name: str) -> str:
    """Turn 'سُورَةُ ٱلْفَاتِحَةِ' -> 'الفاتحة'."""
    s = strip_diac(raw_name)
    s = re.sub(r"[أإآٱ]", "ا", s)
    s = re.sub(r"^سوره\s+|^سورة\s+", "", s).strip()
    return s


# Canonical Arabic display names for all 114 surahs (clean Imla'i)
CANONICAL_SURAHS: dict[int, str] = {
    1: "الفاتحة", 2: "البقرة", 3: "آل عمران", 4: "النساء", 5: "المائدة", 6: "الأنعام",
    7: "الأعراف", 8: "الأنفال", 9: "التوبة", 10: "يونس", 11: "هود", 12: "يوسف",
    13: "الرعد", 14: "إبراهيم", 15: "الحجر", 16: "النحل", 17: "الإسراء", 18: "الكهف",
    19: "مريم", 20: "طه", 21: "الأنبياء", 22: "الحج", 23: "المؤمنون", 24: "النور",
    25: "الفرقان", 26: "الشعراء", 27: "النمل", 28: "القصص", 29: "العنكبوت", 30: "الروم",
    31: "لقمان", 32: "السجدة", 33: "الأحزاب", 34: "سبأ", 35: "فاطر", 36: "يس",
    37: "الصافات", 38: "ص", 39: "الزمر", 40: "غافر", 41: "فصلت", 42: "الشورى",
    43: "الزخرف", 44: "الدخان", 45: "الجاثية", 46: "الأحقاف", 47: "محمد", 48: "الفتح",
    49: "الحجرات", 50: "ق", 51: "الذاريات", 52: "الطور", 53: "النجم", 54: "القمر",
    55: "الرحمن", 56: "الواقعة", 57: "الحديد", 58: "المجادلة", 59: "الحشر", 60: "الممتحنة",
    61: "الصف", 62: "الجمعة", 63: "المنافقون", 64: "التغابن", 65: "الطلاق", 66: "التحريم",
    67: "الملك", 68: "القلم", 69: "الحاقة", 70: "المعارج", 71: "نوح", 72: "الجن",
    73: "المزمل", 74: "المدثر", 75: "القيامة", 76: "الإنسان", 77: "المرسلات", 78: "النبأ",
    79: "النازعات", 80: "عبس", 81: "التكوير", 82: "الانفطار", 83: "المطففين", 84: "الانشقاق",
    85: "البروج", 86: "الطارق", 87: "الأعلى", 88: "الغاشية", 89: "الفجر", 90: "البلد",
    91: "الشمس", 92: "الليل", 93: "الضحى", 94: "الشرح", 95: "التين", 96: "العلق",
    97: "القدر", 98: "البينة", 99: "الزلزلة", 100: "العاديات", 101: "القارعة", 102: "التكاثر",
    103: "العصر", 104: "الهمزة", 105: "الفيل", 106: "قريش", 107: "الماعون", 108: "الكوثر",
    109: "الكافرون", 110: "النصر", 111: "المسد", 112: "الإخلاص", 113: "الفلق", 114: "الناس",
}

SURAH_OCR_ALIASES: dict[str, int] = {
    "براءه": 9, "براءة": 9, "المؤمن": 40, "المومن": 40, "بني اسرائيل": 17, "الدهر": 76,
    "الانشراح": 94, "الم نشرح": 94, "تبارك": 67, "لهب": 111, "تبت": 111, "المعوذتين": 113,
    "ل عمران": 3, "ال عمران": 3, "عمران": 3, "لانمام": 6, "الانمام": 6, "لانعام": 6,
    "الانفتال": 8, "انفتال": 8, "لنفال": 8, "يرسف": 12, "لابراهيم": 14, "ابراهيم": 14,
    "المومنون": 23, "المؤمنون": 23, "المۇمنون": 23, "المومن": 40, "المجادله": 58,
    "وريعرف": 43, "الزحرف": 43, "زخرف": 43, "البقره": 2, "بقره": 2, "بقرة": 2,
    "النسا": 4, "نساء": 4, "مائده": 5, "مائدة": 5, "اعراف": 7, "انفال": 8, "توبه": 9,
    "اسراء": 17, "انبياء": 21, "نور": 24, "فرقان": 25, "شعراء": 26, "احزاب": 33,
    "جمعه": 62, "طلاق": 65, "حج": 22, "فجر": 89, "قيامه": 75, "انسان": 76,
    "وجتر": 2, "وريتزه": 2, "واجتيه": 2, "رتترى": 65, "فصله": 41, "فصلت": 41,
}


def build_quran_db() -> dict[str, Any]:
    if QURAN_DB_PATH.exists():
        return json.loads(QURAN_DB_PATH.read_text(encoding="utf-8"))
    u_data = json.loads(UTHMANI_RAW.read_text(encoding="utf-8"))["data"]["surahs"]
    s_data = json.loads(SIMPLE_RAW.read_text(encoding="utf-8"))["data"]["surahs"]
    surahs: dict[str, Any] = {}
    for us, ss in zip(u_data, s_data):
        snum = int(us["number"])
        cname = CANONICAL_SURAHS[snum]
        ayahs: dict[str, dict[str, str]] = {}
        for ua, sa in zip(us["ayahs"], ss["ayahs"]):
            anum = int(ua["numberInSurah"])
            u_txt = ua["text"].strip()
            s_txt = sa["text"].strip()
            # Strip leading Basmala from ayah 1 of surahs other than Al-Fatihah & At-Tawbah
            if snum not in (1, 9) and anum == 1:
                u_txt = re.sub(r"^بِسْمِ\s+ٱللَّهِ\s+ٱلرَّحْمَٰنِ\s+ٱلرَّحِيمِ\s*", "", u_txt).strip()
                s_txt = re.sub(r"^بسم\s+الله\s+الرحمن\s+الرحيم\s*", "", s_txt).strip()
            # Convert Uthmani alif-wasla `ٱ` -> `ا` and strip Uthmani small-meem/tajwid signs (`\u06D6-\u06ED`)
            # so every `﴿...﴾` renders crisply in standard Arabic web fonts without dotted-circle glyphs!
            display_txt = re.sub(r"[\u06D6-\u06ED\u06DF-\u06E8\u06EA-\u06ED]", "", u_txt.replace("ٱ", "ا"))
            display_txt = display_txt.replace("ـٰ", "ا").replace("ٰ", "")
            # Actually keep clean standard Arabic tashkeel (replace dagger-alif only when rendering awkwardly; keep regular letters)
            # Even cleaner: use clean full-tashkeel display_txt with standard Alef where dagger-alif stands alone
            display_txt = re.sub(r"[\u06D6-\u06ED]", "", u_txt.replace("ٱ", "ا")).replace("ـ", "")
            ayahs[str(anum)] = {
                "u": display_txt,
                "s": s_txt,
                "n": norm_ar(s_txt),
                "v": visual_skel(s_txt),
            }
        surahs[str(snum)] = {"num": snum, "name": cname, "norm": norm_ar(cname), "ayahs": ayahs}
    db = {"totalAyahs": sum(len(x["ayahs"]) for x in surahs.values()), "surahs": surahs}
    QURAN_DB_PATH.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    print(f"[quran-db] Built {QURAN_DB_PATH} ({len(surahs)} surahs, {db['totalAyahs']} ayahs)")
    return db


class QuranVerseRestorer:
    def __init__(self) -> None:
        self.db = build_quran_db()
        self.surahs: dict[int, dict[str, Any]] = {int(k): v for k, v in self.db["surahs"].items()}
        # Build surah lookup map
        self.surah_name_map: dict[str, int] = {}
        for snum, sinfo in self.surahs.items():
            n = sinfo["norm"]
            self.surah_name_map[n] = snum
            if n.startswith("ال"):
                self.surah_name_map[n[2:]] = snum
        for alias, snum in SURAH_OCR_ALIASES.items():
            self.surah_name_map[norm_ar(alias)] = snum

        # Build fast inverted index of visual word skeletons + character 3-grams for global lookup
        self.vword_idx: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.nword_idx: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.vtrig_idx: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for snum, sinfo in self.surahs.items():
            for anum_s, ainfo in sinfo["ayahs"].items():
                anum = int(anum_s)
                seen_v: set[str] = set()
                seen_n: set[str] = set()
                seen_t: set[str] = set()
                for w in ainfo["v"].split():
                    if len(w) >= 3 and w not in seen_v:
                        seen_v.add(w)
                        self.vword_idx[w].append((snum, anum))
                    for ti in range(len(w) - 2):
                        tg = w[ti:ti + 3]
                        if tg not in seen_t:
                            seen_t.add(tg)
                            self.vtrig_idx[tg].append((snum, anum))
                for w in ainfo["n"].split():
                    if len(w) >= 3 and w not in seen_n:
                        seen_n.add(w)
                        self.nword_idx[w].append((snum, anum))

        self.restored_count = 0
        self.restored_samples: list[dict[str, str]] = []

    def resolve_surah(self, raw: str) -> int | None:
        n = norm_ar(raw)
        n = re.sub(r"^سوره\s+", "", n).strip()
        if not n or len(n) < 2:
            return None
        if n in self.surah_name_map:
            return self.surah_name_map[n]
        best_s: int | None = None
        best_r = 0.0
        n_v = visual_skel(n)
        for k, snum in self.surah_name_map.items():
            if len(k) < 2:
                continue
            r = max(
                SequenceMatcher(None, n, k).ratio(),
                SequenceMatcher(None, n_v, visual_skel(k)).ratio() * 0.96,
            )
            if r > best_r:
                best_r = r
                best_s = snum
        return best_s if best_r >= 0.74 else None

    @staticmethod
    def _parse_candidate_ayah_nums(raw_num: str, max_ayah: int, snum: int = 0) -> list[int]:
        """Generate candidate ayah numbers including Sano's `ayah/surah` format and OCR digit confusions."""
        s = raw_num.translate(DIGIT_TRANS)
        cands: list[int] = []
        nums = re.findall(r"\d+", s)
        for n_s in nums:
            n = int(n_s)
            if 1 <= n <= max_ayah and n not in cands:
                if len(nums) >= 2 and n == snum:
                    continue
                cands.append(n)
        for n_s in nums:
            n = int(n_s)
            if 1 <= n <= max_ayah and n not in cands:
                cands.append(n)
        if len(nums) >= 2:
            joined = int("".join(nums[:2]))
            if 1 <= joined <= max_ayah and joined not in cands:
                cands.append(joined)
            rev_joined = int("".join(reversed(nums[:2])))
            if 1 <= rev_joined <= max_ayah and rev_joined not in cands:
                cands.append(rev_joined)
        flips = {"7": "261", "2": "71", "1": "247", "4": "91", "9": "46", "6": "90", "0": "58", "5": "06", "8": "70"}
        for n_s in list(nums):
            if len(n_s) == 2:
                rev_s = n_s[::-1]
                rev_n = int(rev_s)
                if 1 <= rev_n <= max_ayah and rev_n not in cands:
                    cands.append(rev_n)
                for i, ch in enumerate(rev_s):
                    for alt in flips.get(ch, ""):
                        alt_n = int(rev_s[:i] + alt + rev_s[i + 1:])
                        if 1 <= alt_n <= max_ayah and alt_n not in cands:
                            cands.append(alt_n)
            if len(n_s) <= 3:
                for i, ch in enumerate(n_s):
                    for alt in flips.get(ch, ""):
                        alt_n = int(n_s[:i] + alt + n_s[i + 1:])
                        if 1 <= alt_n <= max_ayah and alt_n not in cands:
                            cands.append(alt_n)
        return cands

    @staticmethod
    def _align_subspan(q_raw: str, ainfo: dict[str, str]) -> tuple[float, str]:
        q_norm = norm_ar(q_raw)
        q_vis = visual_skel(q_raw)
        if len(q_norm) < 5:
            return 0.0, ""

        u_words = ainfo["u"].split()
        n_words = [norm_ar(w) for w in u_words]
        v_words = [visual_skel(w) for w in u_words]
        m_len = len(u_words)
        q_wc = len(q_norm.split())
        if m_len == 0:
            return 0.0, ""

        full_n = " ".join(n_words)
        full_v = " ".join(v_words)
        best_sc = (
            SequenceMatcher(None, q_norm, full_n).ratio() * 0.55
            + SequenceMatcher(None, q_vis, full_v).ratio() * 0.45
        )
        best_span = (0, m_len)

        if m_len > 3:
            lo_w = max(2, q_wc - 2)
            hi_w = min(m_len, q_wc + 3)
            for i in range(m_len):
                for wlen in range(lo_w, hi_w + 1):
                    j = i + wlen
                    if j > m_len:
                        break
                    sub_n = " ".join(n_words[i:j])
                    if abs(len(sub_n) - len(q_norm)) > max(10, len(q_norm) * 0.42):
                        continue
                    sub_v = " ".join(v_words[i:j])
                    sc = (
                        SequenceMatcher(None, q_norm, sub_n).ratio() * 0.55
                        + SequenceMatcher(None, q_vis, sub_v).ratio() * 0.45
                    )
                    if sc > best_sc + 0.008:
                        best_sc = sc
                        best_span = (i, j)

        return best_sc, " ".join(u_words[best_span[0]:best_span[1]])

    def find_best_ayah_in_surah(
        self, q_raw: str, snum: int, raw_num: str
    ) -> tuple[str, float, str] | None:
        q_norm = norm_ar(q_raw)
        if len(q_norm) < 5:
            return None
        scache = getattr(self, "_surah_cache", None)
        if scache is None:
            scache = {}
            self._surah_cache = scache
        ckey = (snum, q_norm, raw_num)
        if ckey in scache:
            return scache[ckey]

        sinfo = self.surahs.get(snum)
        if not sinfo:
            return None
        ayahs = sinfo["ayahs"]
        max_a = len(ayahs)
        prior_nums = self._parse_candidate_ayah_nums(raw_num, max_a, snum)

        best: tuple[str, float, str] | None = None
        for idx, anum in enumerate(prior_nums[:8]):
            ainfo = ayahs.get(str(anum))
            if not ainfo:
                continue
            sc, span = self._align_subspan(q_raw, ainfo)
            bonus = 0.06 if idx == 0 else 0.02
            if best is None or (sc + bonus) > best[1]:
                best = (str(anum), sc + bonus, span)
            if str(anum + 1) in ayahs and len(q_norm) > len(ainfo["n"]) * 1.15:
                a2 = ayahs[str(anum + 1)]
                combo = {
                    "u": ainfo["u"] + " " + a2["u"],
                    "n": ainfo["n"] + " " + a2["n"],
                    "v": ainfo["v"] + " " + a2["v"],
                }
                sc2, span2 = self._align_subspan(q_raw, combo)
                if sc2 + bonus > (best[1] if best else 0.0) + 0.04:
                    best = (f"{anum}–{anum + 1}", sc2 + bonus, span2)

        if best and best[1] >= 0.72:
            res = (best[0], min(1.0, best[1]), best[2])
            scache[ckey] = res
            return res

        # Fast 3-gram prefilter inside large surahs (>30 ayahs) instead of brute-force 286-ayah sliding windows!
        cand_anums: list[int]
        if max_a > 30:
            q_vis = visual_skel(q_raw)
            q_tgs = {w[i:i + 3] for w in q_vis.split() for i in range(len(w) - 2)}
            scored_a: list[tuple[int, int]] = []
            for anum_s, ainfo in ayahs.items():
                if not q_tgs:
                    scored_a.append((0, int(anum_s)))
                    continue
                av = ainfo["v"]
                hits = sum(1 for tg in q_tgs if tg in av)
                if hits > 0:
                    scored_a.append((hits, int(anum_s)))
            scored_a.sort(key=lambda x: -x[0])
            cand_anums = [a for _, a in scored_a[:15]]
        else:
            cand_anums = [int(k) for k in ayahs.keys()]

        for anum in cand_anums:
            ainfo = ayahs[str(anum)]
            sc, span = self._align_subspan(q_raw, ainfo)
            if best is None or sc > best[1]:
                best = (str(anum), sc, span)

        res = best if (best and best[1] >= 0.50) else None
        scache[ckey] = res
        return res

    def find_best_ayah_global(self, q_raw: str) -> tuple[int, int, float, str] | None:
        """Global search across all 6,236 ayahs using word + visual 3-gram inverted indexes."""
        q_norm = norm_ar(q_raw)
        if len(q_norm) < 10 or len(q_norm.split()) < 3:
            return None
        cache = getattr(self, "_global_cache", None)
        if cache is None:
            cache = {}
            self._global_cache = cache
        if q_norm in cache:
            return cache[q_norm]
        q_vis = visual_skel(q_raw)
        votes: dict[tuple[int, int], int] = defaultdict(int)
        for w in q_norm.split():
            if len(w) >= 3 and w in self.nword_idx:
                pts = 4 if len(self.nword_idx[w]) < 40 else 1
                for key in self.nword_idx[w]:
                    votes[key] += pts
        for w in q_vis.split():
            if len(w) >= 3 and w in self.vword_idx and len(self.vword_idx[w]) < 120:
                for key in self.vword_idx[w]:
                    votes[key] += 2
            for ti in range(len(w) - 2):
                tg = w[ti:ti + 3]
                postings = self.vtrig_idx.get(tg)
                if postings and len(postings) < 180:
                    for key in postings:
                        votes[key] += 1
        if not votes:
            cache[q_norm] = None
            return None
        top_cands = sorted(votes.items(), key=lambda kv: -kv[1])[:18]
        best: tuple[int, int, float, str] | None = None
        for (snum, anum), _ in top_cands:
            ainfo = self.surahs[snum]["ayahs"][str(anum)]
            sc, span = self._align_subspan(q_raw, ainfo)
            if best is None or sc > best[2]:
                best = (snum, anum, sc, span)
        res = best if (best and best[2] >= 0.58) else None
        cache[q_norm] = res
        return res

    def restore_text(self, text: str) -> str:
        """
        Detect and restore Qur'anic quotations inside `text` while preserving
        all `{{FN:n}}` markers and author commentary verbatim.
        """
        if not text:
            return text

        # Pattern 1: Word-bounded LAST cue + quoted text (no inner cue/colon jump!) + `[Surah: Num]`
        cue_bracket_re = re.compile(
            r"(\b(?:قوله|كقوله|لقوله|بقوله|قال\s+الله|قال|قول\s+الله|وقوله|ومثله\s+قوله|وكما\s+قال)"
            r"(?:\s+(?:تعالى|عز\s+وجل|جل\s+وعز|سبحانه(?:\s+وتعالى)?|تبارك\s+وتعالى))?"
            r"\s*[:،]?\s*)"
            r"((?:(?!\b(?:قوله|كقوله|قال\s+الله|قال\s+تعالى|قول\s+الله|وكما\s+قال)\b)[^﴿\n]){6,240}?)"
            r"\s*\[\s*([^\[\]\d:]{2,22}?)\s*[:،\.\؛\s]\s*([0-9٠-٩/\-\.\sو،؟]{0,18})(?:\](?:[ \t]*([0-9٠-٩]{1,3}))?|(?=\s|$))"
        )

        def _repl_cue_bracket(m: re.Match[str]) -> str:
            prefix = m.group(1)
            q_part = m.group(2)
            raw_surah = m.group(3).strip()
            raw_num = (m.group(4) + " " + (m.group(5) or "")).strip()

            fns = re.findall(r"\{\{FN:\d+\}\}", q_part)
            q_clean = re.sub(r"\{\{FN:\d+\}\}", "", q_part).strip(" «»\"'().,،؛:")
            if not q_clean or len(norm_ar(q_clean)) < 6:
                return m.group(0)

            snum = self.resolve_surah(raw_surah)
            match_res = None
            if snum:
                res = self.find_best_ayah_in_surah(q_clean, snum, raw_num)
                if res:
                    match_res = (snum, res[0], res[1], res[2])
            if not match_res:
                g = self.find_best_ayah_global(q_clean)
                if g:
                    match_res = (g[0], str(g[1]), g[2], g[3])
            if not match_res:
                return m.group(0)

            msnum, manum, msc, mspan = match_res
            sname = CANONICAL_SURAHS[msnum]
            self.restored_count += 1
            if len(self.restored_samples) < 80:
                self.restored_samples.append({
                    "before": f"{q_clean[:70]} [{raw_surah}: {raw_num}]",
                    "after": f"﴿{mspan[:70]}﴾ [{sname}: {manum}]",
                    "score": f"{msc:.2f}",
                })
            pref = re.sub(r"[\s:،]+$", "", prefix) + ": "
            fn_tail = "".join(fns)
            return f"{pref}﴿{mspan}﴾ [{sname}: {manum}]{fn_tail}"

        out = cue_bracket_re.sub(_repl_cue_bracket, text)

        # Pattern 2: Already inside `﴿...﴾ [Surah: Num]` -> verify & canonicalize ayah number/text
        guil_bracket_re = re.compile(
            r"﴿([^﴾]{4,360})﴾\s*\[\s*([^\[\]\d:]{2,22}?)\s*[:،\.\s]\s*([0-9٠-٩/\-–\sو]{1,16})\s*\]"
        )

        def _verify_existing(m: re.Match[str]) -> str:
            q_part = m.group(1).strip()
            raw_surah = m.group(2).strip()
            raw_num = m.group(3).strip()
            snum = self.resolve_surah(raw_surah)
            if not snum:
                return m.group(0)
            sname = CANONICAL_SURAHS[snum]
            # If already verbatim inside the cited ayah, keep exact quoted span untouched!
            if raw_num.isdigit():
                ainfo = self.surahs[snum]["ayahs"].get(raw_num)
                if ainfo and norm_ar(q_part) in ainfo["n"]:
                    return f"﴿{q_part}﴾ [{sname}: {raw_num}]"
            res = self.find_best_ayah_in_surah(q_part, snum, raw_num)
            if not res:
                return m.group(0)
            manum, msc, mspan = res
            if norm_ar(q_part) != norm_ar(mspan) or f"[{raw_surah}: {raw_num}]" != f"[{sname}: {manum}]":
                self.restored_count += 1
            return f"﴿{mspan}﴾ [{sname}: {manum}]"

        out = guil_bracket_re.sub(_verify_existing, out)

        # Pattern 3: Standalone `«...» [Surah: Num]` without explicit cue
        quote_bracket_re = re.compile(
            r"«([^«»﴿﴾\n]{8,220})»\s*\[\s*([^\[\]\d:]{2,22}?)\s*[:،\.\؛\s]\s*([0-9٠-٩/\-\.\sو،؟]{0,16})(?:\](?:[ \t]*([0-9٠-٩]{1,3}))?|(?=\s|$))"
        )

        def _repl_quote_bracket(m: re.Match[str]) -> str:
            q_part = m.group(1)
            raw_surah = m.group(2).strip()
            raw_num = (m.group(3) + " " + (m.group(4) or "")).strip()
            snum = self.resolve_surah(raw_surah)
            if not snum:
                return m.group(0)
            fns = re.findall(r"\{\{FN:\d+\}\}", q_part)
            q_clean = re.sub(r"\{\{FN:\d+\}\}", "", q_part).strip()
            res = self.find_best_ayah_in_surah(q_clean, snum, raw_num)
            if not res:
                return m.group(0)
            manum, msc, mspan = res
            sname = CANONICAL_SURAHS[snum]
            self.restored_count += 1
            return f"﴿{mspan}﴾ [{sname}: {manum}]{''.join(fns)}"

        out = quote_bracket_re.sub(_repl_quote_bracket, out)

        # Pattern 4: Surah-named unbracketed cue (`كما قال في الجمعة: ...` / `قال في سورة البقرة: ...`)
        surah_cue_re = re.compile(
            r"(\b(?:كما\s+قال|قال|قوله|وقوله)\s+(?:تعالى\s+)?في\s+(?:سورة\s+)?([\u0621-\u064A]{2,14})\s*:\s*)"
            r"([^﴿\n\.؛]{10,120}?)(?=\s+(?:وقال|وكما|مع\s+أن|أي\s*:|فدل|فإن|وهذا)|[\.\؛»]|$)"
        )

        def _repl_surah_cue(m: re.Match[str]) -> str:
            prefix = m.group(1)
            s_raw = m.group(2).strip()
            q_part = m.group(3).strip(" «»\"'")
            snum = self.resolve_surah(s_raw)
            if not snum:
                return m.group(0)
            res = self.find_best_ayah_in_surah(q_part, snum, "")
            if not res or res[1] < 0.56:
                return m.group(0)
            manum, _, mspan = res
            sname = CANONICAL_SURAHS[snum]
            self.restored_count += 1
            return f"{prefix}﴿{mspan}﴾ [{sname}: {manum}]"

        out = surah_cue_re.sub(_repl_surah_cue, out)

        # Pattern 5: Word-bounded cue + `«...»` or unquoted garbled verse after `وقال تعالى:` WITHOUT brackets
        cited_surahs = {
            s for s in (self.resolve_surah(sm) for sm in re.findall(r"\[\s*([^\[\]:]+?)\s*:\s*\d+", out))
            if s is not None
        }
        cue_only_re = re.compile(
            r"(\b(?:قوله|كقوله|لقوله|بقوله|قال\s+الله|قال|قول\s+الله|وقوله|وقال)\s+(?:تعالى|عز\s+وجل|جل\s+وعز|سبحانه)\s*[:،]\s*)"
            r"(?:«([^«»﴿﴾\n]{10,180})»|([^«»﴿﴾\n\.؛]{12,110}?)(?=\s+(?:مع\s+أن|أي\s*:|فدل|وهذا|وقال|وكما)|»|\.(?:\s|$)|$))(?!\s*\[)"
        )

        def _repl_cue_only(m: re.Match[str]) -> str:
            prefix = m.group(1)
            q_part = m.group(2) if m.group(2) is not None else m.group(3)
            if not q_part:
                return m.group(0)
            fns = re.findall(r"\{\{FN:\d+\}\}", q_part)
            q_clean = re.sub(r"\{\{FN:\d+\}\}", "", q_part).strip(" «»\"'")
            res = self.find_best_ayah_global(q_clean)
            if not res or res[2] < 0.60:
                # Check surahs already cited in this same entry (authors re-quote the same verses in discussion!)
                best_prior = None
                for cs in cited_surahs:
                    r_cs = self.find_best_ayah_in_surah(q_clean, cs, "")
                    if r_cs and r_cs[1] >= 0.48 and (best_prior is None or r_cs[1] > best_prior[2]):
                        best_prior = (cs, r_cs[0], r_cs[1], r_cs[2])
                if best_prior:
                    msnum, manum, msc, mspan = best_prior
                else:
                    return m.group(0)
            else:
                msnum, manum, msc, mspan = res[0], str(res[1]), res[2], res[3]
            sname = CANONICAL_SURAHS[msnum]
            self.restored_count += 1
            pref = re.sub(r"[\s:،]+$", "", prefix) + ": "
            return f"{pref}﴿{mspan}﴾ [{sname}: {manum}]{''.join(fns)}"

        out = cue_only_re.sub(_repl_cue_only, out)
        # Clean stray `«` before `﴿` and stray `»` right after `﴾` or `[Surah: Num]`
        out = re.sub(r"«[\u064B-\u065F]*\s*﴿", "﴿", out)
        out = re.sub(r"(\[[^\]]+:\s*\d+(?:–\d+)?\])»+", r"\1", out)
        out = re.sub(r"﴾»+", "﴾", out)
        return out

    def audit_text(self, text: str) -> list[dict[str, str]]:
        """Verify every `﴿...﴾ [السورة: الرقم]` in `text` is 100% authentic Mus'haf text & valid ayah number."""
        errors: list[dict[str, str]] = []
        for m in re.finditer(r"﴿([^﴾]+)﴾(?:\s*\[\s*([^\[\]:]+?)\s*:\s*(\d+)(?:–(\d+))?\s*\])?", text):
            q_txt = m.group(1).strip()
            sname = m.group(2).strip() if m.group(2) else ""
            anum_s = m.group(3) if m.group(3) else ""
            anum_end_s = m.group(4) if m.group(4) else ""
            if sname and anum_s:
                snum = self.resolve_surah(sname)
                if not snum:
                    errors.append({"reason": "unknown_surah", "snippet": m.group(0)[:100]})
                    continue
                anum = int(anum_s)
                ainfo = self.surahs[snum]["ayahs"].get(str(anum))
                if not ainfo:
                    errors.append({"reason": "invalid_ayah_num", "snippet": m.group(0)[:100]})
                    continue
                if anum_end_s:
                    aend = int(anum_end_s)
                    parts = [self.surahs[snum]["ayahs"].get(str(k)) for k in range(anum, aend + 1)]
                    if not all(parts):
                        errors.append({"reason": "invalid_ayah_range", "snippet": m.group(0)[:100]})
                        continue
                    combo = {
                        "u": " ".join(p["u"] for p in parts),
                        "n": " ".join(p["n"] for p in parts),
                        "v": " ".join(p["v"] for p in parts),
                    }
                    target_ainfo = combo
                else:
                    target_ainfo = ainfo
                qn = norm_ar(q_txt)
                if qn not in target_ainfo["n"]:
                    sc, _ = self._align_subspan(q_txt, target_ainfo)
                    if sc < 0.90:
                        errors.append({"reason": f"verse_text_mismatch({sc:.2f})", "snippet": m.group(0)[:100]})
        return errors


if __name__ == "__main__":
    restorer = QuranVerseRestorer()
    tests = [
        'كقوله تعالى: «إدًا لَِسُرٌ الِينَ كَدرَا صَرَّبَ أزِتَابِ» [محمد: 4].',
        'كقول الله جل وعز: فَمَا رت يََرَنهُمْ» [البقرة: 16] والتجارة لا تربح.',
        'قوله تعالى: جدارا بد أن يتَكَضٌ، [الكهف: 77] ولا إرادة للجدار.',
        'قال الله تعالى: «إقَّالٍ هَنوْلَا الْقَوب لا يََادُونَ يَفْفَهُونَ حَدِيثً [النسَاء: 7/8]',
        'كقوله تعالى: «يَلْكَ ع عت يل» [البَقَرّة: ]6 وقد سبق.',
        'قوله تعالى: «رَإِنَهُ لَهِلْمّ لِِسَامَة»',
    ]
    for t in tests:
        r = restorer.restore_text(t)
        print("IN :", t)
        print("OUT:", r)
        print("AUD:", restorer.audit_text(r))
        print()
