# -*- coding: utf-8 -*-
"""`W29`/`A130` 的同族一次性件：补 `stock_daily_qfq` 上**按【日期】侧的缺口**（⚠ 5x 件管不到这段）。

## 为什么需要它（⛔ 不是「更整齐」）

`scripts/prep_qfq_5x_rerun.py` 只吃 `code LIKE '5%'`；2026-10-14 实测 5x 补完后，
`scripts/_check_qfq_completeness.py --days 12` 仍 **FAIL 1/12**，缺的是 **2026-10-13 的 1x 段**
（`substr(code,1,1)='1'`：qfq 当日 **0** 行 vs `stock_daily` 当日 **931** 行）。
⇒ 那是**另一个 code 域**，需要按「当日缺哪些 code」来算。

⚠ 本件**不新建 writer**：`import backfill_qfq_daily` 并直调**同一个** `backfill(`
（同 `prep_qfq_5x_rerun.py` 的理由：`A130`④ 逐字「⛔ 不需要新 writer … 真动作 = 重跑现成的回补」）。

## 口径（⚠ 与量具 `_check_qfq_completeness.py` **同一个 LEFT JOIN**）

缺口 = 「`stock_daily` 当日有 `close>0`、`stock_daily_qfq` **同一 (code,date)** 没有」的 code。
2026-10-14 实测：`sd@10-13 = 5520 行`（已排 16）、`qfq∩sd@10-13 = 4758 行` ⇒ 缺 **762** 个 code，
= 量具报的 `1 − 4758/5520 = 0.8620`。⛔ **别拿 `COUNT(*) qfq − COUNT(*) sd` 当缺口**
（qfq 当日 6155 > sd 5520 —— 两张表的**成员集不同**，相减得负数，读起来像「多补了」）。

## 验收判据

改完后 `python -X utf8 scripts/_check_qfq_completeness.py --days 12` 的 **FAIL 计数**应下降（目标 0）。

## 回滚（⚠ 精确）

改动前这些 `(code,date)` 对**本来就不存在** ⇒ 回滚 = 删掉**本次新增的那些对**
（`--rollback` 读本次落盘的 code 列表；`--rollback --execute` 才真删）。

## 幂等

`backfill_qfq_daily.write_chunk_retry` 用 `INSERT OR IGNORE` ⇒ 重跑不产生重复行。

用法：
    python -X utf8 scripts/_qfq_gap_rerun.py                        # 只读 dry-run（默认）
    python -X utf8 scripts/_qfq_gap_rerun.py --dates 2026-10-13      # 指定日期
    python -X utf8 scripts/_qfq_gap_rerun.py --execute               # ⚠ 真写生产库
    python -X utf8 scripts/_qfq_gap_rerun.py --rollback              # 只读：打印将删的行数
    python -X utf8 scripts/_qfq_gap_rerun.py --rollback --execute    # ⚠ 真删
    python -X utf8 scripts/_qfq_gap_rerun.py --selftest              # 临时库上喂已知样本
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")

DEF_DB = os.environ.get("FINAGENT_QFQ_DB", r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
OUTDIR = os.path.join(ROOT, "logs", "tmp", "_qfq")

# ⚠ 与量具 `scripts/_check_qfq_completeness.py` 的 EXCLUDE_PREFIXES 保持一致（16 = LOF，源侧真没有）
EXCLUDE_PREFIXES = ("16",)


def _ro(db: str) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    con.execute("PRAGMA query_only=1")
    return con


def _excl(col: str) -> str:
    return " AND ".join(f"{col} NOT LIKE '{p}%'" for p in EXCLUDE_PREFIXES)


def _dates_default(db: str) -> list[str]:
    con = _ro(db)
    try:
        return [con.execute("SELECT MAX(date) FROM stock_daily").fetchone()[0]]
    finally:
        con.close()


def _missing(db: str, dates: list[str]) -> list[str]:
    """当日 `stock_daily` 有成交（`close>0 AND volume>0`）、`stock_daily_qfq` 同一 (code,date) 没有的 code。

    ⭐ **停牌日不算缺口**（用户 2026-10-15 裁决）：`stock_daily_qfq` 由 baostock **成交日**构建
    ⇒ ⚠ 停牌（`volume=0`）的票在 qfq 里**没有行是正确行为**，⛔ 不是缺口。
    ⚠ 实测依据：2026-10-14 全市场 `volume=0` 恰 9 只 = 缺 qfq 的 9 只（`docs/audit-20261015/qfq-gap-is-suspension-not-gap.md`）。
    """
    ph = ",".join("?" * len(dates))
    sql = f"""
        SELECT DISTINCT s.code
        FROM stock_daily s
        LEFT JOIN stock_daily_qfq q ON q.code = s.code AND q.date = s.date
        WHERE s.date IN ({ph}) AND s.close > 0 AND s.volume > 0
          AND {_excl('s.code')} AND q.code IS NULL
        ORDER BY s.code
    """
    con = _ro(db)
    try:
        return [r[0] for r in con.execute(sql, dates)]
    finally:
        con.close()


def _gap_counts(db: str, dates: list[str]) -> list[tuple]:
    """逐日 (sd 行数, qfq∩sd 行数, 缺失 code 数) —— ⚠ 与量具**同一个** LEFT JOIN 口径。

    ⭐ 与 `_missing` 同口径：分母/命中/缺失**都只数有成交的行**（`close>0 AND volume>0`）
    ⇒ **停牌日不进任何一个数**（用户 2026-10-15 裁：停牌日不算缺口）。
    """
    con = _ro(db)
    try:
        out = []
        for d in dates:
            n_sd = con.execute(
                f"SELECT COUNT(*) FROM stock_daily WHERE date=? AND close>0 AND volume>0 AND {_excl('code')}",
                (d,)).fetchone()[0]
            n_hit = con.execute(
                f"""SELECT COUNT(*) FROM stock_daily s
                    JOIN stock_daily_qfq q ON q.code=s.code AND q.date=s.date
                    WHERE s.date=? AND s.close>0 AND s.volume>0 AND {_excl('s.code')}""",
                (d,)).fetchone()[0]
            n_miss = con.execute(
                f"""SELECT COUNT(*) FROM stock_daily s
                    LEFT JOIN stock_daily_qfq q ON q.code=s.code AND q.date=s.date
                    WHERE s.date=? AND s.close>0 AND s.volume>0 AND {_excl('s.code')} AND q.code IS NULL""",
                (d,)).fetchone()[0]
            out.append((d, n_sd, n_hit, n_miss))
        return out
    finally:
        con.close()


def _listfile(tag: str) -> str:
    return os.path.join(OUTDIR, f"gap_codes_{tag}.txt")


def _load_codes(tag: str) -> list[str]:
    p = _listfile(tag)
    if not os.path.exists(p):
        raise SystemExit(f"⛔ 找不到 code 列表 {p} —— ⛔ 不许猜：先跑一次 dry-run 生成它。")
    with open(p, encoding="utf-8") as f:
        return [x.strip() for x in f if x.strip()]


def _rollback(db: str, dates: list[str], codes: list[str], apply: bool) -> int:
    """⚠ 只删【本次新增的那些 (code,date) 对】—— 用 (date, code IN ...) 卡死范围。"""
    if not codes:
        print("⚠ code 列表为空 ⇒ ⛔ 不删任何行（那会把整表的当日行删掉）")
        return 2
    ph_d = ",".join("?" * len(dates))
    ph_c = ",".join("?" * len(codes))
    sql = f"DELETE FROM stock_daily_qfq WHERE date IN ({ph_d}) AND code IN ({ph_c})"
    args = list(dates) + list(codes)
    if not apply:
        con = _ro(db)
        try:
            n = con.execute(
                f"SELECT COUNT(*) FROM stock_daily_qfq WHERE date IN ({ph_d}) AND code IN ({ph_c})",
                args).fetchone()[0]
        finally:
            con.close()
        print(f"（只读）将删 {n} 行 —— 加 `--rollback --execute` 才真删")
        return 0
    con = sqlite3.connect(db, timeout=120)
    try:
        con.execute("PRAGMA busy_timeout=120000")
        cur = con.execute(sql, args)
        con.commit()
        print(f"✅ rollback: 删了 {cur.rowcount} 行")
    finally:
        con.close()
    return 0


def selftest() -> int:
    """⭐ 拿**已知样本**喂一遍（准则 10）：正样本必须被找到，负样本必须不被列出。"""
    d = tempfile.mkdtemp(prefix="_qfq_gap_st_")
    db = os.path.join(d, "m.db")
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL, volume REAL);
        CREATE TABLE stock_daily_qfq(code TEXT, date TEXT);
    """)
    con.executemany("INSERT INTO stock_daily VALUES(?,?,?,?)", [
        ("600000", "2026-10-13", 10.0, 1000.0), ("000001", "2026-10-13", 10.0, 1000.0),
        ("160613", "2026-10-13", 1.0, 1000.0), ("510300", "2026-10-13", 3.0, 1000.0),
        # ⭐ 停牌负样本（用户 2026-10-15 裁「停牌日不算缺口」）：close>0 但 volume=0、qfq 无行
        #   ⇒ ⛔ 不许出现在 `_missing` 里（旧判据会误列 ⇒ 本行就是那条新判据的喂靶）
        ("000002", "2026-10-13", 5.0, 0.0),
        ("600000", "2026-10-12", 10.0, 1000.0), ("000001", "2026-10-12", 10.0, 1000.0),
    ])
    con.executemany("INSERT INTO stock_daily_qfq VALUES(?,?)", [
        ("600000", "2026-10-13"), ("510300", "2026-10-13"),
        ("600000", "2026-10-12"), ("000001", "2026-10-12"),   # ⚠ 10-12 全有 ⇒ 10-13 才是缺口
    ])
    con.commit()
    con.close()
    fails = []

    miss = _missing(db, ["2026-10-13"])
    print("selftest ① _missing(10-13) =", miss)
    if miss != ["000001"]:
        fails.append(f"正样本/负样本都不对：期望 ['000001']，得到 {miss}")
    print("   ⭐ 负样本 600000/510300（qfq 已有）⛔ 不在列内；160613 已被前缀 16 排除 ⛔ 不在列内")
    print("   ⭐ 负样本 000002（volume=0 停牌）⛔ 不在列内 —— ⚠ 旧判据会误列它 ⇒ 本行=新判据的喂靶")

    gc = _gap_counts(db, ["2026-10-13"])
    print("selftest ② _gap_counts(10-13) =", gc)
    if gc != [("2026-10-13", 3, 2, 1)]:
        fails.append(f"分母/命中/缺失 三值不对：期望 ('2026-10-13',3,2,1)，得到 {gc}")
    print("   ⭐ 分母 = 3（600000/000001/510300 —— 160613 被前缀排除、000002 被 volume=0 排除）；命中 = 2；缺 = 1")

    # ⭐ 回滚自证：先造出「已补」的状态（另存一份可写库），再 rollback
    db2 = os.path.join(d, "m2.db")
    con = sqlite3.connect(db2)
    con.executescript("""
        CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL);
        CREATE TABLE stock_daily_qfq(code TEXT, date TEXT);
    """)
    con.executemany("INSERT INTO stock_daily VALUES(?,?,?)", [
        ("600000", "2026-10-13", 10.0), ("000001", "2026-10-13", 10.0),
    ])
    con.executemany("INSERT INTO stock_daily_qfq VALUES(?,?)", [
        ("600000", "2026-10-13"), ("600000", "2026-10-12"),
        ("000001", "2026-10-13"),                       # ← 本次「新增」的那一对
    ])
    con.commit()
    con.close()
    rc = _rollback(db2, ["2026-10-13"], ["000001"], apply=True)
    con = _ro(db2)
    left = [tuple(r) for r in con.execute("SELECT code,date FROM stock_daily_qfq ORDER BY code,date")]
    con.close()
    print("selftest ③ rollback 后 qfq =", left)
    if left != [("600000", "2026-10-12"), ("600000", "2026-10-13")]:
        fails.append(f"回滚越界或没删到：期望剩 600000×2，得到 {left}")
    print("   ⭐ 只删了 000001@10-13，600000 的两行**未被动**")
    if rc != 0:
        fails.append(f"rollback rc={rc}")

    print("\n" + ("✅ selftest 全过（3/3）" if not fails else "⛔ selftest 失败：" + " | ".join(fails)))
    return 0 if not fails else 1


