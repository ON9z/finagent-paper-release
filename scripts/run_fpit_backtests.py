# -*- coding: utf-8 -*-
r"""`finance_pit` 十三因子的首次回测（2026-10-31）。

## 为什么单独一个脚本
`scripts/run_researched_factors.py` 的 `CANDIDATES` 是 09-12 那批 11 个**量价/存量**因子，
13 个 `fpit_*` 不在其中（它们走 `factor_library.FACTORS`）。本脚本**复用它的形状**
（一个 `FactorBacktester` · 一次 `_data()` · 串行 `backtest_generated`），
⛔ 不复制任何 compute 实现 —— 全部经 `factor_library.compute_factor(df, name)`。

## 方向从哪来（⛔ 不许现场挑）
逐因子取自 `factor_library.FACTORS[name]["description"]` 里自己写的方向，
逐字依据见预注册件 `logs/tmp/_fpit_prereg_20261031.md` §1（写于本次跑之前）。
**本文件里的 `DIRECTIONS` 表是那张表的落地**；跑过之后不许改。

## 内存（被 2026-10-31 04:00 的实测钉死，见 docs/audit-20261031/A71-memory-measurement-20261031.md）
- `_data()` 峰值 ≥ 8.51 GB（3 列版）+ 本次 10 个新列 ≈ +0.92 GB（**缩放推算**）⇒ 预计 ≥ 9.4 GB。
- 本机 16.84 GB 总量。⇒ **必须一个进程、串行**；⛔ 不要并发。
- 进程内守护线程每 2 s 记 avail / 自身 RSS；`avail < FLOOR_GB` ⇒ `os._exit(9)`。
- ⚠ 用 `os._exit` 而不是 `sys.exit`：pandas 在做大块分配时异常可能被吞（本仓既有教训）。
- **每个因子跑完立刻 append 一行 JSON** ⇒ 中途被杀仍保留已完成部分。

跑法（必须 3.11：psutil 只在 3.11 装了）：
  Python311\python.exe -X utf8 -m scripts.run_fpit_backtests [--only NAME] [--selection 0.10]
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import psutil  # noqa: E402

from src.agent.factor_backtester import DEFAULT_NEUTRALIZE, FactorBacktester  # noqa: E402
from src.agent import factor_library as fl  # noqa: E402

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
OUT = "logs/tmp/_fpit_bt_results_20261031.jsonl"
STATUS = "logs/tmp/_fpit_bt_status_20261031.json"
FLOOR_GB = 0.6       # 2026-10-31 04:23 实测：地板 2.0 两次把 `_data()` 杀在 rss≈7.53GB（同一位置）
                     # ⇒ 约束来自地板本身 ⇒ 放到底（04:00 那次到 avail=0.62 也没崩）
RSS_CAP_GB = 10.5    # ⛔ 硬上限：本机 16.84GB / 非本进程占 ~7.5GB ⇒ 再高就是重度换页
POLL_S = 1.0

# ⚠ 预注册表（见 logs/tmp/_fpit_prereg_20261031.md §1）—— 跑过之后不许改。
DIRECTIONS: dict[str, str] = {
    "fpit_sq_rev_yoy":     "high",
    "fpit_sq_np_yoy":      "high",
    "fpit_sale_exp_ratio": "low",
    "fpit_fin_exp_ratio":  "low",
    "fpit_inv_income_dep": "low",
    "fpit_nonop_dep":      "low",
    "fpit_cash_ratio":     "high",
    "fpit_wc_ratio":       "high",
    "fpit_ap_days":        "high",
    "fpit_intang_ratio":   "low",
    "fpit_icf_ratio":      "low",
    "fpit_ncf_ratio":      "low",
    "fpit_sue":            "high",
}

_state = {"stage": "pre", "peak_rss": 0.0, "min_avail": 99.0, "aborted": False, "factor": None}


def _gb(n: int) -> float:
    return n / 1e9


def _rss() -> float:
    return _gb(psutil.Process().memory_info().rss)


def _write_status(**extra) -> None:
    try:
        d = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"),
             "stage": _state["stage"], "factor": _state["factor"],
             "peak_rss_GB": round(_state["peak_rss"], 3),
             "min_avail_GB": round(_state["min_avail"], 3),
             "aborted": _state["aborted"]}
        d.update(extra)
        with open(STATUS, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except Exception:
        pass


def _watch() -> None:
    while not _state["aborted"]:
        av = _gb(psutil.virtual_memory().available)
        _state["min_avail"] = min(_state["min_avail"], av)
        _state["peak_rss"] = max(_state["peak_rss"], _rss())
        _write_status()
        r = _rss()
        if r > RSS_CAP_GB:
            _state["aborted"] = True
            print("[CAP] rss=%.2f > %.1f at stage=%s factor=%s avail=%.2f -> os._exit(8)"
                  % (r, RSS_CAP_GB, _state["stage"], _state["factor"], av), flush=True)
            _write_status(fatal="rss_cap")
            os._exit(8)
        if av < FLOOR_GB:
            _state["aborted"] = True
            print("[FLOOR] avail=%.2f < %.1f at stage=%s factor=%s rss=%.2f -> os._exit(9)"
                  % (av, FLOOR_GB, _state["stage"], _state["factor"], r), flush=True)
            _write_status(fatal="floor")
            os._exit(9)
        time.sleep(POLL_S)


def _dig(res: dict, *path, default=None):
    cur = res
    for p in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(p)
    return default if cur is None else cur


def main() -> int:
    ap = argparse.ArgumentParser(description="finance_pit 十三因子首次回测")
    ap.add_argument("--only", default=None, help="只跑单个因子（名字）")
    ap.add_argument("--selection", type=float, default=0.10)
    ap.add_argument("--db", default=DB)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--ex-fin", action="store_true",
                    help="剔除金融（industry_sw_l1 ∈ {银行,非银金融} 的当日因子值置 NaN）。"
                         "⚠ 缺省关 ⇒ 第一轮可原样复现；预注册见 logs/tmp/_fpit_prereg_exfin_20261031.md")
    args = ap.parse_args()

    names = list(DIRECTIONS)
    if args.only:
        if args.only not in DIRECTIONS:
            print(f"[fpit_bt] 未知因子名: {args.only}", flush=True)
            return 2
        names = [args.only]

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    threading.Thread(target=_watch, daemon=True).start()

    _state["stage"] = "build_bt"
    print(f"[fpit_bt] 开始 {time.strftime('%Y-%m-%d %H:%M:%S')} n={len(names)} "
          f"selection={args.selection} neutralize={DEFAULT_NEUTRALIZE}", flush=True)

    # ⚠ `pit_columns=()` ⇒ 建面板时**不 join** 那 13 列。
    #   2026-10-31 04:16 实测：带着 13 列在 `_load_qfq` 内部 join，面板建到 rss=7.55GB 仍未返回，
    #   被 2.0GB 水位线杀（`logs/tmp/_fpit_bt_status_20261031.json`）。改到面板建好后再加。
    bt = FactorBacktester(args.db, pit_columns=())
    _state["stage"] = "_data"
    t0 = time.time()
    df = bt._data()["df"]
    load_s = time.time() - t0
    # ⚠ 反空洞：这一行没打出来 ⇒ 本批没有量到以为在量的东西（预注册 §5）
    print(f"[panel] df shape={df.shape} load={load_s:.1f}s rss={_rss():.2f}GB "
          f"peak={_state['peak_rss']:.2f}GB avail={_gb(psutil.virtual_memory().available):.2f}GB",
          flush=True)
    _write_status(panel_shape=list(df.shape), load_s=round(load_s, 1))

    _state["stage"] = "attach_pit"
    t1 = time.time()
    df = bt.attach_pit("all")
    attach_s = time.time() - t1
    print(f"[pit]   13 列已接上 shape={df.shape} attach={attach_s:.1f}s rss={_rss():.2f}GB "
          f"peak={_state['peak_rss']:.2f}GB avail={_gb(psutil.virtual_memory().available):.2f}GB",
          flush=True)
    _write_status(panel_shape=list(df.shape), load_s=round(load_s, 1),
                  attach_s=round(attach_s, 1))

    if args.ex_fin and "industry" not in df.columns:
        print("⛔ [fpit_bt] --ex-fin 需要面板里的 `industry` 列，而它不在 ⇒ 拒绝跑（⛔ 不静默退化成不剔）",
              flush=True)
        _write_status(fatal="no_industry_column")
        return 5

    miss = [n for n in names if fl.FACTORS[n]["inputs"][0] not in df.columns]
    if miss:
        print(f"⛔ [fpit_bt] 面板里没有这些列 ⇒ 该因子无法计算: {miss}", flush=True)
        _write_status(fatal="missing_columns", missing=miss)
        return 3

    for n in names:
        col = fl.FACTORS[n]["inputs"][0]
        cov = float(df[col].notna().mean())
        print(f"\n[cover] {n}: 非空 {cov*100:.2f}%  "
              f"since={fl.FACTORS[n]['available_since']} dir={DIRECTIONS[n]}", flush=True)

    results = []
    for n in names:
        _state["stage"] = "backtest"
        _state["factor"] = n
        rec = {"factor": n, "direction": DIRECTIONS[n],
               "since": fl.FACTORS[n]["available_since"], "selection": args.selection,
               "neutralize": DEFAULT_NEUTRALIZE, "ex_fin": bool(args.ex_fin)}
        try:
            fv = fl.compute_factor(df, n)
            if args.ex_fin:
                # 剔除金融：逐日横截面在 `_backtest_series` 里 `g = g[g["f"].notna()]`（:1653）自然掉出。
                fi = np.isin(df["industry"].to_numpy(dtype=object), ("银行", "非银金融"))
                rec["ex_fin_masked_rows"] = int(fi.sum())
                rec["ex_fin_masked_frac"] = round(float(fi.mean()), 4)
                fv = fv.mask(pd.Series(fi, index=fv.index))
            res = bt.backtest_generated(fv, n, rec["since"],
                                        direction=DIRECTIONS[n], selection=args.selection)
            v = _dig(res, "verdict", "verdict")
            rec.update({
                "verdict": v,
                "failed_gates": _dig(res, "verdict", "failed_gates"),
                "test_t": _dig(res, "test", "excess_t"),
                "net": _dig(res, "test", "excess_net_per_horizon"),
                "p": _dig(res, "test", "p_value"),
                "coverage": _dig(res, "full", "coverage"),
                "res_keys": sorted(map(str, res.keys())),
                "verdict_keys": sorted(map(str, (res.get("verdict") or {}).keys())),
                "early_return_error": res.get("error"),   # ⚠ 「无足够样本」不是「未通过」
            })
            print(f"  [{n:22s} dir={DIRECTIONS[n]:4s} since={rec['since']}] "
                  f"verdict={v} t={rec['test_t']} net={rec['net']} cov={rec['coverage']} "
                  f"fail={rec['failed_gates']}", flush=True)
            del fv
        except Exception as e:  # ⛔ 吞异常会把「没跑」写成像「跑过」
            rec.update({"verdict": "ERROR", "error": f"{type(e).__name__}: {e}"[:300]})
            print(f"  [{n:22s}] ERROR: {rec['error']}", flush=True)
        results.append(rec)
        with open(args.out, "a", encoding="utf-8") as f:     # 跑完一个立刻落盘
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
            f.flush()
            os.fsync(f.fileno())
        gc.collect()
        _write_status(done=[r["factor"] for r in results])

    _state["stage"] = "done"
    _state["factor"] = None
    n_ok = sum(1 for r in results if r.get("verdict") not in (None, "ERROR"))
    print(f"\n[fpit_bt] 完成 {time.strftime('%Y-%m-%d %H:%M:%S')} "
          f"{n_ok}/{len(results)} 有 verdict · peak_rss={_state['peak_rss']:.2f}GB "
          f"min_avail={_state['min_avail']:.2f}GB · out={args.out}", flush=True)
    _write_status(fatal=None, n_ok=n_ok, n_total=len(results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
