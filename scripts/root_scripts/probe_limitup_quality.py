"""涨停质量因子回测(2026-08-29): 日线数据验证「首板/连板 × 一字/换手 × 换手率 × 市值」→ 次日延续。

背景(见 memory finagent-limitup-no-chase / finagent-chase-tail-filters):
  现有「涨停次日不追」硬过滤来自 17K 样本回测, 结论 = 次日开盘追入负期望(-0.2%~-0.8%, 胜率<46%,
  连板越高越差)。但那份回测把「一字板」(次日仍一字, 根本买不进)和「换手板」(可买)混在一起,
  且未拆「首板 vs 连板」。外部研究(2026)指出: 无差别打板负期望, 但「早封板+高封单+高封板率」
  是正期望子集; 其中「剔除一字板」「首板」是两个日线可导的关键切片。

本脚本用日线 stock_daily(2025-08-13..2026-08-28, ~1年/250交易日), 只改「切片」一个变量:
  维度1 连板高度: 首板(1) / 2板(2) / 3板+(>=3)
  维度2 形态:     一字(open≈close≈limit, 买不进) / T字(开在涨停后回封) / 换手(开在涨停下方)
  维度3 换手率:   <5% / 5-15% / >=15%
  维度4 流通市值: 小(<50亿) / 中 / 大(>=200亿)

核心指标:
  gap         = 次日 open / 今 close - 1      (隔夜跳空溢价, 追高成本)
  ret_oc      = 次日 close / 次日 open - 1    (开盘买→收盘卖, 「追」的真实收益, 现有基线 -0.2%~-0.8%)
  ret_cc      = 次日 close / 今 close - 1     (含跳空的收盘收益)
  ret_3d      = T+3 close / 次日 open - 1     (开盘买→持3日)
  win         = ret_oc > 0 的占比

判读: 若「首板+换手」切片 ret_oc 显著 > 0(或至少 > -0.2% 基线), 说明「涨停次日不追」该升级为
      「一字/高连板不追, 首板换手可追」; 若全切片仍 <= 基线, 维持禁则, 转向采集封板时间。
"""
import sqlite3, sys, time
sys.stdout.reconfigure(encoding='utf-8')
import numpy as np
import pandas as pd

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

def limit_pct(code: str, is_st: bool) -> float:
    if is_st:
        return 5.0
    if code.startswith(("30", "68", "689")):
        return 20.0
    if code.startswith(("8", "4", "92")):
        return 30.0
    return 10.0

print(f"=== 涨停质量因子回测 {time.strftime('%Y-%m-%d %H:%M:%S')} ===")
c = sqlite3.connect(DB); c.execute("PRAGMA busy_timeout=5000")

# 1. ST 集合(名字前缀, is_st 死列)
st_codes = {r[0] for r in c.execute("SELECT code FROM stocks WHERE name LIKE '%ST%'").fetchall()}
print(f"ST 集合: {len(st_codes)} 只 (name LIKE %ST%)")

# 2. 日线全量
df = pd.read_sql_query(
    "SELECT code,date,open,high,low,close,pre_close,volume,amount,turnover,change_pct,circ_mv "
    "FROM stock_daily WHERE close>0 AND change_pct IS NOT NULL "
    "ORDER BY code,date", c)
c.close()
print(f"日线行数: {len(df)}, 代码数: {df['code'].nunique()}, 日期: {df['date'].min()}..{df['date'].max()}")

# 3. 涨停判定(ST 感知)
df["is_st"] = df["code"].isin(st_codes)
df["_lim"] = [limit_pct(cd, st) for cd, st in zip(df["code"], df["is_st"])]
df["is_lu"] = df["change_pct"] >= (df["_lim"] - 0.3)
n_lu = int(df["is_lu"].sum())
print(f"涨停样本: {n_lu} 条 (日均 {n_lu/df['date'].nunique():.1f})")

# 4. 连板高度(每股内部连续涨停计数)
def _consecutive(series):
    out, cnt = [], 0
    for x in series:
        cnt = cnt + 1 if x else 0
        out.append(cnt)
    return out
df["board"] = df.groupby("code")["is_lu"].transform(_consecutive)

# 5. 形态: 一字(开≈收≈涨停, 从未打开) / T字(开在涨停后回封) / 换手(开在涨停下方)
_open_at_lim = df["open"] >= df["close"] * 0.999
_low_at_lim  = df["low"]  >= df["close"] * 0.999
df["shape"] = np.where(
    _open_at_lim & _low_at_lim, "yizi",
    np.where(_open_at_lim & ~_low_at_lim, "tzi", "changehand"))

