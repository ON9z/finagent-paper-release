# -*- coding: utf-8 -*-
"""守卫：`backlog_status.parse()` 给出的 `uid` 必须**唯一**。

## 为什么有它（2026-09-25 实测）

账本 **493 条 / 399 个不同 id** ⇒ **44 个 id 重号（涉 138 条）**，其中 **15 个「一开一闭」**；
⚠ 连 **(节, id) 也仍有 5 组重复**（涉 10 条，如「真待办 · P0」里 `1`/`7`/`8`/`9` 各两行）。
⇒ 「这条收口了吗」在没有消歧地址时**没有唯一含义**，任何按 id 的自动动作都会**静默串味**。

## 这个守卫守什么、不守什么

- ✅ **守**：`parse()` 产出的 `uid` 集合**无重复**，且**覆盖全部条目**。
  ⇒ 新的碰撞（新写进账本的重号）会**当场变红**，而不是等人再踩一次。
- ⛔ **不守**：`uid` 的**稳定性** —— 它带出现序，**插入一行会让后面的序号漂移**。
  ⇒ 引用请照旧写「节名 + id」，⛔ 别把 `uid` 当主键写进文档。

## 空泛性自证

`test_uid_guard_is_not_vacuous` 断言**枚举面非空**（条目数 > 100）。
⛔ 否则「零重复」与「根本没枚举到东西」不可区分 —— 本仓已有过这种恒真假绿。
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import backlog_status as bs  # noqa: E402


def _uids() -> list[str]:
    d = bs.parse()
    return [str(it.get("uid", "")) for s in d["sections"] for it in s["items"]]


def test_uid_guard_is_not_vacuous():
    """⚠ 枚举面必须非空，否则下面的断言恒真。"""
    u = _uids()
    assert len(u) > 100, (
        "只枚举到 %d 条 ⇒ 判据面异常，本守卫会变成恒真的假绿" % len(u))


def test_every_item_has_a_uid():
    d = bs.parse()
    missing = [it.get("id") for s in d["sections"] for it in s["items"] if not it.get("uid")]
    assert not missing, "这些条目没有 uid ⇒ parse() 的后置 pass 没覆盖到它们：%r" % missing[:10]


def test_uids_are_unique():
    u = _uids()
    dup = sorted({x for x in u if u.count(x) > 1}) if len(u) < 5000 else []
    assert not dup, (
        "uid 重复 ⇒ 账本里出现了【同一节内同一 id】的新碰撞：%r\n"
        "⇒ 先看它是真条目还是【摘要/留底表被解析器当成了条目】；\n"
        "⛔ 不要靠改 uid 生成规则来消音（那会把缺陷藏起来）。" % dup[:10])


def test_uid_disambiguates_the_known_collisions():
    """⭐ 已知的 5 组同节同 id：它们必须各自拿到不同的 uid（否则等于没消歧）。"""
    d = bs.parse()
    by_title_id: dict[tuple[str, str], list[str]] = {}
    for s in d["sections"]:
        for it in s["items"]:
            by_title_id.setdefault((s["title"], str(it.get("id"))), []).append(str(it["uid"]))
    collided = {k: v for k, v in by_title_id.items() if len(v) > 1}
    assert collided, (
        "⚠ 一条同节同 id 都没有 ⇒ 要么账本真的修好了，要么**这个判据失效了**"
        "（本仓实测有 5 组）⇒ 先查是不是 parse() 的行为变了，⛔ 别直接删这个测试。")
    for k, v in collided.items():
        assert len(set(v)) == len(v), (
            "同节同 id 的 %r 拿到了重复 uid %r ⇒ 消歧失败" % (k, v))
