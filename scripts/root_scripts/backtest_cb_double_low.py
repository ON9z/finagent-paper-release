"""可转债「双低」诚实探针 — 09-03 缩水试测(A 先探)。

双低 = 低价 + 低溢价。拆开看, 两半的数据可得性完全不同:
  - **低溢价半**: 溢价率 = 转债价/转股价值 - 1, 转股价值又依赖转股价时序(下修/分红会变)。
    免费接口(bond_zh_cov/bond_cb_jsl)只给**当前**溢价率快照, 历史溢价率拿不到 → 这一半被数据墙卡死。
  - **低价半**: 价格就在 bond_zh_hs_cov_daily 的 OHLCV 里 → 这一半**可以诚实测**。
    假设 = 低价转债有债底保护(下行有限), 高价转债是纯股性(下行无限), 所以低价组前向收益/回撤更优。

本脚本只测「低价」这一半(诚实, 无 lookahead: 用 T 日收盘价分桶, 前向 20 日收益), 并诚实标注
「低溢价」半因历史溢价率不可得而未测。这是缩水试测: 抽 ~30 只(跨溢价率谱)拉全历史, 看低价组
有没有信号, 有信号再决定要不要投 17h 做全量回补 + 想办法补溢价率历史。

用法:
  python backtest_cb_double_low.py --n 30 --horizon 20
"""
from __future__ import annotations

import argparse
import os
import random
import sys
import time

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

CACHE_DIR = r"<EXCLUDED_DATA_ROOT>\cache"
UNIVERSE_CSV = os.path.join(CACHE_DIR, "cb_universe_bond_zh_cov.csv")
HIST_CSV = os.path.join(CACHE_DIR, "cb_sample_history.csv")
os.makedirs(CACHE_DIR, exist_ok=True)


def load_universe(force: bool = False) -> pd.DataFrame:
    if os.path.exists(UNIVERSE_CSV) and not force:
        return pd.read_csv(UNIVERSE_CSV, dtype=str)
    import akshare as ak
    t0 = time.time()
    df = ak.bond_zh_cov()
    df.to_csv(UNIVERSE_CSV, index=False, encoding="utf-8-sig")
    print(f"[universe] bond_zh_cov {df.shape} cached in {time.time()-t0:.0f}s", flush=True)
    return df


def to_symbol(code: str) -> str:
    code = str(code).strip()
    return ("sh" if code.startswith("11") else "sz") + code


def snapshot_analysis(u: pd.DataFrame) -> None:
    """横截面快照: 1051 只里多少还活着(债现价非空), 溢价率/价格分布。"""
    d = u.copy()
    d["转股溢价率"] = pd.to_numeric(d["转股溢价率"], errors="coerce")
    d["债现价"] = pd.to_numeric(d["债现价"], errors="coerce")
    alive = d.dropna(subset=["债现价"])
    print(f"[snapshot] 全集 {len(d)} 只, 有债现价(仍挂牌) {len(alive)} 只, "
          f"疑似已退市 {len(d)-len(alive)} 只", flush=True)
    print(f"[snapshot] 转股溢价率: 中位 {alive['转股溢价率'].median():.1f}%, "
          f"分位 25/75 = {alive['转股溢价率'].quantile(0.25):.1f}/{alive['转股溢价率'].quantile(0.75):.1f}%", flush=True)
    print(f"[snapshot] 债现价: 中位 {alive['债现价'].median():.1f}, "
          f"<110 低价 {int((alive['债现价']<110).sum())} 只 / 110-130 {int(((alive['债现价']>=110)&(alive['债现价']<130)).sum())} 只 / >130 {int((alive['债现价']>=130).sum())} 只", flush=True)


def sample_codes(u: pd.DataFrame, n: int) -> list[str]:
    d = u.copy()
    d["转股溢价率"] = pd.to_numeric(d["转股溢价率"], errors="coerce")
    d["债现价"] = pd.to_numeric(d["债现价"], errors="coerce")
    d = d.dropna(subset=["转股溢价率", "债现价"])  # 只要仍挂牌的
    d = d.sort_values("转股溢价率").reset_index(drop=True)
    idx = np.linspace(0, len(d) - 1, min(n, len(d))).astype(int)
    return d.loc[idx, "债券代码"].tolist()


def pull_history(code: str, retries: int = 2) -> pd.DataFrame | None:
    import akshare as ak
    sym = to_symbol(code)
    for i in range(retries):
        try:
            df = ak.bond_zh_hs_cov_daily(symbol=sym)
            if df is not None and len(df) > 0:
                df["code"] = code
                return df[["code", "date", "close"]]
            return None
        except Exception:
            time.sleep(3 + 2 * i)
    return None


def load_histories(codes: list[str], force: bool = False) -> dict[str, pd.DataFrame]:
    if os.path.exists(HIST_CSV) and not force:
        all_df = pd.read_csv(HIST_CSV)
        return {c: g for c, g in all_df.groupby("code")}
    hist = {}
    t0 = time.time()
    for i, c in enumerate(codes):
        df = pull_history(c)
        if df is not None:
            hist[c] = df
        print(f"[hist] {i+1}/{len(codes)} {c} -> {len(df) if df is not None else 0}行 "
              f"(累计 {time.time()-t0:.0f}s)", flush=True)
        time.sleep(1.5)  # 反封禁: 控制节奏
    if hist:
        pd.concat(hist.values()).to_csv(HIST_CSV, index=False, encoding="utf-8-sig")
    return hist


def low_price_test(hist: dict[str, pd.DataFrame], horizon: int = 20) -> pd.DataFrame:
    """用 T 日收盘价分桶(低价<110/中价110-130/高价>130), 前向 horizon 日收益。无 lookahead。"""
    rows = []
    for c, df in hist.items():
        d = df.sort_values("date").reset_index(drop=True)
        d["fwd"] = d["close"].shift(-horizon) / d["close"] - 1
        d["bucket"] = pd.cut(d["close"], bins=[0, 110, 130, 1e9],
                             labels=["低价<110", "中价110-130", "高价>130"])
        d = d.dropna(subset=["fwd"])
        for _, r in d.iterrows():
            rows.append((c, r["date"], r["bucket"], r["fwd"]))
    return pd.DataFrame(rows, columns=["code", "date", "bucket", "fwd"])


def summarize(res: pd.DataFrame) -> str:
    g = res.groupby("bucket")["fwd"]
    out = []
    for b, grp in g:
        mean = grp.mean()
        t = mean / (grp.std() / np.sqrt(len(grp))) if len(grp) > 1 else np.nan
        out.append(f"  {b:12s} n={len(grp):5d} 前向收益 {mean:+.3%}  t={t:+.2f}")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--horizon", type=int, default=20)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    u = load_universe(force=args.force)
    snapshot_analysis(u)
    codes = sample_codes(u, args.n)
    print(f"[sample] 抽 {len(codes)} 只: {codes}", flush=True)
    hist = load_histories(codes, force=args.force)
    print(f"[hist] 拉到 {len(hist)}/{len(codes)} 只", flush=True)
    if len(hist) < 3:
        print("[result] 样本太少, 无法下结论", flush=True)
        return
    res = low_price_test(hist, args.horizon)
    print(f"[result] 低价测试 (horizon={args.horizon}日, 分桶=T日收盘价):", flush=True)
    print(summarize(res), flush=True)
    print("[caveat] 只测了双低的「低价」半; 「低溢价」半因历史溢价率免费不可得而未测; "
          "样本跨溢价率谱抽样但历史价格分桶会自然覆盖三档。", flush=True)


if __name__ == "__main__":
    main()
