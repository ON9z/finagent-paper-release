"""分钟级历史数据回补 — Baostock 5分钟线补齐分钟模型训练集。

背景: 分钟模型 (trainer.train_minute_model) 当前只训 akshare stock_zh_a_minute 的
前 50 只股票(数据量少、历史浅)。Baostock 提供 1999 年起的 5/15/30/60 分钟线(前复权),
一次请求返回一只股票整段历史。串行回补训练池股票, 补齐训练数据量。

约束(必须遵守): Baostock 每日 ≤5 万请求(黑名单) + 禁并发。本脚本串行 + 每只 0.2s 间隔,
默认训练池 ~150 只 ≈ 150 请求(预算 0.3%)。

数据源: baostock query_history_k_data_plus(frequency, adjustflag="2" 前复权)
落库: minute_bars.db 的 minute_bars_hist 表 (code, day, open, high, low, close, volume, amount)
语义: volume/amount 为每根增量(非累计); 前复权修正跨除权除息假涨跌(与 P3 复权修复同源)。
      ⚠️ 与 live 采集的 minute_bars 表(不复权、累计量)语义不同, 勿混用。

用法:
    python backfill_minute_history.py                 # 回补默认训练池(近1年 5分钟)
    python backfill_minute_history.py --init          # 初始化表
    python backfill_minute_history.py --codes 600519,000858 --days 180 --freq 5
    python backfill_minute_history.py --limit 50      # 只回补前 50 只
"""

import argparse
import sys
import sqlite3
import time
from datetime import date, timedelta

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"


def _default_codes() -> list[str]:
    """默认回补训练池(与 src/ml/trainer.py TrainingDataPipeline.symbols 一致)。"""
    try:
        from src.ml.trainer import TrainingDataPipeline
        return TrainingDataPipeline().symbols
    except Exception:
        return ["600519", "000858", "300750", "601318", "600036"]


def init_table():
    conn = sqlite3.connect(DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS minute_bars_hist (
            code TEXT, day TEXT, open REAL, high REAL, low REAL,
            close REAL, volume REAL, amount REAL,
            PRIMARY KEY (code, day)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_mbh_code ON minute_bars_hist(code)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_mbh_day ON minute_bars_hist(day)")
    conn.commit()
    conn.close()
    print("表 minute_bars_hist 已就绪")


def backfill(codes, days, freq, limit, sleep=0.2) -> dict:
    from src.data.sources.baostock_client import get_minute_history

    codes = list(dict.fromkeys(codes))[:limit]  # 去重保序 + 限量
    end = date.today().strftime("%Y-%m-%d")
    start = (date.today() - timedelta(days=days)).strftime("%Y-%m-%d")
    print(f"回补 {len(codes)} 只股票的 {freq} 分钟线 ({start} ~ {end})...")

    conn = sqlite3.connect(DB)
    total_bars = ok = 0
    t0 = time.time()
    for i, code in enumerate(codes):
        try:
            df = get_minute_history(code, start, end, frequency=freq)
            if df is None or len(df) == 0:
                continue
            rows = [(code, r["day"], r["open"], r["high"], r["low"],
                     r["close"], r["volume"], r["amount"]) for _, r in df.iterrows()]
            conn.executemany(
                "INSERT OR REPLACE INTO minute_bars_hist VALUES (?,?,?,?,?,?,?,?)", rows)
            conn.commit()  # 每只提交, 释放写锁, 避免长时间占用
            total_bars += len(rows)
            ok += 1
            if (i + 1) % 10 == 0 or i + 1 == len(codes):
                el = time.time() - t0
                print(f"  [{i+1}/{len(codes)}] {code}: {len(rows)} bars "
                      f"(累计 {total_bars}, 已用 {el:.0f}s)")
        except Exception as e:
            print(f"  [{i+1}/{len(codes)}] {code}: 失败 {e}")
        time.sleep(sleep)  # 串行 + 间隔, 遵守禁并发 + 分钟线 QPS 限制

    conn.close()
    print(f"\n完成: {ok}/{len(codes)} 只成功, 累计 {total_bars} bars")
    return {"ok": ok, "bars": total_bars}


def stats():
    conn = sqlite3.connect(DB)
    rows = conn.execute("SELECT COUNT(*) FROM minute_bars_hist").fetchone()[0]
    codes = conn.execute("SELECT COUNT(DISTINCT code) FROM minute_bars_hist").fetchone()[0]
    days = conn.execute(
        "SELECT COUNT(DISTINCT substr(day,1,10)) FROM minute_bars_hist").fetchone()[0]
    conn.close()
    print(f"minute_bars_hist 累计: {rows} 行, {codes} 只, {days} 个交易日")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Baostock 5分钟历史分钟线回补")
    p.add_argument("--init", action="store_true", help="初始化表结构")
    p.add_argument("--codes", type=str, default="", help="逗号分隔代码, 默认训练池")
    p.add_argument("--days", type=int, default=365, help="回补近 N 天(默认 365)")
    p.add_argument("--freq", type=str, default="5", help="频率 5/15/30/60(默认 5)")
    p.add_argument("--limit", type=int, default=300, help="最多回补 N 只(默认 300)")
    p.add_argument("--stats", action="store_true", help="仅打印统计")
    args = p.parse_args()

    init_table()
    if args.stats:
        stats()
    elif args.init:
        stats()
    else:
        codes = ([c.strip() for c in args.codes.split(",") if c.strip()]
                 if args.codes else _default_codes())
        backfill(codes, args.days, args.freq, args.limit)
        stats()
