# -*- coding: utf-8 -*-
"""**预注册 §19.2 第 2 条**：D1 vs 老师（同协议 · 同尺 · 同 96 题）的配对精确 McNemar。

⛔ 不另写判据：p 值复用 `_r2_paired_20261028.mcnemar_exact_one_sided`，尺复用 v2，聚合口径 = OR。
⚠ 老师那一侧读的是 `window_teacher_agg_geo120-280-220_20261028.json` 的 `pass_v2_or`
  （= 3 票 ≥2 过的题级判决，见预注册 §19.1）。
用法：python -X utf8 scripts/_r2_d1_vs_teacher_20261028.py [--d1 <path>] [--write]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
FACE = REPO / "logs/tmp/_mc4/extract_face_20261027"
TASKS = FACE / "tasks_extract_20261027.jsonl"
TEA = FACE / "window_teacher_agg_geo120-280-220_20261028.json"
D1 = FACE / "window_D1_geo120-280-220_20261027.json"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--d1", default=str(D1))
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--out", default="",
                    help="写到哪（⛔ 不给则用历史固定名；若该文件已存在且**输入不同**，本件拒绝覆盖）")
    a = ap.parse_args()

    R1 = _load("_rsv1", REPO / "scripts/_extract_ruler_20261027.py")
    R2 = _load("_rsv2", REPO / "scripts/_extract_ruler_v2_20261027.py")
    P = _load("_pair", REPO / "scripts/_r2_paired_20261028.py")

    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()}
    tea = json.loads(TEA.read_text(encoding="utf-8"))
    d1 = json.loads(pathlib.Path(a.d1).read_text(encoding="utf-8"))

    T = {r["id"]: bool(r["pass_v2_or"]) for r in tea["per_task"]}
    D = {}
    for r in d1["per_task"]:
        t = tasks[r["id"]]
        ok, _why = R2.score_v2(t["criteria"]["fields"], {"fields": r.get("agg") or {}},
                               R1.doc_of(t["input"]))
        D[r["id"]] = bool(ok)

    common = [i for i in D if i in T]
    print("[域] D1 %d 题 · 老师 %d 题 · 交集 %d" % (len(D), len(T), len(common)))
    if len(common) != 96:
        print("⛔ 交集 ≠ 96 ⇒ 读数**不许**当主判据（本条只报）")
    pd_ = sum(D[i] for i in common)
    pt = sum(T[i] for i in common)
    b = sum(1 for i in common if D[i] and not T[i])   # D1 独过
    c = sum(1 for i in common if T[i] and not D[i])   # 老师独过
    p = P.mcnemar_exact_one_sided(b, c)
    print("★ D1 %d/%d = %.1f%%   vs   老师 %d/%d = %.1f%%"
          % (pd_, len(common), 100 * pd_ / len(common), pt, len(common), 100 * pt / len(common)))
    print("  b(D1 独过)=%d  c(老师独过)=%d  净 %+d  单侧 p(D1>老师)=%.4g" % (b, c, b - c, p))
    if p < 0.05 and pd_ > pt:
        print("  ⇒ 按 §19.2：「**同协议下显著超过老师**」；⚠ 必须**同时**报全文口径对照（老师 56/96）")
    elif pd_ > pt:
        print("  ⇒ 按 §19.2：「**高于老师但未达显著**」，⛔ 不写「超越」")
    else:
        print("  ⇒ 按 §19.2：本面记为「**落后**」，差距以 b/c 原样报出")

    if a.write:
        out = pathlib.Path(a.out) if a.out else FACE / "_d1_vs_teacher_20261028.json"
        # ⭐ 同 `_r2_paired_20261028.py`：⛔ 不许用固定名把上一臂的判决证据静默换掉
        if out.exists():
            try:
                prev = json.loads(out.read_text(encoding="utf-8"))
            except Exception:
                prev = {}
            if prev.get("_d1_artifact") != str(a.d1):
                why = ("旧产物**没有** `_d1_artifact` 字段 ⇒ 判不了它属于哪条臂（fail-closed）"
                       if "_d1_artifact" not in prev else
                       "旧 _d1_artifact=%r ≠ 本次 %r" % (prev.get("_d1_artifact"), str(a.d1)))
                print("⛔ %s 已存在且%s\n   ⇒ 拒绝覆盖。请用 --out 指定新路径。" % (out, why))
                return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({
            "_what": "预注册 §19.2 第 2 条：D1 vs 老师（同协议·同尺·同 96 题）",
            "_d1_artifact": str(a.d1),     # ⭐ 覆盖闸读的就是这一格（缺了它闸会恒放行）
            "_generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "_ruler_sha256": __import__("hashlib").sha256(
                (REPO / "scripts/_extract_ruler_v2_20261027.py").read_bytes()).hexdigest(),
            "_n": len(common), "_d1_pass": pd_, "_teacher_pass": pt,
            "_only_d1": b, "_only_teacher": c, "_p_one_sided": p,
            "per_task": [{"id": i, "D1": D[i], "T": T[i]} for i in common],
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        print("落盘 %s" % out.name)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
