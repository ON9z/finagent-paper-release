# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 决定性验证：日线 `open` 是【21:00 夜盘开盘】还是【09:00 日盘开盘】？

## 为什么（⚠ 这决定我全部回测的口径是否成立）
⭐ 线索（⚠ 一手）：⭐ `futures_daily.open_oi`（09-29）= **89795** = `close_oi`（09-28）✓
⇒ ⚠ **两者完全相等** ⇒ ⭐ **"日切"发生在【夜盘 21:00】**（⚠ 因为白天不切）✓
⚠ **但这只是推理** ⇒ ⭐ **本器用分钟数据直接比对**：

## ⚠ 设计（⚠ 决定性）
⭐ 对某个交易日 d：⭐ 在分钟序列里
| 候选 | 钟点 | 该日 daily `open` 应等于 |
|---|---|---|
| **H1** | **前夜 21:00** | ⭐ **21:00 那根的 `open`** |
| **H2** | **当日 09:00** | ⭐ **09:00 那根的 `open`** |
⭐ **看 daily `open` 命中哪一个，且另一个【不命中】** ✓
⚠ 并**同样验 `close`**（⚠ 应为 15:00）✓
⚠ 且**要求价格【唯一】**（⚠ 避免"价格巧合"—— ⚠ 我会报"有几个匹配"）✓
"""
from __future__ import annotations

import collections
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main() -> int:
    import warnings
    warnings.filterwarnings("ignore")
    import akshare as ak
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    print("⭐⭐⭐⭐⭐ 日线 `open` 是【21:00 夜盘开盘】还是【09:00 日盘开盘】？")
    print("═" * 104)
    verdict = []
    for code, cns in (("CU0", "cu"), ("RB0", "rb"), ("AG0", "ag"), ("P0", "p"),
                      ("AU0", "au"), ("I0", "i"), ("M0", "m"), ("TA0", "TA")):
        try:
            df = ak.futures_zh_minute_sina(symbol=code, period="1")
        except Exception:                                        # noqa: BLE001
            continue
        if df is None or len(df) < 200:
            continue
        df = df.copy()
        df["dt"] = df["datetime"].astype(str)
        df["op"] = df["open"].astype(float)
        df["cl"] = df["close"].astype(float)
        df = df.sort_values("dt")
        # ⭐ 逐"交易日"：⚠ 中国交易日 = 前夜 21:00 起
        #   ⇒ ⭐ 把 21:00~23:59 与次日 00:00~15:00 归到【同一天】（⚠ 用"夜盘所属日"）
        rows = []
        for _, r in df.iterrows():
            hh = int(r["dt"][11:13])
            dd = r["dt"][:10]
            # ⭐ 交易日 = 若 hh>=20 则 dd+1（⚠ 近似），否则 dd
            if hh >= 20:
                import datetime as _dt
                y, m_, d_ = map(int, dd.split("-"))
                rows.append(((_dt.date(y, m_, d_) + _dt.timedelta(days=1)).isoformat(),
                             r["dt"], hh, r["op"], r["cl"]))
            else:
                rows.append((dd, r["dt"], hh, r["op"], r["cl"]))
        byday = collections.defaultdict(list)
        for tday, dt, hh, op, cl in rows:
            byday[tday].append((dt, hh, op, cl))
        for tday in sorted(byday):
            bars = byday[tday]
            r21 = [b for b in bars if b[1] == 21]
            r09 = [b for b in bars if b[1] == 9]
            r15 = [b for b in bars if b[1] == 15]
            if not r21 or not r09:
                continue
            row = list(conn.execute(
                "SELECT open, high, low, close FROM futures_daily "
                "WHERE symbol=? AND trade_date=?", (cns, tday)))
            if not row:
                continue
            do, dh, dl, dc = row[0]
            o21, o09 = r21[0][2], r09[0][2]
            # ⭐ 在【全部分钟】里数：⚠ daily open 出现几次（⚠ 判断是否"价格巧合"）
            allops = [b[2] for b in bars]
            n_match_all = sum(1 for x in allops if abs(x - float(do)) < 1e-6)
            c15 = r15[0][3] if r15 else None
            allcls = [b[3] for b in bars]
            n_match_allc = sum(1 for x in allcls if abs(x - float(dc)) < 1e-6) if allcls else 0
            h1 = abs(float(do) - o21) < 1e-6
            h2 = abs(float(do) - o09) < 1e-6
            h3 = (abs(float(dc) - c15) < 1e-6) if c15 is not None else None
            verdict.append((cns, tday, h1, h2, h3, n_match_all, n_match_allc))
            print("  %-5s %s  daily open=%-9.1f close=%-9.1f"
                  % (cns, tday, float(do), float(dc)))
            print("        21:00 open=%-9.1f  09:00 open=%-9.1f  15:00 close=%s"
                  % (o21, o09, ("%.1f" % c15) if c15 is not None else "⛔无"))
            print("        ⇒ ⭐ **H1(夜盘) %s** · **H2(日盘) %s** · **close=15:00 %s** · "
                  "⚠ open 在全部分钟里出现 **%d** 次 · close **%d** 次"
                  % ("✅" if h1 else "⛔", "✅" if h2 else "⛔",
                     ("✅" if h3 else "⛔") if h3 is not None else "⚠无数据",
                     n_match_all, n_match_allc))
    conn.close()
    print()
    print("  ── ⭐⭐⭐ 汇总（⚠ 本器的产出）──")
    if verdict:
        n1 = sum(1 for v in verdict if v[2])
        n2 = sum(1 for v in verdict if v[3])
        n3 = sum(1 for v in verdict if v[4])
        tot = len(verdict)
        print("     样本 **%d** 个（品种, 交易日）" % tot)
        print("     ⭐ **H1（日线 open = 21:00 夜盘开盘）成立 %d / %d**" % (n1, tot))
        print("     ⭐ **H2（日线 open = 09:00 日盘开盘）成立 %d / %d**" % (n2, tot))
        print("     ⭐ **close = 15:00 成立 %d / %d**" % (n3, tot))
        print()
        avg_m = sum(v[5] for v in verdict) / tot
        print("     ⚠ **「价格巧合」检验**：daily open 在全部分钟里平均出现 **%.1f** 次"
              % avg_m)
        print("        ⚠ 若平均 >1 ⇒ ⚠ 单次匹配【不足以判定】⇒ ⚠ 须看比例差")
        print()
        if n1 > n2 * 2 and n1 >= tot * 0.7:
            print("     ⭐⭐⭐ **判定：日线 `open` = 【前夜 21:00 夜盘开盘】** ✓")
            print("        ⛔ **⇒ 我全部回测的「日内段」其实是【前夜21:00 → 当日15:00】！**")
            print("        ⛔ **⇒ 那约 18 小时，⛔ 不是「日内」 ⇒ ⚠ 我的口径命名错了**")
        elif n2 > n1 * 2 and n2 >= tot * 0.7:
            print("     ⭐⭐⭐ **判定：日线 `open` = 【当日 09:00 日盘开盘】** ✓")
            print("        ⭐ **⇒ 我全部回测的「日内段」确实是 09:00→15:00 ⇒ 口径成立** ✓")
        else:
            print("     ⚠ **两者都不占优 ⇒ ⚠ 无法判定（⚠ 可能是价格巧合）**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 交易日归属按「hh≥20 归次日」（⚠ 近似）")
    print("     ② ⚠ 分钟数据**只覆盖约 3 个自然日**（⚠ 样本极小）")
    print("     ③ ⚠ 用 **1e-6 精确匹配**（⚠ 若数据源价格有微差会漏配）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
