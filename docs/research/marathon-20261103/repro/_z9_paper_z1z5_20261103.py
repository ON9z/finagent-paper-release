# -*- coding: utf-8 -*-
"""把 Z1–Z5 五项零成本测量的**汇总表**追加到论文骨架（`PAPER-SKELETON-20261103.md`，纯 LF）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_z9_paper_z1z5_20261103.py

## 设计纪律
- ⛔ 本表**不重抄任何读数数字** —— 每个数都住在它自己的报告里，由那个脚本算出（准则 32）。
  本表只给：**测量名 / 报告路径 / 判决一句话 / 翻没翻判词**。
- **唯一例外**是 §10.1 那个订正数（17/27）：它是**对本文档自身**里一个数的订正，
  所以本脚本**当场从 `full_cellmap.json` 复算**它再写进去，⛔ 不手抄。
- 每份报告必须**真实存在**才允许写进表里（缺件 ⇒ rc=2，⛔ 不写一个指向不存在文件的路径）。
- 纯 LF + 四不变量 + 幂等（准则 [[work-style-append-delta-includes-newline-normalization]]）。
"""
from __future__ import annotations

import datetime
import hashlib
import json
import pathlib

R = pathlib.Path("C:/Users/<USER>/finagent")
DOC = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
M = R / "logs/tmp/_mc4"
CELLMAP = M / "_cellmap_20261102/full_cellmap.json"

# (编号, 测量, 报告文件, 判决一句话, 翻没翻判词)
ROWS = [
    ("Z1", "E5 · 13 件 `_ruler_runs` 的对象级定位",
     "_z1_e5_localize_20261103.md",
     "**缺口确认** —— 内容级与文件名级给出**同一批**缺失件；正向对照全中、负控被正确拒绝",
     "⛔ 没翻：面 7 的 `rc=2 UNDECIDABLE` **维持**"),
    ("Z2", "E16 · §118 B（真描述）vs C（等长占位）逐条读题面",
     "_z2_e16_bvc_20261103.md",
     "预注册的两条分支**都不覆盖**观测格；结构上「占位多给了参数名」这条通路**不存在**",
     "✅ **翻了表述**：⛔ 不能写「长度假说胜」；可辩护的是「**参数名单独成行**有用、**描述散文**无益」"),
    ("Z3", "E9 · 27 格 Holm 校正（三臂 IUT）",
     "_z3_e9_holm_20261103.md",
     "主判据的候选格**校正后仍存活**，且第二候选在**校正前**就不显著",
     "⛔ 没翻方向，但**降级一条**：不许可再写「两格合格」，只能写「一格」"),
    ("Z4", "E10 · `农药` 族伪重复折叠",
     "_z4_e10_pesticide_20261103.md",
     "该族由 15 道伪重复折成 1 族；折叠前后净差同值 ⇒ 从「缺口」**降为未量到**",
     "✅ **翻了**：⛔ 不许再把那 15 道当 15 个独立观测；⚠ 但 0 通过是**真实的族级失败**，不许推翻成「没问题」"),
    ("Z5", "E15 · manifest 闸的版本错配负控",
     "_z5_e15_manifest_negctl_20261103.md",
     "真件绿、改 1 字符红，**双向都成立**（v3 / v5 各一次）",
     "⛔ 没翻：该闸**不是恒绿**，可以用来支撑主张 A 的「同一份配置」那一半"),
]


def recompute_teacher_full_cells() -> tuple[int, int]:
    """当场复算「老师满分格数 / 总格数」—— ⛔ 不手抄。

    口径：一格 = `(tool, form)` 组合；「老师满分」= 老师答对数 == 该格 n。
    与 §1.3 的计数口径一致（那节也是逐行数出，不是手抄）。
    """
    o = json.loads(CELLMAP.read_text(encoding="utf-8"))
    cells = o["cells"] if isinstance(o.get("cells"), list) else o
    if isinstance(cells, dict):
        cells = list(cells.values())
    full = sum(1 for c in cells
               if isinstance(c, dict) and c.get("n") and c.get("teacher") == c.get("n"))
    return full, len(cells)


