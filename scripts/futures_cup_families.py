# -*- coding: utf-8 -*-
"""⭐⭐ 预注册判据下的【规则族扫描】+ 两处自审复算（⚠ 只读）。

## 为什么要它（⚠ 用户质疑「M4/M5 是唯一还有正收益预期的地方」，那质疑是对的）
我说过「两个日线规则都无优势 ⇒ 继续找第三条只会拟合噪声 ⇒ 这个数据面没有 alpha」。
⚠ 但那只测了**两族** ⇒ 把它扩成「这个数据面没有 alpha」是**过度概括** ✓
⇒ ⭐ 本器在**预先写死的判据**下多测几族，⚠ **过就给过，不过就不过**，⛔ 不回头改判据 ✓

## ⭐ 预注册判据（⚠ 写在这里，⛔ 测完不改）
来源 = 顾问第四次裁决逐字：**扣成本后年化 > 3% · 回撤 < 6% · t > 2**，否则永弃 ✓
⚠ 加一条我自己的：**样本 ≥ 200 笔**（⛔ 防小样本假显著）

## 被测的族（⚠ 全部只用**手上真有的**数据：OHLC + volume + 持仓量 + 日期）
F1 **无过滤突破**（close > 前 20 日高，持 3 天）—— ⭐ 用来回答"是不是我的过滤条件在杀"
F2 **短期反转**（close < 前 5 日低，持 3 天）
F3 **持仓量确认**（突破 + 持仓量 5 日增加，持 3 天）
F4 **缩量突破**（突破 + 成交量低于 20 日中位，持 3 天）
F5 **横截面低波动**（月度取 ATR% 最低的 5 个，持 1 月）—— ⭐ β 类，看是不是"只有 β"
"""
from __future__ import annotations

import collections
import csv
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
GAPS = ROOT / "logs" / "futures_gap_flags.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"

# ⭐ 预注册阈值（⛔ 测完不改）
TH_ANN, TH_DD, TH_T, TH_N = 0.03, 0.06, 2.0, 200


def load():
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    gaps: dict[str, set] = {}
    if GAPS.exists():
        for r in csv.DictReader(open(GAPS, encoding="utf-8")):
            gaps.setdefault(r["symbol"], set()).add(r["trade_date"])
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close, volume, close_oi "
        "FROM futures_daily WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    s: dict[str, list] = {}
    for sym, d, op, hi, lo, cl, vol, oi in rows:
        if cl is None or sym.lower() in deny:
            continue
        s.setdefault(sym, []).append((d, op, hi, lo, cl, vol, oi))
    return s, gaps, deny


def stats(rs: list) -> dict:
    if len(rs) < 2:
        return {"n": len(rs), "mean": 0.0, "t": 0.0, "win": 0.0}
    mu = sum(rs) / len(rs)
    sd = math.sqrt(sum((r - mu) ** 2 for r in rs) / (len(rs) - 1))
    win = sum(1 for r in rs if r > 0) / len(rs)
    return {"n": len(rs), "mean": mu, "win": win,
            "t": (mu / (sd / math.sqrt(len(rs)))) if sd > 0 else 0.0}


