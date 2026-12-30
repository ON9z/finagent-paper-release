# -*- coding: utf-8 -*-
"""把「蒸馏面」的判决从 72 题扩到**全尺 304 题**（2026-10-18 · 零 GPU · 只读盘）。

动机：`docs/marathon/distill_face_reading.py` 的判决口径第一条逐字是
「只看 72 条 `contract_collq`（`hard_ruler_v2` 的 8 簇之一），⛔ 不推广到全尺（304 题）」。
本脚本**不改那条口径、不改冻结件**，只回答：这 72 题上的方向，在其余 232 题上还成立吗？

⭐ 判据**不重写**：直接 import 冻结判决器的 `judge()/maj()`（准则：判据公式从生产者读）。

老师 = `hard_ruler_v2/deepseek-flash_teacher.json`（**arm A · 3 重复多数票 · n=304**）
学生 = `_ruler_runs/s{seed}_ruler2_distill_v2_magnet_v2_arm_7b.json`（**贪心单发 · n=304**）

⛔ 不证明：不证明「学生全面强于老师」；口径不对称（多数票 vs 单发）仍在。
"""
from __future__ import annotations

import json
import pathlib
import sys
from collections import defaultdict

REPO = pathlib.Path(__file__).resolve().parents[1]
D = REPO / "logs/tmp/_mc4"
sys.path.insert(0, str(REPO / "docs/marathon"))
from distill_face_reading import judge, maj  # noqa: E402  ⭐ 同一把尺子

MAG = "distill_v2_magnet_v2_arm_7b"
SEEDS = [20261015, 20261016, 20261017, 20261018, 20261019]


def load():
    h = json.loads((D / "hard_ruler_v2/deepseek-flash_teacher.json").read_text(encoding="utf-8"))
    recs = h["recs"]
    axis = {r["id"]: r["sub_axis"] for r in recs}
    teacher = {r["id"]: maj(r["ok_votes"]) for r in recs}
    ids = sorted(teacher)
    students = {}
    for s in SEEDS:
        p = D / "_ruler_runs" / f"s{s}_ruler2_{MAG}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        students[s] = {x["id"]: bool(x["ok"]) for x in d["detailed"]["R_nf4"]}
        missing = [i for i in ids if i not in students[s]]
        if missing:
            raise SystemExit(f"⛔ seed {s} 缺 {len(missing)} 题（例 {missing[:3]}）—— ⛔ 不许按交集静默缩小分母")
    return teacher, axis, ids, students


def main() -> int:
    teacher, axis, ids, students = load()
    print(f"分母：老师 {len(teacher)} 题 / 学生 {len(students[SEEDS[0]])} 题 / 交集 {len(ids)} 题")
    print(f"老师 ok = {sum(teacher.values())}/{len(ids)} = {sum(teacher.values())/len(ids):.1%}")

    out = {"n_items": len(ids), "as_of": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
           "caliber": {"teacher": "arm A · 3 重复多数票", "student": "贪心单发",
                       "note": "多数票抬高参照 ⇒ 学生吃逆风 ⇒ 本读数仍是下界"}}

    # ── 全尺 ──
    print("\n=== 全尺 304 ===")
    allrows = []
    for s in SEEDS:
        j = judge(teacher, students[s], ids)
        n_ok = sum(students[s][i] for i in ids)
        allrows.append({"seed": s, "student_ok": n_ok, **j})
        print(f"  seed {s}  学生 {n_ok:3d}/304 ({n_ok/len(ids):5.1%}) | 赢 {j['win']:3d} / 输 {j['lose']:3d}"
              f" / 分歧 {j['discordant']:3d} | p={j['p']:.3g} ⇒ {j['verdict']}")
    out["all_304"] = allrows

    # ── 逐 sub_axis ──
    by = defaultdict(list)
    for i in ids:
        by[axis[i]].append(i)
    print("\n=== 逐 sub_axis（老师 vs 学生 seed=20261015；⭐ 另列 5 seed 是否同向）===")
    s0 = SEEDS[0]
    rows = []
    for a in sorted(by, key=lambda k: -len(by[k])):
        ii = by[a]
        j = judge(teacher, students[s0], ii)
        agree = sum(1 for s in SEEDS if judge(teacher, students[s], ii)["verdict"] == j["verdict"])
        rows.append({"sub_axis": a, "n": len(ii), "teacher_ok": sum(teacher[i] for i in ii),
                     "student_ok": sum(students[s0][i] for i in ii), "verdict": j["verdict"],
                     "p": j["p"], "win": j["win"], "lose": j["lose"], "seeds_agree": agree})
        print(f"  {a:<18} n={len(ii):3d}  老师 {sum(teacher[i] for i in ii):3d}  学生 {sum(students[s0][i] for i in ii):3d}"
              f" | 赢 {j['win']:3d}/输 {j['lose']:3d} | p={j['p']:.3g} ⇒ {j['verdict']:<16} (5seed 同向 {agree}/5)")
    out["by_sub_axis"] = rows

    # ── 逐 type（第二个正交切面）──
    h = json.loads((D / "hard_ruler_v2/deepseek-flash_teacher.json").read_text(encoding="utf-8"))
    typ = {r["id"]: r["type"] for r in h["recs"]}
    byt = defaultdict(list)
    for i in ids:
        byt[typ[i]].append(i)
    print("\n=== 逐 type（seed=20261015）===")
    trows = []
    for t in sorted(byt, key=lambda k: -len(byt[k])):
        ii = byt[t]
        j = judge(teacher, students[s0], ii)
        trows.append({"type": t, "n": len(ii), **j})
        print(f"  {t:<10} n={len(ii):3d}  老师 {sum(teacher[i] for i in ii):3d}  学生 {sum(students[s0][i] for i in ii):3d}"
              f" | 赢 {j['win']:3d}/输 {j['lose']:3d} | p={j['p']:.3g} ⇒ {j['verdict']}")
    out["by_type"] = trows

    # ── 对照 ──
    # 负控：同一老师 vs 自己的 304（构造上必须 NO_DIFFERENCE）
    self_j = judge(teacher, teacher, ids)
    # 阴性对照：两个学生 seed 互相（同一模型不同 seed ⇒ 应显著小于 学生-老师）
    s2s = judge(students[SEEDS[0]], students[SEEDS[1]], ids)
    print(f"\n负控 老师vs自己 ⇒ {self_j['verdict']}（构造，必须 NO_DIFFERENCE）")
    print(f"对照 学生s0 vs 学生s1 ⇒ 赢 {s2s['win']}/输 {s2s['lose']}/分歧 {s2s['discordant']} ⇒ {s2s['verdict']}")
    out["controls"] = {"teacher_vs_self": self_j, "student_seed_vs_seed": s2s}

    o = REPO / "logs/tmp/_lit/_distill_full_ruler_20261018.json"
    o.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[out] {o}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
