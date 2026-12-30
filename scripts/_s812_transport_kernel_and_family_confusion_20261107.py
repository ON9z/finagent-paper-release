# -*- coding: utf-8 -*-
"""S812 —— 解剖台：**运输层与函数层**的两条零 GPU 读数。

## 它回答的两个问题（⛔ 都不需要 GPU、⛔ 都不需要新推理）
① **聚合核**：题的窗口是 20 行，模型**实际用了多少行**？
   做法：把输出与「最近 k 行均值」比，k=5..20。**金标证人不说话、老师当正控**。
② **函数层**：五个族里，模型的错误是**同一种病**，还是**五种病**？
   做法：按「最后一个有效位」(ULP) 与「首位不同数字位置」分档；
   再用**同单位两两辨别**（drop vs dd、avg vs med）判它是不是**答了别的题**。

## 口径（⛔ 不重写任何东西）
1. 统计量复算：**import** `logs/tmp/_mc4/_s558_pot_baseline_20261105.py` 的 `calc()` 本人。
   ⚠ 它的 `q2()` 用 `Decimal(str(x))` + `ROUND_HALF_UP` —— 这是仓里已有的冻结口径。
2. 金标来源：`evals/frozen/mc4_compute_v1/tasks.jsonl` 的 `criteria.fields.answer`。
3. 输出来源：**盘上已有的**判决件 `logs/tmp/_mc4/s301_base_mc4_compute_v1.json`（BASE, 601/601）
   与 `s330_teacher_C_mc4_compute_v1.json`（老师，**正控**）。
4. ⚠ **`ok` 字段不参与**：老师的旧件 `ok` 全是 False（两种编码之一），
   用 `ok` 会得到「老师 0/601」这种**假读数**。本件一律**自己复算**。

    python -X utf8 scripts/_s812_transport_kernel_and_family_confusion_20261107.py --selftest
    python -X utf8 scripts/_s812_transport_kernel_and_family_confusion_20261107.py
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import random
import re
import statistics as st
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "logs" / "tmp" / "_mc4"))

import _s558_pot_baseline_20261105 as P                                  # noqa: E402

TASKS = REPO / "evals/frozen/mc4_compute_v1/tasks.jsonl"
ARM_BASE = REPO / "logs/tmp/_mc4/s301_base_mc4_compute_v1.json"
ARM_TEACHER = REPO / "logs/tmp/_mc4/s330_teacher_C_mc4_compute_v1.json"
FAMS = ("avg_close", "med_close", "max_drop", "max_dd", "up_streak")
ANS = re.compile(r'"answer":\s*(-?\d+(?:\.\d+)?)')
KS = (5, 7, 10, 12, 15, 18, 20)


def fam(tid: str) -> str:
    return "_".join(tid.rsplit("_", 2)[-2:])


def load():
    tasks = [json.loads(l) for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    closes = {t["id"]: [r[2] for r in P.rows_of(t["input"])] for t in tasks}
    gold = {t["id"]: t["criteria"]["fields"]["answer"] for t in tasks}
    return tasks, closes, gold


def outs(path: pathlib.Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))["recs"]
    o = {}
    for a in d:
        m = ANS.search(a.get("raw") or "")
        if m:
            o[a["id"]] = float(m.group(1))
    return o


def kprofile(out: dict, closes: dict, f: str, ks=KS) -> dict:
    """{k: 中位 |out − 最近 k 行均值|}"""
    ids = [i for i in closes if fam(i) == f and i in out]
    return {k: st.median([abs(out[i] - sum(closes[i][-k:]) / k) for i in ids]) for k in ks}


def excess(out: dict, closes: dict, f: str, ks=KS) -> dict:
    """{k: |out − 最近k均值| − |常数(该股20日收盘中位) − 最近k均值|}，中位

    ⚠ **为什么必须扣这个常数**：`mean_last_k` 自身随 k 变小而**方差变大**，
    任何「只带价格水平、不带窗口信息」的输出，在这个尺子上**天然偏向 k=20**
    （实测常数输出：k=5 0.474 → k=20 0.083）。不扣它 ⇒ 会把「偏向 k=20」读成「用了满窗」。
    """
    ids = [i for i in closes if fam(i) == f and i in out]
    const = {i: st.median(closes[i]) for i in ids}
    return {k: st.median([abs(out[i] - sum(closes[i][-k:]) / k)
                          - abs(const[i] - sum(closes[i][-k:]) / k) for i in ids]) for k in ks}


def ulp_and_digit(out: dict, closes: dict, gold: dict) -> dict:
    """{族: (ULP 中位, ≤1ULP 占比, 首位不同位置分布)}"""
    acc = collections.defaultdict(lambda: {"ulp": [], "fd": collections.Counter()})
    for tid, gs in gold.items():
        if tid not in out:
            continue
        f, g, o = fam(tid), float(gs), out[tid]
        dp = len(gs.split(".")[1]) if "." in gs else 0
        acc[f]["ulp"].append(abs(o - g) / 10.0 ** (-dp))
        so = (("%%.%df" % dp) % o).replace("-", "").replace(".", "")
        sg = (("%%.%df" % dp) % g).replace("-", "").replace(".", "")
        L = max(len(so), len(sg))
        so, sg = so.zfill(L), sg.zfill(L)
        k = next((i for i, (x, y) in enumerate(zip(so, sg)) if x != y), None)
        acc[f]["fd"][k] += 1
    return acc


DEC_FAMS = ("avg_close", "med_close", "max_dd", "max_drop")   # up_streak 无小数位，⛔ 不能混进来


def frac(s: str) -> tuple[float, float]:
    """'−15.42' ⇒ (整部 −15.0, 小数 −0.42)；⚠ 负数的「小数部分」必须**带符号**，
    否则 −4.80 与 −4.20 都会被读成 .80/.20 而看不出「向零收缩」。"""
    v = float(s)
    i = float(int(v))
    return i, v - i


def digit_profile(out: dict, closes: dict, gold: dict) -> dict:
    """逐位准确率（输出信道 = `整部 . d1 d2`，每位一个 token —— 已用 tokenizer 实测）。"""
    a = collections.Counter()
    absl, fg, fo = [], [], []
    n = 0
    for tid, gs in gold.items():
        if fam(tid) not in DEC_FAMS or tid not in out:
            continue
        g, o = float(gs), out[tid]
        gf, of = frac(gs)[1], frac("%.2f" % o)[1]
        d1g, d1o = round(gf * 100), round(of * 100)
        n += 1
        a["整部"] += (int(g) == int(o))
        a["小数1"] += (d1g // 10 == d1o // 10)
        a["小数2"] += (d1g % 10 == d1o % 10)
        a["小数两位"] += (d1g == d1o)
        a["整部且小数"] += (int(g) == int(o) and d1g == d1o)
        if int(g) == int(o):
            absl.append(abs(o - g))
            fg.append(gf)
            fo.append(of)
    a["n"] = n
    a["_med"] = (st.median(absl) if absl else float("nan"),
                 st.median(fg) if fg else float("nan"),
                 st.median(fo) if fo else float("nan"))
    return a


def run() -> int:
    tasks, closes, gold = load()
    base, teac = outs(ARM_BASE), outs(ARM_TEACHER)
    print("题 %d · BASE 解析 %d · 老师解析 %d" % (len(tasks), len(base), len(teac)))

    # ── 自证 0：统计量能复算金标（⛔ 复算不出就别往下读）
    bad = sum(1 for t in tasks
              if abs(P.calc(t["slots"]["agg"], closes[t["id"]])
                     - float(t["criteria"]["fields"]["answer"])) > 1e-9)
    print("\n[0] 程序复算金标：错 %d / %d" % (bad, len(tasks)))
    if bad:
        print("⛔ 复算不上 ⇒ 本件的所有读数作废")
        return 1

    # ── ① 聚合核
    print("\n[1] ⭐ 聚合核：|输出 − 最近 k 行均值| 中位（元）")
    print("    %-11s %s" % ("臂/族", "  ".join("k%-5d" % k for k in KS)))
    for arm, out in (("BASE", base), ("老师(正控)", teac)):
        for f in ("avg_close", "med_close"):
            p = kprofile(out, closes, f)
            best = min(KS, key=lambda k: p[k])
            print("    %-11s %s  ⇒ 最优 k=%d"
                  % (arm + "/" + f[:3], "  ".join("%.3f " % p[k] for k in KS), best))
    ids = [i for i in closes if fam(i) == "avg_close"]
    p = {k: st.median([abs(P.calc("avg_close", closes[i]) - sum(closes[i][-k:]) / k) for i in ids])
         for k in KS}
    print("    %-11s %s  ⇒ 最优 k=%d"
          % ("金标(自己)/avg", "  ".join("%.3f " % p[k] for k in KS), min(KS, key=lambda k: p[k])))

    print("\n[1a] ⭐ 扣掉常数后的**配对**超额：|out−最近k均值| − |常数−最近k均值| 的中位")
    print("     ⚠ 常数 = 该股 20 日收盘中位。**不扣它**，纯价格水平的输出天然偏向 k=20。")
    for f in ("avg_close", "med_close"):
        eb, et = excess(base, closes, f), excess(teac, closes, f)
        print("     %-10s" % f)
        print("        k          " + "".join("%8d" % k for k in KS))
        print("        BASE       " + "".join("%+8.3f" % eb[k] for k in KS))
        print("        老师(正控) " + "".join("%+8.3f" % et[k] for k in KS))

    rng = random.Random(20261107)
    print("\n[1b] 重抽 2000 次：argmin_k 落在哪个 k")
    for f in ("avg_close", "med_close"):
        ids = [i for i in closes if fam(i) == f and i in base]
        tab = {k: [abs(base[i] - sum(closes[i][-k:]) / k) for i in ids] for k in KS}
        arg = []
        for _ in range(2000):
            idx = [rng.randrange(len(ids)) for _ in ids]
            arg.append(min(KS, key=lambda k: st.median([tab[k][j] for j in idx])))
        c = collections.Counter(arg)
        d = [tab[15][j] - tab[20][j] for j in range(len(ids))]
        print("     %-10s %s | k=15 优于 k=20 的题 %d/%d = %.1f%%"
              % (f, " ".join("k%d:%.0f%%" % (k, 100 * c[k] / 2000) for k in KS),
                 sum(1 for x in d if x < 0), len(ids), 100 * sum(1 for x in d if x < 0) / len(ids)))

    # ── ② 函数层：ULP 与首位不同数字
    print("\n[2] ⭐ 五种病：误差以「最后一个有效位」(ULP) 计")
    acc = ulp_and_digit(base, closes, gold)
    print("    %-11s %6s %10s %9s %s" % ("族", "n", "ULP中位", "≤1ULP", "首位不同位置"))
    for f in FAMS:
        v = sorted(acc[f]["ulp"])
        if not v:
            continue
        tot = len(v)
        fd = " · ".join("%d位:%.0f%%" % (k, 100 * acc[f]["fd"][k] / tot)
                        for k in range(0, 4) if acc[f]["fd"][k])
        print("    %-11s %6d %10.0f %8.1f%% %s | 全对 %d"
              % (f, tot, v[tot // 2], 100 * sum(1 for x in v if x <= 1) / tot,
                 fd, acc[f]["fd"][None]))

    # ── ③ 同单位两两辨别（⛔ 跨单位不能比）
    print("\n[3] ⭐ 同单位两两辨别：输出更接近【自己的真值】还是【邻居族的真值】？")
    for own, nei, sign in (("max_drop", "max_dd", -1), ("max_dd", "max_drop", -1),
                           ("avg_close", "med_close", 1), ("med_close", "avg_close", 1)):
        for arm, out in (("BASE", base), ("老师", teac)):
            ids = [i for i in closes if fam(i) == own and i in out]
            a = [abs(out[i] - P.calc(own, closes[i])) for i in ids]
            b = [abs(out[i] - sign * P.calc(nei, closes[i])) for i in ids]
            w = sum(1 for x, y in zip(a, b) if x < y)
            print("    %-10s %-4s n=%3d | 中位|out-自己|=%7.2f | 中位|out-邻居|=%7.2f | 更近自己 %3d (%.1f%%)"
                  % (own, arm, len(ids), st.median(a), st.median(b), w, 100 * w / len(ids)))

    # ── ④ 「抄单元格」假设的**对照**（⛔ 单向断言会把它读成成立）
    print("\n[4] 「输出=表里某个数」的对照：金标自己有多少恰好是单元格？")
    print("    %-11s %6s %10s %10s" % ("族", "n", "金标是格", "输出是格"))
    for f in FAMS:
        ids = [i for i in closes if fam(i) == f and i in base]
        gi = oi = 0
        for i in ids:
            cells = [r[1] for r in P.rows_of(next(t["input"] for t in tasks if t["id"] == i))]
            cells += [r[2] for r in P.rows_of(next(t["input"] for t in tasks if t["id"] == i))]
            gi += any(abs(v - float(gold[i])) < 1e-9 for v in cells)
            oi += any(abs(v - base[i]) < 1e-9 for v in cells)
        print("    %-11s %6d %9.1f%% %9.1f%%" % (f, len(ids), 100 * gi / len(ids), 100 * oi / len(ids)))

    # ── ⑤ 输出信道的**逐 token 准确率**（每位数字 = 一个 token，已用 tokenizer 实测）
    print("\n[5] ⭐ 输出信道逐位准确率（四族 n=%d；`up_streak` 无小数位，已排除）"
          % sum(1 for t in tasks if fam(t["id"]) in DEC_FAMS))
    print("    %-11s %9s %9s %9s %9s | %10s %10s %10s"
          % ("臂", "整部", "小数1", "小数2", "两位全对", "整部对时|err|", "金标小数", "输出小数"))
    for arm, out in (("BASE", base), ("老师(正控)", teac)):
        a = digit_profile(out, closes, gold)
        n = a["n"]
        me, mg, mo = a["_med"]
        print("    %-11s %8.1f%% %8.1f%% %8.1f%% %8.1f%% | %10.3f %10.3f %10.3f"
              % (arm, 100 * a["整部"] / n, 100 * a["小数1"] / n, 100 * a["小数2"] / n,
                 100 * a["小数两位"] / n, me, mg, mo))
    rng3 = random.Random(11)
    rnd = {i: float(int(float(gold[i]))) + rng3.random()
           for i in gold if fam(i) in DEC_FAMS and i in base}
    ar = digit_profile(rnd, closes, gold)
    print("    ⚠ 随机基线（**实测**，不是推导）：整数对 + 小数均匀随机 ⇒ 小数1 %.1f%% · 两位全对 %.1f%%"
          " · 整部对时 |err| 中位 %.3f 元"
          % (100 * ar["小数1"] / ar["n"], 100 * ar["小数两位"] / ar["n"], ar["_med"][0]))
    return 0


def selftest() -> int:
    bad = 0

    def chk(name, got, want):
        nonlocal bad
        ok = (got == want)
        bad += 0 if ok else 1
        print("  %-56s got=%-16s want=%-16s %s"
              % (name, str(got)[:16], str(want)[:16], "OK" if ok else "⛔FAIL"))

    tasks, closes, gold = load()
    base, teac = outs(ARM_BASE), outs(ARM_TEACHER)

    # 1) 复算
    chk("程序复算金标 601/601",
        sum(1 for t in tasks if abs(P.calc(t["slots"]["agg"], closes[t["id"]])
                                    - float(t["criteria"]["fields"]["answer"])) < 1e-9), 601)
    # 2) ⭐ 已知好样本：**老师**必须把窗口用满（k=20）
    tp = kprofile(teac, closes, "avg_close")
    chk("正控：老师 avg 族最优 k", min(KS, key=lambda k: tp[k]), 20)
    chk("正控：老师 avg 族 k=20 残差 ≤0.01 元", tp[20] <= 0.01, True)
    # 3) ⭐ 已知坏样本：BASE 的窗口是**截断**的
    bp = kprofile(base, closes, "avg_close")
    chk("受测：BASE avg 族最优 k", min(KS, key=lambda k: bp[k]), 15)
    # 4) ⭐ 正控 B：**常数**输出在这把尺子上必须偏向 k=20（尺子自带偏）
    ids = [i for i in closes if fam(i) == "avg_close" and i in base]
    cp = kprofile({i: st.median(closes[i]) for i in ids}, closes, "avg_close")
    chk("正控：常数输出的最优 k（尺子自带 k=20 偏）", min(KS, key=lambda k: cp[k]), 20)
    # 5) ⭐ 否定对照：BASE 的**配对超额**必须短窗为负、满窗为正；老师必须反过来
    eb = excess(base, closes, "avg_close")
    et = excess(teac, closes, "avg_close")
    chk("受测：BASE 超额最优 k（信息在短窗）", min(KS, key=lambda k: eb[k]), 5)
    chk("对照：老师超额最优 k（信息在满窗）", min(KS, key=lambda k: et[k]), 20)
    chk("双向：BASE 与老师的超额最优 k 必须不同", bp is not None and
        min(KS, key=lambda k: eb[k]) != min(KS, key=lambda k: et[k]), True)
    # 5) 双向：老师更近自己；BASE 的 max_drop 更近 **−dd**
    for own, nei, sign, arm, out, want in (
            ("max_drop", "max_dd", -1, "老师", teac, 121),
            ("max_drop", "max_dd", -1, "BASE", base, 25)):
        got = sum(1 for i in closes if fam(i) == own and i in out
                  and abs(out[i] - P.calc(own, closes[i]))
                  < abs(out[i] - sign * P.calc(nei, closes[i])))
        chk("%s 的 max_drop 更近真 drop 的题数" % arm, got, want)
    # 6) ⭐ 逐位：老师每位都 ≥99%；BASE 的小数1 必须**接近随机 10%**，而整部明显更高（级联）
    at = digit_profile(teac, closes, gold)
    ab = digit_profile(base, closes, gold)
    chk("正控：老师 小数1 ≥99%", 100 * at["小数1"] / at["n"] >= 99.0, True)
    chk("受测：BASE 小数1 < 20%（≈随机 10%）", 100 * ab["小数1"] / ab["n"] < 20.0, True)
    chk("受测：BASE 整部 > 小数1（有真信息的是整部）", ab["整部"] > ab["小数1"] * 2, True)
    # 6b) ⭐ 已知坏样本：整数对 + **小数均匀随机** ⇒ 小数1 必须落回 5–18%
    rng2 = random.Random(11)
    rnd = {i: float(int(float(gold[i]))) + rng2.random()
           for i in gold if fam(i) in DEC_FAMS and i in base}
    ar = digit_profile(rnd, closes, gold)
    p1 = 100 * ar["小数1"] / ar["n"]
    chk("否定对照：小数均匀随机时 小数1 落在 5–18%", 5.0 <= p1 <= 18.0, True)
    # 7) 判据不是恒真：给一个**全零输出**，ULP 中位必须变坏
    zeros = {i: 0.0 for i in base}
    z = ulp_and_digit(zeros, closes, gold)["avg_close"]["ulp"]
    chk("恒零输出的 ULP 中位 >> 实测（判据会变红）", st.median(z) > 10 * acc_ref(), True)

    print()
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过")
    return 0 if bad == 0 else 1


def acc_ref() -> float:
    tasks, closes, gold = load()
    return st.median(ulp_and_digit(outs(ARM_BASE), closes, gold)["avg_close"]["ulp"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    return selftest() if a.selftest else run()


if __name__ == "__main__":
    sys.exit(main())
