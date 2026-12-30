# -*- coding: utf-8 -*-
"""日线补拉的**状态机**必须把「未取 / 失败 / 确无 / 已作废」分开（账本 `#127`② / 用户裁决 `A-4`）。

## 缺陷的形状

`_daily_backfill_progress.last_date` **一列兼职三件事**：日期、进度、错误码。
跳过判据是 `WHERE last_date >= ?`（**字符串序**）⇒ 任何非日期值都排在 ISO 日期**之后**
⇒ 一律被当成「已完成」。

⭐ **而真问题在语义**：那一列**分不开**下面这些 ——
「还没取过」「取了但失败了」「源端明说没有」「已经取到了」「标的不存在了」。

## 本文件钉六条

| # | 断言 |
|---|---|
| ① | ⭐ **六个态每一个都可达**（⛔ 一个恒返回同一个态的分类器会在这里红）|
| ② | ⭐⭐ **核心**：改前写的那些 `'empty'` **不许**被悄悄折进 `FAILED` 或 `CONFIRMED_EMPTY` |
| ③ | ⚠ **单向证据**：`bars_elsewhere=True` ⇒ 升成 `FAILED`；⛔ 但 `False` **什么都不许推出** |
| ④ | 优先序：`RETIRED` 压过一切（⭐ 连 `FETCHED` 也压）|
| ⑤ | ⛔ **零行为变更** —— `get_pending_stocks` 的查询与 `classify` 无关（它还没被接上）|
| ⑥ | ⭐ 普查是**只读**的，且表不存在时**不抛**（⛔ 普查工具不该变成新的故障点）|

## ⭐⭐ 判据自证（准则：拿已知坏样本喂一遍，证明它真的会红）

`test_the_criterion_rejects_known_bad_classifiers` **故意拿三个「看起来合理」的
坏分类器**去喂同一条判据 ⇒ ⭐ **每一个都必须让它红**。⛔ 只写「正确实现通过」的
测试是单向的（它对「放松」方向失明）。
"""
from __future__ import annotations

import pathlib
import sqlite3

import pytest

from src.data.backfill_state import (
    ALL_STATES, CONFIRMED_EMPTY, FAILED, FETCHED, LEGACY_AMBIGUOUS, PENDING, RETIRED,
    census, classify, looks_like_date,
)

# ⭐ 这三种取值是**真库实测**来的（2026-09-26，`_daily_backfill_progress` 6560 行
#   **恰好**只有这三种）—— ⛔ 不是我编的样例：
_REAL_EMPTY = "empty"      # × 6027   ← ⚠ 改前那版把【失败】与【确无】都写成它
_REAL_COMPACT_A = "20260807"  # × 532
_REAL_COMPACT_B = "20260729"  # × 1


# ── ① ⭐ 六个态【逐个可达】（⛔ 这条挡得住「恒返回单一态」的分类器）────────
@pytest.mark.parametrize("kw,expect", [
    (dict(last_date=None, has_row=False), PENDING),                       # 未取
    (dict(last_date=_REAL_EMPTY, bars_elsewhere=True), FAILED),           # 失败（有独立证据）
    (dict(last_date="2026-09-26 10:00:00"), FETCHED),                     # 已取到（ISO）
    (dict(last_date=_REAL_COMPACT_A), FETCHED),                           # 已取到（紧凑）⭐
    (dict(last_date=_REAL_EMPTY), LEGACY_AMBIGUOUS),                      # ⭐ 分不出来
    (dict(last_date=_REAL_COMPACT_A, in_universe=False), RETIRED),        # 已作废
])
def test_every_state_is_reachable(kw, expect):
    got = classify(**kw)
    assert got == expect, "⚠ 输入 %r ⇒ 得到 %r，期望 %r" % (kw, got, expect)
    assert got in ALL_STATES


def test_all_six_states_are_covered_by_the_params_above():
    """⭐ 反向的一半：上表**必须**把 `ALL_STATES` 全盖住。

    ⚠ 若有人往 `ALL_STATES` 里加第七个态却没人能进得去，本条会红
    —— ⭐ 那正是本仓「判据可被空满足 / 恒空的类」要挡的东西。
    """
    covered = {PENDING, FAILED, FETCHED, LEGACY_AMBIGUOUS, RETIRED}
    missing = set(ALL_STATES) - covered - {CONFIRMED_EMPTY}
    assert not missing, "⚠ 这些态没有任何输入能到达：%r" % sorted(missing)
    # ⚠ `CONFIRMED_EMPTY` 单独说明：**今天没有任何【存量值】能证明它**
    #   —— 改前那版把「失败」与「确无」合并了 ⇒ 见 ②。
    assert CONFIRMED_EMPTY in ALL_STATES


