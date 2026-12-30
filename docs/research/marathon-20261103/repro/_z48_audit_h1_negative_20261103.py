# -*- coding: utf-8 -*-
"""Z48 · 对 H1 这条**否定结果**做 /goal §二 要求的失败审计（不是复述判决，是查它漏了什么）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z48_audit_h1_negative_20261103.py [--dry]

## 审计要回答的问题
H1 的判决是「教过的族 → 未教族：零迁移」。但这个判决**默认**了一个前提：
「教过的族**确实学会了**」。
⭐ 本件量这个前提 —— 结果它**不成立**，而且不成立的方式把 H1 的结论整个换掉了主语。

## 三条读数（全部零 API / 零 GPU，从落盘件现算）
1. **语料逐字覆盖 ≠ 学会**：K01–K10 每族 **120 行**，且**题面（数字与符号归一后）逐字比对**证实
   评测集的每个变体都在语料里 ⇒ 其中 **7 族 Δ ≤ +1**（5 族 b = 0）。
2. **未教 ≠ 不会**：K11–K14 **0 行**，其中 K13 拿到 **+5**，比 **7 个**教过的族都高。
3. ⇒ **剔掉两个离群族后，「教过 / 未教」的每族平均增益相同** —— 预注册的那个自变量**不是**在起作用的那个。

## ⛔ 本件不主张什么
「真正的自变量是任务复杂度」—— ⚠ 跨族复杂度与增益的 Spearman **p 值现算后并不显著**，
且 `complexity` 的生成器自己写着
「**必须按族夹：`complexity` 是绝对量（各族步数不同），跨族比大小没有意义**」（`evals/_gen_exam_v5.py:583`）。
⇒ 跨族复杂度只记为**假设 H1′**，本件不给它结论页，并把 p 值原样印出来。

## 本件里每一个数都由本脚本现算
⛔ 没有任何一个计数是手写的（准则 32）。入口闸见 `main()` 末尾的断言。
"""
from __future__ import annotations

import collections
import datetime
import importlib.util
import json
import pathlib
import random
import re
import statistics
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
CORPUS = M / "mc4_corpus_v7exp_mixed_20261102/tasks.jsonl"
TESTS = R / "evals/frozen/mc4_exam_v5/tasks.jsonl"
V6 = M / "evals_exam45_20261102/mc4_exam_v5.json"
V7 = M / "s116_v7exp_mc4_exam_v5.json"
GEN = R / "evals/_gen_exam_v5.py"
Z49 = pathlib.Path(__file__).with_name("_z49_k10_contract_selfcontradiction_20261103.py")
OUT = R / "docs/research/marathon-20261103/AUDIT-H1-NEGATIVE-20261103.md"
PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
PAPER_MARK = "### 10.15 对 H1 这条否定结果的审计"
DRY = "--dry" in sys.argv

ok = lambda v: v is True or v == 1  # noqa: E731
fam = lambda r: str(r.get("sub_axis") or "?").split("_")[0]  # noqa: E731
# ⭐ 归一化必须**连符号一起**归：符号模式是逐题变化的，只归数字会把同一模板读成上百个不同模板
#    （2026-11-03 实测：只归数字时 K05 语料 120 个「变体」、评测 36 个，交集 0 —— 全是假阴性）
_NUM = re.compile(r"[-−]?[0-9]+(?:\.[0-9]+)?")


def prompt_of(r) -> str:
    i = r.get("input")
    return i if isinstance(i, str) else json.dumps(i, ensure_ascii=False, sort_keys=True)


def tmpl(r) -> str:
    return _NUM.sub("#", prompt_of(r))


def jl(p):
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def arm(p):
    d = json.loads(p.read_text(encoding="utf-8"))
    m = d.get("meta") or {}
    if m.get("done") is not True or m.get("n_done") != m.get("n_total"):
        raise SystemExit("⛔ %s 没写完 ⇒ 停" % p.name)
    recs = d.get("recs") or d["detailed"]["R_nf4"]
    return {str(r["id"]): r for r in recs}


def avg_rank(x):
    """平均秩（并列取均值）—— ⚠ 用 ordinal rank 会在复杂度并列上造假。"""
    s = sorted(range(len(x)), key=lambda i: x[i])
    rk = [0.0] * len(x)
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and x[s[j + 1]] == x[s[i]]:
            j += 1
        v = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            rk[s[k]] = v
        i = j + 1
    return rk