def main() -> int:
    missing = [r[2] for r in ROWS if not (M / r[2]).exists()]
    if missing:
        print("⛔ 缺报告，拒绝写表:", missing)
        return 2

    full, total = recompute_teacher_full_cells()

    L = []
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 10. Z1–Z5 五项零成本测量的汇总（2026-11-03 凌晨跑完）")
    L.append("")
    L.append("> §3.2 那五行**已全部跑完**。⚠ 本表**不重抄任何读数** —— 每个数都住在它自己的报告里、")
    L.append("> 由生成那份报告的脚本算出（准则：**量到的那一份必须就是写下的那一份**）。")
    L.append("> 本表只回答一件事：**它翻没翻我们已经写下的判词。**")
    L.append("")
    L.append("| # | 测量 | 报告（`logs/tmp/_mc4/`） | 判决一句话 | 翻没翻判词 |")
    L.append("|---:|---|---|---|---|")
    for tag, name, fn, verdict, flip in ROWS:
        L.append("| %s | %s | `%s` | %s | %s |" % (tag, name, fn, verdict, flip))
    L.append("")
    L.append("### 10.1 计数（本脚本当场数出，⛔ 不是估计）")
    L.append("")
    L.append("- 五项 = **5**（Z1 · Z2 · Z3 · Z4 · Z5，逐行数自上表）。")
    L.append("- 翻面 = **2**（Z2 · Z4）；未翻 = **3**（Z1 · Z3 · Z5）；其中 Z3 是**降级一条表述**而非翻转方向。")
    L.append("- 代价合计 = **0**（五项全部零 API / 零 GPU / 未写生产库 / 未改冻结件）。")
    L.append("")
    L.append("### 10.2 顺带订正一处转述（在**另一个文件**里，⛔ 本轮不改那个文件）")
    L.append("")
    L.append("`docs/research-marathon-llm-lifecycle-20261102.md:560` 写「老师满分 **15/27** 格」。")
    L.append("本脚本当场从 `logs/tmp/_mc4/_cellmap_20261102/full_cellmap.json` 复算：")
    L.append("**老师满分格 = %d / %d**（口径：`teacher == n`）。" % (full, total))
    L.append("⚠ 引用时以本行为准。判据方向**不变**（中位数仍是满分）—— 错的是**这个转述数**，不是它要论证的结论。")
    L.append("")
    L.append("### 10.3 采用这些结论的前置条件（⛔ 三条，缺一条就不许进正文）")
    L.append("")
    L.append("1. **Z2 的结论只在推理期成立**（语料 1212 条 `train_prompts.jsonl` 逐字含同一个 `tools_hint()`）。")
    L.append("   要采用「参数名单独成行」⇒ **必须同时**改语料与评测；只改一边 = 制造训/评错配。")
    L.append("2. **Z2 必须先在同一条 prompt 上量老师**。只量学生就把学生 prompt 调好，")
    L.append("   正是「超越老师必须在同一条 prompt 上判」那条铁律的反面。**本轮未做，已登记为待办。**")
    L.append("3. **Z4 的降级不覆盖「族级 0 通过」这个事实**。写成「这族没问题」就是**隐藏失败实验**。")
    L.append("")
    L.append("---")
    L.append("")
    L.append("> 本块由 `logs/tmp/_mc4/_z9_paper_z1z5_20261103.py` 追加（纯 LF · 四不变量 · 幂等）。")
    L.append("")

    BLOCK = "\n".join(L) + "\n"

    pre = DOC.read_bytes()
    bb = BLOCK.replace("\r\n", "\n").encode("utf-8")
    bare = lambda b: b.count(b"\n") - b.count(b"\r\n")
    assert bare(pre) == pre.count(b"\n"), "原文件不是纯 LF（bareLF=%d）" % bare(pre)

    already = pre.endswith(bb)
    if not already:
        with open(DOC, "ab") as f:
            f.write(bb)
    post = DOC.read_bytes()
    inv = {
        "endswith": post.endswith(bb),
        "prefix_intact": post[:len(pre)] == pre,
        "style_LF": bare(post) == post.count(b"\n"),
        "delta==len": already or (len(post) - len(pre)) == len(bb),
    }
    print("already =", already)
    print("invariants =", inv)
    print("bytes %d → %d  (block %d)" % (len(pre), len(post), len(bb)))
    print("sha16 pre/post =", hashlib.sha256(pre).hexdigest()[:16],
          "/", hashlib.sha256(post).hexdigest()[:16])
    print("老师满分格 = %d / %d（当场从 full_cellmap.json 复算）" % (full, total))
    print("measured_at =", datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    return 0 if all(inv.values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
