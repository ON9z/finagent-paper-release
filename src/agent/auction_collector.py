"""集合竞价快照每日采集 → 观察层累积 (record-only)。

背景 (2026-09-10): 同花顺 auction_snapshot 是 FinAgent 唯一拿不到的盘前维度
(竞价价/竞价涨幅/未匹配量/竞价量比), 但 API **无历史** → 只能 forward 每日累积。
每个交易日 9:30(集合竞价 9:25 撮合完成后)采集一次, 落 observation_auction 表。
约 20 个月后(min_bets=20 观察判决)才够样本判「竞价强度」是否有 alpha。

守 regime 铁律: 属量价技术家族(21 死, [[finagent-gap-factor-dead]]), 期望=证伪而非找 alpha。

安全: 只写 observation_auction(观察层), 只读 stocks 表取宇宙; 不碰任何执行账本。
幂等: (date, thscode) 主键 + INSERT OR IGNORE, 当日重跑/半途崩了重跑都不重复。
限频: 每批 100 只 + 0.3s 间隔, 全宇宙 ~55-70 次请求 ≈ 40-60s, 注意别被封。
"""

from __future__ import annotations

import sqlite3
import time
from datetime import datetime

from src.simulation.execution_ledger import DB as MARKET_DB
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB = MARKET_DB
TABLE = "observation_auction"
BATCH = 100          # auction_snapshot 单次 1-100 只
SLEEP = 0.3          # 批次间隔(限频)

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    date TEXT NOT NULL,
    thscode TEXT NOT NULL,
    ticker TEXT,
    name TEXT,
    auction_price REAL,
    auction_pct REAL,
    auction_volume REAL,
    auction_amount REAL,
    auction_unmatched REAL,
    auction_turnover_pct REAL,
    auction_yesterday_ratio_pct REAL,
    auction_volume_ratio REAL,
    pre_close_price REAL,
    open_price REAL,
    last_price REAL,
    float_market_cap REAL,
    auction_phase TEXT,
    data_status TEXT,
    collected_at TEXT NOT NULL,
    PRIMARY KEY (date, thscode)
)"""

# 与响应 item[] 字段对齐(缺失字段落 NULL)
_ITEM_FIELDS = [
    "ticker", "name", "auction_price", "auction_pct", "auction_volume",
    "auction_amount", "auction_unmatched", "auction_turnover_pct",
    "auction_yesterday_ratio_pct", "auction_volume_ratio", "pre_close_price",
    "open_price", "last_price", "float_market_cap",
]


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB)
    # ⚠ 2026-09-21 5s → 30s。**实测赔付**：09-21 09:30:14 本采集 `status=failed, error=database is locked`
    #   （落库在 `scheduler_state.json` 的 `_status` 里，不在任何日志里）。
    #   当时全库唯一的持续写者是 tqsdk 会员排名抢拉（它每 10 个组合 commit 一次，
    #   而 WAL 已涨到 1.29 GB ⇒ **单次提交的写锁窗口 > 5 秒**）。
    #   ⇒ **代价是永久的**：本表 forward-only（同花顺 auction_snapshot **无历史**）⇒ 那天的竞价快照再也拿不回来。
    #   30s 是本项目别处已用的约定（见 `backfill_minute_tushare.py:18`「busy_timeout 30s」）。
    # ⚠ 2026-09-21 实测：抢拉的写锁窗口 **17.6 秒**（`BEGIN IMMEDIATE` 实测拿到锁耗时），
    #   而它自己的连接用 `busy_timeout=120000`（见 `scripts/tqsdk_ranking_pull.py:215`）。
    #   ⇒ 本采集原先 5 s（09:30 那次就是因此失败、**永久丢了一天**）；
    #     我先改 30 s，**实测后判定余量只有 1.7×（18 vs 30）太薄** ⇒ 对齐抢拉的 120 s 约定。
    #   ⚠ 该窗口会抖动（09:30 那次 > 5 s，现在 18 s），且 WAL 已 1.35 GB 未回收 ⇒ 需要更宽余量。
    c.execute("PRAGMA busy_timeout=120000")
    return c


def _universe() -> list[str]:
    """活跃 A 股 thscode 列表(code.market), 退市(delist_date)排除。"""
    c = _conn()
    try:
        rows = c.execute(
            "SELECT code, market FROM stocks WHERE delist_date IS NULL").fetchall()
        return [f"{code}.{mkt}" for code, mkt in rows if mkt in ("SH", "SZ", "BJ")]
    finally:
        c.close()


def collect(asof_date: str | None = None) -> dict:
    """采集当日集合竞价 final 快照落库。返回 {date, universe, fetched, inserted, batches}。"""
    from src.data.sources.th_finance_client import THFinanceClient, THApiError

    if asof_date is None:
        asof_date = datetime.now().strftime("%Y-%m-%d")
    th = THFinanceClient()
    if not th.api_key_configured:
        raise RuntimeError("HITHINK_FINANCE_API_KEY 未配置(.env), 无法采集竞价快照")

    universe = _universe()
    if not universe:
        raise RuntimeError("stocks 表无活跃 A 股, 竞价采集宇宙为空")

    c = _conn()
    inserted = 0
    fetched = 0
    done_batches = 0
    now_iso = datetime.now().isoformat(timespec="seconds")
    try:
        c.executescript(SCHEMA)
        c.commit()
        for i in range(0, len(universe), BATCH):
            batch = universe[i:i + BATCH]
            try:
                data = th.auction_snapshot(batch, stage="final")
            except THApiError as e:
                logger.warning("竞价批次失败(跳过, 不阻断): %s", str(e)[:200])
                time.sleep(SLEEP)
                continue
            item = data.get("item", []) if isinstance(data, dict) else []
            phase = data.get("auction_phase") if isinstance(data, dict) else None
            dstatus = data.get("data_status") if isinstance(data, dict) else None
            for r in item:
                thscode = r.get("thscode")
                if not thscode:
                    continue
                vals = [r.get(f) for f in _ITEM_FIELDS]
                c.execute(
                    f"INSERT OR IGNORE INTO {TABLE} "
                    f"(date,thscode,ticker,name,auction_price,auction_pct,auction_volume,"
                    f"auction_amount,auction_unmatched,auction_turnover_pct,"
                    f"auction_yesterday_ratio_pct,auction_volume_ratio,pre_close_price,"
                    f"open_price,last_price,float_market_cap,auction_phase,data_status,collected_at) "
                    f"VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (asof_date, thscode, *vals, phase, dstatus, now_iso))
                inserted += 1
            fetched += len(item)
            c.commit()
            done_batches += 1
            time.sleep(SLEEP)
    finally:
        c.close()

    logger.info("竞价采集 %s: 宇宙=%d 批=%d 取回=%d 落库=%d",
                asof_date, len(universe), done_batches, fetched, inserted)
    return {"date": asof_date, "universe": len(universe), "batches": done_batches,
            "fetched": fetched, "inserted": inserted}


def main() -> None:
    import sys
    asof = sys.argv[1] if len(sys.argv) > 1 else None
    print(collect(asof), flush=True)


if __name__ == "__main__":
    main()
