# -*- coding: utf-8 -*-
"""第二能力面（抽取）· **学生臂**评测（7B · v5 adapter · 同一个冻结引擎）。

⚠ 复用 `scripts/mc4_probe_eval.py` 的 `gen_reply / parse_json_reply / build_prompt`（⛔ 不改源文件），
   **只换判分函数** —— 唯一自变量 = 「用哪把尺」。
⚠ 为什么必须换：`run.SCORERS["extract"]`（= `_score_extract`）的 `_norm` 会把 6 位代码数值化，
   `000519` vs `519` 判等（当场实测，见 `EXTRACT_SCORER_DECISION_20261027.md` §2）。
   若学生用 `_score_extract`、老师用本件那把尺 ⇒ **两臂口径不同**，判决整体作废。
⚠ 接线自证（准则 09）：开跑前必须打印「本次实际调用的判分函数是不是本件那把」。
⚠ 单卡 8 GB ⇒ 不与其他 GPU 任务并发（并发实测 `rc=139`）。

## 2026-10-27 13:1x 那次崩（CUDA OOM）与修法 —— ⛔ 不是「调小参数」，是换注意力后端

实测根因（诊断脚本 `_oom_probe{,2,3,4,5,6,7}_20261027.py`，⛔ 全部是读数）：
- 权重 nf4 驻留 **5.33 GiB**（8 GiB 卡 ⇒ 激活只剩 ~2.6 GiB 余量）；
- 单次 forward 峰值**超线性**：1024→0.34 / 2048→1.18 / 4096→4.35 GiB；5764 ⇒ OOM；
- `logits_to_keep` **不是**主因（1 vs seq 峰值一字不差，且它早被 transformers 自动传进 forward）；
- ⭐ 真因：Qwen2.5-7B 是 GQA（Q 28 头 / K,V 4 头）⇒ torch 的 flash 与 mem-efficient **两个融合核都拒绝**
  （`both fused kernels require query, key and value to have the same num_heads`），
  而本机 torch **没编 flash** ⇒ **默认掉进 math**，math 把 `[1,28,S,S]` 物化；
- 判据（双向）：只允许 MATH 的峰值 == 默认峰值（logits 最大绝对差 **0.000e+00**）；
  允许 CUDNN 优先则 4096 的增量 **4.36 → 1.03 GiB**。
- 等价性实测（`_oom_probe7`，8 题短题，两臂只差后端）：**逐字相同 8/8 · 判分相同 8/8**。
  ⚠ 只在「math 跑得动的那段长度（≤~2.5k tokens）」能比 —— 长题上 math 根本跑不完，
  那里不存在可比对象，选择是「CUDNN 或什么都没有」。

⇒ 本件用 `sdpa_kernel([CUDNN_ATTENTION, MATH])`：**prefill 落 CUDNN，解码步（S=1，CUDNN 核不可用）落回 math**。

## 增量落盘 / 断点续跑

逐题追加到 `student_extract_20261027.jsonl`；开跑先读已有 id 并跳过。
（⚠ 上一版只在最后写一次 ⇒ 崩一次丢掉已跑的 25 题。单题 OOM 现在记 `err=oom` 后继续，不终止整轮。）

用法：
  python -X utf8 scripts/_extract_student_20261027.py --dry
  python -X utf8 scripts/_extract_student_20261027.py --run
"""
from __future__ import annotations

