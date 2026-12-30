# -*- coding: utf-8 -*-
"""`scripts/pull_itick_all.py` 的 `_fully_pulled()` 必须是**三态**（2026-10-15 用户裁定 · 账本 `127` 同族）。

## 本条要治的病
原实现 `_fully_pulled()` 的 `except Exception: return {}`
⇒ ⭐ 把「**读不出来**（坏 JSON / 权限 / IO）」与「**本来就是空的**」**压成同一个值**
⇒ `_mark_fully_pulled` 拿这个空 `d` 写回 `{code}` 一条 ⇒ **整表被回写成空**（实测在册 **380** 条）。
⚠ 触发路径真实：写入中途被杀 ⇒ 文件截断（`_mark_fully_pulled` docstring 自己担心的那种）
⇒ 下次读到坏 JSON ⇒ ⭐ **丢的不是一条，是全部**。

⚠ 这属于准则 16「代理量当锚点会双向错」：「未知」不是一个代理，它是**第三种事实**。
⚠ 同族先例：本文件的 `_pid_alive` 已于 2026-10-06 改成三态
（见 `tests/test_pull_itick_pid_lock_three_state.py`）—— 本文件**镜像**它的形状。

## ⛔ 本测试**必须双向**（准则 05）
只断言「读不出来 ⇒ `None`」的版本，一个 **恒返回 `None`** 的坏实现也能过
⇒ ⚠ 那会让**首跑（文件不存在）永不记清单**、且 `:430` 每次重拉。
故同时断言「文件不存在 ⇒ `{}`」与「正常文件 ⇒ 照常追加、⛔ 不丢」。

## ⛔ 且**必须拿已知坏样本喂**（准则 10）
让 `json.load` **真的**遇到坏 JSON、让 `open` **真的**抛 `OSError`，
⛔ 不是 monkeypatch 掉 `_fully_pulled` 本身（那样只测了我自己的桩）。
⚠ 后门 `PULL_ITICK_SRC`：喂【改动前那一版】应使 `test_mark_refuses_to_wipe…` 与
`test_unreadable_…` **红** —— 用法见 `_load()` docstring。
"""

from __future__ import annotations

import importlib.util
import os
import pathlib as P
import sqlite3

import pytest

ROOT = P.Path(__file__).resolve().parent.parent


def _load():
    """⚠ 允许用 `PULL_ITICK_SRC` 指向**另一份**源码 —— ⭐ 那是本测试**喂靶**的入口。

    ⚠ **为什么留这个后门**（准则 10「机制要能自证」）：本条的病是「**未知被当成空**」，
      而它的证据必须是「**拿改动前那一版跑，它真的会红**」—— ⛔ 不是读 diff 推理。
      ⇒ 用法：`git show HEAD:scripts/pull_itick_all.py > /tmp/old.py` 然后
        `PULL_ITICK_SRC=/tmp/old.py python -m pytest tests/test_itick_fully_pulled_three_state.py`
      ⇒ ⭐ **实测（2026-10-15）三条红**（其余 6 绿 —— 有判别力，⛔ 不是「全红」）：
        `test_unreadable_json_is_unknown_not_empty` ·
        `test_unreadable_io_is_unknown_not_empty` ·
        `test_mark_refuses_to_wipe_when_unreadable`
        ⇒ ⭐ 最后一条的失败输出**逐字显示旧版把整表回写成 `{"NEW": …}` 一条**
        （前 `{"AAA": …}` → 后 `{"NEW": …}`）= 「整表清空」的机制实证。
    """
    src = os.environ.get("PULL_ITICK_SRC") or str(ROOT / "scripts" / "pull_itick_all.py")
    spec = importlib.util.spec_from_file_location("pull_itick_all", src)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture()
def mod(monkeypatch, tmp_path):
    """载入模块 + 把它所有外部副作用钉住（清单文件、日志）。"""
    m = _load()
    monkeypatch.setattr(m, "FULLY_PULLED_JSON", str(tmp_path / "_fp.json"))
    monkeypatch.setattr(m, "_log", lambda _msg: None)   # ⛔ 不写生产日志
    return m


def _path(m) -> P.Path:
    return P.Path(m.FULLY_PULLED_JSON)


# ────────────────────── `_fully_pulled` 本身：三态，⛔ 不是二值 ──────────────────────

def test_unreadable_json_is_unknown_not_empty(mod):
    """★ **已知坏样本**：坏 JSON ⇒ 必须回 `None`（未知），⛔ **不是** `{}`（空）。

    ⚠ 这是**真实**触发路径：`_mark_fully_pulled` 写中途被杀 ⇒ 文件被截断。"""
    _path(mod).write_text("{not json", encoding="utf-8")
    got = mod._fully_pulled()
    assert got is None, (
        f"⛔ 坏 JSON 被判成「空」⇒ 会经 `_mark_fully_pulled` 把整表清空：拿到 {got!r}")


def test_unreadable_io_is_unknown_not_empty(mod):
    """★ 第二个**已知坏样本**：`open` 真抛 `OSError`（此处点名一个目录）⇒ 回 `None`。

    ⚠ 与上条不同异常族（`OSError` vs `JSONDecodeError`）—— 三态必须两条都接住。"""
    _path(mod).mkdir()
    got = mod._fully_pulled()
    assert got is None, f"⛔ IO 失败被判成「空」：拿到 {got!r}"


