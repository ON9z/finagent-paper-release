# -*- coding: utf-8 -*-
"""观察层「静默丢一天」两道防线 (2026-09-20, 证据: docs/evidence-20260920-sentiment-coverage.md §4)。

## 缺陷 A —— 写入日期取自 `MAX(源表)` 而不是「今天」

`record_sentiment_observation` / `record_seal_quality_observation` /
`record_daban_opportunity_observation` 三个写者原先**无参**调用底层函数, 日期于是落到
`MAX(trade_date) FROM limitup_pool_ths`(或 `MAX(date) FROM stock_daily`)。

实测后果(09-15): THS 数据 22:38 才落库, 而 18:30 的作业读到 `MAX`=09-14 ⇒
**把 09-14 那一行重写了一遍**(幂等 `INSERT OR REPLACE`)、返回 `True`、调度器记 `ok`。
等数据到位时当天已无第二次运行 ⇒ **09-15 的观察永久丢失, 而状态是 ok**。
两张观察表自建成起只有 4 天数据。

## 缺陷 B —— 写失败被吞, 上抛渠道被堵死

三个 `record_*` 各自 `except Exception as e: logger.warning(...); return False`。
实测(`web_server.stdout.2026-09-16.log`)三连 `database is locked` + `skip, skip, skip`,
而 `scheduler_state.json` 记 `zzshare_semantic.status="ok"`、**notifier 永不发送**。
对照: 同一小时同一现象, `factor_pnl` **上抛**了(web_server.py:2591/2599, 注释写明
「上抛→scheduler 记 failed(不再像旧版吞掉被误记 ok)」)⇒ 仓里存在两套矛盾策略。

## 本文件守的**类别**(不是某个写法的形状)

  ① 「as-of 日不是今天」 ⇒ 必须上抛, 且**不得**把昨天那行重写掉
  ② 「写失败(锁/DB 错)」 ⇒ 必须上抛, 不得 return False

★ 自证规矩(`work-style-guard-must-fail-on-known-bad`): 这两类断言必须能在**修复前**的
  代码上 FAIL。跑 `scripts/_verify_observation_guard.py` —— 它把 `git show HEAD:` 的旧版
  `short_term_sentiment.py` 喂给**同一批断言**(经 `FINAGENT_STS_MODULE` 注入), 实测 FAIL。

⚠ 本文件**绝不**碰生产库(`<EXCLUDED_DATA_ROOT>\\database\\market_data.db`, 10.85 GB)。所有
  库都是 `tmp_path` 下的小库 —— 见 `tests/test_backup_space_and_vacuum.py` 的事故记录。
"""
from __future__ import annotations

import importlib.util
import os
import sqlite3
import sys
from types import SimpleNamespace

import pytest

from src.utils.errors import DataNotAvailableError

_TODAY = "2026-09-15"      # 事故当天: 交易日, THS 数据 22:38 才到
_PREV = "2026-09-14"       # 当时 MAX(trade_date) 指向的那一天


# ── 被测模块(可被「已知坏版本」替换) ────────────────────────────────────────

def _mod():
    """被测模块。默认 = 仓库当前实现。

    环境变量 `FINAGENT_STS_MODULE` 指向某个文件时, 改为从该文件加载 —— 这是把
    **修复前的旧版本**喂给同一批断言的唯一入口(见 `scripts/_verify_observation_guard.py`)。
    """
    alt = os.environ.get("FINAGENT_STS_MODULE")
    if not alt:
        from src.analysis import short_term_sentiment as m
        return m
    spec = importlib.util.spec_from_file_location("_sts_variant", alt)
    m = importlib.util.module_from_spec(spec)
    sys.modules["_sts_variant"] = m
    spec.loader.exec_module(m)
    return m


def _pin_today(monkeypatch, m, day: str) -> None:
    """钉住「今天」。旧版没有 `_today()`(raising=False ⇒ 只加属性不生效), 于是它会落到
    `MAX(源表)` —— 正是要抓的那个行为。"""
    monkeypatch.setattr(m, "_today", lambda: day, raising=False)


# ── 小库 fixture ─────────────────────────────────────────────────────────

