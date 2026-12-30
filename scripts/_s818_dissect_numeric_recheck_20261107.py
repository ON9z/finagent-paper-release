# -*- coding: utf-8 -*-
"""S818 —— 统计红队（rt-stats）提出的**四条数值缺陷**的独立复算。

⛔ 零 GPU、零 API、零训练。只读冻结面 `evals/frozen/mc4_compute_v1/tasks.jsonl`
   与 BASE 产物 `s301_base_mc4_compute_v1.json`。

## 复算什么（每条都能翻方向）
  A. §4.4 的「某种平均」：加一条**折外（LOO）一参数收缩基线**
     `y = c[-1] + α·(mean20 − c[-1])`。若它的中位 |误差| ≈ 0.17，
     那么 0.17 是**这张表的离散度**，不是模型的「分辨率」（CE-B）。
  B. §4.6 的「信噪比 0.47」：改用**同量纲同矩**的 `sd(Δgold)/sd(err)`。
  C. §10.2 的残差目标：各族 `sd(y)` vs `sd(y − c[-1])`。
     若后者远大于前者 ⇒ 该族的「残差目标」里装的是股价水平本身（范畴错误）。
  D. 完全复制器：**只许复制收盘列** vs **任一单元格**（rt-s813 说排序会翻）。
  E. 113 对同表符号检验：`sign(out_avg − out_med) == sign(gold_avg − gold_med)`。

## 口径
- 金标、题面全部从**冻结件**读（⛔ 不重算、⛔ 不改）。
- 收盘列按**表头名**取（import `_s815.closes_from_prompt`，⛔ 不另写一个）。
- BASE 的输出从 `raw` 里取 `"answer":` 后第一个数（该件 601 条全是
  `{"fields": {"answer": N}}` 形状，尾括号打成 `)` 的那 1 条不影响本提取）。
"""
from __future__ import annotations

import importlib.util
import json
import math
import pathlib
import re
import statistics
import sys

REPO = pathlib.Path("C:/Users/<USER>/finagent")
FROZEN = REPO / "evals/frozen/mc4_compute_v1/tasks.jsonl"
BASE_FILE = REPO / "logs/tmp/_mc4/s301_base_mc4_compute_v1.json"
FAMILY_ORDER = ("avg_close", "med_close", "max_dd", "max_drop", "up_streak")


def _load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


closes_from_prompt = _load(
    "s815", REPO / "scripts/_s815_t_arm_scratchpad_census_20261107.py").closes_from_prompt


def fam(tid: str) -> str:
    return "_".join(tid.rsplit("_", 2)[-2:])


def med(xs):
    xs = sorted(xs)
    return statistics.median(xs) if xs else float("nan")


def sd(xs):
    xs = list(xs)
    return statistics.pstdev(xs) if len(xs) > 1 else float("nan")


def pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    i = min(len(xs) - 1, max(0, int(round(q * (len(xs) - 1)))))
    return xs[i]


