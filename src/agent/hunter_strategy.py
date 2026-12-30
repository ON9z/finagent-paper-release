"""Hunter (猎豹) Strategy — 3-layer filter + aggressive/defensive auto-switch.

Layer 1: Activity Pool — 6000+ stocks → volume>2000万, turnover>1%, non-ST
         → activity_score = vol_ratio × speed × volatility → Top60
Layer 2: Momentum/Oversold — minute-bar based real-time detection
         Momentum: 5min speed>0.5%, vol_ratio>1.2, RSI<70
         Oversold: 5min drop>2%, vol_ratio>1.5, RSI<30
         ETF: speed>0.2%, vol_ratio>1.0
Layer 3: Time Window — aggressive=all_day, defensive=09:30-10:00+14:30-15:00

Aggressive mode activates when:
  - Market breadth > 50%
  - Average change > 0%
  - Hunter trailing 5-day P&L > 0%
  - No panic/safe mode
"""

import sqlite3, time as time_module
from datetime import date, datetime, time, timedelta
from typing import Optional

from src.utils.logging_config import get_logger
from src.utils.st_filter import SQL_NOT_ST_NAME   # ⭐ 总账 #201：ST 判定单一事实源

logger = get_logger(__name__)

# ============================================================================
# Parameter Sets
# ============================================================================

DEFENSIVE_PARAMS = {
    "min_confidence": 0.60,
    "single_position_pct": 0.05,   # 5%
    "max_positions": 5,
    "stop_loss_pct": -0.03,
    "take_profit_pct": 0.08,
    "time_stop_days": 7,
    # Time windows
    "morning_window": (time(9, 30), time(10, 0)),
    "afternoon_window": (time(14, 30), time(15, 0)),
    # Signal thresholds
    "momentum_speed": 0.005,    # 0.5% in 5min
    "momentum_vol_ratio": 1.2,
    "momentum_rsi_max": 70,
    "oversold_drop": 0.02,      # 2% in 5min
    "oversold_vol_ratio": 1.5,
    "oversold_rsi_min": 30,
    # Activity pool
    "min_amount": 20_000_000,   # 2000万
    "min_turnover": 0.01,       # 1%
    "pool_size": 60,
}

AGGRESSIVE_PARAMS = {
    "min_confidence": 0.50,
    "single_position_pct": 0.08,   # 8%
    "max_positions": 8,
    "stop_loss_pct": -0.03,
    "take_profit_pct": 0.05,       # faster turnover
    "time_stop_days": 5,
    # Time windows — all day
    "morning_window": (time(9, 30), time(11, 30)),
    "afternoon_window": (time(13, 0), time(15, 0)),
    # Signal thresholds — relaxed
    "momentum_speed": 0.003,    # 0.3%
    "momentum_vol_ratio": 1.0,
    "momentum_rsi_max": 75,
    "oversold_drop": 0.015,     # 1.5%
    "oversold_vol_ratio": 1.2,
    "oversold_rsi_min": 35,
    # Activity pool
    "min_amount": 10_000_000,   # 1000万
    "min_turnover": 0.005,      # 0.5%
    "pool_size": 80,
}


