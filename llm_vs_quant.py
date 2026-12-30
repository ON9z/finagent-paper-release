"""反面验证: LLM 读博弈的 75% down 命中率, 能否被「量化特征」复现?

LLM 探针结论: 在「机构净买>0」样本里, LLM 判 down 的 8 个事件次日真跌 6 个(75%)。
LLM 的 reason 全是「游资净卖 + 北向净卖 + 机构买入不足以抵消」→ 本质是「对手盘分歧」信号。

本脚本回答关键反面: 这个「分歧」信号是不是简单线性可表达的? 若是, 量化特征也能 ~75%,
说明 LLM 只是「发现者」(研究员化价值) 而非「独有预测器」; 若量化特征达不到, LLM 有独有语义增量。

量化特征(全在「机构净买>0」样本上, 复现 LLM 的看空逻辑):
  1. hot_net < 0                     (游资净卖)
  2. north_net < 0                   (北向净卖)
  3. hot_net + north_net < 0         (游资+北向净卖)
  4. hot_net + north_net < -inst_net (游资+北向净卖 > 机构净买 = 分歧看空)
  5. inst_net < |hot_net|            (机构买 < 游资卖)
每特征: 看空条件命中后, 次日真跌占比(=down 命中率), 与 LLM 的 75% 对比。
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
SINCE = "2026-06-01"
BEFORE = "2026-09-01"


def main():
    conn = sqlite3.connect(DB, timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")

    events = pd.read_sql_query(
        """
        SELECT date, code, name,
               SUM(CASE WHEN seat_type='机构' THEN net ELSE 0 END) AS inst_net,
               SUM(CASE WHEN seat_type='游资' THEN net ELSE 0 END) AS hot_net,
               SUM(CASE WHEN seat_type='拉萨天团' THEN net ELSE 0 END) AS lhasa_net,
               SUM(CASE WHEN seat_type='沪深股通' THEN net ELSE 0 END) AS north_net
        FROM dragon_tiger_seat
        WHERE date >= ? AND date <= ?
        GROUP BY date, code
        HAVING SUM(CASE WHEN seat_type='机构' THEN net ELSE 0 END) > 0
        ORDER BY date
        """,
        conn, params=(SINCE, BEFORE),
    )
    px = pd.read_sql_query(
        f"""SELECT code, date, change_pct,
               LEAD(change_pct) OVER (PARTITION BY code ORDER BY date) AS next_chg
            FROM stock_daily WHERE date >= '{SINCE}'""",
        conn,
    )
    conn.close()
    px["date"] = px["date"].astype(str)
    d = events.merge(px, on=["date", "code"], how="left").dropna(subset=["next_chg"])

    up = d["next_chg"] > 0
    n = len(d)
    print(f"全量样本(机构净买>0, 有次日收益): {n} 个", flush=True)
    print(f"基线(一律看多)命中率: {up.mean()*100:.1f}%\n", flush=True)

    feats = {
        "1 hot_net<0(游资净卖)": d["hot_net"] < 0,
        "2 north_net<0(北向净卖)": d["north_net"] < 0,
        "3 游资+北向净卖": (d["hot_net"] + d["north_net"]) < 0,
        "4 游资+北向净卖>机构买(分歧)": (d["hot_net"] + d["north_net"]) < -d["inst_net"],
        "5 机构买<游资卖": d["inst_net"] < -d["hot_net"],
    }
    print("== 各量化特征「看空」后的次日真跌占比(=down 命中率, 对比 LLM 75%) ==", flush=True)
    for name, cond in feats.items():
        k = cond.sum()
        if k == 0:
            print(f"  {name:32s}: 0 个(无样本)", flush=True)
            continue
        hit = (cond & ~up).sum()
        print(f"  {name:32s}: {hit}/{k} = {hit/k*100:.1f}%", flush=True)

    # 组合: LLM 判 down 的 8 个事件, 哪些量化特征能捕获?
    print("\n== 注意: 上面的命中率是「全量」口径, LLM 是「40 样本」口径, 需同口径对比 ==", flush=True)
    print("(LLM 40样本 down 命中 75%, 但 40 样本 vs 全量 800 样本, 需看全量下同类特征是否也 75%)", flush=True)


if __name__ == "__main__":
    main()
