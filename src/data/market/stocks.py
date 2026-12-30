"""Stock data fetcher -- daily OHLCV + basic info.

Fetches A-share stock master data and daily OHLCV data via AKShareClient,
then transforms and stores into Stock / StockDaily ORM models via StockRepo.
"""

import logging
from datetime import date, datetime
from typing import Optional

from sqlalchemy import select

from src.data.sources.akshare_client import AKShareClient
from src.data.storage.models import Stock, StockDaily
from src.data.storage.repositories import StockRepo

logger = logging.getLogger(__name__)

# ── ★ #99（2026-09-26 ②）：**惰性单例的 SinaClient** ─────────────────────────────
#   ⚠ 起因：`fetch_stock_daily` 的 fallback 分支原来**每个 symbol 新建一个**
#     `SinaClient(cache_enabled=False, rate_limit_per_minute=300)`；
#     而节流状态 `_last_request_time` 是**实例上的** ⇒ ⭐ **每个新实例的第一条请求都免节流**
#     ⇒ ⚠ 该 fallback 在逐 symbol 的循环里被调用（见本文件 `fetch_all_stock_daily` 那一段）
#     ⇒ **~100% 绕过限流**。
#   ⭐ 修法：跨 symbol 复用一个实例 ⇒ `_last_request_time` **跨调用累积**。
#   ⚠ 与 `sina_client.SinaClient.__init__` 的 ① **缺一不可**（那里已记「只做一半会怎样」）。
_fallback_sina_client = None


def _get_fallback_sina_client():
    """惰性单例 —— ⭐ 让限流状态跨 symbol 累积（见上面那段 WHY）。"""
    global _fallback_sina_client
    if _fallback_sina_client is None:
        from src.data.sources.sina_client import SinaClient
        _fallback_sina_client = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
    return _fallback_sina_client

# ---------------------------------------------------------------------------
# Helpers — imported from shared module (was duplicated across 6 files)
# ---------------------------------------------------------------------------

from src.data.market._helpers import determine_market as _determine_market
from src.data.market._helpers import parse_date as _parse_date
from src.data.market._helpers import safe_float as _safe_float
# ⚠ 2026-09-26（账本 `N6`）：复用时序测试过的 `resolve_pre_close`，⛔ 不在这里重写一份
#   —— 本仓教训「半个修复比没有修复更误导」：这一路是 fallback 写路径，
#   若它仍写 0，主路径的修复会在 fallback 触发时被抹掉。
from src.data.pipeline import resolve_pre_close


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_stock_list(client: AKShareClient, repo: StockRepo) -> int:
    """Fetch all A-share stocks and upsert into the ``stocks`` table.

    Calls AKShareClient.stock_info_a_code_name() and maps columns:
        ``代码`` -> ``code``, ``名称`` -> ``name``.
    The market field is inferred from the code prefix.

    Returns
    -------
    int
        Number of stock records inserted or updated.
    """
    try:
        df = client.get_stock_list()
    except Exception as exc:
        logger.error("Failed to call get_stock_list: %s", exc, exc_info=True)
        return 0

    if df is None or df.empty:
        logger.warning("get_stock_list returned an empty DataFrame")
        return 0

    count = 0
    session = repo.session
    try:
        for _, row in df.iterrows():
            code = str(row.get("code", "")).strip()
            name = str(row.get("name", "")).strip()

            # Skip obviously invalid rows
            if not code or code.lower() in ("nan", "none"):
                continue

            market = _determine_market(code)

            existing = session.get(Stock, code)
            if existing is not None:
                existing.name = name
                existing.market = market
                existing.updated_at = datetime.now()
            else:
                stock = Stock(
                    code=code,
                    name=name,
                    market=market,
                    updated_at=datetime.now(),
                )
                session.add(stock)
            count += 1

        session.commit()
        logger.info("fetch_stock_list: stored %d stocks", count)
    except Exception as exc:
        session.rollback()
        logger.error("Error while upserting stock list: %s", exc, exc_info=True)
        return 0

    return count


