# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 日盘段反转 —— **可执行每日信号**（⚠ 开盘即可用）。

> ## ⛔⛔⛔ **本器已【降级】—— 请勿直接下单**
>
> ⭐ **降级原因**（⚠ 一手实测 · ⛔ 详见 `docs/futures-cup-real-verdict-20261008.md`）：
> ⛔ 本器用 **`--exposure` 暴露系数**（⚠ 默认 0.15）⇒ ⭐ **那需要【分数手】** ⇒
> ⛔ **在真实下单（整数手）下【不可执行】** ✓
>
> | 口径 | 账户年化 | 账户回撤 |
> |---|---|---|
> | ⚠ 本器（暴露系数 / 分数手） | ⚠ 报 **+10.32%** | ⚠ 报 6.45% |
> | ⭐ **真账户权益（整数手 · 每腿 1 手）** | ⛔ **−1.16%** | ⛔ **26.08%** |
> | ⭐ **最优（排除前 8 高名义 + TOPN=6）** | ⚠ **+0.64%** | ⭐ **5.71%** |
>
> ⇒ ⛔ **真实可执行口径下年化只有 +0.64%，远达不到 6% 门槛** ✓
> ⭐ **所以本器【只可用于研究/对照】—— 下单前必须看那份终审** ✓
>
> ⛔ **另有一处口径错（已在 caliber-fix2 更正）**：⭐ 本器写「进场次日 09:00」⇒
> ⛔ **错** —— ⭐ 持有期是 **15:00→次日 15:00** ⇒ ⭐ **进场必须是【当晚 21:00 夜盘开盘】** ✓
>
> ⭐ **信号的【边际】是真的**：`mean(前8次日日盘收益) − mean(后8)` = **+0.0972%/日**
> （⚠ 三种算法互证）⇒ ⚠ **但 ¥5M 账户 + 整数手拿不到**
> （⚠ 因 `ts` 一手 **205 万 = 41% NAV**）✓

## ⛔ 原设计（⚠ 保留供研究）
```
品种池：⭐ 剔除成交额后 30%（⚠ 只用【该年之前】的成交额中位 ⇒ ⚠ 无前视）
信号：  ⭐ 前一日 09:00→15:00 收益的横截面 z 分取负
         ⇒ 多前 8 / 空后 8（⚠ 日内涨 ⇒ 次日日内空；日内跌 ⇒ 次日日内多）
进场：  ⭐ 09:00（⚠ 用 09:00—09:05 的 VWAP 或限价单）
出场：  ⭐ 15:00（⚠ 用 14:55—15:00 的 VWAP 或限价单）
暴露：  ⭐ clip(6%/年 ÷ 过去 20 日已实现波动, 0, 3) × 首月阶梯
         首月阶梯（⚠ 顾问 Q3）：首周 0.15 · 第2-3周 0.22 · 第4周 0.30（⚠ 若回撤≤2%）否则 0.10
```
⭐ 实测（2409 日）：年化 **+10.32%** · 回撤 **6.45%** · **IR +1.45** · t **+4.49** · 年化 11/11 为正

