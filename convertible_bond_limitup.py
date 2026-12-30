"""Variant C v2: 正股涨停 → 可转债 T+0 日内套利 诚实回测(幸存者修正 + 8闸加固)。

v2 相对 v1 的修正(响应 8 点 review):
  [G1 幸存者] 宇宙改用 tushare cb_basic 全量(含已退市816只), 不再用 akshare 存续列表。
      窗口内退市221只(171强赎+50到期)漏掉905涨停事件 → 现全部纳入。
      可交易性由"实际日线数据"决定(T+1有成交才算), 不靠 delist_date 猜。
  [G2 市场控制] 双重差分: 超额 = (事件r - 该债非事件均值) - (当日全债均值 - 全债非事件均值)。
  [G3 成本] 往返佣金 万0.5(1bp)/万1(2bp), 免印花税。成交量约束=min_volume。
  [G4 临停] 标记 high >= 前收*1.19 的"触板/临停"事件(日线近似, 分钟缺历史)。
  [G5 分层] 涨停质量: seal_time(早封/中封/尾盘/一字) + break_count(炸板)。
      溢价率时点分层→v3(需T+1开盘正股价+历史转股价, 现转股价仅current)。
  [G6 统计] bootstrap(按日cluster) + 置换。独立日期<30 → 样本不足告警。
  [G7 样本量] 报告有效事件/独立转债/独立正股/独立日期。
  [G8 子区间] 前后半段符号。

用法: python convertible_bond_limitup.py [--skip-fetch] [--min-volume 阈值]
"""
from __future__ import annotations
import argparse
import sqlite3
import sys
import time
import warnings

warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import akshare as ak

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COV_DB = r"<EXCLUDED_DATA_ROOT>\database\convertible_bond.db"
WIN_START = "2025-08-14"
WIN_END = "2026-08-28"
COST_LOW = 0.0001   # 往返 1bp (万0.5单边)
COST_HIGH = 0.0002  # 往返 2bp (万1单边)
MIN_DAYS = 30       # 独立日期阈值(闸6)


def _token():
    for line in open(".env", encoding="utf-8"):
        if line.startswith("TUSHARE_TOKEN"):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("TUSHARE_TOKEN 未在 .env 找到")


def _cov_symbol(code: str) -> str:
    return ("sh" if code.startswith("11") else "sz") + code


# ---------- 阶段1: 全量宇宙 + 事件表(含退市) ----------
def build_events() -> pd.DataFrame:
    import tushare as ts
    ts.set_token(_token())
    pro = ts.pro_api()
    cb = pro.cb_basic(fields="ts_code,bond_short_name,stk_code,list_date,maturity_date,delist_date")
    cb["债券代码"] = cb["ts_code"].str.split(".").str[0]
    cb["正股代码"] = cb["stk_code"].str.split(".").str[0]
    cb["ld"] = pd.to_datetime(cb["list_date"], format="%Y%m%d", errors="coerce")
    cb["dd"] = pd.to_datetime(cb["delist_date"], format="%Y%m%d", errors="coerce")
    W0 = pd.Timestamp(WIN_START); W1 = pd.Timestamp(WIN_END)
    # 窗口内可能交易过: 上市<=窗口末, 且(未退市 或 退市>=窗口首)
    uni = cb[(cb["ld"] <= W1) & (cb["dd"].isna() | (cb["dd"] >= W0))].copy()
    n_delisted = uni["dd"].notna().sum()
    print(f"[阶段1] cb_basic 全量宇宙(窗口内可交易): {len(uni)} 只, 其中已退市 {n_delisted} 只", flush=True)

    conn = sqlite3.connect(DB)
    lu = pd.read_sql_query(
        f"SELECT code, date, seal_time, break_count FROM limitup_seal "
        f"WHERE date BETWEEN '{WIN_START}' AND '{WIN_END}'", conn)
    conn.close()
    lu["stk"] = lu["code"]
    ev = lu.merge(uni[["债券代码", "正股代码"]], left_on="code", right_on="正股代码", how="inner")
    ev = ev[["债券代码", "正股代码", "code", "date", "seal_time", "break_count"]].rename(
        columns={"code": "stock", "date": "T", "正股代码": "stock_code"})
    ev = ev.drop_duplicates(["债券代码", "T"])
    print(f"[阶段1] 涨停事件×转债 交集(含退市): {len(ev)} 条, 转债 {ev['债券代码'].nunique()} 只, "
          f"正股 {ev['stock_code'].nunique()} 只, 日 {ev['T'].nunique()} 天", flush=True)
    return ev


