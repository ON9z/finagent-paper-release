# -*- coding: utf-8 -*-
r"""A11 判据① · 估值家族在【宽窗 2016-01-04】上的**只读**实测。

## ⛔ 为什么不跑 `bt.backtest()`

同 `_a13_contest_pool_readonly.py`：`backtest()` 会 `_increment_trial_count()`
（写 `<EXCLUDED_DATA_ROOT>\database\factor_trial_count.json`，**只增不减**）。
本脚本逐字复刻 `backtest()` 的调用序列，**只删掉 `_increment_trial_count()` 那一步**
⇒ 与 `backtest()` 同口径、**零写入**（不写库、不写计数器、不写任何文件；结果只 print）。

## 本脚本要回答的问题（⭐ 一手，⛔ 不靠推理）

`factor_registry.DEAD_EVIDENCE['ps_ttm'/'pcf_ncf']` 的死因写的是
「同表同宽窗的**兄弟** `bm_ttm`/`sp_ttm` 实测 FAIL ⇒ 放宽救不回**该族**」。
⚠ 而项目自己的 `NON_INDEPENDENT_FACTORS` 写着：`sp_ttm` 参考 `ps_ttm`（**同一个 PS 假设**）、
   `bm_ttm` 参考 `pb`（**PB 假设，与 PS 无关**）。
⇒ 所以那句话把「另一个假设的失败」当成了 PS 的证据，并把 2 个外推到「该族」。
⇒ ⭐ 本脚本**直接跑本体**（`ps_ttm` / `pcf_ncf` / `pe_ttm` / `pb`，dir=low）在宽窗上的净 t，
   ⛔ 不再用任何代理；并**重测** `sp_ttm` vs `ps_ttm` 的选股重合度（⚠ 上次用的是过期的
   `available_since="2025-08-01"` ⇒ 只量了 280 天）。

用法:
    python -X utf8 scripts/_a11_wide_value_readonly.py --horizons 5,10,20
"""
from __future__ import annotations

import argparse
import ctypes
import os
import sys
import threading
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

WIDE = "2016-01-04"
# (因子, 方向) —— 全部按各因子登记的方向: 估值因子=低值便宜=low
TARGETS = [("ps_ttm", "low"), ("pcf_ncf", "low"), ("pe_ttm", "low"), ("pb", "low"),
           ("sp_ttm", "high")]  # sp_ttm 加进来是为了和 ps_ttm 对表

_peak = {"mb": 0.0}
_stop = threading.Event()


def _rss_mb() -> float:
    try:
        class PMC(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]
        psapi = ctypes.WinDLL("psapi")
        psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC),
                                               ctypes.c_ulong]
        psapi.GetProcessMemoryInfo.restype = ctypes.c_int
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentProcess.restype = ctypes.c_void_p
        p = PMC()
        p.cb = ctypes.sizeof(PMC)
        if not psapi.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(p), p.cb):
            return -1.0
        return p.WorkingSetSize / 1048576
    except Exception:
        return -1.0


def _watch() -> None:
    while not _stop.is_set():
        r = _rss_mb()
        if r > _peak["mb"]:
            _peak["mb"] = r
        time.sleep(2)


def _overlap(df: pd.DataFrame, fa: np.ndarray, fb: np.ndarray,
             dir_a: str, dir_b: str, since: str, selection: float = 0.10) -> dict:
    """逐日量 top-`selection` 选股集合的重合度（与 `_backtest_series` 同口径）。"""
    m = pd.DataFrame({"date": df["date"].values, "a": fa, "b": fb})
    m = m[m["date"].values >= since]
    n_days = 0
    jac, ov = [], []
    for _, g in m.groupby("date", sort=False):
        ga = g["a"].notna().values
        gb = g["b"].notna().values
        if ga.sum() < 50 or gb.sum() < 50:
            continue
        ra = g.loc[ga, "a"].rank(pct=True, method="first")
        rb = g.loc[gb, "b"].rank(pct=True, method="first")
        sa = set(ra.index[(ra >= 1.0 - selection).values if dir_a == "high"
                          else (ra <= selection).values])
        sb = set(rb.index[(rb >= 1.0 - selection).values if dir_b == "high"
                          else (rb <= selection).values])
        if not sa or not sb:
            continue
        n_days += 1
        jac.append(len(sa & sb) / len(sa | sb))
        ov.append(len(sa & sb) / len(sa))
    if not n_days:
        return {"n_days": 0}
    return {"n_days": n_days,
            "jaccard_mean": float(np.mean(jac)),
            "overlap_mean": float(np.mean(ov)),
            "identical_days": int(sum(1 for x in ov if x >= 0.999999)),
            "overlap_p10": float(np.percentile(ov, 10))}


