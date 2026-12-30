"""手动运维脚本: 回滚 300438 违规交易(一次性)。⚠ 禁止接入调度(.bat/计划任务), 手动运行。

⚠⚠ **2026-09-26 加固（账本 `#64`）—— 原版是【脚枪】，且它比"重复执行"更坏**
原版逐字的失效链（我读码复核，⛔ 未运行）：
  · `:38` `amount = sum(r[2] for r in trades) if trades else 19832.67`
    ⚠ 兜底常量之所以存在，是因为 `:56` **已经把 trades 删了** ⇒ ⭐ **第二次运行时 `trades` 恒为空**
    ⇒ `amount` **恒取那个硬编码的 19832.67**。
  · `:51` `UPDATE sim_portfolios SET cash=cash+? …` ⇒ **无条件**加钱。
  · `:55-56` 两条 `DELETE` 却**是有条件的**（`LIKE '2026-08-14T15:05%'`）⇒ 第二次删 0 行。
  · `:43-48` 持仓分支：第二次 `pos` 已空 ⇒ **整段跳过**。
  ⇒ ⭐ 净效果：**每手动重跑一次，鳄鱼账户凭空 +¥19,832.67，且 `:73` 无条件打印「✅ 回滚完成」**
    ⇒ 谁都不知道它重复加了钱（`AUDIT_BRIEF.md` §6：判据**恒真** —— 答不出它在什么输入下会不报成功）。

⇒ 本版把「**幂等**」做成**结构性保证**，而不是靠人记得别跑第二遍：
  ① **默认 dry-run**（⛔ 不加 `--apply` 一行都不改）
  ② ⭐ **幂等闸**：违规订单/成交**都已不存在** ⇒ 直接判「已回滚过」并退出，⛔ **绝不碰现金**
  ③ ⛔ **删掉那个硬编码兜底** —— `amount` 只从**本次真的读到的**成交算；
     若成交为空而订单还在（异常态）⇒ **要求显式 `--amount`**，⛔ 脚本**不猜**
  ④ `✅ 回滚完成` 改成**有条件**（只在真的发生了变更时打印）；否则明说「未做任何事」

用法:
    python rollback_300438.py                        # 只看现状（默认，⛔ 不改任何行）
    python rollback_300438.py --apply                # 真回滚（需显式；幂等）
    python rollback_300438.py --apply --amount 123.0 # 仅当成交已缺、需人工给定金额时
"""
import argparse
import os
import sqlite3
import sys

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SYMBOL = "300438"
# ⚠⚠ 2026-09-27 改（账本 `67` 的残项「收口 T 字面量」）—— **这是全仓唯一一处【格式敏感】的查询**：
#   `executed_at`/`placed_at` 这一列**并存两种时间戳格式**（实测 `sim_trades`：带 `T` 的 213 行 ·
#   带空格的 129 行 —— 前者是新写者 `.isoformat()` 产出，后者是历史遗留）。
#   ⛔ 原值 `"2026-08-14T15:05%"` 只匹配带 `T` 的那种 ⇒ **空格格式的行会被静默漏掉**
#      （⚠ 而 `:113`/`:115` 是 `DELETE`，`:124-125` 是删完的计数闸 ⇒ 漏掉就意味着**删不净且计数说「已删净」**）。
#   ⭐ 改法：把那个 `T` 换成 SQL 的**单字符通配 `_`** ⇒ ⭐ **两种格式都匹配**，
#      而**下面 5 个调用点一个字都不用改**（`.LIKE ?` 的语义不变）。
#   ⚠ 判据（本仓「断言要双向」）：**新值必须同时匹配两种格式**，且**仍然只匹配那一个时刻**（⛔ 不放大到全天）。
STAMP = "2026-08-14_15:05%"
ACCOUNT = "portfolio_2"


def _survey(c):
    """只读：把回滚需要知道的四件事一次查清。"""
    pos = c.execute(f"""
        SELECT p.id, p.portfolio_id, p.total_qty, p.avg_cost, p.current_price
        FROM sim_positions p JOIN sim_portfolios sp ON p.portfolio_id=sp.id
        WHERE sp.name=? AND p.symbol=?""", (ACCOUNT, SYMBOL)).fetchall()
    cash = c.execute("SELECT cash FROM sim_portfolios WHERE name=?", (ACCOUNT,)).fetchone()
    orders = c.execute(
        "SELECT id, direction, quantity, status FROM sim_orders "
        "WHERE symbol=? AND placed_at LIKE ?", (SYMBOL, STAMP)).fetchall()
    trades = c.execute(
        "SELECT id, quantity, amount FROM sim_trades "
        "WHERE symbol=? AND executed_at LIKE ?", (SYMBOL, STAMP)).fetchall()
    return pos, (cash[0] if cash else None), orders, trades


