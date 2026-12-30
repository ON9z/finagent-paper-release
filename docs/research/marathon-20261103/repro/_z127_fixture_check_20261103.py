# -*- coding: utf-8 -*-
"""负控/正控 · 把**自造的**结果 JSON 喂给 `_z127`，证明「调用失败 ⇒ 判不了」那条路真的通。

## 为什么必须造样本（准则 10）
`_z122` 18:01 才跑。若它真有一个词调用失败，`_z127` 会走到 `jaccard is None` 那条分支 ——
而那条分支**从来没有被执行过**。「没跑过」不等于「能跑」。
⇒ 现在用两种**已知会命中不同判决**的假 JSON 喂进去：
     F1 = 9 命中 / 3 不命中 / 1 调用失败  ⇒ 期望 rc=0，正文写「9 / 13」「另 1 个」「**判不了**」
     F2 = 10 命中 / 0 不命中 / 3 调用失败，而 JSON 自报 `n_unjudged = 2`
          ⇒ 期望 闸③ 红、rc=2、**一个字都不写**（验证「自报 vs 重算」那道闸不是恒真）

⚠ 全程写 `logs/tmp/` 下的临时文件；⛔ 不碰真论文、⛔ 不碰 `repro/`。
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import tempfile

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
Z127 = SRC / "_z127_sec1052_results_20261103.py"
SHA16 = "928aa72f1b9c669a"

SRC_TEXT = Z127.read_bytes().decode("utf-8")


def make_rows(hits: int, misses: int, fails: int) -> list[dict]:
    rows = []
    for i in range(hits):
        rows.append({"term": "命中词%d" % i, "sw": "电子", "alt_n": 100, "gold_n": 100,
                     "alt_sources": ["问财"], "alt_codes": ["000001"], "gold_codes": ["000001"],
                     "call_failed": False, "jaccard": 0.9})
    for i in range(misses):
        rows.append({"term": "不命中词%d" % i, "sw": "计算机", "alt_n": 100, "gold_n": 100,
                     "alt_sources": ["本地"], "alt_codes": ["000001"], "gold_codes": ["000002"],
                     "call_failed": False, "jaccard": 0.1})
    for i in range(fails):
        rows.append({"term": "失败词%d" % i, "sw": "传媒",
                     "alt_error": "ConnectionError: fixture", "alt_codes": [],
                     "gold_n": 100, "gold_codes": ["000003"],
                     "call_failed": True, "jaccard": None})
    assert len(rows) == 13, len(rows)
    return rows


def run_case(name: str, rows: list[dict], self_hit: int, self_unj: int) -> tuple[int, str]:
    tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="z127fx_"))
    inj = tmpdir / "fake.json"
    paper = tmpdir / "paper.md"
    inj.write_bytes(json.dumps(
        {"run_at": "2026-11-03 18:01:00", "prereg_sha16": SHA16, "terms": rows,
         "n_jaccard_ge_0.8": self_hit, "n_unjudged": self_unj,
         "verdict": "<fixture>", "source_layers": ["问财"], "elapsed_s": 1.0},
        ensure_ascii=False, indent=1).encode("utf-8"))
    paper.write_bytes(("# fixture paper\r\n\r\n## §10.49 fixture\r\n").encode("utf-8"))
    before = paper.read_bytes()

    t = SRC_TEXT
    t = t.replace('INJSON = SRC / "_z122_run183_20261103.json"',
                  'INJSON = pathlib.Path(r"%s")' % inj)
    t = t.replace('PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"',
                  'PAPER = pathlib.Path(r"%s")' % paper)
    t = t.replace('DST = REPO / "docs" / "research" / "marathon-20261103" / "repro"',
                  'DST = pathlib.Path(r"%s")' % tmpdir)
    assert t.count('pathlib.Path(r"%s")' % inj) == 1
    ns = {"__name__": "__fixture__", "__file__": str(Z127)}
    exec(compile(t, str(Z127), "exec"), ns)          # noqa: S102 — 自家件的受控重放
    rc = ns["main"]()

    after = paper.read_bytes().decode("utf-8")
    print("\n===== %s rc=%d 增量 %+d B =====" % (name, rc, len(paper.read_bytes()) - len(before)))
    return rc, after


def main() -> int:
    bad = 0

    rc1, paper1 = run_case("F1 9命中/3不命中/1失败", make_rows(9, 3, 1), 9, 1)
    for needle in ("9 / 13", "另 **1** 个", "**判不了**", "失败词0"):
        if needle not in paper1:
            print("⛔ F1 正文缺 %r ⇒ 该路径没走通（或写成了别的）" % needle); bad += 1
    if rc1 != 0:
        print("⛔ F1 rc=%d ≠ 0" % rc1); bad += 1

    rc2, paper2 = run_case("F2 自报 unjudged 与重算不符", make_rows(10, 0, 3), 10, 2)
    if rc2 != 2:
        print("⛔ F2 rc=%d ≠ 2 ⇒ 闸③ 对「自报≠重算」失明" % rc2); bad += 1
    if "## §10.52" in paper2:
        print("⛔ F2 红了却还是写了正文 ⇒ 闸的顺序错（先写后验）"); bad += 1

    print("\n%s %d 项不符" % ("✅ 全绿" if bad == 0 else "⛔", bad))
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
