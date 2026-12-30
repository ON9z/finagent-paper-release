# -*- coding: utf-8 -*-
"""回补 stock_daily.turnover (换手率) — 统一为分数制(0.1023 = 10.23%)。

背景(根因):
- sina K线接口(money.finance.sina.com.cn)无换手率, `_fetch_daily_sina` 恒写 turnover=0.0。
- 主抓取走 sina(快且稳) → turnover 恒 0; baostock/akshare 兜底才有换手率, 但兜底只在
  sina 被 HTTP 456 封禁时触发 → 换手率「间歇性」非零(08-19/08-25 部分, 08-20~08-24 几乎全 0)。
- 量纲混乱: akshare `stock_zh_a_daily` 返回分数(0.1023=10.23%), baostock `turn` 返回百分数
  (10.23=10.23%)。本脚本统一回补为分数制(与 `build_activity_pool` 的 `min_turnover=0.01`=1% 一致)。

用法:
  python scripts/backfill_turnover.py                        # 回补 08-19 ~ 08-25(默认窗口)
  python scripts/backfill_turnover.py --start 2026-08-20 --end 2026-08-24
  python scripts/backfill_turnover.py --latest               # 前向: 仅回补最新交易日(turnover=0 且 amount>10M)
  python scripts/backfill_turnover.py --latest --limit 50    # 前向: 先试跑 50 只

约束(遵守 [[finagent-baostock]] 硬约束): 串行单码查询(禁并发), 走 baostock_client 已有
熔断器 + 30s socket 超时, 单日请求量 << 5万上限。
"""
from __future__ import annotations

import argparse
import io
import sqlite3
import sys
import time
from datetime import date

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, r"C:/Users/<USER>\finagent")

MARKET_DATA_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 活跃池候选门槛: 换手率只对 amount > 该值的股票有意义(其余被 amount 过滤)。
# 取 aggressive(10M) 下限, 覆盖 defensive(20M)。
MIN_AMOUNT = 10_000_000


def _trading_days_in_range(start: str, end: str, conn: sqlite3.Connection) -> list[str]:
    """stock_daily 里 [start, end] 内有 close>0 bar 的交易日(升序)。"""
    rows = conn.execute(
        "SELECT DISTINCT date FROM stock_daily WHERE date BETWEEN ? AND ? AND close>0 ORDER BY date",
        (start, end),
    ).fetchall()
    return [r[0] for r in rows]


def _codes_to_backfill(days: list[str], conn: sqlite3.Connection,
                       amount_filter: bool) -> list[str]:
    """需要回补的股票代码(去重)。

    amount_filter=True(前向): 仅 amount>MIN_AMOUNT 且 turnover=0 的码。
    amount_filter=False(历史): 全部 close>0 的码(统一量纲, 含已错误的百分数行)。
    """
    placeholders = ",".join("?" for _ in days)
    if amount_filter:
        sql = (
            f"SELECT DISTINCT code FROM stock_daily WHERE date IN ({placeholders}) "
            f"AND close>0 AND amount>{MIN_AMOUNT} AND turnover=0 ORDER BY code"
        )
    else:
        sql = (
            f"SELECT DISTINCT code FROM stock_daily WHERE date IN ({placeholders}) "
            f"AND close>0 ORDER BY code"
        )
    return [r[0] for r in conn.execute(sql, days)]


def main() -> int:
    ap = argparse.ArgumentParser(description="回补 stock_daily.turnover (分数制)")
    ap.add_argument("--start", default="2026-08-19")
    ap.add_argument("--end", default="2026-08-25")
    ap.add_argument("--latest", action="store_true",
                    help="前向模式: 仅回补最新交易日 turnover=0 且 amount>10M 的码")
    ap.add_argument("--limit", type=int, default=0, help="仅处理前 N 只(试跑用)")
    args = ap.parse_args()

    conn = sqlite3.connect(MARKET_DATA_DB, timeout=30)

    if args.latest:
        latest = conn.execute(
            "SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()[0]
        if not latest:
            print("无数据"); return 1
        days = [latest]
        amount_filter = True
        print(f"[前向] 最新交易日={latest}, 仅回补 turnover=0 且 amount>{MIN_AMOUNT/1e4:.0f}万 的码")
    else:
        days = _trading_days_in_range(args.start, args.end, conn)
        amount_filter = False
        print(f"[历史] 交易日 {len(days)} 个: {days[0]} ~ {days[-1]}")
        print("[历史] 回补全部 close>0 码(统一量纲: 分数制)")

    codes = _codes_to_backfill(days, conn, amount_filter)
    if args.limit:
        codes = codes[:args.limit]
    total = len(codes)
    print(f"待回补 {total} 只")

    if total == 0:
        conn.close(); return 0

    from src.data.sources.baostock_client import get_stock_daily

    start, end = days[0], days[-1]
    day_set = set(days)
    ok = fail = updated = 0
    t0 = time.time()
    for i, code in enumerate(codes):
        try:
            df = get_stock_daily(code, start, end)
        except Exception:
            df = None
        if df is None or df.empty:
            fail += 1
        else:
            ok += 1
            for _, row in df.iterrows():
                d = str(row["date"])
                if len(d) == 8:  # baostock 返回 YYYYMMDD → ISO
                    d = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
                if d not in day_set:
                    continue
                to = float(row.get("turnover", 0) or 0)
                conn.execute(
                    "UPDATE stock_daily SET turnover=? WHERE code=? AND date=?",
                    (to, code, d),
                )
                updated += 1
            # ★ 2026-09-21 修（同 scripts/tqsdk_ranking_pull.py 的缺陷类）：
            #   每个代码处理完立刻提交。原实现只在 `% 200`/`% 20` 提交 ⇒ 写事务
            #   横跨最多 20~200 次 `get_stock_daily` 网络往返。下面的 `% N` 提交
            #   保留（现在只是冗余的空提交，无害）。
            conn.commit()
        if (i + 1) % 200 == 0:
            el = time.time() - t0
            rate = (i + 1) / el
            eta = (total - i - 1) / rate / 60
            print(f"  {i+1}/{total} ({100*(i+1)/total:.0f}%) ok={ok} fail={fail} "
                  f"{rate:.1f} 只/s 剩余~{eta:.0f}min", flush=True)
        elif (i + 1) % 20 == 0:
            conn.commit()

    conn.commit()
    el = time.time() - t0
    print(f"\n完成: {total} 只, 成功 {ok}, 失败 {fail}, 更新行 {updated}, "
          f"耗时 {el/60:.1f}min")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
