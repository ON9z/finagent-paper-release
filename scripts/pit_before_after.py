#!/usr/bin/env python
"""P0/P1: 实测 5 盘后事件因子「修复前后」前视幅度(用数字替代「≈0」断言)。

背景(#317 三轮): 分析师/户数家族旧口径用 searchsorted side="left" 把盘后事件 report_date 映射到
「首个 >= report_date 的交易日」(= 交易日当日, 1 天前视), 已修为 _available_date side="right"
(= 首个 > report_date 的交易日 = 次日)。本脚本对 5 个受影响因子做「before(side=left) vs
after(side=right)」对照, 量化:
  1. n_diff / pct_diff — 因子值在多少 (code,date) 行上变化(前视的直接幅度)。
  2. IC — 每日横截面 Spearman(factor_t, fwd_ret_t) 的均值 + t 值, before vs after。
  3. spread — 每日 top-decile vs bottom-decile 前向收益差(毛, 未扣成本), before vs after。
     (成本对 before/after 相同 → 净超额之差 = 毛超额之差, 故只报毛 spread 差即可。)

口径: fwd_ret = close[t+H]/close[t] - 1 (close-to-close, H=20)。IC/spread 只算因子非空的子集。
评级升级(rating_upgrade)是「事件计数逐日变」因子, 是本脚本 P0 的 re-verify 对象; 其余 4 个是慢因子
(前向填充/季频), 验证「≈0」是否成立。smart_analyst 的前视只经 analyst_score 传播(dt_inst_net 为
ratio mode 不变), 故其前视幅度 = analyst_score 行。

只读, 不写账本。重活跑前台(防 OOM)。
"""
from __future__ import annotations

import sqlite3
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
H = 20
MIN_ROWS_PER_DAY = 10  # 每日至少这么多有效因子值才进 IC 池


def to_int(d):
    """'YYYY-MM-DD' 或 'YYYYMMDD' → int YYYYMMDD。"""
    if isinstance(d, (int, np.integer)):
        return int(d)
    s = str(d)
    if len(s) == 8:
        return int(s)
    return int(s[:4] + s[5:7] + s[8:10])


def asof_fill(df_code, df_date, ev_code, ev_sig, ev_val):
    """前向填充 as-of join: 每个 (code,date) 取「最新 ev_sig <= date」的 ev_val。返回 np.array。"""
    ev = pd.DataFrame({"code": ev_code, "sig": ev_sig, "val": ev_val}).sort_values(["code", "sig"])
    out = np.full(len(df_code), np.nan)
    # 按 code 分组(事件表小, 用 dict 索引)
    ev_by_code = {}
    for c, g in ev.groupby("code", sort=False):
        ev_by_code[c] = (g["sig"].to_numpy(), g["val"].to_numpy())
    # 按 code 分组 df 行
    for c, g in pd.DataFrame({"code": df_code, "date": df_date}).groupby("code", sort=False):
        pair = ev_by_code.get(c)
        if pair is None:
            continue
        avail, vals = pair
        di = g["date"].to_numpy()
        idx = np.searchsorted(avail, di, side="right") - 1
        valid = idx >= 0
        pos = g.index.to_numpy()[valid]
        out[pos] = vals[idx[valid]]
    return out


def daily_ic(date_arr, fwd_arr, f_arr):
    """每日横截面 Spearman(f, fwd) 的均值 + t 值 + 有效天数。"""
    m = pd.DataFrame({"d": date_arr, "f": fwd_arr, "x": f_arr}).dropna()
    if len(m) == 0:
        return None
    # 按日去重后只保留有足够样本的日子
    cnt = m.groupby("d")["x"].transform("size")
    m = m[cnt >= MIN_ROWS_PER_DAY]
    if len(m) == 0:
        return None
    ics = m.groupby("d").apply(lambda g: g["f"].corr(g["x"], method="spearman"), include_groups=False)
    ics = ics.dropna()
    if len(ics) == 0:
        return None
    mean = float(ics.mean())
    sd = float(ics.std(ddof=1)) if len(ics) > 1 else 0.0
    t = mean / sd * np.sqrt(len(ics)) if sd > 0 else 0.0
    return {"ic": round(mean, 5), "t": round(t, 2), "n_days": int(len(ics))}


def daily_spread(date_arr, fwd_arr, f_arr):
    """每日 top-decile 前向收益均值 - bottom-decile 前向收益均值(毛), 时间均值。"""
    m = pd.DataFrame({"d": date_arr, "f": fwd_arr, "x": f_arr}).dropna()
    if len(m) == 0:
        return None
    cnt = m.groupby("d")["x"].transform("size")
    m = m[cnt >= MIN_ROWS_PER_DAY]
    if len(m) == 0:
        return None
    m["decile"] = m.groupby("d")["x"].transform(
        lambda s: pd.qcut(s, 10, labels=False, duplicates="drop"))
    # 只留 top(9) 和 bottom(0)
    top = m[m["decile"] == 9].groupby("d")["f"].mean()
    bot = m[m["decile"] == 0].groupby("d")["f"].mean()
    sp = (top - bot).dropna()
    if len(sp) == 0:
        return None
    return {"spread": round(float(sp.mean()), 5), "n_days": int(len(sp))}


