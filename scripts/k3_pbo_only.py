# -*- coding: utf-8 -*-
"""`K3` 只取 **PBO**（⚠ 跳过 `vs_best_single` 那 13 次单因子回测）。

## ⭐ 为什么能这么省
`backtest_composite` 里最贵的两件事：
  ① **对每个分量各跑一次单因子回测**（本笔 13 个）→ 只为算 `vs_best_single`（**增量**）；
  ② 组合自己的那条回测 → 而 **PBO 是在 ② 的序列上、由 `_finalize` 算的**。
⭐ 而**增量我已经有了**（`docs/k3-static-arm-20260928.json`：`increment = 0.0584`）
⇒ ⭐ **所以本脚本只做 ②**，⛔ **跳过 ①** ⇒ **省掉 13 次全面板拷贝** ✓

## ⚠ 它与 `backtest_composite` 的关系
⛔ 不是「另一套算法」：⭐ **调的是同一批下层函数**
（`fl.compute_composite` → `bt._backtest_series` → `bt._finalize`），
⚠ 而 `_finalize` 里就含 **`pbo_single`（PBO/CPCV 变体）**（其 docstring 逐字
「V3 Module 1: CPCV 单策略过拟合概率（PBO 变体）…用净超额序列…见 docs/v3-math-physics-intervention.md」）✓

⚠ 判据出处：`K3` 的判据格逐字「**有增量则进组合层；且必须过我们现有 PBO/置换闸**」✓
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

sys.path.insert(0, r"C:/Users/<USER>\finagent")

import numpy as np                                              # noqa: E402
import pandas as pd                                             # noqa: E402

from src.agent import factor_library as fl                      # noqa: E402
from src.agent.rolling_selection import select_top_n, trailing_ic  # noqa: E402

WINDOW, N_PICK, HORIZON = 250, 13, 5
# ⚠⚠ 2026-09-28 加：**候选里先剔掉「可用起点太晚」的因子** ——
#   ⭐ 实测：上次那 13 个分量里 **12 个是 `2016-01-04`**（`roa` 是 `2016-04-30`），
#   ⛔ **只有 `ps_ttm` 是 `2025-08-01`** ⇒ ⭐ **它一个就把整条组合的可回测区间压成 ~1 年**
#   ⇒ 于是 `n_dates = 7`、`coverage = 0.84%`、**PBO 算不出来** ✓
# ⭐ 这是【可用性】约束（⚠ 能不能测），⛔ **不是挑结果**（⚠ 我不看它收益好坏）✓
# ⚠⚠ 2026-10-09（A11 订正 `AVAILABLE_SINCE['valuation_baostock']` = 2016-01-04）：
#   ⭐ 上面那句「只有 `ps_ttm` 是 `2025-08-01`」**已不成立** ⇒ `ps_ttm` 现在 `> MIN_SINCE` 为假
#   ⇒ **它不再被本过滤器剔除、会进入候选集**（⚠ 这是本次订正的**下游行为变化**，只读记录）
#   ⭐ 而 `MIN_SINCE` 这道过滤器**仍有必要**：晚起点的因子还有 `ths_annual`(2021-09-30) 等 ✓
MIN_SINCE = "2020-01-01"
PRIOR = pathlib.Path(r"C:/Users/<USER>\finagent\docs\k3-static-arm-20260928.json")
OUT = pathlib.Path(r"C:/Users/<USER>\finagent\logs\tmp\_k3_pbo.json")


def log(m: str) -> None:
    print("[%s] %s" % (time.strftime("%H:%M:%S"), m), flush=True)


def _shrink(o, d=0):
    if d > 4:
        return "<深>"
    if isinstance(o, dict):
        return {k: _shrink(v, d + 1) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return "<list len=%d>" % len(o) if len(o) > 40 else [_shrink(x, d + 1) for x in o]
    try:
        if isinstance(o, pd.DataFrame):
            return "<DataFrame shape=%s>" % (o.shape,)
        if isinstance(o, pd.Series):
            return "<Series len=%d>" % len(o)
    except Exception:
        pass
    if isinstance(o, np.ndarray):
        return "<ndarray shape=%s>" % (o.shape,)
    if isinstance(o, float) and (o != o):
        return None
    return o if isinstance(o, (str, int, float, bool, type(None))) else str(o)[:200]


def main() -> int:
    # ⭐ 照抄上一次的窗口与选法（⚠ 同数据同窗口同闸 —— 参锚点里那条「两条臂必须同数据」）
    prior = json.loads(PRIOR.read_text(encoding="utf-8"))
    beg, end = prior["window"]
    log("沿用上一次的窗 %s ~ %s（⚠ 同数据同窗口）" % (beg, end))

    from src.agent.factor_backtester import FactorBacktester, _add_calendar_aligned_forward
    bt = FactorBacktester()
    d = bt._data()
    # ⚠⚠ 必须留一份【原始面板】：`_backtest_series` 内部**自己会**调
    #   `_add_calendar_aligned_forward`（`:1319`）⇒ ⚠ 若把已经对齐过的 `dh` 传进去，
    #   第二次 `merge` 遇到重名列 ⇒ pandas 加后缀 `entry_open_x/_y`
    #   ⇒ ⛔ `KeyError: 'entry_open'`（⭐ 本脚本第一版就这么炸的）✓
    df_raw = d["df"]
    dh = _add_calendar_aligned_forward(df_raw, HORIZON, entry_lag=1)
    dh = dh.copy()
    dh["fwd_ret"] = dh["fwd_close"] / dh["entry_open"] - 1.0
    log("面板 + 前向收益就绪：%d 行（⚠ dh 只用于算窗内 IC；回测走 df_raw）" % len(dh))
    import gc
    gc.collect()

    win = dh[(dh["date"] >= beg) & (dh["date"] <= end)]
    ics = {}
    for nm in [n for n in fl.FACTORS]:
        try:
            fv = fl.compute_factor(dh, nm)
        except Exception:
            continue
        try:
            ics[nm] = trailing_ic(fv.loc[win.index], win["fwd_ret"])
        finally:
            del fv
    finite = {k: v for k, v in ics.items() if isinstance(v, float) and np.isfinite(v)}
    # ⭐ 先按【可用起点】过滤（⚠ 见 MIN_SINCE 的说明；⛔ 不看收益）
    dropped = {}
    for k in list(finite):
        try:
            s = fl.composite_available_since([{"factor": k, "params": {}}])
        except Exception:
            s = ""
        # ⚠⚠ 方向：`available_since` 是【起点】⇒ **晚起点才是问题** ⇒ 条件是 `>`。
        #   ⭐ 我第一版写成了 `<` ⇒ ⛔ 会把 12 个好因子剔掉、只留短史那个 —— **正好相反** ✓
        if s and s > MIN_SINCE:
            dropped[k] = s
            del finite[k]
    log("⚠ 因【可用起点晚于 %s】而剔掉的候选：%s（⚠ 参 MIN_SINCE 的说明）"
        % (MIN_SINCE, dropped or "无"))
    h = select_top_n(finite, n=N_PICK)
    log("择优：%d 分量（⚠ 与上次可能不同 —— 上次挑了短史因子）" % len(h["components"]))
    log("  组合的 available_since = %s"
        % fl.composite_available_since([{"factor": c["factor"], "params": {}}
                                        for c in h["components"]]))

    # ⭐ 只跑【组合自己】那条，⛔ 不跑 13 次单因子
    since = fl.composite_available_since(h["components"])
    fv = fl.compute_composite(dh, h["components"], h["weights"], nan_zero=False)
    log("compute_composite 完成 ⇒ since=%s" % since)
    r, raw, audit, contract = bt._backtest_series(df_raw, fv, since, h["direction"],
                                                  h["selection"], h["horizon_days"])
    log("_backtest_series 完成：%d 行（⚠ 没跑单因子 ⇒ 这是省下来的那 13 次）" % len(r))
    res = bt._finalize(r, raw, {
        "factor": "composite", "components": h["components"], "weights": h["weights"],
        "direction": h["direction"], "selection": h["selection"],
        "horizon_days": h["horizon_days"], "available_since": since,
        "n_components": sum(1 for w in h["weights"] if w != 0),
    }, audit, contract)

    keys = sorted(res.keys())
    log("返回键：%s" % keys)
    for k in ("pbo", "overfit", "verdict", "regime_stability", "test"):
        if k in res:
            log("  %s = %s" % (k, json.dumps(_shrink(res[k]), ensure_ascii=False)[:260]))
    OUT.write_text(json.dumps(
        {"window": [beg, end], "n_pick": N_PICK, "horizon": HORIZON,
         "weights": h["weights"], "components": [c["factor"] for c in h["components"]],
         "prior_increment": prior["result"]["vs_best_single"]["increment"],
         "result_keys": keys, "result_full": _shrink(res)},
        ensure_ascii=False, indent=2), encoding="utf-8")
    log("✅ 落盘 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
