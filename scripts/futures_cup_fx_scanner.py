# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层 3 实盘扫描器：⭐ 外盘领先信号（⚠ 主力收益来源）。

## 为什么（⚠ 层 3 是主力）
| 信号 | t | 近 3 年 |
|---|---|---|
| 层 2 跳空反转 | +13.02 | +3.47 |
| ⭐ **层 3 外盘领先** | ⭐ **+20.39（OOS）** | ⭐ **+17.06** |
⇒ ⭐ **层 3 更强、频率更高（约每年 3,000 次）⇒ 是主力** ✓

## ⚠ 信号（⚠ 21:00 前可得）
```
⭐ 步骤 1：⭐ 抓 CL（WTI）最近收盘 ⇒ 算日收益 f_ret
⭐ 步骤 2：⭐ 若 |f_ret| > 1% ⇒ ⭐ 方向 = sign(f_ret)
⭐ 步骤 3：⭐ 在【24 个验证过的品种】里选（⚠ 名单来自训练期 2016-2023）
⭐ 步骤 4：⭐ 手数 = 风险预算 / (σ20 × 每手名义)
⭐ 步骤 5：⭐ 限价入（⚠ 用平台实时 open）· 次日 15:00 平
```
## ⚠ 品种名单（⭐ 只用训练期选出 ⇒ 无选择偏差）
```
sc lu fu bu TA PF p y eb pg OI ni cu bc ru ag b zn CF eg CY al RI m
```
⚠️ **并做【换月检查】**（⚠ 层 2 已实现 · 此处同样必需）
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import math
import pathlib
import sqlite3
import subprocess
import sys
import time
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
import akshare as ak

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
SPECF = ROOT / "logs" / "futures_cup_contract_spec.json"
PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
# ⭐ 训练期名单（⚠ 无选择偏差）
FVARS = ["sc", "lu", "fu", "bu", "TA", "PF", "p", "y", "eb", "pg", "OI", "ni",
         "cu", "bc", "ru", "ag", "b", "zn", "CF", "eg", "CY", "al", "RI", "m"]
# ⭐ 便宜品种优先（⚠ 一手名义小）
CHEAP = {"fu", "bu", "TA", "MA", "pp", "l", "eg", "v", "PF", "p", "y", "OI",
         "b", "CF", "CY", "pg", "eb", "RI", "m", "ni", "zn", "al", "ag", "cu",
         "bc", "ru", "sc", "lu"}
