# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ A 路线规格（⚠ 正确核 · S4 时序 · 持有 20 日 · 每腿 1 手）。

## ⭐ 规格（⚠ 全部由【正确核】定出 · ⛔ 不是拟合）
```
⭐ 品种池：⭐ 一手名义 ≤ 40 万（⚠ 该日之前的价 ⇒ 无前视）⇒ 再取成交额前 70%
⭐ 信号：  ⭐ `−(close_d/open_d − 1)` 的横截面 z 分（⚠ `open_d` = 21:00(d−1) 夜盘开盘）
⭐ 腿：    ⭐ 多前 8 / 空后 8（16 腿）· ⭐ **每腿 1 手**
⭐ 时序：  ⭐ **15:00(d) 收盘建仓** ⇒ ⭐ **持有 20 个交易日** ⇒ ⭐ **15:00 平仓**
⭐ 成本：  ⭐ `2×(0.70+2.0)bps = 5.4 bps`（⭐ 建/平各一次 ⇒ 每个周期 2 次）
```

## ⚠ 实测（⚠ 正确核 · 2409 日）
| 项 | 值 | 门槛 | 判定 |
|---|---|---|---|
| ⭐ **真实年化** | ⚠ **+1.36%**（⚠ 含换月成本）| >6% | ⛔ **差 4 倍** |
| ⭐ **真实回撤** | ⭐ **4.64%** | ≤6% | ✅ |
| IR | +0.50 | ≥0.8 | ⛔ |
| ⭐ **峰值保证金** | ⭐ **4.31% NAV** | ≤15% | ✅ **余 10.7 pp** |
| 总盈亏 | **+764,699 元** | — | — |

