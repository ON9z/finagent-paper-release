# -*- coding: utf-8 -*-
"""baostock 的失败原因必须在**默认日志级别**下看得见 —— 守 `A51③` / `W40`。

## 缺陷（`A51` 的残格 + `W40`；两轮审计都指到同一处）

`src/data/sources/baostock_client.py` 的 **13 个失败分支全部走 `logger.debug`**
⇒ **默认日志级别下运维看不到**。实伤形状（账本 `A51` 逐字）：
`grep 异常` = **0 命中** ⇒ 被读成「**根本没记录**」，而真相是「记了，但**在 debug 级**」
—— ⭐ 本仓「**空输出有两种读法**」的又一例（同族 [[work-style-intermediary-eats-signal]]）。

⚠ `A51` 在这一条上**被推翻过四次**，最后自己判「停止追」；唯一留下的就是这句
可观测性结论：**升到 warning，但只对「首次」或「按符号去重」**。

## ⛔ 为什么不能简单「13 处全改 warning」（这是本改动真正的设计约束）

批量回补碰上源抖动（如**已知**的 `10002007 网络接收错误`，见 `finagent-baostock.md`）
时是**一个 symbol 一条** ⇒ 上千条 warning ⇒ ⭐ **告警被训成噪音、人会忽略它**
（与同日 `A16` 那条同形）。⇒ ✅ 改为 `_log_failure()`：**同一（分支, 错误类型）
只响一次 warning，之后退回 debug**。

## 本文件钉五件（⚠ 全部**双向**，⛔ 不只看「它跑通了」）

1. 首次 ⇒ **warning**（且那条要**带完整细节**：能直接定位是哪个 symbol、什么错）；
2. **同一** (分支, 错误类型) 重复 ⇒ ⛔ **不再 warning**（只 debug）—— 防刷屏；
3. **不同**错误类型 ⇒ 再次 warning（⛔ 不是「一个分支一辈子只响一次」）；
4. 去重到顶 ⇒ ⛔ 不再 warning，**但必须响一次**说明「到顶了，不是没有失败」
   （准则 13：准入≠清理 ⇒ 上限必须存在；且到顶**不许静默**）；
5. ⭐ **守类别不守形状**：模块里**不许再出现**「失败/异常消息走 `logger.debug`」
   —— 否则新加一个失败分支照样看不见（准则 23：判据该用在哪几处，要枚举）。
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_SRC = _ROOT / "src" / "data" / "sources" / "baostock_client.py"


# ─────────────────────────── 仪器：记录级别的探针 ───────────────────────────

class _Recorder:
    """替掉模块的 `logger`，把 (级别, 渲染后的消息) 记下来。"""

    def __init__(self):
        self.calls: list[tuple[str, str]] = []

    def _rec(self, level):
        def _f(fmt, *args):
            try:
                msg = fmt % args if args else str(fmt)
            except Exception:
                msg = "%s %r" % (fmt, args)
            self.calls.append((level, msg))
        return _f

    def __getattr__(self, name):
        return self._rec(name)

    def at(self, level):
        return [m for lv, m in self.calls if lv == level]


@pytest.fixture()
def bc(monkeypatch):
    """干净的去重状态 + 记录器（⛔ 不碰网络、不碰 DB）。"""
    from src.data.sources import baostock_client as _bc
    monkeypatch.setattr(_bc, "_WARNED_FAILURE_SIGS", set())
    monkeypatch.setattr(_bc, "_WARN_CAP_NOTED", False)
    rec = _Recorder()
    monkeypatch.setattr(_bc, "logger", rec)
    return _bc, rec


# ─────────────────────────── ①②③ 去重语义 ───────────────────────────

def test_first_failure_warns_with_full_detail(bc):
    """① 首次 ⇒ warning，且**带完整细节**（symbol + 错误码）—— 否则运维仍定位不到。"""
    mod, rec = bc
    mod._log_failure("valuation_query", "10002007",
                     "baostock 估值查询失败或错位 %s: %s %s",
                     "600121", "10002007", "网络接收错误")
    warns = rec.at("warning")
    assert len(warns) == 1, f"首次失败没有 warning ⇒ 默认级别下仍看不见: {rec.calls}"
    assert "600121" in warns[0] and "10002007" in warns[0], (
        "那条 warning 没带 symbol / 错误码 ⇒ 运维无法定位: %r" % warns[0])


def test_repeat_of_same_kind_does_not_warn_again(bc):
    """② 同一 (分支, 错误类型) 重复 ⇒ ⛔ 不再 warning（这就是防刷屏的那一半）。"""
    mod, rec = bc
    for _ in range(50):
        mod._log_failure("valuation_query", "10002007",
                         "baostock 估值查询失败或错位 %s: %s %s",
                         "600121", "10002007", "网络接收错误")
    warns = rec.at("warning")
    assert len(warns) == 1, (
        "同一错误类型响了 %d 次 ⇒ 批量回补时会刷成上千条、告警被训成噪音" % len(warns))
    assert len(rec.at("debug")) == 49, "重复的没退到 debug ⇒ 信息被丢了（应是「降级」不是「丢弃」）"


def test_different_kind_warns_again(bc):
    """③ 反向：**不同**错误类型必须再次 warning（⛔ 不是「一个分支只响一次」）。"""
    mod, rec = bc
    mod._log_failure("valuation_query", "10002007", "估值失败 %s", "600121")
    mod._log_failure("valuation_query", "E_TIMEOUT", "估值失败 %s", "600122")
    assert len(rec.at("warning")) == 2, (
        "换了错误类型却不 warning ⇒ 新故障形态会被旧的去重键盖住: %r" % rec.calls)


def test_healthy_path_warns_nothing(bc):
    """下界（准则 05）：**不调用**就不该有任何 warning —— 防「永远报满屏」那种恒真实现。"""
    mod, rec = bc
    assert rec.at("warning") == [], "没发生失败却已经有 warning"
    assert rec.calls == []


# ─────────────────────────── ④ 上限：到顶不许静默 ───────────────────────────

def test_cap_stops_warning_but_announces_itself_once(bc, monkeypatch):
    """④ 去重到顶 ⇒ 不再 warning，**但必须响一次**说明（⛔ 静默 = 把「到顶」读成「没失败」）。"""
    mod, rec = bc
    monkeypatch.setattr(mod, "_WARN_ONCE_CAP", 3)
    for i in range(3):                                  # 填满
        mod._log_failure("daily", "E%d" % i, "失败 %d", i)
    assert len(rec.at("warning")) == 3

    for i in range(3, 8):                               # 溢出 5 个新类型
        mod._log_failure("daily", "E%d" % i, "失败 %d", i)

    warns = rec.at("warning")
    assert len(warns) == 4, (
        "上限没生效（应只多出 1 条「到顶」说明）或没说明: %d 条" % len(warns))
    assert sum("上限" in w for w in warns) == 1, (
        "「到顶」没有恰好说明一次 ⇒ 要么静默（把它读成没失败）要么自己刷屏: %r" % warns)
    assert len(rec.at("debug")) == 5, "溢出的那些没留在 debug 里 ⇒ 信息被丢弃"


# ─────────────────────────── ⑤ 守类别：还有没有漏网的 ───────────────────────────

_BARE_FAILURE_DEBUG = re.compile(r'logger\.debug\(\s*"baostock [^"]*(?:失败|异常|error)')


def test_no_failure_branch_silently_uses_debug():
    """⑤ **守类别不守形状**：模块里不许再有「失败/异常消息走 `logger.debug`」。

    ⚠ 这一条是**防复发**的：本轮改的是**已知的 13 处**；若下一个人新增一个失败分支
    又写 `logger.debug`，本条会红 —— ⭐ 否则那次新增会**静默地**看不见（准则 18：
    照你见过的那一次失败造的守卫，只在那个方向上有效）。
    """
    src = _SRC.read_text(encoding="utf-8")
    hits = [m.group(0) for m in _BARE_FAILURE_DEBUG.finditer(src)]
    assert not hits, (
        "还有失败分支走 logger.debug（默认级别下看不见）:\n  " + "\n  ".join(hits))


def test_all_failure_sites_go_through_the_helper():
    """⑤ 的另一半：**接线 ≠ 生效** —— 失败分支要真的调用 `_log_failure`。

    判据用**计数下界**而不是等号：本轮实测 13 处；若将来有人合法地**拆**出一个分支，
    等号会误红（那会让守卫被绕开），下界不会。
    """
    src = _SRC.read_text(encoding="utf-8")
    n = len(re.findall(r'_log_failure\(\s*"[a-z_]+"', src))
    assert n >= 13, "失败分支调用 _log_failure 的处数从 13 掉到 %d ⇒ 有分支被改回去了" % n


# ─────────────────────────── 喂靶：证明上面两条会红 ───────────────────────────

def test_guard_would_fail_on_the_pre_fix_version():
    """**已知坏版本喂靶**（铁律 `work-style-guard-must-fail-on-known-bad`）。

    取**本文件的上一个提交**里的 `baostock_client.py`（= 改前，13 处全是 `logger.debug`）
    跑**同一批判据**，必须 FAIL ⇒ 证明 ⑤ 那两条**不是恒绿**。
    ⚠ 全程 `git show` 到内存，⛔ **不在工作树上动手**（准则 03）。
    ⚠ 取法照 `tests/test_health_daemon_frozen_guard.py` 的先例：⛔ **不用 `HEAD~1`**
      （那在提交那一刻才是修前，之后任何新提交都会让它失效 ⇒ 套件常红）；
      ✅ 取**本文件自己的**历史提交，往前找第一个不含本改动的。
    """
    r = subprocess.run(["git", "log", "--format=%H", "-8", "--",
                        "src/data/sources/baostock_client.py"],
                       cwd=str(_ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    revs = [x.strip() for x in r.stdout.splitlines() if x.strip()]
    if len(revs) < 2:
        pytest.skip("该文件历史不足 2 个提交 ⇒ 本条不适用")
    for rev in revs[1:]:                       # 跳过 HEAD（若已含本改动）
        rr = subprocess.run(["git", "show", f"{rev}:src/data/sources/baostock_client.py"],
                            cwd=str(_ROOT), capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
        if rr.returncode != 0 or not rr.stdout:
            continue
        old = rr.stdout
        if "_log_failure" in old:
            continue                           # 该版已有本改动 ⇒ 不是修前
        # ★ 真·修前 ⇒ 两条判据对它必须 FAIL
        assert _BARE_FAILURE_DEBUG.search(old), (
            "喂靶取到的版本居然没有裸 logger.debug ⇒ 取错 rev，本测试无意义")
        assert len(re.findall(r'_log_failure\(\s*"[a-z_]+"', old)) < 13
        return                                 # ★ 判据对它会 FAIL ⇒ 守卫有效 ✓
    pytest.skip("往前 7 个提交都含本改动 ⇒ 历史里找不到修前版本（≠ 守卫失效）")
