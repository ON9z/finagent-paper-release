"""手动运维脚本: 清理 pending 测试订单。⚠ 禁止接入调度(.bat/计划任务), 手动运行。

⚠⚠ **2026-09-26 加固（账本 `#65`）—— 原版是【脚枪】**
原版逐字是 `DELETE FROM pending_orders WHERE status='pending'`，三处叠加：
  ① `WHERE` **无账户判别**（`docs/capability-map.md` §D3：该表放的是**真账户**的挂单）
  ② **默认直接执行**（无 dry-run、无确认）
  ③ 只 `print` 一个**总行数**（无账户维度 ⇒ 事后**无法归因**是谁的单被删）
而它唯一的自律闸 `FINAGENT_SCHEDULED=1` **只挡「被调度触发」这一个入口**，⛔ 挡不住人工直跑
（`AUDIT_BRIEF.md` §8 D9③ 称之为**单向守卫**：挡得住它见过的那一脚，对另一半失明）。

⇒ 本版三条，**危险动作必须同时满足两个显式条件才可能发生**：
  ① **默认 dry-run**（⛔ 不删）—— 只有显式 `--apply` 才真删
  ② `--portfolio` **必填**（⛔ 不许全库无判别地删）
  ③ 输出**按账户分行**，且执行后回显**每个账户删了几行**（可归因）
⚠ 原有的 `FINAGENT_SCHEDULED` 闸**保留**（它挡的是另一件事，⛔ 不要因为它不够而删掉它）。

用法:
    python clean_test_orders.py --portfolio main_paper            # 预览（默认，⛔ 不删）
    python clean_test_orders.py --portfolio main_paper --apply    # 真删（需两次显式）
"""
import argparse
import os
import sqlite3
import sys

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main() -> int:
    if os.environ.get("FINAGENT_SCHEDULED") == "1":
        raise SystemExit("⚠ 手动运维脚本, 禁止接入调度运行 (FINAGENT_SCHEDULED=1)")

    ap = argparse.ArgumentParser(description="清理指定账户的 pending 订单（默认只预览）")
    ap.add_argument("--portfolio", required=True,
                    help="要清理的账户名（必填 —— ⛔ 本脚本不再支持「无判别地删全库」）")
    ap.add_argument("--apply", action="store_true",
                    help="真的执行删除。⛔ 不加这个就只有预览，一行都不会删。")
    a = ap.parse_args()

    c = sqlite3.connect(DB)
    try:
        # ⭐ 先无条件按账户分组报数（这一步是只读的，⛔ 不依赖 --apply）
        rows = c.execute(
            "SELECT portfolio, COUNT(*) FROM pending_orders "
            "WHERE status='pending' GROUP BY portfolio ORDER BY portfolio"
        ).fetchall()
        print("当前 pending 挂单（按账户）：")
        if not rows:
            print("   （⛔ 0 行 —— 全表没有任何 pending 挂单）")
        for pf, n in rows:
            mark = "  ← 本次目标" if pf == a.portfolio else ""
            print("   %-16s %d%s" % (pf, n, mark))
        names = [pf for pf, _ in rows]
        if a.portfolio not in names:
            print("⚠ 目标账户 %r 当前没有 pending 挂单（⛔ 不是错误，只是无对象）" % a.portfolio)

        if not a.apply:
            print("\n[dry-run] ⛔ **未删任何行。** 确认上面是你要清的范围后，"
                  "加 `--apply` 再跑一次。")
            return 0

        # ⭐ 危险的这一行：必须【带账户判别】，⛔ 不再是裸 WHERE status='pending'
        n = c.execute(
            "DELETE FROM pending_orders WHERE status='pending' AND portfolio=?",
            (a.portfolio,),
        ).rowcount
        c.commit()
        print("\n已删除 %r 的 pending 挂单: **%d** 行" % (a.portfolio, n))
        after = c.execute(
            "SELECT portfolio, COUNT(*) FROM pending_orders "
            "WHERE status='pending' GROUP BY portfolio ORDER BY portfolio"
        ).fetchall()
        print("删除后剩余 pending（按账户）：%s" % (after if after else "（0 行）"))
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
