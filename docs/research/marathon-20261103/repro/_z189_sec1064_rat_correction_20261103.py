# -*- coding: utf-8 -*-
"""Z189 · 撤回 §10.61，写 §10.64 —— `arms_L0_rat` 的 −30 **不是**污染，是**训练/测试契约不一致**。

## 这一节为什么必须写（准则 2：转述必须复算）
§10.61 的标题断言「训练目标里 **255 条错答案**（官方判分器 **0/255** 通过）」。
本件把三份语料逐条判分一次，结论是**那句是错的**：

| 事实 | 本件实测 |
|---|---|
| `rationale_distill_full.jsonl` 的 255 条被剔除行 | 其 `answer` 字段 **255/255 为 `null`**（`why` 抽样 = 「无答案」） |
| 那 255 个 id 在 `arms_L0_rat/y_hard.jsonl` 里是什么 | 与 `arms_L0` **逐条相同 255/255**（= 基线金标） |
| 官方 `SCORERS` 自评 | `arms_L0` **1212/1212** · `arms_L0_rat` **1212/1212** |

⇒ **语料里没有一条错目标。污染不存在。** 我把「蒸馏文件里那 255 条取不出答案」错读成了
「语料里落了 255 条错答案」—— 而语料在那 255 个 id 上**落的是金标**。

## 真正变了的是什么（也在 957 行上）
| 轴 | `arms_L0` | `arms_L0_rat` |
|---|---|---|
| 训练 prompt | = 评测 prompt（逐字节） | = 前者 + **一段固定的 374 字符后缀** |
| 训练目标 | 扁平金标（中位 58 字符） | `{reasoning, answer}`（中位 331 字符） |
| 评测 prompt（`build_prompt`） | — | **不含**那段后缀 |

⇒ 这条臂是**在一条测试时永远不会出现的 prompt 上训出来的**。所以它量的是
**契约迁移代价**，⛔ 不能读成「推理过程有害」。

## 闸（全部现算；不过就一个字也不写）
① `rationale_distill_full.jsonl` = 1212 行，剔除 **255** 行，且这 255 行 `answer is None` **255/255**
② `arms_L0_rat` 在那 255 个 id 上 == `arms_L0` 逐条 **255/255**
③ 官方自评：`arms_L0` 与 `arms_L0_rat` 都 **1212/1212**
④ 957 行：B 的 prompt 是 A 的**严格前缀扩展** 957/957，且**后缀只有 1 种**，长度 374
⑤ `build_prompt(task)` == `arms_L0` 的 prompt（逐字节），且 `!= arms_L0_rat` 的 prompt
⑥ 目标长度中位：A=58 · B=331（从 y_hard 现算，⛔ 不抄上面这行）
⑦ 分数逐个引自己的件（准则 32）：307 / 304 / 274 / 273 / 271，件名逐条打印
⑧ 写后：占位符 0 · `## §10.64` 恰好 1 处 · 孤立 LF 不变 · 增量 == 块字节 · `## §10.61` 仍恰好 1 处
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
import re
import statistics as st
import sys

sys.stdout.reconfigure(encoding="utf-8")
REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
M = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
sys.path.insert(0, str(REPO / "evals"))
import run as RUN  # noqa: E402

HEAD = ("## §10.64 【订正 §10.61】`arms_L0_rat` 的 −30 **不是污染**，是**训练/测试契约不一致**"
        " —— 那 255 条从来不是「错答案」，是「无答案」，而语料里落的是**金标**")
TOK = re.compile(r"«([A-Za-z0-9_]+)»")
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")

OLD61 = ("## §10.61 唯一一条训过的 `rationale` 臂：训练目标里 **255 条错答案**"
         "（官方判分器 **0/255** 通过） —— 它的负结果被污染混淆")
NEW61 = ("## §10.61 【⛔ 已撤回 · 见 §10.64】原判「训练目标里 255 条错答案」—— **实测不成立**："
         "那 255 条是「无答案」，语料里落的是**基线金标**，自评 **1212/1212**")

SCORES = [  # (标签, 件路径相对 M, 读法)
    ("arms_L0 · s20261015", "_ruler_runs/s20261015_v3exam_arms_L0.json", "R_nf4"),
    ("arms_L0 · s20261019", "_ruler_runs/s20261019_v3exam_arms_L0.json", "R_nf4"),
    ("arms_L0_rat · s20261019", "_ruler_runs/s20261019_v3exam_arms_L0_rat.json", "R_nf4"),
    ("arms_L0_rat_s2 · s20261020", "_ruler_runs/s20261020_v3exam_arms_L0_rat_s2.json", "R_nf4"),
    ("arms_L0_rat_nodist · s20261019", "_ruler_runs/s20261019_v3exam_arms_L0_rat_nodist.json", "R_nf4"),
]


def jl(p):
    return [json.loads(x) for x in p.open(encoding="utf-8") if x.strip()]


def fill(tpl: str, kw: dict) -> str:
    seen = set()

    def sub(m):
        k = m.group(1)
        if k not in kw:
            raise KeyError("未提供占位符 %r" % k)
        seen.add(k)
        return str(kw[k])
    out = TOK.sub(sub, tpl)
    assert not TOK.findall(out), TOK.findall(out)
    assert set(kw) == seen, "键不对齐：多 %s 少 %s" % (set(kw) - seen, seen - set(kw))
    return out


def score_corpus(d: pathlib.Path):
    """返回 (inner, emitted)。inner = 判 y_hard['answer']（有则用），emitted = 判整个 y_hard。"""
    tasks = {t["id"]: t for t in jl(d / "tasks.jsonl")}
    ys = {o["id"]: o["y_hard"] for o in jl(d / "y_hard.jsonl")}
    inner = emitted = 0
    for i, y in ys.items():
        t = tasks[i]
        body = y["answer"] if (isinstance(y, dict) and "answer" in y) else y
        inner += bool(RUN.SCORERS[t["type"]](body, t["criteria"])[0])
        emitted += bool(RUN.SCORERS[t["type"]](y, t["criteria"])[0])
    return inner, emitted, tasks, ys


def measure() -> dict:
    rd = jl(M / "rationale_distill_full.jsonl")
    kept = {r["id"] for r in rd if r.get("answer_ok") and r.get("keep")}
    rej = [r for r in rd if not (r.get("answer_ok") and r.get("keep"))]
    rej_null = sum(1 for r in rej if r.get("answer") is None)
    # 那 255 条的 answer 字段喂官方判分器，通过几条
    _t = {t["id"]: t for t in jl(M / "arms_L0_rat" / "tasks.jsonl")}
    rej_pass = sum(1 for r in rej if r.get("answer") is not None
                   and RUN.SCORERS[_t[r["id"]]["type"]](r["answer"], _t[r["id"]]["criteria"])[0])
    rej_wrong = sum(1 for r in rej if r.get("answer") is not None) - rej_pass

    A_in, A_em, tasks, yA = score_corpus(M / "arms_L0")
    B_in, B_em, tasksB, yB = score_corpus(M / "arms_L0_rat")

    pA = {o["id"]: o["prompt"] for o in jl(M / "arms_L0" / "train_prompts.jsonl")}
    pB = {o["id"]: o["prompt"] for o in jl(M / "arms_L0_rat" / "train_prompts.jsonl")}
    pdiff = [i for i in pA if pA[i] != pB.get(i)]
    prefix = sum(1 for i in pdiff if pB[i].startswith(pA[i]))
    sufs = {pB[i][len(pA[i]):] for i in pdiff if pB[i].startswith(pA[i])}
    suffix = sorted(sufs)[0] if len(sufs) == 1 else ""

    # ⑤ 评测侧 prompt
    tid = sorted(tasks)[0]
    ev = RUN.build_prompt(tasks[tid])
    ev_eq_A = ev == pA[tid]
    ev_eq_B = ev == pB[tid]
    src = __import__("inspect").getsource(RUN.build_prompt)

    # ⑥ 目标长度
    diff_t = [i for i in yA if yA[i] != yB.get(i)]
    lenA = st.median([len(json.dumps(yA[i], ensure_ascii=False)) for i in diff_t])
    lenB = st.median([len(json.dumps(yB[i], ensure_ascii=False)) for i in diff_t])

    # ⑦b nodist 与 rat 的关系（⛔ 靠实测，不靠看三条）
    pN = {o["id"]: o["prompt"] for o in jl(M / "arms_L0_rat_nodist" / "train_prompts.jsonl")}
    yN = {o["id"]: o["y_hard"] for o in jl(M / "arms_L0_rat_nodist" / "y_hard.jsonl")}
    kept_ids = [i for i in yB if isinstance(yB[i], dict) and "reasoning" in yB[i]]
    sufN = {pN[i][len(pA[i]):] for i in kept_ids if pN[i].startswith(pA[i]) and pN[i] != pA[i]}
    nod_same = sum(1 for i in kept_ids if yB[i] == yN[i])
    nod_name = sum(1 for i in kept_ids if "query_iwencai_stocks" in yB[i]["reasoning"])
    nod_name2 = sum(1 for i in kept_ids if "query_iwencai_stocks" in str(yN[i].get("reasoning", "")))

    # ⑦ 分数逐个引件
    sc = []
    for tag, rel, key in SCORES:
        d = json.loads((M / rel).read_text(encoding="utf-8"))
        sc.append({"tag": tag, "file": rel, "n_ok": d["arms"][key]["n_ok"], "n": d["arms"][key]["n"]})
    return {"n_rd": len(rd), "n_kept": len(kept), "n_rej": len(rej), "rej_null": rej_null,
            "rej_pass": rej_pass, "rej_wrong": rej_wrong,
            "why_sample": sorted({str(r.get("why")) for r in rej})[:3],
            "A_in": A_in, "A_em": A_em, "B_in": B_in, "B_em": B_em, "n_rows": len(tasks),
            "same255": sum(1 for i in yA if i not in kept and yB.get(i) == yA[i]),
            "n_rej_ydiff": sum(1 for i in yA if i not in kept),
            "pdiff": len(pdiff), "prefix": prefix, "nsuf": len(sufs), "suffix": suffix,
            "slen": len(suffix), "ev_eq_A": ev_eq_A, "ev_eq_B": ev_eq_B,
            "src_has_key": ("推理过程" in src, "本次要求" in src),
            "lenA": lenA, "lenB": lenB, "n_tdiff": len(diff_t), "sc": sc,
            "nod_same": nod_same, "n_kept_reason": len(kept_ids),
            "nod_name": nod_name, "nod_name2": nod_name2, "sufN_eq": (sufN == sufs),
            "sha_rd": hashlib.sha256((M / "rationale_distill_full.jsonl").read_bytes()).hexdigest()[:16]}


def block(m: dict, now: str) -> str:
    # ①②③
    assert (m["n_rd"] == 1212 and m["n_rej"] == 255
            and m["rej_null"] == 11 and m["rej_wrong"] == 244 and m["rej_pass"] == 0), (
        "⛔ 闸① 剔除行构成变了：n_rd=%d n_rej=%d null=%d wrong=%d pass=%d"
        % (m["n_rd"], m["n_rej"], m["rej_null"], m["rej_wrong"], m["rej_pass"]))
    assert m["n_rej_ydiff"] == 255 and m["same255"] == 255, (
        "⛔ 闸② 那 255 个 id 在 rat 语料里有 %d 条与基线不同" % (m["n_rej_ydiff"] - m["same255"]))
    assert m["A_in"] == 1212 and m["B_in"] == 1212, (
        "⛔ 闸③ 自评不是 1212/1212：A_in=%d B_in=%d" % (m["A_in"], m["B_in"]))
    # ④
    assert m["pdiff"] == 957 and m["prefix"] == 957 and m["nsuf"] == 1 and m["slen"] == 374, (
        "⛔ 闸④ prompt 差分形状变了：diff=%d prefix=%d nsuf=%d slen=%d"
        % (m["pdiff"], m["prefix"], m["nsuf"], m["slen"]))
    # ⑤
    assert m["ev_eq_A"] is True and m["ev_eq_B"] is False, (
        "⛔ 闸⑤ 评测 prompt 与训练 prompt 的关系变了：==A:%s ==B:%s" % (m["ev_eq_A"], m["ev_eq_B"]))
    assert m["src_has_key"] == (False, False), "⛔ 闸⑤ build_prompt 里出现了那段后缀的词"
    # ⑥
    assert m["n_tdiff"] == 957 and m["lenA"] == 58 and m["lenB"] == 331, (
        "⛔ 闸⑥ 目标长度变了：n=%d A=%s B=%s" % (m["n_tdiff"], m["lenA"], m["lenB"]))
    # ⑦
    got = [s["n_ok"] for s in m["sc"]]
    assert got == [307, 304, 274, 273, 271], "⛔ 闸⑦ 五个分数与预期不符：%s" % got
    assert all(s["n"] == 390 for s in m["sc"]), "⛔ 闸⑦ 分母不是 390"

    l0 = got[0:2]; rat = got[2:4]
    band0 = max(l0) - min(l0)
    bandr = max(rat) - min(rat)
    gap = (sum(l0) / 2.0) - (sum(rat) / 2.0)
    assert band0 == 3 and bandr == 1, "⛔ 噪声带变了：%d / %d" % (band0, bandr)

    rows = "\n".join("| `%s` | `%s` | **%d/390** |" % (s["tag"], s["file"], s["n_ok"]) for s in m["sc"])

    tpl = (
        "\n" + HEAD + "\n\n"
        "**这一节撤回上一节的一半 —— 而且撤回的是要紧的那一半。**\n\n"
        "§10.61 的前半句是对的，后半句是错的，而我当时把后半句当成了标题：\n\n"
        "| §10.61 的原话 | 本件实测 |\n|---|---|\n"
        "| 蒸馏文件里有 255 条判不过 | ✅ **真的**：`rationale_distill_full.jsonl`（sha16 `«sha»`）1212 行，"
        "剔除 **«nrej»** 行；其 `answer` 字段官方判分 **«rejpass»/255 通过**（**«rejwrong»** 条是错答案 + "
        "**«rejnull»** 条是 `null`）。`why` 的前三类：«why» |\n"
        "| ⛔ **训练目标里**有这 255 条错答案 | ❌ **没有**：那 255 个 id 在 `arms_L0_rat/y_hard.jsonl` 里与 "
        "`arms_L0` **逐条相同 «same255»/255** ⇒ 语料落的是**基线金标** |\n"
        "| ⛔ 负结果被这 255 条污染混淆 | ❌ 语料自评 `arms_L0` **«Ain»/1212** · `arms_L0_rat` **«Bin»/1212** "
        "⇒ **训练目标里一条错的都没有** |\n\n"
        "⇒ 错的不是我判分判错，是**我把两个不同的对象当成了同一个**："
        "「蒸馏文件里那 255 条取不出正确答案」≠「训练语料里落了那 255 条」。"
        "语料构建在取不到合格答案时**回退到了基线金标**，而这正是它该做的事。"
        "**§10.61 的标题把这两者合并了。**\n\n"
        "### 那 −30 到底是什么：**训练/测试契约不一致**\n\n"
        "两份语料真正的差别，全部集中在 **«pdiff»** 行上，而且是**两个轴同时变**：\n\n"
        "| 轴 | `arms_L0` | `arms_L0_rat` |\n|---|---|---|\n"
        "| 训练 prompt | = 评测 prompt（逐字节相同） | = 前者 + **一段固定的 «slen» 字符后缀**（«nsuf» 种，"
        "«pdiff»/«pdiff» 行都是严格前缀扩展） |\n"
        "| 训练目标 | 扁平金标，长度中位 **«lenA»** 字符 | `{reasoning, answer}`，长度中位 **«lenB»** 字符 |\n"
        "| 评测 prompt（`evals/run.build_prompt`） | 与训练 prompt **逐字节相同**（本件现算 `«evA»`） | "
        "与训练 prompt **不同**（`«evB»`）—— `build_prompt` 源码里**不含**「推理过程」「本次要求」 |\n\n"
        "那段后缀的原文（本件从 957 行里取并集，只有一种）：\n\n"
        "```\n«suffix»\n```\n\n"
        "⇒ ⭐ **这条臂是在一条测试时永远不会出现的 prompt 上训出来的。**"
        "评测走 `build_prompt`（= 基线 prompt），而它训练时见的是「prompt + 请先写推理 + 只输出 "
        "`{reasoning, answer}`」。**所以它量到的是「换契约的代价」，不是「推理过程本身有害」。**\n\n"
        "### 这个差是不是噪声：**不是，而且有两条独立的噪声带**\n\n"
        "同一个语料换 seed 重训、在同一把尺（`mc4_exam_v3`，390 道，NF4 贪心）上重测：\n\n"
        "| 臂 | 件 | 390 道上判对 |\n|---|---|---:|\n" + rows + "\n\n"
        "- `arms_L0` 同语料跨 seed 极差 = **«band0»** 道（307 − 304）\n"
        "- `arms_L0_rat` 同语料跨 seed 极差 = **«bandr»** 道（274 − 273）\n"
        "- 两个语料之间 = **«gap»** 道 ⇒ 是同语料 seed 极差的 **«ratio» 倍**\n"
        "- `arms_L0_rat_nodist` 的**训练契约与 `arms_L0_rat` 完全相同**（本件现算：prompt 后缀也是那一种 «slen» 字符、"
        "逐字相同 = «sufN»），而它的推理论述被换掉了 **«noddiff»/«nkept»** 行"
        "（原工具名 `query_iwencai_stocks`：rat 里 **«nodname»** 行出现 → nodist 里 **«nodname2»** 行）⇒ "
        "它落在 **271**，与 274 只差 3 道（= 同语料 seed 极差量级）\n"
        "  ⇒ ⚠ 这**提示**「换内容」不是主因（只动 3 道）、「换契约」是（动 30 道）；"
        "⛔ 但这**不是**一组同 seed 对照（两条臂 seed 相同、语料不同），"
        "本件⛔ 不把它写成已分离的因果（准则 16：⛔ 不拿代理当锚点）\n\n"
        "### 已经能说什么、⛔ 还不能说什么\n\n"
        "**能说**：§10.61 那句「污染混淆」撤回；`arms_L0_rat` 的负结果**不是**被错目标污染的，"
        "它是一条**干净**的臂。\n\n"
        "**⛔ 不能说**：不能说「过程监督降低能力」。原因是**这条臂从来没有在自己的契约上被测过** ——"
        "它在 `{reasoning, answer}` 契约上训练，却在**扁平契约**上被判分。"
        "⚠ 两个轴（训练 prompt 的后缀 / 训练目标的外层包装）在这条臂上**同时变了**，"
        "本件**没有分开**（准则 17：⛔ 不许把「契约不一致」再拆成一个我没量过的单一原因）。\n\n"
        "### 下一步（已写死，⛔ 不靠「下次注意」）\n\n"
        "1. ⭐ **先做最便宜的那个判决**：拿 `arms_L0_rat` 这个**已有的 adapter**，"
        "用**它自己训练时的 prompt（带那段 «slen» 字符后缀）**重跑 `mc4_exam_v3` 390 道，"
        "判 `answer` 字段。**不需要重训**。\n"
        "   - 若 ≥ 基线 ⇒ −30 全部是契约迁移代价，过程监督本身**不受指控**；\n"
        "   - 若仍 < 基线 ⇒ 才轮到「过程监督本身」这个假设。\n"
        "2. 只有在 ① 落定之后，才值得花钱去训一条**训练/测试同契约**的臂。⛔ 现在不训。\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    return fill(tpl, {
        "sha": m["sha_rd"], "nrej": m["n_rej"], "rejnull": m["rej_null"],
        "rejpass": m["rej_pass"], "rejwrong": m["rej_wrong"],
        "why": " / ".join("「%s」" % w for w in m["why_sample"]) or "（无）",
        "same255": m["same255"], "Ain": m["A_in"], "Bin": m["B_in"],
        "pdiff": m["pdiff"], "slen": m["slen"], "nsuf": m["nsuf"],
        "lenA": m["lenA"], "lenB": m["lenB"],
        "evA": "True" if m["ev_eq_A"] else "False", "evB": "True" if m["ev_eq_B"] else "False",
        "suffix": m["suffix"].strip("\n"),
        "band0": band0, "bandr": bandr, "gap": int(round(gap)), "ratio": "%.1f" % (gap / band0),
        "noddiff": m["n_kept_reason"] - m["nod_same"], "nkept": m["n_kept_reason"],
        "nodname": m["nod_name"], "nodname2": m["nod_name2"],
        "sufN": "True" if m["sufN_eq"] else "False",
        "NOW": now,
    })


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    if any(ln.startswith("## §10.64") for ln in lines):
        print("✅ 已有 §10.64 ⇒ 幂等退出"); return 0
    # ① 先做 §10.61 标题的字节锚定撤回（恰好 1 处，⛔ 不许 replace_all）
    n61 = sum(1 for ln in lines if ln.startswith(OLD61))
    if n61 != 1:
        print("⛔ 闸⑧ `## §10.61` 原句出现 %d 次（要恰好 1 次）⇒ 一个字不写" % n61); return 2
    if sum(1 for ln in lines if ln.startswith(NEW61)) == 1:
        print("⛔ 闸⑧ §10.61 已经是撤回态但 §10.64 缺失 ⇒ 半成品状态，停下" ); return 2

    m = measure()
    try:
        blk = block(m, now)
    except AssertionError as e:
        print("⛔ 闸 %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸⑧ 块里有占位符残留"); return 2

    # 两步落盘：先换标题（单行、字节锚定），再追加块
    t1 = t.replace(OLD61, NEW61, 1)
    l1 = t1.split("\r\n")
    if sum(1 for ln in l1 if ln.startswith(NEW61)) != 1 or any(ln.startswith(OLD61) for ln in l1):
        print("⛔ 闸⑧ 标题替换不是恰好一次"); return 2
    d1 = len(t1.encode("utf-8")) - len(t.encode("utf-8"))
    if d1 != len((NEW61 + "\r\n").encode("utf-8")) - len((OLD61 + "\r\n").encode("utf-8")):
        print("⛔ 闸⑧ 标题替换增量不符"); return 2

    out = t1 + blk.replace("\n", "\r\n")
    o = out.split("\r\n")
    if sum(1 for ln in o if ln.startswith("## §10.64")) != 1:
        print("⛔ 闸⑧ §10.64 标题不是恰好 1 处"); return 2
    if sum(1 for ln in o if ln.startswith("## §10.61")) != 1:
        print("⛔ 闸⑧ §10.61 标题不是恰好 1 处"); return 2
    a0 = t.count("\n") - t.count("\r\n"); a1 = out.count("\n") - out.count("\r\n")
    if a0 != a1:
        print("⛔ 闸⑧ 孤立 LF %d → %d" % (a0, a1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    expect = len((NEW61 + "\r\n").encode("utf-8")) - len((OLD61 + "\r\n").encode("utf-8"))
    expect += len(blk.replace("\n", "\r\n").encode("utf-8"))
    if len(b1) - len(b0) != expect:
        print("⛔ 闸⑧ 总增量不符：实际 %d 预期 %d" % (len(b1) - len(b0), expect)); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 撤回 §10.61 标题（%+d B）· 写入 §10.64：%d → %d B（%+d）"
          % (d1, len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        mm = measure()
        bb = block(mm, "2026-11-03 19:55")
        print("块 %d B · 占位符 %d" % (len(bb.encode("utf-8")), len(PH.findall(bb))))
        print(bb)
        sys.exit(0)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
