"""T11 验收：`settle()` 的 T+1 滚动必须看日期（2026-09-24 用户拍板）。

## 缺陷本体（读码实测）
`execution_ledger.py` 的 `settle()` 原先是一句**无条件**的
`UPDATE exec_positions SET available_qty=qty WHERE account_id=?`
—— 无日期判、无「是不是今天买的」判 ⇒ ⭐ **同日 `buy()` + `settle(同日)` ⇒ `available_qty=qty`
⇒ 当日即可 `sell()`**，⛔ 直接违反模块头 `:18` 自己声明的硬断言
「**T+1: 当日买入当日不可卖(`available_qty`)**」。
⚠ 可达路径：`live_track.py:74/158` 是 **CLI**（`_settle(args.date)`），不是只能盘后跑。

## 双向判据（⚠ 两半都要）
① **同日**：`buy` → `settle(同一天)` ⇒ `available_qty` **仍 0**、`sell` 被 T+1 拒（**修前会通过**）；
② **次日**：`buy` → `settle(次日)` ⇒ `available_qty == qty`、`sell` 成功
   （⚠ 防「把 T+1 做成永远不可卖」的过度修复）。
⚠ 只碰临时库；`apply_dividends` 打桩（它会走 corporate_action 拉数据，可能发网络）。
"""
from __future__ import annotations

import sqlite3

from src.simulation import execution_ledger as el

DAY1 = "2026-09-24 10:00:00"
DAY2 = "2026-09-25 10:00:00"


def _ledger(tmp_path, monkeypatch):
    db = tmp_path / "exec.db"
    monkeypatch.setattr(el, "DB", str(db))
    lg = el.ExecutionLedger()
    lg.apply_dividends = lambda asof: []       # ⚠ 打桩：真实现会拉 tushare
    lg.redeem_repos = lambda asof: []
    return lg, str(db)


def _avail(db, symbol="600519"):
    c = sqlite3.connect(str(db))
    try:
        r = c.execute("SELECT qty, available_qty FROM exec_positions WHERE symbol=?",
                      (symbol,)).fetchone()
        return r
    finally:
        c.close()


def test_same_day_settle_does_not_unlock(tmp_path, monkeypatch):
    """⭐ 主判据：同日 settle **不许**解锁（修前这里会解锁 ⇒ 测试在旧代码上必红）。"""
    lg, db = _ledger(tmp_path, monkeypatch)
    assert lg.buy("600519", 100, 100.0, DAY1, check_limit=False).get("ok")
    lg.settle("2026-09-24")
    qty, avail = _avail(db)
    assert qty == 100
    assert avail == 0, f"同日 settle 竟然解锁了可卖（avail={avail}）⇒ T+1 被绕过"
    r = lg.sell("600519", 100, 101.0, DAY1, check_limit=False)
    assert r.get("ok") is False and "T+1" in r.get("reason", ""), f"当日竟然卖出了：{r}"


def test_next_day_settle_unlocks(tmp_path, monkeypatch):
    """⚠ 反向夹逼：次日 settle **必须**解锁，且能卖出（防过度修复）。"""
    lg, db = _ledger(tmp_path, monkeypatch)
    assert lg.buy("600519", 100, 100.0, DAY1, check_limit=False).get("ok")
    lg.settle("2026-09-25")
    qty, avail = _avail(db)
    assert qty == 100 and avail == 100, f"次日没解锁（qty={qty}, avail={avail}）"
    r = lg.sell("600519", 100, 101.0, DAY2, check_limit=False)
    assert r.get("ok") is True, f"次日仍卖不出：{r}"


def test_settle_rolls_untouched_symbols(tmp_path, monkeypatch):
    """⚠ 类别守护：**没在当天买的**持仓照常滚（别把修复做成"一律不滚"）。"""
    lg, db = _ledger(tmp_path, monkeypatch)
    assert lg.buy("600519", 100, 100.0, DAY1, check_limit=False).get("ok")
    # 先把它滚成可卖（模拟"昨天买的"）
    lg.settle("2026-09-25")
    assert _avail(db)[1] == 100
    # 次日再买同一只 ⇒ 再 settle(次日) 时它【当天买过】⇒ 不该被滚回 qty？
    # ⚠ 注意语义：同一 symbol 当天买过 ⇒ NOT IN 子查询命中 ⇒ 跳过滚动。
    #   而它上一轮已是 100，所以这里断言的是「没被改成别的值」。
    lg.settle("2026-09-25")
    assert _avail(db)[1] == 100


# ══════════════════════════════════════════════════════════════════════════════
# T11 二次修复（2026-09-25 用户裁决 = **逐笔**）—— 上面那批测的是「同日不许解锁」，
# 本批测的是另一半：**按 symbol 整体跳过 ⇒ 旧的那笔永远解不了锁**。
# ⭐ 为什么以前没暴露：只要某天**不买**，次日 settle 就会把它整只滚回来（自愈一次）⇒
#    唯一的暴露路径是**连续两天买同一只票**，而那正是日常加仓形态。
# ══════════════════════════════════════════════════════════════════════════════

