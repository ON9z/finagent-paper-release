"""`scheduler_banner()` —— 启动横幅必须**派生自 `SCHEDULE`**，不许是写死的字面量。

**回归锚（2026-09-23 早盘实测）**：原实现是 `web_server.py:2919` 里的字面量
`"  Scheduler: 09:25/11:35/15:05/20:00 events (auto-triggered)"`，
而 `SCHEDULE` 已有 **13 个事件** ⇒ **横幅漏报 9 个**（含 `mairui_ztgc` 18:40）。

⚠ **为什么这不是"少一行字"**：那天早盘我就是**拿这行日志判断**
「18:40 的 mairui 事件加载了没有」—— 照它读，结论是**"没有"**，而它其实**已注册**。
⇒ 与「任务名在说谎」同一个形状：**标签不是行为**。

⇒ 双向夹逼（准则 05）：既断言"真 SCHEDULE ⇒ 全都在"，
   也断言"少一个 ⇒ 横幅也要少一个"（**否则一个恒定输出 13 个的假横幅也能过**）。
"""

from __future__ import annotations

from datetime import time

from src.agent.scheduler import SCHEDULE, schedule_banner


# ── ① 回归喂靶：今晚那个具体事件必须在横幅里 ────────────────────────────
def test_real_banner_contains_mairui_1840():
    """**已知坏样本的回归**：旧字面量印不出 18:40。这条现在必须绿。

    ⚠ 修之前，`banner` 里 `18:40` 与 `mairui_ztgc` 都不存在。
    """
    b = schedule_banner()
    assert "18:40" in b, f"横幅漏了 mairui_ztgc 的 18:40：{b!r}"


def test_real_banner_count_equals_schedule_len():
    """横幅里报的数量必须 == `len(SCHEDULE)`（旧字面量恒为 4）。"""
    b = schedule_banner()
    assert f"{len(SCHEDULE)} events" in b, f"数量不符：{b!r} vs len={len(SCHEDULE)}"


# ── ② 类别级：横幅覆盖 SCHEDULE 的**每一个**事件时刻 ─────────────────────
def test_banner_covers_every_scheduled_time():
    """**类别断言**（比逐例宽）：`SCHEDULE` 里每个时刻都必须出现在横幅里。"""
    b = schedule_banner()
    missing = [e[0] for e in SCHEDULE if e[1].strftime("%H:%M") not in b]
    assert not missing, f"横幅漏了这些事件：{missing}\n横幅={b!r}"


# ── ③ 反向：少一个事件 ⇒ 横幅必须跟着少（防"恒定输出"的假横幅）─────────
def test_banner_tracks_a_shrunken_schedule():
    """⚠ **双向的另一半**：喂一个少一项的 schedule ⇒ 横幅必须跟着变。

    判据：如果这条也绿、①也绿，才说明横幅真的是**派生**的，而不是又一个常量。
    """
    trimmed = [e for e in SCHEDULE if e[0] != "mairui_ztgc"]
    b = schedule_banner(trimmed)
    assert "18:40" not in b, f"输入里已无 18:40，横幅却还印着：{b!r}"
    assert f"{len(trimmed)} events" in b, f"数量没跟着变：{b!r}"
    assert len(trimmed) == len(SCHEDULE) - 1, "喂靶前提不成立（修剪没生效）"


# ── ④ 边界：空 schedule 也要自洽 ─────────────────────────────────────────
def test_empty_schedule_is_self_consistent():
    """空输入不该崩，且必须自报 0 —— ⚠ 不是"什么都打印"（那会掩盖问题）。

    ⚠⚠ **这条断言改过一次**：第一版写 `assert "0 events" in b` ——
    而**旧字面量** `"...20:00 events..."` 里 `2【0 events】` **恰好构成了那个子串**
    ⇒ 坏版本上它**假通过**（是喂靶当场抓出来的）。
    ⇒ 判据必须**锚在格式上**，不是靠子串碰巧：用 `startswith` 钉住 "Scheduler: 0 events"。
    """
    b = schedule_banner([])
    assert b.strip().startswith("Scheduler: 0 events"), f"空输入却报了非 0：{b!r}"


def test_banner_is_sorted_by_time():
    """横幅按时刻升序 —— 便于人一眼扫（不排序时 `pre_market 09:25` 会排在 `09:20` 前）。"""
    b = schedule_banner()
    import re
    times = re.findall(r"(\d{2}:\d{2})", b)
    assert times == sorted(times), f"未按时刻排序：{times}"
    # ⚠ 前提检查：真 SCHEDULE 确实不是天然有序的（否则这条测不出东西）
    raw = [e[1].strftime("%H:%M") for e in SCHEDULE]
    assert raw != sorted(raw), "前提不成立：SCHEDULE 本来就已排序，这条测不出排序行为"
