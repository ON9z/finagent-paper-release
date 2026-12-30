"""盘后归因模块测试(Piece 2): 纯逻辑 + 已知结果交易日集成。

B6 用户反馈: 增加已知结果交易日测试, 验证归因逻辑。集成测试用 08-28(已人工核验),
断言**守恒不变量**(数据无关, 逻辑必真), 而非脆弱的硬编码数字 —— 数据会漂移, 不变量永真。
"""

from datetime import date

import pytest

from src.agent.attribution import (
    _is_st_name,
    _is_beijing_exchange,
    _classify_pattern,
    suggest_actions,
    analyze_missed_winners,
    _weak_label,
    cumulative_weaknesses,
    rank_weaknesses,
    snapshot_ranking,
    _build_review_context,
    _validate_review,
    synthesize_review,
)


class TestSTName:
    def test_st_prefix(self):
        assert _is_st_name("ST荣科")

    def test_star_st_prefix(self):
        assert _is_st_name("*ST航图")

    def test_sst_prefix(self):
        assert _is_st_name("SST中纺")

    def test_normal(self):
        assert not _is_st_name("贵州茅台")

    def test_empty(self):
        assert not _is_st_name("")
        assert not _is_st_name(None)


class TestBeijingExchange:
    def test_bj_8xxxxx(self):
        assert _is_beijing_exchange("830799")

    def test_bj_4xxxxx(self):
        assert _is_beijing_exchange("430047")

    def test_not_bj(self):
        assert not _is_beijing_exchange("600519")
        assert not _is_beijing_exchange("300750")
        assert not _is_beijing_exchange("688981")


class TestClassifyPattern:
    def test_v_reversal(self):
        # 盘中跌超3%且收盘涨超2%
        assert _classify_pattern(10.0, 9.5, 10.3, 10.0) == "v_reversal"

    def test_open_gap_strong(self):
        # 高开≥3%且收盘涨≥5%
        assert _classify_pattern(10.3, 10.2, 10.6, 10.0) == "open_gap_strong"

    def test_generic(self):
        assert _classify_pattern(10.0, 9.9, 10.2, 10.0) == "generic"

    def test_zero_preclose(self):
        assert _classify_pattern(10.0, 9.9, 10.2, 0) == "generic"


class TestSuggestActions:
    def test_no_miss_returns_empty(self):
        assert suggest_actions({"n_missed": 0}) == []

    def test_signal_dominates_high(self):
        r = {"n_missed": 100, "by_dimension": {"signal": 90, "gate": 10},
             "patterns": {}, "by_gate": {}, "n_tail_spike": 0}
        acts = suggest_actions(r)
        assert any(a["weakness"] == "无信号占大头" and a["priority"] == "high"
                   for a in acts)

    def test_gate_truncation_hint(self):
        # top-3 截断已从 by_gate 移到 execution 维度
        r = {"n_missed": 100, "by_dimension": {"signal": 40, "execution": 60},
             "patterns": {}, "by_gate": {}, "by_execution": {"信号未进前3执行(截断)": 60},
             "n_tail_spike": 0}
        acts = suggest_actions(r)
        exec_act = [a for a in acts if a["weakness"] == "信号未执行(截断/冲突)"]
        assert exec_act and "top-3" in exec_act[0]["suggestion"]

    def test_gate_reject_hint(self):
        r = {"n_missed": 100, "by_dimension": {"signal": 40, "gate": 60},
             "patterns": {}, "by_gate": {"chase_filter": 60},
             "by_execution": {}, "n_tail_spike": 0}
        acts = suggest_actions(r)
        gate_act = [a for a in acts if a["weakness"] == "信号被闸门拦"]
        assert gate_act and "chase_filter" in gate_act[0]["suggestion"]

    def test_tail_spike_low_priority(self):
        r = {"n_missed": 100, "by_dimension": {"signal": 50, "gate": 30},
             "patterns": {}, "by_gate": {}, "n_tail_spike": 30}
        acts = suggest_actions(r)
        tail = [a for a in acts if a["weakness"] == "尾盘拉升占比高"]
        assert tail and tail[0]["priority"] == "low"


KNOWN_DAY = date(2026, 8, 28)


