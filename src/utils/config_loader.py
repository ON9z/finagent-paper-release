"""Configuration loader with YAML file merging and ${...} variable interpolation."""

import os
import re
from pathlib import Path
from typing import Any, Optional

import yaml

from src.utils.env_boot import load_env

# Regex for ${VAR_NAME} placeholders in config values
_VAR_PATTERN = re.compile(r'\$\{([^}]+)\}')


def resolve_path(value: Any, context: Optional[dict] = None) -> Any:
    """Recursively resolve ``${...}`` placeholders in strings.

    Resolution order:
    1. Environment variable of the same name
    2. Key in the provided ``context`` dict
    3. Leave unresolved if neither source has it

    Works recursively on dicts and lists. Non-string values pass through unchanged.

    Example:
        >>> resolve_path("${data_root}/database/market_data.db", {"data_root": "<EXCLUDED_DATA_ROOT>"})
        "<EXCLUDED_DATA_ROOT>/database/market_data.db"
    """
    if context is None:
        context = {}

    def _replacer(match: re.Match) -> str:
        key = match.group(1)
        # Priority: env var > config context > leave as-is
        if key in os.environ:
            return os.environ[key]
        if key in context:
            val = context[key]
            # Guard against circular reference
            if isinstance(val, str) and "${" + key + "}" in val:
                return val
            return str(val)
        return match.group(0)

    if isinstance(value, str):
        # Loop until stable (handles nested ${...${...}...} though rare)
        result = value
        for _ in range(5):  # Max 5 levels deep — prevents infinite loops
            new_result = _VAR_PATTERN.sub(_replacer, result)
            if new_result == result:
                break
            result = new_result
        return result
    elif isinstance(value, dict):
        return {k: resolve_path(v, context) for k, v in value.items()}
    elif isinstance(value, list):
        return [resolve_path(item, context) for item in value]
    return value


