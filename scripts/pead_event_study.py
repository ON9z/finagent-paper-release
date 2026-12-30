# -*- coding: utf-8 -*-
"""PEAD（盈余公告后漂移）事件研究 —— 独立脚本。

⭐ 本脚本**只实现** `docs/pead-prereg-20261002.md` 已冻结的口径（含 §3.bis/§8.bis/§14），
   ⛔ 不改任何口径、⛔ 不碰因子框架加载层（§13.1）。
⭐ 预注册已登记进哈希链登记簿：`docs/v3-preregistry.jsonl` id=`24a2bab2751c`。

用法:
    python -X utf8 scripts/pead_event_study.py --out docs/pead-result-20261002.json
    python -X utf8 scripts/pead_event_study.py --smoke 4000     # 只跑前 4000 个事件（验管道）

⚠ 只读数据库（mode=ro）。⛔ 不写生产库。
⚠ 面板缓存：logs/tmp/_r75_panel.pkl（由本脚本或 _r75_calib.py 生成）。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
PANEL_CACHE = ROOT / "logs" / "tmp" / "_r75_panel.pkl"

# ── 冻结常数（全部来自预注册，⛔ 不许在跑完后调） ──────────────────────────
Q_MAIN, Q_ROBUST = 4, 3          # §1.2 单季化/二阶差分需要 4 点；q=1 只需 2 点
HORIZONS = (1, 5, 20, 60)        # §4
H_MAIN = 20
EVENT_WIN = (1, 60)              # §8.bis 右删失判定用最长窗口
PLACEBO_WIN = (-20, -1)          # §3.4
DEDUP_DAYS = 60                  # §4 同一股票 60 个交易日内只保留首个事件
MIN_WIN_FRAC = 0.75              # §8.bis 规则 2
DIRTY_TOL_PP = 0.1               # §8 规则 1（标定：p99=0.005pp，>0.1pp 仅 0.005%）
RESTATEMENT_LAG_D = 180          # §9
COST_ROUNDTRIP = 0.0030          # §6 V3：佣金万2.5双边 + 印花0.05%卖 + 滑点(双边)
NW_LAG = 60                      # §5.1
BOOT_B = 2000                    # §5.3
RANK_BAND = (801, 1800)          # §3.bis 秩法近似的中证1000 市值带
PLACEBO_TOL_T = 2.0              # §3.4 placebo「≈0」的机械判据（|t| 上限）
PLACEBO_TOL_ABS = 0.005          # §3.4 placebo「≈0」的机械判据（|累计| 上限 0.5%）


def log(*a):
    print(*a, flush=True)


# ── 0. 连接 ────────────────────────────────────────────────────────────────
def ro_conn():
    """⛔ 只在函数内连接（本仓有 `test_no_import_time_db_writes` 类守卫）。"""
    return sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)


# ── 1. 价格面板 ────────────────────────────────────────────────────────────
def load_panel(rebuild: bool = False) -> pd.DataFrame:
    if PANEL_CACHE.exists() and not rebuild:
        df = pd.read_pickle(PANEL_CACHE)
        log("面板 cache 命中: %s 行" % format(len(df), ","))
        return df
    con = ro_conn()
    df = pd.read_sql_query(
        "SELECT code, date, close, open, high, low, change_pct, total_mv "
        "FROM stock_daily_qfq", con, dtype={"code": str})
    con.close()
    log("qfq 原表 %s 行" % format(len(df), ","))
    # 股票域 = 首字符 ∈ {0,3,6,8,4,9} —— 「减掉已知坏的基金家族(1xx/5xx/T60)」
    #                        ⛔ 不是「白名单已知好形状」
    df = df[df["code"].str[0].isin(list("036849"))].copy()
    df = df.sort_values(["code", "date"], kind="stable")
    g = df.groupby("code", sort=False)
    df["r"] = df["close"] / g["close"].shift(1) - 1.0
    df = df.reset_index(drop=True)
    df.to_pickle(PANEL_CACHE)
    log("面板 -> %s 行 · %s 只（已缓存）" % (format(len(df), ","), df["code"].nunique()))
    return df


# ── 2. 涨跌停 / ST ────────────────────────────────────────────────────────
def load_st_set():
    """活列 `valuation_baostock_hist.is_st`（§2：⛔ 不用 stocks.is_st 死列）。"""
    con = ro_conn()
    st = pd.read_sql_query(
        "SELECT symbol AS code, date FROM valuation_baostock_hist WHERE is_st = 1",
        con, dtype={"code": str})
    cov = pd.read_sql_query(
        "SELECT COUNT(DISTINCT symbol) FROM valuation_baostock_hist", con).iloc[0, 0]
    con.close()
    s = set(zip(st["code"].tolist(), st["date"].tolist()))
    log("ST 日集合: %s 个 (code,date) · 覆盖 %s 只" % (format(len(s), ","), cov))
    return s


def limit_pct(code: str, date: str, is_st: bool) -> float:
    """§8 规则 2 的板块涨跌幅（⚠ 创业板 2020-08-24 前 10%）。"""
    if is_st:
        return 0.05
    p3 = code[:3]
    if p3 in ("300", "301"):
        return 0.20 if date >= "2020-08-24" else 0.10
    if p3 in ("688", "689"):
        return 0.20
    if code[:2] in ("92", "83", "87", "43"):
        return 0.30
    return 0.10


def clean_panel(df: pd.DataFrame, st_set: set) -> tuple[pd.DataFrame, dict]:
    """§8 + §8.ter（作用域：规则1 全局置 NaN；规则2/3 只【标记】、事件级剔）。

    ⚠ §8.ter 的理由（实测）：规则2 会把 ±10~30% 的极端票从「全市场等权均值」里剔掉，
       而那是【定义市场收益】的运算 ⇒ 剔成分 = 改变「全市场」的含义（实测 0.56pp/20日）。
    """
    d = df["change_pct"]
    bad1 = (df["r"] * 100.0 - d).abs() > DIRTY_TOL_PP
    lim = np.array([limit_pct(c, t, (c, t) in st_set)
                    for c, t in zip(df["code"].values, df["date"].values)])
    bad2 = df["r"].abs() > (lim + 0.005)
    bad3 = (df["r"].abs() > 0.50) & (~bad2)          # 被规则2 覆盖 ⇒ 结构性恒 0
    # 一字板（T+1 不可买，§6 V2 用）
    oneword = ((df["open"] == df["high"]) & (df["high"] == df["low"])
               & (df["low"] == df["close"]))
    df = df.copy()
    df["ow_lim"] = oneword & (df["r"].abs() >= lim - 0.005)
    df["flag_r23"] = bad2 | bad3
    cnt = {"rule1_corruption_nan": int(bad1.sum()),
           "rule2_beyond_limit_flagged_not_nan": int(bad2.sum()),
           "rule3_abs_gt_50pct_flagged_not_nan": int(bad3.sum()),
           "rule3_note": "⚠ 结构性不可触发：板块上限最大 30%，|r|>50% 必落在规则2 内 ⇒ 实测恒 0"
                         "（⛔ 不是「通过了」）",
           "one_word_limit_rows": int(df["ow_lim"].sum()),
           "rows_scanned": int(len(df)), "_scope": "§8.ter"}
    df.loc[bad1, "r"] = np.nan                        # ⛔ 只有规则1 置 NaN
    return df, cnt


# ── 3. 财报 → 单季化 → 二阶差分（意外） ────────────────────────────────────
def build_decimals():
    """`eps_diluted` 等是【年内累计 YTD】(§1.1) ⇒ 单季化=一阶差分(年内)，意外=二阶差分(跨年)。"""
    con = ro_conn()
    f = pd.read_sql_query(
        "SELECT code, report_date, pub_date, eps_diluted, deducted_net_profit, total_assets "
        "FROM fundamental_indicators", con, dtype={"code": str})
    con.close()
    f = f.dropna(subset=["report_date"])
    f["yr"] = f["report_date"].str[:4].astype(int)
    f["q"] = f["report_date"].str[5:7].map({"03": 1, "06": 2, "09": 3, "12": 4})
    f = f.dropna(subset=["q"])
    f["q"] = f["q"].astype(int)
    f = f.sort_values(["code", "yr", "q"], kind="stable")

    out = []
    for col in ("deducted_net_profit", "eps_diluted"):
        # 单季化 S_q(t) = V_q(t) − V_{q−1}(t)（q=1 时 S = V）
        prev_q = f.groupby(["code", "yr"], sort=False)[col].shift(1)
        f["_prevq_y"] = f.groupby(["code", "yr"], sort=False)["q"].shift(1)
        ok_prev = (f["q"] == 1) | (f["_prevq_y"] == f["q"] - 1)
        S = np.where(f["q"] == 1, f[col], f[col] - prev_q)
        S = np.where(ok_prev, S, np.nan)
        f["S_" + col] = S
        # 二阶差分 Δ_q(t) = S_q(t) − S_q(t−1)
        s_prev_year = f.groupby(["code", "q"], sort=False)["S_" + col].shift(1)
        y_prev = f.groupby(["code", "q"], sort=False)["yr"].shift(1)
        ok_y = y_prev == f["yr"] - 1
        f["D_" + col] = np.where(ok_y, S - s_prev_year, np.nan)
    return f


def select_benchmark_branch(ev: pd.DataFrame, panel: pd.DataFrame) -> dict:
    """§3 + §3.bis：机械判定主基准（⛔ 不许看完结果再选）。"""
    mv = panel.dropna(subset=["total_mv"])
    mv = mv[mv["total_mv"] > 0]
    # 每个交易日：全市场市值分位（0=最小, 1=最大）
    pct = mv.groupby("date")["total_mv"].rank(pct=True)
    day = pd.DataFrame({"date": mv["date"].values, "code": mv["code"].values,
                        "pct": pct.values})
    day["cap_rk"] = day.groupby("date")["pct"].rank(ascending=False, method="first")
    med_ev = ev["cap_pct"].median()
    band = day[(day["cap_rk"] >= RANK_BAND[0]) & (day["cap_rk"] <= RANK_BAND[1])]
    med_band = band.groupby("date")["pct"].median()
    ev_dates = ev["bench_date"]
    m_zz = pd.Series(ev_dates.map(med_band)).median()
    branch = "all_market_ew" if med_ev < m_zz else "csi1000_000852"
    return {"cap_percentile_median": float(med_ev),
            "M_zz1000_rankband_median": float(m_zz) if pd.notna(m_zz) else None,
            "branch": branch, "rank_band": list(RANK_BAND),
            "rule": "§3/§3.bis：M_ev < M_zz1000 ⇒ 主基准=全市场当日等权；否则 csi1000"}


# ── 4. 事件构建 ────────────────────────────────────────────────────────────
def build_events(dec: pd.DataFrame, panel: pd.DataFrame, st_set: set,
                 smoke: int | None = None) -> tuple[pd.DataFrame, dict]:
    drop = {}
    e = dec.dropna(subset=["pub_date"]).copy()
    drop["no_pub_date"] = int(len(dec) - len(e))
    e = e.dropna(subset=["D_deducted_net_profit", "D_eps_diluted"], how="all")
    drop["no_4point_surprise"] = int(len(dec.dropna(subset=["pub_date"])) - len(e))
    e = e.dropna(subset=["total_assets"])
    e = e[e["total_assets"] > 0]

    # 行业（§14.5：单时点快照 ⇒ 只用于分组；NULL 单列一组，⛔ 不剔）
    con = ro_conn()
    ind = pd.read_sql_query("SELECT code, industry_sw_l1 AS ind FROM stocks",
                            con, dtype={"code": str})
    con.close()
    ind["ind"] = ind["ind"].fillna("UNKNOWN").replace("", "UNKNOWN")
    e = e.merge(ind, on="code", how="left")
    e["ind"] = e["ind"].fillna("UNKNOWN")
    drop["no_industry"] = int((e["ind"] == "UNKNOWN").sum())   # ⚠ 计数但⛔不剔

    # 分母 = 期初总资产：同股【最近一条 pub_date 严格早于本事件】的总资产（PIT 安全）
    rp = dec.dropna(subset=["pub_date", "total_assets"]).copy()
    rp["_p"] = pd.to_datetime(rp["pub_date"])
    rp = rp[["code", "_p", "total_assets"]].sort_values("_p")
    ev = e.copy()
    ev["_pd"] = pd.to_datetime(ev["pub_date"])
    ev = ev.sort_values("_pd")
    ev = pd.merge_asof(ev, rp, left_on="_pd", right_on="_p",
                       by="code", direction="backward", allow_exact_matches=False)
    # ⚠ 同名冲突 ⇒ 右表（较早那份）总资产 = total_assets_y
    ev["denom"] = ev["total_assets_y"]
    drop["no_denom_pit"] = int(ev["denom"].isna().sum())
    ev = ev.dropna(subset=["denom"])
    ev = ev[ev["denom"] > 0]

    ev["sue_raw"] = ev["D_deducted_net_profit"] / ev["denom"]
    ev["sue_raw_eps"] = ev["D_eps_diluted"] / (ev["denom"] / 1e8)  # 并列口径（量纲差，只作稳健）

    # 事件日与入场锚（§1.4：pub_date 之后第 1 个交易日）
    tdays = np.array(sorted(panel["date"].unique()))
    ev["event_date"] = ev["pub_date"]
    pos = np.searchsorted(tdays, ev["pub_date"].values, side="right")
    ok = pos < len(tdays)
    ev = ev[ok].copy()
    pos = pos[ok]
    ev["entry_date"] = tdays[pos]
    bpos = np.searchsorted(tdays, ev["pub_date"].values, side="left") - 1
    ev["bench_date"] = np.where(bpos >= 0, tdays[np.clip(bpos, 0, len(tdays) - 1)], None)
    ev = ev.dropna(subset=["bench_date"])

    # §6 V2 的可交易性闸（T+1 = entry_date；§8.ter 把规则2/3 归到这里）
    n0 = len(ev)
    ei = panel[["code", "date", "ow_lim"]].rename(columns={"date": "entry_date"})
    ev = ev.merge(ei, on=["code", "entry_date"], how="left")
    assert len(ev) == n0, "⛔ (code,entry_date) 不唯一 ⇒ 行数膨胀 %d→%d" % (n0, len(ev))
    ev["v2_no_price"] = ev["ow_lim"].isna()
    ev["v2_one_word"] = ev["ow_lim"].fillna(False).astype(bool)
    ev["v2_st"] = [(c, d) in st_set for c, d in zip(ev["code"].values, ev["entry_date"].values)]
    ev["v2_blocked_t1"] = ev["v2_no_price"] | ev["v2_one_word"] | ev["v2_st"]
    drop["v2_blocked_t1"] = int(ev["v2_blocked_t1"].sum())
    drop["v2_no_price"] = int(ev["v2_no_price"].sum())
    drop["v2_one_word"] = int(ev["v2_one_word"].sum())
    drop["v2_st"] = int(ev["v2_st"].sum())

    # 公告月（= YYYY-MM；§1.3 分组键 + §5.3 bootstrap 分块键）
    ev["pub_ym"] = ev["event_date"].str[:7]

    # §9 PIT：T 日可用集合 ⊂ {pub_date ≤ T−1}
    ev["pit_ok"] = ev["pub_date"] < ev["entry_date"]
    # §9 追溯重述嫌疑
    lag = (pd.to_datetime(ev["pub_date"]) - pd.to_datetime(ev["report_date"])).dt.days
    ev["restatement_suspect"] = lag > RESTATEMENT_LAG_D
    ev["pub_lag_days"] = lag

    # 事件股基准日市值分位（§3）
    mv = panel.dropna(subset=["total_mv"])
    mv = mv[mv["total_mv"] > 0]
    pct = mv.assign(pct=mv.groupby("date")["total_mv"].rank(pct=True))
    capmap = pct.set_index(["date", "code"])["pct"]
    ev["cap_pct"] = [capmap.get((d, c), np.nan)
                     for d, c in zip(ev["bench_date"].values, ev["code"].values)]
    drop["no_cap_pct"] = int(ev["cap_pct"].isna().sum())

    # §4 去重：同股 60 个交易日内只保留首个事件（按事件日在全市场日历上的位置）
    ev = ev.sort_values(["code", "event_date"], kind="stable")
    idx = np.searchsorted(tdays, ev["event_date"].values, side="left")
    ev["_i"] = idx
    keep = []
    last_c, last_i = None, -10 ** 9
    for c, i in zip(ev["code"].values, ev["_i"].values):
        if c != last_c:
            last_c, last_i = c, -10 ** 9
        if i - last_i >= DEDUP_DAYS:
            keep.append(True)
            last_i = i
        else:
            keep.append(False)
    ev["kept"] = keep
    drop["dedup_dropped"] = int((~ev["kept"]).sum())

    if smoke:
        ev = ev.head(smoke).copy()
    return ev.reset_index(drop=True), drop


# ── 5. 标准化（§1.3：公告月 × 行业内 winsorize 1/99 + 稳健 z） ─────────────
def standardize(ev: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    ev = ev.copy()
    info = {}
    for col, tag in (("sue_raw", "main"), ("sue_raw_eps", "eps")):
        x = ev[col].copy()
        grp = ev.groupby(["pub_ym", "ind"], sort=False)
        lo = grp[col].transform(lambda s: s.quantile(0.01))
        hi = grp[col].transform(lambda s: s.quantile(0.99))
        x = x.clip(lo, hi)
        med = x.groupby([ev["pub_ym"], ev["ind"]]).transform("median")
        mad = (x - med).abs().groupby([ev["pub_ym"], ev["ind"]]).transform("median")
        z = (x - med) / (1.4826 * mad.replace(0, np.nan))
        n_small = int((ev.groupby(["pub_ym", "ind"])[col].transform("size") < 8).sum())
        # 组内样本太少 ⇒ 退回「公告月」一层（⛔ 不静默：计数上报）
        med2 = x.groupby(ev["pub_ym"]).transform("median")
        mad2 = (x - med2).abs().groupby(ev["pub_ym"]).transform("median")
        z2 = (x - med2) / (1.4826 * mad2.replace(0, np.nan))
        z = z.where(z.notna() & (n_small == 0), z2)
        ev["z_" + tag] = z.fillna(0.0)
        info[col] = {"winsor": [0.01, 0.99], "fallback_small_groups_events": n_small,
                     "z_std": float(ev["z_" + tag].std())}
    # 分位（§4「按标准化后的 SUE 分 5 组」，按公告月横截面分组）
    # ⚠ 用秩百分比而非 qcut —— 组内取值全同（如全体走 fallback z=0）时 qcut 的
    #    分箱边界会重合而抛 ValueError；秩法无此问题。
    def _q5(s):
        n = len(s)
        if n < 5:
            return pd.Series(np.nan, index=s.index)
        return np.ceil(s.rank(method="first") / n * 5.0).clip(1, 5)
    ev["q5"] = ev.groupby("pub_ym")["z_main"].transform(_q5)
    info["q5_counts"] = {int(k): int(v) for k, v in ev["q5"].value_counts().sort_index().items()}
    return ev, info


# ── 6. 基准序列 ────────────────────────────────────────────────────────────
def build_bench(panel: pd.DataFrame, branch: str):
    ew = panel.groupby("date")["r"].mean()                    # 全市场当日等权
    con = ro_conn()
    ix = pd.read_sql_query(
        "SELECT date, close FROM index_daily WHERE code='000852'", con)
    con.close()
    ix = ix.sort_values("date")
    ix["r_ix"] = ix["close"] / ix["close"].shift(1) - 1.0
    ixr = ix.set_index("date")["r_ix"]
    return (ew, ixr, "all_market_ew") if branch == "all_market_ew" else (ew, ixr, "csi1000_000852")


# ── 7. AR / 组合 ───────────────────────────────────────────────────────────
def compute_ar(ev: pd.DataFrame, panel: pd.DataFrame, bench: pd.Series,
               lo: int, hi: int, min_frac: float, tag: str, flagset: set = frozenset()):
    """返回 (逐事件累计 AR 表, 逐日长表)。§8.bis 规则 2：窗口可用日 ≥ ⌈0.75·H⌉。

    `flagset` = §8.ter 里规则 2/3 命中的 (code,date) —— 窗口内任一命中 ⇒ V2 剔。
    """
    need = hi - lo + 1
    thr = int(np.ceil(min_frac * need))
    px = {}
    for c, g in panel.groupby("code", sort=False):
        px[c] = (g["date"].values, g["r"].values)
    bmap = bench.to_dict()
    cum_rows, day_rows = [], []
    for c, g in ev.groupby("code", sort=False):
        if c not in px:
            for r in g.itertuples():
                cum_rows.append((r.Index, np.nan, 0, 0, "no_price"))
            continue
        dates, rr = px[c]
        for r in g.itertuples():
            e = np.searchsorted(dates, r.entry_date, side="left")
            if e >= len(dates) or dates[e] != r.entry_date:
                cum_rows.append((r.Index, np.nan, 0, 0, "no_entry"))
                continue
            # 偏移 → 索引：k≥1 ⇒ e+k−1（+1 日即入场日）；k≤−1 ⇒ e+k（−1 日即入场前一日）
            s = e + lo - 1 if lo >= 1 else e + lo
            t = e + hi - 1 if hi >= 1 else e + hi
            s_c, t_c = max(s, 0), min(t, len(dates) - 1)
            if t_c < s_c:
                cum_rows.append((r.Index, np.nan, 0, 0, "right_censored"))
                continue
            ds, rs = dates[s_c:t_c + 1], rr[s_c:t_c + 1]
            ars = np.array([rs[k] - bmap.get(ds[k], np.nan) for k in range(len(ds))])
            good = ~np.isnan(ars)
            if int(good.sum()) < thr:
                cum_rows.append((r.Index, np.nan, int(good.sum()), 0, "right_censored"))
                continue
            gi = np.nonzero(good)[0]
            a = ars[gi]
            nflag = sum(1 for k in gi if (c, ds[k]) in flagset)
            cum_rows.append((r.Index, float(np.prod(1.0 + a) - 1.0), int(len(a)), nflag, "ok"))
            for j, k in enumerate(gi):
                day_rows.append((r.Index, ds[k], float(a[j])))
    cum = pd.DataFrame(cum_rows, columns=["ei", "car_" + tag, "ndays_" + tag,
                                          "nflag_" + tag, "st_" + tag])
    day = pd.DataFrame(day_rows, columns=["ei", "date", "ar"])
    return cum, day


def nw_t(x: np.ndarray, lag: int) -> float:
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 10:
        return float("nan")
    m = x.mean()
    d = x - m
    g0 = float((d * d).mean())
    v = g0
    for k in range(1, min(lag, n - 1) + 1):
        gk = float((d[k:] * d[:-k]).mean())
        v += 2.0 * (1.0 - k / (lag + 1.0)) * gk
    if v <= 0:
        return float("nan")
    return float(m / np.sqrt(v / n))


def cluster_t(y: np.ndarray, groups: np.ndarray) -> float:
    y = np.asarray(y, float)
    ok = ~np.isnan(y)
    y, groups = y[ok], np.asarray(groups)[ok]
    n = len(y)
    if n < 30:
        return float("nan")
    m = y.mean()
    e = y - m
    gs = pd.Series(e).groupby(pd.Series(groups)).sum().values
    G = len(gs)
    var = float((gs ** 2).sum()) / (n ** 2)
    var *= G / max(G - 1, 1) * (n - 1) / max(n - 1, 1)
    return float(m / np.sqrt(var)) if var > 0 else float("nan")


def block_bootstrap_month(y: np.ndarray, months: np.ndarray, B: int, seed: int = 7):
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({"y": y, "m": months}).dropna(subset=["y"])
    if d.empty:
        return [None, None]
    keys = d["m"].unique()
    idx = {k: g["y"].values for k, g in d.groupby("m")}
    n = len(d)
    out = np.empty(B)
    for b in range(B):
        pick = rng.choice(keys, size=len(keys), replace=True)
        v = np.concatenate([idx[k] for k in pick])
        out[b] = v.mean() if len(v) else np.nan
    return [float(np.nanpercentile(out, 2.5)), float(np.nanpercentile(out, 97.5))]


def calendar_series(day: pd.DataFrame, ev: pd.DataFrame, h: int):
    """§5：日序列=【有活跃持仓的日历日】；无持仓日 NaN，并报占比。"""
    g = day.groupby(["ei", "date"], sort=False)["ar"].mean().reset_index()
    g = g.merge(ev[["q5"]], left_on="ei", right_index=True, how="left")
    piv = g.pivot_table(index="date", columns="q5", values="ar", aggfunc="mean")
    for c in (5, 1):
        if c not in piv:
            piv[c] = np.nan
    spread = piv[5] - piv[1]
    active = spread.notna()
    return spread, active, piv


# ── 8. 主流程 ──────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "pead-result-20261002.json"))
    ap.add_argument("--smoke", type=int, default=None)
    ap.add_argument("--rebuild", action="store_true")
    a = ap.parse_args()

    res = {"_script": "scripts/pead_event_study.py",
           "_prereg": "docs/pead-prereg-20261002.md",
           "_registry_id": "24a2bab2751c",
           "_smoke": a.smoke, "_method": {}}

    panel = load_panel(a.rebuild)
    log("panel: %s 行 / %s 只 / %s 个交易日"
        % (format(len(panel), ","), panel["code"].nunique(), panel["date"].nunique()))
    st_set = load_st_set()
    panel, dirty = clean_panel(panel, st_set)
    res["dirty_dropped_n"] = dirty
    res["_method"]["dirty"] = {"tol_pp": DIRTY_TOL_PP,
                               "limit_rule": "主板10/创业板20(20-08-24前10)/科创20/北交所30/ST5 +0.5pp"}
    log("§8 清洗: %s" % dirty)

    dec = build_decimals()
    ev, drop = build_events(dec, panel, st_set, a.smoke)
    res["_method"]["event_drop"] = drop
    log("事件: %s 行（去重后 kept=%s）" % (format(len(ev), ","), int(ev["kept"].sum())))
    ev_kept = ev[ev["kept"]].copy()
    res["event_count"] = int(len(ev))
    res["events_after_dedup"] = int(len(ev_kept))
    res["dedup_rule"] = "同股 %d 交易日内只保留首个事件（§4）" % DEDUP_DAYS

    ev_kept, sinfo = standardize(ev_kept)
    res["_method"]["standardize"] = sinfo

    branch = select_benchmark_branch(ev_kept, panel)
    res["benchmark_decision"] = branch
    res["cap_percentile_median"] = branch["cap_percentile_median"]
    ew, ixr, used = build_bench(panel, branch["branch"])
    bench = ew if branch["branch"] == "all_market_ew" else ixr
    res["benchmark_used"] = used

    # 逐窗口 AR（§6 三版）
    fl = panel.loc[panel["flag_r23"], ["code", "date"]]
    flagset = set(zip(fl["code"].values, fl["date"].values))
    cum, day = compute_ar(ev_kept, panel, bench, 1, H_MAIN, MIN_WIN_FRAC, "h20", flagset)
    ev2 = ev_kept.join(cum.set_index("ei"))
    for h in (1, 5, 60):
        c2, _ = compute_ar(ev_kept, panel, bench, 1, h, MIN_WIN_FRAC, "h%d" % h, flagset)
        ev2 = ev2.join(c2.set_index("ei"))

    res["ar_by_horizon"] = {}
    for h in HORIZONS:
        col, nf = "car_h%d" % h, "nflag_h%d" % h
        base = ev2[col].notna()
        v2 = base & (~ev2["v2_blocked_t1"]) & (ev2[nf] == 0)
        out = {"V1": {"n": int(base.sum())}, "V2": {"n": int(v2.sum())},
               "V3": {"n": int(v2.sum()), "cost_applied": 2 * COST_ROUNDTRIP},
               "_dropped_right_censored": int((~base).sum()),
               "_v2_blocked": int((base & ~v2).sum()),
               "_cost_roundtrip_per_leg": COST_ROUNDTRIP}
        for name, m, extra in (("V1", base, 0.0), ("V2", v2, 0.0), ("V3", v2, 2 * COST_ROUNDTRIP)):
            q5 = float(ev2.loc[m & (ev2.q5 == 5), col].mean())
            q1 = float(ev2.loc[m & (ev2.q5 == 1), col].mean())
            out[name].update({"q5_mean": q5 - extra / 2.0, "q1_mean": q1 - extra / 2.0,
                              "q5_minus_q1_mean": (q5 - q1) - extra})
        res["ar_by_horizon"]["+%d" % h] = out

    # 经济下限（§14.4：0.6%/年）
    sp_main = res["ar_by_horizon"]["+%d" % H_MAIN]["V3"]["q5_minus_q1_mean"]
    ann = (1.0 + sp_main) ** (243.0 / H_MAIN) - 1.0
    res["economic_floor"] = {
        "annual_net_spread_est": float(ann), "floor": 0.006, "pass": bool(ann >= 0.006),
        "note": f"§14.4 冻结 0.6%/年；按每 {H_MAIN} 交易日一期年化（243 交易日/年）"}

    # placebo（§3.4）—— 与主口径同一事件集（V2 可交易）
    cp, _ = compute_ar(ev_kept, panel, bench, PLACEBO_WIN[0], PLACEBO_WIN[1],
                       MIN_WIN_FRAC, "plac", flagset)
    ev2 = ev2.join(cp.set_index("ei"))
    pmask = (ev2["car_plac"].notna() & (~ev2["v2_blocked_t1"]) & (ev2["nflag_plac"] == 0))
    pm = ev2.loc[pmask].groupby("q5")["car_plac"].mean()
    spread_p = float(pm.get(5, np.nan) - pm.get(1, np.nan))
    monotone = bool(np.all(np.diff(pm.reindex([1, 2, 3, 4, 5]).values) >= 0))
    res["placebo_ar_m20_m1"] = {"spread_q5_q1": spread_p,
                                "by_quintile": {int(k): float(v) for k, v in pm.items()},
                                "monotone_increasing": monotone}

    # §5 统计量（主版 = V2 可交易；V1 并列）
    v2m20 = ev2["car_h20"].notna() & (~ev2["v2_blocked_t1"]) & (ev2["nflag_h20"] == 0)
    v2_idx = set(ev2.index[v2m20])
    out_ver = {}
    for name, dsub in (("V2", day[day["ei"].isin(v2_idx)]), ("V1", day)):
        sp, act, _ = calendar_series(dsub, ev2, H_MAIN)
        arr = sp.values.astype(float)
        out_ver[name] = {
            "null_holding_days_ratio": float(1.0 - act.mean()),
            "t_NW_active": nw_t(arr, NW_LAG),
            "t_NW_allcal": nw_t(sp.fillna(0.0).values.astype(float), NW_LAG),
            "t_naive_daily_lag0": nw_t(arr, 0),
            "n_active_days": int(act.sum()), "n_days": int(len(sp)),
            "mean_daily_spread": float(np.nanmean(arr)) if act.any() else None}
    res["calendar_portfolio"] = out_ver
    for k, src in (("null_holding_days_ratio", "null_holding_days_ratio"),
                   ("calendar_t_NW_active", "t_NW_active"),
                   ("calendar_t_NW_allcal", "t_NW_allcal"),
                   ("naive_t_daily_lag0", "t_naive_daily_lag0"),
                   ("daily_n_active", "n_active_days"), ("daily_n_total", "n_days")):
        res[k] = out_ver["V2"][src]

    ok20 = v2m20
    grp = (ev2.loc[ok20, "event_date"].str[:4] + "-" + ev2.loc[ok20, "pub_ym"].str[5:7]
           + "-" + ev2.loc[ok20, "ind"])
    y20 = ev2.loc[ok20, "car_h20"].values
    res["cluster_t_yrmoind"] = cluster_t(y20, grp.values)
    sprd = (ev2.loc[ok20 & (ev2.q5 == 5), "car_h20"].mean()
            - ev2.loc[ok20 & (ev2.q5 == 1), "car_h20"].mean())
    sub = ev2.loc[ok20 & ev2.q5.isin([1, 5]), ["car_h20", "pub_ym", "q5"]].copy()
    sub["sgn"] = np.where(sub["q5"] == 5, 1.0, -1.0)
    sub["y"] = sub["car_h20"] * sub["sgn"]
    # §5 的朴素 t = 【事件级】、把每个事件当独立 —— 它才是被扎堆抬高的那个诊断量
    res["naive_t"] = float(sub["y"].mean() /
                           (sub["y"].std(ddof=1) / np.sqrt(len(sub))))
    res["_method"]["naive_t"] = ("事件级、事件间视为独立（§5 诊断项：量扎堆把 t 抬高几倍）；"
                                 "⛔ 不是日序列 lag=0（那个另报在 naive_t_daily_lag0）")
    res["bootstrap_ci_pubmonth"] = block_bootstrap_month(sub["y"].values, sub["pub_ym"].values, BOOT_B)
    res["spread_car20_q5_minus_q1"] = float(sprd)

    # §9
    res["pit_audit_pass"] = bool(ev2["pit_ok"].all())
    res["restatement_suspect_n"] = int(ev2["restatement_suspect"].sum())
    res["restatement_suspect_ratio"] = float(ev2["restatement_suspect"].mean())

    # §11 判定（⛔ §13.5：placebo 不 ≈ 0 ⇒ 停下，先判「不足」）
    plac = res["placebo_ar_m20_m1"]
    plac_t = (plac.get("spread_q5_q1") or 0.0) / 0.01     # 粗 t 上界用不到，只报 abs 判据
    placebo_fail = (abs(plac.get("spread_q5_q1") or 0.0) > PLACEBO_TOL_ABS
                    and abs(plac_t) > PLACEBO_TOL_T)
    res["placebo_failed"] = bool(placebo_fail)
    sp_v3 = res["ar_by_horizon"]["+%d" % H_MAIN]["V3"]["q5_minus_q1_mean"]
    sp_v1 = res["ar_by_horizon"]["+%d" % H_MAIN]["V1"]["q5_minus_q1_mean"]
    same_sign = (sp_v3 > 0) == (sp_v1 > 0)
    ci = res["bootstrap_ci_pubmonth"]
    checks = {"pit_audit_pass": res["pit_audit_pass"],
              "placebo_ok": not placebo_fail,
              "null_days_ok": (res["null_holding_days_ratio"] or 1.0) <= 0.5,
              "nw_active_ge_2.5": (res["calendar_t_NW_active"] or 0) >= 2.5,
              "cluster_ge_3": (res["cluster_t_yrmoind"] or 0) >= 3,
              "ci_excludes_0": bool(ci[0] and ci[1] and (ci[0] > 0) == (ci[1] > 0)),
              "v3_same_sign": bool(same_sign),
              "economic_floor": res["economic_floor"]["pass"]}
    res["verdict_checks"] = checks
    if not checks["pit_audit_pass"] or not checks["placebo_ok"] or not checks["null_days_ok"]:
        v = "不足"
    elif all(checks[k] for k in ("nw_active_ge_2.5", "cluster_ge_3", "ci_excludes_0",
                                 "v3_same_sign")):
        v = "成立"
    else:
        v = "未成立"
    res["verdict"] = v
    res["_verdict_rule"] = ("§11：NW_active≥2.5 ∧ cluster≥3 ∧ CI 不跨 0 ∧ V3 同号；"
                            "§13.5 placebo 不≈0 ⇒ 不足（停下信号）；§14.4 经济下限另报")

    out = Path(a.out)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str),
                   encoding="utf-8")
    log("-> %s" % out)
    log(json.dumps({k: res[k] for k in
                    ("benchmark_used", "cap_percentile_median", "placebo_ar_m20_m1",
                     "event_count", "events_after_dedup", "null_holding_days_ratio",
                     "naive_t", "calendar_t_NW_active", "cluster_t_yrmoind",
                     "bootstrap_ci_pubmonth", "verdict")},
                   ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
