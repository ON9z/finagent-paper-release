"""Dual-Account Optimizer — integrated position management + frequency control.

Daily operations:
1. Position health check — prune underperformers, rank by momentum
2. Frequency pacing — align trade count with environment quality
3. Risk balance — prevent over-concentration
4. Account sync — apply explorer learnings to validator
"""

import json, urllib.request
from datetime import date, datetime, timedelta
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class AccountOptimizer:
    """Integrated dual-account position + frequency optimizer."""

    def __init__(self):
        self._last_run: Optional[date] = None

    def daily_review(self) -> dict:
        """Run full daily optimization on both accounts."""
        today = date.today()
        if self._last_run == today:
            return {"status": "already_run", "date": str(today)}
        self._last_run = today

        result = {"date": str(today), "accounts": {}}

        for acct in ["main_paper", "portfolio_2"]:
            data = self._fetch_portfolio(acct)
            if not data:
                continue

            positions = data.get("positions", [])
            total = data.get("total_value", 0)
            ret = data.get("return_pct", 0)

            # ── Position health ──
            health = self._check_positions(positions, acct)

            # ── Frequency status ──
            freq = self._get_frequency_status(acct, len(positions))

            # ── Suggested actions ──
            actions = self._generate_actions(acct, positions, health, freq, ret)

            result["accounts"][acct] = {
                "total_value": total,
                "return_pct": ret,
                "position_count": len(positions),
                "health": health,
                "frequency": freq,
                "actions": actions,
            }

        # ── Cross-account sync ──
        result["cross_account"] = self._cross_sync(result)
        return result

    # ================================================================
    # Position Health
    # ================================================================

    def _check_positions(self, positions: list, account: str) -> dict:
        """Assess each position: strong/hold/weak/prune."""
        if not positions:
            return {"strong": 0, "hold": 0, "weak": 0, "prune": 0, "details": []}

        health = {"strong": 0, "hold": 0, "weak": 0, "prune": 0, "details": []}
        for pos in positions:
            pnl = pos.get("pnl_pct", 0)
            sym = pos.get("symbol", "?")

            if pnl > 10:
                tier = "strong"
                health["strong"] += 1
                action = "移动止盈+5%,让利润奔跑"
            elif pnl > 3:
                tier = "hold"
                health["hold"] += 1
                action = "持有,止损上移至成本价"
            elif pnl > -3:
                tier = "weak"
                health["weak"] += 1
                action = "观察3天,不涨即走(时间止损)"
            else:
                tier = "prune"
                health["prune"] += 1
                action = "建议减仓/清仓,释放资金"

            health["details"].append({
                "symbol": sym, "pnl_pct": pnl, "tier": tier, "action": action,
            })

        return health

    # ================================================================
    # Frequency Status
    # ================================================================

    def _get_frequency_status(self, account: str, position_count: int) -> dict:
        """Get frequency limits for this account."""
        try:
            from src.agent.frequency_engine import FrequencyEngine
            fe = FrequencyEngine()
            env = fe.assess_environment()
            test = fe.should_trade(0.60, account, position_count)

            blocked_reasons = []
            if not test["approved"]:
                blocked_reasons.append(test.get("reason", "未知"))
            if position_count >= 8:
                blocked_reasons.append("持仓≥8只→禁止开新仓")

            return {
                "mode": env.get("frequency_mode", "?"),
                "max_monthly": env.get("max_monthly_trades", 0),
                "can_open_new": test["approved"] and position_count < 8,
                "position_multiplier": env.get("position_multiplier", 1.0),
                "min_confidence": env.get("min_confidence_threshold", 0.5),
                "blocked_reasons": blocked_reasons,
            }
        except Exception as e:
            return {"mode": "normal", "max_monthly": 15, "can_open_new": position_count < 8,
                    "position_multiplier": 1.0, "min_confidence": 0.5,
                    "blocked_reasons": ["持仓≥8只→禁止开新仓"] if position_count >= 8 else []}

    # ================================================================
    # Action Generation
    # ================================================================

    def _generate_actions(self, account: str, positions: list,
                           health: dict, freq: dict, ret_pct: float) -> list:
        """Generate prioritized action list."""
        actions = []
        is_small = account == "main_paper"

        # Priority 1: Prune losers
        prune_list = [d for d in health.get("details", []) if d["tier"] == "prune"]
        if prune_list:
            syms = ", ".join(d["symbol"] for d in prune_list[:3])
            actions.append(f"🔴 清理亏损仓位: {syms} → 释放资金重新部署")

        # Priority 2: Protect winners
        strong_list = [d for d in health.get("details", []) if d["tier"] == "strong"]
        if strong_list:
            for d in strong_list[:2]:
                actions.append(f"🟢 保护利润: {d['symbol']} +{d['pnl_pct']:.0f}% → 移动止盈")

        # Priority 3: Frequency-based
        if not freq.get("can_open_new", True):
            reasons = "; ".join(freq.get("blocked_reasons", []))
            actions.append(f"⏸ 暂停开仓: {reasons}")

        # Priority 4: Account-specific
        if is_small and len(positions) < 4 and freq.get("can_open_new", True):
            actions.append("💡 探索者仓位不足 → 优先关注强势突破标的")
        if is_small and all(d.get("tier") == "weak" for d in health.get("details", [])):
            actions.append("⚡ 全部弱仓 → 卖出最弱2只,集中火力到剩余仓位")
        if not is_small and len(positions) > 12:
            weak_syms = [d["symbol"] for d in health.get("details", []) if d["tier"] == "weak"]
            if weak_syms:
                actions.append(f"⚠ 持仓{len(positions)}只→清理{len(weak_syms)}只弱仓: {', '.join(weak_syms[:4])}")

        # Priority 5: Recovery mode
        if ret_pct < -1:
            actions.append("🛡 启动防御模式: 止损收紧,仓位减半,不追高")

        return actions[:5]

    # ================================================================
    # Cross-Account Sync
    # ================================================================

    def _cross_sync(self, result: dict) -> dict:
        """Sync learnings between accounts."""
        sync = {"explorer_to_validator": [], "validator_to_explorer": []}
        a1 = result.get("accounts", {}).get("main_paper", {})
        a2 = result.get("accounts", {}).get("portfolio_2", {})

        # Explorer → Validator: only if explorer has better return
        r1 = a1.get("return_pct") or 0
        r2 = a2.get("return_pct") or 0
        if r1 > r2:
            sync["explorer_to_validator"] = [
                "探索者表现优于验证者 → 提取探索者策略特征",
            ]

        # Validator → Explorer: risk discipline
        if a2.get("return_pct", 0) > 0 and a1.get("return_pct", 0) < 0:
            sync["validator_to_explorer"] = [
                "验证者盈利而探索者亏损 → 探索者借鉴验证者风控纪律",
            ]

        return sync

    # ================================================================
    # Utility
    # ================================================================

    def _fetch_portfolio(self, account: str) -> dict:
        try:
            url = f"http://localhost:8888/api/portfolio?portfolio={account}"
            with urllib.request.urlopen(url, timeout=3) as resp:
                return json.loads(resp.read())
        except Exception:
            return {}
