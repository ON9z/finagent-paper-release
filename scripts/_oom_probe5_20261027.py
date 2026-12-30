# -*- coding: utf-8 -*-
"""OOM **第四量**：是不是 SDPA 掉进了 math 后端（把 [1,28,S,S] 物化了）？

前四量的实测（⛔ 全部是读数，不是推理）：
  - 权重 nf4 驻留 **5.33 GiB**（8 GiB 卡 ⇒ 只剩 ~2.6 GiB）；
  - 单次 forward（`use_cache=False`）的峰值增量 **超线性**：1024→0.34 / 2048→1.18 / 4096→4.35 GiB；
  - `logits_to_keep` **不是**主因（1 vs seq 峰值一字不差，且它早就自动传进 forward 了）。

数量级吻合（⚠ 这一句是我的**推断**）：quad 系数 ≈ 278 B/token² ≈ 28 头 × 2 B × 5 个 S² 张量
  ⇒ 形状像 **math 后端**把注意力分数物化了。本件只测这一件事：
  同一序列、同一模型，**只换 SDPA 后端**，看峰值差多少。

判据（双向）：
  - 若 FLASH/EFFICIENT 下 4096 的增量从 4.35 GiB 塌到 ~0.6 GiB ⇒ 根因=math 后端；
  - 若三种后端**读数相同** ⇒ math 后端不是主因，⛔ 不许改后端。
⚠ 后端换了之后**数值可能微变**（不同 kernel 的累加次序）—— 本件顺带量最大绝对差。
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

    print("[后端开关] flash=%s · mem_efficient=%s · math=%s · cudnn=%s"
          % (torch.backends.cuda.flash_sdp_enabled(),
             torch.backends.cuda.mem_efficient_sdp_enabled(),
             torch.backends.cuda.math_sdp_enabled(),
             torch.backends.cuda.cudnn_sdp_enabled()))
    try:
        from torch.nn.attention import SDPBackend, sdpa_kernel
    except Exception as e:                                   # pragma: no cover
        print("⛔ 本机 torch 没有 sdpa_kernel：%s" % e)
        return 3

    task = None
    for line in TASKS.read_text(encoding="utf-8").splitlines():
        if line.strip() and json.loads(line)["id"] == CRASH_ID:
            task = json.loads(line)
            break
    msgs = [{"role": "system", "content": M.SYSTEM}, {"role": "user", "content": M.build_prompt(task)}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    full = tok(text, add_special_tokens=False, return_tensors="pt").input_ids
    print("[序列] 完整 %d · 权重基线 %.2f GiB"
          % (full.shape[1], torch.cuda.memory_allocated() / 2**30))

    def fwd(n, backend):
        ids = full[:, :n].to(m.device)
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        base = torch.cuda.memory_allocated() / 2**30
        ctx = sdpa_kernel(backend) if backend else _null()
        try:
            with ctx, torch.inference_mode():
                out = m(input_ids=ids, logits_to_keep=1, use_cache=False)
            peak = torch.cuda.max_memory_allocated() / 2**30
            lg = out.logits[0, -1].float().cpu()
            del out
            print("  seq=%5d %-22s 峰值 %6.2f（增量 %6.2f）"
                  % (n, backend.name if backend else "默认（不指定）", peak, peak - base))
            return lg
        except RuntimeError as e:
            if "out of memory" not in str(e).lower():
                raise
            print("  seq=%5d %-22s ⛔ OOM（峰值 %6.2f）"
                  % (n, backend.name if backend else "默认（不指定）",
                     torch.cuda.max_memory_allocated() / 2**30))
            return None
        finally:
            import gc
            gc.collect()
            torch.cuda.empty_cache()

    class _null:
        def __enter__(self):
            return None

        def __exit__(self, *a):
            return False

    print()
    print("=" * 78)
    print("后端 × 序列 的峰值矩阵")
    print("=" * 78)
    for n in (2048, 4096, 5764):
        ref = fwd(n, None)
        for be in (SDPBackend.FLASH_ATTENTION, SDPBackend.EFFICIENT_ATTENTION):
            got = fwd(n, be)
            if ref is not None and got is not None:
                print("       ↳ 与「默认」的最大绝对差 = %.3e" % (ref - got).abs().max().item())
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
