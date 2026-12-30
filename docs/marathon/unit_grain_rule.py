# -*- coding: utf-8 -*-
"""⚠ **聚合单位规则** —— 判「同一份读数，换聚合单位会不会改判」。

═══ 这条规则禁止什么（一条可判真假的禁令）═══
⛔ **禁止把「同一事实的 n 条同义改写」当成 n 个独立证据。**
违反的可测形态：题面级 p < 0.05，而事实级 p ≥ 0.05（或结论方向相反）。
⇒ 只要出现这种形态，**判决必须以事实级为准**，题面级只能作敏感性读数。

═══ 为什么它落在「评测/课程」这一面 ═══
生命周期 16 面里，`评测/课程` 是已判 `(A)` 且活着的一面（`A5 §2.5.1f`）。
本脚本把它的**禁令**补成一条可执行形态：禁令不再只说「课程顺序有可测差别」，
而是说「**单位错了会让同一个结果从显著变不显著**」—— 这两种说法都能被喂靶。

═══ 生产者 / 判者（A5 §2.5.1f 要求的四项，逐项对应）═══
- **谁生产输入**：任何带「事实键」的 tasks.jsonl（事实键 = `slots` 里构成一个不可再分事实的字段组合）
  + 至少两份 recs（教师、学生），recs 的 `id` 必须与 tasks 对齐。
- **谁在判**：本脚本（`--selftest` 自带已知坏样本，喂靶必须变红）。
- **禁止什么**：见上。
- **强制作出什么可测差别**：题面级与事实级的 `(b, c, p)` 三元组**都必须打印**；
  两者判决不一致时**必须打印 `DISAGREE` 并以事实级收口**。

═══ 三种聚合（⛔ 不提供「挑一个」的开关：三种全打）═══
1. `item` —— 每条题面算 1 票（⚠ 这是**通常被误用**的那个）；
2. `fact_maj` —— 每个事实取**多数**（n_i 条里 ≥ ceil((n_i+1)/2) 条对）；
3. `fact_all` —— 每个事实**全对**才算对（最严）。

用法：
  python -X utf8 docs/marathon/unit_grain_rule.py --selftest          # 喂靶（准则 10）
  python -X utf8 docs/marathon/unit_grain_rule.py \
      --dir logs/tmp/_mc4/hard_ruler_v1 \
      --teacher logs/tmp/_mc4/hard_ruler_v1/deepseek-flash_teacher_v5.json \
      --student 'logs/tmp/_mc4/_ruler_runs/*ruler1_arms_L*.json' \
      --fact-keys slots.industry,slots.sw --only-sub-axis magnet_collq
⚠ 本脚本**不重算** `ok`：它读现成的布尔读数。strict/lenient 的解析在 `four_arm_verdict.py`，
   ⛔ 本脚本不复制那套解析（避免第二个尺子）。
"""
from __future__ import annotations

import argparse
import glob
import json
import pathlib
import sys
from collections import defaultdict
from math import comb


# ───────────────────────────────────────────────────────────── 精确 McNemar
def mcnemar_exact(b: int, c: int) -> float:
    """双侧精确 McNemar（二项精确检验的原式：p = 2·Σ_{i≤min(b,c)} C(n,i)/2^n）。"""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2.0 * sum(comb(n, i) for i in range(k + 1)) / 2.0 ** n)


# ───────────────────────────────────────────────────────────── 事实键
def fact_key(item: dict, spec: str):
    """`spec` = 逗号分隔的 `a.b.c` 路径；返回元组。缺键 ⇒ 抛（⛔ 不静默补 None）。"""
    out = []
    for part in spec.split(","):
        cur = item
        for seg in part.strip().split("."):
            if not isinstance(cur, dict) or seg not in cur:
                raise KeyError("事实键缺字段：%r（题 %s）" % (part, item.get("id")))
            cur = cur[seg]
        out.append(cur)
    return tuple(out)


# ───────────────────────────────────────────────────────────── 三种聚合
def aggregate(ok: dict, ids_by_fact: dict, mode: str) -> dict:
    out = {}
    for k, ids in ids_by_fact.items():
        vals = [bool(ok.get(i)) for i in ids]
        if mode == "item":
            raise AssertionError("item 模式不聚合到事实")
        if mode == "fact_all":
            out[k] = all(vals)
        elif mode == "fact_maj":
            # ⚠ 「多数」= **严格过半**（n=4 ⇒ ≥3/4）。⛔ 不是「≥ 一半」——两者在偶数 n 上差一整条。
            out[k] = sum(vals) * 2 > len(vals)
        else:
            raise ValueError(mode)
    return out


