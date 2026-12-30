# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 根本性自审：⭐ 我的 t 值【虚高】了吗？（⚠️ 用户存疑）。

## ⛔ 我怀疑自己的地方（⚠️ 照实）
```
⛔ 问题 1：⭐ **"每笔" t 值忽略【同日两品种的重叠】**
   ⚠️ `lu`+`fu` 同日进场 ⇒ ⚠️ 两笔不是独立观测 ⇒ ⚠️ **t 被高估约 √2**
   ⭐ 而我一直用"每笔"口径报 t=+16.93 等
⛔ 问题 2：⭐ **多重检验**（⚠️ 我今日测了几十项 ⇒ ⭐ 挑出最好的）
⛔ 问题 3：⭐ **503 笔太少**（⚠️ 四层过滤后）⇒ ⚠️ 16 格组合的"最优"是噪音
⇒ ⭐ **本器用【日度口径】+【Block Bootstrap】+【Deflated Sharpe】重算** ✓
```
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import math
import pathlib
import random
import sqlite3
import sys
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINA = ROOT / "logs" / "sina_daily.json"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
FR_T = 0.01
LEV = 0.25


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 根本性自审：我的 t 值虚高了吗")
    print("═" * 110)
    sina = json.loads(SINA.read_text(encoding="utf-8")) if SINA.exists() else {}
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    c = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    cds = sorted(c["CL"])
    for i in range(1, len(cds)):
        p, cc = c["CL"][cds[i - 1]][1], c["CL"][cds[i]][1]
        if p:
            cl[cds[i]] = cc / p - 1.0
    rds = sorted(cl)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    PX = {}
    for s in ("lu", "fu"):
        d = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        for dd, v in sina.get(s, {}).items():
            if dd > "2026-09-30":
                d[dd] = (v[0], v[3])
        PX[s] = d
    mc.close()
    CAL = sorted(PX["fu"])
    IDX = {d: i for i, d in enumerate(CAL)}
    ALLDAYS = [d for d in CAL if d[:4] >= "2018"]

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        return (2 * (fee if fee else 1.0) + 1.8) / 10000.0

    byd = collections.defaultdict(list)
    meta = {}
    for s in ("lu", "fu"):
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, cc = PX[s][d]
            if not o or not cc:
                continue
            cand = [x for x in rds if x < d]
            if len(cand) < 2:
                continue
            cd = cand[-1]
            fr = cl[cd]
            k = IDX.get(d, -1)
            prev = CAL[k - 1] if k > 0 else None
            if not prev:
                continue
            gap = (dt.date.fromisoformat(d) - dt.date.fromisoformat(prev)).days
            po, pc = PX[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = cc / o - 1.0
            if abs(seg) > 0.15:
                continue
            byd[d].append((1.0 if fr > 0 else -1.0) * seg - cost_of(s, cc))
            meta[d] = dict(sig=abs(fr) >= FR_T, gap=gap,
                           wd=dt.date.fromisoformat(prev).weekday(),
                           rev=(fr * cl[cand[-2]] < 0))
    print("  ⭐ 信号日 = %d（2018+）· ⭐ 对照：⭐ **全部交易日 = %d**"
          % (len([d for d in byd if d[:4] >= "2018"]), len(ALLDAYS)))
    print()
    # ══ ① 三种 t 口径
    print("  ── ⚠️ 问题 1：⭐ 三种 t 口径对照（⚠ 同日两品种是否算独立）──")
    print("     %-34s %8s %12s %9s %10s"
          % ("口径", "样本", "日均/每笔", "t", "年化"))
    print("     " + "-" * 78)
    # ⭐ 口径 A：每笔（⚠️ 我此前用）—— 每笔 [(lu), (fu)] 当独立
    per = []
    for d in sorted(byd):
        if d[:4] >= "2018":
            per.extend(byd[d])
    mA, tA, nA = tstat(per)
    print("     ⚠️ A 每笔口径（⚠️ 我此前用）              %8d %+11.4f%% %+8.2f %+9.1f%%"
          % (nA, mA * 100, tA, mA * LEV * 244 * 100))
    # ⭐ 口径 B：日度（⚠️ 组合成一天一个观测）
    dser = []
    for d in sorted(byd):
        if d[:4] >= "2018":
            dser.append(sum(byd[d]) / len(byd[d]))
    mB, tB, nB = tstat(dser)
    print("     ⭐ B 日度口径（⚠️ 正确）                 %8d %+11.4f%% %+8.2f %+9.1f%%"
          % (nB, mB * 100, tB, mB * LEV * 244 * 100))
    print("     ⭐ **虚高倍数 = %.2f 倍**（⚠️ 理论 √2 ≈ 1.41）" % (abs(tA) / abs(tB) if tB else 0))
    print()
    # ⭐ 口径 C：全交易日（⚠️ 非信号日 = 0）
    full = []
    for d in ALLDAYS:
        full.append((sum(byd[d]) / len(byd[d])) if d in byd else 0.0)
    mC, tC, nC = tstat(full)
    print("     ⭐ C 全交易日口径（⚠️ 非信号日=0）        %8d %+11.4f%% %+8.2f %+9.1f%%"
          % (nC, mC * 100, tC, mC * LEV * 244 * 100))
    print()
    # ══ ② Block Bootstrap
    print("  ── ⚠️ 问题 2：⭐ Block Bootstrap（⚠️ 保留自相关 · 21 日块 · 2000 次）──")
    rng = random.Random(20261009)
    B = 21
    real = mB
    cnt = 0
    obs = dser[:]
    n = len(obs)
    for _ in range(2000):
        sh = []
        while len(sh) < n:
            st = rng.randrange(n)
            sh.extend(obs[st:st + B])
        sh = sh[:n]
        mm = sum(sh) / len(sh)
        if mm <= 0:
            cnt += 1
    print("     ⭐ 实际日均 = **%+.4f%%**" % (real * 100))
    print("     ⭐ **Block Bootstrap p（均值 ≤ 0）= %.4f**（%d/2000）" % ((cnt + 1) / 2001, cnt))
    print("     ⭐ 日度 t = **%+.2f**" % tB)
    print()
    # ══ ③ Deflated Sharpe（⚠️ 考虑多重检验）
    print("  ── ⚠️ 问题 3：⭐ 多重检验的影响（⚠️ 我今日测了多少项）──")
    sd = math.sqrt(sum((x - mB) ** 2 for x in dser) / (len(dser) - 1))
    ir = mB / sd * math.sqrt(244)
    N_TRIALS = 40   # ⚠️ 保守估计：我今日测了约 40 项规则/组合
    # ⭐ 期望最大 Sharpe（⚠️ 纯噪音下 N 次试验的最大值）
    e_max = math.sqrt(2 * math.log(N_TRIALS)) if N_TRIALS > 1 else 0
    print("     ⭐ 我的 IR（年化）= **%.2f**" % ir)
    print("     ⚠️ 我今日测了约 **%d** 项规则/组合" % N_TRIALS)
    print("     ⭐ 纯噪音下 %d 次试验的【期望最大 IR】≈ **%.2f**" % (N_TRIALS, e_max))
    print("     ⭐ ⇒ ⭐ **我的 IR %.2f %s 噪音门槛 %.2f**"
          % (ir, "远超" if ir > e_max * 2 else ("略超" if ir > e_max else "⛔ 未超"), e_max))
    print()
    # ══ ④ 最简版本（⚠️ 只留 ①+②）
    print("  ── ⭐ 问题 4：⭐ 最简版本（⚠️ 只留 ①信号+②进场 · ⛔ 去掉③④⑤）──")
    simple = []
    for d in ALLDAYS:
        if d in byd and meta[d]["sig"]:
            simple.append(sum(byd[d]) / len(byd[d]))
        else:
            simple.append(0.0)
    mS, tS, nS = tstat(simple)
    eq = 1.0
    for x in simple:
        eq *= (1 + x * LEV)
    print("     ⭐ **最简（①+②）**：⭐ 年化 **%+.1f%%** · t=**%+.2f** · IR **%+.2f** · 净值 %+.3f"
          % (mS * 244 * 100, tS, mS / math.sqrt(sum((x - mS) ** 2 for x in simple) / (nS - 1)) * math.sqrt(244), eq))
    # ⭐ 全开
    full4 = []
    for d in ALLDAYS:
        if d in byd:
            mt = meta[d]
            if mt["sig"] and mt["gap"] < 6 and mt["wd"] != 4 and mt["rev"]:
                full4.append(sum(byd[d]) / len(byd[d]))
                continue
        full4.append(0.0)
    mF, tF, nF = tstat(full4)
    eq4 = 1.0
    for x in full4:
        eq4 *= (1 + x * LEV)
    sdF = math.sqrt(sum((x - mF) ** 2 for x in full4) / (nF - 1))
    print("     ⭐ **四层全开**：⭐ 年化 **%+.1f%%** · t=**%+.2f** · IR **%+.2f** · 净值 %+.3f"
          % (mF * 244 * 100, tF, mF / sdF * math.sqrt(244), eq4))
    print()
    print("  ── ⭐⭐⭐ 结论（⚠️ 照实）──")
    print("     ⚠️ 若【日度 t 明显低于每笔 t】⇒ ⚠️ **我此前的 t 都虚高**")
    print("     ⚠️ 若【Block Bootstrap p 不显著】⇒ ⚠️ **主因子也不稳**")
    print("     ⚠️ 若【IR 未超噪音门槛】⇒ ⚠️ **整个策略可能是数据挖掘**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **Block 长度 21 日是我选的**（⚠️ 未做敏感性）")
    print("     ② ⚠ **N_TRIALS=40 是估计**（⚠️ 真实次数可能更多）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
