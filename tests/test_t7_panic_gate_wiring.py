# -*- coding: utf-8 -*-
"""`T7` 残余接线（2026-10-07 · `MECH-FROZEN.md` 第四次解冻 S1）的回归锁。

## 被锁住的两件事

1. **补写者**：`RiskManager.check_market_breadth` 是 `global_state.panic_mode` 的**唯一**写者，
   而此前**零生产调用者** ⇒ `_tick`（`trading_daemon.py`）与 `hunter_strategy.assess_mode`
   两个读者分支**恒死**。现在 `_pre_trade_risk_gate()` 每自然日调它一次。
2. **改顺序**：原先「`panic`/`safe` 早退」在 `_tick` 前段、`_check_all_stop_loss()` 在 `_tick`
   **最末尾** ⇒ ⚠ **恐慌日 / 安全日会把保护性退出一起冻掉**。现在保护性退出在早退**之前**。

## 为什么判据放在【函数】上（⛔ 不是读源码）

`_tick` 有 400 行且要 `_is_trading_day_cached` + `market_open` 为真才会走到风控闸
⇒ 今天（非交易日）**端到端跑不出这条路径**。所以把风控闸抽成
`TradingDaemon._pre_trade_risk_gate()`，在这里**真的调它**并看**调用序列**。
⚠ 这只证「函数体的顺序对」，**另有一条 AST 判据**证「`_tick` 真的调了它、且止损没被调两遍」。

## 已知坏版本（⭐ 本文件确实会 FAIL 于它）

把 `_check_all_stop_loss()` 放回 `panic` 早退**之后**（= 本笔改动前的形状）
⇒ `test_stop_loss_runs_even_when_panic_gate_blocks` 的 `rec == ["breadth","stop_loss"]` 变红
（实测：该形状下 `rec` 只有 `["breadth"]`）。`test_order_checker_reddens_on_known_bad_shape`
把这条**当场喂靶**，防我把判据写成恒真。
"""
from __future__ import annotations

import ast
import datetime as _dt
import pathlib

import pytest

from src.agent import trading_daemon as TD
from src.agent.risk_manager import RiskManager
from src.utils import global_state as GS

SRC = pathlib.Path(TD.__file__)


# ═══════════════════════ 夹具 ═══════════════════════

class _RecLogger:
    """替掉 `TD.logger` —— 判「成功了留痕 / 失败了不静默」。"""

    def __init__(self) -> None:
        self.infos: list = []
        self.warnings: list = []

    def info(self, *a, **k):
        self.infos.append(a)

    def warning(self, *a, **k):
        self.warnings.append(a)

    def __getattr__(self, _name):          # debug/error/... 一律吞掉
        return lambda *a, **k: None


class _FakeDaemon:
    """只带 `_pre_trade_risk_gate` 真正会碰的两样东西。"""

    def __init__(self, rec: list) -> None:
        self._rec = rec
        self._status: dict = {}

    def _check_all_stop_loss(self):
        self._rec.append("stop_loss")


@pytest.fixture
def rig(monkeypatch):
    """返回 `(调用序列, 假 self, 假 logger, setter)`。"""
    rec: list = []
    log = _RecLogger()
    monkeypatch.setattr(TD, "logger", log)

    def _breadth():
        rec.append("breadth")
        # ⚠ 2026-10-30：写者现在**按契约返回 dict**（`n_days`/`error` 会被打进日志），
        #   所以桩必须返回真实形状 —— ⛔ 返回 None 会让「成功留一行 INFO」变成 warning。
        return {"up_ratio": 0.5, "panic": False, "days_below_20": 0,
                "n_days": 3, "error": None}

    monkeypatch.setattr(RiskManager, "check_market_breadth", _breadth)
    monkeypatch.setattr(GS.global_state, "panic_mode", False)
    monkeypatch.setattr(GS.global_state, "safe_mode", False)
    return rec, _FakeDaemon(rec), log


def _run(fake):
    return TD.TradingDaemon._pre_trade_risk_gate(fake)


# ═══════════════════ 1. 顺序：保护性退出优先于早退 ═══════════════════