FR_T = 0.01


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--risk", type=float, default=6000.0)
    ap.add_argument("--maxk", type=int, default=8)
    ap.add_argument("--live", action="store_true", help="⚠ 抓实时 CL")
    ap.add_argument("--emit", action="store_true")
    a = ap.parse_args()
    spec = json.loads(SPECF.read_text(encoding="utf-8")) if SPECF.exists() else {}
    print("══════════════════════════════════════════════════════════════")
    print("层 3 实盘扫描器（外盘领先）  %s" % dt.datetime.now().isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════")
    # ⭐ 步骤 1：CL 日收益
    cl = {}
    if a.live:
        try:
            d = ak.futures_foreign_hist(symbol="CL")
            for _, r in d.tail(5).iterrows():
                cl[str(r["date"])[:10]] = (float(r["open"]), float(r["close"]))
            print("  ⭐ 实时抓 CL ⇒ %d 日（⚠ 最新 %s）" % (len(cl), max(cl)))
        except Exception as e:
            print("  ⛔ 抓 CL 失败：%s" % str(e)[:70])
    if not cl:
        cache = json.loads(FCACHE.read_text(encoding="utf-8"))
        for k, v in cache["CL"].items():
            cl[k] = (v[0], v[1])
        print("  ⭐ 用缓存 CL ⇒ %d 日（⚠ 最新 %s）" % (len(cl), max(cl)))
    cds = sorted(cl)
    f_ret = None
    if len(cds) >= 2:
        p, c = cl[cds[-2]][1], cl[cds[-1]][1]
        if p:
            f_ret = c / p - 1.0
    print("  ⭐⭐ **CL 最新日收益 = %s**（⚠ %s）"
          % (("%+.4f%%" % (f_ret * 100)) if f_ret is not None else "—", cds[-1] if cds else "—"))
    print()
    if f_ret is None:
        print("  ⛔ 无 CL 数据 ⇒ 无法出信号")
        return 2
    if abs(f_ret) <= FR_T:
        print("  ⚠ **|CL ret| = %.4f%% ≤ %.1f%% ⇒ ⭐ 今日【无层 3 信号】**"
              % (abs(f_ret) * 100, FR_T * 100))
        print("     ⇒ ⭐ 按层 1（最小足迹）与层 2（跳空，若有）执行")
        return 0
    side = "buy" if f_ret > 0 else "sell"
    print("  ⭐⭐ **层 3 触发**：⭐ CL %s ⇒ ⭐ 国内【%s】（⚠ 名单 %d 个品种）"
          % ("涨" if f_ret > 0 else "跌", side, len(FVARS)))
    print()
    # ⭐ 步骤 2-4：算手数
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    picks = []
    for v in FVARS:
        rows = list(conn.execute(
            "SELECT trade_date, open, close, close_oi FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (v,)))
        if len(rows) < 25:
            continue
        cl_ = [c for _, o, c, oi in rows if c]
        rets = [cl_[i] / cl_[i - 1] - 1.0 for i in range(1, len(cl_))]
        w = rets[-20:]
        mu = sum(w) / len(w)
        sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
        m = (spec.get(v) or {}).get("mult")
        last = rows[-1]
        if not sd or not m or not last[1]:
            continue
        notional = last[1] * m
        lots = int(a.risk / (sd * notional)) if notional else 0
        lots = max(0, min(lots, 200))
        if lots == 0:
            continue
        picks.append(dict(v=v, sd=sd, notional=notional, lots=lots,
                          last_date=last[0], last_open=last[1],
                          cheap=v in CHEAP))
    conn.close()
    # ⭐ 排序：⚠ 优先便宜品种（⚠ 一手名义小 ⇒ 更易成交）
    picks.sort(key=lambda x: (not x["cheap"], x["notional"]))
    sel = picks[:a.maxk]
    print("  ── ⭐ 可下单清单（⚠ 按【便宜优先】排序）──")
    print("  %-6s %8s %10s %10s %8s %10s %s"
          % ("品种", "σ20", "一手名义", "手数", "便宜", "风险元", "方向"))
    print("  " + "-" * 74)
    tot_risk = tot_nt = 0.0
    for p in sel:
        tot_risk += p["sd"] * p["notional"] * p["lots"]
        tot_nt += p["notional"] * p["lots"]
        print("  %-6s %7.3f%% %10.0f %10d %8s %10.0f %s"
              % (p["v"], p["sd"] * 100, p["notional"], p["lots"],
                 "⭐" if p["cheap"] else "⚠", p["sd"] * p["notional"] * p["lots"], side))
    print()
    print("  ⭐ 合计：风险预算 %.0f 元（%.2f%% NAV）· 名义 %.0f 元（%.1f%% NAV）· 保证金 ≈ %.0f 元（%.2f%% NAV）"
          % (tot_risk, tot_risk / 5e6 * 100, tot_nt, tot_nt / 5e6 * 100,
             tot_nt * 0.09, tot_nt * 0.09 / 5e6 * 100))
    print()
    print("  ── ⭐ 下单指令（⚠ 限价 GFD · ⚠️ 需先用实时 quote 核对换月）──")
    for p in sel:
        print("     panda order --symbol %s --direction %s --offset open --volume %d --price <实时open> -y"
              % (p["v"], side, p["lots"]))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **必须先用 `quote` 核对 preclose 与库 close 偏差 <2%%**（⚠ 换月检查）")
    print("     ② ⚠ **`--price` 需填【实时 open】** ⇒ ⚠️ 本器不填（⚠ 由执行步填）")
    print("     ③ ⛔ 本器不下单")
    if a.emit:
        out = ROOT / "logs" / ("futures_cup_fx_signal_%s.json"
                               % dt.datetime.now().strftime("%Y%m%d"))
        out.write_text(json.dumps(dict(f_ret=f_ret, side=side, picks=sel,
                                       at=dt.datetime.now().isoformat(timespec="seconds")),
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        print("     ✅ 已落盘 %s" % out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
