"""股票宇宙同步 — 每日对比 baostock 全市场列表 vs stocks 表。

职责:
  1. 补全新上市股票 / ETF（INSERT 到 stocks 表 + 回补日线）
  2. 标记退市代码（写 delist_date，不删除，保留历史，供日线采集跳过）
  3. 识别僵尸代码（仍挂牌但长期无日线，疑似长期停牌 / 冻结）

数据源: baostock `query_all_stock`（单次调用返回全市场当前列表 + tradeStatus），
与 Sina 完全独立、不受 IP 限流影响，因此是「权威当前宇宙」的可靠来源。
2026-08-20 实测: 对比 stocks 表发现 520 只新 ETF（87 沪 + 433 深）、
99 只退市 ETF（13 深 + 86 沪）—— 均为 ETF 轮动，股票主表稳定。

调用方式:
  - 一次性补全:  `python -m src.data.universe --backfill-start 20220101`
  - 每日检查:    在 DailyPipeline.fetch_market_data 开头调用 sync_stock_universe()
"""

from __future__ import annotations

import sqlite3
import sys
import time
from datetime import date, datetime, timedelta

from src.data.sources import baostock_client
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

_DB_PATH = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# ⚠ 2026-09-21 加：本模块的两处连接**原都没有超时**（sqlite3 默认 5s）——
#   实测代价：DB 有活跃写者时，5s 内拿不到写锁就会 `database is locked`（当天实测
#   需要 **30s** 才拿到）。二者都是**有调度的写者**，故与仓库既有约定一致取 **180s**
#   （同 `migrate_futures_daily_add_src.py:77` / `futures_daily_fallback.py:159`）。
_BUSY_TIMEOUT_MS = 180000


# 完整性熔断阈值: A股(约5300只)+ETF(约1500只)过滤后宇宙约 6800 只。
# 若抓取到的宇宙远小于此(如 baostock 超时只返回前几千只), 跳过同步以免误标退市。
MIN_UNIVERSE = 4000
# 退市标记熔断: 单次标退数量超过此值视为异常(正常每日退市仅个位数)。
GONE_GUARD = 300


# ---------------------------------------------------------------------------
# 代码分类
# ---------------------------------------------------------------------------
def _market_prefix(code: str) -> str:
    """6 位代码 → baostock 市场前缀。5/6/9 沪市, 其余深市。"""
    return "sh" if code[0] in ("5", "6", "9") else "sz"


def _is_tradeable(market: str, code: str) -> bool:
    """是否可交易的 A 股股票或 ETF（排除指数 / B 股 / 北交所 / 老三板）。"""
    # 指数: 上证 sh.000xxx, 深证 sz.399xxx
    if market == "sh" and code.startswith("000"):
        return False
    if market == "sz" and code.startswith("399"):
        return False
    # B 股(9/2) / 北交所(8/4) / 老三板(4)
    if code[0] in ("4", "8", "9", "2"):
        return False
    return True


def _market_of(code: str) -> str:
    """6 位代码 → FinAgent market 字段 (SH/SZ/BJ)。"""
    if code[0] in ("4", "8"):
        return "BJ"
    return "SH" if code[0] in ("5", "6", "9") else "SZ"


# ---------------------------------------------------------------------------
# 宇宙获取
# ---------------------------------------------------------------------------
def fetch_universe(day: str | None = None) -> dict[str, str] | None:
    """当前全市场可交易股票+ETF 列表 {code: name}。失败返回 None。

    baostock `query_all_stock` 只对已入库的交易日有数据；当天盘后/凌晨
    可能尚未入库，因此按天回退（最多 10 个自然日），取最近一个有数据的快照。
    """
    start = date.today() if day is None else datetime.strptime(day, "%Y%m%d").date()
    for back in range(10):
        d = (start - timedelta(days=back)).strftime("%Y%m%d")
        rows = baostock_client.get_all_stocks(d)
        if rows:
            break
    else:
        return None
    out: dict[str, str] = {}
    for r in rows:
        code, mkt = r["code"], r["market"]
        # trade_status: "1"=正常交易, "0"=停牌(如重大资产重组停牌)。停牌≠退市,
        # 仍属「上市」应纳入宇宙; 真正退市的代码根本不会出现在 query_all_stock 里。
        # 若按 trade_status!=1 过滤, 会把停牌股误判为退市标 delist_date(2026-08-20 修复)。
        if not _is_tradeable(mkt, code):
            continue
        out[code] = r["name"]
    return out