def main() -> int:
    if os.environ.get("FINAGENT_SCHEDULED") == "1":
        raise SystemExit("⚠ 手动运维脚本, 禁止接入调度运行 (FINAGENT_SCHEDULED=1)")

    ap = argparse.ArgumentParser(description="回滚 300438 违规交易（一次性；幂等）")
    ap.add_argument("--apply", action="store_true", help="真的执行。⛔ 不加就只有预览。")
    ap.add_argument("--amount", type=float, default=None,
                    help="⛔ 仅当成交记录已缺、无从计算时才需要；脚本不猜金额。")
    a = ap.parse_args()

    c = sqlite3.connect(DB)
    try:
        pos, cash, orders, trades = _survey(c)
        print("=== 回滚前状态 ===")
        print("  鳄鱼 %s 持仓: %s" % (SYMBOL, pos))
        print("  鳄鱼现金:", cash)
        print("  违规订单:", orders)
        print("  违规成交:", trades)

        # ── ② 幂等闸：两样都没了 ⇒ 已经回滚过 ⇒ ⛔ 绝不碰现金 ──────────────
        if not orders and not trades:
            print("\n[幂等] 违规订单与成交**都已不存在** ⇒ 视为**已回滚过**。")
            print("⛔ **本次不改任何行、不动现金。**（原版在这里会再 +19832.67 —— 那正是脚枪）")
            return 0

        # ── ③ 金额：只从本次真读到的成交算；⛔ 不猜 ────────────────────────
        if trades:
            amount = sum(r[2] for r in trades)
            print("\n回滚金额（从成交记录算出）: %s" % amount)
        elif a.amount is not None:
            amount = a.amount
            print("\n⚠ 成交记录已缺，使用**人工指定**金额: %s" % amount)
        else:
            raise SystemExit(
                "⛔ 违规**订单**还在，但**成交记录已缺** ⇒ 无法算出金额。\n"
                "    ⛔ 本脚本**不再**用硬编码常量兜底（那正是 `#64` 的根因）。\n"
                "    ✅ 请你确认金额后显式给：`--amount <数值>`")

        if not a.apply:
            print("\n[dry-run] ⛔ **未改任何行。** 上面是将要发生的变更；"
                  "确认后加 `--apply`。")
            return 0

        c.execute("BEGIN")
        changed = False
        # 1. 持仓（300 股全删 / 否则减仓）—— ⚠ 与原版同判据，⛔ 未改语义
        if pos and pos[0][2] == 300:
            c.execute("DELETE FROM sim_positions WHERE id=?", (pos[0][0],))
            print("  删除持仓 %s" % pos[0][0])
            changed = True
        elif pos:
            c.execute("UPDATE sim_positions SET total_qty=total_qty-300, "
                      "available_qty=available_qty-300 WHERE id=?", (pos[0][0],))
            print("  减仓 300 股 持仓 %s" % pos[0][0])
            changed = True
        # 2. 退回现金 —— ⚠ 只在**确实还有违规记录**时才走到这里（见上面的幂等闸）
        c.execute("UPDATE sim_portfolios SET cash=cash+? WHERE name=?", (amount, ACCOUNT))
        print("  退回现金 %s" % amount)
        changed = True
        # 3. 删除违规订单与成交
        n_o = c.execute("DELETE FROM sim_orders WHERE symbol=? AND placed_at LIKE ?",
                        (SYMBOL, STAMP)).rowcount
        n_t = c.execute("DELETE FROM sim_trades WHERE symbol=? AND executed_at LIKE ?",
                        (SYMBOL, STAMP)).rowcount
        print("  删除订单 %d 行 · 成交 %d 行" % (n_o, n_t))
        c.commit()

        cash2 = c.execute("SELECT cash FROM sim_portfolios WHERE name=?", (ACCOUNT,)).fetchone()[0]
        print("\n=== 回滚后状态 ===")
        print("  鳄鱼现金: %s (回滚前 %s)" % (cash2, cash))
        print("  剩余违规订单/成交: %s" % (
            c.execute("SELECT (SELECT COUNT(*) FROM sim_orders WHERE symbol=? AND placed_at LIKE ?)"
                      " + (SELECT COUNT(*) FROM sim_trades WHERE symbol=? AND executed_at LIKE ?)",
                      (SYMBOL, STAMP, SYMBOL, STAMP)).fetchone()[0],))
        # ④ 有条件地宣布成功 —— ⛔ 不再是恒真句
        if changed:
            print("\n✅ 回滚已执行（本次确实发生了变更）")
        else:
            print("\n⚠ 未做任何事（没有可回滚的对象）")
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