def main() -> int:
    S, gaps, deny = load()
    print("⭐ 预注册判据下的规则族扫描（⚠ 阈值写死在脚本里，⛔ 测完不改）")
    print("═" * 78)
    print("  判据：**扣成本后年化 > %.0f%% · 回撤 < %.0f%% · t > %.0f** · 样本 ≥ %d"
          % (TH_ANN * 100, TH_DD * 100, TH_T, TH_N))
    print("  ⚠ 注：下方**未扣成本**（如实标）⇒ 真实更差")
    print("  品种 %d（denylist 剔除 %s）" % (len(S), sorted(deny) or "无"))
    print()

    HOLD = 3
    fams = {
        "F1 无过滤突破": lambda s, i, cl, hi_, trs, vol, oi: cl > max(hi_[i - 20:i]),
        "F2 短期反转": lambda s, i, cl, hi_, trs, vol, oi: cl < min(
            [x[3] for x in s[i - 5:i]]),
        "F3 持仓量确认": lambda s, i, cl, hi_, trs, vol, oi: (
            cl > max(hi_[i - 20:i]) and oi is not None and s[i - 5][6] is not None
            and oi > s[i - 5][6]),
        "F4 缩量突破": lambda s, i, cl, hi_, trs, vol, oi: (
            cl > max(hi_[i - 20:i]) and vol is not None
            and vol < sorted([x[5] for x in s[i - 20:i] if x[5]])[10]),
    }
    results = {}
    for name, fn in fams.items():
        rs = []
        for sym, s in S.items():
            if len(s) < 30:
                continue
            hi_ = [x[2] for x in s]
            trs = []
            for j, x in enumerate(s):
                a, b, c = x[2], x[3], x[4]
                trs.append(abs(a - b) if (a is not None and b is not None)
                           else (abs(c - s[j - 1][4]) if j else 0.0))
            for i in range(21, len(s) - HOLD - 1):
                cl = s[i][4]
                if not cl or s[i][0] in gaps.get(sym, set()):
                    continue
                try:
                    if not fn(s, i, cl, hi_, trs, s[i][5], s[i][6]):
                        continue
                except (IndexError, TypeError, ValueError):
                    continue
                e, x = s[i + 1][1], s[i + 1 + HOLD][4]
                if not e or not x:
                    continue
                rs.append(x / e - 1.0)
        st = stats(rs)
        # ⚠ 年化口径：每笔持 3 天 ⇒ 一年约 250/3 笔机会；⚠ 这是"满仓单笔"上界，如实标
        ann = (1.0 + st["mean"]) ** (250.0 / HOLD) - 1.0 if st["n"] else 0.0
        results[name] = (st, ann)
        verdict = ("✅ 过 t 闸" if st["t"] > TH_T else "⛔ 未过 t 闸")
        print("  %-12s n=%-6d 均值 %+.3f%%  胜率 %5.1f%%  **t = %+.2f**  %s"
              % (name, st["n"], st["mean"] * 100, st["win"] * 100, st["t"], verdict))
        if st["n"] < TH_N:
            print("               ⚠ 样本 %d < %d ⇒ 即使显著也不算" % (st["n"], TH_N))

    # ── F5 横截面低波动（月度）──
    print()
    days = sorted({d for s in S.values() for d in [x[0] for x in s]})
    by_month: dict[str, str] = {}
    for d in days:
        by_month[d[:7]] = d
    rebal = sorted(by_month.values())
    nav, peak, maxdd = 1.0, 1.0, 0.0
    navs = []
    for k in range(len(rebal) - 1):
        asof, nxt = rebal[k], rebal[k + 1]
        scored = []
        for sym, s in S.items():
            ds = [x for x in s if x[0] <= asof]
            if len(ds) < 25:
                continue
            trs = []
            for j in range(1, 21):
                x = ds[-j]
                trs.append(abs(x[2] - x[3]) / x[4] if x[4] else 0.0)
            atr = sum(trs) / len(trs)
            scored.append((atr, sym))
        scored.sort()
        picks = [sym for _a, sym in scored[:5]]
        pnl = 0.0
        for sym in picks:
            s = S[sym]
            win_ = [x for x in s if asof < x[0] <= nxt]
            if len(win_) < 2:
                continue
            pnl += 0.2 * (win_[-1][4] / win_[0][4] - 1.0)     # ⚠ 等权 5 个 = 各 20%
        nav *= (1.0 + pnl)
        navs.append(nav)
        peak = max(peak, nav)
        maxdd = max(maxdd, 1.0 - nav / peak)
    yrs = len(days) / 250.0
    ann5 = nav ** (1.0 / max(yrs, 0.1)) - 1.0
    print("  %-12s 期末净值 %.4f  年化 %+.2f%%  **最大回撤 %.2f%%**  （%d 次月度调仓）"
          % ("F5 横截面低波动", nav, ann5 * 100, maxdd * 100, len(rebal) - 1))
    print()
    print("  ⭐⭐ 汇总：**有哪一族同时满足「年化>3% · 回撤<6% · t>2」？**")
    ok = [n for n, (st, ann) in results.items() if st["t"] > TH_T and st["n"] >= TH_N]
    print("     过 t 闸且样本足的：%s" % (ok or "**无**"))
    if ann5 > TH_ANN and maxdd < TH_DD:
        print("     ⚠ F5 满足年化与回撤，但 ⛔ 它**没有 t 值**（组合层面）⇒ 不能算通过预注册判据")
    print()
    print("  ⚠ 三条边界：① 未扣成本 ② 非样本外（族是我列的）③ 主连未复权")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