def test_stop_loss_runs_even_when_panic_gate_blocks(rig, monkeypatch):
    """⭐ 主判据：`panic_mode` 为真时**止损仍然跑**，且跑在早退**之前**。

    ⚠ 改前形状下 `rec` 只有 `["breadth"]`（或空）—— 止损被 `return` 跳过了。
    """
    rec, fake, _log = rig
    monkeypatch.setattr(GS.global_state, "panic_mode", True)

    assert _run(fake) == "panic_mode_blocked"
    assert rec == ["breadth", "stop_loss"], (
        f"保护性退出必须在 panic 早退之前发生；实测序列 = {rec!r}")


def test_stop_loss_runs_even_when_safe_mode_blocks(rig, monkeypatch):
    """反方向的另一半：`safe_mode` 也不能挡保护性退出。"""
    rec, fake, _log = rig
    monkeypatch.setattr(GS.global_state, "safe_mode", True)

    assert _run(fake) == "safe_mode_blocked"
    assert rec == ["breadth", "stop_loss"], rec


def test_no_gate_means_pass_through_but_still_stop_loss(rig):
    """双向夹逼：两闸都关 ⇒ 放行（`None`），而止损**照样**跑。"""
    rec, fake, _log = rig

    assert _run(fake) is None
    assert rec == ["breadth", "stop_loss"], rec


def test_panic_wins_over_safe_mode(rig, monkeypatch):
    """两闸同开时的次序保持原样（panic 先），⛔ 别在重构里把它反了。"""
    rec, fake, _log = rig
    monkeypatch.setattr(GS.global_state, "panic_mode", True)
    monkeypatch.setattr(GS.global_state, "safe_mode", True)

    assert _run(fake) == "panic_mode_blocked"


# ═══════════════════ 2. 写者：每自然日一次 + 不静默 ═══════════════════

def test_writer_is_called_once_per_day(rig):
    """同一自然日内多次 tick（`SCAN_INTERVAL=60s`）⇒ 写者只跑一次。"""
    rec, fake, _log = rig

    _run(fake)
    _run(fake)
    _run(fake)

    assert rec.count("breadth") == 1, rec
    assert rec.count("stop_loss") == 3, "止损是每 tick 都要跑的，⛔ 别一起限流了"


def test_writer_success_leaves_an_info_line(rig):
    """⭐ 三态可区分：「接了线没跑」/「跑了没触发」/「链路生效」靠这一行。"""
    rec, fake, log = rig

    _run(fake)

    assert any("market breadth checked" in str(a) for a in log.infos), log.infos
    assert not log.warnings, log.warnings


def test_writer_runs_again_on_the_next_day(rig, monkeypatch):
    """第二天必须再跑一次 —— 否则它会变成「只在进程启动那天生效一次」。"""
    rec, fake, _log = rig
    _run(fake)
    assert rec.count("breadth") == 1

    class _NextDay(_dt.date):
        @classmethod
        def today(cls):
            return cls(2099, 1, 2)

    monkeypatch.setattr(TD, "date", _NextDay)
    _run(fake)

    assert rec.count("breadth") == 2, rec


def test_writer_failure_is_not_silent_and_does_not_crash(rig, monkeypatch):
    """⛔ 非静默：写者抛异常 ⇒ 一条 `warning`，且**不**把 tick 打崩，止损照跑。"""
    rec, fake, log = rig

    def _boom():
        rec.append("breadth")
        raise RuntimeError("模拟 market_data.db 读失败")

    monkeypatch.setattr(RiskManager, "check_market_breadth", _boom)

    assert _run(fake) is None
    assert any("market breadth check failed" in str(a) for a in log.warnings), log.warnings
    assert "stop_loss" in rec, "写者失败不该连保护性退出一起吞掉"


def test_writer_failure_does_not_storm(rig, monkeypatch):
    """写者失败后**当天不再重试**（⛔ 不许退化成每 60s 一次的重试风暴）。"""
    rec, fake, _log = rig

    def _boom():
        rec.append("breadth")
        raise RuntimeError("boom")

    monkeypatch.setattr(RiskManager, "check_market_breadth", _boom)

    _run(fake)
    _run(fake)
    _run(fake)

    assert rec.count("breadth") == 1, rec


# ═══════════════════ 3. AST：`_tick` 真的调了它，且止损只剩一处 ═══════════════════

def _func(tree: ast.Module, name: str) -> ast.FunctionDef:
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return n
    raise AssertionError(f"找不到函数 {name}")


def _calls(node: ast.AST, attr: str) -> list[ast.Call]:
    """`self.<attr>(...)` 的调用点（⭐ AST ⇒ 注释里的同名串不会被算进来）。"""
    out = []
    for n in ast.walk(node):
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == attr
                and isinstance(n.func.value, ast.Name) and n.func.value.id == "self"):
            out.append(n)
    return out


