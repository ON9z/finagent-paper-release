# -*- coding: utf-8 -*-
"""分钟抢拉的**续跑代价**：⛔ 别从品种最早年份重拉全史（2026-09-27 新立项）。

## 缺陷（⭐ 「**判据修对了、代价没修**」）

`scripts/pull_all_futures_minute.py::incomplete_symbols`（修 09-17 `#127`）**判对了**
「谁没拉完」—— 判据是**末条时间戳 vs END**，逐字「正确判据是**末条时间戳 vs END**：
未达 END 的都要续」。

⛔ 但它的**执行粒度**是 `range(y0, END.year + 1)` ⇒ 从品种**最早年份**重拉全部
（88 品种 × 11 块）⇒ 每次中断续跑都要**重拉全史**（docstring 自记「含落库+限流约 **5~20h**」）。

⭐ **实测代价差（2026-09-27，同一个 4 天缺口）**：按 `plan_blocks` 只发 **1 块/品种** ⇒
88 品种 **2.2 分钟**跑完。⚠ 而当时 **tqsdk trial 只剩 1 天**（源自报）
⇒ 走全史那条路**根本跑不完** ⇒ 数据永久丢失。

## 判据

| 输入 | 必须 |
|---|---|
| `have_until=None`（新品种） | 与改动前**逐字相同**（从 `y0` 全量）—— ⚠ 反向夹逼 |
| `have_until` = 最近已有日 | **只发 1 块**（从那天到 END） |
| `have_until` 早于 `y0` | 收敛到 `y0`（= 全量） |
| `have_until` 晚于 END | **0 块**（⛔ 不许发一个倒置的窗口） |

## ⭐ 自证（⛔ 不是「我说它会红」）

`test_old_formula_would_refetch_everything` 把**改动前那个公式**写成字面量喂同一组输入
⇒ ⭐ 必须得到**与 `plan_blocks` 不同**的块数。它红了就说明我的「代价没修」这个前提**不成立**。
"""
import datetime as _dt
import inspect
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "scripts" / "pull_all_futures_minute.py"

END = _dt.date(2026, 9, 24)
Y0 = 2016


def _mod():
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import pull_all_futures_minute as M
    return M


def test_new_symbol_is_byte_for_byte_the_old_behaviour():
    """⚠ **反向夹逼**：库里没有的品种 ⇒ 必须与改动前逐字相同（⛔ 别把新逻辑漏到首次全量上）。"""
    M = _mod()
    got = M.plan_blocks(Y0, END, None)
    old = [( _dt.date(y, 1, 1), min(_dt.date(y, 12, 31), END))
           for y in range(Y0, END.year + 1)]
    old = [(s, e) for s, e in old if s <= e]
    assert got == old, "⛔ 新品种的块与改动前不一致 ⇒ 首次全量被改坏了"


def test_near_complete_symbol_plans_exactly_one_block():
    """⭐ 核心：已拉到 09-17 的品种 ⇒ **只发 1 块**（⛔ 不是 11 块）。"""
    M = _mod()
    got = M.plan_blocks(Y0, END, _dt.date(2026, 9, 17))
    assert got == [(_dt.date(2026, 9, 17), END)], "⛔ 又按全史排了：%r" % (got,)


def test_have_until_before_y0_collapses_to_full():
    """⚠ 边界：`have_until` 早于 `y0` ⇒ 收敛到 `y0`（= 全量，⛔ 不许发早于 y0 的窗口）。"""
    M = _mod()
    assert M.plan_blocks(Y0, END, _dt.date(2000, 1, 1)) == M.plan_blocks(Y0, END, None)


def test_have_until_past_end_plans_nothing():
    """⚠ 边界：已经拉过 END 之后 ⇒ **0 块**（⛔ 不许发一个 `s > e` 的倒置窗口）。"""
    M = _mod()
    assert M.plan_blocks(Y0, END, _dt.date(2026, 10, 1)) == []


def test_single_year_symbol_is_one_block():
    """⚠ 边界：`y0 == END.year` ⇒ 1 块。"""
    M = _mod()
    assert M.plan_blocks(2026, END, None) == [(_dt.date(2026, 1, 1), END)]


def test_old_formula_would_refetch_everything():
    """⭐⭐ **自证**：改动前的公式喂同一组输入 ⇒ 必须与 `plan_blocks` **不同**。

    ⚠ 这就是「代价没修」这个前提的入口条件：若两者结果相同，本立项的定性不成立。
    """
    M = _mod()
    hu = _dt.date(2026, 9, 17)
    new = M.plan_blocks(Y0, END, hu)
    old = [( _dt.date(y, 1, 1), min(_dt.date(y, 12, 31), END))
           for y in range(Y0, END.year + 1)]          # ⚠ 改动前那一行，逐字
    old = [(s, e) for s, e in old if s <= e]
    assert len(old) == 11, "⚠ 前提变了（y0..END.year 不是 11 年）？"
    assert len(new) == 1 and new != old, \
        "⛔ 新旧公式结果相同 ⇒ 「续跑要重拉全史」这个前提不成立，本立项要重核"


def test_call_site_actually_uses_plan_blocks():
    """⚠ **接线 ≠ 生效**（准则 09）：`plan_blocks` 必须真的出现在**被消费的那一行**。"""
    src = SRC.read_text(encoding="utf-8")
    assert "blocks = plan_blocks(y0, END," in src, "⛔ 有 plan_blocks 但调用点没用它"


def test_full_escape_hatch_still_exists():
    """⚠ **准则 15**：这次改动**移掉了一条隐性路径** —— 原来「再跑一遍」就等于「全史重拉」。
    ⇒ ⛔ 必须留一个**显式出口**（`--full`），否则那个能力就静默消失了。"""
    src = SRC.read_text(encoding="utf-8")
    assert '"--full"' in src or "'--full'" in src, "⛔ 全量重拉的出口没了（准则 15）"
    i = src.index("blocks = plan_blocks(y0, END,")
    blk = src[i:i + 200]
    assert "args.full" in blk, "⛔ `--full` 声明了却没接到调用点上（= 空开关）"


def test_module_import_does_not_touch_the_db():
    """⚠ 本仓守卫：模块顶层⛔ 不许连库（本文件要 import 它）。"""
    src = SRC.read_text(encoding="utf-8")
    head = src.split("def main()")[0]
    assert "sqlite3.connect" not in head.replace(
        "sqlite3.connect(f\"file:{DAILY_DB}?mode=ro\"", ""), \
        "⛔ 模块顶层出现了 sqlite3.connect"
    # 更直接：import 一次，确认没有副作用异常
    _mod()
