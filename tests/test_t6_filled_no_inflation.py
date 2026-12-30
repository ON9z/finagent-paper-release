"""T6 验收：`process_pending` 的 `filled` 只许数【真成交】（2026-09-24 用户拍板）。

## 缺陷本体（读码实测）
`async_orders.py` 的 `_execute_order` 原有 **3 条 `return` 无值路径**：
① 涨跌停跳过（`_circuit_ok` 为假）② 持仓不足取消 ③ `except Exception` 吞异常（`:323-324`）。
⚠ 而 `process_pending` 在那 4 个调用点**无条件 `filled += 1`** ⇒ ⭐ **虚报成交**。
⭐ **`T6` 记录的实测形态走的正是 ③**：内部 `PaperBroker.place_order` 因**写锁冲突**抛异常被吞，
`filled` 照加 —— 而订单**仍留 `pending`** ⇒ 下一轮重试 ⇒ **计数与状态不一致**。

## 本测试
① **`except` 路径**：让 `PaperBroker.place_order` 抛异常 ⇒ `filled` **必须为 0**（修前会是 1）；
② **反向夹逼**：让它成功 ⇒ `filled` **必须为 1**（⛔ 别把修复做成"永远 0"）。
⚠ 只碰临时库。

## ⚠ 未修的另一半（登记在账本 `T6` 行的残余）
**自伤写锁**：`:297` 的 `PaperPortfolio` **另开一个连接**，而外层 `conn` 的写事务
（由上一单的 `UPDATE pending_orders` 打开、直到 `:249` 才 commit）**还攥着** ⇒ 第二个连接写不进。
⚠ 那是**事务边界**问题，需要单独判（与 `work-style-long-txn-across-io-starves-writers` 同族）。
"""
from __future__ import annotations

import sqlite3

import pytest

from src.simulation import async_orders as ao


class _Quotes:
    """最小 quotes 替身：`_get_price` 会按列名找 —— 用 pandas 太重，直接打桩 `_get_price`。"""


def _mk(tmp_path, monkeypatch, n=1):
    """建临时库 + n 笔 pending 限价单（价格条件已满足 ⇒ 每笔都会尝试成交）。"""
    db = tmp_path / "a.db"
    monkeypatch.setattr(ao, "DB", str(db))
    c = sqlite3.connect(str(db))
    c.execute("CREATE TABLE pending_orders (id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT,"
              " direction TEXT, quantity INT, limit_price REAL, order_type TEXT, status TEXT,"
              " portfolio TEXT, confidence REAL, created_at TEXT, execute_at TEXT, parent_id INT,"
              " notes TEXT, signal_id INT, strategy_name TEXT)")
    for i in range(n):
        c.execute("INSERT INTO pending_orders(symbol,direction,quantity,limit_price,order_type,status,"
                  "portfolio,confidence,created_at,execute_at,parent_id,notes,signal_id,strategy_name)"
                  " VALUES('600519','BUY',100,2000.0,'limit','pending','main_paper',0.8,"
                  "'2026-09-24','2026-09-24',NULL,?,NULL,'momentum')", (f"t{i + 1}",))
    c.commit()
    c.close()
    m = ao.AsyncOrderManager()
    monkeypatch.setattr(m, "_is_trading_time", lambda: True)
    monkeypatch.setattr(m, "_get_price", lambda q, s: 1900.0)   # ≤ limit 2000 ⇒ 会尝试成交
    monkeypatch.setattr(m, "_circuit_ok", staticmethod(lambda *a, **k: True))
    return m, str(db)


@pytest.fixture()
def aom(tmp_path, monkeypatch):
    return _mk(tmp_path, monkeypatch, 1)


@pytest.fixture()
def aom2(tmp_path, monkeypatch):
    return _mk(tmp_path, monkeypatch, 2)


def _status(db):
    c = sqlite3.connect(db)
    try:
        return c.execute("SELECT status FROM pending_orders WHERE id=1").fetchone()[0]
    finally:
        c.close()


