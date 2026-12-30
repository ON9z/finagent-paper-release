# -*- coding: utf-8 -*-
"""MC-4 训练栈【运行期自证】—— 下载 6 GB 权重之前的硬门禁。

出处（⛔ 不是我写的处方，是顾问逐字给的）:
  `docs/audit-20261008/deepseek-mc4-round11-20261008.md` Q3；
  它逐字写「**硬门禁：这段失败，不准进入 6 GB 权重下载步骤。**」

为什么必须有这一步（[[work-style-mechanism-must-be-measured]]）:
  ⚠ `pip check` 只证「名册不打架」⇒ ⛔ **不证**「运行期它们真能协同」。
  本脚本**不下载任何 HF 权重**：它只造一个极小随机 LLaMA，存到临时目录，
  再用 4-bit NF4 + LoRA 加载，做一次 forward / backward / optimizer step。
  ⇒ 通过 = `torch + transformers + bitsandbytes + peft + accelerate` 五者真能协同。

⛔ 必须用 **venv 的解释器** 跑（父环境没有 peft/accelerate/bitsandbytes/datasets）：
    C:/Users/<USER>\\venvs\\train-qlora\\Scripts\\python.exe -X utf8 scripts\\mc4_qlora_smoke.py
⛔ 只读仓外文件系统（临时目录）+ ⛔ 不连网（`HF_HUB_OFFLINE=1` 在 import 之前设）。
"""
from __future__ import annotations

import os

# ⚠ 必须在 import transformers / huggingface_hub 之前设 —— 否则它可能已去连网
os.environ["HF_HUB_OFFLINE"] = "1"

import math
import sys
import tempfile


def _die(msg: str, code: int = 1) -> int:
    print()
    print("=" * 72)
    print("⛔ 自证 FAIL ⇒ **不准进入 6 GB 权重下载步骤**（round11 Q3 硬门禁）")
    print("   " + msg)
    print("=" * 72)
    return code


