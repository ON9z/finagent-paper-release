"""Multi-module shared state — single source of truth for cross-module coordination.

Prevents: cross-account hedging, duplicate orders, execution bypassing strategy layer.

Usage:
    from src.utils.module_state import module_state
    module_state.blacklist("600611", reason="Validator auto-prune", ttl=1800)
    if module_state.is_blacklisted("600611"): skip
"""

import threading, time
from datetime import datetime
from typing import Optional


class ModuleState:
    """Thread-safe shared state for all agent modules."""

    _instance: Optional["ModuleState"] = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._init()
        return cls._instance

    def _init(self):
        self._mu = threading.RLock()

        # Blacklist: symbol → {"reason": str, "until": float (timestamp)}
        self._blacklist: dict[str, dict] = {}

        # Pending orders: symbol → {"direction": "BUY"/"SELL", "account": str, "time": str}
        self._pending_orders: dict[str, list] = {}

        # Today's trade counts per account
        self._trade_counts: dict[str, int] = {"main_paper": 0, "portfolio_2": 0}

        # Active signals being considered
        self._active_signals: list[dict] = []

        # Last scan time
        self._last_scan: Optional[datetime] = None

    # ── Blacklist ──────────────────────────────────────────────────

    def blacklist(self, symbol: str, reason: str = "", ttl: int = 1800):
        """Add symbol to blacklist for ttl seconds (default 30 min)."""
        with self._mu:
            self._blacklist[symbol] = {
                "reason": reason,
                "until": time.time() + ttl,
            }

    def is_blacklisted(self, symbol: str) -> bool:
        """Check if symbol is currently blacklisted (auto-expires)."""
        with self._mu:
            entry = self._blacklist.get(symbol)
            if entry and time.time() < entry["until"]:
                return True
            if entry:
                del self._blacklist[symbol]  # Expired — cleanup
            return False

    def get_blacklist_reason(self, symbol: str) -> str:
        with self._mu:
            e = self._blacklist.get(symbol)
            return e["reason"] if e else ""

    def purge_blacklist(self):
        """Remove all expired blacklist entries."""
        with self._mu:
            now = time.time()
            expired = [s for s, e in self._blacklist.items() if now >= e["until"]]
            for s in expired:
                del self._blacklist[s]

    # ── Order Tracking ─────────────────────────────────────────────

    def record_order(self, symbol: str, direction: str, account: str):
        with self._mu:
            if symbol not in self._pending_orders:
                self._pending_orders[symbol] = []
            self._pending_orders[symbol].append({
                "direction": direction,
                "account": account,
                "time": datetime.now().isoformat(),
            })
            self._trade_counts[account] = self._trade_counts.get(account, 0) + 1

    def has_conflicting_order(self, symbol: str, my_direction: str, my_account: str) -> bool:
        """Check if another account has a pending order in opposite direction."""
        with self._mu:
            orders = self._pending_orders.get(symbol, [])
            for o in orders:
                if o["account"] != my_account and o["direction"] != my_direction:
                    return True
            return False

    def clear_orders(self, symbol: str = None):
        with self._mu:
            if symbol:
                self._pending_orders.pop(symbol, None)
            else:
                self._pending_orders.clear()

    # ── Trade Counts ───────────────────────────────────────────────

    def get_trade_count(self, account: str) -> int:
        with self._mu:
            return self._trade_counts.get(account, 0)

    def reset_daily(self):
        with self._mu:
            self._trade_counts = {"main_paper": 0, "portfolio_2": 0}
            self._blacklist.clear()
            self._pending_orders.clear()

    # ── Scan State ─────────────────────────────────────────────────

    @property
    def last_scan(self) -> Optional[datetime]:
        return self._last_scan

    @last_scan.setter
    def last_scan(self, value: datetime):
        with self._mu:
            self._last_scan = value


# Singleton
module_state = ModuleState()
