# -*- coding: utf-8 -*-
"""把 `filler_ctx.json` 灌进 v9 的题面，生成三档**同一批题**的长上下文版本。

⭐ 为什么做成**题面文件**而不是在探针里现场拼：
  `scripts/mc4_probe_eval.py`（学生侧）只吃 `--tasks <jsonl>`，它不改 `build_prompt`。
  把填充灌进 `input` ⇒ **老师与学生拿到的是同一个 task 对象**，
  两边唯一的差别就只剩「老师多一段契约、学生没有（它在权重里）」。⛔ 不再有第二处拼接。

自证（⚠ 全部算完才落盘；⛔ 不许「先写再标不可用」）：
① 每题 `criteria` 与 `slots`（除新增 `ctx_k`）逐字不变 ② `input` 以原 `input` **结尾**（纯前缀）
③ 三档 id 互不相同 ④ 填充块里零行业名 ⑤ 指令句仍在（`用户问：` 出现在 input 里）
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
RULER = ROOT / "logs" / "tmp" / "_mc4" / "hard_ruler_v9_l3map"
KS = [0, 2000, 8000, 16000]


def _jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def main() -> int:
    tasks = _jsonl(RULER / "tasks.jsonl")
    filler = json.loads((RULER / "filler_ctx.json").read_text(encoding="utf-8"))
    names = {v for t in tasks for k, v in t["slots"].items() if k in ("l1", "l2", "l3") and v}
    bad = 0
    built: dict[int, list[dict]] = {}

    for k in KS:
        f = "" if k == 0 else filler[str(k)]
        out = []
        for t in tasks:
            u = dict(t)
            u["id"] = "%s_k%d" % (t["id"], k)
            u["input"] = (f + "\n\n" + t["input"]) if f else t["input"]
            u["slots"] = dict(t["slots"], ctx_k=k)
            out.append(u)
        built[k] = out

        same = sum(1 for a, b in zip(tasks, out) if a["criteria"] == b["criteria"])
        slots = sum(1 for a, b in zip(tasks, out)
                    if {x: y for x, y in b["slots"].items() if x != "ctx_k"} == a["slots"])
        pref = sum(1 for a, b in zip(tasks, out) if b["input"].endswith(a["input"]))
        instr = sum(1 for b in out if "用户问：" in b["input"])
        leak = sum(1 for n in names if n in f)
        print("[%5d] 题 %d · criteria %d/%d · slots %d/%d · 纯前缀 %d/%d · 指令句 %d/%d · 填充泄漏名 %d"
              % (k, len(out), same, len(tasks), slots, len(tasks),
                 pref, len(tasks), instr, len(tasks), leak))
        bad += (same != len(tasks)) + (slots != len(tasks)) + (pref != len(tasks)) + (instr != len(tasks)) + (leak > 0)

    all_ids = [x["id"] for out in built.values() for x in out]
    print("[distinct] 三档 id 合计 %d / 去重 %d（必须相等）" % (len(all_ids), len(set(all_ids))))
    bad += len(all_ids) != len(set(all_ids))

    if bad:
        print("\n⛔ 自证不全绿 ⇒ **一个文件都不落盘**（进度 %d 项红）" % bad, file=sys.stderr)
        return 2

    for k, out in built.items():
        p = RULER / ("tasks_ctx%d.jsonl" % k)
        p.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", encoding="utf-8")
        print("  落盘 %s（%d 题）" % (p.name, len(out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
