# -*- coding: utf-8 -*-
"""守卫 —— 总账 **#200** 的「做完判据 ①」：ST 排除那条【掩码】仍然生效。

## 它在守什么（⚠ 这是本条的全部意义）
`get_prev_day_limitup_set`（`src/analysis/limit_up.py:64-65`）读的是 **从不填充** 的
`stocks.is_st` 列 ⇒ 主板 ST 的「昨日涨停」被判成非涨停 ⇒ 实测量级 **23,544 行
（481,358 行里 4.9%，且 2024/2026 占比升到 ~8%）** 被漏判。

⚠ **它至今没有可观测影响** —— 因为每一条都被另一处的默认值挡住了：
    `trading_daemon.py` 的 `check_st_stock(is_st_val, exclude_st=True)`
⇒ ⭐ 这正是准则 20 的形状：**隐患被一个默认值挡着，看起来像不存在**。

⚠⚠ **而危险恰在这里**：**同一个 `exclude_st=True` 同时挡着两件事**。哪天它被翻
（例如立项一个允许 ST 的策略）⇒ 两个 ST 保护**同时静默失效**。

## 所以本守卫不测「漏判」，测【掩码还在不在】
⛔ 不测 `limit_up.py` 的错（那是 #200 的 ② 的半，且「修它不动任何东西」）
⭐ 测：**没有任何 ST 闸调用点把 `exclude_st` 关掉** —— 一关就红。

⚠ 用 **AST** 而非正则：⚠ 正则会把注释/字符串里的一行当成调用点。
"""
from __future__ import annotations

import ast
import pathlib

import pytest

from src.simulation.constraints import check_st_stock

ROOT = pathlib.Path(__file__).resolve().parent.parent
DAEMON = ROOT / "src" / "agent" / "trading_daemon.py"
MIN_CALLS = 1          # ⚠ 下界：一个 ST 闸调用点都找不到 ⇒ 本守卫形同虚设


def _st_gate_calls(src: str) -> list[tuple[int, object]]:
    """返回 `[(行号, exclude_st 实参或 None)]` —— 只认真实调用，⛔ 不吃注释/字符串。"""
    tree = ast.parse(src)
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        name = fn.id if isinstance(fn, ast.Name) else (
            fn.attr if isinstance(fn, ast.Attribute) else None)
        if name != "check_st_stock":
            continue
        kw = next((k for k in node.keywords if k.arg == "exclude_st"), None)
        out.append((node.lineno, kw.value if kw else None))
    return out


def test_st_gate_call_sites_do_not_disable_exclusion():
    """⭐ 掩码本体: 没有任何调用点把 `exclude_st` 写成常量 False。"""
    calls = _st_gate_calls(DAEMON.read_text(encoding="utf-8"))
    assert len(calls) >= MIN_CALLS, (
        f"⛔ 在 trading_daemon.py 里只找到 {len(calls)} 个 check_st_stock 调用点 "
        f"（下界 {MIN_CALLS}）⇒ 守卫塌了，⛔ 不是「通过」")
    disabled = [(ln, v) for ln, v in calls
                if isinstance(v, ast.Constant) and v.value is False]
    assert not disabled, (
        "⛔⛔ ST 排除在某处被关掉了 —— 总账 #200 的两个 ST 保护【同时】失效：\n"
        + "\n".join(f"    行 {ln}: exclude_st=False" for ln, _ in disabled)
        + "\n    ⇒ 要么恢复 exclude_st=True，要么: 那只对 ST 的『昨日涨停不买』"
          "漏判（#200 实测 23,544 行）会当场变成可观测。")


def test_exclusion_contract_still_holds():
    """⚠ 语义夹逼（⛔ 不只查文本）: 契约的两个方向都要成立。"""
    assert check_st_stock(1, exclude_st=True)[0] is False, "ST 应被拒"
    assert check_st_stock(2, exclude_st=True)[0] is False, "*ST 应被拒"
    assert check_st_stock(0, exclude_st=True)[0] is True, "非 ST 应放行"
    # ⚠ 反向: 关掉排除时它【必须】放行 —— 否则本守卫测的那个开关是假的
    assert check_st_stock(1, exclude_st=False)[0] is True, \
        "exclude_st=False 时本应放行 ⇒ 若这里也拒，说明「掩码」不在这个参数上"


def test_guard_fails_on_known_bad(tmp_path):
    """⚠ 喂靶: 拿一个【把掩码关掉】的源码喂进去，必须红。

    ⚠ 且断言红的是**那一条**（⛔ 不是语法错导致的整体崩）——
    喂靶样本本身必须先能 `ast.parse` 通过。
    """
    bad = "def f():\n    return check_st_stock(is_st_val, exclude_st=False)\n"
    ast.parse(bad)                                   # ⚠ 先证它不是语法级破坏
    calls = _st_gate_calls(bad)
    assert len(calls) == 1, "喂靶样本没被识别成调用点 ⇒ 检查器本身坏了"
    off = [(ln, v) for ln, v in calls
           if isinstance(v, ast.Constant) and v.value is False]
    assert off, "⛔ 喂了已知坏的样本（exclude_st=False），检查器却全绿 ⇒ 它是哑的"


def test_control_bytes_and_pytest_sanity():
    """⚠ 入口条件自证: 判据不成立时也要红（「没跑」≠「通过」）。"""
    with pytest.raises(SyntaxError):
        _st_gate_calls("def f(:\n")
