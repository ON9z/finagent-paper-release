"""Market regime detection — bull/bear/ranging classification.

Uses heuristic scoring on multiple dimensions:
- Market breadth (% stocks above MA20)
- Volume trend (current vs 20d average)
- Northbound fund flow direction
- Volatility (realized)
- Trend strength (price vs MA60/MA120/MA250)
"""

import threading
from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


_breadth_cache: dict = {"date": None, "value": None}


def compute_market_breadth(ma_window: int = 20, asof: Optional[str] = None) -> Optional[float]:
    """真实的「% 股票站上 MA20」市场广度 (0-1), 日级缓存。

    ``asof``: 指定历史日期时按**该日**（point-in-time）计算，⛔ 不读 asof 之后的行。
    ⚠ 存在的唯一理由 = 回填 `market_state_daily` 的历史缺口（2026-10-18 用户裁决 H-4）：
    原实现只取「最新交易日」⇒ 用它回填历史日会把**今天的**广度掺进历史 regime。
    ``asof=None`` 时行为与改动前**逐字相同**（生产路径，含日级缓存）。

    detect_regime 的 ``market_breadth`` 参数本来就是接收这个值的, 但历史上一路
    传 None → 走了 index 自回归的 fallback, 而那个 fallback 把「指数近 20 日
    有几日红盘」标成 breadth_score 混进加权总分(权重 20%) —— 名字叫广度, 算的
    根本不是广度。这里补上真值, 让调用方显式传入。

    取 stock_daily 最新一个有 ≥1000 只的交易日(与 sina_learner._full_market_breadth
    同门槛, 避免盘中只有零星几十行时算出荒谬值)。数据不足返回 None → 调用方回退
    到 index fallback(其值会被正确标注为动量代理, 见 detect_regime 内注释)。

    注: 这是横截面口径(某一天多少股票 close>MA20), 不是时序口径。为省时只扫最近
    30 个交易日(覆盖 MA20 窗口 + 停牌冗余), 全程窗口函数, <1s。
    """
    import datetime as _dt
    _today = _dt.date.today().isoformat()
    if asof is None and _breadth_cache["date"] == _today:
        return _breadth_cache["value"]
    value = None
    try:
        import sqlite3
        from src.utils.config_loader import get_storage_path
        db = str(get_storage_path("database.market_db"))
        conn = sqlite3.connect(db)
        try:
            if asof is None:
                day = conn.execute(
                    "SELECT date FROM stock_daily WHERE close>0 GROUP BY date "
                    "HAVING COUNT(*)>=1000 ORDER BY date DESC LIMIT 1").fetchone()
                if not day:
                    return None
                day = day[0]
            else:
                day = asof      # ⚠ point-in-time：下面的窗口是 date<=day ⇒ ⛔ 不读 asof 之后的行
            # 只扫最近 30 个交易日(MA20 窗口 + 停牌冗余), 避免全表窗口扫描(9s→<1s)
            recent = [r[0] for r in conn.execute(
                "SELECT DISTINCT date FROM stock_daily WHERE close>0 AND date<=? "
                "ORDER BY date DESC LIMIT 30", (day,)).fetchall()]
            if not recent:
                return None
            qmarks = ",".join("?" for _ in recent)
            row = conn.execute(
                f"""
                SELECT COUNT(*), SUM(CASE WHEN close > ma THEN 1 ELSE 0 END)
                FROM (
                    SELECT code, close,
                           AVG(close) OVER (PARTITION BY code ORDER BY date
                                ROWS BETWEEN {ma_window - 1} PRECEDING AND CURRENT ROW) AS ma,
                           ROW_NUMBER() OVER (PARTITION BY code ORDER BY date DESC) AS rn
                    FROM stock_daily
                    WHERE close > 0 AND date IN ({qmarks})
                ) WHERE rn = 1
                """, recent).fetchone()
            if row and row[0]:
                total, above = int(row[0]), int(row[1] or 0)
                # 窗口不满 ma_window 日(次新股/长期停牌)MA 偏低, 样本够大时影响可忽略
                if total >= 1000:
                    value = above / total
        finally:
            conn.close()
    except Exception:
        value = None
    if asof is None:    # ⚠ 回填读数 ⛔ 不写缓存（否则历史值会污染之后的生产路径）
        _breadth_cache["date"] = _today
        _breadth_cache["value"] = value
    return value


