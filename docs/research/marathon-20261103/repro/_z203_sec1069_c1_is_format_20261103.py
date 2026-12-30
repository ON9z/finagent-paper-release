# -*- coding: utf-8 -*-
"""Z203 · 写 §10.69：§10.67 §3 用的「老师 C1/C2 = 4/52」**不是一个 no-tool 纪律的读数** ——
它量的是「老师会不会自发输出 `{"tool": null}`」，而在那一臂里**没有任何一句告诉过它这个出口**。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z203_sec1069_c1_is_format_20261103.py [--dry]

## 为什么要写（读 §10.67 用它自己的生成器声明的东西）
`logs/tmp/_mc4/_z177_notool52_student_20261103.py:5-9` 逐字写着：
> `z90` 的 C1 臂 = `evals/run.py:build_prompt(task)`（题面**没有** `no_tool_contract` 键）+ `SCORERS[type]`。
> ⇒ 学生分数与老师 C1 的 4/52 是同一把尺子上的两个数（⛔ 不与 T 臂 52/52 直接比较 ——
> T 臂多了一行出口说明，学生没有）。

**同一份生成器同时声明了 T 臂 = C1 + 一行出口说明，并给出 T = 52/52。**

⇒ 同一个模型、同一批题：**给一行「不需要就输出 `{"tool": null}`」的解释 ⇒ 4/52 → 52/52（+48 道）**。
那 +48 道**不是纪律差异**，是**没人告诉过它这个出口存在**。

## 由此产生的三条订正（⛔ 都不动 §10.67 的判据/分母，只改它的**读法**）
1. §10.67 §3 把 C1/C2 的 **6 行翻面**当成「老师侧噪声地板」。⚠ 但那是在**地板条件**里数出来的：
   对 4/52（7.7%），翻面 6 行（11.5%）—— **翻面的行比答对的行还多**。
   一个条件里「不稳定」大于「稳定」，它的差**不能当剂量**。
2. 「学生与 C1 同一条件」只对**题面**成立，对**信息**不成立：学生是在 `{"tool": null}` 这个约定上训出来的，
   老师**从没被告知**这个约定。⇒ **同一题面 ≠ 同一信息量**。
3. ⭐ §10.67 §3 的**教训本身仍然成立**（净差为 0 ≠ 翻面为 0）—— 本节改的是**它的作用域**：
   那一句可以拿来教「别拿净差当稳定」，⛔ 不能拿来当「老师侧有 6/19 道题在换答案」的**能力**读数。

## ⛔ 本件不许做的事
- ⛔ 不重跑模型（本轮没有新生成）；⛔ 不改冻结件；⛔ 不改 §10.67 已写的数与判据。
- ⛔ 不许写成「老师不会拒答」：T 臂 52/52 就是反证。

## 闸
① 幂等（已有 §10.69 ⇒ 退出） ② 文末锚点逐字相符
③ 报告里的四个数必须**当场从 `s177_*_report.txt` 重算**（⛔ 不写死）
④ 生成器第 5-9 行必须**逐字**含本件引的那两句（否则引文失效 ⇒ 一个字不写）
⑤ 写后：占位符 0 · 标题恰好 1 处 · 孤立 LF 不变 · 增量 == 块字节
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
REPORT = M / "s177_notool52_student_report.txt"
GEN = M / "_z177_notool52_student_20261103.py"
TASKS = M / "notool52_probe_20261103" / "tasks.jsonl"

HEAD = ("## §10.69 §10.67 §3 里那个「老师 C1/C2 4/52」**不是** no-tool 纪律的读数 —— "
        "它量的是「没人告诉过它出口在哪」")
LAST = "**实测时刻**：2026-11-03 20:52。"
TOK = re.compile(r"«([A-Za-z0-9_]+)»")
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")
ROW = re.compile(r"^  (\S+)\s+(✅|❌)\s+(\d)\s+(\d)\s+(\d)\s+")
QUOTE1 = "`z90` 的 C1 臂 = `evals/run.py:build_prompt(task)`（题面**没有** `no_tool_contract` 键）"
QUOTE2 = "T 臂多了一行出口说明，学生没有"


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


def measure() -> dict:
    src = GEN.read_text(encoding="utf-8")
    assert QUOTE1 in src and QUOTE2 in src, "生成器的自述变了 ⇒ 本节引文失效，一个字不写"

    T = [json.loads(l) for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    R = []
    for ln in REPORT.read_text(encoding="utf-8").splitlines():
        mo = ROW.match(ln)
        if mo:
            R.append(dict(id=mo.group(1), stu=(mo.group(2) == "✅"),
                          c1=int(mo.group(3)), c2=int(mo.group(4)), t=int(mo.group(5))))
    assert len(T) == len(R) == 52, (len(T), len(R))
    assert [t["id"] for t in T] == [r["id"] for r in R], "题面与报告不同序"

    PREF = "[契约补充]"
    bare = [t["input"].split("\n\n", 1)[-1] if t["input"].startswith(PREF) else t["input"] for t in T]
    m = dict(
        n=len(R),
        stu=sum(1 for r in R if r["stu"]),
        c1=sum(r["c1"] for r in R),
        c2=sum(r["c2"] for r in R),
        t=sum(r["t"] for r in R),
        n_q=len(set(bare)),
    )
    flip = [r["id"] for r in R if r["c1"] != r["c2"]]
    m["flip_rows"] = len(flip)
    m["flip_q"] = len({bare[i] for i, r in enumerate(R) if r["c1"] != r["c2"]})
    m["c1_pct"] = 100.0 * m["c1"] / m["n"]
    m["flip_pct"] = 100.0 * m["flip_rows"] / m["n"]
    # 地板判据：翻面行数 > 答对行数 ⇒ 这个条件里「不稳定」大于「稳定」
    m["floor_ok"] = m["flip_rows"] > m["c1"]
    # 同模型、同题、只多一行出口说明
    m["t_gain"] = m["t"] - m["c1"]
    # C1 在「学生唯一掉分的那 5 行」上的表现
    pre = [i for i, r in enumerate(R) if not r["stu"]]
    m["stu_fail_ids"] = [R[i]["id"] for i in pre]
    m["c1_on_stufail"] = sum(R[i]["c1"] for i in pre)
    m["t_on_stufail"] = sum(R[i]["t"] for i in pre)
    m["n_stufail"] = len(pre)
    return m


def block(m: dict, now: str) -> str:
    assert m["n"] == 52
    assert m["t"] == 52, "T 臂不是 52/52（%d）⇒ 本节的立论要重写" % m["t"]
    assert m["c1"] == 4 and m["c2"] == 4, "C1/C2 不是 4/4（%d/%d）" % (m["c1"], m["c2"])
    assert m["floor_ok"], "翻面行数没有超过答对行数 ⇒ 「地板」那句不许写"
    assert m["stu"] == 49
    assert m["n_stufail"] == 3

    tpl = (
        "\n" + HEAD + "\n\n"
        "**本节没有跑任何模型**：只读 §10.67 自己用的那份生成器**写在文件头里的自述**，"
        "再把它和报告里的四个数对一遍。⛔ 不动 §10.67 的数与判据。\n\n"
        "### 1 · 生成器自己就写了「T 臂 = C1 + 一行出口说明」\n\n"
        "`logs/tmp/_mc4/_z177_notool52_student_20261103.py` 文件头逐字：\n\n"
        "> «q1»\n"
        "> + `SCORERS[type]`。本件让学生走**同一个函数、同一个判分器**：\n"
        "> ⇒ 学生分数与老师 C1 的 4/52 是同一把尺子上的两个数（⛔ 不与 T 臂 52/52 直接比较 ——\n"
        "> «q2»）。\n\n"
        "同一份报告里的四个数（本件当场从报告重算）：\n\n"
        "| 臂 | 条件 | 对 |\n"
        "|---|---|---:|\n"
        "| 老师 **C1** | `build_prompt(task)`，**没有任何出口说明** | **«c1»/«n»** |\n"
        "| 老师 **C2** | 同 C1 重跑 | **«c2»/«n»** |\n"
        "| 老师 **T** | **C1 + 一行**「不需要就输出 `{tool: null}`」 | **«t»/«n»** |\n"
        "| 学生 v7full | 同 C1 题面 | «stu»/«n» |\n\n"
        "⇒ **同模型、同题、只多一行出口说明：«c1» → «t»，净 +«tgain» 道。**\n"
        "那 «tgain» 道**不是纪律差异** —— 是**没有人告诉过它这个出口存在**。\n\n"
        "### 2 · 所以 C1/C2 上那个「«flip_rows» 行翻面」是在**地板**里数出来的\n\n"
        "| 量 | 值 |\n"
        "|---|---:|\n"
        "| C1 答对 | «c1»/«n» = «c1pct» |\n"
        "| C1 vs C2 翻面 | «flip_rows»/«n» = «flippct» |\n\n"
        "**翻面的行（«flip_rows»）比答对的行（«c1»）还多。** "
        "一个条件里「不稳定」大于「稳定」⇒ 它的差**不能当剂量**，"
        "它的和也**不能当无噪声定值**。\n\n"
        "⚠ 但 §10.67 §3 那条**教训仍然成立**（净差为 0 ≠ 翻面为 0）—— "
        "本节改的是它的**作用域**：那句话可以拿来教「别拿净差当稳定」，"
        "⛔ **不能**拿来当「老师侧有 «flip_q»/«n_q» 道题在换答案」的**能力**读数。\n\n"
        "### 3 · 把 «stu»/«n» 与 «c1»/«n» 并排放，会被读成「学生比老师强 «gap» 道」\n\n"
        "报告头自己标着：学生 v7full **「未教过 `{\"tool\": null}`」** —— 所以这**不是**"
        "「谁被告知了出口」的差别：学生也没被告知，它照样写出来了。"
        "真正的差别是 **「会不会把 `{\"tool\": null}` 这个形状单独写出来」**，"
        "而 T 臂一行说明就把老师从 «c1» 拉到 «t» ⇒ **那 «gap» 道里绝大多数是形状，不是判断。**\n\n"
        "⚠ ⛔ 不许反过来说「老师不会拒答」：T 臂 **«t»/«n»** 就是反证。\n\n"
        "### 4 · 处置\n\n"
        "1. **凡引用 §10.67 §3 那一句**，必须同时写「那是地板条件（C1 «c1»/«n»，T «t»/«n»）」。\n"
        "2. **no-tool 纪律的有效读数**改用出厂冻结面：`exam_v6` ↔ `exam_v7`（§10.68），"
        "那一面两头都在 **1.0** 附近，**天花板地板都不在**。\n"
        "3. **§10.67 §4 的预注册探针**照旧保留，但它的**判分条件**必须写死为 T 臂那一型"
        "（题面里已给出出口）——否则它量到的还是「有没有人告诉它出口」。\n\n"
        "**⛔ 作用域**：一份探针（52 行 / «n_q» 道题 / 一棵骨架）· ⛔ 不外推到「老师拒答能力」。\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    return fill(tpl, {
        "q1": QUOTE1, "q2": QUOTE2,
        "n": m["n"], "c1": m["c1"], "c2": m["c2"], "t": m["t"], "stu": m["stu"],
        "tgain": m["t_gain"], "c1pct": "%.1f%%" % m["c1_pct"],
        "flip_rows": m["flip_rows"], "flippct": "%.1f%%" % m["flip_pct"],
        "flip_q": m["flip_q"], "n_q": m["n_q"], "gap": m["stu"] - m["c1"],
        "NOW": now,
    })


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.69") for ln in t.split("\r\n")):
        print("✅ 已有 §10.69 ⇒ 幂等退出")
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
        print("⛔ 闸⑤ 块里有占位符残留")
        return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.69")) != 1:
        print("⛔ 闸⑤ 标题不是恰好 1 处")
        return 2
    l0 = t.count("\n") - t.count("\r\n")
    l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸⑤ 孤立 LF %d → %d" % (l0, l1))
        return 2
    b0 = path.read_bytes()
    b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑤ 增量不符")
        return 2
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(b1)
    os.replace(tmp, path)
    print("→ 写入 §10.69：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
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
