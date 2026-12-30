# -*- coding: utf-8 -*-
"""P-1 · 更难 compute 变体的「老师头寸」探针（H1）。

预注册：`docs/research/marathon-20261103/PREREG-HARDER-COMPUTE-HEADROOM-20261107.md`
（⛔ 本件不改任何已有预注册的判据/分母；判据在那份里已写死，本件只执行。）

    python -X utf8 scripts/_s803_harder_compute_teacher_probe_20261107.py --selftest
    python -X utf8 scripts/_s803_harder_compute_teacher_probe_20261107.py --dry
    python -X utf8 scripts/_s803_harder_compute_teacher_probe_20261107.py --go --workers 8

⛔ 产物落 `logs/tmp/_mc4/`，**不进 `evals/frozen/`**、**永不进任何训练语料**。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import random
import sqlite3
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evals"))
sys.path.insert(0, str(REPO / "scripts"))

from run import SCORERS                                        # noqa: E402
from _quiet_hours import gate, peak_now                        # noqa: E402
import mc4_compute_teacher_20261103 as TT                      # noqa: E402  ⭐ 复用同一条 API 通路

# ── 冻结件（只读导入，⛔ 不改）─────────────────────────────────
_spec = importlib.util.spec_from_file_location(
    "cmpv1_builder", REPO / "scripts/mc4_compute_eval_20261103.py")
B = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(B)

DB_RO = B.DB_RO
AS_OF = B.AS_OF
TYPES = B.TYPES
Q = B.Q
q2 = B.q2
pA, pB, pC, render_table, used_codes = B.pA, B.pB, B.pC, B.render_table, B.used_codes

# ── 本件写死的参数（与预注册逐条对应）──────────────────────────
WINDOWS = (20, 60, 120)        # 20 = 仪器自检臂
N_CODES = 40                   # 每格 n
SEED = 20261107                # ⛔ 与训练 20261103 / 冻结面 20261104 不同
OUT = REPO / "logs/tmp/_mc4/s803_harder_compute_teacher.json"
TASKS_OUT = REPO / "logs/tmp/_mc4/s803_harder_compute_tasks.jsonl"

# 预注册 §3.1（写死）
SAT_MIN = 39                   # ≥39/40 ⇒ 饱和
BAND_LO, BAND_HI = 16, 36      # 16–36/40 ⇒ 带内
UNDEC = (37, 38)               # 不可判定 ⇒ 预声明 +40 扩展
HARD_MAX = 15                  # ≤15/40 ⇒ 过难
GA_MIN = 38                    # G-a：W=20 五格合计 ≥38/40


def subst_w(text: str, w: int) -> str:
    """把 `Q` 里写死的字面量 20 换成 w；w==20 时必须是**恒等**（预注册订正节）。"""
    return text.replace("20", str(w))


def verdict(okn: int, n: int) -> str:
    if okn >= SAT_MIN:
        return "饱和"
    if BAND_LO <= okn <= BAND_HI:
        return "带内"
    if okn in UNDEC:
        return "不可判定"
    if okn <= HARD_MAX:
        return "过难"
    return "⛔未定义(不该出现)"


def pC2(con, code, closes, typ, w: int):
    """`pC` 的参数化版本（冻结件的 pC 读模块级 WINDOW；⛔ 不改冻结件）。

    ⚠ `closes` 必须传进来：pC 对 max_dd / up_streak 只吃这个参数，不吃 SQL。
    """
    old = B.WINDOW
    try:
        B.WINDOW = w
        return pC(con, code, closes, typ)
    finally:
        B.WINDOW = old


def frozen_codes() -> set:
    out = set()
    p = REPO / "evals/frozen/mc4_compute_v1/tasks.jsonl"
    for ln in p.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            out.add(json.loads(ln)["slots"]["code"])
    return out


def build_pool(con) -> tuple[list[str], dict]:
    """隔离池：∥ 训练池 ∥ composed ∥ exam_v4 ∥ 冻结面 = ∅；且每只 ≥ max(WINDOWS) 行。"""
    ex = used_codes()
    fz = frozen_codes()
    base = {r[0] for r in con.execute(
        "select distinct d.code from stock_daily d join stocks s on s.code=d.code "
        "where d.date=? and s.delist_date is null", (AS_OF,))}
    base = {c for c in base if c[:2] in ("60", "68", "00", "30")}
    pool = sorted(base - ex - fz)
    # 每只必须有 ≥120 行（否则换码，⛔ 不补零）
    enough = []
    for c in pool:
        n = con.execute("select count(*) from stock_daily where code=? and date<=?",
                        (c, AS_OF)).fetchone()[0]
        if n >= max(WINDOWS):
            enough.append(c)
    info = {"base": len(base), "excluded_used": len(ex), "excluded_frozen": len(fz),
            "pool_after_exclusion": len(pool), "pool_with_ge120": len(enough),
            "n_all_codes": None, "expected_leak": None}
    # 期望泄漏数（预注册 §2.4 要求同屏报）
    n_all = con.execute("select count(distinct code) from stock_daily where date<=?",
                        (AS_OF,)).fetchone()[0]
    info["n_all_codes"] = n_all
    info["expected_leak"] = N_CODES * len(fz) / max(n_all, 1)
    return enough, info


def rows_for(con, code, w: int):
    rows = list(reversed(con.execute(
        "select date, open, close from stock_daily where code=? and date<=? "
        "order by date desc limit ?", (code, AS_OF, w)).fetchall()))
    if len(rows) != w:
        return None
    return rows


def gold(con, code, closes, typ, w):
    """三通路；⛔ 任一不等 ⇒ 丢行。返回 (ans, why_dropped)。"""
    fa, fb = float(pA(closes, typ)), float(pB(closes, typ))
    fc = pC2(con, code, closes, typ, w)
    if typ == "up_streak":
        if int(fa) == int(fb) == int(fc):
            return str(int(fa)), None
        return None, ("up_streak 三通路不等", fa, fb, fc)
    if abs(fa - fb) > 1e-9 or abs(fa - fc) > 1e-6:
        return None, ("三通路超出容差", fa, fb, fc)
    sa, sb, sc = q2(Decimal(str(fa))), q2(Decimal(str(fb))), q2(Decimal(str(fc)))
    if not (sa == sb == sc):
        return None, ("平局(四舍五入后不等)", sa, sb, sc)
    return sa, None


def code_tasks(con, code, names):
    """单只码的 15 道题（3 窗口 × 5 族）。任一格丢行 ⇒ 整只码作废（见下方抽样规则）。"""
    tasks, dropped = [], []
    if True:
        for w in WINDOWS:
            rows = rows_for(con, code, w)
            if rows is None:
                dropped.append((code, w, "行数不足")); continue
            dates = [r[0] for r in rows]
            opens = [q2(Decimal(str(r[1]))) for r in rows]
            closes = [q2(Decimal(str(r[2]))) for r in rows]
            if any(Decimal(s) != Decimal(str(x)) for s, x in zip(closes, [r[2] for r in rows])):
                dropped.append((code, w, "收盘价不是 2 位小数")); continue
            tbl = render_table(dates, opens, closes)
            for typ in TYPES:
                ans, bad = gold(con, code, closes, typ, w)
                if ans is None:
                    dropped.append((code, w, typ) + bad); continue
                tid = "s803_w%d_%s_%s" % (w, code, typ)
                input_ = ("下面是 %s（%s）截至 %s 的最近 %d 个交易日日线（单位：元）。\n\n%s\n\n%s"
                          % (code, names.get(code, ""), AS_OF, w, tbl, subst_w(Q[typ], w)))
                task = {"id": tid, "type": "extract", "input": input_,
                        "criteria": {"fields": {"answer": ans}},
                        "skeleton_id": "sk_compute_%s" % typ,
                        "slots": {"code": code, "agg": typ, "asof": AS_OF, "window": w}}
                ok, why = SCORERS["extract"]({"fields": {"answer": ans}}, task["criteria"])
                if not ok:
                    dropped.append((code, w, typ, "自评红", why)); continue
                tasks.append(task)
    return tasks, dropped


def make_tasks(con, codes, names):
    """⭐ 抽样规则（预注册 §3.0 G-c 的操作化）：**整只码丢弃**。

    任一只码在任一 (窗口, 族) 上金标三通路不一致（平局等）⇒ **整只码的 15 道全部丢掉**，
    顺延到池里的下一只。理由：若只丢那一格，各格的码集就不再相同 ⇒
    「同一批码跨三窗口」这个 within-code 对照会静默失效（准则 17：半个修复）。
    ⛔ 该规则在抽样时**盲**执行，不看老师的答案。
    """
    tasks, dropped, tried = [], [], 0
    for code in codes:
        tried += 1
        t, d = code_tasks(con, code, names)
        if d:
            dropped.extend([(code,)] + d)
            continue
        tasks.extend(t)
        if len(tasks) >= N_CODES * len(WINDOWS) * len(TYPES):
            break
    return tasks, dropped, tried


# ─────────────────────────── 自证 ───────────────────────────
def selftest() -> int:
    bad = 0

    def chk(name, got, want):
        nonlocal bad
        ok = (got == want)
        bad += 0 if ok else 1
        print("  %-58s got=%-12s want=%-12s %s"
              % (name, str(got)[:12], str(want)[:12], "OK" if ok else "⛔FAIL"))

    print("── 1. subst_w 在 W=20 上必须是恒等（这是「冻结题面没被偷偷改」的证明）")
    for t in TYPES:
        chk("subst_w(Q[%s],20)==Q[%s]" % (t, t), subst_w(Q[t], 20), Q[t])

    print("── 2. subst_w 双向：W=60 后 20 归零、60 计数对得上")
    for t in TYPES:
        s = subst_w(Q[t], 60)
        chk("Q[%s] 不含 '20'" % t, ("20" in s), False)
        chk("Q[%s] '60' 计数 == 原 '20' 计数" % t,
            s.count("60"), Q[t].count("20"))

    print("── 3. 手算金标（⛔ 不照抄输出；5 个数手工可验）")
    cl = ["10.00", "11.00", "12.00", "11.00", "13.00"]
    chk("avg_close 57/5", q2(Decimal(str(pA(cl, "avg_close")))), "11.40")
    chk("med_close", q2(Decimal(str(pA(cl, "med_close")))), "11.00")
    chk("max_drop", q2(Decimal(str(pA(cl, "max_drop")))), "-8.33")
    chk("up_streak", pA(cl, "up_streak"), 2)
    chk("max_dd", q2(Decimal(str(pA(cl, "max_dd")))), "8.33")

    print("── 4. pC2(W=20) 必须与冻结的 pC 逐题相同（金标没换成另一个实现）")
    con = sqlite3.connect(DB_RO, uri=True)
    try:
        pool, info = build_pool(con)
        print("     pool=%d · expected_leak=%.3f" % (info["pool_with_ge120"], info["expected_leak"]))
        c0 = pool[0]
        r20 = rows_for(con, c0, 20)
        closes20 = [q2(Decimal(str(x[2]))) for x in r20]
        same = 0
        tot = 0
        for t in TYPES:
            tot += 1
            a = pC(con, c0, closes20, t)
            b = pC2(con, c0, closes20, t, 20)
            if t == "up_streak":
                same += int(int(a) == int(b))
            else:
                same += int(abs(float(a) - float(b)) <= 1e-9)
        chk("pC2(W=20) == pC 的族数", same, tot)

        print("── 5. 隔离：池 ∥ 训练 ∥ composed ∥ exam_v4 ∥ 冻结面 = ∅")
        ex = used_codes(); fz = frozen_codes()
        chk("池 ∩ (训练∪composed∪exam_v4)", len(set(pool) & ex), 0)
        chk("池 ∩ 冻结面", len(set(pool) & fz), 0)

        print("── 6. 已知坏样本：判分器必须红（证明它真的会红）")
        chk("SCORERS 接受正确值", SCORERS["extract"]({"fields": {"answer": "11.40"}},
                                                    {"fields": {"answer": "11.40"}})[0], True)
        chk("SCORERS 拒绝差 0.01", SCORERS["extract"]({"fields": {"answer": "11.41"}},
                                                     {"fields": {"answer": "11.40"}})[0], False)
        # ⚠ 实测：`_norm` 会把 11.4 与 "11.40" 归一 ⇒ 数字型**会被接受**。
        #   这是判分器的设计（归一后精确匹配），⛔ 不是缺陷；断言按实情写。
        chk("SCORERS 接受数字型 11.4（_norm 归一，属设计）",
            SCORERS["extract"]({"fields": {"answer": 11.4}},
                               {"fields": {"answer": "11.40"}})[0], True)
        # ⭐ 真正的「放松方向」检查：default-deny 的多余字段
        chk("SCORERS 拒绝多余字段（default-deny）",
            SCORERS["extract"]({"fields": {"answer": "11.40", "x": 1}},
                               {"fields": {"answer": "11.40"}})[0], False)
        n_c0 = con.execute("select count(*) from stock_daily where code=? and date<=?",
                           (c0, AS_OF)).fetchone()[0]
        chk("行数不足的码被拒（要 %d 行、只有 %d 行）" % (n_c0 + 1, n_c0),
            rows_for(con, c0, n_c0 + 1) is None, True)

        print("── 7. 判定带：五个边界**双侧**夹逼")
        cases = [(40, "饱和"), (39, "饱和"), (38, "不可判定"), (37, "不可判定"),
                 (36, "带内"), (16, "带内"), (15, "过难"), (0, "过难")]
        for n_ok, want in cases:
            chk("verdict(%d/40)" % n_ok, verdict(n_ok, 40), want)
        print("── 7b. 带内上沿外一格必须**不是**「带内」（放松方向也要红）")
        chk("verdict(37/40) != 带内", verdict(37, 40) != "带内", True)
        chk("verdict(15/40) != 带内", verdict(15, 40) != "带内", True)

        print("── 8. 全量建题（不落盘）：格数 / 题数 / 金标自评")
        names = {r[0]: r[1] for r in con.execute("select code, name from stocks")}
        perm = random.Random(SEED).sample(pool, len(pool))
        tasks, dropped, tried = make_tasks(con, perm, names)
        print("     试了 %d 只码，丢了 %d 只，接受 %d 只"
              % (tried, len([d for d in dropped if len(d) == 1]), tried -
                 len([d for d in dropped if len(d) == 1])))
        for d in dropped[:6]:
            print("       ⛔", d)
        chk("题数", len(tasks), N_CODES * len(WINDOWS) * len(TYPES))
        chk("代码数 == 40 且三窗口同码集",
            len({t["slots"]["code"] for t in tasks}), N_CODES)
        cnt = Counter((t["slots"]["agg"], t["slots"]["window"]) for t in tasks)
        chk("格数", len(cnt), len(TYPES) * len(WINDOWS))
        chk("每格 n", sorted(set(cnt.values())), [N_CODES])
        chk("W=20 那 3 题题头写 20", all(
            "最近 20 个交易日" in t["input"] for t in tasks if t["slots"]["window"] == 20), True)
        import re as _re
        # ⚠ "120 个交易日" 里**含**子串 "20 个交易日" ⇒ 必须用左边界断言（准则 22）
        chk("W=120 题头写 120 且无独立 '20 个交易日'", all(
            ("最近 120 个交易日" in t["input"])
            and (_re.search(r"(?<!\d)20 个交易日", t["input"]) is None)
            for t in tasks if t["slots"]["window"] == 120), True)
        chk("表格行数 == W+2",
            all(t["input"].count("\n| ") == t["slots"]["window"] + 1 for t in tasks), True)
        chk("id 唯一", len({t["id"] for t in tasks}), len(tasks))
        chk("产物不进 evals/frozen", "evals/frozen" in str(TASKS_OUT), False)
    finally:
        con.close()

    print()
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过")
    return 0 if bad == 0 else 1


# ─────────────────────────── 主流程 ───────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    con = sqlite3.connect(DB_RO, uri=True)
    try:
        pool, info = build_pool(con)
        names = {r[0]: r[1] for r in con.execute("select code, name from stocks")}
        perm = random.Random(SEED).sample(pool, len(pool))
        tasks, dropped, tried = make_tasks(con, perm, names)
    finally:
        con.close()

    print("隔离：base=%d · 排除(训练/composed/exam_v4)=%d · 排除(冻结面)=%d "
          "⇒ 池=%d（其中 ≥120 行 %d）"
          % (info["base"], info["excluded_used"], info["excluded_frozen"],
             info["pool_after_exclusion"], info["pool_with_ge120"]))
    print("⭐ 期望泄漏数 = %d × %d / %d = %.3f  （≪1 才说明隔离真起了作用）"
          % (N_CODES, len(frozen_codes()), info["n_all_codes"], info["expected_leak"]))
    n_drop_codes = len([d for d in dropped if len(d) == 1])
    print("题数 = %d · 试码 %d 只 · 整只丢弃 %d 只 · 金标丢行 %d 条"
          % (len(tasks), tried, n_drop_codes, len(dropped) - n_drop_codes))
    for d in dropped[:12]:
        print("  ⛔", d)
    if len(tasks) != N_CODES * len(WINDOWS) * len(TYPES):
        print("⛔ 题数不足 ⇒ 不跑")
        return 3

    TASKS_OUT.parent.mkdir(parents=True, exist_ok=True)
    TASKS_OUT.write_text("\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n",
                         encoding="utf-8")
    print("→", TASKS_OUT)
    if a.dry or not a.go:
        print("（--dry / 未给 --go ⇒ 不调 API）")
        return 0

    key = TT._key()
    print("key_len =", len(key), " (⛔ 不打印值)")
    if not key:
        return 2
    pk = peak_now()
    print("peak_now =", pk)
    if gate(allow_peak=False, calls=len(tasks), who="s803_harder_compute") is not None:
        print("⛔ 静默时段闸拒绝 —— 不跑")
        return 2

    def one(t):
        r = TT.one(t, key)
        raw = r.get("raw") or ""
        i = raw.find("{")
        r["text_before_json"] = bool(i > 0)          # 预注册 §2.6 的混淆项字段
        r["window"] = t["slots"]["window"]
        return r

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        recs = list(ex.map(one, tasks))

    # ── 15 格 ──
    cells = {}
    for r in recs:
        k = (r["agg"], r["window"])
        d = cells.setdefault(k, [0, 0])
        d[0] += 1
        d[1] += 1 if r.get("ok") is True else 0
    print("\n══ 15 格（预注册 §3.1）══")
    print("%-10s %5s %8s %8s %-10s" % ("族", "W", "对", "总", "判定"))
    for typ in TYPES:
        for w in WINDOWS:
            c, o = cells[(typ, w)]
            print("%-10s %5d %8d %8d %-10s" % (typ, w, o, c, verdict(o, c)))

    # ── 仪器闸 G-a ──
    ga_o = sum(cells[(t, 20)][1] for t in TYPES)
    ga_n = sum(cells[(t, 20)][0] for t in TYPES)
    print("\nG-a（W=20 五格合计 ≥%d/%d）：%d/%d ⇒ %s"
          % (GA_MIN, ga_n, ga_o, ga_n, "绿" if ga_o >= GA_MIN else "⛔红 ⇒ 不出判决"))

    band = [(t, w, cells[(t, w)][1], cells[(t, w)][0]) for t in TYPES for w in WINDOWS
            if verdict(cells[(t, w)][1], cells[(t, w)][0]) == "带内"]
    all_sat = all(verdict(cells[(t, w)][1], cells[(t, w)][0]) == "饱和"
                  for t in TYPES for w in WINDOWS)
    if ga_o < GA_MIN:
        main_v = "⛔ 仪器闸红 ⇒ 判不了"
    elif band:
        main_v = "H1 成立（%d 格带内）" % len(band)
    elif all_sat:
        main_v = "H1 否决（15 格全饱和）"
    else:
        main_v = "判不了（无带内格，但非全饱和）"
    print("主判：", main_v)
    for b in band:
        print("   带内：", b)

    out = {"meta": {"probe": "s803_harder_compute_teacher", "model": TT.MODEL,
                    "max_tokens": TT.MAXTOK, "temperature": 0.0, "n": len(recs),
                    "windows": list(WINDOWS), "n_codes": N_CODES, "seed": SEED,
                    "asof": AS_OF, "peak_now": pk, "gated": True,
                    "isolation_expected_leak": info["expected_leak"],
                    "prereg": "docs/research/marathon-20261103/"
                              "PREREG-HARDER-COMPUTE-HEADROOM-20261107.md",
                    "gate_ga": {"ok": ga_o, "n": ga_n, "min": GA_MIN,
                                "green": ga_o >= GA_MIN},
                    "main_verdict": main_v},
           "cells": {"%s@W%d" % k: {"ok": v[1], "n": v[0], "verdict": verdict(v[1], v[0])}
                     for k, v in cells.items()},
           "recs": recs}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("→", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
