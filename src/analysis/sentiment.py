"""Aggregate sentiment from multiple sources into a composite index.

Sources:
- News sentiment (40%): from nlp_pipeline + sentiment analysis
- Northbound flow direction (25%): net flow trend
- Margin balance trend (20%): leverage sentiment
- Price-volume relationship (15%): technical sentiment
"""

from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


def compute_composite_sentiment(
    news_sentiment_score: float = 0.0,
    northbound_net_flow: float = 0.0,
    northbound_trend_5d: float = 0.0,
    margin_balance_change: float = 0.0,
    price_volume_score: float = 0.0,
) -> dict:
    """Compute composite market sentiment index.

    Args:
        news_sentiment_score: Average news sentiment (-1 to 1).
        northbound_net_flow: Today's northbound net flow in 100M RMB.
        northbound_trend_5d: 5-day cumulative net flow direction.
        margin_balance_change: Daily change in margin balance.
        price_volume_score: Price-volume relationship score (-1 to 1).

    Returns:
        {
            "composite_score": float,    # -1 to 1
            "label": str,               # bullish/neutral/bearish
            "confidence": float,        # 0-1
            "components": {...},        # Individual scores
        }
    """
    # Normalize each component to -1 to 1
    components = {}

    # 1. News sentiment (already -1 to 1)
    components["news"] = max(-1.0, min(1.0, news_sentiment_score * 1.2))

    # 2. Northbound flow (normalize: typical range -100 to +100 亿)
    if abs(northbound_net_flow) > 100:
        nb_score = 1.0 if northbound_net_flow > 0 else -1.0
    else:
        nb_score = northbound_net_flow / 100
    components["northbound"] = max(-1.0, min(1.0, nb_score))

    # 3. Northbound trend
    components["northbound_trend"] = max(-1.0, min(1.0, northbound_trend_5d / 200))

    # 4. Margin balance change (normalize by typical daily change)
    components["margin"] = max(-1.0, min(1.0, margin_balance_change / 50))

    # 5. Price-volume relationship
    components["price_volume"] = max(-1.0, min(1.0, price_volume_score))

    # Weighted composite
    # 北向净流入数据自 2024/8/19 起停止披露 → 权重降为 0
    # 权重重新分配: 新闻+10%, 融资+5%, 量价+10%
    composite = (
        components["news"] * 0.50
        + components["margin"] * 0.25
        + components["price_volume"] * 0.25
    )

    composite = max(-1.0, min(1.0, composite))

    # Label
    if composite > 0.2:
        label = "bullish"
    elif composite < -0.2:
        label = "bearish"
    else:
        label = "neutral"

    # Confidence: based on agreement among **the weighted** components.
    # ⭐ 账本 `A178` ②（2026-11-03）：原来取 5 个分量的一致性，而 composite 只由 3 个驱动
    #   （`northbound` / `northbound_trend` 权重为 0 —— 北向数据自 2024/8/19 起停止披露）
    #   ⇒ 两个**零权**分量各投一票，置信度的分母与分子的权不一致。
    #   现收窄到计权的那 3 个。⚠ 别把它改回 `components.values()`：那会让这条修复静默失效。
    _WEIGHTED_COMPONENTS = ("news", "margin", "price_volume")
    signs = [np.sign(components[k]) for k in _WEIGHTED_COMPONENTS if components[k] != 0]
    if signs:
        agreement = abs(sum(signs)) / len(signs)
    else:
        agreement = 0.0
    confidence = min(0.9, agreement)

    return {
        "composite_score": round(composite, 4),
        "label": label,
        "confidence": round(confidence, 3),
        "components": {k: round(v, 4) for k, v in components.items()},
    }