class ConfigLoader:
    """Loads and merges YAML configuration files.

    Load order (later overrides earlier):
    1. config/default.yaml
    2. config/strategies/{strategy}.yaml (if strategy specified)
    3. config/risk/{risk_profile}.yaml (if risk profile specified)
    4. Environment variables (DOTENV + os.environ)

    After loading, all ``${...}`` placeholders in config values are resolved
    against the config itself (e.g. ``${data_root}`` → ``<EXCLUDED_DATA_ROOT>``).

    Usage:
        config = ConfigLoader("config").load()
        config = ConfigLoader("config", strategy="momentum", risk="default").load()
    """

    def __init__(
        self,
        config_dir: str | Path = "config",
        strategy: Optional[str] = None,
        risk_profile: Optional[str] = None,
    ):
        # ⭐⭐ 2026-09-26（用户裁决 `A-5e` 的 **D**）：**相对路径锚定到【项目根】，⛔ 不是 cwd。**
        #
        # ## 为什么（⚠ 这是一条【有截期的】真故障的根因）
        #
        # ⚠ 活计划任务 `FinAgent-DB-Optimize` 的 **`WorkingDirectory` 是空的**
        #   ⇒ 它的 cwd = `C:\Windows\System32`；而本行原来是裸 `Path(config_dir)`
        #   ⇒ `config_dir` 是**相对**的 ⇒ 它去找 `<cwd>/config` ⇒ **找不到**
        #   ⇒ `get_config()` 抛 ⇒ ⚠ `get_data_dir()` 的每一级都空 ⇒ 掉到最后一个兜底
        #   `Path(__file__).parent.parent.parent / "data"` ⇒ ⭐ **每周发现 0 个库、却报成功**。
        # ⭐ 实测（改前/改后都量过，见本次提交）：cwd 换一下，`get_data_dir()` 就从
        #   `<EXCLUDED_DATA_ROOT>` 变成 `C:/Users/<USER>\finagent\data`（一个 3.5 MB 的陈旧 stub）。
        #
        # ## ⚠ 爆炸半径（⚠ 我改之前**量过**，⛔ 不是估的）
        #
        # `get_data_dir()` 有 **58 处调用**、`get_config()` **19 处**，⚠ 但**没有一处**传非默认
        # `config_dir` ⇒ 受影响的只有「cwd ≠ 仓库根」的路径。实测那 16 个启用的计划任务里
        # **12 个 `WorkingDirectory` 是空的**，⚠ **但其中只有 1 个真的依赖本解析链**
        # （`scripts/optimize_db.py`，9 处）；6 个 `.bat` **自己 `cd /d` 到仓库根**（免疫），
        # 4 个 `.py` 不读数据目录，`watchdog_hidden.vbs` 硬编码路径。
        # ⇒ ⭐ **改道面 = 1 个任务**，且它**默认已是 dry-run**（同一天的另一半裁决）⇒ 只会打报告。
        if not Path(config_dir).is_absolute():
            self.config_dir = Path(__file__).resolve().parent.parent.parent / config_dir
        else:
            self.config_dir = Path(config_dir)
        self.strategy = strategy
        self.risk_profile = risk_profile
        self._config: dict[str, Any] = {}

        # Load .env —— 2026-11-05（`W10`）：凭据已移出仓库，统一走 `env_boot`。
        #   ⚠ 原有一行「配置目录旁的 `.env`」（`--config-dir` 指到别处时读那一份）**已删除**，
        #   理由（本文件自己在上方量过，⛔ 不是我猜的）：「`get_config()` 19 处，⚠ 但**没有一处**
        #   传非默认 `config_dir`」⇒ 那条分支在任何现存调用点上都**不会执行**。
        #   ⚠ 而搬家之后它的 `config_dir.parent` 默认就是**仓根** ⇒ 留着它，它就会成为
        #   「有人把 `.env` 写回仓根」时**唯一的消费者**，且**无告警** —— 正是本仓反复踩的静默降级。
        #   「凭据指到别处」现在由 `FINAGENT_SECRETS_DIR`（`env_boot.secrets_dir()`）承担。
        load_env(str(self.config_dir.parent))

    def load(self) -> dict[str, Any]:
        """Load and merge all config sources. Returns merged dict with paths resolved."""
        self._config = self._load_yaml("default.yaml")

        # Merge strategy config
        if self.strategy:
            strategy_path = self.config_dir / "strategies" / f"{self.strategy}.yaml"
            if strategy_path.exists():
                strategy_cfg = self._load_yaml(str(strategy_path))
                self._deep_merge(self._config, strategy_cfg)

        # Merge risk config
        if self.risk_profile:
            risk_path = self.config_dir / "risk" / f"{self.risk_profile}.yaml"
            if risk_path.exists():
                risk_cfg = self._load_yaml(str(risk_path))
                self._deep_merge(self._config, risk_cfg)

        # Override with environment variables (nested keys: SECTION__KEY)
        self._apply_env_overrides()

        # Resolve ${...} placeholders — two passes to catch cross-references
        self._config = self._resolve_placeholders(self._config)

        return self._config

    def get(self, key_path: str, default: Any = None) -> Any:
        """Get a nested config value by dot-separated path.

        Example: config.get("agent.llm.model") -> "deepseek-flash"
        """
        keys = key_path.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
                if value is None:
                    return default
            else:
                return default
        return value

    @property
    def raw(self) -> dict[str, Any]:
        """Access the raw config dict directly."""
        return self._config

    def _resolve_placeholders(self, config: dict) -> dict:
        """Resolve ${...} placeholders across the entire config.

        Builds a flat key context from the top-level keys (e.g. system.data_root
        → context["data_root"]), then resolves all string values recursively.
        Two-pass: first pass resolves top-level refs, second pass resolves
        cross-section refs that depend on the first pass.
        """
        # Build context: top-level keys + their immediate children
        context: dict[str, str] = {}
        for section_key, section_val in config.items():
            if isinstance(section_val, dict):
                for k, v in section_val.items():
                    if isinstance(v, str) and "${" not in v:
                        context[k] = v
                        context[f"{section_key}.{k}"] = v

        # First pass
        resolved = resolve_path(config, context)
        if not isinstance(resolved, dict):
            return config

        # Rebuild context with now-resolved values for cross-references
        context2: dict[str, str] = {}
        for section_key, section_val in resolved.items():
            if isinstance(section_val, dict):
                for k, v in section_val.items():
                    if isinstance(v, str):
                        context2[k] = v
                        context2[f"{section_key}.{k}"] = v

        # Second pass
        result = resolve_path(resolved, context2)
        return result if isinstance(result, dict) else config

    def _load_yaml(self, filename: str) -> dict[str, Any]:
        path = self.config_dir / filename
        if not path.exists():
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}

    def _deep_merge(self, base: dict, override: dict) -> None:
        """Recursively merge override dict into base dict in-place."""
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_merge(base[key], value)
            else:
                base[key] = value

    def _apply_env_overrides(self) -> None:
        """Override config values from environment variables.

        Environment variable format: FINAGENT__SECTION__KEY=value
        Example: FINAGENT__AGENT__LLM__MODEL=gpt-4
        """
        prefix = "FINAGENT__"
        for env_key, env_value in os.environ.items():
            if not env_key.startswith(prefix):
                continue
            # Remove prefix and split by double underscore
            key_path = env_key[len(prefix):].lower().split("__")
            self._set_nested(self._config, key_path, self._cast_value(env_value))

    def _set_nested(self, d: dict, keys: list, value: Any) -> None:
        """Set a value in nested dict using a list of keys."""
        for key in keys[:-1]:
            if key not in d:
                d[key] = {}
            d = d[key]
        d[keys[-1]] = value

    @staticmethod
    def _cast_value(value: str) -> Any:
        """Try to cast string to appropriate type."""
        # Boolean
        if value.lower() in ("true", "false"):
            return value.lower() == "true"
        # Integer
        try:
            return int(value)
        except ValueError:
            pass
        # Float
        try:
            return float(value)
        except ValueError:
            pass
        # Null
        if value.lower() in ("null", "none", ""):
            return None
        return value


