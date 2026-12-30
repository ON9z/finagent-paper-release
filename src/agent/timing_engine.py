"""Dual-Account Dynamic Trading Timing Engine.

Differentiated execution logic for 5万 Explorer vs 50万 Validator:

Explorer (猎豹): instant, market orders, chase momentum, 1-day cooldown
Validator (鳄鱼): delayed, limit orders, confirm trend, 3-day cooldown

+ Liquidity-aware: thin books → validator delays/splits orders
+ Cooldown modes: loss-streak, target-completion, monthly rhythm
"""

from datetime import date, datetime, time, timedelta
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# ── Account profiles ──────────────────────────────────────────────────────────

PROFILES = {
    "main_paper": {
        "name": "探索者",
        "capital": 50_000,
        "style": "猎豹",
        "entry_delay_minutes": 0,        # Instant
        "entry_order_type": "MARKET",
        "add_trigger_pct": 0.03,          # +3% → add
        "add_pct": 0.30,                  # Add 30% of position
        "add_timing": "intraday",         # Chase intraday wave 2
        "stop_loss_delay_seconds": 0,     # Instant market sell
        "take_profit_delay": "instant",   # Sell immediately
        "dead_money_time": "close",       # Clear at closing auction
        "panic_sell_delay_minutes": 1,    # 1 min
        "full_position_cooldown": 1,      # 1 day
        "loss_streak_cooldown": 1,        # 1 day
        "target_complete_mode": "semi_vacation",  # 20% cap for rest of month
        "position_recovery_pct": 0.5,     # Resume at 50% after cooldown
        "liquidity_sensitive": False,     # Ignore liquidity (small capital)
        "time_window": "all_day",         # Trade anytime including opening
    },
    "portfolio_2": {
        "name": "验证者",
        "capital": 500_000,
        "style": "鳄鱼",
        "entry_delay_minutes": 15,        # Wait 15 min for confirmation
        "entry_order_type": "LIMIT",      # Limit order at bid-1
        "add_trigger_pct": 0.05,          # +5% → add
        "add_pct": 0.20,                  # Add 20%
        "add_timing": "close_confirm",    # Only after daily close confirms
        "stop_loss_delay_seconds": 60,    # Observe 1 min for false breakout
        "take_profit_delay": "limit_higher",  # List 1 tick higher
        "dead_money_time": "tail_3min",   # Last 3 min of session
        "panic_sell_delay_minutes": 5,    # 5 min buffer
        "full_position_cooldown": 3,      # 3 days
        "loss_streak_cooldown": 3,        # 3 days
        "target_complete_mode": "dividend_lock",  # Lock profits, rest→逆回购
        "position_recovery_pct": 0.6,     # Resume at 60%
        "liquidity_sensitive": True,      # Check order book depth
        "time_window": "core_hours",      # 10:00-14:30 only
    },
}


