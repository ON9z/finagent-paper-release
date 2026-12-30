# -*- coding: utf-8 -*-
"""`_fund_holdings_progress` 的 **位置式 INSERT 漂移** 守卫 —— 与 `overseas_macro` 同族，但更重。

## 缺陷（2026-09-20 全库扫描发现，同日修复）
`backfill_fund_holdings_2016.py` 的写路径是：
```python
    init_progress(conn)     # ← CREATE TABLE IF NOT EXISTS (fund_code, years, updated_at)  —— 3 列
    ...                     # ← 写载荷 fund_holdings（显式列名，8 列）
    conn.execute("INSERT OR REPLACE INTO _fund_holdings_progress VALUES (?,?,?)")   # ← **位置式**
```
`CREATE TABLE IF NOT EXISTS` 对**已存在**的表是**空操作** ⇒ 活表后来被改成 **4 列**
（多 `fund_type TEXT` + CHECK），本处声明的 3 列**从未生效**；
而这条 INSERT 是**位置式** ⇒ 值个数必须等于**活表列数** ⇒ 必然抛
`table _fund_holdings_progress has 4 columns but 3 values were supplied`。

**实测（只读，2026-09-20 16:16）**：活表 4 列 `[fund_code, years, updated_at, fund_type]`，
`fund_type` 全量非空（混合型 9573 + 股票型 1122 = 10695 = 表行数）。

**比 `overseas_macro` 更重在哪**：这条 INSERT 与载荷在**同一个 `try`**，而 `except` 第一句
就是 `conn.rollback()` ⇒ 进度写失败会把**同事务里刚写的 `fund_holdings` 行一起回滚掉**。
`overseas_macro` 丢的是观察层快照；这里丢的是**载荷本身**，且该基金会**被无限重试**。
本文件 `test_known_bad_end_to_end_loses_payload_and_progress` 把这一点**跑出来**（不是断言）。

**可达性（细分）**：**潜在，当前未触发**。`backfill_idle.py:46` 每天拉起它
（`FinAgent_BackfillIdle` 任务 Ready），但 `--resume` 会跳过全部 10695 只已完成基金
⇒ `todo` 为空 ⇒ 这条 INSERT 根本没被执行（`backfill_idle.log` 09-15/16/17/18 均 0.0min/rc=0）。
**只要 `funds` 出现一只新的「股票型」而进度表里没有，立刻触发。**

## 未解的 `fund_type` 来源（**没有猜**）
git 历史（起点 `4686b76`，09-15 基线快照）里本文件一直是 `VALUES (?,?,?)`；
全仓无任何文件含 `fund_type TEXT`；⇒ 该列由一次**仓库外**的「重建 + 回填」产生。
**全仓无任何消费者读它**（`done_funds()` 只读 `fund_code`；`longrun_sentinel.py` 只读
`updated_at`；`_audit_fh_progress.py` 只读 `fund_code`）。
⇒ 修法是**只点名本脚本拥有的 3 列**，不与那个来源未明的列发生关系 —— **没有发明来源**。

## 这个守卫守什么
守**类别**（写者必须与活表列数解耦），不守**形状**（那 3 个具体列名）：
`test_writer_names_its_columns_explicitly` 是**源码级结构断言**，
将来无论表加多少列、列名怎么变，只要有人把 INSERT 写回位置式，它就 FAIL。

## 已知坏版本喂靶
`test_known_bad_*` 两个测试**实测复刻修前代码**并断言其**必然失败**，
证明本文件的断言不是恒绿。
"""
from __future__ import annotations

import importlib.util
import re
import sqlite3
import sys
import time as _real_time
import types
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

# 2026-09-20 16:16 只读实测得到的**活表** DDL / 列序（一字未改，含 CHECK 与那处重复枚举值）
_LIVE_PROGRESS_DDL = """CREATE TABLE _fund_holdings_progress (
            fund_code TEXT PRIMARY KEY, years TEXT, updated_at TEXT
        , fund_type TEXT
CHECK (fund_type IS NULL OR fund_type IN
  ('混合型','债券型','指数型','FOF','股票型','货币型','QDII','Reits','商品','')))"""

_LIVE_FUND_HOLDINGS_DDL = """CREATE TABLE fund_holdings (
    id INTEGER PRIMARY KEY AUTOINCREMENT, fund_code TEXT, fund_name TEXT, manager TEXT,
    stock_code TEXT, stock_name TEXT, ratio REAL, shares REAL, market_value REAL,
    quarter TEXT, created_at TEXT)"""

