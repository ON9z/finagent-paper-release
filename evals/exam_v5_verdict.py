# -*- coding: utf-8 -*-
"""MC-4 考试 **v5** 判决器 —— 严格按 `docs/mc4-exam-v5-design-20261019.md` §4 的预注册。

判决单位 = **构念**（14 个 `sub_axis`），⛔ 不是题。场次 A/B/C 是同一构念的三档难度，
⛔ 不独立 ⇒ 一律先族内聚合，再做跨族检验。

预注册（写死在 §4，⛔ 跑完不改）：
  · 准入：一族 `admissible` ⇔ 教师在该族**非满分**（k < n）。
  · VOID：`admissible < 8/14`  或  教师全卷准确率 **> 0.99**。
  · 主判决：对 14 个 Δ_c 做单样本双侧 t 检验，α = 0.05；cluster bootstrap 10,000，seed 20261019。
  · 三值：WIN / TIE / LOSS，⛔ 没有「微胜」。

用法：
  python -X utf8 evals/exam_v5_verdict.py --teacher <t.json> --student <s.json>
  python -X utf8 evals/exam_v5_verdict.py --selftest          # 只用合成数据验证判据会红/会绿
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import random
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
EXAM = ROOT / "evals" / "frozen" / "mc4_exam_v5"

ALPHA = 0.05
SEED = 20261019
N_BOOT = 10000
MIN_ADMISSIBLE = 8          # /14
TEACHER_CAP = 0.99


# ─────────────────────────────────────────── t 分布（无 scipy：正则化不完全 beta）
def _betacf(a: float, b: float, x: float) -> float:
    MAXIT, EPS, FPMIN = 200, 3e-12, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    d = FPMIN if abs(d) < FPMIN else d
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = FPMIN if abs(d) < FPMIN else d
        c = 1.0 + aa / c
        c = FPMIN if abs(c) < FPMIN else c
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = FPMIN if abs(d) < FPMIN else d
        c = 1.0 + aa / c
        c = FPMIN if abs(c) < FPMIN else c
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1.0) < EPS:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    """正则化不完全 beta I_x(a,b)。"""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lb = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
          + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return math.exp(lb) * _betacf(a, b, x) / a
    return 1 - math.exp(lb) * _betacf(b, a, 1 - x) / b


def t_two_sided_p(t: float, df: int) -> float:
    x = df / (df + t * t)
    return betainc(df / 2.0, 0.5, x)


# ─────────────────────────────────────────── 核心
def load(p: str) -> dict:
    d = json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    return {r["id"]: r for r in d["recs"]}


def per_construct(teacher: dict, student: dict) -> list:
    fams = sorted({r["sub_axis"] for r in teacher.values()})
    out = []
    for f in fams:
        ids = [i for i, r in teacher.items() if r["sub_axis"] == f and i in student]
        if not ids:
            continue
        t = [1 if teacher[i]["ok"] else 0 for i in ids]
        s = [1 if student[i]["ok"] else 0 for i in ids]
        d = statistics.fmean(a - b for a, b in zip(s, t))
        out.append({"sub_axis": f, "n": len(ids),
                    "teacher": sum(t) / len(t), "student": sum(s) / len(s),
                    "delta": d, "admissible": sum(t) < len(t)})
    return out


def bootstrap_ci(deltas: list, n_boot: int = N_BOOT, seed: int = SEED) -> tuple:
    rnd = random.Random(seed)
    k = len(deltas)
    ms = []
    for _ in range(n_boot):
        ms.append(statistics.fmean(rnd.choices(deltas, k=k)))
    ms.sort()
    return ms[int(0.025 * n_boot)], ms[int(0.975 * n_boot) - 1]


def decide(rows: list) -> dict:
    """输入 `per_construct` 的输出，返回判决。⛔ 所有阈值都来自预注册常量。"""
    adm = [r for r in rows if r["admissible"]]
    n_all = len(rows)
    t_acc = (sum(r["teacher"] * r["n"] for r in rows) / sum(r["n"] for r in rows)) if rows else 0
    out = {"units": n_all, "admissible": len(adm), "teacher_acc": t_acc, "void": None,
           "verdict": None, "mean_delta": None, "t": None, "p": None, "ci": None}
    if n_all == 0:
        out["void"] = "无可用构念"
        return out
    if t_acc > TEACHER_CAP:
        out["void"] = "教师准确率 %.4f > %.2f（v4 死因：没有可赢的空间）" % (t_acc, TEACHER_CAP)
    if len(adm) < MIN_ADMISSIBLE:
        out["void"] = (out["void"] or "") + " 准入 %d/%d < %d" % (len(adm), n_all, MIN_ADMISSIBLE)
    if out["void"]:
        out["void"] = out["void"].strip()
        out["verdict"] = "VOID"
        return out
    d = [r["delta"] for r in rows]
    m = statistics.fmean(d)
    sd = statistics.stdev(d) if len(d) > 1 else 0.0
    t = m / (sd / math.sqrt(len(d))) if sd > 0 else (math.inf if m else 0.0)
    p = t_two_sided_p(abs(t), len(d) - 1) if math.isfinite(t) else 0.0
    out.update({"mean_delta": m, "t": t, "p": p, "ci": bootstrap_ci(d)})
    if p < ALPHA:
        out["verdict"] = "WIN" if m > 0 else "LOSS"
    else:
        out["verdict"] = "TIE"
    return out


# ─────────────────────────────────────────── 自检（正负样本各一份）
def selftest() -> int:
    def mk(teacher_acc, student_acc_by_fam, n=36, fams=14):
        rows = []
        for k in range(fams):
            ta = teacher_acc[k] if isinstance(teacher_acc, list) else teacher_acc
            sa = student_acc_by_fam[k] if isinstance(student_acc_by_fam, list) else student_acc_by_fam
            rows.append({"sub_axis": "F%02d" % k, "n": n, "teacher": ta, "student": sa,
                         "delta": sa - ta, "admissible": ta < 1.0})
        return rows

    ok = True

    def chk(name, got, want):
        nonlocal ok
        good = (got["verdict"] == want) if isinstance(want, str) else want(got)
        print("  %-34s verdict=%-5s %s" % (name, got["verdict"], "✓" if good else "⛔"))
        ok = ok and good

    chk("教师满分 ⇒ VOID", decide(mk(1.0, 1.0)), "VOID")
    chk("准入 3/14 ⇒ VOID", decide(mk([0.9] * 3 + [1.0] * 11, 0.9)), "VOID")
    chk("学生全面略高 ⇒ WIN", decide(mk([0.85] * 14, [0.95] * 14)), "WIN")
    chk("学生全面略低 ⇒ LOSS", decide(mk([0.90] * 14, [0.80] * 14)), "LOSS")
    chk("完全同分 ⇒ TIE", decide(mk([0.85] * 14, [0.85] * 14)), "TIE")
    chk("学生高但方差不显著 ⇒ TIE",
        decide(mk([0.85] * 14, [0.99, 0.71] * 7)), "TIE")
    print("自检：%s" % ("全绿" if ok else "⛔ 有红"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--teacher", default=None)
    ap.add_argument("--student", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.teacher and a.student):
        ap.error("需要 --teacher 与 --student（或用 --selftest）")
    t, s = load(a.teacher), load(a.student)
    rows = per_construct(t, s)
    print("\n构念        n    教师     学生     Δ")
    for r in rows:
        print("  %-13s %3d  %.3f   %.3f  %+.3f  %s"
              % (r["sub_axis"], r["n"], r["teacher"], r["student"], r["delta"],
                 "" if r["admissible"] else "(教师满分·不可判)"))
    res = decide(rows)
    print("\n准入 %d/%d · 教师全卷 %.4f" % (res["admissible"], res["units"], res["teacher_acc"]))
    if res["verdict"] == "VOID":
        print("⛔ VOID：%s" % res["void"])
    else:
        lo, hi = res["ci"]
        print("平均 Δ = %+.4f  t(%d) = %.3f  p = %.4f  95%%CI [%+.4f, %+.4f]"
              % (res["mean_delta"], res["units"] - 1, res["t"], res["p"], lo, hi))
        print("判决：**%s**" % res["verdict"])
    # 附表：按场次（⛔ 不作判决）
    print("\n附表（按场次，⛔ 不作判决依据）")
    for pair in ("A", "B", "C"):
        ids = [i for i in t if i in s and t[i].get("pair") == pair]
        if ids:
            print("  %s: n=%3d 教师 %.3f  学生 %.3f" % (
                pair, len(ids),
                sum(1 for i in ids if t[i]["ok"]) / len(ids),
                sum(1 for i in ids if s[i]["ok"]) / len(ids)))
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(
            {"per_construct": rows, "result": res}, ensure_ascii=False, indent=1), encoding="utf-8")
        print("落盘 %s" % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
