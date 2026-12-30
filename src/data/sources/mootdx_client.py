"""mootdx（通达信 TCP）行情兜底源 — SinaClient 失败时的 fallback。

mootdx 通过 TCP 7709 二进制协议直连通达信服务器，免费免 token、不封 IP，
与 Sina 的 HTTP 协议互补。此模块提供与 SinaClient 兼容的 DataFrame 接口，
仅在 Sina 不可用时调用（兜底定位，不参与主数据流）。
"""

from __future__ import annotations

import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# 与 SinaClient 的 _STOCK_QUOTE_COLUMNS 保持一致
_QUOTE_COLUMNS = [
    "code", "name", "open", "prev_close", "price", "high", "low",
    "volume", "amount", "change_pct", "turnover",
]

# 全局单例（惰性初始化，避免启动时连接通达信）
_client = None


def _get_client():
    """惰性初始化 mootdx Quotes 客户端（首次调用才连接）。"""
    global _client
    if _client is None:
        try:
            from mootdx.quotes import Quotes
            # bestip=False: 跳过服务器探测（bestip 首次探测可能卡 60s+，兜底源不可接受）
            # timeout=8: 短超时，兜底失败快速返回，不阻塞主流程
            _client = Quotes.factory(market="std", bestip=False, timeout=8)
        except Exception as e:
            logger.warning("mootdx 初始化失败: %s", e)
            _client = False  # 标记不可用，避免反复重试
    return _client if _client is not False else None


def get_stock_quotes(symbols: list[str]) -> pd.DataFrame:
    """获取实时行情（mootdx 兜底），返回 SinaClient 兼容 DataFrame。

    Args:
        symbols: 股票代码列表，如 ["000001", "600519"]。

    Returns:
        DataFrame，列与 SinaClient.get_stock_quotes 一致。
        失败返回空 DataFrame。
    """
    if not symbols:
        return pd.DataFrame(columns=_QUOTE_COLUMNS)

    client = _get_client()
    if client is None:
        return pd.DataFrame(columns=_QUOTE_COLUMNS)

    try:
        df = client.quotes(symbol=[str(s) for s in symbols])
        if df is None or len(df) == 0:
            return pd.DataFrame(columns=_QUOTE_COLUMNS)

        records = []
        for _, r in df.iterrows():
            try:
                price = float(r.get("price", 0) or 0)
                last_close = float(r.get("last_close", 0) or 0)
                change_pct = ((price - last_close) / last_close * 100) if last_close else 0.0
                records.append({
                    "code": str(r.get("code", "")).zfill(6),
                    "name": "",  # mootdx quotes 无名称字段，兜底场景留空
                    "open": float(r.get("open", 0) or 0),
                    "prev_close": last_close,
                    "price": price,
                    "high": float(r.get("high", 0) or 0),
                    "low": float(r.get("low", 0) or 0),
                    "volume": float(r.get("vol", 0) or 0),
                    "amount": float(r.get("amount", 0) or 0),
                    "change_pct": round(change_pct, 2),
                    "turnover": 0.0,
                })
            except Exception:
                continue

        return pd.DataFrame(records, columns=_QUOTE_COLUMNS)
    except Exception as e:
        logger.warning("mootdx 行情获取失败: %s", e)
        return pd.DataFrame(columns=_QUOTE_COLUMNS)


def get_stock_daily(code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """获取日线数据（mootdx 兜底），返回 Sina 兼容 daily_cols 格式。

    Returns:
        DataFrame，列：date/open/high/low/close/volume/amount/change_pct/turnover。
    """
    client = _get_client()
    if client is None:
        return pd.DataFrame()

    try:
        df = client.get_k_data(code=str(code), start_date=start_date, end_date=end_date)
        if df is None or len(df) == 0:
            return pd.DataFrame()
        # mootdx 字段: open/close/high/low/vol/amount/date → Sina 兼容字段
        result = pd.DataFrame({
            "date": df["date"].astype(str),
            "open": df["open"].astype(float),
            "high": df["high"].astype(float),
            "low": df["low"].astype(float),
            "close": df["close"].astype(float),
            "volume": df["vol"].astype(float),
            "amount": df["amount"].astype(float),
            "change_pct": 0.0,
            "turnover": 0.0,
        })
        return result
    except Exception as e:
        logger.warning("mootdx 日线获取失败 %s: %s", code, e)
        return pd.DataFrame()
