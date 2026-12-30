# -*- coding: utf-8 -*-
"""`src.research.protocol` 的行为判据（R1）。

每条断言咬一个**具体失效方向**：

- 缺字段 / 机制说明太短 / stop_when 为空 / budget<1 ⇒ `ValueError`；
- 默认阈值被**冻结**：改返回 dict 不影响文件；未知键 ⇒ ValueError；删键删不掉；
  `embargo_days` 的表达式在登记时求值成 int；
- `canonical_hash` 稳定（同 draft 两次相同；改一字 ⇒ 不同），且不覆盖 registered_at；
- **封存日冻结**：登记后库里新增日期、重算结果变晚，`load` 仍返回旧锁；
- 篡改 `protocols/<id>.json` 一个字符 ⇒ `ProtocolTampered`；
  连 `registered_at`（不进 canonical hash）被改也由 preregistry 逐字段对照抓住；
- 市场库读不到 ⇒ `HoldoutUnavailable`（⛔ 不许用今天顶替）。
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import date, timedelta

import pytest

from src.research import protocol as protocol_mod
from src.research.protocol import (
    HoldoutUnavailable,
    ProtocolInvalid,
    ProtocolNotFound,
    ProtocolTampered,
    canonical_hash,
    compute_holdout_lock_date,
    load,
    register,
    resolve_thresholds,
)

_DATES = [f"2024-01-{d:02d}" for d in range(2, 22)]  # 20 个交易日


def _mk_market_db(path, dates=_DATES, close_zero=("2024-01-01",)):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE stock_daily_qfq (code TEXT, date TEXT, close REAL)")
    rows = [("000001", d, 10.0) for d in dates]
    rows += [("000001", d, 0.0) for d in close_zero]  # close=0 必须被 DISTINCT 过滤
    con.executemany("INSERT INTO stock_daily_qfq VALUES (?,?,?)", rows)
    con.commit()
    con.close()
    return path


def _draft(**over):
    d = {
        "hypothesis": "训练段 rank IC 为正的因子在样本外仍为正",
        "mechanism": ("盈利质量改善的公司在信息扩散前定价不足，"
                      "因此质量因子的截面排序对次日收益有稳定的正向预测力。"),
        "mechanism_signature": {
            "metric": "rank_ic_next_day", "op": ">=",
            "threshold": 0.0, "where": "train",
        },
        "universe": "all",
        "benchmark": "equal_weight_all",
        "label_horizon": 5,
        "folds": {"train_days": 250, "test_days": 60,
                  "step_days": 60, "min_test_folds": 3},
        "iteration_budget": 12,
        "stop_when": "族内 12 次试验用尽或连续 3 次 WEAK_PASS 以下即停止",
        "cost_model": {"commission": 0.00025, "stamp_sell": 0.0005,
                       "slippage": 0.002, "source": "simulation.backtester defaults"},
        "implemented_by": {"kind": "code", "hash": "ab" * 32},
    }
    d.update(over)
    return d


@pytest.fixture
def research_root(tmp_path, monkeypatch):
    root = tmp_path / "research"
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(root))
    return root


@pytest.fixture
def market_db(tmp_path):
    return _mk_market_db(tmp_path / "market.db")


# ── draft 校验 ──────────────────────────────────────────────────────────────
def test_missing_stop_when_raises(research_root, market_db):
    d = _draft()
    del d["stop_when"]
    with pytest.raises(ValueError):
        register(d, db_path=market_db)


def test_missing_mechanism_signature_raises(research_root, market_db):
    d = _draft()
    del d["mechanism_signature"]
    with pytest.raises(ValueError):
        register(d, db_path=market_db)


def test_short_mechanism_and_bad_budget_raise(research_root, market_db):
    with pytest.raises(ProtocolInvalid):
        register(_draft(mechanism="太短"), db_path=market_db)
    with pytest.raises(ProtocolInvalid):
        register(_draft(iteration_budget=0), db_path=market_db)


def test_signature_must_be_deterministically_evaluable(research_root, market_db):
    bad_op = _draft(mechanism_signature={
        "metric": "rank_ic_next_day", "op": "~=", "threshold": 0.0, "where": "train"})
    with pytest.raises(ProtocolInvalid):
        register(bad_op, db_path=market_db)
    # 只在训练段求值：封存段的 signature 等于把判据提前泄给封存数据
    holdout_where = _draft(mechanism_signature={
        "metric": "rank_ic_next_day", "op": ">=", "threshold": 0.0, "where": "holdout"})
    with pytest.raises(ProtocolInvalid):
        register(holdout_where, db_path=market_db)


def test_unknown_draft_key_rejected(research_root, market_db):
    with pytest.raises(ProtocolInvalid):
        register(_draft(stop_wenn="typo"), db_path=market_db)


# ── 阈值冻结 ────────────────────────────────────────────────────────────────
def test_default_thresholds_are_frozen(research_root, market_db):
    proto = register(_draft(), db_path=market_db)
    assert proto["thresholds"]["pass"]["rank_ic"] == 0.020
    # 返回的是副本：改它不能改文件（文件才是权威）
    proto["thresholds"]["pass"]["rank_ic"] = 9.99
    again = load(proto["protocol_id"])
    assert again["thresholds"]["pass"]["rank_ic"] == 0.020
    assert again["thresholds"]["pass"]["capacity_med_amount_min"] == 10_000_000


def test_threshold_override_numeric_only_and_keys_cannot_vanish(research_root, market_db):
    proto = register(
        _draft(thresholds={"pass": {"rank_ic": 0.05}}), db_path=market_db)
    t = proto["thresholds"]
    assert t["pass"]["rank_ic"] == 0.05           # 覆盖生效
    assert t["pass"]["icir"] == 0.30              # 未覆盖的默认值仍在
    assert t["weak"]["rank_ic"] == 0.010          # 另一组不受影响
    # embargo 表达式在登记时求值：max(5, 20) + 1
    assert t["embargo_days"] == 21

    with pytest.raises(ProtocolInvalid):
        register(_draft(thresholds={"pass": {"rank_ic_typo": 0.1}}), db_path=market_db)
    with pytest.raises(ProtocolInvalid):
        register(_draft(thresholds={"pass": {"rank_ic": "0.1"}}), db_path=market_db)


def test_resolve_thresholds_does_not_mutate_default_module():
    resolve_thresholds({"pass": {"rank_ic": 1.23}}, 10)
    assert protocol_mod.DEFAULT_THRESHOLDS["pass"]["rank_ic"] == 0.020
    assert protocol_mod.DEFAULT_THRESHOLDS["embargo_days"] == "max(label_horizon, 20) + 1"


# ── canonical hash ─────────────────────────────────────────────────────────
def test_canonical_hash_is_stable_and_sensitive():
    d = _draft()
    assert canonical_hash(d) == canonical_hash(dict(d))
    changed = _draft(hypothesis="另一句话")
    assert canonical_hash(d) != canonical_hash(changed)
    # 元数据不进哈希（registered_at 由 preregistry 对照兜底）
    assert canonical_hash(d) == canonical_hash({**d, "registered_at": "2000-01-01T00:00:00"})


# ── 封存日冻结 ─────────────────────────────────────────────────────────────
def test_holdout_lock_date_frozen_even_as_calendar_grows(research_root, market_db):
    proto = register(_draft(), db_path=market_db)
    lock = date.fromisoformat(proto["holdout_lock_date"])
    # 20 个交易日 ⇒ int(20*0.8)=16 ⇒ _DATES[16]
    assert lock == date.fromisoformat(_DATES[16])

    # 往库里追加 100 个更晚的交易日，并把 today 往后推：重算必然变晚
    con = sqlite3.connect(market_db)
    extra = [( "000001", (date(2024, 2, 1) + timedelta(days=i)).isoformat(), 10.0)
             for i in range(100)]
    con.executemany("INSERT INTO stock_daily_qfq VALUES (?,?,?)", extra)
    con.commit()
    con.close()
    recomputed = compute_holdout_lock_date(market_db, today=date(2025, 1, 1))
    assert recomputed > lock

    # 但协议文件里的锁永不重算
    again = load(proto["protocol_id"])
    assert again["holdout_lock_date"] == proto["holdout_lock_date"]


def test_holdout_date_from_db_ignores_close_zero(market_db):
    lock = compute_holdout_lock_date(market_db)
    # close=0 的 2024-01-01 不得进入日历（否则索引会整体前移一位）
    assert lock == date.fromisoformat(_DATES[16])


def test_missing_market_db_refuses_registration(research_root, tmp_path):
    with pytest.raises(HoldoutUnavailable):
        register(_draft(), db_path=tmp_path / "nope.db")
    assert not (research_root / "protocols").exists() or not list(
        (research_root / "protocols").glob("*.json"))
    # ⛔ 拒绝登记 = 登记簿也不能留半条（先算锁日期，再 append）。
    # 严格版：register 在 compute 之前只构造 Preregistry 对象、不写盘 ⇒ 文件必须不存在。
    assert not (research_root / "preregistry.jsonl").exists()
    assert not (research_root / "preregistry.chainhash").exists()


def test_default_market_db_is_resolved_at_call_time(research_root, market_db, monkeypatch):
    monkeypatch.setenv("FINAGENT_MARKET_DB", str(market_db))
    assert compute_holdout_lock_date() == date.fromisoformat(_DATES[16])


def test_embargo_must_be_positive_int(research_root, market_db):
    for bad in (0, -1, 1.5, "21"):
        with pytest.raises(ProtocolInvalid):
            register(_draft(thresholds={"embargo_days": bad}), db_path=market_db)


def test_folds_must_match_the_gate_exactly(research_root, market_db):
    # 计划 2、闸 3 ⇒ 不一致
    with pytest.raises(ProtocolInvalid):
        register(_draft(folds={"train_days": 250, "test_days": 60,
                               "step_days": 60, "min_test_folds": 2}),
                 db_path=market_db)
    # 计划 4、闸 3 ⇒ 也不一致（⛔ 不是「多留几个 fold 就随便」）
    with pytest.raises(ProtocolInvalid):
        register(_draft(folds={"train_days": 250, "test_days": 60,
                               "step_days": 60, "min_test_folds": 4}),
                 db_path=market_db)
    # 两边同时改成 2 才自洽（判据不是硬编码 3）
    proto = register(_draft(folds={"train_days": 250, "test_days": 60,
                                   "step_days": 60, "min_test_folds": 2},
                            thresholds={"min_test_folds": 2}),
                     db_path=market_db)
    assert proto["folds"]["min_test_folds"] == 2
    assert proto["thresholds"]["min_test_folds"] == 2


def test_caller_cannot_supply_a_different_lock(research_root, market_db):
    with pytest.raises(ProtocolInvalid):
        register(_draft(holdout_lock_date="2030-01-01"), db_path=market_db)


# ── 篡改检测 ───────────────────────────────────────────────────────────────
def test_tamper_one_char_is_detected(research_root, market_db):
    proto = register(_draft(), db_path=market_db)
    path = research_root / "protocols" / f"{proto['protocol_id']}.json"
    raw = path.read_text(encoding="utf-8")
    assert '"rank_ic":0.02' in raw
    path.write_text(raw.replace('"rank_ic":0.02', '"rank_ic":0.03', 1),
                    encoding="utf-8", newline="\n")
    with pytest.raises(ProtocolTampered):
        load(proto["protocol_id"])


def test_registered_at_tamper_is_caught_by_preregistry(research_root, market_db):
    """registered_at 不在 canonical hash 里 —— 靠 preregistry 条目逐字段对照。"""
    proto = register(_draft(), db_path=market_db)
    path = research_root / "protocols" / f"{proto['protocol_id']}.json"
    raw = path.read_text(encoding="utf-8")
    tampered, n = re.subn(r'"registered_at":"[^"]*"',
                          '"registered_at":"2000-01-01T00:00:00+00:00"', raw, count=1)
    assert n == 1
    path.write_text(tampered, encoding="utf-8", newline="\n")
    with pytest.raises(ProtocolTampered):
        load(proto["protocol_id"])


def test_load_dir_is_the_research_root_not_protocols_dir(research_root, market_db):
    proto = register(_draft(), db_path=market_db)
    # 契约：dir = research 根目录
    assert load(proto["protocol_id"], dir=research_root)["protocol_id"] == proto["protocol_id"]
    # 传 protocols/ 本身 ⇒ 拼成 protocols/protocols/... ⇒ 找不到（⛔ 不猜另一条路）
    with pytest.raises(ProtocolNotFound):
        load(proto["protocol_id"], dir=research_root / "protocols")


def test_protocol_file_is_canonical_json(research_root, market_db):
    proto = register(_draft(), db_path=market_db)
    raw = (research_root / "protocols" / f"{proto['protocol_id']}.json").read_text(
        encoding="utf-8")
    doc = json.loads(raw)
    assert doc["canonical_hash"] == canonical_hash(doc)
    assert raw.endswith("\n")
    # 紧凑分隔：键/值之间没有 ', ' 或 ': '（正文自由文本里的空格不算）
    assert '", "' not in raw and '": ' not in raw
