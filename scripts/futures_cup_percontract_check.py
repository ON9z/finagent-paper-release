# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 主连 vs 逐合约对照：⭐ 判定 `futures_daily` 是否复权。

## 为什么（⚠ 这是唯一仍未建模的风险）
⛔ 我的回测用 `futures_daily` 的价 ⇒ ⚠ **若它是【未复权主连】⇒ 换月跳空进收益** ✓
⭐ **而我现在找到了逐合约源**（⚠ 东财 `push2his` · `secid=113.rb2610`）⇒
⭐⭐ **所以可以【直接对照】**：⭐ 同一天，主连价 vs 逐合约价 ⇒
| 情形 | 判定 |
|---|---|
| ⭐ **两者【相等】** | ⭐ **主连 = 未复权（⚠ 跳空进收益）** |
| ⭐ **两者【不等】且差一个常数** | ⭐ **主连 = 后向复权（⚠ 跳空已剔除）** |
| ⚠ 两者差随时间变 | ⭐ 复权因子随时间变（⚠ 前向复权）|
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sqlite3
import sys
import urllib.request
import warnings

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

warnings.filterwarnings("ignore")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
TESTS = [("rb", "113.rb2610", "螺纹钢2610"), ("ru", "113.ru2610", "橡胶2610"),
         ("bu", "113.bu2612", "沥青2612"), ("v", "113.v2610", "PVC2610"),
         ("nr", "113.nr2610", "20号胶2610"), ("fu", "113.fu2610", "燃油2610")]


def fetch(secid: str, lmt: int = 400) -> dict:
    u = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?"
         "secid=%s&fields1=f1,f2,f3&fields2=f51,f52,f53,f54,f55,f56"
         "&klt=101&fqt=0&end=20500101&lmt=%d" % (secid, lmt))
    req = urllib.request.Request(u, headers={
        "User-Agent": "Mozilla/5.0", "Referer": "https://quote.eastmoney.com/"})
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    kl = (d.get("data") or {}).get("klines") or []
    out = {}
    for s in kl:
        p = s.split(",")
        if len(p) >= 5:
            try:
                out[p[0]] = (float(p[1]), float(p[2]), float(p[3]), float(p[4]))
            except Exception:
                continue
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    print("⭐⭐⭐⭐⭐ 主连 vs 逐合约对照（⚠ 判定 futures_daily 是否复权）")
    print("═" * 100)
    ok_any = False
    for sym, secid, name in TESTS:
        try:
            pc = fetch(secid)
        except Exception as e:
            print("  ⚠ %-14s 抓取失败：%s" % (name, str(e)[:50]))
            continue
        if not pc:
            print("  ⚠ %-14s 无数据" % name)
            continue
        rows = list(conn.execute(
            "SELECT trade_date, close FROM futures_daily WHERE symbol=? "
            "AND trade_date>=? ORDER BY trade_date",
            (sym, min(pc))))
        if not rows:
            print("  ⚠ %-14s 库中无对应区间" % name)
            continue
        ok_any = True
        print()
        print("  ── ⭐ **%s**（`%s` vs 库中 `%s`）──" % (name, secid, sym))
        print("  %-12s %12s %12s %10s %s" % ("日期", "逐合约收盘", "库中收盘", "差", "判定"))
        print("  " + "─" * 62)
        diffs = []
        n = 0
        for d, c in rows:
            if d not in pc:
                continue
            pcc = pc[d][3]
            if not c or not pcc:
                continue
            diffs.append((d, pcc, c, pcc - c))
            n += 1
            if n <= 5 or n % 60 == 0:
                print("  %-12s %12.1f %12.1f %10.1f %s"
                      % (d, pcc, c, pcc - c,
                         "⭐ 相等" if abs(pcc - c) < 0.01 else "⚠ 不等"))
        if not diffs:
            print("  ⚠ 无重叠日期")
            continue
        # ⭐ 判定
        eq = sum(1 for _d, p, c, _x in diffs if abs(p - c) < 0.01)
        tot = len(diffs)
        ds = [x[3] for x in diffs]
        print()
        print("     ⭐ 重叠 **%d** 日 · 相等 **%d** 日（%.1f%%）" % (tot, eq, 100.0 * eq / tot))
        print("     ⭐ 差：最小 %.2f · 最大 %.2f · 均值 %.2f" % (min(ds), max(ds), sum(ds) / len(ds)))
        if eq / tot > 0.9:
            print("     ⇒ ⭐⭐ **主连 = 未复权**（⚠ 跳空进收益 ⇒ ⚠ 我先前担心的是真的）")
        elif abs(max(ds) - min(ds)) < 0.02:
            print("     ⇒ ⭐⭐ **主连 = 后向复权**（⚠ 跳空【已剔除】⇒ ⭐ 我不用担心）")
        else:
            print("     ⇒ ⚠ **复权因子随时间变**（⚠ 需逐日建模）")
    conn.close()
    if not ok_any:
        print()
        print("  ⛔ **没有可对照的品种** ⇒ ⚠ 无法判定")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **东财的逐合约是否复权我未核**（⚠ 它可能也做过处理）")
    print("     ② ⚠ 只抽样 6 个品种（⚠ 非全样本）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
