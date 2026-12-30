# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 钻井数 ⇒ 能源系（⚠️ 用户："等等！"⇒ 穷尽外部维度）。

## ⚠️ 逻辑（⚠️ 最直接的能源基本面）
```
⭐ **贝克休斯钻井数** = 美国活跃钻机数 ⇒ ⭐ **原油产量的【领先指标】**
⇒ ⭐ **钻井增 ⇒ 未来供给增 ⇒ 油价看跌** ⇒ ⭐ **能源系做空**
⇒ ⚠️ 发布：⭐ **每周五**（⚠️ 与我的日频策略契合）✓
```
## ⚠️ 严格处理
| # | 项 |
|---|---|
| **1** | ⭐ 发布延迟 = **D−3 日历日**（⚠️ 周五发布 ⇒ 下周一可用）|
| **2** | ⭐ 信号 = **钻井数变化**（⚠️ 水平有趋势 ⇒ 用变化）|
| **3** | ⭐ 分档 + 逐年 + 逐品种 |
⚠️ 数据只到 **2024-02-23** ⇒ ⚠️ 样本 2016~2024（⚠️ 8 年）
"""
from __future__ import annotations

import collections
import datetime as dt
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
RIG = ROOT / "logs" / "external_rig.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
E = ["lu", "fu"]
OIL = "美国石油钻井_钻井数"


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 钻井数 ⇒ 能源系")
    print("═" * 110)
    rig = json.loads(RIG.read_text(encoding="utf-8"))
    ds = sorted(rig)
    print("  ⭐ 钻井数据 %s ~ %s（%d 周）" % (ds[0], ds[-1], len(ds)))
    print("  ⚠️ ⚠️ **只到 2024-02-23** ⇒ 样本 2016~2024 ✓")
    lim = "2024-02-23"
    # ⭐ 信号 = 石油钻井变化
    sig = {}
    for i in range(1, len(ds)):
        d = ds[i]
        a = rig[d].get(OIL)
        ap = rig[ds[i - 1]].get(OIL)
        if a is None or ap is None:
            continue
        sig[d] = a - ap
    sd_dates = sorted(sig)
    print("  ⭐ 可用周 = %d · 变化分布：%s" % (
        len(sd_dates),
        " ".join("%+d:%d次" % (v, sum(1 for x in sig.values() if x == v))
                 for v in sorted(set(sig.values()))[:7])))
    print()
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    px = {}
    for s in E:
        px[s] = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
    mc.close()

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        tick = spec.get(s, (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    # ⭐ 观测
    obs = []
    for s in E:
        rows = sorted(px[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, c = px[s][d]
            if not o or not c or d > lim:
                continue
            d0 = dt.date.fromisoformat(str(d))
            dl = (d0 - dt.timedelta(days=3)).isoformat()
            cand = [x for x in sd_dates if x <= dl]
            if not cand:
                continue
            v = sig[cand[-1]]
            seg = c / o - 1.0
            if abs(seg) > 0.20:
                continue
            # ⭐ 钻井增 ⇒ 做空能源
            sgn = -1.0 if v > 0 else (1.0 if v < 0 else 0.0)
            if sgn == 0:
                continue
            obs.append((d, s, abs(v), sgn * seg - cost_of(s, c)))
    print("  ── ⭐ 基准（⚠ 钻井变化 ⇒ 能源系相反方向）──")
    ys = [y for _, _, _, y in obs]
    m, t, n = tstat(ys)
    print("     ⭐ n=%d · 每笔 %+.4f%% · t=**%+.2f**" % (n, m * 100, t))
    win = sum(1 for y in ys if y > 0) / n if n else 0
    print("     ⭐ 胜率 %.1f%%" % (win * 100))
    print()
    # ⭐ 分档
    print("  ── ⭐ 分档（⚠ 按 |钻井变化|）──")
    sb = sorted(obs, key=lambda x: -x[2])
    nq = len(sb) // 4
    for k, lab in enumerate(("Q1 变化最大", "Q2", "Q3", "Q4 变化最小")):
        sub = [x[3] for x in sb[k * nq:(k + 1) * nq]]
        if len(sub) < 30:
            continue
        m2, t2, n2 = tstat(sub)
        vd = "⭐⭐" if abs(t2) > 2.5 else ("⚠" if abs(t2) > 1.8 else "⛔")
        print("     ⭐ %-14s n=%-5d 每笔 %+.4f%% · t=%+.2f %s" % (lab, n2, m2 * 100, t2, vd))
    print()
    # ⭐ 逐年
    print("  ── ⭐ 逐年 ──")
    byy = collections.defaultdict(list)
    for d, s, a, y in obs:
        byy[d[:4]].append(y)
    pos = 0
    for y in sorted(byy):
        m2, t2, n2 = tstat(byy[y])
        if m2 > 0:
            pos += 1
        vd = "⭐⭐" if abs(t2) > 2.5 else ("⚠" if abs(t2) > 1.8 else "")
        print("     ⭐ %s n=%-5d 每笔 %+.4f%% · t=%+.2f %s" % (y, n2, m2 * 100, t2, vd))
    print("     ⭐ 逐年正：**%d / %d**" % (pos, len(byy)))
    print()
    # ⭐ 逐品种
    print("  ── ⭐ 逐品种 ──")
    byv = collections.defaultdict(list)
    for d, s, a, y in obs:
        byv[s].append(y)
    for s in sorted(byv):
        m2, t2, n2 = tstat(byv[s])
        vd = "⭐⭐" if abs(t2) > 2.5 else ("⚠" if abs(t2) > 1.8 else "⛔")
        print("     ⭐ %-5s n=%-5d 每笔 %+.4f%% · t=%+.2f %s" % (s, n2, m2 * 100, t2, vd))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若 t > 2.5 且分档单调且逐年多数正 ⇒ ⭐ **钻井数是有效外部因子**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **数据只到 2024-02** ⇒ 2024~2026 未验证")
    print("     ② ⚠ **钻井变化多为 0/-1/+1** ⇒ 信号弱（⚠️ 我只看符号）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