class HunterStrategy:
    """3-layer filter strategy for Hunter account with auto mode switching."""

    # ⚠ record-only: 进攻模式(aggressive)尚未回测, 先只记录「是否满足切换条件」,
    # 不真正 _set_aggressive()。回测通过后把此开关翻成 False 即可正式生效。
    # 依据: 用户反思「仓位过小」的根因正是猎豹被永久锁死防守; 但放松风控(min_conf
    # 0.60→0.50、单仓 5%→8%、上限 5→8 只)违反「均回测驱动」, 故先观测不生效。
    RECORD_ONLY_AGGRESSIVE = True

    def __init__(self):
        self._params = dict(DEFENSIVE_PARAMS)
        self._mode = "defensive"
        self._last_mode_check: Optional[date] = None
        self._activity_cache: list[str] = []
        self._cache_tick = -1
        # 观测态: 记录最近一次 assess 的宽度/均值/是否满足进攻条件(供 dashboard 与回测)
        self._would_be_aggressive = False
        self._last_assess = {"breadth": None, "avg_chg": None, "pnl_ok": None,
                             "aggressive_eligible": False, "source": None, "reason": ""}

    # ========================================================================
    # Mode Switching
    # ========================================================================

    def assess_mode(self, quotes_df=None, force: bool = False) -> str:
        """Determine aggressive vs defensive based on market conditions.

        Aggressive requires ALL of:
          1. Market breadth > 50% (advances / total)
          2. Average change > 0%
          3. Hunter 5-day P&L > 0%
          4. No panic/safe mode
        Otherwise: defensive.

        2026-08-28 接线: 原实现调用点不传 quotes_df → breadth/avg 恒 False →
        _set_aggressive 是死代码(猎豹被永久锁死防守)。现加 DB 兜底(上一交易日
        stock_daily 广度快照), 至少让「是否满足进攻条件」被真实评估并被记录。
        但 RECORD_ONLY_AGGRESSIVE=True 时满足条件也**不切换**, 只落观测态,
        等回测通过再放开。
        """
        today = date.today()
        if not force and self._last_mode_check == today:
            return self._mode

        self._last_mode_check = today

        # Check panic/safe mode first
        try:
            from src.utils.global_state import global_state
            if global_state.safe_mode or global_state.panic_mode:
                self._set_defensive("safe/panic mode active")
                return self._mode
        except Exception:
            pass

        # Check breadth + average change: 优先实时 quotes, 无则回退 DB 快照(滞后代理)
        breadth_ok = False
        avg_ok = False
        breadth = None
        avg_chg = None
        source = None
        if quotes_df is not None and len(quotes_df) > 0:
            changes = quotes_df["change_pct"].values
            advances = sum(1 for c in changes if c > 0)
            total = len(changes)
            breadth = advances / total if total > 0 else 0
            avg_chg = float(changes.mean()) if len(changes) > 0 else 0
            breadth_ok = breadth > 0.50
            avg_ok = avg_chg > 0
            source = "live_quotes"
        else:
            breadth, avg_chg, has = self._check_market_breadth_db()
            if has:
                breadth_ok = breadth > 0.50
                avg_ok = avg_chg > 0
                source = "db_snapshot"

        # Check Hunter 5-day performance
        pnl_ok = self._check_5day_pnl()

        self._would_be_aggressive = bool(breadth_ok and avg_ok and pnl_ok)
        self._last_assess = {
            "breadth": breadth, "avg_chg": avg_chg, "pnl_ok": pnl_ok,
            "aggressive_eligible": self._would_be_aggressive,
            "source": source,
        }

        if breadth_ok and avg_ok and pnl_ok:
            if self.RECORD_ONLY_AGGRESSIVE:
                # 满足进攻条件, 但 record-only: 不切换, 只记录(供回测/观测)
                self._mode = "defensive"  # 保持防守
                self._params = dict(DEFENSIVE_PARAMS)
                self._last_assess["reason"] = "aggressive_eligible_but_record_only"
                logger.info(
                    "Hunter 进攻条件满足(breadth=%.0f%% avg=%+.2f%% 5d_pnl>0, %s), "
                    "但 RECORD_ONLY 未开启进攻模式(保持 defensive)。回测通过后翻 "
                    "RECORD_ONLY_AGGRESSIVE=False 生效。",
                    (breadth or 0) * 100, avg_chg or 0, source)
            else:
                self._set_aggressive()
        else:
            reasons = []
            if not breadth_ok:
                reasons.append(f"breadth={breadth:.0%}" if breadth is not None else "no_quotes")
            if not avg_ok:
                reasons.append(f"avg={avg_chg:+.2%}" if avg_chg is not None else "no_quotes")
            if not pnl_ok: reasons.append("5d_pnl<=0")
            self._set_defensive(", ".join(reasons))

        return self._mode

    def _check_market_breadth_db(self):
        """从 stock_daily 最新交易日算市场广度(上涨占比)与平均涨跌幅。

        stock_daily 是日线(收盘落库), 盘中这里拿到的是**上一交易日**广度, 属滞后
        代理, 只用于 record-only 观测; 正式开启进攻模式应传实时 quotes_df。
        返回 (breadth, avg_chg, has_data)。
        """
        try:
            conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            rows = conn.execute(
                "SELECT change_pct FROM stock_daily "
                "WHERE date=(SELECT MAX(date) FROM stock_daily WHERE close>0) "
                "AND close>0 AND change_pct IS NOT NULL").fetchall()
            conn.close()
            changes = [float(r[0]) for r in rows if r[0] is not None]
            if not changes:
                return 0.0, 0.0, False
            breadth = sum(1 for c in changes if c > 0) / len(changes)
            avg_chg = (sum(changes) / len(changes)) / 100.0  # change_pct 存百分数值
            return breadth, avg_chg, True
        except Exception:
            return 0.0, 0.0, False

    def _check_5day_pnl(self) -> bool:
        """Check if Hunter has positive trailing 5-day P&L."""
        try:
            conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            pf = conn.execute(
                "SELECT id, initial_capital FROM sim_portfolios WHERE name='main_paper'"
            ).fetchone()
            if not pf:
                conn.close(); return False
            pid, initial = pf
            # Get latest snapshot value
            snap = conn.execute(
                "SELECT total_value, date FROM sim_daily_snapshots "
                "WHERE portfolio_id=? ORDER BY date DESC LIMIT 1", (pid,)
            ).fetchone()
            if not snap:
                # Fall back to current portfolio value
                pf_row = conn.execute(
                    "SELECT cash FROM sim_portfolios WHERE id=?", (pid,)
                ).fetchone()
                cash = pf_row[0] if pf_row else initial
                pos_val = conn.execute(
                    "SELECT COALESCE(SUM(market_value),0) FROM sim_positions "
                    "WHERE portfolio_id=? AND total_qty>0", (pid,)
                ).fetchone()[0]
                current = cash + pos_val
            else:
                current = snap[0]
            conn.close()
            return current > initial
        except Exception:
            return True  # Default allow if can't check

    def _set_aggressive(self):
        if self._mode != "aggressive":
            self._params = dict(AGGRESSIVE_PARAMS)
            self._mode = "aggressive"
            logger.info("Hunter mode: AGGRESSIVE (置信度≥%.0f%%, 仓位≤%d%%, 窗口全天)",
                        self._params["min_confidence"]*100, self._params["max_positions"])

    def _set_defensive(self, reason: str = ""):
        if self._mode != "defensive":
            self._params = dict(DEFENSIVE_PARAMS)
            self._mode = "defensive"
            logger.info("Hunter mode: DEFENSIVE — %s", reason)

    # ========================================================================
    # Layer 1: Activity Pool
    # ========================================================================

    def build_activity_pool(self, tick: int = 0) -> list[str]:
        """Filter 6000+ stocks → Top60 by activity score.

        Activity score = normalized(vol_ratio) × 0.4
                       + normalized(speed)    × 0.3
                       + normalized(volatility) × 0.3
        """
        if tick == self._cache_tick and self._activity_cache:
            return self._activity_cache
        self._cache_tick = tick

        p = self._params
        try:
            conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            # Get latest date with data
            latest = conn.execute(
                "SELECT MAX(date) FROM stock_daily WHERE close>0"
            ).fetchone()[0]
            if not latest:
                conn.close(); return []

            # Filter: amount>min, turnover>1%, non-ST, non-BJ
            rows = conn.execute(
                "SELECT sd.code, sd.amount, sd.turnover, sd.change_pct "
                "FROM stock_daily sd "
                "JOIN stocks s ON s.code=sd.code "
                "WHERE sd.date=? AND sd.close>0 "
                "AND sd.amount>? AND sd.turnover>? "
                "AND " + SQL_NOT_ST_NAME + " AND sd.code NOT LIKE '92%' "
                "AND sd.code NOT LIKE '8%' AND sd.code NOT LIKE '4%'",
                (latest, p["min_amount"], p["min_turnover"])
            ).fetchall()
            conn.close()

            if not rows:
                return []

            # Compute activity scores
            amounts = [r[1] for r in rows]
            turnovers = [r[2] or 0 for r in rows]
            changes = [abs(r[3] or 0) for r in rows]

            def _norm(vals):
                vmin, vmax = min(vals), max(vals)
                if vmax == vmin:
                    return [0.5] * len(vals)
                return [(v - vmin) / (vmax - vmin) for v in vals]

            n_amounts = _norm(amounts)    # vol_ratio proxy
            n_turnovers = _norm(turnovers)  # speed proxy
            n_changes = _norm(changes)      # volatility proxy

            scored = []
            for i, r in enumerate(rows):
                score = n_amounts[i] * 0.4 + n_turnovers[i] * 0.3 + n_changes[i] * 0.3
                scored.append((r[0], score))

            scored.sort(key=lambda x: x[1], reverse=True)
            self._activity_cache = [s[0] for s in scored[:p["pool_size"]]]
            return self._activity_cache

        except Exception as e:
            logger.warning("Activity pool build failed: %s", e)
            return self._activity_cache or []

    # ========================================================================
    # Layer 2: Momentum / Oversold Detection
    # ========================================================================

    def detect_signals(self, symbols: list[str]) -> list[dict]:
        """Generate momentum/oversold signals from minute-bar data.

        Returns list of signal dicts with symbol, direction, confidence, reason.
        """
        if not symbols:
            return []

        p = self._params
        signals = []

        try:
            conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            five_min_ago = (datetime.now() - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")

            for sym in symbols:
                rows = conn.execute(
                    "SELECT close, volume FROM minute_bars "
                    "WHERE code=? AND timestamp BETWEEN ? AND ? "
                    "ORDER BY timestamp",
                    (sym, five_min_ago, now_str)
                ).fetchall()

                if len(rows) < 3:
                    continue

                closes = [r[0] for r in rows]
                volumes = [r[1] for r in rows]
                if closes[0] <= 0:
                    continue

                chg_5min = (closes[-1] - closes[0]) / closes[0]
                avg_vol = sum(volumes) / len(volumes) if volumes else 0

                # Get 20-bar average volume for vol_ratio
                hist_vol = conn.execute(
                    "SELECT AVG(volume) FROM ("
                    "SELECT volume FROM minute_bars WHERE code=? "
                    "ORDER BY timestamp DESC LIMIT 20"
                    ")", (sym,)
                ).fetchone()[0] or avg_vol

                vol_ratio = avg_vol / hist_vol if hist_vol > 0 else 1.0

                # RSI approximation from last 14 bars
                rsi = self._fast_rsi(closes)

                is_etf = sym[0] in ("1", "5")

                # --- Momentum BUY ---
                if chg_5min > p["momentum_speed"] and vol_ratio > p["momentum_vol_ratio"] and rsi < p["momentum_rsi_max"]:
                    conf = min(0.85, 0.50 + abs(chg_5min) * 8 + (0.10 if vol_ratio > 2 else 0))
                    conf += 0.05 if is_etf else 0
                    signals.append({
                        "symbol": sym, "direction": "BUY", "confidence": round(conf, 2),
                        "reason": f"动量{chg_5min:+.1%}量比{vol_ratio:.1f}{' ETF' if is_etf else ''}",
                        "source": "momentum", "type": "momentum",
                    })

                # --- Oversold BUY ---
                elif chg_5min < -p["oversold_drop"] and vol_ratio > p["oversold_vol_ratio"] and rsi < p["oversold_rsi_min"]:
                    conf = min(0.80, 0.50 + abs(chg_5min) * 5 + (0.10 if vol_ratio > 2.5 else 0))
                    signals.append({
                        "symbol": sym, "direction": "BUY", "confidence": round(conf, 2),
                        "reason": f"超跌{chg_5min:+.1%}量比{vol_ratio:.1f}RSI{rsi:.0f}",
                        "source": "oversold", "type": "oversold",
                    })

            conn.close()
        except Exception as e:
            logger.debug("Signal detection: %s", e)

        # Sort by confidence desc
        signals.sort(key=lambda s: s["confidence"], reverse=True)
        return signals

    # ========================================================================
    # Layer 3: Time Window
    # ========================================================================

    def is_trading_window(self, now: Optional[time] = None) -> bool:
        """Check if current time is within allowed trading window."""
        t = now or datetime.now().time()
        mw = self._params["morning_window"]
        aw = self._params["afternoon_window"]
        return (mw[0] <= t <= mw[1]) or (aw[0] <= t <= aw[1])

    def next_window_in(self, now: Optional[time] = None) -> float:
        """Seconds until next trading window opens. Returns 0 if already open."""
        t = now or datetime.now().time()
        if self.is_trading_window(t):
            return 0.0
        mw = self._params["morning_window"]
        aw = self._params["afternoon_window"]

        today = datetime.now()
        candidates = []
        if t < mw[0]:
            candidates.append(datetime.combine(today.date(), mw[0]))
        if t < aw[0]:
            candidates.append(datetime.combine(today.date(), aw[0]))
        if not candidates:
            return 86400  # Tomorrow

        next_open = min(candidates)
        return (next_open - datetime.now()).total_seconds()

    # ========================================================================
    # Position Sizing & Risk
    # ========================================================================

    def calculate_position_size(self, total_value: float, price: float,
                                stop_loss_pct: float = None) -> int:
        """Risk-based position sizing: shares = (account × risk%) / |entry - stop|.

        Single position capped at single_position_pct% of total value.
        Board-lot adjusted (multiples of 100).
        """
        p = self._params
        sl = stop_loss_pct or p["stop_loss_pct"]
        max_val = total_value * p["single_position_pct"]

        # Risk-based: loss on this trade = total_value × 1.5%
        risk_amount = total_value * 0.015
        stop_distance = abs(sl)
        risk_shares = int(risk_amount / (price * stop_distance)) if stop_distance > 0 else 0

        # Cap by max position value
        max_shares = int(max_val / price) if price > 0 else 0

        shares = min(risk_shares, max_shares) if risk_shares > 0 else max_shares
        shares = max(100, (shares // 100) * 100)  # Board lot
        return shares

    # ========================================================================
    # Helpers
    # ========================================================================

    @staticmethod
    def _fast_rsi(closes: list[float], period: int = 14) -> float:
        """Quick RSI approximation."""
        if len(closes) < period + 1:
            return 50.0
        gains = 0.0; losses = 0.0
        for i in range(-period, 0):
            diff = closes[i+1] - closes[i] if i + 1 < 0 else 0
            if diff > 0: gains += diff
            else: losses += abs(diff)
        avg_gain = gains / period
        avg_loss = losses / period
        if avg_loss == 0:
            return 100.0
        rs = avg_gain / avg_loss
        return 100.0 - (100.0 / (1.0 + rs))

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def params(self) -> dict:
        return dict(self._params)
