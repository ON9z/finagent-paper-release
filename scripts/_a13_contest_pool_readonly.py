# -*- coding: utf-8 -*-
r"""A13 · 竞赛池 4 因子的**只读**回测 + 「是不是新假设」的选股重合度实测。

## ⛔ 为什么不跑 `bt.backtest()`

同 `_amihud_capacity_readonly.py`：`backtest()` 会 `_increment_trial_count()`
（`factor_backtester.py` 写 `<EXCLUDED_DATA_ROOT>\database\factor_trial_count.json`，**只增不减**）。
本脚本逐字复刻 `backtest()` 的调用序列，**只删掉 `_increment_trial_count()` 那一步** ⇒
与 `backtest()` 同口径、零写入（不写库、不写计数器、不写任何文件）。

## 本脚本回答两个问题

**① 是不是新假设？**（⭐ 这是本任务最该先答的问题）
`bm_ttm`=1/PB、`sp_ttm`=1/PS、`bm_lf`=净资产/市值，分别与库里已有的 `pb`/`ps_ttm` 同源。
而回测器按**横截面 rank** 选股（`_backtest_series`：`g["f"].rank(pct=True, method="first")`）
⇒ 单调变换**不改变排序**。本脚本直接量**逐日 top-10% 选股集合的重合度**——这是判据本身，
⛔ 不是靠「单调⇒必然相同」的推理（双源 pb 差 2.66%，所以「必然相同」并不成立，要量）。

**② 四个因子各自的实测回测结果**（写进 `FACTORS[].description`）。

用法:
    python -X utf8 scripts/_a13_contest_pool_readonly.py --horizons 5,10,20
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

NEW_FACTORS = ["bm_ttm", "sp_ttm", "bm_lf", "ev_ebit_lyr"]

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
    """逐日量 top-`selection` 选股集合的重合度。

    与 `_backtest_series` 的选股口径对齐：同日横截面、`rank(pct=True, method="first")`、
    high 取 `rk >= 1-selection`、low 取 `rk <= selection`；含 NaN 的行不进横截面。
    """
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--horizons", default="5,10,20")
    ap.add_argument("--selection", type=float, default=0.10)
    ap.add_argument("--skip-backtest", action="store_true",
                    help="只跑①选股重合度(便宜且不占内存峰值)")
    a = ap.parse_args()

    from src.agent import factor_library as fl
    from src.agent.factor_backtester import (FactorBacktester, DEFAULT_NEUTRALIZE)

    threading.Thread(target=_watch, daemon=True).start()

    print("=== 前置: 库内因子数 ===", flush=True)
    print("  len(FACTORS) = %d" % len(fl.FACTORS), flush=True)
    print("  缺方向登记 = %r" % fl.check_direction_complete(), flush=True)

    bt = FactorBacktester()
    t0 = time.time()
    data = bt._data()
    df = data["df"]
    print("\n[取数] df=%s  (%.0fs, RSS %.0f MB)"
          % (df.shape, time.time() - t0, _rss_mb()), flush=True)

    need = ["pb", "pb_bs", "ps_ttm", "total_mv",
            "ths_ebit_lyr", "ths_book_lf", "ths_total_debt_lyr", "ths_cash_lyr"]
    miss = [c for c in need if c not in df.columns]
    print("  ⛔ 缺列 = %r" % (miss or "无"), flush=True)
    if miss:
        print("  ⇒ 加载层没把新列带出来, 后续全无意义 ⇒ 中止", flush=True)
        _stop.set()
        return 2

    # ── ① 选股重合度: 新因子 vs 库里已有的同源因子 ─────────────────────────
    print("\n=== ① 逐日 top-%.0f%% 选股重合度(判「是不是新假设」) ===" % (a.selection * 100),
          flush=True)
    pairs = [
        ("bm_ttm", "high", "pb", "low", fl.FACTORS["pb"]["available_since"]),
        ("sp_ttm", "high", "ps_ttm", "low", fl.FACTORS["ps_ttm"]["available_since"]),
        # bm_lf 与 bm_ttm 是**同一个 PB 假设的两个口径**(LF=年报原值 / TTM=厂商口径)
        # ⇒ 这一对量的是「同假设跨口径的重合度」, ⛔ 不是「新旧因子」。
        ("bm_lf", "high", "bm_ttm", "high", fl.FACTORS["bm_lf"]["available_since"]),
    ]
    for nf, nd, of, od, since in pairs:
        fv_new = fl.compute_factor(df, nf, None).to_numpy(dtype=float)
        fv_old = fl.FACTORS[of]["compute"](df).to_numpy(dtype=float)
        r = _overlap(df, fv_new, fv_old, nd, od, since, a.selection)
        print("  %-12s (dir=%s)  vs  %-9s (dir=%s)  since=%s" % (nf, nd, of, od, since),
              flush=True)
        if r.get("n_days"):
            print("     重合度(交集/新因子选中数) 均值 = %.4f  p10 = %.4f"
                  % (r["overlap_mean"], r["overlap_p10"]), flush=True)
            print("     Jaccard 均值 = %.4f   完全相同的交易日 = %d/%d"
                  % (r["jaccard_mean"], r["identical_days"], r["n_days"]), flush=True)
        else:
            print("     ⛔ 无有效交易日", flush=True)

    if a.skip_backtest:
        _stop.set()
        print("\n(已跳过回测) 峰值 RSS = %.0f MB" % _peak["mb"])
        return 0

    # ── ② 四个新因子的回测(逐字复刻 backtest(), 只删 _increment_trial_count) ──
    horizons = [int(x) for x in a.horizons.split(",") if x.strip()]
    print("\n=== ② 四因子回测(selection=%.2f, neutralize=%s) ==="
          % (a.selection, DEFAULT_NEUTRALIZE), flush=True)
    print("   ⚠ 毛t = test_t(excess_t) / 净t = excess_net_t —— 两个不同的量, ⛔ 别混比",
          flush=True)
    summary = []
    for name in NEW_FACTORS:
        since = fl.FACTORS[name]["available_since"]
        direction = fl.factor_direction(name)
        fv = fl.compute_factor(df, name, None)
        cov = float(fv.notna().mean())
        print("\n  ── %s  dir=%s since=%s  非空率=%.4f" % (name, direction, since, cov),
              flush=True)
        for h in horizons:
            t1 = time.time()
            r, raw, audit, contract = bt._backtest_series(
                df, fv, since, direction, a.selection, h,
                entry_lag=1, neutralize=DEFAULT_NEUTRALIZE,
            )
            if len(r) == 0:
                print("     h=%-3d ⛔ 无足够样本" % h, flush=True)
                summary.append({"factor": name, "h": h, "error": "无样本"})
                continue
            res = bt._finalize(r, raw, {
                "factor": name, "params": {}, "direction": direction,
                "selection": a.selection, "horizon_days": h, "available_since": since,
                "trial_index": None,        # ⛔ 不调 _increment_trial_count()
                "neutralize": DEFAULT_NEUTRALIZE,
            }, audit=audit, contract=contract)
            full = res.get("full") or {}
            te = res.get("test") or {}
            vd = res.get("verdict") or {}
            row = {
                "factor": name, "h": h,
                "gross": te.get("excess_per_horizon"), "gross_t": te.get("excess_t"),
                "net": te.get("excess_net_per_horizon"), "net_t": te.get("excess_net_t"),
                "dsr": vd.get("dsr"), "verdict": vd.get("verdict"),
                "failed_gates": vd.get("failed_gates"),
                "coverage": full.get("coverage"),
                "n_days": full.get("n_days"),
                "elapsed_s": round(time.time() - t1, 1),
            }
            summary.append(row)
            print("     h=%-3d 毛超额=%-11s 毛t=%-8s 净超额=%-11s 净t=%-8s DSR=%-8s 判决=%-5s "
                  "(%.0fs)"
                  % (h, _f(row["gross"]), _f(row["gross_t"]), _f(row["net"]),
                     _f(row["net_t"]), _f(row["dsr"]), row["verdict"], row["elapsed_s"]),
                  flush=True)
            fg = row["failed_gates"]
            if fg:
                print("           失败闸门: %s" % (fg if isinstance(fg, str) else " · ".join(fg)),
                      flush=True)

    _stop.set()
    print("\n=== 汇总(⛔ 数字口径见各行; 本脚本即产生它们的命令) ===")
    for row in summary:
        if "error" in row:
            print("  %-12s h=%-3s %s" % (row["factor"], row["h"], row["error"]))
            continue
        print("  %-12s h=%-3d 净t=%-8s DSR=%-8s %s"
              % (row["factor"], row["h"], _f(row["net_t"]), _f(row["dsr"]), row["verdict"]))
    print("  峰值 RSS = %.0f MB" % _peak["mb"])
    return 0


def _f(x) -> str:
    return ("%.4f" % x) if isinstance(x, (int, float)) else str(x)


if __name__ == "__main__":
    sys.exit(main())
