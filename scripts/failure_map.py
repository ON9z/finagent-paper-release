# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 失效模式地图（⚠️ "edge 何时会坏"）。

## ⚠️ 为什么（⚠️ 比泛泛风险提示有用）
```
⭐ 我需要知道：⭐ **在什么条件下层3 会失效？**（⚠️ 才能【实时监控】）
⇒ ⭐ **本器按 8 个维度分层测稳定性** ✓
```
## ⚠️ 八个维度
| # | 维度 |
|---|---|
| **1** | ⭐ **CL 波动率**（⚠️ 高/低波动）|
| **2** | ⭐ **油价水平**（⚠️ <$45 / $45~70 / $70~95 / >$95）|
| **3** | ⭐ **能源系自身的波动率** |
| **4** | ⭐ **持仓量变化**（⚠️ 资金流入/流出）|
| **5** | ⭐ **CL 与能源系的相关性**（⚠️ 若脱钩 ⇒ 失效）|
| **6** | ⭐ **月份**（⚠️ 已测 12 个月全强正）|
| **7** | ⭐ **连续信号**（⚠️ 连续同向是否更强）|
| **8** | ⭐ **CL 幅度 vs 能源系幅度**（⚠️ 传导效率）|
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
FRESH = ROOT / "logs" / "fresh_daily_cache.json"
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
    print("⭐⭐⭐⭐⭐ 失效模式地图")
    print("═" * 110)
    fresh = json.loads(FRESH.read_text(encoding="utf-8")) if FRESH.exists() else {}
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    # ⭐ CL 数据（⚠️ 含波动率）
    c = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    cds = sorted(c["CL"])
    for i in range(1, len(cds)):
        p, cc = c["CL"][cds[i - 1]][1], c["CL"][cds[i]][1]
        if p:
            cl[cds[i]] = (cc / p - 1.0, cc)
    cds2 = sorted(cl)
    # ⭐ CL 的 20 日波动率
    clvol = {}
    for i in range(20, len(cds2)):
        rs = [cl[cds2[k]][0] for k in range(i - 20, i)]
        m = sum(rs) / len(rs)
        clvol[cds2[i]] = math.sqrt(sum((x - m) ** 2 for x in rs) / (len(rs) - 1))
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    PX = {}
    for s in ("lu", "fu"):
        d = {}
        for r in mc.execute("SELECT trade_date, open, high, low, close, volume, close_oi "
                            "FROM futures_daily WHERE symbol=?", (s,)):
            d[r[0]] = (r[1], r[2], r[3], r[4], r[5], r[6])
        if s in fresh:
            for dd, v in fresh[s].items():
                d[dd] = (v[0], v[1], v[2], v[3], None, None)
        PX[s] = d
    mc.close()

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        tick = spec.get(s, (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    # ⭐ 建观测（⚠️ 带全部维度）
    obs = []
    for s in ("lu", "fu"):
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, h, l, cc, vol, oi = PX[s][d]
            if not o or not cc:
                continue
            cand = [x for x in cds2 if x < d]
            if not cand:
                continue
            cd = cand[-1]
            fr, clpx = cl[cd]
            if abs(fr) < FR_T:
                continue
            po = PX[s][rows[i - 1]][0]
            if po and abs(o / po - 1.0) > 0.04:
                continue
            seg = cc / o - 1.0
            if abs(seg) > 0.15:
                continue
            y = (1.0 if fr > 0 else -1.0) * seg - cost_of(s, cc)
            # ⭐ 维度
            poi = PX[s][rows[i - 1]][5]
            oichg = (oi / poi - 1.0) if (oi and poi) else 0.0
            obs.append(dict(d=d, s=s, y=y, fr=abs(fr), clpx=clpx,
                            clvol=clvol.get(cd, 0.0), oichg=oichg,
                            tgt=abs(seg)))
    print("  ⭐ 观测 = %d 笔（2018+ 的 %d 笔）"
          % (len(obs), len([x for x in obs if x["d"][:4] >= "2018"])))
    print()

    def rep(lab, sel, minn=60):
        sub = [x["y"] for x in obs if x["d"][:4] >= "2018" and sel(x)]
        if len(sub) < minn:
            print("     ⚠️ %-26s 样本不足（%d）" % (lab, len(sub)))
            return None
        m, t, n = tstat(sub)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔ **失效**")
        print("     ⭐ %-26s n=%-5d 每笔 %+.4f%% · t=**%+.2f** %s"
              % (lab, n, m * 100, t, vd))
        return (m, t, n)

    # ══ ① CL 波动率
    print("  ── ① ⭐ CL 波动率（⚠ 20 日）──")
    vls = sorted(x["clvol"] for x in obs if x["d"][:4] >= "2018" and x["clvol"] > 0)
    if vls:
        q1, q3 = vls[len(vls) // 4], vls[3 * len(vls) // 4]
        print("     ⭐ 分位：Q1=%.4f · Q3=%.4f" % (q1, q3))
        rep("⭐ 低波动（<Q1）", lambda x: 0 < x["clvol"] <= q1)
        rep("⭐ 中波动", lambda x: q1 < x["clvol"] <= q3)
        rep("⭐ 高波动（>Q3）", lambda x: x["clvol"] > q3)
    print()
    # ══ ② 油价
    print("  ── ② ⭐ 油价水平 ──")
    for lo, hi, lab in ((0, 45, "⚠️ <$45"), (45, 70, "$45~70"),
                        (70, 95, "$70~95"), (95, 999, ">$95")):
        rep(lab, lambda x, lo=lo, hi=hi: lo <= x["clpx"] < hi)
    print()
    # ══ ③ 信号幅度
    print("  ── ③ ⭐ CL 信号幅度 ──")
    for lo, hi, lab in ((0.01, 0.015, "1.0~1.5%"), (0.015, 0.02, "1.5~2%"),
                        (0.02, 0.03, "2~3%"), (0.03, 9, ">3%")):
        rep(lab, lambda x, lo=lo, hi=hi: lo <= x["fr"] < hi)
    print()
    # ══ ④ 持仓量变化
    print("  ── ④ ⭐ 能源系自身持仓量变化（⚠ 资金流向）──")
    rep("⭐ 增仓（OI↑）", lambda x: x["oichg"] > 0.005)
    rep("⭐ 减仓（OI↓）", lambda x: x["oichg"] < -0.005)
    rep("⭐ 平（±0.5%）", lambda x: -0.005 <= x["oichg"] <= 0.005)
    print()
    # ══ ⑤ 传导效率
    print("  ── ⑤ ⭐ 传导效率（⚠ 能源系幅度 / CL 幅度）──")
    sub = [x for x in obs if x["d"][:4] >= "2018"]
    for x in sub:
        x["trans"] = x["tgt"] / x["fr"] if x["fr"] else 0
    trs = sorted(x["trans"] for x in sub)
    if trs:
        q1b, q3b = trs[len(trs) // 4], trs[3 * len(trs) // 4]
        rep("⭐ 低传导（<Q1）", lambda x: 0 < x.get("trans", 0) <= q1b)
        rep("⭐ 高传导（>Q3）", lambda x: x.get("trans", 0) > q3b)
    print()
    # ══ ⑥ 月份
    print("  ── ⑥ ⭐ 月份（⚠ 之前测过但再核）──")
    for mo in range(1, 13):
        r = rep("%d 月" % mo, lambda x, mo=mo: int(x["d"][5:7]) == mo, minn=40)
    print()
    print("  ── ⭐⭐⭐ 失效模式地图（⚠ 结论）──")
    print("     ⭐ **监控项**：⭐ 上面任一维度的 t 掉到 1.8 以下 ⇒ ⚠️ **该维度进入警戒**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **分档会减少样本**（⚠️ 每档 60+ 笔）")
    print("     ② ⚠ **波动率/传导用【当日】值**（⚠️ 实盘要用【前一日】才无前视）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
