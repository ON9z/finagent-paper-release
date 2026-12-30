# -*- coding: utf-8 -*-
"""计算电池：老师（i问财，同证据）vs 学生管线（quote v2 + 代码算子）。

- 逐题按 question 文本配对；
- 老师 ok = 0.5% 容差；ok_ulp = 再加「1 个末位（0.011）」宽容档（单列，不混入主判）；
- McNemar（精确二项）检验「老师错学生对 / 老师对学生错」。
"""
from __future__ import annotations

import json
import math
import pathlib
import re

TMP = pathlib.Path("logs/tmp/_mc4")


def load(p):
    f = TMP / p
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []


def nums(ans):
    out = []
    for x in re.findall(r"-?\d+(?:\.\d+)?", ans or ""):
        if re.fullmatch(r"\d{6}", x):
            continue
        try:
            out.append(float(x))
        except Exception:
            pass
    return out


def ok_within(ans, gold, tol_abs=0.0):
    if gold is None:
        return False
    try:
        g = float(gold)
    except Exception:
        return False
    tol = max(tol_abs, 0.005 * abs(g))
    return any(abs(v - g) <= tol for v in nums(ans))


def binom_two_sided(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    # P(X<=k) + P(X>=n-k) under p=0.5
    def pmf(i):
        return math.comb(n, i) * 0.5 ** n
    return min(1.0, 2 * sum(pmf(i) for i in range(k + 1)))


def main() -> None:
    teacher = {r["question"]: r for r in load("_calc_battery_teacher.jsonl")}
    items = {}
    for t in load("_quote_eval_tasks_v2.jsonl"):
        items[t["_item"]["id"]] = t["_item"]
    stud = {items[r["id"]]["question"]: r for r in load("_quote_eval_adapter_v2.jsonl") if r["id"] in items}
    pairs = []
    for q, t in teacher.items():
        if q not in stud:
            continue
        s = stud[q]["arms"]["open"]
        tok = ok_within(t.get("answer", ""), t["gold"])
        tok_ulp = ok_within(t.get("answer", ""), t["gold"], 0.011)
        pairs.append({"kind": t["kind"], "gold": t["gold"], "teacher": tok,
                      "teacher_ulp": tok_ulp, "student": bool(s.get("final")),
                      "s_spans": s.get("spans"), "s_op": s.get("op")})
    n = len(pairs)
    print("pairs", n)
    for k in ("ret20", "vol20", "pe_premium", "peg", "dupont_turn"):
        sub = [p for p in pairs if p["kind"] == k]
        if sub:
            print(f"{k:12s} n {len(sub):2d} teacher {sum(p['teacher'] for p in sub)/len(sub):.3f} "
                  f"(ulp {sum(p['teacher_ulp'] for p in sub)/len(sub):.3f}) "
                  f"student {sum(p['student'] for p in sub)/len(sub):.3f}")
    tw = sum(1 for p in pairs if not p["teacher"] and p["student"])
    ts = sum(1 for p in pairs if p["teacher"] and not p["student"])
    print("teacher overall", round(sum(p["teacher"] for p in pairs) / n, 3),
          "ulp", round(sum(p["teacher_ulp"] for p in pairs) / n, 3),
          "student", round(sum(p["student"] for p in pairs) / n, 3))
    print(f"discordant: teacher_wrong_student_right={tw} teacher_right_student_wrong={ts} "
          f"mcnemar_p={binom_two_sided(tw, ts):.4f}")


if __name__ == "__main__":
    raise SystemExit(main())
