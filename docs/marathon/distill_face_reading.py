# -*- coding: utf-8 -*-
"""`蒸馏` 面（`C-M11`）的**存量读数判决器** —— 把「⛔ 说不清」变成一条能被算的禁令（零 GPU）。

═══ 它为什么存在（GOAL §0.3 / §1：交付物必须能被【跑】或能被【算】）═══
`A5-llm-instantiation.md §2.5.1f` 把 `蒸馏` 面判在「⛔ 说不清 ⇒ 收线」这一类里，理由逐字是
「教练是**闭环控制**、蒸馏是**静态数据生成**（不同类）」+ `§2.5.2b` 实测「无软标签/KL 通路」。
那两句话都对，但它们**只否掉了机制层**（KL/温度/软标签），⛔ **没有否掉该面的一条最简单的禁令**：

    「静态蒸馏只能**继承**老师的判断，不能**超过**它。」

⭐ 这条禁令**今天就有读数**，而且**读数与禁令相反** —— 老师（`deepseek-flash`，as-deployed）
在 `contract_collq` 的 72 题上 **A 臂 = 15/72**；学生（7B QLoRA，语料就是老师产出的硬标签）
五个 seed = **60/61/68/62/68**，**同一批题上的配对** McNemar 双尾 p ≤ 4.4e-12。
⇒ 学生**超过**老师；而老师一旦拿到那句 91 字规则句就 **72/72** ⇒ **同一批题上方向翻转**。

═══ 本件判什么（= 这个面的四件套，供 `§2.5.1i` 引用）═══
· **⛔ 禁止什么（判真假）**：禁止「静态蒸馏只能继承老师的判断、不能超过它」。
  ⇒ 违反形态 = 存在同一批题上的配对读数，学生显著高于老师。
· **⭐ 强制作出什么可测差别**：**同题面、同判分器**上 `student_A − teacher_A` 的**配对分歧对**；
  无结构基线（学生 ≡ 老师逐题相同）预测 `win = lose = 0`。
· **谁生产输入**：老师 = `logs/tmp/_mc4/_teacher_v2_sentence_only.json`（本线 2026-10-17 落盘）；
  学生 = `logs/tmp/_mc4/_ruler_runs/s{seed}_ruler2_distill_v2_magnet_v2_arm_7b.json`（5 seed 已在盘）。
· **谁在判它**：**本件**（唯一的自动通路；`--selftest` 自证它会对已知坏翻红）。

═══ ⚠ 口径（⛔ 不藏）═══
· 老师 = **3 重复多数票**；学生 = **贪心单发**（`do_sample=False`）。多数票**抬高**参照
  （`_append_readiness_7_2.py` 实测 n=48：+0.0278）⇒ 学生这一侧吃**逆风** ⇒ 本判决是**下界**。
· 老师底色取**同批重跑 A = 15**（`gate0` 已过）；存盘件另有一版 **17**（2026-10-17 更早那次），
  本件两版都算，并在输出里并列 —— ⛔ 不许只报对我有利的那一版。

═══ ⛔ 本件不证明什么 ═══
· ⛔ 不证明「软标签/KL 蒸馏有用」—— 机制层仍是 `C-M11` 的收线，本件**不改它**。
· ⛔ 不证明「学生全面强于老师」—— 只在 **72 条 `contract_collq`** 上、且只在**信息饥饿**这一格。
· ⛔ 不证明方向翻转会在学生侧复现 —— 学生吃同一句规则句的读数**已在盘**（5 seed，
  `logs/tmp/_mc4/_sentence_runs/s{seed}_sentence_only.json`，2026-10-18 跑完）；格 3 只**照实报**它复现没复现。

用法（零 GPU）：
  python -X utf8 docs/marathon/distill_face_reading.py
  python -X utf8 docs/marathon/distill_face_reading.py --selftest
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
from math import comb

REPO = pathlib.Path(__file__).resolve().parents[2]
D = REPO / "logs/tmp/_mc4"
TEACHER = D / "_teacher_v2_sentence_only.json"
RULER = D / "hard_ruler_v2"                 # 格 4：全尺 304 题（老师 218/304 ⇒ **未饱和**）
# ⚠ 2026-10-19 订正：⛔ 不再拿常量当「学生实际吃的语料」——
#   本件评估的 5 个 adapter（`distill_v2_magnet_v2_arm_7b/s*`）的 `TRAIN_MANIFEST.json:corpus`
#   逐字是 `logs/tmp/_mc4/magnet_corpus_v2`（1,212 行），⛔ 不是原来那个 `distill_v2_corpus_mix71`（871 行）。
#   ⇒ 语料**从 adapter 自己的清单读**（`leakage(seeds)`）；缺字段 / 各 seed 不一致 ⇒ 抛（⛔ 不退回常量）。
MAG = "distill_v2_magnet_v2_arm_7b"
SEEDS = [20261015, 20261016, 20261017, 20261018, 20261019]
N_ITEMS = 72                      # 固定：contract_collq 的题数（⛔ 不是随工作漂的量）
N_RULER = 304                     # 固定：hard_ruler_v2 的题数
N_SEEDS = 5                       # 固定：本线现役 seed 数


def maj(v):
    """多数票：严格过半即真（3 票 ⇒ ≥2）。"""
    return sum(bool(x) for x in v) * 2 > len(v)


def mcnemar(a: dict, b: dict, ids):
    """a = 参照（老师）· b = 待比（学生）。返回 (b 赢, b 输, 分歧, 双尾精确 p)。

    ⛔ 不用卡方近似：分歧数可以很小；且本件要的是**精确**的双尾二项。
    """
    w = sum(1 for i in ids if (not a[i]) and b[i])
    l = sum(1 for i in ids if a[i] and (not b[i]))
    n = w + l
    if n == 0:
        return w, l, 0, 1.0
    k = min(w, l)
    p = sum(comb(n, j) for j in range(0, k + 1)) / 2 ** n
    return w, l, n, min(1.0, 2 * p)


def judge(teacher: dict, student: dict, ids):
    """单次判决 —— **纯函数**，`--selftest` 就喂它（⛔ 不绕过它另写一条）。"""
    w, l, n, p = mcnemar(teacher, student, ids)
    if n == 0:
        verdict = "NO_DIFFERENCE"          # 逐题相同 ⇒ 禁令的违反形态未出现
    elif w > l and p < 0.05:
        verdict = "B_AHEAD"                # b(=待比) 显著高于 a(=参照) ⇒ 禁令被违反
    elif l > w and p < 0.05:
        verdict = "A_AHEAD"                # 参照更强 ⇒ 禁令成立
    else:
        verdict = "INDISTINCT"             # 配对不足/不显著 ⇒ ⛔ 不许写成任一侧更强
    return {"win": w, "lose": l, "discordant": n, "p": p, "verdict": verdict}


def load():
    tj = json.loads(TEACHER.read_text(encoding="utf-8"))
    ids = sorted(tj["arms"]["A"]["votes"])
    if len(ids) != N_ITEMS:
        raise SystemExit(f"⛔ 题数 {len(ids)} != {N_ITEMS}（口径变了，⛔ 不许沿用旧判决）")
    tA = {i: maj(tj["arms"]["A"]["votes"][i]) for i in ids}
    tT = {i: maj(tj["arms"]["T"]["votes"][i]) for i in ids}
    stored = {r["id"]: bool(r["ok"]) for r in
              json.loads((D / "hard_ruler_v2/deepseek-flash_teacher.json").read_text(encoding="utf-8"))["recs"]
              if r["sub_axis"] == "contract_collq"}
    students = {}
    for s in SEEDS:
        p = D / "_ruler_runs" / f"s{s}_ruler2_{MAG}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        students[s] = {x["id"]: bool(x["ok"]) for x in d["detailed"]["R_nf4"] if x["id"] in set(ids)}
    return tj, ids, tA, tT, stored, students


def load_ruler():
    """格 4：全尺 304 题。老师 = 存盘臂 A（⚠ 只有 304 这一版；重跑 15 只跑了 72 题）。

    ⛔ 题数不等就抛 —— 口径一变，旧判决**不许沿用**。
    """
    recs = json.loads((RULER / "deepseek-flash_teacher.json").read_text(encoding="utf-8"))["recs"]
    ids = sorted(r["id"] for r in recs)
    if len(ids) != N_RULER:
        raise SystemExit(f"⛔ 全尺题数 {len(ids)} != {N_RULER}（口径变了，⛔ 不许沿用旧判决）")
    tA = {r["id"]: bool(r["ok"]) for r in recs}
    axis = {r["id"]: r["sub_axis"] for r in recs}
    students, present, meta = {}, [], {}
    recs_by = {"teacher": {r["id"]: r for r in recs}, "students": {}}
    for s in SEEDS:
        p = D / "_ruler_runs" / f"s{s}_ruler2_{MAG}.json"
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        students[s] = {x["id"]: bool(x["ok"]) for x in d["detailed"]["R_nf4"]}
        recs_by["students"][s] = {x["id"]: x for x in d["detailed"]["R_nf4"]}
        meta[s] = metadata_check(d)
        present.append(s)
    return ids, tA, axis, students, present, recs_by, meta


def pick_corpus(manifests):
    """纯函数：从若干训练清单里取出**唯一**的 `corpus`。

    ⛔ 缺失 / 不一致 ⇒ 抛 —— 「判不了」不许被读成「没有泄漏」
    （准则 08；[[work-style-failed-may-be-my-instrument]]）。
    """
    cs = []
    for m in manifests:
        c = (m or {}).get("corpus")
        if not c:
            raise ValueError("训练清单缺 corpus 字段 ⇒ 未核")
        cs.append(str(c))
    uniq = sorted(set(cs))
    if len(uniq) != 1:
        raise ValueError("各 seed 的训练语料不一致 ⇒ 一次泄漏检查做不了：%s" % uniq)
    return uniq[0]


def _training_corpus(seed):
    """学生**实际**吃的语料 —— 从它自己的训练清单读（⛔ 不从旁白常量猜）。"""
    p = D / MAG / ("s%d" % seed) / "TRAIN_MANIFEST.json"
    if not p.exists():
        raise SystemExit("⛔ 缺 %s ⇒ 判不了「训练语料是哪个」（⛔ 不退回常量）" % p)
    return p


def leakage(seeds):
    """格 4 的**有效性条件**：学生的训练语料 vs 评估尺子，三层都必须是 0。

    ⚠ 为什么必须是 0：学生**赢了** 61–74 题。若训练语料里见过评估题，那这 61–74 是
    **记忆**不是**泛化**，整条格 4 作废。⇒ 这条不许只写在文档里，**要跑**。
    ⚠ 语料路径取自被评估 adapter 的 `TRAIN_MANIFEST.json`（准则 32：量到的那一份 = 写下的那一份）。
    """
    def rows(p):
        return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]

    man = [json.loads(_training_corpus(s).read_text(encoding="utf-8")) for s in seeds]
    corpus = pick_corpus(man)
    cpath = pathlib.Path(corpus)
    if not cpath.is_absolute():
        cpath = REPO / cpath
    ev = rows(RULER / "tasks.jsonl")
    tr = rows(cpath / "tasks.jsonl")
    return dict(_overlap(ev, tr), eval_n=len(ev), train_n=len(tr),
                corpus=corpus, corpus_src="adapter TRAIN_MANIFEST.json（%d/%d 一致）"
                                          % (len(seeds), len(seeds)))


def _overlap(ev, tr):
    """纯函数 —— `--selftest` 喂**已知有重叠**的两份，证明它真的会非零（准则 10）。"""
    def inp(t):
        return (t.get("input") or t.get("prompt") or "").strip()
    return {"input_overlap": len({inp(t) for t in ev} & {inp(t) for t in tr}),
            "id_overlap": len({t.get("id") for t in ev} & {t.get("id") for t in tr}),
            "skeleton_overlap": len({t.get("skeleton_id") for t in ev} & {t.get("skeleton_id") for t in tr})}


_FV = None


def _verdict_mod():
    """strict 口径的**唯一**定义在冻结件 `four_arm_verdict.strict_from_why` 里。

    ⛔ 不在这里另写一份解析器 —— 两份定义会各自漂移，而漂移之后两边**都看着正常**
    （[[work-style-endpoint-formula-lives-with-its-producer]]）。
    """
    global _FV
    if _FV is None:
        import importlib.util
        p = pathlib.Path(__file__).resolve().parent / "four_arm_verdict.py"
        spec = importlib.util.spec_from_file_location("_fv_for_distill_face", p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _FV = m
    return _FV


def strict_ok(rec, sw):
    """lenient `ok` ∧（发出的 industry == 尺子 `slots.sw` 正式申万主名）。

    ⚠ `detailed.R_nf4[].ok` 是 **lenient**（`args_any` 命中就算对）。冻结件的**主口径**是
    strict ⇒ 只报 lenient = 两边**都被放宽**，而放宽的幅度**两边不一样**
    （实测：老师 98→75，学生几乎不动 ⇒ lenient 低估学生 20 分）。
    解析不出 ⇒ `None` = **判不了**（⛔ 不许当 0 摊进分母）。
    """
    if not rec.get("ok"):
        return False
    if sw is None:
        return None
    return _verdict_mod().strict_from_why(rec.get("why"), sw)


def load_sw():
    """尺子每题声明的正式申万主名（`slots.sw`）；没有这一槽的题 ⇒ strict 不可判。"""
    rows = [json.loads(l) for l in (RULER / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    return {t["id"]: (t.get("slots") or {}).get("sw") for t in rows}


def metadata_check(d):
    """工件自带的 `kind` / `scale_warning` / `cond2_pass` **⛔ 不许按字面读**。

    ⚠ 生产者是**冻结**的 `scripts/mc4_probe_eval.py`，它把另一条 run（n=32 · 4 优化步 ·
    单 seed · f16 量化门禁）的模板文本原样写进**每一次**评测工件 —— 包括这次 n=304 的全尺。
    本函数只做一件：把「声明」与**实测**对拍，矛盾**落成字段**（⛔ 只写在交接文档里 =
    不在通路上 ⇒ 下一个人读到的仍是那句假的自述）。
    """
    det = ((d.get("detailed") or {}).get("R_nf4")) or []
    n = len(det)
    kind = str(d.get("kind") or "")
    deltas = {k: v for k, v in d.items() if k.startswith("delta_")}
    return {"declared_kind": kind[:72],
            "measured_n": n,
            "stale_template": ("N=32" in kind and n != 32),
            "cond2_pass": d.get("cond2_pass"),
            # cond2 的全部 delta_* 都是 null ⇒ 那个判定**根本没执行** ⇒ false 是空的
            "cond2_evaluated": any(v is not None for v in deltas.values())}


def run(out_path: str | None = None) -> int:
    tj, ids, tA, tT, stored, students = load()
    out = {"as_of": datetime.datetime.now().isoformat(timespec="seconds"),
           "face": "蒸馏", "ledger": "C-M11", "n_items": len(ids), "seeds": SEEDS,
           "caliber": {"teacher": "3 重复多数票", "student": "贪心单发（do_sample=False）",
                       "note": "多数票抬高参照 ⇒ 学生侧吃逆风 ⇒ 本判决是下界"},
           "forbidden": "禁止「静态蒸馏只能继承老师的判断、不能超过它」",
           "forced_difference": "同题面同判分器上 student_A − teacher_A 的配对分歧对；无结构基线预测 win=lose=0",
           "producer": [str(TEACHER.relative_to(REPO)).replace("\\", "/"),
                        f"logs/tmp/_mc4/_ruler_runs/s{{seed}}_ruler2_{MAG}.json"]}

    # ── 格 1：信息饥饿（两边都不给规则句）──
    rows = []
    for s in SEEDS:
        j = judge(tA, students[s], ids)
        rows.append({"seed": s, "student_A": sum(students[s][i] for i in ids),
                     "teacher_A": sum(tA.values()), **j})
        print("  seed %d  学生A=%2d  老师A=%2d | 赢 %2d / 输 %d / 分歧 %2d | p=%.3g"
              % (s, rows[-1]["student_A"], rows[-1]["teacher_A"], j["win"], j["lose"], j["discordant"], j["p"]))
    out["cell1_info_starved"] = rows
    out["cell1_all_seeds_agree"] = all(r["verdict"] == "B_AHEAD" for r in rows)

    # ── 老师底色两版（⛔ 不挑）──
    j_stored = judge(stored, students[SEEDS[0]], ids)
    out["teacher_baseline_versions"] = {
        "rerun_A": sum(tA.values()), "stored_A": sum(stored.values()),
        "stored_vs_rerun": judge(stored, tA, ids),
        "note": "两版都印；主判用重跑 A（gate0 已过）"}

    # ── 格 2：老师侧信息拉平（同一 72 题）──
    j2 = judge(tA, tT, ids)
    out["cell2_teacher_info_leveled"] = {"teacher_A": sum(tA.values()), "teacher_T": sum(tT.values()), **j2}
    print("  老师 A=%d → T=%d | 翻面 %d / 反向 %d | p=%.3g"
          % (sum(tA.values()), sum(tT.values()), j2["win"], j2["lose"], j2["p"]))

    # ── 格 3：学生侧信息拉平 —— 学生 T vs **老师 T=72**（⛔ 不预测；有 5/5 才读）──
    probe = [D / "_sentence_runs" / f"s{s}_sentence_only.json" for s in SEEDS]
    have3 = [p for p in probe if p.exists()]
    if len(have3) == N_SEEDS:
        rows3 = []
        for s in SEEDS:
            d = json.loads((D / "_sentence_runs" / f"s{s}_sentence_only.json").read_text(encoding="utf-8"))
            sA = {i: bool(d["items"]["A"][i]["ok"]) for i in ids}
            sT = {i: bool(d["items"]["T"][i]["ok"]) for i in ids}
            j3 = judge(tT, sT, ids)          # 参照 = 老师 T；待比 = 学生 T
            rows3.append({"seed": s, "student_A": sum(sA[i] for i in ids),
                          "student_T": sum(sT[i] for i in ids),
                          "delta_T_minus_A": sum(sT[i] for i in ids) - sum(sA[i] for i in ids),
                          "teacher_T": sum(tT.values()), **j3})
            print("  seed %d  学生A=%2d → T=%2d (Δ%+d)  老师T=%2d | 学生赢 %2d / 输 %d | p=%.3g | %s"
                  % (s, rows3[-1]["student_A"], rows3[-1]["student_T"], rows3[-1]["delta_T_minus_A"],
                     rows3[-1]["teacher_T"], j3["win"], j3["lose"], j3["p"], j3["verdict"]))
        out["cell3_student_info_leveled"] = {
            "state": "PRESENT", "files": [p.name for p in have3], "rows": rows3,
            "teacher_T": sum(tT.values()), "n_items": len(ids),
            "student_T_max": max(r["student_T"] for r in rows3),
            "seeds_with_positive_delta": sum(1 for r in rows3 if r["delta_T_minus_A"] > 0),
            "seeds_with_zero_delta": sum(1 for r in rows3 if r["delta_T_minus_A"] == 0),
            "seeds_below_teacher_T": sum(1 for r in rows3 if r["student_T"] < sum(tT.values())),
        }
    else:
        out["cell3_student_info_leveled"] = {
            "state": "ABSENT（脚本就绪，待 GPU）" if not have3 else "PARTIAL（%d/5）" % len(have3),
            "files": [p.name for p in have3]}

    # ── 格 4：**全尺 304 题**（老师未饱和 ⇒ 双向可判）──────────────
    # ⚠ 为什么格 4 比格 3 强：格 3 的参照老师 T=72/72 ⇒ **结构上单向**，学生赢不了。
    #   格 4 的参照老师 A=218/304 ⇒ 两个方向都能红，且**学生没有任何信息优势**
    #   （语料就是老师自己在这套尺子**之外**的产出）⇒ 这才是「超过老师」的真判决。
    try:
        r_ids, rtA, axis, rstud, present4, rrecs, rmeta = load_ruler()
    except SystemExit as e:
        out["cell4_full_ruler"] = {"state": "ABSENT", "why": str(e)}
        present4 = []
    if present4:
        leak = leakage(present4)
        leak_ok = (leak["input_overlap"] == 0 and leak["id_overlap"] == 0
                   and leak["skeleton_overlap"] == 0)
        print("\n  [格4 · 全尺 %d 题] 泄漏检查：%s ⇒ %s"
              % (leak["eval_n"], json.dumps(leak, ensure_ascii=False),
                 "OK" if leak_ok else "⛔ 训练见过评估题 ⇒ 格 4 作废"))
        rows4 = []
        for s in present4:
            j = judge(rtA, rstud[s], r_ids)
            rows4.append({"seed": s, "student_A": sum(rstud[s][i] for i in r_ids),
                          "teacher_A": sum(rtA[i] for i in r_ids), **j})
            print("  seed %d  学生=%3d  老师=%3d | 赢 %2d / 输 %2d | p=%.3g | %s"
                  % (s, rows4[-1]["student_A"], rows4[-1]["teacher_A"],
                     j["win"], j["lose"], j["p"], j["verdict"]))
        # 逐轴 —— ⛔ 只报总量会把「赢面全在两条口语轴」这件事藏起来
        axes = []
        for a in sorted(set(axis.values())):
            sub = [i for i in r_ids if axis[i] == a]
            t_ok = sum(rtA[i] for i in sub)
            w = l = 0
            for s in present4:
                j = judge(rtA, rstud[s], sub)
                w += j["win"]; l += j["lose"]
            axes.append({"axis": a, "n": len(sub), "teacher_A": t_ok,
                         "teacher_saturated": t_ok == len(sub),
                         "student_A_by_seed": [sum(rstud[s][i] for i in sub) for s in present4],
                         "wins_5seed": w, "losses_5seed": l})
            print("    %-18s n=%2d 老师=%2d%s | 学生=%s | 赢 %3d / 输 %2d"
                  % (a, len(sub), t_ok, "（满格）" if t_ok == len(sub) else "",
                     "/".join(str(x) for x in axes[-1]["student_A_by_seed"]), w, l))
        sat = [x for x in axes if x["teacher_saturated"]]
        # 老师对、学生错 —— 逐题回归普查（⛔ 净额为正不等于处处为正）
        reg = {}
        for s in present4:
            for i in r_ids:
                if rtA[i] and not rstud[s][i]:
                    reg[i] = reg.get(i, 0) + 1
        always = sorted([i for i, c in reg.items() if c == len(present4)])

        # ── 格 4 · 第二条腿：**strict 口径**（冻结件的**主口径**就是这一条）──
        # ⚠ `detailed.R_nf4[].ok` 是 lenient。只报 lenient ⇒ 两边都被放宽，而**放宽的
        #   幅度两边不一样**（实测：老师 98→75 掉 23，学生几乎不动）⇒ 单腿会把差距**低估**。
        # ⚠ 判不了的题（`slots.sw` 缺席 / `why` 里没有 combo）**单列**，⛔ 不当 0 摊进分母。
        try:
            smap = load_sw()
            st_t = {i: strict_ok(rrecs["teacher"][i], smap.get(i)) for i in r_ids}
            st_s = {s: {i: strict_ok(rrecs["students"][s][i], smap.get(i)) for i in r_ids}
                    for s in present4}
            comp = [i for i in r_ids if st_t[i] is not None
                    and all(st_s[s][i] is not None for s in present4)]
            undec = sorted(set(r_ids) - set(comp))
            st_rows = []
            for s in present4:
                j = judge({i: st_t[i] for i in comp}, {i: st_s[s][i] for i in comp}, comp)
                st_rows.append({"seed": s, "n": len(comp),
                                "teacher_A": sum(st_t[i] for i in comp),
                                "student_A": sum(st_s[s][i] for i in comp), **j})
                print("  [strict] seed %d 学生=%3d 老师=%3d | 赢 %2d / 输 %2d | p=%.3g | %s"
                      % (s, st_rows[-1]["student_A"], st_rows[-1]["teacher_A"],
                         j["win"], j["lose"], j["p"], j["verdict"]))
            same_sub_len = []
            for s in present4:
                j = judge({i: rtA[i] for i in comp}, {i: rstud[s][i] for i in comp}, comp)
                same_sub_len.append({"seed": s, "teacher_A": sum(rtA[i] for i in comp),
                                     "student_A": sum(rstud[s][i] for i in comp), **j})
            print("  [strict] 可比 %d 题 · 判不了 %d 题 · 同一子集上 lenient 的差 = %s"
                  % (len(comp), len(undec),
                     "/".join("%+d" % (r["student_A"] - r["teacher_A"]) for r in same_sub_len)))
            strict_leg = {
                "caliber_definition": "four_arm_verdict.strict_from_why（唯一出处，⛔ 此处不另写）",
                "n_comparable": len(comp), "n_undecidable": len(undec),
                "undecidable_ids": undec,
                "note": "判不了 = 题无 `slots.sw` 或 `why` 解析不出 combo（⛔ 不当 0 摊进分母）",
                "teacher_A": sum(st_t[i] for i in comp),
                "lenient_on_same_subset": same_sub_len,
                "rows": st_rows,
                "verdict": ("B_AHEAD_ALL_SEEDS" if leak_ok and st_rows and
                            all(r["verdict"] == "B_AHEAD" for r in st_rows) else "INCONCLUSIVE"),
            }
        except Exception as e:                      # 判不了就必须**红**，⛔ 不许静默跳过
            strict_leg = {"state": "ABSENT", "why": repr(e)}
            print("  ⛔ strict 腿没跑成：%r" % (e,))

        out["cell4_full_ruler"] = {
            "state": "PRESENT", "n_items": len(r_ids), "seeds": present4,
            "leakage": leak, "leakage_ok": leak_ok,
            "teacher_baseline": "存盘臂 A（3 重复多数票）；⚠ 只有这一版覆盖 304 题",
            "artifact_metadata": rmeta,
            "rows": rows4,
            "axes": axes,
            "saturated_axes": {"n_items": sum(x["n"] for x in sat),
                               "wins_5seed": sum(x["wins_5seed"] for x in sat),
                               "losses_5seed": sum(x["losses_5seed"] for x in sat)},
            "student_never_wins_saturated": all(x["wins_5seed"] == 0 for x in sat),
            "regressed_items": {"ever": len(reg), "all_5_seeds": always},
            "strict": strict_leg,
            "verdict": ("B_AHEAD_ALL_SEEDS" if leak_ok and
                        all(r["verdict"] == "B_AHEAD" for r in rows4) and
                        strict_leg.get("verdict") == "B_AHEAD_ALL_SEEDS" else "INCONCLUSIVE"),
        }
        print("  ⇒ 格 4 判决：%s · 饱和轴（老师满格 %d 题）学生赢 %d / 输 %d"
              % (out["cell4_full_ruler"]["verdict"],
                 out["cell4_full_ruler"]["saturated_axes"]["n_items"],
                 out["cell4_full_ruler"]["saturated_axes"]["wins_5seed"],
                 out["cell4_full_ruler"]["saturated_axes"]["losses_5seed"]))
        print("     5 seed 全错的题 = %s" % (", ".join(always) if always else "无"))
        for s, mv in rmeta.items():
            if mv["stale_template"] or not mv["cond2_evaluated"]:
                print("     ⚠ seed %d 工件自述与实测对不上：kind=%r（实测 n=%d · stale=%s）· "
                      "cond2_pass=%s 但 delta_* 全 null ⇒ **未执行**（⛔ 不是 false 判决）"
                      % (s, mv["declared_kind"], mv["measured_n"], mv["stale_template"],
                         mv["cond2_pass"]))

    # ── 面级判决 ──
    flip = (out["cell1_all_seeds_agree"] and
            out["cell2_teacher_info_leveled"]["verdict"] == "B_AHEAD")   # b=T · a=A
    out["face_verdict"] = ("HALF_ALIVE_DIRECTION_FLIPS" if flip else "INCONCLUSIVE")
    out["face_note"] = ("禁令可判真假（有生产者 + 有判决器）；方向随**信息**翻转 ⇒ 机制层（软标签/KL）"
                        "仍按 `C-M11` 收线，⛔ 本件不改台账")
    print("\n⇒ 面级判决：%s" % out["face_verdict"])
    print("   %s" % out["face_note"])
    if out_path:
        p = pathlib.Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("   [out] 已写 %s（%d 字节）" % (out_path, p.stat().st_size))
    return 0


def selftest() -> int:
    """准则 10 / 18：拿**已知坏**喂 `judge`，证明它真的会翻红 —— ⛔ 且两个方向都喂。"""
    ids = [f"x{i}" for i in range(N_ITEMS)]
    good = {i: (i in []) for i in ids}
    cases = []

    # ① 逐题相同 ⇒ 必须 NO_DIFFERENCE（证明它不是「只要跑就报学生赢」）
    same = {i: False for i in ids}
    cases.append(("identical", judge(same, dict(same), ids), "NO_DIFFERENCE"))

    # ② 学生更强（老师全错、学生对一半）⇒ STUDENT_EXCEEDS
    t_all_bad = {i: False for i in ids}
    s_half = {i: (j % 2 == 0) for j, i in enumerate(ids)}
    cases.append(("b_ahead", judge(t_all_bad, s_half, ids), "B_AHEAD"))

    # ③ 老师更强（学生对、老师错的反向）⇒ TEACHER_EXCEEDS
    cases.append(("a_ahead", judge(s_half, t_all_bad, ids), "A_AHEAD"))

    # ④ 不显著（只翻 1 题）⇒ INDISTINCT（⛔ 不许因为 win>lose 就报赢）
    s_one = {i: False for i in ids}
    s_one[ids[0]] = True
    cases.append(("one_flip", judge(t_all_bad, s_one, ids), "INDISTINCT"))

    # ⑤⭐ 格 4 的有效性闸（泄漏检查）必须**能非零** —— ⛔ 否则它是一条恒真闸。
    #   喂「评估集 == 训练集」这份**已知坏**样本 ⇒ 三层都必须报出重叠。
    same_rows = [{"id": "x1", "input": "同一句", "skeleton_id": "sk_a"},
                 {"id": "x2", "input": "另一句", "skeleton_id": "sk_b"}]
    ov = _overlap(same_rows, same_rows)
    cases.append(("leak_detected", {"verdict": "OK" if min(ov.values()) == 2 else "MISS",
                                    "p": 0.0, "win": 0, "lose": 0}, "OK"))

    # ⑥⭐ strict 腿必须**与 lenient 分得开** —— ⛔ 否则它就是 lenient 换了个名字。
    #   喂**已知坏**样本：lenient 判对（`args_any` 收了 `医药`），strict 必须判错（`医药` ≠ `医药生物`）。
    loose = {"ok": True, "why": "工具与参数都对（命中 args_any 之一: {'industry': '医药'}）"}
    exact = {"ok": True, "why": "工具与参数都对（命中 args_any 之一: {'industry': '医药生物'}）"}
    try:
        d1 = (strict_ok(loose, "医药生物") is False)      # 必须 False，⛔ None 也不行
        d2 = (strict_ok(exact, "医药生物") is True)
        d3 = (strict_ok({"ok": True, "why": "工具与参数都对"}, "医药生物") is None)  # 判不了
        ok6 = d1 and d2 and d3
        note = "diverges=%s exact=%s unparsable_is_None=%s" % (d1, d2, d3)
    except Exception as e:
        ok6, note = False, repr(e)
    cases.append(("strict_leg", {"verdict": "OK" if ok6 else "MISS", "p": 0.0, "win": 0, "lose": 0,
                                 "note": note}, "OK"))

    # ⑦ 工件自述对拍必须**两个方向都动**（⛔ 否则它是一条恒绿的装饰）：
    #   已知坏 = n=304 的工件自称「N=32」且 delta_* 全 null；已知好 = 自述与实测一致。
    bad_d = {"kind": "训练集拟合门禁（N=32）", "detailed": {"R_nf4": [{}] * 304},
             "cond2_pass": False, "delta_train_f16": None}
    good_d = {"kind": "全尺 304 题", "detailed": {"R_nf4": [{}] * 304},
              "cond2_pass": True, "delta_train_f16": 0.25}
    mb, mg = metadata_check(bad_d), metadata_check(good_d)
    ok7 = (mb["stale_template"] is True and mb["cond2_evaluated"] is False
           and mg["stale_template"] is False and mg["cond2_evaluated"] is True)
    cases.append(("meta_check", {"verdict": "OK" if ok7 else "MISS", "p": 0.0, "win": 0, "lose": 0,
                                 "note": "stale=%s/%s cond2_ev=%s/%s"
                                         % (mb["stale_template"], mg["stale_template"],
                                            mb["cond2_evaluated"], mg["cond2_evaluated"])}, "OK"))

    # ⑧ 泄漏检查的**语料来源**必须从 adapter 自己的清单读 —— 喂已知坏：
    #   各 seed 不一致 / 缺字段都必须**抛**（⛔ 不许静默退回一个常量）。
    ok8, note8 = False, ""
    try:
        same_c = pick_corpus([{"corpus": "x"}, {"corpus": "x"}])
        try:
            pick_corpus([{"corpus": "x"}, {"corpus": "y"}]); bad8a = False
        except ValueError:
            bad8a = True
        try:
            pick_corpus([{"corpus": "x"}, {}]); bad8b = False
        except ValueError:
            bad8b = True
        ok8 = (same_c == "x" and bad8a and bad8b)
        note8 = "same=%s mismatch_raises=%s missing_raises=%s" % (same_c, bad8a, bad8b)
    except Exception as e:
        note8 = repr(e)
    cases.append(("corpus_source", {"verdict": "OK" if ok8 else "MISS", "p": 0.0, "win": 0, "lose": 0,
                                    "note": note8}, "OK"))

    bad = 0
    for name, r, want in cases:
        got = r["verdict"]
        ok = got == want
        print("  [%s] %-14s ⇒ %-22s p=%.3g  %s"
              % ("PASS" if ok else "FAIL", name, got, r["p"],
                 ("" if ok else f"期望 {want} ") + str(r.get("note", ""))))
        bad += 0 if ok else 1
    print("SELFTEST %s（%d/%d）" % ("PASS" if bad == 0 else "FAIL", len(cases) - bad, len(cases)))
    return 0 if bad == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    # ⭐ `--out`：让**派生记录由产生它的同一支函数写出**（准则 32：量到的那一份 = 写下的那一份）。
    # ⛔ 默认不写盘（本件的既有用法是「只打印」）；⛔ 不覆盖 `_sentence_runs/cell_now.json`（那是 10-17 的快照）。
    ap.add_argument("--out", default=None, help="把本次读数写成 JSON（派生记录）")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    return run(out_path=a.out)


if __name__ == "__main__":
    raise SystemExit(main())
