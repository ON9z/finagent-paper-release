# -*- coding: utf-8 -*-
"""Z170 · 写 §10.52：13 词臂（§10.49 预注册）的结果 —— **判不了**，⛔ 不是「模型错成立」。

## 为什么不用 `_z127` 写
`_z127` 忠实执行预注册的三值映射，但它**照抄 JSON 自报的 `n_unjudged`**。
实读 `_z122_run183_20261103.json`：
  · 13 个词里 **只有 5 个** 真拿到候选（`alt_n` = 328/32/35/26/30）⇒ J = 0.468/0.073/0.268/0.208/0.194
  · 另外 **8 个** `alt_n = 0` 且 `alt_sources = ["<空>"]`、`call_failed = False`
  · 而 `n_unjudged` 自报 **0**、`verdict` 自报 **「模型错成立」**
⇒ 空候选被当成 `J = 0.0` 参与了判决 —— `work-style-empty-conflates-two-mechanisms`。
   ⚠ 空的成因在日志里写着：妙想「**你的积分已用完**」；问财「需 IWENCAI_API_KEY，未配置则跳过」。
⇒ 按预注册的三值口径，**分母没填满**（8/13 未测）⇒ 判决只能是**判不了**。

## 闸
① 幂等（已有 `## §10.52` ⇒ rc=0）② JSON 的 `prereg_sha16` == 登记值
③ 句子里的每个数都由 `measure()` 现算（准则 32），且与 JSON 自报值并列打印供对账
④ 写后：无占位符 · 标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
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
J = MC4 / "_z122_run183_20261103.json"
LOG = MC4 / "_z122_run183.log"
PREREG_SHA16 = "928aa72f1b9c669a"
HEAD = "## §10.52 13 词臂（§10.49 预注册）：**判不了** —— 8/13 个词根本没测到"
CREDIT = "你的积分已用完"
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")


def measure():
    d = json.loads(J.read_text(encoding="utf-8"))
    rows = d["terms"]
    meas = [t for t in rows if t["alt_n"] > 0]
    unj = [t for t in rows if t["alt_n"] == 0]
    log = LOG.read_text(encoding="utf-8", errors="replace")
    return {"d": d, "n": len(rows), "meas": meas, "unj": unj,
            "n_iwencai": log.count("IWENCAI_API_KEY"),
            "n_credit": log.count(CREDIT),
            "credit_line": next((ln.split("]", 1)[-1].strip()
                                 for ln in log.splitlines() if CREDIT in ln), "")}


def block(m, now: str) -> str:
    d, meas, unj = m["d"], m["meas"], m["unj"]
    assert d["prereg_sha16"] == PREREG_SHA16, "预注册 sha 不符 ⇒ ⛔ 口径被换过"
    assert m["n"] == 13, "词数不是 13"
    assert len(meas) + len(unj) == m["n"]
    assert len(unj) > 0, "没有未测到的词 ⇒ 本节前提不成立，⛔ 不许写"
    js = " / ".join("%.3f" % t["jaccard"] for t in meas)
    names = "、".join(t["term"] for t in unj)
    alt = " / ".join(str(t["alt_n"]) for t in meas)
    ge08 = sum(1 for t in meas if t["jaccard"] >= 0.8)
    return (
        "\n" + HEAD + "\n\n"
        "**预注册口径（§10.49，逐字）**：≥10/13 个词 Jaccard ≥ 0.8 ⇒ 尺子过严；≤6/13 ⇒ 模型错成立；7–9 ⇒ 判不了。\n"
        "**实测（%s 现算，run_at %s）**：\n"
        "- 13 个词里**只有 %d 个**真拿到了候选集：`alt_n` = %s，Jaccard = %s；其中 **%d 个** ≥ 0.8。\n"
        "- 另外 **%d 个**词的候选集是**空的**（`alt_n = 0`、`alt_sources = [\"<空>\"]`、`call_failed = False`）：%s。\n"
        "  ⚠ 空的成因写在日志里 —— 妙想「%s」出现 **%d** 次；问财「需 IWENCAI_API_KEY」出现 **%d** 次。\n"
        "  ⇒ ⛔ 这 **%d** 个词**不是**「Jaccard < 0.8」，而是**根本没测**（`work-style-empty-conflates-two-mechanisms`）。\n"
        "- 而 JSON 自报 `n_unjudged = %d`、`verdict = 「%s」` —— ⚠ **空候选被当成 J = 0.0 计入了判决**，本节的结论与它相反。\n\n"
        "**判决：判不了。** 理由不是「介于 7–9」，而是**分母没填满**：预注册要求 13 个词都有 J，实测只有 %d 个。\n"
        "在 %d 个已测的词里，**没有一个**达到 0.8（最大 %.3f）—— 这只能算**方向性线索**（⛔ 不是判决），\n"
        "因为它恰好是**前 %d 个**词：妙想在跑到第 %d 个词之后积分耗尽，**缺的 %d 个不是随机的**。\n\n"
        "**作用域（预注册 §10.49(c) 第 2 条）**：第 1 层（问财）**整层缺席**、第 2 层（妙想）**中途耗尽**\n"
        "⇒ 本次只能代表「**本部署**」，⛔ 不能推广成「工具端没有这套行业词表」。\n\n"
        "**要把它变成判决，缺的是（按成本排序）**：① 妙想积分（或换一个有配额的候选源）；② `IWENCAI_API_KEY`。\n"
        "⚠ 两条都补不上的话，本节就停在**判不了**并按「**未测**」登记 —— ⛔ 不许因为已经看过这 %d 个 J，\n"
        "就把分母改成「只用 %d 个词」（那是**看过结果之后改分母**，比不下结论更糟）。\n"
        % (now, d.get("run_at", "?"), len(meas), alt, js, ge08, len(unj), names,
           CREDIT, m["n_credit"], m["n_iwencai"], len(unj),
           d.get("n_unjudged"), d.get("verdict"), len(meas), len(meas),
           max(t["jaccard"] for t in meas), len(meas), len(meas), len(unj), len(meas), len(meas))
    )


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.52") for ln in t.split("\r\n")):           # 闸①
        print("✅ 已有 §10.52 ⇒ 幂等退出"); return 0
    m = measure()
    try:
        blk = block(m, now)                                                 # 闸②③
    except AssertionError as e:
        print("⛔ 闸② %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸④ 块里有占位符残留"); return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.52")) != 1:
        print("⛔ 闸④ 标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸④ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸④ 增量不符"); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.52：%d → %d B（%+d）· 已测 %d/13 · 未测 %d"
          % (len(b0), len(b1), len(b1) - len(b0), len(m["meas"]), len(m["unj"])))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        m = measure()
        b = block(m, "2026-11-03 18:10")
        print("已测 %d / 未测 %d / 块 %d B / 占位符 %d"
              % (len(m["meas"]), len(m["unj"]), len(b.encode("utf-8")), len(PH.findall(b))))
        print(b.split("\n")[0]); sys.exit(0)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
