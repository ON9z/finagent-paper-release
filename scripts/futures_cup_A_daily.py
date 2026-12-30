# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ A 路线日更管线：⭐ 算今日信号 ⇒ 委托次日 15:00 建仓。

## ⚠ 时序（⚠ 由正确核 S4 定出 · ⛔ 不是猜）
```
⭐ 信号：⭐ 用【当日 15:00 收盘后】的数据算 `−(close_d/open_d − 1)` 的 z 分
⭐ 建仓：⭐ **次日 15:00**（⚠ 14:55—15:00 窗口）
⭐ 平仓：⭐ **20 个交易日后 15:00**
```
⚠ **为什么不是当日 15:00**：⭐ 因为 15:00 的收盘价**要等收盘才知道** ⇒
⭐ **实际下单只能在【次日或收盘前几分钟】** ⇒ ⭐ **本器用"次日 15:00"（⚠ 保守）** ✓

## ⚠ 输出
⭐ 次日建仓清单（⚠ 品种 / 方向 / 手数 / 提示合约 / 估算名义与保证金）⇒ 落盘 JSON ✓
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
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SPEC = ROOT / "logs" / "futures_cup_contract_spec.json"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
CAP = 5_000_000.0
CAP_N1 = 400_000
TOPN = 8
N_HOLD = 20
# ⚠⚠ 关键：⭐ 持有期会跨越合约到期月 ⇒ ⭐ 必须选【持有期内不会到期】的合约
# ⭐ 规则：⭐ 建仓月 + ceil(N_HOLD/21) + 1 个月 ⇒ ⭐ 该月【之后】的合约
ROLL_BUFFER_MONTHS = 2


def pick_contract(year: int, month: int, buffer_months: int) -> str:
    """⭐ 返回 `YYMM` 形式的目标合约月（⚠ 至少 `buffer_months` 个月后）"""
    m = month + buffer_months
    y = year + (m - 1) // 12
    m = (m - 1) % 12 + 1
    return "%02d%02d" % (y % 100, m)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lots", type=int, default=1)
    ap.add_argument("--emit", action="store_true")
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
    d = max(x[-1][0] for x in S.values())
    d_next = (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat()
    print("⭐⭐⭐⭐⭐ A 路线日更管线")
    print("═" * 108)
    print("  ⭐ 信号日 **%s**（⚠ 库中最新）⇒ ⭐ **建仓日 %s 的 15:00**（⚠ 14:55—15:00）"
          % (d, d_next))
    print("  ⭐ 持有 **%d 个交易日** ⇒ ⭐ 约 **%s** 平仓" % (N_HOLD,
          (dt.date.fromisoformat(d) + dt.timedelta(days=int(N_HOLD * 1.45))).isoformat()))
    print("  ⚠ 定位：⛔ 不指望收益（⚠ 实测年化 +1.36%%（含换月成本））⇒ ⭐ 只为攒满 60 个有效交易日")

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
        print("  ⛔ 品种池不足 ⇒ **不出单**")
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
        print("  ⛔ 信号不足 ⇒ **不出单**")
        return 2
    vv = list(sig.values())
    mu = sum(vv) / len(vv)
    sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1)) or 1e-9
    z = {s: (x - mu) / sd for s, x in sig.items()}
    order = sorted(z, key=lambda s: -z[s])
    legs = []
    for s in order[:TOPN]:
        legs.append({"symbol": s, "side": "long", "z": round(z[s], 4),
                     "contract_hint": ctr.get(s), "ref_px": px[s], "lots": a.lots,
                     "notional": n1[s] * a.lots, "margin": n1[s] * a.lots * mr[s]})
    for s in order[-TOPN:]:
        legs.append({"symbol": s, "side": "short", "z": round(z[s], 4),
                     "contract_hint": ctr.get(s), "ref_px": px[s], "lots": a.lots,
                     "notional": n1[s] * a.lots, "margin": n1[s] * a.lots * mr[s]})
    tot = sum(lg["notional"] for lg in legs)
    mg = sum(lg["margin"] for lg in legs)
    print()
    print("  ⭐ **%d 腿** · 总名义 **%.0f 元**（%.1f%% NAV）· 真实保证金 **%.0f 元**（%.2f%% NAV）"
          % (len(legs), tot, 100.0 * tot / CAP, mg, 100.0 * mg / CAP))
    print("     %s 政策 15%% NAV" % ("✅ 余量 %.2f pp" % (15 - 100.0 * mg / CAP)
                                     if mg / CAP <= 0.15 else "⛔ 超"))
    print()
    print("  ── ⭐ **建仓清单（⚠ 在 %s 15:00 执行）** ──" % d_next)
    print("  %-6s %-5s %8s %-10s %10s %6s %12s %11s"
          % ("品种", "方向", "z", "合约提示", "参考价", "手数", "名义(元)", "保证金(元)"))
    print("  " + "─" * 78)
    for lg in legs:
        print("  %-6s %-5s %+8.3f %-10s %10.1f %6d %12.0f %11.0f"
              % (lg["symbol"], "多" if lg["side"] == "long" else "空", lg["z"],
                 lg["contract_hint"] or "⚠待查", lg["ref_px"], lg["lots"],
                 lg["notional"], lg["margin"]))
    if a.emit:
        payload = {
            "pipeline": "A_route_daily",
            "signal_date": d,
            "entry_date": d_next,
            "entry_window": "14:55-15:00",
            "hold_trading_days": N_HOLD,
            "exit_rule": "close at 15:00 of the day 20 trading days later",
            "measured": {"ann": 0.0136, "dd": 0.0425, "ir": 0.55,
                         "peak_margin_pct_nav": 4.31},
            "purpose": "accumulate 60 valid trading days; NOT for profit",
            "total_notional": tot,
            "real_margin": mg,
            "legs": legs,
        }
        op = ROOT / "logs" / ("futures_cup_A_daily_%s.json" % d)
        op.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print()
        print("  ✅ 落盘 `%s`" % op.name)
    print()
    print("  ⚠ 六条边界（照实）：")
    print("     ① ⚠ **真实合约由 `futures_cup_lots.py` 解析**（⚠ 本器只给提示）")
    print("     ② ⚠ 参考价 = **信号日收盘**（⚠ 实际成交在次日 14:55—15:00）")
    print("     ③ ⚠ 保证金率用当前值")
    print("     ④ ⚠ **持有 20 日内不换信号**（⭐ 规格的一部分）")
    print("     ⑤ ⛔ **不指望收益**")
    print("     ⑥ ⛔ **本器不下单**（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
