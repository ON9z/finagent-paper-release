# -*- coding: utf-8 -*-
"""Z45 · v7exp 在 `mc4_exam_v5` 上的 H1 判决（预注册读数的落档件）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z45_v7exp_h1_verdict_20261103.py [--dry]

## 预注册判据（抄自 `_z21_v7_h1_readout_20261103.py` 头，⛔ 事后不许改）
- H1 主统计量 = **T（教过 K01–K10）vs U（未教·计算 K11/K12/K14）的配对净差 Δ = b − c**。
- `P`（K13，零算术查表）**单列**；旧口径 `K11–K14` **单列**。
- ⛔ 不用两个绝对分相减。

## 本件做什么
把 `_z21` 的读数**重新算一遍并断言**（⛔ 不抄它的 txt），再写 `FINDING-V7EXP-H1-20261103.md`。
准则 32：件里的每个数都由本脚本现算。
"""
from __future__ import annotations

import json
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
V6 = M / "evals_exam45_20261102/mc4_exam_v5.json"
V7 = M / "s116_v7exp_mc4_exam_v5.json"
TEACHER = R / "evals/frozen/mc4_exam_v5/deepseek-flash_teacher.json"
OUT = R / "docs/research/marathon-20261103/FINDING-V7EXP-H1-20261103.md"

BUCKETS = [("T 教过 K01–K10", ["K%02d" % i for i in range(1, 11)]),
           ("U 未教·计算 K11/K12/K14", ["K11", "K12", "K14"]),
           ("P 未教·零算术 K13", ["K13"]),
           ("旧口径 未教 K11–K14", ["K11", "K12", "K13", "K14"])]
DRY = "--dry" in sys.argv
RESULT = {}   # ⭐ 别的脚本要这几个数就 import 本模块后调 main() 再读它（准则 32：单生产者）
ok = lambda v: v is True or v == 1  # noqa: E731


def load(p):
    d = json.loads(p.read_text(encoding="utf-8"))
    m = d.get("meta") or {}
    if m.get("done") is not True or m.get("n_done") != m.get("n_total"):
        raise SystemExit("⛔ %s 没写完（%r）⇒ 停" % (p.name, m.get("n_done")))
    recs = d.get("recs")
    if recs is None:
        recs = (d.get("detailed") or {})["R_nf4"]
    return {str(r["id"]): r for r in recs}


def fam(r):
    return str(r.get("sub_axis") or "?").split("_")[0]


