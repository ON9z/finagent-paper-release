# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层 3 最终执行器：⭐ 自动取【最近已收盘的 CL】⇒ 出信号 + 手数。

## ⚠ 核心规则（⚠ 由分钟线检验定死）
```
⭐ 层 3 的收益【全部来自夜盘】（21:00 → 02:30）：
   ⭐ 夜盘段：净 +0.2054% · t=+24.05 · 胜率 55.5%（⚠ 近 3 年 t=+12.09）
   ⛔ 日盘段：净 −0.0257% · t=−4.52（⚠ 负的！）
⇒ ⭐⭐ **所以必须在【21:00 夜盘开盘】建仓** ✓
⭐ 而 21:00 时可得的最新【已完成】CL 收盘 = 【前一日】的那个
   ⚠️ 因为 CL 的"d 日"收盘 ≈ 北京 d+1 凌晨 3 点
⇒ ⭐ **规则：⭐ 交易日 D 的 21:00（即 D−1 晚）⇒ 用 CL 的【最近已收盘日】**
   ⭐ 等价：⭐ `F = max{ x : x 的收盘时刻 ≤ D−1 21:00 }` ≈ **x ≤ D−2**（日历）
```
⚠️ **本器自动完成这一步，⛔ 不让执行者猜** ✓
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import pathlib
import sqlite3
import sys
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
FVARS = ["sc", "lu", "fu", "bu", "TA", "PF", "p", "y", "eb", "pg", "OI", "ni",
         "cu", "bc", "ru", "ag", "b", "zn", "CF", "eg", "CY", "al", "RI", "m"]
CHEAP = {"fu", "bu", "TA", "PF", "p", "y", "OI", "b", "CF", "CY", "pg", "eb",
         "RI", "m", "eg", "zn", "al", "ag", "ni", "cu", "bc", "ru", "sc", "lu"}
