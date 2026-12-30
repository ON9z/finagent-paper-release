# -*- coding: utf-8 -*-
"""⭐ 闸：**首标记与格内是否自相矛盾** —— `✅` 后面紧跟一个「还要做事」的词，只许减、⛔ 不许增。

## 它盯的形状

账本里有一族行，状态格长这样：**`✅ 待办 …` / `✅ 待做 …` / `✅ 待裁 …` / `✅ 待核 …`**
⇒ ⚠ 而 `_is_done` **只看首标记**（`✅` ∈ `DONE_MARKS`）⇒ ⭐ **这些行被算成【已收口】**
   ⇒ ⚠ **它们在「未收口」里是【隐形】的**，⚠ 而格内文字说「还有事要做」✓

## ⭐⭐ 为什么这不是我一时看错：**本仓【自己】认定过这个形状是坏的**

提交 **`3acfa9c`**（09-25 15:36）逐字：
> 「feat(账本+解析器): D12 批 B 类 13 条改判为【记录/已裁决】—— **两枚只认首标记的登记标记**」
> 「【新标记】`🧊` 已裁决（设计如此）· `📝` 记录（非待办）—— **与 `✅` 语义分开**
>   ⚠ 动机: 旧的符号表里**只有 `✅` 能表达「不是待办」⇒ `✅` 被迫一符二义**,
>   与本仓「**状态符号一义**」冲突」

⇒ ⭐⭐ **即：本仓的【设计方向】就是让 `✅` 不再兼表「不是待办」**，
   而**这一族正是那个「一符二义」的残留** ✓
⚠ **且它之后还有新的进来**：`git log -S "✅ 待办"` 在 `3acfa9c..HEAD` 上有 **2 笔**
   （`27d559a` 09-27 12:03 · `3651e15` 09-27 22:20，都是 U9 相关）⇒ ⭐ **废弃形状在回归** ✓

## ⛔⛔ 本闸**不做**什么（⚠ 重要）

⛔ **不改任何判决** —— ⚠ 这一族**逐条歧义**：有的尾巴写着「✅ 已收口…」（⇒ 首标记是**对的**），
   有的逐字「待裁 A 还是 B」（⇒ 首标记**错了**）。
⛔ **不把它算进「未收口」** —— ⚠ 「未收口」是**状态机**的口径，⛔ 本闸不替它改口径。
⭐ **本闸只做一件事**：**让这个数可见、且不许涨** ✓

⚠ 只读；⛔ 不写账本、⛔ 不碰生产库。
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import backlog_status as BS  # noqa: E402

# ⭐ 本闸盯的形状：首标记 `✅` 后面**紧跟**一个「还要做事」的词。
# ⚠⚠ 2026-09-28 订正：**判据不再在本文件里写第二份** —— 原来这里有一条独立的正则，
#   而 `_ledger_edit.py`（**制造这个形状的那个工具**）不知道它 ⇒ ⭐ 我一晚上两次
#   （`A112`/`A76`）用它造出这个形状，两次都被**事后**拦下。
#   ⇒ ⭐ **单一来源**：`backlog_status.PENDING_AFTER_DONE_MARK`（共享），
#     工具**事前拒**、测试**事后抓**，两边同一个判据 ✓
#   ⚠ 本仓教训（「两张表各缺不同的词 ⇒ 改一处 ≠ 治好一类」）正是这条的理由。
PENDING_AFTER_DONE = BS.PENDING_AFTER_DONE_MARK
# ⭐⭐ 2026-09-28 普查基线 = **26 行**（⚠ 见下：判据当天【加宽】过，基线随之重测）
#   ⚠⚠ 原基线是 **21**，而那时判据**只认 `✅`** ⇒ ⭐ 我在同一天发现它还漏一族：
#     **`📝 待办…` / `🧊 待裁…`**（`📝`=记录·`🧊`=已裁决，**都在 `NOT_TODO_MARKS` 里、同样让行变 done**）
#     ⇒ 实测那一族 **6 行**（`A54`/`A28`/`A78`/`A72`/`A69`/`A128`）⇒ ⭐ **其中 `A128` 是我当天造的**
#     ⇒ 加宽后基线 = 21 + 6 = **27**，⚠ 我先修掉自己造的 `A128` ⇒ **26** ✓
#   ⭐ 判据（写给下一个人）：**清单里出现「完成类标记 + 待办词」这种行时，先问「它的首标记是哪一种」——
#     ⛔ 别只盯 `✅`**（准则 23：造判据时要枚举它该用在几处；准则 18：照「见过的那一次」造的守卫是单向的）。
MAX_AMBIGUOUS = 20
# 2026-09-30 05:4x 收紧 22 -> 20（实测）：`W43` 与 `W54` 的句首「待做」同为【过期的框】——
#   ⭐ `W43` 尾段逐字已写「按契约『某类 0 必须写【无对象/不适用 + 理由】』收口」；
#   ⭐ `W54` 自己就写着「首标记停在『⏳ 待做』是**旧的**（写完代码没回改格）」⇒ 两行的 `✅` 都对 ✓
#   ⚠ **`W56` 故意不动**：它的「待办」是【故意的兜底】—— 工具 `--set-lead` 只收收口类，
#     ⛔ 没有「设开态首标记」的入口 ⇒ 只能靠 append 子串把它翻回开 ⇒ ⚠ **改它 = 静默关掉它** ✗

# 2026-09-30 05:1x 收紧 23 -> 22（实测）：`W39` 的句首那个「**待做**」是【过期的框】——
#   ⭐ 它自己的收口证据是**三层**的（日志 `[EXIT] code=0` · ⭐ **库侧独立证实**
#   `valuation_baostock_hist` 的 `date` 上界 = 窗口上界 · 谁调它 = `run_backfill_10yr.bat` 手动链）
#   ⇒ ⭐ **首标记 `✅` 是对的**，只把那两个字标掉 ⇒ 它离开歧义集 ✓
#   ⭐ 仍按既有判据：**实测低于基线 ⇒ 同轮把基线拉到实测值**（否则空出的名额会被新行占掉）✓

# 2026-09-30 01:0x 收紧 25 -> 23（实测）：`A54` 首标记被**订正**（真读：格内自陈「未核」子项
#   + 「不会自己变绿」）· `A34` **撤回**了那次订正（格内 :1696 逐字「已裁定：不做」⇒ 原 ✅ 对），
#   ⚠ 而它的注记把首标记与「待办」之间的歧义**解释掉了** ⇒ 也不再算歧义行。
#   ⭐ 仍按本文件既有判据：**实测低于基线 ⇒ 同轮把基线拉到实测值**（否则空出的名额会被新行占掉）。

# ⭐⭐ 2026-09-30 收紧 26 → **25**（⚠ **收紧，⛔ 不是放宽**）：
#   ⭐ 实测（跑 `scripts/_census_ambiguous_marks_20260929.py`，判据 = 权威 `creates_ambiguous_head`）
#   ⇒ **当前 25 行**；⭐ 减的那 1 条是 `A37`（它已从 `✅ 待办` 改成 `✅ 已闭 2026-09…`）✓
#   ⚠ **为什么必须跟着降**：⭐ 本闸的意图是「**只许减不许增**」；
#     ⚠ 若基线停在 26，就**空出了一个名额** —— 后面**新造一条**歧义行仍会全绿 ✓
#   ⇒ ⭐ 判据：**每次实测低于基线 ⇒ 同轮把基线拉到实测值**（否则那条上限是浮的）✓

MIN_CLOSED = 150          # ⚠ 下界：已收口行不得少于这个（⛔ 防解析塌了还全绿）


def _ambiguous() -> list:
    d = BS.parse()
    return [it for s in d["sections"] for it in s["items"]
            if PENDING_AFTER_DONE.match(it.get("status") or "")]


def test_census_is_not_vacuous():
    """⭐ 下界：解析不得塌 —— ⛔ 「没跑」不等于「通过」。"""
    d = BS.parse()
    closed = [it for s in d["sections"] for it in s["items"]
              if BS._lead_mark(it.get("status") or "") in BS.DONE_MARKS]
    assert len(closed) >= MIN_CLOSED, (
        "⛔ 已收口行只解析出 " + str(len(closed)) + "（下界 " + str(MIN_CLOSED) + "）"
        "⇒ 账本/解析器坏了，本闸通过无意义")
    assert len(_ambiguous()) > 0, (
        "⛔ 这一族一条都没有 ⇒ ⚠ 只可能是解析坏了：⛔ 别据此宣布「已经没有了」")


def test_ambiguous_marks_do_not_grow():
    """⭐⭐ 核心：**「`✅` + 一个待办词」的行数只许减、⛔ 不许增**。

    ⚠ 为什么是上界而不是「清零」：⚠ 清零 = **逐条改判决**（⚠ 有的首标记是对的）
      ⇒ ⛔ 那是【决定】，归用户点名（本仓 `_ledger_edit.py --set-lead` 只收收口类，逐字要求人工确认）。
    """
    bad = _ambiguous()
    assert len(bad) <= MAX_AMBIGUOUS, (
        "⛔ 「首标记 ✅ 但紧跟一个【待办词】」从 " + str(MAX_AMBIGUOUS) + " **涨到** "
        + str(len(bad)) + " ⇒ ⭐ 又有一行把「还有事」标成了「已收口」。\n"
        "   ⭐ 本仓的设计方向（提交 `3acfa9c` 逐字）：引入 `🧊`(已裁决) / `📝`(记录) "
        "**就是为了让 `✅` 不再兼表「不是待办」** ⇒ ⛔ 别再用 `✅ 待办`。\n"
        "   ✅ 该用：真的还有事 ⇒ **首标记用 `⏳`/`⛔`/`🚧`**；"
        "纯登记/已裁决 ⇒ **`🧊`/`📝`**。\n"
        "   本次新增的：\n  " + "\n  ".join(
            "%s | %s" % (it["uid"][:56], (it["status"] or "")[:40]) for it in bad[-12:]))


def test_guard_fails_on_known_bad(monkeypatch):
    """⭐⭐ 自证：拿【已知会失败】的样本喂 ⇒ 必须真的红。"""
    me = sys.modules[__name__]
    real = _ambiguous()

    def fake(extra=1):
        out = list(real)
        for i in range(extra):
            out.append({"uid": "__ZZ__#feed%d" % i, "id": "ZZ", "status": "✅ 待办 喂靶",
                        "desc": "喂靶", "trigger": "", "done": True, "kind": "A"})
        return out

    monkeypatch.setattr(me, "_ambiguous", lambda: fake())
    monkeypatch.setattr(me, "MAX_AMBIGUOUS", len(real))
    with pytest.raises(AssertionError):
        test_ambiguous_marks_do_not_grow()
    monkeypatch.undo()

    # ⭐ 第二方向：下界抬高 ⇒ 非空/下界断言必须红（⚠ 证它真的会拦「解析塌了」）
    monkeypatch.setattr(me, "MIN_CLOSED", 10 ** 6)
    with pytest.raises(AssertionError):
        test_census_is_not_vacuous()
    monkeypatch.undo()


def test_calibrated_samples():
    """⭐⭐ 已校准样本：⭐ 该判「矛盾」的与该判「不矛盾」的（⚠ 合成样本，⛔ 不动账本）。"""
    should_flag = {
        "✅ 待办": True, "✅ 待做（先判 X）": True, "✅ 待裁：A 还是 B": True,
        "✅ 待核。判据：逐条读": True, "✅ 待用户裁决": True,
    }
    should_not = {
        "✅": False, "✅ 已收口（2026-09-25）": False, "⏳ 待办": False,
        "📝 记录（非待办）": False, "🧊 已裁决（设计如此）": False,
        "✅ 完成 14:58（见下）": False, "✅（原标记：开；2026-09-28 批处理订正）": False,
    }
    for txt, want in list(should_flag.items()) + list(should_not.items()):
        got = bool(PENDING_AFTER_DONE.match(txt))
        assert got == want, (
            "⛔ 校准失败：%r 期望判「矛盾」=%s 实测=%s ⇒ ⭐ 尺子坏了，⛔ 别信上面任何数"
            % (txt, want, got))