class TestMissedWinnersKnownDay:
    """08-28 已知结果日: 断言守恒不变量(数据无关, 逻辑必真)。"""

    @pytest.fixture(scope="class")
    @classmethod
    def pdb(cls, tmp_path_factory):
        """写库落**临时目录** —— 防测试改写生产库。

        ⚠ 2026-09-18（外部状态探针实测）：`analyze_missed_winners` 会
        `DELETE + INSERT` `attribution_stats`。原实现写**生产库**，而 KNOWN_DAY 是
        **真实的 2026-08-28** ⇒ 每跑一次 pytest 就覆盖那天的生产归因行。
        读仍走生产（本测试的用意就是拿真实交易日做集成），**只把写导向临时库**。
        """
        return tmp_path_factory.mktemp("attr") / "t.db"

    @pytest.fixture(scope="class")
    @classmethod
    def result(cls, pdb):
        w = analyze_missed_winners(KNOWN_DAY, portfolio="main_paper", persist_db=pdb)
        if not w["guarded"]:
            pytest.skip("08-28 日线数据不完整, 跳过集成测试")
        return w

    def test_band_conservation(self, result):
        """每只错过股必落入 big 或 medium 之一。"""
        assert result["n_missed"] == result["n_big"] + result["n_medium"]

    def test_dimension_conservation(self, result):
        """每只错过股恰好归到一个维度。"""
        assert sum(result["by_dimension"].values()) == result["n_missed"]

    def test_pattern_conservation(self, result):
        """每只错过股恰好归到一个模式。"""
        assert sum(result["patterns"].values()) == result["n_missed"]

    def test_counts_non_negative(self, result):
        for k in ("n_missed", "n_big", "n_medium", "n_bought", "n_covered",
                  "n_universe_excluded", "n_tail_spike"):
            assert result[k] >= 0

    def test_tail_spike_within_miss(self, result):
        assert result["n_tail_spike"] <= result["n_missed"]

    def test_top_misses_have_chg_1430(self, result):
        for t in result["top_misses"]:
            assert "chg_1430" in t and "tail_spike" in t

    def test_big_stocks_dominate_top(self, result):
        # top_misses 按 chg desc, 榜首必是 big(≥5%)
        assert result["top_misses"][0]["chg"] >= 5.0

    def test_persist_idempotent(self, result, pdb):
        """回归: 曾经的 UPSERT 累加导致重跑翻倍(168→344)。DELETE+INSERT 应幂等。"""
        import sqlite3

        analyze_missed_winners(KNOWN_DAY, portfolio="main_paper", persist_db=pdb)  # 跑第二次
        conn = sqlite3.connect(str(pdb))
        try:
            total = conn.execute(
                "SELECT count FROM attribution_stats "
                "WHERE date=? AND scenario='missed_winner.main_paper' "
                "  AND dimension='_total'",
                (KNOWN_DAY.isoformat(),),
            ).fetchone()
        finally:
            conn.close()
        assert total and total[0] == result["n_missed"]


class TestWeakLabel:
    def test_signal_total(self):
        assert _weak_label("signal", "") == "无信号(模型/信号源缺失)"

    def test_pattern_label(self):
        assert _weak_label("signal", "pattern.v_reversal") == "先跌后涨v_reversal(动量盲区)"

    def test_gate_label(self):
        # detail 已是原始闸门名(不再带 gate. 前缀), 与 gate_rejections.gate 同规范
        assert _weak_label("gate", "chase_filter") == "闸门:chase_filter"

    def test_execution_label(self):
        assert _weak_label("execution", "信号未进前3执行(截断)") == "top-3执行上限截断(尾部信号永不成交)"
        assert _weak_label("execution", "跨账户冲突(对冲保护)") == "跨账户冲突(对冲保护)"

    def test_unknown_fallback(self):
        assert _weak_label("gate", "some_new_gate") == "闸门:some_new_gate"
        assert _weak_label("execution", "其他") == "执行:其他"


