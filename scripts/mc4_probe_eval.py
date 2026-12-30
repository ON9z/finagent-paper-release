# -*- coding: utf-8 -*-
"""MC-4 探针评测器 —— §6.6 Q4 过门条件② 的**本地实测** + §5 第 0 步的**诊断臂**。

⚠ 臂名与定义 = 顾问第 24 轮 **G3 表** 逐字（⛔ 不是我起的）：
  `docs/audit-20261008/deepseek-mc4-round24-probe-result-20261008.md`
  | 臂 | 定义 | 用途 |
  | `B_bf16`        | BF16 底模，⛔ 无 adapter | 上限参照 |
  | `R_bf16`        | BF16 底模 + **运行期** Δ，⛔ 不 merge | f16 运行期对照 |
  | `M_bf16`        | `merge(BF16 base, Δ)` | 旧甲，底模替换对照 |
  | `B_nf4`         | NF4 底模，⛔ 无 adapter | 量化基线 |
  | `R_nf4`         | NF4 底模 + **运行期** Δ，⛔ 不 merge | ⭐ NF4 服务候选 |
  | `M_dqnf4_fp16`  | `merge(dequant_NF4(base), Δ)`，**保持 bf16** | 隔离 dequant 底模替换 |
  | `M_nf4`         | `merge(dequant_NF4(base), Δ)`，**再 requant 回 NF4** | 旧乙 / 上一版的 `T_nf4` |

⭐ 为什么加 `R_*`（顾问第 24 轮 G1 逐字）：上一版我写「adapter 的 Δ 在 NF4 上 = 0」是
  **「真观察、假推广」** —— 「通过/失败逐条一致 ≠ 生成逐字一致，更 ≠ Δ 张量为零，更 ≠ 最终 NF4 权重逐位相同」。
  `R_nf4` 是**行为**判据：若 `S(R_nf4) > S(B_nf4)` ⇒ 是 **merge→requant 路径**吃掉了；若相等 ⇒ 即便不 requant 也无增益。
  ⚠ 权重层审计另在 `scripts/mc4_weight_audit.py`（顾问说那才是判 (i) 的**决定性**判据）。

⚠ 为什么本地跑（⛔ 不是绕路）：§6.6 Q4 过门条件**三选一**，② = 「f16 上 `S(M)−S(base) >= 1`」**不需要量化**。
  ⛔ 顾问第 24 轮 G4 逐字告诫：「**不要把 BNB NF4 的结果冒充 llama.cpp `_q4`**」⇒ 报告须写明 provider。
⚠ 顾问第 24 轮 G4 逐字：本量级（n=32/4 步/单 seed/天花板 28/32）**根本不够**支撑「量化吃掉训练增益」
  ⇒ 本件只出 **现象提示**，⛔ 不许写成结论。

⛔ 用 venv 跑；⛔ 不写生产库；⛔ 不打印任何凭据。
"""
from __future__ import annotations

import os

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import argparse
import gc
import json
import pathlib
import sys
import time
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
SNAP = ("C:/Users/<USER>/.cache/huggingface/hub/"
        "models--Qwen--Qwen2.5-3B-Instruct/snapshots/aa8e72537993ba99e69dfaafa59ed015b17504d1")

sys.path.insert(0, str(REPO / "evals"))
from run import SYSTEM, build_prompt, parse_json_reply, SCORERS        # noqa: E402

MAX_NEW = 256
TYPES = ("tool_call", "classify", "extract", "format")
ARMS = ("B_bf16", "R_bf16", "M_bf16", "B_nf4", "R_nf4", "M_dqnf4_fp16", "M_nf4")

ARM_DEF = {
    "B_bf16":       "BF16 底模，⛔ 无 adapter（上限参照）",
    "R_bf16":       "BF16 底模 + 运行期 Δ，⛔ 不 merge（f16 运行期对照）",
    "M_bf16":       "merge(BF16 base, Δ)（旧甲 / 底模替换对照）",
    "B_nf4":        "NF4 底模，⛔ 无 adapter（量化基线）",
    "R_nf4":        "NF4 底模 + 运行期 Δ，⛔ 不 merge（⭐ NF4 服务候选）",
    "M_dqnf4_fp16": "merge(dequant_NF4(base), Δ)，保持 bf16（隔离 dequant 底模替换）",
    "M_nf4":        "merge(dequant_NF4(base), Δ)，再 requant 回 NF4（旧乙）",
}


