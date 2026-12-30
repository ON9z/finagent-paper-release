# -*- coding: utf-8 -*-
"""Z47 · 在 Abstract 第 3 句下面补一行指向 §10.14（H1 被否）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z47_abstract_h1_pointer_20261103.py [--dry]

## 为什么
第 3 句现在只说「全部冻结尺子上超越为 0」——**结论对，但没说是怎么量出来的**。
§10.14 是本项目**第一次**把「教过的族能否迁移到未教族」做成**预注册**实验，判决=否，
且否在 `b = 0` 这一个数上。这是第 3 句最强的一条证据，摘要里该有指针。

⚠ 本块**不加新数字主张**：所有数从 `_z45_...::RESULT` 取（准则 32 单生产者）。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
HERE = R / "docs/research/marathon-20261103/repro"
PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
Z45 = HERE / "_z45_v7exp_h1_verdict_20261103.py"

ANCHOR = "   唯一的正净差（三 seed **+68/+94/+63**）**100% 出自一个已知的题面契约缺口**，剔族后**三 seed 为 −1/+25/−6**（⚠ 原句只写 v6 的 −1，与第 4 条并排自相矛盾；正确说法仍是「检测不到差异」）。"
MARK = "迁移为零（§10.14 · Z47）"
DRY = "--dry" in sys.argv


def main() -> int:
    spec = importlib.util.spec_from_file_location("_z45", Z45)
    z = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(z)
    if z.main() != 0:
        raise SystemExit("⛔ Z45 没过闸 ⇒ 停")
    v = z.RESULT
    Urow = next(r for r in v["rows"] if r[0].startswith("U "))
    if v["dU"] >= 0 or Urow[3] != 0:
        raise SystemExit("⛔ 判决变了（Δ_U=%+d, b=%d）⇒ ⛔ 不许照抄「否」" % (v["dU"], Urow[3]))

    line = ("   ⭐ **%s**：本项目**第一次**把「教过的族能否迁移到未教族」做成**预注册**实验"
            "（v7exp × `mc4_exam_v5`）。判决 **否**，且否在 **b = %d** 这一个数上 —— 108 道未教计算题里"
            "**一道都没有从错变对**（Δ_U = %+d）；而教过的族 **%+d**，其中 **%.0f%%** 压在两个族上。"
            % (MARK, Urow[3], v["dU"], v["dT"], v["share"]))

    b = PAPER.read_bytes()
    if b.count(b"\r\n"):
        raise SystemExit("⛔ 进来时就有 CRLF ⇒ 停")
    t = b.decode("utf-8")
    if MARK in t:
        print("✅ 幂等跳过")
        return 0
    k = t.count(ANCHOR)
    print("anchor hit =", k)
    if k != 1:
        raise SystemExit("⛔ 命中 %d 次（要求 1）⇒ 不改" % k)
    out = t.replace(ANCHOR, ANCHOR + "\n" + line, 1).encode("utf-8")
    if b"\r\n" in out:
        raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
    if DRY:
        print("\n[dry]\n" + line)
        return 0
    PAPER.write_bytes(out)
    print("ok: %d B -> %d B" % (len(b), len(out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