# ── ② ⭐⭐ 核心：`'empty'` **不许**被悄悄折进任何一边 ────────────────────
def _assert_no_silent_fold(cls_fn, *, expect_silent_fold_raises=True):
    """本条判据的**内核**（⚠ 单独抽出来，好让自证能拿坏分类器喂它）。"""
    got = cls_fn(_REAL_EMPTY)          # 无独立证据
    assert got == LEGACY_AMBIGUOUS, (
        "⛔ `%r` 被分成了 `%s`。\n"
        "   ⚠ 折成 `%s`（确无）⇒ ⭐ **实测可证伪**：6027 个里有 **969 个在 "
        "`stock_daily` 里【有】日线数据** ⇒ 对它们「确无」是假的。\n"
        "   ⚠ 折成 `%s`（失败）⇒ ⚠ 那等于**替用户做了那个运维决定**"
        "（6000+ 标的的重拉），而用户明写那是【要裁的】。\n"
        "   ⇒ ⭐ 两种折叠都是【无声地替人做决定】，必须保持「分不出来」这个输出。"
        % (_REAL_EMPTY, got, CONFIRMED_EMPTY, FAILED))
    return got


def test_legacy_empty_is_not_folded_into_either_side():
    _assert_no_silent_fold(classify)


def test_the_fold_criterion_rejects_known_bad_classifiers():
    """⭐ **判据自证**（⛔ 不是「正确实现通过」那种单向断言）。

    拿**三个「看起来合理」的坏分类器**喂同一条判据 ⇒ ⭐ **每一个都必须让它红**。
    ⚠ 若本条全绿而上面那条也绿，说明判据**真的有区分力**；若本条红，
    说明判据是**恒真**的（本仓「判据可被空满足」）。
    """
    bads = {
        "折成确无（最常见的那个错）":
            lambda ld, **kw: CONFIRMED_EMPTY if ld == _REAL_EMPTY else classify(ld, **kw),
        "折成失败（想让人重试）":
            lambda ld, **kw: FAILED if ld == _REAL_EMPTY else classify(ld, **kw),
        "折成未取（当成没取过）":
            lambda ld, **kw: PENDING if ld == _REAL_EMPTY else classify(ld, **kw),
    }
    tripped = []
    for name, bad in bads.items():
        with pytest.raises(AssertionError):
            _assert_no_silent_fold(bad)
        tripped.append(name)
    assert len(tripped) == 3, "⚠ 有坏分类器【没】让判据红 ⇒ 判据是空的：%r" % tripped
    # ⚠ 反向：**正确的那个必须通过** ⇒ 否则判据恒红（那也没用）
    assert _assert_no_silent_fold(classify) == LEGACY_AMBIGUOUS


# ── ③ ⚠ 单向证据：只许【升】成 FAILED，⛔ 不许往「确无」降 ───────────────
def test_independent_evidence_upgrades_to_failed():
    assert classify(_REAL_EMPTY, bars_elsewhere=True) == FAILED, (
        "⚠ 同库另一张表里【有】该标的的日线数据 ⇒ 「源端明说没有」被证伪 ⇒ 只能是失败")


def test_absent_evidence_proves_nothing():
    """⚠⚠ 本条是本模块**最容易被误用**的那个方向的守门人。

    `bars_elsewhere=False` ⇒ ⭐ **什么都不能推出** —— 那说明**我们还没取到**，
    ⛔ **不等于「世上没有」**（本仓「代理量会**双向错**」：只许用它证伪，⛔ 不许用它确证）。
    """
    got = classify(_REAL_EMPTY, bars_elsewhere=False)
    assert got == LEGACY_AMBIGUOUS, (
        "⛔ `bars_elsewhere=False` 被当成了「确无」的**证据** ⇒ 得 %r。\n"
        "   ⭐ 没有数据【不能】推出「世上没有」—— 它只说明我们自己还没取到。" % got)
    assert got != CONFIRMED_EMPTY


# ── ④ 优先序：RETIRED 压过一切 ────────────────────────────────────────
@pytest.mark.parametrize("ld", [_REAL_COMPACT_A, "2026-09-26", _REAL_EMPTY, None, "怪值"])
def test_retired_dominates_everything(ld):
    """⭐ 「作废」解释了「为什么没有数据」⇒ 它压过其它一切判断。

    ⚠ 若优先序反过来（先看 `last_date`），一个**已退市**但**有旧日期**的标的
    会被判成 `FETCHED` ⇒ ⭐ **永远留在「已完成」里**，而它其实已经不该再被期待。
    """
    assert classify(ld, in_universe=False) == RETIRED


