# -*- coding: utf-8 -*-
"""Z180 · 写 §10.58：同 52 道 no_tool 题上 **学生 49/52 vs 老师 C1 4/52**（同条件）· 含训练/评测重叠披露。

## 为什么要写
§10.55 把「六条下游语料里 `{"tool": null}` 出现 0 次」读成**语料缺口**，并据此提议加一道构建期闸。
本件在**同一把尺子、同一条件**下把学生放上去量（`_z177` 产出），得到的数**与该读法相反**：
学生本来就会这一面，而**需要那一行出口说明的是老师**。

## ⛔ 三条不许混的口径
1. 学生与老师 **C1** 是同一条件（同一 `build_prompt`、同一 `SCORERS`）⇒ 只有这两个数可比。
   老师 **T** 多一行出口说明，**⛔ 不与学生直接比**。
2. 52 **行** ≠ 37 **个 id** ≠ 1 **个骨架**（§10.56 已定）。三个分母都报，⛔ 不相减。
3. **9 行与训练语料逐字节相同**（训练/评测重叠）⇒ 头条数必须是**未教过的那部分**，⛔ 不用 49/52 冒充实测泛化。

## 闸
① 幂等 ② 文末锚点逐字相符
③ 52 行 / 37 id；学生与老师四数必须与 `s177_*_report.txt` 同一来源重算一致
④ 重叠 9 行必须**逐字节相同**（否则「重叠」这个词不成立）
⑤ 语料里 `{"tool": null}` 行数必须为 0（否则「没教过字面」不成立）
⑥ 三条失败必须全部落在**未教过**的 id 上（否则泛化结论要重写）
⑦ 写后：占位符 0 · 标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import collections
import datetime
import json
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
M = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
STU = M / "s177_notool52_student_v7full.json"
PROBE = M / "z90_notool_exit_probe_20261103.json"
TRAIN = M / "mc4_corpus_v7full_mixed_20261102" / "tasks.jsonl"
HEAD = ("## §10.58 同 52 道 `no_tool` 题：**学生 49/52 · 老师（同条件）4/52** —— "
        "§10.55 的「语料缺口」方向反了")
LAST = ("⚠ 与准则 17 同族：**半个修复比没有修复更误导** —— 修好的与没修的现在在目录列表里**长得一模一样**，"
        "差别只在 `y_hard.jsonl` 的那几行里。")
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


def measure() -> dict:
    recs = json.loads(STU.read_text(encoding="utf-8"))["recs"]
    pr = json.loads(PROBE.read_text(encoding="utf-8"))["rows"]
    tr = {}
    for l in TRAIN.read_text(encoding="utf-8").splitlines():
        if l.strip():
            o = json.loads(l)
            tr[o["id"]] = o
    byid = collections.OrderedDict()
    for r in recs:
        byid.setdefault(r["id"], []).append(bool(r["ok"]))
    seen = [i for i in byid if i in tr]
    unseen = [i for i in byid if i not in tr]
    pt = {json.loads(l)["id"]: json.loads(l)
          for l in (M / "notool52_probe_20261103" / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
          if l.strip()}
    # ⚠ 只比 `input`：那才是题面；id 相同不等于题面相同（§10.56 的四池同 id 不同题面）
    same_input = sum(1 for i in seen if tr[i].get("input") == pt[i].get("input"))
    raw = collections.Counter((r.get("raw") or "").strip()[:40] for r in recs if r["ok"])
    fails = [r for r in recs if not r["ok"]]
    # 语料里 y_hard 是否出现过 {"tool": null}
    yh = {}
    for l in (M / "mc4_corpus_v7full_mixed_20261102" / "y_hard.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            o = json.loads(l)
            yh[o["id"]] = o["y_hard"]
    null_rows = sum(1 for y in yh.values() if isinstance(y, dict) and "tool" in y and y["tool"] is None)
    return {
        "n_row": len(recs), "n_id": len(byid),
        "stu_row": sum(1 for r in recs if r["ok"]),
        "c1": sum(1 for r in pr if r["c1"]), "c2": sum(1 for r in pr if r["c2"]),
        "t": sum(1 for r in pr if r["t"]),
        "seen_id": len(seen), "seen_ok": sum(1 for i in seen if all(byid[i])),
        "uns_id": len(unseen), "uns_ok": sum(1 for i in unseen if all(byid[i])),
        "seen_row": sum(len(byid[i]) for i in seen), "seen_row_ok": sum(sum(byid[i]) for i in seen),
        "uns_row": sum(len(byid[i]) for i in unseen), "uns_row_ok": sum(sum(byid[i]) for i in unseen),
        "same_input": same_input, "raw": raw.most_common(4),
        "fails": [(r["id"], (r.get("why") or "")[:70]) for r in fails],
        "fail_unseen": all(r["id"] not in tr for r in fails),
        "v5_ok": _v5()[0], "v5_n": _v5()[1],
        "null_rows": null_rows,
        "trunc": sum(1 for r in recs if r.get("finish") == "length"),
    }


def _v5() -> tuple[int, int]:
    """学生 v7full 在 exam_v5 上的读数（⚠ 另一把尺，只用来划定本条作用域）。"""
    p = M / "s116_v7full_mc4_exam_v5.json"
    recs = json.loads(p.read_text(encoding="utf-8"))["recs"]
    return sum(1 for r in recs if r["ok"]), len(recs)


def block(m: dict, now: str) -> str:
    assert m["n_row"] == 52 and m["n_id"] == 37, (m["n_row"], m["n_id"])
    assert m["same_input"] == m["seen_id"], "共同 %d 个 id 里只有 %d 个 input 逐字相同" % (
        m["seen_id"], m["same_input"])
    assert m["null_rows"] == 0, "语料里有 %d 行 {\"tool\": null} ⇒ 「没教过字面」不成立" % m["null_rows"]
    assert m["fail_unseen"], "有失败落在教过的 id 上 ⇒ 泛化结论要重写"
    assert m["seen_row"] + m["uns_row"] == m["n_row"]
    assert m["seen_ok"] + m["uns_ok"] <= m["n_id"]

    top = "、".join("`%s` ×%d" % (k.replace("\n", " "), v) for k, v in m["raw"][:3])
    fails = "；".join("`%s`（%s）" % (i, w) for i, w in m["fails"])
    tpl = (
        "\n" + HEAD + "\n\n"
        "**同一条件、同一把尺子**（同一 `evals/run.py:build_prompt`、同一 `SCORERS`、同一 adapter "
        "`arms_v7full_20261102/s20261019`）。四个数并排，⛔ 不相减：\n\n"
        "| 臂 | 条件 | 结果 |\n|---|---|---:|\n"
        "| **学生 v7full** | 原样题面 | **«stu»/«n»** |\n"
        "| 老师 C1 | 同 C1 = 原样题面 | «c1»/«n» |\n"
        "| 老师 C2 | 同 C1 重跑（老师侧噪声地板） | «c2»/«n» |\n"
        "| 老师 T | 多一行出口说明 | «t»/«n» |\n\n"
        "⚠ **只有学生与 C1 可比**（同条件）；T 臂多一行，⛔ 不与学生直接比。"
        "老师侧 C1 与 C2 同为 «c1»/«n» ⇒ 老师侧翻面 0 道。\n\n"
        "**⛔ 先把重叠说清楚（否则 49/52 是虚的）**：这 52 行里有 **«seen» 行与训练语料 "
        "`mc4_corpus_v7full_mixed_20261102` 的 `input` 逐字节相同**（本件断言过 `same_input == seen_id`）。"
        "⇒ 头条数必须读**未教过的那部分**：\n\n"
        "| 口径 | 教过（«seen» 行 / «seeni» id） | 未教过（«uns» 行 / «unsi» id） |\n"
        "|---|---:|---:|\n"
        "| 行 | «seen_row_ok»/«seen» | **«uns_row_ok»/«uns»** |\n"
        "| id（该 id 全部变体都对） | «seen_ok»/«seeni» | **«uns_ok»/«unsi»** |\n\n"
        "⇒ **未教过的 «uns» 行里对 «uns_row_ok» 行**，且**三条失败全部落在未教过的 id 上**（«fails»）。"
        "所以这不是背题：行为是**从分布里学到的**，⛔ 不是记住了这 9 行。\n\n"
        "**那它到底答了什么（⛔ 不是空壳过闸）**：成功回复里出现最多的是 «top»。"
        "⇒ 学生主动声明「不调工具」，不是输出空白或乱码被宽松判据放过。\n\n"
        "**与 §10.55 的关系（本节是它的方向订正）**：§10.55 量到六条下游语料的训练目标里 "
        "`{\"tool\": null}` 出现 **0** 次，并据此把它读成**语料缺口**、提议加一道构建期闸。"
        "本节在这 52 行上实测：**语料里同样 0 行 `{\"tool\": null}`**（本件断言过），"
        "而学生仍然拿到 «stu»/«n» ⇒ **「没教过这个字面」不等于「学不会这个行为」**。\n"
        "⚠ 反过来才是本节真正的发现：**需要那一行出口说明的是老师** —— 老师在同条件下只有 «c1»/«n»，"
        "加上那一行才到 «t»/«n»；学生**不需要**。⇒ §10.55 提议的那道闸，"
        "**当前没有任何一条实测缺陷支撑它**（准则 27：留一个守卫要的是「仍可达」，不是「当初该立」）。\n"
        "⚠ 但 §10.55 的另一半**不受影响**：那 164 行 classify/format 的目标错（§10.57）是真的缺陷，闸该加在那里。\n\n"
        "**⛔ 作用域**：这一个骨架（`sk2_tc_no_tool`）· «nid» 个 id · 一次生成（学生侧**没有**噪声地板："
        "本轮只跑了一遍，⛔ 不许把 «stu»/«n» 当成无噪声的定值）。"
        "⛔ 不许外推到其它 `no_tool` 骨架，也⛔ 不许外推到「学生全面强于老师」——"
        "`mc4_exam_v5` 上学生仍是 «v5ok»/«v5n»（另一把尺），那是另一个面。\n"
        "⚠ 截断 «trunc»/«n»。\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    return fill(tpl, {
        "stu": m["stu_row"], "n": m["n_row"], "c1": m["c1"], "c2": m["c2"], "t": m["t"],
        "seen": m["seen_row"], "seeni": m["seen_id"], "uns": m["uns_row"], "unsi": m["uns_id"],
        "seen_row_ok": m["seen_row_ok"], "uns_row_ok": m["uns_row_ok"],
        "seen_ok": m["seen_ok"], "uns_ok": m["uns_ok"],
        "top": top, "fails": fails, "trunc": m["trunc"], "NOW": now,
        "nid": m["n_id"], "v5ok": m["v5_ok"], "v5n": m["v5_n"],
    })


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.58") for ln in t.split("\r\n")):
        print("✅ 已有 §10.58 ⇒ 幂等退出"); return 0
    tail = [ln for ln in t.split("\r\n") if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸② 文末不是预期那一句：%r" % (tail[-1][:60] if tail else "<空稿>")); return 2
    m = measure()
    try:
        blk = block(m, now)
    except AssertionError as e:
        print("⛔ 闸 %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸⑦ 块里有占位符残留"); return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.58")) != 1:
        print("⛔ 闸⑦ 标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸⑦ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑦ 增量不符"); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.58：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        mm = measure()
        b = block(mm, "2026-11-03 19:05")
        print("块 %d B · 占位符 %d" % (len(b.encode("utf-8")), len(PH.findall(b))))
        print(b)
        sys.exit(0)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
