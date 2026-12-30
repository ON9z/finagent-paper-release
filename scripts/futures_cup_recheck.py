# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 重审所有"判负"因子：⭐ 逐品种 + 逐段时间（⛔ 不再用全样本平均判负）。

## 为什么（⚠ 用户的批评）
⛔ **我此前判负的方式 = 【全样本平均 t】** ⇒ ⚠️ **而 σ 归一的翻案证明：**
| 教训 | 数据 |
|---|---|
| ⚠️ **全样本平均会抹平条件有效性** | 跳空反转：全样本 t=+1.74 ⇒ ⭐ **σ 归一后 t=+13.46** |
| ⚠️ **"符号反转"是条件有效的证据** | 跳空：训练 t=0.77 / OOS t=−4.60 |
⇒ ⭐⭐ **所以必须把【所有判负的因子】用【逐品种 × 逐段时间】重审** ✓

## ⚠ 重审清单（⚠ 我此前判负的）
| # | 因子 | 我此前的结论 |
|---|---|---|
| **1** | ⭐ **横截面日内反转** | ⛔ 净负（三条路径）|
| **2** | ⭐ **carry / 期限结构** | ⛔ t=−2.09 · OOS 符号反 |
| **3** | ⭐ **会员持仓多空比** | ⛔ t=+2.02 · 假设方向被否证 |
| **4** | ⭐ **全市场时序动量** | ⛔ 全样本 t=3.36 但 OOS 塌 |
| **5** | ⭐ **跨市场（北向/两融/广度/涨停）** | ⛔ 无一过门坎 |
| **6** | ⭐ **长假跳空** | ⛔ 次日 t=−0.16 |