def compare(name, df_code, df_date, fwd_arr, ev_code, ev_date_int, ev_val):
    """对一个因子序列做 before/after 对照, 打印 + 返回摘要 dict。"""
    td = np.array(sorted(set(df_date)))
    results = {}
    for side, label in [("left", "before(旧 side=left)"), ("right", "after(新 side=right)")]:
        pos = np.searchsorted(td, ev_date_int, side=side)
        pos = np.minimum(pos, len(td) - 1)
        sig = td[pos]
        f = asof_fill(df_code, df_date, ev_code, sig, ev_val)
        results[side] = f
    fb = results["left"]
    fa = results["right"]
    # n_diff: 因子值在非 NaN 上不同(含 NaN 状态翻转)
    diff = ~np.isclose(fb, fa, equal_nan=True)
    n_diff = int(diff.sum())
    n_total = int((~np.isnan(fb) | ~np.isnan(fa)).sum())
    pct = n_diff / n_total if n_total else 0.0

    ic_b = daily_ic(df_date, fwd_arr, fb)
    ic_a = daily_ic(df_date, fwd_arr, fa)
    sp_b = daily_spread(df_date, fwd_arr, fb)
    sp_a = daily_spread(df_date, fwd_arr, fa)

    print(f"\n### {name}", flush=True)
    print(f"  n_diff={n_diff}  pct_diff={pct:.5%}  (有效因子行 n={n_total})", flush=True)
    if ic_b and ic_a:
        print(f"  IC   before={ic_b['ic']:+.5f}(t={ic_b['t']:+.2f},n={ic_b['n_days']})  "
              f"after={ic_a['ic']:+.5f}(t={ic_a['t']:+.2f},n={ic_a['n_days']})  "
              f"ΔIC={ic_a['ic']-ic_b['ic']:+.5f}", flush=True)
    else:
        print(f"  IC   before={ic_b}  after={ic_a}", flush=True)
    if sp_b and sp_a:
        print(f"  spread(T/B) before={sp_b['spread']:+.5f}  after={sp_a['spread']:+.5f}  "
              f"Δ={sp_a['spread']-sp_b['spread']:+.5f}  (毛, 未扣成本; 成本对 before/after 相同故净差≈毛差)",
              flush=True)
    else:
        print(f"  spread before={sp_b}  after={sp_a}", flush=True)
    return {"name": name, "n_diff": n_diff, "pct_diff": round(pct, 6),
            "ic_b": ic_b, "ic_a": ic_a, "sp_b": sp_b, "sp_a": sp_a}


