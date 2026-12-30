"""09-03 非量化⑤: 打新(IPO 市值配售)期望收益验证。

问题: A 股打新是「免费彩票」还是「薄到不值得」? 期望收益 = Σ 中签率 × 首日涨幅 × 发行价 × 每万元可申购股数(1000股)。
(非量化 alpha 的「机构红利」分支: 零预测, 只收割申购资格。)

方法:
  1. tushare new_share 拉 2020-2026 IPO 列表(中签率 ballot/发行价 price/申购上限 limit_amount/上市日 ipo_date)。
  2. 首日涨幅 = stock_daily(未复权)上市日 close / 发行价 - 1(注册制首日无涨跌幅; 核准制首日 44% 顶)。
  3. 单签收益 = 首日涨幅 × 发行价 × 每签股数(沪主板1000股/签, 其余500股/签)。
  4. 每万元市值期望 = Σ 中签率 × 单签收益 × (1000/每签股数); 汇总成「每年每万元市值期望收益率」。
  5. 破发率(首日涨幅<0)统计 + 中签率量级核实。

用法: python backtest_ipo_newshare.py
"""
import sys
import os
import sqlite3

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd
from src.utils.env_boot import load_env_for

load_env_for(__file__)
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def board_of(ts_code: str) -> str:
    c = ts_code.split(".")[0]
    if c.startswith("688"):
        return "科创板"
    if c.startswith("30"):
        return "创业板"
    if c.startswith(("60", "90")):
        return "沪主板"
    if c.startswith(("00", "001", "002", "003")):
        return "深主板"
    if c.startswith(("8", "4", "92")):
        return "北交所"
    return "其他"


def shares_per_lot(ts_code: str) -> int:
    c = ts_code.split(".")[0]
    # 沪主板 1000 股/签; 深/创业/科创 500 股/签; 北交所 100 股/签(现金申购, 非市值配售)
    if c.startswith("60"):
        return 1000
    if c.startswith(("8", "4", "92")):
        return 100
    return 500