## ⚠ 方法（⚠ 对每个因子）
```
⭐ ① 逐【时间段】：⭐ 按年 / 按 3 年段
⭐ ② 逐【品种】：⭐ 每个品种单独算
⭐ ③ 判据：⭐ 只要【有品种/有年份 |t| > 2.5 且 n≥30】⇒ ⭐ 标记为"条件有效"
```
⚠️ **并做 Bonferroni**（⚠ 品种 × 年份格子很多）✓
"""
from __future__ import annotations

import argparse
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

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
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
    spec = json.loads((ROOT / "logs" / "futures_cup_contract_spec.json").read_text(encoding="utf-8"))
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 800 "
        "ORDER BY c DESC")]
    syms = [s for s in syms if s not in EXCL]
    print("⭐⭐⭐⭐⭐ 重审所有判负因子：逐品种 + 逐段时间")
    print("═" * 104)
    print("  ⭐ symbol = %d · 判据 = 有格子 t 绝对值大于 2.5 且 n 大于等于 30 则标记条件有效" % len(syms))
    print()

    # ══════ 因子 A：横截面日内反转（⚠ 单腿近似：日内跌幅大 ⇒ 次日做多）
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

    def factor_intraday_rev(s, ser):
        """⭐ 日内跌 ⇒ 次日做多（⚠ 绝对收益版）"""
        ds = sorted(ser)
        out = []
        for i in range(1, len(ds) - 1):
            d, nd = ds[i], ds[i + 1]
            r = ser[d]
            if not r["o"] or not r["pc"]:
                continue
            seg = r["c"] / r["o"] - 1.0
            side = 1.0 if seg < -0.005 else (-1.0 if seg > 0.005 else 0.0)
            if not side:
                continue
            if nd not in ser or not ser[nd]["o"]:
                continue
            out.append((d, side * (ser[nd]["c"] / ser[nd]["o"] - 1.0) - COST))
        return out

    # ══════ 因子 B：carry（⚠ 用主连 vs 自身 20 日均值近似"基差"）
    def factor_carry(s, ser):
        """⚠ 因本地库无多合约 ⇒ 用【价格相对 60 日均值的偏离】当 carry 近似"""
        ds = sorted(ser)
        out = []
        for i in range(60, len(ds) - 1):
            d, nd = ds[i], ds[i + 1]
            w = [ser[ds[k]]["c"] for k in range(i - 60, i)]
            ma = sum(w) / len(w)
            if not ma:
                continue
            dev = ser[d]["c"] / ma - 1.0
            side = -1.0 if dev > 0.02 else (1.0 if dev < -0.02 else 0.0)
            if not side or nd not in ser or not ser[nd]["o"]:
                continue
            out.append((d, side * (ser[nd]["c"] / ser[nd]["o"] - 1.0) - COST))
        return out

    # ══════ 因子 C：时序动量（⚠ 过去 20 日涨 ⇒ 继续做多）
    def factor_mom(s, ser):
        ds = sorted(ser)
        out = []
        for i in range(21, len(ds) - 1):
            d, nd = ds[i], ds[i + 1]
            mom = ser[d]["c"] / ser[ds[i - 20]]["c"] - 1.0
            side = 1.0 if mom > 0.03 else (-1.0 if mom < -0.03 else 0.0)
            if not side or nd not in ser or not ser[nd]["o"]:
                continue
            out.append((d, side * (ser[nd]["c"] / ser[nd]["o"] - 1.0) - COST))
        return out

    factors = [("① 横截面日内反转", factor_intraday_rev),
               ("② carry 近似（60日均值偏离）", factor_carry),
               ("③ 时序动量（20日）", factor_mom)]
    for fname, fn in factors:
        allrows = []
        bys = collections.defaultdict(list)
        for s in syms:
            r = fn(s, series[s])
            allrows += r
            bys[s] = r
        mu, t, n = st([x[1] for x in allrows])
        print("  ══ %s ══" % fname)
        print("     ⭐ 全样本：净 %+.4f%% · t **%+.2f** · n=%d" % (mu * 100, t, n))
        # ⭐ 逐品种
        rows = []
        for s, v in bys.items():
            if len(v) < 30:
                continue
            m2, t2, n2 = st([x[1] for x in v])
            rows.append((s, m2, t2, n2))
        pos = sum(1 for _, m2, _, _ in rows if m2 > 0)
        sig = [r for r in rows if abs(r[2]) > 2.5]
        print("     ⭐ 逐品种（n≥30）：%d 个 · 正 %d（%.0f%%）· ⭐ **|t|>2.5 的 %d 个**"
              % (len(rows), pos, 100.0 * pos / len(rows) if rows else 0, len(sig)))
        if sig:
            sig.sort(key=lambda r: -abs(r[2]))
            print("        ⭐ 显著品种：%s" % " ".join("%s:%+.3f%%(t=%+.1f,n=%d)" % r
                                                       for r in sig[:6]))
        # ⭐ 逐年
        byy = collections.defaultdict(list)
        for d, v in allrows:
            byy[d[:4]].append(v)
        yrows = []
        for y, v in byy.items():
            if len(v) < 30:
                continue
            m3, t3, n3 = st(v)
            yrows.append((y, m3, t3, n3))
        ypos = sum(1 for _, m3, _, _ in yrows if m3 > 0)
        ysig = [r for r in yrows if abs(r[2]) > 2.5]
        print("     ⭐ 逐年：%d 年 · 正 %d · ⭐ **|t|>2.5 的 %d 年**" % (len(yrows), ypos, len(ysig)))
        if ysig:
            print("        ⭐ 显著年份：%s" % " ".join("%s:%+.3f%%(t=%+.1f,n=%d)" % r
                                                       for r in sorted(ysig, key=lambda r: -abs(r[2]))))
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
        print()
    conn.close()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **因子②③是我【临时构造的近似】**（⚠ 非原始定义 ⇒ ⚠ 只作参考）")
    print("     ② ⚠ **格子数很多 ⇒ 需 Bonferroni**（⚠ 未做）")
    print("     ③ ⚠ **横截面反转的单腿版⛔不等于原横截面因子**")
    print("     ④ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
