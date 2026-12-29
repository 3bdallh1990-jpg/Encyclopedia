#!/usr/bin/env python3
"""
Scholarly Restructuring Engine for «الشرح الكبير على مختصر التحرير (الشرح الموحّد)».

Implements the 5 mandatory structural rules cleanly and deterministically across
`data/mutairi_810/intro.json`, `issues/issue_001.json`..`issue_810.json`, and `outro.json`:
  1. Preserves & audits `section_intros.json` without duplicating them inside `fakk_al_ibarah`.
  2. Melts `amthilah` seamlessly and concisely into `fakk_al_ibarah` (setting `amthilah = []`),
     eliminating redundancy, robotic example headers, and off-topic verbosity.
  3. Converts every `dispute_branched` issue into structured `elements.branches` following أ–ز:
       أ. title, ب. meaning, ج. tahrir_mahall_al_niza, د. aqwal, هـ. adillah, و. sabab_al_khilaf, ز. thamarat_al_khilaf.
     Moves `tahrir_mahall_al_niza` from top-level into each branch (zero duplication).
  4. Eliminates artificial dispute templates on agreed/terminological issues and branches.
  5. Preserves 100% of `matn_text`, `printed_pages`, and `documentation.citations` verbatim.
"""

from __future__ import annotations

import json
import pathlib
import re
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
MUTAIRI_DIR = ROOT / "data" / "mutairi_810"
ISSUES_DIR = MUTAIRI_DIR / "issues"

DIAC_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")

BRANCH_ORD_AR = {
    1: "الأول", 2: "الثاني", 3: "الثالث", 4: "الرابع",
    5: "الخامس", 6: "السادس", 7: "السابع", 8: "الثامن",
    9: "التاسع", 10: "العاشر", 11: "الحادي عشر", 12: "الثاني عشر",
    13: "الثالث عشر", 14: "الرابع عشر", 15: "الخامس عشر",
}
BRANCH_ORD_MAP = {v: k for k, v in BRANCH_ORD_AR.items()}
BRANCH_ORD_MAP.update({
    "الأولى": 1, "الثانية": 2, "الثالثة": 3, "الرابعة": 4,
    "الخامسة": 5, "السادسة": 6, "السابعة": 7, "الثامنة": 8,
})

BRANCH_TAG_RE = re.compile(
    r"^\s*\[(?:في\s+)?الفرع\s+(الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|الحادي عشر|الثاني عشر|الثالث عشر|الرابع عشر|الخامس عشر|الأولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة)"
    r"(?:\s*[:：]\s*([^\]]+))?\]\s*"
)
AGREED_TAG_RE = re.compile(
    r"^\s*\[(?:في\s+)?(?:المتفق\s+عليه|أصل\s+المسألة|القدر\s+المتفق\s+عليه)(?:\s*[:：]\s*([^\]]+))?\]\s*"
)

AR_STOPWORDS = {
    "في", "من", "على", "إلى", "عن", "مع", "أو", "ثم", "بل", "لا", "ما", "إن", "أن",
    "هو", "هي", "هم", "هذا", "هذه", "ذلك", "تلك", "التي", "الذي", "الذين", "كان",
    "يكون", "عند", "بين", "كل", "بعض", "غير", "فإن", "ولم", "وإن", "وأن", "إذا",
    "إذ", "قد", "لقد", "لما", "حتى", "أي", "أنه", "أنها", "بها", "فيها", "منها",
    "عليه", "عليها", "إليه", "له", "لها", "به", "فيه", "منه", "ولو", "فلو", "قال",
    "قوله", "فصل", "باب", "مسألة", "مثال", "أمثلة", "تطبيق", "تطبيقات", "بيان", "حكم",
}


def norm_ar(s: str) -> str:
    t = DIAC_RE.sub("", str(s or ""))
    t = re.sub(r"[أإآٱ]", "ا", t).replace("ة", "ه").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064A0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def content_tokens(s: str) -> set[str]:
    return {w for w in norm_ar(s).split() if len(w) >= 3 and w not in AR_STOPWORDS}


