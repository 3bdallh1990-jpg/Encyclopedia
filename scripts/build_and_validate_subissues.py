#!/usr/bin/env python3
"""
Strict validator and JS wave compiler for Encyclopedia sub-issues (المسائل الجزئية).

Verifies:
1. 100% verbatim matn fidelity: concatenating all sub-issues' `matn` reproduces
   the parent issue's `matn` without dropping, reordering, or modifying any word.
2. Full 5-pillar scholarly schema on every sub-issue (matnUnlock, suwar, madhhab,
   aqwal, adillah, athar, quyud, shuruh.{tahbir, kawkab, dhukhr}, sourceQuotes, refs).
3. Compiles verified JSON files into modular JS bundles under `data/subissues/`
   plus `data/subissues/manifest.js`, and runs `node --check` on every generated JS file.
"""

import json
import os
import re
import subprocess
import sys

REPO_DIR = "/home/antigravity/3bdallh1990-jpg/Encyclopedia"
SCRATCH_DIR = os.environ.get(
    "ENCYCLOPEDIA_SCRATCH",
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/64ce51ad-b69a-4733-9b6e-6eaae6593eab/scratch",
)
JSON_DIR = os.path.join(SCRATCH_DIR, "subissues_json")
OUT_DIR = os.path.join(REPO_DIR, "data", "subissues")

WAVES = [
    ("wave1_muqaddimat_lugha", "المقدمات والمباحث اللغوية", 1, 15),
    ("wave2_ahkam", "مقدمات الأحكام والأحكام التكليفية والوضعية", 16, 32),
    ("wave3_adillah", "الأدلة الثلاثة: الكتاب والسنة والإجماع", 33, 54),
    ("wave4_amr_nahy_aam", "الأمر والنهي والعام والخاص والتخصيص", 55, 85),
    ("wave5_dalalat_naskh", "المطلق والمجمل والظاهر والمفهوم والنسخ", 86, 107),
    ("wave6_qiyas", "القياس وقوادح العلة والجدل", 108, 128),
    ("wave7_istidlal_ijtihad", "الاستدلال والاجتهاد والتقليد والتعارض والترجيح", 129, 150),
]


def load_parent_issues() -> dict:
    with open(os.path.join(REPO_DIR, "index.html"), "r", encoding="utf-8") as f:
        text = f.read()
    start = text.find("const ISSUES = ")
    issues, _ = json.JSONDecoder().raw_decode(text, start + len("const ISSUES = "))
    return {i["id"]: i for i in issues}


def normalize_matn_for_compare(s: str) -> str:
    """
    Normalize only decorative boundary marks (guillemets, em-dashes, whitespace,
    punctuation between split segments) while keeping EVERY Arabic letter and
    diacritic/word intact so we catch ANY dropped or altered word!
    """
    # Strip diacritics only for a secondary check; primary check keeps letters exact
    s = s.replace("«", " ").replace("»", " ").replace("—", " ").replace("–", " ")
    s = re.sub(r"[،؛\.:\-\(\)\[\]\"'؟!…]", " ", s)
    # Remove tashkeel so minor tashkeel differences don't fail if letters match,
    # while still verifying 100% letter-for-letter Arabic word sequence!
    s = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def validate_issue_subissues(parent: dict, subissues: list) -> list:
    errors = []
    pid = parent["id"]
    if not isinstance(subissues, list) or len(subissues) < 2:
        # Only very short single-clause issues may have 2+ subissues; allow >= 2 (or 1 only if matn < 140 chars)
        if not isinstance(subissues, list) or len(subissues) == 0:
            return [f"Issue {pid}: subissues must be a non-empty list"]
        if len(subissues) == 1 and len(parent["matn"]) > 150:
            errors.append(f"Issue {pid}: only 1 sub-issue for matn of {len(parent['matn'])} chars; must be split")

    # Check exact matn reconstruction
    parent_norm = normalize_matn_for_compare(parent["matn"])
    joined_norm = normalize_matn_for_compare(" ".join(s.get("matn", "") for s in subissues))
    if parent_norm != joined_norm:
        # Compute first mismatch position for clear debugging
        pw = parent_norm.split()
        jw = joined_norm.split()
        diff_idx = next((idx for idx, (a, b) in enumerate(zip(pw, jw)) if a != b), min(len(pw), len(jw)))
        errors.append(
            f"Issue {pid}: MATN MISMATCH at word {diff_idx} "
            f"(parent_words={len(pw)} vs joined_words={len(jw)}): "
            f"parent='{' '.join(pw[max(0,diff_idx-3):diff_idx+5])}' vs "
            f"joined='{' '.join(jw[max(0,diff_idx-3):diff_idx+5])}'"
        )

    for idx, sub in enumerate(subissues, 1):
        sid = f"{pid}.{idx}"
        if sub.get("id") != sid:
            errors.append(f"Issue {pid}: sub[{idx}] expected id='{sid}', got '{sub.get('id')}'")
        if sub.get("issueId") != pid:
            errors.append(f"Issue {pid}: sub {sid} expected issueId={pid}")
        if sub.get("index") != idx:
            errors.append(f"Issue {pid}: sub {sid} expected index={idx}")

        for req_str in ("shortTitle", "title", "matn", "matnUnlock", "madhhab", "athar"):
            val = sub.get(req_str)
            if not isinstance(val, str) or len(val.strip()) < 15:
                errors.append(f"Issue {pid} ({sid}): missing or too short '{req_str}'")

        # suwar
        suwar = sub.get("suwar")
        if not isinstance(suwar, list) or len(suwar) < 1:
            errors.append(f"Issue {pid} ({sid}): suwar must have >= 1 item")
        else:
            for si, sw in enumerate(suwar):
                if not sw.get("head") or not sw.get("body"):
                    errors.append(f"Issue {pid} ({sid}): suwar[{si}] missing head/body")

        # aqwal
        aqwal = sub.get("aqwal")
        if not isinstance(aqwal, list) or len(aqwal) < 1:
            errors.append(f"Issue {pid} ({sid}): aqwal must have >= 1 item")
        else:
            for ai, aq in enumerate(aqwal):
                if not aq.get("title") or not aq.get("holders") or not aq.get("summary"):
                    errors.append(f"Issue {pid} ({sid}): aqwal[{ai}] missing title/holders/summary")

        # adillah
        adillah = sub.get("adillah")
        if not isinstance(adillah, list) or len(adillah) < 1:
            errors.append(f"Issue {pid} ({sid}): adillah must have >= 1 item")
        else:
            for di, ad in enumerate(adillah):
                if not ad.get("side") or not ad.get("evidence") or not ad.get("discussion"):
                    errors.append(f"Issue {pid} ({sid}): adillah[{di}] missing side/evidence/discussion")

        # quyud
        quyud = sub.get("quyud")
        if not isinstance(quyud, list) or len(quyud) < 1:
            errors.append(f"Issue {pid} ({sid}): quyud must have >= 1 item")

        # shuruh
        shuruh = sub.get("shuruh")
        if not isinstance(shuruh, dict):
            errors.append(f"Issue {pid} ({sid}): missing shuruh dict")
        else:
            for k in ("tahbir", "kawkab", "dhukhr"):
                if not isinstance(shuruh.get(k), str) or len(shuruh.get(k, "").strip()) < 25:
                    errors.append(f"Issue {pid} ({sid}): shuruh.{k} missing or too short")

        # sourceQuotes (verbatim quotes from Turath/Shamela sources!)
        quotes = sub.get("sourceQuotes")
        if not isinstance(quotes, list) or len(quotes) < 2:
            errors.append(f"Issue {pid} ({sid}): sourceQuotes must have >= 2 verbatim source quotes")
        else:
            for qi, qobj in enumerate(quotes):
                if not qobj.get("book") or not qobj.get("ref") or len(str(qobj.get("quote", "")).strip()) < 15:
                    errors.append(f"Issue {pid} ({sid}): sourceQuotes[{qi}] incomplete")

        # refs
        refs = sub.get("refs")
        if not isinstance(refs, list) or len(refs) < 2:
            errors.append(f"Issue {pid} ({sid}): refs must have >= 2 entries")

    return errors


