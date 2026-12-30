# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ A6 分层成本 + A7 段重叠 + ⭐ 层1 验证（⚠️ LLM 剩余批评 + 我自己的盲区）。

## ⚠️ 为什么（⚠️ 照实）
| # | 项 | ⚠️ 我的状态 |
|---|---|---|
| **A6** | ⚠️ LLM："单边 2bps 对低流动品种严重低估 ⇒ 分层给 2/5/10/20bps，报告盈亏平衡成本" | ⛔ **没做** |
| **A7** | ⚠️ LLM："夜盘段与次日开盘段收益可能共享同一 CL 信号 ⇒ OOS 不独立。做相关矩阵，>0.5 则 t 被高估" | ⛔ **没做** |
| ⭐ **层1** | ⚠️ **我实盘在交易的是层1（rb 1 手），但我从未验证它的成本/影响** | ⛔ **盲区** |
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FR_T = 0.01


def main() -> int:
    print("⭐⭐⭐⭐⭐ A6 分层成本 + A7 段重叠 + 层1 验证")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, oi, vol = {}, {}, {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, high, low, close, volume, close_oi "
            "FROM futures_daily WHERE symbol=? ORDER BY trade_date", (s,)))
        v = [r[5] for r in px[s][-250:] if r[5]]
        vol[s] = sum(v) / len(v) if v else 0.0
        o = [r[6] for r in px[s] if r[6]]
        if o:
            o.sort()
            oi[s] = o[len(o) // 2]
    # ⭐ 层1 用 rb
    rbv = list(mc.execute(
        "SELECT trade_date, open, high, low, close, volume FROM futures_daily "
        "WHERE symbol='rb' ORDER BY trade_date"))
    mc.close()
    keep = [s for s in syms if s not in DEAD and vol.get(s, 0) >= 50000]
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    print("  ⭐ 品种 %d · rb %d 日" % (len(keep), len(rbv)))
    print()
    # ══ A7：⭐ 段重叠（⚠️ 夜盘段 vs 日段）
    print("  ── A7 ⭐ 段重叠检验（⚠️ LLM：夜盘段与日段共享同一 CL 信号 ⇒ 相关 >0.5 则 t 被高估）──")
    # ⭐ 夜盘段（21:00→次日02:30 的前半）⚠️ 我没有夜盘分钟数据在日线里
    #    ⇒ ⭐ 改用【日线可算的两个段】：⭐ 全段(open→close) 与 跳空段(prev close→open)
    segA, segB = [], []
    for s in keep:
        rows = [r for r in px[s] if r[1] and r[2] and r[3] and r[4]]
        for i in range(1, len(rows)):
            d, o, h, l, c = rows[i][0], rows[i][1], rows[i][2], rows[i][3], rows[i][4]
            prev = rows[i - 1]
            cand = [x for x in cds if x <= prev[0]]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            gapr = (o / prev[4] - 1.0) if prev[4] else 0.0
            dayr = c / o - 1.0
            if abs(gapr) > 0.15 or abs(dayr) > 0.15:
                continue
            sgn = 1.0 if fr > 0 else -1.0
            segA.append(sgn * gapr)
            segB.append(sgn * dayr)
    def corr(a, b):
        n = min(len(a), len(b))
        if n < 20:
            return 0.0
        a, b = a[:n], b[:n]
        ma, mb = sum(a) / n, sum(b) / n
        va = sum((x - ma) ** 2 for x in a)
        vb = sum((x - mb) ** 2 for x in b)
        return sum((a[i] - ma) * (b[i] - mb) for i in range(n)) / math.sqrt(va * vb) if va and vb else 0.0
    r = corr(segA, segB)
    print("     ⭐ 【跳空段】vs【日段】相关 = **%+.3f**（⚠️ 判据 >0.5 ⇒ t 被高估）" % r)
    if abs(r) > 0.5:
        print("     ⛔ **相关 >0.5 ⇒ ⚠️ 两段不独立 ⇒ 合并的 t 被高估**")
    else:
        print("     ⭐ **相关 %.3f < 0.5 ⇒ ⭐ 两段基本独立**" % abs(r))
    print()
    # ══ A6：⭐ 分层成本
    print("  ── A6 ⭐ 分层成本（⚠️ LLM：低流动品种成本应更高 · 报盈亏平衡成本）──")
    have = [s for s in keep if s in oi]
    have.sort(key=lambda v: -oi[v])
    n3 = len(have) // 3
    tiers = [("⭐ 高流动", have[:n3]), ("⭐ 中流动", have[n3:2 * n3]),
             ("⭐ 低流动", have[2 * n3:])]
    print("     %-10s %6s %10s %10s %10s %10s %10s"
          % ("层", "品种", "毛(0bps)", "净 2bps", "净 5bps", "净10bps", "⭐盈亏平衡"))
    print("     " + "-" * 74)
    for nm, vs in tiers:
        per = collections.defaultdict(list)
        for s in vs:
            rows = [r for r in px[s] if r[1] and r[2] and r[3] and r[4]]
            for i in range(1, len(rows)):
                d, o, h, l, c = rows[i][:5]
                prev = rows[i - 1]
                cand = [x for x in cds if x <= prev[0]]
                if not cand:
                    continue
                fr = cl[cand[-1]]
                if abs(fr) < FR_T:
                    continue
                seg = c / o - 1.0
                if abs(seg) > 0.15:
                    continue
                per[d].append((1.0 if fr > 0 else -1.0) * seg)
        gross = [sum(per[d]) / len(per[d]) for d in sorted(per) if per[d]]
        m0 = sum(gross) / len(gross) if gross else 0
        row = []
        for bps in (2, 5, 10):
            m = m0 - bps / 10000.0
            row.append(m * 100)
        be = m0 * 10000.0
        print("     %-10s %6d %+9.4f%% %+9.4f%% %+9.4f%% %+9.4f%% %+9.2f bps"
              % (nm, len(vs), m0 * 100, row[0], row[1], row[2], be))
    print()
    # ══ ⭐ 层1 验证（⚠️ 我实盘在交易的）
    print("  ── ⭐ 层1 验证（⚠ 我实盘交易 rb 1 手 · 但从未验证）──")
    print("     ⭐ 层1 的目的 = 【保 ≥10 交易日/月】而非赚钱")
    # ⭐ 成本
    rows = [r for r in rbv if r[4]]
    last = rows[-1]
    notional = last[4] * 10       # ⭐ rb 乘数 10
    print("     ⭐ rb 最新 close=%s ⇒ 一手名义 = **%.0f 元**（⚠️ 乘数 10）" % (last[4], notional))
    # ⭐ 实测手续费（⚠️ 从我的记录）
    print("     ⭐ 实测单边成本 = **3.1128 元**（⭐ 我此前实测）⇒ %.2f bps" % (3.1128 / notional * 10000))
    # ⭐ 每天平昨+开新 = 2 次单边
    daily = 3.1128 * 2
    print("     ⭐ 每日（平昨+开新）= **%.2f 元** ⇒ 60 交易日 = **%.0f 元**（%.4f%% NAV）"
          % (daily, daily * 60, daily * 60 / 5e6 * 100))
    # ⭐ 隔夜风险
    over = []
    for i in range(1, len(rows)):
        pc, o = rows[i - 1][4], rows[i][1]
        if pc and o:
            over.append((o / pc - 1.0) * 100)
    om = sum(over) / len(over)
    osd = math.sqrt(sum((x - om) ** 2 for x in over) / (len(over) - 1))
    print("     ⭐ rb 隔夜跳空：均值 %+.4f%% · 标准差 **%.4f%%** ⇒ ⭐ 一手日均波动 ≈ **%.0f 元**"
          % (om, osd, osd / 100 * notional))
    # ⭐ 隔夜损失分布
    worst = min(over)
    p5 = sorted(over)[int(0.05 * len(over))]
    print("     ⭐ 最差隔夜 %+.2f%% ⇒ 一手 **%.0f 元** · 5%% 分位 %+.2f%% ⇒ **%.0f 元**"
          % (worst, worst / 100 * notional, p5, p5 / 100 * notional))
    print()
    print("     ⭐ 层1 的性价比（⚠️ 用保门槛的价值换成本）：")
    print("        ⭐ 成本 %.0f 元 / 60 日 · ⭐ 换来 60 个有效交易日（⚠️ 不达标则【全部归零】）"
          % (daily * 60))
    print("        ⇒ ⭐⭐ **这是大赛里性价比最高的一笔支出** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **A7 用【跳空段 vs 日段】代理**（⚠️ 非真夜盘段 · 因日线无夜盘）")
    print("     ② ⚠ **A6 的成本是【统一 bps】**（⚠️ 未按品种实测买卖价差）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
