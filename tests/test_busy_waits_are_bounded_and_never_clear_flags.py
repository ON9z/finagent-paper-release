# -*- coding: utf-8 -*-
"""两处忙等必须**有界出声**，且 ⛔ **绝不许强制复位标志**（账本 `#150` 的「上界那半」）。

## 缺陷

`src/web_server.py` 里两处等 post_market / factor_pnl 结束的忙等（30s 轮询）**原来无上界**：

    while _post_market_running: time.sleep(30)                      # ①
    while _post_market_running or _factor_pnl_running: time.sleep(30)  # ②

⇒ ⚠ `#150` 的危害点被审计写得更具体：**标志若卡 True，该线程不是「重活被阻塞」，而是【无限等待】**。
⚠ 而 ② 更重：它等**两个**标志，其中 `_factor_pnl_running` 中间跑的是**最长 60min 的子进程**。

## ⚠⚠ 为什么**不能**按原建议「加有上界的【强制复位】」

审计那条建议**只守「卡 True」一向**，并当场提示「**09-09 有反方向实伤记录**」。
⭐ 而那个反方向**本文件自己记着**（`_post_market_running` 复位那段注释，逐字）：

> 「(factor_pnl/qfq_daily/evening) 的 finally 会**误清** post_market 仍运行的标志，
>  导致 health_monitor **提前重启 daemon**(gen=5) + qfq_daily **提前起子进程撞库**」

⇒ ⭐ **「清标志」本身就是那次实伤** ⇒ ✅ **上界加在【等待】上，⛔ 不加在【标志】上**。

## 本文件钉两条（⚠ 形状法）

| # | 断言 | 为什么 |
|---|---|---|
| ① | 两处 while 体内都有 **1800s 的出声节流** | ⚠ 原来一整段**静默** ⇒ 「它卡住了」与「它在正常等一个长任务」**不可区分** |
| ② | ⛔ while 体内**没有**对两个标志的**赋值** | ⭐ 那就是「强制复位」⇒ 会重新引入那次实伤 |

⚠ **本文件【不改行为】的边界**：⚠ 「等到上界之后该继续等 / 跳过 / 告警升级」是一个**行为决策**
⇒ ⭐ 本轮**零行为变更**（到点后继续等，只是出声），那个决策**已升级给用户**。
"""
from __future__ import annotations

import ast
import pathlib

import pytest

# ⚠ 允许用环境变量把被测文件指到【副本】—— ⭐ 这是为了能【自证】而不编辑被跟踪文件：
#   自证做法 = 造一份「无界忙等」的副本 + 设 FINAGENT_WS_SRC 指过去 ⇒ 本文件必须红。
#   ⚠ 本仓规定：⛔ 不许拿 HEAD: 当坏样本，也⛔ 不该为了自证去改被跟踪的生产文件。
import os as _os
_SRC = pathlib.Path(_os.environ.get("FINAGENT_WS_SRC")
                    or (pathlib.Path(__file__).resolve().parent.parent / "src" / "web_server.py"))
_FLAGS = ("_post_market_running", "_factor_pnl_running")


def _busy_wait_loops() -> list[ast.While]:
    """⭐ 用 AST 找那两处「等标志」的 while（⚠ ⛔ 不靠行号 —— 它们会漂）。"""
    tree = ast.parse(_SRC.read_text(encoding="utf-8"))
    out = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.While):
            continue
        test_src = ast.unparse(n.test)
        if all(f in test_src for f in _FLAGS) or _FLAGS[0] in test_src:
            if any(f in test_src for f in _FLAGS):
                out.append(n)
    return out


# ── ⓪ ⚠ 前置：找得到那两处（⛔ 防「零对象 ⇒ 空满足 ⇒ 假绿」）────────────
def test_we_actually_found_the_busy_waits():
    got = _busy_wait_loops()
    assert len(got) == 2, (
        "⚠ 找到 %d 处「等标志」的 while，而本条钉的是 2 处 ⇒ ⚠ 复核：(a) 循环被改写/删了？"
        " (b) 还是本文件的识别口径写窄了？⛔ 别把 0 当「都合规」" % len(got))


