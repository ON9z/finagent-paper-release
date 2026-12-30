# -*- coding: utf-8 -*-
"""R+1.B · **hard-slot 探针**：跑 v5 学生在槽位题上的前向，量 `pred_has_slot`。

⭐ 为什么必须先跑这一步（顾问裁决，见预注册修订 3 §6.6）：
   把「必须传 days/limit」这条款挂到 **金标已含、模型也已经会** 的题上 = **冗余正例**，
   它只强化已有映射，不改变缺参行为 ⇒ Hd 不可识别。
   ⇒ 只有 `gold_has_slot=1 AND pred_has_slot=0`（**金标有、模型当前漏**）的题才是 hard-slot。
   ⚠ 若 `n_hard < 108` ⇒ 写「**原设计不可识别**」，⛔ 不是「剂量假设不成立」。

⛔ 本件**不训练、不改语料**，只落一张表。
⚠ 单卡 8 GB ⇒ 不与其他 GPU 任务并发（并发实测 `rc=139`）。开跑前先确认别的 GPU 任务已落盘。

⚠ **两个 python 的 prompt 不一样**（2026-10-27 13:5x 实测，⛔ 别踩）：
   系统 python 3.14 **没装 structlog** ⇒ `build_prompt` 取工具 schema 失败，
   打出的提示词末行是「（取工具 schema 失败：No module named 'structlog'）」，
   **整段「可用工具（`*` = 必填参数）」都不出现**；venv python 3.11 装了 structlog 26.1.0 ⇒ schema 正常。
   ⇒ ⭐ `--dry` 也必须用 **venv python**，否则「看一眼 prompt」看到的是**降级版**，不是真正要跑的那一版。

⚠ 注意力后端：与 `_extract_student_20261027.py` 同一处根因（GQA + 本机没编 flash ⇒ 默认掉 math，
   物化 `[1,28,S,S]`；见决定件 §16）。本件用 `sdpa_kernel([CUDNN_ATTENTION, MATH])`，
   ⚠ 等价性只在 math 跑得动的那段（≤~2.5k tokens）实测过（8/8 逐字、8/8 判分）；
   更长的题 math 根本跑不完 ⇒ 那里没有可比对象。

⚠ 逐题追加 `v6_hardslot_20261027.jsonl` + 断点续跑 + 单题 OOM 记 `err=oom` 后继续
   （照 `_extract_student_20261027.py` 的两次实伤：只在最后落盘 ⇒ 崩一次全丢）。

用法：
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/_v6_hardslot_probe_20261027.py --dry
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/_v6_hardslot_probe_20261027.py --run [--limit N]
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
CORPUS = REPO / "logs/tmp/_mc4/magnet_corpus_v5_axes_20261026"
OUT = REPO / "logs/tmp/_mc4/v6_hardslot_20261027.json"
PART = OUT.with_suffix(".jsonl")          # ⭐ 断点：逐题追加，崩溃不丢已完成的题
MAX_NEW = 4096          # ⚠ 与 K 层评测同预算（§45.2(2)）；短输出自然早停，不额外耗时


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
    B = _load("v6build", REPO / "scripts/_v6_corpus_build_20261027.py")

    tk, _ = B.load_v5()
    slot_tasks = [r for r in tk if r["type"] == "tool_call" and B.slots_of(r)]
    if a.limit:
        slot_tasks = slot_tasks[:a.limit]

    # ⭐ 接线自证：`slots_of` 真的会红也会绿（准则 10）
    cases = [
        ("最近 8 个交易日的日线行情。", {"days"}),
        ("给我 10 只白酒股。", {"limit"}),
        ("列出与 000596 关联的股票，最多 10 只。", {"limit"}),
        ("每个申万一级行业各有多少只股票？", set()),      # ⚠ 这题「多少只」不是 N 只
        ("600000 最近 8 个交易日，给我 3 条。", {"days", "limit"}),
    ]
    bad = 0
    for s, want in cases:
        got = B.slots_of({"input": s})
        flag = "✅" if got == want else "⛔"
        bad += got != want
        print("[自证] %s %-34s slots=%s 期望=%s" % (flag, s, sorted(got), sorted(want)))
    print("[接线] adapter=%s exists=%s" % (ADAPTER, (ADAPTER / "adapter_model.safetensors").exists()))
    print("[接线] 槽位题 %d（v5 全量 %d）· MAX_NEW=%d" % (len(slot_tasks), len(tk), MAX_NEW))
    if bad:
        print("⛔ 槽位判据自证失败 %d 例 ⇒ 拒绝开跑" % bad)
        return 3
    if a.dry:
        print("--- 第 1 题 prompt 前 400 字 ---")
        print(M.build_prompt(slot_tasks[0])[:400])
        return 0
    if not a.run:
        print("用法：--dry | --run [--limit N]")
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
    todo = [t for t in slot_tasks if t["id"] not in have]
    print("[断点] 本次要跑 %d 题（槽位题共 %d）" % (len(todo), len(slot_tasks)), flush=True)
    fp = PART.open("a", encoding="utf-8")

    for k, t in enumerate(todo, 1):
        gold_args = t["criteria"].get("args") or {}
        want = B.slots_of(t)                       # {'days','limit'} 的子集
        try:
            with sdpa_kernel([SDPBackend.CUDNN_ATTENTION, SDPBackend.MATH]):
                raw = M.gen_reply(m, tok, M.build_prompt(t))
            err = None
        except RuntimeError as e:
            if "out of memory" not in str(e).lower():
                raise
            import gc
            gc.collect()
            torch.cuda.empty_cache()
            raw, err = "", "oom"
            print("  ⚠ OOM @ %s（记 oom，继续）" % t["id"], flush=True)
        cand = M.parse_json_reply(raw)
        pred = (cand or {}).get("args") or {} if isinstance(cand, dict) else {}
        gold_has = all(key in gold_args for key in want)
        pred_has = all(key in pred for key in want) if want else True
        # 值对不对（只作诊断，⛔ 不进 hard-slot 定义）
        val_ok = all(pred.get(key) == gold_args.get(key) for key in want) if pred_has else False
        n_new = len(tok(raw, add_special_tokens=False).input_ids) if isinstance(raw, str) else -1
        rows.append({"id": t["id"], "slots": sorted(want), "gold_args": gold_args,
                     "pred_args": pred, "gold_has_slot": gold_has, "pred_has_slot": pred_has,
                     "pred_value_ok": val_ok, "parse_ok": isinstance(cand, dict),
                     "n_new": n_new, "trunc": n_new >= MAX_NEW, "err": err, "raw": raw[:800]})
        fp.write(json.dumps(rows[-1], ensure_ascii=False) + chr(10))
        fp.flush()
        if k % 20 == 0:
            nh = sum(1 for r in rows if r["gold_has_slot"] and not r["pred_has_slot"])
            print("  %d/%d  hard-slot 累计 %d" % (k, len(todo), nh), flush=True)
    fp.close()

    n = len(rows)
    n_gold = sum(1 for r in rows if r["gold_has_slot"])
    n_pred = sum(1 for r in rows if r["pred_has_slot"])
    hard = [r["id"] for r in rows if r["gold_has_slot"] and not r["pred_has_slot"]]
    by_slot = {}
    for s in ("days", "limit"):
        sub = [r for r in rows if r["slots"] == [s]]
        by_slot[s] = {"n": len(sub),
                      "hard": sum(1 for r in sub if r["gold_has_slot"] and not r["pred_has_slot"])}
    print()
    print("★ hard-slot 探针：%d 题 · gold_has_slot %d · pred_has_slot %d · **hard %d**"
          % (n, n_gold, n_pred, len(hard)))
    print("  分层：%s" % json.dumps(by_slot, ensure_ascii=False))
    print("  截断 %d 题 · 解析失败 %d 题 · OOM %d 题"
          % (sum(r["trunc"] for r in rows), sum(1 for r in rows if not r["parse_ok"]),
             sum(1 for r in rows if r.get("err") == "oom")))
    # ⛔ 半轮的读数会被读成「n_hard 很小 ⇒ 原设计不可识别」——两件事必须分开
    complete = len(rows) == len(slot_tasks)
    if not complete:
        print("⛔ **本轮不完整**：%d/%d 题 ⇒ 落盘的 OUT **不是**合法的 hard-slot 池；"
              "`n_hard` 这个数**只对已跑的这 %d 题成立**，⛔ 不许拿它去比 96。" % (len(rows), len(slot_tasks), len(rows)))
    OUT.write_text(json.dumps({
        "_what": "v5 学生在槽位题上的 pred_has_slot（hard-slot 池的唯一来源）",
        "_adapter": str(ADAPTER), "_max_new": MAX_NEW,
        "_attn_backend": "sdpa_kernel([CUDNN_ATTENTION, MATH]) —— prefill 落 CUDNN，解码步（S=1）落 math",
        "_n_oom": sum(1 for r in rows if r.get("err") == "oom"),
        "_complete": complete, "_n_slot_tasks": len(slot_tasks),
        "_corpus": str(CORPUS.relative_to(REPO)).replace("\\", "/"),
        "_n": n, "_n_gold_has": n_gold, "_n_pred_has": n_pred, "_n_hard": len(hard),
        "_hard_ids": hard, "_by_slot": by_slot,
        "per_task": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("落盘 %s (%d bytes)" % (OUT, OUT.stat().st_size))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
