# -*- coding: utf-8 -*-
"""`mc4_composed_v1` —— 复合面：调工具 → 读返回表 → 算 → 答。

预注册：`docs/research/marathon-20261103/PREREG-COMPOSED-FACE-20261103.md`
⛔ 本文件是**新文件**；不改 `evals/run.py` / `evals/frozen/**` / 训练器。

用法
----
    "$PYV" -X utf8 scripts/mc4_composed_eval_20261103.py gen --n 200 --asof 2026-11-02
    "$PYV" -X utf8 scripts/mc4_composed_eval_20261103.py selftest
    "$PYV" -X utf8 scripts/mc4_composed_eval_20261103.py show --limit 3

三条硬规矩（写进代码而不只是写进文档）
------------------------------------
① **金标从工具自己的返回算**（准则 32：量到的那一份 = 写下的那一份），
   再用**只读 SQL** 独立复算一遍，**逐条相等**才允许落盘（取值闸 ③）。
② `end_date` 由**本脚本注入**，⛔ 不依赖工具的 `today()` 默认值（否则金标会随时间漂）。
③ 判分器的已知坏样本必须**当场变红**（准则 10），`selftest` 里贴出那次运行。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import sqlite3
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / "evals/frozen/mc4_composed_v1"
DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
DB_RO = "file:" + DB + "?mode=ro"          # ⚠ Windows 三斜杠在此由 file: 前缀 + 绝对路径满足
SEED = 20261103
WINDOW = 20
TOL = 0.01


# ─────────────────────────── 金标（从【工具返回】算） ───────────────────────────
def gold_from_rows(rows: list) -> dict:
    """⛔ 只允许读 `data` 里的现成字段；⛔ 不许用 change_5d/change_20d（那是抄）。"""
    closes = [r["close"] for r in rows]
    hi = max(range(len(closes)), key=lambda i: closes[i])
    n_up = sum(1 for r in rows if r["close"] > r["open"])
    mx, mn = max(closes), min(closes)
    return {
        "C1": rows[hi]["date"],                       # 收盘价最高那天
        "C2": n_up,                                   # close > open 的天数
        "C3": round((mx - mn) / mn * 100.0, 2),       # (最高收盘-最低收盘)/最低收盘*100
    }


def gold_from_sql(code: str, asof: str, window: int = WINDOW) -> dict:
    """独立复算通路（只读）。⛔ 不 import 上面那个函数，故意各算各的。"""
    con = sqlite3.connect(DB_RO, uri=True)
    try:
        rows = con.execute(
            "select date,open,close from stock_daily where code=? and date<=? "
            "order by date desc limit ?", (code, asof, window)).fetchall()
    finally:
        con.close()
    rows = list(reversed(rows))
    closes = [r[2] for r in rows]
    hi = max(range(len(closes)), key=lambda i: closes[i])
    mx, mn = max(closes), min(closes)
    return {
        "C1": rows[hi][0],
        "C2": sum(1 for r in rows if r[2] > r[1]),
        "C3": round((mx - mn) / mn * 100.0, 2),
    }


# ─────────────────────────── 判分 ───────────────────────────
def score(answer, gold, typ: str) -> tuple[bool, str]:
    if answer is None:
        return False, "未给出 answer"
    if typ == "C1":
        got = str(answer).strip()
        return (got == gold, "日期 %s vs 金标 %s" % (got, gold))
    if typ == "C2":
        try:
            got = int(answer)
        except (TypeError, ValueError):
            return False, "不是整数: %r" % (answer,)
        return (got == gold, "计数 %d vs 金标 %d" % (got, gold))
    # C3
    try:
        got = float(answer)
    except (TypeError, ValueError):
        return False, "不是数字: %r" % (answer,)
    return (abs(got - gold) <= TOL, "%.4f vs 金标 %.4f (tol %.2f)" % (got, gold, TOL))


QUESTIONS = {
    "C1": "这 20 个交易日中，**收盘价最高**的是哪一天？",
    "C2": "这 20 个交易日中，**收盘价严格高于开盘价**的有几天？",
    "C3": ("这 20 个交易日中，(最高收盘价 − 最低收盘价) / 最低收盘价 × 100 等于多少？"
           "保留 2 位小数。"),
}
ANSWER_SHAPE = {"C1": '"YYYY-MM-DD"', "C2": "整数", "C3": "保留 2 位小数的数"}


def build_prompt(name: str, code: str, typ: str, asof: str) -> str:
    """第 1 轮题面。契约逐字写死 —— 缺契约的题面在四族三诊里算尺子缺陷。"""
    return (
        "你是 FinAgent 的机械任务执行器。**只输出一个 JSON 对象**："
        "不要解释、不要客套、不要 markdown 代码围栏、不要在 JSON 前后加任何字。\n\n"
        "股票：%s（%s）\n"
        "数据截至：%s（你只需调用工具，结束日期由执行端固定）\n"
        "可用工具：query_market_data(symbol, days) —— 查询日线 OHLCV，返回 data 列表。\n\n"
        "**第 1 步**：调用 query_market_data 查询该股票最近 %d 个交易日的日线。\n"
        "输出契约（必须严格遵守）：{\"tool\": \"<工具名>\", \"args\": {<参数名>: <值>}}\n\n"
        "拿到工具结果后，执行端会再问你：\n%s\n"
        "**第 2 步**输出契约（必须严格遵守）：{\"answer\": %s}\n"
        % (name, code, asof, WINDOW, QUESTIONS[typ], ANSWER_SHAPE[typ])
    )


def followup_prompt(typ: str) -> str:
    return ("%s\n只输出 {\"answer\": %s}，不要别的字。" % (QUESTIONS[typ], ANSWER_SHAPE[typ]))


# ─────────────────────────── gen ───────────────────────────
def _universe(asof: str) -> list:
    con = sqlite3.connect(DB_RO, uri=True)
    try:
        codes = [r[0] for r in con.execute(
            "select distinct code from stock_daily where date=?", (asof,))]
        ok = []
        for c in codes:
            n = con.execute("select count(*) from stock_daily where code=? and date<=?",
                            (c, asof)).fetchone()[0]
            if n >= WINDOW:
                ok.append(c)
    finally:
        con.close()
    return sorted(ok)


def cmd_gen(a) -> int:
    sys.path.insert(0, str(REPO))
    from datetime import date
    from src.agent.tools.market_query import query_market_data

    uni = _universe(a.asof)
    print("universe(%s) = %d" % (a.asof, len(uni)))
    if len(uni) < a.n:
        print("⛔ universe 不够", flush=True)
        return 2
    rng = random.Random(SEED)
    pick = rng.sample(uni, a.n)
    pick.sort()

    d = date.fromisoformat(a.asof)
    tasks, golds, mism = [], [], 0
    for code in pick:
        r = query_market_data(code, days=WINDOW, end_date=d)   # ⭐ 金标来源 = 工具本身
        rows = r.get("data") or []
        if len(rows) != WINDOW:
            continue
        g = gold_from_rows(rows)
        g2 = gold_from_sql(code, a.asof)                        # ⭐ 独立复算（取值闸③）
        if g != g2:
            mism += 1
            print("⛔ 不通路不等 %s: tool=%s sql=%s" % (code, g, g2))
            if mism > 3:
                return 3
            continue
        name = r.get("name") or ""
        for typ in ("C1", "C2", "C3"):
            tid = "cmp_%s_%s" % (typ.lower(), code)
            tasks.append({"id": tid, "type": typ, "symbol": code, "name": name,
                          "asof": a.asof, "prompt": build_prompt(name, code, typ, a.asof),
                          "followup": followup_prompt(typ)})
            golds.append({"id": tid, "typ": typ, "gold": g[typ]})
    if mism:
        print("⛔ 有 %d 条通路不等 ⇒ 不落盘" % mism, flush=True)
        return 3
    if not tasks:
        print("⛔ 一条都没生成")
        return 2

    OUT.mkdir(parents=True, exist_ok=True)
    tb = ("\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n").encode("utf-8")
    gb = ("\n".join(json.dumps(g, ensure_ascii=False) for g in golds) + "\n").encode("utf-8")
    (OUT / "tasks.jsonl").write_bytes(tb)
    (OUT / "gold.jsonl").write_bytes(gb)
    meta = {
        "ruler": "mc4_composed_v1", "asof": a.asof, "window": WINDOW, "seed": SEED,
        "n_tasks": len(tasks), "n_stocks": len(tasks) // 3, "tol": TOL,
        "tool": "query_market_data(symbol, days=20) + end_date 注入",
        "gold_source": "工具返回（query_market_data.data），并用只读 SQL 逐条对拍",
        "sha256_tasks": hashlib.sha256(tb).hexdigest(),
        "sha256_gold": hashlib.sha256(gb).hexdigest(),
        "prereg": "docs/research/marathon-20261103/PREREG-COMPOSED-FACE-20261103.md",
        "db": DB,
    }
    (OUT / "META.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n",
                                   encoding="utf-8")
    print("✓ %d 题 / %d 股（三条通路全部相等，0 条不等）" % (len(tasks), len(tasks) // 3))
    print("  tasks sha256 =", meta["sha256_tasks"][:32])
    return 0


# ─────────────────────────── selftest（准则 10） ───────────────────────────
def _fixture_rows():
    return [
        {"date": "2026-10-01", "open": 10.0, "close": 11.0},
        {"date": "2026-10-02", "open": 12.0, "close": 11.5},
        {"date": "2026-10-03", "open": 11.0, "close": 13.0},
    ]


def cmd_selftest(a) -> int:
    rows = _fixture_rows()
    g = gold_from_rows(rows)
    print("夹具金标 =", g)
    bad = 0
    cases = [
        ("C1 正确", score(g["C1"], g["C1"], "C1")[0], True),
        ("C1 错一天", score("2026-10-02", g["C1"], "C1")[0], False),
        ("C2 正确", score(g["C2"], g["C2"], "C2")[0], True),
        ("C2 差一", score(g["C2"] + 1, g["C2"], "C2")[0], False),
        ("C3 正确", score(g["C3"], g["C3"], "C3")[0], True),
        ("C3 差 0.02", score(g["C3"] + 0.02, g["C3"], "C3")[0], False),
        ("C3 容差内 +0.005", score(g["C3"] + 0.005, g["C3"], "C3")[0], True),
        ("answer 缺失", score(None, g["C1"], "C1")[0], False),
        ("answer 非数字", score("abc", g["C3"], "C3")[0], False),
    ]
    for name, got, want in cases:
        ok = (got is want)
        bad += 0 if ok else 1
        print("  %-20s got=%-5s want=%-5s %s" % (name, got, want, "OK" if ok else "⛔FAIL"))
    # 断言金标本身：夹具的 C1 必须是 10-03，C2 必须是 2，C3 必须是 (13-11)/11*100
    exp_c1, exp_c2 = "2026-10-03", 2
    exp_c3 = round((13.0 - 11.0) / 11.0 * 100, 2)
    for name, got, want in (("夹具 C1", g["C1"], exp_c1), ("夹具 C2", g["C2"], exp_c2),
                            ("夹具 C3", g["C3"], exp_c3)):
        ok = (got == want)
        bad += 0 if ok else 1
        print("  %-20s got=%-12s want=%-12s %s" % (name, got, want, "OK" if ok else "⛔FAIL"))
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过（已知坏样本确实变红）")
    return 0 if bad == 0 else 1


def cmd_show(a) -> int:
    t = [json.loads(x) for x in (OUT / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    g = {json.loads(x)["id"]: json.loads(x) for x in
         (OUT / "gold.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()}
    for x in t[:a.limit]:
        print("─" * 70)
        print(x["id"], "|", x["name"], x["symbol"])
        print(x["prompt"])
        print("金标 =", g[x["id"]]["gold"])
    print("总题数 =", len(t))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("gen"); p.add_argument("--n", type=int, default=200)
    p.add_argument("--asof", default="2026-11-02"); p.set_defaults(fn=cmd_gen)
    p = sub.add_parser("selftest"); p.set_defaults(fn=cmd_selftest)
    p = sub.add_parser("show"); p.add_argument("--limit", type=int, default=3)
    p.set_defaults(fn=cmd_show)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
