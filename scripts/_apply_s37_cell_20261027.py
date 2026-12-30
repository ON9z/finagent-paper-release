# -*- coding: utf-8 -*-
"""**把 PREREG §37.3 的四格 A/B/C/D 变成 rc** —— 出数当天 ⛔ 不靠我在有读数的情况下挑口径。

⭐ 为什么要有它：§37 开头自己写着「写这一节的唯一目的：让 07:3x 的我在有读数的情况下无法挑口径」。
   但只要执行者仍是**我读 JSON 再对照表格**，那条目的就没达成（人读 == 没有闸）。
   本件只做一件事：**读三个字段 → 落在唯一一格 → 打印判据原值与动作**。

⛔ 本件**不定义任何新判据**。它用的每一条都来自已冻结的文本/件：
   · 四格的条件与动作  ← PREREG_V5_AXES_20261026.md §37.3（逐字：A=G1 触发 · B=p<0.025 ·
                          C=0.025≤p<0.05 · D=p≥0.05）
   · α′ = 0.025        ← 同件 §37.2（Bonferroni m=2）
   · p 的定义          ← 同件 §37.1（单侧精确 McNemar，K 集 906，学生 vs 冻结老师 783）
   · 三个分母必须 ==906 ← 同件 §41（实测 906/906，零暴露；这里把它变成硬前置）

⚠ 口径（⛔ 别读错）：`p` 取 `ARM_VERDICT_V3.json → K_measured.vs_teacher.p_student_gt_teacher`，
   **⛔ 不是** `p_arm_gt_base`（那是「vs 744 基线」，§37.1 明确不作主判据）。

⭐ 2026-10-27 03:4x 加**两条前置**（红队指出，我复核为真；两条都**只能把「会判」变「判不了」**）：
  P1 `READOUT_V3.json` 必须存在且 `steps[preflight].rc == 0`
     —— 依据是产出方**自己声明的依赖**（`_chain_v5_20261026.py:241` 逐字：
        「顺序是**有依赖**的：preflight 先证『这两份件能配对』（否则后面三个数的分母都不可信）」）。
     ⚠ 但 `:273` 只 append、**不 break** ⇒ 这条依赖在链里其实**没人执行**。
  P2 **学生腿 + 基线腿**的 `truncation_n` 必须都是 **0**
     —— `_arm_verdict` 的 `load_okmap` 只读 `id/ok`，**不查截断**；
        而 `_s_cell_verdict.py:81-83` 逐字记着方向：「**学生**截断 3 条 ⇒ c 0→3 ⇒ SURPASS 塌成 NOT_SURPASS」。
        ⇒ 截断会**低估学生**，p 偏向「未达标」，而三个分母仍可能都 == 906。
     （2026-10-27 03:4x 实测：A/A 件与 744 基线件 truncation_n 都 = 0 · max_new 都 = 4096 · corpus_n 都 = 1095。）
  P3 **老师腿**的截断数必须 == 0 —— ⚠ 这一条 03:5x 才补上，补的理由是 P2 **只装了半个闸**（准则 18）：
     同件 `_s_cell_verdict.py:80` 逐字记着**反方向**：「**老师**截断 5 条 ⇒ b 8→13 ⇒ 仍是 SURPASS
     （**假 SURPASS 来自这一侧**）」。而 §37.1 的 p 正是 b 的函数 ⇒ 老师腿截断会造**假达标**，
     也就是 §十红线里的「包装成功」。⭐ 老师件的截断不在 `truncation_n` 里（该件只有 `meta`/`recs`），
     而在**逐条** `finish_votes` —— 事实粒度就是这一条（准则 29）。
     （2026-10-27 03:5x 实测：`finish_votes` 分布 **1095/1095 全是 ('stop','stop','stop')** ⇒ 截断 **0/1095**；
       同一遍复算 `ok` 总数 **783** == 预注册的老师 783 —— 这条常量在文件里**能重现**。）

用法:
    python -X utf8 scripts/_apply_s37_cell_20261027.py --selftest
    python -X utf8 scripts/_apply_s37_cell_20261027.py            # 真跑（落 VERDICT_CELL_V3.json）
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import time

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
V3_EXP = REPO / "logs/tmp/_mc4/v3_experiment_20261026"
V5_EXP = REPO / "logs/tmp/_mc4/v5_experiment_20261026"

ARM = V3_EXP / "ARM_VERDICT_V3.json"
G1 = V5_EXP / "GATE_G1.json"
READOUT = V3_EXP / "READOUT_V3.json"
EV_ARM = REPO / "logs/tmp/_mc4/evals_v3_20261026/s20261019_tc1095_arms_v3_20261026.json"
EV_BASE = REPO / "logs/holdout/tc1095_run_20261026/s20261019_tc1095_distill_v2_magnet_v2_arm_7b.json"
# ⚠ 老师件与上面两份**形状不同**（只有 meta/recs，逐条带 finish_votes）——
#   路径取自 `_chain_v5_20261026.py:214` `TEACHER = RUN / "deepseek-flash_teacher.json"`（同一份）。
EV_TEACHER = REPO / "logs/holdout/tc1095_run_20261026/deepseek-flash_teacher.json"
TRUNC_TOKENS = ("length", "max_tokens", "max_new_tokens")
OUT = V3_EXP / "VERDICT_CELL_V3.json"

ALPHA_MAIN = 0.025          # §37.2: m=2 ⇒ 0.05/2
ALPHA_LOOSE = 0.05          # §37.3 C 的上界
N_EXPECT = 906              # §37.1 / §41

# ⚠ 2026-10-27 04:4x 订正：原文本是 §37.3 的**缩写版**，丢了两条明文禁令 ——
#   「v5 照常」（B/C/D 都有）与「⛔ 用 v5 的读数回头解释 v3」（D）。
#   判决件是明天早上**我唯一会照读的那段字** ⇒ ⛔ 不许比冻结的计划窄。
#   ⚠ 判据仍是 §37.3 本身；这里只保证「读这一段不会漏掉禁令」。
CELLS = {
    "A": "G1 触发（STOP:*）⇒ 停在训练之前；按 GATE_G1.json 的 fired 分支做根因"
         "（回归面⇒压契约块；K 破 729⇒§35 P3）。⛔ 照常训 v5",
    "B": "确认性达标（p<0.025）⇒ 第一次达标：写台账+快照+goal-10sections §九；v5 照常"
         "（作二次确认+轴分解）。⛔ 宣布「全面超越老师」—— 只对 K 层 906 题、冻结老师读数成立（R5/R6）",
    "C": "0.025≤p<0.05 ⇒ 记「探索性显著、确认性不成立」；v5 照常。"
         "⛔ 写成「显著」；⛔ 事后把 m 改成 1",
    "D": "p≥0.05 ⇒ 记「未达标」，归因必须落到 §36.13 的并列候选之一或多；v5 照常跑完再定方向。"
         "⛔ 只写「模型学不会」；⛔ 用 v5 的读数回头解释 v3",
}


def _io_pre(pre: dict, ro: dict, fails: list[str]) -> bool:
    """P1 / P2 / P4(`ok is None`) / P3 —— **原样从 `decide()` 搬出**，判据一字未改。

    ⭐ 为什么是搬家而不是复制：v5 的格域里**没有 G1**（PREREG §45.2(1)），却要用**同一套**
       前置；复制一份 ⇒ 两处日后必漂（准则 23）。返回 `read_err`。
    """
    # ---------- 前置 0：读数链与截断 ----------
    # ⚠ 分工：`collect_pre()` 只报**读不到**（errors）；**值该不该放行由这里判** ——
    #   否则这条判据就只能靠 IO 层触发，喂纯字典的 selftest 永远测不到（03:4x 首版就是这么假绿的）。
    read_err = bool(pre.get("errors"))
    if read_err:
        fails.extend(pre["errors"])

    pf = pre.get("preflight_rc")
    ro["preflight_rc"] = pf
    if not read_err:
        if pf is None:
            fails.append("P1 没读到 preflight 的 rc ⇒ 判不了（⛔ 不把「没跑」当「通过」）")
        elif pf != 0:
            fails.append("P1 preflight rc=%r ⇒ 两份件不保证能配对（`_readout_v3:241` 自己声明的"
                         "依赖）⇒ 后面三个分母都不可信" % (pf,))

    for tag in ("arm", "base"):
        tn = pre.get("%s_truncation_n" % tag)
        ro["%s_truncation_n" % tag] = tn
        if read_err:
            continue
        if tn is None:
            fails.append("P2 %s 件 truncation_n 缺失 ⇒ 判不了（⛔ 查询失败 ≠ 0 条截断）" % tag)
        elif not isinstance(tn, int) or isinstance(tn, bool):
            fails.append("P2 %s 件 truncation_n=%r 不是整数 ⇒ 判不了" % (tag, tn))
        elif tn != 0:
            fails.append("P2 %s 件 truncation_n=%d ⇒ 截断会**低估学生**（`_s_cell_verdict:81-83`），"
                         "p 偏向「未达标」而三个分母仍可能都 == 906" % (tag, tn))

    # P4 `ok is None`（缺判决）—— ⚠ 两侧口径相反：`_arm_verdict:99` 把 None 当**答错**，
    #   `_s_cell_verdict:103` 则是**跳过**。主判据走前者 ⇒ 一条 None 静默把 p 往「未达标」推，
    #   而三个分母仍可全是 906、truncation 仍 0 ⇒ 现有前置一条都看不见它。
    for tag in ("arm", "base"):
        on = pre.get("%s_ok_none_n" % tag)
        ro["%s_ok_none_n" % tag] = on
        if read_err:
            continue
        if on is None:
            fails.append("P4 %s 件 `ok is None` 的条数缺失 ⇒ 判不了（⛔ 缺判决 ≠ 答错）" % tag)
        elif not isinstance(on, int) or isinstance(on, bool):
            fails.append("P4 %s 件 `ok is None` 条数=%r 不是整数 ⇒ 判不了" % (tag, on))
        elif on != 0:
            fails.append("P4 %s 件有 %d 条 `ok is None` ⇒ 主判据会把它们算成**答错**"
                         "（`_arm_verdict:99`）而 `_s_cell_verdict:103` 会跳过 ⇒ 同一份件两套口径，"
                         "p 被静默往「未达标」推" % (tag, on))

    # P3 老师腿（方向相反：造**假达标**）。⚠ 粒度 = 逐条 finish_votes（准则 29）。
    tt = pre.get("teacher_trunc_n")
    ro["teacher_trunc_n"] = tt
    ro["teacher_n"] = pre.get("teacher_n")
    if not read_err:
        if tt is None:
            fails.append("P3 老师件截断数缺失 ⇒ 判不了（⛔ 缺字段 ≠ 0 条截断）")
        elif not isinstance(tt, int) or isinstance(tt, bool):
            fails.append("P3 老师件截断数=%r 不是整数 ⇒ 判不了" % (tt,))
        elif tt != 0:
            fails.append("P3 老师件 %d 条被截断 ⇒ **假 SURPASS 来自这一侧**（`_s_cell_verdict:80` "
                         "逐字：老师截断 5 条 ⇒ b 8→13 ⇒ 仍是 SURPASS）⇒ b 被抬高、p 偏小，"
                         "⛔ 不许据此判 B/C 格" % tt)
    return read_err


def decide(arm: dict, g1: dict, pre: dict) -> tuple[str | None, list[str], dict]:
    """纯函数。返回 (cell|None, fails, readouts)。None ⇒ 判不了（rc=2）。

    `pre` 由 `collect_pre()` 产出（P1 读数链 / P2 截断）。⛔ 缺键 = 判不了，⛔ 不是「跳过」。
    ⚠ 2026-10-27 07:1x：前置块搬进 `_io_pre()` / `_k_and_p()` / `_cell_from_p()`，
      **判据、顺序、错误文案全部未改**（搬前 SELFTEST 20/20 + E2E PASS 已留基线）。
    """
    fails: list[str] = []
    ro: dict = {}
    _io_pre(pre, ro, fails)

    # ---------- 前置 1：G1 ----------
    verdict = g1.get("verdict")
    ro["g1_verdict"] = verdict
    # ⚠ 白名单：产出方 `_chain_v5:427` **只会**写 `PASS_PROCEED_V5` 或 `STOP:<...>` 两种。
    #   原写法只分「以 STOP 开头 / 其它」⇒ 任何第三种字符串（拼错、旧版、手工编辑）会被当成**绿**，
    #   直接落 B/C/D。缺一条能落格的路，好过让一个不认识的值冒充「没触发」。
    if not isinstance(verdict, str) or not verdict:
        fails.append("G1 verdict 缺失/非字符串（%r）⇒ 判不了" % (verdict,))
    elif not (verdict == "PASS_PROCEED_V5" or verdict.startswith("STOP:")):
        fails.append("G1 verdict=%r 不在产出方的两种取值里（`_chain_v5:427`："
                     "`PASS_PROCEED_V5` / `STOP:*`）⇒ 判不了（⛔ 不认识的值不许当绿）" % (verdict,))
    else:
        ro["g1_fired"] = g1.get("fired")

    _k_and_p(arm, ro, fails)
    if fails:
        return None, fails, ro

    # ---------- 四格（互斥且穷尽） ----------
    if str(verdict).startswith("STOP"):
        return "A", [], ro
    return _cell_from_p(ro)


def _k_and_p(arm: dict, ro: dict, fails: list[str]) -> None:
    """§41 三个分母 + `vs_teacher` 的 b/c/p —— **原样搬家**，判据一字未改。"""
    # ---------- 前置 2：K 层三个分母（§41） ----------
    # ⚠⚠ 键名与形状**照抄产出方自己**（`scripts/_arm_verdict_20261027.py:272` `K_measured = {…}`
    #   与 `:507` `r.get("K_measured")`）。我第一版写成 `arm["K"]` + 当列表取 `[0]` ——
    #   形状两处都错 ⇒ 今晚会打印「判不了」。⭐ 这正是 [[work-style-identifier-name-is-not-its-scope]]。
    k = arm.get("K_measured")
    if not isinstance(k, dict):
        fails.append("K_measured 缺失/类型不对（%r；产出口径是 dict，见 _arm_verdict:272）"
                     % (type(k).__name__,))
        k = {}
    ro["n_K"] = k.get("n_K")
    ro["n_covered"] = k.get("n_covered")
    vt = k.get("vs_teacher")
    if not isinstance(vt, dict):
        fails.append("K.vs_teacher 缺失 ⇒ ⛔ 拿不到「学生 vs 老师」的 p（§37.1 的主判据）")
        vt = {}
    ro["n_paired"] = vt.get("n_paired")

    for name, want in (("n_K", N_EXPECT), ("n_covered", N_EXPECT), ("n_paired", N_EXPECT)):
        got = ro.get(name)
        if got is not None and got != want:
            fails.append("§41 前置：%s=%r ≠ %d ⇒ p 是算在**子集**上的，⛔ 不许下判"
                         % (name, got, want))
        elif got is None:
            fails.append("§41 前置：%s 缺失 ⇒ 判不了" % name)

    ro["b"] = vt.get("b")
    ro["c"] = vt.get("c")
    p = vt.get("p_student_gt_teacher")
    ro["p"] = p
    if not isinstance(p, (int, float)):
        fails.append("vs_teacher.p_student_gt_teacher 缺失/非数（%r）⇒ 判不了" % (p,))


def _cell_from_p(ro: dict) -> tuple[str, list[str], dict]:
    """p → B/C/D。阈值只用模块常量（⛔ 不在这里另写数）。

    ⚠ 与 v5 判定件**共用同一份**：`scripts/_apply_s37_cell_v5_20261027.py` 直接调本函数，
      否则 §37.2 的 α′ 会在两处各写一遍（准则 23）。
    """
    p = ro["p"]
    if p < ALPHA_MAIN:
        return "B", [], ro
    if p < ALPHA_LOOSE:
        return "C", [], ro
    return "D", [], ro


def collect_pre(readout_p: pathlib.Path, ev_arm: pathlib.Path, ev_base: pathlib.Path,
                ev_teacher: pathlib.Path) -> dict:
    """P1 + P2 + P3。⚠ 任一读不到 ⇒ errors 里记一条（⇒ 判不了），⛔ 不是「跳过这条前置」。"""
    errs: list[str] = []
    out: dict = {"errors": errs}

    # P1 读数链
    if not readout_p.exists():
        errs.append("P1 缺 %s ⇒ 不知道 preflight 过没过（⛔ 不把「没跑」当「通过」）" % readout_p.name)
    else:
        try:
            rd = json.loads(readout_p.read_text(encoding="utf-8"))
            steps = {s.get("step"): s.get("rc") for s in (rd.get("steps") or [])}
            out["preflight_rc"] = steps.get("preflight")
            if "preflight" not in steps:
                errs.append("P1 READOUT 里没有 preflight 这一步 ⇒ 判不了")
        except Exception as e:      # noqa: BLE001
            errs.append("P1 读不动 %s：%r" % (readout_p.name, e))

    # P2 截断（两侧都查 —— 准则 05 双向夹逼）
    for tag, p in (("arm", ev_arm), ("base", ev_base)):
        if not p.exists():
            errs.append("P2 缺 %s 评测件（%s）⇒ 判不了" % (tag, p.name))
            out["%s_truncation_n" % tag] = None
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:      # noqa: BLE001
            errs.append("P2 读不动 %s：%r" % (p.name, e))
            out["%s_truncation_n" % tag] = None
            continue
        # ⚠ 只**记值**，不在这里判 0 —— 判在 `decide()`（否则纯字典的 selftest 测不到它）
        if not isinstance(d, dict):
            errs.append("P2 %s 件顶层不是对象（%r）⇒ 判不了" % (tag, type(d).__name__))
            out["%s_truncation_n" % tag] = None
            out["%s_ok_none_n" % tag] = None
            continue
        # ⚠⚠ **层级照抄权威消费者**（`_s_cell_verdict.py:93-95`）：先 `arms[<臂>].truncation_n`，
        #   为 None 才回退**顶层**。只读顶层的话，将来生产方把逐臂值写成 ≠0 而顶层仍 0 时，
        #   我这里会**绿**，而 `_s_cell_verdict` 会 SystemExit —— 同一份件两个判据打架，错的那个是我。
        det = d.get("detailed") or {}
        arm_name = next(iter(det)) if isinstance(det, dict) and det else None
        arms = d.get("arms") or {}
        per = (arms.get(arm_name) or {}) if arm_name else {}
        tnum = per.get("truncation_n", None) if isinstance(per, dict) else None
        layer = "arms[%s]" % (arm_name,) if tnum is not None else "顶层"
        if tnum is None:
            tnum = d.get("truncation_n")
        out["%s_truncation_n" % tag] = tnum
        out["%s_truncation_layer" % tag] = layer
        out["%s_max_new_tokens" % tag] = d.get("max_new_tokens")
        out["%s_corpus_n" % tag] = d.get("corpus_n")
        # `ok is None` 的条数 —— ⚠ 两侧口径**相反**：`_arm_verdict:99` `bool(r.get("ok"))` ⇒ None 算**答错**；
        #   `_s_cell_verdict:103` ⇒ **跳过**。主判据走前者 ⇒ 一条 None 会静默把 p 往「未达标」推，
        #   而三个分母仍可能都 == 906、truncation 仍 0。⇒ 缺判决 ≠ 答错，必须判不了。
        rows = (det.get(arm_name) or []) if arm_name else []
        out["%s_rows_n" % tag] = len(rows) if isinstance(rows, list) else None
        out["%s_ok_none_n" % tag] = (
            sum(1 for r in rows if isinstance(r, dict) and r.get("ok") is None)
            if isinstance(rows, list) else None)

    # P3 老师腿 —— ⚠ 形状与 P2 那两份不同：没有 truncation_n，只有逐条 finish_votes。
    if not ev_teacher.exists():
        errs.append("P3 缺老师件 %s ⇒ 不知道老师腿截没截断（⛔ 缺 ≠ 0）" % ev_teacher.name)
        out["teacher_trunc_n"] = None
    else:
        try:
            td = json.loads(ev_teacher.read_text(encoding="utf-8"))
        except Exception as e:      # noqa: BLE001
            errs.append("P3 读不动 %s：%r" % (ev_teacher.name, e))
            td = {}
        recs = td.get("recs") if isinstance(td, dict) else None
        if not isinstance(recs, list) or not recs:
            errs.append("P3 老师件没有 recs 列表 ⇒ 判不了（实际 %r）" % (type(recs).__name__,))
            out["teacher_trunc_n"] = None
        else:
            out["teacher_n"] = len(recs)
            no_fv = [r for r in recs if not isinstance((r or {}).get("finish_votes"), list)]
            if no_fv:
                # ⚠ 缺字段 ⇒ **判不了**，⛔ 不是「没截断」（准则：查询失败 ≠ 0 条）
                errs.append("P3 老师件有 %d/%d 条没有 finish_votes ⇒ 判不了截断"
                            % (len(no_fv), len(recs)))
                out["teacher_trunc_n"] = None
            else:
                out["teacher_trunc_n"] = sum(
                    1 for r in recs
                    if any(str(x).lower() in TRUNC_TOKENS for x in r["finish_votes"]))
    return out


def _load(p: pathlib.Path, what: str) -> tuple[dict | None, str | None]:
    if not p.exists():
        return None, "缺件 %s（%s）⇒ 判不了（⛔ 不把「没有」读成「通过」）" % (p, what)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:      # noqa: BLE001
        return None, "读不动 %s：%r" % (p, e)
    if not isinstance(d, dict):
        return None, "%s 顶层不是对象（%r）" % (p, type(d).__name__)
    return d, None


def selftest() -> int:
    """⭐ 四格各喂一次 + 三个分母各喂一次坏值（准则 10：拿已知会红的样本喂）。"""
    def P(**kw):
        d = {"errors": [], "preflight_rc": 0, "arm_truncation_n": 0, "base_truncation_n": 0,
             "teacher_trunc_n": 0, "teacher_n": 1095,
             "arm_ok_none_n": 0, "base_ok_none_n": 0}
        for k, v in kw.items():
            if k == "err":
                d["errors"].append(v)
            else:
                d[k] = v
        return d

    def A(p=0.5, verdict="PASS_PROCEED_V5", nk=906, nc=906, np_=906, b=60, c=95, pre=None):
        return ({"K_measured": {"n_K": nk, "n_covered": nc,
                                "vs_teacher": {"n_paired": np_, "b": b, "c": c,
                                               "p_student_gt_teacher": p}}},
                {"verdict": verdict, "fired": [] if verdict == "PASS_PROCEED_V5" else ["K_STOP_FLOOR"]},
                pre if pre is not None else P())

    cases = [
        ("A · G1 触发（p 再小也是 A）", A(p=0.0001, verdict="STOP:K_STOP_FLOOR"), "A"),
        ("B · p=0.011 < 0.025", A(p=0.011), "B"),
        ("C · p=0.030（0.025≤p<0.05）", A(p=0.030), "C"),
        ("D · p=0.116（≥0.05）", A(p=0.116), "D"),
        # 边界：恰在两个阈值上 —— 用「<」而不是「≤」，所以 0.025 归 C、0.05 归 D
        ("边界 · p 恰 0.025 ⇒ C（条件是 <）", A(p=0.025), "C"),
        ("边界 · p 恰 0.05 ⇒ D（条件是 <）", A(p=0.05), "D"),
        # 判不了的三条（⛔ 不许塌成任何一格）
        ("分母 n_paired=900 ⇒ 判不了", A(np_=900), None),
        ("分母 n_covered=905 ⇒ 判不了", A(nc=905), None),
        ("分母齐但 vs_teacher 缺 ⇒ 判不了", ({"K_measured": {"n_K": 906, "n_covered": 906}},
                                             {"verdict": "PASS_PROCEED_V5"}, P()), None),
        ("G1 verdict 缺失 ⇒ 判不了", ({"K_measured": {"n_K": 906, "n_covered": 906,
                                                     "vs_teacher": {"n_paired": 906,
                                                                    "p_student_gt_teacher": 0.01}}},
                                     {}, P()), None),
        # ⛔ 回归锁：我第一版用的 `K`（列表）不是产出方的形状 ⇒ 必须判「判不了」，⛔ 不许绿
        ("用错键名 K（列表）⇒ 判不了", ({"K": [{"n_K": 906, "n_covered": 906,
                                              "vs_teacher": {"n_paired": 906,
                                                             "p_student_gt_teacher": 0.01}}]},
                                       {"verdict": "PASS_PROCEED_V5"}, P()), None),
        # ---- P1 读数链 / P2 截断（红队 03:4x 指出，我复核为真）----
        ("P1 preflight rc=2 ⇒ 判不了（分母仍 906）", A(p=0.90, pre=P(preflight_rc=2)), None),
        ("P2 学生件截断 3 条 ⇒ 判不了", A(p=0.90, pre=P(arm_truncation_n=3)), None),
        ("P2 基线件截断 1 条 ⇒ 判不了", A(p=0.90, pre=P(base_truncation_n=1)), None),
        ("P2 truncation_n=null（查询失败）⇒ 判不了", A(p=0.90, pre=P(arm_truncation_n=None)), None),
        # ---- P3 老师腿（方向相反：造**假达标**）----
        ("P3 老师件 1 条被截断 ⇒ 判不了（p 再小也不行）",
         A(p=0.001, pre=P(teacher_trunc_n=1)), None),
        ("P3 老师截断数缺失 ⇒ 判不了", A(p=0.90, pre=P(teacher_trunc_n=None)), None),
        # ---- P4 `ok is None`（缺判决被算成答错）----
        ("P4 学生件 1 条 ok=None ⇒ 判不了（分母仍 906）",
         A(p=0.90, pre=P(arm_ok_none_n=1)), None),
        ("P4 ok_none 条数缺失 ⇒ 判不了", A(p=0.90, pre=P(arm_ok_none_n=None)), None),
        # ---- G1 白名单（⛔ 不认识的值不许当绿）----
        ("G1 verdict=UNKNOWN ⇒ 判不了（不许当没触发）",
         A(p=0.001, verdict="UNKNOWN"), None),
    ]
    ok = True
    for name, (arm, g1, pre), want in cases:
        cell, fails, _ = decide(arm, g1, pre)
        good = cell == want
        ok = ok and good
        print("%s %-38s 期望 %-4s ⇒ %s%s"
              % ("✓" if good else "🔴", name, want or "判不了", cell or "判不了",
                 "" if not fails else "（%s）" % fails[0][:60]))
    print("\nSELFTEST %s %d/%d" % ("PASS" if ok else "FAIL", len(cases), len(cases)))
    return 0 if ok else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--arm", default=str(ARM))
    ap.add_argument("--g1", default=str(G1))
    ap.add_argument("--readout", default=str(READOUT))
    ap.add_argument("--eval", default=str(EV_ARM))
    ap.add_argument("--base-eval", default=str(EV_BASE))
    ap.add_argument("--teacher-eval", default=str(EV_TEACHER))
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    out = pathlib.Path(a.out)
    if out.exists():
        print("⛔ %s 已存在 ⇒ 拒绝覆盖（append-only；⛔ 不给事后挑口径的空间）" % out)
        return 2
    arm, e1 = _load(pathlib.Path(a.arm), "ARM_VERDICT_V3")
    # ⚠ 产出方 `_chain_v5_20261026.py:428-431`：`GATE_G1.json` **已存在**时会写 `GATE_G1_HHMMSS.json`。
    #   ⇒ 无脑只认 `GATE_G1.json` 会在「跑过第二次」的情况下误报「判不了」。
    #   但有唯一候选才敢用 —— 多份候选 = 事后挑口径，⛔ 拒绝。
    g1p = pathlib.Path(a.g1)
    # ⚠ 只匹配带下划线的（`GATE_G1.json` 自己不算）；**且必须排掉 `g1p` 自己** ——
    #   `--g1` 直接指向一个时间戳件时，glob 会把**它自己**算成「另一份」⇒ 假拒绝。
    #   （[[work-style-probe-shared-tempfile-and-self-match]] 的第 N 个实例：03:3x 喂靶 ③b 抓到）
    ts = [c for c in sorted(g1p.parent.glob("GATE_G1_*.json")) if c != g1p]
    # ⛔ 两份 G1 读数 ⇒ 我**不知道**哪一份管今晚（第二次跑 = 改了什么之后重跑 ⇒ 也可能它才是对的）。
    #   这正是「判据不能给了事后挑口径的空间」：⛔ 不按文件名新旧替人挑，直接停。
    #   ⚠ 2026-10-27 03:3x 实测：我在 watcher 里写过「多份就交给判定件去拒」，但判定件当时
    #     只在「`GATE_G1.json` 不存在」时才看时间戳件 ⇒ 那句话是**死分支**（喂靶 ③ 抓到的）。
    if g1p.exists() and ts:
        print("⛔ 同时存在 GATE_G1.json 与 %d 份时间戳件 ⇒ 有 %d 份 G1 读数，不知道该用哪一份"
              % (len(ts), len(ts) + 1))
        for c in [g1p] + ts:
            print("  · " + c.name)
        print("  ⇒ 请人指定 `--g1 <其中一份>`；⛔ 本件不替你挑")
        return 2
    if not g1p.exists():
        if len(ts) == 1:
            g1p = ts[0]
            print("⚠ GATE_G1.json 不存在 ⇒ 改用唯一的时间戳件 %s" % g1p.name)
        elif len(ts) > 1:
            print("⛔ GATE_G1.json 不存在，且有 %d 份时间戳件 ⇒ 不知道该用哪一份（⛔ 挑）"
                  % len(ts))
            for c in ts:
                print("  · " + c.name)
            return 2
    g1, e2 = _load(g1p, "GATE_G1")
    errs = [e for e in (e1, e2) if e]
    if errs:
        print("⛔ 判不了：")
        for e in errs:
            print("  · " + e)
        return 2

    pre = collect_pre(pathlib.Path(a.readout), pathlib.Path(a.eval), pathlib.Path(a.base_eval),
                      pathlib.Path(a.teacher_eval))
    cell, fails, ro = decide(arm, g1, pre)
    print("判据原值：G1=%r · n_K=%r n_covered=%r n_paired=%r · b=%r c=%r · p=%r"
          % (ro.get("g1_verdict"), ro.get("n_K"), ro.get("n_covered"), ro.get("n_paired"),
             ro.get("b"), ro.get("c"), ro.get("p")))
    print("前置读数：preflight_rc=%r · 截断 学生=%r 基线=%r 老师=%r/%r 条"
          % (ro.get("preflight_rc"), ro.get("arm_truncation_n"), ro.get("base_truncation_n"),
             ro.get("teacher_trunc_n"), ro.get("teacher_n")))
    if cell is None:
        print("\n⛔ §37.3 四格**判不了**（%d 条红）：" % len(fails))
        for f in fails:
            print("  · " + f)
        return 2
    print("\n⭐ 落在格 %s：%s" % (cell, CELLS[cell]))
    # ⚠ 红队 04:3x Q2（我按盘上代码复核为真）：原来是裸 `write_text`
    #   ⇒ 中途被杀会留**空/半份**判决件，而消费侧的启动闸 `out.exists()` 一为真就**永久拒跑**
    #   ⇒ 人唯一的出路是删掉一个**含真判决**的文件。改成 tmp + replace（同 `_watch_verdict_cell._atomic_write`）。
    #   ⚠ tmp 名带 pid：两个实例抢同一个 `.tmp` 会互相 FileNotFound（[[work-style-probe-shared-tempfile-and-self-match]]）。
    _payload = {"_what": "PREREG §37.3 四格 · 确定性判定（⛔ 不含任何新判据）",
                "_when": time.strftime("%Y-%m-%d %H:%M:%S"),
                "cell": cell, "action": CELLS[cell], "readouts": ro}
    _tmp = out.with_name("%s.%d.tmp" % (out.name, os.getpid()))
    _tmp.write_text(json.dumps(_payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(str(_tmp), str(out))
    print("落盘 %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