# ---------- 阶段2: 拉日线(可续, 含退市) ----------
def _init_db():
    conn = sqlite3.connect(COV_DB)
    conn.execute("CREATE TABLE IF NOT EXISTS bond_daily("
                 "code TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL, volume REAL)")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_bd ON bond_daily(code,date)")
    conn.commit()
    return conn


def fetch_daily(codes: list[str]):
    conn = _init_db()
    have = set(r[0] for r in conn.execute("SELECT DISTINCT code FROM bond_daily"))
    todo = [c for c in codes if c not in have]
    print(f"[阶段2] 待拉 {len(todo)} 只转债日线 (已缓存 {len(have)} 只)", flush=True)
    ok = fail = 0
    for i, code in enumerate(todo):
        sym = _cov_symbol(code)
        for attempt in range(3):
            try:
                df = ak.bond_zh_hs_cov_daily(symbol=sym)
                if df is None or len(df) == 0:
                    raise ValueError("empty")
                df = df[["date", "open", "high", "low", "close", "volume"]].copy()
                df["code"] = code
                df.to_sql("bond_daily", conn, if_exists="append", index=False)
                ok += 1
                break
            except Exception as e:
                if attempt == 2:
                    fail += 1
                    if fail <= 15:
                        print(f"  [FAIL] {code} {sym}: {type(e).__name__} {str(e)[:80]}", flush=True)
                time.sleep(1.5 * (attempt + 1))
        if (i + 1) % 50 == 0:
            conn.commit()
            print(f"  ...进度 {i+1}/{len(todo)} (成功{ok} 失败{fail})", flush=True)
        time.sleep(0.15)
    conn.commit(); conn.close()
    print(f"[阶段2] 拉取完成: 成功 {ok}, 失败 {fail}", flush=True)


