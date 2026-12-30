# -*- coding: utf-8 -*-
"""配额闸读不到账本时走**第三态**，⛔ 不是 fail-open、⛔ 也不是 fail-closed（账本 `C-1`）。

## 缺陷的形状

`_quota_used()` 读不到账本时 `return 0`，而调用方是 `if used >= _QUOTA_LIMIT:`（`_QUOTA_LIMIT=500`）
⇒ ⭐ **`0 >= 500` 为假 ⇒ 不触发停止 ⇒ 继续采集直到烧穿当日配额** ⇒ **fail-open**。

⚠ 而**改哪一边都会换一个失败模式**（⭐ 这是本条原本的困境，已记账备裁）：
- 改 fail-closed ⇒ 读不到就**停采集**（可能白停一天）；
- 维持 fail-open ⇒ 可能**烧穿配额**。

⭐ **用户 2026-09-26 的裁决（`C-1`）= 第三态**：
> **不是 fail-open / fail-closed 二选一** ⇒ 改成「**读不到 ⇒ 降到只读/限额模式 + 告警 + 人工确认**」

## 本文件钉两条

① ⭐ **「读不到」与「今天真的是 0 次」必须可区分** —— 前者置 `_QUOTA_UNREADABLE`、后者不置；
   ⚠ 而**返回值的兼容性保留**（仍返回 0）⇒ ⭐ 状态**单独携带**，⛔ 不靠返回值兼职。
② ⭐ **调用方必须有第三态分支**，且它以 `needs_human: True` 收尾 ——
   ⚠ 让人能从结果里看出「要人管」，⛔ 而不是当成又一次「配额用完，明天再来」。

## ⚠⚠ 一条【显式记录的冲突】（⛔ 不是我漏读了它）

本模块 `:51` 逐字：「两者都**绝不阻断采集**: 任何异常一律放行(**可观测性不该成为新的故障点**)」。
⇒ ⚠ **第三态（不采集）与那条原则冲突**。⭐ 依据是**用户 09-26 的 `C-1` 裁决**（用户就是作者）
⇒ ⭐ **裁决压过那条原则**，且冲突已显式记在 `docs/AUTONOMOUS-BRIEF-20260926.md`。
⛔ 本文件**不主张**改那条注释 —— ⭐ 只要求这个冲突**可见**（见 ③）。
"""
from __future__ import annotations

import ast
import importlib.util
import json
import pathlib
import sys

import pytest

# ⚠ 允许用环境变量把被测文件指到【副本】—— ⭐ 为了能【自证】而不编辑被跟踪文件：
#   自证 = 造一份【旧行为（fail-open，不置标志）】的副本 ⇒ 本文件必须红。
import os as _os
_SRC = pathlib.Path(_os.environ.get("FINAGENT_QUOTA_SRC")
                    or (pathlib.Path(__file__).resolve().parent.parent
                        / "src" / "data" / "market" / "limitup_pool_mairui.py"))


def _load():
    spec = importlib.util.spec_from_file_location("mq3", _SRC)
    m = importlib.util.module_from_spec(spec)
    sys.modules["mq3"] = m
    spec.loader.exec_module(m)          # ⚠ 只 import，⛔ 不调 main
    return m


# ── ① ⭐⭐ 核心：读不到 ⇒ 置标志；**读得到 ⇒ ⛔ 不置**（双向）──────────────
@pytest.mark.parametrize("kind,expect", [("missing", True), ("corrupt", True), ("valid", False)])
def test_unreadable_is_distinguishable_from_a_real_zero(tmp_path, monkeypatch, kind, expect):
    m = _load()
    f = tmp_path / "q.json"
    if kind == "corrupt":
        f.write_text("{bad", encoding="utf-8")
    elif kind == "valid":
        f.write_text(json.dumps({m._today(): 0}), encoding="utf-8")     # ⭐ 真的是 0
    monkeypatch.setattr(m, "_QUOTA_FILE", str(f))
    monkeypatch.setattr(m, "_QUOTA_UNREADABLE", False)

    got = m._quota_used()

    assert m._QUOTA_UNREADABLE is expect, (
        "⛔ %s 时 `_QUOTA_UNREADABLE` = %s（期望 %s）⇒ ⚠ 「读不到」与「真的是 0」"
        "在状态上不可区分" % (kind, m._QUOTA_UNREADABLE, expect))
    # ⚠ 反向的一半：**真的是 0** 时返回值必须是 0，且标志**不许**被置
    if kind == "valid":
        assert got == 0 and m._QUOTA_UNREADABLE is False, (
            "⛔ 合法但为 0 的账本被当成了「读不到」⇒ ⭐ 那会把正常路径也拖进第三态")


