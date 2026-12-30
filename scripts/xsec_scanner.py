# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 横截面相对强弱逆【实盘扫描器】（⚠️ 严格纪律版）。

## ⚠️ 纪律（⚠️ 本项目三个伪证换来的）
| # | 纪律 | ⭐ 本器怎么做 |
|---|---|---|
| **1** | ⭐ 用全部可用品种 | ⭐ 库里的 88 个 |
| **2** | ⭐ 剔流动性差 | ⭐ **门槛：近 250 日均量 ≥5 万手** |
| **3** | ⭐ 分档（≥2%）| ⭐ **只做 `|rel| ≥ 2%`** |
| **4** | ⭐ 严格前视 | ⭐ **用 `t−1` 的 rel** |
| **5** | ⭐ 换月检查 | ⚠️ 主连有假跳空 ⇒ ⚠️ 需核对 |

## ⚠️ 用法
```
python -X utf8 scripts/xsec_scanner.py --date 2026-10-08   # ⭐ 用该日收盘算 rel ⇒ 出次日清单
python -X utf8 scripts/xsec_scanner.py --date 2026-10-08 --emit   # ⭐ 写 JSON
```
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
LIQ_MIN = 50000       # ⭐ 纪律 2
REL_MIN = 0.02        # ⭐ 纪律 3
KMAX = 8


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="⭐ 信号日（⚠ 用该日收盘算 rel）")
    ap.add_argument("--topk", type=int, default=KMAX)
    ap.add_argument("--emit", action="store_true")
    ap.add_argument("--liq", type=float, default=LIQ_MIN)
    ap.add_argument("--relmin", type=float, default=REL_MIN)
    a = ap.parse_args()
    print("══════════════════════════════════════════════════════════════")
    print("横截面相对强弱逆 · 扫描器   %s" % dt.datetime.now().isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════")
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    # ⭐ 流动性（⚠ 纪律 2）
    liq = {}
    for s in syms:
        v = [x[0] for x in mc.execute(
            "SELECT volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)) if x[0]]
        liq[s] = sum(v) / len(v) if v else 0.0
    keep = [s for s in syms if s not in DEAD and liq.get(s, 0) >= a.liq]
    print("  ⭐ 库里品种 %d ⇒ ⭐ **过纪律的 %d 个**（剔死品种 + 量≥%.0f）"
          % (len(syms), len(keep), a.liq))
    # ⭐ 信号日
    if a.date:
        d0 = a.date
    else:
        d0 = list(mc.execute(
            "SELECT MAX(trade_date) FROM futures_daily WHERE symbol='rb'"))[0][0]
    print("  ⭐ 信号日 = **%s**（⚠ 用该日收盘算 rel ⇒ 目标 = 次日）" % d0)
    # ⭐ 取该日行情
    row = {}
    for s in keep:
        r = list(mc.execute(
            "SELECT open, close FROM futures_daily WHERE symbol=? AND trade_date=?",
            (s, d0)))
        if r and r[0][0] and r[0][1]:
            row[s] = (r[0][0], r[0][1])
    if len(row) < 8:
        print("  ⛔ 该日数据不足（%d 个）" % len(row))
        mc.close()
        return 2
    # ⭐ 算 rel（⚠ 当日段 − 全市场均值）
    segs = {s: (c / o - 1.0) for s, (o, c) in row.items() if abs(c / o - 1.0) <= 0.20}
    if len(segs) < 8:
        print("  ⛔ 有效段不足")
        mc.close()
        return 2
    avg = sum(segs.values()) / len(segs)
    rel = {s: segs[s] - avg for s in segs}
    print("  ⭐ 全市场当日段均值 = **%+.4f%%** · 参与品种 %d" % (avg * 100, len(segs)))
    print()
    # ⭐ 选极端（⚠ 纪律 3）
    cand = sorted(rel.items(), key=lambda x: -abs(x[1]))
    sel = [(s, r) for s, r in cand[:a.topk] if abs(r) >= a.relmin]
    print("  ── ⭐ 候选（⚠ 按 |rel| 排序 · 只留 ≥%.1f%%）──" % (a.relmin * 100))
    # ⭐ 合约乘数（⚠️ 用 Fuyao 官方表）
    mult = {}
    try:
        vj = json.loads((ROOT / "logs" / "fuyao_varieties.json").read_text(encoding="utf-8"))
        for x in vj:
            mult[str(x.get("variety_code") or "").lower()] = x.get("contract_multiplier")
            mult[str(x.get("variety_code") or "").upper()] = x.get("contract_multiplier")
    except Exception:
        pass
    print("  %-6s %10s %10s %8s %12s %s" % ("品种", "当日段", "rel", "方向", "一手名义", "流动性"))
    print("  " + "-" * 68)
    picks = []
    for s, r in cand[:max(a.topk, 12)]:
        px_ = 0.0
        rr = list(mc.execute(
            "SELECT close FROM futures_daily WHERE symbol=? AND trade_date=?", (s, d0)))
        if rr and rr[0][0]:
            px_ = rr[0][0]
        m_ = mult.get(s) or mult.get(s.lower()) or mult.get(s.upper()) or 1
        ntl = px_ * m_
        mark = "⭐" if abs(r) >= a.relmin and (s, r) in sel else " "
        side = "sell" if r > 0 else "buy"
        print("  %s%-5s %9.4f%% %9.4f%% %8s %12.0f %10.0f"
              % (mark, s, segs[s] * 100, r * 100, side, ntl, liq.get(s, 0)))
        if mark.strip():
            picks.append(dict(variety=s, seg=segs[s], rel=r, side=side,
                              notional=ntl, mult=m_, price=px_))
    print()
    print("  ── ⭐⭐ 下单清单（⚠ 次日开盘执行 · ⭐ 只 %d 个）──" % len(picks))
    for p in picks:
        print("     ⭐ `%s` ⇒ **%s**（rel %+.2f%%）"
              % (p["variety"], p["side"], p["rel"] * 100))
    print()
    tot = sum(p["notional"] for p in picks)
    print("  ⭐ 合计一手名义 = %.0f 元 ⇒ ⭐ 保证金 ≈ %.0f 元（%.2f%% NAV · ⚠ 按 9%%）"
          % (tot, tot * 0.09, tot * 0.09 / 5e6 * 100))
    print()
    print("  ── ⭐ 执行步（⚠ 顺序不能变）──")
    print("     ① ⭐ **换月检查**：`panda quote <品种>` ⇒ `preclose` 与库 close 偏差 <2%")
    print("     ② ⭐ 次日**开盘**用限价单")
    for p in picks:
        print("        panda order --symbol %s --direction %s --offset open --volume 1 --price <实时open> -y"
              % (p["variety"], p["side"]))
    print("     ③ ⭐ **当日收盘前平仓**（⚠ 只做日段）")
    if a.emit and picks:
        out = ROOT / "logs" / ("xsec_signal_%s.json" % d0.replace("-", ""))
        out.write_text(json.dumps(dict(signal_date=d0, mkt_seg=avg, picks=picks),
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        print()
        print("  ✅ 已写 %s" % out.name)
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只用主连日线**（⚠️ 换月日有假跳空 ⇒ ⚠️ 必须做换月检查）")
    print("     ② ⚠ **逐年只 2 年显著**（⚠️ 这是已声明的弱点）")
    print("     ③ ⛔ 本器不下单")
    mc.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
