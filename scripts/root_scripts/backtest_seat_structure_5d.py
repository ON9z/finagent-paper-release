"""对手盘结构能否排序「5日超额」? (先量化验证, 再谈 LLM 读博弈)

背景: LLM 读龙虎榜次日方向已证伪(v2 200样本 53.2%≈掷硬币)。但 dt_inst_net 的 alpha 在
「5日持有」(5日超额+1.13% t=4.7), 日 IC≈0(成员资格非排序)。故正确靶子是「5日」而非「次日」。

本脚本回答: 在「机构净买>0」事件上, 对手盘结构(游资/北向/拉萨净买 + 分歧度)能否排序
「5日超额收益」? 若排序 IC 显著, 说明对手盘结构有信息, 值得 LLM 深入; 若无, 整个「读博弈」方向证伪。

数据: dragon_tiger_seat(10年) join stock_daily_qfq(close 算 5日收益), 市场等权基准。
"""
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
HOLD = 5


def main():
    conn = sqlite3.connect(DB, timeout=120)
    conn.execute("PRAGMA busy_timeout=120000")

    # 事件: 机构净买>0, 聚合对手盘结构
    ev = pd.read_sql_query(
        """
        SELECT date, code,
               SUM(CASE WHEN seat_type='机构' THEN net ELSE 0 END) AS inst_net,
               SUM(CASE WHEN seat_type='游资' THEN net ELSE 0 END) AS hot_net,
               SUM(CASE WHEN seat_type='拉萨天团' THEN net ELSE 0 END) AS lhasa_net,
               SUM(CASE WHEN seat_type='沪深股通' THEN net ELSE 0 END) AS north_net
        FROM dragon_tiger_seat
        WHERE date >= '2016-01-01' AND date <= '2026-08-25'
        GROUP BY date, code
        HAVING SUM(CASE WHEN seat_type='机构' THEN net ELSE 0 END) > 0
        """,
        conn,
    )
    ev["divergence"] = ev["inst_net"] + ev["hot_net"] + ev["north_net"]  # 三路合计
    print(f"事件(机构净买>0, 10年): {len(ev):,}", flush=True)

    # qfq close → 5日收益
    px = pd.read_sql_query(
        """
        SELECT code, date, close,
               LEAD(close, 5) OVER (PARTITION BY code ORDER BY date) / close - 1 AS fwd5
        FROM stock_daily_qfq
        WHERE date >= '2016-01-01'
        """,
        conn,
    )
    # 市场等权 5日收益
    mkt = px.groupby("date")["fwd5"].mean().rename("mkt5")
    px = px.merge(mkt, left_on="date", right_index=True, how="left")
    px["excess5"] = px["fwd5"] - px["mkt5"]
    conn.close()

    px["date"] = px["date"].astype(str)
    d = ev.merge(px[["code", "date", "fwd5", "excess5"]], on=["date", "code"], how="left")
    d = d.dropna(subset=["excess5"])
    print(f"有 5日收益的事件: {len(d):,}\n", flush=True)

    feats = {
        "inst_net(机构净买,基线)": "inst_net",
        "hot_net(游资净买)": "hot_net",
        "north_net(北向净买)": "north_net",
        "lhasa_net(拉萨净买)": "lhasa_net",
        "divergence(机构+游资+北向)": "divergence",
    }
    print(f"== 对手盘结构 vs 5日超额 的横截面 rank IC (10年 pooled) ==", flush=True)
    print(f"{'特征':28s} {'IC':>8s} {'t值':>7s}  {'多空(top-bottom)超额':>12s}", flush=True)
    for name, col in feats.items():
        sub = d[["date", col, "excess5"]].dropna()
        if len(sub) == 0:
            print(f"  {name:26s}: 无样本", flush=True)
            continue
        # 逐日 rank IC
        sub["r"] = sub.groupby("date")[col].rank(pct=True)
        sub["e"] = sub.groupby("date")["excess5"].rank(pct=True)
        ic = sub.groupby("date").apply(lambda g: g["r"].corr(g["e"]))
        ic_mean = ic.mean()
        ic_t = ic_mean / (ic.std() / np.sqrt(len(ic))) if ic.std() > 0 else 0
        # 多空: 每日 top20% vs bottom20% 的平均超额
        def _ls(g):
            q = g[col].quantile(0.8), g[col].quantile(0.2)
            top = g[g[col] >= q[0]]["excess5"].mean()
            bot = g[g[col] <= q[1]]["excess5"].mean()
            return pd.Series({"top": top, "bot": bot})
        ls = sub.groupby("date").apply(_ls)
        spread = (ls["top"] - ls["bot"]).mean()
        print(f"  {name:26s} {ic_mean:+8.4f} {ic_t:+7.2f}  {spread*100:+11.3f}%", flush=True)

    print("\n注: 5日收益为前复权 close 的 LEAD(5)/close-1 减市场等权; 事件截至 2026-08-25(留 5日)。", flush=True)


if __name__ == "__main__":
    main()