def _f(x) -> str:
    return ("%.4f" % x) if isinstance(x, (int, float)) else str(x)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--horizons", default="5,10,20")
    ap.add_argument("--selection", type=float, default=0.10)
    a = ap.parse_args()

    from src.agent import factor_library as fl
    from src.agent.factor_backtester import FactorBacktester, DEFAULT_NEUTRALIZE

    threading.Thread(target=_watch, daemon=True).start()

    print("=== 前置 ===", flush=True)
    print("  len(FACTORS) = %d  独立假设数 = %d" % (len(fl.FACTORS), fl.independent_factor_count()),
          flush=True)
    print("  NON_INDEPENDENT_FACTORS = %r"
          % {k: v[0] for k, v in fl.NON_INDEPENDENT_FACTORS.items()}, flush=True)

    bt = FactorBacktester()
    t0 = time.time()
    data = bt._data()
    df = data["df"]
    print("\n[取数] df=%s  (%.0fs, RSS %.0f MB)" % (df.shape, time.time() - t0, _rss_mb()),
          flush=True)

    need = ["pb", "pb_bs", "ps_ttm", "pcf_ncf", "pe_ttm"]
    miss = [c for c in need if c not in df.columns]
    print("  ⛔ 缺列 = %r" % (miss or "无"), flush=True)
    if miss:
        _stop.set()
        return 2

    # ── ① 宽窗选股重合度: sp_ttm vs ps_ttm（⚠ 上次只量了 280 天）────────────
    print("\n=== ① 宽窗(%s 起) top-%.0f%% 选股重合度 ===" % (WIDE, a.selection * 100), flush=True)
    fv_sp = fl.compute_factor(df, "sp_ttm", None).to_numpy(dtype=float)
    fv_ps = fl.FACTORS["ps_ttm"]["compute"](df).to_numpy(dtype=float)
    r = _overlap(df, fv_sp, fv_ps, "high", "low", WIDE, a.selection)
    if r.get("n_days"):
        print("   sp_ttm(dir=high) vs ps_ttm(dir=low) 宽窗:")
        print("     重合度均值 = %.4f  p10 = %.4f  Jaccard = %.4f  完全相同日 = %d/%d"
              % (r["overlap_mean"], r["overlap_p10"], r["jaccard_mean"],
                 r["identical_days"], r["n_days"]), flush=True)
    else:
        print("   ⛔ 无有效交易日", flush=True)

    # ── ② 本体在宽窗上的回测（逐字复刻 backtest(), 只删 _increment_trial_count）──
    horizons = [int(x) for x in a.horizons.split(",") if x.strip()]
    print("\n=== ② 估值本体宽窗回测(selection=%.2f, neutralize=%s, since=%s) ==="
          % (a.selection, DEFAULT_NEUTRALIZE, WIDE), flush=True)
    summary = []
    for name, direction in TARGETS:
        fv = fl.compute_factor(df, name, None)
        cov = float(fv.notna().mean())
        print("\n  ── %s  dir=%s  非空率=%.4f" % (name, direction, cov), flush=True)
        for h in horizons:
            t1 = time.time()
            rr, raw, audit, contract = bt._backtest_series(
                df, fv, WIDE, direction, a.selection, h,
                entry_lag=1, neutralize=DEFAULT_NEUTRALIZE,
            )
            if len(rr) == 0:
                print("     h=%-3d ⛔ 无足够样本" % h, flush=True)
                summary.append({"factor": name, "h": h, "error": "无样本"})
                continue
            res = bt._finalize(rr, raw, {
                "factor": name, "params": {}, "direction": direction,
                "selection": a.selection, "horizon_days": h, "available_since": WIDE,
                "trial_index": None,        # ⛔ 不调 _increment_trial_count()
                "neutralize": DEFAULT_NEUTRALIZE,
            }, audit=audit, contract=contract)
            full = res.get("full") or {}
            te = res.get("test") or {}
            vd = res.get("verdict") or {}
            row = {"factor": name, "h": h,
                   "gross": te.get("excess_per_horizon"), "gross_t": te.get("excess_t"),
                   "net": te.get("excess_net_per_horizon"), "net_t": te.get("excess_net_t"),
                   "dsr": vd.get("dsr"), "verdict": vd.get("verdict"),
                   "coverage": full.get("coverage"), "n_days": full.get("n_days"),
                   "elapsed_s": round(time.time() - t1, 1)}
            summary.append(row)
            print("     h=%-3d 毛超额=%-11s 毛t=%-8s 净超额=%-11s 净t=%-8s DSR=%-8s 判决=%-5s (%.0fs)"
                  % (h, _f(row["gross"]), _f(row["gross_t"]), _f(row["net"]),
                     _f(row["net_t"]), _f(row["dsr"]), row["verdict"], row["elapsed_s"]),
                  flush=True)

    _stop.set()
    print("\n=== 汇总（本脚本即产生这些数的命令；⛔ 净t = excess_net_t）===")
    for row in summary:
        if "error" in row:
            print("  %-9s h=%-3s %s" % (row["factor"], row["h"], row["error"]))
            continue
        print("  %-9s h=%-3d 净t=%-9s DSR=%-8s %s"
              % (row["factor"], row["h"], _f(row["net_t"]), _f(row["dsr"]), row["verdict"]))
    print("  峰值 RSS = %.0f MB" % _peak["mb"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
