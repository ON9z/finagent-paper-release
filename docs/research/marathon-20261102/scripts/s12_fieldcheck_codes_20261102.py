# -*- coding: utf-8 -*-
"""§12 字段名与「名字 × symbol 共现」复核（⛔ 只读 · 0 GPU · 0 API）。

两件事：
  A 字段名 —— 两份语料的 `tasks.jsonl` / `train_prompts.jsonl` 各自的行键是什么，
     6 位代码分别落在哪一列（⛔ 不凭印象写列名）。
  B 共现 —— 复跑 §57.4 要支撑的那条：训练语料里有没有「公司名 × 6 位金标代码」这一对。
     定义逐字取自 `_s57_coverage_of_residual_20261102.py::code_pairs`：
       `criteria.args.symbol` 为 6 位字符串，且 `input` 里出现「/『…」/』括起的 2–8 字名字。
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")

H = pathlib.Path(r"C:/Users/<USER>/finagent/logs/tmp/_mc4")
CORPORA = ["magnet_corpus_v5_axes_20261026", "magnet_corpus_v6_distract_20261030"]
RX6 = re.compile(r"(?<!\d)\d{6}(?!\d)")


def load(p: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def code_pairs(rows: list[dict]) -> dict[tuple[str, str], int]:
    d: dict[tuple[str, str], int] = defaultdict(int)
    for r in rows:
        ar = (r.get("criteria") or {}).get("args") or {}
        sym = ar.get("symbol")
        if not (isinstance(sym, str) and re.fullmatch(r"\d{6}", sym)):
            continue
        for m in re.findall(r"[「『]([^」』]{2,8})[」』]", str(r.get("input") or "")):
            d[(m, sym)] += 1
    return d


def main() -> int:
    print("=" * 88)
    print("A · 行键（⛔ 现场 list(keys())，不凭印象）")
    for name in CORPORA:
        for fn in ("tasks.jsonl", "train_prompts.jsonl"):
            p = H / name / fn
            rows = load(p)
            keys = list(rows[0].keys()) if rows else []
            print(f"  {name:<38} {fn:<20} n={len(rows):>5}  keys={keys}")

    print()
    print("=" * 88)
    print("B · 6 位代码（正则 (?<!\\d)\\d{6}(?!\\d)）逐列计数")
    for name in CORPORA:
        t = load(H / name / "tasks.jsonl")
        tp = load(H / name / "train_prompts.jsonl")
        r_in = [r for r in t if RX6.search(str(r.get("input") or ""))]
        r_pr = [r for r in tp if RX6.search(str(r.get("prompt") or ""))]
        d_in = {m for r in t for m in RX6.findall(str(r.get("input") or ""))}
        d_pr = {m for r in tp for m in RX6.findall(str(r.get("prompt") or ""))}
        print(f"  {name}")
        print(f"    tasks.jsonl        · input  行数 {len(r_in):>4} · 不同代码 {len(d_in):>3}")
        print(f"    train_prompts.jsonl· prompt 行数 {len(r_pr):>4} · 不同代码 {len(d_pr):>3}")
        print(f"    两列是同一批行吗（按 id 交集）："
              f"{len({r['id'] for r in r_in} & {r['id'] for r in r_pr})} / {len(r_in)}")

    print()
    print("=" * 88)
    print("C · 判据原句（从 _s57_coverage_of_residual_20261102.py 逐字抽出，不靠转述）")
    src = (H / "_s57_coverage_of_residual_20261102.py").read_text(encoding="utf-8")
    i = src.index("def code_pairs(rows):")
    j = src.index("return d", i) + len("return d")
    block = src[i:j]
    print(block)
    name_rx = r"[「『]([^」』]{2,8})[」』]"
    print(f"  · 原句里有『』括号       : {'[「『]' in block}")
    print(f"  · 原句里有长度限制 {{2,8}}  : {'{2,8}' in block}")
    print(f"  · 本脚本的正则与原句逐字同 : {name_rx in block}")
    print(f"  · 逐字同一份源码文件      : {H / '_s57_coverage_of_residual_20261102.py'}")

    print()
    print("=" * 88)
    print("D · ⭐「名字 × 6 位金标代码」共现（§57.4 那条否定结论的复跑）")
    for name in CORPORA:
        rows = load(H / name / "tasks.jsonl")
        d = code_pairs(rows)
        print(f"  {name}: 共现组合 {len(d)} 种 / 共 {sum(d.values())} 行"
              + (f"  {dict(d)}" if d else "  （空）"))
    print("  判据：两份都为 0 ⇒ 「名字 × symbol 共现 0 行」成立（两份都缺才算没教过）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
