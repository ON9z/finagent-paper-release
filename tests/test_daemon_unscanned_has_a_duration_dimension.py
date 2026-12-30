# -*- coding: utf-8 -*-
"""守卫：`守护未扫描` 那条 −15 必须**有时长维度**（账本 `T-5` ／ 原 `H2` ／ `#35`）。

## 缺陷（原判据逐字）

    elif d.get("last_scan") is None and d.get("status") == "trading": score -= 15

⚠ 而 `trading_daemon` 的 `:626` 先置 `status="trading"`、**同一 tick 内**才跑扫描、
`last_scan` 只在扫描完成时写 ⇒ ⭐ **每个交易日开盘瞬间 `last_scan` 必为 `None`** ⇒
⭐ **固定扣 15 分** —— 一条**只可能产生假阳性**的判据。

## 两条断言（⭐ 缺一条都不够）

① **正向（修好了）**：刚切 `trading`（`status_since = now - 30s`）⇒ **不扣** ✓
② ⛔⛔ **反向（不许变成永不触发）**：真停摆（`status_since = now - 1h` 而 `last_scan` 仍 `None`）
   ⇒ **必须扣** —— ⚠ 少了这一格，你分不出「修好了」与「永远不报」，而**后者更坏** ✓

## ⚠ 判不了的方向（有意，写死在这里）

`status_since` 缺失／非数 ⇒ **不扣**（⚠ 扣分走告警通道，而假阳性会把告警训成噪音）。
⛔ 但**不许**把它写成「判不了 ⇒ 没事」：真正的存活性有 `/api/liveness` 的 `frozen` 那一支在管 ✓
"""
from __future__ import annotations

import ast
import pathlib

import pytest

SRC = pathlib.Path(__file__).resolve().parent.parent / "src"
import sys
sys.path.insert(0, str(SRC.parent))
from src.web_server import (  # noqa: E402
    TRADING_SCAN_GRACE_S, daemon_unscanned_is_abnormal,
)


def _d(**kw) -> dict:
    base = {"status": "trading", "last_scan": None, "status_since": None}
    base.update(kw)
    return base


NOW = 1_800_000_000.0


# ── ⓪ 边界：阈值本身要有个说得通的标度 ──────────────────────────────
def test_the_grace_window_is_tied_to_the_scan_cadence():
    """⚠ 阈值不是随手写的：它必须**明显大于** `SCAN_INTERVAL`，又**不能大到把真停摆放行**。"""
    daemon = (SRC / "agent" / "trading_daemon.py").read_text(encoding="utf-8")
    assert "SCAN_INTERVAL = 60" in daemon, "⚠ `SCAN_INTERVAL` 变了 ⇒ 请重读本文件的标度理由"
    assert 60 < TRADING_SCAN_GRACE_S <= 1800, (
        "⚠ `TRADING_SCAN_GRACE_S = %s` 不在 (60, 1800] ⇒ 复核标度："
        "⭐ 下界 = 至少放过一个 tick；⭐ 上界 = ⛔ 别把真停摆也放行" % TRADING_SCAN_GRACE_S)


# ── ① 正向：修好后，开盘瞬间不再扣 ─────────────────────────────────
def test_just_switched_to_trading_is_not_abnormal():
    """⭐ 本条的**缺陷本体**：刚切 `trading`（30s）⇒ 旧判据扣 15，新判据 ⛔ 不扣。"""
    d = _d(status_since=NOW - 30)
    assert daemon_unscanned_is_abnormal(d, now=NOW) is False, (
        "⛔ 刚切 `trading` 30s 仍被判「未扫描」 ⇒ ⭐ 开盘瞬间假阳性还在（本条没修）")


# ── ② ⛔⛔ 反向：真停摆**必须**仍扣（否则新门槛变「永不触发」）─────
def test_real_stall_is_still_abnormal():
    """⭐⭐ 缺了这一格，你分不出「修好了」与「永远不报」—— ⚠ 而后者更坏。"""
    d = _d(status_since=NOW - 3600)
    assert daemon_unscanned_is_abnormal(d, now=NOW) is True, (
        "⛔⛔ 真停摆（`trading` 已 1h 而 `last_scan` 仍是 `None`）**没有**被判异常 ⇒ "
        "⭐ 新门槛变成了**永不触发** ⇒ 这比原缺陷更坏")


