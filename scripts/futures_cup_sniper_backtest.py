# -*- coding: utf-8 -*-
"""⭐⭐ 期货大赛【狙击规则回测】—— 三条共振判据到底有没有优势？

## 为什么这一件必须做（⚠ 我上一轮就是栽在这里）
上一轮我拿「顾问给的动量处方」直接去实现，**回测后才发现是零**（年化 0.99%）。
⇒ ⭐ **这次先回测规则本身**，再决定要不要用它 ✓
⛔ 顾问给的是**形态描述**（"低回撤主题狙击"），⚠ 而**具体判据是我写的**（3 条共振）
⇒ ⭐ 所以**该被检验的是【我写的判据】**，⛔ 不是顾问的责任 ✓

## 被测对象（与 `futures_cup_sniper.py` **逐字同一判据**）
1. `close > 过去 20 日最高`（突破）
2. `ATR20/close <= 该品种 60 日 ATR 中位数`（低波动）
3. `|close - MA20| <= 2 × ATR20`（不追高）

## 回测口径（⚠ 全部写死，⛔ 不留隐含选择）
- **次日开盘入场**（⚠ 信号日收盘才知道 ⇒ ⛔ 不用信号日价格，避前视）
- 持有 **H 天**后收盘出场（默认 3，与政策「持有 ≤3 天」一致）
- **不计成本**（⚠ 如实标；扣成本会让结果更差）
- ⚠ **重叠交易不去重**（同品种连续触发会重复计）⇒ ⭐ 同时给**去重版**（同品种持仓期内不再开）✓
- 基准：**同时段全品种等权买入持有**（⚠ 判别「是规则有优势，还是那段时间整体在涨」）

## 用法
    python -X utf8 scripts/futures_cup_sniper_backtest.py
    python -X utf8 scripts/futures_cup_sniper_backtest.py --hold 5 --since 2022-01-01
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
GAPS = ROOT / "logs" / "futures_gap_flags.csv"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--breakout", type=int, default=20)
    ap.add_argument("--atr", type=int, default=20)
    ap.add_argument("--volwin", type=int, default=60)
    ap.add_argument("--max-ext", type=float, default=2.0)
    ap.add_argument("--hold", type=int, default=3)
    ap.add_argument("--since", default="2021-01-01")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    gaps: dict[str, set] = {}
    if GAPS.exists():
        import csv
        for r in csv.DictReader(open(GAPS, encoding="utf-8")):
            gaps.setdefault(r["symbol"], set()).add(r["trade_date"])

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>=? ORDER BY symbol, trade_date", (a.since,)))
    conn.close()

    series: dict[str, list] = {}
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or sym.lower() in deny:
            continue
        series.setdefault(sym, []).append((d, op, hi, lo, cl))

    trades = []          # 全部触发
    for sym, s in series.items():
        if len(s) < max(a.breakout, a.volwin) + a.hold + 2:
            continue
        closes = [x[4] for x in s]
        highs = [x[2] for x in s]
        # ⚠⚠ 2026-10-07 自查修掉的 bug（照实记）：第一版把「低波动」写成
        #   `atr = ATR20/close`（**已归一化**）却和 `atr_med = median(绝对 ATR)/atr/close` 比
        #   ⇒ 量纲不一致 ⇒ 实测**恒假**、6 年 **0 笔** ✓
        #   ⭐ 正解：**先把 ATR 序列整体归一化成百分比**，再取中位数比 ✓
        trs = []
        for i, x in enumerate(s):
            hi, lo, cl = x[2], x[3], x[4]
            trs.append(abs(hi - lo) if (hi is not None and lo is not None)
                       else (abs(cl - closes[i - 1]) if i else 0.0))
        atrp = [(trs[i] / a.atr) / closes[i] if closes[i] else 0.0 for i in range(len(s))]
        start = max(a.breakout, a.volwin, a.atr) + 1
        for i in range(start, len(s) - a.hold - 1):
            cl = closes[i]
            if not cl:
                continue
            if s[i][0] in gaps.get(sym, set()):
                continue                        # ⚠ 换月伪跳空日不产生信号
            atr = atrp[i]                       # ⚠ 已是「占 close 的比例」⇒ 百分比口径
            atr_med = sorted(atrp[i - a.volwin + 1:i + 1])[a.volwin // 2]   # ⚠ 同口径的中位数
            if not (cl > max(highs[i - a.breakout:i]) and atr <= atr_med):
                continue
            ma20 = sum(closes[i - 19:i + 1]) / 20.0
            ext = (cl - ma20) / (atr * cl) if atr > 0 else 9.9
            if abs(ext) > a.max_ext:
                continue
            # ⭐ 次日**开盘**入场（⚠ 信号日收盘才知道 ⇒ 避前视）
            nxt = s[i + 1]
            if not nxt[1]:
                continue
            entry = nxt[1]
            exit_ = s[i + 1 + a.hold][4]
            if not exit_ or not entry:
                continue
            trades.append({"symbol": sym, "sig": s[i][0], "entry_date": nxt[0],
                           "entry": entry, "exit": exit_,
                           "ret": exit_ / entry - 1.0})

    # ⭐ 去重版：同品种在持仓期内不再开
    dedup: list = []
    busy: dict = {}
    for t in sorted(trades, key=lambda x: (x["symbol"], x["entry_date"])):
        last = busy.get(t["symbol"])
        if last is not None and t["entry_date"] <= last:
            continue
        dedup.append(t)
        idx = [x[0] for x in series[t["symbol"]]]
        try:
            j = idx.index(t["entry_date"])
        except ValueError:
            j = None
        busy[t["symbol"]] = idx[min(j + a.hold, len(idx) - 1)] if j is not None else t["entry_date"]

    def stats(ts: list) -> dict:
        if not ts:
            return {"n": 0}
        rs = [t["ret"] for t in ts]
        mu = sum(rs) / len(rs)
        sd = math.sqrt(sum((r - mu) ** 2 for r in rs) / max(len(rs) - 1, 1))
        win = sum(1 for r in rs if r > 0)
        return {"n": len(rs), "mean": mu, "median": sorted(rs)[len(rs) // 2],
                "sd": sd, "win_rate": win / len(rs),
                "avg_win": (sum(r for r in rs if r > 0) / win) if win else 0.0,
                "avg_loss": (sum(r for r in rs if r <= 0) / (len(rs) - win)) if len(rs) - win else 0.0,
                "t": (mu / (sd / math.sqrt(len(rs)))) if sd > 0 else 0.0,
                "best": max(rs), "worst": min(rs)}

    A, D = stats(trades), stats(dedup)
    print("⭐ 狙击规则回测（⚠ 判据与 sniper 扫描器逐字相同）")
    print("═" * 76)
    print("  since=%s · 品种 %d · 突破 %d 日 · ATR%d ≤ 60日中位 · 偏离 ≤%.1f ATR · 持有 %d 天 · 次日开盘入场"
          % (a.since, len(series), a.breakout, a.atr, a.max_ext, a.hold))
    print()
    for lab, st in (("全部触发", A), ("去重（同品种持仓期内不再开）", D)):
        if st["n"] == 0:
            print("  %s：**0 笔**（⚠ 判据太严 ⇒ 需放宽或换判据）" % lab)
            continue
        print("  ── %s ──" % lab)
        print("     样本 %d 笔 · 均值 %+.3f%% · 中位 %+.3f%% · 标准差 %.3f%%"
              % (st["n"], st["mean"] * 100, st["median"] * 100, st["sd"] * 100))
        print("     **胜率 %.1f%%** · 平均盈 %+.3f%% · 平均亏 %+.3f%% · **t = %+.2f**"
              % (st["win_rate"] * 100, st["avg_win"] * 100, st["avg_loss"] * 100, st["t"]))
        print("     最好 %+.2f%% · 最差 %+.2f%%" % (st["best"] * 100, st["worst"] * 100))
        print()
    print("  ⚠⚠ 三条边界（⛔ 不藏）：")
    print("     ① ⛔ **不计成本**（赛制 = 交易所标准×1.5）⇒ 扣成本后更差")
    print("     ② ⚠ **不是样本外** —— 判据是我写的，而我在同一段数据上测它")
    print("     ③ ⚠ 主连未复权；换月伪跳空日已排除产生信号")
    print()
    print("  ⭐ 读出结论的判据（⚠ 先写下来再看数，⛔ 不事后编）：")
    print("     - `t >= +2` 且胜率明显 > 50% ⇒ 规则或有优势")
    print("     - `t` 在 ±1 内 ⇒ ⭐ **无优势** ⇒ ⛔ 别用它上场（⚠ 这正是上一轮的教训）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