# ── ⑤ ⛔ 零行为变更：查询侧一个字都没动 ───────────────────────────────
def test_the_query_side_is_untouched_this_round():
    """⭐ `A-4` 是**分两步**的：本轮**只定义状态机**，⛔ 不重跑、⛔ 不改查询。

    ⚠ 判据取**形状**：那个查询（以及那句「我加过又撤回了」的注释）必须原样在。
    ⚠ 也断言 `backfill_daily.py` **没有** import 本模块 —— ⭐ 一旦接上，
    行为就变了（那是第二步 / 要裁的事），本条会红，提醒改的人**这是有意跨线的**。
    """
    t = (pathlib.Path(__file__).resolve().parent.parent
         / "scripts" / "backfill_daily.py").read_text(encoding="utf-8")
    assert '"SELECT code FROM _daily_backfill_progress WHERE last_date >= ?"' in t, (
        "⛔ 查询侧被改了 ⇒ ⚠ 那会把全部 6560 个标的重拉（我已栽过一次，见 `#127`）")
    assert "我加过一次，又撤回了" in t, "⚠ 那句「撤回」的说明没了 ⇒ 下一个人会再犯一次"
    assert "backfill_state" not in t, (
        "⚠ `backfill_daily.py` 接上了状态机 ⇒ ⭐ **行为变了**（那是 `A-4` 第二步的事）"
        "—— 若这是有意的，请把本断言连同它的理由一起改掉，⛔ 别只是删。")


# ── ⑥ ⭐ 普查只读 + 表不存在不抛 ──────────────────────────────────────
def _mk(tmp_path):
    p = tmp_path / "ml.db"
    c = sqlite3.connect(str(p))
    c.execute("CREATE TABLE stock_daily (code TEXT, date TEXT)")
    c.execute("CREATE TABLE _daily_backfill_progress (code TEXT PRIMARY KEY, last_date TEXT)")
    c.executemany("INSERT INTO stock_daily VALUES (?,?)", [("A3", "20260807"), ("A4", "20260729")])
    c.executemany("INSERT INTO _daily_backfill_progress VALUES (?,?)", [
        ("A1", _REAL_EMPTY),        # ⚠ 无独立证据 ⇒ 分不出来
        ("A2", _REAL_EMPTY),        # 无
        ("A3", _REAL_EMPTY),        # ⭐ stock_daily 里有 A3 ⇒ 升成失败
        ("A4", _REAL_COMPACT_A),    # 已取到
    ])
    c.commit(); c.close()
    return p


def test_census_counts_and_never_writes(tmp_path):
    p = _mk(tmp_path)
    before = p.read_bytes()
    got = census(p)
    assert p.read_bytes() == before, "⛔ 普查改了库 ⇒ ⚠ 它不再是只读的"
    assert got["__total__"] == 4
    assert got[LEGACY_AMBIGUOUS] == 2, "⚠ 分不出来的应当只有 A1/A2：%r" % got
    assert got[FAILED] == 1, "⚠ A3 有独立证据 ⇒ 应当是失败：%r" % got
    assert got[FETCHED] == 1
    assert got["__universe_provided__"] is False, (
        "⚠ 没给宇宙时要显式标出来 ⇒ ⛔ 别让「没查」与「查了、是 0」看起来一样")


def test_census_says_so_when_it_could_not_look(tmp_path):
    """⭐ 表不存在 ⇒ ⛔ **不抛**，且 `__total__=0` 让调用方**能区分**
    「表是空的」与「表根本不在」（⚠ 本仓：静默失败与正常不可区分 = 最坏的一种）。"""
    p = tmp_path / "empty.db"
    sqlite3.connect(str(p)).close()
    got = census(p)
    assert got["__total__"] == 0 and all(got[s] == 0 for s in ALL_STATES)


def test_looks_like_date_accepts_both_real_formats():
    """⚠ 真库那一列**三种格式并存** ⇒ ⭐ 只认 ISO 会把「已完成」判成 0（一次全量重拉）。"""
    for v in (_REAL_COMPACT_A, _REAL_COMPACT_B, "2026-09-26", "2026-09-26 10:00:00"):
        assert looks_like_date(v), "⚠ %r 是真库里存在的形状，必须认" % v
    for v in (_REAL_EMPTY, "unknown", "", None, "abc", "not-a-date"):
        assert not looks_like_date(v), "⚠ %r 不是日期，⛔ 不许认" % v