# ---------------------------------------------------------------------------
# 日线回补
# ---------------------------------------------------------------------------
def _backfill_daily(codes: list[str], start: str, end: str) -> int:
    """用 baostock 回补一批代码的日线，INSERT OR IGNORE 写入 stock_daily。

    Returns:
        实际写入的 bar 数。
    """
    conn = sqlite3.connect(_DB_PATH, timeout=_BUSY_TIMEOUT_MS / 1000)
    total = 0
    _fail_n = 0                     # 失败的代码数（见下方 except 的注释）
    _fail_kind: dict[str, int] = {}  # 失败原因 → 次数
    try:
        for i, code in enumerate(codes):
            try:
                df = baostock_client.get_stock_daily(code, start, end)
                if df is None or df.empty:
                    continue
                rows = []
                for _, r in df.iterrows():
                    # baostock `_query` 返回的 date 是 YYYYMMDD(无横杠), 但 stock_daily.date
                    # 是 SQLAlchemy Date 列, 规范格式 YYYY-MM-DD。这里统一归一化, 否则这批
                    # 回补数据与主流水线(YYYY-MM-DD)格式不一致, 导致日线查询/去重/每日采集
                    # 都查不到它们(2026-08-20 实测: 520 只 ETF 的 69102 条 bar 全写成 YYYYMMDD)。
                    d = str(r["date"]).replace("-", "")
                    rows.append((
                        code, f"{d[:4]}-{d[4:6]}-{d[6:8]}", r["open"], r["high"], r["low"], r["close"],
                        r.get("pre_close", 0.0), r["volume"], r["amount"],
                        r["change_pct"], r["turnover"],
                    ))
                if rows:
                    conn.executemany(
                        "INSERT OR IGNORE INTO stock_daily "
                        "(code, date, open, high, low, close, pre_close, volume, amount, change_pct, turnover) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        rows,
                    )
                    total += len(rows)
                    # ★ 2026-09-21 修（**同一缺陷类**，已用双向探针在 tqsdk 上实证）：
                    #   立刻提交，绝不让写事务跨过下面的 baostock 网络调用。
                    #   原实现只在 `(i+1) % 100 == 0` 提交 ⇒ 单次持锁横跨最多 **100 次
                    #   baostock 往返**（每次数秒）⇒ 实测后果就是本会话诊断的
                    #   「回补日线 387 只全部 database is locked」。
                    #   ⚠ 当时我只把本文件 busy_timeout 抬到 180s —— 那是**治标**：
                    #     它让自己更能等，却让自己一旦拿到锁就攥得更久，把别人饿死。
                    #     **提交粒度才是这一族的根因。**
                    conn.commit()
            except Exception as e:
                # ⚠⚠ 2026-09-21 改：原来这里是 `logger.debug`（**单条、且级别低**）——
                #   实测代价：我补 387 只科创板时**每只都因 `database is locked` 失败**，
                #   而**正常输出里一个字都没有**，返回值只是 `0`。若不是我另开了 stdout 抓取，
                #   会以为"补完了但源没数据"。⇒ 与 `work-style-alarm-inside-writer` 同款：
                #   **写者的失败没有被写者自己喊出来。**
                #   改为：累计失败数 + 同类错误**只详报前 3 条**，最后在**汇总里**报出总数与首要原因。
                _fail_n += 1
                _fail_kind.setdefault(type(e).__name__ + ": " + str(e)[:60], 0)
                _fail_kind[type(e).__name__ + ": " + str(e)[:60]] += 1
                if _fail_n <= 3:
                    logger.warning("回补日线失败 %s: %s", code, e)
            if (i + 1) % 100 == 0:
                # 每 100 只让一次路。原先这里是「提交 + 让路」——**提交已上移到每次写入后**，
                # 这里只保留让路（尊重原作者意图，见 2026-09-21 注释）。
                time.sleep(0.2)
        conn.commit()
    finally:
        conn.close()
    # ⚠ 汇总：**失败必须被写者自己喊出来**（见上方 except 的注释）。
    #   原来 387 次失败只留 387 行 `logger.debug`，返回 0 ⇒ 与"源没数据"不可区分。
    if _fail_n:
        _top = sorted(_fail_kind.items(), key=lambda kv: -kv[1])[:3]
        logger.warning(
            "回补日线：**%d/%d 个代码失败**（成功写入 %d 条 bar）。首要原因: %s",
            _fail_n, len(codes), total,
            "；".join(f"{k} ×{v}" for k, v in _top))
    return total


