# -*- coding: utf-8 -*-
"""`data_integrity_sentinel` 的回归测试（防污染机制第②层，2026-09-19）。

★ 核心是**自证**（记忆 `work-style-guard-must-fail-on-known-bad`）：
  · 拿**合成的已知坏样本**（种入跨代码 bar 重复 / 种入 `high<low`）断言它**报到**；
  · 拿**干净样本**断言**报 0**。
  **只有「坏会响 + 好不响」同时成立，哨兵才算存在。**

⚠ 为什么必须用**合成**坏样本：真污染（`stock_daily_qfq` 2,552 行 / `stock_daily` 44 行）
  在本轮**已被修掉** ⇒ 活库里已经没有坏样本可喂。这不是省略，是**没有坏样本可用**了。
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "data_integrity_sentinel",
    Path(__file__).resolve().parent.parent / "scripts" / "data_integrity_sentinel.py")
dis = importlib.util.module_from_spec(_SPEC)
sys.modules["data_integrity_sentinel"] = dis
_SPEC.loader.exec_module(dis)

DDL = """CREATE TABLE t (
  code TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL,
  volume REAL, amount REAL, turnover REAL)"""


def _mk(tmp_path, rows) -> str:
    p = tmp_path / "t.db"
    c = sqlite3.connect(p)
    c.execute(DDL)
    c.executemany("INSERT INTO t VALUES (?,?,?,?,?,?,?,?,?)", rows)
    c.commit(); c.close()
    return str(p)


def _row(code, date, o, h, low, cl, vol, amt=1e6, turn=0.01):
    return (code, date, o, h, low, cl, vol, amt, turn)


def test_clean_data_is_silent(tmp_path):
    """干净样本 ⇒ 不变式全 0、DUP 为 0（不响才对）。"""
    rows = [_row(f"S{i}", d, 10.0, 11.0, 9.0, 10.5, 1000.0)
            for i, d in enumerate(["2026-09-15", "2026-09-16", "2026-09-17"])]
    res = dis.evaluate(_mk(tmp_path, rows), "t", "date", 5)
    assert res["fails"] == [], f"干净数据被判 FAIL: {res['fails']}"
    dup = [o for o in res["obs"] if o["check"].startswith("同日跨代码 bar 重复(排除")][0]
    assert dup["n"] == 0


def test_crosscode_bar_duplicate_is_reported(tmp_path):
    """**本次污染的直接指纹**：同日两个不同 code 的 bar 字段逐字段相同且有成交。

    这正是 `stock_daily_qfq` 那 2,552 行、`stock_daily` 那 44 行的形状。
    """
    d = "2026-09-16"
    rows = [_row("000748", d, 31.39, 31.39, 30.0, 31.39, 123500.0),   # 正常
            _row("000829", d, 31.39, 31.39, 30.0, 31.39, 123500.0),   # ← 与上面逐字段相同
            _row("000971", d, 5.0, 5.5, 4.8, 5.2, 900.0)]             # 无关
    res = dis.evaluate(_mk(tmp_path, rows), "t", "date", 5)
    dup = [o for o in res["obs"] if o["check"].startswith("同日跨代码 bar 重复(排除")][0]
    assert dup["n"] >= 1, "**种进去的跨代码重复没被报到 ⇒ 这条检查是装饰性的**"


def test_flat_bar_duplicate_is_excluded_by_the_strict_variant(tmp_path):
    """一字/钉住（`high==low`）是同价撞车的主要假阳性来源 ⇒ 严格口径应排除它。

    实测：`index_daily` 的 `H20269`/`H30269`（同指数双代码）、分钟表里钉住的 ETF
    ⇒ 若把一字也算进去，DUP 会变成噪声源。
    """
    d = "2026-09-16"
    rows = [_row("A", d, 100.0, 100.0, 100.0, 100.0, 500.0),   # 一字/钉住
            _row("B", d, 100.0, 100.0, 100.0, 100.0, 500.0)]
    res = dis.evaluate(_mk(tmp_path, rows), "t", "date", 5)
    loose = [o for o in res["obs"] if o["check"] == "同日跨代码 bar 重复(含一字)"][0]["n"]
    strict = [o for o in res["obs"] if o["check"].startswith("同日跨代码 bar 重复(排除")][0]["n"]
    assert loose >= 1, "含一字口径应看到它"
    assert strict == 0, "排除一字口径**不该**把它算成污染"


def test_invariant_violations_fail_loud(tmp_path):
    """不变式：`high<low` / `close<=0` / `amount=0 且有成交` ⇒ 必须 FAIL。"""
    d = "2026-09-16"
    rows = [_row("A", d, 10.0, 9.0, 11.0, 10.0, 1000.0),            # high<low
            _row("B", d, 10.0, 11.0, 9.0, 0.0, 1000.0),              # close<=0
            _row("C", d, 10.0, 11.0, 9.0, 10.0, 1000.0, amt=0.0)]    # amount=0 且有成交
    res = dis.evaluate(_mk(tmp_path, rows), "t", "date", 5)
    # ⚠ 用 `rsplit("=", 1)`：检查名里**本身就含 `=`**（`close <= 0`）⇒
    #   按 `split("=")[0]` 会切成 `close <`，把断言弄成假阴性（我第一版就这么错的）。
    names = {f.split(":", 1)[1].rsplit("=", 1)[0] for f in res["fails"]}
    assert "high < low" in names
    assert "close <= 0" in names
    assert "amount=0 且有成交" in names


def test_missing_table_is_nodata_not_ok(tmp_path):
    """读不到 ⇒ 报 NODATA，**绝不报「正常」**（同另外两个哨兵的 fail-loud 铁律）。"""
    p = tmp_path / "empty.db"
    sqlite3.connect(p).close()
    res = dis.evaluate(str(p), "t", "date", 5)
    assert "error" in res or res.get("fails") == ["NODATA"]


# ── 复审抓到的两个真缺陷（2026-09-19 16:5x）───────────────────────────────

def test_missing_table_makes_main_exit_2(tmp_path, monkeypatch):
    """**真缺陷**：表不存在时原来 **rc=0** ⇒ 体检可以「静默停摆」
    （表一改名就永远不报，而它正是被造出来防这种事的）。

    ⇒ 必须 rc=2，且**与 `--strict` 无关**（同 `freshness_sentinel` 的 NODATA 铁律）。
    ⚠ 测这条时要**直接拿 main() 的返回值**，别用 `| tail` 去读 shell 的 `$?`
    —— 那取到的是 tail 的退出码（我本轮就这么误报过一次）。
    """
    p = tmp_path / "empty.db"
    sqlite3.connect(p).close()
    monkeypatch.setattr(sys, "argv",
                        ["data_integrity_sentinel.py", "--db", str(p), "--table", "t"])
    assert dis.main() == 2


def test_table_without_bar_columns_is_skipped_not_crashed(tmp_path):
    """**真缺陷**：DUP 查询引用 `open/high/low/close/volume`；
    换到没有这些列的表（如 `money_flow_daily`）原来会 `no such column: open` **直接崩**
    （虽然被兜成 rc=2，但那是「异常」不是「判定」，会把两种原因混成一个信号）。

    ⇒ 应**优雅跳过**：obs 项 `n is None`，且**不抛异常**。
    """
    p = tmp_path / "nobars.db"
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE t (code TEXT, date TEXT, main_net REAL)")
    c.execute("INSERT INTO t VALUES ('000001','2026-09-16', 1.0)")
    c.commit(); c.close()
    res = dis.evaluate(str(p), "t", "date", 5)          # 不抛 = 通过
    dup = [o for o in res["obs"] if o["check"].startswith("同日跨代码 bar 重复(排除")][0]
    assert dup["n"] is None, "没有 bar 列时该跳过，而不是硬跑"


# ═══════════════════════════════════════════════════════════════════════════
# #104 / #105 守卫（2026-09-20 新增）
# ═══════════════════════════════════════════════════════════════════════════

def test_fabricated_zero_turnover_fails_loud(tmp_path):
    """**#104**：有成交却写 `turnover=0.0` ⇒ 非 ETF 必须**报 FAIL**。

    修复前这在哨兵里是 **OBS 且 `base_per_day=None`** ⇒ **永不告警**。
    实伤: 09-03~09-18 有 6.2 万行、09-18 单日 97.7% 全市场被写成 0.0, 哨兵全程沉默。
    """
    rows = [
        _row("600000", "2026-09-18", 10.0, 11.0, 9.0, 10.5, 1e6, turn=0.0),   # 伪造 ← 必须响
        _row("000001", "2026-09-18", 10.0, 11.0, 9.0, 10.5, 1e6, turn=0.012),  # 真值 ← 不许误伤
    ]
    res = dis.evaluate(_mk(tmp_path, rows), "t", "date", 5)
    assert any("turnover=0.0" in f for f in res["fails"]), \
        f"伪造 0.0 换手没被抓: {res['fails']}"


def test_etf_turnover_zero_is_not_fail(tmp_path):
    """ETF 无 `float_shares` ⇒ 0.0 是**已知基线**, 只报数不判死（避免造噪声源）。"""
    rows = [_row("510300", "2026-09-18", 3.0, 3.1, 2.9, 3.0, 1e6, turn=0.0)]
    res = dis.evaluate(_mk(tmp_path, rows), "t", "date", 5)
    assert res["fails"] == [], f"ETF 的 0 换手被误判 FAIL(噪声源): {res['fails']}"


def test_null_turnover_is_not_fabrication(tmp_path):
    """`turnover IS NULL` 是**诚实缺失**, 不是伪造值 ⇒ 不变式不许把它算进来。

    ⚠ SQL 陷阱: `NULL <= 0` 求值为 NULL(非真) ⇒ 判据必须写 `= 0.0`。
      若写成 `<= 0`, 这一行会被(或不被)一并计入, 两种都是「两种病混一个数」。
    """
    rows = [_row("600000", "2026-09-18", 10.0, 11.0, 9.0, 10.5, 1e6, turn=None)]
    res = dis.evaluate(_mk(tmp_path, rows), "t", "date", 5)
    assert res["fails"] == [], "NULL(未知)被当成伪造值 ⇒ 判据把两种病混成一个数"


def test_full_history_catches_pollution_outside_window(tmp_path):
    """**#105**：只污染**窗口之外**的日子 —— 窗口版看不见, 全表版必须看见。

    这正是 #229（科创板 volume ×100）那类「存量污染」的形状: 它是靠人手工全库扫描
    才暴露的, 因为没有传感器覆盖窗口之外。
    """
    # ⚠ 必须有 **>5 个不同日期**, 否则「最近 5 日」窗口会把污染日也框进来,
    #   测出来的就不是「窗口之外」了（本测试第一版正是这么写错的）。
    rows = [_row("600000", d, 10.0, 11.0, 9.0, 10.5, 1e6, turn=0.01)
            for d in ["2026-09-14", "2026-09-15", "2026-09-16", "2026-09-17", "2026-09-18"]]
    rows.append(_row("600001", "2024-01-05", 10.0, 11.0, 9.0, 10.5, 1e6, turn=0.0))  # 窗口外, 污染
    p = _mk(tmp_path, rows)
    win = dis.evaluate(p, "t", "date", 5)              # 只看最近 5 日
    assert win["fails"] == [], "窗口内确实是干净的 ⇒ 窗口版不该响"

    full = dis.evaluate_full_history(p, "t")
    assert any("turnover=0.0" in f for f in full["fails"]), \
        f"全表版没抓到窗口外的存量污染: {full['fails']}"


def test_full_history_silent_on_clean_data(tmp_path):
    """自证的另一半：全表版对干净数据**不许响**（否则就是噪声源）。"""
    rows = [_row(f"S{i}", d, 10.0, 11.0, 9.0, 10.5, 1e6, turn=0.01)
            for i, d in enumerate(["2024-01-05", "2025-06-10", "2026-09-18"])]
    assert dis.evaluate_full_history(_mk(tmp_path, rows), "t")["fails"] == []
