# -*- coding: utf-8 -*-
r"""账本孤儿待办第 4 条（`4`@行 1707）⑤ⓑ 评估 —— 「`macro_data` 对 regime 判定有没有增量」。

⭐ 只读（`mode=ro`）· ⛔ 不写任何库 · ⛔ 不改 `regime.py` · ⛔ 不接任何数据源。

判据（逐字取自账本该行 ⑤ⓑ）：
  「同一段历史上，`regime.py` 加与不加宏观输入，判定的**分歧率**与**前向收益差**
    ⇒ 分歧率≈0 ⇒ ⛔ 接线无意义」

三个可复跑的量：
  A. 分歧率：`macro` 信号 vs 既有 regime 判定的不一致比例
  B. 翻转对齐：regime 的翻转点与 macro 的翻转点的时距
  C. ⭐【决定性】增量检验：**在同一个 regime 桶内**，macro 还能不能分开前向收益

⚠ 前视防护（PIT）：
  · regime 用 `detect_regime_history`（只用价格量，无前视）
  · `macro_data.period` 是「月份」⇒ 保守按 **p+LAG 月起可用**（M1/M2 次月中旬发布）
  · macro 的分位阈用 **expanding median**（⛔ 不是全样本中位数）

⚠⚠ **本支相对它搬进来之前那一版，加了一件东西 —— 而且那是全条的【决定性】那一步。**
  前一版把 `LAG_MONTHS` 写死成模块常量 2（`logs/tmp/ctx_exp/_regime_macro_eval_20261006.py`），
  ⚠ 而账本 `4@行1707` 的 2026-10-06 笔记里，**定案的理由**是
  「把发布滞后由 2 月改成 1 月（外生假设动一档），**结论全翻**」⇒
  ⛔ 那一版脚本**跑不出**它自己那条定案证据（要改源码常量才行）。
  ⇒ 本支把滞后做成参数，**同一次运行里印出 LAG=2 与 LAG=1 两张 C 表** ——
     ⭐ 「决定性的那个数」现在**可复跑**了。

跑法（⚠ 需能 import numpy/pandas/src 的解释器，本仓 = Python311）：
  "C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 \
      scripts/_orphan4_regime_macro_eval_20261006.py
"""
from __future__ import annotations

import pathlib
import sqlite3
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]     # ⚠ 本文件住在 scripts/
sys.path.insert(0, str(ROOT))                          # ⛔ 不用 "."（那要求 cwd = 仓根）

PROD = "file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
INDEX = "000001"          # 上证指数（与 get_current_regime 同口径）
FWD = 20                  # 前向收益窗口（交易日）
LAG_MONTHS = 2            # macro 可用滞后（保守 · = 前版写死的那个值）
LAG_ALT = 1               # ⭐ 外生假设动一档 —— 定案证据就在这个对照上
BULL = {"STRONG_BULL", "WEAK_BULL"}
BEAR = {"STRONG_BEAR", "WEAK_BEAR"}
BUCKETS = ("STRONG_BULL", "WEAK_BULL", "RANGING", "WEAK_BEAR", "STRONG_BEAR")


def load_index() -> pd.DataFrame:
    con = sqlite3.connect(PROD, uri=True)
    df = pd.read_sql_query(
        "SELECT date, close, volume, change_pct FROM index_daily "
        "WHERE code=? ORDER BY date", con, params=(INDEX,))
    con.close()
    return df


def load_macro(lag_months: int) -> pd.DataFrame:
    con = sqlite3.connect(PROD, uri=True)
    df = pd.read_sql_query(
        "SELECT indicator, period, value FROM macro_data WHERE indicator IN "
        "('m1_yoy','m2_yoy')", con)
    con.close()
    w = df.pivot_table(index="period", columns="indicator", values="value").reset_index()
    w["period_dt"] = pd.to_datetime(w["period"] + "-01")
    w["scissor"] = w["m1_yoy"] - w["m2_yoy"]        # M1−M2 剪刀差（经典流动性信号）
    w["avail_from"] = w["period_dt"] + pd.DateOffset(months=lag_months)
    return w.dropna(subset=["scissor"])[["period", "scissor", "avail_from"]]


def asof_merge(idx: pd.DataFrame, mac: pd.DataFrame) -> pd.DataFrame:
    """按 avail_from 做 as-of 右连接（PIT 安全）。"""
    idx = idx.copy()
    idx["dt"] = pd.to_datetime(idx["date"])
    idx = idx.sort_values("dt")
    m = mac.sort_values("avail_from")
    return pd.merge_asof(idx, m[["avail_from", "scissor", "period"]],
                         left_on="dt", right_on="avail_from", direction="backward")


def bucket_ts(ok: pd.DataFrame) -> dict:
    """C 表：每个 regime 桶内，macro 高/低两组的年化前向收益差与 t 值。"""
    out = {}
    for r in BUCKETS:
        b = ok[ok["regime"] == r]
        hi = b[b["m_hi"] == 1]["fwd"]
        lo = b[b["m_hi"] == 0]["fwd"]
        if len(hi) < 8 or len(lo) < 8:
            out[r] = (len(b), None, None, None, None)
            continue
        ann = lambda x: (1 + x.mean()) ** (252 / FWD) - 1          # noqa: E731
        se = np.sqrt(hi.var(ddof=1) / len(hi) + lo.var(ddof=1) / len(lo))
        t = (hi.mean() - lo.mean()) / se if se > 0 else 0.0
        out[r] = (len(b), ann(hi) * 100, ann(lo) * 100, (ann(hi) - ann(lo)) * 100, t)
    return out


