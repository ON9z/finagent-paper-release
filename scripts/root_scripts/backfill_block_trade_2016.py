"""大宗交易历史回补 2016 → 今 (Eastmoney RPT_DATA_BLOCKTRADE) — 2026-09-02。

背景: 用户指令「全部数据都要回补10年」。block_trades 表现仅 4599 行(2026-07-06 起,
每日流水线仅拉最近 30 日), 缺 2016-2026 历史。大宗交易折溢价率(premium_ratio) + 买卖席位
是机构异动信号, 与已回补的 dragon_tiger_seat 同属「稀疏机构事件」家族(有 alpha 潜力的方向)。

数据源: 复用 src.data.market.block_trade.fetch_block_trades_direct(单日, 幂等 DELETE+INSERT)。
逐日遍历 2016-01-01 ~ 今 的所有交易日, 跳过已覆盖日(block_trades 有该日数据)。

⚠ 需在 ps/pcf 回补(b6dtsab4y)完成后运行 —— market_data.db 写锁竞争:
fetch_block_trades_direct 已加 busy_timeout=60s, 但 ps/pcf 每 50 只(~200s)才 commit 一次,
并发会每单日阻塞 200s, ~2500 日 = 不可接受。故本脚本默认 --wait-pspcf: 先等 ps/pcf 完成再跑。

成本: ~2500 交易日 × (0.5s API + DB) ≈ 40-60min, 串行 + 0.5s 间隔。

用法:
    python backfill_block_trade_2016.py --limit 5          # 试跑 5 日(含 2016 验证)
    python backfill_block_trade_2016.py --resume           # 全量续跑(跳过已覆盖)
"""
import argparse
import sqlite3
import sys
import time
from datetime import date

sys.path.insert(0, ".")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = date(2016, 1, 4)   # 首个交易日


def trading_days() -> list[date]:
    """2016-01-04 → 今 的全部交易日。优先日历缓存, 不足则回退 trading_calendar 表。"""
    from src.utils.calendar import get_calendar
    cal = get_calendar()
    days = [d for d in cal._trading_dates if SINCE <= d <= date.today()]
    if len(days) > 2000:   # 日历完整(约 2500 日)
        return days
    # 回退: trading_calendar 表
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")
    rows = conn.execute(
        "SELECT DISTINCT cal_date FROM trading_calendar WHERE cal_date BETWEEN ? AND ? "
        "AND is_open=1 ORDER BY cal_date",
        (SINCE.isoformat(), date.today().isoformat()),
    ).fetchall()
    conn.close()
    out = []
    for (ds,) in rows:
        try:
            out.append(date.fromisoformat(str(ds)[:10]))
        except ValueError:
            pass
    return out


def covered_dates() -> set[str]:
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")
    rows = conn.execute("SELECT DISTINCT date FROM block_trades").fetchall()
    conn.close()
    return {r[0] for r in rows}


def main():
    p = argparse.ArgumentParser(description="大宗交易历史回补 2016")
    p.add_argument("--limit", type=int, default=None, help="只跑前 N 个未覆盖日")
    p.add_argument("--resume", action="store_true", help="跳过已覆盖日")
    p.add_argument("--no-wait", action="store_true", help="不等 ps/pcf 完成(默认等待)")
    args = p.parse_args()

    from src.data.market.block_trade import fetch_block_trades_direct

    days = trading_days()
    print(f"交易日 {len(days)} 个, 范围 {days[0]} ~ {days[-1]}", flush=True)

    if not args.no_wait:
        _wait_pspcf()

    covered = covered_dates() if args.resume or args.limit else set()
    todo = [d for d in days if d.isoformat() not in covered]
    if args.limit:
        todo = todo[: args.limit]
    print(f"待回补 {len(todo)} 日 (已覆盖 {len(covered)})", flush=True)

    total = fail = 0
    t0 = time.time()
    for i, d in enumerate(todo):
        ds = d.isoformat()
        try:
            n = fetch_block_trades_direct(ds)
            total += n
        except Exception as e:
            fail += 1
            print(f"  {ds}: 异常 {str(e)[:80]}", flush=True)
        if (i + 1) % 50 == 0:
            el = time.time() - t0
            print(f"  [{i+1}/{len(todo)}] 累计 {total} 条 / 失败 {fail} | "
                  f"单日 {el/(i+1):.2f}s ETA {el/(i+1)*(len(todo)-i-1)/60:.0f}min", flush=True)
        time.sleep(0.5)

    el = time.time() - t0
    print(f"\n完成: {total} 条 / 失败 {fail} 日 (共 {len(todo)} 日, 耗时 {el/60:.0f}min)", flush=True)


def _wait_pspcf():
    """等待 ps/pcf 回补(b6dtsab4y)完成: valuation_baostock_hist 行数接近全宇宙×2500 日, 或 10min 无增长。"""
    import subprocess
    print("等待 ps/pcf 回补完成(每 5min 查一次)...", flush=True)
    total_expected = 17_000_000  # ~7106 只 × ~2400 日(保守阈值)
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")
    last = conn.execute("SELECT COUNT(*) FROM valuation_baostock_hist").fetchone()[0]
    stall = 0
    while True:
        if last >= total_expected:
            break
        time.sleep(300)
        cur = conn.execute("SELECT COUNT(*) FROM valuation_baostock_hist").fetchone()[0]
        if cur == last:
            stall += 1
            if stall >= 3:  # 15min 无增长 = 完成或卡死
                break
        else:
            stall = 0
        print(f"  ps/pcf 进度 {cur:,} 行 (目标 {total_expected:,})", flush=True)
        last = cur
    conn.close()
    print("ps/pcf 完成(或行数达标), 开始大宗交易回补", flush=True)


if __name__ == "__main__":
    main()
