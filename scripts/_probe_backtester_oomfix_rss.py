"""峰值 RSS 探针：`_backtest_series` 的 2026-10-17 OOM 修复 —— 旧 vs 新，各自**独立进程**量。

★ 为什么要单独一个进程：同进程内先跑旧的再跑新的，峰值只增不减 ⇒ 量出来的是 max(旧,新)，
  判不了「新的更低」。⇒ 一次进程只跑一个变体，打印该进程的 RSS 峰值。

★ 为什么用真实库的**子集**：整表 `_data()` 本身就 ~5.9GB，再叠 `_backtest_series` 的整帧副本
  会把这台 16.8GB 的机器压进 swap。子集上「多了几份整帧拷贝」这件事是**同构**的
  （每一份都是 `n_rows × n_cols` 的连续 float/object 块），所以量的是**份数**，
  再按 `全表行数 / 子集行数` 线性外推到生产规模。⚠ 这是外推，⛔ 不是全表实测 —— 报告里必须这么说。

用法（3.11 才有 pandas）：
  P=/c/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe
  $P -X utf8 scripts/_probe_backtester_oomfix_rss.py new  --cut 002500
  $P -X utf8 scripts/_probe_backtester_oomfix_rss.py take --cut 002500   # 只回退 `_data()` 那次 take
  $P -X utf8 scripts/_probe_backtester_oomfix_rss.py mid  --cut 002500
  $P -X utf8 scripts/_probe_backtester_oomfix_rss.py old  --cut 002500
⚠ `--cut 999999` = **全表**（注入的是 `code < '999999'`，而加载行数与全表 COUNT(*) 相同）
rc: 0 = 跑通（峰值见 stdout）· 2 = 生成变体失败
"""
from __future__ import annotations

import importlib.util
import os
import sys
import threading
import time

import psutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
NEW_PATH = os.path.join(ROOT, "src", "agent", "factor_backtester.py")
TMP = os.path.join(ROOT, "logs", "tmp")

# 旧版 = 当前文件反向替换（与 _probe_backtester_oomfix_equiv.py 同一组，改一处必须两处一起改）
REVERTS = [
    ("def _data_contract(df: pd.DataFrame, since: str, fvals=None) -> dict:",
     "def _data_contract(df: pd.DataFrame, since: str) -> dict:"),
    ("    if fvals is None:\n"
     "        fvals = df[\"f\"].to_numpy(dtype=float, na_value=np.nan)\n"
     "    else:\n"
     "        fvals = np.asarray(fvals, dtype=float)\n"
     "        if len(fvals) != n:\n"
     "            raise ValueError(f\"_data_contract: fvals 长度 {len(fvals)} != df 行数 {n}\")\n",
     "    fvals = df[\"f\"].to_numpy(dtype=float, na_value=np.nan)\n"),
    ("        fvals = fv.to_numpy(dtype=float, na_value=np.nan)\n"
     "        contract = _data_contract(df, since, fvals=fvals)  # #3 数据契约预检(在 date>=since 过滤前, 才能查前视)\n",
     "        df = df.copy()\n"
     "        df[\"f\"] = fv.values\n"
     "        contract = _data_contract(df, since)  # #3 数据契约预检(在 date>=since 过滤前, 才能查前视)\n"),
    ("        FWD_COLS = (\"code\", \"date\", \"open\", \"close\", \"pre_close\", \"change_pct\",\n"
     "                    \"is_st\", \"amount\", \"total_mv\", \"industry\")\n"
     "        cols = [c for c in FWD_COLS if c in df.columns]\n"
     "        keep = (df[\"date\"] >= since).to_numpy()\n"
     "        df = df.loc[keep, cols]\n"
     "        df[\"f\"] = fvals[keep]\n",
     "        df = df[df[\"date\"] >= since].copy()\n"),
    ("        KEEP = [\"date\", \"f\", \"fwd_ret\", \"amount\", \"total_mv\", \"is_st\", \"industry\"]\n"
     "        df = df.loc[(df[\"fwd_ret\"].notna() & buyable).to_numpy(), KEEP]\n",
     "        df = df[df[\"fwd_ret\"].notna() & buyable].copy()\n"),
]


def _sub(src: str, a: str, b: str) -> str:
    c = src.count(a)
    if c != 1:
        print(f"[rc=2] 替换命中 {c} 次（必须 1 次）: {a[:60]!r}")
        sys.exit(2)
    return src.replace(a, b)


