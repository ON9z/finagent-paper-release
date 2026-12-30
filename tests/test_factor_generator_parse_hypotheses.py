# -*- coding: utf-8 -*-
"""回归锁 —— `factor_generator._parse_hypotheses` 的 `RATIONALE` **必须多行**（账本 `#352`）。

## 为什么立这道锁（2026-09-29 一手复现）
原模式是 `^\\s*RATIONALE\\s*[:：]\\s*(.+)$` + `re.MULTILINE`
⇒ ⚠ **`(.+)$` 只抓一行** ⇒ 模型写多段 rationale 时，**第 2 行起静默丢弃**。

⭐ **复现（喂【真函数】，⛔ 不是自编正则）**：3 行的样本 ⇒ **只活下来第一行（4 字符）**。
⭐ 而产物 `generated_factors/generation_audit.jsonl` 里 11 条的 rationale 长度 **34–94 字符**
   ⇒ ⭐ **与「只取第一行」一致** ✓

⚠ 而此前的记录把这件事写成「`rationale` 只是个 45–47 字符的**摘要字段**」——
⭐ **结论对、机制错**（[[work-style-mechanism-must-be-measured]]）：
真机制是**这行正则截断**，⛔ 不是「字段本来就是摘要」✓

## ⛔ 本锁**不覆盖**的一半（照实写）
`parts[0]`（首个 `NAME:` 之前的**前言**，即模型自己的推理过程）**依然被丢弃** ——
⭐ 那需要**新增一个字段**（= 改审计记录的形状）⇒ 单独立项，⛔ 不在本锁范围 ✓

## ⚠ 判据形状（双向，准则 [05]）
⛔ 只断言「三行都在」是不够的 —— ⚠ 那对「把整段都吞进来」的**放松方向失明**。
⇒ 所以本文件**同时**断言：⑴ 多行**全在** ⑵ 单行**不变** ⑶ ⭐ **代码围栏未被吞** ✓
"""
from __future__ import annotations

import re
import sys
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent.factor_generator import _parse_hypotheses  # noqa: E402

# ⚠ 从 git 历史里取【改前那一行】—— ⛔ 不凭记忆写（[[work-style-citation-needs-symbol-not-line]]）
OLD_PATTERN = r"^\s*RATIONALE\s*[:：]\s*(.+)$"

MULTI = (
    "NAME: multi_probe\n"
    "RATIONALE: 第一行。\n"
    "第二行。\n"
    "第三行。\n"
    "```python\n"
    "def compute(df):\n"
    '    return df["close"].pct_change(5)\n'
    "```\n"
)
SINGLE = (
    "NAME: single_probe\n"
    "RATIONALE: 单行理由。\n"
    "```python\n"
    "def compute(df):\n"
    '    return df["close"].pct_change(5)\n'
    "```\n"
)
NO_FENCE = "NAME: nofence\nRATIONALE: 第一行。\n第二行。\n"


def test_multi_line_rationale_survives_whole():
    """⭐ 判据 ⑴：多行 rationale **三行全在**（⚠ 这一条在改前是红的）。"""
    r = _parse_hypotheses(MULTI)[0]["rationale"]
    for line in ("第一行。", "第二行。", "第三行。"):
        assert line in r, f"⛔ 第 {line!r} 行丢了 ⇒ 又退回单行截断了（实测 rationale={r!r}）"


def test_single_line_rationale_is_unchanged():
    """⭐ 判据 ⑵：单行样本【逐字不变】—— ⚠ 防「为修多行而改坏单行」。"""
    assert _parse_hypotheses(SINGLE)[0]["rationale"] == "单行理由。"


def test_code_fence_is_not_swallowed():
    """⭐ 判据 ⑶（**放松方向**）：rationale 不许把 ``` 代码块一起吞进来。"""
    h = _parse_hypotheses(MULTI)[0]
    assert "```" not in h["rationale"], "⛔ rationale 吞掉了代码围栏 ⇒ 多行捕获的边界坏了"
    assert h["code"].lstrip().startswith("def compute(df):"), \
        f"⛔ code 被 rationale 的改动弄坏了：{h['code'][:60]!r}"


def test_no_fence_still_captures_multiline():
    """⭐ 判据 ⑷：**没有代码围栏**时也要抓到多行（vendor the 文末边界）。"""
    r = _parse_hypotheses(NO_FENCE)[0]["rationale"]
    assert "第一行。" in r and "第二行。" in r, f"⛔ 无围栏时只抓到 {r!r}"


def test_old_pattern_really_is_single_line():
    """⚠ **喂靶自证**（准则 10）：证明**改前那个模式确实是单行的** ——
    ⛔ 否则本文件可能是在守一个**恒真**的判据（把没坏的东西当坏的）。

    ⚠ 用法：对**同一输入**跑旧模式 ⇒ 必须**只得到第一行** ⇒ 于是判据 ⑴ 在旧代码下**会红** ✓
    """
    part = MULTI.split("NAME: multi_probe", 1)[1]
    m = re.search(OLD_PATTERN, part, re.IGNORECASE | re.MULTILINE)
    assert m, "⛔ 旧模式对这份样本零命中 ⇒ 喂靶无效"
    old = m.group(1).strip()
    assert old == "第一行。", f"⚠ 旧模式并非单行（实测 {old!r}）⇒ 本锁的前提要重核"
    assert "第二行。" not in old, "⚠ 旧模式居然抓到了第二行 ⇒ 本锁守的不是一个真缺陷"
