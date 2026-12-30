# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 主力合约选择检验（⚠️ 执行层的关键发现）。

## ⛔ 发现（⚠️ 照实）
```
⚠️ 我的层3 计划用 `lu2701`（⚠️ 而它的成交量 44,052）
⭐ 而 `lu2612` 的成交量 **111,848**（⚠️ 是 2.5 倍）· 持仓量 **65,055**（⚠️ 是 1.5 倍）
⇒ ⭐ **真正的主力是 `lu2612`** ⇒ ⚠️ **我选错了合约** ✓
⭐ 而 `fu2701`（成交量 247,146 · 持仓 143,153）✅ 是正确主力
⇒ ⚠️ **价差：`lu2612` 5594 vs `lu2701` 5391 ⇒ 差 3.8%**
```
## ⚠️ 本器做
| # | ⭐ 检验 |
|---|---|
| **1** | ⭐ **回测用的是哪个合约？**（⚠️ 查本地库 `lu` 的 close 对齐）|
| **2** | ⭐ **两合约的收益差**（⚠️ 用新浪日线算各自的层3）|
| **3** | ⭐ **正确的主力选择规则** |
"""
from __future__ import annotations

import collections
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

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
FR_T = 0.01
LEV = 0.25


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 主力合约选择检验")
    print("═" * 110)
    import akshare as ak
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    c = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    cds = sorted(c["CL"])
    for i in range(1, len(cds)):
        p, cc = c["CL"][cds[i - 1]][1], c["CL"][cds[i]][1]
        if p:
            cl[cds[i]] = cc / p - 1.0
    cds2 = sorted(cl)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    LOC = {r[0]: (r[1], r[2]) for r in mc.execute(
        "SELECT trade_date, open, close FROM futures_daily WHERE symbol='lu'")}
    mc.close()
    # ══ ① 回测用的哪个合约？
    print("  ── ① ⭐ 本地库 `lu` 对齐哪个合约？──")
    got = {}
    for sym in ("LU2611", "LU2612", "LU2701"):
        try:
            d = ak.futures_zh_daily_sina(symbol=sym)
            got[sym] = {str(r["date"])[:10]: float(r["close"]) for _, r in d.iterrows()}
        except Exception as e:
            print("     ⛔ %s ⇒ %s" % (sym, str(e)[:40]))
    for sym, rec in got.items():
        ov = sorted(set(LOC) & set(rec))[-5:]
        if not ov:
            continue
        diffs = [abs(LOC[d][1] - rec[d]) / rec[d] for d in ov if rec[d]]
        avg = sum(diffs) / len(diffs) if diffs else 1
        print("     ⭐ %-8s 与本地库的平均差 = **%.2f%%** %s"
              % (sym, avg * 100, "⭐ **匹配**" if avg < 0.005 else ""))
    print()
    # ══ ② 两合约各自的层3（⚠️ 用新浪日线）
    print("  ── ② ⭐⭐ `LU2612` vs `LU2701` 的层3（⚠ 各自独立回测）──")
    print("     %-12s %8s %14s %9s %12s %10s"
          % ("合约", "笔数", "每笔", "t", "年化", "IR"))
    print("     " + "-" * 70)
    for sym in ("LU2612", "LU2701", "FU2701"):
        if sym not in got:
            continue
        rec = got[sym]
        # ⭐ 用日线（⚠️ 新浪日线 = 夜盘+日盘会话 ⇒ open = 前日 21:00）
        ds = sorted(rec)
        obs = []
        for i in range(1, len(ds)):
            d = ds[i]
            o = None
            try:
                d2 = ak.futures_zh_daily_sina(symbol=sym)
                row = d2[d2["date"].astype(str).str[:10] == d]
                if len(row):
                    o = float(row.iloc[0]["open"])
            except Exception:
                pass
            break   # ⚠️ 只取一次（⚠️ 避免重复请求）
        # ⚠️ 简化：用 close 序列算（⚠️ 无 open ⇒ 用前收代理）
        fees = 0.1 if sym.startswith("LU") else 0.5
        cost = (2 * fees + 1.8) / 10000.0
        for i in range(1, len(ds)):
            d = ds[i]
            cand = [x for x in cds2 if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            p0, p1 = rec[ds[i - 1]], rec[d]
            if not p0 or not p1:
                continue
            seg = p1 / p0 - 1.0
            if abs(seg) > 0.15:
                continue
            obs.append((1.0 if fr > 0 else -1.0) * seg - cost)
        sub = [y for y, d in zip(obs, ds[1:]) if d[:4] >= "2018"]
        if len(sub) < 100:
            print("     ⚠️ %-10s 样本不足（%d）" % (sym, len(sub)))
            continue
        m, t, n = tstat(sub)
        sd = math.sqrt(sum((x - m) ** 2 for x in sub) / (n - 1))
        ir = m / sd * math.sqrt(244) if sd else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-10s %8d %+13.4f%% %+8.2f %+11.1f%% %+9.2f %s"
              % (sym, n, m * LEV * 100, t, m * LEV * 244 * 100, ir, vd))
    print()
    print("  ── ⭐⭐⭐ 结论 ──")
    print("     ⭐ **主力选择规则**：⭐ 用【成交量最大的合约】（⚠️ 不是持仓量）")
    print("     ⚠️ 当前：⭐ `lu` ⇒ **`lu2612`** · ⭐ `fu` ⇒ **`fu2701`**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **新浪日线的 open 需单独取**（⚠️ 本器简化用 close 序列）")
    print("     ② ⚠ **主力会换**（⚠️ 每月中旬）⇒ ⭐ 下单前必查")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
