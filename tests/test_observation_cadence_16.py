# -*- coding: utf-8 -*-
"""账本 `#16` 的**回归锁**：观察表逐表 cadence（2026-11-01 落）。

## 锁的是什么（出处 = 账本 `#16` 状态格 08:46 处方，逐字）

> 「观察表**逐表**定 cadence（3 张随 `stock_daily` 同沿）；`observation_plate_boom`
>  **属事件驱动**（只报事实、⛔ 不判 FAIL）」

⇒ 三张（`observation_sentiment` / `observation_daban_opportunity` /
`observation_overseas_macro`）= `DAILY` 且 **tol=0**（与前沿同沿，落后 1 个交易日就该红）；
`observation_plate_boom` = `EVENT_GATED`（落后多少都只报 `INFO`）。

## 为什么必须有锁（⛔ 不是「再抄一遍代码」）

这两件事今天**已经**在 `scripts/freshness_sentinel.py` 里成立了（`RULES` 三行 tol=0 ·
`EVENT_GATED` 一行）。⚠ 但**没有任何测试钉住它们** —— 实测 `grep -n plate_boom
tests/test_freshness_sentinel.py` = 0 命中（2026-11-01 复核）。
⇒ 一个「把 `plate_boom` 挪进 `RULES`」或「把某张观察表的 tol 从 0 改成 1」的改动
  会**静默通过全套**，并改变**哪些表被报 FAIL**。本文件就是那道闸。

## 双向夹逼（准则 05：单向断言对「放松」方向失明）

· 放松方向 ⇒ `test_observation_table_stale_still_fails`（三张之一落后 ⇒ **必须 FAIL**）
· 收紧方向 ⇒ `test_plate_boom_stale_is_info_not_fail`（plate_boom 落后 3td ⇒ **必须 INFO**）

## 怎么证明本文件会红（准则 10：拿已知坏样本喂一遍）

    # 1) 正常：绿
    python -X utf8 -m pytest tests/test_observation_cadence_16.py -q
    # 2) 已知坏样本：把 plate_boom 挪回 RULES 的变体 ⇒ 必须红
    python -X utf8 logs/tmp/_oi_exec/_make_bad_sentinel.py          # 生成变体
    FS_SENTINEL_PATH=logs/tmp/_oi_exec/_bad_freshness_sentinel.py \
        python -X utf8 -m pytest tests/test_observation_cadence_16.py -q   # 期望 rc=1

⚠ `FS_SENTINEL_PATH` 只用于**喂靶**；默认（不设）= 真脚本，CI/日常路径不受影响。
"""
from __future__ import annotations

import importlib.util
import os
import sqlite3
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_SENTINEL = Path(os.environ.get(
    "FS_SENTINEL_PATH", str(_ROOT / "scripts" / "freshness_sentinel.py")))
if not _SENTINEL.is_absolute():
    _SENTINEL = (_ROOT / _SENTINEL).resolve()

_SPEC = importlib.util.spec_from_file_location("freshness_sentinel_cadence16", _SENTINEL)
fs = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(fs)

CAL = ["2026-09-18", "2026-09-17", "2026-09-16", "2026-09-15", "2026-09-14",
       "2026-09-11", "2026-09-10", "2026-09-09", "2026-09-08", "2026-09-07"]

THREE = ("observation_sentiment", "observation_daban_opportunity",
         "observation_overseas_macro")
PLATE = "observation_plate_boom"


def _mk_db(tmp_path, table_dates: dict) -> str:
    """最小库：`stock_daily` 当时钟 + 本文件关心的 4 张观察表。"""
    p = tmp_path / "m16.db"
    conn = sqlite3.connect(str(p))
    conn.execute("CREATE TABLE stock_daily (date TEXT, code TEXT, volume REAL)")
    conn.executemany("INSERT INTO stock_daily VALUES (?,?,?)",
                     [(d, "000001", 1000.0) for d in CAL])
    for t in THREE + (PLATE,):
        conn.execute(f"CREATE TABLE {t} (date TEXT)")
        d = table_dates.get(t, CAL[0])
        if d:
            conn.execute(f"INSERT INTO {t} VALUES (?)", (d,))
    conn.commit()
    conn.close()
    return str(p)


def _run(db: str):
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    return fs.evaluate(conn, None)


def _row(res, table):
    rows = [r for r in res["rows"] if r["table"] == table]
    assert len(rows) == 1, (
        f"⛔ {table} 期望恰有一行（RULES 与后段档【双重登记】会让它出现两行）: "
        f"{[(r['table'], r['cadence'], r['severity']) for r in rows]}")
    return rows[0]


# ── 静态面：档位 + 容差（这就是 #16 处方本身）────────────────────────────
def test_three_observation_tables_are_daily_with_tol_zero():
    rules = {t: (c, tol) for t, c, tol, _w in fs.RULES}
    for t in THREE:
        assert t in rules, f"⛔ {t} 不在 RULES ⇒ 它不会按交易日盯"
        assert rules[t][1] == 0, (
            f"⛔ {t} 的容差 = {rules[t][1]}，处方要求 0（落后 1 个交易日就该红）")
        assert fs.CADENCE.get(t) == fs.CADENCE_DAILY, (
            f"⛔ {t} 的档位 = {fs.CADENCE.get(t)}，处方要求 DAILY")


def test_plate_boom_is_event_gated_not_daily():
    assert fs.CADENCE.get(PLATE) == fs.CADENCE_EVENT_GATED, (
        f"⛔ {PLATE} 的档位 = {fs.CADENCE.get(PLATE)}，处方要求 EVENT_GATED"
        "（事件驱动 ⇒ lag 无判据意义）")
    assert PLATE not in {t for t, _c, _t_, _w in fs.RULES}, (
        f"⛔ {PLATE} 同时出现在 RULES ⇒ 会被判 FAIL（与「只报事实」冲突）")


# ── 行为面（放松方向）：三张之一落后 1 个交易日 ⇒ 必须 FAIL ────────────────
def test_observation_table_stale_still_fails(tmp_path):
    db = _mk_db(tmp_path, {"observation_sentiment": CAL[1]})   # 时钟 09-18, 表尾 09-17
    res = _run(db)
    row = _row(res, "observation_sentiment")
    assert row["lag"] == 1, row
    assert row["severity"] == "FAIL", (
        f"⛔ 落后 1 个交易日的观察表没被判 FAIL ⇒ 这张「同沿」判据在放松方向上失明: {row}")
    assert "observation_sentiment" in res["fails"]


# ── 行为面（收紧方向）：plate_boom 落后 3td ⇒ 必须 INFO，⛔ 不进 fails ──────
def test_plate_boom_stale_is_info_not_fail(tmp_path):
    db = _mk_db(tmp_path, {PLATE: CAL[3]})                     # 时钟 09-18, 表尾 09-15
    res = _run(db)
    row = _row(res, PLATE)
    assert row["lag"] == 3, row
    assert row["severity"] == "INFO", (
        f"⛔ 事件驱动的表被按落后判了（这正是设计文档说的「谁把 lag 当判据，谁就造出假阳性」）: {row}")
    assert PLATE not in res["fails"]


# ── 空满足守卫：四张表都得在输出里（⛔ 不是「没出现 = 没问题」）────────────
def test_all_four_tables_are_present_in_rows(tmp_path):
    db = _mk_db(tmp_path, {})
    res = _run(db)
    for t in THREE + (PLATE,):
        row = _row(res, t)
        assert row["max"] is not None, f"⛔ {t} 没有读数（NODATA 不算通过）: {row}"