# ---------- 阶段3: 算收益 + 双重差分 + 成本 + 统计 ----------
def compute(events: pd.DataFrame, min_volume: float) -> dict:
    conn = sqlite3.connect(COV_DB)
    bd = pd.read_sql_query(
        f"SELECT code, date, open, high, low, close, volume FROM bond_daily "
        f"WHERE date BETWEEN '2025-07-01' AND '{WIN_END}'", conn)
    conn.close()
    bd = bd[(bd["open"] > 0) & (bd["close"] > 0)].copy()
    bd = bd.sort_values(["code", "date"])
    bd["r_intraday"] = bd["close"] / bd["open"] - 1.0
    bd["pre_close"] = bd.groupby("code")["close"].shift(1)   # 转债付息罕见, shift近似可接受

    # 交易日历(stock_daily 256天)
    conn = sqlite3.connect(DB)
    cal = pd.read_sql_query(
        f"SELECT DISTINCT date FROM stock_daily WHERE date BETWEEN '{WIN_START}' AND '{WIN_END}' ORDER BY date", conn)
    conn.close()
    cal = cal["date"].astype(str).tolist()
    nxt = {cal[i]: cal[i + 1] for i in range(len(cal) - 1)}

    ev = events.copy()
    ev["T1"] = ev["T"].map(nxt)
    ev = ev.dropna(subset=["T1"])
    bd_idx = bd.set_index(["code", "date"])
    rows = []
    for _, r in ev.iterrows():
        k = (r["债券代码"], r["T1"])
        if k in bd_idx.index:
            x = bd_idx.loc[k]
            rows.append({"债券代码": r["债券代码"], "stock": r["stock"], "T": r["T"], "T1": r["T1"],
                         "r": float(x["r_intraday"]), "vol": float(x["volume"]),
                         "pre_close": float(x["pre_close"]), "high": float(x["high"]),
                         "seal_time": r["seal_time"], "break_count": r["break_count"]})
    res = pd.DataFrame(rows)
    print(f"[阶段3] 事件 {len(ev)} → 有T+1成交 {len(res)} (剔除 {len(ev)-len(res)})", flush=True)

    # 临停/触板标记(闸4): high >= 前收*1.19(日线近似, 转债±20%上限)
    res["hit_limit"] = res["high"] / res["pre_close"].replace(0, np.nan) >= 1.19
    n_hit = int(res["hit_limit"].sum())
    print(f"[阶段3] T+1触板/临停(high>=前收*1.19): {n_hit} 条 ({n_hit/len(res)*100:.1f}%)", flush=True)

    # 流动性过滤(闸3)
    if min_volume > 0:
        res = res[res["vol"] >= min_volume]

    # 双重差分(闸2)
    ev_keys = res[["债券代码", "T1"]].rename(columns={"债券代码": "code", "T1": "date"}).assign(_ev=1)
    bd2 = bd.merge(ev_keys, on=["code", "date"], how="left")
    non_ev = bd2[bd2["_ev"].isna()].groupby("code")["r_intraday"].mean().rename("base_r")
    res = res.merge(non_ev, left_on="债券代码", right_index=True, how="left")
    mkt = bd2.groupby("date")["r_intraday"].mean().rename("mkt_r")
    res = res.merge(mkt, left_on="T1", right_index=True, how="left")
    mkt_base = bd2[bd2["_ev"].isna()]["r_intraday"].mean()
    res["excess"] = res["r"] - res["base_r"]                       # 匹配基准(仅去个体固定效应)
    res["excess_dd"] = (res["r"] - res["base_r"]) - (res["mkt_r"] - mkt_base)  # 双重差分(去市场日内)

    out = {"df": res}
    n = len(res)
    out["n_events"] = n
    out["n_bonds"] = res["债券代码"].nunique()
    out["n_stocks"] = res["stock"].nunique()
    out["n_days"] = res["T1"].nunique()
    out["n_hit_limit"] = n_hit

    for nm, col in [("r", "r"), ("excess", "excess"), ("excess_dd", "excess_dd")]:
        v = res[col]
        out[f"{nm}_mean"] = v.mean(); out[f"{nm}_median"] = v.median()
        out[f"{nm}_t"] = v.mean() / (v.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan
    out["excess_net_low"] = out["excess_dd_mean"] - COST_LOW
    out["excess_net_high"] = out["excess_dd_mean"] - COST_HIGH

    # bootstrap(按日cluster)
    rng = np.random.default_rng(42)
    de = res.groupby("T1")["excess_dd"].mean()
    boots = np.array([de.sample(n=len(de), replace=True, random_state=rng).mean() for _ in range(2000)])
    out["ci_low"], out["ci_high"] = np.percentile(boots, [2.5, 97.5])
    out["boot_p"] = float(np.mean(boots <= 0)) if out["excess_dd_mean"] > 0 else float(np.mean(boots >= 0))

    # 置换(事件日打乱)
    non_ev_pool = bd2[bd2["_ev"].isna()][["code", "date", "r_intraday"]]
    perm = np.array([non_ev_pool.sample(n=n, replace=True, random_state=rng)["r_intraday"].mean() for _ in range(1000)])
    out["perm_p"] = float(np.mean(perm >= res["r"].mean())) if res["r"].mean() > 0 else float(np.mean(perm <= res["r"].mean()))

    # 子区间(闸8)
    res = res.sort_values("T")
    half = n // 2
    out["sub1"] = res["excess_dd"].iloc[:half].mean()
    out["sub2"] = res["excess_dd"].iloc[half:].mean()

    # 涨停质量分层(闸5)
    t = pd.to_datetime(res["seal_time"]).dt.time
    res["seal_hour"] = [x.hour + x.minute / 60 for x in t]
    res["seal_class"] = np.where(res["seal_hour"] <= 9.6, "一字/早封",
                        np.where(res["seal_hour"] < 14.0, "盘中", "尾盘"))
    res["炸板"] = np.where(res["break_count"] > 0, "炸板>0", "未炸板")
    out["layer_seal"] = res.groupby("seal_class")["excess_dd"].agg(["mean", "count"]).round(5).to_dict("index")
    out["layer_break"] = res.groupby("炸板")["excess_dd"].agg(["mean", "count"]).round(5).to_dict("index")
    out["layer_limit"] = res.groupby("hit_limit")["excess_dd"].agg(["mean", "count"]).round(5).to_dict("index")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-fetch", action="store_true")
    ap.add_argument("--min-volume", type=float, default=0.0)
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    events = build_events()
    if not args.skip_fetch:
        fetch_daily(events["债券代码"].unique().tolist())
    r = compute(events, args.min_volume)
    r.pop("df")

    print("\n================ Variant C v2 回测结果 ================")
    print(f"样本: 事件 {r['n_events']} / 转债 {r['n_bonds']} / 正股 {r['n_stocks']} / 独立交易日 {r['n_days']}")
    print(f"临停/触板事件: {r['n_hit_limit']}")
    print(f"\n毛日内收益 r        : 均值 {r['r_mean']*100:+.4f}%  t={r['r_t']:+.2f}")
    print(f"超额(匹配基准)      : 均值 {r['excess_mean']*100:+.4f}%  t={r['excess_t']:+.2f}")
    print(f"超额(双重差分)      : 均值 {r['excess_dd_mean']*100:+.4f}%  t={r['excess_dd_t']:+.2f}  "
          f"CI[{r['ci_low']*100:+.4f}%,{r['ci_high']*100:+.4f}%]")
    print(f"\n净超额(扣往返佣金, 双重差分口径): 万0.5 {r['excess_net_low']*100:+.4f}% | 万1 {r['excess_net_high']*100:+.4f}%")
    print(f"\n统计: bootstrap(按日cluster) p={r['boot_p']:.4f}  置换 p={r['perm_p']:.4f}")
    print(f"子区间: 前半 {r['sub1']*100:+.4f}%  后半 {r['sub2']*100:+.4f}%  "
          f"(同号={'是' if np.sign(r['sub1'])==np.sign(r['sub2']) else '否'})")
    print(f"\n涨停质量分层(双重差分超额, mean%/n):")
    print(f"  封板时点: { {k: (round(v['mean']*100,4), int(v['count'])) for k,v in r['layer_seal'].items()} }")
    print(f"  是否炸板: { {k: (round(v['mean']*100,4), int(v['count'])) for k,v in r['layer_break'].items()} }")
    print(f"  是否触板: { {k: (round(v['mean']*100,4), int(v['count'])) for k,v in r['layer_limit'].items()} }")

    print("\n判定(预注册口径, 双重差分超额):")
    ok_t = r["excess_dd_t"] >= 2 and r["excess_dd_mean"] > 0
    ok_cost = r["excess_net_high"] > 0
    ok_stat = r["boot_p"] < 0.05 and r["perm_p"] < 0.05
    ok_sub = np.sign(r["sub1"]) == np.sign(r["sub2"])
    ok_n = r["n_days"] >= MIN_DAYS
    print(f"  G2 双重差分超额>0 且 t>=2 : {'PASS' if ok_t else 'FAIL'}  (t={r['excess_dd_t']:.2f})")
    print(f"  G3 净超额(万1)>0          : {'PASS' if ok_cost else 'FAIL'}")
    print(f"  G6 统计 p<0.05            : {'PASS' if ok_stat else 'FAIL'}  (boot {r['boot_p']:.4f} perm {r['perm_p']:.4f})")
    print(f"  G8 子区间同号             : {'PASS' if ok_sub else 'FAIL'}")
    print(f"  G7 独立交易日>=30         : {'PASS' if ok_n else 'FAIL'}  (n={r['n_days']})")
    print("\n结论口径: 以上为[特定数据源/区间/过滤]下的结果, FAIL 表述为'未发现可交易正超额', 不排除其他时段/更完整数据存在收益。")


if __name__ == "__main__":
    main()
