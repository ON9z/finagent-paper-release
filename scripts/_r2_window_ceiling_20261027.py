# -*- coding: utf-8 -*-
"""R+2 开训前的**信息上限**：`C_A`（只给前 440 字）与 `C_D`（滑窗并集）—— 顾问 2026-10-27 要求。

⭐ 顾问原话（逐字）：**「如果 \(C_A < 55.1\%\)，A/B 直接不要做」** —— 老师的 55.1% 就是门槛。
⇒ 这两个数是「设计值不值得做」的**上界**，与模型能力无关：再好的学生也过不了信息上限。

口径（⛔ 不新造判据，复用冻结的那把尺）：
- 候选答案 = 用**同一个** `gold_of` 在**受限文本**上算出来的金标（= 完美抽取器的输出）。
- 该候选**能不能过**，用**同一个** `score_v2`、对**同一条** `doc_of(题面)` 判。
- `C_A`：views = { 正文前 440 字 }（A 方案：截断训练 ⇒ 推理时只可能用到前 440 字）。
- `C_D`：views = { 正文前 200 字(表头) + 每个 440 字窗（步长 376，重叠 64）}
  ⇒ 上限 = **每个字段都在某个窗里能恢复**（oracle 并集，⛔ 不是某个聚合器的实际成绩）。

用法：
  python -X utf8 scripts/_r2_window_ceiling_20261027.py
  python -X utf8 scripts/_r2_window_ceiling_20261027.py --head 440 --win 440 --stride 376
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
FACE = REPO / "logs/tmp/_mc4/extract_face_20261027"
TASKS = FACE / "tasks_extract_20261027.jsonl"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--head", type=int, default=440)
    ap.add_argument("--win", type=int, default=440)
    ap.add_argument("--stride", type=int, default=376)
    a = ap.parse_args()

    V1 = _load("_ruler_v1", REPO / "scripts/_extract_ruler_20261027.py")
    V2 = _load("_ruler_v2", REPO / "scripts/_extract_ruler_v2_20261027.py")

    tasks = [json.loads(l) for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    print("[输入] %d 题 · head=%d 字 · win=%d 字 / 步长 %d"
          % (len(tasks), a.head, a.win, a.stride))

    FIELDS = None
    nA = 0
    covA = collections.Counter()
    nD = 0
    covD = collections.Counter()
    covA_by_field = collections.Counter()
    fields_tot = collections.Counter()
    nwin = []

    A_ok_ids, D_ok_ids = [], []
    for t in tasks:
        inp = t["input"]
        title = inp.split("=== 公告标题 ===", 1)[-1].split("=== 公告正文 ===", 1)[0].strip("\n").strip()
        body = inp.split("=== 公告正文 ===", 1)[-1].lstrip("\n")
        doc = V1.doc_of(inp)
        gold = t["criteria"]["fields"]
        if FIELDS is None:
            FIELDS = list(gold)

        for f in FIELDS:
            fields_tot[f] += 1

        # ── A：只看前 head 字 ──
        candA = V1.gold_of(title, body[:a.head])
        okA, whyA = V2.score_v2(gold, {"fields": candA}, doc)
        nA += bool(okA)
        if okA:
            A_ok_ids.append(t["id"])
        for f, v in whyA.items():
            if f in FIELDS and v == "ok":
                covA[f] += 1

        # ── D：表头 + 滑窗并集 ──
        head = body[:200]
        wins = []
        i = 0
        while i < len(body):
            wins.append(head + "\n" + body[i:i + a.win])
            if i + a.win >= len(body):
                break
            i += a.stride
        nwin.append(len(wins))
        got = set()
        for w in wins:
            candW = V1.gold_of(title, w)
            okW, whyW = V2.score_v2(gold, {"fields": candW}, doc)
            if okW:
                got |= set(FIELDS)
                break                      # ⭐ 一个窗就全对 ⇒ 该题可过（oracle 上限）
            for f, v in whyW.items():
                if f in FIELDS and v == "ok":
                    got.add(f)
        nD += (got == set(FIELDS))
        if got == set(FIELDS):
            D_ok_ids.append(t["id"])
        for f in got:
            covD[f] += 1

    N = len(tasks)
    print("\n★ **C_A（前 %d 字）× %.1f%%**  ·  **C_D（滑窗并集）× %.1f%%**"
          % (a.head, 100.0 * nA / N, 100.0 * nD / N))
    print("  老师 = 55.1%%（209/379）⇒ C_A %s 55.1%%"
          % ("≥" if nA / N * 100 >= 55.1 else "<"))
    print("  平均窗数 %.1f（最多 %d）" % (sum(nwin) / len(nwin), max(nwin)))
    print("\n  逐字段可恢复率（分母 = 379 题；⚠ 字段可能本来就有 null，见下）")
    print("  %-12s %8s %8s %8s" % ("字段", "A", "D", "非null题"))
    for f in FIELDS:
        nn = sum(1 for t in tasks if t["criteria"]["fields"].get(f) is not None)
        print("  %-12s %8s %8s %8d"
              % (f, "%d(%.0f%%)" % (covA[f], 100.0 * covA[f] / N),
                 "%d(%.0f%%)" % (covD[f], 100.0 * covD[f] / N), nn))
    print("\n  落盘 id 清单（供逐题复核）：A %d 条 · D %d 条 · 交集 %d"
          % (len(A_ok_ids), len(D_ok_ids), len(set(A_ok_ids) & set(D_ok_ids))))
    # ⚠ 文件名带几何：⛔ 换几何不许覆盖上一套读数（2026-10-27 实伤：120/280/220 覆盖了 200/440/376）
    out = FACE / ("_window_ceiling_geo%d-%d-%d.json" % (a.head, a.win, a.stride))
    out.write_text(json.dumps({
        "_what": "R+2 信息上限（顾问 2026-10-27 要求）",
        "_head_chars": a.head, "_win_chars": a.win, "_stride": a.stride,
        "_C_A": nA, "_C_D": nD, "_n": N,
        "_C_A_rate": nA / N, "_C_D_rate": nD / N,
        "_teacher": "209/379 = 55.1%",
        "_per_field_A": dict(covA), "_per_field_D": dict(covD),
        "_avg_windows": sum(nwin) / len(nwin),
        "_A_ids": A_ok_ids, "_D_ids": D_ok_ids,
        "_caliber": "候选 = gold_of(受限文本)；判定 = score_v2(全本金标, 候选, doc_of(题面))",
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("  落盘 %s" % out.name)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
