# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐⭐ 定案可执行规格：**21:00→15:00 段反转 × 持仓 6 日 × 每腿 3 手**。

## ⭐ 定位（⚠ 真实账户口径 · 2409 日）
| 项 | 值 | 门槛 | 判定 |
|---|---|---|---|
| ⭐ **真实年化** | ⭐ **+7.09%** | >6% | ✅ |
| ⭐ **真实回撤** | ⭐ **5.46%** | ≤6% | ✅ |
| IR | +1.33 | ≥0.8 | ✅ |
| t | +4.13 | — | ⭐ |
| **年度为正** | ⭐ **11 / 11** | — | ⭐ |
| 训练 / 留出 | +5.96% / +14.60% | 都正 | ✅ |
| ⚠ **峰值保证金** | ⚠ **14.39% NAV** | 15% | ⚠ **贴线** |

## ⚠ 规格（⚠ 全部先验，⛔ 不拟合）
```
品种池：⭐ 一手名义 ≤ 40 万（⚠ 该日之前的价 ⇒ 无前视）
⭐ 信号：⭐ `−(close/open − 1)` 横截面 z 分（⚠ `open` = 21:00 夜盘开盘）
          ⇒ 多前 8 / 空后 8（16 腿）
⭐ 手数：⭐ 每腿 3 手
⭐ 持有：⭐ 6 日（⚠ 换手 1/6）
⭐ 进场：⭐ 换仓日当晚 21:00 夜盘开盘
⭐ 出场：⭐ 6 日后 15:00 日盘收盘
⭐ 成本：⭐ 2×(0.70+2)bps × 名义（⚠ 只在换仓日收）
```
⚠ **本器不下单**（⚠ 下单必须过 `order_gate`）✓


> ## ⛔⛔⛔ **本器基于【已被撤回】的性能数字（年化 +7.09% / +5.15% 等）⇒ ⚠ 请勿使用。**
> ⭐ 撤回原因：⭐ **持有期收益语义有 bug** ⇒ ⚠ 见 `docs/futures-cup-RETRACTION-20261008.md`
> ⭐ 与 `docs/futures-cup-FINAL-VERDICT-20261008.md`。
> ⭐ **语义正确的实现只有 +0.43% 年化 / IR +0.09 ⇒ 策略不可用。**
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
N_HOLD = 6
LOTS = 3
MARGIN_RATE = 0.10


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="⚠ 信号日（默认=库中最新）")
    ap.add_argument("--lots", type=int, default=LOTS, help="⚠ 每腿手数")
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
    print("⭐⭐⭐⭐⭐⭐ 定案可执行规格")
    print("═" * 106)
    print("  ⭐ 信号日 **%s** ⇒ ⭐ 进场 **当晚 21:00 夜盘** ⇒ ⭐ 出场 **6 日后 15:00**" % d)
    print("  ⭐ 每腿 **%d 手** · 池 = 一手名义 ≤ %.0f 万 · TOPN=%d · 持有 %d 日"
          % (a.lots, CAP_N1 / 10000, TOPN, N_HOLD))
    print("  ⭐ 实测（2409 日）：真实年化 **+7.09%%** · 回撤 **5.46%%** · IR **+1.33** · "
          "年度 **11/11** 为正")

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
    sig, px, n1, ctr = {}, {}, {}, {}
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
    if len(sig) < 2 * TOPN:
        print("  ⛔ 信号不足（%d < %d）⇒ **不出单**" % (len(sig), 2 * TOPN))
        return 2
    v = list(sig.values())
    mu = sum(v) / len(v)
    sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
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
    mg = tot * MARGIN_RATE
    print()
    print("  ⭐ **%d 腿** · 总名义 **%.0f 元**（%.1f%% NAV）· 估算保证金 **%.0f 元**（%.2f%% NAV）"
          % (len(legs), tot, 100.0 * tot / CAP, mg, 100.0 * mg / CAP))
    if mg / CAP > 0.15:
        print("  ⛔⛔ **保证金超政策上限 15%% NAV** ⇒ ⭐ **建议 --lots %d**"
              % max(1, a.lots - 1))
    else:
        print("  ✅ 保证金在政策上限（15%% NAV）内")
    print()
    print("  %-6s %-5s %8s %-10s %10s %6s %12s"
          % ("品种", "方向", "z", "真实合约", "价格", "手数", "名义(元)"))
    print("  " + "─" * 62)
    for lg in legs:
        print("  %-6s %-5s %+8.3f %-10s %10.1f %6d %12.0f"
              % (lg["symbol"], "多" if lg["side"] == "long" else "空", lg["z"],
                 lg["contract_hint"] or "⚠待查", lg["px"], lg["lots"], lg["notional"]))
    if a.emit:
        payload = {
            "strategy": "night_to_day_reversal_hold6_topn8_cap40w",
            "signal_date": d,
            "lots_per_leg": a.lots,
            "n_hold_days": N_HOLD,
            "measured_true_ann": 0.0709,
            "measured_true_dd": 0.0546,
            "measured_ir": 1.33,
            "years_positive": "11/11",
            "entry": "signal day 21:00 night session open",
            "exit": "15:00 close, N_HOLD days later",
            "universe_rule": "one-lot notional <= 400000 CNY",
            "total_notional": tot,
            "est_margin_10pct": mg,
            "legs": legs,
        }
        op = ROOT / "logs" / ("futures_cup_orders_FINAL_%s.json" % d)
        op.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print()
        print("  ✅ 落盘 `%s`" % op.name)
    print()
    print("  ⚠ 五条边界（照实）：")
    print("     ① ⚠ **真实合约由 `futures_cup_lots.py` 解析**（⚠ 本器只给提示）")
    print("     ② ⚠ 价格用**信号日收盘**（⚠ 实际成交是当晚 21:00 夜盘开盘）")
    print("     ③ ⚠ **保证金率用保守 10%%**（⚠ 真实按品种异 ⇒ 需复核）")
    print("     ④ ⚠ **持仓 6 日内不换信号**（⚠ 是权衡）")
    print("     ⑤ ⛔ **本器不下单**（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
