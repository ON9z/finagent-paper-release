"""情绪温度 observation_sentiment 历史回补 — 2026-09-13。

背景: 情绪温度(short_term_sentiment.sentiment_temperature)已建、落库函数已建,
但从未回补历史 → observation_sentiment 只有 1 行(09-11), 「喂研究员」观察层空转。
本脚本回补历史, 补齐观察层语义(record-only, 非交易信号 — 题材/涨停派生因子已证伪)。

口径: 逐交易日调 sentiment_temperature(date), INSERT OR REPLACE 幂等。
      情绪温度 0-100 由 4 分量(涨停数/晋级率/赚钱效应/最高连板)等权 clip 而来,
      纯从 stock_daily.close 日间变化计算, 无未来函数(每日期只用到 <=date 数据)。

用法:
    python backfill_sentiment_observation.py --since 2026-08-15   # 聚焦窗口(快)
    python backfill_sentiment_observation.py                      # 全历史(慢, 2016+)
"""
import argparse
import sqlite3
import sys

sys.path.insert(0, ".")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def trading_dates(since: str | None) -> list[str]:
    conn = sqlite3.connect(DB, timeout=30)
    try:
        if since:
            rows = conn.execute(
                "SELECT DISTINCT date FROM stock_daily WHERE date>=? AND close>0 "
                "ORDER BY date", (since,)).fetchall()
        else:
            rows = conn.execute(
                "SELECT DISTINCT date FROM stock_daily WHERE close>0 "
                "ORDER BY date").fetchall()
    finally:
        conn.close()
    return [r[0] for r in rows]


def main(since: str | None):
    from src.analysis.short_term_sentiment import sentiment_temperature

    dates = trading_dates(since)
    if not dates:
        print("无交易日"); return 1
    print(f"回补 {len(dates)} 个交易日 {dates[0]} ~ {dates[-1]}", flush=True)

    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=30000")
    ok = skip = 0
    for i, d in enumerate(dates):
        try:
            data = sentiment_temperature(d)
            if not data or not data.get("date"):
                skip += 1
                continue
            conn.execute(
                """INSERT OR REPLACE INTO observation_sentiment
                   (date, temperature, cycle, limit_up_count, max_board,
                    promotion_rate, money_effect, collected_at)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (data["date"], data["temperature"], data["cycle"],
                 data["limit_up_count"], data["max_board"],
                 data["promotion_rate"], data["money_effect"],
                 "backfill"))
            ok += 1
        except Exception as e:
            skip += 1
        if (i + 1) % 50 == 0:
            conn.commit()
            print(f"  [{i+1}/{len(dates)}] ok={ok} skip={skip}", flush=True)
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM observation_sentiment").fetchone()[0]
    conn.close()
    print(f"完成: ok={ok} skip={skip}, observation_sentiment 累计 {total} 行", flush=True)
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default=None, help="起始日 ISO (缺省=全历史)")
    args = ap.parse_args()
    sys.exit(main(args.since))