import argparse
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
OUT = REPO / "logs/tmp/_mc4/extract_face_20261027/student_extract_20261027.json"
PART = OUT.with_suffix(".jsonl")          # ⭐ 断点：逐题追加，崩溃不丢已完成的题
MAX_NEW = 1024          # ⚠ 与老师 `max_tokens=1200` 同量级；⛔ 不是「学生更笨」的借口


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def resolve_snap() -> str:
    c = [d for d in glob.glob(SNAP7B_GLOB) if os.path.isfile(os.path.join(d, "config.json"))]
    if not c:
        raise SystemExit("⛔ 未找到 7B snapshot：%s" % SNAP7B_GLOB)
    c.sort(key=lambda d: os.path.getmtime(os.path.join(d, "config.json")))
    return c[-1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()

    sys.path.insert(0, str(REPO / "scripts"))
    M = _load("mc4_probe_eval", REPO / "scripts/mc4_probe_eval.py")
    R = _load("extract_ruler", REPO / "scripts/_extract_ruler_20261027.py")

    tasks = [json.loads(l) for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.limit:
        tasks = tasks[:a.limit]

    # ⭐ 接线自证：判分函数**就是**本件那把，且它在有前导零的代码上真的会红
    def score_one(task, cand, doc):
        return R.score(task["criteria"]["fields"], cand, doc)

    probe_ok, probe_why = score_one(
        {"criteria": {"fields": {"证券代码": "000519", "证券简称": None, "公告类型": "其它",
                                 "是否关联交易": False, "首个金额_元": None,
                                 "金额单位原文": None, "依据语句": None}}},
        {"fields": {"证券代码": "519"}}, "000519")
    print("[接线] 判分函数 = scripts/_extract_ruler_20261027.py::score（不是 run._score_extract）")
    print("[接线] 自证 000519 vs 519 ⇒ %s（%s）"
          % ("红" if not probe_ok else "⛔绿（接线没生效！）", probe_why.get("证券代码")))
    print("[接线] adapter=%s  exists=%s" % (ADAPTER, (ADAPTER / "adapter_model.safetensors").exists()))
    print("[接线] n_tasks=%d  MAX_NEW=%d" % (len(tasks), MAX_NEW))
    if a.dry:
        print("--- 第 1 题 prompt 前 600 字 ---")
        print(M.build_prompt(tasks[0])[:600])
        return 0
    if not a.run:
        print("用法：--dry | --run [--limit N]")
        return 2
    if probe_ok:
        print("⛔ 接线自证没红 ⇒ 拒绝开跑（判据在放松方向失明）")
        return 3
    if not (ADAPTER / "adapter_model.safetensors").exists():
        print("⛔ adapter 缺：%s" % ADAPTER)
        return 2

    M.SNAP = resolve_snap()
    M.MAX_NEW = MAX_NEW
    print("[eval] SNAP=%s" % M.SNAP, flush=True)

    from transformers import AutoTokenizer, BitsAndBytesConfig
    import torch
    m = M.build_arm("R_nf4", str(ADAPTER), torch, BitsAndBytesConfig)
    tok = AutoTokenizer.from_pretrained(M.SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    from torch.nn.attention import SDPBackend, sdpa_kernel

    # ── 断点续跑：已有的题直接跳过 ──
    rows = []
    if PART.exists():
        for line in PART.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
        print("[断点] 已有 %d 题 ⇒ 跳过" % len(rows), flush=True)
    have = {r["id"] for r in rows}
    todo = [t for t in tasks if t["id"] not in have]
    print("[断点] 本次要跑 %d 题（域内共 %d）" % (len(todo), len(tasks)), flush=True)

    done = 0
    fp = PART.open("a", encoding="utf-8")
    for t in todo:
        prompt = M.build_prompt(t)
        doc = t["input"].split("=== 公告正文 ===\n", 1)[-1]
        try:
            with sdpa_kernel([SDPBackend.CUDNN_ATTENTION, SDPBackend.MATH]):
                raw = M.gen_reply(m, tok, prompt)
            err = None
        except RuntimeError as e:
            if "out of memory" not in str(e).lower():
                raise
            # ⚠ 单题 OOM 不许带走整轮（上一版就是崩一次丢了 25 题）
            import gc
            gc.collect()
            torch.cuda.empty_cache()
            raw, err = "", "oom"
            print("  ⚠ OOM @ %s（记 oom，继续）" % t["id"], flush=True)
        cand = M.parse_json_reply(raw)
        if cand is None:
            ok, why = False, {"_解析": "回复不是 JSON"}
        else:
            ok, why = score_one(t, cand, doc)
        n_new = len(tok(raw, add_special_tokens=False).input_ids) if isinstance(raw, str) else -1
        row = {"id": t["id"], "doc_symbol": t["doc"]["symbol"], "pass": ok,
               "fields_ok": why, "raw": raw,
               "n_new": n_new, "trunc": (n_new >= MAX_NEW) and err is None,
               "max_new": MAX_NEW, "err": err}
        rows.append(row)
        fp.write(json.dumps(row, ensure_ascii=False) + chr(10))
        fp.flush()
        done += 1
        if done % 10 == 0:
            print("  %d/%d  过 %d" % (done, len(todo), sum(r["pass"] for r in rows)), flush=True)
    fp.close()

    n = len(rows)
    npass = sum(r["pass"] for r in rows)
    ntr = sum(r["trunc"] for r in rows)
    print()
    print("★ 学生：%d/%d = %.1f%%   截断 %d 条（⚠ >0 ⇒ 本次读数含假阴性）"
          % (npass, n, 100 * npass / n, ntr))
    payload = {"_what": "7B 学生（v5 adapter s20261019）在抽取面的逐题判决",
               "_adapter": str(ADAPTER), "_quant": "R_nf4", "_max_new": MAX_NEW,
               "_scorer": "scripts/_extract_ruler_20261027.py::score",
               "_prompt_builder": "scripts/mc4_probe_eval.py::build_prompt（= evals/run.py 原样）",
               "_attn_backend": "sdpa_kernel([CUDNN_ATTENTION, MATH]) —— prefill 落 CUDNN，解码步（S=1）落 math",
               "_n_oom": sum(1 for r in rows if r.get("err") == "oom"),
               "_tasks_sha256": __import__("hashlib").sha256(TASKS.read_bytes()).hexdigest(),
               "n_tasks": n, "n_pass": npass, "n_trunc": ntr, "per_task": rows}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("落盘:", OUT.name, OUT.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
