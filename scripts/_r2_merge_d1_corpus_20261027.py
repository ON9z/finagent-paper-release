# -*- coding: utf-8 -*-
"""臂 `D1` 的语料目录 = **v5 主语料（1,212 条）+ 900 条窗口行**（预注册 §10.4 逐字）。

⚠ 训练器 `mc4_qlora_train.load_corpus()` 只认三份件（`tasks.jsonl` / `y_hard.jsonl` / `train_prompts.jsonl`），
   且**当场断言** `prompt == build_prompt(task)`（准则 32：冻结题面必须就是评测面此刻的产出）。
   ⇒ 本件把三份件**重新算一遍**，⛔ 不复制 v5 里可能已漂的旧 prompt 串：
   若重算结果与 v5 冻结件不逐字节相等，**直接拒写**（那说明 v5 冻结件与本仓的 `build_prompt` 已经分叉）。

⚠ 改语料 ≡ 改训练长度（记忆 `finagent-corpus-size-is-training-length`）：1,212 → 2,112 条，
   `--config full` 的步数 ≈ 1.74×。**这是 D1 这个新臂的定义的一部分**，⛔ 不是「顺手加数据」。

用法：
  python -X utf8 scripts/_r2_merge_d1_corpus_20261027.py --build
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
V5 = REPO / "logs/tmp/_mc4/magnet_corpus_v5_axes_20261026"
R2 = REPO / "logs/tmp/_mc4/r2_corpus_20261027"
WIN = R2 / "win_h120_w280_N900.jsonl"
OUT = R2 / "d1_mix"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    a = ap.parse_args()
    if not a.build:
        print("用法：--build")
        return 2

    sys.path.insert(0, str(REPO / "evals"))
    from run import build_prompt          # noqa: E402

    def jl(p):
        return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]

    v5_tasks = jl(V5 / "tasks.jsonl")
    v5_prompts = {p["id"]: p["prompt"] for p in jl(V5 / "train_prompts.jsonl")}
    v5_y = {y["id"]: y["y_hard"] for y in jl(V5 / "y_hard.jsonl")}
    win = jl(WIN)
    print("[输入] v5 %d 条 · 窗口 %d 条" % (len(v5_tasks), len(win)))

    rows, mismatch = [], 0
    for t in v5_tasks:
        want = build_prompt(t)
        if v5_prompts.get(t["id"]) != want:
            mismatch += 1
        rows.append({"task": t, "prompt": want, "y": v5_y[t["id"]]})
    if mismatch:
        print("⛔ %d 条 v5 冻结题面与 `build_prompt` 不逐字节相等 ⇒ 拒写（先查 v5 冻结件是否漂了）"
              % mismatch)
        return 3

    seen = {t["id"] for t in v5_tasks}
    for r in win:
        if r["id"] in seen:
            print("⛔ 窗口行 id 与 v5 撞号：%s" % r["id"])
            return 3
        task = {"id": r["id"], "type": r["type"], "input": r["input"],
                "criteria": r["criteria"], "doc": r["doc"]}
        rows.append({"task": task, "prompt": build_prompt(task), "y": r["y"]})

    # ── ⭐ 长度闸：训练器 `encode()` 在超长时**从左砍题面**（会砍掉 system+逐字段规则）
    #    ⇒ 本件**先按同一个 seq 判一遍，超长的行直接丢掉并记数**，让它永远没有机会被砍。
    #    判据与训练器逐字相同：整段对话（system+user+assistant+eos）token 数 ≤ seq。
    import glob as _glob
    from transformers import AutoTokenizer
    from run import SYSTEM as _SYSTEM
    seq = 1024                                   # = `mc4_qlora_train.CONFIGS["full"]["seq"]`
    snap = sorted(_glob.glob(r"D:\hf-cache\hub\models--Qwen--Qwen2.5-7B-Instruct\snapshots\*"))[-1]
    tok = AutoTokenizer.from_pretrained(snap)

    def ntok(row):
        msgs = [{"role": "system", "content": _SYSTEM},
                {"role": "user", "content": row["prompt"]},
                {"role": "assistant", "content": json.dumps(row["y"], ensure_ascii=False)}]
        s = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)
        return len(tok(s, add_special_tokens=False).input_ids)

    kept, dropped = [], []
    for row in rows:
        n = ntok(row)
        (dropped if n > seq else kept).append((row, n))
    rows = [r for r, _ in kept]
    n_drop = len(dropped)
    if n_drop:
        print("[长度闸] seq=%d · 丢 %d 条超长行（⛔ 不左砍：砍掉 system/规则 的题面 ≠ 评测题面）· 最长 %d"
              % (seq, n_drop, max(n for _, n in dropped)))
        print("        被丢的行类型：%s" % ", ".join(sorted({r["task"]["id"].split("_")[0] for r, _ in dropped})))
    else:
        print("[长度闸] seq=%d · 全部放得下（0 条被丢）" % seq)

    OUT.mkdir(parents=True, exist_ok=True)
    def dump(name, objs):
        blob = "".join(json.dumps(o, ensure_ascii=False) + "\n" for o in objs).encode("utf-8")
        (OUT / name).write_bytes(blob)
        return hashlib.sha256(blob).hexdigest(), len(blob)

    h1, n1 = dump("tasks.jsonl", [r["task"] for r in rows])
    h2, n2 = dump("y_hard.jsonl", [{"id": r["task"]["id"], "y_hard": r["y"]} for r in rows])
    h3, n3 = dump("train_prompts.jsonl", [{"id": r["task"]["id"], "prompt": r["prompt"]} for r in rows])
    print("[落盘] %s · %d 条（v5 %d + 窗口 %d − 超长 %d）"
          % (OUT, len(rows), len(v5_tasks), len(win) - n_drop, n_drop))
    print("       tasks %d B %s…" % (n1, h1[:12]))
    print("       y_hard %d B %s…" % (n2, h2[:12]))
    print("       prompts %d B %s…" % (n3, h3[:12]))
    print("[长度] 训练器 `--config full` 的步数 ≈ %.2f×（%d / %d）"
          % (len(rows) / len(v5_tasks), len(rows), len(v5_tasks)))
    (OUT / "MIX_META.json").write_text(json.dumps({
        "_what": "D1 语料 = v5 主语料 + 900 条窗口行（R+2 设计 D）",
        "_n_rows": len(rows), "_n_v5": len(v5_tasks), "_n_window": len(win) - n_drop,
        "_n_dropped_over_seq": n_drop, "_seq": seq, "_tokenizer": snap,
        "_step_multiplier": len(rows) / len(v5_tasks),
        "_sha256": {"tasks": h1, "y_hard": h2, "train_prompts": h3},
        "_prompt_rule": "三份件全部**重算** build_prompt(task)，并与 v5 冻结件逐字节对拍；不符条数 = %d（≠0 则本件早已拒写）" % mismatch,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
