# -*- coding: utf-8 -*-
"""给所有被撤回的脚本加警告头（⚠ 防误用）。"""
from __future__ import annotations

import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MSG = ("⛔⛔⛔ **本器基于【已被撤回】的性能数字（年化 +7.09% / +5.15% 等）⇒ ⚠ 请勿使用。**\n"
       "> ⭐ 撤回原因：⭐ **持有期收益语义有 bug** ⇒ ⚠ 见 `docs/futures-cup-RETRACTION-20261008.md`\n"
       "> ⭐ 与 `docs/futures-cup-FINAL-VERDICT-20261008.md`。\n"
       "> ⭐ **语义正确的实现只有 +0.43% 年化 / IR +0.09 ⇒ 策略不可用。**")

TARGETS = [
    "futures_cup_final_spec.py",
    "futures_cup_final_3lots.py",
    "futures_cup_candidate_check.py",
    "futures_cup_candidateB_check.py",
    "futures_cup_hold_deep.py",
    "futures_cup_hold_less_turnover.py",
    "futures_cup_rank_weight.py",
    "futures_cup_yuan_significance.py",
    "futures_cup_small_notional_many.py",
    "futures_cup_exclude_scan.py",
    "futures_cup_ratio_exclude.py",
    "futures_cup_tail_specialize.py",
    "futures_cup_account_equity.py",
    "futures_cup_dollar_neutral.py",
    "futures_cup_homogeneous.py",
    "futures_cup_dd_levers.py",
    "futures_cup_lots.py",
    "futures_cup_lots2.py",
    "futures_cup_integer_lots.py",
    "futures_cup_intlots2.py",
    "futures_cup_intlots_check.py",
]


def main() -> int:
    done, skip = [], []
    for name in TARGETS:
        p = ROOT / "scripts" / name
        if not p.exists():
            skip.append(name + " (不存在)")
            continue
        t = p.read_text(encoding="utf-8")
        if "已被撤回" in t:
            skip.append(name + " (已标注)")
            continue
        i = t.find('"""')
        j = t.find('"""', i + 3) if i >= 0 else -1
        if i < 0 or j < 0:
            skip.append(name + " (无 docstring)")
            continue
        t = t[:j] + "\n\n> ## " + MSG + "\n" + t[j:]
        p.write_text(t, encoding="utf-8")
        done.append(name)
    print("✅ 已加警告 %d 个:" % len(done))
    for d in done:
        print("   %s" % d)
    print("⚠ 跳过 %d 个:" % len(skip))
    for s in skip:
        print("   %s" % s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
