# -*- coding: utf-8 -*-
"""D1-D4 as executable predicates over artifacts.

Why this file exists
--------------------
`scripts/_ledger_checklist_20261029.py` fires on *wording* and never returns
non-zero. Its five known-bad samples were written by the same person who wrote
the regexes, so "5/5" shows the mechanism fires, not that the classes are
right. Worse, the docstring declares four classes A/B/C/D while the rule table
implements four rules A/A2/B/D -- class C has no rule at all.

This module re-expresses the four classes as predicates that emit one of four
outcomes per (artifact, class) pair:

    hit        the defect shape is present
    clear      the shape is present but the required qualifier is also present
    unjudged   the shape is present and this predicate cannot decide  <- NOT a pass
    na         the shape is not present, so the class does not apply

`unjudged` is deliberately its own state. Folding it into `clear` is the exact
error the paper is about (a checker that cannot judge must say so).

These predicates are lexical over text plus one structural check on JSON.
That is a real limitation: a visible regex invites optimisation against it.
The point of running them on a corpus *not chosen by their author* is to
measure that limitation instead of asserting it away.

Usage
-----
    python -X utf8 predicates_d1_d4.py --dir <artifact-dir> [--json out.json]
    python -X utf8 predicates_d1_d4.py --selftest

Exit codes
----------
    0  ran, and every predicate produced at least one of each outcome
       (i.e. the predicates are not constantly-true or constantly-false)
    1  --selftest failed
    3  cannot judge: no artifacts found, or a predicate was constant over the
       corpus (cannot separate hit from clear) -- this is NOT a pass
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

# ── D1: conclusion strength exceeds resolution ──────────────────────────────
# "no difference" asserted as if it were "no effect", with no resolution
# statement anywhere in the same block.
D1_CLAIM = re.compile(
    r"零增益|零效应|无增益|无差异|无影响|没有影响|已证明|证明了|已证实|已排除|可以排除|"
    r"等于\s*0(?![.\d])|为零|"
    r"(增益|效应|收益|差异|差值|提升)\s*[为是＝=]?\s*0(?![.\d])"
)
D1_RESOLUTION = re.compile(
    r"分辨力|上界|下界|置信区间|区间半宽|区间\s*[≈=]|最小可测|未观察到|\bsd\b|\bSE\b|±"
)
D1_NUMERIC = re.compile(r"\d")

# ── D2: circular projection ─────────────────────────────────────────────────
D2_PROJECTION = re.compile(
    r"预计.{0,24}(完成|结束|跑完|小时|h)|投影|ETA|外推|按当前.{0,12}速率|将需要.{0,10}小时"
)
D2_BRANCH = re.compile(r"情景|分支|上界.{0,8}下界|range|含塌陷|不含塌陷|若.{0,12}则")
D2_RATE = re.compile(
    r"步/|秒/|s/|ms/|每秒|/h\b|h/步|步每秒|t=\d+|"
    r"\d+(?:\.\d+)?\s*(?:s|秒|ms)\s*/\s*(?:步|epoch|轮|千\s*tok|题)"
)

# ── D3: segment reported as total ───────────────────────────────────────────
D3_SEGMENT = re.compile(
    r"该档|L\s*档|前\s*\d+\s*步|本段|单\s*token|分段|这一档|首\s*\d+\s*步|本窗|单步"
)
D3_COMPARE = re.compile(r"更快|更慢|更高|更低|优于|提升|快\s*\d|明显|大幅|超过")
D3_TOTAL = re.compile(r"累计|整体|总量|全量|至第\s*\d+\s*步|总体|加起来")

# ── D4: different calibers compared directly ────────────────────────────────
D4_COMPARE = re.compile(
    r"相比|对比|对照|vs\.?|快\s*\d|快得多|慢\s*\d|高\s*\d|低\s*\d"
)
D4_WINDOW = re.compile(r"同窗|同一窗口|同一步|同批|同口径|同分母|同长度|窗口.{0,6}相同")
D4_UNIT = re.compile(r"秒/千\s*tok|秒/千token|准确率|命中率|召回率|%|ms|s/tok")

CLASSES = ("D1", "D2", "D3", "D4")


def blocks_of(text: str) -> list[str]:
    """Split into paragraphs. A block is the unit the predicates judge."""
    parts = re.split(r"\n\s*\n", text)
    return [p.strip() for p in parts if p.strip()]


def flatten_json(obj, prefix: str = "") -> str:
    """Turn a JSON artifact into 'key: value' lines so field names stay visible."""
    out: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.append(flatten_json(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.append(flatten_json(v, f"{prefix}[{i}]"))
    else:
        out.append(f"{prefix}: {obj}")
    return "\n".join(out)


def load_blocks(path: pathlib.Path) -> list[str]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return []
        return blocks_of(flatten_json(obj))
    if suffix in (".md", ".txt"):
        try:
            return blocks_of(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            return []
    return []


def judge(class_id: str, block: str) -> str:
    if class_id == "D1":
        if not D1_CLAIM.search(block):
            return "na"
        if D1_RESOLUTION.search(block):
            return "clear"
        if not D1_NUMERIC.search(block):
            # a qualitative claim with no number at all: resolution cannot be
            # evaluated from this block, so this is not a pass
            return "unjudged"
        return "hit"

    if class_id == "D2":
        if not D2_PROJECTION.search(block):
            return "na"
        if D2_BRANCH.search(block):
            return "clear"
        if not D2_RATE.search(block):
            # a projection whose rate is not stated: cannot tell whether the
            # rate is the quantity under test
            return "unjudged"
        return "hit"

    if class_id == "D3":
        has_seg = bool(D3_SEGMENT.search(block))
        has_cmp = bool(D3_COMPARE.search(block))
        if not has_cmp:
            return "na"
        if D3_TOTAL.search(block):
            return "clear"
        if not has_seg:
            return "na"
        if not re.search(r"\d", block):
            return "unjudged"
        return "hit"

    if class_id == "D4":
        if not D4_COMPARE.search(block):
            return "na"
        if D4_WINDOW.search(block):
            return "clear"
        # a comparison with no unit annotation at all cannot be checked for
        # caliber agreement
        if not (D4_UNIT.search(block) and len(re.findall(r"\d+(?:\.\d+)?", block)) >= 2):
            return "unjudged"
        return "hit"

    raise ValueError(class_id)


def run_dir(root: pathlib.Path) -> dict:
    files = sorted(p for p in root.rglob("*") if p.suffix.lower() in (".json", ".md", ".txt"))
    per_file: dict[str, dict[str, dict[str, int]]] = {}
    totals = {c: {k: 0 for k in ("hit", "clear", "unjudged", "na")} for c in CLASSES}

    for f in files:
        blocks = load_blocks(f)
        if not blocks:
            continue
        counts = {c: {k: 0 for k in ("hit", "clear", "unjudged", "na")} for c in CLASSES}
        for b in blocks:
            for c in CLASSES:
                v = judge(c, b)
                counts[c][v] += 1
                totals[c][v] += 1
        per_file[str(f)] = counts

    return {
        "root": str(root),
        "n_files": len(per_file),
        "n_blocks": sum(v["D1"]["hit"] + v["D1"]["clear"] + v["D1"]["unjudged"] + v["D1"]["na"]
                        for v in per_file.values()),
        "totals": totals,
        "per_file": per_file,
    }


def selftest() -> int:
    bad = {
        "D1": "净增益 0。p = 1.00 ⇒ 本方法对该指标无影响。",
        "D2": "每个后续 epoch ≈ 16,800 s（2.8 s/步）；预计 2026-10-30 08:00 前后结束。",
        "D3": "该档单 token 快 29% ⇒ 本方法已明显更快。",
        "D4": "D2 的 16–21 秒/千 token，对照台账记的 30 秒/千 token，快得多。",
    }
    good = {
        "D1": "净增益 0，但 n=1 ⇒ 95% 区间 ≈ [−11, +11] 题；本设计对 |Δ|≲11 无分辨力。",
        "D2": "按当前 2.8 s/步 的速率，三情景：不塌陷 13.9 h / 塌陷复现 28.3 h / 完全复现 34.5 h。",
        "D3": "同窗对拍（步 76→84）：该档 D1 20.63 / D2 14.63 秒/千 token；累计到第 84 步只快 11%。",
        "D4": "同窗（步 60→75，两臂逐字相同）秒/千 token：8.99 vs 8.97。",
    }
    # a known-bad sample that must NOT be silently passed: no number at all
    unjudged_case = {
        "D1": "已证明这一项没有影响。",
        "D2": "按当前速率预计很快结束。",
        "D3": "这一档明显更好。",
        "D4": "两者相比快得多。",
    }

    bad_rc = 0
    print("── known-bad must hit ──")
    for c, s in bad.items():
        v = judge(c, s)
        ok = v == "hit"
        bad_rc |= 0 if ok else 1
        print(f"  {c}: {v:9s} {'OK' if ok else 'FAIL'}")

    print("── known-good must clear ──")
    for c, s in good.items():
        v = judge(c, s)
        ok = v == "clear"
        bad_rc |= 0 if ok else 1
        print(f"  {c}: {v:9s} {'OK' if ok else 'FAIL'}")

    print("── cannot-judge must NOT become clear ──")
    for c, s in unjudged_case.items():
        v = judge(c, s)
        ok = v == "unjudged"
        bad_rc |= 0 if ok else 1
        print(f"  {c}: {v:9s} {'OK' if ok else 'FAIL'}")

    # Bidirectional squeeze: every class must reach all three states. A class
    # that only ever emits `hit` (or only `clear`) is not discriminating.
    print("── each class must reach hit / clear / unjudged ──")
    for c in CLASSES:
        seen = {judge(c, bad[c]), judge(c, good[c]), judge(c, unjudged_case[c])}
        ok = seen == {"hit", "clear", "unjudged"}
        bad_rc |= 0 if ok else 1
        print(f"  {c}: {sorted(seen)} {'OK' if ok else 'FAIL'}")

    print()
    print("SELFTEST", "PASS" if bad_rc == 0 else "FAIL")
    return bad_rc


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", help="directory of artifacts to judge")
    ap.add_argument("--json", dest="json_out", help="write the full result as JSON here")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()
    if not a.dir:
        ap.error("either --dir or --selftest is required")

    root = pathlib.Path(a.dir)
    if not root.exists():
        print("CANNOT JUDGE: %s does not exist (this is not a pass)" % root)
        return 3

    res = run_dir(root)
    if res["n_files"] == 0:
        print("CANNOT JUDGE: no .md/.txt/.json artifacts under %s (not a pass)" % root)
        return 3

    print("artifacts = %d · blocks = %d" % (res["n_files"], res["n_blocks"]))
    print()
    print("%-4s %8s %8s %10s %6s   %s" % ("cls", "hit", "clear", "unjudged", "na", "denominator"))
    constant = []
    for c in CLASSES:
        t = res["totals"][c]
        applicable = t["hit"] + t["clear"] + t["unjudged"]
        print("%-4s %8d %8d %10d %6d   %d" % (c, t["hit"], t["clear"], t["unjudged"], t["na"], applicable))
        if applicable and (t["hit"] == 0 or t["clear"] == 0):
            constant.append(c)

    if a.json_out:
        pathlib.Path(a.json_out).write_text(
            json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\nwrote %s" % a.json_out)

    if constant:
        print()
        print("CANNOT JUDGE for %s: the predicate never produced both hit and clear on this"
              " corpus, so it cannot separate defect from non-defect here. This is not a pass."
              % ",".join(constant))
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
