"""Cognitive layer: policy impact + market breadth divergence + northbound signal.

Bridges the gap between raw data and agent decision-making.
"""
from typing import Optional


# ═══════════════════════════════════════════════════════════════
# Policy Impact Scoring — keyword-based, department-weighted
# ═══════════════════════════════════════════════════════════════

POLICY_KEYWORDS: dict[str, float] = {
    # Monetary policy (highest impact)
    "降印花税": 3.0, "降准": 2.5, "降息": 3.0, "加息": -2.5,
    "提准": -2.0, "定向降准": 2.0, "LPR下调": 2.0, "LPR上调": -2.0,
    # Fiscal / government
    "国家队": 2.0, "汇金": 1.8, "证金": 1.5, "增持": 1.5,
    "减持": -1.5, "回购": 1.0, "分红": 0.5, "减税": 1.5,
    # Regulation
    "监管": -1.0, "整顿": -1.5, "风险提示": -1.0, "问询函": -0.8,
    "利好": 1.0, "利空": -1.0, "退市": -2.0, "ST": -1.0,
    # Industry-specific
    "补贴": 1.0, "扶持": 0.8, "放开": 0.5, "限购": -0.5,
    "松绑": 0.8, "收紧": -0.8, "扩容": 0.5,
}

SOURCE_WEIGHT: dict[str, float] = {
    "cls": 1.0,        # 财联社 — authoritative
    "xinhua": 0.9,     # 新华社
    "sec": 0.9,        # 证监会
    "sina": 0.6,       # 新浪
    "eastmoney": 0.4,  # 东方财富 — noisy
    "default": 0.5,
}


def score_policy_impact(text: str, source: str = "default",
                        department: str = "") -> float:
    """Score the market impact of a policy/news text.

    Args:
        text: Full news/policy text.
        source: News source identifier (cls, sina, eastmoney, etc.).
        department: Issuing department for additional weighting.

    Returns:
        Impact score: >1.5 = significant positive, <-1.0 = significant negative.
    """
    impact = 0.0
    text_lower = text.lower()

    for word, score in POLICY_KEYWORDS.items():
        if word in text or word.lower() in text_lower:
            impact += score

    # Department bonus: central-level departments carry more weight
    dept_bonus = {
        "央行": 1.3, "国务院": 1.3, "证监会": 1.2,
        "发改委": 1.1, "财政部": 1.1, "银保监会": 1.1,
    }
    if department and department in dept_bonus:
        impact *= dept_bonus[department]

    # Source weighting
    src_weight = SOURCE_WEIGHT.get(source, SOURCE_WEIGHT["default"])
    return round(impact * src_weight, 2)


def policy_override_regime(impact_score: float, current_regime: str) -> Optional[str]:
    """Determine if policy impact should override current regime.

    Args:
        impact_score: From score_policy_impact().
        current_regime: Current market regime.

    Returns:
        New regime if override warranted, else None.
    """
    if impact_score >= 2.5:
        return "STRONG_BULL"
    elif impact_score >= 1.5:
        return "WEAK_BULL" if current_regime in ("RANGING", "WEAK_BEAR") else None
    elif impact_score <= -2.0:
        return "STRONG_BEAR"
    elif impact_score <= -1.0:
        return "WEAK_BEAR" if current_regime in ("RANGING", "WEAK_BULL") else None
    return None


# ═══════════════════════════════════════════════════════════════
# Market Breadth — ADL / Divergence Detection
# ═══════════════════════════════════════════════════════════════

def analyze_market_breadth(stock_daily_changes: list[float],
                           index_change_pct: float = 0.0) -> dict:
    """Analyze market breadth for divergence signals.

    Args:
        stock_daily_changes: List of per-stock daily change_pct values.
        index_change_pct: Index daily change (e.g., SH 000001).

    Returns:
        {
            'up_ratio': float,          # % stocks with positive change
            'down_ratio': float,        # % stocks with negative change
            'breadth_signal': str,      # BULLISH / BEARISH / DIVERGENCE_BEARISH / NEUTRAL
            'adl_trend': str,           # RISING / FALLING / FLAT
        }
    """
    if not stock_daily_changes:
        return {'up_ratio': 0.5, 'breadth_signal': 'NEUTRAL'}

    n = len(stock_daily_changes)
    up_count = sum(1 for c in stock_daily_changes if c > 0)
    down_count = sum(1 for c in stock_daily_changes if c < 0)
    up_ratio = up_count / n if n > 0 else 0.5
    down_ratio = down_count / n if n > 0 else 0.5

    # Breadth signal
    if up_ratio > 0.65:
        breadth_signal = "BULLISH"
    elif down_ratio > 0.65:
        breadth_signal = "BEARISH"
    elif index_change_pct > 0.3 and up_ratio < 0.4:
        # Index green but most stocks red → fake rally
        breadth_signal = "DIVERGENCE_BEARISH"
    elif index_change_pct < -0.3 and up_ratio > 0.5:
        # Index red but most stocks green → stealth accumulation
        breadth_signal = "DIVERGENCE_BULLISH"
    else:
        breadth_signal = "NEUTRAL"

    return {
        'up_ratio': round(up_ratio, 4),
        'down_ratio': round(down_ratio, 4),
        'breadth_signal': breadth_signal,
        'advancing': up_count,
        'declining': down_count,
    }


# ═══════════════════════════════════════════════════════════════
# Northbound Flow Signal
# ═══════════════════════════════════════════════════════════════

def northbound_signal(net_flow_rmb: float, consecutive_days: int = 1) -> dict:
    """Generate trading signal from northbound capital flow.

    Args:
        net_flow_rmb: Daily net northbound flow in RMB (positive = inflow).
        consecutive_days: Number of consecutive days with same direction.

    Returns:
        {'signal': 'STRONG_BUY'|'BUY'|'NEUTRAL'|'SELL'|'STRONG_SELL',
         'confidence_mod': float,  # Multiplier for Hunter signal confidence
         'description': str}
    """
    flow_billion = abs(net_flow_rmb) / 1e8  # Convert to 亿

    if net_flow_rmb > 50e8:  # >50亿净流入
        if consecutive_days >= 3:
            return {'signal': 'STRONG_BUY', 'confidence_mod': 1.15,
                    'description': f'北向连续{consecutive_days}日净流入，累计{flow_billion:.0f}亿'}
        return {'signal': 'BUY', 'confidence_mod': 1.10,
                'description': f'北向净流入{flow_billion:.0f}亿'}
    elif net_flow_rmb > 10e8:  # >10亿
        return {'signal': 'BUY', 'confidence_mod': 1.05,
                'description': f'北向净流入{flow_billion:.0f}亿'}
    elif net_flow_rmb < -30e8:  # >30亿净流出
        return {'signal': 'STRONG_SELL', 'confidence_mod': 0.50,
                'description': f'北向大幅流出{flow_billion:.0f}亿 — 猎豹降权50%'}
    elif net_flow_rmb < -10e8:
        return {'signal': 'SELL', 'confidence_mod': 0.75,
                'description': f'北向净流出{flow_billion:.0f}亿'}
    return {'signal': 'NEUTRAL', 'confidence_mod': 1.0,
            'description': f'北向净流量{flow_billion:.1f}亿，中性'}
