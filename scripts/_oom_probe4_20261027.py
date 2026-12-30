# -*- coding: utf-8 -*-
"""OOM **第三量**：拆开 prefill 的账 —— 到底哪一块随 seq 超线性。

已排除（实测，⛔ 不是推断）：
  - H1 全量 logits **不是**主因：`logits_to_keep=1` 在**两臂里都已经被自动传进 forward**
    （钩子实测），而峰值一字不差（4096: 9.90 vs 9.90；5764: 两臂都 OOM）。
本件把 **一次 forward** 单独拎出来量（不带 generate 的解码循环）：
  A. `logits_to_keep=1` vs `logits_to_keep=seq` ⇒ **logits 那一块的净成本**；
  B. 峰值是否只出现在 prefill（forward），还是在解码循环里继续涨；
  C. 打印 CUDA 分配器按张量类别的前若干名（`memory_summary` 摘要），看最大块是谁。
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
CRASH_ID = "exd_0026"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def main() -> int:
    sys.path.insert(0, str(REPO / "scripts"))
    M = _load("mc4_probe_eval", REPO / "scripts/mc4_probe_eval.py")
    snaps = [d for d in glob.glob(SNAP7B_GLOB) if os.path.isfile(os.path.join(d, "config.json"))]
    snaps.sort(key=lambda d: os.path.getmtime(os.path.join(d, "config.json")))
    M.SNAP = snaps[-1]

    import torch
    from transformers import AutoTokenizer, BitsAndBytesConfig

    m = M.build_arm("R_nf4", str(ADAPTER), torch, BitsAndBytesConfig)
    tok = AutoTokenizer.from_pretrained(M.SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    task = None
    for line in TASKS.read_text(encoding="utf-8").splitlines():
        if line.strip() and json.loads(line)["id"] == CRASH_ID:
            task = json.loads(line)
            break
    msgs = [{"role": "system", "content": M.SYSTEM}, {"role": "user", "content": M.build_prompt(task)}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    full = tok(text, add_special_tokens=False, return_tensors="pt").input_ids
    print("[序列] 完整 %d tokens · 权重基线 %.2f GiB"
          % (full.shape[1], torch.cuda.memory_allocated() / 2**30))

    def fwd(n, l2k, tag):
        ids = full[:, :n].to(m.device)
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        base = torch.cuda.memory_allocated() / 2**30
        try:
            with torch.inference_mode():
                out = m(input_ids=ids, logits_to_keep=l2k, use_cache=False)
            peak = torch.cuda.max_memory_allocated() / 2**30
            lg = out.logits.shape
            del out
            print("  seq=%5d l2k=%-5s 峰值 %6.2f（增量 %6.2f）· logits 形状 %s   [%s]"
                  % (n, l2k, peak, peak - base, tuple(lg), tag))
        except RuntimeError as e:
            if "out of memory" not in str(e).lower():
                raise
            peak = torch.cuda.max_memory_allocated() / 2**30
            print("  seq=%5d l2k=%-5s ⛔ OOM（峰值 %6.2f）   [%s]" % (n, l2k, peak, tag))
        finally:
            import gc
            gc.collect()
            torch.cuda.empty_cache()

    print()
    print("=" * 78)
    print("A. 单次 forward（use_cache=False）—— logits 那一块的净成本")
    print("=" * 78)
    for n in (1024, 2048, 4096):
        fwd(n, 1, "只要最后一位的 logits")
        fwd(n, n, "全量 logits（本轮默认行为）")
        fwd(n, 1, "重复 1 —— 看是否可复现")

    print()
    print("=" * 78)
    print("B/C. 分配器视角：当前最大的活张量（前 12 名）")
    print("=" * 78)
    import io
    buf = io.StringIO()
    torch.cuda.memory_summary(device=None, abbreviated=True, file=buf)
    lines = [l for l in buf.getvalue().splitlines() if l.strip()]
    for l in lines[:26]:
        print("  " + l)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
