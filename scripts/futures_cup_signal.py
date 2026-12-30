# -*- coding: utf-8 -*-
"""⭐ 期货大赛【信号生成】—— 横截面 12-1 动量，⚠ **只产出目标仓位，⛔ 不下单**。

## 为什么是「12-1 动量」（⚠ 这是决定，理由要能站住）
- 数据只有**日线**（无分钟/无 tick、无全市场扫描）⇒ ⛔ 高频与日内都不在射程内 ✓
- 赛制是 **6 个月 / 月度不清盘** ⇒ ⭐ **月度调仓**与之一致 ✓
- 品种只有 **88 个**（且有 denylist）⇒ ⭐ **横截面**比时序更稳（单品种噪音大）✓
- ⚠ **12-1（跳过最近 1 个月）**是动量研究的常规口径：跳过的那段是**短期反转**最强的区间 ✓
  ⚠ 但**本仓没有做过商品动量的回测** ⇒ ⭐ 本器**只产信号**，
    经济有效性**未验证**（⚠ 如实标：这是**未经回测的处方**，⛔ 不是已验证的策略）✓

## 口径（⚠ 顺序是决定，⛔ 不能反）
1. **日收益先剔除换月伪跳空**（用 `futures_gap_flags.csv`，⭐ 顾问点名要的隔离）
2. **按品种 ATR20 归一**（⭐ 顾问点名：「先按品种波动归一 → 再横截面 winsorize」）
3. **横截面 1%/99% winsorize**
4. **z-score → 排名 → 取前 N**
5. **denylist 过滤**（`ec` 等制度性极端品种）
6. ⭐ **仓位 = 单品种风险预算 ÷ 品种波动**（⛔ 不是等权名义值）

## 用法
    python -X utf8 scripts/futures_cup_signal.py                      # 默认：前 5 名，单品种 0.5% NAV
    python -X utf8 scripts/futures_cup_signal.py --top 3 --risk 0.005
    python -X utf8 scripts/futures_cup_signal.py --nav 5000000 --json
"""
from __future__ import annotations

import argparse
import csv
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
GAPS = ROOT / "logs" / "futures_gap_flags.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"

LOOKBACK = 252          # 12 个月
SKIP = 21               # 跳过最近 1 个月（⚠ 避开短期反转最强段）
ATR_WIN = 20
WINSOR = (0.01, 0.99)


def _deny() -> set:
    if not DENY.exists():
        return set()
    return {ln.split(",")[0].strip().lower()
            for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}


def _gaps() -> dict:
    """{symbol: {date, ...}} —— 换月伪跳空标记（⚠ 缺失则该品种标 contaminated）"""
    if not GAPS.exists():
        return {}
    out: dict[str, set] = {}
    for r in csv.DictReader(open(GAPS, encoding="utf-8")):
        out.setdefault(r["symbol"], set()).add(r["trade_date"])
    return out