def _make_db(tmp_path, *, ths_days, sd_days):
    """造一个小库, 只含被观察层读到的最小 schema/数据。**不碰生产库。**"""
    p = tmp_path / "obs.db"
    c = sqlite3.connect(str(p))
    c.execute("CREATE TABLE limitup_pool_ths (trade_date TEXT, code TEXT, name TEXT, "
              "limit_up_time TEXT, seal_money REAL, continue_day_cnt INTEGER, "
              "limit_up_reason TEXT, is_st INTEGER, is_new INTEGER)")
    c.execute("CREATE TABLE stock_daily (date TEXT, code TEXT, close REAL)")
    for d in ths_days:
        for i, (t, sm, cnt) in enumerate(
                [("09:33", 1.2e8, 1), ("10:15", 3.0e7, 2), ("14:20", 5.0e7, 3)]):
            c.execute("INSERT INTO limitup_pool_ths VALUES (?,?,?,?,?,?,?,?,?)",
                      (d, f"60000{i}", f"股{i}", t, sm, cnt, "测", 0, 0))
    for d in sd_days:
        for i in range(3):
            c.execute("INSERT INTO stock_daily VALUES (?,?,?)", (d, f"60000{i}", 10.0 + i))
    c.commit()
    c.close()
    return str(p)


@pytest.fixture
def db_before_ths_arrives(tmp_path, monkeypatch):
    """**09-15 的现场**: 源表里只有 09-14, 没有 09-15。as-of 日 = 09-15。"""
    m = _mod()
    monkeypatch.setattr(m, "DB", _make_db(tmp_path, ths_days=[_PREV], sd_days=[_PREV]))
    _pin_today(monkeypatch, m, _TODAY)
    return m


@pytest.fixture
def db_ready(tmp_path, monkeypatch):
    """源数据已就位: 09-15 在两张源表里都有。"""
    m = _mod()
    monkeypatch.setattr(m, "DB", _make_db(tmp_path, ths_days=[_PREV, _TODAY],
                                          sd_days=[_PREV, _TODAY]))
    _pin_today(monkeypatch, m, _TODAY)
    return m


def _rows(m, sql):
    c = sqlite3.connect(m.DB)
    try:
        return c.execute(sql).fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        c.close()


_WRITERS = ("record_seal_quality_observation",
            "record_daban_opportunity_observation",
            "record_sentiment_observation")


# ── 防线①: as-of 日不是今天 ⇒ 上抛, 且不许重写昨天 ────────────────────────

@pytest.mark.parametrize("fn_name", _WRITERS)
def test_writer_raises_when_asof_day_has_no_source_data(db_before_ths_arrives, fn_name):
    """**核心用例**: 源表还没到今天就跑 ⇒ 必须上抛, 不能拿 MAX 顶替。

    修复前: 三个写者都会**静默写 09-14** 并 `return True`(调度器于是记 ok)
    ⇒ 这条断言 FAIL —— 这正是 09-15 丢观察的机制。
    """
    m = db_before_ths_arrives
    with pytest.raises(DataNotAvailableError) as ei:
        getattr(m, fn_name)()
    assert _TODAY in str(ei.value), "错误信息必须点名 as-of 日, 否则排障时看不出丢的是哪天"


def test_seal_quality_writer_does_not_overwrite_previous_day(db_before_ths_arrives):
    """**核心用例**: 上抛之外, **不得**留下任何 09-14 的观察行。

    修复前这里是 `INSERT OR REPLACE ... date=2026-09-14` ——
    「今天没写成」被伪装成「昨天重写成功」, 库里看不出来, 只有比对日期才知道。
    """
    m = db_before_ths_arrives
    with pytest.raises(DataNotAvailableError):
        m.record_seal_quality_observation()
    got = _rows(m, "SELECT date FROM observation_seal_quality")
    assert got == [], f"源表没有 {_TODAY}, 却写进了观察行: {got}"


def test_daban_writer_does_not_overwrite_previous_day(db_before_ths_arrives):
    m = db_before_ths_arrives
    with pytest.raises(DataNotAvailableError):
        m.record_daban_opportunity_observation()
    got = _rows(m, "SELECT DISTINCT date FROM observation_daban_opportunity")
    assert got == [], f"源表没有 {_TODAY}, 却写进了观察行: {got}"


def test_sentiment_writer_does_not_write_fabricated_row(db_before_ths_arrives):
    """`stock_daily` 没有 as-of 日 ⇒ 上抛。

    ⚠ 这里是**两个缺陷叠加**才会被看见: `get_sentiment_cycle(d)` 对一个没有数据的日期
    **不返回 {}** —— 它拿空涨停池算出 `n_limit=0` 的周期(落进「冰点期/退潮期」),
    `sentiment_temperature` 于是返回一行**全 0 的伪造观察**。所以写者必须自己在源表上
    验「as-of 日真存在」, 只靠 `if not data: return False` 是拦不住的。
    """
    m = db_before_ths_arrives
    with pytest.raises(DataNotAvailableError):
        m.record_sentiment_observation()
    got = _rows(m, "SELECT date, temperature FROM observation_sentiment")
    assert got == [], f"源表没有 {_TODAY}, 却写进了(可能是伪造的)观察行: {got}"


# ── 防线①反面: 数据到位时正常落库, 且日期就是 as-of 日 ────────────────────

