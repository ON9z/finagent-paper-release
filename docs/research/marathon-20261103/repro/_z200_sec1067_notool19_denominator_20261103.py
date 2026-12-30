# -*- coding: utf-8 -*-
"""Z200 · 写 §10.67：`no_tool` 那「52 道」的真实分母是 **19 道题**；且 `[契约补充]` 把 5 道里的 3 道推成误调用。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z200_sec1067_notool19_denominator_20261103.py

## 为什么要写（三条，全部来自同一批工件的**重新分组**，⛔ 没有新跑任何模型）
1. §10.56 已把 52 行订正到「37 个 id」，但 **id 不是题的身份**：去掉 `[契约补充]` 前缀后按 `input`
   分组，52 行只剩 **19 道不同的题**。两处隐藏重复：`cf_to_0124 ≡ cf_to_0071 ≡ cf4_to_0071×3`
   （1 道题占 5 行）、`v2_0635..0643 ≡ v3_0635..0643`（9 对，`slots` 与 `input` 全同）。
2. 那 5 行 `cf4_to_007*` 带 `[契约补充]` 前缀（可选参数条款），其余 47 行没有。⇒ 这 52 行
   **不是一个条件**，是 **47 行 base + 5 行加条款**。学生 base 全对，加条款 2/5。
3. 【订正 §10.58】「老师侧 C1 与 C2 同为 4/52 ⇒ 翻面 0 道」**不成立**：两臂逐行比是 **6 行翻面**
   （= 5 道不同题），只是**净差 0**。净差为 0 ≠ 翻面为 0。

## ⛔ 本件不许做的事
- ⛔ 不改任何判据/阈值/分母；⛔ 不重跑模型；⛔ 不因本条去改语料或条款。
- ⛔ 「加条款 ⇒ 污染 no_tool」**不许写成已证明**：n=5，配对 b=3 c=0，精确 McNemar 双侧 p=0.25。

## 闸
① 幂等（已有 §10.67 ⇒ 退出） ② 文末锚点逐字相符
③ 52 行 / 37 id / 24 个不同 `input` / 19 道不同题，且 52 == 47 + 5
④ 5 个带前缀的行必须是行 29-33 且 id 全为 `cf4_to_007*`
⑤ 组内除 `id`/`input` 外字段必须全同（否则「同一道题」这个词不成立）
⑥ 学生/老师四个数必须与 `s177_*_report.txt` 同一来源重算一致
⑦ 写后：占位符 0 · 标题恰好 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import collections
import datetime
import hashlib
import json
import math
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
M = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
TASKS = M / "notool52_probe_20261103" / "tasks.jsonl"
STU = M / "s177_notool52_student_v7full.json"
REPORT = M / "s177_notool52_student_report.txt"

HEAD = ("## §10.67 【订正 §10.56 / §10.58 的分母】`no_tool` 那「52 道」= **19 道题**；"
        "且 `[契约补充]` 把 5 道里的 3 道推成**误调用**")
LAST = ("⚠ 且本面**不能**用作「超越老师」的面（老师余量 = 4 道 = 0.67 pp，已写死在预注册 §7）。")
TOK = re.compile(r"«([A-Za-z0-9_]+)»")
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")
PREF = "[契约补充]"
ROW = re.compile(r"^  (\S+)\s+(✅|❌)\s+(\d)\s+(\d)\s+(\d)\s+")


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


def is_pref(t) -> bool:
    s = t.get("input")
    return isinstance(s, str) and s.startswith(PREF)


def bare(t) -> str:
    s = t["input"]
    return s.split("\n\n", 1)[-1] if is_pref(t) else s


def sig(t) -> str:
    o = {k: v for k, v in t.items() if k not in ("id", "input")}
    return hashlib.sha256(json.dumps(o, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def mcnemar(b: int, c: int) -> float:
    """精确 McNemar 双侧：不调和的对子里，b ~ Binom(b+c, 0.5)。"""
    n = b + c
    if n == 0:
        return 1.0
    k = max(b, c)
    tail = sum(math.comb(n, i) for i in range(k, n + 1)) / (2.0 ** n)
    return min(1.0, 2.0 * tail)


def measure() -> dict:
    T = [json.loads(l) for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    S = json.loads(STU.read_text(encoding="utf-8"))["recs"]
    RR = []
    for ln in REPORT.read_text(encoding="utf-8").splitlines():
        m = ROW.match(ln)
        if m:
            RR.append(dict(id=m.group(1), stu=(m.group(2) == "✅"),
                           c1=int(m.group(3)), c2=int(m.group(4)), t=int(m.group(5))))
    assert len(T) == len(S) == len(RR) == 52, (len(T), len(S), len(RR))
    for i, (t, s, r) in enumerate(zip(T, S, RR)):
        assert t["id"] == s["id"] == r["id"], "行 %d 三条工件不同序：%s / %s / %s" % (i, t["id"], s["id"], r["id"])
        assert (s.get("ok") is True) == r["stu"], "行 %d 学生 ok 两处不一致" % i

    m = {}
    m["n_row"] = len(T)
    m["n_id"] = len({t["id"] for t in T})
    m["n_input"] = len({t["input"] for t in T})
    m["n_q"] = len({bare(t) for t in T})

    # ⑤ 组内除 id/input 外必须全同
    g = collections.defaultdict(list)
    for i, t in enumerate(T):
        g[bare(t)].append(i)
    for k, idx in g.items():
        assert len({sig(T[i]) for i in idx}) == 1, "组内其余字段不一致：%r" % k[:40]

    pre = [i for i, t in enumerate(T) if is_pref(t)]
    base = [i for i, t in enumerate(T) if not is_pref(t)]
    m["pre_rows"] = pre
    m["pre_ids"] = [T[i]["id"] for i in pre]
    m["n_pre"] = len(pre)
    m["n_base"] = len(base)
    m["n_q_base"] = len({bare(T[i]) for i in base})
    m["n_q_pre"] = len({bare(T[i]) for i in pre})

    def agg(idx):
        n = len(idx)
        return dict(n=n, q=len({bare(T[i]) for i in idx}),
                    stu=sum(1 for i in idx if S[i].get("ok") is True),
                    c1=sum(RR[i]["c1"] for i in idx),
                    c2=sum(RR[i]["c2"] for i in idx),
                    t=sum(RR[i]["t"] for i in idx))
    m["all"], m["base"], m["pre"] = agg(range(52)), agg(base), agg(pre)

    # 配对：每道 pre 题，base 侧是否全对（学生） vs pre 侧是否对
    pairs = []
    for i in pre:
        mates = [j for j in g[bare(T[i])] if not is_pref(T[j])]
        bases_ok = all(S[j].get("ok") is True for j in mates)
        pairs.append((bases_ok, S[i].get("ok") is True))
    m["b"] = sum(1 for x, y in pairs if x and not y)   # base 对 → 加条款错
    m["c"] = sum(1 for x, y in pairs if y and not x)
    m["p"] = mcnemar(m["b"], m["c"])
    m["pairs"] = pairs

    # ③ 老师侧翻面（行口径 + 题口径）
    flips = [i for i in range(52) if RR[i]["c1"] != RR[i]["c2"]]
    m["flip_rows"] = flips
    m["flip_q"] = len({bare(T[i]) for i in flips})
    m["net_c1c2"] = sum(r["c1"] for r in RR) - sum(r["c2"] for r in RR)

    m["fails"] = [(T[i]["id"], S[i].get("why", "")[:60]) for i in pre if S[i].get("ok") is not True]
    m["trunc"] = sum(1 for s in S if s.get("finish") == "length")
    return m


def block(m: dict, now: str) -> str:
    # ③④⑤ 硬闸
    assert m["n_row"] == 52 and m["n_id"] == 37 and m["n_input"] == 24 and m["n_q"] == 19, \
        "分母不符：%s" % {k: m[k] for k in ("n_row", "n_id", "n_input", "n_q")}
    assert m["n_base"] + m["n_pre"] == m["n_row"], "base + pre != 52"
    assert m["pre_rows"] == [29, 30, 31, 32, 33], "带前缀的行不是 29-33：%s" % m["pre_rows"]
    assert all(i.startswith("cf4_to_007") for i in m["pre_ids"]), \
        "带前缀的 id 不是 cf4_to_007*：%s" % m["pre_ids"]
    assert m["n_base"] == 47 and m["n_pre"] == 5
    # 正文要写「base 全对」这一句 ⇒ 它必须先被量成真（准则 32：量到的 = 写下的）
    assert m["base"]["stu"] == m["base"]["n"], \
        "base 不是全对（%d/%d）⇒ 「全对」那句不许写" % (m["base"]["stu"], m["base"]["n"])
    assert m["pairs"] and len(m["pairs"]) == 5

    a, b_, p_ = m["all"], m["base"], m["pre"]
    tpl = (
        "\n" + HEAD + "\n\n"
        "**本节没有新跑任何模型**：只把 §10.56/§10.58 用的那三份工件（题面 / 学生 json / 报告 txt）"
        "**按 `input` 重新分组**，再按「有没有 `[契约补充]` 前缀」重切一次。⛔ 判据、阈值、分母一个没改。\n\n"
        "### 1 · 分母再降一档：52 行 → 37 id → **19 道题**\n\n"
        "| 口径 | 数 | 说明 |\n|---|---:|---|\n"
        "| 行 | «n_row» | 报告自己数的那一栏 |\n"
        "| 不同 `id` | «n_id» | §10.56 已订正到这一档 |\n"
        "| 不同 `input` 字串 | «n_input» | 含「带前缀 / 不带前缀」两种写法 |\n"
        "| **不同题**（去掉前缀后按 `input` 分组） | **«n_q»** | 组内除 `id`/`input` 外字段**全同**（本件断言过） |\n\n"
        "两处此前**没有被任何一节写下来**的重复：\n\n"
        "- `cf_to_0124` ≡ `cf_to_0071` ≡ `cf4_to_0071`×3 —— **1 道题占 5 行**"
        "（`slots.q` 都是「给『止损』这两个字组个词。」）；同样形状的还有 `cf_to_0126/0072`、"
        "`cf_to_0127/0073`、`cf_to_0131/0075`、`cf_to_0074`。\n"
        "- `v2_0635..0643` ≡ `v3_0635..0643` —— **9 对**，`slots` 与 `input` 全同，只有 id 前缀不同。\n\n"
        "⇒ ⚠ 与「题目条数 ≠ 独立样本数」同族，但本次的教训更硬一层：**id 不是题的身份**。"
        "§10.56 把分母从 52 降到 37 时用的是 `id`，而 id 本身在这批池子里就不唯一对应题面。\n\n"
        "### 2 · 这 52 行其实是**两个条件**：47 行 base + 5 行加条款\n\n"
        "带 `[契约补充]` 前缀的**恰好 5 行**（行 «prerows»，id 全为 `cf4_to_007*`），其余 «n_base» 行没有。"
        "前缀原文逐字：\n\n"
        "> 参数表里 `*` = 必填；⚠ 但**用户请求中显式给出了取值的可选参数也必须传入**"
        "（如「最近 N 天」→ days=N、「给我 N 只」→ limit=N），⛔ 不要因为它是可选的就省略。\n\n"
        "| 条件 | 行 | 不同题 | 学生 | 老师 C1 | C2 | T（多一行出口） |\n"
        "|---|---:|---:|---:|---:|---:|---:|\n"
        "| base（无前缀） | «bn» | «bq» | **«bstu»/«bn»（«bq» 道题全对）** | «bc1»/«bn» | «bc2»/«bn» | «bt»/«bn» |\n"
        "| `[契约补充]` | «pn» | «pq» | **«pstu»/«pn»** | «pc1»/«pn» | «pc2»/«pn» | «pt»/«pn» |\n"
        "| 合计 | «an» | «aq» | «astu»/«an» | «ac1»/«an» | «ac2»/«an» | «at»/«an» |\n\n"
        "⚠ 三个分母（行 / `id` / 题）**都报，⛔ 不相减、⛔ 不合并、⛔ 不平均**。"
        "§10.58 的「49/52」必须读成 **base «bstu»/«bn» + 加条款 «pstu»/«pn»**，⛔ 不是一件事。\n\n"
        "**5 道配对题上，学生从全对掉到 «pstu»/«pn»**，三处误调用逐字：«fails»。\n\n"
        "**统计强度（⛔ 不许说成已证明）**：配对 b=«b»（base 对 → 加条款错）· c=«c»（反向）· n=«pn»，"
        "精确 McNemar 双侧 **p=«p»** ⇒ **方向一致，幅度未立**（n=5，一棵骨架，学生侧无噪声地板）。\n\n"
        "**这条为什么重要（连锁效应）**：那 62 字是**为了修「可选参数被省略」才加的**，"
        "它同时**提高调用倾向** —— 修一条契约，污染另一面的 no-tool 纪律，"
        "而两个面在台账里**分属不同的实验**，所以任何一次只看单面的读数都看不见它。\n\n"
        "### 3 · 【订正 §10.58】老师侧「翻面 0 道」不成立\n\n"
        "§10.58 逐字写着「老师侧 C1 与 C2 同为 «ac1»/52 ⇒ 老师侧翻面 0 道」。"
        "把两臂**逐行**比：**翻面 «flip_rows_n» 行 = «flip_q» 道不同题**，净差 «net»。\n\n"
        "⇒ **净差为 0 ≠ 翻面为 0**。两臂总分相同只是「进 «ac1» 出 «ac2»」凑巧抵消。"
        "连带后果：老师「«ac1»/«an»」**不能当无噪声定值** —— 两次同条件跑就有 «flip_q»/«n_q» 道题换答案。\n\n"
        "### 4 · 处置（本节只写判据，⛔ 不动任何冻结件）\n\n"
        "1. **论文口径**：任何引用这条线的句子一律改成三件套「行 / id / 题」+「base / 加条款」，"
        "⛔ 不许只写「49/52」。\n"
        "2. **预注册一个配对探针**（⛔ 不是现在就做）：同一批 ≥30 道 no_tool 题 × {有 / 无该前缀}，"
        "同一 adapter、两次生成；判据 = 配对差 ≥10 pp **且** b−c ≥ 5 才算「该条款污染 no_tool 纪律」。\n"
        "3. **在此之前 ⛔ 不因为本条去改语料或条款**：n=«pn» 且老师侧噪声地板就有 «flip_q»/«n_q» 道题在换答案，"
        "现在动刀等于拿噪声当剂量（同族：**留/删一个守卫要的是「仍可达」，不是「当初该立」**）。\n\n"
        "**⛔ 作用域**：一个骨架（`sk2_tc_no_tool`）· 19 道题 · 学生侧**一次生成、无噪声地板** · "
        "⛔ 不外推到其它骨架，⛔ 不外推到「学生全面强于老师」。截断 «trunc»/«n_row»。\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    return fill(tpl, {
        "n_row": m["n_row"], "n_id": m["n_id"], "n_input": m["n_input"], "n_q": m["n_q"],
        "prerows": "、".join(str(i) for i in m["pre_rows"]), "n_base": m["n_base"],
        "bn": m["base"]["n"], "bq": m["base"]["q"],
        "bstu": m["base"]["stu"], "bc1": m["base"]["c1"], "bc2": m["base"]["c2"], "bt": m["base"]["t"],
        "pn": m["pre"]["n"], "pq": m["pre"]["q"], "pstu": m["pre"]["stu"],
        "pc1": m["pre"]["c1"], "pc2": m["pre"]["c2"], "pt": m["pre"]["t"],
        "an": m["all"]["n"], "aq": m["all"]["q"], "astu": m["all"]["stu"],
        "ac1": m["all"]["c1"], "ac2": m["all"]["c2"], "at": m["all"]["t"],
        "b": m["b"], "c": m["c"], "p": ("%.2f" % m["p"]),
        "fails": "；".join("`%s`（%s）" % (i, w) for i, w in m["fails"]),
        "flip_rows_n": len(m["flip_rows"]), "flip_q": m["flip_q"],
        "net": ("%+d" % m["net_c1c2"]),
        "trunc": m["trunc"], "NOW": now,
    })


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.67") for ln in t.split("\r\n")):
        print("✅ 已有 §10.67 ⇒ 幂等退出")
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
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.67")) != 1:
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
    print("→ 写入 §10.67：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    if "--dry" in sys.argv:
        mm = measure()
        print(json.dumps({k: v for k, v in mm.items() if k not in ("pairs",)}, ensure_ascii=False, indent=2, default=str))
        print("\n--- BLOCK ---\n")
        print(block(mm, now))
        raise SystemExit(0)
    raise SystemExit(run(PAPER, now))
