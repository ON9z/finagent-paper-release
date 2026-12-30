# -*- coding: utf-8 -*-
"""Catalog Q&A: answer language follows the question, zh keeps (original)."""
from __future__ import annotations

import re

from src.research import catalog_qa

CJK = re.compile(r"[\u4e00-\u9fff]")

FACTORS = {"as_of": "2026-12-07", "factors": [{
    "name": "size", "state": "observing", "direction": "low",
    "unit": "万元", "available_since": "2016-01-04", "in_library": True,
    "in_registry": True, "description": "总市值"}]}
STRATEGIES = {"as_of": "2026-12-07", "strategies": [{
    "name": "observing2_pilot", "versions": [{
        "version": 2, "latest": True, "state": "validated",
        "verdict": "WEAK_PASS", "paper_ready": True,
        "paper_block_reason": None,
        "metrics": {"dsr": 0.253, "pbo": 0.333, "rank_ic": 0.0547}}]}]}
PAPER = {"as_of": "2026-12-07", "accounts": {
    "strategy_paper_observing2_pilot_v2": {
        "as_of": "2026-12-07", "nav": 200000.0, "cash": 1.0,
        "risk": {"positions": 15, "gross_exposure": 0.95,
                 "hhi_nav": 0.05, "flags": ["insufficient_history"]}}}}
SELECTION = {"as_of": "2026-12-07", "coverage": 1.0, "rows": [
    {"symbol": "600410", "name": "华胜天成", "score": 10.2, "close": 28.49,
     "industry": "计算机"}]}
FORECAST = {"as_of": "2026-12-07", "horizon": 5, "top": [
    {"symbol": "600410", "direction": "up", "p_up": 0.9, "q50": 0.007}]}
SCORES = {"metrics": {"brier_skill": -6.928, "direction_hit_rate": 0.18,
                      "n": 50}}
EXPERIMENTS = {"as_of": "2026-12-07", "experiments": [
    {"verdict": "WEAK_PASS"}, {"verdict": "FAIL"}]}


def ask(q, lang="zh"):
    return catalog_qa.answer(
        q, lang, factors=FACTORS, strategies=STRATEGIES, paper=PAPER,
        selection=SELECTION, forecast=FORECAST, scores=SCORES,
        experiments=EXPERIMENTS)


def test_detect_lang_by_question_text():
    assert catalog_qa.detect_lang("观察2 的 DSR/PBO", "en") == "zh"
    assert catalog_qa.detect_lang("size 因子状态", "en") == "zh"
    assert catalog_qa.detect_lang("size", "zh") == "en"
    assert catalog_qa.detect_lang("DSR 和 PBO", "zh") == "zh"   # 和 is CJK
    assert catalog_qa.detect_lang("What is DSR?", "zh") == "en"
    assert catalog_qa.detect_lang("  ", "en") == "en"
    assert catalog_qa.detect_lang("", "xx") == "zh"


def test_zh_answer_translates_enums_keeps_original_in_parens():
    answer = ask("观察2 的 DSR/PBO")["answer"]
    assert "状态=已验证（validated）" in answer
    assert "判决=弱通过（WEAK_PASS）" in answer
    assert "可纸面=是（True）" in answer
    assert "紧缩夏普比率（DSR）=0.253" in answer
    assert "回测过拟合概率（PBO）=0.333" in answer
    assert "秩信息系数（Rank IC）=0.0547" in answer


def test_zh_factor_direction_and_flags():
    answer = ask("size 因子状态")["answer"]
    assert "方向=低（low）" in answer
    assert "原子库=是（True）" in answer
    account = ask("纸面账户")["answer"]
    assert "净值（NAV）=200000" in account
    detail = ask("账户 strategy_paper_observing2_pilot_v2")["answer"]
    assert "赫芬达尔指数（HHI）=" in detail
    # machine flag is not guessed into a translation
    assert "insufficient_history" in account


def test_english_question_answers_in_english_even_on_zh_ui():
    result = ask("What is observing2 DSR/PBO?", "zh")
    answer = result["answer"]
    assert not CJK.search(answer), answer
    assert "state=validated" in answer and "verdict=WEAK_PASS" in answer
    assert not CJK.search(result["disclaimer"])


def test_chinese_question_answers_in_chinese_even_on_en_ui():
    answer = ask("观察2 的 DSR/PBO", "en")["answer"]
    assert "策略 observing2_pilot" in answer
    assert "已验证（validated）" in answer


def test_forecast_metric_has_chinese_name():
    answer = ask("5 日预测 BSS")["answer"]
    assert "布里尔技能分数（BSS）=-6.928" in answer


def test_unknown_question_returns_candidates_not_numbers():
    answer = ask("今天天气怎么样")["answer"]
    assert "没有命中" in answer
    assert "size" in answer


def test_experiment_ledger_translates_verdicts():
    answer = ask("实验台账")["answer"]
    assert "实验台账共 2 条" in answer
    assert "弱通过（WEAK_PASS）" in answer and "失败（FAIL）" in answer


def test_route_question_is_verb_plus_object_only():
    from src.research.catalog_qa import route_question
    factors = FACTORS
    assert route_question("生成一个低波动小市值策略", factors) == "terms"
    assert route_question("帮我设计一个策略，用 size 和 idio_vol", factors) == "terms"
    assert route_question("设计一个新因子：60日低波动", factors) == "factor"
    assert route_question("给我一个规则策略：20日突破", factors) == "strategy"
    assert route_question("观察2 是怎么生成的", factors) == "qa"
    assert route_question("观察2 的 DSR/PBO", factors) == "qa"
    assert route_question("what is observing2 DSR", factors) == "qa"
    assert route_question("build a strategy with size and idio_vol", factors) == "terms"
