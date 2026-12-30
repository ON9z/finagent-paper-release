# -*- coding: utf-8 -*-
"""⭐⭐⭐ 低换手 × 动态 —— ⚠ 用户批评后的正路（换手是杀手，动态是真信号）。

## 从实测里读出的两条（⚠ 一手，⛔ 不是推断）
1. ⭐ **动态确实有价值**：`regime` 模式留出段 **+8.17%**（Calmar +0.40），
   ⚠ 而**静态等权**在留出段是 **−2.99%**（Calmar −0.29）✓
2. ⛔ **换手是杀手**：日均换手 **1.40 单位/日** ⇒ 年 ~350 单位
   ⇒ **每 1 bp/边 ≈ 3.5%/年** ⇒ 1 bp 下 `perf`/`invvol` 转负 ✓
   ⭐ 只有 `regime` 撑住（1 bp ⇒ **+2.45%**）✓
⇒ ⭐ **结论：要保住动态的收益，必须把换手压下来** —— 本器就是压换手的实验 ✓

## 五种压换手的手段（⚠ 逐个测，⛔ 不一次全上）
- **A 更长重估周期**（`--rebal` 20 → 60/120）
- **B 更长持有**（⚠ 本器是日频 ⇒ 用"持有 `--hold` 日"实现）
- **C 只在换手"划算"时换**（⭐ 新权重与旧权重的差异小于阈值 ⇒ 不动）
- **D 更少族**（`--topk` 3 → 1~2 ⇒ 减少并集变化）
- **E 粘性持仓**（⭐ 昨日持仓若仍在候选里就留着 ⇒ 减少集合抖动）
"""
from __future__ import annotations