def run_lag(idx: pd.DataFrame, H: pd.DataFrame, lag_months: int, verbose: bool):
    mac = load_macro(lag_months)
    mg = asof_merge(idx, mac).merge(H[["date", "regime", "score"]], on="date", how="inner")
    mg = mg.dropna(subset=["scissor"]).reset_index(drop=True)

    thr = mg["scissor"].expanding(min_periods=24).median()      # PIT（⛔ 非全样本）
    mg["m_hi"] = (mg["scissor"] > thr).astype(float)
    mg.loc[thr.isna(), "m_hi"] = np.nan
    ok = mg.dropna(subset=["m_hi"]).copy()

    ok["r_bull"] = ok["regime"].isin(BULL).astype(float)
    ok["r_bear"] = ok["regime"].isin(BEAR).astype(float)
    ok["r_dir"] = np.where(ok["r_bull"] == 1, 1.0,
                           np.where(ok["r_bear"] == 1, -1.0, 0.0))
    ok["m_dir"] = np.where(ok["m_hi"] == 1, 1.0, -1.0)

    disagree = float((np.sign(ok["r_dir"]) != np.sign(ok["m_dir"])).mean())
    both = ok[ok["r_dir"] != 0]
    disagree_trend = float((np.sign(both["r_dir"]) != np.sign(both["m_dir"])).mean())
    corr = float(np.corrcoef(ok["m_dir"], ok["r_dir"])[0, 1])

    def flips(s):
        return list(np.where(np.diff(s.to_numpy()) != 0)[0] + 1)
    rf = flips(ok["r_dir"].reset_index(drop=True))
    mf = flips(ok["m_dir"].reset_index(drop=True))
    aligned = sum(1 for i in rf if any(0 <= (i - j) <= 20 for j in mf))

    ok["fwd"] = ok["close"].shift(-FWD) / ok["close"] - 1
    c = ok.dropna(subset=["fwd"])

    if verbose:
        print("  macro 区间 %s .. %s (%d 期) · join 后 %d 行 · 预热后 %d 行"
              % (mac["period"].iloc[0], mac["period"].iloc[-1], len(mac), len(mg), len(ok)))
        print("  A 分歧率：全体 %.4f · 只看有方向 %.4f · corr %.4f"
              % (disagree, disagree_trend, corr))
        print("  B 翻转对齐：regime 翻转 %d 次 · macro 翻转 %d 次 · 前 20 日有 macro 翻转 %d/%d = %.2f"
              % (len(rf), len(mf), aligned, len(rf), aligned / max(len(rf), 1)))
    return bucket_ts(c), c


def print_ts(tbl: dict, title: str) -> None:
    print("\n" + title)
    print("  %-12s %6s %10s %10s %9s %8s" % ("regime", "n", "年化(M高)", "年化(M低)", "差", "t值"))
    for r in BUCKETS:
        n, ahi, alo, d, t = tbl[r]
        if t is None:
            print("  %-12s %6d   样本不足" % (r, n))
            continue
        print("  %-12s %6d %9.2f%% %9.2f%% %8.2f%% %8.2f" % (r, n, ahi, alo, d, t))


def main() -> int:
    from src.analysis.regime import detect_regime_history

    idx = load_index()
    if idx.empty:
        print("⛔ 无 index_daily 数据")
        return 1
    print("index 区间 %s .. %s (%d 行)" % (idx["date"].iloc[0], idx["date"].iloc[-1], len(idx)))
    H = detect_regime_history(idx, window=60)
    print("regime 历史 %d 行 · 分布 %s" % (len(H), dict(H["regime"].value_counts())))

    print("\n══ LAG = %d 月（前版写死的那个假设）══" % LAG_MONTHS)
    t2, c = run_lag(idx, H, LAG_MONTHS, verbose=True)
    print_ts(t2, "  C 增量检验：同一 regime 桶内，macro 还能分开前向 %d 日收益吗" % FWD)

    print("\n  对照 —— 只用 regime（不接 macro）能不能分开前向收益：")
    for r in BUCKETS:
        b = c[c["regime"] == r]["fwd"]
        if len(b) >= 8:
            print("    %-12s n=%-5d 年化=%8.2f%%"
                  % (r, len(b), ((1 + b.mean()) ** (252 / FWD) - 1) * 100))

    print("\n══ ⭐ LAG = %d 月（外生假设动一档 —— 定案证据就在这个对照上）══" % LAG_ALT)
    t1, _ = run_lag(idx, H, LAG_ALT, verbose=True)
    print_ts(t1, "  C 增量检验（LAG=%d）：同一 regime 桶内，macro 还能分开前向收益吗" % LAG_ALT)

    print("\n══ ⭐⭐ 敏感性对照（同一个桶，两个滞后假设下的 t 值）══")
    print("  %-12s %10s %10s" % ("regime", "t(LAG=%d)" % LAG_MONTHS, "t(LAG=%d)" % LAG_ALT))
    flipped = []
    for r in BUCKETS:
        a, b = t2[r][4], t1[r][4]
        if a is None or b is None:
            continue
        mark = ""
        if abs(a) > 2 or abs(b) > 2:
            mark = "   ← ⚠ 跨过 |t|=2"
        if (a > 0) != (b > 0):
            mark += " ← 符号翻转"
        print("  %-12s %10.2f %10.2f%s" % (r, a, b, mark))
        flipped.append(abs(a - b))

    print("\n⚠ 本脚本⛔ 未跑任何显著性多重比较校正；n<8 的桶已跳过并标出。")
    print("⚠ 结论口径：本条只答「有无增量」，⛔ 不构成接线决定（接法本身仍需人裁）。")
    print("⚠ 边界：只测了【一个构造】（M1−M2 剪刀差 + expanding median）⇒ ⛔ 不许写成「宏观数据一律无增量」。")
    print("⚠ 样本内；桶内 t 对发布滞后假设的摆幅 = %.2f" % (max(flipped) if flipped else 0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
