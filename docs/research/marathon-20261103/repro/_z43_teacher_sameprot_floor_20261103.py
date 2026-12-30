# -*- coding: utf-8 -*-
"""Z43 · 老师侧**同协议**地板：不花一次 API，从已落盘的 3 票现推（关 §3.1-M4）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z43_teacher_sameprot_floor_20261103.py

## 为什么不用买
§3.1 的 M4 写「同 prompt 重跑 1 臂 ≈ 906 次 API」。
⚠ 但老师工件里**每一题本来就有 3 票**（`ok_votes`）—— 那就是**同一协议下的 3 次抽样**。
⇒ 协议内部的抽样地板**可以算**，不必再买一遍。

## 算的是什么（⚠ 这是【推断】，前提写死）
设第 i 题的真实答对率 = 它自己的票占比 p_i ∈ {0, 1/3, 2/3, 1}，
重抽 3 票相互独立 ⇒
  · p=0 或 1 的题：maj3 **不会**翻；
  · p=1/3 或 2/3 的题（"混合题"）：maj3 翻转 ⟺ 新的 3 票里**多数推翻原来的多数**，
    概率 = C(3,2)(1/3)²(2/3) + (1/3)³ = **7/27**。
⇒ 期望翻转数 = 混合题数 × 7/27。
⚠ **前提**：3 票 i.i.d.（同一 prompt、同一温度、无上下文相关）。若票之间有相关性，
   这个数会**偏小**（相关 ⇒ 更稳）或**偏大**（策略性摇摆）—— 方向未测。
⛔ 这是**期望值**，不是分布；⛔ 不许当成「重跑一定差这么多」。

## 三读并排（⛔ 不许只报一个）
A 同协议·抽样地板（推断）· B 跨协议·毛翻转（实测）· C 跨协议·净分差（实测）
"""
from __future__ import annotations

import collections
import datetime
import json
import pathlib
import re
from fractions import Fraction

R = pathlib.Path("C:/Users/<USER>/finagent")
T_P = R / "logs/holdout/tc1095_run_20261026/deepseek-flash_teacher.json"
K_P = R / "logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json"
P_P = R / "logs/tmp/_mc4/_s180_teacher_cost_20261103.json"
OUT = R / "docs/research/marathon-20261103/TEACHER-SAMEPROT-FLOOR-20261103.md"

ok = lambda v: v is True or v == 1  # noqa: E731


def compute() -> dict:
    """全部读数 + 入口闸。⭐ 别的脚本要这几个数就 import 本函数（准则 32：一个数只能有一个生产者）。"""
    T = {r["id"]: r for r in json.loads(T_P.read_text(encoding="utf-8"))["recs"]}
    K = set(json.loads(K_P.read_text(encoding="utf-8"))["ids"])
    P = {r["id"]: r for r in json.loads(P_P.read_text(encoding="utf-8"))["recs"]}
    if len(K) != 906 or not K <= set(T) or not K <= set(P):
        raise SystemExit("⛔ 池不齐（K=%d）⇒ 停" % len(K))

    # ---- A：同协议抽样地板（推断）------------------------------------------
    dist = collections.Counter()
    for i in K:
        v = T[i].get("ok_votes")
        if not (isinstance(v, list) and len(v) == 3):
            raise SystemExit("⛔ %s 不是 3 票 ⇒ 停" % i)
        dist[sum(1 for x in v if x)] += 1
    if dict(dist) != {0: 97, 1: 26, 2: 69, 3: 714}:
        raise SystemExit("⛔ 票数分布与已写进论文的不符：%s ⇒ 停" % dict(sorted(dist.items())))
    mixed = dist[1] + dist[2]
    p_flip = Fraction(7, 27)
    exp_flips = float(mixed * p_flip)
    exp_pp = 100.0 * exp_flips / len(K)

    # ---- B/C：跨协议（实测）------------------------------------------------
    m_ok = sum(1 for i in K if ok(T[i].get("ok")))
    p_ok = sum(1 for i in K if ok(P[i].get("ok")))
    if (m_ok, p_ok) != (783, 763):
        raise SystemExit("⛔ maj3/探针 不是 783/763（%d/%d）⇒ 停" % (m_ok, p_ok))
    gross = sum(1 for i in K if ok(T[i].get("ok")) != ok(P[i].get("ok")))
    only_p = sum(1 for i in K if ok(P[i].get("ok")) and not ok(T[i].get("ok")))
    only_m = sum(1 for i in K if ok(T[i].get("ok")) and not ok(P[i].get("ok")))
    net = p_ok - m_ok

    # ---- D：主稿 δ 列的口径（⛔ 从我编的，从 REACH-TABLE 原件核）-------------
    RT = R / "docs/research/marathon-20261103/REACH-TABLE-20261103.md"
    rt = RT.read_text(encoding="utf-8")
    m30 = re.search(r"\| \*\*(\d+) 道\*\*（maj3 三 seed 极差", rt)
    m39 = re.search(r"\| \*\*(\d+) 道\*\*（3 seed maj3 全卷极差", rt)
    if not (m30 and m39) or (m30.group(1), m39.group(1)) != ("30", "39"):
        raise SystemExit("⛔ 主稿 δ 列（K-906=30 / 全卷=39）在 REACH-TABLE 里对不上 ⇒ 停")
    d_k906, d_1095 = int(m30.group(1)), int(m39.group(1))
    # ⛔ 这两条 δ **都只量了学生侧（训练方差）**；老师侧同协议地板此前从未被测过
    if exp_flips >= d_k906:
        raise SystemExit("⛔ 前提变了：老师侧地板(%.1f) 已 ≥ K-906 δ(%d) ⇒ ⛔ 不许照抄结论" % (exp_flips, d_k906))

    return dict(len_k=len(K), dist=dict(dist), mixed=mixed, exp_flips=exp_flips,
                exp_pp=exp_pp, m_ok=m_ok, p_ok=p_ok, gross=gross, only_p=only_p,
                only_m=only_m, net=net, d_k906=d_k906, d_1095=d_1095, p_flip=p_flip)


