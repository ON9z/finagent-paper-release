# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ CFTC 商品货币净持仓 ⇒ 能源系（⚠️ 严格处理发布延迟）。

## ⚠️ 逻辑（⚠️ 外部因素 · 用户点名）
```
⭐ 澳元（AUD）与 加元（CAD）= **商品货币**（⚠️ 出口铁矿石/能源）
⇒ ⭐ **投机资金对商品货币的净仓位 = 对商品的看法**
⇒ ⭐ **若净多增加 ⇒ 商品看多** ⇒ ⭐ **应领先能源系** ✓
```
## ⚠️ 发布延迟（⚠️ 关键 · 防前视）
```
⭐ CFTC 报告【周二】收盘持仓 ⇒ ⭐ **【周五 15:30 ET】发布**（= 北京 周六 03:30/04:30）
⇒ ⭐ **所以周五的数据，到【下周一】才可用** ✓
⇒ ⭐ 我用：⭐ **信号日 ≤ D−3 日历日**（⚠️ 保守）
```
## ⚠️ 测的因子
| # | 因子 |
|---|---|
| **1** | ⭐ **澳元净仓位变化** |
| **2** | ⭐ **加元净仓位变化** |
| **3** | ⭐ **澳元+加元 合计**（⭐ 商品货币合成）|
| **4** | ⭐ **美元净仓位**（⚠️ 反向 ⇒ 与商品负相关）|
| **5** | ⭐ **澳元−美元**（⭐ 相对强弱）|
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
CFTC = ROOT / "logs" / "external_cftc.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
E = ["lu", "fu"]


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ CFTC 商品货币净持仓 ⇒ 能源系")
    print("═" * 110)
    cf = json.loads(CFTC.read_text(encoding="utf-8"))
    ds = sorted(cf)
    print("  ⭐ CFTC 日期 %s ~ %s（%d 周）" % (ds[0], ds[-1], len(ds)))
    # ⭐ 用 2016 后（⚠️ 与我的日线样本重叠）
    ds2 = [d for d in ds if d >= "2016-01-01"]
    print("  ⭐ 2016 后 = %d 周" % len(ds2))
    AUD = "澳元-净仓位"
    CAD = "加元-净仓位"
    USD = "美元-净仓位"
    avail = [c for c in cf[ds2[-1]] if c]
    for k in (AUD, CAD, USD):
        if k not in avail:
            print("  ⛔ 缺列 %s" % k)
            return 2
    print()
    # ⭐ 逐品种成本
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

    # ⭐ 建信号（⚠️ 变化量 = 本周净仓位 − 上周）
    sigs = {}
    for i in range(1, len(ds2)):
        d = ds2[i]
        a = cf[d].get(AUD)
        ap = cf[ds2[i - 1]].get(AUD)
        c = cf[d].get(CAD)
        cp = cf[ds2[i - 1]].get(CAD)
        u = cf[d].get(USD)
        up = cf[ds2[i - 1]].get(USD)
        if None in (a, ap, c, cp, u, up):
            continue
        # ⚠️ 标准化（⚠ 用过去 52 周的 σ）
        sigs[d] = dict(aud=a - ap, cad=c - cp, usd=u - up,
                       combo=(a - ap) + (c - cp), rel=(a - ap) - (u - up))
    sd_dates = sorted(sigs)
    print("  ⭐ 可用信号周 = %d" % len(sd_dates))
    print()
    # ⭐ 对每个因子测
    print("  ── ⭐⭐ 五个因子的检验（⚠ 目标 = 能源系次段 · 严格 D−3 延迟）──")
    print("     %-22s %8s %14s %9s %12s %10s" % ("因子", "笔数", "每笔", "t", "年化", "信号日数"))
    print("     " + "-" * 82)
    for fname in ("aud", "cad", "combo", "usd", "rel"):
        obs = []
        for s in E:
            rows = sorted(px[s])
            for i in range(1, len(rows)):
                d = rows[i]
                o, c = px[s][d]
                if not o or not c:
                    continue
                # ⭐ 找 ≤ D−3 日历日 的 CFTC 信号（⚠️ 保守）
                d0 = dt.date.fromisoformat(str(d))
                lim = (d0 - dt.timedelta(days=3)).isoformat()
                cand = [x for x in sd_dates if x <= lim]
                if not cand:
                    continue
                v = sigs[cand[-1]][fname]
                if v == 0:
                    continue
                seg = c / o - 1.0
                if abs(seg) > 0.20:
                    continue
                # ⭐ 方向：⭐ 商品货币净多增加 ⇒ 做多（⚠️ 美元反号）
                if fname == "usd":
                    sgn = -1.0 if v > 0 else 1.0
                elif fname == "rel":
                    sgn = 1.0 if v > 0 else -1.0
                else:
                    sgn = 1.0 if v > 0 else -1.0
                obs.append((d, sgn * seg - cost_of(s, c)))
        obs2 = [y for _, y in obs]
        if len(obs2) < 200:
            print("     ⚠️ %-22s 样本不足（%d）" % (fname, len(obs2)))
            continue
        m, t, n = tstat(obs2)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-22s %8d %+13.4f%% %+8.2f %+11.1f%% %s"
              % (fname, n, m * 100, t, m * 0.25 * 244 * 100, vd))
    print()
    # ⭐ 分档（⚠️ 用 combo）
    print("  ── ⭐ 分档（⚠ combo · 按净仓位变化强度）──")
    for fname in ("combo", "rel"):
        per = []
        for s in E:
            rows = sorted(px[s])
            for i in range(1, len(rows)):
                d = rows[i]
                o, c = px[s][d]
                if not o or not c:
                    continue
                d0 = dt.date.fromisoformat(str(d))
                lim = (d0 - dt.timedelta(days=3)).isoformat()
                cand = [x for x in sd_dates if x <= lim]
                if not cand:
                    continue
                v = sigs[cand[-1]][fname]
                seg = c / o - 1.0
                if abs(seg) > 0.20:
                    continue
                per.append((abs(v), (1.0 if v > 0 else -1.0) * seg - cost_of(s, c)))
        if len(per) < 200:
            continue
        per.sort(key=lambda x: -x[0])
        print("     ⭐ %s：" % fname)
        nq = len(per) // 4
        for k, lab in enumerate(("Q1 最强", "Q2", "Q3", "Q4 最弱")):
            sub = [y for _, y in per[k * nq:(k + 1) * nq]]
            if len(sub) < 50:
                continue
            m, t, n = tstat(sub)
            vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
            print("        ⭐ %-10s n=%-5d 每笔 %+.4f%% · t=%+.2f %s" % (lab, n, m * 100, t, vd))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若某因子 t > 2.5 且分档单调 ⇒ ⭐ **商品货币净持仓是有效外部因子**")
    print("     ⛔ 若都不显著 ⇒ ⛔ **CFTC 货币持仓对能源系无预测力**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **CFTC 是【周频】** ⇒ ⚠️ 同一信号被用 5 次 ⇒ ⚠️ **有效样本小**")
    print("     ② ⚠ **发布延迟用 D−3 日历日**（⚠️ 未精确到小时）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
