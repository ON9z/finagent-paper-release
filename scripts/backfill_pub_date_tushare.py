# -*- coding: utf-8 -*-
"""把 `fundamental_indicators.pub_date` 的 **32,512 个空值**（15.35%）从 tushare 补回来。

## 这是什么（账本 `A3` 步骤 3 的「乙」方向）

`A3` 步骤 3 原表述「重跑基本面因子」的前提已被证伪（PIT 对齐早就在 `_load_qfq`），
⇒ 用户裁「**乙**：另找源补那 15.35% 的 `pub_date`」。
源侧可达性普查见 `docs/audit-20261031/A3-yi-pubdate-sources-20261031.md`（只读，逐源实测）。

## ⭐ 为什么这个脚本先**证明自己**，再写库

普查里最硬的一条证据是：tushare `disclosure_date` 的 `actual_date` 与**库里已有的**
`pub_date` 在 5,183 个重叠行上**逐字相同 100%**。
⭐ 本脚本把那条证据做成**可复跑的开关**（`--selftest`）：
**拿同一套映射跑一遍【已知答案】的行，对不上就不许动【未知答案】的行。**
⚠ 这就是本仓「守卫要拿已知坏样本喂一遍」在**数据回填**上的同构做法 ——
⛔ 不是「看一眼觉得对」。

## 数据口径（⚠ 三条都是实测反例推出来的，⛔ 别改）

1. **只填空值**：`UPDATE ... WHERE pub_date IS NULL OR pub_date=''` —— ⛔ 已有一律不覆盖。
2. **只认 `actual_date`**：tushare `disclosure_date.ann_date` 是**预约**公告日
   （600519 2022 中报 = 0606…实测 20220624，实际披露 20220803）⇒ ⛔ 拿它当披露日**提前 40 天 = 未来函数**。
3. **合法性自检**：`report_date < 公告日 <= 今天`。不满足的一律**丢弃**（计入 `rejected`），⛔ 不写。

## 用法

    python scripts/backfill_pub_date_tushare.py --selftest          # ⭐ 先自证
    python scripts/backfill_pub_date_tushare.py                     # 批量层 dry-run
    python scripts/backfill_pub_date_tushare.py --apply             # 批量层写库
    python scripts/backfill_pub_date_tushare.py --stage percode --max-codes 50   # 补漏层 dry-run

⚠ **解释器**：必须用装了 `tushare` 的那个 ——
  `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`。
  仓内默认 `python` 是 3.14.6，**没有** tushare。
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sqlite3
import sys
import time
from datetime import date, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = pathlib.Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")
OUTDIR = ROOT / "docs" / "audit-20261031"

_PREFIX_BJ = ("4", "8", "920")


def _exch(code6: str) -> str:
    """6 位代码 → tushare 交易所后缀。⚠ 北交所是 `920xxx` / `8xxxxx` / `4xxxxx`。"""
    if code6.startswith(_PREFIX_BJ):
        return "BJ"
    if code6.startswith("6"):
        return "SH"
    return "SZ"


def _ts(code6: str) -> str:
    return "%s.%s" % (code6, _exch(code6))


def _conn(ro: bool = True) -> sqlite3.Connection:
    if ro:
        return sqlite3.connect("file:%s?mode=ro" % DB.as_posix(), uri=True)
    return sqlite3.connect(str(DB))


def _norm(d) -> str:
    """tushare 的 `YYYYMMDD` → `YYYY-MM-DD`；空/非法 → ''。"""
    s = str(d or "").strip()
    if len(s) == 8 and s.isdigit():
        return "%s-%s-%s" % (s[:4], s[4:6], s[6:])
    return ""


def _legal(code6: str, rd: str, d: str, today: str) -> bool:
    """⚠ 数据口径第 3 条：报告期之后、且不晚于今天。"""
    return bool(d) and bool(rd) and rd < d <= today


def _subgroup(conn, code6: str, rd: str, first_day: dict) -> str:
    if code6.startswith(_PREFIX_BJ):
        return "BJ"
    fd = first_day.get(code6)
    if fd and rd < fd:
        return "PREIPO"
    return "LISTED_MISS"


def _first_days(conn) -> dict:
    """上市代理 = `stock_daily` 该码首个交易日（与普查报告同一口径）。"""
    return {r[0]: r[1] for r in conn.execute(
        "SELECT code, MIN(date) FROM stock_daily GROUP BY code")}


def _gap_rows(conn) -> list[tuple[str, str]]:
    return [(r[0], r[1]) for r in conn.execute(
        "SELECT code, report_date FROM fundamental_indicators "
        "WHERE pub_date IS NULL OR pub_date='' ORDER BY report_date, code")]


# ─────────────────────────── 两层的取数实现 ───────────────────────────

def fetch_disclosure(pro, report_date: str, sleep: float, log) -> dict:
    """一层：`disclosure_date(end_date=…)` 一次拿**全市场**该报告期的实际披露日。

    返回 `{6位代码: 'YYYY-MM-DD'}`（只含 `actual_date` 非空的行）。
    """
    end = report_date.replace("-", "")
    for attempt in (1, 2, 3):
        try:
            df = pro.disclosure_date(end_date=end)
            break
        except Exception as e:                       # noqa: BLE001
            if attempt == 3:
                raise
            log("    ↻ `disclosure_date(%s)` 第 %d 次失败：%s" % (end, attempt, e))
            time.sleep(5 * attempt)
    time.sleep(sleep)
    out = {}
    if df is None or not len(df):
        return out
    for r in df.itertuples(index=False):
        ts_code = getattr(r, "ts_code", "")
        d = _norm(getattr(r, "actual_date", ""))
        if not ts_code or not d:
            continue
        out[ts_code.split(".")[0]] = d
    return out


def fetch_percode(pro, code6: str, rd_min: str, rd_max: str, sleep: float, log) -> dict:
    """二层：`fina_indicator(ts_code=…)` 一次拿该码**全部历史**，用 `end_date → ann_date` 配对。"""
    for attempt in (1, 2, 3):
        try:
            df = pro.fina_indicator(ts_code=_ts(code6),
                                    start_date=rd_min.replace("-", ""),
                                    end_date=rd_max.replace("-", ""))
            break
        except Exception as e:                       # noqa: BLE001
            if attempt == 3:
                raise
            log("    ↻ `fina_indicator(%s)` 第 %d 次失败：%s" % (code6, attempt, e))
            time.sleep(5 * attempt)
    time.sleep(sleep)
    out = {}
    if df is None or not len(df):
        return out
    for r in df.itertuples(index=False):
        rd = _norm(getattr(r, "end_date", ""))
        d = _norm(getattr(r, "ann_date", ""))
        if rd and d:
            out.setdefault(rd, d)        # ⚠ 同报告期多行时取第一次出现的（tushare 已按公告日排序）
    return out


# ─────────────────────────── ⭐ 自证 ───────────────────────────

def cmd_selftest(pro, sleep: float, log) -> int:
    """⭐ 拿**已知答案**的行跑一遍：tushare 的 `actual_date` 必须复现库里已有的 `pub_date`。

    ⛔ 不通过 ⇒ **本脚本拒绝写库**（见 `main()`）。
    """
    conn = _conn()
    rc = 0
    for rd in ("2023-12-31", "2025-12-31"):
        got = fetch_disclosure(pro, rd, sleep, log)
        known = {(r[0], r[1]): r[2] for r in conn.execute(
            "SELECT code, report_date, pub_date FROM fundamental_indicators "
            "WHERE report_date=? AND pub_date IS NOT NULL AND pub_date!=''", (rd,))}
        both = [(c, p, got.get(c)) for (c, _r), p in known.items() if got.get(c)]
        same = sum(1 for _c, p, g in both if p == g)
        rate = 100.0 * same / len(both) if both else 0.0
        ok = both and rate >= 99.0
        log("  %s  重叠 %d · 逐字相同 %d (%.2f%%)  ⇒ %s"
            % (rd, len(both), same, rate, "✅ 通过" if ok else "⛔ 不通过"))
        diff = [(c, p, g) for c, p, g in both if p != g][:5]
        for c, p, g in diff:
            log("       差异 %s 库内=%s tushare=%s" % (c, p, g))
        if not ok:
            rc = 3
    conn.close()
    return rc


# ─────────────────────────── 主流程 ───────────────────────────

def collect(pro, args, log):
    """返回 `{(code, report_date): ('YYYY-MM-DD', 'batch'|'percode')}` —— ⛔ 只含合法值。"""
    conn = _conn()
    today = date.today().isoformat()
    first = _first_days(conn)
    gap = _gap_rows(conn)
    conn.close()
    log("缺口行 = %d · 涉及报告期 %d 个 · 码 %d 个"
        % (len(gap), len({r for _c, r in gap}), len({c for c, _r in gap})))

    want = {(c, r) for c, r in gap}
    filled: dict[tuple[str, str], tuple[str, str]] = {}
    # ⚠ `attempted` = **真的问过源**的 (码, 报告期) 对。
    #   ⭐ 少了它，`--max-codes 60` 那种**部分跑**会把「没问到」印成 `0.0%`（= 看起来源里没有），
    #     而真相是**没测**。两者结论相反（本仓准则：零命中要区分「没有」与「没调通/没问」）。
    attempted: set[tuple[str, str]] = set()
    rejected = 0

    # ── 第一层：按报告期批量 ────────────────────────────────────────────
    if args.stage in ("disclosure", "all"):
        periods = sorted({r for _c, r in gap})
        log("── 第一层 `disclosure_date`：%d 个报告期（%s … %s）"
            % (len(periods), periods[0], periods[-1]) if periods else "── 第一层：无报告期")
        for n, rd in enumerate(periods, 1):
            try:
                m = fetch_disclosure(pro, rd, args.sleep, log)
            except Exception as e:                   # noqa: BLE001
                log("  ⛔ %s 取数失败，跳过：%s" % (rd, e))
                continue
            hit = 0
            for (c0, r0) in [x for x in want if x[1] == rd]:
                attempted.add((c0, r0))        # ⚠ 问过该期全市场 ⇒ 这一期的每一个缺口行都算「问过」
            for code6, d in m.items():
                if (code6, rd) not in want:
                    continue
                if _legal(code6, rd, d, today):
                    filled[(code6, rd)] = (d, "batch")
                    hit += 1
                else:
                    rejected += 1
            if n % 10 == 0 or n == len(periods):
                log("   [%d/%d] %s 返回 %d 码 · 本期补上 %d · 累计 %d"
                    % (n, len(periods), rd, len(m), hit, len(filled)))

    # ── 第二层：按码补漏 ───────────────────────────────────────────────
    if args.stage in ("percode", "all"):
        rest: dict[str, list[str]] = {}
        for c, r in sorted(want - set(filled)):
            rest.setdefault(c, []).append(r)
        codes = sorted(rest)
        if args.max_codes:
            codes = codes[:args.max_codes]
        log("── 第二层 `fina_indicator`：待补 %d 码%s"
            % (len(codes), "" if not args.max_codes else "（本轮限 %d）" % args.max_codes))
        for n, c in enumerate(codes, 1):
            rds = rest[c]
            try:
                m = fetch_percode(pro, c, min(rds), max(rds), args.sleep, log)
            except Exception as e:                   # noqa: BLE001
                log("  ⛔ %s 取数失败，跳过：%s" % (c, e))
                continue
            for rd in rds:
                attempted.add((c, rd))
                d = m.get(rd)
                if d and _legal(c, rd, d, today):
                    filled[(c, rd)] = (d, "percode")
                elif d:
                    rejected += 1
            if n % 50 == 0 or n == len(codes):
                log("   [%d/%d] 码 %s · 累计补上 %d" % (n, len(codes), c, len(filled)))

    return filled, rejected, first, gap, attempted


def report(filled, rejected, first, gap, attempted, log) -> dict:
    by_sub = {}
    by_year = {}
    for (c, r) in gap:
        s = _subgroup(None, c, r, first)
        by_sub.setdefault(s, [0, 0, 0])
        by_sub[s][1] += 1
        if (c, r) in attempted:
            by_sub[s][2] += 1
        if (c, r) in filled:
            by_sub[s][0] += 1
        y = r[:4]
        by_year.setdefault(y, [0, 0])
        by_year[y][1] += 1
        if (c, r) in filled:
            by_year[y][0] += 1
    total_gap = len(gap)
    log("")
    log("══ 结果 ══")
    log("缺口 %d 行 · **问过源** %d 行 · 可补 %d 行 (占缺口 %.2f%%) · 丢弃(非法日) %d · 仍缺 %d"
        % (total_gap, len(attempted), len(filled),
           100.0 * len(filled) / total_gap if total_gap else 0.0,
           rejected, total_gap - len(filled)))
    log("  ⚠ 下面【命中率】的分母 = **问过的行**，⛔ 不是缺口 ——")
    log("     「没问」与「问了没有」是两件事（后者才是源的结论）。")
    log("  按子群体：")
    for k in sorted(by_sub):
        hit, tot, att = by_sub[k]
        log("    %-12s 补 %6d / 缺口 %6d ；命中 %6d/%6d = %5.1f%%%s"
            % (k, hit, tot, hit, att, 100.0 * hit / att if att else 0.0,
               "   ⚠ 未问 %d 行" % (tot - att) if tot > att else ""))
    log("  按报告年（只列有补上的）：")
    for y in sorted(by_year):
        hit, tot = by_year[y]
        if hit:
            log("    %s  %6d / %6d = %5.1f%%" % (y, hit, tot, 100.0 * hit / tot))
    return {"by_subgroup": by_sub, "by_year": by_year, "attempted": len(attempted),
            "gap": total_gap, "filled": len(filled), "rejected": rejected}


def cmd_apply(filled, log) -> int:
    """⭐ 先落 `_before` 快照，再在一个事务里写；⛔ 只改空值。"""
    OUTDIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    snap = OUTDIR / ("pub_date-backfill-before-%s.json" % stamp)
    items = sorted(filled.items())
    snap.write_text(json.dumps(
        {"db": str(DB), "created": stamp, "n": len(items),
         "rows": [{"code": c, "report_date": r, "new_pub_date": d, "via": v}
                  for (c, r), (d, v) in items]}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    log("  _before 快照 → %s（%d 行）" % (snap.relative_to(ROOT), len(items)))

    conn = _conn(ro=False)
    try:
        cur = conn.cursor()
        cur.execute("BEGIN")
        n = 0
        for (c, r), (d, _v) in items:
            cur.execute(
                "UPDATE fundamental_indicators SET pub_date=? "
                "WHERE code=? AND report_date=? AND (pub_date IS NULL OR pub_date='')",
                (d, c, r))
            n += cur.rowcount
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    log("  ✅ 已写入 %d 行（⛔ 只改空值：与上面给的行数不等 ⇒ 有人并发写了，请复核）" % n)
    conn = _conn()
    left = conn.execute(
        "SELECT COUNT(*) FROM fundamental_indicators WHERE pub_date IS NULL OR pub_date=''"
    ).fetchone()[0]
    conn.close()
    log("  写后仍缺 = %d" % left)
    return 0


def main(argv) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["disclosure", "percode", "all"], default="disclosure")
    ap.add_argument("--selftest", action="store_true", help="⭐ 先拿已知答案的行自证")
    ap.add_argument("--apply", action="store_true", help="真的写库（默认 dry-run）")
    ap.add_argument("--max-codes", type=int, default=0, help="第二层最多跑多少个码（0 = 全量）")
    ap.add_argument("--sleep", type=float, default=0.15, help="每次调用后休眠秒数")
    a = ap.parse_args(argv)

    def log(s=""):
        print(s, flush=True)

    token = os.environ.get("TUSHARE_TOKEN", "")
    if not token:
        env = ROOT / ".env"
        if env.exists():
            for ln in env.read_text(encoding="utf-8", errors="replace").splitlines():
                if ln.startswith("TUSHARE_TOKEN="):
                    token = ln.split("=", 1)[1].strip().strip('"').strip("'")
    if not token:
        log("⛔ 找不到 TUSHARE_TOKEN（环境变量与 .env 都没有）")
        return 2
    log("TUSHARE_TOKEN: key_len=%d" % len(token))       # ⚠ 只报长度，⛔ 不打印值

    import tushare as ts
    pro = ts.pro_api(token)

    if a.selftest:
        rc = cmd_selftest(pro, a.sleep, log)
        if rc != 0:
            log("⛔ 自证不通过 ⇒ **拒绝继续**（⛔ 不拿一个对不上已知答案的映射去填未知行）")
            return rc
        log("✅ 自证通过")

    filled, rejected, first, gap, attempted = collect(pro, a, log)
    stats = report(filled, rejected, first, gap, attempted, log)
    OUTDIR.mkdir(parents=True, exist_ok=True)
    (OUTDIR / "pub_date-backfill-plan-20261031.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")

    if not a.apply:
        log("")
        log("[dry-run] 未写库。加 --apply 才写。")
        return 0
    if a.selftest is False:
        # ⚠ 允许不跑自证，但必须留痕（准则：让「没跑」不等于「通过」）
        log("⚠ 本次**未跑** `--selftest` —— ⛔ 这不是「通过」，是「未核」。写库照做，但请知悉。")
    return cmd_apply(filled, log)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
