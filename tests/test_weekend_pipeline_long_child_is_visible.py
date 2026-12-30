# -*- coding: utf-8 -*-
"""长跑子进程**没有上界、但必须可见**（账本 `117`）。

## 缺陷

`weekend_pipeline._run` 原来是 `subprocess.run(cmd, capture_output=True, ...)`，**无 timeout**——
⚠ 子进程一挂，父进程**无限静默等待，而外面没有任何东西会响**（本仓「**静默失败比失败更坏**」的形状）。

⭐ 而**故意不加 kill 超时**（正确的决定）：这批是重训/回补重活，⚠ **猜的值会杀掉健康的长跑**。
⇒ ⭐ 所以本修只加**可见性**（形状来自 2026-09-27 的 DeepSeek 咨询，已抽象化落盘）：
   **心跳 · 最后活动时间 · 子进程 pid · 超 N 小时【只告警不杀】**。

## ⚠ 为什么这些常量是模块级的（⚠ 这条是修的过程中【被自己的测试逼出来】的）

我第一版把轮询写死 `p.wait(timeout=60)` ⇒ ⚠ **告警的粒度成了 60s** ⇒
⚠ **喂一个 4 秒子进程 + 把阈值压到 1 秒，告警【没响】—— 而代码是对的**（⭐ 它只是测不出来）。
⇒ ⭐ **一个无法被测试触发的告警，等于没有告警。** 所以 `WATCH_POLL_SEC` 必须可注入。

## ⭐ 喂靶清单（2026-09-27 补，⚠ 按咨询那条「每类修复【逐一删】」）

⭐ 判据：**删掉【证据源】，对应用例必须变红。**

| 删掉什么（证据源） | 必须变红的用例 | 实测 |
|---|---|---|
| 删掉 `_hb_write(...)` 的**起始那次 + 每轮刷新那次**（`weekend_pipeline.py`） | `test_heartbeat_exists_during_the_run_and_clears_after` · `test_heartbeat_elapsed_advances` | ✅ **2 failed** |
| 删掉那条「长跑告警」的 `log(...)` | `test_over_threshold_warns_but_does_not_kill` | ✅ 1 failed |
"""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def wp():
    import importlib.util
    spec = importlib.util.spec_from_file_location("wp", ROOT / "weekend_pipeline.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    yield m
    # ⚠ 不留心跳文件给别的测试/别的轮次
    try:
        os.remove(m.HEARTBEAT)
    except Exception:
        pass


def _sleep(sec: float) -> list:
    return [sys.executable, "-c", "import time; time.sleep(%r)" % sec]


def _read_hb(path) -> dict:
    """⭐ 读心跳 —— ⚠ **必须容忍瞬时的 `PermissionError`**。

    ⚠ 2026-09-30：`_hb_write` 改成**临写 + `os.replace`**（原子）之后，⭐ Windows 会在替换的那一瞬
      **拒绝读者打开**（⚠ 实测 ≈2%，见 `weekend_pipeline._hb_write` 的注释）⇒ ⭐ 那是
      「**响亮地失败、可重试**」—— ⛔ 而**修复前**读者拿到的是 `JSONDecodeError`（**空/半截内容**），
      ⚠ 那才是「**看起来读到了、其实是坏数据**」✓
    ⇒ ⭐ 所以本助手重试几次 —— ⛔ **不是「改测试掩盖缺陷」**（⭐ 生产的坏模式是**先**被消除的）✓
    """
    for _ in range(20):
        try:
            return json.loads(Path(path).read_text(encoding="utf-8"))
        except PermissionError:
            time.sleep(0.01)
    return json.loads(Path(path).read_text(encoding="utf-8"))   # ⚠ 最后一次：让它响亮地失败


# ── ① 可见性：跑【中】必须看得见 ────────────────────────────────────────────
def test_heartbeat_exists_during_the_run_and_clears_after(wp):
    wp.WATCH_POLL_SEC = 0.3
    res = {}
    t = threading.Thread(target=lambda: res.update(ok=wp._run(_sleep(3))), daemon=True)
    t.start()
    seen = []
    # ⚠ 轮询到【子进程结束】为止，⛔ 不用固定次数 —— 固定次数在全量跑（并发争 CPU）时会随机红。
    while t.is_alive():
        time.sleep(0.2)
        if os.path.exists(wp.HEARTBEAT):
            seen.append(_read_hb(wp.HEARTBEAT))
    t.join(timeout=20)
    assert seen, "⛔ 子进程在跑，而【外面看不见它】—— 这正是本修要消灭的状态"
    assert "pid" in seen[0] and seen[0]["pid"], "⚠ 心跳里必须带子进程 pid（子进程树的第一层）"
    assert not os.path.exists(wp.HEARTBEAT), "⚠ 跑完必须清掉心跳（⛔ 不留一个骗人的「还在跑」）"


def test_heartbeat_elapsed_advances(wp):
    """⭐ 「最后活动时间」必须**在走**（⛔ 不是写一次就不动了）。"""
    wp.WATCH_POLL_SEC = 0.3
    res = {}
    t = threading.Thread(target=lambda: res.update(ok=wp._run(_sleep(6))), daemon=True)
    t.start()
    seen = []
    while t.is_alive():                       # ⚠ 同样：轮询到结束，⛔ 不数次数
        time.sleep(0.2)
        if os.path.exists(wp.HEARTBEAT):
            seen.append(_read_hb(wp.HEARTBEAT)["elapsed_sec"])
    t.join(timeout=20)
    assert len(seen) >= 2, "⚠ 只采到 %d 个心跳样本（子进程 6s，不该这么少）" % len(seen)
    assert seen[-1] > seen[0], "⛔ elapsed 没有推进 ⇒ 心跳是假的（⚠ 必须【严格】大于：相等就是没刷新）"


# ── ② 告警会响，而且【不杀】 ─────────────────────────────────────────────────
def test_over_threshold_warns_but_does_not_kill(wp, capsys):
    wp.WATCH_POLL_SEC = 0.2
    wp.WATCH_ALERT_H = 0.0003          # ≈1s
    ok = wp._run(_sleep(3))
    out = capsys.readouterr().out
    assert "长跑告警" in out, "⛔ 超阈了却没有告警 —— 那就退回了原来的静默"
    assert ok is True, "⛔ 不许杀：超时判据是猜的，杀错的代价不可逆"


def test_short_child_does_not_warn(wp, capsys):
    """⚠ **双向**：短子进程**不许**告警（⛔ 别把闸收太紧、变成噪声源）。"""
    wp.WATCH_POLL_SEC = 0.2
    ok = wp._run([sys.executable, "-c", "print('quick')"])
    out = capsys.readouterr().out
    assert ok is True
    assert "长跑告警" not in out, "⛔ 短子进程被误告警 ⇒ 这个闸会变成噪声"


# ── ③ 失败路径没被这次改动弄坏 ──────────────────────────────────────────────
def test_failing_child_still_returns_false(wp):
    ok = wp._run([sys.executable, "-c", "import sys; sys.exit(3)"])
    assert ok is False, "⛔ 改成 Popen 之后 rc 判定坏了"


def test_poll_interval_is_injectable(wp):
    """⭐ 把「判据必须能被测试触发」这条钉住（⚠ 我第一版就栽在这 —— 见文件头）。"""
    assert hasattr(wp, "WATCH_POLL_SEC"), "⚠ 轮询间隔必须是模块级常量（⛔ 不许写死在 wait 里）"
    assert wp.WATCH_POLL_SEC > 0
