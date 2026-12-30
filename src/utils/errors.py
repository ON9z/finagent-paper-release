"""Domain-specific exception hierarchy for FinAgent."""


class FinAgentError(Exception):
    """Base exception for all FinAgent errors."""
    pass


# --- Data Errors ---
class DataError(FinAgentError):
    """Base for data-related errors."""
    pass


class DataSourceError(DataError):
    """Error fetching data from external source."""
    pass


class DataValidationError(DataError):
    """Data validation failed."""
    pass


class DataNotAvailableError(DataError):
    """Requested data is not available (e.g., non-trading day)."""
    pass


# --- Simulation Errors ---
class SimulationError(FinAgentError):
    """Base for simulation/trading errors."""
    pass


class OrderRejectedError(SimulationError):
    """Order was rejected by the simulation engine."""

    def __init__(self, reason: str, symbol: str = "", order_type: str = ""):
        self.reason = reason
        self.symbol = symbol
        self.order_type = order_type
        super().__init__(f"Order rejected: {reason}")


class InsufficientFundsError(SimulationError):
    """Not enough cash to execute the order."""
    pass


class InsufficientSharesError(SimulationError):
    """Not enough shares to sell (T+1 constraint or insufficient holding)."""
    pass


class T1ConstraintError(SimulationError):
    """T+1 settlement constraint violation."""
    pass


class PriceLimitError(SimulationError):
    """Order price outside allowed limit range."""
    pass


class CircuitBreakerError(SimulationError):
    """Stock is at limit up/down, order cannot fill."""
    pass


class STStockError(SimulationError):
    """Attempted to trade ST stock when excluded."""
    pass


# --- Risk Errors ---
class RiskError(FinAgentError):
    """Base for risk management errors."""
    pass


class PositionLimitExceededError(RiskError):
    """Position would exceed max allowed percentage."""
    pass


class DrawdownLimitError(RiskError):
    """Portfolio drawdown exceeds halt threshold."""
    pass


class CorrelationLimitError(RiskError):
    """Portfolio correlation too high."""
    pass


# --- Agent Errors ---
class AgentError(FinAgentError):
    """Base for AI agent errors."""
    pass


class LLMError(AgentError):
    """LLM API call failed."""
    pass


class LLMRateLimitError(LLMError):
    """LLM rate limit exceeded."""
    pass


class LLMTokenLimitError(LLMError):
    """Prompt exceeded token limit."""
    pass


class MemoryError(AgentError):
    """Memory system error."""
    pass


# --- Config Errors ---
class ConfigError(FinAgentError):
    """Configuration error."""
    pass


class ConfigNotFoundError(ConfigError):
    """Config file not found."""
    pass


class ConfigValidationError(ConfigError):
    """Config validation failed."""
    pass
