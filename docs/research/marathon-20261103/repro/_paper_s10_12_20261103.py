# -*- coding: utf-8 -*-
"""论文骨架 §10.12–§10.13（续 §10.11 之后 · 纯追加 · 纯 LF · 四不变量 · 幂等）

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        logs/tmp/_mc4/_paper_s10_12_20261103.py [--dry]

## 本节写什么（⛔ 不删改任何已有节）

§10.12  行业格的**两块补丁**：两条长度负控（老师 +7 / 学生 +16）与「契约在两侧方向相反」（+270 / −29）。
        §10.10.1 已经给了十条臂的**分数**，但没给这两条负控的**净差与翻转**，也没把方向讲成一个数。
§10.13  `hard_ruler_v5`：同一把尺、同一批 240 个 id，老师 **28/240** vs **237/240** —— 差 209 道是
        **题面**，⛔ 不是能力；并给出「209 里至少 19 道是解码预算买的」这一层（两变量同动）。

## 判据（⛔ 看数之前写死）
1. 行业格：先断言真契约校准物 **死金标 = 11 · 活金标 = 685**，再断言十臂里六个数（406/413/676/649/665/636）；
   任一不过 ⇒ 不出版任何结论。
2. v5：三份产物必须**同一批 240 个 id**；`rule_block_len == 91`；91 字文本在 `_teacher_v3_rule.json`
   与 `_teacher_v2_sentence_only.json` 里**逐字相同**；三份件**都没有**保存题面的键。
3. 学生读 v5：只在**裸题面档**存在（224 题 ⊂ tc1095 且 `input`/`criteria` 逐字相同，本脚本断言 224/224）；
   口径由 **`alias_pair`** 定（⛔ 不是 `question`），再按 MANIFEST `caveat` 剔正控 ⇒ 五种口径全部断言：
   留出 (2,30,1,27,+26) · 正控 (1,14,0,14) · 不减正控 (3,44,1,41) · 松键 (10,145,23,124) · 全 16 簇 (16,224,25,202)。
4. ⛔ 不许把「209」写成「那句 91 字」：裸档 8192 vs 规则档 1024，题面与预算**同时变、方向相反**。

## 硬约束
⛔ 零 API、零 GPU、生产库只读（`mode=ro` + `uri=True`）、不改冻结件、⛔ 不改已写好的 §10.1–§10.11；
写入是**整文件原子替换**（tmp + `os.replace`），中断在任意一点留下的都是**原文件**。
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import os
import pathlib
import re
import sqlite3
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
SKEL = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
Z16 = M / "_z16_industry_gap_is_prompt_conditioned_20261103.py"
DRY = "--dry" in sys.argv


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


z16 = _load(Z16, "z16_industry_20261103")


# ─────────────────────────────────────────────────────────────── §10.12
def industry_controls():
    """十臂的**净差与翻转**（z16 的 flip 口径）；断言不过就不出版。"""
    L1 = z16.l1()
    TB = [json.loads(l) for l in (z16.H / "tasks.jsonl")
          .read_text(encoding="utf-8").splitlines() if l.strip()]
    cell = [t for t in TB if (t.get("criteria") or {}).get("tool") == "get_industry_stocks"]
    ACC = {t["id"]: z16.accepted(t.get("criteria") or {}, L1) for t in cell}
    DEAD = [i for i in ACC if not ACC[i]]
    LIVE = [i for i in ACC if ACC[i]]
    assert len(DEAD) == 11, "⛔ 死金标 %d ≠ 11 ⇒ 真契约定义错了" % len(DEAD)
    assert len(LIVE) == 685, "⛔ 活金标 %d ≠ 685" % len(LIVE)

    A = {}
    for tag, _desc, rel in z16.TEACHER + z16.STUDENT:
        A[tag] = z16.rows(M / rel)
        assert len(A[tag]) == 696, "⛔ %s 行数 %d ≠ 696" % (rel, len(A[tag]))
    m = {k: {i: z16.ok(v[i]) for i in LIVE} for k, v in A.items()}
    score = {k: sum(m[k].values()) for k in m}

    want = {"A′": 406, "E": 414, "D": 462, "F′": 484, "G′": 417, "I": 413, "H": 676,
            "S0": 649, "P": 636, "Q": 665}
    for k, v in want.items():
        assert score[k] == v, "⛔ %s = %d ≠ %d" % (k, score[k], v)

    pairs = [("老师", "A′", "I"), ("老师", "A′", "H"),
             ("学生", "S0", "Q"), ("学生", "Q", "P"), ("学生", "S0", "P")]
    F = {(a, b): z16.flip(m[a], m[b], LIVE) for _s, a, b in pairs}
    # (对照独对, 处理独对, 净差, 翻转)
    expect = {("A′", "I"): (24, 31, 7, 55), ("A′", "H"): (1, 271, 270, 272),
              ("S0", "Q"): (0, 16, 16, 16), ("Q", "P"): (29, 0, -29, 29),
              ("S0", "P"): (17, 4, -13, 21)}
    for k, v in expect.items():
        assert F[k] == v, "⛔ flip%s = %r ≠ %r" % (k, F[k], v)
    return {"n_live": len(LIVE), "n_dead": len(DEAD), "score": score, "F": F}


# ─────────────────────────────────────────────────────────────── §10.13
def _ok(r):
    return r.get("ok") is True or r.get("ok") == 1


def _ok3(r):
    return r.get("ok3") is True or r.get("ok3") == 1


def _tasks(d):
    return {json.loads(l)["id"]: json.loads(l)
            for l in (d / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}


def v5_case():
    V5 = M / "hard_ruler_v5"
    bare = json.loads((V5 / "deepseek-flash_teacher.json").read_text(encoding="utf-8"))
    r256 = json.loads((M / "_teacher_live_20261023_v5.json").read_text(encoding="utf-8"))
    r1024 = json.loads((M / "_teacher_live_20261023_v5_b1024.json").read_text(encoding="utf-8"))

    br = {r["id"]: r for r in bare["recs"]}
    a = {r["id"]: r for r in r256["rows"]}
    b = {r["id"]: r for r in r1024["rows"]}
    assert len(br) == len(a) == len(b) == 240, "⛔ 不是三份 240"
    assert set(br) == set(a) == set(b), "⛔ 三份产物的 id 集合不同 ⇒ ⛔ 不能算同题对照"

    n_bare = sum(1 for r in br.values() if _ok(r))
    n_256 = sum(1 for r in a.values() if _ok3(r))
    n_1024 = sum(1 for r in b.values() if _ok3(r))
    assert (n_bare, n_256, n_1024) == (28, 218, 237), \
        "⛔ 三档 = %r ≠ (28, 218, 237)" % ((n_bare, n_256, n_1024),)

    # ⚠ 字段名陷阱：规则件**没有** `ok`（只有 ok3/ok4）⇒ 按 ok 读会得到 0/240。
    n_by_ok_field = sum(1 for r in a.values() if _ok(r)) + sum(1 for r in b.values() if _ok(r))
    assert n_by_ok_field == 0, "⛔ 用 ok 字段读规则件得到了 %d（预期 0，说明编码假设变了）" % n_by_ok_field

    assert r256["rule_block_len"] == r1024["rule_block_len"] == 91
    rb1 = json.loads((M / "_teacher_v3_rule.json").read_text(encoding="utf-8"))["rule_block"]
    rb2 = json.loads((M / "_teacher_v2_sentence_only.json").read_text(encoding="utf-8"))["rule_block"]
    assert len(rb1) == 91 and rb1 == rb2, "⛔ 91 字规则块不逐字相同"
    assert "\n" in rb1, "⛔ 规则块没有前导/尾随换行 ⇒ 与生成器 :96 的 `build_prompt + RULE` 不一致"

    # ⛔ 三份产物都不 pin 题面
    promptish = ("prompt", "input", "messages", "system", "rule_block")
    for lab, recs in (("bare", br), ("r256", a), ("r1024", b)):
        hit = [k for r in recs.values() for k in r if any(p in k.lower() for p in promptish)]
        assert not hit, "⛔ %s 里有题面键 %r ⇒ 前面「不 pin 题面」的说法要改" % (lab, sorted(set(hit)))

    keys = {"bare": sorted(next(iter(br.values()))),
            "rule": sorted(next(iter(a.values())))}

    # 裸档失败形状（240 条全量）
    why = {"工具错": 0, "参数不可执行": 0, "其他": 0}
    for r in br.values():
        if _ok(r):
            continue
        w = str(r.get("why") or "")
        if w.startswith("工具错"):
            why["工具错"] += 1
        elif "不可执行" in w:
            why["参数不可执行"] += 1
        else:
            why["其他"] += 1
    assert why == {"工具错": 146, "参数不可执行": 66, "其他": 0}, "⛔ 裸档失败形状 %r" % why

    # b1024 剩下的 3 道：同一个簇、同一个工具误选；3 票互翻的题 16 条
    bad = [i for i in b if not _ok3(b[i])]
    assert len(bad) == 3, "⛔ 残差 %d ≠ 3" % len(bad)
    votes = r1024["vote_rows"]
    order = [r["id"] for r in r1024["rows"]]
    tools = {}
    for i in bad:
        j = order.index(i)
        tools[i] = [json.loads(v[j]["content"]).get("tool") if v[j].get("content") else None
                    for v in votes]
    assert all("query_iwencai_stocks" in t for t in tools.values()), "⛔ 残差不是选错工具"
    mixed = sum(1 for r in b.values() if len(set(map(bool, r["votes_ok3"]))) > 1)
    assert mixed == 16, "⛔ 3 票互翻 %d ≠ 16" % mixed

    T5 = _tasks(V5)
    cl = ["%s<-%s" % ((T5[i].get("slots") or {}).get("sw"),
                      (T5[i].get("slots") or {}).get("industry")) for i in bad]
    assert len(set(cl)) == 1, "⛔ 残差不在同一个簇：%r" % cl

    return {"n": 240, "bare": n_bare, "r256": n_256, "r1024": n_1024,
            "keys": keys, "rule_text": rb1, "why": why, "bad": bad,
            "bad_tools": tools, "mixed": mixed, "bad_cluster": cl[0], "T5": T5}


def student_on_v5(v5):
    """只在**裸题面档**存在的学生读数（⛔ 带规则档没有学生件）。

    ⚠ 口径由 `alias_pair` 定，⛔ 不是 `question`：前者判「(口语名, 正式行业) 这对被教过没有」，
    后者判「题面逐字出现过没有」。`_ruler_leak_census.py` 自己写着 MANIFEST 没有 `holdout_key`，
    「学会规则 vs 背了这对词」的单位是 `alias_pair`（同 `work-style-identifier-name-is-not-its-scope`）。
    """
    z17 = _load(M / "_z17_student_on_v5_holdout_20261103.py", "z17_v5_holdout_20261103")
    L1 = z17.l1()
    V5 = z17.V5
    T5 = v5["T5"]
    TCt = _tasks(z17.TC)
    inter = sorted(set(T5) & set(TCt))
    same_txt = sum(1 for i in inter if str(T5[i].get("input")) == str(TCt[i].get("input")))
    same_crit = sum(1 for i in inter
                    if json.dumps(T5[i].get("criteria"), sort_keys=True, ensure_ascii=False)
                    == json.dumps(TCt[i].get("criteria"), sort_keys=True, ensure_ascii=False))
    assert same_txt == same_crit == len(inter) == 224, \
        "⛔ 交集题面/criteria 不逐字相同：%d/%d/%d" % (same_txt, same_crit, len(inter))

    ACC = {i: z17.accepted(T5[i].get("criteria") or {}, L1) for i in T5}
    assert all(ACC.values()), "⛔ v5 上有死金标"
    usable = [i for i in inter if ACC[i]]
    assert len(usable) == 224

    tea = {r["id"]: r for r in json.loads(
        (V5 / "deepseek-flash_teacher.json").read_text(encoding="utf-8"))["recs"]}
    stu = {r["id"]: r for r in json.loads(z17.STU.read_text(encoding="utf-8"))["detailed"]["R_nf4"]}
    assert len(stu) == 1095, "⛔ 学生件不是 1095"

    cl_of = {i: "%s<-%s" % ((T5[i].get("slots") or {}).get("sw"),
                            (T5[i].get("slots") or {}).get("industry")) for i in usable}
    man = json.loads((V5 / "MANIFEST.json").read_text(encoding="utf-8"))
    assert set(cl_of.values()) <= {"%s<-%s" % (a, b) for a, b, _ in man["clusters"]}, "⛔ 簇名对不上 MANIFEST"
    pos = {"%s<-%s" % (a, b) for a, b, k in man["clusters"] if k != "v5-holdout"}
    assert pos == {"食品饮料<-白酒"}, "⛔ 正控集合变了：%r" % sorted(pos)

    cp = z17.census("alias_pair")      # ⚠ 每次都现跑（z17 的 census 会重跑 _ruler_leak_census.py）
    cq = z17.census("question")
    assert len(cp["clean"]) == 3 and len(cq["clean"]) == 11, "⛔ 干净簇数变了（%d / %d）" % (
        len(cp["clean"]), len(cq["clean"]))
    prim_cl = [c for c in cp["clean"] if c not in pos]
    sec_cl = [c for c in cq["clean"] if c not in pos]
    assert len(prim_cl) == 2, "⛔ 剔正控后剩 %d 簇 ≠ 2" % len(prim_cl)

    def blk(clean):
        ids = [i for i in usable if cl_of[i] in clean]
        t = sum(1 for i in ids if _ok(tea[i]))
        s = sum(1 for i in ids if _ok(stu[i]))
        return len(clean), len(ids), t, s, s - t

    prim = blk(prim_cl)
    pctl = blk(sorted(pos))
    prim3 = blk(cp["clean"])
    sec = blk(sec_cl)
    allb = blk(list(cp["per_cluster"]))
    assert prim == (2, 30, 1, 27, 26), "⛔ 留出 %r ≠ (2,30,1,27,26)" % (prim,)
    assert pctl == (1, 14, 0, 14, 14), "⛔ 正控 %r ≠ (1,14,0,14,14)" % (pctl,)
    assert prim3 == (3, 44, 1, 41, 40), "⛔ 不减正控 %r ≠ (3,44,1,41,40)" % (prim3,)
    assert sec == (10, 145, 23, 124, 101), "⛔ 松键 %r ≠ (10,145,23,124,101)" % (sec,)
    assert allb == (16, 224, 25, 202, 177), "⛔ 全 16 簇 %r ≠ (16,224,25,202,177)" % (allb,)

    yao = [i for i in usable if cl_of[i] == "基础化工<-农药"]
    assert len(yao) == 15
    yao_t = sum(1 for i in yao if _ok(tea[i]))
    yao_s = sum(1 for i in yao if _ok(stu[i]))

    why = {"工具错": 0, "参数不可执行": 0, "其他": 0}
    for i in usable:
        if _ok(tea[i]):
            continue
        w = str(tea[i].get("why") or "")
        if w.startswith("工具错"):
            why["工具错"] += 1
        elif "不可执行" in w:
            why["参数不可执行"] += 1
        else:
            why["其他"] += 1
    assert why == {"工具错": 137, "参数不可执行": 62, "其他": 0}, "⛔ 老师失败形状 %r" % why
    return {"inter": len(inter), "prim": prim, "pctl": pctl, "prim3": prim3,
            "sec": sec, "all": allb, "why": why, "yao_t": yao_t, "yao_s": yao_s,
            "prim_cl": prim_cl}


# ─────────────────────────────────────────────────────────────── 渲染
def sgn(n):
    """表格里的符号用 U+2212（−），免得同一个数在表里是 ASCII、在正文里是全角。"""
    return ("+" if n > 0 else ("−" if n < 0 else "±")) + str(abs(n))


def render(ic, v5, st, ts):
    L = []
    L.append("### 10.12 行业格的两块补丁（续 §10.10.1）：长度负控 **+7 / +16** · 契约在两侧**方向相反**（**+270 / −29**）")
    L.append("")
    L.append("> 本节由 `logs/tmp/_mc4/_paper_s10_12_20261103.py` 现算（准则 32）：跑数前先断言真契约校准物 "
             "**死金标 = %d · 活金标 = %d**，再断言十臂里六个数（406 / 413 / 676 / 649 / 665 / 636）。"
             % (ic["n_dead"], ic["n_live"]))
    L.append("> ⛔ 不改 §10.10 / §10.10.1 / §10.11 任何字 —— 本节只补它们**没有的两条负控**与**方向**的量化。")
    L.append("> 「行业格学生落后 27 道」**已作废**（订正在 §10.10.1）；⛔ 本节不复活它。")
    L.append("")
    L.append("**（a）两条长度负控 —— 它们才是「方向不是长度造成的」的证据。**")
    L.append("")
    L.append("| 侧 | 对照 → 处理 | 这一步**只**改了什么 | 对照独对 | 处理独对 | 净差 | 翻转 |")
    L.append("|---|---|---|---:|---:|---:|---:|")
    rows = [("老师", "A′", "I", "只在题面里加一段**等长**无义占位"),
            ("老师", "A′", "H", "把那段占位换成**语义契约**（+159 字）"),
            ("学生", "S0", "Q", "只在题面里加一段**等长**无义占位"),
            ("学生", "Q", "P", "把那段占位换成**语义契约**（201 字）"),
            ("学生", "S0", "P", "原样 → 语义契约（对照不是本侧负控，仅参考）")]
    for side, a, b, desc in rows:
        ao, bo, net, fl = ic["F"][(a, b)]
        L.append("| %s | `%s` → `%s` | %s | %d | %d | **%s** | %d |"
                 % (side, a, b, desc, ao, bo, sgn(net), fl))
    L.append("")
    L.append("⇒ 同一句「把口语名换成申万一级」：老师 **+270**、学生 **−29** ⇒ **方向相反**，"
             "而两侧的长度负控只有 **+7**（老师）与 **+16**（学生）。")
    L.append("⚠ 两者量级**不一样**，⛔ 别用同一句话说：老师那边契约是负控的 **%.1f 倍**（270 / 7），"
             "学生那边只有 **%.1f 倍**（29 / 16）。⇒ 「学生的 −29 不是长度造成的」这句话靠的**不是倍数，是符号**："
             "长度在两侧都是**正**的（+7 / +16），契约在学生侧是**负**的（−29）；"
             "倍数只够支撑老师那一侧。" % (270 / 7, 29 / 16))
    L.append("⚠ 但**幅度**里有一块是长度：学生**最好的一臂是 `Q`（一段无义等长占位，665）**，比原样 `S0`（649）还高 16 "
             "⇒ 「学生题面一改就掉」⛔ 不能整块记在契约**内容**上（同族 `work-style-length-is-a-variable-with-65pct-share`）。")
    L.append("")
    L.append("**（b）三种说法，⛔ 一种都不许混用。**")
    L.append("")
    L.append("| 说法 | 老师 | 学生 | 学生 − 老师 | 能不能进正文 |")
    L.append("|---|---:|---:|---:|---|")
    L.append("| **同题面**（都原样） | `A′` 406 | `S0` 649 | **+243** | ✅ 唯一合法的「谁赢」 |")
    L.append("| **各自最好题面**（⚠ 跨题面） | `H` 676 | `Q` 665 | **−11** | ⚠ 仅作描述 |")
    L.append("| 「落后 27 道」（§10.10 原句） | `H` 676 | `S0` 649 | **−27** | ⛔ **已作废**（两个题面） |")
    L.append("")
    L.append("⚠ 第三行的 27 = `H` 的答对数 − `S0` 的答对数，**分母同为 %d** —— 两项都是「分子」，"
             "差的是题面，⛔ 不是能力（同 `work-style-surpass-claim-must-be-same-prompt`）。" % ic["n_live"])
    L.append("")
    L.append("### 10.13 `hard_ruler_v5`：同一把尺、同一批 240 个 id，老师 **28/240** vs **237/240** —— 差 209 道是**题面**，⛔ 不是能力")
    L.append("")
    L.append("> 本节由同一脚本现算：三份产物**同一批 240 个 id**（本脚本断言）、`rule_block_len == 91`（断言）、"
             "91 字文本在 `_teacher_v3_rule.json` 与 `_teacher_v2_sentence_only.json` 里**逐字相同**（断言）。")
    L.append("")
    L.append("**（a）三份产物，判据一字未改、`exec_check` 仍在。**")
    L.append("")
    L.append("| 产物 | 题面 | 解码预算 | 票 | 老师 | 率 |")
    L.append("|---|---|---:|---:|---:|---:|")
    L.append("| `hard_ruler_v5/deepseek-flash_teacher.json` | 原题（**裸**） | 8192 | 3 | **%d/240** | %.1f%% |"
             % (v5["bare"], 100.0 * v5["bare"] / 240))
    L.append("| `_teacher_live_20261023_v5.json` | **+RULE_BLOCK（91 字）** | 256 | 3 | **%d/240** | %.1f%% |"
             % (v5["r256"], 100.0 * v5["r256"] / 240))
    L.append("| `_teacher_live_20261023_v5_b1024.json` | **+RULE_BLOCK（91 字）** | 1024 | 3 | **%d/240** | %.2f%% |"
             % (v5["r1024"], 100.0 * v5["r1024"] / 240))
    L.append("")
    L.append("规则块 91 字逐字（⛔ 不手打：从 `_teacher_v3_rule.json[\"rule_block\"]` 读，断言与另一份相同）：")
    L.append("")
    L.append("```")
    L.append(v5["rule_text"].strip("\n"))
    L.append("```")
    L.append("")
    L.append("**（b）⚠ 209 不是「那句 91 字」的全部：两个变量同时动了，方向相反。**")
    L.append("")
    L.append("| 这一步 | 题面 | 预算 | 读数 | 净差 |")
    L.append("|---|---|---|---:|---:|")
    L.append("| 裸 → 规则 @1024（**主对照**） | +91 字 | 8192 → **1024（调小）** | %d → %d | **+%d** |"
             % (v5["bare"], v5["r1024"], v5["r1024"] - v5["bare"]))
    L.append("| 规则档内：256 → 1024（**只动预算**） | 不变 | 256 → 1024 | %d → %d | **+%d** |"
             % (v5["r256"], v5["r1024"], v5["r1024"] - v5["r256"]))
    L.append("| 裸 → 规则 @256 | +91 字 | 8192 → **256（调小）** | %d → %d | **+%d** |"
             % (v5["bare"], v5["r256"], v5["r256"] - v5["bare"]))
    L.append("")
    L.append("⇒ 预算在这条轴上是**正效应**（规则档内 256→1024 = **+%d 道**）；而主对照里预算被**调小**"
             "（8192→1024）读数还是 **+%d** ⇒ 两个变量**方向相反**，题面是主因，其效应 **≥ %d 道**"
             "（⚠ 前提：预算-成绩曲线在 1024→8192 上不反向 —— 那一段**没测**）。"
             % (v5["r1024"] - v5["r256"], v5["r1024"] - v5["bare"], v5["r1024"] - v5["bare"]))
    L.append("⛔ 但**「209 = 那句 91 字」仍然不成立**：%d 是**净**值，题面的真实效应可能是 209 **加**"
             "「被调小的预算吃掉的那一块」，⛔ 不等于 209。" % (v5["r1024"] - v5["bare"]))
    L.append("⚠ 「无规则 @%d」那一格**不存在**（⛔ 零 API 不补跑）⇒ 严格的析因做不到；本节只报三条**实测**读数，"
             "并把「差值 209 = 那句 91 字」这一读法降级为「**题面是主因，且净效应 ≥ 209**」。" % 1024)
    L.append("⚠ 本仓 10-23 的 `docs/audit-20261023/ruler-difficulty-overshoot-20261023.md §9.6` 已给过同一分解"
             "（题面 +79 点 / 预算 +9 点）；本节按同一口径**复算**得 +%d 道 / +%d 道（都是 240 分母，同一件事）。"
             % (v5["r256"] - v5["bare"], v5["r1024"] - v5["r256"]))
    L.append("")
    L.append("**（c）⛔ 三份产物都不 pin 题面 —— 这就是「同一把尺两个真相」的成因。**")
    L.append("")
    L.append("| 产物 | 逐条字段（现读） |")
    L.append("|---|---|")
    L.append("| 裸档 | %s |" % "、".join("`%s`" % k for k in v5["keys"]["bare"]))
    L.append("| 规则档 | %s |" % "、".join("`%s`" % k for k in v5["keys"]["rule"]))
    L.append("")
    L.append("两份件**都没有**保存题面（`prompt` / `input` / `messages` / `system` 一个都没有，本脚本逐条断言）；"
             "规则件只在 **meta** 里留了 `rule_block_len: 91`。⇒ 只看产物**无法知道它吃的是哪一段题面**；"
             "能对上的唯一通路是生成器 `_teacher_live_rerun_20261023.py:96`（`run.build_prompt(t) + RULE`，"
             "规则**追加在末尾**）与那 91 字原文。")
    L.append("")
    L.append("⚠ 同一件事的第三个坑：**三份件的 `ok` 字段名不同** —— 裸档是 `ok`，两份规则件只有 `ok3`/`ok4`。"
             "按 `ok` 读，规则件会变成 **0/240**（本脚本实测断言 = 0）⇒ 这是同族的第三个编码形态"
             "（前两个：`True` / `1`；同 `work-style-ok-field-has-two-encodings`）。")
    L.append("")
    L.append("**（d）论文含义：v5 不能作超越面（两条，都指向同一结论）。**")
    L.append("")
    L.append("1. **带规则档老师 %d/240 = %.2f%%** ⇒ 按 §10.9 的口径，这一面 **U 的上限 = %d 道** "
             "⇒ ⛔ 不能作超越面（同 `work-style-candidate-face-needs-three-gates`）。"
             % (v5["r1024"], 100.0 * v5["r1024"] / 240, 240 - v5["r1024"]))
    L.append("2. **裸题面档才有余量（%d/240），但那一档老师的失败不是知识缺口**：240 条上的失败形状 = "
             "**工具错 %d + 参数不可执行 %d**（本脚本现数，合计 %d）。"
             % (v5["bare"], v5["why"]["工具错"], v5["why"]["参数不可执行"],
                v5["why"]["工具错"] + v5["why"]["参数不可执行"]))
    L.append("   ⇒ 加一句题面之后，剩下的 %d 道（`%s`）**全部落在同一个簇 `%s`**、全部误选 `query_iwencai_stocks`；"
             % (len(v5["bad"]), "`/`".join(v5["bad"]), v5["bad_cluster"]))
    L.append("   而该件 3 票互相翻转的题有 **%d 条** ⇒ %d/240 落在**采样噪声量级**内，⛔ 别读成「老师还剩 3 个知识缺口」。"
             % (v5["mixed"], len(v5["bad"])))
    L.append("")
    L.append("**（e）学生在同一把尺上的位置：只有裸题面档有读数（⚠ 不是超越证据）。**")
    L.append("")
    L.append("v5 的 240 题里 **%d 题 ⊂ `tc1095`**，`input` **与** `criteria` **逐字相同 %d/%d**（本脚本断言）"
             "⇒ 学生在 tc1095 上那次 greedy 运行，就是这 %d 题在同一段题面下的答案。"
             % (st["inter"], st["inter"], st["inter"], st["inter"]))
    L.append("老师 = **裸题面** · 8192 · 3 票；学生 = 单次 greedy · `max_new` 4096。"
             "⚠ 预算与票数都对老师有利 ⇒ 学生若赢是**保守下界**。")
    L.append("")
    L.append("**（e.1）五种口径，⛔ 不许混、也不许相减。**")
    L.append("")
    L.append("| 口径 | 簇 | 题 | 老师 | 学生 | 净差 |")
    L.append("|---|---:|---:|---:|---:|---:|")
    pr, pc, p3, se, al = st["prim"], st["pctl"], st["prim3"], st["sec"], st["all"]
    L.append("| ⭐ **留出**（`alias_pair` 干净 ∩ 剔正控） | %d | %d | %d | %d | **%s** |"
             % (pr[0], pr[1], pr[2], pr[3], sgn(pr[4])))
    L.append("| 🧪 正控 `食品饮料<-白酒`（MANIFEST `caveat`：⛔ 不计成绩） | %d | %d | %d | %d | %s |"
             % (pc[0], pc[1], pc[2], pc[3], sgn(pc[4])))
    L.append("| ⚠ 不减正控（**错口径**：把仪器对照算进成绩） | %d | %d | %d | %d | %s |"
             % (p3[0], p3[1], p3[2], p3[3], sgn(p3[4])))
    L.append("| ⚠ 换松键 `question` | %d | %d | %d | %d | %s |"
             % (se[0], se[1], se[2], se[3], sgn(se[4])))
    L.append("| 全 16 簇（含 13 个**被教过**的别名对） | %d | %d | %d | %d | %s |"
             % (al[0], al[1], al[2], al[3], sgn(al[4])))
    L.append("")
    L.append("⚠ **口径由 `alias_pair` 定，⛔ 不是 `question`**：前者判「(口语名, 正式行业) 这对**被教过没有**」，"
             "后者判「题面逐字出现过没有」。`_ruler_leak_census.py` 自己写着 MANIFEST 没有 `holdout_key` ——"
             "「学会规则 vs 背了这对词」的单位是前者；换成 `question` 会把 **%d 簇 %d 题**当成留出。"
             % (se[0], se[1]))
    L.append("⚠ **再减一次正控**：MANIFEST 的 `caveat` 逐字写「正控簇（白酒→食品饮料）在 v3 训练语料里出现过 "
             "⇒ 它只能当仪器对照，⛔ 不能计入留出成绩」。⇒ 16 → 3（`alias_pair`）→ **2**（剔正控）。"
             "**只做第一步就把仪器对照算进成绩，虚高 %d 道**，而且没有任何下游会变红。" % (p3[4] - pr[4]))
    L.append("⚠ 本节 07:49 的第一版按 `question`（题面逐字）口径报过一版读数 —— 那个键**不是**「学会规则」的单位，已整段作废。")
    L.append("")
    L.append("**（e.2）三条可以进论文的。**")
    L.append("")
    L.append("1. ⭐ **正控簇本身是一个正结果**：学生 **%d/%d** vs 老师裸题面 **%d/%d** ⇒ 这把尺**答得出来**；"
             "别处出现的 0 分 ⛔ 不是「尺子不可满足」。它比留出的数字更耐反驳（设计时就写好的对照）。"
             % (pc[3], pc[1], pc[2], pc[1]))
    L.append("2. ⛔ **`基础化工<-农药` 被 `alias_pair` 判「教过」，却是学生 %d/15、老师 %d/15** ⇒ 「教过 ⇒ 会」不成立，"
             "这是**教了没学会**（同族 `work-style-residual-direction-before-dose`）。" % (st["yao_s"], st["yao_t"]))
    L.append("3. 老师在这 %d 题上的失败形状：**工具错 %d / 参数不可执行 %d / 对 %d** ⇒ 裸题面档量的是"
             "「**没人提醒时，还选不选那个工具**」，⛔ 不是「谁更懂行业分类」。"
             % (al[1], st["why"]["工具错"], st["why"]["参数不可执行"], al[2]))
    L.append("")
    L.append("（同一组读数另有一份独立产出：`docs/research/marathon-20261103/FINDING-STUDENT-ON-V5-HOLDOUT-20261103.md`；"
             "本脚本从原始件复算，五个口径逐行对上。）")
    L.append("")
    L.append("**（e.3）限制。** 这是**查表**不是推理；有效样本单位只有 **%d 簇**（%d 题）⇒ ⛔ 任何「显著 / 证明 / 超越老师」"
             "的措辞都不成立，只能写「**在这 %d 簇上，学生的位置是 …**」。"
             % (pr[0], pr[1], pr[0]))
    L.append("⛔ 带规则档**没有任何学生读数**（学生 +91 字只在 `hard_ruler_v3` 上跑过，`_eval_student_v3_rule.py`）"
             "⇒ 在老师饱和的 237/240 那一档，两边的比较**不存在**；⛔ 不许拿留出的 **%s** 去说「带规则也赢」。"
             % sgn(pr[4]))
    L.append("")
    L.append("---")
    L.append("")
    L.append("> 本块由 `logs/tmp/_mc4/_paper_s10_12_20261103.py` 追加（纯 LF · 四不变量 · 幂等）· measured_at %MEASURED%")
    return "\n".join(L) + "\n"


def main() -> int:
    ic = industry_controls()
    v5 = v5_case()
    st = student_on_v5(v5)
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    block = render(ic, v5, st, ts).replace(ts, "%MEASURED%")

    pre_b = SKEL.read_bytes()
    pre_t = pre_b.decode("utf-8")
    MARK = "### 10.12 "
    norm = lambda s: re.sub(r"measured_at \d{4}-\d\d-\d\d \d\d:\d\d", "measured_at %MEASURED%", s)
    if MARK in pre_t:
        i = pre_t.find(MARK)
        if norm(pre_t[i:]) != norm(block):
            raise SystemExit("⛔ 已有 §10.12 且内容不同 ⇒ 停手（⛔ 不覆盖别人的节）")
        mode, changed, new_t, add_b = "already", False, pre_t, b""
    else:
        mode, changed = "append", True
        add_b = ("\n" + block.replace("%MEASURED%", ts)).encode("utf-8")
        new_t = pre_t + add_b.decode("utf-8")

    post_b = new_t.encode("utf-8")
    if changed and not DRY:
        tmp = SKEL.parent / (SKEL.name + ".tmp")
        tmp.write_bytes(post_b)
        os.replace(tmp, SKEL)

    b = post_b if (changed and DRY) else SKEL.read_bytes()
    t = b.decode("utf-8")
    if DRY:
        print("[dry] ⛔ 未写盘（下面的不变量是对**将要写入的内容**算的）")
    heads = ["### 10.9 ", "### 10.10 ", "#### 10.10.1 ", "### 10.11 ", "### 10.12 ", "### 10.13 "]
    pos = [t.find(h) for h in heads]
    inv = {
        "pure_LF": b.count(b"\n") - b.count(b"\r\n") == b.count(b"\n"),
        "prefix": (not changed) or b.startswith(pre_b),
        "delta": (not changed) or (len(b) - len(pre_b) == len(add_b)),
        "sections": all(t.count(h) == 1 for h in heads) and pos == sorted(pos) and all(p >= 0 for p in pos),
        "closes": (ic["n_live"] + ic["n_dead"]) == 696 and (v5["bare"], v5["r256"], v5["r1024"]) == (28, 218, 237),
    }
    print("mode=%s changed=%s inv=%s %d → %d B" % (mode, changed, inv, len(pre_b), len(b)))
    if not all(inv.values()):
        raise SystemExit("⛔ 不变量未全绿")

    # 每节字节数
    i12 = t.find("### 10.12 ")
    i13 = t.find("### 10.13 ")
    print("§10.12 = %d B · §10.13 = %d B · 块合计 = %d B"
          % (len(t[i12:i13].encode("utf-8")), len(t[i13:].encode("utf-8")), len(block.encode("utf-8"))))
    print("v5: bare=%d r256=%d r1024=%d | 留出 %r · 正控 %r | 残差 %r"
          % (v5["bare"], v5["r256"], v5["r1024"], st["prim"], st["pctl"], v5["bad"]))
    print("measured_at =", ts)
    if DRY:
        print(block[:1200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
