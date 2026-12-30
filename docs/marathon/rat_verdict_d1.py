# -*- coding: utf-8 -*-
"""D1 判决器：`arms_L0_rat`（有理由）vs **同 seed** `arms_L0`（无理由）。

口径逐字来自 `docs/mc4-exam-v6-design-20261019.md`：
  · §29.11   三值判决（WIN / LOSS / TIE，⛔ 无「微胜」）
  · §29.11′ 用户 2026-10-19 裁决 D1（主判换 `hard_ruler_v3`；v1 降为回归守卫）
            + 裁决 D3=A（语料不动；守卫排除 `hr_tc_0132/0133` ⇒ 分母 222）
  · §29.11″ **统计量**订正（外部顾问复核 + 自查，仍在任何 rat 读数之前）：
            主判 = **15 skeleton 簇级精确符号翻转**；逐题 McNemar 降为描述量。

═══ 为什么单独成件，⛔ 不改共享工具 ═══
`unit_grain_rule.py` 的三口径是**单位规则**的执行体，它的 RESULT 语义是「聚合单位改变判决」；
本实验的 D1 口径是**簇级主判 + v1 守卫**。把它塞进共享工具会改掉别的线的 RESULT 语义。
⇒ 本件**只 import 它的函数**（`load_recs` / `mcnemar_exact`），⛔ 不复制判分逻辑、⛔ 不改它。
⭐ `load_recs` 是**同一个函数**在读两件的 ok 布尔 ⇒ 「量到的那一份 = 写下的那一份」（准则 32）。

═══ 口径（全部写死在常量/函数里，⛔ 无开关）═══
  ① **主判**：v3 · 15 组（`skeleton_id` × 16 题）。
     `D_g = 基线错_g − rat 错_g`；`T = Σ_g D_g`（**恒等于**逐题 b−c，`--selftest` 钉住）。
     p = **精确符号翻转**：枚举 s∈{−1,+1}¹⁵，`T(s)=Σ s_g D_g`，
     `p = #{|T(s)| ≥ |T|}/2¹⁵`（`D_g=0` 的组无贡献，剔除等价）。
     ⚠ 这是**簇级**检验：240 题 = 15 簇 × 16 改写，同簇不独立（伪重复）。
  ② **逐题 McNemar（240）＝描述量**：必须并列报完整 2×2（a/b/c/d）、b+c、Δ、p_item；
     ⛔ **不进判决**。它给出「题面级效应量」，与簇级 p 合读才分得清「广」还是「集中」。
  ③ **回归守卫（硬门）**：v1 · **222** 题（224 − `hr_tc_0132/0133`）；
     Δ₁ = 基线错题数 − rat 错题数；**Δ₁ < 0 ⇒ 无论主判如何都不得报 WIN**。
     ⚠ 它只是 **veto**，⛔ 不声称「无回归」（没有预注册非劣界值 δ）。

  三值：WIN ⇔ `p_cluster < α ∧ T > 0 ∧ Δ₁ ≥ 0`；LOSS ⇔ `p_cluster < α ∧ T < 0`；其余 TIE。

═══ 用法 ═══
  python -X utf8 docs/marathon/rat_verdict_d1.py --selftest
  python -X utf8 docs/marathon/rat_verdict_d1.py            # 用 §29.12 的默认件名
  python -X utf8 docs/marathon/rat_verdict_d1.py --seed 20261019
⚠ 裸 `python` = 3.14.6；本件无第三方依赖。报 rc 时请注明解释器。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))

import unit_grain_rule as U                                        # noqa: E402  ⭐ 同一把尺

V3_DIR = REPO / "logs/tmp/_mc4/hard_ruler_v3"
V1_DIR = REPO / "logs/tmp/_mc4/hard_ruler_v1"
RUNS = REPO / "logs/tmp/_mc4/_ruler_runs"
GUARD_EXCLUDE = ("hr_tc_0132", "hr_tc_0133")                        # 用户 2026-10-19 裁决 D3=A
ALPHA = 0.05


# ───────────────────────────────────────────────────── 读入 + 自核
def read_rows(d: pathlib.Path) -> list[dict]:
    rows = [json.loads(l) for l in
            (d / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise SystemExit("⛔ %s/tasks.jsonl 有重复 id" % d)
    return rows


def load_side(path: pathlib.Path, rows: list[dict], label: str) -> dict:
    """按 `unit_grain_rule.load_recs` 读 ok 布尔，并与文件自报的 `arms.R_nf4` 交叉核对。"""
    if not path.exists():
        raise SystemExit("⛔ %s 不存在：%s" % (label, path))
    ok = U.load_recs(str(path), caliber="lenient")
    ids = [r["id"] for r in rows]
    missing = [i for i in ids if i not in ok]
    if missing:
        raise SystemExit("⛔ %s 缺 %d 条（⛔ 不许静默计 0）：%s" % (label, len(missing), missing[:5]))
    obj = json.loads(path.read_text(encoding="utf-8"))
    arm = (obj.get("arms") or {}).get("R_nf4") or {}
    n, n_ok = arm.get("n"), arm.get("n_ok")
    # ⭐ 同一事实两条通路必须相等（准则 32：别用两处各自计算去「预测」它们相等）
    if n is not None and n != len(ids):
        raise SystemExit("⛔ %s 自报 n=%s 而题面 %d 条" % (label, n, len(ids)))
    if n_ok is not None and n_ok != sum(ok[i] for i in ids):
        raise SystemExit("⛔ %s 自报 n_ok=%s 而逐条求和=%d（两处不一致）"
                         % (label, n_ok, sum(ok[i] for i in ids)))
    return {"label": label, "ok": ok, "path": str(path), "n": len(ids), "n_ok": sum(ok[i] for i in ids),
            "adapter": obj.get("adapter"), "corpus": obj.get("corpus"), "arm": arm}


def check_pair(base: dict, stu: dict, seed: int) -> None:
    """两件必须指向**不同的臂目录**，且各自落在预注册的**路径段**上。

    ⚠⛔ 不用子串判定：`arms_L0` 是 `arms_L0_rat` 的**前缀** ⇒ 子串匹配会把 rat 臂
    读成「在 arms_L0 里」（2026-10-19 本件静态自查抓到）。⇒ 逐**路径段**等值比较。
    """
    def seg(x: dict) -> tuple[str, str]:
        a = str(x["adapter"] or "")
        if not a:
            raise SystemExit("⛔ %s 没有 adapter 字段" % x["label"])
        parts = pathlib.PurePath(a.replace("\\", "/")).parts
        if len(parts) < 2:
            raise SystemExit("⛔ %s 的 adapter 太短，取不出臂目录：%s" % (x["label"], a))
        return parts[-2], parts[-1]

    arm_b, leaf_b = seg(base)
    arm_s, leaf_s = seg(stu)
    if arm_b != "arms_L0":
        raise SystemExit("⛔ 基线臂目录 = %r ≠ 'arms_L0'（%s）" % (arm_b, base["adapter"]))
    if arm_s != "arms_L0_rat":
        raise SystemExit("⛔ rat 臂目录 = %r ≠ 'arms_L0_rat'（%s）" % (arm_s, stu["adapter"]))
    if leaf_b != "s%d" % seed or leaf_s != "s%d" % seed:
        raise SystemExit("⛔ 两件的 seed 叶目录不是同一个 s%d：%s / %s" % (seed, leaf_b, leaf_s))


# ───────────────────────────────────────────────────── 统计量（纯函数）
def item_stats(t: dict, s: dict, ids: list[str]) -> dict:
    """描述量：完整 2×2 + 逐题 McNemar（⚠ 伪重复 ⇒ ⛔ 不进判决）。"""
    a = sum(1 for i in ids if t[i] and s[i])
    b = sum(1 for i in ids if s[i] and not t[i])
    c = sum(1 for i in ids if t[i] and not s[i])
    d = sum(1 for i in ids if not t[i] and not s[i])
    return {"n": len(ids), "n_ref": a + c, "n_stu": a + b,
            "a": a, "b": b, "c": c, "d": d,
            "p": U.mcnemar_exact(b, c), "delta": (b - c) / max(1, len(ids))}


def signflip_p(D: list[int]) -> float:
    """簇级精确符号翻转双侧 p：枚举 s∈{±1}^n，p = #{|Σ s_g D_g| ≥ |Σ D_g|}/2^n。

    `D_g = 0` 的组对统计量无贡献 ⇒ 剔除等价（⛔ 不是近似）。
    """
    nz = [d for d in D if d != 0]
    if not nz:
        return 1.0
    obs = abs(sum(nz))
    hit = 0
    for mask in range(1 << len(nz)):
        t = 0
        for i, d in enumerate(nz):
            t += d if (mask >> i) & 1 else -d
        if abs(t) >= obs:
            hit += 1
    return hit / (1 << len(nz))


def group_stats(t: dict, s: dict, groups: list[list[str]]) -> dict:
    """簇级：D_g = 基线错_g − rat 错_g；T = Σ D_g（≡ 逐题 b−c）。"""
    D = []
    for g in groups:
        e_t = sum(1 for i in g if not t[i])
        e_s = sum(1 for i in g if not s[i])
        D.append(e_t - e_s)
    return {"n_groups": len(groups), "D": D, "T": sum(D),
            "b": sum(1 for x in D if x > 0), "c": sum(1 for x in D if x < 0),
            "ties": sum(1 for x in D if x == 0),
            "n_nonzero": sum(1 for x in D if x != 0),
            "p": signflip_p(D)}


def guard_stats(base: dict, stu: dict, ids: list[str]) -> dict:
    """Δ₁ = 基线错题数 − rat 错题数（>0 ⇒ rat 更少错）。⚠ 只作 veto。"""
    e_b = sum(1 for i in ids if not base[i])
    e_s = sum(1 for i in ids if not stu[i])
    return {"n": len(ids), "err_base": e_b, "err_rat": e_s, "delta": e_b - e_s}


def decide(item: dict, grp: dict, guard: dict, alpha: float = ALPHA) -> tuple[str, list[str]]:
    """§29.11″：**簇级符号翻转**是唯一确认性检验；逐题 McNemar 只报不判。"""
    if grp["p"] < alpha and grp["T"] > 0:
        if guard["delta"] < 0:
            return "TIE", ["簇级主判显著为正（p=%.4g T=%+d），但 v1 回归守卫 Δ₁=%d < 0 ⇒ ⛔ 不许 WIN"
                           % (grp["p"], grp["T"], guard["delta"])]
        return "WIN", ["簇级主判显著为正且守卫通过"]
    if grp["p"] < alpha and grp["T"] < 0:
        return "LOSS", ["簇级主判显著为负（p=%.4g T=%+d）" % (grp["p"], grp["T"])]
    return "TIE", ["簇级主判不显著（p=%.4g ≥ %.2f）或 T=0 ⇒ 未定（⚠ 不得写成「方法无效」）"
                   % (grp["p"], alpha)]


# ───────────────────────────────────────────────────── 自证（准则 10：坏样本必须真红）
def _mk(n_groups: int, size: int, better: list[tuple[int, int]], worse: list[tuple[int, int]]):
    """better/worse = [(组号, 条数)]；返回 ids / 分组 / 基线 ok / rat ok。"""
    groups, ids = [], []
    for g in range(n_groups):
        gid = ["g%02d_%02d" % (g, j) for j in range(size)]
        groups.append(gid)
        ids.extend(gid)
    t = {i: False for i in ids}
    s = {i: False for i in ids}
    for g, k in better:
        for i in groups[g][:k]:
            t[i], s[i] = False, True
    for g, k in worse:
        for i in groups[g][size - k:]:
            t[i], s[i] = True, False
    return ids, groups, t, s


def selftest() -> int:
    bad = 0

    # ⓪ 恒等式：T = Σ D_g ≡ 逐题 b−c（§29.11″ 的「点估计不变」必须是真的）
    ids, groups, t, s = _mk(15, 16, [(0, 7), (3, 2)], [(5, 1), (9, 3)])
    m, g = item_stats(t, s, ids), group_stats(t, s, groups)
    ok = (g["T"] == m["b"] - m["c"])
    print("[selftest ⓪] T ≡ b−c ⇒ 期望相等 ｜ T=%+d b−c=%+d %s"
          % (g["T"], m["b"] - m["c"], "PASS" if ok else "FAIL"))
    bad += 0 if ok else 1

    # ① 已知坏：12 条增益全挤在 1 组、2 条回归散在 2 组。
    #    T=+10、逐题 McNemar p=0.0129（会误判 WIN），但簇级 p=8/8=1.0 ⇒ TIE。
    ids, groups, t, s = _mk(15, 16, [(0, 12)], [(1, 1), (2, 1)])
    m, g = item_stats(t, s, ids), group_stats(t, s, groups)
    v, why = decide(m, g, {"delta": +1})
    ok = (m["p"] < ALPHA and m["delta"] > 0 and g["T"] == 10
          and abs(g["p"] - 1.0) < 1e-12 and v == "TIE")
    print("[selftest ①] 集中效应：逐题 p=%.4g（<α）而簇级 p=%.4g ⇒ 期望 TIE ｜ %s %s"
          % (m["p"], g["p"], v, "PASS" if ok else "FAIL"))
    bad += 0 if ok else 1

    # ② 已知该绿：6 个组各改善 1 条（边界值）⇒ T=6，簇级 p=2/2^6=0.03125 ⇒ WIN。
    ids, groups, t, s = _mk(15, 16, [(k, 1) for k in range(6)], [])
    m, g = item_stats(t, s, ids), group_stats(t, s, groups)
    v, why = decide(m, g, {"delta": +1})
    ok = (abs(g["p"] - 0.03125) < 1e-12 and g["T"] == 6 and v == "WIN")
    print("[selftest ②] 边界：6 组×1 ⇒ 期望 p=0.03125 → WIN ｜ 实得 p=%.6g T=%+d → %s %s"
          % (g["p"], g["T"], v, "PASS" if ok else "FAIL"))
    bad += 0 if ok else 1

    # ③ 硬门：簇级显著为正，但 v1 守 Δ₁=−1 ⇒ 期望 TIE（⛔ 不许 WIN）。
    ids, groups, t, s = _mk(15, 16, [(k, 1) for k in range(12)], [])
    m, g = item_stats(t, s, ids), group_stats(t, s, groups)
    v, why = decide(m, g, {"delta": -1})
    ok = (g["p"] < ALPHA and v == "TIE" and any("守卫" in w for w in why))
    print("[selftest ③] 守卫 Δ₁<0 ⇒ 期望 TIE ｜ 实得 p=%.4g → %s %s"
          % (g["p"], v, "PASS" if ok else "FAIL"))
    bad += 0 if ok else 1

    # ④ 反向：6 个组各退 1 条 ⇒ T=−6、p=0.03125 ⇒ LOSS，且守卫为正**救不回来**。
    ids, groups, t, s = _mk(15, 16, [], [(k, 1) for k in range(6)])
    m, g = item_stats(t, s, ids), group_stats(t, s, groups)
    v, why = decide(m, g, {"delta": +5})
    ok = (g["p"] < ALPHA and g["T"] == -6 and v == "LOSS")
    print("[selftest ④] 反向 6 组×1 ⇒ 期望 LOSS ｜ 实得 p=%.6g T=%+d → %s %s"
          % (g["p"], g["T"], v, "PASS" if ok else "FAIL"))
    bad += 0 if ok else 1

    print("SELFTEST:", "PASS" if bad == 0 else "FAIL(%d)" % bad)
    return 0 if bad == 0 else 2


# ───────────────────────────────────────────────────── 主流程
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--seed", type=int, default=20261019)
    ap.add_argument("--v3-teacher", default=None)
    ap.add_argument("--v3-student", default=None)
    ap.add_argument("--v1-teacher", default=None)
    ap.add_argument("--v1-student", default=None)
    ap.add_argument("--alpha", type=float, default=ALPHA)
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    s = a.seed
    p3t = pathlib.Path(a.v3_teacher) if a.v3_teacher else RUNS / ("s%d_ruler3_arms_L0.json" % s)
    p3s = pathlib.Path(a.v3_student) if a.v3_student else RUNS / ("s%d_rat_r3_arms_L0_rat.json" % s)
    p1t = pathlib.Path(a.v1_teacher) if a.v1_teacher else RUNS / ("s%d_ruler1_arms_L0.json" % s)
    p1s = pathlib.Path(a.v1_student) if a.v1_student else RUNS / ("s%d_rat_r1_arms_L0_rat.json" % s)

    rows3 = read_rows(V3_DIR)
    rows1 = read_rows(V1_DIR)
    if len(rows3) != 240 or len(rows1) != 224:
        raise SystemExit("⛔ 尺子题数变了：v3=%d（期望 240）· v1=%d（期望 224）" % (len(rows3), len(rows1)))

    b3 = load_side(p3t, rows3, "v3 基线")
    s3 = load_side(p3s, rows3, "v3 rat")
    b1 = load_side(p1t, rows1, "v1 基线（守卫）")
    s1 = load_side(p1s, rows1, "v1 rat（守卫）")
    check_pair(b3, s3, s)
    check_pair(b1, s1, s)
    if not str(b3["corpus"] or "").replace("\\", "/").endswith("hard_ruler_v3"):
        raise SystemExit("⛔ v3 基线件的 corpus 不是 hard_ruler_v3：%s" % b3["corpus"])
    if not str(s3["corpus"] or "").replace("\\", "/").endswith("hard_ruler_v3"):
        raise SystemExit("⛔ v3 rat 件的 corpus 不是 hard_ruler_v3：%s" % s3["corpus"])

    print("═══ 落盘前必核的四个数（§29.11：n / n_ok / adapter / corpus）═══")
    for x in (b3, s3, b1, s1):
        print("  %-14s n=%d n_ok=%d adapter=%s corpus=%s"
              % (x["label"], x["n"], x["n_ok"], x["adapter"], x["corpus"]))

    # ①② v3（240 题 / 15 簇）
    ids3 = [r["id"] for r in rows3]
    by = {}
    for r in rows3:
        by.setdefault(r["skeleton_id"], []).append(r["id"])
    groups = [by[k] for k in sorted(by)]
    if len(groups) != 15 or any(len(g) != 16 for g in groups):
        raise SystemExit("⛔ skeleton 分组不是 15×16：%d 组，大小 %s"
                         % (len(groups), sorted({len(g) for g in groups})))
    item = item_stats(b3["ok"], s3["ok"], ids3)
    grp = group_stats(b3["ok"], s3["ok"], groups)
    if grp["T"] != item["b"] - item["c"]:                       # ⭐ 恒等式，⛔ 不是巧合
        raise SystemExit("⛔ T(%d) ≠ b−c(%d)：聚合与逐题不一致" % (grp["T"], item["b"] - item["c"]))

    # ③ 回归守卫 v1（222 = 224 − 2）
    ids1 = [r["id"] for r in rows1 if r["id"] not in GUARD_EXCLUDE]
    if len(ids1) != 222:
        raise SystemExit("⛔ 守卫分母 %d ≠ 222（排除集 = %s）" % (len(ids1), GUARD_EXCLUDE))
    dropped = [r["id"] for r in rows1 if r["id"] in GUARD_EXCLUDE]
    if sorted(dropped) != sorted(GUARD_EXCLUDE):
        raise SystemExit("⛔ 排除集不在 v1 里：%s" % dropped)
    guard = guard_stats(b1["ok"], s1["ok"], ids1)

    print()
    print("① 主判 v3 · 簇级精确符号翻转：15 组，非零 %d，平局 %d"
          % (grp["n_nonzero"], grp["ties"]))
    print("   D_g（基线错−rat错，按 skeleton 排序）：%s" % grp["D"])
    print("   T=%+d  p_cluster=%.6g  （方向计数 b_grp=%d c_grp=%d，仅描述）"
          % (grp["T"], grp["p"], grp["b"], grp["c"]))
    print("② 描述 · 逐题 McNemar（⚠ 伪重复，⛔ 不进判决）：n=%d a=%d b=%d c=%d d=%d"
          % (item["n"], item["a"], item["b"], item["c"], item["d"]))
    print("   n_ref=%d n_stu=%d  Δ=%+.4f  p_item=%.4g"
          % (item["n_ref"], item["n_stu"], item["delta"], item["p"]))
    print("③ 守卫 v1 · %d 题（排除 %s）：基线错=%d rat 错=%d Δ₁=%+d（⚠ 只作 veto）"
          % (guard["n"], "/".join(sorted(GUARD_EXCLUDE)), guard["err_base"], guard["err_rat"], guard["delta"]))
    v, why = decide(item, grp, guard, a.alpha)
    print()
    print("判决：%s ｜ %s" % (v, " · ".join(why)))
    print("VERDICT: %s" % v)
    return 0


if __name__ == "__main__":
    sys.exit(main())
