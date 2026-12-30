"""Unit tests for RadarEngine — watchlist generation, ranking, sanity."""

import pytest
from unittest.mock import MagicMock, patch
from datetime import date


class TestRadarEngineInit:
    def test_creates_with_default_path(self):
        from src.agent.radar_engine import RadarEngine
        radar = RadarEngine()
        assert radar is not None
        assert radar._rankings == []

    def test_creates_with_custom_path(self):
        from src.agent.radar_engine import RadarEngine
        radar = RadarEngine(minute_db_path=":memory:")
        assert radar.minute_db == ":memory:"


class TestGenerateWatchlist:
    # ⚠ 09-18 修（用户追问「全量测试为何从 22s 变成 578s」时定位到）：
    #   这两个测试**没有注入 mock rankings** ⇒ 走 `radar_engine.py:157-158` 的
    #   `if not self._rankings: self.rank_all_stocks(...)` ⇒ **真的全市场扫描**
    #   ⇒ 读 10.84GB 的生产库 ⇒ 单文件 >100s（此前 DB 小时 <1s）。
    #   ⇒ 全套 425 个测试因此从 **22s 涨到 578s**（26×），拖慢所有验证。
    #
    #   **测试不隔离**：它们的意图是「无排名时返回空」，却触发了真实的排名扫描；
    #   而且真扫出排名后 total>=20 ⇒ 不会走 `:162` 的「数据不足」分支 ⇒
    #   **实际测的可能不是它想测的东西**。
    #   修法：patch 掉 `rank_all_stocks` 使其成为 no-op ⇒ 真正回到「无排名」场景。
    def test_returns_empty_on_no_rankings(self):
        from src.agent.radar_engine import RadarEngine
        radar = RadarEngine()
        radar._rankings = []
        with patch.object(radar, "rank_all_stocks"):     # no-op：不扫库
            result = radar.generate_watchlist(top_n=100, max_watch=10)
        assert "watchlist" in result
        assert "summary" in result

    def test_summary_mentions_empty(self):
        from src.agent.radar_engine import RadarEngine
        radar = RadarEngine()
        radar._rankings = []
        with patch.object(radar, "rank_all_stocks"):     # no-op：不扫库
            result = radar.generate_watchlist(top_n=100, max_watch=10)
        assert "无符合条件" in result["summary"] or "数据不足" in result["summary"]

    def test_oversold_reason_descriptive(self):
        from src.agent.radar_engine import RadarEngine
        radar = RadarEngine()
        reason = radar._describe_oversold_reason(z=0.15, ret_5d=-8.0, ma=0.75)
        assert "极度超卖" in reason
        assert "8.0%" in reason

    def test_watchlist_summary_builds_lines(self):
        from src.agent.radar_engine import RadarEngine
        radar = RadarEngine()
        watchlist = [
            {"symbol": "600519", "Z": 0.18, "ret_5d": -5.2, "ma_alignment": 0.72,
             "reversal_score": 0.75, "reason": "显著超卖，5日跌5.2%，均线结构完好"},
        ]
        summary = radar._build_watchlist_summary(watchlist)
        assert "600519" in summary
        assert "Z=0.18" in summary
        assert "均线结构完好" in summary

    def test_mocked_rankings_produces_watchlist(self):
        """With mocked rankings, should produce filtered watchlist."""
        from src.agent.radar_engine import RadarEngine
        radar = RadarEngine()
        # Inject mock rankings: mix of high-Z and low-Z stocks
        radar._rankings = []
        for i in range(300):
            sym = f"{600000 + i:06d}"
            z = 0.9 - i * 0.003  # Descending from 0.9 to ~0.0
            radar._rankings.append({
                "symbol": sym, "Z": max(0.01, z),
                "ret_5d": -z * 10, "momentum": z, "trend": 0.5,
                "flow": 0.5, "relative": 0.5,
            })
        # Mock MA alignment to return decent scores for low-Z stocks
        with patch.object(radar, '_check_ma_alignment', return_value=0.65):
            result = radar.generate_watchlist(top_n=300, max_watch=10)
            # Should find some oversold candidates
            assert "watchlist" in result
            # Candidates should all have low Z (bottom 10-30%)
            for w in result["watchlist"]:
                assert w["Z"] < 0.5  # Should be in bottom range
                assert w["ma_alignment"] == 0.65  # Our mocked value
