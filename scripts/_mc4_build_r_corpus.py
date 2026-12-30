# -*- coding: utf-8 -*-
"""把 120 条 R1–R4 全量轨迹做成训练器三件套（trace 臂 + answer 臂）。

- 切分按 **src_id**（同一公司的 4 个类型不跨 train/test）；
- trace 臂 y = reasoning + "\\n\\n" + content；answer 臂 y = content；
- prompt 用 `evals/run.py:build_prompt`（type=format），保证与训练器的逐字节检查一致。
输出 logs/tmp/_mc4/mc4_r_trace_20261212/ 与 mc4_r_answer_20261212/。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

sys.path.insert(0, r"C:/Users/<USER>\finagent")
sys.path.insert(0, r"C:/Users/<USER>\finagent\evals")
from run import build_prompt  # noqa: E402

SRC = pathlib.Path("logs/tmp/_mc4/_trace_r_20261212.jsonl")
ROOT = pathlib.Path("logs/tmp/_mc4")


def main() -> int:
    rows = [json.loads(l) for l in SRC.read_text(encoding="utf-8").splitlines() if l.strip()]
    src_ids = sorted({r["id"].rsplit("_", 1)[0] for r in rows})
    # 稳定切分：hash(src_id) % 100
    split = {}
    for s in src_ids:
        h = int(hashlib.sha256(s.encode()).hexdigest()[:8], 16) % 100
        split[s] = "test" if h < 15 else ("val" if h < 30 else "train")
    groups = {"train": [], "val": [], "test": []}
    for r in rows:
        groups[split[r["id"].rsplit("_", 1)[0]]].append(r)
    print({k: len(v) for k, v in groups.items()}, "src_ids", len(src_ids))
    for arm in ("trace", "answer"):
        for part, grp in groups.items():
            out = ROOT / f"mc4_r_{arm}_20261212" / part
            out.mkdir(parents=True, exist_ok=True)
            tasks, prompts, ys = [], [], []
            for r in grp:
                t = {"id": r["id"], "type": "format", "input": r["prompt"],
                     "criteria": {}, "skeleton_id": "sk_r_trace",
                     "slots": {"type_r": r["type_r"]}}
                y = (r["reasoning"].strip() + "\n\n" + (r["content"] or "").strip()
                     if arm == "trace" else (r["content"] or "").strip())
                tasks.append(t)
                prompts.append({"id": r["id"], "prompt": build_prompt(t)})
                ys.append({"id": r["id"], "y_hard": y})
            for name, data in (("tasks.jsonl", tasks), ("train_prompts.jsonl", prompts),
                               ("y_hard.jsonl", ys)):
                (out / name).write_text(
                    "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in data),
                    encoding="utf-8")
            meta = {"arm": arm, "part": part, "n": len(tasks),
                    "sha256": {n: hashlib.sha256((out / n).read_bytes()).hexdigest()
                               for n in ("tasks.jsonl", "train_prompts.jsonl", "y_hard.jsonl")}}
            (out / "META.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
            # 评测题面（val/test）
            if part != "train":
                qs = [{"id": r["id"], "type_r": r["type_r"], "gold": r["gold"],
                       "prompt": build_prompt({"id": r["id"], "type": "format",
                                               "input": r["prompt"], "criteria": {},
                                               "skeleton_id": "sk_r_trace", "slots": {}})}
                      for r in grp]
                (out / "eval_tasks.jsonl").write_text(
                    "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in qs),
                    encoding="utf-8")
            print(arm, part, len(tasks))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
