"""Tests for SinaLearner volume insight logic + memory validation.

Regression test for the bug where the most-traded ETF's price direction was
mislabeled as "资金流入/流出" and generalized to "市场偏多/偏空" without any
net-flow data or market breadth.
"""

from unittest.mock import patch

import pandas as pd
import pytest

from src.agent.sina_learner import SinaLearner
from src.agent.memory import AgentMemory
from src.data.sources.sina_client import SinaClient

ETF_CODES = [
    "510050", "510300", "510500", "159919", "159915", "588000",
    "512880", "512100", "515050", "513100", "512010", "512760",
]


def make_quotes(changes, amounts):
    """Build a synthetic get_stock_quotes() DataFrame (12 ETFs)."""
    return pd.DataFrame({
        "code": ETF_CODES,
        "name": [f"ETF{i}" for i in range(12)],
        "change_pct": changes,
        "volume": [1000.0] * 12,
        "amount": amounts,
    })


def run_volume(changes, amounts):
    """Call learn_from_volume with a mocked SinaClient quote feed."""
    df = make_quotes(changes, amounts)
    with patch.object(SinaClient, "get_stock_quotes", return_value=df):
        learner = SinaLearner(cache_enabled=False)
        return learner.learn_from_volume()["insights"]


class TestVolumeDirection:
    def test_majority_up_but_top_traded_down_not_bearish(self):
        """8/12 ETFs up, but the single most-traded ETF is down.

        Old logic keyed off the most-traded ETF and wrongly said
        '资金流出领跌ETF，市场偏空'. Breadth should win: ETF多数上涨.
        """
        changes = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, -0.5, -0.5, -0.5, -2.0]
        amounts = [1e9] * 11 + [5e10]  # 512760 is most-traded AND down

        insights = run_volume(changes, amounts)
        joined = " ".join(insights)

        assert "ETF多数上涨" in insights
        assert "资金流出" not in joined
        assert "资金流入" not in joined
        assert "市场偏空" not in joined
        assert "市场偏多" not in joined

    def test_clear_bearish_breadth(self):
        """9/12 down → ETF多数下跌, but still no false '资金流出' claim."""
        changes = [-1.0, -1.0, -1.0, -1.0, -1.0, -1.0, -1.0, -1.0, -1.0, 0.5, 0.5, 0.5]
        amounts = [1e9] * 12

        insights = run_volume(changes, amounts)

        assert "ETF多数下跌" in insights
        assert not any("资金流出" in i or "资金流入" in i for i in insights)

    def test_flat_day_produces_no_direction(self):
        """All change_pct == 0 (盘前/平盘) must not imply bearish."""
        changes = [0.0] * 12
        amounts = [1e9] * 12

        insights = run_volume(changes, amounts)
        joined = " ".join(insights)

        assert "上涨" not in joined
        assert "下跌" not in joined
        assert "偏多" not in joined
        assert "偏空" not in joined

    def test_zero_amount_produces_empty_insights(self):
        """No real volume → no insights at all (don't store noise)."""
        changes = [1.0, -1.0, 0.5, -0.5, 2.0, -2.0, 0.3, -0.3, 1.5, -1.5, 0.1, -0.1]
        amounts = [0.0] * 12

        assert run_volume(changes, amounts) == []


class TestMemoryValidation:
    def test_rejects_fund_flow_phrases(self):
        assert AgentMemory._validate_content("资金流出领跌ETF，市场偏空") is False
        assert AgentMemory._validate_content("资金流入领涨ETF，市场偏多") is False

    def test_accepts_normal_breadth_content(self):
        assert AgentMemory._validate_content("ETF多数上涨") is True
        assert AgentMemory._validate_content("ETF多数下跌") is True
