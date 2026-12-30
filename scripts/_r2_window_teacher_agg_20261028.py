# -*- coding: utf-8 -*-
"""**老师滑窗 · 判分**：3 票各自成一次完整作答 ⇒ 跨窗聚合 ⇒ 尺 ⇒ 题级 ≥2/3。

⛔ 不另造判据：
  - 跨窗聚合 = `_r2_window_student_20261027.aggregate`（与 D0/D1 同一个函数、同一个 rel_or 双口径）
  - 尺 = v1 `score` + v2 `score_v2`（**判决用 v2**，v1 并列报出，理由见 §21/§27）
  - 题级规则 = **3 票里 ≥2 票过**（= 老师全文基线 `_extract_teacher_20261027` 的 `pass = n_ok >= 2`）
  - 配对检验 = 复用 `_r2_paired_20261028.mcnemar_exact_one_sided`（⛔ 不另写一个 p 值）

⚠ 只在**同一批 96 题**上比 ⇒ 与 D0/D1 产物按 id 取交集，交集 ≠ 抽样集就红。
用法：
  python -X utf8 scripts/_r2_window_teacher_agg_20261028.py --limit 20     # 试点：只报覆盖率/耗时
  python -X utf8 scripts/_r2_window_teacher_agg_20261028.py --write
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys
import time
from collections import Counter

REPO = pathlib.Path(__file__).resolve().parents[1]
FACE = REPO / "logs/tmp/_mc4/extract_face_20261027"
TASKS = FACE / "tasks_extract_20261027.jsonl"
SRC = FACE / "window_teacher_geo120-280-220_20261028.jsonl"
OUT = FACE / "window_teacher_agg_geo120-280-220_20261028.json"
D0 = FACE / "window_D0_geo120-280-220_20261027.json"
D1 = FACE / "window_D1_geo120-280-220_20261027.json"
VOTES = 3


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只判试点的前 N 题（只报覆盖率，⛔ 不写产物）")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--src", default=str(SRC), help="⭐ 只为喂靶（合成件）；正跑用默认")
    a = ap.parse_args()

    W = _load("_win", REPO / "scripts/_r2_window_student_20261027.py")
    R1 = _load("_rsv1", REPO / "scripts/_extract_ruler_20261027.py")
    R2 = _load("_rsv2", REPO / "scripts/_extract_ruler_v2_20261027.py")
    P = _load("_pair", REPO / "scripts/_r2_paired_20261028.py")

    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()}

    # (id, vote) → {wi: fields}
    got: dict[tuple[str, int], dict[int, dict]] = {}
    errs = Counter()
    n_win_seen: dict[str, int] = {}
    for line in pathlib.Path(a.src).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        n_win_seen[r["id"]] = r["n_win"]
        if r.get("err"):
            errs[r["err"][:60]] += 1
        # ⚠ 实伤（02:1x）：`parse_json_reply` 回的是**原样 JSON**（`{"fields":{…}}` 或裸对象），
        #   直接喂 aggregate 会让**七个字段全读成 None** ⇒ 试点报 0/8，而模型其实答对了。
        #   剥壳规则不另写：用尺 v2 自己声明的 `_inner`（`{"fields":…}` 或裸对象两种都认）。
        got.setdefault((r["id"], r["vote"]), {})[r["wi"]] = R2._inner(r.get("fields") or {})

    ids = sorted({i for i, _ in got})
    if a.limit:
        ids = ids[:a.limit]
    print("[输入] %s" % pathlib.Path(a.src).name)
    print("[覆盖] %d 题 · %d 次调用（窗×票）· 失败/空 %d 次" % (len(ids), sum(len(m) for m in got.values()), sum(errs.values())))
    for e, c in errs.most_common(5):
        print("    %-58s %d" % (e, c))

    rows = []
    for tid in ids:
        t = tasks[tid]
        g, doc = t["criteria"]["fields"], R1.doc_of(t["input"])
        nw = n_win_seen.get(tid, 0)
        per_vote = {"v1_or": [], "v1_pre": [], "v2_or": [], "v2_pre": []}
        complete = True
        for v in range(VOTES):
            m = got.get((tid, v))
            if m is None or len(m) < nw:
                complete = False
                continue
            wins = [m.get(i, {}) for i in range(nw)]
            for rel, tag in ((True, "or"), (False, "pre")):
                agg, _src = W.aggregate(wins, rel_or=rel)
                cand = {"fields": agg}
                per_vote["v1_" + tag].append(bool(R1.score(g, cand, doc)[0]))
                per_vote["v2_" + tag].append(bool(R2.score_v2(g, cand, doc)[0]))
        row = {"id": tid, "n_win": nw, "complete": complete}
        for k, lst in per_vote.items():
            row["n_ok_" + k] = sum(lst)
            row["pass_" + k] = (len(lst) == VOTES) and (sum(lst) >= 2)   # ⚠ 缺票 ⇒ 不算过（⛔ 不补）
        rows.append(row)

    n = len(rows)
    print("\n[题级 · 3 票 ≥2 过]")
    for k in ("v1_or", "v1_pre", "v2_or", "v2_pre"):
        p = sum(r["pass_" + k] for r in rows)
        print("   %-8s %3d/%d = %5.1f%%   （票型 %s）"
              % (k, p, n, 100 * p / n, dict(sorted(Counter(r["n_ok_" + k] for r in rows).items()))))
    inc = sum(1 for r in rows if not r["complete"])
    print("   ⚠ 不完整（缺窗/缺票）%d 题（⛔ 一律按「没过」计，不剔除）" % inc)

    # ── 配对（只在题集完全一致时）──
    def arm_pass(path, key):
        art = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        return {r["id"]: bool(R2.score_v2(tasks[r["id"]]["criteria"]["fields"],
                                          {"fields": r.get(key) or {}},
                                          R1.doc_of(tasks[r["id"]]["input"]))[0])
                for r in art["per_task"]}

    mine = {r["id"]: r["pass_v2_or"] for r in rows}
    for name, path in (("D0", D0), ("D1", D1)):
        if not pathlib.Path(path).exists():
            print("\n[配对 vs %s] 产物不存在 ⇒ 跳过" % name)
            continue
        other = arm_pass(path, "agg")
        common = [i for i in mine if i in other]
        extra = [i for i in other if i not in mine]
        print("\n[配对 vs %s] 交集 %d 题（%s 侧多出 %d 题）" % (name, len(common), name, len(extra)))
        if extra:
            print("   ⛔ 交集≠全量 ⇒ 本行**不许**当主判据（本条只报，不裁）")
        b = sum(1 for i in common if mine[i] and not other[i])   # 老师过、学生不过
        c = sum(1 for i in common if other[i] and not mine[i])
        p = P.mcnemar_exact_one_sided(b, c)
        print("   老师 %d/%d · %s %d/%d · b(老师独过)=%d c(%s独过)=%d · 单侧 p=%.5g"
              % (sum(mine[i] for i in common), len(common),
                 name, sum(other[i] for i in common), len(common), b, name, c, p))

    if a.write and not a.limit:
        payload = {"_what": "DeepSeek-Flash 三票 × 滑窗（几何 表头120/窗280/步长220）· 题级 ≥2/3",
                   "_src": pathlib.Path(a.src).name, "_tasks": len(rows), "_votes": VOTES, "_temp": 0.7,
                   # ⭐ 预注册 §19.4：判据文件必须随产物留指纹（它不在 git 里 ⇒ 没有别的办法追溯）
                   "_ruler_sha256": __import__("hashlib").sha256(
                       (REPO / "scripts/_extract_ruler_20261027.py").read_bytes()).hexdigest(),
                   "_ruler_mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(
                       (REPO / "scripts/_extract_ruler_20261027.py").stat().st_mtime)),
                   "_ruler_v2_sha256": __import__("hashlib").sha256(
                       (REPO / "scripts/_extract_ruler_v2_20261027.py").read_bytes()).hexdigest(),
                   "_tasks_sha256": __import__("hashlib").sha256(TASKS.read_bytes()).hexdigest(),
                   "_aggregation": "_r2_window_student_20261027.aggregate（rel_or 双口径）",
                   "_scorer": "_extract_ruler_20261027.score + _extract_ruler_v2_20261027.score_v2",
                   "_generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "per_task": rows}
        OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n落盘 %s (%d bytes)" % (OUT.name, OUT.stat().st_size))
    elif a.limit:
        print("\n（--limit 模式：只报覆盖/票型，⛔ 不落产物）")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
