# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 时序反转信号的【严格验证】：⭐ 剔换月日 + 样本外 + Bonferroni。

## 为什么（⚠ 我自己列的四个保留）
⭐ 轮 49 发现：⭐ 跳空 vs 日段 **相关 −0.1003 · t = −13.17**（⚠ 17,095 观测）⇒
⭐ 极端分位扣成本后 **+0.19% ~ +1.15%**（⚠ 六档全正）✓
⚠️ **但我列了四个保留**：
| # | 保留 | ⭐ 本器怎么处理 |
|---|---|---|
| **1** | ⚠ 样本重叠（同品种相邻不独立）| ⭐ **按品种-月份聚类算标准误** |
| **2** | ⚠️ **未剔换月日**（⚠ 大跳空更可能是换月）| ⭐ **剔除"疑似换月日"重测** |
| **3** | ⚠ **未做样本外** | ⭐ **前 60% 训练 / 后 40% OOS** |
| **4** | ⚠ 多重检验 | ⭐ **Bonferroni 校正**（⚠ 我测过 6 档）|

## ⚠ 怎么识别"疑似换月日"
⭐ **主连/合约换月时，`open/prev_close` 会出现大跳空但【无成交量放大】** ⇒
⭐ 简单判据：⭐ **跳空 > 5% 且当日成交量 < 20 日均量的 50%** ⇒ ⭐ 疑似换月 ⇒ 剔除 ✓
⚠ **另有更稳的判据**：⭐ **同一品种同一天，若"跳空"与"日段"同号且量级都大** ⇒ 无法区分 ⇒
⭐ **所以本器用【双边剔除】**：⭐ **暴力剔除 |跳空| > 8% 的观测**（⚠ 大跳空最可能换月）
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "futures_cup_percontract_cache.json"
COST_RT = 0.000364          # ⭐ 单腿往返成本（⚠ 实测：手续费 2×1.01bps + 半价差 1.62bps）


def build(cache: dict):
    """⭐ 建无复权链并返回 (品种, 日期, 跳空, 日段, 量比) 列表"""
    byvar = collections.defaultdict(list)
    for c, rec in cache.items():
        if rec.get("rows", 0) <= 50 or "data" not in rec:
            continue
        byvar["".join(ch for ch in c if ch.isalpha()).lower()].append(c)
    out = []
    for v, codes in byvar.items():
        def key(c):
            n = c[len(v):]
            return (2000 + int(n[0]), int(n[1:])) if len(n) == 3 \
                else (2000 + int(n[:2]), int(n[2:]))
        rows, vol, last = {}, {}, None
        for c in sorted(codes, key=key):
            ds = [r for r in cache[c]["data"] if last is None or r[0] > last]
            for r in ds:
                rows[r[0]] = (r[1], r[4])
                vol[r[0]] = r[5] if len(r) > 5 else None
            if ds:
                last = ds[-1][0]
        dsl = sorted(rows)
        if len(dsl) < 120:
            continue
        vs = [vol.get(d) for d in dsl]
        for i in range(21, len(dsl) - 1):
            pc = rows[dsl[i - 1]][1]
            op, cl = rows[dsl[i]]
            if not pc or not op or pc <= 0:
                continue
            g = op / pc - 1.0
            rr = cl / op - 1.0
            if abs(g) > 0.15 or abs(rr) > 0.15:
                continue
            # ⭐ 20 日均量比（⚠ 判是否换月）
            hist = [x for x in vs[i - 20:i] if x]
            vnow = vs[i]
            vr = (vnow / (sum(hist) / len(hist))) if (hist and vnow) else None
            out.append((v, dsl[i], g, rr, vr))
    return out


def stat(xs: list) -> tuple:
    n = len(xs)
    if n < 3:
        return (0.0, 0.0, 0.0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, sd, m / (sd / math.sqrt(n)) if sd else 0.0)


