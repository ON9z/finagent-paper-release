# -*- coding: utf-8 -*-
"""S 格判决器 —— 「学生是否**超越**老师」的**唯一**判定入口（配对）。

⭐ 为什么必须单独有一个文件（⛔ 不是散在笔记本里）：
   `docs/mc4-surpass-newruler-prereg-20261020.md` §8 的停止条件只有在**配对**上才判得动；
   而配对要 `b`（学生独对）/ `c`（老师独对）两个数。**净差**（学生分 − 老师分）会把
   `b=c=20` 读成 0，看起来「没差别」—— 那是**噪声地板**，不是**效应**。

形态（两种输入，自动识别，⛔ 不靠猜文件名）：
  · 学生：`{"detailed": {"R_nf4": [{"id","ok","why"}, ...]}, ...}`   ← `scripts/mc4_probe_eval.py`
           + **旁挂元数据** `max_new_tokens` / `truncation_n`（由 `logs/tmp/_mc4/_eval_magnet_arm.py::fix_meta`
             写进产物；引擎本身按用户 2026-10-18 逐字裁「一个字节不动」⇒ ⛔ 不改它）
  · 老师：`{"meta": ..., "recs": [{"id","ok","ok_votes",...}, ...]}` ← `scripts/_teacher_live_*.py`

⛔ **两条腿同一把锁**（2026-10-23）：老师与学生**都**必须声明解码预算且 `truncation_n==0`。
  两侧失败方向**不同**（2026-10-23 16:26 实测订正，原注释把方向写反了）：
  老师截断 ⇒ 老师分被低估 ⇒ b 虚高 ⇒ **假 SURPASS**；
  学生截断 ⇒ 学生分被低估 ⇒ c 虚高 ⇒ **假 NOT_SURPASS**（假阴性）。
  ⭐ 而本判据要求 `c == 0` ⇒ **一条被截断出来的假 c 就足以把真 SURPASS 按死**。
  学生侧优先用**被判那一臂**的数；老形状没有逐臂数才回退顶层。
  ⚠ **副作用（故意的，fail-closed）**：不带旁挂元数据的产物（裸跑 `mc4_probe_eval.py`、
  以及 `_ruler_runs/s20261019_*.json` 那批老件）**从此进不了 S 格** ⇒ 要么改走
  `_eval_magnet_arm.py`，要么先补元数据（⛔ 不许加旁路开关）。

判据（⭐ 看数之前写死；改它必须先改本文件并重跑 `--selftest`）：
  n_d = b + c
  · n_d < 6                          ⇒ `UNJUDGED`（rc=4）—— ⛔ 不塌成「通过」，也不塌成「失败」
  · b ≥ 6 且 b−c ≥ 6 且 p≤.05        ⇒ `SURPASS`            ← v2
  · 其余                              ⇒ `NOT_SURPASS`
  其中 p = 单侧精确 McNemar = P(X ≥ b | X~Bin(n_d, 0.5))

⛔⛔ **2026-10-23 18:14 改判据（v1 → v2）**，依据 `docs/audit-20261023/AMEND-20261023-01-s-cell-criterion.md`：
   v1 是 `b≥6 且 c == 0 且 p≤.05`。**实测它对大效应零分辨力**：用本文件的 `verdict()`，
   `b=100, c=5 ⇒ p=2.50e-24 ⇒ NOT_SURPASS`（`c≥1` 时 p 根本不看）。
   ⭐ 且文献与外部顾问都确认 `c == 0` **不是**任何标准判据的一部分（McNemar / Dietterich 1998 /
   配对 t 都只用 b, c）；顾问还给了反例证明 `c==0` **连它声称要防的「题面短板压低老师」都防不住**
   （6 道坏题上老师全错学生全对 ⇒ b=6,c=0 ⇒ 旧规则照样 SURPASS）。
   ⛔ 修订**无开关、无命令行旁路**（准则：加开关 = 制造事后挑口径的空间）。
   ⛔ 旧判决**永远可复算**：`judge()` 同时返回 `verdict_v1_c0`，⛔ 报告里两个都要写。
   ⚠ 修订写于 stock 学生腿**任何数据产生之前**，不是「看了结果再挑口径」。

用法：
  python -X utf8 scripts/_s_cell_verdict.py --selftest
  python -X utf8 scripts/_s_cell_verdict.py --teacher <t.json> --student <s.json> [--out <o.json>]
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

SURPASS, NOT_SURPASS, UNJUDGED = "SURPASS", "NOT_SURPASS", "UNJUDGED"
MIN_DISCORDANT = 6          # 预注册：n_discordant=6 全同向 ⇒ 精确**单侧** p = 1/2^6 = 0.015625
# ⚠ 2026-10-23 订正：此处原写 `p=0.03125` —— 那是 **双侧** 值（2/2^6）。本文件实现的是**单侧**
#   （`mcnemar_exact_one_sided` 只累加 X ≥ b 一侧），实测 b=6,c=0 ⇒ 0.015625。
#   ⇒ 实际判据比预注册文字**更严**，⛔ 没有任何判决因此翻转（两者都 ≤ 0.05）；但那个数**是错的**，必须改掉。
ALPHA = 0.05
# v2（AMEND-20261023-01）预注册的**最小净胜题数**（效应量门槛）：b − c ≥ 6。
# ⚠ 它与 MIN_DISCORDANT 是**两个**概念：MIN_DISCORDANT 管「判不了」(n_d)，MIN_NET 管「够不够大」(b−c)。
MIN_NET = 6


# ───────────────────────── 读入 ─────────────────────────
def _load_student(path: pathlib.Path) -> dict[str, bool]:
    d = json.loads(path.read_text(encoding="utf-8"))
    det = d.get("detailed")
    if not det:
        raise SystemExit(f"⛔ 学生件里没有 'detailed' 键：{path.name}（顶层键={list(d)[:8]}）")
    # 只取一个臂；多于一个就要求显式指定，⛔ 不静默取第一个（准则：第 N 格由表头定）
    if len(det) != 1:
        raise SystemExit(f"⛔ 学生件里有 {len(det)} 个臂 {sorted(det)} ⇒ 请用 --student-arm 指定")
    arm_name = next(iter(det))
    rows = det[arm_name]

    # ⛔ 预算来源闸 —— **学生腿**（2026-10-23 加；与 `_load_teacher` 同一把锁，准则 05/17/18）
    #   ⚠ 2026-10-23 16:26 订正方向：原注释写「学生被截断 ⇒ 老师显得更好 ⇒ 制造假 SURPASS」——
    #      **方向反了**。实测（`judge()` 直接喂，20 题：学生全对 / 老师 12 对，b=8,c=0 ⇒ SURPASS）：
    #        · **老师**截断 5 条 ⇒ b 8→13 ⇒ 仍是 SURPASS（假 SURPASS 来自这一侧）
    #        · **学生**截断 3 条 ⇒ c 0→3 ⇒ **SURPASS 塌成 NOT_SURPASS**
    #      ⇒ 学生腿的截断制造的是**假 NOT_SURPASS**（假阴性），不是假 SURPASS。
    #   ⭐ 而本判据要求 `c == 0` ⇒ **一条被截断出来的假 c，就足以把真 SURPASS 永久按死**
    #      ⇒ 学生腿比老师腿更需要这道闸（此前 `mc4_probe_eval.gen_reply` 从不看截断）。
    #   判定用**被判那一臂**的 `truncation_n`（准则 29：判据粒度不得粗于事实粒度）；
    #   老产物没有逐臂数才回退到 `meta`/顶层，且回退也要显式声明过预算。
    meta = d.get("meta") or {}
    budget = meta.get("max_new_tokens", d.get("max_new_tokens"))
    if type(budget) is not int:
        raise SystemExit(
            f"⛔ 学生件没有声明解码预算（meta.max_new_tokens / 顶层 max_new_tokens）：{path.name}"
            " ⇒ 排除不了截断污染，拒判（F13/F16 学生腿）")
    tnum = (d.get("arms") or {}).get(arm_name, {}).get("truncation_n", None)
    if tnum is None:
        tnum = meta.get("truncation_n", d.get("truncation_n", None))
    if tnum != 0:
        raise SystemExit(
            f"⛔ 学生臂 {arm_name} 截断数 = {tnum!r}（必须显式写 0）：{path.name}"
            " ⇒ 该读数含假阴性，拒判（F13/F16 学生腿）")

    out = {}
    for r in rows:
        if r.get("ok") is None:
            continue
        out[r["id"]] = bool(r["ok"])
    return out


def _load_teacher(path: pathlib.Path) -> dict[str, bool]:
    d = json.loads(path.read_text(encoding="utf-8"))
    # ⛔ 预算来源闸（2026-10-23 加；F13/F16：解码预算就是一台假阴性机器）
    #    实测两条独立证据：
    #      · hard_ruler_v1 老师 256 档 19 票 finish=length / 空工具 18 个；4096 档 0/0（F13）
    #      · mc4_exam_v4 冻结老师 47/1152 票 length，18 条「非JSON」失败与截断失败**逐条重合**；
    #        补到 8192 后 92.4% → ≥96.9%（F16）
    #    ⇒ 「没声明预算」与「有截断」两样都不许进判决。⛔ 不设旁路开关（那=事后挑口径的空间）。
    meta = d.get("meta") or {}
    if type(meta.get("max_new_tokens")) is not int:
        raise SystemExit(
            f"⛔ 老师件没有声明解码预算（meta.max_new_tokens）：{path.name}"
            " ⇒ 排除不了截断污染，拒判（F13/F16）")
    if int(meta.get("truncation_n", -1)) != 0:
        raise SystemExit(
            f"⛔ 老师件截断数 = {meta.get('truncation_n')!r}（必须显式写 0）：{path.name}"
            " ⇒ 该读数含假阴性，拒判（F13/F16）")
    rows = d.get("recs") or d.get("results") or []
    if not rows:
        raise SystemExit(f"⛔ 老师件里没有 'recs'/'results'：{path.name}")
    out = {}
    for r in rows:
        votes = r.get("ok_votes")
        if isinstance(votes, list) and votes:
            out[r["id"]] = (sum(1 for x in votes if x) * 2) > len(votes)   # 严格多数
        elif r.get("ok") is not None:
            out[r["id"]] = bool(r["ok"])
        # 两者都没有 ⇒ 剔出分母（⛔ 不当错；同 §26.2 的 UNKNOWN 口径）
    return out


# ───────────────────────── 统计 ─────────────────────────
def mcnemar_exact_one_sided(b: int, c: int) -> float:
    """单侧精确 McNemar：P(X ≥ b | X ~ Bin(b+c, 0.5))。"""
    n = b + c
    if n == 0:
        return 1.0
    return sum(math.comb(n, i) for i in range(b, n + 1)) / (2 ** n)


def wilson_upper(k: int, n: int, z: float = 1.959963984540054) -> float:
    if n == 0:
        return float("nan")
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return min(1.0, centre + half)


def verdict_v1_c0(b: int, c: int) -> tuple[str, float]:
    """v1（2026-10 之前）—— ⛔ **已不是生效判据**，只保留供历史产物复算（AMEND-20261023-01 §3）。"""
    n_d = b + c
    if n_d < MIN_DISCORDANT:
        return UNJUDGED, mcnemar_exact_one_sided(b, c) if n_d else 1.0
    p = mcnemar_exact_one_sided(b, c)
    if b >= MIN_DISCORDANT and c == 0 and p <= ALPHA:
        return SURPASS, p
    return NOT_SURPASS, p


def verdict(b: int, c: int) -> tuple[str, float]:
    """v2（生效，`AMEND-20261023-01`）：`n_d≥6` · `b≥6` · `b−c≥6` · `p≤.05`。

    ⚠ `b >= MIN_DISCORDANT` 在 `c ≥ 0` 下**被 `b−c ≥ 6` 蕴含**（b ≥ b−c ≥ 6），是冗余合取。
      保留它是为了与预注册文字**逐字对齐**，⛔ 不要以为是第二条独立条件（准则 06：判据会不会恒真）。
    """
    n_d = b + c
    p = mcnemar_exact_one_sided(b, c) if n_d else 1.0
    if n_d < MIN_DISCORDANT:
        return UNJUDGED, p
    if b >= MIN_DISCORDANT and (b - c) >= MIN_NET and p <= ALPHA:
        return SURPASS, p
    return NOT_SURPASS, p


# ───────────────────────── 主判 ─────────────────────────
def judge(teacher: dict[str, bool], student: dict[str, bool],
          expected_ids: set[str] | None = None) -> dict:
    """⚠ `expected_ids` 是**分母的定义**（准则 29：判据粒度不得粗于事实粒度）。

    ⚠ 2026-10-23 实伤：`hard_ruler_v1` 一共 **224** 题，而 S 格只考其中 **48** 条
      `sub_axis == "magnet_collq"`。第一版本工具**直接取交集** ⇒ 分母变成 224、
      老师读成 208/224=92.86%，而真值是 **32/48=66.7%** ——
      ⛔ 差的那 176 条会把效应稀释成「看起来没差别」。⇒ 现在**必须**显式给分母。
    """
    if expected_ids is not None:
        lost_t = sorted(expected_ids - set(teacher))
        lost_s = sorted(expected_ids - set(student))
        if lost_t or lost_s:
            raise SystemExit(
                f"⛔ 指定分母 {len(expected_ids)} 题，但产物缺：老师缺 {len(lost_t)} 条、学生缺 {len(lost_s)} 条"
                f"（例 { (lost_t or lost_s)[:5] }）⇒ 判不了（⛔ 不许把缺题静默剔出分母）")
        teacher = {k: v for k, v in teacher.items() if k in expected_ids}
        student = {k: v for k, v in student.items() if k in expected_ids}
    ids = sorted(set(teacher) & set(student))
    only_t = sorted(set(teacher) - set(student))
    only_s = sorted(set(student) - set(teacher))
    if not ids:
        raise SystemExit("⛔ 两份产物**没有共同题 id** ⇒ 判不了（⛔ 不许退回成 0/0）")
    a = sum(1 for i in ids if student[i] and teacher[i])
    b = sum(1 for i in ids if student[i] and not teacher[i])
    c = sum(1 for i in ids if teacher[i] and not student[i])
    d = sum(1 for i in ids if not student[i] and not teacher[i])
    v, p = verdict(b, c)
    v1, _ = verdict_v1_c0(b, c)     # ⛔ 不是开关，是**恒常并报**：两个判决都得出现在产物里
    n = len(ids)
    return {
        "n_paired": n,
        "only_teacher_ids": only_t, "only_student_ids": only_s,
        "table": {"both_ok": a, "student_only_ok(b)": b, "teacher_only_ok(c)": c, "both_bad": d},
        "n_discordant": b + c,
        "net_win": b - c,
        "p_one_sided_exact_mcnemar": p,
        "student": {"k": a + b, "n": n, "p": (a + b) / n, "wilson95_upper": wilson_upper(a + b, n)},
        "teacher": {"k": a + c, "n": n, "p": (a + c) / n, "wilson95_upper": wilson_upper(a + c, n)},
        "verdict": v,
        "verdict_v1_c0": v1,
        # ⭐ 顾问 2026-10-23 `:186-190` 的「有界回归」指标：老师会的题（a+c）里学生丢了多少（c）。
        #   ⛔ 本轮**未设闸**（没有 ε 门槛）—— 只作为**读数**打出来，⛔ 别当成第二条判据。
        "pi_reg": (c / (a + c)) if (a + c) else float("nan"),
        "criterion": (f"[v2 AMEND-20261023-01] n_d = b+c；n_d<{MIN_DISCORDANT} ⇒ UNJUDGED；"
                      f"b≥{MIN_DISCORDANT} 且 b−c≥{MIN_NET} 且 p≤{ALPHA} ⇒ SURPASS；其余 NOT_SURPASS"
                      f"　（v1 旧判据 `b≥6 且 c==0 且 p≤.05` 见 verdict_v1_c0）"),
        "criterion_v1_c0": (f"n_d = b+c；n_d<{MIN_DISCORDANT} ⇒ UNJUDGED；"
                            f"b≥{MIN_DISCORDANT} 且 c==0 且 p≤{ALPHA} ⇒ SURPASS；其余 NOT_SURPASS"),
    }


def _p(*a, **k):
    print(*a, **k, flush=True)


def selftest() -> int:
    """准则 10：拿**已知会失败**的样本喂一遍 —— 三档必须分得开。"""
    ids = [f"t{i:03d}" for i in range(48)]
    # ⚠ 2026-10-23 18:14 起每行多一列 `want_v1`：⛔ 两个判决都必须被断言（准则 05 双向夹逼）。
    #   否则「v2 生效」可能只是 v1 那一路被悄悄删掉，而本自检全绿。
    cases = [
        ("T1 b=6,c=0 ⇒ SURPASS", {"t000", "t001", "t002", "t003", "t004", "t005"}, set(),
         SURPASS, SURPASS),
        ("T2 b=6,c=1 ⇒ NOT_SURPASS（净胜 5）", {"t000", "t001", "t002", "t003", "t004", "t005"},
         {"t006"}, NOT_SURPASS, NOT_SURPASS),
        ("T3 b=5,c=0 ⇒ UNJUDGED", {"t000", "t001", "t002", "t003", "t004"}, set(),
         UNJUDGED, UNJUDGED),
        ("T4 b=0,c=0 ⇒ UNJUDGED（全一致）", set(), set(), UNJUDGED, UNJUDGED),
        ("T5 b=20,c=20 ⇒ NOT_SURPASS（净差 0 但噪声大）", {f"t{i:03d}" for i in range(20)},
         {f"t{i:03d}" for i in range(20, 40)}, NOT_SURPASS, NOT_SURPASS),
        ("T6 b=0,c=6 ⇒ NOT_SURPASS（反向）", set(), {f"t{i:03d}" for i in range(6)},
         NOT_SURPASS, NOT_SURPASS),
    ]
    bad = 0
    ran = 0      # ⚠ 项数必须【数出来】，⛔ 不许用 len(cases)+N 去预测（准则 32）
    for name, s_only, t_only, want, want_v1 in cases:
        ran += 1
        tea = {i: (i not in s_only) for i in ids}          # 学生独对 ⇒ 老师必错
        stu = {i: (i not in t_only) for i in ids}
        r = judge(tea, stu)
        got, got_v1 = r["verdict"], r["verdict_v1_c0"]
        ok = got == want and got_v1 == want_v1
        bad += 0 if ok else 1
        _p(f"  {'✅' if ok else '⛔'} {name:44s} -> v2={got:12s} v1={got_v1:12s} "
           f"(b={r['table']['student_only_ok(b)']}, c={r['table']['teacher_only_ok(c)']}, "
           f"b−c={r['net_win']}, p={r['p_one_sided_exact_mcnemar']:.5f})")

    # ⭐⭐ 2026-10-23 18:14 新增：**v1 判不出、v2 判得出**的那些格（`AMEND-20261023-01` §4）。
    #   ⛔ 没有这一组，改判据这件事就没被喂过已知坏样本 —— 自检全绿也可能只是没测（准则 10）。
    #   直接喂 `verdict()`（判据就住在它里面），⛔ 不绕 `judge()` 去重复构造 100 条题。
    _p("  ── v1/v2 分歧表（顾问 `_advisor_scell_rule_20261023.md:121-131` 逐格复算）──")
    for b_, c_, want2, want1 in (
        (7, 1, SURPASS, NOT_SURPASS),
        (10, 1, SURPASS, NOT_SURPASS),
        (100, 5, SURPASS, NOT_SURPASS),
        (8, 2, NOT_SURPASS, NOT_SURPASS),      # 净胜 6 但 p=0.0547 > .05
        (10, 4, NOT_SURPASS, NOT_SURPASS),     # 净胜 6 但 p=0.0898 > .05
        (0, 17, NOT_SURPASS, NOT_SURPASS),     # 全仓唯一落盘过的真读数
    ):
        ran += 1
        g2, p_ = verdict(b_, c_)
        g1, _ = verdict_v1_c0(b_, c_)
        ok = g2 == want2 and g1 == want1
        bad += 0 if ok else 1
        _p(f"  {'✅' if ok else '⛔'}   b={b_:3d} c={c_:2d}  v2={g2:12s} v1={g1:12s} p={p_:.5f}")
    # 额外：分子必须被数出来 —— 48 题全在
    ran += 1
    r = judge({i: True for i in ids}, {i: True for i in ids})
    if r["n_paired"] != 48:
        _p(f"  ⛔ 分母不对：{r['n_paired']} != 48"); bad += 1
    # 额外：两份没有交集必须拒判
    ran += 1
    try:
        judge({"x1": True}, {"y1": True})
        _p("  ⛔ 无交集却判了 —— 守卫失效"); bad += 1
    except SystemExit:
        _p("  ✅ 无交集 ⇒ 拒判（rc≠0）")
    # ⭐ 额外：分母必须由 tasks+sub_axis 定，⛔ 不是由两份产物的交集定
    #    已知坏样本 = 224 题里只有 48 题是 S 格；不给分母就会读成 224
    ran += 1
    big_t = {i: True for i in ids} | {f"other{i}": True for i in range(176)}
    big_s = {i: True for i in ids} | {f"other{i}": True for i in range(176)}
    r_nofilter = judge(big_t, big_s)
    r_filter = judge(big_t, big_s, expected_ids=set(ids))
    if r_nofilter["n_paired"] == 224 and r_filter["n_paired"] == 48:
        _p("  ✅ 分母过滤：不给 ⇒ 224（稀释）；给 sub_axis ⇒ 48（正确）")
    else:
        _p(f"  ⛔ 分母过滤失效：{r_nofilter['n_paired']} / {r_filter['n_paired']}"); bad += 1
    # 额外：指定的分母里有题缺失 ⇒ 必须拒判（⛔ 不许静默剔出分母）
    ran += 1
    try:
        judge(big_t, {i: True for i in ids}, expected_ids=set(ids) | {"missing01"})
        _p("  ⛔ 缺题却判了 —— 守卫失效"); bad += 1
    except SystemExit:
        _p("  ✅ 指定分母里有缺题 ⇒ 拒判（rc≠0）")
    # ⭐ 预算来源闸：两向夹逼（准则 05）—— 坏样本必须拒，好样本必须放行且**读数正确**
    import tempfile

    def _mk(meta):
        pth = pathlib.Path(tempfile.mkdtemp()) / "t.json"
        pth.write_text(json.dumps({"meta": meta, "recs": [{"id": "a", "ok": True}]}), encoding="utf-8")
        return pth

    for label, meta, want_ok in (
        ("无 meta.max_new_tokens ⇒ 拒", {"truncation_n": 0}, False),
        ("有 max_new_tokens 但缺 truncation_n ⇒ 拒", {"max_new_tokens": 4096}, False),
        ("truncation_n=3 ⇒ 拒", {"max_new_tokens": 4096, "truncation_n": 3}, False),
        ("预算在且零截断 ⇒ 放行", {"max_new_tokens": 4096, "truncation_n": 0}, True),
    ):
        ran += 1
        try:
            out = _load_teacher(_mk(meta))
            got_ok = out == {"a": True}      # ⚠ 放行还要**读数正确**，⛔ 不是"没报错就算过"
        except SystemExit:
            got_ok = False
        ok = got_ok == want_ok
        bad += 0 if ok else 1
        _p(f"  {'✅' if ok else '⛔'} {label:44s} -> {'放行' if got_ok else '拒判'}")

    # ⭐ 学生腿的同一把锁（2026-10-23 加）—— 同样两向夹逼。
    #   ⛔ 这组**必须存在**：没有它，上面那组绿着，学生腿却敞着（= 单向守卫）。
    def _mks(payload):
        pth = pathlib.Path(tempfile.mkdtemp()) / "s.json"
        pth.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return pth

    ROWS = [{"id": "a", "ok": True, "type": "x", "why": "", "hit_cap": False}]
    for label, payload, want_ok in (
        ("学生：无预算声明 ⇒ 拒",
         {"detailed": {"R": ROWS}}, False),
        ("学生：有预算但缺 truncation_n ⇒ 拒",
         {"meta": {"max_new_tokens": 4096}, "detailed": {"R": ROWS}}, False),
        ("学生：meta.truncation_n=2 ⇒ 拒",
         {"meta": {"max_new_tokens": 4096, "truncation_n": 2}, "detailed": {"R": ROWS}}, False),
        ("学生：逐臂 truncation_n=1 ⇒ 拒（即使 meta=0）",
         {"meta": {"max_new_tokens": 4096, "truncation_n": 0},
          "arms": {"R": {"truncation_n": 1}}, "detailed": {"R": ROWS}}, False),
        ("学生：逐臂 0 ⇒ 放行",
         {"meta": {"max_new_tokens": 4096, "truncation_n": 0},
          "arms": {"R": {"truncation_n": 0}}, "detailed": {"R": ROWS}}, True),
        ("学生：老产物只有顶层 max_new_tokens+truncation_n=0 ⇒ 放行",
         {"max_new_tokens": 4096, "truncation_n": 0, "detailed": {"R": ROWS}}, True),
    ):
        ran += 1
        try:
            got = _load_student(_mks(payload))
            got_ok = got == {"a": True}
        except SystemExit:
            got_ok = False
        ok = got_ok == want_ok
        bad += 0 if ok else 1
        _p(f"  {'✅' if ok else '⛔'} {label:44s} -> {'放行' if got_ok else '拒判'}")

    _p(f"\n自检 {'通过' if bad == 0 else f'失败 {bad} 条'}（{ran} 项）")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--teacher")
    ap.add_argument("--student")
    ap.add_argument("--tasks", help="尺子的 tasks.jsonl（用来定**分母**，强烈建议给）")
    ap.add_argument("--sub-axis", help="只考这个 sub_axis（如 magnet_collq）")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.teacher and a.student):
        ap.error("需要 --teacher 与 --student（或 --selftest）")
    tea = _load_teacher(pathlib.Path(a.teacher))
    stu = _load_student(pathlib.Path(a.student))
    exp = None
    if a.tasks:
        trows = [json.loads(l) for l in pathlib.Path(a.tasks).read_text(encoding="utf-8").splitlines() if l.strip()]
        exp = {r["id"] for r in trows if not a.sub_axis or r.get("sub_axis") == a.sub_axis}
        _p(f"分母（{a.tasks}{' · sub_axis=' + a.sub_axis if a.sub_axis else ''}）= {len(exp)} 题"
           f"（全尺 {len(trows)} 题）")
    else:
        _p("⚠ 没给 --tasks ⇒ 分母 = 两份产物的交集。若尺子里混着多个 sub_axis，"
           "这个分母**不是 S 格的**（会把效应稀释）—— ⛔ 别拿它下判决。")
    # ⭐ 量具出处必须**成为字段**（2026-10-23 F19 实伤：py3.14 缺 structlog ⇒ `tools_hint()`
    #    把「（取工具 schema 失败：…）」当工具清单写进题面，而学生侧只能跑 3.11 ⇒
    #    两条腿的题面不同，而所有断言都是绿的）。⇒ 判决文件里**必须**记下这三样。
    prov: dict = {"interpreter": sys.executable, "python": sys.version.split()[0]}
    if a.tasks:
        try:
            import hashlib as _h
            sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "evals"))
            import run as _run  # noqa: F401
            _p0 = _run.build_prompt(trows[0])
            prov["tools_hint_degraded"] = "取工具 schema 失败" in _p0
            prov["prompt_first_id"] = trows[0]["id"]
            prov["prompt_first_sha256"] = _h.sha256(_p0.encode()).hexdigest()
            prov["prompt_first_len"] = len(_p0)
        except Exception as e:  # noqa: BLE001
            prov["probe_error"] = type(e).__name__ + ": " + str(e)[:120]
    if prov.get("tools_hint_degraded"):
        raise SystemExit(
            "⛔ 量具自证失败：当前解释器取不到工具 registry，`build_prompt` 会把失败串写进题面 "
            f"（{prov['interpreter']}）⇒ 这个解释器下产出的判决没有意义，拒判（F19）")

    rep = judge(tea, stu, expected_ids=exp)
    rep["provenance"] = prov
    rep["teacher_file"] = a.teacher
    rep["student_file"] = a.student
    rep["n_teacher_rows"] = len(tea)
    rep["n_student_rows"] = len(stu)
    _p(f"配对题数 = {rep['n_paired']}（老师件 {len(tea)} 行 / 学生件 {len(stu)} 行）")
    t = rep["table"]
    _p(f"  2×2: 都对 {t['both_ok']} · 学生独对 b={t['student_only_ok(b)']} · "
       f"老师独对 c={t['teacher_only_ok(c)']} · 都错 {t['both_bad']}")
    _p(f"  学生 {rep['student']['k']}/{rep['student']['n']} = {100*rep['student']['p']:.1f}%"
       f"（Wilson95 上界 {rep['student']['wilson95_upper']:.4f}）")
    _p(f"  老师 {rep['teacher']['k']}/{rep['teacher']['n']} = {100*rep['teacher']['p']:.1f}%"
       f"（Wilson95 上界 {rep['teacher']['wilson95_upper']:.4f}）")
    _p(f"  单侧精确 McNemar p = {rep['p_one_sided_exact_mcnemar']:.6f} · n_d = {rep['n_discordant']}"
       f" · 净胜 b−c = {rep['net_win']}")
    _p(f"  有界回归读数 π_reg = c/(a+c) = {rep['pi_reg']:.4f}"
       "（⚠ 只报不判：本轮没有 ε 门槛）")
    if rep["only_teacher_ids"]:
        _p(f"  ⚠ 只在老师件里的题 {len(rep['only_teacher_ids'])} 条（不计入）：{rep['only_teacher_ids'][:5]}")
    if rep["only_student_ids"]:
        _p(f"  ⚠ 只在学生件里的题 {len(rep['only_student_ids'])} 条（不计入）：{rep['only_student_ids'][:5]}")
    _p(f"\n判决 = **{rep['verdict']}**   （判据：{rep['criterion']}）")
    _p(f"   ⚠ 旧判据（c==0）下的同一读数 = {rep['verdict_v1_c0']}"
       "　—— ⛔ 两个都要往报告里写，⛔ 不许只挑 v2")
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        _p(f"落盘 {a.out}")
    return {"SURPASS": 0, "NOT_SURPASS": 1, "UNJUDGED": 4}[rep["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
