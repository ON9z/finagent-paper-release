# -*- coding: utf-8 -*-
"""OOM **修法等价性**：换到 CUDNN 注意力后端，**输出会不会变**？

根因（第六量实测，⛔ 不是推断）：
  Qwen2.5-7B 是 GQA（Q 28 头 / K,V 4 头）⇒ torch 的 flash 与 mem-efficient **两个融合核都拒绝**
  （`both fused kernels require query, key and value to have the same num_heads`），
  而本机 `torch` **没编 flash**（`Torch was not compiled with flash attention`）
  ⇒ **默认掉进 math**，math 把 `[1,28,S,S]` 物化 ⇒ 峰值 4.36 GiB（4096 tokens），5764 就撞穿 8 GiB。
  · 「只允许 MATH」峰值 9.69 = 默认 9.69，最大绝对差 **0.000e+00** ⇒ 默认确实是 math；
  · 「全局关掉 math」⇒ 6.37（增量 1.03），**能跑完**。

但 CUDNN 与 MATH 的 logits 最大绝对差 **1.25e-01** ⇒ ⛔ 不能假设「输出不变」。本件量它：
两臂同题、同参数，**唯一差别 = 注意力后端**，比较：①生成字符串是否逐字相同 ②判分是否相同 ③长度。
⚠ 只用短题（prompt ≤ 2500 tokens）——math 在长题上会 OOM，那不是本件要测的东西。
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
SNAP7B_GLOB = r"D:\hf-cache\hub\models--Qwen--Qwen2.5-7B-Instruct\snapshots\*"
ADAPTER = REPO / "logs/tmp/_mc4/arms_v5_20261026/s20261019"
TASKS = REPO / "logs/tmp/_mc4/extract_face_20261027/tasks_extract_20261027.jsonl"
MAX_NEW = 256
N_TASKS = 8


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def main() -> int:
    sys.path.insert(0, str(REPO / "scripts"))
    M = _load("mc4_probe_eval", REPO / "scripts/mc4_probe_eval.py")
    R = _load("extract_ruler", REPO / "scripts/_extract_ruler_20261027.py")
    snaps = [d for d in glob.glob(SNAP7B_GLOB) if os.path.isfile(os.path.join(d, "config.json"))]
    snaps.sort(key=lambda d: os.path.getmtime(os.path.join(d, "config.json")))
    M.SNAP = snaps[-1]
    M.MAX_NEW = MAX_NEW

    import torch
    from transformers import AutoTokenizer, BitsAndBytesConfig

    m = M.build_arm("R_nf4", str(ADAPTER), torch, BitsAndBytesConfig)
    tok = AutoTokenizer.from_pretrained(M.SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    tasks = [json.loads(l) for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    # 选**前 N 题里 prompt 最短的**，保证 math 也能跑完
    scored = []
    for t in tasks:
        p = M.build_prompt(t)
        scored.append((len(tok.encode(p, add_special_tokens=False)), t, p))
    scored.sort(key=lambda x: x[0])
    picked = scored[:N_TASKS]
    print("[选题] %d 题，prompt tokens = %s" % (len(picked), [x[0] for x in picked]))

    from torch.nn.attention import SDPBackend, sdpa_kernel

    def gen(use_cudnn: bool):
        """⚠ 不能「全局关 math」：解码步 S=1 时 CUDNN 核不可用 ⇒ 报 No available kernel（实测）。
        ⇒ 用**优先级列表**：CUDNN 优先、math 兜底。prefill（S 大）会落到 CUDNN，
          解码步（S=1）落回 math —— 这正是我们要的「只降 prefill 峰值」。"""
        res = []
        for n_tok, t, p in picked:
            if use_cudnn:
                with sdpa_kernel([SDPBackend.CUDNN_ATTENTION, SDPBackend.MATH]):
                    raw = M.gen_reply(m, tok, p)
            else:
                with sdpa_kernel([SDPBackend.MATH]):
                    raw = M.gen_reply(m, tok, p)
            res.append(raw)
        return res

    print("[臂] MATH（= 本仓历史所有臂的后端）…", flush=True)
    a = gen(False)
    print("[臂] CUDNN（关 math）…", flush=True)
    b = gen(True)

    print()
    print("%-10s %-6s %-6s %-6s %s" % ("id", "长度A", "长度B", "逐字同", "判分A/B"))
    print("-" * 70)
    same_all, same_score = 0, 0
    for (n_tok, t, p), ra, rb in zip(picked, a, b):
        doc = t["input"].split("=== 公告正文 ===\n", 1)[-1]

        def judge(raw):
            c = M.parse_json_reply(raw)
            if c is None:
                return False
            ok, _ = R.score(t["criteria"]["fields"], c, doc)
            return ok

        sa, sb = judge(ra), judge(rb)
        same_all += ra == rb
        same_score += sa == sb
        print("%-10s %-6d %-6d %-6s %s/%s"
              % (t["id"], len(ra), len(rb), "✅" if ra == rb else "⛔", sa, sb))
    print("-" * 70)
    print("逐字相同 %d/%d · 判分相同 %d/%d" % (same_all, len(picked), same_score, len(picked)))

    # 逐字不同时，展示第一处差异
    for (n_tok, t, p), ra, rb in zip(picked, a, b):
        if ra != rb:
            k = next(i for i in range(min(len(ra), len(rb)) + 1)
                     if i >= min(len(ra), len(rb)) or ra[i] != rb[i])
            print()
            print("首个差异 %s @%d" % (t["id"], k))
            print("  MATH : …%s…" % ra[max(0, k - 40):k + 60].replace("\n", "⏎"))
            print("  CUDNN: …%s…" % rb[max(0, k - 40):k + 60].replace("\n", "⏎"))
            break
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
