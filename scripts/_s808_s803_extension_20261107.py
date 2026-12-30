# -*- coding: utf-8 -*-
"""P-1 §3.1 预声明的 **+40 扩展**：只给「不可判定」的格补题，累计 n=80 再判一次。

预注册 `PREREG-HARDER-COMPUTE-HEADROOM-20261107.md` §3.1：
    「不可判定 37–38 / 40 ⇒ 预声明扩展：该格再补 40 题（累计 80），按同一规则重判」

⛔ 本件**不改**任何阈值/分母规则；只把 §3.1 已经写好的扩展执行出来。
⛔ 补的码**顺延**主跑的确定性排列（⛔ 不挑码）；补齐后按同一比例表重判。

    python -X utf8 scripts/_s808_s803_extension_20261107.py --selftest
    python -X utf8 scripts/_s808_s803_extension_20261107.py --go
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evals"))
sys.path.insert(0, str(REPO / "scripts"))

from _quiet_hours import gate, peak_now                             # noqa: E402
import mc4_compute_teacher_20261103 as TT                           # noqa: E402
import _s803_harder_compute_teacher_probe_20261107 as S             # noqa: E402
from _s807_cap_repair_20261107 import verdict_n                     # noqa: E402

ART = REPO / "logs/tmp/_mc4/s803_harder_compute_teacher_caprepaired.json"
TASKS = REPO / "logs/tmp/_mc4/s803_harder_compute_tasks.jsonl"
EXT_TASKS = REPO / "logs/tmp/_mc4/s803_extension_tasks.jsonl"
OUT = REPO / "logs/tmp/_mc4/s803_harder_compute_teacher_ext80.json"
N_EXT = 40
TARGETS = (("med_close", 60), ("max_drop", 120))


def plan():
    """返回 (perm, start_idx, cells_needing_extension)。"""
    art = json.loads(ART.read_text(encoding="utf-8"))
    cells = {}
    for r in art["recs"]:
        d = cells.setdefault((r["agg"], r["window"]), [0, 0])
        d[0] += 1
        d[1] += 1 if r.get("ok") is True else 0
    need = sorted(k for k, v in cells.items() if verdict_n(v[1], v[0]) == "不可判定")
    used = []
    for ln in TASKS.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            c = json.loads(ln)["slots"]["code"]
            if c not in used:
                used.append(c)
    con = sqlite3.connect(S.DB_RO, uri=True)
    try:
        pool, info = S.build_pool(con)
    finally:
        con.close()
    perm = random.Random(S.SEED).sample(pool, len(pool))
    idx = {c: i for i, c in enumerate(perm)}
    start = max(idx[c] for c in used) + 1
    return perm, start, need, used, info


def build(need, perm, start):
    con = sqlite3.connect(S.DB_RO, uri=True)
    try:
        names = {r[0]: r[1] for r in con.execute("select code, name from stocks")}
        tasks, got, tried = [], 0, 0
        for code in perm[start:]:
            if got >= N_EXT:
                break
            tried += 1
            ts, dropped = S.code_tasks(con, code, names)
            want = [t for t in ts if (t["slots"]["agg"], t["slots"]["window"]) in need]
            if len(want) != len(need):
                continue
            for t in want:
                t["id"] = "x80_" + t["id"]
                t["slots"]["ext"] = True
            tasks.extend(want)
            got += 1
    finally:
        con.close()
    return tasks, got, tried


def selftest() -> int:
    bad = 0

    def chk(name, got, want):
        nonlocal bad
        ok = (got == want)
        bad += 0 if ok else 1
        print("  %-52s got=%-16s want=%-16s %s"
              % (name, str(got)[:16], str(want)[:16], "OK" if ok else "⛔FAIL"))

    perm, start, need, used, info = plan()
    print("  需扩展的格 =", need, "| 主跑码 %d 只 | 顺延起点 idx=%d" % (len(used), start))
    chk("主跑码数", len(used), S.N_CODES)
    chk("顺延起点在排列内", 0 < start < len(perm), True)
    chk("顺延不与主跑码重叠", len(set(perm[start:]) & set(used)), 0)

    tasks, got, tried = build(need, perm, start)
    chk("扩展码数", got, N_EXT)
    chk("扩展题数", len(tasks), N_EXT * len(need))
    chk("只含目标格", sorted({(t["slots"]["agg"], t["slots"]["window"]) for t in tasks}),
        sorted(need))
    chk("扩展码与主跑码不重叠",
        len({t["slots"]["code"] for t in tasks} & set(used)), 0)
    chk("金标自评全绿",
        sum(S.SCORERS["extract"]({"fields": {"answer": t["criteria"]["fields"]["answer"]}},
                                 t["criteria"])[0] for t in tasks), len(tasks))
    print("  —— n=80 的边界（比例表）双向 ——")
    for n_ok, want in [(80, "饱和"), (78, "饱和"), (77, "不可判定"), (73, "不可判定"),
                       (72, "带内"), (32, "带内"), (31, "过难")]:
        chk("verdict_n(%d/80)" % n_ok, verdict_n(n_ok, 80), want)
    chk("verdict_n(73/80) 不是带内", verdict_n(73, 80) != "带内", True)
    print()
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    perm, start, need, used, info = plan()
    print("需扩展的格 =", need)
    if not need:
        print("没有不可判定的格 ⇒ 不需要扩展")
        return 0
    tasks, got, tried = build(need, perm, start)
    print("扩展：码 %d 只（试 %d）· 题 %d" % (got, tried, len(tasks)))
    EXT_TASKS.write_text("\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n",
                         encoding="utf-8")
    if not a.go:
        print("→", EXT_TASKS, "（未给 --go ⇒ 不调 API）")
        return 0

    key = TT._key()
    if not key:
        return 2
    pk = peak_now()
    print("peak_now =", pk)
    if gate(allow_peak=False, calls=len(tasks), who="s808_s803_ext") is not None:
        print("⛔ 静默时段闸拒绝 —— 不跑")
        return 2

    def one(t):
        r = TT.one(t, key)
        r["window"] = t["slots"]["window"]
        r["ext"] = True
        return r

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        recs = list(ex.map(one, tasks))

    art = json.loads(ART.read_text(encoding="utf-8"))
    merged = art["recs"] + recs
    cells = {}
    for r in merged:
        d = cells.setdefault((r["agg"], r["window"]), [0, 0])
        d[0] += 1
        d[1] += 1 if r.get("ok") is True else 0

    print("\n══ 扩展后 15 格（n=80 for 被扩展的两格）══")
    for agg in S.TYPES:
        row = []
        for w in S.WINDOWS:
            c, o = cells[(agg, w)]
            row.append("W%-3d %2d/%-2d %s" % (w, o, c, verdict_n(o, c)))
        print("  %-10s %s" % (agg, " | ".join(row)))

    still = [r for r in recs if r.get("finish_reason") == "length"]
    if still:
        print("⚠ 扩展里仍截断 %d 道：%s" % (len(still), [r["id"] for r in still]))

    band = [(k, v) for k, v in cells.items() if verdict_n(v[1], v[0]) == "带内"]
    undec = [(k, v) for k, v in cells.items() if verdict_n(v[1], v[0]) == "不可判定"]
    all_sat = all(verdict_n(v[1], v[0]) == "饱和" for v in cells.values())
    if band:
        mv = "H1 成立（%d 格带内）" % len(band)
    elif undec:
        mv = "判不了：扩到 n=80 后仍有 %d 格不可判定，无带内格" % len(undec)
    elif all_sat:
        mv = "H1 否决（15 格全饱和）"
    else:
        mv = "判不了（有过难格，无带内）"
    print("\n主判：", mv)
    for k, v in band:
        print("   带内：", k, v)
    for k, v in undec:
        print("   不可判定：", k, v)

    OUT.write_text(json.dumps({
        "meta": dict(art["meta"],
                     extension={"n_ext_codes": got, "targets": [list(x) for x in need],
                                "prereg": "PREREG-HARDER-COMPUTE-HEADROOM-20261107.md §3.1"},
                     main_verdict=mv),
        "cells": {"%s@W%d" % k: {"ok": v[1], "n": v[0], "verdict": verdict_n(v[1], v[0])}
                  for k, v in cells.items()},
        "recs": merged}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("→", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
