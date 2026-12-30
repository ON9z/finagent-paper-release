# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ FinAgent 资产【逐表审计】：⭐ 哪些能补我的盲区（⚠ 用户问"用了吗"）。

## 诚实盘点（⚠ 我此前只用了 ~12 张 / 115 张）
| 用过 | 表 |
|---|---|
| ✅ | `futures_daily` · `futures_member_ranking` · `index_daily` · `northbound_flow` · `margin_trading` · `stock_daily` · `limitup_pool_ths` · `block_trades` · `analyst_rating` · `observation_factor_pnl` |

## ⚠ 本器对【每张没用过的大表】做
```
⭐ ① 判它能否补我的盲区
⭐ ② 若能 ⇒ ⭐ 直接用它做一个【期货相关】的信号测试
```
⚠️ **重点候选**：
| 表 | 盲区 | 怎么用 |
|---|---|---|
| ⭐ `money_flow_daily`（1138 万）| 情绪/资金 | ⭐ 主力净流入 ⇒ 商品？ |
| ⭐ `etf_premium_daily` | 情绪 | ⭐ 溢价 ⇒ 风险偏好 |
| ⭐ `warden`/`environment_research` | 状态 | ⭐ 市场状态分层 |
| ⭐ `valuation_baostock_hist`（1127 万）| 估值 | ⭐ 全市场 PE ⇒ 风险偏好 |
| ⭐ `daily_basic_monthly` | 估值 | 同上 |
| ⭐ `dragon_tiger` | 资金 | ⭐ 龙虎榜 ⇒ 情绪 |
| ⭐ `news_sentiments` | **LLM 情绪** | ⭐ 情绪 ⇒ 商品？ |
| ⭐ `fund_holdings` | 持仓 | ⚠ 关联弱 |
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

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
EXCL = ("IC", "IF", "IH", "T", "TF", "TS", "TL")


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    # ⭐ 商品指数（⚠ 等权日收益）
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 1200 "
        "ORDER BY c DESC LIMIT 40")]
    bydate = collections.defaultdict(list)
    for s in syms:
        rows = list(conn.execute(
            "SELECT trade_date, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
        prev = None
        for d, c in rows:
            if c and prev:
                r = c / prev - 1.0
                if abs(r) < 0.15:
                    bydate[d].append(r)
            prev = c if c else prev
    idx = {d: sum(v) / len(v) for d, v in bydate.items() if len(v) >= 10}
    print("⭐⭐⭐⭐⭐ FinAgent 资产逐表审计（⚠ 找能补盲区的源）")
    print("═" * 104)
    print("  ⭐ 商品等权指数 %d 日 · %d 品种" % (len(idx), len(syms)))
    print()

    def test_series(name, ser, note=""):
        """⭐ 用 ser（日期→值）测它对【商品次日】的预测力"""
        ds = sorted(set(ser) & set(idx))
        if len(ds) < 200:
            print("  ⚠ %-34s 重叠不足（%d）" % (name, len(ds)))
            return None
        xs = [ser[ds[i]] for i in range(len(ds) - 1)]
        ys = [idx[ds[i + 1]] for i in range(len(ds) - 1)]
        n = len(xs)
        mx, my = sum(xs) / n, sum(ys) / n
        cov = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
        s1 = math.sqrt(sum((a - mx) ** 2 for a in xs))
        s2 = math.sqrt(sum((b - my) ** 2 for b in ys))
        c = cov / (s1 * s2) if s1 * s2 else 0.0
        t = c * math.sqrt((n - 2) / max(1e-9, 1 - c * c)) if abs(c) < 1 else 0.0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "—")
        print("  ⭐ %-34s n=%-6d 相关 %+.4f · t **%+.2f** %s %s"
              % (name, n, c, t, vd, note))
        return (name, c, t, n)

    hits = []
    # ══ ① money_flow_daily（1138 万）
    print("  ── ① money_flow_daily（1138 万行 · 资金流）──")
    try:
        cols = [c[1] for c in conn.execute("PRAGMA table_info(money_flow_daily)")]
        print("     ⭐ 列：%s" % ",".join(cols[:10]))
        for col in ("main_net", "super_large", "large"):
            if col not in cols:
                continue
            rows = list(conn.execute(
                'SELECT date, AVG("%s") FROM money_flow_daily WHERE '
                'date >= "2016-01-01" GROUP BY date ORDER BY date' % col))
            ser = {}
            prev = None
            for d, v in rows:
                if v is None:
                    continue
                # ⭐ 用【变化率】（⚠ 水平无意义）
                if prev is not None and prev != 0:
                    ser[str(d)[:10]] = v - prev
                prev = v
            r = test_series("money_flow.%s 差分" % col, ser)
            if r:
                hits.append(r)
    except Exception as e:
        print("     ⛔ %s" % str(e)[:70])
    print()
    # ══ ② valuation（1127 万）
    print("  ── ② valuation_baostock_hist（1127 万行 · 估值）──")
    try:
        rows = list(conn.execute(
            'SELECT date, AVG(pe_ttm) FROM valuation_baostock_hist WHERE '
            'date >= "2016-01-01" AND pe_ttm > 0 GROUP BY date ORDER BY date'))
        ser, prev = {}, None
        for d, v in rows:
            if v and prev:
                ser[str(d)[:10]] = v / prev - 1.0
            prev = v if v else prev
        r = test_series("valuation.PE 变化率", ser)
        if r:
            hits.append(r)
    except Exception as e:
        print("     ⛔ %s" % str(e)[:70])
    print()
    # ══ ③ etf_premium（情绪）
    print("  ── ③ etf_premium_daily（24,016 行 · ETF 溢价）──")
    try:
        rows = list(conn.execute(
            "SELECT date, AVG(premium_rate) FROM etf_premium_daily "
            "GROUP BY date ORDER BY date"))
        ser = {str(d)[:10]: v for d, v in rows if v is not None}
        r = test_series("etf_premium.均值", ser)
        if r:
            hits.append(r)
    except Exception as e:
        print("     ⛔ %s" % str(e)[:70])
    print()
    # ══ ④ environment_research（市场状态）
    print("  ── ④ environment_research（5,197 行 · 状态）──")
    try:
        cols = [c[1] for c in conn.execute("PRAGMA table_info(environment_research)")]
        print("     ⭐ 列：%s" % ",".join(cols[:10]))
        rows = list(conn.execute(
            "SELECT date, trend_raw FROM environment_research ORDER BY date"))
        ser = {str(d)[:10]: v for d, v in rows if v is not None}
        r = test_series("environment.trend_raw", ser)
        if r:
            hits.append(r)
    except Exception as e:
        print("     ⛔ %s" % str(e)[:70])
    print()
    # ══ ⑤ 商品库存（⚠ 期货相关）
    print("  ── ⑤ 找【期货相关】的表（⚠ 库存/仓单/基差）──")
    names = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")]
    import re
    pat = re.compile(r"(invent|wareh|stock_?rec|receipt|basis|spread|futures|"
                     r"premium|term|curve|option|oi_|open_interest)", re.I)
    for t in names:
        if not pat.search(t):
            continue
        try:
            n = list(conn.execute("SELECT COUNT(*) FROM %s" % t))[0][0]
            cols = [c[1] for c in conn.execute("PRAGMA table_info(%s)" % t)]
        except Exception:
            continue
        print("     ⭐ %-32s %9d  %s" % (t, n, ",".join(cols[:7])))
    print()
    print("  ── ⭐⭐⭐ 汇总 ──")
    if hits:
        hits.sort(key=lambda r: -abs(r[2]))
        for name, c, t, n in hits:
            print("     ⭐ %-34s 相关 %+.4f · t %+.2f · n=%d" % (name, c, t, n))
    print()
    conn.close()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只测了 4 张表的少数列**（⚠ 非穷尽）")
    print("     ② ⚠ **目标是【商品等权指数】**（⚠ 非单品种）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
