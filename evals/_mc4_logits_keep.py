# -*- coding: utf-8 -*-
"""**只对监督段算 logits**（`logits_to_keep`）—— 把 rat 语料的显存从 11.3 GB 压回 9.8 GB 的那一刀。

═══ 它为什么存在（2026-10-19 实测，逐条可复跑）═══
`arms_L0_rat` 与原样训练器一起跑，第一步就慢 11×（876 s / 16 iter）。先量后改：
  · 语料长度（7B tokenizer）：`arms_L0` 总长均值 353 · `arms_L0_rat` 642（**1.82×**）
    ⇒ **长度本身解释不了 11×**；
  · 受控对照（`logs/tmp/_mc4/_smoke_pad.py`：把 `arms_L0` 的**题面**补长到 rat 的逐行总长、
    监督段仍是裸 JSON）⇒ **51.09 s/iter · peak_res 11300 MiB**，与 rat 的 50.66 s/iter 同一读数
    ⇒ ⭐ 慢的**不是理由内容**，是**序列长度**；
  · 单条实测（`logs/tmp/_mc4/_gc_check.py`）：检查点**是开着的**（`is_gradient_checkpointing=True`），
    但 L=355→660 的活体分配 +819 MiB（≈2.7 MiB/token）——远超「检查点后每层只留输入」的量级。
  ⇒ 大头 = **L×152064 的 logits + 其 fp32 上采样 + 梯度**；而监督段只占其中 ~143/642 个位置，
    其余 ~500 个位置的 logits **算完就丢**。

═══ 它做了什么 ═══
把 `model(input_ids=…, labels=y)` 换成：**不传 labels**、只对 `hidden[first_sup-1 : L]` 算 logits，
再用**同一个** `ForCausalLMLoss`（transformers 自带）对 `shift_labels` 求损失。
⭐ 遮罩/截断/分词一个字节没动（仍由冻结的 `T.encode` 产出 `labels`）。

═══ 等价性（⛔ 不是「逐位相等」，实测数字写在下面）═══
3 条真实样本（L=112 / 518 / 1024，`lora_dropout=0` 消随机性，`logs/tmp/_mc4/_logitskeep_check.py`）：
  loss 相对差 **9.3e-8 / 1.5e-7 / 0**；`Σ|grad|` 相对差 **4.9e-4 / 0 / 4.6e-4**。
⚠ 差异来自 **bf16 GEMM 在不同张量形状下的归约顺序**（同一行 loss 有两个方向：一条逐位相等、
  另一条差 1e-7）⇒ 正确说法是「**数值等价到 bf16 归约噪声量级**」，⛔ 不是「完全一样」。
⚠⚠ 第一次量等价时**我自己的量具错了**：两次 forward 都开着 `lora_dropout=0.05` ⇒ 抽到两个不同 mask，
  量到的是 dropout 噪声（1e-3 级）。改成 `lora_dropout=0` 重测才有上面这组数。

═══ 它违反了哪条成文约束（用户 2026-10-19 13:00 裁定采用）═══
`logs/tmp/_mc4/_train7b_student.py:8` 逐字：「⛔ 不做任何「降显存」优化（会引入第二个自变量）」。
⇒ 该条的理由是「引入第二个自变量」；本次的处置 = **成对使用**（rat 与同 seed 基线**都**走本入口）
  ⇒ 这一对之间**仍只差语料**。⚠ 但它与其他 seed 的 vanilla 臂**不是同一实现** ⇒ 跨 seed 比较要写明。
"""
from __future__ import annotations

import inspect
import sys

import torch
from transformers.loss.loss_utils import ForCausalLMLoss


def install(model, *, verbose: bool = True) -> None:
    """把 `logits_to_keep` 装在**训练器实际会调用的那个对象**上（PeftModel 实例）。"""
    base = getattr(getattr(model, "base_model", None), "model", model)
    if "logits_to_keep" not in inspect.signature(base.forward).parameters:
        raise SystemExit("⛔ 该 transformers 版本的 forward 没有 `logits_to_keep` ⇒ 本刀不适用")
    vocab = int(model.config.vocab_size)
    orig = model.forward
    state = {"n": 0, "saved": 0}

    def fwd(input_ids=None, attention_mask=None, labels=None, **kw):
        if labels is None:                                  # 推理路径：原样
            return orig(input_ids=input_ids, attention_mask=attention_mask, **kw)
        L = int(input_ids.shape[1])
        sup = (labels[0] != -100).nonzero().flatten()
        if sup.numel() == 0:
            raise SystemExit("⛔ 这条样本没有监督 token —— 冻结的 encode 不该产出它")
        keep = min(L, L - int(sup[0]) + 1)                   # 覆盖 hidden[first-1 .. L-1]
        if keep >= L:                                        # 监督段从 0 开始 ⇒ 省不到，但仍正确
            out = orig(input_ids=input_ids, attention_mask=attention_mask, labels=labels, **kw)
            state["n"] += 1
            return out
        out = orig(input_ids=input_ids, attention_mask=attention_mask,
                   labels=None, logits_to_keep=keep, **kw)
        pad = torch.nn.functional.pad(labels, (0, 1), value=-100)
        shift = pad[:, 1:][:, L - keep:]
        loss = ForCausalLMLoss(logits=out.logits, labels=None, vocab_size=vocab, shift_labels=shift)
        if not loss.requires_grad:
            raise SystemExit("⛔ keep 版 loss 不在计算图上 ⇒ 反传会静默空转")
        state["n"] += 1
        state["saved"] += L - keep
        if state["n"] == 1 and verbose:
            print(f"[logits_keep] 已接线：首条 L={L} 监督 {int(sup.numel())} 个 · "
                  f"logits 只算最后 {keep} 个位置（省 {L - keep} 个）", flush=True)
        return type(out)(loss=loss, logits=out.logits)

    model.forward = fwd
    print(f"[logits_keep] install OK · vocab={vocab} · 装在 {type(model).__name__} 上"
          f"（base={type(base).__name__}）", flush=True)


if __name__ == "__main__":
    print(__doc__)
    sys.exit(0)
