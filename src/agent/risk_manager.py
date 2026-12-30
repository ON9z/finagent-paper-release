"""Risk management for paper/real trading.

Enforces position limits, drawdown halts, correlation checks,
and calculates position sizes using Kelly criterion.
"""

from typing import Optional

import numpy as np

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class RiskManager:
    """Portfolio risk manager.

    Usage:
        rm = RiskManager(config)
        allowed, reason = rm.check_trade(signal, portfolio)
        size = rm.calculate_position_size(win_prob, win_loss_ratio)

    ⚠⚠ 2026-10-01 实测：**本类在生产路径上没有调用者。**
        `check_trade` 零生产调用（全仓引用只有上面那段示例与 `tests/test_risk_manager.py`）；
        本类唯一的活入口是 `calculate_position_size`。它的**五条规则在生产侧各有
        另一套在跑的实现**：日内上限 → `FrequencyEngine.should_trade`；ST → `trading_daemon`
        自带的 `check_st_stock`（用库里真 `is_st`）；回撤熔断 / 板块集中度 → `trading_daemon`
        **内联重写**；单票上限 → `hunter_strategy.single_position_pct`。
        ⇒ ⛔ **不要「接线」本类**：那会给同一件事再添一个实现（本仓反复踩的那类缺陷）。
        ⚠ 其中两处字面量副本（回撤/板块阈值）已由 `tests/test_threshold_source_of_truth.py`
        锁住「两侧必须相等」。⚠ 见账本 `U2`（死路径）与 `U18`（阈值三值并存）。
    """

    def __init__(self, config: Optional[dict] = None, account: str = "hunter"):
        """Initialize risk manager with configuration.

        Args:
            config: Risk configuration dict. If it contains a "portfolios" key,
                    account-specific settings are used for hunter/validator accounts.
            account: One of "hunter" (small/5万) or "validator" (large/50万).
                     Determines which portfolio risk profile to apply.
        """
        cfg = config or {}
        # Try account-specific config first, fall back to generic risk config
        portfolio_cfg = cfg.get("portfolios", {}).get(account, {})
        risk_cfg = cfg.get("risk", cfg)
        self.max_position_pct = portfolio_cfg.get("single_position_pct") or risk_cfg.get("max_position_pct", 0.20)
        self.max_sector_pct = risk_cfg.get("max_sector_pct", 0.40)
        self.max_drawdown_halt = risk_cfg.get("max_drawdown_halt", 0.15)
        self.max_trades_per_day = portfolio_cfg.get("max_trades_per_day") or risk_cfg.get("max_trades_per_day", 10)
        self.kelly_fraction = risk_cfg.get("kelly_fraction", 0.5)
        self.stop_loss_pct = portfolio_cfg.get("stop_loss") or risk_cfg.get("stop_loss_pct", 0.05)
        self.take_profit_pct = portfolio_cfg.get("take_profit") or risk_cfg.get("take_profit_pct", 0.15)
        self.exclude_st = risk_cfg.get("exclude_st", True)
        self._trade_count_today = 0
        self._peak_value = None  # Track peak portfolio value for drawdown calc
        # Store raw config for hierarchy resolution.
        # If called from orchestrator with only the simulation sub-dict,
        # try to get the full config from the global config loader.
        self._raw_cfg = cfg
        if "strategies" not in self._raw_cfg and "system" not in self._raw_cfg:
            try:
                from src.utils.config_loader import get_config
                full = get_config()
                # Merge strategy configs into _raw_cfg for resolve_stop_loss
                if hasattr(full, '_config'):
                    self._raw_cfg = dict(full._config)
            except Exception:
                pass  # Keep original cfg if full config unavailable

    def resolve_stop_loss(self, strategy_name: str = None) -> float:
        """Resolve stop-loss % respecting hierarchy: strategy > risk_profile > global.

        Args:
            strategy_name: Optional strategy name (momentum/mean_reversion/etc).
        Returns:
            Stop-loss percentage as a decimal (e.g., 0.05 = 5%).
        """
        # 1. Strategy-level (highest priority)
        if strategy_name:
            try:
                strat_cfg = self._raw_cfg.get("strategies", {}).get(strategy_name, {})
                sl = strat_cfg.get("stop_loss")
                if sl is not None:
                    return float(sl)
            except Exception:
                pass
        # 2. Risk profile (config/risk/<profile>.yaml — ⚠ 2026-10-05 起生产无此文件，见账本 U2)
        risk = self._raw_cfg.get("risk", {})
        hard_stop = risk.get("stop_loss", {}).get("hard_stop_pct") if isinstance(risk.get("stop_loss"), dict) else None
        if hard_stop is not None:
            return float(hard_stop)
        # 3. Global default (default.yaml simulation.risk.stop_loss_pct)
        return self.stop_loss_pct

    def resolve_take_profit(self, strategy_name: str = None) -> float:
        """Resolve take-profit % respecting hierarchy: strategy > risk_profile > global.

        Args:
            strategy_name: Optional strategy name.
        Returns:
            Take-profit percentage as a decimal (e.g., 0.15 = 15%).
        """
        # 1. Strategy-level
        if strategy_name:
            try:
                strat_cfg = self._raw_cfg.get("strategies", {}).get(strategy_name, {})
                tp = strat_cfg.get("take_profit")
                if tp is not None:
                    return float(tp)
            except Exception:
                pass
        # 2. Risk profile
        risk = self._raw_cfg.get("risk", {})
        tp_cfg = risk.get("take_profit", {})
        target = tp_cfg.get("target_pct") if isinstance(tp_cfg, dict) else None
        if target is not None:
            return float(target)
        # 3. Global default
        return self.take_profit_pct

    def reset_daily(self):
        """Reset daily trade counter."""
        self._trade_count_today = 0

    def update_peak(self, current_value: float):
        """Update peak portfolio value for drawdown tracking."""
        if self._peak_value is None or current_value > self._peak_value:
            self._peak_value = current_value

    def get_drawdown(self, current_value: float) -> float:
        """Calculate peak-to-trough drawdown.

        Returns drawdown as a positive fraction (e.g. 0.15 = 15% drawdown).
        """
        if self._peak_value is None or self._peak_value <= 0:
            return 0.0
        return max(0.0, (self._peak_value - current_value) / self._peak_value)

    def check_trade(
        self,
        signal: dict,
        portfolio,
        positions: Optional[list] = None,
    ) -> tuple[bool, str]:
        """Check if a trade signal passes all risk rules.

        Args:
            signal: Trade signal dict with keys:
                symbol, direction, quantity, price, sector, is_st
            portfolio: Portfolio object with total_value, cash, positions.
            positions: Current positions list.

        Returns:
            (allowed: bool, reason: str)
        """
        # 1. Daily trade limit
        if self._trade_count_today >= self.max_trades_per_day:
            return False, f"Daily trade limit reached ({self.max_trades_per_day})"

        # 2. ST stock check
        if self.exclude_st and signal.get("is_st", 0) > 0:
            return False, "ST stocks excluded"

        # 3. Drawdown halt — use peak-to-trough, not cumulative return
        portfolio_value = getattr(portfolio, 'total_value', 0)
        if portfolio_value > 0:
            self.update_peak(portfolio_value)
            dd = self.get_drawdown(portfolio_value)
            if dd > self.max_drawdown_halt:
                return False, f"Drawdown halt: {dd:.1%} > {self.max_drawdown_halt:.1%}"

        # 4. Position size check (for BUY)
        if signal.get("direction") == "BUY":
            trade_value = signal.get("price", 0) * signal.get("quantity", 0)
            new_position_pct = trade_value / max(portfolio_value, 1)

            # Check if existing position
            existing = None
            symbol = signal.get("symbol", "")
            if positions:
                for p in positions:
                    if hasattr(p, 'symbol') and p.symbol == symbol:
                        existing = p
                        break

            current_position_pct = 0
            if existing and hasattr(existing, 'market_value'):
                current_position_pct = existing.market_value / portfolio_value

            total_pct = current_position_pct + new_position_pct

            if total_pct > self.max_position_pct:
                return False, (
                    f"Position limit: {total_pct:.1%} > {self.max_position_pct:.1%}"
                )

        # 5. Sector concentration
        if (signal.get("direction") == "BUY" and
                signal.get("sector") and positions):
            sector_value = 0
            portfolio_value = getattr(portfolio, 'total_value', 1)
            for p in positions:
                if (hasattr(p, 'sector') and
                        p.sector == signal["sector"] and
                        hasattr(p, 'market_value')):
                    sector_value += p.market_value

            sector_pct = sector_value / portfolio_value
            if sector_pct > self.max_sector_pct:
                return False, (
                    f"Sector limit: {sector_pct:.1%} > {self.max_sector_pct:.1%}"
                )

        self._trade_count_today += 1
        return True, "OK"

    def calculate_position_size(
        self,
        win_probability: float,
        win_loss_ratio: float,
        portfolio_value: float,
        max_bet_pct: float = 0.05,
    ) -> float:
        """Calculate optimal position size using fractional Kelly criterion.

        Kelly formula: f* = (p * b - q) / b
        where p = win probability, q = 1-p, b = win/loss ratio

        Args:
            win_probability: Estimated probability of winning (0-1).
            win_loss_ratio: Ratio of avg win to avg loss.
            portfolio_value: Total portfolio value.
            max_bet_pct: Maximum bet as fraction of portfolio.

        Returns:
            Position size in CNY.
        """
        p = max(0.05, min(0.95, win_probability))
        q = 1 - p
        b = max(0.1, win_loss_ratio)  # Mild floor to avoid div-by-zero

        # Raw Kelly: f* = (p*b - q) / b
        kelly_raw = (p * b - q) / max(b, 0.001)

        # Apply safety caps AFTER formula (not before, which hides bad trades)
        kelly = max(0.0, min(max_bet_pct, kelly_raw))

        # Apply fractional Kelly
        position_pct = kelly * self.kelly_fraction

        return portfolio_value * position_pct

    def check_stop_loss(
        self,
        entry_price: float,
        current_price: float,
        direction: str = "BUY",
        strategy_name: str = None,
    ) -> tuple[bool, str]:
        """Check if stop-loss or take-profit should trigger.

        Args:
            strategy_name: Optional strategy name for hierarchy-resolved thresholds.
            entry_price: Average entry price.
            current_price: Current market price.
            direction: Trade direction.

        Returns:
            (should_exit: bool, reason: str)
        """
        if entry_price <= 0:
            return False, ""

        pnl_pct = (current_price - entry_price) / entry_price
        if direction == "SELL":  # Short position
            pnl_pct = -pnl_pct

        # Use hierarchy-resolved thresholds when strategy is known
        sl = self.resolve_stop_loss(strategy_name) if strategy_name else self.stop_loss_pct
        tp = self.resolve_take_profit(strategy_name) if strategy_name else self.take_profit_pct

        if pnl_pct <= -sl:
            return True, f"Stop loss triggered: {pnl_pct:.1%}"
        if pnl_pct >= tp:
            return True, f"Take profit triggered: {pnl_pct:.1%}"

        return False, ""

    def calculate_var(
        self,
        portfolio_value: float,
        daily_volatility: float,
        confidence: float = 0.95,
    ) -> float:
        """Calculate Value at Risk (VaR).

        Args:
            portfolio_value: Portfolio total value.
            daily_volatility: Daily return volatility.
            confidence: Confidence level (default 95%).

        Returns:
            VaR in CNY.
        """
        z_scores = {0.90: 1.28, 0.95: 1.645, 0.99: 2.33}
        z = z_scores.get(confidence, 1.645)
        var = portfolio_value * daily_volatility * z
        return var

    def get_risk_summary(self, portfolio) -> dict:
        """Generate a risk summary for the portfolio.

        Returns:
            {
                "max_position_pct": float,
                "current_drawdown": float,
                "trades_today": int,
                "risk_level": str,
                "warnings": [...],
            }
        """
        warnings = []
        drawdown = 0.0

        portfolio_value = getattr(portfolio, 'total_value', 0)
        if portfolio_value > 0:
            self.update_peak(portfolio_value)
            drawdown = self.get_drawdown(portfolio_value)

        if drawdown > self.max_drawdown_halt * 0.7:
            warnings.append(f"Drawdown接近警戒线: {drawdown:.1%}")

        if self._trade_count_today >= self.max_trades_per_day * 0.8:
            warnings.append("今日交易次数接近上限")

        if drawdown > self.max_drawdown_halt:
            risk_level = "critical"
        elif drawdown > self.max_drawdown_halt * 0.5:
            risk_level = "high"
        elif drawdown > 0.03:
            risk_level = "medium"
        else:
            risk_level = "low"

        return {
            "max_position_pct": self.max_position_pct,
            "current_drawdown": round(drawdown, 4),
            "trades_today": self._trade_count_today,
            "risk_level": risk_level,
            "warnings": warnings,
        }

    @staticmethod
    def check_market_breadth() -> dict:
        """Check market breadth for panic-mode trigger.

        Computes: up_ratio = stocks with close > open / total, over the last 3
        **actual trading days present in `stock_daily`** (NOT calendar offsets).

        If up_ratio < 20% for 2+ of those days → panic mode.

        Uses GlobalState.panic_mode to propagate to daemon + orchestrator.
        This function is the **only** writer of `panic_mode`, and it now writes
        it **both ways** (True and False) — the original version only ever set
        True and nothing in `src/` ever cleared it, so one trigger latched for
        the lifetime of the process.

        ⚠ 历史上这里写着「Currently has no live caller …the writer is not yet
        wired」—— **2026-10-30 实测已过时**：`src/agent/trading_daemon.py:496`
        每天 09:30 调一次本函数，并把 `market breadth checked` 写进
        `web_server.stdout.*.log`（2026-10-26..29 各 1 行，实测 4 行）。写者已接线。

        Returns:
            {'up_ratio': float, 'panic': bool, 'days_below_20': int,
             'n_days': int, 'error': str|None}

        ⚠ `n_days` / `error` 是 2026-10-30 加的（T7 收口的最后一块）：在本函数
        之前，`panic=False` 有**三种成因**而调用方只看得到 `panic_mode`：
          ① 正常（≥2 天真实数据、未达阈值） ② 数据不足（`n_days < 2`）
          ③ 异常（被下面 `except` 吞掉）
        三者打印出来**一模一样** ⇒ 「保护已生效」与「保护静默失效」不可区分。
        ⇒ 调用方必须把 `n_days` 与 `error` 一起打进日志（⛔ 只打 panic_mode 不够）。
        """
        try:
            import sqlite3
            from datetime import date as dt_date
            from src.utils.config_loader import get_data_dir

            db_path = str(get_data_dir() / "database" / "market_data.db")
            today = dt_date.today()

            # ⚠ 2026-10-01 修（T7）—— 原实现在两处独立地制造「恒 panic」：
            #   ① 它用 "%Y%m%d" 去比 `stock_daily.date`，而该列实测 11,630,145 行
            #      **全部**是 ISO "YYYY-MM-DD" ⇒ 查不到 ⇒ up=total=0 ⇒ ratio=0.0 < 0.20。
            #   ② ⚠⚠ 只把格式改成 ISO 【仍然不够】：日历偏移会撞上周末/假期那种
            #      `total=0` 的天，而 `up / max(total, 1) == 0.0` 同样判「below」。
            #      实测最近 21 个日历日：原实现误报 21/21 (100%)，只改格式仍误报 8/21 (38%)。
            #   ⇒ 按【数据里真实存在的日期】取窗，两种成因一起消掉（实测 0/21）。
            results = []
            with sqlite3.connect(db_path) as conn:
                rows = conn.execute(
                    "SELECT date FROM stock_daily WHERE date <= ? "
                    "GROUP BY date ORDER BY date DESC LIMIT 3",
                    (today.strftime("%Y-%m-%d"),),
                ).fetchall()
                for (d,) in rows:
                    total = conn.execute(
                        "SELECT COUNT(*) FROM stock_daily WHERE date=?", (d,)
                    ).fetchone()[0]
                    if total == 0:  # 防御：GROUP BY 出来的日期不该是空的
                        continue
                    up = conn.execute(
                        "SELECT COUNT(*) FROM stock_daily WHERE date=? AND close > open", (d,)
                    ).fetchone()[0]
                    results.append((d, up / total))

            today_ratio = results[0][1] if results else 0.5
            days_below = sum(1 for _, r in results if r < 0.20)
            # 需要至少 2 天真实数据才谈得上「连续 2 天」
            panic = len(results) >= 2 and days_below >= 2

            try:
                from src.utils.global_state import global_state
                global_state.panic_mode = bool(panic)
            except Exception:
                pass

            return {
                'up_ratio': round(today_ratio, 4),
                'panic': panic,
                'days_below_20': days_below,
                'n_days': len(results),
                'error': None,
            }
        except Exception as e:  # ⚠ 吞异常是保留的（⛔ 不许让风控检查把主循环带走），
            #   但**必须把成因带回给调用方** —— 否则它与「正常未触发」逐字相同。
            return {'up_ratio': 0.5, 'panic': False, 'days_below_20': 0,
                    'n_days': 0, 'error': '%s: %s' % (type(e).__name__, e)}