def main() -> int:
    tasks = [json.loads(l) for l in FROZEN.read_text(encoding="utf-8").splitlines() if l.strip()]
    print("冻结面：%d 道" % len(tasks))

    rows = []
    for t in tasks:
        # ⚠ 冻结件的题面字段名是 `input`，⛔ 不是 `prompt`（语料件才叫 prompt）
        cl = closes_from_prompt(t.get("prompt") or t.get("input") or "")
        if not cl:
            continue
        try:
            y = float(t["criteria"]["fields"]["answer"])
        except (KeyError, TypeError, ValueError):
            continue
        try:
            v = [float(x) for x in cl]
        except ValueError:
            continue
        rows.append({"id": t["id"], "fam": fam(t["id"]), "y": y,
                     "cl": v, "mean": sum(v) / len(v),
                     "median": statistics.median(v)})
    print("可解析：%d 道（收盘列按表头名取）" % len(rows))

    # ── A. 折外一参数收缩基线
    print("\n" + "=" * 82)
    print("A · 折外（LOO）收缩基线  ŷ = c[-1] + α·(center20 − c[-1])")
    print("=" * 82)
    print("%-12s %4s %8s %10s %10s %10s %8s" %
          ("族", "n", "α(全)", "中位|err|", "逐题精确", "sd(err)", "c[-1]中位"))
    print("-" * 82)
    for f in ("avg_close", "med_close"):
        a = [r for r in rows if r["fam"] == f]
        if len(a) < 3:
            continue
        key = "mean" if f == "avg_close" else "median"

        def alpha(subset):
            num = den = 0.0
            for r in subset:
                x = r[key] - r["cl"][-1]
                yy = r["y"] - r["cl"][-1]
                num += x * yy
                den += x * x
            return num / den if den else 0.0

        errs = []
        hit = 0
        for i in range(len(a)):
            loo = a[:i] + a[i + 1:]
            al = alpha(loo)
            p = a[i]["cl"][-1] + al * (a[i][key] - a[i]["cl"][-1])
            e = abs(p - a[i]["y"])
            errs.append(e)
            if abs(round(p, 2) - a[i]["y"]) < 1e-9:
                hit += 1
        print("%-12s %4d %8.3f %10.3f %10d %10.3f %8.2f"
              % (f, len(a), alpha(a), med(errs), hit, sd(errs),
                 med([r["cl"][-1] for r in a])))

    # ── B. 信噪比：同量纲同矩
    print("\n" + "=" * 82)
    print("B · §4.6「信噪比」重算（sd 口径，⛔ 不用 L1 中位）")
    print("=" * 82)
    # 同表 avg/med 配对
    by_prompt = {}
    for r in rows:
        # 表键 = id 去掉最后两个 token（族名）。⚠ fam 是 `_`.join(rsplit('_',2)[-2:])
        by_prompt.setdefault(r["id"].rsplit("_", 2)[0], {})[r["fam"]] = r["y"]
    pairs = [(d["avg_close"], d["med_close"]) for d in by_prompt.values()
             if "avg_close" in d and "med_close" in d]
    print("同表 avg/med 配对：%d 对" % len(pairs))
    if pairs:
        dg = [abs(x - y) for x, y in pairs]
        print("  |Δgold|：中位 %.4f · 均值 %.4f · sd %.4f · p75 %.3f · p90 %.3f"
              % (med(dg), sum(dg) / len(dg), sd(dg), pct(dg, .75), pct(dg, .90)))
        print("  其中 <0.005 的：%d 对" % sum(1 for x in dg if x < 0.005))

    base = json.loads(BASE_FILE.read_text(encoding="utf-8"))
    recs = base["recs"] if isinstance(base, dict) and "recs" in base else base
    out = {}
    for r in recs:
        m = re.search(r'"answer"\s*:\s*"?(-?\d+(?:\.\d+)?)', r.get("raw") or "")
        if m:
            out[r["id"]] = float(m.group(1))
    print("BASE 输出可取：%d / %d" % (len(out), len(recs)))
    # ⚠ §4.6 的分母只在 **close 两族**（avg+med，235 道）上量过 —— ⛔ 不拿 601 道混算
    close_rows = [r for r in rows if r["fam"] in ("avg_close", "med_close") and r["id"] in out]
    err = [abs(out[r["id"]] - r["y"]) for r in close_rows]
    print("  close 两族（%d 道）|err|：中位 %.4f · 均值 %.4f · sd %.4f"
          % (len(close_rows), med(err), sum(err) / len(err), sd(err)))
    signed = [out[r["id"]] - r["y"] for r in close_rows]
    print("  带符号 err：均值 %.4f（= 系统偏置）· sd %.4f" % (sum(signed) / len(signed), sd(signed)))
    if pairs and err:
        print("  ⇒ sd(Δgold)/sd(err) = %.3f" % (sd(dg) / sd(err)))
        print("  ⇒ 差值域（×√2）= %.3f" % (sd(dg) / (sd(err) * math.sqrt(2))))
        print("  ⇒ 旧口径 median|Δgold|/median|err| = %.3f" % (med(dg) / med(err)))

    # ── C. 残差目标
    print("\n" + "=" * 82)
    print("C · §10.2 的残差目标：sd(y) vs sd(y − c[-1])")
    print("=" * 82)
    print("%-12s %4s %10s %14s %10s" % ("族", "n", "sd(y)", "sd(y−c[-1])", "倍数"))
    for f in FAMILY_ORDER:
        a = [r for r in rows if r["fam"] == f]
        if len(a) < 3:
            continue
        y = [r["y"] for r in a]
        res = [r["y"] - r["cl"][-1] for r in a]
        print("%-12s %4d %10.3f %14.3f %9.2f×" % (f, len(a), sd(y), sd(res), sd(res) / sd(y)))

    # ── D. 复制器：只收盘列 vs 任一单元格
    print("\n" + "=" * 82)
    print("D · 完全复制器：只许复制【收盘列】 vs 【任一单元格】")
    print("=" * 82)
    open_by_prompt = {}
    for t in tasks:
        lines = [l.strip() for l in (t.get("prompt") or t.get("input") or "").splitlines()
                 if l.strip().startswith("|")]
        if not lines:
            continue
        head = [c.strip() for c in lines[0].strip("|").split("|")]
        try:
            oi = head.index("开盘")
        except ValueError:
            continue
        col = []
        for l in lines[2:]:
            cells = [c.strip() for c in l.strip("|").split("|")]
            if len(cells) > oi:
                col.append(cells[oi])
        open_by_prompt[t["id"]] = col
    n_close = n_open = n_any = 0
    for r in rows:
        yl = r["y"]
        hit_close = any(abs(v - yl) < 1e-9 for v in r["cl"])
        op = open_by_prompt.get(r["id"]) or []
        hit_open = False
        for s in op:
            try:
                if abs(float(s) - yl) < 1e-9:
                    hit_open = True
                    break
            except ValueError:
                pass
        n_close += 1 if hit_close else 0
        n_open += 1 if (hit_open and not hit_close) else 0
        n_any += 1 if (hit_close or hit_open) else 0
    n = len(rows)
    print("只收盘列：%d/%d = %.1f%%" % (n_close, n, 100 * n_close / n))
    print("仅开盘列补上：%d 道（收盘列没有、开盘列有）" % n_open)
    print("任一单元格：%d/%d = %.1f%%" % (n_any, n, 100 * n_any / n))
    print("⚠ 最佳已训臂 = 59/601 = 9.8%% ⇒ 只收盘列的上界 %d 与它的排序：%s"
          % (n_close, "臂在上" if 59 > n_close else "复制器在上"))

    # ── E. 113 对符号检验
    print("\n" + "=" * 82)
    print("E · 同表 avg/med：输出差的符号 vs 金标差的符号")
    print("=" * 82)
    if pairs:
        ids = [k for k, d in by_prompt.items() if "avg_close" in d and "med_close" in d]
        same = nz = 0
        diffs = []
        for k in ids:
            ia, im = k + "_avg_close", k + "_med_close"
            if ia not in out or im not in out:
                continue
            d_out = out[ia] - out[im]
            d_gold = by_prompt[k]["avg_close"] - by_prompt[k]["med_close"]
            diffs.append((d_out, d_gold))
            if abs(d_gold) < 0.005:
                continue
            nz += 1
            if (d_out > 0) == (d_gold > 0):
                same += 1
        print("可配对：%d 对；剔除 |Δgold|<0.005 后剩 %d 对" % (len(diffs), nz))
        if nz:
            print("  符号一致：%d / %d = %.1f%%（50%% 即无信息）" % (same, nz, 100 * same / nz))
            k = min(same, nz - same)
            tail = sum(math.comb(nz, i) for i in range(k + 1)) / (2.0 ** nz)
            print("  二项精确双侧 p = %.4f" % min(1.0, 2 * tail))
        # |Δgold|<0.005 的那几对：模型输出了什么
        tiny = [(a, b) for a, b in diffs if abs(b) < 0.005]
        if tiny:
            print("  |Δgold|<0.005 的 %d 对：模型 |Δout| 中位 %.4f，其中不同值的 %d 对"
                  % (len(tiny), med([abs(a) for a, _ in tiny]),
                     sum(1 for a, _ in tiny if abs(a) > 1e-9)))

    # ── F. 残差 ρ 的「机械值」
    print("\n" + "=" * 82)
    print("F · ρ(c[-1], y − c[-1])：一个**只会抄末收盘**的模型必然拿到多少")
    print("=" * 82)
    for f in FAMILY_ORDER:
        a = [r for r in rows if r["fam"] == f]
        if len(a) < 5:
            continue
        X = [r["cl"][-1] for r in a]
        Y = [r["y"] - r["cl"][-1] for r in a]
        mx = sum(X) / len(X)
        my = sum(Y) / len(Y)
        num = sum((x - mx) * (y - my) for x, y in zip(X, Y))
        dx = math.sqrt(sum((x - mx) ** 2 for x in X))
        dy = math.sqrt(sum((y - my) ** 2 for y in Y))
        rho = num / (dx * dy) if dx and dy else float("nan")
        print("  %-12s n=%-4d  ρ(c[-1], y−c[-1]) = %+.3f" % (f, len(a), rho))

    # ── G. B 臂：逐族 + 「真的写链了吗」
    print("\n" + "=" * 82)
    print("G · B 臂（v10process_n200，ok=63）逐族 + 链长度")
    print("=" * 82)
    bf = REPO / "logs/tmp/_mc4/s212_p1_n200_mc4_compute_v1.json"
    if bf.exists():
        bb = json.loads(bf.read_text(encoding="utf-8"))
        brecs = bb["recs"] if isinstance(bb, dict) and "recs" in bb else bb
        per = {}
        for r in brecs:
            f = fam(r.get("id", ""))
            o = bool(r.get("ok") is True or r.get("ok") == 1)
            n = r.get("n_out") or 0
            d = per.setdefault(f, [0, 0, []])
            d[0] += 1
            d[1] += 1 if o else 0
            d[2].append(n)
        print("%-12s %4s %6s %10s %10s" % ("族", "n", "对", "n_out中位", "n_out最小"))
        for f in FAMILY_ORDER:
            if f in per:
                n_, ok_, ns = per[f]
                print("%-12s %4d %6d %10d %10d" % (f, n_, ok_, med(ns), min(ns)))
        # 与 BASE / A 的配对 McNemar
        def okmap(path):
            d = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
            rr = d["recs"] if isinstance(d, dict) and "recs" in d else d
            return {r["id"]: bool(r.get("ok") is True or r.get("ok") == 1) for r in rr}
        bm = okmap(bf)
        for tag, p2 in (("BASE", BASE_FILE),
                        ("A(dose)", REPO / "logs/tmp/_mc4/s212_dose_n200_mc4_compute_v1.json")):
            if not p2.exists():
                continue
            om = okmap(p2)
            b = c = 0
            for k in bm:
                if k not in om:
                    continue
                if bm[k] and not om[k]:
                    b += 1
                elif om[k] and not bm[k]:
                    c += 1
            print("  B vs %-8s：B独对=%d · 对方独对=%d · McNemar 精确 p=%.4f"
                  % (tag, b, c, mcnemar_p(b, c)))

    # ── H. 用**秩相关**（文档 §4.4 的口径）复算「机械值」，并复现文档那两列
    print("\n" + "=" * 82)
    print("H · Spearman（文档口径）：机械值 vs 模型值")
    print("=" * 82)

    def ranks(xs):
        idx = sorted(range(len(xs)), key=lambda i: xs[i])
        r = [0.0] * len(xs)
        i = 0
        while i < len(idx):
            j = i
            while j + 1 < len(idx) and xs[idx[j + 1]] == xs[idx[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                r[idx[k]] = avg
            i = j + 1
        return r

    def spear(a, b):
        ra, rb = ranks(a), ranks(b)
        n = len(ra)
        ma, mb = sum(ra) / n, sum(rb) / n
        num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
        da = math.sqrt(sum((x - ma) ** 2 for x in ra))
        db = math.sqrt(sum((y - mb) ** 2 for y in rb))
        return num / (da * db) if da and db else float("nan")

    print("%-12s %4s %18s %14s %14s" %
          ("族", "n", "机械 ρ(c[-1],y−c[-1])", "模型 ρ(原值)", "模型 ρ(残差)"))
    for f in FAMILY_ORDER:
        a = [r for r in rows if r["fam"] == f]
        if len(a) < 5:
            continue
        cX = [r["cl"][-1] for r in a]
        rY = [r["y"] - r["cl"][-1] for r in a]
        mech = spear(cX, rY)
        sub = [r for r in a if r["id"] in out]
        if len(sub) < 5:
            print("%-12s %4d %18.3f %14s %14s" % (f, len(a), mech, "—", "—"))
            continue
        o = [out[r["id"]] for r in sub]
        y = [r["y"] for r in sub]
        cc = [r["cl"][-1] for r in sub]
        print("%-12s %4d %18.3f %14.3f %14.3f"
              % (f, len(a), mech, spear(o, y), spear([x - z for x, z in zip(o, cc)],
                                                     [x - z for x, z in zip(y, cc)])))
    print("⚠ 「机械值」= 一个**只抄末收盘**的模型：它的残差恒为 0 ⇒ 残差 ρ **无定义**；")
    print("   上表第一列是「金标残差对 c[-1] 的可预测性」，⛔ 不是「复制器的 ρ」。")

    # ── I. 三种残差口径并列：哪一个才是「会不会算」
    print("\n" + "=" * 82)
    print("I · 同一个模型输出，三种「残差 ρ」口径给出三个不同的答案")
    print("=" * 82)
    print("%-12s %4s %14s %14s %14s %10s" %
          ("族", "n", "ρ(out,(y−h0)/sc)", "ρ(out,y−h0)", "ρ(out−h0,y−h0)", "sc跨度"))
    for f in FAMILY_ORDER:
        a = [r for r in rows if r["fam"] == f and r["id"] in out]
        if len(a) < 5:
            continue
        h0 = [2.0 if f == "up_streak" else r["cl"][-1] for r in a]
        sc = []
        for r in a:
            if f == "up_streak":
                sc.append(1.0)
            else:
                mu = sum(r["cl"]) / len(r["cl"])
                sc.append(max((sum((v - mu) ** 2 for v in r["cl"]) / len(r["cl"])) ** 0.5, 1e-6))
        o = [out[r["id"]] for r in a]
        res = [r["y"] - z for r, z in zip(a, h0)]
        print("%-12s %4d %14.3f %14.3f %14.3f %10.1f×"
              % (f, len(a),
                 spear(o, [x / s for x, s in zip(res, sc)]),
                 spear(o, res),
                 spear([x - z for x, z in zip(o, h0)], res),
                 max(sc) / min(sc)))
    print("⚠ 文档 §4.4 的「ρ(残差)」用的是**第一列**（`_s811.emit_rho` 的 `(g−h0)/sc`）——")
    print("   它把每题残差**除以该题的价差尺度**再排秩 ⇒ 量的是「残差相对波动」⛔ 不是「残差本身」。")
    print("   ⭐ 第三列才是「模型的残差跟金标的残差对不对得上」——量「会不会算」的那一列。")

    return 0


def mcnemar_p(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2.0 ** n)
    return min(1.0, 2.0 * tail)


if __name__ == "__main__":
    sys.exit(main())
