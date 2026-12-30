# -*- coding: utf-8 -*-
"""顾问清单里唯一没试过的那一项：`seq` 能不能到 1536 / 2048（**单步实测**，⛔ 不靠估算）。

⚠ 为什么值得花 5 分钟：`seq=1024` 只放得下 ~440 字正文（滑窗要做 9.6 窗/篇）。
   若 2048 跑得动，窗可以做到 ~1,800 字 ⇒ 窗数降到 ~2，推理成本降 5 倍。

⚠ 本件**不改训练器**：完全照抄 `mc4_qlora_train.py` 的建模型那几行（nf4 + GC(use_reentrant=False)
   + LoRA r16/alpha32/7 个 target），只把 seq 换掉，跑 **1 次 fwd+bwd**，读 `max_memory_allocated`。

用法：
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/_r2_mem_probe_20261027.py
"""
from __future__ import annotations

import gc
import glob
import os
import time
import pathlib
import sys

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

SNAP7B_GLOB = r"D:\hf-cache\hub\models--Qwen--Qwen2.5-7B-Instruct\snapshots\*"
SEQS = (1024, 1536, 2048)
TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def main() -> int:
    import torch
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

    snap = sorted(glob.glob(SNAP7B_GLOB))[-1]
    free, total = torch.cuda.mem_get_info()
    print("[GPU] free=%.0f MiB / total=%.0f MiB" % (free / 2**20, total / 2**20))
    if free / 2**20 < 7000:
        print("⚠ 可用显存 < 7000 MiB ⇒ 下面任何 OOM 都**不能**归因到 seq（先清场再跑）")

    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                             bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True)
    model = AutoModelForCausalLM.from_pretrained(snap, quantization_config=bnb, device_map={"": 0})
    model = prepare_model_for_kbit_training(
        model, use_gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False})
    model = get_peft_model(model, LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, bias="none",
        task_type="CAUSAL_LM", target_modules=TARGETS))
    model.config.use_cache = False
    model.train()
    base = torch.cuda.max_memory_allocated() / 2**20
    print("[模型就绪] 参数+LoRA 已占 %.0f MiB" % base)

    results = {}
    for seq in SEQS:
        torch.cuda.empty_cache()
        gc.collect()
        torch.cuda.reset_peak_memory_stats()
        ids = torch.randint(100, 150000, (1, seq), device="cuda")
        try:
            t0 = time.time()
            out = model(input_ids=ids, labels=ids)
            out.loss.backward()
            dt = time.time() - t0
            model.zero_grad(set_to_none=True)
            peak = torch.cuda.max_memory_allocated() / 2**20
            free_now, _ = torch.cuda.mem_get_info()
            results[seq] = "ok"
            print("[seq=%4d] fwd+bwd 完成 · %.2f s/步 · peak_alloc=%.0f MiB · 之后 free=%.0f MiB"
                  % (seq, dt, peak, free_now / 2**20))
        except torch.cuda.OutOfMemoryError as e:
            results[seq] = "OOM"
            print("[seq=%4d] ⛔ OOM：%s" % (seq, str(e).splitlines()[0][:160]))
        finally:
            del ids
            torch.cuda.empty_cache()
            gc.collect()

    print("\n结论：%s" % ", ".join("%d=%s" % kv for kv in results.items()))
    print("⚠ 单步 ≠ 227 步；⚠⚠ Windows/WDDM 在显存打满时**把页换到系统内存**而不是报 OOM"
          " ⇒ 「通过」⛔ 不等于「训得动」，要看 s/步 与峰值是否超过 %d MiB。" % (8188))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
