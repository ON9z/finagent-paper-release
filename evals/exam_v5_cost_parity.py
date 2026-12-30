# -*- coding: utf-8 -*-
"""v5 **成本对齐口径**（pre-data 预注册）—— 学生 1 次调用 vs 教师 **单票**。

═══ 它是什么 / ⛔ 不是什么 ═══
`docs/mc4-exam-v5-design-20261019.md` §9 的主判决是 **VOID**（教师 0.9980 > 0.99、
准入 1/14 < 8），而且是**教师列**决定的，与学生无关。
本脚本**不是**对主判决的重解释 —— 它是一条**新口径**，在**学生侧一笔数据都没有时**
（2026-10-19 04:3x，GPU 被四臂链占满、学生 eval 未启动）就写死，见设计件 §11。

⭐ 为什么要这条：教师的三票多数把 98.68% 抬到 99.80%（v5 全量实测）。
   三票 = 3 倍成本。所以「同等成本下学生是否不输」是一个**独立于主判决**的问题。

═══ 口径（写死，⛔ 跑完不许改）═══
· 单位 = 构念（14 个）。
· 学生 = 1 次调用（贪心，`max_new=8192`）。
· 教师 = **单票**；因每题有 3 票，取该题 `mean(ok_votes)` 作为「教师单次调用正确率的期望」
  —— 这是**对方差降噪**，⛔ 不是给它加票（参考量是 3 次单调用的均值，不是多数票）。
· `Δ'_c = mean_i( ok_student_i − teacher_vote_mean_i )`，i ∈ 该构念的题。
· 单样本双侧 t，α = 0.05，n = 14 ⇒ WIN / TIE / LOSS（三值，⛔ 无「微胜」）。
· **⛔ 不设准入**：本口径的意义正是在教师 <100% 时看差；设准入会把它退回 VOID。
· 主判决仍以 `exam_v5_verdict.py` 为准，本口径只能**并列**报告。

═══ 措辞纪律 ═══
学生 ≥ 99.80% ⇒ 只能说「**一次调用打平三次调用**」= **成本上**的打平/超越，
⛔ **不许**写成「能力上超越教师」。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import statistics
import sys
from pathlib import Path

_V = Path(__file__).with_name("exam_v5_verdict.py")
_spec = importlib.util.spec_from_file_location("_v5verd", _V)
_v = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_v)          # 复用**同一个** t 检验与 bootstrap（⛔ 不另写一把尺）

ALPHA = _v.ALPHA


def load_json(p: str) -> dict:
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    return {r["id"]: r for r in d["recs"]}


def rows_by_construct(teacher: dict, student: dict) -> list:
    """教师参考量 = 单票期望（三票均值）；学生 = 单次调用。"""
    by: dict[str, list] = {}
    missing = 0
    for i, t in teacher.items():
        if i not in student:
            missing += 1
            continue
        votes = t.get("ok_votes") or []
        if not votes:
            continue
        tv = sum(1 for x in votes if x) / len(votes)
        if "ok" not in student[i]:          # ⛔ 缺字段不许静默算成「错」
            raise KeyError("学生件 %s 缺 `ok` 字段（⛔ 不当 0 处理）" % i)
        sv = 1.0 if student[i]["ok"] else 0.0
        by.setdefault(t["sub_axis"], []).append((sv, tv))
    if missing:
        print("⚠ 学生缺 %d 条（构念统计只用两侧都有的题）" % missing)
    out = []
    for fam in sorted(by):
        pairs = by[fam]
        s = statistics.fmean(p[0] for p in pairs)
        tt = statistics.fmean(p[1] for p in pairs)
        out.append({"sub_axis": fam, "n": len(pairs), "teacher": tt, "student": s,
                    "delta": s - tt})
    return out


def decide(rows: list) -> dict:
    d = [r["delta"] for r in rows]
    m = statistics.fmean(d)
    sd = statistics.stdev(d) if len(d) > 1 else 0.0
    t = m / (sd / math.sqrt(len(d))) if sd > 0 else (math.inf if m else 0.0)
    p = _v.t_two_sided_p(abs(t), len(d) - 1) if math.isfinite(t) else 0.0
    lo, hi = _v.bootstrap_ci(d)
    verdict = ("WIN" if m > 0 else "LOSS") if p < ALPHA else "TIE"
    return {"units": len(d), "mean_delta": m, "t": t, "p": p, "ci": (lo, hi),
            "verdict": verdict}


def selftest() -> int:
    """四个已知样本，两个方向都要能翻（准则 10）。"""
    def mk(student_acc, teacher_votes, n=36, fams=14):
        t, s = {}, {}
        for k in range(fams):
            for i in range(n):
                rid = "F%02d_%03d" % (k, i)
                sa = student_acc[k] if isinstance(student_acc, list) else student_acc
                tv = teacher_votes[k] if isinstance(teacher_votes, list) else teacher_votes
                assert 0 <= sa <= 1 and 0 <= tv <= 1
                s[rid] = {"ok": i < round(sa * n), "sub_axis": "F%02d" % k}
                # 三票近似：让票均值 = tv
                k_yes = round(tv * 3)
                t[rid] = {"ok_votes": [True] * k_yes + [False] * (3 - k_yes),
                          "sub_axis": "F%02d" % k}
        return rows_by_construct(t, s)

    ok = True
    # ⚠ 教师单票只有 3 档（0/1/2/3 票）⇒ 合成样本必须取分母 3 的精确档位，
    #    否则「0.85」会被取整成 2/3、自检红的是**量具**而不是判决逻辑。
    for name, rows, want in [
        ("学生 1.0 vs 教师 2/3 ⇒ WIN", mk(1.0, 2 / 3), "WIN"),
        ("学生 1/3 vs 教师 2/3 ⇒ LOSS", mk(1 / 3, 2 / 3), "LOSS"),
        ("完全同分 ⇒ TIE", mk(2 / 3, 2 / 3), "TIE"),
        ("学生高低各半 ⇒ TIE", mk([1.0, 1 / 3] * 7, 2 / 3), "TIE"),
    ]:
        got = decide(rows)["verdict"]
        good = got == want
        print("  %-34s verdict=%-5s %s" % (name, got, "✓" if good else "⛔"))
        ok = ok and good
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
    t, s = load_json(a.teacher), load_json(a.student)
    rows = rows_by_construct(t, s)
    print("\n构念            n    教师单票期望   学生1次     Δ'")
    for r in rows:
        print("  %-15s %3d   %.4f        %.4f   %+.4f"
              % (r["sub_axis"], r["n"], r["teacher"], r["student"], r["delta"]))
    res = decide(rows)
    lo, hi = res["ci"]
    print("\n平均 Δ' = %+.4f  t(%d) = %.3f  p = %.4f  95%%CI [%+.4f, %+.4f]"
          % (res["mean_delta"], res["units"] - 1, res["t"], res["p"], lo, hi))
    print("成本对齐口径判决：**%s**   （⚠ 主判决以 exam_v5_verdict.py 为准，本口径只并列报告）"
          % res["verdict"])
    if a.out:
        Path(a.out).write_text(json.dumps({"rows": rows, "result": {
            "mean_delta": res["mean_delta"], "t": res["t"], "p": res["p"],
            "ci": list(res["ci"]), "verdict": res["verdict"]},
            "caliber": "student@1 vs teacher single-vote mean"}, ensure_ascii=False, indent=1),
            encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
