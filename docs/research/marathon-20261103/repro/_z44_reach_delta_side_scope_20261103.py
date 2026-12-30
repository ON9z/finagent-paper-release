# -*- coding: utf-8 -*-
"""Z44 · 把「δ 列只量了【学生】那一侧」写进论文 §10.9（数字从 Z43 的 compute() 取，⛔ 不手抄）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z44_reach_delta_side_scope_20261103.py [--dry]

## 为什么要写这一句
§10.9 的两条 δ（K-906 = 30 · 全卷 = 39）**都只量了学生那一侧**（换训练 seed 的分数极差）；
「同权重同 prompt 重跑 0/1095」量的也是**学生**的解码噪声。
⇒ **老师（参照侧）自身的可复现性，从来没有进过 δ 列。** 这是 §10.9「可收割 = 0」判决里的一处**单侧漏项**。

## 数从哪来
⛔ 不在这里重算（准则 32：一个数只能有一个生产者）——
直接 `import` `_z43_teacher_sameprot_floor_20261103.compute()`，用它自己的入口闸。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
HERE = R / "docs/research/marathon-20261103/repro"
PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
Z43 = HERE / "_z43_teacher_sameprot_floor_20261103.py"

ANCHOR = "原文跟的那一句（`:163`）：「今天所有『余量为 0』的判决，本质都是 U < δ，而不是 U = 0（唯一例外是 U=0 的 `exam_v7`）。」"
MARK = "δ 的侧别（Z44，零 API）"
DRY = "--dry" in sys.argv


def load_z43():
    spec = importlib.util.spec_from_file_location("_z43", Z43)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)          # main() 有 __name__ 守卫 ⇒ 只定义，不写盘
    return m


def main() -> int:
    z = load_z43()
    v = z.compute()                     # ⭐ 生产者唯一：Z43 自己带 5 道入口闸
    exp_flips, d_k906, d_1095 = v["exp_flips"], v["d_k906"], v["d_1095"]
    if not (0 < exp_flips < d_k906):
        raise SystemExit("⛔ 前提不成立：老师侧地板 %.1f 不小于 K-906 δ %d ⇒ ⛔ 不许写「不翻面」"
                         % (exp_flips, d_k906))

    block = (
        "> **%s**：⚠ 上表两条 δ **都只量了【学生】那一侧**（换训练 seed 的分数极差），\n"
        "> 「同权重同 prompt 重跑 0/1095」量的也是**学生**的解码噪声 ⇒ **老师（参照侧）自身的可复现性从未进过 δ 列**。\n"
        "> Z43 用老师件自带的 3 票零成本补了这一格：tc1095 同池上，老师 **maj3 重抽的期望翻转 = %.1f 道 = %.2f pp**\n"
        "> 【**推断**，前提 = 3 票 i.i.d.】。⭐ **%.1f < %d** ⇒ 参照侧的不稳定**小于**学生训练方差 ⇒ δ 仍由学生训练方差主导\n"
        "> ⇒ **本表的判决一个都不翻**（可收割仍为 0）。⚠ 该不等式已写成生成器里的入口闸，不成立即 `SystemExit`。\n"
        "> 见 `TEACHER-SAMEPROT-FLOOR-20261103.md` · 生成器 `repro/_z43_teacher_sameprot_floor_20261103.py`\n"
    ) % (MARK, exp_flips, v["exp_pp"], exp_flips, d_k906)

    b = PAPER.read_bytes()
    if b.count(b"\r\n"):
        raise SystemExit("⛔ 进来时就有 CRLF ⇒ 停")
    t = b.decode("utf-8")
    if MARK in t:
        print("✅ 幂等跳过（%s 已在）" % MARK)
        return 0
    k = t.count(ANCHOR)
    print("anchor hit =", k, "| exp_flips=%.1f d_k906=%d d_1095=%d" % (exp_flips, d_k906, d_1095))
    if k != 1:
        raise SystemExit("⛔ 命中 %d 次（要求 1）⇒ 不改" % k)
    out = (t.replace(ANCHOR, ANCHOR + "\n\n" + block.rstrip("\n"), 1)).encode("utf-8")
    if b"\r\n" in out:
        raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
    if DRY:
        print("\n[dry] 将插入：\n" + block)
        return 0
    PAPER.write_bytes(out)
    print("ok: %d B -> %d B" % (len(b), len(out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
