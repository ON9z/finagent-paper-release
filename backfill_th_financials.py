# -*- coding: utf-8 -*-
"""同花顺 fuyao 财报三表【本体】回补（2026-09-24 建）—— 用户 2026-09-24 授权。

## 为什么存在
本项目此前只有 `fundamental_indicators`（**akshare 的 30 个指标**），⛔ **没有三表本体**。
而 fuyao 的这三个端点**一直可用**、**key 已在 `.env`**（`HITHINK_FINANCE_API_KEY`）
⇒ 属「本地确认缺 + 端点已文档化」的纯增量。⚠ 独有价值举例：**「应计」类因子**
（净利润 − 经营活动现金流）**只能在这里算**，`fundamental_indicators` 没有这一项。

## ⚠ 实测约束（2026-09-24，⛔ 不是照抄文档）
- `thscode` **单只**（不接受逗号，含交易所后缀 `000858.SZ`）· `limit ∈ [1,20]`
- 实测字段数：**balance 15 · income 21 · cashflow 14**（⚠ 文档示例只列 ~12 ⇒ 以实测为准）
- **实测速率 247 ms/次** ⇒ 3 表 × ~5000 只 ≈ 15,000 次 ≈ **62 分钟**
- **退市票会失败**（`code=1002 Unknown thscode`）—— ⚠ 实测 4/4 全是久退市名（邯郸钢铁等）
  ⇒ ⛔ **这不是缺陷**，是源不覆盖 ⇒ **记 failed 不中断**
- ⚠⚠ **每日额度【未量化】** ⇒ ⚠ **遇到额度类错误必须【停下来并写明】**，⛔ 不许静默重试烧配额

## ⚠ 设计（照抄同项目 `backfill_valuation_universe.py` 的成熟形状）
- **幂等**：`INSERT OR REPLACE`，主键 `(thscode, report_date_ms)`
- **可续跑**：`--resume` 跳过「该标的该表已有 ≥N 期」的
- **单股单次原子插入**（`executemany` 一次提交）⇒ 中断不留半截
- **失败原因必须打印**（⚠ 本项目 A51 的教训：写者自己知道原因却扔掉 ⇒ 下游只能看到"失败了"）
- ⛔ **绝不落 key**：key 由 `THFinanceClient` 自己从环境/`.env` 读（`:18` 自述「绝不落码/日志/git」）

用法:
    python backfill_th_financials.py --limit 20        # 试跑 20 只
    python backfill_th_financials.py --resume          # 全量续跑（⚠ ~62min，须分离启动）
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from datetime import datetime

sys.path.insert(0, "C:/Users/<USER>/finagent")
from src.data.sources.th_finance_client import THFinanceClient  # noqa: E402

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
PERIOD, LIMIT = "quarterly", 20          # 20 期 ≈ 5 年（⚠ 与 fundamental_indicators 的 2021-03~ 窗口对齐）

TABLES = {
    "balance_sheets":        "ths_balance_sheets",
    "income_statements":     "ths_income_statements",
    "cash_flow_statements":  "ths_cash_flow_statements",
}
# ⚠ 额度类错误的关键词（⚠ 命中即【停止】，⛔ 不静默重试）—— 见模块 docstring
QUOTA_MARKERS = ("quota", "limit exceeded", "rate", "429", "1003", "frequency")


def _ddl(cols: list[str]) -> str:
    body = ", ".join(f'"{c}"' for c in cols)
    return f'CREATE TABLE IF NOT EXISTS {{t}} ({{k}}, "thscode" TEXT, "ticker" TEXT,\n' \
           f'  "fiscal_year" INTEGER, "fiscal_period" TEXT, "report_date_ms" INTEGER,\n' \
           f'  "period_end_ms" INTEGER, "currency" TEXT, {body}, "fetched_at" TEXT,\n' \
           f'  PRIMARY KEY ("thscode", "report_date_ms"))'


# ⚠⚠ 键列（DDL 里显式声明的那批）—— 2026-09-24 修：**INSERT 必须带上它们**
KEY_COLS = ("thscode", "ticker", "fiscal_year", "fiscal_period",
            "report_date_ms", "period_end_ms", "currency")


def ensure(conn: sqlite3.Connection, sample_item: dict, table: str) -> list[str]:
    """建表（若缺）+ 补列，返回**全列清单**（键列在前）。

    ⚠⚠ **本函数原来只返回「额外列」，而 INSERT 直接用那个清单** ⇒
       **`thscode`/`report_date_ms` 等键列从不被写** ⇒ 实测写出 **5 万行、`thscode` 全 NULL**。
    ⚠ 而 **SQLite 的 `PRIMARY KEY` 允许 NULL**（除非 INTEGER PK / WITHOUT ROWID）
       ⇒ **插入不报错** ⇒ ⚠ **这个缺陷对"行数"是隐形的**（⚠ 我的冒烟测试就只查了行数）。
    ⇒ 现在返回**全列**，⛔ 调用方不许再自己拼。
    """
    extra = [k for k in sample_item if k not in KEY_COLS]
    conn.execute(_ddl(extra).format(t=table, k='"id" INTEGER'))
    # ⚠ 补列（源可能加字段）：PRAGMA 读现有列，缺的 ALTER 加
    have = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    for c in list(KEY_COLS) + extra + ["fetched_at"]:
        if c not in have:
            conn.execute(f'ALTER TABLE {table} ADD COLUMN "{c}"')
    return list(KEY_COLS) + extra + ["fetched_at"]


def covered(conn: sqlite3.Connection, table: str, thscode: str, need: int) -> bool:
    try:
        n = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE thscode=?", (thscode,)).fetchone()[0]
    except sqlite3.OperationalError:
        return False
    return n >= need


def run(limit: int | None, resume: bool, sleep_s: float) -> dict:
    cli = THFinanceClient()
    if not cli.api_key_configured:
        print("[FATAL] HITHINK_FINANCE_API_KEY 未配置 ⇒ 停", flush=True)
        return {"fatal": "no_key"}

    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=30000")
    # ⚠ 只取【有近期行情】的标的（2026-09-24 实测：退市名会以 `code=1002 Unknown thscode` 失败，
    #   而 `stock_daily_qfq` 全量含大量退市名 ⇒ 拿配额撞失败没意义）。
    #   ⚠ 窗口取 120 天：既滤掉久退市，又保住停牌/长期停牌的在市名。
    syms = [r[0] for r in conn.execute(
        """SELECT code FROM stock_daily_qfq
            WHERE (code LIKE '6%' OR code LIKE '0%' OR code LIKE '3%')
              AND date >= date('now', '-120 day')
            GROUP BY code ORDER BY code""")]
    if limit:
        syms = syms[:limit]
    n_total = len(syms)
    print(f"[START] th_financials {datetime.now():%Y/%m/%d %H:%M:%S} · {n_total} 只 × {len(TABLES)} 表"
          f" · period={PERIOD} limit={LIMIT}", flush=True)

    stored = failed = skipped = 0
    _key_checked: set[str] = set()      # ⚠ 值级自检：每表只验一次（见写入处注释）
    t0 = time.time()
    for i, code in enumerate(syms):
        suf = ".SH" if code.startswith("6") else ".SZ"
        thscode = f"{code}{suf}"
        for method, table in TABLES.items():
            if resume and covered(conn, table, thscode, LIMIT):
                skipped += 1
                continue
            try:
                data = getattr(cli, method)(thscode, PERIOD, LIMIT)
                items = (data or {}).get("item") or []
                if not items:
                    skipped += 1
                    continue
                cols = ensure(conn, items[0], table)
                now = datetime.now().isoformat(timespec="seconds")
                rows = [tuple(it.get(c) for c in cols[:-1]) + (now,) for it in items]
                ph = ",".join("?" * len(cols))
                collist = ",".join('"' + c + '"' for c in cols)
                # ⚠ 单股单次原子提交 ⇒ 中断不留半截
                conn.executemany(
                    f"INSERT OR REPLACE INTO {table} ({collist}) VALUES ({ph})", rows)
                conn.commit()
                # ⚠⚠ 值级自检（2026-09-24 加，⚠ 本文件正是栽在这上面）：
                #   ⛔ **只查行数会漏掉「键列全 NULL」** —— 实测写出过 5 万行、`thscode` 全 NULL，
                #   而 SQLite 的 `PRIMARY KEY` **允许 NULL** ⇒ 插入不报错 ⇒ 计数断言全绿。
                #   ⇒ ⭐ 每张表**首次写入后**验一次键列非空，⛔ 不靠"行数在涨"。
                if table not in _key_checked:
                    _nulls = conn.execute(
                        f"SELECT COUNT(*) FROM {table} WHERE thscode IS NULL").fetchone()[0]
                    if _nulls:
                        print(f"[FATAL] {table} 有 {_nulls} 行 thscode IS NULL ⇒ 停（值级自检）",
                              flush=True)
                        conn.close()
                        return {"fatal": "null_key", "table": table}
                    _key_checked.add(table)
                stored += len(rows)
            except Exception as e:
                msg = f"{type(e).__name__}: {e}"
                failed += 1
                # ⚠ 失败原因必须打印（A51 的教训），但只打前 3 条免刷屏
                if failed <= 3:
                    print(f"  {thscode} {method}: 异常 {msg[:140]}", flush=True)
                # ⚠⚠ 额度类错误 ⇒ 停（⛔ 不静默重试烧配额）
                if any(m in msg.lower() for m in QUOTA_MARKERS):
                    print(f"[STOP] 疑似额度/限流：{msg[:200]}", flush=True)
                    print(f"完成: {stored} 行 / 失败 {failed} / 跳过 {skipped} (共 {i+1}/{n_total} 只, "
                          f"耗时 {(time.time()-t0)/60:.0f}min)", flush=True)
                    conn.close()
                    return {"quota_stop": True, "stored": stored}
        if (i + 1) % 50 == 0:
            el = time.time() - t0
            print(f"  [{i+1}/{n_total}] 累计 {stored} 行 / 失败 {failed} / 跳过 {skipped} | "
                  f"单只 {el/(i+1):.1f}s ETA {(n_total-i-1)*el/(i+1)/60:.0f}min", flush=True)
        if sleep_s:
            time.sleep(sleep_s)
    conn.close()
    print(f"完成: {stored} 行 / 失败 {failed} / 跳过 {skipped} (共 {n_total} 只, "
          f"耗时 {(time.time()-t0)/60:.0f}min)", flush=True)
    return {"stored": stored, "failed": failed, "skipped": skipped}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--sleep", type=float, default=0.0)
    a = ap.parse_args()
    run(a.limit, a.resume, a.sleep)
