# -*- coding: utf-8 -*-
"""`env_map_one` 的**机制族漏登记可见性**回归锁（账本 `#151`）。

## 缺陷：同一个 dict 里两半【不对称】

`env_map_one` 里逐字：
  · `direction_defaulted = factor not in fl.FACTOR_DIRECTION` ⇒ ⭐ **会外传**
  · `"mechanism_family": MECHANISM_FAMILY.get(factor, "")` ⇒ ⚠ **静默返回空串**
⇒ ⭐ **「方向漏登记会报警、机制漏登记不会」** —— 账本逐字把这句不对称称作**证据本身**，
**修法就是消掉这个不对称**（⭐ 所以本条的**主要价值不是「把 12 个填满」，而是让「哪个没填」可见**）。

⚠ 另：原表 32 条 vs `FACTORS` 44 个 ⇒ 缺 12。本次**按各因子 `description` 自己点名的机制**补了 **6** 个，
⛔ **另外 6 个【故意不填】** —— 因为它们的描述**自己说现有族不等价**（见 `factor_env_map.py` 的注释）：
  · `current_ratio` / `quick_ratio`：desc 逐字「原库只有 `debt_to_asset` = 杠杆维度，两者**不等价**」
  · `holder_change`：desc 是「股东户数 → 筹码集中度」（披露数据）≠ 资金流（成交额推导）
  · `idio_skewness` / `idio_vol` / `max_ret_20`：desc 是特质偏度/特质波动/MAX 异象（彩票偏好）⇒ 现有 17 族无对应
⇒ ⛔ **不为凑齐而硬填**（那会把「不知道」写成「知道」）。

## ⚠⚠ 本文件【不】走真路径

我实测 `env_map_one('__nonexistent_factor__')` **在 90 秒内没有返回**（`timeout 90` 杀死，rc=143）
⇒ ⭐ 与账本 `A95`（该模块 `run` 跑不完）**是同一现象的另一面**。
⇒ 所以这里把重活（`constraint_judge._load_daily`）**打桩成快速返回空** ⇒
⭐ 而 marker 是在 `try` **之前**设的 ⇒ **返回的 dict 里仍然带着它** ⇒ 判据可测且秒级完成。
"""
from __future__ import annotations

import pytest

from src.agent import factor_env_map as fem
from src.agent import factor_library as fl


@pytest.fixture()
def fast(monkeypatch):
    """把重活打桩：`_load_daily` 返回空 ⇒ `len(r) < 2` ⇒ 早退（`error="no_data"`）。

    ⚠ marker 在 `try` **之前**就设好了 ⇒ 早退也带得出来。
    """
    from src.agent import constraint_judge as cj
    monkeypatch.setattr(cj, "_load_daily", lambda *a, **k: ([], None), raising=True)


# ── ① ⭐ 主判据：两半必须【对称】────────────────────────────────────
def test_marker_is_symmetric_with_direction(fast):
    r = fem.env_map_one("roe")
    assert "direction_defaulted" in r, "方向那半的 marker 不见了"
    assert "mechanism_defaulted" in r, (
        "⛔ 机制那半【仍然没有 marker】⇒ 这处不对称没被消掉（本条要修的就是它）")
    assert set(r) >= {"direction_defaulted", "mechanism_defaulted"}


# ── ② 双向：已登记的 False，未登记的 True ────────────────────────────
def test_registered_factor_is_not_defaulted(fast):
    r = fem.env_map_one("roe")
    assert r["mechanism_defaulted"] is False, "已登记的 roe 被判成漏登记"
    assert r["mechanism_family"] == "基本面质量", "已登记因子的族名不对：%r" % r["mechanism_family"]


def test_unregistered_factor_is_flagged(fast):
    """⭐ `holder_change` 是本次【故意没填】的 6 个之一 ⇒ 它必须被标出来（而不是静默空串）。"""
    r = fem.env_map_one("holder_change")
    assert r["mechanism_defaulted"] is True, (
        "⛔ 未登记的 holder_change 没被标记 ⇒ 静默漏登记又回来了")
    assert r["mechanism_family"] == "", "契约保留：未登记时仍返回空串"


# ── ③ ⭐ 非空满足自证：证明这条测试分辨得出「修 vs 未修」──────────────
def test_old_shape_would_not_have_the_marker(fast):
    """⛔ 若这条不成立，说明「原版没有这个 marker」的前提是假的 ⇒ 上面那些断言就没在守东西。"""
    r = fem.env_map_one("roe")
    old_shape_keys = {"factor", "direction", "horizon", "mechanism_family", "axes",
                      "direction_defaulted", "error"}          # ⭐ 逐字＝原版的 out 键集
    assert "mechanism_defaulted" not in old_shape_keys, "⚠ 原版本来就有？前提不成立"
    # ⚠ 2026-09-26（C-4b 那轮）订正：这条原来写 `== {"mechanism_defaulted"}` —— ⚠ **太紧**。
    #   它把「原版键集不含新键」这个**意图**，错写成了「新增的键只能有一个」这个**形状**
    #   ⇒ ⭐ 任何一次合法的加键都会让它红（⚠ 而 C-4b 那轮**就是要**加 `mechanism_candidate`）。
    # ⭐ 改法 = **保意图 + 改措辞 + 加反向断言**（⛔ 不是把断言删掉）：
    #   把「允许新增哪些键」摆成下面这个显式常量 ⇒ ⭐ 加键必须**显式改这一行**（仍是自觉动作，
    #   ⛔ 不是无声通过），而「夹带了没声明的改动」**依然会被抓**。
    INTENDED_NEW_KEYS = {"mechanism_defaulted",      # ← #151（2026-09-26）：机制漏登记可见
                         "mechanism_candidate"}      # ← C-4b（2026-09-26）：候选标签外传
    assert "mechanism_candidate" not in old_shape_keys, (
        "⚠ 原版本来就有 mechanism_candidate？⇒ 那「它是新增的」这个前提不成立")
    assert set(r) - old_shape_keys == INTENDED_NEW_KEYS, (
        "⛔ 新增/缺失的键与上面声明的集合不符：%r（⚠ 要么夹带了别的改动，"
        "要么加了键却没改 INTENDED_NEW_KEYS 这一行）" % (set(r) - old_shape_keys))


# ── ④ 数据面：表里不许有 FACTORS 之外的键（防拼错）────────────────
def test_family_table_has_no_typo_keys():
    extra = sorted(set(fem.MECHANISM_FAMILY) - set(fl.FACTORS))
    assert extra == [], "MECHANISM_FAMILY 里有 FACTORS 里不存在的键（拼错？）：%r" % extra


def test_never_empty_string_values():
    bad = sorted(k for k, v in fem.MECHANISM_FAMILY.items() if not (v or "").strip())
    assert bad == [], "这几条族名是空串：%r" % bad
