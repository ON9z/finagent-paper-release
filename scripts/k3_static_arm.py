# -*- coding: utf-8 -*-
"""`K3` ⑤ 的**静态第一步**：把「滚动择优在最后一个窗的输出」当一条组合，跑一次，看增量。

## ⭐ 它是什么 / ⛔ 不是什么（⚠ 写死在文件头，免得事后被读成别的）
- ✅ 它是：**一次静态对照** —— 用**最后一个滚动窗**的 IC 选出 N 个因子，
  然后**用仓里现成的 `backtest_composite` 跑全程**，拿它的 `vs_best_single` 当第一手增量数。
- ⛔ 它**不是**：`K3` 的完整检验。⭐ 「滚动」（⚠ 每个窗各换一套权重）需要**时变合成器**，
  而 `compute_composite` 的 `weights` 是**静态 `list[int]`** ⇒ ⚠ 现有件表达不了 ✓
  ⇒ ⭐ 本脚本**只回答**：「**这个选法**（按窗内 |IC| 挑、票=符号）**值不值得继续做**」✓

⚠ 判据出处：`backtest_composite` 自己的 docstring 逐字
「额外输出 `vs_best_single`：组合 test 超额 - 最强单分量 test 超额（**增量**），**增量不显著 = 组合无意义**」✓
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

WINDOW = 250        # ⭐ 源文「滚动 1 年」≈ 250 交易日
N_PICK = 13         # ⚠ 源文的结论；⚠ 源文自陈「N 网格 3~19 本身是多重检验」⇒ 本笔只测一个 N
HORIZON = 5         # ⚠ 契约要求 >= MIN_HORIZON(3)
OUT = pathlib.Path(r"C:/Users/<USER>\finagent\logs\tmp\_k3_static_arm.json")


def log(msg: str) -> None:
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def main() -> int:
    log("开始（⚠ 载入约 320s，请耐心）")
    from src.agent.factor_backtester import FactorBacktester, _add_calendar_aligned_forward
    bt = FactorBacktester()
    d = bt._data()
    df = d["df"]
    log("面板载入完成：shape=%s · date %s ~ %s" % (df.shape, df["date"].min(), df["date"].max()))

    # ── ① 前向收益（⚠ 复用仓里的对齐函数，⛔ 不自造）──
    dh = _add_calendar_aligned_forward(df, HORIZON, entry_lag=1)
    dh = dh.copy()
    dh["fwd_ret"] = dh["fwd_close"] / dh["entry_open"] - 1.0
    log("前向收益算完：非空 %d / %d" % (int(dh["fwd_ret"].notna().sum()), len(dh)))
    # ⚠⚠ 2026-09-28 修（第一次 OOM 的【我这一半】）：原版在这里留着 `df` 不放，
    #   而 `dh` 已是它的全量副本 ⇒ ⭐ 白占一份 ~5.2 GB。⚠ 后面只用到 `dh` ⇒ 立刻释放 ✓
    del df
    import gc
    gc.collect()
    log("已释放 df（⚠ 后面只用 dh）")

    # ── ② 因子名（⚠ ⛔ 不再 materialize 全部 48 个）──
    # ⚠⚠ 第一版用 `fl.compute_all_factors(df)` ⇒ 造了 (11191176, 48) float64 = **4.3 GB**
    #   ⇒ ⭐ 那是我这一半的主因 ⇒ 改成**逐因子算、算完即弃** ✓
    names = [n for n in fl.FACTORS]
    log("待算因子 %d 个（⚠ 逐个算、算完即弃）" % len(names))

    # ── ③ 取【最后一个窗】：⚠ 必须给 horizon 留出尾部（否则最后 h 天无前向收益）──
    dates = sorted(dh["date"].unique().tolist())
    end = dates[-(HORIZON + 2)]           # ⚠ 尾部留 h+1 天
    i_end = dates.index(end)
    i_beg = max(0, i_end - WINDOW + 1)
    beg = dates[i_beg]
    log("窗 = %s ~ %s（%d 个交易日）" % (beg, end, i_end - i_beg + 1))

    win = dh[(dh["date"] >= beg) & (dh["date"] <= end)]
    log("窗内行数 = %d" % len(win))

    # ── ④ 逐因子算窗内 IC（⚠ 流式：一次只持一个因子的 Series，算完即弃）──
    ics = {}
    for nm in names:
        try:
            fv = fl.compute_factor(dh, nm)
        except Exception as e:
            log("  ⚠ %s 算不出来（%s）⇒ 跳过" % (nm, type(e).__name__))
            continue
        try:
            ics[nm] = trailing_ic(fv.loc[win.index], win["fwd_ret"])
        finally:
            del fv
    finite = {k: v for k, v in ics.items() if isinstance(v, float) and np.isfinite(v)}
    log("IC 算完：有限 %d / %d（⚠ 逐个算，⛔ 不再留全矩阵）" % (len(finite), len(names)))
    if len(finite) < 5:
        log("⛔ 有限 IC 少于 5 ⇒ 不继续（⛔ 不硬凑）")
        return 3
    top = sorted(finite.items(), key=lambda kv: abs(kv[1]), reverse=True)[:6]
    log("窗内 |IC| 前 6：%s" % [(k, round(v, 4)) for k, v in top])

    # ── ⑤ 择优 ⇒ 一条组合 ⇒ 跑（⚠ 用仓里现成的 backtest_composite）──
    h = select_top_n(finite, n=N_PICK)
    log("择优产出：%d 个分量 · 非零权重 %d"
        % (len(h["components"]), sum(1 for w in h["weights"] if w)))
    res = bt.backtest_composite(h["components"], h["weights"],
                                direction=h["direction"], selection=h["selection"],
                                horizon=h["horizon_days"])
    log("回测返回键：%s" % sorted(res.keys())[:14])

    # ⚠⚠ 2026-09-28 修：第一版只 `keep` 了几个键 ⇒ ⛔ **把 PBO 丢了**。
    # ⭐ 而 `_finalize` 逐字说它**已经算了 PBO**：「V3 Module 1: CPCV 单策略过拟合概率
    #   （PBO 变体）…用净超额序列…见 docs/v3-math-physics-intervention.md」
    #   ⇒ ⭐ 所以**完整返回里就有 `K3` 判据要的那个闸** ⇒ 这次**整份存** ✓
    # ⚠ 但要防体积：DataFrame / ndarray / 长 list 一律只存【形状】⛔ 不存内容 ✓
    def _shrink(o, depth=0):
        if depth > 4:
            return "<深>"
        if isinstance(o, dict):
            return {k: _shrink(v, depth + 1) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            if len(o) > 40:
                return "<list len=%d>" % len(o)
            return [_shrink(x, depth + 1) for x in o]
        try:
            import pandas as _pd
            if isinstance(o, _pd.DataFrame):
                return "<DataFrame shape=%s>" % (o.shape,)
            if isinstance(o, _pd.Series):
                return "<Series len=%d>" % len(o)
        except Exception:
            pass
        if isinstance(o, np.ndarray):
            return "<ndarray shape=%s>" % (o.shape,)
        if isinstance(o, float) and (o != o):
            return None
        return o if isinstance(o, (str, int, float, bool, type(None))) else str(o)[:200]

    full = _shrink(res)
    # ⭐ 把「判据要的那几处」显式拎出来（⚠ 便于人读，⛔ 不丢深度）
    keys = sorted(res.keys())
    log("返回字典的键：%s" % keys)
    for k in ("pbo", "overfit", "verdict", "test", "vs_best_single"):
        if k in res:
            log("  %s = %s" % (k, json.dumps(_shrink(res[k]), ensure_ascii=False)[:220]))

    OUT.write_text(json.dumps(
        {"asof": str(dh["date"].max()), "n_rows": int(len(dh)),
         "window": [str(beg), str(end)], "window_days": int(i_end - i_beg + 1),
         "n_pick": N_PICK, "horizon": HORIZON,
         "weights": h["weights"], "components": [c["factor"] for c in h["components"]],
         "top6_ic": [[k, round(float(v), 5)] for k, v in top],
         "result_keys": keys,
         "result_full": full}, ensure_ascii=False, indent=2), encoding="utf-8")
    log("✅ 落盘 %s" % OUT.name)
    log("⭐ 关键数：vs_best_single = %s" % res.get("vs_best_single"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
