"""封板时间因子回测(2026-08-29): 验证「早封板 → 次日延续」, 用 limitup_seal 表的分钟级封板时间。

背景(见 memory finagent-limitup-no-chase / finagent-chase-tail-filters):
  现有「涨停次日不追」禁则基于日线回测, 已证伪所有日线可导子集(一字板最差-1.02%, 换手板-0.13%)。
  但外部研究(2026打板研究)指出: 无差别打板负期望, 但「早封板+高封单+高封板率」是正期望子集,
  其中「封板时间」是最强单因子(早盘10点前封板 → 次日 +5.7% 的隔夜溢价)。封板时间必须分钟线才能算,
  这正是本脚本补 limitup_seal 的原因。

关键区分(否则又踩「一字板买不进」的坑):
  - 一字板(开=收=涨停, 从未打开): 次日仍一字, 根本买不进, 隔夜溢价不可得 → 必须剔除
  - 换手板/T字板(盘中打开过, 可买): 才是「追入」的真实可交易样本
  - 封板时间 + 开板次数: 早封且未开=强封(次日大概率仍高开), 早封但开板=换手强封(可买)

数据: limitup_seal(seal_time=首次封板时间, break_count=开板次数) join stock_daily_qfq(次日收益)。
指标同 probe_limitup_quality: gap=隔夜跳空 / ret_oc=次日开买收盘(真实追入) / ret_cc=次日收盘 / ret_3d / win。

判读: 若「早封×换手(可买)」ret_oc 显著>0(或至少>-0.2%基线) → 封板时间是事件驱动正期望子集,
      「涨停次日不追」该升级为「一字不追, 早封换手可追」; 若全切片仍<=基线 → 封板时间也无 alpha,
      事件驱动三条路(涨停/龙虎榜/资金异动)全部证伪, 只剩 LLM 研究员化。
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

print(f"=== 封板时间因子回测 {time.strftime('%Y-%m-%d %H:%M:%S')} ===")
c = sqlite3.connect(DB); c.execute("PRAGMA busy_timeout=5000")

st_codes = {r[0] for r in c.execute("SELECT code FROM stocks WHERE name LIKE '%ST%'").fetchall()}

# 1. limitup_seal(分钟级封板时间)
seal = pd.read_sql_query(
    "SELECT code,date,close,seal_time,break_count,bars,change_pct FROM limitup_seal", c)
print(f"limitup_seal: {len(seal)} 条 | 有封板时间 {seal['seal_time'].notna().sum()} | "
      f"日期 {seal['date'].min()}..{seal['date'].max()}")

# 2. 日线(前复权) 算形态 + 次日收益
sd = pd.read_sql_query(
    "SELECT code,date,open,high,low,close,pre_close,change_pct FROM stock_daily_qfq "
    "WHERE close>0 ORDER BY code,date", c)
c.close()

g = sd.groupby("code")
sd["n_open"]  = g["open"].shift(-1)
sd["n_close"] = g["close"].shift(-1)
sd["c3_close"] = g["close"].shift(-3)

# 3. 形态(涨停当天): 一字(开≈收=涨停) / T字(开涨停后回封) / 换手(开在涨停下方)
_close = sd["close"]
_open_at_lim = sd["open"] >= _close * 0.999
_low_at_lim  = sd["low"]  >= _close * 0.999
sd["shape"] = np.where(
    _open_at_lim & _low_at_lim, "yizi",
    np.where(_open_at_lim & ~_low_at_lim, "tzi", "changehand"))

# 4. merge seal + 日线(同日形态 + 次日收益)
m = seal.merge(sd[["code", "date", "open", "low", "shape", "n_open", "n_close", "c3_close"]],
               on=["code", "date"], how="left")
m = m[m["n_open"].notna() & m["n_close"].notna()].copy()
m["gap"]    = m["n_open"] / m["close"] - 1.0
m["ret_oc"] = m["n_close"] / m["n_open"] - 1.0
m["ret_cc"] = m["n_close"] / m["close"] - 1.0
m["ret_3d"] = m["c3_close"] / m["n_open"] - 1.0
m["win"]    = (m["ret_oc"] > 0).astype(int)
m = m[m["c3_close"].notna()]

# 5. 封板时间段
_hh = m["seal_time"].str[11:13].astype(float)
m["seal_bucket"] = np.where(_hh <= 10.0, "早封(≤10:00)",
                   np.where(_hh <= 11.5, "上午封(10:00-11:30)", "下午封(13:00+)"))

def _summ(sub, label):
    if len(sub) == 0:
        print(f"  {label:<32} n=0"); return
    r = dict(n=len(sub), gap=sub["gap"].mean()*100, oc=sub["ret_oc"].mean()*100,
             med=sub["ret_oc"].median()*100, cc=sub["ret_cc"].mean()*100,
             d3=sub["ret_3d"].mean()*100, win=sub["win"].mean()*100)
    print(f"  {label:<32} n={r['n']:>5} | 隔夜{r['gap']:+5.2f}% 开买收盘{r['oc']:+5.2f}% "
          f"(中位{r['med']:+5.2f}) 收盘{r['cc']:+5.2f}% 持3日{r['d3']:+5.2f}% 胜率{r['win']:4.1f}%")

print(f"\n封住涨停且有次日收益: {len(m)} 条")
print("\n── 总览(基线: 开买收盘 -0.2%~-0.8%) ──")
_summ(m, "全部涨停(有封板时间)")

print("\n── 维度1: 封板时间 ──")
_summ(m[m["seal_bucket"] == "早封(≤10:00)"], "早封(≤10:00)")
_summ(m[m["seal_bucket"] == "上午封(10:00-11:30)"], "上午封(10:00-11:30)")
_summ(m[m["seal_bucket"] == "下午封(13:00+)"], "下午封(13:00+)")

print("\n── 维度2: 开板次数 ──")
_summ(m[m["break_count"] == 0], "未开板(break=0)")
_summ(m[m["break_count"] >= 1], "开板(break>=1)")

print("\n── 维度3: 形态(剔除买不进的一字) ──")
_summ(m[m["shape"] == "yizi"], "一字(买不进)")
_summ(m[m["shape"] == "tzi"], "T字(开涨停回封)")
_summ(m[m["shape"] == "changehand"], "换手(可买)")

print("\n── 维度1×3: 封板时间 × 形态(核心: 可买的强封) ──")
for b, bl in [("早封(≤10:00)", "早封"), ("上午封(10:00-11:30)", "上午封"), ("下午封(13:00+)", "下午封")]:
    for s, sl in [("yizi", "一字"), ("tzi", "T字"), ("changehand", "换手")]:
        sub = m[(m["seal_bucket"] == b) & (m["shape"] == s)]
        _summ(sub, f"{bl}×{sl}")

print("\n── 维度1×2: 封板时间 × 开板(强封 vs 换手强封) ──")
_summ(m[(m["seal_bucket"] == "早封(≤10:00)") & (m["break_count"] == 0)], "早封×未开(一字强封)")
_summ(m[(m["seal_bucket"] == "早封(≤10:00)") & (m["break_count"] >= 1)], "早封×开板(换手强封, 可买)")
_summ(m[(m["seal_bucket"] == "下午封(13:00+)") & (m["break_count"] == 0)], "下午封×未开")

print("\n── 核心可买子集: 早封且换手/T字(非一字) ──")
_tradeable = m[(m["seal_bucket"] == "早封(≤10:00)") & (m["shape"] != "yizi")]
_summ(_tradeable, "早封×非一字(可买)")
_summ(_tradeable[_tradeable["break_count"] >= 1], "  其中开板过(break>=1)")
_summ(_tradeable[_tradeable["break_count"] == 0], "  其中未开板(T字)")

print("\n=== DONE ===")
