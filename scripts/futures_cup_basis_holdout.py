# -*- coding: utf-8 -*-
"""⭐⭐⭐ E1 重做：基差 / 期限结构族 —— ⚠ 只测**近两年**（省取数），带 CSV 缓存。

## 为什么要重做（⚠ 上一版的教训）
第一版 `futures_cup_spot_basis.py` 从 2021 年起**逐日**取现货价表 ⇒ **~1170 次外部调用**
⇒ ⚠ 实测 **25 分钟无输出**，被我 kill 掉 ✓
⭐ 本版：① **只测 2024-07 起的留出段**（⚠ 那本来就是判据要看的那段）
② **落盘缓存**（⚠ 重跑不重复取数）③ **每 50 日打印进度** ✓

## ⭐ 为什么基差/carry 值得单独重视（⚠ 与前面所有族的本质区别）
⚠ 前面测的**全是预测型信号**（动量/反转/量能…）⇒ 它们赌"未来会怎样" ✓
⭐ 而 **carry 是【准套利】**：近月与远月的价差**到期必然收敛**
⇒ ⭐ 它**不需要预测**，只需要「持有到收敛」
⚠ **所以它是我测过的族里【唯一】有"结构性理由"的** —— 这值得单独验一遍 ✓

## 口径（⚠ 写死）
- **carry** = `(near_price − dominant_price) / dominant_price`
  ⚠ 近月**升水**（carry > 0）⇒ 做多；近月**贴水** ⇒ 做空 ✓
- **basis** = `(spot_price − dominant_price) / dominant_price`
- 前瞻：次日收益（⚠ 与 `futures_cup_decay.py` 同口径 ⇒ 可比）
- ⭐ **按横截面百分位**取前 N / 后 N（⚠ 与前面族同尺子）✓
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "futures_cup_spot_cache.json"
OUT = ROOT / "logs" / "futures_cup_basis_holdout.csv"
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2024-07-01")
    ap.add_argument("--end", default="2026-09-30")
    ap.add_argument("--topn", type=int, default=5)
    ap.add_argument("--refresh", action="store_true", help="⛔ 忽略缓存重新取数")
    a = ap.parse_args()

    import sqlite3
    import warnings
    warnings.filterwarnings("ignore")
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, close FROM futures_daily WHERE trade_date>=? "
        "AND trade_date<=? ORDER BY symbol, trade_date", (a.start, a.end)))
    conn.close()
    bys: dict[str, list] = collections.defaultdict(list)
    for sym, d, cl in rows:
        if cl:
            bys[sym].append((d, cl))
    fwd: dict[tuple, float] = {}
    for sym, lst in bys.items():
        for i in range(len(lst) - 1):
            fwd[(sym, lst[i][0])] = lst[i + 1][1] / lst[i][1] - 1.0
    days = sorted({d for sym, lst in bys.items() for d, _c in lst})
    print("⭐ E1 重做：基差 / 期限结构（⚠ 只测 %s → %s，共 %d 日）" % (a.start, a.end, len(days)))

    cache: dict[str, dict] = {}
    if CACHE.exists() and not a.refresh:
        try:
            cache = json.loads(CACHE.read_text(encoding="utf-8"))
            print("  缓存已有 %d 日 ✓（⚠ 只补缺失的）" % len(cache))
        except Exception:                                      # noqa: BLE001
            cache = {}
    todo = [d for d in days if d not in cache]
    print("  待取 %d 日 · 已有 %d 日" % (len(todo), len(days) - len(todo)))

    if todo:
        import akshare as ak
        for j, d in enumerate(todo):
            ymd = d.replace("-", "")
            try:
                df = ak.futures_spot_price_daily(start_day=ymd, end_day=ymd)
                recs = {}
                if df is not None and len(df):
                    for _, r in df.iterrows():
                        sym = str(r.get("symbol", "")).strip()
                        sp, dom, near = (r.get("spot_price"),
                                         r.get("dominant_contract_price"),
                                         r.get("near_contract_price"))
                        try:
                            recs[sym] = {
                                "basis": ((float(sp) - float(dom)) / float(dom)
                                          if sp is not None and dom else None),
                                "carry": ((float(near) - float(dom)) / float(dom)
                                          if near is not None and dom else None)}
                        except (TypeError, ValueError):
                            continue
                cache[d] = recs
            except Exception:                                  # noqa: BLE001
                cache[d] = {}
            if (j + 1) % 50 == 0:
                CACHE.parent.mkdir(parents=True, exist_ok=True)
                CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
                print("     … %d/%d 日（缓存已落盘）" % (j + 1, len(todo)))
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    print("  ✅ 取数完成（缓存 %d 日）" % len(cache))

    # ── 逐年：横截面百分位取前 N ──
    byd: dict[str, list] = collections.defaultdict(list)
    for d, recs in cache.items():
        for sym, v in recs.items():
            f = fwd.get((sym, d))
            byd[d].append({"symbol": sym, "basis": v.get("basis"),
                           "carry": v.get("carry"), "fwd": f})

    print()
    print("  %-24s %10s %10s %9s %8s %8s" % ("族", "年化超额", "t", "样本日", "胜率", "覆盖品种"))
    print("  " + "─" * 74)
    summary = []
    for key in ("carry", "basis"):
        exs, benchs = [], []
        syms = set()
        for d in sorted(byd):
            lst = [r for r in byd[d] if r["fwd"] is not None]
            if len(lst) < 8:
                continue
            bench = sum(r["fwd"] for r in lst) / len(lst)
            cand = [r for r in lst if r.get(key) is not None]
            if len(cand) < 8:
                continue
            cand.sort(key=lambda r: -(r[key] if r[key] is not None else 0.0))
            top = cand[:a.topn]
            bot = cand[-a.topn:]
            # ⚠ 多空：多头 top − 空头 bot（⭐ carry 有方向性 ⇒ 该做多空）
            long_r = sum(r["fwd"] for r in top) / len(top)
            short_r = sum(r["fwd"] for r in bot) / len(bot)
            exs.append(long_r - short_r)
            benchs.append(bench)
            syms |= {r["symbol"] for r in cand}
        if len(exs) < 30:
            print("  %-24s %10s" % (key + "（样本不足）", "—"))
            continue
        mu = sum(exs) / len(exs)
        sd = math.sqrt(sum((x - mu) ** 2 for x in exs) / (len(exs) - 1))
        t = mu / (sd / math.sqrt(len(exs))) if sd > 0 else 0.0
        ann = mu * 250
        win = sum(1 for x in exs if x > 0) / len(exs)
        print("  %-24s %+9.2f%% %+9.2f %9d %7.1f%% %8d"
              % (key + " 多空", ann * 100, t, len(exs), win * 100, len(syms)))
        summary.append({"key": key, "ann": ann, "t": t, "n": len(exs),
                        "win": win, "syms": len(syms)})
    print()
    print("  ⭐ 判据（⚠ 与前面所有族同尺子）：**|t| > 2** 才算有优势")
    for s in summary:
        print("     %-8s t=%+.2f ⇒ %s" % (s["key"], s["t"],
              "✅ 过 t 闸" if abs(s["t"]) > 2 else "⛔ 未过"))
    print()
    print("  ⚠ 三条边界：① 未计成本（⚠ 多空 = 双边手续费）")
    print("     ② ⚠ 现货价表覆盖不全（⚠ 已报覆盖品种数）")
    print("     ③ ⚠ 逐日调用可能有**静默缺失日**（缓存里存空 dict ⇒ ⚠ 已如实保留）✓")
    if summary:
        OUT.write_text("key,ann,t,n_days,win_rate,symbols\n" + "\n".join(
            "%s,%.6f,%.4f,%d,%.4f,%d" % (s["key"], s["ann"], s["t"], s["n"], s["win"], s["syms"])
            for s in summary), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
