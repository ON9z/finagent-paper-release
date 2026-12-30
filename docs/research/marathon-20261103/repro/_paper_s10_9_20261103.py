# -*- coding: utf-8 -*-
"""把 §10.9 / §10.10 / §10.11 追加到 `docs/research/marathon-20261103/PAPER-SKELETON-20261103.md`（2026-11-03）

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_paper_s10_9_20261103.py [--dry]

## 纪律（逐条对应本轮硬约束）
- 零 API · 零 GPU · 生产库**只读**（`mode=ro`）· ⛔ 不改冻结件 · ⛔ 不改 §10.1–§10.8 的任何一个字节 · ⛔ 不 commit。
- 每个数字由本脚本**现算并注入**（准则 32）。读数复用两个既有生成器的**同一批函数**：
  `_reach_table_20261103.py`（REACH 判决 / K-906 净差 / U=0 面）与
  `_z15_industry_mapping_anatomy_20261103.py`（行业格解剖）—— ⛔ 不手抄任何 md 里的数。
- ⛔ 不照尺子造语料（准则 21）：本脚本一个训练行都不生成。
- 纯 LF 追加（`open(...,'ab')` 单次 `write`）+ 四条字节不变量 + 幂等（内容相同则不写）。

## 为什么从 §10.9 起
§10.6 / §10.7 / §10.8 是团队负责人 07:2x–07:30 追加的；本件只**追加**，编号接在其后。
"""
from __future__ import annotations

import collections
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import statistics
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
FZ = R / "evals/frozen"
HOLD = R / "logs/holdout/tc1095_run_20261026"
SKEL = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
REACH = R / "docs/research/marathon-20261103/REACH-TABLE-20261103.md"
Z15 = M / "_z15_industry_mapping_anatomy_20261103.py"
Z16 = M / "_z16_industry_gap_is_prompt_conditioned_20261103.py"
RT = M / "_reach_table_20261103.py"
DRY = "--dry" in sys.argv


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rt = _load(RT, "reach_tbl_20261103")
z15 = _load(Z15, "z15_industry_20261103")
z16 = _load(Z16, "z16_industry_gap_20261103")


# ───────────────────────── ① REACH 表：逐行数出判决 ─────────────────────────
def reach_stats():
    txt = REACH.read_text(encoding="utf-8")
    lines = txt.split("\n")
    i0 = next(i for i, l in enumerate(lines) if l.startswith("## 2 · 主表"))
    i1 = next(i for i, l in enumerate(lines) if l.startswith("## 3 · 每一行"))
    trs = [l for l in lines[i0:i1] if re.match(r"^\| \d+ \| ", l)]

    def cells(l):
        body = l.strip()[1:-1]
        cs = [c.strip() for c in body.split("|")]
        if len(cs) != 8:
            raise SystemExit("⛔ 主表某行不是 8 列（准则 22）：%r" % l[:120])
        return cs

    rows = [cells(l) for l in trs]
    if len(rows) != 18:
        raise SystemExit("⛔ 主表行数 %d != 18" % len(rows))

    def cnt(word):
        return sum(1 for c in rows if word in c[6])

    n_h, n_u, n_z, n_m = cnt("可收割"), cnt("不可达（U<δ）"), cnt("真无余量"), cnt("没量到")
    names = lambda word: [c[1] for c in rows if word in c[6]]

    # 摘要块（同一文件的另一处）必须与逐行计数一致
    def one(pat):
        m = re.search(pat, txt)
        if not m:
            raise SystemExit("⛔ 摘要块匹配不到：%s" % pat)
        return int(m.group(1))

    summ = dict(n=one(r"铺面\s*:\s*(\d+)"), h=one(r"可收割\s*:\s*(\d+)"),
                u=one(r"不可达（0 < U < δ）\s*:\s*(\d+)"),
                z=one(r"真无余量（U = 0）\s*:\s*(\d+)"), m=one(r"没量到\s*:\s*(\d+)"))
    if (summ["h"], summ["u"], summ["z"], summ["m"]) != (n_h, n_u, n_z, n_m):
        raise SystemExit("⛔ 逐行计数 %r 与摘要块 %r 不一致" % ((n_h, n_u, n_z, n_m), summ))

    # ---- K-906：U_s / δ / 净差（复用 reach 脚本的同一批函数） ----
    K = set(json.loads((HOLD / "K_SET_906_20261026.json").read_text(encoding="utf-8"))["ids"])
    TK = rt.tasks_of(HOLD / "tasks.jsonl")
    KR = {r["id"]: r for r in rt.recs(HOLD / "deepseek-flash_teacher.json")}
    k_wrong = [i for i in K if not rt.okof(KR[i].get("ok"))]
    f1 = {i for i in k_wrong if (KR[i].get("why") or "").startswith("参数 industry=")}
    k_gated = [i for i in k_wrong if rt.gate3(TK[i]) is True and i not in f1]
    u_k = len(k_gated)

    S3 = [("20261019", "v6"), ("20261020", "r2"), ("20261021", "n3")]
    maj = {}
    for seed, arm in S3:
        votes = {}
        for d in range(3):
            p = M / "evals_s3_20261102" / ("s%s_s3_t070_%s_d%d.json" % (seed, arm, d))
            for i, v in rt.okmap(p).items():
                votes.setdefault(i, []).append(v)
        maj[arm] = {i: (sum(v) * 2 > len(v)) for i, v in votes.items()}
    k_maj = [sum(maj[a][i] for i in K if i in maj[a]) for _, a in S3]
    d_k = max(k_maj) - min(k_maj)
    k_cap = [len(K) - x for x in k_maj]

    st_tc = rt.okmap(M / "evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json")
    te_tc = rt.okmap(HOLD / "deepseek-flash_teacher.json")
    ids_tc = sorted(set(st_tc) & set(te_tc))
    U4 = sum(1 for i in ids_tc if not te_tc[i])
    both_wrong = sum(1 for i in ids_tc if (not st_tc[i]) and (not te_tc[i]))

    k_sonly = sum(1 for i in K if st_tc.get(i) and not rt.okof(KR[i].get("ok")))
    k_tonly = sum(1 for i in K if rt.okof(KR[i].get("ok")) and not st_tc.get(i))
    k_net = k_sonly - k_tonly
    nf1 = [i for i in K if i not in f1]
    k_net_nf1 = (sum(1 for i in nf1 if st_tc.get(i) and not rt.okof(KR[i].get("ok")))
                 - sum(1 for i in nf1 if rt.okof(KR[i].get("ok")) and not st_tc.get(i)))

    # ---- 三个 U=0 面：老师读数 + 「常量答不可能全过」 ----
    n_v7, ok_v7 = rt.n_ok(M / "v7_teacher_deepseek-flash.json")
    n_comp, ok_comp = rt.n_ok(M / "mc4_composed_v1_teacher.json")
    n_abs, ok_abs = rt.n_ok(FZ / "mc4_abstain_v1/deepseek-flash_teacher.json")
    g_v7 = rt.gold_signatures(FZ / "mc4_exam_v7/tasks.jsonl")
    g_comp = rt.gold_signatures(FZ / "mc4_composed_v1/tasks.jsonl", FZ / "mc4_composed_v1/gold.jsonl")
    g_abs = rt.gold_signatures(FZ / "mc4_abstain_v1/tasks.jsonl")

    # tc1095 的 U_s 只能从 REACH 表的 §2 行 2 读出（它来自 §105 的三闸分解，本轮不重做）
    row2 = rows[1]
    u_tc = int(re.search(r"\*\*(\d+)\*\*（U_s", row2[3]).group(1))
    d_tc = int(re.search(r"\*\*(\d+) 道\*\*", row2[4]).group(1))

    out = dict(n_h=n_h, n_u=n_u, n_z=n_z, n_m=n_m, n_rows=len(rows),
               unreach_names=names("不可达（U<δ）"), zero_names=names("真无余量"),
               nomeasure_names=names("没量到"),
               u_k=u_k, d_k=d_k, k_net=k_net, k_net_nf1=k_net_nf1, k_cap=k_cap,
               u_tc=u_tc, d_tc=d_tc, U4=U4, both_wrong=both_wrong,
               student_got=U4 - both_wrong,
               n_v7=n_v7, ok_v7=ok_v7, n_comp=n_comp, ok_comp=ok_comp,
               n_abs=n_abs, ok_abs=ok_abs,
               g_v7=g_v7, g_comp=g_comp, g_abs=g_abs, f1_n=len(f1))
    return out


