# -*- coding: utf-8 -*-
"""守卫：`A130` —— 「覆盖塌陷」必须有**出口**，而且那个出口**只在该响的时候响**（2026-10-01）。

## 缺陷（账本 `A130`）

`stock_daily_qfq` 的覆盖率**测得准**（`freshness_sentinel` 委派 `_check_qfq_completeness`，
阈值 0.995），⛔ **但那条信息最远只走到一个 `log` 文件** ⇒ 09-29/09-30 塌了两天**无人知** ✓

## 本文件钉四件（⭐ 缺哪条都不够）

① ⭐ **空集不推** —— ⚠ 「全部 OK 时必须不推」，否则它就是新的**噪音源** ✓
② ⭐ **有 FAIL 才推**，且推的内容**含那些表名** ✓
③ ⛔ **推送失败不许抛**（⭐ 一个告警不该把被监控的东西弄挂）✓
④ ⭐⭐ **开关只在该传的地方传** —— ⚠ `check_pending`（SessionStart 通路）**绝不能**传 `--notify`
   （否则**每次开会话都推一遍**）；⭐ 而 `restart_and_verify`（每天 08:00）**必须**传 ✓
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _sentinel():
    spec = importlib.util.spec_from_file_location(
        "freshness_sentinel", str(ROOT / "scripts" / "freshness_sentinel.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)          # ⚠ 本脚本导入时【不读库、不推】（只定义）
    return m


class _FakeNotifier:
    def __init__(self, boom=False):
        self.sent = []
        self.boom = boom

    def send(self, title, text=""):
        if self.boom:
            raise RuntimeError("boom")
        self.sent.append((title, text))
        return True


# ── ① ⭐ 空集不推（⚠ 反向：这是防噪音的那一条）────────────────────
def test_empty_fails_does_not_push():
    m = _sentinel()
    n = _FakeNotifier()
    assert m._push_fails([], notifier=n) is False, "⛔ 空集也推了 ⇒ 它会变成噪音源"
    assert m._push_fails(None, notifier=n) is False
    assert m._push_fails([""], notifier=n) is False, "⛔ 空字符串不算一条 FAIL"
    assert n.sent == [], "⛔ 空集居然真的发了：%r" % n.sent


# ── ② ⭐ 有 FAIL 才推，且带上表名 ───────────────────────────────────
def test_fails_are_pushed_with_the_table_names():
    m = _sentinel()
    n = _FakeNotifier()
    assert m._push_fails(["stock_daily_qfq", "etf_premium_daily"], notifier=n) is True
    assert len(n.sent) == 1, "⚠ 应当恰好推一条"
    _title, body = n.sent[0]
    for t in ("stock_daily_qfq", "etf_premium_daily"):
        assert t in body, "⛔ 推送里没有表名 %r ⇒ 收到的人不知道去看哪张表" % t


# ── ③ ⛔ 推送失败不许抛 ────────────────────────────────────────────
def test_push_failure_never_raises():
    m = _sentinel()
    assert m._push_fails(["x"], notifier=_FakeNotifier(boom=True)) is False, (
        "⛔ 推送失败抛了/没返回 False ⇒ ⭐ 一个告警把被监控的东西弄挂了")


# ── ④ ⭐⭐ 开关只在该传的地方传（⚠ 本文件最重要的那条）─────────────
def test_only_the_daily_caller_passes_the_notify_flag():
    """⚠ 断言三件事：main 只在 a.notify 时推 · restart_and_verify 传了 · check_pending 没传。"""
    s = (ROOT / "scripts" / "freshness_sentinel.py").read_text(encoding="utf-8")
    assert "if a.notify:" in s, "⛔ main 里没有按开关门控 ⇒ 无条件推会误伤 SessionStart 通路"

    r = (ROOT / "scripts" / "restart_and_verify.py").read_text(encoding="utf-8")
    assert '"--strict", "--notify"' in r, (
        "⛔ 每天 08:00 的那个调用方**没有**传 --notify ⇒ ⭐ 出口等于没接上（本条的缺陷就还在）")

    c = (ROOT / "scripts" / "check_pending.py").read_text(encoding="utf-8")
    assert "--notify" not in c, (
        "⛔⛔ SessionStart 通路（check_pending 每次开会话导入本模块）也传了 --notify "
        "⇒ ⭐ **每次开会话都推一遍** ⇒ 把告警训成噪音")