def test_missing_file_is_legitimately_empty(mod):
    """⭐ **双向的另一半**（准则 05）：文件**不存在** = 首跑，合法为空 ⇒ `{}`（⛔ 不是 `None`）。"""
    assert not _path(mod).exists()
    assert mod._fully_pulled() == {}, "首跑被判成「未知」⇒ 永不记清单（比原病更贵）"


def test_normal_file_is_read_as_is(mod):
    """正常文件 ⇒ 原样读回（⛔ 三态不得把这一态改坏）。"""
    _path(mod).write_text('{"AAA": "2026-10-15T00:00:00"}', encoding="utf-8")
    assert mod._fully_pulled() == {"AAA": "2026-10-15T00:00:00"}


# ────────────────────── `_mark_fully_pulled`：读不出来 ⇒ ⛔ 绝不回写 ──────────────────────

def test_mark_refuses_to_wipe_when_unreadable(mod):
    """★★ 核心断言：清单**读不出来**时 `_mark_fully_pulled` ⛔ **不得**改文件（防整表清空）。

    场景逐字复现：写入中途被杀 ⇒ 文件截断成坏 JSON（**其中原有多少条已无从得知**）
    ⇒ 若此处回写，就**把不知道多少条永久抹掉**。
    """
    corrupt = '{"AAA": "2026-09-18T00:00:00", "BBB": "2026-09-18T00:00:00"'  # ← 截断（缺右括号）
    _path(mod).write_text(corrupt, encoding="utf-8")
    before = _path(mod).read_bytes()

    mod._mark_fully_pulled("NEW")

    after = _path(mod).read_bytes()
    assert after == before, (
        f"⛔ 读不出来却回写了 ⇒ 整表被清空：\n  前={before[:80]!r}\n  后={after[:80]!r}")
    assert b"NEW" not in after, "⛔ 新条目被写进去了 ⇒ 说明真的回写了"


def test_good_file_appends_without_loss(mod):
    """⭐ 反向（准则 05）：正常文件 ⇒ 追加一条，**原有全在**（⛔ 不丢、⛔ 不清）。"""
    _path(mod).write_text('{"A": "t", "B": "t", "C": "t"}', encoding="utf-8")
    mod._mark_fully_pulled("D")
    d = mod._fully_pulled()
    assert set(d) == {"A", "B", "C", "D"}, f"追加把原有的丢了：{sorted(d)}"


def test_missing_file_still_records(mod):
    """⭐ 反向：首跑（文件不存在）⇒ 照常记入清单（⛔ 别把正常路径改坏）。"""
    mod._mark_fully_pulled("AAA")
    assert mod._fully_pulled() == {"AAA": mod._fully_pulled()["AAA"]}


# ────────────────────── 旧版对照（准则 14：拿【旧值】同参实测，⛔ 不是读 diff 推理）──────────────────────

def test_old_empty_value_would_have_wiped_the_list(mod, monkeypatch):
    """★★ **改动前那一版**的对照：旧版在「读不出来」时返回 `{}`。

    ⚠ 旧值 `{}` 逐字复现（旧实现的 `except Exception: return {}`）
    ⇒ 断言它**确实会**把整表清空（= 证明确实有东西被修好了，⛔ 不是一个空改动）。

    ⚠ 这正是 `tests/test_pull_itick_pid_lock_three_state.py:120` 的同一手法。
    """
    _path(mod).write_text('{"A":"t","B":"t","C":"t","D":"t"}', encoding="utf-8")
    monkeypatch.setattr(mod, "_fully_pulled", lambda: {})     # ← 旧版在异常时的返回值

    mod._mark_fully_pulled("NEW")

    import json
    on_disk = json.loads(_path(mod).read_text(encoding="utf-8"))   # ⚠ 直接读盘（桩还挂着）
    assert set(on_disk) == {"NEW"}, (
        f"⚠ 上面这条本应证明「旧值 `{{}}` 会清空整表」——⛔ 若它没清，本测试已失去判别力："
        f"{sorted(on_disk)}")


# ────────────────────── 功能级：`:430` 调用点不得因 `None` 抛 ──────────────────────

def test_main_loop_with_corrupt_list_does_not_crash(mod, monkeypatch):
    """★ 功能级：清单读不出来 ⇒ `_main_loop` **不得**抛（`:430` 的 `code in None` 是 `TypeError`）。

    ⚠ 隔离：用 `:memory:` 连接 + monkeypatch 清单路径与 `kline` ⇒ 不碰生产库/状态。
    """
    _path(mod).write_text("{ truncated", encoding="utf-8")     # ← 坏 JSON
    calls = []

    def _fake_kline(product, region, code, ktype=None, limit=None, et=None):
        calls.append(code)
        return []                       # 空 ⇒ completed=True, n=0

    monkeypatch.setattr("src.data.sources.itick_client.kline", _fake_kline)

    class _C:
        pass
    args = _C()
    args.resume = True
    args.top = 0
    args.list = False

    conn = sqlite3.connect(":memory:")
    conn.execute(mod._SCHEMA)
    have = {"AAA": ("2016-01-01", "2026-09-17")}

    mod._main_loop(args, [("indices", "AAA")], have, conn)      # ⛔ 不得抛 TypeError
    conn.close()

    assert calls == ["AAA"], (
        f"清单读不出来却把标的跳过了（calls={calls}）⇒ ⛔ 会漏数据（宁可重拉）")