def main() -> int:
    # ── 0. 先证「跑的是 venv，不是父环境」（准则 14：跑着的那份是哪一个）
    print("python      =", sys.executable)
    print("sys.prefix  =", sys.prefix)
    if "train-qlora" not in sys.prefix:
        return _die("当前解释器不是 train-qlora venv ⇒ 跑错解释器了"
                    "（父环境没有 peft/accelerate/bitsandbytes/datasets）")

    try:
        import torch
        import transformers
        import sentence_transformers
        import peft
        import accelerate
        import bitsandbytes
        import datasets
    except Exception as e:                                   # pragma: no cover
        return _die("import 阶段就炸了: %r" % (e,))

    from transformers import AutoModelForCausalLM, BitsAndBytesConfig, LlamaConfig
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from sentence_transformers import SentenceTransformer  # noqa: F401  ⭐ 证明记忆子系统仍可 import

    print("torch                 ", torch.__version__, "| cuda_avail", torch.cuda.is_available(),
          "| cuda", torch.version.cuda)
    print("transformers          ", transformers.__version__)
    print("sentence_transformers ", sentence_transformers.__version__)
    print("peft                  ", peft.__version__)
    print("accelerate            ", accelerate.__version__)
    print("bitsandbytes          ", bitsandbytes.__version__)
    print("datasets              ", datasets.__version__)
    print("SentenceTransformer import OK")

    # ── 1. 版本断言（逐字照 round11 Q3）
    checks = [
        ("transformers", transformers.__version__, "5.15.1"),
        ("sentence_transformers", sentence_transformers.__version__, "6.0.0"),
        ("peft", peft.__version__, "0.21.2"),
        ("accelerate", accelerate.__version__, "1.15.0"),
        ("bitsandbytes", bitsandbytes.__version__, "0.50.2"),
        ("datasets", datasets.__version__, "5.1.0"),
    ]
    for name, got, want in checks:
        if not got.startswith(want):
            return _die("版本不符: %s 实际 %s，期望以 %s 开头" % (name, got, want))
    if not torch.cuda.is_available():
        return _die("torch.cuda.is_available() = False —— "
                    "QLoRA 4-bit 需要 CUDA；此处失败就停止，不要下 6GB 权重")
    # ⭐ 2026-10-08 新增（顾问第 21 轮 H5）：本门改 compute fp16 → bf16，故**先证硬件支持**。
    #   ⛔ 不支持 ⇒ 不许强上，必须回 fp16 并把设计件 §6.6 Q5 的 bf16 标为「本机不可执行」。
    if not torch.cuda.is_bf16_supported():
        return _die("torch.cuda.is_bf16_supported() = False ⇒ 硬件不支持 bf16 —— "
                    "⛔ 不许强上；回 fp16 并把 Q5 的 bf16 标为不可执行，或换机器")

    # ── 2. 极小随机 LLaMA（⛔ 不下载任何权重）
    tmp = tempfile.mkdtemp(prefix="qlora-smoke-")
    cfg = LlamaConfig(
        vocab_size=128,
        hidden_size=64,
        intermediate_size=128,
        num_hidden_layers=2,
        num_attention_heads=4,
        num_key_value_heads=4,
        max_position_embeddings=64,
    )
    base = AutoModelForCausalLM.from_config(cfg)
    base.save_pretrained(tmp)
    print("tmp =", tmp)

    # ── 3. 4-bit NF4 + LoRA
    # ⭐ 2026-10-08 改 fp16 → bf16（顾问第 21 轮 H5 裁决 + 上面硬件实测支持 bf16）。
    #   依据：设计件 §6.6 Q5 指定 compute bf16，而本门原先逐字记录 fp16、
    #   且自己写着「若日后改 bf16 必须重跑本门」⇒ ⭐ **本次即那次重跑**（⛔ 不是改了就算）。
    COMPUTE_DTYPE = torch.bfloat16
    bnb_cfg = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=COMPUTE_DTYPE,
        bnb_4bit_use_double_quant=True,
    )
    model = AutoModelForCausalLM.from_pretrained(tmp, quantization_config=bnb_cfg, device_map={"": 0})

    # ── 3b. 运行期自证：读回**真实** compute_dtype（准则 06：⛔ 不是读我自己写的那一行）
    #   ⚠ `Linear4bit.compute_dtype` 由 bnb 从 config 派生 ⇒ 源码若仍是 fp16 这里就变红。
    _rt = None
    for _n, _m in model.named_modules():
        if type(_m).__name__ == "Linear4bit":
            _rt = getattr(_m, "compute_dtype", None)
            break
    print("runtime Linear4bit.compute_dtype =", _rt)
    if _rt != COMPUTE_DTYPE:
        return _die("运行期 compute_dtype=%r 与请求的 %r 不符 ⇒ 这一份不是 bf16 那份"
                    "（⛔ 不许拿「源码里改过了」当证据）" % (_rt, COMPUTE_DTYPE))

    model = prepare_model_for_kbit_training(model)

    lora_cfg = LoraConfig(
        r=4,
        lora_alpha=8,
        lora_dropout=0.0,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=["q_proj", "v_proj"],
    )
    model = get_peft_model(model, lora_cfg)
    model.print_trainable_parameters()

    # ── 4. forward + backward + optimizer step
    ids = torch.randint(0, cfg.vocab_size, (2, 16), device="cuda")
    out = model(input_ids=ids, labels=ids)
    loss = out.loss
    loss.backward()
    print("loss =", float(loss.detach().cpu()))
    if not math.isfinite(float(loss.detach().cpu())):
        return _die("loss 非有限（NaN/Inf）⇒ bf16 这条路在这台机器上蹦了")

    opt = bitsandbytes.optim.PagedAdamW8bit(
        (p for p in model.parameters() if p.requires_grad), lr=1e-4)
    opt.step()
    opt.zero_grad()

    print()
    print("=" * 72)
    print("✅ 自证 PASS: transformers + bitsandbytes 4bit(nf4) + peft + torch "
          "forward/backward/PagedAdamW8bit step 全通")
    print("   ⇒ 允许进入下一步（合成数据 / 下权重）。")
    print("   ⭐ 记录本次选中的 compute_dtype = torch.bfloat16 "
          "（2026-10-08 由 fp16 改来，顾问第 21 轮 H5；本机 is_bf16_supported=True）")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
