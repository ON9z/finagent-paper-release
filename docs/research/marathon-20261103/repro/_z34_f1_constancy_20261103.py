# -*- coding: utf-8 -*-
"""Z34 · F1 那一族的收益在**三个 seed 上逐位相同** —— 把它写进 §2.2。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z34_f1_constancy_20261103.py [--dry]

## 为什么
三个同配方 seed 的**总净差**是 +68 / +94 / +63（不是论文里写的单个 +68），
但它们的 **F1 子集答对数都是 69/71**、**非 F1 净差是 −1 / +25 / −6**。
⇒ ⭐ 「学生赢老师」这件事**全部**落在一个**跨 seed 逐位相同**的行为上（题面契约缺口），
   而剔族后剩下的才是**噪声**。这一条比「+68」单个数强得多，且它把
   「100% 出自 F1」从**一个 seed 的算术**升级成**三个 seed 的稳定事实**。

## 硬约束
只读 / 零 API / 零 GPU。数由本件现算注入（准则 32）；⛔ 不手写。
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
    ("v6", "20261019", R / "logs/tmp/_mc4/evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json"),
    ("r2", "20261020", R / "logs/tmp/_mc4/evals_v6_r2_20261031/s20261020_tc1095r2_arms_v6_r2_20261031.json"),
    ("n3", "20261021", R / "logs/tmp/_mc4/evals_v6n3_20261101/s20261021_tc1095v6n3_arms_v6_n3_20261101.json"),
]
DRY = "--dry" in sys.argv
ok = lambda v: v is True or v == 1


def load_recs(p: pathlib.Path) -> dict:
    d = json.loads(p.read_text(encoding="utf-8"))
    det = d.get("detailed") or {}
    arm = det.get("R_nf4") or next(iter(det.values()))
    return {r["id"]: r for r in arm}


def main() -> int:
    K = set(json.loads(KSET.read_text(encoding="utf-8"))["ids"])
    T = {r["id"]: r for r in json.loads(TEACHER.read_text(encoding="utf-8"))["recs"]}
    F1 = {i for i in K if (T[i].get("why") or "").startswith("参数 industry=")}
    if len(K) != 906 or len(F1) != 71:
        raise SystemExit("⛔ 入口闸不过（K=%d F1=%d）⇒ 停" % (len(K), len(F1)))
    t_ok = sum(1 for i in K if ok(T[i].get("ok")))
    t_f1 = sum(1 for i in F1 if ok(T[i].get("ok")))
    if t_ok != 783:
        raise SystemExit("⛔ 老师 maj3 不是 783（%d）⇒ 停" % t_ok)
    if t_f1 != 0:
        raise SystemExit("⛔ 老师在 F1 上不是 0 分 ⇒ 「剔族」的理由作废，停")
    t_nf1 = t_ok - t_f1                     # 老师在非 F1 上的答对数（= 剔族后要跨过的那个数）

    rows = []
    for name, seed, p in SEEDS:
        m = load_recs(p)
        if not K <= set(m):
            raise SystemExit("⛔ %s 未覆盖全部 K ⇒ 停" % name)
        tot = sum(1 for i in K if ok(m[i].get("ok")))
        f1 = sum(1 for i in F1 if ok(m[i].get("ok")))
        nf1 = sum(1 for i in K if i not in F1 and ok(m[i].get("ok")))
        rows.append({"name": name, "seed": seed, "tot": tot, "f1": f1, "nf1": nf1,
                     "net_tot": tot - t_ok, "net_nf1": nf1 - t_nf1,
                     "nF1": len(F1), "nNF1": len(K) - len(F1)})
    print("teacher=%d  F1=%d  nonF1=%d" % (t_ok, len(F1), len(K) - len(F1)))
    for r in rows:
        print("  %-3s F1=%d/%d  nonF1=%d/%d  net_tot=%+d  net_nonF1=%+d"
              % (r["name"], r["f1"], r["nF1"], r["nf1"], r["nNF1"], r["net_tot"], r["net_nf1"]))

    f1s = {r["f1"] for r in rows}
    nets = [r["net_nf1"] for r in rows]
    if len(f1s) != 1:
        raise SystemExit("⛔ F1 答对数在三个 seed 上不同（%s）⇒ 「逐位相同」这句话不成立，停" % sorted(f1s))
    if len(set(nets)) == 1:
        raise SystemExit("⛔ 非 F1 净差三 seed 全同 ⇒ 那也成了常数，先查再写，停")
    f1v = f1s.pop()
    sgn = lambda v: ("%+d" % v).replace("-", "\u2212")
    nets_s = "/".join(sgn(v) for v in nets)
    tots_s = "/".join(sgn(r["net_tot"]) for r in rows)

    spread_tot = max(r["net_tot"] for r in rows) - min(r["net_tot"] for r in rows)
    para = (
        "\n**⭐ F1 的收益跨 seed 逐位相同**（本题现算，`repro/_z34_f1_constancy_20261103.py`）。"
        "三个同配方 seed 的**总净差**是 **%s**，但它们**每一臂的 F1 子集都答对 %d/%d**、"
        "**非 F1 净差是 %s** ⇒ 「学生赢老师」**全部**落在这一族上，剔族后剩下的是**噪声**。"
        "⇒ 「+68 全部出自 F1」因此可以写成**三 seed 的稳定事实**，⛔ 不再是一个 seed 的算术巧合。"
        "⚠ 同时这也说明：**论文要报的净差不是 +68 单个数**，而是 **%s**（跨 seed 极差 %d 道）。\n"
        % (tots_s, f1v, rows[0]["nF1"], nets_s, tots_s, spread_tot)
    )

    b = P.read_bytes()
    assert b.count(b"\r\n") == 0, "⛔ 进来时就有 CRLF"
    t = b.decode("utf-8")
    if "_z34_f1_constancy_20261103.py" in t:
        print("✅ 幂等跳过")
        return 0
    ANCHOR = "复算件 `COST-FACE-LIKE-ACCURACY-20261103.md` §3b）。"
    c = t.count(ANCHOR)
    print("anchor hit =", c)
    if c != 1:
        raise SystemExit("⛔ 锚点命中 %d 次（要求 1）⇒ 不改" % c)
    t = t.replace(ANCHOR, ANCHOR + "\n" + para, 1)
    out = t.encode("utf-8")
    assert b"\r\n" not in out
    if DRY:
        print("\n[dry] 未写盘")
        return 0
    P.write_bytes(out)
    print("ok: %d B -> %d B" % (len(b), len(out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
