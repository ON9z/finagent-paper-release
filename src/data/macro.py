"""Macro economic indicators — PMI, CPI, M2, Social Financing.

Used by Validator (Crocodile) for position sizing and regime confirmation.
Macro score affects: max_position_pct, total_invested_pct, risk_level.

Usage:
    from src.data.macro import MacroMonitor
    mm = MacroMonitor()
    score = mm.get_macro_score()
    # {"score": 0.6, "sentiment": "neutral", "indicators": {...}}
"""

import json, time, threading
from datetime import date, datetime
from typing import Optional

from src.utils.logging_config import get_logger
from src.utils.cache import get_cache

logger = get_logger(__name__)
CACHE_TTL = 86400  # 24h — macro data is monthly


def _overseas_score() -> float:
    """海外宏观 → 0-1 风险偏好分 (美CPI + 美债10Y变动)。

    0.5=中性; 越热(CPI高/收益率急升)→越低(risk-off→A股承压), 反之越高。
    黄金已证伪(牛市regime顺风非结构)不折入。任一数据缺失该项记 0.5, 全缺失返回 0.5(不偏置)。
    """
    try:
        from src.data.overseas_macro import fetch_overseas_macro
        d = fetch_overseas_macro()
    except Exception:
        return 0.5

    # ① 美国CPI同比: 高=鹰派=risk-off
    cpi_comp = 0.5
    if d.get("cpi_yoy") is not None:
        try:
            cpi = float(d["cpi_yoy"])
            if cpi <= 2.0:
                cpi_comp = 0.7
            elif cpi <= 2.5:
                cpi_comp = 0.5
            elif cpi <= 3.0:
                cpi_comp = 0.4
            else:
                cpi_comp = 0.3
            # 加速/减速修正(±0.1)
            if d.get("cpi_prev") is not None:
                prev = float(d["cpi_prev"])
                if cpi > prev + 0.1:
                    cpi_comp = max(0.2, cpi_comp - 0.1)
                elif cpi < prev - 0.1:
                    cpi_comp = min(0.8, cpi_comp + 0.1)
        except (TypeError, ValueError):
            pass

    # ② 美债10Y 单日变动(bp): 急升=risk-off
    yld_comp = 0.5
    if d.get("us10y_chg") is not None:
        try:
            bp = float(d["us10y_chg"])
            if bp > 15:
                yld_comp = 0.3
            elif bp > 5:
                yld_comp = 0.4
            elif bp < -15:
                yld_comp = 0.7
            elif bp < -5:
                yld_comp = 0.6
            else:
                yld_comp = 0.5
        except (TypeError, ValueError):
            pass

    return round((cpi_comp + yld_comp) / 2, 2)


