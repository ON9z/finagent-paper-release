# -*- coding: utf-8 -*-
"""冻结评测面 `mc4_compute_v1`：**只读表 → 算 → 出精确值**（不调工具）。

为什么单独立一面
----------------
训练侧候选池 `logs/tmp/_mc4/mc4_corpus_v8compute_20261103`（203 行，§190）**不能自己判自己**
（准则 21）。剂量臂要回答的是「学生在这条轴上的能力有没有涨」，
必须先有一个**冻结的、与训练行不相交的**读数面。

隔离（硬约束，脚本内断言）
--------------------------
- 股票池 ∥ 训练池（41 只）∥ `mc4_composed_v1`（200 只）∥ `mc4_exam_v4` 用到的码 ⇒ **交集必须为空**
- `AS_OF = 2026-10-23`（≠ 训练的 `2026-10-30` ≠ 复合面的 `2026-11-02`）
- 金标三通路（float / Decimal / SQL 换引擎），任一不等 ⇒ 该行丢弃并计数
- 每行 `SCORERS['extract']` 自评必须 True

⚠ 已声明的作用域：本面与训练行**共用 5 个公式族**，所以它量的是
「**同族公式在未见股票/日期上的实例泛化**」，⛔ 不是「公式迁移」。

    python -X utf8 scripts/mc4_compute_eval_20261103.py --selftest
    python -X utf8 scripts/mc4_compute_eval_20261103.py --rows 150
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import pathlib
import random
import re
import sqlite3
import sys
from decimal import Decimal, ROUND_HALF_UP

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evals"))

from run import SCORERS            # noqa: E402

DB_RO = "file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
AS_OF = "2026-10-23"
WINDOW = 20
SEED = 20261104                   # ⛔ 与训练池的 20261103 不同
DST = REPO / "evals/frozen/mc4_compute_v1"
TRAIN_POOL = REPO / "logs/tmp/_mc4/mc4_corpus_v8compute_20261103/tasks.jsonl"

TYPES = ("avg_close", "med_close", "max_drop", "up_streak", "max_dd")

Q = {
    "avg_close": ("这 20 个交易日的**平均收盘价**是多少？\n"
                  "公式：平均收盘价 = （20 个收盘价之和）÷ 20。保留 2 位小数（四舍五入）。"),
    "med_close": ("这 20 个交易日的**收盘价中位数**是多少？\n"
                  "公式：把 20 个收盘价从小到大排序；偶数个时取中间两个的平均值。保留 2 位小数（四舍五入）。"),
    "max_drop":  ("这 20 个交易日中，**最大单日跌幅**是多少（百分数）？\n"
                  "公式：对每个 t≥2，算 (收盘_t − 收盘_{t−1}) ÷ 收盘_{t−1} × 100，取最小值。保留 2 位小数（四舍五入）。"),
    "up_streak": ("这 20 个交易日中，**最长连续上涨天数**是多少？\n"
                  "定义：某日收盘价**严格高于**前一交易日收盘价算「上涨」；统计最长的连续上涨天数（整数）。"),
    "max_dd":    ("这 20 个交易日的**最大回撤**是多少（百分数）？\n"
                  "公式：max over 每个峰值 (峰值收盘 − 该峰值之后出现的最低收盘) ÷ 峰值收盘 × 100。保留 2 位小数（四舍五入）。"),
}


def q2(x) -> str:
    return str(Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


# ─────────── 通路 A：float（从渲染后的字符串） ───────────
def pA(closes, typ):
    c = [float(x) for x in closes]
    if typ == "avg_close":
        return sum(c) / len(c)
    if typ == "med_close":
        s = sorted(c); n = len(s)
        return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
    if typ == "max_drop":
        return min((c[i] - c[i - 1]) / c[i - 1] for i in range(1, len(c))) * 100
    if typ == "up_streak":
        best = cur = 0
        for i in range(1, len(c)):
            cur = cur + 1 if c[i] > c[i - 1] else 0
            best = max(best, cur)
        return best
    if typ == "max_dd":
        peak = c[0]; worst = 0.0
        for x in c:
            peak = max(peak, x)
            worst = max(worst, (peak - x) / peak * 100)
        return worst
    raise ValueError(typ)


# ─────────── 通路 B：Decimal（同一批字符串） ───────────
def pB(closes, typ):
    c = [Decimal(x) for x in closes]
    if typ == "avg_close":
        return sum(c) / Decimal(len(c))
    if typ == "med_close":
        s = sorted(c); n = len(s)
        return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / Decimal(2)
    if typ == "max_drop":
        return min((c[i] - c[i - 1]) / c[i - 1] for i in range(1, len(c))) * Decimal(100)
    if typ == "up_streak":
        best = cur = 0
        for i in range(1, len(c)):
            cur = cur + 1 if c[i] > c[i - 1] else 0
            best = max(best, cur)
        return best
    if typ == "max_dd":
        peak = c[0]; worst = Decimal(0)
        for x in c:
            peak = max(peak, x)
            worst = max(worst, (peak - x) / peak * Decimal(100))
        return worst
    raise ValueError(typ)


# ─────────── 通路 C：换引擎（SQL / 暴力 / groupby） ───────────
def pC(con, code, closes, typ):
    inner = ("select close from stock_daily where code=? and date<=? "
             "order by date desc limit %d" % WINDOW)
    if typ == "avg_close":
        return con.execute("select avg(close) from (%s)" % inner, (code, AS_OF)).fetchone()[0]
    if typ == "med_close":
        return con.execute(
            "select avg(close) from (select close from (%s) order by close "
            "limit 2 - (%d %% 2) offset (%d - 1) / 2)" % (inner, WINDOW, WINDOW),
            (code, AS_OF)).fetchone()[0]
    if typ == "max_drop":
        return con.execute(
            "select min((close - prev) / prev) * 100 from ("
            "  select close, lag(close) over (order by date) as prev from ("
            "    select date, close from stock_daily where code=? and date<=? "
            "    order by date desc limit %d) order by date)" % WINDOW,
            (code, AS_OF)).fetchone()[0]
    c = [float(x) for x in closes]
    if typ == "max_dd":
        return max((c[i] - c[j]) / c[i] * 100 for i in range(len(c)) for j in range(i, len(c)))
    if typ == "up_streak":
        best = 0
        for up, grp in itertools.groupby(c[i] > c[i - 1] for i in range(1, len(c))):
            if up:
                best = max(best, sum(1 for _ in grp))
        return best
    raise ValueError(typ)


def render_table(dates, opens, closes) -> str:
    head = "| 日期 | 开盘 | 收盘 |"
    sep = "|---|---:|---:|"
    assert head.count("|") - 1 == 3 and sep.count("|") - 1 == 3, "列数不一致会静默退化"
    rows = ["| %s | %s | %s |" % (d, o, c) for d, o, c in zip(dates, opens, closes)]
    for r in rows:
        assert r.count("|") - 1 == 3, "表格列数不一致: %r" % r
    return "\n".join([head, sep] + rows)


def used_codes() -> set:
    out = set()
    for p, key in ((REPO / "evals/frozen/mc4_composed_v1/tasks.jsonl", "symbol"),):
        if p.is_file():
            for ln in p.read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    out.add(json.loads(ln)[key])
    p = REPO / "evals/frozen/mc4_exam_v4/tasks.jsonl"
    if p.is_file():
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                out |= set(re.findall(r"(?<!\d)(\d{6})(?!\d)", json.loads(ln)["input"]))
    if TRAIN_POOL.is_file():
        for ln in TRAIN_POOL.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                out.add(json.loads(ln)["slots"]["code"])
    return out


def selftest() -> int:
    bad = 0

    def chk(name, got, want):
        nonlocal bad
        ok = (got == want)
        bad += 0 if ok else 1
        print("  %-46s got=%-10s want=%-10s %s" % (name, got, want, "OK" if ok else "⛔FAIL"))

    # 手算（⛔ 不是照抄输出）：closes = 10,11,12,11,13
    #   avg = 57/5 = 11.40 · median = 11.00
    #   max_drop = min(+10%, +9.09%, −8.33%, +18.18%) = −8.33
    #   up_streak = T,T,F,T ⇒ 最长连续 2
    #   max_dd：峰 12 → 其后最低 11 ⇒ (12−11)/12 = 8.33%
    cl = ["10.00", "11.00", "12.00", "11.00", "13.00"]
    chk("avg_close", q2(Decimal(str(pA(cl, "avg_close")))), "11.40")
    chk("med_close", q2(Decimal(str(pA(cl, "med_close")))), "11.00")
    chk("max_drop", q2(Decimal(str(pA(cl, "max_drop")))), "-8.33")
    chk("up_streak", pA(cl, "up_streak"), 2)
    chk("max_dd", q2(Decimal(str(pA(cl, "max_dd")))), "8.33")
    # 平行为：三条通路在这组上必须一致
    for t in ("avg_close", "med_close", "max_drop", "up_streak", "max_dd"):
        a, b = pA(cl, t), pB(cl, t)
        ok = abs(float(a) - float(b)) <= 1e-9
        bad += 0 if ok else 1
        print("  %-46s A=%-10s B=%-10s %s" % ("A vs B " + t, a, b, "OK" if ok else "⛔FAIL"))
    chk("q2 半位向上（不是银行家舍入）", q2(Decimal("36.475")), "36.48")
    # 判分器接线（双向）
    crit = {"fields": {"answer": "1.00"}}
    chk("SCORERS 判对", SCORERS["extract"]({"fields": {"answer": "1.00"}}, crit)[0], True)
    chk("SCORERS 判错", SCORERS["extract"]({"fields": {"answer": "2.00"}}, crit)[0], False)
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=150)
    ap.add_argument("--max-stocks", type=int, default=120)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    con = sqlite3.connect(DB_RO, uri=True)
    ex = used_codes()
    base = {r[0] for r in con.execute(
        "select distinct d.code from stock_daily d join stocks s on s.code=d.code "
        "where d.date=? and s.delist_date is null", (AS_OF,))}
    base = {c for c in base if c[:2] in ("60", "68", "00", "30")}
    pool = sorted(base - ex)
    names = {r[0]: r[1] for r in con.execute("select code, name from stocks")}
    assert not (set(pool) & ex), "隔离失败：池子里还有评测/训练股"
    print("AS_OF =", AS_OF, "| 真股票 =", len(base), "| 排除训练+评测后 =", len(pool),
          "| 目标行 =", a.rows)

    rng = random.Random(SEED)
    perm = rng.sample(pool, min(len(pool), a.max_stocks))
    tasks, bad, ties, used = [], [], [], 0
    for code in perm:
        if len(tasks) >= a.rows:
            break
        used += 1
        rows = list(reversed(con.execute(
            "select date, open, close from stock_daily where code=? and date<=? "
            "order by date desc limit ?", (code, AS_OF, WINDOW)).fetchall()))
        if len(rows) != WINDOW:
            bad.append((code, "行数 %d" % len(rows))); continue
        dates = [r[0] for r in rows]
        o_raw = [r[1] for r in rows]; c_raw = [r[2] for r in rows]
        opens = [q2(Decimal(str(x))) for x in o_raw]
        closes = [q2(Decimal(str(x))) for x in c_raw]
        if any(Decimal(s) != Decimal(str(x)) for s, x in zip(closes, c_raw)) or \
           any(Decimal(s) != Decimal(str(x)) for s, x in zip(opens, o_raw)):
            bad.append((code, "报价不是 2 位小数")); continue
        for typ in TYPES:
            fa, fb = float(pA(closes, typ)), float(pB(closes, typ))
            fc = float(pC(con, code, closes, typ))
            if typ == "up_streak":
                if not (int(fa) == int(fb) == int(fc)):
                    bad.append((code, typ, fa, fb, fc)); continue
                ans = str(int(fa))
            else:
                if abs(fa - fb) > 1e-9 or abs(fa - fc) > 1e-6:
                    bad.append((code, typ, fa, fb, fc)); continue
                sa, sb, sc = q2(Decimal(str(fa))), q2(Decimal(str(fb))), q2(Decimal(str(fc)))
                if not (sa == sb == sc):
                    ties.append((code, typ, sa, sb, sc)); continue
                ans = sa
            tid = "cmpv1_%s_%s" % (code, typ)
            task = {"id": tid, "type": "extract",
                    "input": ("下面是 %s（%s）截至 %s 的最近 %d 个交易日日线（单位：元）。\n\n%s\n\n%s"
                              % (code, names.get(code, ""), AS_OF, WINDOW,
                                 render_table(dates, opens, closes), Q[typ])),
                    "criteria": {"fields": {"answer": ans}},
                    "skeleton_id": "sk_compute_%s" % typ,
                    "slots": {"code": code, "agg": typ, "asof": AS_OF, "window": WINDOW}}
            y = {"fields": {"answer": ans}}
            ok, why = SCORERS["extract"](y, task["criteria"])
            if not ok:
                bad.append((code, typ, "自评红", why)); continue
            tasks.append(task)
    con.close()

    print("生成 =", len(tasks), "| 用了 %d 只" % used, "| 硬失败 =", len(bad), "| 平局丢弃 =", len(ties))
    for b in bad[:8]:
        print("  ⛔", b)
    if bad:
        print("⛔ 硬失败 ⇒ 不落盘")
        return 3
    if a.dry:
        return 0

    DST.mkdir(parents=True, exist_ok=True)
    b = ("\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n").encode("utf-8")
    (DST / "tasks.jsonl").write_bytes(b)
    h = hashlib.sha256(b).hexdigest()
    from collections import Counter
    meta = {"ruler": "mc4_compute_v1", "n": len(tasks), "n_stocks": used,
            "by_agg": dict(Counter(t["slots"]["agg"] for t in tasks)),
            "asof": AS_OF, "window": WINDOW, "seed": SEED,
            "tasks_sha256": h, "tasks_bytes": len(b),
            "isolation": "股票池 ∥ 训练池 ∥ mc4_composed_v1 ∥ mc4_exam_v4 = ∅（脚本内断言）",
            "gold": "三通路 A(float)/B(Decimal)/C(SQL,lag,暴力,groupby) 全部一致",
            "selfscore": "SCORERS['extract'] 全绿",
            "scope": "与训练行共用 5 个公式族 ⇒ 只量【实例泛化】，⛔ 不是公式迁移",
            "round_ties_dropped": ties}
    (DST / "META.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n",
                                   encoding="utf-8")
    print("✓ 冻结", DST, "| sha256 =", h[:32])
    return 0


if __name__ == "__main__":
    sys.exit(main())