def detect_regime(
    index_data: pd.DataFrame,
    market_breadth: Optional[float] = None,
    daily_breadth: Optional[float] = None,
    volume_ratio: Optional[float] = None,
    northbound_trend: Optional[float] = None,
    volatility: Optional[float] = None,
    # 默认关闭: 2026-08-30 回测(scripts/backtest_regime_override.py, 上证指数6年1454根)
    # 显示 short-Sharpe 急变覆盖方向正确率≈掷硬币(向上52%/向下45%), 未来收益≈基线,
    # 触发率高达 19%(过灵敏)。不接入生产, 保留参数供 A/B 复现。
    apply_short_sharpe_override: bool = False,
) -> dict:
    """Detect current market regime using heuristic scoring.

    Args:
        index_data: DataFrame with columns: date, close, volume, change_pct.
                    At minimum 60 rows for proper detection.
        market_breadth: % of stocks above MA20 (0-1). Computed from index if None.
        daily_breadth: 当日上涨家数占比 (0-1, 来自 stock_daily 全市场涨跌家数)。
            与 market_breadth (趋势宽度, 慢) 正交: 前者测「站上MA20多少」, 后者测
            「今天多少只涨」——权重股护盘日指数微跌但 81% 个股跌时, 只有这一项能翻负分。
            见 [[finagent-index-vs-breadth-blindspot]]。
        volume_ratio: Current volume / 20d average.
        northbound_trend: 5-day northbound net flow direction.
        volatility: 20-day realized volatility (annualized).

    Returns:
        {
            "regime": "STRONG_BULL" | "WEAK_BULL" | "RANGING" | "WEAK_BEAR" | "STRONG_BEAR",
            "confidence": 0-1,
            "score": float,       # Raw score (-5 to +5)
            "indicators": {
                "trend_strength": float,
                "breadth_score": float,
                "volume_score": float,
                "volatility_score": float,
                "northbound_score": float,
            }
        }
    """
    if len(index_data) < 20:
        return {
            "regime": "RANGING", "confidence": 0.0, "score": 0.0,
            "indicators": {},
        }

    df = index_data.copy()
    close = df["close"].values

    # ── Load config (initialize defaults first, then try to override) ──
    w_trend, w_breadth, w_daily_breadth, w_volume, w_volatility, w_nb = 2.0, 1.0, 1.5, 0.5, 1.0, 0.5
    t_strong_bull, t_weak_bull, t_weak_bear, t_strong_bear = 2.5, 1.0, -1.0, -2.5
    base_vol = 0.20
    try:
        from src.utils.config_loader import get_config
        cfg = get_config()
        analysis_cfg = cfg.get("analysis") or {}
        regime_cfg = analysis_cfg.get("regime", {}) if isinstance(analysis_cfg, dict) else {}
        weights = regime_cfg.get("weights", {})
        thresholds = regime_cfg.get("thresholds", {})
        if weights:
            w_trend = weights.get("trend", w_trend)
            w_breadth = weights.get("breadth", w_breadth)
            w_daily_breadth = weights.get("daily_breadth", w_daily_breadth)
            w_volume = weights.get("volume", w_volume)
            w_volatility = weights.get("volatility", w_volatility)
            w_nb = weights.get("northbound", w_nb)
        if thresholds:
            t_strong_bull = thresholds.get("strong_bull", t_strong_bull)
            t_weak_bull = thresholds.get("weak_bull", t_weak_bull)
            t_weak_bear = thresholds.get("weak_bear", t_weak_bear)
            t_strong_bear = thresholds.get("strong_bear", t_strong_bear)
        base_vol = regime_cfg.get("baseline_volatility", base_vol)
    except Exception:
        pass

    # 1. Trend Strength Score (-2 to +2)
    trend_score = _compute_trend_score(df)

    # 2. Breadth Score (-1 to +1) — 趋势宽度 (% 站上 MA20), 慢
    breadth_score = 0.0
    if market_breadth is not None:
        breadth_score = (market_breadth - 0.5) * 2  # Map 0-1 to -1 to +1
    elif "change_pct" in df.columns:
        # 兜底: 用「指数近 20 日红盘占比」近似。注意这不是真广度(是动量代理),
        # 仅在 compute_market_breadth() 数据不足(<1000 只)返回 None 时才走到这里。
        # 生产调用方(get_current_regime/orchestrator)已显式传入真广度, 正常不会命中。
        returns = df["change_pct"].dropna().tail(20)
        if len(returns) > 0:
            pos_ratio = (returns > 0).sum() / len(returns)
            breadth_score = (pos_ratio - 0.5) * 2

    # 2b. Daily Breadth Score (-1 to +1) — 当日涨跌家数 (up_down_ratio), 快, 正交于 #2。
    # 缺数据 (None) 时中性 0 分, 不惩罚 (与 northbound 一致: 数据不可得 = 不 bias)。
    daily_breadth_score = 0.0
    if daily_breadth is not None:
        daily_breadth_score = (daily_breadth - 0.5) * 2  # Map 0-1 to -1 to +1

    # 3. Volume Score (-1 to +1)
    if volume_ratio is not None:
        volume_score = min(1.0, max(-1.0, (volume_ratio - 1.0)))
    else:
        vol = df["volume"].values
        if len(vol) >= 20:
            vol_ratio = vol[-5:].mean() / max(vol[-20:].mean(), 0.01)
            volume_score = min(1.0, max(-1.0, (vol_ratio - 1.0)))
        else:
            volume_score = 0.0

    # 4. Volatility Score (-1 to +1)
    # Higher vol = more bearish (fear), lower vol = more bullish (complacency)
    if volatility is not None:
        volatility_score = -min(1.0, max(-1.0, (volatility - base_vol) / max(base_vol * 0.5, 0.01)))
    elif "change_pct" in df.columns:
        returns = df["change_pct"].dropna().tail(20) / 100
        if len(returns) > 5:
            realized_vol = returns.std() * np.sqrt(252)
            volatility_score = -min(1.0, max(-1.0, (realized_vol - base_vol) / max(base_vol * 0.5, 0.01)))
        else:
            volatility_score = 0.0

    # 5. Northbound Score (-1 to +1) — 0.0 when data unavailable (neutral, not bearish)
    if northbound_trend is not None:
        nb_score = min(1.0, max(-1.0, northbound_trend))
    else:
        nb_score = 0.0  # Neutral: data not available, don't penalize

    # Weighted total score
    total_score = (
        trend_score * w_trend
        + breadth_score * w_breadth
        + daily_breadth_score * w_daily_breadth
        + volume_score * w_volume
        + volatility_score * w_volatility
        + nb_score * w_nb
    )
    total_score = max(-5.0, min(5.0, total_score))

    # Classify regime using configurable thresholds
    t_sb = t_strong_bull
    t_wb = t_weak_bull
    t_wbe = t_weak_bear
    t_sbe = t_strong_bear

    if total_score > t_sb:
        regime = "STRONG_BULL"
        confidence = min(0.95, (total_score - t_sb) / max(abs(t_sb), 0.01) * 0.5 + 0.5)
    elif total_score > t_wb:
        regime = "WEAK_BULL"
        confidence = min(0.9, (total_score - t_wb) / max(abs(t_sb - t_wb), 0.01) * 0.4 + 0.5)
    elif total_score > t_wbe:
        regime = "RANGING"
        confidence = 0.6 - abs(total_score) / max(abs(t_wb - t_wbe), 0.01) * 0.2
    elif total_score > t_sbe:
        regime = "WEAK_BEAR"
        confidence = min(0.9, (t_wbe - total_score) / max(abs(t_wbe - t_sbe), 0.01) * 0.4 + 0.5)
    else:
        regime = "STRONG_BEAR"
        confidence = min(0.95, (t_sbe - total_score) / max(abs(t_sbe), 0.01) * 0.5 + 0.5)

    # 急变强制覆盖(short-Sharpe ±2σ): 提前翻 regime, 弥补慢窗(MA60)滞后。
    # A/B 回测可用 apply_short_sharpe_override=False 关掉对比。
    if apply_short_sharpe_override:
        regime, confidence = _short_sharpe_override(close, regime, confidence)

    return {
        "regime": regime,
        "confidence": round(confidence, 3),
        "score": round(total_score, 2),
        "indicators": {
            "trend_strength": round(trend_score, 3),
            "breadth_score": round(breadth_score, 3),
            "daily_breadth_score": round(daily_breadth_score, 3),
            "volume_score": round(volume_score, 3),
            "volatility_score": round(volatility_score, 3),
            "northbound_score": round(nb_score, 3),
        },
    }


