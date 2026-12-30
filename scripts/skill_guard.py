# -*- coding: utf-8 -*-
"""计划任务的运行前闸：入口必须仍在 ``config/skills.json`` 里。

    python -X utf8 -m scripts.skill_guard --entry scripts/run_screener.py

rc 0 = 清单有效且入口已登记；rc 2 = 清单坏了 / 入口未登记（任务不执行）。
清单本身无效也 fail-closed：坏名册不能放行任何任务。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.skills import manifest  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="skill manifest run gate")
    parser.add_argument("--entry", required=True)
    args = parser.parse_args(argv)
    try:
        summary = manifest.validate()
    except manifest.ManifestError as exc:
        print(f"ERROR: skill manifest invalid: {exc}", file=sys.stderr)
        return 2
    item = manifest.find(args.entry)
    if item is None:
        print(f"ERROR: entry {args.entry!r} 不在能力清单里（拒绝执行）",
              file=sys.stderr)
        return 2
    print(json.dumps({"ok": True, "entry": item["entry"],
                      "skill": item["name"],
                      "side_effects": item["side_effects"],
                      "accounts": item["accounts"],
                      "skills": summary["skills"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
