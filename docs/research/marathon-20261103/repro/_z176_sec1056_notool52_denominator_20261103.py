# -*- coding: utf-8 -*-
"""Z176 · 写 §10.56：§10.54 那「52 道 no_tool 题」的分母结构 —— **52 行 · 37 个 id · 1 个骨架**。

## 为什么要写（准则：题目条数 ≠ 独立样本数）
`z90_notool_exit_probe_20261103.json` 自报 52 道、T 52/52、C1 4/52。
本件逐行回溯到 `evals/frozen/<pool>/` 的题面后发现：
  · 52 行只对应 **37 个不同 id**；其中 5 个 id 在 `mc4_contract_v4/v5/v6/v7` **四池各出现一次**
    （同一 id，题面不同：v7 的 `input` 前多一段「契约补充」）
  · 52 行的 `skeleton_id` **全部是同一个** `sk2_tc_no_tool`
⇒ §10.54 的分池表里 v4/v5/v6/v7 四池是**同一个 5 道题的四种题面**，⛔ 不是四份独立样本。

## 两个分母都报（⛔ 不相减、⛔ 不合并）
行口径：C1 4/52 · C2 4/52 · T 52/52
id 口径（37 个 id；「全对」= 该 id 的所有变体都对）：C1 2/37 · C2 3/37 · T 37/37
⇒ **两个口径下 T 都是满分**（37/37 与 52/52），方向不随分母改变。

## 作用域（⛔ 不许越界）
本节只量**这一个骨架**（`sk2_tc_no_tool`）。⛔ 不许把 §10.54 的结论推广成「所有 no_tool 题」。

## 闸
① 幂等 ② 52 行全部能在冻结件里解析到 · 骨架集合必须恰好 1 个
③ v4/v5/v6/v7 的 id 集合必须相等（否则「同一批题四种题面」不成立）
④ 两个口径下 T 都必须满分；C1 两个口径都 < 半
⑤ 写后：占位符 0 · 标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import re
import sys
from collections import defaultdict

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
J = REPO / "logs" / "tmp" / "_mc4" / "z90_notool_exit_probe_20261103.json"
FZ = REPO / "evals" / "frozen"
HEAD = "## §10.56 §10.54 的「52 道 no_tool 题」：**52 行 = 37 个 id = 1 个骨架**（分母读法订正）"
LAST = "⚠ 与准则 17 同族：**半个修复比没有修复更误导** —— 修了的那一支与没修的那一支现在**看起来一样正常**。"
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")
FILES = ("tasks.jsonl", "confirm_tasks.jsonl", "train.jsonl")


def resolve():
    """逐行回溯到冻结件，返回 (id → skeleton, id → 出现在几个池, 未解析行数)。"""
    p = json.loads(J.read_text(encoding="utf-8"))
    rows = p["rows"]
    byp = defaultdict(set)
    for r in rows:
        byp[r["pool"]].add(r["id"])
    skel, npool, unresolved = {}, defaultdict(int), 0
    for r in rows:
        d = FZ / r["pool"]
        hit = None
        for f in FILES:
            fp = d / f
            if not fp.exists():
                continue
            for line in fp.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                o = json.loads(line)
                if o.get("id") == r["id"]:
                    hit = o
                    break
            if hit:
                break
        if hit is None:
            unresolved += 1
            continue
        skel[r["id"]] = hit.get("skeleton_id")
    for s in byp.values():
        for i in s:
            npool[i] += 1
    return p, rows, byp, skel, dict(npool), unresolved


def measure():
    p, rows, byp, skel, npool, unresolved = resolve()
    byid = defaultdict(list)
    for r in rows:
        byid[r["id"]].append(r)

    def arm(name, mode):
        if mode == "row":
            return sum(1 for r in rows if r[name]), len(rows)
        f = all if mode == "all" else any
        return sum(1 for v in byid.values() if f(x[name] for x in v)), len(byid)
    return {"rows": rows, "n_row": len(rows), "n_id": len(byid), "byp": byp, "skel": skel,
            "npool": npool, "unresolved": unresolved,
            "skel_set": sorted(set(skel.values())),
            "score": {m: {a: arm(a, m) for a in ("c1", "c2", "t")} for m in ("row", "all", "any")},
            "multi": [k for k, v in byid.items() if len(v) > 1],
            "v4v7_same": byp["mc4_contract_v4"] == byp["mc4_contract_v5"] == byp["mc4_contract_v6"] == byp["mc4_contract_v7"]}


def block(m, now: str) -> str:
    assert m["unresolved"] == 0, "有 %d 行回溯不到冻结件 ⇒ 结构说不清，⛔ 不许写" % m["unresolved"]
    assert m["skel_set"] == ["sk2_tc_no_tool"], "骨架集合不是单元素：%s" % m["skel_set"]
    assert m["v4v7_same"], "v4/v5/v6/v7 的 id 集合不等 ⇒「同一批题四种题面」不成立"
    r, a = m["score"]["row"], m["score"]["all"]
    assert r["t"][0] == r["t"][1], "行口径 T 不是满分 ⇒ 与 §10.54 不符"
    assert a["t"][0] == a["t"][1], "id 口径 T 不是满分 ⇒ 本节「方向不随分母改变」不成立"
    for arm in ("c1", "c2"):
        assert r[arm][0] * 2 < r[arm][1] and a[arm][0] * 2 < a[arm][1], \
            "%s 有一口径过半 ⇒ 方向结论要重写" % arm
    tbl = ["| 池 | 探针行数 | 不同 id 数 | 其中在**其它池也出现**的 id 数 |", "|---|---:|---:|---:|"]
    for k in sorted(m["byp"]):
        shared = sum(1 for i in m["byp"][k] if m["npool"][i] > 1)
        tbl.append("| `%s` | %d | %d | %d |"
                   % (k, sum(1 for x in m["rows"] if x["pool"] == k), len(m["byp"][k]), shared))
    table = "\n".join(tbl)
    multi = "、".join("`%s`" % k for k in m["multi"])
    return (
        "\n" + HEAD + "\n\n"
        "**实测（%s 现算：把 `z90_notool_exit_probe_20261103.json` 的每一行回溯到 "
        "`evals/frozen/<pool>/` 的 `tasks.jsonl` / `confirm_tasks.jsonl`）**：\n\n"
        "%s\n\n"
        "- 探针自报 **%d 行**，但只有 **%d 个不同 id**；%d 个 id 出现了不止一次（%s）。\n"
        "- 那 %d 个 id 恰好是 `mc4_contract_v4` / `v5` / `v6` / `v7` **四池各一份** —— "
        "同一 id、**题面不同**（v7 的 `input` 前多一段「契约补充」）。⇒ 分池表里这四池 "
        "⛔ **不是四份独立样本**，是同一个 5 道题的四种问法。\n"
        "- 52 行的 `skeleton_id` **全部是同一个** `%s`（骨架集合 = 单元素，本件断言过）。\n\n"
        "**两个分母都报（⛔ 不相减、⛔ 不合并、⛔ 不平均）**：\n\n"
        "| 口径 | 分母 | C1 现状 | C2 同 C1 重跑 | T 加一行出口 |\n|---|---:|---:|---:|---:|\n"
        "| 行口径（每行算一道） | %d | %d | %d | **%d** |\n"
        "| id 口径（该 id 的**所有**变体都对才算对） | %d | %d | %d | **%d** |\n"
        "| id 口径（该 id 的**任一**变体对就算对） | %d | %d | %d | **%d** |\n\n"
        "⚠ 读法：**三个口径下 T 都是满分**（%d/%d 与 %d/%d）—— §10.54 的「Δ 很大」不随分母选择改变；"
        "而 C1/C2 在 id 口径下更低（%d/%d 与 %d/%d），⛔ 所以**不许拿行口径的数去和 id 口径的数相减**。\n\n"
        "**⛔ 作用域（这是本节最重要的一句）**：本次探针的全部 %d 行都是**同一个骨架** "
        "`%s` 的变体。⇒ §10.54 的结论只能读成「**在这一个 `no_tool` 骨架上**，加一行出口说明把准确率从个位数拉到满分」，"
        "⛔ **不许**读成「所有 `no_tool` 题都如此」——我们**没有量过**其它骨架。\n"
        "⚠ 连带订正 §10.55：那里说「评测面有 52 道 `no_tool` 题」——按本节应读成"
        "「**52 行 · 37 个 id · 1 个骨架**」；§10.55 的另一句（训练目标里 `{\"tool\": null}` 出现 0 次）不受影响。\n"
        "⚠ 与「题目条数 ≠ 独立样本数」同族：**条数**是 %d，**独立题**是 %d，**独立骨架**是 1。\n"
        % (now, table, m["n_row"], m["n_id"], len(m["multi"]), multi,
           len(m["multi"]), m["skel_set"][0],
           r["c1"][1], r["c1"][0], r["c2"][0], r["t"][0],
           a["c1"][1], a["c1"][0], a["c2"][0], a["t"][0],
           m["score"]["any"]["c1"][1], m["score"]["any"]["c1"][0], m["score"]["any"]["c2"][0], m["score"]["any"]["t"][0],
           r["t"][0], r["t"][1], a["t"][0], a["t"][1],
           a["c1"][0], a["c1"][1], a["c2"][0], a["c2"][1],
           m["n_row"], m["skel_set"][0], m["n_row"], m["n_id"])
    )


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.56") for ln in t.split("\r\n")):            # 闸①
        print("✅ 已有 §10.56 ⇒ 幂等退出"); return 0
    tail = [ln for ln in t.split("\r\n") if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸② 文末不是预期那一句：%r" % (tail[-1][:60] if tail else "<空稿>")); return 2
    m = measure()
    try:
        blk = block(m, now)                                                 # 闸②③④
    except AssertionError as e:
        print("⛔ 闸 %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸⑤ 块里有占位符残留"); return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.56")) != 1:
        print("⛔ 闸⑤ 标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸⑤ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑤ 增量不符"); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.56：%d → %d B（%+d）· %d 行 / %d id / 1 骨架"
          % (len(b0), len(b1), len(b1) - len(b0), m["n_row"], m["n_id"]))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        m = measure()
        b = block(m, "2026-11-03 18:55")
        print("行 %d · id %d · 骨架 %s · 块 %d B · 占位符 %d"
              % (m["n_row"], m["n_id"], m["skel_set"], len(b.encode("utf-8")), len(PH.findall(b))))
        print(b)
        sys.exit(0)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