def _compute_trend_score(df: pd.DataFrame) -> float:
    """Compute trend strength score from -2 to +2 using pre-computed MAs."""
    close = df["close"].values
    n = len(close)
    if n < 20:
        return 0.0

    current = close[-1]

    # Use direct numpy means on tail for speed (avoid creating Series)
    ma20 = np.mean(close[-20:]) if n >= 20 else current
    ma60 = np.mean(close[-60:]) if n >= 60 else current
    ma120 = np.mean(close[-120:]) if n >= 120 else current

    score = 0.0

    if not np.isnan(ma20):
        score += 0.4 if current > ma20 else -0.4
    if not np.isnan(ma60) and n >= 60:
        score += 0.5 if current > ma60 else -0.5
    if not np.isnan(ma120) and n >= 120:
        score += 0.3 if current > ma120 else -0.3

    # MA alignment
    if not np.isnan(ma20) and not np.isnan(ma60) and n >= 60:
        score += 0.3 if ma20 > ma60 else -0.3

    # Recent momentum
    if n >= 5 and close[-5] > 0:
        ret_5d = (current / close[-5] - 1) * 100
        if ret_5d > 2: score += 0.5
        elif ret_5d > 0: score += 0.2
        elif ret_5d > -2: score -= 0.2
        else: score -= 0.5

    return max(-2.0, min(2.0, score))


