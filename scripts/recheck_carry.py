# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 重审 `carry`（期限结构）：⭐ 用仓单库的 5.7 年数据（⚠️ 修"样本不足"）。

## ⚠️ 为什么重审（⚠️ 自审发现的"依据不足"）
| 项 | ⚠️ 之前 | ⭐ 现在 |
|---|---|---|
| 观测 | ⚠️ **152**（⚠️ 每品种×近月只取首日）| ⭐ **每品种 1,394**（⚠️ 仓单库的 `amount` 可当"库存"代理）|
| 结论 | ⛔ **"样本不足"** ⇒ ⚠️ **这是"依据不足"而非"无效"** | ⭐ **可真正检验** |

## ⚠️ 两个版本的 carry 代理（⚠️ 我诚实标注是"代理"）
| 版本 | 定义 | ⚠️ 说明 |
|---|---|---|
| ⭐ **K1（真 carry）** | ⭐ **`fuyao_basis` 的 `close_basis_rate`** | ⭐ **现货−期货** ⇒ ⚠️ 是**真基差**（⚠️ 不是期限结构，但同类）|
| ⭐ **K2（库存代理）** | ⭐ **仓单 `amount` 的 20 日变化** | ⭐ **库存升 ⇒ contango ⇒ 传统上价格跌** |
⇒ ⭐ **判据：⭐ 若 K2 显著 ⇒ 库存因子成立** ✓
"""
from __future__ import annotations

import collections
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
BDB = r"<EXCLUDED_DATA_ROOT>\database\fuyao_basis.db"
COST = 0.00020


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def mapvar(ts: str, syms: set) -> str:
    """⭐ thscode ⇒ 国内 symbol（⚠️ 去 ZL / 00 后缀 · 试大小写）"""
    base = ts.split(".")[0]
    stem = base
    for suf in ("ZL", "00"):
        if stem.upper().endswith(suf):
            stem = stem[:-2]
            break
    for c in (stem.lower(), stem.upper(), stem):
        if c in syms:
            return c
    return ""


def main() -> int:
    print("重审 carry 与库存因子（修样本不足）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = set(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px = {}
    for s in syms:
        px[s] = dict((d, (o, c)) for d, o, c in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
    mc.close()
    bc = sqlite3.connect(f"file:{BDB}?mode=ro", uri=True)
    # ⭐ K2：仓单库存
    rec = list(bc.execute(
        "SELECT thscode, date, amount FROM futures_receipt WHERE amount IS NOT NULL "
        "ORDER BY thscode, date"))
    # ⭐ K1：基差
    bas = list(bc.execute(
        "SELECT thscode, spot_indicator_id, date, close_basis_rate FROM futures_basis "
        "WHERE close_basis_rate IS NOT NULL ORDER BY thscode, date"))
    bc.close()
    print("  ⭐ 仓单记录 %d · 基差记录 %d" % (len(rec), len(bas)))
    print()
    # ══ K2：库存变化（⚠️ 多持有期）
    print("  ── ⭐ K2 库存（仓单 20 日变化）──")
    bys = collections.defaultdict(list)
    for ts, d, am in rec:
        bys[ts].append((d, am))
    for hold in (1, 3, 5, 10):
        obs = []
        for ts, ser in bys.items():
            var = mapvar(ts, syms)
            if not var or len(ser) < 200:
                continue
            ser = sorted(ser)
            ds = sorted(px[var])
            for i in range(20, len(ser) - 1):
                d, am = ser[i]
                chg = am - ser[i - 20][1]
                if chg == 0:
                    continue
                nxt = [x for x in ds if x > d]
                if len(nxt) < hold:
                    continue
                d2 = nxt[hold - 1]
                o, c = px[var].get(d2, (None, None))
                if not o or not c:
                    continue
                seg = c / o - 1.0
                if abs(seg) > 0.20:
                    continue
                # ⭐ 逆（库存增 ⇒ 做空）
                obs.append((d, var, (-1.0 if chg > 0 else 1.0) * seg - COST))
        mu, t, n = st([x[2] for x in obs])
        win = sum(1 for x in obs if x[2] > 0) / len(obs) if obs else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ 持有 %2d 日：n=%-6d 净 %+.4f%% · t **%+.2f** · 胜率 %.1f%% %s"
              % (hold, n, mu * 100, t, win * 100, vd))
    print()
    # ══ K1：基差（⚠️ 多持有期）
    print("  ── ⭐ K1 基差水平（⚠ 多持有期 · 顺=升水做多）──")
    byb = collections.defaultdict(list)
    for ts, sid, d, br in bas:
        byb[(ts, sid)].append((d, br))
    for hold in (1, 5, 10):
        for tag, sgn in (("顺", 1.0), ("逆", -1.0)):
            obs = []
            for (ts, sid), ser in byb.items():
                var = mapvar(ts, syms)
                if not var or len(ser) < 100:
                    continue
                ser = sorted(ser)
                ds = sorted(px[var])
                for i in range(1, len(ser) - 1):
                    d, br = ser[i]
                    if br == 0:
                        continue
                    nxt = [x for x in ds if x > d]
                    if len(nxt) < hold:
                        continue
                    o, c = px[var].get(nxt[hold - 1], (None, None))
                    if not o or not c:
                        continue
                    seg = c / o - 1.0
                    if abs(seg) > 0.20:
                        continue
                    obs.append((d, var, sgn * (1.0 if br > 0 else -1.0) * seg - COST))
            mu, t, n = st([x[2] for x in obs])
            vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
            if tag == "顺":
                print("     ⭐ 持有 %2d 日 %s：n=%-6d 净 %+.4f%% · t **%+.2f** %s"
                      % (hold, tag, n, mu * 100, t, vd))
            else:
                print("     ⭐ 持有 %2d 日 %s：n=%-6d 净 %+.4f%% · t **%+.2f** %s"
                      % (hold, tag, n, mu * 100, t, vd))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **`close_basis_rate` 符号约定未确证**")
    print("     ② ⚠ **仓单≠库存**（⚠️ 只是注册仓单）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
