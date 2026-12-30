# -*- coding: utf-8 -*-
"""**主判据工具**：两臂在同 96 题上的配对精确 McNemar（预注册 §18.3），一把尺（v2）判两臂。

⛔ 为什么要单独一件：`_r2_d0_rescore_v2_20261027.py` 的配对对象是**单次全文基线**（9/96），
   而且它落到**固定文件名** `_d0_rescore_v2_20261027.json` —— 拿它算 D1 会覆盖 D0 的读数。
   本件不改它，只**并列**（两个都在，可互相复核）。

用法：
  python -X utf8 scripts/_r2_paired_20261028.py \
      --a logs/tmp/_mc4/extract_face_20261027/window_D0_geo120-280-220_20261027.json \
      --b logs/tmp/_mc4/extract_face_20261027/window_D1_geo120-280-220_20261027.json [--write]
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
BASELINE = FACE / "_d0_baseline_96_20261027.json"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def mcnemar_exact_one_sided(b: int, c: int) -> float:
    """H1: b > c。p = P(X ≥ b | n=b+c, p=0.5)。⛔ 不用正态近似。"""
    from math import comb
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, sum(comb(n, k) for k in range(b, n + 1)) / (2 ** n))


def score_arm(path, key, R1, R2, tasks):
    art = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    out, bad = {}, Counter()
    for r in art["per_task"]:
        t = tasks[r["id"]]
        g, doc = t["criteria"]["fields"], R1.doc_of(t["input"])
        ok2, w2 = R2.score_v2(g, {"fields": r.get(key) or {}}, doc)
        out[r["id"]] = bool(ok2)
        for f, why in w2.items():
            if why != "ok":
                bad[f] += 1
    return art, out, bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True, help="对照臂（D0）")
    ap.add_argument("--b", required=True, help="实验臂（D1）")
    ap.add_argument("--key", default="agg", help="比哪一列（agg = OR 口径 / agg_prereg = §10.4）")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--out", default="",
                    help="写到哪（⛔ 不给则用历史固定名；若该文件已存在且**输入不同**，本件拒绝覆盖）")
    a = ap.parse_args()

    R1 = _load("_rv1", REPO / "scripts/_extract_ruler_20261027.py")
    R2 = _load("_rv2", REPO / "scripts/_extract_ruler_v2_20261027.py")
    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()}

    artA, A, badA = score_arm(a.a, a.key, R1, R2, tasks)
    artB, B, badB = score_arm(a.b, a.key, R1, R2, tasks)
    common = sorted(set(A) & set(B))
    n = len(common)
    print("[A] %s\n    %s · %s/%s · %d 题" % (a.a, artA.get("_geometry"), artA.get("_sample"),
                                              artA.get("_seed"), len(A)))
    print("[B] %s\n    %s · %s/%s · %d 题" % (a.b, artB.get("_geometry"), artB.get("_sample"),
                                              artB.get("_seed"), len(B)))
    if len(common) < n or len(A) != len(B):
        print("⚠ 两臂题数不等：A %d · B %d · 共有 %d（⛔ 配对只在共有题上算）" % (len(A), len(B), n))
    if not n:
        print("⛔ 无共有题")
        return 3

    pa = sum(1 for i in common if A[i])
    pb = sum(1 for i in common if B[i])
    b = sum(1 for i in common if B[i] and not A[i])
    c = sum(1 for i in common if A[i] and not B[i])
    p = mcnemar_exact_one_sided(b, c)
    print("\n★ 尺 v2 · 口径 %s（分母 %d）" % (a.key, n))
    print("   A = %d/%d = %.1f%%" % (pa, n, 100.0 * pa / n))
    print("   B = %d/%d = %.1f%%" % (pb, n, 100.0 * pb / n))
    print("   配对：只在 B 过 b=%d · 只在 A 过 c=%d · 双双过 %d · 双双不过 %d"
          % (b, c, sum(1 for i in common if A[i] and B[i]),
             sum(1 for i in common if not A[i] and not B[i])))
    print("   **精确单侧 McNemar（H1: B > A）p = %.4g**   ⚠ b+c=%d 是噪声地板，b−c=%+d 才是效应"
          % (p, b + c, b - c))
    print("   ⚠ 若逐题输出几乎相同（见 `_r2_diff_arms_20261028.py`），p 值没有内容 —— 先看 diff 率。")

    print("\n逐字段未过（v2，分母 %d）：" % n)
    for f in sorted(set(badA) | set(badB)):
        print("   %-14s A %3d · B %3d · 差 %+d" % (f, badA[f], badB[f], badB[f] - badA[f]))

    # 与单次全文基线（9/96）的对照——两臂各算一次，⛔ 不混成一句
    if BASELINE.exists():
        base = json.loads(BASELINE.read_text(encoding="utf-8"))
        bp = base.get("_pass_by_id")
        if bp is None:
            src = json.loads((FACE / "student_extract_RESCORED_v2.json").read_text(encoding="utf-8"))
            bp = {r["id"]: bool(r["pass"]) for r in src["per_task"]}
        print("\n与单次全文基线（%d 题里基线过 %d 题）" % (n, sum(1 for i in common if bp.get(i))))
        for lab, P in (("A", A), ("B", B)):
            bb = sum(1 for i in common if P[i] and not bp.get(i))
            cc = sum(1 for i in common if not P[i] and bp.get(i))
            print("   %s vs 基线：b=%d c=%d 净 %+d · p=%.4g"
                  % (lab, bb, cc, bb - cc, mcnemar_exact_one_sided(bb, cc)))

    if a.write:
        out = pathlib.Path(a.out) if a.out else FACE / ("_paired_A-B_20261028.json")
        # ⭐ 防**跨臂覆盖判决件**：D2 若沿用固定名，会把 D1 的判决证据静默换掉。
        #    同输入重跑 = 幂等，允许；输入不同 ⇒ rc=2，逼调用方给 --out（⛔ 不提供 --force）。
        if out.exists():
            try:
                prev = json.loads(out.read_text(encoding="utf-8"))
            except Exception:
                prev = {}
            if (prev.get("_a"), prev.get("_b"), prev.get("_key")) != (str(a.a), str(a.b), a.key):
                print("⛔ %s 已存在且输入不同：\n   旧 _a=%r\n   旧 _b=%r\n   旧 _key=%r\n"
                      "   ⇒ 拒绝覆盖（那会把上一臂的判决证据静默换掉）。请用 --out 指定新路径。"
                      % (out, prev.get("_a"), prev.get("_b"), prev.get("_key")))
                return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        json.dump({"_what": "配对精确 McNemar（尺 v2）", "_a": str(a.a), "_b": str(a.b), "_key": a.key,
                   "_n": n, "_a_pass": pa, "_b_pass": pb, "_only_b": b, "_only_a": c,
                   "_p_one_sided": p, "_fields_bad_A": dict(badA), "_fields_bad_B": dict(badB),
                   "_per_task": [{"id": i, "A": A[i], "B": B[i]} for i in common]},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("\n[落盘]", out)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