def main():
    token = os.getenv("TUSHARE_TOKEN", "")
    if not token or "your" in token:
        print("TUSHARE_TOKEN 未设置(.env)"); return
    import tushare as ts
    ts.set_token(token)
    pro = ts.pro_api()

    ns = pro.new_share()
    print(f"new_share 原始: {len(ns)} 行 | 列: {list(ns.columns)}", flush=True)
    # 只看已上市(有 ipo_date)且发行价>0 的
    ns = ns[ns["ipo_date"].notna() & (pd.to_numeric(ns["price"], errors="coerce") > 0)].copy()
    print(f"已上市+发行价>0: {len(ns)} 行 | 上市日范围 {ns['ipo_date'].min()} ~ {ns['ipo_date'].max()}", flush=True)
    print("\n== 原始样本(前5行关键列) ==")
    cols = [c for c in ["ts_code", "name", "ipo_date", "price", "pe", "limit_amount", "ballot", "amount", "market_amount"] if c in ns.columns]
    print(ns[cols].head(5).to_string(), flush=True)
    # ballot 量级核实: 中签率分布
    if "ballot" in ns.columns:
        b = pd.to_numeric(ns["ballot"], errors="coerce").dropna()
        print(f"\nballot(中签率) 分布: min={b.min():.6f} p50={b.median():.6f} max={b.max():.6f}", flush=True)
        print(f"  若 ballot 单位为%: p50={b.median():.4f}%  若为小数: p50={b.median()*100:.4f}%", flush=True)

    # 首日涨幅: 从 stock_daily(未复权) 取上市日 close
    c = sqlite3.connect(DB)
    codes = ns["ts_code"].str.split(".").str[0].tolist()
    codes_sql = ",".join(f"'{x}'" for x in codes)
    sd = pd.read_sql_query(
        f"SELECT code, date, close FROM stock_daily WHERE code IN ({codes_sql})", c)
    c.close()
    print(f"\nstock_daily 命中 {sd['code'].nunique()} 只 IPO 标的, {len(sd)} 行", flush=True)

    # 每只 IPO 的上市日 close
    ns["code"] = ns["ts_code"].str.split(".").str[0]
    ns["price"] = pd.to_numeric(ns["price"], errors="coerce")
    ns["ipo_date"] = ns["ipo_date"].astype(str).str[:10]
    # 找到每只 code 的首个交易日(上市日) close
    sd = sd.sort_values(["code", "date"])
    first = sd.groupby("code", sort=False).first().reset_index()[["code", "date", "close"]]
    first.columns = ["code", "first_date", "first_close"]
    m = ns.merge(first, on="code", how="left")
    # 首日涨幅(相对发行价)
    m["first_ret"] = m["first_close"] / m["price"] - 1
    m["board"] = m["ts_code"].map(board_of)
    m["lot"] = m["ts_code"].map(shares_per_lot)
    m["single_lot_gain"] = m["first_ret"] * m["price"] * m["lot"]  # 单签盈利(元)
    m["ballot_f"] = pd.to_numeric(m["ballot"], errors="coerce")

    got = m.dropna(subset=["first_ret"]).copy()
    print(f"\n首日涨幅可算: {len(got)}/{len(m)} (缺 {len(m)-len(got)} 只, 多为北交所/未在库)", flush=True)

    # 中签率单位判定: A股中签率普遍 0.01%~0.1%。若 ballot 中位数 ~0.03 → 单位是%(0.03%), 需 /100 变小数
    if got["ballot_f"].notna().sum() > 0:
        med = got["ballot_f"].median()
        # 若中位数 < 0.01(即 1%), 说明单位已是小数或极小%; 用破发率交叉验证不易, 直接按「中位数落在 0.0001~0.01 区间=小数」判
        print(f"\nballot 中位数 {med:.6f}; 判定: 若 ~0.0003 则单位=小数, 若 ~0.03 则单位=%", flush=True)

    print("\n== 按板块: 首日涨幅 / 破发率 / 单签盈利 / 中签率 ==")
    for bd, g in got.groupby("board", sort=False):
        if len(g) < 3:
            continue
        fr = g["first_ret"]
        print(f"  {bd:5s} n={len(g):4d}  首日均值={fr.mean():7.1%} 中位={fr.median():6.1%} "
              f"破发率={ (fr < 0).mean():5.1%}  单签均值={g['single_lot_gain'].mean():7.0f}元 "
              f"中签率中位={g['ballot_f'].median():.4f}")

    # 逐年期望收益(按市值配售, 每万元市值 = 1000 股申购额度)
    print("\n== 逐年: 每万元市值期望打新收益 ==")
    got["year"] = pd.to_datetime(got["ipo_date"]).dt.year
    # 期望收益 per 申购 = 中签率(小数) × 单签盈利。ballot 若为%则/100。用绝对值自适应:
    # 假设 ballot 是小数(0.0003=0.03%); 若明显是%(>0.01 且大部分<1), 则 /100。
    # 稳妥: 取 ballot 中位数, 若 > 0.01 视为 %(除以100)
    scale = 0.01 if got["ballot_f"].median() > 0.01 else 1.0
    print(f"  (ballot 单位修正: ×{scale} → 按中位数 {got['ballot_f'].median():.5f} 判 {'%=/100' if scale<1 else '小数'})", flush=True)
    # 每签期望盈利 = 中签率 × 单签盈利。每万元市值 = 1000 股申购额度 = 1000/lot 签(沪主板60 1签/深科创500股 2签)。
    # 故每万元期望 = 每签期望 × (1000/lot)。旧版把「每签期望」当「每万元期望」漏乘 ×(1000/lot) → 深市/科创低估 2 倍。
    got["exp_gain_per_wan"] = got["ballot_f"] * scale * got["single_lot_gain"] * (1000 / got["lot"])
    # 年化% = sum(每万元期望收益 元)/10000
    for yr, g in got.groupby("year", sort=True):
        if yr < 2020:
            continue
        exp = g["exp_gain_per_wan"].sum()
        n_ipo = len(g)
        print(f"  {yr}: IPO {n_ipo:3d} 只 | 每万元市值期望收益 ≈ {exp:6.1f} 元/年 = {exp/10000:.3%} | "
              f"单签均值 {g['single_lot_gain'].mean():6.0f}元 中签率中位 {g['ballot_f'].median():.4f}")

    # 分区: 沪(60+科创) vs 深(00+30)
    print("\n== 分区(沪 vs 深): 每万元市值期望收益 ==")
    for region, mask in [("沪(60/688)", got["code"].str.startswith(("60", "68"))),
                          ("深(00/30)", got["code"].str.startswith(("00", "30")))]:
        g = got[mask]
        if len(g) == 0:
            continue
        exp = g["exp_gain_per_wan"].sum()
        yrs = g["year"].nunique()
        print(f"  {region}: IPO {len(g):4d} 只({yrs}年) | 累计期望 {exp:8.0f}元/万元 | "
              f"年均 {exp/yrs:6.1f}元/万元 = {exp/yrs/10000:.3%}/年")

    # 逐年分区: 沪(60/688) vs 深(00/30) 每年(供配置引擎分年曲线用)
    print("\n== 逐年分区: 沪 vs 深 每万元市值期望 ==")
    for yr, g in got.groupby("year", sort=True):
        if yr < 2020:
            continue
        sh = g[g["code"].str.startswith(("60", "68"))]["exp_gain_per_wan"].sum()
        sz = g[g["code"].str.startswith(("00", "30"))]["exp_gain_per_wan"].sum()
        print(f"  {yr}: 沪 {sh:7.1f}元/万元={sh/10000:6.3%}  深 {sz:7.1f}元/万元={sz/10000:6.3%}  合计 {sh+sz:7.1f}={ (sh+sz)/10000:6.3%}")

    # 分板块: 每万元市值期望收益(区分 主板 vs 科创/创业, 破发率差异大; 关键看「剔除科创后沪市还剩多少」)
    print("\n== 分板块: 每万元市值期望收益 (7yr vs 近三年) ==")
    for bd, mask in [("沪主板60", got["code"].str.startswith("60")),
                     ("科创板688", got["code"].str.startswith("68")),
                     ("深主板00", got["code"].str.startswith("00")),
                     ("创业板30", got["code"].str.startswith("30"))]:
        g = got[mask]
        if len(g) == 0:
            continue
        exp = g["exp_gain_per_wan"].sum()
        yrs = g["year"].nunique()
        g3 = g[g["year"] >= 2024]
        exp3 = g3["exp_gain_per_wan"].sum()
        yrs3 = g3["year"].nunique() or 1
        print(f"  {bd}: IPO {len(g):4d}只({yrs}yr) 年均 {exp/yrs:6.1f}元/万元={exp/yrs/10000:.3%}/年 | "
              f"近三年 {len(g3):3d}只 年均 {exp3/yrs3:6.1f}元/万元={exp3/yrs3/10000:.3%}/年")

    # 组合视角: 剔除科创后沪市 vs 深市(主板+创业), 7yr 与近三年两口径
    print("\n== 组合视角: 剔除科创/创业后的沪深 ==")
    combos = [
        ("沪 全(60+688)", got["code"].str.startswith(("60", "68"))),
        ("沪 剔科创(仅60)", got["code"].str.startswith("60")),
        ("深 全(00+30)", got["code"].str.startswith(("00", "30"))),
        ("深 剔创业(仅00)", got["code"].str.startswith("00")),
    ]
    for label, mask in combos:
        g = got[mask]
        if len(g) == 0:
            continue
        exp = g["exp_gain_per_wan"].sum()
        yrs = g["year"].nunique()
        g3 = g[g["year"] >= 2024]
        exp3 = g3["exp_gain_per_wan"].sum()
        yrs3 = g3["year"].nunique() or 1
        print(f"  {label}: 7yr {exp/yrs:6.1f}元/万元={exp/yrs/10000:.3%}/年 | "
              f"近三年 {exp3/yrs3:6.1f}元/万元={exp3/yrs3/10000:.3%}/年")


if __name__ == "__main__":
    main()
