"""隔夜外盘联动 — 预判 A 股开盘情绪（解决开盘跳空盲区）。

数据源（新浪免费）:
  A50 期货       hf_CHA50CFD — 新加坡富时中国A50, 直接映射A股大盘
  离岸人民币     fx_susdcnh  — CNH汇率, 外资情绪风向标
  纳斯达克金龙   gb_hxc      — 中概股指数, 映射A股相关板块

Usage:
    from src.data.overnight import fetch_overnight_sentiment
    sent = fetch_overnight_sentiment()
    # {"a50_change": +0.3, "cnh_change": -0.02, "hxc_change": -2.38,
    #  "sentiment": "neutral", "score": 0.1}
"""

import re, threading, time, urllib.request
from datetime import datetime
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"}
CACHE_TTL = 300  # 5分钟


def _fetch_raw(code: str) -> Optional[str]:
    """拉取新浪行情原始字符串。"""
    try:
        url = f"https://hq.sinajs.cn/list={code}"
        req = urllib.request.Request(url, headers=HEADERS)
        raw = urllib.request.urlopen(req, timeout=8).read().decode("gbk")
        if '=""' in raw:
            return None
        return raw.split('="')[1].rstrip('";\n')
    except Exception as e:
        logger.debug("Overnight %s: %s", code, e)
        return None


def _parse_a50(raw: str) -> Optional[float]:
    """解析 A50 期货涨跌幅(%)。字段: 当前价,... 昨收在第7位。"""
    try:
        parts = raw.split(",")
        if len(parts) < 8:
            return None
        price = float(parts[0])          # 当前价
        prev_close = float(parts[7])     # 昨收
        if prev_close <= 0:
            return None
        return round((price - prev_close) / prev_close * 100, 2)
    except (ValueError, IndexError):
        return None


def _parse_cnh(raw: str) -> Optional[float]:
    """解析离岸人民币涨跌幅(%)。字段: 时间,...,名称,涨跌幅,...
    涨跌幅在"离岸人民币（香港）"名称之后的第一个数字。"""
    try:
        parts = raw.split(",")
        # 找到名称"离岸人民币"后的字段
        for i, p in enumerate(parts):
            if "人民币" in p:
                if i + 1 < len(parts):
                    return float(parts[i + 1])
        return None
    except (ValueError, IndexError):
        return None


def _parse_hxc(raw: str) -> Optional[float]:
    """解析纳斯达克金龙指数涨跌幅(%)。字段: 名称,指数值,涨跌幅,时间,..."""
    try:
        parts = raw.split(",")
        if len(parts) < 3:
            return None
        return float(parts[2])
    except (ValueError, IndexError):
        return None


def fetch_overnight_sentiment(force: bool = False) -> dict:
    """拉取隔夜外盘数据并计算情绪分数。

    Returns:
        {"a50_change": float, "cnh_change": float, "hxc_change": float,
         "sentiment": "bullish"/"neutral"/"bearish", "score": -1~1}
    """
    now = time.time()
    _cache = getattr(fetch_overnight_sentiment, "_cache", None)
    _cache_time = getattr(fetch_overnight_sentiment, "_cache_time", 0)
    if not force and _cache and (now - _cache_time) < CACHE_TTL:
        return _cache

    result = {
        "a50_change": 0.0,
        "cnh_change": 0.0,
        "hxc_change": 0.0,
        "sentiment": "neutral",
        "score": 0.0,
        "fetched_at": datetime.now().isoformat(),
    }

    # A50 期货
    raw_a50 = _fetch_raw("hf_CHA50CFD")
    if raw_a50:
        result["a50_change"] = _parse_a50(raw_a50) or 0.0

    # 离岸人民币
    raw_cnh = _fetch_raw("fx_susdcnh")
    if raw_cnh:
        result["cnh_change"] = _parse_cnh(raw_cnh) or 0.0

    # 纳斯达克金龙
    raw_hxc = _fetch_raw("gb_hxc")
    if raw_hxc:
        result["hxc_change"] = _parse_hxc(raw_hxc) or 0.0

    # 情绪分数: A50 权重 0.5, 金龙 0.3, 人民币 0.2(贬值=负)
    a50_score = max(-1.0, min(1.0, result["a50_change"] / 1.0))       # ±1% 映射到 ±1
    hxc_score = max(-1.0, min(1.0, result["hxc_change"] / 2.0))       # ±2% 映射到 ±1
    cnh_score = max(-1.0, min(1.0, -result["cnh_change"] / 0.5))      # 贬值(-)→负, 升值(+)→正

    score = a50_score * 0.5 + hxc_score * 0.3 + cnh_score * 0.2
    score = round(max(-1.0, min(1.0, score)), 2)

    if score > 0.2:
        sentiment = "bullish"
    elif score < -0.2:
        sentiment = "bearish"
    else:
        sentiment = "neutral"

    result["score"] = score
    result["sentiment"] = sentiment

    fetch_overnight_sentiment._cache = result
    fetch_overnight_sentiment._cache_time = now
    return result
