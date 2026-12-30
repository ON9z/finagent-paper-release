"""分段 RSS 探针：`_backtest_series` 里**哪一步**吃掉内存（准则 01「先量再改」）。

★ 背景：2026-10-17 去掉两处整帧 copy 后，3,587,553 行子集上段内增量仍是 **2,660MB**
  （而该子集的帧本体只有 2,012MB ⇒ 峰值 ≈ 1.32 帧）。按行数线性外推到 11,243,303 行，
  整进程峰值 ≈ 14.6GB，而本机**物理内存只有 15.7GB** ⇒ 修复**可能仍不够**。
  ⛔ 在动手改 merge 之前，先量清 2,660MB 的**分布** —— 否则是在猜。

★ 怎么量：一次性加载真实库子集，然后**逐步**重放 `_backtest_series` 序言里的每个操作，
  每步之后 `gc.collect()` 记 RSS，并同时开一个 10ms 采样线程记**步内峰值**
  （步内峰值与步后 RSS 的差 = 该步的**瞬时**分配）。

★ 口径警告：RSS 在 CPython 里**不必然归还 OS**（大块 malloc 走 mmap 会还，arena 不会）。
  ⇒ 步后的 RSS 可能**只涨不跌**，看起来像「泄漏」。本探针因此**同时**报
  `tracemalloc` 的 Python 侧当前峰值 —— 两个数分开读，⛔ 别把 RSS 不降当成对象还在。

用法（3.11 才有 pandas）：
  P=/c/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe
  $P -X utf8 scripts/_probe_backtester_steps.py --cut 002999
rc: 0 = 跑通 · 2 = 注入失败
"""
from __future__ import annotations

import gc
import importlib.util
import os
import sys
import threading
import time
import tracemalloc

import numpy as np
import psutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
NEW_PATH = os.path.join(ROOT, "src", "agent", "factor_backtester.py")
TMP = os.path.join(ROOT, "logs", "tmp")
MB = 1024 * 1024


def _sub(src: str, a: str, b: str) -> str:
    n = src.count(a)
    if n != 1:
        print(f"[rc=2] 替换命中 {n} 次（必须 1 次）: {a[:70]!r}")
        sys.exit(2)
    return src.replace(a, b)


