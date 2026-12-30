"""`cleanup_noise` 必须【保留】负着未履行义务的行 (`outcome='pending'`)。

⚠ 本文件是事故 `docs/incident-20261003-buy-channel-deleted-by-cleanup.md` 的回归锁。
⭐ 判据（2026-10-03）：旧谓词 `importance < ? AND date < ?` **无义务检查** ⇒
   `reflector.py` 默认分 0.3（< 阈值 0.35）的「未成交决策」行，一旦 T+N 回填因
   `check_date` 撞非交易日而失败、停在 `pending`，就会被本条在满 3 天后删掉。
   ⇒ ⭐ `test_pending_below_threshold_survives` 在**修前必红**（喂靶已验）。

⚠ 双向（准则5）：本文件**同时**断言「不该删的没删」和「该删的还删」——
   单向断言对「放松」方向失明，所以必须有 `_is_deleted` 那几条。
"""
from __future__ import annotations

import datetime as dt
import os
import tempfile

import pytest

from src.agent.memory import AgentMemory


@pytest.fixture
def mem():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    m = AgentMemory(db_path=path)
    yield m
    m._get_conn().close()
    os.unlink(path)


def _days_ago(n: int) -> str:
    return (dt.date.today() - dt.timedelta(days=n)).isoformat()


def _live(mem, *, importance: float, age_days: int, outcome, content: str,
          category: str = "trade_decision") -> int:
    """写一行【显式指定 importance/date/outcome】的记忆，返回 id。

    ⚠ `category` 可覆盖：`trade_decision` 的指纹是「方向:代码」、`market_observation`
      是 `md5(content[:60])` —— 两者都会把「前 60 字符相同」的探针行**合并掉**
      ⇒ 第 2 条谓词的探针必须换一个走 `md5(content[:80])` 兜底的类别。
    """
    return mem.remember(
        category=category,
        content=content,
        outcome=outcome,
        importance=importance,
        date=_days_ago(age_days),
    )


def _is_deleted(mem, row_id: int) -> bool:
    cur = mem._get_conn().execute("SELECT 1 FROM agent_memories WHERE id = ?", (row_id,))
    return cur.fetchone() is None


# ── ① 喂靶核心：修前必红 ──────────────────────────────────────────────────────

def test_pending_below_threshold_survives(mem):
    """⭐ 默认分 0.3 的 pending 行（未成交决策的典型形态）**不许**被删。

    ⚠ 这正是 2026-09-22/09-23 那 6 条 BUY 决策的形态：0.3 + pending + 够老。
    """
    rid = _live(mem, importance=0.3, age_days=6, outcome="pending",
                content="BUY 300750: 置信度67%, 信号日+2.53%, 未成交, 结果: 待T+N确认.")

    deleted = mem.cleanup_noise(min_importance=0.35, max_age_days=3)

    assert deleted == 0, f"⛔ 删了 {deleted} 行 —— pending 的义务行不许删"
    assert not _is_deleted(mem, rid), "⛔ 那条 pending 行被删了（回填作业再也找不到它）"


# ── ② 双向：该删的还必须删（⛔ 防止「全保护」式的过度修复）────────────────────

def test_backfilled_below_threshold_is_deleted(mem):
    """已回填到 loss 的 0.3 行 —— 义务已履行 ⇒ 仍按原语义删除。"""
    rid = _live(mem, importance=0.3, age_days=6, outcome="loss",
                content="SELL 002475: 置信度60%, 未成交, 结果: loss")

    deleted = mem.cleanup_noise(min_importance=0.35, max_age_days=3)

    assert deleted == 1, "⛔ 义务已履行的低分行应当仍被删（否则是过度修复）"
    assert _is_deleted(mem, rid)


def test_null_outcome_below_threshold_is_deleted(mem):
    """⚠ NULL 陷阱：`outcome IS NULL` 的行**必须仍可删**。

    若谓词写成 `outcome != 'pending'`（不带 COALESCE），SQL 里 NULL 比较求值为 NULL(非真)
    ⇒ 这些行会被**误保护**。实测生产库 outcome 为 NULL 的有 533 条 ⇒ 影响面很大。
    """
    rid = _live(mem, importance=0.3, age_days=6, outcome=None,
                content="market_observation: 无 outcome 的低分旧行")

    deleted = mem.cleanup_noise(min_importance=0.35, max_age_days=3)

    assert deleted == 1, "⛔ outcome 为 NULL 的低分旧行被误保护了（COALESCE 丢了？）"
    assert _is_deleted(mem, rid)


# ── ③ 阈值边界（⭐ 加固放在【测试】里，⛔ 不是运行时守卫）────────────────────

@pytest.mark.parametrize("imp,should_delete", [
    (0.349, True),    # 阈下 ⇒ 删
    (0.35, False),    # ⭐ 恰好压在阈值上：严格 `<` ⇒ 留（生产库现有 24 行靠这一条活着）
    (0.351, False),   # 阈上 ⇒ 留
])
def test_threshold_boundary(mem, imp, should_delete):
    rid = _live(mem, importance=imp, age_days=6, outcome="loss",
                content=f"boundary probe imp={imp}")

    mem.cleanup_noise(min_importance=0.35, max_age_days=3)

    assert _is_deleted(mem, rid) is should_delete, (
        f"⛔ imp={imp}: 期望 {'删' if should_delete else '留'}，实测相反")


