# -*- coding: utf-8 -*-
"""守卫 —— `_check_qfq_completeness` 的 SQL 在 2026-10-05 提速后，**判据语义必须没变**。

## 为什么有它（2026-10-05）

权威判据 `scripts/_check_qfq_completeness.py` 原来那条 SQL，让 SQLite 对
`stock_daily_qfq`（生产库 1148 万行）**每次执行现建**一个 code 自动覆盖索引
⇒ 单次 **192.6 s**，而它挂在 **SessionStart（每轮开工）+ 每次 git commit** 上。

⭐ 提速做法 = 先把 q 预筛成同一下界的窗口（`MATERIALIZED` CTE）再 LEFT JOIN。
实测生产库 10 日窗口 **173.1 s → 0.18 s** 且逐行相同。

⚠⚠ 但「快」不是本测试管的 —— 本测试管的是 **语义**：
  ⭐ **新写法对【任何】数据形状，必须与【旧写法】逐行给出同一个 `(date, hit, tot)`。**
  ⛔ 特别要防的是那条「更快但会漂移」的写法（两条单表计数相减）——
     它只在 `q ⊆ s` 且 `q` 无重复时才等价；一旦 q 出现重复行，它会把异常
     **静默换一个症状**。故下面**故意喂重复行 / 孤儿行**给新旧两条 SQL 比。

⚠ 本测试**故意把旧 SQL 逐字抄进来当语义基准**（⚠ 不是「照新实现再写一遍」）：
  若将来有人有意改判据，**这条测试会红** —— 那是设计如此：改判据必须**显式改基准**。

## ⭐ 2026-10-15：判据**有意**改了 —— 基准已**显式**同步（就是上面那句说的那种改动）

用户逐字裁决「判据加『停牌日不算缺口』」。根因：`stock_daily_qfq` 由 `baostock` 构建，
**只出【成交日】** ⇒ 停牌股（`volume=0`）本就无 qfq 行 ⇒ 旧判据把它算成「缺口」= **假阴性**
（证据三条独立通路：`docs/audit-20261015/qfq-gap-is-suspension-not-gap.md`）。

⇒ `_SQL_BASELINE` **加了 `AND s.volume > 0`**，fixture **加了 `volume` 列**与一只**停牌负样本**
（`_SUSP`，`volume=0`，在 `s` 里、⛔ 不在 `q` 里）—— ⭐ 它**必须被两边都忽略**。
⚠ 等价性断言（新 == 旧）因此**仍是**在比同一套判据 ⇒ 它管的那件事（提速没改语义）**没变**。
⭐ 另加一条 `test_suspended_rows_are_excluded_...`，**双向**证明这个新增子句**真的在起作用**
（⛔ 不是被两边一起忽略的恒真项）。
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

_SPEC = importlib.util.spec_from_file_location(
    "_qfc_under_test", ROOT / "scripts" / "_check_qfq_completeness.py")
qfc = importlib.util.module_from_spec(_SPEC)
sys.modules["_qfc_under_test"] = qfc
_SPEC.loader.exec_module(qfc)


# ── 语义基准：2026-10-05 之前的原 SQL ⭐ + 2026-10-15 的判据追加（`AND s.volume > 0`）──
#    ⚠ 两次改动都必须在**这里**显式落笔 —— 否则它就不再是「一套判据」的基准了。
_SQL_BASELINE = """SELECT s.date,
                          SUM(CASE WHEN q.code IS NOT NULL THEN 1 ELSE 0 END) hit,
                          COUNT(*) tot
                   FROM stock_daily s
                   LEFT JOIN stock_daily_qfq q ON q.date = s.date AND q.code = s.code
                   WHERE s.date >= (SELECT MIN(date) FROM (SELECT DISTINCT date FROM stock_daily
                                                           ORDER BY date DESC LIMIT ?))
                     AND s.code NOT LIKE '16%'
                     AND s.volume > 0
                   GROUP BY s.date ORDER BY s.date DESC"""

# ⚠ 同一条 SQL，**去掉 2026-10-15 那个子句** —— 只用于 `test_suspended_rows_...` 的**反向**夹逼。
_SQL_NO_VOL = _SQL_BASELINE.replace("AND s.volume > 0", "")
# ⚠ 防「替换静默打滑」：若上面那句没命中，`_SQL_NO_VOL` 会**等于** `_SQL_BASELINE`
#   ⇒ 那条「反向」断言会变成**恒真**的两边相等（准则 06）。
assert "volume > 0" not in _SQL_NO_VOL and "volume > 0" in _SQL_BASELINE, \
    "⛔ 去掉 volume 子句的替换没生效 ⇒ 反向夹逼会恒真"

_DATES = ["2026-09-01", "2026-09-02", "2026-09-03", "2026-09-04", "2026-09-05"]
_CODES = ["000001", "000002", "600000", "600001"]
_LOF = "161725"          # ⭐ 整类被排除（`EXCLUDE_PREFIXES = ("16",)`）
_SUSP = "000003"         # ⭐ 停牌股：在 `s` 里、⛔ 不在 `q` 里、`volume=0` ⇒ 新判据必须忽略它
_VOL = 1000.0            # 正常（有成交）的量
_SUSP_VOL = 0.0          # 停牌：`stock_daily_qfq` 里本就**不该**有它的行


def _mk_db(tmp_path) -> str:
    """对抗性 fixture —— 每个日期喂一种【已知会出问题】的形状。

    ⚠ 每天一种，⛔ 不混在一起，否则分不清是哪一种形状把哪条 SQL 带偏的。
    """
    p = tmp_path / "qfq_eq.db"
    c = sqlite3.connect(str(p))
    c.execute("CREATE TABLE stock_daily (date TEXT, code TEXT, volume REAL)")
    c.execute("CREATE TABLE stock_daily_qfq (date TEXT, code TEXT)")
    # ⭐ `idx_qfq_date` 必须建：新 SQL 用 `INDEXED BY idx_qfq_date`（生产库有这个索引）。
    c.execute("CREATE INDEX idx_qfq_date ON stock_daily_qfq(date)")

    s_rows, q_rows = [], []
    for i, d in enumerate(_DATES):
        s_rows += [(d, k, _VOL) for k in _CODES]
        s_rows.append((d, _LOF, _VOL))                # 16 段：在 s 里、⛔ 不在 q 里
        # ⭐ 停牌段（2026-10-15 加）：**每日都在 `s` 里**、`volume=0`、⛔ 无 qfq 行
        #   ⇒ 新判据必须把它从 `hit` 与 `tot` 里**同时**剔除（⛔ 不是只从一边）
        s_rows.append((d, _SUSP, _SUSP_VOL))
        if i == 0:                                    # D1 全覆盖（16 段除外，本就该排除）
            q_rows += [(d, k) for k in _CODES]
        elif i == 1:                                  # D2 真缺口：少两只
            q_rows += [(d, k) for k in _CODES[:2]]
        elif i == 2:                                  # D3 ⚠ q 有【重复行】（最危险的那类异常）
            q_rows += [(d, k) for k in _CODES]
            q_rows.append((d, _CODES[0]))
        elif i == 3:                                  # D4 ⚠ q 有【孤儿行】（不在 s 里）
            q_rows += [(d, k) for k in _CODES]
            q_rows.append((d, "999999"))
        else:                                         # D5 q 整日缺失
            pass
    c.executemany("INSERT INTO stock_daily VALUES (?,?,?)", s_rows)
    c.executemany("INSERT INTO stock_daily_qfq VALUES (?,?)", q_rows)
    c.commit()
    c.close()
    return str(p)


def _baseline(db: str, days: int) -> list[tuple]:
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return [(d, h, t) for d, h, t in c.execute(_SQL_BASELINE, (days,))]
    finally:
        c.close()


def _baseline_no_vol(db: str, days: int) -> list[tuple]:
    """⚠ 只给 `test_suspended_rows_...` 用：**去掉** 2026-10-15 那个子句的同一个基准。"""
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return [(d, h, t) for d, h, t in c.execute(_SQL_NO_VOL, (days,))]
    finally:
        c.close()


def _under_test(db: str, days: int) -> list[tuple]:
    return [(d, h, t) for d, h, t, _r, _ok in qfc.check(days=days, db=db)]


def test_new_sql_matches_old_sql_on_adversarial_shapes(tmp_path):
    """⭐ 核心断言：新 SQL == 旧 SQL，逐行、对每个窗口长度。"""
    db = _mk_db(tmp_path)
    for n in (1, 2, 3, 4, 5, 10, 99):
        old, new = _baseline(db, n), _under_test(db, n)
        assert new == old, (
            "⛔ days=%d 时新旧 SQL 输出不同 ⇒ 判据语义被改了\n"
            "  旧(baseline) = %s\n  新(被测)     = %s" % (n, old, new))


def test_same_day_duplicate_rows_are_not_silently_hidden(tmp_path):
    """⚠ D3 那一格：`q` 有重复行时，`hit` **必须** > 当日正常值（⛔ 不许被去重抹掉）。

    ⭐ 这条是冲着「更快的那条单表计数写法」来的 —— 它在这种输入下会**少算**。
    """
    db = _mk_db(tmp_path)
    rows = {d: (h, t) for d, h, t in _under_test(db, 5)}
    d_dup = _DATES[2]
    assert d_dup in rows, "fixture 坏了：D3 不在结果里"
    h, t = rows[d_dup]
    assert t == len(_CODES) + 1, "tot 应含 16 段那一行（只有 LIKE '16%%' 该被排除）"
    assert h == len(_CODES) + 1, (
        "⚠ 重复行使 hit 比正常多 1 ⇒ 新 SQL 必须与旧 SQL 一样把它算进去（实测 h=%d）" % h)


def test_exclude_prefix_still_applies(tmp_path):
    """⭐ 口径未漂移：`16` 段整类**被 `WHERE` 在聚合之前滤掉** ⇒ hit 与 tot **都不含它**。

    ⚠ 我第一版把这条写成「16 段应计入 tot」而它红了 —— ⭐ **是测试错、不是生产错**：
      `WHERE ... AND s.code NOT LIKE '16%'` 作用在 `s` 上，聚合**之前**就把那行去掉了
      ⇒ `tot` 也不含它（⭐ 而**等价性测试**当时是绿的 ⇒ 它才是那个真锁）。
    """
    db = _mk_db(tmp_path)
    lof = qfc.EXCLUDE_PREFIXES[0]
    assert _LOF.startswith(lof), "fixture 与 EXCLUDE_PREFIXES 脱节了"
    rows = {d: (h, t) for d, h, t in _under_test(db, 5)}
    h_full, t_full = rows[_DATES[0]]          # 全覆盖那日
    assert t_full == len(_CODES), "16 段⛔ 不该进 tot（WHERE 在聚合前就滤掉了它）"
    assert h_full == len(_CODES), "16 段⛔ 不该进 hit（它整类不在 qfq 里）"
    # ⚠ 反向：fixture 里那一行**确实存在**（否则上面两条就是空满足）
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    n_lof = c.execute("SELECT COUNT(*) FROM stock_daily WHERE code LIKE ?", (lof + "%",)).fetchone()[0]
    c.close()
    assert n_lof > 0, "fixture 里根本没有 16 段的行 ⇒ 上面两条是空满足"


def test_suspended_rows_are_excluded_by_the_new_criterion(tmp_path):
    """⭐ 2026-10-15 新增子句（`AND s.volume > 0`）的**双向**夹逼（准则 05/06）。

    ⚠ 为什么单列一条：「新 == 旧」那条等价性断言**抓不到**这个子句 ——
      若两边**一起**忽略停牌行，它照样绿（⭐ 那条断言管的是「提速没改语义」，⛔ 不是「判据对不对」）。
      ⇒ 必须**单独**证明：喂停牌样本时，新判据的 `tot` 比「去掉那个子句」**恰少 1**。
    ⭐ 同时反向：停牌样本**确实在 `s` 表里**（⛔ 否则「少 1」是空满足）。
    """
    db = _mk_db(tmp_path)
    rows = {d: (h, t) for d, h, t in _under_test(db, 5)}
    rows_novol = {d: (h, t) for d, h, t in _baseline_no_vol(db, 5)}
    assert set(rows) == set(_DATES), "fixture 坏了：日期不全"
    assert set(rows_novol) == set(_DATES), "fixture 坏了：无 volume 基准的日期不全"
    for d in _DATES:
        h_new, t_new = rows[d]
        h_old, t_old = rows_novol[d]
        assert t_old - t_new == 1, (
            "⚠ 每日恰有 1 只停牌股 ⇒ 去掉 `volume>0` 后 tot 必须多 1（实测 %d→%d，%s）"
            % (t_new, t_old, d))
        assert h_old == h_new, (
            "⚠ 停牌样本无 qfq 行 ⇒ 它只该改 tot，⛔ 不该改 hit（实测 %d→%d，%s）"
            % (h_new, h_old, d))
    # ⚠ 反向：停牌样本**确实存在**于 s 表（⛔ 否则上面那两条是空满足）
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    n_susp = c.execute("SELECT COUNT(*) FROM stock_daily WHERE code=? AND volume=0",
                       (_SUSP,)).fetchone()[0]
    c.close()
    assert n_susp == len(_DATES), "fixture 里停牌样本不在 s 表 ⇒ 上面的差是空满足"


def test_query_still_windows_the_join_source(tmp_path):
    """⚠ 形状锁（⛔ 不是性能证明）：那个「预筛窗口」必须还在 SQL 里。

    ⭐ 真正的性能证据在**生产库上量的 173.1 s → 0.18 s**（见模块注释与提交信息）；
       fixture 太小，⛔ 量不出性能。这条只防「有人把窗口删回去」。
       ⚠ 若将来有条更好的写法，**改这条断言是正当的** —— 但那时要**同时**证明新旧等价。
    """
    src = (ROOT / "scripts" / "_check_qfq_completeness.py").read_text(encoding="utf-8")
    assert "MATERIALIZED" in src, "预筛窗口（MATERIALIZED CTE）不见了 ⇒ 会退回每次全表现建索引"
    assert "INDEXED BY idx_qfq_date" in src, "窗口没走 idx_qfq_date ⇒ 预筛无意义"


def test_the_two_tables_are_genuinely_in_play(tmp_path):
    """⚠ 反向夹逼：若 fixture 里 q 表是空的，上面「新旧相等」会**因为两边都空而恒真**。

    ⭐ 这条证明上面的相等**不是空满足**（记忆 `work-style-vacuous-criterion-census`）。
    """
    db = _mk_db(tmp_path)
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    n_q = c.execute("SELECT COUNT(*) FROM stock_daily_qfq").fetchone()[0]
    c.close()
    assert n_q > 0, "q 表是空的 ⇒ 上面的等价性断言是空满足"
    rows = _under_test(db, 5)
    assert any(h > 0 for _d, h, _t in rows), "所有日期 hit 都是 0 ⇒ 判据其实没在工作"
