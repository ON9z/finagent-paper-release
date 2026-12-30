# -*- coding: utf-8 -*-
"""⭐ 盘后也能测的【成交额 ↔ 冲击成本】工具（⚠ 只读，⛔ 不写库）。

## 为什么不用"买卖价差"来测成本（⚠ 一手实测的教训）
2026-10-07 19:4x（**休市**）实测快照：
```
SHFE.rb2601  最新价 3165  买一 3115  卖一 3165   ← ⚠ 价差 50 点 = **不合理**
DCE.m2601    最新价 3143  买一 nan   卖一 nan    ← ⚠ 无数据
```
⇒ ⛔ **盘后的盘口是过期/残留的** ⇒ ⭐ **不能用它测真实价差** ✓
⭐ 所以本器改测**盘后仍可得**的量：**日成交额**（⇒ 冲击成本代理）✓

## 口径（⚠ 写死）
- **日成交额** = `close × volume × volume_multiple`
  ⚠ `volume_multiple` **不在我的库表里** ⇒ ⭐ 从 tqsdk 取（⚠ 已验 `get_quote` 给得到）✓
- **我方下单额占比** = `单笔名义 ÷ 日成交额`
  ⇒ ⭐ 这个比值**就是冲击成本的量级**（⚠ 业界常用的粗略代理）✓
- ⭐ **判据**（⚠ 先说清）：若占比 < **0.1%** ⇒ 冲击成本可忽略；
  ⚠ > 1% ⇒ 会明显吃价 ✓

## 用法
    python -X utf8 scripts/futures_cup_impact.py --notional 50000
    python -X utf8 scripts/futures_cup_impact.py --notional 25000 --top 12
"""
from __future__ import annotations

import argparse
import collections
import pathlib
import re
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--notional", type=float, default=50_000.0,
                    help="单笔名义金额（⚠ 政策里是每条腿 2.5 万）")
    ap.add_argument("--top", type=int, default=15)
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    asof = (conn.execute("SELECT MAX(trade_date) FROM futures_daily").fetchone() or [""])[0]
    rows = list(conn.execute(
        "SELECT symbol, exchange, close, volume, close_oi FROM futures_daily "
        "WHERE trade_date=? ORDER BY symbol", (asof,)))
    conn.close()

    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    from tqsdk import TqApi, TqAuth
    api = TqApi(auth=TqAuth(env["TQ_USER"].strip(), env["TQ_PASSWORD"].strip()))
    # ⚠ 取主力合约的乘数（⚠ 用 KQ.m@ 主连的 underlying_symbol 更稳）
    mult: dict[str, float] = {}
    main: dict[str, str] = {}
    try:
        for sym, ex, *_rest in rows:
            if sym.lower() in deny:
                continue
            code = "KQ.m@%s.%s" % (ex, sym)
            try:
                q = api.get_quote(code)
                u = q.get("underlying_symbol")
                m = q.get("volume_multiple")
                if u:
                    main[sym] = u
                if m and m == m:                       # ⚠ 排除 nan
                    mult[sym] = float(m)
            except Exception:                          # noqa: BLE001
                pass
    finally:
        api.close()
    print("⭐ 冲击成本代理：单笔名义 ÷ 日成交额（⚠ 只读，asof = %s）" % asof)
    print("═" * 80)
    print("  单笔名义 = %.0f 元 · 品种 %d 个 · 取到乘数 %d 个" % (a.notional, len(rows), len(mult)))
    print()
    res = []
    for sym, ex, cl, vol, oi in rows:
        if sym.lower() in deny or cl is None or not vol:
            continue
        m = mult.get(sym)
        if not m:
            continue
        turn = cl * vol * m
        if turn <= 0:
            continue
        res.append({"symbol": sym, "ex": ex, "close": cl, "turnover": turn,
                    "pct": a.notional / turn, "main": main.get(sym, "?"), "mult": m})
    res.sort(key=lambda r: r["pct"])
    # ⚠⚠ 2026-10-07 追加【成交额门槛】分层（照实记起因）：
    #   第一版直接报"最差 14.8017%" ⇒ ⚠ 那多半是**日成交额极小的非主力品种**
    #   （⚠ 如某品种当日只成交几十万）⇒ ⭐ 把"不活跃品种"与"活跃品种"**分开报** ✓
    #   ⭐ 理由：路径 A 只会在**流动性够**的品种上做（⚠ 政策还有"成交量≥20日均量30%"的闸）✓
    FLOOR = 1e8
    act = [r for r in res if r["turnover"] >= FLOOR]
    thin = [r for r in res if r["turnover"] < FLOOR]
    print("  %-8s %-6s %14s %12s %10s  %s" % ("品种", "交易所", "日成交额(亿)",
                                               "占比", "主力合约", "判定"))
    print("  " + "─" * 74)
    for r in res[:a.top]:
        v = r["pct"] * 100
        flag = "✅ 可忽略" if v < 0.1 else ("⚠ 注意" if v < 1.0 else "⛔ 会吃价")
        print("  %-8s %-6s %14.2f %11.4f%% %10s  %s"
              % (r["symbol"], r["ex"], r["turnover"] / 1e8, v, r["main"], flag))
    print()
    print("  ⭐ 判据（⚠ 预先写死）：占比 < 0.1%% ⇒ 冲击可忽略 ｜ > 1%% ⇒ 明显吃价")
    print("     ⭐ **分层**：日成交额 ≥ %.0f 亿 = 活跃 **%d 个** ｜ < 该额 = 清淡 **%d 个**"
          % (FLOOR / 1e8, len(act), len(thin)))
    for lab, grp in (("活跃", act), ("清淡", thin)):
        if not grp:
            continue
        med = grp[len(grp) // 2]["pct"] * 100
        worst = grp[-1]["pct"] * 100
        print("     %-2s：中位 **%.4f%%** · 最差 **%.4f%%**（%s）"
              % (lab, med, worst, grp[-1]["symbol"]))
    if act:
        w = act[-1]
        print("     ⇒ ⭐ 单笔 %.0f 元在**最清淡的活跃品种**（%s）上也只有 %.4f%% ⇒ %s"
              % (a.notional, w["symbol"], w["pct"] * 100,
                 "✅ 冲击可忽略" if w["pct"] * 100 < 0.1 else "⚠ 需注意"))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⛔ **这是【代理】，不是实测滑点** —— ⚠ 真实滑点要盘口数据，"
          "而**盘后盘口是过期的**（⚠ 见文件头实测）✓")
    print("     ② ⚠ 手续费**不在**本器里（⚠ 那要费率表，我没有）")
    print("     ③ ⚠ 乘数从 tqsdk `get_quote` 取（⚠ 库表里没有该列）")
    print("     ④ ⭐ **盘口价差的正确测法 = 明天开盘后抓 tick**（⚠ 已验 `get_tick_serial` 可用）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
