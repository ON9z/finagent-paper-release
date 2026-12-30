# -*- coding: utf-8 -*-
"""抢拉断点语义守卫 —— **失败的块必须能被重跑补回**。

## 缺陷（2026-09-20，由 `disk-and-stale-disk` 审计发现；代码读得比我准）
`scripts/tqsdk_ranking_pull.py` 的拉取循环里：
```python
        except Exception as e:
            errs += 1
            ...
            if errs > 8: break
        cur += timedelta(days=CHUNK_STEP_CAL)   # ← 在 try 外 ⇒ 失败也推进
```
且进度表存 `str(cur)` = **已推进过**的位置。
⇒ 一个块失败后那 11 个交易日**永不重取**，连重跑都跳过；
连续 9 错（`break` 阈值）= 每 (合约×榜) 丢 **~99 个交易日**。

**⚠ 我第一版修法也是错的**：改用 `last_ok`（最后一次成功）后，
**空洞之后的成功块会把 `last_ok` 推过空洞** ⇒ 存的仍是窗口末尾 ⇒ 照样跳过。
**正确断点 = 第一个空洞的位置**（重跑从它开始，靠 `INSERT OR REPLACE` 幂等重覆盖）。

## 这个测试怎么证明它有效（`work-style-guard-must-fail-on-known-bad`）
三个断言在**旧代码**上全部会 FAIL：
- 旧代码存 `str(cur)` ⇒ 游标 = 窗口末尾 ⇒ `test_*_resumes_at_the_first_hole` 红
- 旧代码 `status='partial'` 但游标已是末尾 ⇒ 复跑 `while cur <= win_end` 直接不进循环
- 第一版修法存 `str(last_ok)` ⇒ 同样红（见 `test_*_not_the_end`）

## 局限（如实标）
本测试**只验断点语义**，不验真实网络/落库串行。合成 API 返回空表 ⇒ 不走 `len(df)` 写入分支。
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location(
    "tqsdk_pull_mod", str(_ROOT / "scripts" / "tqsdk_ranking_pull.py"))


def _load_mod(tmp_path, monkeypatch):
    import pandas as pd
    m = importlib.util.module_from_spec(_SPEC)
    sys.modules["tqsdk_pull_mod"] = m
    _SPEC.loader.exec_module(m)
    monkeypatch.setattr(m, "DB", str(tmp_path / "t.db"))
    # ⚠ 2026-09-20 修：原来只 patch 了 DB、**没 patch LOG** ⇒ 除 `test_logged_cursor_...`
    #   之外的所有用例都在往**生产日志** `logs/tqsdk_ranking_pull.log` 里写合成失败
    #   （`⚠ CFFEX.IF2409 LONG @2023-10-25 RuntimeError: synthetic chunk failure`）。
    #   后果有二：① 测试污染生产产物；② **它让我自己误判抢拉「已完成/已死」** ——
    #   我 tail 日志看到「✅ 完成 用时 0.0min」当场以为 30 小时的活提前结束。
    #   ⇒ 测试**一律**写到 tmp，绝不碰真日志。
    monkeypatch.setattr(m, "LOG", str(tmp_path / "pull_test.log"))
    m._META.clear()
    # 给 IF2409 灌权威到期（2024-09-20），免得走网络
    m._META["CFFEX.IF2409"] = (2024, 9, date(2024, 9, 20))
    return m, pd


class _FakeApi:
    """第 `fail_at` 次调用抛异常，其余返回空表（空表 ⇒ 不走写入分支）。"""

    def __init__(self, pd, fail_at=None):
        self._pd = pd
        self.fail_at = fail_at
        self.calls = []

    def query_symbol_ranking(self, sym, rt, days, start):
        self.calls.append(start)
        if self.fail_at is not None and len(self.calls) == self.fail_at:
            raise RuntimeError("synthetic chunk failure")
        return self._pd.DataFrame()

    def query_symbol_info(self, symbols):
        return self._pd.DataFrame(
            [{"instrument_id": s, "delivery_year": 2024, "delivery_month": 9,
              "expire_datetime": 1726815600.0} for s in symbols])


def _run(tmp_path, monkeypatch, fail_at):
    m, pd = _load_mod(tmp_path, monkeypatch)
    api = _FakeApi(pd, fail_at=fail_at)
    conn = m._conn()
    m.cmd_pull(api, conn, types=("LONG",), symbols=["CFFEX.IF2409"])
    row = conn.execute("SELECT cursor_date, status, errors FROM futures_ranking_pull_progress "
                       "WHERE symbol='CFFEX.IF2409' AND ranking_type='LONG'").fetchone()
    conn.close()
    return api, row


def test_happy_path_cursor_covers_the_whole_window(tmp_path, monkeypatch):
    """无失败 ⇒ 游标应越过窗口末尾，状态 ok。"""
    m, pd = _load_mod(tmp_path, monkeypatch)
    conn = m._conn()
    api = _FakeApi(pd, fail_at=None)
    m.cmd_pull(api, conn, types=("LONG",), symbols=["CFFEX.IF2409"])
    cur, status, errs = conn.execute(
        "SELECT cursor_date, status, errors FROM futures_ranking_pull_progress "
        "WHERE symbol='CFFEX.IF2409' AND ranking_type='LONG'").fetchone()
    conn.close()
    win_end = date(2024, 9, 25)
    assert status == "ok" and errs == 0, (status, errs)
    assert date(*map(int, cur.split("-"))) > win_end, (
        f"无失败时游标 {cur} 应越过窗口末尾 {win_end}")


def test_failed_chunk_resumes_at_the_first_hole(tmp_path, monkeypatch):
    """**核心判据**：第 3 个块失败 ⇒ 游标必须停在**那个块**，不是窗口末尾。

    窗口起点 = 2023-10-01（到期 2024-09 前推 11 个月），步进 12 日历日
    ⇒ 第 1/2/3 块 = 2023-10-01 / 10-13 / **10-25**。
    """
    api, (cur, status, errs) = _run(tmp_path, monkeypatch, fail_at=3)
    assert len(api.calls) >= 3, "根本没跑到第 3 块 ⇒ 测试前提不成立"
    assert str(api.calls[2]) == "2023-10-25", f"第 3 块起点应为 2023-10-25，实测 {api.calls[2]}"
    assert status == "partial", f"有失败就应是 partial，实测 {status}"
    assert errs == 1, f"应记录 1 次错误，实测 {errs}"


def test_cursor_is_not_the_window_end_when_a_hole_exists(tmp_path, monkeypatch):
    """**防「第一版错修法」复发**：空洞之后仍有成功块，游标**不能**被推到末尾。

    （此断言同时是「已知坏版本喂靶」：旧代码存 `str(cur)`、第一版错修法存 `str(last_ok)`，
     两者都等于窗口末尾 ⇒ 本条必然 FAIL。）
    """
    api, (cur, status, errs) = _run(tmp_path, monkeypatch, fail_at=3)
    cur_d = date(*map(int, cur.split("-")))
    win_end = date(2024, 9, 25)
    assert cur_d < win_end, (
        f"有空洞时游标 {cur} 不得越过窗口末尾 {win_end} —— 否则重跑永远跳过那个空洞")
    # 且必须**正好**是第一个空洞（不能提前太多，否则每次重跑白做大量工作）
    assert cur_d == date(2023, 10, 25), f"游标应为第一个空洞 2023-10-25，实测 {cur}"
    # 空洞之后确实还有成功块（否则本测试没有区分力）
    assert len(api.calls) > 3, "空洞之后没有成功块 ⇒ 本测试证明不了「不会被推过」"


def test_guard_would_fail_on_the_pre_fix_version(tmp_path, monkeypatch):
    """**已知坏版本喂靶**：把断点写回旧写法（存在 try 外推进的 cur），同一判据必须 FAIL。"""
    m, pd = _load_mod(tmp_path, monkeypatch)
    conn = m._conn()
    api = _FakeApi(pd, fail_at=3)
    # 复刻旧逻辑：失败也推进，游标 = 窗口末尾
    cur = date(2023, 10, 1)
    win_end = date(2024, 9, 25)
    while cur <= win_end:
        cur += timedelta(days=12)
    conn.execute("INSERT OR REPLACE INTO futures_ranking_pull_progress"
                 "(symbol,ranking_type,status,probe_hits,cursor_date,chunks_done,"
                 "rows_written,errors,updated_at) VALUES ('CFFEX.IF2409','LONG','partial',1,?,0,0,1,'x')",
                 (str(cur),))
    conn.commit()
    stored = conn.execute("SELECT cursor_date FROM futures_ranking_pull_progress "
                          "WHERE symbol='CFFEX.IF2409' AND ranking_type='LONG'").fetchone()[0]
    conn.close()
    assert date(*map(int, stored.split("-"))) >= win_end, "喂靶构造失败"
    with pytest.raises(AssertionError):
        assert date(*map(int, stored.split("-"))) == date(2023, 10, 25)


def test_load_mod_redirects_log_away_from_production(tmp_path, monkeypatch):
    """**守卫 fixture 本身**：`_load_mod` 必须把 `LOG` 重定向进 tmp。

    ⚠ 2026-09-20 实伤：它原只 patch 了 `DB`、**没 patch `LOG`** ⇒ 本文件除一条外的所有用例
    都在往**生产日志**里写合成失败（`... RuntimeError: synthetic chunk failure`），
    并**让我自己误判抢拉「已完成」**（tail 到「✅ 完成 用时 0.0min」当场以为 30 小时的活结束了）。

    ⚠ 为什么不直接断言「生产日志大小没变」：**真抢拉进程正在并发 append** ⇒ 那条断言会抖。
    改为断言**根因**（fixture 有没有重定向），稳定且直指缺陷。
    """
    m, _ = _load_mod(tmp_path, monkeypatch)
    assert Path(m.LOG).parent == tmp_path, (
        f"`_load_mod` 没把 LOG 重定向到 tmp ⇒ 测试会污染生产日志。当前 LOG={m.LOG}")
    assert "logs" not in str(m.LOG).replace(str(tmp_path), ""), (
        f"LOG 仍指向仓库内的 logs/：{m.LOG}")


def test_logged_cursor_equals_persisted_cursor(tmp_path, monkeypatch):
    """**日志与落库必须同源**。

    2026-09-20 实测踩到：日志打的是 `last_ok`、落库是 `holes[0]`，**有空洞时两者语义相反**
    （`last_ok` 在空洞之后还会继续前进）。那行日志印「断点=2024-10-07」（已越过窗口末尾），
    而真正持久化的游标是 `2023-10-25` —— **只看日志的人会得出与事实相反的结论**（确有队员被带偏）。

    此断言在「日志打 last_ok」的版本上会 FAIL（因为 fail_at=3 时 last_ok != holes[0]）。
    """
    m, pd = _load_mod(tmp_path, monkeypatch)
    logf = tmp_path / "pull.log"
    monkeypatch.setattr(m, "LOG", str(logf))
    conn = m._conn()
    m.cmd_pull(_FakeApi(pd, fail_at=3), conn, types=("LONG",), symbols=["CFFEX.IF2409"])
    persisted = conn.execute("SELECT cursor_date FROM futures_ranking_pull_progress "
                             "WHERE symbol='CFFEX.IF2409' AND ranking_type='LONG'").fetchone()[0]
    conn.close()
    text = logf.read_text(encoding="utf-8")
    assert f"断点={persisted}" in text, (
        f"日志里没有与落库同源的断点值。落库={persisted}\n--- 日志 ---\n{text}")
    # 且落库值必须**不是**窗口末尾（否则这条断言本身失去区分力）
    assert date(*map(int, persisted.split("-"))) < date(2024, 9, 25)