def main():
    t0 = time.time()
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")

    print("加载 close(qfq) + close_nom(未复权)...", flush=True)
    df = pd.read_sql_query(
        "SELECT code, date, close FROM stock_daily_qfq WHERE close>0", c)
    df = df[~df["code"].str.startswith(("5", "1"))].reset_index(drop=True)
    nom = pd.read_sql_query("SELECT code, date, close AS close_nom FROM stock_daily", c)
    df = df.merge(nom, on=["code", "date"], how="left")
    df = df.sort_values(["code", "date"]).reset_index(drop=True)
    df["date_int"] = df["date"].apply(to_int)
    # fwd_ret = close[t+H]/close[t] - 1 (close-to-close)
    df["fwd"] = df.groupby("code", sort=False)["close"].shift(-H) / df["close"] - 1.0
    df = df.drop(columns=["close"])
    df = df[df["fwd"].notna()].reset_index(drop=True)
    print(f"df {len(df)} 行, {df['code'].nunique()} 只, {time.time()-t0:.0f}s", flush=True)

    df_code = df["code"].to_numpy()
    df_date = df["date_int"].to_numpy()
    fwd_arr = df["fwd"].to_numpy()

    # ── 1. analyst_rating (analyst_score, 前向填充) ──
    ar = pd.read_sql_query(
        "SELECT code, report_date, rating_score, max_price FROM analyst_rating", c)
    ar = ar.dropna(subset=["rating_score", "max_price"], how="all")
    ar = (ar.groupby(["code", "report_date"], as_index=False)
            .agg(analyst_score=("rating_score", "mean"), analyst_tp=("max_price", "mean")))
    ar["rd_int"] = ar["report_date"].apply(to_int)
    compare("analyst_score → analyst_rating(low) + smart_analyst 的 bull 分量",
            df_code, df_date, fwd_arr,
            ar["code"].to_numpy(), ar["rd_int"].to_numpy(), ar["analyst_score"].to_numpy())

    # ── 2. analyst_upside (analyst_tp, 前向填充) ──
    # 因子=(tp-close_nom)/close_nom, 但 close_nom 是逐日列, 只有 tp 受前视影响;
    # 此处直接测 tp 的 IC(空间)变化等价于测因子(单调变换 close_nom 固定) → 报告 tp 行。
    compare("analyst_tp → analyst_upside(high, 分子)",
            df_code, df_date, fwd_arr,
            ar["code"].to_numpy(), ar["rd_int"].to_numpy(), ar["analyst_tp"].to_numpy())

    # ── 3. rating_upgrade (upgrade 事件计数, 逐日变 → P0 re-verify) ──
    rc = pd.read_sql_query(
        "SELECT code, report_date, rating_change FROM analyst_rating "
        "WHERE rating_change IN ('调高','调低')", c)
    rc["upgrade"] = (rc["rating_change"] == "调高").astype(int)
    rc = rc[rc["upgrade"] == 1]  # 只看调高(与 _rating_upgrade 的 upgrade 列一致)
    rc["rd_int"] = rc["report_date"].apply(to_int)
    # upgrade 是稀疏 0/1 事件计数(非前向填充): 事件落在 signal_date 当天出现, 其余 0; 再 rolling(5) 求和。
    # before(side=left) 与 after(side=right) 只差 signal_date 映射 → 直接对照 rolling 序列。
    td = np.array(sorted(set(df_date)))
    out_up = {}
    for side in ("left", "right"):
        pos = np.searchsorted(td, rc["rd_int"].to_numpy(), side=side)
        pos = np.minimum(pos, len(td) - 1)
        sig = td[pos]
        e = (pd.DataFrame({"code": rc["code"], "sig": sig, "up": 1})
               .groupby(["code", "sig"], as_index=False)["up"].sum()
               .rename(columns={"sig": "date"}))
        m = pd.DataFrame({"code": df_code, "date": df_date}).merge(e, on=["code", "date"], how="left")
        m["up"] = m["up"].fillna(0)
        m = m.sort_values(["code", "date"]).reset_index(drop=True)
        m["roll"] = m.groupby("code", sort=False)["up"].transform(
            lambda s: s.rolling(5, min_periods=1).sum())
        out_up[side] = m["roll"].to_numpy()

    fb = out_up["left"]
    fa = out_up["right"]
    diff = ~np.isclose(fb, fa, equal_nan=True)
    n_diff = int(diff.sum())
    n_total = int((~np.isnan(fb) | ~np.isnan(fa)).sum())
    ic_b = daily_ic(df_date, fwd_arr, fb)
    ic_a = daily_ic(df_date, fwd_arr, fa)
    sp_b = daily_spread(df_date, fwd_arr, fb)
    sp_a = daily_spread(df_date, fwd_arr, fa)
    print(f"\n### upgrade(rolling5) → rating_upgrade(high)  [P0 re-verify 对象]", flush=True)
    print(f"  n_diff={n_diff}  pct_diff={n_diff/n_total:.5%}  (n={n_total})", flush=True)
    if ic_b and ic_a:
        print(f"  IC   before={ic_b['ic']:+.5f}(t={ic_b['t']:+.2f})  after={ic_a['ic']:+.5f}(t={ic_a['t']:+.2f})  "
              f"ΔIC={ic_a['ic']-ic_b['ic']:+.5f}", flush=True)
    if sp_b and sp_a:
        print(f"  spread(T/B) before={sp_b['spread']:+.5f}  after={sp_a['spread']:+.5f}  "
              f"Δ={sp_a['spread']-sp_b['spread']:+.5f}", flush=True)

    # ── 4. holder_change (季频, 前向填充) ──
    hold = pd.read_sql_query(
        "SELECT code, ann_date, end_date, holder_num FROM holder_number", c)
    hold = hold[hold["ann_date"].str.len() == 8].dropna(subset=["holder_num"])
    hold = hold.sort_values(["code", "ann_date", "end_date"])
    hold = hold.drop_duplicates(["code", "ann_date"], keep="last")
    hold["holder_change"] = hold.groupby("code", sort=False)["holder_num"].pct_change()
    prev_num = hold.groupby("code", sort=False)["holder_num"].shift(1)
    hold.loc[(prev_num < 100) | (hold["holder_num"] < 100), "holder_change"] = np.nan
    hold["holder_change"] = hold["holder_change"].clip(-0.5, 0.5)
    hold = hold.dropna(subset=["holder_change"])
    hold["ann_int"] = hold["ann_date"].apply(to_int)
    compare("holder_change(low) → holder_change",
            df_code, df_date, fwd_arr,
            hold["code"].to_numpy(), hold["ann_int"].to_numpy(), hold["holder_change"].to_numpy())

    print(f"\n总耗时 {time.time()-t0:.0f}s", flush=True)
    c.close()


if __name__ == "__main__":
    main()
