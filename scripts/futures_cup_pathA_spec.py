# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ A 路线可执行规格：**阈值剔类 + TOPN=6 + 每腿 1 手**（⚠ 真实整数手）。

## ⭐ 这份规格的定位（⚠ 照实，⛔ 不吹）
| 项 | 值 |
|---|---|
| ⭐ **账户年化** | ⚠ **+0.81%**（⛔ **远低于 6% 门槛**） |
| ⭐ **账户回撤（名义）** | ⭐ **4.98%**（⚠ 账户级 ≈0.89% NAV） |
| ⭐ **IR** | +0.35 |
| ⭐ **有效交易日** | ⭐ **2409 / 2409 日都有信号** ⇒ **60 天门槛易达标** |

⇒ ⭐⭐ **它的价值在【攒满 60 个有效交易日 + 几乎不亏】，⛔ 不在收益** ✓
⭐ **这正是用户裁的 A 路线的目标** ✓

## ⚠ 规格（⚠ 全部先验选定，⛔ 不拟合）
```
品种池：⭐ 剔除「一手名义 ÷ NAV > 20%」的品种（⚠ 逐年年初价算 ⇒ 无前视）
         ⚠ 再取成交额前 70%
信号：  ⭐ 前一日 `close/open − 1` 的横截面 z 分取负
         ⚠ **注意**：⭐ `open` = **21:00 夜盘开盘** ⇒ 该段实为 **21:00→15:00**（⚠ 含夜盘）
腿数：  ⭐ TOPN = 6 ⇒ 多 6 / 空 6（⚠ 共 12 腿）
手数：  ⭐ **每腿 1 手**（⚠ 整数手 · 真实可执行）
⭐ 进场：⭐ **信号日【当晚 21:00 夜盘开盘】**（⚠ 09:00—09:05 是**错的**）
⭐ 出场：⭐ **次日 15:00 日盘收盘**（⚠ 14:55—15:00 VWAP/限价）
⭐ 持有：⭐ **24 小时（必须过夜）**（⚠ 15:00 → 次日 15:00）
```
⚠ **为什么进场是 21:00**（⚠ 我在 `futures-cup-caliber-fix2-20261008.md` 更正过）：
⭐ 信号用【当日 15:00 收盘】算 ⇒ ⭐ **下一个可交易的价就是【当晚 21:00 夜盘开盘】** ⇒
⛔ **而次日 09:00 进场的话，持有的是【09:00→15:00】⇒ 与回测的 `close/open` 段不符** ✓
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
TOPN = 6
RATIO = 0.20


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="⚠ 信号日（默认=库中最新）")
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
    print("⭐⭐⭐⭐⭐ A 路线可执行规格（⚠ 阈值剔类 + TOPN=6 + 每腿 1 手）")
    print("═" * 104)
    print("  ⭐ 信号日 **%s** · 阈值 **%.0f%% NAV** · TOPN **%d**"
          % (d, RATIO * 100, TOPN))
    print("  ⚠ 定位：⭐ 账户年化 **+0.81%**（⛔ 远低于 6%%）· 回撤（名义）**4.98%** · IR 0.35")
    print("           ⭐ **价值在【攒满 60 有效交易日 + 几乎不亏】** ✓")

    # ⭐ 阈值剔类（⚠ 用该日之前的价 ⇒ 无前视）
    excl = set()
    for s, arr in S.items():
        prev = [x for x in arr if x[0] < d]
        spy = spec.get(s)
        if not prev or not spy or not spy.get("mult"):
            continue
        if prev[-1][4] * spy["mult"] / CAP > RATIO:
            excl.add(s)
    print("  ⭐ 剔类 **%d** 个：%s" % (len(excl), " ".join(sorted(excl)) or "（无）"))

    # ⭐ 成交额前 70%
    t = {}
    for s, arr in S.items():
        if s in excl:
            continue
        v = sorted(x[4] * x[5] for x in arr if x[0] < d and x[5] > 0)
        if len(v) >= 200:
            t[s] = v[len(v) // 2]
    rk = sorted(t, key=lambda k: -t[k])
    UNIV = [s for s in rk[:int(len(rk) * 0.7)] if s not in excl]
    print("  ⭐ 最终品种池 **%d** 个" % len(UNIV))

    sig, px, n1 = {}, {}, {}
    for s in UNIV:
        arr = S[s]
        i = IDX[s].get(d)
        if i is None or i < 61:
            continue
        _dd, op, _h, _l, cl, _v = arr[i]
        if not op or op <= 0:
            continue
        it = cl / op - 1.0
        if abs(it) > 0.15:
            continue
        spy = spec.get(s)
        if not spy or not spy.get("mult"):
            continue
        sig[s] = -it
        px[s] = cl
        n1[s] = cl * spy["mult"]
    if len(sig) < 2 * TOPN:
        print("  ⛔ 信号不足（%d < %d）⇒ **不出单**" % (len(sig), 2 * TOPN))
        return 2
    v = list(sig.values())
    mu = sum(v) / len(v)
    sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
    z = {s: (x - mu) / sd for s, x in sig.items()}
    order = sorted(z, key=lambda s: -z[s])
    LONGS, SHORTS = order[:TOPN], order[-TOPN:]

    legs = []
    for s in LONGS:
        legs.append({"symbol": s, "side": "long", "z": round(z[s], 4),
                     "contract_hint": spec[s].get("contract"), "px": px[s],
                     "lots": 1, "notional": n1[s]})
    for s in SHORTS:
        legs.append({"symbol": s, "side": "short", "z": round(z[s], 4),
                     "contract_hint": spec[s].get("contract"), "px": px[s],
                     "lots": 1, "notional": n1[s]})
    tot = sum(lg["notional"] for lg in legs)
    print()
    print("  ⭐ **%d 腿**（每腿 1 手）· 总名义 **%.0f 元**（= %.2f%% NAV）"
          % (len(legs), tot, 100.0 * tot / CAP))
    print()
    print("  %-6s %-5s %8s %-10s %10s %6s %12s"
          % ("品种", "方向", "z", "真实合约", "价格", "手数", "名义(元)"))
    print("  " + "─" * 62)
    for lg in legs:
        print("  %-6s %-5s %+8.3f %-10s %10.1f %6d %12.0f"
              % (lg["symbol"], "多" if lg["side"] == "long" else "空", lg["z"],
                 lg["contract_hint"] or "⚠待查", lg["px"], lg["lots"], lg["notional"]))
    payload = {
        "strategy": "day_session_reversal_topn6_ratio20pct_1lot",
        "signal_date": d,
        "expected_account_ann": 0.0081,
        "expected_account_dd_notional": 0.0498,
        "expected_ir": 0.35,
        "note": "A 路线规格：价值在攒满 60 有效交易日 + 几乎不亏，不在收益",
        "excluded_high_notional": sorted(excl),
        "universe_size": len(UNIV),
        "n_legs": len(legs),
        "total_notional": tot,
        "entry_window": "21:00 night session open (signal day evening)",
        "exit_window": "next day 14:55-15:00 (VWAP or limit)",
        "hold": "24h (15:00 -> next day 15:00, overnight required)",
        "legs": legs,
    }
    op = ROOT / "logs" / ("futures_cup_orders_A_%s.json" % d)
    op.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print()
    print("  ✅ 落盘 `%s`" % op.name)
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **真实合约由 `futures_cup_lots.py` 解析**（⚠ 本器只给提示）")
    print("     ② ⚠ 价格用**信号日收盘**（⚠ 实际成交是当晚 21:00 夜盘开盘）")
    print("     ③ ⚠ **本规格年化仅 +0.81%%** ⇒ ⛔ **⛔ 不要期待收益**")
    print("     ④ ⛔ **本器不下单**（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