def test_user_acceptance_matrix(tmp_path, monkeypatch):
    """⭐ 用户验收：Day1 买 → `settle(Day1)` 可卖 0；再买 → `settle(Day1)` **仍 0**；Day2 `settle` 全解锁。

    ⚠⚠ **用户的验收原文是「Day1 买 100，再买 50，Day2 可卖 150」，而那与用户 #1 的裁决【直接冲突**：
    #1 要求「买非 100 整数倍 ⇒ 抛 `LedgerValidationError`」⇒ 这里的 `buy(50)` **必须抛错**
    （实测：本测试第一版照抄 50，就是被这条拒的）。⚠ 两条裁决都是用户本人给的，
    ⇒ 我按 **#1 优先**（它是**契约**，#2 只是**验收举例**），把加仓量换成**整手 100**，
    **逐笔语义一字不改**（锁/不锁只与"当日买入总量"有关，与是不是整手无关）。
    ⚠ 已把该冲突报给用户，**待其定夺**（若他认为验收里的 50 是硬要求，则 #1 的手数检查要放宽）。
    """
    lg, db = _ledger(tmp_path, monkeypatch)
    assert lg.buy("600519", 100, 10.0, "2026-09-24 10:00:00", check_limit=False).get("ok")
    lg.settle("2026-09-24")
    assert _avail(db) == (100, 0), f"① 同日 settle 应仍是 0，得 {_avail(db)}"

    assert lg.buy("600519", 100, 10.0, "2026-09-24 14:00:00", check_limit=False).get("ok")
    lg.settle("2026-09-24")
    assert _avail(db) == (200, 0), f"② 同日再买再 settle 仍应是 0（同日幂等），得 {_avail(db)}"

    lg.settle("2026-09-25")
    assert _avail(db) == (200, 200), f"③ 次日 settle 应全解锁，得 {_avail(db)}"


def test_two_consecutive_buy_days_unlock_first_lot(tmp_path, monkeypatch):
    """⭐⭐ 本项的主判据（**在旧代码上必红**）：连续两天买同一只 ⇒ 第一天那笔次日必须可卖。

    旧实现按 symbol 跳过 ⇒ 第二天 settle 时整个 symbol 被跳过 ⇒ 第一天的 100 也被锁住 ⇒ avail=0。
    """
    lg, db = _ledger(tmp_path, monkeypatch)
    assert lg.buy("600519", 100, 10.0, "2026-09-24 10:00:00", check_limit=False).get("ok")
    lg.settle("2026-09-24")
    assert lg.buy("600519", 100, 10.0, "2026-09-25 10:00:00", check_limit=False).get("ok")

    lg.settle("2026-09-25")
    qty, avail = _avail(db)
    assert (qty, avail) == (200, 100), (
        f"第二天的 settle 把第一天那笔也锁住了（qty={qty}, avail={avail}）"
        " ⇒ 逐笔语义没生效，仍按 symbol 整体跳过")
    # ⭐ 且必须真的能卖掉那 100（不只看数字）
    assert lg.sell("600519", 100, 11.0, "2026-09-26 10:00:00", check_limit=False).get("ok")


def test_daily_accumulation_never_fully_locks(tmp_path, monkeypatch):
    """⚠ 旧实现的**最坏形态**：每天加仓 ⇒ avail 永远停在 0 ⇒ 「持仓 300 股一股都卖不掉」。
    ⚠ 而它每天都跑完、不抛异常 —— 「单向守卫看起来每秒钟都在工作」。
    """
    lg, db = _ledger(tmp_path, monkeypatch)
    for d in ("2026-09-24", "2026-09-25", "2026-09-26"):
        assert lg.buy("600519", 100, 10.0, f"{d} 10:00:00", check_limit=False).get("ok")
        lg.settle(d)
    qty, avail = _avail(db)
    assert qty == 300, qty
    assert avail == 200, f"连续三天加仓后应可卖 200（只锁最后一天那笔），得 {avail}"
    assert lg.sell("600519", 200, 11.0, "2026-09-27 10:00:00", check_limit=False).get("ok"), \
        "竟然卖不出 ⇒ 持仓被永久锁死"


def test_only_todays_lot_is_locked(tmp_path, monkeypatch):
    """⚠ **反向夹逼**：不许过度解锁 —— 只锁**今天**那笔，不是「全解锁」也不是「全锁」。

    持仓 100（已解禁）+ 今天买 100 ⇒ settle(今天) 后必须是 **100**（⛔ 不是 200，也⛔ 不是 0）。
    """
    lg, db = _ledger(tmp_path, monkeypatch)
    assert lg.buy("600519", 100, 10.0, "2026-09-24 10:00:00", check_limit=False).get("ok")
    lg.settle("2026-09-25")
    assert _avail(db)[1] == 100
    assert lg.buy("600519", 100, 10.0, "2026-09-26 10:00:00", check_limit=False).get("ok")
    lg.settle("2026-09-26")
    qty, avail = _avail(db)
    assert (qty, avail) == (200, 100), (
        f"应恰好锁住今天买的 100（qty=200 ⇒ avail=100），得 avail={avail}"
        + ("（过度解锁：今天买的也能卖了 ⇒ 违反 T+1）" if avail > 100 else "（过度锁死）"))


