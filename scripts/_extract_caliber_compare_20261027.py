# -*- coding: utf-8 -*-
"""抽取面：**三种尺口径**下的通过数对照（不重跑任何模型）。

为什么需要它（2026-10-27 实测到的两个尺缺陷）：
  ① `_amount_forms` 只从**换算后的数值**重建可接受写法（`8.06 元`→`8元`、`5,000.00 万元`→`5000万元`）
     ⇒ **逐字抄原文的正确答案被判红**。实测：金标喂回自己的尺，379 题里 **75 题红**。
  ② 调用方各自 `input.split("=== 公告正文 ===")[-1]` ⇒ 金标文本**不含标题**，而模型**看得到标题**；
     3 道无金额题的金标 `依据语句` 就是标题行 ⇒ 这 3 题对任何模型**不可答**。

三种口径（⛔ 三个都报，别只报改动后的那个 —— 准则 17「半个修复」）：
  | 代号 | 尺 | 判据文本 |
  |---|---|---|
  | `v2`    | **快照**（修订前，字节级） | 仅正文（= 当年实际跑的那一个） |
  | `v2+amt`| 现行（已修金额写法） | 仅正文 |
  | `v2.1`  | 现行（已修金额写法） | 标题 + 正文（= 模型实际看到的） |

用法：
  python -X utf8 scripts/_extract_caliber_compare_20261027.py --arm teacher
  python -X utf8 scripts/_extract_caliber_compare_20261027.py --arm student
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
D = REPO / "logs/tmp/_mc4/extract_face_20261027"
TASKS = D / "tasks_extract_20261027.jsonl"
SNAP = D / "_ruler_prefix_snapshot" / "scripts" / "_extract_ruler_v2_20261027.py"
LIVE = REPO / "scripts" / "_extract_ruler_v2_20261027.py"
R1_LIVE = REPO / "scripts" / "_extract_ruler_20261027.py"
TEA = D / "teacher_extract_votes_v2_20261027.json"
STU = D / "student_extract_20261027.json"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def _body(input_text: str) -> str:
    return input_text.split("=== 公告正文 ===\n", 1)[-1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=["teacher", "student"], required=True)
    a = ap.parse_args()

    R1 = _load("_r1_live", R1_LIVE)
    V2_old = _load("_v2_old", SNAP)
    V2_new = _load("_v2_new", LIVE)

    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()}
    src = TEA if a.arm == "teacher" else STU
    if not src.exists():
        print("⛔ 缺 %s ⇒ 本口径对照**未做**" % src.name)
        return 2
    J = json.loads(src.read_text(encoding="utf-8"))
    rows = J["per_task"]
    if a.arm == "student":
        sys.path.insert(0, str(REPO / "evals"))
        import run as H                       # 与两臂同一个解析器

    calibers = [
        ("v2", V2_old, _body),
        ("v2+amt", V2_new, _body),
        ("v2.1", V2_new, R1.doc_of),
    ]
    out = {}
    for name, V2, docfn in calibers:
        n_pass = 0
        per = {}
        for r in rows:
            t = tasks[r["id"]]
            gold = t["criteria"]["fields"]
            doc = docfn(t["input"])
            if a.arm == "teacher":
                votes = []
                for v in r["votes"]:
                    c = v.get("cand")
                    votes.append(V2.score_v2(gold, c, doc)[0] if c is not None else False)
                ok = sum(votes) >= 2
            else:
                raw = r.get("raw")
                cand = H.parse_json_reply(raw) if isinstance(raw, str) else None
                ok = V2.score_v2(gold, cand, doc)[0] if cand is not None else False
            per[r["id"]] = ok
            n_pass += ok
        out[name] = per
        print("%-8s %3d/%d = %5.1f%%" % (name, n_pass, len(rows), 100.0 * n_pass / len(rows)))

    print()
    print("两两翻转（题级）：")
    for x, y in (("v2", "v2+amt"), ("v2+amt", "v2.1"), ("v2", "v2.1")):
        g2r = sum(1 for k in out[x] if out[x][k] and not out[y][k])
        r2g = sum(1 for k in out[y] if out[y][k] and not out[x][k])
        print("  %-7s → %-7s  红→绿 %2d 题 · 绿→红 %d 题" % (x, y, r2g, g2r))

    outp = D / ("caliber_%s_20261027.json" % a.arm)
    outp.write_text(json.dumps(
        {"_what": "三种尺口径（不重跑模型）", "arm": a.arm, "n": len(rows),
         "counts": {k: sum(v.values()) for k, v in out.items()}, "per_task": out},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("落盘：%s" % outp.name)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
