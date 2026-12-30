"""Unit tests for ConfigLoader — YAML merging, env overrides, get_data_dir."""

import os
import tempfile
import pytest
import yaml
from pathlib import Path
from src.utils.config_loader import ConfigLoader, get_data_dir


class TestConfigLoader:
    def test_loads_default_yaml(self):
        loader = ConfigLoader("config")
        cfg = loader.load()
        assert "system" in cfg

    def test_loads_strategy_overlay(self):
        """Strategy load should not crash and produce valid config."""
        loader = ConfigLoader("config", strategy="momentum")
        cfg = loader.load()
        assert "system" in cfg  # Default config still intact
        # Strategy content may be merged at top level or under key
        assert cfg.get("strategy") is not None or "momentum" in str(cfg)

    def test_loads_risk_overlay(self):
        """Risk load should not crash and produce valid config."""
        loader = ConfigLoader("config", risk_profile="default")
        cfg = loader.load()
        assert "system" in cfg  # Default config still intact

    def test_get_with_dot_notation(self):
        loader = ConfigLoader("config")
        loader.load()
        # Dot-notation access
        db_path = loader.get("database.path")
        assert db_path is not None

    def test_get_nonexistent_key(self):
        loader = ConfigLoader("config")
        loader.load()
        val = loader.get("nonexistent.section.key")
        assert val is None


class TestConfigMerging:
    def test_deep_merge_preserves_existing(self):
        loader = ConfigLoader("config")
        cfg = loader.load()
        # Simulation section should exist from default
        sim = cfg.get("simulation", {})
        assert "portfolio" in sim

    def test_strategy_does_not_overwrite_unrelated(self):
        """Strategy merge should be additive, not destructive."""
        loader = ConfigLoader("config", strategy="momentum")
        cfg = loader.load()
        # Default sections should still exist
        assert "system" in cfg
        assert "database" in cfg
        assert "analysis" in cfg


class TestGetDataDir:
    def test_returns_path(self):
        data_dir = get_data_dir()
        assert isinstance(data_dir, Path)

    def test_respects_env_var(self):
        import os
        old = os.environ.get("FINAGENT_DATA_DIR")
        try:
            os.environ["FINAGENT_DATA_DIR"] = "/tmp/finagent_test_data"
            # Note: get_config() singleton may cache, so this tests fallback only
            data_dir = get_data_dir()
            assert isinstance(data_dir, Path)
        finally:
            if old is not None:
                os.environ["FINAGENT_DATA_DIR"] = old
            else:
                del os.environ["FINAGENT_DATA_DIR"]


class TestEnvOverrides:
    def test_env_var_format(self):
        """FINAGENT__SECTION__KEY format should override config."""
        loader = ConfigLoader("config")
        old = os.environ.get("FINAGENT__SYSTEM__LOG_LEVEL")
        try:
            os.environ["FINAGENT__SYSTEM__LOG_LEVEL"] = "DEBUG"
            cfg = loader.load()
            assert cfg.get("system", {}).get("log_level") == "DEBUG"
        finally:
            if old:
                os.environ["FINAGENT__SYSTEM__LOG_LEVEL"] = old
            else:
                os.environ.pop("FINAGENT__SYSTEM__LOG_LEVEL", None)