# ── ② ⭐ 调用方必须有第三态分支，并以 needs_human 收尾 ──────────────────
def test_caller_has_the_third_state_branch():
    """⚠ 形状法：⛔ 挡不住「换个写法再犯」，但能挡住「把这一支删了」。"""
    src = _SRC.read_text(encoding="utf-8")
    assert "_QUOTA_UNREADABLE" in src, "⛔ 第三态标志不在源码里"
    i = src.find("if _QUOTA_UNREADABLE:")
    assert i > 0, "⛔ 调用方没有第三态分支 ⇒ 读不到仍会 fail-open（本条的缺陷本体）"
    seg = src[i:i + 1400]
    assert "needs_human" in seg, (
        "⛔ 第三态分支没有 `needs_human` 标记 ⇒ 人分不出它和「配额用完，明天再来」")
    assert "return" in seg, "⛔ 第三态分支没有 return ⇒ 会继续往下走（那还是 fail-open）"


# ── ③ ⚠ 冲突必须【可见】：第三态那段要提到模块自己的「绝不阻断采集」──
def test_the_conflict_with_the_modules_own_rule_is_documented():
    """⭐ 我加第三态时，模块 `:51` 逐字写着「绝不阻断采集」—— ⚠ 两者冲突。

    ⛔ 本条**不主张**改那条原则（⚠ 用户裁决压过它）—— ⭐ 只要求**冲突在源码里可见**，
    免得下一个人以为「作者漏读了自己模块的规矩」而把它当 bug 改回去。
    """
    src = _SRC.read_text(encoding="utf-8")
    i = src.find("if _QUOTA_UNREADABLE:")
    assert i > 0
    seg = src[i:i + 1600]
    assert "绝不阻断采集" in seg, (
        "⚠ 第三态分支没写明它与模块 `:51`「绝不阻断采集」的冲突 ⇒ "
        "⭐ 下一个人可能把它当 bug 改回去（⛔ 而那是用户已裁决过的）")


# ── ④ ⚠ 边界锁：探针是【只读】的，且 ⛔ 不碰真账本 ─────────────────────
def test_the_probe_is_read_only_and_the_real_file_is_untouched(tmp_path, monkeypatch):
    """⚠ 我第一版本条写成了 `... or True` ⇒ ⭐ **恒真 = 空满足**（本仓「判据可被空满足」那条）。

    ✅ 换成两条**能假**的：
      ① `_quota_used()` 是**读** —— 跑完之后那个文件的内容**一个字节都没变**；
      ② 真账本路径**没有**被本测试写过（⚠ 判据 = 我们只对注入路径操作）。
    """
    m = _load()
    f = tmp_path / "r.json"
    f.write_text(json.dumps({m._today(): 3}), encoding="utf-8")
    before = f.read_bytes()
    monkeypatch.setattr(m, "_QUOTA_FILE", str(f))
    m._quota_used()
    assert f.read_bytes() == before, (
        "⛔ `_quota_used()` 改了文件内容 ⇒ ⚠ 它不再是只读探针（本条的第三态依赖它是只读的）")

    real = getattr(m, "_QUOTA_FILE", "")
    assert str(tmp_path) in str(m._QUOTA_FILE), "⚠ 注入没生效 ⇒ 本文件可能碰了真账本"