def test_tick_calls_the_gate_exactly_once():
    """`_tick` 必须调用 `_pre_trade_risk_gate()` —— ⛔ 否则函数再对也没接上。"""
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    tick = _func(tree, "_tick")

    assert len(_calls(tick, "_pre_trade_risk_gate")) == 1, (
        "`_tick` 里 `_pre_trade_risk_gate()` 的调用点数 != 1 ⇒ 风控闸没接上（或多接了）")


def test_stop_loss_has_exactly_one_call_site_in_the_file():
    """⛔ 防「半个修复」：止损调用点全文件只剩 **1** 处（`_pre_trade_risk_gate` 内）。

    ⚠ 若将来有人把它补回 `_tick` 末尾 ⇒ 非恐慌日会跑**两遍**（两次取价 = 两倍网络）。
    """
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    gate = _func(tree, "_pre_trade_risk_gate")

    assert len(_calls(gate, "_check_all_stop_loss")) == 1
    assert _calls(_func(tree, "_tick"), "_check_all_stop_loss") == []
    all_sites = [n.lineno for n in ast.walk(tree)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and n.func.attr == "_check_all_stop_loss"]
    assert len(all_sites) == 1, f"止损调用点应恰好 1 处，实测 {all_sites}"


# ═══════════════════ 4. 喂靶：顺序判据必须会红 ═══════════════════

def _order_violation(src: str) -> str | None:
    """`src` 里「保护性退出晚于早退」⇒ 返回说明；顺序正确 ⇒ `None`。"""
    tree = ast.parse(src)
    fn = _func(tree, "_pre_trade_risk_gate")
    sl = [n.lineno for n in _calls(fn, "_check_all_stop_loss")]
    if not sl:
        return "没找到 `self._check_all_stop_loss()` 调用"
    early = [n.lineno for n in ast.walk(fn)
             if isinstance(n, ast.Return) and isinstance(n.value, ast.Constant)
             and n.value.value in ("panic_mode_blocked", "safe_mode_blocked")]
    if not early:
        return "没找到早退（`return \"...blocked\"`）"
    if min(sl) > min(early):
        return f"保护性退出在第 {min(sl)} 行、早退在第 {min(early)} 行 ⇒ 退出被早退跳过"
    return None


_BAD_SRC = '''
class X:
    def _pre_trade_risk_gate(self):
        from src.utils.global_state import global_state
        if global_state.panic_mode:
            return "panic_mode_blocked"
        self._check_all_stop_loss()
        return None
'''


def test_order_checker_reddens_on_known_bad_shape():
    """⭐ 喂靶（准则「守卫必须拿已知坏样本自证」）：坏形状必须被判出来。"""
    bad = _order_violation(_BAD_SRC)
    assert bad is not None, "坏形状（早退在前、止损在后）竟然被判成合格 ⇒ 判据恒真"
    assert "跳过" in bad, bad


def test_order_checker_passes_on_the_real_file():
    """反方向：真实文件必须过 —— ⛔ 否则上面那条只是「谁都不放过」。"""
    assert _order_violation(SRC.read_text(encoding="utf-8")) is None


def test_writer_returning_nothing_is_not_silent(rig, monkeypatch):
    """⭐ 负控：写者若返回 None（旧实现/桩），⛔ 不许把闸打挂，⛔ 也不许静默。

    ⚠ 存在理由：`_bi.get(...)` 在 None 上会抛 AttributeError —— 那条异常**会被**
      下面的 `except` 接住变成 warning，看起来也行；但「靠异常兜底」与「显式判非 dict」
      是两回事：前者一旦改成 `_bi.get('n_days', 0)` 就静默了。⇒ 本用例钉住**不静默**。
    """
    rec, fake, log = rig
    monkeypatch.setattr(RiskManager, "check_market_breadth", lambda: None)

    assert _run(fake) is None, "两闸都关 ⇒ 放行"
    # ⚠ 本用例把写者换成了返回 None 的 lambda ⇒ rec 里**不会有** "breadth"
    assert rec == ["stop_loss"], rec
    assert log.warnings, "写者没返回 dict ⇒ 必须留一条 warning（⛔ 静默失败）"
    assert any("insufficient" in str(w).lower() or "degraded" in str(w).lower()
               for w in log.warnings), log.warnings
