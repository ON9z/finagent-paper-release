"""(b) 「技术闸真的生效」的端到端验证 + 连锁效应量化。

⚠ 本脚本**没有「旧版对照」**，因为 (b) 的缺陷不是逻辑错，是**接线错** ——
  `screen_stocks` 的过滤逻辑一直是对的，是 `analyze_commands.py` **从不提供**
  sma_20/sma_60/rsi_14 这三列，让四个闸静默空转。所以证据只能是：
    ① 逐行核对「返回的每一行是否满足它自己的技术闸」（Q1）；
    ② **补指标前后的通过数对比**（Q2 = 连锁效应）。
  「补指标前」用「同一份 df 不带那三列」来模拟 —— 那就是 CLI 修复前的真实形状。

用法（只读）：
    python -X utf8 scripts/_verify_screen_technicals.py
"""
from __future__ import annotations

import sys
import time

import pandas as pd

sys.path.insert(0, ".")

from src.analysis.screening import SCREENER_PRESETS, screen_stocks   # noqa: E402
from src.cli.analyze_commands import _technical_snapshot             # noqa: E402
from src.data.storage.repositories import StockRepo                  # noqa: E402

GATES = ("above_ma20", "above_ma60", "rsi_min", "rsi_max")


def main() -> int:
    import datetime as dt
    with StockRepo() as repo:
        stocks = repo.get_all(exclude_st=True)
        asof = repo.latest_qfq_date(dt.date.today())
        rows = repo.get_daily_qfq_by_date(asof) or []
    df = pd.DataFrame([{
        "code": d["code"], "close": d["close"], "change_pct": d["change_pct"],
        "volume": d["volume"], "amount": d["amount"], "turnover": d["turnover"],
        "pe_ttm": d["pe_ttm"], "pb": d["pb"],
        "total_mv": d["total_mv"], "circ_mv": d["circ_mv"]} for d in rows])
    smap = {s.code: s for s in stocks}
    df["name"] = df["code"].map(
        lambda c: getattr(smap.get(c), "name", "") if smap.get(c) else "")

    t0 = time.time()
    tech = _technical_snapshot(asof)
    print(f"技术指标快照: {'None' if tech is None else len(tech)} 行 / {time.time()-t0:.1f}s")
    if tech is None:
        print("❌ 取不到指标 ⇒ 无法验证")
        return 1
    print("  有值率: sma_20 %.1f%% · sma_60 %.1f%% · rsi_14 %.1f%%"
          % (100 * tech.sma_20.notna().mean(), 100 * tech.sma_60.notna().mean(),
             100 * tech.rsi_14.notna().mean()))

    df_old = df.copy()                                   # 补指标前 = CLI 修复前的形状
    df_new = df.merge(tech, on="code", how="left")       # 补指标后

    print()
    print("%-16s %9s %9s %9s   %s" % ("preset", "补前通过", "补后通过", "变化", "闸是否真生效"))
    print("-" * 80)
    all_ok = True
    for name, f in SCREENER_PRESETS.items():
        n_old = len(screen_stocks(df_old, filters=f, top_n=10 ** 7))
        out = screen_stocks(df_new, filters=f, top_n=10 ** 7)
        n_new = len(out)
        bad = []
        checks = {
            "above_ma20": ("sma_20", lambda r: r["close"] > r["sma_20"]),
            "above_ma60": ("sma_60", lambda r: r["close"] > r["sma_60"]),
            "rsi_min":    ("rsi_14", lambda r: r["rsi_14"] >= f.get("rsi_min", 0)),
            "rsi_max":    ("rsi_14", lambda r: r["rsi_14"] <= f.get("rsi_max", 100)),
        }
        for k in GATES:
            if k not in f or not len(out):
                continue
            col, pred = checks[k]
            if col not in out.columns:
                bad.append(f"{k}:列缺失")
                continue
            viol = [r for _, r in out.iterrows()
                    if not (pd.notna(r[col]) and pred(r))]
            if viol:
                bad.append(f"{k}:{len(viol)}行违反")
        gates = [k for k in GATES if k in f]
        verdict = "—(本无技术闸)" if not gates else ("✅ 生效" if not bad else "❌ " + ";".join(bad))
        all_ok &= not bad
        print("%-16s %9d %9d %+9d   %s" % (name, n_old, n_new, n_new - n_old, verdict))

    print("-" * 80)
    print("Q1 结论:", "全部闸真的生效 ✅" if all_ok else "有闸未生效 ❌")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
