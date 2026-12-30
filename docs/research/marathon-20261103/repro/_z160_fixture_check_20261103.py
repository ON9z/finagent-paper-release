# -*- coding: utf-8 -*-
"""负控/正控 · 把**自造的**结果 JSON 喂给 `_z160`，证明它那几条分支真的通（准则 10）。

## 为什么必须造样本
`_z142` 18:25 才跑。它跑出来的判决落 17 个可能值里的哪一个，现在不知道 ——
而 **≥14 / ≤7 / 8–13** 三条分支、`调用失败 > 2` 那条作用域分支、`两臂方向相反` 那条为假条件分支，
**今天一次都没被执行过**。「没跑过」不等于「能跑」。

⇒ 四个**已知应命中不同结局**的夹具：
   F1 14 命中 / 3 不命中 / 0 失败，13 词臂 = 尺子过严（同向）⇒ 期望 rc=0，正文含「14 / 17」「113 道」「70 道」
   F2 17 行但**自报** `n_unjudged` 与重算不符（3 失败却报 0）⇒ 期望 闸④ 红、rc=2、**一个字都不写**
   F3 只有 **16** 行 ⇒ 期望 闸③ 红、rc=2（验证「静默丢词」真的会被挡）
   F4 10 命中 / 4 失败 / 3 不命中，13 词臂 = **模型错成立**（方向相反）⇒ 期望 rc=0，
      正文**同时**含「预注册 §6 第 2 条的为假条件已触发」与「两臂方向相反」

⚠ 全程写 `tempfile.mkdtemp()`；⛔ 不碰真论文、⛔ 不碰 `repro/`。
"""
from __future__ import annotations
import json
import pathlib
import sys
import tempfile

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
Z160 = SRC / "_z160_sec1053_secondarm_20261103.py"
SHA16 = "e903a7a0ff60ce17"
SRC_TEXT = Z160.read_bytes().decode("utf-8")


def make_rows(hits: int, misses: int, fails: int) -> list[dict]:
    rows = []
    for i in range(hits):
        rows.append({"term": "命中词%d" % i, "sw": "电子", "alt_n": 100, "gold_n": 100,
                     "alt_sources": ["问财"], "jaccard": 0.9})
    for i in range(misses):
        rows.append({"term": "不命中词%d" % i, "sw": "计算机", "alt_n": 100, "gold_n": 100,
                     "alt_sources": ["本地"], "jaccard": 0.1})
    for i in range(fails):
        rows.append({"term": "失败词%d" % i, "sw": "传媒", "alt_error": "ConnectionError: fixture",
                     "gold_n": 100, "call_failed": True, "jaccard": None})
    return rows


def run_case(name: str, rows: list[dict], self_hit: int, self_unj: int,
             j13_hit: int) -> tuple[int, str]:
    tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="z160fx_"))
    inj = tmpdir / "fake.json"
    j13 = tmpdir / "fake13.json"
    paper = tmpdir / "paper.md"
    inj.write_bytes(json.dumps(
        {"run_at": "2026-11-03 18:25:00", "prereg_sha16": SHA16, "terms": rows,
         "n_jaccard_ge_0.8": self_hit, "n_unjudged": self_unj, "n_words": len(rows),
         "items_covered": 70, "verdict": "<fixture>", "source_layers": ["问财"],
         "elapsed_s": 1.0}, ensure_ascii=False, indent=1).encode("utf-8"))
    j13.write_bytes(json.dumps({"n_jaccard_ge_0.8": j13_hit},
                               ensure_ascii=False).encode("utf-8"))
    paper.write_bytes(("# fixture paper\r\n\r\n## §10.52 fixture\r\n").encode("utf-8"))
    before = paper.read_bytes()

    t = SRC_TEXT
    t = t.replace('INJSON = SRC / "_z142_run183_rest_20261103.json"',
                  'INJSON = pathlib.Path(r"%s")' % inj)
    t = t.replace('J13 = SRC / "_z122_run183_20261103.json"',
                  'J13 = pathlib.Path(r"%s")' % j13)
    t = t.replace('PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"',
                  'PAPER = pathlib.Path(r"%s")' % paper)
    t = t.replace('DST = REPO / "docs" / "research" / "marathon-20261103" / "repro"',
                  'DST = pathlib.Path(r"%s")' % tmpdir)
    for needle in (str(inj), str(j13), str(paper), str(tmpdir)):
        assert ('pathlib.Path(r"%s")' % needle) in t, needle
    assert t.count('pathlib.Path(r"%s")' % inj) == 1
    ns = {"__name__": "__fixture__", "__file__": str(Z160)}
    exec(compile(t, str(Z160), "exec"), ns)          # noqa: S102 — 自家件的受控重放
    rc = ns["main"]()

    after = paper.read_bytes().decode("utf-8")
    print("\n===== %s rc=%d 增量 %+d B =====" % (name, rc, len(paper.read_bytes()) - len(before)))
    return rc, after


def main() -> int:
    bad = 0

    rc1, p1 = run_case("F1 14命中/3不命中/0失败 · 两臂同向", make_rows(14, 3, 0), 14, 0, 12)
    for needle in ("14 / 17", "**尺子过严（那 70 道改判）**", "113 道", "70 道",
                   "§10.52 = **尺子过严** · 本节 = **尺子过严（那 70 道改判）**"):
        if needle not in p1:
            print("⛔ F1 正文缺 %r ⇒ 该路径没走通（或写成了别的）" % needle); bad += 1
    if rc1 != 0:
        print("⛔ F1 rc=%d ≠ 0" % rc1); bad += 1
    if "为假条件已触发" in p1 or "两臂方向相反" in p1:
        print("⛔ F1 同向却写进了为假条件/方向相反 ⇒ 分支条件写错了"); bad += 1

    rc2, p2 = run_case("F2 自报 unjudged 与重算不符", make_rows(14, 0, 3), 14, 0, 12)
    if rc2 != 2:
        print("⛔ F2 rc=%d ≠ 2 ⇒ 闸④ 对「自报≠重算」失明" % rc2); bad += 1
    if "## §10.53" in p2:
        print("⛔ F2 红了却还是写了正文 ⇒ 闸的顺序错（先写后验）"); bad += 1

    rc3, p3 = run_case("F3 只给 16 行（静默丢词）", make_rows(13, 3, 0), 13, 0, 12)
    if rc3 != 2:
        print("⛔ F3 rc=%d ≠ 2 ⇒ 闸③ 对「丢词」失明" % rc3); bad += 1
    if "## §10.53" in p3:
        print("⛔ F3 红了却还是写了正文"); bad += 1

    # ⚠ F4 的首版写成 10 命中 ⇒ 那是「判不了」（8–13），⛔ 撞不上「方向相反」；
    #   要撞上必须 ≤7 ⇒ 改成 5 命中 / 8 不命中 / 4 失败（= 17 行）。
    rc4, p4 = run_case("F4 5命中/8不命中/4失败 · 两臂方向相反", make_rows(5, 8, 4), 5, 4, 12)
    for needle in ("预注册 §6 第 2 条的为假条件已触发", "两臂方向相反", "只在**能判的那 13 个词**上成立"):
        if needle not in p4:
            print("⛔ F4 正文缺 %r" % needle); bad += 1
    if rc4 != 0:
        print("⛔ F4 rc=%d ≠ 0" % rc4); bad += 1

    print("\n%s %d 项不符" % ("✅ 全绿" if bad == 0 else "⛔", bad))
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
