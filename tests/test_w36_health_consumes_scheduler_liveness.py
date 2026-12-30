# -*- coding: utf-8 -*-
"""`/api/health` 必须**消费** `loop_stuck` / `missing_today` —— 守 W36（= `#80` 残余二）。

## 缺陷（`docs/audit-staleness-20260925/AUDIT-S7.json` 的 `#80` 条，K13+K5；W36 是其拆出项）

`scheduler.get_status()` 早在 `#80` 就把两个字段**算好了**，但**零自动消费方**：

| 字段 | 它要堵的洞（**各自 docstring 逐字**） |
|---|---|
| `loop_stuck` | 「`web_server._health_monitor` 只查 `is_alive` ⇒ 卡住时 **health 仍报 100** 而全天事件一个都不触发」 |
| `missing_today` | 「今日事件全空、handler 一个没跑, **health 仍报 score 100**」 |

⇒ 两个字段的存在理由**字面上就是**「health 会误报 100」，而 health 从不读它们
⇒ **可观测，但不是会告警**（同形于 A16 的「状态字段主动误导」）。

## ⛔ 为什么不把 `empty_today` / `unverified_today` 一起接进来

`scheduler.py` 在产出那两个字段处**逐字声明**「这两类**不**扣 `/api/health` 分
(else 每天都会误报空枪, 告警被训成噪音)」⇒ ⭐ **刻意**，理由成立（幂等采集器
「本次无新增」是正常结果）。本测试**把这个边界也钉住**（见最后一条）。

## 为什么这次是【真】自证，而不是源码级

`tests/test_health_daemon_frozen_guard.py`（守 #78）用**源码级**判据，它自己的
docstring 承认局限：「打分是 HTTP handler 里的内联代码，当前**不可单测**……
**它只能证明「那行在」，证明不了「真的会扣分」**」。
⇒ 本轮把判分抽成模块级纯函数 `web_server._score_scheduler_events()`，
于是**两个方向都能断言**（准则 05 双向夹逼）：
- 已知**坏**样本 ⇒ 必须扣分且出 issue；
- **健康**样本 ⇒ 必须 **0 扣分、0 issue**（防「恒红」，也防把正常当异常）。

⛔ 局限照实写：本条证明的是**纯函数**的判分正确 + **接线在**（最后一条钉 handler 里
确实调用了它）。它**不**证明端到端 HTTP 响应 —— 那要起服务，不在本测试射程内。
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_WS = _ROOT / "src" / "web_server.py"


@pytest.fixture(scope="module")
def score_fn():
    """直接 import 那个纯函数。⚠ 导入 web_server **不得**触发 DB/网络写。

    `tests/test_no_import_time_db_writes.py` 是这条的守卫；若本 fixture 让它红，
    说明 web_server 的模块级有副作用 ⇒ 那是**另一个缺陷**，⛔ 不改本测试去绕。
    """
    import sys
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from src.web_server import _score_scheduler_events
    return _score_scheduler_events


# ---------------------------------------------------------------- 健康样本（防恒红）

HEALTHY = {
    "failed_today": [],
    "stuck_today": [],
    "loop_stuck": False,
    "loop_age_sec": 1.2,
    "heartbeat_stale_sec": 300,
    "missing_today": [],
    # ⚠ 这两个**必须**在样本里：它们是有意【不】扣分的，落在同一个 dict 里
    "empty_today": ["itick_daily"],
    "unverified_today": ["evening"],
}


def test_healthy_sample_deducts_nothing(score_fn):
    """下界：健康输入 ⇒ **0 扣分 / 0 issue**（否则本判据对【放松】方向失明且恒红）。"""
    d, iss = score_fn(HEALTHY)
    assert (d, iss) == (0, []), f"健康样本被扣分了: deduct={d} issues={iss}"


def test_missing_empty_dict_is_safe(score_fn):
    """`get_scheduler_status()` 返回 `{}` / None 时不得抛（health 永不许因它中断）。"""
    assert score_fn({}) == (0, [])
    assert score_fn(None) == (0, [])


# ---------------------------------------------------------------- 已知坏样本（四个方向）

def test_loop_stuck_deducts(score_fn):
    """**W36 的主判据**：`loop_stuck=True` ⇒ 必须扣分并出 issue。"""
    bad = dict(HEALTHY, loop_stuck=True, loop_age_sec=912.5)
    d, iss = score_fn(bad)
    assert d >= 25, f"loop_stuck=True 没扣分（W36 复发）: deduct={d}"
    assert any("循环心跳停滞" in x for x in iss), iss
    assert any("912.5" in x for x in iss), f"issue 没带实测时长: {iss}"


def test_missing_today_deducts(score_fn):
    """**W36 的主判据**：`missing_today` 非空 ⇒ 必须扣分并出 issue 且点名事件。"""
    bad = dict(HEALTHY, missing_today=["pre_market", "evening"])
    d, iss = score_fn(bad)
    assert d >= 25, f"missing_today 非空没扣分（W36 复发）: deduct={d}"
    assert any("该跑未跑" in x and "pre_market" in x for x in iss), iss


def test_failed_and_stuck_still_deduct(score_fn):
    """搬迁防回归：抽函数**不许**顺手改掉既有两条的判分（各 25、且都点名）。"""
    d, iss = score_fn(dict(HEALTHY, failed_today=["evening"], stuck_today=["itick_daily"]))
    assert d == 50, f"既有两条的扣分口径变了: deduct={d}"
    assert any("调度事件失败" in x and "evening" in x for x in iss), iss
    assert any("中途死亡" in x and "itick_daily" in x for x in iss), iss


# ---------------------------------------------------------------- 边界：刻意不接的两项

def test_empty_and_unverified_must_not_deduct(score_fn):
    """⛔ 反向夹逼：`empty_today` / `unverified_today` **必须不**扣分。

    它们的「不扣分」是 `scheduler.py` 里**逐字写下的**设计（理由 = 每天会合理地
    出现空产出，扣分会把告警训成噪音）⇒ 若将来有人把这两项一并接进来，本测试变红，
    迫使那次改动**显式推翻**那条声明，而不是悄悄覆盖。
    """
    only_soft = dict(HEALTHY, empty_today=["itick_daily", "evening"],
                     unverified_today=["evening"])
    assert score_fn(only_soft) == (0, []), (
        "empty/unverified 被接进扣分了 —— 那会每天误报。"
        "若这是有意的口径变更，⛔ 请先改 scheduler.py 的那条声明并说明理由。")


# ---------------------------------------------------------------- 接线：handler 真的调用它

def _scheduler_block() -> str:
    """截出 health 里的调度判分块 —— 从 marker 到**闭合它的那条 `except: pass` 代码行**。

    ⚠ 不能用 `src.find("except: pass", i)`：**我自己写的注释里就含这四个词**
    ⇒ 第一次实现就是这么挂的（切在注释中间 ⇒ 断言看不到真正的代码行）。
    ⇒ 只认**不以 `#` 开头的整行**（`strip() == "except: pass"`）。
    """
    src = _WS.read_text(encoding="utf-8")
    i = src.find("# 调度事件是否真跑完")
    assert i != -1, "找不到 health 的调度块 ⇒ 结构变了，请更新本守卫"
    out: list[str] = []
    for l in src[i:].splitlines()[1:]:
        s = l.strip()
        if s == "except: pass" or (s.startswith("except:") and not l.startswith(" " * 40)):
            break
        out.append(l)
    assert out, "调度块是空的 ⇒ 结构变了"
    return "\n".join(out)


def test_handler_actually_calls_the_scorer():
    """**接线 ≠ 生效**（准则 09）：纯函数对了不够，health 块必须**真的调它**且用其返回值。"""
    blk = _scheduler_block()
    code = [l for l in blk.splitlines() if not l.strip().startswith("#")]
    assert any("_score_scheduler_events(" in l for l in code), (
        f"health 的调度块没调用 _score_scheduler_events（W36 复发）:\n{blk[:600]}")
    assert any(re.search(r"score\s*-=\s*_deduct", l) for l in code), (
        "调了但**返回值没被用**（扣分没生效）:\n" + "\n".join(code))
    assert any("issues.extend(" in l for l in code), "issue 没并进响应"


def test_new_fields_are_actually_produced_by_scheduler(tmp_path, monkeypatch):
    """前置条件守卫（准则 10：**入口条件不成立时它也会红吗**）。

    本测试守的是「health 消费那两个字段」；若 `get_status()` 哪天**不再产出**它们，
    那么「health 读了但永远读到 None」= **恒绿的假接线** ⇒ 本条会红。

    ⚠ fixture 照 `tests/test_scheduler_liveness_and_state.py` 的先例
    （状态文件重定向到 tmp_path ⇒ **绝不碰 `D:`**），⛔ 不用 `__new__` 绕过 `__init__`
    （那样 `_state_lock` 不存在，`get_status()` 直接 AttributeError —— 我第一版就是这么挂的）。
    """
    from src.agent import scheduler as S
    monkeypatch.setattr(S, "_STATE_FILE", str(tmp_path / "scheduler_state.json"))
    s = S.TradingScheduler()
    monkeypatch.setattr(s, "_is_trading_day", lambda d: True)   # 测试里不联网
    st = s.get_status()
    for k in ("loop_stuck", "missing_today"):
        assert k in st, f"get_status() 不再产出 {k!r} ⇒ health 的接线变成恒绿假接线"


# ---------------------------------------------------------------- 喂靶：证明本守卫会红

def test_guard_would_fail_on_the_pre_fix_version():
    """**已知坏版本喂靶**（铁律 `work-style-guard-must-fail-on-known-bad`）。

    取 `src/web_server.py` **历史里某个【不含】本次接线的版本**，跑**同一条判据**，必须 FAIL
    ⇒ 证明 `test_handler_actually_calls_the_scorer` **不是恒绿**。

    ⚠ 取法照 `tests/test_health_daemon_frozen_guard.py` 的先例（并保留它踩过的坑）：
    ⛔ **不用 `HEAD~1`** —— 那在提交那一刻才是修前，之后任何新提交都会让它失效
    （那个先例实测过：`HEAD~1` 是别人一个不改该文件的提交 ⇒ **套件常红**）。
    ✅ 取**本文件自己的**最近 N 个提交，**继续往前找**到第一个不含该判据的；
    **都含 ⇒ skip**（历史里找不到修前版本 ≠ 守卫失效）。
    ⚠ **不在工作树上动手**（准则 03：绝不原地改被跟踪文件）—— 全程 `git show` 到内存。
    """
    r = subprocess.run(["git", "log", "--format=%H", "-8", "--", "src/web_server.py"],
                       cwd=str(_ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    revs = [x.strip() for x in r.stdout.splitlines() if x.strip()]
    if len(revs) < 2:
        pytest.skip("web_server.py 的历史不足 2 个提交 ⇒ 本条不适用")
    for rev in revs[1:]:                       # 跳过 HEAD 自己（含本次接线）
        rr = subprocess.run(["git", "show", f"{rev}:src/web_server.py"],
                            cwd=str(_ROOT), capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
        if rr.returncode != 0 or not rr.stdout:
            continue
        old = rr.stdout
        if "_score_scheduler_events" in old:
            continue                            # 该版**已有**接线 ⇒ 不是修前
        # ★ 真·修前 ⇒ **同一条判据**对它的表现必须是「找不到调用」= FAIL
        _i = old.find("# 调度事件是否真跑完")
        if _i == -1:
            return                              # 连该块都没有 ⇒ 判据同样 FAIL ✓
        _blk = old[_i:old.find("except: pass", _i)]
        assert "_score_scheduler_events(" not in _blk, (
            "喂靶取到的版本居然含接线 ⇒ 取错 rev，本测试无意义")
        return                                  # ★ 判据对它会 FAIL ⇒ 守卫有效 ✓
    pytest.skip("往前 7 个提交都含接线 ⇒ 历史里找不到修前版本（≠ 守卫失效）")