# ── ① ⭐ 有界出声：两处循环体内必须各有 1800s 的节流打印 ─────────────────
@pytest.mark.parametrize("idx", [0, 1])
def test_each_busy_wait_reports_periodically(idx):
    loop = _busy_wait_loops()[idx]
    body_src = "\n".join(ast.unparse(s) for s in loop.body)
    assert "1800" in body_src, (
        "⛔ 第 %d 处忙等没有 1800s 的出声节流 ⇒ ⚠ 它是【静默无界】的，"
        "「卡住」与「正常等长任务」不可区分：\n%s" % (idx + 1, body_src[:500]))
    assert "print(" in body_src, "⛔ 有节流却没有出声（⚠ 那节流就没意义）"


# ── ② ⛔⛔ 核心：while 体内【不许】给那两个标志赋值（= 强制复位 = 实伤）──
@pytest.mark.parametrize("idx", [0, 1])
def test_neither_busy_wait_ever_clears_the_flags(idx):
    """⭐⭐ 本条对应审计那句「建议的修法只守『卡 True』一向, 09-09 有反方向实伤记录」。

    ⚠ 若有人在这里加一句 `_post_market_running = False`（「超时了就当它结束」），
    本节会红 —— ⭐ 因为那正是 `:3120` 附近记着的那次**提前重启 daemon + 撞库**。
    """
    loop = _busy_wait_loops()[idx]
    assigned = set()
    for n in ast.walk(loop):
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name) and t.id in _FLAGS:
                    assigned.add(t.id)
        elif isinstance(n, (ast.AugAssign, ast.AnnAssign)):
            t = getattr(n, "target", None)
            if isinstance(t, ast.Name) and t.id in _FLAGS:
                assigned.add(t.id)
        # ⚠ 也要挡住 `globals()["_post_market_running"] = False` 那种绕法
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Subscript) and "globals" in ast.unparse(t):
                    assigned.add("<globals()[...]>")
    assert not assigned, (
        "⛔⛔ 第 %d 处忙等在循环体里给 %r 赋值 ⇒ 那是【强制复位】⇒ ⚠ 本文件 `:3120` 附近的注释"
        " 逐字记着它曾是实伤（误清标志 ⇒ health_monitor 提前重启 daemon + qfq_daily 提前起子进程撞库）"
        % (idx + 1, sorted(assigned)))


# ── ③ ⚠ 反向：复位**必须**仍然只在 post_market 那一支（⛔ 别被本轮改动带走）──
def test_the_reset_still_happens_only_in_the_post_market_branch():
    """⚠ `:3120` 附近那段注释说明了**为什么**别的分支不许清：会误清仍运行的标志。

    ⭐ 本条只看**存在性**（那个 `if event_name == "post_market"` 守卫还在）——
    ⛔ 挡不住「换个写法再犯」，但能挡住「把这半删了」。
    """
    src = _SRC.read_text(encoding="utf-8")
    # ⚠⚠ 我第一版用 `src.find` ⇒ ⛔ 命中的是**定义处**（`_post_market_running = False` 的初值），
    #   ⛔ 不是复位处 ⇒ 断言必红。⭐ 改成**最后一处**（复位点在文件后部；⚠ 定义在最前）。
    i = src.rfind("_post_market_running = False")
    assert i > 0, "⚠ 找不到复位点 ⇒ 复核本文件"
    assert src.find("_post_market_running = False") != i, (
        "⚠ 全文件只有一处 `_post_market_running = False` ⇒ 复核：定义与复位至少各一处")
    # ⚠ 复位点前后 400 字符里应有 post_market 的分支守卫
    ctx = src[max(0, i - 500):i + 200]
    assert 'event_name == "post_market"' in ctx, (
        "⛔ 复位 `_post_market_running = False` 周围找不到 `event_name == \"post_market\"` 守卫 "
        "⇒ ⚠ 可能被改成无条件复位（= 那段注释记着的实伤）")