FR_T = 0.01            # ⭐ |CL ret| > 1%


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--risk", type=float, default=6000.0)
    ap.add_argument("--maxk", type=int, default=8)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--date", default=None, help="⭐ 目标交易日 D（默认=明天）")
    a = ap.parse_args()
    spec = json.loads(SPECF.read_text(encoding="utf-8")) if SPECF.exists() else {}
    print("══════════════════════════════════════════════════════════════")
    print("层 3 执行器（外盘领先 · ⚠ 自动取最近已收盘 CL）  %s"
          % dt.datetime.now().isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════")
    # ⭐ 目标交易日（⚠ 取下一个【交易日】⇒ 跳过周末）
    today = dt.date.today()
    if a.date:
        D = dt.date.fromisoformat(a.date)
    else:
        D = today + dt.timedelta(days=1)
        while D.weekday() >= 5:          # ⚠ 跳过周六(5)/周日(6)
            D += dt.timedelta(days=1)
    # ⭐ 夜盘起始日 = 上一个交易日（⚠️ 跳周末回退）
    PB = D - dt.timedelta(days=1)
    while PB.weekday() >= 5:
        PB -= dt.timedelta(days=1)
    print("  ⭐ 目标交易日 D = **%s**（⚠ 其夜盘在 **%s 21:00** 开始）"
          % (D.isoformat(), PB.isoformat()))
    # ⭐ CL 数据
    cl = {}
    if a.live:
        try:
            d = ak.futures_foreign_hist(symbol="CL")
            for _, r in d.iterrows():
                cl[str(r["date"])[:10]] = (float(r["open"]), float(r["close"]))
            print("  ⭐ 实时抓 CL ⇒ %d 日" % len(cl))
        except Exception as e:
            print("  ⛔ 抓 CL 失败：%s" % str(e)[:70])
    if not cl:
        cache = json.loads(FCACHE.read_text(encoding="utf-8"))
        cl = {k: (v[0], v[1]) for k, v in cache["CL"].items()}
        print("  ⭐ 用缓存 CL ⇒ %d 日" % len(cl))
    cds = sorted(cl)
    # ⭐⭐ 关键：⭐ 取【已收盘】的 CL（⚠ 保守 —— 只取 ≤ D−2 日历日）
    # ⭐ 规则：⭐ 进场在 (D−1) 21:00 ⇒ ⭐ CL 的收盘时刻 ≈ 北京次日 03:00
    #    ⇒ ⭐ 所以可用的是【日历日 ≤ D−1】的 CL（⚠ 其收盘在 D−1 凌晨，早于 D−1 21:00）
    cutoff = (D - dt.timedelta(days=1)).isoformat()
    usable = [x for x in cds if x < cutoff]
    print()
    print("  ⭐⭐ 时序规则：⭐ 只取 CL 日历日 ≤ **%s**（⚠ = D−2 · 因 CL 收盘在 D−1 凌晨）"
          % cutoff)
    if len(usable) < 2:
        print("  ⛔ 可用 CL 日不足")
        return 2
    F = usable[-1]
    Fp = usable[-2]
    p, c = cl[Fp][1], cl[F][1]
    f_ret = c / p - 1.0
    print("     ⭐ **用 CL %s ⇒ 收益 = %+.4f%%**（⚠ 前收 %s = %.2f · 本次收 = %.2f）"
          % (F, f_ret * 100, Fp, p, c))
    print("     ⚠ [对照] 最新 CL 是 %s（⚠️ 但它【尚未收盘】⇒ 用它会前视）" % cds[-1])
    print()
    if abs(f_ret) <= FR_T:
        print("  ⚠ |CL ret| = %.4f%% ≤ %.1f%% ⇒ ⭐ **层 3 今日无信号**"
              % (abs(f_ret) * 100, FR_T * 100))
        return 0
    side = "buy" if f_ret > 0 else "sell"
    print("  ⭐⭐ **层 3 触发**：CL %s ⇒ 国内 **%s**"
          % ("涨" if f_ret > 0 else "跌", "做多" if f_ret > 0 else "做空"))
    print()
    # ⭐ 手数
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    picks = []
    for v in FVARS:
        rows = list(conn.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (v,)))
        if len(rows) < 25:
            continue
        cl_ = [cc for _, o, cc in rows if cc]
        rets = [cl_[i] / cl_[i - 1] - 1.0 for i in range(1, len(cl_))]
        w = rets[-20:]
        mu = sum(w) / len(w)
        sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
        m = (spec.get(v) or {}).get("mult")
        if not sd or not m or not rows[-1][1]:
            continue
        nt = rows[-1][1] * m
        lots = max(0, min(int(a.risk / (sd * nt)), 200)) if nt else 0
        if lots == 0:
            continue
        picks.append(dict(v=v, sd=sd, notional=nt, lots=lots, cheap=v in CHEAP))
    conn.close()
    picks.sort(key=lambda x: (not x["cheap"], x["notional"]))
    sel = picks[:a.maxk]
    print("  ── ⭐ 下单清单（⭐ 便宜优先）──")
    print("  %-6s %8s %10s %8s %6s %s" % ("品种", "σ20", "一手名义", "手数", "便宜", "方向"))
    print("  " + "-" * 56)
    tot = tr = 0.0
    for x in sel:
        tr += x["sd"] * x["notional"] * x["lots"]
        tot += x["notional"] * x["lots"]
        print("  %-6s %7.3f%% %10.0f %8d %6s %s"
              % (x["v"], x["sd"] * 100, x["notional"], x["lots"],
                 "⭐" if x["cheap"] else "⚠", side))
    print()
    print("  ⭐ 合计：风险 %.0f 元（%.2f%% NAV）· 名义 %.0f 元（%.1f%% NAV）· 保证金 ≈ %.0f 元（%.2f%% NAV）"
          % (tr, tr / 5e6 * 100, tot, tot / 5e6 * 100, tot * 0.09, tot * 0.09 / 5e6 * 100))
    print()
    print("  ── ⭐ 执行步（⚠ 顺序不能变）──")
    print("     ① ⭐ 先用 `quote <品种>` 核对：⭐ **`preclose` 与库 close 偏差 < 2%%**（换月检查）")
    print("     ② ⭐ 用【实时 open】做限价 ⇒ `--price <实时open>`")
    for x in sel:
        print("        panda order --symbol %s --direction %s --offset open --volume %d --price <实时open> --client-order-id fx-%s-%s -y"
              % (x["v"], side, x["lots"], F.replace("-", ""), x["v"]))
    print("     ③ ⭐ 次日 15:00 前平仓（⚠ 但【收益来自夜盘】⇒ ⭐ 可考虑【夜盘结束时】就平）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只取 CL ≤ D−2**（⚠️ 保守 · ⭐ 若确认 CL 收盘时刻可放宽到 D−1）")
    print("     ② ⚠ **未含保证金总量约束**（⚠️ 保证金约 %.1f%% NAV）" % (tot * 0.09 / 5e6 * 100))
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
