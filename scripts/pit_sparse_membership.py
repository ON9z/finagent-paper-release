#!/usr/bin/env python
"""#317 三轮收口补充(用户 V4.1flash 5 点批注的 1.1 / 2 / 3):

1.1  稀疏盘后事件因子(analyst_rating/analyst_upside/holder_change/rating_upgrade)的
     **覆盖 + Δ会员效应**。会员效应 = 被覆盖股票 fwd − 未被覆盖股票 fwd(逐日横截面均值)。
     用户批注: P1 用 ΔIC 证明「前视≈0」可能用错统计量——稀疏因子(覆盖<10%)的正确统计量是
     会员效应, 因为 side="left" 前视改变的是「哪些股票被覆盖」的会员边界, 而非覆盖集内的
     rank 排序 → ΔIC 可能≈0 而前视真实存在。故此处同时报 ΔIC 与 Δ会员效应。

2    rating_upgrade(动量/追高方向, raw IC 为正)与「资金流追高」Top20% 的重叠率。
     资金流追高 = 近5日主力净流入占比均值(main_net rolling5)当日横截面 top 20%。
     判据: 重叠率>30%=马甲(上调评级只是资金流追高的换壳); <10%=独立弱信号。

3    盘后事件因子非交易日比例扩至分析师家族(report_date)/股东户数(ann_date)。
     P3 此前只核 3 家族(龙虎榜/大宗 0% / insider 17.66%), 此处补分析师/股东户数。

只读不写账本。重活跑前台(防 OOM)。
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
MIN_ROWS_PER_DAY = 10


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
    ev_by_code = {}
    for c, g in ev.groupby("code", sort=False):
        ev_by_code[c] = (g["sig"].to_numpy(), g["val"].to_numpy())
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
    m = pd.DataFrame({"d": date_arr, "f": fwd_arr, "x": f_arr}).dropna()
    if len(m) == 0:
        return None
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


def membership_effect(date_arr, fwd_arr, covered):
    """会员效应 = mean(fwd|covered) − mean(fwd|~covered), 逐日横截面 → 时间均值。返回 dict。"""
    m = pd.DataFrame({"d": date_arr, "f": fwd_arr, "cov": covered.astype(bool)})
    m = m[m["f"].notna()]
    if len(m) == 0:
        return None
    # 每日覆盖/未覆盖都有足够样本才进池
    cnt = m.groupby("d")["f"].transform("size")
    m = m[cnt >= MIN_ROWS_PER_DAY]
    if len(m) == 0:
        return None
    def _g(grp):
        cov = grp["f"][grp["cov"]]
        unc = grp["f"][~grp["cov"]]
        if len(cov) == 0 or len(unc) == 0:
            return np.nan
        return cov.mean() - unc.mean()
    diffs = m.groupby("d").apply(_g, include_groups=False).dropna()
    if len(diffs) == 0:
        return None
    mean = float(diffs.mean())
    sd = float(diffs.std(ddof=1)) if len(diffs) > 1 else 0.0
    t = mean / sd * np.sqrt(len(diffs)) if sd > 0 else 0.0
    return {"mem": round(mean, 5), "t": round(t, 2), "n_days": int(len(diffs))}


def compare(name, df_code, df_date, fwd_arr, ev_code, ev_date_int, ev_val,
            cov_threshold=None):
    """before(side=left) vs after(side=right) → 覆盖 / ΔIC / Δ会员效应。

    cov_threshold: 若非 None, 覆盖=因子值>cov_threshold(用于 rating_upgrade 的 0/1 事件计数因子);
                   否则覆盖=因子非 NaN(前向填充稀疏因子)。
    """
    td = np.array(sorted(set(df_date)))
    res = {}
    for side in ("left", "right"):
        pos = np.searchsorted(td, ev_date_int, side=side)
        pos = np.minimum(pos, len(td) - 1)
        sig = td[pos]
        f = asof_fill(df_code, df_date, ev_code, sig, ev_val)
        if cov_threshold is None:
            covered = ~np.isnan(f)
            cov_frac = float(covered.mean())
        else:
            covered = f > cov_threshold
            cov_frac = float(covered.mean())
        ic = daily_ic(df_date, fwd_arr, f)
        mem = membership_effect(df_date, fwd_arr, covered)
        res[side] = {"f": f, "covered": covered, "cov_frac": cov_frac, "ic": ic, "mem": mem}

    fb, fa = res["left"]["f"], res["right"]["f"]
    n_total = int((~np.isnan(fb) | ~np.isnan(fa)).sum())
    diff = ~np.isclose(fb, fa, equal_nan=True)
    n_diff = int(diff.sum())

    print(f"\n### {name}", flush=True)
    print(f"  n_diff={n_diff}  pct_diff={n_diff / n_total if n_total else 0:.5%}  (有效行 n={n_total})",
          flush=True)
    print(f"  覆盖   before={res['left']['cov_frac']:.4%}  after={res['right']['cov_frac']:.4%}",
          flush=True)
    if res["left"]["ic"] and res["right"]["ic"]:
        ib, ia = res["left"]["ic"], res["right"]["ic"]
        print(f"  IC     before={ib['ic']:+.5f}(t={ib['t']:+.2f})  after={ia['ic']:+.5f}(t={ia['t']:+.2f})  "
              f"ΔIC={ia['ic'] - ib['ic']:+.5f}", flush=True)
    if res["left"]["mem"] and res["right"]["mem"]:
        mb, ma = res["left"]["mem"], res["right"]["mem"]
        print(f"  会员效应 before={mb['mem']:+.5f}(t={mb['t']:+.2f})  after={ma['mem']:+.5f}(t={ma['t']:+.2f})  "
              f"Δ会员={ma['mem'] - mb['mem']:+.5f}", flush=True)
    return res


def non_trading_share(event_dates_int, trading_set, label):
    """事件日落在非交易日的比例(该比例越高, side=left 越不造成前视——因为非交易日公告 side=left 本就映射次日)。"""
    arr = np.asarray(event_dates_int)
    arr = arr[~np.isnan(arr.astype(float))]
    n = len(arr)
    if n == 0:
        print(f"  {label}: 无事件", flush=True)
        return
    n_nt = sum(1 for d in arr if int(d) not in trading_set)
    print(f"  {label}: n={n}  非交易日={n_nt} ({n_nt / n:.2%})  交易日(前视高危)={n - n_nt} ({(n - n_nt) / n:.2%})",
          flush=True)


def main():
    t0 = time.time()
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")

    print("加载 close(qfq) + fwd...", flush=True)
    df = pd.read_sql_query("SELECT code, date, close FROM stock_daily_qfq WHERE close>0", c)
    df = df[~df["code"].str.startswith(("5", "1"))].reset_index(drop=True)
    df = df.sort_values(["code", "date"]).reset_index(drop=True)
    df["date_int"] = df["date"].apply(to_int)
    df["fwd"] = df.groupby("code", sort=False)["close"].shift(-H) / df["close"] - 1.0
    df = df.drop(columns=["close"])
    df = df[df["fwd"].notna()].reset_index(drop=True)
    print(f"df {len(df)} 行, {df['code'].nunique()} 只, {time.time() - t0:.0f}s", flush=True)

    df_code = df["code"].to_numpy()
    df_date = df["date_int"].to_numpy()
    fwd_arr = df["fwd"].to_numpy()
    trading_set = set(df["date_int"].unique())

    # ── 1.1a analyst_rating (analyst_score) + smart_analyst 的 bull 分量 ──
    ar = pd.read_sql_query(
        "SELECT code, report_date, rating_score, max_price FROM analyst_rating", c)
    ar = ar.dropna(subset=["rating_score", "max_price"], how="all")
    ar = (ar.groupby(["code", "report_date"], as_index=False)
            .agg(analyst_score=("rating_score", "mean"), analyst_tp=("max_price", "mean")))
    ar["rd_int"] = ar["report_date"].apply(to_int)
    compare("analyst_score → analyst_rating(low) + smart_analyst bull 分量",
            df_code, df_date, fwd_arr,
            ar["code"].to_numpy(), ar["rd_int"].to_numpy(), ar["analyst_score"].to_numpy())

    # ── 1.1b analyst_upside (analyst_tp) ──
    compare("analyst_tp → analyst_upside(high, 分子)",
            df_code, df_date, fwd_arr,
            ar["code"].to_numpy(), ar["rd_int"].to_numpy(), ar["analyst_tp"].to_numpy())

    # ── 1.1c holder_change ──
    hold = pd.read_sql_query("SELECT code, ann_date, end_date, holder_num FROM holder_number", c)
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

    # ── 1.1d rating_upgrade (upgrade rolling5, 0/1 事件计数) ──
    rc = pd.read_sql_query(
        "SELECT code, report_date, rating_change FROM analyst_rating "
        "WHERE rating_change IN ('调高','调低')", c)
    rc["upgrade"] = (rc["rating_change"] == "调高").astype(int)
    rc = rc[rc["upgrade"] == 1]
    rc["rd_int"] = rc["report_date"].apply(to_int)
    td = np.array(sorted(set(df_date)))
    up_res = {}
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
        roll = m.groupby("code", sort=False)["up"].transform(lambda s: s.rolling(5, min_periods=1).sum())
        covered = roll > 0
        ic = daily_ic(df_date, fwd_arr, roll.to_numpy())
        mem = membership_effect(df_date, fwd_arr, covered.to_numpy())
        up_res[side] = {"roll": roll.to_numpy(), "covered": covered.to_numpy(),
                        "cov_frac": float(covered.mean()), "ic": ic, "mem": mem}
    fb, fa = up_res["left"]["roll"], up_res["right"]["roll"]
    diff = ~np.isclose(fb, fa, equal_nan=True)
    print(f"\n### upgrade(rolling5>0) → rating_upgrade(high)  [覆盖=近期有调高]", flush=True)
    print(f"  n_diff={int(diff.sum())}  (n={len(fb)})", flush=True)
    print(f"  覆盖   before={up_res['left']['cov_frac']:.4%}  after={up_res['right']['cov_frac']:.4%}",
          flush=True)
    if up_res["left"]["ic"] and up_res["right"]["ic"]:
        ib, ia = up_res["left"]["ic"], up_res["right"]["ic"]
        print(f"  IC     before={ib['ic']:+.5f}(t={ib['t']:+.2f})  after={ia['ic']:+.5f}(t={ia['t']:+.2f})  "
              f"ΔIC={ia['ic'] - ib['ic']:+.5f}", flush=True)
    if up_res["left"]["mem"] and up_res["right"]["mem"]:
        mb, ma = up_res["left"]["mem"], up_res["right"]["mem"]
        print(f"  会员效应 before={mb['mem']:+.5f}(t={mb['t']:+.2f})  after={ma['mem']:+.5f}(t={ma['t']:+.2f})  "
              f"Δ会员={ma['mem'] - mb['mem']:+.5f}", flush=True)

    # ── 2. rating_upgrade(after=正确 PIT) × 资金流追高 Top20% 重叠率 ──
    print(f"\n### 2. rating_upgrade × 资金流追高 Top20%(main_net rolling5 横截面 top20%)", flush=True)
    mf = pd.read_sql_query(
        "SELECT symbol AS code, date, main_net FROM money_flow_daily", c)
    mf["date_int"] = mf["date"].apply(to_int)
    mf = mf.dropna(subset=["main_net"])
    mf = mf.sort_values(["code", "date_int"]).reset_index(drop=True)
    mf["flow5"] = mf.groupby("code", sort=False)["main_net"].transform(
        lambda s: s.rolling(5, min_periods=1).mean())
    # 每日 top20%(在 flow5 非空的股票内)
    mf["rank"] = mf.groupby("date_int")["flow5"].transform(
        lambda s: s.rank(pct=True, method="average"))
    mf["flow_top20"] = mf["rank"] >= 0.80

    up_active = up_res["right"]["covered"].astype(bool)  # 正确 PIT 的 upgrade 覆盖
    base = pd.DataFrame({"code": df_code, "date": df_date, "up": up_active})
    m = base.merge(mf[["code", "date_int", "flow_top20", "flow5", "main_net"]],
                   left_on=["code", "date"], right_on=["code", "date_int"], how="left")
    up_rows = m[m["up"]].dropna(subset=["flow_top20"])
    all_rows = m.dropna(subset=["flow_top20"])
    if len(up_rows):
        overlap = float(up_rows["flow_top20"].mean())
        baseline = float(all_rows["flow_top20"].mean())
        n_up = int(len(up_rows))
        print(f"  upgrade 活跃样本={n_up}  其中落入资金流 top20% 的比例={overlap:.2%}  (全市场基线={baseline:.2%})",
              flush=True)
        print(f"  upgrade 活跃股的 flow5 均值={up_rows['flow5'].mean():+.2f}%  全市场 flow5 均值={all_rows['flow5'].mean():+.2f}%",
              flush=True)
        # Spearman(upgrade rolling5 vs flow5) 作参考
        j = pd.DataFrame({"up": m["up"].astype(float), "flow": m["flow5"]}).dropna()
        if len(j) > 100:
            sp = j["up"].corr(j["flow"], method="spearman")
            print(f"  Spearman(upgrade_roll5, main_net_flow5)={sp:+.4f}  (n={len(j)})", flush=True)
    else:
        print("  upgrade 活跃样本与资金流无交集, 无法算重叠率", flush=True)

    # ── 3. 非交易日比例扩至分析师/股东户数 ──
    print(f"\n### 3. 盘后事件因子非交易日比例(事件日落在非交易日的占比)", flush=True)
    non_trading_share(ar["rd_int"].to_numpy(), trading_set, "analyst_rating.report_date")
    non_trading_share(hold["ann_int"].to_numpy(), trading_set, "holder_number.ann_date")
    # 调高/调低报告日(与分析师共用 report_date, 单独报口径)
    rcd = pd.read_sql_query(
        "SELECT report_date FROM analyst_rating WHERE rating_change IN ('调高','调低')", c)
    non_trading_share(rcd["report_date"].apply(to_int).to_numpy(), trading_set, "rating_change(调高/调低).report_date")

    print(f"\n总耗时 {time.time() - t0:.0f}s", flush=True)
    c.close()


if __name__ == "__main__":
    main()
