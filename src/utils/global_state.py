"""Global shared state for cross-agent coordination.

Thread-safe singleton used by Orchestrator (writer) and Daemon (reader)
to coordinate safe_mode, account binding, and market status.
"""
import threading
from datetime import datetime
from typing import Optional


class GlobalState:
    """Application-wide singleton for cross-agent state sharing.

    Usage::

        from src.utils.global_state import global_state
        global_state.safe_mode = True          # Orchestrator sets
        if global_state.safe_mode: return       # Daemon checks
    """

    _instance: Optional["GlobalState"] = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._init()
        return cls._instance

    def _init(self):
        self._safe_mode = False
        self._safe_mode_triggered_at: Optional[datetime] = None
        self._panic_mode = False
        self._market_open = False
        self._current_regime: str = "RANGING"
        self._risk_level: str = "normal"
        self._orchestrator_running = False
        self._daemon_running = False
        self._last_scan_time: Optional[datetime] = None
        self._lock = threading.RLock()

    # ── Safe mode ──

    @property
    def safe_mode(self) -> bool:
        with self._lock:
            return self._safe_mode

    @safe_mode.setter
    def safe_mode(self, value: bool):
        with self._lock:
            was_active = self._safe_mode
            self._safe_mode = value
            if value and not was_active:
                self._safe_mode_triggered_at = datetime.now()
            elif not value:
                self._safe_mode_triggered_at = None

    @property
    def safe_mode_triggered_at(self) -> Optional[datetime]:
        with self._lock:
            return self._safe_mode_triggered_at

    # ── Panic mode (market breadth) ──

    @property
    def panic_mode(self) -> bool:
        with self._lock:
            return self._panic_mode

    @panic_mode.setter
    def panic_mode(self, value: bool):
        with self._lock:
            self._panic_mode = value

    # ── Market state ──

    @property
    def market_open(self) -> bool:
        with self._lock:
            return self._market_open

    @market_open.setter
    def market_open(self, value: bool):
        with self._lock:
            self._market_open = value

    @property
    def current_regime(self) -> str:
        with self._lock:
            return self._current_regime

    @current_regime.setter
    def current_regime(self, value: str):
        with self._lock:
            self._current_regime = value

    # ── Process coordination ──

    @property
    def orchestrator_running(self) -> bool:
        with self._lock:
            return self._orchestrator_running

    @orchestrator_running.setter
    def orchestrator_running(self, value: bool):
        with self._lock:
            self._orchestrator_running = value

    @property
    def daemon_running(self) -> bool:
        with self._lock:
            return self._daemon_running

    @daemon_running.setter
    def daemon_running(self, value: bool):
        with self._lock:
            self._daemon_running = value


# Singleton instance
global_state = GlobalState()