def compare(teacher_ok: dict, student_ok: dict, ids_by_fact: dict, mode: str):
    """返回 (n_ref, n_stu, b, c, p)。b = 学生对·教师错；c = 教师对·学生错。"""
    if mode == "item":
        ids = [i for v in ids_by_fact.values() for i in v]
        b = sum(1 for i in ids if student_ok.get(i) and not teacher_ok.get(i))
        c = sum(1 for i in ids if teacher_ok.get(i) and not student_ok.get(i))
        return (sum(1 for i in ids if teacher_ok.get(i)), sum(1 for i in ids if student_ok.get(i)),
                b, c, mcnemar_exact(b, c))
    T = aggregate(teacher_ok, ids_by_fact, mode)
    S = aggregate(student_ok, ids_by_fact, mode)
    b = sum(1 for k in T if S[k] and not T[k])
    c = sum(1 for k in T if T[k] and not S[k])
    return sum(T.values()), sum(S.values()), b, c, mcnemar_exact(b, c)


def verdict_of(b: int, c: int, p: float, alpha: float) -> str:
    if p >= alpha:
        return "TIE"
    return "STUDENT" if b > c else "TEACHER"


# ───────────────────────────────────────────────────────────── 自证（准则 10）
def selftest() -> int:
    """两个已知样本：① 三口径**判决不一致**（必须报 DISAGREE）② 三口径**一致**（必须报 AGREE）。
    ⚠ 只喂「已知好的」不算自证 —— 必须同时喂「已知坏的」。"""
    # ① 已知坏：4 个事实 × 4 条改写。教师只在题面级显得差（每事实 1/4），事实级全错/全对一致。
    #    构造：学生对 → 每个事实 4/4；教师对 → 每个事实恰好 1/4（题面级 4/16，事实级 0/4）。
    #    题面级 b=12,c=0 ⇒ p=4.9e-4（显著）；事实级 b=4,c=0 ⇒ p=0.125（不显著）⇒ DISAGREE。
    T, S, ids = {}, {}, {}
    for f in range(4):
        ks = []
        for j in range(4):
            i = "f%d_%d" % (f, j)
            ks.append(i)
            S[i] = True
            T[i] = (j == 0)          # 教师每事实只对 1 条
        ids[("fact", f)] = ks
    r = {m: compare(T, S, ids, m) for m in ("item", "fact_maj", "fact_all")}
    v = {m: verdict_of(x[2], x[3], x[4], 0.05) for m, x in r.items()}
    print("[selftest ①] 已知坏样本：" + " · ".join(
        "%s b=%d c=%d p=%.4g -> %s" % (m, r[m][2], r[m][3], r[m][4], v[m]) for m in r))
    ok1 = (v["item"] == "STUDENT" and v["fact_all"] == "TIE"
           and v["fact_maj"] == "TIE")
    print("   期望 item=STUDENT、事实两口径=TIE ⇒", "PASS" if ok1 else "FAIL")

    # ② 已知好（该绿的）：6 个事实，学生全对、教师全错 ⇒ 三口径都说 STUDENT，且应报 AGREE。
    #    ⚠ n_fact 必须 ≥6：事实级最小可达 p = 2·(1/2)^n ⇒ n=3 时 p=0.25，**闸恒不开**（MC 地板同族）。
    T2, S2, ids2 = {}, {}, {}
    for f in range(6):
        ks = []
        for j in range(4):
            i = "g%d_%d" % (f, j)
            ks.append(i); S2[i] = True; T2[i] = False
        ids2[("fact", f)] = ks
    r2 = {m: compare(T2, S2, ids2, m) for m in ("item", "fact_maj", "fact_all")}
    v2 = {m: verdict_of(x[2], x[3], x[4], 0.05) for m, x in r2.items()}
    print("[selftest ②] 已知该绿样本：" + " · ".join(
        "%s b=%d c=%d p=%.4g -> %s" % (m, r2[m][2], r2[m][3], r2[m][4], v2[m]) for m in r2))
    ok2 = len(set(v2.values())) == 1 and v2["item"] == "STUDENT"
    print("   期望三口径一致且 = STUDENT ⇒", "PASS" if ok2 else "FAIL")

    print("SELFTEST:", "PASS" if (ok1 and ok2) else "FAIL")
    return 0 if (ok1 and ok2) else 2


# ───────────────────────────────────────────────────────────── 主流程
_VERDICT = None


