# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 反向检验：⭐ 一致为负的因子 ⇒ 反过来做是不是正？

## 为什么（⚠ 用户的批评 + 重审发现）
| # | 重审发现 |
|---|---|
| **1** | ⚠️ **carry 近似**：⭐ **全样本 t=−6.84 · ⚠️ 11 年全负 · 4 个 3 年段全负** |
| **2** | ⚠️ **时序动量**：⭐ **全样本 t=−7.53 · 11 年里 1 年为正 · 3 年段单调恶化（−0.004 ⇒ −0.081）** |
⇒ ⭐⭐ **即：⭐ 这两个因子【稳定为负】⇒ ⭐ 那【反向】就是【稳定为正】** ✓
⚠️ **而"稳定为负"比"随机"更可信**（⚠ 因为它有系统性）✓

## ⚠ 本器做什么
```
⭐ ① 把 ②③【反号】⇒ 测是否【显著正】
⭐ ② 逐品种 + 逐年 + 3 年段（⚠ 同上一轮的粒度）
⭐ ③ ⭐ **重点看【近 2~3 年】**（⚠ 这才是我们要交易的时段）
```
"""
from __future__ import annotations

import argparse
import collections
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.000364
EXCL = ("IC", "IF", "IH", "T", "TF", "TS", "TL")


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 800 "
        "ORDER BY c DESC")]
    syms = [s for s in syms if s not in EXCL]
    series = {}
    for s in syms:
        rows = list(conn.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
        ser, prev = {}, None
        for d, o, c in rows:
            if c and prev:
                ser[d] = dict(o=o, c=c, pc=prev)
            prev = c if c else prev
        series[s] = ser
    conn.close()
    print("⭐⭐⭐⭐⭐ 反向检验：一致为负的因子反过来做")
    print("═" * 104)

    def f_carry_rev(s, ser):
        """⭐ 反向 carry：⚠ 价格高于 60 日均值 ⇒ 做多（⚠ 原为做空）"""
        ds = sorted(ser)
        out = []
        for i in range(60, len(ds) - 1):
            d, nd = ds[i], ds[i + 1]
            w = [ser[ds[k]]["c"] for k in range(i - 60, i)]
            ma = sum(w) / len(w)
            if not ma or nd not in ser or not ser[nd]["o"]:
                continue
            dev = ser[d]["c"] / ma - 1.0
            side = 1.0 if dev > 0.02 else (-1.0 if dev < -0.02 else 0.0)
            if not side:
                continue
            out.append((d, side * (ser[nd]["c"] / ser[nd]["o"] - 1.0) - COST))
        return out

    def f_mom_rev(s, ser):
        """⭐ 反向动量（=反转）：⚠ 过去 20 日涨 ⇒ 做空"""
        ds = sorted(ser)
        out = []
        for i in range(21, len(ds) - 1):
            d, nd = ds[i], ds[i + 1]
            mom = ser[d]["c"] / ser[ds[i - 20]]["c"] - 1.0
            side = -1.0 if mom > 0.03 else (1.0 if mom < -0.03 else 0.0)
            if not side or nd not in ser or not ser[nd]["o"]:
                continue
            out.append((d, side * (ser[nd]["c"] / ser[nd]["o"] - 1.0) - COST))
        return out

    def f_mom_rev_strong(s, ser):
        """⭐ 反向动量（⚠ 更强阈值 ±6%）"""
        ds = sorted(ser)
        out = []
        for i in range(21, len(ds) - 1):
            d, nd = ds[i], ds[i + 1]
            mom = ser[d]["c"] / ser[ds[i - 20]]["c"] - 1.0
            side = -1.0 if mom > 0.06 else (1.0 if mom < -0.06 else 0.0)
            if not side or nd not in ser or not ser[nd]["o"]:
                continue
            out.append((d, side * (ser[nd]["c"] / ser[nd]["o"] - 1.0) - COST))
        return out

    for fname, fn in (("① 反向 carry（60日均值偏离反转）", f_carry_rev),
                      ("② 反向动量（±3%）", f_mom_rev),
                      ("③ 反向动量（±6%，更强）", f_mom_rev_strong)):
        allrows, bys = [], collections.defaultdict(list)
        for s in syms:
            r = fn(s, series[s])
            allrows += r
            bys[s] = r
        mu, t, n = st([x[1] for x in allrows])
        print("  ══ %s ══" % fname)
        print("     ⭐ 全样本：净 **%+.4f%%** · t **%+.2f** · n=%d ⇒ %s"
              % (mu * 100, t, n, "⭐⭐ **显著正**" if t > 2.5 else
                 ("⚠ 弱正" if t > 1.5 else ("⛔ 不显著" if abs(t) <= 2 else "⛔ 负"))))
        # ⭐ 逐年
        byy = collections.defaultdict(list)
        for d, v in allrows:
            byy[d[:4]].append(v)
        yrows = [(y, *st(v)) for y, v in byy.items() if len(v) >= 30]
        ypos = sum(1 for _, m2, _, _ in yrows if m2 > 0)
        print("     ⭐ 逐年：%d 年 · ⭐ **正 %d** · |t|>2.5 的 %d 年"
              % (len(yrows), ypos, sum(1 for r in yrows if abs(r[2]) > 2.5)))
        # ⭐ 3 年段
        byseg = collections.defaultdict(list)
        for d, v in allrows:
            y = int(d[:4])
            k = "2016-2018" if y <= 2018 else ("2019-2021" if y <= 2021 else
                                               ("2022-2024" if y <= 2024 else "2025-2026"))
            byseg[k].append(v)
        print("     ⭐ 3 年段：%s" % " · ".join(
            "%s:%+.3f%%(t=%+.1f)" % (k, st(v)[0] * 100, st(v)[1])
            for k, v in sorted(byseg.items())))
        # ⭐ 逐品种
        rows = [(s, *st([x[1] for x in v])) for s, v in bys.items()
                if len(v) >= 30 and st([x[1] for x in v])[2] >= 30]
        pos = sum(1 for _, m2, _, _ in rows if m2 > 0)
        print("     ⭐ 逐品种：%d 个 · ⭐ **正 %d（%.0f%%）** · |t|>2.5 的 %d 个"
              % (len(rows), pos, 100.0 * pos / len(rows) if rows else 0,
                 sum(1 for r in rows if abs(r[2]) > 2.5)))
        # ⭐ 近 2 年
        recent = [v for d, v in allrows if d >= "2025-01-01"]
        if recent:
            m4, t4, n4 = st(recent)
            print("     ⭐ **近 2 年（2025~2026）**：净 %+.4f%% · t **%+.2f** · n=%d" % (m4 * 100, t4, n4))
        print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① carry 是 60 日均值偏离的近似而非真实期限结构")
    print("     ② ⚠ **单腿 · 未做多空对冲**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
