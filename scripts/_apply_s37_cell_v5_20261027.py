# -*- coding: utf-8 -*-
"""**v5 的判决件** —— PREREG §45.4 ② 的那条命令（⚠ 本件**没有 `--g1` 参数**）。

⭐ 为什么不是给 v3 那件加 `--g1` 的开关（准则：「修判决口径时加开关 = 制造事后挑口径的空间」）：
   v5 的域里 **G1 根本不存在**（G1 的语义是「准不准开训**下一臂**」，而 §37.2 逐字写着本批
   确认性臂只有 v3、v5 两个 ⇒ v5 之后没有下一臂）。若把「G1 缺省=绿」做成一个开关，
   同一个开关就能让 v3 在 `STOP:*` 时也落 B/C/D。
   ⇒ 另立一个**入口**，它连 `--g1` 这个参数都没有 —— 不是「开关的默认值不同」，是**这条路不存在**。

⛔ 本件不定义任何新判据。它用的每一条都来自 **PREREG §45**（逐字）：
   · B/C/D 的阈值与动作          ← §45.1（照抄 §37.3）· 阈值常量**直接 import** v3 那件（准则 23）
   · P1/P2/P3/P4(`ok is None`)    ← §45.1（与 v3 同一套，代码复用 `_io_pre()`）
   · **P5 预算与题集**（§45.2(2)）← 两侧 `max_new_tokens`=4096 且 `corpus_n`=1095
   · E 格 = 判不了                ← §45.2(2)
   · D 格的归因岔口 = H1/H2       ← §45.2(3)

用法:
    python -X utf8 scripts/_apply_s37_cell_v5_20261027.py --selftest     # 19 例 + 等价性网格
    python -X utf8 scripts/_apply_s37_cell_v5_20261027.py               # 真跑（落 VERDICT_CELL_V5.json）
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pathlib
import sys
import time

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
V3_TOOL = REPO / "scripts/_apply_s37_cell_20261027.py"

V5_EXP = REPO / "logs/tmp/_mc4/v5_experiment_20261026"
RUN = REPO / "logs/holdout/tc1095_run_20261026"

ARM = V5_EXP / "ARM_VERDICT_V5.json"
READOUT = V5_EXP / "READOUT_V5.json"
EV_ARM = REPO / "logs/tmp/_mc4/evals_v5_20261026/s20261019_tc1095_arms_v5_20261026.json"
EV_BASE = RUN / "s20261019_tc1095_distill_v2_magnet_v2_arm_7b.json"
EV_TEACHER = RUN / "deepseek-flash_teacher.json"
OUT = V5_EXP / "VERDICT_CELL_V5.json"

BUDGET_EXPECT = 4096        # §45.2(2) P5
CORPUS_N_EXPECT = 1095      # §45.2(2) P5


def _load_v3():
    spec = importlib.util.spec_from_file_location("apply_s37_v3", V3_TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V3 = _load_v3()

# ⚠ B/C 两格**逐字取自** v3 那件的 CELLS（⛔ 不重打，重打就会漂）。
CELLS = {
    "B": V3.CELLS["B"],
    "C": V3.CELLS["C"],
    # D 格：动作照 §37.3 D 的骨架，归因岔口换成 §45.2(3)（⛔ 不用 §36.13）
    "D": "p≥0.05 ⇒ 记「未达标」，归因落到 §44.6 的 H1/H2 之一或多（⚠ v5 的 p 是**多处理联合效应**，"
         "⛔ 归到任何单轴；v5 语料 = replaced162/dropped162/A68 B1=30 B2=15 C=31 D=18）。"
         "⛔ 只写「模型学不会」；⛔ 拿 v5 的读数回头解释 v3",
    "E": "读数前置不成立 ⇒ **判不了（INVALID）**：先做根因，⛔ 不许写成 B/C/D 中任何一格，"
         "⛔ 不许写成「未达标」",
}


def _check_p5(pre: dict, ro: dict, fails: list[str]) -> None:
    """§45.2(2) P5：两侧预算与题集。⛔ 缺键 = 判不了（⛔ 不把「没读到」当 4096）。"""
    read_err = bool(pre.get("errors"))
    for tag in ("arm", "base"):
        mn = pre.get("%s_max_new_tokens" % tag)
        cn = pre.get("%s_corpus_n" % tag)
        ro["%s_max_new_tokens" % tag] = mn
        ro["%s_corpus_n" % tag] = cn
        if read_err:
            continue
        if mn is None:
            fails.append("P5 %s 件 max_new_tokens 缺失 ⇒ 判不了（⛔ 缺 ≠ 4096）" % tag)
        elif mn != BUDGET_EXPECT:
            fails.append("P5 %s 件 max_new_tokens=%r ≠ %d ⇒ 两侧预算不同时不可配对"
                         % (tag, mn, BUDGET_EXPECT))
        if cn is None:
            fails.append("P5 %s 件 corpus_n 缺失 ⇒ 判不了（⛔ 缺 ≠ 1095）" % tag)
        elif cn != CORPUS_N_EXPECT:
            fails.append("P5 %s 件 corpus_n=%r ≠ %d ⇒ 题集不同时不可配对"
                         % (tag, cn, CORPUS_N_EXPECT))


def decide_v5(arm: dict, pre: dict) -> tuple[str | None, list[str], dict]:
    """纯函数。返回 (cell|None, fails, readouts)。None ⇒ **E 格（判不了，rc=2）**。

    ⚠ 与 v3 的 `decide()` 唯一的差别就是**没有 G1 那一段**；其余全部调同一个函数。
    """
    fails: list[str] = []
    ro: dict = {}
    V3._io_pre(pre, ro, fails)          # P1 / P2 / P4(`ok is None`) / P3
    _check_p5(pre, ro, fails)           # P5
    V3._k_and_p(arm, ro, fails)         # §41 三个分母 + b/c/p
    if fails:
        return None, fails, ro
    return V3._cell_from_p(ro)          # B/C/D（阈值 = v3 模块常量）


# --------------------------------------------------------------------------- selftest
_R = 79 / 4096      # b=10, c=2 ⇒ p≈0.0193（与 v3 selftest 同一常数）


def _pre(**kw) -> dict:
    d = {"errors": [], "preflight_rc": 0,
         "arm_truncation_n": 0, "base_truncation_n": 0,
         "arm_ok_none_n": 0, "base_ok_none_n": 0,
         "teacher_trunc_n": 0, "teacher_n": 1095,
         "arm_max_new_tokens": 4096, "base_max_new_tokens": 4096,
         "arm_corpus_n": 1095, "base_corpus_n": 1095}
    d.update(kw)
    return d


def _arm(p: float = _R, **kw) -> dict:
    k = {"n_K": 906, "n_covered": 906,
         "vs_teacher": {"n_paired": 906, "b": 10, "c": 2, "p_student_gt_teacher": p}}
    k.update(kw)
    return {"K_measured": k}


def _selftest() -> int:
    ok = True

    def chk(tag, got, want):
        nonlocal ok
        good = got == want
        ok = ok and good
        print("%s %-52s 期望 %-6s ⇒ %s" % ("✓" if good else "🔴", tag, want, got))
        return good

    cases = [
        ("干净件 p=0.0193 ⇒ B", _arm(), _pre(), "B"),
        ("p=0.0300 ⇒ C（探索性）", _arm(0.03), _pre(), "C"),
        ("p=0.0499 ⇒ C", _arm(0.0499), _pre(), "C"),
        ("p=0.0500 ⇒ D（边界归 D）", _arm(0.05), _pre(), "D"),
        ("p=0.320281（v3 实测值）⇒ D", _arm(0.320281), _pre(), "D"),
        ("p=0.0001 ⇒ B", _arm(1e-4), _pre(), "B"),
    ]
    for tag, a, p_, want in cases:
        chk(tag, decide_v5(a, p_)[0], want)

    bad = [
        ("preflight rc=2 ⇒ E", _arm(), _pre(preflight_rc=2)),
        ("学生腿 truncation_n=3 ⇒ E", _arm(), _pre(arm_truncation_n=3)),
        ("基线腿 truncation_n=1 ⇒ E", _arm(), _pre(base_truncation_n=1)),
        ("学生腿 ok=None 1 条 ⇒ E", _arm(), _pre(arm_ok_none_n=1)),
        ("老师腿截断 1 条 ⇒ E", _arm(), _pre(teacher_trunc_n=1)),
        ("学生腿 max_new=256 ⇒ E", _arm(), _pre(arm_max_new_tokens=256)),
        ("基线腿 corpus_n=1094 ⇒ E", _arm(), _pre(base_corpus_n=1094)),
        ("max_new 缺失 ⇒ E", _arm(), _pre(arm_max_new_tokens=None)),
        ("corpus_n 缺失 ⇒ E", _arm(), _pre(arm_corpus_n=None)),
        ("n_K=905 ⇒ E", _arm(n_K=905), _pre()),
        ("n_paired=905 ⇒ E", _arm(vs_teacher={"n_paired": 905, "b": 10, "c": 2,
                                              "p_student_gt_teacher": _R}), _pre()),
        ("p 缺失 ⇒ E", _arm(vs_teacher={"n_paired": 906, "b": 10, "c": 2}), _pre()),
        ("K_measured 缺失 ⇒ E", {}, _pre()),
    ]
    for tag, a, p_ in bad:
        cell, fails, _ro = decide_v5(a, p_)
        good = cell is None and bool(fails)
        ok = ok and good
        print("%s %-52s 期望 判不了  ⇒ %s（%s）"
              % ("✓" if good else "🔴", tag, cell, (fails[0][:60] if fails else "无理由")))

    # ⭐ 等价性网格：凡是 v3 的格域也定义的地方（G1 绿），两件必须落**同一格**。
    #   ⇒ 这证明「v5 少的是 G1 那一段，多的是 P5」，⛔ 不是另一套阈值。
    drift = []
    for i in range(0, 1001):
        p = i / 1000.0
        a = _arm(p)
        v5cell = decide_v5(a, _pre())[0]
        v3cell = V3.decide(a, {"verdict": "PASS_PROCEED_V5", "fired": None}, _pre())[0]
        if v5cell != v3cell:
            drift.append((p, v5cell, v3cell))
    ok = ok and not drift
    print("%s p 网格 0.000–1.000（1001 点）· v5 与 v3 落格一致  差异=%s"
          % ("✓" if not drift else "🔴", drift[:3] if drift else "无"))

    print("\nSELFTEST %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 2


# --------------------------------------------------------------------------- main
def _load(p: pathlib.Path, what: str) -> tuple[dict, str | None]:
    if not p.exists():
        return {}, "缺 %s：%s" % (what, p)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:      # noqa: BLE001
        return {}, "读不动 %s：%r" % (what, e)
    if not isinstance(d, dict):
        return {}, "%s 顶层不是对象（%r）" % (what, type(d).__name__)
    return d, None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--arm", default=str(ARM))
    ap.add_argument("--readout", default=str(READOUT))
    ap.add_argument("--eval", default=str(EV_ARM))
    ap.add_argument("--base-eval", default=str(EV_BASE))
    ap.add_argument("--teacher-eval", default=str(EV_TEACHER))
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()

    if a.selftest:
        return _selftest()

    out = pathlib.Path(a.out)
    if out.exists():
        print("⛔ %s 已存在 ⇒ 不覆盖（append-only，⛔ 不给事后挑口径的空间）" % out)
        return 2

    arm, e1 = _load(pathlib.Path(a.arm), "ARM_VERDICT_V5")
    errs = [e for e in (e1,) if e]
    if errs:
        print("⛔ 判不了：")
        for e in errs:
            print("  · " + e)
        return 2

    pre = V3.collect_pre(pathlib.Path(a.readout), pathlib.Path(a.eval),
                         pathlib.Path(a.base_eval), pathlib.Path(a.teacher_eval))
    cell, fails, ro = decide_v5(arm, pre)
    print("判据原值：⚠ **G1 不在 v5 的域里**（§45.2(1)）· n_K=%r n_covered=%r n_paired=%r · "
          "b=%r c=%r · p=%r" % (ro.get("n_K"), ro.get("n_covered"), ro.get("n_paired"),
                                ro.get("b"), ro.get("c"), ro.get("p")))
    print("前置读数：preflight_rc=%r · 截断 学生=%r 基线=%r 老师=%r/%r 条 · "
          "预算 学生=%r 基线=%r · 题集 学生=%r 基线=%r"
          % (ro.get("preflight_rc"), ro.get("arm_truncation_n"), ro.get("base_truncation_n"),
             ro.get("teacher_trunc_n"), ro.get("teacher_n"),
             ro.get("arm_max_new_tokens"), ro.get("base_max_new_tokens"),
             ro.get("arm_corpus_n"), ro.get("base_corpus_n")))
    if cell is None:
        print("\n⛔ 落 **E 格（判不了）**（%d 条红）：" % len(fails))
        for f in fails:
            print("  · " + f)
        return 2

    print("\n⭐ 落在格 %s：%s" % (cell, CELLS[cell]))
    payload = {"_what": "PREREG §45 · v5 判决（确定性；⛔ 不含任何新判据；⚠ v5 无 G1）",
               "_caliber": "§45.1（与 v3 同参、同一冻结老师件）· §45.2（无 G1 / P5 / E 格 / H1H2）",
               "_when": time.strftime("%Y-%m-%d %H:%M:%S"),
               "cell": cell, "action": CELLS[cell], "readouts": ro}
    tmp = out.with_name("%s.%d.tmp" % (out.name, os.getpid()))
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(str(tmp), str(out))
    print("落盘 %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