def fetch_stock_daily(
    client: AKShareClient,
    repo: StockRepo,
    symbol: str,
    start_date: str,
    end_date: str,
) -> int:
    """Fetch daily OHLCV data for a single stock and upsert into ``stock_daily``.

    Parameters
    ----------
    symbol : str
        Stock code, e.g. ``"000001"``.
    start_date : str
        Start date in YYYYMMDD format, e.g. ``"20240101"``.
    end_date : str
        End date in YYYYMMDD format.

    Returns
    -------
    int
        Number of daily records inserted or updated.
    """
    # ── Primary source: AKShareClient ──
    df = None
    try:
        df = client.get_stock_daily(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
            adjust="qfq",
        )
    except Exception as exc:
        logger.warning("AKShare get_stock_daily failed for %s: %s", symbol, exc)

    # ── Data quality check: reject obviously bogus data ──
    if df is not None and len(df) > 0:
        close_vals = df.get("close")
        if close_vals is not None and (close_vals <= 0).all():
            logger.error(
                "DATA QUALITY ALERT: %s ALL %d rows have close<=0 — rejecting, trying fallback",
                symbol, len(df)
            )
            df = None  # Force fallback

    # ── Fallback: SinaClient direct API ──
    if df is None or df.empty:
        try:
            # ★ #99（2026-09-26 ②）：⛔ 不再是每 symbol 一个新实例 ——
            #   ⚠ 那样每个新实例的第一条请求都免节流（见模块顶部 `_get_fallback_sina_client`）。
            sc = _get_fallback_sina_client()
            df_fb = sc.get_stock_daily(symbol, start_date, end_date)
            if df_fb is not None and len(df_fb) > 0:
                fb_close = df_fb.get("close")
                if fb_close is not None and (fb_close > 0).any():
                    logger.info("FALLBACK: SinaClient returned %d valid rows for %s", len(df_fb), symbol)
                    df = df_fb
                else:
                    logger.error("FALLBACK: SinaClient also returned bad data for %s", symbol)
                    df = None
        except Exception as fb_exc:
            logger.error("FALLBACK: SinaClient also failed for %s: %s", symbol, fb_exc)

    if df is None or df.empty:
        logger.warning("ALL SOURCES failed: no daily data for %s [%s-%s]", symbol, start_date, end_date)
        return 0

    count = 0
    session = repo.session
    savepoint = session.begin_nested()  # Isolate rollback within this method
    try:
        for _, row in df.iterrows():
            # --- date ---------------------------------------------------
            try:
                trade_date = _parse_date(row.get("date"))
            except (ValueError, KeyError):
                continue

            # --- locate existing record ---------------------------------
            existing = session.execute(
                select(StockDaily).where(
                    StockDaily.code == symbol,
                    StockDaily.date == trade_date,
                )
            ).scalars().first()

            if existing is not None:
                existing.open = _safe_float(row.get("open"))
                existing.high = _safe_float(row.get("high"))
                existing.low = _safe_float(row.get("low"))
                existing.close = _safe_float(row.get("close"))
                # ⚠ 2026-09-26（账本 `N6`）：`_safe_float` **会原样透传 0.0**（它对
                #   `None`/`"--"` 给 None，但 `0.0` 是合法 float）⇒ 源给 0 就写 0。
                #   而这一列的 0 **必是伪造**（收盘价不可能是 0；实测该列 760 行 <=0
                #   而 close<=0 是 0 行）。⛔ 只钉 pre_close —— `volume`/`amount` 的 0
                #   是**停牌的事实**（见 `resolve_pre_close` 的 docstring）。
                existing.pre_close = resolve_pre_close(row.get("pre_close"))
                existing.volume = _safe_float(row.get("volume"))
                existing.amount = _safe_float(row.get("amount"))
                existing.turnover = _safe_float(row.get("turnover"))
                existing.change_pct = _safe_float(row.get("change_pct"))
                existing.amplitude = _safe_float(row.get("amplitude"))
                existing.pe_ttm = _safe_float(row.get("pe_ttm"))
                existing.pb = _safe_float(row.get("pb"))
                existing.total_mv = _safe_float(row.get("total_mv"))
                existing.circ_mv = _safe_float(row.get("circ_mv"))
                existing.limit_up = _safe_float(row.get("limit_up"))
                existing.limit_down = _safe_float(row.get("limit_down"))
            else:
                record = StockDaily(
                    code=symbol,
                    date=trade_date,
                    open=_safe_float(row.get("open")),
                    high=_safe_float(row.get("high")),
                    low=_safe_float(row.get("low")),
                    close=_safe_float(row.get("close")),
                    # ⚠ 同上：0 在这一列是伪造值，⛔ 不写 0 写 None
                    pre_close=resolve_pre_close(row.get("pre_close")),
                    volume=_safe_float(row.get("volume")),
                    amount=_safe_float(row.get("amount")),
                    turnover=_safe_float(row.get("turnover")),
                    change_pct=_safe_float(row.get("change_pct")),
                    amplitude=_safe_float(row.get("amplitude")),
                    pe_ttm=_safe_float(row.get("pe_ttm")),
                    pb=_safe_float(row.get("pb")),
                    total_mv=_safe_float(row.get("total_mv")),
                    circ_mv=_safe_float(row.get("circ_mv")),
                    limit_up=_safe_float(row.get("limit_up")),
                    limit_down=_safe_float(row.get("limit_down")),
                )
                session.add(record)
            count += 1

        session.commit()
        logger.debug("fetch_stock_daily(%s): %d records upserted", symbol, count)
    except Exception as exc:
        session.rollback()
        logger.error(
            "Error upserting daily data for %s: %s", symbol, exc, exc_info=True,
        )
        return 0

    return count


def fetch_all_stocks_daily(
    client: AKShareClient,
    repo: StockRepo,
    start_date: str,
    end_date: str,
    symbols: Optional[list[str]] = None,
) -> dict:
    """Batch-fetch daily data for many symbols.

    Parameters
    ----------
    symbols : list[str] or None
        Stock codes to fetch.  If ``None``, fetches for all non-ST stocks
        already in the database.

    Returns
    -------
    dict
        ``{"total": N, "success": N, "failed": N}``
    """
    if symbols is None:
        try:
            stocks = repo.get_all(exclude_st=True)
            symbols = [s.code for s in stocks]
        except Exception as exc:
            logger.error("Failed to get stock list from DB: %s", exc, exc_info=True)
            return {"total": 0, "success": 0, "failed": 0}

    if not symbols:
        logger.warning("fetch_all_stocks_daily: no symbols to fetch")
        return {"total": 0, "success": 0, "failed": 0}

    total = len(symbols)
    success = 0
    failed = 0

    for sym in symbols:
        try:
            cnt = fetch_stock_daily(client, repo, sym, start_date, end_date)
            if cnt > 0:
                success += 1
            else:
                failed += 1
        except Exception:
            failed += 1

    logger.info(
        "fetch_all_stocks_daily complete: total=%d success=%d failed=%d",
        total, success, failed,
    )
    return {"total": total, "success": success, "failed": failed}
