# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 建【逐合约】价格库 ⇒ ⛔ 换月拼接问题**从根上消失**。

## 为什么这是**结构性**改进（⚠ 不是又一个策略实验）
⚠ 我这一晚所有族都建在 **`futures_daily` = `KQ.m@` 主连（未复权）** 上 ⇒
⭐ 换月那天有**拼接跳空**，而它**不是价格趋势** ⇒ ⚠ 我为此做了**一堆启发式**：
- `futures_gap_flags.py`（"孤立大单日"启发式）
- `futures_roll_calendar.py`（到期日推算）
- 甚至试图用 `adj_type='F'`（⚠ 实测**无效**）
⇒ ⛔ **全是绕路** ✓

⭐ **正路**（⚠ 本轮刚发现数据可用）：
1. `ak.futures_settle_{shfe,czce,gfex,ine}(date)` ⇒ **逐合约 `settle_price`** ✓
2. ⭐ **主力 = 当日【持仓量最大】的合约** ⇒ ⛔ **不需要推断换月日** ✓
3. ⭐ 把主力切换**显式记录** ⇒ ⇒ 换月点**可审计**（⛔ 不再靠猜）✓

## ⚠ 两条边界（照实）
1. ⚠ 结算价接口是**按日**取的 ⇒ ⚠ 全历史要 N 千次调用 ⇒ ⭐ 本器**带缓存 + 断点续跑** ✓
2. ⛔ **`futures_settle_*` 的列里【没有】持仓量** ⇒ ⭐ 主力判据要用**别处**的 OI
   ⇒ ⚠ 先用 `settle_price` 建库，**OI 从 tqsdk 逐合约补**（⚠ 另一步）✓

## 用法
    python -X utf8 scripts/futures_cup_contract_db.py --days 30        # ⚠ 先小范围
    python -X utf8 scripts/futures_cup_contract_db.py --days 400
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import json
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "futures_cup_settle_cache.json"
OUT = ROOT / "logs" / "futures_cup_contract_settle.csv"
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

EX_FN = {"shfe": "futures_settle_shfe", "czce": "futures_settle_czce",
         "gfex": "futures_settle_gfex", "ine": "futures_settle_ine"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30, help="回溯多少个交易日")
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()

    import sqlite3
    import warnings
    warnings.filterwarnings("ignore")
    import akshare as ak

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    days = [r[0] for r in conn.execute(
        "SELECT DISTINCT trade_date FROM futures_daily ORDER BY trade_date DESC LIMIT ?",
        (a.days,))]
    conn.close()
    days = sorted(days)
    print("⭐ 建【逐合约】结算价库（⚠ 这是结构性改进，⛔ 不是策略实验）")
    print("═" * 78)
    print("  目标交易日 %d 个：%s → %s" % (len(days), days[0], days[-1]))

    cache: dict = {}
    if CACHE.exists() and not a.refresh:
        try:
            cache = json.loads(CACHE.read_text(encoding="utf-8"))
        except Exception:                                      # noqa: BLE001
            cache = {}
    todo = [d for d in days if d not in cache]
    print("  缓存已有 %d 日 · 待取 %d 日" % (len(cache), len(todo)))

    for i, d in enumerate(todo):
        ymd = d.replace("-", "")
        rec: dict = {}
        for ex, fn in EX_FN.items():
            try:
                df = getattr(ak, fn)(date=ymd)
                if df is None or len(df) == 0:
                    continue
                for _, r in df.iterrows():
                    sym = str(r.get("symbol", "")).strip()
                    sp = r.get("settle_price")
                    if not sym or sp is None:
                        continue
                    try:
                        rec["%s|%s" % (ex, sym)] = float(sp)
                    except (TypeError, ValueError):
                        continue
            except Exception:                                  # noqa: BLE001
                continue
        cache[d] = rec
        if (i + 1) % 20 == 0:
            CACHE.parent.mkdir(parents=True, exist_ok=True)
            CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            print("     … %d/%d 日（缓存已落盘）" % (i + 1, len(todo)))
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

    # ── 汇总 ──
    alld: dict[str, dict] = collections.defaultdict(dict)      # contract -> {date: price}
    for d, rec in cache.items():
        for k, v in rec.items():
            alld[k][d] = v
    # ⚠ 从合约码解品种（⚠ 大小写混合：cu2610 / CU2610 / SI2611）
    def variety(contract: str) -> str:
        ex, _, sym = contract.partition("|")
        m = ""
        for ch in sym:
            if ch.isalpha():
                m += ch
            else:
                break
        return m.lower()
    byvar: dict[str, set] = collections.defaultdict(set)
    for k in alld:
        byvar[variety(k)].add(k)

    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["contract", "variety", "date", "settle_price"])
        for k, ser in sorted(alld.items()):
            for d, px in sorted(ser.items()):        # ⚠ 遍历**该合约自己的**日期（⛔ 不是全日期）
                w.writerow([k, variety(k), d, px])

    print()
    print("  ✅ 合约数 **%d** · 品种数 **%d** · 数据点 **%d**"
          % (len(alld), len(byvar), sum(len(v) for v in alld.values())))
    print("  产物 = %s" % OUT.name)
    print()
    print("  ⭐ 覆盖最广的 12 个品种（⚠ 合约数）：")
    for v, ks in sorted(byvar.items(), key=lambda kv: -len(kv[1]))[:12]:
        print("     %-8s %d 个合约" % (v, len(ks)))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⛔ **本接口列里没有持仓量** ⇒ ⭐ 主力判据要用别处的 OI（⚠ 下一步）✓")
    print("     ② ⚠ 交易所缺 **DCE / CFFEX / 广期以外的** ⇒ ⚠ 本器只覆盖 SHFE/CZCE/GFEX/INE ✓")
    print("     ③ ⚠ 结算价 ≠ 收盘价（⭐ 但结算价**更适合算持仓收益**）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