# 修前的位置式写法 —— 「已知坏版本」的原文
_OLD_POSITIONAL_SQL = "INSERT OR REPLACE INTO _fund_holdings_progress VALUES (?,?,?)"


def _load():
    spec = importlib.util.spec_from_file_location(
        "fh_backfill_mod", str(_ROOT / "backfill_fund_holdings_2016.py"))
    m = importlib.util.module_from_spec(spec)
    sys.modules["fh_backfill_mod"] = m
    spec.loader.exec_module(m)
    return m


def _live_shape_db(path: Path, codes=("000001",)) -> None:
    """建一个**形状与生产库一致**的小库：活表 4 列的进度表 + 11 列的载荷表 + funds。"""
    c = sqlite3.connect(path)
    c.execute(_LIVE_PROGRESS_DDL)
    c.execute(_LIVE_FUND_HOLDINGS_DDL)
    c.execute("CREATE TABLE funds (code TEXT, fund_type TEXT)")
    c.executemany("INSERT INTO funds VALUES (?,?)", [(x, "股票型") for x in codes])
    c.commit()
    c.close()


class _FakeTime:
    """真 `time.time()`（`run()` 用它算耗时），no-op `sleep`（免得测试真等 1.2~2.5s×11年）。"""
    time = staticmethod(_real_time.time)
    sleep = staticmethod(lambda *_: None)


def _row(fc):
    return {"fund_code": fc, "stock_code": "600519", "stock_name": "贵州茅台",
            "ratio": 9.5, "shares": 100.0, "market_value": 1.0e6, "quarter": "2026Q1"}


def _drive_run(m, db: Path, monkeypatch, only_year: int = 2026):
    """把 `run()` 驱动起来：无网络（stub akshare + fetch_year_retry）、无 sleep。"""
    monkeypatch.setattr(m, "DB", str(db))
    monkeypatch.setattr(m, "time", _FakeTime)
    monkeypatch.setitem(sys.modules, "akshare", types.ModuleType("akshare"))
    monkeypatch.setattr(m, "fetch_year_retry",
                        lambda ak, fc, y: [_row(fc)] if y == only_year else [])
    m.run(("股票型",), resume=False)


# ── 喂靶 ① : 位置式写法在活表形状上必然抛 ────────────────────────────────────
def test_known_bad_positional_form_fails_on_live_shape(tmp_path):
    """**已知坏版本喂靶**：修前的位置式语句 + 活表 4 列 ⇒ 必须抛。

    这就是「进度写失败」的机制本身。若它**不**抛，本文件其余断言失去意义。
    """
    db = tmp_path / "t.db"
    _live_shape_db(db)
    c = sqlite3.connect(db)
    cols = [r[1] for r in c.execute("PRAGMA table_info(_fund_holdings_progress)")]
    assert len(cols) == 4, f"喂靶构造失败：应复刻活表 4 列，实得 {cols}"
    with pytest.raises(sqlite3.OperationalError,
                       match="has 4 columns but 3 values were supplied"):
        c.execute(_OLD_POSITIONAL_SQL, ("000001", "2016,2017", "2026-09-20 00:00:00"))
    c.close()


# ── 喂靶 ② : 修前代码端到端 —— 载荷**和**进度一起丢（把「更重」跑出来）────────
def test_known_bad_end_to_end_loses_payload_and_progress(tmp_path, monkeypatch):
    """**已知坏版本喂靶（端到端）**：把 `record_progress` 换回位置式 ⇒
    `run()` 必须既**没写进** `fund_holdings`（载荷被 rollback 带走），
    也**没写进** `_fund_holdings_progress`。这一条是「比 overseas_macro 更重」的实测。
    """
    db = tmp_path / "t.db"
    _live_shape_db(db)
    m = _load()

    def _old_positional(conn, fund_code, years, now=None):
        conn.execute(_OLD_POSITIONAL_SQL,
                     (fund_code, years, now or "2026-09-20 00:00:00"))

    monkeypatch.setattr(m, "record_progress", _old_positional)
    _drive_run(m, db, monkeypatch)

    c = sqlite3.connect(db)
    n_payload = c.execute("SELECT COUNT(*) FROM fund_holdings").fetchone()[0]
    n_progress = c.execute("SELECT COUNT(*) FROM _fund_holdings_progress").fetchone()[0]
    c.close()
    assert n_progress == 0, "喂靶构造失败：坏版本竟然写进了进度表"
    assert n_payload == 0, (
        f"喂靶构造失败：坏版本的载荷行竟然幸存（{n_payload} 行）—— "
        f"那就说明 rollback 耦合不成立，「更重」的论断失效，本守卫要重写")


