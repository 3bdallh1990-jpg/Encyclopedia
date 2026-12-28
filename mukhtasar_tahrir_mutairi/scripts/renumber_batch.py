#!/usr/bin/env python3
"""Assign continuous global sequential numbers to a batch draft JSON and save as batches/batch_XX.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PROGRESS_PATH = BASE_DIR / "progress.json"


def renumber_sub_items(sub_items: list[dict], prefix: str) -> list[dict]:
    out = []
    for idx, item in enumerate(sub_items, start=1):
        code = f"{prefix}.{idx}"
        new_item = dict(item)
        new_item["code"] = code
        children = item.get("children") or []
        new_item["children"] = renumber_sub_items(children, code) if children else []
        out.append(new_item)
    return out


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: renumber_batch.py <draft_json> <target_batch_json>")
        return 1

    draft_path = Path(sys.argv[1])
    target_path = Path(sys.argv[2])

    prog = json.loads(PROGRESS_PATH.read_text(encoding="utf-8"))
    next_num = int(prog["next_issue_number"])

    data = json.loads(draft_path.read_text(encoding="utf-8"))
    issues = data.get("issues", [])
    if not issues:
        print(f"ERROR: No issues found in {draft_path}")
        return 1

    start_num = next_num
    for issue in issues:
        issue["issue_number"] = next_num
        sub_items = issue.get("sub_items") or []
        issue["sub_items"] = renumber_sub_items(sub_items, str(next_num)) if sub_items else []
        next_num += 1
    end_num = next_num - 1

    target_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Renumbered Batch {data['batch_number']}: {len(issues)} issues -> [{start_num}]..[{end_num}] -> {target_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
