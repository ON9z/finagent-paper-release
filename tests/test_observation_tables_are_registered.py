# -*- coding: utf-8 -*-
"""`freshness_sentinel` 的分类表必须**覆盖库里的全部 `observation_*` 表**（2026-11-02）。

## 为什么有这个文件

⚠ **注册表是手维护的** ⇒ 下一张新 `observation_*` 表照样**静默不可见**：
本哨兵的日期列探测只认 `DATE_COL_CANDIDATES = (date, trade_date, day, dt, timestamp, ts)`
（**严格相等，不认后缀**）⇒ 一张只有 `last_date` / `created_time` 的表
**连默认拒绝（`UNCLASSIFIED`）都进不去** —— 它对哨兵而言等于**不存在**。
这正是 `dated_tables()` docstring 要治的那个本体缺陷（「沉默与正常不可区分」）。

实伤（2026-11-02 实测）：库里 `observation_*` 共 **14 张**，分类表只登记了 **11 张**，
漏的 3 张（`observation_ai_report` / `observation_deadzone_env_state` /
`observation_deadzone_state`）在 `evaluate()` 的 `unclassified` 里**也看不到**
（同一把日期列探测把它们筛掉了）⇒ ⛔ 不会有人被这 3 张叫醒。

## 它怎么判

⭐ **从库 schema 派生**，⛔ 不读任何手写名单：
`sqlite_master` 里所有 `observation_*` 表 ⊆ `CADENCE ∪ NON_SENSOR`。
缺哪张 ⇒ 把名字打出来并**红**。

⚠ 方向：只断言「已登记 ⊇ 库里的」，⛔ **不**断言反方向 ——
分类表里可以保留**已删除**的表（历史登记），那不会造成「静默漏表」。

## 边界

⛔ 不加运行时告警 / 钩子 / 自动动作（2026-09-29 纪律）；只在测试期判。
⚠ 只读：`file:...?mode=ro` + `uri=True`（Windows 三斜杠）+ `PRAGMA query_only=1`。
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location(
    "freshness_sentinel", _ROOT / "scripts" / "freshness_sentinel.py")
fs = importlib.util.module_from_spec(_SPEC)
sys.modules.setdefault("freshness_sentinel", fs)
_SPEC.loader.exec_module(fs)

PREFIX = "observation_"


def registered_tables(module=fs) -> set[str]:
    """分类表里**已登记**的全部表名（`CADENCE` ∪ `NON_SENSOR`，两者取并集）。"""
    names = set(module.CADENCE) | {t for t, _c, _w in module.NON_SENSOR}
    return names


def observed_tables(conn) -> set[str]:
    """库 schema 里实际存在的 `observation_*` 表（派生，⛔ 不读名单）。"""
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name")
    return {r[0] for r in rows if str(r[0]).startswith(PREFIX)}


def missing(registered: set[str], observed: set[str]) -> list[str]:
    """在库里存在、但**没有任何 cadence 登记**的表（排序后返回，便于打印）。"""
    return sorted(observed - registered)


def _connect_ro(db: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=1")
    return con


def test_every_observation_table_is_registered():
    """⭐ 主判据：库里每一张 `observation_*` 都必须落进某个 cadence 桶。"""
    db = Path(fs.DEFAULT_DB)
    if not db.exists():
        # ⚠ 显式 skip（带原因），⛔ 不静默通过 —— 但这也意味着本闸在无库环境**不生效**，
        #   所以理由必须打出来，免得被读成「已经覆盖」。
        pytest.skip(f"派生所需的生产库不存在: {db}（⛔ 本闸本次未生效）")

    with _connect_ro(db) as con:
        observed = observed_tables(con)

    assert observed, "⛔ 一张 observation_* 表都没派生出来 ⇒ 仪器本身坏了（⛔ 不当绿）"
    miss = missing(registered_tables(), observed)
    assert not miss, (
        "⛔ 库里有 observation_* 表**没进任何 cadence 桶**（对哨兵不可见）:\n  "
        + "\n  ".join(miss)
        + "\n⇒ 到 scripts/freshness_sentinel.py 的 RULES/EVENT_GATED/PERIODIC/"
          "NO_PRODUCER/NON_SENSOR/UNVERIFIED 里登记它，并写理由。"
    )


def test_the_three_tables_found_on_20261102_are_registered():
    """⭐ 定点锁：2026-11-02 实测漏掉的那 3 张（⛔ 防止日后被顺手删掉）。"""
    need = {"observation_ai_report", "observation_deadzone_env_state",
            "observation_deadzone_state"}
    have = registered_tables()
    assert need <= have, "⛔ 这三张被从分类表里删掉了: %s" % sorted(need - have)


def test_drill_missing_tables_goes_red_on_a_known_bad_sample():
    """⭐ 喂靶（准则 10）：把 3 张从登记集里**删掉**，判据必须点名它们。

    ⚠ 这条**不是**重复的断言：主判据跑的是**真实库**，而这里跑的是**已知坏样本**
    —— 它证明「主判据会红」这件事本身被测过（⛔ 而不是相信它会红）。
    """
    observed = {"observation_ai_report", "observation_deadzone_env_state",
                "observation_deadzone_state"}
    registered = registered_tables()
    assert not missing(registered, observed), "前提：这个坏样本里的表今天都已登记"

    sabotage = registered - {"observation_ai_report",
                             "observation_deadzone_env_state",
                             "observation_deadzone_state"}
    got = missing(sabotage, observed)
    assert got == ["observation_ai_report", "observation_deadzone_env_state",
                   "observation_deadzone_state"], got
