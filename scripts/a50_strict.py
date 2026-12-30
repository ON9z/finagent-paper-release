# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ A50 因子的【时序严格化复检】（⚠️ 我怀疑有前视）。

## ⚠️ 疑点（⚠️ 照实）
```
⚠️ A50（富时中国 A50 期货）在【新加坡】交易 ⇒ ⭐ 日盘 09:00~16:30（北京）· 夜盘 T+1
⚠️ 而我的目标 = 国内商品的【次日段】（09:00→15:00）
⚠️ 若我用【D 日的 A50 收盘】（17:00 北京）预测【D+1 的国内段】
   ⇒ ⭐ **D+1 段的进场在 D+1 09:00** ⇒ ⭐ **D 日 17:00 的 A50 已知** ⇒ ✅ **无前视**
⚠️ 但 ⚠️ **我的目标写的是【次日段】（⚠️ D+1）而信号用 ≤ D**
   ⇒ ⭐ 需要确认【对齐是否正确】
⇒ ⭐ **本器做【三种对齐】对照** ✓
```
## ⚠️ 三种对齐
| 版本 | ⭐ 信号 | ⭐ 目标 | ⚠️ 可执行性 |
|---|---|---|---|
| **A** | ⭐ A50 ≤ **D**（当日）| ⭐ **D+1** 段 | ⭐ **可执行**（D 17:00 已知 ⇒ D+1 09:00 进场）|
| **B** | ⭐ A50 ≤ **D−1** | ⭐ **D+1** 段 | ⭐ 更保守 |
| **C** | ⭐ A50 ≤ **D−1** | ⭐ **D** 段 | ⚠️ 最保守（⚠️ 但少一天）|
"""
from __future__ import annotations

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
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
VJ = ROOT / "logs" / "fuyao_varieties.json"
CACHE = ROOT / "logs" / "external_a50.json"
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FIN = {"IC", "IF", "IH", "IM", "T", "TF", "TS", "TL"}
FR_T = 0.01


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ A50 因子时序严格化复检")
    print("═" * 110)
    a50 = json.loads(CACHE.read_text(encoding="utf-8"))
    ad = sorted(a50)
    a50r = {}
    for i in range(1, len(ad)):
        p, c = a50[ad[i - 1]][1], a50[ad[i]][1]
        if p:
            a50r[ad[i]] = c / p - 1.0
    print("  ⭐ A50 %d 日（%s ~ %s）" % (len(ad), ad[0], ad[-1]))
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol = {}, {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, high, low, close, volume FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
        v = [r[5] for r in px[s][-250:] if r[5]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and s.upper() not in FIN
            and vol.get(s, 0) >= 50000]
    print("  ⭐ 品种 %d" % len(keep))
    print()
    # ⭐ 三种对齐
    print("  ── ⭐⭐ 三种对齐（⚠ 阈 1% · 逆方向 · 逐品种成本）──")
    print("     %-26s %8s %14s %9s %10s %12s"
          % ("对齐", "笔数", "净收益", "t", "胜率", "逐品种正"))
    print("     " + "-" * 84)
    for nm, sig_off, tgt_off in (("⭐ A 信号≤D ⇒ 目标 D+1", 0, 1),
                                 ("⭐ B 信号≤D−1 ⇒ 目标 D+1", 1, 1),
                                 ("⚠️ C 信号≤D−1 ⇒ 目标 D", 1, 0)):
        obs = []
        for s in keep:
            fee = spec.get(s.lower(), (None, 10, 1))[0]
            tick = spec.get(s.lower(), (0, 10, 1))[2]
            rows = px[s]
            for i in range(1, len(rows)):
                # ⭐ 目标日 = rows[i + tgt_off]
                ti = i + tgt_off
                if ti >= len(rows):
                    continue
                tgt = rows[ti]
                if not tgt[1] or not tgt[4]:
                    continue
                seg = tgt[4] / tgt[1] - 1.0
                if abs(seg) > 0.20:
                    continue
                # ⭐ 信号日 = rows[i - sig_off]
                si = i - sig_off
                if si < 0:
                    continue
                sd_ = rows[si][0]
                cand = [x for x in ad if x <= sd_]
                if not cand or cand[-1] not in a50r:
                    continue
                fr = a50r[cand[-1]]
                if abs(fr) < FR_T:
                    continue
                c = rows[ti][4]
                cost = (2 * (fee if fee else 1.0) + 2 * (tick / c * 10000)) / 10000.0
                # ⭐ 逆：A50 涨 ⇒ 商品做空
                obs.append((tgt[0], s, -(1.0 if fr > 0 else -1.0) * seg - cost))
        if len(obs) < 200:
            continue
        m, t, n = tstat([x[2] for x in obs])
        win = sum(1 for x in obs if x[2] > 0) / n
        byv = collections.defaultdict(list)
        for d, s, y in obs:
            byv[s].append(y)
        pos = sum(1 for v in byv if sum(byv[v]) / len(byv[v]) > 0)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     %-26s %8d %+13.4f%% %+8.2f %9.1f%% %5d/%-3d %s"
              % (nm, n, m * 100, t, win * 100, pos, len(byv), vd))
    print()
    # ⭐ 逐段（⚠️ 用对齐 A）
    print("  ── ⭐ 逐年（⚠ 对齐 A · 阈 1% · 逆）──")
    obs = []
    for s in keep:
        fee = spec.get(s.lower(), (None, 10, 1))[0]
        tick = spec.get(s.lower(), (0, 10, 1))[2]
        rows = px[s]
        for i in range(1, len(rows) - 1):
            tgt = rows[i + 1]
            if not tgt[1] or not tgt[4]:
                continue
            seg = tgt[4] / tgt[1] - 1.0
            if abs(seg) > 0.20:
                continue
            cand = [x for x in ad if x <= rows[i][0]]
            if not cand or cand[-1] not in a50r:
                continue
            fr = a50r[cand[-1]]
            if abs(fr) < FR_T:
                continue
            c = tgt[4]
            cost = (2 * (fee if fee else 1.0) + 2 * (tick / c * 10000)) / 10000.0
            obs.append((tgt[0], s, -(1.0 if fr > 0 else -1.0) * seg - cost))
    byy = collections.defaultdict(list)
    for d, s, y in obs:
        byy[d[:4]].append(y)
    posy = 0
    for y in sorted(byy):
        m, t, n = tstat(byy[y])
        if m > 0:
            posy += 1
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "")
        print("     ⭐ %s n=%-5d 净 %+.4f%% · t=%+.2f %s" % (y, n, m * 100, t, vd))
    print("     ⭐ 逐年正：**%d / %d**" % (posy, len(byy)))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【对齐 A 与 B 都显著且逐品种多数正】⇒ ⭐ **A50 是真外部因子**")
    print("     ⚠️ 若【只有 A 显著】⇒ ⚠️ **可能有前视**")
    print("     ⛔ 若【逐品种 0%% 正】⇒ ⛔ **它是【单边市场暴露】而非真因子**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① A50 收盘时刻未实测(我按小于等于当日处理)")
    print("     ② ⚠ **逐品种 0%% 正是危险信号**（⚠️ 说明是方向性暴露）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
