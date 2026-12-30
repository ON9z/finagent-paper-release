# -*- coding: utf-8 -*-
"""Z209 · 写 §10.71：`contract_v7` 的处理组里有 **20% 是跨臂常量** ——
15/75 道 `search_iwencai.channel` 题的期望值**只存在于 `tools_hint()` 丢掉的那一层描述里**，
⇒ **配对 A/B 对它完全失明**（⛔ 不偏净差），但任何**绝对**读数都被它按比例压低。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z209_sec1071_cf67_deadband_20261103.py [--dry]

## 为什么写这一节
§10.70 量到处理组 53→54。但那 75 道里有一族**两臂都是 0**。
本节回答三件事，⛔ 一件都不许靠猜：

1. 那 15 道**是不是**「题面契约缺口」族 —— 用 `_s205d` 的**可判据谓词**（`v in prompt` 才跳过）。
2. 它**在多少个池里**存在 —— 全部冻结池扫一遍。
3. 它对 §10.70 那个 +1 意味着什么 —— **⛔ 不偏净差，但吃掉 20% 的可达余量**。

## ⛔ 不许做的事
- ⛔ 不写「这些题不可能通过」：能说的只有「**该 token 不在渲染后的 prompt 里**」（实测）
  和「15 道在两臂里都是 0」（实测）。「可不可能」是推断，推断要标出来。
- ⛔ 不改任何冻结件（`evals/frozen/**` 一个字不动）。
- ⛔ 不另造尺子：谓词、`_pairs`、`_schema_text`、`_param_text` 全部 import 自 `_s205d`。

## 闸
① 幂等 ② 文末锚点 ③ 自校准：`_s205d` 谓词在 `tool_contract_v2` 上必须**得回 4 道**
④ 反校准（双向）：`_s205c` 的旧 `count_family()` 在同一池上必须**得回 7 道**
   —— 两条差 3 道，正是 §7 撤掉 `tc17/tc18/tc19` 的那一次订正；若两条相等 ⇒ 我把订正抄丢了
⑤ 引文闸：本节引的那行工具声明必须**逐字**出现在 `build_prompt` 的输出里
⑥ 写后：占位符 0 · 标题恰好 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import collections
import contextlib
import datetime
import importlib.util
import io
import json
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
M = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
CL = "[契约补充]"

HEAD = ("## §10.71 【处理组里有 «pct» 是跨臂常量】`contract_v7` 的 «g»/«nc» 道是**题面契约缺口** —— "
        "配对 A/B 对它**完全失明**，绝对读数却被它按比例压低")
LAST = "**实测时刻**：2026-11-03 21:06。"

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


def tl(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def load_z206():
    spec = importlib.util.spec_from_file_location("_z206", M / "_z206_cf67_census_20261103.py")
    z = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(z)          # __main__ 守卫 ⇒ 只加载常量
    return z


def measure() -> dict:
    Z = load_z206()
    mod = Z.load_mod()                  # 这是 `_s205d`

    # ── 闸③ 自校准（订正后谓词）
    A0 = sorted({r[0] for r in Z.census(mod, mod.TASKS) if r[5] == "param"})
    assert A0 == Z.EXPECT, "⛔ 自校准不过：%s" % A0

    # ── 闸④ 反校准（订正前谓词，必须多出 3 道）
    spec = importlib.util.spec_from_file_location(
        "_s205c", M / "_s205c_contract_gap_census_20261102.py")
    old = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()):
        spec.loader.exec_module(old)
    old_ids = sorted(set(old.count_family(old.TOOLDOC.get)))
    assert set(old_ids) - set(A0) == {"tc17", "tc18", "tc19"}, \
        "⛔ 反校准不过：旧谓词多出来的不是 tc17/tc18/tc19，而是 %s" % sorted(set(old_ids) - set(A0))

    # ── 本面：contract_v7
    t7 = {t["id"]: t for t in tl(M / "_derived_cf7" / "tasks.jsonl")}
    rows = Z.census(mod, list(t7.values()))
    gap = sorted({r[0] for r in rows if r[5] == "param"})
    cl = {i for i in t7 if CL in t7[i]["input"]}
    plain = set(t7) - cl
    assert not (set(gap) & plain), "缺口题跑进对照组了 ⇒ 地板那句要重写"
    detail = collections.Counter((r[2], r[3]) for r in rows if r[5] == "param")
    vals = sorted({r[4] for r in rows if r[5] == "param"})

    # 引文闸⑤：那行工具声明必须逐字出现在渲染后的 prompt 里
    i0 = gap[0]
    prompt0 = mod.build_prompt(t7[i0])
    QUOTE = "search_iwencai(query*, channel, size)   # 问财资讯搜索(研报/新闻/投资者关系/公告, 免 API key)"
    assert QUOTE in prompt0, "⛔ 引文闸不过：渲染后的 prompt 里没有那行工具声明 ⇒ 一个字不写"
    assert not any(v in prompt0 for v in vals), "⛔ 期望值居然在 prompt 里可见 ⇒ 本节的立论要重写"

    # 两臂是否都 0
    d6 = json.loads((M / "cf6_teacher_20261103.json").read_text(encoding="utf-8"))
    d7 = json.loads((M / "cf7_teacher_20261103.json").read_text(encoding="utf-8"))
    r6 = {r["id"]: r for r in d6["recs"]}
    r7 = {r["id"]: r for r in d7["recs"]}
    assert all(not r6[i]["ok"] and not r7[i]["ok"] for i in gap), "⛔ 缺口题里有人在某一臂通过了"

    # ── 全部冻结池（复用同一谓词）
    B = REPO / "evals" / "frozen"
    pools = []
    for d in sorted(p for p in B.iterdir() if p.is_dir()):
        for fn in ("tasks.jsonl", "confirm_tasks.jsonl"):
            f = d / fn
            if not f.is_file():
                continue
            tasks = tl(f)
            rr = Z.census(mod, tasks)
            gg = sorted({x[0] for x in rr if x[5] == "param"})
            pools.append(dict(pool=d.name, n=len(tasks), gap=len(gg), ids=gg,
                              by_tool=sorted({"%s.%s" % (x[2], x[3]) for x in rr if x[5] == "param"})))
            break
    tot_n = sum(p["n"] for p in pools)
    tot_g = sum(p["gap"] for p in pools)
    withgap = [p for p in pools if p["gap"]]

    main = {k: next((p for p in pools if p["pool"] == k), None)
            for k in ("mc4_exam_v7", "mc4_compute_v1", "mc4_composed_v1")}
    # exam_v7 那 1 道是不是落在条款组里
    et7 = {t["id"]: t for t in tl(B / "mc4_exam_v7" / "tasks.jsonl")}
    exam_gap = main["mc4_exam_v7"]["ids"]
    exam_gap_in_clause = [i for i in exam_gap if CL in et7.get(i, {}).get("input", "")]
    exam_ncl_total = len([i for i in et7 if CL in et7[i]["input"]])
    # 那几道在 exam 的 v6/v7 两臂里是不是也常零
    e6 = json.loads((M / "v6_teacher_rerun_20261103.json").read_text(encoding="utf-8"))
    e7 = json.loads((M / "v7_teacher_deepseek-flash.json").read_text(encoding="utf-8"))
    er6 = {r["id"]: r for r in e6["recs"]}
    er7 = {r["id"]: r for r in e7["recs"]}
    exam_gap_dead = all(not er6[i]["ok"] and not er7[i]["ok"] for i in exam_gap)
    exam_gap_allright = all(er6[i]["ok"] and er7[i]["ok"] for i in exam_gap)

    return dict(
        nc=len(cl), np=len(plain), n=len(t7),
        g=len(gap), pct="%.0f%%" % (100.0 * len(gap) / len(cl)),
        abspct="%.2f%%" % (100.0 * len(gap) / len(t7)),
        eff=len(cl) - len(gap), gap_ids=gap,
        keys=", ".join("`%s.%s`" % k for k in detail),
        nkeys=len(detail), vals=", ".join("`%s`" % v for v in vals),
        quote=QUOTE,
        param_text=mod._param_text(mod.SCHEMAS[mod._tool_of(t7[i0])], "channel"),
        n_pools=len(pools), tot_n=tot_n, tot_g=tot_g,
        tot_pct="%.2f%%" % (100.0 * tot_g / tot_n),
        withgap=withgap,
        exam_n=main["mc4_exam_v7"]["n"], exam_g=main["mc4_exam_v7"]["gap"],
        exam_ids=exam_gap, exam_in_clause=exam_gap_in_clause, exam_ncl_total=exam_ncl_total,
        exam_gap_dead=exam_gap_dead, exam_gap_allright=exam_gap_allright,
        comp_n=main["mc4_compute_v1"]["n"], comp_g=main["mc4_compute_v1"]["gap"],
        comb_n=main["mc4_composed_v1"]["n"], comb_g=main["mc4_composed_v1"]["gap"],
        old_ids=old_ids, new_ids=A0,
    )


def block(m: dict, now: str) -> str:
    assert m["g"] == 15 and m["nc"] == 75 and m["np"] == 213 and m["n"] == 288, m
    assert m["nkeys"] == 1 and m["keys"] == "`search_iwencai.channel`", m["keys"]
    assert m["exam_g"] <= 1 and m["comp_g"] == 0 and m["comb_g"] == 0, (m["exam_g"], m["comp_g"], m["comb_g"])
    # ⭐ 反向对照：那 1 道 exam 缺口题必须**两臂全对**，否则「谓词命中 ≠ 必死」这句要重写
    assert m["exam_gap_allright"], "⛔ exam 那道缺口题不再两臂全对 ⇒ §3 的反向对照不成立，一个字不写"
    assert not m["exam_gap_dead"]

    pool_rows = "\n".join(
        "| `%s` | %d | **%d** | %s |" % (p["pool"], p["n"], p["gap"], ", ".join(p["by_tool"]))
        for p in m["withgap"])

    tpl = (
        "\n" + HEAD + "\n\n"
        "**本节没有跑任何模型**：只读 §10.70 已经落盘的那两份教师工件 + 冻结池的题 + 工具 registry。\n\n"
        "### 1 · 那 15 道是什么\n\n"
        "`contract_v7` 的 «nc» 道处理组里，有 **«g» 道**（**«pct»**）的期望值是 "
        "«keys»，取值 ∈ {«vals»}。\n\n"
        "渲染后的题面里，这个工具只出现一行（本件当场从 `build_prompt()` 的输出里逐字核过）：\n\n"
        "```\n  - «quote»。\n```\n\n"
        "⇒ 模型看得到的词表是 **`研报 / 新闻 / 投资者关系 / 公告`（中文）**，**不是** `report / news / investor / announcement`。\n"
        "而 registry 里**参数级**那条描述才写着：\n\n"
        "```\n  «param_text»\n```\n\n"
        "⭐ `evals/run.py:tools_hint()` **只渲染参数名与函数级描述**，参数级描述被丢掉 —— "
        "这就是 `tools_hint()` 那条老账（[[finagent-tools-hint-drops-param-contracts]]）在本面的**具体金额**。\n\n"
        "### 2 · 它不是新发现，是**旧缺口在新池里原样存在**\n\n"
        "本件把 `_s205d` 那个「题面契约缺口」谓词（三条：期望值不在 `input`、不在**渲染后 prompt**、"
        "但在工具 schema 里；再按 token 住在**参数级**还是**函数级**分层）原样搬过来。\n"
        "自校准 + 反校准（本件当场跑的两条）：\n\n"
        "| 谓词 | 在 `tool_contract_v2` 上 | 说明 |\n|---|---:|---|\n"
        "| `_s205c` 的 `count_family()`（**订正前**） | **«oldn»** 道 | 只查工具文档，不查**渲染后可见性** |\n"
        "| `_s205d`（**订正后**，本节用这把） | **«newn»** 道 | 多一条 `v in build_prompt(t) ⇒ skip` |\n\n"
        "差的那 3 道正是 `tc17/tc18/tc19`（`get_recent_news.category` 的 `policy/company/macro`）：\n"
        "它们住在**函数级**描述里，`tools_hint()` **渲染了** ⇒ ⛔ 不是缺口。\n"
        "⚠ 我第一次搬的是**订正前**那把，自校准当场红 —— 这条留在脚本里当回归锁。\n\n"
        "### 3 · 它在哪些池里，多大\n\n"
        "| 池 | n | 缺口 | 工具.键 |\n|---|---:|---:|---|\n"
        + pool_rows + "\n\n"
        "合计 **«tot_n»** 道题 / **«tot_g»** 道缺口（«tot_pct»），共 «n_pools» 个冻结池。\n\n"
        "⭐⭐ **主判链三面是干净的**：`exam_v7` **«exam_g»/«exam_n»**（«exam_ids»）· "
        "`compute_v1` **«comp_g»/«comp_n»** · `composed_v1` **«comb_g»/«comb_n»**。\n\n"
        "⭐⭐⭐ **而 `exam_v7` 那 «exam_g» 道是个免费的反向对照**：它**谓词命中**（token 不在渲染后 prompt 里，本件核过），"
        "但**它落在条款组里**（该组共 «exam_ncl» 道），而且在 v6/v7 两臂里**都是 3/3 全对**。\n"
        "⇒ **「谓词命中」≠「这道题死了」** —— 模型可以猜中。\n"
        "⚠ 所以本节的「死带」**不是**由谓词推出来的，而是由**「两臂逐条都是 0」这个观察**推出来的（见 §4）。\n"
        "⚠ 连带：§10.68 的 **+1/56** 的有效 n **仍然是 56**，⛔ 本节不改它。\n\n"
        "### 4 · 它对 §10.70 那个 +1 意味着什么 —— **⛔ 不偏净差，但吃掉余量**\n\n"
        "| 量 | 值 |\n|---|---:|\n"
        "| 处理组 | «nc» 道 |\n"
        "| 对照组（题面逐字节相同） | «np» 道，缺口 **0** 道 |\n"
        "| 其中跨臂常量（两臂都 0，本件逐条核过） | **«g» 道** |\n"
        "| **有效 n** | **«eff» 道** |\n"
        "| 绝对读数被压低 | 该面 288 道里 **«abspct»** |\n\n"
        "⭐ **配对 A/B 对跨臂常量完全失明**：它在两臂里是同一个值，配对差里**自动消掉**。\n"
        "⇒ §10.70 的 **+1** 是**无偏**的，但它的**功效**要按 «eff» 而不是 «nc» 算。\n"
        "⚠ 反过来，**任何绝对读数**（「老师在这个池上 53/75 = 71%」）都**被这 «g» 道按比例压低**，"
        "而它们**不是模型能力问题**。\n\n"
        "⚠ ⛔ 本节**不**说这些题「不可能通过」：实测能说的只有「该 token 不在渲染后的 prompt 里」"
        "和「15 道在两臂里都是 0」。**能不能猜中**是推断（准则 08）。\n\n"
        "### 5 · 为什么它连续 5 个版本没被修\n\n"
        "| contract 版本 | `search_iwencai.channel` | `query_index_data.index_code` | 合计 |\n"
        "|---|---:|---:|---:|\n"
        "| v2 | 27 | 2 | 29 |\n"
        "| v3 / v4 / v5 | 15 | 2 | 17 |\n"
        "| **v6 / v7** | **15** | **0** | **15** |\n\n"
        "⭐ v6 的 `MANIFEST.rule` 是「金标含 `index_code` ⇒ 把**指数对照表前置到 input**」——"
        "**这就是修这一类缺口的标准动作**，而它**只作用在 `index_code` 上**（`n_legend_prepended` 10 道，"
        "其中恰好 2 道是缺口题，两版之差 17→15 就是它们）。\n"
        "⇒ 缺口族**不是修不了**，是**修法被写窄了**：同一句「把枚举前置」只覆盖了一个键。\n"
        "⚠ 这是准则 23 的现成样本：**一条修法该用在几个地方，vs 它被用在了几个地方**。\n\n"
        "⚠ 本件**不改冻结件**（`evals/frozen/**` 一个字不动）—— 修复只能等下一次切池。\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    ncl = m["exam_ncl_total"]
    return fill(tpl, {
        "nc": m["nc"], "np": m["np"], "g": m["g"], "pct": m["pct"], "abspct": m["abspct"],
        "eff": m["eff"], "keys": m["keys"], "vals": m["vals"], "quote": m["quote"],
        "param_text": m["param_text"],
        "oldn": len(m["old_ids"]), "newn": len(m["new_ids"]),
        "tot_n": m["tot_n"], "tot_g": m["tot_g"], "tot_pct": m["tot_pct"], "n_pools": m["n_pools"],
        "exam_g": m["exam_g"], "exam_n": m["exam_n"], "exam_ids": ", ".join("`%s`" % x for x in m["exam_ids"]),
        "exam_ncl": ncl,
        "comp_g": m["comp_g"], "comp_n": m["comp_n"], "comb_g": m["comb_g"], "comb_n": m["comb_n"],
        "NOW": now,
    })


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.71") for ln in t.split("\r\n")):
        print("✅ 已有 §10.71 ⇒ 幂等退出")
        return 0
    tail = [ln for ln in t.split("\r\n") if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸② 文末不是预期那一句：%r" % (tail[-1][:60] if tail else "<空稿>"))
        return 2
    m = measure()
    try:
        blk = block(m, now)
    except AssertionError as e:
        print("⛔ 闸 ⇒ 一个字不写：%s" % e)
        return 2
    if PH.search(blk):
        print("⛔ 闸⑥ 块里有占位符残留")
        return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.71")) != 1:
        print("⛔ 闸⑥ 标题不是恰好 1 处")
        return 2
    if (t.count("\n") - t.count("\r\n")) != (out.count("\n") - out.count("\r\n")):
        print("⛔ 闸⑥ 孤立 LF 变了")
        return 2
    b0, b1 = path.read_bytes(), out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑥ 增量不符")
        return 2
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(b1)
    os.replace(tmp, path)
    print("→ 写入 §10.71：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    if "--dry" in sys.argv:
        mm = measure()
        print(json.dumps({k: v for k, v in mm.items() if k not in ("withgap",)}, ensure_ascii=False,
                         indent=2, default=str))
        print("\n--- BLOCK ---\n")
        print(block(mm, now))
        raise SystemExit(0)
    raise SystemExit(run(PAPER, now))