def _rc(db):
    """重试计数（`retry_count` 由 `_init_table` 的 ALTER 迁移补上 ⇒ fixture 不必自己建该列）。"""
    c = sqlite3.connect(db)
    try:
        return c.execute("SELECT COALESCE(retry_count,0) FROM pending_orders WHERE id=1").fetchone()[0]
    finally:
        c.close()


def test_execute_failure_not_counted(aom, monkeypatch):
    """⭐ 判据（**这一半没变**）：`place_order` 抛异常 ⇒ `filled` 必须为 0（⛔ 不许虚报）。

    ⚠⚠ **状态那一半的期望值被改过两次，如实记录**：
      ①（09-24）「失败后状态不该变（仍 `pending`）」；
      ②（09-25 #4）「异常 ⇒ `failed`（终态）」；
      ③（09-25 #1 重试，**本条**）「异常 ⇒ 先留 `pending` 重试，**用尽 `MAX_ORDER_RETRIES` 才 `failed`**」。
    ⇒ ⚠ 改期望不是「把测试改绿以掩盖缺陷」（记忆 `work-style-fixing-test-can-hide-defect`）：
    **判据被用户改写了两次**；而 `filled == 0` 这个**核心断言三次都没动**。
    """
    m, db = aom
    from src.simulation.paper_broker import PaperBroker
    def _boom(*a, **k):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(PaperBroker, "place_order", _boom)
    r = m.process_pending(_Quotes())
    assert r["filled"] == 0, f"执行失败竟然计了成交：{r}"
    # 第 1 次失败 ⇒ 留 pending 待重试（⛔ 不是立刻判死）
    assert _status(db) == "pending", f"首次失败不该立刻终态，得 {_status(db)}"
    assert _rc(db) == 1, f"重试计数应为 1，得 {_rc(db)}"
    assert r["failed"] == 0 and r["filled"] == 0, f"本轮不该有终态：{r}"


def test_failed_only_after_max_retries(aom, monkeypatch):
    """⭐⭐ 本项主判据：连续失败**恰好** `MAX_ORDER_RETRIES` 次才落终态，之后**再也不碰**。"""
    m, db = aom
    from src.simulation.paper_broker import PaperBroker
    calls = []
    def _boom(*a, **k):
        calls.append(1)
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(PaperBroker, "place_order", _boom)

    for i in range(1, ao.MAX_ORDER_RETRIES):          # 前 N-1 轮：仍 pending
        m.process_pending(_Quotes())
        assert _status(db) == "pending", f"第 {i} 次失败就终态了（应重试）：{_status(db)}"
        assert _rc(db) == i, f"重试计数应为 {i}，得 {_rc(db)}"
    assert len(calls) == ao.MAX_ORDER_RETRIES - 1

    r = m.process_pending(_Quotes())                  # 第 N 轮：终态
    assert _status(db) == "failed", f"重试用尽后应终态 failed，得 {_status(db)}"
    assert _rc(db) == ao.MAX_ORDER_RETRIES
    assert r["failed"] == 1, f"终态应上报：{r}"

    n = len(calls)
    m.process_pending(_Quotes())                      # 第 N+1 轮：⛔ 不再碰
    assert len(calls) == n, "failed 订单竟然被重试了（应终态）"


def test_transient_failure_recovers_on_retry(aom, monkeypatch):
    """⭐⭐ 本项存在的**全部理由（准则 18）**：瞬时失败必须能自愈。

    `place_order` 前两次抛异常、第三次成功 ⇒ 订单最终必须 **`filled`**、`filled == 1`。
    ⚠ 在「一次异常就判死」的版本上，本测试**必红**（第一轮就 `failed` ⇒ 再也不会成交）。
    ⚠ 用 `sqlite3.OperationalError('database is locked')` —— 这正是**真实发生过**的瞬时形态
      （自伤写锁），而不是我编出来的假异常。
    """
    m, db = aom
    from src.simulation.paper_broker import PaperBroker
    calls = []
    def _flaky(**k):
        calls.append(1)
        if len(calls) < 3:
            raise sqlite3.OperationalError("database is locked")
        return {"success": True}
    monkeypatch.setattr(PaperBroker, "place_order", staticmethod(_flaky))
    monkeypatch.setattr(m, "_place_verify_after_fill", lambda *a, **k: None)
    monkeypatch.setattr(m, "_record_trade_memory", staticmethod(lambda *a, **k: None))

    m.process_pending(_Quotes())
    m.process_pending(_Quotes())
    assert _status(db) == "pending", _status(db)
    r = m.process_pending(_Quotes())                  # 第三次成功
    assert r["filled"] == 1, f"瞬时失败没能自愈（一次异常就判死的旧行为）：{r}"
    assert _status(db) == "filled", _status(db)