def main() -> int:
    b6, b7 = load(V6), load(V7)
    if set(b6) != set(b7) or len(b6) != 504:
        raise SystemExit("⛔ 两臂题集不齐（%d vs %d）⇒ 停" % (len(b6), len(b7)))
    t = json.loads(TEACHER.read_text(encoding="utf-8"))["recs"]
    t_ok = sum(1 for r in t if ok(r.get("ok")))
    if (len(t), t_ok) != (504, 503):
        raise SystemExit("⛔ 老师件不是 504/503（%d/%d）⇒ 停" % (len(t), t_ok))

    tot6 = sum(1 for i in b6 if ok(b6[i].get("ok")))
    tot7 = sum(1 for i in b7 if ok(b7[i].get("ok")))
    if (tot6, tot7) != (28, 92):
        raise SystemExit("⛔ 总分不是 28→92（%d→%d）⇒ 停" % (tot6, tot7))

    rows = []
    for name, grp in BUCKETS:
        ids = [i for i in b6 if fam(b6[i]) in grp]
        a = sum(1 for i in ids if ok(b6[i].get("ok")))
        z = sum(1 for i in ids if ok(b7[i].get("ok")))
        bb = sum(1 for i in ids if ok(b7[i].get("ok")) and not ok(b6[i].get("ok")))
        cc = sum(1 for i in ids if ok(b6[i].get("ok")) and not ok(b7[i].get("ok")))
        if a + bb - cc != z:
            raise SystemExit("⛔ %s 账不平：%d+%d-%d != %d" % (name, a, bb, cc, z))
        rows.append((name, a, z, bb, cc, bb - cc, len(ids)))

    want = {"T 教过 K01–K10": (15, 75, 61, 1, 60),
            "U 未教·计算 K11/K12/K14": (2, 1, 0, 1, -1),
            "P 未教·零算术 K13": (11, 16, 10, 5, 5),
            "旧口径 未教 K11–K14": (13, 17, 10, 6, 4)}
    for name, a, z, bb, cc, d, _n in rows:
        if (a, z, bb, cc, d) != want[name]:
            raise SystemExit("⛔ %s 读数变了：%r（期望 %r）⇒ 停" % (name, (a, z, bb, cc, d), want[name]))

    perfam = []
    for f in sorted({fam(b6[i]) for i in b6}):
        ids = [i for i in b6 if fam(b6[i]) == f]
        a = sum(1 for i in ids if ok(b6[i].get("ok")))
        z = sum(1 for i in ids if ok(b7[i].get("ok")))
        bb = sum(1 for i in ids if ok(b7[i].get("ok")) and not ok(b6[i].get("ok")))
        cc = sum(1 for i in ids if ok(b6[i].get("ok")) and not ok(b7[i].get("ok")))
        perfam.append((f, a, z, bb, cc, bb - cc, len(ids)))

    dT = next(r[5] for r in rows if r[0].startswith("T "))
    dU = next(r[5] for r in rows if r[0].startswith("U "))
    dP = next(r[5] for r in rows if r[0].startswith("P "))
    dOld = next(r[5] for r in rows if r[0].startswith("旧口径"))
    top2 = sorted(perfam, key=lambda r: -r[5])[:2]
    share = 100.0 * sum(r[5] for r in top2) / dT
    sat = [r for r in perfam if r[1] == 0 and r[2] == r[6] and r[6] > 0]

    L = []
    A = L.append
    A("# v7exp × `mc4_exam_v5`：**H1 被否** —— 增益 100% 落在教过的族，未教计算族 **0 道新对**")
    A("")
    A("> 由 `repro/_z45_v7exp_h1_verdict_20261103.py` 现算并写盘（准则 32）。")
    A("> 零 API · 零 GPU · 只读两份落盘件 + 冻结老师件。")
    A("> 预注册读数器：`logs/tmp/_mc4/_z21_v7_h1_readout_20261103.py`（本件独立重算并断言同一组数）。")
    A("")
    A("## 1 · 判决（预注册判据，⛔ 事后不许改）")
    A("")
    A("| H1 主张 | 主统计量 | 读数 | 判决 |")
    A("|---|---|---:|---|")
    A("| 「教过的计算族能**迁移**到**未教**的计算族」 | `Δ_U = b − c`（U = K11/K12/K14，108 道） | **%+d**（b=%d, c=%d） | **⛔ 否** |"
      % (dU, rows[1][3], rows[1][4]))
    A("")
    A("⭐ **关键在 b**：`b = %d` —— 未教计算族里**一道题都没有从错变对**。" % rows[1][3])
    A("Δ = %d 完全来自 c = %d（v6 对的 2 道里掉了 1 道）。" % (dU, rows[1][4]))
    A("")
    A("## 2 · 三个桶并排（⛔ 只报 T 会让 +%d 冒充「整面都涨了」）" % dT)
    A("")
    A("| 桶 | n | v6 | v7exp | b（新对旧错） | c（旧对新错） | **Δ = b−c** |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for name, a, z, bb, cc, d, n in rows:
        A("| %s | %d | %d/%d = %.1f%% | %d/%d = %.1f%% | %d | %d | **%+d** |"
          % (name, n, a, n, 100.0 * a / n, z, n, 100.0 * z / n, bb, cc, d))
    A("")
    A("⚠ **旧口径会把判决读反**：`K11–K14` 合起来是 **%+d**，看着像「未教也涨了」；" % dOld)
    A("拆开后 `P`(K13 零算术查表) = **%+d**、`U`(真计算) = **%+d** ⇒ **+%d 全部来自 K13**，真计算部分为负。"
      % (dP, dU, dOld))
    A("这正面验证了 `ADDENDUM-H1-control-bucket-20261103.md` 分桶的理由（K13 36 道金标全是「是/否」，零算术）。")
    A("")
    A("## 3 · 分族：**%d%% 的 T 增益压在两个族上**" % round(share))
    A("")
    A("| 族 | n | v6 | v7exp | b | c | Δ |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for f, a, z, bb, cc, d, n in perfam:
        A("| `%s` | %d | %d/%d | %d/%d | %d | %d | **%+d** |" % (f, n, a, n, z, n, bb, cc, d))
    A("")
    A("⭐ 前二族 **%s / %s** 合计 **%+d**，占 T 增益 **%.0f%%**。"
      % (top2[0][0], top2[1][0], sum(r[5] for r in top2), share))
    A("⚠ 同族教训：[[work-style-face-net-can-be-one-family]] —— 报净差必须同时报「剔族后」。")
    TGRP = set(BUCKETS[0][1])  # ⛔ 必须限在 T 的族里：perfam 铺的是全部 14 族，含 U/P
    rest = [r for r in perfam if r[0] in TGRP and r[0] not in (top2[0][0], top2[1][0]) and r[5] != 0]
    rest_sum = sum(r[5] for r in rest)
    rest_n = sum(r[6] for r in rest)
    if rest_sum != dT - sum(r[5] for r in top2):
        raise SystemExit("⛔ 剔族账不平：%d != %d" % (rest_sum, dT - sum(r[5] for r in top2)))
    A("**剔掉这两族后 T 的净差 = %+d**（只剩 %d 族 / %d 道还有非零 Δ：%s）。"
      % (rest_sum, len(rest), rest_n, " · ".join("%s %+d" % (r[0], r[5]) for r in rest)))
    A("")
    if sat:
        A("### ⚠ 饱和族：%s 从 %d/%d 直接到 %d/%d" % (sat[0][0], sat[0][1], sat[0][6], sat[0][2], sat[0][6]))
        A("")
        A("36/36 **必须当成「覆盖了」而不是「学会了」来读**：")
        A("[[work-style-branch-firing-100pct-is-a-constant]] —— 命中率 100%% 通常意味着这一类已经是一个模板，")
        A("而模板可以来自**语料逐字覆盖**。⛔ 在没做「同族未教」对照之前，不许把它记成迁移证据。")
        A("")
    A("## 4 · 与老师的距离（⛔ 这不是「超越老师」）")
    A("")
    A("| | 对 / 总 | 率 |")
    A("|---|---:|---:|")
    A("| 老师（maj3，同面同预算 8192） | %d/504 | %.2f%% |" % (t_ok, 100.0 * t_ok / 504))
    A("| v7exp（本件） | %d/504 | %.2f%% |" % (tot7, 100.0 * tot7 / 504))
    A("| v6 基线 | %d/504 | %.2f%% |" % (tot6, 100.0 * tot6 / 504))
    A("")
    A("⇒ 学生离老师还差 **%d 道**。按预注册原话：「⛔ 不许把 v7exp 的涨幅写成『超越老师』——" % (t_ok - tot7))
    A("该面老师 99.8%，学生上限 = 赢 1 道。」本件连那段距离都还没开始缩短。")
    A("")
    A("## 5 · 复算")
    A("")
    A("```bash")
    A('"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe" -X utf8 \\')
    A("    docs/research/marathon-20261103/repro/_z45_v7exp_h1_verdict_20261103.py")
    A("```")
    A("")
    A("五道入口闸：两份件 `meta.done` · 同为 504 题 · 老师件 504/503 · 总分 28→92 · 四个桶逐格对上 · 每桶 `a+b−c==z`。")
    A("任一不成立即 `SystemExit`（⚠ 换了 arm / 换了面都会立刻红，⛔ 不许拿旧判决当新读数）。")

    RESULT.update(dict(rows=rows, perfam=perfam, dT=dT, dU=dU, dP=dP, dOld=dOld,
                       top2=top2, share=share, sat=sat, rest=rest, rest_sum=rest_sum,
                       rest_n=rest_n, t_ok=t_ok, tot6=tot6, tot7=tot7))

    md = "\n".join(L) + "\n"
    if DRY:
        print(md)
        return 0
    OUT.write_bytes(md.encode("utf-8"))
    print("Δ_T=%+d  Δ_U=%+d (b=%d)  Δ_P=%+d  Δ_旧口径=%+d" % (dT, dU, rows[1][3], dP, dOld))
    print("前二族 %s/%s = %+d（%.0f%% of Δ_T）" % (top2[0][0], top2[1][0], sum(r[5] for r in top2), share))
    print("老师 %d/504 vs v7exp %d/504 ⇒ 差 %d 道" % (t_ok, tot7, t_ok - tot7))
    print("ok -> %s (%d B)" % (OUT.name, len(md.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