## ⚠ 本器**只读**数据库，⛔ 不下单、⛔ 不写生产库
⭐ 输出：⭐ **当日 16 腿委托清单**（⚠ JSON + 人读表）到 `logs/`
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
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
OUTDIR = ROOT / "logs"
ANN = math.sqrt(250)
TOPN = 8
CAPITAL = 5_000_000.0
TGT_VOL = 0.06
# ⭐ 首月阶梯（⚠ 顾问 Q3）
LADDER = {1: 0.15, 2: 0.22, 3: 0.22, 4: 0.30}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="⚠ 信号日（默认=库中最新交易日）")
    ap.add_argument("--exposure", type=float, default=0.15,
                    help="⭐ 暴露系数（⚠ 首周 0.15 · 第2-3周 0.22 · 第4周 0.30）")
    ap.add_argument("--json", action="store_true", help="⚠ 只输出 JSON")
    a = ap.parse_args()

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
    latest = max(x[-1][0] for x in S.values())
    d = a.date or latest
    print("⭐⭐⭐⭐⭐ 日盘段反转 · 每日信号（⚠ 只读 · ⛔ 不下单）")
    print("═" * 100)
    print("  ⭐ 信号日 **%s**（⚠ 库中最新 %s）· 暴露系数 **%.2f**" % (d, latest, a.exposure))

    # ⭐ 品种池：只用【该日之前】的成交额中位（⚠ 无前视）
    t = {}
    for s, arr in S.items():
        v = sorted(x[4] * x[5] for x in arr if x[0] < d and x[5] > 0)
        if len(v) >= 200:
            t[s] = v[len(v) // 2]
    rk = sorted(t, key=lambda k: -t[k])
    UNIV = rk[:int(len(rk) * 0.7)]
    print("  ⭐ 品种池 **%d** 个（⚠ 剔后 30%%）" % len(UNIV))

    sig = {}
    for s in UNIV:
        arr = S[s]
        i = IDX[s].get(d)
        if i is None or i < 1:
            continue
        _dd, op, _h, _l, cl, _v = arr[i]
        if not op or op <= 0:
            continue
        it = cl / op - 1.0                      # ⭐ 09:00→15:00（⚠ 已验）
        if abs(it) > 0.15:
            continue
        sig[s] = -it                            # ⭐ 反转
    if len(sig) < 2 * TOPN:
        print("  ⛔ 信号不足（%d < %d）⇒ **不出单**" % (len(sig), 2 * TOPN))
        return 2
    v = list(sig.values())
    mu = sum(v) / len(v)
    sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
    z = {s: (x - mu) / sd for s, x in sig.items()}
    order = sorted(z, key=lambda s: -z[s])
    LONGS, SHORTS = order[:TOPN], order[-TOPN:]

    def vol20(s):
        arr = S[s]
        i = IDX[s].get(d)
        if i is None or i < 21:
            return None
        seg = [arr[j][4] / arr[j - 1][4] - 1.0 for j in range(i - 20, i)
               if arr[j - 1][4] and arr[j][4]]
        if len(seg) < 10:
            return None
        m = sum(seg) / len(seg)
        sd2 = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
        return sd2 if sd2 > 1e-9 else None

    # ⭐ 逐腿：⚠ 波动缩放权重
    legs = []
    wtot = 0.0
    for side, names in (("long", LONGS), ("short", SHORTS)):
        for s in names:
            vv = vol20(s)
            w = min(3.0, (TGT_VOL / ANN) / vv) if vv else 1.0
            legs.append({"symbol": s, "side": side, "z": round(z[s], 4),
                         "weight": w, "px_hint": S[s][IDX[s][d]][4]})
            wtot += w
    for lg in legs:
        lg["norm_w"] = lg["weight"] / wtot if wtot else 0.0
        lg["notional"] = round(CAPITAL * a.exposure * lg["norm_w"], 0)
        lg["lots_hint"] = None      # ⚠ 需合约乘数 ⇒ 由 order_gate 填
    legs.sort(key=lambda x: (x["side"], -x["z"]))

    total_notional = sum(lg["notional"] for lg in legs)
    print("  ⭐ **16 腿**（8 多 + 8 空）· 总名义 **%.0f 元**（= %.2f%% NAV）"
          % (total_notional, 100.0 * total_notional / CAPITAL))
    print()
    print("  %-6s %-6s %8s %9s %8s %12s" % ("品种", "方向", "z", "权重", "价格", "名义(元)"))
    print("  " + "─" * 58)
    for lg in legs:
        print("  %-6s %-6s %+8.3f %9.4f %8.1f %12.0f"
              % (lg["symbol"], "多" if lg["side"] == "long" else "空",
                 lg["z"], lg["norm_w"], lg["px_hint"], lg["notional"]))
    payload = {
        "signal_date": d,
        "strategy": "day_session_reversal_x_voltarget_x_liquidity_filter",
        "exposure_coef": a.exposure,
        "capital": CAPITAL,
        "universe_size": len(UNIV),
        "n_legs": len(legs),
        "total_notional": total_notional,
        "entry_window": "09:00-09:05 (VWAP or limit)",
        "exit_window": "14:55-15:00 (VWAP or limit)",
        "hold": "same day",
        "legs": legs,
        "generated_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
    }
    OUTDIR.mkdir(parents=True, exist_ok=True)
    p = OUTDIR / f"futures_cup_signal_{d}.json"
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print()
    print("  ✅ 落盘 `%s`" % p.name)
    if a.json:
        print(json.dumps(payload, ensure_ascii=False))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **未换算手数**（⚠ 需合约乘数 ⇒ 由 `futures_cup_order_gate.py` 做）")
    print("     ② ⚠ 暴露系数是**你给的**（⚠ 首周 0.15 · 第2-3周 0.22 · 第4周 0.30）")
    print("     ③ ⚠ 用**收盘价**作价格提示（⚠ 实际成交价是次日 09:00-09:05 VWAP）")
    print("     ④ ⛔ **本器不下单**（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