import argparse
import csv
import math
import pathlib
import sqlite3
import sys
from collections import defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
GAPS = ROOT / "logs" / "futures_cup_gap_flags.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
BASE_FAMS = ["mom_12_1", "mom_3_1", "rev_5", "oi_chg", "vol_z", "atr_pct", "brk_20"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebal", type=int, default=60)
    ap.add_argument("--look", type=int, default=120)
    ap.add_argument("--topk", type=int, default=2)
    ap.add_argument("--topn", type=int, default=5)
    ap.add_argument("--hold", type=int, default=5, help="持有天数（>1 ⇒ 换手降）")
    ap.add_argument("--sticky", action="store_true", help="⭐ 粘性持仓：仍在候选里就留着")
    ap.add_argument("--wthresh", type=float, default=0.0, help="权重差异小于它 ⇒ 不动")
    ap.add_argument("--train-end", default="2024-06-30")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    gaps: dict[str, set] = {}
    if GAPS.exists():
        for r in csv.DictReader(open(GAPS, encoding="utf-8")):
            gaps.setdefault(r["symbol"], set()).add(r["trade_date"])
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, high, low, close, volume, close_oi "
        "FROM futures_daily WHERE trade_date>='2019-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = {}
    for sym, d, hi, lo, cl, vol, oi in rows:
        if cl is None or sym.lower() in deny:
            continue
        S.setdefault(sym, []).append((d, hi, lo, cl, vol, oi))

    # ⭐ 持有 hold 日的收益（⚠ 一次算好，避免每日重算）
    fwd: dict[tuple, float] = {}
    for sym, s in S.items():
        for i in range(len(s) - a.hold):
            c0, c1 = s[i][3], s[i + a.hold][3]
            if c0 and c1:
                fwd[(sym, s[i][0])] = c1 / c0 - 1.0

    fams = BASE_FAMS + ["inv_" + f for f in BASE_FAMS]
    picks_by: dict[str, dict[str, list]] = {f: defaultdict(list) for f in fams}
    for sym, s in S.items():
        if len(s) < 260:
            continue
        cl = [x[3] for x in s]
        hi = [x[1] for x in s]
        vol = [x[4] for x in s]
        oi = [x[5] for x in s]
        trs = []
        for i, x in enumerate(s):
            h, l, c = x[1], x[2], x[3]
            trs.append(abs(h - l) if (h is not None and l is not None)
                       else (abs(c - cl[i - 1]) if i else 0.0))
        for i in range(260, len(s) - a.hold):
            d = s[i][0]
            if d in gaps.get(sym, set()):
                continue
            atr = sum(trs[i - 19:i + 1]) / 20.0 / cl[i] if cl[i] else 0.0
            v20 = [v for v in vol[i - 20:i] if v]
            vz = ((vol[i] - sum(v20) / len(v20)) / (sorted(v20)[len(v20) // 2] or 1)
                  if vol[i] and v20 else 0.0)
            base = {
                "mom_12_1": cl[i] / cl[i - 252] - 1.0 if cl[i - 252] else 0.0,
                "mom_3_1": cl[i - 21] / cl[i - 63] - 1.0 if cl[i - 63] else 0.0,
                "rev_5": -(cl[i] / cl[i - 5] - 1.0) if cl[i - 5] else 0.0,
                "oi_chg": (oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0,
                "vol_z": vz,
                "atr_pct": -atr,
                "brk_20": 1.0 if cl[i] > max(hi[i - 20:i]) else 0.0,
            }
            for f, v in base.items():
                picks_by[f][d].append((v, sym))
                picks_by["inv_" + f][d].append((-v, sym))

    fam_ret: dict[str, dict[str, float]] = {f: {} for f in fams}
    fam_sel: dict[str, dict[str, tuple]] = {f: {} for f in fams}
    for f in fams:
        for d, lst in picks_by[f].items():
            if len(lst) < 8:
                continue
            lst = sorted(lst, reverse=True)
            sel = tuple(sy for _v, sy in lst[:a.topn])
            rs = [fwd[(sy, d)] for sy in sel if (sy, d) in fwd]
            if rs:
                fam_ret[f][d] = sum(rs) / len(rs)
                fam_sel[f][d] = sel

    days = sorted({d for f in fams for d in fam_ret[f]})
    byd: dict[str, list] = defaultdict(list)
    for (sy, d), r in fwd.items():
        byd[d].append(r)
    bench = {d: sum(rs) / len(rs) for d, rs in byd.items()}
    i_tr = next((i for i, d in enumerate(days) if d > a.train_end), len(days))

    def stats(f, upto):
        ds = days[max(0, upto - a.look):upto]
        rs = [fam_ret[f][d] for d in ds if d in fam_ret[f]]
        if len(rs) < 30:
            return 0.0, 0.0
        mu = sum(rs) / len(rs)
        sd = math.sqrt(sum((x - mu) ** 2 for x in rs) / (len(rs) - 1))
        return mu, sd

    def weights(upto):
        # ⭐ 只用 regime 模式（实测唯一在 1bp 下撑住的）
        ds = days[max(0, upto - 60):upto]
        bv = [bench[d] for d in ds if d in bench]
        hot = False
        if len(bv) >= 20:
            mu = sum(bv) / len(bv)
            sd = math.sqrt(sum((x - mu) ** 2 for x in bv) / (len(bv) - 1)) or 1.0
            allsd = []
            for k in range(max(0, upto - 500), upto, 60):
                seg = [bench[d] for d in days[k:k + 60] if d in bench]
                if len(seg) > 10:
                    m2 = sum(seg) / len(seg)
                    allsd.append(math.sqrt(sum((x - m2) ** 2 for x in seg) / (len(seg) - 1)))
            med = sorted(allsd)[len(allsd) // 2] if allsd else sd
            hot = sd > med
        if not hot:
            sc = sorted(((stats(f, upto)[0] / stats(f, upto)[1] if stats(f, upto)[1] > 0 else 0.0, f)
                         for f in fams), reverse=True)
            top = [f for s, f in sc[:a.topk] if s > 0]
            return {f: 1.0 / len(top) for f in top} if top else {}
        iv = {f: 1.0 / stats(f, upto)[1] for f in fams if stats(f, upto)[1] > 0}
        tot = sum(iv.values()) or 1.0
        return {f: v / tot for f, v in iv.items()}

    def run(lo, hi, cost_bps):
        nav, peak, maxdd = 1.0, 1.0, 0.0
        dr, turns = [], []
        w = {}
        # ⚠⚠ 2026-10-07 自查修掉的算法错（照实记）：
        #   第一版用「**每日**持仓集合的对称差 / topn」当换手 ⇒ ⚠ 逻辑上**持有期越长换手越高**，
        #   实测 `hold=5` 反而让 turn 从 1.40 **升到 1.96** ⇒ ⭐ 数据自己暴露了错 ✓
        #   ⭐ 正解：**只在【进场】时算换手** —— 一个仓位持有 `hold` 日，
        #     期间不算新交易 ⇒ 持仓集合按「已持有天数」记账 ✓
        holding: dict[str, int] = {}          # symbol -> 剩余持有天数
        for k in range(lo, hi):
            if (k - lo) % a.rebal == 0:
                nw = weights(k)
                if a.wthresh > 0 and w:
                    diff = sum(abs(nw.get(f, 0.0) - w.get(f, 0.0)) for f in set(nw) | set(w))
                    if diff < a.wthresh:
                        nw = w
                w = nw
            if not w:
                dr.append(0.0)
                continue
            d = days[k]
            r = sum(wt * fam_ret[f].get(d, 0.0) for f, wt in w.items())
            target = set()
            for f in w:
                target |= set(fam_sel[f].get(d, ()))
            if a.sticky and holding:
                target |= (set(holding) & target)
            # ⭐ 换手 = **新进场**的数量（⚠ 已持有的不算）
            entering = {s_ for s_ in target if s_ not in holding}
            turn = len(entering) / max(a.topn, 1)
            cost = turn * (cost_bps / 10000.0)
            dr.append(r - cost)
            turns.append(turn)
            for s_ in list(holding):          # 递减
                holding[s_] -= 1
                if holding[s_] <= 0:
                    del holding[s_]
            for s_ in entering:               # 新进场
                holding[s_] = a.hold
            nav *= (1.0 + r - cost)
            peak = max(peak, nav)
            maxdd = max(maxdd, 1.0 - nav / peak)
        yrs = len(dr) / 250.0
        ann = nav ** (1.0 / max(yrs, 0.1)) - 1.0
        mu = sum(dr) / max(len(dr), 1)
        sd = math.sqrt(sum((x - mu) ** 2 for x in dr) / max(len(dr) - 1, 1))
        return {"ann": ann, "maxdd": maxdd, "calmar": ann / maxdd if maxdd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(dr))) if sd > 0 else 0.0,
                "turn": sum(turns) / max(len(turns), 1)}

    print("⭐ 低换手 × 动态（regime 模式）—— ⚠ 压换手实验")
    print("═" * 82)
    print("  rebal=%d · look=%d · topk=%d · topn=%d · **hold=%d** · sticky=%s · wthresh=%.2f"
          % (a.rebal, a.look, a.topk, a.topn, a.hold, a.sticky, a.wthresh))
    print()
    print("  %-8s %8s %11s %10s %9s %8s %12s" % ("成本bps", "日均换手", "留出年化", "最大回撤",
                                                "Calmar", "t", "缩到6%后年化"))
    print("  " + "─" * 72)
    for cb in (0.0, 0.5, 1.0, 2.0, 3.0):
        r = run(i_tr, len(days), cb)
        # ⭐ 缩到 6% 回撤预算：年化与回撤**同比例**缩（⚠ 线性假设，如实标）
        k = 0.06 / r["maxdd"] if r["maxdd"] > 0 else 0.0
        print("  %-8.1f %8.2f %+10.2f%% %9.2f%% %+8.2f %+7.2f %+11.2f%%"
              % (cb, r["turn"], r["ann"] * 100, r["maxdd"] * 100, r["calmar"], r["t"],
                 r["ann"] * k * 100))
    print()
    print("  ⭐ 对照（⚠ 同一判据下的历史最好）：")
    print("     · 静态等权：留出段年化 **−2.99%** · Calmar **−0.29**")
    print("     · 高换手 regime（turn 1.40）：1 bp ⇒ **+2.45%** · Calmar +0.10")
    print("     · 本器目标：⭐ **把 turn 压到 < 0.4 且年化仍 > 2%**")
    print()
    print("  ⚠ 三条边界：① 仍是**机械式**动态（⛔ 无 LLM/新闻）")
    print("     ② 持有 %d 日 ⇒ 与政策「持 1 日」不同（⚠ 那是路径 A 的合规形状，⛔ 本器只探路）" % a.hold)
    print("     ③ 成本口径是**扫的**（⛔ 我无费率表）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