class TestCumulativeWeaknesses:
    """Piece 3 累积短板排行(依赖 attribution_stats 已有 08-28 数据)。"""

    def _get(self):
        w = cumulative_weaknesses(KNOWN_DAY, days=7, acct="main_paper")
        if not w:
            pytest.skip("attribution_stats 无 08-28 数据, 跳过")
        return w

    def test_sorted_desc(self):
        w = self._get()
        scores = [e["score"] for e in w]
        assert scores == sorted(scores, reverse=True)

    def test_no_signal_is_top(self):
        w = self._get()
        assert w[0]["weak"].startswith("无信号")

    def test_consistency_bounded(self):
        w = self._get()
        for e in w:
            assert 0.0 <= e["consistency"] <= 1.0

    def test_no_bookkeeping_dimensions(self):
        """不排 _band/_total/_covered/universe 记账维度, 也不排 gate/execution 合计。

        ⚠ 2026-10-06（账本 `215`）：`pattern`（形态分区）从 `signal` 里**拆出来**
        成为独立 dimension —— 它和 `signal`（原因分区）是同一批卖飞股的两个**不同总体**。
        """
        w = self._get()
        for e in w:
            assert e["dimension"] in ("signal", "pattern", "gate", "execution")
            assert not (e["dimension"] in ("gate", "execution") and e["detail"] == "")

    def test_pattern_dimension_is_split_from_signal(self):
        """⭐ 双向锁（账本 `215`）：形态行必须**只**出现在 `pattern` 下，⛔ 不再挂在 `signal`。

        ⚠ 反向也要断：`signal` 桶里**不许**再出现 `pattern.` 前缀 ——
        否则「拆开」这件事就退回原状，而上面那条 `in (...)` 断言**抓不到**它
        （`signal` 也在允许集里）。
        """
        w = self._get()
        pat = [e for e in w if e["detail"].startswith("pattern.")]
        assert pat, "⛔ 形态行一条都没有 —— 本断言变成空满足"
        for e in pat:
            assert e["dimension"] == "pattern", (
                "⛔ 形态行仍挂在 %r 下（未拆开）：%r" % (e["dimension"], e))
        sig = [e for e in w if e["dimension"] == "signal"]
        assert sig, "⛔ signal 桶空了"
        for e in sig:
            assert not e["detail"].startswith("pattern."), (
                "⛔ signal 桶里混着形态行（两个总体仍同标签）：%r" % e)

    def test_legacy_and_new_rows_get_identical_labels(self):
        """⭐ 口径切换 ⛔ 不许改变对外文案（老行/新行必须逐字同标签）。"""
        from src.agent.attribution import _weak_label
        for detail in ("pattern.v_reversal", "pattern.open_gap_strong"):
            assert _weak_label("signal", detail) == _weak_label("pattern", detail), (
                "⛔ 两代数据的标签分叉了：%s" % detail)

    def test_rank_weaknesses_dual(self):
        r = rank_weaknesses(KNOWN_DAY, acct="main_paper")
        assert "7d" in r and "30d" in r
        assert isinstance(r["7d"], list) and isinstance(r["30d"], list)


class TestDecayCalibration:
    """#135: decay_rate 可调 + 不同值下衰减加权正确(插入合成数据验证, 测完清理)。"""

    def test_decay_downweights_older_days(self, tmp_path):
        import sqlite3
        from datetime import timedelta

        sc = "missed_winner._decaytest"
        day0 = KNOWN_DAY - timedelta(days=1)   # 旧日
        day1 = KNOWN_DAY                        # 新日
        # ⚠ 合成数据落**临时库**（原来写生产库 attribution_stats）。
        #   虽有 finally 清理，但 (a) 中途异常会漏行，(b) 运行期间生产表里
        #   短暂出现 `_decaytest` 行 —— 对任何同时读该表的进程都是脏数据。
        pdb = tmp_path / "decay.db"
        conn = sqlite3.connect(str(pdb), timeout=10)
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS attribution_stats ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "date TEXT NOT NULL, dimension TEXT NOT NULL, scenario TEXT NOT NULL,"
                "detail TEXT NOT NULL DEFAULT '', count INTEGER NOT NULL DEFAULT 1,"
                "UNIQUE(date, dimension, scenario, detail))")
            conn.execute(
                "INSERT INTO attribution_stats (date, dimension, scenario, detail, count) "
                "VALUES(?,?,?,?,?)", (day0.isoformat(), "gate", sc, "old_gate", 100))
            conn.execute(
                "INSERT INTO attribution_stats (date, dimension, scenario, detail, count) "
                "VALUES(?,?,?,?,?)", (day1.isoformat(), "gate", sc, "new_gate", 100))
            conn.commit()
        finally:
            conn.close()

        # 强衰减(decay 小): 新日 100 权重大 → 排第一
        strong = cumulative_weaknesses(KNOWN_DAY, days=7, acct="_decaytest", decay=0.1, db=pdb)
        assert [e["weak"] for e in strong][0] == "闸门:new_gate"
        assert strong[0]["score"] > strong[1]["score"]
        # 弱衰减(decay→1): 新旧几乎同权, 但排行仍稳定非空
        weak = cumulative_weaknesses(KNOWN_DAY, days=7, acct="_decaytest", decay=0.99, db=pdb)
        assert len(weak) == 2


class TestSnapshotRanking:
    """#136: 每日排名落历史表(weakness_ranking_history), DELETE+INSERT 幂等。"""

    def test_snapshot_writes_and_is_idempotent(self, tmp_path):
        import sqlite3

        # 写导向临时库（原来写生产库的 weakness_ranking_history 真实 08-28 行）
        pdb = tmp_path / "t.db"
        n = snapshot_ranking(KNOWN_DAY, acct="main_paper", days=7, top_n=10, persist_db=pdb)
        n2 = snapshot_ranking(KNOWN_DAY, acct="main_paper", days=7, top_n=10, persist_db=pdb)
        assert n == n2  # 幂等: 重跑不翻倍
        conn = sqlite3.connect(str(pdb))
        try:
            rows = conn.execute(
                "SELECT rank, weak, dimension FROM weakness_ranking_history "
                "WHERE date=? AND acct='main_paper' ORDER BY rank",
                (KNOWN_DAY.isoformat(),),
            ).fetchall()
        finally:
            conn.close()
        assert len(rows) == n
        if rows:
            assert rows[0][0] == 1  # rank 从 1 开始