def test_max_retries_one_restores_immediate_terminal(aom, monkeypatch):
    """⚠ **反向夹逼**（也是可用性守卫）：把上限设成 1 ⇒ 恢复「一次异常即终态」的字面语义。

    ⛔ 没有这一条，「重试」就可能被做成「永不终态」而无人发现。
    """
    m, db = aom
    monkeypatch.setattr(ao, "MAX_ORDER_RETRIES", 1)
    from src.simulation.paper_broker import PaperBroker
    monkeypatch.setattr(PaperBroker, "place_order",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    r = m.process_pending(_Quotes())
    assert _status(db) == "failed" and r["failed"] == 1, f"{_status(db)} {r}"


def test_fill_survives_verify_order_failure(aom, monkeypatch):
    """⭐⭐ **自伤修复的判据**：成交后补挂止损单失败 ⇒ 状态必须仍 `filled`、且**如实计 1 笔**。

    ⚠ 为什么这条最要紧：`_has_pending_buy`（`trading_daemon.py:2615`）只认 `status='pending'`
    ⇒ 把一个**已成交**的仓判成 `failed` 会**放行重入 ⇒ 重复建仓**；而判成 `pending` 重试
    ⇒ 会**再下一次单 ⇒ 双重成交**。两条都比"止损单没挂上"更坏。
    ⚠ **实测**：去掉就地 try 的变体上，本测试**恰好是唯一**变红的那条（1 failed / 11 passed），
      报的是 `{'filled': 0, ...}` —— ⭐ 即**成交了却少报**，与 `status='filled'` 自相矛盾。
    """
    m, db = aom
    from src.simulation.paper_broker import PaperBroker
    monkeypatch.setattr(PaperBroker, "place_order", staticmethod(lambda **k: {"success": True}))
    monkeypatch.setattr(m, "_record_trade_memory", staticmethod(lambda *a, **k: None))
    monkeypatch.setattr(m, "_place_verify_after_fill",
                        lambda *a, **k: (_ for _ in ()).throw(sqlite3.OperationalError("locked")))
    r = m.process_pending(_Quotes())
    assert _status(db) == "filled", (
        f"成交后补挂止损单失败 ⇒ 订单被误判为 {_status(db)!r}；"
        "而 failed 不再阻塞重入 / pending 会重复下单")
    assert r["filled"] == 1 and r["failed"] == 0, r


def test_fill_survives_memory_write_failure(aom, monkeypatch):
    """⚠ 同一个洞的**第二条入口**：`_record_trade_memory` 夹在 `UPDATE status='filled'` 与
    补挂止损单**之间**。它若抛异常，旧的外层 `except` 同样会把已成交的单吞掉。

    ⚠ 生产里 `_record_trade_memory` **自己吞异常**（它是 staticmethod + try/except），
      所以本条是**注入式**验证（用户 #4 的判据原文就是「注入异常」）——
      但它证明的是 `traded_ok` 旗标真的在起作用，而不是恰好没被触发（准则 06：判据会不会恒真）。
    """
    m, db = aom
    from src.simulation.paper_broker import PaperBroker
    monkeypatch.setattr(PaperBroker, "place_order", staticmethod(lambda **k: {"success": True}))
    monkeypatch.setattr(m, "_place_verify_after_fill", lambda *a, **k: None)
    monkeypatch.setattr(m, "_record_trade_memory",
                        staticmethod(lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))))
    r = m.process_pending(_Quotes())
    assert _status(db) == "filled", f"成交后记忆写入抛异常 ⇒ 状态被改成 {_status(db)!r}"
    assert r["filled"] == 1, f"成交了却少报：{r}"


