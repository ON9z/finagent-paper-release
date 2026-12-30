# -*- coding: utf-8 -*-
"""研究翼 R5 — **研报摄入**（研报是不可信输入）。

本包只做两件事，且都**不执行**输入里的任何内容：

- :mod:`src.research.ingest.pdf` — pypdf 逐页 ``extract_text()``，保留原始页码、
  页内单位与每个数字的字符 span；
- :mod:`src.research.ingest.claims` — 带页码 + 字符 span + 单位的 claim 台账；
  单位冲突/数值矛盾只标记与连边，⛔ 不换算、⛔ 不取平均。

## inbox 根（路径闸）

研报只能从**配置的 inbox 根**读入。根目录在**调用时**解析：

    环境变量 ``FINAGENT_RESEARCH_INBOX``  →  缺省 ``research_dir()/inbox``

⚠ 与 :mod:`src.research.protocol` 的 ``research_dir()`` 同一套约定：不要在 import
时把它固化成常量（测试要能把它指到 tmp 目录）。路径闸是
``Path.resolve().is_relative_to(inbox_root())``，符号链接按解析后的真实路径判。
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from src.research.protocol import research_dir

#: ⚠ 不把 pdf/claims 放进 ``__all__`` 再 eagerly import：两个子模块由调用方显式
#: ``from src.research.ingest import pdf`` / ``... import claims`` 导入，
#: ``import *`` 不会替你把 pypdf 拖进来。
__all__ = [
    "INBOX_ENV",
    "following_unit",
    "inbox_root",
    "paren_sign_is_negative",
]

INBOX_ENV = "FINAGENT_RESEARCH_INBOX"

#: 中国报表里「紧跟数字」即足以解除括号负号歧义的单位。
_CN_SIGN_UNITS = ("百万元", "千元", "万元", "亿元", "元")
_EN_SIGN_UNIT_RE = re.compile(r"(?i)^(millions?|thousands?|billions?)\b")


def inbox_root() -> Path:
    """研报 inbox 根目录（**调用时**解析；不存在也返回路径，调用方自己判）。"""
    env = os.environ.get(INBOX_ENV)
    if env:
        return Path(env).resolve()
    return (research_dir() / "inbox").resolve()


def following_unit(text_after: str) -> str | None:
    """``text_after`` 开头（允许空白）紧跟的单位/货币/百分号 token；没有 ⇒ None。"""
    s = text_after.lstrip()
    if s.startswith("%"):
        return "%"
    for unit in _CN_SIGN_UNITS:
        if s.startswith(unit):
            return unit
    m = _EN_SIGN_UNIT_RE.match(s)
    return m.group(1).lower() if m else None


def paren_sign_is_negative(inner: str, text_after: str) -> bool:
    """括号里的数字**有上下文根据**按会计负数解析吗？

    只有下面任一成立才返回 True（否则**保持正数**，调用方应标
    ``sign_ambiguous=True``）：

    1. ``inner`` 含千分位逗号 —— ``(1,234)``；
    2. 右括号后面紧跟单位/货币/百分号 —— ``(100) 万元`` · ``(50)%`` ·
       ``(1.2) million``。

    ⚠ 刻意**不**用「同一行出现净利润/亏损」这类表头做判据：年报页眉的
    ``(2024)年营收`` 会和表头同页出现，按表头判会把年份读成 -2024。宁可标
    ambiguous，让调用方决定。

    ⚠ 两个参数都应是**全角→半角归一后**的文本；pdf/claims 各自归一，但共用
    这一条判据（避免两套口径漂移）。
    """
    if "," in inner:
        return True
    return following_unit(text_after) is not None
