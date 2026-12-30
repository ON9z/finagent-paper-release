# -*- coding: utf-8 -*-
"""OOM **第五量**：把「哪个 SDPA 后端在干活」钉死（⛔ 不再猜）。

第五量（`_oom_probe5_20261027.py`）实测到一半崩了，但已给出两条：
  - 后端开关默认全 True（flash / mem_efficient / math / cudnn）；
  - seq=2048 默认后端增量 **1.18 GiB**；
  - 强制 `FLASH_ATTENTION` ⇒ `RuntimeError: No available kernel`（**本机装不出 flash 核**）。

本件只回答一件事：**默认走的是不是 math**（math 会把 [1,28,S,S] 物化）。
手法：把 math 关掉，看它是**换到别的核**（峰值塌下来）还是**直接报 No available kernel**（⇒ 默认就是 math）。
⚠ 两条通路都打印，且都捕获异常 —— 上一件就是因为只捕获 OOM 而崩在半路，导致后面几格全是空的（准则 10：入口条件不成立也要红）。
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
    from torch.nn.attention import SDPBackend, sdpa_kernel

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
    print("[序列] 完整 %d · 权重基线 %.2f GiB"
          % (full.shape[1], torch.cuda.memory_allocated() / 2**30))

    def fwd(n, backends, tag):
        ids = full[:, :n].to(m.device)
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        base = torch.cuda.memory_allocated() / 2**30
        try:
            if backends is None:
                with torch.inference_mode():
                    out = m(input_ids=ids, logits_to_keep=1, use_cache=False)
            else:
                with sdpa_kernel(backends), torch.inference_mode():
                    out = m(input_ids=ids, logits_to_keep=1, use_cache=False)
            peak = torch.cuda.max_memory_allocated() / 2**30
            lg = out.logits[0, -1].float().cpu()
            del out
            print("  seq=%5d %-34s 峰值 %6.2f（增量 %6.2f）" % (n, tag, peak, peak - base))
            return lg
        except Exception as e:                              # ⚠ 全捕获：上一件就是漏了这个
            print("  seq=%5d %-34s ⛔ %s: %s"
                  % (n, tag, type(e).__name__, str(e).splitlines()[0][:110]))
            return None
        finally:
            import gc
            gc.collect()
            torch.cuda.empty_cache()

    N = 4096
    print()
    print("=" * 80)
    print("seq=%d · 只换后端" % N)
    print("=" * 80)
    ref = fwd(N, None, "默认（不指定）")
    eff = fwd(N, [SDPBackend.EFFICIENT_ATTENTION], "只允许 EFFICIENT")
    cud = fwd(N, [SDPBackend.CUDNN_ATTENTION], "只允许 CUDNN")
    mat = fwd(N, [SDPBackend.MATH], "只允许 MATH")
    print()
    torch.backends.cuda.enable_math_sdp(False)
    nomath = fwd(N, None, "全局关掉 math（默认顺序）")
    torch.backends.cuda.enable_math_sdp(True)

    print()
    for name, got in (("EFFICIENT", eff), ("CUDNN", cud), ("MATH", mat)):
        if ref is not None and got is not None:
            print("与「默认」最大绝对差（%s）= %.3e" % (name, (ref - got).abs().max().item()))
    print()
    print("⭐ 判读：")
    print("  · 若「只允许 MATH」的峰值 == 默认峰值 ⇒ 默认走的就是 math ⇒ 根因成立；")
    print("  · 若「全局关掉 math」直接报 No available kernel ⇒ 同上，且**没有替代核**；")
    print("  · 若 EFFICIENT/CUDNN 能跑且峰值塌下来 ⇒ 修法=换后端（⚠ 但要先看数值差）。")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
