# -*- coding: utf-8 -*-
"""Z210 · 写 §10.72：同一个 `(search_iwencai, channel)` 上躺着**两个方向相反、互不相交**的缺口桶。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z210_sec1072_two_buckets_20261103.py [--dry]

## 为什么写这一节
- §10.48（`_z118`）把 `search_iwencai.channel` 登记成 **17 题 / 10 distinct**，归因写的是
  **「金标错（`ir`/中文不在自述域）」**。
- §10.71（本窗口）在 `contract_v7` 上量到 **15 题**，归因写的是 **「金标合法、题面缺」**。

两个数都叫 channel，两个都叫「缺陷」，**归因却相反**。若以后有人把它们并成一个桶，
就会得出「channel 有 32 道问题」这种**两个集合各说各话**的合计。

本节证明它们**按定义就不相交**：
> §10.48 的谓词 = 「**没有任何一个**可接受值落在工具自述域内」⇒ 该题的可接受值**全在域外**。
> §10.71 的谓词 = 「可接受值**在**域内、但**不在**渲染后的题面里」⇒ 该题的值**全在域内**。
> ⇒ 同一道题**不可能**同时满足两者。⛔ 不相交不是巧合，是谓词形状决定的。

## 闸
① 幂等 ② 文末锚点
③ **重跑 `_z118`**（不是转述它的输出）：解析出 channel 桶的行数/去重数/**值分布**
④ 该值分布里的**每一个**取值都必须**不在**工具自述域内（这是「金标错」的定义）
⑤ §10.71 那 15 道的取值必须**全部在**域内、且**不在**渲染后 prompt 里
⑥ 写后：占位符 0 · 标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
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
import subprocess
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
M = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
PY = sys.executable
CL = "[契约补充]"
DOMAIN = {"news", "report", "investor", "announcement"}      # registry.py:133（§10.48 自己引的那一处）

HEAD = ("## §10.72 【同一个参数上有两个**方向相反**的缺口桶】§10.48 的 channel «a_defect» 行（金标**在域外**）"
        "与 §10.71 的 «b_n» 道（金标**在域内、题面缺**）**不相交**，⛔ 不许相加")
LAST = "**实测时刻**：2026-11-03 21:08。"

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


def measure() -> dict:
    # ── ③ 重跑 `_z118`（⛔ 不转述），解析 channel 桶
    cp = subprocess.run([PY, "-X", "utf8", str(M / "_z118_param_domain_census_20261103.py")],
                        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    out = cp.stdout or ""
    assert cp.returncode == 0, "⛔ `_z118` 重跑失败 rc=%d：%s" % (cp.returncode, (cp.stderr or "")[-300:])

    mline = re.search(r"^search_iwencai\.channel\s+(\d+)\s+(\d+)\s*$", out, re.M)
    assert mline, "⛔ 解析不到 `_z118` 的 channel 桶那一行（它改了输出格式 ⇒ 本节一个字不写）"
    a_rows, a_defect = int(mline.group(1)), int(mline.group(2))

    dline = re.search(r"search_iwencai\.channel → (\d+) 题（distinct id (\d+)）", out)
    assert dline, "⛔ 解析不到 channel 的 distinct 那一行"
    a_def2, a_distinct = int(dline.group(1)), int(dline.group(2))
    assert a_def2 == a_defect, "⛔ 两处 channel 缺陷数不一致（%d vs %d）" % (a_defect, a_def2)

    vline = re.search(r"值分布（前 10）：(\{[^\n]*\})", out[out.index("search_iwencai.channel →"):])
    assert vline, "⛔ 解析不到 channel 的值分布"
    a_vals = eval(vline.group(1))                                  # noqa: S307 — 本仓自己打印的 dict 字面量
    assert isinstance(a_vals, dict) and a_vals

    # ── ④ 「金标错」的定义：所有取值都在域外
    outside = sorted(v for v in a_vals if v not in DOMAIN)
    inside = sorted(v for v in a_vals if v in DOMAIN)
    assert not inside, "⛔ §10.48 那个桶里出现了**域内**取值 %s ⇒ 两个桶不再按定义不相交，本节立论要重写" % inside

    # ── ⑤ §10.71 那 15 道：取值全在域内、且不在渲染后 prompt 里
    spec = importlib.util.spec_from_file_location("_z206", M / "_z206_cf67_census_20261103.py")
    Z = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(Z)
    mod = Z.load_mod()
    A0 = sorted({r[0] for r in Z.census(mod, mod.TASKS) if r[5] == "param"})
    assert A0 == Z.EXPECT, "⛔ 自校准不过：%s" % A0

    t7 = {t["id"]: t for t in tl(M / "_derived_cf7" / "tasks.jsonl")}
    rows = [r for r in Z.census(mod, list(t7.values())) if r[5] == "param"]
    b_ids = sorted({r[0] for r in rows})
    b_vals = sorted({r[4] for r in rows})
    assert all(v in DOMAIN for v in b_vals), "⛔ §10.71 那批里出现了域外取值 %s" % [v for v in b_vals if v not in DOMAIN]
    # 逐条：值在渲染后 prompt 里不可见
    for r in rows:
        assert r[4] not in mod.build_prompt(t7[r[0]]), "⛔ %s 的期望值居然在 prompt 里可见" % r[0]

    return dict(a_rows=a_rows, a_defect=a_defect, a_distinct=a_distinct,
                a_vals=a_vals, a_outside=outside,
                b_n=len(b_ids), b_vals=b_vals, b_ids=b_ids,
                dom=", ".join("`%s`" % v for v in sorted(DOMAIN)),
                a_valstr=", ".join("`%s`×%d" % (k, v) for k, v in
                                   sorted(a_vals.items(), key=lambda kv: -kv[1])),
                b_valstr=", ".join("`%s`" % v for v in b_vals))


def block(m: dict, now: str) -> str:
    assert m["a_defect"] == 17 and m["a_distinct"] == 10, (m["a_defect"], m["a_distinct"])
    assert m["b_n"] == 15 and m["b_vals"] == ["announcement", "investor", "report"], (m["b_n"], m["b_vals"])

    tpl = (
        "\n" + HEAD + "\n\n"
        "**本节没有跑任何模型**：重跑一次 §10.48 的静态普查（`_z118`），再把 §10.71 的命中集拿出来并排。\n\n"
        "### 1 · 两个桶长什么样\n\n"
        "| 桶 | 出处 | 谓词 | 命中 | 取值 | 归因 |\n"
        "|---|---|---|---:|---|---|\n"
        "| **A** | §10.48（`_z118`，64 个 jsonl） | 可接受值**全都**不在工具自述域内 | **«a_defect»** 行 / «a_distinct» distinct（该参数被判过的分母 = «a_rows» 行） | «a_valstr» | **金标错** |\n"
        "| **B** | §10.71（`contract_v7`） | 可接受值**在**域内，但**不在渲染后的题面里** | **«b_n»** 行（池分母 = 288） | «b_valstr» | **题面缺** |\n\n"
        "工具自述域（`registry.py:133`，本节用它当唯一权威）：{«dom»}。\n\n"
        "### 2 · 为什么它们**按定义**就不相交\n\n"
        "> A 的判据要求：该题**没有任何一个**可接受值落在域内 ⇒ 它的可接受值集 **⊆ 域外**。\n"
        "> B 的判据要求：该题的期望值 **∈ 域内**（且不在题面）。\n"
        "> ⇒ 同一个可接受值集**不可能**同时「全在域外」和「含域内值」。\n\n"
        "⭐ 这不是巧合，是**谓词形状**决定的。本件把它当闸跑：\n"
        "- 闸④：A 桶的值分布里**必须一个本节视为『域内』的值都没有** —— ⚠ 这条**不是恒真**：\n"
        "  `_z118` 用的是它**自己**从工具 schema 里抽出来的 `dom`，本节用的是**硬编码**的 4 个词。\n"
        "  两者若不同，A 桶里就会冒出本节算作域内的值 ⇒ 闸红。⭐ 所以这道闸真正证明的是\n"
        "  **两把尺子的域是同一个域**，⛔ 不是「重新发现金标在域外」（那是 A 谓词的定义，属于恒真那一类）。\n"
        "  （实测：«a_valstr» ⇒ 本节视角下全在域外 ✓）\n"
        "- 闸⑤：B 桶的 «b_n» 道**必须全部在域内**、且逐条在渲染后 prompt 里**不可见**（实测 ✓）\n\n"
        "### 3 · ⛔ 所以「channel 有 «sum» 道问题」是**假的合计**\n\n"
        "两桶相加 = **«a_defect» + «b_n» = «sum»**，但这个数**没有任何含义**：\n"
        "它是两个**不同谓词**在两个**不同池**上的命中数之和（A 在 64 个 jsonl 上、含 exam_v3；B 在 `contract_v7` 一个池上）。\n"
        "⚠ 这正是 [[work-style-table-columns-must-share-one-universe]]：同一张表里两列来自**两个集合**，并排放就凭空造出净差。\n\n"
        "### 4 · 为什么必须分开 —— 处置动作**相反**\n\n"
        "| 桶 | 该改什么 | 该改哪里 |\n"
        "|---|---|---|\n"
        "| **A**（金标错） | 把金标改成工具能服务的值 | 冻结集 ⇒ ⛔ 不能事后改，只能记进台账并**同时报两个读数** |\n"
        "| **B**（题面缺） | 把枚举**前置进题面** | 下一次切池（v6 对 `index_code` 就是这么修的：`n_legend_prepended` 10 道） |\n\n"
        "⚠ 若把 B 当成 A 去修（改金标），就会把 `report` 改成 `研报` —— 那等于**换成一个工具域外的值**，\n"
        "**把 B 桶修成 A 桶**。⛔ 这是本节最想拦住的那一脚。\n\n"
        "### 5 · 作用域\n\n"
        "· A 桶是 §10.48 的读数，本节**只重跑、不改它**（`_z118` rc=0；它自己的 industry 正控 —— 11 个 distinct —— 仍是绿的）。\n"
        "· B 桶只在 `contract_v7` 上量过（§10.71）；⛔ 不许把它当成「全仓 15 道」。\n"
        "· ⛔ 两个桶都**不从分母里删**（冻结集红线）。\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    return fill(tpl, {
        "a_defect": m["a_defect"], "a_distinct": m["a_distinct"], "a_rows": m["a_rows"],
        "a_valstr": m["a_valstr"], "b_n": m["b_n"], "b_valstr": m["b_valstr"], "dom": m["dom"],
        "sum": m["a_defect"] + m["b_n"], "NOW": now,
    })


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.72") for ln in t.split("\r\n")):
        print("✅ 已有 §10.72 ⇒ 幂等退出")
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
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.72")) != 1:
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
    print("→ 写入 §10.72：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    if "--dry" in sys.argv:
        mm = measure()
        print(json.dumps({k: v for k, v in mm.items() if k != "b_ids"}, ensure_ascii=False, indent=2, default=str))
        print("\n--- BLOCK ---\n")
        print(block(mm, now))
        raise SystemExit(0)
    raise SystemExit(run(PAPER, now))
