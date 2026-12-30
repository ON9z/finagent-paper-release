# -*- coding: utf-8 -*-
"""回归锁：`close_admit.py` 的 **A3 口径**（⭐ 2026-10-06 收窄）。

## 它防的是什么（一手实伤，可复跑）
A3 的旧实现 = `RESIDUAL = ("待","未","尚未","TODO","下次","还需要","仍需")` 的**整格朴素子串**
⇒ 账本已收口 **304** 行里 **208 行（68%）** 命中 —— 而其中绝大多数是：
  ① 诚实的**证据边界**（`未核 / 未复跑`）—— 本仓明文要求产物写出这种边界；
  ② **历史引用**（引号里引上一轮的原文）。
⇒ ⭐ 判据偏离了它**自己声明的靶子**（「『已收口』与『还需 X』同格 = 假收口」）。

## ⚠ 与 `tests/test_pending_waiting_group_caliber.py` 同族
那道闸守「**等你**那一组的人口口径**收窄了且被披露**」；本闸守「**A3 的残余谓词**口径收窄了」。

⚠ 只读；⛔ 不写账本、⛔ 不碰生产库、⛔ 本闸不重开任何条目。
"""
from __future__ import annotations

import importlib.util
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# ⚠ 下界（准则：数出来的闸必须断言下界，⛔ 否则把表清空也全绿）
MIN_CASES = 10


def _close_admit():
    """⚠ 直接 import **生产实现**（⛔ 不复制一份词表 —— 准则 32：量到的那一份必须就是写下的那一份）。"""
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("_ca_a3", ROOT / "scripts" / "close_admit.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


CA = _close_admit()


def test_feed_table_has_a_floor_and_covers_both_directions():
    """⛔ 防「表被清空 ⇒ 恒绿」：断言条数下界 + 两个方向都存在。"""
    cases = CA._A3_CASES
    assert len(cases) >= MIN_CASES, "⛔ 喂靶表只剩 %d 条（下界 %d）⇒ 判据可能被清空成恒真" % (
        len(cases), MIN_CASES)
    wants = {bool(c[2]) for c in cases}
    assert wants == {True, False}, "⛔ 喂靶表只有单向样本 ⇒ 对另一个方向失明（准则05）"


def test_module_selftest_passes():
    """⭐ 模块自带的双向喂靶（= `python -X utf8 scripts/close_admit.py --selftest-a3`）。"""
    assert CA._selftest_a3() == 0, "⛔ A3 双向喂靶没绿"


# ── 逐条独立断言（⚠ 独立于上表：表被清空时这几条仍会咬）─────────────────────────
def test_known_bad_is_red():
    """真残余 ⇒ 必须红（⛔ 不许因为「未做完」不在词表里就放绿）。"""
    assert CA.a3_hits("✅ 已处置；仍未做完的事：过一次代码级复核。"), "⛔ 真残余没红"
    assert CA.a3_hits("已处置。下一步复核。"), "⛔ 无 ✅ 时被**空满足** ⇒ 假绿（最坏方向）"


def test_evidence_boundary_and_history_are_green():
    """⭐ 两个**假阳性**来源都必须绿：诚实的证据边界、引号里的历史引用。"""
    assert not CA.a3_hits("✅ 已处置；⛔ 未核：本条只量了账户空间的形状。"), "⛔ 证据边界被误判为残余"
    assert not CA.a3_hits("✅ 已处置。上一轮原文：「…仍需一次代码级复核」；本轮已复跑，exit 0。"), \
        "⛔ 历史引用被误判为残余"


def test_narrowing_is_not_a_relaxation_to_always_green():
    """⭐ 反向夹逼：口径**不是**「一律放绿」—— 残余谓词仍必须被抓。"""
    for bad in ("仍需复核", "还需要一次回填", "待办：补测试", "尚未完成", "下一次复核", "须再跑一遍"):
        assert CA.a3_hits("✅ 已处置。" + bad), "⛔ 残余谓词 %r 没被抓" % bad


def test_old_caliber_would_have_failed_these_assertions():
    """⭐ 拿**已知坏（旧）实现**喂同一批样本：证明本测试能区分新旧（⛔ 不是恒真的仪式）。

    ⚠ 旧词表是**内嵌字面量**（⛔ 不用 `git show HEAD:` —— 一提交它就变成好样本）。
    """
    OLD = ("待", "未", "尚未", "TODO", "下次", "还需要", "仍需")
    C = "✅ 已处置；⛔ 未核：本条只量了账户空间的形状。"
    D = "✅ 已处置。上一轮原文：「…仍需一次代码级复核」；本轮已复跑，exit 0。"
    assert [w for w in OLD if w in C], "⛔ 喂的样本连旧口径都不收 ⇒ 证明不了旧口径会假红"
    assert [w for w in OLD if w in D], "⛔ 同上"
    assert not CA.a3_hits(C) and not CA.a3_hits(D), "⛔ 新口径在这两条上没比旧口径好 ⇒ 收窄没生效"


def test_a3_is_reachable_from_the_cli():
    """⭐ 判据必须在**自动通路**上（⛔ 一条不在任何通路上的断言 = 不存在）
    ⚠ 这里只断言「A3 的实现是可导入的纯函数 + main 里被调用」，⛔ 不重复跑整个 CLI。"""
    src = (ROOT / "scripts" / "close_admit.py").read_text(encoding="utf-8")
    assert re.search(r"hits = a3_hits\(close_txt\)", src), "⛔ main 里没接线到 a3_hits"