def main() -> int:
    which = sys.argv[1] if len(sys.argv) > 1 else "new"
    cut = sys.argv[3] if len(sys.argv) > 3 else "002500"
    assert sys.argv[2] == "--cut", "用法: <new|mid|old> --cut <CODE>"

    src = open(NEW_PATH, encoding="utf-8").read()
    if which == "take":
        # 2026-10-17 对照：`_data()` 里**保留**那次整帧 take（= `_drop_rows_after_delist` 修复前），
        # 其余（两处裁列 + 去 copy）全保留 ⇒ 单变量 = 「跳过 take」到底是赚还是亏。
        src = _sub(src, "        df = _drop_rows_after_delist(df)\n",
                   "        df = df[df[\"date\"] < df[\"delist\"]]\n")
    elif which == "old":
        for a, b in REVERTS:
            src = _sub(src, a, b)
    elif which == "mid":
        # 中间态：两处整帧 copy 已去掉，但**两处列裁剪都不要**（保留全部 58 列）
        # ⇒ 用来把「删 copy」与「裁列」的收益分开归因。
        # ⚠ 必须是「无 copy 也无裁列」这一种写法 —— 写成 `...].copy()` 就把 copy 又加回来了。
        src = _sub(src, REVERTS[3][0], "        df = df[df[\"date\"] >= since]\n")
        src = _sub(src, REVERTS[4][0], "        df = df[df[\"fwd_ret\"].notna() & buyable]\n")
    elif which != "new":
        print(f"[rc=2] 未知变体 {which!r}")
        return 2
    # 子集：两张**大表**都要切，否则 nom 的整表读会盖住差异
    src = _sub(src, '"FROM stock_daily_qfq WHERE close>0 ORDER BY code,date",',
               f'"FROM stock_daily_qfq WHERE close>0 AND code < \'{cut}\' ORDER BY code,date",')
    src = _sub(src, '"SELECT code, date, close AS close_nom FROM stock_daily"',
               f'"SELECT code, date, close AS close_nom FROM stock_daily WHERE code < \'{cut}\'"')

    os.makedirs(TMP, exist_ok=True)
    path = os.path.join(TMP, f"_rssprobe_{which}_fb.py")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(src)

    proc = psutil.Process()
    peak = [proc.memory_info().rss]
    stop = threading.Event()

    def _watch():
        while not stop.is_set():
            peak[0] = max(peak[0], proc.memory_info().rss)
            time.sleep(0.05)

    th = threading.Thread(target=_watch, daemon=True)
    th.start()

    spec = importlib.util.spec_from_file_location(f"fb_{which}", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"fb_{which}"] = mod
    spec.loader.exec_module(mod)

    import gc
    import numpy as np
    t0 = time.time()
    bt = mod.FactorBacktester()
    data = bt._data()
    df = data["df"]
    t_load = time.time() - t0
    peak_load = peak[0]
    stop.set()
    th.join(timeout=1)

    # ⚠ 关键：**分段**量。加载器自己峰值 ~5.5GB（与本修复无关），若只报整进程峰值，
    #   差值会被它淹掉（实测 old 5,696 / new 5,588 —— 只差 108MB，判不了任何事）。
    #   ⇒ 先把 baseline 定在 `_backtest_series` **调用前**，只量它自己涨了多少。
    del data
    gc.collect()
    fv = df.groupby("code", sort=False)["close"].pct_change(20)
    gc.collect()
    base = proc.memory_info().rss
    _peak = [base]
    _stop = threading.Event()

    def _watch2():
        while not _stop.is_set():
            _peak[0] = max(_peak[0], proc.memory_info().rss)
            time.sleep(0.02)

    th2 = threading.Thread(target=_watch2, daemon=True)
    th2.start()
    t1 = time.time()
    r, _raw, _audit, _contract = bt._backtest_series(
        df, fv, since="2020-01-01", direction="high", selection=0.10, h=5)
    t_bt = time.time() - t1
    peak[0] = max(peak[0], proc.memory_info().rss)
    _stop.set()

    mb = 1024 * 1024
    print(f"[{which}] 行数={len(df):,} 列数={df.shape[1]} · 加载 {t_load:.1f}s · "
          f"_backtest_series {t_bt:.1f}s · r={len(r)} 行")
    print(f"[{which}] 加载峰值 {peak_load/mb:,.0f}MB（与本修复无关）")
    print(f"[{which}] _backtest_series 前 RSS {base/mb:,.0f}MB ⇒ **段内峰值 {_peak[0]/mb:,.0f}MB "
          f"(+{(_peak[0]-base)/mb:,.0f}MB)**")
    print(f"[RSSJSON] {which} {len(df)} {base} {_peak[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