class _MockLLM:
    def __init__(self):
        self.calls = []

    def chat(self, prompt=None, system=None, **kwargs):
        self.calls.append({"prompt": prompt, "system": system, **kwargs})
        return "复盘结论: 无信号占大头, 建议查动量阈值。"


def _fake_attribution():
    return {
        "main_paper": {
            "guarded": True, "n_missed": 100, "n_big": 30, "n_medium": 70,
            "n_tail_spike": 5, "by_dimension": {"signal": 80, "gate": 12, "execution": 8},
            "by_gate": {"chase_filter": 12},
            "by_execution": {"信号未进前3执行(截断)": 8},
            "losers": {"n_avoided": 12},
        },
        "portfolio_2": {
            "guarded": True, "n_missed": 90, "n_big": 25, "n_medium": 65,
            "n_tail_spike": 3, "by_dimension": {"signal": 75, "gate": 9, "execution": 6},
            "by_gate": {"chase_filter": 9},
            "by_execution": {"信号未进前3执行(截断)": 6},
            "losers": {"n_avoided": 10},
        },
    }


class TestSynthesizeReview:
    def test_build_context_has_numbers(self):
        ctx = _build_review_context(KNOWN_DAY, _fake_attribution())
        assert "猎豹" in ctx and "鳄鱼" in ctx
        assert "100" in ctx and "80" in ctx  # n_missed / n_signal
        assert "躲过暴跌 12" in ctx

    def test_build_context_skips_unguarded(self):
        att = _fake_attribution()
        att["portfolio_2"]["guarded"] = False
        ctx = _build_review_context(KNOWN_DAY, att)
        assert "鳄鱼" not in ctx  # 数据缺失账户跳过
        assert "猎豹" in ctx

    def test_empty_attribution_returns_empty(self):
        assert synthesize_review(KNOWN_DAY, {}, _MockLLM()) == ""
        assert synthesize_review(KNOWN_DAY, {"main_paper": {"guarded": False}}, _MockLLM()) == ""

    def test_synthesize_calls_llm(self):
        mock = _MockLLM()
        out = synthesize_review(KNOWN_DAY, _fake_attribution(), mock)
        assert out == "复盘结论: 无信号占大头, 建议查动量阈值。"
        assert len(mock.calls) == 1
        call = mock.calls[0]
        assert "交易日" in call["prompt"]
        assert call["system"] and "只用给定数字" in call["system"]  # 防幻觉约束

    def test_synthesize_llm_failure_falls_back_to_template(self):
        # LLM 抛异常 → 回退确定性模板(非空, 不编数字)
        class _Boom:
            def chat(self, **kw):
                raise RuntimeError("api down")
        out = synthesize_review(KNOWN_DAY, _fake_attribution(), _Boom())
        assert out != ""
        assert "盘后归因" in out and "错过 100 只" in out

    def test_synthesize_hallucinated_number_falls_back(self):
        # LLM 编了个 >=100 的真值外大数字 → 判幻觉, 回退模板
        class _Hallucinating:
            def chat(self, **kw):
                return "我们错过了 9999 只大涨股, 建议全仓买入。"
        out = synthesize_review(KNOWN_DAY, _fake_attribution(), _Hallucinating())
        assert "9999" not in out
        assert "盘后归因" in out  # 已回退模板

    def test_synthesize_valid_numbers_passes(self):
        # LLM 只复用真值数字(100/80/12) → 通过校验, 原文返回
        class _Honest:
            def chat(self, **kw):
                return "猎豹错过 100 只, 其中无信号 80 只, 躲过暴跌 12 只。建议查动量阈值。"
        out = synthesize_review(KNOWN_DAY, _fake_attribution(), _Honest())
        assert "错过 100 只" in out

    def test_validate_review_rejects_hallucinated_big_number(self):
        data_block = _build_review_context(KNOWN_DAY, _fake_attribution())
        assert _validate_review("错过了 9999 只", data_block, KNOWN_DAY) is False
        assert _validate_review("错过 100 只, 无信号 80 只", data_block, KNOWN_DAY) is True
        assert _validate_review("   ", data_block, KNOWN_DAY) is False  # 空输出不过
