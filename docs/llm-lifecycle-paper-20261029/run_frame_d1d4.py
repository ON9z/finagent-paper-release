# -*- coding: utf-8 -*-
"""Execute the frozen sampling frame PREREG-D1D4-sampling-frame-20261029.md.

The frame is fixed and may not be edited. This script only executes it:

  population  docs/anchor/handoff/NNNNNN.md with NNNNNN <= 002235   (N = 2236)
  sample      systematic, k = 18, start = 2236 mod 18 = 4, last <= 2235  (n = 124)
  unit        one handoff file (one work round)
  values      hit / clear / unjudged / na, never collapsed
  endpoints   primary  = hit / (hit + clear + unjudged), with the na denominator printed
              secondary 1 = split at block id 1117, report each half
              secondary 2 = every 4th sample reserved for a blind labeller (not run here)

The 31 reserved blocks are included in the machine run because the frame says to
run all 124; they are marked in the output so that the blind labeller never sees
any predicate output for them.

Exit codes
  0  ran
  3  the frozen frame does not reproduce against the tree on disk (this is not a pass)
"""
from __future__ import annotations

import csv
import importlib.util
import json
import math
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
# ⚠ 2026-11-01 实测实伤：这里原来是 `pathlib.Path("docs/anchor/handoff")`（**相对 cwd**）。
#   从 paper 目录里跑 ⇒ population=0 ⇒ 印「FRAME DOES NOT REPRODUCE」并 rc=3，
#   而这**不是**帧不复现，是**我站错了目录**（准则：「rc 必须取自完整跑完的那一遍」）。
#   ⇒ 锚到仓根（本文件在 <root>/docs/llm-lifecycle-paper-20261029/），与 cwd 无关。
ROOT = HERE.parent.parent
HANDOFF = ROOT / "docs" / "anchor" / "handoff"
OUT_CSV = HERE / "frame_d1d4_results_20261029.csv"
OUT_JSON = HERE / "frame_d1d4_results_20261029.json"

K_STEP = 18
START = 4
UPPER_ID = 2235
EXPECTED_N = 2236
EXPECTED_SAMPLE = 124
SPLIT_AT = 1117

# 本脚本第 9 行自己声明的值域：「values hit / clear / unjudged / na, never collapsed」
VALUE_KEYS = ("hit", "clear", "unjudged", "na")


def domain_gaps(sub, keys=VALUE_KEYS):
    """→ (未落桶的条数, 未识别的值列表)。⛔ 不读全局状态，可单测。

    2026-11-01 加：本脚本过去**任何情况下都 return 0**，而四桶按字面量逐个计数
    ⇒ producer 哪天多还一个值（如 `partial`），rate 的分母会**静默变小**、CI 跟着错，
    而输出看起来完全正常。这与 §18.45 那个「`verified` 列三种写法只数两种」同族。
    """
    cnt = {k: sum(1 for r in sub if r["value"] == k) for k in keys}
    odd = sorted({str(r["value"]) for r in sub} - set(keys))
    return len(sub) - sum(cnt.values()), odd


def selftest():
    """准则 10：已知好样本必须静，已知坏样本必须红。"""
    good = [{"value": "hit"}, {"value": "clear"}, {"value": "unjudged"}, {"value": "na"}]
    bad = good + [{"value": "partial"}]
    cases = [("闭值域 4/4", good, 0, []),
             ("多一个未声明值", bad, 1, ["partial"]),
             ("空子集", [], 0, [])]
    n_bad = 0
    for name, sub, want_gap, want_odd in cases:
        gap, odd = domain_gaps(sub)
        ok = (gap == want_gap and odd == want_odd)
        n_bad += 0 if ok else 1
        print("%s %-16s → gap=%d odd=%s（期望 %d / %s）"
              % ("✅" if ok else "⛔", name, gap, odd, want_gap, want_odd))
    print("RESULT: %s" % ("PASS" if n_bad == 0 else "FAIL"))
    return 0 if n_bad == 0 else 1


