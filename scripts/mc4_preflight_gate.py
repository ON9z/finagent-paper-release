# -*- coding: utf-8 -*-
"""**训练前预检闸（pre-flight gate）** —— 2026-10-28 新建。

⭐ 为什么要有它（不是预防性设计，是 2026-10-28 的实伤）：
  D1 臂起跑时按「快态」估 ETA = 03:36；跑到第 3 小时进慢态（30 ms/token），
  真实 ETA 变成 **10-29 09:38**。⇒ 一次错误的启动成本 = **一整天的 GPU**，
  而这 15 小时**在第一个小时就能被测出来**。
  ⇒ 本脚本把「发现成本问题」从「跑 8 小时之后」挪到「起跑前 3 分钟」。

⛔ 它 **不** 训练、**不** 写 adapter、**不** 改任何产物；只读语料 + 出一份读数 JSON。

## 判据（任一不成立 ⇒ rc=2，⛔ 不打「可以起跑」）

  G1 投影墙钟  projected_h <= --budget-h
  G2 漂移比    round2/round1 的同桶中位 ms/token 比 <= --max-drift（默认 1.5）
  G3 显存      探针期间 `num_ooms` == 0，且 `allocated_bytes.all.peak` <= --max-peak-mb（默认 7400）

⚠ G2 的回答**只对探针长度有效**：探针 8 个 micro-step ≈ 2–4 分钟，
   而 D1 的慢态是在**第 3 小时**才出现的 ⇒ G2 绿 **⛔ 不保证**整轮不会进慢态。
   ⭐ 真正管整轮的是 **F2′（`logits_to_keep`，见预注册 §8/§9）**：它削掉的是**真实峰值**。
   ⇒ 本闸的定位：**挡住已知的超预算起跑**，不是「保证不漂」。

## 用法
    python -X utf8 scripts/mc4_preflight_gate.py --corpus-dir <dir> --budget-h 6
    python -X utf8 scripts/mc4_preflight_gate.py --smoke      # CPU 小模型，自证「能红」
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))


def _die(msg: str, code: int = 2):
    print("⛔ " + msg, file=sys.stderr)
    raise SystemExit(code)


def _stratify(lens: list[int], per_bucket: int = 2):
    """按 n 的四分位分桶，每桶取【最小 n】与【最大 n】各一条 ⇒ 保证长行一定进探针。"""
    order = sorted(range(len(lens)), key=lambda i: lens[i])
    k = max(1, len(order) // 4)
    buckets = [order[0:k], order[k:2 * k], order[2 * k:3 * k], order[3 * k:]]
    picks = []
    for b in buckets:
        if not b:
            continue
        picks.append(b[0])
        if len(b) > 1 and b[-1] != b[0]:
            picks.append(b[-1])
    return picks, buckets


def _project_ms_per_token(lens: list[int], idx: list[int], secs: list[float], buckets) -> dict:
    """每桶用实测 ms/token，再按行全部摊到整个语料。⛔ 不用「全局中位 × 总 token」。"""
    pairs = {}
    for i, s in zip(idx, secs):
        pairs.setdefault(i, []).append(s / max(1, lens[i]) * 1000.0)
    per_bucket = []
    for b in buckets:
        vals = []
        for i in b:
            vals.extend(pairs.get(i, []))
        per_bucket.append(statistics.median(vals) if vals else None)
    return {"per_bucket_ms_per_token": per_bucket}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus-dir", default="")
    ap.add_argument("--budget-h", type=float, default=6.0)
    ap.add_argument("--max-drift", type=float, default=1.5)
    ap.add_argument("--max-peak-mb", type=float, default=7400.0)
    ap.add_argument("--seq", type=int, default=1024)
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--accum", type=int, default=16)
    ap.add_argument("--out", default="")
    ap.add_argument("--smoke", action="store_true",
                    help="CPU 小模型自证：故意给 0 预算 ⇒ 必须 rc=2")
    a = ap.parse_args()

    if a.smoke and a.budget_h <= 0:
        a.budget_h = 0.0

    # ── 1. 语料（复用训练器自己的 load_corpus / encode，⛔ 不另写一个尺子）
    from transformers import AutoTokenizer
    import mc4_qlora_train as T

    cdir = pathlib.Path(a.corpus_dir) if a.corpus_dir else (REPO / "logs/tmp/_mc4/r2_corpus_20261027/d1_mix")
    if not cdir.exists():
        _die("缺语料目录 %s" % cdir)
    rows = T.load_corpus(cdir)
    # ⚠ `T.SNAP` 在 import 时是空串（由训练器 main() 按 --base 覆写）⇒ 这里必须自己解析一次。
    #   实测踩过：直接 `from_pretrained(T.SNAP)` 报
    #   `Repo id must use alphanumeric chars ... maximum length is 96: ''`
    T.SNAP = T.resolve_snap("7b")
    tok = AutoTokenizer.from_pretrained(T.SNAP, trust_remote_code=True)
    enc, lens = [], []
    for r in rows:
        e = T.encode(tok, r, a.seq)
        if e is None:
            continue
        enc.append(e)
        lens.append(len(e[0]))
    if not enc:
        _die("编码后 0 行")
    n_dropped = len(rows) - len(enc)

    idx, buckets = _stratify(lens, 2)

    # ── 2. 模型
    if a.smoke:
        import torch
        from transformers import Qwen2Config, Qwen2ForCausalLM
        # ⚠ 小模型的词表必须**装得下真 token**：写死 1000 时实测 `IndexError: index out of range in self`
        #   （embedding 收到 151xxx）。⇒ 从语料实测的最大 id 推出。
        vmax = max(max(ids) for ids, _ in enc) + 1
        cfg = Qwen2Config(vocab_size=vmax, hidden_size=64, num_hidden_layers=2,
                          num_attention_heads=4, num_key_value_heads=2,
                          intermediate_size=128, max_position_embeddings=a.seq)
        model = Qwen2ForCausalLM(cfg).eval()
        dev = "cpu"
    else:
        import torch
        from transformers import AutoModelForCausalLM, BitsAndBytesConfig
        if not torch.cuda.is_available():
            _die("CUDA 不可用 —— 预检闸必须在真卡上跑")
        bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                 bnb_4bit_compute_dtype=torch.bfloat16,
                                 bnb_4bit_use_double_quant=True)
        model = AutoModelForCausalLM.from_pretrained(T.SNAP, quantization_config=bnb,
                                                     device_map={"": 0})
        dev = "cuda"
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})

    def one_step(i: int) -> float:
        import torch
        ids, labs = enc[i]
        x = torch.tensor([ids], device=dev)
        y = torch.tensor([labs], device=dev)
        t0 = time.perf_counter()
        out = model(input_ids=x, attention_mask=torch.ones_like(x), labels=y)
        out.loss.backward()
        if dev == "cuda":
            torch.cuda.synchronize()
        dt = time.perf_counter() - t0
        model.zero_grad(set_to_none=True)
        return dt

    # ── 3. 两轮同序探针（第二轮 = 漂移对照）
    rounds = []
    for _ in range(2):
        secs = [one_step(i) for i in idx]
        rounds.append(secs)

    proj = []
    for secs in rounds:
        pb = _project_ms_per_token(lens, idx, secs, buckets)
        mst = pb["per_bucket_ms_per_token"]
        # 每桶：Σn × ms/token
        tot_s = 0.0
        for b, m in zip(buckets, mst):
            if m is None:
                _die("有桶没采到样 —— 分桶逻辑坏了")
            tot_s += sum(lens[i] for i in b) * m / 1000.0
        proj.append(tot_s * a.epochs)

    drift = 1.0
    r1 = statistics.median(s / max(1, lens[i]) for s, i in zip(rounds[0], idx))
    r2 = statistics.median(s / max(1, lens[i]) for s, i in zip(rounds[1], idx))
    if r1 > 0:
        drift = r2 / r1

    mem = {}
    if dev == "cuda":
        import torch
        st = torch.cuda.memory_stats()
        for k in ("allocated_bytes.all.peak", "reserved_bytes.all.peak",
                  "inactive_split_bytes.all.peak", "num_ooms", "num_alloc_retries"):
            mem[k] = st.get(k, 0)

    peak_mb = mem.get("allocated_bytes.all.peak", 0) / 2 ** 20
    projected_h = max(proj) / 3600.0

    res = {
        "_what": "训练前预检闸读数", "_corpus_dir": str(cdir),
        "_n_rows": len(rows), "_n_encoded": len(enc), "_n_dropped_over_seq": n_dropped,
        "_probe_idx": idx, "_probe_n": [lens[i] for i in idx],
        "_round_secs": rounds,
        "_bucket_n_rows": [len(b) for b in buckets],
        "_bucket_n_median": [statistics.median([lens[i] for i in b]) for b in buckets],
        "_projected_h_per_round": [p / 3600.0 for p in proj],
        "_drift_ratio": drift, "_allocated_peak_mb": peak_mb,
        "_mem_stats": mem,
        "_budget_h": a.budget_h, "_max_drift": a.max_drift, "_max_peak_mb": a.max_peak_mb,
    }

    fails = []
    if projected_h > a.budget_h:
        fails.append("G1 投影 %.2f h > 预算 %.2f h" % (projected_h, a.budget_h))
    if drift > a.max_drift:
        fails.append("G2 漂移 %.2fx > %.2fx" % (drift, a.max_drift))
    if mem.get("num_ooms", 0) > 0:
        fails.append("G3 num_ooms=%d" % mem["num_ooms"])
    if dev == "cuda" and peak_mb > a.max_peak_mb:
        fails.append("G3 峰值 %.0f MB > %.0f MB" % (peak_mb, a.max_peak_mb))
    res["_fails"] = fails
    res["_rc"] = 2 if fails else 0

    print("语料 %d 行（编码 %d，超 seq 丢弃 %d）" % (len(rows), len(enc), n_dropped))
    print("探针 n = %s" % res["_probe_n"])
    print("每桶(按 n 四分位)行数 = %s  中位 n = %s" % (res["_bucket_n_rows"], res["_bucket_n_median"]))
    print("投影墙钟 = %.2f h（两轮）" % projected_h)
    print("漂移比 = %.2fx（阈值 %.2f）" % (drift, a.max_drift))
    if dev == "cuda":
        print("allocated peak = %.0f MB（阈值 %.0f）" % (peak_mb, a.max_peak_mb))
    if fails:
        print("⛔ 不许起跑：")
        for f in fails:
            print("   - " + f)
    else:
        print("✅ 三道全过（⚠ 只对探针长度有效，见文件头）")

    if a.out:
        p = pathlib.Path(a.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print("读数 → %s" % p)
    return res["_rc"]


if __name__ == "__main__":
    raise SystemExit(main())