def _short_sharpe_override(close: np.ndarray, regime: str, conf: float) -> tuple[str, float]:
    """急变强制覆盖: 以 close[-1] 为当前, 用 5 日收益 / 60 日波动(short-Sharpe)提前翻 regime。

    弥补慢窗(MA60)滞后: 市场急转时 5 日动量在趋势分里只占 ±0.5 权重, 翻不动标签;
    这里用 short-Sharpe 超 ±2σ 强制切换(与 detect_regime_history 原内联实现语义一致)。
    """
    n = len(close)
    if n < 60:
        return regime, conf
    if close[-5] <= 0 or close[-1] <= 0:
        return regime, conf
    r5 = close[-1] / close[-5] - 1.0
    rets_60d = np.diff(close[-60:]) / close[-60:-1]
    rets_60d = np.nan_to_num(rets_60d, nan=0.0, posinf=0.0, neginf=0.0)
    vol60 = float(np.std(rets_60d)) if rets_60d.size > 1 else 0.01
    if vol60 <= 1e-8:
        return regime, conf
    short_sharpe = r5 / vol60
    if short_sharpe > 2.0:
        return "STRONG_BULL", min(0.90, abs(short_sharpe) / 4)
    if short_sharpe < -2.0:
        return "STRONG_BEAR", min(0.90, abs(short_sharpe) / 4)
    if short_sharpe > 1.2 and regime in ("RANGING", "WEAK_BEAR"):
        return "WEAK_BULL", conf
    if short_sharpe < -1.2 and regime in ("RANGING", "WEAK_BULL"):
        return "WEAK_BEAR", conf
    return regime, conf