def test_settle_same_day_twice_is_idempotent(tmp_path, monkeypatch):
    """⚠ 用户裁决里的「同日幂等」：重复调用不得把 avail 越滚越大。"""
    lg, db = _ledger(tmp_path, monkeypatch)
    assert lg.buy("600519", 100, 10.0, "2026-09-24 10:00:00", check_limit=False).get("ok")
    for _ in range(3):
        lg.settle("2026-09-24")
    assert _avail(db) == (100, 0), f"同日 settle 三次后竟解锁：{_avail(db)}"


def test_ipo_shares_stay_sellable_after_settle(tmp_path, monkeypatch):
    """⚠⚠ 准则 15 守护：`settle` 改成「按流水现算」后，⛔ **不能把 `IPO_WIN` 的入账抹掉**。

    中签股上市首日**即可卖**（见 `record_ipo_win` docstring）⇒ 它给的是 `available`，不是被锁的 lot。
    ⚠ 旧代码靠"整段跳过"**碰巧**保住了它；新代码靠 `action='BUY'` 过滤保住它 —— 两种机制都要验。
    """
    lg, db = _ledger(tmp_path, monkeypatch)
    assert lg.record_ipo_win("600001", 500, 10.0, "2026-09-24 09:00:00").get("ok")
    lg.settle("2026-09-24")
    assert _avail(db, "600001") == (500, 500), (
        f"中签股被 settle 锁住了（应可卖）：{_avail(db, '600001')}")
    # ⚠ 叠加场景：同日既中签又买入 ⇒ 中签的 500 仍可卖，今天买的 100 锁住
    assert lg.buy("600001", 100, 20.0, "2026-09-24 10:00:00", check_limit=False).get("ok")
    lg.settle("2026-09-24")
    assert _avail(db, "600001") == (600, 500), _avail(db, "600001")


def test_rejected_buy_does_not_lock(tmp_path, monkeypatch):
    """⚠ 准则 15 另一侧：**废单**（`status='REJECTED'`）从未成交 ⇒ ⛔ 不许拿它锁股数。

    ⚠ 用直插 `exec_orders` 喂靶（`buy()` 自己只写 FILLED）—— 这正是**已知坏输入**的形状。
    """
    lg, db = _ledger(tmp_path, monkeypatch)
    assert lg.buy("600519", 100, 10.0, "2026-09-24 10:00:00", check_limit=False).get("ok")
    c = sqlite3.connect(str(db))
    c.execute("INSERT INTO exec_orders(account_id, ts, action, symbol, qty, price, fee,"
              " cash_delta, frozen_delta, status, note)"
              " SELECT id,'2026-09-25 10:00:00','BUY','600519',100,10.0,0,0,0,"
              " 'REJECTED','废单' FROM exec_account")
    c.commit()
    c.close()
    lg.settle("2026-09-25")
    assert _avail(db) == (100, 100), (
        f"一张废单把可卖锁掉了（应仍 100）：{_avail(db)}")


def test_sell_then_settle_never_negative(tmp_path, monkeypatch):
    """⚠ 同日「买 + 卖 + 再买」交错：卖把 `qty` 压低、买把当日量抬高，两个反向力 ⇒ 可卖必须归 0。

    ⚠ 这里量的是 `MAX(0, qty − 当日买入量)` 那条边界 **附近** 的行为；`MAX` 是**防御性**的
    （正常路径下 `卖 ≤ 可卖` 保证不会真的出负数），本测试**不声称**已构造出负输入。
    """
    lg, db = _ledger(tmp_path, monkeypatch)
    assert lg.buy("600519", 100, 10.0, "2026-09-24 10:00:00", check_limit=False).get("ok")
    lg.settle("2026-09-25")                                   # 解禁 100
    assert lg.buy("600519", 100, 10.0, "2026-09-25 14:00:00", check_limit=False).get("ok")
    assert _avail(db) == (200, 100)                           # 今天买的 100 尚未解锁
    assert lg.sell("600519", 100, 11.0, "2026-09-25 14:30:00", check_limit=False).get("ok")
    lg.settle("2026-09-25")
    qty, avail = _avail(db)
    assert (qty, avail) == (100, 0), (
        f"今天买 100、卖 100 ⇒ 剩的 100 全来自今天 ⇒ 可卖必须 0（不得为负/不得解锁）：{_avail(db)}")
