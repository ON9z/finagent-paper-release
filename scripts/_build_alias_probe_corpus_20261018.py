# -*- coding: utf-8 -*-
"""§4.5 **操纵检查**的 8 题探针语料 —— 零 GPU，只写 `logs/tmp/_mc4/alias_ladder_probe/`。

口径唯一来源：`docs/alias-ladder-prereg-20261018.md` §4.5：
    「8 个探针题（4 个别名 + 4 个异标签别名，各 1 题），`{W}行业有哪些股票？`，只用于证明注入生效。」

⚠ 探针**不在尺子 72 题里**（18 个尺子词不含任何别名）⇒ 必须另立语料；⛔ 不进主终点、⛔ 不进尺子。
⚠ 探针的题面**逐字**就是训练注入行的句式 `P1` ⇒ 量的是「这条映射学进去没有」，⛔ 不是泛化。

三条硬断言（不过就 ⛔ 不写）：
  ① 8 个别名**一个都不在** `magnet_corpus_v2/META.json` 的 `held_out_names` 里（否则撞尺子词）；
  ② 8 条 `build_prompt` 的题面**两两不同**，且与尺子 72 题**零重叠**（题面字串 + id 两路各查一次）；
  ③ 用**评测器自己的加载器** `mc4_probe_eval.load_rows` 读回，题面逐字节等于写入时算出的那一份。

用法（⚠ 训练 venv：`build_prompt` 要 import 工具 registry）：
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
      scripts/_build_alias_probe_corpus_20261018.py
退出码：0 = 写出 + 三条断言全过；2 = 任一不过（那时**一个文件都不写**）。
"""
from __future__ import annotations

import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "evals"))
sys.path.insert(0, str(REPO / "scripts"))
from run import build_prompt                                    # noqa: E402
import mc4_probe_eval as M                                      # noqa: E402

OUT = REPO / "logs/tmp/_mc4/alias_ladder_probe"
META = REPO / "logs/tmp/_mc4/magnet_corpus_v2/META.json"
RULER = REPO / "logs/tmp/_mc4/_sentence_runs/corpus/contract_collq/tasks.jsonl"

TOOL = "get_industry_stocks"
TPL = "{W}行业有哪些股票？"
# 逐字取自预注册 §2 的 L2a / L2b 注入词
PROBES = [
    ("元器件", "电子"), ("消费电子", "电子"),
    ("自主可控", "计算机"), ("国产软件", "计算机"),
    ("稀土", "有色金属"), ("铜矿", "有色金属"),
    ("电力", "公用事业"), ("水务", "公用事业"),
]


def main() -> int:
    held = set(json.loads(META.read_text(encoding="utf-8"))["held_out_names"])

    # ① 别名不许撞尺子词
    bad = [w for w, _ in PROBES if w in held]
    if bad:
        print("⛔ 探针词撞上 held_out_names：%s" % bad)
        return 2

    tasks, prompts = [], {}
    for i, (w, lab) in enumerate(PROBES):
        tid = "ap_%02d" % i
        t = {"id": tid, "type": "tool_call", "input": TPL.replace("{W}", w),
             "criteria": {"tool": TOOL, "args": {"industry": lab}},
             "skeleton_id": "sk_al_industry", "slots": {"word": w, "industry": lab}}
        tasks.append(t)
        prompts[tid] = build_prompt(t)

    # ② 探针题面两两不同，且与尺子 72 题零重叠（题面 + id 两路）
    if len(set(prompts.values())) != len(prompts):
        print("⛔ 探针题面有重复")
        return 2
    ruler = [json.loads(l) for l in RULER.read_text(encoding="utf-8").splitlines() if l.strip()]
    r_ids = {t["id"] for t in ruler}
    r_prompts = {build_prompt(t) for t in ruler}
    hit = sorted(set(prompts.values()) & r_prompts)
    if hit or (set(prompts) & r_ids):
        print("⛔ 探针与尺子重叠：题面 %d 条 · id %d 条" % (len(hit), len(set(prompts) & r_ids)))
        return 2

    # 落盘
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "tasks.jsonl"
    p.write_text("\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n",
                 encoding="utf-8", newline="\n")
    print("[落盘] %s · %d 条（%d 字节）" % (p, len(tasks), p.stat().st_size))

    # ③ 用评测器自己的加载器读回，题面逐字节比对
    rows = M.load_rows(OUT.resolve())
    same = sum(1 for r in rows if prompts[r["id"]] == r["prompt"])
    print("[回读] load_rows=%d · 题面逐字节相同 %d/%d" % (len(rows), same, len(prompts)))
    if len(rows) != len(prompts) or same != len(prompts):
        return 2

    for r in rows:
        print("  %s  %-6s → %-6s  %r"
              % (r["id"], r["task"]["slots"]["word"],
                 r["task"]["criteria"]["args"]["industry"], r["prompt"][-30:]))
    print("⇒ ✓ 8 题探针语料就绪（口径见预注册 §4.5）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