def compute_sentiment_from_db(
    news_repo=None,
    northbound_repo=None,
    margin_repo=None,
    target_date: Optional[date] = None,
    price_volume_score: float = 0.0,
) -> dict:
    """Compute composite sentiment from database records.

    Args:
        news_repo: NewsRepo instance.
        northbound_repo: NorthboundRepo instance.
        margin_repo: MarginRepo instance.
        target_date: Target date.
        price_volume_score: 量价分量（-1..1），由调用方用
            `compute_price_volume_sentiment()` 从指数日线算出后传入。
            ⚠ 默认 0.0 ⇒ 不传的调用方行为与改造前完全一致。
            ⭐ 账本 `A178`：这个分量占合成分 0.25 的权重，而它此前**无人供数**
            （函数在、全仓零调用点 = 孤儿）⇒ 即便三个仓储都接上，合成分也缺这一块。

    Returns:
        Composite sentiment result (same format as compute_composite_sentiment).

    ⚠ 账本 `A178`：三个仓储形参**都必须由调用方真传**。只传 `target_date` 时，
      下面三个 `if <repo>:` 全不成立 ⇒ 四个局部量恒 0 ⇒ 合成分**恒为常数**。
      这不是假设：`orchestrator.py` 曾是唯一调用点且正是这么调的（2026-11-01 实测）。
    """
    if target_date is None:
        target_date = date.today()

    news_score = 0.0
    nb_net = 0.0
    nb_trend = 0.0
    margin_change = 0.0

    # Get news sentiment from DB
    if news_repo:
        try:
            articles = news_repo.get_recent(days=1, limit=100)
            if articles:
                # Average sentiment from analyzed articles
                sentiments = []
                for a in articles:
                    if hasattr(a, "sentiment") and a.sentiment:
                        sentiments.append(a.sentiment.sentiment_score)
                if sentiments:
                    news_score = np.mean(sentiments)
        except Exception as e:
            logger.warning("News sentiment query failed", error=str(e))

    # Get northbound flow
    if northbound_repo:
        try:
            start = target_date - timedelta(days=5)
            flows = northbound_repo.get_flow(start, target_date)
            if flows:
                latest = flows[-1]
                nb_net = latest.net_flow_rmb or 0.0
                nb_trend = sum(f.net_flow_rmb or 0 for f in flows)
        except Exception as e:
            logger.warning("Northbound query failed", error=str(e))

    # Get margin data
    if margin_repo:
        try:
            start = target_date - timedelta(days=2)
            data = margin_repo.get_all(start, target_date)
            if len(data) >= 2:
                margin_change = (data[-1].margin_balance or 0) - (data[-2].margin_balance or 0)
                # ⚠ 单位换算（账本 `A178`，2026-11-03 实测）：`margin_trading.margin_balance`
                #   在库里是**元**（实测 2.31e12 ≈ 2.3 万亿元，全市场融资余额量级），
                #   而 `compute_composite_sentiment` 的归一化 `margin_balance_change / 50`
                #   是按**亿元**写的（典型日变动约 50 亿）。不换算 ⇒ 日变动 /50 后
                #   恒 ≫ 1 ⇒ `margin` 分量**永久钳在 ±1**，合成分等于「融资方向指示器」。
                #   ⭐ 这个单位错在仓储全不接时被「恒 0」挡住了（准则 20），
                #   本笔把仓储接上才让它露出来 —— 故必须一起修，⛔ 不能只接不修（半个修复）。
                margin_change = margin_change / 1e8
        except Exception as e:
            logger.warning("Margin query failed", error=str(e))

    return compute_composite_sentiment(
        news_sentiment_score=news_score,
        northbound_net_flow=nb_net,
        northbound_trend_5d=nb_trend,
        margin_balance_change=margin_change,
        price_volume_score=price_volume_score,
    )


def compute_price_volume_sentiment(
    daily_data: pd.DataFrame,
) -> float:
    """Compute price-volume relationship sentiment.

    Positive: price up on high volume (bullish confirmation)
    Negative: price down on high volume (bearish confirmation)
    Neutral: low volume or mixed signals

    Args:
        daily_data: DataFrame with change_pct and volume columns.

    Returns:
        Score from -1 (bearish) to 1 (bullish).
    """
    if len(daily_data) < 5:
        return 0.0

    recent = daily_data.tail(5)
    avg_vol = recent["volume"].mean()
    price_change = recent["change_pct"].sum()

    if avg_vol == 0:
        return 0.0

    vol_ratio = recent["volume"].iloc[-1] / avg_vol if avg_vol > 0 else 1.0

    # High volume up = bullish, high volume down = bearish
    if vol_ratio > 1.2:
        if price_change > 0:
            return min(1.0, vol_ratio * 0.5)
        else:
            return max(-1.0, -vol_ratio * 0.5)
    else:
        return max(-1.0, min(1.0, price_change * 0.02))  # Low conviction, clamped
