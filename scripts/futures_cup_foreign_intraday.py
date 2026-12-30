# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 修正：用【开盘→收盘】而非【收盘→收盘】—— ⚠ 顾问指出的不可交易段。

## 顾问诊断（⚠ 逐字）
> **Q2**：最可能错在「**收益区间/成交时点**」⇒ ⭐ **`中国当日收益`若是【前收→收】**，
> ⭐ **会把信号发布前的夜盘/隔夜跳空算进去** ✓
> **动作**：改成 `v = sign(外盘_{t−1}) × (中国_t收盘 / 中国_t信号后首价 − 1) − 成本` ✓
> **Q1**：⭐⭐ **「年化不可信，命中率更可信但也要重验；二者若冲突，先信命中率」** ✓
> **Q5**：⭐ **若年化<50% 或 命中率≈50% ⇒ 原结果作废** ✓

## 本器做三件（⚠ 逐条对照顾问）
1. ⭐ **`隔夜段`**：`前收 → 今开`（⚠ **信号已反映在此 ⇒ 不可交易**）
2. ⭐ **`日内段`**：`今开 → 今收`（⭐ **可交易 ⇒ 正解**）
3. ⭐ **两段的命中率与年化**（⚠ 全报）✓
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
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from futures_cup_foreign_driver import MAP  # noqa: E402

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "futures_cup_foreign.json"
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ANN = math.sqrt(250)
TRAIN_END = "2023-12-31"
FEE = 0.70


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    data = json.loads(CACHE.read_text(encoding="utf-8"))
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, close FROM futures_daily "
        "WHERE trade_date>='2016-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    # ⚠ 存 (open, close)
    P: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, cl in rows:
        if cl and cl > 0:
            P[sym.lower()].append((d, op, cl))

    def frets(ser):
        ds = sorted(ser)
        return {ds[i]: ser[ds[i]] / ser[ds[i - 1]] - 1.0
                for i in range(1, len(ds)) if ser[ds[i - 1]]}

    F = {k: frets(data[k]) for k in data}
    print("⭐⭐⭐⭐ 修正：用【开盘→收盘】而非【收盘→收盘】（⚠ 顾问指出的不可交易段）")
    print("═" * 100)
    print("  ⭐ 顾问：⭐⭐ 「年化不可信，命中率更可信；二者若冲突，先信命中率」")
    print("  ⭐ 顾问 Q5 判据：**若年化<50% 或 命中率≈50% ⇒ 原结果作废**")
    print()
    print("  %-6s %-6s %8s %8s %10s %10s %11s %11s %8s"
          % ("期货", "外盘", "样本", "lag", "隔夜命中", "日内命中", "隔夜年化", "日内年化",
             "日内IR"))
    print("  " + "─" * 100)
    out = {}
    for cns, fk in sorted(MAP.items()):
        if cns not in P or fk not in F:
            continue
        # ⚠ 内盘 series：⚠ 需要 (d, open, close) 且 open 有效
        ser = [(d, op, cl) for d, op, cl in P[cns] if op and op > 0]
        if len(ser) < 400:
            continue
        fidx = {d: i for i, d in enumerate(sorted(F[fk]))}
        fd = sorted(F[fk])
        fser = F[fk]
        r_overn, r_intra, sigs = [], [], []
        for i in range(1, len(ser)):
            d, op, cl = ser[i]
            pc = ser[i - 1][2]
            j = fidx.get(d)
            if j is None or j - 1 < 1 or not pc:
                continue
            sg = fser[fd[j - 1]]           # ⭐ 外盘 lag=1
            ov = op / pc - 1.0             # ⭐ 隔夜段
            it = cl / op - 1.0             # ⭐ 日内段
            if abs(ov) > 0.15 or abs(it) > 0.15:
                continue
            sigs.append(d)
            r_overn.append((1.0 if sg > 0 else -1.0) * ov)
            r_intra.append((1.0 if sg > 0 else -1.0) * it)
        if len(r_intra) < 300:
            continue

        def blk(vals, dates, name):
            tr = [(v, d) for v, d in zip(vals, dates) if d <= TRAIN_END]
            ho = [(v, d) for v, d in zip(vals, dates) if d > TRAIN_END]
            if len(tr) < 200 or len(ho) < 100:
                return None
            def st(v):
                vv = [x - 2 * FEE / 10000.0 for x in v]
                mu = sum(vv) / len(vv)
                sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1))
                nav = 1.0
                for x in vv:
                    nav *= (1 + x)
                ann = (nav ** (250.0 / len(vv)) - 1.0) if nav > 0 else -1.0
                return ann, ((mu / sd) * ANN if sd > 0 else 0.0)
            a_t, i_t = st([v for v, _d in tr])
            a_h, i_h = st([v for v, _d in ho])
            hit = sum(1 for v, _d in zip(vals, dates)
                      if v > 0) / max(len(vals), 1)
            return {"ann_t": a_t, "ir_t": i_t, "ann_h": a_h, "ir_h": i_h, "hit": hit,
                    "n": len(vals)}
        bo = blk(r_overn, sigs, "隔夜")
        bi = blk(r_intra, sigs, "日内")
        if bi is None:
            continue
        out[(cns, fk)] = (bo, bi)
        print("  %-6s %-6s %8d %8d %9.2f%% %9.2f%% %10.2f%% %10.2f%% %+7.2f"
              % (cns, fk, bi["n"], 1, (bo["hit"] * 100 if bo else 0.0), bi["hit"] * 100,
                 (bo["ann_h"] * 100 if bo else 0.0), bi["ann_h"] * 100, bi["ir_h"]))

    print()
    print("  ── ⭐⭐⭐ 汇总（⚠ 顾问 Q1：先信命中率）──")
    if out:
        hits_o = [bo["hit"] for bo, _bi in out.values() if bo]
        hits_i = [bi["hit"] for _bo, bi in out.values()]
        anns_i = [bi["ann_h"] for _bo, bi in out.values()]
        anns_o = [bo["ann_h"] for bo, _bi in out.values() if bo]
        print("     ⭐ **隔夜段命中率中位 = %.2f%%**（%d 个映射）"
              % (sorted(hits_o)[len(hits_o) // 2] * 100, len(hits_o)))
        print("     ⭐ **日内段命中率中位 = %.2f%%**（%d 个映射）"
              % (sorted(hits_i)[len(hits_i) // 2] * 100, len(hits_i)))
        print("     ⭐ 隔夜段留出年化中位 = %+.2f%%" % (sorted(anns_o)[len(anns_o) // 2] * 100))
        print("     ⭐ **日内段留出年化中位 = %+.2f%%**"
              % (sorted(anns_i)[len(anns_i) // 2] * 100))
        n_over50 = sum(1 for x in anns_i if x > 0.5)
        print("     ⭐ 日内段年化 >50%% 的映射 **%d / %d**" % (n_over50, len(anns_i)))
        print()
        print("     ⭐ **顾问 Q5 判据**：若年化<50% 或 命中率≈50% ⇒ 原结果作废")
        med_hit = sorted(hits_i)[len(hits_i) // 2]
        med_ann = sorted(anns_i)[len(anns_i) // 2]
        if med_hit < 0.55 or med_ann < 0.5:
            print("        ⇒ ⛔⛔ **原结果作废**（⚠ 日内命中率 %.2f%% · 年化 %+.2f%%）"
                  % (med_hit * 100, med_ann * 100))
        else:
            print("        ⇒ ⚠ **未触发作废**（⚠ 但须再看个体）")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ 用 **`open`** 作「信号后首价」（⚠ 真实首价是夜盘开盘或集合竞价）")
    print("     ② ⚠ **未含滑点**（⚠ 只有 0.70 bps 手续费 × 2）")
    print("     ③ ⚠ 外盘 **lag=1**（⚠ 按外盘日序 ⇒ ⚠ 近似）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
