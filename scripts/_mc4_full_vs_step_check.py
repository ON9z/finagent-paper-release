# -*- coding: utf-8 -*-
"""full-chain vs step-window 目标 NLL 近似检查（v1.5 预注册验证；用本地学生模型，不是 DeepSeek API logprob）
比较同一 target 在：
  A) full_chain_prompt = 原题面 + 全部前驱步骤原文（不摘要，仅取能装进 seq 的样本）
  B) step_window_prompt = step_records 中 prompt（原题面+滑窗前驱+静态suffix）
下的 per-token NLL（在相同 target token mask 上）。
输出 paired ΔNLL(step-full) 均值/中位/95% bootstrap CI；Δ<0.05 nats/token 仅作必要非充分代理条件，
不达标只称 step-level 训练并披露分布偏移。
用法：python -X utf8 scripts/_mc4_full_vs_step_check.py --limit 20 [--adapter ...]
      python -X utf8 scripts/_mc4_full_vs_step_check.py --selftest
"""
from __future__ import annotations
import argparse, json, pathlib, random, statistics, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = pathlib.Path("logs/tmp/_mc4")
SNAP = r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
SYSTEM = "你是金融分析助手。按用户要求输出。"


def boot_ci(deltas, seed=20261216, B=2000):
    if not deltas: return None
    rng = random.Random(seed); n = len(deltas); means = []
    for _ in range(B):
        means.append(sum(deltas[rng.randrange(n)] for _ in range(n)) / n)
    means.sort()
    return {"mean": round(sum(deltas) / n, 5), "median": round(statistics.median(deltas), 5),
            "ci95": [round(means[int(0.025 * B)], 5), round(means[int(0.975 * B)], 5)], "n": n}


def decide(ci, thresh=0.05):
    if not ci: return "NO_DATA"
    # 必要不充分：mean 与 CI 上界都在阈值内；CI 跨 0 仍可标 proxy_ok 但提示不确定
    ok = abs(ci["mean"]) < thresh and ci["ci95"][1] < thresh and ci["ci95"][0] > -thresh
    return "PROXY_OK_NECESSARY_NOT_SUFFICIENT" if ok else "NOT_EQUIVALENT_STEP_ONLY"


def selftest():
    good = boot_ci([0.01, 0.02, 0.0, -0.01, 0.02, 0.015])
    bad = boot_ci([0.2, 0.3, 0.15, 0.4, 0.25])
    checks = {"good_ok": decide(good) == "PROXY_OK_NECESSARY_NOT_SUFFICIENT",
              "bad_red": decide(bad) == "NOT_EQUIVALENT_STEP_ONLY"}
    ok = all(checks.values())
    print("FULL_VS_STEP_SELFTEST", "PASS" if ok else "FAIL", {"checks": checks, "good": good, "bad": bad})
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--steps", default=str(TMP / "_v3_step_records.jsonl")); ap.add_argument("--clean", default=str(TMP / "_ds_teacher_clean.jsonl"))
    ap.add_argument("--adapter", default=""); ap.add_argument("--limit", type=int, default=20); ap.add_argument("--seq", type=int, default=3072)
    ap.add_argument("--system", default=SYSTEM); ap.add_argument("--pit-version", default=""); ap.add_argument("--out", default=str(TMP / "_v3_full_vs_step_check.json"))
    a = ap.parse_args()
    if a.selftest: return selftest()
    steps = [json.loads(l) for l in pathlib.Path(a.steps).read_text(encoding="utf-8").splitlines() if l.strip()]
    clean = {json.loads(l)["id"]: json.loads(l) for l in pathlib.Path(a.clean).read_text(encoding="utf-8").splitlines() if l.strip()}
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
    tok = AutoTokenizer.from_pretrained(SNAP)
    model = AutoModelForCausalLM.from_pretrained(SNAP, device_map={"": 0},
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True))
    if a.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.adapter)
    model.eval()
    from _mc4_step_records import split_steps_v2
    def nll(system, prompt, target):
        text = tok.apply_chat_template([{"role": "system", "content": system}, {"role": "user", "content": prompt}, {"role": "assistant", "content": target}], tokenize=False, add_generation_prompt=False)
        tgt_text = tok.apply_chat_template([{"role": "system", "content": system}, {"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True)
        ids = tok(text, add_special_tokens=False).input_ids
        ids_p = tok(tgt_text, add_special_tokens=False).input_ids
        if len(ids) > a.seq: return None
        n_t = len(ids) - len(ids_p)
        if n_t <= 0: return None
        enc = torch.tensor([ids], device="cuda")
        with torch.no_grad():
            try:
                out = model(input_ids=enc, logits_to_keep=n_t + 1)
                logits = out.logits[0, :n_t].float()
            except TypeError:
                out = model(input_ids=enc, use_cache=False)
                logits = out.logits[0, -n_t - 1:-1].float()
            lp = torch.log_softmax(logits, dim=-1)
            tgt = torch.tensor(ids[len(ids_p):], device="cuda")
            ce = -lp.gather(1, tgt[:, None]).squeeze(1)
            return float(ce.mean()), n_t
    deltas = []; used = []
    for rec in steps:
        if len(used) >= a.limit: break
        if a.pit_version and rec.get("pit_version") != a.pit_version: continue
        cr = clean.get(rec["record"])
        if not cr or not isinstance(cr.get("clean"), str): continue
        segs = split_steps_v2(cr["clean"])
        k = int(rec.get("step_num") or 0)
        if k <= 1 or rec.get("part_index") and rec.get("n_parts", 1) > 1: continue
        prefix = "\n\n".join(f"S{j} {segs[j]}" for j in range(1, k) if j in segs)
        base = cr.get("prompt") or ""
        full_prompt = base + "\n\n【前置步骤原文（完整链）】\n" + prefix + f"\n\n【任务】请只输出第 S{k} 步的原文内容（不要输出其他步骤）。"
        r_full = nll(a.system, full_prompt, rec["target"])
        if not r_full: continue
        r_step = nll(a.system, rec["prompt"], rec["target"])
        if not r_step: continue
        deltas.append(round(r_step[0] - r_full[0], 5)); used.append(rec["id"])
    ci = boot_ci(deltas); res = {"ts": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"), "deltas": deltas, "ci": ci,
                                 "decision": decide(ci), "ids": used, "threshold": 0.05,
                                 "note": "ΔNLL(step-full); <0.05 necessary not sufficient; 学生模型本地 NLL 不是 DeepSeek API logprob"}
    pathlib.Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("FULL_VS_STEP", json.dumps({k: res[k] for k in ("ci", "decision")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