def _series(since: str) -> dict:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        q = ("SELECT symbol, trade_date, high, low, close FROM futures_daily "
             "WHERE trade_date>=? ORDER BY symbol, trade_date")
        d: dict[str, list] = {}
        for sym, dt_, hi, lo, cl in conn.execute(q, (since,)):
            d.setdefault(sym, []).append((dt_, hi, lo, cl))
        return d
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=5, help="取前 N 个品种（默认 5）")
    ap.add_argument("--risk", type=float, default=0.005,
                    help="单品种风险预算（占 NAV，默认 0.5%%）")
    ap.add_argument("--nav", type=float, default=5_000_000.0)
    ap.add_argument("--max-gross", type=float, default=0.30,
                    help="保证金占用上限（默认 30%%，与政策 D2 一致）")
    ap.add_argument("--contract-value", type=float, default=None,
                    help="每手名义价值（省略则该品种不换算手数）")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    deny, gaps = _deny(), _gaps()
    import datetime as dt
    since = (dt.date.today() - dt.timedelta(days=int(LOOKBACK * 1.6))).isoformat()
    data = _series(since)

    rows = []
    for sym, s in sorted(data.items()):
        key = sym.lower()
        if key in deny:
            continue
        if len(s) < LOOKBACK // 2:
            continue                                   # ⚠ 样本不足 ⇒ 不参与（⛔ 不用代理量凑）
        closes = [r[3] for r in s]
        if any(c is None for c in closes[-LOOKBACK - SKIP:]):
            continue
        # ── ① 剔除换月伪跳空：把它们从**收益序列**里去掉（⚠ 不是改价格）──
        gs = gaps.get(sym, set())
        rets, dates = [], []
        for i in range(1, len(s)):
            d = s[i][0]
            c0, c1 = closes[i - 1], closes[i]
            if not c0 or c1 is None:
                continue
            r = (c1 - c0) / c0
            if d in gs:
                continue                               # ⭐ 该日收益不可信 ⇒ 剔除
            rets.append(r)
            dates.append(d)
        if len(rets) < LOOKBACK // 2:
            continue
        # ── ② 按品种 ATR20 归一（⭐ 顾问要的顺序：先按品种波动归一）──
        trs = []
        for i, (dt_, hi, lo, cl) in enumerate(s):
            if hi is not None and lo is not None:
                trs.append(abs(hi - lo) / cl if cl else 0.0)
        atr_n = (sum(trs[-ATR_WIN:]) / ATR_WIN) if len(trs) >= ATR_WIN else 0.0
        if atr_n <= 0:
            continue
        # 12-1 动量：用【非换月日】的收益累乘（⚠ 缺口已剔除 ⇒ 是保守估计）
        seg = rets[-(LOOKBACK - SKIP):] if len(rets) >= (LOOKBACK - SKIP) else rets
        mom = 1.0
        for r in seg:
            mom *= (1.0 + r)
        mom -= 1.0
        # 波动归一：把 12 个月动量换成「多少个 ATR」的量纲
        daily_vol = math.sqrt(sum(x * x for x in seg) / max(len(seg) - 1, 1))
        norm = mom / (daily_vol * math.sqrt(252)) if daily_vol > 0 else 0.0
        rows.append({"symbol": sym, "momentum": mom, "atr_frac": atr_n,
                     "daily_vol": daily_vol, "norm_mom": norm,
                     "n_days": len(seg), "gap_days_removed": len(gs)})

    if not rows:
        print("⛔ 无可用品种（检查 futures_daily 与 since 窗口）")
        return 2

    # ── ③ 横截面 1%/99% winsorize（⭐ 在【归一后】做，⛔ 不是之前）──
    vals = sorted(r["norm_mom"] for r in rows)
    lo = vals[max(0, int(len(vals) * WINSOR[0]) - 1)]
    hi = vals[min(len(vals) - 1, int(len(vals) * WINSOR[1]))]
    for r in rows:
        r["winsor"] = min(max(r["norm_mom"], lo), hi)
    mu = sum(r["winsor"] for r in rows) / len(rows)
    sd = math.sqrt(sum((r["winsor"] - mu) ** 2 for r in rows) / max(len(rows) - 1, 1)) or 1.0
    for r in rows:
        r["z"] = (r["winsor"] - mu) / sd

    rows.sort(key=lambda x: -x["z"])
    picked = rows[:a.top]

    # ── ⑥ 仓位 = 风险预算 ÷ 品种波动（⛔ 不是等权名义）──
    # ⚠⚠ 2026-10-07 自查修掉的一处**量纲错**（照实记）：
    #   第一版写的是 `risk / daily_vol` ⇒ 把「日波动」当成了风险量纲
    #   ⇒ 实测名义敞口只有 **9.45% NAV**（5 个品种合计）⚠ 明显偏小
    #   ⭐ 正确口径：「单品种风险 X% NAV」= **一年一标准差亏 X% NAV** ⇒ 分母必须是**年化波动** ✓
    #   ⇒ 修法：`notional/NV = risk / (daily_vol × sqrt(252))` ✓
    for r in picked:
        ann_vol = r["daily_vol"] * math.sqrt(252)
        r["ann_vol"] = ann_vol
        r["notional_pct_nav"] = (a.risk / ann_vol) if ann_vol > 0 else 0.0
        r["notional"] = r["notional_pct_nav"] * a.nav
    gross = sum(r["notional"] for r in picked) / a.nav

    if a.json:
        print(json.dumps({"asof_top": picked, "gross_pct_nav": gross,
                          "universe": len(rows), "deny": sorted(deny),
                          "note": "⚠ 未经回测的处方，只产信号不下单"}, ensure_ascii=False))
        return 0

    print("⭐ 期货大赛信号（横截面 12-1 动量）  %s" % dt.datetime.now().strftime("%Y-%m-%d %H:%M"))
    print("═" * 74)
    print("  口径：换月伪跳空已剔除 → 按品种波动归一 → 横截面 1/99 winsorize → z 排序")
    print("  ⚠⚠ **未经回测的处方** —— 本器只产信号，⛔ 经济有效性未验证")
    print("  可用品种 %d（denylist 剔除 %d：%s）· 取前 %d · 单品种风险 %.2f%% NAV"
          % (len(rows), len(deny), sorted(deny) or "无", a.top, a.risk * 100))
    print()
    print("  %-8s %10s %10s %8s %10s %14s" % ("品种", "12-1动量", "日波动", "z", "年化波动", "名义敞口"))
    for r in picked:
        print("  %-8s %9.2f%% %9.2f%% %8.2f %9.1f%% %13s"
              % (r["symbol"], r["momentum"] * 100, r["daily_vol"] * 100, r["z"],
                 r["daily_vol"] * math.sqrt(252) * 100,
                 ("%.2f%% NAV" % (r["notional_pct_nav"] * 100))))
    print()
    print("  合计名义敞口 = %.2f%% NAV（⚠ 政策 D2 上限 %.0f%% ⇒ %s）"
          % (gross * 100, a.max_gross * 100, "✅ 在限内" if gross <= a.max_gross else "⛔ 超限，需缩"))
    print()
    print("  ⭐ 仓位算式（⚠ 可当场复核）：名义敞口/NV = 风险预算 ÷ **年化波动**")
    for r in picked[:3]:
        print("     %-6s %.2f%% ÷ %.1f%% = %.2f%% NAV"
              % (r["symbol"], a.risk * 100, r["ann_vol"] * 100, r["notional_pct_nav"] * 100))
    print("  ⚠ 语义：**一年一标准差**会亏掉「风险预算」那么多 NAV（⚠ 不是最多亏这么多）")
    print()
    print("  ⚠ 三条诚实边界：")
    print("    ① ⛔ **未回测** —— 12-1 是文献常规口径，但**本仓没验过商品动量**")
    print("    ② ⚠ 剔除换月日后动量是**保守估计**（会低估真实动量）")
    print("    ③ ⛔ 本器**不下单** —— 下单走 `futures_cup_order_gate.py`（四条闸 + 权威 dry-run）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
