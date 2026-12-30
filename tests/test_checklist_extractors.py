"""`checklist_gate.extract` 与 `checklist_hook.count_items` 的抽取回归（09-18）。

存在理由（用户要求「抽取器用例必须写入自动化测试」）:
  09-18 我修 `extract` 的单行多项漏抽，**改了 5 次**才通过 —— 每次只测一个用例。
  用户指出：**应把边界用例固化成测试**，否则下次重构会再踩。
  ⇒ 本文件把当时的 10 个手工用例固化，并**额外锁死两个脚本的口径一致性**。

覆盖的边界（每个都曾是真实的坑）：
  · 单行多项（曾是 1 项）
  · 换行多项
  · **混合编号**（`1.` + `①` + `2.`；`①` 曾被去重滤掉）
  · 纯圈号
  · 缩进
  · **中文编号 `一、二、三、`**（曾完全不支持）
  · 防误报：`a(1)` / `2026.5` / `v1.5`（都曾误抽）
  · 项目符号 `- `（**有意不支持** —— 任何列表都是它，会大量误报）
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, _ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


gate = _load("checklist_gate", "scripts/checklist_gate.py")
hook = _load("checklist_hook", "scripts/checklist_hook.py")


# ── 正例：应抽出正确数量 ──────────────────────────────────────────────────
@pytest.mark.parametrize("name,text,expected", [
    ("单行多项",
     "1. **甲项**内容足够长。 2. **乙项**内容也够长。 3. **丙项**同样够长。", 3),
    ("换行三项",
     "1. 甲项内容足够长\n2. 乙项内容也够长\n3. 丙项同样够长", 3),
    ("混合编号",
     "1. 甲项内容足够长 ① 乙项内容也够长 2. 丙项同样够长", 3),
    ("纯圈号",
     "①甲项内容足够长 ②乙项内容也够长 ③丙项同样够长", 3),
    ("缩进",
     "   1. 甲项内容足够长\n      2. 乙项内容也够长", 2),
    ("中文编号",
     "一、甲项内容足够长 二、乙项内容也够长 三、丙项同样够长", 3),
    # ── 09-19 补：hook/gate 口径不一致的 3 条根因（每条的坏样本见下方 consistency 表）──
    ("括号-半角(hook 早有, gate 曾无)",
     "(1)甲项内容足够长(2)乙项内容也够长(3)丙项同样够长", 3),
    ("括号-全角",
     "（1）甲项内容足够长（2）乙项内容也够长（3）丙项同样够长", 3),
    ("短描述(gate 曾有 len<4 静默丢弃)",
     "1. a 2. b 3. c", 3),
])
def test_extract_positive(name, text, expected):
    got = gate.extract(text)
    assert len(got) == expected, f"{name}: 抽出 {len(got)} 项 (应 {expected}) — {[x[0] for x in got]}"


# ── 负例：**不应**抽到（防误报）────────────────────────────────────────────
@pytest.mark.parametrize("name,text", [
    ("函数调用 a(1)", "函数 a(1) 和 b(2) 和 c(3) 都返回值"),
    ("小数 2026.5", "版本 2026.5 发布了包含若干改进"),
    ("版本号 v1.5", "升级 v1.5 和 v2.0 之后性能提升明显"),
    ("项目符号(有意不支持)", "- 甲项内容足够长\n- 乙项内容也够长"),
    # 09-19 补：去掉 `len(desc)<4` 后**必须**仍然拦住纯数字序列
    #（hook 靠前瞻 `(?=[A-Za-z一-鿿*"'`])` 达到同一效果 ⇒ 口径一致）
    ("纯数字序列 1. 2. 3.", "1. 2. 3."),
])
def test_extract_negative(name, text):
    got = gate.extract(text)
    assert got == [], f"{name}: 不应抽到编号，却抽到 {[x[0] for x in got]}"


# ── 语义：混合编号里 `①` 必须保留原符号（不该与 `1.` 去重冲突）──────────────
def test_mixed_numbering_keeps_circled_symbol():
    got = [n for n, _ in gate.extract("1. 甲项内容足够长 ① 乙项内容也够长 2. 丙项同样够长")]
    assert "①" in got, f"`①` 在混合编号里丢了（曾因转成 '1' 与 `1.` 冲突被去重）— got={got}"
    assert "1" in got and "2" in got


# ── 口径一致性：同一个输入，钩子与闸门必须抽出**同样数量** ──────────────────
# ⚠ 09-19 扩表：原来的 3 个用例**恰好都落在两者一致的那一侧**，
#   于是「口径不一致」这个已知缺陷**在测试里看不见**（用恰好取样的维度下全域结论）。
#   实测修前不一致的 5 个形态 = 下表新增的 4 条 + 混合圈号。
@pytest.mark.parametrize("text,expected", [
    ("1. 甲项内容足够长 2. 乙项内容也够长 3. 丙项同样够长", 3),
    ("一、甲项内容足够长 二、乙项内容也够长 三、丙项同样够长", 3),
    ("①甲项内容足够长 ②乙项内容也够长 ③丙项同样够长", 3),
    # ★ 修前：hook=3 / gate=0（gate 无括号模式）
    ("(1)甲项内容足够长(2)乙项内容也够长(3)丙项同样够长", 3),
    ("（1）甲项内容足够长（2）乙项内容也够长（3）丙项同样够长", 3),
    # ★ 修前：hook=3 / gate=0（gate 有 `len(desc)<4` 静默丢弃）
    ("1. a 2. b 3. c", 3),
    # ★ 修前：hook=2 / gate=3（hook 把 `①` 折算成 `1` 后撞号去重）
    ("1. 甲项内容足够长 ① 乙项内容也够长 2. 丙项同样够长", 3),
    # 防误报侧也必须一致
    ("函数 a(1) 和 b(2) 和 c(3) 都返回值", 0),
    ("版本 2026.5 发布了包含若干改进", 0),
    ("1. 2. 3.", 0),
])
def test_hook_gate_same_count(text, expected):
    """两个脚本曾口径不一致（中文编号 / 括号 / 短描述 / 圈号）⇒ 本测试锁死一致性。

    判据写死 `expected` 而不只断言 `h == g` —— 否则**两者一起错**时测试仍绿。
    """
    h = len(hook.count_items(text))
    g = len(gate.extract(text))
    assert (h, g) == (expected, expected), (
        f"hook={h} gate={g} 期望={expected} — 两个抽取器口径不一致：{text!r}")


# ── 防误报一致性：两者都不该把 `2026.5` 当编号 ────────────────────────────
def test_hook_no_false_positive_on_decimal():
    assert hook.count_items("版本 2026.5 发布了包含若干改进") == []