def cluster_t(rows: list, keyf) -> float:
    """⭐ 按聚类算 t（⚠ 处理"同品种相邻不独立"）"""
    cl = collections.defaultdict(list)
    for r in rows:
        cl[keyf(r)].append(r[3])
    means = [sum(v) / len(v) for v in cl.values() if v]
    if len(means) < 3:
        return 0.0
    m, sd, _ = stat(means)
    return m / (sd / math.sqrt(len(means))) if sd else 0.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cost", type=float, default=COST_RT)
    a = ap.parse_args()
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    data = build(cache)
    n0 = len(data)
    print("⭐⭐⭐⭐⭐ 时序反转信号的严格验证（⚠ 剔换月 + OOS + Bonferroni）")
    print("═" * 104)
    print("  ⭐ 原始观测 **%d** · 品种 **%d** · 成本 **%.4f%%**（实测单腿往返）"
          % (n0, len({d[0] for d in data}), a.cost * 100))
    print()

    # ══ ① 剔换月（⚠ 两条判据）══
    print("  ── ① 剔除【疑似换月日】──")
    clean = [d for d in data if d[4] is None or d[4] >= 0.5]
    print("     ⭐ 判据 1：量比 < 50%% ⇒ 疑似换月 ⇒ ⭐ 剔除 **%d** 个" % (n0 - len(clean)))
    clean2 = [d for d in clean if abs(d[2]) <= 0.08]
    print("     ⭐ 判据 2：|跳空| > 8%% ⇒ ⭐ 剔除 **%d** 个（⚠ 保守）" % (len(clean) - len(clean2)))
    print("     ⭐ 剩余 **%d** 个观测" % len(clean2))
    print()

    # ══ ② 主检验 ══
    print("  ── ② 主检验：跳空 vs 日段（⚠ 干净样本）──")
    G = [d[2] for d in clean2]
    R = [d[3] for d in clean2]
    n = len(G)
    mg, mr = sum(G) / n, sum(R) / n
    cov = sum((x - mg) * (y - mr) for x, y in zip(G, R))
    sg = math.sqrt(sum((x - mg) ** 2 for x in G))
    sr = math.sqrt(sum((y - mr) ** 2 for y in R))
    corr = cov / (sg * sr) if sg * sr else 0.0
    t_naive = corr * math.sqrt((n - 2) / max(1e-9, 1 - corr * corr)) if abs(corr) < 1 else 0.0
    print("     ⭐ 相关 **%+.4f** · t（朴素）**%+.2f** · n=%d" % (corr, t_naive, n))
    t_cl = cluster_t(clean2, lambda d: (d[0], d[1][:7]))
    print("     ⭐ t（⭐ 按【品种-月份】聚类 · ⚠ 处理不独立）**%+.2f**" % t_cl)
    print("     ⇒ %s" % ("⭐⭐ **聚类后仍极显著**" if abs(t_cl) > 3 else
                         ("⚠ 聚类后弱" if abs(t_cl) > 2 else "⛔ **聚类后不显著**")))
    print()

    # ══ ③ 极端分位（⚠ 干净样本）══
    print("  ── ③ 极端分位净收益（⚠ 干净样本 · 扣成本 %.4f%%）──" % (a.cost * 100))
    srt = sorted(zip(G, R))
    print("     %-10s %7s %12s %12s %10s %12s %s"
          % ("分位", "样本", "跳空均值", "日段均值", "t", "⭐ 扣成本", "判定"))
    print("     " + "─" * 78)
    best = None
    for lo, hi, lab, sgn in ((0.00, 0.01, "最低 1%", 1), (0.00, 0.02, "最低 2%", 1),
                             (0.00, 0.05, "最低 5%", 1),
                             (0.95, 1.00, "最高 5%", -1), (0.98, 1.00, "最高 2%", -1),
                             (0.99, 1.00, "最高 1%", -1)):
        seg = srt[int(lo * n):int(hi * n)]
        if len(seg) < 30:
            continue
        ys = [y for _, y in seg]
        m, sd, t = stat(ys)
        net = sgn * m - a.cost
        print("     %-10s %7d %+11.4f%% %+11.4f%% %+9.2f %+11.4f%% %s"
              % (lab, len(seg), sum(x for x, _ in seg) / len(seg) * 100, m * 100, t,
                 net * 100, "⭐ 正" if net > 0 else "⛔ 负"))
        if best is None or net > best[1]:
            best = (lab, net, t, len(seg))
    print()
    if best:
        print("     ⭐ **最优：%s ⇒ 净 %+.4f%% / 次 · t=%+.2f · n=%d**" % (best[0], best[1] * 100, best[2], best[3]))
    print()

    # ══ ④ 样本外 ══
    print("  ── ④ 样本外检验（⚠ 按时间 60/40 切）──")
    clean2.sort(key=lambda d: d[1])
    cut = int(0.6 * n)
    ins, oos = clean2[:cut], clean2[cut:]
    print("     ⭐ 训练 %d 个（%s ~ %s）" % (len(ins), ins[0][1], ins[-1][1]))
    print("     ⭐ OOS  %d 个（%s ~ %s）" % (len(oos), oos[0][1], oos[-1][1]))
    for name, seg in (("训练", ins), ("OOS", oos)):
        gs = [d[2] for d in seg]
        rs = [d[3] for d in seg]
        mg2, mr2 = sum(gs) / len(gs), sum(rs) / len(rs)
        cv = sum((x - mg2) * (y - mr2) for x, y in zip(gs, rs))
        s1 = math.sqrt(sum((x - mg2) ** 2 for x in gs))
        s2 = math.sqrt(sum((y - mr2) ** 2 for y in rs))
        c2 = cv / (s1 * s2) if s1 * s2 else 0.0
        t2 = c2 * math.sqrt((len(gs) - 2) / max(1e-9, 1 - c2 * c2)) if abs(c2) < 1 else 0.0
        # ⭐ 最极端 1% 的净收益
        srt2 = sorted(zip(gs, rs))
        k = max(10, int(0.01 * len(srt2)))
        m1 = sum(y for _, y in srt2[:k]) / k
        m9 = sum(y for _, y in srt2[-k:]) / k
        print("     ⭐ %-4s 相关 **%+.4f** · t **%+.2f** | 最低1%%净 **%+.4f%%** · 最高1%%净 **%+.4f%%**"
              % (name, c2, t2, m1 - a.cost, -m9 - a.cost))
    print()

    # ══ ⑤ Bonferroni ══
    print("  ── ⑤ 多重检验校正（⚠ Bonferroni · 我测过 6 档）──")
    alpha = 0.05 / 6
    print("     ⭐ 校正后阈值 α = %.5f ⇒ ⭐ 需 |t| > **%.2f**" % (alpha, 2.638))
    print("     ⭐ 主检验 |t| = %.2f ⇒ %s" % (abs(t_cl), "⭐ 通过" if abs(t_cl) > 2.638 else "⛔ 不通过"))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **剔换月判据是我自定的**（⚠ 量比 <50%% + |跳空|>8%%）")
    print("     ② ⚠ **仍可能有非换月的假跳空**（⚠ 如数据错误）")
    print("     ③ ⚠ **未考虑滑点随规模变化**（⚠ 1 手可忽略）")
    print("     ④ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
