# -*- coding: utf-8 -*-
"""`analyze screen` 数据源 / 缺值语义 / ORM Date 容错的回归测试（#96，2026-09-19）。

★ 自证规矩（记忆 `work-style-guard-must-fail-on-known-bad`）：每条守卫都要能被
  **已知坏版本**触发。本文件里：
    - `test_bad_path_*` 就是那个「坏版本」——旧行为必须仍然返回空 ⇒ 证明守卫在守东西；
    - `test_momentum_preset_keeps_unknown_pe` 锁死「打分层取中性」；
    - `test_loose_date_*` 直接对 `date.fromisoformat(20260820)` 的 TypeError 下断言。

⚠ 依赖真库的用例一律 `skipif` 缺库（CI/无数据机上不假红不假绿）。
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from src.cli.analyze_commands import (
    SMA_MIN_BARS,
    _RSI_WARMUP_BARS,
    _technical_snapshot,
)

from src.analysis.screening import (
    _DEFAULT_WEIGHTS,
    _FACTOR_ASCENDING,
    _PRESET_WEIGHTS,
    _compute_composite_score,
    SCREENER_PRESETS,
    screen_stocks,
)
from src.data.storage.models import _loose_date_parse

DB = Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")
requires_db = pytest.mark.skipif(not DB.exists(), reason=f"真库不存在: {DB}")

ASOF = date(2026, 9, 18)


def _row(**kw) -> dict:
    base = {"code": "AAA", "close": 10.0, "change_pct": 1.0, "volume": 1e6,
            "amount": 1e8, "turnover": 0.02, "pe_ttm": 15.0, "pb": 1.0,
            "total_mv": 1e6, "circ_mv": 1e6}
    base.update(kw)
    return base


# ── ① 缺值语义：事实层不伪造（NaN 不是 0）──────────────────────────────────
def test_missing_valuation_is_nan_not_zero_after_load():
    """`or 0` 会把 NULL 变成 0 —— `screen_stocks` 必须把 0 当**真值**拒绝不了。"""
    df_zero = pd.DataFrame([_row(pe_ttm=0.0), _row(code="BBB", pe_ttm=0.0)])
    df_nan = pd.DataFrame([_row(pe_ttm=float("nan")), _row(code="BBB", pe_ttm=float("nan"))])
    f = {"exclude_st": True, "min_market_cap": 5, "min_turnover": 0.1,
         "min_pe": 0, "max_pe": 100}
    # 0 会**通过** `min_pe=0`（这就是 `or 0` 的危害）；NaN 被保守剔除。
    assert set(screen_stocks(df_zero, filters=f, top_n=10)["code"]) == {"AAA", "BBB"}
    assert screen_stocks(df_nan, filters=f, top_n=10).empty


def test_bad_path_all_zero_market_cap_returns_empty():
    """**坏样本**（`stock_daily` + `or 0` 的形状）：total_mv 全 0 ⇒ 五个预设全返回空。"""
    df = pd.DataFrame([_row(total_mv=0.0, circ_mv=0.0) for _ in range(20)])
    for name in ("value", "momentum", "small_cap", "oversold_bounce", "high_quality"):
        assert screen_stocks(df, filters=SCREENER_PRESETS[name], top_n=10).empty, name


def test_good_path_with_real_market_cap_is_not_empty():
    """**好样本**：同形状但 total_mv 有值 ⇒ 必须非空（否则上一条测的不是「数据源」）。"""
    df = pd.DataFrame([_row(total_mv=5e6, circ_mv=5e6) for _ in range(20)])
    assert not screen_stocks(df, filters=SCREENER_PRESETS["value"], top_n=10).empty


# ── ② 打分层取中性：未知 PE 不应让 momentum 预设把该股排到最后 ─────────────
def test_momentum_preset_keeps_unknown_pe_in_ranking():
    """`momentum` 预设**没有** pe 闸 ⇒ 「PE 未知」不得把 composite 变成 NaN。"""
    df = pd.DataFrame([_row(code=f"S{i}", change_pct=float(i - 5), pe_ttm=10.0)
                       for i in range(11)])
    df.loc[df["code"] == "S10", "pe_ttm"] = float("nan")   # 涨幅最高的一只，PE 未知
    out = screen_stocks(df, filters=SCREENER_PRESETS["momentum"], top_n=11)
    assert not out.empty
    assert out["composite_score"].notna().all(), "未知 PE 不该把 composite_score 变成 NaN"
    assert "S10" in set(out["code"]), "PE 与 momentum 预设无关，不该因此被排到最后"


# ── ③ ORM Date 容错：库里 `stocks.list_date` 两种形态并存 ──────────────────
def test_loose_date_parses_both_shapes():
    assert _loose_date_parse(20260820) == date(2026, 8, 20)      # 整型 YYYYMMDD（坏形态）
    assert _loose_date_parse("20260820") == date(2026, 8, 20)
    assert _loose_date_parse("2026-08-20") == date(2026, 8, 20)  # ISO（好形态）
    assert _loose_date_parse(date(2026, 8, 20)) == date(2026, 8, 20)
    assert _loose_date_parse(None) is None
    assert _loose_date_parse("垃圾") is None                     # 未知 -> None，不伪造


def test_native_date_fromisoformat_is_the_known_bad_behavior():
    """坏样本自证：原生 `Date` 结果处理器就是这一句，它对整数会抛。"""
    with pytest.raises(TypeError):
        date.fromisoformat(20260820)


@requires_db
def test_stock_repo_get_all_survives_integer_list_date():
    """修复前 `StockRepo.get_all()` 直接 `TypeError` ⇒ `analyze screen` 任何预设都跑不起来。"""
    from src.data.storage.repositories import StockRepo
    with StockRepo() as repo:
        stocks = repo.get_all(exclude_st=True)
    assert len(stocks) > 5000
    assert any(s.list_date is not None for s in stocks)


# ── ④ 数据源：`stock_daily` 四个估值列全 NULL，`stock_daily_qfq` 有值 ───────
@requires_db
def test_stock_daily_valuation_columns_are_vestigial():
    """锁住「为什么不能读 stock_daily」——若哪天它被回填，这条测试会提醒重新评估。"""
    from sqlalchemy import text
    from src.data.storage.database import get_session
    with get_session() as s:
        n = s.execute(text(
            "SELECT count(*) FROM stock_daily WHERE pe_ttm IS NOT NULL")).scalar()
        q = s.execute(text(
            "SELECT count(*) FROM stock_daily_qfq WHERE total_mv IS NOT NULL")).scalar()
    assert n == 0, "stock_daily.pe_ttm 竟然有值了？请重新评估 `analyze screen` 的数据源"
    assert q > 1_000_000


@requires_db
def test_latest_qfq_date_falls_back_off_a_non_trading_day():
    """`date.today()` 落在周末/节假日时必须有回退，且回退值 ≤ 今天。"""
    from src.data.storage.repositories import StockRepo
    with StockRepo() as repo:
        d = repo.latest_qfq_date(date(2026, 9, 19))       # 周六
        today = repo.latest_qfq_date()
    assert d is not None and d <= date(2026, 9, 19)
    assert today is None or today <= date.today()


# ── ⑤ 打分层因子方向：低 PE / 低 PB = 便宜 = 好（2026-09-19 修）─────────────
# 为什么要**两条**而不是一条同时动 pe 与 pb：
#   只测「两者一起变」，将来**单独**把其中一个写回去（或新加因子时抄反）
#   就发现不了。两条各自把另一个量固定住 ⇒ 谁坏了报谁。
#
# ⚠ 这两条在 2026-09-19 修复**之前都会 FAIL**。原代码是
#     `_rank_neutral(df["pe_ttm"], ascending=True)`
#   而 pandas 的 rank(pct=True, ascending=True) 把 **1.0 给最大值**
#   ⇒ 给最贵的股票加分（与它自己上一行的注释「lower is better」相反）。
#   实证（2026-09-18 全市场 · 536 只通过 value 闸）：
#     修复前 top20 平均 PE = 18.28（`max_pe` 闸就是 20）⇒ 系统性挑最贵的
#     修复后 top20 平均 PE = 8.32；两版 top20 **交集 0/20**
def test_value_preset_prefers_lower_pe():
    """PB 固定、只动 PE ⇒ PE 越低 composite 越高（方向回归）。"""
    df = pd.DataFrame([_row(code=f"P{i}", pe_ttm=float(pe), pb=1.0)
                       for i, pe in enumerate([3.0, 8.0, 15.0, 25.0])])
    f = {"exclude_st": True, "min_market_cap": 5, "min_turnover": 0.1,
         "min_pe": 1, "max_pe": 30, "max_pb": 5}
    out = screen_stocks(df, filters=f, top_n=99)
    assert len(out) == 4, "四只都该通过闸（本测试只验方向，不验过滤）"
    # ⚠ 别写 `out["composite_score"].is_monotonic_decreasing` —— 它**恒为真**：
    #   screen_stocks 已经按 composite_score 降序排过了 ⇒ 那是**装饰性断言**，
    #   在修复前的代码上同样会通过（已实测），永远抓不到方向缺陷。
    #   改测**秩相关**：方向对了，PE 与 composite 必然强负相关。
    assert out["pe_ttm"].corr(out["composite_score"], method="spearman") < -0.99
    # 且「最便宜的那只」必须就是得分最高的那只（等价说法，读起来更直观）
    cheapest = out.loc[out["pe_ttm"].idxmin()]
    assert cheapest["composite_score"] == out["composite_score"].max()


def test_value_preset_prefers_lower_pb():
    """PE 固定、只动 PB ⇒ PB 越低 composite 越高（方向回归）。"""
    df = pd.DataFrame([_row(code=f"B{i}", pe_ttm=10.0, pb=float(pb))
                       for i, pb in enumerate([0.3, 0.8, 1.5, 4.0])])
    f = {"exclude_st": True, "min_market_cap": 5, "min_turnover": 0.1,
         "min_pe": 1, "max_pe": 30, "max_pb": 5}
    out = screen_stocks(df, filters=f, top_n=99)
    assert len(out) == 4, "四只都该通过闸"
    assert out["pb"].corr(out["composite_score"], method="spearman") < -0.99
    cheapest = out.loc[out["pb"].idxmin()]
    assert cheapest["composite_score"] == out["composite_score"].max()


# ── ⑥ 权重随预设走 + 方向单一事实源 + 分数归一化（(a)，2026-09-19）──────────

def test_every_preset_declares_its_own_weights():
    """预设缺 `weights` 会**静默**落到 `_DEFAULT_WEIGHTS`
    —— 那等于「动量预设用一组跟它无关的权重」，正是 (a) 要根除的东西。"""
    assert set(SCREENER_PRESETS) == set(_PRESET_WEIGHTS), "两表键必须一一对应"
    for name, f in SCREENER_PRESETS.items():
        assert "weights" in f, f"{name} 没声明 weights"
        assert f["weights"] is _PRESET_WEIGHTS[name], f"{name} 的 weights 不是 _PRESET_WEIGHTS 里那份"


def test_preset_weights_sum_to_one():
    """权重和必须为 1，否则「声明的权重」与「实际占比」直接对不上。"""
    for name, spec in _PRESET_WEIGHTS.items():
        assert sum(w for w, _ in spec.values()) == pytest.approx(1.0), name
    assert sum(w for w, _ in _DEFAULT_WEIGHTS.values()) == pytest.approx(1.0)


def test_every_rank_factor_declares_its_direction():
    """走 "rank" 的因子必须在 `_FACTOR_ASCENDING` 里有方向（否则运行时 raise）。"""
    all_specs = dict(_PRESET_WEIGHTS)
    all_specs["__default__"] = _DEFAULT_WEIGHTS
    for name, spec in all_specs.items():
        for col, (_, kind) in spec.items():
            if kind == "rank":
                assert col in _FACTOR_ASCENDING, f"{name}.{col} 没登记方向"


def test_unregistered_factor_raises_instead_of_guessing_direction():
    """宁可响亮失败也不猜方向 —— 猜错就是 2026-09-19 那类 bug。"""
    df = pd.DataFrame([_row(code="X")])
    df["mystery"] = [1.0]
    with pytest.raises(KeyError):
        _compute_composite_score(df, {"weights": {"mystery": (1.0, "rank")}})


def test_momentum_preset_ignores_pe_and_pb():
    """(a) 的核心：预设**没有** pe/pb 闸 ⇒ 估值不得影响它的排序。

    ⚠ 修复前这条会 FAIL：旧版对 5 个预设共用一组常量权重，
      `momentum` 仍有 pe(.25)+pb(.15) = **40%** 的分数来自估值。
    """
    n = 20
    base = [_row(code=f"S{i}", change_pct=float(i), turnover=0.01 * (i + 1),
                 amount=1e7 * (i + 1), pe_ttm=5.0 + i, pb=1.0 + i * 0.1)
            for i in range(n)]
    flipped = [{**r, "pe_ttm": 100.0 - r["pe_ttm"], "pb": 10.0 - r["pb"]} for r in base]
    a = _compute_composite_score(pd.DataFrame(base), SCREENER_PRESETS["momentum"])
    b = _compute_composite_score(pd.DataFrame(flipped), SCREENER_PRESETS["momentum"])
    assert list(a) == list(b), "pe/pb 反过来后 momentum 的分数变了 ⇒ 估值混进了动量预设"


def test_oversold_preset_prefers_lower_rsi():
    """闸是 `rsi_max: 35` ⇒ 打分必须「越超卖越好」。

    ⚠ 修复前这条会 FAIL：旧版统一用 sweet 公式 `1 - |rsi-55|/55`，
      它在 [0,35] 区间内**给 rsi=35 最高分** ⇒ 一个叫「超卖反弹」的预设
      会把**最不超卖**的排第一（闸与打分自相矛盾）。
    """
    df = pd.DataFrame([_row(code=f"R{i}", rsi_14=float(r))
                       for i, r in enumerate([10.0, 20.0, 30.0])])
    s = _compute_composite_score(df, SCREENER_PRESETS["oversold_bounce"])
    assert s.iloc[0] > s.iloc[2], "rsi=10（更超卖）应比 rsi=30 得分高"
    assert s.idxmax() == 0


def test_composite_score_is_normalized_regardless_of_missing_columns():
    """CLI 真实路径**没有** `rsi_14` ⇒ 缺列时分数仍须回到 [0,1]（Score 列才可比）。

    ⚠ 修复前这条会 FAIL：旧版缺列时那个权重凭空消失，最高分只有 ~0.75。
    """
    df = pd.DataFrame([_row(code=f"S{i}", change_pct=float(i),
                            turnover=0.01 * (i + 1), amount=1e7 * (i + 1))
                       for i in range(20)])
    assert "rsi_14" not in df.columns, "本测试的前提就是 rsi 缺席"
    s = _compute_composite_score(df, SCREENER_PRESETS["momentum"])
    assert s.notna().all()
    assert s.min() >= 0.0
    assert s.max() == pytest.approx(1.0), "最高分应被归一化到 1.0"


# ── ⑦ 技术闸真的生效（(b)，2026-09-19）──────────────────────────────────────
# 背景：`above_ma20` / `above_ma60` / `rsi_min` / `rsi_max` 四个闸此前**从未生效过** ——
# `screen_stocks` 把它们写成 `if ... in df.columns:`，而 `analyze screen` 拼出的 df
# 从来没有 sma_20/sma_60/rsi_14。实测后果：`oversold_bounce` 的「RSI≤35」等于没写，
# 它一次放进 3,963 只（补上指标后只剩 105 只）。

def _ohlcv_rows(code: str, n: int, asof: date, last_offset: int = 0) -> list[dict]:
    """造 n 根日线；最后一根落在 `asof - last_offset` 天。"""
    out = []
    for i in range(n):
        d = asof - timedelta(days=(n - 1 - i) + last_offset)
        out.append({"code": code, "date": d.isoformat(),
                    "open": 10.0 + i * 0.1, "high": 10.2 + i * 0.1,
                    "low": 9.8 + i * 0.1, "close": 10.0 + i * 0.1,
                    "volume": 1e6})
    return out


def test_sma_min_bars_covers_rsi_warmup():
    """不变量：能进循环的 code 必然已有 `SMA_MIN_BARS` 根 ⇒ RSI 热身判可省。
    若日后把 `SMA_MIN_BARS` 降到热身线以下，这条会红，提醒把 RSI 判补回来
    （否则就是**静默丢掉** RSI 保护 —— 而这正是本项目反复踩的病）。"""
    assert SMA_MIN_BARS >= _RSI_WARMUP_BARS


def test_screen_applies_technical_gates_when_columns_present():
    """列**存在**时闸必须真的筛 —— 这是 (b) 的前提。

    ⚠ 修复前（CLI 不提供这三列）`rsi_min`/`above_ma20` 一律空转：
      这里第一条断言当时会 FAIL（10 只全通过）。
    """
    rows = []
    for i in range(10):
        r = _row(code=f"U{i}", close=10.0 + i)
        r["sma_20"] = 10.0 + i - 1.0      # close > sma_20 恒真 ⇒ above_ma20 不拦
        r["sma_60"] = 10.0 + i - 1.0
        r["rsi_14"] = float(20 + i * 2)   # 20,22,…,38
        rows.append(r)
    df = pd.DataFrame(rows)
    base = {"exclude_st": True, "min_market_cap": 5, "min_turnover": 0.1}

    assert screen_stocks(df, filters={**base, "above_ma20": True, "rsi_min": 50},
                         top_n=99).empty, "RSI 全 <50 ⇒ 应被 rsi_min 全筛掉"
    out = screen_stocks(df, filters={**base, "above_ma20": True, "rsi_max": 25},
                        top_n=99)
    assert set(out["code"]) == {"U0", "U1", "U2"}, "RSI≤25 的只有 20/22/24 三只"


@requires_db
def test_technical_snapshot_refuses_short_history_and_stale_last_bar(monkeypatch):
    """(b) 的三条诚实规则，逐条对号：

    · `TINY`(10 根)   ⇒ 整只不发（连 sma_20 都算不出）
    · `STALE`(40 根，最后一天不是 asof) ⇒ 不发（拿旧日期的均线比 asof 的 close = 跨日期错配）
    · `MIDS`(30 根)   ⇒ sma_20 有值，**sma_60 必须 NaN**
      （`compute_sma` 内部是 `min_periods=1`，不拦就会给一个「3 天均值」当 sma_60）
    """
    from src.data.storage.repositories import StockRepo
    rows = (_ohlcv_rows("FULL", 65, ASOF)
            + _ohlcv_rows("MIDS", 30, ASOF)
            + _ohlcv_rows("STALE", 40, ASOF, last_offset=1)
            + _ohlcv_rows("TINY", 10, ASOF))
    monkeypatch.setattr(StockRepo, "get_qfq_ohlcv_window",
                        lambda self, end, trading_days=120: rows)

    tech = _technical_snapshot(ASOF)
    assert tech is not None
    assert set(tech["code"]) == {"FULL", "MIDS"}, \
        f"STALE/TINY 不该发指标，实得 {set(tech['code'])}"
    t = tech.set_index("code")
    assert t.loc["FULL", ["sma_20", "sma_60", "rsi_14"]].notna().all(), "65 根应三项齐全"
    assert pd.notna(t.loc["MIDS", "sma_20"]), "30 根应能算 sma_20"
    assert pd.isna(t.loc["MIDS", "sma_60"]), \
        "30 根**不能**给 sma_60 —— 那会是 min_periods=1 凑出来的假均线"