# ───────────────────────── ② 行业格：库可导 / 库不覆盖 ─────────────────────────
def industry_stats():
    L1, M2, M3 = z15.load_db()
    TB = [json.loads(l) for l in (z15.H / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
          if l.strip()]
    T = {t["id"]: t for t in TB}
    cell = [i for i in T if (T[i].get("criteria") or {}).get("tool") == "get_industry_stocks"]
    ACC = {i: z15.accepted(T[i].get("criteria") or {}, L1) for i in cell}
    LIVE = [i for i in cell if ACC[i]]
    DEAD = [i for i in cell if not ACC[i]]
    S0 = z15.rows(z15.M / "evals_s110o_20261102/s110o_S0.json")
    Hh = z15.rows(z15.M / "s110f_norm_H.json")

    s_ok = sum(1 for i in LIVE if z15.is_ok(S0[i]))
    h_ok = sum(1 for i in LIVE if z15.is_ok(Hh[i]))
    s_err = [i for i in LIVE if not z15.is_ok(S0[i])]
    h_err = [i for i in LIVE if not z15.is_ok(Hh[i])]

    def deriva(i):
        """⛔ 定义在 `_z15` 的 main() 里、无法 import ⇒ 逐字复制其第 112–122 行。"""
        c = T[i].get("criteria") or {}
        A = ACC[i]
        for x in z15.raw_golds(c):
            if x in L1:
                continue
            for nm, MM in (("L2", M2), ("L3", M3)):
                if MM.get(x, set()) & A:
                    return (x, nm)
        return None

    s_d = [i for i in s_err if deriva(i)]
    s_nd = [i for i in s_err if not deriva(i)]
    yao = [i for i in s_err if deriva(i) and deriva(i)[0] == "农药"]
    words = collections.Counter()
    for i in yao:
        txt = str(T[i].get("input"))
        m = re.search(r"([^\s。？?，,]{0,6}农药[^\s。？?，,]{0,6})", txt)
        words[m.group(1) if m else "?"] += 1

    cov = {"all_l1": 0, "der": 0, "noder": 0}
    for i in LIVE:
        non = [x for x in z15.raw_golds(T[i].get("criteria") or {}) if x not in L1]
        if not non:
            cov["all_l1"] += 1
        elif deriva(i):
            cov["der"] += 1
        else:
            cov["noder"] += 1

    fam_s = collections.Counter("/".join(sorted(ACC[i])) for i in s_err)
    fam_h = collections.Counter("/".join(sorted(ACC[i])) for i in h_err)
    nd_words = sorted({w for i in s_nd for w in z15.raw_golds(T[i].get("criteria") or {})
                       if w not in L1})

    if (len(LIVE), s_ok, h_ok) != (685, 649, 676):
        raise SystemExit("⛔ 活金标/学生/老师 与 FINDING 报告校验物不一致：%r"
                         % ((len(LIVE), s_ok, h_ok),))

    out = dict(n_cell=len(cell), n_dead=len(DEAD), n_live=len(LIVE), s_ok=s_ok, h_ok=h_ok,
               gap=h_ok - s_ok, s_err=len(s_err), h_err=len(h_err),
               s_d=len(s_d), s_nd=len(s_nd), yao=len(yao), yao_words=words,
               yao_src=collections.Counter(deriva(i) for i in s_d),
               yao_teacher_ok=sum(1 for i in yao if z15.is_ok(Hh[i])),
               after_yao=s_ok + len(yao), after_all_d=s_ok + len(s_d),
               need_surpass=max(0, h_ok + 1 - (s_ok + len(s_d))),
               cov=cov, fam_s=fam_s, fam_h=fam_h, nd_words=nd_words)
    return out


def industry_prompt_arms():
    """十臂摆在**同一个活金标分母**上（复用 `_z16` 的同一批函数与同一批落盘件）。

    ⚠ 这一节回答的是「§10.10 那行 +27 能不能读成『学生落后』」——答案是**不能**：
       S0（学生·原样）与 H（老师·契约 159 字）不是同一段题面。
    """
    L1 = z16.l1()
    TB = [json.loads(l) for l in (z16.H / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
          if l.strip()]
    cell = [t for t in TB if (t.get("criteria") or {}).get("tool") == "get_industry_stocks"]
    ACC = {t["id"]: z16.accepted(t.get("criteria") or {}, L1) for t in cell}
    LIVE = [i for i in ACC if ACC[i]]
    DEAD = [i for i in ACC if not ACC[i]]
    if (len(DEAD), len(LIVE)) != (11, 685):
        raise SystemExit("⛔ 真契约校准物不符：dead=%d live=%d（应为 11 / 685）"
                         % (len(DEAD), len(LIVE)))

    A = {}
    for tag, desc, rel in list(z16.TEACHER) + list(z16.STUDENT):
        rs = z16.rows(z16.M / rel)
        if len(rs) != 696:
            raise SystemExit("⛔ %s 行数 %d != 696" % (rel, len(rs)))
        A[tag] = rs
    m = {k: {i: z16.ok(v[i]) for i in LIVE} for k, v in A.items()}
    score = {k: sum(v.values()) for k, v in m.items()}
    tbest = max([t for t, _, _ in z16.TEACHER], key=lambda k: score[k])
    sbest = max([t for t, _, _ in z16.STUDENT], key=lambda k: score[k])
    yao = [i for i in LIVE
           if "农药" in z16.raw_golds(next(t for t in cell if t["id"] == i).get("criteria") or {})]
    same_flip = z16.flip(m["A′"], m["S0"], LIVE)[3]

    if (tbest, sbest) != ("H", "Q"):
        raise SystemExit("⛔ 最好臂变了：tbest=%s sbest=%s（先重读，别硬套 676/665）" % (tbest, sbest))

    return dict(n=len(LIVE), dead=len(DEAD), score=score, tbest=tbest, sbest=sbest,
                same=score["S0"] - score["A′"], same_flip=same_flip,
                best=score[sbest] - score[tbest],
                yao=len(yao),
                yao_score={t: sum(1 for i in yao if m[t][i])
                           for t in ("A′", "I", "H", "S0", "P", "Q")},
                desc={t: d for t, d, _ in list(z16.TEACHER) + list(z16.STUDENT)})


# ───────────────────────── ③ 成本面（K-906 单票 vs 学生 greedy） ─────────────────────────
def cost_stats():
    K = set(json.loads((HOLD / "K_SET_906_20261026.json").read_text(encoding="utf-8"))["ids"])
    t180 = [r for r in rt.recs(M / "_s180_teacher_cost_20261103.json") if r["id"] in K]
    ok_t = sum(1 for r in t180 if rt.okof(r.get("ok")))
    tok_t = sum(r["completion_tokens"] for r in t180)
    rea_t = sum(r.get("reasoning_tokens") or 0 for r in t180)

    sdet = rt.recs(M / "evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json")
    ok_s = {r["id"]: rt.okof(r.get("ok")) for r in sdet}
    rows = [json.loads(l) for l in
            (M / "_raw/s20261019_tc1095_arms_v6_20261030/details_raw.jsonl")
            .read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = [r for r in rows if r["id"] in K and isinstance(r.get("n_new"), int)]
    ok_s_n = sum(1 for r in rows if ok_s[r["id"]])
    tok_s = sum(r["n_new"] for r in rows)

    F1 = {r["id"] for r in rt.recs(HOLD / "deepseek-flash_teacher.json")
          if (r.get("why") or "").startswith("参数 industry=")}
    tn = [r for r in t180 if r["id"] not in F1]
    sn = [r for r in rows if r["id"] not in F1]
    ok_t_n = sum(1 for r in tn if rt.okof(r.get("ok")))
    ok_s_n2 = sum(1 for r in sn if ok_s[r["id"]])
    tok_t_n = sum(r["completion_tokens"] for r in tn)
    tok_s_n = sum(r["n_new"] for r in sn)

    med_t = statistics.median(len(r["raw"]) for r in t180)
    med_s = statistics.median(len(r["raw"]) for r in rows)

    # 撞墙那一条（§180 边界）：必须从盘上认出来，⛔ 不按记忆写 id
    wall = [r for r in t180 if r.get("finish_reason") not in (None, "stop")]
    if len(wall) != 1:
        raise SystemExit("⛔ 撞墙条数 %d != 1（§180 口径变了，先别写）" % len(wall))
    w = wall[0]
    tok_905 = tok_t - w["completion_tokens"]
    ok_905 = ok_t - (1 if rt.okof(w.get("ok")) else 0)

    rat_t, rat_s = tok_t / ok_t, tok_s / ok_s_n
    # 两种「剔 F1」口径（⛔ 不可混用）：
    #   A = §186 口径：**总 token**（含 F1 那 71 道的花费）÷ 剔族后答对数
    #   B = 子集重算：F1 的 token 也一并剔掉 ⇒ 非 F1 子集上自己的 token/答对
    rat_t_A, rat_s_A = tok_t / ok_t_n, tok_s / ok_s_n2
    rat_t_B, rat_s_B = tok_t_n / ok_t_n, tok_s_n / ok_s_n2
    return dict(n_t=len(t180), ok_t=ok_t, tok_t=tok_t, rea_t=rea_t,
                calls_t=len(t180) / ok_t, rat_t=rat_t, med_t=med_t,
                n_s=len(rows), ok_s=ok_s_n, tok_s=tok_s,
                calls_s=len(rows) / ok_s_n, rat_s=rat_s, med_s=med_s,
                mult=rat_t / rat_s, rea_share=100.0 * rea_t / tok_t,
                f1_n=len(F1), ok_t_n=ok_t_n, ok_s_n=ok_s_n2,
                rat_t_n=rat_t_A, rat_s_n=rat_s_A, mult_n=rat_t_A / rat_s_A,
                rat_t_n2=rat_t_B, rat_s_n2=rat_s_B, mult_n2=rat_t_B / rat_s_B,
                wall_id=w["id"], wall_tok=w["completion_tokens"],
                tok_905=tok_905, ok_905=ok_905, rat_905=tok_905 / ok_905)


# ───────────────────────── 渲染三节 ─────────────────────────
def sgn(v):
    """带符号的整数，负号用 U+2212（与正文一致）。"""
    return ("%+d" % v).replace("-", "−")


def render_s9(d):
    kc = " / ".join(str(x) for x in d["k_cap"])
    L = [
        "### 10.9 十八个评测面的 Reach 判决：**可收割 0** · 不可达 2 · 真零 3 · 没量到 13",
        "",
        "> 由 `logs/tmp/_mc4/_paper_s10_9_20261103.py` 追加；数字由该脚本从落盘工件现算注入（⛔ 不手抄）。",
        "> 判决表本体 = `docs/research/marathon-20261103/REACH-TABLE-20261103.md`（生成器 `_reach_table_20261103.py`，零 API / 零 GPU）。",
        "",
        "**定义**（原样引自 `docs/research-marathon-llm-lifecycle-20261102.md:148-163`，⛔ 不是转述）：",
        "",
        "```",
        "Reach(F;D) ⟺ U(F;D) ≥ δ(D),   H(F;D) = max(0, U(F;D) − δ(D))",
        "```",
        "",
        "原文跟的那一句（`:163`）：「今天所有『余量为 0』的判决，本质都是 U < δ，而不是 U = 0（唯一例外是 U=0 的 `exam_v7`）。」",
        "",
        "#### 计数（18 个有尺子的评测面；逐行数出）",
        "",
        "| 判决 | 面数 | 是哪些 |",
        "|---|---:|---|",
        f"| **可收割**（U ≥ δ 且 U > 0） | **{d['n_h']}** | — |",
        f"| **不可达（U < δ）** | **{d['n_u']}** | {' · '.join(d['unreach_names'])} |",
        f"| **真无余量**（U = 0） | **{d['n_z']}** | {' · '.join(d['zero_names'])} |",
        f"| **没量到** | **{d['n_m']}** | {' · '.join(d['nomeasure_names'])} |",
        f"| **合计** | **{d['n_rows']}** | {d['n_h']} + {d['n_u']} + {d['n_z']} + {d['n_m']} = {d['n_rows']} ✓ |",
        "",
        "#### 两个「不可达」面（⛔ 不是 U=0）",
        "",
        "| 面 | U（过闸后） | δ（口径点名） | H | 同池实测净差 |",
        "|---|---:|---:|---:|---|",
        f"| K-906（冻结主判据） | **{d['u_k']}** | **{d['d_k']}** 道（三 seed maj3 极差） | **0** | **{sgn(d['k_net'])}**；剔 F1 后 **{sgn(d['k_net_nf1'])}** |",
        f"| tc1095 全卷 | **{d['u_tc']}** | **{d['d_tc']}** 道（三 seed maj3；同权重同 prompt 重跑 **0/1095**） | **0** | — |",
        "",
        "#### 三个 U=0 面：判据不是恒真",
        "",
        "| 面 | 老师 | 全池不同金标 | 最常见一个金标覆盖 |",
        "|---|---:|---:|---:|",
        f"| exam_v7 | **{d['ok_v7']}/{d['n_v7']}** | {d['g_v7'][1]} | {d['g_v7'][2]} |",
        f"| 复合面 composed | **{d['ok_comp']}/{d['n_comp']}** | {d['g_comp'][1]} | {d['g_comp'][2]} |",
        f"| 弃答面 abstain | **{d['ok_abs']}/{d['n_abs']}** | {d['g_abs'][1]} | {d['g_abs'][2]} |",
        "",
        "⇒ 三面的「全池不同金标」都 **> 1** ⇒ **任何常量答案都拿不到 100%**，所以这三个 100% 不是判据恒真造出来的。",
        "",
        "#### ⚠ 订正主稿 `:163`：「唯一例外是 U=0 的 exam_v7」—— 今天是 **3 个例外**",
        "",
        f"`exam_v7` 之外，`composed`（{d['ok_comp']}/{d['n_comp']}）与 `abstain`（{d['ok_abs']}/{d['n_abs']}）也是 **U=0**。",
        "后两个面是 **2026-11-03 才建的面**，主稿写那句时它们还不存在。",
        "⇒ ⛔ 不是主稿写错，是**面集变了**；但引用时必须写「**三个**例外」，⛔ 不许照抄「唯一」。",
        "",
        "#### ⛔ 三个「U」不是同一个量（判决列用的是第 2 个）",
        "",
        f"- **U₄（主稿定义 4 的算术值）**：tc1095 上 = **{d['U4']}** 道老师错（本轮复算）。学生**已经拿到 {d['student_got']} 道**，两边都错的只剩 **{d['both_wrong']}** 道。",
        f"- **U_s（学生侧可收割）**：过三闸后 tc1095 = **{d['u_tc']}** 道，K-906 = **{d['u_k']}** 道 —— 判决列用它。",
        f"- **学生可涨上限**：K-906 上 = **{kc}** 道（三 seed maj3），它含「老师对而学生错」，⛔ 与 U₄ 不可相减。",
        "",
        "⇒ 论文里任何「余量」都必须点名用的是哪一个。⛔ 三者不可互换、不可相减。",
        "",
        f"⚠ **{d['n_m']} 个「没量到」不等于「余量为 0」** —— 它们里可能有余量，只是 δ 没量或 U 没过闸。⛔ 正文不许把这两类合并成一句「没有余量」。",
    ]
    return "\n".join(L)


def render_s10(d):
    src = " + ".join(f"`{w}`×{c}" for (w, n), c in sorted(d["yao_src"].items(), key=lambda x: -x[1]))
    nd = " ".join(f"`{w}`" for w in d["nd_words"])
    fam_top = " · ".join(f"`{k}`×{v}" for k, v in d["fam_s"].most_common(6))
    fam_sum = sum(v for _, v in d["fam_s"].most_common(6))
    L = [
        "### 10.10 行业格落后 27 道的解剖：**一个词值 15 道**，其余 19 道是词表外俗称",
        "",
        "> 由 `logs/tmp/_mc4/_paper_s10_9_20261103.py` 追加（复用 `_z15_industry_mapping_anatomy_20261103.py`",
        "> 的同一批函数与同一批落盘件现算）；报告 = `docs/research/marathon-20261103/FINDING-INDUSTRY-MAPPING-20261103.md`。",
        "> 零 API · 零 GPU · 生产库**只读**（`mode=ro`）。",
        "",
        "真契约（`args` ∩ 工具词表 ∩ `exec_check.allowed`）下，`get_industry_stocks` 这一格：",
        "",
        "| | 值 |",
        "|---|---:|",
        f"| 本格题数 | {d['n_cell']} |",
        f"| 真契约下**死金标** | {d['n_dead']} |",
        f"| **活金标** | **{d['n_live']}** |",
        f"| 学生 S0 | **{d['s_ok']}/{d['n_live']} = {100.0*d['s_ok']/d['n_live']:.1f}%** |",
        f"| 老师 H | **{d['h_ok']}/{d['n_live']} = {100.0*d['h_ok']/d['n_live']:.1f}%** |",
        f"| 差（老师 − 学生） | **{d['gap']:+d}** |",
        "",
        f"学生的 {d['s_err']} 个活金标错，按「能不能从生产库推出来」切两瓣：",
        "",
        "| 瓣 | 道数 | 是什么 |",
        "|---|---:|---|",
        f"| **库可导** | **{d['s_d']}** | 能从 `industry_sw_l2/l3` 推出所属一级：{src} |",
        f"| **库不覆盖** | **{d['s_nd']}** | 申万三级里一个都没有的口语俗称：{nd} |",
        "",
        f"⭐ `农药` 那 {d['yao']} 道是 **{len([k for k in d['yao_words'] if k != '?'])} 种不同措辞、同一个判断**"
        f"（`农药` 属于 `基础化工`，⛔ 不是 `农林牧渔`）。",
        f"改对这一个词 ⇒ {d['s_ok']} → **{d['after_yao']}/{d['n_live']} = {100.0*d['after_yao']/d['n_live']:.1f}%**；"
        f"而老师 H 这 {d['yao']} 道 **{d['yao_teacher_ok']}/{d['yao']} 全对** ⇒ 纯学生侧缺口。",
        "",
        f"⚠ **算术不是可收割**：把「库可导」的 {d['s_d']} 道全修好也只到 **{d['after_all_d']}/{d['n_live']} = "
        f"{100.0*d['after_all_d']/d['n_live']:.1f}%**，仍**低于**老师 {d['h_ok']}。",
        f"要反超（≥ {d['h_ok']+1}）还需从「库不覆盖」的 {d['s_nd']} 道里拿到 **{d['need_surpass']} 道** —— "
        "那部分本仓**没有权威映射源**，必须另行引入，⛔ 不能照着这 19 道题的答案编（准则 21）。",
        "",
        f"⚠ 与 §10.8 的关系：同一批 {d['s_err']} 道错，本节按「可不可从库推出」切，§10.8 按「可接受集成族」切。",
        f"§10.8 列出的前 6 族按本轮现算为 {fam_top}（合计 {fam_sum} 道，余 {d['s_err']-fam_sum} 道分散在其它族）。",
        "两处总数一致；若 §10.8 的族列表看起来只到 6 项，那是它只列了主力族。",
        "",
        f"⚠ **⛔ 不许写成「学生只差一个农药」**：`农药` 确实值 {d['yao']} 道，但它只是 {d['s_err']} 道里的最大一族；"
        f"把 {d['s_err']} 道全压到一个词上，正是「一面净胜可能 100% 出自一族」那个失败形态。",
    ]
    return "\n".join(L)


def render_s10b(d, d10):
    rows_t = "\n".join(f"| 老师 | `{tag}` | {desc} | {d['score'][tag]} |"
                       for tag, desc, _ in z16.TEACHER)
    rows_s = "\n".join(f"| 学生 | `{tag}` | {desc} | {d['score'][tag]} |"
                       for tag, desc, _ in z16.STUDENT)
    y = d["yao_score"]
    L = [
        "#### 10.10.1 ⚠ 订正（同日 07:4x）：那个「差 27」是**两个不同题面**相减 —— ⛔ 不是能力差",
        "",
        "> 另一路复核 `_z16_industry_gap_is_prompt_conditioned_20261103.py` 指出：§10.10 表里",
        "> **S0（学生 · 原样题面）** 与 **H（老师 · 契约+NORM 159 字）** 不是同一段文字。",
        "> 本脚本**独立复算**同一批十臂（不是转抄那次运行的输出）：跑数前先断言真契约校准物",
        f"> **死金标 = {d['dead']} · 活金标 = {d['n']}**；断言不过就不出版任何结论。",
        "",
        "| 侧 | 臂 | 题面 | 对 / %d |" % d["n"],
        "|---|---|---|---:|",
        rows_t,
        rows_s,
        "",
        "两种**合法**的「谁赢」说法（⛔ 不可混用）：",
        "",
        "| 口径 | 老师 | 学生 | 学生 − 老师 |",
        "|---|---:|---:|---:|",
        f"| **同题面**（都原样）：`A′` vs `S0` | {d['score']['A′']} | {d['score']['S0']} | **{sgn(d['same'])}**（翻转 {d['same_flip']} 道） |",
        f"| **各自最好题面**：`{d['tbest']}` vs `{d['sbest']}`（⚠ 跨题面，仅作描述） | {d['score'][d['tbest']]} | {d['score'][d['sbest']]} | **{sgn(d['best'])}** |",
        "",
        f"⇒ ⛔ 作废的**只有** §10.10 表里「差（老师 − 学生） = **+27**」这一行的**读法**："
        "它是 **`S0`（原样题面）的答对数** 与 **`H`（契约+NORM 题面）的答对数** 相减（分母同为 685）——"
        "差出来的不是能力，是**题面**。",
        f"正确写法就是上面两行：**同题面 {sgn(d['same'])}** · **各自最好题面 {sgn(d['best'])}**；"
        "两次读数之差全部来自**题面**，⛔ 不来自能力。",
        "",
        f"⭐ `农药` 族在新口径下的位置（同一批 **{d['yao']}** 道，逐臂计数）：",
        "",
        "| 臂 | `A′` | `I` | `H` | `S0` | `P` | `Q` |",
        "|---|---:|---:|---:|---:|---:|---:|",
        f"| 对 / {d['yao']} | {y['A′']} | {y['I']} | {y['H']} | {y['S0']} | {y['P']} | {y['Q']} |",
        "",
        f"⇒ 「改对这个词 = +{d['yao']}」是按 **`S0`（裸题面）** 算的；在**等长占位 `Q`** 上学生已经拿到 "
        f"**{y['Q']}/{d['yao']}** ⇒ 那 +{d['yao']} 至少有一部分是**题面长度**买来的（长度是独立自变量），"
        "⛔ 不许把它整块记成「学到映射」。",
        "",
        "**本节不推翻**（⛔ 别把订正读成作废）：",
        "1. **17 / 19 的切法**（库可导 / 库不覆盖）**仍成立** —— 它只用到 `S0` 一份件。",
        "2. §10.10 的**算术上界**（修完全部库可导仍低于老师 `H`）**仍成立** —— 它是上界，不是可达量。",
        "3. 「查表 ≠ 推理」**更成立**了：连「谁赢」都由题面文字决定。",
        "",
        f"⚠ §10.10 末句「要反超（≥ {d10['h_ok']+1}）还需从 19 道里拿 **{d10['need_surpass']} 道**」是按 "
        f"**`S0` + 17 道修复的投影（{d10['after_all_d']}）** 算的；在**各自最好题面**下（学生 `Q` "
        f"{d['score']['Q']} vs 老师 `H` {d['score']['H']}），需要 **{d['score']['H']+1-d['score']['Q']} 道**"
        f"（{d['score']['H']+1} − {d['score']['Q']}）。两者指**不同的分母**，⛔ 别当同一个数。",
        "",
        "⇒ **§10.11 的 limitations 因此再加一条**：本格任何「学生 vs 老师」的数**必须点名两侧的题面**；"
        "⛔ 跨题面相减（同 `work-style-surpass-claim-must-be-same-prompt`）。",
    ]
    return "\n".join(L)


def render_s11(d, s9):
    L = [
        "### 10.11 Limitations（必须进稿）：这一格赢老师 = **记住了表**；「超越」的主轴只能是成本",
        "",
        "**（a）`农药 → 基础化工` 是查表，不是推理。**",
        "本格的领先量（若有）高度依赖语料里**教没教过那几个词的映射**。所以：",
        "- ⛔ 不许把这一格写成「能力超越」—— 赢的是**表**。",
        "- 要写这一格，**必须同时报「没教过的同族词」**：教过的涨、没教的也涨，才叫泛化。",
        "  （已知反例：教「伊利→600887」后，同类未教的海天有 23 次落到 600885/600887；",
        "  而 §82 已订正：曝光与成绩**无可测关系** ⇒ ⛔ 加剂修不了「美的」。见 `finagent-dose-can-contaminate-neighbours-20261102`。）",
        "",
        "**（b）所以论文的「超越」主轴落到成本，⛔ 不是准确率。**",
        "在 K-906 同题、同 prompt、同判据下（两边各只作一次答，都是实测；本脚本本轮复算）：",
        "",
        "| 口径 | 答对 / 906 | 调用/答对 | token/答对 | 可见答案字符中位 |",
        "|---|---:|---:|---:|---:|",
        f"| 老师 单票（§180 件） | {d['ok_t']}（{100.0*d['ok_t']/d['n_t']:.1f}%） | {d['calls_t']:.2f} | **{d['rat_t']:.1f}** | {d['med_t']:.0f} |",
        f"| 学生 v6 greedy | **{d['ok_s']}**（{100.0*d['ok_s']/d['n_s']:.1f}%） | **{d['calls_s']:.2f}** | **{d['rat_s']:.1f}** | {d['med_s']:.0f} |",
        f"| **学生 − 老师** | **{d['ok_s']-d['ok_t']:+d} 道** | {d['calls_t']/d['calls_s']:.2f}× | **{d['mult']:.1f}×** | 1.00× |",
        "",
        f"⭐ 差额**不是「学生话少」**：两边可见答案字符中位都是 **{d['med_t']:.0f}**；老师的 completion 里 "
        f"**{d['rea_t']}/{d['tok_t']} = {d['rea_share']:.1f}% 是 `reasoning_tokens`** ⇒ {d['mult']:.1f}× 是**思维链的价钱**。",
        "",
        "**剔掉 F1 那一族**后，两个口径各自算一遍（⛔ 不可混用，也不许相减）：",
        "",
        "| 剔族口径 | 老师 token/答对 | 学生 token/答对 | 倍率 |",
        "|---|---:|---:|---:|",
        f"| A · §186 口径：**总 token**（含 F1 那 {d['f1_n']} 道的花费）÷ 剔族后答对数 | {d['rat_t_n']:.1f}（{d['ok_t_n']} 道） | {d['rat_s_n']:.1f}（{d['ok_s_n']} 道） | **{d['mult_n']:.2f}×** |",
        f"| B · 子集重算：F1 的 token 也一并剔掉 | {d['rat_t_n2']:.1f} | {d['rat_s_n2']:.1f} | **{d['mult_n2']:.2f}×** |",
        "",
        f"⇒ 两口径给出 **{d['mult_n']:.2f}×**（A）与 **{d['mult_n2']:.2f}×**（B）。",
        f"⚠ 论文骨架第 32 行（Abstract 第 4 条）与 §186 把 A 写成 **5.9×**。按本脚本现算，同一口径精确值是 **{d['mult_n']:.4f}×** ⇒ "
        f"一位小数是 **{d['mult_n']:.1f}×**。5.9× 只能由**双重舍入**（5.849 → 5.85 → 5.9）"
        "或**先各自舍入再相除**（146.5 ÷ 25.0）得到，两种都不是这个比值本身。"
        "⇒ 同一个量，差在舍入，⛔ 不是两个读数；引用时用精确值，⛔ 别把 5.9 与 5.8 并列为两次测量。"
        "（同族：`work-style-rounding-tie-needs-decimal-str`。）",
        "⚠ 两口径差的原因只在分子：A 仍把「花在 F1 那 71 道上、后来被判为尺子缺陷」的 token 计入成本。",
        "",
        "**（c）为什么不能把主轴放在准确率。**",
        f"§10.9 的 {s9['n_rows']} 个面：可收割 **{s9['n_h']}** 个；{s9['n_u']} 个是 0 < U < δ；{s9['n_z']} 个 U=0；"
        f"{s9['n_m']} 个根本**没量到**。",
        "⇒ 在现有尺子上，「准确率超越老师」**没有可收割的落点**；而 "
        f"{s9['n_m']} 个没量到**不是** {s9['n_m']} 个零 —— ⛔ 不许写成「模型到顶」。",
        "",
        "**（d）成本这条腿自己的限制。**",
        "- token 是**两个分词器各自的计费单位**（Qwen2.5 vs DeepSeek）⇒ ⛔ 不许写「同一个 token 便宜 6.3 倍」。",
        "- 老师 maj3 的 token 是**外推**（3 × 单票），本表只用**实测的单票**。",
        "- 作用域 = **tc1095 · K-906 · 全部 `type==\"tool_call\"`** ⇒ ⛔ 不外推到 exam_v4/v5"
        "（那里学生准确率 14%/5.6%，便宜没有意义）。",
        f"- 一条撞墙（`{d['wall_id']}`，{d['wall_tok']} token）；剔后 {d['ok_905']}/905、token/答对 "
        f"{d['rat_905']:.1f} —— 结论不变。",
    ]
    return "\n".join(L)


def render(ts):
    s9d = reach_stats()
    i10 = industry_stats()
    i10b = industry_prompt_arms()
    c11 = cost_stats()
    s9 = render_s9(s9d)
    s10 = render_s10(i10)
    s10b = render_s10b(i10b, i10)
    s11 = render_s11(c11, s9d)
    footer = ("---\n\n> 本块由 `logs/tmp/_mc4/_paper_s10_9_20261103.py` 追加"
              "（纯 LF · 四不变量 · 幂等）· measured_at %s\n" % ts)
    return s9, s10, s10b, s11, footer, (s9d, i10, i10b, c11)


def main() -> int:
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    s9, s10, s10b, s11, footer, (d9, d10, d10b, d11) = render(ts)
    block = "\n\n".join([s9, s10, s10b, s11, footer])
    blk_b = block.encode("utf-8")
    b9, b10, b10b, b11 = (len(x.encode("utf-8")) for x in (s9, s10, s10b, s11))
    fb = len(footer.encode("utf-8"))

    # ---- 写前自检（数据侧）：任何一条不成立就不写 ----
    closes = (d9["n_h"] + d9["n_u"] + d9["n_z"] + d9["n_m"] == d9["n_rows"] == 18
              and d10["s_d"] + d10["s_nd"] == d10["s_err"] == d10["n_live"] - d10["s_ok"]
              and d10b["n"] == 685 and d10b["dead"] == 11 and d10b["yao"] == 15
              and d10b["same"] > 0 > d10b["best"]
              and 5.5 < d11["mult"] < 7.0 and 5.0 < d11["mult_n"] < 6.5)
    if not closes:
        print("⛔ 数据自检不过（closes=False）⇒ 不写")
        return 2

    # ---- 本脚本**拥有**从 `### 10.9 ` 起的尾部：首次追加，之后整段替换（原子） ----
    MARK = "### 10.9 "
    norm = lambda s: re.sub(r"measured_at \d{4}-\d{2}-\d{2} \d{2}:\d{2}", "measured_at %MEASURED%", s)
    pre = SKEL.read_bytes()
    pre_t = pre.decode("utf-8")
    i = pre_t.find(MARK)
    if i < 0:
        head_t = pre_t
        mode = "append"
        new_t = head_t + "\n\n" + block
        changed = True
    else:
        tail = pre_t[i:]
        if "logs/tmp/_mc4/_paper_s10_9_20261103.py" not in tail:
            raise SystemExit("⛔ §10.9 之后不是本脚本的块 ⇒ 不覆盖")
        nonempty = [l for l in tail.split("\n") if l.strip()]
        if not nonempty[-1].startswith("> 本块由 `logs/tmp/_mc4/_paper_s10_9_20261103.py`"):
            raise SystemExit("⛔ 本块之后还有别的内容 ⇒ 不覆盖")
        head_t = pre_t[:i]
        mode = "replace-tail"
        changed = norm(tail) != norm(block)
        new_t = head_t + block
    head_b = head_t.encode("utf-8")
    new_b = new_t.encode("utf-8")

    if DRY:
        print(block)
        print("\n[DRY] mode=%s changed=%s  S9=%d B  S10=%d B  S10.1=%d B  S11=%d B  footer=%d B"
              % (mode, changed, b9, b10, b10b, b11, fb))
        return 0

    if changed:
        # 准则 03：中断在任意一点都只留下「旧」或「新」，⛔ 不留下半截
        tmp = SKEL.parent / (SKEL.name + ".tmp")
        try:
            with open(str(tmp), "wb") as f:
                f.write(new_b)
                f.flush()
                os.fsync(f.fileno())
            os.replace(str(tmp), str(SKEL))
        finally:
            if tmp.exists():
                tmp.unlink()

    post = SKEL.read_bytes()
    post_t = post.decode("utf-8")
    bare = lambda b: b.count(b"\n") - b.count(b"\r\n")
    p8 = post_t.find("### 10.8 ")
    p9 = post_t.find("### 10.9 ")
    p10 = post_t.find("### 10.10 ")
    p10b = post_t.find("#### 10.10.1 ")
    p11 = post_t.find("### 10.11 ")
    heads = ["### 10.9 ", "### 10.10 ", "#### 10.10.1 ", "### 10.11 "]
    inv = {
        "pure_LF": bare(post) == post.count(b"\n"),
        "prefix": post.startswith(head_b) and (not changed or len(post) == len(head_b) + len(blk_b)),
        "sections": (all(post_t.count(h) == 1 for h in heads)
                     and -1 < p8 < p9 < p10 < p10b < p11),
        "closes": closes,
    }
    print("mode=%s changed=%s  S9=%d B  S10=%d B  S10.1=%d B  S11=%d B  footer=%d B"
          % (mode, changed, b9, b10, b10b, b11, fb))
    print("inv=%s  %d B → %d B" % (inv, len(pre), len(post)))
    print("sha16 =", hashlib.sha256(post).hexdigest()[:16])
    print("K-906: U=%d δ=%d net=%+d nf1=%+d | tc1095 U=%d δ=%d U4=%d both=%d"
          % (d9["u_k"], d9["d_k"], d9["k_net"], d9["k_net_nf1"], d9["u_tc"], d9["d_tc"],
             d9["U4"], d9["both_wrong"]))
    print("行业: 活=%d 学生=%d 老师=%d 差=%+d | 库可导=%d 库不覆盖=%d 农药=%d 修完=%d"
          % (d10["n_live"], d10["s_ok"], d10["h_ok"], d10["gap"], d10["s_d"], d10["s_nd"],
             d10["yao"], d10["after_all_d"]))
    print("十臂: 同题面 学生-老师=%+d | 各自最好 %s %d vs %s %d = %+d | 农药 A′=%d Q=%d H=%d"
          % (d10b["same"], d10b["tbest"], d10b["score"][d10b["tbest"]],
             d10b["sbest"], d10b["score"][d10b["sbest"]], d10b["best"],
             d10b["yao_score"]["A′"], d10b["yao_score"]["Q"], d10b["yao_score"]["H"]))
    print("成本: 老师 %.1f / 学生 %.1f = %.2f× | 剔F1 %.1f / %.1f = %.2f× | reasoning %.1f%%"
          % (d11["rat_t"], d11["rat_s"], d11["mult"], d11["rat_t_n"], d11["rat_s_n"],
             d11["mult_n"], d11["rea_share"]))
    return 0 if all(inv.values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
