"""Fundamental analysis for A-share stocks.

Computes valuation scores, quality scores, and composite fundamental ratings.
"""

from typing import Optional

import numpy as np
import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


def compute_valuation_score(
    pe_ttm: float,
    pb: float,
    industry_pe_median: Optional[float] = None,
    industry_pb_median: Optional[float] = None,
) -> dict:
    """Compute valuation score for a stock.

    Score from 0 (extremely overvalued) to 100 (extremely undervalued).

    Args:
        pe_ttm: TTM PE ratio.
        pb: Price-to-book ratio.
        industry_pe_median: Industry median PE (for relative valuation).
        industry_pb_median: Industry median PB.

    Returns:
        {
            "score": 0-100,
            "label": "undervalued" | "fair" | "overvalued",
            "pe_percentile": float,  # vs industry
            "pb_percentile": float,
        }
    """
    score = 50.0  # Start neutral

    # PE scoring (lower = better, but negative PE is bad)
    if pe_ttm is not None and pe_ttm > 0:
        # 0-10: excellent, 10-20: good, 20-30: fair, 30-50: expensive, 50+: very expensive
        if pe_ttm < 10:
            score += 25
        elif pe_ttm < 20:
            score += 10
        elif pe_ttm < 30:
            score += 0
        elif pe_ttm < 50:
            score -= 10
        else:
            score -= 20
    elif pe_ttm is not None and pe_ttm <= 0:
        score -= 15  # Loss-making company

    # PB scoring
    if pb is not None and pb > 0:
        if pb < 1:
            score += 15
        elif pb < 2:
            score += 5
        elif pb < 4:
            score += 0
        elif pb < 8:
            score -= 5
        else:
            score -= 10

    # Relative to industry
    pe_percentile = None
    pb_percentile = None

    if industry_pe_median and pe_ttm and pe_ttm > 0:
        pe_ratio = pe_ttm / industry_pe_median
        pe_percentile = round(pe_ratio, 2)
        if pe_ratio < 0.7:
            score += 10
        elif pe_ratio > 1.5:
            score -= 10

    if industry_pb_median and pb and pb > 0:
        pb_ratio = pb / industry_pb_median
        pb_percentile = round(pb_ratio, 2)
        if pb_ratio < 0.7:
            score += 5
        elif pb_ratio > 1.5:
            score -= 5

    score = max(0.0, min(100.0, score))

    # Label
    if score >= 65:
        label = "undervalued"
    elif score >= 35:
        label = "fair"
    else:
        label = "overvalued"

    return {
        "score": round(score, 1),
        "label": label,
        "pe_percentile": pe_percentile,
        "pb_percentile": pb_percentile,
    }


def compute_quality_score(
    roe: Optional[float] = None,
    revenue_growth: Optional[float] = None,
    debt_to_equity: Optional[float] = None,
    gross_margin: Optional[float] = None,
    dividend_yield: Optional[float] = None,
) -> dict:
    """Compute business quality score.

    Args:
        roe: Return on Equity (%).
        revenue_growth: Revenue growth rate (%).
        debt_to_equity: Debt-to-equity ratio.
        gross_margin: Gross profit margin (%).
        dividend_yield: Dividend yield (%).

    Returns:
        {"score": 0-100, "label": "high" | "medium" | "low"}
    """
    score = 50.0

    # ROE: DuPont analysis style
    if roe is not None:
        if roe > 20:
            score += 20
        elif roe > 15:
            score += 10
        elif roe > 10:
            score += 5
        elif roe > 5:
            score += 0
        elif roe > 0:
            score -= 5
        else:
            score -= 15

    # Revenue growth
    if revenue_growth is not None:
        if revenue_growth > 30:
            score += 15
        elif revenue_growth > 20:
            score += 10
        elif revenue_growth > 10:
            score += 5
        elif revenue_growth > 0:
            score += 0
        else:
            score -= 10

    # Debt level (lower is better for quality)
    if debt_to_equity is not None:
        if debt_to_equity < 0.5:
            score += 10
        elif debt_to_equity < 1.0:
            score += 5
        elif debt_to_equity < 2.0:
            score += 0
        else:
            score -= 10

    # Gross margin
    if gross_margin is not None:
        if gross_margin > 50:
            score += 10
        elif gross_margin > 30:
            score += 5
        elif gross_margin > 15:
            score += 0
        else:
            score -= 5

    # Dividend yield (bonus for income investors)
    if dividend_yield is not None:
        if dividend_yield > 3:
            score += 5
        elif dividend_yield > 1:
            score += 2

    score = max(0.0, min(100.0, score))

    if score >= 65:
        label = "high"
    elif score >= 35:
        label = "medium"
    else:
        label = "low"

    return {"score": round(score, 1), "label": label}
