"""Dragon Tiger list fetcher.

Fetches the daily Dragon Tiger board (龙虎榜) -- stocks with unusual trading
activity requiring disclosure -- via AKShareClient, and stores into the
DragonTiger ORM model via DragonTigerRepo.
"""

import json
import logging
import math
import time
from datetime import date, datetime
from typing import Optional

from sqlalchemy import select

from src.data.sources.akshare_client import AKShareClient
from src.data.storage.models import DragonTiger
from src.data.storage.repositories import DragonTigerRepo

logger = logging.getLogger(__name__)

# Helpers — imported from shared module (was duplicated across 6 files)

from src.data.market._helpers import determine_market as _determine_market
from src.data.market._helpers import parse_date as _parse_date
from src.data.market._helpers import safe_float as _safe_float
from src.data.market._helpers import fetch_datacenter_paged

# ---------------------------------------------------------------------------
# IPv4 优先 + 禁代理 (根治 urllib 串行先试 IPv6 → 15s 超时才回退 IPv4)
# ---------------------------------------------------------------------------
# 09-08 铁证: 与 sina_client 同根因(校园网 IPv6 到外网不可达, socket.getaddrinfo 把
# AF_INET6 排前面 → urllib 的 socket.create_connection 先卡 IPv6 15s 才回退 IPv4,
# 单日席位明细抓取实测 120s+)。重排序让 IPv4 优先, 席位抓取秒回。进程内全局生效,
# 重排序幂等安全(只调顺序不删地址, 纯 IPv6 域名仍照常解析)。
import socket as _socket
import urllib.request as _urllib_request

_orig_getaddrinfo = _socket.getaddrinfo


def _ipv4_first_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    results = _orig_getaddrinfo(host, port, family, type, proto, flags)
    return sorted(results, key=lambda r: 0 if r[0] == _socket.AF_INET else 1)


_socket.getaddrinfo = _ipv4_first_getaddrinfo

# 禁系统代理(WPAD 可能注入额外连接延迟), 与 sina_client/miaoxiang_client 同口径。
_NO_PROXY_OPENER = _urllib_request.build_opener(_urllib_request.ProxyHandler({}))


def _urlopen(req, timeout=None):
    """urlopen 走直连(禁系统代理), 避免 WPAD 代理注入额外延迟。"""
    if timeout is None:
        return _NO_PROXY_OPENER.open(req)
    return _NO_PROXY_OPENER.open(req, timeout=timeout)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_dragon_tiger(
    client: AKShareClient,
    repo: DragonTigerRepo,
    trade_date: str,
) -> int:
    """Fetch the Dragon Tiger board for a single trading date and upsert into
    ``dragon_tiger``.

    Calls AKShareClient.stock_dragon_tiger_detail_em(date).

    Columns mapped from the akshare DataFrame (see AKShareClient._DT_COL_MAP):
        ``代码``       -> ``code``
        ``名称``       -> ``name``
        ``解读``       -> ``reason``
        ``成交额``     -> ``turnover_today``
        ``净买额``     -> ``net_amount``
        ``收盘价``     -> ``close``
        ``涨跌幅``     -> ``change_pct``

    注意: akshare 的 stock_lhb_detail_em **不提供** 买入金额/卖出金额 两列, 故本路径
    ``buy_amount``/``sell_amount`` 恒为 None(母表龙虎榜的买卖金额需走
    ``fetch_dragon_tiger_direct`` 东财 datacenter 直连 BILLBOARD_BUY_AMT/SELL_AMT)。

    Any extra columns (e.g. breakdown by brokerage seat) are serialised into
    ``detail_json`` as a JSON string for audit purposes.

    Parameters
    ----------
    trade_date : str
        Trading date in YYYYMMDD format, e.g. ``"20240727"``.

    Returns
    -------
    int
        Number of dragon-tiger records inserted or updated.
    """
    try:
        d = _parse_date(trade_date)
    except ValueError as exc:
        logger.error("Invalid date %r: %s", trade_date, exc)
        return 0

    try:
        df = client.get_dragon_tiger(date=trade_date)
    except Exception as exc:
        logger.error(
            "get_dragon_tiger failed for %s: %s",
            trade_date, exc, exc_info=True,
        )
        return 0

    if df is None or df.empty:
        logger.info("No dragon tiger data for %s (empty response)", trade_date)
        return 0

    count = 0
    session = repo.session
    try:
        for _, row in df.iterrows():
            code = str(row.get("code", "")).strip()
            if not code or code.lower() in ("nan", "none"):
                continue

            name = str(row.get("name", "")).strip()
            reason = str(row.get("reason", "")).strip()

            # akshare stock_lhb_detail_em 无 买入金额/卖出金额 列 → 这两列恒 None;
            # 母表的买卖金额由 fetch_dragon_tiger_direct 直连东财 datacenter 补(BUG 修复:
            # 原 row.get("buy_amount")/("sell_amount") 是列名漂移, 读的是不存在的列)。
            buy_amount = None
            sell_amount = None
            net_amount = _safe_float(row.get("net_buy"))
            turnover_today = _safe_float(row.get("amount"))
            close = _safe_float(row.get("close"))
            change_pct = _safe_float(row.get("change_pct"))

            # Serialise extra columns for audit trail
            detail_json: Optional[str] = None
            try:
                extra = {
                    str(k): str(v)
                    for k, v in row.items()
                    if str(k)
                    not in {
                        "code",
                        "name",
                        "reason",
                        "buy_amount",
                        "sell_amount",
                        "net_buy",
                        "amount",
                        "close",
                        "change_pct",
                        "date",
                    }
                }
                if extra:
                    detail_json = json.dumps(extra, ensure_ascii=False, default=str)
            except Exception:
                pass

            # DragonTiger primary key is auto-inc "id"
            # Use (date, code, reason) as the unique business key for upsert
            existing = session.execute(
                select(DragonTiger).where(
                    DragonTiger.date == d,
                    DragonTiger.code == code,
                    DragonTiger.reason == (reason or None),
                )
            ).scalars().first()

            if existing is not None:
                existing.name = name or existing.name
                if buy_amount is not None: existing.buy_amount = buy_amount
                if sell_amount is not None: existing.sell_amount = sell_amount
                if net_amount is not None: existing.net_amount = net_amount
                if turnover_today is not None: existing.turnover_today = turnover_today
                if close is not None: existing.close = close
                if change_pct is not None: existing.change_pct = change_pct
                if detail_json is not None:
                    existing.detail_json = detail_json
                existing.created_at = datetime.now()
            else:
                record = DragonTiger(
                    date=d,
                    code=code,
                    name=name or None,
                    reason=reason or None,
                    buy_amount=buy_amount,
                    sell_amount=sell_amount,
                    net_amount=net_amount,
                    turnover_today=turnover_today,
                    close=close,
                    change_pct=change_pct,
                    detail_json=detail_json,
                    created_at=datetime.now(),
                )
                session.add(record)
            count += 1

        session.commit()
        logger.info("fetch_dragon_tiger(%s): %d records upserted", trade_date, count)
    except Exception as exc:
        session.rollback()
        logger.error(
            "Error upserting dragon tiger data for %s: %s",
            trade_date, exc, exc_info=True,
        )
        return 0

    return count