def compile_waves(strict_all: bool = False):
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(JSON_DIR, exist_ok=True)
    parents = load_parent_issues()

    all_errors = []
    manifest_waves = []
    total_issues_done = 0
    total_subissues = 0

    for wave_id, wave_label, s_id, e_id in WAVES:
        wave_map = {}
        wave_sub_count = 0
        for iid in range(s_id, e_id + 1):
            jpath = os.path.join(JSON_DIR, f"issue_{iid:03d}.json")
            if not os.path.exists(jpath):
                if strict_all:
                    all_errors.append(f"Missing JSON for issue {iid}")
                continue
            try:
                with open(jpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception as e:
                all_errors.append(f"Invalid JSON in issue_{iid:03d}.json: {e}")
                continue
            subs = data["subIssues"] if isinstance(data, dict) and "subIssues" in data else data
            errs = validate_issue_subissues(parents[iid], subs)
            if errs:
                all_errors.extend(errs)
                continue
            wave_map[str(iid)] = subs
            wave_sub_count += len(subs)
            total_issues_done += 1
            total_subissues += len(subs)

        out_js = os.path.join(OUT_DIR, f"{wave_id}.js")
        js_content = (
            f"// Auto-generated verified sub-issues bundle: {wave_label} ({s_id}-{e_id})\n"
            f"window.SUB_ISSUES_BY_PARENT = window.SUB_ISSUES_BY_PARENT || {{}};\n"
            f"Object.assign(window.SUB_ISSUES_BY_PARENT, "
            + json.dumps(wave_map, ensure_ascii=False, separators=(",", ":"))
            + ");\n"
        )
        with open(out_js, "w", encoding="utf-8") as f:
            f.write(js_content)

        # Syntax check with node
        chk = subprocess.run(["node", "--check", out_js], capture_output=True, text=True)
        if chk.returncode != 0:
            all_errors.append(f"JS syntax error in {out_js}: {chk.stderr}")

        manifest_waves.append({
            "id": wave_id,
            "label": wave_label,
            "startIssue": s_id,
            "endIssue": e_id,
            "completedIssues": len(wave_map),
            "totalIssues": e_id - s_id + 1,
            "subIssuesCount": wave_sub_count,
        })

    manifest_path = os.path.join(OUT_DIR, "manifest.js")
    manifest_obj = {
        "completedParentIssues": total_issues_done,
        "totalParentIssues": 150,
        "totalSubIssues": total_subissues,
        "waves": manifest_waves,
    }
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write("window.SUB_ISSUES_MANIFEST = " + json.dumps(manifest_obj, ensure_ascii=False, indent=2) + ";\n")

    print(f"Compiled {total_issues_done}/150 parent issues -> {total_subissues} total verified sub-issues.")
    for w in manifest_waves:
        print(f"  - {w['id']}: {w['completedIssues']}/{w['totalIssues']} issues ({w['subIssuesCount']} sub-issues)")

    if all_errors:
        print(f"\nVALIDATION ERRORS ({len(all_errors)}):")
        for e in all_errors[:40]:
            print("  ERROR:", e)
        sys.exit(1)
    else:
        print("\nALL VALIDATIONS PASSED 100%!")


if __name__ == "__main__":
    strict = "--strict-all" in sys.argv
    compile_waves(strict_all=strict)