class MacroMonitor:
    """Fetches key macro indicators and computes composite sentiment score."""

    def __init__(self):
        self._cache = get_cache()
        self._lock = threading.Lock()

    def get_macro_score(self, force: bool = False) -> dict:
        """Get composite macro sentiment score 0-1.

        Components (equal weight):
          - PMI: >50 expansion → positive
          - CPI: 1-3% moderate → positive
          - M2 growth: 8-12% → positive
          - Social financing: growing → positive
        """
        cache_key = "macro_score"
        if not force:
            cached = self._cache.get(cache_key)
            if cached:
                return cached

        try:
            import akshare as ak

            # 1. PMI — Manufacturing PMI, latest value
            pmi_score = 0.5
            try:
                df = ak.macro_china_pmi()
                if df is not None and len(df) > 0:
                    latest = df.iloc[-1]
                    pmi = float(latest["制造业-指数"])
                    if pmi > 52:
                        pmi_score = 1.0
                    elif pmi > 50:
                        pmi_score = 0.7
                    elif pmi > 48:
                        pmi_score = 0.4
                    else:
                        pmi_score = 0.1
            except Exception:
                pass

            # 2. CPI — moderate inflation 1-3% is healthy
            cpi_score = 0.5
            try:
                df = ak.macro_china_cpi_monthly()
                if df is not None and len(df) > 0:
                    vals = [float(v) for v in df["今值"].dropna().tail(6)
                            if v is not None and str(v) != "nan"]
                    if vals:
                        latest_cpi = vals[-1]
                        if 1.0 <= latest_cpi <= 3.0:
                            cpi_score = 0.8
                        elif 0 <= latest_cpi < 1.0:
                            cpi_score = 0.5  # borderline deflation
                        elif latest_cpi > 3.0:
                            cpi_score = 0.3  # overheating
                        else:
                            cpi_score = 0.2  # deflation
            except Exception:
                pass

            # 3. M2 growth
            m2_score = 0.5
            try:
                df = ak.macro_china_money_supply()
                if df is not None and len(df) > 0:
                    latest = df.iloc[-1]
                    m2_growth = float(latest["货币和准货币(M2)-同比增长"])
                    if 8 <= m2_growth <= 12:
                        m2_score = 0.8
                    elif m2_growth > 12:
                        m2_score = 0.6  # loose — good for stocks short term
                    elif m2_growth > 6:
                        m2_score = 0.4
                    else:
                        m2_score = 0.2
            except Exception:
                pass

            # 4. Social financing trend
            sf_score = 0.5
            try:
                df = ak.macro_china_shrzgm()
                if df is not None and len(df) > 0:
                    recent = df["社会融资规模增量"].tail(3).values
                    if len(recent) >= 2:
                        trend = recent[-1] - recent[-2]
                        if trend > 0:
                            sf_score = 0.7
                        elif trend > -500:
                            sf_score = 0.5
                        else:
                            sf_score = 0.3
            except Exception:
                pass

            # 5. 海外宏观 (美CPI + 美债10Y) — 补「海外→A股情绪」盲区, 黄金已证伪不折入
            overseas_score = _overseas_score()

            composite = round((pmi_score + cpi_score + m2_score + sf_score + overseas_score) / 5, 2)

            if composite > 0.65:
                sentiment = "bullish"
            elif composite > 0.40:
                sentiment = "neutral"
            else:
                sentiment = "bearish"

            # 双向乘数: 降侧 composite≤0.5 → 0.5+composite ∈[0.5,1.0]; 升侧 → 1.0+0.2*(c-0.5) ∈[1.0,1.10]
            # 升仓保守(封顶+10%), 降仓可狠(熊市降半仓)。
            if composite <= 0.5:
                position_multiplier = 0.5 + composite
            else:
                position_multiplier = 1.0 + 0.2 * (composite - 0.5)
            position_multiplier = round(max(0.5, min(1.10, position_multiplier)), 2)

            result = {
                "score": composite,
                "sentiment": sentiment,
                "indicators": {
                    "pmi": round(pmi_score, 2),
                    "cpi": round(cpi_score, 2),
                    "m2": round(m2_score, 2),
                    "social_financing": round(sf_score, 2),
                    "overseas": round(overseas_score, 2),
                },
                "position_multiplier": position_multiplier,
                "updated": datetime.now().isoformat(),
            }

            self._cache.set(cache_key, result, ttl=CACHE_TTL)
            return result

        except ImportError:
            return {"score": 0.5, "sentiment": "neutral",
                    "reason": "akshare not available", "position_multiplier": 1.0}
        except Exception as e:
            logger.debug("Macro fetch: %s", e)
            cached = self._cache.get(cache_key)
            return cached or {"score": 0.5, "sentiment": "neutral", "position_multiplier": 1.0}


_mm: Optional[MacroMonitor] = None
_mm_lock = threading.Lock()

def get_macro_monitor() -> MacroMonitor:
    global _mm
    if _mm is None:
        with _mm_lock:
            if _mm is None:
                _mm = MacroMonitor()
    return _mm