@pytest.mark.parametrize("fn_name,table", [
    ("record_seal_quality_observation", "observation_seal_quality"),
    ("record_daban_opportunity_observation", "observation_daban_opportunity"),
    ("record_sentiment_observation", "observation_sentiment"),
])
def test_writer_writes_asof_day_when_data_present(db_ready, fn_name, table):
    """数据到位 ⇒ 返回 True, 且落库日期 == as-of 日(**不是** MAX 那天)。"""
    m = db_ready
    assert getattr(m, fn_name)() is True
    got = {r[0] for r in _rows(m, f"SELECT date FROM {table}")}
    assert got == {_TODAY}, f"{table} 落库日期 {got} != as-of 日 {_TODAY}"


def test_explicit_target_date_is_honoured(db_ready):
    """显式传日期(= 回补路径, 证据 §7.4 的两条命令)必须按传入日落库。"""
    m = db_ready
    assert m.record_seal_quality_observation(_PREV) is True
    got = {r[0] for r in _rows(m, "SELECT date FROM observation_seal_quality")}
    assert got == {_PREV}


# ── 防线②: 写失败必须上抛(不许 return False 静默) ────────────────────────

class _LockedAtWrite:
    """真连接, 但**任何写语句/commit 都炸** `database is locked` —— 09-16 的现场。

    读路径(presence 检查)照常通过, 于是失败点精确落在 INSERT 上, 而不是被
    「源数据缺失」提前挡掉 ⇒ 测的是防线②本身, 不是防线①。
    """

    def __init__(self, real):
        self._c = real

    def execute(self, sql, *a):
        if str(sql).strip().upper().startswith(("INSERT", "REPLACE", "CREATE", "UPDATE")):
            raise sqlite3.OperationalError("database is locked")
        return self._c.execute(sql, *a)

    def commit(self):
        raise sqlite3.OperationalError("database is locked")

    def close(self):
        return self._c.close()

    def __getattr__(self, n):
        return getattr(self._c, n)


@pytest.fixture
def db_locked_on_write(db_ready, monkeypatch):
    """源数据齐全, 只有**写**会撞锁(模拟 18:30 四件重活抢一个 SQLite)。"""
    m = db_ready
    real_connect = sqlite3.connect
    monkeypatch.setattr(
        m, "sqlite3",
        SimpleNamespace(connect=lambda *a, **k: _LockedAtWrite(real_connect(*a, **k))))
    return m


@pytest.mark.parametrize("fn_name", _WRITERS)
def test_write_failure_propagates(db_locked_on_write, fn_name):
    """**核心用例**: 落库抛错 ⇒ 必须原样传播到调用方。

    修复前三个写者都 `except Exception: logger.warning; return False`
    ⇒ `web_server.py:1946` 的外层 `except` **永不触发** ⇒ notifier 不发、
    `scheduler_state.json` 记 `ok` ⇒ 这条断言 FAIL。
    """
    m = db_locked_on_write
    with pytest.raises(sqlite3.OperationalError):
        getattr(m, fn_name)()


def test_no_false_ok_from_swallowed_exception(db_locked_on_write):
    """上抛的另一面: 不能既抛又留下「看起来成功」的观察行 / 返回值 `True`。

    修复前它 `return False`(外层读成 `skip`), 调度器记 ok —— 「skip」这个词在
    `scheduler_state.json` 里根本不存在, 所以从状态面完全看不见。
    """
    m = db_locked_on_write
    with pytest.raises(sqlite3.OperationalError):
        m.record_seal_quality_observation()
    assert _rows(m, "SELECT date FROM observation_seal_quality") == []


# ── 覆盖性: 新增写者必须一并纳入本守卫 ───────────────────────────────────

def test_every_writer_is_covered_by_this_file():
    """**类别守卫(结构)**: 模块里每个 `record_*` 写者都必须在本文件被断言过。

    为什么需要它: 上面两条断言只覆盖**今天存在的三个**写者。将来加第 4 个写者时,
    如果没人记得把它加进 `_WRITERS`, 本文件会**静默漏掉它**(= 守卫退化)。
    这里用「名单必须相等」把漏接变成**红灯**, 而不是靠人记得。

    ⚠ 这不是在守某个写法的形状 —— 守的是「观察层写者必须全部受日期/上抛纪律约束」
    这个**类别**。所以它只比函数名集合, 不检查函数体长什么样。
    """
    import ast
    import re

    m = _mod()
    src = open(m.__file__, encoding="utf-8").read()
    writers = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.FunctionDef) and re.match(r"^record_\w+", node.name):
            writers.add(node.name)
    assert writers == set(_WRITERS), (
        "short_term_sentiment.py 的写者名单变了, 本守卫文件需要同步:\n"
        f"  模块里: {sorted(writers)}\n  本文件: {sorted(_WRITERS)}")