def detect_regime_history(
    index_data: pd.DataFrame,
    window: int = 60,
) -> pd.DataFrame:
    """Detect regime for each day using an efficient sliding window.

    Pre-computes all rolling indicators once, then classifies each day
    from pre-computed values — O(n) instead of O(n × window)."""
    if len(index_data) < window:
        return pd.DataFrame()

    df = index_data.copy()
    close = df["close"].values
    n = len(close)

    # Pre-compute trend scores: position vs MAs + momentum
    ma20 = pd.Series(close).rolling(20, min_periods=1).mean().values
    ma60 = pd.Series(close).rolling(60, min_periods=1).mean().values
    ma120 = pd.Series(close).rolling(min(120, n), min_periods=1).mean().values

    # Pre-compute volatility: 20-day rolling std of returns
    if "change_pct" in df.columns:
        rets = df["change_pct"].dropna().values / 100
    else:
        rets = np.diff(close) / close[:-1]
    rets = np.append([0], rets) if len(rets) < n else rets
    rolling_vol = pd.Series(rets).rolling(20, min_periods=5).std().values * np.sqrt(252)

    # Pre-compute volume ratio
    vol = df["volume"].values if "volume" in df.columns else np.ones(n)
    vol_ma20 = pd.Series(vol).rolling(20, min_periods=1).mean().values

    # Load config-driven weights once before the loop (avoid O(n) config reads)
    try:
        from src.utils.config_loader import get_config
        cfg = get_config()
        w_trend = float(cfg.get("analysis.regime.weights.trend", 2.0))
        w_breadth = float(cfg.get("analysis.regime.weights.breadth", 1.0))
        w_volume = float(cfg.get("analysis.regime.weights.volume", 0.5))
        w_volatility = float(cfg.get("analysis.regime.weights.volatility", 1.0))
        w_northbound = float(cfg.get("analysis.regime.weights.northbound", 0.5))
    except Exception:
        w_trend, w_breadth, w_volume, w_volatility, w_northbound = 2.0, 1.0, 0.5, 1.0, 0.5

    results = []
    for i in range(window, n + 1):
        cur_close = close[i - 1]
        cur_ma20 = ma20[i - 1]
        cur_ma60 = ma60[i - 1] if i > 60 else cur_close
        cur_ma120 = ma120[i - 1] if i > 120 else cur_close

        # Trend score
        score = 0.0
        if not np.isnan(cur_ma20):
            score += 0.4 if cur_close > cur_ma20 else -0.4
        if not np.isnan(cur_ma60):
            score += 0.5 if cur_close > cur_ma60 else -0.5
        if not np.isnan(cur_ma120):
            score += 0.3 if cur_close > cur_ma120 else -0.3
        if not np.isnan(cur_ma20) and not np.isnan(cur_ma60):
            score += 0.3 if cur_ma20 > cur_ma60 else -0.3
        if i >= 5:
            ret_5d = (close[i - 1] / close[i - 5] - 1) * 100 if close[i - 5] > 0 else 0
            if ret_5d > 2: score += 0.5
            elif ret_5d > 0: score += 0.2
            elif ret_5d > -2: score -= 0.2
            else: score -= 0.5
        trend_score = max(-2.0, min(2.0, score))

        # Breadth: positive return ratio in window
        w_rets = rets[max(0, i - 20):i]
        pos_ratio = (w_rets > 0).sum() / max(len(w_rets), 1)
        breadth_score = (pos_ratio - 0.5) * 2

        # Volume score
        if i >= 20:
            vol_ratio = vol[max(0, i - 5):i].mean() / max(vol_ma20[i - 1], 0.01)
            volume_score = min(1.0, max(-1.0, vol_ratio - 1.0))
        else:
            volume_score = 0.0

        # Volatility score
        cur_vol = rolling_vol[i - 1] if i <= len(rolling_vol) else 0.2
        volatility_score = -min(1.0, max(-1.0, (cur_vol - 0.20) / 0.10)) if not np.isnan(cur_vol) else 0.0

        # Total score — weights loaded once before loop
        total_score = (trend_score * w_trend + breadth_score * w_breadth +
                       volume_score * w_volume + volatility_score * w_volatility)
        total_score = max(-5.0, min(5.0, total_score))

        # Classify
        if total_score > 2.5:
            regime, conf = "STRONG_BULL", min(0.95, (total_score - 2.5) / 2.5 * 0.5 + 0.5)
        elif total_score > 0.5:
            regime, conf = "WEAK_BULL", min(0.9, (total_score - 0.5) / 2.0 * 0.4 + 0.5)
        elif total_score > -0.5:
            regime, conf = "RANGING", 0.6 - abs(total_score) * 0.2
        elif total_score > -2.5:
            regime, conf = "WEAK_BEAR", min(0.9, (-total_score - 0.5) / 2.0 * 0.4 + 0.5)
        else:
            regime, conf = "STRONG_BEAR", min(0.95, (-total_score - 2.5) / 2.5 * 0.5 + 0.5)

        # ── Short-term Sharpe early-warning override ──
        # Detects rapid regime shifts before 60-day window catches up.
        # 用统一 helper, 与生产 detect_regime 保持一致(避免两处实现漂移)。
        regime, conf = _short_sharpe_override(close[max(0, i - 60):i], regime, conf)

        current_date = df["date"].iloc[i - 1] if "date" in df.columns else None
        results.append({
            "date": current_date, "regime": regime,
            "confidence": round(conf, 3), "score": round(total_score, 2),
        })

    return pd.DataFrame(results)