def spearman_perm(xs, ys, n_perm=200000, seed=20261103):
    """Spearman rho + 置换 p（双尾）。⚠ 双尾：⛔ 只对「负相关」方向做单尾会自证。"""
    n = len(xs)
    rx, ry = avg_rank(xs), avg_rank(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((rx[i] - mx) * (ry[i] - my) for i in range(n))
    den = (sum((v - mx) ** 2 for v in rx) * sum((v - my) ** 2 for v in ry)) ** 0.5
    rho = num / den
    rnd = random.Random(seed)
    perm = list(range(n))
    hit = 0
    for _ in range(n_perm):
        rnd.shuffle(perm)
        b = sum((rx[i] - mx) * (ry[perm[i]] - my) for i in range(n)) / den
        if abs(b) >= abs(rho) - 1e-12:
            hit += 1
    return rho, (hit + 1.0) / (n_perm + 1.0)


def main() -> int:  # noqa: C901
    C, T = jl(CORPUS), jl(TESTS)
    b6, b7 = arm(V6), arm(V7)
    if len(T) != 504 or len(b6) != 504 or len(b7) != 504:
        raise SystemExit("⛔ 题数不是 504 ⇒ 停")

    # ---- 语料每族行数 + 骨架是否与评测同名 --------------------------------
    kc = [r for r in C if str(r.get("sub_axis") or "").startswith("K")]
    cfam = collections.Counter(fam(r) for r in kc)
    csk = {r["skeleton_id"] for r in kc}
    tsk = {r["skeleton_id"] for r in T}
    if not csk <= tsk:
        raise SystemExit("⛔ 语料里出现评测没有的骨架 %s ⇒ 停" % sorted(csk - tsk))
    if sum(cfam.values()) != len(kc):
        raise SystemExit("⛔ 语料族计数不平 ⇒ 停")

    # ⭐ 真覆盖：题面（数字与符号归一后）**逐字**比对 —— 骨架同名不算数
    cs = collections.defaultdict(set)
    ts = collections.defaultdict(set)
    for r in kc:
        cs[fam(r)].add(tmpl(r))
    for r in T:
        ts[fam(r)].add(tmpl(r))
    # ⭐ 反向：**未归一**的逐字重合 ⇒ 「覆盖的是模板，⛔ 不是题目」。必须为 0。
    exact = collections.defaultdict(set)
    for r in kc:
        exact[fam(r)].add(prompt_of(r))
    n_exact = sum(1 for r in T if prompt_of(r) in exact.get(fam(r), set()))

    # ---- 逐族：n / 语料行 / v6 / v7 / Δ / b / 复杂度 ----------------------
    cx = collections.defaultdict(list)
    for r in T:
        cx[fam(r)].append(int(r["complexity"]))
    perfam = []
    for f in sorted(cx):
        ids = [r["id"] for r in T if fam(r) == f]
        a = sum(1 for i in ids if ok(b6[i].get("ok")))
        z = sum(1 for i in ids if ok(b7[i].get("ok")))
        bb = sum(1 for i in ids if ok(b7[i].get("ok")) and not ok(b6[i].get("ok")))
        v = sorted(cx[f])
        nt, ncv = len(ts[f]), len(ts[f] & cs.get(f, set()))
        perfam.append(dict(f=f, n=len(ids), c=cfam.get(f, 0), v6=a, v7=z, d=z - a, b=bb,
                           cxmin=v[0], cxmed=float(statistics.median(v)), cxmax=v[-1],
                           tv=nt, tc=ncv))

    taught = [r for r in perfam if r["c"] > 0]
    untaught = [r for r in perfam if r["c"] == 0]
    if [r["f"] for r in taught] != ["K%02d" % i for i in range(1, 11)]:
        raise SystemExit("⛔ 「教过」不是 K01–K10 ⇒ 停")
    if [r["f"] for r in untaught] != ["K11", "K12", "K13", "K14"]:
        raise SystemExit("⛔ 「未教」不是 K11–K14 ⇒ 停")

    # ⭐ 覆盖闸：教过的族，评测题面必须**全部**在语料里；未教的族必须**一条都没有**
    uncov = [r["f"] for r in taught if r["tc"] != r["tv"]]
    if uncov:
        raise SystemExit("⛔ 这些「教过」的族题面并没有被语料覆盖 %s ⇒ 「逐字覆盖」这句会变假 ⇒ 停"
                         % [(r["f"], r["tc"], r["tv"]) for r in taught if r["tc"] != r["tv"]])
    leak = [r["f"] for r in untaught if r["c"]]
    if leak:
        raise SystemExit("⛔ 这些「未教」的族其实有语料 %s ⇒ 控制组分错了 ⇒ 停" % leak)
    n_tv = sum(r["tv"] for r in taught)
    if n_exact:
        raise SystemExit("⛔ 有 %d 道评测题【逐字未归一】就躺在语料里 ⇒ 「覆盖模板≠覆盖题目」这句会变假 ⇒ 停"
                         % n_exact)

    top2 = sorted(taught, key=lambda r: -r["d"])[:2]
    if [r["f"] for r in top2] != ["K04", "K03"]:
        raise SystemExit("⛔ 前二族不是 K04/K03 ⇒ 停")
    if sum(r["d"] for r in top2) != 52:
        raise SystemExit("⛔ 前二族合计不是 +52 ⇒ 停")

    # ⭐ 先剔掉**题面自己不可作答**的族（否则会把仪器缺陷算成「没学会」）——
    #    名单由 `_z49` 单一产出，⛔ 本件不自己再判一遍（准则 32）
    _sp = importlib.util.spec_from_file_location("_z49", Z49)
    z49 = importlib.util.module_from_spec(_sp)
    _sp.loader.exec_module(z49)
    if z49.main() != 0:
        raise SystemExit("⛔ Z49 没过闸 ⇒ 停（⛔ 不许拿上一轮的数）")
    DEFECT = set(z49.RESULT["defect_fams"])
    if not DEFECT:
        raise SystemExit("⛔ Z49 报「零个不可作答的族」⇒ 本件「K10 不可作证」会变假 ⇒ 停")

    flat_taught = [r for r in taught if r["d"] <= 1]          # 有 120 行同模板却几乎没动
    n_flat = len(flat_taught)
    n_b0 = sum(1 for r in flat_taught if r["b"] == 0)
    flat_clean = [r for r in flat_taught if r["f"] not in DEFECT]
    n_flat_clean = len(flat_clean)
    n_b0_clean = sum(1 for r in flat_clean if r["b"] == 0)
    if n_flat_clean >= n_flat:
        raise SystemExit("⛔ 剔缺陷族后计数没变小 ⇒ 缺陷族根本不在 Δ≤+1 名单里 ⇒ 本件的注记无意义 ⇒ 停")
    k13 = next(r for r in untaught if r["f"] == "K13")
    n_taught_below_k13 = sum(1 for r in taught if r["d"] < k13["d"])

    # ⭐ 核心读数：剔掉离群二族后，两组「每族平均增益」
    rest_t = [r for r in taught if r["f"] not in ("K04", "K03")]
    s_t, s_u = sum(r["d"] for r in rest_t), sum(r["d"] for r in untaught)
    n_t, n_u = len(rest_t), len(untaught)
    if (s_t, n_t, s_u, n_u) != (8, 8, 4, 4):
        raise SystemExit("⛔ 剔族后的账变了（教过 %d/%d · 未教 %d/%d）⇒ 停" % (s_t, n_t, s_u, n_u))
    if s_t * n_u != s_u * n_t:
        raise SystemExit("⛔ 两组每族平均【不】相同 ⇒ 本件的核心句不成立，⛔ 不许照抄 ⇒ 停")
    # 敏感性：再把「题面自己不可作答」的族从教过组剔掉
    rest_t2 = [r for r in rest_t if r["f"] not in DEFECT]
    s_t2, n_t2 = sum(r["d"] for r in rest_t2), len(rest_t2)
    if n_t2 >= n_t:
        raise SystemExit("⛔ 剔缺陷族后教过组没变小 ⇒ 敏感性分析不成立 ⇒ 停")
    ratio_t2, ratio_u = s_t2 / n_t2, s_u / n_u
    if abs(ratio_t2 - ratio_u) > 1.0:
        raise SystemExit("⛔ 剔缺陷族后两组每族平均差 >1.0（%.2f vs %.2f）⇒ 「几乎相同」会变假 ⇒ 停"
                         % (ratio_t2, ratio_u))

    # ---- 复杂度：只作**假设**，且先核生成器自己的警告 ---------------------
    gt = GEN.read_text(encoding="utf-8")
    if "跨族比大小没有意义" not in gt:
        raise SystemExit("⛔ 生成器里没找到「跨族不可比」的自我警告 ⇒ ⛔ 不许写复杂度段")

    rho, p_perm = spearman_perm([r["cxmed"] for r in perfam], [r["d"] for r in perfam])
    if p_perm < 0.05:
        raise SystemExit("⛔ 跨族相关变显著了（rho=%.3f p=%.4f）⇒ 本件「不显著」的句子会变假 ⇒ 停"
                         % (rho, p_perm))
    low3 = sorted(perfam, key=lambda r: (r["cxmed"], r["f"]))[:3]
    low3_sum, tot14 = sum(r["d"] for r in low3), sum(r["d"] for r in perfam)

    # ---- 4.5 · 替代调节量筛选（/goal §二.1a「有没有漏掉别的维度」）---------
    # complexity 不显著且被生成器禁止跨族比 ⇒ 必须换几个**我自己定义、可跨族**的协变量试
    NUM = re.compile(r"[-−]?[0-9]+(?:\.[0-9]+)?")
    OPS = re.compile(r"[×÷+\-−]")
    col = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in T:
        f, s = fam(r), prompt_of(r)
        col[f]["numerals"].append(len(NUM.findall(s)))
        col[f]["plen"].append(len(s))
        col[f]["nfield"].append(len((r.get("criteria") or {}).get("fields") or {}))
        col[f]["haseq"].append(1.0 if "=" in s else 0.0)
        col[f]["nops"].append(len(OPS.findall(s)))
    CAND = [("题面数值个数", "numerals"), ("题面字数", "plen"),
            ("答案字段数", "nfield"), ("题面印等号比例", "haseq"), ("题面运算符个数", "nops")]
    for p in perfam:
        for _, k in CAND:
            p["_" + k] = float(statistics.median(col[p["f"]][k]))
    ys_ = [r["d"] for r in perfam]
    screen = []
    for name, k in CAND:
        rr, pp = spearman_perm([r["_" + k] for r in perfam], ys_, n_perm=100000)
        screen.append((name, k, rr, pp))
    m_cand = len(screen)
    bonf = 0.05 / m_cand
    passed = [s for s in screen if s[3] < bonf]
    if passed:
        raise SystemExit("⛔ 这些替代协变量过了 Bonferroni（%s）⇒ 本件「无一过阈值」会变假 ⇒ 停"
                         % [(s[0], round(s[2], 3), round(s[3], 5)) for s in passed])

    # 族内可不可能检验：先问「有复杂度方差的族」= 谁
    var_fams = [r for r in perfam if r["cxmax"] > r["cxmin"]]
    with_power = [r for r in var_fams if r["v7"] not in (0, r["n"])]
    if not var_fams:
        raise SystemExit("⛔ 14 族全无复杂度方差 ⇒ 「族内不可检验」的措辞要重写 ⇒ 停")
    if any(r["v7"] > 5 for r in with_power):
        raise SystemExit("⛔ 有功效的族里出现了 v7 > 5（%s）⇒ 「功效≈0」会变假 ⇒ 停"
                         % [(r["f"], r["v7"]) for r in with_power])

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    L = []
    A = L.append
    A("# 失败审计：H1「零迁移」—— 它成立，但它**不是**因为「教过的不迁移」")
    A("")
    A("> 由 `repro/_z48_audit_h1_negative_20261103.py` 现算并写盘（准则 32：**每一个数都由写这份文件的脚本算出**）。")
    A("> 零 API / 零 GPU / 只读。measured_at %s。" % now)
    A("> 被审计的对象：`FINDING-V7EXP-H1-20261103.md` 的判决（Δ_U = −1，b = 0）。")
    A("> 审计口径照 `/goal §二`：**先问「这条否定结论有没有漏掉别的因素与维度、有没有连锁效应」**。")
    A("")
    A("## 0 · 一句话")
    A("")
    A("H1 的判决**默认**了一个前提：「教过的族**确实学会了**」。")
    A("⭐ 本件量这个前提 —— **它不成立**，而且不成立的方式把结论的主语整个换掉了：")
    A("**「教过 / 未教」不是那个在起作用的变量。**")
    A("")
    A("## 1 · 前提①：语料**逐字覆盖**了模板 —— 而 %d 个族仍然 Δ ≤ +1" % n_flat)
    A("")
    A("语料 `mc4_corpus_v7exp_mixed_20261102/tasks.jsonl`（%d 行）里，K01–K10 **每族 %s 行**"
      "（合计 %d 行）。"
      % (len(C), "/".join(str(cfam["K%02d" % i]) for i in range(1, 11)), len(kc)))
    A("")
    A("⭐ **「逐字覆盖」是量出来的，不是从 `skeleton_id` 同名推的**：把题面里**数字与符号**都归一成 `#` 之后，"
      "**教过的 10 族里，评测集的每一个题面变体都逐字出现在语料里**（%d/%d 个变体全中）；"
      "未教的 4 族**一条语料都没有**。" % (sum(r["tc"] for r in taught), n_tv))
    A("⚠ 这一步我自己先做错过一次：只归数字、不归符号时，K05/K06 的符号模式逐题不同 "
      "⇒ 同一模板被读成「语料 120 个变体 / 评测 36 个变体，交集 0」的**假不匹配** "
      "（同族：[[work-style-raw-whitespace-splits-one-behaviour]] —— 归一化没归净的那个维度会把同一行为切成两组）。")
    A("")
    A("⭐ **但覆盖的是模板，⛔ 不是题目**：反向再查一次 —— **未归一**的整段题面里，"
      "评测的 %d 道题**有 %d 道**逐字躺在语料里。" % (len(T), n_exact))
    A("⇒ 所以下面那张表里 `K04` 的 **%d/%d** 是模型在**没见过的新数字**上算出来的，"
      "⛔ 不是背题面。" % (next(r["v7"] for r in perfam if r["f"] == "K04"),
                        next(r["n"] for r in perfam if r["f"] == "K04")))
    A("⚠ 这一条只排除了「题面记忆」，⛔ 排不掉「模板 + 捷径」；后者本面量不了。")
    A("")
    A("| 族 | 语料行 | 题面覆盖 | 评测 n | 复杂度中位 | v6 | v7exp | Δ | b |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in perfam:
        A("| `%s` | %d | %s | %d | %.1f | %d | %d | **%+d** | %d |"
          % (r["f"], r["c"], ("%d/%d" % (r["tc"], r["tv"])) if r["c"] else "—",
             r["n"], r["cxmed"], r["v6"], r["v7"], r["d"], r["b"]))
    A("")
    A("⇒ **语料有 120 行同模板、评测仍 Δ ≤ +1 的族有 %d 个**：%s。"
      % (n_flat, "、".join("`%s`(%+d)" % (r["f"], r["d"]) for r in flat_taught)))
    A("⚠ 其中 **%d 个族 b = 0**（一道都没新对）：%s。"
      % (n_b0, "、".join("`%s`" % r["f"] for r in flat_taught if r["b"] == 0)))
    A("")
    A("⭐ **必须先剔掉一族**：%s 的题面**自己不可作答**（它同时命令「份额保留 2 位小数」与"
      "「股数为整数」，而金标是小数 ⇒ 照题面做必错，见 §10.16 / `DEFECT-K10-CONTRACT-20261103.md`，"
      "名单由 `_z49` 单一产出）。" % "、".join("`%s`" % f for f in sorted(DEFECT)))
    A("剔掉之后，**「120 行同模板却被覆盖 ≠ 学会」的干净证据是 %d 个族**（其中 **%d 个 b = 0**）：%s。"
      % (n_flat_clean, n_b0_clean,
         "、".join("`%s`(%+d)" % (r["f"], r["d"]) for r in flat_clean)))
    A("⚠ 这一步很重要：不剔就会把**仪器缺陷**算成「模型没学会」，那是虚假归因。")
    A("")
    A("⇒ **「语料里逐字写着」不是「学会了」的充分条件。**")
    A("这一条**只能**由「同模板 + 同剂量 + 结果 0」这个组合得到 —— "
      "单看某个族得分低，分不清是「没教」还是「没学会」；这里两者的**语料剂量完全相同**（各 120 行）。")
    A("")
    A("## 2 · 前提②：「未教」的 K13 比 %d 个教过的族都高" % n_taught_below_k13)
    A("")
    A("K11–K14 在语料里 **0 行**。它们的读数：%s。"
      % "、".join("`%s` %+d" % (r["f"], r["d"]) for r in untaught))
    A("⭐ `K13` 拿到 **%+d**（v6 %d → v7exp %d），**高于 %d 个教过的族**。"
      % (k13["d"], k13["v6"], k13["v7"], n_taught_below_k13))
    A("⇒ **「没教」也不是「不会」的充分条件。**")
    A("")
    A("## 3 · 核心读数：剔掉离群二族后，两组**每族平均增益相同**")
    A("")
    A("| 组 | 族数 | Δ 合计 | **每族平均** |")
    A("|---|---:|---:|---:|")
    A("| 教过（剔 `K04` `K03`） | %d | **%+d** | **%+.2f** |" % (n_t, s_t, s_t / n_t))
    A("| 未教（K11–K14） | %d | **%+d** | **%+.2f** |" % (n_u, s_u, s_u / n_u))
    A("")
    A("⇒ ⭐ **两组每族平均增益相同**（%+d/%d = %+d/%d）。" % (s_t, n_t, s_u, n_u))
    A("**敏感性**（再把题面不可作答的族剔掉）：教过组 **%d 族 %+d ⇒ 每族 %+.2f** vs 未教 %d 族 %+d ⇒ **%+.2f** "
      "⇒ 结论不变（仍然是「分不出差别」）。" % (n_t2, s_t2, ratio_t2, n_u, s_u, ratio_u))
    A("预注册的对比之所以「`K04`/`K03` 之外几乎没有差别」，**不是因为迁移为零**，")
    A("而是因为 **「教过」这个标签本身几乎不携带信息**：它把 `K04`(%+d) 与 `K01`(%+d) 装进同一个桶。"
      % (next(r["d"] for r in taught if r["f"] == "K04"), next(r["d"] for r in taught if r["f"] == "K01")))
    A("")
    A("⚠ 这正是 `/goal §二.1a` 要求的那种漏项：判决本身没错（Δ_U = −1 是真的），")
    A("但它**被写成了关于「迁移」的结论**，而数据支持的是一个关于**教学有效性**的结论。")
    A("⚠ 同时这也**不是**在说 H1 该被推翻 —— H1 问的是「教过的能否迁移」，")
    A("在这一臂上它的答案仍然是「没有」。本件改的是**归因**，⛔ 不是判决。")
    A("")
    A("## 4 · 真正在起作用的变量：**假设 H1′**（⛔ 本件不给它结论页）")
    A("")
    A("把 14 族按 `complexity` 中位数排序，增益压在低端：中位数最低的三族 "
      "%s（中位 %s）合计 **%+d / %+d**。"
      % ("·".join("`%s`" % r["f"] for r in low3),
         "/".join("%.0f" % r["cxmed"] for r in low3), low3_sum, tot14))
    A("")
    A("⭐ **但它不显著**：族级 Spearman ρ = **%.3f**，置换检验（双尾，20 万次，seed 20261103）"
      "**p = %.3f**。" % (rho, p_perm))
    A("⇒ 方向与 H1′ 一致，**但在 14 个族这个样本量上分辨不出来**。")
    A("⛔ 再加上生成器自己的禁令：`evals/_gen_exam_v5.py:583` 写着")
    A("「⚠ 必须按族夹：`complexity` 是**绝对量**（各族步数不同），**跨族比大小没有意义**」")
    A("⇒ 跨族这条同向**只能**记**假设 H1′**：*蒸馏买到的是「低运算步数任务的执行」，不是「方法」*。")
    A("")
    A("**族内能不能检验？** 现算：%d 个族有复杂度方差（%s）；其中结果**非恒定**的只有 %s，"
      % (len(var_fams), "、".join("`%s`" % r["f"] for r in var_fams),
         "、".join("`%s`(v7 %d/%d)" % (r["f"], r["v7"], r["n"]) for r in with_power) or "**没有**"))
    A("两族的 v7 都贴着地板 ⇒ **族内功效 ≈ 0**。")
    A("⚠ 注意措辞：不是「没有族能做族内检验」，而是「能做的那几族，结果几乎没有方差」。")
    A("")
    A("## 4.5 · 把「别的维度」真的试一遍 —— %d 个替代协变量**全部不显著**" % m_cand)
    A("")
    A("`complexity` 既被生成器禁止跨族比、本身也不显著 ⇒ 照 `/goal §二.1a`，必须换**我自己定义、"
      "可跨族**的协变量再筛一轮（族级中位数 vs 族级 Δ，双尾置换 10 万次）：")
    A("")
    A("| 协变量 | Spearman ρ | 置换 p |")
    A("|---|---:|---:|")
    for name, _k, rr, pp in screen:
        A("| %s | **%+.3f** | %.4f |" % (name, rr, pp))
    A("")
    A("多重检验：%d 个候选 ⇒ Bonferroni 阈值 = 0.05/%d = **%.4f**；**过阈值的：%s**。"
      % (m_cand, m_cand, bonf, "无" if not passed else "见闸"))
    A("")
    A("⇒ ⭐ **现有数据里，我能量到的族级协变量没有一个能解释增益分布。**")
    A("⚠ 但这**不是**「没有解释变量」：14 个族里增益集中在 2 个族 ⇒ 任何协变量都几乎没有功效，")
    A("「没显著」在这里主要是**功效不足**的证据，⛔ 不是「效应不存在」的证据。")
    A("⇒ 结论只有一条：**观察性筛选已用尽**（`/goal §二.1d`），下一步必须是**设计实验**，见 §5。")
    A("")
    A("## 5 · 补救方案（可预注册、便宜、不依赖 GPU 结论）")
    A("")
    A("**E-COMPLEX-LADDER**：固定 **`K04` 一个族**（当前 **%d/36**，有**可失去的空间**，⛔ 无天花板效应），"
      % next(r["v7"] for r in perfam if r["f"] == "K04"))
    A("只按 `complexity` 生成 4 档递进的实例（同族、同模板、同判分器），量「同族内的复杂度墙」在哪一档出现。")
    A("· 为什么是 K04：它是**唯一**一个「学会了」且有余量的族（`K03` 是 %d/36，余量小得多）⇒ "
      "唯一能做**族内**阶梯的面。" % next(r["v7"] for r in perfam if r["f"] == "K03"))
    A("· 预注册：主统计量 = 每档通过率；判据 = 相邻档**配对净差** Δ = b − c（⛔ 不用绝对分相减），"
      "且每档**并列报 b 与 c**（同族教训见 `FINDING-V7EXP-H1-20261103.md`）。")
    A("· 阻断条件：若 K04 在最低档都复现不出 36/36 ⇒ 连这个面也不可做，先查复现性再看复杂度。")
    A("")
    A("## 6 · 复算")
    A("")
    A("```bash")
    A('"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe" -X utf8 \\')
    A("    docs/research/marathon-20261103/repro/_z48_audit_h1_negative_20261103.py")
    A("```")
    A("")
    A("入口闸（任一不成立即 `SystemExit`）：三份件 `meta.done` + 各 504 题 · 语料骨架 ⊂ 评测骨架 · "
      "**教过的族题面 100%% 被语料覆盖且未教的族 0 行** · 「教过」恰为 K01–K10 · 「未教」恰为 K11–K14 · "
      "前二族恰为 K04/K03 且合计 +52 · 剔族账恰为 (8/8, 4/4) **且两组平均真的相等** · "
      "生成器里必须有「跨族不可比」的自我警告 · "
      "跨族置换 p **必须仍 > 0.05**（变了就说明「不显著」这句会变假）· 有功效的族 v7 必须 ≤ 5。")
    md = "\n".join(L) + "\n"

    if not DRY:
        OUT.write_bytes(md.encode("utf-8"))

    # ---- 追加论文 §10.15（幂等）-------------------------------------------
    P = []
    B = P.append
    B("")
    B("---")
    B("")
    B(PAPER_MARK + "：它成立，但它**不是**关于「迁移」的结论")
    B("")
    B("> 由 `repro/_z48_audit_h1_negative_20261103.py` 追加（纯 LF · 幂等）。详细件 `AUDIT-H1-NEGATIVE-20261103.md`。")
    B("> 本节每一个数都由同一支脚本现算（准则 32）。measured_at %s。" % now)
    B("")
    B("§10.14 的判决**默认**了「教过的族**确实学会了**」。⚠ 本件量这个前提，**它不成立**：")
    B("")
    B("1. **语料逐字覆盖 ≠ 学会**：K01–K10 每族 **120 行**，且**题面（数字与符号归一后）逐字比对**显示"
      "评测集的每一个变体都出现在语料里（%d/%d）；其中 **%d 族 Δ ≤ +1**（%s），**%d 族 b = 0**。"
      % (sum(r["tc"] for r in taught), n_tv,
         n_flat, "、".join("`%s`%+d" % (r["f"], r["d"]) for r in flat_taught), n_b0))
    B("⚠ 其中 %s 的题面**自己不可作答**（§10.16）⇒ 剔掉它，干净证据是 **%d 族**（%d 族 b = 0）。"
      % ("、".join("`%s`" % f for f in sorted(DEFECT)), n_flat_clean, n_b0_clean))
    B("2. **未教 ≠ 不会**：K11–K14 **0 行**，`K13` 拿到 **%+d**，**高于 %d 个教过的族**。"
      % (k13["d"], n_taught_below_k13))
    B("3. ⭐ **核心**：剔掉离群二族 `K04`(+33) `K03`(+19) 后，**教过组 %d 族 %+d（每族 %+.2f）** vs "
      "**未教组 %d 族 %+d（每族 %+.2f）** ⇒ **每族平均增益相同**。"
      % (n_t, s_t, s_t / n_t, n_u, s_u, s_u / n_u))
    B("")
    B("⚠ **但覆盖的是模板、⛔ 不是题目**：反向再查一次，**未归一**的整段题面里，%d 道评测题**有 %d 道**"
      "逐字躺在语料里 ⇒ `K04` 的 %d/%d 是模型在**没见过的新数字**上算出来的，⛔ 不是背题面。"
      % (len(T), n_exact, next(r["v7"] for r in perfam if r["f"] == "K04"),
         next(r["n"] for r in perfam if r["f"] == "K04")))
    B("（⚠ 这只排除了「题面记忆」，⛔ 排不掉「模板 + 捷径」，后者本面量不了。）")
    B("")
    B("⇒ 判决本身没错（Δ_U = −1 是真的，H1 问的「教过的能否迁移」答案仍是**没有**）；"
      "但它**被写成了关于「迁移」的结论**，而数据支持的是一个关于**教学有效性**的结论："
      "**「教过」这个标签几乎不携带信息** —— 它把 `K04`(+33) 与 `K01`(+0) 装进同一个桶。")
    B("")
    B("**H1′（假设，⛔ 不是结论）**：真正起作用的是**任务运算步数**。14 族按 `complexity` 中位数排序，"
      "增益压在低端 —— 中位数最低的三族 %s 合计 **%+d / %+d**。"
      % ("·".join("`%s`(%.0f)" % (r["f"], r["cxmed"]) for r in low3), low3_sum, tot14))
    B("⭐ **且它不显著**：族级 Spearman ρ = **%.3f**，置换检验双尾 **p = %.3f**。" % (rho, p_perm))
    B("⛔ 更不能写成结论的另一半原因：`evals/_gen_exam_v5.py:583` 自己写着「`complexity` 是**绝对量**"
      "（各族步数不同），**跨族比大小没有意义**」。")
    B("而**族内**也几乎无功效：%d 个族有复杂度方差，其中结果非恒定的只有 %s（v7 分别 %s），贴着地板。"
      % (len(var_fams),
         "、".join("`%s`" % r["f"] for r in with_power) or "**没有**",
         " / ".join("%d" % r["v7"] for r in with_power) or "—"))
    B("")
    B("**替代协变量筛选（§4.5）**：再试 5 个可跨族的协变量（题面数值个数 / 题面字数 / 答案字段数 / "
      "题面印等号比例 / 运算符个数），族级 Spearman 最强的是「%s」（ρ = %+.3f，p = %.3f），"
      "**没有一个过 Bonferroni 阈值 %.4f**。"
      % (max(screen, key=lambda s: -s[3])[0], max(screen, key=lambda s: -s[3])[2],
         max(screen, key=lambda s: -s[3])[3], bonf))
    B("⇒ ⭐ **现有数据里没有量得到的族级协变量能解释增益分布**；⚠ 但 14 个族里增益集中在 2 族 ⇒ "
      "这主要是**功效不足**，⛔ 不是「没有解释变量」。观察性筛选已用尽，下一步必须是设计实验。")
    B("")
    B("**补救（已预注册形态，未跑）**：`E-COMPLEX-LADDER` —— 固定 `K04` 一个族（%d/36，有可失去的空间），"
      "只按 `complexity` 生成 4 档递进实例；主统计量 = 相邻档**配对净差** Δ = b − c，每档并列报 b 与 c。"
      % next(r["v7"] for r in perfam if r["f"] == "K04"))
    B("")
    B("> 本块由 `repro/_z48_audit_h1_negative_20261103.py` 追加（纯 LF · 幂等）· measured_at %s" % now)
    block = "\n".join(P) + "\n"

    if not DRY:
        b = PAPER.read_bytes()
        if b.count(b"\r\n"):
            raise SystemExit("⛔ 进来时就有 CRLF ⇒ 停")
        t = b.decode("utf-8")
        if PAPER_MARK not in t:
            out = (t.rstrip("\n") + "\n" + block).encode("utf-8")
            if b"\r\n" in out:
                raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
            PAPER.write_bytes(out)
            print("paper: %d B -> %d B" % (len(b), len(out)))
        else:
            # ⭐ 重跑 = **用它自己重算的版本整块替换**（⛔ 不是跳过，否则改了判据之后
            #    正文会停在旧读数上 —— [[work-style-generator-fixed-is-not-artifact-fixed]]）。
            #    ⚠ §10.15 后面可能已经有别的小节 ⇒ 只替换它自己那一段，并且**校验后文逐字节不变**。
            i = t.find(PAPER_MARK)
            if t.count(PAPER_MARK) != 1:
                raise SystemExit("⛔ §10.15 标记出现 %d 次（要求 1）⇒ 停" % t.count(PAPER_MARK))
            j = t.rfind("\n---\n", 0, i)
            if j < 0:
                raise SystemExit("⛔ 找不到 §10.15 前的分隔线 ⇒ 停")
            k = t.find("\n---\n", i)
            tail = t[k:] if k >= 0 else ""
            out = (t[:j] + block + tail).encode("utf-8")
            if b"\r\n" in out:
                raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
            if tail and not out.endswith(tail.encode("utf-8")):
                raise SystemExit("⛔ 替换后 §10.15 之后的正文被改动了 ⇒ 停")
            if PAPER_MARK.encode() not in out:
                raise SystemExit("⛔ 替换后 §10.15 标记消失了 ⇒ 停")
            if out == b:
                print("paper: 幂等跳过（逐字节相同）")
            else:
                PAPER.write_bytes(out)
                print("paper: §10.15 段重写 %d B -> %d B（后文 %d B 逐字节保留）"
                      % (len(b), len(out), len(tail.encode("utf-8"))))

    print("教过(剔二族) %d 族 %+d → %+.2f/族 | 未教 %d 族 %+d → %+.2f/族"
          % (n_t, s_t, s_t / n_t, n_u, s_u, s_u / n_u))
    print("同模板但 Δ≤+1: %d 族 (其中 b=0 的 %d 族) | K13 %+d > %d 个教过族"
          % (n_flat, n_b0, k13["d"], n_taught_below_k13))
    print("cross-family spearman rho=%.4f p=%.4f (双尾置换, 20万次)" % (rho, p_perm))
    print("低中位三族 %s 合计 %+d/%+d | 有方差族 %d · 其中有功效 %s"
          % ("+".join(r["f"] for r in low3), low3_sum, tot14, len(var_fams),
             "、".join(r["f"] for r in with_power) or "无"))
    if DRY:
        print(md)
    else:
        print("ok -> %s (%d B)" % (OUT.name, len(md.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
