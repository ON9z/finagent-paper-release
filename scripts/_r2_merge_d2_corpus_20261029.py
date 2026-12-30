# -*- coding: utf-8 -*-
"""臂 `D2` 的语料目录 = **v5 主语料（同 D1）+ 851 条窗口行（抽样分布不同）**。

预注册：`docs/mc4-d2-window-prior-prereg-20261029.md` §2/§3。

本件与 `_r2_merge_d1_corpus_20261027.py` 的**唯一差别**是窗口源文件与输出目录：

| | D1 | D2 |
|---|---|---|
| 窗口源 | `win_h120_w280_N900.jsonl`（每篇均匀随机 3 窗） | `win2_h120_w280_N851.jsonl`（定行数分层抽样） |
| 输出 | `r2_corpus_20261027/d1_mix/` | `r2_corpus_20261027/d2_mix/` |

⭐ **新增一道闸（D1 那版没有）**：写盘前把 **v5 段**与 `d1_mix` 逐 `id` 对拍 `prompt`/`y_hard`，
并要求两边的 id 集合**只在 `r2win*` 前缀上有差异**。理由 —— 「只改抽样分布」这句话
必须由**产物**证明，⛔ 不能由脚本注释证明：若 v5 段、行数、题面任何一处漂了，
D2 就不再是单变量臂，主判据（§4）失去意义。

用法：
  python -X utf8 scripts/_r2_merge_d2_corpus_20261029.py --build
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
WIN = R2 / "win2_h120_w280_N850.jsonl"   # ⚠ 订正 §3.1：850（= d1_mix 的窗口段行数），⛔ 不是 851
OUT = R2 / "d2_mix"
D1_MIX = R2 / "d1_mix"


def jl(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    a = ap.parse_args()
    if not a.build:
        print("用法：--build")
        return 2

    sys.path.insert(0, str(REPO / "evals"))
    from run import build_prompt          # noqa: E402

    v5_tasks = jl(V5 / "tasks.jsonl")
    v5_prompts = {p["id"]: p["prompt"] for p in jl(V5 / "train_prompts.jsonl")}
    v5_y = {y["id"]: y["y_hard"] for y in jl(V5 / "y_hard.jsonl")}
    win = jl(WIN)
    print("[输入] v5 %d 条 · 窗口 %d 条（%s）" % (len(v5_tasks), len(win), WIN.name))
    if len(win) != 850:
        print("⛔ 窗口行 %d ≠ 850（预注册 §3.1 写死 850）⇒ 拒写" % len(win))
        return 3

    rows, mismatch = [], 0
    for t in v5_tasks:
        want = build_prompt(t)
        if v5_prompts.get(t["id"]) != want:
            mismatch += 1
        rows.append({"task": t, "prompt": want, "y": v5_y[t["id"]]})
    if mismatch:
        print("⛔ %d 条 v5 冻结题面与 `build_prompt` 不逐字节相等 ⇒ 拒写" % mismatch)
        return 3

    seen = {t["id"] for t in v5_tasks}
    for r in win:
        if r["id"] in seen:
            print("⛔ 窗口行 id 与 v5 撞号：%s" % r["id"])
            return 3
        task = {"id": r["id"], "type": r["type"], "input": r["input"],
                "criteria": r["criteria"], "doc": r["doc"]}
        rows.append({"task": task, "prompt": build_prompt(task), "y": r["y"]})

    # ── ⭐ 单变量闸：v5 段必须与 d1_mix 逐 id 逐字节相同；id 集合只许在 r2win* 上不同 ──
    if not D1_MIX.exists():
        print("⛔ 找不到 %s ⇒ 无法证明「只改了抽样分布」⇒ 拒写" % D1_MIX)
        return 4
    d1_tasks = {t["id"]: t for t in jl(D1_MIX / "tasks.jsonl")}
    d1_prompts = {p["id"]: p["prompt"] for p in jl(D1_MIX / "train_prompts.jsonl")}
    d1_y = {y["id"]: y["y_hard"] for y in jl(D1_MIX / "y_hard.jsonl")}
    only_d1 = {i for i in d1_tasks if not i.startswith("r2win")} ^ {i for i in v5_prompts}
    if only_d1:
        print("⛔ v5 的 id 集合与 d1_mix 的非窗口段不同（%d 个）⇒ 拒写：%r"
              % (len(only_d1), sorted(only_d1)[:5]))
        return 4
    bad = [i for i in v5_prompts if d1_prompts.get(i) != v5_prompts[i] or d1_y.get(i) != v5_y[i]]
    if bad:
        print("⛔ v5 段与 d1_mix 不逐字节相同（%d 个，例 %r）⇒ 拒写" % (len(bad), bad[:3]))
        return 4
    print("[单变量闸] v5 段 %d 条与 d1_mix 逐 id 逐字节相同 ✓ · d1_mix 总行数 %d"
          % (len(v5_prompts), len(d1_tasks)))

    # ── 长度闸（与 D1 逐字同一判据：整段对话 ≤ seq；超长直接丢，⛔ 不左砍）──
    import glob as _glob
    from transformers import AutoTokenizer
    from run import SYSTEM as _SYSTEM
    seq = 1024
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
        print("[长度闸] seq=%d · 丢 %d 条超长行（⛔ 不左砍）· 最长 %d"
              % (seq, n_drop, max(n for _, n in dropped)))
        print("        被丢的行类型：%s"
              % ", ".join(sorted({r["task"]["id"].split("_")[0] for r, _ in dropped})))
    else:
        print("[长度闸] seq=%d · 全部放得下（0 条被丢）" % seq)

    # ── ⭐ 行数等式：D1 与 D2 的总行数必须逐字相同（改语料 ≡ 改训练长度）──
    if len(rows) != len(d1_tasks):
        print("⛔ D2 总行数 %d ≠ d1_mix 的 %d ⇒ 「只改抽样、不改训练长度」不成立 ⇒ 拒写"
              % (len(rows), len(d1_tasks)))
        return 5
    print("[行数闸] D2 %d 行 == d1_mix %d 行 ✓（steps 不变）" % (len(rows), len(d1_tasks)))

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
    n_amt = sum(1 for r in rows if str(r["task"]["id"]).startswith("r2win2")
                and r["y"]["fields"].get("首个金额_元") is not None)
    (OUT / "MIX_META.json").write_text(json.dumps({
        "_what": "D2 语料 = v5 主语料 + 851 条窗口行（R+2 设计 D · 只改抽样分布）",
        "_prereg": "docs/mc4-d2-window-prior-prereg-20261029.md",
        "_n_rows": len(rows), "_n_v5": len(v5_tasks), "_n_window": len(win) - n_drop,
        "_n_window_amount_nonnull": n_amt,
        "_n_dropped_over_seq": n_drop, "_seq": seq, "_tokenizer": snap,
        "_step_multiplier": len(rows) / len(v5_tasks),
        "_single_variable_gate": "v5 段与 d1_mix 逐 id 逐字节相同 + 总行数与 d1_mix 相等（两闸已过才写）",
        "_sha256": {"tasks": h1, "y_hard": h2, "train_prompts": h3},
        "_prompt_rule": "三份件全部**重算** build_prompt(task)，并与 v5 冻结件逐字节对拍；不符条数 = %d" % mismatch,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