def _verdict_mod():
    """⭐ 借**冻结的判决器**的 `details_to_ok`（⛔ 不在这里复制一套 strict 解析 —— 第二个尺子）。"""
    global _VERDICT
    if _VERDICT is None:
        import importlib.util
        p = pathlib.Path(__file__).with_name("four_arm_verdict.py")
        spec = importlib.util.spec_from_file_location("_fav_frozen", p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _VERDICT = m
    return _VERDICT


def load_recs(path: str, items_by_id: dict | None = None, caliber: str = "lenient") -> dict:
    """返回 `{id: bool}`。`caliber='strict'` 时走冻结判决器的 `details_to_ok`。
    ⚠ strict 的 `None`（解不出申万名）**按判不了计 False**，并把条数打印出来（⛔ 不静默）。"""
    obj = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    recs = obj["recs"] if isinstance(obj, dict) and "recs" in obj else obj
    if isinstance(recs, dict):                      # 学生件：{"detailed": {...}}
        det = recs.get("detailed")
        if det is None:
            raise SystemExit("⛔ 认不出这份件的结构：%s" % path)
        recs = det if isinstance(det, list) else det.get("R_nf4")
    if caliber == "lenient":
        return {r["id"]: bool(r["ok"]) for r in recs}
    m = _verdict_mod()
    out = m.details_to_ok(recs, items_by_id or {})
    st = out["strict"]
    n_none = sum(1 for v in st.values() if v is None)
    if n_none:
        print("  ⚠ %s：strict 判不了 %d / %d 条（按 False 计）" % (pathlib.Path(path).name, n_none, len(st)))
    return {k: bool(v) for k, v in st.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--dir")
    ap.add_argument("--teacher")
    ap.add_argument("--student", nargs="*", default=[])
    ap.add_argument("--fact-keys", default="slots.industry,slots.sw")
    ap.add_argument("--only-sub-axis", default=None)
    ap.add_argument("--caliber", choices=("lenient", "strict"), default="lenient",
                    help="⚠ 主判是 strict（four_arm_verdict.py:137）；两个口径都必须报")
    ap.add_argument("--alpha", type=float, default=0.05)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.dir and a.teacher):
        raise SystemExit("⛔ 需要 --dir 与 --teacher（或 --selftest）")

    rows = [json.loads(l) for l in
            (pathlib.Path(a.dir) / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.only_sub_axis:
        rows = [r for r in rows if r.get("sub_axis") == a.only_sub_axis]
    ids_by_fact = defaultdict(list)
    for r in rows:
        ids_by_fact[fact_key(r, a.fact_keys)].append(r["id"])
    n_item = sum(len(v) for v in ids_by_fact.values())
    n_fact = len(ids_by_fact)
    print("事实键 = %s ｜ 题面 %d ｜ 事实 %d ｜ 平均 %.2f 条/事实"
          % (a.fact_keys, n_item, n_fact, n_item / max(1, n_fact)))
    if n_fact == n_item:
        print("⚠ 题面数 == 事实数 ⇒ 本件**没有**同义改写结构，单位规则不改变任何结论（仍照打三个口径）。")

    items_by_id = {r["id"]: (r.get("slots") or {}).get("sw") for r in rows}
    print("口径 = %s%s" % (a.caliber, "（⭐ 主判）" if a.caliber == "strict" else ""))
    T = load_recs(a.teacher, items_by_id, a.caliber)
    missing = [i for v in ids_by_fact.values() for i in v if i not in T]
    if missing:
        raise SystemExit("⛔ 教师件缺 %d 条（⛔ 不许静默计 0）：%s" % (len(missing), missing[:5]))

    paths = [p for pat in a.student for p in glob.glob(pat)]
    if not paths:
        raise SystemExit("⛔ 没有学生件")
    print()
    hdr = "%-30s %-9s %8s %8s %6s %6s %9s %s" % ("学生件", "口径", "n_ref", "n_stu", "b", "c", "p", "判决")
    print(hdr); print("-" * len(hdr))
    disagree, ALL_VS = [], []
    for p in sorted(paths):
        S = load_recs(p, items_by_id, a.caliber)
        vs = {}
        name = pathlib.Path(p).name
        for m in ("item", "fact_maj", "fact_all"):
            nref, nstu, b, c, pv = compare(T, S, ids_by_fact, m)
            v = verdict_of(b, c, pv, a.alpha)
            vs[m] = v
            print("%-30s %-9s %8d %8d %6d %6d %9.4g %s" % (name, m, nref, nstu, b, c, pv, v))
        ALL_VS.append((name, vs))
        if len(set(vs.values())) > 1:
            disagree.append((name, vs))
        print()

    print("按口径汇总（STUDENT / TIE / TEACHER，共 %d 份）：" % len(paths))
    for m in ("item", "fact_maj", "fact_all"):
        c = {"STUDENT": 0, "TIE": 0, "TEACHER": 0}
        for _name, _vs in [(n, v) for n, v in ALL_VS]:
            c[_vs[m]] += 1
        print("  %-9s %d / %d / %d" % (m, c["STUDENT"], c["TIE"], c["TEACHER"]))

    if disagree:
        print("DISAGREE —— 聚合单位改变了判决（%d/%d 份学生件）：" % (len(disagree), len(paths)))
        for name, vs in disagree:
            print("  %s  %s" % (name, vs))
        print("⇒ **必须以事实级为准**（`fact_all` 最严；`fact_maj` 作敏感性）。")
        print("RESULT: DISAGREE")
    else:
        print("AGREE —— 三个口径判决一致，单位不影响结论。")
        print("RESULT: AGREE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