# ── 修后：载荷与进度都落库 ───────────────────────────────────────────────────
def test_fixed_end_to_end_writes_payload_and_progress(tmp_path, monkeypatch):
    """**核心判据**：修后端到端 ⇒ 载荷与进度**都**落库，且 `fund_type` 不被本脚本触碰。"""
    db = tmp_path / "t.db"
    _live_shape_db(db)
    m = _load()
    _drive_run(m, db, monkeypatch)

    c = sqlite3.connect(db)
    n_payload = c.execute("SELECT COUNT(*) FROM fund_holdings").fetchone()[0]
    prog = c.execute("SELECT fund_code, years, updated_at, fund_type "
                     "FROM _fund_holdings_progress").fetchall()
    c.close()
    assert n_payload == 1, f"载荷没落库: {n_payload} 行"
    assert len(prog) == 1, f"进度没落库: {prog}"
    assert prog[0][0] == "000001"
    assert prog[0][1] == ",".join(str(y) for y in m.YEARS), f"years 不对: {prog[0][1]}"
    assert prog[0][3] is None, "本脚本不该给来源未明的 fund_type 造值"


def test_record_progress_is_idempotent(tmp_path):
    """`--resume` 会反复对同一只基金调它 ⇒ 必须幂等（REPLACE，行数不涨）。"""
    db = tmp_path / "t.db"
    _live_shape_db(db)
    m = _load()
    c = sqlite3.connect(db)
    m.record_progress(c, "000001", "2016,2017")
    m.record_progress(c, "000001", "2016,2017,2018")
    n = c.execute("SELECT COUNT(*) FROM _fund_holdings_progress").fetchone()[0]
    years = c.execute("SELECT years FROM _fund_holdings_progress").fetchone()[0]
    c.close()
    assert n == 1, f"不幂等，行数={n}"
    assert years == "2016,2017,2018", "REPLACE 没生效（years 没被更新）"


# ── 守类别而非形状：源码级结构断言 ───────────────────────────────────────────
def _positional_hits(sql_texts):
    """判据本体：返回「表名后没紧跟 '('」的命中 —— 即**位置式**写法。

    抽出来是为了能被 `test_guard_predicate_rejects_known_bad` 直接喂已知坏输入。
    """
    hits = []
    for s in sql_texts:
        for m in re.finditer(
                r"INSERT\s+(?:OR\s+\w+\s+)?INTO\s+_fund_holdings_progress\s*(\S?)",
                s, re.IGNORECASE):
            hits.append(m.group(1))
    return hits


def _sql_strings_in(path: Path):
    """取源码里全部字符串常量。Python 把相邻字面量在**编译期合并** ⇒ 源码里的隐式
    拼接到这里已是**一条完整 SQL**，换行/拼接骗不过 AST。"""
    import ast
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def test_guard_predicate_rejects_known_bad():
    """**已知坏版本喂靶（判据级）**：把修前的**原文**喂给判据 ⇒ 必须判为位置式。

    若这条不成立，说明判据认不出坏版本，``test_writer_names_its_columns_explicitly``
    就是恒绿的死守卫。**本条与源码当前状态无关**，喂的是硬编码的修前原文。
    """
    assert _OLD_POSITIONAL_SQL.count("?") == 3, "喂靶原文被改动过，请重新核对修前写法"
    hits = _positional_hits([_OLD_POSITIONAL_SQL])
    assert hits == ["V"], f"判据没能识破修前的位置式写法，实得 {hits!r}（'V' 来自 VALUES）"
    assert [h for h in hits if h != "("], "判据应把它判为**非显式**，否则守卫无意义"


def test_writer_names_its_columns_explicitly():
    """**守类别**：对本表的 INSERT 必须**显式点名列**，不能是位置式。

    与列名/列数无关 —— 将来表再加列也照样覆盖。位置式一旦回归，本断言即 FAIL。
    """
    hits = _positional_hits(_sql_strings_in(_ROOT / "backfill_fund_holdings_2016.py"))
    assert hits, ("没找到任何对 _fund_holdings_progress 的 INSERT —— 守卫失去靶子，须先修守卫"
                  "（若确已删除该写入路径，请连同本守卫一起删，别留恒绿的死守卫）")
    bad = [h for h in hits if h != "("]
    assert not bad, (
        f"对 _fund_holdings_progress 的 INSERT 又变回**位置式**了（表名后紧跟 {bad!r} 而非 '('）—— "
        f"活表 4 列而值只有 3 个时会抛 'has 4 columns but 3 values were supplied'，"
        f"且 except 里的 rollback 会把同事务的 fund_holdings 载荷一起丢掉")
