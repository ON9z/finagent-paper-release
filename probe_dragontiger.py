"""龙虎榜席位因子回测(2026-08-29): 验证「席位性质 × 净买入方向 × 净买入占比」→ 次日延续。

背景(见 memory finagent-dragontiger-seat): 龙虎榜席位已接线并四分类(机构/游资/沪深股通/拉萨天团),
但只是落库, 没变成「次日延续」信号。外部研究(2026)结论:
  - 单纯跟榜(净买入额)负期望, 但「席位性质」是核心区分:
    机构净买(长线正信号) > 一线游资(隔夜套利冲高回落) > 散户集群拉萨系(接盘禁区)
  - 净买入占比 > 成交额10% 才是真抢筹(比绝对金额重要)
  - 净卖出信号反而更可靠(超跌反弹)

数据: dragon_tiger(2年/2024-08-01..2026-08-28, 43141条) + dragon_tiger_seat(席位明细, 341741条)。
次日收益用 stock_daily_qfq(2024-07-31.., 两年全覆盖; 同一日 open/close 同复权因子, 比值与未复权一致)。
限涨跌榜(change_pct>0 追涨侧), 测次日开买收盘(真实追入收益)与持3日。

判读: 若「机构净买+高净买入占比」ret_oc 显著>0 → 龙虎榜席位是事件驱动的正期望子集, 值得接进信号管线;
      若全切片<=摩擦成本 → 席位因子同样无 alpha, 事件驱动只剩「封板时间+LLM新闻事件」两条。
"""
import sqlite3, sys, time
sys.stdout.reconfigure(encoding='utf-8')
import numpy as np
import pandas as pd

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
print(f"=== 龙虎榜席位因子回测 {time.strftime('%Y-%m-%d %H:%M:%S')} ===")
c = sqlite3.connect(DB); c.execute("PRAGMA busy_timeout=5000")

# 1. 龙虎榜汇总
dt = pd.read_sql_query(
    "SELECT date,code,reason,buy_amount,sell_amount,net_amount,turnover_today,close,change_pct "
    "FROM dragon_tiger", c)
print(f"龙虎榜 {len(dt)} 条 | 涨幅榜(change_pct>0) {(dt['change_pct']>0).sum()} 条 | 跌幅榜 {(dt['change_pct']<0).sum()} 条")

# 2. 席位明细 → 按 (date,code) 聚合净买额, 分席位类型
seats = pd.read_sql_query("SELECT date,code,seat_type,buy,sell,net FROM dragon_tiger_seat", c)
c.close()
seat_agg = seats.groupby(["date", "code", "seat_type"])["net"].sum().unstack(fill_value=0)
seat_agg.columns = [f"net_{col}" for col in seat_agg.columns]
seat_agg = seat_agg.reset_index()
for col in ["net_机构", "net_游资", "net_沪深股通", "net_拉萨天团"]:
    if col not in seat_agg.columns:
        seat_agg[col] = 0
dt = dt.merge(seat_agg, on=["date", "code"], how="left")
for col in ["net_机构", "net_游资", "net_沪深股通", "net_拉萨天团"]:
    dt[col] = dt[col].fillna(0)

# 3. 次日收益(从 stock_daily_qfq 每股 shift, 两年全覆盖)
c2 = sqlite3.connect(DB); c2.execute("PRAGMA busy_timeout=5000")
sd = pd.read_sql_query(
    "SELECT code,date,open,close FROM stock_daily_qfq WHERE close>0 ORDER BY code,date", c2)
c2.close()
g = sd.groupby("code")
sd["n_open"] = g["open"].shift(-1)
sd["n_close"] = g["close"].shift(-1)
sd["n2_close"] = g["close"].shift(-2)
sd["c3_close"] = g["close"].shift(-3)

dt = dt.merge(sd[["code", "date", "n_open", "n_close", "c3_close"]], on=["code", "date"], how="left")
dt = dt[dt["n_open"].notna() & dt["n_close"].notna()].copy()
dt["ret_oc"] = dt["n_close"] / dt["n_open"] - 1.0
dt["ret_3d"] = dt["c3_close"] / dt["n_open"] - 1.0
dt["win"] = (dt["ret_oc"] > 0).astype(int)
dt["buy_ratio"] = dt["net_amount"] / dt["turnover_today"]  # 净买入占比

# 只保留涨幅榜(追涨侧)
up = dt[dt["change_pct"] > 0].copy()
print(f"\n涨幅榜(追涨侧) {len(up)} 条, 其中含席位数据 {int(up['net_机构'].abs().sum()>0)} 条")

def _summ(sub, label):
    if len(sub) == 0:
        print(f"  {label:<34} n=0"); return
    r = dict(n=len(sub), oc=sub["ret_oc"].mean()*100, med=sub["ret_oc"].median()*100,
             d3=sub["ret_3d"].mean()*100, win=sub["win"].mean()*100)
    print(f"  {label:<34} n={r['n']:>4} | 开买收盘{r['oc']:+5.2f}% (中位{r['med']:+5.2f}) 持3日{r['d3']:+5.2f}% 胜率{r['win']:4.1f}%")

print("\n── 总览 ──")
_summ(up, "全部涨幅榜上榜")

print("\n── 维度1: 净买入 vs 净卖出 ──")
_summ(up[up["net_amount"] > 0], "净买入(net>0)")
_summ(up[up["net_amount"] <= 0], "净卖出(net<=0)")

print("\n── 维度2: 席位性质(净买额>0) ──")
for col, label in [("net_机构", "机构净买"), ("net_游资", "游资净买"),
                   ("net_沪深股通", "沪深股通净买"), ("net_拉萨天团", "拉萨天团净买")]:
    _summ(up[(up[col] > 0) & (up["net_amount"] > 0)], f"{label}(且总净买)")

print("\n── 维度3: 净买入占比(净买入侧) ──")
b = up[up["net_amount"] > 0]
_summ(b[b["buy_ratio"] >= 0.10], "净买入占比>=10%(真抢筹)")
_summ(b[(b["buy_ratio"] > 0) & (b["buy_ratio"] < 0.10)], "净买入占比 0~10%")
_summ(b[b["buy_ratio"] <= 0], "占比<=0(口径异常)")

print("\n── 维度4: 席位组合(净买侧) ──")
_summ(up[(up["net_机构"] > 0) & (up["net_游资"] <= 0)], "纯机构净买(无游资)")
_summ(up[(up["net_机构"] > 0) & (up["net_游资"] > 0)], "机构+游资共振买")
_summ(up[(up["net_拉萨天团"] > 0)], "拉萨天团买入(接盘风险)")
_summ(up[(up["net_机构"] > 0) & (up["net_拉萨天团"] > 0)], "机构+拉萨同榜(分歧)")

print("\n── 维度5: 机构净买 × 净买入占比 ──")
_summ(up[(up["net_机构"] > 0) & (up["buy_ratio"] >= 0.10)], "机构净买+占比>=10%")
_summ(up[(up["net_机构"] > 0) & (up["buy_ratio"] >= 0.05)], "机构净买+占比>=5%")

print("\n=== DONE ===")