def main() -> int:
    cut = sys.argv[sys.argv.index("--cut") + 1] if "--cut" in sys.argv else "002999"
    src = open(NEW_PATH, encoding="utf-8").read()
    src = _sub(src, '"FROM stock_daily_qfq WHERE close>0 ORDER BY code,date",',
               f'"FROM stock_daily_qfq WHERE close>0 AND code < \'{cut}\' ORDER BY code,date",')
    src = _sub(src, '"SELECT code, date, close AS close_nom FROM stock_daily"',
               f'"SELECT code, date, close AS close_nom FROM stock_daily WHERE code < \'{cut}\'"')
    os.makedirs(TMP, exist_ok=True)
    path = os.path.join(TMP, "_stepsprobe_fb.py")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(src)

    spec = importlib.util.spec_from_file_location("fb_steps", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["fb_steps"] = mod
    spec.loader.exec_module(mod)

    proc = psutil.Process()
    t0 = time.time()
    bt = mod.FactorBacktester()
    data = bt._data()
    df0 = data["df"]
    print(f"加载 {time.time()-t0:.1f}s · 行数 {len(df0):,} · 列 {df0.shape[1]} · RSS {proc.memory_info().rss/MB:,.0f}MB")
    # 加载器自己持有的其它对象（money_flow / valuation 等）在 _backtest_series 里**也存在**
    # ⇒ 不删。生产上它们就在那儿，删掉量出来的余量是假的。
    fv = df0.groupby("code", sort=False)["close"].pct_change(20)
    gc.collect()
    print(f"预置 fv 后 RSS {proc.memory_info().rss/MB:,.0f}MB（= 本探针的起点）")

    cur = [proc.memory_info().rss]
    peak = [cur[0]]
    stop = threading.Event()

    def _watch():
        while not stop.is_set():
            r = proc.memory_info().rss
            cur[0] = r
            if r > peak[0]:
                peak[0] = r
            time.sleep(0.01)

    th = threading.Thread(target=_watch, daemon=True)
    th.start()

    tracemalloc.start()
    base = peak[0]
    since = "2020-01-01"
    steps = []

    def mark(label: str):
        gc.collect()
        after = proc.memory_info().rss
        tm_cur, tm_peak = tracemalloc.get_traced_memory()
        steps.append((label, after, peak[0], tm_cur, tm_peak))
        print(f"  {label:<34} 步后 {after/MB:8,.0f}MB · 步内峰值 {peak[0]/MB:8,.0f}MB "
              f"(步增 {(peak[0]-base)/MB:+7,.0f}MB) · tracemalloc 当前 {tm_cur/MB:7,.0f}MB 峰值 {tm_peak/MB:7,.0f}MB")
        tracemalloc.reset_peak()
        peak[0] = max(after, 0)

    # ── 完全按 _backtest_series 的序言重放 ────────────────────────────────
    fvals = fv.to_numpy(dtype=float, na_value=np.nan)
    mark("① fvals = fv.to_numpy")

    keep = (df0["date"] >= since).to_numpy()
    mark("② keep 掩码")

    # ⚠ 与生产实现同步：行过滤 + 列裁剪①一次做完（FWD_COLS 必须与 `_backtest_series` 一致）
    FWD_COLS = ("code", "date", "open", "close", "pre_close", "change_pct",
                "is_st", "amount", "total_mv", "industry")
    cols = [c for c in FWD_COLS if c in df0.columns]
    df = df0.loc[keep, cols]
    mark(f"③ df.loc[keep, cols]  (选中 {int(keep.sum()):,} 行 · {df.shape[1]} 列)")

    df["f"] = fvals[keep]
    mark("④ df['f'] = fvals[keep]")

    df = mod._add_calendar_aligned_forward(df, 5, 1, inplace=True)
    mark("⑤ _add_calendar_aligned_forward(inplace)")

    df["fwd_close"] = mod._sellable_exit_close(df, 5)
    mark("⑥ _sellable_exit_close")

    df["fwd_ret"] = df["fwd_close"] / df["entry_open"] - 1.0
    mark("⑦ fwd_ret 计算")

    lim = mod._limit_pct_by_code(df)
    lim_frac = (lim - 0.3) / 100.0
    buyable = df["entry_gap"].notna() & (df["entry_gap"] < lim_frac)
    mark("⑧ limit/buyable")

    # ⑨ 与生产实现保持一致：行过滤 + 列裁剪一次做完（KEEP 必须与 `_backtest_series` 同步）
    KEEP = ["date", "f", "fwd_ret", "amount", "total_mv", "is_st", "industry"]
    df = df.loc[(df["fwd_ret"].notna() & buyable).to_numpy(), KEEP]
    mark(f"⑨ 最终 mask+列裁剪 (剩 {len(df):,} 行 × {df.shape[1]} 列)")

    stop.set()
    th.join(timeout=1)
    tracemalloc.stop()

    print(f"\n★ 起点 {base/MB:,.0f}MB ⇒ 全程峰值 {max(s[2] for s in steps)/MB:,.0f}MB "
          f"(+{(max(s[2] for s in steps)-base)/MB:,.0f}MB)")
    # 找出「步内峰值 - 上一步后」最大的那一步 = 瞬时分配最大的一步
    prev = base
    for label, after, pk, tmc, tmp_ in steps:
        print(f"   {label:<34} 瞬时 +{(pk-prev)/MB:7,.0f}MB · 净 {(after-prev)/MB:+7,.0f}MB")
        prev = after
    return 0


if __name__ == "__main__":
    sys.exit(main())