def get_regime_advice(regime: str) -> dict:
    """Get trading advice based on current regime.

    Args:
        regime: One of the 5 regime strings.

    Returns:
        {
            "position_advice": str,      # Position recommendation
            "max_position_pct": float,   # Max position as % of portfolio
            "strategy_focus": str,       # What strategies work best
            "risk_level": str,           # low/medium/high
            "description": str,          # Chinese description
        }
    """
    advice_map = {
        "STRONG_BULL": {
            "position_advice": "积极做多，满仓操作",
            "max_position_pct": 1.0,
            "strategy_focus": "趋势跟踪、动量策略",
            "risk_level": "low",
            "description": "市场处于强势上涨阶段，各项指标共振向上，适合积极操作。建议关注领涨板块龙头股。",
        },
        "WEAK_BULL": {
            "position_advice": "偏多操作，仓位控制在70-80%",
            "max_position_pct": 0.8,
            "strategy_focus": "趋势跟踪、价值发现",
            "risk_level": "medium-low",
            "description": "市场处于温和上涨阶段，趋势向好但强度不足。建议精选个股，适度参与。",
        },
        "RANGING": {
            "position_advice": "中性偏谨慎，仓位控制在30-50%",
            "max_position_pct": 0.5,
            "strategy_focus": "均值回归、网格交易",
            "risk_level": "medium",
            "description": "市场处于震荡整理阶段，缺乏明确方向。建议高抛低吸，快进快出。",
        },
        "WEAK_BEAR": {
            "position_advice": "偏防御，仓位控制在20-30%",
            "max_position_pct": 0.3,
            "strategy_focus": "价值防御、高股息策略",
            "risk_level": "medium-high",
            "description": "市场处于弱势下跌阶段，风险偏好下降。建议减仓避险，关注防御性板块。",
        },
        "STRONG_BEAR": {
            "position_advice": "全面防御，仓位控制在10%以下或空仓",
            "max_position_pct": 0.1,
            "strategy_focus": "现金为王、做空/对冲（如有工具）",
            "risk_level": "high",
            "description": "市场处于恐慌下跌阶段，系统性风险较高。建议空仓观望，耐心等待底部信号。",
        },
    }
    return advice_map.get(regime, advice_map["RANGING"])


# ── 当前市场 regime(日级缓存, 基于上证指数日线) ──
_cur_regime_cache: dict = {"date": None, "regime": None}
_cur_regime_lock = threading.Lock()


def get_current_regime() -> str:
    """返回当前市场 regime(基于上证指数日线 detect_regime, 日级缓存)。

    用于「涨停次日不追」的超级牛市除外: STRONG_BULL 时解除该过滤。
    失败/数据不足返回 "RANGING"(不豁免, 过滤仍生效, 落在安全侧)。
    """
    today = date.today().isoformat()
    with _cur_regime_lock:
        if _cur_regime_cache["date"] == today and _cur_regime_cache["regime"] is not None:
            return _cur_regime_cache["regime"]

        regime = "RANGING"
        try:
            from src.data.storage.repositories import IndexRepo
            with IndexRepo() as repo:
                # 250 个日历日 ≈ ~167 交易日, 确保 MA120 有足够样本(120 交易日≈180 日历日)。
                # 此前 120 日历日 ≈ 82 交易日, MA120 永不满足, 静默跳过其 ±0.3 分量。
                daily = repo.get_daily("000001", date.today() - timedelta(days=250), date.today())
            if daily:
                df = pd.DataFrame([{
                    "date": d.date, "close": d.close,
                    "volume": d.volume or 0, "change_pct": d.change_pct or 0,
                } for d in daily])
                if len(df) >= 20:
                    # 当日涨跌家数 (up_down_ratio) 作为正交宽度项传入, 堵「指数失真」:
                    # 权重股护盘日指数微跌但 81% 个股跌时, daily_breadth 会翻负分把
                    # regime 拉向 bear 侧, 而不是像旧版只报 WEAK_BULL (09-10 漏判根因)。
                    daily_breadth = None
                    try:
                        from src.analysis.market_breadth import compute_daily_breadth
                        _b = compute_daily_breadth()
                        if _b:
                            daily_breadth = _b["up_down_ratio"]
                    except Exception:
                        pass
                    regime = detect_regime(
                        df, market_breadth=compute_market_breadth(),
                        daily_breadth=daily_breadth)["regime"]
        except Exception:
            regime = "RANGING"

        _cur_regime_cache["date"] = today
        _cur_regime_cache["regime"] = regime
        return regime
