# -*- coding: utf-8 -*-
"""Z186 · 写 §10.62：K01 成本族有 **1/120** 道，金标坐在一个**由两次题面没写的抹零造出来的平局**上。

## 测出来的东西（全部现算，⛔ 不引用 `_z57`/`_z185` 的打印行）
`v7_k01_T_00_018`：题面契约说「[输出契约] 四舍五入保留 2 位小数」，
⇒ 字面读法 = 全程精确、只在最后抹一次 ⇒ **10.03495464… → 10.03**。
金标 = **10.04**。差的那一分钱来自生成器流程里的**两次未声明的抹零**：
① 买入佣金 `q2(成交额 × 0.03%)` ② 卖出减仓额 `q2(卖出前每股成本 × 股数)`。
实测 2×2：**单独做任一次都不翻（nR=Rn=10.03）**，**只有两次都做**才落在**恰好 10.0350** 这个平局上，
再 HALF_UP ⇒ 10.04。

## 作用域（这一段是本节的核心，⛔ 不是脚注）
冻结尺 `mc4_exam_v5` 的 K01 族 **36/36 两种读法都一样** ⇒ **任何已发表的读数都不受影响**。
所以这不是「尺子坏了」，是「训练语料里有一道题在教一个题面没写的约定」。

## 闸
① `_z185` 的 `parse()/run()` 必须能被本件直接复用（准则 32：量到的那一份 = 写下的那一份）
② 全族 120 道：契约读法命中 119、生成器读法命中 120、单独任一次抹零命中 119
③ 歧义题**恰好 1 道**且 == `v7_k01_T_00_018`
④ 该题的**原始值**必须逐字是 `10.0349546…` 与 `10.035`（⛔ 不许只说「差了 0.01」）
⑤ exam_v5 36 道：两种读法**都是 36/36**，歧义 0
⑥ 写后：占位符 0 · 标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import os
import pathlib
import re
import sys
from decimal import Decimal as D

sys.stdout.reconfigure(encoding="utf-8")
REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
M = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
CORPUS = {"训练语料 v8proc": M / "mc4_corpus_v8proc_20261103/tasks.jsonl",
          "冻结尺 mc4_exam_v5": REPO / "evals/frozen/mc4_exam_v5/tasks.jsonl"}
HEAD = ("## §10.62 K01 成本族：金标坐在**两次题面没写的抹零**造出的一个平局上"
        " —— 1/120 道，而冻结尺 **36/36 干净**")
LAST = ("**实测时刻**：2026-11-03 19:13。")
AMB_ID = "v7_k01_T_00_018"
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
    assert not TOK.findall(out), TOK.findall(out)
    assert set(kw) == seen, "键不对齐：多 %s 少 %s" % (set(kw) - seen, seen - set(kw))
    return out


def _z185():
    spec = importlib.util.spec_from_file_location(
        "_z185", str(M / "_z185_k01_gold_recompute_20261103.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def measure() -> dict:
    z = _z185()
    rep = {}
    for name, path in CORPUS.items():
        ts = [o for o in (json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip())
              if str(o.get("sub_axis", "")).startswith("K01")]
        rows = []
        for t in ts:
            tr = z.parse(t["input"])
            gold = t["criteria"]["fields"]["answer"]
            v = {m: str(z.run(tr, m)) for m in z.MODES}
            rows.append({"id": t["id"], "gold": gold, "v": v,
                         "hit": [m for m in z.MODES if v[m] == gold],
                         "amb": v["nn"] != v["RR"]})
        rep[name] = rows
    # ④ 那一题的原始值（同一条通路，只是最后不抹）
    gold_t = next(t for t in (json.loads(x) for x in CORPUS["训练语料 v8proc"].read_text(
        encoding="utf-8").splitlines() if x.strip()) if t.get("id") == AMB_ID)
    tr = z.parse(gold_t["input"])
    raw = {m: str(z.run(tr, m, final=False)) for m in ("nn", "nR", "Rn", "RR")}
    # ⚠ 处置理由要**量**出来，⛔ 不凭「我记得它在训练」
    arms = sorted(p.name for p in (M / "_arms_7b").glob("*v8*"))
    drv = {}
    for tag, f in (("v8proc", "_z64_v8proc_driver.log"), ("v8len", "_z70_v8len_driver.log")):
        p = M / f
        last = [x for x in p.read_text(encoding="utf-8", errors="replace").splitlines() if x.strip()]
        drv[tag] = last[-1][:120] if last else ""
    return {"rep": rep, "raw": raw, "v8_arms": arms, "drv": drv, "n_trade": len(tr)}


def block(m: dict, now: str) -> str:
    a = m["rep"]["训练语料 v8proc"]
    b = m["rep"]["冻结尺 mc4_exam_v5"]
    ca = {k: sum(1 for r in a if k in r["hit"]) for k in ("nn", "nR", "Rn", "RR")}
    cb = {k: sum(1 for r in b if k in r["hit"]) for k in ("nn", "nR", "Rn", "RR")}
    amb = [r for r in a if r["amb"]]
    assert len(amb) == 1 and amb[0]["id"] == AMB_ID, "⛔ 闸③ 歧义题不是恰好那一道：%s" % [r["id"] for r in amb]
    assert ca == {"nn": 119, "nR": 119, "Rn": 119, "RR": 120}, "⛔ 闸② 全族命中数变了：%s" % ca
    assert amb[0]["hit"] == ["RR"], "⛔ 该题金标不是只被生成器读法命中：%s" % amb[0]["hit"]
    assert not [r for r in b if r["amb"]], "⛔ 闸⑤ 冻结尺里出现了歧义题"
    assert cb == {"nn": 36, "nR": 36, "Rn": 36, "RR": 36}, "⛔ 闸⑤ exam_v5 命中数变了：%s" % cb
    rn, rr = D(m["raw"]["nn"]), D(m["raw"]["RR"])
    assert str(rn).startswith("10.03495464102564"), "⛔ 闸④ 契约读法的原始值不是那两个：%s" % rn
    assert rr == D("10.035"), "⛔ 闸④ 生成器读法的原始值不是恰好 10.035：%s" % rr

    tpl = (
        "\n" + HEAD + "\n\n"
        "**这道题的正确做法会被判错。**`«aid»` 的题面把四舍五入写在 **[输出契约]** 里："
        "「四舍五入（逢五进一）保留 2 位小数」。字面读法 = **全程精确、只在最后抹一次** ⇒ "
        "这一题的终值是 **«raw_nn_s»**（完整 60 位：`«raw_nn»`）⇒ **10.03**。而金标写的是 **«gold»**。\n\n"
        "### 差的那一分钱从哪来：**两次题面没写的抹零**\n\n"
        "把这题按 2×2 拆开（「佣金是否抹到 2 位」×「卖出减仓额是否抹到 2 位」），"
        "其余一切都照契约：\n\n"
        "| 买入佣金抹零 | 卖出减仓额抹零 | 终值（原始） | 2 位 | 金标？ |\n|---:|---:|---:|---:|---:|\n"
        "| ✗ | ✗ | «raw_nn_s» | **10.03** | ✗ |\n"
        "| ✗ | ✓ | «raw_nR» | 10.03 | ✗ |\n"
        "| ✓ | ✗ | «raw_Rn» | 10.03 | ✗ |\n"
        "| ✓ | ✓ | **«raw_RR»** | **10.04** | ✓ |\n\n"
        "⭐ **单独做任意一次抹零，答案都不翻**（两行都还是 10.03）。只有**两次都做**，终值才恰好落到 "
        "**10.0350** 这个**平局**上，再「逢五进一」⇒ 10.04。"
        "⇒ 这不是「算错了」，是**一次未声明的约定**把答案推到了**只有约定才能决定**的位置上。\n\n"
        "### 这两次抹零在生成器里是**真的存在**的\n\n"
        "同一族 K01 生成器 `evals/_gen_exam_v5.py` 里**逐字**可读（本件 Read 过）：\n\n"
        "```python\n:116  fee = max(Decimal(\"5\"), q2(amt * Decimal(\"0.0003\")))\n"
        ":126  red = q2(avg * sh[k])\n```\n\n"
        "而契约正文对**这两处中间量**都没有要求抹零 —— 它只对**输出**要求抹零。\n"
        "⚠ **未核**：本件**没有**证明 v7 那 120 行就是这个文件产出的（文件名 `v7_k01_*` 与它产出的 "
        "`ex5_k01_*` 不同名）。能核的是：那 120 行金标**逐条**被「两次抹零」这一个约定复现（120/120），"
        "而契约读法只有 119/120 —— ⛔ 不从「约定一致」推出「同一个生成器」。\n\n"
        "### 作用域：**冻结尺干净，已发表的读数不受影响**\n\n"
        "| 集合 | n | 契约读法命中 | 生成器读法命中 | 歧义题 |\n|---|---:|---:|---:|---:|\n"
        "| 训练语料 `v8proc` 的 K01 族 | «na» | «na_nn» | «na_RR» | **«namb»** |\n"
        "| 冻结尺 `mc4_exam_v5` 的 K01 族 | «nb» | «nb_nn» | «nb_RR» | **0** |\n\n"
        "⇒ **尺子上 0 道**，所以 K-906、exam_v3/v4/v5 上的任何一个数都不用改。"
        "缺陷只在**训练目标**里：剂量 «namb»/1212 = «dose»。\n\n"
        "### 处置（⚠ 记下为什么**现在不修**）\n\n"
        "1. ⛔ **不动那 1 行金标**：本件现查，`v8proc` / `v8len` 的臂目录状态 = «armstate»，"
        "两条驱动的末行 = «drv» ⇒ 语料**已经排进队列**（不是「还没人要」）。"
        "给排队中的作业换料，比给在跑的换料更难追溯 —— 所以现在不动。\n"
        "2. ⛔ **不动 `_gen_exam_v5.py`**：它是冻结尺 `mc4_exam_v5` 的生成器，改它会让那份冻结件**不可复现**"
        "（而 v5 的 36 道本来就 0 歧义 —— 没有要修的东西）。\n"
        "3. ✅ 留下的东西：`_z185` 的四种读法复算器 —— 下一份语料构建前拿它扫一遍，"
        "`nn ≠ RR` 的题**要么改金标、要么把「中间量抹零」写进契约**，⛔ 不许两边都不做。\n\n"
        "**⚠ 与 §10.5x 那族是同一形状、但作用域相反**：那一族是**尺子**与金标不一致（会污染读数）；"
        "这一族是**题面契约**与金标不一致（会教错行为），而尺子干净。**两件事不能合并成一个结论。**\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    return fill(tpl, {
        "aid": AMB_ID, "gold": amb[0]["gold"],
        "raw_nn": m["raw"]["nn"], "raw_nn_s": m["raw"]["nn"][:12] + "…",
        "raw_nR": m["raw"]["nR"][:12] + "…", "raw_Rn": m["raw"]["Rn"][:12] + "…",
        "raw_RR": m["raw"]["RR"],
        "na": len(a), "na_nn": ca["nn"], "na_RR": ca["RR"], "namb": len(amb),
        "nb": len(b), "nb_nn": cb["nn"], "nb_RR": cb["RR"],
        "dose": "%.3f%%" % (100.0 * len(amb) / 1212),
        "armstate": ("`_arms_7b/` 下**没有** `*v8*`（= 还没开始训）" if not m["v8_arms"]
                     else "已存在 " + "、".join(m["v8_arms"])),
        "drv": " / ".join("`%s`:%s" % (k, v) for k, v in m["drv"].items()),
        "NOW": now,
    })


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.62") for ln in t.split("\r\n")):
        print("✅ 已有 §10.62 ⇒ 幂等退出"); return 0
    tail = [ln for ln in t.split("\r\n") if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸⑥ 文末不是预期那一句：%r" % (tail[-1][:70] if tail else "<空稿>")); return 2
    m = measure()
    try:
        blk = block(m, now)
    except AssertionError as e:
        print("⛔ 闸 %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸⑥ 块里有占位符残留"); return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.62")) != 1:
        print("⛔ 闸⑥ 标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸⑥ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑥ 增量不符"); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.62：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        mm = measure()
        bb = block(mm, "2026-11-03 19:20")
        print("块 %d B · 占位符 %d" % (len(bb.encode("utf-8")), len(PH.findall(bb))))
        print(bb)
        sys.exit(0)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