class TimingEngine:
    """Unified dual-account timing decision engine."""

    def __init__(self):
        self._cooldowns: dict[str, dict] = {}  # account -> {until, reason}
        self._consecutive_losses: dict[str, int] = {"main_paper": 0, "portfolio_2": 0}
        self._target_achieved: dict[str, bool] = {"main_paper": False, "portfolio_2": False}

    def get_profile(self, account: str) -> dict:
        return PROFILES.get(account, PROFILES["portfolio_2"])

    # ================================================================
    # 1. Entry Timing
    # ================================================================

    def can_enter(self, account: str, signal: dict, current_time: time = None) -> dict:
        """Determine if and how to enter a position."""
        p = self.get_profile(account)
        now = current_time or datetime.now().time()

        # Cooldown check
        cd = self._cooldowns.get(account, {})
        if cd.get("until") and date.today() <= cd["until"]:
            return {"allowed": False,
                    "reason": f"冷却中至{cd['until']} ({cd.get('reason','?')})"}

        # Time window check
        if p["time_window"] == "core_hours":
            if not (time(10, 0) <= now <= time(14, 30)):
                return {"allowed": False,
                        "reason": "验证者仅盘中交易(10:00-14:30), 避开开盘收盘情绪时段"}

        # Target-completion mode: explorer semi-vacation
        if self._target_achieved.get(account) and account == "main_paper":
            return {"allowed": True, "max_position_pct": 0.20,
                    "reason": "月度目标已达成 → 半休假模式, 仅20%仓位"}

        # Target-completion: validator dividend lock
        if self._target_achieved.get(account) and account == "portfolio_2":
            return {"allowed": False,
                    "reason": "月度目标已达成 → 红利锁定, 超额利润转逆回购"}

        return {
            "allowed": True,
            "order_type": p["entry_order_type"],
            "delay_minutes": p["entry_delay_minutes"],
            "reason": "正常入场" if p["entry_delay_minutes"] == 0
                      else f"延迟{p['entry_delay_minutes']}分钟确认非流动性陷阱",
        }

    # ================================================================
    # 2. Add Position Timing
    # ================================================================

    def can_add(self, account: str, current_pnl_pct: float,
                current_time: time = None) -> dict:
        """Determine add-position timing and size."""
        p = self.get_profile(account)
        now = current_time or datetime.now().time()

        if current_pnl_pct < p["add_trigger_pct"]:
            return {"allowed": False,
                    "reason": f"浮盈{current_pnl_pct:.1%}<触发阈值{p['add_trigger_pct']:.0%}"}

        if p["add_timing"] == "close_confirm":
            if now < time(14, 50):
                return {"allowed": False,
                        "reason": "验证者加仓需等尾盘(14:50+)确认收盘站稳"}
            return {"allowed": True, "add_pct": p["add_pct"],
                    "reason": "尾盘确认→稳健加仓"}

        # Explorer: intraday chase
        return {"allowed": True, "add_pct": p["add_pct"],
                "reason": f"浮盈{current_pnl_pct:.1%}>3%→正金字塔加仓"}

    # ================================================================
    # 3. Exit Timing (Stop-Loss / Take-Profit / Dead-Money / Panic)
    # ================================================================

    def exit_strategy(self, account: str, exit_type: str,
                       position: dict = None) -> dict:
        """Generate exit execution plan based on account profile.

        exit_type: 'stop_loss' | 'take_profit' | 'dead_money' | 'panic'
        """
        p = self.get_profile(account)

        strategies = {
            "stop_loss": {
                "main_paper": {"action": "市价卖出", "delay": 0,
                               "reason": "触发即离场, 无缓冲"},
                "portfolio_2": {"action": "观察60秒", "delay": 60,
                                "reason": "过滤毛刺→持续低于止损则市价卖"},
            },
            "take_profit": {
                "main_paper": {"action": "瞬间卖出半仓",
                               "reason": "触及即锁利"},
                "portfolio_2": {"action": "挂高1档限价",
                                "reason": "多赚1-2档滑点利润, 5分钟不成交改市价"},
            },
            "dead_money": {
                "main_paper": {"action": "收盘集合竞价清仓",
                               "reason": "避免盘中影响结算价"},
                "portfolio_2": {"action": "尾盘最后3分钟卖出",
                                "reason": "不参与盘中波动"},
            },
            "panic": {
                "main_paper": {"action": "1分钟内跟随减仓",
                               "reason": "小资金快进快出, 不参与恐慌"},
                "portfolio_2": {"action": "等5分钟反弹无力再减",
                                "reason": "不参与恐慌踩踏, 给市场消化时间"},
            },
        }

        strat = strategies.get(exit_type)
        if strat is None:
            # Default to a safe exit action instead of silent no-op
            return {"exit_type": exit_type, "action": "SELL_SAFE",
                    "reason": f"未知退出类型'{exit_type}'，执行保守卖出"}
        result = dict(strat.get(account, strat.get("main_paper", {})))
        result["exit_type"] = exit_type
        return result

    # ================================================================
    # 4. Cooldown & Rhythm Management
    # ================================================================

    def record_trade_outcome(self, account: str, is_win: bool):
        """Track consecutive losses for cooldown triggering."""
        if is_win:
            self._consecutive_losses[account] = 0
        else:
            self._consecutive_losses[account] += 1

        p = self.get_profile(account)
        losses = self._consecutive_losses[account]

        if losses >= 3:
            days = p["loss_streak_cooldown"]
            until = date.today() + timedelta(days=days)
            self._cooldowns[account] = {
                "until": until,
                "reason": f"{losses}连败→强制冷却{days}天",
            }
            if account == "portfolio_2":
                self._cooldowns[account]["position_multiplier"] = 0.6
            elif account == "main_paper":
                self._cooldowns[account]["position_multiplier"] = 0.5  # Half position after cooldown

    def check_full_position(self, account: str, position_pct: float) -> dict:
        """Full-position rhythm: explorer→cool 1d, validator→cool 3d."""
        p = self.get_profile(account)
        if position_pct < 0.80:
            return {"triggered": False}

        until = date.today() + timedelta(days=p["full_position_cooldown"])
        self._cooldowns[account] = {
            "until": until,
            "reason": f"满仓触发冷却: 次交易日减至60%以下",
        }

        next_action = ("次交易日高开减仓至60%" if account == "main_paper"
                      else "连续3日禁止开新仓")
        return {"triggered": True, "cooldown_days": p["full_position_cooldown"],
                "next_action": next_action}

    def set_target_achieved(self, account: str):
        """Mark monthly target as achieved → enter protection mode."""
        self._target_achieved[account] = True
        p = self.get_profile(account)
        mode = p["target_complete_mode"]
        logger.info("%s monthly target achieved → %s mode", account, mode)

    def get_cooldown_status(self, account: str) -> dict:
        cd = self._cooldowns.get(account, {})
        return {
            "in_cooldown": cd.get("until") and date.today() <= cd["until"],
            "until": str(cd.get("until", "")),
            "reason": cd.get("reason", ""),
            "consecutive_losses": self._consecutive_losses.get(account, 0),
            "position_multiplier": cd.get("position_multiplier", 1.0),
            "target_achieved": self._target_achieved.get(account, False),
        }

    # ================================================================
    # 5. Liquidity-Aware Dynamic Timing
    # ================================================================

    def liquidity_check(self, symbol: str, minute_db_path: str = None) -> dict:
        """Check order book depth from minute data. Thin book→validator delays.

        Uses volume-per-minute as liquidity proxy."""
        result = {"liquidity": "normal", "action": "正常交易"}

        if not minute_db_path:
            return result

        try:
            import sqlite3
            conn = sqlite3.connect(minute_db_path)
            today_str = str(date.today())
            cur = conn.execute(
                "SELECT AVG(volume), COUNT(*) FROM minute_bars "
                "WHERE code = ? AND timestamp LIKE ?",
                (symbol, today_str + "%"),
            )
            avg_vol, bar_count = cur.fetchone()
            conn.close()

            if bar_count < 5 or avg_vol is None or avg_vol == 0:
                return result

            # Liquidity classification
            if avg_vol < 5000:  # Very thin
                result["liquidity"] = "thin"
                result["validator_action"] = "延迟入场或拆单(10笔×30s间隔)"
                result["explorer_action"] = "正常入场(资金量小无影响)"
            elif avg_vol < 20000:  # Moderate
                result["liquidity"] = "moderate"
                result["validator_action"] = "限价挂单, 不追市价"
                result["explorer_action"] = "正常入场"
            else:
                result["liquidity"] = "deep"
                result["action"] = "充足流动性, 正常交易"

        except Exception:
            pass

        return result

    # ================================================================
    # 6. Complete Decision Pipeline
    # ================================================================

    def evaluate(self, account: str, signal: dict,
                  current_time: time = None,
                  minute_db: str = None) -> dict:
        """Full timing evaluation for a trading signal."""
        now = current_time or datetime.now().time()
        p = self.get_profile(account)
        symbol = signal.get("symbol", "")

        # 1. Entry permission
        entry = self.can_enter(account, signal, now)
        if not entry["allowed"]:
            return {"approved": False, "stage": "entry_check", "reason": entry["reason"]}

        # 2. Liquidity check (validator only)
        liquidity = {}
        if p["liquidity_sensitive"] and minute_db:
            liquidity = self.liquidity_check(symbol, minute_db)
            if liquidity.get("liquidity") == "thin":
                entry["delay_minutes"] = max(entry.get("delay_minutes", 0), 10)

        # 3. Cooldown status
        cooldown = self.get_cooldown_status(account)

        return {
            "approved": True,
            "account": account,
            "style": p["style"],
            "max_position_pct": entry.get("max_position_pct", p.get("max_position_pct", 0.25)),
            "entry": entry,
            "liquidity": liquidity,
            "cooldown": cooldown,
            "execution_plan": {
                "entry_order": p["entry_order_type"],
                "delay_minutes": entry.get("delay_minutes", 0),
                "add_trigger": f"浮盈>{p['add_trigger_pct']:.0%}",
                "stop_loss_style": "instant" if p["stop_loss_delay_seconds"] == 0 else "verified",
                "take_profit_style": p["take_profit_delay"],
                "position_multiplier": cooldown.get("position_multiplier", 1.0),
            },
        }