def load_rows(cdir: pathlib.Path) -> list[dict]:
    tasks = [json.loads(l) for l in (cdir / "tasks.jsonl").read_text(encoding="utf-8").splitlines()]
    return [{"id": t["id"], "type": t["type"], "task": t, "prompt": build_prompt(t)} for t in tasks]


def audit_repr(model) -> dict:
    """⭐ 读回**真实**表示（⛔ 不是读我给它起的名字）。

    ⚠ peft 的 LoRA 包装类**也叫** `Linear4bit`（`peft.tuners.lora.bnb.Linear4bit`），
      **且**它把 `.weight` **委托**给底层 `bnb.nn.Linear4bit` 的 `Params4bit`（`__getattr__` 透传）
      ⇒ ⛔ 按类名、或按 `hasattr(w,"quant_state")` 判**都会**把包装层一起数进去
      ⇒ 实测 `R_nf4` 数出 **504 = 252 底 + 252 包装**（⭐ 判据：`n_lora_wrapped_modules` 也是 252）。
      ⭐ 正解 = **按 `base_layer` 属性排掉 peft 包装层**（它的 `base_layer` 会被单独枚举到，⛔ 不丢层）。
    """
    kinds, wdtype, bq = Counter(), Counter(), Counter()
    n_lora = 0
    seen_w = set()                       # ⭐ 按**权重的身份**去重（⛔ 不按名字/类名）
    for _, m in model.named_modules():
        kinds[type(m).__name__] += 1
        if hasattr(m, "lora_A") and hasattr(m, "lora_B"):
            n_lora += 1
            continue                     # ⭐ peft 包装层：.weight 是【委托】来的，⛔ 不算一层底模
        w = getattr(m, "weight", None)
        if type(m).__name__ in ("Linear4bit", "Linear8bitLt") and hasattr(w, "quant_state"):
            key = (w.data_ptr(), tuple(w.shape))
            if key in seen_w:            # ⚠ 同一份打包权重被枚举两次 ⇒ 只数一次
                continue
            seen_w.add(key)
            wdtype[str(getattr(w, "dtype", None))] += 1
            bq[str(getattr(w, "bnb_quantized", None))] += 1
    n_q = sum(wdtype.values())
    # ⭐ 独立通路复核（换掉共因：⛔ 不走 `weight`/`quant_state`，⛔ 不走 dedup）：
    #    bnb 真类 `bitsandbytes.nn.modules.Linear4bit` vs peft 包装 `peft.tuners.lora.bnb.Linear4bit`
    n_bnb_cls = sum(1 for _, m in model.named_modules()
                    if type(m).__module__.startswith("bitsandbytes."))
    assert n_bnb_cls == n_q, f"两条独立通路口径不一致：按类 {n_bnb_cls} vs 按权重身份 {n_q}"
    return {"top_dtype": str(getattr(model, "dtype", None)),
            "n_quant_layers": n_q,
            "n_bnb_class_crosscheck": n_bnb_cls,     # ⭐ 独立通路；`assert` 已证两者相等
            "quant_weight_dtype": dict(wdtype),
            "quant_weight_bnb_quantized": dict(bq),
            "n_lora_wrapped_modules": n_lora,
            "lora_active": n_lora > 0,
            "verdict": ("NF4/4-bit 量化模型" if n_q else "全精度(bf16)模型")}


def gen_reply(model, tok, prompt: str) -> str:
    import torch
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    ids = tok(text, add_special_tokens=False, return_tensors="pt").input_ids.to(model.device)
    with torch.no_grad():
        out = model.generate(input_ids=ids, do_sample=False, max_new_tokens=MAX_NEW,
                             pad_token_id=tok.pad_token_id or tok.eos_token_id)
    return tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True)


def score_arm(model, tok, rows, name: str) -> dict:
    per = {t: [0, 0] for t in TYPES}
    details = []
    for r in rows:
        raw = gen_reply(model, tok, r["prompt"])
        resp = parse_json_reply(raw)
        if resp is None:
            ok, why = False, f"不是 JSON 对象: {raw[:60]!r}"
        else:
            ok, why = SCORERS[r["type"]](resp, r["task"]["criteria"])
        per[r["type"]][0 if ok else 1] += 1
        details.append({"id": r["id"], "type": r["type"], "ok": ok, "why": why})
    n_ok = sum(v[0] for v in per.values())
    n = sum(sum(v) for v in per.values())
    print(f"  == {name}: {n_ok}/{n}  " + " ".join(f"{t}={per[t][0]}/{sum(per[t])}" for t in TYPES),
          flush=True)
    return {"arm": name, "n_ok": n_ok, "n": n, "per_type": {t: per[t] for t in TYPES}, "details": details}


