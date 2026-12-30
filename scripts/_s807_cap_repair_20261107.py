# -*- coding: utf-8 -*-
"""P-1 截断修复：只重跑 `finish=='length'` 的那几道，`max_tokens` 抬到 32768。

预注册 `PREREG-HARDER-COMPUTE-HEADROOM-20261107.md` §3.5（写在**跑修复之前**）：
  - `finish=='length'` ⇒ 本读数作废，重跑；
  - 方向论证：抬上限只会让老师更准 ⇒ 只把结论推向「H1 否决」，⛔ 不会制造 H1；
  - 重跑后仍截断 ⇒ 算错，并单列。

    python -X utf8 scripts/_s807_cap_repair_20261107.py
"""
from __future__ import annotations

import json
import pathlib
import sys
from concurrent.futures import ThreadPoolExecutor

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evals"))
sys.path.insert(0, str(REPO / "scripts"))

from _quiet_hours import gate, peak_now                             # noqa: E402
import mc4_compute_teacher_20261103 as TT                           # noqa: E402
import _s803_harder_compute_teacher_probe_20261107 as S             # noqa: E402

ART = REPO / "logs/tmp/_mc4/s803_harder_compute_teacher.json"
TASKS = REPO / "logs/tmp/_mc4/s803_harder_compute_tasks.jsonl"
OUT = REPO / "logs/tmp/_mc4/s803_harder_compute_teacher_caprepaired.json"
BIGTOK = 32768


def verdict_n(okn: int, n: int) -> str:
    """按**比例**判（n=40 时的边界由预注册定义；n 变则按同一比例换算）。"""
    if n == 0:
        return "⛔无样本"
    p = okn / n
    if p >= 39 / 40:
        return "饱和"
    if 16 / 40 <= p <= 36 / 40:
        return "带内"
    if p > 36 / 40 and p < 39 / 40:
        return "不可判定"
    return "过难"


def main() -> int:
    art = json.loads(ART.read_text(encoding="utf-8"))
    tasks = {json.loads(x)["id"]: json.loads(x)
             for x in TASKS.read_text(encoding="utf-8").splitlines() if x.strip()}
    trunc = [r for r in art["recs"] if r.get("finish_reason") == "length"]
    print("截断题 %d 道：%s" % (len(trunc), [(r["agg"], r["window"]) for r in trunc]))
    if not trunc:
        print("没有截断 ⇒ 无需修复")
        return 0

    key = TT._key()
    if not key:
        print("⛔ 没有 key")
        return 2
    pk = peak_now()
    print("peak_now =", pk, "| max_tokens =", BIGTOK)
    if gate(allow_peak=False, calls=len(trunc), who="s807_cap_repair") is not None:
        print("⛔ 静默时段闸拒绝 —— 不跑")
        return 2

    old = TT.MAXTOK
    TT.MAXTOK = BIGTOK
    try:
        with ThreadPoolExecutor(max_workers=4) as ex:
            redo = list(ex.map(lambda r: TT.one(tasks[r["id"]], key), trunc))
    finally:
        TT.MAXTOK = old

    for a, b in zip(trunc, redo):
        b["window"] = a["window"]
        b["agg"] = a["agg"]
        b["raw_before"] = a.get("raw")
        b["repair"] = True
        print("  %-34s 旧: length@8192 ⇒ 新: ok=%s finish=%s tok=%s"
              % (b["id"], b.get("ok"), b.get("finish_reason"), b.get("completion_tokens")))

    bad_ids = {r["id"] for r in trunc}
    merged = [r for r in art["recs"] if r["id"] not in bad_ids] + redo

    print("\n══ 修复后 15 格 ══")
    cells = {}
    for r in merged:
        d = cells.setdefault((r["agg"], r["window"]), [0, 0])
        d[0] += 1
        d[1] += 1 if r.get("ok") is True else 0
    for agg in S.TYPES:
        row = []
        for w in S.WINDOWS:
            c, o = cells[(agg, w)]
            row.append("W%-3d %2d/%-2d %s" % (w, o, c, verdict_n(o, c)))
        print("  %-10s %s" % (agg, " | ".join(row)))

    still = [r for r in redo if r.get("finish_reason") == "length"]
    if still:
        print("\n⚠ 抬到 %d 仍截断 %d 道（按预注册 §3.5.4 = 算错）：%s"
              % (BIGTOK, len(still), [r["id"] for r in still]))

    band = [(k, v) for k, v in cells.items() if verdict_n(v[1], v[0]) == "带内"]
    undec = [(k, v) for k, v in cells.items() if verdict_n(v[1], v[0]) == "不可判定"]
    all_sat = all(verdict_n(v[1], v[0]) == "饱和" for v in cells.values())
    if band:
        mv = "H1 成立（%d 格带内）" % len(band)
    elif undec:
        mv = "判不了：有 %d 格不可判定（需按 §3.1 做 +40 扩展），无带内格" % len(undec)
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
                     cap_repair={"max_tokens": BIGTOK, "repaired": len(redo),
                                 "still_truncated": [r["id"] for r in still],
                                 "prereg": "PREREG-HARDER-COMPUTE-HEADROOM-20261107.md §3.5"},
                     main_verdict=mv),
        "cells": {"%s@W%d" % k: {"ok": v[1], "n": v[0], "verdict": verdict_n(v[1], v[0])}
                  for k, v in cells.items()},
        "recs": merged}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("→", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