# Global config instance
_config_instance: Optional[ConfigLoader] = None
_config_lock = __import__('threading').Lock()


def get_config(
    config_dir: str | Path = "config",
    strategy: Optional[str] = None,
    risk_profile: Optional[str] = None,
) -> ConfigLoader:
    """Get or create the global configuration instance (thread-safe)."""
    global _config_instance
    if _config_instance is None:
        with _config_lock:
            if _config_instance is None:
                _config_instance = ConfigLoader(config_dir, strategy, risk_profile)
                _config_instance.load()
    return _config_instance


def get_data_dir() -> Path:
    """Get the centralized data directory from config, with fallback.

    Resolution order:
    1. Config key ``system.data_root`` (new style)
    2. Config key ``system.data_dir`` (legacy)
    3. Config key ``storage.database.market_db`` parent directory
    4. Config key ``database.path`` parent directory
    5. Environment variable ``FINAGENT_DATA_DIR``
    6. Project-relative ``./data``
    """
    try:
        cfg = get_config()

        def _real(v) -> bool:
            # The shipped config keeps the redacted placeholder <EXCLUDED_DATA_ROOT>
            # until the user edits system.data_root. Treat it as "unset" so the
            # fallbacks (FINAGENT_DATA_DIR / ./data) apply instead of creating a
            # literal directory named <EXCLUDED_DATA_ROOT>.
            return bool(v) and "<EXCLUDED_DATA_ROOT>" not in str(v)

        # New-style: system.data_root
        data_root = cfg.get("system.data_root")
        if _real(data_root):
            return Path(data_root)
        # Legacy: system.data_dir
        data_dir = cfg.get("system.data_dir")
        if _real(data_dir):
            return Path(data_dir)
        # Fall back to storage.database.market_db parent
        market_db = cfg.get("storage.database.market_db")
        if _real(market_db):
            return Path(market_db).parent.parent
        # Fall back to database.path parent
        db_path = cfg.get("database.path")
        if _real(db_path):
            return Path(db_path).parent
    except Exception:
        pass

    # Environment variable
    env_dir = os.environ.get("FINAGENT_DATA_DIR")
    if env_dir:
        return Path(env_dir)

    # Project-relative default
    return Path(__file__).parent.parent.parent / "data"


def get_storage_path(key: str) -> Path:
    """Get a specific storage path from the ``storage.*`` config section.

    Args:
        key: Dot-separated path under ``storage``, e.g. ``"database.market_db"``
             or ``"cache.dir"``.

    Returns:
        Resolved Path. Falls back to ``get_data_dir() / subpath`` if not configured.
    """
    try:
        cfg = get_config()
        value = cfg.get(f"storage.{key}")
        if value:
            return Path(value)
    except Exception:
        pass
    # Fallback
    return get_data_dir() / key.replace(".", "/")


def reload_config(
    config_dir: str | Path = "config",
    strategy: Optional[str] = None,
    risk_profile: Optional[str] = None,
) -> ConfigLoader:
    """Force reload configuration."""
    global _config_instance
    _config_instance = ConfigLoader(config_dir, strategy, risk_profile)
    _config_instance.load()
    return _config_instance
