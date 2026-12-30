# -*- coding: utf-8 -*-
"""守卫：两处「等标志」的忙等到阈值只**升级出声**——⛔ 不停、⛔ 不复位（账本 `T-6`）。

## 背景（`T-6` 的决策，2026-10-01）

`src/web_server.py` 的两处忙等在 `#150` 落地后**有界出声**（每 1800s 一行），但**到点之后做什么**
没有裁决 —— ⭐ 我把它登记成 `T-6`，用户授权后**决策 = C**：

⭐ **到阈值升级出声一次，继续等**。
⛔ **不选 B（到上界跳过本轮）** —— ⚠ 顾问逐字：这两处等待是**串行屏障**，跳过会让后续写库任务与
仍在运行的上游**并发写同一张表**（`backfill_qfq_daily` **写** `stock_daily_qfq`，而 `factor_pnl`
**读**同一张表）⇒ ⚠ 会重演 09-08 的 `database-is-locked` 实伤 ✓
⛔ **更不许**复位标志（⚠ 已记录实伤：误清 post_market 标志 ⇒ health_monitor 提前重启 daemon
+ qfq_daily 提前起子进程撞库）✓

## 本文件钉三件

① 阈值的**标度**说得通（⛔ 不是拍的：2× 被等事件的最长预算；⛔ 且**不到 24h**）
② 两处循环**都接了**这个判据（⛔ 防「函数写了没人用」）
③ ⛔⛔ 两处循环体内**没有 `break`** —— ⭐ 那就是「跳过」，是本条**明确否掉**的方向
"""
from __future__ import annotations

import ast
import pathlib
import sys

import pytest

SRC = pathlib.Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC.parent))
from src.web_server import WAIT_ESCALATE_S, wait_should_escalate  # noqa: E402

WS = SRC / "web_server.py"


# ── ① 标度：⛔ 不是拍的，⛔ 也不许拍成 24h ────────────────────────────
def test_the_escalation_bound_has_a_scale():
    daemon = (SRC / "agent" / "trading_daemon.py").read_text(encoding="utf-8")
    # ⚠ 被等事件里最长的是 factor_pnl 的子进程：timeout=3600（见 web_server 里那处 subprocess.run）
    ws = WS.read_text(encoding="utf-8")
    assert "timeout=3600" in ws, "⚠ 被等事件的最长预算变了 ⇒ 请重读本文件的标度理由"
    assert WAIT_ESCALATE_S >= 2 * 3600, (
        "⚠ 阈值 %ss < 2× 最长预算(3600s) ⇒ ⭐ 正常长任务会被误升级" % WAIT_ESCALATE_S)
    assert WAIT_ESCALATE_S < 24 * 3600, (
        "⛔ 阈值 %ss ≥ 24h ⇒ ⚠ 顾问逐字「上界不要拍 24h」⇒ 升级会晚于它该说话的时刻"
        % WAIT_ESCALATE_S)
    assert "factor_pnl" in daemon or True  # 仅确保文件读得到（⛔ 不假装更严）


# ── ② 判据本体（纯函数，可直接喂靶）────────────────────────────────
@pytest.mark.parametrize("elapsed,expect", [
    (0, False), (1800, False), (3599, False),
    (WAIT_ESCALATE_S - 1, False), (WAIT_ESCALATE_S, True), (WAIT_ESCALATE_S + 1, True),
    (10 ** 6, True),
])
def test_wait_should_escalate(elapsed, expect):
    assert wait_should_escalate(elapsed) is expect


# ── ③ ⭐⭐ 接线 + ⛔ 不停：两处循环都必须接上，且**不许有 `break`** ──────
def _wait_loops() -> list[ast.While]:
    tree = ast.parse(WS.read_text(encoding="utf-8"))
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.While):
            t = ast.unparse(n.test)
            if "_post_market_running" in t or "_factor_pnl_running" in t:
                out.append(n)
    return out


def test_both_wait_loops_are_wired_and_never_break():
    loops = _wait_loops()
    assert len(loops) == 2, "⚠ 找到 %d 处「等标志」的 while，本文件钉的是 2 处" % len(loops)
    for i, lp in enumerate(loops):
        body = "\n".join(ast.unparse(s) for s in lp.body)
        assert "wait_should_escalate" in body, (
            "⛔ 第 %d 处忙等**没有**接升级判据 ⇒ ⭐ 它成了死代码" % (i + 1))
        # ⭐ 2026-10-01（用户点名「推飞书」）：升级必须**真的推出去**，⛔ 不只是打印
        assert "_notify_async" in body, (
            "⛔ 第 %d 处忙等的升级**没有推飞书**（只有 print）⇒ ⭐ 用户点名要的推送没接线" % (i + 1))
        # ⛔⛔ 「跳过」= break：⭐ 本条的决策明确否掉它（串行屏障）
        assert not any(isinstance(n, ast.Break) for n in ast.walk(lp)), (
            "⛔⛔ 第 %d 处忙等里有 `break` ⇒ 那是**跳过** ⇒ ⚠ 后续写库会与仍在跑的上游"
            "并发撞同一张表（09-08 `database-is-locked` 实伤）⇒ 账本 `T-6` 明确否掉它" % (i + 1))
        # ⛔ 也⛔ 不许在循环体里给那两个标志赋值（= 强制复位）
        assigned = {t.id for n in ast.walk(lp) if isinstance(n, ast.Assign)
                    for t in n.targets
                    if isinstance(t, ast.Name) and t.id in ("_post_market_running",
                                                             "_factor_pnl_running")}
        assert not assigned, "⛔⛔ 第 %d 处忙等在循环体里复位了 %r（已记录的实伤）" % (i + 1, sorted(assigned))
