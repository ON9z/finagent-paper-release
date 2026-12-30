"""Northbound (北向资金) fund flow analysis.

Analyzes patterns in foreign capital flows through Stock Connect,
detecting trends, anomalies, and sector preferences.
"""

from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


def analyze_northbound_flow(
    flow_data: pd.DataFrame,
    lookback: int = 20,
) -> dict:
    """Analyze northbound fund flow patterns.

    Args:
        flow_data: DataFrame with columns: date, net_flow_rmb, buy_amount, sell_amount, cumulative.
        lookback: Analysis lookback period.

    Returns:
        {
            "trend": "inflow" | "outflow" | "neutral",
            "strength": 0-100,
            "consecutive_days": int,  # consecutive inflow/outflow days
            "ma5": float,             # 5-day moving average
            "ma20": float,
            "anomaly": bool,          # Is today's flow anomalous?
            "cumulative_trend": str,  # "accelerating" | "decelerating" | "stable"
        }
    """
    if flow_data.empty or len(flow_data) < 5:
        return {
            "trend": "neutral", "strength": 0, "consecutive_days": 0,
            "ma5": 0.0, "ma20": 0.0, "anomaly": False, "cumulative_trend": "stable",
        }

    df = flow_data.sort_values("date").tail(lookback)
    # 09-11: net_flow_rmb 可能为 NULL(北向数据缺口)。object dtype 下 None 参与
    # .sum() 会 None+None 崩(unsupported operand +: 'NoneType')。转数值并 dropna,
    # 缺值日期直接跳过, 不参与趋势/移动平均。
    df = df.assign(net_flow_rmb=pd.to_numeric(df["net_flow_rmb"], errors="coerce"))
    df = df.dropna(subset=["net_flow_rmb"])
    if df.empty or len(df) < 5:
        return {
            "trend": "neutral", "strength": 0, "consecutive_days": 0,
            "ma5": 0.0, "ma20": 0.0, "anomaly": False, "cumulative_trend": "stable",
        }
    net_flows = df["net_flow_rmb"].values

    # Trend and strength
    recent_5d = net_flows[-5:].sum() if len(net_flows) >= 5 else net_flows.sum()
    recent_20d = net_flows.sum()

    if recent_5d > 10:
        trend = "inflow"
    elif recent_5d < -10:
        trend = "outflow"
    else:
        trend = "neutral"

    # Strength (0-100): normalize by typical daily flow magnitude
    avg_abs_flow = np.abs(net_flows[-20:]).mean() if len(net_flows) >= 20 else np.abs(net_flows).mean()
    if avg_abs_flow > 0:
        strength = min(100.0, abs(recent_5d) / avg_abs_flow * 50)
    else:
        strength = 0.0

    # Consecutive days
    consecutive = 0
    direction = np.sign(recent_5d)
    if direction != 0:
        for flow in reversed(net_flows):
            if np.sign(flow) == direction:
                consecutive += 1
            else:
                break

    # Moving averages
    ma5 = pd.Series(net_flows).rolling(5).mean().iloc[-1] if len(net_flows) >= 5 else 0
    ma20 = pd.Series(net_flows).rolling(20).mean().iloc[-1] if len(net_flows) >= 20 else 0

    # Anomaly detection: is today's flow > 2 std from 20-day mean?
    if len(net_flows) >= 20:
        std_20 = np.std(net_flows[-20:])
        anomaly = abs(net_flows[-1] - ma20) > 2 * std_20 if std_20 > 0 else False
    else:
        anomaly = False

    # Cumulative trend (accelerating or decelerating)
    if len(net_flows) >= 10:
        first_5 = net_flows[-10:-5].sum()
        last_5 = net_flows[-5:].sum()
        if abs(last_5) > abs(first_5) * 1.3:
            cumulative_trend = "accelerating"
        elif abs(last_5) < abs(first_5) * 0.7:
            cumulative_trend = "decelerating"
        else:
            cumulative_trend = "stable"
    else:
        cumulative_trend = "stable"

    return {
        "trend": trend,
        "strength": round(strength, 1),
        "consecutive_days": consecutive,
        "ma5": round(ma5, 2),
        "ma20": round(ma20, 2),
        "anomaly": anomaly,
        "cumulative_trend": cumulative_trend,
    }


def analyze_northbound_stocks(
    stock_data: pd.DataFrame,
    top_n: int = 10,
) -> dict:
    """Analyze which stocks northbound money is flowing into/out of.

    Args:
        stock_data: DataFrame with: code, name, net_flow, hold_ratio, change_ratio.
        top_n: Number of top stocks to return.

    Returns:
        {
            "top_inflows": [...],    # Most bought
            "top_outflows": [...],   # Most sold
            "top_holdings": [...],   # Highest foreign ownership
            "sector_concentration": {},  # Top sectors by flow
        }
    """
    if stock_data.empty:
        return {"top_inflows": [], "top_outflows": [], "top_holdings": [],
                "sector_concentration": {}}

    df = stock_data.copy()

    # Top inflows (by net flow)
    top_inflows = (
        df.nlargest(top_n, "net_flow")[["code", "name", "net_flow", "hold_ratio"]]
        .to_dict("records")
    )

    # Top outflows
    top_outflows = (
        df.nsmallest(top_n, "net_flow")[["code", "name", "net_flow", "hold_ratio"]]
        .to_dict("records")
    )

    # Top holdings (by hold ratio)
    top_holdings = (
        df.nlargest(top_n, "hold_ratio")[["code", "name", "hold_ratio", "change_ratio"]]
        .to_dict("records")
    )

    return {
        "top_inflows": top_inflows,
        "top_outflows": top_outflows,
        "top_holdings": top_holdings,
    }


def detect_northbound_anomaly(
    current_flow: float,
    historical_flows: list[float],
    threshold_std: float = 2.0,
) -> dict:
    """Detect if current northbound flow is anomalous.

    Args:
        current_flow: Today's net flow.
        historical_flows: Historical daily net flows.
        threshold_std: Standard deviation threshold.

    Returns:
        {"is_anomaly": bool, "z_score": float, "direction": str}
    """
    if len(historical_flows) < 20:
        return {"is_anomaly": False, "z_score": 0.0, "direction": "normal"}

    mean = np.mean(historical_flows)
    std = np.std(historical_flows)

    if std == 0:
        return {"is_anomaly": False, "z_score": 0.0, "direction": "normal"}

    z_score = (current_flow - mean) / std

    return {
        "is_anomaly": abs(z_score) > threshold_std,
        "z_score": round(z_score, 2),
        "direction": "surge_inflow" if z_score > threshold_std else
                     "surge_outflow" if z_score < -threshold_std else "normal",
    }