# ── ④ 年龄边界 ───────────────────────────────────────────────────────────────

def test_age_boundary_recent_rows_survive(mem):
    """`date < cutoff` 是严格小于 ⇒ 恰好 cutoff 当天的行仍在。"""
    cutoff_day = _days_ago(3)
    mem.remember(category="trade_decision", content="exactly at cutoff, low imp",
                 outcome="loss", importance=0.3, date=cutoff_day)
    older = _live(mem, importance=0.3, age_days=4, outcome="loss",
                  content="one day past cutoff, low imp")

    deleted = mem.cleanup_noise(min_importance=0.35, max_age_days=3)

    assert deleted == 1, "⛔ 只有【严格早于】cutoff 的那行该被删"
    assert _is_deleted(mem, older)


# ── ⑤ 事故复现：09-28 那一趟的口径 ────────────────────────────────────────────

def test_20260928_pass_shape_keeps_all_six(mem):
    """复刻 09-28 那一趟的形态：6 条 0.3+pending、够老 ⇒ 修后**一条不丢**。

    ⚠ 实测：09-28 备份有、09-29 备份没有的正是 6 条这样的行
      （全 trade_decision / 全 importance=0.3 / 全 date∈{09-22,09-23} / 全 BUY）。
    """
    ids = [
        _live(mem, importance=0.3, age_days=6, outcome="pending",
              content=f"BUY {code}: 置信度67%, 信号日+2.53%, 未成交, 结果: 待T+N确认.")
        for code in ("300750", "002475", "603259", "002594", "688981", "000725")
    ]
    # 掺一条【该删的】，证明删除通路本身是活的（⛔ 不是「因为没删任何东西」才通过）
    victim = _live(mem, importance=0.3, age_days=6, outcome="loss",
                   content="SELL 000001: 置信度60%, 未成交, 结果: loss")

    deleted = mem.cleanup_noise(min_importance=0.35, max_age_days=3)

    assert deleted == 1, "⛔ 只该删那一条义务已履行的"
    assert all(not _is_deleted(mem, i) for i in ids), "⛔ 6 条 pending 里有的被删了"
    assert _is_deleted(mem, victim), "⛔ 删除通路整个失效了（假绿）"


# ── ⑥ 第 2 条谓词的孪生缺陷（准则17：半个修复比没有修复更误导）─────────────────

# ⚠ 必须 ≥60 字符：第 2 条谓词按 `SUBSTR(content,1,60)` 分组，
#   若差异落在前 60 字符内，分组就组不起来（探针会假绿）。
_PFX = ("BUY 300750: 置信度67%, 信号日+2.53%, 未成交, 结果: 待T+N确认. "
        "理由: 分组去重探针专用填充串")


def test_clause2_prefix_dedup_keeps_pending(mem):
    """⭐ `cleanup_noise` 的**第 2 条谓词**（:655-675，同 category+date+前60字符
    分组、`cnt>3` 时只留最高分）**同样**不许吃掉 `outcome='pending'` 的义务行。

    ⚠ 这是第 1 条谓词的孪生：2026-10-03 只给第 1 条加了 `outcome` 守卫
      （提交 4e6c065），第 2 条当时**无守卫** ⇒ 同一场事故可以从另一条路复发。
    ⚠ 为何用 `category="general"`：`trade_decision` 的指纹是「方向:代码」、
      `market_observation` 是 `md5(content[:60])` —— 两者都会把这 4 行**合并成 1 行**，
      分组就永远到不了 `cnt>3`，探针会**恒真**（准则6）。
    """
    assert len(_PFX) >= 60, "⛔ 前缀不足 60 字符 ⇒ 差异落进分组键 ⇒ 本测试恒真"

    day = _days_ago(1)          # 近 3 天窗口内 ⇒ 只有第 2 条谓词可能命中
    hi = [_live(mem, category="general", importance=0.9, age_days=1, outcome="loss",
                content=_PFX + f" |hi{i}") for i in range(2)]
    pend = _live(mem, category="general", importance=0.3, age_days=1, outcome="pending",
                 content=_PFX + " |pend")
    doomed = _live(mem, category="general", importance=0.3, age_days=1, outcome="loss",
                   content=_PFX + " |loss")

    # ⚠ 前置条件必须当场量：分组不到 4 行 ⇒ 第 2 条谓词根本不会跑（没跑 ≠ 通过）
    n_group = mem._get_conn().execute(
        "SELECT COUNT(*) FROM agent_memories WHERE date = ? AND SUBSTR(content,1,60) = ?",
        (day, _PFX[:60])).fetchone()[0]
    assert n_group == 4, f"⛔ 前置不成立：该分组只有 {n_group} 行（需 4 行才触发 cnt>3）"

    mem.cleanup_noise(min_importance=0.35, max_age_days=3)

    assert not _is_deleted(mem, pend), (
        "⛔ 第 2 条谓词吃掉了 pending 义务行 —— 孪生缺陷没修（只修了第 1 条）")
    assert _is_deleted(mem, doomed), (
        "⛔ 该删的低分【已回填】行没删 ⇒ 第 2 条谓词整个失效（假绿）")
    assert all(not _is_deleted(mem, i) for i in hi), "⛔ 组内最高分的行不该被删"
