# -*- coding: utf-8 -*-
"""Z187 · 写 §10.63：推理期草稿纸探针 —— **判决「不成立」，但真正测到的是「指令根本没被执行」**。

## 为什么这一节的标题不是「草稿空间不是主因」
预注册里有**事前**写下的那一句（`PREREG-SCRATCHPAD-INFERENCE-20261103.md` 末节）：
> 若它对指令完全不服从（回复仍是纯答案），则本探针**只能回答「指令无效」**，
> ⛔ 回答不了「草稿空间是不是主因」

本件把「完全不服众」**量**出来（⛔ 不靠肉眼看几条）：
· 432 道里，S1 回复**含换行**的 = **0**；
· 含「步骤 / 计算过程 / 首先」任一个的 = **0**；
· `n_out` 与 S0 **逐道相同**的 = 404/432（93.5%），中位差 **0**。
⇒ 追加那一行对**输出形状**没有产生任何可测影响 ⇒ 按预注册自己的话，本节落「指令无效」档。

## 那 +2 道是哪来的
预注册的 S0′（同 prompt 重跑 108 道）翻面 **0** ⇒ 同一个 prompt 在这个 adapter 上是**确定**的。
⇒ +2 道只能来自「prompt 末尾多了那些 token」本身（注意力位移），⛔ 不能读成「草稿纸起了作用」。

## 闸
① 幂等 ② 文末锚点 ③ 预注册 sha16 现算 == 98484eb1796a3384
④ 三条闸由本件**从原始 recs 重算**，并与报告逐字一致（⛔ 不抄报告里的判决字符串）
⑤ 合规量必须**三条同时**成立（0 换行 / 0 步骤词 / 中位长度差 0）——不成立就不许用这个标题
⑥ 写后：占位符 0 · 标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import collections
import datetime
import hashlib
import json
import os
import pathlib
import re
import statistics as st
import sys

sys.stdout.reconfigure(encoding="utf-8")
REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
M = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
PREREG = REPO / "docs" / "research" / "marathon-20261103" / "PREREG-SCRATCHPAD-INFERENCE-20261103.md"
SHA16 = "98484eb1796a3384"
S0 = M / "s116_v7full_mc4_exam_v5.json"
S1 = M / "s178_scratchpad_20261103.json"
REPORT = M / "s178_scratchpad_report.txt"
HEAD = ("## §10.63 推理期「草稿纸」探针：判决 *不成立*，但**它真正测到的是「指令根本没被执行」**")
LAST = ("**实测时刻**：2026-11-03 19:20。")
STEPS = ("步骤", "计算过程", "首先", "第1步", "第 1 步")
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


def measure() -> dict:
    sha = hashlib.sha256(PREREG.read_bytes()).hexdigest()[:16]
    s0 = {r["id"]: r for r in json.loads(S0.read_text(encoding="utf-8"))["recs"]}
    recs = json.loads(S1.read_text(encoding="utf-8"))["recs"]
    s1 = {r["id"]: r for r in recs if r["s1"]}
    sp = {r["id"]: r for r in recs if not r["s1"]}
    ids = sorted(s1)
    assert set(ids) == {i for i in s0 if i in s1} and len(ids) == 432, len(ids)
    # 三闸现算
    n0 = sum(1 for i in ids if s0[i]["ok"])
    n1 = sum(1 for i in ids if s1[i]["ok"])
    g1 = (n1 - n0) / len(ids) >= 0.10
    fam = collections.defaultdict(lambda: [0, 0])
    for i in ids:
        f = s1[i]["sub_axis"]
        fam[f][0] += bool(s0[i]["ok"])
        fam[f][1] += bool(s1[i]["ok"])
    ok_fam = [f for f, (a, b) in fam.items() if a <= 3 and b >= 6]
    g2 = len(ok_fam) >= 3
    flips = sum(1 for i in sp if bool(sp[i]["ok"]) != bool(s0[i]["ok"]))
    g3 = flips <= 10
    # 合规量
    nl1 = sum(1 for i in ids if "\n" in (s1[i]["raw"] or "").strip())
    kw1 = sum(1 for i in ids if any(w in (s1[i]["raw"] or "") for w in STEPS))
    dlen = [s1[i]["n_out"] - s0[i]["n_out"] for i in ids]
    same = sum(1 for x in dlen if x == 0)
    verdict = "成立" if (g1 and g2 and g3) else ("判不了" if not g3 else "不成立")
    rep = [ln for ln in REPORT.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return {"sha": sha, "n0": n0, "n1": n1, "n": len(ids), "g1": g1, "g2": g2, "g3": g3,
            "fam": dict(fam), "ok_fam": ok_fam, "flips": flips, "n_sp": len(sp),
            "nl1": nl1, "kw1": kw1, "same": same, "med_dlen": st.median(dlen),
            "mean_dlen": sum(dlen) / len(dlen), "verdict": verdict, "rep": rep}


def block(m: dict, now: str) -> str:
    assert m["sha"] == SHA16, "⛔ 闸③ 预注册 sha16 变了：%s（判据可能被改过）" % m["sha"]
    assert m["n"] == 432 and m["n_sp"] == 108, "⛔ 分母不是 432/108：%d/%d" % (m["n"], m["n_sp"])
    assert m["verdict"] == "不成立", "⛔ 闸④ 判决变了：%s ⇒ 本节标题过时" % m["verdict"]
    assert m["nl1"] == 0 and m["kw1"] == 0 and m["med_dlen"] == 0, (
        "⛔ 闸⑤ 模型其实部分服从了（换行 %d · 步骤词 %d · 中位长度差 %s）⇒ 标题不成立"
        % (m["nl1"], m["kw1"], m["med_dlen"]))
    line = [x for x in m["rep"] if x.startswith("**判决")]
    assert line and "不成立" in line[0], "⛔ 闸④ 报告里的判决行对不上：%s" % line[:1]
    zero = sorted(f for f, (a, b) in m["fam"].items() if a == 0 and b == 0)

    tpl = (
        "\n" + HEAD + "\n\n"
        "**预注册（sha16 `«sha»`，本件现算）三条闸里 G1、G2 红、G3 绿 ⇒ 判决 *不成立*。"
        "但这一节要记的不是那个判决，是「这个判决能说明什么、不能说明什么」。**\n\n"
        "| 臂 | 干预 | 432 道上判对 |\n|---|---|---:|\n"
        "| S0 | 原样 `build_prompt` | **«n0»/432** |\n"
        "| S1 | S0 的 prompt **末尾追加一行**「先写出逐步计算过程…最后单独一行只输出最终 JSON」 | **«n1»/432** |\n\n"
        "Δ = +«d» 道（阈值 +0.10 ⇒ 需多对 44 道）· 逐族达标 **«nfam»** 个（要 ≥3）· "
        "S0 vs S0′ 在 «nsp» 道上翻面 **«flips»** 道（闸 ≤10）⇒ **G1 ✗ · G2 ✗ · G3 ✅**。\n\n"
        "### ⭐ 关键：**那行指令根本没被执行**\n\n"
        "| 量 | 432 道里 |\n|---|---:|\n"
        "| S1 回复**含换行** | **«nl1»** |\n"
        "| S1 回复含「步骤 / 计算过程 / 首先」任一 | **«kw1»** |\n"
        "| `n_out` 与 S0 **逐道相同** | **«same»**（«pctsame»） |\n"
        "| 长度差的中位 / 均值 | **«med»** / «mean» |\n\n"
        "⇒ 追加的那一行对**输出形状**没有产生任何可测的变化：回复仍是**一行纯 JSON**。"
        "预注册在跑之前就写过这个分支 ——\n"
        "> 若它对指令完全不服从（回复仍是纯答案），则本探针**只能回答「指令无效」**，"
        "⛔ 回答不了「草稿空间是不是主因」。\n\n"
        "**所以 ⛔ 不能把这个判决写成「草稿空间不是主因」。** 它测到的是："
        "**这个 SFT 模型的输出形状被训练焊死了，推理期加一行字改不动它。**\n\n"
        "### 那 +«d» 道是哪来的\n\n"
        "预注册的 S0′（**同一条 prompt** 重跑 «nsp» 道）翻面 **«flips»** 道 ⇒ 同一个 prompt 在这个 adapter 上"
        "是**确定的**（本件现算）。⇒ 能排除的是「模型在写步骤」（0/432）和「解码噪声」（0/«nsp»）；"
        "⚠ 至于 +«d» 道究竟由哪几个 token 引起，**本件没有分解（未核）** —— ⛔ 不写成「唯一可能」。\n\n"
        "### 它还顺带量到一件有用的事\n\n"
        "12 个族里，**«nzero» 个族在两臂上都是 0/36**（«zerolist»）⇒ 这些不是「差一点」，"
        "是**整族不会**。⚠ 这正好把下一步指到**训练侧** —— 推理期改不动输出形状，本节已实测。"
        "训练侧手上的候选是 §10.61 那 957 条带过程的语料（已核：官方判分器 957/957 · 与两把冻结尺 prompt 交集 0）。"
        "⚠ **它能不能真的改变输出形状，本件⛔ 不做预测 —— 那条臂还没跑过。**\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    return fill(tpl, {
        "sha": m["sha"], "n0": m["n0"], "n1": m["n1"], "d": m["n1"] - m["n0"],
        "nfam": len(m["ok_fam"]), "nsp": m["n_sp"], "flips": m["flips"],
        "nl1": m["nl1"], "kw1": m["kw1"], "same": m["same"],
        "pctsame": "%.1f%%" % (100.0 * m["same"] / m["n"]),
        "med": int(m["med_dlen"]), "mean": "%.2f" % m["mean_dlen"],
        "nzero": len(zero), "zerolist": " · ".join("`%s`" % f for f in zero) or "（无）",
        "NOW": now,
    })


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.63") for ln in t.split("\r\n")):
        print("✅ 已有 §10.63 ⇒ 幂等退出"); return 0
    tail = [ln for ln in t.split("\r\n") if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸② 文末不是预期那一句：%r" % (tail[-1][:70] if tail else "<空稿>")); return 2
    m = measure()
    try:
        blk = block(m, now)
    except AssertionError as e:
        print("⛔ 闸 %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸⑥ 块里有占位符残留"); return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.63")) != 1:
        print("⛔ 闸⑥ 标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸⑥ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑥ 增量不符"); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.63：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        mm = measure()
        bb = block(mm, "2026-11-03 19:25")
        print("块 %d B · 占位符 %d" % (len(bb.encode("utf-8")), len(PH.findall(bb))))
        print(bb)
        sys.exit(0)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
