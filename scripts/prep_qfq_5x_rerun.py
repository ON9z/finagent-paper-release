# -*- coding: utf-8 -*-
"""`W29` / `A130` 的**非生产准备件**：把「重跑 5xx 段前复权回补」变成一条可跑命令。

⚠ 本件**默认只读**（dry-run）：它量缺口、打印将执行的命令与成本、打印回滚与验收，
  ⛔ 不碰库。真正写入只在显式 `--execute` 时发生 —— ⭐ 因为**写生产库归人点名**
  （`A130` 逐字：「⚠ 它是【写生产库】⇒ 我这条硬规矩不许自己动 ⇒ 归你点名」）。
⚠ 本件**不新建 writer**：它 `import backfill_qfq_daily` 并调用**同一个** `backfill()`
  （`A130`④ 逐字：「⛔ 不需要新 writer … 真动作 = 对 5xx 段重跑现成的回补」）。

## 为什么需要它（⛔ 不是「更整齐」）

1. `--codes` 要吃 **998 个**代码（5x 段实测 998 只）⇒ 拼进命令行约 **7,000 字符**，
   ⚠ 超过 Windows CMD 的 **8,191** 上限 ⇒ 直接拼有真实失败风险，且失败形态是
   「命令被截断 ⇒ 少补一段」而**退出码仍可能是 0**（静默的半修复）。
   ⇒ 由本件在**进程内**把表递给 `backfill()`，绕开命令行长度。
2. 把**验收判据**与**回滚**与动作放在同一处，避免下一个人凭印象做事。

## 验收判据（⚠ 两条，缺一不可 —— 第二条是为第一条的漏洞补的）

- ① 5xx：`MAX(date)` 在 `stock_daily_qfq` 与 `stock_daily` **应相等**。
- ② 5xx：`COUNT(DISTINCT code)` 应回到 **≈998**（同 `stock_daily` 的量级）。
  ⚠ **为什么必须有 ②**：实测 `1xx` 段的 `MAX(date)` **今天就已经相等**，
  而它同时缺 ~200 只代码（`COUNT(DISTINCT)` 749 vs 949）⇒
  ⛔ **只用 ① 的判据对 1xx 恒绿**，看不见代码级缺口（= 可被空满足的判据）。
  ⚠ 而 1xx **本条不修**：`A130`④ 实测 baostock 对 `16x` 返回 **0 行** ⇒ 源侧就没有，
  ⛔ 重跑也不会变（⛔ 别把「源没有」读成「还没轮到」）。

## 回滚（⚠ 精确，因为【改动前的状态是已知的】）

实测：`stock_daily_qfq` 在 `date >= '2026-09-29'` 上 5x 段**现有 0 行**
⇒ 回滚 = 删掉这两个日期上 5x 段的行，即精确回到改动前：

    DELETE FROM stock_daily_qfq WHERE date IN ('2026-09-29','2026-09-30') AND code LIKE '5%';

⚠ 且 `backfill_qfq_daily.write_chunk_retry` 用 `INSERT OR IGNORE` ⇒ **幂等**，
  重跑不产生重复行，因此「重跑到一半失败再重跑」是安全的。

用法：
    python -X utf8 scripts/prep_qfq_5x_rerun.py              # 只读 dry-run（默认）
    python -X utf8 scripts/prep_qfq_5x_rerun.py --days 60    # 改窗口
    python -X utf8 scripts/prep_qfq_5x_rerun.py --execute    # ⚠ 真写生产库（需人点名）
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def _ro() -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=30)
    con.execute("PRAGMA query_only=1")
    return con


def measure() -> dict:
    """只读量缺口。⛔ 不写。"""
    con = _ro()
    c = con.cursor()
    out = {}
    out["codes_5x"] = [r[0] for r in c.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE close>0 AND code LIKE '5%' ORDER BY code")]
    c.execute("SELECT (SELECT MAX(date) FROM stock_daily_qfq WHERE code LIKE '5%'),"
              "       (SELECT MAX(date) FROM stock_daily     WHERE code LIKE '5%'),"
              "       (SELECT COUNT(DISTINCT code) FROM stock_daily_qfq WHERE code LIKE '5%'),"
              "       (SELECT COUNT(DISTINCT code) FROM stock_daily     WHERE code LIKE '5%')")
    out["q5_max"], out["sd5_max"], out["q5_codes"], out["sd5_codes"] = c.fetchone()
    c.execute("SELECT date,"
              "  (SELECT COUNT(*) FROM stock_daily     WHERE code LIKE '5%' AND date=d0.date),"
              "  (SELECT COUNT(*) FROM stock_daily_qfq WHERE code LIKE '5%' AND date=d0.date)"
              " FROM (SELECT DISTINCT date FROM stock_daily WHERE code LIKE '5%'"
              "       ORDER BY date DESC LIMIT 6) d0 ORDER BY date DESC")
    out["per_day"] = c.fetchall()
    c.execute("SELECT COUNT(*) FROM stock_daily_qfq WHERE date>='2026-09-29' AND code LIKE '5%'")
    out["rows_after_0929"] = c.fetchone()[0]
    con.close()
    return out


def main() -> int:
    p = argparse.ArgumentParser(description="W29/A130 5xx 段回补：dry-run（默认）/ execute")
    p.add_argument("--days", type=int, default=30, help="回补窗口天数（默认 30，覆盖 09-29）")
    p.add_argument("--execute", action="store_true", help="⚠ 真写生产库（需人点名）")
    a = p.parse_args()

    print("=" * 78)
    print("W29/A130 —— 5xx 段前复权回补 · %s" % ("⚠ EXECUTE（会写生产库）" if a.execute else "DRY-RUN（只读）"))
    print("=" * 78)
    print("⚠ 量的是：", DB)
    t0 = time.time()
    m = measure()
    print("（只读耗时 %.1fs）\n" % (time.time() - t0))

    print("=== ① 验收判据（修好的样子 = 两值相等）===")
    print("  5xx MAX(date): qfq=%s  stock_daily=%s  %s"
          % (m["q5_max"], m["sd5_max"], "✅" if m["q5_max"] == m["sd5_max"] else "⛔ 缺"))
    print("=== ② 加固：COUNT(DISTINCT code) 应回到 ≈%d ===" % m["sd5_codes"])
    print("  5xx COUNT(DISTINCT): qfq=%d  stock_daily=%d  %s"
          % (m["q5_codes"], m["sd5_codes"],
             "✅" if m["q5_codes"] >= m["sd5_codes"] * 0.99 else "⛔ 缺"))

    print("\n=== ③ 逐日（近 6 个交易日）===")
    for d, n_sd, n_q in m["per_day"]:
        print("  %s   sd=%5d  qfq=%5d  %s" % (d, n_sd, n_q,
              "✅" if n_q >= n_sd else "⛔ 缺 %d" % (n_sd - n_q)))

    print("\n=== ④ 将执行的动作 ===")
    print("  目标代码数 = %d（`stock_daily` 里 `code LIKE '5%%'` 且 close>0）" % len(m["codes_5x"]))
    print("  窗口 = 近 %d 天" % a.days)
    print("  ⚠ 经 `backfill_qfq_daily.backfill()` 直调（⛔ 不拼命令行：998 个代码 ≈7000 字符"
          " > CMD 8191 上限）")
    print("  ⚠ 估时 ≈ %d × ~1.2s ≈ **%.0f 分钟**（1.2s = 该脚本 docstring 自报的单次调用耗时）"
          % (len(m["codes_5x"]), len(m["codes_5x"]) * 1.2 / 60))
    print("  幂等 = ✅（`INSERT OR IGNORE`）⇒ 中断可续跑")

    print("\n=== ⑤ 回滚（改动前状态已知：这 2 个日期上 5x 段现有 %d 行）==="
          % m["rows_after_0929"])
    print("  DELETE FROM stock_daily_qfq WHERE date IN ('2026-09-29','2026-09-30')"
          " AND code LIKE '5%';")

    if not a.execute:
        print("\n⛔ DRY-RUN 结束：**未写任何库**。要真跑 ⇒ 由**人**点名后加 `--execute`。")
        return 0

    print("\n" + "!" * 78)
    print("⚠ 正在真写生产库（--execute）……")
    print("!" * 78)
    import backfill_qfq_daily as B
    r = B.backfill(m["codes_5x"], a.days, limit=len(m["codes_5x"]))
    print("\n回补返回：ok=%s rows=%s skipped=%s no_data=%s failed=%s"
          % (r["ok"], r["rows"], r["skipped"], len(r["no_data"]), len(r["failed"])))
    m2 = measure()
    print("\n复量 ①：qfq=%s vs sd=%s  %s"
          % (m2["q5_max"], m2["sd5_max"], "✅" if m2["q5_max"] == m2["sd5_max"] else "⛔"))
    print("复量 ②：qfq=%d vs sd=%d  %s"
          % (m2["q5_codes"], m2["sd5_codes"],
             "✅" if m2["q5_codes"] >= m2["sd5_codes"] * 0.99 else "⛔"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