# ---------------------------------------------------------------------------
# Direct datacenter fetcher (bypasses akshare timeout)
# ---------------------------------------------------------------------------

def fetch_dragon_tiger_direct(trade_date: str) -> int:
    """用 Eastmoney datacenter JSON 接口直接抓龙虎榜（绕过 akshare 超时）。

    akshare 的 ``stock_dragon_tiger_detail_em`` 走 Eastmoney 接口频繁超时，
    导致 dragon_tiger 表长期为 0。此函数用 urllib 直接抓 datacenter-web
    的 RPT_DAILYBILLBOARD_DETAILSNEW 报表，无需反检测浏览器。

    Args:
        trade_date: 交易日期，YYYY-MM-DD 或 YYYYMMDD。

    Returns:
        落库记录数（幂等：先清空当天再插入）。
    """
    import sqlite3
    import urllib.request

    d = _parse_date(trade_date)
    date_yyyy = d.strftime("%Y-%m-%d")

    # 防御性翻页: 原代码写死 pageSize=500&pageNumber=1 无翻页循环，单日超过 500 条
    # 会被静默硬截断。当前单日最多约 152 条，远低于 500，加翻页纯属防御，不影响现状。
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
        "Referer": "https://data.eastmoney.com/stock/tradedetail.html",
    }

    def get_page(page: int) -> dict:
        url = (
            "https://datacenter-web.eastmoney.com/api/data/v1/get"
            "?reportName=RPT_DAILYBILLBOARD_DETAILSNEW&columns=ALL"
            f"&filter=(TRADE_DATE%3D%27{date_yyyy}%27)"
            f"&pageSize=500&pageNumber={page}"
            "&sortColumns=BILLBOARD_NET_AMT&sortTypes=-1&source=WEB&client=WEB"
        )
        req = urllib.request.Request(url, headers=headers)
        with _urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))

    rows = fetch_datacenter_paged(get_page, label="龙虎榜")
    if not rows:
        logger.info("No dragon tiger data for %s", trade_date)
        return 0

    conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    # 幂等：先清空当天再插入
    conn.execute("DELETE FROM dragon_tiger WHERE date=?", (d,))
    count = 0
    for row in rows:
        try:
            code = str(row.get("SECURITY_CODE", "")).strip()
            if not code:
                continue
            conn.execute(
                """INSERT INTO dragon_tiger
                   (date, code, name, reason, buy_amount, sell_amount, net_amount,
                    turnover_today, close, change_pct, detail_json, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    d,
                    code,
                    str(row.get("SECURITY_NAME_ABBR", "")).strip() or None,
                    str(row.get("EXPLANATION", "")).strip() or None,
                    _safe_float(row.get("BILLBOARD_BUY_AMT")),
                    _safe_float(row.get("BILLBOARD_SELL_AMT")),
                    _safe_float(row.get("BILLBOARD_NET_AMT")),
                    _safe_float(row.get("ACCUM_AMOUNT")),
                    _safe_float(row.get("CLOSE_PRICE")),
                    _safe_float(row.get("CHANGE_RATE")),
                    None,
                    datetime.now(),
                ),
            )
            count += 1
        except Exception:
            continue
    conn.commit()
    conn.close()
    logger.info("fetch_dragon_tiger_direct(%s): %d records", trade_date, count)
    return count


# ---------------------------------------------------------------------------
# 席位明细抓取 (RPT_BILLBOARD_DAILYDETAILSBUY/SELL) — 识别机构/沪深股通/拉萨天团
# ---------------------------------------------------------------------------

def _classify_seat(seat_name: str) -> str:
    """按席位名称识别资金性质。"""
    if not seat_name:
        return "游资"
    n = seat_name
    if "机构" in n:
        return "机构"
    if "股通" in n:
        return "沪深股通"
    if "拉萨" in n:
        return "拉萨天团"
    return "游资"


def fetch_dragon_tiger_seats(trade_date: str) -> int:
    """抓龙虎榜席位明细(买卖前五营业部), 落库 dragon_tiger_seat。

    数据源: Eastmoney datacenter RPT_BILLBOARD_DAILYDETAILSBUY / ...SELL。
    每条 row = 一个席位在某股某日的一笔 (OPERATEDEPT_NAME + BUY/SELL/NET)。
    席位性质: 机构专用→机构; 沪/深股通→沪深股通; 拉萨→拉萨天团(游资); 其余→游资。

    Args:
        trade_date: YYYY-MM-DD 或 YYYYMMDD。
    Returns:
        落库记录数(幂等: 先清空当天再插入)。
    """
    import sqlite3
    import urllib.request

    d = _parse_date(trade_date)
    date_yyyy = d.strftime("%Y-%m-%d")

    all_rows = []
    for report in ("RPT_BILLBOARD_DAILYDETAILSBUY", "RPT_BILLBOARD_DAILYDETAILSSELL"):
        collected = 0
        page = 1
        while True:
            url = (
                "https://datacenter-web.eastmoney.com/api/data/v1/get"
                f"?reportName={report}&columns=ALL"
                f"&filter=(TRADE_DATE%3D%27{date_yyyy}%27)"
                f"&pageSize=500&pageNumber={page}&source=WEB&client=WEB"
            )
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
                "Referer": "https://data.eastmoney.com/stock/tradedetail.html",
            })
            try:
                with _urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
            except Exception as exc:
                logger.error("席位明细抓取失败 %s %s: %s", report, trade_date, exc)
                break
            result = data.get("result") or {}
            rows = result.get("data") or []
            if not rows:
                break
            for row in rows:
                code = str(row.get("SECURITY_CODE", "")).strip()
                if not code:
                    continue
                all_rows.append({
                    "code": code,
                    "name": str(row.get("SECURITY_NAME_ABBR", "")).strip() or None,
                    "seat_name": str(row.get("OPERATEDEPT_NAME", "")).strip() or None,
                    "buy": _safe_float(row.get("BUY")),
                    "sell": _safe_float(row.get("SELL")),
                    "net": _safe_float(row.get("NET")),
                    "reason": str(row.get("EXPLANATION", "")).strip() or None,
                })
            collected += len(rows)
            total = result.get("count") or 0
            if total and collected >= total:
                break
            if len(rows) < 500:
                break
            page += 1
            time.sleep(0.3)  # 反封禁限速

    if not all_rows:
        logger.info("No dragon tiger seat data for %s", trade_date)
        return 0

    conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    conn.execute(
        """CREATE TABLE IF NOT EXISTS dragon_tiger_seat (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT, code TEXT, name TEXT,
            seat_name TEXT, seat_type TEXT,
            buy REAL, sell REAL, net REAL, reason TEXT, created_at TEXT,
            UNIQUE(date, code, seat_name, buy, sell)
        )""")
    conn.execute("DELETE FROM dragon_tiger_seat WHERE date=?", (d,))
    count = 0
    for r in all_rows:
        if not r["seat_name"]:
            continue
        seat_type = _classify_seat(r["seat_name"])
        try:
            conn.execute(
                """INSERT INTO dragon_tiger_seat
                   (date, code, name, seat_name, seat_type, buy, sell, net, reason, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (d, r["code"], r["name"], r["seat_name"], seat_type,
                 r["buy"], r["sell"], r["net"], r["reason"], datetime.now().isoformat()),
            )
            count += 1
        except sqlite3.IntegrityError:
            pass
        except Exception:
            continue
    # 席位报表不含股票名, 从 stocks 表回填
    try:
        conn.execute(
            """UPDATE dragon_tiger_seat SET name = (
                   SELECT s.name FROM stocks s WHERE s.code = dragon_tiger_seat.code
               ) WHERE date=? AND name IS NULL""", (d,))
    except Exception:
        pass
    conn.commit()
    conn.close()
    logger.info("fetch_dragon_tiger_seats(%s): %d records", trade_date, count)
    return count