## ⭐ 定位（⚠ 照实）
⛔ **不指望收益**（⚠ +1.36% 远低于 6%）⇒
⭐⭐ **它的价值 = 【几乎不亏 + 能持续在场】⇒ 用来攒满 60 个有效交易日** ✓
⚠ **而月度 ≥10 / 全赛程 ≥60 是【硬门槛】，未达标归零** ⇒ ⭐ **这才是 A 路线的分** ✓
"""
from __future__ import annotations

import argparse
import collections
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
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SPEC = ROOT / "logs" / "futures_cup_contract_spec.json"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
CAP = 5_000_000.0
CAP_N1 = 400_000
TOPN = 8
N_HOLD = 20
LOTS = 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="⚠ 信号日（默认=库中最新）")
    ap.add_argument("--lots", type=int, default=LOTS)
    ap.add_argument("--emit", action="store_true", help="⚠ 落盘委托 JSON")
    a = ap.parse_args()
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close, volume FROM futures_daily "
        "WHERE trade_date>='2015-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl, vol in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S[sym.lower()].append((d, op, hi, lo, cl, vol or 0.0))
    IDX = {s: {x[0]: i for i, x in enumerate(S[s])} for s in S}
    d = a.date or max(x[-1][0] for x in S.values())
    print("⭐⭐⭐⭐⭐ A 路线规格（⚠ 正确核 · S4 · 持有 %d 日 · 每腿 %d 手）"
          % (N_HOLD, a.lots))
    print("═" * 108)
    print("  ⭐ 信号日 **%s** ⇒ ⭐ **15:00 建仓** ⇒ ⭐ **持有 %d 个交易日** ⇒ ⭐ **15:00 平仓**"
          % (d, N_HOLD))
    print("  ⚠ 定位：⛔ **不指望收益**（⚠ 实测年化 +1.36%% 远低于 6%%）")
    print("           ⭐⭐ **价值 = 几乎不亏 + 持续在场 ⇒ 攒满 60 个有效交易日** ✓")

    t = {}
    for s, arr in S.items():
        i = IDX[s].get(d)
        spy = spec.get(s)
        if i is None or not spy or not spy.get("mult"):
            continue
        if arr[i][4] * spy["mult"] > CAP_N1:
            continue
        v = sorted(x[4] * x[5] for x in arr if x[0] < d and x[5] > 0)
        if len(v) >= 200:
            t[s] = v[len(v) // 2]
    if len(t) < 2 * TOPN:
        print("  ⛔ 品种池不足（%d < %d）⇒ **不出单**" % (len(t), 2 * TOPN))
        return 2
    rk = sorted(t, key=lambda k: -t[k])
    UNIV = rk[:int(len(rk) * 0.7)]
    sig, px, n1, ctr, mr = {}, {}, {}, {}, {}
    for s in UNIV:
        arr = S[s]
        i = IDX[s].get(d)
        if i is None or i < 62:
            continue
        _dd, op, _h, _l, cl, _v = arr[i]
        if not op or op <= 0:
            continue
        it = cl / op - 1.0
        if abs(it) > 0.15:
            continue
        sig[s] = -it
        px[s] = cl
        n1[s] = cl * spec[s]["mult"]
        ctr[s] = spec[s].get("contract")
        mr[s] = spec[s].get("margin_rate", 0.10)
    if len(sig) < 2 * TOPN:
        print("  ⛔ 信号不足（%d < %d）⇒ **不出单**" % (len(sig), 2 * TOPN))
        return 2
    vv = list(sig.values())
    mu = sum(vv) / len(vv)
    sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1)) or 1e-9
    z = {s: (x - mu) / sd for s, x in sig.items()}
    order = sorted(z, key=lambda s: -z[s])
    legs = []
    for s in order[:TOPN]:
        legs.append({"symbol": s, "side": "long", "z": round(z[s], 4),
                     "contract_hint": ctr.get(s), "px": px[s], "lots": a.lots,
                     "notional": n1[s] * a.lots})
    for s in order[-TOPN:]:
        legs.append({"symbol": s, "side": "short", "z": round(z[s], 4),
                     "contract_hint": ctr.get(s), "px": px[s], "lots": a.lots,
                     "notional": n1[s] * a.lots})
    tot = sum(lg["notional"] for lg in legs)
    mg = sum(n1[lg["symbol"]] * a.lots * mr[lg["symbol"]] for lg in legs)
    print()
    print("  ⭐ **%d 腿** · 总名义 **%.0f 元**（%.1f%% NAV）· ⭐ **真实保证金 %.0f 元（%.2f%% NAV）**"
          % (len(legs), tot, 100.0 * tot / CAP, mg, 100.0 * mg / CAP))
    if mg / CAP > 0.15:
        print("  ⛔⛔ **保证金超政策上限 15%% NAV** ⇒ ⭐ **建议 --lots %d**"
              % max(1, a.lots - 1))
    else:
        print("  ✅ 保证金在政策上限（15%% NAV）内 ⇒ ⭐ 余量 %.2f pp" % (15 - 100.0 * mg / CAP))
    print()
    print("  %-6s %-5s %8s %-10s %10s %6s %12s %12s"
          % ("品种", "方向", "z", "真实合约", "收盘价", "手数", "名义(元)", "保证金(元)"))
    print("  " + "─" * 76)
    for lg in legs:
        s = lg["symbol"]
        print("  %-6s %-5s %+8.3f %-10s %10.1f %6d %12.0f %12.0f"
              % (s, "多" if lg["side"] == "long" else "空", lg["z"],
                 lg["contract_hint"] or "⚠待查", lg["px"], lg["lots"], lg["notional"],
                 n1[s] * a.lots * mr[s]))
    if a.emit:
        payload = {
            "strategy": "A_route_S4_hold20_topn8_cap40w",
            "signal_date": d,
            "entry": "15:00 close (14:55-15:00 window)",
            "exit": "%d trading days later at 15:00" % N_HOLD,
            "hold_days": N_HOLD,
            "lots_per_leg": a.lots,
            "measured_true_ann": 0.0136,
            "measured_true_dd": 0.0464,
            "measured_ir": 0.50,
            "measured_peak_margin_pct_nav": 4.31,
            "purpose": "accumulate 60 valid trading days; not for profit",
            "universe_rule": "one-lot notional <= 400000 CNY, top 70pct turnover",
            "signal_rule": "negative z of (close/open - 1), open = 21:00 prev night open",
            "total_notional": tot,
            "real_margin": mg,
            "legs": legs,
        }
        op = ROOT / "logs" / ("futures_cup_orders_A_S4_%s.json" % d)
        op.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print()
        print("  ✅ 落盘 `%s`" % op.name)
    print()
    print("  ⚠ 六条边界（照实）：")
    print("     ① ⚠ **真实合约由 `futures_cup_lots.py` 解析**（⚠ 本器只给提示）")
    print("     ② ⚠ 建仓价用**信号日收盘**（⚠ 实际是 14:55—15:00 窗口）")
    print("     ③ ⚠ **保证金率用当前值**（⚠ 历史逐日值拿不到）")
    print("     ④ ⚠ **持有 20 日内不换信号**（⭐ 这是规格的一部分）")
    print("     ⑤ ⛔ **不指望收益** ⇒ ⚠ 若你指望收益请改选别的")
    print("     ⑥ ⛔ **本器不下单**（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
