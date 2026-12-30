"""Tests for news NLP pipeline — keyword filtering + disclosure detection.

Regression test for the "今日市场热点" garbage bug: English company names,
numbers, and HKEX shareholding-disclosure boilerplate were being extracted as
market-hotspot keywords.
"""

from src.data.news.nlp_pipeline import extract_keywords, is_disclosure_filing


class TestExtractKeywords:
    def test_drops_english_and_numbers(self):
        kws = extract_keywords(
            "安井食品获Schroders PLC增持3.64万股 每股作价约70.07港元",
            top_k=10,
        )
        words = [k["word"] for k in kws]
        # No pure-ASCII tokens (English names / numbers) survive
        assert all(not w.isascii() for w in words)
        assert "Schroders" not in words
        assert "PLC" not in words

    def test_drops_disclosure_boilerplate(self):
        kws = extract_keywords(
            "华泰证券遭易方达基金减持262.5万股 每股作价约16.5港元",
            top_k=10,
        )
        words = [k["word"] for k in kws]
        for bw in ("增持", "减持", "每股", "作价", "万股", "港元"):
            assert bw not in words

    def test_keeps_meaningful_chinese_terms(self):
        kws = extract_keywords("存储芯片巨头，大涨超8%", top_k=10)
        words = [k["word"] for k in kws]
        # Chinese content still flows through
        assert any("芯片" in w or "存储" in w for w in words)


class TestDisclosureFiling:
    def test_detects_disclosure(self):
        assert is_disclosure_filing("华泰证券遭易方达基金减持262.5万股 每股作价约16.5港元")
        assert is_disclosure_filing("维港育马获执行董事梁达志增持225万股 每股作价0.1107港元")

    def test_rejects_real_news(self):
        assert not is_disclosure_filing("存储芯片巨头，大涨超8%")
        assert not is_disclosure_filing("联想控股：联泓新科中期归母净利润4.27亿元 同比增长165.68%")
        assert not is_disclosure_filing("高盛最新预测：美联储9月不加息")
        assert not is_disclosure_filing("")