def test_notes_append_survives_null(aom, monkeypatch):
    """⚠ SQLite 陷阱：`NULL || 'x'` 结果是 **NULL** ⇒ 用 `COALESCE` 才不会把原 notes 抹掉。"""
    m, db = aom
    c = sqlite3.connect(db)
    c.execute("UPDATE pending_orders SET notes=NULL WHERE id=1")
    c.commit(); c.close()
    from src.simulation.paper_broker import PaperBroker
    # ⚠ 必须 `staticmethod`：直接给类属性挂裸 lambda，经实例访问会**多收到一个 self**
    #   （我第一次写错时实测异常类型变成 TypeError，掩盖了要测的那条路径）
    monkeypatch.setattr(PaperBroker, "place_order",
                        staticmethod(lambda **k: (_ for _ in ()).throw(RuntimeError("x"))))
    m.process_pending(_Quotes())
    c = sqlite3.connect(db)
    notes = c.execute("SELECT notes FROM pending_orders WHERE id=1").fetchone()[0]
    c.close()
    assert notes is not None and "RuntimeError" in notes, f"notes 被抹成 {notes!r}"


def test_mark_failed_never_raises():
    """⚠ 失败处理自身出错**不得再抛** —— 否则一个坏单会打断整轮撮合（其余单本来好好的）。"""
    class _BadConn:
        def execute(self, *a, **k):
            raise sqlite3.OperationalError("conn is broken")
        def commit(self):
            raise sqlite3.OperationalError("conn is broken")
    # 返回 False（=未能确认终态）而不是抛出去
    assert ao.AsyncOrderManager._handle_exec_failure(object(), _BadConn(), 1, RuntimeError("o")) is False


# ══════════════════════════════════════════════════════════════════════════════
# #4 的核心：**写锁必须在下一单开始前释放**（`commit()` 的位置 = 写锁持有时长）
# ⚠ 这是"自伤写锁"的**唯一**可判据：在网络/第二条连接那一刻从**另一条连接**抢写锁。
# ══════════════════════════════════════════════════════════════════════════════

def test_write_lock_released_before_next_order(aom2, monkeypatch):
    """⭐⭐ #4 主判据（**在旧代码上必红**）：第 2 单执行时，第 1 单的写事务必须**已提交**。

    判据形状（照 `work-style-long-txn-across-io-starves-writers`）：在第 2 单真正动 DB 的那一刻，
    从**第二条连接**抢写锁 —— ⛔ 不许等 30s 超时（用 0.2s），抢不到就是 FAIL。
    ⚠ 旧实现把 commit 攒到整轮末尾 ⇒ 第 1 单的 `UPDATE status='filled'` 未提交 ⇒ 第 2 单抢不到锁。
    """
    m, db = aom2
    probe = {"ok": None, "err": None, "rounds": 0}

    from src.simulation.paper_broker import PaperBroker
    def _place(**k):
        probe["rounds"] += 1
        if probe["rounds"] == 2:        # 第 2 单真正动 DB 之前的那一刻
            try:
                c2 = sqlite3.connect(db, timeout=0.2)   # ⛔ 短超时：抢不到就立刻失败
                c2.execute("UPDATE pending_orders SET notes=notes WHERE id=1")
                c2.commit(); c2.close()
                probe["ok"] = True
            except Exception as e:
                probe["ok"] = False
                probe["err"] = repr(e)
        return {"success": True}
    monkeypatch.setattr(PaperBroker, "place_order", staticmethod(_place))
    monkeypatch.setattr(m, "_place_verify_after_fill", lambda *a, **k: None)
    monkeypatch.setattr(m, "_record_trade_memory", staticmethod(lambda *a, **k: None))

    r = m.process_pending(_Quotes())
    assert probe["rounds"] == 2, f"两单都该尝试成交：{probe}"
    assert probe["ok"] is True, (
        f"第 2 单执行时写锁仍被第 1 单攥着（自伤写锁）：{probe['err']}")
    assert r["filled"] == 2, f"两单都该成交：{r}"


