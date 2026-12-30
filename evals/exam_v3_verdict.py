# -*- coding: utf-8 -*-
"""MC-4 exam v3 判决器 —— **只实现** `docs/mc4-exam-v3-prereg-20261019.md` §4。

主判决 = **session 级符号检验**（样本单位是构念面，不是题、不是 seed）：
  k = 学生准确率更高的 session 数 · m = 更低的 session 数
  双侧精确二项 p = 2·P(X ≥ max(k,m) | n=k+m, ½)
  WIN  ⇐ k≥5 且 p<0.05（n=6 时只有 k=6 能过：2/64=0.031）
  LOSS ⇐ m≥5 且 p<0.05
  TIE  ⇐ 其余（含 5/6）
  VOID ⇐ 合格 session < 4

校准（预注册 §3）：老师每个 session 的准确率须在 [0.35, 0.85]；区间外**不进判决**。

⛔ 合并 McNemar 只报不判（同 session 内同模板 ⇒ 合并按独立处理是反保守的）。
⛔ S7 是对照，不进主判决。
⛔ 本脚本**不改**任何输入文件。
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
EXAM = REPO / "evals" / "frozen" / "mc4_exam_v3"

SESSIONS = ("S1_industry", "S2_factor", "S3_event", "S4_boundary",
            "S5_compose", "S6_timeq", "S7_format")
ABILITY = SESSIONS[:-1]
LO, HI = 0.35, 0.85


def load_jsonl(p):
    out = []
    for ln, raw in enumerate(p.read_bytes().splitlines(), 1):
        if not raw.strip():
            continue
        try:
            out.append(json.loads(raw.decode("utf-8")))
        except Exception as e:
            raise SystemExit("⛔ %s:%d %s" % (p, ln, e))
    return out


def binom_two_sided(k, m):
    n = k + m
    if n == 0:
        return 1.0
    hi = max(k, m)
    tail = sum(math.comb(n, i) for i in range(hi, n + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def mcnemar_exact(b, c):
    """b = 只有老师对 · c = 只有学生对。返回双侧精确 p。"""
    n = b + c
    if n == 0:
        return 1.0
    hi = max(b, c)
    tail = sum(math.comb(n, i) for i in range(hi, n + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def pick_recs(obj, arm=None):
    """接受三种形状：{recs:[...]} / {detailed:{arm:[...]}} / 裸 list。"""
    if isinstance(obj, list):
        return obj
    if "recs" in obj:
        return obj["recs"]
    if "detailed" in obj:
        d = obj["detailed"]
        if arm is None:
            if len(d) != 1:
                raise SystemExit("⛔ detailed 有 %d 条臂，必须 --arm 指定：%s"
                                 % (len(d), sorted(d)))
            arm = next(iter(d))
        if arm not in d:
            raise SystemExit("⛔ arm=%s 不在 %s" % (arm, sorted(d)))
        return d[arm]
    raise SystemExit("⛔ 认不出 records 形状：%s" % sorted(obj)[:8])


def index(recs, who):
    out = {}
    for r in recs:
        rid = r.get("id")
        if rid is None:
            raise SystemExit("⛔ %s 有一条没有 id" % who)
        if rid in out:
            raise SystemExit("⛔ %s 的 id 重复：%s" % (who, rid))
        if "ok" not in r:
            raise SystemExit("⛔ %s 的 %s 没有 ok 字段" % (who, rid))
        out[rid] = bool(r["ok"])
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(EXAM))
    ap.add_argument("--teacher", default=None)
    ap.add_argument("--student", required=True)
    ap.add_argument("--arm", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    d = pathlib.Path(args.dir)
    rows = load_jsonl(d / "tasks.jsonl")
    tpath = pathlib.Path(args.teacher) if args.teacher else (d / "deepseek-flash_teacher.json")
    teacher = index(pick_recs(json.loads(tpath.read_text(encoding="utf-8"))), "teacher")
    student = index(pick_recs(json.loads(pathlib.Path(args.student).read_text(encoding="utf-8")),
                              args.arm), "student")

    missing_t = [r["id"] for r in rows if r["id"] not in teacher]
    missing_s = [r["id"] for r in rows if r["id"] not in student]
    if missing_t or missing_s:
        raise SystemExit("⛔ 缺记录 teacher=%d student=%d（⛔ 不许当成错题静默计 0）"
                         % (len(missing_t), len(missing_s)))

    per = {}
    for r in rows:
        s = r["sub_axis"]
        a = per.setdefault(s, {"n": 0, "t": 0, "s": 0, "only_t": 0, "only_s": 0,
                               "easy": [0, 0, 0, 0], "medium": [0, 0, 0, 0], "hard": [0, 0, 0, 0]})
        to, so = teacher[r["id"]], student[r["id"]]
        a["n"] += 1
        a["t"] += to
        a["s"] += so
        a["only_t"] += (to and not so)
        a["only_s"] += (so and not to)
        k = r.get("difficulty")
        if k in a:
            a[k][0] += 1
            a[k][1] += to
            a[k][2] += so
            a[k][3] += 1

    print("teacher = %s" % tpath)
    print("student = %s%s" % (args.student, (" [arm=%s]" % args.arm) if args.arm else ""))
    print("\n%-14s %5s %7s %7s %8s %8s %7s %9s" %
          ("session", "n", "teacher", "student", "Δ", "only_t", "only_s", "McNemar p"))
    valid, k_win, m_loss, ties = [], 0, 0, 0
    for s in SESSIONS:
        a = per[s]
        ta, sa = a["t"] / a["n"], a["s"] / a["n"]
        mp = mcnemar_exact(a["only_t"], a["only_s"])
        flag = ""
        if s in ABILITY:
            if LO <= ta <= HI:
                valid.append(s)
                if sa > ta:
                    k_win += 1
                elif sa < ta:
                    m_loss += 1
                else:
                    ties += 1
            else:
                flag = "  ⛔校准外(%.2f)" % ta
        else:
            flag = "  （对照，不进判决）"
        print("%-14s %5d %7.3f %7.3f %+8.3f %8d %8d %9.2e%s"
              % (s, a["n"], ta, sa, sa - ta, a["only_t"], a["only_s"], mp, flag))

    n_valid = len(valid)
    print("\n合格 session（老师 %.2f–%.2f）：%d 个 %s" % (LO, HI, n_valid, valid))
    if n_valid < len(ABILITY):
        print("  被排除：%s" % [s for s in ABILITY if s not in valid])

    if n_valid < 4:
        verdict, p = "VOID", float("nan")
    else:
        p = binom_two_sided(k_win, m_loss)
        if k_win >= 5 and p < 0.05:
            verdict = "WIN"
        elif m_loss >= 5 and p < 0.05:
            verdict = "LOSS"
        else:
            verdict = "TIE"

    # 合并 McNemar：只报不判
    ob = sum(per[s]["only_t"] for s in valid)
    oc = sum(per[s]["only_s"] for s in valid)
    pooled = mcnemar_exact(ob, oc)

    print("\n符号检验：k(学生更高)=%d  m(更低)=%d  ties=%d  p=%.4g" % (k_win, m_loss, ties, p))
    print("合并 McNemar（仅报告，不进判决）：only_t=%d only_s=%d p=%.3e" % (ob, oc, pooled))
    print("\n══ 判决：%s ══" % verdict)
    if verdict == "VOID":
        print("（合格 session < 4 ⇒ 尺子没造好，⛔ 不是「学生不行」）")

    if args.out:
        rep = {"verdict": verdict, "p_sign": p, "k": k_win, "m": m_loss, "ties": ties,
               "n_valid": n_valid, "valid": valid,
               "pooled_mcnemar": {"only_t": ob, "only_s": oc, "p": pooled, "note": "只报不判"},
               "per_session": {s: {kk: (vv if not isinstance(vv, list) else vv)
                                   for kk, vv in per[s].items()} for s in SESSIONS},
               "teacher_file": str(tpath), "student_file": args.student, "arm": args.arm,
               "exam_sha256": __import__("hashlib").sha256((d / "tasks.jsonl").read_bytes()).hexdigest()}
        pathlib.Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n",
                                          encoding="utf-8")
        print("落盘 %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
