# -*- coding: utf-8 -*-
"""按 `sub_axis`（构念面）汇总一份 ruler 结果 —— **只报不判**。

用途：探针阶段回答「哪个构念面让老师落进 0.35–0.85」。
⚠ 这里的「落带」只是**选材依据**，⛔ 不是判决；判决在 `exam_v*_verdict.py`。

用法：
  python -X utf8 evals/exam_axis_report.py --dir logs/tmp/_mc4/probe_v4 \
      --recs logs/tmp/_mc4/probe_v4/deepseek-flash_teacher.json
"""
from __future__ import annotations

import argparse
import json
import pathlib


def wilson(k: int, n: int, z: float = 1.96):
    """Wilson 95% 区间 —— n=20 时「20/20」的区间下界不是 1.0。"""
    if n == 0:
        return 0.0, 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    r = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return p, max(0.0, c - r), min(1.0, c + r)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--recs", required=True)
    ap.add_argument("--lo", type=float, default=0.35)
    ap.add_argument("--hi", type=float, default=0.85)
    a = ap.parse_args()

    d = pathlib.Path(a.dir)
    rows = [json.loads(l) for l in (d / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    obj = json.loads(pathlib.Path(a.recs).read_text(encoding="utf-8"))
    recs = obj["recs"] if isinstance(obj, dict) and "recs" in obj else obj
    ok = {r["id"]: bool(r["ok"]) for r in recs}

    missing = [r["id"] for r in rows if r["id"] not in ok]
    if missing:
        raise SystemExit("⛔ 缺记录 %d 条（⛔ 不许静默计 0）：%s" % (len(missing), missing[:5]))

    agg = {}
    for r in rows:
        s = r["sub_axis"]
        e = agg.setdefault(s, {"n": 0, "ok": 0,
                               "easy": [0, 0], "medium": [0, 0], "hard": [0, 0],
                               "type": r["type"]})
        e["n"] += 1
        e["ok"] += ok[r["id"]]
        k = r.get("difficulty")
        if k in e:
            e[k][0] += 1
            e[k][1] += ok[r["id"]]

    print("%-16s %4s %6s %7s  %-16s %-11s %s"
          % ("session", "n", "ok", "acc", "Wilson95", "band[%.2f,%.2f]" % (a.lo, a.hi), "easy/medium/hard"))
    ins = []
    for s in sorted(agg):
        e = agg[s]
        p, lo, hi = wilson(e["ok"], e["n"])
        band = "IN " if a.lo <= p <= a.hi else "out"
        if a.lo <= p <= a.hi:
            ins.append(s)
        diffs = " ".join("%d/%d" % (e[k][1], e[k][0]) for k in ("easy", "medium", "hard"))
        print("%-16s %4d %6d %7.3f  [%.3f,%.3f]      %-4s        %s"
              % (s, e["n"], e["ok"], p, lo, hi, band, diffs))
    print("\n落带 session：%d / %d  %s" % (len(ins), len(agg), ins))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
