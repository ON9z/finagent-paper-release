# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 夜盘归日修正（⚠️ 用【真实交易日历】而非"多跳几天"）。

## ⛔ 我的 bug（⚠️ 照实）
```
⛔ 我的聚合规则：⭐ 夜盘 21:00+ 的 bar 归入【日历日+1 并跳过周末】
⇒ ⚠️ **但节假日会多跳几天** ⇒ ⚠️ 夜盘 bar 被归到【错误的交易日】
⇒ ⚠️ 证据：⭐ 分钟 09:00 与日线 open 的不一致率 **75.6%**（⚠️ 本应 ~0%）
⇒ ⚠️ 且 ⚠️ |跳空|>3% 占 26.5%（⚠️ 对 `fu` 不可能）
```
## ⭐ 正确做法
```
⭐ **用真实交易日历**：⭐ 夜盘 21:00 的 bar 归入【日历日之后的【第一个交易日】】
⇒ ⭐ 交易日历从【日线库的 trade_date】取（⚠️ 它精确到每个交易日）
```
"""
from __future__ import annotations

import bisect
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
MBAR = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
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
    print("⭐⭐⭐⭐⭐ 夜盘归日修正（⚠ 用真实交易日历）")
    print("═" * 110)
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
    # ⭐ 真实交易日历
    CAL = sorted({r[0] for r in mc.execute(
        "SELECT DISTINCT trade_date FROM futures_daily WHERE symbol='fu'")})
    DL = {r[0]: (r[1], r[2], r[3], r[4]) for r in mc.execute(
        "SELECT trade_date, open, high, low, close FROM futures_daily WHERE symbol='fu'")}
    mc.close()
    print("  ⭐ 真实交易日历 = %d 天（%s ~ %s）" % (len(CAL), CAL[0], CAL[-1]))

    def next_td(d: dt.date) -> str:
        """⭐ 日历日之后的第一个交易日（⚠️ d 当日若是交易日则返回它）"""
        k = bisect.bisect_left(CAL, d.isoformat())
        return CAL[k] if k < len(CAL) else CAL[-1]

    mb = sqlite3.connect(f"file:{MBAR}?mode=ro", uri=True)
    rows = list(mb.execute(
        "SELECT ts, open, close FROM futures_minute WHERE symbol='fu' ORDER BY ts"))
    mb.close()
    # ⭐ 修正的聚合：⭐ 夜盘 21:00+ ⇒ d 之后的第一个【交易日】（⚠️ 不含 d 本身）
    trade = collections.defaultdict(dict)
    for ts, o, cc in rows:
        d = dt.date.fromisoformat(ts[:10])
        t = ts[11:16]
        if t >= "21:00":
            k = bisect.bisect_right(CAL, d.isoformat())   # ⚠️ 严格之后
            if k >= len(CAL):
                continue
            td = CAL[k]
        elif t <= "15:00":
            td = d.isoformat()
        else:
            continue
        trade[td][t] = (o, cc)
    tds = sorted(trade)
    print("  ⭐ 交易日（分钟）= %d（%s ~ %s）" % (len(tds), tds[0], tds[-1]))
    print()
    # ══ ① 对齐检验（⚠️ 关键）
    print("  ── ⭐⭐ 对齐检验：⭐ 分钟 09:00 vs 日线 open ──")
    ok = bad = 0
    ex = []
    for td in tds:
        if td not in DL or "09:00" not in trade[td]:
            continue
        mo = trade[td]["09:00"][0]
        do = DL[td][0]
        if not mo or not do:
            continue
        if abs(mo / do - 1.0) > 0.005:
            bad += 1
            if len(ex) < 4:
                ex.append((td, mo, do))
        else:
            ok += 1
    print("     ⭐ 一致 = **%d** · 不一致 = **%d**（%.1f%%）"
          % (ok, bad, 100.0 * bad / max(1, ok + bad)))
    for td, mo, do in ex:
        print("        ⚠️ %s：分钟 %.0f vs 日线 %.0f（%.1f%%）" % (td, mo, do, (mo / do - 1) * 100))
    print()
    # ══ ② 跳空
    print("  ── ⭐ 隔夜跳空分布（⚠ 修正后）──")
    gaps = []
    for td in tds:
        d0 = dt.date.fromisoformat(td)
        k = bisect.bisect_left(CAL, td) - 1
        if k < 0:
            continue
        pb = CAL[k]
        if pb in trade and td in trade and "22:59" in trade[pb] and "09:00" in trade[td]:
            nc = trade[pb]["22:59"][1]
            do2 = trade[td]["09:00"][0]
            if nc and do2:
                gaps.append(abs(do2 / nc - 1.0))
    if gaps:
        gs = sorted(gaps)
        for q, lab in ((0.5, "中位"), (0.9, "90%"), (0.95, "95%"), (0.99, "99%")):
            print("     ⭐ %-6s %.3f%%" % (lab, gs[int(q * len(gs))] * 100))
        print("     ⭐ 最大 %.3f%% · 超过 3%% 的 = %d / %d = %.1f%%"
              % (gs[-1] * 100, sum(1 for g in gs if g > 0.03), len(gs),
                 100.0 * sum(1 for g in gs if g > 0.03) / len(gs)))
    print()
    # ══ ③ 层3 重算
    fee = spec.get("fu", (None, 10, 1))[0]
    cost = (2 * (fee if fee else 1.0) + 1.8) / 10000.0
    obs = []
    for i, td in enumerate(tds):
        k = bisect.bisect_left(CAL, td)
        if k <= 0:
            continue
        pb = CAL[k - 1]
        if pb not in trade or td not in trade:
            continue
        if "21:00" not in trade[pb] or "14:59" not in trade[td]:
            continue
        cand = [x for x in cds2 if x <= pb]
        if not cand:
            continue
        fr = cl[cand[-1]]
        if abs(fr) < FR_T:
            continue
        pin = trade[pb]["21:00"][0]
        pout = trade[td]["14:59"][1]
        if not pin or not pout:
            continue
        obs.append((td, (1.0 if fr > 0 else -1.0) * (pout / pin - 1.0) - cost))
    sub = [y for d, y in obs if d[:4] >= "2018"]
    print("  ── ⭐⭐ 层3（⚠ 修正聚合后 · 2018+）──")
    if len(sub) >= 50:
        m, t, n = tstat(sub)
        print("     ⭐ 笔数 %d · 每笔 %+.4f%% · ⭐ **t = %+.2f** · 年化(0.25x) **%+.1f%%**"
              % (n, m * 100, t, m * LEV * 244 * 100))
        print("     ⭐ 胜率 %.1f%%" % (100.0 * sum(1 for y in sub if y > 0) / n))
    else:
        print("     ⚠️ 样本不足（%d）" % len(sub))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【对齐率接近 100%】⇒ ⭐ **聚合修正成功**")
    print("     ⭐ 而层3 的 t 与年化就是【分钟口径的权威数字】")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只用 `fu`**")
    print("     ② ⚠ **日历从 `futures_daily` 取**（⚠️ 它可能漏某些交易日）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