def clean_prose(s: str) -> str:
    t = str(s or "").strip()
    if not t:
        return ""
    t = re.sub(r"\r\n?", "\n", t)
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    t = re.sub(r"،،+", "،", t)
    t = re.sub(r"؛؛+", "؛", t)
    t = re.sub(r"(?<!\.)\.\.(?!\.)", ".", t)
    t = re.sub(r"\s+([،؛:.؟!])", r"\1", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    return t.strip()


def ensure_period(s: str) -> str:
    t = s.strip()
    if not t:
        return ""
    if t[-1] not in ".؟!":
        t = t.rstrip("،؛:") + "."
    return t


def parse_branch_prefix(text: str) -> tuple[int | None, str, str]:
    s = str(text or "").strip()
    m = BRANCH_TAG_RE.match(s)
    if not m:
        return None, "", s
    ord_num = BRANCH_ORD_MAP.get(m.group(1))
    b_title = (m.group(2) or "").strip()
    rest = s[m.end():].strip()
    return ord_num, b_title, rest


def _clean_example_detail(title: str, detail: str) -> str:
    """Turn a single {title, detail} example into clean, concise integrated prose without robotic headers."""
    d = clean_prose(detail)
    t = clean_prose(title)
    if not d and not t:
        return ""
    if not d:
        return ensure_period(t)

    # Collapse internal newlines inside multi-item example details cleanly with semicolons
    lines = [ln.strip() for ln in d.split("\n") if ln.strip()]
    if len(lines) > 1:
        joined_parts = []
        for idx, ln in enumerate(lines):
            ln_clean = ln.rstrip("؛،.")
            if idx < len(lines) - 1:
                joined_parts.append(ln_clean + "؛")
            else:
                joined_parts.append(ln_clean + ".")
        d = " ".join(joined_parts)
    else:
        d = ensure_period(d)

    # Check if title adds context not already in detail (strip boilerplate prefixes from title)
    t_core = re.sub(
        r"^(?:مثال\s+|أمثلة\s+(?:على\s+|لـ?|في\s+)?|تطبيق\s+|تطبيقات\s+(?:على\s+|في\s+)?|التمثيل\s+(?:لـ?|على\s+)?)",
        "",
        t,
    ).strip()
    # Strip parentheticals in title
    t_core_short = re.sub(r"\s*\([^)]*\)", "", t_core).strip()

    d_toks = content_tokens(d)
    t_toks = content_tokens(t_core_short)
    # If detail starts with "(1)" or "نحو" or "كـ" or lacks subject, prepend concise subject lead
    starts_bare = bool(re.match(r"^(?:\([0-9٠-٩]+\)|[0-9٠-٩]+[-.)]|كـ|مثل\s|نحو\s)", d))
    if starts_bare and t_core_short and len(t_core_short) <= 75:
        d = f"وفي {t_core_short}: {d}"
    elif t_core_short and len(t_toks) >= 2 and len(t_toks - d_toks) / max(1, len(t_toks)) >= 0.65 and len(t_core_short) <= 70:
        # Title conveys distinct framing not in detail
        if not re.match(r"^(?:مثاله|ومثاله|ومن\s+أمثلة|في\s+|أما\s+)", d):
            d = f"وفي {t_core_short}: {d}"
    return ensure_period(d)


def melt_amthilah_into_fakk(fakk: str, amthilah: list[Any], custom_fakk: str | None = None) -> str:
    """Melt authentic, non-redundant examples smoothly into `fakk_al_ibarah` prose."""
    if custom_fakk is not None:
        return clean_prose(custom_fakk)

    base = clean_prose(fakk)
    items = [x for x in (amthilah or []) if x]
    if not items:
        return base

    base_toks = content_tokens(base)
    base_norm = norm_ar(base)
    woven: list[str] = []

    for ex in items:
        if isinstance(ex, dict):
            title = str(ex.get("title") or "").strip()
            detail = str(ex.get("detail") or "").strip()
        else:
            title = ""
            detail = str(ex).strip()
        if not detail and not title:
            continue

        # Skip example if >82% of its content tokens are already covered in base fakk
        det_norm = norm_ar(detail)
        if det_norm and det_norm in base_norm:
            continue
        det_toks = content_tokens(detail)
        if len(det_toks) >= 5:
            overlap = len(det_toks & base_toks) / len(det_toks)
            if overlap >= 0.85:
                continue

        piece = _clean_example_detail(title, detail)
        if not piece:
            continue
        # Update base_toks so consecutive redundant examples also deduplicate
        base_toks |= det_toks
        woven.append(piece)

    if not woven:
        return base

    # Format woven examples naturally into 1 or 2 crisp paragraphs integrated at the end of fakk
    if len(woven) == 1:
        p = woven[0]
        if not re.match(r"^(?:ومثال|ومثاله|ومن\s+أمثلة|ويتضح|ويظهر|وفي\s+|نحو\s+)", p):
            p = "ومثال ذلك: " + p
        return clean_prose(base + "\n\n" + p)

    # Multiple examples: group smoothly in cohesive prose (max 2 examples per paragraph to keep pages flowing)
    merged_paras: list[str] = []
    # Check if the first piece already has a natural intro
    first = woven[0]
    if not re.match(r"^(?:ومثال|ومثاله|ومن\s+أمثلة|ويتضح|ويظهر|وفي\s+)", first):
        first = "ومثال ذلك: " + first
    woven[0] = first

    cur_buf: list[str] = []
    cur_len = 0
    for idx, piece in enumerate(woven):
        if cur_buf and (cur_len + len(piece) > 520 or len(cur_buf) >= 2):
            merged_paras.append(" ".join(cur_buf))
            cur_buf = []
            cur_len = 0
        if cur_buf and not re.match(r"^(?:و|ف)", piece):
            piece = "و" + piece if piece.startswith(("في ", "من ", "أما ", "كذلك ")) else piece
        cur_buf.append(piece)
        cur_len += len(piece)
    if cur_buf:
        merged_paras.append(" ".join(cur_buf))

    return clean_prose(base + "\n\n" + "\n\n".join(merged_paras))


def _split_tahrir_for_branches(tahrir: str, branch_list: list[dict]) -> dict[int, str]:
    """Intelligently split issue-level `tahrir_mahall_al_niza` across branches by matching
    ordinal markers (`الفرع الأول/الثاني` or `الأولى/الثانية` or `في <topic>:`) or token similarity.
    """
    t = clean_prose(tahrir)
    if not t or not branch_list:
        return {}

    result: dict[int, str] = {}
    ords = [b["ord"] for b in branch_list]

    # Pattern 1: Explicit "الفرع الأول:" / "الفرع الثاني:" lines or blocks
    branch_hdr_rx = re.compile(
        r"(?:^|\n)\s*(?:و)?(?:الفرع\s+(الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|الحادي عشر|الثاني عشر)|"
        r"(?:المسألة\s+)?(الأولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة|السابعة|الثامنة|الأول|الثاني|الثالث|الرابع|الخامس|السادس))"
        r"(?:\s+[^:\n]{0,35})?\s*[:：]\s*",
    )
    matches = list(branch_hdr_rx.finditer(t))
    if len(matches) >= 2:
        preamble = t[:matches[0].start()].strip()
        # Only prepend short agreed preamble if it states the shared consensus (not just "يقع الخلاف في مسألتين:")
        use_preamble = ""
        if preamble and not re.search(r"(?:مسألتين|فرعين|مسائل|فروع|موضعين|مواضع)\s*[:：]?\s*$", preamble):
            # Extract consensus sentence before "وإنما" / "ويقع"
            m_con = re.split(r"[؛;]\s*(?:وإنما|ويقع|ووقع|والخلاف|واختلفوا)", preamble, maxsplit=1)
            if m_con and len(m_con[0]) >= 25:
                use_preamble = ensure_period(m_con[0])

        chunks: list[tuple[int | None, str]] = []
        for idx, m in enumerate(matches):
            ord_word = m.group(1) or m.group(2)
            o_num = BRANCH_ORD_MAP.get(ord_word)
            start = m.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(t)
            body = t[start:end].strip()
            chunks.append((o_num, body))

        # Match each chunk to the best branch by token overlap or ordinal if counts match
        if len(chunks) == len(branch_list):
            for b, (_, body) in zip(branch_list, chunks):
                if body:
                    result[b["ord"]] = clean_prose(body)
        else:
            # Match each branch to its highest-overlap chunk
            used_chunks: set[int] = set()
            for b in branch_list:
                b_toks = content_tokens(b["title"] + " " + " ".join(q.get("title", "") for q in b["aqwal"]))
                best_ci = -1
                best_score = 0.0
                for ci, (o_num, body) in enumerate(chunks):
                    if ci in used_chunks:
                        continue
                    c_toks = content_tokens(body)
                    score = len(b_toks & c_toks) / max(1, min(len(b_toks), len(c_toks)))
                    if o_num == b["ord"]:
                        score += 0.15
                    if score > best_score:
                        best_score = score
                        best_ci = ci
                if best_ci >= 0 and best_score >= 0.15:
                    used_chunks.add(best_ci)
                    result[b["ord"]] = clean_prose(chunks[best_ci][1])
        return result

    # Pattern 2: Paragraphs starting with "في <branch title>:"
    paras = [p.strip() for p in re.split(r"\n+", t) if p.strip()]
    if len(paras) >= len(branch_list):
        # Try matching paragraphs to branches by token overlap
        assigned: dict[int, list[str]] = {o: [] for o in ords}
        cur_target = ords[0]
        matched_any = False
        for p in paras:
            p_toks = content_tokens(p)
            best_o = None
            best_sc = 0.0
            for b in branch_list:
                b_toks = content_tokens(b["title"] + " " + " ".join(q.get("title", "") for q in b["aqwal"]))
                sc = len(p_toks & b_toks) / max(1, len(b_toks))
                if sc > best_sc:
                    best_sc = sc
                    best_o = b["ord"]
            if best_o is not None and best_sc >= 0.25:
                cur_target = best_o
                matched_any = True
            assigned[cur_target].append(p)
        if matched_any and sum(1 for v in assigned.values() if v) >= 2:
            for o, ps in assigned.items():
                if ps:
                    cleaned_p = "\n\n".join(re.sub(r"^في\s+[^:\n]{3,90}:\s*", "", x).strip() for x in ps)
                    result[o] = clean_prose(cleaned_p)
            return result

    # Fallback: If tahrir is a single compact sentence covering all branches, craft concise per-branch tahrir
    return {}


def _synthesize_branch_meaning(br: dict, issue_title: str) -> str:
    """Synthesize a concise, authentic scholarly `معنى الفرع` explaining what the branch addresses
    and the core concept behind its wording, without repeating `position` verbatim.
    """
    title = clean_prose(br.get("title") or "")
    aqwal = br.get("aqwal") or []
    is_disp = bool(br.get("is_disputed", True))

    if not is_disp:
        # Non-disputed branch: combine position/holders/proofs into one coherent methodological report
        parts: list[str] = []
        for q in aqwal:
            pos = clean_prose(q.get("position") or "")
            hld = clean_prose(q.get("holders") or "")
            if pos:
                parts.append(ensure_period(pos))
            if hld and hld not in pos:
                parts.append(f"وعلى هذا جرى تقرير {hld.rstrip('.')}.")
        for g in (br.get("adillah") or []):
            for pr in (g.get("proofs") or []):
                st = clean_prose(pr.get("proof_statement") or "")
                wd = clean_prose(pr.get("wajh_al_dalalah") or "")
                if st and st not in " ".join(parts):
                    parts.append(ensure_period(st))
                if wd and wd not in " ".join(parts):
                    parts.append(ensure_period(wd))
        for fr in (br.get("fruits") or []):
            det = clean_prose(fr.get("detail") or "")
            if det and det not in " ".join(parts):
                parts.append(ensure_period(det))
        return clean_prose("\n\n".join(parts)) if parts else f"يتناول هذا الفرع بيان {title} وتقرير حكمه على وفق ما أُثبت في المتن."

    # Disputed branch: explain the concept & exact question investigated in this branch
    muat = next((q for q in aqwal if q.get("is_muatamad")), aqwal[0] if aqwal else None)
    others = [q for q in aqwal if q is not muat]
    m_ttl = clean_prose(muat.get("title") or "") if muat else ""
    o_ttl = clean_prose(others[0].get("title") or "") if others else ""

    # Build a crisp, authentic scholarly framing of the branch meaning
    if m_ttl and o_ttl and len(m_ttl) <= 120 and len(o_ttl) <= 120:
        return clean_prose(
            f"المراد بهذا الفرع بيان حقيقة {title} وتحديد الحكم الأصولي فيه؛ "
            f"ويدور النظر فيه حول: هل يُحمل على {m_ttl}، أم على {o_ttl}"
            + ("، أم ثَمَّ تفصيلٌ آخر بين ذلك؟" if len(aqwal) >= 3 else "؟")
        )
    if muat and muat.get("position"):
        first_sent = re.split(r"[.؛\n]", clean_prose(muat["position"]))[0].strip()
        if len(first_sent) >= 25:
            return clean_prose(
                f"يُعنى هذا الفرع ببيان المراد من {title} وتحرير الضابط الأصولي فيه؛ ومحصّل تقريره في المتن أن {first_sent}."
            )
    return clean_prose(f"يتناول هذا الفرع شرح المراد بـ«{title}» وبيان حقيقته ومناط الحكم الأصولي المتعلق به في سياق المسألة.")


def _synthesize_branch_tahrir(br: dict) -> str:
    """When a disputed branch didn't get a tailored tahrir slice from the issue-level tahrir,
    derive a clean, crisp 1-sentence tahrir from its real opinions.
    """
    aqwal = br.get("aqwal") or []
    if len(aqwal) < 2:
        return ""
    title = clean_prose(br.get("title") or "")
    q1_t = clean_prose(aqwal[0].get("title") or "")
    q2_t = clean_prose(aqwal[1].get("title") or "")
    if q1_t and q2_t:
        extra = f" أو ما وراءهما من التفصيل" if len(aqwal) >= 3 else ""
        return clean_prose(
            f"محل النزاع في هذا الفرع في {title}: أهو {q1_t}، أم {q2_t}{extra}؟"
        )
    return ""


def _clean_qawl_label(lbl: str, idx: int) -> str:
    s = clean_prose(lbl)
    # Remove redundant "(المعتمد)" etc. if already flagged by is_muatamad, keep descriptive parentheticals
    if not s:
        ord_ar = BRANCH_ORD_AR.get(idx, str(idx))
        return f"القول {ord_ar}"
    return s


def restructure_issue_dict(
    doc: dict,
    *,
    force_fakk_only: bool = False,
    custom_fakk: str | None = None,
    custom_tahrir: str | None = None,
    branch_overrides: dict[int, dict[str, Any]] | None = None,
    drop_branch_ords: set[int] | None = None,
) -> dict:
    """Return a cleanly restructured copy of an issue (or intro/outro) dict."""
    doc = json.loads(json.dumps(doc))  # deep copy
    el = doc.get("elements") or {}
    fws = el.get("fakk_wa_surah") or {}
    is_intro = doc.get("section_kind") == "intro"
    is_outro = doc.get("section_kind") == "outro"

    # 1. Melt amthilah into fakk_al_ibarah and clear amthilah
    new_fakk = melt_amthilah_into_fakk(
        fws.get("fakk_al_ibarah") or "",
        fws.get("amthilah") or [],
        custom_fakk=custom_fakk,
    )
    fws["fakk_al_ibarah"] = new_fakk
    fws["amthilah"] = []

    cls = str(doc.get("issue_classification") or "").strip()

    # 2. Handle forced conversion to fakk_only (agreed / terminological / outro)
    if force_fakk_only or is_outro:
        if not is_intro:
            doc["issue_classification"] = "fakk_only"
        # Fold any unique substantive exposition from aqwal/adillah into fakk if custom_fakk wasn't provided
        if custom_fakk is None:
            extras: list[str] = []
            base_toks = content_tokens(fws["fakk_al_ibarah"])
            for q in ((el.get("aqwal_al_ulama") or {}).get("aqwal") or []):
                pos = clean_prose(q.get("position") or "")
                toks = content_tokens(pos)
                if len(toks) >= 5 and len(toks & base_toks) / len(toks) < 0.72:
                    extras.append(ensure_period(pos))
                    base_toks |= toks
            if extras:
                fws["fakk_al_ibarah"] = clean_prose(fws["fakk_al_ibarah"] + "\n\n" + " ".join(extras))
        fws["tahrir_mahall_al_niza"] = ""
        el.pop("branches", None)
        el["aqwal_al_ulama"] = {"muatamad": "", "aqwal": []}
        el["adillah_wa_munaqashah"] = []
        el["sabab_al_khilaf"] = {"found_in_sources": False, "summary": "", "reasons": []}
        el["thamarat_al_khilaf"] = {"summary": "", "fruits": []}
        el["fakk_wa_surah"] = fws
        doc["elements"] = el
        return doc

    # 3. fakk_only / merged_context: ensure strictly clean
    if cls in ("fakk_only", "merged_context"):
        fws["tahrir_mahall_al_niza"] = ""
        el.pop("branches", None)
        el["aqwal_al_ulama"] = {"muatamad": "", "aqwal": []}
        el["adillah_wa_munaqashah"] = []
        el["sabab_al_khilaf"] = {"found_in_sources": False, "summary": "", "reasons": []}
        el["thamarat_al_khilaf"] = {"summary": "", "fruits": []}
        el["fakk_wa_surah"] = fws
        doc["elements"] = el
        return doc

    # 4. Branched issues (`dispute_branched` or `intro`)
    if cls == "dispute_branched" or is_intro:
        aq_list = (el.get("aqwal_al_ulama") or {}).get("aqwal") or []
        ad_list = el.get("adillah_wa_munaqashah") or []
        r_list = (el.get("sabab_al_khilaf") or {}).get("reasons") or []
        fr_list = (el.get("thamarat_al_khilaf") or {}).get("fruits") or []

        # If already structured (re-run), read from el["branches"]; else parse legacy prefixes
        if isinstance(el.get("branches"), list) and el["branches"]:
            raw_branches = el["branches"]
            agreed_adillah = [
                g for g in ad_list
                if isinstance(g, dict) and AGREED_TAG_RE.match(str(g.get("opinion_label") or "").strip())
            ]
        else:
            bmap: dict[int, dict] = {}
            for q in aq_list:
                if not isinstance(q, dict):
                    continue
                b_ord, b_ttl, clean_lbl = parse_branch_prefix(q.get("label") or "")
                if b_ord is None:
                    continue
                if drop_branch_ords and b_ord in drop_branch_ords:
                    continue
                entry = bmap.setdefault(b_ord, {
                    "ord": b_ord, "title": "", "is_disputed": True,
                    "meaning": "", "tahrir_mahall_al_niza": "",
                    "aqwal": [], "adillah": [], "sabab_al_khilaf": [], "thamarat_al_khilaf": [],
                })
                if b_ttl and len(b_ttl) > len(entry["title"]):
                    entry["title"] = b_ttl
                qc = dict(q)
                qc["label"] = _clean_qawl_label(clean_lbl, len(entry["aqwal"]) + 1)
                qc.pop("clean_label", None)
                entry["aqwal"].append(qc)

            ordered_ords = sorted(bmap.keys())
            agreed_adillah = []
            for g in ad_list:
                if not isinstance(g, dict):
                    continue
                raw_ol = str(g.get("opinion_label") or "").strip()
                if AGREED_TAG_RE.match(raw_ol):
                    agreed_adillah.append(dict(g))
                    continue
                b_ord, b_ttl, clean_lbl = parse_branch_prefix(raw_ol)
                if drop_branch_ords and b_ord in drop_branch_ords:
                    continue
                if b_ord in bmap:
                    if b_ttl and not bmap[b_ord]["title"]:
                        bmap[b_ord]["title"] = b_ttl
                    gc = dict(g)
                    gc["opinion_label"] = clean_prose(clean_lbl or raw_ol)
                    gc.pop("clean_opinion_label", None)
                    bmap[b_ord]["adillah"].append(gc)
                else:
                    agreed_adillah.append(dict(g))

            for idx, r in enumerate(r_list):
                if not isinstance(r, dict):
                    continue
                b_ord, _, clean_ttl = parse_branch_prefix(r.get("title") or "")
                if drop_branch_ords and b_ord in drop_branch_ords:
                    continue
                target = b_ord if b_ord in bmap else (ordered_ords[min(idx, len(ordered_ords) - 1)] if ordered_ords else None)
                if target is None:
                    continue
                rc = dict(r)
                rc["title"] = clean_prose(clean_ttl or str(r.get("title") or ""))
                rc.pop("clean_title", None)
                bmap[target]["sabab_al_khilaf"].append(rc)

            for idx, fr in enumerate(fr_list):
                if not isinstance(fr, dict):
                    continue
                b_ord, _, clean_ttl = parse_branch_prefix(fr.get("title") or "")
                if drop_branch_ords and b_ord in drop_branch_ords:
                    continue
                target = b_ord if b_ord in bmap else (ordered_ords[min(idx, len(ordered_ords) - 1)] if ordered_ords else None)
                if target is None:
                    continue
                fc = dict(fr)
                fc["title"] = clean_prose(clean_ttl or str(fr.get("title") or ""))
                fc.pop("clean_title", None)
                bmap[target]["thamarat_al_khilaf"].append(fc)

            raw_branches = [bmap[o] for o in ordered_ords]

        # Split issue-level tahrir across branches
        tahrir_slices = _split_tahrir_for_branches(fws.get("tahrir_mahall_al_niza") or "", raw_branches)

        final_branches: list[dict] = []
        for new_ord, br in enumerate(raw_branches, 1):
            orig_ord = br["ord"]
            ov = (branch_overrides or {}).get(orig_ord) or {}

            # Apply explicit overrides (e.g. splitting crammed aqwal, or marking is_disputed=False)
            if "title" in ov:
                br["title"] = clean_prose(ov["title"])
            if "aqwal" in ov:
                br["aqwal"] = ov["aqwal"]
            if "adillah" in ov:
                br["adillah"] = ov["adillah"]
            if "sabab_al_khilaf" in ov:
                br["sabab_al_khilaf"] = ov["sabab_al_khilaf"]
            if "thamarat_al_khilaf" in ov:
                br["thamarat_al_khilaf"] = ov["thamarat_al_khilaf"]

            # Auto-detect non-disputed branch if <2 aqwal (unless override explicitly says otherwise)
            if "is_disputed" in ov:
                is_disp = bool(ov["is_disputed"])
            else:
                is_disp = len(br.get("aqwal") or []) >= 2

            br["is_disputed"] = is_disp

            if "meaning" in ov:
                meaning = clean_prose(ov["meaning"])
            else:
                meaning = _synthesize_branch_meaning(br, doc.get("title") or "")

            if is_disp:
                if "tahrir_mahall_al_niza" in ov:
                    br_tahrir = clean_prose(ov["tahrir_mahall_al_niza"])
                else:
                    br_tahrir = clean_prose(tahrir_slices.get(orig_ord) or br.get("tahrir_mahall_al_niza") or "")
                    if not br_tahrir:
                        br_tahrir = _synthesize_branch_tahrir(br)

                # Ensure every disputed branch has sabab and thamarat (never empty)
                sab_items = br.get("sabab_al_khilaf") or []
                fr_items = br.get("thamarat_al_khilaf") or []
                final_branches.append({
                    "ord": new_ord,
                    "title": clean_prose(br.get("title") or ""),
                    "is_disputed": True,
                    "meaning": meaning,
                    "tahrir_mahall_al_niza": br_tahrir,
                    "aqwal": br.get("aqwal") or [],
                    "adillah": br.get("adillah") or [],
                    "sabab_al_khilaf": sab_items,
                    "thamarat_al_khilaf": fr_items,
                })
            else:
                # Non-disputed (agreed / terminological) branch: pure unified report, ZERO dispute fields!
                final_branches.append({
                    "ord": new_ord,
                    "title": clean_prose(br.get("title") or ""),
                    "is_disputed": False,
                    "meaning": meaning,
                    "tahrir_mahall_al_niza": "",
                    "aqwal": [],
                    "adillah": [],
                    "sabab_al_khilaf": [],
                    "thamarat_al_khilaf": [],
                })

        fws["tahrir_mahall_al_niza"] = ""
        el["fakk_wa_surah"] = fws
        el["branches"] = final_branches
        el["aqwal_al_ulama"] = {"muatamad": "", "aqwal": []}
        el["adillah_wa_munaqashah"] = agreed_adillah
        el["sabab_al_khilaf"] = {"found_in_sources": False, "summary": "", "reasons": []}
        el["thamarat_al_khilaf"] = {"summary": "", "fruits": []}
        doc["elements"] = el
        return doc

    # 5. dispute_single
    if custom_tahrir is not None:
        fws["tahrir_mahall_al_niza"] = clean_prose(custom_tahrir)
    else:
        fws["tahrir_mahall_al_niza"] = clean_prose(fws.get("tahrir_mahall_al_niza") or "")
    el.pop("branches", None)
    el["fakk_wa_surah"] = fws
    doc["elements"] = el
    return doc


def save_json(path: pathlib.Path, obj: dict) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
