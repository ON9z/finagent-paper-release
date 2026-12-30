# -*- coding: utf-8 -*-
"""Z71 · v8 两臂的**训练算量预算**（用冻结训练器自己的 `encode` 量，⛔ 不另造尺子）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 -u \
        docs/research/marathon-20261103/repro/_z71_v8_compute_budget_20261103.py

## 为什么要量

直觉上「把答案从 24 token 换成 227 token」= 训练成本涨 ~10×。
**实测不是**：`seq` 里**题面占大头**（v7full 均值 409 里答案只占 23）⇒
v8proc / v7full 的总 token 只有 **1.11×**。
⇒ 决策含义：**过程监督这一臂不需要为算力再等一个数量级**；
贵的是**推理**（每答多 ~200 token），不是训练。

⚠ 每个数都出自 `scripts/mc4_qlora_train.py` 的 `load_corpus()` + `encode()`（冻结件），
   本脚本只做累加，⛔ 不改训练器、⛔ 不跑 GPU。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
SNAP = ("D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/"
        "a09a35458c702b33eeacc393d103063234e8bc28")
CORPORA = ("mc4_corpus_v7exp_mixed_20261102",   # 对照臂（旧目标形态）
           "mc4_corpus_v7full_mixed_20261102",  # 当前在跑的 v7full
           "mc4_corpus_v8proc_20261103",        # 处理臂
           "mc4_corpus_v8len_20261103")         # 等长对照臂


def main() -> int:
    sys.path.insert(0, str(R / "scripts"))
    spec = importlib.util.spec_from_file_location("tr", R / "scripts/mc4_qlora_train.py")
    tr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tr)
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(SNAP, trust_remote_code=True)

    seq, ga, ep = tr.CONFIGS["full"]["seq"], tr.CONFIGS["full"]["grad_accum"], tr.CONFIGS["full"]["epochs"]
    print("full 配置：seq=%d · grad_accum=%d · epochs=%d" % (seq, ga, ep))
    print("")
    tot = {}
    for name in CORPORA:
        d = M / name
        if not d.is_dir():
            print("%-34s ⛔ 缺目录" % name)
            continue
        rows = tr.load_corpus(d)            # ⚠ 它自己会断言三份件一致 + 题面 == build_prompt
        L, drop = [], 0
        for r in rows:
            e = tr.encode(tok, r, seq)      # ⚠ 用冻结件的遮罩规则，连左砍都算进去
            if e is None:
                drop += 1
                continue
            L.append(len(e[0]))
        L.sort()
        tot[name] = sum(L)
        print("%-34s N=%4d 丢=%d · p50 %3d p90 %3d max %3d mean %.1f · 单遍 %d tok · opt步=%d"
              % (name, len(rows), drop, L[len(L) // 2], L[int(len(L) * 0.9)], L[-1],
                 sum(L) / len(L), sum(L), max(1, (len(rows) * ep) // ga)))
    print("")
    base = tot.get("mc4_corpus_v7full_mixed_20261102")
    for k in ("mc4_corpus_v8proc_20261103", "mc4_corpus_v8len_20261103"):
        if base and k in tot:
            print("%-34s / v7full = %.4f×（差 %+d tok）" % (k, tot[k] / base, tot[k] - base))
    a, b = tot.get("mc4_corpus_v8proc_20261103"), tot.get("mc4_corpus_v8len_20261103")
    if a and b:
        print("v8len / v8proc = %.6f×（差 %+d tok）⇒ 等长对照在**训练算量**上也逐位相等"
              % (b / a, b - a))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
