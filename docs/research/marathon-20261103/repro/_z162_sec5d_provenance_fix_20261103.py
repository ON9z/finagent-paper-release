# -*- coding: utf-8 -*-
"""Z162 · 把 §5(d) 正文两处「三份预注册都写 102 + 62 = 164」改成**普查后的真形状**。

## 为什么（准则 17：半个修复比没有修复更误导）
`_z161` 只改了附录 A #2 与它的 2 注；而同一句话在正文里有**两处**：
  · L158（§1 结论清单第 1 条）「至少三份预注册写的『102 + 62 = 164』与源码对不上」
  · L369（§5(d) 原写法）「三份**互相抄**，没有一份复算过」
只改附录 ⇒ 读者并读两处会看到两种说法，而正文那处**更显眼**。

## 普查结果（`_z161` 同一把尺子：正则 `(?<![0-9])…(?![0-9])`）
  · `102` —— §110f:26 / §110h:8 各 1 处 · **§110j 0 处**
  · `62`  —— §110h / §110j 有 · **§110f 0 处**
  · `= 164` —— 三份**全 0 处**（首见于更晚的 `_prereg_s110o:167`，是它把两个加数并成一句）
⇒ 真形状是**接力**（§110f 给 102 → §110h 补上 62 → §110j 只谈那 62 字），
   ⛔ 不是「三份都写了完整那一句」。

## 闸
① 两处锚点各恰好 1 行。② 普查形状再核一遍（⛔ 变了就停）。③ 幂等（已含「接力」⇒ rc=0）。
④ 孤立 LF 不变。
"""
from __future__ import annotations
import os, pathlib, re, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
P_F, P_H, P_J = (SRC / "_prereg_s110f_normclause_20261102.md",
                 SRC / "_prereg_s110h_normonly_20261102.md",
                 SRC / "_prereg_s110j_student_norm_20261102.md")


def tok(path: pathlib.Path, word: str) -> int:
    p = re.compile(r"(?<![0-9])%s(?![0-9])" % word)
    return sum(1 for ln in path.read_text(encoding="utf-8").split("\n") if p.search(ln))


A1 = "1. 「62 字 NORM」是**未复算的转述**。"
A2 = "- **原写法**：主稿 §2.2 / §186 与至少三份预注册"

NEW1_TAIL = (
    "；⚠ 但**「三份预注册都写 102 + 62 = 164」这句本身也不准** —— 逐份 token 级普查"
    "（`(?<![0-9])…(?![0-9])`）：`102` 在 §110f:26 / §110h:8 各 1 处、**§110j 0 处**；"
    "`62` 在 §110h / §110j、**§110f 0 处**；**「= 164」三份里 0 处**（该式首见于更晚的 "
    "`_prereg_s110o:167`）⇒ 真形状是**接力**，⛔ 不是「三份都写了完整那一句」（详见附录 A 2 注）。")

NEW2 = (
    "- **原写法**：主稿 §2.2 / §186 与三份预注册（§110f / §110h / §110j）里的"
    "「`RULE_F` **102** + `NORM` **62** = **164**」；没有一份复算过。"
    "⚠ **但「三份都写」这句本身也不准**：逐份 token 级普查（`(?<![0-9])…(?![0-9])`）⇒ "
    "`102` 在 §110f:26 / §110h:8 各 1 处、**§110j 0 处**；`62` 在 §110h / §110j、**§110f 0 处**；"
    "**「= 164」三份里 0 处**（该式首见于更晚的 `_prereg_s110o:167`，是它把两个加数并成一句）。"
    "⇒ 真形状是**接力**：§110f 给 102 → §110h 补上 62 → §110j 只谈那 62 字。")


def main() -> int:
    t = PAPER.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    # ⚠ 幂等检查必须在**锚点闸之前**：改完之后 `A2` 那个前缀就不存在了，
    #   先查锚点会让第二次运行报「⛔ 闸① 锚点 1 / 0」—— 它不是「已经改过」，而是**红的理由错了**。
    done1 = any("⛔ 不是「三份都写了完整那一句」" in ln for ln in lines)          # ── 闸③
    done2 = any("⇒ 真形状是**接力**：§110f 给 102" in ln for ln in lines)
    if done1 and done2:
        print("✅ 两处都已改过 ⇒ 幂等退出"); return 0

    i1 = [k for k, ln in enumerate(lines) if ln.startswith(A1)]
    i2 = [k for k, ln in enumerate(lines) if ln.startswith(A2)]
    if len(i1) != 1 or len(i2) != 1:                                         # ── 闸①
        print("⛔ 闸① 锚点命中 %d / %d ≠ 1" % (len(i1), len(i2))); return 2
    i1, i2 = i1[0], i2[0]

    c102 = (tok(P_F, "102"), tok(P_H, "102"), tok(P_J, "102"))                # ── 闸②
    c62 = (tok(P_F, "62"), tok(P_H, "62"), tok(P_J, "62"))
    c164 = (tok(P_F, "164"), tok(P_H, "164"), tok(P_J, "164"))
    print("普查：102 = %s · 62 = %s · 164 = %s" % (c102, c62, c164))
    if not (c102[0] >= 1 and c102[1] >= 1 and c102[2] == 0
            and c62[0] == 0 and c62[1] >= 1 and c62[2] >= 1 and c164 == (0, 0, 0)):
        print("⛔ 闸② 命中形状变了 ⇒ 这段「接力」叙述不再成立，停止改写"); return 2

    old1 = lines[i1]
    if not old1.rstrip().endswith("与源码对不上。"):
        print("⛔ 闸① L%d 的结尾不是我以为的那句，不猜：%r" % (i1 + 1, old1[-60:])); return 2
    lines[i1] = old1[:old1.rindex("；至少三份预注册写的「102 + 62 = 164」与源码对不上。")] + NEW1_TAIL
    lines[i2] = NEW2
    out = "\r\n".join(lines)

    lone0 = t.count("\n") - t.count("\r\n"); lone1 = out.count("\n") - out.count("\r\n")
    if lone1 != lone0:                                                       # ── 闸④
        print("⛔ 闸④ 孤立 LF %d → %d" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp"); tmp.write_bytes(out.encode("utf-8")); os.replace(tmp, PAPER)
    print("→ §5(d) 两处已改：%d → %d B（+%d）"
          % (len(b0), PAPER.stat().st_size, PAPER.stat().st_size - len(b0)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
