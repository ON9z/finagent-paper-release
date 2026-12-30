# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 决定性对照：`futures_daily` 主连是否复权？（⚠ akshare 逐合约源）。

## 为什么（⚠ 这是最后一个未关的不确定性）
⛔ 若 `futures_daily` 是**未复权主连** ⇒ ⚠ **换月跳空进收益**（⚠ 假信号）✓
⭐ 若**已复权** ⇒ ⭐ **干净** ✓
⇒ ⭐⭐ **判定法（⚠ 干净且不依赖我猜）**：
```
⭐ 取【同一天】的：⭐ 主连收盘 vs 该主力的【逐合约收盘】
⭐ 若【相等】⇒ ⭐ 未复权（⚠ 跳空进收益）
⭐ 若【不等且差为常数】⇒ ⭐ 后向复权（⚠ 跳空已剔除）
```
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
import warnings

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

warnings.filterwarnings("ignore")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
# ⭐ (库中符号, 逐合约代码, 中文名)
TESTS = [("rb", "rb2610", "螺纹钢2610"), ("bu", "bu2612", "沥青2612"),
         ("ru", "ru2610", "橡胶2610"), ("v", "v2610", "PVC2610"),
         ("fu", "fu2610", "燃油2610"), ("nr", "nr2610", "20号胶2610"),
         ("sp", "sp2610", "纸浆2610"), ("eg", "eg2610", "乙二醇2610")]


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    try:
        import akshare as ak
    except Exception as e:
        print("⛔ akshare 不可用：%s" % str(e)[:60])
        return 2
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    print("⭐⭐⭐⭐⭐ 决定性对照：futures_daily 主连是否复权？")
    print("═" * 104)
    print("  ⭐ 判定：⭐ 主连 == 逐合约 ⇒ 未复权（⚠ 跳空进收益）")
    print("           ⭐ 主连 != 逐合约且差为常数 ⇒ 后向复权（⚠ 跳空已剔除）")
    results = []
    for sym, code, name in TESTS:
        try:
            df = ak.futures_zh_daily_sina(symbol=code)
        except Exception as e:
            print("  ⚠ %-14s 抓取失败：%s" % (name, str(e)[:50]))
            continue
        if df is None or len(df) == 0:
            print("  ⚠ %-14s 无数据" % name)
            continue
        pc = {}
        for _i, row in df.iterrows():
            try:
                pc[str(row["date"])[:10]] = float(row["close"])
            except Exception:
                continue
        rows = list(conn.execute(
            "SELECT trade_date, close FROM futures_daily WHERE symbol=? ORDER BY trade_date",
            (sym,)))
        diffs = []
        for d, c in rows:
            if d in pc and c and pc[d]:
                diffs.append((d, pc[d], c, pc[d] - c))
        if not diffs:
            print("  ⚠ %-14s 无重叠日期（⚠ 逐合约 %d 行）" % (name, len(df)))
            continue
        eq = sum(1 for _d, p, c, _x in diffs if abs(p - c) < 0.01)
        tot = len(diffs)
        ds = [x[3] for x in diffs]
        spread = max(ds) - min(ds)
        results.append((name, tot, eq, min(ds), max(ds), spread))
        print()
        print("  ── ⭐ **%s**（库中 `%s` vs 逐合约 `%s`）──" % (name, sym, code))
        print("     重叠 **%d** 日 · 相等 **%d** 日（**%.1f%%**）· 差 最小 %.2f 最大 %.2f **极差 %.2f**"
              % (tot, eq, 100.0 * eq / tot, min(ds), max(ds), spread))
        for d, p, c, x in diffs[:3]:
            print("       %s ⇒ 逐合约 %.1f · 库中 %.1f · 差 %+.1f" % (d, p, c, x))
        for d, p, c, x in diffs[-3:]:
            print("       %s ⇒ 逐合约 %.1f · 库中 %.1f · 差 %+.1f" % (d, p, c, x))
        if eq / tot > 0.9:
            print("     ⇒ ⭐⭐ **未复权**（⚠ 跳空进收益）")
        elif spread < 0.02:
            print("     ⇒ ⭐⭐ **后向复权**（⚠ 跳空已剔除）")
        else:
            print("     ⇒ ⚠ **复权因子随时间变**（⚠ 逐日不同 ⇒ 需建模）")
    conn.close()
    print()
    print("  ── ⭐⭐⭐ 汇总 ──")
    if not results:
        print("     ⛔ **无可用对照**")
    else:
        unadj = sum(1 for r in results if r[2] / r[1] > 0.9)
        const = sum(1 for r in results if r[2] / r[1] <= 0.9 and r[5] < 0.02)
        vary = len(results) - unadj - const
        print("     ⭐ **未复权：%d 个** · **后向复权：%d 个** · **因子随时间变：%d 个**"
              % (unadj, const, vary))
        if unadj > const + vary:
            print("     ⇒ ⭐⭐ **主连很可能是【未复权】** ⇒ ⚠ **跳空确实进收益** ⇒ "
                  "⭐ **但轮 19 已证影响有界** ✓")
        elif const > unadj + vary:
            print("     ⇒ ⭐⭐ **主连是【后向复权】** ⇒ ⭐ **跳空已剔除 ⇒ 不确定性关闭** ✓")
        else:
            print("     ⇒ ⚠ **混合**（⚠ 按品种不同）⇒ ⚠ 需逐品种处理")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **新浪的逐合约是否复权我未核**（⚠ 它应是最原始的）")
    print("     ② ⚠ 只抽样若干个品种（⚠ 非全样本）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