def load_predicates():
    spec = importlib.util.spec_from_file_location("pred", HERE / "predicates_d1_d4.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def wilson(hits: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = hits / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def main() -> int:
    pred = load_predicates()

    ids = {int(m.group(1)) for p in HANDOFF.glob("*.md")
           if (m := re.fullmatch(r"(\d{6})\.md", p.name))}
    population = sorted(n for n in ids if n <= UPPER_ID)
    sample = list(range(START, UPPER_ID + 1, K_STEP))

    if len(population) != EXPECTED_N or len(sample) != EXPECTED_SAMPLE:
        print("FRAME DOES NOT REPRODUCE: population=%d (expected %d), sample=%d (expected %d)"
              % (len(population), EXPECTED_N, len(sample), EXPECTED_SAMPLE))
        print("This is not a pass. Do not run and do not adjust the frame after the fact.")
        return 3

    blind = set(sample[::4])
    rows: list[dict] = []
    absent = 0

    for bid in sample:
        path = HANDOFF / ("%06d.md" % bid)
        if not path.exists():
            absent += 1
            for c in pred.CLASSES:
                rows.append({"block": bid, "class": c, "value": "na",
                             "blind_reserved": bid in blind, "missing_file": True})
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for c in pred.CLASSES:
            rows.append({"block": bid, "class": c, "value": pred.judge(c, text),
                         "blind_reserved": bid in blind, "missing_file": False})

    with OUT_CSV.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["block", "class", "value", "blind_reserved", "missing_file"])
        w.writeheader()
        w.writerows(rows)

    summary = {
        "frame": "PREREG-D1D4-sampling-frame-20261029.md",
        "population": len(population),
        "sample": len(sample),
        "missing_files": absent,
        "blind_reserved": len(blind),
        "unit": "one handoff file",
        "per_class": {},
    }

    print("population = %d · sample = %d · missing files = %d · blind-reserved = %d"
          % (len(population), len(sample), absent, len(blind)))
    print()
    print("%-4s %5s %6s %9s %5s %8s   %-20s %s"
          % ("cls", "hit", "clear", "unjudged", "na", "rate", "95% Wilson CI", "hit>0 in both halves"))
    bad_domain = False
    for c in pred.CLASSES:
        sub = [r for r in rows if r["class"] == c]
        cnt = {k: sum(1 for r in sub if r["value"] == k) for k in VALUE_KEYS}
        # ⚠ 2026-11-01 四桶闭包断言。今天 `predicates_d1_d4.judge()` 只还这四个字面量，
        #   ⇒ 这个隐患被 producer 的封闭值域**挡着**（准则 20）。若将来 producer 多还一个值，
        #   这四桶会**静默少算**，而本脚本过去无论发生什么都是 rc=0（闸自满足）。
        n_gap, odd = domain_gaps(sub, VALUE_KEYS)
        if n_gap:
            print("⛔ 值域外：class=%s 有 %d 条不落四桶 · 未识别值=%s" % (c, n_gap, odd))
            bad_domain = True
        denom = cnt["hit"] + cnt["clear"] + cnt["unjudged"]
        rate = cnt["hit"] / denom if denom else float("nan")
        lo, hi = wilson(cnt["hit"], denom)
        lo_half = [r for r in sub if r["block"] <= SPLIT_AT]
        hi_half = [r for r in sub if r["block"] > SPLIT_AT]
        lh = sum(1 for r in lo_half if r["value"] == "hit")
        hh = sum(1 for r in hi_half if r["value"] == "hit")
        both = lh > 0 and hh > 0
        print("%-4s %5d %6d %9d %5d %8.3f   [%.3f, %.3f]      %s (%d / %d)"
              % (c, cnt["hit"], cnt["clear"], cnt["unjudged"], cnt["na"], rate, lo, hi, both, lh, hh))
        summary["per_class"][c] = {
            "counts": cnt,
            "denominator": denom,
            "rate": rate,
            "wilson95": [lo, hi],
            "halves": {
                "le_1117": {"n": len(lo_half), "hit": lh,
                            "unjudged": sum(1 for r in lo_half if r["value"] == "unjudged")},
                "gt_1117": {"n": len(hi_half), "hit": hh,
                            "unjudged": sum(1 for r in hi_half if r["value"] == "unjudged")},
            },
        }

    print()
    print("secondary endpoint 1 (stability), hit counts per half:")
    for c in pred.CLASSES:
        s = summary["per_class"][c]["halves"]
        print("  %-4s  <=1117 %2d/%2d   >1117 %2d/%2d"
              % (c, s["le_1117"]["hit"], s["le_1117"]["n"], s["gt_1117"]["hit"], s["gt_1117"]["n"]))

    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print()
    print("wrote %s" % OUT_CSV.name)
    print("wrote %s" % OUT_JSON.name)
    print("NOTE: secondary endpoint 2 (accuracy) requires the blind labeller;"
          " the %d reserved blocks are marked in the CSV." % len(blind))
    if bad_domain:
        print("⛔ rc=3：值域闭包失败 ⇒ 上表的 rate/CI **不可用**（分母漏了未识别的值）")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else main())