def test_status_written_even_if_process_dies_after_order(aom2, monkeypatch):
    """⚠ #4 的重罪（比停顿更重）：`filled` 未提交 + 进程死 ⇒ 订单仍 `pending` ⇒ **重复下单**。

    判据：**单笔成交后、整轮结束前**，从第二条连接读到的状态必须已经是 `filled`
    （旧实现此时读到的是 `pending` ⇒ 崩在这里就是重复下单）。
    """
    m, db = aom2
    seen = {"rounds": 0, "status_at_round2": None}

    from src.simulation.paper_broker import PaperBroker
    def _place(**k):
        seen["rounds"] += 1
        if seen["rounds"] == 2:
            c2 = sqlite3.connect(db, timeout=5)
            seen["status_at_round2"] = c2.execute(
                "SELECT status FROM pending_orders WHERE id=1").fetchone()[0]
            c2.close()
        return {"success": True}
    monkeypatch.setattr(PaperBroker, "place_order", staticmethod(_place))
    monkeypatch.setattr(m, "_place_verify_after_fill", lambda *a, **k: None)
    monkeypatch.setattr(m, "_record_trade_memory", staticmethod(lambda *a, **k: None))
    m.process_pending(_Quotes())
    assert seen["status_at_round2"] == "filled", (
        f"第 1 单成交后状态【未提交】（读到 {seen['status_at_round2']!r}）"
        " ⇒ 此刻进程若死, 该单仍是 pending ⇒ 下一轮重复下单")


def test_verify_order_insert_also_committed(aom2, monkeypatch):
    """⚠⚠ 准则 17（半个修复）：只在 `status='filled'` 后 commit **不够** —— BUY 之后还会
    `_place_verify_after_fill` **再 INSERT 一笔**，那会**重新打开**写事务 ⇒ 下一单照样撞锁。
    本题专测那一笔：第 2 单执行时也必须抢得到锁。
    """
    m, db = aom2
    probe = {"rounds": 0, "ok": None, "err": None}

    from src.simulation.paper_broker import PaperBroker
    def _place(**k):
        probe["rounds"] += 1
        if probe["rounds"] == 2:
            try:
                c2 = sqlite3.connect(db, timeout=0.2)
                c2.execute("UPDATE pending_orders SET notes=notes WHERE id=1")
                c2.commit(); c2.close()
                probe["ok"] = True
            except Exception as e:
                probe["ok"] = False
                probe["err"] = repr(e)
        return {"success": True}
    monkeypatch.setattr(PaperBroker, "place_order", staticmethod(_place))
    monkeypatch.setattr(m, "_record_trade_memory", staticmethod(lambda *a, **k: None))
    # ⚠ 这一条**不打桩** `_place_verify_after_fill` —— 就是要它真的 INSERT
    m.process_pending(_Quotes())
    c = sqlite3.connect(db)
    n_verify = c.execute("SELECT COUNT(*) FROM pending_orders WHERE order_type='verify'").fetchone()[0]
    c.close()
    assert n_verify == 2, f"每笔 BUY 应各挂一张 verify 单，得 {n_verify}"
    assert probe["ok"] is True, (
        f"verify 单的 INSERT 把写事务重新打开了 ⇒ 第 2 单仍撞锁：{probe['err']}")


def test_execute_success_counted(aom, monkeypatch):
    """⚠ 反向夹逼：真成功时必须计 1（⛔ 别修成"永远 0"）。"""
    m, db = aom
    from src.simulation.paper_broker import PaperBroker
    monkeypatch.setattr(PaperBroker, "place_order",
                        staticmethod(lambda **k: {"success": True}))
    monkeypatch.setattr(m, "_place_verify_after_fill", lambda *a, **k: None)
    monkeypatch.setattr(m, "_record_trade_memory", staticmethod(lambda *a, **k: None))
    r = m.process_pending(_Quotes())
    assert r["filled"] == 1, f"真成交没被计数：{r}"
    assert _status(db) == "filled", "成功后订单状态应为 filled"


def test_circuit_block_not_counted(aom, monkeypatch):
    """⚠ 另一条 return-False 路径（涨跌停跳过）同样不许计数。"""
    m, db = aom
    monkeypatch.setattr(m, "_circuit_ok", staticmethod(lambda *a, **k: False))
    assert m.process_pending(_Quotes())["filled"] == 0
    assert _status(db) == "pending"
