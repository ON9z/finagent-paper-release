# -*- coding: utf-8 -*-
"""`/api/health` 的 daemon 块必须查 `last_tick`（经 liveness 的 `frozen`）—— 守 #78。

## 缺陷（2026-09-20，`fix-guard-infra` 诊断 + `team-lead` 落地）

`/api/health` 的 daemon 健康块只读 `status` 与 `last_scan`：
```python
if d.get("status") in ("not_started","crashed"): score -= 30
elif d.get("last_scan") is None and d.get("status") == "trading": score -= 15
```
**两条都不读 `last_tick`** ⇒ daemon **冻结**时 `status` 仍是 `trading`、`last_scan` 是
「陈旧但非 None」⇒ **两条扣分都不触发 ⇒ health 报 100 分**。
静默窗口 = 300s（冻结阈值）+ ≤30s（monitor 节拍）= **≤330s**。

⚠ **影响面比总账写的小**（这点必须如实标）：`watchdog.bat:34` 用的是 `/api/liveness`
（它**有** `frozen`）⇒ **自动化响应一直是对的**，**只有人看仪表盘时被误导**。

## 为什么是**源码级**守卫（并承认局限）

打分是 HTTP handler 里的**内联代码**，当前**不可单测**（要抽 `_score_daemon()` 纯函数才行）。
⇒ 权衡后取源码级 —— 与 `tests/test_backup_space_and_vacuum.py::test_vacuum_sets_busy_timeout_before_vacuum`
**同一形态、同一局限**：**它只能证明「那行在」，证明不了「真的会扣分」。**

## 已知坏版本（本测试确实会 FAIL 于它）

`git show HEAD~<修前>:src/web_server.py` 的 daemon 块**不含** `get_liveness` ⇒
`test_daemon_block_reads_heartbeat_via_liveness` 会红。
（本文件第二个测试就**实测**这一点，防我把它写成恒绿。）
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_WS = _ROOT / "src" / "web_server.py"


def _daemon_block(src: str) -> str:
    """截出 health 里的 `# Daemon heartbeat` 块（到下一个 `try:`）。"""
    i = src.find("# Daemon heartbeat")
    assert i != -1, "找不到 `# Daemon heartbeat` 块 ⇒ 结构变了，请更新本守卫"
    j = src.find("except:", i)
    return src[i:j if j != -1 else i + 2000]


def test_daemon_block_reads_heartbeat_via_liveness():
    """**核心判据**：daemon 块必须查心跳（经 `get_liveness().get("frozen")`）。

    ⚠ 断言的是**行为意图**（要读心跳），不是某个写法的形状 —— 用 `frozen` 这个字段名，
    因为它就是 `/api/liveness` 对外的**唯一**心跳判据（`_daemon_frozen` + `_daemon_stopped_stale`）。
    """
    blk = _daemon_block(_WS.read_text(encoding="utf-8"))
    assert "get_liveness" in blk and "frozen" in blk, (
        "health 的 daemon 块没查心跳（#78 复发）⇒ daemon 冻结时 health 会报 100 分。\n"
        f"当前块：\n{blk[:600]}")


def test_daemon_block_uses_elif_chain_not_independent_if():
    """**防双重扣分**：liveness 检查必须挂在 **elif 链**上，不能是独立 `if`。

    `crashed` 时 `_daemon_frozen` 也可能为真 ⇒ 独立 `if` 会 **−60**（两条都命中）。

    ⚠ 判据取「**含 `get_liveness` 的那一行 strip 后以 `elif` 开头**」——
    这是**最直接**的表达（`elif` 就是「挂在链上」的唯一写法），
    **不用正则去猜结构**（我第一版用了个复杂正则，当场就假红了 —— 正是
    `work-style-instrument-calibration-first` 里「正则当类别守卫」那个坑）。
    """
    blk = _daemon_block(_WS.read_text(encoding="utf-8"))
    lines = [l for l in blk.splitlines() if "get_liveness" in l]
    assert lines, "没有 liveness 检查（见上一条）"
    code = [l for l in lines if not l.strip().startswith("#")]
    assert code, "liveness 只出现在注释里 ⇒ 没真的调用"
    assert code[0].strip().startswith("elif"), (
        "liveness 检查不是 `elif`（独立 `if` 会在 crashed 时双重扣分 −60）。\n"
        f"实际那行：{code[0]!r}")


def test_guard_would_fail_on_the_pre_fix_version():
    """**已知坏版本喂靶**（铁律 `work-style-guard-must-fail-on-known-bad`）：
    拿**修前**的 `web_server.py` 跑同一判据，**必须 FAIL** ⇒ 证明上面的断言**不是恒绿**。

    ## ⚠ 2026-09-20 修（`fix-data-layer` 报红，它是对的）—— 我第一版取错了 rev
    第一版取 `HEAD~1`。那**在提交那一刻**才是修前，**之后任何一个新提交都会让它失效**
    （实测：`HEAD~1` = 别人一个**不改 `web_server.py`** 的提交 ⇒ 取到的仍是**含我修复**的版本
     ⇒ 判 FAIL ⇒ **套件常红**）。
    **⇒ 这正是「一条常红会让所有人对红色脱敏」**（`fix-data-layer` 的原话）。

    ## 正确取法
    取 **该文件的**上一个提交（`git log -2 -- src/web_server.py` 的第 2 条），
    并**继续往前找**直到找到一个**不含**该判据的版本 —— 因为「上次改这个文件的提交」
    也可能**已经**含了心跳检查（那就不是修前）。**都含 ⇒ skip**（历史里找不到修前版本，
    不是守卫失效）。
    """
    import pytest
    r = subprocess.run(["git", "log", "--format=%H", "-6", "--", "src/web_server.py"],
                       cwd=str(_ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    revs = [x.strip() for x in r.stdout.splitlines() if x.strip()]
    if len(revs) < 2:
        pytest.skip("web_server.py 的历史不足 2 个提交 ⇒ 本条不适用")
    # ⚠ 逻辑要直白（我第一版绕了两层，把「通过」写成了「报错」）：
    #   **找到一个「不含心跳」的版本** ⇒ 判据对**它**必然 FAIL ⇒ **守卫有效** ⇒ 本测试通过。
    #   （含心跳的版本不是修前，跳过继续往前找。）
    for rev in revs[1:]:            # 跳过 HEAD 自己（含修复的那个）
        rr = subprocess.run(["git", "show", f"{rev}:src/web_server.py"],
                            cwd=str(_ROOT), capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
        if rr.returncode != 0 or not rr.stdout:
            continue
        try:
            blk = _daemon_block(rr.stdout)
        except AssertionError:
            return                  # 该版连 daemon 块都没有 ⇒ 判据同样会 FAIL ✓
        if "get_liveness" in blk and "frozen" in blk:
            continue                # 该版**已有**心跳检查 ⇒ 不是修前
        return                      # ★ 找到真·修前 ⇒ 判据对它会 FAIL ⇒ 守卫有效 ✓
    pytest.skip("往前 5 个提交都含心跳检查 ⇒ 历史里找不到修前版本（不等于守卫失效）")