# ── ③ 边界：另外两半不许被顺手改掉 ─────────────────────────────────
@pytest.mark.parametrize("d,why", [
    (_d(status="idle", status_since=NOW - 3600), "非 trading 状态"),
    (_d(last_scan="09:31:00", status_since=NOW - 3600), "已经扫过了"),
    (_d(status_since=NOW - TRADING_SCAN_GRACE_S), "恰好等于宽限期（⛔ 不扣，用的是 >）"),
])
def test_the_other_halves_still_hold(d, why):
    assert daemon_unscanned_is_abnormal(d, now=NOW) is False, why


# ── ④ ⚠ 判不了的方向（写在 docstring 里，这里钉住它）─────────────────
@pytest.mark.parametrize("since", [None, "2026-10-01 09:30:00", {}])
def test_unknown_since_does_not_deduct(since):
    """⚠ 判不了 ⇒ 不扣（**有意**，理由见本文件头）。⛔ 但这不是「判不了就没事」。"""
    assert daemon_unscanned_is_abnormal(_d(status_since=since), now=NOW) is False


def test_non_dict_is_not_abnormal():
    assert daemon_unscanned_is_abnormal(None) is False
    assert daemon_unscanned_is_abnormal("x") is False


# ── ⑤ ⭐⭐ 接线断言：⛔ 防「函数改了、评分块没接线」 ──────────────────
def test_the_health_block_actually_calls_the_predicate():
    src = (SRC / "web_server.py").read_text(encoding="utf-8")
    assert "daemon_unscanned_is_abnormal(d)" in src, (
        "⛔ 评分块**没有**调用本判据 ⇒ ⭐ 它成了死代码（本仓「改了函数没人用」那一族）")
    # ⚠⚠ 老判据**必须用 AST 找**，⛔ 不能用字符串 `not in src` ——
    #   ⭐ 本文件第一版就是字符串版，**当场假红**：`:1208` 命中的是 `daemon_unscanned_is_abnormal`
    #   自己的 **docstring 里那句【引用】**（它逐字写着原判据）⇒ ⭐ **把「引用」读成了「活代码」**。
    #   ⭐ 这正是本仓那条：**grep 命中 ≠ 代码存在**（且是它的第三张脸：f-string/字面量里的同形字符）
    #   ⇒ ⭐ **判据：找【语义】要用 AST**（本仓已有同向规矩：「作用域归属一律用 ast」）✓
    tree = ast.parse(src)
    stale = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.If):
            continue
        t = ast.unparse(n.test)
        # ⭐ 老形状的语义特征：**同一个 `if` 的测试里**同时提到 `last_scan` 与 `trading` 且**没有**时长
        if "last_scan" in t and "trading" in t and "is_abnormal" not in t:
            stale.append((n.lineno, t[:110]))
    assert not stale, (
        "⛔ 老的无时长判据**还在活代码里** ⇒ 两条并存 ⇒ 旧的那条仍会假阳性：\n%s" % stale)


# ── ⑥ ⭐ daemon 侧：`status_since` 必须**真的**被维护（源码级）──────
def test_the_daemon_maintains_status_since():
    daemon = (SRC / "agent" / "trading_daemon.py").read_text(encoding="utf-8")
    assert 'self._status["status_since"] = time.time()' in daemon, (
        "⛔ daemon 没有维护 `status_since` ⇒ 判据永远拿不到时长 ⇒ 退化成「永远不扣」")
    # ⚠ 而且它必须在 `_tick` 里（⭐ 每 tick 必经的唯一入口 ⇒ 一处覆盖那 12 个 status 写点）
    tree = ast.parse(daemon)
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef) and n.name == "_tick":
            body = ast.unparse(n)
            assert "status_since" in body, "⛔ `status_since` 不在 `_tick` 里 ⇒ 复核维护点"
            break
    else:
        raise AssertionError("⛔ 找不到 `_tick` ⇒ 复核本文件")