def _load(kind: str, torch, BitsAndBytesConfig):
    from transformers import AutoModelForCausalLM
    if "nf4" in kind or kind == "M_nf4":
        return AutoModelForCausalLM.from_pretrained(
            SNAP, quantization_config=BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True),
            device_map={"": 0})
    return AutoModelForCausalLM.from_pretrained(SNAP, dtype=torch.bfloat16, device_map={"": 0})


def build_arm(kind: str, adapter: str, torch, BitsAndBytesConfig):
    """⚠ 每次只驻留一个模型；`M_dqnf4_fp16` 走 CPU-dequant（8 GB 卡放不下两份底模）。"""
    from peft import PeftModel
    if kind == "M_dqnf4_fp16":
        return _dqnf4_to_bf16(adapter, torch, BitsAndBytesConfig)
    m = _load(kind, torch, BitsAndBytesConfig)
    if kind.startswith("R_"):                       # ⭐ 运行期 adapter，⛔ 不 merge
        m = PeftModel.from_pretrained(m, adapter)
    elif kind.startswith("M_"):                     # 合并
        m = PeftModel.from_pretrained(m, adapter)
        m = m.merge_and_unload()
    m.eval()
    return m


def _dqnf4_to_bf16(adapter: str, torch, BitsAndBytesConfig):
    """`merge(dequant_NF4(base), Δ)` 且**保持 bf16**（顾问 M_dqnf4_fp16）。

    ⚠ 做法：4-bit 底模与 bf16 副本**都放 CPU**（2.1 + 6.2 GB 内存），逐层 `dequantize_4bit`
      拷进去，最后**整份** `.to("cuda")` —— ⛔ 绕开 `merge_and_unload()` 在 4-bit 上的**惰性再量化**。
    ⚠ 上一版把打包权重 `.to("cuda")` 而 `quant_state` 留 CPU ⇒ `RuntimeError: CUDA error:
      an illegal memory access`（实测崩在这一行）⇒ 现在**全程 CPU 反量化**。
    """
    from transformers import AutoModelForCausalLM
    from peft import PeftModel
    import bitsandbytes.functional as BF
    m4 = AutoModelForCausalLM.from_pretrained(
        SNAP, quantization_config=BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True),
        device_map={"": "cpu"})
    mbf = AutoModelForCausalLM.from_pretrained(SNAP, dtype=torch.bfloat16, device_map={"": "cpu"})
    n_copied = 0
    for n, l4 in list(m4.named_modules()):
        if type(l4).__name__ == "Linear4bit":                   # ⚠ 全程 CPU，⛔ 不跨界
            w = BF.dequantize_4bit(l4.weight.data, l4.weight.quant_state).to(torch.bfloat16)
            mbf.get_submodule(n).weight.data.copy_(w)
            n_copied += 1
            del w
    del m4
    gc.collect()
    print(f"  [M_dqnf4_fp16] 已把 {n_copied} 个 Linear4bit 层反量化拷进 bf16 底模（CPU）", flush=True)
    mbf = mbf.to("cuda")
    m = PeftModel.from_pretrained(mbf, adapter)
    m = m.merge_and_unload()
    m.eval()
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="evals/frozen/mc4_probe_v1")
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--out", default="logs/tmp/_mc4/probe_eval.json")
    ap.add_argument("--arms", default=",".join(ARMS), help="逗号分隔，默认全部 7 条")
    a = ap.parse_args()

    from transformers import AutoTokenizer, BitsAndBytesConfig
    import torch

    cdir = (REPO / a.corpus).resolve()
    rows = load_rows(cdir)
    print("rows =", len(rows), {t: sum(1 for r in rows if r["type"] == t) for t in TYPES}, flush=True)
    tok = AutoTokenizer.from_pretrained(SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    arms, reprs = {}, {}
    want = [x.strip() for x in a.arms.split(",") if x.strip()]
    p = REPO / a.out
    p.parent.mkdir(parents=True, exist_ok=True)

    def write_json(done: bool) -> dict:
        """⚠ 每臂落一次盘 —— 崩溃/中断也留得下已完成的臂（⛔ 不把全部产出押在最后一步）。"""
        S = {k: v["n_ok"] for k, v in arms.items()}
        rep = _report(S, arms, reprs, want, done, cdir, a)
        p.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return rep

    for kind in want:
        print(f"\n=== 臂 {kind}：{ARM_DEF[kind]} ===", flush=True)
        m = build_arm(kind, a.adapter, torch, BitsAndBytesConfig)
        reprs[kind] = audit_repr(m)
        print("  repr =", json.dumps(reprs[kind], ensure_ascii=False), flush=True)
        arms[kind] = score_arm(m, tok, rows, kind)
        del m
        gc.collect()
        torch.cuda.empty_cache()
        write_json(done=False)                       # ⭐ 增量落盘
        print(f"  ⤷ 已增量落盘（{len(arms)}/{len(want)} 臂）", flush=True)

    rep = write_json(done=True)
    S = rep["S"]
    print("\n" + "=" * 72)
    for k in arms:
        print(f"  S({k:<13}) = {S[k]}/32")
    print(f"  Δ 运行期@f16 (R_bf16-B_bf16) = {rep['delta_runtime_f16']}")
    print(f"  Δ 合并@f16   (M_bf16-B_bf16) = {rep['delta_train_f16']}  ⇒ 条件② "
          f"{'✅ PASS' if rep['cond2_pass'] else '⛔ FAIL'}")
    print(f"  Δ 运行期@NF4 (R_nf4-B_nf4)   = {rep['delta_runtime_nf4']}  <- 顾问 G1 的行为判据")
    print(f"  Δ merge+requant@NF4 (M_nf4-B_nf4) = {rep['delta_merge_requant_nf4']}")
    print(f"  Δ dequant底模 merge 保 bf16 (M_dqnf4_fp16-B_bf16) = {rep['delta_dequantbase_merge_bf16']}")
    print(f"✅ 落盘 {p}")
    print("=" * 72)
    return 0


def _report(S, arms, reprs, want, done, cdir, a) -> dict:
    """把报告字典单独拿出来 —— 让增量落盘与最终落盘**共用同一个函数**（准则 32）。

    ⚠ `delta_*` 全部由**传进来的 `S`** 现算 —— 闭包捕获 `main` 里的 `S` 会在循环期未绑定（本文件一度真错）。
    """
    def d(x, y):
        return (S[x] - S[y]) if (x in S and y in S) else None

    return {
        "kind": "训练集拟合门禁（⚠ 评测集 = 训练集，N=32；⛔ 这不是泛化）",
        "provider": "transformers 本地（bf16 与 bitsandbytes-NF4）；⛔ 非 ollama、⛔ 非 GGUF/Q4_K_M",
        "scale_warning": ("顾问第 24 轮 G4：n=32 / 4 优化步 / 单 seed / 底模 f16 已 28/32（天花板）"
                          "⇒ 本件只出**现象提示**，⛔ 不足以支撑「量化吃掉训练增益」。"
                          "且 ⛔ 不得把 BNB NF4 的结果冒充 llama.cpp `_q4`。"),
        "arm_definition": {k: ARM_DEF[k] for k in arms},
        "arm_repr_measured": reprs,
        "corpus": str(cdir.relative_to(REPO)).replace("\\", "/"),
        "adapter": a.adapter, "max_new_tokens": MAX_NEW, "decoding": "greedy(do_sample=False)",
        "arms": {k: {"n_ok": v["n_ok"], "n": v["n"], "per_type": v["per_type"]} for k, v in arms.items()},
        "detailed": {k: v["details"] for k, v in arms.items()},
        "S": S,
        "delta_train_f16": d("M_bf16", "B_bf16"),          # 旧甲：底模替换合并
        "delta_runtime_f16": d("R_bf16", "B_bf16"),        # ⭐ 运行期 f16
        "delta_quant_burden_B": d("B_bf16", "B_nf4"),
        "delta_runtime_nf4": d("R_nf4", "B_nf4"),          # ⭐ 顾问 G1 的行为判据
        "delta_merge_requant_nf4": d("M_nf4", "B_nf4"),
        "delta_dequantbase_merge_bf16": d("M_dqnf4_fp16", "B_bf16"),
        "cond2_rule": "§6.6 Q4 ②：f16 上 S(M)-S(base) >= 1（≥32 题）",
        "cond2_pass": (d("M_bf16", "B_bf16") is not None and d("M_bf16", "B_bf16") >= 1),
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }


if __name__ == "__main__":
    raise SystemExit(main())
