"""Sector/industry rotation analysis for Chinese A-share market.

Tracks relative strength of Shenwan industry sectors and detects
rotation patterns: momentum continuation, mean reversion, leadership changes.
"""

from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


def compute_sector_relative_strength(
    sector_data: dict[str, pd.DataFrame],
    lookback: int = 20,
) -> pd.DataFrame:
    """Compute relative strength for each sector.

    Args:
        sector_data: Dict mapping sector_name -> DataFrame with 'change_pct' column.
        lookback: Lookback period for relative strength calculation.

    Returns:
        DataFrame with columns: sector, return_Nd, strength_rank, momentum_score.
    """
    results = []

    for sector_name, df in sector_data.items():
        if len(df) < lookback:
            continue

        recent = df.tail(lookback)
        cumulative_return = (1 + recent["change_pct"] / 100).prod() - 1

        # Short-term momentum (5d)
        st_momentum = (1 + recent["change_pct"].tail(5) / 100).prod() - 1 if len(recent) >= 5 else 0

        # Volume trend
        avg_volume = recent["volume"].mean() if "volume" in recent.columns else 0

        results.append({
            "sector": sector_name,
            "return_20d": round(cumulative_return * 100, 2),
            "return_5d": round(st_momentum * 100, 2),
            "avg_volume": avg_volume,
        })

    if not results:
        return pd.DataFrame()

    df = pd.DataFrame(results)
    df["strength_rank"] = df["return_20d"].rank(ascending=False).astype(int)
    df["momentum_score"] = df["return_5d"].rank(ascending=False).astype(int)
    df = df.sort_values("strength_rank")

    return df


def detect_sector_rotation(
    sector_data: dict[str, pd.DataFrame],
    window: int = 5,
) -> dict:
    """Detect current sector rotation patterns.

    Args:
        sector_data: Dict of sector_name -> DataFrame with change_pct.
        window: Comparison window in trading days.

    Returns:
        {
            "leaders": [...],       # Top 3 sectors
            "laggards": [...],      # Bottom 3 sectors
            "improving": [...],     # Sectors gaining momentum (rank up 3+)
            "declining": [...],     # Sectors losing momentum (rank down 3+)
            "rotation_speed": float,  # How fast sectors are rotating (0-1)
            "pattern": str,         # 'momentum_continuation', 'mean_reversion', 'chaotic'
        }
    """
    current = compute_sector_relative_strength(sector_data, lookback=20)

    if current.empty:
        return {"leaders": [], "laggards": [], "improving": [],
                "declining": [], "rotation_speed": 0.0, "pattern": "unknown"}

    # Previous period (shift window back)
    prev_window = {}
    for sector, df in sector_data.items():
        if len(df) >= 20 + window:
            prev_window[sector] = df.iloc[:-(window)]
        else:
            prev_window[sector] = df

    previous = compute_sector_relative_strength(prev_window, lookback=20)

    # Detect changes
    improving = []
    declining = []

    if not previous.empty:
        for _, row in current.iterrows():
            sector = row["sector"]
            prev_row = previous[previous["sector"] == sector]
            if prev_row.empty:
                continue
            rank_change = prev_row.iloc[0]["strength_rank"] - row["strength_rank"]
            if rank_change >= 3:
                improving.append({"sector": sector, "rank_change": int(rank_change)})
            elif rank_change <= -3:
                declining.append({"sector": sector, "rank_change": int(rank_change)})

    # Leaders and laggards
    leaders = current.head(3)[["sector", "return_20d"]].to_dict("records")
    laggards = current.tail(3)[["sector", "return_20d"]].to_dict("records")

    # Rotation speed: std of rank changes
    if not previous.empty and len(current) == len(previous):
        rank_changes = []
        for _, row in current.iterrows():
            prev_row = previous[previous["sector"] == row["sector"]]
            if not prev_row.empty:
                rank_changes.append(abs(row["strength_rank"] - prev_row.iloc[0]["strength_rank"]))
        rotation_speed = min(1.0, np.std(rank_changes) / 10) if rank_changes else 0.0
    else:
        rotation_speed = 0.0

    # Pattern detection
    if rotation_speed > 0.5:
        pattern = "chaotic"
    elif len(improving) > len(declining) + 2:
        pattern = "mean_reversion"
    elif len(declining) > len(improving) + 2:
        pattern = "momentum_continuation"
    else:
        pattern = "momentum_continuation"

    return {
        "leaders": leaders,
        "laggards": laggards,
        "improving": improving,
        "declining": declining,
        "rotation_speed": round(rotation_speed, 3),
        "pattern": pattern,
    }


def get_sector_momentum_rank(
    sector_returns: pd.DataFrame,
    periods: list[int] = [5, 10, 20, 60],
) -> pd.DataFrame:
    """Compute multi-period momentum ranking for sectors.

    Args:
        sector_returns: DataFrame with columns: date, sector, return_pct.
        periods: Momentum periods in trading days.

    Returns:
        DataFrame with composite momentum score per sector.
    """
    if sector_returns.empty:
        return pd.DataFrame()

    sectors = sector_returns["sector"].unique()
    results = []

    for sector in sectors:
        sector_df = sector_returns[sector_returns["sector"] == sector].copy()
        if sector_df.empty:
            continue

        sector_df = sector_df.sort_values("date")
        record = {"sector": sector}

        for period in periods:
            if len(sector_df) >= period:
                cumulative = (1 + sector_df["return_pct"].tail(period) / 100).prod() - 1
                record[f"momentum_{period}d"] = round(cumulative * 100, 2)
            else:
                record[f"momentum_{period}d"] = 0.0

        # Composite score: weighted sum (more weight on recent)
        weights = {5: 0.4, 10: 0.3, 20: 0.2, 60: 0.1}
        composite = sum(
            record.get(f"momentum_{p}d", 0) * w
            for p, w in weights.items()
        )
        record["composite_score"] = round(composite, 2)
        results.append(record)

    df = pd.DataFrame(results)
    if not df.empty:
        df["rank"] = df["composite_score"].rank(ascending=False).astype(int)
        df = df.sort_values("rank")
    return df
