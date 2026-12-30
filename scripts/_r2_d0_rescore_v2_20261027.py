# -*- coding: utf-8 -*-
"""D0 的**离线重判**：把落盘件按 **尺 v2**（与基线同一把）重判，并做**配对精确 McNemar**。

⛔ 为什么必须离线重判：`_r2_window_student_20261027.py` 里 `R` 加载的是 `_extract_ruler_20261027.py::score`
（**v1**），而基线 `student_extract_RESCORED_v2.json` 是 `score_v2`（严格叠加层，只会把绿变红）。
⇒ 直接比 = 两把尺比大小（预注册 §17）。

本件**不重跑模型**，只读 `per_task[i].agg` / `.agg_prereg`，金标走 `tasks_extract_20261027.jsonl`。

用法：
  python -X utf8 scripts/_r2_d0_rescore_v2_20261027.py \
      --artifact logs/tmp/_mc4/extract_face_20261027/window_D0_geo120-280-220_20261027.json \
      [--baseline logs/tmp/_mc4/extract_face_20261027/_d0_baseline_96_20261027.json] [--write]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys
from collections import Counter

REPO = pathlib.Path(__file__).resolve().parents[1]
FACE = REPO / "logs/tmp/_mc4/extract_face_20261027"
TASKS = FACE / "tasks_extract_20261027.jsonl"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def mcnemar_exact_one_sided(b: int, c: int) -> float:
    """精确单侧 p（H1：b > c）= P(X ≥ b | n=b+c, p=0.5)。⛔ 不用正态近似（n 小）。"""
    from math import comb
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(comb(n, k) for k in range(b, n + 1)) / (2 ** n)
    return min(1.0, tail)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact", required=True)
    ap.add_argument("--baseline", default=str(FACE / "_d0_baseline_96_20261027.json"))
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    R1 = _load("_ruler_v1", REPO / "scripts/_extract_ruler_20261027.py")
    R2 = _load("_ruler_v2", REPO / "scripts/_extract_ruler_v2_20261027.py")

    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()}
    art = json.loads(pathlib.Path(a.artifact).read_text(encoding="utf-8"))
    per = art["per_task"]
    print("[输入] %s" % a.artifact)
    print("       几何 %s · 抽样 %s/%s · 已齐全 %d 题 · 未齐全 %d"
          % (art.get("_geometry"), art.get("_sample"), art.get("_seed"),
             art.get("_n_tasks_scored"), art.get("_n_incomplete")))
    print("       它自己记的尺：%s" % art.get("_scorer"))

    rows, bad_v1, bad_v2 = [], Counter(), Counter()
    for r in per:
        t = tasks[r["id"]]
        g, doc = t["criteria"]["fields"], R1.doc_of(t["input"])
        o1a, w1a = R1.score(g, {"fields": r["agg"]}, doc)
        o2a, w2a = R2.score_v2(g, {"fields": r["agg"]}, doc)
        # ⚠ 在跑那一进程加载的是**加 dual-variant 之前**的代码 ⇒ 它的落盘件没有 `agg_prereg`
        #   （要那一列必须等它跑完后 `--agg-only` 重算；⛔ 不在这里替它编一个）
        if isinstance(r.get("agg_prereg"), dict):
            o1p, _ = R1.score(g, {"fields": r["agg_prereg"]}, doc)
            o2p, _ = R2.score_v2(g, {"fields": r["agg_prereg"]}, doc)
        else:
            o1p = o2p = None
        for f, why in w2a.items():
            if why != "ok":
                bad_v2[f] += 1
        for f, why in w1a.items():
            if why != "ok":
                bad_v1[f] += 1
        rows.append({"id": r["id"], "pass_v1_or": o1a, "pass_v2_or": o2a,
                     "pass_v1_prereg": o1p, "pass_v2_prereg": o2p,
                     "artifact_pass": r.get("pass"),
                     "artifact_pass_prereg": r.get("pass_prereg")})

    n = len(rows)
    s = lambda k: sum(1 for x in rows if x[k])
    has_pre = any(x["pass_v2_prereg"] is not None for x in rows)
    print()
    print("★ D0 · 同 %d 题（OR 口径 / §10.4 众数口径），**两把尺各算一次**" % n)
    print("   OR  :  v1 %d/%d = %.1f%%   ·   **v2 %d/%d = %.1f%%**"
          % (s("pass_v1_or"), n, 100.0 * s("pass_v1_or") / max(1, n),
             s("pass_v2_or"), n, 100.0 * s("pass_v2_or") / max(1, n)))
    if has_pre:
        print("   众数:  v1 %d/%d   ·   v2 %d/%d"
              % (s("pass_v1_prereg"), n, s("pass_v2_prereg"), n))
    else:
        print("   众数:  ⛔ 该件没有 `agg_prereg`（在跑进程加载的是 dual-variant 之前的代码）"
              " ⇒ 跑完先 `--agg-only` 重算，⛔ 不自造")
    mism = [x["id"] for x in rows if x["artifact_pass"] != x["pass_v1_or"]]
    print("   ⚠ 落盘 `pass` 与我现在复算的 v1 **不一致 %d 条**%s"
          % (len(mism), ("：" + ", ".join(mism[:5])) if mism else "（尺同一份 ⇒ 应为 0；≠0 即尺已漂）"))

    print("\n逐字段未过（v2，OR 口径，分母 %d）：" % n)
    for f, c in bad_v2.most_common():
        print("   %-12s %3d" % (f, c))

    # ── 与基线配对 ──
    base = json.loads(pathlib.Path(a.baseline).read_text(encoding="utf-8"))
    id_pass = base.get("_pass_by_id")
    if id_pass:
        bpass = {k: bool(v) for k, v in id_pass.items()}
    else:
        # 基线件只存了聚合数 ⇒ 用它的源件取逐题
        src = json.loads((FACE / "student_extract_RESCORED_v2.json").read_text(encoding="utf-8"))
        bpass = {r["id"]: bool(r["pass"]) for r in src["per_task"]}
    miss = [x["id"] for x in rows if x["id"] not in bpass]
    if miss:
        print("\n⛔ 基线缺 %d 条 id ⇒ 不做配对" % len(miss))
        return 3
    b = sum(1 for x in rows if x["pass_v2_or"] and not bpass[x["id"]])
    c = sum(1 for x in rows if not x["pass_v2_or"] and bpass[x["id"]])
    base_n = sum(1 for x in rows if bpass[x["id"]])
    print("\n配对（OR 口径 · v2）：D0 %d 过 · 基线 %d 过（同一批 %d 题）"
          % (s("pass_v2_or"), base_n, n))
    print("   只在 D0 过 b=%d · 只在基线过 c=%d · 双双过 %d · 双双不过 %d"
          % (b, c, sum(1 for x in rows if x["pass_v2_or"] and bpass[x["id"]]),
             sum(1 for x in rows if not x["pass_v2_or"] and not bpass[x["id"]])))
    p = mcnemar_exact_one_sided(b, c)
    print("   精确单侧 McNemar（H1: D0 > 基线）：p = %.4g   ⚠ 翻转总数 b+c = %d 只是噪声地板，b−c = %d 才是效应"
          % (p, b + c, b - c))

    if a.write:
        out = FACE / "_d0_rescore_v2_20261027.json"
        json.dump({"_what": "D0 离线重判（尺 v2 = 与基线同尺）",
                   "_artifact": str(a.artifact), "_scorer": "score_v2",
                   "_n": n, "_pass_v1_or": s("pass_v1_or"), "_pass_v2_or": s("pass_v2_or"),
                   "_pass_v1_prereg": s("pass_v1_prereg"), "_pass_v2_prereg": s("pass_v2_prereg"),
                   "_baseline_n_pass": base_n, "_b": b, "_c": c, "_p_one_sided": p,
                   "_fields_bad_v2": dict(bad_v2), "per_task": rows},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("[落盘]", out)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
