# -*- coding: utf-8 -*-
"""Z41 · 可达性表里「同池实测净差 +68；剔 F1 后 −1」—— 第四处单 seed 病。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z41_reach_table_three_seeds_20261103.py [--dry]

## 为什么
这张表的 δ 列**已经**写「30 道（三 seed maj3 极差）」，而同一行的净差列只给 **v6 一个 seed** 的
`+68 / −1`。⚠ 两列并排 = 读者会拿 **δ（三 seed 口径）** 去比 **净差（单 seed 口径）**，
而这两个数**不是同一把尺子**下量出来的。
⇒ 净差列补齐三 seed。数由本件从三份学生件 + 老师 maj3 现算（准则 32）。
"""
from __future__ import annotations

import json
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
P = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
TEACHER = R / "logs/holdout/tc1095_run_20261026/deepseek-flash_teacher.json"
KSET = R / "logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json"
SEEDS = [
    ("v6", R / "logs/tmp/_mc4/evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json"),
    ("r2", R / "logs/tmp/_mc4/evals_v6_r2_20261031/s20261020_tc1095r2_arms_v6_r2_20261031.json"),
    ("n3", R / "logs/tmp/_mc4/evals_v6n3_20261101/s20261021_tc1095v6n3_arms_v6_n3_20261101.json"),
]
DRY = "--dry" in sys.argv
ok = lambda v: v is True or v == 1  # noqa: E731

OLD = "| K-906（冻结主判据） | **2** | **30** 道（三 seed maj3 极差） | **0** | **+68**；剔 F1 后 **−1** |"


def arm_of(p: pathlib.Path) -> dict:
    d = json.loads(p.read_text(encoding="utf-8"))
    det = d.get("detailed") or {}
    return {r["id"]: r for r in (det.get("R_nf4") or next(iter(det.values())))}


def main() -> int:
    K = set(json.loads(KSET.read_text(encoding="utf-8"))["ids"])
    T = {r["id"]: r for r in json.loads(TEACHER.read_text(encoding="utf-8"))["recs"]}
    if len(K) != 906:
        raise SystemExit("⛔ K 不是 906 ⇒ 停")
    t_ok = sum(1 for i in K if ok(T[i].get("ok")))
    if t_ok != 783:
        raise SystemExit("⛔ 老师 maj3 不是 783 ⇒ 停")
    F1 = {i for i in K if (T[i].get("why") or "").startswith("参数 industry=")}
    if len(F1) != 71:
        raise SystemExit("⛔ F1 不是 71 ⇒ 停")

    nets, nets_nf1 = [], []
    for name, p in SEEDS:
        m = arm_of(p)
        if not K <= set(m):
            raise SystemExit("⛔ %s 未覆盖全部 K ⇒ 停" % name)
        tot = sum(1 for i in K if ok(m[i].get("ok")))
        nf1 = sum(1 for i in K if i not in F1 and ok(m[i].get("ok")))
        nets.append(tot - t_ok)
        nets_nf1.append(nf1 - t_ok)   # 老师在 F1 上 0 分（已由 _z34 断言）
    if nets != [68, 94, 63]:
        raise SystemExit("⛔ 三 seed 总净差不是 [68,94,63]（%s）⇒ 停" % nets)
    if nets_nf1 != [-1, 25, -6]:
        raise SystemExit("⛔ 三 seed 剔族净差不是 [-1,25,-6]（%s）⇒ 停" % nets_nf1)

    sg = lambda v: ("%+d" % v).replace("-", "\u2212")  # noqa: E731
    NEW = ("| K-906（冻结主判据） | **2** | **30** 道（三 seed maj3 极差） | **0** | "
           "**%s**；剔 F1 后 **%s**（v6/r2/n3；⚠ **不是**同一口径 —— 本列 = **greedy**，δ 列 = **maj3**；见 §10.65；复算件 "
           "`repro/_z41_reach_table_three_seeds_20261103.py`） |"
           % ("/".join(sg(v) for v in nets), "/".join(sg(v) for v in nets_nf1)))

    b = P.read_bytes()
    if b.count(b"\r\n"):
        raise SystemExit("⛔ 进来时就有 CRLF ⇒ 停")
    t = b.decode("utf-8")
    if "_z41_reach_table_three_seeds_20261103.py" in t:
        print("✅ 幂等跳过")
        return 0
    k = t.count(OLD)
    print("anchor hit =", k, "| nets =", nets, nets_nf1)
    if k != 1:
        raise SystemExit("⛔ 命中 %d 次（要求 1）⇒ 不改" % k)
    out = t.replace(OLD, NEW, 1).encode("utf-8")
    if b"\r\n" in out:
        raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
    if DRY:
        print("\n[dry] 未写盘")
        return 0
    P.write_bytes(out)
    print("ok: %d B -> %d B" % (len(b), len(out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