# 6. 次日 / 3日 前向对齐(每股内部 shift)
g = df.groupby("code")
df["n_open"]  = g["open"].shift(-1)
df["n_close"] = g["close"].shift(-1)
df["n_chg"]   = g["change_pct"].shift(-1)
df["c3_close"] = g["close"].shift(-3)

# 只保留「当日封住涨停」且「有次日数据」的样本
lu = df[df["is_lu"] & df["n_open"].notna() & df["n_close"].notna()].copy()
lu["gap"]    = lu["n_open"] / lu["close"] - 1.0
lu["ret_oc"] = lu["n_close"] / lu["n_open"] - 1.0
lu["ret_cc"] = lu["n_close"] / lu["close"] - 1.0
lu["ret_3d"] = lu["c3_close"] / lu["n_open"] - 1.0
lu["win"]    = (lu["ret_oc"] > 0).astype(int)
lu = lu[lu["c3_close"].notna()]  # ret_3d 需完整 3 日
print(f"封住涨停且有次日: {len(lu)} 条 (首板 {int((lu['board']==1).sum())} / 连板 {int((lu['board']>=2).sum())})")

# 7. 切片聚合
def _summ(sub, label):
    if len(sub) == 0:
        print(f"  {label:<28} n=0"); return
    r = dict(
        n=len(sub), gap=sub["gap"].mean()*100, ret_oc=sub["ret_oc"].mean()*100,
        ret_cc=sub["ret_cc"].mean()*100, ret_3d=sub["ret_3d"].mean()*100,
        win=sub["win"].mean()*100, oc_med=sub["ret_oc"].median()*100)
    print(f"  {label:<28} n={r['n']:>5} | 隔夜{r['gap']:+5.2f}% 开买收盘{r['ret_oc']:+5.2f}% "
          f"(中位{r['oc_med']:+5.2f}) 收盘{r['ret_cc']:+5.2f}% 持3日{r['ret_3d']:+5.2f}% 胜率{r['win']:4.1f}%")

print("\n── 总览(对照现有基线: 开买收盘 -0.2%~-0.8%, 胜率<46%) ──")
_summ(lu, "全部涨停")

print("\n── 维度1: 连板高度 ──")
_summ(lu[lu["board"] == 1], "首板(board=1)")
_summ(lu[lu["board"] == 2], "2板(board=2)")
_summ(lu[lu["board"] >= 3], "3板+(board>=3)")

print("\n── 维度2: 形态 ──")
_summ(lu[lu["shape"] == "yizi"], "一字(开=收=涨停, 买不进)")
_summ(lu[lu["shape"] == "tzi"], "T字(开涨停后回封)")
_summ(lu[lu["shape"] == "changehand"], "换手(开在涨停下方)")

print("\n── 维度1×2: 连板 × 形态 ──")
for b, bl in [(1, "首板"), (2, "2板"), (3, "3板+")]:
    for s, sl in [("yizi", "一字"), ("tzi", "T字"), ("changehand", "换手")]:
        sub = lu[(lu["board"] == b) if b < 3 else (lu["board"] >= 3)]
        sub = sub[sub["shape"] == s]
        _summ(sub, f"{bl}×{sl}")

print("\n── 维度3: 换手率(仅换手板) ──")
ch = lu[lu["shape"] == "changehand"]
_summ(ch[ch["turnover"] < 5], "换手 换手率<5%")
_summ(ch[(ch["turnover"] >= 5) & (ch["turnover"] < 15)], "换手 换手率5-15%")
_summ(ch[ch["turnover"] >= 15], "换手 换手率>=15%")

print("\n── 维度4: 流通市值(仅换手板) ──")
_summ(ch[ch["circ_mv"] < 5e9], "换手 流通<50亿")
_summ(ch[(ch["circ_mv"] >= 5e9) & (ch["circ_mv"] < 2e10)], "换手 流通50-200亿")
_summ(ch[ch["circ_mv"] >= 2e10], "换手 流通>=200亿")

print("\n── 组合: 首板×换手 × 换手率 × 市值 ──")
for t, tl in [(5, "<5%"), (15, ">=15%")]:
    for mv, ml in [(5e9, "<50亿"), (2e10, ">=200亿")]:
        sub = ch[(ch["board"] == 1)]
        sub = sub[sub["turnover"] < t] if t == 5 else sub[sub["turnover"] >= t]
        sub = sub[sub["circ_mv"] < mv] if mv == 5e9 else sub[sub["circ_mv"] >= mv]
        _summ(sub, f"首板换手×换手{tl}×流通{ml}")

print("\n=== DONE ===")
