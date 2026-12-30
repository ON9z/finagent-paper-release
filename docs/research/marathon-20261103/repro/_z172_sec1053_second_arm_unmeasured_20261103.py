# -*- coding: utf-8 -*-
"""Z172 · 写 §10.53：17 词臂（§10.49(i) 预注册）—— **未测**，⛔ 不是「模型错成立」。

## 事实（本件 `measure()` 现算，⛔ 不转述）
`_z142_run183_rest_20261103.json`（run_at 18:25:57, rc=0）：
  · **17/17** 个词 `alt_n = 0`、`alt_codes = []`、`alt_sources = ["<空>"]`、`call_failed = False`
  · 金标侧**全部非空** ⇒ 空的是**候选侧**，不是金标侧
  · 日志：妙想「你的积分已用完」×17 · 问财「需 IWENCAI_API_KEY」×17 · `source_layers = ["<空>"]`
  · 而 JSON 自报 `n_jaccard_ge_0.8 = 0`、`n_unjudged = 0`、`verdict = 「模型错成立」`
⇒ 0 <= 7 ⇒ 走进「模型错成立」那一档，而 **0 个词被真正量过**。

## 为什么预注册 §10.49(i) 那句没挡住
它写「调用失败的词记判不了」，而 `_z142` 只在 `call_failed = True` 时那样记
（`_z142:160` 注释、`_z142:168` 打印）。这次的失败**没有抛异常**：来源侧返回空集被
`except` 吞掉，`call_failed` 保持 False ⇒ 守卫认得「异常」，认不出「**静默返回空**」
（准则 18：照你见过的那一次失败造的守卫，只在那个方向上有效）。

## 闸
① 幂等（已有 `## §10.53` ⇒ rc=0）② 预注册 sha16 == e903a7a0ff60ce17
③ 前提：**0 个词被量到**（若哪天量到了，本节标题就错了 ⇒ 拒绝写）
④ 句子里的每个数都由 `measure()` 现算并格式化（准则 32）
⑤ 写后：无占位符 · 标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
MC4 = REPO / "logs" / "tmp" / "_mc4"
J17 = MC4 / "_z142_run183_rest_20261103.json"
LOG17 = MC4 / "_z142_run183_rest.log"
J13 = MC4 / "_z122_run183_20261103.json"
PREREG = REPO / "docs" / "research" / "marathon-20261103" / "PREREG-183-EXPANSION-20261103.md"
PREREG_SHA16 = "e903a7a0ff60ce17"
HEAD = "## §10.53 17 词臂（§10.49(i) 预注册）：**未测** —— 17/17 个词一个候选都没拿到"
CREDIT = "你的积分已用完"
LAST = "就把分母改成「只用 5 个词」（那是**看过结果之后改分母**，比不下结论更糟）。"
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")


def measure():
    d = json.loads(J17.read_text(encoding="utf-8"))
    rows = d["terms"]
    meas17 = [t for t in rows if t["alt_n"] > 0]
    log = LOG17.read_text(encoding="utf-8", errors="replace")
    n13 = None
    if J13.is_file():
        d13 = json.loads(J13.read_text(encoding="utf-8"))
        n13 = sum(1 for t in d13["terms"] if t["alt_n"] > 0)
    return {
        "d": d, "n": len(rows), "meas": meas17,
        "n_credit": log.count(CREDIT), "n_iwencai": log.count("IWENCAI_API_KEY"),
        "gold_min": min(t["gold_n"] for t in rows),
        "gold_max": max(t["gold_n"] for t in rows),
        "n_call_failed": sum(1 for t in rows if t["call_failed"]),
        "items": d.get("items_covered"), "elapsed": d.get("elapsed_s"),
        "terms": "、".join(t["term"] for t in rows),
        "sha": hashlib.sha256(PREREG.read_bytes()).hexdigest()[:16],
        "n13": n13,
    }


def block(m, now: str) -> str:
    d = m["d"]
    assert m["sha"] == PREREG_SHA16, "预注册 sha 不符 ⇒ ⛔ 口径被换过"
    assert m["n"] == 17, "词数不是 17"
    assert len(m["meas"]) == 0, "有词被量到了 ⇒ 本节标题（未测）不成立，⛔ 不许写"
    assert m["n_call_failed"] == 0, "有 call_failed ⇒ 那是另一类缺陷，⛔ 不许并进本节"
    assert m["gold_min"] > 0, "金标侧也空了 ⇒ 两侧都空，本节措辞不成立"
    return (
        "\n" + HEAD + "\n\n"
        "**预注册阈值（§10.49(i)，逐字）**：≥14/17 个词 J ≥ 0.8 ⇒ 尺子过严；≤7/17 ⇒ 模型错成立；8–13 ⇒ 判不了。\n"
        "**实测（%s 现算，run_at %s，rc=0，耗时 %s s / %s 道）**：\n"
        "- **%d 个词里，%d 个**的候选集是**空的**：`alt_n = 0`、`alt_codes = []`、`alt_sources = [\"<空>\"]`、"
        "`call_failed = False`。\n"
        "  ⚠ 空的是**候选侧**，⛔ 不是金标侧：同一批词的金标 `gold_n` = %d–%d。\n"
        "- 日志逐条写着成因：妙想「%s」**%d** 次；问财「需 `IWENCAI_API_KEY`」**%d** 次；JSON 自报 `source_layers = %s`。\n"
        "- 而 JSON 自报 `n_jaccard_ge_0.8 = %d`、`n_unjudged = %d`、`verdict = 「%s」` —— "
        "⚠ **0 ≤ 7 就直接落进了「模型错成立」那一档，而 0 个词被真正量过**。\n\n"
        "**判决：未测。** ⛔ 不是「模型错成立」，也 ⛔ 不是 8–13 的「判不了」—— "
        "预注册那三档**都要求先有 J**；这里 J 的分母是空的。\n"
        "⚠ 同一个机制已在 §10.52 记过一次（空集比值 ≠ 0 分）；这一次是**全量**：不是 8/13，是 %d/%d。\n\n"
        "**⚠ 预注册里那句「调用失败的词记判不了」为什么没挡住**：`_z142` 只在 `call_failed = True` 时那样记，"
        "而这次的失败**没有抛异常** —— 来源侧返回空集被 `except` 吞掉，`call_failed` 保持 `False`。\n"
        "⇒ 这条守卫认得「异常」，认不出「**静默返回空**」；它是我照**见过的那一次失败**造的（准则 18）。\n\n"
        "**与 §10.52 的关系（§10.49(i) 硬边界 1）**：两臂**不相加、不合并、不平均**。\n"
        "113 + 70 = 183 只在**题数**上成立，⛔ 不在**判决**上成立 —— 两臂现在一个「判不了」、一个「未测」。\n"
        "**时间对照（观察，⛔ 不当因果）**：18:01 的 13 词臂里**前 %s 个**词拿到了候选，18:25 的 17 词臂**一个都没有**。\n"
        "⚠「积分是在这两次之间耗尽的」是**推断，未核** —— 我手上只有两个时点的读数。\n\n"
        "**作用域**：只代表「**本部署**」（第 1 层整层缺席 · 第 2 层静默返回空），⛔ 不能推广成「工具端没有这套行业词表」。\n"
        "**要把它变成判决，缺的是**：① 妙想积分（或换一个有配额的候选源）；② `IWENCAI_API_KEY`。\n"
        "⚠ 两条都补不上 ⇒ 本节就停在**未测**并照「未测」登记，⛔ 不许把「0/17」读成「0 个命中」。\n"
        % (now, d.get("run_at", "?"), m["elapsed"], m["items"], m["n"], m["n"] - len(m["meas"]),
           m["gold_min"], m["gold_max"], CREDIT, m["n_credit"], m["n_iwencai"],
           json.dumps(d.get("source_layers"), ensure_ascii=False),
           d.get("n_jaccard_ge_0.8"), d.get("n_unjudged"), d.get("verdict"),
           len(m["meas"]), m["n"], m["n13"] if m["n13"] is not None else "?")
    )


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    if any(ln.startswith("## §10.53") for ln in lines):                      # 闸①
        print("✅ 已有 §10.53 ⇒ 幂等退出"); return 0
    tail = [ln for ln in lines if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸② 文末不是预期那一句：%r" % (tail[-1][:60] if tail else "<空稿>")); return 2
    m = measure()
    try:
        blk = block(m, now)                                                 # 闸②③
    except AssertionError as e:
        print("⛔ 闸③ %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸⑤ 块里有占位符残留"); return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.53")) != 1:
        print("⛔ 闸⑤ 标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸⑤ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑤ 增量不符"); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.53：%d → %d B（%+d）· 已测 %d / %d"
          % (len(b0), len(b1), len(b1) - len(b0), len(m["meas"]), m["n"]))
    return 0


if __name__ == "__main__":
    if "--fixture" in sys.argv:
        # 准则 10：拿已知会失败的样本喂一遍，证明闸真的会红
        bad = 0
        m = measure()
        ok = block(m, "2026-11-03 18:40")
        if "**17 个词里，17 个**" not in ok:
            print("⛔ F1 正控句不对（数没喂对）"); bad += 1
        m2 = dict(m); m2["sha"] = "0000000000000000"
        try:
            block(m2, "x"); print("⛔ F2 预注册 sha 不符 ⇒ 闸没红"); bad += 1
        except AssertionError:
            pass
        m3 = dict(m); m3["meas"] = [dict(m["d"]["terms"][0], alt_n=3)]
        try:
            block(m3, "x"); print("⛔ F3 有词被量到 ⇒ 闸没红"); bad += 1
        except AssertionError:
            pass
        m4 = dict(m); m4["n_call_failed"] = 1
        try:
            block(m4, "x"); print("⛔ F4 混进 call_failed ⇒ 闸没红"); bad += 1
        except AssertionError:
            pass
        import tempfile
        d = pathlib.Path(tempfile.mkdtemp(prefix="z172fx_"))
        p1 = d / "bad_tail.md"; p1.write_bytes("前一句。\r\n最后一行不是锚点。".encode("utf-8"))
        if run(p1, "2026-11-03 18:40") != 2:
            print("⛔ F5 文末不是锚点 ⇒ 闸② 没红"); bad += 1
        if p1.read_bytes().decode("utf-8") != "前一句。\r\n最后一行不是锚点。":
            print("⛔ F5 红了却仍写了字节"); bad += 1
        p2 = d / "idem.md"; p2.write_bytes(("x\r\n" + HEAD + " 已有。").encode("utf-8"))
        n0 = len(p2.read_bytes())
        if run(p2, "2026-11-03 18:40") != 0 or len(p2.read_bytes()) != n0:
            print("⛔ F6 幂等失效"); bad += 1
        print("块 %d B · %s" % (len(ok.encode("utf-8")), "✅ 全绿" if bad == 0 else "⛔ %d 项不符" % bad))
        sys.exit(0 if bad == 0 else 2)
    if "--check" in sys.argv:
        m = measure()
        b = block(m, "2026-11-03 18:40")
        print("已测 %d / %d · 积分告警 %d · 问财告警 %d · 块 %d B · 占位符 %d"
              % (len(m["meas"]), m["n"], m["n_credit"], m["n_iwencai"],
                 len(b.encode("utf-8")), len(PH.findall(b))))
        print(b.split("\n")[0]); sys.exit(0)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
