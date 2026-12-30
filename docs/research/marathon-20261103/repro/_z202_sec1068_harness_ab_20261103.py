# -*- coding: utf-8 -*-
"""Z202 · 写 §10.68：同 harness 复跑 `exam_v6` ⇒ `[契约补充]` 在老师侧 = **+1 道 / 144**，不是 +8。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z202_sec1068_harness_ab_20261103.py [--dry]

## 为什么要写（一条：我自己 20 分钟前的读数是**跨 harness** 比出来的）
20:4x 我用「`v11probe/teacher.json`（exam_v6） vs `v7_teacher_deepseek-flash.json`（exam_v7）」
算出 has_tool **36/44 → 44/44 = +8 道（+18.2 pp，b=8 c=0，McNemar p=0.0078）**，
差一点把它写成「条款有效」。

逐件核 `meta` 才发现：**两份不是同一版 harness 跑的** ——
- `v11probe/teacher.json`（2026-10-31 02:08）：**meta 只有 10 个键，没有 `harness_sha256` / `runner_sha256` / `votes`**
- `v7_teacher_deepseek-flash.json`（2026-11-02 04:17）：25 个键，harness `a72c32cf…`

⇒ 本节现跑第三份：**用当前 harness 重跑 `exam_v6`**（2026-11-03 20:49，harness/runner 与 v7 件**相同**），
`exam_v6` 与 `exam_v7` 只差那 56 条后缀条款 ⇒ 这才是配对 A/B。

## 测到什么
1. **同 harness**：has_tool **43→44 = +1 道（+2.3 pp）· b=1 c=0 · p=1.0**
   ⇒ 跨 harness 那 +8 里 **7 道是换 harness 换来的**。⚠ 且旧件连 hash 都没有 ⇒ 它与任何新件**不可比**。
2. **`no_tool` 12 道（不是 0 道）** 也在条款面上：同 harness 配对 **12→12，b=0 c=0，翻面 0**。
   ⇒ §10.67 §2 的「修一条契约，污染另一面」**在出厂面上不成立**。
   位置差异是硬事实：出厂件 56/56 把 62 字**追加在** `[契约] …不要调用任何工具。` **之后**（后缀），
   §10.67 的探针把它**放在最前面**（前缀）。**两个位置不是同一个干预。**
3. 顺手量到**同一批逐字节相同的题**的 run 间不稳：同 harness **0/88**，跨 harness **2/88 = 2.27%**。

## ⛔ 本件不许做的事
- ⛔ 不改 §10.67 的预注册判据/分母；⛔ 不动任何冻结件；⛔ 不因此改语料或条款。
- ⛔ 学生侧**没有**配对 A/B（只有 exam_v7 一次生成）⇒ ⛔ 不许把「12/12」写成「学生也没被污染」的证明。
- ⛔ 不许把「+1 道」写成「条款无效」：这一面老师已近饱和（144 道里只错 1 道），**天花板效应**未排除。

## 闸
① 幂等（已有 §10.68 ⇒ 退出） ② 文末锚点逐字相符
③ 三份件的 harness/runner hash 必须**当场从文件读**：v6新 == v7 且都非空；v6旧必须为空
④ 条款面必须恰好 56 道 = 44 has_tool + 12 no_tool；且 **56/56 是后缀**、前缀 0 道
⑤ 56 道必须满足 `v7.input == v6.input + "\\n" + 条款`（逐字节）
⑥ 88 道非条款题的 `input` 必须 v6/v7 **逐字节相同**
⑦ 写后：占位符 0 · 标题恰好 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import collections
import datetime
import json
import math
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
M = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
T6 = REPO / "evals" / "frozen" / "mc4_exam_v6" / "tasks.jsonl"
T7 = REPO / "evals" / "frozen" / "mc4_exam_v7" / "tasks.jsonl"
META7 = REPO / "evals" / "frozen" / "mc4_exam_v7" / "META.json"
OLD = REPO / "logs" / "tmp" / "v11probe" / "teacher.json"
NEW = M / "v6_teacher_rerun_20261103.json"
V7 = M / "v7_teacher_deepseek-flash.json"

HEAD = ("## §10.68 【订正我自己 20 分钟前的读数】同 harness 复跑 `exam_v6` ⇒ "
        "`[契约补充]` 在老师侧 = **+1 道 / 144**，不是 +8；`no_tool` 12 道**零翻面**")
LAST = "**实测时刻**：2026-11-03 20:42。"
TOK = re.compile(r"«([A-Za-z0-9_]+)»")
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")


def fill(tpl: str, kw: dict) -> str:
    seen = set()

    def sub(m):
        k = m.group(1)
        if k not in kw:
            raise KeyError("未提供占位符 %r" % k)
        seen.add(k)
        return str(kw[k])
    out = TOK.sub(sub, tpl)
    assert not TOK.findall(out), "填充后仍有占位符 %s" % TOK.findall(out)
    assert set(kw) == seen, "键不对齐：多 %s 少 %s" % (set(kw) - seen, seen - set(kw))
    return out


def kind(c) -> str:
    if isinstance(c, dict) and c.get("no_tool") is True:
        return "no_tool"
    return "has_tool" if '"tool"' in json.dumps(c, ensure_ascii=False) else "other"


def mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = max(b, c)
    tail = sum(math.comb(n, i) for i in range(k, n + 1)) / (2.0 ** n)
    return min(1.0, 2.0 * tail)


def up95(k: int, n: int) -> float:
    """0/n 的单侧 95% 上界（Clopper–Pearson）：1 - 0.05**(1/n)。"""
    return 1.0 - 0.05 ** (1.0 / n) if n else 1.0


def load(p: pathlib.Path):
    j = json.loads(p.read_text(encoding="utf-8"))
    by = collections.defaultdict(list)
    for r in j["recs"]:
        by[r["id"]].append(r)
    out = {}
    for i, rs in by.items():
        oks = [(r.get("ok") is True) or (r.get("ok") == "True") for r in rs]
        out[i] = dict(ok=sum(1 for x in oks if x) * 2 > len(oks), oks=oks,
                      why=[r.get("why") for r in rs])
    return out, j["meta"], len(j["recs"])


def measure() -> dict:
    CL = json.loads(META7.read_text(encoding="utf-8"))["v7_single_change"]["line"]
    t6 = {json.loads(l)["id"]: json.loads(l) for l in T6.read_text(encoding="utf-8").splitlines() if l.strip()}
    t7 = {json.loads(l)["id"]: json.loads(l) for l in T7.read_text(encoding="utf-8").splitlines() if l.strip()}
    assert set(t6) == set(t7), "v6/v7 id 集不同"
    assert all(t6[i]["criteria"] == t7[i]["criteria"] for i in t7), "criteria 不是全同"

    m = {}
    m["n_tasks"] = len(t7)
    m["n_clause"] = sum(1 for t in t7.values() if CL in t["input"])
    clause_ids = [i for i, t in t7.items() if CL in t["input"]]
    m["c_kind"] = dict(collections.Counter(kind(t7[i]["criteria"]) for i in clause_ids))
    # ④ 位置：56/56 后缀、0 前缀
    m["n_suffix"] = sum(1 for i in clause_ids if t7[i]["input"].rstrip().endswith(CL.rstrip()))
    m["n_prefix"] = sum(1 for i in clause_ids if t7[i]["input"].startswith(CL))
    # ⑤ 构造式逐字节
    m["n_concat"] = sum(1 for i in clause_ids if t7[i]["input"] == t6[i]["input"] + "\n" + CL)
    # ⑥ 非条款题逐字节相同
    plain = [i for i in t7 if CL not in t7[i]["input"]]
    m["n_plain"] = len(plain)
    m["n_plain_same"] = sum(1 for i in plain if t6[i]["input"] == t7[i]["input"])

    V = {}
    for tag, p in (("old", OLD), ("new", NEW), ("v7", V7)):
        d, meta, nrec = load(p)
        V[tag] = (d, meta, nrec)
    m["h_old"] = V["old"][1].get("harness_sha256")
    m["r_old"] = V["old"][1].get("runner_sha256")
    m["h_new"] = V["new"][1].get("harness_sha256")
    m["r_new"] = V["new"][1].get("runner_sha256")
    m["h_v7"] = V["v7"][1].get("harness_sha256")
    m["r_v7"] = V["v7"][1].get("runner_sha256")
    m["nkeys_old"] = len(V["old"][1])
    m["nkeys_new"] = len(V["new"][1])
    m["nkeys_v7"] = len(V["v7"][1])
    m["floor_new"] = V["new"][1].get("noise_floor")
    m["floor_v7"] = V["v7"][1].get("noise_floor")
    m["start_new"] = V["new"][1].get("started_at")
    m["start_v7"] = V["v7"][1].get("started_at")

    def pair(A, B):
        rows = {}
        for g in ("no_tool", "has_tool", "other"):
            ids = [i for i in t7 if kind(t7[i]["criteria"]) == g]
            a0 = sum(1 for i in ids if A[i]["ok"])
            a1 = sum(1 for i in ids if B[i]["ok"])
            b = sum(1 for i in ids if not A[i]["ok"] and B[i]["ok"])
            c = sum(1 for i in ids if A[i]["ok"] and not B[i]["ok"])
            rows[g] = dict(n=len(ids), a0=a0, a1=a1, b=b, c=c, p=mcnemar(b, c))
        return rows

    m["xo"] = pair(V["old"][0], V["v7"][0])   # 跨 harness
    m["xn"] = pair(V["new"][0], V["v7"][0])   # 同 harness
    m["tot"] = dict(old=sum(1 for i in t7 if V["old"][0][i]["ok"]),
                    new=sum(1 for i in t7 if V["new"][0][i]["ok"]),
                    v7=sum(1 for i in t7 if V["v7"][0][i]["ok"]))

    # 逐字节相同的 88 道上的翻面（= run 间不稳）
    def flips(A, B):
        return [(i, A[i]["ok"], B[i]["ok"]) for i in plain if A[i]["ok"] != B[i]["ok"]]
    m["fl_new_v7"] = flips(V["new"][0], V["v7"][0])
    m["fl_old_v7"] = flips(V["old"][0], V["v7"][0])
    m["up95"] = up95(0, len(plain))
    # 旧 vs 新（同一份题面、换 harness）—— 用来量化「换 harness」这一项有多大
    m["fl_old_new"] = [(i, V["old"][0][i]["ok"], V["new"][0][i]["ok"])
                       for i in t7 if V["old"][0][i]["ok"] != V["new"][0][i]["ok"]]
    # contract_v7 也把该句加到了 no_tool 题上（⛔ 但那一面没有配对读数）
    ct7 = [json.loads(l) for l in (REPO / "evals/frozen/mc4_contract_v7/confirm_tasks.jsonl")
           .read_text(encoding="utf-8").splitlines() if l.strip()]
    c7 = [r for r in ct7 if CL in r["input"]]
    m["c7_n"] = len(c7)
    m["c7_kind"] = dict(collections.Counter(kind(r["criteria"]) for r in c7))

    # 唯一被条款救回来的那道
    fix = [i for i in t7 if kind(t7[i]["criteria"]) == "has_tool"
           and not V["new"][0][i]["ok"] and V["v7"][0][i]["ok"]]
    m["fix"] = fix
    m["fix_why"] = [(i, V["new"][0][i]["why"], V["v7"][0][i]["why"]) for i in fix]
    return m


def block(m: dict, now: str) -> str:
    # ③④⑤⑥ 硬闸 —— 全部当场从文件读，⛔ 不写死
    assert m["h_old"] is None and m["r_old"] is None, "旧件竟然带 hash（%s）⇒ 本节的立论要重写" % m["h_old"]
    assert m["h_new"] and m["h_v7"] and m["h_new"] == m["h_v7"], \
        "同 harness 前提不成立：new=%s v7=%s" % (m["h_new"], m["h_v7"])
    assert m["r_new"] == m["r_v7"], "runner 不同：%s / %s" % (m["r_new"], m["r_v7"])
    assert m["n_tasks"] == 144 and m["n_clause"] == 56 and m["n_plain"] == 88
    assert m["c_kind"] == {"has_tool": 44, "no_tool": 12}, "条款面的 kind 不是 44/12：%s" % m["c_kind"]
    assert m["n_suffix"] == 56 and m["n_prefix"] == 0, "位置不是 56 后缀 / 0 前缀：%d / %d" % (
        m["n_suffix"], m["n_prefix"])
    assert m["n_concat"] == 56, "构造式不是 56/56：%d" % m["n_concat"]
    assert m["n_plain_same"] == 88, "非条款题不是 88/88 逐字节相同：%d" % m["n_plain_same"]
    # 正文要写的那几句，必须先被量成真
    assert m["xn"]["no_tool"]["b"] == 0 and m["xn"]["no_tool"]["c"] == 0, \
        "同 harness 的 no_tool 竟然翻面了 ⇒ 「零翻面」那句不许写"
    assert m["xn"]["has_tool"]["a1"] - m["xn"]["has_tool"]["a0"] == 1, \
        "同 harness has_tool 的 Δ 不是 +1（%d）" % (m["xn"]["has_tool"]["a1"] - m["xn"]["has_tool"]["a0"])
    assert m["xo"]["has_tool"]["a1"] - m["xo"]["has_tool"]["a0"] == 8, \
        "跨 harness has_tool 的 Δ 不是 +8（%d）" % (m["xo"]["has_tool"]["a1"] - m["xo"]["has_tool"]["a0"])
    assert len(m["fl_new_v7"]) == 0, "同 harness 的 88 道对照竟然有翻面 %s" % m["fl_new_v7"]
    assert len(m["fl_old_v7"]) == 2, "跨 harness 的 88 道对照翻面不是 2：%s" % m["fl_old_v7"]
    assert len(m["fix"]) == 1, "被条款救回来的不是恰好 1 道：%s" % m["fix"]
    assert m["c7_n"] > 0 and m["c7_kind"].get("no_tool", 0) > 0, \
        "contract_v7 的条款面没有 no_tool 题（%s）⇒ 那句话不许写" % m["c7_kind"]

    xo, xn = m["xo"], m["xn"]
    fx = m["fix_why"][0]

    def line(tag, g, r):
        return ("| %s | `%s` | %d | %d → %d | %+d | %+5.1f | %d | %d | %+d | %.4f |"
                % (tag, g, r["n"], r["a0"], r["a1"], r["a1"] - r["a0"],
                   100.0 * (r["a1"] - r["a0"]) / r["n"], r["b"], r["c"], r["b"] - r["c"], r["p"]))

    tpl = (
        "\n" + HEAD + "\n\n"
        "**本节只做一件事：把 20:4x 那个「+8 道」拿去同一版 harness 下复核 —— 它不是条款的效果。**\n\n"
        "### 1 · 跨 harness 比出来的 +18.2 pp，是**幻影**\n\n"
        "20:4x 我用手边这两份件算老师侧条款效应：\n\n"
        "| 件 | 时刻 | `meta` 键数 | `harness_sha256` | `runner_sha256` |\n"
        "|---|---|---:|---|---|\n"
        "| `v11probe/teacher.json`（exam_v6） | «start_old» | «nkeys_old» | **（不存在）** | **（不存在）** |\n"
        "| `v7_teacher_deepseek-flash.json`（exam_v7） | «start_v7» | «nkeys_v7» | `«h_v7s»` | `«r_v7s»` |\n"
        "| **本节新跑** `v6_teacher_rerun_20261103.json`（exam_v6） | «start_new» | «nkeys_new» | `«h_news»` | `«r_news»` |\n\n"
        "⇒ 旧件**连 hash 都没有**，它与任何新件都不可比。**而换 harness 这一项本身有多大**："
        "同一份题面（`exam_v6`）旧件 «tot_old»/144 → 新件 «tot_new»/144，逐题比**翻面 «fl_on» 道**"
        "（进 «fl_on_b» / 出 «fl_on_c»）—— **比任何条款效应都大**。\n\n"
        "`exam_v6` 与 `exam_v7` 的差**只有**那 56 条后缀条款（§2 已逐字节核过），"
        "所以只有「同 harness 的 v6 新跑 vs v7」才是配对 A/B：\n\n"
        "| 对照 | 组 | n | 对 | Δ道 | Δpp | b | c | 净 | McNemar p |\n"
        "|---|---|---:|---|---:|---:|---:|---:|---:|---:|\n"
        + line("**同 harness**（v6新 vs v7）", "no_tool", xn["no_tool"]) + "\n"
        + line("", "has_tool", xn["has_tool"]) + "\n"
        + line("", "other", xn["other"]) + "\n"
        + line("**跨 harness**（v6旧 vs v7）", "no_tool", xo["no_tool"]) + "\n"
        + line("", "has_tool", xo["has_tool"]) + "\n"
        + line("", "other", xo["other"]) + "\n"
        "\n"
        "**has_tool 上：跨 harness 是 +8 道（+18.2 pp，p=0.0078，看起来很显著），同 harness 是 +1 道（+2.3 pp，p=1.0）。**"
        "⇒ 那 8 道里 **7 道是换 harness 换来的**，只有 **1 道**是条款换来的。\n\n"
        "⚠ 这不是「§10.67 错了」，是**我自己**在 20:4x 拿两份不同版 harness 的读数做了配对 —— "
        "同族：**commit hash 不是身份**、**工件自报的 config 可以是陈标签**；本节新增的一条是"
        "**「没有 hash 的工件必须直接标『不可比』」**。\n\n"
        "### 2 · `no_tool`：条款**没有**污染纪律 —— 出厂件上 12 道**零翻面**\n\n"
        "§10.67 §2 的核心句是「修一条契约（62 字，为了修『可选参数被省略』），污染另一面的 no-tool 纪律」。"
        "那句话建立在一个 **n=5、前缀位置** 的探针上（3/5 误调用，p=0.25）。"
        "**出厂的冻结件其实也把这条句加到了 no-tool 题上** —— 而且不止 5 道：\n\n"
        "| 池 | 总行 | 带该条款 | 其中 `has_tool` | 其中 **`no_tool`** |\n"
        "|---|---:|---:|---:|---:|\n"
        "| `mc4_exam_v7`（本文用的那面） | «n_tasks» | «n_clause» | «c_has» | **«c_notool»** |\n\n"
        "**同 harness 配对结果：«c_notool»/«c_notool» → «c_notool»/«c_notool»，b=0 c=0，翻面 0 道。**"
        "同时 88 道题面**逐字节相同**的对照题也是 **0 翻面**。\n\n"
        "另一份出厂池 `mc4_contract_v7` 也一样：带该条款 **«c7_n» 行 = «c7_has» 道 `has_tool` + «c7_notool» 道 `no_tool`**"
        "（⚠ 但那一面**没有配对读数**，本节只用它证明「条款落在 no-tool 题上」不是探针独有的构造）。\n\n"
        "⇒ ⚠ **§10.67 那句必须收窄**：它在**前缀位置**上成立（探针），在**出货的冻结面上不成立**。"
        "位置不是细节，是**不同的干预**：\n\n"
        "- 出厂件：56/56 把 62 字**追加在** `[契约] 覆盖范围：…遇到范围外的请求**不要调用任何工具**。` **之后**（后缀）。\n"
        "- §10.67 探针：把 62 字**放在整条题面最前面**（前缀）—— 它排在「不要调用任何工具」**之前**。\n\n"
        "⚠ 但这**不是**「位置是原因」的证明：探针 n=5、p=0.25，本身就在噪声里。"
        "本节能说的只有一句：**「条款污染 no-tool」在唯一一面出厂的、有配对对照的冻结面上，观测值为 0。**\n\n"
        "### 3 · 顺手量到的：run 间不稳的地板\n\n"
        "同一批 **«n_plain» 道题面逐字节相同**的题，两份件之间比：\n\n"
        "- **同 harness（v6新 vs v7）：翻面 0/«n_plain»** ⇒ 单侧 95% 上界 **«up95pp»**。\n"
        "- **跨 harness（v6旧 vs v7）：翻面 «fl_old_n»/«n_plain» = «fl_old_pp»**（净 +0）。\n\n"
        "⚠ 而两份件**自报**的 `noise_floor.per_task_flip_rate` 分别是 «floor_new» / «floor_v7» —— "
        "那是 **run 内三票互差**，⛔ 不是 run 间稳定度。两个量名字像、含义不同（同族：**指标名不是它的定义**）。\n\n"
        "**唯一被条款救回来的那一道是 `«fix_id»`**：\n\n"
        "- v6（无条款）判错：«fix_why0»\n"
        "- v7（有条款）判对：«fix_why1»\n\n"
        "⚠ 它是一道**参数纪律**错（参数值里混进了别的字段），条款正是冲着参数纪律写的 —— "
        "但老师工件**只存 `why`**，⛔ 看不到模型原始 `args` ⇒「它到底是不是『漏传了可选参数』」**未核**"
        "（同族：主件只存 ok/why，原始输出不进工件）。\n\n"
        "⇒ 条款**做对了它设计的那件事**，只是在这一面上**只有 1 道题可做**（老师 144 道里只错这 1 道）。"
        "⚠ **天花板效应未排除**：⛔ 不许把「+1 道」读成「条款无效」。\n\n"
        "### 4 · 处置\n\n"
        "1. **任何 Δ 之前先核两侧的 `harness_sha256` + `runner_sha256`**：缺一个 ⇒ 该对照直接标「不可比」，⛔ 不算 Δ。\n"
        "2. **§10.67 §4 的预注册探针保留原判据**（≥30 题 × 有/无前缀，配对差 ≥10 pp 且 b−c ≥ 5），"
        "但它必须**点名位置**：出厂件是**后缀**，预注册写的是**前缀** —— 两者不可互换证据。\n"
        "3. ⛔ **不因为本节去改语料或条款**：本面老师已近饱和，测不出正向效应，也测不出负向效应。\n\n"
        "**⛔ 作用域**：一个面（`exam_v6` ↔ `exam_v7`，«n_tasks» 道）· **老师侧**（`deepseek-flash`）· "
        "学生侧只有 `exam_v7` 一次生成、**没有配对 A/B** ⇒ ⛔ 不许把学生那边的 «c_notool»/«c_notool» "
        "写成「学生也没被污染」的证明。\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    return fill(tpl, {
        "n_tasks": m["n_tasks"], "n_clause": m["n_clause"], "n_plain": m["n_plain"],
        "c_has": m["c_kind"]["has_tool"], "c_notool": m["c_kind"]["no_tool"],
        "start_old": "2026-10-31 02:08（文件 mtime）",
        "nkeys_old": m["nkeys_old"], "nkeys_v7": m["nkeys_v7"], "nkeys_new": m["nkeys_new"],
        "h_v7s": str(m["h_v7"])[:12], "r_v7s": str(m["r_v7"])[:12],
        "h_news": str(m["h_new"])[:12], "r_news": str(m["r_new"])[:12],
        "start_v7": m["start_v7"], "start_new": m["start_new"],
        "up95pp": "%.1f%%" % (100.0 * m["up95"]),
        "fl_old_n": len(m["fl_old_v7"]), "fl_old_pp": "%.2f%%" % (100.0 * len(m["fl_old_v7"]) / m["n_plain"]),
        "floor_new": json.dumps(m["floor_new"], ensure_ascii=False),
        "floor_v7": json.dumps(m["floor_v7"], ensure_ascii=False),
        "fix_id": m["fix"][0], "fix_why0": fx[1], "fix_why1": fx[2],
        "tot_old": m["tot"]["old"], "tot_new": m["tot"]["new"],
        "fl_on": len(m["fl_old_new"]),
        "fl_on_b": sum(1 for _, a, b in m["fl_old_new"] if not a and b),
        "fl_on_c": sum(1 for _, a, b in m["fl_old_new"] if a and not b),
        "c7_n": m["c7_n"], "c7_has": m["c7_kind"].get("has_tool", 0),
        "c7_notool": m["c7_kind"].get("no_tool", 0),
        "NOW": now,
    })


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.68") for ln in t.split("\r\n")):
        print("✅ 已有 §10.68 ⇒ 幂等退出")
        return 0
    tail = [ln for ln in t.split("\r\n") if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸② 文末不是预期那一句：%r" % (tail[-1][:60] if tail else "<空稿>"))
        return 2
    m = measure()
    try:
        blk = block(m, now)
    except AssertionError as e:
        print("⛔ 闸 %s ⇒ 一个字不写" % e)
        return 2
    if PH.search(blk):
        print("⛔ 闸⑦ 块里有占位符残留")
        return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.68")) != 1:
        print("⛔ 闸⑦ 标题不是恰好 1 处")
        return 2
    l0 = t.count("\n") - t.count("\r\n")
    l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸⑦ 孤立 LF %d → %d" % (l0, l1))
        return 2
    b0 = path.read_bytes()
    b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑦ 增量不符")
        return 2
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(b1)
    os.replace(tmp, path)
    print("→ 写入 §10.68：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    if "--dry" in sys.argv:
        mm = measure()
        print(json.dumps({k: v for k, v in mm.items() if k not in ("fix_why",)}, ensure_ascii=False,
                         indent=2, default=str))
        print("\n--- BLOCK ---\n")
        print(block(mm, now))
        raise SystemExit(0)
    raise SystemExit(run(PAPER, now))
