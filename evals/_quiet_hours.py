# -*- coding: utf-8 -*-
"""常设静默时段（用户规矩，最高规格）—— 一条**共用**的判据，⛔ 各脚本各写一份。

> 用户原话：「工作日北京时间 09:00 至 12:00 以及 14:00 至 18:00，没有什么特殊情况，
> 尽量不进行 api 调用，其余时间段都可以（包含中国法定节假日全天、调休安排需要正常上班的
> 周末日期）」；谷/峰计费：工作日那两个窗口为**峰**，其余与周末/节假日全为**谷**。
> 「夜里可以推！」

## 它存在的理由（2026-10-23 实伤）
本仓的老师跑分器（`evals/exam_v5_teacher.py`）**没有任何时钟检查**。
2026-10-23（周五）**10:08–10:12** 我在峰时窗口里连跑三把尺 ——
`hard_ruler_v6_mapping`（31×5）· `hard_ruler_v7_argname`（68×3）· `hard_ruler_v8_argstated`（240×3）
= **1079 次 API 调用**（逐一取自 transcript 的 UTC 时间戳 02:08–02:13Z 与三份产物 `meta.secs`）。
⇒ 判据不能只写在文档里：**一条不在自动通路上的断言 = 不存在**。

## 覆盖面普查（2026-10-23 10:5x 实测，⛔ 不是「我觉得接上了」）
| 域 | 直连 API / 读 key 的文件 | 已接闸 | 说明 |
|---|---:|---:|---|
| `evals/` | 3 | **3** | `exam_v5_teacher` · `_mc4_rationale_distill` · `_mc4_teacher_fill` |
| `scripts/` | 259 | **1** | 只有 `_ask_advisor.py`；其余 **214** 份是带日期的一次性脚本 + **44** 份无日期的 `_ask_deepseek_*` |
| `src/` | 2 | **0** | ⛔ **故意没接**：`llm_client.py` 是**生产**链路，改它 = 改生产行为 ⇒ 属裁决项 |

⚠ **⛔ 这是半个修复，且我把它写在明面上**（准则 17）：一个新写的 `_ask_deepseek_xxx.py` 仍能绕过闸。
   ⭐ 判据：**凡我要发 API 调用，入口必须是上表「已接闸」的那 4 个之一**；不是 ⇒ 先接闸再跑。

## ⛔ 它现在**没**建模的两件事（准则 18：别把它当双向守卫）
1. **法定节假日**：未建模 ⇒ 节假日的工作日会被判「峰」而**误拦**（安全方向，可用 `--allow-peak` 放行）。
2. **调休上班的周末**：未建模 ⇒ 那几天会被判「谷」而**误放**（⚠ **这是不安全方向**）。
   ⛔ 补它的前提是拿到官方的 2026 年放假/调休安排（本机没有 `chinese_calendar` 包，⛔ 也不在训练期间装包）；
   ⚠ 在补上之前，**调休周六/周日推 API 仍要人看一眼**。
"""
from __future__ import annotations

import datetime

PEAK_WINDOWS = ((9, 12), (14, 18))


def peak_now(now: datetime.datetime | None = None) -> tuple[bool, str]:
    """→ (是否峰时, 人读理由)。谷时返回 (False, ...)。"""
    now = now or datetime.datetime.now()
    if now.weekday() >= 5:
        return False, "周末（⚠ 调休上班的周末未建模）"
    h = now.hour + now.minute / 60.0
    for a, b in PEAK_WINDOWS:
        if a <= h < b:
            return True, "工作日 %02d:00–%02d:00 峰时" % (a, b)
    return False, "工作日谷时"


def gate(allow_peak: bool, calls: int, who: str = "",
         now: datetime.datetime | None = None) -> int | None:
    """峰时闸。→ `None` = 放行；→ `4` = 拒绝（调用方应 `return 4`）。

    ⭐ 只有**一个**实现（准则 23：这条检查该用在几处，就用几处）——
    各跑分脚本 ⛔ 不许自己再写一份时钟判断。
    `now` 只给自测用；生产调用一律省略（= 当场读钟）。
    """
    is_peak, why = peak_now(now)
    if not is_peak:
        if allow_peak:
            print("ℹ %s：现在是谷时（%s），--allow-peak 本次无作用。" % (who or "跑分", why))
        return None
    if allow_peak:
        print("⚠ %s：--allow-peak 峰时放行（%s），本次约 **%d** 次调用 —— "
              "这个事实必须写进产物 meta。" % (who or "跑分", why, calls))
        return None
    print("⛔ %s：现在是峰时（%s）。本次约 **%d** 次 API 调用。" % (who or "跑分", why, calls))
    print("   常设规矩：工作日 09:00–12:00 / 14:00–18:00 尽量不调 API；"
          "谷时 = 12:00–14:00 与 18:00–次日 09:00，及周末/节假日全天。")
    print("   确需在峰时跑 ⇒ 加 --allow-peak（产物 meta 应留 peak_override=true）。")
    return 4


def selftest() -> int:
    """双向自证：边界时刻必须落在正确的一侧（准则 10）。"""
    d = datetime.date(2026, 10, 23)          # 周五
    sat = datetime.date(2026, 10, 24)
    cases = [
        (datetime.datetime.combine(d, datetime.time(8, 59)), False),
        (datetime.datetime.combine(d, datetime.time(9, 0)), True),
        (datetime.datetime.combine(d, datetime.time(11, 59)), True),
        (datetime.datetime.combine(d, datetime.time(12, 0)), False),
        (datetime.datetime.combine(d, datetime.time(13, 59)), False),
        (datetime.datetime.combine(d, datetime.time(14, 0)), True),
        (datetime.datetime.combine(d, datetime.time(17, 59)), True),
        (datetime.datetime.combine(d, datetime.time(18, 0)), False),
        (datetime.datetime.combine(d, datetime.time(3, 0)), False),
        (datetime.datetime.combine(sat, datetime.time(10, 0)), False),
    ]
    bad = 0
    for t, want in cases:
        got, why = peak_now(t)
        mark = "✅" if got == want else "⛔"
        bad += (got != want)
        print("  %s %s 期望峰=%-5s 实得=%-5s %s" % (mark, t.strftime("%Y-%m-%d %a %H:%M"), want, got, why))

    # ⭐ gate() 本身也要双向自证：谷时放行 / 峰时拒绝 / 峰时+allow 放行
    print("\n-- gate() 三条 --")
    peak_t = datetime.datetime.combine(d, datetime.time(10, 0))
    valley_t = datetime.datetime.combine(d, datetime.time(12, 30))
    checks = [
        ("峰时·默认 ⇒ 必须拒(4)", gate(False, 720, "自测", peak_t), 4),
        ("峰时·--allow-peak ⇒ 必须放行(None)", gate(True, 720, "自测", peak_t), None),
        ("谷时·默认 ⇒ 必须放行(None)", gate(False, 720, "自测", valley_t), None),
    ]
    for label, got, want in checks:
        ok = got == want
        bad += (not ok)
        print("  %s %-38s 实得=%r" % ("✅" if ok else "⛔", label, got))

    print("\n%s" % ("✅ 13/13 双向正确（含 gate 的放行侧）" if not bad else "⛔ %d 条判错" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(selftest())