def main() -> int:
    v = compute()
    len_k, dist = v["len_k"], v["dist"]
    mixed, exp_flips, exp_pp = v["mixed"], v["exp_flips"], v["exp_pp"]
    m_ok, p_ok, gross = v["m_ok"], v["p_ok"], v["gross"]
    only_p, only_m, net = v["only_p"], v["only_m"], v["net"]
    d_k906, d_1095 = v["d_k906"], v["d_1095"]
    p_flip = v["p_flip"]
    today = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    md = f"""# 老师侧地板：**同协议可以算，不必再买 906 次 API**（{today}）

> 由 `docs/research/marathon-20261103/repro/_z43_teacher_sameprot_floor_20261103.py` 现算并写盘（准则 32）。
> 零 API · 零 GPU · 只读。本件**关闭 §3.1 的 M4**（原写「同 prompt 重跑 1 臂 ≈ 906 次 API」）。

## 0 · 一句话

老师工件里**每题本来就有 3 票** ⇒ 那 3 票**就是同一协议下的 3 次抽样** ⇒
协议内部的抽样地板**可以现算**，⛔ 不必再花 906 次 API 去买一个同协议重跑。

## 1 · 三读并排（⛔ 不许只报一个）

| 读 | 量 | 值 | 类别 | 出处 |
|---|---|---:|---|---|
| **A** 同协议 · 抽样地板 | 一次重抽下 maj3 判决**期望翻转题数** | **{exp_flips:.1f} 道 = {exp_pp:.2f} pp** | **推断**（前提见 §2） | 本件，从 `deepseek-flash_teacher.json` 的 `ok_votes` 现推 |
| **B** 跨协议 · 毛翻转 | 1 票 T=0 探针 vs maj3 判分**不同**的题 | **{gross}/906 = {100*gross/len_k:.2f}%** | **实测** | `_s180_teacher_cost_20261103.json` vs 同池 maj3 |
| **C** 跨协议 · 净分差 | 探针 {p_ok} − maj3 {m_ok} | **{net:+d} 道 = {100*net/len_k:+.2f} pp**（探针对/maj3 错 **{only_p}** · maj3 对/探针错 **{only_m}**） | **实测** | 同上 |

## 2 · A 是怎么算的（把前提写死，⛔ 不留暗门）

票数分布（{len_k} 题）：

| 每题答对票数 | 0 | 1 | 2 | 3 |
|---|---:|---:|---:|---:|
| 题数 | {dist[0]} | {dist[1]} | {dist[2]} | {dist[3]} |

设第 i 题的真实答对率 = 它自己的票占比 `p_i ∈ {{0, 1/3, 2/3, 1}}`，重抽 3 票**相互独立**：

- `p = 0` 或 `1` ⇒ maj3 **不可能**翻；
- `p = 1/3` 或 `2/3`（**混合题**，共 {mixed} 道）⇒ maj3 翻转 ⟺ 新 3 票**多数推翻原多数**，
  概率 = `C(3,2)(1/3)²(2/3) + (1/3)³ = **7/27** = {float(p_flip):.4f}`。

⇒ 期望翻转 = **{mixed} × 7/27 = {exp_flips:.1f} 道 = {exp_pp:.2f} pp**。

⚠ **前提（必须随读数一起引用）**：3 票 **i.i.d.**（同 prompt、同温度、无上下文相关）。
若票间相关，此数方向**未测**。⛔ 这是**期望值**，不是分布；⛔ 不许写成「重跑一定差 {exp_flips:.1f} 道」。

## 3 · 三条读一起看，能说什么、不能说什么

1. **B > A**（{gross} 道 > {exp_flips:.1f} 道）⇒ 跨协议那 40 次翻转**超出了纯抽样**的解释范围 ⇒
   协议形状（单票 vs 三票、T=0 vs 默认温度）**确实贡献了一部分**。✅
2. **C < A 并且 C < B**（净 {abs(net)} 道 < {exp_flips:.1f} < {gross}）⇒ 毛翻转里有**相消**：
   翻上去的 {only_p} 道与翻下来的 {only_m} 道大致对冲。⚠ 所以「净分差」**低估**了不稳定性。✅
3. ⛔ **不能说**：「老师 783 与任何学生读数相差 ≤ {exp_flips:.1f} 道时不可分辨」——
   那是**单次重抽的期望翻转数**，不是**两次读数之差的分布**。要说得先给出分布（本件没给）。
   ✅ 能说的是：**同池、同协议下，净分差在 ±{abs(net)} 道这个量级上已经可以被单次抽样造出来**。

## 3.5 · 与主稿 δ 列的关系（⚠ 这是**第三把**尺子，不是取代）

主稿 `REACH-TABLE-20261103.md` 的 δ 列，两行都写死了口径：

| 面 | δ | **是什么** |
|---|---:|---|
| K-906 | **{d_k906} 道** | 学生**训练方差**（三 seed maj3 极差） |
| tc1095 全卷 | **{d_1095} 道** | 学生**训练方差**（三 seed maj3 全卷极差） |

⇒ ⚠ **δ 列到现在为止只量过【学生】那一侧**。「同权重同 prompt 重跑 0/1095」量的也是**学生**的解码噪声。
**老师那一侧的可复现性，从来没有进过 δ 列。** 本件补的就是这一格。

三个数各自是什么（⛔ 不许相加，也不许互相当替身）：

| 数 | 值 | 是什么 | 类别 |
|---|---:|---|---|
| 学生训练方差（K-906） | {d_k906} 道 | 换训练 seed ⇒ 分数极差 | 实测 |
| 学生解码噪声（tc1095） | 0 道 | 同权重同 prompt（greedy）重跑 ⇒ 0 翻转 | 实测 |
| **老师同协议抽样（tc1095）** | **{exp_flips:.1f} 道** | 老师**自己** 3 票重抽下 maj3 判决的期望翻转数 | **推断** |

⭐ **关键读数**：**{exp_flips:.1f} < {d_k906}** ⇒ 老师侧地板**小于**学生训练方差 ⇒
即使把参照侧的不稳定算进来，δ 仍**由学生训练方差主导** ⇒ **18 个面的判决一个都不翻**（可收割仍为 0）。
⚠ 但这句**只在今天这张表上成立**（入口闸已在代码里断言 `{exp_flips:.1f} < {d_k906}`；
若哪天不成立，脚本 `SystemExit`，⛔ 不许照抄本段结论）。

## 4 · 复算

```bash
"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe" -X utf8 \\
    docs/research/marathon-20261103/repro/_z43_teacher_sameprot_floor_20261103.py
```
四条入口闸（K=906 · 每题 3 票 · 票数分布 · 783/763）任一不成立即 `SystemExit`。
"""
    OUT.write_bytes(md.encode("utf-8"))
    print("A 同协议期望翻转 = %.1f 道 (%.2f pp)  [推断]" % (exp_flips, exp_pp))
    print("B 跨协议毛翻转   = %d/906 = %.2f%%       [实测]" % (gross, 100 * gross / len_k))
    print("C 跨协议净分差   = %+d 道 (%+.2f pp)      [实测]" % (net, 100 * net / len_k))
    print("ok -> %s (%d B)" % (OUT.name, len(md.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
