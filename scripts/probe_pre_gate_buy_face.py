# -*- coding: utf-8 -*-
"""探针（只读 mode=ro）：`pre_gate_signals` 的 **BUY / SELL 两面**逐日与分源。

⭐ 出身：2026-10-02 轮 105，为解账本 `58` 的 ⑨ 未核（「anomaly 自 2026-09-04 起不再产 BUY」的因）。
   先前住在 `logs/tmp/_r105_buy_stop_cause.py` —— ⚠ 而 `logs/tmp/` 被 gitignore
   ⇒ 账本里那条「复跑命令」会**只对我一个人有效**（旧教训：ignored 的文件可以**落盘成功后**消失）。

⭐ 它一次回答三件事（⚠ 每件都是【可复跑】的，数字一律现算）：
   ① 各 strategy × signal_type 的**首末日期 + 行数** ⇒ 一眼看出「谁停了、停的是哪一支」
   ② 本行（`58`）**自己给的派生命令** ⇒ anomaly BUY 是否仍 (667, 1)
   ③ **正对照**：`news_event` 不在 `DEAD_BUY_SOURCES` 里 ⇒ 它的 BUY 应当**仍在产**
      （⛔ 用来排除「这张表本身坏了」这条误读）

⚠ 结论口径（2026-10-02 实测）：BUY 那一支**停的是【观测面】，⛔ 不是【生产者】** ——
   生死簿（`src/agent/factor_graveyard.py::block_dead_buys`，在 `_execute_trading_cycle`
   的 `:1298`）先于落盘（同函数 `:1564`）执行 ⇒ 被挡的 BUY **不进这张表**，
   而运行期日志 `web_server.stdout.2026-09-2*.log` 里它**照样出现**（`dead BUY(anomaly)`）。

⚠ 本探针**只读**：`mode=ro` + `uri=True`。⛔ 不写库 · ⛔ 不 import src/。
"""
from __future__ import annotations

import sqlite3
import sys

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def q(sql, args=()):
    con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
    try:
        return con.execute(sql, args).fetchall()
    finally:
        con.close()


def main() -> int:
    print("== ① 各 strategy × signal_type 的首末日期与行数 ==")
    rows = q("SELECT strategy_name, signal_type, COUNT(*), MIN(date), MAX(date) "
             "FROM pre_gate_signals GROUP BY 1,2 ORDER BY 3 DESC")
    assert rows, "⚠ 查询返回 0 行 ⇒ 分母为空 ⇒ 拒绝静默通过"
    for r in rows:
        print("   %-16s %-5s n=%-6d %s .. %s" % (r[0], r[1], r[2], r[3], r[4]))
    print("   合计 = %d 行" % sum(r[2] for r in rows))

    print()
    print("== ② anomaly / momentum 的 BUY 逐日（09-01 .. 09-10）==")
    for strat in ("anomaly", "momentum"):
        print("   [%s]" % strat)
        rs = q("SELECT date, COUNT(*) FROM pre_gate_signals "
               "WHERE strategy_name=? AND signal_type='BUY' AND date>='2026-09-01' "
               "AND date<='2026-09-10' GROUP BY 1 ORDER BY 1", (strat,))
        for d, n in rs:
            print("      %s  %d" % (d, n))
        if not rs:
            print("      (无)")
        last = q("SELECT MAX(date) FROM pre_gate_signals WHERE strategy_name=? "
                 "AND signal_type='BUY'", (strat,))
        sell = q("SELECT MIN(date), MAX(date), COUNT(*) FROM pre_gate_signals "
                 "WHERE strategy_name=? AND signal_type='SELL'", (strat,))
        print("      ⇒ BUY 最末一日 = %s | SELL = %s .. %s (n=%d)"
              % (last[0][0], sell[0][0], sell[0][1], sell[0][2]))

    print()
    print("== ③ 账本 58 自己给的派生命令（⛔ 非自编尺子）==")
    r = q("SELECT COUNT(*), COUNT(DISTINCT confidence) FROM pre_gate_signals "
          "WHERE strategy_name='anomaly' AND signal_type='BUY'")
    print("   anomaly BUY = (n=%s, distinct_conf=%s)  ⇒ 账本标题写 667 / 1" % (r[0][0], r[0][1]))

    print()
    print("== ④ BUY 全表最末一日（所有 strategy；⛔ 不是死的 ⇔ 有非名单源仍在产）==")
    r = q("SELECT strategy_name, MAX(date) FROM pre_gate_signals WHERE signal_type='BUY' "
          "GROUP BY 1 ORDER BY 2 DESC")
    for x in r:
        print("   %-16s %s" % (x[0], x[1]))

    # ── 下界断言（⚠ 否则分母塌了也全绿）────────────────────────────────────
    assert len(rows) >= 5, "⚠ 分源结果只有 %d 组 ⇒ 表或库路径可疑 ⇒ 拒绝静默通过" % len(rows)
    assert any(r[0] == "anomaly" and r[1] == "BUY" for r in rows), (
        "⚠ 连 anomaly BUY 这一组都没有 ⇒ 分母塌了 ⇒ ⛔ 别把这份输出当证据")
    return 0


if __name__ == "__main__":
    sys.exit(main())
