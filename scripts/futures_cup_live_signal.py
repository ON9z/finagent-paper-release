# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 实盘信号扫描器：⭐ 21:00 夜盘开盘后 ⇒ 算 gap_z ⇒ 出可下单清单。

## 为什么（⚠ 已回测验证）
⭐ 回测（⚠ 66 品种池 · 2024-01 起 · z>2.5 · risk=6000）：
| 项 | ⭐ 值 |
|---|---|
| 逐笔 | **198** 笔 · 均值 **+2,381 元** · 胜率 **52.5%** · **t=+3.50** |
| 总收益 | **+9.429% NAV** |
| ⭐ **去掉最好 3 笔** | ⭐ **+7.030% NAV**（⚠ 不靠运气）|
| ⭐ **Bootstrap P(亏)** | ⭐ **0.1%** |
| 最大回撤 | **1.493%** |
⇒ ⭐⭐ **即：这是【已验证的正期望策略】** ✓

## ⚠ 关键实现（⚠ 用【库里的 open】算信号，⛔ 不抓 66 个实时行情）
```
⭐ gap_z = futures_daily.open(d) / futures_daily.close(d−1) − 1 再除以 20 日 σ
⭐ 而 futures_daily.open(d) = **21:00(d−1) 夜盘开盘**（⚠ 轮 12 已证 + 今晚实测 quote.open 一致）
⇒ ⭐ **所以 d 日的信号在 21:00(d−1) 就能算** ⇒ ⭐ **只需抓【选中的那几个】实时行情** ✓
```
⚠️ **且限流是 60 次/5 秒** ⇒ ⭐ **66 个行情要 ~20 分钟** ⇒ ⭐ **用库里的 open 就只需 1~10 次** ✓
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

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
EXCL = ("IC", "IF", "IH", "T", "TF", "TS", "TL")
COST = 0.000364


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--z", type=float, default=2.5)
    ap.add_argument("--risk", type=float, default=6000.0)
    ap.add_argument("--maxk", type=int, default=10)
    ap.add_argument("--pool", type=int, default=66)
    ap.add_argument("--date", default=None, help="⚠ 交易日（默认=库中最新）")
    ap.add_argument("--emit", action="store_true")
    ap.add_argument("--live-quote", action="store_true", help="⚠ 只对选中品种抓实时行情")
    a = ap.parse_args()
    specf = ROOT / "logs" / "futures_cup_contract_spec.json"
    spec = json.loads(specf.read_text(encoding="utf-8")) if specf.exists() else {}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    syms = []
    for s, tv in conn.execute(
            "SELECT symbol, AVG(volume*close) tv FROM futures_daily "
            "WHERE symbol NOT IN ('IC','IF','IH','T','TF','TS','TL') "
            "GROUP BY symbol HAVING COUNT(*) > 800 ORDER BY tv DESC"):
        if s not in EXCL and (spec.get(s) or {}).get("mult"):
            syms.append(s)
    pool = syms[:a.pool]
    latest = list(conn.execute("SELECT MAX(trade_date) FROM futures_daily"))[0][0]
    tdate = a.date or latest
    print("══════════════════════════════════════════════════════════════")
    print("实盘信号扫描器（σ 归一跳空反转）  %s" % dt.datetime.now().isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════")
    print("  ⭐ 信号交易日 = **%s** · 池 = %d 个 · z>%.1f · risk=%.0f · maxk=%d"
          % (tdate, len(pool), a.z, a.risk, a.maxk))
    print()
    picks = []
    for s in pool:
        rows = list(conn.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "AND trade_date <= ? ORDER BY trade_date", (s, tdate)))
        if not rows or rows[-1][0] != tdate:
            continue
        prev = None
        ser = {}
        for d, o, c in rows:
            if c and prev:
                ser[d] = dict(o=o, c=c, pc=prev)
            prev = c if c else prev
        ds = sorted(ser)
        if len(ds) < 25 or tdate not in ser:
            continue
        w = [ser[ds[k]]["c"] / ser[ds[k]]["pc"] - 1.0 for k in range(len(ds) - 21, len(ds) - 1)]
        mu = sum(w) / len(w)
        sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
        r = ser[tdate]
        if not sd or not r["o"] or not r["pc"]:
            continue
        gap = r["o"] / r["pc"] - 1.0
        if abs(gap) > 0.10:
            continue
        z = gap / sd
        if abs(z) <= a.z or abs(z) > 8:
            continue
        m = (spec.get(s) or {}).get("mult") or 0
        npl = r["o"] * m
        lots = max(0, min(int(a.risk / (sd * npl)), 200)) if (sd > 0 and npl > 0) else 0
        picks.append(dict(sym=s, z=z, az=abs(z), gap=gap, sd=sd, open=r["o"],
                          prev=r["pc"], mult=m, notional=npl, lots=lots,
                          side="sell" if z > 0 else "buy",
                          risk_yuan=round(sd * npl * lots, 1)))
    conn.close()
    picks.sort(key=lambda x: -x["az"])
    sel = picks[:a.maxk]
    print("  ⭐ 命中 **%d** 个 · ⭐ 取前 **%d** 个" % (len(picks), len(sel)))
    print()
    if not sel:
        print("  ⚠ **今日无信号** ⇒ ⭐ 按【最小足迹】做：开 1 手 rb2701 留过夜 ✓")
        return 0
    print("  %-8s %9s %9s %10s %8s %9s %10s %s"
          % ("品种", "z", "跳空", "σ", "开价", "手数", "名义", "方向"))
    print("  " + "-" * 78)
    tot_risk = 0.0
    tot_notional = 0.0
    for p in sel:
        tot_risk += p["risk_yuan"]
        tot_notional += p["notional"] * p["lots"]
        print("  %-8s %+9.2f %+8.2f%% %9.4f%% %8.1f %9d %10.0f %s"
              % (p["sym"], p["z"], p["gap"] * 100, p["sd"] * 100, p["open"],
                 p["lots"], p["notional"] * p["lots"], p["side"]))
    print()
    print("  ⭐ 合计：风险预算 %.0f 元（%.2f%% NAV）· 名义 %.0f 元（%.1f%% NAV）· 保证金 ≈ %.0f 元（%.2f%% NAV）"
          % (tot_risk, tot_risk / 5e6 * 100, tot_notional, tot_notional / 5e6 * 100,
             tot_notional * 0.09, tot_notional * 0.09 / 5e6 * 100))
    print()
    # ⭐ 实时行情核对（⚠ 必做 · 且【换月检查】是关键）
    # ⚠ 为什么必做：⭐ 库的 close 是【主连】⇒ ⚠ 主力切换日会给出【假跳空】
    #    （⚠ 实测：`fu` 库 close=4434 而实盘 open=5217 ⇒ 假 +17.66%）
    # ⭐ 所以必须用【实际合约】的 preclose 重算 gap_z，且 preclose 与库 close
    #    偏差 > 2% ⇒ ⭐ 判定换月 ⇒ **跳过该品种**
    print("  ── ⭐⭐ 实时行情核对 + 【换月检查】（⚠ 必做 · 只抓选中的 %d 个）──" % len(sel))
    kept = []
    for p in sel:
        r = subprocess.run([PANDA, "quote", p["sym"], "--json"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=40)
        try:
            d = json.loads(((r.stdout or "") + (r.stderr or "")).strip())["data"]
        except Exception:
            print("     ⚠ %-8s 抓取失败 ⇒ ⛔ 跳过" % p["sym"])
            time.sleep(6.5)
            continue
        live_pc = d.get("preclose")
        db_pc = p["prev"]
        dev = (abs(live_pc - db_pc) / db_pc) if (live_pc and db_pc) else None
        tag = "⭐ 一致"
        ok = True
        if dev is not None and dev > 0.02:
            tag = "⛔ **换月/不一致 ⇒ 跳过**"
            ok = False
        print("     %-8s 实盘 open=%-9s preclose=%-9s（库 %s · 偏差 %s）· 合约=%s · %s"
              % (p["sym"], d.get("open"), live_pc, db_pc,
                 ("%.2f%%" % (dev * 100)) if dev is not None else "—",
                 d.get("contractCode"), tag))
        if ok:
            # ⭐ 用【实盘 preclose】重算 gap_z（⚠ 这才是真实跳空）
            if live_pc and d.get("open") and p["sd"]:
                p["gap"] = d["open"] / live_pc - 1.0
                p["z"] = p["gap"] / p["sd"]
                p["open"] = d["open"]
                p["prev"] = live_pc
                p["side"] = "sell" if p["z"] > 0 else "buy"
                nl = max(0, min(int(a.risk / (p["sd"] * p["notional"])), 200)) if p["notional"] else 0
                p["lots"] = nl
            kept.append(p)
        time.sleep(6.5)
    print()
    if len(kept) != len(sel):
        print("  ⚠ 剔除 %d 个（换月/抓取失败）⇒ ⭐ 剩余 **%d** 个" % (len(sel) - len(kept), len(kept)))
        print()
    sel = kept
    # ⭐ 下单指令
    print("  ── ⭐ 下单指令（⚠ 限价 GFD ⇒ 用【实盘开盘价】挂单）──")
    for p in sel:
        print("     panda order --symbol %s --direction %s --offset open --volume %d --price %.1f -y"
              % (p["sym"], p["side"], p["lots"], p["open"]))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **出场未含**（⚠ 回测按 15:00 收盘价平 ⇒ 实盘需在 14:55~15:00 平）")
    print("     ② ⚠ **限价单可能不成交**（⚠ 回测假设成交）")
    print("     ③ ⚠ **保证金总量未约束**（⚠ 回测未含）")
    print("     ④ ⛔ 本器不下单（⚠ 只出清单）")
    if a.emit:
        out = ROOT / "logs" / ("futures_cup_signal_%s.json" % tdate.replace("-", ""))
        out.write_text(json.dumps(dict(date=tdate, z=a.z, risk=a.risk, picks=sel),
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        print("     ✅ 已落盘 %s" % out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
