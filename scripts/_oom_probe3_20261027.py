# -*- coding: utf-8 -*-
"""OOM **修法验证**：同一进程里，只差一个参数 `logits_to_keep=1`，量峰值。

第二量（`_oom_probe2_20261027.py`）已定性：
  - nf4 权重驻留 **5.33 GiB**（8 GiB 卡 ⇒ 只剩 ~2.6 GiB 给激活）；
  - 峰值**增量随 seq 超线性**：512→0.22 / 1024→0.39 / 2048→1.28 / 4096→4.56 GiB，5764 ⇒ OOM；
  - `prepare_inputs_for_generation` **双向夹逼**：传了 `logits_to_keep` 它就在返回里，不传就没有。
⚠ 但第一量里「臂 2 传了 `logits_to_keep=1` 仍 OOM 且峰值一模一样」⇒
  **必须证明它真的到达了 forward**，否则这是一次假修复（准则 09 接线 ≠ 生效）。

本件唯一要回答：**带 `logits_to_keep=1` 时，峰值降到多少、5764 能不能跑完。**
判据：若 seq=4096 的峰值从 9.90 GiB 降到 ~6 GiB 且 5764 不再 OOM ⇒ 修复成立。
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
    M.MAX_NEW = 4

    import torch
    from transformers import AutoTokenizer, BitsAndBytesConfig

    m = M.build_arm("R_nf4", str(ADAPTER), torch, BitsAndBytesConfig)
    tok = AutoTokenizer.from_pretrained(M.SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    # ── 接线自证：拿**真正的 forward** 挂钩子，看 kwargs 里有没有 logits_to_keep ──
    seen = {}

    def _hook(_mod, _inp, kwargs):
        seen["logits_to_keep"] = kwargs.get("logits_to_keep", "<缺>")

    tgt = m.base_model.model          # Qwen2ForCausalLM（真正跑 forward 的那一层）
    h = tgt.register_forward_pre_hook(_hook, with_kwargs=True)
    print("[钩子] 挂在 %s.forward" % (type(tgt).__module__ + "." + type(tgt).__name__))

    task = None
    for line in TASKS.read_text(encoding="utf-8").splitlines():
        if line.strip() and json.loads(line)["id"] == CRASH_ID:
            task = json.loads(line)
            break
    msgs = [{"role": "system", "content": M.SYSTEM}, {"role": "user", "content": M.build_prompt(task)}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    full = tok(text, add_special_tokens=False, return_tensors="pt").input_ids
    print("[序列] 完整 %d tokens" % full.shape[1])

    def run(n, extra):
        ids = full[:, :n].to(m.device)
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        base = torch.cuda.memory_allocated() / 2**30
        seen.clear()
        try:
            with torch.no_grad():
                m.generate(input_ids=ids, do_sample=False, max_new_tokens=4,
                           pad_token_id=tok.pad_token_id or tok.eos_token_id, **extra)
            peak = torch.cuda.max_memory_allocated() / 2**30
            print("  seq=%5d %-22s 峰值 %6.2f GiB（增量 %6.2f）· forward 收到 logits_to_keep=%s"
                  % (n, "+logits_to_keep=1" if extra else "原样", peak, peak - base,
                     seen.get("logits_to_keep", "<未调用>")))
            return peak
        except RuntimeError as e:
            if "out of memory" not in str(e).lower():
                raise
            peak = torch.cuda.max_memory_allocated() / 2**30
            print("  seq=%5d %-22s ⛔ OOM（峰值 %6.2f）· forward 收到 logits_to_keep=%s"
                  % (n, "+logits_to_keep=1" if extra else "原样", peak,
                     seen.get("logits_to_keep", "<未调用>")))
            return None
        finally:
            import gc
            gc.collect()
            torch.cuda.empty_cache()

    print()
    print("=" * 74)
    print("同一进程 · 同一模型 · 只差一个参数")
    print("=" * 74)
    for n in (4096, 5764):
        run(n, {})
        run(n, {"logits_to_keep": 1})
    h.remove()
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