# ---------------------------------------------------------------------------
# 主同步逻辑
# ---------------------------------------------------------------------------
def sync_stock_universe(
    target_date: date | None = None,
    backfill: bool = True,
    backfill_start: str = "20240101",
    zombie_days: int = 30,
) -> dict:
    """对比 baostock 全市场 vs stocks 表，补新 / 标退 / 识僵。

    Args:
        target_date: 目标日（默认今天）。写 list_date/delist_date 用。
        backfill: 是否回补新代码的日线。
        backfill_start: 新代码日线回补起点 "YYYYMMDD"。
        zombie_days: 判定僵尸的自然日阈值（仍挂牌但超 N 天无日线）。

    Returns:
        {"new": [...], "gone": [...], "relisted": [...], "zombies": [...],
         "inserted": int, "delisted": int, "backfilled_bars": int}
    """
    target_date = target_date or date.today()
    today_str = target_date.strftime("%Y%m%d")
    # ⚠⚠ 2026-09-23 修（总账 A29）：**写 `stocks` 的日期列必须用 ISO，不能用 `YYYYMMDD`。**
    #
    # 机制（已实证，不是推测）：`stocks.list_date` / `delist_date` 声明为 **`DATE`**，
    # 而 SQLite 由声明类型含 "DATE" ⇒ 给出 **NUMERIC 亲和性**。
    # ⇒ 存**数字样字符串** `'20260923'` 会被**转成 INTEGER**；
    #   而存 `'2026-08-20'`（带横线、非数字样）保持 TEXT。
    #   实证：同一条 `INSERT ... VALUES(?)` 传 `'20260923'`，TEXT 列 → `text`，NUMERIC 列 → `integer`。
    #
    # 后果（实测 2026-09-23，`<EXCLUDED_DATA_ROOT>/database/market_data.db`）：
    #   `list_date` integer **564** 行 · `delist_date` integer **100** 行（全是 1/5 开头 ETF）。
    #   而 `get_universe()` 的谓词是 `delist_date >= ?` —— 在 SQLite 里
    #   **`INTEGER >= TEXT` 恒假**（存储类序）⇒ **这些行被静默剔除**；
    #   反向 `list_date <= ?` 里 **`INTEGER <= TEXT` 恒真** ⇒ **多收**。
    #   ⇒ 即「同一个 ETF 进不进宇宙，取决于它的日期存成什么类型」= **任意**。
    #
    # ⚠ `today_str`（YYYYMMDD）**另有用途，不许改格式**：`:205 fetch_universe()` 与
    #   `:319 _backfill_daily()` 要的就是 `YYYYMMDD`。⇒ 只给**写库**这两处另起 ISO 变量。
    #   （这正是「半个修复」要避开的形状：改一个变量会打断另外两个消费者。）
    today_iso = target_date.isoformat()

    universe = fetch_universe(today_str)
    if universe is None:
        logger.warning("baostock 宇宙获取失败，跳过同步")
        return {"new": [], "gone": [], "relisted": [], "zombies": [], "inserted": 0, "delisted": 0, "backfilled_bars": 0}
    if len(universe) < MIN_UNIVERSE:
        logger.error("股票宇宙抓取异常: 仅 %d 只(<%d), 疑似 query_all_stock 超时/半截, 跳过同步以免误标退市",
                     len(universe), MIN_UNIVERSE)
        return {"new": [], "gone": [], "relisted": [], "zombies": [], "inserted": 0, "delisted": 0, "backfilled_bars": 0}

    conn = sqlite3.connect(_DB_PATH, timeout=_BUSY_TIMEOUT_MS / 1000)
    conn.row_factory = sqlite3.Row
    try:
        # 现有可交易代码（用 market 字段做与 baostock 同口径的过滤，排除指数/B股/北交所）。
        # 已标退的代码也纳入对比: 用于区分「误标退(停牌)」/「重新上市」→ 复活清 delist_date。
        existing_rows = conn.execute(
            "SELECT code, market, delist_date FROM stocks"
        ).fetchall()
        active_codes: dict[str, str] = {}
        previously_delisted: set[str] = set()
        for row in existing_rows:
            code, market = row["code"], (row["market"] or "").lower()
            if market and not _is_tradeable(market, code):
                continue
            if market == "" and not _is_tradeable(_market_prefix(code), code):
                continue
            if row["delist_date"] is not None:
                previously_delisted.add(code)
            else:
                active_codes[code] = market

        new_codes = sorted((set(universe) - set(active_codes)) - previously_delisted)
        gone_codes = sorted(set(active_codes) - set(universe))
        relist_codes = sorted(set(universe) & previously_delisted)

        # 退市标记熔断: gone 异常偏多 → universe 抓取不完整(如超时半截), 跳过退市标记。
        # 补新/复活仍执行(它们只依据「代码在宇宙中」这一可靠事实, 不受半截影响)。
        mark_delist = len(gone_codes) <= GONE_GUARD
        if not mark_delist:
            logger.error("退市标记熔断: gone=%d 超阈值 %d, 跳过退市标记(疑似抓取不完整)",
                         len(gone_codes), GONE_GUARD)

        # 1) 插入新代码
        inserted = 0
        new_with_name = []
        for code in new_codes:
            name = universe.get(code, "")
            try:
                conn.execute(
                    "INSERT OR IGNORE INTO stocks (code, name, market, list_date) VALUES (?,?,?,?)",
                    (code, name, _market_of(code), today_iso),
                )
                inserted += 1
                new_with_name.append((code, name))
            except Exception as e:
                logger.debug("插入新代码失败 %s: %s", code, e)

        # 2) 标记退市代码（不删除）。受 mark_delist 熔断保护: gone 异常偏多时跳过。
        delisted = 0
        if mark_delist:
            for code in gone_codes:
                try:
                    cur = conn.execute(
                        "UPDATE stocks SET delist_date=? WHERE code=? AND delist_date IS NULL",
                        (today_iso, code),
                    )
                    if cur.rowcount:
                        delisted += 1
                except Exception as e:
                    logger.debug("标记退市失败 %s: %s", code, e)

        # 2b) 复活: 之前标退但仍在宇宙 → 实为停牌误判(如重大资产重组停牌)或重新上市,
        #     清 delist_date 恢复日线采集。
        relisted = 0
        for code in relist_codes:
            try:
                cur = conn.execute(
                    "UPDATE stocks SET delist_date=NULL WHERE code=? AND delist_date IS NOT NULL",
                    (code,),
                )
                if cur.rowcount:
                    relisted += 1
                    logger.warning("股票宇宙: %s 此前误标退市(实为停牌/重新上市), 已复活", code)
            except Exception as e:
                logger.debug("复活失败 %s: %s", code, e)

        # 3) 识别僵尸: 仍挂牌(未标退) + 无 delist_date + 超 zombie_days 无日线。
        #    只统计「日线采集范围」内的可交易代码(与 fetch_market_data 同口径:
        #    排除北交所 8/4、B 股 9/2), 否则会误报大量本就不采日线的北交所代码。
        zombie_codes = []
        if zombie_days > 0:
            cutoff = (target_date - timedelta(days=zombie_days)).strftime("%Y%m%d")
            zombie_codes = [
                r["code"] for r in conn.execute(
                    "SELECT s.code FROM stocks s "
                    "WHERE s.delist_date IS NULL "
                    "AND s.code NOT LIKE '8%' AND s.code NOT LIKE '4%' "
                    "AND s.code NOT LIKE '9%' AND s.code NOT LIKE '2%' "
                    "AND NOT EXISTS (SELECT 1 FROM stock_daily sd "
                    "               WHERE sd.code = s.code AND sd.date >= ?) "
                    "ORDER BY s.code",
                    (cutoff,),
                ).fetchall()
            ]
            # 本次刚插入的新代码尚未回补, 排除在僵尸之外
            zombie_codes = [c for c in zombie_codes if c not in new_codes]

        conn.commit()
    finally:
        conn.close()

    # 4) 回补新代码日线
    backfilled_bars = 0
    if backfill and new_codes:
        logger.info("回补 %d 只新代码日线 (baostock, 起点 %s)", len(new_codes), backfill_start)
        backfilled_bars = _backfill_daily(new_codes, backfill_start, today_str)

    logger.info(
        "股票宇宙同步完成",
        total=len(universe),
        new=len(new_codes),
        gone=len(gone_codes),
        relisted=relisted,
        zombies=len(zombie_codes),
        inserted=inserted,
        delisted=delisted,
        backfilled_bars=backfilled_bars,
    )

    return {
        "new": new_codes,
        "gone": gone_codes,
        "relisted": relist_codes,
        "zombies": zombie_codes,
        "inserted": inserted,
        "delisted": delisted,
        "backfilled_bars": backfilled_bars,
    }


