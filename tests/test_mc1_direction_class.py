# -*- coding: utf-8 -*-
"""MC-1 回归锁: `factor_library.direction_class` 派生访问器 + 它的非测试消费者。

冻结面①(用户 2026-10-08「MC-1=采纳」, `docs/decision-mc-1to4-20261008.md:29-35`):
  「加 `direction_class` 枚举 + **一个非测试消费者**(回测编排器)」, 且做完判据逐字要求
  「**量的是「它真的出现在被消费的输出里了吗」**, ⛔ 不是「它跑了」」。

覆盖:
  A. 纯函数 `direction_class_from_row` 的口径矩阵(含**参照系翻转**那一格 —— 顾问轮8 Q1=(a))
  B. 只读 IO: 两种历史 metrics 形状 · **id 最大** · **缺键不回退旧行** · 无登记方向
  C. 消费者 `_consume_direction_class`: 输出①(返回值) 与 输出②(反向候选队列)
  D. **端到端**: 真的跑 `factor_researcher.run()`(临时库 + 桩回测器), 断言该值**真的进了被消费的输出**
     ⚠ 这是「接线 ≠ 生效」那条判据要的那半 —— ⛔ 不是「调用点存在」那种结构断言。

⛔ 本文件**不写生产库**: A/B 用临时库; D 把 `fr.DB` 换到临时库; 真实库只做**只读**读。
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from src.agent import factor_library as fl
from src.agent import factor_researcher as fr


# ── A. 纯函数口径矩阵 ───────────────────────────────────────────────────────

def test_unmeasured_sentinel_is_unknown_not_near_zero():
    """⛔ 未测 ⇒ `None`, **绝不**冒充 `near_zero`(那是「测了但不显著」)。"""
    assert fl.direction_class_from_row("rel_ret", "high", fl._UNMEASURED) is None
    # 反面夹逼: 「测了但不显著」走的是另一条路, 两者必须**可区分**
    assert fl.direction_class_from_row("rel_ret", "high", None) == "near_zero"


def test_bare_string_shape_and_missing_key_map_to_unknown():
    """裸串 verdict / 缺 `direction_signal` 键 ⇒ 未知(⛔ 不是 near_zero)。"""
    # 这两条在 IO 层由 `_UNMEASURED` 表达; 这里夹逼哨兵本身不被误当成 None 值
    assert fl._UNMEASURED is not None


@pytest.mark.parametrize("direction_signal", [
    0, 0.0, -0.0, False, 2, -3, 2.5, -0.5,   # 数值 ≠ ±1
    "1", "-1", "1.0",                        # 字符串(不同表示 ⇒ 未知)
    float("nan"), float("inf"), float("-inf"),
    [1], {"v": 1}, (),                       # 非数
])
def test_bad_signal_values_are_unknown(direction_signal):
    """默认拒绝: 数值 ≠ ±1 / 非数 一律 `None`(⛔ 不猜)。"""
    assert fl.direction_class_from_row("rel_ret", "high", direction_signal) is None


@pytest.mark.parametrize("direction_signal,expected", [
    (1, "as_registered"), (-1, "reversed_significant"),
    (1.0, "as_registered"), (-1.0, "reversed_significant"),
    (True, "as_registered"),
])
def test_numerically_equal_variants_are_accepted(direction_signal, expected):
    """⭐ 只按**值**判, ⛔ 不按**类型**判: `1`/`1.0`/`True` 都是「数值 = +1」这**同一个**意思。

    ⛔ 反过来(按类型把它判成未知)的代价是**静默**: 上游若写 `np.sign()` 的 `1.0`,
       该因子的方向类会**永远**回 `None`, 而 `None` 与「未测」外观完全相同
       ⇒ 消费者永不触发、无任何红灯([[work-style-guard-wrong-missing-value]] 那一族)。
    ⚠ `False` 是 `0` 而 0 不是 ±1 ⇒ 归 unknown 那一支(在 test_bad_signal_values 里夹逼)。
    """
    assert fl.direction_class_from_row("rel_ret", "high", direction_signal) == expected


def test_no_registered_direction_blocks_the_two_directional_classes():
    """无登记方向 ⇒ 两个**方向类**无定义(顾问轮8 Q2=(a))。"""
    assert "accrual_quality" not in fl.FACTOR_DIRECTION        # 前提: 它确实没登记
    assert fl.direction_class_from_row("accrual_quality", "high", +1) is None
    assert fl.direction_class_from_row("accrual_quality", "high", -1) is None
    # ⚠ 但 near_zero **不依赖**登记方向 ⇒ 仍返回(组合两条裁决, ⛔ 非新口径)
    assert fl.direction_class_from_row("accrual_quality", "high", None) == "near_zero"


def test_invalid_row_direction_is_unknown():
    """被检方向本身非法 ⇒ 未知(⛔ 不静默当成「不同」而翻转)。"""
    assert fl.direction_class_from_row("rel_ret", None, +1) is None
    assert fl.direction_class_from_row("rel_ret", "up", +1) is None


@pytest.mark.parametrize("tested,reg,sig,expected", [
    # ⭐ 核心: 登记方向 'high'。被检==登记 ⇒ 不翻转
    ("high", "high", +1, "as_registered"),
    ("high", "high", -1, "reversed_significant"),
    # ⭐⭐ **参照系那半**(顾问轮8 Q1=(a)): 被检 'low' ≠ 登记 'high' ⇒ **翻转**
    ("low",  "high", +1, "reversed_significant"),
    ("low",  "high", -1, "as_registered"),
])
def test_reference_frame_flip(tested, reg, sig, expected):
    """`direction_signal` 只相对**被检方向**; `as_registered` 相对**登记方向** ⇒ 不同则翻转。

    ⚠ 前提夹逼: 本参数用的因子必须**真的**登记成 `reg`(⛔ 不靠我以为)。
    """
    name = "rel_ret" if reg == "high" else "gap"
    assert fl.FACTOR_DIRECTION[name] == reg, "前提: 该因子的登记方向就是参数里的 reg"
    assert fl.direction_class_from_row(name, tested, sig) == expected


# ── B. 只读 IO ─────────────────────────────────────────────────────────────

def _mk_db(path: str, rows: list[tuple]) -> None:
    """建一个只含 `factor_hypotheses` 最小列的临时库。rows = [(id, factor, direction, metrics)]"""
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE factor_hypotheses (id INTEGER PRIMARY KEY, factor TEXT, "
              "direction TEXT, metrics TEXT)")
    c.executemany("INSERT INTO factor_hypotheses (id,factor,direction,metrics) "
                  "VALUES (?,?,?,?)", rows)
    c.commit()
    c.close()


def _metrics(direction_signal=..., verdict="FAIL"):
    """造一个新形状 metrics。⛔ `...` 表示**不带** `direction_signal` 键。"""
    vd = {"verdict": verdict, "failed_gates": []}
    if direction_signal is not ...:
        vd["direction_signal"] = direction_signal
    return json.dumps({"verdict": vd, "test": {}}, ensure_ascii=False)


def test_io_reads_dict_shape_and_flips(tmp_path):
    p = str(tmp_path / "t.db")
    _mk_db(p, [(1, "rel_ret", "low", _metrics(+1))])   # 被检 low / 登记 high ⇒ 翻转
    assert fl.direction_class("rel_ret", db=p) == "reversed_significant"


def test_io_takes_max_id_and_does_not_fall_back(tmp_path):
    """⭐ 顾问轮8 Q3=(a): 取 id 最大那条; 它缺 `direction_signal` ⇒ `None`, **不回退旧行**。"""
    p = str(tmp_path / "t.db")
    _mk_db(p, [
        (1, "rel_ret", "high", _metrics(+1)),      # 旧行: 有信号
        (2, "rel_ret", "high", _metrics()),        # 新行: **无** direction_signal 键
    ])
    assert fl.direction_class("rel_ret", db=p) is None, "⛔ 不许回退到 id=1 的旧行"


def test_io_bare_string_verdict_is_unknown(tmp_path):
    """09-17 那条历史形状(裸串) ⇒ 未知。"""
    p = str(tmp_path / "t.db")
    _mk_db(p, [(1, "rel_ret", "high", json.dumps("FAIL", ensure_ascii=False))])
    assert fl.direction_class("rel_ret", db=p) is None


def test_io_no_row_and_missing_table_are_unknown(tmp_path):
    p = str(tmp_path / "t.db")
    _mk_db(p, [(1, "rel_ret", "high", _metrics(+1))])
    assert fl.direction_class("not_a_factor_xyz", db=p) is None
    # 表不存在 ⇒ None, ⛔ 不静默建表(构造性只读)
    empty = str(tmp_path / "empty.db")
    sqlite3.connect(empty).close()
    assert fl.direction_class("rel_ret", db=empty) is None
    c = sqlite3.connect(empty)
    assert c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0] == 0
    c.close()


def test_io_is_read_only_constructively(tmp_path):
    """⭐ 只读连接: 对**没有该表**的库调它, ⛔ 不得建表(⛔ 不调 `_init_db()`)。"""
    p = str(tmp_path / "ro.db")
    sqlite3.connect(p).close()
    fl.direction_class("rel_ret", db=p)
    c = sqlite3.connect(p)
    assert c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0] == 0
    c.close()


# ── C. 消费者 ──────────────────────────────────────────────────────────────

def test_consumer_returns_class_and_writes_queue_on_reversed(tmp_path, monkeypatch):
    q = tmp_path / "reverse-candidates.jsonl"
    monkeypatch.setattr(fr, "_repo_path", lambda rel: q)
    monkeypatch.setattr(fl, "direction_class", lambda name, db=None: "reversed_significant")
    out = fr._consume_direction_class(42, "super_large_flow", "high", db="x")
    assert out == "reversed_significant"
    rec = json.loads(q.read_text(encoding="utf-8").strip())
    assert rec["parent_id"] == 42
    assert rec["source"] == "sign_flip"
    assert rec["factor"] == "super_large_flow"
    assert rec["parent_direction"] == "high"
    assert rec["direction"] == "low", "反向腿 high → low"
    assert rec["status"] == "candidate_pending_human"


@pytest.mark.parametrize("cls", ["as_registered", "near_zero", None])
def test_consumer_does_not_write_queue_for_other_classes(tmp_path, monkeypatch, cls):
    """⛔ 只有 `reversed_significant` 才进队列 —— 夹逼反方向。"""
    q = tmp_path / "reverse-candidates.jsonl"
    monkeypatch.setattr(fr, "_repo_path", lambda rel: q)
    monkeypatch.setattr(fl, "direction_class", lambda name, db=None: cls)
    assert fr._consume_direction_class(1, "rel_ret", "high", db="x") == cls
    assert not q.exists()


def test_consumer_refuses_to_flip_an_illegal_direction(tmp_path, monkeypatch):
    """⛔ 非法原方向 ⇒ 不生成候选(默认拒绝), 但仍返回类别(输出①照给)。"""
    q = tmp_path / "reverse-candidates.jsonl"
    monkeypatch.setattr(fr, "_repo_path", lambda rel: q)
    monkeypatch.setattr(fl, "direction_class", lambda name, db=None: "reversed_significant")
    assert fr._consume_direction_class(9, "rel_ret", None, db="x") == "reversed_significant"
    assert not q.exists()


def test_consumer_never_touches_preregistry(tmp_path, monkeypatch):
    """⭐ 顾问轮9 Q1=(b): 自动循环**不碰** `preregistry` 与它的链。"""
    q = tmp_path / "reverse-candidates.jsonl"
    monkeypatch.setattr(fr, "_repo_path", lambda rel: q)
    monkeypatch.setattr(fl, "direction_class", lambda name, db=None: "reversed_significant")
    called = []
    import src.agent.preregistry as pr
    monkeypatch.setattr(pr.Preregistry, "append", lambda self, e: called.append(e))
    fr._consume_direction_class(1, "rel_ret", "high", db="x")
    assert called == [], "⛔ 消费者不得 append 到 preregistry"


# ── D. 端到端: 该值真的进了被消费的输出 ─────────────────────────────────────

class _Bt:
    """桩回测器: 只提供 `run()` 真正会碰的三个方法。"""
    def __init__(self, horizon=5, **kwargs):
        # R0b: run() 现在会传 columns=None/sample_every=5（筛查面板）；桩忽略之。
        pass

    def correlation_pairs(self, **kwargs):
        return []

    def default_factor_frame(self):
        raise RuntimeError("桩: 不走这里")

    def release_panel(self):
        pass


# ⚠ 这张卡片是**必需**的: `run()` 会对每条假设跑**真的** `validate()`,
#   而它第一道就是 `_validate_semantic`(五字段卡片, 缺了就跳过该条)。
#   ⛔ 这里**不 stub 校验器** —— 让真校验器跑, 端到端才有意义。
_SEM = {"event": "大单资金净流入后短期动量延续", "context": "A股主板日频",
        "qualities": "high", "direction": "延续", "output": "未来5日超额收益"}


def test_end_to_end_run_consumes_direction_class(tmp_path, monkeypatch, capsys):
    """⭐ 冻结面①的做完判据: 跑真 `run()`, 断言该值**真的出现在被消费的输出里**。

    ⚠ 这是端到端(临时库 + 桩回测器), ⛔ **不是**「源码里有这个调用」的结构断言。
    """
    db = str(tmp_path / "e2e.db")
    q = tmp_path / "reverse-candidates.jsonl"
    monkeypatch.setattr(fr, "DB", db)
    monkeypatch.setattr(fr, "FactorBacktester", _Bt)
    monkeypatch.setattr(fr, "_repo_path", lambda rel: q)
    monkeypatch.setattr(fr, "_load_past", lambda c: [])
    monkeypatch.setattr(fr, "_screening", lambda *a, **k: (True, ""))
    monkeypatch.setattr(fr, "propose", lambda n, llm=None, corr_pairs=None: [{
        "name": "mc1_e2e", "factor": "super_large_flow", "params": {},
        "direction": "high", "selection": 0.10, "horizon_days": 5, "rationale": "回归锁",
        "semantic": dict(_SEM),
    }])

    def _bt_one(bt, h, horizon):
        res = {"test": {"excess_per_horizon": -0.002, "excess_t": -2.45, "ic_mean": -0.01,
                        "n_dates": 100},
               "verdict": {"verdict": "FAIL", "failed_gates": ["g1"],
                           "direction_signal": -1}}
        return res, "super_large_flow", None

    monkeypatch.setattr(fr, "_backtest_one", _bt_one)

    ids = fr.run(1)
    assert len(ids) == 1, "前提: 这一轮真的落了一行(⛔ 否则本测试是空满足)"

    # 前提夹逼: 真库真因子的登记方向必须是 high(否则「翻转」那一格变了)
    assert fl.FACTOR_DIRECTION["super_large_flow"] == "high"

    out = capsys.readouterr().out
    assert "方向类=reversed_significant" in out, (
        "⭐ 判据: 该值必须出现在【被消费的输出】(逐行日志)里 —— ⛔ 只接线不算\n" + out)

    # 输出②: 反向候选队列
    assert q.exists(), "reversed_significant ⇒ 应生成反向候选"
    rec = json.loads(q.read_text(encoding="utf-8").strip())
    assert rec["parent_id"] == ids[0]
    assert rec["direction"] == "low" and rec["parent_direction"] == "high"

    # ⛔ record-only: 不得碰 trial 计数
    assert not (tmp_path / "factor_trial_count.json").exists()


def test_end_to_end_run_reports_none_today_shape(tmp_path, monkeypatch, capsys):
    """⭐ 今天真实形状复刻: 行里**没有** `direction_signal` ⇒ 输出 `None`(诚实的零对象),
    ⛔ 不是 `near_zero`, 且**不**生成候选 —— 「通路接了、值流过去了」不等于「值非空」。"""
    db = str(tmp_path / "e2e2.db")
    q = tmp_path / "reverse-candidates.jsonl"
    monkeypatch.setattr(fr, "DB", db)
    monkeypatch.setattr(fr, "FactorBacktester", _Bt)
    monkeypatch.setattr(fr, "_repo_path", lambda rel: q)
    monkeypatch.setattr(fr, "_load_past", lambda c: [])
    monkeypatch.setattr(fr, "_screening", lambda *a, **k: (True, ""))
    monkeypatch.setattr(fr, "propose", lambda n, llm=None, corr_pairs=None: [{
        "name": "mc1_e2e_none", "factor": "super_large_flow", "params": {},
        "direction": "high", "selection": 0.10, "horizon_days": 5, "rationale": "回归锁",
        "semantic": dict(_SEM),
    }])
    monkeypatch.setattr(fr, "_backtest_one", lambda bt, h, hz: (
        {"test": {"excess_per_horizon": 0.001, "excess_t": 1.1, "ic_mean": 0.0, "n_dates": 50},
         "verdict": {"verdict": "FAIL", "failed_gates": ["g1"]}},   # ⛔ 无 direction_signal
        "super_large_flow", None))

    fr.run(1)
    out = capsys.readouterr().out
    assert "方向类=None" in out, out
    assert "方向类=near_zero" not in out
    assert not q.exists(), "None ⇒ ⛔ 不生成候选"


# ── E. 真实生产库只读探针(⚠ 读不到就 skip; skip ≠ 绿) ────────────────────────

def test_real_production_db_is_reachable_and_rows_readable():
    """⚠ 只读探针: 证明「今天全 None」是**数出来的**, ⛔ 不是「库连不上」。

    (本仓同族: `tests/test_pending_orders_have_age_visibility.py` 的反空满足下界。)
    """
    row = fl._latest_metrics_row("rel_ret")
    if row is None:
        pytest.skip("生产库/表读不到 ⇒ ⛔ 本次**不算通过**(skip ≠ 绿)")
    assert isinstance(row["id"], int) and row["id"] > 0
    assert row["direction"] in ("high", "low")
    # ⭐ 今天该因子登记为 high; ⛔ 只断言它在合法域里, ⛔ 不把「今天恰好是 None」写成预期
    assert fl.direction_class("rel_ret") in (None, "as_registered",
                                             "reversed_significant", "near_zero")