def main() -> int:
    p = argparse.ArgumentParser(description="qfq 按日期侧缺口回补：dry-run（默认）/ execute / rollback / selftest")
    p.add_argument("--dates", type=str, default="", help="逗号分隔的日期（默认 = stock_daily 的 MAX(date)）")
    p.add_argument("--days", type=int, default=45, help="`backfill()` 的窗口天数（默认 45）")
    p.add_argument("--db", type=str, default=DEF_DB, help="覆盖库路径（测试用）")
    p.add_argument("--execute", action="store_true", help="⚠ 真写/真删生产库")
    p.add_argument("--rollback", action="store_true", help="回滚模式：读落盘的 code 列表再删")
    p.add_argument("--selftest", action="store_true", help="临时库上喂已知样本自证")
    a = p.parse_args()

    if a.selftest:
        return selftest()

    dates = [x.strip() for x in a.dates.split(",") if x.strip()] or _dates_default(a.db)
    tag = dates[0]

    if a.rollback:
        codes = _load_codes(tag)
        print(f"=== ROLLBACK · dates={dates} · 列表 {len(codes)} 个 code ===")
        return _rollback(a.db, dates, codes, a.execute)

    print("=" * 78)
    print("W29/A130 —— qfq【按日期侧】缺口回补 · %s" % ("⚠ EXECUTE（会写生产库）" if a.execute else "DRY-RUN（只读）"))
    print("=" * 78)
    print("⚠ 量的是：", a.db)
    print("⚠ 目标日期：", dates, " · 排除前缀：", EXCLUDE_PREFIXES)

    t0 = time.time()
    per = _gap_counts(a.db, dates)
    codes = _missing(a.db, dates)
    print("（只读耗时 %.1fs）\n" % (time.time() - t0))

    print("=== ① 逐日（sd 分母 / qfq∩sd 命中 / 缺失 code）===")
    for d, n_sd, n_hit, n_miss in per:
        ratio = (n_hit / n_sd) if n_sd else float("nan")
        print("  %s   sd=%5d  命中=%5d  缺=%5d  比值=%.4f  %s"
              % (d, n_sd, n_hit, n_miss, ratio, "✅" if n_miss == 0 else "⛔"))

    print("\n=== ② 本次将补的 code 数 = %d ===" % len(codes))
    if codes:
        print("   前 20：", codes[:20])
        print("   后 20：", codes[-20:])

    os.makedirs(OUTDIR, exist_ok=True)
    listfile = _listfile(tag)
    with open(listfile, "w", encoding="utf-8") as f:
        f.write("\n".join(codes) + "\n")
    with open(os.path.join(OUTDIR, f"prestate_{tag}.json"), "w", encoding="utf-8") as f:
        json.dump({"dates": dates, "per_date": per, "n_codes": len(codes),
                   "codes": codes, "ts": time.strftime("%Y-%m-%dT%H:%M:%S")},
                  f, ensure_ascii=False, indent=1)
    print("   ⭐ code 列表已落盘：%s" % os.path.relpath(listfile, ROOT))

    print("\n=== ③ 将执行的动作 ===")
    print("  目标代码数 = %d · 窗口 = 近 %d 天 · 经 `backfill_qfq_daily.backfill()` 直调" % (len(codes), a.days))
    print("  ⚠ 估时 ≈ %d × ~1.5s ≈ **%.1f 分钟**" % (len(codes), len(codes) * 1.5 / 60))
    print("  幂等 = ✅（`INSERT OR IGNORE`）⇒ 中断可续跑")

    print("\n=== ④ 回滚（⚠ 精确：改动前这些 (code,date) 对【不存在】）===")
    print("  python -X utf8 scripts/_qfq_gap_rerun.py --dates %s --rollback --execute" % tag)

    if not a.execute:
        print("\n⛔ DRY-RUN 结束：**未写任何库**。要真跑 ⇒ 加 `--execute`。")
        return 0
    if not codes:
        print("\n✅ 无需回补（缺失 = 0）⇒ 本件不发写。")
        return 0

    print("\n" + "!" * 78)
    print("⚠ 正在真写生产库（--execute）……")
    print("!" * 78)
    import backfill_qfq_daily as B
    r = B.backfill(codes, a.days, limit=len(codes))
    print("\n回补返回：ok=%s rows=%s skipped=%s no_data=%s 无新行=%s failed=%s"
          % (r["ok"], r["rows"], r["skipped"], len(r["no_data"]),
             len(r.get("covered") or []), len(r["failed"])))

    left = _missing(a.db, dates)
    print("\n=== 复量（同一 LEFT JOIN 口径）===")
    for d, n_sd, n_hit, n_miss in _gap_counts(a.db, dates):
        print("  %s   sd=%5d  命中=%5d  缺=%5d  %s" % (d, n_sd, n_hit, n_miss, "✅" if n_miss == 0 else "⛔"))
    print("复量：仍缺 %d 个 code %s" % (len(left), "✅" if not left else "⛔"))
    return 0 if not left else 1


if __name__ == "__main__":
    raise SystemExit(main())