# ---------------------------------------------------------------------------
# CLI: 一次性补全 / 每日检查
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="股票宇宙同步 (补新股/ETF + 标退 + 识僵)")
    parser.add_argument("--backfill-start", default="20240101",
                        help="新代码日线回补起点 YYYYMMDD (默认 20240101)")
    parser.add_argument("--no-backfill", action="store_true", help="只同步主表, 不回补日线")
    parser.add_argument("--show", action="store_true", help="打印新/退/僵代码明细")
    args = parser.parse_args()

    result = sync_stock_universe(
        backfill=not args.no_backfill,
        backfill_start=args.backfill_start,
    )

    print(f"\n=== 股票宇宙同步结果 ===")
    print(f"新增代码: {result['inserted']}  退市标记: {result['delisted']}  复活: {len(result['relisted'])}  僵尸: {len(result['zombies'])}  回补 bars: {result['backfilled_bars']}")
    if args.show:
        if result["new"]:
            print(f"\n[新] {len(result['new'])} 只:")
            print("  " + ", ".join(result["new"][:50]) + (" ..." if len(result["new"]) > 50 else ""))
        if result["gone"]:
            print(f"\n[退] {len(result['gone'])} 只:")
            print("  " + ", ".join(result["gone"][:50]) + (" ..." if len(result["gone"]) > 50 else ""))
        if result["relisted"]:
            print(f"\n[复活] {len(result['relisted'])} 只 (误标退的停牌股/重新上市):")
            print("  " + ", ".join(result["relisted"][:50]) + (" ..." if len(result["relisted"]) > 50 else ""))
        if result["zombies"]:
            print(f"\n[僵] {len(result['zombies'])} 只:")
            print("  " + ", ".join(result["zombies"][:50]) + (" ..." if len(result["zombies"]) > 50 else ""))
