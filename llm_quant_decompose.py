"""精细反面验证: LLM 判 down 的「对手盘分歧」信号, 加上「上榜原因」语义后能否量化复现 75%?

LLM 40样本判 down 的 8 个事件, 上榜原因分三类:
  涨幅偏离(高位) 3 个 → 次日全跌(对)
  振幅15%        3 个 → 次日全跌(对)
  换手20%        2 个 → 次日全涨(LLM 错)
假设: 「高位(涨幅偏离) + 游资净卖 = 看空」比「游资净卖」更强, 可量化复现。

本脚本把 reason 分类(涨幅/跌幅/换手/振幅) × 席位特征(游资净卖/北向净卖/分歧) 交叉,
看哪个组合的 down 命中率接近 75%。若全部 ~52%, 则 LLM 的 75% 是 8 样本偶然 或 不可量化。
"""
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import pandas as pd

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = "2026-06-01"
BEFORE = "2026-09-01"


def cls(r: str) -> str:
    r = str(r)
    if "涨幅" in r or "涨停" in r:
        return "涨幅(高位)"
    if "跌幅" in r or "跌停" in r:
        return "跌幅(低位)"
    if "换手" in r:
        return "换手(异动)"
    if "振幅" in r:
        return "振幅(异动)"
    return "其他"


def main():
    conn = sqlite3.connect(DB, timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")
    d = pd.read_sql_query(
        """
        SELECT date, code, name, MAX(reason) AS reason,
               SUM(CASE WHEN seat_type='机构' THEN net ELSE 0 END) AS inst_net,
               SUM(CASE WHEN seat_type='游资' THEN net ELSE 0 END) AS hot_net,
               SUM(CASE WHEN seat_type='拉萨天团' THEN net ELSE 0 END) AS lhasa_net,
               SUM(CASE WHEN seat_type='沪深股通' THEN net ELSE 0 END) AS north_net
        FROM dragon_tiger_seat
        WHERE date >= ? AND date <= ?
        GROUP BY date, code
        HAVING SUM(CASE WHEN seat_type='机构' THEN net ELSE 0 END) > 0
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
    d = d.merge(px, on=["date", "code"], how="left").dropna(subset=["next_chg"])
    d["cls"] = d["reason"].apply(cls)
    d["up"] = d["next_chg"] > 0
    d["分歧"] = (d["hot_net"] + d["north_net"]) < -d["inst_net"]  # 游资+北向净卖 > 机构买

    n = len(d)
    print(f"全量 {n} 个事件, 基线(一律看多)命中 {d['up'].mean()*100:.1f}%\n", flush=True)

    print("== reason 分类 × 席位 的「看空→次日真跌」命中率 ==", flush=True)
    print("(格式: 命中/样本 = 命中率%)", flush=True)
    for c in ["涨幅(高位)", "跌幅(低位)", "换手(异动)", "振幅(异动)"]:
        sub = d[d["cls"] == c]
        if len(sub) == 0:
            continue
        print(f"\n[{c}] n={len(sub)}, 基线命中 {(sub['up'].mean())*100:.0f}%", flush=True)
        # 三个看空条件
        conds = {
            "游资净卖": sub["hot_net"] < 0,
            "北向净卖": sub["north_net"] < 0,
            "分歧(游资+北向卖>机构买)": sub["分歧"],
        }
        for name, cond in conds.items():
            k = cond.sum()
            if k == 0:
                print(f"    {name:22s}: 无样本", flush=True)
                continue
            hit = (cond & ~sub["up"]).sum()
            print(f"    {name:22s}: {hit}/{k} = {hit/k*100:.1f}%", flush=True)


if __name__ == "__main__":
    main()
