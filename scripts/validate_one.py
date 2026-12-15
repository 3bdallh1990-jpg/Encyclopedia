#!/usr/bin/env python3
"""Validate one or more individual issue JSON files without modifying shared bundles."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_and_validate_subissues import JSON_DIR, load_parent_issues, validate_issue_subissues


def main():
    if len(sys.argv) < 2:
        print("Usage: validate_one.py <issue_id> [issue_id ...]")
        sys.exit(1)
    parents = load_parent_issues()
    all_errs = []
    for arg in sys.argv[1:]:
        iid = int(arg)
        jpath = os.path.join(JSON_DIR, f"issue_{iid:03d}.json")
        if not os.path.exists(jpath):
            all_errs.append(f"Missing {jpath}")
            continue
        with open(jpath, "r", encoding="utf-8") as f:
            data = json.load(f)
        subs = data["subIssues"] if isinstance(data, dict) and "subIssues" in data else data
        errs = validate_issue_subissues(parents[iid], subs)
        if errs:
            all_errs.extend(errs)
        else:
            print(f"OK Issue {iid:03d}: {len(subs)} sub-issues, 100% matn match, full 5 pillars + verbatim quotes!")
    if all_errs:
        for e in all_errs:
            print("ERROR:", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
