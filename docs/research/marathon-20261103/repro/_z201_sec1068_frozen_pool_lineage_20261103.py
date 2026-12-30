# -*- coding: utf-8 -*-
"""Z201 · 写 §10.68：冻结池不是彼此独立的；并把 §10.67 那句因果**收窄**。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z201_sec1068_frozen_pool_lineage_20261103.py [--dry]

## 为什么要写（四条，全是只读测量，⛔ 没跑任何模型）
1. `mc4_contract_v5/v6/v7` 各自的 `MANIFEST.json` **自己写着** `kind: prompt_complete_overlay_of_v<前一代>`
   ⇒ v2..v7 不是 6 个池，是**同 288 道题的 6 层 prompt 覆盖**。这是 §10.67 里
   「5 行来自 v4/v5/v6/v7 四池却只是 1 道题」的根因。
2. 10 个评测面 × 16 个训练池 = 160 对，按题面字串**零交集**（正结果）。
3. `exam_v7` = `exam_v6` + 56 行；另 **88 行逐字段完全相同（含 `id`）**。
4. ⛔ **订正 §10.67**：那 62 字在**出厂的**冻结件里**只打在有工具金标的题上**
   （`contract_v7` 75/75 · `exam_v7` 56/56，且 `contract_v7` 全池 `gold=null` = 0 行）。
   ⇒ §10.67 的 3/5 是**探针自己把该句前置到 no-tool 题**造出来的干预，
   ⛔ **不是出厂冻结件的行为**。§10.67 那句「修一条契约，污染另一面的 no-tool 纪律」必须收窄。

## ⛔ 不做
⛔ 不改任何冻结件 / 判据 / 阈值 / 分母；⛔ 不跑模型；⛔ 不因为本条去改语料或条款。

## 闸
① 幂等 ② 文末锚点（末行以「**实测时刻**：」开头）
③ 每个写进正文的数都由本件现算，且下面 assert 逐条夹住
④ 写后：占位符 0 · 标题恰好 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
F = REPO / "evals" / "frozen"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
PROBE = REPO / "logs" / "tmp" / "_mc4" / "notool52_probe_20261103" / "tasks.jsonl"
CLAUDE = ("[契约补充] 参数表里 `*` = 必填；⚠ 但**用户请求中显式给出了取值的可选参数也必须传入**"
          "（如「最近 N 天」→ days=N、「给我 N 只」→ limit=N），⛔ 不要因为它是可选的就省略。")

HEAD = ("## §10.68 冻结池**不是彼此独立的**：`contract_v2..v7` 是同一批题的 6 层 overlay；"
        "`exam_v7` = `exam_v6` + 56 行；【订正 §10.67】那 62 字在**出厂件**里只打在「要调工具」的题上")
TOK = re.compile(r"«([A-Za-z0-9_]+)»")
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")

EVAL = ["mc4_exam_v3", "mc4_exam_v4", "mc4_exam_v5", "mc4_exam_v6", "mc4_exam_v7",
        "mc4_compute_v1", "mc4_composed_v1", "mc4_abstain_v1", "mc4_contract_shape_v1",
        "p3_semantic_v1"]
TRAIN = ["mc4_corpus_v1", "mc4_corpus_v2", "mc4_corpus_v3", "mc4_corpus_ctrl800",
         "mc4_probe_v1", "mc4_v9_l3map_train", "stock_industry_v1_train",
         "stock_industry_v1_train_blind26", "mc4_contract_v2", "mc4_contract_v3",
         "mc4_contract_v4", "mc4_contract_v5", "mc4_contract_v6", "mc4_contract_v7",
         "tool_contract_v1", "tool_contract_v2"]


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


def load(pool: str):
    d = F / pool
    for n in ("tasks.jsonl", "confirm_tasks.jsonl"):
        f = d / n
        if f.is_file():
            return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
    raise FileNotFoundError(pool)


def inp(r):
    if "input" in r:
        return r["input"]
    return (r.get("prompt") or "") + "\n" + (r.get("followup") or "")


def has_tool_gold(r) -> bool:
    s = r["criteria"] if isinstance(r["criteria"], str) else json.dumps(r["criteria"], ensure_ascii=False)
    return "tool" in s and "null" not in s and "None" not in s


def measure() -> dict:
    m = {}

    # 1 · overlay 链
    man = {}
    for v in (5, 6, 7):
        man["v%d" % v] = json.loads((F / ("mc4_contract_v%d" % v) / "MANIFEST.json").read_text(encoding="utf-8"))
    m["man_kind"] = {k: d.get("kind") for k, d in man.items()}
    m["man_rule"] = {k: d.get("rule") for k, d in man.items()}
    S = {v: set(inp(r) for r in load("mc4_contract_v%d" % v)) for v in (2, 3, 4, 5, 6, 7)}
    m["cv_rows"] = sum(len(load("mc4_contract_v%d" % v)) for v in (2, 3, 4, 5, 6, 7))
    m["cv_union"] = len(set().union(*S.values()))
    cnt = {}
    for x in set().union(*S.values()):
        cnt[x] = sum(1 for v in S if x in S[v])
    m["cv_in6"] = sum(1 for v in cnt.values() if v == 6)
    m["cv_in1"] = sum(1 for v in cnt.values() if v == 1)

    # 2 · 训练/评测零交集
    E = {k: set(inp(r) for r in load(k)) for k in EVAL}
    Tr = {k: set(inp(r) for r in load(k)) for k in TRAIN}
    hits = [(len(E[a] & Tr[b]), a, b) for a in EVAL for b in TRAIN if E[a] & Tr[b]]
    m["te_pairs"] = len(EVAL) * len(TRAIN)
    m["te_hits"] = len(hits)
    m["te_example"] = hits[:3]

    # 3 · exam_v6 / v7
    a = {r["id"]: r for r in load("mc4_exam_v6")}
    b = {r["id"]: r for r in load("mc4_exam_v7")}
    assert set(a) == set(b), "v6/v7 的 id 集合不同"
    same = [k for k in a if a[k] == b[k]]
    diff = [k for k in a if a[k] != b[k]]
    m["e6_same"], m["e6_diff"], m["e6_n"] = len(same), len(diff), len(a)
    assert all(a[k]["type"] == "tool_call" for k in diff), "v6→v7 变化的行不全是 tool_call"
    meta7 = json.loads((F / "mc4_exam_v7" / "META.json").read_text(encoding="utf-8"))
    mm = re.search(r"其余\s*(\d+)\s*条", meta7["v7_single_change"]["unchanged"])
    m["meta_says_unchanged"] = int(mm.group(1)) if mm else -1

    # 4 · 那 62 字打到谁身上
    probe = [json.loads(l) for l in PROBE.read_text(encoding="utf-8").splitlines() if l.strip()]
    pv = [t for t in probe if t["input"].startswith("[契约补充]")]
    m["probe_pre"] = len(pv)
    m["clause_len"] = len(CLAUDE)
    assert pv and pv[0]["input"].split("\n\n", 1)[0] == CLAUDE, "探针里的前缀与 CLAUDE 变量不是逐字节相同"
    c7 = [r for r in load("mc4_contract_v7") if CLAUDE in r["input"]]
    e7 = [r for r in load("mc4_exam_v7") if CLAUDE in r["input"]]
    m["c7_hit"], m["c7_n"] = len(c7), len(load("mc4_contract_v7"))
    m["c7_toolgold"] = sum(1 for r in c7 if has_tool_gold(r))
    m["c7_null"] = sum(1 for r in load("mc4_contract_v7") if not has_tool_gold(r))
    m["e7_hit"], m["e7_n"] = len(e7), len(load("mc4_exam_v7"))
    m["e7_toolgold"] = sum(1 for r in e7 if has_tool_gold(r))
    m["e7_suffix"] = sum(1 for r in e7 if r["input"].rstrip().endswith(CLAUDE))
    m["probe_all_notool"] = sum(1 for t in probe if t["input"].startswith("[契约补充]"))

    # 5 · contract_v7 有没有任何评测产物
    hits7 = [p for p in (REPO / "logs").rglob("*contract_v7*") if p.is_file()]
    m["c7_artifacts"] = len(hits7)
    return m


def block(m: dict, now: str) -> str:
    assert m["cv_rows"] == 1728 and m["cv_union"] == 631, (m["cv_rows"], m["cv_union"])
    assert m["te_hits"] == 0, "训练/评测不再零交集 ⇒ 本节第 2 段必须重写：%s" % (m["te_example"],)
    assert m["e6_same"] == 88 and m["e6_diff"] == 56 and m["e6_n"] == 144
    assert m["c7_hit"] == 75 and m["c7_toolgold"] == 75 and m["c7_null"] == 0
    assert m["e7_hit"] == 56 and m["e7_toolgold"] == 56 and m["e7_suffix"] == 56
    assert m["meta_says_unchanged"] == 144, m["meta_says_unchanged"]

    tpl = (
        "\n" + HEAD + "\n\n"
        "**本节没有新跑任何模型**：只读 `evals/frozen/**` 的题面、`MANIFEST.json` / `META.json`，"
        "再和 §10.67 用的那份探针题面对表。⛔ 判据、阈值、分母一个没改。\n\n"
        "### 1 · 池的父子关系写在 `MANIFEST.json` 里（⛔ 不是我推的）\n\n"
        "| 池 | `kind` | 自己声明的规则 |\n|---|---|---|\n"
        "| `mc4_contract_v5` | «k5» | «r5» |\n"
        "| `mc4_contract_v6` | «k6» | «r6» |\n"
        "| `mc4_contract_v7` | «k7» | «r7» |\n\n"
        "⇒ `contract_v2..v7` **不是 6 个池**，是**同一批 288 道题的 6 层 prompt 覆盖**。"
        "把 6 个池的题面并起来：**«cv_rows» 行 → «cv_union» 个不同题面**"
        "（其中 **«cv_in6» 个题面在全部 6 个池里都出现**，只有 «cv_in1» 个只出现在 1 个池）。\n"
        "⚠ 这正是 §10.67 里「5 行来自 v4 / v5 / v6 / v7 四个池，却只是 1 道题」的**根因**："
        "那四池本来就是同一池的四层。⛔ 不得把 v2..v7 当独立面或独立样本。\n\n"
        "### 2 · 训练 / 评测：按题面字串**零交集**（这是一条正结果）\n\n"
        "«nte_pairs» 对（«ne» 个评测面 × «ntr» 个训练池），按 `input` 逐字节比："
        "**零交集**（本件现算并断言过）。\n"
        "⚠ 作用域：「题面字串」口径，⛔ **不能**替代语义级污染审计 —— 换措辞的同义题看不见。\n\n"
        "### 3 · `exam_v7` = `exam_v6` + «e6_diff» 行，另 «e6_same» 行逐字段相同（**含 `id`**）\n\n"
        "两卷各 «e6_n» 行；逐字段完全相同 **«e6_same»/«e6_n»**；`input` 有变化的 **«e6_diff»/«e6_n»**，"
        "且**全部是 `type=tool_call`**。\n"
        "⚠ `META.json` 自述「其余 **«meta_unchanged»** 条的 input … 逐字未动」—— 实测未动的是 "
        "**«e6_same»** 条（自报数与实物差 «e6_diff»）。⇒ ⛔ **在同一臂上同时报 v6 / v7 两卷 = 重复计 «e6_same» 道**。\n\n"
        "### 4 · 【订正 §10.67】那 «clause_len» 字在**出厂的**冻结件里只打在「要调工具」的题上\n\n"
        "| 件 | 带该句的行 | 其中金标**有工具调用** | 其中金标 **null** |\n|---|---:|---:|---:|\n"
        "| `mc4_contract_v7` | «c7_hit»/«c7_n» | **«c7_toolgold»** | «c7_null»（全池就是 0 行） |\n"
        "| `mc4_exam_v7` | «e7_hit»/«e7_n» | **«e7_toolgold»** | 0 |\n\n"
        "三处该句**逐字节相同**（本件断言过）；`exam_v7` 把它**追加在末尾**（«e7_suffix»/«e7_hit» 行确认）。\n\n"
        "⇒ ⛔ **§10.67 那句「修一条契约，污染另一面的 no-tool 纪律」必须收窄**："
        "出厂的 `contract_v7` 与 `exam_v7` **一次也没有**把该句加到「该不调工具」的题上；"
        "§10.67 的 **3/5 是探针自己造的干预** —— 它把该句**前置**到 «probe_pre» 道 no-tool 题前面。\n"
        "⇒ 能留下来的说法只有一句：**在一道本该不调工具的题前加一句「可选参数也要传」，会把它推向调用**"
        "（n=«probe_pre»，配对 b=3 c=0，双侧 p=0.25）。⛔ 不许把它记到出厂条款头上。\n\n"
        "### 5 · 于是真正该做的实验**已经冻结在盘上**：v6 与 v7 是一对现成配对\n\n"
        "- **«e6_same» 行未动** ⇒ 同臂跑两卷，这 «e6_same» 行给出**解码/采样翻面地板**——"
        "正是论文里反复写「未量」的那一个。\n"
        "- **«e6_diff» 行只差末尾一行** ⇒ 逐题配对，量那 «clause_len» 字**在它本该帮助的方向上**到底涨不涨。\n"
        "- 成本：«e6_n»×2 = «cost» 次生成；按实测 1.70 s/题 ≈ **«mins» 分钟**（GPU 空出来之后）。\n"
        "- 判据（**跑之前**写死）：Δ(«e6_diff» 行) ≥ +10 pp **且** |Δ(«e6_same» 行)| ≤ 翻面地板 "
        "⇒ 该句有效；否则作废；翻面地板本身 ≥10 pp ⇒ 两卷都不可用于判决。\n\n"
        "### 6 · 未测（⛔ 不许写成结论）\n\n"
        "- `contract_v7` 那 «c7_toolgold» 行的**收益侧从未量过**：`logs/` 下 `*contract_v7*` 产物 **«c7_artifacts» 个**。\n"
        "- `exam_v6` 这一卷**从未单独跑过**（`evals_examv7_20261102/` 只有一个 `v6.json`，那是**臂名**，不是 v6 卷）。\n"
        "- §10.67 的 p=0.25 仍是 n=«probe_pre» 的结论，⛔ 不因本节而变成已证。\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    return fill(tpl, {
        "k5": m["man_kind"]["v5"], "k6": m["man_kind"]["v6"], "k7": m["man_kind"]["v7"],
        "r5": m["man_rule"]["v5"], "r6": m["man_rule"]["v6"], "r7": m["man_rule"]["v7"],
        "cv_rows": m["cv_rows"], "cv_union": m["cv_union"], "cv_in6": m["cv_in6"], "cv_in1": m["cv_in1"],
        "nte_pairs": m["te_pairs"], "ne": len(EVAL), "ntr": len(TRAIN),
        "e6_same": m["e6_same"], "e6_diff": m["e6_diff"], "e6_n": m["e6_n"],
        "meta_unchanged": m["meta_says_unchanged"],
        "clause_len": m["clause_len"], "probe_pre": m["probe_pre"],
        "c7_hit": m["c7_hit"], "c7_n": m["c7_n"], "c7_toolgold": m["c7_toolgold"], "c7_null": m["c7_null"],
        "e7_hit": m["e7_hit"], "e7_n": m["e7_n"], "e7_toolgold": m["e7_toolgold"], "e7_suffix": m["e7_suffix"],
        "cost": m["e6_n"] * 2, "mins": round(m["e6_n"] * 2 * 1.70 / 60.0, 1),
        "c7_artifacts": m["c7_artifacts"],
        "NOW": now,
    })


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.68") for ln in t.split("\r\n")):
        print("✅ 已有 §10.68 ⇒ 幂等退出")
        return 0
    tail = [ln for ln in t.split("\r\n") if ln != ""]
    if not tail or not tail[-1].startswith("**实测时刻**："):
        print("⛔ 闸② 文末不是「实测时刻」行：%r" % (tail[-1][:60] if tail else "<空稿>"))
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
        print(json.dumps(mm, ensure_ascii=False, indent=2, default=str))
        print("\n--- BLOCK ---\n")
        print(block(mm, now))
        raise SystemExit(0)
    raise SystemExit(run(PAPER, now))
