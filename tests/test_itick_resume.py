"""itick 续跑 `et` 的三种边界（#135）。

缺陷: `pull_itick_all.py` 的 `existing_symbols` 取 **MAX(trade_date)** 当续跑起点,
而 itick 的翻页方向是 **新→旧**(`et = earliest - 1` 越翻越旧)。
⇒ `et = MAX - 1` 等于「从最新日期重新往旧翻」= **把整段历史重拉一遍**,
`--resume` 根本没跳过。要跳过必须用 **MIN**(已拉到的最旧处)继续往更旧翻。

三种边界(用户 09-17 评审 #1 —— 不定义就可能引入新 bug):
  ① 全新标的(库内无记录)   → et = None   (从 NOW 起翻)
  ② 部分完成(被中断/截断)   → et = MIN-1  (从已拉到的最旧处继续)
  ③ 已拉完                 → 跳过        (没有更旧的可拉)

⚠ 本文件**先于修复**写成: 在旧实现上应当 FAIL(红), 修复后 PASS(绿)。
"""
from __future__ import annotations

import datetime as _dt

import pytest

# 被测逻辑（修复后应存在）——从 scripts/pull_itick_all.py 导入
from scripts.pull_itick_all import resume_et


def _ms(iso: str) -> int:
    return int(_dt.datetime.fromisoformat(iso).replace(
        tzinfo=_dt.timezone.utc).timestamp() * 1000)


# ── ① 全新标的 ────────────────────────────────────────────────────────────

def test_fresh_symbol_starts_from_now():
    """库内无记录 → et=None（不是 0，不是 MAX）。"""
    assert resume_et(min_date=None, max_date=None) is None


# ── ② 部分完成 ────────────────────────────────────────────────────────────

def test_partial_symbol_resumes_from_oldest():
    """**核心**: 续跑起点必须是 **MIN-1**(最旧处再往前)，不是 MAX-1。"""
    mn, mx = "2022-08-18", "2026-09-17"
    et = resume_et(min_date=mn, max_date=mx)
    assert et == _ms(mn) - 1, (
        f"续跑起点应是 MIN({mn}) - 1ms, 实际 {et} —— 若为 MAX 则会把整段历史重拉(#135)"
    )
    assert et != _ms(mx) - 1, "用 MAX 起算 = 从头重拉, 这正是 #135"


# ── ③ 已拉完 ──────────────────────────────────────────────────────────────

def test_exhausted_symbol_is_skipped():
    """拉到源的最早可用日 → 没有更旧的可拉 → 跳过(sentinel)。"""
    et = resume_et(min_date="2006-09-22", max_date="2026-09-17",
                   earliest_available="2006-09-22")
    assert et is None or et == "SKIP" or et is False, (
        "已到源起点却仍返回 et → 会空转一轮(浪费 1 次配额)"
    )


# ── 边界: MIN==MAX(只拉到一天) ─────────────────────────────────────────────

def test_single_day_still_resumes_from_that_day():
    et = resume_et(min_date="2026-09-17", max_date="2026-09-17")
    assert et == _ms("2026-09-17") - 1


# ── 边界: 无 --resume 时必须不受影响 ───────────────────────────────────────

def test_no_resume_flag_ignores_db_state():
    """不带 --resume → et 恒为 None（从 NOW 起），与库内状态无关。"""
    assert resume_et(min_date="2022-01-01", max_date="2026-09-17", resume=False) is None
